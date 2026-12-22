"""QA + timing with OpenAI Whisper (the user's whisper repo, installed with `pip install -e`).

1. Transcribes the mastered narration (assets/vo/vo.wav) with word timestamps.
2. Checks every line against the script (both sides run through Whisper's EnglishTextNormalizer,
   so "two thousand eleven" and "2011" compare equal) and reports a word-error rate per line.
3. Writes src/words.js: per caption chunk, the start time of every word, so subtitles
   highlight each word exactly when it is spoken.
Usage: python3 scripts/align_whisper.py [model] [--fresh]   (default small.en; reuses cache/vo/whisper.json unless --fresh)
"""
import difflib, json, os, re, sys
import whisper
from whisper.normalizers import EnglishTextNormalizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
TL = json.loads(re.sub(r'^window\.TL = |;\s*$', '', open(P('src', 'timeline.js')).read().strip()))
norm = EnglishTextNormalizer()
simple = lambda w: re.sub(r'[^a-z0-9]', '', w.lower())

cache = P('cache', 'vo', 'whisper.json')
if os.path.exists(cache) and '--fresh' not in sys.argv:
    res = json.load(open(cache))
else:
  model = whisper.load_model(next((a for a in sys.argv[1:] if not a.startswith('--')), 'small.en'))
  res = model.transcribe(P('assets', 'vo', 'vo.wav'), language='en', word_timestamps=True,
                       condition_on_previous_text=False, temperature=0)
  json.dump(res, open(cache, 'w'), indent=1)
words = [w for seg in res['segments'] for w in seg['words']]
# Whisper often stretches a word's start back into the pause before it: keep at most 0.5 s per word
for w in words: w['start'] = max(w['start'], w['end'] - 0.5)

def wer(ref, hyp):
    r, h = ref.split(), hyp.split()
    sm = difflib.SequenceMatcher(a=r, b=h); ok = sum(m.size for m in sm.get_matching_blocks())
    return 1 - ok / max(1, len(r))

out, report, bad = {}, [], 0
for b in TL['beats']:
    if not b.get('vo'): continue
    t0, t1 = b['voT0'] - .15, b['voT0'] + b['voDur'] + .15
    mid = lambda w: (w['start'] + w['end']) / 2
    ws = [w for w in words if t0 <= mid(w) <= t1]
    heard = ''.join(w['word'] for w in ws).strip()
    e = wer(norm(b['vo']), norm(heard))
    flag = e > .15; bad += flag
    report.append(f"{'!!' if flag else 'ok'} {e:5.0%}  {b['id']:8s} script: {b['vo']}\n{'':17s}heard:  {heard}")
    # word starts per caption chunk: align script tokens to whisper tokens
    hyp = [simple(w['word']) for w in ws]
    chunks = []
    for i, c in enumerate(b['cap']):
        c_end = b['cap'][i + 1]['t'] if i + 1 < len(b['cap']) else t1
        cw = [w for w in ws if c['t'] - .15 <= mid(w) < c_end]
        ch = [simple(w['word']) for w in cw]
        ref = c['text'].split(); rs = [simple(x) for x in ref]
        starts = [None] * len(ref)
        for blk in difflib.SequenceMatcher(a=rs, b=ch, autojunk=False).get_matching_blocks():
            for k in range(blk.size): starts[blk.a + k] = round(cw[blk.b + k]['start'], 3)
        # fill gaps (numbers, hyphenated words) by interpolation between known starts
        known = [(i2, s) for i2, s in enumerate(starts) if s is not None]
        lo_t, hi_t = (cw[0]['start'] if cw else c['t']), (cw[-1]['end'] if cw else c_end)
        for j in range(len(ref)):
            if starts[j] is None:
                prev = max([k for k in known if k[0] < j], default=(-1, lo_t), key=lambda k: k[0])
                nxt = min([k for k in known if k[0] > j], default=(len(ref), hi_t), key=lambda k: k[0])
                starts[j] = round(prev[1] + (nxt[1] - prev[1]) * (j - prev[0]) / (nxt[0] - prev[0]), 3)
        chunks.append([{'s': s} for s in starts])
    out[b['id']] = chunks

open(P('src', 'words.js'), 'w').write('window.WORDS = ' + json.dumps(out) + ';\n')
open(P('plan', 'whisper_qa.txt'), 'w').write('\n'.join(report) + '\n')
print('\n'.join(report))
print(f'\n{bad} line(s) flagged (WER > 15%). Wrote src/words.js and plan/whisper_qa.txt')
