// look_board.mjs: comparison boards of the drawing looks (look_style.mjs) for Kamil to pick from. The SAME drawings in every
// look; the drawings are this film's ("Ile naprawdę kosztuje AI", 2026-12-11): the iceberg (the plan's price above the water,
// the hours under it) and the bill (subscription + hours = the real cost). Drawn once in the house convention (INK outline,
// flat fills, depth copy), then only restyled.
// usage: node gfx/look_board.mjs <out dir>   -> board_<drawing>.png (all looks side by side) + look_<look>.png (both drawings)
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';
import { INK, inkStroke as S } from './paper_style.mjs';
import { LOOKS, lookSvg } from './look_style.mjs';
import { isMain } from './cli.mjs';

const solid = (d, face, side, dx = 7, dy = 9) => `<path d="${d}" fill="${side}" ${S()} transform="translate(${dx} ${dy})"/><path d="${d}" fill="${face}" ${S()}/>`;
const svg = (vb, body) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb}" width="100%">${body}</svg>`;
const clock = (cx, cy, r, face = '#fffdf7') => `<circle cx="${cx + 5}" cy="${cy + 6}" r="${r}" fill="#9aa6b2" ${S()}/><circle cx="${cx}" cy="${cy}" r="${r}" fill="${face}" ${S()}/>`
  + `<path d="M${cx} ${cy - r * 0.62} L${cx} ${cy} L${cx + r * 0.45} ${cy + r * 0.2}" fill="none" ${S(6)}/>`;

export const DRAWINGS = {
  // iceberg: small tip with the price tag, big body under the water line with clocks (the hours nobody counts)
  gora: () => svg('0 0 460 440',
    `<path d="M0 150 L460 150 L460 440 L0 440 Z" fill="#2b7fb8" ${S(0)}/>`
    + `<path d="M0 150 Q40 140 80 150 T160 150 T240 150 T320 150 T400 150 T460 150" fill="none" ${S(6)}/>`
    + solid('M170 150 L214 70 L246 96 L292 150 Z', '#f4fbff', '#b9d9ea')
    + solid('M70 150 L390 150 L420 250 L360 380 L230 420 L110 370 L50 260 Z', '#cfe9f6', '#8dbcd6')
    + clock(150, 250, 40) + clock(260, 300, 46) + clock(330, 220, 34)
    + solid('M300 40 L380 40 L400 62 L380 84 L300 84 Z', '#f2c94c', '#c79a22', 4, 5)
    + `<circle cx="314" cy="62" r="7" fill="${INK}"/><path d="M214 72 L300 62" fill="none" ${S(4)}/>`
    + `<text x="352" y="72" font-family="Montserrat, sans-serif" font-weight="800" font-size="28" text-anchor="middle" fill="${INK}">20$</text>`),
  // the bill: a paper slip, two rows (plan, hours), a line, the total circled
  rachunek: () => svg('0 0 380 460',
    solid('M60 30 L320 30 L320 410 L290 430 L260 410 L230 430 L200 410 L170 430 L140 410 L110 430 L80 410 L60 430 Z', '#fffdf7', '#d8d2c4')
    + `<text x="190" y="88" font-family="Montserrat, sans-serif" font-weight="800" font-size="30" text-anchor="middle" fill="${INK}">RACHUNEK</text>`
    + `<path d="M96 120 L284 120" fill="none" ${S(4)} stroke-dasharray="8 10"/>`
    + `<text x="96" y="170" font-family="Montserrat, sans-serif" font-weight="600" font-size="26" fill="${INK}">plan</text>`
    + `<text x="284" y="170" font-family="Montserrat, sans-serif" font-weight="700" font-size="26" text-anchor="end" fill="${INK}">500 zł</text>`
    + `<text x="96" y="222" font-family="Montserrat, sans-serif" font-weight="600" font-size="26" fill="${INK}">czas</text>`
    + `<text x="284" y="222" font-family="Montserrat, sans-serif" font-weight="700" font-size="26" text-anchor="end" fill="${INK}">500 zł</text>`
    + clock(130, 290, 30, '#f2c94c')
    + `<path d="M96 250 L284 250" fill="none" ${S(5)}/>`
    + solid('M178 272 L300 272 L300 330 L178 330 Z', '#ff5f57', '#b4442e', 4, 5)
    + `<text x="239" y="312" font-family="Montserrat, sans-serif" font-weight="800" font-size="28" text-anchor="middle" fill="#fffdf7">1000 zł</text>`
    + `<path d="M96 372 L250 372 M96 392 L200 392" fill="none" ${S(4)} opacity=".35"/>`),
};

