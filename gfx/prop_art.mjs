// prop_art.mjs: props drawn in the guru's style (Kamil 2026-12-05: not 3D, 2D with depth, matching the mascot).
// One look for every prop: 6 px ink outline, flat fill, a darker "thickness" copy offset down-right (the depth), a light
// rim highlight and a soft floor shadow. propArtSvg(name) -> SVG string; CLI writes every prop: node gfx/prop_art.mjs <out dir>
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { INK, inkStroke as S, paperSvg } from './paper_style.mjs';

const shadow = (cx, cy, rx) => `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${(rx * 0.16).toFixed(1)}" fill="${INK}" opacity=".14"/>`;
// a shape with depth: the same path filled dark and shifted (dx, dy), then the face on top
const solid = (d, face, side, dx = 7, dy = 9) => `<path d="${d}" fill="${side}" ${S()} transform="translate(${dx} ${dy})"/><path d="${d}" fill="${face}" ${S()}/>`;

export const PROPS = {
  gavel: () => shadow(200, 372, 130)
    + solid('M60 330 L300 330 L300 356 L60 356 Z', '#c98a55', '#8f5a32')                    // sound block
    // the hammer is a part (PROP_CAN "strike" / "raise": it turns on the handle's end at 344 104)
    + `<g class="pp-hammer">` + solid('M178 210 L334 92 L352 116 L196 234 Z', '#c98a55', '#8f5a32')   // handle
    + solid('M96 150 L196 74 L262 162 L162 238 Z', '#a8683b', '#6e4222')                    // head
    + `<path d="M114 160 L200 96" stroke="#e8b98a" stroke-width="7" stroke-linecap="round"/>`
    + `<path d="M120 182 L210 114 M140 208 L230 140" stroke="#6e4222" stroke-width="5" stroke-linecap="round"/></g>`,
  'dice-five': () => shadow(200, 360, 120)
    + `<g class="pp-die">` + `<path d="M110 120 L230 80 L320 130 L320 270 L200 320 L110 260 Z" fill="#e8e3dc" ${S()}/>`   // body (top + sides)
    + `<path d="M110 120 L200 170 L320 130 M200 170 L200 320" fill="none" ${S()}/>`
    + `<path d="M200 170 L320 130 L320 270 L200 320 Z" fill="#cfc8bd" ${S(0)}/><path d="M200 170 L320 130 L320 270 L200 320 Z" fill="none" ${S()}/>`
    + [[150, 175], [175, 240], [140, 225], [160, 125], [215, 108], [262, 120], [235, 205], [282, 190], [258, 262], [235, 280]]
      .map(([x, y], i) => `<ellipse cx="${x}" cy="${y}" rx="${i > 5 ? 9 : 11}" ry="${i > 2 && i < 6 ? 7 : 11}" fill="${i < 3 || i > 5 ? '#ff5f57' : INK}"/>`).join('') + `</g>`,
  // NOTES_LOG item 6 (Kamil 2026-11-05: "when he says szlaban, an animated barrier drawn"): a closed boom gate, post left,
  // red-white arm across, a stop sign on the post; short "bramka" 2026-12-05
  barrier: () => shadow(200, 362, 170)
    + solid('M44 330 L120 330 L120 356 L44 356 Z', '#3a3f47', '#16181d', 4, 5)                  // base
    + solid('M66 150 L98 150 L98 330 L66 330 Z', '#e8e3dc', '#b9b2a3', 5, 6)                    // post
    // the arm is a part (PROP_CAN in prop_acts.mjs: "close" / "open" turn it on the hinge at 82 196); drawn closed
    + `<g class="pp-arm">` + solid('M82 176 L376 176 L376 214 L82 214 Z', '#fffdf7', '#d8d2c4', 4, 7)   // arm
    + [118, 192, 266, 340].map(x => `<path d="M${x} 176 L${x + 36} 176 L${x + 36} 214 L${x} 214 Z" fill="#ff5f57"/>`).join('')
    + `<path d="M82 176 L376 176 L376 214 L82 214 Z" fill="none" ${S()}/></g>`
    + `<circle cx="82" cy="196" r="24" fill="#3a3f47" ${S()}/>`                                  // hinge
    + solid('M54 60 L110 60 L130 84 L130 120 L110 140 L54 140 L34 120 L34 84 Z', '#ff5f57', '#b4442e', 4, 5)  // stop sign
    + `<path d="M58 100 L106 100" stroke="#fff" stroke-width="14" stroke-linecap="round"/>`,
  'magnifying-glass': () => shadow(210, 378, 120)
    + `<g class="pp-lens">` + solid('M236 236 L330 330 L306 354 L212 260 Z', '#3a3f47', '#16181d', 5, 7)             // handle
    + `<circle cx="168" cy="168" r="108" fill="#16181d" transform="translate(6 8)" ${S()}/>`
    + `<circle cx="168" cy="168" r="108" fill="#2ED3B7" ${S()}/><circle cx="168" cy="168" r="80" fill="#e9fbf7" ${S(5)}/>`
    + `<path d="M118 120 Q140 98 170 96" fill="none" stroke="#fff" stroke-width="12" stroke-linecap="round"/>` + `</g>`,
  'box-open': () => shadow(200, 366, 140)
    + solid('M90 190 L200 230 L200 350 L90 310 Z', '#d9a066', '#a8743f')                       // front-left wall
    + solid('M200 230 L320 190 L320 310 L200 350 Z', '#c48a52', '#8f5f30')                      // front-right wall
    + `<path d="M90 190 L200 150 L320 190 L200 230 Z" fill="#3b2a1c" ${S()}/>`                   // empty inside, dark
    + `<g class="pp-flaps">` + solid('M90 190 L40 140 L150 102 L200 150 Z', '#e3b47c', '#b58350', 4, 6)   // back-left flap open
    + solid('M320 190 L370 140 L260 102 L200 150 Z', '#e3b47c', '#b58350', -4, 6) + `</g>`       // back-right flap open
    + `<path d="M120 236 L170 254" stroke="#f3d2a6" stroke-width="7" stroke-linecap="round"/>`,
  brain: () => shadow(200, 352, 130)
    + `<g class="pp-lobes">` + solid('M200 92 C150 70 92 96 90 150 C58 168 60 222 92 240 C92 290 150 318 200 296 C250 318 308 290 308 240 C340 222 342 168 310 150 C308 96 250 70 200 92 Z', '#f4a3b8', '#c76b85')
    + `<path d="M200 96 L200 292" fill="none" ${S(5)}/>`
    + `<path d="M130 140 C150 130 170 150 160 170 M112 206 C140 196 160 216 150 238 M150 270 C170 256 186 268 184 284 M270 140 C250 130 230 150 240 170 M288 206 C260 196 240 216 250 238 M250 270 C230 256 214 268 216 284" fill="none" ${S(5)}/>`
    + `<path d="M120 128 Q140 104 170 100" fill="none" stroke="#fde0e8" stroke-width="10" stroke-linecap="round"/>` + `</g>`,
  broom: () => shadow(200, 372, 120)
    + `<g class="pp-head">` + solid('M262 40 L282 48 L214 226 L194 218 Z', '#c98a55', '#8f5a32', 5, 6)                  // handle
    + solid('M170 210 L250 240 L238 262 L160 232 Z', '#b4442e', '#7d2a1b', 4, 6)                 // band
    + solid('M160 232 L238 262 L250 362 L96 336 Z', '#f2c94c', '#c79a22')                        // straw
    + `<path d="M150 260 L128 330 M178 268 L166 344 M206 276 L206 350 M228 280 L238 352" fill="none" stroke="#a87c12" stroke-width="5" stroke-linecap="round"/>` + `</g>`,
  question: () => shadow(200, 372, 120)
    + `<g class="pp-glyph">` + solid('M80 90 Q80 60 110 60 L290 60 Q320 60 320 90 L320 240 Q320 270 290 270 L190 270 L130 330 L140 270 L110 270 Q80 270 80 240 Z', '#ff8a65', '#c4553a')
    + `<path d="M162 130 Q162 96 200 96 Q240 96 240 132 Q240 158 204 172 L204 196" fill="none" stroke="#fff" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>`
    + `<circle cx="204" cy="234" r="14" fill="#fff"/>` + `</g>`,
  'shield-check': () => shadow(200, 376, 120)
    + `<g class="pp-face">` + solid('M200 50 L320 96 Q322 250 200 340 Q78 250 80 96 Z', '#2ED3B7', '#179a85')
    + `<path d="M200 74 L298 112 Q298 236 200 312 Z" fill="#7ce6d4" ${S(0)}/>`
    + `<path d="M140 196 L186 240 L264 152" fill="none" stroke="#fff" stroke-width="26" stroke-linecap="round" stroke-linejoin="round"/>`
    + `<path d="M140 196 L186 240 L264 152" fill="none" ${S(5)}/>` + `</g>`,
  report: () => shadow(200, 376, 120)
    + solid('M100 70 L300 70 L300 350 L100 350 Z', '#fffdf7', '#d8d2c4')                        // sheet
    + solid('M160 50 L240 50 L240 94 L160 94 Z', '#3a3f47', '#16181d', 3, 4)                     // clip
    + [130, 178, 226, 274].map((y, i) => `<path d="M${i < 3 ? 172 : 130} ${y} L270 ${y}" fill="none" stroke="#b9b2a3" stroke-width="12" stroke-linecap="round"/>`).join('')
    + `<g class="pp-ticks">` + [130, 178, 226].map(y => `<path d="M124 ${y} L136 ${y + 12} L156 ${y - 12}" fill="none" stroke="#2ED3B7" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>`).join('') + `</g>`,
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
