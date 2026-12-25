// node --test gfx/test/*.test.mjs   (scene_check.mjs: pieces of a scene that cover each other while both are on screen)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs'; import os from 'os'; import path from 'path';
import { spawnSync } from 'child_process'; import { pathToFileURL } from 'url';
import { focusProblems, emptyProblems, EMPTY_MAX_S, stateProblems, stateEvents, itemProblems, clashes, clippedWords, CLIP_MAX, fillProblems, FILL_MIN, heroProblems, HERO_LINE_PX, lineThroughWords, LONELY, lonelyPieces, textOnText, cutProblems, drawProblems, floatProblems, hiddenProblems, hiddenWhileRead, MIN_TEXT_PX, pipBox, pipProblems, readProblems, bandProblems, SEEN_MIN_S, seenProblems, stampProblems, markBeforeText, window_, grownRect, KV_GROW, mouseProblems, blankBoxProblems, BLANK_BOX_MAX_S, widthProblems, WIDTH_MIN, blankStartProblems, START_MAX_S, halfFillProblems, paneFillProblems } from '../scene_check.mjs';

const sp = els => ({ id: 'sc', dur: 10, els });

test('two labels on top of each other while both are on screen: named with their texts', () => {
  const s = sp([{ k: 'node', id: 'a', text: 'zanim AI wykona polecenie', at: 1 }, { k: 'node', id: 'b', text: 'po zmianie', at: 2 }]);
  const out = clashes(s, [{ i: 0, x: 0, y: 0, w: 600, h: 200 }, { i: 1, x: 500, y: 0, w: 600, h: 200 }]);
  assert.equal(out.length, 1); assert.match(out[0], /sc: a \(node "zanim AI wykona poleceni"\) covers b \(node "po zmianie"\) \(100x200 px\)/);
});

test('no clash: apart, never on screen together, a stamp or ring on purpose; a sliver of overlap is a clash now (NOTES_LOG 96)', () => {
  const r = [{ i: 0, x: 0, y: 0, w: 400, h: 100 }, { i: 1, x: 300, y: 0, w: 400, h: 100 }];
  assert.deepEqual(clashes(sp([{ k: 'chip', at: 0 }, { k: 'chip', at: 0 }]), [r[0], { ...r[1], x: 500 }]), []);
  assert.deepEqual(clashes(sp([{ k: 'chip', at: 0, gone: 2 }, { k: 'chip', at: 3 }]), r), []);
  assert.deepEqual(clashes(sp([{ k: 'file', at: 0 }, { k: 'stamp', at: 1 }]), r), []);
  assert.match(clashes(sp([{ k: 'chip', at: 0 }, { k: 'chip', at: 0 }]), [r[0], { ...r[1], x: 395 }])[0], /overlap by 5 px/);
});

test('on-screen window: first moment (at, said words, messages) to gone or the end', () => {
  assert.deepEqual(window_({ words: [['a', 2], ['b', 1.5]] }, 8), [1.5, 8]);
  assert.deepEqual(window_({ msgs: [{ at: 3 }], gone: 5 }, 8), [3, 5]);
  assert.deepEqual(window_({}, 8), [0, 8]);
});

test('two chips with words overlapping a little still clash (Kamil 2026-11-05: "nałożyły się na siebie elementy")', () => {
  // s06_ksiazka: "drugi sprawdza" ran 40 px under "trzeci pilnuje wdrożenia", 7 % of the smaller box, under the share rule
  const s = sp([{ k: 'chip', id: 'b', text: 'drugi sprawdza', at: 0 }, { k: 'chip', id: 'c', text: 'trzeci pilnuje wdrożenia', at: 0 }]);
  const out = clashes(s, [{ i: 0, x: 580, y: 780, w: 540, h: 102 }, { i: 1, x: 1080, y: 780, w: 760, h: 102 }]);
  assert.equal(out.length, 1); assert.match(out[0], /b \(chip "drugi sprawdza"\) covers c/);
});

test('a stamp on another piece\'s words clashes; a stamp on its card does not (2026-11-08 s22, s28)', () => {
  const s = { id: 'x', dur: 6, els: [{ k: 'text', t: 'bez czerwonego okienka', at: 0 }, { k: 'stamp', text: 'BLOKOWANE', at: 2 }] };
  const out = clashes(s, [{ i: 0, x: 0, y: 300, w: 700, h: 40 }, { i: 1, x: 640, y: 250, w: 520, h: 110 }]);
  assert.equal(out.length, 1); assert.match(out[0], /a stamp on words/);
  const onCard = { id: 'y', dur: 6, els: [{ k: 'file', at: 0 }, { k: 'stamp', at: 2 }] };
  assert.deepEqual(clashes(onCard, [{ i: 0, x: 0, y: 0, w: 700, h: 300 }, { i: 1, x: 100, y: 100, w: 400, h: 100 }]), []);
});

test('ring: holds a whole line of words or stays off it; a ring around nothing is named (Kamil 2026-11-08 s28)', () => {
  const sp = { id: 'r', dur: 6, els: [{ k: 'file', id: 'diff', at: 0 }, { k: 'ring', x: 980, y: 210, w: 820, h: 80, at: 2 }] };
  const rects = [{ i: 0, x: 980, y: 140, w: 820, h: 254 }];
  const texts = [{ i: 0, x: 1058, y: 160, w: 411, h: 44 }, { i: 0, x: 1012, y: 260, w: 324, h: 57 }];
  const bad = drawProblems(sp, rects, texts);
  assert.ok(bad.some(b => /cuts the words of diff/.test(b))); assert.ok(bad.some(b => /circles nothing/.test(b)));
  assert.deepEqual(drawProblems({ ...sp, els: [sp.els[0], { k: 'ring', x: 994, y: 246, w: 356, h: 86, at: 2 }] }, rects, texts), []);
});

test('line: each end on a piece (<= 40 px); a "free" line (road, time axis) is not measured', () => {
  const sp = { id: 'l', dur: 6, els: [{ k: 'node', at: 0 }, { k: 'line', from: [1610, 455], to: [1760, 455], at: 1 }, { k: 'chip', at: 0 }] };
  const rects = [{ i: 0, x: 1320, y: 360, w: 213, h: 270 }, { i: 2, x: 1790, y: 418, w: 328, h: 106 }];
  const bad = drawProblems(sp, rects, []);
  assert.equal(bad.length, 1); assert.match(bad[0], /"from" 1610,455 ends 77 px/);
  assert.deepEqual(drawProblems({ ...sp, els: [sp.els[0], { ...sp.els[1], from: [1530, 455] }, sp.els[2]] }, rects, []), []);
  assert.deepEqual(drawProblems({ ...sp, els: [sp.els[0], { ...sp.els[1], free: true }, sp.els[2]] }, rects, []), []);
});

test('ring: measured as the drawn ellipse, so a label in the corner of its box is cut (Kamil 2026-11-08 s43 "PRZECIW")', () => {
  const node = { k: 'node', id: 'a3', at: 0 }, label = { i: 0, x: 1200, y: 356, w: 222, h: 54 }, rects = [{ i: 0, x: 1236, y: 180, w: 150, h: 230 }];
  const tight = { id: 's43', dur: 6, els: [node, { k: 'ring', x: 1188, y: 168, w: 246, h: 254, at: 2 }] };  // the label fits the box, not the ellipse
  assert.match(drawProblems(tight, rects, [label]).join('\n'), /cuts the words of a3 .*not inside the drawn ellipse/);
  const wide = { ...tight, els: [node, { k: 'ring', x: 1156, y: 145, w: 311, h: 311, at: 2 }] };
  assert.deepEqual(drawProblems(wide, rects, [label]), []);
});

test('phone readability: a line under 40 px on the 1440 frame (30 px on 9:16) after the camera, while it is read, is named (Kamil note 15)', () => {
  assert.deepEqual(MIN_TEXT_PX, { h: 40, v: 30 });
  const sp = { id: 's42', dur: 10, els: [{ k: 'file', at: 1 }] }, texts = [{ i: 0, x: 0, y: 0, w: 400, h: 57, s: 'dodaj moduł płatności' }];
  const cam = k => Array.from({ length: 101 }, (_, j) => [j / 10, k]);
  assert.match(readProblems(sp, texts, cam(0.6)).join('\n'), /"dodaj moduł płatności" \(file\) is 34 px on the frame \(line 57 px x camera 0\.60\), at least 40/);
  assert.deepEqual(readProblems(sp, texts, cam(0.71)), []);  // 40 px
  assert.deepEqual(readProblems({ ...sp, canvas: 'v' }, texts, cam(0.53)), []);  // 30 px upright on a phone
  // big while it is read (1.5 s from 0.5 s after it comes in), then the camera pulls back to the whole picture: fine
  const pull = Array.from({ length: 101 }, (_, j) => [j / 10, j / 10 < 3.2 ? 1 : 0.4]);
  assert.deepEqual(readProblems(sp, texts, pull), []);
  const late = Array.from({ length: 101 }, (_, j) => [j / 10, j / 10 < 2.5 ? 1 : 0.4]);  // pulls back before it is read
  assert.equal(readProblems(sp, texts, late).length, 1);
});

