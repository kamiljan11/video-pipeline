// carousel_gfx.mjs <post dir>...: the Instagram carousel (carousel.json -> slide_01.png ... slide_NN.png + slide_NN.txt, 1080x1350, 4:5).
// One idea per slide. carousel.json says what (ig_carousel.py derives it from the post); the look of the LinkedIn graphic
// (theme, font, footer, CSP) is reused from post_gfx.mjs, so a carousel and the graphic of one post look like one brand:
//   {"theme": "cetus", "author": "Kamil Jan · Higher Minds",
//    "slides": [{"type": "hook", "kicker": "small label", "title": "the thesis", "sub": "swipe hint"},
//               {"type": "idea", "head": "optional small label", "text": "one idea, 1-3 sentences"}, ... 3-8 of them,
//               {"type": "step", "num": "1", "head": "2-7 words", "text": "one idea, 1-3 sentences", "prompt": "the words to paste", "art": "s02.svg"},
//               {"type": "call", "title": "the closing question", "call": "the ONE call", "bio": "line with 'link w bio'"}]}
// "art" (any slide): a bare .svg file name in the carousel folder, an own drawing of that slide's idea (gfx/art_lib.mjs checks
// it); the drawing takes the space under the words and must get at least ART_MIN_PX of height. "look": "paper" draws the
// slides on the theme's paper (--paper, --paper-ink, --pen) instead of its dark background (kamiljan theme).
// "prompt" (idea or step): the words to paste into a chat, drawn in a framed box under the text, smaller than the text
// (the refs, 2026-12-06: a numbered keyword title, a short line, the prompt in a box, the picture under it).
// Out per slide: slide_NN.png and slide_NN.txt (its words: ig_check.py reads the numbers and the call from them). The page
// counter is drawn as dots, never as digits, so no number appears that the film never says.
import { chromium } from 'playwright-core';
import fs from 'fs'; import os from 'os'; import path from 'path'; import { pathToFileURL } from 'url';
import { prose, esc } from './html_lib.mjs';
import { CSP, W, H, css, ART_MIN_PX, LOOKS } from './post_gfx.mjs';
import { isMain } from './cli.mjs';
import { readArt, ART_FILE, ART_TEXT_FIT } from './art_lib.mjs';
import { SQ, SUFFIX, ARRANGEMENTS, DRAWN, share, pickSquare, whyPadded } from './square_lib.mjs';

export const SLIDES = [5, 10];  // slides_ok in style/platform_limits.json "instagram" (ig_check warns outside)
export const HOOK_MAX = 160;    // characters of the hook slide (= ig_carousel.HOOK_MAX)
export const IDEA_MAX = 260;    // characters of one idea: longer is two ideas
export const ART_TEXT_MAX = 54;  // px: the largest text size on a slide with a drawing
export const ART_HOOK_MAX = 88;  // px: on the hook with a drawing (the thesis stays the biggest words of the carousel)
export { ART_MIN_PX };  // one rule for slides and post graphics: under 520 px a drawing reads as an icon (post_gfx.mjs)
                                // (refs 2026-12-06: the picture fills a third or more of the slide; 440 = a third of the space under the margins)
const FIELDS = { hook: ['kicker', 'title', 'sub'], idea: ['head', 'text', 'prompt'], step: ['num', 'head', 'text', 'prompt'], call: ['title', 'call', 'bio'] };

// every word a slide shows, in reading order (what slide_NN.txt holds)
export function slideWords(s) {
  return (FIELDS[s.type] ?? []).map(k => s[k]).filter(x => typeof x === 'string' && x.trim()).join(' ').split(/\s+/).filter(Boolean);
}

