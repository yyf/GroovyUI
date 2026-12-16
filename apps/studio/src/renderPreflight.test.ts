import { describe, expect, it } from "vitest";
import { decideRenderPreflight } from "./renderPreflight";
import type { WorkflowPreflight } from "./types";

function basePreflight(overrides: Partial<WorkflowPreflight> = {}): WorkflowPreflight {
  return {
    download: { known_mb: 10, unknown_models: [], already_installed: [] },
    peak_vram_gb: 1,
    render_time: {
      basis_audio_seconds: 60,
      low_seconds: 5,
      high_seconds: 30,
      confidence: "rough",
      note: "test",
    },
    models: [],
    nodes: [],
    checks: [],
    ...overrides,
  };
}

describe("decideRenderPreflight", () => {
  it("blocks on error checks", () => {
    const decision = decideRenderPreflight(
      basePreflight({
        checks: [{ code: "HF_TOKEN_MISSING", severity: "error", message: "need token" }],
      }),
    );
    expect(decision.action).toBe("block");
  });

  it("proceeds for light all-ok chains", () => {
    const decision = decideRenderPreflight(
      basePreflight({
        checks: [{ code: "DISK_OK", severity: "ok", message: "ok" }],
      }),
    );
    expect(decision.action).toBe("proceed");
  });

  it("warns on heavy VRAM tight and respects continue fingerprint", () => {
    const preflight = basePreflight({
      peak_vram_gb: 8,
      checks: [{ code: "VRAM_TIGHT", severity: "warning", message: "tight" }],
    });
    expect(decideRenderPreflight(preflight).action).toBe("warn");
    expect(
      decideRenderPreflight(preflight, {
        fingerprint: "fp1",
        warnedFingerprint: "fp1",
      }).action,
    ).toBe("proceed");
  });
});