test('reading time: a piece of words is up 0.6 s + 0.25 s a word, at least 1.2 s; a wrapped line counts its words once (s08 2026-11-08)', () => {
  const big = k => Array.from({ length: 201 }, (_, j) => [j / 10, k]);
  const stamp = { k: 'chip', id: '_e3', at: 17.5 }, line = (y, node = 0) => ({ i: 0, node, x: 0, y, w: 500, h: 80, s: 'TYLKO NA PAPIERZE' });
  const late = { id: 's08', dur: 18.3, els: [stamp] };
  assert.match(readProblems(late, [line(0)], big(1)).join('\n'), /_e3 \(chip, 3 words\) is on screen 0\.8 s, it needs 1\.4 s to be read/);
  assert.deepEqual(readProblems({ ...late, dur: 18.9 }, [line(0)], big(1)), []);
  // the same text node wrapped onto 2 lines = 2 rects with the whole node's text: still 3 words, not 6
  assert.match(readProblems(late, [line(0), line(90)], big(1)).join('\n'), /3 words/);
  // a piece that leaves ("gone") is read until it leaves; a one-word node still needs the 1.2 s floor
  assert.match(readProblems({ id: 'x', dur: 20, els: [{ k: 'node', at: 1, gone: 2 }] }, [{ ...line(0), s: 'Ja' }], big(1)).join('\n'), /1 words\) is on screen 1\.0 s, it needs 1\.2 s/);
});

test('a line of words half cut by the frame or the board while the camera rests is named; a whole or a hidden line is not (stills 2026-11-08)', () => {
  const sp = { id: 's16', layout: 'side', dur: 10, els: [{ k: 'chip', id: 'c', at: 2 }, { k: 'text', id: 'x', at: 0, gone: 3 }] };
  const cut = { i: 0, t: 6, s: 'zamiast nadpisywać', frac: 0.62 };
  assert.match(cutProblems(sp, [cut]).join('\n'), /"zamiast nadpisywać" \(chip\) is cut by the edge of the board at 6\.0 s \(62 % shows\)/);
  assert.deepEqual(cutProblems(sp, [{ ...cut, frac: 0.99 }, { ...cut, frac: 0.01 }]), []);  // whole, or (nearly) out of the picture
  assert.deepEqual(cutProblems(sp, [{ ...cut, t: 2.2 }]), []);  // its own entrance
  // a cut letter at the end of a long line: 98 % shows, 9 px hidden (D9 2026-12-05 "ODHACZONYCH"); 1 px of anti-aliasing is not a cut
  assert.match(cutProblems(sp, [{ ...cut, frac: 0.98, px: 9 }]).join('\n'), /cut by the edge of the board at 6\.0 s \(98 % shows\)/);
  assert.deepEqual(cutProblems(sp, [{ ...cut, frac: 0.995, px: 1 }]), []);
  assert.deepEqual(cutProblems(sp, [{ i: 1, t: 5, s: 'old', frac: 0.5 }]), []);  // gone at 3 s
  assert.match(cutProblems({ ...sp, layout: undefined }, [cut]).join('\n'), /edge of the frame/);
  assert.equal(cutProblems(sp, [cut, { ...cut, t: 7 }]).length, 1);  // once per line
  // NOTES_LOG 113: a moving camera (grow zoom) that holds a line cut 0.5 s or more is reported; a quick pan is not
  const mv = t => ({ ...cut, t, moving: true });
  assert.match(cutProblems(sp, [5, 5.1, 5.2, 5.3, 5.4, 5.5].map(mv)).join('\n'), /for 0\.5 s or more while the camera zooms/);
  assert.deepEqual(cutProblems(sp, [5, 5.1, 5.2].map(mv)), []);  // a pan across the edge
  assert.deepEqual(cutProblems(sp, [5, 5.1, 5.2, 5.5, 5.6].map(mv)), []);  // two short passes, not one held cut
  // a card's box: a few px of border off the frame count (97.5 % shows), the same share of a line of words does not
  assert.match(cutProblems(sp, [{ ...cut, s: "[the card's box]", frac: 0.975, box: true }]).join('\n'), /"\[the card's box\]" \(chip\) is cut/);
  assert.deepEqual(cutProblems(sp, [{ ...cut, frac: 0.975 }]), []);
});

test('a piece the camera hides for the whole card is named (s14 "AI", 2026-11-08)', () => {
  const sp = { id: 's14', els: [{ k: 'say', id: 'h' }, { k: 'node', id: 'ai' }] };
  assert.deepEqual(hiddenProblems(sp, [1]), ['s14: ai (node) is never on screen: no camera stop shows it whole, so it hides for the whole card']);
  assert.deepEqual(hiddenProblems(sp, []), []);
});

test('a piece the camera fades out while it is being read is named; before it comes in or after it was read it may hide (s03 2026-11-08)', () => {
  const sp = { id: 's03', dur: 10, els: [{ k: 'say', id: 'l1', at: 2 }] };
  assert.match(hiddenWhileRead(sp, [{ i: 0, t: 3 }]).join('\n'), /s03: l1 \(say\) is hidden by the camera at 3\.0 s, while it is being read/);
  assert.deepEqual(hiddenWhileRead(sp, [{ i: 0, t: 1 }, { i: 0, t: 4.5 }]), []);
});

test('a stamp sits on or right against a piece on screen with it; one alone in empty space fails (NOTES_LOG 16)', () => {
  const sp = { id: 'st', dur: 6, els: [{ k: 'file', at: 0 }, { k: 'stamp', text: 'BLOKOWANE', at: 2 }, { k: 'chip', at: 0, gone: 1 }] };
  const file = { i: 0, x: 0, y: 0, w: 800, h: 300 }, chip = { i: 2, x: 0, y: 900, w: 300, h: 80 };
  assert.deepEqual(stampProblems(sp, [file, { i: 1, x: 100, y: 200, w: 400, h: 100 }, chip]), []);   // on the file
  assert.deepEqual(stampProblems(sp, [file, { i: 1, x: 100, y: 330, w: 400, h: 100 }, chip]), []);   // 30 px under it
  const far = stampProblems(sp, [file, { i: 1, x: 100, y: 820, w: 400, h: 100 }, chip]);             // the chip near it is gone by then
  assert.equal(far.length, 1);
  assert.match(far[0], /BLOKOWANE.*floats 520 px/);
  const alone = stampProblems({ id: 'a', dur: 5, els: [{ k: 'stamp', text: 'X', at: 0 }] }, [{ i: 0, x: 0, y: 0, w: 10, h: 10 }]);
  assert.match(alone[0], /has no piece on screen with it/);
  const touch = { id: 't', dur: 6, els: [{ k: 'file', at: 0, gone: 2 }, { k: 'stamp', text: 'X', at: 2 }] };   // file leaves as the stamp lands
  assert.equal(stampProblems(touch, [file, { i: 1, x: 100, y: 200, w: 400, h: 100 }]).length, 1);
  const ring = { id: 'r', dur: 6, els: [{ k: 'ring', at: 0 }, { k: 'stamp', text: 'X', at: 2 }] };              // an overlay does not host a stamp
  assert.equal(stampProblems(ring, [{ i: 0, x: 0, y: 0, w: 800, h: 300 }, { i: 1, x: 100, y: 200, w: 400, h: 100 }]).length, 1);
});

test('ring: a "box" ring on a flat row and an "underline" ring are measured on their own shape, not an ellipse (motion-designer 2026-11-09)', () => {
  const row = { i: 0, x: 100, y: 200, w: 900, h: 60, s: 'wiersz tabeli ze słowami' };  // wider than 3x its height: drawn as a rough box
  const els = [{ k: 'file', id: 'f', at: 0 }, { k: 'ring', x: 100, y: 200, w: 900, h: 60, at: 2 }];
  const box = { id: 'b', dur: 6, els };
  assert.deepEqual(drawProblems(box, [{ i: 0, x: 80, y: 180, w: 940, h: 100 }], [row]), []);  // the corners of the row sit outside the ellipse, inside the box
  const under = { id: 'u', dur: 6, els: [els[0], { k: 'ring', shape: 'underline', x: 100, y: 200, w: 900, h: 60, at: 2 }] };
  assert.deepEqual(drawProblems(under, [{ i: 0, x: 80, y: 180, w: 940, h: 100 }], [row]), []);  // the line runs under the words, not through them
  const through = drawProblems(under, [{ i: 0, x: 80, y: 180, w: 940, h: 200 }], [row, { ...row, y: 262, h: 30 }]);
  assert.equal(through.length, 1); assert.match(through[0], /underline .* runs through/);  // a second line sits where the pen runs
  const cut = drawProblems(box, [{ i: 0, x: 80, y: 180, w: 1200, h: 100 }], [{ ...row, w: 1100 }]);  // a line that leaves the box is still cut
  assert.match(cut.join('\n'), /not inside the drawn box/);
  const empty = drawProblems({ id: 'e', dur: 6, els: [{ k: 'ring', shape: 'box', x: 100, y: 200, w: 300, h: 80, at: 0 }] }, [], []);
  assert.match(empty.join('\n'), /circles nothing/);
});

