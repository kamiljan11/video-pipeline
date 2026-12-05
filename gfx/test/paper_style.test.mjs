// the paper look (Kamil 2026-12-05: style B): filled shapes lose the ink outline, lines keep it, a soft shadow copy sits under
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { paperSvg } from '../paper_style.mjs';
import { guruSvg } from '../guru_rig.mjs';
import { propArtSvg } from '../prop_art.mjs';

test('outlines go from filled shapes, stroke-only lines stay, a shadow copy is added under', () => {
  const s = paperSvg('<svg viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="#fff" stroke="#16181d"/><path d="M0 0 L9 9" fill="none" stroke="#16181d"/></svg>');
  const [shade, top] = s.split('</g>');
  assert.match(shade, /<g transform="translate\(6 9\)" opacity="\.18" filter="url\(#pp-soft\)">/);
  assert.match(top, /<circle cx="5" cy="5" r="4" fill="#fff" stroke="none"\/>/);
  assert.match(top, /<path d="M0 0 L9 9" fill="none" stroke="#16181d"\/>/);
  assert.throws(() => paperSvg('<div/>'), /not an <svg>/);
});

test('the guru and every prop come out as valid paper SVGs', () => {
  for (const svg of [guruSvg({ face: 'shock', arms: 'hold' }), propArtSvg('gavel'), propArtSvg('dice-five'), propArtSvg('magnifying-glass')])
    assert.match(paperSvg(svg), /^<svg [^>]*><defs>.*<\/svg>$/s);
});

test('the guru rig refuses unknown faces, arms and looks', () => {
  assert.throws(() => guruSvg({ face: 'wink' }), /guru face "wink"/);
  assert.throws(() => guruSvg({ arms: 'wave' }), /guru arms "wave"/);
  assert.throws(() => guruSvg({ look: 'santa' }), /guru look "santa"/);
  assert.throws(() => propArtSvg('sword'), /prop art "sword"/);
});
