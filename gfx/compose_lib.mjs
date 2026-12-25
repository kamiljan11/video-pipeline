// the drawing area of a 9:16 card as ONE composition (Kamil 2026-12-24: "czasami nie są tresci zorganizowane poprawnie duzo
// niewykorzystanej przestrzeni, elementy jak by osierocone są ... trzeba sie upewnic ze one realnie dobrze sie prezentuja i
// wypelniaja zdrowo przestrzen"). Four cards of one short kept everything in the left half: a prop at x 0 with nothing beside
// it, a "big" word left-aligned in a 1000 px box. scene_check passed them: its width, fill and empty measures take a piece's
// LAYOUT box, and a big word's box is 1000 px wide whatever its words, so three letters (250 px of ink) counted as the full width; lonelyPieces only looks at 3+ pieces and a gap over 420 px; and the camera framed a labelled prop by its
// offset box, which left out the label's centring transform, so a prop alone stood left of the middle (sceneFit, fixed there).
// The rule: a single piece is centred and large; two or more fill the width with even gaps; text belongs to its picture; the
// block sits in the middle of the free area. Measured on INK (what is painted: words, shapes, pictures, filled boxes), in frame
// px, at the moments of the card's words (each piece's entrance once it has landed, and the end), not only at the end.
// Two halves: composeLayout (in the page, before sceneFit: the layout fix) and composeProblems (pure: the gate,
// gfx/compose_check.mjs). The limits: set between 20 well-composed cards and 8 that were not (below).
import { limits } from './limits.mjs';
import { OVERLAY_KINDS, drawnEls, sceneSafe } from './scene_lib.mjs';

export const LAND_S = 0.45;  // s after a piece's word: its entrance (0.4-0.45 s) is done; the camera's grow move ended at its word + 0.05
export const ENTER_S = 0.25;  // s into the next piece's entrance: from then on it is part of the picture
// a measure counts when it stays out this long over consecutive moments: scene_check SEEN_MIN_S, the time the eye needs to see
// a piece at all (a passing frame of a card that builds on quick words is not its layout)
export const STATE_MIN_S = 0.8;
export const GLUE_PX = 24;  // frame px: pieces this close read as one shape (an icon and its words; = scene_check AIR)
export const ROW_OVERLAP = 0.3;  // of the smaller height: two units overlapping this much vertically stand in one row
export const WIDE = 0.7;  // of the free width: a unit this wide is a full-width form (a flow, bars): it is the row, not alone in it
export const ALIGN_PX = 24;  // frame px: two edges this close are one line
export const TITLE_KINDS = ['big', 'head', 'text', 'say'];  // words only: a title may stand flush with the form under it (a picture may not)
// forms that build themselves step by step on the words (flow steps, bar items, fan cards, chat messages): measured at their
// full laid-out width from their first step or item on (its slots still to fill are part of the composition: a flow drawn left
// to right is not a left-heavy card while its last step is still to come); before it, as painted (a chart title alone is)
export const BUILD_KINDS = ['flow', 'bars', 'fan', 'chat'];
const ITEM_KEYS = { flow: 'steps', bars: 'items', fan: 'cards', chat: 'msgs' };
export const buildFrom = els => els.map(e => {
  if (!e || !BUILD_KINDS.includes(e.k)) return null;
  const ts = (Array.isArray(e[ITEM_KEYS[e.k]]) ? e[ITEM_KEYS[e.k]] : []).map(x => x?.at).filter(v => typeof v === 'number');
  return ts.length ? Math.min(...ts) : (typeof e.at === 'number' ? e.at : 0) + 0.2;  // scene_lib: an item without "at" comes at + 0.2
});
// the four limits are data (style/limits.json "drawing"), set 2026-12-24 (gfx/compose_check.mjs --as-drawn --json on 169 drawn 9:16 cards of 38 shorts, as they were
// rendered): 20 cards checked by eye as one centred composition against 8 named as badly laid out. The value each card keeps
// for STATE_MIN_S at its worst (composeScores); each limit in the gap between the two groups:
//   alone off the middle   good max 0.060, bad 0.26-0.32 (6 of 8)     -> 0.15
//   |centre of mass|       good max 0.111, bad 0.14-0.26 (5 of 8)     -> 0.12
//   largest empty rect     good max 0.342, bad 0.43-0.56 (3 of 8)     -> 0.39
//   width of a row of 2+   good min 0.834, bad 0.744-0.768 (3 of 8)   -> 0.80
// A building flow is measured by what its steps paint, not by its 1000 px box (the good cards' numbers above predate that).
// Over the same 169 cards: as drawn 76 fail, laid out by composeLayout 41 (18 of those hold a hand-tied ring or check, which
// the layout leaves as drawn)
export const FRAME_W = 1080;  // a 9:16 frame: ink on its side edge is a piece cut off (of the 169 cards as drawn: one, for 0.05 s)