test('a stamp on its own piece (on: id) is not a clash with it, but still is one with another piece (motion-designer 2026-11-09)', () => {
  const stamp = { k: 'stamp', text: 'BLOKOWANE', on: 'n1', at: 2 }, node = { k: 'node', id: 'n1', text: 'polecenie', at: 0 };
  const r = [{ i: 0, x: 100, y: 200, w: 500, h: 120 }, { i: 1, x: 300, y: 170, w: 400, h: 90 }];  // the stamp lays over the node's top edge
  assert.deepEqual(clashes(sp([node, stamp]), r), []);
  assert.deepEqual(clashes(sp([node, { ...stamp, on: undefined, _on: 'n1.0' }]), r), []);  // placed by anchor_lib: _on, a row of the piece
  const other = clashes(sp([{ ...node, id: 'n2' }, stamp]), r);
  assert.equal(other.length, 1); assert.match(other[0], /a stamp on words/);
  const chip = clashes(sp([node, { k: 'chip', id: 'c', text: 'ryzyko', at: 0 }, stamp]), [r[0], { i: 1, x: 700, y: 200, w: 300, h: 100 }, { i: 2, x: 800, y: 170, w: 300, h: 90 }]);
  assert.equal(chip.length, 1); assert.match(chip[0], /c \(chip/);
});

test('words the camera carries under the face window are named (2026-11-15 long, s_automaty "jak kompilator")', () => {
  const sp = { id: 's_automaty', dur: 20, els: [{ k: 'text', id: 'kom', at: 6 }, { k: 'chip', id: 'old', at: 0, gone: 5 }] };
  const u = { i: 0, t: 9, s: 'jak kompilator', frac: 0.4 };
  assert.match(pipProblems(sp, [u]).join('\n'), /s_automaty: "jak kompilator" \(text\) is under the face window at 9\.0 s \(40 % covered\) while the camera rests/);
  assert.deepEqual(pipProblems(sp, [{ ...u, frac: 0.05 }]), []);  // a rotated box grazing the window
  assert.deepEqual(pipProblems(sp, [{ ...u, t: 6.2 }]), []);  // its own entrance
  assert.deepEqual(pipProblems(sp, [{ i: 1, t: 7, s: 'x', frac: 1 }]), []);  // gone at 5 s
  assert.equal(pipProblems(sp, [u, { ...u, t: 10 }]).length, 1);  // once per line
});

test('the face window is looked for only on a card that shows it', () => {
  assert.deepEqual(pipBox({}), { x: 1880, y: 740 });
  assert.equal(pipBox({ pip: false }), null); assert.equal(pipBox({ layout: 'side' }), null); assert.equal(pipBox({ canvas: 'v' }), null);
});

test('a float piece too small to be seen is named (2026-11-15 long, f_mucha: a 24 px fly)', () => {
  const boxes = [{ i: 0, w: 26, h: 760 }, { i: 1, w: 24, h: 24 }, { i: 2, w: 150, h: 150 }];
  assert.deepEqual(floatProblems({ id: 'f_mucha' }, boxes), ['f_mucha: piece #1 is 24x24 px on the frame, at least 64 on its longer side to be seen on a phone: draw it bigger']);
  assert.deepEqual(floatProblems({ id: 'f', canvas: 'v' }, [{ i: 0, w: 50, h: 50 }]), []);  // 48 on a 9:16 frame
});

test('a float piece that comes in just before the card ends is named (2026-11-15 long, f_nie_wierzy at 0:32)', () => {
  const sp = { id: 'f_nie_wierzy', dur: 3.65 };
  assert.deepEqual(floatProblems(sp, [{ i: 0, w: 300, h: 100, in: 0.6 }, { i: 2, w: 300, h: 100, in: 2.45 }]), []);  // 1.2 s on screen
  assert.match(floatProblems(sp, [{ i: 2, w: 300, h: 100, in: 3.97 }]).join('\n'), /piece #2 is fully in at 3\.97 s and the card ends at 3\.65 s: on screen 0\.00 s/);
  assert.equal(floatProblems(sp, [{ i: 1, w: 300, h: 100, in: 3.47 }]).length, 1);
});

// Kamil 2026-11-22 "tragiczny chaos w rysowaniu": words over words, a line through words, a piece alone at the edge
test('words of two pieces printed over each other are named; one node wrapping over two lines is not', () => {
  const s = sp([{ k: 'node', text: 'mechanik', at: 0 }, { k: 'node', text: 'klient', at: 0 }]);
  const out = textOnText(s, [{ i: 0, node: 0, s: 'mechanik', x: 0, y: 0, w: 300, h: 60 }, { i: 1, node: 0, s: 'klient', x: 200, y: 20, w: 300, h: 60 }]);
  assert.equal(out.length, 1); assert.match(out[0], /words "mechanik" and "klient" are printed over each other \(100x40 px\)/);
  assert.deepEqual(textOnText(s, [{ i: 0, node: 0, s: 'a b', x: 0, y: 0, w: 300, h: 60 }, { i: 0, node: 0, s: 'a b', x: 0, y: 30, w: 300, h: 60 }]), []);
  // two values of one cell (a "set", the yt comment box: placeholder then typed text) are shown one after another
  const cell = (swv, t) => ({ i: 0, node: swv, sw: 'c0', swv, s: t, x: 0, y: 0, w: 300, h: 60 });
  assert.deepEqual(textOnText(s, [cell(0, 'Dodaj komentarz…'), cell(1, 'Nagraj film')]), []);
  assert.equal(textOnText(s, [cell(0, 'Dodaj komentarz…'), { ...cell(1, 'Nagraj film'), swv: 0 }]).length, 1, 'the same value twice is a real overprint');
});

// short loop 2026-12-04: a form field "?" -> "Stripe" -> "inna firma" was named as words over words (values stacked in one cell)
test('"set" values of one cell are shown one after another, not over each other; two cells still clash', () => {
  const s = sp([{ k: 'chip', text: 'a', at: 0 }]);
  const v = (sw, swv, w) => ({ i: 0, node: swv, sw, swv, s: w, x: 0, y: 0, w: 200, h: 54 });
  assert.deepEqual(textOnText(s, [v(0, 0, '?'), v(0, 1, 'Stripe'), v(0, 2, 'inna firma')]), []);
  assert.equal(textOnText(s, [v(0, 0, 'x'), { ...v(1, 0, 'y'), node: 5 }]).length, 1);
});

test('words over each other but never on screen together: no problem', () => {
  const s = sp([{ k: 'node', at: 0, gone: 2 }, { k: 'node', at: 3 }]);
  assert.deepEqual(textOnText(s, [{ i: 0, node: 0, s: 'a', x: 0, y: 0, w: 300, h: 60 }, { i: 1, node: 0, s: 'b', x: 100, y: 0, w: 300, h: 60 }]), []);
});

test('a line through the middle of other words is named; its ends on its own pieces and a free line are not', () => {
  const pts = Array.from({ length: 41 }, (_, k) => [k * 25, 100]);  // 0..1000 px at y 100
  const s = sp([{ k: 'line', id: 'l1', from: 'a', to: 'b', at: 0 }, { k: 'node', text: 'po drodze', at: 0 }, { k: 'node', text: 'koniec', at: 0 }]);
  const mid = { i: 1, s: 'po drodze', x: 400, y: 80, w: 200, h: 40 }, end = { i: 2, s: 'koniec', x: 960, y: 80, w: 100, h: 40 };
  const out = lineThroughWords(s, [{ i: 0, pts }], [mid, end]);
  assert.equal(out.length, 1); assert.match(out[0], /line l1 runs through the words "po drodze"/);
  const free = sp([{ k: 'line', free: true, at: 0 }, { k: 'node', at: 0 }]);
  assert.deepEqual(lineThroughWords(free, [{ i: 0, pts }], [{ ...mid, i: 1 }]), []);
});

test('a piece far from every other piece is lonely unless a line joins it; two pieces are a statement', () => {
  const s = sp([{ k: 'node', id: 'a', at: 0 }, { k: 'node', id: 'b', at: 0 }, { k: 'node', id: 'c', text: 'Mechanik', at: 0 }]);
  const rects = [{ i: 0, x: 0, y: 0, w: 300, h: 100 }, { i: 1, x: 350, y: 0, w: 300, h: 100 }, { i: 2, x: 650 + LONELY + 50, y: 0, w: 300, h: 100 }];
  const out = lonelyPieces(s, rects);
  assert.equal(out.length, 1); assert.match(out[0], /c \(node "Mechanik"\) stands 470 px from every other piece/);
  const joined = sp([...s.els, { k: 'line', from: 'b', to: 'c.l', at: 0 }]);
  assert.deepEqual(lonelyPieces(joined, rects), []);
  assert.deepEqual(lonelyPieces(sp(s.els.slice(1)), rects.slice(1).map((r, k) => ({ ...r, i: k }))), []);  // b and c alone
  const tagged = sp([...s.els.slice(0, 2), { k: 'tag', id: 'c', text: 'Mechanik', to: 'a', at: 0 }]);  // its leader line joins it
  assert.deepEqual(lonelyPieces(tagged, rects), []);
  const free = sp([...s.els.slice(0, 2), { k: 'tag', id: 'c', text: 'Mechanik', to: [10, 10], at: 0 }]);  // a point is no piece
  assert.equal(lonelyPieces(free, rects).length, 1);
});

test('WIDTH: a 9:16 card narrower than WIDTH_MIN of the frame after the camera scale is named; a wide one is not (orch-ref-gaps, self-card-size)', () => {
  const sp = els => ({ id: 's', canvas: 'v', els });
  const card = { k: 'post' }, mark = { k: 'ring' };
  // 520 units x 1.23 = 640 px = 59 % of 1080 (D2 frames: ~60 %)
  assert.match(widthProblems(sp([card]), [{ i: 0, x: 100, y: 300, w: 520, h: 300 }], [[0, 1.23]])[0], /the card is 59 % of the frame width .* at least 75/);
  // two pieces side by side count as one card: their box 60..900 x 1.1 = 924 px = 86 %
  assert.deepEqual(widthProblems(sp([card, card]), [{ i: 0, x: 60, y: 200, w: 400, h: 300 }, { i: 1, x: 500, y: 200, w: 400, h: 300 }], [[0, 1.1]]), []);
  assert.deepEqual(widthProblems({ ...sp([card]), canvas: undefined }, [{ i: 0, x: 0, y: 0, w: 10, h: 10 }], [[0, 1]]), []);  // 16:9: not checked
  assert.deepEqual(widthProblems(sp([mark]), [{ i: 0, x: 0, y: 0, w: 10, h: 10 }], [[0, 1]]), []);  // overlays alone
  assert.equal(WIDTH_MIN, 0.75);
});

test('FILL: in 9:16 one short wide card fills too little of the band above the face; two stacked cards do (house-style 9)', () => {
  const safe = { x: 60, y: 130, w: 960, h: 930 }, sp = els => ({ id: 's', canvas: 'v', els });
  const card = { k: 'post' }, mark = { k: 'ring' };
  const one = fillProblems(sp([card]), [{ i: 0, x: 100, y: 300, w: 680, h: 300 }], [[0, 1.23]], safe);
  assert.match(one[0], /fills 35 % of the band .* at least 45/);
  assert.deepEqual(fillProblems(sp([card, card]), [{ i: 0, x: 100, y: 200, w: 760, h: 300 }, { i: 1, x: 100, y: 540, w: 760, h: 300 }], [[0, 1.2]], safe), []);
  assert.deepEqual(fillProblems({ ...sp([card]), canvas: undefined }, [{ i: 0, x: 0, y: 0, w: 10, h: 10 }], [[0, 1]], safe), []);  // 16:9: not checked
  assert.deepEqual(fillProblems(sp([mark]), [{ i: 0, x: 0, y: 0, w: 10, h: 10 }], [[0, 1]], safe), []);  // overlays alone: nothing to fill
  assert.equal(FILL_MIN, 0.45);
});

// Kamil 2026-12-05 short "zrobione" i3: a piece up 0.25 s is drawn and never seen (any kind, not only words)
test('seenProblems: a ring up 0.25 s before the card ends is named, one up for the whole card is not', () => {
  const sp = { id: 's', dur: 3, els: [{ k: 'ring', id: 'ul', at: 2.75 }, { k: 'prop', id: 'p', at: 0.2 }] };
  const out = seenProblems(sp);
  assert.equal(out.length, 1); assert.match(out[0], /ul \(ring\) is on screen 0\.25 s/);
});
test('seenProblems: "gone" ends the window; exactly SEEN_MIN_S passes', () => {
  assert.equal(seenProblems({ id: 's', dur: 9, els: [{ k: 'prop', at: 1, gone: 1 + SEEN_MIN_S }] }).length, 0);
  assert.equal(seenProblems({ id: 's', dur: 9, els: [{ k: 'prop', at: 1, gone: 1.5 }] }).length, 1);
});
test('seenProblems: a tick whose X is gone 0.3 s after it appears is named', () => {
  const out = seenProblems({ id: 's', dur: 9, els: [{ k: 'check', id: 'ok', at: 0, x_at: 1.7, gone: 2.0 }] });
  assert.equal(out.length, 1); assert.match(out[0], /X must be seen/);
});
test('seenProblems: an act that ends after the card (cut mid-move) is named, one that holds 0.6 s is not', () => {
  const late = seenProblems({ id: 's', dur: 7, els: [{ k: 'prop', id: 'miotla', at: 6, acts: [{ do: 'move', at: 6.9, d: 0.45 }] }] });
  assert.equal(late.length, 1); assert.match(late[0], /"move" ends at 7\.35 s/);
  assert.equal(seenProblems({ id: 's', dur: 7, els: [{ k: 'prop', at: 5, acts: [{ do: 'hop', at: 5.95 }] }] }).length, 0);
});
test('seenProblems: an exit act may end with its card (the piece is gone, nothing to hold)', () => {
  assert.equal(seenProblems({ id: 's', dur: 3, els: [{ k: 'prop', at: 0, acts: [{ do: 'exit', at: 2.5 }] }] }).length, 0);
});
test('bandProblems: a piece across the caption band is named, pieces above and below are not (fixed camera)', () => {
  const sp = { id: 's', caption_band: [1000, 1180], cam: [{ t: 0, x: 0, y: 0, z: 1 }], els: [{ k: 'prop', id: 'a' }, { k: 'file', id: 'b' }, { k: 'big', id: 'c' }] };
  const out = bandProblems(sp, [{ i: 0, x: 0, y: 130, w: 300, h: 800 }, { i: 1, x: 0, y: 1200, w: 300, h: 300 }, { i: 2, x: 0, y: 900, w: 300, h: 200 }]);
  assert.equal(out.length, 1); assert.match(out[0], /c \(big\) spans y 900..1100/);
  assert.match(bandProblems({ ...sp, cam: 'grow' }, [])[0], /fixed camera stop/);
  assert.match(bandProblems({ ...sp, caption_band: [5, 1] }, [])[0], /y0 < y1/);
});
test('N68 focus: a short with no move onto one element fails (all "cam": "grow"), one camera stop on a piece passes', () => {
  const grow = id => ({ id, canvas: 'v', cam: 'grow', els: [{ k: 'chip', id: 'a' }] });
  assert.match(focusProblems([grow('a'), grow('b'), grow('c')]).join(''), /none of 3 scenes moves onto one element/);
  const on = { ...grow('d'), cam: [{ t: 0, z: 1 }, { t: 1.2, on: 'a' }] };
  assert.deepEqual(focusProblems([grow('a'), grow('b'), on]), []);
  const zoom = { ...grow('e'), cam: [{ t: 0, z: 1 }, { t: 1, z: 1.4 }] }, push = { ...grow('f'), els: [{ k: 'panel', id: 'p', crop: [0, 0, 0.5], crop_at: 0.8 }] };
  assert.deepEqual(focusProblems([grow('a'), grow('b'), zoom]), []); assert.deepEqual(focusProblems([grow('a'), grow('b'), push]), []);
  const noz = { ...grow('g'), cam: [{ t: 0, z: 0.9 }, { t: 1, x: 5, y: 0 }] };  // pg-review r2: a stop without z is no zoom
  assert.match(focusProblems([grow('a'), grow('b'), noz]).join(''), /none of 3/);
  assert.deepEqual(focusProblems([grow('a'), grow('b')]), []);  // under 3 scenes: one scene checked alone, not a short
  assert.deepEqual(focusProblems([{ ...grow('a'), canvas: undefined }, grow('b'), grow('c')]), []);  // 16:9 long not held
});
test('K24 band: under the captions a NEW form, not loose pieces moved down (NOTES_LOG 98)', () => {
  const sp = { id: 's', caption_band: [1000, 1180], cam: [{ t: 0, x: 0, y: 0, z: 1 }],
    els: [{ k: 'flow', id: 'a' }, { k: 'chip', id: 'b' }, { k: 'tag', id: 'c' }] };
  const top = { i: 0, x: 0, y: 130, w: 900, h: 700 };
  const spread = bandProblems(sp, [top, { i: 1, x: 0, y: 1250, w: 300, h: 120 }, { i: 2, x: 500, y: 1500, w: 300, h: 120 }]);
  assert.equal(spread.length, 1); assert.match(spread[0], /only loose pieces \(chip, tag\)/);
  const form = { ...sp, els: [{ k: 'chip', id: 'a' }, { k: 'bars', id: 'b' }, { k: 'tag', id: 'c' }] };  // bars under the band
  assert.deepEqual(bandProblems(form, [top, { i: 1, x: 0, y: 1250, w: 900, h: 300 }, { i: 2, x: 0, y: 1600, w: 300, h: 60 }]), []);
  assert.match(bandProblems(sp, [top, { i: 1, x: 0, y: 200, w: 300, h: 120 }, { i: 2, x: 0, y: 400, w: 300, h: 120 }]).join(''), /nothing under the caption band: half the frame stays empty/);  // nothing below (orch D3 2026-12-05)
});
test('clashes: pieces next to each other keep AIR px of air: 2 px apart is named, 30 px is not, diagonal neighbours are not (NOTES_LOG 96)', () => {
  const sp = { id: 's', dur: 5, els: [{ k: 'tag', id: 'zost', text: 'zostało 14', at: 0 }, { k: 'tag', id: 'wyp', text: 'wypadło 336', at: 0 }] };
  assert.match(clashes(sp, [{ i: 0, x: 0, y: 0, w: 300, h: 70 }, { i: 1, x: 302, y: 0, w: 300, h: 70 }])[0], /px apart/);
  assert.equal(clashes(sp, [{ i: 0, x: 0, y: 0, w: 300, h: 70 }, { i: 1, x: 330, y: 0, w: 300, h: 70 }]).length, 0);
  assert.equal(clashes(sp, [{ i: 0, x: 0, y: 0, w: 300, h: 70 }, { i: 1, x: 310, y: 80, w: 300, h: 70 }]).length, 0);
  // stacked: a file card 10 px under a form (meldunek i4b), a prop too
  const st = { id: 'm', dur: 5, els: [{ k: 'form', id: 'f', at: 0 }, { k: 'prop', id: 'p', at: 0 }] };
  assert.match(clashes(st, [{ i: 0, x: 0, y: 0, w: 600, h: 300 }, { i: 1, x: 100, y: 310, w: 200, h: 200 }])[0], /p \(prop\) are 10 px apart/);
});
test('lonelyPieces: two pieces either side of the caption band are joined by the captions (NOTES_LOG 94)', () => {
  const els = [{ k: 'code', id: 'a', at: 0 }, { k: 'code', id: 'b', at: 0 }, { k: 'prop', id: 'p', at: 0 }];
  const rects = [{ i: 0, x: 140, y: 260, w: 800, h: 450 }, { i: 1, x: 140, y: 1240, w: 800, h: 300 }, { i: 2, x: 140, y: 100, w: 100, h: 100 }];
  const sp = { id: 's', dur: 5, els, cam: [{ t: 0, x: 0, y: 0, z: 1 }], caption_band: [1000, 1180] };
  assert.deepEqual(lonelyPieces(sp, rects), []);
  assert.equal(lonelyPieces({ ...sp, caption_band: undefined }, rects).length, 1);   // without the band: 530 px of nothing
});
test('clashes: a stamp may land on a card (file, form, code, chat) but not on loose words (tag, big) (NOTES_LOG 96)', () => {
  const r = [{ i: 0, x: 0, y: 0, w: 600, h: 300 }, { i: 1, x: 100, y: 100, w: 300, h: 100 }];
  for (const k of ['form', 'code', 'chat']) assert.deepEqual(clashes({ id: 's', dur: 5, els: [{ k, at: 0 }, { k: 'stamp', at: 1 }] }, r), [], k);
  for (const k of ['tag', 'big']) assert.match(clashes({ id: 's', dur: 5, els: [{ k, at: 0 }, { k: 'stamp', at: 1 }] }, r)[0], /a stamp on words/, k);
});

test('HERO: a 9:16 scene needs one text line >= HERO_LINE_PX after the camera (clone test 2026-12-05, NOTES_LOG 101)', () => {
  const sp = { id: 's', canvas: 'v', els: [{ k: 'chat' }, { k: 'big' }] };
  const small = [{ i: 0, h: 52, s: 'Gotowe!' }];
  assert.match(heroProblems(sp, small, [[0, 1.2]])[0], /no hero word: the tallest text line is 62 px/);
  assert.deepEqual(heroProblems(sp, small, [[0, 0.8], [2, 1.7]]), []);  // the camera brings the line to 88 px
  assert.deepEqual(heroProblems(sp, [...small, { i: 1, h: 200, s: '0' }], [[0, 1]]), []);  // a big number is the hero
  assert.deepEqual(heroProblems({ ...sp, canvas: undefined }, small, [[0, 1]]), []);  // 16:9 not checked
  assert.deepEqual(heroProblems(sp, [], [[0, 1]]), []);  // a drawing without words
  assert.equal(HERO_LINE_PX, 84);
});

test('CLIP: a line cut by its own piece is named once; an ellipsis box or a 1 % sliver is not (i8 2026-12-05)', () => {
  const sp = { id: 's', els: [{ k: 'code' }] };
  const out = clippedWords(sp, [{ i: 0, s: 'Do każdego punktu', clip: 0.08 }, { i: 0, s: 'Do każdego punktu', clip: 0.08 }, { i: 0, s: 'ok', clip: 0.01 }, { i: 0, s: 'x' }]);
  assert.equal(out.length, 1);
  assert.match(out[0], /"Do każdego punktu" \(code\) is cut off by its own box \(8 % hidden\)/);
  assert.equal(CLIP_MAX, 0.02);
});

test('replayProblems: a chat starting with the bubble the previous screen ended on = one screen, not two; one prompt = one code block', async () => {
  const { replayProblems } = await import('../scene_check.mjs');
  const chat = (id, ...t) => ({ k: 'chat', id, x: 0, y: 0, msgs: t.map(x => ({ who: 'ai', t: x })) });
  const a = { id: 'a', els: [chat('g', 'Gotowe!')] };
  assert.match(replayProblems([a, { id: 'b', els: [chat('c2', 'Gotowe!', 'Pokaż dowód.')] }]).join(), /b: chat "c2" starts with "Gotowe!".*one screen/);
  assert.deepEqual(replayProblems([{ id: 'a', els: [chat('g', 'Gotowe!', 'Pokaż dowód.')] }]), []);
  assert.deepEqual(replayProblems([a, { id: 'b', els: [chat('c2', 'Inne')] }]), []);
  const code = (id, title) => ({ k: 'code', id, x: 0, y: 0, title, lines: ['x'] });
  assert.match(replayProblems([{ id: 's', els: [code('p1', 'Dopisz w czacie'), code('p2', 'Dopisz w czacie')] }]).join(), /one prompt = one block/);
  assert.deepEqual(replayProblems([{ id: 's', els: [code('p1', 'A'), code('p2', 'B')] }]), []);
});

test('clippedWords: a few hidden pixels of a long line count too (Kamil 2026-12-05: the "y" of "prośby" cut by the code box)', () => {
  const sp = { id: 's', els: [{ k: 'code' }] };
  assert.match(clippedWords(sp, [{ i: 0, s: 'Do każdego punktu z mojej prośby', clip: 0.005, w: 963 }]).join(), /cut off by its own box/);
  assert.deepEqual(clippedWords(sp, [{ i: 0, s: 'ok', clip: 0.001, w: 963 }]), []);  // under 1 px: antialiasing, not a cut
});

// short "bramka" 2026-12-05: a flipped fan card shows its back (the number) and then its face, never both, so the number
// and the card's words are not "printed over each other"; two cards' faces still are checked against each other
test('scene_check: the back and the face of one flipped fan card are not text on text', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'fanflip-'));
  try {
    const f = path.join(d, 'specs.json');
    const sc = { type: 'scene', id: 'ff', canvas: 'v', look: 'paper', layout: 'full', dur: 4, motion: 'tokens', cam: [{ t: 0, x: 0, y: 0, z: 1 }],
      els: [{ k: 'fan', id: 'fan', x: 90, y: 300, w: 900, at: 0.05, flip: true,
        cards: [{ text: 'testy', icon: 'flask-conical', flip_at: 1 }, { text: 'drugie AI', icon: 'eye', flip_at: 2 }] }] };
    fs.writeFileSync(f, JSON.stringify([sc]));
    const r = spawnSync('node', [path.join(import.meta.dirname, '..', 'scene_check.mjs'), f], { encoding: 'utf8' });
    assert.match(r.stdout, /scene_check: 1 scenes/, r.stdout + r.stderr);  // it measured the scene (a crash prints no summary)
    assert.doesNotMatch(r.stdout + r.stderr, /printed over each other/, r.stdout + r.stderr);
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});

