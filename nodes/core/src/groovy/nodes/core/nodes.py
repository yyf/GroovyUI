from __future__ import annotations

import hashlib
import json
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from groovy.executor.ambisonics import AmbisonicBuffer
from groovy.executor.audio import AudioBuffer
from groovy.executor.audio_meta import (
    apply_file_probe,
    channel_layout_for_channels,
    channel_map_for_layout,
    inherit_format_meta,
    probe_audio_file,
)
from groovy.executor.authenticity import AuthenticityReport, verify_provenance_for_audio
from groovy.executor.sample_integrity import SampleCheckReport, verify_samples_for_audio
from groovy.executor.content_credentials import (
    build_content_credentials_manifest,
    process_content_credentials,
)
from groovy.executor.control import AutomationBuffer
from groovy.executor.media_io import (
    demux_audio_or_stereo_silence,
    mux_video_with_audio,
    probe_video_dimensions,
    probe_video_duration_seconds,
    read_audio_pcm,
    strip_audio_from_video,
    write_audio_ffmpeg,
    write_uses_ffmpeg,
)
from groovy.executor.midi import MidiBuffer
from groovy.executor.project_paths import resolve_project_media_path
from groovy.executor.provenance import build_lineage_graph
from groovy.executor.video import VideoClip
from groovy.node import GroovyNode, register_node, register_node_alias
from groovy.nodes.core.immersive import register_immersive
from groovy.nodes.core.live_io import register_live_io
from groovy.nodes.core.modular_io import register_modular_io
from scipy import signal


def register_all() -> None:
    """Import side-effect registers all core nodes."""
    from groovy.nodes.core.modular_synth import register_modular_synth

    from groovy.nodes.core.benchmark import Benchmark

    _ = (
        LoadAudio,
        LoadImage,
        LoadVideo,
        SplitVideo,
        SaveAudio,
        MuxVideo,
        PreviewImage,
        PreviewMidi,
        PreviewVideo,
        SynthMidi,
        SaveImage,
        SaveMidi,
        SaveVideo,
        SaveGenerateLog,
        Resample,
        Trim,
        Mix,
        Convolve,
        Pan,
        Normalize,
        PreviewAudio,
        Note,
        VerifyProvenance,
        VerifySamples,
        AuthenticitySummary,
        Prompt,
        BatchPrompt,
        LoadMIDI,
        ChannelConvert,
        ChannelMerge,
        ChannelSplit,
        Transcode,
        MultichannelNormalize,
        SignalGenerator,
        ControlCurve,
        MIDIToFloat,
        MIDINoteGate,
        AutomationApply,
        Float,
        FloatMath,
        FloatRoute,
        Granulate,
        Meter,
        Benchmark,
        SwitchImage,
    )
    register_immersive()
    register_modular_io()
    register_modular_synth()
    register_live_io()


@register_node
class SwitchImage(GroovyNode):
    """Select between two IMAGE inputs (e.g. LoadImage vs GenerateImage for I2V)."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("IMAGE",)
    OUTPUT_NAMES = ("image",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "a": ("IMAGE",),
                "b": ("IMAGE",),
                "select": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 1,
                        "description": "0 = inlet a (e.g. LoadImage), 1 = inlet b (e.g. GenerateImage).",
                    },
                ),
            },
        }

    def run(self, **kwargs):
        from groovy.executor.image import ImageClip

        if not self._ctx:
            raise RuntimeError("Node context not bound")
        a = kwargs.get("a")
        b = kwargs.get("b")
        select = int(kwargs.get("select", 0) or 0)
        chosen = b if select >= 1 else a
        if chosen is None:
            chosen = a if a is not None else b
        if chosen is None or not isinstance(chosen, ImageClip):
            raise ValueError("SwitchImage needs at least one IMAGE input (wire LoadImage / GenerateImage).")
        # Pass through the same clip handle (cache already holds pixels/path).
        return (chosen,)


# Legacy workflow / template type name.
register_node_alias("ImageSwitch", "SwitchImage")


@register_node
class LoadImage(GroovyNode):
    """Load a project-relative still image (PNG/JPEG/WebP/…) for GenerateVideo I2V."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_CLASS = "human_recorded"
    RETURN_TYPES = ("IMAGE",)
    OUTPUT_NAMES = ("image",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                # Empty = optional I2V not armed (wire can stay connected for T2V).
                "path": (
                    "STRING",
                    {
                        "default": "",
                        "description": (
                            "Optional project-relative image (e.g. assets/uploads/ref.png). "
                            "Leave empty until you want a reference still for I2V."
                        ),
                    },
                ),
            },
        }

    def run(self, **kwargs) -> tuple:
        from groovy.executor.image import ImageClip, is_image_path, probe_image_dimensions

        if not self._ctx:
            raise RuntimeError("Node context not bound")
        path = str(kwargs.get("path") or "").strip()
        # Empty path is intentional for optional I2V (e.g. text-to-video template):
        # emit a no-op IMAGE so the wire can stay connected without failing T2V.
        if not path:
            clip = ImageClip.create("", source_node_type="LoadImage")
            self._ctx.cache.write_image(clip)
            return (clip,)
        if not is_image_path(path):
            raise ValueError(
                f"LoadImage expects PNG/JPEG/WebP/BMP/GIF, got: {path}"
            )
        resolved, canonical_path = resolve_project_media_path(self._ctx.cache, path)
        if not resolved.is_file():
            raise FileNotFoundError(f"Image not found: {canonical_path}")
        dims = probe_image_dimensions(resolved)
        clip = ImageClip.create(
            canonical_path,
            source_node_type="LoadImage",
            width=dims[0] if dims else None,
            height=dims[1] if dims else None,
        )
        self._ctx.cache.write_image(clip)
        return (clip,)


@register_node
class LoadVideo(GroovyNode):
    """Load a project-relative video file (mp4/mov/…) into a VIDEO clip."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_CLASS = "human_recorded"
    RETURN_TYPES = ("VIDEO",)
    OUTPUT_NAMES = ("video",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "path": (
                    "STRING",
                    {
                        "default": "assets/samples/video480p.mov",
                        "description": "Project-relative video (mp4/mov/webm/mkv).",
                    },
                ),
            },
            "optional": {},
        }

    def run(self, **kwargs) -> tuple[VideoClip]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        path = str(kwargs.get("path") or "").strip()
        if not path:
            raise ValueError("LoadVideo needs a project-relative video path.")
        suffix = Path(path).suffix.lower()
        if suffix not in {".mp4", ".mov", ".webm", ".mkv", ".m4v"}:
            raise ValueError(f"LoadVideo expects mp4/mov/webm/mkv, got: {path}")
        resolved, canonical_path = resolve_project_media_path(self._ctx.cache, path)
        if not resolved.is_file():
            raise FileNotFoundError(f"Video not found: {canonical_path}")
        dims = probe_video_dimensions(resolved)
        clip = VideoClip.create(
            canonical_path,
            source_node_type="LoadVideo",
            source_video_path=canonical_path,
            width=dims[0] if dims else None,
            height=dims[1] if dims else None,
        )
        self._ctx.cache.write_video(clip)
        return (clip,)


@register_node
class SplitVideo(GroovyNode):
    """Split a VIDEO into a silent video stream and its original AUDIO track."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("VIDEO", "AUDIO")
    OUTPUT_NAMES = ("video", "audio")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"video": ("VIDEO",)},
            "optional": {},
        }

    @classmethod
    def describe(cls) -> dict:
        schema = super().describe()
        schema["outputs"] = [
            {"name": name, "type": typ} for name, typ in zip(cls.OUTPUT_NAMES, cls.RETURN_TYPES)
        ]
        return schema

    def run(self, **kwargs) -> tuple[VideoClip, AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        video_in = kwargs.get("video")
        if not isinstance(video_in, VideoClip):
            raise TypeError("SplitVideo needs VIDEO input (wire LoadVideo / GenerateVideo).")
        if not video_in.path:
            raise ValueError("SplitVideo needs a VIDEO clip with an on-disk path.")
        resolved = self._ctx.cache.resolve_project_path(video_in.path)
        if not resolved.is_file():
            raise FileNotFoundError(f"VIDEO clip missing on disk: {video_in.path}")

        silent = VideoClip.create(
            "",
            source_node_type="SplitVideo",
            source_video_path=video_in.source_video_path or video_in.path,
            width=video_in.width,
            height=video_in.height,
        )
        dest = self._ctx.cache.cache_dir / f"{silent.id}-silent.mp4"
        strip_audio_from_video(resolved, dest)
        dims = probe_video_dimensions(dest) or probe_video_dimensions(resolved)
        if dims:
            silent.width, silent.height = dims
        silent.path = str(dest.relative_to(self._ctx.cache.project_dir)).replace("\\", "/")
        self._ctx.cache.write_video(silent)

        # Video-only (-an) → stereo silence; broken ffmpeg / undecodable audio → hard fail.
        pcm, sample_rate = demux_audio_or_stereo_silence(resolved)

        audio = AudioBuffer.from_planar(pcm, sample_rate, source_node_type="SplitVideo")
        self._ctx.cache.write_audio(audio, pcm)
        return (silent, audio)


@register_node
class LoadAudio(GroovyNode):
    CATEGORY = "GroovyUI/Core"
    PROVENANCE_CLASS = "human_recorded"
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "path": ("STRING", {"default": "assets/samples/podcast_denoise_demo.wav"}),
            },
            "optional": {
                "start_frame": ("INT", {"default": 0}),
                "end_frame": ("INT", {"default": -1}),
                "audio_stream": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 31,
                        "description": (
                            "Audio stream index for multi-stream files "
                            "(OpenSTEM .stem.mp4 mix = 0)"
                        ),
                    },
                ),
            },
        }

    def run(self, **kwargs) -> tuple[AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        path = str(kwargs.get("path", ""))
        start_frame = int(kwargs.get("start_frame", 0))
        end_frame = int(kwargs.get("end_frame", -1))
        audio_stream = int(kwargs.get("audio_stream", 0))
        resolved, canonical_path = resolve_project_media_path(self._ctx.cache, path)

        try:
            pcm, sample_rate = read_audio_pcm(resolved, stream_index=audio_stream)
        except Exception as exc:
            raise RuntimeError(
                f"UNSUPPORTED_FORMAT: {canonical_path} — {exc}. "
                "Supported: WAV/FLAC/AIFF via libsndfile; "
                "MP4/M4A/AAC/MP3/OGG via ffmpeg."
            ) from exc

        start = max(0, start_frame)
        end = pcm.shape[1] if end_frame < 0 else min(pcm.shape[1], end_frame)
        pcm = pcm[:, start:end]

        probe = probe_audio_file(resolved)
        channel_count = pcm.shape[0]
        channel_layout = channel_layout_for_channels(channel_count)

        meta_extra: dict = {
            "source_path": canonical_path,
            "audio_stream": audio_stream,
        }
        sidecar = resolved.with_name(f"{resolved.stem}.provenance.json")
        if sidecar.exists():
            meta_extra["imported_provenance"] = json.loads(sidecar.read_text())

        # Multi-channel routing: for a loaded N-channel file, return N distinct AUDIO outputs
        # (one per channel). Each outlet preserves the original channel layout, but masks
        # all other channels to zeros so downstream nodes can independently process channels.
        if channel_count <= 1:
            buffer = AudioBuffer.from_planar(
                pcm,
                sample_rate,
                source_node_type="LoadAudio",
                channel_layout=channel_layout,
            )
            apply_file_probe(buffer, probe)
            self._ctx.cache.write_audio(buffer, pcm)
            if meta_extra:
                meta_path = self._ctx.cache.cache_dir / f"{buffer.id}.meta.json"
                meta = json.loads(meta_path.read_text())
                meta.update(meta_extra)
                meta_path.write_text(json.dumps(meta, indent=2))
            return (buffer,)

        buffers: list[AudioBuffer] = []
        for channel_index in range(channel_count):
            masked = np.zeros_like(pcm)
            masked[channel_index, :] = pcm[channel_index, :]

            buffer = AudioBuffer.from_planar(
                masked,
                sample_rate,
                source_node_type="LoadAudio",
                channel_layout=channel_layout,
            )
            apply_file_probe(buffer, probe)

            channel_meta = {**meta_extra, "channel_index": channel_index}
            self._ctx.cache.write_audio(buffer, masked)
            if channel_meta:
                meta_path = self._ctx.cache.cache_dir / f"{buffer.id}.meta.json"
                meta = json.loads(meta_path.read_text())
                meta.update(channel_meta)
                meta_path.write_text(json.dumps(meta, indent=2))

            buffers.append(buffer)

        return tuple(buffers)


@register_node
class SaveAudio(GroovyNode):
    RETURN_TYPES = ("STRING",)
    # Writes a timestamped file + provenance sidecar on every render; never cache.
    CACHEABLE = False
    BIT_DEPTH_SUBTYPES = {
        "16": "PCM_16",
        "24": "PCM_24",
        "32": "PCM_32",
        "float": "FLOAT",
    }

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "path": (
                    "STRING",
                    {
                        "default": "exports",
                        "description": "Folder under the project directory (e.g. exports/podcast)",
                    },
                ),
                "filename": (
                    "STRING",
                    {
                        "default": "output.wav",
                        "description": (
                            "Base file name; its extension follows Format and a UTC timestamp "
                            "is appended when written"
                        ),
                    },
                ),
                "format": ("STRING", {"default": "wav"}),
                "bit_depth": ("STRING", {"default": "float"}),
            },
        }

    @staticmethod
    def _resolve_output_relative(path: str, filename: str) -> str:
        folder = (path or "").strip().strip("/")
        name = (filename or "").strip().lstrip("/")
        if not name:
            name = "output.wav"
        # Legacy workflows stored the full relative path in filename only.
        if "/" in name and (not folder or folder == "exports"):
            return name
        if folder:
            return f"{folder}/{name}"
        return name

    @staticmethod
    def _timestamped_relative(relative: str, now: datetime | None = None) -> str:
        instant = now or datetime.now(UTC)
        stamp = (
            instant.strftime("%Y%m%dT%H%M%S")
            + f"{instant.microsecond // 1000:03d}Z"
        )
        path = Path(relative)
        return str(path.with_name(f"{path.stem}-{stamp}{path.suffix}"))

    @staticmethod
    def _with_format_extension(relative: str, format: str) -> str:
        extension = format.strip().lower()
        if not extension:
            raise ValueError("Audio format cannot be empty.")
        return str(Path(relative).with_suffix(f".{extension}"))

    @classmethod
    def _subtype_for(cls, format: str, bit_depth: str) -> str:
        fmt = format.strip().upper()
        depth = bit_depth.strip().lower()
        subtype = cls.BIT_DEPTH_SUBTYPES.get(depth)
        if subtype is None:
            choices = ", ".join(cls.BIT_DEPTH_SUBTYPES)
            raise ValueError(f"Unsupported bit depth: {bit_depth}. Choose one of: {choices}.")
        if not sf.check_format(fmt, subtype):
            raise ValueError(f"{format.upper()} does not support {bit_depth}-bit audio.")
        return subtype

    def run(
        self,
        audio: AudioBuffer | None = None,
        path: str = "exports",
        filename: str = "output.wav",
        format: str = "wav",
        bit_depth: str = "float",
        **kwargs,
    ) -> tuple[str]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        audio_in = kwargs["audio"] if "audio" in kwargs else audio
        if not isinstance(audio_in, AudioBuffer):
            raise TypeError(
                "SaveAudio needs AUDIO input — wire LoadAudio/Denoise/etc., "
                "not PreviewAudio text (wire PreviewAudio.audio or the original LoadAudio instead)"
            )
        folder = str(kwargs.get("path", path))
        name = str(kwargs.get("filename", filename))
        fmt = str(kwargs.get("format", format))
        depth = str(kwargs.get("bit_depth", bit_depth))
        relative = self._resolve_output_relative(folder, name)
        relative = self._with_format_extension(relative, fmt)
        relative = self._timestamped_relative(relative)
        out_path = self._ctx.cache.resolve_project_path(relative)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        token = uuid.uuid4().hex
        unsigned_path = out_path.with_name(
            f".{out_path.stem}-{token}.unsigned{out_path.suffix}"
        )
        signed_path = out_path.with_name(
            f".{out_path.stem}-{token}.signed{out_path.suffix}"
        )
        sidecar_path = out_path.with_name(f"{out_path.stem}.provenance.json")

        _, pcm = self._ctx.cache.load_audio(audio_in.id)
        interleaved = pcm.T
        fmt_lower = fmt.strip().lower()
        if write_uses_ffmpeg(fmt_lower):
            write_audio_ffmpeg(
                unsigned_path,
                pcm,
                audio_in.sample_rate,
                format_name=fmt_lower,
            )
        else:
            subtype = self._subtype_for(fmt, depth)
            sf.write(
                unsigned_path,
                interleaved,
                audio_in.sample_rate,
                format=fmt.upper(),
                subtype=subtype,
            )
        # A successful SaveAudio render always produces the paired provenance
        # artifact. Missing provenance or a failed sidecar write must fail the
        # node instead of silently leaving an incomplete handoff.
        try:
            provenance = self._ctx.cache.read_provenance(audio_in.id)
            if not provenance:
                raise FileNotFoundError(
                    f"No provenance for cache entry: {audio_in.id}"
                )
            portable_provenance = {
                **provenance,
                "lineage": build_lineage_graph(self._ctx.cache, audio_in.id),
            }
            groovy_version = str(
                provenance.get("origin", {}).get("groovy_version") or "unknown"
            )
            manifest = build_content_credentials_manifest(
                portable_provenance,
                title=out_path.name,
                claim_generator=f"GroovyUI/{groovy_version}",
            )
            credentials = process_content_credentials(
                signer=self._ctx.content_credential_signer,
                mode=self._ctx.content_credentials_mode,
                source=unsigned_path,
                destination=signed_path,
                manifest=manifest,
            )
            signed_path.replace(out_path)
            self._ctx.cache.export_provenance_sidecar(
                audio_in.id,
                out_path,
                content_credentials=credentials.to_dict(),
            )
        except Exception as exc:
            unsigned_path.unlink(missing_ok=True)
            signed_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)
            sidecar_path.unlink(missing_ok=True)
            sidecar_path.with_suffix(f"{sidecar_path.suffix}.tmp").unlink(
                missing_ok=True
            )
            raise RuntimeError(
                f"SaveAudio could not write provenance sidecar or publish "
                f"complete export for {relative}: {exc}"
            ) from exc
        return (str(out_path),)


