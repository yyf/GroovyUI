from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any

from groovy.executor.cache import CacheStore
from groovy.nodes.ai.inference import (
    require_model,
    run_ambisonic_trajectory_extract,
    run_ambisonic_upmix,
    run_audio_to_midi,
    run_binaural_render,
    run_deepfake_detect,
    run_detect_watermark,
    run_embed_watermark,
    run_denoise,
    run_diarize_transcribe,
    run_generate_audio,
    run_generate_image,
    run_generate_midi,
    run_generate_video,
    run_midi_to_audio,
    run_separate_stems,
    run_separate_to_objects,
    run_sing_from_midi,
    run_spatial_upmix,
    run_tts,
    run_timbre_transfer,
    run_video2audio,
    run_voice_convert,
    run_speech_translate,
    run_translate_text,
    run_whisper_stt,
)

HANDLERS = {
    "Denoise": run_denoise,
    "SeparateStems": run_separate_stems,
    "SeparateToObjects": run_separate_to_objects,
    "AmbisonicUpmix": run_ambisonic_upmix,
    "AmbisonicTrajectoryExtract": run_ambisonic_trajectory_extract,
    "BinauralRender": run_binaural_render,
    "SpatialUpmix": run_spatial_upmix,
    "WhisperSTT": run_whisper_stt,
    "DiarizeTranscribe": run_diarize_transcribe,
    "TranslateText": run_translate_text,
    "GenerateSpeech": run_tts,
    "TTS": run_tts,  # legacy alias
    "VoiceConvert": run_voice_convert,
    "SpeechTranslate": run_speech_translate,
    "TimbreTransfer": run_timbre_transfer,
    "AudioToMIDI": run_audio_to_midi,
    "DeepfakeDetect": run_deepfake_detect,
    "EmbedWatermark": run_embed_watermark,
    "DetectWatermark": run_detect_watermark,
    "MIDIToAudio": run_midi_to_audio,
    "GenerateAudio": run_generate_audio,
    "GenerateImage": run_generate_image,
    "GenerateMidi": run_generate_midi,
    "GenerateVideo": run_generate_video,
    "SingFromMIDI": run_sing_from_midi,
    "Video2Audio": run_video2audio,
}


def _handle_one(payload: dict[str, Any]) -> list[dict[str, Any]]:
    node_type = payload["node_type"]
    project_dir = Path(payload["project_dir"])
    os.environ.setdefault("GROOVY_PROJECT_DIR", str(project_dir.resolve()))
    kwargs = payload["kwargs"]
    cache = CacheStore(project_dir)

    handler = HANDLERS.get(node_type)
    if handler is None:
        raise RuntimeError(f"Unknown AI node type: {node_type}")

    model_id = kwargs.get("model")
    if model_id:
        require_model(project_dir, str(model_id))

    return handler(cache, kwargs)


def _warm_loop() -> None:
    """NDJSON request/response loop — keeps ACE pipeline cache warm across takes."""
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        request_id = None
        try:
            payload = json.loads(line)
            if not isinstance(payload, dict):
                raise RuntimeError("Warm worker payload must be a JSON object")
            request_id = payload.get("request_id")
            if payload.get("cmd") == "shutdown":
                reply = {"ok": True, "shutdown": True, "request_id": request_id}
                sys.stdout.write(json.dumps(reply) + "\n")
                sys.stdout.flush()
                return
            outputs = _handle_one(payload)
            reply = {"ok": True, "outputs": outputs, "request_id": request_id}
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()
        except Exception as exc:  # noqa: BLE001 — per-request isolation in warm loop
            traceback.print_exc(file=sys.stderr)
            reply = {
                "ok": False,
                "error": str(exc) or type(exc).__name__,
                "request_id": request_id,
            }
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


def main() -> None:
    mode = os.environ.get("GROOVY_AI_WORKER_MODE", "").strip().lower()
    if mode == "warm":
        _warm_loop()
        return

    payload = json.loads(sys.stdin.read())
    outputs = _handle_one(payload)
    sys.stdout.write(json.dumps({"outputs": outputs}))


if __name__ == "__main__":
    main()
