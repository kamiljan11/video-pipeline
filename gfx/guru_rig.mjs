// guru_rig.mjs: the AI guru mascot as a vector puppet (Kamil 2026-12-05: not pixel, enough detail that the expression reads,
// every appearance has a job). guruSvg({ face, arms }) -> one SVG; faces swap brows/eyes/mouth, arms swap whole limbs.
// "hold" and "point" leave the right hand free at HAND (viewBox px) so a scene can put a prop in it.
// CLI: node gfx/guru_rig.mjs <out dir>  -> <face>-<arms>.svg for every pair used by the scenes + sheet.html
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { paperSvg } from './paper_style.mjs';

const INK = '#16181d', SKIN = '#f2c29b', SKIN2 = '#dba07a', BEARD = '#f7f7f5', BEARD2 = '#d9dcdf';
const GEM = '#22D3EE';
// looks: "kamil" = Kamil older (Kamil 2026-12-05: guru looks like me, older, with hair, clothes in our brand colours:
// kamiljan.com teal #0891B2 / navy #0E1E2A, style/REF-style-clone-rubric.md); "monk" = the first bald sage
export const LOOKS = {
  kamil: { robe: '#0891B2', robe2: '#0a6276', sash: '#0E1E2A', beads: '#0E1E2A', hair: '#cfd3d8', hair2: '#9aa1a9', beard: 'short' },
  monk: { robe: '#ff8a3d', robe2: '#d8652a', sash: '#d8652a', beads: '#7b4b2a', hair: null, beard: 'long' },
};
const S = `stroke="${INK}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"`;
export const HAND = { hold: [334, 214], point: [338, 150] };

const eyeOpen = (x, dx = 0, dy = 0, r = 13) => `<ellipse cx="${x}" cy="150" rx="${r}" ry="${r + 3}" fill="#fff" ${S}/>`
  + `<circle cx="${x + dx}" cy="${152 + dy}" r="${r * 0.55}" fill="${INK}"/><circle cx="${x + dx + 3}" cy="${148 + dy}" r="2.6" fill="#fff"/>`;
const arc = (x, y, up = true) => `<path d="M${x - 13} ${y} Q${x} ${y + (up ? -12 : 12)} ${x + 13} ${y}" fill="none" ${S}/>`;
const brow = (x, y, tilt) => `<path d="M${x - 22} ${y + 2 + tilt} Q${x} ${y - 10} ${x + 22} ${y + 2 - tilt} Q${x} ${y + 6} ${x - 22} ${y + 2 + tilt} Z" fill="#b9bec5" ${S.replace('6', '3')}/>`;

// brows + eyes + mouth per expression (mouth sits under the moustache at y ~214)
export const FACES = {
  calm: () => brow(172, 126, 0) + brow(228, 126, 0) + arc(172, 152, false) + arc(228, 152, false)
    + `<path d="M188 214 Q200 222 212 214" fill="none" ${S}/>`,
  smile: () => brow(172, 122, -2) + brow(228, 122, 2) + eyeOpen(172) + eyeOpen(228)
    + `<path d="M180 210 Q200 236 220 210 Z" fill="#7a2e2e" ${S}/>`,
  shock: () => brow(172, 112, -5) + brow(228, 112, 5) + eyeOpen(172, 0, 0, 16) + eyeOpen(228, 0, 0, 16)
    + `<ellipse cx="200" cy="222" rx="13" ry="17" fill="#7a2e2e" ${S}/>`,
  think: () => brow(172, 128, 3) + brow(228, 116, 6) + eyeOpen(172, 5, -6) + eyeOpen(228, 5, -6)
    + `<path d="M190 216 L212 212" fill="none" ${S}/>`,
  stern: () => brow(172, 132, 8) + brow(228, 132, -8) + `<path d="M159 152 L185 152" ${S}/><path d="M215 152 L241 152" ${S}/>`
    + `<circle cx="172" cy="155" r="5" fill="${INK}"/><circle cx="228" cy="155" r="5" fill="${INK}"/>`
    + `<path d="M186 220 Q200 210 214 220" fill="none" ${S}/>`,
};

