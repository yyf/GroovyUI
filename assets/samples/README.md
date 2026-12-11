# Bundled starter media for templates (copied into workspace on server start).
#
# License / provenance: keep a license line for every shipped file before public
# OSS release. Do not add unlicensed commercial music, stock footage, or model
# weights here. Third-party recordings need attribution and redistribution rights.
# Add files here — not under `workspace/` (gitignored).
#
# Shipped demos:
# - `podcast_denoise_demo.wav` — Podcast Denoise / speech templates.
#   Provenance: committed 2026-09-09 as a studio demo WAV. Source recording
#   license is not embedded in the file — confirm original capture rights
#   before treating redistribution as cleared.
# - `stem_separation_demo.wav` — Isolate to Transcribe / stem templates.
#   Provenance: committed 2026-09-09; encoded with Lavf. Source music rights
#   are not recorded — confirm before treating redistribution as cleared.
# - `video480p.mov` — Video to Audio / MuxVideo. Provenance not recorded.
# - `Fort-Zeelandia.png` — LoadImage / image-conditioned GenerateVideo.
#   File metadata marks a screenshot of a Fort Zeelandia photograph. Author
#   and license are not recorded — do not treat as cleared stock media.
# - `automation_cc7.mid` — LoadMIDI / MIDIToFloat / MIDINoteGate Help examples.
#   Project-authored CC7 automation sketch (no third-party composition).
#
# Cold/hero Whisper gates use tracked `tests/golden/fixtures/dialogue_48k.wav`
# (not this folder — `*.wav` is gitignored here except allowlisted demos).
#
# `archived/` is local-only (gitignored).
