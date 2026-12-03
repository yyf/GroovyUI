"""Family runtime profiles for multi-model isolation.

Canonical ``runtime_id`` values use the ``R-…`` scheme from
``docs/internal/TEMPLATE_MODEL_ENV_CONFLICTS.md``. Distinct from seed
``compute.runtimes`` (cpu/cuda/mps device tags).
"""

from __future__ import annotations

import os
import platform
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Allowlisted family ids only — provision refuses anything else (B-SEC-005).
RUNTIME_STUDIO_DEFAULT = "R-studio-default"
RUNTIME_PY311_DFN = "R-py311-dfn"
RUNTIME_TORCH_ACE = "R-torch-ace"
RUNTIME_MLX_STEP = "R-mlx-step"

ALLOWED_RUNTIME_IDS: frozenset[str] = frozenset(
    {
        RUNTIME_STUDIO_DEFAULT,
        RUNTIME_PY311_DFN,
        RUNTIME_TORCH_ACE,
        RUNTIME_MLX_STEP,
    }
)

# Families that still cannot share one worker process (post-DFN isolation).
# DFN is intentionally absent — it runs in a uv 3.11 sidecar.
HARD_MUTEX_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"R-tf-spleeter", "R-torch-ace", "R-torch-stems", "R-torch-asr", RUNTIME_STUDIO_DEFAULT}),
)


@dataclass(frozen=True)
class RuntimeProfile:
    runtime_id: str
    python: str
    os_arch: tuple[str, ...]
    accel: tuple[str, ...]
    description: str


PROFILES: dict[str, RuntimeProfile] = {
    RUNTIME_STUDIO_DEFAULT: RuntimeProfile(
        runtime_id=RUNTIME_STUDIO_DEFAULT,
        python=f"{sys.version_info.major}.{sys.version_info.minor}",
        os_arch=("darwin-arm64", "darwin-x86_64", "linux-x86_64", "win-amd64"),
        accel=("cpu", "cuda", "mps"),
        description="Studio interpreter (shared Real worker)",
    ),
    RUNTIME_PY311_DFN: RuntimeProfile(
        runtime_id=RUNTIME_PY311_DFN,
        python="3.11",
        os_arch=("darwin-arm64", "darwin-x86_64", "linux-x86_64", "win-amd64"),
        accel=("cpu", "cuda"),
        description="DeepFilterNet / deepfilterlib (Python 3.11 sidecar)",
    ),
    RUNTIME_TORCH_ACE: RuntimeProfile(
        runtime_id=RUNTIME_TORCH_ACE,
        python="3.12",
        os_arch=("darwin-arm64", "linux-x86_64", "win-amd64"),
        accel=("cuda", "cpu", "mps"),
        description="ACE-Step Diffusers family",
    ),
    RUNTIME_MLX_STEP: RuntimeProfile(
        runtime_id=RUNTIME_MLX_STEP,
        python="3.13",
        os_arch=("darwin-arm64",),
        accel=("mlx", "cuda"),
        description="Step-Audio-EditX MLX sidecar",
    ),
}


