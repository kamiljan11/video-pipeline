// review_player.py hub page in a real browser: the note lands on the short being watched, the film is not stretched,
// the send button reaches the server (tests/test_review_player.py HubTest)
import { chromium } from 'playwright-core';

const [url, first] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  await page.goto(url + '/');
  const notes = async id => (await (await fetch(`${url}/s/${id}/notes`)).json()).notes.map(n => n.text);
  const ids = await page.$$eval('section[data-id]', s => s.map(x => x.dataset.id));
  const second = ids.find(i => i !== first);
  // the second short becomes active by a click in its section, Space then opens its own box
  await page.click(`#s-${second} h2`);
  await page.evaluate(() => cur.open()); await page.keyboard.type('w drugim'); await page.keyboard.press('Enter');
  await page.waitForTimeout(300);
  await page.click(`#s-${second} .send`); await page.waitForTimeout(300);
  const sent = await page.textContent(`#s-${second} .st`);
  const videoH = await page.$eval('video', v => v.getBoundingClientRect().height);
  console.log(JSON.stringify({ sections: ids.length, videoH, winH: 900, second: await notes(second), first: await notes(first), sent }));
} finally { await browser.close(); }
