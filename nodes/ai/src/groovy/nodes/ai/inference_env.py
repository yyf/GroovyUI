from __future__ import annotations

from collections.abc import Callable


def inference_stub_enabled() -> bool:
    """Return True when AI nodes should use stub inference.

    See ``groovy.registry.studio_settings.inference_stub_active`` for precedence.
    """
    from groovy.registry.studio_settings import inference_stub_active

    return inference_stub_active()


def basic_pitch_available() -> bool:
    try:
        import basic_pitch.note_creation  # noqa: F401
        import onnxruntime  # noqa: F401

        return True
    except ImportError:
        return False


def midi_llm_available() -> bool:
    try:
        import anticipation.convert  # noqa: F401
        import torch  # noqa: F401
        import transformers  # noqa: F401

        return True
    except ImportError:
        return False


def musicgen_available() -> bool:
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401

        return True
    except ImportError:
        return False


def musicgen_melody_available() -> bool:
    try:
        import pretty_midi  # noqa: F401
        import torchaudio  # noqa: F401

        return musicgen_available()
    except ImportError:
        return False


def musicgen_small_available() -> bool:
    return musicgen_available()


def stable_audio_available() -> bool:
    try:
        import torchsde  # noqa: F401
        from diffusers import StableAudioPipeline  # noqa: F401

        return True
    except ImportError:
        return False


def stable_audio_small_available() -> bool:
    try:
        import einops  # noqa: F401
        import torch  # noqa: F401
        import stable_audio_tools  # noqa: F401

        return True
    except ImportError:
        return False


def stable_audio_3_available() -> bool:
    try:
        import torch  # noqa: F401
        from stable_audio_3 import StableAudioModel  # noqa: F401

        return True
    except ImportError:
        return False


def ace_step_available() -> bool:
    try:
        import torch  # noqa: F401
        from diffusers import AceStepPipeline  # noqa: F401

        return True
    except ImportError:
        return False


def magenta_rt_available() -> bool:
    try:
        import magenta_rt  # noqa: F401

        return True
    except ImportError:
        return False


def demucs_available() -> bool:
    try:
        import demucs.apply  # noqa: F401
        import torch  # noqa: F401

        return True
    except ImportError:
        return False


def spleeter_available() -> bool:
    try:
        import spleeter.separator  # noqa: F401

        return True
    except ImportError:
        return False


def openunmix_available() -> bool:
    try:
        import openunmix.predict  # noqa: F401
        import torch  # noqa: F401

        return True
    except ImportError:
        return False


def stem_fission_available() -> bool:
    try:
        import stem_fission  # noqa: F401
        import torch  # noqa: F401

        return True
    except ImportError:
        return False


def deepfilternet_available() -> bool:
    from groovy.nodes.ai.deepfilter_compat import deepfilternet_available as _available

    return _available()


def deepfilternet_available_for_project(project_dir: str | None = None) -> bool:
    """Project-scoped readiness (install verify / API cards)."""
    import os
    from pathlib import Path

    from groovy.nodes.ai.deepfilter_compat import deepfilternet_available_inprocess
    from groovy.registry.runtime_provision import dfn_runtime_ready
    from groovy.registry.runtimes import dfn_sidecar_enabled

    if not dfn_sidecar_enabled():
        return deepfilternet_available_inprocess()
    root = Path(project_dir).expanduser().resolve() if project_dir else Path(
        os.environ.get("GROOVY_PROJECT_DIR") or Path.cwd()
    ).expanduser().resolve()
    return dfn_runtime_ready(root)


def whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401

        return True
    except ImportError:
        return False


def kokoro_available() -> bool:
    try:
        import kokoro  # noqa: F401

        return True
    except ImportError:
        return False


def f5_tts_available() -> bool:
    try:
        import f5_tts  # noqa: F401

        return True
    except ImportError:
        return False


def voxcpm2_available() -> bool:
    try:
        import voxcpm  # noqa: F401

        return True
    except ImportError:
        return False


