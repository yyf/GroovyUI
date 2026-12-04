"""Torchaudio compatibility shims + DeepFilterNet availability (sidecar-aware)."""

from __future__ import annotations

import os
import sys
import types
from dataclasses import dataclass
from pathlib import Path


@dataclass
class _AudioMetaData:
    sample_rate: int
    num_frames: int = 0
    num_channels: int = 1


def ensure_deepfilter_importable() -> None:
    """Patch torchaudio so DeepFilterNet's ``df.io`` can import on modern wheels.

    Recent torchaudio dropped ``AudioMetaData`` / ``torchaudio.backend``; DeepFilterNet
    still imports them. Call this before ``import df.enhance`` (in-process or sidecar).
    """
    import torchaudio as ta

    if not hasattr(ta, "AudioMetaData"):
        ta.AudioMetaData = _AudioMetaData  # type: ignore[attr-defined]

    if not hasattr(ta, "info"):

        def info(path: str, **kwargs: object) -> _AudioMetaData:
            wav, sr = ta.load(path)
            channels = wav.shape[0] if wav.ndim > 1 else 1
            return _AudioMetaData(sample_rate=sr, num_frames=wav.shape[-1], num_channels=channels)

        ta.info = info  # type: ignore[attr-defined]

    if "torchaudio.backend.common" not in sys.modules:
        common = types.ModuleType("torchaudio.backend.common")
        common.AudioMetaData = _AudioMetaData
        backend = types.ModuleType("torchaudio.backend")
        backend.common = common
        sys.modules["torchaudio.backend.common"] = common
        sys.modules["torchaudio.backend"] = backend


def deepfilternet_available_inprocess() -> bool:
    try:
        ensure_deepfilter_importable()
        import df.enhance  # noqa: F401

        return True
    except ImportError:
        return False


def _project_dir() -> Path:
    override = os.environ.get("GROOVY_PROJECT_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return Path.cwd().resolve()


def deepfilternet_available() -> bool:
    """True when Denoise Real path can run (sidecar preferred)."""
    try:
        from groovy.registry.runtimes import dfn_sidecar_enabled
        from groovy.registry.runtime_provision import dfn_runtime_ready
    except ImportError:
        return deepfilternet_available_inprocess()

    if dfn_sidecar_enabled():
        return dfn_runtime_ready(_project_dir())
    return deepfilternet_available_inprocess()
