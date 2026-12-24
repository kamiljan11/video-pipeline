#!/usr/bin/env node
// Does a page fit the view it will be recorded in? (own_screen.py, Kamil 2026-12-14: "upewnij sie ... ze ci nie ucina polowy
// ekranu przez potencjalnie bledne wyswietlanie"). Opens the page at the recording's layout size and names what the right
// edge cuts: a document wider than the view, or a visible element crossing the edge outside a sideways scroller.
//   node page_fit.mjs <url> <width> <height> [profile dir]   -> JSON {width, scrollWidth, cut: [...]}, exit 0; 2 = could not open
import os from 'node:os';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { isMain } from './cli.mjs';

export function cutInPage() {  // runs in the page
  const W = document.documentElement.clientWidth, H = window.innerHeight;
  const sideways = el => { for (let p = el.parentElement; p; p = p.parentElement) { const o = getComputedStyle(p).overflowX; if ((o === 'auto' || o === 'scroll') && p.scrollWidth > p.clientWidth + 1) return true; } return false; };
  const cut = [];
  for (const el of document.body.querySelectorAll('*')) {
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (r.width < 8 || r.height < 8 || r.bottom <= 0 || r.top >= H || cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) continue;
    if (r.left < W && r.right > W + 1 && !sideways(el)) cut.push(`${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''} reaches ${Math.round(r.right)} px`);
    if (cut.length >= 5) break;
  }
  return { width: W, scrollWidth: document.documentElement.scrollWidth, cut };
}

// the allow-list once more, read by the browser's own URL parser (Python's reads 'https://a\\@b/' as host b, Chrome as a):
// same rules as screen-demo safety.hostAllowed
// one allow entry, by the rule of own_screen.allow_entry_ok: file:/abs/folder that is not the disk or the home folder (or
// above it), localhost, or a host with a dot. An entry that fails is not used: "file:/" or "com" would allow everything
export function allowEntryOk(a) {
  if (typeof a !== 'string') return false;
  if (a.startsWith('file:')) {
    const d = path.normalize(a.slice(5)), home = os.homedir();
    return a.slice(5).startsWith('/') && !a.includes('..') && d !== '/' && !(home === d.replace(/\/+$/, '') || home.startsWith(d.replace(/\/+$/, '') + '/'));
  }
  return a === 'localhost' || /^[a-z0-9-]+(\.[a-z0-9-]+)+$/i.test(a);
}

export function urlAllowed(url, allowAll) {
  const allow = allowAll.filter(allowEntryOk);
  let u; try { u = new URL(url); } catch { return false; }
  if (u.username || u.password) return false;
  if (u.protocol === 'file:') {
    const p = path.normalize(decodeURIComponent(u.pathname));
    return allow.some(a => a.startsWith('file:') && (p === a.slice(5) || p.startsWith(a.slice(5).replace(/\/+$/, '') + '/')));
  }
  if (!['http:', 'https:'].includes(u.protocol)) return false;
  const h = u.hostname.toLowerCase();
  return allow.some(a => !a.startsWith('file:') && (h === a.toLowerCase() || h.endsWith('.' + a.toLowerCase())));
}

const MAX_HOPS = 10;
const LEFT = 'the page left the allow-list for ';
// opens url and holds every address on the way to the list BEFORE it is asked: the browser follows an HTTP redirect by itself
// and a route sees only the first request of such a chain, so each answer is read here without following it, and the next
// address is opened as a page of its own. A frame outside the list stays empty (an embed, a counter); the page itself or a
// window it opens outside the list ends the check. The route sits on the context, so windows the page opens pass it too
async function openAllowed(page, url, allow) {
  let next = null, left = null;
  const EMPTY = { status: 200, contentType: 'text/html', body: '' };  // not an abort: Chrome's error page would race the next goto
  await page.context().route('**/*', async route => {
    const q = route.request();
    if (q.resourceType() !== 'document') return route.continue();
    let frame = null;
    try { frame = q.frame(); } catch { /* a window so new that it has no frame yet */ }
    const top = !frame || !frame.parentFrame();
    if (!urlAllowed(q.url(), allow)) { if (top) left ??= q.url(); return route.fulfill(EMPTY); }
    if (q.url().startsWith('file:')) return route.continue();
    let res;
    try { res = await route.fetch({ maxRedirects: 0 }); } catch { return route.abort('failed'); }
    const to = res.status() >= 300 && res.status() < 400 && res.headers().location;
    if (!to) return route.fulfill({ response: res });
    const at = new URL(to, q.url()).href;
    if (top && !urlAllowed(at, allow)) left ??= at;
    else if (frame === page.mainFrame()) next = at;
    return route.fulfill(EMPTY);  // a frame or a window that redirects stays empty: only the page itself is measured
  });
  for (let hop = 0, at = url; hop <= MAX_HOPS; hop++, at = next) {
    next = null;
    const failed = await page.goto(at, { waitUntil: 'load', timeout: 30000 }).then(() => null, e => e);
    if (!failed) await page.waitForTimeout(800);  // a redirect the page makes after its load (meta refresh, script) is caught too
    const now = page.url();
    if (!/^(about:|chrome-error:)/.test(now) && !urlAllowed(now, allow)) left ??= now;
    if (left) throw new Error(LEFT + left.slice(0, 120));
    if (next) continue;
    if (failed) throw failed;
    return;
  }
  throw new Error(`more than ${MAX_HOPS} redirects`);
}

export async function pageFit(url, width, height, profile, allow) {
  if (!Array.isArray(allow) || !urlAllowed(url, allow)) throw new Error(`the page is outside the allow-list: ${url}`);
  const opts = { executablePath: process.env.VP_CHROME || '/usr/bin/google-chrome', headless: true, chromiumSandbox: true, viewport: { width, height }, serviceWorkers: 'block' };
  const ctx = profile ? await chromium.launchPersistentContext(profile, opts) : null;
  const browser = ctx ? null : await chromium.launch({ executablePath: opts.executablePath, chromiumSandbox: true });
  try {
    const page = ctx ? (ctx.pages()[0] ?? await ctx.newPage()) : await browser.newPage({ viewport: opts.viewport, serviceWorkers: 'block' });
    await openAllowed(page, url, allow);
    return await page.evaluate(cutInPage);
  } finally { await (ctx ?? browser).close(); }
}

if (isMain(import.meta.url)) {
  const args = process.argv.slice(2);
  const opt = (name) => { const i = args.indexOf(name); return i < 0 ? undefined : args.splice(i, 2)[1]; };
  const profile = opt('--profile');
  let allow; try { allow = JSON.parse(opt('--allow') ?? 'null'); } catch { allow = null; }
  const [url, w, h] = args;
  if (!url || !(+w > 0) || !(+h > 0) || !Array.isArray(allow)) {
    console.error('usage: page_fit.mjs <url> <width> <height> --allow \'["host", "file:/abs/folder"]\' [--profile <dir>]'); process.exit(2);
  }
  try { console.log(JSON.stringify(await pageFit(url, +w, +h, profile, allow))); }
  catch (e) { console.error(`page_fit: ${e.message.split('\n')[0]}`); process.exit(2); }
}
