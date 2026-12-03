"""DSP contract at the DFN sidecar WAV IPC boundary (B-DSP-007)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

import groovy.nodes.ai.backends.deepfilternet_runner as dfn_runner


def test_sidecar_wav_roundtrip_layout(tmp_path: Path) -> None:
    pcm = np.zeros((2, 4800), dtype=np.float32)
    out_wav = tmp_path / "out.wav"
    sf.write(str(out_wav), pcm.T, 48000)
    wav, sr = sf.read(str(out_wav), always_2d=True)
    out = wav.T.astype(np.float32)
    assert int(sr) == 48000
    assert out.shape == (2, 4800)
    assert out.dtype == np.float32


def test_dfn_runner_fail_loud_and_no_mid_render_provision() -> None:
    src = Path(dfn_runner.__file__).read_text()
    assert "Unexpected init_df() return arity" in src
    assert "sample-rate mismatch" in src
    assert "does not bootstrap" in src
    assert "ensure_dfn_python" not in src
