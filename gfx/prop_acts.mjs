// prop "acts" (Kamil 2026-12-05): a prop does something on the spoken word instead of only floating. The reference shorts move
// their objects: a thief walks in, a drone flies over and fires, a window cracks, a phone drops in. One act list per prop:
//   {"do": "enter", "from": "left"|"right"|"top"|"bottom", "at": s}   fades in while it slides ENTER_PX from that side (settles)
//   {"do": "move", "to": [dx, dy], "at": s}                            goes to an offset from its home x/y (walk, fly)
//   {"do": "hop" | "strike" | "roll" | "shake" | "spin", "at": s}      a gesture in place; strike and roll land with a burst
//   {"do": "exit", "to": "left"|"right"|"top"|"bottom", "at": s}       leaves the frame
// Every act has an optional "d" (seconds). The list becomes ONE keyframe track on a wrapper around the idle loop, so the
// acts and the idle float never fight over the same transform; the track is time-absolute (0 = scene start), so seeking works.

// PROP_CAN: what a prop can do with its own parts (Kamil 2026-12-05: "szlaban logicznie by się zamykał ... brakuje kontekstu,
// jak dana grafika powinna się zachowywać, jakie ma możliwości", NOTES_LOG 115). A prop's art marks a moving part with
// class="pp-<part>"; an act {"do": "<affordance>", "at": s} turns that part between two poses on the word. A prop listed
// here must use at least one of its affordances in a scene (checkActs, given the prop's name): a barrier that only hops
// shows nothing of what a barrier does. To give a prop an affordance: draw the part in its rest pose inside <g class="pp-x">
// (prop_art.mjs) and add {part, origin (svg units, the pivot), poses {name: transform}, acts {act: [from pose, to pose, s]}}.
export const PROP_CAN = {
  barrier: { part: 'arm', origin: '82px 196px', poses: { up: 'rotate(-72deg)', down: 'rotate(0deg)' },
    acts: { close: ['up', 'down', 0.55], open: ['down', 'up', 0.55] }, words: 'stop, zatrzymuje, blokuje, nie przepuszcza' },
  // phase C 2026-12-05 (K49, ref lesson R46: refs' objects do what the object does: scissors cut, door opens, shield
  // deflects): every drawn prop does its own thing; act names never reuse a gesture of ACTS (a part act wins the lookup)
  gavel: { part: 'hammer', origin: '344px 104px', poses: { up: 'rotate(24deg)', down: 'rotate(-30deg)' },
    acts: { hit: ['up', 'down', 0.3], raise: ['down', 'up', 0.4] }, words: 'wyrok, decyzja, zakazane, koniec dyskusji' },
  'dice-five': { part: 'die', origin: '215px 200px', poses: { still: 'rotate(0deg)', rolled: 'rotate(360deg)' },
    acts: { throw: ['still', 'rolled', 0.7] }, words: 'losowo, ryzyko, przypadek, zgadywać' },
  'magnifying-glass': { part: 'lens', origin: '168px 168px', poses: { far: 'scale(1)', near: 'scale(1.3)' },
    acts: { focus: ['far', 'near', 0.45], unfocus: ['near', 'far', 0.35] }, words: 'sprawdzić, przyjrzeć się, szukać, pod lupą' },
  'box-open': { part: 'flaps', origin: '200px 150px', poses: { open: 'scale(1, 1)', shut: 'scale(1, 0.12)' },
    acts: { close: ['open', 'shut', 0.45], open: ['shut', 'open', 0.45] }, words: 'zamknąć temat, w środku, pakiet, otworzyć' },
  brain: { part: 'lobes', origin: '200px 200px', poses: { rest: 'scale(1)', lit: 'scale(1.12)' },
    acts: { think: ['rest', 'lit', 0.4], calm: ['lit', 'rest', 0.4] }, words: 'myśleć, pamiętać, przeciążenie, pomysł' },
  broom: { part: 'head', origin: '272px 44px', poses: { rest: 'rotate(0deg)', swept: 'rotate(-30deg)' },
    acts: { sweep: ['rest', 'swept', 0.4], back: ['swept', 'rest', 0.4] }, words: 'posprzątać, usunąć, wyczyścić, pozbyć się' },
  question: { part: 'glyph', origin: '200px 165px', poses: { ask: 'rotate(0deg) scale(1)', got: 'rotate(360deg) scale(1.15)' },
    acts: { answer: ['ask', 'got', 0.6] }, words: 'pytanie, okazuje się, odpowiedź' },
  'shield-check': { part: 'face', origin: '200px 200px', poses: { rest: 'scale(1)', braced: 'scale(1.12) translateY(-10px)' },
    acts: { block: ['rest', 'braced', 0.25], relax: ['braced', 'rest', 0.4] }, words: 'chroni, bezpieczne, odporne, blokuje atak' },
  report: { part: 'ticks', origin: '140px 178px', poses: { empty: 'scaleX(0)', ticked: 'scaleX(1)' },
    acts: { tick: ['empty', 'ticked', 0.5] }, words: 'sprawdzone, raport, zatwierdzone, audyt' },
};
export const propName = src => (typeof src === 'string' ? (/([\w-]+)\.svg$/.exec(src) || [])[1] : undefined);
// a prop's moving parts: a PROP_CAN name (a drawing of the library) or the prop's own "can" (a drawing made for one short:
// Kamil 2026-12-05 "zrob zeby te obrazki realnie sie animowaly a nie tylko podskakiwaly", "waga powinna wazyc"), one
// {part, origin, poses, acts, words?} or a list of them (a scale: the beam tips, then the pans)
export const cansOf = prop => (typeof prop === 'string' ? (PROP_CAN[prop] ? [PROP_CAN[prop]] : [])
  : Array.isArray(prop) ? prop.filter(c => c && typeof c === 'object') : prop && typeof prop === 'object' ? [prop] : []);
