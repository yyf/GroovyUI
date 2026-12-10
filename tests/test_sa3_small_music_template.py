"""Stable Audio 3 Small Music is a GenerateAudio swap on Text to Music."""

from __future__ import annotations

import json
from pathlib import Path

from groovy.executor import Executor
from groovy.nodes.ai import register_all as register_ai
from groovy.nodes.core import register_all as register_core
from groovy.node import NODE_REGISTRY, known_node_types
from groovy.registry import ModelRegistry
from groovy.schema.models import Workflow
from groovy.schema.validate import validate_workflow

from template_fixtures import require_template

register_core()
register_ai()


def test_text_to_music_template_supports_stable_audio_swap(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GROOVY_INFERENCE_STUB", "1")
    assert "stable-audio-3-small-music" in NODE_REGISTRY["GenerateAudio"].COMPATIBLE_MODELS
    path = require_template("ace-step-1.5-sft")
    data = json.loads(path.read_text())
    assert data["metadata"]["title"] == "Text to Music"
    gen = next(node for node in data["nodes"] if node["type"] == "GenerateAudio")
    assert gen["widgets"]["model"] == "ace-step-1.5-sft"
    note = next(node for node in data["nodes"] if node["type"] == "Note")
    assert "stable-audio-3-small-music" in note["widgets"]["text"]

    gen["widgets"]["model"] = "stable-audio-3-small-music"
    workflow = Workflow.model_validate(data)
    result = validate_workflow(workflow, known_node_types=known_node_types())
    assert result.valid, [e.message for e in result.errors]

    registry = ModelRegistry(tmp_path)
    registry.installer.install("stable-audio-3-small-music")
    out = Executor(tmp_path).execute(workflow, target_nodes=["n3"])
    assert out.status == "completed", out.error
    assert out.outputs["n3"]["type"] == "AUDIO"
