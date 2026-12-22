"""v3 Reel narration (Hinglish): voice every beat of plan/beats_v3.json and build src/timeline_v3.js.

Voice: local Kokoro TTS, Hindi voice hm_omega blended 55/45 with the deep English voice am_onyx
(Hindi pronunciation stays clear — checked with Whisper — and the timbre gets deeper), 1.12x pace,
then mastered deep and slightly gruff (−1 semitone, warmth, light saturation, compression).
A generic synthetic narrator; it does not imitate any real person.
Outputs: src/timeline_v3.js, assets/vo/vo_v3.wav, cache/vo/v3/<id>.wav
"""
import json, os, subprocess
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
MODEL_DIR = os.environ.get('KOKORO_DIR', '/home/user/models')
SPEED, PAUSE = 1.12, 0.22
SLOW, FAST_MULT = 1.0, 5.0
FAST = 0.9 / (FAST_MULT * 0.1 / SLOW)   # 1.8 s for the remaining 90% at 5x the slow-mo speed

data = json.load(open(P('plan', 'beats_v3.json')))
k = Kokoro(os.path.join(MODEL_DIR, 'kokoro-v1.0.onnx'), os.path.join(MODEL_DIR, 'voices-v1.0.bin'))
voice = 0.55 * k.get_voice_style('hm_omega') + 0.45 * k.get_voice_style('am_onyx')
os.makedirs(P('cache', 'vo', 'v3'), exist_ok=True); os.makedirs(P('assets', 'vo'), exist_ok=True)

def speak(b):
    hi = [p.strip() for p in b['hi'].split('...') if p.strip()]
    cap = [p.strip() for p in b['cap'].split('...') if p.strip()]
    assert len(hi) == len(cap), b['id']
    sr, chunks, marks = 24000, [], []
    for i, part in enumerate(hi):
        a, sr = k.create(part, voice=voice, speed=SPEED, lang='hi')
        nz = np.nonzero(np.abs(a) > 0.01)[0]; a = a[max(0, nz[0] - 600): nz[-1] + 1800]   # trim silence
        marks.append((sum(len(c) for c in chunks) / sr, len(a) / sr, cap[i])); chunks.append(a)
        if i < len(hi) - 1: chunks.append(np.zeros(int(PAUSE * sr), np.float32))
    a = np.concatenate(chunks); sf.write(P('cache', 'vo', 'v3', b['id'] + '.wav'), a, sr)
    return a, sr, marks

LEAD = {'hook': 0.25, 'hook2': 0.05, 'hold': 0.1, 'move': 0.05, 'steep': 0.1, 'zoomout': 0.15,
        'verdict': 0.25, 'final': 0.3, 'final2': 0.15}
TAIL = {'hook': 0.15, 'hook2': 0.35, 'final2': 0.6}
t, beats, track = 0.0, [], []
for b in data['beats']:
    b = dict(b); vo_len = 0.0
    if b.get('hi'): a, sr, marks = speak(b); vo_len = len(a) / sr
    lead = LEAD.get(b['type'], 0.1)
    if b['type'] == 'steep':
        zoom = max(0.5, lead + vo_len * 0.55 - SLOW)       # narration runs over zoom + slow-mo (+ part of 5x)
        b['phase'] = {'zoom': round(zoom, 3), 'slow': SLOW, 'fast': round(FAST, 3)}
        dur = max(zoom + SLOW + FAST + 0.3, lead + vo_len + 0.15)
    else:
        dur = max(b.get('min', 1.0), lead + vo_len + TAIL.get(b['type'], 0.2))
        if b['type'] == 'zoomout': dur = max(dur, 2.0)
    b['t0'], b['t1'] = round(t, 3), round(t + dur, 3)
    if vo_len:
        b['voT0'], b['voDur'] = round(t + lead, 3), round(vo_len, 3)
        b['caps'] = [{'t': round(t + lead + m0, 3), 'd': round(d, 3), 'text': s} for m0, d, s in marks]
        track.append((t + lead, a))
    beats.append(b); t += dur
total = round(t, 3)

sr = 24000
raw = np.zeros(int((total + 1) * sr), np.float32)
for t0, a in track: i = int(t0 * sr); raw[i:i + len(a)] += a
sf.write(P('cache', 'vo', 'v3', 'vo_raw.wav'), raw, sr)
ratio = 2 ** (-1 / 12)
chain = (f"asetrate={sr}*{ratio:.6f},aresample=48000,atempo={1/ratio:.6f},"
         "highpass=f=60,equalizer=f=140:t=q:w=1:g=3,equalizer=f=320:t=q:w=1.2:g=-1.5,"
         "equalizer=f=3000:t=q:w=1.5:g=2.5,equalizer=f=7500:t=q:w=1:g=-2,"
         "asoftclip=type=tanh:param=1.3,acompressor=threshold=-20dB:ratio=3.5:attack=6:release=100:makeup=3,"
         "loudnorm=I=-16:TP=-2:LRA=6")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', P('cache', 'vo', 'v3', 'vo_raw.wav'), '-af', chain, '-ar', '48000',
                P('assets', 'vo', 'vo_v3.wav')], check=True)
TL = {'total': total, 'beats': beats, 'ann': data['ann']}
open(P('src', 'timeline_v3.js'), 'w').write('window.TL = ' + json.dumps(TL, ensure_ascii=False, indent=1) + ';\n')
print(f'{len(track)} lines, total {total:.1f} s')
for b in beats: print(f"{b['t0']:6.2f} {b['t1']-b['t0']:5.2f}  {b['type']:8s} {b['id']}")
