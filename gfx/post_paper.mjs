// post_paper.mjs: the "paper" look (wycinanka) of a post graphic and a carousel slide, the look of the shorts' paper scenes
// (Kamil 2026-12-11: "wycinanka ... wysokiej jakości dla każdego longa, shorta i postów i karuzel, a nie ... ubogą wersję").
// A still paper scene: the shorts' page (#f4f3ee, the 26 px grid and the flow background of scene_lib, frozen), the shorts'
// type (bold sans ink headline, the *part* on a tilted block in white serif italic, serif words for the emphasis), white
// paper cards with hairline borders, and the post's OWN drawing ("art": one inline <svg>, drawn for that post's idea in
// the film's work dir with paper_art.py, like a short's art.py). The drawing is markup that reaches the page as it is, so
// it is checked here (no script, link, image or outside url) on top of the page's CSP.
import { FLOW_BG, FLOW_CSS } from './scene_lib.mjs';

export const LOOKS = ['card', 'paper'];  // card = the dark text card every film before koszt-ai used (the default)
export const ART_MAX = 120000;           // characters of one drawing
// a drawing is shapes and words only: an allowlist of SVG elements (review 2026-12-14: a deny-list let a closed <svg> be
// followed by any HTML, a full-page overlay or a <form>); CSP default-src 'none' and javaScriptEnabled false stay as the backstop
export const ART_TAGS = new Set(['svg', 'g', 'path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon', 'text', 'tspan', 'defs',
  'linearGradient', 'radialGradient', 'stop', 'clipPath', 'mask', 'title', 'desc', 'filter', 'feGaussianBlur', 'feOffset', 'feFlood',
  'feComposite', 'feMerge', 'feMergeNode', 'feColorMatrix', 'feBlend']);
