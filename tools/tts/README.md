# tools/tts — local PT-BR narration (no paid services)

- `narrate.py JOB_DIR VOICE_PREFIX OUT_DIR [length_scale]` — Piper synthesis per sentence from `JOB_DIR/script.json`,
  best-of-N takes chosen by Whisper (sherpa-onnx) character error rate (`TAKES`, default 6), silence-trimmed,
  assembled at 48 kHz; writes `timeline.json` (measured sentence timings) + `captions_en.srt` / `captions_pt.srt`.
- `verify_sync.py NARRATION.wav FINAL.mp4 timeline.json` — cross-correlation lag per sentence in the final mix.
- `verify_asr.py FINAL.mp4 timeline.json` — Whisper transcript per subtitle window vs script (word accuracy).

Setup (cloud container): `python3 -m venv tools/tts/.venv && tools/tts/.venv/bin/pip install piper-tts sherpa-onnx numpy`.
Models (GitHub releases, Hugging Face is blocked here): `k2-fsa/sherpa-onnx` releases `tts-models/vits-piper-pt_BR-faber-medium.tar.bz2`
and `asr-models/sherpa-onnx-whisper-small.tar.bz2` → `models/` (git-ignored). Env: `PIPER_BIN`, `WHISPER_PREFIX`.

**License warning.** The pt_BR Piper voices (faber, cadu, jeff) use a CC0 dataset but are fine-tuned from the
en_US *lessac* voice, whose Blizzard 2013 dataset licence is research-only (no commercial use). Use these voices for
tests, animatics and internal review only. Commercial publication needs a recorded human voice or a TTS with a
commercial licence (paid; needs approval).
