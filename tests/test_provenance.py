from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from groovy.executor import Executor
from groovy.executor.cache import CacheStore
from groovy.executor.provenance import (
    apply_record_integrity,
    build_lineage_chain,
    build_lineage_graph,
    disclosure_summary,
    sanitize_widgets,
    summarize_workflow_outputs,
    verify_record_integrity,
)
from groovy.nodes.ai import register_all as register_ai
from groovy.nodes.core import register_all
from groovy.registry import ModelRegistry
from groovy.schema.models import Workflow

register_all()
register_ai()

ROOT = Path(__file__).resolve().parents[1]
from template_fixtures import require_template
TEMPLATE = require_template("podcast-denoise")


@pytest.fixture
def project_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("GROOVY_INFERENCE_STUB", "1")
    assets = tmp_path / "assets" / "samples"
    assets.mkdir(parents=True)
    sr = 48000
    duration = 0.5
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    tone = 0.25 * np.sin(2 * np.pi * 440 * t)
    sf.write(assets / "dialogue_48k.wav", tone, sr)
    registry = ModelRegistry(tmp_path)
    registry.installer.install("deepfilternet-v3")
    return tmp_path


def test_disclosure_summary_labels_lora_adapters() -> None:
    chain = [
        {
            "contribution": {"class": "ai_generated"},
            "models": [
                {"registry_id": "ace-step-1.5-2b-turbo", "role": "base"},
                {"registry_id": "ace-step-cny-lora", "role": "adapter", "lora_scale": 0.85},
            ],
        }
    ]
    text = disclosure_summary(chain)
    assert "ace-step-1.5-2b-turbo" in text
    assert "ace-step-cny-lora (LoRA ×0.85)" in text


def test_provenance_chain_has_parents(project_dir: Path) -> None:
    workflow = Workflow.model_validate(json.loads(TEMPLATE.read_text()))
    for node in workflow.nodes:
        if node.type == "LoadAudio":
            node.widgets["path"] = "assets/samples/dialogue_48k.wav"

    executor = Executor(project_dir)
    result = executor.execute(workflow, target_nodes=["n4"])
    assert result.status == "completed", result.error

    preview_id = result.outputs["n4"]["cache_id"]
    chain = build_lineage_chain(executor.cache, preview_id)
    assert len(chain) >= 2
    assert chain[0]["node"]["node_type"] in {"Normalize", "PreviewAudio"}
    disclosure = disclosure_summary(chain)
    assert "AI" in disclosure or "ai" in disclosure.lower()

    summary = summarize_workflow_outputs(executor.cache, result.outputs, target_node_id="n4")
    assert summary["contains_ai"] is True
    assert summary["focus_disclosure"]
    focus = next(e for e in summary["entries"] if e["node_id"] == "n4")
    assert focus["lineage"]["root_cache_id"] == preview_id
    assert len(focus["lineage"]["nodes"]) >= 2
    assert focus["lineage"]["edges"]


