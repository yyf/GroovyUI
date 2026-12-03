"""Provision allowlisted family runtimes (uv sidecars). Never pip into studio .venv for DFN."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from groovy.registry.runtimes import (
    RUNTIME_PY311_DFN,
    assert_allowlisted,
    current_os_arch,
    dfn_sidecar_enabled,
    runtime_env_dir,
    sidecar_python,
)

# Map studio-seed package names that target 3.12 onto 3.11-friendly wheels.
_DFN_PACKAGE_ALIASES = {
    "deepfilternet-py312": "DeepFilterNet",
}

# Sidecar pip allowlist (B-SEC-005) — refuse free-form Hub packages into the DFN env.
_DFN_ALLOWED_PACKAGES = frozenset(
    {
        "torch",
        "torchaudio",
        "soundfile",
        "scipy",
        "numpy",
        "deepfilternet",
        "deepfilterlib",
        "deepfilternet-py312",
    }
)


def _which_uv() -> str | None:
    return shutil.which("uv")


def _venv_python(env_dir: Path) -> Path:
    if sys.platform.startswith("win"):
        return env_dir / "Scripts" / "python.exe"
    return env_dir / "bin" / "python"


def _marker_path(env_dir: Path) -> Path:
    return env_dir / ".groovy-runtime-ok"


def _fingerprint(deps: list[dict[str, Any]], *, python: str) -> str:
    payload = {"python": python, "deps": deps, "os_arch": current_os_arch()}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _normalize_dfn_requirement(package: str, version: str) -> str:
    key = package.strip().lower()
    mapped = _DFN_PACKAGE_ALIASES.get(key, package.strip())
    return f"{mapped}{version}" if version else mapped


def dfn_deps_from_manifest(manifest: Any) -> list[dict[str, Any]]:
    deps = list(getattr(getattr(manifest, "install", None), "python_deps", None) or [])
    if deps:
        return deps
    return [
        {"package": "torch", "version": ">=2.0.0"},
        {"package": "torchaudio", "version": ">=2.0.0"},
        {"package": "DeepFilterNet", "version": ">=0.5.6"},
        {"package": "deepfilterlib", "version": "==0.5.6"},
    ]


def provision_runtime(
    runtime_id: str,
    *,
    project_dir: Path,
    deps: list[dict[str, Any]] | None = None,
    progress: Any | None = None,
) -> Path:
    """Create/update an allowlisted sidecar env. Returns path to python."""
    rid = assert_allowlisted(runtime_id)
    if rid != RUNTIME_PY311_DFN:
        raise RuntimeError(
            f"Provisioner for {rid} is not implemented yet "
            "(studio-default / ACE use the studio interpreter)."
        )
    if not dfn_sidecar_enabled():
        raise RuntimeError(
            "DFN sidecar is disabled (GROOVY_DFN_SIDECAR=0). "
            "Re-enable the sidecar — DeepFilterNet is not installed into studio .venv."
        )

    uv = _which_uv()
    if not uv:
        raise RuntimeError(
            "Install AI runtime for DeepFilterNet needs `uv` "
            "(https://docs.astral.sh/uv/) to bootstrap Python 3.11."
        )

    env_dir = runtime_env_dir(project_dir, rid)
    env_dir.parent.mkdir(parents=True, exist_ok=True)
    py = _venv_python(env_dir)
    marker = _marker_path(env_dir)
    req_deps = deps or [
        {"package": "torch", "version": ">=2.0.0"},
        {"package": "torchaudio", "version": ">=2.0.0"},
        {"package": "DeepFilterNet", "version": ">=0.5.6"},
        {"package": "deepfilterlib", "version": "==0.5.6"},
    ]
    fp = _fingerprint(req_deps, python="3.11")

    if py.is_file() and marker.is_file():
        try:
            prev = json.loads(marker.read_text())
        except (OSError, json.JSONDecodeError):
            prev = {}
        if prev.get("fingerprint") == fp and _probe_dfn(py):
            return py

    if progress:
        progress("provisioning", 0.2)

    install_py = subprocess.run(
        [uv, "python", "install", "3.11"],
        capture_output=True,
        text=True,
    )
    if install_py.returncode != 0:
        detail = (install_py.stderr or install_py.stdout or "").strip()
        raise RuntimeError(
            "Could not install Python 3.11 via uv for DeepFilterNet runtime. "
            f"{detail[:400]}"
        )

    if env_dir.exists() and not py.is_file():
        shutil.rmtree(env_dir, ignore_errors=True)

    if not py.is_file():
        create = subprocess.run(
            [uv, "venv", "--python", "3.11", str(env_dir)],
            capture_output=True,
            text=True,
        )
        if create.returncode != 0 or not py.is_file():
            detail = (create.stderr or create.stdout or "").strip()
            raise RuntimeError(
                f"Could not create DeepFilterNet runtime at {env_dir}: {detail[:400]}"
            )

    if progress:
        progress("installing", 0.45)

    for dep in req_deps:
        package = str(dep.get("package", "")).strip()
        if not package:
            continue
        if package.lower() not in _DFN_ALLOWED_PACKAGES:
            raise RuntimeError(
                f"Refusing non-allowlisted package {package!r} for DeepFilterNet runtime. "
                f"Allowed: {', '.join(sorted(_DFN_ALLOWED_PACKAGES))}."
            )
        version = str(dep.get("version", "")).strip()
        requirement = _normalize_dfn_requirement(package, version)
        cmd = [uv, "pip", "install", "--python", str(py)]
        # deepfilterlib: wheels only — never compile Rust into the sidecar.
        if package.lower() == "deepfilterlib":
            cmd.append("--only-binary=:all:")
        if dep.get("no_deps"):
            cmd.append("--no-deps")
        cmd.append(requirement)
        pip = subprocess.run(cmd, capture_output=True, text=True)
        if pip.returncode != 0:
            detail = (pip.stderr or pip.stdout or "").strip()
            raise RuntimeError(
                f"Failed to install {requirement} into DeepFilterNet runtime: {detail[:500]}"
            )

    if progress:
        progress("verifying", 0.9)

    if not _probe_dfn(py):
        raise RuntimeError(
            "DeepFilterNet runtime provisioned but df.enhance is not importable. "
            "Retry Install from Model Browser."
        )

    marker.write_text(
        json.dumps(
            {
                "runtime_id": rid,
                "fingerprint": fp,
                "python": "3.11",
                "os_arch": current_os_arch(),
            },
            indent=2,
        )
        + "\n"
    )
    return py


def _probe_dfn(py: Path) -> bool:
    # DeepFilterNet still imports removed torchaudio.backend / AudioMetaData APIs.
    script = r"""
