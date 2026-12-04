from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from groovy.executor.cancel import JobCancelled


def _resolve_worker_timeout(timeout: int | None) -> int | None:
    """Wall-clock limit in seconds, or ``None`` to wait until the worker exits / cancel.

    Default is unlimited so long Mac CPU/MPS video-to-audio jobs (first weight load) are not
    killed mid-inference. Set ``GROOVY_AI_WORKER_TIMEOUT`` (positive int) to cap.
    Explicit ``timeout=`` on the call wins over the env var.
    """
    if timeout is not None:
        return timeout if timeout > 0 else None
    raw = os.environ.get("GROOVY_AI_WORKER_TIMEOUT", "").strip()
    if not raw:
        return None
    try:
        parsed = int(raw)
    except ValueError:
        return None
    return parsed if parsed > 0 else None


def run_ai_worker(
    node_type: str,
    kwargs: dict[str, Any],
    project_dir: Path,
    *,
    timeout: int | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    # Gradio (and some Hub installs) may pull PyPI ``groovy``, which shadows
    # this workspace's ``groovy.nodes`` namespace used by the AI worker.
    try:
        from groovy.registry.installer import purge_conflicting_pypi_groovy

        purge_conflicting_pypi_groovy()
    except Exception:
        pass

    # B-MLOPS-002: reuse ACE worker across BatchPrompt /api/execute passes.
    from groovy.executor.warm_worker import run_warm_ace_worker, should_use_warm_ace

    if should_use_warm_ace(node_type, kwargs):
        return run_warm_ace_worker(
            node_type,
            kwargs,
            project_dir,
            serialize_kwargs=_serialize_kwargs,
            cancel_check=cancel_check,
            timeout=timeout,
            parse_stdout_line=_parse_worker_stdout_line,
            clean_error=_clean_worker_error,
            resolve_timeout=_resolve_worker_timeout,
        )

    worker_cmd = shutil.which("groovy-ai-worker")
    if worker_cmd:
        cmd = [worker_cmd]
    else:
        cmd = [sys.executable, "-m", "groovy.nodes.ai.worker"]

    resolved = project_dir.resolve()
    payload = {
        "node_type": node_type,
        "kwargs": _serialize_kwargs(kwargs),
        "project_dir": str(resolved),
    }
    env = os.environ.copy()
    env["GROOVY_PROJECT_DIR"] = str(resolved)
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(payload))
    proc.stdin.close()

    limit = _resolve_worker_timeout(timeout)
    started = time.monotonic()
    while proc.poll() is None:
        if cancel_check and cancel_check():
            _terminate_worker(proc)
            raise JobCancelled()
        if limit is not None and time.monotonic() - started > limit:
            _terminate_worker(proc)
            raise RuntimeError(f"AI worker timed out after {limit}s")
        time.sleep(0.25)

    stdout = proc.stdout.read() if proc.stdout else ""
    stderr = proc.stderr.read() if proc.stderr else ""
    if proc.returncode != 0:
        err = stderr.strip() or stdout.strip() or "AI worker failed"
        raise RuntimeError(_clean_worker_error(err))
    data = _parse_worker_stdout(stdout)
    return data.get("outputs", [])


def _terminate_worker(proc: subprocess.Popen[str]) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def _parse_worker_stdout(stdout: str) -> dict[str, Any]:
    text = stdout.strip()
    if not text:
        raise RuntimeError("AI worker returned empty output")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for line in reversed(text.splitlines()):
        candidate = line.strip()
        if not candidate.startswith("{"):
            continue
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    raise RuntimeError("AI worker returned invalid JSON")


def _parse_worker_stdout_line(line: str) -> dict[str, Any]:
    """Parse one NDJSON response line from a warm AI worker."""
    text = (line or "").strip()
    if not text:
        raise RuntimeError("Warm AI worker returned empty line")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Warm AI worker returned invalid JSON: {text[:200]}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("Warm AI worker JSON must be an object")
    return data