// the spec before a browser starts; returns the problems (empty = fine)
export function checkCarousel(c) {
  if (!c || typeof c !== 'object' || Array.isArray(c)) return ['carousel.json = an object {"slides": [...]}'];
  const sl = c.slides;
  if (!Array.isArray(sl) || sl.some(s => !s || typeof s !== 'object' || Array.isArray(s))) return ['"slides" = a list of objects'];
  const bad = [];
  if (sl.length < SLIDES[0] || sl.length > SLIDES[1]) bad.push(`${sl.length} slides, want ${SLIDES[0]}-${SLIDES[1]} (a hook, 3-8 ideas, a call)`);
  if (sl[0]?.type !== 'hook') bad.push('the first slide = {"type": "hook"}');
  if (sl.at(-1)?.type !== 'call') bad.push('the last slide = {"type": "call"}');
  sl.forEach((s, i) => {
    const at = `slide ${i + 1}`;
    if (!FIELDS[s.type]) return bad.push(`${at}: "type" = hook, idea, step or call`);
    if (i > 0 && i < sl.length - 1 && !['idea', 'step'].includes(s.type)) bad.push(`${at}: only the first slide is a hook and the last a call, the rest ideas or steps`);
    if (s.art !== undefined && (typeof s.art !== 'string' || !ART_FILE.test(s.art))) bad.push(`${at}: "art" = a bare .svg file name in the folder`);
    if (s.type === 'step' && (typeof s.head !== 'string' || !s.head.trim())) bad.push(`${at}: a step needs its "head"`);
    for (const k of FIELDS[s.type]) if (s[k] !== undefined && typeof s[k] !== 'string') bad.push(`${at}: "${k}" = a string`);
    const need = { hook: 'title', idea: 'text', step: 'text', call: 'call' }[s.type];
    if (typeof s[need] !== 'string' || !s[need].trim()) bad.push(`${at}: "${need}" is empty`);
    if (['idea', 'step'].includes(s.type) && typeof s.text === 'string' && s.text.length + (s.prompt ?? '').length > IDEA_MAX) bad.push(`${at}: ${s.text.length + (s.prompt ?? '').length} characters, one idea is at most ${IDEA_MAX}: split it`);
    if (s.type === 'hook' && typeof s.title === 'string' && s.title.length > HOOK_MAX) bad.push(`${at}: the hook is ${s.title.length} characters, at most ${HOOK_MAX}`);
  });
  if (c.theme !== undefined && (typeof c.theme !== 'string' || !/^[a-z0-9-]{1,40}$/.test(c.theme))) bad.push('"theme" = a name from style/themes, like "cetus"');
  if (c.author !== undefined && typeof c.author !== 'string') bad.push('"author" = a string');
  if (c.look !== undefined && !LOOKS.includes(c.look)) bad.push(`"look" = one of ${LOOKS.join(', ')}`);
  if (/[—–]/.test(JSON.stringify(c))) bad.push('a long dash (— or –): use a comma, a colon or a full stop');
  return bad;
}

