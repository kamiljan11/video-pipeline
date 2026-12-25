// scene_check --cam (card_camera.py, Kamil 2026-12-24: "czasami sie zapętla"): every scene's camera as render.mjs builds it
// (stops and what each frames, the transform every 0.1 s, the drawn pieces), and a prop's label measured where it is drawn
// (left 50% + translateX(-50%)): offset geometry put it half its width to the right, so a card zoomed out for room its last
// piece did not need (measured 574 px wide, drawn 424). That card, with invented words, through the CLI.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { spawnSync } from 'child_process';
import { fileURLToPath } from 'url';

const GFX = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const FX = JSON.parse(fs.readFileSync(path.join(GFX, '..', 'tests', 'fixtures', 'card_camera', 'loop.json'), 'utf8'));

test('scene_check --cam: the camera holds its framing when the last piece comes in; the file names every stop and piece', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'cam-')), f = path.join(d, 'specs.json'), out = path.join(d, 'cam.json');
  try {
    fs.writeFileSync(f, JSON.stringify([{ ...FX.specs.plan, compose: false }]));
    const r = spawnSync('node', [path.join(GFX, 'scene_check.mjs'), f, '--cam', out], { encoding: 'utf8', timeout: 120000 });
    assert.match(r.stdout, /scene_check: 1 scenes/, r.stdout + r.stderr);
    const cam = JSON.parse(fs.readFileSync(out, 'utf8')), c = cam.cards[0];
    assert.equal(cam.specs, 'specs.json'); assert.match(cam.sha256, /^[0-9a-f]{64}$/);
    assert.equal(c.id, 'plan'); assert.equal(c.samples.length, Math.floor(c.dur * 10 + 1e-6) + 1);
    assert.ok(c.samples.every(s => s.length === 4));
    const home = c.pieces.find(p => p.id === 'home');
    // centred: the middle of the piece with its label is the middle of the drawing (540 + 300 / 2), as typed (compose: false)
    assert.ok(home.x < 540 && Math.abs(home.x + home.w / 2 - 690) < 2, `the label centred under the drawing: ${JSON.stringify(home)}`);
    const last = c.stops.at(-1), before = c.stops.at(-2);
    assert.deepEqual(last.keep, ['notebook', 'title', 'link', 'home']);
    // the piece with its 50 px label may need a little more room than the stop before gave: a few per cent, no jump back out
    assert.ok(last.z >= before.z * 0.95, `a small widening for the piece that came in, not a zoom-out: ${before.z} -> ${last.z}`);
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});