@register_node
class MuxVideo(GroovyNode):
    """Mux a source VIDEO (or path) with generated AUDIO into a playable VIDEO clip (mp4)."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_CLASS = "ai_generated"
    RETURN_TYPES = ("VIDEO",)
    OUTPUT_NAMES = ("video",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",),
            },
            "optional": {
                "video": ("VIDEO",),
                "path": (
                    "STRING",
                    {
                        "default": "assets/samples/video480p.mov",
                        "description": (
                            "Project-relative source video when the video inlet is unwired "
                            "(video stream is copied; audio is replaced)."
                        ),
                    },
                ),
            },
        }

    def run(self, **kwargs) -> tuple[VideoClip]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        audio_in = kwargs.get("audio")
        if not isinstance(audio_in, AudioBuffer):
            raise TypeError("MuxVideo needs AUDIO input (e.g. from GenerateAudio / Video2Audio).")
        video_in = kwargs.get("video")
        path = str(kwargs.get("path") or "").strip()
        if isinstance(video_in, VideoClip) and video_in.path:
            resolved = self._ctx.cache.resolve_project_path(video_in.path)
            if not resolved.is_file():
                raise FileNotFoundError(f"VIDEO clip missing on disk: {video_in.path}")
            canonical = video_in.source_video_path or video_in.path
        elif path:
            resolved, canonical = resolve_project_media_path(self._ctx.cache, path)
        else:
            raise ValueError(
                "MuxVideo needs a VIDEO inlet (e.g. SplitVideo silent out) or a source path."
            )
        _, pcm = self._ctx.cache.load_audio(audio_in.id)
        clip = VideoClip.create(
            "",
            source_node_type="MuxVideo",
            source_video_path=canonical,
        )
        dest = self._ctx.cache.cache_dir / f"{clip.id}.mp4"
        mux_video_with_audio(resolved, pcm, audio_in.sample_rate, dest)
        dims = probe_video_dimensions(dest) or probe_video_dimensions(resolved)
        if dims:
            clip.width, clip.height = dims
        rel = str(dest.relative_to(self._ctx.cache.project_dir)).replace("\\", "/")
        clip.path = rel
        self._ctx.cache.write_video(clip)
        return (clip,)


@register_node
class PreviewImage(GroovyNode):
    """Terminal still-image audition sink — wire an IMAGE clip (LoadImage / GenerateImage)."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("IMAGE",)
    OUTPUT_NAMES = ("image",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"image": ("IMAGE",)},
            "optional": {
                # Studio canvas chrome only — ignored at render; aspect locked to source still.
                "preview_width": (
                    "INT",
                    {
                        "default": 240,
                        "min": 120,
                        "max": 960,
                        "description": "On-canvas preview width (px). Height follows source aspect.",
                    },
                ),
                "preview_height": (
                    "INT",
                    {
                        "default": 240,
                        "min": 68,
                        "max": 720,
                        "description": "On-canvas preview height (px). Width follows source aspect.",
                    },
                ),
            },
        }

    def run(self, **kwargs):
        from groovy.executor.image import ImageClip

        _ = kwargs.get("preview_width")
        _ = kwargs.get("preview_height")
        image_in = kwargs.get("image")
        if not isinstance(image_in, ImageClip):
            raise TypeError("PreviewImage needs IMAGE input (wire LoadImage / GenerateImage).")
        return (image_in,)


@register_node
class PreviewMidi(GroovyNode):
    """Terminal MIDI audition sink — wire MIDI; studio transport shows the piano roll."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("MIDI",)
    OUTPUT_NAMES = ("midi",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"midi": ("MIDI",)},
            "optional": {},
        }

    def run(self, **kwargs):
        from groovy.executor.midi import MidiBuffer

        midi_in = kwargs.get("midi")
        if not isinstance(midi_in, MidiBuffer):
            raise TypeError("PreviewMidi needs MIDI input (wire GenerateMidi / LoadMIDI / AudioToMIDI).")
        return (midi_in,)


@register_node
class SynthMidi(GroovyNode):
    """Offline MIDI → AUDIO via pretty_midi.synthesize (same path as PreviewMidi audition)."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "EXPORTABLE"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    DURATION_LOCKED = True
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("AUDIO",)
    OUTPUT_NAMES = ("audio",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"midi": ("MIDI",)},
            "optional": {
                "sample_rate": (
                    "INT",
                    {
                        "default": 48000,
                        "min": 8000,
                        "max": 192000,
                        "description": "Output sample rate for pretty_midi synthesize (Hz).",
                    },
                ),
            },
        }

    def run(self, **kwargs) -> tuple[AudioBuffer]:
        from groovy.executor.midi_synth import synthesize_midi_pcm

        if not self._ctx:
            raise RuntimeError("Node context not bound")
        midi_in = kwargs.get("midi")
        if not isinstance(midi_in, MidiBuffer):
            raise TypeError("SynthMidi needs MIDI input (wire GenerateMidi / LoadMIDI / PreviewMidi).")
        sample_rate = int(kwargs.get("sample_rate", 48000) or 48000)
        mid_path = self._ctx.cache.cache_dir / f"{midi_in.id}.mid"
        if midi_in.path and Path(midi_in.path).is_file():
            mid_path = Path(midi_in.path)
        pcm = synthesize_midi_pcm(midi_in, sample_rate=sample_rate, mid_path=mid_path)
        buffer = AudioBuffer.from_planar(pcm, sample_rate, source_node_type="SynthMidi")
        self._ctx.cache.write_audio(buffer, pcm)
        return (buffer,)


