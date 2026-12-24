// node gfx/scene_check.mjs <specs.json> [id ...]: every "scene" card laid out in Chrome (no frames rendered) and checked for
// pieces whose drawn boxes (labels included, they overflow the piece) cover each other while both are on screen, words the
// frame cuts and words the camera carries under the face window; every "float" card for a piece too small to be seen.
// Film 2 long, s14_hooki (2026-11-04): three node labels ran into each other ("polecpokażdej zmianie plikugdy") and nobody saw
// it until a contact sheet. Exit 1 with every clash named; 0 when clean. Fast: one page, no screenshots.
// Cards with "motion": "tokens" also get the motion lint (gfx/motion_tokens.mjs): no entrance that eases both ways, no
// stagger step over 12 frames. Cards without it keep the timings from before tokens and are only counted.
import { chromium } from 'playwright-core';
import fs from 'fs'; import path from 'path';
import { OPEN_S, camKeyframes, NO_UNVEIL, colFollow, frameStops, drawnEls, PIP_ZONE, resolveExtends, scene, sceneFit, sceneSafe, soloKeys, zoomStops } from './scene_lib.mjs';
import { opener, resolveAnchors } from './anchor_lib.mjs';
import { resolveProps } from './prop_lib.mjs';
import { DUR as ACT_DUR, cansOf, hangingProps, lazyMotion, propName, stiffDrawings } from './prop_acts.mjs';
import { motionProblems, staggerProblems } from './motion_tokens.mjs';
import { esc, icon } from './html_lib.mjs';
import { isMain } from './cli.mjs';
import { autoShape } from './rough_lib.mjs';

// pieces meant to sit on others: a stamp lands on a card, a check or ring marks it, a cursor points at it, a line joins them
export const OVERLAY_KINDS = new Set(['stamp', 'check', 'ring', 'cursor', 'line']);
const TEXT_KINDS = new Set(['chip', 'text', 'say', 'stat', 'steps', 'toggle', 'node', 'you', 'tag', 'big', 'file', 'form', 'code', 'chat']);  // pieces that carry words (tag .. chat: 2026-12-05, missed clashes)
const CARD_KINDS = new Set(['file', 'form', 'code', 'chat']);  // cards with words a stamp may land on (its card)
const TOUCH = 8;  // px: borders that touch or graze are fine (a sliver, test)
export const AIR = 24;  // px of air between two pieces next to each other (composition)

// seconds a piece is on screen: from its first moment to "gone" (or the end of the card)
export function window_(e, dur) {
  const ats = [e.at, ...(e.words ?? []).map(w => w[1]), ...(e.msgs ?? []).map(m => m.at), ...(e.items ?? []).map(m => m?.at)]
    .filter(v => typeof v === 'number');
  return [ats.length ? Math.min(...ats) : 0, typeof e.gone === 'number' ? e.gone : dur];
}

// the motion lint for one card (no browser): problems for a "tokens" card, [] for the others
export function motionLint(sp) {
  return sp.motion === 'tokens' ? [...motionProblems(scene(sp, esc, icon)).map(p => `${sp.id}: ${p}`), ...staggerProblems(sp)] : [];
}

// rects: [{i, x, y, w, h}] (world px, as laid out); returns the clashing pairs as text. A pair clashes when both are on screen
// together and the overlap covers more than `share` of the smaller box.
export function clashes(sp, rects, share = 0.12) {
  const out = [];
  const name = i => `${sp.els[i].id ?? `#${i}`} (${sp.els[i].k}${sp.els[i].text || sp.els[i].t ? ` "${String(sp.els[i].text ?? sp.els[i].t).slice(0, 24)}"` : ''})`;
  for (let a = 0; a < rects.length; a++) for (let b = a + 1; b < rects.length; b++) {
    const A = rects[a], B = rects[b], ea = sp.els[A.i], eb = sp.els[B.i];
    const [a0, a1] = window_(ea, sp.dur), [b0, b1] = window_(eb, sp.dur);
    if (a1 <= b0 || b1 <= a0) continue;
    const ix = Math.min(A.x + A.w, B.x + B.w) - Math.max(A.x, B.x), iy = Math.min(A.y + A.h, B.y + B.h) - Math.max(A.y, B.y);
    if (ix <= -AIR || iy <= -AIR) continue;  // far apart
    // a stamp lands on its card, but never on another piece's words (2026-11-08: BLOKOWANE over "okienka", NIE PRZEMYCISZ
    // over the risk chip, both missed because every overlay was skipped)
    // a stamp overlaps the top edge of the piece it is attached to ("on": id or "id.<row>", placed by anchor_lib) by design:
    // that pair is not a clash, a clash with any other piece still is
    const own = (st, other) => st.k === 'stamp' && other.id !== undefined && String(st.on ?? st._on ?? '').split('.')[0] === other.id;
    const plainWords = k => TEXT_KINDS.has(k) && !CARD_KINDS.has(k);
    const stampOnWords = (ea.k === 'stamp' && plainWords(eb.k) && !own(ea, eb)) || (eb.k === 'stamp' && plainWords(ea.k) && !own(eb, ea));
    if (stampOnWords && ix > TOUCH && iy > TOUCH) { out.push(`${sp.id}: ${name(A.i)} covers ${name(B.i)} (${Math.round(ix)}x${Math.round(iy)} px, a stamp on words)`); continue; }
    if (OVERLAY_KINDS.has(ea.k) || OVERLAY_KINDS.has(eb.k)) continue;
    // a prop laid over the thing it pictures ("over": that piece's id, e.g. a magnifying glass on the answer) is the drawing
    // only a prop without a label: its label is words, words on words always clash (E3 2026-12-04: label over the chat answer)
    if ((ea.k === 'prop' && ea.over !== undefined && ea.over === eb.id && !ea.label) || (eb.k === 'prop' && eb.over !== undefined && eb.over === ea.id && !eb.label)) continue;
    // composition: two pieces next to each other (side by side or stacked) keep AIR px between them; edge to edge or a few px
    // over each other they read as one shape or as a mistake (Kamil 2026-12-05 i4b: "zostało 14" against "wypadło 336", the
    // file card against the report and over "zgubionych notatek": "napraw takie nakładanie", "pracuj głębiej nad zasadami
    // kompozycji"). A real overlap (both axes over TOUCH) is judged below.
    if (!(ix > TOUCH && iy > TOUCH)) {
      if ((iy > 0 && ix > -AIR) || (ix > 0 && iy > -AIR)) {
        const gap = Math.round(-Math.min(ix, iy));  // the separating axis: the smaller of the two intersections
        out.push(`${sp.id}: ${name(A.i)} and ${name(B.i)} ${gap >= 0 ? `are ${gap} px apart` : `overlap by ${-gap} px`} (at least ${AIR} px of air): move one`);
      }
      continue;
    }
    const small = Math.min(A.w * A.h, B.w * B.h);
    // two pieces with words: any overlap cuts a word (Kamil 2026-11-05: "nałożyły się na siebie elementy", a chip 5 % over
    // the next one, under the share rule)
    const words = TEXT_KINDS.has(ea.k) && TEXT_KINDS.has(eb.k) && ix > TOUCH && iy > TOUCH;
    if (words || (small > 0 && (ix * iy) / small > share)) out.push(`${sp.id}: ${name(A.i)} covers ${name(B.i)} (${Math.round(ix)}x${Math.round(iy)} px)`);
  }
  return out;
}

