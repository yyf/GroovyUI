import { useCallback, useEffect, useRef, useState } from "react";
import type { SpectrogramData } from "../api";
import {
  FULL_VIEW,
  clampFreqZoom,
  formatAxisSeconds,
  globalToLocalRatio,
  localToGlobalRatio,
  timeAxisTicks,
  visibleMaxFreqHz,
  type ViewWindow,
  zoomViewWindow,
} from "../auditionView";

export type SpectrogramCell = {
  timeSec: number;
  freqHz: number;
  db: number;
  col: number;
  row: number;
  /** Pointer position within the plot [0, 1] — used to place the readout. */
  xPct: number;
  yPct: number;
};

type Props = {
  data: SpectrogramData | null;
  /** Playback position 0–1 of the *full* clip. */
  progress?: number;
  /** Click/drag seek callback with *global* ratio 0–1. */
  onSeek?: (ratio: number, phase?: "start" | "move" | "end") => void;
  /** Fired on click (after seek) with the STFT tile under the pointer. */
  onCellSelect?: (cell: SpectrogramCell) => void;
  /** Active cell readout (rendered at the selection point). */
  selectedCell?: SpectrogramCell | null;
  onCellClear?: () => void;
  fitContainer?: boolean;
  viewWindow?: ViewWindow;
  onViewWindowChange?: (window: ViewWindow) => void;
  /** Frequency-axis zoom (1 = full Nyquist, higher = low-band crop). */
  freqZoom?: number;
  onFreqZoomChange?: (zoom: number) => void;
  className?: string;
};

function ratioFromPointer(clientX: number, rect: DOMRect): number {
  return Math.min(1, Math.max(0, (clientX - rect.left) / rect.width));
}

function formatFreqLabel(hz: number): string {
  if (hz >= 10_000) return `${Math.round(hz / 1000)}kHz`;
  if (hz >= 1000) return `${(hz / 1000).toFixed(1)}kHz`;
  return `${Math.round(hz)}Hz`;
}

function FreqScale({ maxFreqHz }: { maxFreqHz: number }) {
  const mid = maxFreqHz / 2;
  return (
    <div className="spectrogram-mini__scale" aria-hidden>
      <span className="spectrogram-mini__scale-mark spectrogram-mini__scale-mark--top">
        {formatFreqLabel(maxFreqHz)}
      </span>
      <span className="spectrogram-mini__scale-mark spectrogram-mini__scale-mark--mid">
        {formatFreqLabel(mid)}
      </span>
      <span className="spectrogram-mini__scale-mark spectrogram-mini__scale-mark--bot">0Hz</span>
    </div>
  );
}

function TimeAxis({ viewWindow, durationSec }: { viewWindow: ViewWindow; durationSec: number }) {
  const ticks = timeAxisTicks(viewWindow, durationSec);
  return (
    <div className="spectrogram-mini__time-axis" aria-hidden>
      {ticks.map((tick) => (
        <span
          key={`${tick.ratio}-${tick.label}`}
          className="spectrogram-mini__time-tick"
          style={{ left: `${tick.ratio * 100}%` }}
        >
          {tick.label}
        </span>
      ))}
    </div>
  );
}

/** Scientific intensity → black / signal-red / white-hot (palette only; dB mapping unchanged). */
function dbToSignalRgb(db: number, minDb: number, maxDb: number, dim = 1): [number, number, number] {
  const span = Math.max(1e-6, maxDb - minDb);
  const t = Math.min(1, Math.max(0, (db - minDb) / span));
  let r: number;
  let g: number;
  let b: number;
  if (t < 0.55) {
    const u = t / 0.55;
    r = Math.round(12 + u * 243);
    g = Math.round(u * 18);
    b = Math.round(u * 28);
  } else {
    const u = (t - 0.55) / 0.45;
    r = 255;
    g = Math.round(18 + u * 220);
    b = Math.round(28 + u * 200);
  }
  return [Math.round(r * dim), Math.round(g * dim), Math.round(b * dim)];
}

function cellAtPointer(
  data: SpectrogramData,
  viewWindow: ViewWindow,
  freqZoom: number,
  clientX: number,
  clientY: number,
  rect: DOMRect,
): SpectrogramCell | null {
  if (rect.width <= 0 || rect.height <= 0 || data.width <= 0 || data.height <= 0) return null;
  const localX = ratioFromPointer(clientX, rect);
  const localY = Math.min(1, Math.max(0, (clientY - rect.top) / rect.height));
  const globalRatio = localToGlobalRatio(localX, viewWindow);
  const col = Math.min(data.width - 1, Math.max(0, Math.floor(globalRatio * data.width)));
  const visibleRows = Math.max(1, Math.floor(data.height / clampFreqZoom(freqZoom)));
  // STFT values: row 0 = DC. Plot bottom = 0 Hz, top = visibleMax.
  const rowFromBottom = Math.min(visibleRows - 1, Math.max(0, Math.floor((1 - localY) * visibleRows)));
  const valueIdx = rowFromBottom * data.width + col;
  const db = data.values[valueIdx] ?? data.min_db;
  const visibleMax = visibleMaxFreqHz(data.max_freq_hz, freqZoom);
  const freqHz = ((rowFromBottom + 0.5) / visibleRows) * visibleMax;
  const timeSec = ((col + 0.5) / data.width) * data.duration;
  return { timeSec, freqHz, db, col, row: rowFromBottom, xPct: localX, yPct: localY };
}

