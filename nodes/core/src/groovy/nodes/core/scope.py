"""Offline modular oscilloscope — Y-T / X-Y phosphor VIDEO from AUDIO / AUTOMATION."""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

from groovy.executor.audio import AudioBuffer
from groovy.executor.control import AutomationBuffer
from groovy.executor.media_io import write_rgb_frames_to_mp4
from groovy.executor.video import VideoClip
from groovy.node import GroovyNode, register_node
from groovy.nodes.core.modular_synth import automation_or_const
from groovy.nodes.core.scan_processor import _phosphor_rgb, _stamp_polyline


SCOPE_LOOKS = (
    "Phosphor Green",
    "Amber Terminal",
    "Classic Blue",
    "Lissajous",
    "Triggered Edge",
    "Long Persistence",
    "Wire Trace",
    "AC Couple",
)

SCOPE_MODES = ("yt", "xy")
TRIGGER_MODES = ("auto", "normal", "single")
TRIGGER_SLOPES = ("rise", "fall")
COUPLING_MODES = ("dc", "ac")


def _load_mono(ctx, buf: AudioBuffer, frame_count: int | None = None) -> np.ndarray:
    _, pcm = ctx.cache.load_audio(buf.id)
    pcm = np.asarray(pcm, dtype=np.float64)
    if pcm.ndim == 1:
        mono = pcm
    else:
        mono = np.mean(pcm, axis=0)
    if frame_count is None:
        return mono
    if mono.size == frame_count:
        return mono
    if mono.size == 0:
        return np.zeros(frame_count, dtype=np.float64)
    x_old = np.linspace(0.0, 1.0, mono.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, frame_count, endpoint=False)
    return np.interp(x_new, x_old, mono).astype(np.float64)