@register_node
class PreviewVideo(GroovyNode):
    """Terminal video audition sink — wire a VIDEO clip (e.g. from MuxVideo)."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("VIDEO",)
    OUTPUT_NAMES = ("video",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"video": ("VIDEO",)},
            "optional": {
                # Studio canvas chrome only — ignored at render; aspect locked to source video.
                "preview_width": (
                    "INT",
                    {
                        "default": 240,
                        "min": 120,
                        "max": 960,
                        "description": "On-canvas preview width (px). Height follows source aspect.",
                    },
                ),
                "preview_height": (
                    "INT",
                    {
                        "default": 135,
                        "min": 68,
                        "max": 720,
                        "description": "On-canvas preview height (px). Width follows source aspect.",
                    },
                ),
            },
        }

    def run(self, **kwargs) -> tuple[VideoClip]:
        _ = kwargs.get("preview_width")
        _ = kwargs.get("preview_height")
        video_in = kwargs.get("video")
        if not isinstance(video_in, VideoClip):
            raise TypeError("PreviewVideo needs VIDEO input (wire MuxVideo).")
        return (video_in,)


@register_node
class SaveMidi(GroovyNode):
    """Copy a MIDI clip (SMF) into the project exports folder."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = False
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("STRING",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"midi": ("MIDI",)},
            "optional": {
                "path": (
                    "STRING",
                    {
                        "default": "exports",
                        "description": "Folder under the project directory (e.g. exports/midi)",
                    },
                ),
                "filename": (
                    "STRING",
                    {
                        "default": "output.mid",
                        "description": "Base file name; a UTC timestamp is appended when written",
                    },
                ),
            },
        }

    @staticmethod
    def _resolve_output_relative(path: str, filename: str) -> str:
        folder = (path or "").strip().strip("/")
        name = (filename or "").strip().lstrip("/")
        if not name:
            name = "output.mid"
        if "/" in name and (not folder or folder == "exports"):
            return name
        if folder:
            return f"{folder}/{name}"
        return name

    @staticmethod
    def _timestamped_relative(relative: str, now: datetime | None = None) -> str:
        instant = now or datetime.now(UTC)
        stamp = instant.strftime("%Y%m%dT%H%M%S") + f"{instant.microsecond // 1000:03d}Z"
        path = Path(relative)
        return str(path.with_name(f"{path.stem}-{stamp}{path.suffix or '.mid'}"))

    def run(self, **kwargs) -> tuple[str]:
        from groovy.executor.midi import MidiBuffer

        if not self._ctx:
            raise RuntimeError("Node context not bound")
        midi_in = kwargs.get("midi")
        if not isinstance(midi_in, MidiBuffer):
            raise TypeError("SaveMidi needs MIDI input (wire GenerateMidi / LoadMIDI / PreviewMidi).")
        folder = str(kwargs.get("path", "exports"))
        name = str(kwargs.get("filename", "output.mid"))
        relative = self._resolve_output_relative(folder, name)
        if not Path(relative).suffix:
            relative = f"{relative}.mid"
        relative = self._timestamped_relative(relative)
        relative = relative.replace("\\", "/")
        src = self._ctx.cache.cache_dir / f"{midi_in.id}.mid"
        if not src.is_file():
            raise FileNotFoundError(f"MIDI clip missing on disk: {midi_in.id}")
        out_path = self._ctx.cache.resolve_project_path(relative)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        sidecar_path = out_path.with_name(f"{out_path.stem}.provenance.json")
        try:
            shutil.copy2(src, out_path)
            digest = hashlib.sha256()
            with out_path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            parent = self._ctx.cache.read_provenance(midi_in.id)
            record: dict = {
                "schema_version": "1.1.0",
                "midi_id": midi_in.id,
                "content_hash": f"sha256:{digest.hexdigest()}",
                "created_at": datetime.now(UTC).isoformat(),
                "contribution": {
                    "class": "human_edited",
                    "disclosure_label": "Contains human-edited / exported MIDI",
                },
                "artifact": {
                    "filename": out_path.name,
                    "media_type": "audio/midi",
                    "path": relative,
                    "format": "smf",
                    "midi_kind": midi_in.midi_kind,
                    "duration_sec": midi_in.frame_count / max(midi_in.sample_rate, 1),
                },
                "node": {"node_type": "SaveMidi"},
                "models": list((parent or {}).get("models") or []),
                "parents": (
                    [
                        {
                            "cache_id": midi_in.id,
                            "node_type": midi_in.source_node_type,
                            "content_hash": (parent or {}).get("content_hash"),
                        }
                    ]
                    if parent
                    else []
                ),
            }
            sidecar_path.write_text(json.dumps(record, indent=2) + "\n")
        except Exception as exc:
            out_path.unlink(missing_ok=True)
            sidecar_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"SaveMidi could not write MIDI or provenance sidecar for {relative}: {exc}"
            ) from exc
        return (relative,)


@register_node
class SaveImage(GroovyNode):
    """Copy an IMAGE clip into the project exports folder."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = False
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("STRING",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"image": ("IMAGE",)},
            "optional": {
                "path": (
                    "STRING",
                    {
                        "default": "exports",
                        "description": "Folder under the project directory (e.g. exports/stills)",
                    },
                ),
                "filename": (
                    "STRING",
                    {
                        "default": "output.png",
                        "description": "Base file name; a UTC timestamp is appended when written",
                    },
                ),
            },
        }

    @staticmethod
    def _resolve_output_relative(path: str, filename: str) -> str:
        folder = (path or "").strip().strip("/")
        name = (filename or "").strip().lstrip("/")
        if not name:
            name = "output.png"
        if "/" in name and (not folder or folder == "exports"):
            return name
        if folder:
            return f"{folder}/{name}"
        return name

    @staticmethod
    def _timestamped_relative(relative: str, now: datetime | None = None) -> str:
        instant = now or datetime.now(UTC)
        stamp = instant.strftime("%Y%m%dT%H%M%S") + f"{instant.microsecond // 1000:03d}Z"
        path = Path(relative)
        return str(path.with_name(f"{path.stem}-{stamp}{path.suffix or '.png'}"))

    def run(self, **kwargs) -> tuple[str]:
        from groovy.executor.image import ImageClip

        if not self._ctx:
            raise RuntimeError("Node context not bound")
        image_in = kwargs.get("image")
        if not isinstance(image_in, ImageClip):
            raise TypeError("SaveImage needs IMAGE input (wire LoadImage / GenerateImage / PreviewImage).")
        if not str(getattr(image_in, "path", "") or "").strip():
            raise ValueError("SaveImage needs a concrete IMAGE file path (empty LoadImage is not exportable).")
        folder = str(kwargs.get("path", "exports"))
        name = str(kwargs.get("filename", "output.png"))
        relative = self._resolve_output_relative(folder, name)
        if not Path(relative).suffix:
            relative = f"{relative}.png"
        relative = self._timestamped_relative(relative)
        relative = relative.replace("\\", "/")
        src = self._ctx.cache.resolve_project_path(image_in.path)
        if not src.is_file():
            raise FileNotFoundError(f"IMAGE clip missing on disk: {image_in.path}")
        out_path = self._ctx.cache.resolve_project_path(relative)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        sidecar_path = out_path.with_name(f"{out_path.stem}.provenance.json")
        suffix = out_path.suffix.lower()
        media_type = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".bmp": "image/bmp",
        }.get(suffix, f"image/{suffix.lstrip('.') or 'png'}")
        try:
            shutil.copy2(src, out_path)
            digest = hashlib.sha256()
            with out_path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            parent = self._ctx.cache.read_provenance(image_in.id)
            record: dict = {
                "schema_version": "1.1.0",
                "image_id": image_in.id,
                "content_hash": f"sha256:{digest.hexdigest()}",
                "created_at": datetime.now(UTC).isoformat(),
                "contribution": {
                    "class": "human_edited",
                    "disclosure_label": "Contains human-edited / exported still",
                },
                "artifact": {
                    "filename": out_path.name,
                    "media_type": media_type,
                    "path": relative,
                    "width": image_in.width,
                    "height": image_in.height,
                },
                "node": {"node_type": "SaveImage"},
                "models": list((parent or {}).get("models") or []),
                "parents": (
                    [
                        {
                            "cache_id": image_in.id,
                            "node_type": image_in.source_node_type,
                            "content_hash": (parent or {}).get("content_hash"),
                        }
                    ]
                    if parent
                    else []
                ),
            }
            sidecar_path.write_text(json.dumps(record, indent=2) + "\n")
        except Exception as exc:
            out_path.unlink(missing_ok=True)
            sidecar_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"SaveImage could not write image or provenance sidecar for {relative}: {exc}"
            ) from exc
        return (relative,)


@register_node
class SaveVideo(GroovyNode):
    """Copy a VIDEO clip into the project exports folder."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = False
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("STRING", "PING")
    OUTPUT_NAMES = ("path", "done")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"video": ("VIDEO",)},
            "optional": {
                "path": (
                    "STRING",
                    {
                        "default": "exports",
                        "description": "Folder under the project directory (e.g. exports/video)",
                    },
                ),
                "filename": (
                    "STRING",
                    {
                        "default": "output.mp4",
                        "description": "Base file name; a UTC timestamp is appended when written",
                    },
                ),
            },
        }

    @classmethod
    def describe(cls) -> dict:
        schema = super().describe()
        schema["outputs"] = [
            {"name": name, "type": typ} for name, typ in zip(cls.OUTPUT_NAMES, cls.RETURN_TYPES)
        ]
        return schema

    @staticmethod
    def _resolve_output_relative(path: str, filename: str) -> str:
        folder = (path or "").strip().strip("/")
        name = (filename or "").strip().lstrip("/")
        if not name:
            name = "output.mp4"
        if "/" in name and (not folder or folder == "exports"):
            return name
        if folder:
            return f"{folder}/{name}"
        return name

    @staticmethod
    def _timestamped_relative(relative: str, now: datetime | None = None) -> str:
        instant = now or datetime.now(UTC)
        stamp = instant.strftime("%Y%m%dT%H%M%S") + f"{instant.microsecond // 1000:03d}Z"
        path = Path(relative)
        return str(path.with_name(f"{path.stem}-{stamp}{path.suffix or '.mp4'}"))

    def run(self, **kwargs) -> tuple:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        from groovy.executor.ping import PingEvent

        video_in = kwargs.get("video")
        if not isinstance(video_in, VideoClip):
            raise TypeError("SaveVideo needs VIDEO input (wire MuxVideo / PreviewVideo).")
        folder = str(kwargs.get("path", "exports"))
        name = str(kwargs.get("filename", "output.mp4"))
        relative = self._resolve_output_relative(folder, name)
        if not Path(relative).suffix:
            relative = f"{relative}.mp4"
        relative = self._timestamped_relative(relative)
        relative = relative.replace("\\", "/")
        src = self._ctx.cache.resolve_project_path(video_in.path)
        if not src.is_file():
            raise FileNotFoundError(f"VIDEO clip missing on disk: {video_in.path}")
        out_path = self._ctx.cache.resolve_project_path(relative)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        sidecar_path = out_path.with_name(f"{out_path.stem}.provenance.json")
        # Mirror SaveAudio: copy the artifact, then fail closed if lineage/disclosure
        # rollup cannot be written (no thin human_edited-only sidecar).
        try:
            shutil.copy2(src, out_path)
            provenance = self._ctx.cache.read_provenance(video_in.id)
            if not provenance:
                raise FileNotFoundError(
                    f"No provenance for cache entry: {video_in.id}"
                )
            self._ctx.cache.export_video_provenance_sidecar(
                video_in.id,
                out_path,
                video_meta={
                    "path": relative,
                    "source_video_path": video_in.source_video_path,
                    "width": video_in.width,
                    "height": video_in.height,
                },
            )
        except Exception as exc:
            out_path.unlink(missing_ok=True)
            sidecar_path.unlink(missing_ok=True)
            sidecar_path.with_suffix(f"{sidecar_path.suffix}.tmp").unlink(
                missing_ok=True
            )
            raise RuntimeError(
                f"SaveVideo could not write video or provenance sidecar for {relative}: {exc}"
            ) from exc
        # path for studio reveal; done PING advances BatchPrompt between offline renders.
        return (relative, PingEvent(fired=True, message=relative))