const BOARDS = { paper: '#FAFAF8', blueprint: '#0B2A4A', chalk: '#1F2A26' };
const BOARD_IMG = {
  blueprint: 'background-image:linear-gradient(rgba(230,247,255,.08) 1px,transparent 1px),linear-gradient(90deg,rgba(230,247,255,.08) 1px,transparent 1px);background-size:28px 28px',
  chalk: 'background-image:radial-gradient(rgba(255,255,255,.05) 1px,transparent 1px);background-size:6px 6px',
  paper: '',
};

function cell(look, name, i) {
  const L = LOOKS[look];
  return `<div class="cell" style="background:${BOARDS[L.board]};${BOARD_IMG[L.board]}">
    <div class="art">${lookSvg(DRAWINGS[name](), look, { id: `${look}${name}${i}` })}</div>
    <div class="cap ${L.board === 'paper' ? '' : 'inv'}"><b>${i + 1}. ${L.name}</b><span>${L.why}</span></div></div>`;
}

export function boardHtml(name, looks = Object.keys(LOOKS)) {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
  *{margin:0;box-sizing:border-box}body{background:#06101A;font-family:Montserrat,sans-serif;padding:40px;width:2400px}
  h1{color:#fff;font-size:44px;margin-bottom:8px}h2{color:#22D3EE;font-size:24px;font-weight:600;margin-bottom:30px}
  .grid{display:grid;grid-template-columns:repeat(4,1fr);gap:28px}
  .cell{border-radius:18px;height:640px;display:flex;flex-direction:column;overflow:hidden}
  .art{flex:1;display:flex;align-items:center;justify-content:center;padding:34px}.art svg{max-height:440px;width:auto;height:100%}
  .cap{padding:16px 22px 22px;color:#16181d}.cap.inv{color:#F2EFE6}.cap b{display:block;font-size:30px}.cap span{font-size:19px;opacity:.8}
  </style></head><body><h1>Style rysowania — ten sam rysunek: ${name === 'gora' ? 'góra lodowa kosztów' : 'rachunek'}</h1>
  <h2>Film „Ile naprawdę kosztuje AI”. Logika rysowania ta sama, zmienia się tylko wygląd. Wybierz numer (1 = obecny styl).</h2>
  <div class="grid">${looks.map((l, i) => cell(l, name, i)).join('')}</div></body></html>`;
}

export async function renderBoards(outDir) {
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.VP_CHROME || '/usr/bin/google-chrome' });
  const files = [];
  try {
    const ctx = await browser.newContext({ viewport: { width: 2480, height: 1500 }, deviceScaleFactor: 1 });
    await ctx.route('**/*', r => r.abort());  // no network: inline SVG and system fonts only
    const pg = await ctx.newPage();
    for (const name of Object.keys(DRAWINGS)) {
      await pg.setContent(boardHtml(name), { waitUntil: 'load' });
      const f = path.join(outDir, `board_${name}.png`);
      await pg.screenshot({ path: f, fullPage: true }); files.push(f);
    }
  } finally { await browser.close(); }
  return files;
}

if (isMain(import.meta.url)) {
  renderBoards(process.argv[2] || 'look_boards').then(f => { console.log(f.join('\n')); process.exit(0); }, e => { console.error('FAILED', e.message); process.exit(1); });
}