const slideCss = `
.pg{padding:84px 80px 0}
.dots{display:flex;gap:12px;align-items:center}.dots b{width:14px;height:14px;border-radius:50%;background:var(--line)}.dots b.on{background:var(--acc);width:34px;border-radius:7px}
.mid{flex:1;display:flex;flex-direction:column;justify-content:center;padding-bottom:190px}
.hook .title{font-size:var(--s);line-height:1.08}
.sub{margin-top:54px;font-size:36px;font-weight:700;color:var(--acc);letter-spacing:.04em}
.hd{font-size:32px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:var(--acc);margin-bottom:30px}
.tx{font-size:var(--s);font-weight:800;line-height:1.22;color:#fff;letter-spacing:-.01em}
.idea.card .tx{background:rgba(var(--acc-rgb),.12);border-left:12px solid var(--acc);border-radius:0 26px 26px 0;padding:52px 52px}
.idea.plain .tx{font-weight:700;color:var(--soft)}.idea.plain .tx::before{content:"";display:block;width:150px;height:10px;border-radius:5px;background:var(--acc);margin-bottom:44px}
.btn{align-self:flex-start;margin-top:56px;padding:26px 46px;border-radius:60px;background:var(--acc);color:var(--ink);font-size:42px;font-weight:900}
.bio{margin-top:40px;font-size:36px;font-weight:600;color:var(--mute);line-height:1.3}
.mid.has-art{justify-content:flex-start;padding-top:40px;padding-bottom:150px}
.art{flex:1 1 0;min-height:0;margin-top:34px;margin-left:-30px;margin-right:-30px;display:flex;align-items:center;justify-content:center}
.art svg{max-width:100%;max-height:100%}
.stp{display:flex;align-items:center;gap:30px;margin-bottom:34px}
.no{flex:0 0 108px;height:108px;border-radius:50%;background:var(--acc);color:var(--ink);font-size:62px;font-weight:900;display:flex;align-items:center;justify-content:center}
.stp .hd{margin:0;font-size:58px;letter-spacing:-.01em;text-transform:none;line-height:1.05;color:#fff}
.step .tx{font-weight:600;color:var(--soft);line-height:1.28}
.pr{margin-top:30px;padding:26px 34px;border:4px solid var(--acc);border-radius:22px;font-size:calc(var(--s) * .74);font-weight:600;line-height:1.3;color:#fff}`;
// the paper look: the theme's paper, ink and pen (kamiljan: the paper board of the films) instead of the dark background
const paperCss = `
html,body{background:var(--paper,#FAFAF8);color:var(--paper-ink,#23272D)}.pg{background:none}
.title,.tx,.stp .hd,.idea.card .tx{color:var(--paper-ink,#23272D)}.kick,.hd,.sub{color:var(--pen,#0A7D8C)}.rule{background:var(--pen,#0A7D8C)}
.idea.plain .tx{color:var(--paper-ink,#23272D)}.idea.plain .tx::before{background:var(--pen,#0A7D8C)}
.idea.card .tx{background:rgba(10,125,140,.08);border-left-color:var(--pen,#0A7D8C)}.step .tx{color:var(--paper-ink,#23272D)}
.pr{border-color:var(--pen,#0A7D8C);background:#fff;color:var(--paper-ink,#23272D)}
.no{background:var(--pen,#0A7D8C);color:#fff}.btn{background:var(--pen,#0A7D8C);color:#fff}.bio{color:var(--pen-soft,#5E7380)}
.foot{color:var(--pen,#0A7D8C)}.foot i{background:var(--paper-line,#E3E3DF)}.dots b{background:var(--paper-line,#E3E3DF)}.dots b.on{background:var(--pen,#0A7D8C)}`;

// the square slide (gfx/square_lib.mjs): stack = the 4:5 order on a 1080 px page; side = the words left, the drawing right
const squareCss = how => `html,body{height:${SQ}px}` + (how !== 'side' ? '' : `
.mid.side{flex-direction:row;align-items:center;gap:44px}.mid.side>.col{flex:1 1 0;min-width:0;display:flex;flex-direction:column;justify-content:center}
.mid.side>.art{flex:1.15 1 0;height:100%;margin:0}`);

