from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from groovy.executor import Executor
from groovy.schema.models import Workflow


def run_batch_render(
    executor: Executor,
    workflow: Workflow,
    *,
    input_dir: str,
    file_glob: str = "*.{wav,flac,WAV,FLAC}",
    load_node_id: str | None = None,
    target_nodes: list[str] | None = None,
) -> dict[str, Any]:
    """Run workflow once per audio file in input_dir, patching LoadAudio path each time."""
    project_dir = executor.project_dir
    in_root = executor.cache.resolve_project_path(input_dir)
    if not in_root.is_dir():
        raise FileNotFoundError(f"INPUT_DIR_NOT_FOUND: {input_dir}")

    load_id = load_node_id or _first_load_audio_id(workflow)
    if not load_id:
        raise ValueError("No LoadAudio node found — set load_node_id explicitly.")

    patterns = [p.strip() for p in file_glob.split(",") if p.strip()]
    files: list[Path] = []
    for pattern in patterns:
        files.extend(in_root.glob(pattern))
    files = sorted({f.resolve() for f in files if f.is_file()})

    runs: list[dict[str, Any]] = []
    for file_path in files:
        try:
            rel = file_path.relative_to(project_dir)
        except ValueError as exc:
            raise ValueError(f"Input file escapes project directory: {file_path}") from exc

        patched = _patch_load_path(workflow, load_id, rel.as_posix())
        result = executor.execute(patched, target_nodes=target_nodes)
        runs.append(
            {
                "input_path": rel.as_posix(),
                "status": result.status,
                "job_id": result.job_id,
                "outputs": result.outputs,
                "error": result.error,
                "manifest_path": result.manifest_path,
            }
        )

    completed = sum(1 for run in runs if run["status"] == "completed")
    return {
        "input_dir": input_dir,
        "file_glob": file_glob,
        "load_node_id": load_id,
        "total": len(runs),
        "completed": completed,
        "failed": len(runs) - completed,
        "runs": runs,
    }


def parse_batch_prompts(raw: str) -> list[str]:
    """Split BatchPrompt prompts widget (--- separators, else one per line)."""
    text = str(raw or "").replace("\r\n", "\n").strip()
    if not text:
        return []
    if "\n---\n" in f"\n{text}\n" or text.startswith("---\n") or "\n---" in text:
        parts: list[str] = []
        buf: list[str] = []
        for line in text.split("\n"):
            if line.strip() == "---":
                chunk = "\n".join(buf).strip()
                if chunk:
                    parts.append(chunk)
                buf = []
            else:
                buf.append(line)
        chunk = "\n".join(buf).strip()
        if chunk:
            parts.append(chunk)
        return parts
    return [line.strip() for line in text.split("\n") if line.strip()]


def find_prompt_batch_driver(workflow: Workflow) -> str | None:
    """Return BatchPrompt id when SaveVideo.done (PING) is wired to its advance inlet."""
    batch_ids = {n.id for n in workflow.nodes if n.type == "BatchPrompt"}
    if not batch_ids:
        return None
    save_ping_slots: dict[str, int] = {}
    for node in workflow.nodes:
        if node.type != "SaveVideo":
            continue
        # SaveVideo OUTPUT_NAMES = (path, done) → slot 1 is PING
        save_ping_slots[node.id] = 1
    if not save_ping_slots:
        return None
    for link in workflow.links:
        if str(link.type or "").upper() != "PING":
            continue
        src_id, src_slot = str(link.from_[0]), int(link.from_[1])
        dst_id, dst_slot = str(link.to[0]), int(link.to[1])
        if src_id not in save_ping_slots:
            continue
        if save_ping_slots[src_id] != src_slot:
            continue
        if dst_id in batch_ids and dst_slot == 0:
            return dst_id
    return None


