// li_ref.mjs <out dir> <url>...: measure public LinkedIn posts from the guest view (no login, no cookies) as refs with
// proof of reach (Kamil 2026-12-05 "Refs = proven reach": no numbers = not a ref).
// Per post: <out>/<activity id>/post.json {url, id, date (decoded from the activity id), author, followers, reactions,
// comments, text, media, slides} + the media files it shows (image_NN.jpg; a document carousel: slide_NN.jpg when the
// guest view serves its pages). Appends one line per post to <out>/posts.jsonl (re-running a url replaces nothing: a
// new line with the new capture date = the history of the numbers).
// Polite by design: one page at a time, a pause between pages, stops at the first authwall/captcha (LinkedIn says no).
import { chromium } from 'playwright-core';
import fs from 'fs'; import path from 'path';
import { isMain } from './cli.mjs';

const UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36';
const PAUSE_MS = 6000;

// LinkedIn activity ids carry their creation time: the top 41 bits are milliseconds since 1970
export function activityDate(id) {
  const ms = Number(BigInt(id) >> 22n);
  return Number.isFinite(ms) && ms > 1.2e12 ? new Date(ms).toISOString().slice(0, 10) : null;
}

export function activityId(url) {
  const m = String(url).match(/activity[-:](\d{15,22})/) ?? String(url).match(/ugcPost[-:](\d{15,22})/);
  return m ? m[1] : null;
}

// "1,234" / "12K" / "1.2M" / "12 Comments" -> number (null when nothing numeric)
export function count(s) {
  if (s == null) return null;
  const m = String(s).match(/(\d[\d.,]*(?:\s\d{3})*)\s?([KkMm]?)(?![a-zA-Z])/) ?? String(s).match(/(\d[\d.,]*(?:\s\d{3})*)/);  // K/M only as a suffix on its own: "12 more" is 12 (review r3)
  if (!m) return null;
  const mult = { k: 1e3, m: 1e6 }[(m[2] ?? '').toLowerCase()] ?? 1;
  const digits = m[1].replace(/\s/g, '');
  const n = mult > 1 ? parseFloat(digits.replace(',', '.')) : parseInt(digits.replace(/[.,]/g, ''), 10);
  return Number.isFinite(n) ? Math.round(n * mult) : null;
}

// the author's follower count: the guest view prints "<n> followers" right above "<n> Posts" in the author card
export function authorFollowers(lines) {
  const i = lines.findIndex((l, k) => /^[\d,.]+\s+Posts$/.test(l) && /followers$/.test(lines[k - 1] ?? ''));
  return i > 0 ? count(lines[i - 1]) : null;
}

// only LinkedIn pages are opened and only LinkedIn / its media CDN is fetched (a page outside LinkedIn passed by mistake
// must not make the laptop fetch localhost services: review 2026-12-06)
export function allowedUrl(u, hosts = ['linkedin.com', 'licdn.com']) {
  let x;
  try { x = new URL(u); } catch { return false; }
  return x.protocol === 'https:' && hosts.some(h => x.hostname === h || x.hostname.endsWith('.' + h));
}

