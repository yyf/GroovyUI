from __future__ import annotations

import numpy as np
import pytest
from groovy.nodes.ai.backends.stem_fission_runner import (
    MODEL_ID,
    _fold_channels,
    separate_pcm_to_stems,
)
from groovy.nodes.ai.inference import MODEL_ID_TO_STEM_FISSION, _separate_stems_stub


def test_stem_fission_stub_differs_from_demucs() -> None:
    pcm = np.sin(np.linspace(0, 40, 2048)).reshape(1, -1)
    fission = _separate_stems_stub(pcm, model_id="stem-fission-v1-small")
    demucs = _separate_stems_stub(pcm, model_id="demucs-v4")
    assert set(fission) == {"vocals", "drums", "bass", "other"}
    assert not np.allclose(fission["vocals"], demucs["vocals"])


def test_stem_fission_model_id_is_registered() -> None:
    assert MODEL_ID in MODEL_ID_TO_STEM_FISSION


def test_fold_channels_mono_from_stereo() -> None:
    stereo = np.stack([np.ones(8), np.zeros(8)])
    mono = _fold_channels(stereo, target_channels=1)
    assert mono.shape == (1, 8)
    assert np.allclose(mono, 0.5)


def test_separate_pcm_rejects_multichannel() -> None:
    pcm = np.zeros((4, 32), dtype=np.float64)
    with pytest.raises(RuntimeError, match="mono or stereo"):
        separate_pcm_to_stems(pcm, sample_rate=44100)


def test_separate_pcm_uses_pretrained_small(monkeypatch: pytest.MonkeyPatch) -> None:
    torch = pytest.importorskip("torch")

    class FakeSeparator:
        def separate(self, waveform, sample_rate):
            assert waveform.shape[0] == 1
            assert sample_rate == 16000
            n = waveform.shape[1]
            stereo = torch.zeros(2, n)
            stereo[0] = 0.25
            stereo[1] = 0.75
            return {
                "vocals": stereo,
                "drums": stereo * 0.1,
                "bass": stereo * 0.2,
                "other": stereo * 0.3,
            }

    monkeypatch.setattr(
        "groovy.nodes.ai.backends.stem_fission_runner._load_separator",
        lambda: FakeSeparator(),
    )
    pcm = np.linspace(-0.2, 0.2, 64).reshape(1, -1)
    stems = separate_pcm_to_stems(pcm, sample_rate=16000)
    assert stems["vocals"].shape == (1, 64)
    assert np.allclose(stems["vocals"], 0.5)
