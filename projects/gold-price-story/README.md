# 26 Years of Gold – price of 10 g in India, 2000 → 2026 (v2, narrated, paper-cut)

A ≈4-minute narrated data story made with the motion-video-director skill. Visuals are drawn in code (Canvas 2D, paper-cut style), the narration is a local synthetic voice, and the music/SFX are synthesized. Whisper checks the narration and times the subtitles.

- Video: `renders/final/gold_26_years_v2_web.mp4`
- Live version: open `src/index.html` (needs `timeline.js`, `words.js`, `fonts/`, and `audio.mp3` next to it)

Pipeline:
```bash
python3 scripts/make_vo.py            # plan/beats.json → narration + src/timeline.js (needs kokoro-onnx + model files in $KOKORO_DIR)
python3 scripts/align_whisper.py --fresh   # Whisper QA + word timings → src/words.js, plan/whisper_qa.txt
python3 scripts/make_audio.py         # music + SFX from the timeline, ducked under the VO → assets/mix.wav
node src/render.js --from 0 --to 9999 --fps 30 --scale 1 --out renders/final/gold_26_years_v2.mp4 --audio assets/mix.wav
node scripts/preview.mjs 86 94        # contact sheet of one section
```
Edit any line in `plan/beats.json` and re-run the first three steps: every scene re-times itself to the new narration.

Data and sources: `plan/data.md`. Fonts: Fraunces, Caveat Brush, Instrument Sans (SIL OFL, `src/fonts/`).
