"""Tests for Compressor / Limiter / Gate dynamics nodes."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from groovy.executor import Executor
from groovy.node import NODE_REGISTRY
from groovy.nodes.core import register_all as register_core
from groovy.nodes.core.modular_synth import (
    compressor_gain,
    follow_envelope,
    gate_target_gain,
    limiter_gain,
)
from groovy.schema.models import Workflow

register_core()


def test_dynamics_nodes_registered() -> None:
    for name in ("Compressor", "Limiter", "Gate"):
        assert name in NODE_REGISTRY
        schema = NODE_REGISTRY[name].describe()
        assert schema["inputs"][0]["name"] == "audio"
        assert schema["outputs"][0]["type"] == "AUDIO"


def test_compressor_gain_reduces_above_threshold() -> None:
    env = np.array([0.1, 0.5], dtype=np.float64)
    gain = compressor_gain(env, threshold_db=-12.0, ratio=4.0, makeup_db=0.0)
    assert gain[0] == pytest.approx(1.0, rel=1e-4)
    assert gain[1] < 1.0


def test_limiter_gain_holds_ceiling() -> None:
    env = np.array([0.2, 1.0], dtype=np.float64)
    gain = limiter_gain(env, ceiling_db=-6.0)
    ceiling = 10 ** (-6.0 / 20.0)
    assert gain[0] == pytest.approx(1.0)
    assert env[1] * gain[1] == pytest.approx(ceiling, rel=1e-6)


def test_gate_closes_below_threshold() -> None:
    env = np.array([0.001, 0.5], dtype=np.float64)
    gain = gate_target_gain(env, threshold_db=-20.0, range_db=-60.0)
    assert gain[0] == pytest.approx(10 ** (-60.0 / 20.0))
    assert gain[1] == pytest.approx(1.0)


def _osc_to_node(tmp_path: Path, node_type: str, widgets: dict) -> tuple:
    project = tmp_path / node_type.lower()
    project.mkdir()
    data = {
        "schema_version": "1.0.0",
        "groovy_version": "0.1.0",
        "id": f"{node_type}-unit",
        "metadata": {"title": node_type},
        "nodes": [
            {
                "id": "n1",
                "type": "Oscillator",
                "pos": {"x": 0, "y": 0},
                "widgets": {
                    "waveform": "sine",
                    "frequency_hz": 220,
                    "amplitude_default": 0.9,
                    "duration_sec": 0.2,
                    "sample_rate": 48000,
                },
            },
            {"id": "n2", "type": node_type, "pos": {"x": 240, "y": 0}, "widgets": widgets},
            {"id": "n3", "type": "PreviewAudio", "pos": {"x": 480, "y": 0}, "widgets": {}},
        ],
        "links": [
            {"id": "l1", "from": ["n1", 0], "to": ["n2", 0], "type": "AUDIO"},
            {"id": "l2", "from": ["n2", 0], "to": ["n3", 0], "type": "AUDIO"},
        ],
        "groups": [],
        "view": {"zoom": 1.0, "pan": {"x": 0, "y": 0}},
    }
    out = Executor(project).execute(Workflow.model_validate(data), target_nodes=["n1", "n2", "n3"])
    return out, project


def test_compressor_lowers_loud_oscillator(tmp_path: Path) -> None:
    out, project = _osc_to_node(
        tmp_path,
        "Compressor",
        {"threshold_db": -18, "ratio": 8, "attack_ms": 1, "release_ms": 40, "makeup_db": 0},
    )
    assert out.status == "completed", out.error
    from groovy.executor.cache import CacheStore

    cache = CacheStore(project)
    _, dry = cache.load_audio(out.outputs["n1"]["cache_id"])
    _, wet = cache.load_audio(out.outputs["n2"]["cache_id"])
    assert wet.shape == dry.shape
    assert float(np.max(np.abs(wet))) < float(np.max(np.abs(dry)))
    assert out.outputs["n3"]["type"] == "AUDIO"


def test_limiter_respects_ceiling(tmp_path: Path) -> None:
    out, project = _osc_to_node(
        tmp_path,
        "Limiter",
        {"ceiling_db": -6, "attack_ms": 0.2, "release_ms": 40},
    )
    assert out.status == "completed", out.error
    from groovy.executor.cache import CacheStore

    _, wet = CacheStore(project).load_audio(out.outputs["n2"]["cache_id"])
    ceiling = 10 ** (-6.0 / 20.0)
    assert float(np.max(np.abs(wet))) <= ceiling * 1.02


def test_gate_attenuates_quiet_signal(tmp_path: Path) -> None:
    project = tmp_path / "gate-quiet"
    project.mkdir()
    data = {
        "schema_version": "1.0.0",
        "groovy_version": "0.1.0",
        "id": "gate-quiet",
        "metadata": {"title": "Gate quiet"},
        "nodes": [
            {
                "id": "n1",
                "type": "Oscillator",
                "pos": {"x": 0, "y": 0},
                "widgets": {
                    "waveform": "sine",
                    "frequency_hz": 220,
                    "amplitude_default": 0.02,
                    "duration_sec": 0.15,
                    "sample_rate": 48000,
                },
            },
            {
                "id": "n2",
                "type": "Gate",
                "pos": {"x": 240, "y": 0},
                "widgets": {
                    "threshold_db": -20,
                    "range_db": -80,
                    "attack_ms": 1,
                    "release_ms": 20,
                },
            },
        ],
        "links": [{"id": "l1", "from": ["n1", 0], "to": ["n2", 0], "type": "AUDIO"}],
        "groups": [],
        "view": {"zoom": 1.0, "pan": {"x": 0, "y": 0}},
    }
    out = Executor(project).execute(Workflow.model_validate(data), target_nodes=["n1", "n2"])
    assert out.status == "completed", out.error
    from groovy.executor.cache import CacheStore

    cache = CacheStore(project)
    _, dry = cache.load_audio(out.outputs["n1"]["cache_id"])
    _, wet = cache.load_audio(out.outputs["n2"]["cache_id"])
    assert float(np.max(np.abs(wet))) < float(np.max(np.abs(dry))) * 0.2
    # Keep envelope helper imported so detector path stays covered.
    env = follow_envelope(np.abs(dry[0]), sample_rate=48000, attack_ms=1.0, release_ms=20.0)
    assert env.shape[0] == dry.shape[1]