let ROBE = LOOKS.kamil.robe;
const sleeve = (d) => `<path d="${d}" fill="${ROBE}" ${S}/>`;
const hand = (x, y, r = 17) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${SKIN}" ${S}/>`;
// arms over the robe; the left arm (viewer's left) rests in the lap unless the pose needs both
const lapL = sleeve('M118 282 Q96 350 150 392 L196 392 Q170 350 150 300 Z') + hand(186, 392);
const lapR = sleeve('M282 282 Q304 350 250 392 L204 392 Q230 350 250 300 Z') + hand(214, 392);
export const ARMS = {
  lap: () => lapL + lapR,
  point: () => lapL + sleeve('M276 280 Q318 250 330 172 L352 178 Q346 262 300 312 Z') + hand(340, 166, 16)
    + `<path d="M338 152 L336 118" stroke="${SKIN}" stroke-width="12" stroke-linecap="round"/><path d="M338 152 L336 118" fill="none" ${S.replace('6', '3')}/>`,
  hold: () => lapL + sleeve('M276 280 Q318 270 326 228 L348 232 Q342 290 300 316 Z') + hand(HAND.hold[0], HAND.hold[1], 19),
  palms: () => sleeve('M120 280 Q80 300 64 334 L88 348 Q110 322 146 310 Z') + hand(70, 344)
    + sleeve('M280 280 Q320 300 336 334 L312 348 Q290 322 254 310 Z') + hand(330, 344),
  cover: () => lapL + sleeve('M276 280 Q300 210 252 150 L232 166 Q270 214 258 300 Z') + `<ellipse cx="236" cy="140" rx="30" ry="22" fill="${SKIN}" ${S}/>`,
};

