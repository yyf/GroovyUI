"""DeepFilterNet denoise — prefers uv Python 3.11 sidecar (never studio .venv pip)."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import signal

from groovy.nodes.ai.deepfilter_compat import ensure_deepfilter_importable

DF_SAMPLE_RATE = 48_000

_DFN_WORKER = r"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

payload = json.loads(Path(sys.argv[1]).read_text())
# Avoid accidental git probes from cwd/parents during model init.
os_environ_git = __import__("os").environ
os_environ_git.pop("GIT_DIR", None)
os_environ_git.pop("GIT_WORK_TREE", None)

# Torchaudio shims (inline — sidecar may not have groovy.nodes on path).
import types
import torchaudio as ta
from dataclasses import dataclass

@dataclass
class _AudioMetaData:
    sample_rate: int
    num_frames: int = 0
    num_channels: int = 1

if not hasattr(ta, "AudioMetaData"):
    ta.AudioMetaData = _AudioMetaData
if "torchaudio.backend.common" not in sys.modules:
    common = types.ModuleType("torchaudio.backend.common")
    common.AudioMetaData = _AudioMetaData
    backend = types.ModuleType("torchaudio.backend")
    backend.common = common
    sys.modules["torchaudio.backend.common"] = common
    sys.modules["torchaudio.backend"] = backend

from df.enhance import enhance, init_df
import torch
from scipy import signal

DF_SR = 48000
wav, sr = sf.read(payload["in_wav"], always_2d=True)
# soundfile: (frames, channels) → (channels, frames)
pcm = wav.T.astype(np.float32)
strength = float(payload.get("strength", 1.0))
strength = max(0.0, min(1.0, strength))
sample_rate = int(sr)

def resample(x, from_rate, to_rate):
    if from_rate == to_rate:
        return x
    out = []
    for ch in x:
        n = max(1, int(len(ch) * to_rate / from_rate))
        out.append(signal.resample(ch, n).astype(np.float32))
    return np.stack(out, axis=0)

if strength <= 0:
    enhanced = pcm
else:
    loaded = init_df()
    if len(loaded) < 2:
        raise RuntimeError(f"Unexpected init_df() return arity: {len(loaded)}")
    model, df_state = loaded[0], loaded[1]
    working = resample(pcm, sample_rate, DF_SR)
    channels = []
    with torch.no_grad():
        for channel in working:
            audio = torch.from_numpy(channel.astype(np.float32)[None, :])
            cleaned = enhance(model, df_state, audio).detach().cpu().numpy()[0]
            channels.append(cleaned)
    enhanced = np.stack(channels, axis=0)
    enhanced = resample(enhanced, DF_SR, sample_rate)
    if enhanced.shape[1] > pcm.shape[1]:
        enhanced = enhanced[:, : pcm.shape[1]]
    elif enhanced.shape[1] < pcm.shape[1]:
        enhanced = np.pad(enhanced, ((0, 0), (0, pcm.shape[1] - enhanced.shape[1])))
    if strength < 1.0:
        enhanced = pcm * (1.0 - strength) + enhanced * strength

sf.write(payload["out_wav"], enhanced.T, sample_rate)
Path(payload["out_meta"]).write_text(json.dumps({
    "sample_rate": sample_rate,
    "channels": int(enhanced.shape[0]),
    "frames": int(enhanced.shape[1]),
    "runtime_id": "R-py311-dfn",
}))
"""


