/**
 * Curated template × model license overview for the public OSS template set.
 * Source of truth for Settings → Template licenses (studio dev mode only).
 * Keep in sync with `STANDARD_BUNDLED_TEMPLATE_IDS` / repo `templates/` (not docs/internal).
 */

import { STANDARD_BUNDLED_TEMPLATE_IDS } from "./templateUi";

export type TemplateLicenseTone = "safe" | "nc" | "caution";

export type TemplateLicenseRow = {
  id: string;
  title: string;
  models: string;
  licenses: string;
  impact: string;
  cluster: string;
  /** Short commercial label: Safe | Not safe */
  commercial: "Safe" | "Not safe";
  conference: string;
  final: string;
  tone: TemplateLicenseTone;
};

/** Public shipped templates only (ISMIR LBD / standard picker). */
const PUBLIC_TEMPLATE_LICENSE_ROWS: TemplateLicenseRow[] = [
  {
    id: "empty-canvas",
    title: "Empty Canvas",
    models: "— (blank graph)",
    licenses: "— (DSP / no AI weights)",
    impact: "High",
    cluster: "Onboarding",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "hello-groovy",
    title: "Hello GroovyUI",
    models: "kokoro-82m",
    licenses: "kokoro-82m: Apache-2.0 (inference MIT; espeak-ng GPL-3.0 runtime dep if bundled)",
    impact: "High",
    cluster: "Onboarding",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "podcast-denoise",
    title: "Podcast Denoise",
    models: "deepfilternet-v3",
    licenses: "deepfilternet-v3: MIT (code MIT OR Apache-2.0; confirm checkpoint terms before bundling)",
    impact: "High",
    cluster: "Speech cleanup",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "isolate-vocals-to-transcribe",
    title: "Isolate to Transcribe",
    models: "demucs-v4, whisper-large-v3-turbo",
    licenses:
      "demucs-v4: MIT code / weight license unclear (research lineage); whisper-large-v3-turbo: MIT",
    impact: "Med",
    cluster: "Stems + ASR",
    commercial: "Not safe",
    conference: "Demo OK (disclose Demucs weight-license gap)",
    final: "Research / disclose until Demucs weight license confirmed",
    tone: "caution",
  },
  {
    id: "isolate-vocals-to-transcribe-translate",
    title: "Isolate → STT → Translate → TTS",
    models: "demucs-v4, whisper-large-v3-turbo, m2m100-418m, kokoro-82m",
    licenses:
      "demucs-v4: MIT code / weight license unclear (research lineage); whisper-large-v3-turbo: MIT; m2m100-418m: MIT; kokoro-82m: Apache-2.0",
    impact: "Med",
    cluster: "Stems + ASR + MT + TTS",
    commercial: "Not safe",
    conference: "Demo OK (disclose Demucs weight-license gap)",
    final: "Research / disclose until Demucs weight license confirmed",
    tone: "caution",
  },
  {
    id: "prompt-modular-synth",
    title: "Prompt Modular Synth",
    models: "kokoro-82m",
    licenses: "kokoro-82m: Apache-2.0",
    impact: "Med",
    cluster: "Modular teach",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "moving-clouds",
    title: "Moving Clouds",
    models: "— (modular DSP / no AI weights)",
    licenses: "— (DSP / no AI weights)",
    impact: "Med",
    cluster: "Modular teach",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "shepard-tone",
    title: "Shepard Tone",
    models: "— (modular DSP / no AI weights)",
    licenses: "— (DSP / no AI weights)",
    impact: "Med",
    cluster: "Modular teach",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "shepard-av-illusion",
    title: "Shepard AV Illusion",
    models: "— (modular DSP / no AI weights)",
    licenses: "— (DSP / no AI weights)",
    impact: "Med",
    cluster: "Modular teach",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "rutt-etra-scan",
    title: "Rutt/Etra Scan Processor",
    models: "— (modular DSP / no AI weights)",
    licenses: "— (DSP / no AI weights)",
    impact: "Med",
    cluster: "Modular teach",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "tts-emotion-edit",
    title: "TTS with Emotion Editing",
    models: "kokoro-82m, step-audio-editx",
    licenses: "kokoro-82m: Apache-2.0; step-audio-editx: Apache-2.0",
    impact: "Med",
    cluster: "TTS + speech edit",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "text-to-midi",
    title: "Text to MIDI",
    models: "midi-llm (+ SynthMidi DSP); GenerateAudio mrt2_small",
    licenses: "midi-llm: Llama 3.2 Community; SynthMidi: pretty_midi DSP (no model weights); mrt2_small: CC-BY-4.0 (attribute Magenta RealTime / Google DeepMind)",
    impact: "Med",
    cluster: "Generate MIDI",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "ace-step-1.5-sft",
    title: "Text to Music",
    models: "ace-step-1.5-sft (swaps: mrt2_small, stable-audio-3-small-music, stable-audio-3-small-sfx)",
    licenses:
      "ace-step-1.5-sft: MIT; mrt2_small swap: CC-BY-4.0 (attribute Magenta / Google DeepMind); SA3 Small Music/SFX swap: Stability AI Community License + Gemma Terms of Use (not commercially cleared)",
    impact: "Med",
    cluster: "Generate music",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "ace-step-dual-lora-ab",
    title: "ACE-Step Dual LoRA A/B",
    models: "ace-step-1.5-2b-turbo, ace-step-cny-lora, ace-step-ambient-lora",
    licenses:
      "ace-step-1.5-2b-turbo: MIT; ace-step-cny-lora: NC research; ace-step-ambient-lora: community (verify)",
    impact: "Med",
    cluster: "Compare / LoRA",
    commercial: "Not safe",
    conference: "Demo OK (disclose NC adapters)",
    final: "Conference / exploration only",
    tone: "nc",
  },
  {
    id: "asr-benchmark-wer-cer",
    title: "ASR Benchmark — WER / CER",
    models: "kokoro-82m, whisper-small-en, whisper-large-v3-turbo",
    licenses:
      "kokoro-82m: Apache-2.0; whisper-small-en: MIT; whisper-large-v3-turbo: MIT",
    impact: "Med",
    cluster: "Compare / eval",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "demucs-vs-openunmix",
    title: "Demucs vs Open-Unmix vs Stem Fission — Stem A/B",
    models: "demucs-v4, openunmix-umx, stem-fission-v1-small",
    licenses:
      "demucs-v4: MIT code / weight license unclear (research lineage); openunmix-umx: MIT; stem-fission-v1-small: MIT (code + weights + PupuM2D encoder)",
    impact: "Med",
    cluster: "Compare / eval",
    commercial: "Not safe",
    conference: "Demo OK (disclose Demucs weight-license gap)",
    final: "Research / disclose until Demucs weight license confirmed",
    tone: "caution",
  },
  {
    id: "watermark-embed-detect",
    title: "Watermark Embed and Detect",
    models: "audioseal-16bit",
    licenses: "audioseal-16bit: MIT",
    impact: "Med",
    cluster: "Trust / watermark",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
  {
    id: "text-to-video",
    title: "Text to Video",
    models: "ltx-2.3-q4 (default); ltx-video path-demo",
    licenses:
      "ltx-2.3-q4: LTX-2.x Community (NC); ltx-video stub: Apache-2.0 path-demo only",
    impact: "Med",
    cluster: "Generate video",
    commercial: "Not safe",
    conference: "Demo OK (disclose LTX Community weights)",
    final: "Conference / exploration only",
    tone: "nc",
  },
  {
    id: "video-to-audio",
    title: "Video to Audio",
    models: "diff-foley (default)",
    licenses: "diff-foley: code Apache-2.0 / weights MIT",
    impact: "Med",
    cluster: "Generate Foley",
    commercial: "Safe",
    conference: "Safe",
    final: "Commercial Safe",
    tone: "safe",
  },
];

const publicIdSet = new Set<string>(STANDARD_BUNDLED_TEMPLATE_IDS);

/** Rows shown in Settings → Template licenses (public `templates/` only). */
export const TEMPLATE_LICENSE_MATRIX: TemplateLicenseRow[] = PUBLIC_TEMPLATE_LICENSE_ROWS.filter(
  (row) => publicIdSet.has(row.id),
);

export function templateLicenseSummary(): {
  total: number;
  commercialSafe: number;
  conferenceOnly: number;
  caution: number;
} {
  return {
    total: TEMPLATE_LICENSE_MATRIX.length,
    commercialSafe: TEMPLATE_LICENSE_MATRIX.filter((r) => r.tone === "safe").length,
    conferenceOnly: TEMPLATE_LICENSE_MATRIX.filter((r) => r.tone === "nc").length,
    caution: TEMPLATE_LICENSE_MATRIX.filter((r) => r.tone === "caution").length,
  };
}

export function isCommerciallyCleared(templateId: string): boolean {
  return TEMPLATE_LICENSE_MATRIX.some((r) => r.id === templateId && r.commercial === "Safe");
}