def run_prompt_batch(
    executor: Executor,
    workflow: Workflow,
    *,
    batch_node_id: str | None = None,
    target_nodes: list[str] | None = None,
    save_node_id: str | None = None,
    on_pass: Any | None = None,
) -> dict[str, Any]:
    """Run one offline execute per BatchPrompt entry; advance after each successful SaveVideo.

    PING wiring (SaveVideo.done → BatchPrompt.advance) declares the loop; each pass is a
    fresh DAG execute with updated ``index`` / ``led`` widgets — not a live bang bus.
    """
    batch_id = batch_node_id or find_prompt_batch_driver(workflow)
    if not batch_id:
        raise ValueError(
            "No BatchPrompt batch loop found — wire SaveVideo.done (PING) → BatchPrompt.advance."
        )
    batch_node = next((n for n in workflow.nodes if n.id == batch_id), None)
    if batch_node is None:
        raise ValueError(f"BatchPrompt node not found: {batch_id}")

    prompts = parse_batch_prompts(str((batch_node.widgets or {}).get("prompts") or ""))
    if not prompts:
        raise ValueError("BatchPrompt has an empty prompts list.")

    save_id = save_node_id or _first_save_video_id(workflow)
    # PING feedback is not a dataflow edge — always target SaveVideo so each pass exports.
    if target_nodes is None:
        exec_targets = [save_id] if save_id else None
    elif save_id and save_id not in target_nodes:
        exec_targets = [*target_nodes, save_id]
    else:
        exec_targets = target_nodes
    runs: list[dict[str, Any]] = []

    for index, prompt in enumerate(prompts):
        led = "processing"
        patched = _patch_batch_prompt(
            workflow,
            batch_id,
            index=index,
            led=led,
            save_node_id=save_id,
            prompt_index=index,
        )
        if on_pass:
            on_pass(
                {
                    "index": index,
                    "total": len(prompts),
                    "led": led,
                    "prompt": prompt,
                    "batch_node_id": batch_id,
                }
            )
        result = executor.execute(patched, target_nodes=exec_targets)
        run = {
            "index": index,
            "prompt": prompt,
            "status": result.status,
            "job_id": result.job_id,
            "outputs": result.outputs,
            "error": result.error,
            "manifest_path": result.manifest_path,
        }
        runs.append(run)
        if result.status != "completed":
            _ = _patch_batch_prompt(
                workflow,
                batch_id,
                index=index,
                led="warning",
                save_node_id=None,
                prompt_index=index,
            )
            if on_pass:
                on_pass(
                    {
                        "index": index,
                        "total": len(prompts),
                        "led": "warning",
                        "prompt": prompt,
                        "batch_node_id": batch_id,
                        "error": result.error,
                    }
                )
            break
    else:
        if on_pass:
            on_pass(
                {
                    "index": len(prompts) - 1,
                    "total": len(prompts),
                    "led": "done",
                    "prompt": prompts[-1],
                    "batch_node_id": batch_id,
                }
            )

    completed = sum(1 for run in runs if run["status"] == "completed")
    final_led = "done" if completed == len(prompts) else "warning" if runs else "ready"
    return {
        "batch_node_id": batch_id,
        "total": len(prompts),
        "completed": completed,
        "failed": len(runs) - completed,
        "led": final_led,
        "runs": runs,
    }


def _first_load_audio_id(workflow: Workflow) -> str | None:
    for node in workflow.nodes:
        if node.type == "LoadAudio":
            return node.id
    return None


def _first_save_video_id(workflow: Workflow) -> str | None:
    for node in workflow.nodes:
        if node.type == "SaveVideo":
            return node.id
    return None


def _patch_load_path(workflow: Workflow, load_node_id: str, path: str) -> Workflow:
    data = json.loads(workflow.model_dump_json(by_alias=True))
    for node in data["nodes"]:
        if node["id"] == load_node_id:
            node.setdefault("widgets", {})["path"] = path
            break
    return Workflow.model_validate(data)


def _patch_batch_prompt(
    workflow: Workflow,
    batch_node_id: str,
    *,
    index: int,
    led: str,
    save_node_id: str | None,
    prompt_index: int,
) -> Workflow:
    data = json.loads(workflow.model_dump_json(by_alias=True))
    for node in data["nodes"]:
        if node["id"] == batch_node_id:
            widgets = node.setdefault("widgets", {})
            widgets["index"] = int(index)
            widgets["led"] = str(led)
        if save_node_id and node["id"] == save_node_id:
            widgets = node.setdefault("widgets", {})
            base = str(widgets.get("filename") or "output.mp4")
            stem = Path(base).stem
            # Avoid stacking p00_p01… across patches of the same workflow object.
            stem = stem.split("-p")[0] if "-p" in stem else stem
            suffix = Path(base).suffix or ".mp4"
            widgets["filename"] = f"{stem}-p{prompt_index:02d}{suffix}"
    return Workflow.model_validate(data)
