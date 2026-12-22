"""Procedural soundtrack for '26 Years of Gold' (no external assets, fully reproducible).
Music bed (pad + sub pulse + pluck arp) and SFX synced to the timeline in src/index.html.
Usage: python3 scripts/make_audio.py assets/music/mix.wav"""
import sys, wave
import numpy as np

SR, DUR = 48000, 90.0
N = int(SR * DUR)
T = np.arange(N) / SR
rng = np.random.default_rng(7)
L = np.zeros(N); R = np.zeros(N)

def add(sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N: return
    sig = sig[: N - i]
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    L[i:i + len(sig)] += sig * gain * l * 1.414
    R[i:i + len(sig)] += sig * gain * r * 1.414

def env(n, a, d):  # attack / exponential decay, in seconds
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)

def lp(x, cutoff):  # FFT brick-ish lowpass with soft rolloff
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** 4); return np.fft.irfft(X, len(x))

def bp_sweep(n, f0, f1, q=3.0):
    # whoosh: noise shaped by a moving band, done in short FFT blocks
    x = rng.standard_normal(n); out = np.zeros(n); B = 1024
    for k in range(0, n, B // 2):
        seg = x[k:k + B]
        if len(seg) < 16: break
        w = np.hanning(len(seg)); u = k / n
        fc = f0 * (f1 / f0) ** u
        S = np.fft.rfft(seg * w); f = np.fft.rfftfreq(len(seg), 1 / SR)
        S *= np.exp(-((np.log2(f + 1) - np.log2(fc)) ** 2) * q)
        out[k:k + len(seg)] += np.fft.irfft(S, len(seg))
    return out / (np.abs(out).max() + 1e-9)

# ---------- music ----------
BPM = 96; beat = 60 / BPM; bar = beat * 4
midi = lambda m: 440 * 2 ** ((m - 69) / 12)
prog = [[57, 60, 64], [53, 57, 60], [50, 53, 57], [52, 56, 59]]  # Am F Dm E
dark = [[57, 60, 63], [53, 56, 60], [50, 53, 56], [52, 55, 59]]  # darker colours for the slumps

def section_gain(t):
    g = np.interp(t, [0, 0.5, 7.0, 7.6, 66.5, 68.8, 69.0, 69.6, 70.0, 88.0, 90.0],
                     [0, .55, .55, 1.0, 1.0, .5, .0, .0, 1.0, .9, 0])
    return g

def is_dark(t): return (37.5 <= t < 47.0) or (72.0 <= t < 80.0)

nbars = int(DUR / bar) + 1
for b in range(nbars):
    t0 = b * bar
    chord = (dark if is_dark(t0) else prog)[b % 4]
    n = int(bar * 1.4 * SR); tt = np.arange(n) / SR
    pad = np.zeros(n)
    for m in chord:
        f = midi(m - 12)
        for h, amp in [(1, 1), (2, .35), (3, .15), (4, .07)]:
            for det in (-0.12, 0.12):
                pad += amp * np.sin(2 * np.pi * f * h * (1 + det / 100) * tt + rng.random() * 6.28)
    pad *= np.minimum(1, tt / 0.8) * np.minimum(1, np.maximum(0, (bar * 1.4 - tt) / 0.6))
    g = section_gain(t0 + bar / 2)
    add(pad * 0.018, t0, g, pan=-0.15); add(pad * 0.018, t0 + 0.012, g, pan=0.15)
    # sub pulse on every beat (from the title on)
    for k in range(4):
        tb = t0 + k * beat
        if tb < 7.5 or tb > 88: continue
        nn = int(0.5 * SR); ts = np.arange(nn) / SR
        f = midi(chord[0] - 24)
        sub = np.sin(2 * np.pi * f * ts) * env(nn, 0.005, 0.18)
        add(sub * 0.13, tb, section_gain(tb))
    # pluck arp (8ths) in the energetic chapters
    for k in range(8):
        tb = t0 + k * beat / 2
        if tb < 11.5 or tb > 86 or is_dark(tb): continue
        m = chord[[0, 1, 2, 1, 2, 0, 1, 2][k]] + 12 + (12 if k in (4, 6) else 0)
        nn = int(0.6 * SR); ts = np.arange(nn) / SR; f = midi(m)
        pl = (np.sin(2 * np.pi * f * ts) + .3 * np.sin(4 * np.pi * f * ts)) * env(nn, 0.003, 0.16)
        add(pl * 0.05, tb, section_gain(tb), pan=0.35 if k % 2 else -0.35)

# ---------- SFX ----------
def whoosh(t, dur=0.75, up=True, gain=0.22):
    n = int(dur * SR); x = bp_sweep(n, 300 if up else 3000, 3500 if up else 250)
    e = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
    add(x * e, t - dur * 0.45, gain, pan=-0.5); add(x[::-1] * e * 0.4, t - dur * 0.45, gain, pan=0.5)

def impact(t, gain=0.6, low=1.0):
    n = int(2.4 * SR); ts = np.arange(n) / SR
    f = 40 + 90 * np.exp(-ts * 9) * low
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.55)
    crack = lp(rng.standard_normal(n), 2500) * env(n, 0.001, 0.05)
    add(boom * 0.9 + crack * 0.5, t, gain)

