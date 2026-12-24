// The review desk in a real browser (tests/test_desk.py): keys and clicks as a person does them, in the language given.
import { readFileSync } from 'node:fs';
import { chromium } from 'playwright-core';

const [url, samples, film, lang, shots] = process.argv.slice(2);
const texts = lang === 'en' ? {} : JSON.parse(readFileSync(new URL(`../desk/lang/${lang}.json`, import.meta.url)));
const T = (text, ...a) => (texts[text] ?? text).replace(/\{(\d)\}/g, (_, n) => a[n]);
const ok = (good, what) => { if (!good) throw new Error('FAILED: ' + what); };
const rows = async id => (await (await fetch(`${url}/api/${id}`)).json()).rows;
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu', '--mute-audio', '--disable-audio-output', '--autoplay-policy=no-user-gesture-required'] });
try {
  const page = await browser.newPage({ viewport: { width: 1100, height: 900 } });
  page.setDefaultTimeout(15000);
  const errors = []; page.on('pageerror', e => errors.push(e.message));
  // a pair of recordings and a single one
  await page.goto(`${url}/s/${samples}`); await page.waitForSelector('.play, li');   // the second language finds it judged already
  if (lang === 'en') {
    ok(await page.locator('.play').count() === 2, 'a pair shows two recordings');
    await page.keyboard.press('ArrowRight'); await page.waitForSelector(`nav small:has-text("${T('{0} of {1}', 2, 2)}")`);
    ok((await rows(samples)).some(r => r.kind === 'choice' && r.verdict === '02'), 'arrow right chooses B and goes on');
    await page.keyboard.press('4'); await page.waitForSelector(`h1:has-text("${T('Done, everything is judged')}")`);
    ok((await rows(samples)).some(r => r.kind === 'score' && r.verdict === 4), '4 = a mark, and the end is said');
  } else await page.waitForSelector(`h1:has-text("${T('Done, everything is judged')}")`);
  // a finished film: what was fixed, a remark at its second, the consent
  await page.goto(`${url}/s/${film}`); await page.waitForSelector('.play, li');
  if (lang === 'en') {
    await page.waitForFunction(() => document.querySelector('video').readyState >= 1);
    await page.click('.fixed button'); await page.waitForFunction(() => Math.abs(document.querySelector('video').currentTime - 2.5) < .05);
    await page.keyboard.press('t'); await page.keyboard.type('quieter 2'); await page.keyboard.press('Enter'); await page.waitForSelector('button.jump:has-text("quieter 2")');
    const remark = (await rows(film)).find(r => r.kind === 'remark');
    ok(remark.remark === 'quieter 2' && Math.abs(remark.second - 2.5) < .05, 'digits typed in a remark are text, and it keeps its second');
    await page.screenshot({ path: `${shots}/film.png` });
    await page.keyboard.press('g'); await page.waitForSelector(`h1:has-text("${T('Done, everything is judged')}")`);
    ok((await rows(film)).some(r => r.kind === 'decision' && r.verdict === 'publish'), 'G = agreed to publish');
  }
  // the queue, in the words of the language
  await page.goto(`${url}/#queue`); await page.waitForSelector(`h1:has-text("${T('Queue of work')}")`);
  ok(await page.textContent('#top a[data-view=queue]') === T('Queue of work'), 'the bar on top speaks the language');
  ok((await page.textContent('.stage.now')).startsWith(T('Being made now')), 'the stages too');
  await page.screenshot({ path: `${shots}/queue-${lang}.png` });
  await page.goto(`${url}/#judged`); await page.waitForSelector(`h1:has-text("${T('Judged')}")`);
  ok((await page.textContent('main')).includes(T('agreed to publish')), 'judged films say how they ended');
  await page.setViewportSize({ width: 390, height: 844 });
  ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'fits a phone');
  ok(!errors.length, 'no errors on the page: ' + errors.join(' | '));
  console.log('ok ' + lang);
} finally { await browser.close(); }
