import { useEffect, useRef, useState } from "react";
import {
  FULL_VIEW,
  clampAmpZoom,
  globalToLocalRatio,
  localToGlobalRatio,
  slicePeaksForView,
  timeAxisTicks,
  type ViewWindow,
  zoomViewWindow,
} from "../auditionView";

type Props = {
  peaks: number[];
  /** Target bar count when resampling (overridden when fitContainer is true). */
  displayWidth?: number;
  /** Playback position 0–1 of the *full* clip; draws playhead when inside the view. */
  progress?: number;
  /** Click/drag seek callback with *global* ratio 0–1. */
  onSeek?: (ratio: number, phase?: "start" | "move" | "end") => void;
  fitContainer?: boolean;
  /** Show linear peak-relative amplitude scale (1 … 0). */
  showScale?: boolean;
  /** Visible time window as ratios of the full clip. */
  viewWindow?: ViewWindow;
  onViewWindowChange?: (window: ViewWindow) => void;
  /** Vertical amplitude magnification (1 = fit peaks to ±1). */
  ampZoom?: number;
  onAmpZoomChange?: (zoom: number) => void;
  /** Full clip duration in seconds — enables time axis. */
  durationSec?: number;
  className?: string;
};

function resamplePeaks(peaks: number[], width: number): number[] {
  if (peaks.length === 0) return [];
  if (peaks.length === width) return peaks;
  const out: number[] = [];
  for (let i = 0; i < width; i++) {
    const pos = (i / Math.max(width - 1, 1)) * (peaks.length - 1);
    const left = Math.floor(pos);
    const right = Math.min(peaks.length - 1, left + 1);
    const t = pos - left;
    out.push((peaks[left] ?? 0) * (1 - t) + (peaks[right] ?? 0) * t);
  }
  return out;
}

function ratioFromPointer(clientX: number, rect: DOMRect): number {
  return Math.min(1, Math.max(0, (clientX - rect.left) / rect.width));
}

function WaveformBars({
  samples,
  max,
  height,
  barClass,
}: {
  samples: number[];
  max: number;
  height: number;
  barClass: string;
}) {
  const mid = height / 2;
  // Pure digital silence → one thin center hairline (DAW-style), not fat vertical stubs.
  if (samples.length > 0 && samples.every((peak) => peak <= 0)) {
    return (
      <line
        x1={0}
        x2={samples.length}
        y1={mid}
        y2={mid}
        className={`${barClass} waveform-mini__bar--silence`}
        vectorEffect="non-scaling-stroke"
      />
    );
  }
  return (
    <>
      {samples.map((peak, index) => {
        const amp = Math.min(mid - 2, (peak / max) * (mid - 2));
        const x = index + 0.5;
        return (
          <line
            key={index}
            x1={x}
            x2={x}
            y1={mid - amp}
            y2={mid + amp}
            className={barClass}
            vectorEffect="non-scaling-stroke"
          />
        );
      })}
    </>
  );
}

function VolumeScale({ ampZoom }: { ampZoom: number }) {
  const top = ampZoom > 1.01 ? (1 / ampZoom).toFixed(2) : "1";
  return (
    <div className="waveform-mini__scale" aria-label="Normalized amplitude">
      <span className="waveform-mini__scale-mark waveform-mini__scale-mark--top">+{top}</span>
      <span className="waveform-mini__scale-mark waveform-mini__scale-mark--mid">0</span>
      <span className="waveform-mini__scale-mark waveform-mini__scale-mark--bot">−{top}</span>
    </div>
  );
}

function TimeAxis({
  viewWindow,
  durationSec,
}: {
  viewWindow: ViewWindow;
  durationSec: number;
}) {
  const ticks = timeAxisTicks(viewWindow, durationSec);
  return (
    <div className="waveform-mini__time-axis" aria-hidden>
      {ticks.map((tick) => (
        <span
          key={`${tick.ratio}-${tick.label}`}
          className="waveform-mini__time-tick"
          style={{ left: `${tick.ratio * 100}%` }}
        >
          {tick.label}
        </span>
      ))}
    </div>
  );
}

