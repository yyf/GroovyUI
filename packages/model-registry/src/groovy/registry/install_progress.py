"""Helpers for honest install progress (bytes + rolling ETA)."""

from __future__ import annotations

import time


class ByteProgressTracker:
    """Track download bytes and compute a rolling ETA (seconds)."""

    def __init__(self, *, min_sample_seconds: float = 0.5) -> None:
        self.min_sample_seconds = min_sample_seconds
        self._started_at = time.monotonic()
        self._last_emit_at = 0.0
        self.bytes_done = 0
        self.bytes_total: int | None = None

    def update(self, bytes_done: int, bytes_total: int | None) -> None:
        self.bytes_done = max(0, int(bytes_done))
        if bytes_total is not None and bytes_total > 0:
            self.bytes_total = int(bytes_total)

    def should_emit(self, *, throttle_seconds: float = 0.25) -> bool:
        now = time.monotonic()
        if now - self._last_emit_at >= throttle_seconds:
            self._last_emit_at = now
            return True
        if self.bytes_total and self.bytes_done >= self.bytes_total:
            self._last_emit_at = now
            return True
        return False

    def eta_seconds(self) -> float | None:
        total = self.bytes_total
        if total is None or total <= 0:
            return None
        done = self.bytes_done
        if done <= 0:
            return None
        if done >= total:
            return 0.0
        elapsed = time.monotonic() - self._started_at
        if elapsed < self.min_sample_seconds:
            return None
        rate = done / elapsed
        if rate <= 1e-6:
            return None
        return round((total - done) / rate, 1)

    def fraction_in_range(self, start: float, end: float) -> float:
        """Map bytes_done/total into [start, end]; fall back to start when unknown."""
        total = self.bytes_total
        if total is None or total <= 0:
            return start
        frac = min(1.0, max(0.0, self.bytes_done / total))
        return start + (end - start) * frac
