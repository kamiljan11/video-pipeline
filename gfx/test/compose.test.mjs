// the drawing area of a 9:16 card as ONE composition (Kamil 2026-12-24: "duzo niewykorzystanej przestrzeni, elementy jak by
// osierocone"): the gate's measures on hand-made boxes, and whole cards (test/compose_cards.json, a real short's layouts with
// invented words) through the compose_check CLI: as they were rendered they fail, laid out by composeLayout they pass; a
// centred card passes as it is
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { spawnSync } from 'child_process';
import { fileURLToPath } from 'url';
import { buildFrom, composeOn, composeProblems, emptyRect, frameMetrics, moments } from '../compose_lib.mjs';
import { limits } from '../limits.mjs';
import { frameStops } from '../scene_lib.mjs';

const GFX = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const CARDS = JSON.parse(fs.readFileSync(path.join(GFX, 'test', 'compose_cards.json'), 'utf8'));
const L = limits().drawing;
const SAFE = { x: 60, y: 130, w: 960, h: 760 };  // split_full's free area above the face (sceneSafe)
const box = (i, k, x0, y0, x1, y1) => ({ i, k, x0, y0, x1, y1 });

function check(specs, ...flags) { return checkWith({}, specs, ...flags); }
function checkWith(env, specs, ...flags) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'compose-')), f = path.join(d, 'specs.json');
  try {
    fs.writeFileSync(f, JSON.stringify(specs));
    const r = spawnSync('node', [path.join(GFX, 'compose_check.mjs'), f, ...flags], { encoding: 'utf8', timeout: 180000, env: { ...process.env, ...env } });
    return { code: r.status, out: r.stdout + r.stderr };
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
}

test('a piece alone in its row off the middle is an orphan; centred it is not; a title flush with a full-width form is not', () => {
  const left = frameMetrics([box(0, 'prop', 60, 150, 460, 550), box(1, 'bars', 60, 600, 1020, 850)], SAFE);
  assert.equal(left.orphans.length, 1);
  assert.ok(Math.abs(left.orphans[0].off) > L.alone_off_max);
  const mid = frameMetrics([box(0, 'prop', 340, 150, 740, 550), box(1, 'bars', 60, 600, 1020, 850)], SAFE);
  assert.deepEqual(mid.orphans, []);
  const title = frameMetrics([box(0, 'big', 60, 150, 400, 260), box(1, 'table', 60, 300, 1000, 800)], SAFE);
  assert.deepEqual(title.orphans, [], 'a words-only piece flush with the table under it belongs to the table');
  const picture = frameMetrics([box(0, 'prop', 60, 150, 400, 400), box(1, 'table', 60, 450, 1000, 850)], SAFE);
  assert.equal(picture.orphans.length, 1, 'a picture flush with the edge is still alone off the middle');
});

test('centre of mass, width of a row and the largest empty rectangle', () => {
  const heavy = frameMetrics([box(0, 'prop', 60, 150, 500, 600)], SAFE);
  assert.ok(heavy.com < -L.centre_off_max, `com ${heavy.com}`);
  assert.equal(heavy.used, 1, 'no row of two: width used is not asked');
  const bunched = frameMetrics([box(0, 'prop', 380, 300, 530, 450), box(1, 'prop', 560, 300, 710, 450)], SAFE);
  assert.ok(bunched.used < L.row_width_min, `used ${bunched.used}`);
  assert.ok(bunched.empty > L.bare_max, `empty ${bunched.empty}`);
  const spread = frameMetrics([box(0, 'prop', 80, 140, 520, 880), box(1, 'prop', 560, 140, 1000, 880)], SAFE);
  assert.ok(spread.used >= L.row_width_min && Math.abs(spread.com) <= L.centre_off_max && spread.empty <= L.bare_max, JSON.stringify(spread));
  assert.equal(emptyRect([], SAFE), 1);
  assert.ok(Math.abs(emptyRect([box(0, 'x', 60, 130, 540, 890)], SAFE) - 0.5) < 0.03, 'the right half is empty');
  // a tag belongs to the piece it labels: one unit, not a second piece alone in its row
  const tagged = frameMetrics([box(0, 'prop', 340, 150, 740, 550), box(1, 'tag', 780, 200, 900, 260)], SAFE);
  assert.equal(tagged.units, 1);
});

test('a piece cut by the side of the frame is named', () => {
  const sp = { id: 'c', type: 'scene', canvas: 'v', dur: 3, els: [{ k: 'phone', id: 'tel' }, { k: 'big', id: 'b' }] };
  const boxes = [box(0, null, 0, 150, 420, 880), box(1, null, 520, 300, 1000, 700)];
  assert.ok(composeProblems(sp, [{ t: 0.45, hold: 2, boxes }], SAFE).some(p => /^c: composition cut at 0\.45 s: tel runs off the side/.test(p)));
});

test('a flow narrower than its box is centred by what it paints, and pieces 0.1 s apart do not slide (cut off before)', () => {
  const near = { ...CARDS.weight, id: 'near', els: CARDS.weight.els.map((e, k) => ({ ...e, at: k * 0.1 })) };
  const { code, out } = check([CARDS.list, near], '--json');
  const [list, close] = JSON.parse(out.split('\n').find(l => l.startsWith('[')));
  assert.ok(list.laid.moved.some(m => m.id === 'way' && m.trim), out);
  assert.ok(list.scores.com.v < 0.05, `com ${list.scores.com.v}`);
  assert.ok(!close.laid.moved.some(m => m.shift), JSON.stringify(close.laid));
  assert.doesNotMatch(out, /composition cut/, out);
  assert.ok(code === 0 || code === 1);
});

