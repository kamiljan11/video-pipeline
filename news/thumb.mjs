// Series thumbnail (Kamil 2026-12-11: one fixed thumbnail so the series is easy to recognise; only the month changes).
// node thumb.mjs "LISTOPAD 2026" out.jpg
import { launch } from "./browser.mjs";
import { fileURLToPath } from "node:url";
const [month, out] = process.argv.slice(2);
if (!month || !out) { console.error("usage: node thumb.mjs \"LISTOPAD 2026\" out.jpg"); process.exit(2); }
const page = await (await launch()).newPage({ viewport: { width: 1280, height: 720 } });
await page.goto("file://" + fileURLToPath(new URL("thumb.html", import.meta.url)));
await page.evaluate((m) => { document.getElementById("m").textContent = m; }, month);
await page.evaluate(() => document.fonts.ready);
// gate: no two text blocks overlap, nothing leaves the 1280x720 frame (Kamil 2026-12-11: the first draft overlapped)
const clash = await page.evaluate(() => {
  const els = [...document.querySelectorAll(".k,.t,.m,.c")].map((e) => [e.className, e.getBoundingClientRect()]);
  const out = [];
  for (const [n, r] of els) if (r.left < 0 || r.top < 0 || r.right > 1280 || r.bottom > 720) out.push(`${n} outside the frame`);
  for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) {
    const [a, r] = els[i], [b, q] = els[j];
    if (r.left < q.right && q.left < r.right && r.top < q.bottom && q.top < r.bottom) out.push(`${a} overlaps ${b}`);
  }
  return out;
});
if (clash.length) { console.error("THUMB FAIL: " + clash.join("; ")); process.exit(1); }
await page.screenshot({ path: out, type: "jpeg", quality: 92 });
process.exit(0);
