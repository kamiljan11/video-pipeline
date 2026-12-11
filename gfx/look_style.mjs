// look_style.mjs: the LOOK of a drawn piece as one token (Kamil 2026-12-11: "logika rysowania zostaje, zmienia się tylko
// wygląd"). A drawing is drawn once (ink outline INK, flat fills, as prop_art.mjs / paper_art.py draw it); lookSvg(svg, look)
// only restyles it. 'paper' = paper_style.paperSvg, byte for byte: the look every film uses until Kamil picks another one.
// Candidates (research 2026-12-11, gfx/look_board.mjs draws the comparison boards): flat vector, risograph, linocut,
// blueprint, chalk, ink line. NOT wired into any render: a film may only name a look Kamil picked (LOOKS[x].picked).
// Kamil 2026-12-11 after the boards: the paper cut-out stays for every long, short, post and carousel, full quality (ADR-0051).
import { INK, paperSvg } from './paper_style.mjs';

const split = (svg) => {
  const m = /^(<svg[^>]*>)([\s\S]*)<\/svg>$/.exec(svg);
  if (!m) throw new Error('lookSvg: not an <svg> document');
  return [m[1], m[2]];
};
const fills = (body) => [...new Set([...body.matchAll(/fill="(#[0-9a-fA-F]{3,8})"/g)].map(x => x[1].toLowerCase()))];
// perceived lightness 0..1 of a #rgb / #rrggbb colour
export function lightness(hex) {
  let h = hex.replace('#', '');
  if (h.length === 3) h = h.split('').map(c => c + c).join('');
  const [r, g, b] = [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
// each fill colour -> one of `inks` by lightness bands (darkest band -> inks[0]); INK keeps its own mapping `ink`
// cuts: lightness upper bounds of the bands (inks.length - 1 of them), default even bands
export function bandMap(colours, inks, ink, cuts = inks.slice(1).map((_, i) => (i + 1) / inks.length)) {
  const out = {};
  for (const c of colours) {
    if (c === INK) { out[c] = ink; continue; }
    const l = lightness(c);
    const k = cuts.findIndex(x => l < x);
    out[c] = inks[k < 0 ? inks.length - 1 : k];
  }
  return out;
}
// the words in a drawing (<text>) stay readable in every look: one ink of the look, never a pattern or a wash
const TEXT = /<text\b[^>]*>[\s\S]*?<\/text>/g;
const texts = (body) => body.match(TEXT) || [];
const noTexts = (body) => body.replace(TEXT, '');
const inkText = (t, colour) => t.replace(/fill="[^"]*"/, `fill="${colour}"`);
// the depth copy (a shape shifted down-right under its face, prop_art solid()): a flat look has no depth
const noDepth = (body) => body.replace(/<(path|circle|ellipse|rect|polygon)\b[^>]*transform="translate\(-?[\d.]+ -?[\d.]+\)"[^>]*\/>/g, '');
const recolour = (body, map) => body.replace(/(fill|stroke)="(#[0-9a-fA-F]{3,8})"/g, (m, a, c) => `${a}="${map[c.toLowerCase()] ?? c}"`);
const dropStroke = (body) => body.replace(/<(path|circle|ellipse|rect|polygon)\b([^>]*)\/>/g, (el, tag, attrs) =>
  (/fill="none"/.test(attrs) ? el : `<${tag}${attrs.replace(`stroke="${INK}"`, 'stroke="none"')}/>`));
const widen = (body, k) => body.replace(/stroke-width="([\d.]+)"/g, (m, w) => `stroke-width="${(+w * k).toFixed(1)}"`);

export const LOOKS = {
  paper: { name: 'Wycinanka (obecny)', board: 'paper', picked: true, why: 'Kamil 2026-12-05: styl B z czterech; 2026-12-11 potwierdzony dla wszystkich form' },
  flat: { name: 'Płaski wektor', board: 'paper', why: 'bez konturu i cienia, czyste plamy koloru; najczytelniejszy na małym ekranie' },
  riso: { name: 'Risograf', board: 'paper', why: '2-3 farby spot, ziarno, przesunięte pasowanie, nadruk: druk z charakterem' },
  lino: { name: 'Linoryt', board: 'paper', why: 'czerń i papier, gruba rzeźbiona kreska, ślady dłuta' },
  blueprint: { name: 'Blueprint', board: 'blueprint', why: 'jasna kreska na granacie, linie konstrukcyjne: techniczny, pasuje do teal marki' },
  chalk: { name: 'Kreda', board: 'chalk', why: 'kreda na ciemnej tablicy, kreskowanie zamiast wypełnień: wykład, tłumaczenie' },
  line: { name: 'Kreska tuszem', board: 'paper', why: 'sam kontur, bez wypełnień, akcent jednym kolorem: lekko, notatnikowo' },
};

let seq = 0;
export function lookSvg(svg, look = 'paper', opts = {}) {
  if (look === 'paper') return paperSvg(svg);
  if (!LOOKS[look]) throw new Error(`lookSvg: unknown look ${look} (${Object.keys(LOOKS).join(', ')})`);
  const [open, body] = split(svg);
  const id = `lk${opts.id ?? ++seq}`;  // filter ids unique per drawing: several drawings share one page
  const acc = opts.acc || '#22D3EE';
  if (look === 'flat') {
    return `${open}${dropStroke(noDepth(body))}</svg>`;
  }
  if (look === 'riso') {
    // two spot inks + the paper: fluorescent pink and the brand teal; each layer printed through a grain, the second off register
    const pink = '#FF48B0', teal = '#0891B2';
    const map = bandMap(fills(body), [teal, pink, '#FFE800', '#FAF6EE'], teal, [0.55, 0.75, 0.86]);
    const shapes = noTexts(noDepth(body));
    const flat = recolour(dropStroke(shapes), map);
    const lines = recolour(shapes.replace(/<(path|circle|ellipse|rect|polygon)\b([^>]*)\/>/g, (el, tag, attrs) =>
      (/fill="none"/.test(attrs) ? el : '')), { [INK]: teal });
    const linework = lines, words = texts(body).map(t => inkText(t, '#1E2A6E')).join('');
    const defs = `<defs><filter id="${id}g" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="3"/>`
      + `<feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.1 1.45"/><feComposite in="SourceGraphic" operator="in"/></filter></defs>`;
    return `${open}${defs}<g style="mix-blend-mode:multiply" filter="url(#${id}g)">${flat}</g>`
      + `<g style="mix-blend-mode:multiply" filter="url(#${id}g)" transform="translate(5 -4)">${linework}</g>${words}</svg>`;
  }
  if (look === 'lino') {
    // black ink and paper only; light fills become paper, dark ones ink, mid ones carved stripes; the edge eaten by the gouge
    const map = bandMap(fills(body), ['#1a1714', `url(#${id}h)`, '#f3ecdf', '#f3ecdf'], '#1a1714');
    const carved = widen(recolour(noTexts(body), map), 1.5) + texts(body).map(t => inkText(t, '#1a1714')).join('');
    const defs = `<defs><pattern id="${id}h" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(-28)">`
      + `<rect width="14" height="14" fill="#1a1714"/><rect y="5" width="14" height="4.5" fill="#f3ecdf"/></pattern>`
      + `<filter id="${id}r"><feTurbulence type="fractalNoise" baseFrequency=".045" numOctaves="2" seed="8"/><feDisplacementMap in="SourceGraphic" scale="7"/></filter></defs>`;
    return `${open}${defs}<g filter="url(#${id}r)">${carved}</g></svg>`;
  }
  if (look === 'blueprint') {
    // white-blue lines, fills only a faint wash; construction offset line under each shape
    const line = '#E6F7FF';
    const wash = noTexts(body).replace(/fill="(#[0-9a-fA-F]{3,8})"/g, 'fill="#7FD3F0" fill-opacity=".10"');
    const strokes = wash.replace(new RegExp(`stroke="${INK}"`, 'g'), `stroke="${line}"`).replace(/stroke="#(?!E6F7FF)[0-9a-fA-F]{3,8}"/g, `stroke="${line}"`);
    const thin = widen(strokes, 0.55);
    const ghost = thin.replace(/stroke="#E6F7FF"/g, `stroke="${acc}" stroke-dasharray="10 8" stroke-opacity=".55"`).replace(/fill-opacity="\.10"/g, 'fill-opacity="0"');
    return `${open}<g transform="translate(10 10)">${ghost}</g>${thin}${texts(body).map(t => inkText(t, line)).join('')}</svg>`;
  }
  if (look === 'chalk') {
    // chalk on a board: rough light strokes, fills as loose hatching in pale chalk colours
    const pale = { dark: '#F2EFE6', mid: '#9FE4F2', light: '#F7D9A0' };
    const map = bandMap(fills(body), [pale.dark, pale.mid, pale.light, '#F2EFE6'], '#F2EFE6');
    const hatch = noTexts(noDepth(body)).replace(/fill="(#[0-9a-fA-F]{3,8})"/g, (m, c) => (lightness(c) > 0.85 ? 'fill="none"'
      : `fill="url(#${id}p${Object.values(pale).indexOf(map[c.toLowerCase()]) + 1 || 1})"`));
    const lines = widen(hatch.replace(new RegExp(`stroke="${INK}"`, 'g'), 'stroke="#F2EFE6"'), 0.8);
    const pats = Object.values(pale).map((c, i) => `<pattern id="${id}p${i + 1}" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(${35 + i * 30})">`
      + `<rect y="0" width="12" height="4" fill="${c}" opacity=".8"/></pattern>`).join('');
    const defs = `<defs>${pats}<filter id="${id}c"><feTurbulence type="fractalNoise" baseFrequency="1.2" numOctaves="1" seed="5" result="n"/>`
      + `<feDisplacementMap in="SourceGraphic" in2="n" scale="3"/><feComponentTransfer><feFuncA type="discrete" tableValues="0 1 1 1 1"/></feComponentTransfer></filter></defs>`;
    return `${open}${defs}<g filter="url(#${id}c)">${lines}${texts(body).map(t => inkText(t, '#F2EFE6')).join('')}</g></svg>`;
  }
  // 'line': ink outline only, one accent fill kept on the most saturated colour family as a light wash
  const noFill = noTexts(body).replace(/fill="(#[0-9a-fA-F]{3,8})"/g, (m, c) => (c.toLowerCase() === INK ? m : 'fill="#ffffff" fill-opacity="0"'));
  const defs = `<defs><filter id="${id}j"><feTurbulence type="fractalNoise" baseFrequency=".03" numOctaves="1" seed="2"/><feDisplacementMap in="SourceGraphic" scale="3"/></filter></defs>`;
  return `${open}${defs}<g filter="url(#${id}j)">${widen(noFill, 0.6)}</g>${texts(body).map(t => inkText(t, INK)).join('')}</svg>`;
}
