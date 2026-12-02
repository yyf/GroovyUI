"""BatchPrompt + SaveVideo PING orchestration for offline prompt A/B."""

from __future__ import annotations

from pathlib import Path

import pytest
from groovy.executor import Executor
from groovy.executor.batch import (
    find_prompt_batch_driver,
    parse_batch_prompts,
    run_prompt_batch,
)
from groovy.executor.ping import PingEvent
from groovy.node import NODE_REGISTRY
from groovy.nodes.core import register_all
from groovy.schema.models import Link, NodeInstance, Workflow, WorkflowMetadata
from groovy.schema.validate import validate_workflow

register_all()


def test_parse_batch_prompts_separator_and_lines() -> None:
    assert parse_batch_prompts("a\n---\nb\nc") == ["a", "b\nc"]
    assert parse_batch_prompts("one\ntwo\n") == ["one", "two"]


def test_batch_prompt_emits_indexed_text() -> None:
    node_cls = NODE_REGISTRY["BatchPrompt"]
    instance = node_cls()
    out = instance.run(
        prompts="alpha\n---\nbeta",
        index=1,
        led="processing",
    )
    assert out == ("beta",)


def test_save_video_ping_and_batch_loop_validate(tmp_path: Path) -> None:
    # Minimal silent video → Split → Mux identity with BatchPrompt TEXT unused by Mux;
    # focus is cycle-safe PING feedback + SaveVideo MULTI outlets.
    samples = tmp_path / "assets" / "samples"
    samples.mkdir(parents=True)
    video = samples / "clip.mov"
    import subprocess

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
            "color=c=blue:s=160x120:d=0.2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=0.2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(video),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        pytest.skip(f"ffmpeg unavailable: {result.stderr}")

    workflow = Workflow(
        schema_version="1.0.0",
        groovy_version="0.0.0",
        id="batch-prompt-ping",
        metadata=WorkflowMetadata(title="batch-prompt-ping"),
        nodes=[
            NodeInstance(
                id="n0",
                type="LoadVideo",
                pos={"x": 0, "y": 0},
                widgets={"path": "assets/samples/clip.mov"},
            ),
            NodeInstance(id="n1", type="SplitVideo", pos={"x": 160, "y": 0}, widgets={}),
            NodeInstance(
                id="n2",
                type="BatchPrompt",
                pos={"x": 160, "y": 120},
                widgets={
                    "prompts": "first cue\n---\nsecond cue",
                    "index": 0,
                    "led": "ready",
                },
            ),
            NodeInstance(
                id="n3",
                type="MuxVideo",
                pos={"x": 360, "y": 0},
                widgets={"path": ""},
            ),
            NodeInstance(
                id="n4",
                type="SaveVideo",
                pos={"x": 560, "y": 0},
                widgets={"path": "exports", "filename": "batch.mp4"},
            ),
        ],
        links=[
            Link(id="l0", **{"from": ["n0", 0], "to": ["n1", 0], "type": "VIDEO"}),
            Link(id="l1", **{"from": ["n1", 1], "to": ["n3", 0], "type": "AUDIO"}),
            Link(id="l2", **{"from": ["n1", 0], "to": ["n3", 1], "type": "VIDEO"}),
            Link(id="l3", **{"from": ["n3", 0], "to": ["n4", 0], "type": "VIDEO"}),
            # Feedback bang — must not trip CYCLE_DETECTED
            Link(id="l-ping", **{"from": ["n4", 1], "to": ["n2", 0], "type": "PING"}),
        ],
    )
    assert find_prompt_batch_driver(workflow) == "n2"
    known = set(NODE_REGISTRY)
    result = validate_workflow(workflow, known_node_types=known)
    assert result.valid, result.errors

    out = Executor(tmp_path).execute(workflow, target_nodes=["n4"])
    assert out.status == "completed", out.error
    save = out.outputs["n4"]
    assert save["type"] == "MULTI"
    assert save["outputs"][0]["type"] == "STRING"
    assert save["outputs"][1]["type"] == "PING"
    assert PingEvent(fired=True)

    batch = run_prompt_batch(Executor(tmp_path), workflow, target_nodes=["n4"])
    assert batch["total"] == 2
    assert batch["completed"] == 2
    assert batch["led"] == "done"
    exports = list((tmp_path / "exports").glob("batch-p*.mp4"))
    assert len(exports) >= 2
