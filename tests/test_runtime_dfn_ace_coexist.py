"""Stub-mode proof: DFN + ACE families can coexist (no HARD mutex; templates present)."""

from __future__ import annotations

from pathlib import Path

from groovy.registry.runtimes import (
    RUNTIME_PY311_DFN,
    RUNTIME_TORCH_ACE,
    hard_conflicts,
    resolve_runtime_id,
)


def test_dfn_ace_families_coexist_without_hard_conflict() -> None:
    assert resolve_runtime_id("deepfilternet-v3") == RUNTIME_PY311_DFN
    assert resolve_runtime_id("ace-step-1.5-sft") == RUNTIME_TORCH_ACE
    assert hard_conflicts({RUNTIME_PY311_DFN, RUNTIME_TORCH_ACE}) == []


def test_podcast_denoise_and_ace_template_ids_present() -> None:
    root = Path(__file__).resolve().parents[1] / "templates"
    assert (root / "podcast-denoise.groovy.json").is_file()
    assert (root / "ace-step-1.5-sft.groovy.json").is_file()
