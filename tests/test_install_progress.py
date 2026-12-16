from __future__ import annotations

import time
from pathlib import Path

from groovy.registry.download import download_file
from groovy.registry.install_progress import ByteProgressTracker
from groovy.registry.models import InstallState
from groovy.registry.store import InstallStore


def test_byte_progress_tracker_eta_and_fraction(monkeypatch) -> None:
    tracker = ByteProgressTracker(min_sample_seconds=0.0)
    started = time.monotonic()
    monkeypatch.setattr(time, "monotonic", lambda: started)
    tracker.update(0, 1000)
    assert tracker.eta_seconds() is None

    monkeypatch.setattr(time, "monotonic", lambda: started + 2.0)
    tracker.update(250, 1000)
    eta = tracker.eta_seconds()
    assert eta is not None
    assert 5.5 <= eta <= 6.5
    assert abs(tracker.fraction_in_range(0.45, 0.85) - 0.55) < 0.001


def test_byte_progress_tracker_throttle() -> None:
    tracker = ByteProgressTracker()
    assert tracker.should_emit(throttle_seconds=0.25)
    assert not tracker.should_emit(throttle_seconds=10.0)
    tracker.update(100, 100)
    assert tracker.should_emit(throttle_seconds=10.0)


def test_download_file_reports_progress(tmp_path: Path, monkeypatch) -> None:
    dest = tmp_path / "weights.bin"
    # Larger than CHUNK_SIZE so progress emits mid-download.
    from groovy.registry.download import CHUNK_SIZE

    payload = b"x" * (CHUNK_SIZE + 1024)
    events: list[tuple[int, int | None]] = []

    class _Resp:
        headers = {"Content-Length": str(len(payload))}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, size: int = -1) -> bytes:
            if not hasattr(self, "_data"):
                self._data = payload
            chunk = self._data[:size] if size and size > 0 else self._data
            self._data = self._data[len(chunk) :]
            return chunk

    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *_args, **_kwargs: _Resp(),
    )
    download_file(
        "https://huggingface.co/org/model/resolve/main/weights.bin",
        dest,
        on_progress=lambda done, total: events.append((done, total)),
    )
    assert dest.read_bytes() == payload
    assert events[0] == (0, len(payload))
    assert events[-1][0] == len(payload)
    assert events[-1][1] == len(payload)
    assert any(done > 0 and done < len(payload) for done, _ in events)


def test_install_store_progress_fields(tmp_path: Path) -> None:
    store = InstallStore(tmp_path)
    state = store.mark_progress(
        "demo-model",
        "downloading",
        0.5,
        phase="downloading",
        bytes_done=512,
        bytes_total=1024,
        eta_seconds=12.5,
        message="Downloading weights 1/1",
    )
    assert state.phase == "downloading"
    assert state.bytes_done == 512
    assert state.bytes_total == 1024
    assert state.eta_seconds == 12.5
    assert state.message == "Downloading weights 1/1"
    dumped = InstallState.model_validate(state.model_dump())
    assert dumped.bytes_done == 512