test('itemProblems: a tag names one card of a fan, and every card of the fan gets one (NOTES_LOG 112)', () => {
  const fan = { k: 'fan', id: 'fan', cards: [{ text: 'testy' }, { text: 'drugie AI' }] };
  const sc = els => [{ type: 'scene', id: 's', els: [fan, ...els] }];
  const whole = itemProblems(sc([{ k: 'tag', id: 't', to: 'fan', text: 'test = sprawdzenie' }]));
  assert.equal(whole.length, 1); assert.match(whole[0], /points at the whole fan "fan": name the item it means \("fan.0" .. "fan.1"\)/);
  const one = itemProblems(sc([{ k: 'tag', id: 't', to: 'fan.0', text: 'a' }]));
  assert.equal(one.length, 1); assert.match(one[0], /card 1 has no tag while card 0 has one/);
  assert.deepEqual(itemProblems(sc([{ k: 'tag', id: 't', to: 'fan.0', text: 'a' }, { k: 'tag', id: 'u', to: 'fan.1', text: 'b' }])), []);
  assert.deepEqual(itemProblems(sc([{ k: 'tag', id: 't', to: [10, 10], text: 'a' }])), []);  // a point, not a piece
  // pg-review 2026-12-05: an item that is not there (fan.7 on two cards, fan.x) is named, not silently anchored to nothing
  assert.match(itemProblems(sc([{ k: 'tag', id: 't', to: 'fan.7', text: 'a' }])).join('\n'), /points at "fan\.7": fan "fan" has items "fan\.0" \.\. "fan\.1"/);
  assert.match(itemProblems(sc([{ k: 'tag', id: 't', to: 'fan.x', text: 'a' }])).join('\n'), /points at "fan\.x"/);
  const flow = [{ type: 'scene', id: 'f', els: [{ k: 'flow', id: 'fl', steps: [{ text: 'a' }, { text: 'b' }] }, { k: 'tag', id: 't', to: 'fl', text: 'x' }] }];
  assert.equal(itemProblems(flow).length, 1);
});

