// paper_style.mjs: the "paper" look for drawn pieces (Kamil 2026-12-05 picked style B of four: kontur, papier, naklejka, kreska).
// Shapes lose their ink outline (lines drawn only as a stroke, like a mouth or a brow, keep it), and a blurred dark copy
// sits under the drawing, shifted down-right, so each piece looks like cut paper lifted off the page.
// one ink for every drawn piece: paperSvg finds outlines by this exact value, so the drawings import it from here
export const INK = '#16181d';
// stroke attributes in that ink at width w (px)
export const inkStroke = (w = 6) => `stroke="${INK}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"`;

export function paperSvg(svg) {
  const m = /^(<svg[^>]*>)([\s\S]*)<\/svg>$/.exec(svg);
  if (!m) throw new Error('paperSvg: not an <svg> document');
  const [, open, body] = m;
  // drop the outline of filled shapes; a shape with fill="none" IS its line, so it stays
  const flat = body.replace(/<(path|circle|ellipse|rect)\b([^>]*)\/>/g, (el, tag, attrs) =>
    (/fill="none"/.test(attrs) ? el : `<${tag}${attrs.replace(`stroke="${INK}"`, 'stroke="none"')}/>`));
  const shade = flat.replace(/fill="(?!none)[^"]*"/g, `fill="${INK}"`).replace(/stroke="(?!none)[^"]*"/g, `stroke="${INK}"`);
  const defs = '<defs><filter id="pp-soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="5"/></filter></defs>';
  return `${open}${defs}<g transform="translate(6 9)" opacity=".18" filter="url(#pp-soft)">${shade}</g>${flat}</svg>`;
}
