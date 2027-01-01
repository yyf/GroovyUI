import { describe, expect, it } from "vitest";
import { STANDARD_BUNDLED_TEMPLATE_IDS } from "./templateUi";
import {
  TEMPLATE_LICENSE_MATRIX,
  isCommerciallyCleared,
  templateLicenseSummary,
} from "./templateLicenseMatrix";

describe("templateLicenseMatrix", () => {
  it("covers only public standard bundled templates without duplicate ids", () => {
    const ids = TEMPLATE_LICENSE_MATRIX.map((row) => row.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(ids.sort()).toEqual([...STANDARD_BUNDLED_TEMPLATE_IDS].sort());
  });

  it("marks public MIT/Apache heroes as commercially cleared", () => {
    expect(isCommerciallyCleared("empty-canvas")).toBe(true);
    expect(isCommerciallyCleared("hello-groovy")).toBe(true);
    expect(isCommerciallyCleared("podcast-denoise")).toBe(true);
    expect(isCommerciallyCleared("isolate-vocals-to-transcribe")).toBe(false);
    expect(isCommerciallyCleared("isolate-vocals-to-transcribe-translate")).toBe(false);
    expect(isCommerciallyCleared("prompt-modular-synth")).toBe(true);
    expect(isCommerciallyCleared("moving-clouds")).toBe(true);
    expect(isCommerciallyCleared("shepard-tone")).toBe(true);
    expect(isCommerciallyCleared("shepard-av-illusion")).toBe(true);
    expect(isCommerciallyCleared("rutt-etra-scan")).toBe(true);
    expect(isCommerciallyCleared("tts-emotion-edit")).toBe(true);
    expect(isCommerciallyCleared("text-to-midi")).toBe(true);
    expect(isCommerciallyCleared("ace-step-1.5-sft")).toBe(true);
    expect(isCommerciallyCleared("asr-benchmark-wer-cer")).toBe(true);
    expect(isCommerciallyCleared("demucs-vs-openunmix")).toBe(false);
    expect(isCommerciallyCleared("watermark-embed-detect")).toBe(true);
    expect(isCommerciallyCleared("ace-step-dual-lora-ab")).toBe(false);
    expect(isCommerciallyCleared("text-to-video")).toBe(false);
    expect(isCommerciallyCleared("layered-music-sfx")).toBe(false);
    expect(isCommerciallyCleared("stable-audio")).toBe(false);
  });

  it("does not claim clearance for non-public / internal-only templates", () => {
    expect(isCommerciallyCleared("text-to-music")).toBe(false);
    expect(isCommerciallyCleared("stem-separation")).toBe(false);
    expect(isCommerciallyCleared("ace-step-1.5")).toBe(false);
    expect(isCommerciallyCleared("video-to-audio")).toBe(false);
    expect(isCommerciallyCleared("layered-music-sfx")).toBe(false);
  });

  it("summarizes clearance counts for the public set", () => {
    const summary = templateLicenseSummary();
    expect(summary.total).toBe(STANDARD_BUNDLED_TEMPLATE_IDS.length);
    expect(summary.commercialSafe + summary.conferenceOnly + summary.caution).toBe(
      summary.total,
    );
    // ace-step-dual-lora-ab + text-to-video (LTX Community) are conference-only.
    // Three Demucs templates are caution until weight license is confirmed.
    expect(summary.commercialSafe).toBe(STANDARD_BUNDLED_TEMPLATE_IDS.length - 5);
    expect(summary.conferenceOnly).toBe(2);
    expect(summary.caution).toBe(3);
  });
});