// art = the slide's inline SVG (readArt in main); slideHtml stays pure for the tests; how = a square arrangement or null (4:5)
export function slideHtml(c, i, art = null, how = null) {
  const s = c.slides[i];
  const side = how === 'side' && art;
  const pic = art && !side ? `<div class="art">${art}</div>` : '';
  const ha = art ? ' has-art' : '';
  const pr = s.prompt ? `<div class="pr tx-fit">${prose(s.prompt)}</div>` : '';
  const dots = `<div class="dots">${c.slides.map((_, j) => `<b${j === i ? ' class="on"' : ''}></b>`).join('')}</div>`;
  const foot = `<div class="foot"><span>${esc(c.author ?? 'Kamil Jan')}</span><i></i>${dots}</div>`;
  let mid;
  if (s.type === 'hook') {
    mid = `<div class="mid hook${ha}">${s.kicker ? `<div class="kick">${prose(s.kicker)}</div>` : ''}<div class="title tx-fit">${prose(s.title)}</div>` +
      `<div class="rule"></div>${s.sub ? `<div class="sub">${prose(s.sub)}</div>` : ''}${pic}</div>`;
  } else if (s.type === 'idea') {
    mid = `<div class="mid idea ${i % 2 ? 'card' : 'plain'}${ha}">${s.head ? `<div class="hd">${prose(s.head)}</div>` : ''}<div class="tx tx-fit">${prose(s.text)}</div>${pr}${pic}</div>`;
  } else if (s.type === 'step') {
    mid = `<div class="mid step${ha}"><div class="stp">${s.num ? `<div class="no">${esc(s.num)}</div>` : ''}<div class="hd tx-fit">${prose(s.head)}</div></div>` +
      `<div class="tx tx-fit">${prose(s.text)}</div>${pr}${pic}</div>`;
  } else {
    mid = `<div class="mid call${ha}">${s.title ? `<div class="tx tx-fit">${prose(s.title)}</div>` : ''}${pic}<div class="btn">${prose(s.call)}</div>${s.bio ? `<div class="bio">${prose(s.bio)}</div>` : ''}</div>`;
  }
  // side: the same words in a column left of the drawing
  if (side) mid = mid.replace(/^<div class="mid ([^"]*)">([\s\S]*)<\/div>$/, (_, cls, inner) => `<div class="mid ${cls} side"><div class="col">${inner}</div><div class="art">${art}</div></div>`);
  return `<style>${css(c.theme ?? 'cetus')}${slideCss}${c.look === 'paper' ? paperCss : ''}${how ? squareCss(how) : ''}</style><div class="pg">${mid}</div>${foot}`;
}

// runs inside the page: the largest text size at which no word is cut at a box edge and the text clears the footer
export const fitScript = (artMin = ART_MIN_PX) => `(() => {
  // with a drawing the words stay small and the picture big (refs 2026-12-06: ~40-50 px words, the picture a third to most of the slide)
  const sizes = [96, 88, 80, 72, 66, 60, 54, 50, 46, 42].filter(px => !document.querySelector('.art') || px <= (document.querySelector('.hook') ? ${ART_HOOK_MAX} : ${ART_TEXT_MAX}));
  const run = px => {
    document.documentElement.style.setProperty('--s', px + 'px');
    const bad = [...document.querySelectorAll('.tx-fit,.btn,.bio,.sub,.hd,.kick')]
      .filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.className + ' "' + e.textContent.slice(0, 24) + '" is ' + (e.scrollWidth - e.clientWidth) + ' px wider than its box');
    const last = [...document.querySelector('.mid').children].at(-1);
    if (last.getBoundingClientRect().bottom > document.querySelector('.foot').getBoundingClientRect().top - 20) bad.push('the text runs into the footer');
    if (document.querySelector('.mid > *').getBoundingClientRect().top < 40) bad.push('the text runs over the top edge');
    const art = document.querySelector('.art');
    if (art && art.getBoundingClientRect().height < ${artMin}) bad.push('the drawing gets ' + Math.round(art.getBoundingClientRect().height) + ' px, at least ${artMin}');
    return bad;
  };
  let bad = [];
  for (const px of sizes) { bad = run(px); if (!bad.length) return px; }
  throw new Error(bad.join('; ') + ' even at ' + sizes[sizes.length - 1] + 'px: shorter text');
})()`;
export const FIT = fitScript();
// a square is held to the padded slide's drawing (square_lib.mjs), not to a height
const FIT_SQUARE = fitScript(0);

