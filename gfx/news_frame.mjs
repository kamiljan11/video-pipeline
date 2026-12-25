// news_frame.mjs <frame.json> <out dir>: the pictures of the news bar (news_frame.py), 1080 px wide and transparent around the drawing.
// intro.png: the name of the series and the date, for the first seconds. label.png: the block with the topic. strip.png: the running
// text; assemble.py moves it (the "scroll" of the EDL frame). bg.png: the ground of the bar. The look is that of the ticker of a long
// news film: a navy ground, a turquoise rule and block, white bold text, diamonds between the items.
// frame.json: {"name", "date", "label", "speed", "intro_s", "items": [{"t", "text"}], "facts": [...], "end": film seconds}
// layout.json: {"label_w", "strip_w", "items": [{"text", "p", "w", "t", "kind"}]}, p = x on the strip (gfx/test/news.test.mjs).
import fs from 'fs'; import path from 'path';
import { chromium } from 'playwright-core';

export const BAR_H = 76, W = 1080, GAP = 34, DIAMOND = '◆', ENTER_X = W - 40;
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const FONT = 'Montserrat,Poppins,Arial,sans-serif';
const CSS = `*{margin:0;box-sizing:border-box}body{background:transparent;font-family:${FONT}}
.bg{width:${W}px;height:${BAR_H}px;background:rgba(6,16,26,.96);border-top:3px solid #22D3EE}
.lab{display:inline-flex;align-items:center;height:${BAR_H}px;padding:0 26px;background:#22D3EE;color:#06101A;font:800 30px ${FONT};letter-spacing:.1em;white-space:nowrap;text-transform:uppercase}
.intro{position:relative;width:${W}px;height:${BAR_H}px;display:flex;align-items:center;justify-content:space-between}
.intro .d{padding:0 30px;color:#FAFAF8;font:700 30px ${FONT};letter-spacing:.04em}
.run{position:relative;height:${BAR_H}px;white-space:nowrap;color:#FAFAF8;font:700 32px ${FONT}}
.run span{position:absolute;top:0;height:${BAR_H}px;display:flex;align-items:center}.run i{font-style:normal;color:#22D3EE}`;

export function check(f) {
  const bad = [];
  for (const k of ['name', 'date', 'label']) if (!(typeof f[k] === 'string' && f[k].trim())) bad.push(`"${k}" is text`);
  if (!(Number.isFinite(f.speed) && f.speed >= 40 && f.speed <= 300)) bad.push('"speed" = px a second, 40..300');
  if (!(Number.isFinite(f.intro_s) && f.intro_s >= 0 && f.intro_s <= 6)) bad.push('"intro_s" = 0..6 s');
  if (!(Array.isArray(f.items) && f.items.length && f.items.every(x => Number.isFinite(x?.t) && typeof x.text === 'string' && x.text.trim())))
    bad.push('"items" = [{"t": s, "text": "..."}] in film order');
  else if (f.items.some((x, i) => i && x.t < f.items[i - 1].t)) bad.push('"items" in film order');
  if (f.facts !== undefined && !(Array.isArray(f.facts) && f.facts.every(s => typeof s === 'string' && s.trim()))) bad.push('"facts" = short lines');
  if (f.end !== undefined && !(Number.isFinite(f.end) && f.end > 0)) bad.push('"end" = the film length in s');
  return bad;
}

