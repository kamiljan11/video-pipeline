// square_lib.mjs: the square (1:1) version of a post graphic or a carousel slide for the YouTube "Posts" tab, laid out for
// the square from the SAME data and drawing (Kamil 2026-12-06: "rysunki są te same, po prostu rozstawienie może być trochę
// bardziej dopasowane do formatu", at no token cost). LinkedIn keeps the 4:5 page; yt_post.py pads that page to a square
// when no native square exists. A native square is kept ONLY when its drawing covers at least the share of the picture that
// the drawing covers in the padded 4:5 page: the square never shows the drawing smaller than the fallback does.
//   stack = the 4:5 order (text, then the drawing under it) on a 1080 px high page
//   side  = the title across the top, the text left and the drawing right
export const SQ = 1080;
export const SUFFIX = '_1x1';
export const ARRANGEMENTS = ['stack', 'side'];

// in the page: the drawn area of every drawing (the viewBox fitted into its box, preserveAspectRatio meet), in px²
export const DRAWN = `(() => {
  let sum = 0;
  for (const svg of document.querySelectorAll('.art svg')) {
    const b = svg.getBoundingClientRect(), vb = svg.viewBox && svg.viewBox.baseVal;
    if (!b.width || !b.height) continue;
    if (!vb || !vb.width || !vb.height) { sum += b.width * b.height; continue; }
    const s = Math.min(b.width / vb.width, b.height / vb.height);
    sum += vb.width * s * vb.height * s;
  }
  return sum;
})()`;

// the share of the picture the drawing covers: drawn px² over the area of the square it ends up on
// (the padded 4:5 page sits on a square as big as its longer side)
export const share = (drawn, w, h) => drawn / Math.max(w, h) ** 2;

// pick the arrangement to keep: the one whose drawing is biggest among those that passed their gates, if it is at least as
// big a share as in the padded page; null = keep the padding (yt_post.py)
export function pickSquare(tries, paddedShare) {
  const ok = tries.filter(t => !t.problems.length).sort((a, b) => b.share - a.share);
  if (!ok.length || ok[0].share + 1e-9 < paddedShare) return null;
  return ok[0];
}

// the reason a square was not kept, for the log
export function whyPadded(tries, paddedShare) {
  const ok = tries.filter(t => !t.problems.length);
  if (!ok.length) return tries.map(t => `${t.how}: ${t.problems.join('; ')}`).join(' | ');
  const best = ok.reduce((a, b) => (a.share >= b.share ? a : b));
  return `the drawing covers ${pct(best.share)} of the square (${best.how}) vs ${pct(paddedShare)} padded`;
}
const pct = x => `${Math.round(100 * x)} %`;
