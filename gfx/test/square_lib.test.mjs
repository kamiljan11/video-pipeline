// node --test gfx/test/*.test.mjs   (square_lib.mjs: the YouTube square of a post graphic or slide, from the same data)
import test from 'node:test';
import assert from 'node:assert/strict';
import { pickSquare, share, whyPadded, SQ } from '../square_lib.mjs';
import { postHtml, squareCss } from '../post_gfx.mjs';
import { slideHtml } from '../carousel_gfx.mjs';

test('the share is the drawn area over the square the picture lands on (a 4:5 page pads to its longer side)', () => {
  assert.equal(share(1350 * 1350, 1080, 1350), 1);
  assert.equal(share(540 * 540, 1080, 1080), 0.25);
});

test('a square is kept only when its drawing is at least as big a share as padded, and only if it passed its gates', () => {
  const tries = [{ how: 'stack', problems: [], share: 0.2 }, { how: 'side', problems: [], share: 0.3 }, { how: 'x', problems: ['cut'], share: 0.9 }];
  assert.equal(pickSquare(tries, 0.25).how, 'side');        // the biggest drawing that passed
  assert.equal(pickSquare(tries, 0.31), null);              // smaller than padded: padding wins
  assert.equal(pickSquare([{ how: 'stack', problems: ['cut'], share: 1 }], 0), null);  // nothing passed its gates
  assert.match(whyPadded(tries, 0.31), /30 % of the square \(side\) vs 31 % padded/);
  assert.match(whyPadded([{ how: 'stack', problems: ['the text runs into the footer'], share: 1 }], 0), /stack: the text runs into the footer/);
});

test('the square page is 1080 high; side puts the drawing in its own column, the words unchanged', () => {
  assert.match(squareCss('stack'), new RegExp(`height:${SQ}px`));
  const g = { type: 'list', title: 'Trzy drobiazgi', items: [{ h: 'Jeden', t: 'raz' }, { h: 'Dwa', t: 'dwa' }] };
  const art = '<svg viewBox="0 0 10 10"></svg>';
  assert.match(postHtml(g, art, 'side'), /class="pg has-art side"/);
  assert.doesNotMatch(postHtml(g, null, 'side'), /side"/);  // no drawing: nothing to put beside the words
  assert.doesNotMatch(postHtml(g, art), /height:1080px/);   // the 4:5 page untouched
  const c = { slides: [{ type: 'hook', title: 'Hak' }, { type: 'idea', head: 'Głowa', text: 'Myśl jedna', art: 'a.svg' }, { type: 'call', call: 'Zapisz' }] };
  const side = slideHtml(c, 1, art, 'side');
  assert.match(side, /<div class="mid idea card has-art side"><div class="col"><div class="hd">Głowa<\/div><div class="tx tx-fit">Myśl jedna<\/div><\/div><div class="art"><svg/);
  assert.equal((side.match(/<svg/g) || []).length, 1);     // the drawing once
  assert.equal(slideHtml(c, 1, art, 'stack').replace(/<style>[\s\S]*<\/style>/, ''), slideHtml(c, 1, art).replace(/<style>[\s\S]*<\/style>/, ''));
});
