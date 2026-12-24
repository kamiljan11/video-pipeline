// node gfx/draw_svg.mjs <file.svg> <out dir>: the drawing as a browser shows it in an <img>, outlines and pictures inside it included, as
// large as a card can show it, as white.png and black.png: a word may have the colour of one of the two grounds.
// privacy_read.py reads both. Exit 1 when it cannot be drawn
import { chromium } from 'playwright-core';
import path from 'path';
import { pathToFileURL } from 'url';

const [svg, out] = process.argv.slice(2);
if (!svg || !out) { console.error('usage: node gfx/draw_svg.mjs <file.svg> <out dir>'); process.exit(2); }
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  await page.goto(new URL('./template.html', import.meta.url).href);  // only a page from this disk may show a file from this disk
  const size = await page.evaluate(async src => {
    document.documentElement.innerHTML = '<body style="margin:0"><img style="display:block"></body>';
    const i = document.images[0]; i.src = src; await i.decode();
    const wide = i.naturalWidth >= i.naturalHeight;  // the long side = the long side of a card
    i.style.width = wide ? '2560px' : 'auto'; i.style.height = wide ? 'auto' : '2560px';
    const r = i.getBoundingClientRect();
    return { width: Math.max(1, Math.round(r.width)), height: Math.max(1, Math.round(r.height)) };
  }, pathToFileURL(path.resolve(svg)).href);
  await page.setViewportSize(size);
  for (const ground of ['white', 'black']) {
    await page.evaluate(g => { document.body.style.background = g; }, ground);
    await page.screenshot({ path: path.join(out, `${ground}.png`) });
  }
} catch (e) { console.error(`draw_svg: ${path.basename(svg)}: ${String(e.message).split('\n')[0]}`); process.exitCode = 1; } finally { await browser.close(); }
