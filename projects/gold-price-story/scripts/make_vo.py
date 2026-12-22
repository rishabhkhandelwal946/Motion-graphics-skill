"""Voice every beat of plan/beats.json, build the timeline and the narration track.

Voice: local Kokoro TTS (Apache-2.0 weights), a blend of two deep male voices
(70% am_onyx, 30% bm_george), slowed to 0.88x, then mastered for a deep, slightly
gruff, resonant narrator: −1 semitone, low-mid warmth, light saturation, compression.
It is a generic deep narrator and does not imitate any real person.

Outputs
  src/timeline.js           window.TL = {beats, ann, total} (times in seconds)
  assets/vo/vo_raw.wav      dry narration placed on the timeline (24 kHz)
  assets/vo/vo.wav          mastered narration (48 kHz)
  cache/vo/lines/<id>.wav   one dry clip per line
Usage: python3 scripts/make_vo.py
"""
import json, os, re, subprocess, sys
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
MODEL_DIR = os.environ.get('KOKORO_DIR', '/home/user/models')
SPEED, PAUSE, SENT_PAUSE = 0.88, 0.5, 0.42
SLOW, FAST_MULT = 1.5, 5.0              # steep beats: slow-mo time for the first 10%, then 5x that speed
FAST = 0.9 / (FAST_MULT * 0.1 / SLOW)  # time for the remaining 90% at 5x speed (= 2.7 s)

data = json.load(open(P('plan', 'beats.json')))
k = Kokoro(os.path.join(MODEL_DIR, 'kokoro-v1.0.onnx'), os.path.join(MODEL_DIR, 'voices-v1.0.bin'))
voice = 0.7 * k.get_voice_style('am_onyx') + 0.3 * k.get_voice_style('bm_george')
os.makedirs(P('cache', 'vo', 'lines'), exist_ok=True); os.makedirs(P('assets', 'vo'), exist_ok=True)

def tts_text(s):
    # spoken-form fixes for the TTS only (captions keep the written form)
    s = re.sub(r'\blakh\b', 'lock', s)        # Indian "laakh" /lɑːk/, not American "lack"
    return s

def speak(text, bid):
    parts = [p.strip() for p in text.split('...') if p.strip()]
    sr, chunks, marks = 24000, [], []
    for i, part in enumerate(parts):
        a, sr = k.create(tts_text(part), voice=voice, speed=SPEED, lang='en-us', sentence_pause=SENT_PAUSE)
        marks.append((sum(len(c) for c in chunks) / sr, part)); chunks.append(a)
        if i < len(parts) - 1: chunks.append(np.zeros(int(PAUSE * sr), np.float32))
    a = np.concatenate(chunks)
    sf.write(P('cache', 'vo', 'lines', bid + '.wav'), a, sr)
    return a, sr, marks

LEAD = {'card': 0.75, 'hook1': 0.35, 'hook2': 0.3, 'hook3': 0.25, 'title': 0.7, 'move': 0.1, 'hold': 0.3,
        'zoomout': 0.4, 'verdict': 0.5, 'tiles': 0.3, 'final': 0.4, 'steep': 0.15}
TAIL = 0.45
t, beats, track = 0.0, [], []
for b in data['beats']:
    b = dict(b); vo_len = 0.0
    if b.get('vo'):
        a, sr, marks = speak(b['vo'], b['id']); vo_len = len(a) / sr
    lead = LEAD.get(b['type'], 0.3)
    if b['type'] == 'steep':
        zoom = max(0.9, lead + vo_len + 0.2 - SLOW)
        b['phase'] = {'zoom': round(zoom, 3), 'slow': SLOW, 'fast': round(FAST, 3)}
        dur = zoom + SLOW + FAST + 0.25
    else:
        dur = max(b.get('min', 2.0), lead + vo_len + TAIL)
    b['t0'], b['t1'] = round(t, 3), round(t + dur, 3)
    if vo_len:
        b['voT0'], b['voDur'] = round(t + lead, 3), round(vo_len, 3)
        # caption chunks: one per '...' part, words spread by length (refined by align_whisper.py)
        b['cap'] = [{'t': round(t + lead + m, 3), 'text': s} for m, s in marks]
        track.append((t + lead, a, sr))
    beats.append(b); t += dur
total = round(t, 3)

sr = 24000
raw = np.zeros(int((total + 1) * sr), np.float32)
for t0, a, _ in track:
    i = int(t0 * sr); raw[i:i + len(a)] += a
sf.write(P('assets', 'vo', 'vo_raw.wav'), raw, sr)
# master: pitch −1 semitone (keeps duration), warmth, light grit, compression, de-harsh
ratio = 2 ** (-1 / 12)
chain = (f"asetrate={sr}*{ratio:.6f},aresample=48000,atempo={1/ratio:.6f},"
         "highpass=f=55,equalizer=f=140:t=q:w=1:g=3.5,equalizer=f=320:t=q:w=1.2:g=-1.5,"
         "equalizer=f=2600:t=q:w=1.5:g=1.5,equalizer=f=7500:t=q:w=1:g=-2.5,"
         "asoftclip=type=tanh:param=1.4,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3,"
         "aecho=0.8:0.5:28|46:0.10|0.06,loudnorm=I=-16:TP=-2:LRA=7")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', P('assets', 'vo', 'vo_raw.wav'), '-af', chain, '-ar', '48000',
                P('assets', 'vo', 'vo.wav')], check=True)

TL = {'total': total, 'slow': SLOW, 'fast': round(FAST, 3), 'beats': beats, 'ann': data['ann']}
open(P('src', 'timeline.js'), 'w').write('window.TL = ' + json.dumps(TL, ensure_ascii=False, indent=1) + ';\n')
print(f'{len(track)} lines, total {total:.1f} s')
for b in beats: print(f"{b['t0']:7.2f} {b['t1']-b['t0']:5.2f}  {b['type']:8s} {b['id']}")
