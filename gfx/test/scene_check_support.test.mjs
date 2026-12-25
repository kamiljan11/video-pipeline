// props.supported / orphan_label (Kamil 2026-12-14, NOTES_LOG 204: "te boksy na prawo sa zawieszone w powietrzu ... potem
// spada ten boks na gore i napis po nim zostaje zawieszony ... mysl jak prawa fizyki dzialaja"). Two cards of a film, their
// words invented (test/support_cards.json): "shelf" as he saw it (the sign "stara półka" drawn still, 36 px over the top binder
// and 351 px over the first one before the others come) and as it is now (the sign is a part that lands on the finished
// stack); "house" (the sign "jeden ruch" over a house of cards stays hanging when the house falls) and fixed (both names stand
// on stakes). Run through the scene_check CLI, plus the rules on hand-made samples.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { spawnSync } from 'child_process';
import { fileURLToPath } from 'url';
import { AIRBORNE_KINDS, SUPPORT_PX, SUPPORT_HOLD_S, airborneEl, groundLine, heldFromGround, propBodies, supportProblems } from '../scene_check.mjs';

const GFX = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const CARDS = JSON.parse(fs.readFileSync(path.join(GFX, 'test', 'support_cards.json'), 'utf8'));

function check(spec) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'support-')), f = path.join(d, 'specs.json');
  try {
    fs.writeFileSync(f, JSON.stringify([spec]));
    const r = spawnSync('node', [path.join(GFX, 'scene_check.mjs'), f], { encoding: 'utf8', timeout: 120000 });
    return r.stdout + r.stderr;
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
}

test('the sign hanging over the binders FAILS; the card fixed PASSES', () => {
  const before = check(CARDS.shelf_before);
  assert.match(before, /CLASH shelf: props\.supported: binders \("stara półka"\) rests in the air at [\d.]+ s, \d+ px above binders \("listy"\)/, before);
  const after = check(CARDS.shelf);
  assert.doesNotMatch(after, /props\.supported|orphan_label/, after); assert.match(after, /0 clashes/, after);
});

test('the name left hanging when the house of cards falls is an orphan_label; on stakes it passes', () => {
  const before = check(CARDS.house_before);
  assert.match(before, /orphan_label: cards \("jeden ruch"\) stays hanging at [\d.]+ s after cards part "top" that held it moved away/, before);
  assert.match(before, /props\.supported: wall \("mur z cegieł"\) rests in the air/, before);
  const after = check(CARDS.house);
  assert.doesNotMatch(after, /props\.supported|orphan_label/, after);
});

// hand-made samples: one prop (piece 0), 0.1 s apart, long enough to pass SUPPORT_HOLD_S
const leaf = (k, x0, y0, x1, y1, more = {}) => ({ i: 0, k, part: null, x0, y0, x1, y1, txt: '', word: false, air: false, anchor: false, ...more });
const still = (leaves, n = 10, pins = () => []) => Array.from({ length: n }, (_, s) => ({ t: s / 10, leaves: leaves(s), pins: pins(s) }));
const sp = (els = [{ k: 'prop', id: 'p' }], more = {}) => ({ id: 'sc', dur: 1, els, ...more });
const BASE = leaf(0, 0, 400, 300, 600), BOX = leaf(1, 50, 250, 250, 400 + 0), HIGH = leaf(2, 60, 100, 240, 200, { txt: 'znak' });

test('a box on the base stands; a sign 50 px over it rests in the air (props.supported, with how far)', () => {
  assert.deepEqual(supportProblems(sp(), still(() => [BASE, BOX])), []);
  const out = supportProblems(sp(), still(() => [BASE, BOX, HIGH]));
  assert.equal(out.length, 1); assert.match(out[0], /sc: props\.supported: p \("znak"\) rests in the air at 0\.1 s, 50 px above p/);
  assert.ok(SUPPORT_PX < 50 && SUPPORT_HOLD_S <= 0.5);
});

test('held: within SUPPORT_PX of a body, by a nail (class "anchor"), an airborne kind, "airborne" with a reason, a prop "over" a piece', () => {
  assert.deepEqual(supportProblems(sp(), still(() => [BASE, BOX, { ...HIGH, y1: 250 - SUPPORT_PX }])), []);
  assert.deepEqual(supportProblems(sp(), still(() => [BASE, BOX, HIGH, leaf(3, 140, 80, 160, 100, { anchor: true })])), []);
  assert.deepEqual(supportProblems(sp(), still(() => [BASE, BOX, { ...HIGH, air: true }])), []);
  const two = (e) => sp([{ k: 'prop', id: 'p' }, e]), high2 = { ...HIGH, i: 1 };
  assert.deepEqual(supportProblems(two({ k: 'prop', id: 'c', src: 'ph:cloud' }), still(() => [BASE, high2])), []);
  assert.deepEqual(supportProblems(two({ k: 'prop', id: 'c', airborne: true, airborne_why: 'a kite on a string' }), still(() => [BASE, high2])), []);
  assert.deepEqual(supportProblems(two({ k: 'prop', id: 'c', over: 'quote' }), still(() => [BASE, high2])), []);
  assert.match(supportProblems(two({ k: 'prop', id: 'c', airborne: true }), still(() => [BASE]))[0], /"airborne": true with no "airborne_why"/);
  assert.ok(AIRBORNE_KINDS.has('cloud') && airborneEl({ src: 'ph:chat-circle' }) && airborneEl({ kind: 'bird' }) && !airborneEl({ src: 'ph:package' }));
});