// strip x of each item: its left edge comes in at the right edge (ENTER_X) of the frame at its time t; an item never starts
// before the end of the one before (+ a diamond); a gap wide enough takes a fact
export function layout(f, labelW, width, diamondW) {
  const x0 = labelW, enter = t => ENTER_X - x0 + f.speed * (t - f.intro_s);
  const facts = [...(f.facts ?? [])], out = [], sep = GAP * 2 + diamondW;
  let end = null, k = 0;  // end = right edge of the last piece on the strip (null: nothing yet, the next starts at 0)
  const next = () => (end === null ? GAP : end + sep);  // the first fact starts clear of the label
  for (const it of f.items) {
    const want = Math.max(enter(it.t), next());
    // facts fill the room before each source, from the start of the strip, in turn, each between diamonds: the bar is never an
    // empty band
    while (facts.length) {
      const fw = width(facts[k % facts.length]);
      if (next() + fw + sep > want) break;
      out.push({ text: facts[k % facts.length], p: next(), w: fw, t: null, kind: 'fact' }); end = out.at(-1).p + fw; k++;
    }
    const p = Math.max(want, next());
    out.push({ text: it.text, p, w: width(it.text), t: it.t, kind: 'source' }); end = p + out.at(-1).w;
  }
  // after the last source the facts keep the bar running to the end of the film
  const last = Number.isFinite(f.end) ? enter(f.end) + W : 0;
  while (facts.length && next() < last) {
    const fw = width(facts[k % facts.length]);
    out.push({ text: facts[k % facts.length], p: next(), w: fw, t: null, kind: 'fact' }); end = out.at(-1).p + fw; k++;
  }
  return { label_w: labelW, strip_w: Math.ceil(end + W), items: out };
}

export const pages = (f, lay) => ({
  bg: `<style>${CSS}</style><div class="bg"></div>`,
  intro: `<style>${CSS}</style><div class="intro"><span class="lab">${esc(f.name)}</span><span class="d">${esc(f.date)}</span></div>`,
  label: `<style>${CSS}</style><span class="lab">${esc(f.label)}</span>`,
  strip: `<style>${CSS}</style><div class="run" style="width:${lay.strip_w}px">${lay.items.map((x, i) =>
    `${i ? `<span style="left:${Math.round(x.p - GAP - DW(lay))}px"><i>${DIAMOND}</i></span>` : ''}<span style="left:${Math.round(x.p)}px">${esc(x.text)}</span>`).join('')}</div>`,
});
const DW = lay => lay.diamond_w ?? 20;

if (import.meta.url === `file://${process.argv[1]}`) {
  const [spec, out] = process.argv.slice(2);
  const f = JSON.parse(fs.readFileSync(spec, 'utf8')), bad = check(f);
  if (bad.length) { console.error(`news_frame: ${bad.join('; ')}`); process.exit(2); }
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch({ executablePath: process.env.CHROME ?? '/usr/bin/google-chrome' });
  try {
    const p = await b.newPage({ viewport: { width: W, height: BAR_H } });
    await p.setContent(`<style>${CSS}</style><div class="run" id="m"></div><span class="lab" id="l">${esc(f.label)}</span>`);
    await p.evaluate(() => document.fonts.ready);
    const width = async s => p.evaluate(t => { const m = document.getElementById('m'); m.innerHTML = '<span style="position:static;display:inline-block;height:auto"></span>'; m.firstChild.textContent = t; return m.firstChild.getBoundingClientRect().width; }, s);
    const labelW = await p.evaluate(() => document.getElementById('l').getBoundingClientRect().width);
    const texts = [...f.items.map(x => x.text), ...(f.facts ?? []), DIAMOND], wd = new Map();
    for (const t of texts) wd.set(t, await width(t));
    const lay = { ...layout(f, Math.ceil(labelW), t => wd.get(t), wd.get(DIAMOND)), diamond_w: wd.get(DIAMOND), enter_x: ENTER_X };  // news_frame.py late() reads it
    const h = pages(f, lay);
    const shot = async (doc, file, width) => {
      await p.setViewportSize({ width, height: BAR_H }); await p.setContent(doc); await p.evaluate(() => document.fonts.ready);
      await p.screenshot({ path: path.join(out, file), omitBackground: true, clip: { x: 0, y: 0, width, height: BAR_H } });
    };
    await shot(h.bg, 'bg.png', W); await shot(h.intro, 'intro.png', W);
    await shot(h.label, 'label.png', Math.ceil(labelW)); await shot(h.strip, 'strip.png', lay.strip_w);
    fs.writeFileSync(path.join(out, 'layout.json'), JSON.stringify(lay, null, 1));
    console.log(`news_frame: bar, intro, label ${Math.ceil(labelW)} px, strip ${lay.strip_w} px with ${lay.items.length} items -> ${out}`);
  } finally { await b.close(); }
}
