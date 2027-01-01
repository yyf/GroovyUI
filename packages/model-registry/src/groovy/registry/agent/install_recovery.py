"""Install recovery agent — deterministic suggestions for failed model installs."""

from __future__ import annotations

from typing import Any

from groovy.registry.catalog import ModelCatalog
from groovy.registry.installer import ModelInstaller
from groovy.registry.models import ModelManifest
from groovy.registry.store import InstallStore


def install_recovery(
    catalog: ModelCatalog,
    store: InstallStore,
    installer: ModelInstaller,
    model_id: str,
) -> dict[str, Any]:
    base = installer.recovery_suggestions(model_id)
    manifest = catalog.get(model_id)
    fixes = _suggested_fixes(base.get("error") or "", manifest)
    explain = _explain_failure(base.get("summary") or "", base.get("error") or "", manifest)
    action = _recovery_action(manifest, base.get("error") or "")
    return {
        **base,
        "explain": explain,
        "suggested_fixes": fixes,
        "action": action,
        "agent": "install_recovery_v1",
    }


def _recovery_action(manifest: ModelManifest | None, error: str) -> str:
    """HITL vocabulary: install_runtime vs install_model (agents never author profiles)."""
    from groovy.registry.runtimes import is_provisionable_sidecar, runtime_id_for_manifest

    if manifest is None:
        return "install_model"
    rid = runtime_id_for_manifest(manifest)
    lowered = error.lower()
    if is_provisionable_sidecar(rid) or (
        rid and ("sidecar" in lowered or "install ai runtime" in lowered or "r-py311-dfn" in lowered)
    ):
        return "install_runtime"
    return "install_model"


def _explain_failure(summary: str, error: str, manifest: ModelManifest | None) -> str:
    bits = [summary.strip()] if summary.strip() else []
    if manifest:
        bits.append(
            f"{manifest.name} targets {', '.join(manifest.task_types[:2]) or 'audio'} "
            f"(~{manifest.vram_gb_estimate:g} GB VRAM)."
        )
        if manifest.install.dev_stub:
            bits.append("This entry is a stub install — retry after restarting the API if it still fails.")
    if error and error.strip() and error.strip() != summary.strip():
        bits.append("Open logs for the raw installer message.")
    return " ".join(bits)


def _suggested_fixes(error: str, manifest: ModelManifest | None) -> list[str]:
    lowered = error.lower()
    fixes: list[str] = []
    if "checksum" in lowered:
        fixes.append("Delete partial weights and retry install.")
    if "disk" in lowered or "space" in lowered:
        fixes.append("Free disk space under ~/.groovy/models and retry.")
    if "network" in lowered or "connection" in lowered:
        fixes.append("Check network connectivity and retry install.")
    if "cuda" in lowered or "gpu" in lowered:
        fixes.append("Try a CPU-compatible model from the similar list below.")
    if manifest and manifest.install.dev_stub:
        fixes.append("Dev stub install should succeed — restart the API server and retry.")
    if "failed to install" in lowered or "pip install" in lowered:
        fixes.append("Retry install from Model Browser (Cmd+K).")
    if "pywavelets" in lowered or "pywt" in lowered:
        fixes.append(
            "Upstream stable-audio-tools pins PyWavelets==1.4.1 (no Python 3.12 wheel). "
            "Retry install — GroovyUI installs PyWavelets>=1.5 then stable-audio-tools with --no-deps."
        )
    if "spleeter" in lowered or "tensorflow" in lowered:
        fixes.append(
            "Spleeter needs TensorFlow + Python <3.12 — skip it on this Mac/venv. "
            "Install openunmix-umx, stem-fission-v1-small, or demucs-v4 instead."
        )
        if manifest and manifest.id == "spleeter-2stems":
            fixes.append("Open template Demucs vs Open-Unmix vs Stem Fission for a Mac-real stem A/B.")
    from groovy.registry.runtimes import (
        RUNTIME_PY311_DFN,
        install_runtime_cta,
        is_provisionable_sidecar,
        runtime_id_for_manifest,
    )

    rid = runtime_id_for_manifest(manifest) if manifest else None
    if is_provisionable_sidecar(rid) or (
        "install ai runtime" in lowered
        or "sidecar" in lowered
        or "deepfilter" in lowered
        or (rid == RUNTIME_PY311_DFN and ("runtime" in lowered or "not importable" in lowered))
    ):
        name = manifest.name if manifest else "DeepFilterNet"
        fixes.append(
            install_runtime_cta(name, rid or RUNTIME_PY311_DFN)
            + " Model Browser Install provisions the sidecar — do not recreate studio .venv."
        )
    elif "inference runtime not ready" in lowered or "runtime not ready" in lowered or "not importable" in lowered:
        fixes.append(
            "Install model from Model Browser (Cmd+K) to pull Python inference packages "
            "into the studio environment (not a family sidecar)."
        )
    if not fixes:
        fixes.append("Retry install from Model Browser or run: groovy-model install <model-id>")
    if manifest and (manifest.similar_models or manifest.task_types):
        fixes.append("Or install a similar model from the list below (your choice — nothing auto-installs).")
    return fixes