const affordance = (prop, a) => cansOf(prop).find(c => c.acts?.[a?.do]);
const canActs = cans => cans.flatMap(c => Object.keys(c.acts ?? {}));

// an entrance or exit moves ENTER_PX and fades, it never crosses the frame edge: from 1300 px outside, the piece was cut by the
// edge while it slid (orch frame check 05-short-ai-zgaduje 2026-12-05 'inna firm|' at the right edge, reopened twice) and the
// card's half stayed empty paper for its first ~0.4 s (every piece still outside); a short slide + fade is the refs' entrance
export const ENTER_PX = 180;
const SIDES = { left: [-ENTER_PX, 0], right: [ENTER_PX, 0], top: [0, -ENTER_PX], bottom: [0, ENTER_PX] };
export const DUR = { enter: 0.6, move: 0.6, hop: 0.45, strike: 0.5, roll: 0.9, shake: 0.4, spin: 0.6, exit: 0.5 };
export const ACTS = Object.keys(DUR);
const OUT = 'cubic-bezier(.2,.9,.3,1.15)', INOUT = 'cubic-bezier(.65,0,.35,1)', IN = 'cubic-bezier(.5,0,.9,.4)', LIN = 'linear';

const f2 = v => (Math.round(v * 100) / 100).toFixed(2);
const num = v => typeof v === 'number' && Number.isFinite(v);