// Kamil 2026-12-05: "czasami potrafisz usunąć jeden element i zostawić dziurę w kompozycji". In the reference shorts a piece
// leaves only with its whole card, or another piece takes its place at the same moment (Saraev: next card in the same slot,
// Richard Eve: the card swaps or cuts to the full room). A piece that goes while others stay and nothing enters over its box
// within SWAP_S leaves a hole. Observe first: reported as FILL, not a failure.
const SWAP_S = 0.5;
export function holeProblems(sp, rects, cover = 0.3) {
  const out = [], dur = sp.dur;
  for (const A of rects) {
    const ea = sp.els[A.i];
    if (typeof ea.gone !== 'number' || ea.gone > dur - 0.8 || OVERLAY_KINDS.has(ea.k)) continue;
    const t = ea.gone;
    const stays = rects.filter(B => B !== A && (([b0, b1]) => b0 < t && b1 > t + 0.8)(window_(sp.els[B.i], dur)));
    if (!stays.length) continue;  // everything leaves together: a card change, not a hole
    const filled = rects.some(B => {
      if (B === A) return false;
      const b0 = window_(sp.els[B.i], dur)[0];
      if (b0 < t - 0.3 || b0 > t + SWAP_S) return false;
      const ix = Math.min(A.x + A.w, B.x + B.w) - Math.max(A.x, B.x), iy = Math.min(A.y + A.h, B.y + B.h) - Math.max(A.y, B.y);
      return ix > 0 && iy > 0 && (ix * iy) / (A.w * A.h) >= cover;
    });
    if (!filled) out.push(`${sp.id}: ${ea.id ?? `#${A.i}`} (${ea.k}) leaves at ${t.toFixed(2)} s while ${stays.length} piece(s) stay and nothing takes its place: a hole (swap it, or let it leave with its card)`);
  }
  return out;
}

// visual upgrade item 2 (2026-11-09): a ring, stamp or check names the piece it marks ("on": id / "id.<row>"), a line or a
// cursor names at least one piece it joins or points at: hand coordinates missed their target (s13 ring, NOTES_LOG 15/16/18).
// Runs on the spec as written, before resolveAnchors turns ids into numbers (_on/_from/_to keep them).
export function handPlaced(sp) {
  const out = [];
  const held = (sp._held ?? []).map((e, i) => [e, `_held[${i}] (kept from "${sp.extends}")`]);
  [...held, ...(sp.els ?? []).map((e, i) => [e, `els[${i}]`])].forEach(([e, where]) => {
    const named = k => typeof e[k] === 'string' || typeof e[`_${k}`] === 'string';
    if (['ring', 'stamp', 'check'].includes(e.k) && !named('on'))
      out.push(`${sp.id}: ${where} (${e.k}) placed by hand at x/y: give it "on": the id of the piece it marks (gfx/anchor_lib.mjs)`);
    if (['line', 'cursor'].includes(e.k) && !named('from') && !named('to'))
      out.push(`${sp.id}: ${where} (${e.k}) joins two hand points: name the piece at one end at least ("from"/"to": an id)`);
  });
  return out;
}

// one mouse a card (Kamil 2026-12-05 D2 "dwa kursory"): scene_lib oneMouse takes a cursor away when the next comes in; a next
// cursor that comes in before the one on screen has clicked cuts that click short, and a "gone" after the next one's entrance
// leaves two pointers on screen
export function mouseProblems(sp) {
  const cur = [...(sp._held ?? []), ...(sp.els ?? [])].filter(e => e.k === 'cursor').sort((a, b) => (+a.at || 0) - (+b.at || 0));
  const out = [];
  for (let i = 1; i < cur.length; i++) {
    const a = cur[i - 1], b = cur[i], at = +b.at || 0, ca = a.click_at === undefined ? (+a.at || 0) + 0.75 : +a.click_at;
    const name = e => e.id ?? 'a cursor';
    if (at < ca) out.push(`${sp.id}: cursor ${name(b)} comes in at ${at.toFixed(2)} s, before ${name(a)} clicks (${ca.toFixed(2)} s): two pointers on screen, one mouse a card (let the next one start after the click)`);
    else if (a.gone !== undefined && +a.gone > at + 1e-6) out.push(`${sp.id}: cursor ${name(a)} stays to ${(+a.gone).toFixed(2)} s, after ${name(b)} comes in (${at.toFixed(2)} s): two pointers on screen`);
  }
  return out;
}

// an empty text box on screen (frame check orch-empty-frames-d1 2026-12-05: a white command box held 2.5 s before its first
// letter): a "code" box types from type_at (default at + 0.3), a "term" from cmd_at (default at + 0.5); the box comes in at
// most BLANK_BOX_MAX_S before its text starts, or it is an empty frame with a frame around it
export const BLANK_BOX_MAX_S = 0.8;
export function blankBoxProblems(sp) {
  const out = [];
  for (const e of [...(sp._held ?? []), ...(sp.els ?? [])]) {
    // a grid of cells is placeholders until its first "fill" (orch-dry13-placeholder-tiles 2026-12-06: the long's ch8_dry
    // showed 24 empty beige tiles for ~10 s, filled only at the end): the same limit as an empty text box
    if (e.k === 'grid' && Array.isArray(e.fill) && e.fill.length) {
      // the tiles show from the first "show" step (scene_lib grid; without "show" from at + 0.2)
      const at = Array.isArray(e.show) && e.show.length ? Math.min(...e.show.map(x => Number(x?.[0]) || 0)) : (Number(e.at) || 0) + 0.2;
      const first = Math.min(...e.fill.map(f => Number(f?.[0]) || 0)), wait = first - at;
      if (wait > BLANK_BOX_MAX_S + 1e-6) out.push(`${sp.id}: grid ${e.id ?? ''} stands as empty tiles ${wait.toFixed(2)} s (tiles in at ${at.toFixed(2)} s, first fill ${first.toFixed(2)} s; max ${BLANK_BOX_MAX_S} s): fill the first cells as they come in`);
      continue;
    }
    const key = e.k === 'code' ? 'type_at' : e.k === 'term' ? 'cmd_at' : null;
    if (!key || typeof e[key] !== 'number') continue;
    const at = Number(e.at) || 0, wait = e[key] - at;
    if (wait > BLANK_BOX_MAX_S + 1e-6) out.push(`${sp.id}: ${e.k} ${e.id ?? ''} stands empty ${wait.toFixed(2)} s (in at ${at.toFixed(2)} s, ${key} ${e[key].toFixed(2)} s; max ${BLANK_BOX_MAX_S} s): bring the box in with its first words`);
  }
  return out;
}

// empty paper at a card's start (orch-reopen3-d1-blank-top 2026-12-06, third reopen, NOTES_LOG 150): a 9:16 card is on
// screen from its first frame (no fade), so a first piece that comes in at 0.1-0.2 s with its 0.45 s entrance left ~0.3 s of
// bare paper at every switch of cards (D1 final 05 at 15.75 s); emptyProblems lets a card build for 1.5 s and never saw it.
// The first solid piece comes in by START_MAX_S, unless pieces are held over from the card before ("extends")
// The long's drawn scenes too (orch-long-empty-boards 2026-12-06: long DRY boards blank for 2-4 s at a card's start, ~277 s
// and ~1317 s): a board beside the face or a full card on paper is a blank flash the same way
export const START_MAX_S = OPEN_S;  // scene_lib draws such a piece in its end state at frame 0
export const measuredFill = sp => sp.canvas === 'v' || sp.type === 'scene';  // 9:16 cards and every 16:9 drawn scene
export function blankStartProblems(sp) {
  if (!measuredFill(sp) || (sp._held ?? []).length) return [];
  const ats = (sp.els ?? []).filter(e => e && !OVERLAY_KINDS.has(e.k)).map(e => Number(e.at) || 0);
  if (!ats.length) return [];
  const first = Math.min(...ats);
  return first > START_MAX_S + 1e-6 ? [`${sp.id}: its first piece comes in at ${first.toFixed(2)} s: the card is bare paper until then (a blank flash where one card follows another; max ${START_MAX_S} s): bring the first piece in at 0`] : [];
}

// Kamil 2026-12-04 (short feedback): "marker po tekście": a ring / underline / box that marks a text piece is drawn after the
// piece is there, never before it (the eye reads an empty circle). The marked piece = a non-overlay piece the ring's box
// covers by at least half of the smaller box; the ring must start no earlier than that piece.
export function markBeforeText(sp, rects) {
  const out = [];
  for (const R of rects.filter(r => sp.els[r.i]?.k === 'ring')) {
    const [m0] = window_(sp.els[R.i], sp.dur);
    for (const T of rects.filter(r => r !== R && !OVERLAY_KINDS.has(sp.els[r.i]?.k))) {
      const ix = Math.min(R.x + R.w, T.x + T.w) - Math.max(R.x, T.x), iy = Math.min(R.y + R.h, T.y + T.h) - Math.max(R.y, T.y);
      if (ix <= 0 || iy <= 0 || ix * iy < 0.5 * Math.min(R.w * R.h, T.w * T.h)) continue;
      const [t0] = window_(sp.els[T.i], sp.dur);
      if (m0 < t0 - 0.02) out.push(`${sp.id}: ring ${sp.els[R.i].id ?? R.i} at ${m0.toFixed(2)} s marks ${sp.els[T.i].id ?? T.i}, which enters at ${t0.toFixed(2)} s: the marker after the text (Kamil 2026-12-04)`);
    }
  }
  return out;
}

// a stamp judges a piece, so it sits on it or right against it (NOTES_LOG 16, Kamil 2026-11-05: "ZABLOKOWANE floated in empty
// space"; still in 9 scenes on the 2026-11-08 sheet): its box overlaps or comes within NEAR px of a piece on screen with it
export function stampProblems(sp, rects) {
  const out = [];
  for (const S of rects.filter(r => sp.els[r.i]?.k === 'stamp')) {
    const [s0, s1] = window_(sp.els[S.i], sp.dur);
    const gaps = rects.filter(r => r !== S && !OVERLAY_KINDS.has(sp.els[r.i]?.k)).filter(r => {
      const [r0, r1] = window_(sp.els[r.i], sp.dur);
      return r0 < s1 && s0 < r1;
    // box gap = the larger per-axis gap, 0 when the boxes overlap (lenient at corners: 40/40 diagonal reads 40, not 57)
    }).map(r => Math.max(r.x - (S.x + S.w), S.x - (r.x + r.w), r.y - (S.y + S.h), S.y - (r.y + r.h), 0));
    const gap = gaps.length ? Math.min(...gaps) : Infinity;
    if (gap > NEAR) out.push(`${sp.id}: stamp "${String(sp.els[S.i].text ?? '').slice(0, 24)}" ${Number.isFinite(gap) ? `floats ${Math.round(gap)} px from every piece` : 'has no piece on screen with it'}: put it on the piece it judges`);
  }
  return out;
}

// drawing accuracy (Kamil 2026-11-08: "nie w tym miejscu co trzeba rysujesz np te podkreslenie w kolku"): ring and line
// boxes are typed by hand in the plan, so they are measured against the laid-out words. texts: [{i, x, y, w, h}] = one
// rect per drawn line of words (world px). A ring either holds a line of words whole or stays off it, and holds something;
// a line starts and ends on a piece, not in the air.
const NEAR = 40, STROKE = 4;  // px: a line end this near a piece is on it; half the ring stroke (7) rounded up
export function drawProblems(sp, rects, texts) {
  const out = [], on = (e, f) => { const [a0, a1] = window_(e, sp.dur), [b0, b1] = window_(f, sp.dur); return a0 < b1 && b0 < a1; };
  const label = i => `${sp.els[i].id ?? `#${i}`} (${sp.els[i].k})`;
  sp.els.forEach((e, i) => {
    if (e.k === 'ring') {
      const shape = e.shape ?? autoShape(e.w, e.h);  // scene_lib ring: a flat row (w >= 3h) is drawn as a rough box, "underline" as a line under the box
      const nonOverlay = B => B.i !== i && !OVERLAY_KINDS.has(sp.els[B.i].k) && on(e, sp.els[B.i]);
      if (shape !== 'circle') {  // measured on the shape that is drawn (rough_lib roughBox pad 14 / roughUnderline pad 10), not on an ellipse
        const pad = e.pad ?? (shape === 'box' ? 14 : 10), meets = (B, x0, y0, x1, y1) => B.x < x1 && B.x + B.w > x0 && B.y < y1 && B.y + B.h > y0;
        let held = 0;
        for (const T of texts) {
          if (T.i === i || !on(e, sp.els[T.i])) continue;
          if (shape === 'box') {
            const [x0, y0, x1, y1] = [e.x - pad, e.y - pad, e.x + e.w + pad, e.y + e.h + pad];  // the pen's centre line: a word is inside it or clear of it
            if (!meets(T, x0 - STROKE, y0 - STROKE, x1 + STROKE, y1 + STROKE)) continue;
            if (T.x >= x0 + STROKE && T.y >= y0 + STROKE && T.x + T.w <= x1 - STROKE && T.y + T.h <= y1 - STROKE) held++;
            else out.push(`${sp.id}: ring ${label(i)} cuts the words of ${label(T.i)} (line ${Math.round(T.x)},${Math.round(T.y)} ${Math.round(T.w)}x${Math.round(T.h)} is not inside the drawn box): box the whole line or move it`);
          } else {  // underline: the stroke runs under the box; it must not run through a word, and the words it underlines sit in the box above it
            const yy = e.y + e.h + pad;
            if (meets(T, e.x - 4, yy - STROKE, e.x + e.w + 4, yy + STROKE + 5)) out.push(`${sp.id}: ring ${label(i)} cuts the words of ${label(T.i)} (the underline at y ${Math.round(yy)} runs through line ${Math.round(T.x)},${Math.round(T.y)} ${Math.round(T.w)}x${Math.round(T.h)}): move it`);
            else if (meets(T, e.x, e.y, e.x + e.w, e.y + e.h)) held++;
          }
        }
        const box = rects.some(B => nonOverlay(B) && (shape === 'box'
          ? B.x >= e.x - pad && B.y >= e.y - pad && B.x + B.w <= e.x + e.w + pad && B.y + B.h <= e.y + e.h + pad  // a whole piece in the box
          : meets(B, e.x - pad, e.y - pad, e.x + e.w + pad, e.y + e.h + pad)));  // an underline sits under a piece it touches
        if (!held && !box) out.push(`${sp.id}: ring ${label(i)} circles nothing (no line of words, no piece inside ${e.x},${e.y} ${e.w}x${e.h})`);
        return;
      }
      // the ring is drawn as an ellipse (scene_lib ring: pad 24, radius 0.97-1.03, ry up to +5 %, stroke 7)
      const pad = e.pad ?? 24, cx = e.x + e.w / 2, cy = e.y + e.h / 2, rx = e.w / 2 + pad, ry = e.h / 2 + pad;
      const inner = ([x, y]) => ((x - cx) / (rx * 0.97 - STROKE)) ** 2 + ((y - cy) / (ry * 0.97 - STROKE)) ** 2 <= 1;
      const ox = rx * 1.03 + STROKE, oy = ry * 1.03 * 1.05 + STROKE;  // nearest point of a box to the centre, in the circle space of the outer ellipse
      const reaches = B => Math.hypot((Math.min(Math.max(cx, B.x), B.x + B.w) - cx) / ox, (Math.min(Math.max(cy, B.y), B.y + B.h) - cy) / oy) < 1;
      const corners = B => [[B.x, B.y], [B.x + B.w, B.y], [B.x, B.y + B.h], [B.x + B.w, B.y + B.h]];
      let held = 0;
      for (const T of texts) {
        if (T.i === i || !on(e, sp.els[T.i]) || !reaches(T)) continue;
        if (corners(T).every(inner)) held++;
        else out.push(`${sp.id}: ring ${label(i)} cuts the words of ${label(T.i)} (line ${Math.round(T.x)},${Math.round(T.y)} ${Math.round(T.w)}x${Math.round(T.h)} is not inside the drawn ellipse): circle the whole line or move it`);
      }
      const box = rects.some(B => nonOverlay(B)
        && B.x >= e.x - pad && B.y >= e.y - pad && B.x + B.w <= e.x + e.w + pad && B.y + B.h <= e.y + e.h + pad);  // a whole piece in the ring's box
      if (!held && !box) out.push(`${sp.id}: ring ${label(i)} circles nothing (no line of words, no piece inside ${e.x},${e.y} ${e.w}x${e.h})`);
    }
    if (e.k === 'line' && !e.free && Array.isArray(e.from) && Array.isArray(e.to)) {  // "free": a road or a time axis, not a link
      for (const [end, P] of [['from', e.from], ['to', e.to]]) {
        const d = Math.min(Infinity, ...rects.filter(B => B.i !== i && sp.els[B.i].k !== 'line' && on(e, sp.els[B.i]))
          .map(B => Math.hypot(Math.max(0, B.x - P[0], P[0] - B.x - B.w), Math.max(0, B.y - P[1], P[1] - B.y - B.h))));
        if (d > NEAR) out.push(`${sp.id}: line ${label(i)} "${end}" ${P.join(',')} ends ${d === Infinity ? 'with no piece on screen' : `${Math.round(d)} px from any piece`}: put it on its piece`);
      }
    }
  });
  return out;
}

// layout (Kamil 2026-11-22, NOTES_LOG #64: "tragiczny chaos w rysowaniu ... strasznie rozjebane"; stills C_04, C_19, the
// bars "Człowiek w procesie" with "mniej / coraz więcej" printed over it): three things a person drawing never does.
// 1. two lines of words on top of each other, also inside one piece (texts = one rect per drawn line, see measurePieces)
export function textOnText(sp, texts) {
  const out = [], seen = new Set();
  for (let a = 0; a < texts.length; a++) for (let b = a + 1; b < texts.length; b++) {
    const A = texts[a], B = texts[b];
    if (A.i === B.i && A.node === B.node) continue;  // one text node wrapping over two lines never overlaps itself
    if (A.sw != null && A.sw === B.sw && A.swv !== B.swv) continue;  // two "set" values of one cell: shown one after another, never together
    const [a0, a1] = window_(sp.els[A.i], sp.dur), [b0, b1] = window_(sp.els[B.i], sp.dur);
    if (a1 <= b0 || b1 <= a0) continue;
    const ix = Math.min(A.x + A.w, B.x + B.w) - Math.max(A.x, B.x), iy = Math.min(A.y + A.h, B.y + B.h) - Math.max(A.y, B.y);
    if (ix <= TOUCH / 2 || iy <= TOUCH / 2) continue;
    const key = `${A.s}|${B.s}`; if (seen.has(key)) continue; seen.add(key);
    out.push(`${sp.id}: words "${A.s.slice(0, 24)}" and "${B.s.slice(0, 24)}" are printed over each other (${Math.round(ix)}x${Math.round(iy)} px): move one`);
  }
  return out;
}

// 2. a line (arrow, link) runs through the words of a piece it does not join; paths = [{i, pts: [[x, y], ...]}] sampled
// along the drawn path (world px). Its ends sit on its own pieces, so only the middle (END px off each end) is measured.
const END = 60;
export function lineThroughWords(sp, paths, texts) {
  const out = [];
  for (const { i, pts } of paths) {
    const e = sp.els[i]; if (!e || e.k !== 'line' || e.free) continue;
    const mid = pts.filter(([x, y]) => Math.hypot(x - pts[0][0], y - pts[0][1]) > END && Math.hypot(x - pts.at(-1)[0], y - pts.at(-1)[1]) > END);
    const hit = new Set();
    for (const T of texts) {
      if (T.i === i || hit.has(T.s)) continue;
      const [a0, a1] = window_(sp.els[T.i], sp.dur), [b0, b1] = window_(e, sp.dur);
      if (a1 <= b0 || b1 <= a0) continue;
      if (mid.some(([x, y]) => x > T.x + 2 && x < T.x + T.w - 2 && y > T.y + 2 && y < T.y + T.h - 2)) {
        hit.add(T.s); out.push(`${sp.id}: line ${e.id ?? `#${i}`} runs through the words "${T.s.slice(0, 24)}": route it around or move the piece`);
      }
    }
  }
  return out;
}

// 3. a piece far from every other piece on screen with it, not joined by a line: the eye has no road to it (C_19
// "szczegóły (schemat)", the lonely "Mechanik" and "Klient" at the edges). LONELY px = box gap in the 2560x1440 world.
export const LONELY = 420;
export function lonelyPieces(sp, rects) {
  const out = [], solid = rects.filter(r => sp.els[r.i] && !OVERLAY_KINDS.has(sp.els[r.i].k));
  if (solid.length < 3) return out;  // one or two pieces: a big statement, not a diagram
  const id = r => sp.els[r.i].id;
  const joined = new Set(sp.els.filter(e => e.k === 'line').flatMap(e => [e._from ?? e.from, e._to ?? e.to])
    // a callout tag's leader line joins the tag to the piece it names (anchor_lib: "to" = a piece id); the piece is not freed
    .concat(sp.els.filter(e => e.k === 'tag' && typeof (e._to ?? e.to) === 'string').map(e => e.id))
    .filter(x => typeof x === 'string').map(x => x.split('.')[0]));
  // the caption line between a piece above the band and one under it joins them (row 94: the drawing goes on under the
  // captions); the band's height (world px, fixed camera) does not count as empty space
  const c = Array.isArray(sp.cam) && sp.cam.length === 1 ? sp.cam[0] : null, band = sp.caption_band;
  const across = (up, down) => (c && Array.isArray(band) && band.length === 2 && (up.y + up.h - c.y) * c.z <= band[0] && (down.y - c.y) * c.z >= band[1] ? (band[1] - band[0]) / c.z : 0);
  for (const R of solid) {
    if (joined.has(id(R))) continue;
    const [r0, r1] = window_(sp.els[R.i], sp.dur);
    const gaps = solid.filter(o => o !== R).filter(o => { const [o0, o1] = window_(sp.els[o.i], sp.dur); return o0 < r1 && r0 < o1; })
      .map(o => Math.max(o.x - (R.x + R.w), R.x - (o.x + o.w), o.y - (R.y + R.h) - across(R, o), R.y - (o.y + o.h) - across(o, R), 0));
    if (gaps.length && Math.min(...gaps) > LONELY) {
      const e = sp.els[R.i];
      out.push(`${sp.id}: ${e.id ?? `#${R.i}`} (${e.k}${e.text ? ` "${String(e.text).slice(0, 24)}"` : ''}) stands ${Math.round(Math.min(...gaps))} px from every other piece: put it next to what it belongs to or join it with a line`);
    }
  }
  return out;
}

// phone readability (Kamil 2026-11-05 note 15: "tablice boczne za małe na telefon"; design 2026-11-05 step 1): a line of
// words, after the camera scale, is at least 40 px on the 1440 frame while it is read, i.e. its first READ_S seconds on
// screen (the camera may pull back later, once it is read). A phone shows a 16:9 frame held sideways over its short side
// (1440 px) and a 9:16 frame upright over the same side (1080 px), so the same size there is 40 * 1080 / 1440 = 30 px.
// cam = [[t, scale]] sampled in the page; texts carry s = the words, for the message.
export const MIN_TEXT_PX = { h: 40, v: 30 }, READ_S = 1.5, READ_MIN_S = 1.2;  // READ_MIN_S: the shortest time a piece of words is up
export function readProblems(sp, texts, cam) {
  const min = MIN_TEXT_PX[sp.canvas === 'v' ? 'v' : 'h'], out = [], seen = new Set();
  // and long enough on screen to be read: a punch line that comes in 0.8 s before the card ends cannot be (s08 2026-11-08)
  // a text node that wraps gives one rect per line, each with the whole node's words: count a node once (T.node)
  const words = new Map(), counted = new Set();
  for (const T of texts) {
    const key = `${T.i}:${T.node ?? counted.size}`;
    if (counted.has(key)) continue;
    counted.add(key); words.set(T.i, (words.get(T.i) ?? 0) + String(T.s ?? '').split(/\s+/).filter(Boolean).length);
  }
  for (const [i, n] of words) {
    const [a0, a1] = window_(sp.els[i], sp.dur), need = Math.max(READ_MIN_S, 0.6 + 0.25 * n);
    if (a1 - a0 < need - 1e-6) out.push(`${sp.id}: ${sp.els[i].id ?? `#${i}`} (${sp.els[i].k}, ${n} words) is on screen ${(a1 - a0).toFixed(1)} s, it needs ${need.toFixed(1)} s to be read: earlier, or a longer card`);
  }
  for (const T of texts) {
    const [a0, a1] = window_(sp.els[T.i], sp.dur), from = a0 + 0.5, to = Math.min(a1, a0 + 0.5 + READ_S);
    const got = cam.filter(([t]) => t >= from - 1e-6 && t <= to + 1e-6).map(c => c[1]);
    const k = got.length ? Math.min(...got) : (cam.find(([t]) => t >= a0)?.[1] ?? 1), h = T.h * k;
    const key = `${T.i}|${T.s}`;
    if (h < min && !seen.has(key)) {
      seen.add(key);
      out.push(`${sp.id}: "${String(T.s ?? '').slice(0, 30)}" (${sp.els[T.i].k}) is ${Math.round(h)} px on the frame (line ${Math.round(T.h)} px x camera ${k.toFixed(2)}), at least ${min} on a phone: fewer pieces, bigger text or a full screen`);
    }
  }
  return out;
}

// every drawn piece, words or not, stays up long enough for the eye: a ring, a tick, a prop or the mascot that comes in 0.25 s
// before its card ends is drawn and never seen (Kamil 2026-12-05 short "zrobione" i3: "zostawiasz element na 0.25 sekundy i nie
// da się realnie oczami zobaczyć"; READ_MIN_S covered only pieces with words). SEEN_MIN_S from its first moment to "gone" (or the
// card's end); a tick that turns into an X ("x_at") keeps the X up >= SEEN_AFTER_S, the change is the point of the piece;
// a prop's act (gfx/prop_acts.mjs: enter, move, hop ...) ends >= SEEN_AFTER_S before the piece goes, so its result HOLDS
// (ref study 2026-12-05 cause 2: objects do the verb and then hold; i3 had the broom's sweep end 0.40 s after its card).
export const SEEN_MIN_S = 0.8, SEEN_AFTER_S = 0.6;
export function seenProblems(sp) {
  const out = [];
  (sp.els ?? []).forEach((e, i) => {
    const [a0, a1] = window_(e, sp.dur), n = `${sp.id}: ${e.id ?? `#${i}`} (${e.k})`;
    if (a1 - a0 < SEEN_MIN_S - 1e-6) out.push(`${n} is on screen ${(a1 - a0).toFixed(2)} s, at least ${SEEN_MIN_S}: bring it in earlier, keep it longer or drop it`);
    else if (typeof e.x_at === 'number' && a1 - e.x_at < SEEN_AFTER_S - 1e-6) out.push(`${n} turns into an X at ${e.x_at} s and is gone ${(a1 - e.x_at).toFixed(2)} s later, at least ${SEEN_AFTER_S}: the X must be seen`);
    for (const a of (e.acts ?? []).filter(x => x.do !== 'exit')) {  // an exit's result is the piece gone: nothing to hold
      const end = (typeof a.at === 'number' ? a.at : a0) + (a.d ?? ACT_DUR[a.do] ?? 0);
      if (a1 - end < SEEN_AFTER_S - 1e-6) out.push(`${n}: its "${a.do}" ends at ${end.toFixed(2)} s, ${(a1 - end).toFixed(2)} s before it goes (at least ${SEEN_AFTER_S}): the result must hold, start the act earlier or keep the piece longer`);
    }
  });
  return out;
}

// "caption_band": [y0, y1] in frame px (a short with one caption level, plan caption_level): a full-screen scene draws above
// AND below the captions, only the band stays free (Kamil 2026-12-05 "pod tymi napisami rysować i pisać"). The camera is one
// fixed stop {x, y, z} so a piece's frame box is known before the render: frame = (world - (x, y)) * z (camKeyframes).
// K24 (NOTES_LOG 98, Kamil "wypełniaj pustkę nowymi formami, a nie przesuwaj te, co były przystosowane do ciasnej formy"): what
// stands under the band is a FORM that adds to the sentence (flow, bars, table, chat, prop...), not loose pieces moved down
export const LOOSE_KINDS = new Set(['chip', 'tag', 'text', 'say', 'stat', 'check', 'head', 'big', 'stamp', 'ring', 'arrow', 'cursor', 'line', 'icon']);
export function bandProblems(sp, rects) {
  const b = sp.caption_band;
  if (b === undefined) return [];
  if (!Array.isArray(b) || b.length !== 2 || !b.every(Number.isFinite) || !(b[0] < b[1])) return [`${sp.id}: "caption_band" = [y0, y1] frame px, y0 < y1`];
  const c = Array.isArray(sp.cam) && sp.cam.length === 1 ? sp.cam[0] : null;
  if (!c || ![c.x, c.y, c.z].every(Number.isFinite)) return [`${sp.id}: "caption_band" needs one fixed camera stop {t, x, y, z}, so the pieces' frame boxes are known`];
  const out = [], below = [], above = [];
  for (const r of rects) {
    const e = sp.els[r.i];
    if (!e) continue;
    const y0 = (r.y - c.y) * c.z, y1 = (r.y + r.h - c.y) * c.z;
    if (y0 < b[1] && y1 > b[0]) out.push(`${sp.id}: ${e.id ?? `#${r.i}`} (${e.k}) spans y ${Math.round(y0)}..${Math.round(y1)} across the caption band ${b[0]}..${b[1]}: above or below it`);
    else (y0 >= b[1] ? below : above).push(e);
  }
  // orch note D3 final 2026-12-05 (0:22-0:26 the lower half empty under 'Moja bramka', no face pane): Kamil "every frame
  // carries the face or a filled card, no empty half-screens". Each half of a full-screen scene has a piece in by
  // EMPTY_MAX_S, the same build time a card gets (emptyProblems)
  for (const [half, list] of [['under', below], ['over', above]]) {
    const first = list.length ? Math.min(...list.map(e => (typeof e.at === 'number' ? e.at : 0))) : null;
    if (first === null) out.push(`${sp.id}: nothing ${half} the caption band: half the frame stays empty (Kamil: the face or a filled card, no empty half-screens): draw a form there`);
    else if (first > EMPTY_MAX_S + 1e-6) out.push(`${sp.id}: the half ${half} the caption band is empty until ${first.toFixed(2)} s (at most ${EMPTY_MAX_S}): bring its first piece in with the card, it acts on its word later`);
  }
  if (below.length && below.every(e => LOOSE_KINDS.has(e.k)))
    out.push(`${sp.id}: under the caption band only loose pieces (${below.map(e => e.k).join(', ')}): draw a NEW form there that adds to the sentence (flow, bars, table, chat, prop...), not pieces spread apart (Kamil K24, NOTES_LOG 98)`);
  return out;
}

// half fill (orch-halfempty-fullcards 2026-12-05, K107): bandProblems only asks that each half of a full-screen scene has a
// piece in by EMPTY_MAX_S, and emptyProblems measures the box of ALL pieces, which spans both halves; so a 280 px prop alone
// under the captions passed while ~85 % of that half stayed bare paper (finals 07 / 08). Each half of a "caption_band" scene is
// measured alone: the box of its pieces already in (frame px, clipped to the half), over the half's area (full frame width x
// the half's height, the bottom HALF_BOTTOM px left to the platform UI); a run under HALF_FILL_MIN longer than EMPTY_MAX_S fails
export const HALF_FILL_MIN = 0.4, HALF_BOTTOM = 120, FRAME_H_V = 1920;
export function halfFillProblems(sp, rects) {
  const b = sp.caption_band, c = Array.isArray(sp.cam) && sp.cam.length === 1 ? sp.cam[0] : null;
  if (sp.canvas !== 'v' || !(sp.dur > 0) || b === undefined) return [];
  // a scene it cannot measure is named, not passed (pg-review run8: a bad band gave a NaN share, several stops were skipped)
  if (!Array.isArray(b) || b.length !== 2 || !(b[0] > 0) || !(b[1] > b[0]) || !(b[1] < FRAME_H_V - HALF_BOTTOM))
    return [`${sp.id}: "caption_band" ${JSON.stringify(b)} is not [top, bottom] inside 0..${FRAME_H_V - HALF_BOTTOM}: the half fill cannot be measured`];
  if (!c || ![c.x, c.y, c.z].every(Number.isFinite))
    return [`${sp.id}: a caption-band scene keeps one still camera stop (cam: [{x, y, z}]): the half fill cannot be measured on a moving camera`];
  const solid = rects.filter(r => sp.els[r.i] && !OVERLAY_KINDS.has(sp.els[r.i].k)).map(r => ({ r, at: Number(sp.els[r.i].at) || 0,
    x0: (r.x - c.x) * c.z, x1: (r.x + r.w - c.x) * c.z, y0: (r.y - c.y) * c.z, y1: (r.y + r.h - c.y) * c.z }));
  const out = [];
  for (const [half, top, bottom] of [['over', 0, b[0]], ['under', b[1], FRAME_H_V - HALF_BOTTOM]]) {
    const mine = solid.filter(p => p.y0 < bottom && p.y1 > top);
    let start = null, worst = null, low = 1;
    const close = t => { if (start !== null && t - start > EMPTY_MAX_S && (!worst || t - start > worst[1] - worst[0])) worst = [start, t]; start = null; };
    for (let t = 0; t <= sp.dur + 1e-9; t += 0.1) {
      const inn = mine.filter(p => p.at <= t + 1e-9);
      const share = inn.length ? Math.min(1, (Math.min(FRAME_W_V, Math.max(...inn.map(p => p.x1))) - Math.max(0, Math.min(...inn.map(p => p.x0)))) / FRAME_W_V)
        * Math.min(1, (Math.min(bottom, Math.max(...inn.map(p => p.y1))) - Math.max(top, Math.min(...inn.map(p => p.y0)))) / (bottom - top)) : 0;
      if (t >= EMPTY_MAX_S) low = Math.min(low, share);
      if (share < HALF_FILL_MIN) { if (start === null) start = t; } else close(t);
    }
    close(sp.dur);
    if (worst) out.push(`${sp.id}: the half ${half} the caption band is near empty from ${worst[0].toFixed(1)} to ${worst[1].toFixed(1)} s (its pieces fill ${Math.round(low * 100)} % of it, at least ${HALF_FILL_MIN * 100}, max ${EMPTY_MAX_S} s; orch-halfempty-fullcards): grow the drawing there (refs 85-90 % wide) or keep the face pane`);
  }
  return out;
}

// pane fill (orch-sparse-split-card-07 2026-12-06, K111): emptyProblems measures the box of ALL pieces, and on a split card the
// headline alone spans the width, so finale 07 "skrot" passed for ~3 s with its title over a 330 px bar (~6 % of the pane).
// On a 9:16 card without a caption band (split / corner: the face is in its own pane) the drawing (every piece but the
// headline and overlays) must fill PANE_FILL_MIN of the pane under the headline, after the camera's scale at that moment;
// a run under it longer than EMPTY_MAX_S fails the card (the same 1.5 s build as an empty screen)
export const PANE_FILL_MIN = 0.4;
export function paneFillProblems(sp, rects, cam, safe) {
  if (!measuredFill(sp) || !(sp.dur > 0) || sp.caption_band !== undefined || !sp.els?.length) return [];
  const solid = rects.filter(r => sp.els[r.i] && !OVERLAY_KINDS.has(sp.els[r.i].k));
  const heads = solid.filter(r => sp.els[r.i].k === 'head'), draw = solid.filter(r => sp.els[r.i].k !== 'head');
  const scale = t => { let k = cam.length ? cam[0][1] : 1; for (const [ct, ck] of cam) if (ct <= t) k = ck; return k; };
  let start = null, worst = null, low = 1;
  const close = t => { if (start !== null && t - start > EMPTY_MAX_S + 1e-6 && (!worst || t - start > worst[1] - worst[0])) worst = [start, t]; start = null; };
  for (let t = 0; t <= sp.dur + 1e-9; t += 0.1) {
    const k = scale(t), inn = draw.filter(r => (Number(sp.els[r.i].at) || 0) <= t + 1e-9).map(r => grownRect(sp.els[r.i], r, t));
    const headH = Math.max(0, ...heads.filter(r => (Number(sp.els[r.i].at) || 0) <= t + 1e-9).map(r => r.h)) * k;
    const paneH = Math.max(1, safe.h - headH);
    const share = inn.length ? Math.min(1, (Math.max(...inn.map(r => r.x + r.w)) - Math.min(...inn.map(r => r.x))) * k / safe.w)
      * Math.min(1, (Math.max(...inn.map(r => r.y + r.h)) - Math.min(...inn.map(r => r.y))) * k / paneH) : 0;
    if (t >= EMPTY_MAX_S) low = Math.min(low, share);
    if (share < PANE_FILL_MIN) { if (start === null) start = t; } else close(t);
  }
  close(sp.dur);
  return worst ? [`${sp.id}: the drawing under the headline fills ${Math.round(low * 100)} % of its pane from ${worst[0].toFixed(1)} to ${worst[1].toFixed(1)} s (at least ${PANE_FILL_MIN * 100}, max ${EMPTY_MAX_S} s; orch-sparse-split-card-07): bring the main drawing in with the card, larger`] : [];
}

// band fill (observe, 2026-12-01, house-style 9): in 9:16 the references fill the band above the face with their cards
// (EricWTech card 940x680 in a 960x930 band = 0.72 of it); one wide card 300 px tall in that band reads as a slide. The
// share = drawn pieces' box x the largest camera scale, over the free area. Below FILL_MIN: narrower pieces (the camera
// zooms them up) or a second piece stacked under the first. Printed as FILL, not counted as a clash (start in observe).
// hero type (observe, clone test 2026-12-05, docs/designs/2026-12-05-clone-test.md, NOTES_LOG 101): every ref card carries
// 1-3 words at 70-110 px next to small detail; a word >= 60 px (OCR box) is in ~50 % of ref frames, 5 % of ours (text_scale.py).
// A 9:16 scene whose tallest text line, after the largest camera scale, is under HERO_LINE_PX (~70 px type: 60 px glyph box
// at line-height 1.2) has no hero. Printed as FILL (observe), not counted as a clash.
export const HERO_LINE_PX = 84;
// phase A 2026-12-05: on a 9:16 scene (the shorts loop) a hole and a missing hero word fail the scene like a clash (Kamil
// "usunąć jeden element i zostawić dziurę", NOTES_LOG 101 hero type); the 16:9 long keeps them as FILL advice
export const failsOnHoleAndHero = sp => sp.canvas === 'v';
export function heroProblems(sp, texts, cam) {
  if (sp.canvas !== 'v' || !texts.length) return [];
  const k = Math.max(1e-9, ...cam.map(c => c[1])), top = Math.max(...texts.map(T => T.h)) * k;
  return top < HERO_LINE_PX ? [`${sp.id}: no hero word: the tallest text line is ${Math.round(top)} px on the frame (refs 70-110 px type, at least ${HERO_LINE_PX} px line): one word or number of the sentence big (big, say, text size >= 70)`] : [];
}

export const FILL_MIN = 0.45;
// words cut by their own piece (a code line wider than its card, i8 2026-12-05 "Do każdego punkt|"): more than CLIP_MAX of
// a line's width hidden by a box of the piece that clips without an ellipsis
export const CLIP_MAX = 0.02, CLIP_PX = 2;
export function clippedWords(sp, texts) {
  const seen = new Set();
  // a share OR pixels (Kamil 2026-12-05, "nie pilnujesz kompozycji, y się nie mieści w okienku": 5 px of one letter of a
  // 32-letter line = 0.5 %, under the share, yet a cut letter is plain to see)
  return texts.filter(T => (T.clip > CLIP_MAX || T.clip * (T.w ?? 0) > CLIP_PX) && !seen.has(`${T.i}|${T.s}`) && seen.add(`${T.i}|${T.s}`))
    .map(T => `${sp.id}: "${String(T.s).slice(0, 30)}" (${sp.els[T.i]?.k}) is cut off by its own box (${Math.round(T.clip * 100)} % hidden): a wider piece or shorter lines`);
}
// a big word's "verb": "grow" scales it 1.3x about its centre from verb_at on (scene_lib @keyframes kvgrow): the camera
// frames that size then (sceneFit p.grow), so the fill is measured at that size too (t = undefined: its end state)
export const KV_GROW = 1.3;
export function grownRect(e, r, t) {
  if (!(e && e.k === 'big' && e.verb === 'grow' && (t === undefined || t >= (Number(e.verb_at) || 0) - 1e-9))) return r;
  const d = (KV_GROW - 1) / 2;
  return { ...r, x: r.x - r.w * d, y: r.y - r.h * d, w: r.w * KV_GROW, h: r.h * KV_GROW };
}
export function fillProblems(sp, rects, cam, safe) {
  if (sp.canvas !== 'v') return [];
  const solid = rects.filter(r => sp.els[r.i] && !OVERLAY_KINDS.has(sp.els[r.i].k)).map(r => grownRect(sp.els[r.i], r));
  if (!solid.length) return [];
  const k = Math.max(1e-9, ...cam.map(c => c[1]));
  const bw = Math.max(...solid.map(r => r.x + r.w)) - Math.min(...solid.map(r => r.x));
  const bh = Math.max(...solid.map(r => r.y + r.h)) - Math.min(...solid.map(r => r.y));
  const share = Math.min(1, (bw * k) / safe.w) * Math.min(1, (bh * k) / safe.h);
  return share < FILL_MIN ? [`${sp.id}: the drawing fills ${Math.round(share * 100)} % of the band above the face (references ~70 %, at least ${FILL_MIN * 100}): narrower pieces or a second piece under the first`] : [];
}

// card width (observe, 2026-12-06; orch-ref-gaps + self-card-size: D2 frames vs 12 ref hooks, our card ~60 % of the frame
// width with text half the refs' size, the refs one card 85-90 % wide under a two-line headline). The drawn pieces' box x the
// largest camera scale, over the 1080 px frame width. Printed as FILL (observe) until the shorts of 2026-12-05 are measured.
export const WIDTH_MIN = 0.75, FRAME_W_V = 1080;
export function widthProblems(sp, rects, cam) {
  if (sp.canvas !== 'v') return [];
  const solid = rects.filter(r => sp.els[r.i] && !OVERLAY_KINDS.has(sp.els[r.i].k)).map(r => grownRect(sp.els[r.i], r));
  if (!solid.length) return [];
  const k = Math.max(1e-9, ...cam.map(c => c[1]));
  const share = (Math.max(...solid.map(r => r.x + r.w)) - Math.min(...solid.map(r => r.x))) * k / FRAME_W_V;
  return share < WIDTH_MIN ? [`${sp.id}: the card is ${Math.round(share * 100)} % of the frame width (refs 85-90 %, at least ${WIDTH_MIN * 100}): wider pieces, or fewer pieces side by side so the camera frames them larger`] : [];
}

// near-empty screen (phase B 2026-12-05, rubric vs the_distilledai / marcinkrupinski / arjay_the_dev): short "bramka" showed
// 3.3 s of a full-screen scene with one small chat bubble before its form came in; the ref frames are never empty. In 9:16 the
// pieces already in (their "at" passed) must fill EMPTY_MIN of the band, after the camera's scale at that moment; a run
// under it longer than EMPTY_MAX_S fails the scene. Measured on 4 of our short work dirs: 0.30 caught only 3 scenes and
// missed both weak frames of the contact sheet (stop, formularz); 0.45 caught them.
export const EMPTY_MIN = 0.45, EMPTY_MAX_S = 1.5;  // = FILL_MIN (refs ~70 %); a card may build for 1.5 s
// a 16:9 full card is also judged by the area its pieces really cover (orch-long-empty-boards 2026-12-06, DRY 15:16 637-646 s:
// a chip top left and a small settings panel bottom right spanned the whole band, so the box measure passed a near-empty
// screen for 7 s); 9:16 keeps the box measure its refs were calibrated on
export const EMPTY_AREA_16 = 0.2;
const unionShare = (rs, k, safe) => {  // share of the safe frame the pieces cover, on a 20 px grid (overlaps counted once)
  const G = 20, on = new Set();
  for (const r of rs) for (let x = Math.floor(r.x * k / G); x < Math.ceil((r.x + r.w) * k / G); x++)
    for (let y = Math.floor(r.y * k / G); y < Math.ceil((r.y + r.h) * k / G); y++) on.add(x * 100000 + y);
  return Math.min(1, on.size * G * G / (safe.w * safe.h));
};
export function emptyProblems(sp, rects, cam, safe) {
  if (!measuredFill(sp) || !(sp.dur > 0)) return [];
  const solid = rects.filter(r => sp.els[r.i] && !OVERLAY_KINDS.has(sp.els[r.i].k));
  const scale = t => { let k = cam.length ? cam[0][1] : 1; for (const [ct, ck] of cam) if (ct <= t) k = ck; return k; };
  let start = null, worst = null;
  const close = t => { if (start !== null && t - start > EMPTY_MAX_S && (!worst || t - start > worst[1] - worst[0])) worst = [start, t]; start = null; };
  for (let t = 0; t <= sp.dur + 1e-9; t += 0.1) {
    const inn = solid.filter(r => (Number(sp.els[r.i].at) || 0) <= t + 1e-9).map(r => grownRect(sp.els[r.i], r, t));
    let share = 0;
    if (inn.length) {
      const k = scale(t);
      const bw = Math.max(...inn.map(r => r.x + r.w)) - Math.min(...inn.map(r => r.x));
      const bh = Math.max(...inn.map(r => r.y + r.h)) - Math.min(...inn.map(r => r.y));
      share = Math.min(1, (bw * k) / safe.w) * Math.min(1, (bh * k) / safe.h);
      if (sp.canvas !== 'v' && unionShare(inn, k, safe) < EMPTY_AREA_16) share = 0;  // scattered small pieces: still empty
    }
    if (share < EMPTY_MIN) { if (start === null) start = t; } else close(t);
  }
  close(sp.dur);
  const why = sp.canvas === 'v' ? `pieces in fill under ${Math.round(EMPTY_MIN * 100)} % of the band` :
    `pieces in fill under ${Math.round(EMPTY_MIN * 100)} % of the band or covering under ${Math.round(EMPTY_AREA_16 * 100)} % of the frame`;
  return worst ? [`${sp.id}: the screen is near empty from ${worst[0].toFixed(1)} to ${worst[1].toFixed(1)} s (${why}, max ${EMPTY_MAX_S} s): bring the main piece in with the card, or a big word while it comes`] : [];
}

// a quote or a post writes itself on (gfx/scene_lib.mjs writeOn, Kamil 2026-12-06 "teksty ... one sie moga pisac a nie tylko
// pojawiac jezeli to sensowne"): kept whole only with "write": false and a "write_why" saying why it lands at once
export function unwritten(sp) {
  return (sp.els ?? []).filter(e => ['quote', 'post'].includes(e?.k) && e.write === false && !(typeof e.write_why === 'string' && e.write_why.trim()))
    .map(e => `${sp.id}: ${e.k} ${e.id ?? '?'} "write": false with no "write_why": a written text writes itself on, or say why it lands whole`);
}

// state change in the same element (ref lesson R42, arjay "5 -> 6", a row turns red; morph in 12/12 ref channels): a 9:16
// scene changes what one of its pieces shows at least once per STATE_EVERY seconds: a "set", a form field set / button
// press / note, a fan card flip, a flow fail or way back, a prop's own act, a big word's verb, an unveil, a strike, a step,
// a YouTube page's scroll, typed comment, send and incoming comments
export const STATE_EVERY = 15;
export function stateEvents(sp) {
  let n = 0;
  for (const e of sp.els ?? []) {
    n += (Array.isArray(e.set) ? e.set.length : 0) + (Array.isArray(e.fail) ? e.fail.length : 0) + (Array.isArray(e.back) ? e.back.length : 0);
    n += (Array.isArray(e.steps) && e.k === 'steps' ? e.steps.length : 0) + (e.verb ? 1 : 0) + (e.unveil !== undefined && !NO_UNVEIL.includes(e.k) ? 1 : 0) + (e.strike_at !== undefined ? 1 : 0);
    n += (e.fields ?? []).reduce((a, f) => a + (Array.isArray(f?.set) ? f.set.length : 0), 0) + (e.button?.press_at !== undefined ? 1 : 0) + (e.note ? 1 : 0);
    n += (e.cards ?? []).filter(c => c?.flip_at !== undefined).length;
    n += (e.acts ?? []).filter(a => cansOf(e.can ?? propName(e.src)).some(c => c.acts?.[a?.do])).length;
    // a "yt" page changes what it shows by itself: it scrolls down to the comments, the comment is typed, it is sent (the box
    // empties, the row lands) and each comment of others comes in on its "at" (long koszt AI ch10_komentarze: 17.5 s, counted 0)
    if (e.k === 'yt') n += [e.scroll_at, e.t !== undefined ? e.type_at : undefined, e.send_at, ...(e.msgs ?? []).map(g => g?.at)].filter(Number.isFinite).length;
  }
  return n;
}
export function stateProblems(sp) {
  if (!measuredFill(sp) || !(sp.dur >= STATE_EVERY)) return [];  // the long's drawn scenes too (Kamil 2026-12-06: short logics that fit the long)
  const need = Math.floor(sp.dur / STATE_EVERY), have = stateEvents(sp);
  return have < need ? [`${sp.id}: ${sp.dur.toFixed(1)} s of drawing with ${have} state change(s), need ${need} (one per ${STATE_EVERY} s): change a piece on the word ("set", a field, a flip, a prop's own act, a verb, an unveil) instead of adding pieces (ref lesson R42)`] : [];
}

// cuts = [{i, t, s, frac}]: a line of words partly inside the visible area (the frame, or the board of a side scene) at a
// moment the camera rests, measured in the page. A word half cut by the edge for a still moment reads as a mistake (stills
// 2026-11-08: "ój kod pisze AI" in s01, "zamiast nadpis" at the board edge in s16); while the camera moves it is a pan.
// While the camera moves a cut is a pan, unless the same line stays cut for CUT_HOLD_S in a row (a slow zoom that holds a
// card past the frame edge: short "bramka" 2026-12-05 "AI pisze program", NOTES_LOG 113).
export const CUT_MIN = 0.02, CUT_MAX = 0.97, CUT_BOX_MAX = 0.995, CUT_HOLD_S = 0.5, CUT_STEP_S = 0.1;  // a card's box: its border shows a cut of a few px
export function cutProblems(sp, cuts) {
  const out = [], seen = new Set(), runs = new Map();
  const ok = c => { const [a0, a1] = window_(sp.els[c.i], sp.dur); return !(c.t < a0 + 0.35 || c.t > a1 || c.frac <= CUT_MIN || (c.frac >= (c.box ? CUT_BOX_MAX : CUT_MAX) && !(!c.box && c.px > CLIP_PX))); };
  const held = new Set();  // "i|s|t" of moving samples inside a run of at least CUT_HOLD_S
  for (const c of [...cuts].filter(c => ok(c)).sort((a, b) => a.t - b.t)) {
    const key = `${c.i}|${c.s}`, r = runs.get(key);
    if (r && c.t - r.last <= CUT_STEP_S + 1e-6) { r.last = c.t; r.items.push(c); } else runs.set(key, { first: c.t, last: c.t, items: [c] });
    const cur = runs.get(key);
    if (cur.last - cur.first >= CUT_HOLD_S - 1e-6) cur.items.forEach(x => held.add(x));
  }
  for (const c of cuts) {
    if (!ok(c)) continue;  // 0.35 s: its own entrance
    if (c.moving && !held.has(c)) continue;
    const key = `${c.i}|${c.s}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(`${sp.id}: "${String(c.s ?? '').slice(0, 30)}" (${sp.els[c.i].k}) is cut by the edge of the ${sp.layout === 'side' ? 'board' : 'frame'} at ${c.t.toFixed(1)} s (${Math.round(c.frac * 100)} % shows) ${c.moving ? `for ${CUT_HOLD_S} s or more while the camera zooms` : 'while the camera rests'}: frame it whole or leave it out`);
  }
  return out;
}

// the face window as it is drawn on the 2560x1440 frame: 600 px at 72 px from the right, 92 from the bottom (assemble.py),
// plus its 8 px line (measured on the 2026-11-15 long: left edge 1880, top 740; PIP_ZONE keeps 52 px of air around it for
// the layout, a line of words that stops in that air is whole). null when the card shows no window (a 9:16 card, a "side"
// scene, "pip": false: gfx_types.has_pip)
export const pipBox = sp => (sp.canvas === 'v' || sp.layout === 'side' || sp.pip === false ? null : { x: PIP_ZONE.x + 52, y: PIP_ZONE.y + 52 });
// under = [{i, t, s, frac}]: a line of words with frac of it under the face window at a moment the camera rests. The spec
// rule (scene_lib: a piece that "reaches the face corner") only looks at a card without a camera; a camera move or a
// canvas zoom carries words there after the layout was right (2026-11-15 long, s_automaty: "jak kompilator" went under
// the face at 467-471 s once the zoom closed in, found by watching the film).
export const UNDER_MIN = 0.1;  // of the line's box; a rotated stamp's box grazed the window by 5 % with every letter clear (s_mutacje)
export function pipProblems(sp, under) {
  const out = [], seen = new Set();
  for (const u of under) {
    const [a0, a1] = window_(sp.els[u.i], sp.dur);
    if (u.t < a0 + 0.35 || u.t > a1 || u.frac <= UNDER_MIN) continue;  // 0.35 s: its own entrance
    const key = `${u.i}|${u.s}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(`${sp.id}: "${String(u.s ?? '').slice(0, 30)}" (${sp.els[u.i].k}) is under the face window at ${u.t.toFixed(1)} s (${Math.round(u.frac * 100)} % covered) while the camera rests: move it, change the camera or give "pip": false`);
  }
  return out;
}

// hid = [{i, t}]: a piece faded out by the camera (soloKeys) at t. Hidden while it is being read (READ_S from 0.5 s after it
// comes in) = the viewer never reads it (stills 2026-11-08: s02 and s03 stood empty while their lines were said)
export function hiddenWhileRead(sp, hid) {
  const out = [], seen = new Set();
  for (const { i, t } of hid) {
    const [a0, a1] = window_(sp.els[i], sp.dur);
    if (t < a0 + 0.5 || t > Math.min(a1, a0 + 0.5 + READ_S) || seen.has(i)) continue;
    seen.add(i);
    out.push(`${sp.id}: ${sp.els[i]?.id ?? `#${i}`} (${sp.els[i]?.k}) is hidden by the camera at ${t.toFixed(1)} s, while it is being read`);
  }
  return out;
}

// hidden = drawn indexes of pieces the camera hides for the whole card (a 9:16 piece no camera stop shows whole fades out for
// every stop, scene_lib soloKeys): drawn but never seen (s14 "AI", s12 its chat line, 2026-11-08)
export function hiddenProblems(sp, hidden) {
  return hidden.map(i => `${sp.id}: ${sp.els[i]?.id ?? `#${i}`} (${sp.els[i]?.k}) is never on screen: no camera stop shows it whole, so it hides for the whole card`);
}

// a "float" card is the plan's own html beside the speaker, so nothing lays it out for us: each piece is measured as drawn.
// boxes = [{i, w, h}] (frame px, animations cancelled). A piece under MIN_PIECE_PX on its longer side is a speck on a phone
// (2026-11-15 long, f_mucha: the fly the sentence is about was a 24 px icon on a 2560 px frame, found by watching the film).
// Same phone scale as MIN_TEXT_PX: a 9:16 frame shows 0.75 of the px.
export const MIN_PIECE_PX = { h: 64, v: 48 };
// boxes may carry "in" = the second the piece is fully in (its entrance ends): a piece fully in less than READ_MIN_S before
// the card ends flashes and is gone (2026-11-15 long, f_nie_wierzy at 0:32: the "Higher Mind" tag came in 0.2 s before the
// card ended, Kamil: "znika zanim sie pelna animacja graficzka pojawia")
export function floatProblems(sp, boxes) {
  const min = MIN_PIECE_PX[sp.canvas === 'v' ? 'v' : 'h'], out = [];
  for (const b of boxes) {
    if (Math.max(b.w, b.h) < min) out.push(`${sp.id}: piece #${b.i} is ${Math.round(b.w)}x${Math.round(b.h)} px on the frame, at least ${min} on its longer side to be seen on a phone: draw it bigger`);
    if (typeof b.in === 'number' && typeof sp.dur === 'number' && sp.dur - b.in < READ_MIN_S - 1e-6)
      out.push(`${sp.id}: piece #${b.i} is fully in at ${b.in.toFixed(2)} s and the card ends at ${sp.dur} s: on screen ${Math.max(0, sp.dur - b.in).toFixed(2)} s, at least ${READ_MIN_S}: bring it in earlier or make the card longer`);
  }
  return out;
}

// in the page: every piece of a float card in its laid-out place and size, and when its entrance ends ("in", s): the end of
// its earliest finite animation that is not an exit (a name with "out"); none = in from the start
function measureFloat() {
  const pieces = [...document.querySelectorAll('.float > .p')];
  const ins = pieces.map(el => {
    const ends = [el, ...el.querySelectorAll('*')].flatMap(n => n.getAnimations()).map(a => ({ name: String(a.animationName ?? ''), t: a.effect.getComputedTiming() }))
      .filter(a => !/out/.test(a.name) && Number.isFinite(a.t.endTime)).map(a => a.t.endTime / 1000);
    return ends.length ? Math.min(...ends) : 0;
  });
  for (const a of document.getAnimations()) a.cancel();
  return pieces.map((el, i) => {
    const boxes = [el, ...el.querySelectorAll('*')].map(n => n.getBoundingClientRect()).filter(r => r.width > 0 && r.height > 0);
    if (!boxes.length) return null;
    return { i, in: ins[i], w: Math.max(...boxes.map(r => r.right)) - Math.min(...boxes.map(r => r.left)), h: Math.max(...boxes.map(r => r.bottom)) - Math.min(...boxes.map(r => r.top)) };
  }).filter(Boolean);
}

// in the page: the camera sampled every 0.1 s -> [[t, scale]]; every animation but the camera and the solo fades is cancelled
function sampleCamera(dur) {
  const world = document.querySelector('.scene .world');
  // the camera: the world's own animation, sampled every 0.1 s -> [t, scale] (1 = no camera move)
  const camAnims = document.getAnimations().filter(a => a.effect?.target === world), cam = [];
  // a piece the camera cuts hides for that stop (scene_lib soloKeys): those fades stay, every other animation goes
  const soloAnims = document.getAnimations().filter(a => String(a.animationName ?? '').startsWith('solo_'));
  // every other animation is paused, not cancelled: sampleView seeks them next (a cancelled animation leaves
  // document.getAnimations(), so the "grow" verb, typing and growing boxes were never measured; D9 2026-12-05: "ODHACZONYCH"
  // at scale 1.3 ran off the frame with 0 cuts found) and cancels them after
  for (const a of document.getAnimations()) if (!camAnims.includes(a) && !soloAnims.includes(a)) a.pause();
  for (let t = 0; t <= dur + 1e-6; t += 0.1) {
    for (const a of camAnims) { a.pause(); a.currentTime = t * 1000; }
    const tf = getComputedStyle(world).transform;
    cam.push([+t.toFixed(2), tf && tf !== 'none' ? new DOMMatrixReadOnly(tf).a : 1]);
  }
  return cam;
}

// in the page, after sampleCamera: words the frame or board cuts while the camera rests (cuts), pieces a solo stop has faded
// at t (hid), pieces hidden for the whole card (hidden); then the camera and the fades are cancelled too
function sampleView([dur, pip]) {
  const world = document.querySelector('.scene .world');
  const camAnims = document.getAnimations().filter(a => a.effect?.target === world);
  // every other animation of the page too (typing, entrances, growing bars): a box that grows while its text is typed was
  // framed at its first size and ran off the frame (short "bramka" 2026-12-05, NOTES_LOG 113); seeking only the camera
  // measured the pieces as they happened to be when the page loaded
  const restAnims = document.getAnimations().filter(a => a.effect?.target !== world && !String(a.animationName ?? '').startsWith('solo_'));
  const soloAnims = document.getAnimations().filter(a => String(a.animationName ?? '').startsWith('solo_'));
  // words partly inside the visible area while the camera rests (cutProblems): the frame, or a side scene's board
  const sc = document.querySelector('.scene'), vr = sc.getBoundingClientRect(), ins = (getComputedStyle(sc).clipPath.match(/inset\(([^)]*)\)/) || [])[1];
  const [top, right, bottom, left] = ins ? ins.split('round')[0].trim().split(/\s+/).map(parseFloat).concat([0, 0, 0, 0]).slice(0, 4) : [0, 0, 0, 0];
  const vis = { x0: vr.left + (ins ? left : 0), y0: vr.top + (ins ? top : 0), x1: vr.right - (ins ? right : 0), y1: vr.bottom - (ins ? bottom : 0) };
  const lines = [];
  [...world.querySelectorAll(':scope > .p, :scope > svg.ln')].forEach((el, i) => {
    if (el.tagName.toLowerCase() === 'svg') return;
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!n.textContent.trim()) continue;
      const clips = [];  // a box inside the piece that clips its own text (a title with an ellipsis): not the camera's cut
      for (let a = n.parentElement; a && a !== world; a = a.parentElement) if (getComputedStyle(a).overflow !== 'visible') clips.push(a);
      lines.push({ i, n, el, clips });
    }
  });
  // the card itself (its .pi box: border, background) cut by the frame, not only its words: the code card's border ran off
  // the frame while all its words were inside (short "bramka" 2026-12-05, Kamil: "to wychodzi poza ekran", NOTES_LOG 113)
  const boxes = [...world.querySelectorAll(':scope > .p')].map(el => ({ el, i: [...world.querySelectorAll(':scope > .p, :scope > svg.ln')].indexOf(el), pi: el.querySelector(':scope > .pi') }))
    .filter(b => b.pi && /\b(code|term|win|file|form|chat|card|node|chip|panel|steps|flow|fan|stat|table|quiz|timeline)\b/.test(b.el.className));
  const cuts = [], under = [], hid = [], soloEls = soloAnims.map(a => a.effect.target);
  let prev = null;
  for (let t = 0; t <= dur + 1e-6; t += 0.1) {
    for (const a of [...camAnims, ...soloAnims, ...restAnims]) { a.pause(); a.currentTime = t * 1000; }
    soloEls.forEach(el => { const i = [...world.querySelectorAll(':scope > .p, :scope > svg.ln')].indexOf(el); if (i >= 0 && +getComputedStyle(el).opacity < 0.05) hid.push({ i, t: +t.toFixed(2) }); });
    const tf = getComputedStyle(world).transform, rest = prev !== null && tf === prev;
    prev = tf;
    // cuts are taken in motion too (moving: true): a slow "grow" zoom never rests, and it held a code card cut by the frame
    // for seconds (short "bramka" 2026-12-05, Kamil: "wychodzi poza ekran"); cutProblems tells a pan from a held cut
    for (const { el, i, pi } of boxes) {
      if (+getComputedStyle(el).opacity < 0.05 || +getComputedStyle(pi).opacity < 0.05) continue;
      const r = pi.getBoundingClientRect(), rw = r.width, rh = r.height;
      if (rw <= 2 || rh <= 2) continue;
      const w = Math.max(0, Math.min(r.right, vis.x1) - Math.max(r.left, vis.x0)), h = Math.max(0, Math.min(r.bottom, vis.y1) - Math.max(r.top, vis.y0));
      const frac = (w * h) / (rw * rh);
      if (frac > 0.02 && frac < 0.995) cuts.push({ i, t: +t.toFixed(2), s: `[the card's box]`, frac: +frac.toFixed(3), moving: !rest, box: true });
    }
    for (const { i, n, el, clips } of lines) {
      if (+getComputedStyle(el).opacity < 0.05) continue;  // hidden for this stop
      const rg = document.createRange(); rg.selectNodeContents(n);
      const own = clips.map(a => a.getBoundingClientRect());
      for (const q of rg.getClientRects()) {
        const r = { left: Math.max(q.left, ...own.map(o => o.left)), right: Math.min(q.right, ...own.map(o => o.right)),
          top: Math.max(q.top, ...own.map(o => o.top)), bottom: Math.min(q.bottom, ...own.map(o => o.bottom)) };
        const rw = r.right - r.left, rh = r.bottom - r.top;
        if (rw <= 2 || rh <= 2) continue;
        const w = Math.max(0, Math.min(r.right, vis.x1) - Math.max(r.left, vis.x0)), h = Math.max(0, Math.min(r.bottom, vis.y1) - Math.max(r.top, vis.y0));
        const frac = (w * h) / (rw * rh);
        // px: what the frame hides of the line; a cut letter shows even under 3 % of a long line (D9 2026-12-05: half the
        // last "H" of "ODHACZONYCH" off the frame at 98 % shown); 2 = CLIP_PX (this function runs in the page)
        const px = Math.max(rw - w, rh - h);
        if (frac > 0.02 && (frac < 0.97 || px > 2)) cuts.push({ i, t: +t.toFixed(2), s: n.textContent.trim(), frac: +frac.toFixed(3), px: +px.toFixed(1), moving: !rest });
        if (!rest) continue;  // the face window check stays on a resting camera
        if (pip) {  // the part of the line under the face window (it reaches the right and bottom edges of the frame)
          const uw = Math.max(0, Math.min(r.right, vis.x1) - Math.max(r.left, vr.left + pip.x)), uh = Math.max(0, Math.min(r.bottom, vis.y1) - Math.max(r.top, vr.top + pip.y));
          if (uw * uh > 0) under.push({ i, t: +t.toFixed(2), s: n.textContent.trim(), frac: +((uw * uh) / (rw * rh)).toFixed(3) });
        }
      }
    }
  }
  const pieceEls = [...world.querySelectorAll(':scope > .p, :scope > svg.ln')];
  // a piece hidden for the whole card is reported once (hiddenProblems); hiddenWhileRead still checks every other piece
  const hidden = soloAnims.filter(a => a.effect.getKeyframes().every(k => +k.opacity === 0)).map(a => pieceEls.indexOf(a.effect.target)).filter(i => i >= 0);
  for (const a of [...camAnims, ...soloAnims]) a.cancel();
  for (const a of restAnims) a.cancel();  // measurePieces: every piece in its laid-out place, as before
  return { cuts, under, hidden, hid };
}

// in the page, after sampleCamera: each piece's box with what sticks out of it, and one rect per drawn line of words
function measurePieces() {
  const world = document.querySelector('.scene .world');
  const wr = world.getBoundingClientRect();
  const rects = [...world.querySelectorAll(':scope > .p, :scope > svg.ln')].map((el, i) => {
    if (el.tagName.toLowerCase() === 'svg') return null;
    // a big text's written-on words and marker (.bgv .wro / .qch): inline boxes of the font's content area, taller than the
    // big's line-height; the text block holds them (as sceneFit measures)
    const boxes = [el, ...el.querySelectorAll(':not(.tagl):not(.tagl *):not(.bgv .wro):not(.bgv .qch)')].map(n => n.getBoundingClientRect()).filter(r => r.width > 0 && r.height > 0);
    if (!boxes.length) return null;
    const x0 = Math.min(...boxes.map(r => r.left)), y0 = Math.min(...boxes.map(r => r.top));
    const x1 = Math.max(...boxes.map(r => r.right)), y1 = Math.max(...boxes.map(r => r.bottom));
    return { i, x: x0 - wr.left, y: y0 - wr.top, w: x1 - x0, h: y1 - y0 };
  }).filter(Boolean);
  // one rect per drawn line of words, per piece (ranges over its text nodes)
  const texts = [], swaps = new Map(), written = new Map();
  const cellId = cell => { if (!swaps.has(cell)) swaps.set(cell, swaps.size); return swaps.get(cell); };  // one number per swap cell
  [...world.querySelectorAll(':scope > .p, :scope > svg.ln')].forEach((el, i) => {
    if (el.tagName.toLowerCase() === 'svg') return;
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(), node = 0; n; n = walk.nextNode(), node++) {
      if (!n.textContent.trim()) continue;
      const rg = document.createRange(); rg.selectNodeContents(n);
      // a "set" value (scene_lib swap: values stacked in one cell, one after another): its cell and its slot in it
      // a text written on word by word (scene_lib writeOn: one .wro span a word) is one text: its words wrap like one node
      const wro = n.parentElement?.classList.contains('wro') ? n.parentElement.parentElement : null;
      if (wro) { if (!written.has(wro)) written.set(wro, `w${written.size}`); }
      const sv = n.parentElement?.closest('.swv');
      let sw = sv ? cellId(sv.parentElement) : null;
      let swv = sv ? [...sv.parentElement.children].filter(c => c.classList.contains('swv')).indexOf(sv) : null;
      // a flipped fan card (.fcf): its back (.fb, the number) goes before its face shows, so the two are slots of one cell too
      const fc = sv ? null : n.parentElement?.closest('.fcf');
      if (fc) { sw = cellId(fc); swv = n.parentElement.closest('.fb') ? 1 : 0; }
      // a box of the piece that hides overflow and draws no ellipsis cuts the line off mid-word (i8 code card 2026-12-05)
      const own = [];
      for (let a = n.parentElement; a && a !== el.parentElement; a = a.parentElement) { const cs = getComputedStyle(a); if (cs.overflow !== 'visible' && cs.textOverflow !== 'ellipsis') own.push(a.getBoundingClientRect()); }
      for (const r of rg.getClientRects()) {
        if (!(r.width > 2 && r.height > 2)) continue;
        const vis = own.length ? Math.max(0, Math.min(r.right, ...own.map(o => o.right)) - Math.max(r.left, ...own.map(o => o.left))) / r.width : 1;
        texts.push({ i, node: wro ? written.get(wro) : node, sw, swv, x: r.left - wr.left, y: r.top - wr.top, w: r.width, h: r.height, s: n.textContent.trim(), clip: +(1 - vis).toFixed(3) });
      }
    }
  });
  // every drawn line as points along its path (world px): lineThroughWords
  const paths = [];
  [...world.querySelectorAll(':scope > .p, :scope > svg.ln')].forEach((el, i) => {
    if (el.tagName.toLowerCase() !== 'svg') return;
    const path = el.querySelector('path'); if (!path || !path.getTotalLength) return;
    const len = path.getTotalLength(), m = path.getScreenCTM(); if (!m || !len) return;
    const pts = [];
    for (let k = 0; k <= 40; k++) { const p = path.getPointAtLength(len * k / 40).matrixTransform(m); pts.push([p.x - wr.left, p.y - wr.top]); }
    paths.push({ i, pts });
  });
  return { rects, texts, paths };
}

// across screens and inside one (Kamil 2026-12-05, short "zrobione" 0:46, "dwa razy wrzucasz GOTOWE ... powinno po prostu zostać
// i dopisać się pokaż dowód niżej"): a chat that goes on (its first bubble = the bubble the previous screen ended on) is the SAME
// chat on ONE screen, its next bubble added by "at"; redrawn after a cut it moves, comes in again and loses its marks. One prompt
// is one code block: two blocks with the same title one after the other read as a prompt cut in two
const said = g => (typeof g?.t === 'string' ? g.t.trim() : '');
// a pointer at a piece made of items names ONE item; on a fan, a card that gets a label means every card gets one
// (Kamil 2026-12-05, short "bramka" 0:20: "strzałka nie do końca wskazuje to, co trzeba, i drugi tekst powinien wskazywać na
// drugą kartę, brakuje", NOTES_LOG 112): the tag went to the fan's middle and card 2 had no label
const ITEMS = { fan: e => (e.cards ?? []).length, flow: e => (e.steps ?? []).length };
const POINTERS = { tag: ['to'], line: ['from', 'to'], ring: ['on'], stamp: ['on'], check: ['on'] };
export function itemProblems(specs) {
  const out = [];
  for (const sp of specs) {
    if (sp.type !== 'scene') continue;
    const els = sp.els ?? [], byId = Object.fromEntries(els.filter(e => e.id).map(e => [e.id, e]));
    const labelled = {};
    for (const e of els) for (const key of POINTERS[e.k] ?? []) {
      const ref = e[key];
      if (typeof ref !== 'string') continue;
      const [id, n] = ref.split('.'), tgt = byId[id];
      if (!tgt || !ITEMS[tgt.k]) continue;
      if (n === undefined) out.push(`${sp.id}: ${e.k} "${e.id ?? '?'}" points at the whole ${tgt.k} "${id}": name the item it means ("${id}.0" .. "${id}.${ITEMS[tgt.k](tgt) - 1}")`);
      else if (!/^\d+$/.test(n) || +n >= ITEMS[tgt.k](tgt)) out.push(`${sp.id}: ${e.k} "${e.id ?? '?'}" points at "${ref}": ${tgt.k} "${id}" has items "${id}.0" .. "${id}.${ITEMS[tgt.k](tgt) - 1}"`);
      else if (e.k === 'tag' && tgt.k === 'fan') (labelled[id] ??= new Set()).add(+n);
    }
    for (const [id, got] of Object.entries(labelled)) {
      const miss = [...Array(ITEMS.fan(byId[id])).keys()].filter(i => !got.has(i));
      if (miss.length) out.push(`${sp.id}: fan "${id}": card ${miss.join(', ')} has no tag while card ${[...got].join(', ')} has one: label every card or none`);
    }
  }
  return out;
}

export function replayProblems(specs) {
  const bad = [];
  for (let i = 1; i < specs.length; i++) {
    const last = new Set(specs[i - 1].els?.filter(e => e.k === 'chat').map(e => said(e.msgs?.at(-1))).filter(Boolean));
    for (const e of specs[i].els ?? []) {
      if (e.k === 'chat' && last.has(said(e.msgs?.[0])))
        bad.push(`${specs[i].id}: chat "${e.id}" starts with "${said(e.msgs[0])}", the bubble the previous screen ended on: one screen, the same chat gets the next bubble ("msgs" with "at")`);
    }
  }
  for (const sp of specs) {
    const code = (sp.els ?? []).filter(e => e.k === 'code' && e.title);
    for (let a = 1; a < code.length; a++)
      if (code[a].title === code[a - 1].title)
        bad.push(`${sp.id}: code "${code[a - 1].id}" and "${code[a].id}" share the title "${code[a].title}": one prompt = one block`);
  }
  return bad;
}

// N68 (NOTES_LOG 68, Kamil "rysowania z większym przyłożeniem": scenes clean but small, "kamera nie przybliża jednego
// elementu"): a short (>= FOCUS_MIN_SCENES 9:16 scenes) has at least one move onto ONE element: a camera stop "on" one piece
// or zooming >= FOCUS_ZOOM x its first stop, a screenshot push-in ("crop" + "crop_at"), or a big word that grows. Measured
// 2026-12-05: the 3 closest refs have one in every short (distilledai punch-in, marcinkrupinski card to full screen, arjay
// cut-out scaled between cuts); our 7 short work dirs have 0 (all "cam": "grow", the whole drawing).
export const FOCUS_MIN_SCENES = 3, FOCUS_ZOOM = 1.1;
export const focusMove = sp => {
  const cam = Array.isArray(sp.cam) ? sp.cam : [], z0 = cam[0]?.z ?? 1;
  return cam.some((c, i) => i > 0 && ((typeof c.on === 'string' && c.on !== '*') || (Array.isArray(c.on) && c.on.length === 1) || (typeof c.z === 'number' && c.z >= FOCUS_ZOOM * z0)))
    || (sp.els ?? []).some(e => (e.k === 'panel' && Array.isArray(e.crop) && e.crop_at !== undefined) || (e.k === 'big' && e.verb === 'grow'));
};
export function focusProblems(specs) {
  const v = specs.filter(sp => sp.canvas === 'v');
  if (v.length < FOCUS_MIN_SCENES || v.some(focusMove)) return [];
  return [`short: none of ${v.length} scenes moves onto one element (a "cam" stop "on" one piece or zooming >= ${FOCUS_ZOOM}x, a screenshot "crop_at" push-in, a big word that grows): "cam": "grow" frames the whole drawing; the refs zoom to one detail in every short (Kamil N68, NOTES_LOG 68)`];
}

async function main() {
  const [specFile, ...only] = process.argv.slice(2);
  if (!specFile) { console.error('usage: node gfx/scene_check.mjs <specs.json> [id ...]'); process.exit(2); }
  // "extends" (S11) on the whole file first: the scene it goes on from may be filtered out by [id ...]
  const file = JSON.parse(fs.readFileSync(specFile, 'utf8'));
  const specs = resolveProps(resolveExtends(file), path.dirname(path.resolve(specFile))).filter(s => s.type === 'scene' && (!only.length || only.includes(s.id)));
  const floats = file.filter(s => s.type === 'float' && typeof s.html === 'string' && (!only.length || only.includes(s.id)));
  const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
  const hand = [...specs.flatMap(handPlaced), ...specs.flatMap(mouseProblems), ...specs.flatMap(blankBoxProblems), ...specs.flatMap(blankStartProblems), ...itemProblems(specs)];  // before the ids become numbers (resolveAnchors)
  try { await resolveAnchors(specs, opener(browser), esc, icon); } catch (e) { await browser.close(); console.log(`CLASH ${e.message}`); process.exit(1); }
  const bad = [...hand, ...replayProblems(specs), ...(only.length ? [] : focusProblems(specs))], fill = [], motion = specs.flatMap(motionLint), legacy = specs.filter(s => s.motion !== 'tokens').length;
  try {
    for (const sp of specs) {
      const v = sp.canvas === 'v';
      const page = await browser.newPage({ viewport: v ? { width: 1080, height: 1920 } : { width: 2560, height: 1440 } });
      await page.goto(new URL('./template.html', import.meta.url).href);
      if (v) await page.evaluate(() => document.documentElement.classList.add('v'));
      await page.evaluate(h => { document.getElementById('root').innerHTML = h; }, scene(sp, esc, icon));
      await page.evaluate(() => document.fonts.ready);
      // the camera as render.mjs builds it (sceneFit: stops "on" pieces -> one move, the side column fitted into its board)
      await page.evaluate(([fit, kf, safe, solo, zoom, follow, frames]) => { new Function(`return ${fit}`)()(safe, kf, solo, zoom, follow, frames); },
        [sceneFit.toString(), camKeyframes.toString(), sceneSafe(sp), soloKeys.toString(), zoomStops.toString(), colFollow.toString(), frameStops.toString()]);
      // no animation: every piece in its laid-out place (the pieces' keyframes only move them in and out of it)
      const cam = await page.evaluate(sampleCamera, sp.dur);
      const { cuts, under, hidden, hid } = await page.evaluate(sampleView, [sp.dur, pipBox(sp)]);
      const { rects, texts, paths } = await page.evaluate(measurePieces);
      // the measured index runs over the pieces as drawn: kept pieces of "extends" first, a side column sorted (drawnEls)
      const all = { ...sp, els: drawnEls(sp).els };
      bad.push(...clashes(all, rects), ...drawProblems(all, rects, texts), ...stampProblems(all, rects), ...markBeforeText(all, rects));
      (failsOnHoleAndHero(sp) ? bad : fill).push(...holeProblems(all, rects));
      bad.push(...clippedWords(all, texts), ...textOnText(all, texts), ...lineThroughWords(all, paths, texts), ...lonelyPieces(all, rects));
      fill.push(...fillProblems(all, rects, cam, sceneSafe(sp)));
      fill.push(...widthProblems(all, rects, cam));
      bad.push(...emptyProblems(all, rects, cam, sceneSafe(sp)), ...paneFillProblems(all, rects, cam, sceneSafe(sp)));
      bad.push(...hangingProps(sp), ...stiffDrawings(sp), ...lazyMotion(sp), ...stateProblems(sp), ...unwritten(sp));
      (failsOnHoleAndHero(sp) ? bad : fill).push(...heroProblems(all, texts, cam));
      bad.push(...seenProblems(sp), ...bandProblems(all, rects), ...halfFillProblems(all, rects), ...readProblems(all, texts, cam), ...cutProblems(all, cuts), ...pipProblems(all, under), ...hiddenProblems(all, hidden), ...hiddenWhileRead(all, hid.filter(h => !hidden.includes(h.i))));
      await page.close();
    }
    for (const sp of floats) {  // the html as render.mjs puts it on the page
      const v = sp.canvas === 'v';
      const page = await browser.newPage({ viewport: v ? { width: 1080, height: 1920 } : { width: 2560, height: 1440 } });
      await page.goto(new URL('./template.html', import.meta.url).href);
      if (v) await page.evaluate(() => document.documentElement.classList.add('v'));
      await page.evaluate(h => { document.getElementById('root').innerHTML = h; }, `<div class="float">${sp.html}</div>`);
      await page.evaluate(() => document.fonts.ready);
      bad.push(...floatProblems(sp, await page.evaluate(measureFloat)));
      await page.close();
    }
  } finally { await browser.close(); }
  for (const b of bad) console.log(`CLASH ${b}`);
  for (const m of motion) console.log(`MOTION ${m}`);
  for (const f of fill) console.log(`FILL ${f}`);
  console.log(`scene_check: ${specs.length} scenes, ${bad.length} clashes, ${motion.length} motion problems (${legacy} without "motion": "tokens", not linted)`);
  process.exit(bad.length || motion.length ? 1 : 0);
}

if (isMain(import.meta.url)) await main();
