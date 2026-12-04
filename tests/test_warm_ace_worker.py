"""B-MLOPS-002 — warm ACE worker reuses one process across GenerateAudio calls."""

from __future__ import annotations

import json
import os
import textwrap
from pathlib import Path

import pytest

from groovy.executor.cancel import JobCancelled
from groovy.executor.warm_worker import (
    WarmAiWorkerSession,
    shutdown_warm_ace_sessions,
    should_use_warm_ace,
    warm_ace_session_stats,
)
from groovy.executor.worker import (
    _clean_worker_error,
    _parse_worker_stdout_line,
    _resolve_worker_timeout,
    _serialize_kwargs,
    run_ai_worker,
)


@pytest.fixture(autouse=True)
def _clean_sessions() -> None:
    shutdown_warm_ace_sessions()
    yield
    shutdown_warm_ace_sessions()


def test_should_use_warm_ace_gates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROOVY_INFERENCE_STUB", raising=False)
    monkeypatch.setenv("GROOVY_WARM_ACE", "1")
    assert should_use_warm_ace("GenerateAudio", {"model": "ace-step-1.5-sft"})
    assert should_use_warm_ace("GenerateAudio", {"model": "ace-step-1.5"})
    assert not should_use_warm_ace("GenerateAudio", {"model": "musicgen-small"})
    assert not should_use_warm_ace("Denoise", {"model": "deepfilternet-v3"})
    monkeypatch.setenv("GROOVY_WARM_ACE", "0")
    assert not should_use_warm_ace("GenerateAudio", {"model": "ace-step-1.5-sft"})
    monkeypatch.setenv("GROOVY_WARM_ACE", "1")
    monkeypatch.setenv("GROOVY_INFERENCE_STUB", "1")
    assert not should_use_warm_ace("GenerateAudio", {"model": "ace-step-1.5-sft"})


def _fake_warm_worker_script(tmp_path: Path) -> Path:
    """Minimal NDJSON warm worker that counts process boots + requests."""
    script = tmp_path / "fake_warm_ace_worker.py"
    state = tmp_path / "fake_warm_state.json"
    state.write_text(json.dumps({"boots": 0, "requests": 0}))
    script.write_text(
        textwrap.dedent(
            f"""\
            import json, os, sys
            from pathlib import Path
            state_path = Path({str(state)!r})
            data = json.loads(state_path.read_text())
            data["boots"] = int(data.get("boots", 0)) + 1
            state_path.write_text(json.dumps(data))
            mode = os.environ.get("GROOVY_AI_WORKER_MODE", "")
            assert mode == "warm", mode
            for raw in sys.stdin:
                line = raw.strip()
                if not line:
                    continue
                payload = json.loads(line)
                if payload.get("cmd") == "shutdown":
                    sys.stdout.write(json.dumps({{"ok": True, "shutdown": True}}) + "\\n")
                    sys.stdout.flush()
                    break
                data = json.loads(state_path.read_text())
                data["requests"] = int(data.get("requests", 0)) + 1
                state_path.write_text(json.dumps(data))
                rid = payload.get("request_id")
                out = {{
                    "ok": True,
                    "request_id": rid,
                    "outputs": [{{"type": "AUDIO", "cache_id": f"fake-{{data['requests']}}"}}],
                }}
                sys.stdout.write(json.dumps(out) + "\\n")
                sys.stdout.flush()
            """
        )
    )
    return script


def test_warm_session_reuses_one_process(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROOVY_INFERENCE_STUB", raising=False)
    monkeypatch.setenv("GROOVY_WARM_ACE", "1")
    script = _fake_warm_worker_script(tmp_path)
    state = tmp_path / "fake_warm_state.json"

    session = WarmAiWorkerSession(tmp_path, idle_ttl_s=600)
    cmd = [os.environ.get("UV_PYTHON") or "python3", str(script)]
    # Prefer the same interpreter as the test process.
    import sys

    cmd = [sys.executable, str(script)]

    def _run_once() -> list[dict]:
        return session.run(
            "GenerateAudio",
            {"model": "ace-step-1.5-sft", "prompt": "x"},
            serialize_kwargs=_serialize_kwargs,
            parse_stdout_line=_parse_worker_stdout_line,
            clean_error=_clean_worker_error,
            resolve_timeout=_resolve_worker_timeout,
            worker_cmd=cmd,
        )

    out1 = _run_once()
    out2 = _run_once()
    out3 = _run_once()
    assert out1[0]["cache_id"] == "fake-1"
    assert out2[0]["cache_id"] == "fake-2"
    assert out3[0]["cache_id"] == "fake-3"
    data = json.loads(state.read_text())
    assert data["boots"] == 1
    assert data["requests"] == 3
    assert session.request_count == 3
    session.shutdown()


def test_warm_session_cancel_terminates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROOVY_INFERENCE_STUB", raising=False)
    import sys
    import time

    script = tmp_path / "slow_warm_worker.py"
    script.write_text(
        textwrap.dedent(
            """\
            import json, os, sys, time
            assert os.environ.get("GROOVY_AI_WORKER_MODE") == "warm"
            for raw in sys.stdin:
                payload = json.loads(raw)
                if payload.get("cmd") == "shutdown":
                    break
                time.sleep(30)
                sys.stdout.write(json.dumps({"ok": True, "outputs": []}) + "\\n")
                sys.stdout.flush()
            """
        )
    )
    session = WarmAiWorkerSession(tmp_path)
    cancelled = {"n": 0}

    def cancel_check() -> bool:
        cancelled["n"] += 1
        return cancelled["n"] > 2

    t0 = time.monotonic()
    with pytest.raises(JobCancelled):
        session.run(
            "GenerateAudio",
            {"model": "ace-step-1.5-sft"},
            serialize_kwargs=_serialize_kwargs,
            cancel_check=cancel_check,
            parse_stdout_line=_parse_worker_stdout_line,
            clean_error=_clean_worker_error,
            resolve_timeout=_resolve_worker_timeout,
            worker_cmd=[sys.executable, str(script)],
        )
    assert time.monotonic() - t0 < 10
    assert not session.is_alive()


def test_run_ai_worker_routes_ace_to_warm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROOVY_INFERENCE_STUB", raising=False)
    monkeypatch.setenv("GROOVY_WARM_ACE", "1")
    script = _fake_warm_worker_script(tmp_path)
    state = tmp_path / "fake_warm_state.json"
    import sys

    monkeypatch.setattr(
        "groovy.executor.warm_worker._worker_command",
        lambda: [sys.executable, str(script)],
    )

    for _ in range(2):
        outs = run_ai_worker(
            "GenerateAudio",
            {"model": "ace-step-1.5-sft", "prompt": "batch"},
            tmp_path,
        )
        assert outs and outs[0]["type"] == "AUDIO"

    data = json.loads(state.read_text())
    assert data["boots"] == 1
    assert data["requests"] == 2
    assert warm_ace_session_stats(tmp_path)["requests"] == 2
