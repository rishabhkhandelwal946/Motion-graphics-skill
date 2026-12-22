"""Procedural music + SFX for '26 Years of Gold', driven by src/timeline.js (no external assets).
Then mixes with the narration (assets/vo/vo.wav): music ducks under the voice, master −14 LUFS / −1.5 dBTP.
Usage: python3 scripts/make_audio.py   → assets/music/bed.wav, assets/mix.wav
"""
import json, os, re, subprocess, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
TL = json.loads(re.sub(r'^window\.TL = |;\s*$', '', open(P('src', 'timeline.js')).read().strip()))
BEATS = {b['id']: b for b in TL['beats']}
SR, DUR = 48000, TL['total']
N = int(SR * DUR); T = np.arange(N) / SR
rng = np.random.default_rng(7)
L = np.zeros(N); R = np.zeros(N)

def add(sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N or i < 0: return
    sig = sig[: N - i]; l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    L[i:i + len(sig)] += sig * gain * l * 1.414; R[i:i + len(sig)] += sig * gain * r * 1.414

def env(n, a, d):
    t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)
def lp(x, cutoff):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / (1 + (f / cutoff) ** 4); return np.fft.irfft(X, len(x))
def bp_sweep(n, f0, f1, q=3.0):
    x = rng.standard_normal(n); out = np.zeros(n); B = 1024
    for k in range(0, n, B // 2):
        seg = x[k:k + B]
        if len(seg) < 16: break
        w = np.hanning(len(seg)); fc = f0 * (f1 / f0) ** (k / n)
        S = np.fft.rfft(seg * w); f = np.fft.rfftfreq(len(seg), 1 / SR)
        S *= np.exp(-((np.log2(f + 1) - np.log2(fc)) ** 2) * q); out[k:k + len(seg)] += np.fft.irfft(S, len(seg))
    return out / (np.abs(out).max() + 1e-9)

steeps = [b for b in TL['beats'] if b['type'] == 'steep']
for b in steeps:
    b['ts'] = b['t0'] + b['phase']['zoom']; b['tf'] = b['ts'] + b['phase']['slow']; b['te'] = b['tf'] + b['phase']['fast']

# ---------- music: warm minor progression, 84 BPM ----------
BPM = 84; beat = 60 / BPM; bar = beat * 4
midi = lambda m: 440 * 2 ** ((m - 69) / 12)
prog = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [52, 56, 59]]   # Am F C E
dark = [[57, 60, 63], [53, 56, 60], [50, 53, 56], [52, 55, 59]]
dark_zones = [(BEATS['c4']['t0'], BEATS['c5']['t0']), (BEATS['scrash']['t0'], BEATS['verdict']['t0'])]
def is_dark(t): return any(a <= t < b for a, b in dark_zones)
def gain_at(t):
    g = 1.0
    for b in steeps:   # slow motion: music sinks; 5x: music surges
        if b['t0'] <= t < b['tf']: g = 0.35
        elif b['tf'] <= t < b['te'] + 0.6: g = 1.15
    if t < 0.5: g *= t / 0.5
    if t > DUR - 4: g *= max(0, (DUR - t) / 4)
    return g

for b in range(int(DUR / bar) + 1):
    t0 = b * bar; chord = (dark if is_dark(t0) else prog)[b % 4]
    n = int(bar * 1.4 * SR); tt = np.arange(n) / SR; pad = np.zeros(n)
    for m in chord:
        f = midi(m - 12)
        for h, amp in [(1, 1), (2, .3), (3, .12), (4, .05)]:
            for det in (-0.1, 0.1): pad += amp * np.sin(2 * np.pi * f * h * (1 + det / 100) * tt + rng.random() * 6.28)
    pad *= np.minimum(1, tt / 0.9) * np.minimum(1, np.maximum(0, (bar * 1.4 - tt) / 0.7))
    g = gain_at(t0 + bar / 2)
    add(pad * 0.016, t0, g, pan=-0.2); add(pad * 0.016, t0 + 0.013, g, pan=0.2)
    for k in range(4):
        tb = t0 + k * beat
        if tb < 1.0: continue
        nn = int(0.5 * SR); ts = np.arange(nn) / SR
        add(np.sin(2 * np.pi * midi(chord[0] - 24) * ts) * env(nn, 0.006, 0.2) * 0.11, tb, gain_at(tb))
    for k in range(8):   # soft marimba-like arp
        tb = t0 + k * beat / 2
        if tb < 24 or is_dark(tb) or gain_at(tb) < 0.5: continue
        m = chord[[0, 1, 2, 1, 2, 0, 1, 2][k]] + 12 + (12 if k in (4, 6) else 0)
        nn = int(0.7 * SR); ts = np.arange(nn) / SR; f = midi(m)
        pl = (np.sin(2 * np.pi * f * ts) + .25 * np.sin(2 * np.pi * 4 * f * ts) * np.exp(-ts * 30)) * env(nn, 0.003, 0.22)
        add(pl * 0.035, tb, gain_at(tb), pan=0.35 if k % 2 else -0.35)

# ---------- SFX ----------
def paper_slide(t, dur=0.7, gain=0.20, up=True):
    n = int(dur * SR); x = bp_sweep(n, 900 if up else 4000, 4500 if up else 900, q=1.2)
    crk = np.zeros(n); idx = rng.integers(0, n, 70); crk[idx] = rng.standard_normal(70) * 2.5; crk = lp(crk, 7000)
    e = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5
    add((x * 0.7 + crk * 0.5) * e, t, gain, pan=-0.3); add((x[::-1] * 0.4 + crk * 0.3) * e, t + 0.02, gain, pan=0.3)