// and no attribute that could run, link or load: on*, href / src, style (CSS escapes and image-set() slip past a url( rule),
// an outside url(), a backslash escape; no character reference inside a tag (it would hide any of these: url&#40;)
const ART_BAD = /\bon[a-z]+\s*=|(?<![\w-])(href|src|style)\s*=|url\(\s*(?!#)|image-set|javascript:|\\/i;
// tones of the paper page: words on white or on #f4f3ee keep WCAG AA (rust 5.5:1, pen 4.9:1, slate 4.9:1 on white)
export const PAPER_TONES = { bad: '#b4442e', good: 'var(--pen,#0A7D8C)', calm: '#5e7380' };
export const PAPER_INK = '#16181d';
// the brand pen as a word on the page: 18 % darker, so a kicker over the cyan aurora still keeps 4.5:1 (#0A7D8C there: 4.0:1)
export const PEN_TEXT = 'color-mix(in srgb, var(--pen,#0A7D8C) 82%, #000)';

// problems of one drawing (empty = fine); at = where it sits, for the message
export function checkArt(svg, at = '"art"') {
  if (typeof svg !== 'string') return [`${at} = one <svg>...</svg> string (the post's own drawing)`];
  const s = svg.trim();
  if (!/^<svg\b[^>]*\bviewBox="[^"]+"[^>]*>[\s\S]*<\/svg>$/.test(s)) return [`${at} = one <svg viewBox="..."> ... </svg> document`];
  if (s.length > ART_MAX) return [`${at}: ${s.length} characters, at most ${ART_MAX}`];
  if ((s.match(/<svg\b/g) ?? []).length !== 1 || (s.match(/<\/svg\s*>/g) ?? []).length !== 1) return [`${at}: exactly one <svg> ... </svg>, nothing after it`];
  if (/<[!?]/.test(s)) return [`${at}: no comment, CDATA, DOCTYPE or processing instruction in a drawing`];
  const tags = [...s.matchAll(/<\/?\s*([^\s/>]+)/g)].map(m => m[1]).filter(t => !ART_TAGS.has(t));
  if (tags.length) return [`${at}: <${tags[0]}> is not allowed in a drawing (shapes and words only: ${[...ART_TAGS].slice(0, 11).join(', ')}, ...)`];
  if ([...s.matchAll(/<(?:"[^"]*"|'[^']*'|[^>"'])*/g)].some(t => t[0].includes('&#'))) return [`${at}: no character reference (&#...;) in the attributes of a drawing`];
  const m = ART_BAD.exec(s);
  if (m) return [`${at}: "${m[0]}" is not allowed in a drawing (no script, link, style or outside url)`];
  return [];
}

// the words a drawing shows (its <text> elements): they are on the picture, so they are counted, OCR-checked and their
// numbers checked against the film like every other word
export function artWords(svg) {
  if (typeof svg !== 'string') return [];
  const ent = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };
  const plain = svg.replace(/<defs\b[\s\S]*?<\/defs>/g, '');  // what sits in <defs> is not drawn by itself
  return [...plain.matchAll(/<text\b[^>]*>([\s\S]*?)<\/text>/g)]
    .map(m => m[1].replace(/<[^>]+>/g, ' ').replace(/&(?:#(\d+)|#x([0-9a-f]+)|([a-z]+));/gi,
      (all, d, h, n) => (d ? String.fromCodePoint(+d) : h ? String.fromCodePoint(parseInt(h, 16)) : ent[n.toLowerCase()] ?? all)))
    .join(' ').split(/\s+/).filter(Boolean);
}

// the title as the shorts draw a hook (scene_lib head "hook": .hkt / .hkb): *part* = white serif italic on a tilted block
// of the tone; the stars are markup, never words (gfxWords drops them)
// punctuation right after the block rides inside it ("*płaci firma*," left the comma alone on the right, 2026-12-14)
// and a short lower-case word (1-3 letters) right before it goes to the next line with it ("to" stood alone on a line, p1 2026-12-14)
export const hookTitle = (html) => {
  const parts = html.replace(/\*([^*]+)\*([.,!?:;\u2026]+)/g, '*$1$2*').split(/\*([^*]+)\*/);
  // a no-break space does not hold a word to an inline-block: the word and the block share one nowrap group (.hkg)
  return parts.map((t, i) => {
    if (i % 2) return '';
    const m = i < parts.length - 1 ? /(^|\s)(\p{Ll}{1,3})\s+$/u.exec(t) : null, blk = i < parts.length - 1 ? `<span class="hkb">${parts[i + 1]}</span>` : '';
    return m ? `${t.slice(0, m.index)}${m[1]}<span class="hkg">${m[2]} ${blk}</span>` : `${t}${blk}`;
  }).join('');
};
export const unstar = (t) => (typeof t === 'string' ? t.replace(/\*/g, '') : t);

// runs in the page: the title steps down (4 px) until no highlighted block wraps inside itself, no word is cut and it
// keeps to 4 lines (p10 2026-12-14: "Czasu / nie ubywa." broke inside a block as wide as the column); -> {px, ok}
// (the block's height includes its -1.5 deg tilt, about 0.026 x its width: one line stays well under 1.6 em)
export const TITLE_FIT = `(() => {
  const t = document.querySelector('.title'); let px = parseFloat(t.style.fontSize);
  const ok = () => [...t.querySelectorAll('.hkb')].every(b => b.getBoundingClientRect().height < px * 1.6)
    && t.scrollWidth <= t.clientWidth + 1 && t.getBoundingClientRect().height <= px * 5.2;
  while (!ok() && px > 48) { px -= 4; t.style.fontSize = px + 'px'; }
  return { px, ok: ok() };
})()`;
// the same rule for a slide's title (carousel FIT): a highlighted block that wraps inside itself
export const BLOCK_WRAPS = `[...document.querySelectorAll('.hkb')].some(b => b.getBoundingClientRect().height >= parseFloat(getComputedStyle(b).fontSize) * 1.6)`;

// the page under everything: paper, grid and the frozen flow background of scene_lib (one still frame, the same every render)
export const PAPER_BG = `${FLOW_CSS}<div class="scene">${FLOW_BG}</div>`;

// CSS of the paper page shared by the post graphic and the slides; hl = the tone of the title's block
export const paperCss = (hl = 'good') => `
html,body{background:#f4f3ee;color:${PAPER_INK}}
.scene{position:absolute;inset:0;background:#f4f3ee;background-image:linear-gradient(#e6e5de 1.5px,transparent 1.5px),linear-gradient(90deg,#e6e5de 1.5px,transparent 1.5px);background-size:26px 26px}
.scene .flowbg *{animation:none!important}.scene .flowbg .fw1{top:14%}.scene .flowbg .fw2{top:52%}.scene .flowbg .fw3{top:86%}
.pg{background:none;z-index:1}
.kick,.hd{color:${PEN_TEXT};font-weight:800;letter-spacing:.14em;text-transform:uppercase}
.title,.tx{color:${PAPER_INK};font-weight:800;letter-spacing:-.015em}
.hkb{display:inline-block;padding:.02em .28em .1em;margin:.06em 0;border-radius:.16em;background:${PAPER_TONES[hl] ?? PAPER_TONES.good};color:#fff;
  font-family:Georgia,'DejaVu Serif',serif;font-style:italic;font-weight:700;letter-spacing:0;transform:rotate(-1.5deg);box-shadow:0 .06em 0 rgba(0,0,0,.14)}
.hkg{white-space:nowrap}.hkg .hkb{white-space:normal}
.rule{background:var(--pen,#0A7D8C)}
.art{display:flex;align-items:center;justify-content:center}.art svg{width:100%;height:100%;overflow:visible}
.foot{color:${PEN_TEXT};z-index:1}.foot i{background:#d9d7cf}
.card{background:#fff;border:2px solid #e2e0d8;border-radius:22px;box-shadow:0 14px 40px rgba(40,36,20,.08)}`;
