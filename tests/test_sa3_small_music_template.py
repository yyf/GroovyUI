"""Stable Audio 3 Small Music / SFX are GenerateAudio swaps on Text to Music."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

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


@pytest.mark.parametrize(
    "model_id",
    ("stable-audio-3-small-music", "stable-audio-3-small-sfx"),
)
def test_text_to_music_template_supports_stable_audio_swap(
    tmp_path: Path, monkeypatch, model_id: str
) -> None:
    monkeypatch.setenv("GROOVY_INFERENCE_STUB", "1")
    assert model_id in NODE_REGISTRY["GenerateAudio"].COMPATIBLE_MODELS
    path = require_template("ace-step-1.5-sft")
    data = json.loads(path.read_text())
    assert data["metadata"]["title"] == "Text to Music"
    gen = next(node for node in data["nodes"] if node["type"] == "GenerateAudio")
    assert gen["widgets"]["model"] == "ace-step-1.5-sft"
    note = next(node for node in data["nodes"] if node["type"] == "Note")
    assert model_id in note["widgets"]["text"]

    gen["widgets"]["model"] = model_id
    workflow = Workflow.model_validate(data)
    result = validate_workflow(workflow, known_node_types=known_node_types())
    assert result.valid, [e.message for e in result.errors]

    registry = ModelRegistry(tmp_path)
    registry.installer.install(model_id)
    out = Executor(tmp_path).execute(workflow, target_nodes=["n3"])
    assert out.status == "completed", out.error
    assert out.outputs["n3"]["type"] == "AUDIO"