def _load_stereo_pair(ctx, buf: AudioBuffer, frame_count: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (left, right) resampled to ``frame_count``. Mono → duplicate."""
    _, pcm = ctx.cache.load_audio(buf.id)
    pcm = np.asarray(pcm, dtype=np.float64)
    if pcm.ndim == 1:
        left = right = pcm
    else:
        left = pcm[0]
        right = pcm[1] if pcm.shape[0] > 1 else pcm[0]

    def _fit(ch: np.ndarray) -> np.ndarray:
        if ch.size == frame_count:
            return ch.astype(np.float64)
        if ch.size == 0:
            return np.zeros(frame_count, dtype=np.float64)
        x_old = np.linspace(0.0, 1.0, ch.size, endpoint=False)
        x_new = np.linspace(0.0, 1.0, frame_count, endpoint=False)
        return np.interp(x_new, x_old, ch).astype(np.float64)

    return _fit(left), _fit(right)


def _signal_or_default(
    ctx,
    *,
    curve: AutomationBuffer | None,
    audio: AudioBuffer | None,
    frame_count: int,
    default: float,
) -> np.ndarray:
    if audio is not None:
        return _load_mono(ctx, audio, frame_count)
    if curve is not None:
        return automation_or_const(curve, frame_count, default)
    return np.full(frame_count, float(default), dtype=np.float64)


def _ac_couple(sig: np.ndarray, sample_rate: int) -> np.ndarray:
    """Simple 1-pole high-pass (~5 Hz) for AC coupling."""
    if sig.size < 2:
        return sig
    from scipy import signal as scipy_signal

    # First-order Butterworth high-pass at 5 Hz.
    wn = min(0.99, 5.0 / max(sample_rate / 2.0, 1.0))
    b, a = scipy_signal.butter(1, wn, btype="highpass")
    return scipy_signal.lfilter(b, a, sig).astype(np.float64)


def _apply_channel(
    sig: np.ndarray,
    *,
    volts_div: float,
    position: float,
    invert: bool,
    coupling: str,
    sample_rate: int,
) -> np.ndarray:
    y = np.asarray(sig, dtype=np.float64)
    if invert:
        y = -y
    if str(coupling).lower() == "ac":
        y = _ac_couple(y, sample_rate)
    scale = 1.0 / max(1e-6, float(volts_div))
    return y * scale + float(position)


def _find_triggers(
    sig: np.ndarray,
    *,
    level: float,
    slope: str,
    holdoff: int,
) -> np.ndarray:
    """Sample indices of trigger events."""
    if sig.size < 3:
        return np.array([0], dtype=np.int64)
    s = str(slope).lower()
    prev = sig[:-1]
    cur = sig[1:]
    if s == "fall":
        hits = np.where((prev >= level) & (cur < level))[0] + 1
    else:
        hits = np.where((prev <= level) & (cur > level))[0] + 1
    if hits.size == 0:
        return np.array([0], dtype=np.int64)
    kept: list[int] = []
    last = -10**9
    hold = max(1, int(holdoff))
    for idx in hits.tolist():
        if idx - last >= hold:
            kept.append(int(idx))
            last = idx
    return np.asarray(kept if kept else [0], dtype=np.int64)


def render_scope_frames(
    *,
    x: np.ndarray,
    y: np.ndarray,
    beam: np.ndarray,
    sample_rate: int,
    mode: str,
    time_div_ms: float,
    divisions_h: int,
    trigger_mode: str,
    trigger_level: float,
    trigger_slope: str,
    trigger_holdoff_ms: float,
    persistence: float,
    intensity: float,
    focus: float,
    phosphor_hue: float,
    phosphor_sat: float,
    grid: bool,
    width: int,
    height: int,
    fps: float,
) -> np.ndarray:
    """Bake phosphor oscilloscope frames (Y-T or X-Y)."""
    frame_count = int(x.shape[0])
    n_video = max(1, int(round(frame_count / max(sample_rate, 1) * max(fps, 1.0))))
    samples_per_frame = max(1, frame_count // n_video)
    window = max(
        32,
        int(round((float(time_div_ms) * 0.001) * float(divisions_h) * sample_rate)),
    )
    holdoff = max(1, int(round((float(trigger_holdoff_ms) * 0.001) * sample_rate)))
    triggers = _find_triggers(
        y,
        level=float(trigger_level),
        slope=trigger_slope,
        holdoff=holdoff,
    )
    tmode = str(trigger_mode).lower()
    phosphor = _phosphor_rgb(phosphor_hue, phosphor_sat)
    frames = np.zeros((n_video, height, width, 3), dtype=np.float64)
    persist = float(np.clip(persistence, 0.0, 1.0))
    decay = 0.15 + 0.82 * persist
    canvas = np.zeros((height, width, 3), dtype=np.float64)
    cx = (width - 1) * 0.5
    cy = (height - 1) * 0.5
    single_armed = True
    trig_i = 0

    for fi in range(n_video):
        start = fi * samples_per_frame
        stop = min(frame_count, start + samples_per_frame)
        mid = (start + stop) // 2

        if str(mode).lower() == "xy":
            chunk_x = x[start:stop]
            chunk_y = y[start:stop]
            chunk_b = beam[start:stop]
            if chunk_x.size < 2:
                chunk_x = np.pad(chunk_x, (0, max(0, 2 - chunk_x.size)), mode="edge")
                chunk_y = np.pad(chunk_y, (0, max(0, 2 - chunk_y.size)), mode="edge")
                chunk_b = np.pad(chunk_b, (0, max(0, 2 - chunk_b.size)), mode="edge")
            # Downsample for stamp budget.
            step = max(1, chunk_x.size // 800)
            xs = cx + chunk_x[::step] * (width * 0.42)
            ys = cy - chunk_y[::step] * (height * 0.42)
            bright = np.clip(
                float(intensity) * (0.55 + 0.45 * (0.5 + 0.5 * chunk_b[::step])),
                0.0,
                2.5,
            )
        else:
            # Y-T: horizontal = time within trigger window.
            if tmode == "single" and not single_armed:
                trig_start = max(0, frame_count - window)
            elif tmode == "normal":
                while trig_i + 1 < triggers.size and triggers[trig_i] < mid:
                    trig_i += 1
                trig_start = int(triggers[max(0, trig_i - 1)])
                if triggers[max(0, trig_i - 1)] > mid + window:
                    # No recent trigger — blank for normal mode.
                    trig_start = -1
            else:
                # auto: prefer trigger near mid, else free-run
                while trig_i + 1 < triggers.size and triggers[trig_i] < mid:
                    trig_i += 1
                cand = int(triggers[max(0, min(trig_i, triggers.size - 1))])
                if abs(cand - mid) < window * 2:
                    trig_start = cand
                else:
                    trig_start = max(0, mid - window // 8)

            if tmode == "single" and single_armed and triggers.size:
                # First trigger at or after 0.
                trig_start = int(triggers[0])
                single_armed = False

            if trig_start < 0:
                xs = np.array([0.0, float(width - 1)])
                ys = np.array([float(cy), float(cy)])
                bright = np.array([0.0, 0.0])
            else:
                a = int(trig_start)
                b = min(frame_count, a + window)
                if b - a < 2:
                    a = max(0, frame_count - window)
                    b = frame_count
                chunk_y = y[a:b]
                chunk_b = beam[a:b]
                step = max(1, chunk_y.size // 1000)
                t = np.linspace(0.0, 1.0, chunk_y[::step].size, endpoint=True)
                xs = t * (width - 1)
                ys = cy - chunk_y[::step] * (height * 0.42)
                bright = np.clip(
                    float(intensity) * (0.55 + 0.45 * (0.5 + 0.5 * chunk_b[::step])),
                    0.0,
                    2.5,
                )

        if persist > 0.01:
            canvas *= decay
        else:
            canvas.fill(0.0)

        if grid:
            _draw_scope_grid(canvas, phosphor, width, height, divisions_h)

        if xs.size >= 2:
            _stamp_polyline(canvas, xs, ys, bright, phosphor)

        sigma = 0.2 + 1.8 * float(focus)
        if sigma > 0.3:
            for c in range(3):
                canvas[:, :, c] = gaussian_filter(canvas[:, :, c], sigma=sigma * 0.45)

        peak = float(np.max(canvas)) or 1.0
        out = canvas.copy()
        if peak > 1.0:
            out *= 1.0 / peak
        np.clip(out, 0.0, 1.0, out=out)
        frames[fi] = out

    return (frames * 255.0).astype(np.uint8)


def _draw_scope_grid(
    canvas: np.ndarray,
    phosphor: np.ndarray,
    width: int,
    height: int,
    divisions_h: int,
) -> None:
    """Dim CRT reticule."""
    tint = phosphor * 0.12
    divs_h = max(4, int(divisions_h))
    divs_v = 8
    for i in range(divs_h + 1):
        x = int(round(i * (width - 1) / divs_h))
        canvas[:, x, :] = np.maximum(canvas[:, x, :], tint)
    for i in range(divs_v + 1):
        y = int(round(i * (height - 1) / divs_v))
        canvas[y, :, :] = np.maximum(canvas[y, :, :], tint)
    # Center crosshair slightly brighter.
    cx = (width - 1) // 2
    cy = (height - 1) // 2
    canvas[:, cx, :] = np.maximum(canvas[:, cx, :], phosphor * 0.2)
    canvas[cy, :, :] = np.maximum(canvas[cy, :, :], phosphor * 0.2)


@register_node
class Scope(GroovyNode):
    """Modular CRT oscilloscope — offline Y-T / X-Y phosphor VIDEO from patch signals."""

    CATEGORY = "GroovyUI/Modular"
    EXPORT_TIER = "STUDIO_ONLY"
    SAMPLE_ACCURATE = True
    DETERMINISTIC = True
    CACHEABLE = True
    PROVENANCE_CLASS = "human_edited"
    RETURN_TYPES = ("VIDEO",)
    OUTPUT_NAMES = ("video",)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "x": ("AUTOMATION",),
                "y": ("AUTOMATION",),
                "beam": ("AUTOMATION",),
                "x_audio": ("AUDIO",),
                "y_audio": ("AUDIO",),
                "beam_audio": ("AUDIO",),
                # Convenience: stereo AUDIO → L/R for XY, mono sum → Y for Y-T.
                "audio": ("AUDIO",),
                "look": (
                    "STRING",
                    {
                        "default": "Phosphor Green",
                        "choices": list(SCOPE_LOOKS),
                        "description": (
                            "Factory CRT looks. Picking a look loads matching faceplate values "
                            "in the Inspector."
                        ),
                    },
                ),
                "mode": (
                    "STRING",
                    {
                        "default": "yt",
                        "choices": list(SCOPE_MODES),
                        "description": "yt = timebase (classic scope); xy = Lissajous.",
                    },
                ),
                # Vertical
                "volts_div": (
                    "FLOAT",
                    {
                        "default": 1.0,
                        "min": 0.05,
                        "max": 8.0,
                        "description": "Vertical scale (1.0 ≈ ±1 fills the CRT height).",
                    },
                ),
                "volts_div_x": (
                    "FLOAT",
                    {
                        "default": 1.0,
                        "min": 0.05,
                        "max": 8.0,
                        "description": "X channel scale (XY mode / dual).",
                    },
                ),
                "position_y": (
                    "FLOAT",
                    {"default": 0.0, "min": -1.5, "max": 1.5, "description": "Vertical offset."},
                ),
                "position_x": (
                    "FLOAT",
                    {"default": 0.0, "min": -1.5, "max": 1.5, "description": "Horizontal offset (XY)."},
                ),
                "invert_y": ("BOOLEAN", {"default": False}),
                "invert_x": ("BOOLEAN", {"default": False}),
                "coupling": (
                    "STRING",
                    {
                        "default": "dc",
                        "choices": list(COUPLING_MODES),
                        "description": "dc = pass DC; ac ≈ 5 Hz high-pass.",
                    },
                ),
                # Horizontal / timebase
                "time_div_ms": (
                    "FLOAT",
                    {
                        "default": 5.0,
                        "min": 0.1,
                        "max": 500.0,
                        "description": "Milliseconds per horizontal division (Y-T).",
                    },
                ),
                "divisions_h": (
                    "INT",
                    {
                        "default": 10,
                        "min": 4,
                        "max": 16,
                        "description": "Horizontal divisions across the CRT.",
                    },
                ),
                # Trigger
                "trigger_mode": (
                    "STRING",
                    {
                        "default": "auto",
                        "choices": list(TRIGGER_MODES),
                        "description": "auto free-runs; normal waits for edge; single fires once.",
                    },
                ),
                "trigger_level": (
                    "FLOAT",
                    {"default": 0.0, "min": -1.5, "max": 1.5},
                ),
                "trigger_slope": (
                    "STRING",
                    {
                        "default": "rise",
                        "choices": list(TRIGGER_SLOPES),
                    },
                ),
                "trigger_holdoff_ms": (
                    "FLOAT",
                    {
                        "default": 2.0,
                        "min": 0.0,
                        "max": 200.0,
                        "description": "Minimum gap between triggers.",
                    },
                ),
                # Display
                "persistence": (
                    "FLOAT",
                    {
                        "default": 0.35,
                        "min": 0.0,
                        "max": 1.0,
                        "description": "Phosphor trail (0 = erase each frame, 1 = long glow).",
                    },
                ),
                "intensity": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0}),
                "focus": (
                    "FLOAT",
                    {
                        "default": 0.28,
                        "min": 0.0,
                        "max": 1.0,
                        "description": "0 = hard trace, 1 = soft CRT bloom.",
                    },
                ),
                "phosphor_hue": ("FLOAT", {"default": 0.33, "min": 0.0, "max": 1.0}),
                "phosphor_sat": (
                    "FLOAT",
                    {
                        "default": 0.9,
                        "min": 0.0,
                        "max": 1.0,
                        "description": "0 = grayscale; ~0.9 = classic phosphor tint.",
                    },
                ),
                "grid": ("BOOLEAN", {"default": True}),
                # Output
                "width": ("INT", {"default": 640, "min": 160, "max": 1280}),
                "height": ("INT", {"default": 360, "min": 120, "max": 720}),
                "fps": ("FLOAT", {"default": 24.0, "min": 6.0, "max": 60.0}),
                "duration_sec": ("FLOAT", {"default": 2.0, "min": 0.25, "max": 30.0}),
                "sample_rate": ("INT", {"default": 48000, "min": 8000, "max": 96000}),
            },
        }

    def run(self, **kwargs) -> tuple[VideoClip]:
        if not self._ctx:
            raise RuntimeError("Node context not bound")

        sample_rate = int(np.clip(int(kwargs.get("sample_rate", 48000)), 8000, 96000))
        duration_sec = float(np.clip(float(kwargs.get("duration_sec", 2.0)), 0.25, 30.0))
        fps = float(np.clip(float(kwargs.get("fps", 24.0)), 6.0, 60.0))
        mode = str(kwargs.get("mode", "yt") or "yt").lower()

        drivers: list[int] = []
        for key in ("x", "y", "beam"):
            curve = kwargs.get(key)
            if isinstance(curve, AutomationBuffer):
                drivers.append(int(curve.frame_count))
        for key in ("x_audio", "y_audio", "beam_audio", "audio"):
            audio = kwargs.get(key)
            if isinstance(audio, AudioBuffer):
                _, pcm = self._ctx.cache.load_audio(audio.id)
                drivers.append(max(1, int(pcm.shape[-1])))

        frame_count = max(drivers) if drivers else max(1, int(round(duration_sec * sample_rate)))

        stereo = kwargs.get("audio") if isinstance(kwargs.get("audio"), AudioBuffer) else None
        if stereo is not None and kwargs.get("x_audio") is None and kwargs.get("y_audio") is None:
            left, right = _load_stereo_pair(self._ctx, stereo, frame_count)
            if mode == "xy":
                x_raw, y_raw = left, right
            else:
                x_raw = np.zeros(frame_count, dtype=np.float64)
                y_raw = 0.5 * (left + right)
        else:
            x_raw = _signal_or_default(
                self._ctx,
                curve=kwargs.get("x") if isinstance(kwargs.get("x"), AutomationBuffer) else None,
                audio=kwargs.get("x_audio") if isinstance(kwargs.get("x_audio"), AudioBuffer) else None,
                frame_count=frame_count,
                default=0.0,
            )
            y_raw = _signal_or_default(
                self._ctx,
                curve=kwargs.get("y") if isinstance(kwargs.get("y"), AutomationBuffer) else None,
                audio=kwargs.get("y_audio") if isinstance(kwargs.get("y_audio"), AudioBuffer) else None,
                frame_count=frame_count,
                default=0.0,
            )
            # Y-T with only x_audio wired: treat as vertical.
            if (
                mode != "xy"
                and isinstance(kwargs.get("x_audio"), AudioBuffer)
                and kwargs.get("y_audio") is None
                and kwargs.get("y") is None
                and float(np.max(np.abs(y_raw))) < 1e-9
            ):
                y_raw = x_raw
                x_raw = np.zeros_like(y_raw)

        beam = _signal_or_default(
            self._ctx,
            curve=kwargs.get("beam") if isinstance(kwargs.get("beam"), AutomationBuffer) else None,
            audio=kwargs.get("beam_audio") if isinstance(kwargs.get("beam_audio"), AudioBuffer) else None,
            frame_count=frame_count,
            default=0.0,
        )

        coupling = str(kwargs.get("coupling", "dc") or "dc")
        x = _apply_channel(
            x_raw,
            volts_div=float(kwargs.get("volts_div_x", kwargs.get("volts_div", 1.0))),
            position=float(kwargs.get("position_x", 0.0)),
            invert=bool(kwargs.get("invert_x", False)),
            coupling=coupling,
            sample_rate=sample_rate,
        )
        y = _apply_channel(
            y_raw,
            volts_div=float(kwargs.get("volts_div", 1.0)),
            position=float(kwargs.get("position_y", 0.0)),
            invert=bool(kwargs.get("invert_y", False)),
            coupling=coupling,
            sample_rate=sample_rate,
        )

        width = int(kwargs.get("width", 640))
        height = int(kwargs.get("height", 360))
        width -= width % 2
        height -= height % 2
        width = int(np.clip(width, 160, 1280))
        height = int(np.clip(height, 120, 720))

        rgb = render_scope_frames(
            x=x,
            y=y,
            beam=beam,
            sample_rate=sample_rate,
            mode=mode,
            time_div_ms=float(kwargs.get("time_div_ms", 5.0)),
            divisions_h=int(kwargs.get("divisions_h", 10)),
            trigger_mode=str(kwargs.get("trigger_mode", "auto") or "auto"),
            trigger_level=float(kwargs.get("trigger_level", 0.0)),
            trigger_slope=str(kwargs.get("trigger_slope", "rise") or "rise"),
            trigger_holdoff_ms=float(kwargs.get("trigger_holdoff_ms", 2.0)),
            persistence=float(kwargs.get("persistence", 0.35)),
            intensity=float(kwargs.get("intensity", 1.0)),
            focus=float(kwargs.get("focus", 0.28)),
            phosphor_hue=float(kwargs.get("phosphor_hue", 0.33)),
            phosphor_sat=float(kwargs.get("phosphor_sat", 0.9)),
            grid=bool(kwargs.get("grid", True)),
            width=width,
            height=height,
            fps=fps,
        )

        clip = VideoClip.create(
            "",
            source_node_type="Scope",
            width=width,
            height=height,
        )
        dest = self._ctx.cache.cache_dir / f"{clip.id}.mp4"
        write_rgb_frames_to_mp4(rgb, dest, fps=fps)
        rel = str(dest.relative_to(self._ctx.cache.project_dir)).replace("\\", "/")
        clip.path = rel
        self._ctx.cache.write_video(clip)
        return (clip,)
