// art_lib.mjs: an own drawing (an SVG file next to carousel.json / grafika.json) put inline into a slide or a post graphic
// (Kamil 2026-12-05: posts and carousels get drawings of the idea, drawn fresh for the context, not text alone).
// The page runs under CSP default-src 'none' (post_gfx.mjs CSP); the SVG is still checked before it reaches the markup:
// only drawing elements, no script, no event handler, no link, no external reference (url(), href), no entity / doctype.
import fs from 'fs'; import path from 'path';

export const ART_TAGS = new Set(['svg', 'g', 'path', 'circle', 'ellipse', 'rect', 'line', 'polyline', 'polygon', 'text', 'tspan',
  'defs', 'lineargradient', 'radialgradient', 'stop', 'clippath', 'title', 'desc']);
export const ART_FILE = /^[a-z0-9][a-z0-9_-]{0,60}\.svg$/;  // a bare file name in the post folder: no path, no ../
export const ART_MAX = 400_000;  // bytes: a drawing, not an embedded photo

// the problems of one SVG text (empty = fine to inline)
export function artProblems(svg) {
  if (typeof svg !== 'string' || !/^\s*<svg[\s>]/.test(svg) || !/<\/svg>\s*$/.test(svg)) return ['the art file = one <svg>...</svg>'];
  const bad = [];
  if (svg.length > ART_MAX) bad.push(`the art file is ${svg.length} bytes, at most ${ART_MAX}`);
  if (/<!|<\?/.test(svg)) bad.push('no doctype, entity, comment or processing instruction in the art');
  for (const m of svg.matchAll(/<\/?\s*([a-zA-Z][\w:-]*)/g)) if (!ART_TAGS.has(m[1].toLowerCase())) bad.push(`<${m[1]}> is not a drawing element`);
  for (const m of svg.matchAll(/[\s/"']([a-zA-Z_:][\w:.-]*)\s*=/g)) {  // an attribute may follow / or a quote, not only a space
    const a = m[1].toLowerCase();
    if (a.startsWith('on') || a === 'href' || a.endsWith(':href') || a === 'src') bad.push(`attribute ${m[1]} is not allowed in the art`);
  }
  if (/url\s*\(\s*['"]?(?!#)/i.test(svg)) bad.push('url() pointing outside the drawing');
  if (/\\|&#|@import|expression\s*\(/i.test(svg)) bad.push('no escapes, character references or css imports in the art');
  if (/&(?!(?:amp|lt|gt|quot|apos);)/i.test(svg)) bad.push('no named character references in the art (&lpar; would hide a url( ), only &amp; &lt; &gt; &quot; &apos;');
  if (/image-set\s*\(|(?:^|[^\w-])src\s*\(/i.test(svg)) bad.push('no image-set() / src() in the art: they load a file without url()');
  return [...new Set(bad)];
}

// the inline SVG of <dir>/<name>; throws with the problems (a drawing that cannot be shown is an error, not a blank)
export function readArt(dir, name) {
  if (typeof name !== 'string' || !ART_FILE.test(name)) throw new Error(`"art" = a bare .svg file name in the folder, got ${JSON.stringify(name)}`);
  const f = path.join(dir, name);
  let svg;
  try { svg = fs.readFileSync(f, 'utf8'); } catch (e) { throw new Error(`${f}: ${e.message}`); }
  const bad = artProblems(svg);
  if (bad.length) throw new Error(`${f}: ${bad.join('; ')}`);
  // only the opening <svg ...> tag is rewritten: it fills its box, keeps its proportions (an inner rect's width stays)
  const open = svg.match(/^\s*<svg[^>]*>/)[0];
  const tag = open.trim().replace(/\s(width|height|preserveAspectRatio)="[^"]*"/g, '').replace(/^<svg/, '<svg width="100%" height="100%" preserveAspectRatio="xMidYMid meet"');
  return tag + svg.slice(open.length);
}

// runs inside the rendered page (Kamil 2026-12-06: "pilnuj zeby napisy nie wychodzily z ramek ... to tez bramka"): every
// <text> of a drawing stays inside the drawing, and inside the smallest filled shape it sits on (a bubble, a box, a card),
// ART_TEXT_SLACK px allowed for anti-aliasing (plus the empty line height above and below the letters). A shape larger than ART_FRAME_MAX of the drawing is a backdrop, not a frame.
export const ART_TEXT_SLACK = 3;
export const ART_FRAME_MAX = 0.6;
export const ART_TEXT_FIT = `(() => {
  const out = [];
  const area = b => b.width * b.height;
  // the text box is the font's line box: above and below the letters sits ~18 % of empty line height, so vertical slack grows with it
  const inside = (r, b, m) => { const v = m + 0.18 * r.height; return r.left >= b.left - m && r.right <= b.right + m && r.top >= b.top - v && r.bottom <= b.bottom + v; };
  for (const svg of document.querySelectorAll('.art svg')) {
    const box = svg.getBoundingClientRect();
    const shapes = [...svg.querySelectorAll('path,rect,circle,ellipse,polygon')]
      .filter(s => { const st = getComputedStyle(s); return st.fill !== 'none' && Number(st.fillOpacity) > 0 && Number(st.opacity) > 0; })
      .map(s => s.getBoundingClientRect()).filter(b => area(b) > 0 && area(b) < area(box) * ${ART_FRAME_MAX});
    for (const t of svg.querySelectorAll('text')) {
      const r = t.getBoundingClientRect(), name = '"' + t.textContent.trim().slice(0, 30) + '"';
      if (!inside(r, box, 1)) { out.push('drawing text ' + name + ' runs out of the drawing'); continue; }
      const cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
      const under = shapes.filter(b => b.left <= cx && cx <= b.right && b.top <= cy && cy <= b.bottom);
      if (!under.length) continue;
      const b = under.reduce((a, c) => area(a) <= area(c) ? a : c);
      if (!inside(r, b, ${ART_TEXT_SLACK})) {
        const by = Math.round(Math.max(b.left - r.left, r.right - b.right, b.top - r.top - 0.18 * r.height, r.bottom - b.bottom - 0.18 * r.height));
        out.push('drawing text ' + name + ' sticks out of its frame by ' + by + ' px');
      }
    }
  }
  return out;
})()`;