def dfn_sidecar_enabled() -> bool:
    """Feature flag: DFN uses uv 3.11 sidecar (default on).

    Set ``GROOVY_DFN_SIDECAR=0`` only for legacy in-process probe when DeepFilterNet
    is already importable in the studio env. Installer never pip-installs DFN into
    studio ``.venv`` either way.
    """
    raw = os.environ.get("GROOVY_DFN_SIDECAR", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def assert_allowlisted(runtime_id: str) -> str:
    rid = (runtime_id or "").strip()
    if rid not in ALLOWED_RUNTIME_IDS:
        raise ValueError(
            f"runtime_id {runtime_id!r} is not allowlisted. "
            f"Allowed: {', '.join(sorted(ALLOWED_RUNTIME_IDS))}"
        )
    return rid


def resolve_runtime_id(model_id: str | None, *, manifest_runtime_id: str | None = None) -> str:
    """Resolve catalog runtime for a model id."""
    if manifest_runtime_id and str(manifest_runtime_id).strip():
        return assert_allowlisted(str(manifest_runtime_id).strip())
    mid = (model_id or "").strip()
    if mid == "deepfilternet-v3":
        return RUNTIME_PY311_DFN
    if mid.startswith("ace-step"):
        return RUNTIME_TORCH_ACE
    if mid == "step-audio-editx":
        return RUNTIME_MLX_STEP
    return RUNTIME_STUDIO_DEFAULT


def runtime_id_for_manifest(manifest: Any) -> str:
    install = getattr(manifest, "install", None)
    declared = getattr(install, "runtime_id", None) if install is not None else None
    return resolve_runtime_id(getattr(manifest, "id", None), manifest_runtime_id=declared)


def current_os_arch() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == "darwin":
        sys_name = "darwin"
    elif system == "linux":
        sys_name = "linux"
    elif system in {"windows", "win32"}:
        sys_name = "win"
    else:
        sys_name = system
    if machine in {"arm64", "aarch64"}:
        arch = "arm64"
    elif machine in {"x86_64", "amd64"}:
        arch = "x86_64" if sys_name != "win" else "amd64"
    else:
        arch = machine
    return f"{sys_name}-{arch}"


def runtimes_root(project_dir: Path) -> Path:
    """Provision roots live under ``.groovy/runtimes/`` (outside signed app tree)."""
    root = (project_dir.resolve() / ".groovy" / "runtimes").resolve()
    groovy = (project_dir.resolve() / ".groovy").resolve()
    if groovy not in root.parents and root != groovy:
        # Path jail: must stay under project .groovy
        raise RuntimeError(f"Refusing runtime root outside .groovy: {root}")
    return root


def runtime_env_dir(project_dir: Path, runtime_id: str) -> Path:
    rid = assert_allowlisted(runtime_id)
    root = runtimes_root(project_dir)
    env = (root / rid).resolve()
    if root not in env.parents and env != root:
        raise RuntimeError(f"Refusing runtime env path outside jail: {env}")
    return env


def sidecar_python(project_dir: Path, runtime_id: str) -> Path | None:
    """Return interpreter path if the sidecar venv exists."""
    env = runtime_env_dir(project_dir, runtime_id)
    if platform.system() == "Windows":
        py = env / "Scripts" / "python.exe"
    else:
        py = env / "bin" / "python"
    return py if py.is_file() else None


def hard_conflicts(runtime_ids: set[str]) -> list[tuple[str, str]]:
    """Return pairs that cannot co-render on this machine (post-DFN isolation).

    DFN (``R-py311-dfn``) is isolated via sidecar and does not conflict with studio
    / ACE families. Remaining HARD cases are reserved for TF/Spleeter-class stacks.
    """
    ids = {r for r in runtime_ids if r and r != RUNTIME_PY311_DFN}
    conflicts: list[tuple[str, str]] = []
    if "R-tf-spleeter" in ids:
        for other in sorted(ids - {"R-tf-spleeter"}):
            if other.startswith("R-torch") or other == RUNTIME_STUDIO_DEFAULT:
                conflicts.append(("R-tf-spleeter", other))
    return conflicts


# Sidecars that Model Browser / pre-Render provision via Install (not studio pip).
PROVISIONABLE_SIDECAR_IDS: frozenset[str] = frozenset(
    {
        RUNTIME_PY311_DFN,
        # Step EditX bootstraps on first Real edit today; keep off Install-runtime CTA
        # until provision is Install-owned (B-UX-006 / Step parity).
    }
)


def is_provisionable_sidecar(runtime_id: str | None) -> bool:
    return bool(runtime_id) and str(runtime_id).strip() in PROVISIONABLE_SIDECAR_IDS


def install_runtime_cta(model_name: str, runtime_id: str) -> str:
    """Model-named Install-runtime copy (no raw jargon as primary UX)."""
    label = model_name or "this model"
    if runtime_id == RUNTIME_PY311_DFN:
        return (
            f"Install AI runtime for {label} "
            "(DeepFilterNet needs a Python 3.11 sidecar — studio .venv is not recreated)."
        )
    return f"Install AI runtime for {label}."


def install_action_vocab(
    model_id: str | None,
    *,
    name: str | None = None,
    manifest_runtime_id: str | None = None,
) -> tuple[str, str]:
    """HITL plan action type + title for agents (never author profiles).

    Returns ``(action_type, title)`` where action_type is
    ``install_runtime`` or ``install_model``.
    """
    rid = resolve_runtime_id(model_id, manifest_runtime_id=manifest_runtime_id)
    label = (name or model_id or "model").strip() or "model"
    if is_provisionable_sidecar(rid):
        return "install_runtime", f"Install AI runtime for {label}"
    return "install_model", f"Install {label}"