// in the page: the frame px ink box of every top-level piece at each of the given seconds; animations seeked to t (the camera
// too), so it is the picture the viewer sees. A piece faded out (cumulative opacity < 0.05) is left out.
/* c8 ignore start */
export function measureInk([times, buildFrom = []]) {
  const world = document.querySelector('.scene .world'), sc = world.parentElement;
  const tops = [...world.querySelectorAll(':scope > .p, :scope > svg.ln')];
  const anims = document.getAnimations();
  const alpha = c => { const m = String(c).match(/rgba?\(([^)]*)\)/); if (!m) return c === 'transparent' ? 0 : 1; const v = m[1].split(/[ ,/]+/).filter(Boolean); return v.length > 3 ? parseFloat(v[3]) : 1; };
  const SHAPES = 'path,rect,circle,ellipse,polygon,polyline,line,text,image,use';
  const out = [];
  for (const t of times) {
    for (const a of anims) { a.pause(); a.currentTime = t * 1000; }
    const sr = sc.getBoundingClientRect(), op = new Map();
    const opacity = n => {  // cumulative, up to the scene
      if (!n || n === sc) return 1;
      if (op.has(n)) return op.get(n);
      const cs = getComputedStyle(n), o = (cs.visibility === 'hidden' || cs.display === 'none' ? 0 : +cs.opacity) * opacity(n.parentElement);
      op.set(n, o); return o;
    };
    const boxes = [];
    tops.forEach((el, i) => {
      if (opacity(el) < 0.05) return;
      const rs = [];
      // a form that builds step by step holds its slots from its first step: its parts count before they show. What they paint
      // counts, not the form's own box: a flow of two steps in a 1000 px box leaves a quarter of it bare
      const building = typeof buildFrom[i] === 'number' && t >= buildFrom[i] - 1e-6, shown = n => building || opacity(n) >= 0.05;
      const add = r => { if (r.width > 1 && r.height > 1) rs.push(r); };
      const shape = n => {
        if (n.closest('defs,clipPath,mask,symbol,pattern,marker') || !shown(n)) return;
        const cs = getComputedStyle(n);
        if (cs.fill === 'none' && cs.stroke === 'none' && n.tagName.toLowerCase() !== 'image' && n.tagName.toLowerCase() !== 'use') return;
        add(n.getBoundingClientRect());
      };
      if (el.tagName.toLowerCase() === 'svg') el.querySelectorAll(SHAPES).forEach(shape);
      else {
        const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        for (let n = walk.nextNode(); n; n = walk.nextNode()) {
          if (!n.textContent.trim() || !shown(n.parentElement)) continue;
          const rg = document.createRange(); rg.selectNodeContents(n);
          for (const r of rg.getClientRects()) add(r);
        }
        for (const n of [el, ...el.querySelectorAll('*')]) {
          const tag = n.tagName.toLowerCase();
          if (n instanceof SVGElement) { if (tag !== 'svg' && tag !== 'g' && n.matches(SHAPES)) shape(n); continue; }
          if (!shown(n)) continue;
          if (['img', 'canvas', 'video'].includes(tag)) { add(n.getBoundingClientRect()); continue; }
          const cs = getComputedStyle(n);
          const border = ['Top', 'Right', 'Bottom', 'Left'].some(s => parseFloat(cs[`border${s}Width`]) > 0 && cs[`border${s}Style`] !== 'none' && alpha(cs[`border${s}Color`]) > 0.3);
          if (cs.backgroundImage !== 'none' || alpha(cs.backgroundColor) > 0.3 || border) add(n.getBoundingClientRect());
        }
      }
      if (!rs.length) return;
      const x0 = Math.max(0, Math.min(...rs.map(r => r.left)) - sr.left), x1 = Math.min(sr.width, Math.max(...rs.map(r => r.right)) - sr.left);
      const y0 = Math.max(0, Math.min(...rs.map(r => r.top)) - sr.top), y1 = Math.min(sr.height, Math.max(...rs.map(r => r.bottom)) - sr.top);
      // its visual mass: the area its painted parts cover (8 px grid), not its box (a labelled prop's box is mostly paper)
      const G = 8, on = new Set();
      for (const r of rs) for (let gx = Math.floor((Math.max(r.left - sr.left, 0)) / G); gx < Math.ceil(Math.min(r.right - sr.left, sr.width) / G); gx++)
        for (let gy = Math.floor((Math.max(r.top - sr.top, 0)) / G); gy < Math.ceil(Math.min(r.bottom - sr.top, sr.height) / G); gy++) on.add(gx * 4096 + gy);
      if (x1 - x0 > 1 && y1 - y0 > 1) boxes.push({ i, x0: Math.round(x0), y0: Math.round(y0), x1: Math.round(x1), y1: Math.round(y1), mass: on.size * G * G,
        mx: on.size ? [...on].reduce((s, c) => s + (Math.floor(c / 4096) + 0.5) * G, 0) / on.size : (x0 + x1) / 2 });
    });
    out.push({ t, boxes });
  }
  for (const a of anims) { a.pause(); a.currentTime = 0; }
  return out;
}