test('a 9:16 scene with no hero word fails like a clash; the 16:9 long keeps hole and hero as advice (phase A 2026-12-05)', async () => {
  const { failsOnHoleAndHero } = await import('../scene_check.mjs');
  assert.equal(failsOnHoleAndHero({ canvas: 'v' }), true);
  assert.equal(failsOnHoleAndHero({}), false);
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'sc-hero-'));
  try {
    const f = path.join(d, 's.json');
    fs.writeFileSync(f, JSON.stringify([{ type: 'scene', id: 'small', dur: 4, canvas: 'v', look: 'paper', layout: 'full', motion: 'tokens',
      cam: [{ t: 0, x: 0, y: 0, z: 1 }], els: [{ k: 'chip', id: 'c', x: 100, y: 400, text: 'mały napis', at: 0.2 }] }]));
    const r = spawnSync('node', [path.join(import.meta.dirname, '..', 'scene_check.mjs'), f], { encoding: 'utf8' });
    assert.match(r.stdout, /CLASH small: no hero word/, r.stdout + r.stderr);
    assert.equal(r.status, 1, r.stdout + r.stderr);
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});

test('markBeforeText: a ring drawn before the text it marks fails; after it, or around nothing, passes (Kamil 2026-12-04)', () => {
  const s = at => sp([{ k: 'chip', id: 'cena', text: '40 zł', at: 2 }, { k: 'ring', id: 'r', w: 300, h: 120, at }, { k: 'chip', id: 'far', text: 'x', at: 0 }]);
  const rects = [{ i: 0, x: 100, y: 100, w: 260, h: 100 }, { i: 1, x: 80, y: 90, w: 300, h: 120 }, { i: 2, x: 900, y: 900, w: 100, h: 80 }];
  const out = markBeforeText(s(1), rects);
  assert.equal(out.length, 1); assert.match(out[0], /ring r at 1\.00 s marks cena, which enters at 2\.00 s/);
  assert.deepEqual(markBeforeText(s(2.3), rects), []);
});

