"""Stem Fission v1-Small separation for SeparateStems — MIT 4-stem peer."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

MODEL_ID = "stem-fission-v1-small"
PRETRAINED_NAME = "v1-Small"


def _torch() -> Any:
    import torch

    return torch


def _device_and_dtype() -> tuple[str, Any]:
    torch = _torch()
    if torch.cuda.is_available():
        return "cuda", torch.bfloat16
    if getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        # Official CLI defaults CPU when CUDA is missing; GroovyUI opts into MPS on Mac.
        # bf16 is the CUDA memory path; MPS stays fp32 (library non-CUDA default).
        return "mps", torch.float32
    return "cpu", torch.float32


def _weights_dir() -> Path | None:
    project = os.environ.get("GROOVY_PROJECT_DIR")
    if not project:
        return None
    model_dir = Path(project) / ".groovy" / "models" / MODEL_ID
    if model_dir.is_dir():
        return model_dir
    return None


@lru_cache(maxsize=1)
def _load_separator():
    from stem_fission import StemSeparator

    device, dtype = _device_and_dtype()
    kwargs: dict[str, object] = {
        "device": device,
        "dtype": dtype,
    }
    weights_dir = _weights_dir()
    if weights_dir is not None:
        kwargs["weights_dir"] = weights_dir
    return StemSeparator.from_pretrained(PRETRAINED_NAME, **kwargs)


def _fold_channels(channels: np.ndarray, *, target_channels: int) -> np.ndarray:
    if channels.ndim == 1:
        channels = channels.reshape(1, -1)
    if channels.shape[0] == target_channels:
        return channels
    if target_channels == 1:
        return channels.mean(axis=0, keepdims=True)
    if channels.shape[0] == 1:
        return np.tile(channels, (target_channels, 1))
    return channels[:target_channels]


def separate_pcm_to_stems(
    pcm: np.ndarray,
    *,
    sample_rate: int,
    model_id: str = MODEL_ID,
) -> dict[str, np.ndarray]:
    if model_id != MODEL_ID:
        raise RuntimeError(f"Unsupported Stem Fission model: {model_id}")

    if pcm.ndim == 1:
        pcm = pcm.reshape(1, -1)
    if pcm.shape[0] > 2:
        raise RuntimeError("Stem Fission expects mono or stereo input")

    separator = _load_separator()
    waveform = _torch().from_numpy(np.ascontiguousarray(pcm.astype(np.float32)))
    stems = separator.separate(waveform, int(sample_rate))

    stem_pcm: dict[str, np.ndarray] = {}
    for name in ("vocals", "drums", "bass", "other"):
        tensor = stems.get(name)
        if tensor is None:
            stem_pcm[name] = np.zeros((pcm.shape[0], pcm.shape[1]), dtype=np.float64)
            continue
        channels = tensor.detach().cpu().numpy().astype(np.float64)
        folded = _fold_channels(channels, target_channels=pcm.shape[0])
        if folded.shape[1] > pcm.shape[1]:
            folded = folded[:, : pcm.shape[1]]
        elif folded.shape[1] < pcm.shape[1]:
            folded = np.pad(folded, ((0, 0), (0, pcm.shape[1] - folded.shape[1])))
        stem_pcm[name] = folded
    return stem_pcm
