import { describe, expect, it } from "vitest";
import {
  domainIdForTemplate,
  FEATURED_BUNDLED_TEMPLATE_IDS,
  groupBundledTemplatesByDomain,
  isNodeVisibleInStudio,
  STANDARD_BUNDLED_TEMPLATE_IDS,
  STANDARD_MODE_NODE_TYPES,
  TEMPLATE_DOMAINS,
  templatesVisibleInUi,
} from "./templateUi";
import type { TemplateListItem } from "./api";

function bundled(id: string, title?: string): TemplateListItem {
  return { id, title: title ?? id, description: "", source: "bundled" };
}

function user(id: string): TemplateListItem {
  return { id, title: id, description: "", source: "user" };
}

describe("templatesVisibleInUi", () => {
  const allBundled = [
    bundled("hello-groovy"),
    bundled("tab-creative-grow"),
    bundled("podcast-denoise"),
    bundled("stem-separation"),
    bundled("transcribe-dialogue"),
    bundled("transcribe-and-diarize"),
    bundled("denoise-diarize-transcribe"),
    bundled("song-cover-remix"),
    bundled("cleanup-and-transcribe"),
    bundled("voice-cloning"),
    bundled("tts-emotion-edit"),
    bundled("prompt-modular-synth"),
    bundled("moving-clouds", "Moving Clouds"),
    bundled("rutt-etra-scan", "Rutt/Etra Scan Processor"),
    bundled("shepard-av-illusion", "Shepard AV Illusion"),
    bundled("shepard-tone", "Shepard Tone"),
    bundled("simple-fm-synth"),
    bundled("ace-step-1.5"),
    bundled("ace-step-1.5-sft"),
    bundled("ace-step-lora-demo"),
    bundled("ace-step-dual-lora-ab"),
    bundled("text-to-midi"),
    bundled("ambisonic-trajectory-demo"),
    bundled("extract-lyrics-to-music-with-ace-step"),
    bundled("stable-audio"),
    bundled("layered-music-sfx"),
    bundled("text-to-music"),
    bundled("text-to-video"),
    bundled("video-to-audio"),
    bundled("karaoke-stems"),
    bundled("transcribe-and-regenerate"),
    bundled("authenticity-check"),
    bundled("watermark-embed-detect"),
    bundled("isolate-vocals-to-transcribe"),
    bundled("isolate-vocals-to-transcribe-translate"),
    bundled("isolate-vocals-to-voice-convert"),
    bundled("localize-dialogue-a-to-b"),
    bundled("modular-generative-rack"),
    bundled("rave-timbre-transfer"),
    bundled("compare-whisper-sizes"),
    bundled("asr-benchmark-wer-cer"),
    bundled("script-to-vo-master"),
    bundled("neural-modular-rack"),
    bundled("self-playing-neural-rack"),
    bundled("karaoke-guide-vocal"),
    bundled("instrumental-tts-dub"),
    bundled("melody-to-modular-synth"),
    bundled("compare-stemmers"),
    bundled("demucs-vs-openunmix"),
    bundled("stem-lyrics-to-ace"),
  ];

  it("shows only ISMIR demo templates in standard mode", () => {
    const visible = templatesVisibleInUi([
      ...allBundled,
      bundled("empty-canvas", "Empty Canvas"),
    ]);
    // Sorted by display title (default title = id), not STANDARD_BUNDLED order.
    expect(visible.map((t) => t.id)).toEqual([
      "ace-step-1.5-sft",
      "ace-step-dual-lora-ab",
      "asr-benchmark-wer-cer",
      "demucs-vs-openunmix",
      "empty-canvas",
      "hello-groovy",
      "isolate-vocals-to-transcribe",
      "isolate-vocals-to-transcribe-translate",
      "moving-clouds", // title Moving Clouds
      "podcast-denoise",
      "prompt-modular-synth",
      "rutt-etra-scan", // title Rutt/Etra Scan Processor
      "shepard-av-illusion", // title Shepard AV Illusion
      "shepard-tone", // title Shepard Tone
      "text-to-midi",
      "text-to-video",
      "tts-emotion-edit",
      "watermark-embed-detect",
    ]);
  });

  it("keeps Immersive templates off the standard picker (studio-dev only)", () => {
    const withImmersive = [
      ...allBundled,
      bundled("stereo-to-binaural"),
      bundled("stereo-to-atmos-bed"),
    ];
    const standard = templatesVisibleInUi(withImmersive);
    expect(standard.map((t) => t.id)).not.toContain("ambisonic-trajectory-demo");
    expect(standard.map((t) => t.id)).not.toContain("stereo-to-binaural");
    expect(standard.map((t) => t.id)).not.toContain("stereo-to-atmos-bed");
    expect(groupBundledTemplatesByDomain(standard).map((g) => g.domain.id)).not.toContain(
      "immersive",
    );

    // Same as other featured-only templates: active selection stays visible in standard mode.
    const withSelection = templatesVisibleInUi(
      withImmersive,
      "ambisonic-trajectory-demo",
      false,
    );
    expect(withSelection.map((t) => t.id)).toContain("ambisonic-trajectory-demo");

    const featured = templatesVisibleInUi(withImmersive, undefined, true);
    expect(featured.map((t) => t.id)).toContain("ambisonic-trajectory-demo");
    expect(featured.map((t) => t.id)).toContain("stereo-to-binaural");
    expect(featured.map((t) => t.id)).toContain("stereo-to-atmos-bed");
    expect(groupBundledTemplatesByDomain(featured).map((g) => g.domain.id)).toContain("immersive");
  });

  it("shows featured bundled templates in studio dev mode", () => {
    const visible = templatesVisibleInUi(allBundled, undefined, true);
    expect(visible.map((t) => t.id)).toEqual([
      "ace-step-1.5",
      "ace-step-1.5-sft",
      "ace-step-dual-lora-ab",
      "ace-step-lora-demo",
      "ambisonic-trajectory-demo",
      "asr-benchmark-wer-cer",
      "authenticity-check",
      "compare-stemmers",
      "compare-whisper-sizes",
      "demucs-vs-openunmix",
      "extract-lyrics-to-music-with-ace-step",
      "hello-groovy",
      "instrumental-tts-dub",
      "isolate-vocals-to-transcribe",
      "isolate-vocals-to-transcribe-translate",
      "isolate-vocals-to-voice-convert",
      "karaoke-guide-vocal",
      "layered-music-sfx",
      "localize-dialogue-a-to-b",
      "modular-generative-rack",
      "moving-clouds",
      "neural-modular-rack",
      "podcast-denoise",
      "prompt-modular-synth",
      "rave-timbre-transfer",
      "rutt-etra-scan",
      "script-to-vo-master",
      "shepard-av-illusion",
      "shepard-tone",
      "song-cover-remix",
      "stable-audio",
      "stem-lyrics-to-ace",
      "stem-separation",
      "text-to-midi",
      "text-to-music",
      "text-to-video",
      "transcribe-and-diarize",
      "transcribe-and-regenerate",
      "transcribe-dialogue",
      "tts-emotion-edit",
      "voice-cloning",
      "watermark-embed-detect",
    ]);
  });

  it("hides denoise-diarize-transcribe unless it is the active selection", () => {
    expect(templatesVisibleInUi(allBundled).map((t) => t.id)).not.toContain(
      "denoise-diarize-transcribe",
    );
    expect(
      templatesVisibleInUi(allBundled, "denoise-diarize-transcribe").map((t) => t.id),
    ).toContain("denoise-diarize-transcribe");
  });

  it("sorts by display title, not id", () => {
    const withTitles = templatesVisibleInUi([
      { id: "hello-groovy", title: "Hello GroovyUI", description: "", source: "bundled" },
      { id: "ace-step-1.5", title: "Text to Music- ACE Step 1.5", description: "", source: "bundled" },
      { id: "podcast-denoise", title: "Podcast Denoise", description: "", source: "bundled" },
    ]);
    expect(withTitles.map((t) => t.title)).toEqual(["Hello GroovyUI", "Podcast Denoise"]);
  });

  it("hides simple-fm-synth unless it is the active selection", () => {
    expect(templatesVisibleInUi(allBundled).map((t) => t.id)).not.toContain("simple-fm-synth");
    expect(templatesVisibleInUi(allBundled, "simple-fm-synth").map((t) => t.id)).toContain(
      "simple-fm-synth",
    );
  });

  it("hides self-playing-neural-rack even when it is the active selection", () => {
    expect(templatesVisibleInUi(allBundled).map((t) => t.id)).not.toContain(
      "self-playing-neural-rack",
    );
    expect(
      templatesVisibleInUi(allBundled, "self-playing-neural-rack").map((t) => t.id),
    ).not.toContain("self-playing-neural-rack");
    expect(
      templatesVisibleInUi(allBundled, "self-playing-neural-rack", true).map((t) => t.id),
    ).not.toContain("self-playing-neural-rack");
  });

  it("hides melody-to-modular-synth even when it is the active selection", () => {
    expect(templatesVisibleInUi(allBundled).map((t) => t.id)).not.toContain(
      "melody-to-modular-synth",
    );
    expect(
      templatesVisibleInUi(allBundled, "melody-to-modular-synth").map((t) => t.id),
    ).not.toContain("melody-to-modular-synth");
    expect(
      templatesVisibleInUi(allBundled, "melody-to-modular-synth", true).map((t) => t.id),
    ).not.toContain("melody-to-modular-synth");
  });

  it("hides video-to-audio even when it is the active selection", () => {
    expect(templatesVisibleInUi(allBundled).map((t) => t.id)).not.toContain("video-to-audio");
    expect(templatesVisibleInUi(allBundled, "video-to-audio").map((t) => t.id)).not.toContain(
      "video-to-audio",
    );
    expect(templatesVisibleInUi(allBundled, "video-to-audio", true).map((t) => t.id)).not.toContain(
      "video-to-audio",
    );
  });

  it("hides tab-creative-grow even when it is the active selection", () => {
    expect(templatesVisibleInUi(allBundled).map((t) => t.id)).not.toContain("tab-creative-grow");
    expect(templatesVisibleInUi(allBundled, "tab-creative-grow").map((t) => t.id)).not.toContain(
      "tab-creative-grow",
    );
    expect(templatesVisibleInUi(allBundled, "tab-creative-grow", true).map((t) => t.id)).not.toContain(
      "tab-creative-grow",
    );
  });

  it("always shows user templates", () => {
    const visible = templatesVisibleInUi([...allBundled, user("my-export")]);
    expect(visible.some((t) => t.id === "my-export")).toBe(true);
    expect(visible.some((t) => t.id === "hello-groovy")).toBe(true);
    expect(visible.some((t) => t.id === "authenticity-check")).toBe(false);
    expect(visible.some((t) => t.id === "simple-fm-synth")).toBe(false);
  });

  it("keeps a non-featured bundled template visible when it is the active selection", () => {
    const visible = templatesVisibleInUi(allBundled, "simple-fm-synth");
    expect(visible.map((t) => t.id)).toContain("simple-fm-synth");
  });

  it("keeps a featured-but-non-ISMIR template visible when selected in standard mode", () => {
    const visible = templatesVisibleInUi(allBundled, "stem-separation");
    expect(visible.map((t) => t.id)).toContain("stem-separation");
    expect(visible.map((t) => t.id)).toContain("hello-groovy");
  });
});

