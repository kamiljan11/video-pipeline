// prop pieces (drawing bake-off 2026-12-04): library icons and pictures resolved into the piece, checked, drawn
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { propSource, resolveProps } from '../prop_lib.mjs';
import { checkScene, scene } from '../scene_lib.mjs';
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

test('a prop is checked (src, w, idle) and drawn with its idle loop after landing', () => {
  const sp = { id: 's', type: 'scene', dur: 4, els: [{ k: 'prop', id: 'p', x: 0, y: 0, w: 60, idle: 'spin' }] };
  const bad = checkScene(sp).join('\n');
  assert.match(bad, /"src" = ph:/); assert.match(bad, /"w" = the prop width/); assert.match(bad, /"idle" = float/);
  const ok = resolveProps([{ ...sp, els: [{ k: 'prop', id: 'p', x: 0, y: 0, w: 400, at: 1, src: 'ph:scales', tone: 'bad', label: 'Waga' }] }], '.')[0];
  assert.deepEqual(checkScene(ok), []);
  const html = scene(ok, esc, icon);
  assert.match(html, /class="prs"/); assert.match(html, /prfloat 3\.2s ease-in-out 1\.50s infinite/); assert.match(html, />Waga</);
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
