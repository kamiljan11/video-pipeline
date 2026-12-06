// node --test gfx/test/*.test.mjs   (art_lib.mjs + the "art" / "step" / "look" fields of carousel_gfx.mjs and post_gfx.mjs)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs'; import os from 'os'; import path from 'path';
import { spawnSync } from 'child_process';
import { artProblems, readArt } from '../art_lib.mjs';
import { checkCarousel, slideHtml, slideWords } from '../carousel_gfx.mjs';
import { checkPostGfx, postHtml } from '../post_gfx.mjs';

const GOOD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50" width="100%"><g><rect x="1" y="1" width="20" height="10" fill="#fff"/><text x="5" y="9">ok</text></g></svg>';

test('a plain drawing passes; script, handlers, links, foreign content and entities are refused', () => {
  assert.deepEqual(artProblems(GOOD), []);
  const evil = [
    '<svg><script>alert(1)</script></svg>', '<svg><g onload="x()"/></svg>', '<svg><image href="file:///etc/passwd"/></svg>',
    '<svg><use xlink:href="#a"/></svg>', '<svg><foreignObject><iframe/></foreignObject></svg>', '<!DOCTYPE svg><svg></svg>',
    '<svg><rect style="fill:url(http://x/y)"/></svg>', 'not an svg', '<svg><rect/>',
    '<svg><g/onload="alert(1)"></g></svg>', '<svg><rect x="1"onclick="alert(1)"/></svg>', '<svg><rect style="fill:\\75 rl(http://x/y)"/></svg>',
    '<svg><rect style="fill:&#117;rl(http://x/y)"/></svg>',
    `<svg style="background:image-set('http://127.0.0.1/x' 1x)"><rect/></svg>`, `<svg><rect style="fill:src('http://x/y')"/></svg>`,
  ];
  for (const s of evil) assert.ok(artProblems(s).length > 0, s);
  assert.ok(artProblems(`<svg style="background:url&lpar;'http://x/y')"><rect/></svg>`).length > 0);  // a named reference hides url( (review r3)
  assert.deepEqual(artProblems('<svg><text>A &amp; B &lt; C</text></svg>'), []);
  assert.deepEqual(artProblems('<svg><rect fill="url(#grad)"/></svg>'), []);  // a reference inside the drawing is fine
});

test('readArt: a bare file name only; the root tag fills its box, an inner width stays', () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'art-'));
  try {
    fs.writeFileSync(path.join(d, 's01.svg'), GOOD);
    const svg = readArt(d, 's01.svg');
    assert.match(svg, /^<svg width="100%" height="100%" preserveAspectRatio="xMidYMid meet"/);
    assert.match(svg, /<rect x="1" y="1" width="20"/);
    assert.equal((svg.match(/<svg[^>]*width=/g) ?? []).length, 1);
    for (const bad of ['../s01.svg', '/etc/passwd', 's01.png', 'a/b.svg']) assert.throws(() => readArt(d, bad), /bare \.svg/);
    fs.writeFileSync(path.join(d, 'bad.svg'), '<svg><script/></svg>');
    assert.throws(() => readArt(d, 'bad.svg'), /not a drawing element/);
    assert.throws(() => readArt(d, 'missing.svg'), /ENOENT/);
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});

const steps = (more = {}) => ({ theme: 'kamiljan', look: 'paper', slides: [
  { type: 'hook', title: 'Siedem miejsc, w których AI zawodzi', art: 's01.svg' },
  { type: 'step', num: '1', head: 'Przytakuje', text: 'Zadaj pytanie zamiast stwierdzenia.', art: 's02.svg' },
  { type: 'step', num: '2', head: 'Zmyśla', text: 'Poproś o cytat i adres.' },
  { type: 'idea', text: 'Jedna myśl na slajd.' },
  { type: 'call', title: 'Które widzisz u siebie?', call: 'Zapisz na później' }], ...more });

test('carousel: step slides, art names and the paper look are checked', () => {
  assert.deepEqual(checkCarousel(steps()), []);
  const bad = checkCarousel(steps({ look: 'neon', slides: [...steps().slides.slice(0, 1), { type: 'step', text: 'x', art: '../a.svg' }, ...steps().slides.slice(2)] }));
  for (const want of ['"look"', 'a step needs its "head"', '"art" = a bare .svg']) assert.ok(bad.some(b => b.includes(want)), `${want}\n${bad.join('\n')}`);
  assert.deepEqual(slideWords(steps().slides[1]), ['1', 'Przytakuje', 'Zadaj', 'pytanie', 'zamiast', 'stwierdzenia.']);
});

