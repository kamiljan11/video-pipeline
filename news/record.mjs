// Record one browser video per script segment, Phil-style: live page, visible cursor, scroll and hover.
// usage: node record.mjs script.json audio/ video/   (segment length = WAV length, or estimate when missing)
import { launch } from './browser.mjs';
import fs from 'node:fs';
import path from 'node:path';

import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { looksBlocked } from './blocked.mjs';
import { webUrl, episodeFile, guardContext, segmentId } from './targets.mjs';

const [scriptPath, audioDir, videoDir] = process.argv.slice(2);
const script = JSON.parse(fs.readFileSync(scriptPath, 'utf8'));
script.segments.forEach(s => segmentId(s.id));  // ids become file names below
fs.mkdirSync(videoDir, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));

function segSeconds(seg) {
  const wav = `${audioDir}/${seg.id}.wav`;
  if (fs.existsSync(wav)) {
    return parseFloat(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', wav]).toString());
  }
  return seg.text.split(/\s+/).length / 2.4;  // estimate: 2.4 words per second
}

// when the voice reaches character `pos` of seg.text: from audio/<id>.timeline.json (real sentence starts and ends,
// voice_joins.py timeline) or, without it, the old estimate (share of the text x speech length)
function textTime(seg, pos, speech) {
  const tlPath = `${audioDir}/${seg.id}.timeline.json`;
  if (fs.existsSync(tlPath)) {
    const tl = JSON.parse(fs.readFileSync(tlPath, 'utf8'));
    const s = tl.find(([c0, c1]) => pos >= c0 && pos < c1) || tl.findLast(([c0]) => pos >= c0) || tl[0];
    if (s) { const [c0, c1, t0, t1] = s; return t0 + Math.min(1, Math.max(0, (pos - c0) / Math.max(1, c1 - c0))) * (t1 - t0); }
  }
  return pos / seg.text.length * speech;
}

const CURSOR = `(() => {
  if (document.getElementById('__cur')) return;
  const c = document.createElement('div'); c.id = '__cur';
  c.innerHTML = '<div style="position:absolute;left:-17px;top:-17px;width:40px;height:40px;border-radius:50%;background:rgba(250,204,21,.38);box-shadow:0 0 0 2px rgba(250,204,21,.55)"></div><svg style="position:relative" width="28" height="28" viewBox="0 0 24 24"><path d="M3 2l7 19 2.5-7.5L20 11z" fill="#fff" stroke="#000" stroke-width="1.5"/></svg>';
  Object.assign(c.style, {position:'fixed', left:'0', top:'0', zIndex:2147483647, pointerEvents:'none', transition:'none'});
  document.documentElement.appendChild(c);
  addEventListener('mousemove', e => { c.style.transform = 'translate(' + e.clientX + 'px,' + e.clientY + 'px)'; }, true);
  const s = document.createElement('style');
  s.textContent = 'body [id*=cookie i]:not(main):not(article),body [class*=cookie i]:not(main):not(article),body [id*=consent i]:not(main):not(article),body [class*=consent i]:not(main):not(article),#onetrust-banner-sdk,.fc-consent-root{display:none !important}';  // never html/body: some sites put feature classes like "cookies" on <html>
  document.documentElement.appendChild(s);
})()`;


// Hide consent/cookie overlays without clicking anything (no consent is given).
// Removes fixed/sticky layers whose text looks like a consent prompt, full-screen backdrops,
// and consent iframes; restores page scrolling. Re-run after late-loading CMPs.
const DECLUTTER = `(() => {
  const RX = /consent|cookie|zgod|personal data|dane osobow|prywatno|privacy|wyraża|akceptuj|ciasteczk/i;
  const vw = innerWidth, vh = innerHeight; let n = 0;
  for (const el of document.querySelectorAll('body *')) {
    if (el.id === '__cur' || el.closest('#__cur')) continue;
    const cs = getComputedStyle(el);
    if (cs.position !== 'fixed' && cs.position !== 'sticky') continue;
    const r = el.getBoundingClientRect(); const area = (r.width * r.height) / (vw * vh);
    const txt = (el.innerText || '').slice(0, 2000);
    const isFrame = el.tagName === 'IFRAME' && /consent|cmp|sp_message|privacy|didomi|truste/i.test(el.id + ' ' + el.src);
    if (isFrame || (RX.test(txt) && area > 0.03) || (area > 0.6 && txt.trim().length < 20 && parseFloat(cs.opacity) < 1.01 && el.tagName !== 'VIDEO')) {
      if (area > 0.6 && txt.trim().length >= 20 && !RX.test(txt)) continue;
      el.remove(); n++;
    }
  }
  // known consent tools whose box is absolute, not fixed (TrustArc on opb.org, 2026-12-11 v1 at 16:11): hidden, never answered
  for (const el of document.querySelectorAll('.truste_box_overlay,.truste_overlay,.truste_popframe,#truste-consent-track,[id^="pop-div"],iframe[src*="trustarc"],#onetrust-consent-sdk,#usercentrics-root,.qc-cmp2-container,#CybotCookiebotDialog')) { el.remove(); n++; }
  // "add us as a preferred source on Google" boxes (Fortune, Al Jazeera...): not cookies, but a pop-up over the story
  const PROMO = /on Google for similar|preferred source|Add .{0,40} on Google|Dodaj .{0,40} w Google/i;
  for (const el of [...document.querySelectorAll('body *')]) {
    if (!el.isConnected || el.children.length === 0) continue;
    const txt = (el.innerText || '').trim();
    if (!PROMO.test(txt) || txt.length > 160) continue;
    let box = el;
    while (box.parentElement && box.parentElement !== document.body && (box.parentElement.innerText || '').trim().length < 160) box = box.parentElement;
    box.remove(); n++;
  }
  // cookie dialogs that are not position:fixed themselves (e.g. gov.pl): role=dialog / aria-modal with consent text
  for (const el of document.querySelectorAll('[role=dialog],[role=alertdialog],[aria-modal=true],dialog')) {
    if (RX.test((el.innerText || '').slice(0, 2000))) { el.remove(); n++; }
  }
  // CMPs rendered in a shadow root behind a static host (e.g. #cmpwrapper)
  for (const h of document.querySelectorAll('body *')) {
    if (h.shadowRoot && RX.test(h.shadowRoot.textContent || '') && /cmp|consent|cookie|privacy|gdpr/i.test(h.id + ' ' + h.className + ' ' + h.tagName)) { h.remove(); n++; }
  }
  // empty ad slots (white/grey boxes): ad-named containers, ad iframes, and empty boxes with no text or media
  const ADRX = /(^|[-_ ])(ad|ads|adslot|ad-slot|advert|advertisement|advertising|dfp|gpt-ad|leaderboard|sponsor|promo-slot|reklama)([-_ ]|$)/i;
  const MEDIA = 'img,video,svg,canvas,picture';
  for (const el of document.querySelectorAll('body *')) {
    if (el.id === '__cur' || el.closest('#__cur') || el.closest('[data-keep]')) continue;
    const name = el.id + ' ' + (typeof el.className === 'string' ? el.className : '');
    const empty = (el.innerText || '').trim().length < 3 && !el.querySelector(MEDIA) && !/^(IMG|VIDEO|SVG|CANVAS|PICTURE|svg)$/.test(el.tagName);
    const r = el.getBoundingClientRect();
    const adFrame = el.tagName === 'IFRAME' && /doubleclick|googlesyndication|adservice|amazon-adsystem|taboola|outbrain|adnxs|criteo|google_ads/i.test(el.id + ' ' + el.src + ' ' + el.name);
    if (adFrame || (ADRX.test(name) && (el.innerText || '').trim().length < 40) || (empty && r.height > 40 && r.width > 200)) {
      el.style.setProperty('display', 'none', 'important'); n++;
    }
  }
  // remaining ads: all iframes, and image links that point to another site (banner ads in side columns)
  for (const f of document.querySelectorAll('iframe')) { if (getComputedStyle(f).display !== 'none') { f.style.setProperty('display', 'none', 'important'); n++; } }
  const host = location.hostname.replace(/^www\./, '');
  for (const a of document.querySelectorAll('a[href^="http"]')) {
    let h = ''; try { h = new URL(a.href).hostname.replace(/^www\./, ''); } catch { h = ''; /* unparsable href: not an outside ad link */ }
    if (h && !h.endsWith(host) && !host.endsWith(h) && a.querySelector('img') && (a.innerText || '').trim().length < 30) {
      const im = a.querySelector('img').getBoundingClientRect();
      if (im.width > 120 && im.height > 80) { a.style.setProperty('display', 'none', 'important'); n++; }
    }
  }
  // floating promo popups / sticky players detached from the top edge (headers sit at top=0)
  for (const el of document.querySelectorAll('body *')) {
    if (el.id === '__cur' || el.closest('#__cur')) continue;
    const cs = getComputedStyle(el); if (cs.position !== 'fixed') continue;
    const r = el.getBoundingClientRect(); const area = (r.width * r.height) / (vw * vh);
    if (r.top > 80 && area > 0.01 && area < 0.5) { el.style.setProperty('display', 'none', 'important'); n++; }
  }
  for (const f of document.querySelectorAll('iframe')) if (/consent|cmp|sp_message|didomi|privacy-mgmt/i.test(f.id + ' ' + f.src)) { f.remove(); n++; }
  for (const e of [document.documentElement, document.body]) if (e) { e.style.setProperty('overflow', 'auto', 'important'); e.style.setProperty('position', 'static', 'important'); }
  document.body && document.body.classList.remove('fc-no-scroll', 'qc-cmp-ui-showing', 'sp-message-open');
  return n;
})()`;

// On-screen overlay: category tag (top-right) and a Polish lower-third that rotates through the card facts,
// so the screen changes every few seconds and works without sound / translates English pages.
function overlayJs(seg, seconds, showFacts, startMs) {
  // Bottom news ticker: the segment's facts scroll right-to-left for the whole segment (loops seamlessly);
  // the category label (PIENIĄDZE, POLSKA, ...) is the fixed box on its left. Works without sound.
  const facts = showFacts && seg.card ? seg.card.facts : [];
  const tag = seg.tag || 'NEWS';
  return `(() => {
    if (document.getElementById('__ov') || !${JSON.stringify(facts.length)}) return;
    const facts = ${JSON.stringify(facts)}, tag = ${JSON.stringify(tag)};
    // the ticker lives in a shadow root: the page's own CSS (e.g. 9to5google styles for span/i) cannot move its text
    const root = document.createElement('div'); root.id = '__ov';
    root.style.cssText = 'position:fixed;left:0;right:0;bottom:0;height:58px;z-index:2147483646;pointer-events:none;margin:0;padding:0;border:0;transform:none';
    const sh = root.attachShadow({ mode: 'open' });
    sh.innerHTML = '<style>:host{all:initial}*{all:revert;box-sizing:border-box;margin:0}.bar{position:absolute;inset:0;display:flex;font-family:Montserrat,Poppins,Arial,sans-serif;box-shadow:0 -6px 24px rgba(0,0,0,.35)}'
      + '.lab{flex:none;background:#22D3EE;color:#06101A;font-weight:800;font-size:19px;letter-spacing:.14em;padding:0 22px;display:flex;align-items:center;z-index:2}'
      + '.win{flex:1;overflow:hidden;background:rgba(6,16,26,.96);border-top:2px solid #22D3EE;display:flex;align-items:center}'
      + '.run{display:inline-flex;align-items:center;white-space:nowrap;will-change:transform;color:#FAFAF8;font-weight:700;font-size:24px;line-height:1}'
      + '.run span{display:inline-block;padding:0 28px;position:static;transform:none}.run i{display:inline-block;color:#22D3EE;font-style:normal;position:static;transform:none}</style>'
      + '<div class="bar"><div class="lab"></div><div class="win"><div class="run"></div></div></div>';
    sh.querySelector('.lab').textContent = tag;
    const run = sh.querySelector('.run');
    const one = facts.map(f => '<span>' + f.replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</span><i>◆</i>').join('');
    run.innerHTML = one + one + one + one;
    document.documentElement.appendChild(root);
    // text drives in from the right edge (no half-sentence at the cut), then loops; continues where it was
    // after a mid-segment page switch (startMs = when this segment's ticker first started)
    const loop = run.scrollWidth / 4, speed = 110;  // px per second
    const W = sh.querySelector('.win').clientWidth, intro = W / speed * 1000;
    const e = Date.now() - ${JSON.stringify(startMs)};
    const startLoop = (delay) => run.animate([{ transform: 'translateX(0)' }, { transform: 'translateX(-' + loop + 'px)' }],
                { duration: loop / speed * 1000, iterations: Infinity, delay });
    if (e < intro) {
      run.animate([{ transform: 'translateX(' + W + 'px)' }, { transform: 'translateX(0)' }], { duration: intro, delay: -e, fill: 'backwards' });
      startLoop(intro - e);
    } else startLoop(-(e - intro));
  })()`;
}

function plateHtml(p) {
  // end plate: the intro palette in light tones (Kamil 2026-12-11: "podobny jak początkowy, ale w bielszych odcieniach").
  // The glow keeps moving so the screencast keeps writing frames: a still page gave 1 s of video for a 26 s plate (v1 end
  // went blank).
  return `<!doctype html><html lang="pl"><meta charset="utf-8"><style>
  @keyframes drift{0%{transform:translate(-8%,-6%) scale(1)}50%{transform:translate(8%,6%) scale(1.15)}100%{transform:translate(-8%,-6%) scale(1)}}
  @keyframes pulse{0%,100%{box-shadow:0 0 10px #22D3EE}50%{box-shadow:0 0 22px #22D3EE}}
  .glow{position:absolute;width:70vw;height:70vh;left:15vw;top:12vh;border-radius:50%;background:radial-gradient(closest-side,rgba(34,211,238,.28),rgba(34,211,238,0));animation:drift 9s ease-in-out infinite}
  </style><body style="margin:0;height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;background:linear-gradient(160deg,#FFFFFF 0%,#EEF9FC 55%,#DDF3F8 100%);font-family:Poppins,Montserrat,sans-serif;color:#06101A;overflow:hidden;position:relative">
  <div class="glow"></div>
  <div style="position:absolute;top:34px;left:40px;font-weight:800;letter-spacing:.18em;font-size:20px;color:#06101A"><span style="display:inline-block;width:12px;height:12px;background:#22D3EE;border-radius:3px;margin-right:12px;animation:pulse 2.4s ease-in-out infinite"></span>KAMIL JAN</div>
  <div style="position:relative;font-size:22px;letter-spacing:.32em;color:#0891B2;font-weight:700;margin-bottom:22px">NOWOŚCI ZE ŚWIATA AI</div>
  <div style="position:relative;font-size:76px;font-weight:800;text-align:center;line-height:1.1">${esc(p.title)}</div>
  <div style="position:relative;margin-top:40px;font-size:30px;font-weight:600;padding:18px 34px;border:2px solid #22D3EE;border-radius:14px;color:#06101A;background:rgba(255,255,255,.75)">${esc(p.line)}</div>
  </body></html>`;
}

const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function cardHtml(seg) {
  const c = seg.card;
  return `<!doctype html><html lang="pl"><meta charset="utf-8"><body style="margin:0;background:#f6f1ea;font-family:DejaVu Sans,sans-serif;color:#24160f">
  <div style="max-width:1100px;margin:90px auto;background:#fff;border-radius:18px;padding:56px 64px;box-shadow:0 10px 40px #0002">
  <div style="font-size:22px;color:#8a5532">${esc(c.source)} · ${esc(c.date)}</div>
  <h1 style="font-size:52px;margin:18px 0 34px">${esc(c.title)}</h1>
  <ul style="font-size:30px;line-height:1.5;padding-left:28px">${c.facts.map(f => `<li style="margin:10px 0">${esc(f)}</li>`).join('')}</ul>
  ${seg.card_only ? '' : `<div style="font-size:18px;color:#7a6a5e;margin-top:30px">Źródło: ${esc(seg.url)}</div>`}</div></body></html>`;
}

// Highlight the exact words the narration is about (marker-pen style, stays on the page).
// Finds the text in a text node, so it marks the words, not the whole paragraph.
async function markText(page, text) {
  return page.evaluate((needle) => {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node, idx = -1;
    while ((node = walker.nextNode())) {
      idx = node.data.indexOf(needle);
      if (idx >= 0 && node.parentElement && node.parentElement.offsetParent !== null) break;
    }
    // highlighter: the words get a cyan marker stroke that sweeps in from the left and stays
    const newMark = () => {
      const mark = document.createElement('mark');
      mark.style.cssText = 'color:inherit;padding:0 .12em;border-radius:.18em;background-color:transparent;'
        + 'background-image:linear-gradient(transparent 12%, rgba(34,211,238,.42) 12%, rgba(34,211,238,.42) 92%, transparent 92%);'
        + 'background-repeat:no-repeat;background-size:0% 100%;transition:background-size .8s ease-out;'
        + '-webkit-box-decoration-break:clone;box-decoration-break:clone';
      return mark;
    };
    const wrap = (pieces) => {  // pieces: [textNode, start, end] in reading order -> one mark each
      const marks = [];
      for (const [n, s, e] of pieces) {
        const r = document.createRange();
        r.setStart(n, s); r.setEnd(n, e);
        if (!r.getBoundingClientRect().width) continue;
        const m = newMark();
        try { r.surroundContents(m); marks.push(m); } catch (err) { /* a piece that cannot be wrapped stays unmarked */ }
      }
      if (!marks.length) return false;
      requestAnimationFrame(() => requestAnimationFrame(() => { for (const m of marks) m.style.backgroundSize = '100% 100%'; }));
      const last = marks[marks.length - 1].getBoundingClientRect();
      return { x: Math.round(last.right + 6), y: Math.round(last.top + last.height * 0.75) };
    };
    if (node && idx >= 0) return wrap([[node, idx, idx + needle.length]]);
    // the phrase is split across elements (e.g. "Everyday help:" + "4 Hydrogen"): match it over the visible text nodes,
    // whitespace ignored, and mark every piece (2026-12-11: 7 nomarks on Gemini, Kalifornia, oszustwa, HR pages)
    const want = needle.replace(/\s+/g, '');
    const chars = [];  // [textNode, offset] of every non-space character in document order
    const all = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let t;
    while ((t = all.nextNode())) {
      if (!t.parentElement || t.parentElement.offsetParent === null) continue;
      for (let i = 0; i < t.data.length; i++) if (!/\s/.test(t.data[i])) chars.push([t, i]);
    }
    const flat = chars.map(([n, i]) => n.data[i]).join('');
    const at = flat.indexOf(want);
    if (at < 0) return false;
    const pieces = [];
    for (let k = at; k < at + want.length; k++) {
      const [n, i] = chars[k];
      const p = pieces[pieces.length - 1];
      if (p && p[0] === n) p[2] = i + 1; else pieces.push([n, i, i + 1]);
    }
    return wrap(pieces);
  }, text).catch(() => false);
}

async function findText(page, text) {
  const loc = page.getByText(text, { exact: false }).first();
  try { await loc.waitFor({ state: 'attached', timeout: 4000 }); return loc; } catch { return null; }
}

const browser = await launch();
// ONLY=id1,id2 re-records just those segments and keeps the rest of meta.json
const only = process.env.ONLY ? new Set(process.env.ONLY.split(',')) : null;
const changedOnly = process.env.CHANGED === '1';
const DRIFT_PX = 70, DRIFT_EVERY_MS = 6000;  // reading drift in long gaps (G6 item 2)
const RECORDER = fs.readFileSync(new URL(import.meta.url), 'utf8');
const metaPath = `${videoDir}/meta.json`;
function saveMeta() {  // temp file + rename: build.sh never reads half a file
  fs.writeFileSync(metaPath + '.tmp', JSON.stringify(meta, null, 1));
  fs.renameSync(metaPath + '.tmp', metaPath);
}
const meta = (only || changedOnly) && fs.existsSync(metaPath) ? JSON.parse(fs.readFileSync(metaPath, 'utf8')) : {};
for (const seg of script.segments.filter(s => !only || only.has(s.id))) {
  const total = segSeconds(seg) + (seg.id.endsWith('koniec') ? 20 : 0.6);
  const { text: _t, ...look } = seg;  // everything that shapes the picture (+ hold marks depend on text)
  const vhash = crypto.createHash('sha1').update(JSON.stringify([look, seg.hold ? seg.text : '', total.toFixed(1)]) + RECORDER
    + (seg.hold ? fs.readFileSync(seg.hold.file, 'utf8') : '')
    + (fs.existsSync(`${audioDir}/${seg.id}.timeline.json`) ? fs.readFileSync(`${audioDir}/${seg.id}.timeline.json`, 'utf8') : '')).digest('hex').slice(0, 12);
  if (changedOnly && meta[seg.id] && meta[seg.id].vhash === vhash && fs.existsSync(`${videoDir}/${seg.id}.webm`)) continue;
  const ctx = await browser.newContext({
    serviceWorkers: 'block',  // a service worker's requests would bypass the host guard
    viewport: { width: 1536, height: 864 }, locale: 'pl-PL',
    recordVideo: { dir: videoDir, size: { width: 1536, height: 864 } },
  });
  await ctx.route(/doubleclick\.net|googlesyndication\.com|adservice\.google|amazon-adsystem\.com|taboola\.com|outbrain\.com|adnxs\.com|criteo\.(com|net)|pubmatic\.com|rubiconproject\.com/, route => route.abort()).catch(() => {});
  await guardContext(ctx);
  const t0 = Date.now();
  const page = await ctx.newPage();
  let blocked = false;
  let liveCues = null;  // live intro: [[cue, seconds into the voice], ...], started at tStart (the first frame kept)
  if (seg.hold && seg.hold.cues) {
    // seg.hold = {file, cues: [[cueName, phrase], ...]}: the page shows nothing until the voice reaches each phrase
    blocked = true;
    await page.goto(episodeFile(seg.hold.file));
    liveCues = seg.hold.cues.map(([name, phrase]) => {
      const pos = seg.text.indexOf(phrase);
      if (pos < 0) console.error('nocue', seg.id, name, phrase);
      return [name, pos < 0 ? 0 : Math.max(0, textTime(seg, pos, total - 0.6) - 0.12)];
    });
  } else if (seg.hold) {
    // seg.hold = {file, marks: [[chipIndex, firstWord], ...]}: a chip lights up when the voice reaches its word
    blocked = true;
    await page.goto(episodeFile(seg.hold.file));
    const w = seg.text.split(/\s+/);
    const at = seg.hold.marks.map(([chip, word]) => [chip, Math.max(0, w.findIndex(x => x.startsWith(word))) / w.length * (total - 0.6)]);
    await page.evaluate(([marks]) => {
      const st = document.createElement('style');
      st.textContent = 'html{zoom:.8}*{animation:none!important}.title span,.chip,.kicker,.month,.brand{opacity:1!important;transform:none!important}'
        + '.out,.scan,.tag,.src{display:none!important}.grid{opacity:.35!important;transform:perspective(900px) rotateX(58deg) translateY(120px)!important}'
        + '.chip{transition:all .35s}.chip.on{background:#22D3EE!important;color:#06101A!important;transform:scale(1.08)!important;box-shadow:0 0 34px rgba(34,211,238,.55)}'
        + '.chip.on b{color:#06101A!important}.chip.dim{opacity:.45!important}';
      document.head.appendChild(st);
      const chips = [...document.querySelectorAll('.chip')];
      for (const [k, t] of marks) setTimeout(() => chips.forEach((c, i) => { c.classList.toggle('on', i === k); c.classList.toggle('dim', k >= 0 && i !== k); }), t * 1000);
    }, [at]).catch(e => console.error('hold', seg.id, e.message));
  } else if (seg.plate) {
    // brand end plate in the kamiljan colours (no page, no list): one title + one line
    blocked = true;
    await page.setContent(plateHtml(seg.plate));
  } else {
    await page.goto(webUrl(seg.url), { waitUntil: 'domcontentloaded', timeout: 45000 }).catch(e => console.error('goto', seg.id, e.message));
    await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
  }
  const pageText = () => page.evaluate(() => [document.title, document.body ? document.body.innerText.slice(0, 6000) : '']).catch(() => ['', '']);
  let [title, bodyText] = (seg.plate || seg.hold) ? ['', ''] : await pageText();
  if (!seg.plate && !seg.hold && !seg.card_only && looksBlocked(title, bodyText)) {
    // walls are often momentary (v1: The Record, Spidersweb, Cuatrecasas walled, a minute later fine): one more try
    console.error('WALL', seg.id, '-> retry');
    await page.waitForTimeout(5000);
    await page.goto(webUrl(seg.url), { waitUntil: 'domcontentloaded', timeout: 45000 }).catch(e => console.error('goto', seg.id, e.message));
    await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
    [title, bodyText] = await pageText();
  }
  if (!seg.plate && !seg.hold && (seg.card_only || looksBlocked(title, bodyText) || (seg.card && bodyText.trim().length < 200))) {
    blocked = true;
    console.error(seg.card_only ? 'CARD' : 'BLOCKED', seg.id, '-> card');
    if (seg.card) {
      await page.setContent(cardHtml(seg));
      await page.evaluate(([secs]) => {
        const card = document.querySelector('body > div'); const lis = [...document.querySelectorAll('li')];
        card.style.transition = `transform ${secs}s linear`; card.style.transformOrigin = '50% 40%';
        requestAnimationFrame(() => { card.style.transform = 'scale(1.07)'; });
        lis.forEach(li => { li.style.transition = 'all .5s'; li.style.opacity = '.35'; li.style.borderRadius = '8px'; li.style.padding = '4px 10px'; });
        const step = Math.max(4, (secs - 2) / Math.max(1, lis.length)); let i = 0;
        const next = () => { lis.forEach((l, k) => { l.style.opacity = k <= i ? '1' : '.35'; l.style.background = k === i ? '#e6f9fd' : 'transparent'; l.style.boxShadow = k === i ? 'inset 6px 0 0 #0891B2' : 'none'; }); i = Math.min(i + 1, lis.length - 1); };
        next(); setInterval(next, step * 1000);
      }, [total]).catch(() => {});
    }
  }
  const tickStart = Date.now();
  const prep = async () => {
    if (!blocked) {
      await sleep(1500);
      const removed = await page.evaluate(DECLUTTER).catch(() => 0);
      await sleep(800);
      const removed2 = await page.evaluate(DECLUTTER).catch(() => 0);
      if (removed + removed2) console.error('declutter', seg.id, removed + removed2);
      // late consent prompts: keep sweeping during the whole recording
      await page.evaluate(`setInterval(() => ${DECLUTTER}, 1000)`).catch(() => {});
    }
    if (!seg.plate && !seg.hold) await page.evaluate(CURSOR).catch(() => {});
    // G2 reads record.err for 'missing': a segment without its card overlay must not pass the gates
    await page.evaluate(overlayJs(seg, total, !blocked, tickStart)).catch(e => console.error('missing overlay', seg.id, e.message));
  };
  await prep();
  await page.mouse.move(760, 420);
  const ready = (Date.now() - t0) / 1000;
  const tStart = Date.now();
  if (liveCues) await page.evaluate((cues) => { for (const [n, t] of cues) setTimeout(() => window.cue(n), t * 1000); }, liveCues)
    .catch(e => console.error('cues', seg.id, e.message));
  const actions = blocked ? (seg.card ? seg.card.facts.map(f => ({ hover_text: f.slice(0, 25) })).flatMap(a => [a, { wait: 2 }]) : []) : (seg.actions || []);
  const speech = total - (seg.id.endsWith('koniec') ? 20 : 0.6);
  // G6 (v2 2026-12-11): no long stretch of one frame. In a long gap the page drifts down slowly, like a reader,
  // but only as far as keeps the last marked fact on screen (the 'like Phil' look stays).
  let budget = 300, mouse = [760, 420];
  const drift = async (sec) => {
    const end = Date.now() + sec * 1000;
    while (!blocked && end - Date.now() > 7000 && budget >= DRIFT_PX) {
      await page.evaluate((px) => window.scrollBy({ top: px, behavior: 'smooth' }), DRIFT_PX).catch(() => {});
      mouse = [mouse[0], Math.max(20, mouse[1] - DRIFT_PX)];
      await page.mouse.move(mouse[0], mouse[1], { steps: 20 }).catch(() => {});
      budget -= DRIFT_PX;
      await sleep(DRIFT_EVERY_MS);
    }
    const rest = end - Date.now();
    if (rest > 0) await sleep(rest);
  };
  for (const a of actions) {
    if (a.at) {
      const pos = seg.text.indexOf(a.at);
      if (pos < 0) console.error('noat', seg.id, a.at);
      else {
        const due = textTime(seg, pos, speech) - 1.6 - (Date.now() - tStart) / 1000;  // scroll + settle take ~1.5 s
        if (due > 0) await drift(due);
      }
    }
    if (a.goto && !blocked) {
      await page.goto(webUrl(a.goto), { waitUntil: 'domcontentloaded', timeout: 30000 }).catch(e => console.error('goto', seg.id, e.message));
      // sweep consent layers at once: a CMP can draw before networkidle and prep() (v2 15b: TrustArc on opb.org for ~2 s)
      await page.evaluate(`setInterval(() => ${DECLUTTER}, 250)`).catch(() => {});
      await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
      const [gt, bt] = await pageText();
      if (looksBlocked(gt, bt)) console.error('BLOCKED-goto', seg.id, a.goto);
      await prep();
      await page.mouse.move(760, 420, { steps: 12 }).catch(() => {});
    }
    if (a.wait) await sleep(a.wait * 1000);
    if (a.scroll_text) {
      const loc = await findText(page, a.scroll_text);
      if (loc) await loc.evaluate(el => el.scrollIntoView({ behavior: 'smooth', block: 'center' })).catch(() => {});
      else console.error('missing', seg.id, a.scroll_text);
      await sleep(1500);
      if (loc && !blocked && a.mark !== false) {
        const at = await markText(page, a.scroll_text);
        if (!at) console.error('nomark', seg.id, a.scroll_text);
        else {
          mouse = [Math.min(at.x, 1500), Math.max(20, Math.min(at.y, 780))];
          await page.mouse.move(mouse[0], mouse[1], { steps: 24 }).catch(() => {});
          budget = Math.max(0, at.y - 160);  // the mark may rise to 160 px from the top, not past it
        }
      }
    }
    if (a.hover_text) {
      const loc = await findText(page, a.hover_text);
      const box = loc ? await loc.boundingBox().catch(() => null) : null;
      if (box) await page.mouse.move(box.x + Math.min(box.width / 2, 120), box.y + box.height / 2, { steps: 30 });
      else console.error('missing', seg.id, a.hover_text);
      await sleep(1200);
    }
    if ((Date.now() - tStart) / 1000 > total - 1) break;
  }
  // keep the picture moving: slow reading scroll until the segment ends (live pages only)
  // (not when the segment has narration-synced highlights: the last marked fact stays in view, like Phil)
  const synced = actions.some(a => a.at);
  while (!blocked && !synced && total - (Date.now() - tStart) / 1000 > 6) {
    await page.evaluate(() => window.scrollBy({ top: 110, behavior: 'smooth' })).catch(() => {});
    await sleep(5500);
  }
  if (synced) await drift(total - 1.6 - (Date.now() - tStart) / 1000);
  const toFade = total - 1.6 - (Date.now() - tStart) / 1000;
  if (toFade > 0) await sleep(toFade * 1000);
  await page.evaluate(() => { const h = document.getElementById('__ov'); const r = h && h.shadowRoot && h.shadowRoot.querySelector('.run'); if (r) { r.style.transition = 'opacity 1.1s ease'; r.style.opacity = '0'; } }).catch(() => {});
  const left = total - (Date.now() - tStart) / 1000;
  if (left > 0) await sleep(left * 1000);
  const video = page.video();
  await ctx.close();
  const target = `${videoDir}/${seg.id}.webm`;
  fs.renameSync(await video.path(), target);
  meta[seg.id] = { trim: ready, seconds: total, blocked, vhash, ...(liveCues ? { cues: liveCues } : {}) };
  saveMeta();  // after every segment: a crash in segment N keeps the meta of 1..N-1 (their videos are on disk)
  console.log('REC', seg.id, 'trim', ready.toFixed(1), 'len', total.toFixed(1));
}
await browser.close();
saveMeta();