// in the page, after the scene is laid out and before sceneFit measures it: the layout fix. The pieces' x is typed by hand in a
// film's gen.py; here the drawing is cut into rows (pieces that share height), a row into blocks (pieces stacked over each other
// in it: a column), and a block alone in its row is centred on the composition, two or more blocks spread over its width with
// even gaps. A big word, a headline or a line of words first gets the width of its own words (its box no longer claims empty
// paper the camera then frames). A tag moves with the piece it labels. Only x changes; the camera then frames the block in the
// middle of the free area, as large as its zoom allows. A card with a line, an arrow, a cursor, a ring, a stamp or a check
// (they point at x/y of other pieces, scene_check measures them there) is left as drawn, and so is a card the new places would
// make clash (two blocks of different rows closer than AIR px): the gate then names what is wrong. Returns what it did.
export function composeLayout([safe, kinds = [], grows = [], stateMin = 0.8]) {
  const world = document.querySelector('.scene .world');
  if (!world) return { skipped: 'no scene' };
  const tops = [...world.querySelectorAll(':scope > .p, :scope > svg.ln')];
  const kind = el => kinds[tops.indexOf(el)] ?? (el.tagName.toLowerCase() === 'svg' ? 'line' : [...el.classList].find(c => c !== 'p'));
  const TIED = ['line', 'arrow', 'cursor', 'ring', 'stamp', 'check'];
  const tied = tops.map(kind).filter(k => TIED.includes(k));
  if (tied.length) return { skipped: `hand-tied ${[...new Set(tied)].join(', ')}` };
  const pieces = tops;
  if (!pieces.length) return { skipped: 'no pieces' };
  const keep = pieces.map(el => ({ left: el.style.left, width: el.style.width }));
  const restore = why => { pieces.forEach((el, a) => { el.style.left = keep[a].left; el.style.width = keep[a].width; }); return { skipped: why }; };
  const off = document.createElement('style');  // the end state, untransformed: no entrance offsets in the measure
  off.textContent = '.scene .world *,.scene .world{animation:none!important;transition:none!important}';
  document.head.append(off);
  const wr = world.getBoundingClientRect(), SHAPES = 'path,rect,circle,ellipse,polygon,polyline,line,text,image,use';
  const ink = el => {  // world px box of what the piece paints (text ranges, svg shapes, pictures, filled boxes)
    const rs = [];
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!n.textContent.trim()) continue;
      const rg = document.createRange(); rg.selectNodeContents(n);
      for (const r of rg.getClientRects()) if (r.width > 1 && r.height > 1) rs.push(r);
    }
    for (const n of el.querySelectorAll('*')) {
      const tag = n.tagName.toLowerCase(), cs = getComputedStyle(n);
      if (n instanceof SVGElement) {  // the shapes, not the svg's box (a tag's leader svg is as large as the world)
        if (!n.matches(SHAPES) || n.closest('defs,clipPath,mask,symbol,pattern,marker') || (cs.fill === 'none' && cs.stroke === 'none')) continue;
      } else if (!(['img', 'canvas', 'video'].includes(tag) || cs.backgroundImage !== 'none' || !/rgba\([^)]*,\s*0\)|transparent/.test(cs.backgroundColor) || parseFloat(cs.borderTopWidth) > 0)) continue;
      const r = n.getBoundingClientRect(); if (r.width > 1 && r.height > 1) rs.push(r);
    }
    if (!rs.length) return null;
    return { x0: Math.min(...rs.map(r => r.left)) - wr.left, y0: Math.min(...rs.map(r => r.top)) - wr.top, x1: Math.max(...rs.map(r => r.right)) - wr.left, y1: Math.max(...rs.map(r => r.bottom)) - wr.top };
  };
  const did = [];
  // the words a row's states start on: a state shorter than STATE_MIN_S is not one (blocks 0.1 s apart come in as laid out
  // together; a slide that short ran under the camera's first stop, which then held a place the piece had left: cut off the frame)
  const slideTimes = ats => [...ats].sort((p, q) => p - q).reduce((gs, t) => {
    const last = gs.at(-1);
    if (last && t - last.tau < stateMin - 1e-6) last.upto = t; else gs.push({ tau: t, upto: t });
    return gs;
  }, []);
  // 1. words only: the box takes the width of its words (same line breaks: every line still fits), at the same place on paper
  for (const el of pieces) {
    if (!['big', 'head', 'say', 'text'].includes(kind(el))) continue;
    const b = ink(el); if (!b) continue;
    const left = parseFloat(el.style.left) || 0, w = el.offsetWidth, iw = Math.ceil(b.x1 - b.x0) + 6;
    if (iw >= w - 8) continue;
    el.style.left = `${(b.x0 - 3).toFixed(1)}px`; el.style.width = `${iw}px`;
    did.push({ id: el.dataset.id ?? kind(el), wrap: [Math.round(left), Math.round(w), Math.round(b.x0 - 3), iw] });
  }
  // 1b. a flow drawn left to right: its box ends where its last step ends (the camera frames the box, so bare paper right of
  // the steps put the whole card left of the middle). Kept only when no step moves or shrinks for it
  for (const el of pieces) {
    if (kind(el) !== 'flow') continue;
    const w = el.offsetWidth, nw = Math.max(0, ...[...el.querySelectorAll('.fst')].map(c => c.offsetLeft + c.offsetWidth)) + 2;
    if (nw <= 2 || nw >= w - 8) continue;
    const layout = () => JSON.stringify([...el.querySelectorAll('.fst,.fc')].map(c => [c.offsetLeft, c.offsetTop, c.offsetWidth, c.offsetHeight]));
    const before = layout(), width = el.style.width;
    el.style.width = `${nw}px`;
    if (layout() !== before) { el.style.width = width; continue; }
    did.push({ id: el.dataset.id ?? kind(el), trim: [Math.round(w), nw] });
  }
  // 2. units: a piece, with the tags that label it (the nearest piece) and the pieces it overlaps
  const box = pieces.map(ink), n = pieces.length, root = [...Array(n).keys()];
  const find = k => (root[k] === k ? k : (root[k] = find(root[k])));
  const gap = (p, q) => Math.max(p.x0 - q.x1, q.x0 - p.x1, p.y0 - q.y1, q.y0 - p.y1);
  for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) if (box[p] && box[q] && gap(box[p], box[q]) < 0) root[find(p)] = find(q);
  pieces.forEach((el, p) => {
    if (kind(el) !== 'tag' || !box[p]) return;
    const near = pieces.map((o, q) => [q, q !== p && kind(o) !== 'tag' && box[q] ? gap(box[p], box[q]) : Infinity]).sort((x, y) => x[1] - y[1])[0];
    if (near && Number.isFinite(near[1])) root[find(p)] = find(near[0]);
  });
  const groups = new Map();
  pieces.forEach((el, p) => { if (box[p]) groups.set(find(p), [...(groups.get(find(p)) ?? []), p]); });
  const hull = ms => ({ x0: Math.min(...ms.map(p => box[p].x0)), x1: Math.max(...ms.map(p => box[p].x1)), y0: Math.min(...ms.map(p => box[p].y0)), y1: Math.max(...ms.map(p => box[p].y1)) });
  const U = [...groups.values()].map(m => ({ m, ...hull(m) }));
  const atOf = u => Math.min(...u.m.map(p => +(pieces[p].dataset.at ?? 0) || 0));
  // 3. rows: units that share height (one joins a row it overlaps vertically by ROW of the smaller height; a tall unit joins
  // the rows it spans); `merged` = pairs of units forced into one row after a clash (step 6)
  const ROW = 0.3, AIR = 48, MIN_AIR = 24, merged = new Set();
  const rowsOf = () => {
    const rows = [];
    for (const u of [...U].sort((p, q) => p.y0 - q.y0)) {
      const hit = rows.filter(r => Math.min(r.y1, u.y1) - Math.max(r.y0, u.y0) >= ROW * Math.min(r.y1 - r.y0, u.y1 - u.y0) || r.u.some(v => merged.has(`${U.indexOf(v)}|${U.indexOf(u)}`)));
      if (!hit.length) { rows.push({ u: [u], y0: u.y0, y1: u.y1 }); continue; }
      const r = hit[0];
      for (const o of hit.slice(1)) { r.u.push(...o.u); rows.splice(rows.indexOf(o), 1); }
      r.u.push(u); r.y0 = Math.min(r.y0, ...r.u.map(v => v.y0)); r.y1 = Math.max(r.y1, ...r.u.map(v => v.y1));
    }
    return rows;
  };
  // 4. blocks: units of a row stacked over each other (their widths overlap) move as one column
  const blocksOf = us => {
    const bs = [];
    for (const u of [...us].sort((p, q) => p.x0 - q.x0)) {
      const b = bs.find(c => Math.min(c.x1, u.x1) - Math.max(c.x0, u.x0) > 0);
      if (b) { b.u.push(u); b.x0 = Math.min(b.x0, u.x0); b.x1 = Math.max(b.x1, u.x1); b.y0 = Math.min(b.y0, u.y0); b.y1 = Math.max(b.y1, u.y1); }
      else bs.push({ u: [u], x0: u.x0, x1: u.x1, y0: u.y0, y1: u.y1 });
    }
    return bs;
  };
  // the drawing's height as the camera measures it (every box of every piece, as sceneFit does), for the composition's width
  // (a tag's leader svg, as large as the world, left out as scene_check measurePieces leaves it out)
  const full = el => {
    const rs = [el, ...el.querySelectorAll(':not(.tagl):not(.tagl *):not(.bgv .wro):not(.bgv .qch)')].map(e => e.getBoundingClientRect()).filter(r => r.width > 0 && r.height > 0);
    return rs.length ? { x0: Math.min(...rs.map(r => r.left)) - wr.left, x1: Math.max(...rs.map(r => r.right)) - wr.left, y0: Math.min(...rs.map(r => r.top)) - wr.top, y1: Math.max(...rs.map(r => r.bottom)) - wr.top } : null;
  };
  const fb = pieces.map((el, p) => {  // a big word that grows on its verb (1.3x about its centre) takes that room
    const b = full(el);
    if (!b || !grows[p]) return b;
    const dx = (b.x1 - b.x0) * 0.15, dy = (b.y1 - b.y0) * 0.15;
    return { x0: b.x0 - dx, x1: b.x1 + dx, y0: b.y0 - dy, y1: b.y1 + dy };
  });
  const all = fb.filter(Boolean), hgt = all.length ? Math.max(...all.map(r => r.y1)) - Math.min(...all.map(r => r.y0)) : 0;
  const dur = +world.dataset.dur || 0, SLIDE = 0.45;
  const cx = (Math.min(...U.map(u => u.x0)) + Math.max(...U.map(u => u.x1))) / 2;
  const plan = () => {  // -> {final: unit -> dx, states: [{unit -> dx}] per row with staggered entrances, blocks per row}
    const rows = rowsOf().map(r => ({ ...r, b: blocksOf(r.u) }));
    const span = bs => Math.max(...bs.map(b => b.x1)) - Math.min(...bs.map(b => b.x0));
    // the composition: its widest row, at least as wide as the free area's shape asks for its height (a block narrower than
    // that is framed by its height and leaves both sides bare), at most a quarter wider than its widest row
    const PAD = 50, widest = Math.max(...rows.map(r => span(r.b)));
    const shape = safe && safe.w > 0 && safe.h > 0 ? (hgt + 2 * PAD) * safe.w / safe.h - 2 * PAD : 0;
    const wref = Math.min(world.offsetWidth || Infinity, widest * 1.25, Math.max(widest, shape));
    const place = bs => {  // block -> its left edge: one centred, several spread over wref with even gaps (left-right order kept)
      const o = [...bs].sort((p, q) => p.x0 - q.x0), total = o.reduce((t, b) => t + b.x1 - b.x0, 0), at = new Map();
      if (o.length === 1) { at.set(o[0], cx - (o[0].x1 - o[0].x0) / 2); return at; }
      // edge to edge over the composition's width (its edges are the framing's), the gap at most a block's mean width: two
      // small pieces at the far edges with a hole between them are not a row
      const g = Math.min(Math.max(AIR, total / o.length), Math.max(AIR, (wref - total) / (o.length - 1)));
      let x = cx - (total + g * (o.length - 1)) / 2;
      for (const b of o) { at.set(b, x); x += b.x1 - b.x0 + g; }
      return at;
    };
    const fin = new Map(), shifts = new Map();
    for (const r of rows) {
      const at = place(r.b);
      for (const b of r.b) for (const u of b.u) fin.set(u, at.get(b) - b.x0);
      // 5. a row whose blocks come in on different words: until the last one is in, the blocks already there are centred /
      // spread among themselves and slide to make room for the next one (SLIDE s, ending 0.05 s after its word with the
      // camera's grow move: the room is made as it comes in, the camera frames the row where it then stands)
      const bAt = b => Math.min(...b.u.map(atOf)), times = slideTimes(r.b.map(bAt));
      if (times.length < 2 || !(dur > 0)) continue;
      const states = times.map(({ tau, upto }) => ({ tau, at: place(r.b.filter(b => bAt(b) <= upto + 1e-6)) }));
      for (const b of r.b) {
        const first = states.find(st => st.at.has(b)), dxOf = st => (st.at.has(b) ? st.at.get(b) : first.at.get(b)) - at.get(b);
        let cur = dxOf(states[0]), last = 0;
        const pts = [[0, cur]];
        for (const st of states.slice(1)) {
          const v = dxOf(st);
          if (Math.abs(v - cur) < 1) continue;
          const t1 = Math.min(dur, st.tau + 0.05), t0 = Math.max(last, t1 - SLIDE);
          pts.push([t0, cur], [t1, v]); cur = v; last = t1;
        }
        pts.push([dur, cur]);
        if (pts.some(([, v]) => Math.abs(v) >= 1)) for (const u of b.u) shifts.set(u, pts.map(([t, v]) => [+t.toFixed(3), +v.toFixed(1)]));
      }
    }
    return { rows, fin, shifts, size: { widest: Math.round(widest), shape: Math.round(shape), wref: Math.round(wref) } };
  };
  // 6. no clash: two pieces of different units closer than MIN_AIR px in the new layout (scene_check's AIR, on the same boxes it
  // measures: every box of the piece, a growing big word at its grown size), when they were not before, put their rows together
  // and the layout is planned again; still clashing after a few rounds, the card stays as drawn
  const unitOf = new Map(U.flatMap(u => u.m.map(p => [p, u])));
  let pl = null;
  for (let round = 0; round < 6; round++) {
    pl = plan();
    const at = (p, dx) => ({ x0: fb[p].x0 + dx, x1: fb[p].x1 + dx, y0: fb[p].y0, y1: fb[p].y1 });
    let clash = null;
    for (let p = 0; p < n && !clash; p++) for (let q = p + 1; q < n && !clash; q++) {
      const up = unitOf.get(p), uq = unitOf.get(q);
      if (!fb[p] || !fb[q] || !up || !uq || up === uq) continue;
      const was = gap(fb[p], fb[q]), now = gap(at(p, pl.fin.get(up)), at(q, pl.fin.get(uq)));
      if (now < MIN_AIR && now < was - 1) clash = [U.indexOf(up), U.indexOf(uq)];
    }
    if (!clash) break;
    if (merged.has(`${clash[0]}|${clash[1]}`)) { off.remove(); return restore('the new places would clash'); }
    merged.add(`${clash[0]}|${clash[1]}`); merged.add(`${clash[1]}|${clash[0]}`);
    pl = null;
  }
  if (!pl) { off.remove(); return restore('the new places would clash'); }
  for (const u of U) {
    const dx = pl.fin.get(u);
    if (Math.abs(dx) >= 1) {
      for (const p of u.m) { const el = pieces[p]; el.style.left = `${((parseFloat(el.style.left) || 0) + dx).toFixed(1)}px`; }
      did.push({ ids: u.m.map(p => pieces[p].dataset.id ?? kind(pieces[p])), dx: Math.round(dx) });
    }
    const sh = pl.shifts.get(u);
    if (!sh) continue;
    for (const p of u.m) {  // render.mjs seeks this "translate" animation with the rest; data-shift tells sceneFit (frameStops boxAt)
      const el = pieces[p];
      el.dataset.shift = JSON.stringify(sh);
      el.animate(sh.map(([t, v]) => ({ offset: Math.min(1, Math.max(0, t / dur)), translate: `${v}px 0px`, easing: 'cubic-bezier(.65,0,.35,1)' })), { duration: dur * 1000, fill: 'both' }).pause();
    }
    did.push({ ids: u.m.map(p => pieces[p].dataset.id ?? kind(pieces[p])), shift: sh });
  }
  off.remove();
  return { moved: did, rows: pl.rows.length, ...pl.size };
}
/* c8 ignore stop */