test('carousel html: the drawing goes inline into .art, the paper css only with look paper', () => {
  const c = steps();
  const html = slideHtml(c, 1, GOOD);
  assert.match(html, /class="mid step has-art"/);
  assert.match(html, /<div class="art"><svg/);
  assert.match(html, /class="no">1</);
  assert.match(html, /--paper/);
  assert.doesNotMatch(slideHtml({ ...c, look: undefined }, 2), /var\(--paper,#FAFAF8\)/);
  assert.doesNotMatch(slideHtml(c, 2), /class="art"/);
});

test('carousel: the prompt box counts as words and is drawn under the text', () => {
  const c = steps();
  c.slides[1] = { ...c.slides[1], text: 'Napisz:', prompt: 'Oceń ten pomysł, wypisz argumenty za i przeciw.' };
  assert.deepEqual(checkCarousel(c), []);
  assert.ok(slideWords(c.slides[1]).includes('Oceń'));
  assert.match(slideHtml(c, 1, GOOD), /<div class="pr tx-fit">Oceń ten pomysł.*<\/div><div class="art">/);
  c.slides[1].prompt = 'x'.repeat(300);
  assert.ok(checkCarousel(c).some(b => b.includes('one idea is at most')));
});

test('post graphic: art and look are checked and drawn', () => {
  const g = { type: 'quote', title: 'AI zgaduje tym samym pewnym tonem', quote: 'Do każdego stwierdzenia podaj cytat ze źródła i adres strony.',
    items: [{ h: 'Potem:', t: 'otwierasz stronę i szukasz cytatu.' }], art: 'art.svg', look: 'paper', theme: 'kamiljan' };
  assert.deepEqual(checkPostGfx(g), []);
  assert.ok(checkPostGfx({ ...g, art: 'x/../art.svg', look: 'gold' }).length === 2);
  const html = postHtml(g, GOOD);
  assert.match(html, /class="pg has-art"/);
  assert.match(html, /<div class="art"><svg/);
  assert.doesNotMatch(postHtml({ ...g, art: undefined, look: undefined }), /class="pg has-art"|var\(--paper,#FAFAF8\)/);
});

test('render: a drawing word that sticks out of its bubble or out of the drawing stops the graphic (Kamil 2026-12-06)', () => {
  const run = svg => {
    const d = fs.mkdtempSync(path.join(os.tmpdir(), 'art-fit-'));
    fs.writeFileSync(path.join(d, 'grafika.json'), JSON.stringify({ type: 'quote', title: 'AI zgaduje pewnym tonem',
      quote: 'Podaj cytat i adres strony. Nie wiesz? Napisz: nie wiem.', items: [{ h: 'Potem:', t: 'sprawdź cytat.' }],
      art: 'art.svg', look: 'paper', theme: 'kamiljan' }));
    fs.writeFileSync(path.join(d, 'art.svg'), svg);
    const r = spawnSync(process.execPath, [path.resolve(import.meta.dirname, '..', 'post_gfx.mjs'), d], { encoding: 'utf8', timeout: 90_000 });
    fs.rmSync(d, { recursive: true, force: true });
    return r;
  };
  const art = body => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 400" width="100%">${body}</svg>`;
  const bubble = '<rect x="235" y="40" width="330" height="110" rx="20" fill="#eceef1" stroke="#16181d" stroke-width="6"/>';
  const ok = run(art(bubble + '<text x="400" y="106" text-anchor="middle" font-size="27">Mam pomysł!</text>'));
  assert.equal(ok.status, 0, ok.stderr);
  const wide = run(art(bubble + '<text x="400" y="106" text-anchor="middle" font-size="34">Mam świetny pomysł, serio!</text>'));
  assert.notEqual(wide.status, 0);
  assert.match(wide.stderr, /"Mam świetny pomysł, serio!" sticks out of its frame by \d+ px/);
  const cut = run(art('<text x="760" y="380" text-anchor="middle" font-size="28">2× z rzędu czysto</text>'));
  assert.notEqual(cut.status, 0);
  assert.match(cut.stderr, /"2× z rzędu czysto" runs out of the drawing/);
});