// problems with an act list (empty = fine); n = piece name for the message
export function checkActs(acts, n, dur, prop) {
  const cans = cansOf(prop), can = cans[0], label = typeof prop === 'string' ? `prop "${prop}"` : 'this drawing';
  const offer = `${label} can ${canActs(cans).join(' / ')} (its ${cans.map(c => c.part).join(', ')}); use it on the word${can?.words ? ` (${can.words})` : ''}, not only a gesture`;
  if (acts === undefined) return can ? [`${n}: ${offer}`] : [];
  if (!Array.isArray(acts) || !acts.length) return [`${n}: "acts" = a list of {"do", "at"}`];
  const bad = [];
  let end = -1;
  const partEnd = {};
  for (const [i, a] of acts.entries()) {
    const m = `${n} act ${i + 1}`;
    if (i > 0 && acts[i - 1]?.do === 'exit') { bad.push(`${m}: nothing after "exit" (the prop is off the frame)`); break; }
    const own = affordance(prop, a);
    if (own) {  // a part act: the prop stays where it is, only its part turns; one at a time per part (partTrack)
      if (!num(a.at) || a.at < 0 || (num(dur) && a.at >= dur)) bad.push(`${m}: "at" = seconds 0..dur`);
      if (a.d !== undefined && !(num(a.d) && a.d > 0.05 && a.d < 5)) bad.push(`${m}: "d" = seconds 0.05..5`);
      const prev = partEnd[own.part] ?? -1;
      if (num(a.at) && a.at < prev - 1e-6) bad.push(`${m}: starts before the previous ${own.part} act ends (${f2(prev)} s)`);
      if (num(a.at)) partEnd[own.part] = a.at + (a.d ?? own.acts[a.do][2]);
      continue;
    }
    if (!ACTS.includes(a?.do)) { bad.push(`${m}: "do" = ${[...ACTS, ...canActs(cans)].join(', ')}`); continue; }
    if (!num(a.at) || a.at < 0 || (num(dur) && a.at >= dur)) bad.push(`${m}: "at" = seconds 0..dur`);
    if (a.d !== undefined && !(num(a.d) && a.d > 0.05 && a.d < 5)) bad.push(`${m}: "d" = seconds 0.05..5`);
    if (['enter', 'exit'].includes(a.do) && !SIDES[a.do === 'enter' ? a.from : a.to]) bad.push(`${m}: "${a.do === 'enter' ? 'from' : 'to'}" = left, right, top or bottom`);
    if (a.do === 'move' && !(Array.isArray(a.to) && a.to.length === 2 && a.to.every(num))) bad.push(`${m}: "to" = [dx, dy] px from the prop's x/y`);
    if (a.do === 'enter' && i > 0) bad.push(`${m}: "enter" only as the first act`);
    if (num(a.at) && a.at < end - 1e-6) bad.push(`${m}: starts before the previous act ends (${f2(end)} s)`);
    if (num(a.at)) end = a.at + (a.d ?? DUR[a.do]);
  }
  if (can && !acts.some(a => affordance(prop, a))) bad.push(`${n}: ${offer}`);
  const first = acts[0], seen = first?.do === 'enter' && num(first.at) ? first.at + (first.d ?? DUR.enter) : 0;
  for (const c of cans) for (const [k, from, px] of hangs(c)) {
    const a = acts.find(x => x?.do === k);
    if (a && num(a.at) && a.at - seen > HANG_S + 1e-6)
      bad.push(`${n}: its ${c.part} waits ${f2(a.at - seen)} s in pose "${from}", seen, ${px} px up in the air with nothing under it, then falls on "${k}": a thing rests on something or is not there yet; hide it in that pose (scale(0)) or bring it up with an act first`);
  }
  return bad;
}

// D4 2026-12-05 (frames, 26.4 s): the agreement note slid 260 units down a 320-unit drawing and lay on the captions. The
// camera frames a drawing by its own box, not by where a part goes, so in a seen pose the part's pivot ("origin" moved by
// the pose's translate) stays in the drawing's viewBox or at most LEAVE of its width / height outside it; a pencil moving
// down its own list stays in. A part that leaves for good hides on the way (scale(0)), like a falling block
export const LEAVE = 0.2;
const hidden = tf => /scale[XY]?\(\s*0(\.0+)?\s*[,)]/.test(tf);
function leaves(tf, origin, svg) {
  const vb = typeof svg === 'string' && svg.match(/viewBox="\s*(-?[\d.]+)[\s,]+(-?[\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)\s*"/);
  const o = typeof origin === 'string' && origin.match(/^(-?[\d.]+)px (-?[\d.]+)px$/);
  if (!vb || !o || typeof tf !== 'string' || hidden(tf)) return null;
  const [x0, y0, w, h] = vb.slice(1).map(Number);
  let x = +o[1], y = +o[2];
  for (const [, f, a, b] of tf.matchAll(/translate(X|Y)?\(\s*(-?[\d.]+)px(?:\s*,\s*(-?[\d.]+)px)?\s*\)/g)) {
    if (f === 'X') x += +a; else if (f === 'Y') y += +a; else { x += +a; y += +(b ?? 0); }
  }
  const out = Math.max((x0 - x) / w, (x - x0 - w) / w, (y0 - y) / h, (y - y0 - h) / h);
  return out > LEAVE ? out : null;
}