def step_audio_editx_available() -> bool:
    """Install/runtime readiness for Step-Audio-EditX.

    Apple Silicon uses an MLX sidecar (bootstrapped on first real inference).
    CUDA Linux uses torch + transformers (+ vLLM at runtime).
    """
    import platform

    if platform.system() == "Darwin" and platform.machine() == "arm64":
        # Sidecar + mlx-speech are created on first edit; soundfile is enough to stage WAV I/O.
        try:
            import soundfile  # noqa: F401

            return True
        except ImportError:
            return False
    try:
        import huggingface_hub  # noqa: F401
        import librosa  # noqa: F401
        import soundfile  # noqa: F401
        import torch  # noqa: F401
        import torchaudio  # noqa: F401
        import transformers  # noqa: F401

        return True
    except ImportError:
        return False


def audioseal_available() -> bool:
    try:
        import audioseal  # noqa: F401
        import torch  # noqa: F401

        return True
    except ImportError:
        return False


def rave_available() -> bool:
    try:
        import torch  # noqa: F401

        return True
    except ImportError:
        return False


def seamless_available() -> bool:
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401

        return True
    except ImportError:
        return False


def text_mt_available() -> bool:
    try:
        import sentencepiece  # noqa: F401
        import torch  # noqa: F401
        import transformers  # noqa: F401

        return True
    except ImportError:
        return False


def diff_foley_available() -> bool:
    try:
        import librosa  # noqa: F401
        import omegaconf  # noqa: F401
        import soundfile  # noqa: F401
        import torch  # noqa: F401

        return True
    except ImportError:
        return False


def z_image_available() -> bool:
    try:
        from groovy.nodes.ai.backends.z_image_runner import z_image_available as ready

        return ready()
    except Exception:
        return False


def ltx_mlx_available() -> bool:
    try:
        from groovy.nodes.ai.backends.ltx_mlx_runner import available

        return available()
    except Exception:
        return False


def stereo2spatial_available() -> bool:
    try:
        import stereo2spatial  # noqa: F401
        import torch  # noqa: F401

        return True
    except ImportError:
        return False


_MODEL_RUNTIME_CHECKS: dict[str, Callable[[], bool]] = {
    "deepfilternet-v3": deepfilternet_available,
    "basic-pitch": basic_pitch_available,
    "midi-llm": midi_llm_available,
    "midi-gen": lambda: True,
    "demucs-v4": demucs_available,
    "demucs-v4-ht": demucs_available,
    "spleeter-2stems": spleeter_available,
    "openunmix-umx": openunmix_available,
    "stem-fission-v1-small": stem_fission_available,
    "musicgen-melody-small": musicgen_melody_available,
    "musicgen-small": musicgen_small_available,
    "stable-audio-open-1.0": stable_audio_available,
    "stable-audio-open-small": stable_audio_small_available,
    "stable-audio-3-small-music": stable_audio_3_available,
    "stable-audio-3-small-sfx": stable_audio_3_available,
    "ace-step-1.5": ace_step_available,
    "ace-step-1.5-sft": ace_step_available,
    "ace-step-1.5-2b-turbo": ace_step_available,
    "whisper-large-v3-turbo": whisper_available,
    "whisper-small-en": whisper_available,
    "kokoro-82m": kokoro_available,
    "f5-tts-base": f5_tts_available,
    "voxcpm2": voxcpm2_available,
    "step-audio-editx": step_audio_editx_available,
    "audioseal-16bit": audioseal_available,
    "rave-v1": rave_available,
    "seamless-m4t-v2-large": seamless_available,
    "m2m100-418m": text_mt_available,
    "madlad400-3b-mt": text_mt_available,
    "opus-mt-en-es": text_mt_available,
    "opus-mt-en-fr": text_mt_available,
    "diff-foley": diff_foley_available,
    "ltx-2.3-q4": ltx_mlx_available,
    "z-image-turbo": z_image_available,
    "stereo2spatial-v2-binaural": stereo2spatial_available,
    "stereo2spatial-v1": stereo2spatial_available,
}


def model_inference_ready(
    model_id: str,
    *,
    dev_stub: bool = False,
    project_dir: str | None = None,
) -> bool:
    if dev_stub or inference_stub_enabled():
        return True
    if model_id == "deepfilternet-v3":
        return deepfilternet_available_for_project(project_dir)
    checker = _MODEL_RUNTIME_CHECKS.get(model_id)
    if checker is None:
        return True
    return checker()
