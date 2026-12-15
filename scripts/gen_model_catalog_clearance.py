#!/usr/bin/env python3
"""Regenerate docs/internal/MODEL_CATALOG_CLEARANCE_CHECKLIST.md + studio template map.

Run from repo root: ``uv run python scripts/gen_model_catalog_clearance.py``
"""

from __future__ import annotations

import json
import textwrap
from collections import defaultdict
from pathlib import Path

from groovy.registry.clearance import clearance_checklist
from groovy.registry.models import ModelManifest

ROOT = Path(__file__).resolve().parents[1]


def _template_usage(model_ids: set[str]) -> dict[str, set[str]]:
    model_to_tpl: dict[str, set[str]] = defaultdict(set)
    for path in sorted((ROOT / "templates").rglob("*.groovy.json")):
        data = json.loads(path.read_text())
        name = path.name.replace(".groovy.json", "")
        for node in data.get("nodes", []):
            for value in (node.get("widgets") or {}).values():
                if isinstance(value, str) and value in model_ids:
                    model_to_tpl[value].add(name)
                elif isinstance(value, dict):
                    mid = value.get("model_id") or value.get("id")
                    if isinstance(mid, str) and mid in model_ids:
                        model_to_tpl[mid].add(name)
    return model_to_tpl


def _pad(s: str, width: int) -> str:
    return s[:width] + " " * (width - len(s[:width]))


def _wrap(s: str, width: int) -> list[str]:
    s = " ".join(s.split())
    return textwrap.wrap(s, width=width) or [""]


def main() -> None:
    seed = json.loads(
        (ROOT / "packages/model-registry/src/groovy/registry/seed.json").read_text()
    )
    models = [ModelManifest.model_validate(m) for m in seed["models"]]
    ids = {m.id for m in models}
    model_to_tpl = _template_usage(ids)

    # Hygiene extras that are not filename-only.
    model_to_tpl["mrt2_small"].update(
        {
            "ace-step-1.5-sft (documented Mac swap)",
            "text-to-midi (MIDI conditioning)",
        }
    )
    model_to_tpl["midi-gen"].update({"text-to-midi (path demo)"})

    w_model, w_tpl, w_oss, w_com, w_why = 24, 36, 9, 11, 40
    sep = f"+-{'-' * w_model}-+-{'-' * w_tpl}-+-{'-' * w_oss}-+-{'-' * w_com}-+-{'-' * w_why}-+"
    header = (
        f"| {_pad('Model', w_model)} | {_pad('Templates', w_tpl)} | "
        f"{_pad('OSS', w_oss)} | {_pad('Commercial', w_com)} | {_pad('Why / what to do', w_why)} |"
    )

    body: list[tuple[str, str, str, str, str]] = []
    oss_ok_n = com_ok_n = 0
    for manifest in sorted(models, key=lambda m: m.id):
        tpls = sorted(model_to_tpl.get(manifest.id, set()))
        if tpls:
            templates = "; ".join(tpls)
        elif manifest.compatible_nodes:
            templates = "catalog · nodes: " + ", ".join(manifest.compatible_nodes)
        else:
            templates = "—"
        check = clearance_checklist(
            model_id=manifest.id, license=manifest.license, templates=templates
        )
        oss_ok_n += int(check["oss_ok"])
        com_ok_n += int(check["commercial_ok"])
        body.append(
            (
                check["model"],
                check["templates"],
                check["oss"],
                check["commercial"],
                check["why"],
            )
        )

    lines: list[str] = [
        "# Model catalog clearance checklist",
        "",
        "Local-only summary of **every** seed catalog model against the five-item",
        "clearance checklist used by Compliance License and Model Browser.",
        "",
        "You're still building GroovyUI for transparent license, provenance, and attribution.",
        "",
        "Tables use fixed-width monospace cells.",
        "",
        "**OSS okay** = may ship in the public catalog/templates with honest SPDX, flags,",
        "and disclosure; weights stay install-time. **OSS not okay** = placeholder / missing",
        "license or uncleared redistribution on the OSS tree.",
        "",
        "**Commercial okay** = recorded license allows commercial use (including disclosed",
        "attribution). **Commercial not okay** = NC, unverified community terms, uncleared",
        "weights, or catalog `commercial_ok` false. **Why / what to do** is the remediation.",
        "",
        (
            f"{len(models)} models: OSS okay {oss_ok_n}, OSS not okay {len(models) - oss_ok_n}; "
            f"commercial okay {com_ok_n}, commercial not okay {len(models) - com_ok_n}."
        ),
        "",
        "Source: `packages/model-registry/src/groovy/registry/seed.json` + `templates/*.groovy.json`.",
        "Regen: `uv run python scripts/gen_model_catalog_clearance.py`.",
        "",
        "```text",
        sep,
        header,
        sep,
    ]

    for model, templates, oss, commercial, why in body:
        m_lines = _wrap(model, w_model)
        t_lines = _wrap(templates, w_tpl)
        o_lines = _wrap(oss, w_oss)
        c_lines = _wrap(commercial, w_com)
        y_lines = _wrap(why, w_why)
        n = max(len(m_lines), len(t_lines), len(o_lines), len(c_lines), len(y_lines))
        for i in range(n):
            lines.append(
                f"| {_pad(m_lines[i] if i < len(m_lines) else '', w_model)} | "
                f"{_pad(t_lines[i] if i < len(t_lines) else '', w_tpl)} | "
                f"{_pad(o_lines[i] if i < len(o_lines) else '', w_oss)} | "
                f"{_pad(c_lines[i] if i < len(c_lines) else '', w_com)} | "
                f"{_pad(y_lines[i] if i < len(y_lines) else '', w_why)} |"
            )
        lines.append(sep)

    lines.extend(
        [
            "```",
            "",
            "## Checklist field definitions",
            "",
            "```text",
            "+--------------------+--------------------------------------------------------+",
            "| Field              | Meaning                                                |",
            "+--------------------+--------------------------------------------------------+",
            "| Model              | Catalog model id                                       |",
            "| Templates          | Bundled template filenames that wire the model, or     |",
            "|                    | catalog · nodes: … when not used by a template         |",
            "| OSS                | okay / not okay for honest public catalog presence     |",
            "| Commercial         | okay / not okay for commercial use under recorded terms|",
            "| Why / what to do   | Notes + remediation (from seed license.notes when set) |",
            "+--------------------+--------------------------------------------------------+",
            "```",
            "",
        ]
    )

    out = ROOT / "docs/internal/MODEL_CATALOG_CLEARANCE_CHECKLIST.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")

    ts_entries: list[str] = []
    for mid in sorted(model_to_tpl):
        real = sorted(t for t in model_to_tpl[mid] if " " not in t and "(" not in t)
        if not real:
            continue
        arr = ", ".join(json.dumps(t) for t in real)
        ts_entries.append(f"  {json.dumps(mid)}: [{arr}],")
    ts_path = ROOT / "apps/studio/src/modelTemplateUsage.ts"
    ts_path.write_text(
        "/** Bundled template filenames that reference each catalog model id.\n"
        " * Generated by scripts/gen_model_catalog_clearance.py — do not hand-edit.\n"
        " */\n"
        "export const MODEL_TEMPLATE_USAGE: Record<string, string[]> = {\n"
        + "\n".join(ts_entries)
        + "\n};\n\n"
        "export function templatesForModel(modelId: string): string[] {\n"
        "  return MODEL_TEMPLATE_USAGE[modelId] ?? [];\n"
        "}\n"
    )
    print(f"wrote {out.relative_to(ROOT)}")
    print(f"wrote {ts_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
