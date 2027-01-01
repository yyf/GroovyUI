from __future__ import annotations

import re
from typing import Any

NODE_HINTS: dict[str, dict[str, Any]] = {
    "LoadImage": {
        "description": (
            "Optional still for GenerateVideo I2V. Leave path empty for text-only; "
            "choose a file or drop an image onto the canvas when you want a reference. "
            "Pair with GenerateImage via SwitchImage when you want load vs generate."
        ),
        "widgets": {
            "path": (
                "Optional. Project-relative image under assets/samples or assets/uploads. "
                "Empty keeps the I2V wire without using a reference."
            ),
        },
    },
    "LoadMIDI": {
        "description": (
            "Load an SMF (.mid) into the graph, or leave path empty as a placeholder on an "
            "optional MIDI inlet (e.g. GenerateAudio.midi). Empty path does not condition "
            "downstream models — pick a file when you want MIDI guidance."
        ),
        "outputs": {"midi": "MIDI clip (empty placeholder when path is blank)."},
        "widgets": {
            "path": (
                "Optional. Project-relative .mid under assets/samples or assets/uploads. "
                "Empty keeps the MIDI wire without loading a file."
            ),
            "midi_kind": "Role hint: control / performance / score / transcript.",
        },
    },
    "GenerateMidi": {
        "description": (
            "Text → MIDI. Default midi-llm (Llama 3.2 1B, Mac MPS). "
            "midi-gen is the zero-weight path demo. Audition via PreviewMidi (bottom piano roll). "
            "Second outlet is an optional GENERATE_LOG for SaveGenerateLog."
        ),
        "inputs": {"text": "Prompt TEXT (wire a Prompt node)."},
        "outputs": {
            "midi": "Generated MIDI clip (SMF under project cache).",
            "log": "GENERATE_LOG run metadata — wire SaveGenerateLog to export JSON.",
        },
        "widgets": {
            "model": "midi-llm (Real) or midi-gen (path demo).",
            "prompt": "Fallback prompt when TEXT is unwired.",
            "max_tokens": "Max MIDI tokens (Real).",
            "seed": "−1 = derived; ≥0 locks the take.",
        },
    },
    "GenerateImage": {
        "description": (
            "Text-to-image for I2V / stills. Default flux-klein-4b (mflux Real on Mac); "
            "swap z-image-turbo for photoreal stills and bilingual text; "
            "flux-image is the zero-weight path demo. Wire IMAGE into SwitchImage or PreviewImage."
        ),
        "inputs": {"text": "Optional prompt TEXT (else use the prompt widget)."},
        "outputs": {
            "image": "Still IMAGE clip (PNG under project cache).",
            "log": "GENERATE_LOG run metadata — wire SaveGenerateLog to export JSON.",
        },
        "widgets": {
            "model": "Registry T2I model (flux-klein-4b Real, z-image-turbo swap, flux-image path demo).",
            "prompt": "Fallback prompt when text inlet is unwired.",
            "width": "Output width (keep 512 on 32 GB Macs).",
            "height": "Output height (keep 512 on 32 GB Macs).",
            "num_steps": "Sampling steps (klein turbo schedules are short).",
            "seed": "RNG seed (−1 = derived).",
        },
    },
    "SwitchImage": {
        "description": (
            "Pick between two IMAGE sources (LoadImage vs GenerateImage). "
            "select=0 → a, select=1 → b."
        ),
        "inputs": {
            "a": "First IMAGE (often LoadImage).",
            "b": "Second IMAGE (often GenerateImage).",
        },
        "outputs": {"image": "Selected IMAGE passthrough."},
        "widgets": {
            "select": "0 = inlet a, 1 = inlet b.",
        },
    },
    "LoadAudio": {
        "description": "Load a WAV or FLAC file from the project into the graph cache.",
        "inputs": {},
        "outputs": {"output_0": "Planar PCM audio buffer at native sample rate."},
        "widgets": {
            "path": "Project-relative path to the audio file (e.g. assets/samples/podcast_denoise_demo.wav).",
        },
    },
    "Denoise": {
        "description": (
            "Remove background noise from speech using a registry denoiser model. "
            "DeepFilterNet uses a Python 3.11 AI runtime sidecar — Install AI runtime "
            "from Model Browser (do not recreate studio .venv)."
        ),
        "widgets": {
            "model": (
                "Denoise model from the registry (e.g. DeepFilterNet). "
                "Missing sidecar → Install AI runtime, not reinstall-into-.venv."
            ),
            "strength": "How aggressively to attenuate noise (0–1).",
        },
    },
    "SeparateStems": {
        "description": "Split music into stems (vocals, drums, bass, other) for remix workflows.",
        "widgets": {
            "model": "Stem separation model (demucs-v4, openunmix-umx, stem-fission-v1-small, …)."
        },
    },
    "WhisperSTT": {
        "description": "Transcribe speech to text with a Whisper-class STT model.",
        "widgets": {"model": "Speech-to-text model from the registry."},
    },
    "Benchmark": {
        "description": (
            "Offline text metric vs a reference (WER / CER first). "
            "Wire hypothesis + reference TEXT. For spotting model diffs, prefer "
            "drag-selecting two transcript Previews (Inspector A/B highlights WER)."
        ),
        "inputs": {
            "hypothesis": "Model output text (e.g. Whisper transcript).",
            "reference": "Gold / script TEXT (often from Prompt).",
        },
        "widgets": {
            "metric": "wer | cer | wer_cer (default). More metrics later.",
            "normalize": "Lowercase + strip punctuation before scoring (recommended for ASR).",
            "label": "Optional report header (e.g. model id).",
        },
        "outputs": {
            "output_0": "Metric report TEXT (select the Benchmark node — avoid Previewing as a transcript).",
        },
    },
    "DiarizeTranscribe": {
        "description": "Speaker-labeled transcript for meetings and podcasts (Whisper + diarization).",
        "widgets": {
            "model": "Whisper STT model for transcription.",
            "diarize_model": "Diarization model id (pyannote when installed; else energy-turn fallback).",
            "language": "ISO language code for Whisper.",
        },
    },
    "GenerateSpeech": {
        "description": (
            "Synthesize speech from a text prompt using a TTS model. "
            "Wire reference_audio for zero-shot voice cloning (F5-TTS / GPT-SoVITS). "
            "Second outlet is an optional GENERATE_LOG for SaveGenerateLog."
        ),
        "inputs": {
            "transcript": "Optional TEXT wire; overrides the local text widget when connected.",
            "reference_audio": "Optional speaker reference clip for clone models (F5-TTS, GPT-SoVITS).",
        },
        "outputs": {
            "audio": "Synthesized AUDIO.",
            "log": (
                "Optional GENERATE_LOG: transcript, timing, model config, hardware — "
                "wire to SaveGenerateLog."
            ),
        },
        "widgets": {
            "model": "Text-to-speech model (Kokoro for plain speech; F5-TTS / GPT-SoVITS for cloning).",
            "text": "Script or prompt to speak.",
            "language": "ISO 639-1 for Kokoro (en, zh, es, fr, ja…). Mandarin = zh (needs misaki[zh]).",
            "voice": "Optional Kokoro voice id (e.g. zf_xiaobei). Empty = language default.",
            "seed": "Random seed (−1 = random).",
            "reference_text": "Transcript of the reference clip when cloning.",
        },
    },
    "VoiceConvert": {
        "description": "Convert speaker timbre while preserving timing and intelligibility (RVC / OpenVoice).",
        "widgets": {"model": "Voice conversion / RVC model."},
    },
    "SpeechTranslate": {
        "description": "Speech-to-speech translation for dialogue localization (source language → target language).",
        "widgets": {
            "model": "Speech translation model (e.g. SeamlessM4T).",
            "src_lang": "Source language (ISO 639-3 preferred: eng, spa, fra).",
            "tgt_lang": "Target language (ISO 639-3 preferred: eng, spa, fra).",
            "speaker_id": "Vocoder speaker 0–199 (timbre); not a gender control and not source cloning.",
        },
    },
    "TranslateText": {
        "description": "Translate transcript TEXT to another language (M2M100 / MADLAD / Opus-MT).",
        "inputs": {"text": "Source transcript (usually from WhisperSTT)."},
        "widgets": {
            "model": "Text MT model (default m2m100-418m — MIT, Mac-friendly).",
            "src_lang": "Source language ISO 639-1 (en, es, fr). Opus models ignore this.",
            "tgt_lang": "Target language ISO 639-1 (zh, en, es, fr). Opus models ignore this.",
        },
    },
    "TimbreTransfer": {
        "description": "Neural resynthesis / timbre transfer via RAVE-class VAEs (encode → latent → decode).",
        "widgets": {
            "model": "RAVE / timbre-transfer checkpoint (e.g. rave-v1).",
            "fidelity": "Reconstruction fidelity vs latent compactness (1 = faithful encode/decode).",
        },
    },
    "AudioToMIDI": {
        "description": "Transcribe pitched audio into a symbolic MIDI buffer (Basic Pitch class).",
        "widgets": {"model": "Audio-to-MIDI model (e.g. basic-pitch)."},
    },
    "MIDIToAudio": {
        "description": "Generate audio conditioned on MIDI melody and optional text prompt (MusicGen Melody).",
        "inputs": {
            "text": "Optional TEXT wire; when connected, overrides the local prompt widget.",
            "reference_audio": "Optional. Leave unwired — blending raw vocals into the melody conditioner makes output noisy.",
        },
        "widgets": {
            "model": "MIDI-to-audio model (e.g. MusicGen Melody).",
            "prompt": "Style or instrument description for generation.",
            "seed": "Random seed (−1 = random). Same seed + prompt → repeatable output.",
            "temperature": "Prefer ~0.7 for MusicGen Melody. 0 = greedy (often noisier); 1.0+ gets hissy.",
            "reference_weight": "Set 1.0 and wire Demucs vocals to reference_audio (HF path). Avoid ~0.5 blend with MIDI synth.",
            "max_new_tokens": "Length cap (~50 tok/s); runtime also caps to conditioner duration to avoid noisy freerun tails.",
        },
    },
    "GenerateAudio": {
        "description": (
            "Generate music or soundscapes from a text prompt (optional MIDI conditioning). "
            "Second outlet is an optional GENERATE_LOG for SaveGenerateLog."
        ),
        "inputs": {
            "text": "Style / sound prompt (TEXT). When wired, overrides the local prompt widget.",
            "lyrics": "Optional lyrics (TEXT). ACE-Step: [verse] / [chorus]; leave empty for instrumental.",
            "midi": (
                "Optional MIDI conditioning. Wire LoadMIDI (empty path = placeholder) or "
                "GenerateMidi / AudioToMIDI when the model supports it."
            ),
            "reference_audio": (
                "Optional source clip. ACE-Step Real: identity-preserving cover — "
                "src_audio (structure) + reference timbre from this clip; prompt restyles. "
                "Duration matches the source. MusicGen Melody uses MIDIToAudio instead."
            ),
        },
        "outputs": {
            "audio": "Generated AUDIO clip.",
            "log": (
                "Optional GENERATE_LOG: prompt, timing, model config, hardware — "
                "wire to SaveGenerateLog."
            ),
        },
        "widgets": {
            "model": "Text-to-audio model (default ACE-Step 1.5 SFT; also MusicGen, Stable Audio, Magenta RT).",
            "prompt": "Style / sound prompt when the text inlet is unwired.",
            "lyrics_text": "ACE-Step lyrics when the lyrics inlet is unwired; empty leans instrumental.",
            "lora": "Optional LoRA adapter id from Model Browser (ACE-Step).",
            "lora_scale": "LoRA strength (0 = base only, 1 = full adapter).",
            "audio_cover_strength": (
                "ACE-Step cover only (wire reference_audio). 1.0 keeps source identity; "
                "lower values transfer more prompt style. Ignored without reference / non-ACE."
            ),
            "seed": "Random seed (−1 = random). Same seed + prompt → repeatable output.",
            "seconds_total": (
                "Target length in seconds. With reference_audio on ACE, duration follows the "
                "source clip (seconds_total may extend, not shorten)."
            ),
            "num_inference_steps": "Diffusion / flow steps (ACE-Step turbo ≈ 8; SFT ≈ 50).",
            "guidance_scale": "Prompt adherence strength (ignored on ACE-Step turbo; SFT uses CFG).",
            "negative_prompt": "Stable Audio: concepts to avoid.",
        },
    },
    "GenerateVideo": {
        "description": (
            "Generate a short VIDEO from text (T2V), optional IMAGE (I2V), or optional VIDEO "
            "reference (ScanProcessor / LoadVideo / MuxVideo → V2V or first-frame I2V). "
            "Second outlet is an optional GENERATE_LOG for SaveGenerateLog."
        ),
        "inputs": {
            "text": "Prompt (TEXT). When wired, overrides the local prompt widget.",
            "image": "Optional reference still from LoadImage (I2V on ltx-2.3-q4 Real).",
            "video": (
                "Optional reference VIDEO (e.g. ScanProcessor raster). IMAGE wins if both "
                "wired. Today: first frame → I2V on LTX; native V2V reserved for pack models."
            ),
        },
        "outputs": {
            "video": "Generated VIDEO clip (mp4).",
            "log": (
                "Optional GENERATE_LOG: prompt, reference image/video, timing, output file, "
                "model config, hardware — wire to SaveGenerateLog."
            ),
        },
        "widgets": {
            "model": "Text-to-video model (default ltx-2.3-q4 on Apple Silicon). Browse Model Browser → search \"video\".",
            "prompt": "Describe the video (used when the text inlet is unwired).",
            "negative_prompt": "Concepts to avoid (model-dependent).",
            "duration": "Clip length in seconds.",
            "width": "Output width in pixels (even).",
            "height": "Output height in pixels (even).",
            "num_steps": (
                "Denoising steps: more = finer detail / slower. "
                "ltx-2.3-q4 Real (distilled) uses a fixed ~8-step schedule; Stub ignores this."
            ),
            "image_strength": (
                "Reference lock (0–1) for IMAGE or VIDEO first-frame / V2V. "
                "1.0 sticks to the reference; lower lets the prompt restyle. Stay ≤1."
            ),
            "seed": "Random seed (−1 = random).",
        },
    },
    "SaveGenerateLog": {
        "description": (
            "Export a Generate* GENERATE_LOG as timestamped JSON "
            "(behavior, performance, hardware)."
        ),
        "inputs": {
            "log": (
                "GENERATE_LOG from GenerateAudio / GenerateSpeech / GenerateVideo / "
                "GenerateImage / GenerateMidi .log."
            ),
        },
        "widgets": {
            "path": "Folder under the project (e.g. exports).",
            "filename": "Base JSON name; a UTC timestamp is appended when written.",
        },
    },
    "Video2Audio": {
        "description": (
            "Generic video→audio node — Diff-Foley is used as the example default. "
            "Browse Model Browser (Cmd+K → Find models) to install and switch to alternative "
            "video-to-audio models."
        ),
        "inputs": {
            "text": "Optional TEXT wire; when connected, overrides the local prompt widget (model-dependent).",
        },
        "widgets": {
            "model": (
                "Example default: Diff-Foley. This node is model-agnostic — open Model Browser "
                "to choose another video-to-audio model."
            ),
            "path": "Project-relative video (mp4/mov/…). Required for most models; some accept text-only.",
            "prompt": "Optional soundscape description (model-dependent; ignored by some backends).",
            "negative_prompt": "Concepts to avoid (model-dependent).",
            "duration": "Target length in seconds (default 8).",
            "num_steps": "Inference / diffusion steps (model-dependent).",
            "cfg_strength": "Classifier-free guidance strength (model-dependent).",
            "seed": "Random seed (−1 = random).",
        },
    },
    "SingFromMIDI": {
        "description": "Synthesize singing voice from MIDI notes and lyrics.",
        "inputs": {
            "midi": "Melody MIDI performance.",
            "lyrics": "Lyrics text from a Prompt node.",
            "reference_audio": "Optional vocal timbre reference.",
        },
        "widgets": {
            "model": "Singing synthesis model (e.g. DiffSinger).",
            "text": "Fallback lyrics when no TEXT wire is connected.",
            "seed": "Random seed (−1 = random).",
        },
    },
    "AutomationApply": {
        "description": "Multiply audio by a control-rate envelope curve (gain automation).",
        "inputs": {
            "audio": "Audio to modulate.",
            "curve": "Optional AUTOMATION envelope; falls back to scalar gain.",
        },
        "widgets": {"gain": "Scalar gain when no curve is wired."},
    },
    "EnvelopeFollower": {
        "description": (
            "Follow the amplitude envelope of AUDIO → AUTOMATION (full-wave rectify + "
            "attack/release). Wire into ScanProcessor z_push_cv / beam, Amplifier CV, etc."
        ),
        "inputs": {"audio": "AUDIO to follow (e.g. AM'd oscillator, drums, voice)."},
        "outputs": {"envelope": "Non-negative AUTOMATION envelope curve."},
        "widgets": {
            "attack_ms": "How fast the envelope rises toward peaks.",
            "release_ms": "How slowly the envelope falls after peaks.",
            "amount": "Output scale.",
            "floor": "DC offset after scaling.",
        },
    },
    "MIDIToFloat": {
        "description": "Extract a control curve from MIDI CC data (stub: flat default in dev).",
        "widgets": {"cc": "MIDI CC number to follow.", "default_value": "Fallback value when CC is sparse."},
    },
    "AutomationToMIDI": {
        "description": "Read stepwise Hz CV (Quantizer / S&H) as MIDI notes for AI oscillators. Offline — not a live callback.",
        "inputs": {
            "cv": "AUTOMATION in Hz (typically Quantizer output).",
            "gate": "Optional AUTOMATION gate; notes only while the gate is high.",
        },
        "widgets": {
            "threshold": "Gate high when the curve is at or above this value.",
            "velocity": "Note-on velocity (0–1).",
            "midi_kind": "Usually score — generated from the rack, not a transcript.",
        },
    },
    "BeatTrack": {
        "description": "Find beats in audio and rebuild a Clock-style pulse train (plus half-time). Falls back to a wired Clock when the groove is too weak to track.",
        "inputs": {
            "audio": "Audio to analyze (typically GenerateAudio / a rendered hop).",
            "fallback_clock": "Pulse train used when onset/tempo confidence is low (stub audio, pads, silence).",
        },
        "widgets": {
            "fallback_bpm": "Metronome BPM when no fallback Clock is wired.",
            "pulse_ms": "Width of each emitted gate pulse.",
            "min_bpm": "Lowest tempo considered (helps avoid double-time).",
            "max_bpm": "Highest tempo considered (helps avoid half-time).",
            "tightness": "0 = regular grid at estimated BPM; 1 = snap each beat to a nearby onset.",
        },
    },
    "Scope": {
        "description": (
            "Modular CRT oscilloscope — offline Y-T or X-Y phosphor VIDEO from AUDIO / "
            "AUTOMATION. Advanced faceplate: volts/div, time/div, trigger, persistence, "
            "coupling, invert, grid. Wire stereo AUDIO for Lissajous (XY) or mono for Y-T. "
            "Render → MuxVideo → PreviewVideo scrub. Not a live hardware scope."
        ),
        "inputs": {
            "x": "AUTOMATION horizontal (XY) or unused in Y-T when y is driven.",
            "y": "AUTOMATION vertical trace.",
            "beam": "AUTOMATION beam intensity modulation.",
            "x_audio": "AUDIO-rate X (preferred over x when wired).",
            "y_audio": "AUDIO-rate Y (preferred over y when wired).",
            "beam_audio": "AUDIO-rate beam (preferred over beam when wired).",
            "audio": (
                "Convenience AUDIO — Y-T uses mono sum as Y; XY uses L→X R→Y "
                "(ignored when x_audio/y_audio are wired)."
            ),
        },
        "outputs": {
            "video": (
                "Silent phosphor VIDEO — mux via MuxVideo for scrub + sound, or PreviewVideo."
            ),
        },
        "widgets": {
            "look": (
                "Factory CRT looks: Phosphor Green, Amber Terminal, Classic Blue, Lissajous, "
                "Triggered Edge, Long Persistence, Wire Trace, AC Couple."
            ),
            "mode": "yt = classic timebase; xy = Lissajous X vs Y.",
            "volts_div": "Vertical scale (1.0 ≈ ±1 fills CRT height).",
            "volts_div_x": "Horizontal scale in XY mode.",
            "time_div_ms": "Milliseconds per horizontal division (Y-T).",
            "trigger_mode": "auto / normal / single.",
            "trigger_level": "Threshold for edge trigger (on Y).",
            "trigger_slope": "rise or fall.",
            "persistence": "Phosphor trail length.",
            "coupling": "dc or ac (~5 Hz high-pass).",
            "focus": "0 = hard trace, 1 = soft bloom.",
            "grid": "Show CRT reticule.",
        },
    },
    "ScanProcessor": {
        "description": (
            "Offline Rutt/Etra Scan Processor — VIDEO/IMAGE luma lifts phosphor scanlines "
            "in Z (terrain). Ten factory Look presets (Phosphor Green, Noise Terrain…). "
            "External X/Y/beam CV optional. Render → MuxVideo → PreviewVideo scrub. No live camera."
        ),
        "inputs": {
            "video": "VIDEO clip — luma drives Z Push (preferred picture source).",
            "image": "Still IMAGE plate when no VIDEO is wired.",
            "x": "AUTOMATION horizontal deflection (optional).",
            "y": "AUTOMATION vertical deflection (optional).",
            "beam": "AUTOMATION beam intensity (optional).",
            "z_push_cv": "AUTOMATION added to Z Push (modulate depth).",
            "rotation_cv": "AUTOMATION added to rotation.",
            "x_audio": "AUDIO-rate H deflection (preferred over x when wired).",
            "y_audio": "AUDIO-rate V deflection (preferred over y when wired).",
            "beam_audio": "AUDIO-rate beam (preferred over beam when wired).",
        },
        "outputs": {
            "video": (
                "Silent raster VIDEO — mux via MuxVideo for scrub + sound, or wire to "
                "GenerateVideo.video as a reference for AI video (I2V first-frame / future V2V)."
            ),
        },
        "widgets": {
            "look": (
                "Factory looks: Classic 1974, Phosphor Green, Amber Terminal, Wireframe, Heavy Bloom, "
                "Burn-In, Noise Terrain, Lissajous Spin, Worley Cells, Display 90, Scan Studies (grayscale)."
            ),
            "phosphor_sat": "0 = grayscale (Vasulka Scan Studies); ~0.85 = phosphor tint.",
            "z_push": "How far bright pixels lift out of the scan plane (main DCU control).",
            "z_bias": "DC offset on the whole depth field.",
            "z_invert": "Bright pixels recess instead of rise.",
            "focus": "0 = hard lines, 1 = soft CRT bloom.",
            "intensity": "Scanline brightness.",
            "h_size": "Bipolar H scale (0 collapses to a line; negative mirrors).",
            "v_size": "Bipolar V scale.",
            "aspect": "H/V pinch (default ~4:3).",
            "luma_threshold": "Black crush before Z.",
            "luma_contrast": "Contrast before Z.",
            "luma_gamma": "Gamma before Z.",
            "scan_lines": "Number of CRT scan lines.",
            "scan_rate": "Scales effective line density.",
            "rotation_deg": "In-plane rotation.",
            "mirror_v": "Default ON — period-correct top-to-bottom feed.",
        },
    },
    "PreviewAudio": {
        "description": "Terminal sink for cached audition (audio) and/or transcript inspection (text).",
        "inputs": {
            "audio": "Audio to audition in the transport bar (also enables SaveAudio chaining).",
            "text": "Text (e.g. Whisper transcript) shown on the node and in Node Helper.",
        },
    },
    "LoadVideo": {
        "description": "Load a project-relative video file into a VIDEO clip for SplitVideo / MuxVideo / PreviewVideo.",
        "widgets": {
            "path": "Project-relative video (mp4/mov/webm/mkv), e.g. assets/samples/video480p.mov.",
        },
    },
    "SplitVideo": {
        "description": "Split a VIDEO into a silent picture stream and its original AUDIO track (for rescore / remix graphs).",
        "inputs": {
            "video": "VIDEO from LoadVideo or GenerateVideo.",
        },
        "outputs": {
            "video": "Silent VIDEO (video stream only).",
            "audio": "Original AUDIO track (silence if the source had none).",
        },
    },
    "MuxVideo": {
        "description": "Mux a source VIDEO (or path) with generated AUDIO into a playable VIDEO clip (mp4).",
        "inputs": {
            "audio": "Generated or processed AUDIO to replace the source soundtrack.",
            "video": "Optional silent/source VIDEO (e.g. SplitVideo). When wired, overrides the path widget.",
        },
        "widgets": {
            "path": "Project-relative source video when the video inlet is unwired (video stream copied; audio replaced).",
        },
    },
    "PreviewImage": {
        "description": "Terminal sink for still IMAGE audition on canvas and in Node Helper.",
        "inputs": {
            "image": "IMAGE clip from LoadImage, GenerateImage, or SwitchImage upstream."
        },
    },
    "PreviewMidi": {
        "description": (
            "MIDI audition sink. After Render, select it — transport piano roll + synthesized "
            "preview (same bottom path as LoadMIDI / AudioToMIDI)."
        ),
        "inputs": {"midi": "MIDI from GenerateMidi, LoadMIDI, or AudioToMIDI."},
    },
    "SynthMidi": {
        "description": (
            "Offline MIDI → AUDIO via pretty_midi.synthesize — same DSP as PreviewMidi audition. "
            "No ML weights. Wire Normalize / PreviewAudio / SaveAudio after it."
        ),
        "inputs": {"midi": "MIDI from GenerateMidi, LoadMIDI, PreviewMidi, or AudioToMIDI."},
        "widgets": {
            "sample_rate": "Output sample rate for synthesize (default 48000 Hz).",
        },
    },
    "SaveMidi": {
        "description": "Copy a MIDI clip (SMF .mid) into the project exports folder.",
        "inputs": {"midi": "MIDI clip to export (GenerateMidi / LoadMIDI / PreviewMidi)."},
        "widgets": {
            "path": "Folder under the project (e.g. exports).",
            "filename": "Base file name; a UTC timestamp is appended when written.",
        },
    },
    "PreviewVideo": {
        "description": "Terminal sink for VIDEO audition in Node Helper (HTML5 video player).",
        "inputs": {
            "video": "VIDEO clip from GenerateVideo, MuxVideo, SplitVideo, or LoadVideo upstream."
        },
    },
    "SaveImage": {
        "description": "Copy an IMAGE clip into the project exports folder (PNG/JPEG/…).",
        "inputs": {"image": "IMAGE clip to export (LoadImage / GenerateImage / PreviewImage)."},
        "widgets": {
            "path": "Folder under the project (e.g. exports).",
            "filename": "Base file name; a UTC timestamp is appended when written.",
        },
    },
    "SaveVideo": {
        "description": (
            "Copy a VIDEO clip into the project exports folder. "
            "Second outlet is a PING (done) for BatchPrompt advance between offline renders."
        ),
        "inputs": {"video": "VIDEO clip to export (typically from PreviewVideo or MuxVideo)."},
        "outputs": {
            "path": "Project-relative export path (STRING).",
            "done": "PING fired after a successful write — wire to BatchPrompt.advance.",
        },
        "widgets": {
            "path": "Folder under the project (e.g. exports).",
            "filename": "Base file name; a UTC timestamp is appended when written.",
        },
    },
    "BatchPrompt": {
        "description": (
            "Fixed prompt list for offline A/B (rescore, cover explores). "
            "Wire text → GenerateAudio; wire SaveVideo.done → advance so Render saves one video per prompt. "
            "LED: ready / processing / done / warning. Not a live bang bus — batch is outer offline executes."
        ),
        "inputs": {
            "advance": "PING from SaveVideo.done — declares the prompt-batch loop (orchestration edge).",
        },
        "outputs": {"text": "Active prompt TEXT for the current index."},
        "widgets": {
            "prompts": "Prompt list. Separate with a --- line (or one prompt per line).",
            "index": "Active prompt index (batch loop updates this).",
            "led": "Batch LED state: ready | processing | done | warning.",
        },
    },
    "Note": {
        "description": "Sticky comment on the canvas — documentation only, not part of the render graph.",
        "widgets": {
            "text": "Your comment. Shown on the node; edit here or in the inspector.",
        },
    },
    "VerifySamples": {
        "description": "Recompute PCM content hash and report sample count / rate / layout (SAMPLE_CHECK — not Authenticity).",
        "inputs": {"audio": "Any AUDIO cache from I/O, Processing, or AI hops."},
        "outputs": {
            "report": "SAMPLE_CHECK report with sample_check payload for Inspector.",
            "audio": "Passthrough of the verified AUDIO buffer.",
        },
    },
    "Meter": {
        "description": "Multi-channel peak/RMS meter. Auto-detects channel count and labels from AUDIO or AMBISONICS inlet metadata (FOA W/Y/Z/X, HOA ACN). Passthrough plus TEXT levels.",
        "inputs": {
            "audio": "AUDIO buffer to measure (optional if ambisonics is wired).",
            "ambisonics": "AMBISONICS (FOA/HOA) buffer to measure (optional if audio is wired).",
        },
        "outputs": {
            "audio": "Passthrough of the measured buffer (AUDIO or AMBISONICS at runtime).",
            "levels": "TEXT summary + §METER§ JSON (peak/RMS full + head/tail).",
        },
        "widgets": {
            "layout": "Channel labels: auto (default from inlet), stereo, mono, foa, hoa2, 5.1, …",
            "edge_fraction": "Fraction of clip used for head/tail peak windows (L/R debug).",
        },
    },
    "Convolve": {
        "description": (
            "Basic FIR / impulse-response convolver. Convolves AUDIO with an IR AUDIO inlet. "
            "A mono IR is applied to every channel; matching layouts convolve pairwise. "
            "Output length is audio + IR − 1 frames unless wet is 0."
        ),
        "inputs": {
            "audio": "Dry AUDIO to filter.",
            "ir": "Impulse response AUDIO. Resample first if the sample rate differs.",
        },
        "outputs": {"audio": "Convolved AUDIO including the FIR tail."},
        "widgets": {
            "wet": "Dry/wet mix. 0 bypasses convolution and keeps the dry length.",
            "ir_gain": "Linear gain on the IR before convolution.",
            "normalize_ir": "Scale IR by peak, energy, or leave raw (none).",
        },
    },
    "Compressor": {
        "description": (
            "Offline feed-forward compressor. Linked peak detector across channels; "
            "attack/release follow the envelope, then ratio above threshold."
        ),
        "inputs": {"audio": "AUDIO to compress."},
        "outputs": {"audio": "Compressed AUDIO, same length and layout."},
        "widgets": {
            "threshold_db": "Level where gain reduction starts (dBFS).",
            "ratio": "Compression ratio (1 = no reduction).",
            "attack_ms": "How quickly the detector rises.",
            "release_ms": "How quickly the detector falls.",
            "makeup_db": "Gain added after compression.",
        },
    },
    "Limiter": {
        "description": "Offline peak limiter. Holds the linked peak under a dBFS ceiling.",
        "inputs": {"audio": "AUDIO to limit."},
        "outputs": {"audio": "Limited AUDIO, same length and layout."},
        "widgets": {
            "ceiling_db": "Maximum output peak (dBFS).",
            "attack_ms": "How quickly the detector rises.",
            "release_ms": "How quickly the detector falls.",
        },
    },
    "Gate": {
        "description": "Offline noise gate. Linked detector; signal below threshold is attenuated by range.",
        "inputs": {"audio": "AUDIO to gate."},
        "outputs": {"audio": "Gated AUDIO, same length and layout."},
        "widgets": {
            "threshold_db": "Open the gate at or above this level (dBFS).",
            "range_db": "Attenuation when the gate is closed (dB, typically negative).",
            "attack_ms": "How quickly the gate opens.",
            "release_ms": "How quickly the gate closes.",
        },
    },
    "Normalize": {
        "description": "Adjust loudness to a target LUFS and peak ceiling.",
        "widgets": {
            "target_lufs": "Integrated loudness target (EBU R128 style).",
            "target_peak_db": "True-peak limit in dBFS.",
        },
    },
    "Granulate": {
        "description": "Offline granulator / grain cloud. Curves for size, hop, pitch spread, density, and stereo width; spray stacks overlaps; window shapes the grain envelope.",
        "inputs": {
            "audio": "Audio to granulate.",
            "grain_ms_curve": "AUTOMATION in ms — grain length over time (overrides grain_ms).",
            "hop_ms_curve": "AUTOMATION in ms — base onset spacing (overrides hop_ms).",
            "pitch_cents_curve": "AUTOMATION — ±cents random pitch per grain (overrides pitch_cents).",
            "density_curve": "AUTOMATION — extra grains/sec independent of hop (overrides density).",
            "width_curve": "AUTOMATION 0–1 — stereo bloom / pan spray (overrides width).",
        },
        "widgets": {
            "grain_ms": "Fallback grain length in ms when no grain curve is wired.",
            "hop_ms": "Fallback hop spacing in ms when no hop curve is wired.",
            "pitch_cents": "Fallback ±cents pitch scatter when no pitch curve is wired.",
            "density": "Fallback extra grains/sec when no density curve is wired (0 = hop only).",
            "spray": "Grains placed per onset (1 = single; higher = denser overlaps).",
            "width": "Fallback stereo width 0–1 when no width curve is wired.",
            "window": "Grain envelope: hann, tukey, exp (pointillist), or rect.",
            "window_alpha": "Tukey taper fraction (ignored for hann/exp).",
            "scatter_ms": "Max source/time jitter at full wet.",
            "wet_start": "Wet mix at the beginning (0 = dry/passthrough).",
            "wet_end": "Wet mix at the end (1 = fully granulated).",
            "seed": "RNG seed for scatter/pitch/pan (fixed seed → repeatable cloud).",
        },
    },
    "ChannelSplit": {
        "summary": (
            "Demux multichannel AUDIO into mono outlets. Stereo → clear L / R true-mono; "
            "up to 8 planes (ch2…ch7). Pair of ChannelMerge. Unused higher outs are silent."
        ),
        "inputs": {"audio": "Stereo or multichannel AUDIO (plane order = PCM rows)."},
        "outputs": {
            "L": "Mono left (or ch0).",
            "R": "Mono right (or ch1).",
            "ch2": "Mono plane 2 (silent if input has fewer channels).",
        },
        "tips": [
            "Wire GenerateAudio / Mix stereo directly into ChannelSplit for L/R inspect.",
            "LoadAudio stereo already emits masked MULTI outs — merge first if you need a true stereo buffer then re-split.",
        ],
    },
    "ChannelConvert": {
        "description": "Explicit upmix or downmix between channel layouts (ITU-R BS.775 for 5.1→stereo).",
        "widgets": {"layout": "Target layout: mono, stereo, 5.1, etc."},
    },
    "Pan": {
        "description": "Layout-agnostic equal-power panner (−1 left … +1 right). Collapses to mono drive, then images into the target layout (auto promotes mono → stereo).",
        "inputs": {
            "audio": "Any AUDIO (mono / stereo / surround).",
            "pan_curve": "Optional AUTOMATION pan (−1…+1) overriding the pan widget.",
        },
        "outputs": {"audio": "Panned AUDIO in output_layout."},
        "widgets": {
            "pan": "Static pan −1 (left) … +1 (right) when no curve is wired.",
            "output_layout": "Target bed: auto (mono→stereo), stereo, 5.1, 7.1, 7.1.4, …",
        },
    },
    "Transcode": {
        "description": "Export cached audio to FLAC or WAV while passing the buffer through.",
        "widgets": {"format": "Output codec.", "path": "Project-relative export path."},
    },
    "AmbisonicEncode": {
        "description": "Encode mono/stereo audio into first-order ambisonics (FOA AmbiX ACN/SN3D).",
        "widgets": {"order": "Ambisonics order (1 = FOA in Phase 2)."},
    },
    "AmbisonicDecode": {
        "description": "Decode FOA ambisonics to speaker or headphone layouts.",
        "widgets": {"layout": "Output layout (stereo in Phase 2)."},
    },
    "AmbisonicRotate": {
        "description": "Rotate the ambisonic soundfield — yaw for VR head-tracking preview.",
        "widgets": {"yaw": "Horizontal rotation in degrees."},
    },
    "ObjectFromAudio": {
        "description": "Wrap audio as a spatial object in an object-based scene (OBA).",
        "widgets": {
            "name": "Object label in the scene.",
            "azimuth": "Horizontal angle in degrees (0 = front).",
            "elevation": "Vertical angle in degrees.",
        },
    },
    "RenderObjectScene": {
        "description": "Render beds + objects to a channel layout for audition.",
        "widgets": {"output": "Target layout: stereo or binaural (stereo pan stub in Phase 2)."},
    },
    "ObjectPlacement": {
        "description": "Auto-spread spatial objects across the azimuth field.",
        "widgets": {
            "model": "Placement model (heuristic spread in Phase 2).",
            "spread_deg": "Total azimuth spread in degrees.",
        },
    },
    "SeparateToObjects": {
        "description": "Separate stems and map each to a spatial object in an OBA scene.",
        "widgets": {"model": "Stem separation model (demucs-v4-objects aliases demucs-v4)."},
    },
    "ObjectMerge": {
        "description": "Merge beds and objects from two object-based scenes.",
    },
    "ObjectAnimate": {
        "description": "Apply keyframed azimuth and gain animation to scene objects.",
        "widgets": {
            "object_id": "Target object id or name (empty = all objects).",
            "azimuth_start": "Start azimuth in degrees.",
            "azimuth_end": "End azimuth in degrees.",
            "gain_start_db": "Start gain in dB.",
            "gain_end_db": "End gain in dB.",
        },
    },
    "TrajectoryAuthor": {
        "description": "Author a listener-relative XYZ path. Draw freehand on the pad or drag S/E (not live — Render to apply). Multi-ACCDOA: +X = left.",
        "widgets": {
            "start_x": "Start X (left+ / right−, Multi-ACCDOA).",
            "start_y": "Start Y (up).",
            "start_z": "Start Z (front).",
            "end_x": "End X (left+ / right−).",
            "end_y": "End Y.",
            "end_z": "End Z.",
            "duration_sec": "Path length in seconds. Locked to wired LoadAudio duration when audio is connected.",
            "sample_rate": "Sample rate. Locked to wired LoadAudio when audio is connected.",
            "points": "Drawn path as JSON [{t_sec,x,y,z},…] — overrides start/end when set (≥2 points). Times rescale to audio duration on render.",
            "object_id": "Label for the authored object.",
            "audio": "Optional audio — locks trajectory duration/sample_rate to the clip timebase.",
        },
    },
    "TrajectoryMonitor": {
        "description": "Passthrough XYZ monitor — wire authored trajectory (input) or extract (output) so both paths stay visible while Preview auditions stereo.",
        "widgets": {
            "role": "Monitor role: input (authored) or output (recovered).",
            "label": "Optional label shown in the trajectory panel.",
        },
    },
    "AmbisonicUpmix": {
        "description": "Neural mono/stereo → FOA Ambisonics (Helix). Optional TRAJECTORY conditions spatialization; stub encodes along XYZ.",
        "widgets": {"model": "Upmix model (helix-v0.7)."},
    },
    "BinauralRender": {
        "description": "Stereo → binaural headphones. Default stub (hrtf-binaural-v0); no applicable open neural model yet.",
        "inputs": {"audio": "Stereo (or mono) AUDIO to spatialize for headphones."},
        "outputs": {"audio": "2ch AUDIO with channel_layout=binaural."},
        "widgets": {
            "model": "Binaural model (hrtf-binaural-v0 stub default).",
            "strength": "Crossfeed amount (0–1) for the stub renderer.",
        },
    },
    "SpatialUpmix": {
        "description": "Stereo → multichannel bed (7.1.4). Default stub (stereo-atmos-bed-v0); no applicable open neural model yet.",
        "inputs": {"audio": "Mono/stereo AUDIO to expand into a channel bed."},
        "outputs": {"audio": "Multichannel AUDIO (7.1.4 / 7.1 / 5.1). Preview via ChannelConvert→stereo."},
        "widgets": {
            "model": "Upmix model (stereo-atmos-bed-v0 stub default).",
            "layout": "Target bed: 7.1.4 (Atmos), 7.1, or 5.1.",
        },
    },
    "AmbisonicTrajectoryExtract": {
        "description": "Extract XYZ DOA trajectory from FOA Ambisonics (SELD / intensity stub).",
        "widgets": {"model": "Trajectory extract model (dcase-seld-foa-multiaccdoa)."},
    },
    "MIDIInDevice": {
        "description": "Hardware or virtual MIDI input → control or performance MIDI stream.",
        "widgets": {
            "device_id": "Selected MIDI input port.",
            "channel_filter": "MIDI channel 1–16 or all.",
            "mode": "control (CC automation) or performance (notes).",
            "record_arm": "Capture live input to cache during transport.",
        },
    },
    "MIDIOutDevice": {
        "description": "Forward MIDI stream or mirror a FLOAT as CC to hardware output.",
        "widgets": {
            "device_id": "Selected MIDI output port.",
            "channel": "MIDI channel 1–16.",
            "mode": "stream (forward MIDI) or cc_mirror (FLOAT → CC).",
            "cc_number": "CC number when mode is cc_mirror.",
        },
    },
    "OSCInLive": {
        "description": "Capture localhost OSC messages (/groovy/*) for widget tweaks and render.",
    },
    "MIDINoteGate": {
        "description": "Convert MIDI note on/off events into a 0/1 automation gate.",
        "widgets": {
            "note": "MIDI note number to track.",
            "channel": "MIDI channel 1–16.",
        },
    },
    "MultichannelNormalize": {
        "description": "EBU R128 / peak normalize multichannel audio without folding channels.",
        "widgets": {
            "target_lufs": "Integrated loudness target (default -23 LUFS for surround beds).",
            "target_peak_db": "Peak normalize target when mode is peak.",
            "mode": "lufs or peak.",
        },
    },
    "ModuleInlet": {
        "description": "Mark a subgraph input boundary when building reusable modules.",
        "inputs": {"signal": "External audio fed into the module."},
        "widgets": {"name": "Port label.", "socket_type": "Socket type label for export metadata."},
    },
    "ModuleOutlet": {
        "description": "Mark a subgraph output boundary when building reusable modules.",
        "inputs": {"signal": "Audio leaving the module."},
        "widgets": {"name": "Port label."},
    },
}


def _humanize(name: str) -> str:
    return re.sub(r"([a-z])([A-Z])", r"\1 \2", name).replace("_", " ").strip().lower()


def enrich_node_schema(node_type: str, schema: dict[str, Any]) -> dict[str, Any]:
    hints = NODE_HINTS.get(node_type, {})
    enriched = dict(schema)
    enriched["description"] = hints.get("description", f"{_humanize(node_type)} node.")
    enriched["inputs"] = [
        {
            **item,
            "description": hints.get("inputs", {}).get(item["name"])
            or f"{_humanize(item['name'])} ({item['type']} socket).",
        }
        for item in schema.get("inputs", [])
    ]
    enriched["outputs"] = [
        {
            **item,
            "description": hints.get("outputs", {}).get(item["name"])
            or f"{_humanize(item['name'])} ({item['type']} output).",
        }
        for item in schema.get("outputs", [])
    ]
    widget_hints = hints.get("widgets", {})
    enriched["widgets"] = [
        {
            **item,
            "description": widget_hints.get(item["name"])
            or f"Configure {_humanize(item['name'])} ({item['type']}).",
        }
        for item in schema.get("widgets", [])
    ]
    enriched["enriched"] = True
    return enriched