import sys, types
from dataclasses import dataclass
import torchaudio as ta

@dataclass
class _AudioMetaData:
    sample_rate: int
    num_frames: int = 0
    num_channels: int = 1

if not hasattr(ta, "AudioMetaData"):
    ta.AudioMetaData = _AudioMetaData
if "torchaudio.backend.common" not in sys.modules:
    common = types.ModuleType("torchaudio.backend.common")
    common.AudioMetaData = _AudioMetaData
    backend = types.ModuleType("torchaudio.backend")
    backend.common = common
    sys.modules["torchaudio.backend.common"] = common
    sys.modules["torchaudio.backend"] = backend

import df.enhance  # noqa: F401
import libdf  # noqa: F401
"""
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "ANTHROPIC_API_KEY"}
    }
    probe = subprocess.run(
        [str(py), "-c", script],
        capture_output=True,
        text=True,
        env=env,
    )
    return probe.returncode == 0


def dfn_runtime_ready(project_dir: Path) -> bool:
    if not dfn_sidecar_enabled():
        # Legacy: only if already importable in studio — never trigger studio pip.
        try:
            from groovy.nodes.ai.deepfilter_compat import deepfilternet_available_inprocess

            return deepfilternet_available_inprocess()
        except Exception:
            return False
    py = sidecar_python(project_dir, RUNTIME_PY311_DFN)
    if py is None:
        return False
    marker = _marker_path(runtime_env_dir(project_dir, RUNTIME_PY311_DFN))
    return marker.is_file() and _probe_dfn(py)


def ensure_dfn_python(project_dir: Path, *, deps: list[dict[str, Any]] | None = None) -> Path:
    existing = sidecar_python(project_dir, RUNTIME_PY311_DFN)
    if existing and dfn_runtime_ready(project_dir):
        return existing
    return provision_runtime(RUNTIME_PY311_DFN, project_dir=project_dir, deps=deps)
