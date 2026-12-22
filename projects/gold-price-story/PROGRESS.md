# PROGRESS – gold-price-story   (updated 2026-12-22)
Phase: DONE (v1)
Current version: v1 → renders/final/gold_26_years_v1.mp4 (1920×1080, 30 fps, 90 s, H.264 + AAC 48 kHz, −14 LUFS)
Done:
- Data researched (plan/data.md), storyboard (plan/storyboard.md)
- Scene code: src/index.html (deterministic drawFrame(t); also plays live in a browser)
- Soundtrack: scripts/make_audio.py → assets/music/mix.wav (procedural, no licensed assets)
- Contact-sheet checks over the whole timeline, full render v1
Decisions:
- No voiceover: the user asked for a text-led motion graphic, so the VO gate of the skill was skipped; story carried by headings + callouts.
- 2000–2025 = annual averages; 2025-12 and 2026 = market levels on key dates (labelled on screen).
Next step: optional VO script / 9:16 version if the user wants one.
Key files: src/index.html, src/render.js, scripts/make_audio.py, scripts/preview.mjs, plan/*.md
