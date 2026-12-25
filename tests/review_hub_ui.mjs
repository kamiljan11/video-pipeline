// review_player.py hub in a real browser: the old /#s-<id> link lands on the short, a note goes to it, "Git" by the G key
// is saved and taken back, a note that was not saved is said (tests/test_review_player.py HubTest)
import { chromium } from 'playwright-core';

const [url, first, second] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu', '--mute-audio'] });
try {
  const page = await browser.newPage({ viewport: { width: 1100, height: 800 } });
  const errors = []; page.on('pageerror', e => errors.push(e.message));
  const state = async id => (await fetch(`${url}/s/${id}/notes`)).json();
  const texts = async id => (await state(id)).notes.map(n => n.text);
  const settle = () => page.waitForTimeout(300);
  const label = () => page.textContent('#git span');
  await page.goto(url + '/');
  const listVideos = await page.$$eval('video', v => v.length);
  await page.goto(`${url}/#s-${second}`); await page.waitForURL(`**/s/${second}/`); await settle();
  const videoH = await page.$eval('video', v => v.getBoundingClientRect().height);
  await page.keyboard.press('t'); await page.keyboard.type('w drugim'); await page.keyboard.press('Enter'); await settle();
  // speed by keys, remembered; the pitch stays
  const rate = () => page.$eval('video', v => v.playbackRate);
  await page.keyboard.press(']'); const r1 = await rate(); await page.keyboard.press(']'); const r2 = await rate();
  await page.keyboard.press('['); await page.reload(); await settle();
  const rates = [r1, r2, await rate(), await page.$eval('video', v => v.preservesPitch)];
  const vol = () => page.$eval('video', v => v.volume);
  const press = async (k, n) => { for (let i = 0; i < n; i++) await page.keyboard.press(k); };
  await press('ArrowDown', 2); const down = await vol(); await page.reload(); await settle(); const kept = await vol();
  await press('ArrowUp', 3); const top = await vol();
  await page.fill('#volume', '0'); const zero = await vol(); await page.reload(); await settle();
  const volumes = [down, kept, top, zero, await vol()];
  // a click on the note jumps to its second (the test film has no picture to seek in: the set value is read)
  await page.$eval('video', v => Object.defineProperty(v, 'currentTime', { set(t) { this.jumped = t; }, get() { return this.jumped ?? 0; }, configurable: true }));
  await page.$eval('video', v => { v.jumped = 0.1; });
  await page.click('#list li'); const jump = await page.$eval('video', v => v.jumped);
  await page.click('#send'); await settle();
  const sent = await page.textContent('#msg');
  await page.keyboard.press('g'); await settle();
  const refused = await page.textContent('#msg');
  await page.goto(`${url}/s/${first}/`); await settle();
  await page.route('**/git', r => r.fulfill({ status: 500, body: 'down' }));
  await page.keyboard.press('g'); await settle();
  const lost = await page.textContent('#msg'), afterLost = await label();
  await page.unroute('**/git');
  await page.keyboard.press('g'); await settle();
  const gitOn = await label(), gitDone = (await state(first)).done;
  await page.keyboard.press('g'); await settle();
  const undone = (await state(first)).done;
  console.log(JSON.stringify({ listVideos, videoH, winH: 800, second: await texts(second), first: await texts(first),
    sent, rates, volumes, jump, refused, lost, afterLost, gitOn, gitDone, undone, errors }));
} finally { await browser.close(); }
