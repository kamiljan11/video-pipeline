import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { webUrl, episodeFile } from '../targets.mjs';

test('web pages pass, other schemes are refused', () => {
  assert.equal(webUrl('https://example.com/a'), 'https://example.com/a');
  assert.throws(() => webUrl('file:///home/someone/notes.txt'), /not a web page/);
  assert.throws(() => webUrl('javascript:alert(1)'), /not a web page/);
});

test('local files only from the episode folder', () => {
  assert.equal(episodeFile('cards/a.html'), 'file://' + path.resolve('cards/a.html'));
  assert.throws(() => episodeFile('../../outside.txt'), /outside the episode/);
  assert.throws(() => episodeFile('/etc/hostname'), /outside the episode/);
});
