"""B-XPLAT-001: silence only for true video-only; fail loud on broken demux."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
import pytest
from groovy.executor.media_io import (
    count_audio_streams,
    demux_audio_or_stereo_silence,
    ffmpeg_available,
    ffprobe_available,
    has_audio_stream,
)
from groovy.schema import Link, NodeInstance, Workflow, WorkflowMetadata
from groovy.executor.engine import Executor

pytestmark = pytest.mark.skipif(
    not ffmpeg_available() or not ffprobe_available(),
    reason="ffmpeg/ffprobe not on PATH",
)


def _write_silent_mov(path: Path, *, seconds: float = 0.25) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=green:s=160x120:d={seconds}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def _write_av_mov(path: Path, *, seconds: float = 0.25) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=blue:s=160x120:d={seconds}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:duration={seconds}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_count_audio_streams_silent_is_zero(tmp_path: Path) -> None:
    video = tmp_path / "silent.mov"
    _write_silent_mov(video)
    assert count_audio_streams(video) == 0
    assert has_audio_stream(video) is False


def test_count_audio_streams_av_is_positive(tmp_path: Path) -> None:
    video = tmp_path / "av.mov"
    _write_av_mov(video)
    assert count_audio_streams(video) >= 1
    assert has_audio_stream(video) is True


def test_demux_silent_emits_stereo_zeros(tmp_path: Path) -> None:
    video = tmp_path / "silent.mov"
    _write_silent_mov(video, seconds=0.2)
    pcm, sr = demux_audio_or_stereo_silence(video)
    assert sr == 48_000
    assert pcm.shape[0] == 2
    assert float(np.max(np.abs(pcm))) == 0.0


def test_demux_av_monkeypatch_fail_does_not_silence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    video = tmp_path / "av.mov"
    _write_av_mov(video)

    def _boom(*_a, **_k):
        raise RuntimeError("forced demux failure")

    monkeypatch.setattr("groovy.executor.media_io.read_audio_pcm", _boom)
    with pytest.raises(RuntimeError, match="audio stream present"):
        demux_audio_or_stereo_silence(video)


def test_demux_missing_ffmpeg_fails_loud(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    video = tmp_path / "av.mov"
    _write_av_mov(video)

    def _boom(*_a, **_k):
        raise RuntimeError("forced demux failure")

    monkeypatch.setattr("groovy.executor.media_io.read_audio_pcm", _boom)
    monkeypatch.setattr("groovy.executor.media_io.ffmpeg_available", lambda: False)
    with pytest.raises(RuntimeError, match="ffmpeg is required"):
        demux_audio_or_stereo_silence(video)


def test_split_video_av_demux_fail_does_not_complete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    samples = tmp_path / "assets" / "samples"
    video = samples / "av.mov"
    _write_av_mov(video)

    def _boom(*_a, **_k):
        raise RuntimeError("forced demux failure")

    monkeypatch.setattr("groovy.executor.media_io.read_audio_pcm", _boom)

    workflow = Workflow(
        schema_version="1.0.0",
        groovy_version="0.0.0",
        id="split-av-fail",
        metadata=WorkflowMetadata(title="split-av-fail"),
        nodes=[
            NodeInstance(
                id="n0",
                type="LoadVideo",
                pos={"x": 0, "y": 0},
                widgets={"path": "assets/samples/av.mov"},
            ),
            NodeInstance(id="n1", type="SplitVideo", pos={"x": 200, "y": 0}, widgets={}),
        ],
        links=[Link(id="l0", **{"from": ["n0", 0], "to": ["n1", 0], "type": "VIDEO"})],
    )
    out = Executor(tmp_path).execute(workflow, target_nodes=["n1"])
    assert out.status == "failed"
    assert out.error
    assert "audio stream present" in out.error or "forced demux" in out.error
