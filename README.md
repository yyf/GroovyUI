# GroovyUI

[![ISMIR(LBD) 2026](https://img.shields.io/badge/ISMIR(LBD)-2026-111111?style=flat-square&labelColor=ff002b&color=111111)](https://ismir2026program.ismir.net/lbd_569.html#details)
[![YouTube](https://img.shields.io/badge/YouTube-111111?style=flat-square&logo=youtube&logoColor=ff0000)](https://www.youtube.com/@OneSystemics)

**Why GroovyUI?** Not a song button — additive AI audio you can patch, not a black box that finishes the take — local, trust, and transparency.

- **Use case:** first listen to what a model does on your material, then judge it against your spec.
- **Where:** quick evaluation between raw model repos and production DAWs. Explore here; arrange elsewhere.
- **Who:** people already comfortable with node-based tools (modular racks, Pure Data, Max/MSP).

## Contents

- [Demos](#demos)
- [YouTube](#youtube)
- [Status](#status)
- [OS compatibility](#os-compatibility)
- [Quick start](#quick-start)
- [FAQ](#faq)
  - [Why is the first run on a cold machine slow?](#why-is-the-first-run-on-a-cold-machine-slow)
  - [What does Contribution Mix mean?](#what-does-contribution-mix-mean)
  - [What does the Provenance view show?](#what-does-the-provenance-view-show)
- [License](#license)

## Demos

<p align="center">
  <img src="assets/media/groovy-demos-2x2-10x-1920.gif" alt="GroovyUI demos: Model Browser, Patch Generation, isolate-to-transcribe, prompt modular synth" width="960" />
</p>

<p align="center">
  <img src="assets/media/GroovyUI-interaction-design-4.gif" alt="GroovyUI interaction design: patch-bay canvas and workflow exploration" width="960" />
</p>

<p align="center">
  <img src="assets/media/creative-agent-1.gif" alt="GroovyUI creative agent: patch generation and creative tab exploration" width="960" />
</p>

<p align="center">
  <img src="assets/media/model-browser-spec-estimation.gif" alt="GroovyUI Model Browser: this machine versus model RAM and disk, in Search and Discover" width="960" />
</p>

<p align="center">
  <img src="assets/media/ab-stem-compare.gif" alt="GroovyUI stem A/B: Demucs versus Open-Unmix with Inspector pairwise metrics" width="960" />
</p>

<p align="center">
  <img src="assets/media/ab-lora-adapters.gif" alt="GroovyUI ACE-Step LoRA A/B: dual adapters on GenerateAudio with canvas compare" width="960" />
</p>

<p align="center">
  <img src="assets/media/contribution-mix.gif" alt="GroovyUI Contribution Mix: Human vs AI share in Compliance disclosure for your patch" width="960" />
</p>

<p align="center">
  <img src="assets/media/watermark-embed-detect.gif" alt="GroovyUI Watermark Embed and Detect: AudioSeal embed then detect on a speech patch" width="960" />
</p>

<p align="center">
  <img src="assets/media/basic-provenance-visualizer.gif" alt="GroovyUI Provenance visualizer: rendered audio hop chain in Compliance" width="960" />
</p>

<p align="center">
  <img src="assets/media/generate-video.gif" alt="GroovyUI Text to Video: LoadImage I2V into GenerateVideo with PreviewVideo and SaveGenerateLog" width="960" />
</p>

<p align="center">
  <img src="assets/media/text-to-midi.gif" alt="GroovyUI Text to MIDI: Prompt into GenerateMidi, PreviewMidi roll, SynthMidi DSP to SaveAudio" width="960" />
</p>

<p align="center">
  <img src="assets/media/moving-clouds.gif" alt="GroovyUI Moving Clouds: modular pulse resonators into a stereo granular cloud" width="960" />
</p>

<p align="center">
  <img src="assets/media/shepard-tone.gif" alt="GroovyUI Shepard Tone: Shepard–Risset endless rising pitch in a modular patch" width="960" />
</p>

<p align="center">
  <img src="assets/media/scan-processor.gif" alt="GroovyUI Rutt/Etra Scan Processor: LoadVideo luma to Z Push grayscale scan terrain with envelope-driven depth" width="960" />
</p>

---

### YouTube

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/c7WwFqbLL8g"><img src="https://img.youtube.com/vi/c7WwFqbLL8g/hqdefault.jpg" alt="Why GroovyUI?" width="440" /></a><br />
      <sub>Why GroovyUI?</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/ctMC1M0kDV4"><img src="https://img.youtube.com/vi/ctMC1M0kDV4/hqdefault.jpg" alt="GroovyUI — model browser and workflow suggestion" width="440" /></a><br />
      <sub>GroovyUI — model browser and workflow suggestion</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/jwZCArIzonQ"><img src="https://img.youtube.com/vi/jwZCArIzonQ/hqdefault.jpg" alt="GroovyUI — a patchbay for local AI audio exploration" width="440" /></a><br />
      <sub>GroovyUI — a patchbay for local AI audio exploration</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/EkHTXhkB1fE"><img src="https://img.youtube.com/vi/EkHTXhkB1fE/hqdefault.jpg" alt="GroovyUI — patch generation by LLM (Claude)" width="440" /></a><br />
      <sub>GroovyUI — patch generation by LLM (Claude)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/2zjhSprhKII"><img src="https://img.youtube.com/vi/2zjhSprhKII/hqdefault.jpg" alt="GroovyUI template — isolate to transcribe" width="440" /></a><br />
      <sub>GroovyUI template — isolate to transcribe</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/TEnSiojoloM"><img src="https://img.youtube.com/vi/TEnSiojoloM/hqdefault.jpg" alt="GroovyUI template — prompt modular synth" width="440" /></a><br />
      <sub>GroovyUI template — prompt modular synth</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/E7ptLyn-NQU"><img src="https://img.youtube.com/vi/E7ptLyn-NQU/hqdefault.jpg" alt="GroovyUI template — Text to Music (ACE-Step 1.5 SFT)" width="440" /></a><br />
      <sub>GroovyUI template — Text to Music (ACE-Step 1.5 SFT)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/ULDvJlNXRio"><img src="https://img.youtube.com/vi/ULDvJlNXRio/hqdefault.jpg" alt="GroovyUI template — TTS with emotion editing" width="440" /></a><br />
      <sub>GroovyUI template — TTS with emotion editing</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/VMxSQXCnYSs"><img src="https://img.youtube.com/vi/VMxSQXCnYSs/hqdefault.jpg" alt="GroovyUI template — A/B ASR models with WER/CER" width="440" /></a><br />
      <sub>GroovyUI template — A/B ASR models with WER/CER</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/fDPWM_DFRGY"><img src="https://img.youtube.com/vi/fDPWM_DFRGY/hqdefault.jpg" alt="GroovyUI template — Demucs vs Open-Unmix stem A/B" width="440" /></a><br />
      <sub>GroovyUI template — Demucs vs Open-Unmix stem A/B</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/KoK0AvcXFEE"><img src="https://img.youtube.com/vi/KoK0AvcXFEE/hqdefault.jpg" alt="GroovyUI template — A/B ACE-Step LoRA adapters with compliance disclosure" width="440" /></a><br />
      <sub>GroovyUI template — A/B ACE-Step LoRA adapters with compliance disclosure</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/NrLUUJQrS44"><img src="https://img.youtube.com/vi/NrLUUJQrS44/hqdefault.jpg" alt="GroovyUI — Contribution Mix disclosure for your patch" width="440" /></a><br />
      <sub>GroovyUI — Contribution Mix disclosure for your patch</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/NQrJ4lN9GVo"><img src="https://img.youtube.com/vi/NQrJ4lN9GVo/hqdefault.jpg" alt="GroovyUI template — Watermark Embed and Detect with AudioSeal" width="440" /></a><br />
      <sub>GroovyUI template — Watermark Embed and Detect with AudioSeal</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/k1AVkFr22wI"><img src="https://img.youtube.com/vi/k1AVkFr22wI/hqdefault.jpg" alt="GroovyUI — Provenance visualizer for your patch" width="440" /></a><br />
      <sub>GroovyUI — Provenance visualizer for your patch</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/-65IzOqKUU8"><img src="https://img.youtube.com/vi/-65IzOqKUU8/hqdefault.jpg" alt="GroovyUI template — video generation with LTX 2.3 Q4 (MLX Mac)" width="440" /></a><br />
      <sub>GroovyUI template — video generation with LTX 2.3 Q4 (MLX Mac)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/iNNX88ATRHU"><img src="https://img.youtube.com/vi/iNNX88ATRHU/hqdefault.jpg" alt="GroovyUI pack — Rescore Video" width="440" /></a><br />
      <sub>GroovyUI pack — Rescore Video</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/BrBK-5zJvhQ"><img src="https://img.youtube.com/vi/BrBK-5zJvhQ/hqdefault.jpg" alt="GroovyUI template — Text to MIDI" width="440" /></a><br />
      <sub>GroovyUI template — Text to MIDI</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/rxMo_S-di_0"><img src="https://img.youtube.com/vi/rxMo_S-di_0/hqdefault.jpg" alt="GroovyUI template — Moving Clouds" width="440" /></a><br />
      <sub>GroovyUI template — Moving Clouds</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://youtu.be/4anlG-2zRqo"><img src="https://img.youtube.com/vi/4anlG-2zRqo/hqdefault.jpg" alt="GroovyUI template — Shepard Tone (Shepard–Risset)" width="440" /></a><br />
      <sub>GroovyUI template — Shepard Tone (Shepard–Risset)</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://youtu.be/HauiX_LM7Qw"><img src="https://img.youtube.com/vi/HauiX_LM7Qw/hqdefault.jpg" alt="GroovyUI template — Rutt/Etra Scan Processor" width="440" /></a><br />
      <sub>GroovyUI template — Rutt/Etra Scan Processor</sub>
    </td>
  </tr>
</table>

---

## Status

Experimental. APIs and UI will change. Expect rough edges on clean machines and first model installs.

## OS compatibility

Use **Python 3.11 or 3.12** for the studio `.venv`. DeepFilterNet installs into a **Python 3.11 sidecar** via Model Browser (do not recreate `.venv` just for denoise). Keep Inference on **Real** for demos, and install models via **Cmd+K** / Model Browser when prompted. Some models need CUDA or other hardware; Mac CPU/MPS may be slow or unsupported depending on the backend.

**macOS (Apple Silicon) contract for Real / cold-machine work:**

```text
+--------------------------------+----------------------------------+
| OS                             | Status                           |
+--------------------------------+----------------------------------+
| macOS 15 Sequoia (arm64)       | Minimum supported                |
| macOS 26 Tahoe (arm64)         | Primary tested                   |
| macOS Intel                    | Unsupported for Real MLX         |
|                                | (lab / ticket only)              |
| Linux                          | Open                             |
| Windows                        | Open                             |
+--------------------------------+----------------------------------+
```

Contributors: see [CONTRIBUTING.md](CONTRIBUTING.md#cold-machine-gate-real-apple-silicon) for the Real cold-machine pytest gate. PR CI stays Linux + inference stub.

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/) and **Node 20+** on `PATH`.

```bash
./scripts/install.sh   # one-time
./scripts/dev.sh       # every session — API + studio + browser
```

Opens http://127.0.0.1:5173 (API on `:8188`). Ctrl+C stops both.

1. Settings → Inference → **Real** (Stub is for UI/CI only).
2. Pick a featured template (e.g. Hello Groovy or podcast denoise).
3. **Cmd+K** / **Ctrl+K** → install required models if prompted.
4. **Render** → play the cached preview.

If `./scripts/dev.sh` says port 8188 is in use, quit the leftover API (`lsof -nP -iTCP:8188 -sTCP:LISTEN`) and retry.

Optional extras: `./scripts/install.sh --inference` pulls the AI inference dependency group. Contributors: `just install` / `just test` / `just verify` / `just dev`, or:

```bash
uv run pytest tests/ -q && cd apps/studio && npm test && uv run groovy-verify
```

## FAQ

### Why is the first run on a cold machine slow?

`./scripts/install.sh` syncs Python + Studio deps, then **first model downloads** often take minutes and multi‑GB disk. Model licenses stay with the weights — see **Compliance**.

Also:

- **ffmpeg** on `PATH` for Video mux / PreviewVideo
- Install template models from Model Browser before the first real **Render**
- If the platform below (or CUDA where noted) is missing, use Settings → Inference → **Stub** for UI-only demos
- On failure, check ports `8188` / `5173`, disk space, Python **3.11+**, DeepFilterNet runtime install (sidecar), and `HF_TOKEN` in Compliance / Settings for gated weights
- Step on Apple Silicon needs `uv` on `PATH`; later runs reuse `.groovy/models/step-audio-editx/`

| Template | Model | Platform | First-run expectation |
| --- | --- | --- | --- |
| TTS with Emotion Editing | `kokoro-82m` (Apache-2.0) | any | Lightweight TTS via Cmd+K.<br>Mandarin needs `misaki[zh]` extras (pulled with the model). |
| TTS with Emotion Editing | `step-audio-editx` (Apache-2.0) | Apple Silicon | Bootstraps Python **3.13** sidecar (`uv` + `mlx-speech`).<br>Then ~**4 GB** MLX weights — often several minutes. |
| TTS with Emotion Editing | `step-audio-editx` (Apache-2.0) | CUDA Linux | Upstream Step + **vLLM** (~12 GB VRAM).<br>Not a Mac path. |
| ACE-Step 1.5 SFT | `ace-step-1.5-sft` (MIT) | CUDA | ~**6.3 GB** Diffusers 2B SFT pack; ~50 steps + CFG guidance. |
| ACE-Step 1.5 SFT | `ace-step-1.5-sft` (MIT) | CPU / Mac | Same download; float32 CPU inference is slow and memory-heavy. |
| ACE-Step LoRA A/B | `ace-step-1.5-2b-turbo` + `ace-step-cny-lora` (NC) | CUDA | Base ∥ LoRA via GenerateAudio `lora` / `lora_scale`; research LoRA — not commercial-safe. |
| ACE-Step Dual LoRA A/B | turbo + `ace-step-cny-lora` ∥ `ace-step-ambient-lora` | CUDA | Experimental: same prompt/seed, two adapters; A/B Previews. NC / community — not commercial-safe. |

### What does Contribution Mix mean?

Compliance → Contribution Mix is a **node-count** of each hop’s provenance class on the patch (passthrough/utility nodes excluded). Prompts, notes, and normalize count as human; `GenerateAudio` counts as AI. It is **not** an audio detection score or “how much of the waveform is synthetic.” Better weighting (audio lineage, duration, generative vs edit hops) is still an open question.

### What does the Provenance view show?

Compliance → Provenance appears after a render when cache / SaveAudio `provenance.json` lineage exists. It draws the **audio hop chain** source → output (branching DAGs when Mix merges paths), color-coded by contribution class, with a mix bar over those hops only. That bar can disagree with Contribution Mix, which also counts canvas nodes (prompts/notes) that never appear in the audio lineage. Click a hop for models and ids. This is not C2PA / Content Credentials unless you separately enable signing.

## License

[Apache License 2.0](LICENSE). Third-party models and weights keep their own SPDX licenses — the app license is not a grant to those weights.

Catalog requests from Studio (browser deep link, no GitHub token in the app): Model Browser → **File GitHub request**; Patch Generation → **Blueprint request** / **Node request**. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Release notes: GitHub Releases.