test('EMPTY: a 9:16 scene whose pieces in fill under 45 % of the band for > 1.5 s fails (short "bramka" formularz, phase B)', () => {
  const safe = { x: 60, y: 130, w: 960, h: 930 };
  const form = { i: 0, x: 90, y: 120, w: 900, h: 330 }, bubble = { i: 1, x: 90, y: 700, w: 900, h: 300 };  // short 3 formularz
  const sp = at => ({ id: 'formularz', canvas: 'v', dur: 6, els: [{ k: 'form', at: 0.05 }, { k: 'chat', at }] });
  const late = emptyProblems(sp(3.33), [form, bubble], [[0, 1]], safe);
  assert.match(late[0], /near empty from 0\.0 to 3\.4 s/);
  assert.deepEqual(emptyProblems(sp(1.2), [form, bubble], [[0, 1]], safe), []);  // under EMPTY_MAX_S: the card is being built
  assert.equal(EMPTY_MAX_S, 1.5);
  assert.deepEqual(emptyProblems({ ...sp(3.33), canvas: undefined }, [form, bubble], [[0, 1]], safe), []);  // 16:9 card, not a scene
  // a 16:9 drawn scene of the long is measured too (orch-long-empty-boards 2026-12-06: boards blank 2-4 s in the long DRY)
  assert.match(emptyProblems({ ...sp(3.33), canvas: undefined, type: 'scene' }, [form, bubble], [[0, 1]], safe)[0], /near empty from 0\.0 to 3\.4 s/);
});

test('K50/R31 kinetic word: a 9:16 big word has depth and may do its verb on the word; a wrong verb or late verb_at fails', async () => {
  const { scene, checkScene, KV_D } = await import('../scene_lib.mjs');
  const { esc: e, icon: i } = await import('../html_lib.mjs');
  const sp = (big, canvas = 'v') => ({ id: 'k', type: 'scene', canvas, ...(canvas ? { layout: 'full' } : {}), dur: 3, look: 'paper', motion: 'tokens', els: [{ k: 'big', id: 'w', t: 'PĘKA', x: 0, y: 0, at: 0.1, ...big }] });
  assert.match(scene(sp({}), e, i), /class="bgv bgd"/);  // the old case: a flat word (K50 "płaskie")
  assert.doesNotMatch(scene(sp({}, null), e, i), /class="bgv bgd"/);  // the long keeps its words as they were
  assert.match(scene(sp({ verb: 'shake', verb_at: 1 }), e, i), /animation:kvshake 0\.45s linear 1\.00s both/);
  assert.match(checkScene(sp({ verb: 'melt', verb_at: 1 })).join('\n'), /"verb" = grow/);
  assert.match(checkScene(sp({ verb: 'fall', verb_at: 2.8 })).join('\n'), /"verb_at"/);
  assert.equal(Object.keys(KV_D).length, 6);
});

test('K52/R45 reveal: a piece lands blurred and turns sharp on its word, hidden 0.6-2.5 s', async () => {
  const { scene, checkScene } = await import('../scene_lib.mjs');
  const { esc: e, icon: i } = await import('../html_lib.mjs');
  const sp = el => ({ id: 'r', type: 'scene', canvas: 'v', layout: 'full', dur: 5, motion: 'tokens', els: [{ k: 'big', id: 'w', t: '92%', x: 0, y: 0, at: 0.2, ...el }] });
  assert.match(scene(sp({ unveil: 1.4 }), e, i), /class="rvl" style="display:block;animation:screveal \.1s linear 1\.40s both"/);
  assert.deepEqual(checkScene(sp({ unveil: 1.4 })), []);
  assert.match(checkScene(sp({ unveil: 0.4 })).join('\n'), /"unveil" = seconds in the card, 0\.6-2\.5 s after "at"/);  // a glitch
  assert.match(checkScene(sp({ unveil: 3.5 })).join('\n'), /"unveil"/);  // hidden too long: a broken card
  // pg-review phase C code-1: a tag / ring / cursor / line is raw html with no box: an unveil there never drew, yet counted
  const tag = { ...sp({}), els: [{ k: 'tag', id: 't', x: 10, y: 10, text: 'x', at: 0.2, unveil: 1.4 }] };
  assert.match(checkScene(tag).join('\n'), /"unveil" does not draw on a tag/);
  assert.equal(stateEvents(tag), 0);
});

test('R42 state change: 16 s of 9:16 drawing with no piece changing on the word fails; one set, flip or prop act passes', () => {
  const sp = els => ({ id: 'st', canvas: 'v', dur: 16, els });
  assert.match(stateProblems(sp([{ k: 'chip', text: 'a' }, { k: 'chip', text: 'b' }]))[0], /0 state change\(s\), need 1/);
  assert.deepEqual(stateProblems(sp([{ k: 'big', t: '5', set: [[3, '6']] }])), []);
  assert.equal(stateEvents({ els: [{ k: 'prop', src: 'file:pp/barrier.svg', acts: [{ do: 'enter', from: 'left', at: 0 }, { do: 'close', at: 2 }] }] }), 1);
  assert.equal(stateEvents({ els: [{ k: 'fan', cards: [{ flip_at: 1 }, { flip_at: 2 }] }] }), 2);
  // a YouTube page: scroll, typed comment, send and each incoming comment are changes; a still page and "type_at" with no text are not
  const yt = { k: 'yt', title: 'T', scroll_at: 2, t: 'Nagraj film', type_at: 3, send_at: 4, msgs: [{ name: 'M', t: 'a', at: 5 }, { name: 'P', t: 'b' }] };
  assert.equal(stateEvents({ els: [yt] }), 4);
  assert.equal(stateEvents({ els: [{ k: 'yt', title: 'T', type_at: 3 }] }), 0);
  assert.deepEqual(stateProblems({ canvas: 'v', dur: 17.5, els: [yt] }), []);
  assert.deepEqual(stateProblems({ ...sp([]), dur: 9 }), []);  // under 15 s: no count
  assert.match(stateProblems({ id: 'lg', type: 'scene', dur: 16, els: [{ k: 'chip', text: 'a' }] })[0], /need 1/);  // a long's scene too (2026-12-06)
});

test('grownRect: a big word with verb grow counts 1.3x about its centre from verb_at; other pieces and earlier times keep their box', () => {
  const r = { i: 0, x: 100, y: 100, w: 200, h: 100 };
  const big = { k: 'big', verb: 'grow', verb_at: 2 };
  assert.equal(KV_GROW, 1.3);
  const g = grownRect(big, r);
  assert.ok(Math.abs(g.w - 260) < 1e-9 && Math.abs(g.h - 130) < 1e-9 && Math.abs(g.x - 70) < 1e-9 && Math.abs(g.y - 85) < 1e-9);
  assert.deepEqual(grownRect(big, r, 1.9), r, 'before verb_at: the word has not grown');
  assert.ok(Math.abs(grownRect(big, r, 2).w - 260) < 1e-9);
  assert.deepEqual(grownRect({ k: 'big' }, r), r);
  assert.deepEqual(grownRect({ k: 'chip', verb: 'grow' }, r), r);
});

