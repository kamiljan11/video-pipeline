import { test } from 'node:test';
import assert from 'node:assert/strict';
import { digitFontProblems } from '../scene_check.mjs';

test('a number in Georgia or Syne fails, in the lining stack it passes ("0 zł" was read as "o zł", 2026-12-24)', () => {
  const sp = { id: 'c' };
  assert.equal(digitFontProblems(sp, [{ s: '0 zł', font: 'Georgia' }]).length, 1);
  assert.equal(digitFontProblems(sp, [{ s: '500', font: 'Syne' }]).length, 1);
  assert.deepEqual(digitFontProblems(sp, [{ s: '0 zł', font: 'VpLining' }, { s: '40 s', font: 'Montserrat' }]), []);
});

test('every serif stack of the scene CSS starts with the lining digits face', async () => {
  const src = (await import('node:fs')).readFileSync(new URL('../scene_lib.mjs', import.meta.url), 'utf8');
  assert.equal((src.match(/font-family:Georgia/g) ?? []).length, 0);
  assert.ok(src.includes("font-family:VpLining;src:url('file:///usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf'),local('NotoSerif-Regular')"));
});
