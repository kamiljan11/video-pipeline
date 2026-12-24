// The drawn layer of a film (texts, cards, screens): an HTML page, asked for one moment after another.
//   node browser.mjs read   <scene.html> <voice.json> <track.json>       what can be read on screen every 0.1 s, the events, the cuts
//   node browser.mjs render <scene.html> <voice.json> <out.mov|out.mp4> --fps 30 --size 1080x1920 [--from 0] [--to S]
// .mov keeps the background transparent, to lie on the 3D plate; .mp4 is the whole picture of a film without a plate.
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';
import { chromium } from 'playwright-core';

const PAGE = { width: 1080, height: 1920 };   // every scene is laid out at this size, --size scales the finished picture

async function open(scene, voiceFile, scale = 1) {
  const browser = await chromium.launch({ executablePath: process.env.VP_CHROME || '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
  try {
    const page = await browser.newPage({ viewport: PAGE, deviceScaleFactor: scale });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.addInitScript(`window.VOICE = ${fs.readFileSync(voiceFile, 'utf8')};`);
    await page.goto(pathToFileURL(path.resolve(scene)).href);
    await page.evaluate(() => document.fonts.ready);
    // a picture that did not load is an empty frame in the film: refuse it by name
    const broken = await page.evaluate(async () => {
      const images = [...document.images];
      await Promise.all(images.map(i => i.decode().catch(() => null)));
      return images.filter(i => !i.naturalWidth).map(i => i.getAttribute('src'));
    });
    if (broken.length) errors.push(`pictures not loaded: ${broken.join(', ')}`);
    if (!(await page.evaluate(() => !!window.FILM))) errors.push('the page never called Film.start()');
    if (errors.length) throw new Error(`${scene}: ${errors.join('; ')}`);
    return { browser, page, errors };
  } catch (e) {
    await browser.close();
    throw e;
  }
}

/* runs in the page */
function readFrame(t) {
  const { cards, texts, seek } = window.FILM, { shown } = window.Film;
  seek(t);
  const letters = el => {   // boxes of the visible letters, their smallest size, the text itself
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), range = document.createRange();
    const rects = [], parts = [], each = [];
    let font = Infinity;
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!n.textContent.trim() || !shown(n.parentElement)) continue;
      range.selectNodeContents(n);
      rects.push(...[...range.getClientRects()].filter(r => r.width > 0));
      font = Math.min(font, parseFloat(getComputedStyle(n.parentElement).fontSize));
      parts.push(n.textContent);
      for (const m of n.textContent.matchAll(/\S+/g)) {   // the box of every word: contrast is measured where the letters are
        range.setStart(n, m.index);
        range.setEnd(n, m.index + m[0].length);
        const b = range.getBoundingClientRect();
        if (b.width) each.push([b.left, b.top, b.right, b.bottom].map(Math.round));
      }
    }
    if (!rects.length) return null;
    const r = (f, k) => Math.round(f(...rects.map(x => x[k])));
    let lines = 0, bottom = -Infinity;
    for (const x of rects.sort((a, b) => a.top - b.top)) if (x.top + x.height / 2 > bottom) { lines++; bottom = x.bottom; }
    let opacity = 1;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) opacity *= +getComputedStyle(e).opacity;
    return { id: el.id, opacity: +opacity.toFixed(3), words: each, x0: r(Math.min, 'left'), y0: r(Math.min, 'top'), x1: r(Math.max, 'right'), y1: r(Math.max, 'bottom'), font, lines,
      text: parts.join(' ').replace(/\s+/g, ' ').trim() };
  };
  // what lies over the middle of an element and is painted: a card, a picture. '' = nothing
  const covering = el => {
    const r = el.getBoundingClientRect();
    for (const e of document.elementsFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2)) {
      if (el.contains(e)) return '';
      const s = getComputedStyle(e), [, a = '1'] = s.backgroundColor.match(/rgba\(.*,\s*([\d.]+)\)/) ?? [];
      const painted = s.backgroundImage !== 'none' || +a > 0.3 || /^(img|canvas|video|svg|path|rect|circle)$/i.test(e.tagName);
      if (painted && shown(e)) return e.id || e.tagName.toLowerCase();
    }
    return '';
  };
  const visible = ids => ids.map(id => document.getElementById(id)).filter(shown).map(letters).filter(Boolean);
  const c = document.getElementById('caption'), cap = shown(c) ? letters(c) : null;
  const seen = visible(cards), other = visible(texts);
  return { t, caption: cap ? cap.text : '', captionCovered: cap ? covering(c) : '', captionLines: cap ? cap.lines : 0,
    captionY: cap ? +((cap.y0 + cap.y1) / 2 / innerHeight).toFixed(4) : null,
    cards: seen.map(x => x.text), texts: [...(cap ? [cap] : []), ...seen, ...other].map(({ text, lines, ...box }) => box) };
}

