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

test('loopback, LAN and local names are not public web pages', async () => {
  const { privateHost } = await import('../targets.mjs');
  for (const h of ['localhost', '127.0.0.1', '10.1.2.3', '172.20.0.1', '192.168.1.10', '169.254.1.1', '100.64.0.1',
    '0.0.0.0', '[::1]', 'fd00::1', 'router', 'printer.local', 'app.localhost']) assert.ok(privateHost(h), h);
  for (const h of ['example.com', '8.8.8.8', '172.32.0.1', 'www.gov.pl']) assert.ok(!privateHost(h), h);
  assert.throws(() => webUrl('http://127.0.0.1:5678/'), /not a public web page/);
});
