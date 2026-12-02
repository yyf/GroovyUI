/**
 * Keep on-canvas PreviewVideo elements locked to the transport `<audio>` clock.
 * When Space / transport is playing, it is the master and in-node video is muted picture.
 * Only the *selected* node's video(s) sync — sibling PreviewVideo nodes stay paused.
 * PreviewVideo also has a local play/scrub bar for clips with no transport audio (e.g. T2V).
 */

const TRANSPORT_AUDIO = ".transport__audio";
const NODE_VIDEO = ".groovy-node__video-player";
const DRIFT_SEC = 0.1;

export type TransportVideoSyncOptions = {
  /** React Flow node id — only videos under this node follow transport. */
  selectedNodeId?: string | null;
};

function allNodeVideos(): HTMLVideoElement[] {
  return Array.from(document.querySelectorAll<HTMLVideoElement>(NODE_VIDEO));
}

function cssAttrEscape(value: string): string {
  // Avoid CSS.escape — missing in some test / older runtimes.
  return value.replace(/\\/g, "\\\\").replace(/"/g, '\\"');
}

function selectedNodeVideos(selectedNodeId: string | null | undefined): HTMLVideoElement[] {
  const id = typeof selectedNodeId === "string" ? selectedNodeId.trim() : "";
  if (!id) return [];
  const safe = cssAttrEscape(id);
  // React Flow stamps data-id on the node wrapper.
  const root =
    document.querySelector(`.react-flow__node[data-id="${safe}"]`) ??
    document.querySelector(`[data-id="${safe}"]`);
  if (!root) return [];
  return Array.from(root.querySelectorAll<HTMLVideoElement>(NODE_VIDEO));
}

function syncVideosTo(videos: HTMLVideoElement[], audio: HTMLAudioElement, force = false): void {
  const t = audio.currentTime;
  if (!Number.isFinite(t)) return;
  for (const video of videos) {
    if (!force && Math.abs(video.currentTime - t) <= DRIFT_SEC) continue;
    try {
      video.currentTime = t;
    } catch {
      /* seeking before metadata */
    }
  }
}

export function attachTransportVideoSync(options?: TransportVideoSyncOptions): () => void {
  const audio = document.querySelector<HTMLAudioElement>(TRANSPORT_AUDIO);
  if (!audio) return () => {};

  const selectedNodeId = options?.selectedNodeId ?? null;
  let raf = 0;

  const stopRaf = () => {
    if (raf) {
      cancelAnimationFrame(raf);
      raf = 0;
    }
  };

  const targets = () => selectedNodeVideos(selectedNodeId);

  const pauseOthers = () => {
    const keep = new Set(targets());
    for (const video of allNodeVideos()) {
      if (keep.has(video)) continue;
      video.pause();
      video.muted = true;
    }
  };

  const tick = () => {
    if (!audio.paused && !audio.ended) {
      syncVideosTo(targets(), audio, false);
      raf = requestAnimationFrame(tick);
    } else {
      raf = 0;
    }
  };

  const onPlay = () => {
    pauseOthers();
    const videos = targets();
    for (const video of videos) {
      video.muted = true;
    }
    syncVideosTo(videos, audio, true);
    for (const video of videos) {
      void video.play().catch(() => {
        /* autoplay / not ready */
      });
    }
    stopRaf();
    raf = requestAnimationFrame(tick);
  };

  const onPauseOrEnd = () => {
    stopRaf();
    for (const video of allNodeVideos()) {
      video.pause();
      // Keep muted so a later local ▶ on one node does not briefly unmute a
      // sibling that still has the previous transport seek position (A/B click).
      video.muted = true;
    }
    syncVideosTo(targets(), audio, true);
  };

  const onSeeked = () => {
    const videos = targets();
    syncVideosTo(videos, audio, true);
    if (!audio.paused && !audio.ended) {
      pauseOthers();
      for (const video of videos) {
        void video.play().catch(() => {});
      }
      if (!raf) raf = requestAnimationFrame(tick);
    }
  };

  audio.addEventListener("play", onPlay);
  audio.addEventListener("pause", onPauseOrEnd);
  audio.addEventListener("ended", onPauseOrEnd);
  audio.addEventListener("seeked", onSeeked);

  // If transport is already playing when a PreviewVideo mounts after render.
  if (!audio.paused && !audio.ended) {
    onPlay();
  }

  return () => {
    stopRaf();
    audio.removeEventListener("play", onPlay);
    audio.removeEventListener("pause", onPauseOrEnd);
    audio.removeEventListener("ended", onPauseOrEnd);
    audio.removeEventListener("seeked", onSeeked);
  };
}