describe("groupBundledTemplatesByDomain", () => {
  it("groups featured templates into domain submenus", () => {
    const visible = templatesVisibleInUi(
      [
        bundled("empty-canvas", "Empty Canvas"),
        bundled("hello-groovy", "Hello GroovyUI"),
        bundled("tab-creative-grow", "Tab Creative Grow"),
        bundled("podcast-denoise", "Podcast Denoise"),
        bundled("stem-separation", "Stem Separation"),
        bundled("text-to-music", "Text to Music"),
        bundled("voice-cloning", "Voice Cloning"),
        bundled("tts-emotion-edit", "TTS Emotion Edit"),
        bundled("modular-generative-rack", "Modular Generative Rack"),
        bundled("compare-stemmers", "Compare Stemmers"),
        bundled("authenticity-check", "Authenticity Check"),
        user("my-patch"),
      ],
      undefined,
      true,
    );
    const groups = groupBundledTemplatesByDomain(visible);
    expect(groups.map((g) => g.domain.id)).toEqual([
      "start",
      "speech",
      "stems",
      "generate",
      "modular",
      "compare",
      "trust",
    ]);
    expect(groups.find((g) => g.domain.id === "start")?.templates.map((t) => t.id)).toEqual([
      "empty-canvas",
      "hello-groovy",
    ]);
    expect(groups.find((g) => g.domain.id === "experimental")).toBeUndefined();
    expect(groups.find((g) => g.domain.id === "speech")?.templates.map((t) => t.id).sort()).toEqual(
      ["podcast-denoise", "tts-emotion-edit", "voice-cloning"].sort(),
    );
    expect(groups.every((g) => g.templates.every((t) => t.source !== "user"))).toBe(true);
  });

  it("places empty-canvas and hello-groovy in Starter Templates", () => {
    expect(domainIdForTemplate("empty-canvas")).toBe("start");
    expect(domainIdForTemplate("hello-groovy")).toBe("start");
  });

  it("keeps tab-creative-grow mapped to Experimental when loaded outside the picker", () => {
    expect(domainIdForTemplate("tab-creative-grow")).toBe("experimental");
  });

  it("maps groove-systems-study to Experimental", () => {
    expect(domainIdForTemplate("groove-systems-study")).toBe("experimental");
  });

  it("maps groove-systems-replica to Experimental", () => {
    expect(domainIdForTemplate("groove-systems-replica")).toBe("experimental");
  });

  it("maps spiegel-drums-1975 to Experimental", () => {
    expect(domainIdForTemplate("spiegel-drums-1975")).toBe("experimental");
  });

  it("maps moving-clouds to Modular Synth", () => {
    expect(domainIdForTemplate("moving-clouds")).toBe("modular");
    expect(STANDARD_BUNDLED_TEMPLATE_IDS).toContain("moving-clouds");
  });

  it("maps shepard-tone to Modular Synth", () => {
    expect(domainIdForTemplate("shepard-tone")).toBe("modular");
    expect(STANDARD_BUNDLED_TEMPLATE_IDS).toContain("shepard-tone");
    expect(FEATURED_BUNDLED_TEMPLATE_IDS).toContain("shepard-tone");
  });

  it("maps shepard-av-illusion to Modular Synth", () => {
    expect(domainIdForTemplate("shepard-av-illusion")).toBe("modular");
    expect(STANDARD_BUNDLED_TEMPLATE_IDS).toContain("shepard-av-illusion");
    expect(FEATURED_BUNDLED_TEMPLATE_IDS).toContain("shepard-av-illusion");
  });

  it("maps rutt-etra-scan to Modular Synth", () => {
    expect(domainIdForTemplate("rutt-etra-scan")).toBe("modular");
    expect(STANDARD_BUNDLED_TEMPLATE_IDS).toContain("rutt-etra-scan");
    expect(FEATURED_BUNDLED_TEMPLATE_IDS).toContain("rutt-etra-scan");
  });

  it("uses the renamed picker domain labels", () => {
    const byId = Object.fromEntries(TEMPLATE_DOMAINS.map((d) => [d.id, d.label]));
    expect(byId.start).toBe("Starter Templates");
    expect(byId.experimental).toBe("Experimental");
    expect(byId.speech).toBe("Podcast & Gaming VO");
    expect(byId.video).toBe("Generate Video");
    expect(byId.modular).toBe("Modular Synth");
    expect(byId.compare).toBe("A/B Compare");
    expect(byId.trust).toBe("AI Trust");
    expect(TEMPLATE_DOMAINS.map((d) => d.id)).not.toContain("voice");
  });

  it("places tts-emotion-edit in Podcast & Gaming VO", () => {
    expect(domainIdForTemplate("tts-emotion-edit")).toBe("speech");
  });

  it("places video templates in Generate Video", () => {
    expect(domainIdForTemplate("text-to-video")).toBe("video");
    expect(domainIdForTemplate("video-to-audio")).toBe("video");
  });

  it("puts unknown bundled ids in Other", () => {
    expect(domainIdForTemplate("no-such-template")).toBe("other");
    const groups = groupBundledTemplatesByDomain([
      bundled("no-such-template", "Mystery Template"),
    ]);
    expect(groups).toEqual([
      {
        domain: { id: "other", label: "Other" },
        templates: [bundled("no-such-template", "Mystery Template")],
      },
    ]);
  });

  it("places sample-verify and ab-compare-demo in Compare", () => {
    expect(domainIdForTemplate("sample-verify")).toBe("compare");
    expect(domainIdForTemplate("ab-compare-demo")).toBe("compare");
  });

  it("places authenticity-check in Trust", () => {
    expect(domainIdForTemplate("authenticity-check")).toBe("trust");
  });

  it("places watermark-embed-detect in Trust", () => {
    expect(domainIdForTemplate("watermark-embed-detect")).toBe("trust");
  });

  it("places self-playing-neural-rack in Modular", () => {
    expect(domainIdForTemplate("self-playing-neural-rack")).toBe("modular");
  });

  it("places neural-modular-rack in Modular", () => {
    expect(domainIdForTemplate("neural-modular-rack")).toBe("modular");
  });

  it("places prompt-modular-synth in Modular", () => {
    expect(domainIdForTemplate("prompt-modular-synth")).toBe("modular");
  });
});

