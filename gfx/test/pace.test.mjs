import test from 'node:test';
import assert from 'node:assert/strict';
import { PAGES_MAX, SHOT_TIMEOUTS, behindTimeoutMs, diskWithRoom, pageCount, shot } from '../pace_lib.mjs';

test('pages follow the free cores, 1..PAGES_MAX', () => {
  assert.equal(pageCount(32, 4), PAGES_MAX);   // idle laptop: 7 -> capped at 6
  assert.equal(pageCount(32, 20), 3);
  assert.equal(pageCount(32, 40), 1);          // the night: load ~40 on 32 cores -> 1 page, not 6
  assert.equal(pageCount(4, 0), 1);
});

test('GFX_PAGES overrides, a bad value is refused', () => {
  assert.equal(pageCount(32, 40, '4'), 4);
  assert.throws(() => pageCount(32, 4, '0'), /GFX_PAGES/);
  assert.throws(() => pageCount(32, 4, 'x'), /GFX_PAGES/);
  assert.throws(() => pageCount(32, 4, '500'), /GFX_PAGES/);  // review 2026-11-10: capped at PAGES_CAP
});

const timeout = () => Object.assign(new Error('page.screenshot: Timeout 30000ms exceeded.'), { name: 'TimeoutError' });

test('a screenshot timeout is retried with the next, longer wait', async () => {
  const seen = [], logs = [];
  const page = { screenshot: async o => { seen.push(o.timeout); if (seen.length < 3) throw timeout(); return 'png'; } };
  assert.equal(await shot(page, { path: 'a.png' }, 'c1', m => logs.push(m)), 'png');
  assert.deepEqual(seen, SHOT_TIMEOUTS);
  assert.equal(logs.length, 2);
  assert.match(logs[0], /slow gfx c1/);
});

test('the last timeout and any other error fail with the card id', async () => {
  const always = { screenshot: async () => { throw timeout(); } };
  await assert.rejects(shot(always, {}, 'c2', () => {}, [1, 2]), /c2: screenshot/);
  let n = 0;
  const other = { screenshot: async () => { n++; throw new Error('Target closed'); } };
  await assert.rejects(shot(other, {}, 'c3', () => {}), /c3: screenshot Target closed/);
  assert.equal(n, 1);  // not a timeout -> no retry
});

test('a draft card is half the frame and coarser; a behind card and a full card keep ProRes 4444 at the frame size', async () => {
  const { movArgs } = await import('../pace_lib.mjs');
  const full = movArgs(false, false);
  assert.deepEqual(movArgs(true, true), full);
  assert.ok(!full.includes('-vf'));
  assert.deepEqual(full.slice(-2), ['-qscale:v', '4']);  // ADR-0049: lighter full cards, same final film
  const d = movArgs(true, false);
  assert.deepEqual(d.slice(0, 2), ['-vf', 'scale=iw/2:ih/2:flags=bicubic']);
  assert.deepEqual(d.slice(-2), ['-qscale:v', '12']);
  assert.ok(d.includes('yuva444p10le'));  // the alpha stays
});

test('disk gate: the cards to draw must leave 15 GB free (2026-12-06: the dry long filled ~/Dane)', async () => {
  const { diskCheck, MB_PER_S } = await import('../pace_lib.mjs');
  const GB = 1024 ** 3;
  assert.deepEqual(diskCheck(1604, false, 22 * GB), { need: Math.round(1604 * MB_PER_S.full / 1024 * 10) / 10, free: 22, ok: false });
  assert.equal(diskCheck(1604, true, 22 * GB).ok, false);   // 9.4 GB of drafts on 22 free leaves 12.6 < 15
  assert.equal(diskCheck(1604, true, 40 * GB).ok, true);
  assert.equal(diskCheck(0, false, 15 * GB).ok, true);
  assert.equal(diskCheck(0, false, 1 * GB).ok, true);   // nothing to draw never stops the render
  assert.equal(diskCheck(10, false, 15 * GB).ok, false);
});

test('a card is done for this run: the full render never takes a draft, a draft run takes a full card', async () => {
  const { freshCard, movKey, DRAFT_TAG, cardSeconds } = await import('../pace_lib.mjs');
  const k = 'abc', d = `abc${DRAFT_TAG}`;
  assert.equal(movKey(k, true, false), d);
  assert.equal(movKey(k, true, true), k);      // behind: never a draft
  assert.equal(movKey(k, false, false), k);
  // full run
  assert.equal(freshCard(k, k, false, false), true);
  assert.equal(freshCard(d, k, false, false), false);
  assert.equal(freshCard(null, k, false, false), false);
  assert.equal(freshCard(DRAFT_TAG, null, false, false), false);
  assert.equal(freshCard(null, null, false, false), true);
  // draft run
  assert.equal(freshCard(d, k, true, false), true);
  assert.equal(freshCard(k, k, true, false), true);
  assert.equal(freshCard('old', k, true, false), false);
  assert.equal(freshCard(DRAFT_TAG, null, true, false), true);
  assert.equal(freshCard(DRAFT_TAG, null, true, true), false);
  assert.equal(freshCard(k, k, true, true), true);  // behind card in a draft run: its plain key
  assert.equal(cardSeconds([{ dur: 4 }, { dur: 3, behind: {} }, {}]), 10);
});

test('one browser per two pages, stills in one', async () => {
  const { browsersFor } = await import('../pace_lib.mjs');
  assert.equal(browsersFor(1), 1);
  assert.equal(browsersFor(6), 3);
  assert.equal(browsersFor(10), 5);
  assert.equal(browsersFor(10, true), 1);
});

test('behind.py gets time for its frames, never under 30 min (2026-12-08: 2386 s > the old 1800 s)', () => {
  assert.equal(behindTimeoutMs([{ dur: 5 }]), 1800 * 1000);                          // no behind card: the floor
  assert.equal(behindTimeoutMs([{ dur: 3.6, behind: true }]), 1800 * 1000);            // 108 frames, small
  const long = Array.from({ length: 18 }, () => ({ dur: 3.6, behind: true }));          // ~1944 frames like the long
  assert.equal(behindTimeoutMs(long), Math.ceil(18 * 3.6 * 30 * 2.5) * 1000);
  assert.ok(behindTimeoutMs(long) > 2386 * 1000);
  assert.equal(behindTimeoutMs(long, { BEHIND_TIMEOUT_S: '7200' }), 7200 * 1000);
});

test('the disk gate names a disk where the cards fit', () => {
  const GB = 1024 ** 3;
  const c = [{ dir: '/dane', freeBytes: 21 * GB }, { dir: '/home/x/.cache/vp-gfx', freeBytes: 69 * GB }];
  assert.equal(diskWithRoom(600, false, c).dir, '/home/x/.cache/vp-gfx');   // 600 s full = ~35 GB
  assert.equal(diskWithRoom(60000, false, c), null);
  assert.equal(diskWithRoom(60, false, c).dir, '/dane');
});
