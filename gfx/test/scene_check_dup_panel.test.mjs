// Kamil 2026-12-18: a one-line strip in a 460 px page window ("okienko ... praktycznie puste") and "$5,000" beside the stat
// "5000 $" ("dwa razy piszesz ... bez sensu"): panelEmptyProblems and dupValueProblems name both
import test from 'node:test';
import assert from 'node:assert/strict';
import { dupValueProblems, panelEmptyProblems } from '../scene_check.mjs';

const SP = { id: 'c', dur: 10, els: [
  { k: 'panel', id: 'page', at: 0 }, { k: 'stat', id: 'sum', at: 6, value: '5000 $' }, { k: 'tag', id: 'year', at: 0, gone: 5 }] };

test('a screenshot that fills a fifth of its window is named; one that fills it is not; a crop is not counted', () => {
  assert.match(panelEmptyProblems(SP, [{ i: 0, ih: 78, vh: 396 }])[0], /panel page is 80 % empty/);
  assert.deepEqual(panelEmptyProblems(SP, [{ i: 0, ih: 266, vh: 266 }]), []);
  assert.deepEqual(panelEmptyProblems(SP, [{ i: 0, ih: 78, vh: 396, crop: true }]), []);
  assert.match(panelEmptyProblems(SP, [{ i: 0, ih: 0, vh: 396 }])[0], /shows no picture/);
});

test('one value in two pieces on screen together is named, whatever its spelling; apart in time or short numbers are not', () => {
  assert.match(dupValueProblems(SP, [{ i: 0, s: 'raised $5,000 in a day' }, { i: 1, s: '5000 $' }])[0], /value 5000 is shown twice at once, in page \(panel\) and sum \(stat\)/);
  assert.match(dupValueProblems(SP, [{ i: 0, s: '5 000 zł' }, { i: 1, s: '5000' }])[0], /5000/);
  assert.deepEqual(dupValueProblems(SP, [{ i: 2, s: '5000' }, { i: 1, s: '5000 $' }]), []);  // year gone at 5, sum in at 6
  assert.deepEqual(dupValueProblems(SP, [{ i: 0, s: 'page 12' }, { i: 1, s: '12' }]), []);  // under 3 digits: not a value
  assert.deepEqual(dupValueProblems(SP, [{ i: 0, s: '5000 and 5000' }]), []);  // one piece saying it twice is its own business
});
