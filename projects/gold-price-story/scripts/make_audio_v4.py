"""v4 Reel soundtrack (same engine as v3, new cue list), synthesized and driven by src/timeline_v4.js: punchy 100 BPM beat (kick, clap, hats, sub),
a plucked sitar-like hook (Karplus-Strong with a drone), paper whooshes/slaps, slow-mo heartbeat, 5x riser + impact.
Ducked under the narration (assets/vo/vo_v4.wav), mastered to −14 LUFS / −1.5 dBTP → assets/mix_v4.wav
"""
import json, os, re, subprocess, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
TL = json.loads(re.sub(r'^window\.TL = |;\s*$', '', open(P('src', 'timeline_v4.js')).read().strip()))
BE = {b['id']: b for b in TL['beats']}
SR, DUR = 48000, TL['total']; N = int(SR * DUR)
rng = np.random.default_rng(3); L = np.zeros(N); R = np.zeros(N)

def add(sig, t0, g=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N or i < 0: return
    sig = sig[:N - i]; a = (pan + 1) * np.pi / 4
    L[i:i + len(sig)] += sig * g * np.cos(a) * 1.414; R[i:i + len(sig)] += sig * g * np.sin(a) * 1.414
def env(n, a, d): t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)
def lp(x, fc): X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(X / (1 + (f / fc) ** 4), len(x))
def hp(x, fc): X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(X * (1 - 1 / (1 + (f / fc) ** 4)), len(x))
midi = lambda m: 440 * 2 ** ((m - 69) / 12)

steeps = [b for b in TL['beats'] if b['type'] == 'steep']
for b in steeps: b['ts'] = b['t0'] + b['phase']['zoom']; b['tf'] = b['ts'] + b['phase']['slow']; b['te'] = b['tf'] + b['phase']['fast']
dark = [(b['t0'], b['t1']) for b in TL['beats'] if b.get('bg') == 'dark']
def gain(t):
    g = 1.0
    for b in steeps:
        if b['ts'] <= t < b['tf']: g = 0.25          # slow-mo: beat drops out
    if any(a <= t < z for a, z in dark): g *= 0.7
    if t > DUR - 2.5: g *= max(0, (DUR - t) / 2.5)
    return g
def in_slow(t): return any(b['ts'] <= t < b['tf'] for b in steeps)

# ---------- drums ----------
BPM = 100; bt = 60 / BPM
def kick():
    n = int(.45 * SR); t = np.arange(n) / SR; f = 45 + 110 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, .001, .16) + lp(rng.standard_normal(n), 3000) * env(n, .0005, .004) * .4
def clap():
    n = int(.3 * SR); x = hp(rng.standard_normal(n), 900); e = np.zeros(n)
    for o in (0, .011, .022): e += env(n, .0005, .012) * (np.arange(n) >= o * SR)
    return lp(x, 6000) * (e * .5 + env(n, .002, .09) * .6)
