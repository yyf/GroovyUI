"""Multi-model runtime isolation — schema, router hooks, cache, fail-closed."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from groovy.executor.node_cache import compute_node_signature
from groovy.executor.provenance import build_record
from groovy.registry.models import InstallSpec, LicenseInfo, ModelManifest
from groovy.registry.runtimes import (
    ALLOWED_RUNTIME_IDS,
    RUNTIME_PY311_DFN,
    RUNTIME_STUDIO_DEFAULT,
    RUNTIME_TORCH_ACE,
    assert_allowlisted,
    dfn_sidecar_enabled,
    hard_conflicts,
    resolve_runtime_id,
    runtime_env_dir,
    runtime_id_for_manifest,
)


def test_allowlist_rejects_unknown() -> None:
    with pytest.raises(ValueError, match="not allowlisted"):
        assert_allowlisted("R-evil-shell")


def test_canonical_ids_include_dfn_and_ace() -> None:
    assert RUNTIME_PY311_DFN in ALLOWED_RUNTIME_IDS
    assert RUNTIME_TORCH_ACE in ALLOWED_RUNTIME_IDS
    assert resolve_runtime_id("deepfilternet-v3") == RUNTIME_PY311_DFN
    assert resolve_runtime_id("ace-step-1.5-sft") == RUNTIME_TORCH_ACE


def test_manifest_runtime_id_wins() -> None:
    m = ModelManifest(
        id="deepfilternet-v3",
        name="DFN",
        description="x",
        task_types=["denoise"],
        license=LicenseInfo(spdx="MIT", commercial_ok=True),
        install=InstallSpec(runtime_id=RUNTIME_PY311_DFN),
    )
    assert runtime_id_for_manifest(m) == RUNTIME_PY311_DFN


def test_dfn_ace_not_hard_conflict_after_isolation() -> None:
    """Sidecar isolation: DFN + ACE may co-render; no HARD mutex."""
    assert hard_conflicts({RUNTIME_PY311_DFN, RUNTIME_TORCH_ACE}) == []
    assert hard_conflicts({RUNTIME_PY311_DFN, RUNTIME_STUDIO_DEFAULT}) == []


def test_runtime_env_path_jail(tmp_path: Path) -> None:
    env = runtime_env_dir(tmp_path, RUNTIME_PY311_DFN)
    assert env.is_relative_to(tmp_path / ".groovy" / "runtimes")


def test_cache_signature_includes_runtime_id() -> None:
    a = compute_node_signature(
        "Denoise",
        {"model": "deepfilternet-v3", "strength": 1.0, "_runtime_id": RUNTIME_PY311_DFN},
        {},
    )
    b = compute_node_signature(
        "Denoise",
        {"model": "deepfilternet-v3", "strength": 1.0, "_runtime_id": "legacy-studio"},
        {},
    )
    assert a != b


def test_provenance_models_carry_runtime_id() -> None:
    record = build_record(
        cache_id="c1",
        content_hash="sha256:abc",
        node_id="n1",
        node_type="Denoise",
        widgets={"model": "deepfilternet-v3"},
        node_cls=type("N", (), {"PROVENANCE_CLASS": "ai_generated"}),
        job_id="j1",
        workflow_id="w1",
        groovy_version="0.1.0",
        executor_version="0.1.0",
        parent_records=[],
        parent_refs_list=[],
        model_metadata={"runtime_id": RUNTIME_PY311_DFN},
    )
    assert record["models"][0]["runtime_id"] == RUNTIME_PY311_DFN


def test_dfn_sidecar_flag_matrix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROOVY_DFN_SIDECAR", raising=False)
    assert dfn_sidecar_enabled() is True
    monkeypatch.setenv("GROOVY_DFN_SIDECAR", "0")
    assert dfn_sidecar_enabled() is False
    monkeypatch.setenv("GROOVY_DFN_SIDECAR", "1")
    assert dfn_sidecar_enabled() is True


def test_seed_deepfilternet_declares_runtime_id() -> None:
    from groovy.registry.catalog import ModelCatalog

    cat = ModelCatalog()
    manifest = cat.get("deepfilternet-v3")
    assert manifest is not None
    assert runtime_id_for_manifest(manifest) == RUNTIME_PY311_DFN
    ace = cat.get("ace-step-1.5-sft")
    assert ace is not None
    assert runtime_id_for_manifest(ace) == RUNTIME_TORCH_ACE


def test_installer_never_targets_studio_for_dfn_message() -> None:
    from groovy.registry.installer import _human_error

    msg = _human_error(
        "Failed to install deepfilterlib==0.5.6: no usable binary wheel (Python 3.12)."
    )
    assert "rm -rf .venv" not in msg
    assert "Install AI runtime" in msg


def test_dfn_runtime_fail_closed_when_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROOVY_DFN_SIDECAR", "1")
    from groovy.registry.runtime_provision import dfn_runtime_ready

    assert dfn_runtime_ready(tmp_path) is False


def test_denoise_does_not_provision_mid_render(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROOVY_DFN_SIDECAR", "1")
    monkeypatch.setenv("GROOVY_PROJECT_DIR", str(tmp_path))
    import numpy as np
    from groovy.nodes.ai.backends.deepfilternet_runner import denoise_pcm

    with pytest.raises(RuntimeError, match="does not bootstrap"):
        denoise_pcm(np.zeros((1, 1024), dtype=np.float32), sample_rate=48000, strength=1.0)


def test_provisionable_sidecar_ids() -> None:
    from groovy.registry.runtimes import is_provisionable_sidecar

    assert is_provisionable_sidecar(RUNTIME_PY311_DFN) is True
    assert is_provisionable_sidecar(RUNTIME_TORCH_ACE) is False
    assert is_provisionable_sidecar(RUNTIME_STUDIO_DEFAULT) is False