test('a body that moves (falls, enters) is not judged; a short wait under SUPPORT_HOLD_S is not named', () => {
  assert.deepEqual(supportProblems(sp(), still(s => [BASE, { ...HIGH, y0: 100 + s * 30, y1: 200 + s * 30 }])), []);
  assert.deepEqual(supportProblems(sp(), still(s => (s < 3 ? [BASE, HIGH] : [BASE]))), []);
});

test('orphan_label: the sign stays when the box under it falls away or disappears; a label that goes with it passes', () => {
  const sign = leaf(2, 60, 150, 240, 250, { part: 'tag', txt: 'stara półka' }), box = { ...BOX, part: 'b3' };
  const gone = supportProblems(sp(), still(s => (s < 3 ? [BASE, box, sign] : [BASE, sign])));
  assert.equal(gone.length, 1); assert.match(gone[0], /orphan_label: p part "tag" \("stara półka"\) stays hanging at 0\.3 s after p part "b3" that held it disappeared/);
  const fell = supportProblems(sp(), still(s => (s < 3 ? [BASE, box, sign] : [BASE, { ...box, x0: 600, x1: 800 }, sign])));
  assert.match(fell[0], /that held it moved away/);
  assert.deepEqual(supportProblems(sp(), still(s => (s < 3 ? [BASE, box, sign] : [BASE]))), []);
});

test('orphan_label: words alone are no thing that falls, but they do not stay when the thing they name goes', () => {
  const caption = leaf(2, 60, 610, 240, 650, { word: true, txt: 'zegar' }), side = leaf(3, 900, 100, 1000, 140, { word: true, txt: 'z AI' });
  assert.deepEqual(supportProblems(sp(), still(() => [BASE, caption, side])), []);
  const clock = { ...BASE, part: 'clock' };
  const out = supportProblems(sp(), still(s => (s < 3 ? [clock, caption] : [{ ...clock, x0: 1200, x1: 1500 }, caption])));
  assert.match(out[0], /orphan_label: the words p \("zegar"\) stay hanging at [\d.]+ s after p part "clock" next to them moved away/);
});

test('orphan_label: a tag pinned to a prop still shown after the prop is gone or moved off', () => {
  const els = [{ k: 'prop', id: 'p' }, { k: 'tag', id: 'nazwa', _to: 'p' }], at = { i: 1, to: 0, on: true, x0: 0, y0: 400, x1: 300, y1: 600 };
  assert.deepEqual(supportProblems(sp(els), still(() => [BASE], 10, () => [at])), []);
  assert.match(supportProblems(sp(els), still(() => [BASE], 10, s => [s < 3 ? at : { ...at, on: false }]))[0], /orphan_label: tag nazwa still points at p at 0\.3 s after it disappeared/);
  assert.match(supportProblems(sp(els), still(() => [BASE], 10, s => [s < 3 ? at : { ...at, x0: 500, x1: 800 }]))[0], /after it moved away/);
  assert.deepEqual(supportProblems(sp(els), still(() => [BASE], 10, s => (s < 3 ? [at] : []))), []);  // the tag went with it
});

test('bodies: a part is one body, touching loose shapes join; the ground is where most stands, a stick fallen lower is not it', () => {
  const bodies = propBodies([leaf(0, 0, 0, 10, 10), leaf(1, 11, 0, 20, 10), leaf(2, 100, 0, 110, 10), leaf(3, 0, 50, 5, 60, { part: 'a' }), leaf(4, 50, 50, 60, 60, { part: 'a' })]);
  assert.deepEqual(bodies.map(b => [b.key, b.x0, b.x1]).sort(), [['0:a', 0, 60], ['0:s0', 0, 20], ['0:s2', 100, 110]]);
  const wall = { key: 'w', x0: 0, y0: 100, x1: 400, y1: 600 }, stick = { key: 's', x0: 500, y0: 500, x1: 560, y1: 680 };
  assert.equal(groundLine({}, [wall, stick]), 600); assert.equal(groundLine({ ground: 640 }, [wall]), 640);
  const held = heldFromGround([wall, stick, { key: 'top', x0: 0, y0: 0, x1: 50, y1: 90 }, { key: 'air', x0: 900, y0: 0, x1: 950, y1: 50 }], 600);
  assert.deepEqual([...held.keys()].sort(), ['s', 'top', 'w']); assert.equal(held.get('top'), 'w');
});