export default function SpectrogramMini({
  data,
  progress = 0,
  onSeek,
  onCellSelect,
  selectedCell = null,
  onCellClear,
  fitContainer = false,
  viewWindow = FULL_VIEW,
  onViewWindowChange,
  freqZoom = 1,
  onFreqZoomChange,
  className,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const scaleRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [, setMeasureTick] = useState(0);
  const zoom = clampFreqZoom(freqZoom);
  const dragMoved = useRef(false);

  useEffect(() => {
    if (!fitContainer) return;
    const element = containerRef.current;
    if (!element) return;
    const measure = () => setMeasureTick((tick) => tick + 1);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [fitContainer]);

  useEffect(() => {
    const plot = containerRef.current;
    if (!plot || !onViewWindowChange) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const rect = plot.getBoundingClientRect();
      if (rect.width <= 0) return;
      const pivot = ratioFromPointer(event.clientX, rect);
      const factor = event.deltaY > 0 ? 1.15 : 1 / 1.15;
      onViewWindowChange(zoomViewWindow(viewWindow, factor, pivot));
    };
    plot.addEventListener("wheel", onWheel, { passive: false });
    return () => plot.removeEventListener("wheel", onWheel);
  }, [onViewWindowChange, viewWindow]);

  useEffect(() => {
    const scale = scaleRef.current;
    if (!scale || !onFreqZoomChange) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const factor = event.deltaY > 0 ? 1 / 1.12 : 1.12;
      onFreqZoomChange(clampFreqZoom(zoom * factor));
    };
    scale.addEventListener("wheel", onWheel, { passive: false });
    return () => scale.removeEventListener("wheel", onWheel);
  }, [onFreqZoomChange, zoom]);

  const draw = useCallback(() => {
    const plot = containerRef.current;
    const canvas = canvasRef.current;
    if (!plot || !canvas || !data?.values.length || data.width <= 0 || data.height <= 0) return;

    const width = Math.max(64, plot.clientWidth);
    const height = Math.max(32, plot.clientHeight);
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.floor(width * dpr));
    canvas.height = Math.max(1, Math.floor(height * dpr));

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const col0 = Math.max(0, Math.floor(viewWindow.start * data.width));
    const col1 = Math.min(data.width, Math.ceil(viewWindow.end * data.width));
    const srcW = Math.max(1, col1 - col0);
    // values row 0 = DC (low). Zoom crops to the lowest `visibleRows` bins.
    const visibleRows = Math.max(1, Math.floor(data.height / zoom));

    const offscreen = document.createElement("canvas");
    offscreen.width = srcW;
    offscreen.height = visibleRows;
    const offCtx = offscreen.getContext("2d");
    if (!offCtx) return;

    const image = offCtx.createImageData(srcW, visibleRows);
    const pixels = image.data;
    const minDb = data.min_db;
    const maxDb = data.max_db;
    const clampedProgress = Math.min(1, Math.max(0, progress));
    const playCol = Math.floor(clampedProgress * data.width);

    for (let y = 0; y < visibleRows; y++) {
      // Display top (y=0) = highest bin in the visible low band.
      const bandSrcY = visibleRows - 1 - y;
      for (let x = 0; x < srcW; x++) {
        const srcX = col0 + x;
        const idx = bandSrcY * data.width + srcX;
        const db = data.values[idx] ?? minDb;
        const dim = srcX <= playCol || onSeek == null ? 1 : 0.42;
        const [r, g, b] = dbToSignalRgb(db, minDb, maxDb, dim);
        const pixel = (y * srcW + x) * 4;
        pixels[pixel] = r;
        pixels[pixel + 1] = g;
        pixels[pixel + 2] = b;
        pixels[pixel + 3] = 255;
      }
    }
    offCtx.putImageData(image, 0, 0);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(offscreen, 0, 0, srcW, visibleRows, 0, 0, width, height);
  }, [data, onSeek, progress, fitContainer, viewWindow, zoom]);

  useEffect(() => {
    draw();
  }, [draw, fitContainer]);

  const seekFromEvent = (clientX: number, phase: "start" | "move" | "end") => {
    if (!onSeek || !containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    if (rect.width <= 0) return;
    const local = ratioFromPointer(clientX, rect);
    onSeek(localToGlobalRatio(local, viewWindow), phase);
  };

  const visibleMax = visibleMaxFreqHz(data?.max_freq_hz ?? 24_000, zoom);
  const showTime = Boolean(data && data.duration > 0 && onViewWindowChange);

  const rootClass = [
    "spectrogram-mini",
    "spectrogram-mini--with-scale",
    showTime ? "spectrogram-mini--with-time" : "",
    onSeek ? "spectrogram-mini--seekable" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  if (!data?.values.length) {
    return (
      <div className={["spectrogram-mini", "spectrogram-mini--empty", className].filter(Boolean).join(" ")}>
        <div ref={scaleRef}>
          <FreqScale maxFreqHz={visibleMax} />
        </div>
        <div
          ref={fitContainer ? containerRef : undefined}
          className="spectrogram-mini__plot spectrogram-mini__plot--empty"
        />
      </div>
    );
  }

  const localProgress = globalToLocalRatio(progress, viewWindow);
  const playheadInView = localProgress >= 0 && localProgress <= 1;
  const playheadPct = `${Math.min(1, Math.max(0, localProgress)) * 100}%`;

  const plotProps = onSeek
    ? {
        onPointerDown: (event: React.PointerEvent<HTMLDivElement>) => {
          if (event.button !== 0) return;
          event.preventDefault();
          dragMoved.current = false;
          event.currentTarget.setPointerCapture(event.pointerId);
          seekFromEvent(event.clientX, "start");
        },
        onPointerMove: (event: React.PointerEvent<HTMLDivElement>) => {
          if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
          dragMoved.current = true;
          seekFromEvent(event.clientX, "move");
        },
        onPointerUp: (event: React.PointerEvent<HTMLDivElement>) => {
          if (event.currentTarget.hasPointerCapture(event.pointerId)) {
            event.currentTarget.releasePointerCapture(event.pointerId);
          }
          seekFromEvent(event.clientX, "end");
          if (!dragMoved.current && onCellSelect && containerRef.current && data) {
            const rect = containerRef.current.getBoundingClientRect();
            const cell = cellAtPointer(data, viewWindow, zoom, event.clientX, event.clientY, rect);
            if (cell) onCellSelect(cell);
          }
        },
        onPointerCancel: (event: React.PointerEvent<HTMLDivElement>) => {
          if (event.currentTarget.hasPointerCapture(event.pointerId)) {
            event.currentTarget.releasePointerCapture(event.pointerId);
          }
          seekFromEvent(event.clientX, "end");
        },
      }
    : {};

  return (
    <div className={rootClass}>
      <div ref={scaleRef} className="spectrogram-mini__scale-wrap" title="Scroll to zoom frequency range">
        <FreqScale maxFreqHz={visibleMax} />
      </div>
      <div
        ref={containerRef}
        className={["spectrogram-mini__plot", onSeek ? "spectrogram-mini__plot--seekable" : ""]
          .filter(Boolean)
          .join(" ")}
        title={
          onViewWindowChange
            ? "Scroll to zoom time · click for time–freq cell · drag to scrub"
            : undefined
        }
        {...plotProps}
      >
        <canvas ref={canvasRef} className="spectrogram-mini__canvas" aria-hidden />
        {onSeek && playheadInView ? (
          <div className="spectrogram-mini__playhead" style={{ left: playheadPct }} />
        ) : null}
        {selectedCell ? (
          <div
            className="spectrogram-mini__cell-mark"
            style={{ left: `${selectedCell.xPct * 100}%`, top: `${selectedCell.yPct * 100}%` }}
            role="status"
          >
            <span className="spectrogram-mini__cell-cross" aria-hidden />
            <div
              className={[
                "spectrogram-mini__cell-label",
                selectedCell.xPct > 0.62 ? "spectrogram-mini__cell-label--left" : "",
                selectedCell.yPct > 0.7 ? "spectrogram-mini__cell-label--above" : "",
              ]
                .filter(Boolean)
                .join(" ")}
            >
              t={formatAxisSeconds(selectedCell.timeSec)}s · f=
              {selectedCell.freqHz >= 1000
                ? `${(selectedCell.freqHz / 1000).toFixed(2)}kHz`
                : `${Math.round(selectedCell.freqHz)}Hz`}{" "}
              · {selectedCell.db.toFixed(1)} dBFS
              {onCellClear ? (
                <button type="button" onClick={onCellClear} title="Clear selection">
                  ×
                </button>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>
      {showTime ? <div className="spectrogram-mini__time-gutter" /> : null}
      {showTime ? (
        <div className="spectrogram-mini__time-wrap">
          <TimeAxis viewWindow={viewWindow} durationSec={data.duration} />
        </div>
      ) : null}
    </div>
  );
}

export { formatAxisSeconds };
