# 26 Years of Gold – price of 10 g in India, 2000 → 2026

A 90-second data-story motion graphic made with the motion-video-director skill: everything is drawn in code (Canvas 2D) and the soundtrack is synthesized, so there are no third-party assets.

- Video: `renders/final/gold_26_years_v1.mp4`
- Live version: open `src/index.html` in a browser (click to play; with `audio.mp3` next to it, it plays with sound)

Rebuild:
```bash
python3 scripts/make_audio.py assets/music/raw.wav
ffmpeg -i assets/music/raw.wav -af loudnorm=I=-14:TP=-1.5:LRA=11 -ar 48000 assets/music/mix.wav
node src/render.js --from 0 --to 90 --fps 30 --scale 1 --out renders/final/gold_26_years_v1.mp4 --audio assets/music/mix.wav
node scripts/preview.mjs 28 38          # contact sheet of one section
```
Data and sources: `plan/data.md`. Storyboard: `plan/storyboard.md`.
