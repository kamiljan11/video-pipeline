// pixel mascot sprites (style/mascot/*.json -> crisp SVG per pose)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { spriteSvg } from '../pixel_sprite.mjs';

test('runs of one colour become one rect; empty pixels draw nothing', () => {
  const svg = spriteSvg(['.aa.', 'ab..'], { a: '#111', b: '#222' });
  assert.match(svg, /viewBox="0 0 4 2" shape-rendering="crispEdges"/);
  assert.equal((svg.match(/<rect/g) ?? []).length, 3);
  assert.match(svg, /<rect x="1" y="0" width="2" height="1" fill="#111"\/>/);
});

test('ragged rows and unknown colours stop the build', () => {
  assert.throws(() => spriteSvg(['..', '...'], {}), /every row needs 2/);
  assert.throws(() => spriteSvg(['.z'], {}), /colour "z" \(row 1\)/);
});

test('every pose of the guru is a 20x20 grid in the mascot palette', () => {
  const sp = JSON.parse(fs.readFileSync(new URL('../../style/mascot/guru.json', import.meta.url), 'utf8'));
  for (const [name, rows] of Object.entries(sp.poses)) {
    assert.equal(rows.length, 20, name); assert.ok(rows.every(r => r.length === 20), name);
    assert.doesNotThrow(() => spriteSvg(rows, sp.colors), name);
  }
});
