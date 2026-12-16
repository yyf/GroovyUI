import { useEffect, useState } from "react";

const STUB_KEY = "groovy_coach_stub_v1";
const RENDER_KEY = "groovy_coach_render_v1";

function readDismissed(key: string): boolean {
  try {
    return localStorage.getItem(key) === "1";
  } catch {
    return false;
  }
}

function writeDismissed(key: string): void {
  try {
    localStorage.setItem(key, "1");
  } catch {
    // ignore
  }
}

function clearDismissed(key: string): void {
  try {
    localStorage.removeItem(key);
  } catch {
    // ignore
  }
}

type Mode = "stub" | "render" | null;

type Props = {
  stubActive: boolean;
  showRenderCoach: boolean;
  /** Increments when Play-with-no-cache should re-show the render coach. */
  forceRenderCoachNonce?: number;
  onOpenInferenceSettings: () => void;
  onRender: () => void;
};

export default function HeroLoopCoach({
  stubActive,
  showRenderCoach,
  forceRenderCoachNonce = 0,
  onOpenInferenceSettings,
  onRender,
}: Props) {
  const [stubDismissed, setStubDismissed] = useState(() => readDismissed(STUB_KEY));
  const [renderDismissed, setRenderDismissed] = useState(() => readDismissed(RENDER_KEY));
  const [forceRender, setForceRender] = useState(false);

  useEffect(() => {
    if (stubActive) {
      // Re-show if user turned Stub back on after a prior dismiss.
      clearDismissed(STUB_KEY);
      setStubDismissed(false);
    }
  }, [stubActive]);

  useEffect(() => {
    if (!forceRenderCoachNonce) return;
    clearDismissed(RENDER_KEY);
    setRenderDismissed(false);
    setForceRender(true);
  }, [forceRenderCoachNonce]);

  const mode: Mode = stubActive && !stubDismissed
    ? "stub"
    : (showRenderCoach || forceRender) && !renderDismissed
      ? "render"
      : null;

  if (!mode) return null;

  if (mode === "stub") {
    return (
      <div className="hero-loop-coach" role="status">
        <p className="hero-loop-coach__text">
          Stub inference is on — AI nodes use stand-ins. Switch to <strong>Real</strong> for real
          demos.
        </p>
        <div className="hero-loop-coach__actions">
          <button type="button" className="hero-loop-coach__primary" onClick={onOpenInferenceSettings}>
            Open Inference settings
          </button>
          <button
            type="button"
            className="hero-loop-coach__secondary"
            onClick={() => {
              writeDismissed(STUB_KEY);
              setStubDismissed(true);
            }}
          >
            Dismiss
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="hero-loop-coach" role="status">
      <p className="hero-loop-coach__text">
        Render first, then Play (Play only auditions cached PCM — not live inference).
      </p>
      <div className="hero-loop-coach__actions">
        <button
          type="button"
          className="hero-loop-coach__primary"
          onClick={() => {
            setForceRender(false);
            onRender();
          }}
        >
          Render
        </button>
        <button
          type="button"
          className="hero-loop-coach__secondary"
          onClick={() => {
            writeDismissed(RENDER_KEY);
            setRenderDismissed(true);
            setForceRender(false);
          }}
        >
          Dismiss
        </button>
      </div>
    </div>
  );
}

export function isAuditionableCoachNode(nodeType: string | undefined | null): boolean {
  if (!nodeType) return false;
  if (nodeType.startsWith("Preview")) return true;
  if (nodeType.startsWith("Save") || nodeType.startsWith("Load")) return false;
  if (
    nodeType === "Mix" ||
    nodeType === "Normalize" ||
    nodeType === "Resample" ||
    nodeType === "Trim" ||
    nodeType === "ChannelConvert"
  ) {
    return true;
  }
  // AI / generative nodes (palette set + common aliases).
  return (
    nodeType.includes("Generate") ||
    nodeType.includes("Denoise") ||
    nodeType.includes("Separate") ||
    nodeType.includes("Whisper") ||
    nodeType.includes("Speech") ||
    nodeType.includes("Voice") ||
    nodeType.includes("TTS") ||
    nodeType.includes("MIDI") ||
    nodeType.includes("Audio") ||
    nodeType.includes("Video2") ||
    nodeType.includes("Sing") ||
    nodeType.includes("Timbre") ||
    nodeType.includes("Watermark") ||
    nodeType.includes("Deepfake") ||
    nodeType.includes("Ambisonic") ||
    nodeType.includes("Binaural") ||
    nodeType.includes("Spatial") ||
    nodeType.includes("Diarize")
  );
}
