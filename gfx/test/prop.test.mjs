// prop pieces (drawing bake-off 2026-12-04): library icons and pictures resolved into the piece, checked, drawn
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { propSource, resolveProps } from '../prop_lib.mjs';
import { checkScene, scene } from '../scene_lib.mjs';
import { actsTrack, checkActs, partTrack, propName } from '../prop_acts.mjs';
import { propArtSvg } from '../prop_art.mjs';
import { esc, icon } from '../html_lib.mjs';

test('ph/tb icons resolve to inline svg coloured by currentColor; unknown names stop', () => {
  const ph = propSource('ph:scales', '.');
  assert.match(ph.svg, /^<svg class="prs" /); assert.match(ph.svg, /currentColor/);
  assert.match(propSource('tb:lock', '.').svg, /stroke="currentColor"/);
  assert.throws(() => propSource('ph:no-such-icon-xyz', '.'), /not in the Phosphor set/);
  assert.throws(() => propSource('xx:lock', '.'), /"src" = ph:/);
});

test('file props become data URLs; scenes without props come back unchanged', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'prop-'));
  fs.writeFileSync(path.join(d, 'a.png'), Buffer.from([137, 80, 78, 71]));
  const [sp, other] = resolveProps([{ type: 'scene', els: [{ k: 'prop', src: 'file:a.png' }] }, { type: 'end' }], d);
  assert.match(sp.els[0].img, /^data:image\/png;base64,/);
  assert.deepEqual(other, { type: 'end' });
});

test('a prop is checked (src, w, idle) and drawn settled by default, float only when asked', () => {
  const sp = { id: 's', type: 'scene', dur: 4, els: [{ k: 'prop', id: 'p', x: 0, y: 0, w: 60, idle: 'spin' }] };
  const bad = checkScene(sp).join('\n');
  assert.match(bad, /"src" = ph:/); assert.match(bad, /"w" = the prop width/); assert.match(bad, /"idle" = float/);
  const ok = resolveProps([{ ...sp, els: [{ k: 'prop', id: 'p', x: 0, y: 0, w: 400, at: 1, src: 'ph:scales', tone: 'bad', label: 'Waga' }] }], '.')[0];
  assert.deepEqual(checkScene(ok), []);
  const html = scene(ok, esc, icon);
  assert.match(html, /class="prs"/); assert.match(html, />Waga</);
  assert.doesNotMatch(html, /animation:prfloat/);  // default = settle and hold (Kamil 2026-12-05: props must not hang and float)
  const fl = scene({ ...ok, els: [{ ...ok.els[0], idle: 'float' }] }, esc, icon);
  assert.match(fl, /prfloat 3\.2s ease-in-out 1\.50s infinite/);  // float only when asked by name
});

test('a prop laid "over" its subject is not a clash; over another piece it still is', async () => {
  const { clashes } = await import('../scene_check.mjs');
  const sp = { id: 's', dur: 4, els: [{ k: 'chat', id: 'odp', at: 0 }, { k: 'prop', id: 'lupa', at: 0.3, over: 'odp' }, { k: 'chat', id: 'x', at: 0 }] };
  const r = [{ i: 0, x: 0, y: 400, w: 600, h: 200 }, { i: 1, x: 100, y: 300, w: 400, h: 400 }, { i: 2, x: 0, y: 650, w: 600, h: 200 }];
  const out = clashes(sp, r).join('\n');
  assert.doesNotMatch(out, /lupa \(prop\) covers odp|odp \(chat\) covers lupa/);
  assert.match(out, /lupa \(prop\) covers x|x \(chat\) covers lupa/);
  sp.els[1].label = 'Skąd to wiesz?';
  assert.match(clashes(sp, r).join('\n'), /lupa \(prop\) covers odp|odp \(chat\) covers lupa/);  // a label is words
});

