"""Generate narration lines with AI4Bharat Indic Parler-TTS (Apache-2.0; local copy, sha256-verified against
ai4bharat/indic-parler-tts). Speaker 'Rohit' — one of the model's built-in Hindi male voices (a synthetic voice).
Runs in /home/user/venv-parler. For every line it renders N takes, scores each with Whisper (character
error rate vs the script, both normalised), and keeps the best take.

usage: venv-parler/bin/python scripts/parler_lines.py plan/beats_v4.json cache/vo/v4 [takes=3]
Writes cache/vo/v4/<id>.wav (best take, 44.1 kHz) and cache/vo/v4/takes.json (scores, Whisper words).
"""
import json, os, sys, re, difflib, time
import numpy as np, soundfile as sf, torch
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer
import whisper

MODEL = os.environ.get('PARLER_DIR', '/home/user/models/indic-parler-tts')
DESC = ("Rohit speaks in a confident, energetic and expressive tone at a moderately fast pace, like an engaging storyteller. "
        "The recording is of very high quality, with no background noise, and his voice sounds clear and very close up.")
beats_path, out_dir = sys.argv[1], sys.argv[2]
takes = int(sys.argv[3]) if len(sys.argv) > 3 else 3
only = sys.argv[4].split(',') if len(sys.argv) > 4 else None
os.makedirs(out_dir, exist_ok=True)
torch.set_num_threads(os.cpu_count())

model = ParlerTTSForConditionalGeneration.from_pretrained(MODEL).eval()
tok = AutoTokenizer.from_pretrained(MODEL)
dtok = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
SR = model.config.sampling_rate
asr = whisper.load_model('small')
d = dtok(DESC, return_tensors='pt')

def norm(s):
    s = re.sub(r'[।?!,.\-…"\'’‘]', ' ', s); s = s.replace('़', '')   # nukta-insensitive
    return re.sub(r'\s+', '', s)
NUMW = set('दो हज़ार हजार ग्यारह बयालीस चार सौ दस तीन आठ बीस एक लाख पाँच साढ़े तेरह सोलह अड़तीस पच्चीस छब्बीस पचहत्तर उनतीस अट्ठाईस साठ परसेंट'.split())
def cer(ref, hyp):   # Whisper writes numbers as digits: drop number words from the script and digits from the transcript
    ref = ' '.join(w for w in re.sub(r'[।?!,.…]', ' ', ref).split() if w not in NUMW)
    hyp = re.sub(r'[0-9,%]', ' ', hyp)
    hyp = ' '.join(w for w in hyp.split() if w not in NUMW)
    a, b = norm(ref), norm(hyp); sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    return 1 - sum(m.size for m in sm.get_matching_blocks()) / max(1, len(a))

data = json.load(open(beats_path)); meta = {}
mp = os.path.join(out_dir, 'takes.json')
if os.path.exists(mp): meta = json.load(open(mp))
for b in data['beats']:
    if not b.get('hi') or (only and b['id'] not in only): continue
    parts = [p.strip() for p in b['hi'].split('...') if p.strip()]
    text = ' '.join(parts)   # speak the whole line in one go: natural flow; pauses come from punctuation
    best = None; t0 = time.time()
    for k in range(takes):
        torch.manual_seed(1000 + k * 17)
        p = tok(text, return_tensors='pt')
        with torch.no_grad():
            a = model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                               prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask, do_sample=True, temperature=0.9)
        a = a.cpu().numpy().squeeze().astype(np.float32)
        nz = np.nonzero(np.abs(a) > 0.008)[0]; a = a[max(0, nz[0] - 1200): nz[-1] + 3000]
        tmp = os.path.join(out_dir, f'_take.wav'); sf.write(tmp, a, SR)
        r = asr.transcribe(tmp, language='hi', temperature=0, word_timestamps=True, fp16=False)
        e = cer(text, r['text']); dur = len(a) / SR
        score = e + 0.02 * max(0, dur - 0.09 * len(norm(text)))   # prefer accurate, then not dragged out
        print(f"  {b['id']} take {k}: cer {e:.2f} dur {dur:.1f}s | {r['text'].strip()}", flush=True)
        if best is None or score < best[0]:
            best = (score, a, e, r, dur)
    sf.write(os.path.join(out_dir, b['id'] + '.wav'), best[1], SR)
    words = [{'w': w['word'].strip(), 's': round(w['start'], 3), 'e': round(w['end'], 3)} for s in best[3]['segments'] for w in s['words']]
    meta[b['id']] = {'text': text, 'cer': round(best[2], 3), 'dur': round(best[4], 3), 'heard': best[3]['text'].strip(), 'words': words}
    json.dump(meta, open(mp, 'w'), ensure_ascii=False, indent=1)
    print(f"{b['id']}: best cer {best[2]:.2f}, {best[4]:.1f}s  ({time.time()-t0:.0f}s)", flush=True)