describe("isNodeVisibleInStudio", () => {
  it("limits standard mode to ISMIR demo + modular synth nodes", () => {
    expect(isNodeVisibleInStudio("Denoise")).toBe(true);
    expect(isNodeVisibleInStudio("LoadAudio")).toBe(true);
    expect(isNodeVisibleInStudio("LoadImage")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("LoadImage");
    expect(isNodeVisibleInStudio("GenerateAudio")).toBe(true);
    expect(isNodeVisibleInStudio("GenerateSpeech")).toBe(true);
    expect(isNodeVisibleInStudio("Prompt")).toBe(true);
    expect(isNodeVisibleInStudio("Oscillator")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("Oscillator");
    expect(isNodeVisibleInStudio("Resample")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("Resample");
    expect(isNodeVisibleInStudio("Meter")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("Meter");
    expect(isNodeVisibleInStudio("Convolve")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("Convolve");
    expect(isNodeVisibleInStudio("Compressor")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("Compressor");
    expect(isNodeVisibleInStudio("Limiter")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("Limiter");
    expect(isNodeVisibleInStudio("Gate")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("Gate");
    expect(isNodeVisibleInStudio("ScanProcessor")).toBe(true);
    expect(isNodeVisibleInStudio("Scope")).toBe(true);
    expect(isNodeVisibleInStudio("Filter")).toBe(true);
    expect(isNodeVisibleInStudio("AutomationToMIDI")).toBe(true);
    expect(isNodeVisibleInStudio("Mix")).toBe(true);
    expect(isNodeVisibleInStudio("Pan")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("GenerateSpeech");
    expect(STANDARD_MODE_NODE_TYPES).toContain("VoiceConvert");
    expect(STANDARD_MODE_NODE_TYPES).toContain("TranslateText");
    expect(STANDARD_MODE_NODE_TYPES).toContain("GenerateAudio");
    expect(STANDARD_MODE_NODE_TYPES).toContain("GenerateVideo");
    expect(STANDARD_MODE_NODE_TYPES).toContain("GenerateImage");
    expect(STANDARD_MODE_NODE_TYPES).toContain("GenerateMidi");
    expect(STANDARD_MODE_NODE_TYPES).toContain("AudioToMIDI");
    expect(isNodeVisibleInStudio("AudioToMIDI")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("PreviewMidi");
    expect(STANDARD_MODE_NODE_TYPES).toContain("SaveMidi");
    expect(STANDARD_MODE_NODE_TYPES).toContain("SynthMidi");
    expect(isNodeVisibleInStudio("SynthMidi")).toBe(true);
    expect(STANDARD_MODE_NODE_TYPES).toContain("SwitchImage");
    expect(domainIdForTemplate("text-to-midi")).toBe("generate");
    expect(domainIdForTemplate("ace-step-1.5-sft")).toBe("generate");
    expect(STANDARD_BUNDLED_TEMPLATE_IDS).toContain("text-to-midi");
    expect(STANDARD_BUNDLED_TEMPLATE_IDS).toContain("ace-step-1.5-sft");
    expect(STANDARD_MODE_NODE_TYPES).toContain("Benchmark");
    expect(STANDARD_MODE_NODE_TYPES).not.toContain("Video2Audio");
    expect(STANDARD_MODE_NODE_TYPES).toContain("MuxVideo");
    expect(STANDARD_MODE_NODE_TYPES).toContain("PreviewImage");
    expect(STANDARD_MODE_NODE_TYPES).toContain("PreviewVideo");
    expect(STANDARD_MODE_NODE_TYPES).toContain("SaveImage");
    expect(STANDARD_MODE_NODE_TYPES).toContain("SaveVideo");
    expect(domainIdForTemplate("text-to-video")).toBe("video");
    expect(FEATURED_BUNDLED_TEMPLATE_IDS).toContain("text-to-video");
    expect(STANDARD_BUNDLED_TEMPLATE_IDS).toContain("text-to-video");
    expect(STANDARD_MODE_NODE_TYPES).toContain("EmbedWatermark");
    expect(STANDARD_MODE_NODE_TYPES).toContain("DetectWatermark");
    expect(STANDARD_MODE_NODE_TYPES).toContain("ChannelMerge");
    expect(STANDARD_MODE_NODE_TYPES).toContain("ChannelSplit");
    expect(isNodeVisibleInStudio("ChannelSplit")).toBe(true);
    expect(isNodeVisibleInStudio("ChannelMerge")).toBe(true);
  });

  it("hides Video2Audio from palette even in studio dev mode", () => {
    expect(isNodeVisibleInStudio("Video2Audio")).toBe(false);
    expect(isNodeVisibleInStudio("Video2Audio", true)).toBe(false);
  });

  it("places asr-benchmark-wer-cer in Compare", () => {
    expect(domainIdForTemplate("asr-benchmark-wer-cer")).toBe("compare");
  });

  it("places demucs-vs-openunmix in Compare", () => {
    expect(domainIdForTemplate("demucs-vs-openunmix")).toBe("compare");
  });

  it("shows all node types in studio dev mode", () => {
    expect(isNodeVisibleInStudio("Mix", true)).toBe(true);
    expect(isNodeVisibleInStudio("GenerateAudio", true)).toBe(true);
  });
});
