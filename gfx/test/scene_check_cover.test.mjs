// K132 (Kamil 2026-12-07: "suwaki ... teksty sa zasloniete"): words under something DRAWN over them, measured by the browser's
// hit test (scene_check measureCover), not only by the boxes of the pieces. A bars piece (test/cover_cards.json) under the bars
// CSS of that day (label column 340 px fixed): its long label runs out of the column under its own bar; the box and text
// measures (clashes, textOnText) never saw it: one piece, and the bar has no words
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { chromium } from 'playwright-core';
import { scene } from '../scene_lib.mjs';
import { esc, icon } from '../html_lib.mjs';
import { clashes, drawnOverWords, measureCover, textOnText } from '../scene_check.mjs';

const GFX = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const CARDS = JSON.parse(fs.readFileSync(path.join(GFX, 'test', 'cover_cards.json'), 'utf8'));
// gfx/scene_lib.mjs before 2026-12-10: `.scene .brw{grid-template-columns:340px 1fr 220px}`, here over the rule of today
const OLD_BARS = '.scene .bd:not(.nar) .brw{grid-template-columns:340px 1fr 220px}';

async function covers(sp, css = '') {
  const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
  try {
    const page = await browser.newPage({ viewport: { width: 2560, height: 1440 } });
    await page.goto(new URL('../template.html', import.meta.url).href);
    await page.evaluate(([h, c]) => { document.getElementById('root').innerHTML = h; const s = document.createElement('style'); s.textContent = c; document.head.append(s); }, [scene(sp, esc, icon), css]);
    await page.evaluate(() => document.fonts.ready);
    await page.evaluate(() => { for (const a of document.getAnimations()) a.cancel(); });
    return await page.evaluate(measureCover);
  } finally { await browser.close(); }
}

test('a long label under its own bar: named; the same card with the label column of today: clean', async () => {
  const sp = CARDS.bars_card;
  const bad = drawnOverWords(sp, await covers(sp, OLD_BARS));
  assert.ok(bad.some(b => /in wind1 \(bars\) the words "Latawiec\sna[^"]*" lie under its own i\.brf/.test(b)), bad.join('\n'));
  assert.deepEqual(drawnOverWords(sp, await covers(sp)), []);
});

test('the box measures miss it: one piece, a track without words (why the drawn measure is needed)', () => {
  const sp = CARDS.bars_card;
  assert.deepEqual(clashes(sp, [{ i: 0, x: 80, y: 582, w: 1540, h: 260 }]), []);
  assert.deepEqual(textOnText(sp, [{ i: 0, node: 0, x: 100, y: 700, w: 640, h: 57, s: 'Latawiec na wałach za miastem' }]), []);
});

test('across pieces: a drawing over words while both are on screen is named; a ring, a prop "over" its piece, apart in time are not', () => {
  const sp = { id: 'm', dur: 10, els: [{ k: 'quote', id: 'q', at: 0 }, { k: 'prop', id: 'mapa', at: 0 }, { k: 'ring', id: 'r', on: 'q', at: 1 },
    { k: 'prop', id: 'lupa', over: 'q', at: 0 }, { k: 'prop', id: 'pozniej', at: 6 }, { k: 'quote', id: 'q2', at: 0, gone: 5 }] };
  const c = (i, j, share = 0.5) => ({ i, j, s: 'jest gotowe', what: 'path', share });
  assert.match(drawnOverWords(sp, [c(0, 1)])[0], /the words "jest gotowe" of q \(quote\) lie under mapa \(prop\) \(its path, 50 %/);
  assert.deepEqual(drawnOverWords(sp, [c(0, 2), c(0, 3), c(5, 4), c(0, 1, 0.1)]), []);
});
