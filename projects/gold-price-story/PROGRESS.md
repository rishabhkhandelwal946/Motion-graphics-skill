# PROGRESS – gold-price-story   (updated 2026-12-22)
Phase: DONE (v4 Reel)
Latest: v4 → renders/final/gold_reel_v4_web.mp4 (1080×1920, 71 s). Voice: AI4Bharat Indic Parler-TTS 'Rohit' (venv /home/user/venv-parler, model sha256-verified), best of N takes by Whisper.
  Pipeline: plan/beats_v4.json → scripts/parler_lines.py → scripts/make_timeline_v4.py → scripts/make_audio_v4.py → node src/render.js --page reel4.html
Latest: v3 → renders/final/gold_reel_v3_web.mp4 (1080×1920, 30 fps, 74.6 s, Hinglish VO, pop-up paper diorama)
  Pipeline: plan/beats_v3.json → scripts/make_vo_v3.py → scripts/make_audio_v3.py → node src/render.js --page reel.html ...
  Whisper (small, Hindi) per-line check: plan/whisper_qa_v3.txt
Current version: v2 → renders/final/gold_26_years_v2.mp4 (1920×1080, 30 fps, ≈4:18, H.264 + AAC 48 kHz, −14 LUFS)
v1 (90 s, no narration, dark/Inter look) kept as gold_26_years_v1_web.mp4.

v2 changes (user feedback: too fast / too dense, no audio, "AI slop" look, generic font):
- Narration: 43 lines, deep slightly gruff baritone (Kokoro TTS: 70% am_onyx + 30% bm_george, 0.88x, −1 st, warmth, light grit).
  Generic deep narrator — explicitly not an imitation of any real person.
- Whisper (user's repo rishabhkhandelwal946/whisper, small.en): transcript QA vs script (plan/whisper_qa.txt) + per-word timings → src/words.js for karaoke subtitles.
- Whole timeline driven by the voice: plan/beats.json → scripts/make_vo.py → src/timeline.js.
- Paper-cut look: paper textures, torn-paper sheet transitions, cut-paper chapter illustrations, gold-foil chart line, paper strata area, taped note cards.
- Fonts: Fraunces (headlines/numbers), Caveat Brush (handwritten), Instrument Sans (labels/subtitles) — all OFL.
- Steep moves (2011, 2020, 2025, Jan-2026 peak, 2026 crash): zoom in → first 10% of the segment in slow motion → 5× speed while zooming out, with stamps, letterbox, heartbeat, riser, confetti.
Next step: optional Hindi narration / 9:16 version.
Key files: plan/beats.json, scripts/make_vo.py, scripts/align_whisper.py, scripts/make_audio.py, src/index.html, src/render.js
