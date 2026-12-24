// node --test gfx/test/*.test.mjs   (post_paper.mjs: the paper look of a post graphic and a carousel slide)
import test from 'node:test';
import assert from 'node:assert/strict';
import { ART_MAX, LOOKS, PAPER_BG, artWords, checkArt, hookTitle, unstar } from '../post_paper.mjs';
import { propArtSvg } from '../prop_art.mjs';

// a drawing as a film's post_art.py writes it (paper_art: ink outline, flat fill, a word in Montserrat)
const ART = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="100%"><path d="M10 10 H390 V390 H10 Z" fill="#fffdf7" stroke="#16181d" stroke-width="6"/>'
  + '<text x="200" y="200" text-anchor="middle" font-family="Montserrat, Arial, sans-serif" font-weight="800" font-size="40" fill="#16181d">plan 20 $ &amp; reszta</text></svg>';

test('a drawing of the house look passes: a paper_art svg and a prop of prop_art.mjs', () => {
  assert.deepEqual(checkArt(ART), []);
  assert.deepEqual(checkArt(propArtSvg('gavel')), []);
  assert.deepEqual(LOOKS, ['card', 'paper']);
});

test('a drawing that could load, run or link anything is refused, by name', () => {
  const inside = x => `<svg viewBox="0 0 10 10">${x}</svg>`;
  for (const [x, want] of [[inside('<script>alert(1)</script>'), 'script'], [inside('<image href="file:///etc/passwd"/>'), 'image'],
    [inside('<foreignObject><iframe src="file:///etc/passwd"></iframe></foreignObject>'), 'foreignObject'],
    [inside('<rect fill="url(http://x/y)"/>'), 'url('], [inside('<rect onload="x()"/>'), 'onload='], [inside('<use href="#a"/>'), 'use'],
    [inside('<style>@import "x"</style>'), 'style'], [inside('<animate attributeName="x"/>'), 'animate']])
    assert.ok(checkArt(x)[0].includes(want), `${want}: ${checkArt(x)}`);
  // review 2026-12-14: whatever is not a shape or a word, and every way out of the drawing
  for (const [x, want] of [['<svg viewBox="0 0 1 1"></svg><div style="position:fixed;inset:0">hi</div><svg viewBox="0 0 1 1"></svg>', 'exactly one'],
    [inside('<form action="http://x"><button>b</button></form>'), '<form>'], [inside('<video/>'), '<video>'], [inside('<base/>'), '<base>'],
    [inside('<svg:script>x</svg:script>'), 'svg'], [inside('<!-- <text>x</text> -->'), 'comment'], [inside('<![CDATA[x]]>'), 'CDATA'],
    [inside('<rect style="fill:u\\72l(http://x/a.png)"/>'), 'style='], [inside('<rect fill="image-set(\'http://x\' 1x)"/>'), 'image-set'],
    [inside('<rect fill="u\\72l(x)"/>'), '\\']])
    assert.ok(checkArt(x)[0]?.includes(want), `${want}: ${checkArt(x)}`);
  assert.match(checkArt(inside('<rect mask="url&#40;https://e.example/x)"/>'))[0], /character reference/);
  assert.match(checkArt(inside('<path data-a=">" mask="url&#40;https://e.example/x)"/>'))[0], /character reference/);
  assert.match(checkArt(inside('<rect mask="url&#x28;https://e.example/x)"/>'))[0], /character reference/);
  assert.deepEqual(checkArt(inside('<text font-style="italic" x="1">a &#38; b</text>')), []);  // words may carry one, and font-style is no style
  assert.deepEqual(checkArt(inside('<rect fill="url(#grad)"/>')), []);  // a gradient inside the drawing is fine
  assert.match(checkArt('<div>x</div>')[0], /<svg viewBox/);
  assert.match(checkArt('<svg><path d="M0 0"/></svg>')[0], /viewBox/);
  assert.match(checkArt(5)[0], /one <svg>/);
  assert.match(checkArt(`<svg viewBox="0 0 1 1">${'x'.repeat(ART_MAX)}</svg>`)[0], /at most/);
});

test('the words of a drawing are its <text> elements, entities read back', () => {
  assert.deepEqual(artWords(ART), ['plan', '20', '$', '&', 'reszta']);
  assert.deepEqual(artWords('<svg viewBox="0 0 1 1"><text>a <tspan>b</tspan></text><path d="M0 0"/><text>c</text></svg>'), ['a', 'b', 'c']);
  assert.deepEqual(artWords(undefined), []);
  // numeric and named entities read back as drawn; a <text> kept in <defs> is not drawn
  assert.deepEqual(artWords('<svg viewBox="0 0 1 1"><defs><text>ghost</text></defs><text>l&#39;eau 5&#x2019;000&nbsp;zł żółć</text></svg>'), ["l'eau", '5\u2019000', 'zł', 'żółć']);
});

test('the *part* of a title becomes the tilted block; punctuation and a short lower-case word go with it', () => {
  assert.equal(hookTitle('Ta sama cena, *mniej AI*'), 'Ta sama cena, <span class="hkb">mniej AI</span>');
  assert.equal(hookTitle('Za błąd AI *płaci firma*, nie chatbot'), 'Za błąd AI <span class="hkb">płaci firma,</span> nie chatbot');
  assert.equal(hookTitle('20 $ z cennika to *cena na próbę*'), '20 $ z cennika <span class="hkg">to <span class="hkb">cena na próbę</span></span>');
  assert.equal(hookTitle('bez gwiazdek'), 'bez gwiazdek');
  assert.equal(unstar('a *b* c'), 'a b c');
  assert.match(PAPER_BG, /class="flowbg"/);
});
