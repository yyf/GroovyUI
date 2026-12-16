from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from groovy.registry.models import InstallState


class InstallStore:
    def __init__(self, project_dir: Path) -> None:
        self.root = project_dir / ".groovy" / "models"
        self.root.mkdir(parents=True, exist_ok=True)
        self._state_path = self.root / "install_state.json"
        self._state: dict[str, InstallState] = {}
        self._load()

    def _load(self) -> None:
        if not self._state_path.exists():
            return
        raw = json.loads(self._state_path.read_text())
        self._state = {k: InstallState.model_validate(v) for k, v in raw.items()}

    def _save(self) -> None:
        payload = {k: v.model_dump() for k, v in self._state.items()}
        self._state_path.write_text(json.dumps(payload, indent=2))

    def get(self, model_id: str) -> InstallState:
        return self._state.get(model_id, InstallState(model_id=model_id))

    def all(self) -> dict[str, InstallState]:
        return dict(self._state)

    def update(self, state: InstallState) -> InstallState:
        self._state[state.model_id] = state
        self._save()
        return state

    def mark_ready(self, model_id: str, version: str = "0.1.0-dev") -> InstallState:
        state = InstallState(
            model_id=model_id,
            status="ready",
            version=version,
            progress=1.0,
            installed_at=datetime.now(UTC).isoformat(),
            error=None,
            phase="ready",
            bytes_done=None,
            bytes_total=None,
            eta_seconds=0.0,
            message="Ready",
        )
        marker = self.root / model_id / "installed.json"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps({"model_id": model_id, "version": version}, indent=2))
        return self.update(state)

    def mark_failed(self, model_id: str, error: str) -> InstallState:
        state = self.get(model_id)
        state.status = "failed"
        state.error = error
        state.progress = 0.0
        state.phase = "failed"
        state.eta_seconds = None
        state.message = error
        return self.update(state)

    def mark_cancelled(self, model_id: str, message: str = "Install cancelled") -> InstallState:
        state = self.get(model_id)
        state.status = "cancelled"
        state.error = message
        state.progress = 0.0
        state.phase = "cancelled"
        state.eta_seconds = None
        state.message = message
        return self.update(state)

    def mark_progress(
        self,
        model_id: str,
        status: str,
        progress: float,
        *,
        phase: str | None = None,
        bytes_done: int | None = None,
        bytes_total: int | None = None,
        eta_seconds: float | None = None,
        message: str | None = None,
        clear_bytes: bool = False,
    ) -> InstallState:
        state = self.get(model_id)
        state.status = status
        state.progress = progress
        state.error = None
        if phase is not None:
            state.phase = phase
        elif state.phase is None:
            state.phase = status
        if clear_bytes:
            state.bytes_done = None
            state.bytes_total = None
            state.eta_seconds = None
        else:
            if bytes_done is not None:
                state.bytes_done = bytes_done
            if bytes_total is not None:
                state.bytes_total = bytes_total
            if eta_seconds is not None:
                state.eta_seconds = eta_seconds
        if message is not None:
            state.message = message
        return self.update(state)

    def clear(self, model_id: str) -> InstallState:
        """Reset install tracking to not_installed (does not delete weight files)."""
        self._state.pop(model_id, None)
        self._save()
        return InstallState(model_id=model_id)

    def model_dir(self, model_id: str) -> Path:
        return self.root / model_id

    def directory_size_bytes(self, path: Path | None = None) -> int:
        target = path or self.root
        if not target.exists():
            return 0
        total = 0
        for entry in target.rglob("*"):
            if entry.is_file():
                try:
                    total += entry.stat().st_size
                except OSError:
                    continue
        return total