export function guruSvg({ face = 'calm', arms = 'lap', look = 'kamil' } = {}) {
  const L = LOOKS[look];
  if (!L) throw new Error(`guru look "${look}": ${Object.keys(LOOKS).join(', ')}`);
  ROBE = L.robe;
  if (!FACES[face]) throw new Error(`guru face "${face}": ${Object.keys(FACES).join(', ')}`);
  if (!ARMS[arms]) throw new Error(`guru arms "${arms}": ${Object.keys(ARMS).join(', ')}`);
  const glow = `<ellipse cx="200" cy="468" rx="120" ry="12" fill="${GEM}" opacity=".35"/>`;
  const legs = `<path d="M50 420 Q200 380 350 420 Q360 450 200 452 Q40 450 50 420 Z" fill="${L.robe2}" ${S}/>`;
  const robe = `<path d="M112 272 Q200 236 288 272 L334 424 Q200 446 66 424 Z" fill="${ROBE}" ${S}/>`
    + `<path d="M130 268 L250 430" stroke="${L.sash}" stroke-width="22"/><path d="M130 268 L250 430" fill="none" ${S.replace('6', '3')}/>`;
  const beads = Array.from({ length: 9 }, (_, i) => { const a = Math.PI * (0.18 + 0.64 * i / 8); return `<circle cx="${(200 - Math.cos(a) * 70).toFixed(1)}" cy="${(250 + Math.sin(a) * 52).toFixed(1)}" r="7" fill="${L.beads}" ${S.replace('6', '3')}/>`; }).join('');
  const ears = `<ellipse cx="126" cy="160" rx="14" ry="22" fill="${SKIN2}" ${S}/><ellipse cx="274" cy="160" rx="14" ry="22" fill="${SKIN2}" ${S}/>`;
  const head = `<ellipse cx="200" cy="148" rx="76" ry="86" fill="${SKIN}" ${S}/><path d="M150 92 Q200 70 250 92" fill="none" stroke="#fff" stroke-width="7" opacity=".45" stroke-linecap="round"/>`;
  const gy = L.hair ? 106 : 98;
  const gem = `<circle cx="200" cy="${gy}" r="14" fill="${GEM}" opacity=".3"/><path d="M200 ${gy - 10} L209 ${gy} L200 ${gy + 10} L191 ${gy} Z" fill="${GEM}" ${S.replace('6', '4')}/>`;
  // short hair swept up and back (Kamil's cut), silver
  const hair = !L.hair ? '' : `<path d="M126 140 Q114 70 176 50 Q206 30 244 48 Q282 64 276 140 Q266 104 238 92 Q206 80 170 90 Q138 100 126 140 Z" fill="${L.hair}" ${S}/>`
    + ['M150 96 Q170 66 206 58', 'M184 86 Q214 60 248 70', 'M232 92 Q256 84 268 112'].map(d => `<path d="${d}" fill="none" stroke="${L.hair2}" stroke-width="5" stroke-linecap="round"/>`).join('');
  const beard = L.beard === 'short'
    ? `<path d="M126 160 Q126 236 200 252 Q274 236 274 160 Q258 204 200 206 Q142 204 126 160 Z" fill="${L.hair}" ${S}/>`
      + ['M160 214 Q170 232 186 240', 'M240 214 Q230 232 214 240'].map(d => `<path d="${d}" fill="none" stroke="${L.hair2}" stroke-width="5" stroke-linecap="round"/>`).join('')
    : `<path d="M128 168 Q122 262 200 338 Q278 262 272 168 Q256 206 200 206 Q144 206 128 168 Z" fill="${BEARD}" ${S}/>`
    + ['M170 230 Q176 270 196 306', 'M230 230 Q224 270 204 306', 'M150 210 Q156 250 176 282', 'M250 210 Q244 250 224 282']
      .map(d => `<path d="${d}" fill="none" stroke="${BEARD2}" stroke-width="5" stroke-linecap="round"/>`).join('');
  const nose = `<path d="M200 164 Q190 184 202 188" fill="none" stroke="${SKIN2}" stroke-width="6" stroke-linecap="round"/>`;
  const stache = `<path d="M200 198 Q182 186 160 200 Q172 212 200 204 Q228 212 240 200 Q218 186 200 198 Z" fill="${L.hair ?? BEARD}" ${S.replace('6', '4')}/>`;
  const cheeks = `<circle cx="154" cy="182" r="11" fill="#ff8a8a" opacity=".35"/><circle cx="246" cy="182" r="11" fill="#ff8a8a" opacity=".35"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 480">${glow}${legs}${robe}${beads}${ears}${head}${cheeks}${gem}`
    + `${hair}${beard}${FACES[face]()}${nose}${stache}${ARMS[arms]()}</svg>`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const out = process.argv[2], look = process.argv.includes('--paper') ? paperSvg : x => x;  // --paper: Kamil's pick
  if (!out) { console.error('usage: node gfx/guru_rig.mjs <out dir> [--paper]'); process.exit(2); }
  fs.mkdirSync(out, { recursive: true });
  const cells = [];
  for (const face of Object.keys(FACES)) for (const arms of Object.keys(ARMS)) {
    const svg = look(guruSvg({ face, arms }));
    fs.writeFileSync(path.join(out, `${face}-${arms}.svg`), svg);
    cells.push(`<figure>${svg}<figcaption>${face} · ${arms}</figcaption></figure>`);
  }
  fs.writeFileSync(path.join(out, 'sheet.html'), `<!doctype html><style>body{margin:0;background:#f3efe6;display:grid;grid-template-columns:repeat(5,240px);gap:8px;padding:12px;font:14px sans-serif}svg{width:240px;height:288px}figure{margin:0;text-align:center}</style>${cells.join('')}`);
  console.log(`guru: ${cells.length} poses -> ${out}`);
}