// Kamil 2026-12-14 (13:07 of the koszt AI long, NOTES_LOG 204): "te boksy na prawo sa zawieszone w powietrzu ... nie ma
// fizyki": two binders waited 10 s in the air above the stack, seen, then dropped. A part that falls into its drawn place
// (a pose moved up by HANG_PX or more -> a pose that much lower) does not wait, seen, in a pose nothing brought it to: it
// starts hidden (scale(0)) or another act carries it up first. A part drawn hanging (its pose has no translate) is held
// by what the drawing shows (a pin, a hook)
export const HANG_PX = 60, HANG_S = 0.6;  // a hand lets go within HANG_S of the drawing coming in: that is a throw, not a wait
const shiftY = tf => [...String(tf).matchAll(/translate(X|Y)?\(\s*(-?[\d.]+)px(?:\s*,\s*(-?[\d.]+)px)?\s*\)/g)]
  .reduce((y, [, f, a, b]) => y + (f === 'Y' ? +a : f === 'X' ? 0 : +(b ?? 0)), 0);
export function hangs(c) {
  const poses = c?.poses ?? {}, acts = Object.entries(c?.acts ?? {}).filter(([, v]) => Array.isArray(v));
  const reached = new Set(acts.map(([, v]) => v[1]));
  return acts.filter(([, [from, to]]) => typeof poses[from] === 'string' && typeof poses[to] === 'string' && !reached.has(from)
    && !hidden(poses[from]) && shiftY(poses[from]) <= -HANG_PX && shiftY(poses[to]) - shiftY(poses[from]) >= HANG_PX)
    .map(([k, [from]]) => [k, from, -shiftY(poses[from])]);
}

// a prop's own "can" as written in a spec (problems; empty = fine): the part must be drawn in the art (class="pp-<part>"),
// every act names two of its poses, no seen pose carries the part out of its drawing (LEAVE)
export function checkCan(can, svg, n) {
  if (can === undefined) return [];
  const list = Array.isArray(can) ? can : [can], bad = [];
  if (!list.length) return [`${n}: "can" = {part, origin, poses, acts} or a list of them`];
  for (const [i, c] of list.entries()) {
    const m = `${n} can ${i + 1}`;
    if (!(c && typeof c === 'object')) { bad.push(`${m}: {part, origin, poses, acts}`); continue; }
    if (!(typeof c.part === 'string' && /^[\w-]+$/.test(c.part))) { bad.push(`${m}: "part" = the name in class="pp-<part>"`); continue; }
    if (typeof svg === 'string' && !svg.includes(`pp-${c.part}`)) bad.push(`${m}: the drawing has no <g class="pp-${c.part}"> to move`);
    if (!(typeof c.origin === 'string' && /^-?[\d.]+px -?[\d.]+px$/.test(c.origin))) bad.push(`${m}: "origin" = "<x>px <y>px", the pivot in svg units`);
    const poses = c.poses && typeof c.poses === 'object' ? c.poses : {};
    if (Object.keys(poses).length < 2) bad.push(`${m}: "poses" = at least two {name: CSS transform}`);
    for (const [k, tf] of Object.entries(poses)) {
      const far = leaves(tf, c.origin, svg);
      if (far !== null) bad.push(`${m}: pose "${k}" (${tf}) carries the part's pivot ${Math.round(far * 100)} % of the drawing outside it (at most ${LEAVE * 100} %): the camera frames the drawing, so the part lands on the captions or another piece; move it less or hide it on the way (scale(0))`);
    }
    const acts = c.acts && typeof c.acts === 'object' ? Object.entries(c.acts) : [];
    if (!acts.length) bad.push(`${m}: "acts" = {name: [from pose, to pose, seconds]}`);
    for (const [k, v] of acts) {
      if (ACTS.includes(k)) bad.push(`${m}: act "${k}" is a gesture name; name what the part does (tip, swing, light...)`);
      if (!(Array.isArray(v) && v.length === 3 && poses[v[0]] !== undefined && poses[v[1]] !== undefined && num(v[2]) && v[2] > 0.05))
        bad.push(`${m}: act "${k}" = [from pose, to pose, seconds] with poses of "poses"`);
    }
  }
  return bad;
}