def hat(o=False): n = int((.25 if o else .06) * SR); return hp(rng.standard_normal(n), 7000) * env(n, .0005, .07 if o else .015)
K, CL, HT, HO = kick(), clap(), hat(), hat(True)
# chord roots (D minor-ish, Bhairavi feel): Dm Bb C Am
roots = [50, 46, 48, 45]
music_start = BE['hook'].get('voT0', 0) - 0.05
nb = int((DUR - music_start) / bt) + 1
for i in range(nb):
    t = music_start + i * bt; g = gain(t)
    if g < .3 or t >= DUR: continue
    bar = i // 4; pos = i % 4
    if t < BE['start']['t0'] and pos % 2: pass
    add(K, t, .55 * g)
    if pos == 2 and bar % 2: add(K, t + bt / 2, .4 * g)
    if pos in (1, 3): add(CL, t, .32 * g, .05)
    for h in range(2): add(HO if (h == 1 and pos == 3) else HT, t + h * bt / 2, .09 * g, .3)
    if t > BE['start']['t0']: add(HT, t + bt * .75, .05 * g, -.3)
    # sub bass
    n = int(bt * .95 * SR); ts = np.arange(n) / SR; f = midi(roots[(bar // 2) % 4] - 12)
    add(np.tanh(1.6 * np.sin(2 * np.pi * f * ts)) * env(n, .005, .35), t, .16 * g)

# ---------- plucked sitar-like hook + tanpura-style drone ----------
def pluck(f, dur=1.2, bright=.5):
    n = int(dur * SR); p = int(SR / f); buf = rng.uniform(-1, 1, p); out = np.zeros(n)
    for k in range(n):
        out[k] = buf[k % p]; buf[k % p] = .996 * (bright * buf[k % p] + (1 - bright) * buf[(k + 1) % p])
    jw = np.sin(2 * np.pi * f * 2.01 * np.arange(n) / SR) * env(n, .001, .12) * .25   # "jawari" buzz
    return (out + jw) * env(n, .002, .5)
scale = [62, 63, 66, 67, 69, 70, 73, 74]   # D phrygian dominant-ish (Bhairav flavour)
phr = [0, 2, 3, 4, 3, 2, 1, 0, 4, 5, 7, 5, 4, 3, 2, 3]
cache = {}
for i in range(nb * 2):
    t = music_start + 2 + i * bt / 2
    if t >= DUR - 2 or gain(t) < .5 or (i % 16) in (6, 7, 14, 15): continue
    m = scale[phr[i % 16]] + (12 if (i // 32) % 2 else 0)
    if m not in cache: cache[m] = pluck(midi(m), .9)
    add(cache[m], t, .07 * gain(t), .25 if i % 2 else -.25)
n = int(DUR * SR); ts = np.arange(n) / SR
drone = sum(np.sin(2 * np.pi * midi(m) * ts * (1 + d)) for m in (38, 45, 50) for d in (-.0007, .0007))
drone *= (.5 + .5 * np.sin(2 * np.pi * .4 * ts)) * np.array([gain(x) for x in ts[::480]]).repeat(480)[:n]
add(drone * .012, 0)

# ---------- SFX ----------
def whoosh(t, d=.55, g=.25, up=True):
    n = int(d * SR); x = rng.standard_normal(n); u = np.linspace(0, 1, n)
    y = lp(x, 2500) * np.sin(np.pi * u) ** 2 + hp(x, 3000) * (u if up else 1 - u) ** 2 * .5
    crk = np.zeros(n); crk[rng.integers(0, n, 50)] = rng.standard_normal(50) * 2; y += lp(crk, 6000) * np.sin(np.pi * u)
    add(y, t, g, -.2); add(y[::-1] * .5, t + .02, g, .2)
def slap(t, g=.22):
    n = int(.2 * SR); add(lp(rng.standard_normal(n), 4000) * env(n, .0005, .03) + np.sin(2 * np.pi * 180 * np.arange(n) / SR) * env(n, .001, .05) * .6, t, g)
def impact(t, g=.5, low=1.0):
    n = int(1.6 * SR); ts = np.arange(n) / SR; f = 36 + 90 * np.exp(-ts * 10) * low
    add(np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, .002, .45) + lp(rng.standard_normal(n), 2500) * env(n, .001, .06) * .5, t, g)
def riser(t0, t1, g=.22):
    n = int((t1 - t0) * SR); u = np.linspace(0, 1, n); f = 200 * 2 ** (u * 3.5)
    add((np.sin(2 * np.pi * np.cumsum(f) / SR) * .4 + hp(rng.standard_normal(n), 2000) * .5) * u ** 2, t0, g)
def heartbeat(t, g=.4):
    for o, a in ((0, 1), (.22, .7)):
        n = int(.3 * SR); ts = np.arange(n) / SR; add(np.sin(2 * np.pi * (50 + 30 * np.exp(-ts * 25)) * ts) * env(n, .003, .07) * a, t + o, g)
def ching(t, g=.12):
    for i, f in enumerate((2093, 2637, 3136, 4186)):
        n = int(.9 * SR); add(np.sin(2 * np.pi * f * np.arange(n) / SR) * env(n, .001, .25), t + i * .03, g, (i - 1.5) * .3)
def scratch(t, g=.25):
    n = int(.35 * SR); u = np.linspace(0, 1, n); f = 300 + 900 * np.abs(np.sin(u * np.pi * 2.5))
    add(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * lp(rng.standard_normal(n), 3000) * .6 * np.sin(np.pi * u), t, g)

def coins(t, g=.12, n=9):
    for i in range(n):
        f = 2600 + rng.random() * 2600; m = int(.25 * SR); x = np.arange(m) / SR
        add(np.sin(2 * np.pi * f * x) * env(m, .001, .05) + np.sin(2 * np.pi * f * 1.5 * x) * env(m, .001, .03) * .5, t + i * .045 + rng.random() * .03, g, rng.random() * 2 - 1)
def clank(t, g=.5):
    n = int(1.2 * SR); x = np.arange(n) / SR
    add(sum(np.sin(2 * np.pi * f * x) * env(n, .001, d) for f, d in ((220, .3), (530, .18), (1210, .08))) * .5 + lp(rng.standard_normal(n), 3000) * env(n, .0005, .02), t, g)
def cap_t(bid, i): return BE[bid]['caps'][i]['t']
def word_t(bid, w):
    for c in BE[bid]['caps']:
        for q in c['words']:
            if re.sub(r'[^\w]', '', q['w']).lower() == w.lower(): return q['s']
    return BE[bid]['t0']
h = BE['hook']
coins(.3, .1, 14); impact(word_t('hook', 'ek'), .5); slap(h['caps'][0]['t'], .2); slap(word_t('hook', 'har'), .18)
for tc in (BE['hook2']['t0'], BE['verdict']['t0']): whoosh(tc - .35, .55, .3); coins(tc, .08, 8)
for tc in (BE['start']['t0'], BE['cagr']['t0'], BE['speak']['t0'], BE['reveal']['t0'], BE['final']['t0']): whoosh(tc - .4, .8, .3)
tc = word_t('hook2', '26')
for i in range(26): slap(tc + i * 1.2 / 26, .05)
slap(cap_t('hook2', 0), .22); slap(cap_t('hook2', 1), .2)
for b in TL['beats']:
    if b['type'] in ('hold', 'move', 'steep', 'zoomout') and b['id'] != 'start': slap(b['t0'], .1)
scratch(BE['m2']['t0'] + .02, .22)
for b in steeps:
    whoosh(b['t0'], .5, .12)
    t = b['ts']
    while t < b['tf'] - .05: heartbeat(t, .35); t += .6
    riser(b['tf'] - .15, b['te'], .2); impact(b['te'], .5 if b['id'] != 'scrash' else .55, 1 if b['id'] != 'scrash' else .45)
    if b['id'] != 'scrash': ching(b['te'] + .05)
c = BE['cagr']; c2 = c['caps'][2]['t']
for i in range(6): slap(c2 + i * .3, .12)
for i in range(18): clock = c2 + i * .1; add(hp(rng.standard_normal(int(.03 * SR)), 5000) * env(int(.03 * SR), .0005, .006), clock, .08)
impact(c['caps'][-1]['t'] + .25, .45); ching(c['caps'][-1]['t'] + .3, .12)
v = BE['verdict']; impact(v['caps'][2]['t'], .55); coins(v['caps'][2]['t'], .12, 16)
r = BE['reveal']; impact(r['caps'][-1]['t'], .55, .5); coins(r['caps'][-1]['t'] + .1, .1, 14)
f2 = BE['final2']; impact(f2['caps'][0]['t'], .4); clank(word_t('final2', 'HOLD') + .3, .55); ching(word_t('final2', 'HOLD') + .4, .12)

irn = int(1.2 * SR); ir = rng.standard_normal(irn) * np.exp(-np.arange(irn) / SR / .3); ir /= np.sqrt((ir ** 2).sum())
def conv(x): m = len(x) + irn; nf = 1 << (m - 1).bit_length(); return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(ir, nf), nf)[:len(x)]
L += .1 * conv(L); R += .1 * conv(R)
pk = max(np.abs(L).max(), np.abs(R).max()); L /= pk / .89; R /= pk / .89
os.makedirs(P('assets', 'music'), exist_ok=True)
with wave.open(P('assets', 'music', 'bed_v4.wav'), 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.stack([L, R], 1) * 32767).astype(np.int16).tobytes())
fc = ("[0:a]volume=0.5[bed];[1:a]aformat=channel_layouts=stereo,asplit=2[vo][sc];"
      "[bed][sc]sidechaincompress=threshold=0.04:ratio=5:attack=15:release=250:makeup=1[duck];"
      "[duck][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=9[out]")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', P('assets', 'music', 'bed_v4.wav'), '-i', P('assets', 'vo', 'vo_v4.wav'),
                '-filter_complex', fc, '-map', '[out]', '-ar', '48000', P('assets', 'mix_v4.wav')], check=True)
print('wrote assets/mix_v4.wav', DUR)