// the layout fix runs on a 9:16 scene whose camera frames the drawing it holds ("cam": "grow", the shorts' cards, or stops that
// are all "on": "*"); "compose": false keeps a
// card exactly as typed (a deliberate off-centre picture, named in the plan)
export const composeOn = sp => sp.type === 'scene' && sp.canvas === 'v' && sp.compose !== false
  && (sp.cam === 'grow' || (Array.isArray(sp.cam) && sp.cam.length > 0 && sp.cam.every(c => c && c.on === '*')));  // every stop frames the whole drawing

// what composeLayout needs from the spec, in the page's order of pieces: the free area, each piece's kind, which big words grow
export const composeArgs = sp => { const els = drawnEls(sp).els; return [sceneSafe(sp), els.map(e => e?.k), els.map(e => e?.k === 'big' && e.verb === 'grow'), STATE_MIN_S]; };

// the seconds a card is judged at: each piece's word (its "at", the steps / items / messages / words it brings in) once it has
// landed, and the end of the card; a state that lasts under STATE_MIN_S is not judged
export function moments(sp) {
  const ats = new Set();
  for (const e of sp.els ?? []) {
    if (!e || OVERLAY_KINDS.has(e.k)) continue;
    const add = v => { if (typeof v === 'number' && v >= 0) ats.add(+v.toFixed(2)); };
    add(e.at);
    for (const k of ['steps', 'items', 'msgs', 'cards']) for (const x of Array.isArray(e[k]) ? e[k] : []) add(x?.at);
    for (const w of Array.isArray(e.words) ? e.words : []) add(Array.isArray(w) ? w[1] : undefined);
  }
  // a state lasts from its piece's landing until the next piece is part of the picture (ENTER_S into its entrance); a measure
  // counts when it stays out for STATE_MIN_S over consecutive moments (composeScores): quick words do not hide a lasting orphan
  const end = +(sp.dur - 0.05).toFixed(2), as = [...ats].filter(a => a < sp.dur).sort((a, b) => a - b), out = [];
  as.forEach((a, k) => {
    const t = +Math.min(end, a + LAND_S).toFixed(2), hold = Math.max(0, (k + 1 < as.length ? as[k + 1] + ENTER_S : sp.dur) - t);
    const same = out.find(m => m.t === t);
    if (same) same.hold = Math.max(same.hold, +hold.toFixed(3)); else out.push({ t, hold: +hold.toFixed(3) });
  });
  if (!out.some(m => m.t === end)) out.push({ t: end, hold: +(sp.dur - end).toFixed(3) });
  return out.sort((a, b) => a.t - b.t);
}

