import { describe, expect, it } from "vitest";
import {
  clearanceChecklistForModel,
  clearanceChecklistRows,
  templatesLabelForModel,
} from "./clearanceChecklist";
import type { ModelCard } from "./types";

function card(partial: Partial<ModelCard> & Pick<ModelCard, "id" | "license">): ModelCard {
  return {
    name: partial.id,
    description: "",
    task_types: [],
    tags: [],
    vram_gb_estimate: 1,
    compatible_nodes: [],
    install_status: "not_installed",
    ...partial,
  };
}

describe("clearanceChecklist", () => {
  it("exposes the five checklist fields", () => {
    const check = clearanceChecklistForModel(
      card({
        id: "deepfilternet-v3",
        license: {
          spdx: "MIT",
          commercial_ok: true,
          attribution_required: false,
          notes: "MIT weights for install-time download.",
        },
        compatible_nodes: ["Denoise"],
      }),
    );
    expect(clearanceChecklistRows(check).map((r) => r.label)).toEqual([
      "Model",
      "OSS",
      "Commercial",
      "Why / what to do",
    ]);
    expect(check.oss).toBe("okay");
    expect(check.commercial).toBe("okay");
    expect(check.templates).toContain("podcast-denoise");
  });

  it("marks placeholder SPDX as OSS not okay", () => {
    const check = clearanceChecklistForModel(
      card({
        id: "draft-model",
        license: {
          spdx: "LicenseRef-Placeholder",
          commercial_ok: false,
          attribution_required: true,
        },
      }),
    );
    expect(check.oss).toBe("not okay");
    expect(check.commercial).toBe("not okay");
  });

  it("falls back to compatible nodes when no template wiring", () => {
    expect(
      templatesLabelForModel({
        id: "never-wired-xyz",
        compatible_nodes: ["GenerateAudio"],
      }),
    ).toBe("catalog · nodes: GenerateAudio");
  });
});
