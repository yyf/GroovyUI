"""Project-relative media upload helpers."""

from __future__ import annotations

import shutil
from pathlib import Path

from groovy.executor.project_paths import MEDIA_EXTENSIONS

_SKIP_DIR_NAMES = {".groovy", ".git", "node_modules", ".venv"}

# Hard cap for localhost uploads (video demos can be large; refuse unbounded bodies).
MAX_UPLOAD_BYTES = 512 * 1024 * 1024


def sidecar_path_for_audio(audio_path: Path) -> Path:
    return audio_path.with_name(f"{audio_path.stem}.provenance.json")


def iter_project_files_named(project_dir: Path, name: str) -> list[Path]:
    root = project_dir.resolve()
    matches: list[Path] = []
    for path in root.rglob(name):
        if not path.is_file():
            continue
        rel_parts = set(path.relative_to(root).parts[:-1])
        if rel_parts & _SKIP_DIR_NAMES:
            continue
        matches.append(path)
    return matches


def _unique_upload_dest(dest_dir: Path, safe_name: str) -> Path:
    """Avoid silent overwrite: first free ``name``, then ``stem-1.ext``, ``stem-2.ext``, …"""
    candidate = dest_dir / safe_name
    if not candidate.exists():
        return candidate
    stem = Path(safe_name).stem
    suffix = Path(safe_name).suffix
    n = 1
    while True:
        candidate = dest_dir / f"{stem}-{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def resolve_uploaded_audio(project_dir: Path, filename: str, payload: bytes) -> str:
    """
    Store ``payload`` under assets/uploads/, or reuse an existing project file.

    If exactly one same-name, same-size audio already sits next to a
    ``*.provenance.json`` sidecar, return that path. Otherwise write to uploads
    (unique basename — never silent overwrite) and copy a uniquely named sidecar
    if one exists.
    """
    safe_name = Path(filename).name
    if not safe_name or safe_name in {".", ".."}:
        raise ValueError("Missing filename")

    suffix = Path(safe_name).suffix.lower()
    if suffix not in MEDIA_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {suffix or '(none)'}")

    if len(payload) > MAX_UPLOAD_BYTES:
        raise ValueError(f"File too large (max {MAX_UPLOAD_BYTES} bytes)")

    existing = [
        path
        for path in iter_project_files_named(project_dir, safe_name)
        if sidecar_path_for_audio(path).is_file() and path.stat().st_size == len(payload)
    ]
    if len(existing) == 1:
        return existing[0].relative_to(project_dir.resolve()).as_posix()

    dest_dir = project_dir / "assets" / "uploads"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = _unique_upload_dest(dest_dir, safe_name)
    dest.write_bytes(payload)

    dest_sidecar = sidecar_path_for_audio(dest)
    # Prefer a sidecar named for the *original* basename (export reuse), else dest stem.
    sidecar_names = {sidecar_path_for_audio(Path(safe_name)).name, dest_sidecar.name}
    candidates: list[Path] = []
    for sidecar_name in sidecar_names:
        for path in iter_project_files_named(project_dir, sidecar_name):
            if path != dest_sidecar and path not in candidates:
                candidates.append(path)
    if len(candidates) == 1:
        shutil.copy2(candidates[0], dest_sidecar)
    return f"assets/uploads/{dest.name}"