test('one mouse a card: a cursor that comes in before the one on screen clicked, or a "gone" past the next entrance, is named', () => {
  const c = (id, at, click_at, more = {}) => ({ k: 'cursor', id, from: 'a', to: 'b', at, click_at, ...more });
  assert.deepEqual(mouseProblems({ id: 's', els: [c('k1', 0.2, 1.0), c('k2', 1.0, 2.0), { k: 'big', t: 'x' }] }), []);
  assert.match(mouseProblems({ id: 's', els: [c('k1', 0.2, 2.0), c('k2', 1.5, 3.0)] })[0], /s: cursor k2 comes in at 1\.50 s, before k1 clicks \(2\.00 s\): two pointers/);
  assert.match(mouseProblems({ id: 's', els: [c('k1', 0.2, 1.0, { gone: 4 }), c('k2', 1.5, 3.0)] })[0], /cursor k1 stays to 4\.00 s, after k2 comes in \(1\.50 s\)/);
  assert.deepEqual(mouseProblems({ id: 's', els: [c('k1', 0.2, 1.0)] }), []);
  assert.match(mouseProblems({ id: 's', _held: [c('h', 0, 2.0)], els: [c('k2', 1.0, 3.0)] })[0], /k2 comes in/, 'a held cursor counts');
});

test('START: a 9:16 card is never bare paper at its start (orch-reopen3-d1-blank-top)', () => {
  const card = (...ats) => ({ id: 'inna', canvas: 'v', els: ats.map((at, i) => ({ k: 'prop', id: `p${i}`, at })) });
  assert.match(blankStartProblems(card(0.1, 0.2))[0], /inna: its first piece comes in at 0\.10 s: the card is bare paper/);
  assert.deepEqual(blankStartProblems(card(0, 0.2)), []);
  assert.deepEqual(blankStartProblems(card(START_MAX_S, 1)), []);
  assert.match(blankStartProblems({ ...card(0.3), els: [{ k: 'ring', at: 0 }, { k: 'big', at: 0.3 }] })[0], /0\.30 s/, 'an overlay does not fill the card');
  assert.deepEqual(blankStartProblems({ ...card(0.4), _held: [{ k: 'big', at: 0 }] }), [], 'pieces held over from the card before');
  assert.deepEqual(blankStartProblems({ ...card(0.4), canvas: undefined }), [], '16:9 cards that are not drawn scenes come in over the face');
  assert.match(blankStartProblems({ ...card(0.4), canvas: undefined, type: 'scene' })[0], /0\.40 s/, 'a long scene board is bare paper too (orch-long-empty-boards)');
});

test('an empty command box is not held on screen before its text (orch-empty-frames-d1)', () => {
  const code = (at, typeAt) => ({ k: 'code', id: 'tekst', at, type_at: typeAt, lines: ['x'] });
  assert.match(blankBoxProblems({ id: 's', els: [code(0, 2.5)] })[0], /s: code tekst stands empty 2\.50 s/);
  assert.deepEqual(blankBoxProblems({ id: 's', els: [code(2.1, 2.5), { k: 'big', t: 'x' }] }), []);
  // orch-dry13-placeholder-tiles 2026-12-06: a grid is empty tiles until its first fill
  const grid = (at, fill) => ({ k: 'grid', id: 'g', n: 24, cols: 6, at, fill });
  assert.match(blankBoxProblems({ id: 's', els: [grid(1, [[11.2, 24, 'ok']])] })[0], /s: grid g stands as empty tiles 10\.00 s/);
  assert.match(blankBoxProblems({ id: 's', els: [{ ...grid(0, [[5.2, 1, 'bad']]), show: [[1.7, 20], [4.2, 40]] }] })[0], /empty tiles 3\.50 s/);  // ch5_komunikaty
  assert.deepEqual(blankBoxProblems({ id: 's', els: [{ ...grid(0, [[13.1, 1, 'bad']]), show: [[13, 1]] }] }), []);  // tiles come with their count
  assert.deepEqual(blankBoxProblems({ id: 's', els: [grid(1, [[1.3, 24, 'ok'], [11, 24, 'ok']])] }), []);
  assert.deepEqual(blankBoxProblems({ id: 's', els: [grid(1, undefined)] }), []);  // no fill: a grid drawn as it is
  assert.deepEqual(blankBoxProblems({ id: 's', els: [code(1, 1 + BLANK_BOX_MAX_S)] }), []);
  assert.match(blankBoxProblems({ id: 's', els: [{ k: 'term', id: 'r', at: 0.2, cmd_at: 3, cmd: 'ls' }] })[0], /term r stands empty 2\.80 s/);
  assert.deepEqual(blankBoxProblems({ id: 's', els: [{ k: 'term', id: 'r', at: 0.2, cmd: 'ls' }] }), []);  // default cmd_at = at + 0.5
});

test('bandProblems: each half of a full-screen scene has a piece by EMPTY_MAX_S (orch note D3 final 2026-12-05: 0:22-0:26 the lower half empty)', () => {
  const sp = (atBelow, atAbove = 0) => ({ id: 'bramka', caption_band: [1000, 1180], cam: [{ t: 0, x: 0, y: 0, z: 1 }],
    els: [{ k: 'term', at: atAbove }, { k: 'prop', at: atBelow }] });
  const rects = [{ i: 0, x: 90, y: 300, w: 900, h: 500 }, { i: 1, x: 110, y: 1230, w: 280, h: 250 }];
  assert.match(bandProblems(sp(4.2), rects).join(''), /the half under the caption band is empty until 4.20 s \(at most 1.5\)/);  // the D3 lock came in on its word
  assert.deepEqual(bandProblems(sp(0.4), rects), []);  // the lock in with the card, it snaps on its word
  assert.match(bandProblems(sp(0.4, 2.0), rects).join(''), /half over the caption band is empty until 2.00 s/);
  assert.deepEqual(bandProblems(sp(EMPTY_MAX_S), rects), []);
});


test('halfFillProblems: each half of a caption-band scene is measured alone (orch-halfempty-fullcards, finals 07/08)', () => {
  // finale 07 "instrukcje": a 300 px note alone under the captions, the big word 6 s later -> 13 % of that half drawn
  const sp = { id: 'instrukcje', canvas: 'v', dur: 9.6, caption_band: [1000, 1180], cam: [{ t: 0, x: 0, y: 0, z: 1 }],
    els: [{ k: 'head', at: 0 }, { k: 'form', at: 0.1 }, { k: 'prop', at: 0.1 }, { k: 'big', at: 6.0 }] };
  const top = [{ i: 0, x: 90, y: 140, w: 900, h: 260 }, { i: 1, x: 90, y: 480, w: 900, h: 420 }];
  const lone = [...top, { i: 2, x: 110, y: 1220, w: 300, h: 300 }, { i: 3, x: 470, y: 1245, w: 540, h: 230 }];
  const bad = halfFillProblems(sp, lone);
  assert.equal(bad.length, 1); assert.match(bad[0], /the half under the caption band is near empty from 0\.0/);
  // the fix: the big word in with the card (it answers on its word later), a bigger note -> the half is drawn from the start
  const fixed = { ...sp, els: sp.els.map((e, i) => (i === 3 ? { ...e, at: 0.1 } : e)) };
  assert.deepEqual(halfFillProblems(fixed, [...top, { i: 2, x: 100, y: 1190, w: 360, h: 360 }, { i: 3, x: 500, y: 1215, w: 520, h: 230 }]), []);
  assert.deepEqual(halfFillProblems({ ...sp, caption_band: undefined }, lone), [], 'no band: a split card with the face pane is not measured here');
  assert.deepEqual(halfFillProblems({ ...sp, canvas: 'h' }, lone), [], '16:9 long: not measured');
  // a half empty only while its first piece builds (<= EMPTY_MAX_S) passes
  const late = { ...fixed, els: fixed.els.map((e, i) => (i >= 2 ? { ...e, at: 1.0 } : e)) };
  assert.deepEqual(halfFillProblems(late, [...top, { i: 2, x: 100, y: 1190, w: 360, h: 360 }, { i: 3, x: 500, y: 1215, w: 520, h: 230 }]), []);
  // a scene it cannot measure is named, not passed (pg-review run8: a band from 0 gave a NaN share; two stops were skipped)
  assert.match(halfFillProblems({ ...sp, caption_band: [0, 1180] }, lone)[0], /cannot be measured/);
  assert.match(halfFillProblems({ ...sp, caption_band: [1000, 1850] }, lone)[0], /cannot be measured/);
  assert.match(halfFillProblems({ ...sp, cam: [{ t: 0, x: 0, y: 0, z: 1 }, { t: 3, x: 0, y: 200, z: 1.2 }] }, lone)[0], /one still camera stop/);
});

