// node gfx/compose_check.mjs <specs.json> [--json] [--as-drawn] [id ...]: the composition gate of a short's drawn cards
// (gfx/compose_lib.mjs: Kamil 2026-12-24 "duzo niewykorzystanej przestrzeni, elementy jak by osierocone"). Every 9:16
// "scene" card is laid out in Chrome as render.mjs lays it out (the layout fix composeLayout, then the camera), and judged at
// the moments of its words: centre of mass against the middle of the free area, width used, the largest empty rectangle, a
// piece alone in its row off the middle, a piece cut by the frame's side. Exit 1 with every problem named, 0 when clean. Runs
// beside scene_check in run_short.sh, before the render.
// --json: the metrics of every moment (calibration); --as-drawn: without the layout fix (what a film rendered before it shows).
import { chromium } from 'playwright-core';
import fs from 'fs'; import path from 'path';
import { OVERLAY_KINDS, camKeyframes, colFollow, drawnEls, frameStops, resolveExtends, scene, sceneFit, sceneSafe, soloKeys, zoomStops } from './scene_lib.mjs';
import { opener, resolveAnchors } from './anchor_lib.mjs';
import { resolveProps } from './prop_lib.mjs';
import { esc, icon } from './html_lib.mjs';
import { isMain } from './cli.mjs';
import { buildFrom, composeArgs, composeLayout, composeOn, composeProblems, composeScores, frameMetrics, measureInk, moments } from './compose_lib.mjs';

async function main() {
  const args = process.argv.slice(2), json = args.includes('--json'), asDrawn = args.includes('--as-drawn');
  const [specFile, ...only] = args.filter(a => !a.startsWith('--'));
  if (!specFile) { console.error('usage: node gfx/compose_check.mjs <specs.json> [--json] [--as-drawn] [id ...]'); process.exit(2); }
  const file = JSON.parse(fs.readFileSync(specFile, 'utf8'));
  const specs = resolveProps(resolveExtends(file), path.dirname(path.resolve(specFile)))
    .filter(s => s.type === 'scene' && s.canvas === 'v' && (!only.length || only.includes(s.id)));
  const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
  const bad = [], report = [];
  try {
    await resolveAnchors(specs, opener(browser), esc, icon);
    for (const sp of specs) {
      const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
      await page.goto(new URL('./template.html', import.meta.url).href);
      await page.evaluate(() => document.documentElement.classList.add('v'));
      await page.evaluate(h => { document.getElementById('root').innerHTML = h; }, scene(sp, esc, icon));
      await page.evaluate(() => document.fonts.ready);
      const laid = !asDrawn && composeOn(sp) ? await page.evaluate(composeLayout, composeArgs(sp)) : { skipped: asDrawn ? 'as drawn' : 'off' };
      // --as-drawn: the camera as it framed films before 2026-12-24 too (a prop's centred label left out of its box)
      const fitSrc = asDrawn ? sceneFit.toString().replace(/\/\* static-tf \*\/[\s\S]*?\/\* static-tf end \*\//, '') : sceneFit.toString();
      await page.evaluate(([fit, kf, safe, solo, zoom, follow, frames]) => { new Function(`return ${fit}`)()(safe, kf, solo, zoom, follow, frames); },
        [fitSrc, camKeyframes.toString(), sceneSafe(sp), soloKeys.toString(), zoomStops.toString(), colFollow.toString(), frameStops.toString()]);
      const ms = moments(sp), safe = sceneSafe(sp), els = drawnEls(sp).els;
      const ink = await page.evaluate(measureInk, [ms.map(m => m.t), buildFrom(els)]);
      const samples = ink.map((s, k) => ({ ...s, hold: ms[k].hold }));
      bad.push(...composeProblems(sp, samples, safe, els));
      if (json) report.push({ id: sp.id, laid, scores: Object.fromEntries(Object.entries(composeScores(sp, samples, safe, els)).map(([k, v]) => [k, { v: v.v, t: v.t }])),
        moments: samples.map(s => ({ t: s.t, hold: +s.hold.toFixed(2),
          ...frameMetrics(s.boxes.filter(b => els[b.i] && !OVERLAY_KINDS.has(els[b.i].k)).map(b => ({ ...b, k: els[b.i].k })), safe) })) });
      await page.close();
    }
  } finally { await browser.close(); }
  if (json) console.log(JSON.stringify(report));
  for (const b of bad) console.log(`COMPOSE ${b}`);
  console.log(`compose_check: ${specs.length} vertical scenes, ${bad.length} composition problems`);
  process.exit(bad.length ? 1 : 0);
}

if (isMain(import.meta.url)) await main();
