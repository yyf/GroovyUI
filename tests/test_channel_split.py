"""ChannelSplit — multichannel AUDIO → mono L/R (…ch7) outlets."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from groovy.executor import Executor
from groovy.node import NODE_REGISTRY
from groovy.nodes.core import register_all as register_core
from groovy.schema.models import Workflow

register_core()


def _write_stereo(path: Path, *, sr: int = 48000, duration_s: float = 0.05) -> None:
    frames = int(sr * duration_s)
    t = np.linspace(0, duration_s, frames, endpoint=False)
    left = 0.25 * np.sin(2 * np.pi * 440.0 * t)
    right = 0.25 * np.sin(2 * np.pi * 880.0 * t)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, np.stack([left, right], axis=1), sr)


def _write_mono(path: Path, *, sr: int = 48000, duration_s: float = 0.05) -> None:
    frames = int(sr * duration_s)
    t = np.linspace(0, duration_s, frames, endpoint=False)
    mono = 0.25 * np.sin(2 * np.pi * 330.0 * t)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, mono, sr)


def test_channel_split_schema_stereo_first() -> None:
    node = NODE_REGISTRY["ChannelSplit"]
    assert node.RETURN_TYPES == tuple(["AUDIO"] * 8)
    assert node.OUTPUT_NAMES[0] == "L"
    assert node.OUTPUT_NAMES[1] == "R"
    described = node.describe()
    assert [o["name"] for o in described["outputs"]] == list(node.OUTPUT_NAMES)


def test_channel_split_stereo_true_mono_lr(tmp_path: Path) -> None:
    rel = "assets/samples/split-stereo.wav"
    _write_stereo(tmp_path / rel)

    # Load via ChannelConvert identity path: use a tiny graph that loads stereo as one buffer.
    # LoadAudio emits MULTI per-channel masked outs — feed ChannelMerge→ChannelSplit instead
    # so the split input is a true stereo buffer.
    workflow = Workflow.model_validate(
        {
            "schema_version": "1.0.0",
            "groovy_version": "0.1.0",
            "id": "test-channel-split-stereo",
            "metadata": {"title": "channel-split-stereo", "description": ""},
            "nodes": [
                {"id": "load", "type": "LoadAudio", "widgets": {"path": rel}},
                {
                    "id": "merge",
                    "type": "ChannelMerge",
                    "widgets": {"output_layout": "stereo"},
                },
                {"id": "split", "type": "ChannelSplit", "widgets": {"layout": "auto"}},
                {"id": "prev_l", "type": "PreviewAudio", "widgets": {}},
                {"id": "prev_r", "type": "PreviewAudio", "widgets": {}},
            ],
            "links": [
                {"id": "l0", "from": ["load", 0], "to": ["merge", 0], "type": "AUDIO"},
                {"id": "l1", "from": ["load", 1], "to": ["merge", 1], "type": "AUDIO"},
                {"id": "l2", "from": ["merge", 0], "to": ["split", 0], "type": "AUDIO"},
                {"id": "l3", "from": ["split", 0], "to": ["prev_l", 0], "type": "AUDIO"},
                {"id": "l4", "from": ["split", 1], "to": ["prev_r", 0], "type": "AUDIO"},
            ],
            "groups": [],
        }
    )

    result = Executor(tmp_path).execute(workflow, target_nodes=["prev_l", "prev_r"])
    assert result.status == "completed", result.error

    split_out = result.outputs["split"]
    assert split_out["type"] == "MULTI"
    slots = split_out["outputs"]
    assert len(slots) == 8
    assert slots[0]["type"] == "AUDIO" and slots[1]["type"] == "AUDIO"

    ex = Executor(tmp_path)
    left_buf, left_pcm = ex.cache.load_audio(slots[0]["cache_id"])
    right_buf, right_pcm = ex.cache.load_audio(slots[1]["cache_id"])
    assert left_buf.channels == 1
    assert right_buf.channels == 1
    assert left_buf.channel_layout == "mono"
    assert right_buf.channel_layout == "mono"
    assert left_pcm.shape[0] == 1 and right_pcm.shape[0] == 1
    # 440 Hz L vs 880 Hz R — peaks present and spectra differ via zero-crossing density
    assert float(np.max(np.abs(left_pcm))) > 0.05
    assert float(np.max(np.abs(right_pcm))) > 0.05
    left_zcr = float(np.mean(left_pcm[0, :-1] * left_pcm[0, 1:] < 0))
    right_zcr = float(np.mean(right_pcm[0, :-1] * right_pcm[0, 1:] < 0))
    assert right_zcr > left_zcr

    # Higher outlets exist but are silent pads for stereo input
    _, silent = ex.cache.load_audio(slots[2]["cache_id"])
    assert float(np.max(np.abs(silent))) < 1e-9


def test_channel_split_mono_on_l(tmp_path: Path) -> None:
    rel = "assets/samples/split-mono.wav"
    _write_mono(tmp_path / rel)
    workflow = Workflow.model_validate(
        {
            "schema_version": "1.0.0",
            "groovy_version": "0.1.0",
            "id": "test-channel-split-mono",
            "metadata": {"title": "channel-split-mono", "description": ""},
            "nodes": [
                {"id": "load", "type": "LoadAudio", "widgets": {"path": rel}},
                {"id": "split", "type": "ChannelSplit", "widgets": {}},
                {"id": "prev", "type": "PreviewAudio", "widgets": {}},
            ],
            "links": [
                {"id": "l0", "from": ["load", 0], "to": ["split", 0], "type": "AUDIO"},
                {"id": "l1", "from": ["split", 0], "to": ["prev", 0], "type": "AUDIO"},
            ],
            "groups": [],
        }
    )
    result = Executor(tmp_path).execute(workflow, target_nodes=["prev"])
    assert result.status == "completed", result.error
    slots = result.outputs["split"]["outputs"]
    ex = Executor(tmp_path)
    left_buf, left_pcm = ex.cache.load_audio(slots[0]["cache_id"])
    _, right_pcm = ex.cache.load_audio(slots[1]["cache_id"])
    assert left_buf.channels == 1
    assert float(np.max(np.abs(left_pcm))) > 0.05
    assert float(np.max(np.abs(right_pcm))) < 1e-9


def test_channel_split_roundtrip_merge(tmp_path: Path) -> None:
    rel = "assets/samples/split-roundtrip.wav"
    _write_stereo(tmp_path / rel)
    workflow = Workflow.model_validate(
        {
            "schema_version": "1.0.0",
            "groovy_version": "0.1.0",
            "id": "test-channel-split-roundtrip",
            "metadata": {"title": "roundtrip", "description": ""},
            "nodes": [
                {"id": "load", "type": "LoadAudio", "widgets": {"path": rel}},
                {"id": "merge_in", "type": "ChannelMerge", "widgets": {"output_layout": "stereo"}},
                {"id": "split", "type": "ChannelSplit", "widgets": {}},
                {"id": "merge_out", "type": "ChannelMerge", "widgets": {"output_layout": "stereo"}},
            ],
            "links": [
                {"id": "l0", "from": ["load", 0], "to": ["merge_in", 0], "type": "AUDIO"},
                {"id": "l1", "from": ["load", 1], "to": ["merge_in", 1], "type": "AUDIO"},
                {"id": "l2", "from": ["merge_in", 0], "to": ["split", 0], "type": "AUDIO"},
                {"id": "l3", "from": ["split", 0], "to": ["merge_out", 0], "type": "AUDIO"},
                {"id": "l4", "from": ["split", 1], "to": ["merge_out", 1], "type": "AUDIO"},
            ],
            "groups": [],
        }
    )
    result = Executor(tmp_path).execute(workflow, target_nodes=["merge_out"])
    assert result.status == "completed", result.error
    ex = Executor(tmp_path)
    _, pcm_in = ex.cache.load_audio(result.outputs["merge_in"]["cache_id"])
    _, pcm_out = ex.cache.load_audio(result.outputs["merge_out"]["cache_id"])
    assert pcm_in.shape == pcm_out.shape
    assert float(np.max(np.abs(pcm_in - pcm_out))) < 1e-9