def _project_dir() -> Path:
    override = os.environ.get("GROOVY_PROJECT_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return Path.cwd().resolve()


def _resample_pcm(pcm: np.ndarray, *, from_rate: int, to_rate: int) -> np.ndarray:
    if from_rate == to_rate:
        return pcm
    if pcm.ndim == 1:
        pcm = pcm.reshape(1, -1)
    out_channels = []
    for channel in pcm:
        target_len = max(1, int(len(channel) * to_rate / from_rate))
        out_channels.append(signal.resample(channel, target_len).astype(np.float32))
    return np.stack(out_channels, axis=0)


@lru_cache(maxsize=1)
def _load_deepfilter():
    ensure_deepfilter_importable()
    from df.enhance import init_df

    loaded = init_df()
    if len(loaded) < 2:
        raise RuntimeError(f"Unexpected init_df() return arity: {len(loaded)}")
    model, df_state = loaded[0], loaded[1]
    return model, df_state


def _denoise_pcm_inprocess(
    pcm: np.ndarray,
    *,
    sample_rate: int,
    strength: float = 1.0,
) -> np.ndarray:
    import torch
    from df.enhance import enhance

    if pcm.ndim == 1:
        pcm = pcm.reshape(1, -1)

    strength = float(np.clip(strength, 0.0, 1.0))
    if strength <= 0:
        return pcm.copy()

    ensure_deepfilter_importable()
    model, df_state = _load_deepfilter()
    working = _resample_pcm(pcm, from_rate=sample_rate, to_rate=DF_SAMPLE_RATE)
    enhanced_channels = []
    with torch.no_grad():
        for channel in working:
            audio = torch.from_numpy(channel.astype(np.float32)[None, :])
            cleaned = enhance(model, df_state, audio).detach().cpu().numpy()[0]
            enhanced_channels.append(cleaned)

    enhanced = np.stack(enhanced_channels, axis=0)
    enhanced = _resample_pcm(enhanced, from_rate=DF_SAMPLE_RATE, to_rate=sample_rate)

    if enhanced.shape[1] > pcm.shape[1]:
        enhanced = enhanced[:, : pcm.shape[1]]
    elif enhanced.shape[1] < pcm.shape[1]:
        enhanced = np.pad(enhanced, ((0, 0), (0, pcm.shape[1] - enhanced.shape[1])))

    if strength >= 1.0:
        return enhanced
    return pcm * (1.0 - strength) + enhanced * strength


def _denoise_pcm_sidecar(
    pcm: np.ndarray,
    *,
    sample_rate: int,
    strength: float = 1.0,
) -> np.ndarray:
    from groovy.registry.runtime_provision import dfn_runtime_ready
    from groovy.registry.runtimes import RUNTIME_PY311_DFN, sidecar_python

    if pcm.ndim == 1:
        pcm = pcm.reshape(1, -1)

    project = _project_dir()
    # Fail closed: Model Browser Install owns uv bootstrap (B-QA-005) — never
    # silent-provision mid-render.
    if not dfn_runtime_ready(project):
        raise RuntimeError(
            "Install AI runtime for DeepFilterNet from Model Browser "
            "(Python 3.11 sidecar). Render does not bootstrap the runtime."
        )
    py = sidecar_python(project, RUNTIME_PY311_DFN)
    if py is None:
        raise RuntimeError(
            "Install AI runtime for DeepFilterNet from Model Browser "
            "(sidecar interpreter missing)."
        )

    with tempfile.TemporaryDirectory(prefix="groovy-dfn-") as tmp:
        tmp_path = Path(tmp)
        in_wav = tmp_path / "in.wav"
        out_wav = tmp_path / "out.wav"
        out_meta = tmp_path / "out.json"
        payload_path = tmp_path / "payload.json"

        import soundfile as sf

        # soundfile wants (frames, channels)
        sf.write(str(in_wav), pcm.T, int(sample_rate))
        payload = {
            "in_wav": str(in_wav),
            "out_wav": str(out_wav),
            "out_meta": str(out_meta),
            "strength": float(strength),
            "runtime_id": RUNTIME_PY311_DFN,
        }
        payload_path.write_text(json.dumps(payload))
        worker_py = tmp_path / "dfn_worker.py"
        worker_py.write_text(_DFN_WORKER)
        # Allowlist worker env (B-SEC-005) — no HF/cloud tokens, no proxy creds.
        allow = {
            "PATH",
            "HOME",
            "USER",
            "LOGNAME",
            "TMPDIR",
            "TMP",
            "TEMP",
            "LANG",
            "LC_ALL",
            "LC_CTYPE",
            "TERM",
            "SYSTEMROOT",
            "WINDIR",
            "PATHEXT",
            "COMSPEC",
            "DYLD_LIBRARY_PATH",
            "LD_LIBRARY_PATH",
            "PYTHONPATH",
            "VIRTUAL_ENV",
            "UV_CACHE_DIR",
            "XDG_CACHE_HOME",
        }
        child_env = {k: os.environ[k] for k in allow if k in os.environ}
        child_env["GROOVY_PROJECT_DIR"] = str(project)
        child_env["PYTHONNOUSERSITE"] = "1"
        proc = subprocess.run(
            [str(py), str(worker_py), str(payload_path)],
            capture_output=True,
            text=True,
            env=child_env,
            cwd=str(tmp_path),
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "DFN sidecar failed").strip()
            raise RuntimeError(
                "DeepFilterNet sidecar failed. "
                f"Install AI runtime for DeepFilterNet from Model Browser. Detail: {err[-700:]}"
            )
        if not out_wav.is_file():
            raise RuntimeError("DeepFilterNet sidecar produced no output WAV")
        wav, sr = sf.read(str(out_wav), always_2d=True)
        out = wav.T.astype(np.float32)
        if int(sr) != int(sample_rate):
            raise RuntimeError(
                f"DeepFilterNet sidecar sample-rate mismatch: got {int(sr)} Hz, "
                f"expected {int(sample_rate)} Hz (fail-loud; no silent re-resample)."
            )
        if out.shape[0] != pcm.shape[0]:
            raise RuntimeError(
                f"DeepFilterNet sidecar channel mismatch: got {out.shape[0]}, "
                f"expected {pcm.shape[0]}."
            )
        if out.shape[1] > pcm.shape[1]:
            out = out[:, : pcm.shape[1]]
        elif out.shape[1] < pcm.shape[1]:
            out = np.pad(out, ((0, 0), (0, pcm.shape[1] - out.shape[1])))
        if out.dtype != np.float32:
            out = out.astype(np.float32, copy=False)
        return out


def denoise_pcm(
    pcm: np.ndarray,
    *,
    sample_rate: int,
    strength: float = 1.0,
) -> np.ndarray:
    from groovy.registry.runtimes import dfn_sidecar_enabled

    if dfn_sidecar_enabled():
        return _denoise_pcm_sidecar(pcm, sample_rate=sample_rate, strength=strength)

    # Legacy in-process only when flag off and packages already present — never install here.
    try:
        return _denoise_pcm_inprocess(pcm, sample_rate=sample_rate, strength=strength)
    except ImportError as exc:
        raise RuntimeError(
            "Install AI runtime for DeepFilterNet "
            "(enable GROOVY_DFN_SIDECAR=1 — DeepFilterNet is not pip-installed into studio .venv)."
        ) from exc
