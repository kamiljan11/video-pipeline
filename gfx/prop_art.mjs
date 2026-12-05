// prop_art.mjs: props drawn in the guru's style (Kamil 2026-12-05: not 3D, 2D with depth, matching the mascot).
// One look for every prop: 6 px ink outline, flat fill, a darker "thickness" copy offset down-right (the depth), a light
// rim highlight and a soft floor shadow. propArtSvg(name) -> SVG string; CLI writes every prop: node gfx/prop_art.mjs <out dir>
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { paperSvg } from './paper_style.mjs';

const INK = '#16181d';
const S = (w = 6) => `stroke="${INK}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"`;
const shadow = (cx, cy, rx) => `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${(rx * 0.16).toFixed(1)}" fill="${INK}" opacity=".14"/>`;
// a shape with depth: the same path filled dark and shifted (dx, dy), then the face on top
const solid = (d, face, side, dx = 7, dy = 9) => `<path d="${d}" fill="${side}" ${S()} transform="translate(${dx} ${dy})"/><path d="${d}" fill="${face}" ${S()}/>`;

export const PROPS = {
  gavel: () => shadow(200, 372, 130)
    + solid('M60 330 L300 330 L300 356 L60 356 Z', '#c98a55', '#8f5a32')                    // sound block
    + solid('M178 210 L334 92 L352 116 L196 234 Z', '#c98a55', '#8f5a32')                   // handle
    + solid('M96 150 L196 74 L262 162 L162 238 Z', '#a8683b', '#6e4222')                    // head
    + `<path d="M114 160 L200 96" stroke="#e8b98a" stroke-width="7" stroke-linecap="round"/>`
    + `<path d="M120 182 L210 114 M140 208 L230 140" stroke="#6e4222" stroke-width="5" stroke-linecap="round"/>`,
  'dice-five': () => shadow(200, 360, 120)
    + `<path d="M110 120 L230 80 L320 130 L320 270 L200 320 L110 260 Z" fill="#e8e3dc" ${S()}/>`   // body (top + sides)
    + `<path d="M110 120 L200 170 L320 130 M200 170 L200 320" fill="none" ${S()}/>`
    + `<path d="M200 170 L320 130 L320 270 L200 320 Z" fill="#cfc8bd" ${S(0)}/><path d="M200 170 L320 130 L320 270 L200 320 Z" fill="none" ${S()}/>`
    + [[150, 175], [175, 240], [140, 225], [160, 125], [215, 108], [262, 120], [235, 205], [282, 190], [258, 262], [235, 280]]
      .map(([x, y], i) => `<ellipse cx="${x}" cy="${y}" rx="${i > 5 ? 9 : 11}" ry="${i > 2 && i < 6 ? 7 : 11}" fill="${i < 3 || i > 5 ? '#ff5f57' : INK}"/>`).join(''),
  'magnifying-glass': () => shadow(210, 378, 120)
    + solid('M236 236 L330 330 L306 354 L212 260 Z', '#3a3f47', '#16181d', 5, 7)             // handle
    + `<circle cx="168" cy="168" r="108" fill="#16181d" transform="translate(6 8)" ${S()}/>`
    + `<circle cx="168" cy="168" r="108" fill="#2ED3B7" ${S()}/><circle cx="168" cy="168" r="80" fill="#e9fbf7" ${S(5)}/>`
    + `<path d="M118 120 Q140 98 170 96" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round"/>`,
};

export function propArtSvg(name) {
  if (!PROPS[name]) throw new Error(`prop art "${name}": ${Object.keys(PROPS).join(', ')}`);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400">${PROPS[name]()}</svg>`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const out = process.argv[2], look = process.argv.includes('--paper') ? paperSvg : x => x;  // --paper: Kamil's pick
  if (!out) { console.error('usage: node gfx/prop_art.mjs <out dir> [--paper]'); process.exit(2); }
  fs.mkdirSync(out, { recursive: true });
  for (const n of Object.keys(PROPS)) fs.writeFileSync(path.join(out, `${n}.svg`), look(propArtSvg(n)));
  console.log(`prop art: ${Object.keys(PROPS).length} -> ${out}`);
}