def test_save_audio_writes_provenance_sidecar(project_dir: Path) -> None:
    workflow = Workflow.model_validate(json.loads(TEMPLATE.read_text()))
    for node in workflow.nodes:
        if node.type == "LoadAudio":
            node.widgets["path"] = "assets/samples/dialogue_48k.wav"

    executor = Executor(
        project_dir,
        model_metadata_resolver=lambda model_id: {
            "name": "DeepFilterNet v3",
            "version": "0.5.6",
            "task_types": ["denoise"],
            "license": {"spdx": "MIT", "commercial_ok": True},
            "weights": [{"filename": "model.tar.gz", "sha256": "sha256:abc"}],
        }
        if model_id == "deepfilternet-v3"
        else None,
    )
    result = executor.execute(workflow, target_nodes=["n2"])
    assert result.status == "completed"

    cache_id = result.outputs["n2"]["cache_id"]
    from groovy.nodes.core.nodes import SaveAudio

    node = SaveAudio()
    from groovy.executor.engine import JobContext

    ctx = JobContext(project_dir=project_dir, cache=executor.cache, job_id="test")
    node.bind_context(ctx)
    buffer, _ = executor.cache.load_audio(cache_id)
    written, = node.run(audio=buffer, filename="exports/test-out.wav")
    out = Path(written)
    sidecar = out.with_name(f"{out.stem}.provenance.json")
    assert out.name.startswith("test-out-")
    assert sidecar.exists()
    record = json.loads(sidecar.read_text())
    audio_digest = hashlib.sha256(out.read_bytes()).hexdigest()
    assert record["artifact"]["filename"] == out.name
    assert record["artifact"]["format"] == "WAV"
    assert record["artifact"]["sample_rate"] == 48000
    assert record["artifact"]["file_hash"] == f"sha256:{audio_digest}"
    assert record["artifact"]["source_audio_content_hash"].startswith("sha256:")
    assert len(record["lineage"]["nodes"]) >= 2
    assert record["lineage"]["edges"]
    assert "AI" in record["disclosure"]["summary"]
    assert record["disclosure"]["not_legal_advice"] is True
    assert record["compliance"]["review_required"] is True
    assert record["compliance"]["models"][0]["license"]["spdx"] == "MIT"
    assert verify_record_integrity(record) is True
    model = record["models"][0]
    assert model["registry_id"] == "deepfilternet-v3"
    assert model["version"] == "0.5.6"
    assert model["license"]["spdx"] == "MIT"
    assert str(project_dir) not in sidecar.read_text()


def test_provenance_redacts_prompts_secrets_and_absolute_paths() -> None:
    widgets, conditioning = sanitize_widgets(
        {
            "prompt": "private client prompt",
            "api_token": "hf_secret",
            "source_path": "/Users/client/private.wav",
            "relative_path": "assets/reference.wav",
            "seed": 42,
        }
    )

    payload = json.dumps(widgets)
    assert "private client prompt" not in payload
    assert "hf_secret" not in payload
    assert "/Users/client" not in payload
    assert widgets["prompt"]["sha256"].startswith("sha256:")
    assert widgets["api_token"] == "[redacted]"
    assert widgets["source_path"] == {
        "path_redacted": True,
        "basename": "private.wav",
    }
    assert widgets["relative_path"] == "assets/reference.wav"
    assert conditioning["prompts_redacted"] is True

    record = apply_record_integrity({"schema_version": "1.0.0", "parents": []})
    assert verify_record_integrity(record) is True
    record["schema_version"] = "tampered"
    assert verify_record_integrity(record) is False


