/** Shared transport audition view window (zoom / pan) — ratios of full clip [0, 1]. */

export type ViewWindow = {
  start: number;
  end: number;
};

export const FULL_VIEW: ViewWindow = { start: 0, end: 1 };

/** Minimum visible span as a fraction of clip (≈1 ms at 1 s; still usable when zooming samples). */
export const MIN_VIEW_SPAN = 1 / 50_000;

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

export function viewSpan(window: ViewWindow): number {
  return Math.max(MIN_VIEW_SPAN, window.end - window.start);
}

/** Zoom time window around a pivot in *view-local* ratio [0, 1]. factor < 1 zooms in. */
export function zoomViewWindow(
  window: ViewWindow,
  factor: number,
  pivotInView = 0.5,
  minSpan = MIN_VIEW_SPAN,
): ViewWindow {
  const span = viewSpan(window);
  const newSpan = clamp(span * factor, minSpan, 1);
  const pivot = window.start + clamp(pivotInView, 0, 1) * span;
  let start = pivot - clamp(pivotInView, 0, 1) * newSpan;
  let end = start + newSpan;
  if (start < 0) {
    start = 0;
    end = newSpan;
  }
  if (end > 1) {
    end = 1;
    start = 1 - newSpan;
  }
  return { start, end };
}

/** Map pointer ratio inside the visible plot → global clip ratio. */
export function localToGlobalRatio(local: number, window: ViewWindow): number {
  return window.start + clamp(local, 0, 1) * viewSpan(window);
}

/** Map global playhead → position inside the visible plot (may be outside 0–1). */
export function globalToLocalRatio(global: number, window: ViewWindow): number {
  const span = viewSpan(window);
  if (span <= 0) return 0;
  return (global - window.start) / span;
}

/** Slice peak envelope to the visible window (inclusive end index). */
export function slicePeaksForView(peaks: number[], window: ViewWindow): number[] {
  if (peaks.length === 0) return [];
  if (window.start <= 0 && window.end >= 1) return peaks;
  const last = peaks.length - 1;
  const i0 = clamp(Math.floor(window.start * last), 0, last);
  const i1 = clamp(Math.ceil(window.end * last), i0, last);
  return peaks.slice(i0, i1 + 1);
}

export function formatAxisSeconds(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return "0.00";
  if (sec < 60) return sec.toFixed(sec < 10 ? 2 : 1);
  const m = Math.floor(sec / 60);
  const s = sec - m * 60;
  return `${m}:${s.toFixed(s < 10 ? 2 : 1).padStart(4, "0")}`;
}

export function timeAxisTicks(
  window: ViewWindow,
  durationSec: number,
  maxTicks = 6,
): Array<{ ratio: number; label: string }> {
  if (!(durationSec > 0) || maxTicks < 2) return [];
  const startSec = window.start * durationSec;
  const endSec = window.end * durationSec;
  const spanSec = Math.max(1e-9, endSec - startSec);
  const rough = spanSec / (maxTicks - 1);
  const nice = niceTimeStep(rough);
  const first = Math.ceil(startSec / nice) * nice;
  const ticks: Array<{ ratio: number; label: string }> = [];
  for (let t = first; t <= endSec + nice * 1e-6; t += nice) {
    if (t < startSec - nice * 1e-6) continue;
    const ratio = (t - startSec) / spanSec;
    if (ratio < -0.01 || ratio > 1.01) continue;
    ticks.push({ ratio: clamp(ratio, 0, 1), label: formatAxisSeconds(t) });
  }
  if (ticks.length === 0) {
    ticks.push(
      { ratio: 0, label: formatAxisSeconds(startSec) },
      { ratio: 1, label: formatAxisSeconds(endSec) },
    );
  }
  return ticks;
}

function niceTimeStep(rough: number): number {
  if (!(rough > 0)) return 0.01;
  const exp = Math.floor(Math.log10(rough));
  const base = Math.pow(10, exp);
  const err = rough / base;
  let mult = 1;
  if (err > 5) mult = 10;
  else if (err > 2) mult = 5;
  else if (err > 1) mult = 2;
  return mult * base;
}

export function clampAmpZoom(z: number): number {
  return clamp(z, 1, 32);
}

export function clampFreqZoom(z: number): number {
  return clamp(z, 1, 32);
}

/** Visible Nyquist fraction: 1 = full band, 2 = bottom half of spectrum, etc. */
export function visibleMaxFreqHz(maxFreqHz: number, freqZoom: number): number {
  return maxFreqHz / clampFreqZoom(freqZoom);
}
