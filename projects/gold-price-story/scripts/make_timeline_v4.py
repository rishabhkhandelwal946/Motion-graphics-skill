"""v4: place the Indic Parler-TTS lines (cache/vo/v4/<id>.wav + Whisper words in takes.json) on a timeline.
- light natural speed-up (atempo, pitch kept), gentle mastering (no pitch tricks: the voice is already an Indian male)
- caption words: Roman caption words mapped onto Whisper's word timings for that line
Outputs src/timeline_v4.js, assets/vo/vo_v4.wav
"""
import json, os, subprocess
import numpy as np, soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
TEMPO = float(os.environ.get('TEMPO', '1.07'))
SLOW = 0.9; FAST = 0.9 / (5 * 0.1 / SLOW)          # 10% in slow-mo, then 5x that speed (1.62 s)
data = json.load(open(P('plan', 'beats_v4.json'))); meta = json.load(open(P('cache', 'vo', 'v4', 'takes.json')))
os.makedirs(P('cache', 'vo', 'v4', 'fast'), exist_ok=True)

def load(bid):
    src, dst = P('cache', 'vo', 'v4', bid + '.wav'), P('cache', 'vo', 'v4', 'fast', bid + '.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-af', f'atempo={TEMPO}', '-ar', '48000', '-ac', '1', dst], check=True)
    a, sr = sf.read(dst, dtype='float32'); return a, sr

LEAD = {'hook': .15, 'hook2': .05, 'hold': .05, 'move': .05, 'steep': .05, 'cagr': .3, 'zoomout': .1, 'verdict': .3,
        'reveal': .3, 'final': .3, 'final2': .1}
TAIL = {'hook': .1, 'hook2': .2, 'cagr': .6, 'verdict': .5, 'reveal': .35, 'final2': .7}
t, beats, track = 0.0, [], []
for b in data['beats']:
    b = dict(b); vo = 0.0
    if b.get('hi'):
        if b['id'] in meta:
            a, sr = load(b['id']); vo = len(a) / sr
            ws = [dict(w, s=w['s'] / TEMPO, e=w['e'] / TEMPO) for w in meta[b['id']]['words']]
        else:   # preview stand-in until the line is voiced
            n_ = len(b['cap'].split()); vo = .3 * n_; a = np.zeros(int(vo * 48000), np.float32)
            ws = [{'w': '', 's': vo * i / n_, 'e': vo * (i + 1) / n_} for i in range(n_)]
            print('placeholder', b['id'])
    lead = LEAD.get(b['type'], .05)
    if b['type'] == 'steep':
        zoom = max(.45, lead + vo * .5 - SLOW)
        b['phase'] = {'zoom': round(zoom, 3), 'slow': SLOW, 'fast': round(FAST, 3)}
        dur = max(zoom + SLOW + FAST + .2, lead + vo + .1)
    else:
        dur = max(b.get('min', .8), lead + vo + TAIL.get(b['type'], .12))
        if b['type'] == 'zoomout': dur = max(dur, 1.8)
    b['t0'], b['t1'] = round(t, 3), round(t + dur, 3)
    if vo:
        b['voT0'], b['voDur'] = round(t + lead, 3), round(vo, 3)
        chunks = [c.strip() for c in b['cap'].split('...') if c.strip()]
        roman = [(ci, w) for ci, c in enumerate(chunks) for w in c.split()]
        n, m = len(roman), len(ws)
        starts = [ws[min(m - 1, round(i * (m - 1) / max(1, n - 1)))]['s'] if m else vo * i / n for i in range(n)]
        for i in range(1, n): starts[i] = max(starts[i], starts[i - 1] + .06)
        caps = []
        for ci, c in enumerate(chunks):
            idx = [i for i, (cj, _) in enumerate(roman) if cj == ci]
            caps.append({'t': round(t + lead + starts[idx[0]], 3), 'text': c,
                         'words': [{'w': roman[i][1], 's': round(t + lead + starts[i], 3)} for i in idx]})
        for ci, c in enumerate(caps): c['d'] = round((caps[ci + 1]['t'] if ci + 1 < len(caps) else t + lead + vo) - c['t'], 3)
        b['caps'] = caps
        track.append((t + lead, a))
    beats.append(b); t += dur
total = round(t, 3)
sr = 48000; raw = np.zeros(int((total + 1) * sr), np.float32)
for t0, a in track: i = int(t0 * sr); raw[i:i + len(a)] += a
sf.write(P('cache', 'vo', 'v4', 'vo_raw.wav'), raw, sr)
chain = ("highpass=f=70,equalizer=f=180:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1.4:g=2,equalizer=f=8000:t=q:w=1:g=-1.5,"
         "acompressor=threshold=-20dB:ratio=3:attack=6:release=90:makeup=2.5,loudnorm=I=-16:TP=-2:LRA=6")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', P('cache', 'vo', 'v4', 'vo_raw.wav'), '-af', chain, '-ar', '48000', P('assets', 'vo', 'vo_v4.wav')], check=True)
open(P('src', 'timeline_v4.js'), 'w').write('window.TL = ' + json.dumps({'total': total, 'beats': beats, 'ann': data['ann']}, ensure_ascii=False, indent=1) + ';\n')
print(f'{len(track)} lines, total {total:.1f} s')
for b in beats: print(f"{b['t0']:6.2f} {b['t1']-b['t0']:5.2f} {b['type']:8s} {b['id']}")