def pop(t, f=880, gain=0.12):
    n = int(0.25 * SR); ts = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * ts * (1 + 0.6 * np.exp(-ts * 40))) * env(n, 0.002, 0.05)
    add(s, t, gain, pan=-0.2)

def riser(t0, t1, gain=0.25):
    n = int((t1 - t0) * SR); u = np.linspace(0, 1, n)
    noise = bp_sweep(n, 400, 7000, q=1.5)
    tone = np.sin(2 * np.pi * np.cumsum(110 * 2 ** (u * 2.5)) / SR)
    add((noise * 0.7 + tone * 0.3) * u ** 2.2, t0, gain)

def tick(t, gain=0.08):
    n = int(0.03 * SR); s = rng.standard_normal(n) * env(n, 0.0005, 0.004)
    add(lp(s, 6000), t, gain, pan=0.1)

# hook: counter ticks accelerate with the number
for i in range(28):
    u = i / 27; tick(3.2 + 1.4 * (u ** 0.55), 0.06 + 0.05 * u)
riser(3.3, 4.6, 0.18)
impact(4.6, 0.7)
whoosh(7.5 + 0.25, up=True)
impact(8.05, 0.35)
cards = [11.0, 19.5, 28.0, 37.5, 47.0, 56.0, 66.0]
for c in cards:
    whoosh(c + 0.25, up=True); whoosh(c + 2.5 + 0.25, up=False, gain=0.16)
for a in [15.2, 24.0, 26.4, 42.6, 60.8]: pop(a)
for a in [33.3, 51.8, 63.6]: impact(a, 0.45); pop(a, 1320, 0.08)
riser(67.9, 69.55, 0.3)
impact(69.6, 0.85)
impact(75.0, 0.55, low=0.4); whoosh(73.3, dur=1.6, up=False, gain=0.18)
whoosh(77.6, dur=1.4, up=False, gain=0.14)
for i in range(6): pop(78.6 + i * 0.18, 700 + i * 90, 0.07)
impact(80.9, 0.4); pop(84.8, 660, 0.06); pop(85.6, 990, 0.07)

# ---------- room reverb on the whole bus ----------
irn = int(2.2 * SR); ir = rng.standard_normal(irn) * np.exp(-np.arange(irn) / SR / 0.55); ir /= np.sqrt((ir ** 2).sum())
def conv(x):
    m = len(x) + irn; nf = 1 << (m - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[:len(x)]
L = L + 0.18 * conv(L); R = R + 0.18 * conv(R)
fade = np.clip((DUR - T) / 1.5, 0, 1); L *= fade; R *= fade
peak = max(np.abs(L).max(), np.abs(R).max()); L /= peak / 0.89; R /= peak / 0.89
out = (np.stack([L, R], 1) * 32767).astype(np.int16)
with wave.open(sys.argv[1], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
print('wrote', sys.argv[1])