test('moments: each piece once it has landed, held until the next word; a passing state and overlays are not judged', () => {
  const sp = { dur: 5, els: [{ k: 'prop', at: 0 }, { k: 'tag', at: 0.3 }, { k: 'big', at: 2 }, { k: 'ring', at: 4 }, { k: 'flow', at: 2, steps: [{ at: 2 }, { at: 3.2 }] }] };
  assert.deepEqual(moments(sp).map(m => m.t), [0.45, 0.75, 2.45, 3.65, 4.95]);  // the ring is a mark, not a moment
  assert.deepEqual(moments(sp).map(m => m.hold), [0.1, 1.5, 1, 1.35, 0.05]);  // until the next piece is 0.25 s into its entrance
  assert.deepEqual(buildFrom([{ k: 'flow', at: 1, steps: [{ at: 1.5 }, { at: 2 }] }, { k: 'bars', at: 1 }, { k: 'prop' }]), [1.5, 1.2, null]);
});

test('composeProblems names the card, the measure and the moment; only 9:16 scenes are judged; composeOn', () => {
  const sp = { id: 'c', type: 'scene', canvas: 'v', dur: 3, els: [{ k: 'prop', id: 'p' }, { k: 'bars', id: 'b' }] };
  const boxes = [box(0, null, 60, 150, 460, 550), box(1, null, 60, 600, 1020, 850)];
  const bad = composeProblems(sp, [{ t: 0.45, hold: 1, boxes }], SAFE);
  assert.ok(bad.some(p => /^c: composition orphan at 0\.45 s: p stands alone in its row/.test(p)), bad.join('\n'));
  assert.deepEqual(composeProblems(sp, [{ t: 0.45, hold: 0.5, boxes }, { t: 1, hold: 2, boxes: [box(0, null, 340, 150, 740, 550), boxes[1]] }], SAFE), [], 'out for 0.5 s only: a passing frame');
  assert.deepEqual(composeProblems({ ...sp, canvas: undefined }, [], SAFE), []);
  assert.equal(composeOn({ type: 'scene', canvas: 'v', cam: 'grow' }), true);
  assert.equal(composeOn({ type: 'scene', canvas: 'v', cam: [{ t: 0, on: '*' }, { t: 3, on: '*', z: 1.1 }] }), true);
  assert.equal(composeOn({ type: 'scene', canvas: 'v', cam: [{ t: 0, on: 'a' }] }), false, 'a stop on one piece keeps the hand layout');
  assert.equal(composeOn({ type: 'scene', canvas: 'v', cam: 'grow', compose: false }), false);
  assert.equal(composeOn({ type: 'scene', cam: 'grow' }), false, '16:9 is not laid out');
});

test('frameStops frames a sliding piece where it will stand once its row has slid (data-shift)', () => {
  const pieces = [{ id: 'a', x: 600, y: 0, w: 200, h: 200, at: 0, shift: [[0, -300], [1.65, -300], [2.05, 0], [5, 0]] }, { id: 'b', x: 900, y: 0, w: 200, h: 200, at: 2 }];
  const [s0, s1] = frameStops(pieces, SAFE, null).grow(5, 1.8);
  const mid = s => s.x + (SAFE.x + SAFE.w / 2) / s.z;  // the world x the stop puts in the middle of the free area
  assert.ok(Math.abs(mid(s0) - 400) < 1, `alone, at its slid-left place: ${mid(s0)}`);
  assert.ok(Math.abs(mid(s1) - 850) < 1, `with b, at its own place: ${mid(s1)}`);
});

test('four cards kept in the left half fail the gate as they were rendered; a centred card does not', () => {
  const { code, out } = check([CARDS.paint, CARDS.time, CARDS.parts, CARDS.plan, CARDS.weight, CARDS.where], '--as-drawn');
  assert.equal(code, 1, out);
  for (const id of ['paint', 'time', 'parts', 'plan']) assert.match(out, new RegExp(`COMPOSE ${id}: composition (orphan|com)`), out);
  assert.doesNotMatch(out, /COMPOSE where/, out);
});

test('the same cards laid out by composeLayout: every card one centred composition, and scene_check still clean', () => {
  const specs = [CARDS.paint, CARDS.time, CARDS.parts, CARDS.plan, CARDS.weight, CARDS.where];
  const { code, out } = check(specs);
  assert.equal(code, 0, out);
  assert.match(out, /6 vertical scenes, 0 composition problems/);
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'compose-sc-')), f = path.join(d, 'specs.json');
  try {
    fs.writeFileSync(f, JSON.stringify(specs));
    const r = spawnSync('node', [path.join(GFX, 'scene_check.mjs'), f], { encoding: 'utf8', timeout: 300000 });
    assert.match(r.stdout, /6 scenes, 0 clashes/, r.stdout + r.stderr);
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});

test('your own limits (VP_LIMITS) decide, and a typo in them stops the check by name', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'compose-limits-')), f = path.join(d, 'mine.json');
  try {
    fs.writeFileSync(f, JSON.stringify({ drawing: { centre_off_max: 0.9, alone_off_max: 0.9, bare_max: 0.99, row_width_min: 0.05 } }));
    const loose = checkWith({ VP_LIMITS: f }, [CARDS.paint], '--as-drawn'), ours = check([CARDS.paint], '--as-drawn');
    assert.equal(loose.code, 0, loose.out); assert.equal(ours.code, 1, ours.out);
    fs.writeFileSync(f, JSON.stringify({ drawing: { center_off_max: 0.9 } }));
    const typo = checkWith({ VP_LIMITS: f }, [CARDS.paint], '--as-drawn');
    assert.notEqual(typo.code, 0); assert.match(typo.out, /drawing\.center_off_max: no such limit/);
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});