// Kamil 2026-12-05 "zrob zeby te obrazki realnie sie animowaly a nie tylko podskakiwaly" / "waga powinna wazyc a nie
// podskakiwac": in a scene a drawing made for this film (inline "svg", no library "src") moves a part of itself on its word
// (its "can"); a hop, shake or slide of the whole picture is not the thing doing what it does. Shorts (9:16) since
// 2026-12-05, the long (16:9) since 2026-12-06 (Kamil: longs "rysowane od zera" at the shorts' quality)
export function stiffDrawings(sp) {
  return (sp.els ?? []).filter(e => e?.k === 'prop' && e.src === undefined && typeof e.svg === 'string'
    && !(e.acts ?? []).some(a => affordance(e.can, a)))
    .map(e => `${sp.id}: drawing ${e.id ?? '?'} only ${[...new Set((e.acts ?? []).map(a => a.do))].join(' / ') || 'hangs'}: draw its moving part `
      + `(<g class="pp-<part>">), give it "can" {part, origin, poses, acts} and turn the part on its word (a scale tips, a door opens, a tag swings)`);
}

// Kamil 2026-12-06 "te pulsowanie elementow to pojscie na latwizne mialy byc pilnowane elementy wdl ich natury - MUSI BYC
// BRAMKA": no piece pulses and no picture hops, shakes or spins as a whole to fill a still moment; a drawing moves its own
// part on its word, a text changes ("set"), writes itself on or comes in. Every scene of every new film (old work dirs fail
// when checked again: new films only)
export const LAZY = ['hop', 'shake', 'spin'];
export function lazyMotion(sp) {
  const out = [];
  for (const e of sp.els ?? []) {
    const id = `${sp.id}: ${e?.k ?? '?'} ${e?.id ?? '?'}`;
    if (Array.isArray(e?.pulse_at) ? e.pulse_at.length : e?.pulse_at !== undefined)
      out.push(`${id} pulses (pulse_at): a pulse is the lazy way; let it do what it does on its word (its own part, a "set", a mark, a row) or leave the moment to another piece that changes`);
    const lazy = [...new Set((e?.acts ?? []).map(a => a?.do).filter(d => LAZY.includes(d)))];
    if (lazy.length) out.push(`${id} ${lazy.join(' / ')}s as a whole picture: move the part that moves by its nature (a scale tips, a door opens, a lamp lights) instead`);
  }
  return out;
}

// Kamil 2026-12-05 "co do ikon ty ich nie animowales ich ruch tylko po prostu one sobie wiszą zawieszone" (readiness K49):
// in a scene every prop, drawn or an icon, does something on its word: at least one act (a gesture of ACTS or its own
// PROP_CAN act); an "idle" float alone is hanging. Shorts since 2026-12-05, the long since 2026-12-06 (Kamil 2026-12-06:
// longs drawn at the shorts' quality); an old long's work dir fails this when it is checked again (new films only)
export function hangingProps(sp) {
  return (sp.els ?? []).filter(e => e?.k === 'prop' && !(Array.isArray(e.acts) && e.acts.length))
    .map(e => `${sp.id}: prop ${e.id ?? e.src} only hangs there (no "acts"): give it an act on its word (enter, hop, strike or its own: ${Object.keys(PROP_CAN[propName(e.src)]?.acts ?? {}).join(' / ') || 'icons use the gestures'})`);
}