async function capture(page, url, out) {
  if (!allowedUrl(url, ['linkedin.com'])) throw new Error('not a https LinkedIn post url');
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
  await page.waitForTimeout(3500);
  if (/authwall|checkpoint|login/.test(page.url())) throw new Error(`authwall at ${page.url()}: stop, LinkedIn refuses guests now`);
  const d = await page.evaluate(() => {
    const q = s => document.querySelector(s);
    const card = q('.main-feed-activity-card') ?? q('article') ?? document;
    const t = s => card.querySelector(s)?.innerText?.trim() ?? null;
    const imgs = [...card.querySelectorAll('img')].map(i => i.getAttribute('data-delayed-url') || i.src)
      .filter(s => /^https:\/\/media\.licdn\.com\/dms\/image\/.*\/feedshare-(image|shrink)/.test(s));
    const doc = card.querySelector('iframe[data-native-document-config]');
    const video = card.querySelector('video, [data-test-id*="video"]');
    return {
      title: document.title,
      author: t('[data-tracking-control-name="public_post_feed-actor-name"]') ?? t('.base-main-feed-card__entity-lockup a'),
      text: t('[data-test-id="main-feed-activity-card__commentary"]'),
      reactions: t('[data-test-id="social-actions__reaction-count"]'),
      comments: t('[data-test-id="social-actions__comments"]'),
      imgs: [...new Set(imgs)],
      doc: doc ? doc.getAttribute('data-native-document-config') : null,
      reposts: t('[data-test-id="social-actions__reposts"]'),
      video: !!video,
      lines: document.body.innerText.split('\n').map(s => s.trim()).filter(Boolean),
    };
  });
  const id = activityId(url) ?? activityId(page.url());
  const media = d.doc ? 'document' : d.video ? 'video' : d.imgs.length > 1 ? 'multi-image' : d.imgs.length ? 'image' : 'none';
  const rec = {
    url, id, date: id ? activityDate(id) : null, captured: new Date().toISOString().slice(0, 10),
    author: d.author ?? d.title.split('|')[1]?.replace(/posted on the topic|on LinkedIn/g, '').trim() ?? null,
    followers: authorFollowers(d.lines), reactions: count(d.reactions), comments: count(d.comments), reposts: count(d.reposts),
    text: d.text, media, doc_title: null, slides: [], images: [], fetch_errors: [],
  };
  // one fetch: LinkedIn hosts only; a failure is recorded in post.json (fetch_errors), never dropped in silence
  const get = async u => {
    if (!allowedUrl(u)) { rec.fetch_errors.push(`refused (not LinkedIn): ${String(u).slice(0, 80)}`); return null; }
    const r = await page.request.get(u, { timeout: 30000 }).catch(e => { rec.fetch_errors.push(`${e.message.slice(0, 80)}: ${u.slice(0, 80)}`); return null; });
    if (r && !r.ok()) rec.fetch_errors.push(`HTTP ${r.status()}: ${u.slice(0, 80)}`);
    return r?.ok() ? r : null;
  };
  const dir = path.join(out, String(id ?? Date.now()));
  fs.mkdirSync(dir, { recursive: true });
  for (const [k, src] of d.imgs.entries()) {
    const r = await get(src);
    if (!r) continue;
    const f = `image_${String(k + 1).padStart(2, '0')}.jpg`;
    fs.writeFileSync(path.join(dir, f), await r.body());
    rec.images.push(f);
  }
  if (d.doc) {  // a document carousel: the manifest lists the page images per resolution and a text transcript per page
    try {
      const cfg = JSON.parse(d.doc).doc;
      rec.doc_title = cfg.title ?? null; rec.pages = cfg.totalPageCount ?? null;
      const man = await (await get(cfg.manifestUrl))?.json();
      const res = (man?.perResolutions ?? []).filter(x => x.width <= 1300).sort((a, b) => b.width - a.width)[0];
      const pages = res ? (await (await get(res.imageManifestUrl))?.json())?.pages ?? [] : [];
      const words = man?.transcriptManifestUrl ? (await (await get(man.transcriptManifestUrl))?.json())?.pages ?? [] : [];
      for (const [k, u] of pages.entries()) {
        const r = await get(u); if (!r) continue;
        const f = `slide_${String(k + 1).padStart(2, '0')}.jpg`;
        fs.writeFileSync(path.join(dir, f), await r.body());
        rec.slides.push({ file: f, text: words[k] ?? null, words: words[k] ? words[k].split(/\s+/).filter(Boolean).length : null });
      }
    } catch (e) { rec.doc_error = e.message; }
  }
  fs.writeFileSync(path.join(dir, 'post.json'), JSON.stringify(rec, null, 1));
  fs.appendFileSync(path.join(out, 'posts.jsonl'), JSON.stringify(rec) + '\n');
  return rec;
}

async function main() {
  const [out, ...urls] = process.argv.slice(2);
  if (!out || !urls.length) { console.error('usage: node gfx/li_ref.mjs <out dir> <url>...'); process.exit(2); }
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
  let ok = 0;
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 2200 }, userAgent: UA });
    for (const [i, u] of urls.entries()) {
      if (i) await page.waitForTimeout(PAUSE_MS);
      try {
        const r = await capture(page, u, out);
        ok++;
        if (r.fetch_errors.length) console.error(`li_ref: ${r.id}: ${r.fetch_errors.length} fetch errors (post.json fetch_errors)`);
        console.log(`li_ref: ${r.id} ${r.date} ${r.author} f=${r.followers} r=${r.reactions} c=${r.comments} ${r.media} img=${r.images.length} slides=${r.slides.length}`);
      } catch (e) {
        console.error(`li_ref: ${u}: ${e.message}`);
        if (/authwall/.test(e.message)) break;
      }
    }
  } finally { await browser.close(); }
  console.log(`li_ref: ${ok} of ${urls.length} captured`);
  if (!ok) process.exitCode = 1;  // nothing captured (an authwall at the first url, a dead list): not a success
}

if (isMain(import.meta.url)) await main();
