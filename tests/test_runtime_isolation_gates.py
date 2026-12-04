"""Named gates required on every multi-model runtime isolation PR (B-QA-001 / B-QA-004)."""

from __future__ import annotations

from pathlib import Path

import pytest

from groovy.registry.agent.node_enricher import enrich_node_schema
from groovy.registry.agent.planner import plan_agent_request
from groovy.registry.catalog import ModelCatalog
from groovy.registry.runtimes import (
    RUNTIME_PY311_DFN,
    RUNTIME_TORCH_ACE,
    dfn_sidecar_enabled,
    install_action_vocab,
)
from groovy.registry.store import InstallStore


def test_isolation_pr_named_rescore_stub_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """B-QA-001: Rescore Video stub path must stay green on isolation PRs."""
    from test_rescore_video import test_rescore_video_template_schema_and_stub_render

    test_rescore_video_template_schema_and_stub_render(tmp_path, monkeypatch)


def test_isolation_pr_flag_matrix_documented() -> None:
    """Flag on by default; flag off never studio-pips DFN (covered elsewhere)."""
    assert dfn_sidecar_enabled() is True


def test_install_action_vocab_dfn_vs_ace() -> None:
    action, title = install_action_vocab("deepfilternet-v3", name="DeepFilterNet v3")
    assert action == "install_runtime"
    assert "Install AI runtime" in title
    action2, title2 = install_action_vocab("ace-step-1.5-sft", name="ACE-Step 1.5 SFT")
    assert action2 == "install_model"
    assert title2.startswith("Install ACE")
    assert RUNTIME_PY311_DFN and RUNTIME_TORCH_ACE


def test_planner_dfn_emits_install_runtime(tmp_path: Path) -> None:
    catalog = ModelCatalog()
    store = InstallStore(tmp_path)
    plan = plan_agent_request(
        catalog,
        store,
        registry=None,
        prompt="denoise podcast dialogue",
        max_models=8,
    )
    dfn_actions = [
        a
        for a in plan.get("actions") or []
        if a.get("model_id") == "deepfilternet-v3" and str(a.get("type", "")).startswith("install")
    ]
    assert dfn_actions, "expected DeepFilterNet in denoise recommend plan"
    assert dfn_actions[0]["type"] == "install_runtime"
    assert "Install AI runtime" in dfn_actions[0]["title"]


def test_denoise_enricher_mentions_install_ai_runtime() -> None:
    schema = enrich_node_schema("Denoise", {"inputs": [], "outputs": [], "widgets": {}})
    blob = f"{schema.get('description', '')} {schema.get('widgets', {})}".lower()
    assert "install ai runtime" in blob
    assert "sidecar" in blob or ".venv" in blob


def test_cold_cofile_gate_is_registered() -> None:
    """B-QA-004 lives in cold hero suite — fail closed if renamed/removed."""
    root = Path(__file__).resolve().parent
    src = (root / "test_cold_machine_hero.py").read_text()
    assert "test_dfn_whisper_cofile_cold_machine_gate" in src
