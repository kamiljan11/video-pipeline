import test from 'node:test';
import assert from 'node:assert/strict';
import { looksBlocked } from '../blocked.mjs';

const article = 'OpenAI is launching ChatGPT Wallet. '.repeat(100) + 'The user approves it with a security check such as Face ID.';

test('a long article that mentions a security check is not a bot wall', () => {
  assert.equal(looksBlocked('OpenAI launches ChatGPT Wallet - 9to5Mac', article), false);
});
test('a short challenge page is a bot wall', () => {
  assert.equal(looksBlocked('www.scworld.com', 'Performing security verification. This website uses a security service.'), true);
});
test('a wall named in the title counts even with a long body', () => {
  assert.equal(looksBlocked('Just a moment...', article), true);
});
test('an ordinary short page is not a wall', () => {
  assert.equal(looksBlocked('Rankings', 'Top models this month'), false);
});
