"""Scope — offline CRT oscilloscope VIDEO bake (Y-T / X-Y)."""

from __future__ import annotations

from pathlib import Path

import pytest
from groovy.executor import Executor
from groovy.executor.media_io import ffprobe_available, probe_video_duration_seconds
from groovy.node import NODE_REGISTRY
from groovy.nodes.core import register_all as register_core
from groovy.schema.models import Link, NodeInstance, Workflow, WorkflowMetadata
from groovy.schema.validate import validate_workflow

register_core()


def _yt_workflow(**scope_widgets) -> Workflow:
    widgets = {
        "mode": "yt",
        "volts_div": 1.0,
        "time_div_ms": 5.0,
        "trigger_mode": "auto",
        "persistence": 0.3,
        "intensity": 1.0,
        "focus": 0.25,
        "width": 320,
        "height": 180,
        "fps": 12,
        "duration_sec": 1.0,
        "sample_rate": 48000,
        "grid": True,
    }
    widgets.update(scope_widgets)
    return Workflow(
        schema_version="1.0.0",
        groovy_version="0.1.0",
        id="scope-yt-test",
        metadata=WorkflowMetadata(title="Scope Y-T test"),
        nodes=[
            NodeInstance(
                id="osc",
                type="Oscillator",
                pos={"x": 0, "y": 0},
                widgets={
                    "waveform": "sine",
                    "frequency_hz": 220.0,
                    "amplitude_default": 0.7,
                    "duration_sec": 1.0,
                    "sample_rate": 48000,
                },
            ),
            NodeInstance(id="scope", type="Scope", pos={"x": 280, "y": 40}, widgets=widgets),
        ],
        links=[
            # Scope.audio = slot 6
            Link(id="l1", **{"from": ["osc", 0], "to": ["scope", 6], "type": "AUDIO"}),
        ],
    )


def _xy_workflow(**scope_widgets) -> Workflow:
    widgets = {
        "mode": "xy",
        "volts_div": 1.0,
        "volts_div_x": 1.0,
        "persistence": 0.5,
        "intensity": 1.05,
        "focus": 0.3,
        "width": 320,
        "height": 180,
        "fps": 12,
        "duration_sec": 1.0,
        "sample_rate": 48000,
        "grid": False,
    }
    widgets.update(scope_widgets)
    return Workflow(
        schema_version="1.0.0",
        groovy_version="0.1.0",
        id="scope-xy-test",
        metadata=WorkflowMetadata(title="Scope X-Y test"),
        nodes=[
            NodeInstance(
                id="osc-x",
                type="Oscillator",
                pos={"x": 0, "y": 0},
                widgets={
                    "waveform": "sine",
                    "frequency_hz": 110.0,
                    "amplitude_default": 0.8,
                    "duration_sec": 1.0,
                    "sample_rate": 48000,
                },
            ),
            NodeInstance(
                id="osc-y",
                type="Oscillator",
                pos={"x": 0, "y": 80},
                widgets={
                    "waveform": "sine",
                    "frequency_hz": 220.0,
                    "amplitude_default": 0.8,
                    "duration_sec": 1.0,
                    "sample_rate": 48000,
                },
            ),
            NodeInstance(id="scope", type="Scope", pos={"x": 280, "y": 40}, widgets=widgets),
        ],
        links=[
            # x_audio=3, y_audio=4
            Link(id="l1", **{"from": ["osc-x", 0], "to": ["scope", 3], "type": "AUDIO"}),
            Link(id="l2", **{"from": ["osc-y", 0], "to": ["scope", 4], "type": "AUDIO"}),
        ],
    )


def test_scope_look_and_control_choices() -> None:
    optional = NODE_REGISTRY["Scope"].INPUT_TYPES()["optional"]
    looks = optional["look"][1]["choices"]
    assert "Phosphor Green" in looks
    assert "Lissajous" in looks
    assert "Triggered Edge" in looks
    assert optional["mode"][1]["choices"] == ["yt", "xy"]
    assert optional["trigger_mode"][1]["choices"] == ["auto", "normal", "single"]
    assert optional["coupling"][1]["choices"] == ["dc", "ac"]
    assert "volts_div" in optional
    assert "time_div_ms" in optional
    assert "persistence" in optional


def test_scope_yt_validates() -> None:
    result = validate_workflow(_yt_workflow())
    assert result.valid, result.errors


def test_scope_xy_validates() -> None:
    result = validate_workflow(_xy_workflow())
    assert result.valid, result.errors


def test_scope_yt_bakes_video(tmp_path: Path) -> None:
    if not ffprobe_available():
        pytest.skip("ffprobe required")
    workflow = _yt_workflow()
    ex = Executor(tmp_path)
    result = ex.execute(workflow, target_nodes=["scope"])
    assert result.status == "completed", result.error
    out = result.outputs["scope"]
    assert out.get("type") == "VIDEO"
    path = tmp_path / out["path"]
    assert path.is_file()
    assert path.stat().st_size > 1000
    duration = probe_video_duration_seconds(path)
    assert duration is not None
    assert 0.7 <= duration <= 1.4


def test_scope_xy_bakes_video(tmp_path: Path) -> None:
    if not ffprobe_available():
        pytest.skip("ffprobe required")
    workflow = _xy_workflow(look="Lissajous")
    ex = Executor(tmp_path)
    result = ex.execute(workflow, target_nodes=["scope"])
    assert result.status == "completed", result.error
    out = result.outputs["scope"]
    assert out.get("type") == "VIDEO"
    path = tmp_path / out["path"]
    assert path.is_file()
    assert path.stat().st_size > 1000


def test_scope_ac_coupling_bakes(tmp_path: Path) -> None:
    if not ffprobe_available():
        pytest.skip("ffprobe required")
    workflow = _yt_workflow(coupling="ac", look="AC Couple")
    ex = Executor(tmp_path)
    result = ex.execute(workflow, target_nodes=["scope"])
    assert result.status == "completed", result.error
