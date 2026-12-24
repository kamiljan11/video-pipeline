// node --test gfx/test/*.test.mjs   ("scene" card: explainer canvas with a camera, the face in the PiP circle)
import test from 'node:test';
import assert from 'node:assert/strict';
import { PIP_ZONE, camKeyframes, checkScene, frameStops, ink, pieceTimes, scene, sceneFit, sceneSafe, soloKeys } from '../scene_lib.mjs';

const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
const icon = n => `<svg data-i="${n}"></svg>`;
const ok = (els, more = {}) => ({ id: 's1', type: 'scene', dur: 6, els, ...more });

test('a good scene has no problems and draws every piece once', () => {
  const sp = ok([
    { k: 'term', id: 't', x: 0, y: 0, cmd: 'git push --force', out: ['[bash-guard] BLOCKED'], hl: [0] },
    { k: 'chip', id: 'c', x: 0, y: 500, text: 'exit 2', tone: 'bad', at: 2 },
    { k: 'line', from: [10, 10], to: [400, 300], at: 1 },
  ], { cam: [{ t: 0, on: 't' }, { t: 3, on: '*' }] });
  assert.deepEqual(checkScene(sp), []);
  const h = scene(sp, esc, icon);
  assert.equal((h.match(/class="p /g) || []).length, 2);
  assert.equal((h.match(/class="ln"/g) || []).length, 1);
  assert.match(h, /data-id="t"/);
  assert.match(h, /data-bb="10 10 390 290"/);
  assert.match(h, /data-cam="\[\{&quot;t&quot;:0,&quot;on&quot;:&quot;t&quot;\}/);
});

test('every bad key is named, nothing is drawn', () => {
  const bad = checkScene(ok([{ k: 'video', x: 0, y: 0 }, { k: 'chip', y: 0 }, { k: 'term', x: 0, y: 0, out: 'x' }, { k: 'chip', x: 0, y: 0, at: 9, tone: 'pink' }],
    { cam: [{ t: 2, on: 'nope' }, { t: 1, z: 9 }] }));
  for (const want of ['"k" must be', '"x" and "y"', '"cmd"', '"out"', '"at"', '"tone"', 'no piece has that "id"', 'forward in time', '"z" = zoom'])
    assert.ok(bad.some(b => b.includes(want)), `missing: ${want}\n${bad.join('\n')}`);
  assert.throws(() => scene(ok([{ k: 'video', x: 0, y: 0 }]), esc, icon), /"s1": scene: .*"k" must be/);
});

test('"cam": "none" keeps world coordinates and refuses a piece under the face', () => {
  const under = ok([{ k: 'win', x: PIP_ZONE.x - 100, y: PIP_ZONE.y - 100, w: 400, h: 400 }], { cam: 'none' });
  assert.ok(checkScene(under).some(b => b.includes('face corner')));
  assert.deepEqual(checkScene({ ...under, pip: false }), []);
  assert.doesNotMatch(scene({ ...under, pip: false }, esc, icon), /data-cam/);
});

test('no "cam" = frame the whole drawing; "pip": false frames into the whole picture', () => {
  assert.match(scene(ok([{ k: 'chip', x: 0, y: 0 }]), esc, icon), /data-cam="\[\{&quot;t&quot;:0,&quot;on&quot;:&quot;\*&quot;\}\]"/);
  assert.ok(sceneSafe({}).x + sceneSafe({}).w <= PIP_ZONE.x);
  assert.equal(sceneSafe({ pip: false }).w, 2560 - 240);
});

test('camera keyframes: each move ends at its stop and eases in the "move" seconds before it', () => {
  const kf = camKeyframes([{ t: 0, x: 0, y: 0, z: 1 }, { t: 3, x: 100, y: 50, z: 2, move: 1 }], 6);
  const at = [...kf.matchAll(/([\d.]+)%\{transform:translate\(([-\d.]+)px,([-\d.]+)px\) scale\(([\d.]+)\)/g)].map(m => m.slice(1).map(Number));
  assert.deepEqual(at, [[0, 0, 0, 1], [33.333, 0, 0, 1], [50, -200, -100, 2], [100, -200, -100, 2]]);
  assert.equal(camKeyframes(undefined, 5), null);
});

test('camKeyframes and sceneFit run on their own source (render.mjs evaluates them in the page)', () => {
  const kf = new Function(`return ${camKeyframes.toString()}`)();
  assert.equal(kf([{ t: 0, x: 0, y: 0, z: 1 }], 2), camKeyframes([{ t: 0, x: 0, y: 0, z: 1 }], 2));
  assert.equal(typeof new Function(`return ${sceneFit.toString()}`)(), 'function');
});

test('motion pieces (check, cursor, ring, say, toggle, steps, counting stat) draw and animate from their own times', () => {
  const sp = ok([
    { k: 'say', x: 0, y: 0, words: [['Tabliczka', 0.2], ['~nie~', 0.8], ['[Szlaban]', 1.6], ['*zatrzyma*', 2], ['!stop!', 2.2]], out_at: 5 },
    { k: 'check', x: 0, y: 300, at: 1, tone: 'ok' },
    { k: 'cursor', from: [900, 900], to: [300, 300], at: 1, click_at: 2 },
    { k: 'ring', x: 100, y: 100, w: 200, h: 120, at: 3 },
    { k: 'toggle', x: 0, y: 700, text: 'Zgoda', on_at: 4 },
    { k: 'steps', x: 0, y: 800, label: 'Pomysł', total: 3, steps: [[0.3, 1], [2, 2]] },
    { k: 'stat', x: 600, y: 600, label: 'blizn', count: { to: 100, d: 1, suf: '+' } },
    { k: 'chip', x: 0, y: 950, text: 'tabliczka', strike_at: 2, pulse_at: [1, 3], hl_at: 1.5 },
    { k: 'line', from: [0, 0], to: [500, 0], head: 'arrow', packet_at: 1 },
  ], { bg: 'blobs' });
  assert.deepEqual(checkScene(sp), []);
  const h = scene(sp, esc, icon);
  assert.equal((h.match(/class="w /g) || []).length, 5);  // one span per said word
  for (const want of [/class="w strk"/, /class="w pill"/, /class="w em"/, /class="w bad"/, /scword \.3s [^ ]+ 1\.97s/, /scblurout \.18s ease-in 5\.00s/,
    /scburst/, /scpart/, /sccur 0\.70s [^ ]+ 1\.30s/, /scrip \.5s [^ ]+ 2\.00s/, /class="ln" data-bb="76 76 248 168"/, /sctgk \.25s [^ ]+ 4\.00s/,
    /scfill/, /--w1:66\.7%/, /@keyframes cnt_u[a-z0-9]+\{from\{--cnt:0\}to\{--cnt:100\}\}/, /data-suf="\+"/,
    /scgrow \.25s [^ ]+ 2\.00s/, /scpulse \.45s [^ ]+ 1\.00s/, /scpulse \.45s [^ ]+ 3\.00s/, /class="ghl"/, /offset-path:path\('M0 0/, /class="blobs"/])
    assert.match(h, want);
  assert.doesNotMatch(h, /scpulse[^,"]*both/);  // a pulse never fills: the entrance's end state stays
});

test('toggle back_at: the switch snaps back and glows red after it flipped on (ODMOWA, Kamil 2026-11-05)', () => {
  const sp = ok([{ k: 'toggle', x: 0, y: 0, text: 'wyłącz szlaban', at: 1, on_at: 2, back_at: 3, tone: 'ok' }], { bg: 'blobs' });
  assert.deepEqual(checkScene(sp), []);
  const h = scene(sp, esc, icon);
  assert.match(h, /sctgk \.25s [^ ]+ 2\.00s both,sctgkback \.3s [^ ]+ 3\.00s forwards/);
  assert.match(h, /sctgbad \.6s [^ ]+ 3\.00s forwards/);
  assert.match(checkScene(ok([{ k: 'toggle', x: 0, y: 0, at: 1, on_at: 2, back_at: 1.5 }], { bg: 'blobs' })).join(' '), /"back_at" = after the switch flips on/);
  assert.doesNotMatch(scene(ok([{ k: 'toggle', x: 0, y: 0, on_at: 2 }], { bg: 'blobs' }), esc, icon), /sctgkback/);  // keyframes and animation only with back_at
});

test('motion pieces: bad times and shapes are named', () => {
  const bad = checkScene(ok([
    { k: 'say', x: 0, y: 0, words: [['a', 9]] }, { k: 'cursor', from: [0, 0] }, { k: 'ring', x: 0, y: 0 },
    { k: 'steps', x: 0, y: 0, total: 0, steps: [] }, { k: 'chip', x: 0, y: 0, strike_at: 7, pulse_at: [1, 99] },
    { k: 'stat', x: 0, y: 0, count: { from: 0 } }], { bg: 'neon' }));
  for (const want of ['"words"', '"from" and "to"', '"w" and "h"', '"total"', '"steps"', '"strike_at"', '"pulse_at"', '"count"', '"bg" one of'])
    assert.ok(bad.some(b => b.includes(want)), `missing: ${want}\n${bad.join('\n')}`);
});

test('a 9:16 scene (a short) frames the drawing above the face box and must name its layout', () => {
  const els = [{ k: 'chip', x: 0, y: 0, text: 'a' }];
  assert.deepEqual(checkScene(ok(els, { canvas: 'v', layout: 'split' })), []);
  const split = sceneSafe({ canvas: 'v', layout: 'split' }), corner = sceneSafe({ canvas: 'v', layout: 'corner' });
  assert.ok(split.y + split.h <= 1150 - 60, 'the split frame reaches the captions over the face box (gfx_types.SPLIT)');
  assert.ok(corner.y + corner.h <= 1215 - 60, 'the corner frame reaches the captions (gfx_types.CORNER)');
  assert.ok(split.x + split.w <= 1080 && split.y >= 120, 'outside the 1080 px frame or under the Shorts shelf crop');
  const full = sceneSafe({ canvas: 'v', layout: 'full' }), sf = sceneSafe({ canvas: 'v', layout: 'split_full' });
  assert.ok(full.y + full.h <= 1380 - 60, 'the full frame reaches the captions (MarginV 540)');
  assert.ok(sf.y + sf.h <= 960 - 60, 'the split_full frame reaches the captions on the seam (gfx_types.SPLIT_FULL)');
  for (const [more, want] of [[{ canvas: 'v' }, '"layout"'], [{ canvas: 'v', layout: 'side' }, '"layout"'],
                              [{ canvas: 'v', layout: 'split', cam: 'none' }, '"cam": "none"']])
    assert.ok(checkScene(ok(els, more)).some(b => b.includes(want)), JSON.stringify(more));
});

test('a say marker split over two words is named (it would show the asterisk on screen)', () => {
  const bad = checkScene(ok([{ k: 'say', x: 0, y: 0, words: [['Autor', 0.1], ['*bez', 0.2], ['redaktora*', 0.3]] }]));
  assert.ok(bad.some(b => b.includes('"*bez"')), bad.join('\n'));
  assert.deepEqual(checkScene(ok([{ k: 'say', x: 0, y: 0, words: [['*bez*', 0.2], ['[AI]', 0.3], ['~nie~', 0.4], ['!nic!', 0.5]] }])), []);
});

test('9:16 solo: a piece cut by the frame hides for that stop and comes back when a stop frames it', () => {
  const safe = { x: 60, y: 130, w: 960, h: 1010 };
  const narrow = { t: 0, x: 0, y: 0, z: 1 }, wide = { t: 5, x: -100, y: -400, z: 0.4, move: 1 };
  const inside = { x: 100, y: 200, w: 400, h: 100 }, cut = { x: 100, y: 400, w: 1800, h: 100 };
  const [a, b] = soloKeys([inside, cut], [narrow, wide], 8, safe);
  assert.equal(a, null);                                   // always fits: never animated
  assert.deepEqual(b, [[0, 0], [4.75, 0], [5, 1], [8, 1]]);   // hidden while cut, fades in at the end of the move to the whole picture
  const [c] = soloKeys([cut], [wide, { t: 6, x: 0, y: 0, z: 1, move: 1 }], 8, safe);
  assert.deepEqual(c, [[0, 1], [5, 1], [5.25, 0], [8, 0]]);   // fades out as the camera starts moving in
  assert.equal(typeof new Function(`return ${soloKeys.toString()}`)(), 'function');
});

test('only a 9:16 scene asks for solo', () => {
  const els = [{ k: 'chip', id: 'a', x: 100, y: 100, text: 'x', at: 0.1 }];
  assert.match(scene({ id: 'v', type: 'scene', dur: 3, els, canvas: 'v', layout: 'corner' }, String, () => '<svg></svg>'), /data-solo="1"/);
  assert.doesNotMatch(scene({ id: 'h', type: 'scene', dur: 3, els }, String, () => '<svg></svg>'), /data-solo/);
});

test('a 16:9 side scene sits on a board right of the speaker, see-through elsewhere (Kamil 2026-11-05)', () => {
  const sp = ok([{ k: 'chip', id: 'c', x: 0, y: 0, text: 'exit 2' }], { layout: 'side' });
  assert.deepEqual(checkScene(sp), []);
  const safe = sceneSafe(sp);
  assert.ok(safe.x >= 1600 && safe.x + safe.w <= 2560 && safe.y + safe.h <= 1440, JSON.stringify(safe));  // right of the head (x <= 0.61 W)
  const h = scene(sp, esc, icon);
  assert.match(h, /class="scene side col"/);
  assert.match(h, /class="board" style="left:1640px/);
  assert.doesNotMatch(h, /class="blobs"/);
  // paper ink needs a paper board: dark on the see-through dark board was unreadable (long 2026-12-06 stills)
  const hp = scene({ ...sp, look: 'paper' }, esc, icon);
  assert.match(hp, /class="scene side col paper"/);
  assert.match(hp, /\.scene\.side\.paper \.board\{background:rgba\(244,243,238,\.76\)/);
  assert.match(hp, /\.scene\.side\.paper\{background-color:transparent\}/);  // the opaque paper sheet would hide the see-through board
  for (const [more, want] of [[{ layout: 'split' }, '"layout" = "side"'], [{ layout: 'side', cam: 'none' }, '"cam": "none" has no place']])
    assert.ok(checkScene(ok([{ k: 'chip', x: 0, y: 0, text: 'x' }], more)).some(b => b.includes(want)), want);
});

test('beside the speaker the pieces stack in one column in reading order; a scene with a line keeps its drawing', () => {
  // Kamil 2026-11-05: a wide row shrunk into the side field cannot be read on a phone: "większe i pionowo narysowane"
  const row = ok(['a', 'b', 'c', 'd'].map((t, i) => ({ k: 'chip', id: t, x: 120 + 400 * i, y: 500, text: `Zadanie ${i + 1}` })), { layout: 'side' });
  const h = scene({ ...row, els: [...row.els].reverse() }, esc, icon);
  assert.match(h, /class="scene side col"/);
  assert.ok(h.indexOf('Zadanie\u00a01') < h.indexOf('Zadanie\u00a04') && h.includes('Zadanie\u00a01'));  // left to right becomes top to bottom ("1" glued, keepTogether)
  const tied = scene({ ...row, els: [...row.els, { k: 'line', from: [10, 10], to: [400, 300], at: 1 }] }, esc, icon);
  assert.match(tied, /class="scene side"/);
});

test('a side column follows the newest pieces; the side scene is clipped to its board (2026-11-08 readability)', async () => {
  const { colFollow } = await import('../scene_lib.mjs');
  const cam = [{ t: 0, on: ['a'] }, { t: 2, on: ['a', 'b'] }, { t: 4, on: ['a', 'b'] }, { t: 6, on: '*' }];
  assert.deepEqual(colFollow(cam).map(s => s.on), [['a'], ['b'], ['a', 'b'], '*']);  // nothing new: the stop stays as it was
  const row = ok([{ k: 'chip', id: 'a', x: 120, y: 500, text: 'x' }], { layout: 'side' });
  assert.match(scene(row, esc, icon), /class="scene side col" style="clip-path:inset\(150px 100px 290px 1640px round 48px\)"/);
});

test('sceneFit takes a piece the framing would cut into the framing, down to 0.85 of the zoom; past that the piece hides for the stop (stills 2026-11-08)', () => {
  const el = (id, x, y, w = 200) => ({ dataset: { id }, offsetLeft: x, offsetTop: y, offsetWidth: w, offsetHeight: 100, classList: { contains: c => c === 'p' }, style: {} });
  const run = (pieces) => {
    const head = [];
    const world = { dataset: { cam: JSON.stringify([{ t: 0, on: ['b'], zmax: 1.8 }, { t: 4, on: '*' }]), dur: '8' }, querySelectorAll: () => pieces, style: {},
      parentElement: { classList: { contains: () => false }, getBoundingClientRect: () => ({ width: 2560, height: 1440 }) } };
    globalThis.document = { querySelector: () => world, createElement: () => ({ textContent: '' }), head: { appendChild: s => head.push(s) } };
    globalThis.getComputedStyle = () => ({ clipPath: 'none' });
    try { return [sceneFit({ x: 110, y: 100, w: 1800, h: 1240 }, camKeyframes.toString(), soloKeys.toString(), null, null, frameStops.toString()), head, pieces]; }
    finally { delete globalThis.document; delete globalThis.getComputedStyle; }
  };
  // framing "b" alone at 1.8 shows world x 1039..2461: "c" at 2350..2550 would be cut, so the camera takes it in (z 1800/1150)
  const [near] = run([el('a', 100, 100), el('b', 1500, 900), el('c', 2350, 900)]);
  assert.ok(Math.abs(near[0].z - 1800 / 1150) < 1e-9, `z ${near[0].z}`);
  // a wide neighbour would need z 0.95 (< 0.85 of 1.8): the camera keeps 1.8 and that piece fades out for the stop
  const [far, head, pieces] = run([el('a', 100, 100), el('b', 1500, 900), el('c', 2300, 900, 1000)]);
  assert.equal(far[0].z, 1.8);
  assert.match(head[0].textContent, /@keyframes solo_2\{0\.000%\{opacity:0\}/);
  assert.match(pieces[2].style.animation, /^solo_2 8s linear both$/);
});

test('sceneFit measures a piece with the label that sticks out of it (node "Księgarnia", 2026-11-08)', () => {
  const label = { offsetWidth: 300, offsetHeight: 50, offsetLeft: -90, offsetTop: 130, offsetParent: null };
  const node = { dataset: { id: 'n' }, offsetLeft: 1000, offsetTop: 500, offsetWidth: 120, offsetHeight: 120, classList: { contains: () => true }, style: {}, querySelectorAll: () => [label] };
  label.offsetParent = node;
  const world = { dataset: { cam: JSON.stringify([{ t: 0, on: ['n'], zmax: 1, pad: 0 }]), dur: '4' }, querySelectorAll: () => [node], style: {} };
  globalThis.document = { querySelector: () => world, createElement: () => ({ textContent: '' }), head: { appendChild: () => {} } };
  try {
    const safe = { x: 0, y: 0, w: 2560, h: 1440 }, [st] = sceneFit(safe, camKeyframes.toString(), null, null, null, frameStops.toString());
    assert.equal(st.x, 1000 - 90 + 300 / 2 - 1280);  // centred on icon + label (910..1210), not the icon alone (1000..1120)
    assert.equal(st.y, 500 + 180 / 2 - 720);
  } finally { delete globalThis.document; }
});

test('frameStops in Node: a stop frames its piece plus the one still being read; a piece read 3 s ago drops out; sceneFit without its source throws', () => {
  const pieces = [{ id: 'a', x: 0, y: 0, w: 200, h: 100, at: 1 }, { id: 'b', x: 1000, y: 0, w: 200, h: 100, at: 2.5 }, { id: 'c', x: 0, y: 600, w: 200, h: 100, at: 6 }];
  const { frame, centre } = frameStops(pieces, { x: 0, y: 0, w: 1920, h: 1080 }, null);
  assert.deepEqual(frame({ t: 3, on: ['b'] }).keep, [0, 1]);  // a came in 2 s before: still being read, stays framed
  assert.deepEqual(frame({ t: 6.5, on: ['c'] }).keep, [2]);   // a and b came in > 2.9 s before: the camera may leave them
  assert.deepEqual(centre(['c'], 6.5).box, [0, 600, 200, 700]);
  assert.throws(() => sceneFit({ x: 0, y: 0, w: 10, h: 10 }, camKeyframes.toString(), null), /frameStops/);
});

test('term: "out_start" starts the output, "out_at" makes the terminal leave; "out_at" alone keeps doing both (old specs)', () => {
  const term = more => scene(ok([{ k: 'term', id: 't', x: 0, y: 0, cmd: 'ls', out: ['a'], ...more }]), esc, icon);
  const delays = h => [...h.matchAll(/class="ol"[^>]*animation:\S+ \S+ ([\d.]+)s both/g)].map(m => m[1]);
  assert.deepEqual(delays(term({ out_start: 1.5, out_at: 4 })), ['1.50']);  // output at 1.5, leaves at 4
  assert.match(term({ out_start: 1.5, out_at: 4 }), /4\.00s forwards/);
  assert.deepEqual(delays(term({ out_at: 4 })), ['4.00']);  // legacy: out_at is the output start too
  assert.deepEqual(checkScene(ok([{ k: 'term', x: 0, y: 0, cmd: 'ls', out_start: 9 }])).length, 1);  // out_start is a time 0..dur
});

test('term: "out_start" after "out_at" is named (the output would start after the terminal left)', () => {
  const t = out_start => checkScene(ok([{ k: 'term', id: 't', x: 0, y: 0, cmd: 'ls', out: ['a'], out_start, out_at: 3 }]));
  assert.ok(t(4).some(b => b.includes('"out_start"')), t(4).join('\n'));
  assert.ok(!t(1.5).some(b => b.includes('"out_start"')));
});

test('sceneFit skips a span wrapped over two lines (a swept part of a post): its box is not the piece (2026-12-01)', () => {
  const wrapped = { offsetWidth: 900, offsetHeight: 50, offsetLeft: 300, offsetTop: 100, offsetParent: null, getClientRects: () => [{}, {}] };
  const line = { offsetWidth: 600, offsetHeight: 50, offsetLeft: 0, offsetTop: 100, offsetParent: null, getClientRects: () => [{}] };
  const post = { dataset: { id: 'p' }, offsetLeft: 100, offsetTop: 200, offsetWidth: 680, offsetHeight: 300, classList: { contains: () => true }, style: {}, querySelectorAll: () => [wrapped, line] };
  wrapped.offsetParent = post; line.offsetParent = post;
  const world = { dataset: { cam: JSON.stringify([{ t: 0, on: ['p'], zmax: 1.8, pad: 0 }]), dur: '4' }, querySelectorAll: () => [post], style: {} };
  globalThis.document = { querySelector: () => world, createElement: () => ({ textContent: '' }), head: { appendChild: () => {} } };
  try {
    const [st] = sceneFit({ x: 0, y: 0, w: 960, h: 930 }, camKeyframes.toString(), null, null, null, frameStops.toString());
    assert.ok(Math.abs(st.z - 960 / 680) < 1e-9, `z ${st.z}`);  // framed on the card (680), not card + the wrapped span (1200)
  } finally { delete globalThis.document; }
});

test('"no_fade_in": the scene root is opaque on frame 0 (the first card of a short), side clip kept', () => {
  const els = [{ k: 'chip', id: 'c', x: 0, y: 0, text: 'x' }];
  assert.deepEqual(checkScene(ok(els, { no_fade_in: true })), []);
  assert.match(scene(ok(els, { no_fade_in: true }), esc, icon), /<div class="scene[^"]*" style="animation:none">/);
  assert.doesNotMatch(scene(ok(els), esc, icon), /<div class="scene[^"]*" style=/);
  assert.match(scene(ok(els, { no_fade_in: true, layout: 'side' }), esc, icon), /<div class="scene side[^"]*" style="clip-path:inset\([^"]+\);animation:none">/);
});

test('a quote marker never starts before its text has come in (Kamil 2026-12-04)', () => {
  const q = sw => scene(ok([{ k: 'quote', id: 'q', x: 0, y: 0, t: 'Tak orzekł *Sąd*', at: 2, sweep_at: sw }]), esc, icon);
  assert.match(q(2.16), /scsweep [^"]*? 2\.98s both/);  // written on from 2.4 s: 14 letters / 24 per s
  assert.match(q(3.1), /scsweep [^"]*? 3\.10s both/);
});

test('a code mark never starts before its phrase is typed (Kamil 2026-12-04)', () => {
  const c = mt => scene(ok([{ k: 'code', id: 'c', x: 0, y: 0, lang: 'txt', at: 0, type_at: 1, cps: 10, lines: ['abc dosłowny'], mark: [[mt, 0, 'dosłowny']] }]), esc, icon);
  assert.match(c(0.5), /class="cdm"[^>]*scgrow \.35s [^"]*? 2\.20s both/);  // 1 + 4/10 + 8/10
  assert.match(c(3), /class="cdm"[^>]*scgrow \.35s [^"]*? 3\.00s both/);
});

test('text [x] = serif words on a growing band of the tone (clone test 2026-12-05); *x* stays the accent colour', () => {
  const h = scene(ok([{ k: 'text', id: 't', x: 0, y: 0, t: '*5* design skills [for gorgeous sites]', tone: 'orange', at: 1 }]), esc, icon);
  assert.match(h, /<b>5<\/b> design skills <span class="tband"><i class="tbg" style="background:#ff8a3d;animation:scgrow .4s [^"]* 1\.20s both"><\/i><em>for gorgeous sites<\/em><\/span>/);
  assert.doesNotMatch(scene(ok([{ k: 'text', id: 't', x: 0, y: 0, t: 'plain' }]), esc, icon), /tband"/);
});

test('fan: one dealt card per entry, long words break with a hyphen, its CSS only in a scene with a fan', () => {
  const sp = ok([{ k: 'fan', id: 'f', x: 60, y: 300, w: 940, at: 0.5, cards: [{ text: 'Impeccable', icon: 'zap' }, { text: 'Better UI' }, { text: 'Taste' }] }]);
  assert.deepEqual(checkScene(sp), []);
  const h = scene(sp, esc, icon);
  assert.equal((h.match(/class="fc"/g) || []).length, 3);
  assert.match(h, /animation:fandeal .55s \S+ 0\.50s both/);
  assert.match(h, /animation:fandeal .55s \S+ 0\.68s both/);  // the next card one step later
  assert.match(h, /@keyframes fandeal/);
  assert.doesNotMatch(h, /Better&shy;/);  // a word that fits is not broken (kt glues "UI" on with a no-break space)
  assert.doesNotMatch(scene(ok([{ k: 'chip', id: 'c', x: 0, y: 0, text: 'x' }]), esc, icon), /fandeal/);
  for (const cards of [[], [{ text: 'a' }], Array(7).fill({ text: 'a' }), [{ text: 'a' }, null]])
    assert.ok(checkScene(ok([{ k: 'fan', id: 'f', x: 0, y: 0, cards }])).some(b => b.includes('"cards" = 2-6')), JSON.stringify(cards));
});

test('fan flip: dealt face down with the big number, each card turns on its flip_at (morenicksaraev1)', () => {
  const sp = ok([{ k: 'fan', id: 'f', x: 60, y: 300, w: 940, at: 0, flip: true, cards: [{ text: 'A', flip_at: 2 }, { text: 'B' }] }]);
  assert.deepEqual(checkScene(sp), []);
  const h = scene(sp, esc, icon);
  assert.equal((h.match(/class="fb"/g) || []).length, 2);
  assert.match(h, /fanflip .5s \S+ 2\.00s both/);
  assert.match(h, /fanbackoff .01s linear 2\.25s forwards/);
  assert.match(h, /fanflip .5s \S+ 1\.16s both/);  // default: after the deal (2 x 0.18 + 0.5) + 0.3 per card
  assert.doesNotMatch(scene(ok([{ k: 'fan', id: 'f', x: 60, y: 300, w: 940, cards: [{ text: 'A' }, { text: 'B' }] }]), esc, icon), /class="fb"/);
  assert.match(checkScene(ok([{ k: 'fan', id: 'f', x: 60, y: 300, w: 940, flip: 1, cards: [{ text: 'A' }, { text: 'B' }] }])).join(), /"flip" = true/);
});

test('bg "flow": grid + aurora + three sliding waves behind the world; a scene without it stays without its CSS (NOTES_LOG 111)', () => {
  const els = [{ k: 'chip', id: 'c', x: 0, y: 0, text: 'bramka' }];
  const sp = ok(els, { look: 'paper', bg: 'flow' });
  assert.deepEqual(checkScene(sp), []);
  const h = scene(sp, esc, icon);
  assert.match(h, /class="scene paper bggrid"/);
  assert.match(h, /<div class="flowbg"><i class="au au1"><\/i><i class="au au2"><\/i>/);
  assert.equal((h.match(/class="fw fw\d"/g) ?? []).length, 3);
  assert.ok(h.indexOf('class="flowbg"') < h.indexOf('class="world"'), 'behind the world: the camera never moves it');
  assert.match(h, /@keyframes flwd/);
  const plain = scene(ok(els, { look: 'paper', bg: 'grid' }), esc, icon);
  assert.doesNotMatch(plain, /flowbg|flwd|flau1/);
  assert.ok(checkScene(ok(els, { bg: 'waves' })).some(b => b.includes('"bg" one of')));
});

test('code / term: a typed line keeps its full width from the start, so the card is framed at its final size (NOTES_LOG 113)', () => {
  const h = scene(ok([{ k: 'code', id: 'k', x: 0, y: 0, w: 480, lang: 'py', title: 'AI pisze program', lines: ['def wyslij(form):', "    return 'ok'"] }], { look: 'paper' }), esc, icon);
  assert.match(h, /<div class="cdl" style="min-width:17ch">/);
  assert.match(h, /<div class="cdl" style="min-width:15ch">/);
  const t = scene(ok([{ k: 'term', id: 't', x: 0, y: 0, cmd: 'npm test' }]), esc, icon);
  assert.match(t, /<div class="cl" style="min-width:10ch">/);
});

test('flow "back": the way back is drawn under the row from a later step to an earlier one, with its words (NOTES_LOG 116)', () => {
  const fl = { k: 'flow', id: 'f', x: 0, y: 0, dir: 'row', steps: [{ text: 'AI', at: 0 }, { text: 'bramka', at: 0.2 }, { text: 'gotowe', at: 0.4 }] };
  const sp = ok([{ ...fl, back: [{ at: 1.5, from: 1, to: 0, text: 'do poprawek' }] }], { look: 'paper' });
  assert.deepEqual(checkScene(sp), []);
  const h = scene(sp, esc, icon);
  assert.match(h, /<div class="fbk" style="width:1160px">/);
  assert.match(h, /path d="M580 14 L580 64 Q580 104 540 104 L190 104 Q150 104 150 64 L150 20"/);  // under step 1 back to step 0
  assert.match(h, /animation:scdraw 0\.70s [^"]+ 1\.50s forwards/);
  assert.match(h, /class="fbt" style="left:365px[^"]*">do.poprawek</);
  const bad = b => checkScene(ok([{ ...fl, ...b }], { look: 'paper' })).join('\n');
  assert.match(bad({ back: [{ at: 1, from: 0, to: 1 }] }), /"back" = /);  // forward is not back
  assert.match(bad({ back: [{ at: 1, from: 2, to: 0 }], dir: 'col' }), /under a row/);
  assert.doesNotMatch(scene(ok([fl], { look: 'paper' }), esc, icon), /class="fbk"/);
});

test('term: "hl_at" lights only its "hl" lines, not the whole terminal (D3 2026-12-05: the dark box turned maroon)', () => {
  const h = scene(ok([{ k: 'term', id: 't', x: 0, y: 0, cmd: 'ls', out: ['a', 'b'], hl: [1], hl_at: 2, tone: 'bad' }]), esc, icon);
  assert.doesNotMatch(h, /class="ghl"/);
  assert.equal((h.match(/class="rhl"/g) || []).length, 1);  // the one hl line
  const chip = scene(ok([{ k: 'chip', id: 'c', x: 0, y: 0, text: 'x', hl_at: 1 }]), esc, icon);
  assert.match(chip, /class="ghl"/);  // other pieces keep the whole-box highlight
});

test('a 9:16 card opens on its first frame: pieces in by OPEN_S are drawn in their end state, later ones come in (finale 05 frame sheet)', () => {
  const prop = at => ({ k: 'prop', id: `p${at}`, x: 0, y: 300, w: 200, svg: '<svg viewBox="0 0 10 10"></svg>', at,
    acts: [{ do: 'enter', from: 'left', at, d: 0.45 }, { do: 'shake', at: 1.0 }] });
  const els = [{ k: 'head', id: 'h', x: 0, y: 0, w: 900, title: 'Tytuł karty', at: 0 }, prop(0), prop(0.5)];
  const v = scene(ok(els, { canvas: 'v', layout: 'split_full' }), esc, icon), h = scene(ok(els), esc, icon);
  const delays = html => [...html.matchAll(/class="pi" style="animation:[^"]*? (-?[\d.]+)s both/g)].map(m => +m[1]);
  assert.ok(delays(v).filter(d => d < -9).length >= 2, `the head and the first prop: entrance already played (${delays(v)})`);
  assert.ok(delays(v).includes(0.5), 'a piece at 0.5 s still comes in at its time');
  assert.ok(!delays(h).some(d => d < 0), '16:9: every piece comes in at its time');
  const hidden = html => (html.match(/@keyframes pa[^{]*\{0\.000%\{[^}]*opacity:0[;}]/g) ?? []).length;  // a prop that starts unseen
  assert.equal(hidden(h), 2, 'both props slide in on 16:9');
  assert.equal(hidden(v), 1, 'the opening prop stands from frame 0 (its "enter" act dropped), the later one slides in');
  const late = { ...prop(0), id: 'q', acts: [{ do: 'shake', at: 1.0 }, { do: 'enter', from: 'left', at: 0, d: 0.45 }] };  // enter not first
  assert.throws(() => scene(ok([late], { canvas: 'v', layout: 'split_full' }), esc, icon), /"enter" only as the first act/, 'so acts[0] is the only place an opening enter can be');
});

test('pieceTimes: a still waits for flow steps, prop acts and timed lists, not only "at" (long 2026-12-06 stills)', () => {
  assert.deepEqual(pieceTimes({ k: 'flow', at: 1.2, steps: [{ at: 1.2 }, { at: 7.36 }], lit: [[8.58, 2]], packet: [[14.04, 1]] }), [1.2, 1.2, 7.36, 8.58, 14.04]);
  assert.deepEqual(pieceTimes({ k: 'prop', at: 0, acts: [{ do: 'enter', at: 0 }, { do: 'prep3', at: 13.05 }] }), [0, 0, 13.05]);
  assert.deepEqual(pieceTimes({ k: 'big', at: 0.81, set: [[9.83, 'x']], words: [['a', 2.5]] }), [0.81, 2.5, 9.83]);
  assert.deepEqual(pieceTimes({ k: 'chip' }), []);
});

test('a light tone written on paper is mixed toward the ink; dark tones and fills stay (long 2026-12-06 faint headlines)', () => {
  assert.equal(ink({ tone: 'warn' }, '#f5b84a', true), 'color-mix(in srgb, #f5b84a 60%, #16181d)');
  assert.equal(ink({}, 'var(--acc)', true), 'color-mix(in srgb, var(--acc) 60%, #16181d)');  // no tone = acc
  assert.equal(ink({ tone: 'bad' }, '#ff5f57', true), '#ff5f57');  // the shorts' ok/bad headlines unchanged
  assert.equal(ink({ tone: 'ok' }, '#3ecf8e', true), '#3ecf8e');
  assert.equal(ink({ tone: 'warn' }, '#f5b84a', false), '#f5b84a');  // dark look: the tone as it was
});

test('a big sub leaves with the first title at the first "set" swap, never stays under a later value', () => {
  const big = (e) => scene({ id: 'b', type: 'scene', dur: 9, els: [{ k: 'big', id: 'h', x: 0, y: 0, t: 'Mój Obsidian', sub: 'baza notatek', ...e }] }, String, () => '<svg></svg>');
  const sub = (html) => html.match(/<div class="bgs"[^>]*>/)[0];
  assert.match(sub(big({ set: [[3.3, 'Baza notatek']] })), /animation:scfadeout[^"]* 3\.30s forwards/);
  assert.doesNotMatch(sub(big({})), /animation/);  // no swap: the sub is the title's own line for the whole card
});

test('a big "set" change never shows two titles at once: the old value and the sub are gone under the flash', () => {
  // long 2026-12-06 94.0-94.4 s: "Dwie" wrote over a fading "Do filmu AI przejrzało" and the sub "dwie rzeczy" faded under it
  const html = scene({ id: 'b', type: 'scene', dur: 12, els: [{ k: 'big', id: 'h', x: 0, y: 0, t: 'Do filmu AI przejrzało', sub: 'dwie rzeczy',
    set: [[1.78, 'Dwie rzeczy']] }] }, String, () => '<svg></svg>');
  const out = [...html.matchAll(/scfadeout ([.\d]+)s [^"]*? 1\.78s forwards/g)].map(x => Number(x[1]));
  assert.equal(out.length, 2);  // the first title and its sub
  for (const d of out) assert.ok(d <= 0.1, `gone in ${d} s, not under the 0.9 s flash`);
  assert.match(html, /class="wro" style="animation:scfade \.12s linear 1\.78s both">Dwie</);  // the new one writes on as before
});

test('a big "set" writes each value on when it is said, in one cell, with its marker after it', () => {
  const big = (e) => scene({ id: 'b', type: 'scene', dur: 20, els: [{ k: 'big', id: 'h', x: 0, y: 0, at: 1, t: 'Jak nie wierzyć', ...e }] }, String, () => '<svg></svg>');
  const html = big({ set: [[3, 'kiedy pisze gotowe?'], [6, 'Poproś o dowód']] });
  const vals = html.match(/<span class="swv"[^>]*>/g);
  assert.equal(vals.length, 3);  // one cell: the values take turns, the box keeps its footprint
  assert.match(vals[0], /scfadeout[^"]* 3\.00s forwards/);  // the first leaves as the second starts
  assert.equal(vals[2], '<span class="swv">');  // the last stays
  assert.match(html, /<span class="wro" style="animation:scfade \.12s linear 6\.00s both">Poproś<\/span>/);  // written when said
  assert.match(html, /<span class="wro" style="animation:scfade \.12s linear 1\.20s both">Jak<\/span>/);  // the first with the piece
  assert.match(html, /class="qch" style="--qc:[^;]+;animation:scsweep \.4s .*\) 6\.58s both"/);  // marker once "Poproś o dowód" is written (14 letters / 24 cps)
  assert.equal(html.match(/class="swf"/g).length, 2);  // the lime flash of each change, as in every swap
  assert.ok(!big({ set: [[3, 'kiedy pisze gotowe?']], flash: false }).includes('class="swf"'));  // "flash": false: none (S1 2026-12-13)
  const whole = big({ set: [[3, 'kiedy pisze gotowe?']], write: false, write_why: 'a label read at once' });
  assert.ok(!whole.includes('class="wro"'));  // "write": false keeps each value whole (pg-review code-1)
  assert.match(whole, />kiedy pisze gotowe\?<\/span>/);
});

test('yt: the watch page of the film, scrolled down to the comments (Kamil 2026-12-14, NOTES_LOG 211)', async () => {
  const { checkScene, scene, pieceTimes, shiftPiece, plComments, YT, KINDS } = await import('../scene_lib.mjs');
  const yt = { k: 'yt', id: 'strona', x: 0, y: 0, at: 0, title: 'Ile kosztuje AI?', channel: 'Kamil Jan', scroll_at: 2, t: 'Nagraj film o *AI w biurze*', type_at: 3.2, send_at: 4.5,
    msgs: [{ name: 'Marta', t: 'Ja też: *AI w biurze*', at: 6, likes: '14' }] };
  const sp = { id: 'y', type: 'scene', look: 'paper', dur: 10, els: [yt] };
  assert.ok(KINDS.includes('yt'));
  assert.deepEqual(checkScene(sp), []);
  const html = scene(sp, s => String(s), () => '<svg></svg>');
  assert.match(html, /class="ytp" style="width:1100px;height:880px"/);
  assert.match(html, /ytscroll 0\.9s[^"]* 2\.00s both/, 'the page scrolls on scroll_at');
  assert.ok(html.indexOf('class="ytv"') < html.indexOf('class="ytk"'), 'the film is above the comments');
  assert.match(html, /Dodaj komentarz…/); assert.match(html, /ytnew \.4s ease-out 4\.50s both/, 'the sent comment lands as a row');
  assert.match(html, /<span class="ytq"[^>]*>AI w biurze<\/span>/);
  // placeholder and typed comment are two values of one cell (.swv): scene_check reads them one after another, not as an overprint
  assert.match(html, /<span class="ph swv" style="animation:scfadeout \.1s 3\.20s forwards">Dodaj komentarz…<\/span><span class="swv"/);
  assert.match(html, /<b><span>[^<]+<\/span><small>[^<]*<\/small><\/b>/, 'likes sit on the name line, so three rows fit at 40 px');
  assert.doesNotMatch(html.match(/\.yt[a-z]*\{[^}]*\}/g).join(''), /font(-size)?:[^;}]*\b([1-3]\d)px/, 'no text of the page under 40 px');
  assert.deepEqual(pieceTimes(yt).sort((a, b) => a - b), [0, 2, 3.2, 4.5, 6]);
  const moved = shiftPiece(yt, 1);
  assert.deepEqual([moved.at, moved.scroll_at, moved.type_at, moved.send_at, moved.msgs[0].at], [1, 3, 4.2, 5.5, 7]);
  const bad = over => checkScene({ ...sp, els: [{ ...yt, ...over }] }).join('; ');
  assert.match(bad({ scroll_at: 0.1 }), /the film is seen first/);
  assert.match(bad({ type_at: 2.3 }), /after the page has scrolled/);
  assert.match(bad({ send_at: 3.4 }), /after the comment is typed/);
  assert.match(bad({ msgs: [yt.msgs[0], yt.msgs[0], yt.msgs[0]] }), /do not fit the page/);
  assert.match(bad({ title: '' }), /"title"/);
  assert.match(bad({ msgs: [{ ...yt.msgs[0], avatar: 'https://x.example/a.png' }] }), /"avatar" = a file/);
  assert.equal(bad({ msgs: [{ ...yt.msgs[0], avatar: 'file:///w/a.png' }] }), '');
  assert.deepEqual([1, 2, 5, 12, 22, 104].map(plComments), ['komentarz', 'komentarze', 'komentarzy', 'komentarzy', 'komentarze', 'komentarze']);
  assert.equal(YT.max_msgs, 3);
});

test('phone: a drawn phone with real screenshots of his app, swiped on his words (Kamil 2026-12-14, NOTES_LOG 212)', async () => {
  const { checkScene, scene, pieceTimes, shiftPiece, PHONE, KINDS } = await import('../scene_lib.mjs');
  const ph = { k: 'phone', id: 'telefon', x: 0, y: 0, at: 0, shots: ['file:///w/shots/tablica.png', 'file:///w/shots/kalendarz.png', 'file:///w/shots/ai.png'], show: [[1.2, 1], [2.4, 2]] };
  const sp = { id: 'p', type: 'scene', look: 'paper', dur: 6, els: [ph] };
  assert.ok(KINDS.includes('phone'));
  assert.deepEqual(checkScene(sp), []);
  const html = scene(sp, s => String(s), () => '<svg></svg>');
  assert.match(html, new RegExp(`class="phn" style="width:${PHONE.w}px;height:${Math.round(PHONE.w * PHONE.ratio)}px"`));
  assert.equal((html.match(/<img src="file:\/\/\/w\/shots\//g) ?? []).length, 3, 'three real screens, none drawn');
  assert.match(html, /kalendarz\.png" alt="" style="animation:phswipe 0\.45s[^"]* 1\.20s both"/, 'the second screen swipes in on its word');
  assert.deepEqual(pieceTimes(ph).filter(Number.isFinite).sort((a, b) => a - b), [0, 1.2, 2.4]);
  assert.deepEqual(shiftPiece(ph, 1).show, [[2.2, 1], [3.4, 2]]);
  const bad = over => checkScene({ ...sp, els: [{ ...ph, ...over }] }).join('; ');
  assert.match(bad({ shots: [] }), /real screenshots of the app/);
  assert.match(bad({ shots: ['tablica.png'] }), /real screenshots of the app/);
  assert.match(bad({ show: [[1.2, 3]] }), /shot index/);
  assert.match(bad({ show: [[1.2, 1], [1.3, 2]] }), /apart or more/);
  assert.match(bad({ show: [[1.2, 2], [2.4, 1]] }), /growing/);  // the first of the two would never be seen: it lies under the second
  assert.match(bad({ w: 200 }), /nobody can read/);
});
