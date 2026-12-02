import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type PointerEvent as ReactPointerEvent,
  type WheelEvent as ReactWheelEvent,
} from "react";
import { projectMediaUrl } from "../api";
import type { PreviewVideoClip } from "../workflow";
import { clampPreviewClipIndex, cyclePreviewClipIndex } from "../workflow";

type Props = {
  /** Playlist — one entry for a normal preview, many for batch/review. */
  clips: PreviewVideoClip[];
  clipIndex?: number;
  onClipIndexChange?: (index: number) => void;
  width: number;
  height: number;
  selected?: boolean;
  onResizePointerDown: (event: ReactPointerEvent<HTMLSpanElement>) => void;
};

function formatClock(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return "0:00";
  const s = Math.floor(sec);
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${m}:${r.toString().padStart(2, "0")}`;
}

/**
 * On-canvas PreviewVideo picture + mini transport (play / scrub).
 * When ``clips.length > 1``, a compact cycle strip + wheel gesture steps takes
 * without leaving the node (batch export review, A/B folders, etc.).
 * Global transport remains master when it is playing (muted sync via transportVideoSync);
 * local controls drive the clip when Space has nothing to audition (e.g. pure T2V).
 */
export function PreviewVideoTransport({
  clips,
  clipIndex = 0,
  onClipIndexChange,
  width,
  height,
  selected,
  onResizePointerDown,
}: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const wheelLockUntil = useRef(0);
  const [playing, setPlaying] = useState(false);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const scrubbing = useRef(false);

  const multi = clips.length > 1;
  const index = clampPreviewClipIndex(clipIndex, clips.length);
  const active = clips[index] ?? clips[0];
  const path = active?.path ?? "";

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    const onMeta = () => setDuration(Number.isFinite(video.duration) ? video.duration : 0);
    const onTime = () => {
      if (!scrubbing.current) setCurrent(video.currentTime);
    };
    const onPlay = () => setPlaying(true);
    const onPause = () => setPlaying(false);
    const onEnded = () => {
      setPlaying(false);
      setCurrent(video.duration || 0);
      // Remute after local play so the next transport A/B pass does not leave
      // an unmuted native track that can click at EOF.
      video.muted = true;
    };

    video.addEventListener("loadedmetadata", onMeta);
    video.addEventListener("durationchange", onMeta);
    video.addEventListener("timeupdate", onTime);
    video.addEventListener("play", onPlay);
    video.addEventListener("pause", onPause);
    video.addEventListener("ended", onEnded);
    onMeta();
    setPlaying(!video.paused && !video.ended);

    return () => {
      video.removeEventListener("loadedmetadata", onMeta);
      video.removeEventListener("durationchange", onMeta);
      video.removeEventListener("timeupdate", onTime);
      video.removeEventListener("play", onPlay);
      video.removeEventListener("pause", onPause);
      video.removeEventListener("ended", onEnded);
    };
  }, [path]);

  const selectClip = useCallback(
    (nextIndex: number) => {
      if (!multi || !onClipIndexChange) return;
      const next = clampPreviewClipIndex(nextIndex, clips.length);
      if (next === index) return;
      const video = videoRef.current;
      if (video) {
        video.pause();
        video.muted = true;
      }
      setPlaying(false);
      setCurrent(0);
      onClipIndexChange(next);
    },
    [clips.length, index, multi, onClipIndexChange],
  );

  const stepClip = useCallback(
    (delta: number) => {
      selectClip(cyclePreviewClipIndex(index, clips.length, delta));
    },
    [clips.length, index, selectClip],
  );

  const onWheel = useCallback(
    (event: ReactWheelEvent<HTMLDivElement>) => {
      if (!multi) return;
      // Prefer vertical; trackpads also send deltaX when swiping sideways.
      const delta = Math.abs(event.deltaY) >= Math.abs(event.deltaX) ? event.deltaY : event.deltaX;
      if (delta === 0) return;
      event.preventDefault();
      event.stopPropagation();
      const now = performance.now();
      if (now < wheelLockUntil.current) return;
      wheelLockUntil.current = now + 120;
      stepClip(delta > 0 ? 1 : -1);
    },
    [multi, stepClip],
  );

  const togglePlay = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    const transport = document.querySelector<HTMLAudioElement>(".transport__audio");
    // When the global bar is already the master clock, toggle pauses it (not the video).
    if (transport && !transport.paused && !transport.ended) {
      transport.pause();
      return;
    }
    if (video.paused || video.ended) {
      // Local HTML5 audio only when Space has no PCM listen target (pure T2V).
      // Saved batch exports are complete A/V — local play is the review path.
      video.muted = false;
      void video.play().catch(() => {});
    } else {
      video.pause();
      video.muted = true;
    }
  }, []);

  const onScrubInput = useCallback((event: ChangeEvent<HTMLInputElement>) => {
    const video = videoRef.current;
    if (!video) return;
    const next = Number(event.target.value);
    if (!Number.isFinite(next)) return;
    scrubbing.current = true;
    video.currentTime = next;
    setCurrent(next);
  }, []);

  const onScrubEnd = useCallback(() => {
    scrubbing.current = false;
  }, []);

  const max = duration > 0 ? duration : 0;
  const stripLabel = active?.label?.trim() || `Take ${index + 1}`;

  return (
    <div
      className={`groovy-node__video nodrag nopan nowheel${selected ? " groovy-node__video--selected" : ""}${multi ? " groovy-node__video--multi" : ""}`}
      style={{ width }}
      onPointerDown={(event) => event.stopPropagation()}
      onWheel={onWheel}
    >
      <div className="groovy-node__video-frame" style={{ width, height }}>
        {path ? (
          <video
            ref={videoRef}
            key={path}
            playsInline
            preload="auto"
            src={projectMediaUrl(path)}
            className="groovy-node__video-player"
            title={
              multi
                ? "Scroll to cycle takes · Play here, or Space when transport has audio"
                : "Play here, or Space when transport has audio"
            }
          />
        ) : (
          <div className="groovy-node__video-placeholder">No clip</div>
        )}
        <span
          className="groovy-node__video-resize"
          title="Drag to scale (aspect locked)"
          onPointerDown={onResizePointerDown}
        />
      </div>
      {multi ? (
        <div
          className="groovy-node__video-clips nodrag nowheel nopan"
          role="group"
          aria-label="Preview clips"
        >
          <button
            type="button"
            className="groovy-node__video-clip-step"
            aria-label="Previous clip"
            onClick={() => stepClip(-1)}
          >
            ‹
          </button>
          <span className="groovy-node__video-clip-meta" title={stripLabel}>
            <span className="groovy-node__video-clip-index">
              {index + 1}/{clips.length}
            </span>
            <span className="groovy-node__video-clip-label">{stripLabel}</span>
          </span>
          <button
            type="button"
            className="groovy-node__video-clip-step"
            aria-label="Next clip"
            onClick={() => stepClip(1)}
          >
            ›
          </button>
        </div>
      ) : null}
      <div className="groovy-node__video-transport" role="group" aria-label="Video transport">
        <button
          type="button"
          className="groovy-node__video-play"
          aria-label={playing ? "Pause" : "Play"}
          onClick={togglePlay}
        >
          {playing ? "❚❚" : "▶"}
        </button>
        <input
          type="range"
          className="groovy-node__video-scrub"
          min={0}
          max={max || 1}
          step={0.01}
          value={Math.min(current, max || 1)}
          disabled={max <= 0}
          aria-label="Seek"
          onChange={onScrubInput}
          onPointerUp={onScrubEnd}
          onKeyUp={onScrubEnd}
        />
        <span className="groovy-node__video-time" aria-hidden="true">
          {formatClock(current)}/{formatClock(duration)}
        </span>
      </div>
    </div>
  );
}