// the part acts of a prop -> CSS for its part inside the piece (sel = a selector unique to the piece), '' when none. Before the
// first act the part holds that act's first pose (a barrier comes in open and closes on the word).
export function partTrack(acts, prop, sel, name) {
  const out = cansOf(prop).map((can, k) => {
    const own = (acts ?? []).filter(a => can.acts?.[a?.do]).sort((a, b) => a.at - b.at);
    if (!own.length) return '';
    const pts = [];
    for (const a of own) {
      const [from, to, d0] = can.acts[a.do], d = a.d ?? d0;
      pts.push([a.at, can.poses[from], OUT], [a.at + d, can.poses[to], LIN]);
    }
    const span = Math.max(pts.at(-1)[0], 0.01), kn = k ? `${name}_${k}` : name;
    const frames = [[0, pts[0][1], LIN], ...pts].map(([t, tf, e]) => `${(t / span * 100).toFixed(3)}%{transform:${tf};animation-timing-function:${e}}`).join('');
    return `@keyframes ${kn}{${frames}}${sel} .pp-${can.part}{transform-box:view-box;transform-origin:${can.origin};animation:${kn} ${f2(span)}s linear 0s both}`;
  }).join('');
  return out ? `${out}${sel} svg{overflow:visible}` : '';
}

// act list -> { css, style, bursts }: css = one @keyframes, style = the wrapper's animation, bursts = [seconds] of impacts
export function actsTrack(acts, name) {
  let p = { x: 0, y: 0, r: 0, s: 1, sy: 1, o: 1 };
  const pts = [];
  const key = (t, q, ease) => { pts.push([t, { ...q }, ease]); p = { ...q }; };
  const bursts = [];
  acts = acts.filter(a => ACTS.includes(a.do));  // part acts (PROP_CAN) are drawn by partTrack
  if (acts[0]?.do === 'enter') { const [x, y] = SIDES[acts[0].from]; p = { ...p, x, y, o: 0 }; }
  key(0, p, LIN);
  for (const a of acts) {
    const t = a.at, d = a.d ?? DUR[a.do], home = { ...p };
    key(t, p, a.do === 'shake' ? LIN : a.do === 'exit' ? IN : a.do === 'enter' ? OUT : INOUT);
    if (a.do === 'enter') key(t + d, { ...p, x: 0, y: 0, o: 1 }, LIN);
    else if (a.do === 'exit') key(t + d, { ...p, x: p.x + SIDES[a.to][0], y: p.y + SIDES[a.to][1], o: 0 }, LIN);
    else if (a.do === 'move') key(t + d, { ...p, x: a.to[0], y: a.to[1] }, LIN);
    else if (a.do === 'hop') {
      key(t + d * 0.15, { ...home, sy: 0.86 }, 'ease-out');           // crouch
      key(t + d * 0.5, { ...home, y: home.y - 90, sy: 1.08 }, 'ease-in');
      key(t + d * 0.85, { ...home, sy: 0.9 }, 'ease-out');            // land
      key(t + d, home, LIN);
    } else if (a.do === 'strike') {
      // no wind-up: 0 of 13 measured ref acts anticipate (ref lesson R49, phase A 2026-12-05); the hit lands on the word
      key(t + d * 0.2, { ...home, r: home.r + 16, y: home.y + 10 }, 'ease-out');  // hit
      bursts.push(t + d * 0.2);
      key(t + d, home, LIN);
    } else if (a.do === 'roll') {
      key(t + d * 0.45, { ...home, y: home.y - 160, r: home.r + 400 }, 'ease-in');
      key(t + d * 0.8, { ...home, r: home.r + 700, sy: 0.88 }, 'ease-out');
      bursts.push(t + d * 0.8);
      key(t + d, { ...home, r: home.r + 720 }, LIN);
    } else if (a.do === 'shake') {
      for (let i = 1; i <= 6; i++) key(t + (d * i) / 7, { ...home, x: home.x + (i % 2 ? 14 : -14), r: home.r + (i % 2 ? 3 : -3) }, LIN);
      key(t + d, home, LIN);
    } else if (a.do === 'spin') key(t + d, { ...home, r: home.r + 360 }, LIN);
  }
  const span = Math.max(...pts.map(q => q[0]), 0.01);
  const tf = q => `translate(${Math.round(q.x)}px,${Math.round(q.y)}px) rotate(${Math.round(q.r)}deg) scale(${q.s},${q.sy})`;
  const frames = pts.map(([t, q, e]) => `${(t / span * 100).toFixed(3)}%{transform:${tf(q)};opacity:${q.o};animation-timing-function:${e}}`).join('');
  return { css: `@keyframes ${name}{${frames}}`, style: `animation:${name} ${f2(span)}s linear 0s both`, bursts };
}
