// pixel_sprite.mjs <sprite.json> <out dir>: one crisp SVG per pose of a pixel mascot (style/mascot/*.json, Kamil 2026-12-05).
// A grid row is a string, one character per pixel; the character names a colour in "colors", '.' is empty. Rows of one colour
// are merged into runs, so a 16x16 pose is a few dozen rects. The SVG has no size: the prop piece sets the width.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export function spriteSvg(rows, colors) {
  const h = rows.length, w = rows[0]?.length ?? 0;
  if (!h || rows.some(r => r.length !== w)) throw new Error(`pixel sprite: every row needs ${w} characters`);
  const rects = [];
  rows.forEach((row, y) => {
    for (let x = 0; x < w;) {
      const c = row[x];
      let e = x + 1;
      while (e < w && row[e] === c) e++;
      if (c !== '.') {
        if (!colors[c]) throw new Error(`pixel sprite: colour "${c}" (row ${y + 1}) is not in "colors"`);
        rects.push(`<rect x="${x}" y="${y}" width="${e - x}" height="1" fill="${colors[c]}"/>`);
      }
      x = e;
    }
  });
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" shape-rendering="crispEdges">${rects.join('')}</svg>`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [src, out] = process.argv.slice(2);
  if (!src || !out) { console.error('usage: node gfx/pixel_sprite.mjs <sprite.json> <out dir>'); process.exit(2); }
  const sp = JSON.parse(fs.readFileSync(src, 'utf8'));
  fs.mkdirSync(out, { recursive: true });
  for (const [name, rows] of Object.entries(sp.poses)) {
    fs.writeFileSync(path.join(out, `${name}.svg`), spriteSvg(rows, sp.colors));
    console.log('pose', name);
  }
}
