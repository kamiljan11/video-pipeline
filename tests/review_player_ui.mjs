// review_player.py page in a real browser: every note left is saved, the way Kamil leaves them (tests/test_review_player.py)
import { chromium } from 'playwright-core';

const url = process.argv[2];
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
try {
  const page = await browser.newPage();
  await page.goto(url);
  const notes = async () => (await (await fetch(url + '/notes')).json()).notes.map(n => n.text);
  const settle = () => page.waitForTimeout(300);
  // 1: type, click the player instead of Enter (the box used to stay open and the next Space cleared it)
  await page.evaluate(() => open_()); await page.keyboard.type('pierwsza'); await page.click('#v'); await settle();
  // 2: Enter
  await page.evaluate(() => open_()); await page.keyboard.type('druga'); await page.keyboard.press('Enter'); await settle();
  // 3: Esc drops the note
  await page.evaluate(() => open_()); await page.keyboard.type('porzucona'); await page.keyboard.press('Escape'); await settle();
  // speed: a click on 1.5x plays faster, Space after it still opens a note and does not press the button again
  await page.click('#speed button[data-r="1.5"]');
  const speed = await page.evaluate(() => [document.getElementById('v').playbackRate, document.activeElement.tagName]);
  // a failed save keeps the text in the box
  await page.route('**/note', r => r.fulfill({ status: 500, body: 'down' }));
  await page.evaluate(() => open_()); await page.keyboard.type('nie doszla'); await page.keyboard.press('Enter'); await settle();
  const kept = await page.evaluate(() => [document.getElementById('box').style.display, document.getElementById('tx').value, document.activeElement.id]);
  await page.unroute('**/note');
  // a broken speed in memory gives 1x and a working page
  await page.evaluate(() => localStorage.setItem('rate', 'abc')); await page.reload();
  const badRate = await page.evaluate(() => [document.getElementById('v').playbackRate, document.querySelectorAll('#list li').length]);
  const shown = await page.$$eval('#list li', lis => lis.map(li => li.textContent));
  console.log(JSON.stringify({ saved: await notes(), shown, speed, kept, badRate }));
} finally { await browser.close(); }