test('prop acts: checked, turned into one time-absolute keyframe track with impact bursts', async () => {
  const { checkActs, actsTrack } = await import('../prop_acts.mjs');
  assert.deepEqual(checkActs([{ do: 'enter', from: 'left', at: 0.2 }, { do: 'strike', at: 1 }, { do: 'exit', to: 'right', at: 2 }], 'p', 4), []);
  const bad = checkActs([{ do: 'fly', at: 1 }, { do: 'move', to: [1], at: 1 }, { do: 'enter', from: 'up', at: 9 }, { do: 'hop', at: 0.1 }], 'p', 4).join('\n');
  assert.match(bad, /"do" = enter/); assert.match(bad, /"to" = \[dx, dy\]/); assert.match(bad, /"from" = left/);
  assert.match(bad, /only as the first act/); assert.match(bad, /"at" = seconds 0\.\.dur/);
  assert.match(checkActs([{ do: 'roll', at: 1 }, { do: 'hop', at: 1.2 }], 'p', 4).join(''), /starts before the previous act ends/);
  assert.match(checkActs([{ do: 'exit', to: 'left', at: 1 }, { do: 'hop', at: 2 }], 'p', 4).join(''), /nothing after "exit"/);
  const tr = actsTrack([{ do: 'enter', from: 'left', at: 0.5 }, { do: 'strike', at: 1.5 }], 'pa1');
  assert.match(tr.css, /^@keyframes pa1\{0\.000%\{transform:translate\(-1300px,0px\)/);   // off frame until it enters
  assert.match(tr.css, /100\.000%\{transform:translate\(0px,0px\) rotate\(0deg\)/);         // back home after the strike
  assert.equal(tr.style, 'animation:pa1 2.00s linear 0s both');
  assert.deepEqual(tr.bursts.map(t => +t.toFixed(2)), [1.6]);                              // the hit lands 0.1 s after "at"
});

test('a strike has no wind-up turn before the hit', () => {  // ref lesson R49: 0 of 13 ref acts anticipate (readiness R49 gate)
  const tr = actsTrack([{ do: 'enter', from: 'left', at: 0.5 }, { do: 'strike', at: 1.5 }], 'pa1');
  assert.doesNotMatch(tr.css, /rotate\(-\d/);
  assert.match(tr.css, /rotate\(\d/);  // the strike still turns (forward), so the check above is not vacuous
});

test('a prop with acts is drawn inside its act wrapper; bad acts fail the scene check', () => {
  const sp = resolveProps([{ id: 's', type: 'scene', dur: 4, els: [{ k: 'prop', id: 'p', x: 0, y: 0, w: 300, at: 0.5, src: 'ph:gavel', tone: 'bad',
    acts: [{ do: 'enter', from: 'top', at: 0.5 }, { do: 'strike', at: 1.4 }] }] }], '.')[0];
  assert.deepEqual(checkScene(sp), []);
  const html = scene(sp, esc, icon);
  assert.match(html, /<div class="pra pp\w+" style="animation:pa\w+ 1\.90s linear 0s both"><div style="position:relative"><div class="prw"/);
  assert.match(html, /class="prb"[^>]*scburst \.45s [^"]* 1\.50s both/);
  assert.match(checkScene({ ...sp, els: [{ ...sp.els[0], acts: [{ do: 'strike', at: 9 }] }] }).join(''), /"at" = seconds 0\.\.dur/);
});

test('a piece that leaves alone while others stay is a hole; a swap or a card change is not', async () => {
  const { holeProblems } = await import('../scene_check.mjs');
  const r = [{ i: 0, x: 0, y: 0, w: 600, h: 200 }, { i: 1, x: 0, y: 300, w: 600, h: 200 }, { i: 2, x: 0, y: 0, w: 600, h: 200 }];
  const hole = { id: 's', dur: 6, els: [{ k: 'head', id: 'h', at: 0, gone: 2 }, { k: 'chat', id: 'c', at: 0 }, { k: 'chat', id: 'late', at: 4.5 }] };
  assert.match(holeProblems(hole, r).join(''), /h \(head\) leaves at 2\.00 s while 1 piece\(s\) stay/);
  const swap = { ...hole, els: [hole.els[0], hole.els[1], { k: 'chat', id: 'next', at: 2.1 }] };
  assert.deepEqual(holeProblems(swap, r), []);
  const together = { id: 's', dur: 6, els: [{ k: 'head', id: 'h', at: 0, gone: 2 }, { k: 'chat', id: 'c', at: 0, gone: 2 }] };
  assert.deepEqual(holeProblems(together, r.slice(0, 2)), []);
});

test('PROP_CAN: the barrier closes its arm on the word; a barrier with only gestures fails (Kamil 2026-12-05, NOTES_LOG 115)', () => {
  assert.deepEqual(checkActs([{ do: 'close', at: 1.2 }], 'bar', 5, 'barrier'), []);
  assert.match(checkActs([{ do: 'hop', at: 1 }], 'bar', 5, 'barrier').join('\n'), /prop "barrier" can close \/ open \(its arm\)/);
  assert.match(checkActs(undefined, 'bar', 5, 'barrier').join('\n'), /can close \/ open/);
  assert.deepEqual(checkActs(undefined, 'g', 5, undefined), []);  // an icon prop (no drawn parts) needs no act
  assert.match(checkActs([{ do: 'close', at: 1 }], 'g', 5, 'gavel').join('\n'), /"do" = enter/);  // a gavel has no "close"
  const css = partTrack([{ do: 'enter', from: 'right', at: 0.2 }, { do: 'close', at: 1.5 }], 'barrier', '.ppX', 'ppX');
  assert.match(css, /\.ppX \.pp-arm\{transform-box:view-box;transform-origin:82px 196px;animation:ppX 2\.05s linear 0s both\}/);
  assert.match(css, /0\.000%\{transform:rotate\(-72deg\)/);  // open until the word
  assert.match(css, /100\.000%\{transform:rotate\(0deg\)/);  // closed after it
  assert.equal(partTrack([{ do: 'hop', at: 1 }], 'barrier', '.x', 'x'), '');
  // pg-review 2026-12-05: a part act has the same "d" range and one-at-a-time order as a gesture
  assert.match(checkActs([{ do: 'close', at: 1, d: -2 }], 'bar', 5, 'barrier').join('\n'), /"d" = seconds/);
  assert.match(checkActs([{ do: 'close', at: 1 }, { do: 'open', at: 1.2 }], 'bar', 5, 'barrier').join('\n'), /starts before the previous arm act ends \(1\.55 s\)/);
  assert.deepEqual(checkActs([{ do: 'hop', at: 1 }, { do: 'close', at: 1.2 }], 'bar', 5, 'barrier'), []);  // a gesture and the arm may overlap
  assert.match(propArtSvg('barrier'), /<g class="pp-arm">/);
  assert.equal(propName('file:pp/barrier.svg'), 'barrier');
});

test('a file prop that moves its parts is inline SVG (CSS reaches its arm); others stay an <img> (short "bramka" i6, NOTES_LOG 115)', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'pp-'));
  fs.writeFileSync(path.join(d, 'barrier.svg'), propArtSvg('barrier'));
  const one = acts => resolveProps([{ type: 'scene', id: 's', els: [{ k: 'prop', id: 'b', src: 'file:barrier.svg', acts }] }], d)[0].els[0];
  const moving = one([{ do: 'close', at: 1 }]);
  assert.match(moving.svg, /^<svg class="pri" [^>]*>.*<g class="pp-arm">/s);
  assert.equal(moving.img, undefined);
  assert.match(one([{ do: 'hop', at: 1 }]).img, /^data:image\/svg\+xml;base64,/);
  assert.match(one(undefined).img, /^data:image\/svg\+xml;base64,/);
});

test('PROP_CAN: every drawn prop has a part it turns on the word; part act names never shadow a gesture (K49, R46)', async () => {
  const { PROPS, propArtSvg: art } = await import('../prop_art.mjs');
  const { PROP_CAN: can, ACTS: gestures, checkActs: check } = await import('../prop_acts.mjs');
  for (const name of Object.keys(PROPS)) {
    assert.ok(can[name], `${name} has no affordance`);
    assert.match(art(name), new RegExp(`<g class="pp-${can[name].part}">`), `${name}: part ${can[name].part} not drawn`);
    for (const [act, [from, to]] of Object.entries(can[name].acts)) {
      assert.ok(!gestures.includes(act), `${name}.${act} shadows a gesture`);
      assert.ok(can[name].poses[from] && can[name].poses[to], `${name}.${act}: unknown pose`);
    }
    assert.match(check([{ do: 'hop', at: 1 }], 'p', 5, name).join('\n'), /not only a gesture/);  // only a gesture fails
  }
});

test('K49: a 9:16 prop with no act only hangs and fails scene_check; one act (gesture or its own) passes', async () => {
  const { hangingProps } = await import('../prop_acts.mjs');
  const sp = acts => ({ id: 's', canvas: 'v', els: [{ k: 'prop', id: 'ic', src: 'ph:rocket', idle: 'float', ...(acts ? { acts } : {}) }] });
  assert.match(hangingProps(sp())[0], /only hangs there/);  // the old case: icons floating
  assert.deepEqual(hangingProps(sp([{ do: 'hop', at: 1 }])), []);
  assert.deepEqual(hangingProps({ ...sp(), canvas: undefined }), []);  // the long: not checked
});

test('R44: a prop label rides inside its act wrapper, so it travels with the prop', async () => {
  const { scene: draw } = await import('../scene_lib.mjs');
  const { esc, icon } = await import('../html_lib.mjs');
  const html = draw({ id: 'l', type: 'scene', canvas: 'v', layout: 'full', dur: 4, els: [{ k: 'prop', id: 'p', x: 100, y: 100, w: 300, svg: '<svg></svg>', label: 'BRAMKA', acts: [{ do: 'enter', from: 'left', at: 0.2 }] }] }, esc, icon);
  // prw (in its art-sized box), the label, then pra closes; the old case closed pra before the label
  assert.match(html, /<div class="pra [^"]*"[^>]*><div style="position:relative"><div class="prw"[^>]*><svg><\/svg><\/div><\/div><div class="prl">BRAMKA<\/div><\/div>/);
  // pg-review phase C code-3: the impact ring sits in the art box, not in the box that also holds the label
  const hit = draw({ id: 'l', type: 'scene', canvas: 'v', layout: 'full', dur: 4, els: [{ k: 'prop', id: 'p', x: 100, y: 100, w: 300, svg: '<svg></svg>', label: 'BRAMKA', acts: [{ do: 'strike', at: 0.5 }] }] }, esc, icon);
  assert.match(hit, /<div style="position:relative"><div class="prw"[^>]*><svg><\/svg><\/div><i class="prb"[^>]*><\/i><\/div><div class="prl">BRAMKA<\/div>/);
});
