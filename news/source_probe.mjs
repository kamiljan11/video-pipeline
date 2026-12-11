// Can the recorder show this page? Opens each URL like record.mjs does (same browser, viewport, locale)
// and reports: ok / BLOCKED (bot wall) / THIN (almost no text). Saves the page text to <outDir>/<n>.txt
// so scroll_text anchors can be copied from the exact page that will be recorded.
// Usage: node source_probe.mjs <outDir> <url> [url...]
// Pick per story the most trusted source that is "ok" (primary: the company / regulator / court itself, then
// the agency or paper that broke it, then aggregators).
import { launch } from './browser.mjs';
import fs from 'node:fs';
import { looksBlocked } from './blocked.mjs';
import { webUrl, guardContext } from './targets.mjs';

const [outDir, ...urls] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });
const browser = await launch();
for (const [i, url] of urls.entries()) {
  const ctx = await browser.newContext({ viewport: { width: 1536, height: 864 }, locale: 'pl-PL', serviceWorkers: 'block' });
  await guardContext(ctx);
  const page = await ctx.newPage();
  let status = 0;
  let text = '';
  let title = '';
  try {
    const r = await page.goto(webUrl(url), { waitUntil: 'domcontentloaded', timeout: 45000 });
    status = r ? r.status() : 0;
    await page.waitForTimeout(3500);
    title = await page.title();
    text = await page.evaluate(() => document.body ? document.body.innerText : '');
  } catch (e) {
    text = 'ERROR ' + e.message;
  }
  const verdict = looksBlocked(title, text) ? 'BLOCKED' : text.trim().length < 1500 ? 'THIN' : 'ok';
  fs.writeFileSync(`${outDir}/${i}.txt`, url + '\n' + text);
  console.log(`${verdict}\t${status}\t${text.length}\t${i}.txt\t${url}`);
  await ctx.close();
}
await browser.close();