def _serialize_kwargs(kwargs: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in kwargs.items():
        if hasattr(value, "stems"):
            out[key] = {"type": "STEMS", "stems_id": value.id}
        elif getattr(value, "socket_type", None) == "SAMPLE_CHECK" and hasattr(value, "id"):
            out[key] = {"type": "SAMPLE_CHECK", "sample_check_id": value.id}
        elif getattr(value, "socket_type", None) == "GENERATE_LOG" and hasattr(value, "id"):
            out[key] = {"type": "GENERATE_LOG", "generate_log_id": value.id}
        elif hasattr(value, "record") and hasattr(value, "id"):
            out[key] = {"type": "AUTHENTICITY", "authenticity_id": value.id}
        elif hasattr(value, "midi_kind") and hasattr(value, "id"):
            out[key] = {"type": "MIDI", "midi_id": value.id}
        elif hasattr(value, "points") and hasattr(value, "source") and hasattr(value, "id"):
            out[key] = {"type": "TRAJECTORY", "trajectory_id": value.id}
            out[f"{key}_id"] = value.id
        elif hasattr(value, "values") and hasattr(value, "frame_count") and hasattr(value, "id"):
            out[key] = {"type": "AUTOMATION", "automation_id": value.id}
        elif hasattr(value, "objects") and hasattr(value, "beds"):
            out[key] = {"type": "OBA", "oba_id": value.id}
        elif hasattr(value, "layout_order") and hasattr(value, "channel_ordering"):
            out[key] = {"type": "AMBISONICS", "ambisonics_id": value.id}
            out[f"{key}_id"] = value.id
        elif hasattr(value, "id") and hasattr(value, "frame_count") and hasattr(value, "sample_rate"):
            out[key] = {"type": "AUDIO", "cache_id": value.id}
            out[f"{key}_id"] = value.id
        elif (
            hasattr(value, "id")
            and hasattr(value, "path")
            and type(value).__name__ == "ImageClip"
        ):
            out[key] = {"type": "IMAGE", "image_id": value.id}
            out[f"{key}_id"] = value.id
        elif (
            hasattr(value, "id")
            and hasattr(value, "path")
            and type(value).__name__ == "VideoClip"
        ):
            out[key] = {"type": "VIDEO", "video_id": value.id}
            out[f"{key}_id"] = value.id
        else:
            out[key] = value
    if "audio" in kwargs and hasattr(kwargs["audio"], "id"):
        out["audio_id"] = kwargs["audio"].id
    if "stems" in kwargs and hasattr(kwargs["stems"], "id"):
        out["stems_id"] = kwargs["stems"].id
    if "midi" in kwargs and hasattr(kwargs["midi"], "midi_kind"):
        out["midi_id"] = kwargs["midi"].id
    if "reference_audio" in kwargs and hasattr(kwargs["reference_audio"], "id"):
        out["audio_id"] = kwargs["reference_audio"].id
    if "image" in kwargs and hasattr(kwargs["image"], "id"):
        out["image_id"] = kwargs["image"].id
    if "video" in kwargs and hasattr(kwargs["video"], "id"):
        out["video_id"] = kwargs["video"].id
    if "ambisonics" in kwargs and hasattr(kwargs["ambisonics"], "id"):
        out["ambisonics_id"] = kwargs["ambisonics"].id
    if "trajectory" in kwargs and hasattr(kwargs["trajectory"], "id"):
        out["trajectory_id"] = kwargs["trajectory"].id
    return out


def _clean_worker_error(stderr: str) -> str:
    text = stderr.strip()
    if not text:
        return "AI worker failed"

    for line in reversed(text.splitlines()):
        stripped = line.strip()
        if stripped.startswith("RuntimeError:"):
            msg = stripped.removeprefix("RuntimeError:").strip()
            if msg and msg != "runtime.":
                return msg

    import re

    import_err = re.search(
        r"(ImportError|ModuleNotFoundError):(?:[^\n]|\n(?!Traceback|  File ))+",
        text,
        flags=re.IGNORECASE,
    )
    if import_err:
        return " ".join(import_err.group(0).split())

    for line in reversed(text.splitlines()):
        stripped = line.strip()
        if stripped.startswith(("OSError:", "ValueError:")):
            return stripped

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in reversed(lines):
        if line.startswith("Traceback"):
            continue
        if line.startswith("File "):
            continue
        if line in {"runtime.", "runtime", "ImportError:"}:
            continue
        if len(line) > 12:
            return line

    return lines[-1] if lines else "AI worker failed"
