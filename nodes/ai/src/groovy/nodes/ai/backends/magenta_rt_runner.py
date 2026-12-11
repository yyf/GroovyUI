"""Magenta RealTime 2 — offline chunked text→music (mrt2_small).

Upstream is a live streaming model; GroovyUI uses fixed-length offline generation
into cached PCM (patch-bay audition), not an in-editor live audio callback.

MRT2 takes MIDI note conditioning and emits audio. It does not emit MIDI.

Compatible with ``magenta-rt`` 3.x public exports:
``MagentaRTStdMlxfn``, ``MagentaRTMlx``, ``MagentaRTJax``.

Weights stay project-scoped under ``.groovy/models/mrt2_small`` (never Magenta's
default ``~/Documents/Magenta``). First Real render (or ``ensure_magenta_rt_assets``)
pulls MusicCoCa / SpectroStream + ``mrt2_small`` from Hugging Face into that dir.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import signal

NATIVE_SAMPLE_RATE = 48_000
# SpectroStream / Magenta RT codec frame rate.
FRAMES_PER_SECOND = 25
# One second of context per generate() call (matches upstream CLI default pace).
CHUNK_FRAMES = 25
MAX_SECONDS = 30.0
REGISTRY_MODEL_ID = "mrt2_small"
MRT_SIZE = "mrt2_small"

HF_REPO_ID = "google/magenta-realtime-2"
HF_REVISION = "mrt2-2.1.0"


def _resolve_hf_token() -> str | None:
    for key in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"):
        env = os.environ.get(key, "").strip()
        if env:
            return env
    project = os.environ.get("GROOVY_PROJECT_DIR", "").strip()
    if not project:
        return None
    try:
        from groovy.registry.studio_settings import StudioSettingsStore

        return StudioSettingsStore(Path(project)).hf_token()
    except Exception:
        return None


def _project_dir() -> Path:
    project = os.environ.get("GROOVY_PROJECT_DIR", "").strip()
    if project:
        return Path(project).expanduser().resolve()
    return Path.cwd().resolve()


def magenta_model_root() -> Path:
    """Project-local Magenta asset root (``.groovy/models/mrt2_small``)."""
    override = os.environ.get("GROOVY_MAGENTA_RT_ROOT", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return _project_dir() / ".groovy" / "models" / REGISTRY_MODEL_ID


def configure_magenta_home(root: Path | None = None) -> Path:
    """Point magenta-rt path helpers at the project model dir (not ~/Documents)."""
    dest = root or magenta_model_root()
    dest.mkdir(parents=True, exist_ok=True)
    from magenta_rt import paths

    paths.set_magenta_home(dest)
    return dest


def _dir_nonempty(path: Path) -> bool:
    return path.is_dir() and any(path.iterdir())


def _mlxfn_ready(home: Path) -> bool:
    model_dir = home / "models" / MRT_SIZE
    return (model_dir / f"{MRT_SIZE}.mlxfn").is_file() and (
        model_dir / f"{MRT_SIZE}_state.safetensors"
    ).is_file()


def _checkpoint_ready(home: Path) -> bool:
    return (home / "checkpoints" / f"{MRT_SIZE}.safetensors").is_file()


def _resources_ready(home: Path) -> bool:
    return _dir_nonempty(home / "resources" / "musiccoca") and _dir_nonempty(
        home / "resources" / "spectrostream"
    )


def magenta_rt_assets_ready(home: Path | None = None) -> bool:
    """True when Magenta home has resources + (mlxfn or safetensors) for mrt2_small.

    Does not import ``magenta_rt`` — safe to call in CI without the optional dep.
    """
    root = home if home is not None else magenta_model_root()
    return _resources_ready(root) and (_mlxfn_ready(root) or _checkpoint_ready(root))


def ensure_magenta_rt_assets() -> Path:
    """Download Magenta shared resources + mrt2_small into the project model dir.

    Mirrors ``mrt models init`` + ``mrt models download mrt2_small`` (and checkpoint
    fallback), but targets ``.groovy/models/mrt2_small`` instead of ~/Documents.
    """
    home = configure_magenta_home()

    if magenta_rt_assets_ready(home):
        return home

    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise RuntimeError(
            "huggingface_hub is required to download Magenta RealTime weights. "
            "Install mrt2_small from Model Browser (Cmd+K)."
        ) from exc

    token = _resolve_hf_token()
    if token:
        os.environ.setdefault("HF_TOKEN", token)
        os.environ.setdefault("HUGGING_FACE_HUB_TOKEN", token)

    patterns: list[str] = []
    if not _resources_ready(home):
        patterns.extend(
            [
                "resources/musiccoca/**",
                "resources/spectrostream/**",
            ]
        )
    if not _mlxfn_ready(home):
        patterns.append(f"models/{MRT_SIZE}/**")
    # Checkpoint fallback for MagentaRTMlx / MagentaRTJax when mlxfn is absent.
    if not _mlxfn_ready(home) and not _checkpoint_ready(home):
        patterns.append(f"checkpoints/{MRT_SIZE}.safetensors")

    if not patterns:
        return home

    try:
        # Public CC-BY weights: token optional. Only pass a real token when present
        # (token=True would require a local `hf auth login`).
        snapshot_download(
            repo_id=HF_REPO_ID,
            revision=HF_REVISION,
            local_dir=str(home),
            allow_patterns=patterns,
            token=token if token else None,
        )
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "Failed to download Magenta RealTime 2 Small assets from Hugging Face "
            f"({HF_REPO_ID}@{HF_REVISION}) into {home}. "
            "Check network / HF access (Settings HF token if needed), then retry Render. "
            f"Details: {exc}"
        ) from exc

    if not magenta_rt_assets_ready(home):
        raise RuntimeError(
            "Magenta RealTime assets are still incomplete after download. "
            f"Expected resources + models/{MRT_SIZE} (or checkpoints/{MRT_SIZE}.safetensors) "
            f"under {home}."
        )
    return home


@lru_cache(maxsize=1)
def _load_system():
    """Prefer MLX on Apple Silicon (mlxfn → Python MLX → JAX), matching upstream CLI."""
    import platform

    ensure_magenta_rt_assets()

    errors: list[str] = []
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        # Upstream ``mrt mlx generate`` defaults to exported .mlxfn.
        try:
            from magenta_rt import MagentaRTStdMlxfn

            return MagentaRTStdMlxfn(size=MRT_SIZE), "mlxfn"
        except Exception as exc:  # noqa: BLE001 — surface install/download failures
            errors.append(f"MLXfn: {exc}")
        try:
            from magenta_rt import MagentaRTMlx

            return MagentaRTMlx(size=MRT_SIZE), "mlx"
        except Exception as exc:  # noqa: BLE001
            errors.append(f"MLX: {exc}")

    try:
        from magenta_rt import MagentaRTJax

        return MagentaRTJax(size=MRT_SIZE), "jax"
    except Exception as exc:  # noqa: BLE001
        errors.append(f"JAX: {exc}")

    detail = "; ".join(errors) if errors else "magenta_rt is not installed"
    raise RuntimeError(
        "Magenta RealTime 2 Small inference is not ready. "
        f"Install {REGISTRY_MODEL_ID} from Model Browser (Cmd+K) "
        "(requires magenta-rt[mlx] on Apple Silicon), then retry Render "
        "so GroovyUI can fetch Magenta weights into .groovy/models/mrt2_small. "
        f"Details: {detail}"
    )


def _as_planar(samples: np.ndarray) -> np.ndarray:
    """Normalize Magenta Waveform.samples ([nsamp, nch]) to (channels, frames) float64."""
    arr = np.asarray(samples, dtype=np.float64)
    if arr.ndim == 1:
        return arr.reshape(1, -1)
    if arr.ndim != 2:
        raise RuntimeError(f"Unexpected Magenta waveform shape: {arr.shape}")
    # Magenta Waveform is [nsamp, nch]; GroovyUI PCM is (channels, frames).
    if arr.shape[1] in (1, 2) and arr.shape[1] < arr.shape[0]:
        return arr.T
    if arr.shape[0] in (1, 2) and arr.shape[0] < arr.shape[1]:
        return arr
    if arr.shape[0] <= 8:
        return arr
    return arr.T


NOTE_OFF = 0
NOTE_CONTINUATION = 1
NOTE_ONSET = 2
CFG_NOTES_FOLLOW = 2.4


def midi_note_frames(
    midi: object,
    *,
    frames: int,
    fps: float = FRAMES_PER_SECOND,
) -> tuple[list[list[int]], list[int] | None, float]:
    """Turn a cached SMF into 25 Hz Magenta note tokens.

    Returns ``(pianoroll_frames, drum_frames_or_none, duration_seconds)``.
    Pitched notes use onset (2), continuation (1), and off (0). Drum-channel
    notes drive the separate drums token when the file contains any.
    """
    from pathlib import Path

    from pretty_midi import PrettyMIDI

    path = getattr(midi, "path", None)
    if not path or not Path(str(path)).is_file():
        raise RuntimeError(
            "Magenta RealTime 2 MIDI conditioning needs the cached MIDI file."
        )
    pm = PrettyMIDI(str(path))
    duration = float(pm.get_end_time() or 0.0)
    frame_count = max(1, int(frames))
    notes = [[NOTE_OFF] * 128 for _ in range(frame_count)]
    drums: list[int] | None = None
    has_drums = any(inst.is_drum and inst.notes for inst in pm.instruments)
    if has_drums:
        drums = [0] * frame_count

    frame_dur = 1.0 / float(fps)
    for inst in pm.instruments:
        for note in inst.notes:
            pitch = int(note.pitch)
            if pitch < 0 or pitch > 127:
                continue
            start = float(note.start)
            end = float(note.end)
            if end <= start:
                continue
            first = max(0, int(np.floor(start * fps)))
            last = min(frame_count, int(np.ceil(end * fps)))
            if inst.is_drum:
                if drums is None:
                    drums = [0] * frame_count
                for frame in range(first, last):
                    frame_start = frame * frame_dur
                    frame_end = frame_start + frame_dur
                    if start < frame_end and end > frame_start:
                        drums[frame] = 1
                continue
            for frame in range(first, last):
                frame_start = frame * frame_dur
                frame_end = frame_start + frame_dur
                if not (start < frame_end and end > frame_start):
                    continue
                onset = frame_start <= start < frame_end
                notes[frame][pitch] = NOTE_ONSET if onset else NOTE_CONTINUATION
    return notes, drums, duration


def generate_from_text(
    prompt: str,
    *,
    sample_rate: int,
    seconds_total: float = 4.0,
    seed: int | None = None,  # noqa: ARG001 — reserved; upstream API may ignore
    midi: object | None = None,
) -> np.ndarray:
    from magenta_rt.config import DRUM_PIANOROLL, MUSICCOCA, PIANOROLL_WITH_ONSETS

    # Ensure path override before any magenta_rt path reads inside generate/load.
    configure_magenta_home()
    mrt, _backend = _load_system()
    style = mrt.embed_style(prompt or "ambient instrumental pads", use_mapper=True)
    duration = float(np.clip(seconds_total, 1.0, MAX_SECONDS))
    note_frames: list[list[int]] | None = None
    drum_frames: list[int] | None = None
    if midi is not None and int(getattr(midi, "frame_count", 0) or 0) > 0:
        preview_frames = max(1, int(round(MAX_SECONDS * FRAMES_PER_SECOND)))
        note_frames, drum_frames, _midi_duration = midi_note_frames(
            midi, frames=preview_frames
        )
        # Keep the GenerateAudio seconds_total length; MIDI only supplies notes.
        duration = float(np.clip(duration, 1.0, MAX_SECONDS))
    frames_needed = max(1, int(round(duration * FRAMES_PER_SECOND)))
    if note_frames is not None and len(note_frames) < frames_needed:
        pad = frames_needed - len(note_frames)
        note_frames = note_frames + [[NOTE_OFF] * 128 for _ in range(pad)]
        if drum_frames is not None:
            drum_frames = drum_frames + [0] * pad

    chunks: list[np.ndarray] = []
    state = None
    generated = 0
    while generated < frames_needed:
        conditioning: dict = {MUSICCOCA.key: style}
        cfg_scales = None
        if note_frames is None:
            n_frames = min(CHUNK_FRAMES, frames_needed - generated)
        else:
            notes = note_frames[generated]
            drums = None if drum_frames is None else drum_frames[generated]
            n_frames = 1
            while generated + n_frames < frames_needed:
                nxt = generated + n_frames
                same_notes = note_frames[nxt] == notes
                same_drums = drum_frames is None or drum_frames[nxt] == drums
                if not (same_notes and same_drums):
                    break
                n_frames += 1
            conditioning[PIANOROLL_WITH_ONSETS.key] = list(notes)
            if drums is not None:
                conditioning[DRUM_PIANOROLL.key] = [int(drums)]
            cfg_scales = {"notes": CFG_NOTES_FOLLOW}
        kwargs: dict = {
            "conditioning": conditioning,
            "frames": int(n_frames),
            "state": state,
        }
        if cfg_scales is not None:
            kwargs["cfg_scales"] = cfg_scales
        wav, state = mrt.generate(**kwargs)
        samples = getattr(wav, "samples", None)
        if samples is None:
            raise RuntimeError("Magenta RT generate() returned no waveform samples")
        planar = _as_planar(samples)
        chunks.append(planar)
        generated += int(n_frames)

    pcm = np.concatenate(chunks, axis=1)
    peak = float(np.max(np.abs(pcm))) if pcm.size else 0.0
    if peak > 1.0:
        pcm = pcm / peak

    if int(sample_rate) != NATIVE_SAMPLE_RATE:
        target_len = max(1, int(pcm.shape[-1] * sample_rate / NATIVE_SAMPLE_RATE))
        pcm = np.stack(
            [signal.resample(ch, target_len).astype(np.float64) for ch in pcm],
            axis=0,
        )
    return pcm
