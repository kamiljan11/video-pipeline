// Record one cited page for a source window (source_window.py, Kamil 2026-12-11): live Chrome, a visible cursor, and the
// cited words marked with a marker stroke when the speaker says them. Like the news path's recorder in look (path 4), but
// its own code: the news path is isolated (ADR-0050). Network: the same guard as webshot.mjs (public addresses only).
// usage: node gfx/source_rec.mjs <job.json>   job = {url, dur, marks: [{text, t}], view: {width, height, zoom, video}, out, frame, key}
// writes <out> (webm), <out>.json {key, trim, marks: [{text, found}]} and frame.out (the still window layer, frameHtml);
// exit 1 when the page does not load
import fs from 'fs'; import path from 'path';
import { chromium } from 'playwright-core';
import { checkUrl, allowedRequest } from './webshot_lib.mjs';
import { startGuardProxy, chromeArgs, chromeProxy } from './netguard.mjs';
import { isMain } from './cli.mjs';

export const SCROLL_LEAD = 1.4;  // s before a mark's word: the page scrolls to it, so the stroke sweeps in on the word
export const SWEEP_S = 0.8;      // marker stroke sweep (as the news path: the words stay marked)

// the timeline of one window: [{kind: 'scroll'|'mark', text, at}] sorted, inside [0, dur - 0.5]; a mark too close to the
// previous one still gets its scroll, just later (never two scrolls at once)
export function schedule(marks, dur) {
  const out = []; let free = 0;
  for (const m of [...marks].sort((a, b) => a.t - b.t)) {
    const at = Math.min(Math.max(m.t, 0), Math.max(0, dur - 0.5));
    const scroll = Math.max(free, at - SCROLL_LEAD);
    out.push({ kind: 'scroll', text: m.text, at: +scroll.toFixed(3) });
    out.push({ kind: 'mark', text: m.text, at: +Math.max(at, scroll + 0.6).toFixed(3) });
    free = Math.max(at, scroll + 0.6) + SWEEP_S;
  }
  return out;
}

