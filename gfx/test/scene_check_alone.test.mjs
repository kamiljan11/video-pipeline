// one piece alone on a card (the mover put the next one on its word, scene_map.py --on-word): "cam": "grow" with
// "grow_alone" frames it large until the next piece comes, beside the speaker too. Real cards of the long "koszt AI"
// (2026-12-14, test/alone_cards.json), run through the scene_check CLI: the checker measures the piece where the camera shows it
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { spawnSync } from 'child_process';
import { fileURLToPath } from 'url';

const GFX = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const CARDS = JSON.parse(fs.readFileSync(path.join(GFX, 'test', 'alone_cards.json'), 'utf8'));
const without = (sp, ...keys) => Object.fromEntries(Object.entries(sp).filter(([k]) => !keys.includes(k)));

function check(spec) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'alone-')), f = path.join(d, 'specs.json');
  try {
    fs.writeFileSync(f, JSON.stringify([spec]));
    const r = spawnSync('node', [path.join(GFX, 'scene_check.mjs'), f], { encoding: 'utf8', timeout: 120000 });
    return r.stdout + r.stderr;
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
}
const EMPTY = /the screen is near empty from 0\.0 to/;

test('full frame: a timeline alone for 2.8 s is near empty under plain cam grow, and fills the frame with grow_alone', () => {
  const card = CARDS.ch8_zasada;
  assert.match(check(without(card, 'grow_alone')), EMPTY);
  const out = check(card);
  assert.doesNotMatch(out, EMPTY, out); assert.match(out, /0 clashes/, out);
});

test('beside the speaker: a prop alone for 6.5 s is near empty with a still camera, and passes with cam grow + grow_alone', () => {
  const card = CARDS.ch1_haczyk;
  assert.equal(card.layout, 'side');
  assert.match(check(without(card, 'grow_alone', 'cam')), EMPTY);
  const out = check(card);
  assert.doesNotMatch(out, EMPTY, out); assert.match(out, /0 clashes/, out);
});

test('yt page: placeholder and typed comment are one cell, all text is 40 px or more, scroll / typing / send / comments are state changes', () => {
  const out = check(CARDS.ch10_komentarze);  // 17.5 s: read as "0 state changes", "printed over each other" and "text under 40 px" before
  assert.doesNotMatch(out, /printed over each other|px high|changes what it shows/, out);
  assert.match(out, /0 clashes/, out);
});