def tap(t, f=520, gain=0.14):
    n = int(0.3 * SR); ts = np.arange(n) / SR
    body = np.sin(2 * np.pi * f * ts * (1 + .5 * np.exp(-ts * 50))) * env(n, 0.001, 0.05)
    add(body + lp(rng.standard_normal(n), 3000) * env(n, 0.0005, 0.01) * .6, t, gain)
def impact(t, gain=0.5, low=1.0):
    n = int(2.4 * SR); ts = np.arange(n) / SR; f = 38 + 95 * np.exp(-ts * 9) * low
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.6)
    crack = lp(rng.standard_normal(n), 2500) * env(n, 0.001, 0.05)
    add(boom * 0.9 + crack * 0.45, t, gain)
def heartbeat(t, gain=0.4):
    for off, g in ((0, 1), (0.24, 0.7)):
        n = int(0.35 * SR); ts = np.arange(n) / SR
        add(np.sin(2 * np.pi * (48 + 30 * np.exp(-ts * 25)) * ts) * env(n, 0.004, 0.08) * g, t + off, gain)
def clock_tick(t, gain=0.06):
    n = int(0.04 * SR); add(lp(rng.standard_normal(n), 9000) * env(n, 0.0003, 0.004), t, gain, pan=0.4)
def riser(t0, t1, gain=0.25):
    n = int((t1 - t0) * SR); u = np.linspace(0, 1, n)
    tone = np.sin(2 * np.pi * np.cumsum(110 * 2 ** (u * 3)) / SR)
    add((bp_sweep(n, 400, 8000, q=1.4) * 0.7 + tone * 0.3) * u ** 1.6, t0, gain)
def sparkle(t, gain=0.05):
    for i in range(10):
        n = int(0.4 * SR); ts = np.arange(n) / SR; f = 2000 + rng.random() * 3000
        add(np.sin(2 * np.pi * f * ts) * env(n, 0.001, 0.08), t + i * 0.04 + rng.random() * 0.03, gain, pan=rng.random() * 2 - 1)

h2 = BEATS['hook2']; rs = h2['cap'][-1]['t']; re_ = h2['voT0'] + h2['voDur'] - 0.3
for i in range(30): u = i / 29; clock_tick(rs + (re_ - rs) * u ** (1 / 2.2), 0.05 + 0.05 * u)
riser(rs, re_, 0.16); impact(re_, 0.55); sparkle(re_ + 0.05)
for key in ('title',): paper_slide(BEATS[key]['t0'] - 0.1)
for b in TL['beats']:
    if b['type'] == 'card':
        paper_slide(b['t0'] - 0.1, gain=0.22); paper_slide(b['t1'] - 0.75, gain=0.16, up=False)
    if b['type'] == 'hold': tap(b['t0'] + 0.05)
for b in steeps:
    up = True if b['id'] != 'scrash' else False
    paper_slide(b['t0'], dur=0.9, gain=0.12)
    t = b['ts']
    while t < b['tf'] - 0.1: heartbeat(t, 0.35); t += 0.75
    t = b['t0']
    while t < b['tf']: clock_tick(t, 0.05); t += 0.375
    riser(b['tf'] - 0.2, b['te'], 0.22)
    impact(b['te'], 0.6 if up else 0.55, low=1.0 if up else 0.45); sparkle(b['te'] + 0.03, 0.05 if up else 0.03)
paper_slide(BEATS['zoomout']['t0'], dur=1.4, gain=0.12, up=False)
for i in range(6): tap(BEATS['zoomout']['t0'] + 1.8 + i * 0.25, 600 + i * 70, 0.09)
paper_slide(BEATS['verdict']['t0'] - 0.1, gain=0.2)
v = BEATS['verdict']; impact(v['cap'][-2]['t'] if len(v['cap']) > 1 else v['t0'] + 4, 0.4); sparkle(v['cap'][-2]['t'] + 0.05, 0.04)
for i in range(3): tap(BEATS['tiles']['t0'] + .3 + i * 1.0, 480, 0.12)

irn = int(2.0 * SR); ir = rng.standard_normal(irn) * np.exp(-np.arange(irn) / SR / 0.5); ir /= np.sqrt((ir ** 2).sum())
def conv(x):
    m = len(x) + irn; nf = 1 << (m - 1).bit_length(); return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[:len(x)]
L = L + 0.16 * conv(L); R = R + 0.16 * conv(R)
peak = max(np.abs(L).max(), np.abs(R).max()); L /= peak / 0.89; R /= peak / 0.89
os.makedirs(P('assets', 'music'), exist_ok=True)
with wave.open(P('assets', 'music', 'bed.wav'), 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.stack([L, R], 1) * 32767).astype(np.int16).tobytes())

# ---------- mix: bed ducked under the voice, then master ----------
fc = ("[0:a]volume=0.42[bed];[1:a]aformat=channel_layouts=stereo,asplit=2[vo][sc];"
      "[bed][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350:makeup=1[duck];"
      "[duck][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[out]")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', P('assets', 'music', 'bed.wav'), '-i', P('assets', 'vo', 'vo.wav'),
                '-filter_complex', fc, '-map', '[out]', '-ar', '48000', P('assets', 'mix.wav')], check=True)
print('wrote assets/music/bed.wav and assets/mix.wav', round(DUR, 1), 's')