async function main() {
  const square = process.argv.includes('--square');
  const dirs = process.argv.slice(2).filter(a => a !== '--square');
  if (!dirs.length) { console.error('usage: node gfx/carousel_gfx.mjs [--square] <post dir with carousel.json>...'); process.exit(2); }
  const read = d => { const f = path.join(d, 'carousel.json'); try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { console.error(`carousel_gfx.mjs: ${f}: ${e.message}`); process.exit(1); } };
  const specs = dirs.map(d => [d, read(d)]);
  const bad = specs.flatMap(([d, c]) => checkCarousel(c).map(b => `${d}: ${b}`));
  if (bad.length) { console.error(`carousel_gfx.mjs:\n  ${bad.join('\n  ')}`); process.exit(1); }
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'carousel-gfx-'));
  let browser;
  try {
    browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
    // one slide laid out at its largest text size, then the gates; returns the problems and the drawn area
    const lay = async (d, c, i, how) => {
      const h = how ? SQ : H;
      const page = await browser.newPage({ viewport: { width: W, height: h }, javaScriptEnabled: false });
      const f = path.join(tmp, 'p.html');
      const art = c.slides[i].art ? readArt(d, c.slides[i].art) : null;
      fs.writeFileSync(f, `<!doctype html><meta charset="utf-8">${CSP}${slideHtml(c, i, art, how)}`);
      await page.goto(pathToFileURL(f).href, { waitUntil: 'load' });
      await page.evaluate(() => document.fonts.ready);
      let size, problems = [];
      try { size = await page.evaluate(how ? FIT_SQUARE : FIT); } catch (e) { problems.push(e.message); }
      problems = [...problems, ...(await page.evaluate(ART_TEXT_FIT))];
      return { page, how, size, problems, share: share(await page.evaluate(DRAWN), W, h) };
    };
    for (const [d, c] of specs) {
      // a shorter carousel or an older layout leaves no old slide or square behind
      for (const f of fs.readdirSync(d)) if (/^slide_\d\d(_1x1)?\.(png|txt)$/.test(f)) fs.rmSync(path.join(d, f));
      const padded = [];  // slides whose square would show the drawing smaller than the padded slide
      for (let i = 0; i < c.slides.length; i++) {
        const nn = String(i + 1).padStart(2, '0');
        const tall = await lay(d, c, i, null);
        if (tall.problems.length) throw new Error(`${d} slide ${i + 1}: ${tall.problems.join('; ')}`);
        await tall.page.screenshot({ path: path.join(d, `slide_${nn}.png`) });
        await tall.page.close();
        fs.writeFileSync(path.join(d, `slide_${nn}.txt`), `${slideWords(c.slides[i]).join(' ')}\n`);
        console.log(`carousel_gfx: ${path.join(d, `slide_${nn}.png`)} (${c.slides[i].type}, ${tall.size}px)`);
        if (!square) continue;
        const tries = [];
        for (const how of c.slides[i].art ? ARRANGEMENTS : ['stack']) tries.push(await lay(d, c, i, how));
        const pick = pickSquare(tries, tall.share);
        const sq = path.join(d, `slide_${nn}${SUFFIX}.png`);
        if (pick) { await pick.page.screenshot({ path: sq }); console.log(`carousel_gfx: ${sq} (${pick.how}, ${pick.size}px)`); }
        else padded.push(`slide ${i + 1}: ${whyPadded(tries, tall.share)}`);
        for (const t of tries) await t.page.close();
      }
      // one carousel, one form: a swipe from a square slide to a padded one jumps, so one padded slide pads them all
      if (square && padded.length) {
        for (const f of fs.readdirSync(d)) if (/^slide_\d\d_1x1\.png$/.test(f)) fs.rmSync(path.join(d, f));
        console.log(`carousel_gfx: ${d}: no squares, the padded slides win (${padded.length} of ${c.slides.length}): ${padded.join(' | ')}`);
      }
    }
  } finally {
    await browser?.close(); fs.rmSync(tmp, { recursive: true, force: true });
  }
}

if (isMain(import.meta.url)) await main();
