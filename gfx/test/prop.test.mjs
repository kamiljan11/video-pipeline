// prop pieces (drawing bake-off 2026-12-04): library icons and pictures resolved into the piece, checked, drawn
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { propSource, resolveProps } from '../prop_lib.mjs';
import { checkScene, scene } from '../scene_lib.mjs';
import { actsTrack, checkActs, ENTER_PX, partTrack, propName } from '../prop_acts.mjs';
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
  assert.match(tr.css, /^@keyframes pa1\{0\.000%\{transform:translate\(-180px,0px\)[^}]*opacity:0;/);   // hidden beside its place until it enters
  assert.match(tr.css, /100\.000%\{transform:translate\(0px,0px\) rotate\(0deg\)/);         // back home after the strike
  assert.equal(tr.style, 'animation:pa1 2.00s linear 0s both');
  assert.deepEqual(tr.bursts.map(t => +t.toFixed(2)), [1.6]);                              // the hit lands 0.1 s after "at"
});

test('an entering piece fades in from ENTER_PX beside its place, never from outside the frame (05 D1 tag cut at the edge, reopened twice)', () => {
  // orch frame check 2026-12-05: 'inna firm|' cut by the right edge at 0:17 and the top half empty paper at 0:15.7 of
  // 05-short-ai-zgaduje: every piece slid 1300 px from outside the frame
  assert.equal(ENTER_PX, 180);
  for (const from of ['left', 'right', 'top', 'bottom']) {
    const tr = actsTrack([{ do: 'enter', from, at: 0.1 }, { do: 'exit', to: from, at: 2 }], 'pe');
    const shifts = [...tr.css.matchAll(/translate\((-?\d+)px,(-?\d+)px\)/g)].map(m => Math.max(Math.abs(+m[1]), Math.abs(+m[2])));
    assert.ok(Math.max(...shifts) <= ENTER_PX, `${from}: a key moves ${Math.max(...shifts)} px (at most ${ENTER_PX})`);
    assert.match(tr.css, /^@keyframes pe\{0\.000%\{[^}]*opacity:0;/);   // invisible before it comes
    assert.match(tr.css, /opacity:1;/);                                    // fully in after it came
    assert.match(tr.css, /100\.000%\{[^}]*opacity:0;/);                  // an exit fades out where it is
  }
  const still = actsTrack([{ do: 'hop', at: 1 }], 'ph');                    // no enter: on screen from the first frame
  assert.doesNotMatch(still.css, /opacity:0;/);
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

test('K49: a prop with no act (9:16 and 16:9) only hangs and fails scene_check; one act (gesture or its own) passes', async () => {
  const { hangingProps } = await import('../prop_acts.mjs');
  const sp = acts => ({ id: 's', canvas: 'v', els: [{ k: 'prop', id: 'ic', src: 'ph:rocket', idle: 'float', ...(acts ? { acts } : {}) }] });
  assert.match(hangingProps(sp())[0], /only hangs there/);  // the old case: icons floating
  assert.deepEqual(hangingProps(sp([{ do: 'hop', at: 1 }])), []);
  assert.match(hangingProps({ ...sp(), canvas: undefined })[0], /only hangs there/);  // the long too (Kamil 2026-12-06)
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

test('own drawings move their parts: a scale tips its beam, a hop alone fails (Kamil 2026-12-05 "waga powinna wazyc a nie podskakiwac")', async () => {
  const { checkActs, checkCan, partTrack, stiffDrawings } = await import('../prop_acts.mjs');
  const svg = '<svg><g class="pp-beam"><path d="M0 0"/></g><g class="pp-pan"><path d="M0 0"/></g></svg>';
  const beam = { part: 'beam', origin: '200px 80px', poses: { level: 'rotate(0deg)', left: 'rotate(-12deg)' }, acts: { tip: ['level', 'left', 0.7] } };
  const pan = { part: 'pan', origin: '60px 120px', poses: { up: 'translateY(0)', down: 'translateY(30px)' }, acts: { sink: ['up', 'down', 0.6] } };
  const sp = (acts, can = [beam, pan]) => ({ id: 's', canvas: 'v', els: [{ k: 'prop', id: 'waga', svg, can, acts }] });
  assert.match(stiffDrawings(sp([{ do: 'enter', from: 'right', at: 0.1 }, { do: 'hop', at: 1 }]))[0], /waga only enter \/ hop: draw its moving part/);
  assert.deepEqual(stiffDrawings(sp([{ do: 'enter', from: 'right', at: 0.1 }, { do: 'tip', at: 1 }])), []);
  assert.match(stiffDrawings({ ...sp([{ do: 'hop', at: 1 }]), canvas: undefined })[0], /draw its moving part/);  // the long too (2026-12-06)
  assert.deepEqual(stiffDrawings({ id: 's', canvas: 'v', els: [{ k: 'prop', src: 'ph:rocket', svg, acts: [{ do: 'hop', at: 1 }] }] }), []);  // a library icon
  // two parts turn at once; one part never starts before its own previous act ends
  assert.deepEqual(checkActs([{ do: 'tip', at: 1 }, { do: 'sink', at: 1.1 }], 'w', 5, [beam, pan]), []);
  assert.match(checkActs([{ do: 'tip', at: 1 }, { do: 'tip', at: 1.2 }], 'w', 5, [beam, pan]).join(''), /previous beam act ends \(1\.70 s\)/);
  assert.match(checkActs([{ do: 'hop', at: 1 }], 'w', 5, beam).join(''), /this drawing can tip \(its beam\)/);
  const css = partTrack([{ do: 'tip', at: 1 }, { do: 'sink', at: 1.1 }], [beam, pan], '.ppW', 'ppW');
  assert.match(css, /@keyframes ppW\{.*rotate\(-12deg\)/); assert.match(css, /@keyframes ppW_1\{.*translateY\(30px\)/);
  assert.match(css, /\.ppW \.pp-beam\{transform-box:view-box;transform-origin:200px 80px/);
  assert.deepEqual(checkCan([beam, pan], svg, 'w'), []);
  const bad = checkCan({ part: 'lid', origin: 'top', poses: { a: 'none' }, acts: { hop: ['a', 'b', 0.5] } }, svg, 'w').join('\n');
  for (const m of [/no <g class="pp-lid">/, /"origin" = /, /"poses" = at least two/, /"hop" is a gesture name/, /act "hop" = \[from pose/]) assert.match(bad, m);
});

test('a part does not leave its drawing: the note that slid onto the captions (D4 2026-12-05) fails, a hidden fall or a pencil down its own list passes', async () => {
  const { checkCan, LEAVE } = await import('../prop_acts.mjs');
  const svg = '<svg viewBox="20 10 360 320"><g class="pp-note"><path d="M0 0"/></g></svg>';
  const note = (off, origin = '186px 275px') => ({ part: 'note', origin, poses: { in: 'translateY(0px) rotate(0deg)', off }, acts: { slip: ['in', 'off', 0.7] } });
  // pivot y 275 + 260 = 535, the drawing ends at 330: 205 / 320 = 64 % outside
  assert.match(checkCan(note('translateY(260px) rotate(30deg)'), svg, 'w').join(''), /pose "off" .* carries the part's pivot 64 % of the drawing outside it \(at most 20 %\)/);
  assert.deepEqual(checkCan(note('translateY(96px) rotate(24deg) scale(0.9)'), svg, 'w'), []);  // the fixed D4 fall: 13 %
  assert.deepEqual(checkCan(note('translateY(-260px) scale(0)'), svg, 'w'), []);  // a block that waits unseen above (D3 tower)
  assert.deepEqual(checkCan(note('translateY(200px)', '300px 60px'), svg, 'w'), []);  // a pencil stepping down its own list
  assert.match(checkCan(note('translate(140px, 10px)', '340px 100px'), svg, 'w').join(''), /pivot 28 %/);  // x: 480 - 380 = 100 / 360
  assert.match(checkCan(note('translateX(-130px) scaleY(1)', '30px 100px'), svg, 'w').join(''), /pivot 33 %/);
  assert.deepEqual(checkCan(note('translateY(300px)'), undefined, 'w'), []);  // a library icon: no viewBox to measure
  assert.equal(LEAVE, 0.2);
});

test('no pulse and no whole-picture hop / shake / spin (Kamil 2026-12-06 "pulsowanie elementow to pojscie na latwizne - MUSI BYC BRAMKA")', async () => {
  const { lazyMotion } = await import('../prop_acts.mjs');
  const sp = els => ({ id: 's', els });
  assert.match(lazyMotion(sp([{ k: 'big', id: 'b', pulse_at: [1.2] }]))[0], /s: big b pulses \(pulse_at\)/);
  assert.match(lazyMotion(sp([{ k: 'prop', id: 'p', src: 'ph:rocket', acts: [{ do: 'hop', at: 1 }, { do: 'shake', at: 2 }] }]))[0], /hop \/ shakes as a whole picture/);
  assert.deepEqual(lazyMotion(sp([{ k: 'prop', id: 'p', acts: [{ do: 'enter', at: 0 }, { do: 'tip', at: 1 }, { do: 'move', at: 2 }] },
    { k: 'big', id: 'b', set: [[2, 'x']], pulse_at: [] }])), []);
});

test('a part that waits seen in the air and then falls is named (Kamil 2026-12-14, 13:07 of the koszt AI long: the binders)', async () => {
  const { checkActs, hangs } = await import('../prop_acts.mjs');
  const b2 = off => ({ part: 'b2', origin: '330px 470px', poses: { off, on: 'translateY(0px) scale(1)' }, acts: { thud: ['off', 'on', 0.35] } });
  const run = (off, at) => checkActs([{ do: 'enter', from: 'right', at: 0.24 }, { do: 'thud', at }], 'segregatory', 15.1, [b2(off)]).join('');
  assert.match(run('translateY(-160px) scale(0.9)', 10.02), /its b2 waits 9\.\d+ s in pose "off", seen, 160 px up in the air with nothing under it, then falls on "thud"/);
  assert.equal(run('translateY(-160px) scale(0)', 10.02), '');  // not there yet
  assert.equal(run('translateY(-160px) scale(0.9)', 1.0), '');  // let go as the drawing comes in: a throw
  assert.deepEqual(hangs(b2('translateY(-30px)')), []);  // a small settle is no fall
  const lifted = { ...b2('translateY(-160px)'), poses: { rest: 'translateY(0px)', off: 'translateY(-160px)', on: 'translateY(0px)' }, acts: { lift: ['rest', 'off', 0.4], thud: ['off', 'on', 0.35] } };
  assert.deepEqual(hangs(lifted), []);  // an act carried it up
  const note = { part: 'note', origin: '210px 66px', poses: { pinned: 'rotate(0deg)', fallen: 'translate(40px,150px) rotate(28deg) scale(0)' }, acts: { fall: ['pinned', 'fallen', 0.7] } };
  assert.deepEqual(hangs(note), []);  // drawn pinned: the drawing holds it
});
