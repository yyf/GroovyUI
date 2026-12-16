import { describe, expect, it } from "vitest";
import { isAuditionableCoachNode } from "./HeroLoopCoach";

describe("isAuditionableCoachNode", () => {
  it("includes preview and AI nodes", () => {
    expect(isAuditionableCoachNode("PreviewAudio")).toBe(true);
    expect(isAuditionableCoachNode("Denoise")).toBe(true);
    expect(isAuditionableCoachNode("GenerateAudio")).toBe(true);
  });

  it("excludes load/save and blank", () => {
    expect(isAuditionableCoachNode("LoadAudio")).toBe(false);
    expect(isAuditionableCoachNode("SaveAudio")).toBe(false);
    expect(isAuditionableCoachNode(null)).toBe(false);
  });
});