@register_node
class SaveGenerateLog(GroovyNode):
    """Write a GenerateVideo / GenerateImage / GenerateMidi GENERATE_LOG report to exports (JSON)."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = False
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("STRING",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"log": ("GENERATE_LOG",)},
            "optional": {
                "path": (
                    "STRING",
                    {
                        "default": "exports",
                        "description": "Folder under the project directory (e.g. exports/logs)",
                    },
                ),
                "filename": (
                    "STRING",
                    {
                        "default": "generate-video-log.json",
                        "description": "Base file name; a UTC timestamp is appended when written",
                    },
                ),
            },
        }

    @staticmethod
    def _resolve_output_relative(path: str, filename: str) -> str:
        folder = (path or "").strip().strip("/")
        name = (filename or "").strip().lstrip("/")
        if not name:
            name = "generate-video-log.json"
        if "/" in name and (not folder or folder == "exports"):
            return name
        if folder:
            return f"{folder}/{name}"
        return name

    @staticmethod
    def _timestamped_relative(relative: str, now: datetime | None = None) -> str:
        instant = now or datetime.now(UTC)
        stamp = instant.strftime("%Y%m%dT%H%M%S") + f"{instant.microsecond // 1000:03d}Z"
        path = Path(relative)
        suffix = path.suffix or ".json"
        return str(path.with_name(f"{path.stem}-{stamp}{suffix}"))

    def run(self, **kwargs) -> tuple[str]:
        from groovy.executor.generate_log import GenerateLogReport

        if not self._ctx:
            raise RuntimeError("Node context not bound")
        log_in = kwargs.get("log")
        if not isinstance(log_in, GenerateLogReport):
            raise TypeError(
                "SaveGenerateLog needs GENERATE_LOG input "
                "(wire GenerateVideo.log / GenerateImage.log / GenerateMidi.log)."
            )
        folder = str(kwargs.get("path", "exports"))
        name = str(kwargs.get("filename", "generate-video-log.json"))
        relative = self._resolve_output_relative(folder, name)
        if not Path(relative).suffix:
            relative = f"{relative}.json"
        # Capture BatchPrompt take id from widget name before UTC stamp
        # (e.g. rescore-cyberpunk-log-p03.json → p03).
        batch_match = re.search(r"-p(\d+)\b", Path(name).stem, flags=re.IGNORECASE)
        relative = self._timestamped_relative(relative).replace("\\", "/")
        out_path = self._ctx.cache.resolve_project_path(relative)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        export_meta: dict[str, Any] = {
            "path": relative,
            "node_type": "SaveGenerateLog",
            "filename_widget": name,
        }
        if batch_match:
            take = f"p{int(batch_match.group(1)):02d}"
            export_meta["batch_prompt_index"] = int(batch_match.group(1))
            export_meta["batch_take_id"] = take
        payload = {
            **log_in.record,
            "exported_at": datetime.now(UTC).isoformat(),
            "generate_log_id": log_in.id,
            "export": export_meta,
        }
        out_path.write_text(json.dumps(payload, indent=2) + "\n")
        return (relative,)


@register_node
class Resample(GroovyNode):
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "target_sample_rate": ("INT", {"default": 48000, "min": 8000, "max": 192000}),
                "quality": ("STRING", {"default": "good"}),
            },
        }

    def run(
        self, audio: AudioBuffer, target_sample_rate: int = 48000, quality: str = "good", **kwargs
    ) -> tuple[AudioBuffer]:
        target_sample_rate = int(kwargs.get("target_sample_rate", target_sample_rate))
        _, pcm = self._ctx.cache.load_audio(audio.id)
        if audio.sample_rate == target_sample_rate:
            return (audio,)

        ratio = target_sample_rate / audio.sample_rate
        new_length = int(round(pcm.shape[1] * ratio))
        resampled = signal.resample(pcm, new_length, axis=1)

        buffer = AudioBuffer.from_planar(
            resampled,
            target_sample_rate,
            source_node_type="Resample",
            channel_layout=audio.channel_layout,
        )
        inherit_format_meta(buffer, audio)
        self._ctx.cache.write_audio(buffer, resampled)
        return (buffer,)


@register_node
class Trim(GroovyNode):
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "start_frame": ("INT", {"default": 0, "min": 0}),
                "end_frame": ("INT", {"default": -1}),
            },
        }

    def run(
        self, audio: AudioBuffer, start_frame: int = 0, end_frame: int = -1, **kwargs
    ) -> tuple[AudioBuffer]:
        start_frame = int(kwargs.get("start_frame", start_frame))
        end_frame = int(kwargs.get("end_frame", end_frame))
        _, pcm = self._ctx.cache.load_audio(audio.id)
        start = max(0, start_frame)
        end = pcm.shape[1] if end_frame < 0 else min(pcm.shape[1], end_frame)
        trimmed = pcm[:, start:end]
        buffer = AudioBuffer.from_planar(
            trimmed,
            audio.sample_rate,
            source_node_type="Trim",
            channel_layout=audio.channel_layout,
        )
        inherit_format_meta(buffer, audio)
        self._ctx.cache.write_audio(buffer, trimmed)
        return (buffer,)


@register_node
class Mix(GroovyNode):
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"a": ("AUDIO",), "b": ("AUDIO",)},
            "optional": {
                "gain_a": ("FLOAT", {"default": 1.0}),
                "gain_b": ("FLOAT", {"default": 1.0}),
            },
        }

    def run(
        self,
        a: AudioBuffer,
        b: AudioBuffer,
        gain_a: float = 1.0,
        gain_b: float = 1.0,
        **kwargs,
    ) -> tuple[AudioBuffer]:
        gain_a = float(kwargs.get("gain_a", gain_a))
        gain_b = float(kwargs.get("gain_b", gain_b))
        _, pcm_a = self._ctx.cache.load_audio(a.id)
        _, pcm_b = self._ctx.cache.load_audio(b.id)
        if a.sample_rate != b.sample_rate:
            raise ValueError("Sample rate mismatch — insert Resample node")
        if a.channels != b.channels:
            raise ValueError("Channel layout mismatch — insert ChannelConvert node")

        max_frames = max(pcm_a.shape[1], pcm_b.shape[1])
        if pcm_a.shape[1] < max_frames:
            pcm_a = np.pad(pcm_a, ((0, 0), (0, max_frames - pcm_a.shape[1])))
        if pcm_b.shape[1] < max_frames:
            pcm_b = np.pad(pcm_b, ((0, 0), (0, max_frames - pcm_b.shape[1])))

        mixed = pcm_a * gain_a + pcm_b * gain_b
        buffer = AudioBuffer.from_planar(
            mixed,
            a.sample_rate,
            source_node_type="Mix",
            channel_layout=a.channel_layout,
        )
        self._ctx.cache.write_audio(buffer, mixed)
        return (buffer,)


def _normalize_ir(ir: np.ndarray, mode: str) -> np.ndarray:
    mode = str(mode or "peak").strip().lower()
    if mode in {"", "none", "off"}:
        return ir
    peak = float(np.max(np.abs(ir))) if ir.size else 0.0
    if mode == "peak":
        if peak <= 1e-12:
            return ir
        return ir / peak
    if mode == "energy":
        energy = float(np.sqrt(np.sum(np.square(ir, dtype=np.float64))))
        if energy <= 1e-12:
            return ir
        return ir / energy
    raise ValueError("normalize_ir must be none, peak, or energy")


@register_node
class Convolve(GroovyNode):
    """Basic FIR / impulse-response convolver.

    Convolves ``audio`` with an IR buffer. A mono IR is applied to every channel;
    matching channel counts convolve pairwise. Output includes the FIR tail
    (``len(audio) + len(IR) - 1`` frames) unless ``wet`` is 0.
    """

    CATEGORY = "GroovyUI/Core"
    DURATION_LOCKED = False
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",), "ir": ("AUDIO",)},
            "optional": {
                "wet": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0}),
                "ir_gain": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 8.0}),
                "normalize_ir": (
                    "STRING",
                    {"default": "peak", "choices": ["peak", "energy", "none"]},
                ),
            },
        }

    def run(
        self,
        audio: AudioBuffer,
        ir: AudioBuffer,
        wet: float = 1.0,
        ir_gain: float = 1.0,
        normalize_ir: str = "peak",
        **kwargs,
    ) -> tuple[AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        wet = float(np.clip(kwargs.get("wet", wet), 0.0, 1.0))
        ir_gain = float(kwargs.get("ir_gain", ir_gain))
        normalize_ir = str(kwargs.get("normalize_ir", normalize_ir))
        _, pcm = self._ctx.cache.load_audio(audio.id)
        _, ir_pcm = self._ctx.cache.load_audio(ir.id)
        if audio.sample_rate != ir.sample_rate:
            raise ValueError("Sample rate mismatch — insert Resample node on the IR")
        if pcm.shape[1] <= 0 or ir_pcm.shape[1] <= 0:
            raise ValueError("Convolve needs a non-empty audio buffer and IR")
        ir_channels = int(ir_pcm.shape[0])
        audio_channels = int(pcm.shape[0])
        if ir_channels not in {1, audio_channels}:
            raise ValueError("IR channel count must be 1 or match the audio layout")

        if wet <= 0.0:
            dry = np.array(pcm, dtype=np.float32, copy=True)
            buffer = AudioBuffer.from_planar(
                dry,
                audio.sample_rate,
                source_node_type="Convolve",
                channel_layout=audio.channel_layout,
            )
            inherit_format_meta(buffer, audio)
            self._ctx.cache.write_audio(buffer, dry)
            return (buffer,)

        kernels = _normalize_ir(np.asarray(ir_pcm, dtype=np.float32), normalize_ir) * ir_gain
        frames = int(pcm.shape[1] + ir_pcm.shape[1] - 1)
        wet_pcm = np.zeros((audio_channels, frames), dtype=np.float32)
        for ch in range(audio_channels):
            kernel = kernels[0] if ir_channels == 1 else kernels[ch]
            wet_pcm[ch] = signal.fftconvolve(pcm[ch], kernel, mode="full").astype(np.float32)

        dry = np.pad(np.asarray(pcm, dtype=np.float32), ((0, 0), (0, frames - pcm.shape[1])))
        mixed = ((1.0 - wet) * dry + wet * wet_pcm).astype(np.float32)
        buffer = AudioBuffer.from_planar(
            mixed,
            audio.sample_rate,
            source_node_type="Convolve",
            channel_layout=audio.channel_layout,
        )
        inherit_format_meta(
            buffer,
            audio,
            encoding_scheme="FIR/IR convolution",
            spatial_meta={
                **dict(getattr(audio, "spatial_meta", None) or {}),
                "convolve_wet": wet,
                "convolve_ir_gain": ir_gain,
                "convolve_normalize_ir": normalize_ir,
            },
        )
        self._ctx.cache.write_audio(buffer, mixed)
        return (buffer,)


@register_node
class Pan(GroovyNode):
    """Layout-agnostic equal-power panner (−1 left … +1 right).

    Collapses the input to a mono drive (LFE omitted), then images into
    ``output_layout`` (``auto`` promotes mono → stereo). Optional AUTOMATION
    overrides the pan widget per frame.
    """

    CATEGORY = "GroovyUI/Core"
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "pan": ("FLOAT", {"default": 0.0, "min": -1.0, "max": 1.0}),
                "pan_curve": ("AUTOMATION",),
                "output_layout": (
                    "STRING",
                    {
                        "default": "auto",
                        "choices": [
                            "auto",
                            "mono",
                            "stereo",
                            "LRC",
                            "quad",
                            "5.1",
                            "7.1",
                            "7.1.4",
                        ],
                    },
                ),
            },
        }

    def run(
        self,
        audio: AudioBuffer,
        pan: float = 0.0,
        pan_curve: AutomationBuffer | None = None,
        output_layout: str = "auto",
        **kwargs,
    ) -> tuple[AudioBuffer]:
        from groovy.nodes.core.pan import pan_pcm, resolve_output_layout

        if not self._ctx:
            raise RuntimeError("Node context not bound")
        pan = float(kwargs.get("pan", pan))
        pan_curve = kwargs.get("pan_curve", pan_curve)
        output_layout = str(kwargs.get("output_layout", output_layout))
        _, pcm = self._ctx.cache.load_audio(audio.id)
        target_layout = resolve_output_layout(
            input_layout=str(audio.channel_layout or "mono"),
            input_channels=int(pcm.shape[0]),
            output_layout=output_layout,
        )
        if pan_curve is not None:
            pan_values = pan_curve.resample_to(pcm.shape[1])
        else:
            pan_values = pan
        out = pan_pcm(
            pcm,
            pan=pan_values,
            input_layout=str(audio.channel_layout or channel_layout_for_channels(pcm.shape[0])),
            output_layout=target_layout,
        )
        buffer = AudioBuffer.from_planar(
            out,
            audio.sample_rate,
            source_node_type="Pan",
            channel_layout=target_layout,
        )
        inherit_format_meta(
            buffer,
            audio,
            channel_map=channel_map_for_layout(target_layout, out.shape[0]),
            encoding_scheme=f"Equal-power pan → {target_layout}",
            layout_order=None,
            spatial_meta={
                **dict(getattr(audio, "spatial_meta", None) or {}),
                "pan": pan if pan_curve is None else "automation",
                "output_layout": target_layout,
            },
        )
        self._ctx.cache.write_audio(buffer, out)
        return (buffer,)


@register_node
class Normalize(GroovyNode):
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "mode": ("STRING", {"default": "lufs"}),
                "target_lufs": ("FLOAT", {"default": -16.0}),
                "target_peak_db": ("FLOAT", {"default": -1.0}),
            },
        }

    def run(self, audio: AudioBuffer, **kwargs) -> tuple[AudioBuffer]:
        mode = str(kwargs.get("mode", "lufs"))
        target_lufs = float(kwargs.get("target_lufs", -16.0))
        target_peak_db = float(kwargs.get("target_peak_db", -1.0))

        _, pcm = self._ctx.cache.load_audio(audio.id)
        out = pcm.copy()

        if mode == "peak":
            peak = np.max(np.abs(out)) or 1.0
            target_linear = 10 ** (target_peak_db / 20)
            out = out * (target_linear / peak)
        else:
            import pyloudnorm as pyln

            meter = pyln.Meter(audio.sample_rate)
            interleaved = out.T
            loudness = meter.integrated_loudness(interleaved)
            if loudness > -100:
                out = pyln.normalize.loudness(interleaved, loudness, target_lufs).T

        buffer = AudioBuffer.from_planar(
            out,
            audio.sample_rate,
            source_node_type="Normalize",
            channel_layout=audio.channel_layout,
        )
        inherit_format_meta(buffer, audio)
        self._ctx.cache.write_audio(buffer, out)
        return (buffer,)


@register_node
class MultichannelNormalize(GroovyNode):
    CATEGORY = "GroovyUI/Immersive"
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "target_lufs": ("FLOAT", {"default": -23.0}),
                "target_peak_db": ("FLOAT", {"default": -1.0}),
                "mode": ("STRING", {"default": "lufs"}),
            },
        }

    def run(self, audio: AudioBuffer, **kwargs) -> tuple[AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        target_lufs = float(kwargs.get("target_lufs", -23.0))
        target_peak_db = float(kwargs.get("target_peak_db", -1.0))
        mode = str(kwargs.get("mode", "lufs"))
        _, pcm = self._ctx.cache.load_audio(audio.id)
        out = pcm.copy()
        if mode == "peak":
            peak = np.max(np.abs(out)) or 1.0
            target_linear = 10 ** (target_peak_db / 20)
            out = out * (target_linear / peak)
            encoding = f"Peak normalize ({target_peak_db} dBFS)"
        else:
            import pyloudnorm as pyln

            meter = pyln.Meter(audio.sample_rate)
            interleaved = out.T
            loudness = meter.integrated_loudness(interleaved)
            if loudness > -100:
                out = pyln.normalize.loudness(interleaved, loudness, target_lufs).T
            encoding = f"EBU R128 integrated ({target_lufs} LUFS)"
        buffer = AudioBuffer.from_planar(
            out,
            audio.sample_rate,
            source_node_type="MultichannelNormalize",
            channel_layout=audio.channel_layout,
        )
        inherit_format_meta(
            buffer,
            audio,
            encoding_scheme=encoding,
            spatial_meta={**audio.spatial_meta, "loudness_mode": mode},
        )
        self._ctx.cache.write_audio(buffer, out)
        return (buffer,)


@register_node
class Meter(GroovyNode):
    """Multi-channel peak/RMS meter with AUDIO or AMBISONICS passthrough.

    Channel count and labels default to **auto** from the inlet (channel count +
    layout / ambisonic-order metadata). FOA uses W/Y/Z/X; HOA uses ACN names.
    Head/tail windows help debug L/R pans vs XYZ trajectory monitors.
    """

    CATEGORY = "GroovyUI/Core"
    PROVENANCE_PASSTHROUGH = True
    # Schema default is AUDIO; AMBISONICS passthrough is tagged at runtime by buffer type.
    RETURN_TYPES = ("AUDIO", "TEXT")
    OUTPUT_NAMES = ("audio", "levels")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "audio": ("AUDIO",),
                "ambisonics": ("AMBISONICS",),
                "layout": (
                    "STRING",
                    {
                        "default": "auto",
                        "choices": [
                            "auto",
                            "mono",
                            "stereo",
                            "lrc",
                            "quad",
                            "5.1",
                            "7.1",
                            "7.1.4",
                            "foa",
                            "hoa2",
                            "hoa3",
                        ],
                    },
                ),
                "edge_fraction": ("FLOAT", {"default": 0.05}),
            },
        }

    @classmethod
    def describe(cls) -> dict:
        schema = super().describe()
        schema["outputs"] = [
            {"name": "audio", "type": "AUDIO"},
            {"name": "levels", "type": "TEXT"},
        ]
        return schema

    def run(self, **kwargs) -> tuple[AudioBuffer | AmbisonicBuffer, str]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        from groovy.executor.meter import (
            format_meter_debug_lines,
            format_meter_summary,
            measure_channel_levels,
            _json_safe_meter,
        )

        audio = kwargs.get("audio")
        ambi = kwargs.get("ambisonics")
        if audio is None and ambi is None:
            raise ValueError("Meter needs a wired audio or ambisonics input")
        if audio is not None and ambi is not None:
            raise ValueError("Meter accepts one inlet — wire audio or ambisonics, not both")

        layout = str(kwargs.get("layout", "auto") or "auto")
        edge_fraction = float(kwargs.get("edge_fraction", 0.05))

        if ambi is not None:
            _, pcm = self._ctx.cache.load_ambisonics(ambi.id)
            meter = measure_channel_levels(
                pcm,
                layout=layout,
                edge_fraction=edge_fraction,
                channel_layout="ambisonics",
                spatial_meta=dict(getattr(ambi, "spatial_meta", None) or {}),
                layout_order=int(getattr(ambi, "layout_order", 1) or 1),
            )
            summary = format_meter_summary(meter)
            debug = "\n".join(format_meter_debug_lines(meter))
            levels_text = (
                f"{summary}\n{debug}\n§METER§{json.dumps(_json_safe_meter(meter), allow_nan=False)}"
            )
            out_pcm = np.asarray(pcm, dtype=np.float64)
            buffer = AmbisonicBuffer.from_pcm(
                out_pcm,
                ambi.sample_rate,
                layout_order=int(getattr(ambi, "layout_order", 1) or 1),
                source_node_type="Meter",
                spatial_meta={
                    **dict(getattr(ambi, "spatial_meta", None) or {}),
                    "channel_ordering": getattr(ambi, "channel_ordering", "ACN"),
                    "normalization": getattr(ambi, "normalization", "SN3D"),
                    "meter": meter,
                },
            )
            self._ctx.cache.write_ambisonics(buffer, out_pcm)
            return (buffer, levels_text)

        _, pcm = self._ctx.cache.load_audio(audio.id)
        meter = measure_channel_levels(
            pcm,
            layout=layout,
            edge_fraction=edge_fraction,
            channel_layout=getattr(audio, "channel_layout", None),
            spatial_meta=dict(getattr(audio, "spatial_meta", None) or {}),
            layout_order=getattr(audio, "layout_order", None),
        )
        summary = format_meter_summary(meter)
        debug = "\n".join(format_meter_debug_lines(meter))
        levels_text = (
            f"{summary}\n{debug}\n§METER§{json.dumps(_json_safe_meter(meter), allow_nan=False)}"
        )

        out_pcm = np.asarray(pcm, dtype=np.float64)
        buffer = AudioBuffer.from_planar(
            out_pcm,
            audio.sample_rate,
            source_node_type="Meter",
            channel_layout=audio.channel_layout,
        )
        inherit_format_meta(buffer, audio)
        buffer.spatial_meta = {
            **dict(getattr(audio, "spatial_meta", None) or {}),
            "meter": meter,
        }
        self._ctx.cache.write_audio(buffer, out_pcm)
        return (buffer, levels_text)


@register_node
class PreviewAudio(GroovyNode):
    """Terminal audition/inspection sink — wire audio and/or text."""

    PROVENANCE_PASSTHROUGH = True
    # Declared AUDIO for schema/handle; TEXT-only returns are emitted as TEXT via the executor.
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        # Slot 0 stays audio so existing templates (to: [preview, 0]) keep working.
        return {
            "required": {},
            "optional": {
                "audio": ("AUDIO",),
                "text": ("TEXT",),
            },
        }

    def run(self, **kwargs) -> tuple[AudioBuffer] | tuple[str]:
        # Prefer audio when present so waveform, transport, and SaveAudio chaining keep working.
        # Text may be wired alongside audio; the executor attaches it on output meta.
        audio_in = kwargs.get("audio")
        text_in = kwargs.get("text")
        if audio_in is None and text_in is None:
            raise ValueError("PreviewAudio needs a wired audio or text input")
        if audio_in is not None:
            return (audio_in,)
        return (str(text_in),)


# Legacy workflow / template type name.
register_node_alias("Preview", "PreviewAudio")


@register_node
class Note(GroovyNode):
    """Canvas annotation — comments only; no sockets and no render output."""

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = False
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ()

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "text": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "description": "Freeform comment shown on the canvas.",
                    },
                ),
            },
        }

    def run(self, text: str = "", **kwargs) -> tuple:
        _ = str(kwargs.get("text", text))
        return ()


@register_node
class VerifyProvenance(GroovyNode):
    CATEGORY = "GroovyUI/Core"
    RETURN_TYPES = ("AUTHENTICITY",)
    CACHEABLE = False

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "check_sidecar": ("BOOL", {"default": True}),
            },
        }

    def run(self, audio: AudioBuffer, check_sidecar: bool = True, **kwargs) -> tuple[AuthenticityReport]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        check_sidecar = bool(kwargs.get("check_sidecar", check_sidecar))
        meta = self._ctx.cache.read_meta(audio.id)
        source_path = meta.get("source_path")
        prov_check = verify_provenance_for_audio(
            self._ctx.cache,
            audio.id,
            source_path=str(source_path) if source_path else None,
            check_sidecar=check_sidecar,
        )
        from groovy.executor.authenticity import overall_label

        label, confidence, summary = overall_label(prov_check, None)
        report = AuthenticityReport.create(
            {
                "overall": {"label": label, "confidence": confidence, "summary": summary},
                "provenance_check": prov_check,
            }
        )
        self._ctx.cache.write_authenticity(report)
        return (report,)


@register_node
class VerifySamples(GroovyNode):
    """Recompute PCM content hash and report offline sample-buffer integrity.

    Wire after any hop that writes WAV/PCM cache (I/O, Processing, AI generate /
    transform / analyze). Emits a SAMPLE_CHECK report (not Authenticity) plus
    AUDIO passthrough for the Inspector.
    """

    CATEGORY = "GroovyUI/Core"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = False
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("SAMPLE_CHECK", "AUDIO")
    OUTPUT_NAMES = ("report", "audio")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {},
        }

    @classmethod
    def describe(cls) -> dict:
        schema = super().describe()
        schema["outputs"] = [
            {"name": "report", "type": "SAMPLE_CHECK"},
            {"name": "audio", "type": "AUDIO"},
        ]
        return schema

    def run(self, audio: AudioBuffer, **kwargs) -> tuple[SampleCheckReport, AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        sample_check = verify_samples_for_audio(self._ctx.cache, audio.id)
        report = SampleCheckReport.create({"sample_check": sample_check})
        self._ctx.cache.write_sample_check(report)
        return (report, audio)


@register_node
class AuthenticitySummary(GroovyNode):
    CATEGORY = "GroovyUI/Core"
    RETURN_TYPES = ("AUTHENTICITY",)
    CACHEABLE = False

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "provenance_report": ("AUTHENTICITY",),
                "ml_report": ("AUTHENTICITY",),
                "spoof_threshold": ("FLOAT", {"default": 0.5}),
            },
        }

    def run(
        self,
        provenance_report: AuthenticityReport | None = None,
        ml_report: AuthenticityReport | None = None,
        spoof_threshold: float = 0.5,
        **kwargs,
    ) -> tuple[AuthenticityReport]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        prov = kwargs.get("provenance_report", provenance_report)
        ml = kwargs.get("ml_report", ml_report)
        threshold = float(kwargs.get("spoof_threshold", spoof_threshold))
        from groovy.executor.authenticity import merge_authenticity_reports

        merged = merge_authenticity_reports(prov, ml, spoof_threshold=threshold)
        self._ctx.cache.write_authenticity(merged)
        return (merged,)


@register_node
class Prompt(GroovyNode):
    """Text/prompt source for AI generate nodes — palette I/O (not Modular)."""

    CATEGORY = "GroovyUI/Core"
    RETURN_TYPES = ("TEXT",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "text": ("STRING", {"default": "Hello from GroovyUI.", "multiline": True}),
                "language": ("STRING", {"default": "en"}),
            },
        }

    def run(self, text: str = "Hello from GroovyUI.", **kwargs) -> tuple[str]:
        return (str(kwargs.get("text", text)),)


def _parse_batch_prompts(raw: str) -> list[str]:
    """Split BatchPrompt ``prompts`` widget into ordered non-empty entries.

    Prefer ``---`` separators (multi-line prompts). If none, one prompt per
    non-empty line.
    """
    text = str(raw or "").replace("\r\n", "\n").strip()
    if not text:
        return []
    if "\n---\n" in f"\n{text}\n" or text.startswith("---\n") or "\n---" in text:
        parts = []
        buf: list[str] = []
        for line in text.split("\n"):
            if line.strip() == "---":
                chunk = "\n".join(buf).strip()
                if chunk:
                    parts.append(chunk)
                buf = []
            else:
                buf.append(line)
        chunk = "\n".join(buf).strip()
        if chunk:
            parts.append(chunk)
        return parts
    return [line.strip() for line in text.split("\n") if line.strip()]


@register_node
class BatchPrompt(GroovyNode):
    """Fixed prompt list for offline rescore / A-B exploration (graph-local queue).

    Explicit wiring (required for auto-batch):
      SaveVideo.done (PING) → BatchPrompt.advance
      BatchPrompt.text → GenerateAudio

    Studio runs one offline ``execute`` per prompt; the PING edge flashes when
    a save completes and advances the queue. Not a live bang bus or new
    executor architecture — same DAG pass, outer task sequence only.

    Canvas shows one pane per prompt; pane edge lights when that entry is done.
    LED widget ``led``: ready | processing | done | warning.
    """

    CATEGORY = "GroovyUI/Core"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = False
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("TEXT",)
    OUTPUT_NAMES = ("text",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "advance": (
                    "PING",
                    {
                        "description": (
                            "Wire SaveVideo.done here to auto-advance through prompts "
                            "between offline renders."
                        ),
                    },
                ),
                "prompts": (
                    "STRING",
                    {
                        "default": (
                            "cinematic transit underscore: rainy neon megastation, "
                            "soft multirotor Doppler, dark pad, instrumental\n"
                            "---\n"
                            "classic cyberpunk noir pad: wet neon plaza, analog bloom, "
                            "distant rain, instrumental, no drums"
                        ),
                        "multiline": True,
                        "description": (
                            "Prompt list. Separate entries with a line containing only --- "
                            "(or one prompt per line if no ---)."
                        ),
                    },
                ),
                "index": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 256,
                        "description": "Active prompt index (batch loop updates this).",
                    },
                ),
                "led": (
                    "STRING",
                    {
                        "default": "ready",
                        "description": "Batch LED: ready | processing | done | warning",
                    },
                ),
                "language": ("STRING", {"default": "en"}),
            },
        }

    @classmethod
    def describe(cls) -> dict:
        schema = super().describe()
        schema["outputs"] = [{"name": "text", "type": "TEXT"}]
        return schema

    def run(self, **kwargs) -> tuple[str]:
        prompts = _parse_batch_prompts(str(kwargs.get("prompts", "")))
        if not prompts:
            raise ValueError(
                "BatchPrompt has no prompts — add text separated by --- (or one per line)."
            )
        index = int(kwargs.get("index", 0) or 0)
        if index < 0 or index >= len(prompts):
            raise ValueError(
                f"BatchPrompt index {index} out of range for {len(prompts)} prompt(s)."
            )
        # advance PING is consumed by the outer batch orchestrator (not same-pass).
        return (prompts[index],)


@register_node
class LoadMIDI(GroovyNode):
    """Load a project-relative SMF (.mid), or leave path empty as an optional MIDI placeholder."""

    CATEGORY = "GroovyUI/Core"
    PROVENANCE_CLASS = "human_recorded"
    RETURN_TYPES = ("MIDI",)
    OUTPUT_NAMES = ("midi",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                # Empty = optional MIDI conditioning not armed (wire can stay connected).
                "path": (
                    "STRING",
                    {
                        "default": "",
                        "description": (
                            "Optional project-relative SMF (e.g. assets/samples/automation_cc7.mid). "
                            "Leave empty as a placeholder when GenerateAudio MIDI is unused."
                        ),
                    },
                ),
                "midi_kind": (
                    "STRING",
                    {
                        "default": "control",
                        "description": "MIDI role hint: control / performance / score / transcript.",
                    },
                ),
            },
        }

    def run(self, path: str = "", midi_kind: str = "control", **kwargs) -> tuple[MidiBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        path = str(kwargs.get("path", path) or "").strip()
        midi_kind = str(kwargs.get("midi_kind", midi_kind) or "control")
        sample_rate = 48000
        # Empty path is intentional for optional MIDI (e.g. ACE-Step template):
        # emit a no-op MIDI so the wire can stay connected without failing text-only renders.
        if not path:
            midi = MidiBuffer.create(
                sample_rate=sample_rate,
                frame_count=0,
                source_node_type="LoadMIDI",
                midi_kind=midi_kind,
            )
            midi.path = ""
            self._ctx.cache.write_midi(midi, None)
            return (midi,)

        resolved, _canonical_path = resolve_project_media_path(self._ctx.cache, path)
        from groovy.executor.live_midi import events_from_smf, write_midi_events_meta

        midi_bytes = resolved.read_bytes()
        try:
            events, frame_count = events_from_smf(resolved, sample_rate=sample_rate)
        except Exception:
            events, frame_count = [], sample_rate
        midi = MidiBuffer.create(
            sample_rate=sample_rate,
            frame_count=frame_count,
            source_node_type="LoadMIDI",
            midi_kind=midi_kind,
        )
        self._ctx.cache.write_midi(midi, midi_bytes)
        if events:
            write_midi_events_meta(self._ctx.cache, midi, events)
        return (midi,)


@register_node
class SignalGenerator(GroovyNode):
    """Offline oscillator building block.

    Phase-accumulates *frequency* (Hz), then:
      y = amplitude · wave(φ + phase_mod)

    Patch classic FM/PM as:
      mod  = Osc(f_m, amplitude=I)          → I·sin(2π f_m t)
      out  = Osc(f_c, amplitude=A_c, phase_mod=mod)
           = A_c · sin(2π f_c t + I·sin(2π f_m t))

    With I = Δf / f_m via FloatMath(divide) into the modulator amplitude.
    """

    CATEGORY = "GroovyUI/Core"
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "frequency": ("AUTOMATION",),
                "amplitude": ("AUTOMATION",),
                "phase_mod": ("AUDIO",),
                "waveform": (
                    "STRING",
                    {
                        "default": "sine",
                        "choices": ["sine", "saw", "square", "triangle"],
                    },
                ),
                "frequency_hz": ("FLOAT", {"default": 440.0, "min": 1.0, "max": 20000.0}),
                "amplitude_default": ("FLOAT", {"default": 0.4, "min": 0.0, "max": 8.0}),
                "duration_sec": ("FLOAT", {"default": 2.0, "min": 0.05, "max": 60.0}),
                "sample_rate": ("INT", {"default": 48000, "min": 8000, "max": 192000}),
            },
        }

    def run(self, **kwargs) -> tuple[AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        from groovy.nodes.core.modular_synth import automation_or_const, oscillator_from_phase

        freq_curve = kwargs.get("frequency")
        amp_curve = kwargs.get("amplitude")
        phase_mod = kwargs.get("phase_mod")
        waveform = str(kwargs.get("waveform", "sine")).lower().strip()
        freq_default = float(np.clip(float(kwargs.get("frequency_hz", 440.0)), 1.0, 20000.0))
        amp_default = float(np.clip(float(kwargs.get("amplitude_default", 0.4)), 0.0, 8.0))
        duration_sec = float(np.clip(float(kwargs.get("duration_sec", 2.0)), 0.05, 60.0))
        sample_rate = int(np.clip(int(kwargs.get("sample_rate", 48000)), 8000, 192000))
        frame_count = max(1, int(round(duration_sec * sample_rate)))

        freq = automation_or_const(freq_curve, frame_count, freq_default)
        amp = automation_or_const(amp_curve, frame_count, amp_default)
        freq = np.clip(freq, 1.0, 20000.0)
        amp = np.clip(amp, 0.0, 8.0)

        dphase = 2.0 * np.pi * freq / sample_rate
        phase = np.cumsum(dphase) - dphase

        if phase_mod is not None:
            _, mod_pcm = self._ctx.cache.load_audio(phase_mod.id)
            mono = mod_pcm.mean(axis=0) if mod_pcm.ndim == 2 else mod_pcm.reshape(-1)
            if mono.size != frame_count:
                x_old = np.linspace(0.0, 1.0, max(1, mono.size))
                x_new = np.linspace(0.0, 1.0, frame_count)
                mono = np.interp(x_new, x_old, mono.astype(np.float64))
            phase = phase + mono.astype(np.float64)

        wave = oscillator_from_phase(phase, waveform) * amp
        pcm = wave.reshape(1, -1)
        buffer = AudioBuffer.from_planar(
            pcm,
            sample_rate,
            source_node_type="SignalGenerator",
            channel_layout="mono",
        )
        self._ctx.cache.write_audio(buffer, pcm)
        return (buffer,)


@register_node
class ChannelConvert(GroovyNode):
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {"layout": ("STRING", {"default": "mono"})},
        }

    def run(self, audio: AudioBuffer, layout: str = "mono", **kwargs) -> tuple[AudioBuffer]:
        layout = str(kwargs.get("layout", layout))
        _, pcm = self._ctx.cache.load_audio(audio.id)
        source_layout = audio.channel_layout
        if layout == "mono" and pcm.shape[0] > 1:
            pcm = pcm.mean(axis=0, keepdims=True)
        elif layout == "stereo" and pcm.shape[0] == 1:
            pcm = np.vstack([pcm[0], pcm[0]])
        elif layout == "stereo" and pcm.shape[0] == 6 and source_layout in {"5.1", "custom"}:
            fl, fr, fc, _lfe, bl, br = pcm
            scale = 0.70710678
            pcm = np.vstack([fl + scale * fc + scale * bl, fr + scale * fc + scale * br])
        elif layout == "stereo" and pcm.shape[0] == 12 and source_layout in {"7.1.4", "custom"}:
            fl, fr, fc, _lfe, bl, br, sl, sr, tfl, tfr, tbl, tbr = pcm
            scale = 0.70710678
            height = 0.45
            pcm = np.vstack(
                [
                    fl + scale * fc + scale * bl + scale * sl + height * (tfl + tbl),
                    fr + scale * fc + scale * br + scale * sr + height * (tfr + tbr),
                ]
            )
        elif layout == "stereo" and pcm.shape[0] == 8 and source_layout in {"7.1", "custom"}:
            fl, fr, fc, _lfe, bl, br, sl, sr = pcm
            scale = 0.70710678
            pcm = np.vstack(
                [
                    fl + scale * fc + scale * bl + scale * sl,
                    fr + scale * fc + scale * br + scale * sr,
                ]
            )
        elif layout == "stereo" and pcm.shape[0] == 8 and source_layout in {"7.1.4", "custom"}:
            # Legacy 8ch tagged 7.1.4 — fold without heights.
            fl, fr, fc, _lfe, bl, br, sl, sr = pcm
            scale = 0.70710678
            pcm = np.vstack(
                [
                    fl + scale * fc + scale * bl + scale * sl,
                    fr + scale * fc + scale * br + scale * sr,
                ]
            )
        elif layout == "stereo" and pcm.shape[0] > 2:
            pcm = pcm[:2]
        buffer = AudioBuffer.from_planar(
            pcm,
            audio.sample_rate,
            source_node_type="ChannelConvert",
            channel_layout=layout,
        )
        format_overrides: dict = {
            "channel_map": channel_map_for_layout(layout, pcm.shape[0]),
        }
        if layout == "stereo" and source_layout in {"5.1", "7.1", "7.1.4", "custom"} and pcm.shape[0] == 2:
            format_overrides["encoding_scheme"] = "ITU-R BS.775 stereo downmix"
            format_overrides["layout_order"] = None
            format_overrides["spatial_meta"] = {
                **audio.spatial_meta,
                "downmixed_from": source_layout,
            }
        elif layout == "mono" and audio.channels > 1:
            format_overrides["encoding_scheme"] = f"Mono fold ({source_layout})"
            format_overrides["layout_order"] = None
        inherit_format_meta(buffer, audio, **format_overrides)
        self._ctx.cache.write_audio(buffer, pcm)
        return (buffer,)


@register_node
class ChannelMerge(GroovyNode):
    """Stack mono (or single-channel) inputs into one stereo / multichannel buffer.

    Intended path for SaveAudio after LoadAudio's per-channel outlets:
    ``LoadAudio L + R → ChannelMerge (stereo) → SaveAudio``.
    Inverse of ``ChannelSplit`` (multichannel → mono outlets).
    """

    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)
    CHANNEL_KEYS = tuple(f"ch{i}" for i in range(8))
    LAYOUT_COUNTS = {
        "mono": 1,
        "stereo": 2,
        "LRC": 3,
        "quad": 4,
        "5.1": 6,
        "7.1": 8,
        "auto": 0,
    }

    @classmethod
    def INPUT_TYPES(cls):
        optional = {key: ("AUDIO",) for key in cls.CHANNEL_KEYS[2:]}
        optional["output_layout"] = (
            "STRING",
            {
                "default": "stereo",
                "description": (
                    "Output layout. Wire ch0..chN mono (or LoadAudio channel outlets); "
                    "count must match layout unless output_layout=auto."
                ),
            },
        )
        return {
            "required": {
                "ch0": ("AUDIO",),
                "ch1": ("AUDIO",),
            },
            "optional": optional,
        }

    @staticmethod
    def _plane_from_buffer(pcm: np.ndarray, channel_index: int | None) -> np.ndarray:
        if pcm.ndim != 2 or pcm.shape[0] < 1:
            raise ValueError("ChannelMerge expects planar audio (channels, frames)")
        if pcm.shape[0] == 1:
            return np.asarray(pcm[0], dtype=np.float64)
        if channel_index is not None and 0 <= int(channel_index) < pcm.shape[0]:
            return np.asarray(pcm[int(channel_index)], dtype=np.float64)
        # LoadAudio masked stereo: pick the loudest channel.
        peaks = np.max(np.abs(pcm), axis=1)
        return np.asarray(pcm[int(np.argmax(peaks))], dtype=np.float64)

    def run(self, **kwargs) -> tuple[AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        layout = str(kwargs.get("output_layout", kwargs.get("layout", "stereo"))).strip() or "stereo"
        if layout not in self.LAYOUT_COUNTS:
            raise ValueError(
                f"Unsupported ChannelMerge layout '{layout}'. "
                f"Choose one of: {', '.join(self.LAYOUT_COUNTS)}"
            )

        planes: list[np.ndarray] = []
        sample_rate: int | None = None
        parents: list[AudioBuffer] = []
        for key in self.CHANNEL_KEYS:
            audio = kwargs.get(key)
            if audio is None:
                continue
            if not isinstance(audio, AudioBuffer):
                raise TypeError(f"ChannelMerge {key} must be AUDIO")
            _, pcm = self._ctx.cache.load_audio(audio.id)
            if sample_rate is None:
                sample_rate = int(audio.sample_rate)
            elif int(audio.sample_rate) != sample_rate:
                raise ValueError("Sample rate mismatch — insert Resample before ChannelMerge")
            meta = self._ctx.cache.read_meta(audio.id)
            channel_index = meta.get("channel_index")
            if channel_index is not None:
                try:
                    channel_index = int(channel_index)
                except (TypeError, ValueError):
                    channel_index = None
            planes.append(self._plane_from_buffer(pcm, channel_index))
            parents.append(audio)

        if len(planes) < 2:
            raise ValueError("ChannelMerge needs at least two wired AUDIO inputs (ch0, ch1, …)")

        expected = self.LAYOUT_COUNTS[layout]
        if layout == "auto":
            layout = channel_layout_for_channels(len(planes))
        elif len(planes) != expected:
            raise ValueError(
                f"ChannelMerge layout '{layout}' expects {expected} inputs, got {len(planes)}. "
                "Wire the matching ch* sockets or set layout=auto."
            )

        max_frames = max(plane.shape[0] for plane in planes)
        stacked = np.zeros((len(planes), max_frames), dtype=np.float64)
        for index, plane in enumerate(planes):
            stacked[index, : plane.shape[0]] = plane

        assert sample_rate is not None
        buffer = AudioBuffer.from_planar(
            stacked,
            sample_rate,
            source_node_type="ChannelMerge",
            channel_layout=layout,
        )
        inherit_format_meta(
            buffer,
            parents[0],
            channel_map=channel_map_for_layout(layout, stacked.shape[0]),
            encoding_scheme=f"ChannelMerge ({len(planes)} mono → {layout})",
            layout_order=None,
        )
        self._ctx.cache.write_audio(buffer, stacked)
        return (buffer,)


@register_node
class ChannelSplit(GroovyNode):
    """Demux multichannel AUDIO into mono outlets (stereo → clear L / R).

    Pair of ``ChannelMerge``. Architecture: fixed ``MAX_CHANNELS`` mono AUDIO
    outlets so the canvas schema stays stable while input channel count varies.

    - Stereo (2ch): outlet ``L`` = left plane, ``R`` = right plane (true mono).
    - Mono (1ch): signal on ``L``; higher outlets are silent mono (same length).
    - N-ch (≤8): plane ``i`` → outlet ``i`` as mono; unused higher outlets silent.
    - >8 channels: error (raise ``MAX_CHANNELS`` later for 7.1.4 if needed).

    Outlet labels: ``L``, ``R``, ``ch2``…``ch7`` (stereo-first UX). Meta on each
    buffer records ``channel_index`` + layout map name (e.g. FL/FR for stereo).
    """

    PROVENANCE_PASSTHROUGH = True
    CATEGORY = "GroovyUI/Core"
    MAX_CHANNELS = 8
    # Stereo-clear names on the first two sockets; ch2+ for surround / custom.
    OUTPUT_NAMES = ("L", "R", "ch2", "ch3", "ch4", "ch5", "ch6", "ch7")
    RETURN_TYPES = tuple("AUDIO" for _ in range(MAX_CHANNELS))

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "layout": (
                    "STRING",
                    {
                        "default": "auto",
                        "description": (
                            "Channel map hint for outlet meta (auto|stereo|5.1|7.1|…). "
                            "Does not change which planes are extracted — plane index "
                            "order is always PCM row order. auto uses the buffer layout."
                        ),
                    },
                ),
            },
        }

    @classmethod
    def describe(cls) -> dict:
        schema = super().describe()
        schema["outputs"] = [
            {"name": name, "type": "AUDIO"} for name in cls.OUTPUT_NAMES
        ]
        return schema

    def run(self, audio: AudioBuffer, layout: str = "auto", **kwargs) -> tuple[AudioBuffer, ...]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        layout_hint = str(kwargs.get("layout", layout) or "auto").strip() or "auto"
        _, pcm = self._ctx.cache.load_audio(audio.id)
        if pcm.ndim != 2 or pcm.shape[0] < 1:
            raise ValueError("ChannelSplit expects planar audio (channels, frames)")

        channel_count = int(pcm.shape[0])
        frame_count = int(pcm.shape[1])
        if channel_count > self.MAX_CHANNELS:
            raise ValueError(
                f"ChannelSplit supports up to {self.MAX_CHANNELS} channels "
                f"(got {channel_count}). Insert ChannelConvert or trim channels first."
            )

        source_layout = str(audio.channel_layout or channel_layout_for_channels(channel_count))
        map_layout = source_layout if layout_hint == "auto" else layout_hint
        labels = channel_map_for_layout(map_layout, channel_count)
        if len(labels) != channel_count:
            labels = [f"ch{i}" for i in range(channel_count)]

        sample_rate = int(audio.sample_rate)
        buffers: list[AudioBuffer] = []
        for index in range(self.MAX_CHANNELS):
            if index < channel_count:
                plane = np.asarray(pcm[index], dtype=np.float64).reshape(1, -1)
            else:
                plane = np.zeros((1, max(1, frame_count)), dtype=np.float64)

            buffer = AudioBuffer.from_planar(
                plane,
                sample_rate,
                source_node_type="ChannelSplit",
                channel_layout="mono",
            )
            inherit_format_meta(
                buffer,
                audio,
                channel_map=["M"],
                encoding_scheme=(
                    f"ChannelSplit ({source_layout} → mono "
                    f"{self.OUTPUT_NAMES[index]}"
                    + (f"/{labels[index]}" if index < channel_count else "/silent")
                    + ")"
                ),
                layout_order=None,
            )
            self._ctx.cache.write_audio(buffer, plane)
            meta_path = self._ctx.cache.cache_dir / f"{buffer.id}.meta.json"
            meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
            meta.update(
                {
                    "channel_index": index if index < channel_count else None,
                    "channel_name": labels[index] if index < channel_count else None,
                    "outlet": self.OUTPUT_NAMES[index],
                    "split_from_layout": source_layout,
                    "split_active": index < channel_count,
                }
            )
            meta_path.write_text(json.dumps(meta, indent=2))
            buffers.append(buffer)

        return tuple(buffers)


@register_node
class Transcode(GroovyNode):
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "format": ("STRING", {"default": "flac"}),
                "path": ("STRING", {"default": ""}),
            },
        }

    def run(
        self,
        audio: AudioBuffer,
        format: str = "flac",
        path: str = "",
        **kwargs,
    ) -> tuple[AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        fmt = str(kwargs.get("format", format)).lower()
        path = str(kwargs.get("path", path))
        _, pcm = self._ctx.cache.load_audio(audio.id)
        if not path:
            path = f"assets/exports/output.{fmt}"
        dest = self._ctx.cache.resolve_project_path(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        exported_with = "soundfile"
        if fmt in {"mp3", "aac", "opus", "mp4", "m4a"}:
            from groovy.executor.media_io import write_audio_ffmpeg, write_uses_ffmpeg

            if write_uses_ffmpeg(fmt) or fmt == "opus":
                if fmt == "opus":
                    import shutil
                    import subprocess

                    if not shutil.which("ffmpeg"):
                        raise RuntimeError("ffmpeg required for opus export (not found on PATH)")
                    wav_tmp = dest.with_suffix(".tmp.wav")
                    sf.write(wav_tmp, pcm.T, audio.sample_rate, format="WAV", subtype="PCM_16")
                    subprocess.run(
                        [
                            "ffmpeg",
                            "-y",
                            "-i",
                            str(wav_tmp),
                            "-acodec",
                            "libopus",
                            str(dest),
                        ],
                        check=True,
                        capture_output=True,
                    )
                    wav_tmp.unlink(missing_ok=True)
                else:
                    write_audio_ffmpeg(dest, pcm, audio.sample_rate, format_name=fmt)
                exported_with = "ffmpeg"
            else:
                raise RuntimeError(f"ffmpeg required for {fmt} export (not found on PATH)")
        else:
            write_kwargs: dict = {"format": fmt.upper()}
            if fmt == "wav":
                write_kwargs["subtype"] = "PCM_16"
            sf.write(dest, pcm.T, audio.sample_rate, **write_kwargs)
        buffer = AudioBuffer.from_planar(
            pcm,
            audio.sample_rate,
            source_node_type="Transcode",
            channel_layout=audio.channel_layout,
        )
        inherit_format_meta(
            buffer,
            audio,
            spatial_meta={
                **audio.spatial_meta,
                "export_format": fmt.upper(),
                "export_path": path,
                "export_backend": exported_with,
            },
        )
        self._ctx.cache.write_audio(buffer, pcm)
        return (buffer,)


@register_node
class ControlCurve(GroovyNode):
    RETURN_TYPES = ("AUTOMATION",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "start_value": ("FLOAT", {"default": 0.0}),
                "end_value": ("FLOAT", {"default": 1.0}),
                "frame_count": ("INT", {"default": 48000}),
                "sample_rate": ("INT", {"default": 48000}),
                # JSON list of {t,v} with t in [0,1]; edited in Node Helper curve UI.
                "points": (
                    "STRING",
                    {"default": '[{"t":0,"v":0},{"t":1,"v":1}]'},
                ),
            },
        }

    def run(
        self,
        start_value: float = 0.0,
        end_value: float = 1.0,
        frame_count: int = 48000,
        sample_rate: int = 48000,
        points: str = '[{"t":0,"v":0},{"t":1,"v":1}]',
        **kwargs,
    ) -> tuple[AutomationBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        from groovy.executor.control import values_from_curve_points

        start_value = float(kwargs.get("start_value", start_value))
        end_value = float(kwargs.get("end_value", end_value))
        frame_count = int(kwargs.get("frame_count", frame_count))
        sample_rate = int(kwargs.get("sample_rate", sample_rate))
        points = kwargs.get("points", points)
        values = values_from_curve_points(
            points,
            frame_count,
            start_value=start_value,
            end_value=end_value,
        )
        curve = AutomationBuffer.from_values(values, sample_rate=sample_rate, source_node_type="ControlCurve")
        self._ctx.cache.write_automation(curve)
        return (curve,)


@register_node
class MIDIToFloat(GroovyNode):
    RETURN_TYPES = ("AUTOMATION",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"midi": ("MIDI",)},
            "optional": {
                "cc": ("INT", {"default": 7}),
                "default_value": ("FLOAT", {"default": 0.75}),
            },
        }

    def run(self, midi: MidiBuffer, cc: int = 7, default_value: float = 0.75, **kwargs) -> tuple[AutomationBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        cc = int(kwargs.get("cc", cc))
        default_value = float(kwargs.get("default_value", default_value))
        from groovy.executor.live_midi import automation_from_midi_events, load_midi_events

        events = load_midi_events(self._ctx.cache, midi.id)
        if events:
            values = automation_from_midi_events(
                events,
                frame_count=midi.frame_count,
                cc=cc,
                default_value=default_value,
            )
        else:
            values = [default_value] * midi.frame_count
        curve = AutomationBuffer.from_values(
            np.asarray(values, dtype=np.float64),
            sample_rate=midi.sample_rate,
            source_node_type="MIDIToFloat",
        )
        self._ctx.cache.write_automation(curve)
        return (curve,)


@register_node
class MIDINoteGate(GroovyNode):
    RETURN_TYPES = ("AUTOMATION",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"midi": ("MIDI",)},
            "optional": {
                "note": ("INT", {"default": 60}),
                "channel": ("INT", {"default": 1}),
            },
        }

    def run(self, midi: MidiBuffer, note: int = 60, channel: int = 1, **kwargs) -> tuple[AutomationBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        note = int(kwargs.get("note", note))
        channel = int(kwargs.get("channel", channel))
        from groovy.executor.live_midi import load_midi_events

        events = load_midi_events(self._ctx.cache, midi.id)
        values = np.zeros(midi.frame_count, dtype=np.float64)
        active = False
        for event in sorted(events, key=lambda item: int(item.get("frame", 0))):
            if event.get("type") not in {"note_on", "note_off"}:
                continue
            if int(event.get("channel", 0)) != channel:
                continue
            if int(event.get("note", -1)) != note:
                continue
            frame = max(0, min(midi.frame_count - 1, int(event.get("frame", 0))))
            if event.get("type") == "note_on" and float(event.get("velocity", 0)) > 0:
                active = True
            else:
                active = False
            values[frame:] = 1.0 if active else 0.0
        curve = AutomationBuffer.from_values(
            values, sample_rate=midi.sample_rate, source_node_type="MIDINoteGate"
        )
        self._ctx.cache.write_automation(curve)
        return (curve,)


@register_node
class AutomationApply(GroovyNode):
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "curve": ("AUTOMATION",),
                "gain": ("FLOAT", {"default": 1.0}),
            },
        }

    def run(
        self,
        audio: AudioBuffer,
        curve: AutomationBuffer | None = None,
        gain: float = 1.0,
        **kwargs,
    ) -> tuple[AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        gain = float(kwargs.get("gain", gain))
        curve = kwargs.get("curve", curve)
        _, pcm = self._ctx.cache.load_audio(audio.id)
        if curve is not None:
            envelope = curve.resample_to(pcm.shape[1]) * gain
            pcm = pcm * envelope.reshape(1, -1)
        else:
            pcm = pcm * gain
        buffer = AudioBuffer.from_planar(
            pcm,
            audio.sample_rate,
            source_node_type="AutomationApply",
            channel_layout=audio.channel_layout,
        )
        inherit_format_meta(buffer, audio)
        self._ctx.cache.write_audio(buffer, pcm)
        return (buffer,)


@register_node
class Float(GroovyNode):
    """Constant float as AUTOMATION — patch into FloatMath, FloatRoute, and CV inputs."""

    CATEGORY = "GroovyUI/Modular"
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("AUTOMATION",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            # Required so `value` stays a widget (optional FLOAT named value is a socket).
            "required": {
                "value": ("FLOAT", {"default": 1.0, "min": -1_000_000.0, "max": 1_000_000.0}),
            },
            "optional": {
                "duration_sec": ("FLOAT", {"default": 1.0, "min": 0.05, "max": 60.0}),
                "sample_rate": ("INT", {"default": 48000, "min": 8000, "max": 192000}),
            },
        }

    def run(
        self,
        value: float = 1.0,
        duration_sec: float = 1.0,
        sample_rate: int = 48000,
        **kwargs,
    ) -> tuple[AutomationBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        value = float(kwargs.get("value", value))
        duration_sec = float(np.clip(float(kwargs.get("duration_sec", duration_sec)), 0.05, 60.0))
        sample_rate = int(np.clip(int(kwargs.get("sample_rate", sample_rate)), 8000, 192000))
        frame_count = max(1, int(round(duration_sec * sample_rate)))
        values = np.full(frame_count, value, dtype=np.float64)
        curve = AutomationBuffer.from_values(values, sample_rate=sample_rate, source_node_type="Float")
        self._ctx.cache.write_automation(curve)
        return (curve,)


@register_node
class FloatMath(GroovyNode):
    RETURN_TYPES = ("AUTOMATION",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "a": ("AUTOMATION",),
                "b": ("AUTOMATION",),
                "operation": ("STRING", {"default": "add", "choices": ["add", "multiply", "divide"]}),
            },
        }

    def run(
        self,
        a: AutomationBuffer | None = None,
        b: AutomationBuffer | None = None,
        operation: str = "add",
        **kwargs,
    ) -> tuple[AutomationBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        a = kwargs.get("a", a)
        b = kwargs.get("b", b)
        operation = str(kwargs.get("operation", operation))
        if a is None or b is None:
            raise ValueError("FloatMath requires two AUTOMATION inputs")
        length = max(a.frame_count, b.frame_count)
        va = a.resample_to(length)
        vb = b.resample_to(length)
        if operation == "multiply":
            values = va * vb
        elif operation in {"divide", "div"}:
            values = va / np.maximum(vb, 1e-9)
        else:
            values = va + vb
        curve = AutomationBuffer.from_values(
            values, sample_rate=a.sample_rate, source_node_type="FloatMath"
        )
        self._ctx.cache.write_automation(curve)
        return (curve,)


@register_node
class FloatRoute(GroovyNode):
    RETURN_TYPES = ("AUTOMATION",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "a": ("AUTOMATION",),
                "b": ("AUTOMATION",),
                "select": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0}),
            },
        }

    def run(
        self,
        a: AutomationBuffer | None = None,
        b: AutomationBuffer | None = None,
        select: float = 0.0,
        **kwargs,
    ) -> tuple[AutomationBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        a = kwargs.get("a", a)
        b = kwargs.get("b", b)
        select = float(kwargs.get("select", select))
        if a is None and b is None:
            raise ValueError("FloatRoute requires at least one AUTOMATION input")
        if a is None:
            return (b,)
        if b is None:
            return (a,)
        length = max(a.frame_count, b.frame_count)
        va = a.resample_to(length)
        vb = b.resample_to(length)
        blend = float(np.clip(select, 0.0, 1.0))
        values = va * (1.0 - blend) + vb * blend
        curve = AutomationBuffer.from_values(
            values, sample_rate=a.sample_rate, source_node_type="FloatRoute"
        )
        self._ctx.cache.write_automation(curve)
        return (curve,)


def _grain_window(kind: str, length: int, alpha: float) -> np.ndarray:
    """Build a grain envelope. exp/tukey read tighter (more pointillist) than hann."""
    n = max(8, int(length))
    kind = (kind or "hann").strip().lower()
    alpha = float(np.clip(alpha, 0.05, 1.0))
    if kind in {"rect", "rectangular", "boxcar"}:
        return np.ones(n, dtype=np.float64)
    if kind == "tukey":
        # alpha = tapered fraction; higher → closer to Hann, lower → flatter center.
        tap = int(np.floor(alpha * (n - 1) / 2.0))
        if tap <= 0:
            return np.ones(n, dtype=np.float64)
        window = np.ones(n, dtype=np.float64)
        # Cosine taper quantized so Mac/Linux libm ulps cannot drift the golden.
        phase = np.arange(tap, dtype=np.float64) / tap
        taper = 0.5 * (1.0 + np.cos(np.pi * phase - np.pi))
        taper = np.round(taper * (1 << 24)) / (1 << 24)
        window[:tap] = taper
        window[-tap:] = taper[::-1]
        return window
    if kind in {"exp", "exponential"}:
        # Symmetric exponential — energy concentrated in the middle (pointillist).
        x = np.linspace(-1.0, 1.0, n, dtype=np.float64)
        window = np.exp(-3.5 * np.abs(x))
        return np.round(window * (1 << 24)) / (1 << 24)
    # Hann via raised-cosine; quantize to freeze cross-platform libm differences.
    if n == 1:
        return np.ones(1, dtype=np.float64)
    phase = np.arange(n, dtype=np.float64) / (n - 1)
    window = 0.5 - 0.5 * np.cos(2.0 * np.pi * phase)
    return np.round(window * (1 << 24)) / (1 << 24)


def _read_pitched_grain(
    planar: np.ndarray,
    src: int,
    grain: int,
    rate: float,
) -> np.ndarray:
    """Read `grain` samples starting near `src`, pitched by playback `rate` (2^(cents/1200))."""
    channels, n_samples = planar.shape
    rate = float(np.clip(rate, 0.25, 4.0))
    positions = src + np.arange(grain, dtype=np.float64) * rate
    positions = np.clip(positions, 0.0, max(0.0, n_samples - 1.000001))
    i0 = np.floor(positions).astype(np.int64)
    i1 = np.minimum(i0 + 1, n_samples - 1)
    frac = positions - i0
    out = np.empty((channels, grain), dtype=np.float64)
    for ch in range(channels):
        out[ch] = planar[ch, i0] * (1.0 - frac) + planar[ch, i1] * frac
    return out


@register_node
class Granulate(GroovyNode):
    """Offline granulator. Curves drive size, hop, pitch spread, density, and stereo width."""

    CATEGORY = "GroovyUI/Core"
    PROVENANCE_PASSTHROUGH = True
    RETURN_TYPES = ("AUDIO",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"audio": ("AUDIO",)},
            "optional": {
                "grain_ms_curve": ("AUTOMATION",),
                "hop_ms_curve": ("AUTOMATION",),
                "pitch_cents_curve": ("AUTOMATION",),
                "density_curve": ("AUTOMATION",),
                "width_curve": ("AUTOMATION",),
                "grain_ms": ("FLOAT", {"default": 50.0, "min": 5.0, "max": 200.0}),
                "hop_ms": ("FLOAT", {"default": 20.0, "min": 1.0, "max": 100.0}),
                "pitch_cents": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1200.0}),
                "density": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 200.0}),
                "spray": ("INT", {"default": 1, "min": 1, "max": 16}),
                "width": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0}),
                "window": ("STRING", {"default": "hann"}),
                "window_alpha": ("FLOAT", {"default": 0.5, "min": 0.05, "max": 1.0}),
                "scatter_ms": ("FLOAT", {"default": 120.0, "min": 0.0, "max": 1000.0}),
                "wet_start": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0}),
                "wet_end": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 2147483647}),
            },
        }

    def run(self, audio: AudioBuffer, **kwargs) -> tuple[AudioBuffer]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")
        grain_ms = float(kwargs.get("grain_ms", 50.0))
        hop_ms = float(kwargs.get("hop_ms", 20.0))
        pitch_cents = float(kwargs.get("pitch_cents", 0.0))
        density = float(kwargs.get("density", 0.0))
        spray = max(1, int(kwargs.get("spray", 1)))
        width = float(np.clip(float(kwargs.get("width", 0.0)), 0.0, 1.0))
        window_kind = str(kwargs.get("window", "hann"))
        window_alpha = float(kwargs.get("window_alpha", 0.5))
        scatter_ms = float(kwargs.get("scatter_ms", 120.0))
        wet_start = float(np.clip(float(kwargs.get("wet_start", 0.0)), 0.0, 1.0))
        wet_end = float(np.clip(float(kwargs.get("wet_end", 1.0)), 0.0, 1.0))
        seed = int(kwargs.get("seed", 0))
        grain_curve: AutomationBuffer | None = kwargs.get("grain_ms_curve")
        hop_curve: AutomationBuffer | None = kwargs.get("hop_ms_curve")
        pitch_curve: AutomationBuffer | None = kwargs.get("pitch_cents_curve")
        density_curve: AutomationBuffer | None = kwargs.get("density_curve")
        width_curve: AutomationBuffer | None = kwargs.get("width_curve")

        _, pcm = self._ctx.cache.load_audio(audio.id)
        planar = np.asarray(pcm, dtype=np.float64)
        if planar.ndim == 1:
            planar = planar.reshape(1, -1)
        sr = int(audio.sample_rate)
        in_channels, n_samples = planar.shape
        if n_samples == 0:
            buffer = AudioBuffer.from_planar(
                planar,
                sr,
                source_node_type="Granulate",
                channel_layout=audio.channel_layout,
            )
            inherit_format_meta(buffer, audio)
            self._ctx.cache.write_audio(buffer, planar)
            return (buffer,)

        def series(curve: AutomationBuffer | None, constant: float, lo: float, hi: float) -> np.ndarray:
            if curve is not None:
                return np.clip(curve.resample_to(n_samples), lo, hi)
            return np.full(n_samples, constant, dtype=np.float64)

        grain_ms_series = series(grain_curve, grain_ms, 5.0, 200.0)
        hop_ms_series = series(hop_curve, hop_ms, 1.0, 100.0)
        pitch_series = series(pitch_curve, pitch_cents, 0.0, 1200.0)
        density_series = series(density_curve, density, 0.0, 200.0)
        width_series = series(width_curve, width, 0.0, 1.0)

        max_width = float(np.max(width_series)) if n_samples else 0.0
        out_channels = 2 if max_width > 1e-6 or in_channels >= 2 else 1
        if in_channels == 1 and out_channels == 2:
            source = np.vstack([planar, planar])
        elif in_channels > out_channels:
            source = planar[:out_channels]
        else:
            source = planar

        dry = source
        scatter = max(0, int(round(sr * scatter_ms / 1000.0)))
        rng = np.random.default_rng(seed)
        wet = np.zeros((out_channels, n_samples), dtype=np.float64)
        weight = np.zeros(n_samples, dtype=np.float64)

        onsets: list[int] = []
        out_pos = 0
        while out_pos < n_samples:
            onsets.append(out_pos)
            hop = max(1, int(round(sr * float(hop_ms_series[out_pos]) / 1000.0)))
            out_pos += hop

        dens_pos = 0
        while dens_pos < n_samples:
            d = float(density_series[dens_pos])
            if d > 0.05:
                onsets.append(dens_pos)
                dens_pos += max(1, int(round(sr / d)))
            else:
                dens_pos += max(1, int(round(sr * float(hop_ms_series[dens_pos]) / 1000.0)))

        for onset in sorted(set(onsets)):
            t = onset / max(n_samples - 1, 1)
            amount = wet_start + (wet_end - wet_start) * t
            grain = max(8, int(round(sr * float(grain_ms_series[onset]) / 1000.0)))
            window = _grain_window(window_kind, grain, window_alpha)
            spread = float(pitch_series[onset])
            width_amt = float(width_series[onset])
            scatter_amt = int(round(scatter * amount))
            for spray_i in range(spray):
                # Primary grain stays on the hop onset (golden-stable); spray copies get time jitter.
                if spray_i > 0 and scatter_amt > 0:
                    time_jitter = int(rng.integers(-scatter_amt, scatter_amt + 1))
                else:
                    time_jitter = 0
                place = int(np.clip(onset + time_jitter, 0, max(0, n_samples - 1)))
                src_jitter = int(rng.integers(-scatter_amt, scatter_amt + 1)) if scatter_amt > 0 else 0
                src = int(np.clip(onset + src_jitter, 0, max(0, n_samples - 1)))
                cents = float(rng.uniform(-spread, spread)) if spread > 0 else 0.0
                rate = float(2.0 ** (cents / 1200.0))
                if abs(rate - 1.0) < 1e-12:
                    take = min(grain, n_samples - place, n_samples - src)
                else:
                    take = min(grain, n_samples - place)
                if take <= 0:
                    continue
                if abs(rate - 1.0) < 1e-12:
                    chunk = np.asarray(source[:, src : src + take], dtype=np.float64)
                else:
                    chunk = _read_pitched_grain(source, src, take, rate)
                w = window[:take]
                if out_channels == 2:
                    pan = float(rng.uniform(-width_amt, width_amt)) if width_amt > 0 else 0.0
                    angle = (pan + 1.0) * (np.pi / 4.0)
                    gains = (np.cos(angle), np.sin(angle))
                    mono = np.mean(chunk, axis=0) if chunk.shape[0] > 1 else chunk[0]
                    for ch, g in enumerate(gains):
                        wet[ch, place : place + take] += mono * w * g
                else:
                    wet[:, place : place + take] += chunk[:out_channels] * w
                weight[place : place + take] += w

        safe_weight = np.maximum(weight, 1e-6)
        wet /= safe_weight
        env = np.linspace(wet_start, wet_end, n_samples, dtype=np.float64)
        if dry.shape[0] != out_channels:
            if dry.shape[0] == 1 and out_channels == 2:
                dry = np.vstack([dry, dry])
            else:
                dry = dry[:out_channels]
        out = dry * (1.0 - env) + wet * env
        peak = float(np.max(np.abs(out))) if out.size else 0.0
        if peak > 1.0:
            out = out / peak

        layout = "stereo" if out_channels == 2 else audio.channel_layout
        buffer = AudioBuffer.from_planar(
            out,
            sr,
            source_node_type="Granulate",
            channel_layout=layout,
        )
        inherit_format_meta(buffer, audio)
        if out_channels == 2:
            buffer.channel_layout = "stereo"
        self._ctx.cache.write_audio(buffer, out)
        return (buffer,)

