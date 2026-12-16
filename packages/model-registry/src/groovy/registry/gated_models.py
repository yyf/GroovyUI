"""Gated Hugging Face models that require token + license accept before Real render.

Keep in sync with apps/studio/src/gatedModelAccess.ts.
"""

from __future__ import annotations

GATED_MODEL_IDS: frozenset[str] = frozenset(
    {
        "stable-audio-3-small-music",
        "stable-audio-3-small-sfx",
    }
)


def is_gated_model_id(model_id: str | None) -> bool:
    return bool(model_id) and model_id in GATED_MODEL_IDS


def gated_model_ids_in_workflow(workflow: object) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    nodes = getattr(workflow, "nodes", None) or []
    for node in nodes:
        widgets = getattr(node, "widgets", None) or {}
        for key in ("model", "lora"):
            value = widgets.get(key) if isinstance(widgets, dict) else None
            if isinstance(value, str) and is_gated_model_id(value) and value not in seen:
                seen.add(value)
                found.append(value)
    return found
