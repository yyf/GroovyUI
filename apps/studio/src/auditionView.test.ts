import { describe, expect, it } from "vitest";
import {
  FULL_VIEW,
  globalToLocalRatio,
  localToGlobalRatio,
  slicePeaksForView,
  timeAxisTicks,
  zoomViewWindow,
} from "./auditionView";

describe("auditionView", () => {
  it("zooms toward a pivot and stays in [0, 1]", () => {
    const zoomed = zoomViewWindow(FULL_VIEW, 0.5, 0.25);
    expect(zoomed.end - zoomed.start).toBeCloseTo(0.5, 5);
    expect(zoomed.start).toBeGreaterThanOrEqual(0);
    expect(zoomed.end).toBeLessThanOrEqual(1);
    // Pivot at 0.25 of full view stays near 0.25 of new window.
    const pivotGlobal = 0.25;
    const local = globalToLocalRatio(pivotGlobal, zoomed);
    expect(local).toBeCloseTo(0.25, 5);
  });

  it("maps local ↔ global ratios", () => {
    const window = { start: 0.2, end: 0.6 };
    expect(localToGlobalRatio(0, window)).toBeCloseTo(0.2);
    expect(localToGlobalRatio(1, window)).toBeCloseTo(0.6);
    expect(localToGlobalRatio(0.5, window)).toBeCloseTo(0.4);
    expect(globalToLocalRatio(0.4, window)).toBeCloseTo(0.5);
  });

  it("slices peaks for the visible window", () => {
    const peaks = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9];
    expect(slicePeaksForView(peaks, FULL_VIEW)).toEqual(peaks);
    const mid = slicePeaksForView(peaks, { start: 0.4, end: 0.7 });
    // last=9 → floor(0.4*9)=3, ceil(0.7*9)=7
    expect(mid[0]).toBe(3);
    expect(mid[mid.length - 1]).toBe(7);
  });

  it("builds time-axis ticks for a window", () => {
    const ticks = timeAxisTicks({ start: 0, end: 1 }, 2, 5);
    expect(ticks.length).toBeGreaterThanOrEqual(2);
    expect(ticks[0]?.label).toBeTruthy();
  });
});
