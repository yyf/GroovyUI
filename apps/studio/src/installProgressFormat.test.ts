import { describe, expect, it } from "vitest";
import {
  formatBytesShort,
  formatEtaShort,
  installPhaseLabel,
  installStatusDetail,
} from "./installProgressFormat";

describe("installProgressFormat", () => {
  it("formats bytes and ETA", () => {
    expect(formatBytesShort(512)).toBe("512 B");
    expect(formatBytesShort(5 * 1024 * 1024)).toBe("5.0 MB");
    expect(formatEtaShort(0.4)).toBe("<1s");
    expect(formatEtaShort(90)).toBe("~1m 30s");
  });

  it("builds status detail from message, bytes, and ETA", () => {
    expect(
      installStatusDetail({
        model_id: "m1",
        status: "downloading",
        phase: "downloading",
        progress: 0.5,
        bytes_done: 50 * 1024 * 1024,
        bytes_total: 100 * 1024 * 1024,
        eta_seconds: 40,
        message: "Downloading weights 1/1",
      }),
    ).toBe("Downloading weights 1/1 · 50 MB / 100 MB · ETA ~40s");
  });

  it("shows still-working heartbeat when no ETA", () => {
    expect(
      installStatusDetail(
        { model_id: "m1", status: "downloading", phase: "deps", progress: 0.2 },
        { stillWorking: true },
      ),
    ).toContain("still working");
    expect(installPhaseLabel({ status: "downloading", phase: "deps" })).toBe("Installing deps");
  });
});
