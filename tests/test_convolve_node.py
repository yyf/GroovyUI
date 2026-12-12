"""Tests for Convolve FIR / IR node."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from groovy.node import NODE_REGISTRY
from groovy.nodes.core import register_all as register_core
from groovy.nodes.core.nodes import _normalize_ir

register_core()


def test_convolve_registered() -> None:
    assert "Convolve" in NODE_REGISTRY
    schema = NODE_REGISTRY["Convolve"].describe()
    input_names = {s["name"] for s in schema["inputs"]}
    assert input_names == {"audio", "ir"}
    widgets = {w["name"]: w for w in schema.get("widgets", [])}
    assert widgets["wet"]["default"] == 1.0
    assert widgets["normalize_ir"]["default"] == "peak"


def test_normalize_ir_peak_and_energy() -> None:
    ir = np.array([[0.25, -0.5]], dtype=np.float32)
    peaked = _normalize_ir(ir, "peak")
    assert float(np.max(np.abs(peaked))) == pytest.approx(1.0)
    energy = _normalize_ir(ir, "energy")
    assert float(np.sqrt(np.sum(np.square(energy)))) == pytest.approx(1.0)
    raw = _normalize_ir(ir, "none")
    np.testing.assert_array_equal(raw, ir)


def _write_mono(path: Path, pcm: np.ndarray, sr: int = 48000) -> None:
    sf.write(path, np.asarray(pcm, dtype=np.float32), sr)


def _execute_convolve(
    tmp_path: Path,
    *,
    audio: np.ndarray,
    ir: np.ndarray,
    widgets: dict | None = None,
    ir_sr: int = 48000,
    audio_sr: int = 48000,
    ir_stereo: bool = False,
    audio_stereo: bool = False,
):
    from groovy.executor import Executor
    from groovy.schema.models import Workflow

    project = tmp_path / "project"
    project.mkdir()
    audio_path = project / "dry.wav"
    ir_path = project / "ir.wav"
    if audio_stereo:
        sf.write(audio_path, np.stack([audio, audio], axis=1), audio_sr)
    else:
        _write_mono(audio_path, audio, audio_sr)
    if ir_stereo:
        sf.write(ir_path, np.stack([ir, ir], axis=1), ir_sr)
    else:
        _write_mono(ir_path, ir, ir_sr)
    data = {
        "schema_version": "1.0.0",
        "groovy_version": "0.1.0",
        "id": "convolve-unit",
        "metadata": {"title": "Convolve unit"},
        "nodes": [
            {"id": "n1", "type": "LoadAudio", "pos": {"x": 0, "y": 0}, "widgets": {"path": "dry.wav"}},
            {"id": "n2", "type": "LoadAudio", "pos": {"x": 0, "y": 140}, "widgets": {"path": "ir.wav"}},
            {
                "id": "n3",
                "type": "Convolve",
                "pos": {"x": 240, "y": 40},
                "widgets": widgets or {"wet": 1, "ir_gain": 1, "normalize_ir": "none"},
            },
            {"id": "n4", "type": "PreviewAudio", "pos": {"x": 480, "y": 40}, "widgets": {}},
        ],
        "links": [
            {"id": "l1", "from": ["n1", 0], "to": ["n3", 0], "type": "AUDIO"},
            {"id": "l2", "from": ["n2", 0], "to": ["n3", 1], "type": "AUDIO"},
            {"id": "l3", "from": ["n3", 0], "to": ["n4", 0], "type": "AUDIO"},
        ],
        "groups": [],
        "view": {"zoom": 1.0, "pan": {"x": 0, "y": 0}},
    }
    workflow = Workflow.model_validate(data)
    return Executor(project).execute(workflow, target_nodes=["n3", "n4"]), project


def test_unit_impulse_is_identity(tmp_path: Path) -> None:
    dry = np.linspace(-0.4, 0.4, 64, dtype=np.float32)
    ir = np.array([1.0], dtype=np.float32)
    out, project = _execute_convolve(tmp_path, audio=dry, ir=ir)
    assert out.status == "completed", out.error
    cache_id = out.outputs["n3"]["cache_id"]
    from groovy.executor.cache import CacheStore

    _, pcm = CacheStore(project).load_audio(cache_id)
    np.testing.assert_allclose(pcm[0], dry, atol=1e-4)
    assert out.outputs["n4"]["type"] == "AUDIO"


def test_delayed_impulse_shifts_and_extends_tail(tmp_path: Path) -> None:
    dry = np.array([0.2, 0.4, 0.6, 0.8], dtype=np.float32)
    ir = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    out, project = _execute_convolve(tmp_path, audio=dry, ir=ir)
    assert out.status == "completed", out.error
    from groovy.executor.cache import CacheStore

    _, pcm = CacheStore(project).load_audio(out.outputs["n3"]["cache_id"])
    assert pcm.shape[1] == 6
    np.testing.assert_allclose(pcm[0, :2], 0.0, atol=1e-4)
    np.testing.assert_allclose(pcm[0, 2:6], dry, atol=1e-4)


def test_wet_zero_is_dry_passthrough(tmp_path: Path) -> None:
    dry = np.array([0.1, -0.2, 0.3], dtype=np.float32)
    ir = np.array([1.0, 0.5, 0.25], dtype=np.float32)
    out, project = _execute_convolve(
        tmp_path,
        audio=dry,
        ir=ir,
        widgets={"wet": 0, "ir_gain": 1, "normalize_ir": "none"},
    )
    assert out.status == "completed", out.error
    from groovy.executor.cache import CacheStore

    _, pcm = CacheStore(project).load_audio(out.outputs["n3"]["cache_id"])
    assert pcm.shape[1] == 3
    np.testing.assert_allclose(pcm[0], dry, atol=1e-4)


def test_sample_rate_mismatch_errors(tmp_path: Path) -> None:
    out, _ = _execute_convolve(
        tmp_path,
        audio=np.array([0.1, 0.2], dtype=np.float32),
        ir=np.array([1.0], dtype=np.float32),
        audio_sr=48000,
        ir_sr=44100,
    )
    assert out.status != "completed"
    assert "Sample rate mismatch" in (out.error or "")


def test_mono_ir_applies_to_stereo(tmp_path: Path) -> None:
    from groovy.executor import Executor
    from groovy.executor.cache import CacheStore
    from groovy.schema.models import Workflow

    dry = np.array([0.5, -0.25, 0.125], dtype=np.float32)
    ir = np.array([1.0], dtype=np.float32)
    project = tmp_path / "project"
    project.mkdir()
    sf.write(project / "dry.wav", np.stack([dry, dry], axis=1), 48000)
    _write_mono(project / "ir.wav", ir)
    data = {
        "schema_version": "1.0.0",
        "groovy_version": "0.1.0",
        "id": "convolve-stereo",
        "metadata": {"title": "Convolve stereo"},
        "nodes": [
            {"id": "n1", "type": "LoadAudio", "pos": {"x": 0, "y": 0}, "widgets": {"path": "dry.wav"}},
            {"id": "n3", "type": "ChannelMerge", "pos": {"x": 200, "y": 20}, "widgets": {"output_layout": "stereo"}},
            {"id": "n4", "type": "LoadAudio", "pos": {"x": 0, "y": 180}, "widgets": {"path": "ir.wav"}},
            {
                "id": "n5",
                "type": "Convolve",
                "pos": {"x": 420, "y": 40},
                "widgets": {"wet": 1, "ir_gain": 1, "normalize_ir": "none"},
            },
        ],
        "links": [
            {"id": "l1", "from": ["n1", 0], "to": ["n3", 0], "type": "AUDIO"},
            {"id": "l2", "from": ["n1", 1], "to": ["n3", 1], "type": "AUDIO"},
            {"id": "l3", "from": ["n3", 0], "to": ["n5", 0], "type": "AUDIO"},
            {"id": "l4", "from": ["n4", 0], "to": ["n5", 1], "type": "AUDIO"},
        ],
        "groups": [],
        "view": {"zoom": 1.0, "pan": {"x": 0, "y": 0}},
    }
    out = Executor(project).execute(Workflow.model_validate(data), target_nodes=["n5"])
    assert out.status == "completed", out.error
    _, pcm = CacheStore(project).load_audio(out.outputs["n5"]["cache_id"])
    assert pcm.shape[0] == 2
    np.testing.assert_allclose(pcm[0], dry, atol=1e-4)
    np.testing.assert_allclose(pcm[1], dry, atol=1e-4)


def test_channel_mismatch_errors(tmp_path: Path) -> None:
    out, _ = _execute_convolve(
        tmp_path,
        audio=np.array([0.1, 0.2], dtype=np.float32),
        ir=np.array([1.0], dtype=np.float32),
        ir_stereo=True,
    )
    assert out.status != "completed"
    assert "IR channel count" in (out.error or "")
