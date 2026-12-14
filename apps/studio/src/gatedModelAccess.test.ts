import { describe, expect, it } from "vitest";
import {
  firstGatedModelId,
  gatedAccessFor,
  gatedModelPageUrl,
  looksLikeGatedAccessError,
  nodeIdForGatedModel,
} from "./gatedModelAccess";

describe("gatedModelAccess", () => {
  it("maps Stable Audio 3 Small Music to its Hugging Face agreement page", () => {
    const access = gatedAccessFor("stable-audio-3-small-music");
    expect(access?.name).toBe("Stable Audio 3 Small Music");
    expect(gatedModelPageUrl(access!)).toBe(
      "https://huggingface.co/stabilityai/stable-audio-3-small-music",
    );
  });

  it("maps Stable Audio 3 Small SFX to its Hugging Face agreement page", () => {
    const access = gatedAccessFor("stable-audio-3-small-sfx");
    expect(access?.name).toBe("Stable Audio 3 Small SFX");
    expect(gatedModelPageUrl(access!)).toBe(
      "https://huggingface.co/stabilityai/stable-audio-3-small-sfx",
    );
  });

  it("finds the gated model used by a workflow", () => {
    expect(
      firstGatedModelId({
        nodes: [
          { widgets: { text: "pad" } },
          { widgets: { model: "stable-audio-3-small-music" } },
        ],
      }),
    ).toBe("stable-audio-3-small-music");
    expect(
      firstGatedModelId({
        nodes: [
          { widgets: { text: "door slam" } },
          { widgets: { model: "stable-audio-3-small-sfx" } },
        ],
      }),
    ).toBe("stable-audio-3-small-sfx");
    expect(firstGatedModelId({ nodes: [{ widgets: { model: "kokoro-82m" } }] })).toBeNull();
    expect(
      nodeIdForGatedModel(
        {
          nodes: [
            { id: "n1", widgets: { model: "ace-step-1.5-sft" } },
            { id: "n2", widgets: { model: "stable-audio-3-small-music" } },
          ],
        },
        "stable-audio-3-small-music",
      ),
    ).toBe("n2");
    expect(
      nodeIdForGatedModel(
        {
          nodes: [
            { id: "n1", widgets: { model: "ace-step-1.5-sft" } },
            { id: "n2", widgets: { model: "stable-audio-3-small-sfx" } },
          ],
        },
        "stable-audio-3-small-sfx",
      ),
    ).toBe("n2");
  });

  it("recognizes gated access failures", () => {
    expect(looksLikeGatedAccessError("Hugging Face denied access to Stable Audio 3")).toBe(true);
    expect(looksLikeGatedAccessError("Cannot access gated repo")).toBe(true);
    expect(looksLikeGatedAccessError("Save an HF token in Settings")).toBe(true);
    expect(looksLikeGatedAccessError("disk full")).toBe(false);
  });
});
