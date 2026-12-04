"""Warm AI worker sessions — keep ACE weights loaded across BatchPrompt executes.

B-MLOPS-002 / feat/runtime-warm-ace-batch: studio BatchPrompt runs one ``/api/execute``
per prompt. One-shot workers reload ACE every take. A warm session keeps a single
``groovy-ai-worker`` process alive and reuses ``ace_step_runner``'s in-process
pipeline cache.

Not a live/DAW engine — offline takes only. Cancel terminates the session.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from groovy.executor.cancel import JobCancelled

# Idle eviction so a finished Rescore batch does not pin RAM forever.
_DEFAULT_IDLE_TTL_S = 15 * 60


def warm_ace_enabled() -> bool:
    raw = os.environ.get("GROOVY_WARM_ACE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def inference_stub_enabled() -> bool:
    raw = os.environ.get("GROOVY_INFERENCE_STUB", "").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def is_ace_generate_audio(node_type: str, kwargs: dict[str, Any]) -> bool:
    if node_type != "GenerateAudio":
        return False
    model = str(kwargs.get("model") or "").strip().lower()
    return model.startswith("ace-step")


def should_use_warm_ace(node_type: str, kwargs: dict[str, Any]) -> bool:
    if not warm_ace_enabled():
        return False
    if inference_stub_enabled():
        # Stub path is already seconds-fast; avoid holding a warm process in CI.
        return False
    return is_ace_generate_audio(node_type, kwargs)


class WarmAiWorkerSession:
    """One long-lived AI worker process (NDJSON request/response on stdio)."""

    def __init__(self, project_dir: Path, *, idle_ttl_s: float = _DEFAULT_IDLE_TTL_S) -> None:
        self.project_dir = project_dir.resolve()
        self.idle_ttl_s = idle_ttl_s
        self._lock = threading.RLock()
        self._proc: subprocess.Popen[str] | None = None
        self._stderr_thread: threading.Thread | None = None
        self._stderr_chunks: list[str] = []
        self._last_used = time.monotonic()
        self._request_count = 0

    @property
    def request_count(self) -> int:
        return self._request_count

    def is_alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def shutdown(self) -> None:
        with self._lock:
            proc = self._proc
            self._proc = None
            if proc is None:
                return
            if proc.poll() is None:
                try:
                    if proc.stdin and not proc.stdin.closed:
                        proc.stdin.write(json.dumps({"cmd": "shutdown"}) + "\n")
                        proc.stdin.flush()
                except Exception:
                    pass
                _terminate_worker(proc)
            self._last_used = time.monotonic()

    def run(
        self,
        node_type: str,
        kwargs: dict[str, Any],
        *,
        serialize_kwargs: Callable[[dict[str, Any]], dict[str, Any]],
        cancel_check: Callable[[], bool] | None = None,
        timeout: int | None = None,
        parse_stdout_line: Callable[[str], dict[str, Any]],
        clean_error: Callable[[str], str],
        resolve_timeout: Callable[[int | None], int | None],
        worker_cmd: list[str],
    ) -> list[dict[str, Any]]:
        with self._lock:
            self._evict_if_idle_unlocked()
            self._ensure_started_unlocked(worker_cmd)
            assert self._proc is not None and self._proc.stdin is not None
            assert self._proc.stdout is not None

            request_id = uuid.uuid4().hex
            payload = {
                "mode": "warm",
                "request_id": request_id,
                "node_type": node_type,
                "kwargs": serialize_kwargs(kwargs),
                "project_dir": str(self.project_dir),
            }
            try:
                self._proc.stdin.write(json.dumps(payload) + "\n")
                self._proc.stdin.flush()
            except Exception as exc:
                self.shutdown()
                raise RuntimeError(f"Warm AI worker stdin failed: {exc}") from exc

            limit = resolve_timeout(timeout)
            started = time.monotonic()
            while True:
                if cancel_check and cancel_check():
                    self.shutdown()
                    raise JobCancelled()
                if limit is not None and time.monotonic() - started > limit:
                    self.shutdown()
                    raise RuntimeError(f"Warm AI worker timed out after {limit}s")
                if self._proc.poll() is not None:
                    err = "".join(self._stderr_chunks).strip() or "Warm AI worker exited"
                    self.shutdown()
                    raise RuntimeError(clean_error(err))

                line = self._readline_with_cancel(cancel_check=cancel_check, limit=limit, started=started)
                if line is None:
                    continue
                data = parse_stdout_line(line)
                if data.get("request_id") and data.get("request_id") != request_id:
                    # Stale / unrelated line — ignore.
                    continue
                if not data.get("ok", True) and "error" in data:
                    raise RuntimeError(clean_error(str(data.get("error") or "Warm AI worker failed")))
                if "outputs" not in data and "error" in data:
                    raise RuntimeError(clean_error(str(data.get("error") or "Warm AI worker failed")))
                self._request_count += 1
                self._last_used = time.monotonic()
                return list(data.get("outputs") or [])

    def _readline_with_cancel(
        self,
        *,
        cancel_check: Callable[[], bool] | None,
        limit: int | None,
        started: float,
    ) -> str | None:
        """Non-blocking-ish readline via short timeouts on a helper thread."""
        assert self._proc is not None and self._proc.stdout is not None
        holder: list[str | None] = [None]
        error: list[BaseException] = []

        def _read() -> None:
            try:
                holder[0] = self._proc.stdout.readline()  # type: ignore[union-attr]
            except BaseException as exc:  # noqa: BLE001 — surface to waiter
                error.append(exc)

        reader = threading.Thread(target=_read, name="warm-ai-stdout", daemon=True)
        reader.start()
        while reader.is_alive():
            if cancel_check and cancel_check():
                self.shutdown()
                raise JobCancelled()
            if limit is not None and time.monotonic() - started > limit:
                self.shutdown()
                raise RuntimeError(f"Warm AI worker timed out after {limit}s")
            reader.join(timeout=0.25)
        if error:
            self.shutdown()
            raise RuntimeError(f"Warm AI worker stdout failed: {error[0]}") from error[0]
        line = holder[0]
        if line is None or line == "":
            # EOF
            err = "".join(self._stderr_chunks).strip() or "Warm AI worker closed stdout"
            self.shutdown()
            raise RuntimeError(err)
        return line.strip()

    def _evict_if_idle_unlocked(self) -> None:
        if not self.is_alive():
            return
        if time.monotonic() - self._last_used > self.idle_ttl_s:
            self.shutdown()

    def _ensure_started_unlocked(self, worker_cmd: list[str]) -> None:
        if self.is_alive():
            return
        env = os.environ.copy()
        env["GROOVY_PROJECT_DIR"] = str(self.project_dir)
        env["GROOVY_AI_WORKER_MODE"] = "warm"
        self._stderr_chunks = []
        self._proc = subprocess.Popen(
            worker_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            bufsize=1,
        )
        self._stderr_thread = threading.Thread(
            target=self._drain_stderr,
            name="warm-ai-stderr",
            daemon=True,
        )
        self._stderr_thread.start()
        self._last_used = time.monotonic()

    def _drain_stderr(self) -> None:
        proc = self._proc
        if proc is None or proc.stderr is None:
            return
        try:
            for line in proc.stderr:
                self._stderr_chunks.append(line)
                if len(self._stderr_chunks) > 400:
                    self._stderr_chunks = self._stderr_chunks[-200:]
        except Exception:
            pass


_SESSIONS: dict[str, WarmAiWorkerSession] = {}
_SESSIONS_LOCK = threading.Lock()


def get_warm_ace_session(project_dir: Path) -> WarmAiWorkerSession:
    key = str(project_dir.resolve())
    with _SESSIONS_LOCK:
        session = _SESSIONS.get(key)
        if session is None:
            session = WarmAiWorkerSession(project_dir)
            _SESSIONS[key] = session
        return session


def shutdown_warm_ace_sessions() -> None:
    with _SESSIONS_LOCK:
        sessions = list(_SESSIONS.values())
        _SESSIONS.clear()
    for session in sessions:
        session.shutdown()


def warm_ace_session_stats(project_dir: Path | None = None) -> dict[str, Any]:
    with _SESSIONS_LOCK:
        if project_dir is None:
            return {
                "sessions": len(_SESSIONS),
                "alive": sum(1 for s in _SESSIONS.values() if s.is_alive()),
                "requests": sum(s.request_count for s in _SESSIONS.values()),
            }
        session = _SESSIONS.get(str(project_dir.resolve()))
        if session is None:
            return {"sessions": 0, "alive": 0, "requests": 0}
        return {
            "sessions": 1,
            "alive": int(session.is_alive()),
            "requests": session.request_count,
        }


def _worker_command() -> list[str]:
    worker_cmd = shutil.which("groovy-ai-worker")
    if worker_cmd:
        return [worker_cmd]
    return [sys.executable, "-m", "groovy.nodes.ai.worker"]


def run_warm_ace_worker(
    node_type: str,
    kwargs: dict[str, Any],
    project_dir: Path,
    *,
    serialize_kwargs: Callable[[dict[str, Any]], dict[str, Any]],
    cancel_check: Callable[[], bool] | None = None,
    timeout: int | None = None,
    parse_stdout_line: Callable[[str], dict[str, Any]],
    clean_error: Callable[[str], str],
    resolve_timeout: Callable[[int | None], int | None],
) -> list[dict[str, Any]]:
    session = get_warm_ace_session(project_dir)
    return session.run(
        node_type,
        kwargs,
        serialize_kwargs=serialize_kwargs,
        cancel_check=cancel_check,
        timeout=timeout,
        parse_stdout_line=parse_stdout_line,
        clean_error=clean_error,
        resolve_timeout=resolve_timeout,
        worker_cmd=_worker_command(),
    )


def _terminate_worker(proc: subprocess.Popen[str]) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