async function read(scene, voiceFile, out) {
  const { browser, page, errors } = await open(scene, voiceFile);
  try {
    await page.addStyleTag({ content: '* { pointer-events: auto !important; }' });   // else a layer can hide from elementsFromPoint
    const { length, events, cuts } = await page.evaluate(() => ({ length: window.FILM.length, events: window.FILM.events, cuts: window.FILM.cuts }));
    const frames = [];
    for (let i = 0; i / 10 < length; i++) frames.push(await page.evaluate(readFrame, i / 10));
    if (errors.length) throw new Error(`${scene}: ${errors[0]}`);
    fs.writeFileSync(out, JSON.stringify({ length, step: 0.1, events, cuts, frames }));
    console.log(`${frames.length} moments, ${events.length} events, ${cuts.length} cuts -> ${out}`);
  } finally {
    await browser.close();
  }
}

async function render(scene, voiceFile, out, opts) {
  const fps = Number(opts.fps ?? 30), [w, h] = (opts.size ?? '1080x1920').split('x').map(Number);
  if (Math.abs(w / h - PAGE.width / PAGE.height) > 0.002) throw new Error(`--size ${opts.size}: must have the shape of ${PAGE.width}x${PAGE.height}`);
  const alpha = out.endsWith('.mov');
  const { browser, page, errors } = await open(scene, voiceFile, w / PAGE.width);
  try {
    const from = Number(opts.from ?? 0), to = Number(opts.to ?? await page.evaluate(() => window.FILM.length));
    const codec = alpha ? ['-c:v', 'qtrle'] : ['-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p'];
    const ffmpeg = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-', '-vf', `scale=${w}:${h}`, ...codec, out],
      { stdio: ['pipe', 'inherit', 'inherit'] });
    let dead = null;
    const done = new Promise(res => ffmpeg.on('close', code => { dead = code; res(code); }));
    ffmpeg.on('error', e => { dead = e.message; });
    ffmpeg.stdin.on('error', () => {});   // its exit code tells more than the broken pipe
    const count = Math.round((to - from) * fps);
    for (let i = 0; i < count && dead === null; i++) {
      await page.evaluate(t => window.FILM.seek(t), from + i / fps);
      const shot = await page.screenshot(alpha ? { type: 'png', omitBackground: true } : { type: 'jpeg', quality: 95 });
      if (!ffmpeg.stdin.write(shot) && dead === null) await Promise.race([done, new Promise(r => ffmpeg.stdin.once('drain', r))]);
    }
    ffmpeg.stdin.end();
    if (await done !== 0) throw new Error(`ffmpeg failed (${dead}) for ${out}`);
    if (errors.length) throw new Error(`${scene}: ${errors[0]}`);
    console.log(`${count} frames -> ${out}`);
  } finally {
    await browser.close();
  }
}

const [mode, scene, voiceFile, out, ...rest] = process.argv.slice(2);
if (!['read', 'render'].includes(mode) || !out) {
  console.error('usage: browser.mjs read|render <scene.html> <voice.json> <out> [--fps N] [--size WxH] [--from S] [--to S]');
  process.exit(2);
}
const opts = {};
for (let i = 0; i < rest.length; i += 2) opts[rest[i].replace(/^--/, '')] = rest[i + 1];
await (mode === 'read' ? read(scene, voiceFile, out) : render(scene, voiceFile, out, opts))
  .catch(e => { console.error(`browser: ${e.message}`); process.exit(1); });
