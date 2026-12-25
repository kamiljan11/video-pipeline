// explainer pieces, "set", "look": "paper" and "cam": "grow" (style/REF-shorts-arjay.md, 2026-11-16)
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkScene, codeHtml, frameStops, GROW_ALONE, scene, sceneFit, camKeyframes, soloKeys, oneMouse } from '../scene_lib.mjs';
import { attached, place } from '../anchor_lib.mjs';

const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
const icon = n => `<svg data-i="${n}"></svg>`;
const sc = (els, more = {}) => ({ id: 'x', type: 'scene', dur: 10, els, ...more });
const table = { k: 'table', id: 't', x: 0, y: 0, title: 'products', cols: ['id', 'description', 'version'],
  rows: [['41', 'Red kettle', '3'], ['42', 'Blue mug', '5']], at: 0.5, state: [[3, 1, 'bad'], [5, 1, 'off']], set_cell: [[4, 1, 2, '6']] };

test('a scene without the new keys has none of the new CSS (finished films draw byte for byte as before)', () => {
  const h = scene(sc([{ k: 'chip', x: 0, y: 0, text: 'a' }]), esc, icon);
  assert.ok(!h.includes('.scene .sw{') && !h.includes('.scene.paper{') && !h.includes('data-growz'));
});

test('table: real rows come in one by one, a row lights up and goes back, a cell changes its value with a flash', () => {
  assert.deepEqual(checkScene(sc([table])), []);
  const h = scene(sc([table]), esc, icon);
  assert.ok(h.includes('.scene .trw{'), 'explainer CSS in');
  assert.equal((h.match(/class="trw td"/g) || []).length, 2);
  assert.match(h, /class="tst bad" style="animation:scfade \.25s [^"]* 3\.00s both,scfadeout \.2s 5\.00s forwards"/);
  assert.ok(!h.includes('tst off'), '"off" ends the light, it draws nothing');
  assert.match(h, /<i class="swf" style="animation:scflash \.9s [^"]* 4\.00s both"><\/i><span class="swv" style="animation:scswin \.32s [^"]* 4\.00s both">6<\/span>/);
  assert.match(h, /<span class="swv" style="animation:scfadeout \.3s ease-in 4\.00s forwards">5<\/span>/);
});

test('table: bad rows, cells and states are named', () => {
  const bad = checkScene(sc([{ ...table, rows: [['1', '2']], state: [[3, 5, 'red']], set_cell: [[4, 0, 9, 'x']] }]));
  assert.ok(bad.some(b => b.includes('"rows"')));
  assert.ok(bad.some(b => b.includes('"state"')));
  assert.ok(bad.some(b => b.includes('"set_cell"')));
  const flat = checkScene(sc([{ ...table, state: [5], set_cell: ['x'] }]));  // a named problem, not a TypeError
  assert.ok(flat.some(b => b.includes('"state" entries are lists')) && flat.some(b => b.includes('"set_cell" entries are lists')));
});

test('code: lines type at 1ch per character, keywords coloured, a mark grows under the phrase it names', () => {
  const code = { k: 'code', x: 0, y: 0, lang: 'sql', lines: ['UPDATE products', "WHERE id = 42 AND version = 5;"], at: 1, mark: [[6, 1, 'AND version = 5']] };
  assert.deepEqual(checkScene(sc([code])), []);
  const h = scene(sc([code]), esc, icon);
  assert.match(h, /--n:15;animation:sctype 0\.38s steps\(15\) 1\.30s both/);
  assert.match(h, /<i class="cdm" style="left:14ch;width:15ch;animation:scgrow \.35s [^"]* 6\.00s both"><\/i>/);
  assert.ok(checkScene(sc([{ ...code, mark: [[6, 1, 'nope']] }])).some(b => b.includes('"nope" is not on line 1')));
});

test('codeHtml: keywords, strings, numbers and comments, everything escaped', () => {
  assert.equal(codeHtml("SELECT 'a<b' -- x", 'sql', esc), '<span class="ck">SELECT</span> <span class="cs">\'a&lt;b\'</span> <span class="cc">-- x</span>');
  assert.equal(codeHtml('x = 3 # hi', 'sh', esc), 'x = <span class="cn">3</span> <span class="cc"># hi</span>');
  assert.equal(codeHtml('a // b', 'sql', esc), 'a // b', 'a // is not a SQL comment');
});

