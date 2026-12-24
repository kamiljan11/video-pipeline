// node --test gfx/test/*.test.mjs   (pure helpers of the source window recorder; the last test opens Chrome)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { chromium } from 'playwright-core';
import { schedule, frameHtml, SCROLL_LEAD, SWEEP_S, COLLAPSE, markFrames, scrollTo, seen } from '../source_rec.mjs';

test('each mark: a scroll before its word, the stroke on the word, never two at once', () => {
  const s = schedule([{ text: 'b', t: 6 }, { text: 'a', t: 3 }], 12);
  assert.deepEqual(s.map(x => [x.kind, x.text]), [['scroll', 'a'], ['mark', 'a'], ['scroll', 'b'], ['mark', 'b']]);
  assert.equal(s[0].at, +(3 - SCROLL_LEAD).toFixed(3));
  assert.equal(s[1].at, 3);
  for (let i = 1; i < s.length; i++) assert.ok(s[i].at >= s[i - 1].at, 'in time order');
});

test('marks close together wait for the previous sweep; a mark past the end is pulled in', () => {
  const s = schedule([{ text: 'a', t: 1 }, { text: 'b', t: 1.2 }, { text: 'c', t: 50 }], 10);
  const marks = s.filter(x => x.kind === 'mark');
  assert.ok(marks[1].at >= marks[0].at + SWEEP_S);
  assert.ok(marks[2].at <= 10);
  assert.ok(s[0].at >= 0);
});

test('the window layer escapes its text and draws the source column', () => {
  const geom = { W: 2560, H: 1440, win: { x: 100, y: 96, w: 1700, h: 1248 }, bar: 56, border: 3,
    content: { x: 103, y: 152, w: 1694, h: 1188 }, side: { x: 1856, y: 136, w: 632 } };
  const html = frameHtml({ geom, label: 'Cena <b>', host: 'claude.com', acc: '#22D3EE', bg: '#06101A' });
  assert.ok(html.includes('Cena &lt;b&gt;'));
  assert.ok(!html.includes('<b>'));
  assert.ok(html.includes('ŹRÓDŁO'));
  assert.ok(html.includes('left:103px;top:152px;width:1694px;height:1188px'));
});

test('the empty band of a view and a fact in view (Kamil 2026-12-14: the TechRadar window, an ad slot over the article)', async () => {
  const { blankBand, inView } = await import('../source_rec.mjs');
  const bar = { top: 0, bottom: 92 }, crumbs = { top: 1225, bottom: 1260 }, title = { top: 1290, bottom: 1400 };
  assert.equal(blankBand([bar, crumbs, title], 1188) > 0.9, true);  // the bar, then nothing: the slot pushed the article out
  assert.equal(blankBand([bar, { top: 110, bottom: 140 }, { top: 170, bottom: 700 }, { top: 720, bottom: 1188 }], 1188), 0.025);
  assert.equal(blankBand([], 1000), 1);
  assert.equal(inView(500, 540, 1188), true);
  assert.equal(inView(1777, 1849, 1188), false);  // the fact under the fold of a page that did not scroll
  assert.equal(inView(20, 60, 1188), false);      // under the site's own bar
});

const CHROME = '/usr/bin/google-chrome';
test('on a real page: an empty slot goes, a frame with something in it stays, the fact comes into view', { skip: !fs.existsSync(CHROME) && 'no Chrome' }, async () => {
  const browser = await chromium.launch({ executablePath: CHROME, chromiumSandbox: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1000, height: 800 } });
    const frame = (id, body, more = '') => `<iframe id="${id}" ${more} width="900" height="300" srcdoc="${body}"></iframe>`;
    await page.setContent(`<body style="margin:0"><p>Invented article</p><div class="ad-slot" style="height:250px;width:900px"></div>
      ${frame('chart', '<p>a chart</p>')}${frame('hole', '')}${frame('banner', '<p>buy</p>', 'class="ad-unit ads"')}
      <div style="height:2000px">long text</div><p id="fact">Price is 20 dollars</p><div style="height:2000px">more text</div></body>`, { waitUntil: 'load' });
    await markFrames(page);
    await page.evaluate(COLLAPSE);
    const shown = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll('.ad-slot,iframe')].map(e => [e.id || 'slot', e.getBoundingClientRect().height > 0])));
    assert.deepEqual(shown, { slot: false, chart: true, hole: false, banner: false });
    assert.equal(await seen(page, 'Price is 20 dollars'), false);
    assert.equal(await scrollTo(page, 'Price is 20 dollars'), true);
    await page.waitForFunction(() => { const y = scrollY; return new Promise(r => setTimeout(() => r(scrollY === y && y > 0), 300)); });
    assert.equal(await seen(page, 'Price is 20 dollars'), true);
    assert.equal(await scrollTo(page, 'words that are not there'), false);
  } finally { await browser.close(); }
});
