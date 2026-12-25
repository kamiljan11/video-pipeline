// scene_check measures a piece's own animations (a big word's "verb": "grow", typing, a growing box) while it samples the
// frame: sampleCamera cancelled them before sampleView ran, so a word scaled 1.3x off the frame passed (D9 2026-12-05)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs';
import os from 'os';
import path from 'path';
import { spawnSync } from 'child_process';
import { fileURLToPath } from 'url';

const GFX = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const SPEC = {"type": "scene", "no_fade_in": true, "no_fade_out": true, "canvas": "v", "look": "paper", "bg": "flow", "motion": "tokens", "cam": "grow", "grow_zmax": 2.0, "id": "odhaczone", "layout": "split_full", "face_box": [90, 1400, 900, 520], "breakout": 340, "face_anchor": 0.45, "dur": 8.488, "els": [{"k": "table", "id": "up", "x": 0, "y": 330, "w": 900, "title": "lista ulepszeń (20+)", "icon": "list-checks", "cols": ["ulepszenie", "w filmie?"], "rows": [["wstawki z obrazem", "?"], ["korekcja koloru", "?"], ["nowa muzyka", "?"]], "at": 0.05, "state": [[4.6, 0, "ok"], [6.91, 0, "bad"], [7.19, 1, "bad"], [7.88, 2, "bad"]]}, {"k": "big", "id": "mi", "x": 110, "y": 20, "w": 680, "t": "AI ROBI MINIMUM", "size": 120, "tone": "bad", "at": 0.0, "verb": "grow", "verb_at": 1.21, "set": [[2.42, "20+ ODHACZONYCH"], [6.91, "W FILMIE: ZERO"]]}]};

function check(spec) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'verb-')), f = path.join(d, 'specs.json');
  try {
    fs.writeFileSync(f, JSON.stringify([spec]));
    const r = spawnSync('node', [path.join(GFX, 'scene_check.mjs'), f], { encoding: 'utf8', timeout: 120000 });
    return r.stdout + r.stderr;
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
}
// a big "set" value is written on word by word (scene_lib bigSwap, 2026-12-07): each word is its own text, so the cut one is named
const CUT = /"(20\+ )?ODHACZONYCH" \(big\) is cut by the edge of the frame/;
// a still camera cannot follow the grow: the 1.3x word runs off the frame and is named; without the verb it fits
const STILL = { ...SPEC, cam: undefined, grow_zmax: undefined, els: SPEC.els.map(e => (e.k === 'big' ? { ...e, x: 40, w: 1000, size: 140 } : e)) };  // 140: the written-on value wraps after "20+", so the one word must grow past the frame alone

test('a still camera: a big word that grows off the frame on its verb is named; the same word without the verb is not', () => {
  assert.match(check(STILL), CUT);
  const plain = { ...STILL, els: STILL.els.map(e => (e.k === 'big' ? { ...e, verb: undefined, verb_at: undefined } : e)) };
  assert.doesNotMatch(check(plain), CUT);
});

test('cam grow frames the grown word (1.3x from verb_at), so the D9 card that cut it before is whole now', () => {
  const out = check(SPEC);
  assert.doesNotMatch(out, CUT, out);
  assert.match(out, /0 clashes/, out);
});


// a big word's title grows 1.3x on its verb, its sub stays: the grown title came down over the sub (Kamil 2026-12-18:
// "tekst zoom nachodzi na tekst niżej"); without the verb the same card is clean
const SUBBED = {"type": "scene", "no_fade_in": true, "no_fade_out": true, "canvas": "v", "look": "paper", "bg": "flow", "motion": "tokens", "layout": "split_full", "face_box": [90, 1400, 900, 520], "breakout": 340, "face_anchor": 0.5, "cam": "grow", "grow_zmax": 1.8, "id": "gust", "dur": 5.08, "els": [{"k": "big", "id": "title", "x": 0, "y": 0, "w": 900, "t": "Mocny wiatr", "sub": "sznurek trzyma się obiema rękami", "size": 170, "tone": "warn", "at": 0.0, "verb": "grow", "verb_at": 2.1, "flash": false}]};
const OVER = /words "Mocny\swiatr" and "sznurek\strzyma[^"]*" are printed over each other \([^)]*grown 1\.3x/;
test('a grown big title over its own sub is named; the same card without the verb is not', () => {
  assert.match(check(SUBBED), OVER);
  const still = { ...SUBBED, els: SUBBED.els.map(e => ({ ...e, verb: undefined, verb_at: undefined })) };
  assert.doesNotMatch(check(still), /printed over each other/);
});
