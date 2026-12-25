// node --test gfx/test/news.test.mjs   (a news page and the bar along the top of a news short)
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkScene, scene, sceneSafe, NEWS_SAFE } from '../scene_lib.mjs';
import { check, layout, pages, ENTER_X, GAP } from '../news_frame.mjs';

const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
const icon = n => `<svg data-i="${n}"></svg>`;
const card = (more = {}) => ({ id: 'n', type: 'scene', dur: 4, canvas: 'v', layout: 'split_full', look: 'paper', motion: 'tokens',
  els: [{ k: 'big', id: 'b', x: 0, y: 0, w: 1000, t: 'most *zamknięty* do maja', size: 100, at: 0 }], ...more });

test('a news page draws the marker and its own class; any other page keeps the big word as before', () => {
  const news = scene(card({ news: true }), esc, icon), plain = scene(card(), esc, icon);
  assert.match(news, /class="scene[^"]* paper[^"]* news"/);
  assert.match(news, /<span class="bgm">zamknięty<\/span>/);
  assert.match(news, /data-t=""/);
  assert.doesNotMatch(plain, /bgm|data-t=|\.scene\.news\b/);
  assert.match(plain, /most \*zamknięty\* do maja/);  // stars are not touched outside the news page
});

test('a news page is flat split_full paper that starts under the news bar', () => {
  assert.deepEqual(checkScene(card({ news: true })), []);
  assert.deepEqual(sceneSafe(card({ news: true })), { x: 60, w: 960, ...NEWS_SAFE });
  assert.equal(sceneSafe(card()).y, 130);
  for (const [more, want] of [[{ news: true, bg: 'flow' }, /flat paper/], [{ news: true, layout: 'full' }, /split_full/],
    [{ news: true, safe_h: 600 }, /safe_h/], [{ news: 'yes' }, /"news" = true/], [{ news: true, look: undefined }, /"look": "paper"/]])
    assert.ok(checkScene(card(more)).some(b => want.test(b)), JSON.stringify(more));
});

test('the bar names its fields; the ticker brings each source in at the right edge at its time, never on the one before', () => {
  const f = { name: 'Wieści znad rzeki', date: '26.12.2026', label: 'MOSTY', speed: 120, intro_s: 3,
    items: [{ t: 3, text: 'Źródło: Kurier Testowy' }, { t: 4, text: 'Źródło: Daily Example' }, { t: 30, text: 'Źródło: Gazeta Próbna' }], facts: ['412 m długości'] };
  assert.deepEqual(check(f), []);
  for (const more of [{ date: '' }, { speed: 0 }, { intro_s: 9 }, { items: [] }, { items: [{ t: 5, text: 'a' }, { t: 4, text: 'b' }] }, { facts: [1] }])
    assert.equal(check({ ...f, ...more }).length, 1, JSON.stringify(more));
  const lay = layout(f, 140, s => s.length * 18, 20), src = lay.items.filter(x => x.kind === 'source');
  const screen = (x, t) => x.p + 140 - f.speed * (t - f.intro_s);  // assemble: overlay x = x0 - speed * (t - t0)
  assert.equal(Math.round(screen(src[0], 3)), ENTER_X);  // the first source comes in at the right edge when the intro ends
  assert.ok(src[1].p >= src[0].p + src[0].w + GAP * 2 + 20);  // the second waits for the first: no overlap
  assert.equal(Math.round(screen(src[2], 30)), ENTER_X);  // a late source comes in on time ...
  assert.ok(lay.items.some(x => x.kind === 'fact' && x.p > src[1].p && x.p < src[2].p));  // ... and the gap before it takes a fact
  assert.equal(lay.items[0].kind, 'fact'); assert.equal(lay.items[0].p, GAP);  // the strip starts with a fact: no empty band after the intro
  for (let i = 1; i < lay.items.length; i++) assert.ok(lay.items[i].p >= lay.items[i - 1].p + lay.items[i - 1].w + GAP, `item ${i} overlaps`);
  const tail = layout({ ...f, end: 60 }, 140, s => s.length * 18, 20), lastFact = tail.items.at(-1);
  assert.equal(lastFact.kind, 'fact');  // facts keep the bar running after the last source ...
  assert.ok(lastFact.p + 140 - f.speed * (60 - f.intro_s) >= ENTER_X - lastFact.w);  // ... up to the film's end
  assert.equal(check({ ...f, end: -1 }).length, 1);
  const h = pages(f, { ...lay, diamond_w: 20 });
  assert.match(h.intro, /Wieści znad rzeki<\/span><span class="d">26\.12\.2026/);
  assert.match(h.label, />MOSTY</);
  assert.match(h.strip, /◆/);
});