const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// the still layer under the page clip: theme background, the window (rounded, accent rim, soft shadow) with its address bar,
// and the source name in the column above the PiP circle. The clip goes into geom.content (assemble.py overlays it).
export function frameHtml(fr, fontUrl = '') {
  const { W, H, win: w, bar, border: bd, content: c, side: sd } = fr.geom; const k = W / 2560;
  const face = fontUrl ? `@font-face{font-family:M;src:url(${fontUrl});font-weight:100 900}` : '';
  return `<!doctype html><html><head><meta charset="utf-8"><style>${face}
  *{margin:0;box-sizing:border-box}html,body{width:${W}px;height:${H}px;background:${fr.bg};font-family:M,Montserrat,sans-serif;overflow:hidden}
  .glow{position:absolute;left:${w.x - 200 * k}px;top:${w.y - 200 * k}px;width:${w.w + 400 * k}px;height:${w.h + 400 * k}px;
    background:radial-gradient(closest-side,${fr.acc}22,transparent)}
  .win{position:absolute;left:${w.x}px;top:${w.y}px;width:${w.w}px;height:${w.h}px;border-radius:${18 * k}px;background:#0E1E2A;
    border:${bd}px solid ${fr.acc};box-shadow:0 ${30 * k}px ${80 * k}px rgba(0,0,0,.55)}
  .bar{position:absolute;left:0;top:0;right:0;height:${bar - bd}px;display:flex;align-items:center;gap:${12 * k}px;padding-left:${24 * k}px}
  .dot{width:${16 * k}px;height:${16 * k}px;border-radius:50%}
  .url{margin-left:${28 * k}px;height:${bar - 22 * k}px;width:${900 * k}px;border-radius:${10 * k}px;background:#16303F;color:#B7C4CC;
    font-size:${24 * k}px;font-weight:500;display:flex;align-items:center;padding-left:${22 * k}px;letter-spacing:.02em}
  .page{position:absolute;left:${c.x}px;top:${c.y}px;width:${c.w}px;height:${c.h}px;background:#fff}
  .side{position:absolute;left:${sd.x}px;top:${sd.y}px;width:${sd.w}px;color:#fff}
  .tag{color:${fr.acc};font-size:${30 * k}px;font-weight:800;letter-spacing:.18em}
  .name{font-size:${58 * k}px;font-weight:800;line-height:1.08;margin-top:${14 * k}px}
  .host{color:#B7C4CC;font-size:${30 * k}px;font-weight:500;margin-top:${18 * k}px}
  .rule{width:${90 * k}px;height:${6 * k}px;border-radius:${3 * k}px;background:${fr.acc};margin-top:${26 * k}px}
  </style></head><body><div class="glow"></div>
  <div class="win"><div class="bar"><span class="dot" style="background:#FF5F57"></span><span class="dot" style="background:#FEBC2E"></span>
  <span class="dot" style="background:#28C840"></span><span class="url">${esc(fr.address ?? `https://${fr.host}`)}</span></div></div>
  <div class="page"></div>
  <div class="side"><div class="tag">${esc(fr.tag ?? 'ŹRÓDŁO')}</div><div class="name">${esc(fr.label)}</div><div class="host">${esc(fr.host)}</div><div class="rule"></div></div>
  </body></html>`;
}

async function drawFrame(browser, fr) {
  const font = fs.existsSync(fr.font) ? `data:font/ttf;base64,${fs.readFileSync(fr.font).toString('base64')}` : '';
  const ctx = await browser.newContext({ viewport: { width: fr.geom.W, height: fr.geom.H }, deviceScaleFactor: 1 });
  try {
    await ctx.route('**/*', r => r.request().url().startsWith('data:') ? r.continue() : r.abort());  // no network for the layer
    const pg = await ctx.newPage();
    await pg.setContent(frameHtml(fr, font), { waitUntil: 'load' });
    await pg.evaluate(() => document.fonts.ready);
    await pg.screenshot({ path: fr.out, type: 'png' });
  } finally { await ctx.close(); }
}

const CURSOR = `(() => {
  if (document.getElementById('__cur')) return;
  const c = document.createElement('div'); c.id = '__cur';
  c.innerHTML = '<div style="position:absolute;left:-17px;top:-17px;width:40px;height:40px;border-radius:50%;background:rgba(250,204,21,.38);box-shadow:0 0 0 2px rgba(250,204,21,.55)"></div><svg style="position:relative" width="28" height="28" viewBox="0 0 24 24"><path d="M3 2l7 19 2.5-7.5L20 11z" fill="#fff" stroke="#000" stroke-width="1.5"/></svg>';
  Object.assign(c.style, {position:'fixed', left:'0', top:'0', zIndex:2147483647, pointerEvents:'none'});
  document.documentElement.appendChild(c);
  addEventListener('mousemove', e => { c.style.transform = 'translate(' + e.clientX + 'px,' + e.clientY + 'px)'; }, true);
})()`;

// consent / newsletter layers are hidden, never answered (no consent is given on Kamil's behalf)
const HIDE = `(() => {
  const RX = /cookie|ciasteczk|consent|zgod|rodo|gdpr|newsletter|subscribe|privacy/i; let n = 0;
  for (const el of document.querySelectorAll('#onetrust-banner-sdk,#onetrust-consent-sdk,#CybotCookiebotDialog,#didomi-host,#usercentrics-root,.fc-consent-root,.qc-cmp2-container,.cc-window,#cookie-law-info-bar,.cmplz-cookiebanner')) { el.remove(); n++; }
  const area = innerWidth * innerHeight;
  for (const el of document.querySelectorAll('body *')) {
    if (el.id === '__cur' || el.closest('#__cur')) continue;
    const cs = getComputedStyle(el);
    if (cs.position !== 'fixed' && cs.position !== 'sticky') continue;
    const r = el.getBoundingClientRect();
    if (r.top < 2 && r.height < 140 && !RX.test((el.innerText || '').slice(0, 400))) continue;  // a site header stays
    if (r.width * r.height > area * 0.2 || RX.test(el.id + ' ' + el.className + ' ' + (el.innerText || '').slice(0, 400))) { el.style.setProperty('display', 'none', 'important'); n++; }
  }
  for (const el of document.querySelectorAll('[role=dialog],[aria-modal=true],dialog')) if (RX.test((el.innerText || '').slice(0, 2000))) { el.remove(); n++; }
  // a consent layer locks the page behind it (TechRadar 2026-12-14: body position:fixed, overflow:hidden, so nothing
  // scrolled for the whole window); the layer is hidden, so the lock goes too. Only <html> scrolls: two scrollers = none
  const de = document.documentElement, bd = document.body;
  if (de) for (const [k, v] of [['overflow-y', 'auto'], ['position', 'static'], ['height', 'auto']]) de.style.setProperty(k, v, 'important');
  if (bd) { if (getComputedStyle(bd).position === 'fixed') for (const [k, v] of [['position', 'static'], ['top', 'auto'], ['width', 'auto']]) bd.style.setProperty(k, v, 'important');
    for (const [k, v] of [['overflow', 'visible'], ['height', 'auto']]) bd.style.setProperty(k, v, 'important'); }
  return n;
})()`;

// find the text over the visible text nodes (whitespace ignored: a phrase may be split over elements) -> [[node, s, e]]
const FIND = `(needle) => {
  const want = needle.replace(/\\s+/g, '').toLowerCase(); const chars = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let t;
  while ((t = tw.nextNode())) {
    if (!t.parentElement || !t.parentElement.checkVisibility()) continue;
    for (let i = 0; i < t.data.length; i++) if (!/\\s/.test(t.data[i])) chars.push([t, i]);
  }
  const at = chars.map(([n, i]) => n.data[i]).join('').toLowerCase().indexOf(want);
  if (at < 0) return null;
  const pieces = [];
  for (let k = at; k < at + want.length; k++) {
    const [n, i] = chars[k]; const p = pieces[pieces.length - 1];
    if (p && p[0] === n) p[2] = i + 1; else pieces.push([n, i, i + 1]);
  }
  return pieces;
}`;

// Kamil 2026-12-14 (the TechRadar window of the koszt AI long, NOTES_LOG 200): "artykulu nie przewijales ... i tez jest biale
// miejsce nad": the page never moved (its own script held the scroll), the marks were made far under the fold and the meta
// still said found. So: the smooth scroll is looked at SCROLL_CHECK_MS later; a fact still outside the middle of the view
// is brought there by hand (every scrolling parent), and what the film shows is measured, not assumed (seen)
export const SEEN_BAND = [0.06, 0.94];  // of the view's height: a marked fact inside this band is seen
const SCROLL_CHECK_MS = 900;
const WHERE = `(needle) => { const p = (${FIND})(needle); if (!p) return null;
  const r = document.createRange(); r.setStart(p[0][0], p[0][1]); r.setEnd(p[p.length - 1][0], p[p.length - 1][2]);
  const b = r.getBoundingClientRect(); return { top: b.top, bottom: b.bottom, h: innerHeight, el: p[0][0].parentElement }; }`;
const warn = what => e => console.error('warn', `${what}: ${e.message.split('\n')[0]}`);
export const inView = (top, bottom, h, band = SEEN_BAND) => top >= h * band[0] && bottom <= h * band[1];

export async function scrollTo(page, text) {
  const ok = await page.evaluate(`(() => { const p = (${FIND})(${JSON.stringify(text)}); if (!p) return false;
    p[0][0].parentElement.scrollIntoView({ behavior: 'smooth', block: 'center' }); return true; })()`).catch(() => false);
  if (!ok) return false;
  await new Promise(r => setTimeout(r, SCROLL_CHECK_MS));
  await page.evaluate(`(() => { const w = (${WHERE})(${JSON.stringify(text)}); if (!w) return;
    if (w.top >= w.h * ${SEEN_BAND[0]} && w.bottom <= w.h * ${SEEN_BAND[1]}) return;
    const by = (w.top + w.bottom) / 2 - w.h / 2;  // the smooth scroll did not get there: move every scrolling parent
    for (let e = w.el; e; e = e.parentElement) {
      if (e.scrollHeight > e.clientHeight + 4) { const was = e.scrollTop; e.style.scrollBehavior = 'auto'; e.scrollTop = was + by;
        if (Math.abs(e.scrollTop - was) > 2) return; }
    }
    scrollBy({ top: by, behavior: 'instant' });
  })()`).catch(warn('the page was not scrolled by hand'));
  return true;
}

export async function seen(page, text) {
  return page.evaluate(`(() => { const w = (${WHERE})(${JSON.stringify(text)});
    return Boolean(w) && w.top >= w.h * ${SEEN_BAND[0]} && w.bottom <= w.h * ${SEEN_BAND[1]}; })()`).catch(e => (warn('it is not known whether the fact is in view')(e), false));
}

// the tallest band of the view with nothing drawn in it (0..1 of its height), from the boxes of what is drawn: an ad slot
// whose ad was blocked leaves a white hole over the article
export function blankBand(boxes, h) {
  const rows = boxes.filter(b => b.bottom > 0 && b.top < h && b.bottom - b.top > 1).map(b => [Math.max(0, b.top), Math.min(h, b.bottom)]).sort((a, b) => a[0] - b[0]);
  let end = 0, worst = 0;
  for (const [t, b] of rows) { worst = Math.max(worst, t - end); end = Math.max(end, b); }
  return +(Math.max(worst, h - end) / h).toFixed(3);
}
const DRAWN = `(() => { const out = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let t;
  while ((t = tw.nextNode())) { if (!t.data.trim() || !t.parentElement || !t.parentElement.checkVisibility()) continue;
    const r = document.createRange(); r.selectNodeContents(t); const b = r.getBoundingClientRect(); if (b.width > 1) out.push({ top: b.top, bottom: b.bottom }); }
  for (const el of document.querySelectorAll('img,video,canvas,svg')) { if (el.closest('#__cur') || !el.checkVisibility()) continue;  // a picture that did not load draws nothing
    const b = el.getBoundingClientRect(); if (b.width > 8 && b.height > 8 && (el.tagName !== 'IMG' || (el.complete && el.naturalWidth > 1))) out.push({ top: b.top, bottom: b.bottom }); }
  for (const el of document.querySelectorAll('body *')) { const c = getComputedStyle(el);  // a painted block (a header bar, a hero with a background picture)
    if (el.closest('#__cur') || !el.checkVisibility() || (c.backgroundImage === 'none' && (c.backgroundColor.endsWith(', 0)') || c.backgroundColor === 'transparent'))) continue;
    const b = el.getBoundingClientRect(), bg = c.backgroundColor.match(/[0-9]+/g) || [];
    if (b.width > innerWidth * 0.3 && b.height > 8 && b.height < innerHeight * 0.9 && (c.backgroundImage !== 'none' || bg.slice(0, 3).some(v => +v < 235))) out.push({ top: b.top, bottom: b.bottom }); }
  return { boxes: out, h: innerHeight }; })()`;
// A frame from another address cannot be read by a script of the page, but playwright sees into it. data-vp-frame = "drawn" or
// "empty"; one that is still loading, or came later, has no mark and stays
export async function markFrames(page) {
  for (const f of page.frames()) {
    if (f === page.mainFrame()) continue;
    const drawn = f.url().startsWith('chrome-error:') ? false
      : await f.evaluate(() => Boolean((document.body?.innerText || '').trim() || document.querySelector('img,video,canvas,svg'))).catch(() => null);
    if (drawn === null) continue;
    await f.frameElement().then(el => el.evaluate((n, d) => { n.dataset.vpFrame = d ? 'drawn' : 'empty'; }, drawn)).catch(warn('a frame was not marked'));
  }
}
// an empty slot (an ad that was blocked, a frame with nothing in it): tall, wide, nothing drawn inside -> it takes no room.
// A frame with something in it (a chart, a film, a quoted post) is part of the article and stays, unless it is named as an ad
export const COLLAPSE = `(() => { let n = 0; const log = [];
  const note = (el, why) => log.push(why + ' ' + el.tagName + '#' + el.id + '.' + String(el.className).slice(0, 50) + ' ' + Math.round(el.getBoundingClientRect().height));
  const AD = /(^|[-_ ])(ad|ads|advert|advertisement|adslot|adunit|leaderboard|sponsor|sponsored)([-_ ]|$)/i;  // whole name parts: "lazy-load" is no ad
  for (const el of document.querySelectorAll('iframe,ins,[class],[id],[data-ad]')) {
    if (el.closest('#__cur')) continue;
    if (!(el.tagName === 'IFRAME' || el.tagName === 'INS' || el.hasAttribute('data-ad') || AD.test(String(el.className) + ' ' + el.id))) continue;
    const r = el.getBoundingClientRect(), text = (el.innerText || '').trim();
    if (r.height >= 60 && r.width >= innerWidth * 0.3 && ((el.tagName === 'IFRAME' ? el.dataset.vpFrame === 'empty' || AD.test(String(el.className) + ' ' + el.id + ' ' + el.name) : !drawnIn(el)) || /^(advertisement|reklama)$/i.test(text))) { note(el, 'ad'); el.style.setProperty('display', 'none', 'important'); n++; }
  }
  // any other hole: a tall, wide block with nothing drawn in it (a picture that never loaded keeps its box)
  const painted = el => { if (drawnIn(el)) return true; for (const e of [el, ...el.querySelectorAll('*')]) { const c = getComputedStyle(e);
      if (c.backgroundImage !== 'none' || (c.backgroundColor.match(/[0-9]+/g) || []).slice(0, 3).some(v => +v < 235) && !c.backgroundColor.endsWith(', 0)')) return true; } return false; };
  function drawnIn(el) { if ((el.innerText || '').trim()) return true;
    if ([el, ...el.querySelectorAll('iframe')].some(f => f.tagName === 'IFRAME' && f.dataset.vpFrame !== 'empty')) return true;
    for (const m of el.querySelectorAll('img,video,canvas,svg')) if (m.tagName !== 'IMG' || (m.complete && m.naturalWidth > 1)) return true;
    return el.matches('video,canvas,svg') || (el.tagName === 'IMG' && el.complete && el.naturalWidth > 1); }
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('#__cur') || !el.checkVisibility()) continue;
    const r = el.getBoundingClientRect();
    if (r.height >= innerHeight * 0.15 && r.width >= innerWidth * 0.3 && !painted(el)) { note(el, 'hole'); el.style.setProperty('display', 'none', 'important'); n++; }
  }
  return log; })()`;
// pictures that wait for a scroll to load are asked for now: the window opens on the page's top, picture included
const EAGER = `(() => { for (const m of document.querySelectorAll('img')) { m.loading = 'eager';
  const src = m.getAttribute('data-src') || m.getAttribute('data-original-mos') || m.getAttribute('data-lazy-src');
  if (src && !(m.complete && m.naturalWidth > 1)) m.src = src; } })()`;

async function mark(page, text, sweep) {
  return page.evaluate(`(() => { const pieces = (${FIND})(${JSON.stringify(text)}); if (!pieces) return null; const marks = [];
    for (const [n, s, e] of pieces) {
      const r = document.createRange(); r.setStart(n, s); r.setEnd(n, e);
      if (!r.getBoundingClientRect().width) continue;
      const m = document.createElement('mark');
      m.style.cssText = 'color:inherit;padding:0 .12em;border-radius:.18em;background-color:transparent;'
        + 'background-image:linear-gradient(transparent 12%, rgba(34,211,238,.45) 12%, rgba(34,211,238,.45) 92%, transparent 92%);'
        + 'background-repeat:no-repeat;background-size:0% 100%;transition:background-size ${sweep}s ease-out;'
        + 'box-shadow:0 2px 0 0 rgba(8,145,178,.9);-webkit-box-decoration-break:clone;box-decoration-break:clone';
      try { r.surroundContents(m); marks.push(m); } catch (err) { /* a piece that cannot be wrapped stays unmarked */ }
    }
    if (!marks.length) return null;
    requestAnimationFrame(() => requestAnimationFrame(() => { for (const m of marks) m.style.backgroundSize = '100% 100%'; }));
    const r = marks[marks.length - 1].getBoundingClientRect();
    return { x: Math.round(r.right + 6), y: Math.round(r.top + r.height * 0.75) };
  })()`).catch(() => null);
}

// his own tool (own_screen.py records the walk through it with screen-demo): only the window layer is drawn here
export async function frameJob(job) {
  const browser = await chromium.launch({ executablePath: process.env.VP_CHROME || '/usr/bin/google-chrome', chromiumSandbox: true });
  try { fs.mkdirSync(path.dirname(job.frame.out), { recursive: true }); await drawFrame(browser, job.frame); } finally { await browser.close().catch(() => {}); }
}

export async function recordJob(job) {
  if (job.demo) return frameJob(job);
  const url = checkUrl(job.url);
  const sleep = ms => new Promise(r => setTimeout(r, Math.max(0, ms)));
  const proxy = await startGuardProxy();
  const browser = await chromium.launch({ executablePath: process.env.VP_CHROME || '/usr/bin/google-chrome', chromiumSandbox: true, args: chromeArgs, proxy: chromeProxy(proxy) });
  const dir = path.dirname(job.out); fs.mkdirSync(dir, { recursive: true });
  const v = job.view;
  await drawFrame(browser, job.frame);
  const ctx = await browser.newContext({ viewport: { width: v.width, height: v.height }, deviceScaleFactor: 1, locale: 'pl-PL',
    acceptDownloads: false, recordVideo: { dir, size: v.video } });
  const found = [];
  try {
    await ctx.route('**/*', r => allowedRequest(r.request().url()) ? r.continue() : r.abort());
    const t0 = Date.now();
    const page = await ctx.newPage();
    const res = await page.goto(url.href, { waitUntil: 'domcontentloaded', timeout: 45000 });
    if (res && res.status() >= 400) throw new Error(`HTTP ${res.status()}`);
    await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
    // the page at CSS zoom (job.view.zoom): bigger text in the same video pixels
    // on <body>: the cursor hangs on <html>, outside the zoom, so it moves in viewport pixels like the mouse
    await page.evaluate((z) => { document.body.style.zoom = String(z); }, v.zoom || 1).catch((e) => console.error('warn', 'zoom not set, text drawn at 1x:', e.message));
    await sleep(1200);
    await page.evaluate(HIDE).catch(() => 0);
    await page.evaluate(EAGER).catch(() => 0);
    await page.waitForLoadState('networkidle', { timeout: 4000 }).catch(() => {});
    await markFrames(page);
    for (const line of await page.evaluate(COLLAPSE).catch(e => (warn('empty slots were not collapsed')(e), []))) console.error('info', 'collapsed', line);
    await page.evaluate(`setInterval(() => { ${HIDE}; ${COLLAPSE}; }, 1000)`).catch((e) => console.error('warn', 'consent layers not hidden:', e.message));
    await page.evaluate(CURSOR).catch((e) => console.error('warn', 'no cursor:', e.message));
    let mouse = [Math.round(v.width * 0.62), Math.round(v.height * 0.62)];  // not on the menu bar: a hover opens menus
    await page.mouse.move(...mouse);
    await sleep(400);
    const first = await page.evaluate(DRAWN).catch((e) => { warn(`the drawn-band check did not run on ${url}`)(e); return null; });
    const blank = first ? blankBand(first.boxes, first.h) : null;
    const trim = (Date.now() - t0) / 1000;  // the film starts here: the load and the hidden layers are cut off
    const tStart = Date.now();
    const now = () => (Date.now() - tStart) / 1000;
    for (const step of schedule(job.marks, job.dur)) {
      await sleep((step.at - now()) * 1000);
      if (step.kind === 'scroll') {
        if (!(await scrollTo(page, step.text))) console.error('missing', step.text);
        continue;
      }
      const at = await mark(page, step.text, SWEEP_S);
      found.push({ text: step.text, found: Boolean(at), seen: Boolean(at) && await seen(page, step.text) });
      if (!at) { console.error('nomark', step.text); continue; }
      mouse = [Math.min(at.x, v.width - 30), Math.max(20, Math.min(at.y, v.height - 30))];
      await page.mouse.move(mouse[0], mouse[1], { steps: 24 }).catch(() => {});
    }
    // no mark: a slow reading scroll keeps the picture alive; after the last mark the marked fact stays in view
    if (!job.marks.length) {
      while (job.dur - now() > 4) { await page.evaluate(() => window.scrollBy({ top: 90, behavior: 'smooth' })).catch(() => {}); await sleep(4500); }
    }
    await sleep((job.dur + 0.3 - now()) * 1000);
    const video = page.video();
    await ctx.close();
    fs.renameSync(await video.path(), job.out);
    fs.writeFileSync(job.out.replace(/\.webm$/, '.json'), JSON.stringify({ key: job.key, trim: +trim.toFixed(3), url: url.href, blank, marks: found }, null, 1));
  } finally {
    await ctx.close().catch(() => {});
    await browser.close().catch(() => {});
    proxy.close();
  }
}

if (isMain(import.meta.url)) {
  const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  recordJob(job).then(() => process.exit(0), e => { console.error('FAILED', e.message); process.exit(1); });
}