// one moment's metrics. boxes: [{i, k, x0, y0, x1, y1}] frame px (overlays already out), safe: the free area {x, y, w, h}
export function frameMetrics(boxes, safe) {
  const cxF = safe.x + safe.w / 2;
  if (!boxes.length) return { n: 0, units: 0, rows: 0, used: 0, com: 0, empty: 1, alone: [], orphans: [], cut: [] };
  // centre of mass: each piece by the area its painted parts cover and their centre (measureInk mass, mx); a box without them
  // (a test's hand-made box) by its area and centre
  const mass = b => b.mass ?? (b.x1 - b.x0) * (b.y1 - b.y0), mid = b => b.mx ?? (b.x0 + b.x1) / 2, A = boxes.reduce((s, b) => s + mass(b), 0) || 1;
  const com = (boxes.reduce((s, b) => s + mass(b) * mid(b), 0) / A - cxF) / safe.w;
  // units: pieces that touch are one shape, a tag belongs to the piece nearest to it (text belongs to its picture)
  const n = boxes.length, root = [...Array(n).keys()], find = k => (root[k] === k ? k : (root[k] = find(root[k])));
  const gap = (a, c) => Math.max(a.x0 - c.x1, c.x0 - a.x1, a.y0 - c.y1, c.y0 - a.y1);
  for (let a = 0; a < n; a++) for (let c = a + 1; c < n; c++) if (gap(boxes[a], boxes[c]) <= GLUE_PX) root[find(a)] = find(c);
  boxes.forEach((b, a) => {
    if (b.k !== 'tag') return;
    const near = boxes.map((o, c) => [c, c !== a && o.k !== 'tag' ? gap(b, o) : Infinity]).sort((p, q) => p[1] - q[1])[0];
    if (near && Number.isFinite(near[1])) root[find(a)] = find(near[0]);
  });
  const groups = new Map();
  boxes.forEach((b, a) => groups.set(find(a), [...(groups.get(find(a)) ?? []), b]));
  const units = [...groups.values()].map(m => ({ m, x0: Math.min(...m.map(b => b.x0)), x1: Math.max(...m.map(b => b.x1)), y0: Math.min(...m.map(b => b.y0)), y1: Math.max(...m.map(b => b.y1)) }));
  const rows = [];
  for (const u of [...units].sort((a, c) => a.y0 - c.y0)) {
    const r = rows.find(r => Math.min(r.y1, u.y1) - Math.max(r.y0, u.y0) >= ROW_OVERLAP * Math.min(r.y1 - r.y0, u.y1 - u.y0));
    if (r) { r.u.push(u); r.y0 = Math.min(r.y0, u.y0); r.y1 = Math.max(r.y1, u.y1); } else rows.push({ u: [u], y0: u.y0, y1: u.y1 });
  }
  // width used: the widest row of two or more units side by side (stacked single pieces are framed large by the camera; their
  // own rule is to be centred); 1 when no row holds two
  const multi = rows.filter(r => r.u.length >= 2);
  const used = multi.length ? Math.min(1, Math.max(...multi.map(r => Math.max(...r.u.map(u => u.x1)) - Math.min(...r.u.map(u => u.x0)))) / safe.w) : 1;
  // every unit alone in its row, narrower than a full-width form: its offset from the middle of the free area (a piece without a
  // neighbour when it is off the middle). "aligned": its left or right edge on the edge of a full-width form on screen (a title
  // set flush with the card under it belongs to that card)
  const wide = units.filter(u => u.x1 - u.x0 >= WIDE * safe.w);
  const alone = rows.filter(r => r.u.length === 1).map(r => r.u[0]).filter(u => (u.x1 - u.x0) < WIDE * safe.w)
    .map(u => ({ i: u.m.map(b => b.i), off: +(((u.x0 + u.x1) / 2 - cxF) / safe.w).toFixed(3),
      aligned: u.m.every(b => TITLE_KINDS.includes(b.k)) && wide.some(w => Math.abs(w.x0 - u.x0) <= ALIGN_PX || Math.abs(w.x1 - u.x1) <= ALIGN_PX) }));
  const orphans = alone.filter(a => !a.aligned && Math.abs(a.off) > limits().drawing.alone_off_max);
  const cut = boxes.filter(b => b.x0 <= 1 || b.x1 >= FRAME_W - 1).map(b => b.i);
  return { n, units: units.length, rows: rows.length, used: +used.toFixed(3), com: +com.toFixed(3), empty: +emptyRect(boxes, safe).toFixed(3), alone, orphans, cut };
}

