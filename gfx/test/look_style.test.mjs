// node --test gfx/test/*.test.mjs   (look_style.mjs: the look of a drawing as one token; boards: gfx/look_board.mjs)
import test from 'node:test';
import assert from 'node:assert/strict';
import { LOOKS, lookSvg, bandMap, lightness } from '../look_style.mjs';
import { paperSvg, INK } from '../paper_style.mjs';
import { DRAWINGS, boardHtml } from '../look_board.mjs';

const art = DRAWINGS.rachunek();

test("'paper' is the house look byte for byte, and the only one picked", () => {
  assert.equal(lookSvg(art, 'paper'), paperSvg(art));
  assert.equal(lookSvg(art), paperSvg(art));
  assert.deepEqual(Object.keys(LOOKS).filter(k => LOOKS[k].picked), ['paper']);  // nothing else wired before Kamil picks
});

test('every look keeps the words of the drawing and returns one svg', () => {
  for (const look of Object.keys(LOOKS)) {
    const out = lookSvg(art, look, { id: look });
    assert.match(out, /^<svg[^>]*>[\s\S]*<\/svg>$/, look);
    for (const w of ['RACHUNEK', '1000 zł']) assert.ok(out.includes(w), `${look}: ${w}`);
    const n = (art.match(/<text\b/g) || []).length;  // 'paper' draws its blurred shadow copy of the words too
    assert.equal((out.match(/<text\b/g) || []).length, look === 'paper' ? 2 * n : n, `${look}: text count`);
  }
});

test('a text is never painted with a pattern or a wash', () => {
  for (const look of Object.keys(LOOKS)) {
    const t = lookSvg(art, look, { id: 't' }).match(/<text\b[^>]*>/g) || [];
    assert.ok(t.every(x => /fill="#[0-9a-fA-F]{3,8}"/.test(x)), look);
  }
});

test('unknown look and non-svg input are refused', () => {
  assert.throws(() => lookSvg(art, 'fancy3d'), /unknown look/);
  assert.throws(() => lookSvg('<div/>', 'flat'), /not an <svg>/);
});

test('bandMap: ink keeps its own colour, lightness picks the band', () => {
  const m = bandMap([INK, '#000000', '#ffffff', '#2b7fb8'], ['a', 'b', 'c'], 'ink', [0.3, 0.6]);
  assert.deepEqual(m, { [INK]: 'ink', '#000000': 'a', '#ffffff': 'c', '#2b7fb8': 'b' });
  assert.ok(Math.abs(lightness('#fff') - 1) < 1e-9);
});

test('a board shows every look of one drawing, numbered', () => {
  const html = boardHtml('gora');
  for (const [i, k] of Object.keys(LOOKS).entries()) assert.ok(html.includes(`${i + 1}. ${LOOKS[k].name}`), k);
});