export default function WaveformMini({
  peaks,
  displayWidth = 512,
  progress = 0,
  onSeek,
  fitContainer = false,
  showScale = false,
  viewWindow = FULL_VIEW,
  onViewWindowChange,
  ampZoom = 1,
  onAmpZoomChange,
  durationSec = 0,
  className,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const scaleRef = useRef<HTMLDivElement>(null);
  const clipId = useRef(`waveform-clip-${Math.random().toString(36).slice(2, 9)}`);
  const [containerWidth, setContainerWidth] = useState(displayWidth);
  const zoom = clampAmpZoom(ampZoom);

  useEffect(() => {
    if (!fitContainer) {
      setContainerWidth(displayWidth);
      return;
    }
    const element = containerRef.current;
    if (!element) return;
    const measure = () => setContainerWidth(Math.max(64, Math.floor(element.clientWidth)));
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [displayWidth, fitContainer]);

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
    if (!scale || !onAmpZoomChange) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const factor = event.deltaY > 0 ? 1 / 1.12 : 1.12;
      onAmpZoomChange(clampAmpZoom(zoom * factor));
    };
    scale.addEventListener("wheel", onWheel, { passive: false });
    return () => scale.removeEventListener("wheel", onWheel);
  }, [onAmpZoomChange, zoom]);

  const seekFromEvent = (clientX: number, phase: "start" | "move" | "end") => {
    if (!onSeek || !containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    if (rect.width <= 0) return;
    const local = ratioFromPointer(clientX, rect);
    onSeek(localToGlobalRatio(local, viewWindow), phase);
  };

  const plotProps = onSeek
    ? {
        onPointerDown: (event: React.PointerEvent<HTMLDivElement>) => {
          if (event.button !== 0) return;
          event.preventDefault();
          event.currentTarget.setPointerCapture(event.pointerId);
          seekFromEvent(event.clientX, "start");
        },
        onPointerMove: (event: React.PointerEvent<HTMLDivElement>) => {
          if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
          seekFromEvent(event.clientX, "move");
        },
        onPointerUp: (event: React.PointerEvent<HTMLDivElement>) => {
          if (event.currentTarget.hasPointerCapture(event.pointerId)) {
            event.currentTarget.releasePointerCapture(event.pointerId);
          }
          seekFromEvent(event.clientX, "end");
        },
        onPointerCancel: (event: React.PointerEvent<HTMLDivElement>) => {
          if (event.currentTarget.hasPointerCapture(event.pointerId)) {
            event.currentTarget.releasePointerCapture(event.pointerId);
          }
          seekFromEvent(event.clientX, "end");
        },
      }
    : {};

  const showTime = durationSec > 0 && Boolean(onViewWindowChange || showScale);
  const windowed = slicePeaksForView(peaks, viewWindow);

  if (!peaks.length) {
    return (
      <div
        className={[
          "waveform-mini",
          "waveform-mini--empty",
          showScale ? "waveform-mini--with-scale" : "",
          showTime ? "waveform-mini--with-time" : "",
          className,
        ]
          .filter(Boolean)
          .join(" ")}
      >
        {showScale ? (
          <div ref={scaleRef} className="waveform-mini__scale-wrap">
            <VolumeScale ampZoom={zoom} />
          </div>
        ) : null}
        <div ref={fitContainer ? containerRef : undefined} className="waveform-mini__plot waveform-mini__plot--empty" />
        {showTime ? <div className="waveform-mini__time-gutter" /> : null}
        {showTime ? (
          <div className="waveform-mini__time-wrap">
            <TimeAxis viewWindow={viewWindow} durationSec={durationSec} />
          </div>
        ) : null}
      </div>
    );
  }

  const samples = resamplePeaks(windowed, containerWidth);
  const peakMax = Math.max(...samples, 0.001);
  const max = peakMax / zoom;
  const width = samples.length;
  const height = 40;
  const playbackMode = onSeek != null;
  const localProgress = globalToLocalRatio(progress, viewWindow);
  const clampedProgress = Math.min(1, Math.max(0, localProgress));
  const playheadInView = localProgress >= 0 && localProgress <= 1;
  const playheadPct = `${clampedProgress * 100}%`;
  const clipWidth = clampedProgress * width;

  const rootClass = [
    "waveform-mini",
    onSeek ? "waveform-mini--seekable" : "",
    showScale ? "waveform-mini--with-scale" : "",
    showTime ? "waveform-mini--with-time" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  const plot = playbackMode ? (
    <>
      <svg className="waveform-mini__svg" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-hidden>
        <defs>
          <clipPath id={clipId.current}>
            <rect x={0} y={0} width={clipWidth} height={height} />
          </clipPath>
        </defs>
        <WaveformBars samples={samples} max={max} height={height} barClass="waveform-mini__bar waveform-mini__bar--unplayed" />
        <g clipPath={`url(#${clipId.current})`}>
          <WaveformBars samples={samples} max={max} height={height} barClass="waveform-mini__bar waveform-mini__bar--played" />
        </g>
      </svg>
      {playheadInView ? <div className="waveform-mini__playhead" style={{ left: playheadPct }} /> : null}
    </>
  ) : (
    <svg className="waveform-mini__svg" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-hidden>
      <WaveformBars samples={samples} max={max} height={height} barClass="waveform-mini__bar" />
    </svg>
  );

  return (
    <div className={rootClass}>
      {showScale ? (
        <div ref={scaleRef} className="waveform-mini__scale-wrap" title="Scroll to zoom amplitude">
          <VolumeScale ampZoom={zoom} />
        </div>
      ) : null}
      <div
        ref={containerRef}
        className={["waveform-mini__plot", onSeek ? "waveform-mini__plot--seekable" : ""].filter(Boolean).join(" ")}
        title={onViewWindowChange ? "Scroll to zoom time · drag to scrub" : undefined}
        {...plotProps}
      >
        {plot}
      </div>
      {showTime ? <div className="waveform-mini__time-gutter" /> : null}
      {showTime ? (
        <div className="waveform-mini__time-wrap" title="Scroll plot to zoom time">
          <TimeAxis viewWindow={viewWindow} durationSec={durationSec} />
        </div>
      ) : null}
    </div>
  );
}