// the largest axis-aligned rectangle of the free area no ink box touches, as a share of the free area (20 px grid)
export function emptyRect(boxes, safe, G = 20) {
  const cols = Math.max(1, Math.floor(safe.w / G)), rowsN = Math.max(1, Math.floor(safe.h / G)), h = new Array(cols).fill(0);
  let best = 0;
  for (let r = 0; r < rowsN; r++) {
    const y0 = safe.y + r * G, y1 = y0 + G;
    for (let c = 0; c < cols; c++) {
      const x0 = safe.x + c * G, x1 = x0 + G;
      h[c] = boxes.some(b => b.x0 < x1 && b.x1 > x0 && b.y0 < y1 && b.y1 > y0) ? 0 : h[c] + 1;
    }
    const st = [];  // largest rectangle in the histogram h
    for (let c = 0; c <= cols; c++) {
      const v = c < cols ? h[c] : 0;
      let start = c;
      while (st.length && st.at(-1)[1] >= v) { const [s, hv] = st.pop(); best = Math.max(best, hv * (c - s)); start = s; }
      st.push([start, v]);
    }
  }
  return (best * G * G) / (cols * G * rowsN * G);
}

// the worst value of each measure that lasts: for every run of consecutive moments covering STATE_MIN_S, the value the whole run
// keeps (the least bad of it), and the worst such run. samples = [{t, hold, boxes}] (measureInk + moments), els = drawn pieces
export function composeScores(sp, samples, safe, els = sp.els) {
  const ms = samples.map(s => ({ t: s.t, hold: s.hold ?? 0, m: frameMetrics(s.boxes.filter(b => els[b.i] && !OVERLAY_KINDS.has(els[b.i].k)).map(b => ({ ...b, k: els[b.i].k })), safe) }))
    .filter(x => x.m.n);
  const measures = {
    com: x => Math.abs(x.m.com),
    used: x => 1 - x.m.used,  // bigger = worse, as the others
    empty: x => x.m.empty,
    orphan: x => Math.max(0, ...x.m.alone.filter(a => !a.aligned).map(a => Math.abs(a.off))),
    cut: x => x.m.cut.length,
  };
  const out = {};
  for (const [key, f] of Object.entries(measures)) {
    let best = { v: 0, t: null, x: null };
    for (let k = 0; k < ms.length; k++) {
      let held = 0, v = Infinity, j = k;
      for (; j < ms.length && held < STATE_MIN_S - 1e-6; j++) { v = Math.min(v, f(ms[j])); held += ms[j].hold; }
      if (held >= STATE_MIN_S - 1e-6 && v > best.v) best = { v, t: ms[k].t, x: ms[k] };
    }
    out[key] = { v: +(key === 'used' ? 1 - best.v : best.v).toFixed(3), t: best.t, m: best.x?.m };
  }
  return out;
}

