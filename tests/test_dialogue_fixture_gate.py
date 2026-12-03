"""Fail-closed gate: dialogue fixture must be present for cold/hero Whisper paths."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIALOGUE_GOLDEN = ROOT / "tests" / "golden" / "fixtures" / "dialogue_48k.wav"
PODCAST_SHIPPED = ROOT / "assets" / "samples" / "podcast_denoise_demo.wav"


def test_dialogue_golden_fixture_present() -> None:
    assert DIALOGUE_GOLDEN.is_file(), (
        "Missing tests/golden/fixtures/dialogue_48k.wav — cold/hero Whisper gates "
        "must fail closed (do not skip). Restore the tracked golden fixture."
    )
    assert DIALOGUE_GOLDEN.stat().st_size > 1_000


def test_podcast_denoise_demo_shipped() -> None:
    assert PODCAST_SHIPPED.is_file(), (
        "Missing assets/samples/podcast_denoise_demo.wav — cold podcast gate "
        "must use the shipped demo WAV (git allowlisted), not a synthetic tone."
    )
    assert PODCAST_SHIPPED.stat().st_size > 1_000
