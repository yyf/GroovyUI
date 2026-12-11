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


def test_text_to_midi_template_includes_mrt2_small_generate_audio() -> None:
    """Text to MIDI keeps the MIDI chain and renders midi-llm MIDI with mrt2_small."""
    path = require_template("text-to-midi")
    data = json.loads(path.read_text())
    assert data["metadata"]["title"] == "Text to MIDI"
    gen = next(n for n in data["nodes"] if n["id"] == "n-gen-audio")
    assert gen["type"] == "GenerateAudio"
    assert gen["widgets"]["model"] == "mrt2_small"
    assert "mrt2_small" in NODE_REGISTRY["GenerateAudio"].COMPATIBLE_MODELS
    assert any(
        link["from"] == ["n-gen-midi", 0] and link["to"] == ["n-gen-audio", 1] and link["type"] == "MIDI"
        for link in data["links"]
    )
    assert any(
        link["from"] == ["n-gen-audio", 0] and link["to"] == ["n-preview-mrt", 0] and link["type"] == "AUDIO"
        for link in data["links"]
    )
    workflow = Workflow.model_validate(data)
    result = validate_workflow(workflow, known_node_types=known_node_types())
    assert result.valid, [e.message for e in result.errors]


def test_magenta_midi_pianoroll_marks_onset_and_continuation(tmp_path: Path) -> None:
    import pretty_midi
    from groovy.nodes.ai.backends.magenta_rt_runner import (
        NOTE_CONTINUATION,
        NOTE_OFF,
        NOTE_ONSET,
        midi_note_frames,
    )

    pm = pretty_midi.PrettyMIDI(initial_tempo=120)
    piano = pretty_midi.Instrument(program=0)
    piano.notes.append(pretty_midi.Note(velocity=90, pitch=60, start=0.0, end=0.12))
    drums = pretty_midi.Instrument(program=0, is_drum=True)
    drums.notes.append(pretty_midi.Note(velocity=100, pitch=36, start=0.0, end=0.04))
    pm.instruments.extend([piano, drums])
    mid = tmp_path / "notes.mid"
    pm.write(str(mid))

    class _Midi:
        path = str(mid)
        frame_count = 48000

    notes, drum_frames, duration = midi_note_frames(_Midi(), frames=8)
    assert duration > 0
    assert notes[0][60] == NOTE_ONSET
    assert notes[1][60] == NOTE_CONTINUATION
    assert notes[0][61] == NOTE_OFF
    assert notes[4][60] == NOTE_OFF
    assert drum_frames is not None
    assert drum_frames[0] == 1
    assert drum_frames[2] == 0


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
