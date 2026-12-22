// Deterministic frame renderer (skill render CLI contract).
// node src/render.js --from <s> --to <s> --fps <n> --scale <0-1> --out <dir|file.mp4> [--jpg] [--audio file] [--page reel.html]
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs'), path = require('path');
const a = process.argv.slice(2);
const opt = (k, d) => { const i = a.indexOf('--' + k); return i >= 0 ? a[i + 1] : d; };
const from = +opt('from', 0), fps = +opt('fps', 30), scale = +opt('scale', 1), out = opt('out', 'renders/frames');
const toMp4 = out.endsWith('.mp4'), audio = opt('audio'), pageFile = opt('page', 'index.html');
const VW = +opt('w', pageFile.includes('reel') ? 1080 : 1920), VH = +opt('h', pageFile.includes('reel') ? 1920 : 1080);
(async () => {
  const browser = await chromium.launch({ args: ['--force-color-profile=srgb'] });
  const page = await browser.newPage({ viewport: { width: VW, height: VH } });
  page.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exit(2); });
  await page.goto('file://' + path.resolve(__dirname, pageFile) + '?render');
  await page.evaluate(async s => { await window.ready; window.setScale(s); }, scale);
  const to = Math.min(+opt('to', 9999), await page.evaluate(() => window.DUR));
  const n = Math.round((to - from) * fps);
  let ff;
  if (toMp4) {
    const args = ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-'];
    if (audio) args.push('-ss', String(from), '-t', String(to - from), '-i', audio);
    args.push('-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', String(fps));
    if (audio) args.push('-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest');
    args.push('-movflags', '+faststart', out);
    ff = spawn('ffmpeg', args, { stdio: ['pipe', 'inherit', 'inherit'] });
  } else fs.mkdirSync(out, { recursive: true });
  const t0 = Date.now();
  for (let i = 0; i < n; i++) {
    const t = from + i / fps;
    const b64 = await page.evaluate(t => { window.drawFrame(t); return document.getElementById('c').toDataURL('image/jpeg', 0.95).split(',')[1]; }, t);
    const buf = Buffer.from(b64, 'base64');
    if (toMp4) { if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r)); }
    else fs.writeFileSync(path.join(out, String(i).padStart(5, '0') + '.jpg'), buf);
    if (i % 150 === 0) process.stderr.write(`frame ${i}/${n} (${((Date.now() - t0) / 1000).toFixed(0)}s)\n`);
  }
  if (toMp4) { ff.stdin.end(); await new Promise(r => ff.on('close', r)); }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