test('paneFillProblems: the drawing under a split card\'s headline is measured without the headline (orch-sparse-split-card-07, K111)', () => {
  // finale 07 "skrot": the headline spans the width, a 330 px strip comes in at 1.37 s -> the box of all pieces passed
  const sp = { id: 'skrot', canvas: 'v', dur: 6.4, layout: 'split_full', els: [{ k: 'prop', at: 1.37 }, { k: 'head', at: 0 }] };
  const safe = { x: 60, y: 130, w: 960, h: 760 }, cam = [[0, 1]];
  const rects = [{ i: 0, x: 40, y: 250, w: 330, h: 590 }, { i: 1, x: 0, y: 0, w: 900, h: 180 }];
  const bad = paneFillProblems(sp, rects, cam, safe);
  assert.equal(bad.length, 1); assert.match(bad[0], /skrot: the drawing under the headline fills 3\d % of its pane from 0\.0/);
  // the fix: the strip in with the card, a big word beside it -> the pane is drawn from the start
  const fixed = { ...sp, els: [{ k: 'prop', at: 0.1 }, { k: 'head', at: 0 }, { k: 'big', at: 0.1 }] };
  assert.deepEqual(paneFillProblems(fixed, [...rects, { i: 2, x: 450, y: 380, w: 500, h: 200 }], cam, safe), []);
  // a zoomed-out camera shrinks the drawing on the frame: measured after its scale
  assert.equal(paneFillProblems(fixed, [...rects, { i: 2, x: 450, y: 380, w: 500, h: 200 }], [[0, 0.4]], safe).length, 1);
  // a build of exactly 1.5 s passes (float steps), a caption-band card is left to halfFillProblems, 16:9 is not measured
  assert.deepEqual(paneFillProblems({ ...fixed, els: fixed.els.map(e => (e.k === 'head' ? e : { ...e, at: 1.5 })) }, [...rects, { i: 2, x: 450, y: 380, w: 500, h: 200 }], cam, safe), []);
  assert.deepEqual(paneFillProblems({ ...sp, caption_band: [1000, 1180] }, rects, cam, safe), []);
  assert.deepEqual(paneFillProblems({ ...sp, canvas: 'h' }, rects, cam, safe), []);  // a 16:9 card that is not a drawn scene
  assert.equal(paneFillProblems({ ...sp, canvas: 'h', type: 'scene' }, rects, cam, safe).length, 1, 'a long scene board is measured (orch-long-empty-boards)');
});

test('a quote or post writes itself on; kept whole only with a reason (Kamil 2026-12-06 "teksty ... moga sie pisac")', async () => {
  const { unwritten } = await import('../scene_check.mjs');
  const { writeOn, writeEnd } = await import('../scene_lib.mjs');
  assert.match(unwritten({ id: 's', els: [{ k: 'post', id: 'p', t: 'Mam swój sposób', write: false }] })[0], /no "write_why"/);
  assert.deepEqual(unwritten({ id: 's', els: [{ k: 'post', id: 'p', t: 'x', write: false, write_why: 'a logo line, read at once' }, { k: 'quote', t: 'y' }] }), []);
  const html = writeOn({ t: 'ab *cd* ef' }, 1, 'ab <span class="qch">cd</span> ef');
  assert.equal((html.match(/class="wro"/g) ?? []).length, 3);
  assert.match(html, /<span class="qch"><span class="wro" style="animation:scfade \.12s linear 1\.13s both">cd<\/span><\/span>/);
  assert.equal(writeOn({ t: 'ab', write: false }, 1, 'ab'), 'ab');
  assert.ok(Math.abs(writeEnd({ t: 'ab *cd*' }, 1) - (1 + 5 / 24)) < 1e-9);
});

test('a 16:9 full card with a chip in one corner and a small panel in the other is near empty (orch DRY 15:16 637-646 s)', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'sc-empty16-'));
  try {
    const f = path.join(d, 'specs.json');
    const card = extra => ({ id: 'ch3_formularz', type: 'scene', dur: 15.8, els: [
      { k: 'chip', id: 'zrob', x: 140, y: 80, text: 'W czasie zrób 1/3', at: 0 },
      { k: 'form', id: 'ust', x: 1300, y: 600, w: 460, title: 'Ustawienia', fields: [{ label: 'Model', value: 'Sonnet' }], at: 0 },
      { k: 'flow', id: 'f', x: 140, y: 300, steps: [{ text: 'Formularz' }, { text: 'Test' }, { text: 'Błąd' }, { text: 'Poprawka' }], at: 7.5 },
      ...extra] });
    const run = sc => { fs.writeFileSync(f, JSON.stringify([sc])); return spawnSync('node', [path.join(import.meta.dirname, '..', 'scene_check.mjs'), f], { encoding: 'utf8', cwd: d }); };
    const r = run(card([]));
    // the two pieces span the whole band (the old box measure passed it); together they cover ~4 % of the frame
    assert.match(r.stdout, /ch3_formularz: the screen is near empty from 0\.0 to 7\.5 s .*covering under 20 % of the frame/, r.stdout + r.stderr);
    assert.equal(r.status, 1);
    const filled = run(card([{ k: 'prop', id: 'p', x: 140, y: 300, w: 900, src: 'ph:rocket', at: 0, acts: [{ do: 'roll', at: 3 }] }]));
    assert.doesNotMatch(filled.stdout, /near empty from 0\.0/, filled.stdout);  // the main drawing in with the card: measured as filled
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});

test('phone screens: a screen of another shape than the phone, or one that does not load, is named (Kamil 2026-12-14, NOTES_LOG 212)', async () => {
  const { shotFitProblems } = await import('../scene_check.mjs');
  const box = { bw: 385, bh: 833 };  // the screen of a 420 px phone (scene_lib PHONE.screen = 844 / 390)
  // two real captures of an app: its column at the phone's shape (724x1568), and its whole window (841x1400)
  assert.deepEqual(shotFitProblems({ id: 'app' }, [{ src: 'file:///w/app_screens/column.png', w: 724, h: 1568, ...box }]), []);
  assert.deepEqual(shotFitProblems({ id: 'app' }, [{ src: 'file:///w/app_screens/window.png', w: 841, h: 1400, ...box }]),
    ["app: phone screen window.png is 841x1400 (1.66) on a 2.16 screen: its sides would be cut off; capture the app at the phone's shape"]);
  assert.match(shotFitProblems({ id: 'c' }, [{ src: 'file:///w/long.png', w: 400, h: 2000, ...box }])[0], /its bottom would be cut off/);
  assert.deepEqual(shotFitProblems({ id: 'c' }, [{ src: 'file:///w/gone.png', w: 0, h: 0, ...box }]), ['c: phone screen gone.png does not load (the file is missing or is not a picture)']);
});


test('textPadProblems: a word edge to edge on its plate fails (2026-12-14: a word 3 px from the tag edge)', async () => {
  const { textPadProblems, PAD_EM, PAD_PX } = await import('../scene_check.mjs');
  const sp = { id: 'c', els: [{ k: 'prop' }] };
  const real = { i: 0, s: 'bezpieczeństwo', fs: 38, l: 3, r: 4, t: 40, b: 45 };  // measured by measureTextPads on the card
  const out = textPadProblems(sp, [real]);
  assert.equal(out.length, 1);
  assert.match(out[0], /"bezpieczeństwo" \(prop\) sits 3 px from the edge of its plate/);
  assert.deepEqual(textPadProblems(sp, [{ ...real, l: 38 * PAD_EM + 1, r: 30 }]), []);  // a margin of 0.3 em passes
  assert.deepEqual(textPadProblems(sp, [{ ...real, s: 'sieć', l: 120, r: 121 }]), []);
  assert.deepEqual(textPadProblems(sp, [{ i: 0, s: '20 $', fs: 145, l: PAD_PX + 3, r: 30, t: 20, b: 20 }]), []);  // big type, 19 px
  assert.deepEqual(textPadProblems(sp, [{ ...real, t: -20 }]), []);  // a line the plate does not hold top to bottom is not on it
});

test('a screenshot whose numbers nobody could read fails the scene by name (review of 2026-12-25: it passed as a picture without numbers)', async () => {
  const { ocrImage } = await import('../scene_check.mjs');
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'ocr-')), png = path.join(d, 'my panel.png');
  try {
    spawnSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=white:s=600x300', '-frames:v', '1', png]);
    const url = pathToFileURL(png).href;
    assert.match(ocrImage(url, 'tesseract-missing').bad, /my panel\.png could not be read: tesseract-missing is not installed/);
    if (spawnSync('tesseract', ['--version']).status === 0) assert.match(ocrImage(url, 'tesseract', 'xyz').bad, /could not be read: .*(xyz|language)/i);  // no data for a language
    assert.deepEqual(ocrImage('data:image/png;base64,AA'), { text: '' });
    const svg = path.join(d, 'capture.svg'); fs.writeFileSync(svg, '<svg xmlns="http://www.w3.org/2000/svg"/>');  // the program's error held the whole file
    assert.deepEqual(ocrImage(pathToFileURL(svg).href), { bad: 'capture.svg is an svg, and a window shows a capture: save the capture as PNG' });
    const f = path.join(d, 's.json');
    fs.writeFileSync(f, JSON.stringify([{ type: 'scene', id: 'win', dur: 4, canvas: 'v', look: 'paper', layout: 'full', motion: 'tokens', cam: [{ t: 0, x: 0, y: 0, z: 1 }], els: [{ k: 'panel', id: 'p', x: 90, y: 300, w: 900, h: 450, img: url, at: 0 }] }]));
    fs.writeFileSync(path.join(d, 'tesseract'), '#!/bin/sh\necho "Error opening data file pol.traineddata" >&2; exit 1\n', { mode: 0o755 });  // a machine without the Polish data
    const r = spawnSync('node', [path.join(import.meta.dirname, '..', 'scene_check.mjs'), f], { encoding: 'utf8', env: { ...process.env, PATH: `${d}:${process.env.PATH}` } });
    assert.match(r.stdout, /CLASH win: the numbers in my panel\.png could not be read: Error opening data file pol/, r.stdout + r.stderr); assert.equal(r.status, 1);
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});