test('set: a chip, text, big number or stat changes on the word; not before it came in, not with count', () => {
  for (const e of [{ k: 'chip', text: 'v5' }, { k: 'text', t: 'v5' }, { k: 'big', t: '5' }, { k: 'stat', value: '5', label: 'v' }]) {
    const p = { ...e, x: 0, y: 0, at: 1, set: [[3, '6']] };
    assert.deepEqual(checkScene(sc([p])), [], e.k);
    // a big value is written on at its word (Kamil 2026-12-07, bigSwap), the others swing in
    assert.match(scene(sc([p]), esc, icon), e.k === 'big' ? /class="wro" style="animation:scfade [^"]* 3\.00s both">6</ : /scswin \.32s [^"]* 3\.00s both">6</, e.k);
    assert.ok(checkScene(sc([{ ...p, set: [[0.5, '6']] }])).length, `${e.k}: a value set before the piece came in`);
  }
  assert.ok(checkScene(sc([{ k: 'node', x: 0, y: 0, set: [[3, 'a']] }])).some(b => b.includes('"set" only on')));
  assert.ok(checkScene(sc([{ k: 'stat', x: 0, y: 0, label: 'a', count: { to: 9 }, set: [[3, 'a']] }])).some(b => b.includes('use one')));
});

test('tag: a callout with its leader line inside its own box (one DOM piece per spec piece)', () => {
  const h = scene(sc([{ k: 'tag', id: 'sam', x: 100, y: 500, text: 'Sam: "350 ml"', tone: 'blue', to: [400, 200], at: 2 }]), esc, icon);
  assert.equal((h.match(/class="p /g) || []).length, 1);
  assert.match(h, /<div class="p tag" data-id="sam" data-at="2\.00" style="left:100px;top:500px"><svg class="tagl"/);
  assert.match(h, /style="left:-100px;top:-500px/);
  assert.ok(checkScene(sc([{ k: 'tag', x: 0, y: 0, text: '' }])).some(b => b.includes('"text"')));
});

test('tag attached to a piece: the leader line ends at that box edge, facing the tag', () => {
  const e = { k: 'tag', x: 0, y: 400, text: 'a', to: 'row' };
  assert.ok(attached(e));
  const out = place(e, { row: { x: 100, y: 100, w: 200, h: 50 } }, { x: 0, y: 400, w: 100, h: 60 });
  assert.equal(out._to, 'row');
  assert.ok(out.to[1] >= 150 && out.to[1] <= 160, `ends under the row: ${out.to}`);
});

test('look paper: a class and its CSS; text drawn in ink, not white', () => {
  const h = scene(sc([{ k: 'text', x: 0, y: 0, t: 'a' }], { look: 'paper' }), esc, icon);
  assert.ok(h.includes('class="scene paper"') && h.includes('.scene.paper{'));
  assert.ok(h.includes('color:#16181d'));
  assert.ok(checkScene(sc([{ k: 'text', x: 0, y: 0, t: 'a' }], { look: 'neon' })).some(b => b.includes('"look"')));
});

test('look glow: a class and its CSS, flow discs coloured per step, the old look untouched', () => {
  const flow = { k: 'flow', id: 'f', x: 0, y: 0, steps: [{ text: 'a', icon: 'map' }, { text: 'b', icon: 'box' }] };
  const h = scene(sc([flow], { look: 'glow' }), esc, icon);
  assert.ok(h.includes('class="scene glow"') && h.includes('.scene.glow{') && h.includes('glowmarch'));
  const plain = scene(sc([flow], {}), esc, icon);
  assert.ok(!plain.includes('.scene.glow{') && !plain.includes('glowmarch'), 'a scene without the key carries none of it');
  assert.deepEqual(checkScene(sc([flow], { look: 'glow' })), []);
});

test('cam grow: one stop per entrance group, each framing only what is on screen, the first piece filling the area', () => {
  const pieces = [{ id: 'a', x: 0, y: 0, w: 400, h: 200, at: 0.5 }, { id: 'b', x: 0, y: 400, w: 400, h: 200, at: 3 },
    { id: 'c', x: 0, y: 800, w: 400, h: 200, at: 3.3 }, { id: 'l', x: 0, y: 0, w: 10, h: 900, ln: true }, { id: 'd', x: 600, y: 0, w: 400, h: 200, at: 6, gone: 8 }];
  const safe = { x: 0, y: 0, w: 1000, h: 1000 };
  const st = frameStops(pieces, safe, null).grow(10, 1.5);
  assert.deepEqual(st.map(s => s.t), [0, 3.05, 6.05, 8.05]);
  assert.deepEqual(st.map(s => s.keep), [[0], [0, 1, 2], [0, 1, 2, 4], [0, 1, 2]]);
  assert.equal(st[0].z, 1.5, 'one piece alone: capped at grow_zmax');
  assert.ok(st[1].z < st[0].z, 'the framing widens as pieces come in');
  assert.ok(st[1].move <= 0.55 && st[1].move >= 0.2);
  assert.ok(camKeyframes(st, 10).includes('scale(1.5)'));
});

test('cam grow: a word that grows on its verb gets its own stop at verb_at, framed wider for the 1.3x box', () => {
  const safe = { x: 0, y: 0, w: 1000, h: 1000 };
  const w = { id: 'w', x: 300, y: 300, w: 400, h: 100, at: 0.5 };
  const st = frameStops([{ ...w, grow: { at: 2, x: 240, y: 285, w: 520, h: 130 } }], safe, null).grow(6, 2.0);
  assert.deepEqual(st.map(s => s.t), [0, 2.05]);
  assert.ok(st[1].z < st[0].z, 'the frame widens when the word grows');
  assert.deepEqual(frameStops([w], safe, null).grow(6, 2.0).map(s => s.t), [0], 'no verb: no extra stop');
});

test('cam grow: checked and drawn', () => {
  const els = [{ k: 'chip', id: 'a', x: 0, y: 0, text: 'a', at: 0.5 }];
  assert.deepEqual(checkScene(sc(els, { cam: 'grow' })), []);
  assert.match(scene(sc(els, { cam: 'grow', grow_zmax: 1.2 }), esc, icon), /data-cam="&quot;grow&quot;" data-dur="10" data-growz="1\.2"/);
  assert.ok(checkScene(sc(els, { cam: 'grow', canvas_zoom: [{ t: 1, on: 'a' }] })).some(b => b.includes('"cam": "grow"')));
  assert.deepEqual(checkScene(sc(els, { cam: 'grow', layout: 'side' })), [], 'beside the speaker too (2026-12-14)');
  assert.ok(checkScene(sc(els, { grow_zmax: 9 })).some(b => b.includes('"grow_zmax"')));
});

test('grow_alone: one piece alone is framed up to GROW_ALONE.z with its own pad; two pieces and tied marks keep grow_zmax rules', () => {
  const els = [{ k: 'chip', id: 'a', x: 0, y: 0, text: 'a', at: 0.5 }];
  assert.deepEqual(checkScene(sc(els, { cam: 'grow', grow_alone: true })), []);
  assert.ok(checkScene(sc(els, { grow_alone: true })).some(b => b.includes('"grow_alone"')), 'only with cam grow');
  assert.ok(checkScene(sc(els, { cam: 'grow', grow_alone: 2 })).some(b => b.includes('"grow_alone"')), 'true, not a number');
  const h = scene(sc(els, { cam: 'grow', grow_alone: true }), esc, icon);
  assert.ok(h.includes(`data-growa="${GROW_ALONE.z} ${GROW_ALONE.pad}"`));
  assert.ok(!scene(sc(els, { cam: 'grow' }), esc, icon).includes('data-growa'));
  const safe = { x: 0, y: 0, w: 1000, h: 1000 };
  const a = { id: 'a', x: 0, y: 0, w: 300, h: 300, at: 0 }, b = { id: 'b', x: 0, y: 500, w: 300, h: 300, at: 4 };
  const st = frameStops([a, b], safe, null).grow(10, 1.5, GROW_ALONE);
  assert.equal(st[0].z, GROW_ALONE.z, 'alone: past grow_zmax');
  assert.ok(st[1].z <= 1.5, 'the second piece in: the usual framing');
  assert.ok(st[1].move >= 0.2 && st[1].move <= 0.55, 'the camera eases out as the next piece lands');
  assert.equal(frameStops([a, b], safe, null).grow(10, 1.5)[0].z, 1.5, 'without the option: grow_zmax');
  const mark = { id: 'm', x: 100, y: 100, w: 80, h: 80, at: 0.2, tied: true };  // a stamp / ring / cursor on the piece is not a second piece
  assert.equal(frameStops([a, mark, b], safe, null).grow(10, 1.5, GROW_ALONE)[0].z, GROW_ALONE.z);
  const big = { id: 'w', x: 0, y: 0, w: 900, h: 300, at: 0 };
  assert.ok(frameStops([big], safe, null).grow(10, 1.5, GROW_ALONE)[0].z < 1.2, 'a piece that already fills the width is not enlarged past the frame');
});

test('cam grow in the page: sceneFit builds the stops from the measured pieces', () => {
  const kids = [{ dataset: { id: 'a', at: '0.5' }, offsetLeft: 0, offsetTop: 0, offsetWidth: 400, offsetHeight: 200, querySelectorAll: () => [] },
    { dataset: { id: 'b', at: '3' }, offsetLeft: 0, offsetTop: 400, offsetWidth: 400, offsetHeight: 200, querySelectorAll: () => [] }];
  const style = {};
  const world = { dataset: { cam: '"grow"', dur: '10', growz: '1.5' }, querySelectorAll: () => kids, style, parentElement: null };
  const head = { appendChild() {} };
  global.document = { querySelector: () => world, createElement: () => ({}), head };
  try {
    const stops = sceneFit({ x: 0, y: 0, w: 1000, h: 1000 }, camKeyframes.toString(), soloKeys.toString(), null, null, frameStops.toString());
    assert.deepEqual(stops.map(s => s.t), [0, 3.05]);
    assert.equal(stops[0].z, 1.5);
    world.dataset.growa = `${GROW_ALONE.z} ${GROW_ALONE.pad}`;  // "grow_alone": the page hands the alone framing to the stops
    const alone = sceneFit({ x: 0, y: 0, w: 1000, h: 1000 }, camKeyframes.toString(), soloKeys.toString(), null, null, frameStops.toString());
    assert.ok(alone[0].z > 2 && alone[0].z <= GROW_ALONE.z, 'as large as the area lets it'); assert.ok(alone[1].z <= 1.5);
    assert.match(style.animation, /^cam_fit 10s linear both$/);
  } finally { delete global.document; }
});

test('a piece "size" is pixels: a scale like 1.3 is refused (it drew a 1 px icon, 2026-11-28)', () => {
  assert.ok(checkScene(sc([{ k: 'node', x: 0, y: 0, size: 1.3 }])).some(b => b.includes('"size" = pixels')));
  assert.ok(!checkScene(sc([{ k: 'node', x: 0, y: 0, size: 260 }])).some(b => b.includes('"size"')));
});

test('quote: serif card, the *starred* part gets a marker sweep on sweep_at; bad specs are named', () => {
  const q = { k: 'quote', id: 'q', x: 80, y: 300, at: 0.5, t: 'Ship it before it is *perfect*', by: 'Reid Hoffman', sweep_at: 2 };
  assert.deepEqual(checkScene(sc([q])), []);
  const h = scene(sc([q]), esc, icon);
  assert.ok(h.includes('.scene .qch{'), 'quote CSS in');
  // the quote writes itself on (writeOn, Kamil 2026-12-06): the sweep waits for its words, 0.9 + 28 letters / 24 = 2.07 s
  assert.match(h, /<span class="qch" style="--qc:[^;]+;animation:scsweep \.4s [^"]* 2\.07s both"><span class="wro"[^>]*>perfect<\/span><\/span>/);
  assert.match(h, /class="qcb">Reid Hoffman</);
  const plain = scene(sc([{ ...q, sweep_at: undefined }]), esc, icon);
  assert.match(plain, /scsweep \.4s [^"]* 2\.07s both/, 'default sweep: after the quote is written on (writeOn)');
  assert.match(checkScene(sc([{ ...q, t: 'open *half' }])).join(';'), /does not close/);
  assert.match(checkScene(sc([{ ...q, t: 'no star', sweep_at: 2 }])).join(';'), /"sweep_at" needs/);
  assert.match(checkScene(sc([{ ...q, hl_at: 2 }])).join(';'), /lights the whole card/);
  assert.match(checkScene(sc([{ ...q, t: '' }])).join(';'), /"t" = the quote/);
});

test('head: kicker in the accent, serif title, rule drawn, stat on the right; title required', () => {
  const h = { k: 'head', id: 'h', x: 70, y: 150, at: 0.1, kicker: 'Problem · 1 / 4', title: 'Faktury zjadały pół dnia', stat: '3 h', stat_sub: '/ mies.' };
  assert.deepEqual(checkScene(sc([h])), []);
  const html = scene(sc([h]), esc, icon);
  assert.ok(html.includes('.scene .hdk{'), 'header CSS in');
  assert.match(html, /class="hdk" style="color:[^"]+">Problem · 1 \/ 4</);
  assert.match(html, /class="hds" style="color:[^"]+">3 h<small>\/ mies\.<\/small>/);
  assert.match(html, /class="hdr-rule" style="background:[^;]+;animation:scgrow \.5s [^"]* 0\.35s both"/);
  assert.match(checkScene(sc([{ ...h, title: '' }])).join(';'), /"title" = what this screen is about/);
  assert.match(checkScene(sc([{ ...h, stat: 3 }])).join(';'), /"stat" is text/);
  const acc = scene(sc([{ ...h, title: 'AI *zmyśla*' }]), esc, icon);  // *part* = serif italic accent, no stars on screen
  assert.match(acc, /AI <em class="hda" style="color:[^"]+">zmyśla<\/em>/); assert.ok(!acc.includes('*zmyśla*'));
  assert.match(scene(sc([{ ...h, title: '*ab & cd*' }]), esc, icon), /<em class="hda"[^>]*>ab\s&amp;\scd<\/em>/);  // escaped first, then the accent
  assert.match(scene(sc([{ ...h, title: '5 * 3' }]), esc, icon), /class="hdt"[^>]*>5\s\*\s3</);  // a lone star stays a star
});

test('panel: white card with shadow, optional browser bar, screenshot and accent edge; bg grid on paper', () => {
  const p = { k: 'panel', id: 'p', x: 70, y: 170, w: 940, h: 720, at: 0.1, title: 'ksef.podatki.gov.pl', img: 'file:///tmp/shot.png', edge: true };
  const spec = sc([p], { look: 'paper', bg: 'grid' });
  assert.deepEqual(checkScene(spec), []);
  const html = scene(spec, esc, icon);
  assert.match(html, /class="scene paper bggrid"/);
  assert.match(html, /<div class="pnl" style="box-shadow:0 0 0 6px [^"]+"><div class="pnb"><i><\/i><i><\/i><i><\/i><span>ksef\.podatki\.gov\.pl<\/span><\/div><div class="pnv"><img class="pni" src="file:\/\/\/tmp\/shot\.png"/);
  assert.match(html, /\.pni\{flex:none;display:block;width:100%;height:auto\}/);  // full width, never the left edge cut
  assert.match(checkScene(sc([{ ...p, w: 0 }])).join(';'), /"w" and "h"/);
  assert.match(checkScene(sc([{ ...p, img: 'javascript:x' }])).join(';'), /"img" = a file:/);
  // crop: one detail zoomed to the card width (+ push-in from the whole page at crop_at)
  const z = scene(sc([{ ...p, crop: [0.5, 0.1, 0.25], crop_at: 1.2 }], { look: 'paper' }), esc, icon);
  assert.match(z, /class="pni" src="[^"]+" alt="" style="max-width:none;width:400%;margin-left:-200%;margin-top:-40%;animation:pnzoom \.8s [^"]+ 1\.2s both"/);
  assert.match(z, /@keyframes pnzoom\{from\{width:100%;margin-left:0;margin-top:0\}\}/);
  assert.deepEqual(checkScene(sc([{ ...p, crop: [0.5, 0.1, 0.25] }])), []);
  assert.match(checkScene(sc([{ ...p, crop: [0.8, 0, 0.3] }])).join(';'), /"crop" = \[x, y, w\]/);
  assert.match(checkScene(sc([{ ...p, crop: [0, 0, 0.3], img: undefined }])).join(';'), /"crop" needs "img"/);
  assert.match(checkScene(sc([{ ...p, crop_at: 1 }])).join(';'), /"crop_at" needs "crop"/);
});

test('post: social post / pinned comment / follow box with a swept part and a Follow -> Following flip', () => {
  const p = { k: 'post', id: 'q', x: 90, y: 300, at: 0.2, name: 'Kamil Jan', handle: '@kamiljan', kicker: 'Pinned comment', t: 'the *free repo* is below', likes: '1.2k', follow_at: 2 };
  const spec = sc([p], { look: 'paper' });
  assert.deepEqual(checkScene(spec), []);
  const html = scene(spec, esc, icon);
  assert.match(html, /<div class="psk">Pinned comment<\/div>/);
  assert.match(html, /class="psa"[^>]*>K<\/span>/);
  // written on word by word from 0.7 s; the sweep after the last letter (0.7 + 22 / 24 = 1.62 s)
  assert.match(html, /<span class="qch"[^>]*scsweep[^>]*1\.62s both"><span class="wro"[^>]*>free<\/span> <span class="wro"[^>]*>repo<\/span><\/span>/);
  assert.match(html, /class="psf"[^>]*scfadeout \.2s 2\.00s forwards">Follow<\/span><span class="psd"[^>]*scfade \.2s 2\.00s both"><\/span>/);
  assert.match(html, /\.psd::before\{content:'Following'\}/);
  assert.match(checkScene(sc([{ ...p, name: '' }])).join(';'), /"name" = who posted it/);
  assert.match(checkScene(sc([{ ...p, t: undefined, follow_at: undefined }])).join(';'), /needs "t"/);
  assert.match(checkScene(sc([{ ...p, t: 'open *star' }])).join(';'), /does not close/);
  assert.match(checkScene(sc([{ ...p, likes: 3 }])).join(';'), /"likes" is text/);
});

test('9:16 layout "full": screen only, the band runs down to the captions', async () => {
  const { sceneSafe } = await import('../scene_lib.mjs');
  const v = { k: 'chip', id: 'c', x: 100, y: 300, at: 0.2, text: 'x' };
  assert.deepEqual(checkScene({ id: 's', type: 'scene', canvas: 'v', layout: 'full', dur: 4, els: [v] }), []);
  assert.match(checkScene({ id: 's', type: 'scene', canvas: 'v', layout: 'side', dur: 4, els: [v] }).join(';'), /"split", "split_full" .*"corner" or "full"/);
  assert.deepEqual(sceneSafe({ canvas: 'v', layout: 'full' }), { x: 60, y: 130, w: 960, h: 1170 });
  assert.equal(sceneSafe({ canvas: 'v', layout: 'split' }).h, 930);
  assert.deepEqual(checkScene({ id: 's', type: 'scene', canvas: 'v', layout: 'split_full', dur: 4, els: [v] }), []);
  assert.equal(sceneSafe({ canvas: 'v', layout: 'split_full' }).h, 760);  // above the captions on the seam at y 960
});

test('oneMouse: a cursor without "gone" leaves when the next one comes in; the last stays, a set "gone" is kept, no cursor = same array', () => {
  const els = [{ k: 'big', t: 'x' }, { k: 'cursor', id: 'b', at: 2 }, { k: 'cursor', id: 'a', at: 0.2 }, { k: 'cursor', id: 'c', at: 4, gone: 5 }];
  const out = oneMouse(els);
  assert.deepEqual(out.map(e => e.gone), [undefined, 4, 2, 5]);
  assert.equal(els[1].gone, undefined, 'the spec is not changed');
  const one = [{ k: 'big', t: 'x' }, { k: 'cursor', id: 'a', at: 0.2 }];
  assert.equal(oneMouse(one), one);
});

test('head "hook": the title of a short drawn as the refs do: sans lines, the *part* on a tilted block of the tone; one part, no black box', () => {
  const sp = { type: 'scene', id: 'h', dur: 4, canvas: 'v', layout: 'split_full', look: 'paper', els: [{ k: 'head', id: 't', x: 0, y: 0, w: 900, hook: true, title: 'Nie mów AI, co myślisz: *będzie przytakiwać*', tone: 'bad', at: 0 }] };
  assert.deepEqual(checkScene(sp), []);
  const h = scene(sp, s => String(s), () => '<svg/>').replace(/\u00a0/g, ' ');  // kt() glues short Polish words with a hard space
  assert.ok(h.includes('class="hkt"') && h.includes('<span class="hkp">Nie mów AI, co myślisz:</span>'), 'the plain words on their own lines');
  assert.match(h, /<span class="hkb" style="background:[^"]+">będzie przytakiwać<\/span>|<span class="hkb" style="background:[^;]+;animation:[^"]+">będzie przytakiwać<\/span>/);
  assert.ok(!h.includes('class="hdr-rule"'), 'no header rule under a hook title');
  const bad = t => checkScene({ ...sp, els: [{ ...sp.els[0], ...t }] }).join(' ');
  assert.match(bad({ title: 'no part marked' }), /a "hook" title marks one \*part\*/);
  assert.match(bad({ title: '*two* marked *parts*' }), /marks one \*part\*/);
  assert.match(bad({ hook: 'yes' }), /"hook": true/);
  assert.match(bad({ title: undefined }), /"title" = what this screen/);  // pg-review: named, not a TypeError
});

test('a word marker is a light see-through tint, never the text colour itself (Kamil 2026-12-14: red on red, green on green merged)', () => {
  const q = { k: 'quote', id: 'q', x: 80, y: 300, at: 0.5, t: 'To jest *drogie*', tone: 'bad', sweep_at: 2 };
  const h = scene(sc([q]), esc, icon);
  const css = h.match(/\.scene \.qch\{[^}]*\}/)[0];
  assert.ok(!css.includes('linear-gradient(var(--qc)'), 'the marker does not paint the tone as is');
  assert.match(css, /--qm:color-mix\(in srgb,color-mix\(in srgb,var\(--qc\) (\d+)%,#fff\) (\d+)%,transparent\)/);
  const [, tint, alpha] = css.match(/var\(--qc\) (\d+)%,#fff\) (\d+)%/).map(Number);
  assert.ok(tint <= 50 && alpha <= 50, `tone ${tint} % in white, ${alpha} % opaque: at most 50 / 50`);
  const ring = scene(sc([{ k: 'ring', x: 100, y: 100, w: 600, h: 60, shape: 'underline', at: 1, tone: 'ok' }]), esc, icon);
  const paths = ring.match(/<path d="[^"]*" pathLength="1"[^>]*>/g) ?? [];
  assert.ok(paths.length >= 2, 'two pen passes');
  for (const p of paths) {
    assert.match(p, /stroke="color-mix\(in srgb,[^"]+ 45%,#fff\)" stroke-opacity="\.5"/, 'a rough underline is light and see-through');
  }
});

test('the maxim marker under a highlighted word is a light see-through tint (template.html)', async () => {
  const fs = await import('node:fs');
  const t = fs.readFileSync(new URL('../template.html', import.meta.url), 'utf8');
  const mk = t.match(/\.maxim \.mk\{[^}]*\}/)[0];
  assert.match(mk, /background:color-mix\(in srgb,var\(--acc\) \d+%,#fff\)/);
  assert.ok(Number(mk.match(/opacity:([.\d]+)/)[1]) <= 0.5);
  assert.ok(Number(t.match(/html\.v \.maxim\.pill \.mk\{opacity:([.\d]+)\}/)[1]) <= 0.5);
});

test('a paper card title and the bar under it never share the pen colour (Kamil 2026-12-14: blue on blue in the long)', async () => {
  const { paperLook } = await import('../cards_lib.mjs');
  const css = paperLook({ type: 'kw', look: 'paper' }, '<div class="kw"></div>');
  assert.ok(css.includes('.paper .kw .t{'), 'paper CSS in');
  const bar = css.match(/\.paper \.kw \.bar,[^{]*\{background:([^}]*)\}/)[1];
  assert.notEqual(bar.trim(), 'var(--pen)');
  assert.match(bar, /color-mix\(in srgb,color-mix\(in srgb,var\(--pen\) \d+%,#fff\) \d+%,transparent\)/);
});

test('cam grow "focus" (scene_fit.pace): the camera closes onto the piece said and goes back; checked, drawn, and left out in a grow move', () => {
  const safe = { x: 0, y: 0, w: 1000, h: 1000 };
  const a = { id: 'a', x: 0, y: 0, w: 900, h: 200, at: 0 }, b = { id: 'b', x: 0, y: 400, w: 600, h: 300, at: 0.1 };
  const base = frameStops([a, b], safe, null).grow(6, 1.5);
  const st = frameStops([a, b], safe, null).grow(6, 1.5, undefined, [{ t: 3, id: 'b', d: 1.5 }]);
  assert.deepEqual(st.map(s => s.t), [0, 3, 4.5]);
  assert.deepEqual(st.map(s => s.keep), [[0, 1], [1], [0, 1]]);
  assert.ok(st[1].z > base[0].z, 'closer onto the one piece');
  assert.equal(st[1].move, 0.35); assert.equal(st[2].z, base[0].z, 'back to the whole card');
  const c = { id: 'c', x: 0, y: 800, w: 400, h: 100, at: 3.2 };  // a piece coming in under the focus: its grow move wins
  assert.deepEqual(frameStops([a, b, c], safe, null).grow(6, 1.5, undefined, [{ t: 3, id: 'b', d: 1.5 }]).map(s => s.t), [0, 3.25]);
  assert.deepEqual(frameStops([a, b], safe, null).grow(6, 1.5, undefined, [{ t: 3, id: 'zz', d: 1 }]).map(s => s.t), [0], 'no such piece');
  const els = [{ k: 'chip', id: 'a', x: 0, y: 0, text: 'a', at: 0 }, { k: 'chip', id: 'b', x: 0, y: 300, text: 'b', at: 0.1 }];
  assert.deepEqual(checkScene(sc(els, { cam: 'grow', focus: [[3, 1, 1.5]] })), []);
  assert.ok(checkScene(sc(els, { focus: [[3, 1, 1.5]] })).some(x => x.includes('"focus"')), 'only with cam grow');
  assert.ok(checkScene(sc(els, { cam: 'grow', focus: [[3, 'b', 1.5]] })).some(x => x.includes('focus[0]')), 'an index, never a word');
  assert.ok(checkScene(sc(els, { cam: 'grow', focus: [[9.5, 1, 1.5]] })).some(x => x.includes('focus[0]')), 'inside the card');
  assert.ok(scene(sc(els, { cam: 'grow', focus: [[3, 1, 1.5]] }), esc, icon).includes('data-focus="[{&quot;t&quot;:3,&quot;id&quot;:&quot;b&quot;,&quot;d&quot;:1.5}]"'));
  assert.ok(!scene(sc(els, { cam: 'grow' }), esc, icon).includes('data-focus'), 'no focus: drawn as before');
});

test('cam grow never loops (Kamil 2026-12-24, card_camera.py): one focus, after the last grow stop; a weak close-up and a needless zoom-out are dropped', () => {
  const safe = { x: 0, y: 0, w: 1000, h: 1000 };
  const a = { id: 'a', x: 0, y: 0, w: 900, h: 200, at: 0 }, b = { id: 'b', x: 0, y: 400, w: 300, h: 300, at: 0.1 };
  // the loop: two focus beats onto the same piece went in, back, in again, back
  const two = frameStops([a, b], safe, null).grow(9, 1.5, undefined, [{ t: 3, id: 'b', d: 1.5 }, { t: 5.5, id: 'b', d: 1.5 }]);
  assert.deepEqual(two.map(s => s.t), [0, 3, 4.5], 'one close-up and one way back, the last move');
  const c = { id: 'c', x: 0, y: 800, w: 400, h: 100, at: 6 };  // a piece still to come: the way back would not be the last move
  assert.deepEqual(frameStops([a, b, c], safe, null).grow(9, 1.5, undefined, [{ t: 3, id: 'b', d: 1.5 }]).map(s => s.t), [0, 6.05]);
  const wideB = { ...b, w: 900 };  // as wide as the drawing: the close-up would hardly close in
  assert.deepEqual(frameStops([a, wideB], safe, null).grow(9, 1.5, undefined, [{ t: 3, id: 'b', d: 1.5 }]).map(s => s.t), [0]);
  // a piece coming in inside the framing already on screen holds that framing (no zoom-out for room it has)
  const big = { id: 'big', x: 0, y: 0, w: 1000, h: 1000, at: 0 }, small = { id: 's', x: 100, y: 100, w: 200, h: 100, at: 2 };
  const st = frameStops([big, small], { x: 0, y: 0, w: 1100, h: 1100 }, null).grow(6, 1.5);
  assert.equal(st.length, 2); assert.deepEqual([st[1].z, st[1].x, st[1].y], [st[0].z, st[0].x, st[0].y]);
});

test('hook title "accent_at" (scene_fit.opening): the *part* pops in then even when the title opens the card', () => {
  const h = { k: 'head', id: 't', x: 0, y: 0, w: 900, hook: true, title: 'Wiatr? *Od morza*', at: 0 };
  const v = { canvas: 'v', layout: 'split' };
  assert.match(scene(sc([h], v), esc, icon), /scpopin \.35s [^"]* -9\.85s both/, 'opening the card: already played');
  assert.match(scene(sc([{ ...h, accent_at: 0.15 }], v), esc, icon), /scpopin \.35s [^"]* 0\.15s both/);
});
