// node --test gfx/test/*.test.mjs   (pure helpers of the source window recorder; the browser part runs in source_window.py record)
import test from 'node:test';
import assert from 'node:assert/strict';
import { schedule, frameHtml, SCROLL_LEAD, SWEEP_S } from '../source_rec.mjs';

test('each mark: a scroll before its word, the stroke on the word, never two at once', () => {
  const s = schedule([{ text: 'b', t: 6 }, { text: 'a', t: 3 }], 12);
  assert.deepEqual(s.map(x => [x.kind, x.text]), [['scroll', 'a'], ['mark', 'a'], ['scroll', 'b'], ['mark', 'b']]);
  assert.equal(s[0].at, +(3 - SCROLL_LEAD).toFixed(3));
  assert.equal(s[1].at, 3);
  for (let i = 1; i < s.length; i++) assert.ok(s[i].at >= s[i - 1].at, 'in time order');
});

test('marks close together wait for the previous sweep; a mark past the end is pulled in', () => {
  const s = schedule([{ text: 'a', t: 1 }, { text: 'b', t: 1.2 }, { text: 'c', t: 50 }], 10);
  const marks = s.filter(x => x.kind === 'mark');
  assert.ok(marks[1].at >= marks[0].at + SWEEP_S);
  assert.ok(marks[2].at <= 10);
  assert.ok(s[0].at >= 0);
});

test('the window layer escapes its text and draws the source column', () => {
  const geom = { W: 2560, H: 1440, win: { x: 100, y: 96, w: 1700, h: 1248 }, bar: 56, border: 3,
    content: { x: 103, y: 152, w: 1694, h: 1188 }, side: { x: 1856, y: 136, w: 632 } };
  const html = frameHtml({ geom, label: 'Cena <b>', host: 'claude.com', acc: '#22D3EE', bg: '#06101A' });
  assert.ok(html.includes('Cena &lt;b&gt;'));
  assert.ok(!html.includes('<b>'));
  assert.ok(html.includes('ŹRÓDŁO'));
  assert.ok(html.includes('left:103px;top:152px;width:1694px;height:1188px'));
});
