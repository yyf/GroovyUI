from __future__ import annotations

import uuid
from pathlib import Path

import numpy as np
import pytest

from groovy.executor.audio import AudioBuffer
from groovy.executor.cache import CacheStore, safe_cache_id


def test_safe_cache_id_accepts_uuid4() -> None:
    cid = str(uuid.uuid4())
    assert safe_cache_id(cid) == cid


@pytest.mark.parametrize("ok", ["left", "right", "a", "mix-1", "n2"])
def test_safe_cache_id_accepts_short_fixture_ids(ok: str) -> None:
    assert safe_cache_id(ok) == ok


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "../etc/passwd",
        "abc/../def",
        "foo/bar",
        r"foo\bar",
        "..",
        "has space-xxxxxxxx",
        "-leading-hyphen",
    ],
)
def test_safe_cache_id_rejects_traversal(bad: str) -> None:
    with pytest.raises(ValueError):
        safe_cache_id(bad)


def test_cache_store_read_meta_rejects_traversal(tmp_path: Path) -> None:
    store = CacheStore(tmp_path)
    with pytest.raises(ValueError, match="Invalid cache_id"):
        store.read_meta("../secret")


def test_cache_store_roundtrip_uuid(tmp_path: Path) -> None:
    store = CacheStore(tmp_path)
    pcm = np.zeros((1, 8), dtype=np.float64)
    buf = AudioBuffer.from_planar(pcm, sample_rate=48_000)
    store.write_audio(buf, pcm)
    meta = store.read_meta(buf.id)
    assert meta["id"] == buf.id
    _, loaded = store.load_audio(buf.id)
    assert loaded.shape == pcm.shape


def test_cache_store_provenance_rejects_encoded_traversal(tmp_path: Path) -> None:
    store = CacheStore(tmp_path)
    with pytest.raises(ValueError, match="Invalid cache_id"):
        store.read_provenance("..%2fetc%2fpasswd")