def test_save_video_writes_saveaudio_class_provenance_sidecar(
    project_dir: Path,
) -> None:
    from groovy.executor.media_io import ffmpeg_available

    if not ffmpeg_available():
        pytest.skip("ffmpeg not on PATH (SaveVideo provenance)")

    import subprocess

    from groovy.schema.models import Link, NodeInstance, WorkflowMetadata

    samples = project_dir / "assets" / "samples"
    clip = samples / "clip.mov"
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=160x120:d=0.4",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=mono:d=0.4",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(clip),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr

    workflow = Workflow(
        schema_version="1.0.0",
        groovy_version="0.0.0",
        id="save-video-provenance",
        metadata=WorkflowMetadata(title="save-video-provenance"),
        nodes=[
            NodeInstance(
                id="n0",
                type="LoadAudio",
                pos={"x": 0, "y": 0},
                widgets={"path": "assets/samples/dialogue_48k.wav"},
            ),
            NodeInstance(
                id="n1",
                type="Denoise",
                pos={"x": 160, "y": 0},
                widgets={"model": "deepfilternet-v3"},
            ),
            NodeInstance(
                id="n2",
                type="MuxVideo",
                pos={"x": 320, "y": 0},
                widgets={"path": "assets/samples/clip.mov"},
            ),
            NodeInstance(
                id="n3",
                type="SaveVideo",
                pos={"x": 480, "y": 0},
                widgets={"path": "exports", "filename": "rescored.mp4"},
            ),
        ],
        links=[
            Link(id="l0", **{"from": ["n0", 0], "to": ["n1", 0], "type": "AUDIO"}),
            Link(id="l1", **{"from": ["n1", 0], "to": ["n2", 0], "type": "AUDIO"}),
            Link(id="l2", **{"from": ["n2", 0], "to": ["n3", 0], "type": "VIDEO"}),
        ],
    )

    executor = Executor(
        project_dir,
        model_metadata_resolver=lambda model_id: {
            "name": "DeepFilterNet v3",
            "version": "0.5.6",
            "task_types": ["denoise"],
            "license": {"spdx": "MIT", "commercial_ok": True},
            "weights": [{"filename": "model.tar.gz", "sha256": "sha256:abc"}],
        }
        if model_id == "deepfilternet-v3"
        else None,
    )
    out = executor.execute(workflow, target_nodes=["n3"])
    assert out.status == "completed", out.error

    save_out = out.outputs["n3"]
    assert save_out["type"] == "MULTI"
    slots = save_out["outputs"]
    rel = slots[0]["path"]
    provenance_rel = slots[0]["provenance_path"]
    saved = project_dir / rel
    sidecar = project_dir / provenance_rel
    assert saved.is_file()
    assert sidecar.is_file()

    record = json.loads(sidecar.read_text())
    video_digest = hashlib.sha256(saved.read_bytes()).hexdigest()
    assert record["artifact"]["filename"] == saved.name
    assert record["artifact"]["media_type"] == "video/mp4"
    assert record["artifact"]["file_hash"] == f"sha256:{video_digest}"
    assert record["artifact"]["source_video_content_hash"].startswith("sha256:")
    assert len(record["lineage"]["nodes"]) >= 3
    assert record["lineage"]["edges"]
    assert "AI" in record["disclosure"]["summary"]
    assert record["disclosure"]["not_legal_advice"] is True
    assert record["compliance"]["review_required"] is True
    assert record["compliance"]["models"][0]["license"]["spdx"] == "MIT"
    assert record["content_credentials"]["status"] == "off"
    assert verify_record_integrity(record) is True
    assert any(
        m.get("registry_id") == "deepfilternet-v3" for m in record.get("models") or []
    ) or any(
        m.get("registry_id") == "deepfilternet-v3"
        for node in record["lineage"]["nodes"]
        for m in node.get("models") or []
    )
    assert str(project_dir) not in sidecar.read_text()


def test_export_lineage_preserves_branching_dag(tmp_path: Path) -> None:
    cache = CacheStore(tmp_path)
    for cache_id in ("left", "right"):
        cache.write_provenance(
            cache_id,
            apply_record_integrity(
                {
                    "schema_version": "1.1.0",
                    "cache_id": cache_id,
                    "node": {"node_id": cache_id, "node_type": "LoadAudio"},
                    "contribution": {"class": "human_recorded"},
                    "models": [],
                    "parents": [],
                }
            ),
        )
    cache.write_provenance(
        "mix",
        apply_record_integrity(
            {
                "schema_version": "1.1.0",
                "cache_id": "mix",
                "node": {"node_id": "mix", "node_type": "Mix"},
                "contribution": {"class": "mixed"},
                "models": [],
                "parents": [
                    {"cache_id": "left"},
                    {"cache_id": "right"},
                ],
            }
        ),
    )

    lineage = build_lineage_graph(cache, "mix")

    assert {node["cache_id"] for node in lineage["nodes"]} == {
        "left",
        "right",
        "mix",
    }
    assert {
        (edge["from_cache_id"], edge["to_cache_id"])
        for edge in lineage["edges"]
    } == {("left", "mix"), ("right", "mix")}
