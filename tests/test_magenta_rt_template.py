"""Magenta RealTime Small (mrt2_small) catalog + GenerateAudio swap wiring.

No dedicated template — try via Text to Music (ace-step-1.5-sft) by swapping
the GenerateAudio model widget to ``mrt2_small``.
"""

from __future__ import annotations

import json
from pathlib import Path

from groovy.node import NODE_REGISTRY, known_node_types
from groovy.nodes.ai import register_all as register_ai
from groovy.nodes.core import register_all as register_core
from groovy.registry.catalog import ModelCatalog
from groovy.schema.models import Workflow
from groovy.schema.validate import validate_workflow
from template_fixtures import require_template

register_core()
register_ai()


def test_generate_audio_lists_mrt2_small() -> None:
    assert "mrt2_small" in NODE_REGISTRY["GenerateAudio"].COMPATIBLE_MODELS


def test_mrt2_small_catalog_manifest() -> None:
    manifest = ModelCatalog().get("mrt2_small")
    assert manifest is not None
    assert manifest.status == "published"
    assert "GenerateAudio" in manifest.compatible_nodes
    assert manifest.license.spdx == "CC-BY-4.0"
    assert manifest.license.attribution_required is True
    assert manifest.license.commercial_ok is True


def test_magenta_rt_asset_readiness_helpers(tmp_path: Path, monkeypatch) -> None:
    """Readiness helpers must not require the optional ``magenta_rt`` package (CI)."""
    from groovy.nodes.ai.backends import magenta_rt_runner as runner

    home = tmp_path / "mrt2_small"
    monkeypatch.setenv("GROOVY_MAGENTA_RT_ROOT", str(home))
    monkeypatch.setenv("GROOVY_PROJECT_DIR", str(tmp_path))
    assert runner.magenta_model_root() == home.resolve()
    assert "Documents/Magenta" not in str(runner.magenta_model_root())
    assert runner.magenta_rt_assets_ready(home) is False
    (home / "resources" / "musiccoca").mkdir(parents=True)
    (home / "resources" / "musiccoca" / "x.bin").write_bytes(b"x")
    (home / "resources" / "spectrostream").mkdir(parents=True)
    (home / "resources" / "spectrostream" / "encoder.safetensors").write_bytes(b"y")
    assert runner.magenta_rt_assets_ready(home) is False
    model_dir = home / "models" / "mrt2_small"
    model_dir.mkdir(parents=True)
    (model_dir / "mrt2_small.mlxfn").write_bytes(b"m")
    (model_dir / "mrt2_small_state.safetensors").write_bytes(b"s")
    assert runner.magenta_rt_assets_ready(home) is True
    assert runner.magenta_rt_assets_ready() is True  # resolves via GROOVY_MAGENTA_RT_ROOT


def test_text_to_music_template_supports_mrt2_small_swap() -> None:
    """Text to Music stays ACE by default; Magenta is a GenerateAudio model swap."""
    path = require_template("ace-step-1.5-sft")
    data = json.loads(path.read_text())
    assert data["metadata"]["title"] == "Text to Music"
    gen = next(n for n in data["nodes"] if n["type"] == "GenerateAudio")
    assert gen["widgets"]["model"] == "ace-step-1.5-sft"
    note = next(n for n in data["nodes"] if n["type"] == "Note")
    assert "mrt2_small" in note["widgets"]["text"]
    # Swapping model in-widget is valid for Magenta (same node type / sockets).
    gen["widgets"]["model"] = "mrt2_small"
    workflow = Workflow.model_validate(data)
    result = validate_workflow(workflow, known_node_types=known_node_types())
    assert result.valid, [e.message for e in result.errors]
