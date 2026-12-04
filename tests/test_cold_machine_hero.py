"""Hero cold-machine gate — real Model Browser install + hero template renders (no inference stub)."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from groovy.executor import Executor
from groovy.nodes.ai import register_all as register_ai
from groovy.nodes.ai.inference_env import whisper_available
from groovy.nodes.core import register_all as register_core
from groovy.registry import ModelRegistry
from groovy.registry.catalog import ModelCatalog
from groovy.registry.installer import model_install_complete
from groovy.schema.models import Workflow

register_core()
register_ai()

ROOT = Path(__file__).resolve().parents[1]
from template_fixtures import require_template
PODCAST = require_template("podcast-denoise")
DIALOGUE = require_template("transcribe-dialogue")
# Tracked golden — assets/samples/*.wav is gitignored except allowlisted demos.
DIALOGUE_FIXTURE = ROOT / "tests" / "golden" / "fixtures" / "dialogue_48k.wav"
PODCAST_SHIPPED = ROOT / "assets" / "samples" / "podcast_denoise_demo.wav"


pytestmark = pytest.mark.integration


@pytest.fixture
def project_dir(tmp_path: Path) -> Path:
    if os.environ.get("GROOVY_INFERENCE_STUB", "").lower() in ("1", "true", "yes"):
        pytest.skip("Set GROOVY_INFERENCE_STUB=0 to run cold-machine hero tests")
    if not shutil.which("uv"):
        pytest.skip("uv is required for Model Browser python_deps install")

    assert DIALOGUE_FIXTURE.is_file(), (
        "Missing tests/golden/fixtures/dialogue_48k.wav — fail closed "
        "(Whisper cold gate must not skip)"
    )
    assert PODCAST_SHIPPED.is_file(), (
        "Missing assets/samples/podcast_denoise_demo.wav — cold podcast gate "
        "must use shipped demo WAV"
    )

    assets = tmp_path / "assets" / "samples"
    assets.mkdir(parents=True)
    shutil.copy(PODCAST_SHIPPED, assets / "podcast_denoise_demo.wav")
    shutil.copy(DIALOGUE_FIXTURE, assets / "dialogue_48k.wav")
    return tmp_path


def test_deepfilternet_install_from_model_browser(project_dir: Path) -> None:
    registry = ModelRegistry(project_dir)
    state = registry.installer.install("deepfilternet-v3")
    assert state.status == "ready", state.error

    manifest = ModelCatalog().get("deepfilternet-v3")
    assert manifest is not None
    assert model_install_complete(manifest, state)

    marker = project_dir / ".groovy" / "models" / "deepfilternet-v3" / "installed.json"
    assert marker.exists()


def test_podcast_denoise_cold_machine_gate(project_dir: Path) -> None:
    registry = ModelRegistry(project_dir)
    install = registry.installer.install("deepfilternet-v3")
    assert install.status == "ready", install.error

    workflow = Workflow.model_validate(json.loads(PODCAST.read_text()))
    for node in workflow.nodes:
        if node.type == "LoadAudio":
            node.widgets["path"] = "assets/samples/podcast_denoise_demo.wav"

    executor = Executor(project_dir)
    result = executor.execute(workflow, target_nodes=["n4", "n5"])
    assert result.status == "completed", result.error
    assert "n2" in result.outputs
    assert "n5" in result.outputs

    saved = Path(result.outputs["n5"]["path"])
    assert saved.name.startswith("podcast-denoised-")
    assert saved.exists()
    assert saved.stat().st_size > 1_000


def test_whisper_install_from_model_browser(project_dir: Path) -> None:
    registry = ModelRegistry(project_dir)
    state = registry.installer.install("whisper-large-v3-turbo")
    assert state.status == "ready", state.error

    manifest = ModelCatalog().get("whisper-large-v3-turbo")
    assert manifest is not None
    assert model_install_complete(manifest, state)

    marker = project_dir / ".groovy" / "models" / "whisper-large-v3-turbo" / "installed.json"
    assert marker.exists()
    assert whisper_available(), "faster_whisper import failed after Model Browser install"


def test_transcribe_dialogue_cold_machine_gate(project_dir: Path) -> None:
    dialogue = project_dir / "assets" / "samples" / "dialogue_48k.wav"
    assert dialogue.is_file(), "dialogue_48k.wav must be staged from golden fixtures"

    registry = ModelRegistry(project_dir)
    install = registry.installer.install("whisper-large-v3-turbo")
    assert install.status == "ready", install.error
    assert whisper_available(), "faster_whisper unavailable after Model Browser install"

    workflow = Workflow.model_validate(json.loads(DIALOGUE.read_text()))
    for node in workflow.nodes:
        if node.type == "LoadAudio":
            node.widgets["path"] = "assets/samples/dialogue_48k.wav"

    executor = Executor(project_dir)
    result = executor.execute(workflow, target_nodes=["n2", "n3", "n4", "n5"], force_rebuild=True)
    assert result.status == "completed", result.error

    text_out = result.outputs["n2"]
    assert text_out["type"] == "TEXT"
    text = text_out.get("text") or ""
    assert isinstance(text, str) and text.strip(), "Whisper returned empty transcript on dialogue fixture"

    text_preview = result.outputs["n3"]
    assert text_preview["type"] == "TEXT"
    assert (text_preview.get("text") or "").strip() == text.strip()

    audio_preview = result.outputs["n4"]
    assert audio_preview["type"] == "AUDIO"
    assert audio_preview["cache_id"] == result.outputs["n1"]["cache_id"]

    saved = Path(result.outputs["n5"]["path"])
    assert saved.name.startswith("dialogue-source-")
    assert saved.exists()
    assert saved.stat().st_size > 1_000


def test_dfn_whisper_cofile_cold_machine_gate(project_dir: Path) -> None:
    """B-QA-004: same project — DFN sidecar + Whisper studio worker both Real-green."""
    registry = ModelRegistry(project_dir)
    dfn = registry.installer.install("deepfilternet-v3")
    assert dfn.status == "ready", dfn.error
    whisper = registry.installer.install("whisper-large-v3-turbo")
    assert whisper.status == "ready", whisper.error
    assert whisper_available(), "faster_whisper unavailable after Model Browser install"

    from groovy.registry.runtime_provision import dfn_runtime_ready

    assert dfn_runtime_ready(project_dir), "DFN sidecar must be ready in the same project as Whisper"

    podcast = Workflow.model_validate(json.loads(PODCAST.read_text()))
    for node in podcast.nodes:
        if node.type == "LoadAudio":
            node.widgets["path"] = "assets/samples/podcast_denoise_demo.wav"
    executor = Executor(project_dir)
    denoise = executor.execute(podcast, target_nodes=["n4", "n5"], force_rebuild=True)
    assert denoise.status == "completed", denoise.error

    dialogue_wf = Workflow.model_validate(json.loads(DIALOGUE.read_text()))
    for node in dialogue_wf.nodes:
        if node.type == "LoadAudio":
            node.widgets["path"] = "assets/samples/dialogue_48k.wav"
    stt = executor.execute(dialogue_wf, target_nodes=["n2", "n5"], force_rebuild=True)
    assert stt.status == "completed", stt.error
    text = (stt.outputs["n2"].get("text") or "").strip()
    assert text, "Whisper returned empty transcript after DFN sidecar install on same project"