// the gate: every measure out of its threshold for STATE_MIN_S, named with the card, the moment it starts and what to do
export function composeProblems(sp, samples, safe, els = sp.els) {
  if (sp.canvas !== 'v' || sp.type !== 'scene') return [];
  const sc = composeScores(sp, samples, safe, els), out = [], name = i => `${els[i]?.id ?? `#${i}`}`;
  const at = key => `${sp.id}: composition ${key} at ${sc[key].t.toFixed(2)} s`, L = limits().drawing;
  if (sc.cut.v > 0) out.push(`${at('cut')}: ${sc.cut.m.cut.map(name).join(' + ')} runs off the side of the frame: move it in, or "compose": false and lay the card out by hand`);
  if (sc.com.v > L.centre_off_max) out.push(`${at('com')}: its centre of mass sits ${Math.round(sc.com.v * 100)} % of the free width ${sc.com.m.com < 0 ? 'left' : 'right'} of the middle (max ${Math.round(L.centre_off_max * 100)} %): centre the block`);
  if (sc.used.t !== null && sc.used.v < L.row_width_min) out.push(`${at('used')}: a row of pieces side by side uses ${Math.round(sc.used.v * 100)} % of the free width (at least ${Math.round(L.row_width_min * 100)} %): spread the row`);
  if (sc.empty.v > L.bare_max) out.push(`${at('empty')}: an empty rectangle of ${Math.round(sc.empty.v * 100)} % of the free area (max ${Math.round(L.bare_max * 100)} %): fill it or let the camera frame the block larger`);
  if (sc.orphan.v > L.alone_off_max) {
    const o = sc.orphan.m.alone.filter(a => !a.aligned).sort((a, b) => Math.abs(b.off) - Math.abs(a.off))[0];
    out.push(`${at('orphan')}: ${o.i.map(name).join(' + ')} stands alone in its row ${Math.round(sc.orphan.v * 100)} % ${o.off < 0 ? 'left' : 'right'} of the middle (max ${Math.round(L.alone_off_max * 100)} %): centre it or give it a neighbour`);
  }
  return out;
}
