// node --test gfx/test/*.test.mjs   (li_ref.mjs: the pure parts of the LinkedIn ref capture)
import test from 'node:test';
import assert from 'node:assert/strict';
import { activityDate, activityId, allowedUrl, authorFollowers, count } from '../li_ref.mjs';

test('the activity id carries the post date (top bits = ms since 1970)', () => {
  assert.equal(activityDate('7387427748731920384'), '2025-10-24');  // Charlie Hills carousel, page says "1yr" on 2026-12-06
  assert.equal(activityDate('12345'), null);
  assert.equal(activityId('https://www.linkedin.com/posts/x_y-activity-7387427748731920384-pFMo'), '7387427748731920384');
  assert.equal(activityId('https://www.linkedin.com/feed/update/urn:li:ugcPost:7387427745644953600'), '7387427745644953600');
  assert.equal(activityId('https://example.com/'), null);
});

test('counts read as LinkedIn prints them', () => {
  assert.equal(count('1,122'), 1122);
  assert.equal(count('479 Comments'), 479);
  assert.equal(count('12K'), 12000);
  assert.equal(count('12 more comments'), 12);  // a K/M stands alone: the next word's first letter is not a suffix (review r3)
  assert.equal(count('5 Kommentare'), 5);
  assert.equal(count('479 Mentions'), 479);
  assert.equal(count('1.2M followers'), 1200000);
  assert.equal(count('1.2M followers'), 1200000);
  assert.equal(count(null), null);
  assert.equal(count('no number'), null);
});

test('the author follower count sits above "<n> Posts"; other accounts on the page do not count', () => {
  const lines = ['GenAI Works', '6,488,199 followers', 'Share', '173,663 followers', '1,261 Posts', '35 Articles'];
  assert.equal(authorFollowers(lines), 173663);
  assert.equal(authorFollowers(['GenAI Works', '6,488,199 followers']), null);
});

test('only https LinkedIn and its media CDN are opened or fetched', () => {
  assert.ok(allowedUrl('https://www.linkedin.com/posts/x-activity-1'));
  assert.ok(allowedUrl('https://media.licdn.com/dms/image/x/feedshare-shrink_800/0'));
  for (const u of ['http://www.linkedin.com/x', 'https://127.0.0.1:8222/x', 'https://evil.example/?media.licdn.com/dms/image/x/feedshare-image',
    'https://linkedin.com.evil.example/', 'not a url']) assert.equal(allowedUrl(u), false, u);
  assert.equal(allowedUrl('https://media.licdn.com/x', ['linkedin.com']), false);  // the post page itself: linkedin.com only
});
