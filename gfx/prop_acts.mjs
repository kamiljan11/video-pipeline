// prop "acts" (Kamil 2026-12-05): a prop does something on the spoken word instead of only floating. The reference shorts move
// their objects: a thief walks in, a drone flies over and fires, a window cracks, a phone drops in. One act list per prop:
//   {"do": "enter", "from": "left"|"right"|"top"|"bottom", "at": s}   slides in from off the frame (overshoots, settles)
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
const affordance = (prop, a) => PROP_CAN[prop]?.acts[a?.do];

const SIDES = { left: [-1300, 0], right: [1300, 0], top: [0, -1500], bottom: [0, 1500] };
export const DUR = { enter: 0.6, move: 0.6, hop: 0.45, strike: 0.5, roll: 0.9, shake: 0.4, spin: 0.6, exit: 0.5 };
export const ACTS = Object.keys(DUR);
const OUT = 'cubic-bezier(.2,.9,.3,1.15)', INOUT = 'cubic-bezier(.65,0,.35,1)', IN = 'cubic-bezier(.5,0,.9,.4)', LIN = 'linear';

const f2 = v => (Math.round(v * 100) / 100).toFixed(2);
const num = v => typeof v === 'number' && Number.isFinite(v);

// problems with an act list (empty = fine); n = piece name for the message
export function checkActs(acts, n, dur, prop) {
  const can = PROP_CAN[prop];
  if (acts === undefined) return can ? [`${n}: prop "${prop}" can ${Object.keys(can.acts).join(' / ')} (its ${can.part}); use it on the word (${can.words}), not only a gesture`] : [];
  if (!Array.isArray(acts) || !acts.length) return [`${n}: "acts" = a list of {"do", "at"}`];
  const bad = [];
  let end = -1, partEnd = -1;
  for (const [i, a] of acts.entries()) {
    const m = `${n} act ${i + 1}`;
    if (i > 0 && acts[i - 1]?.do === 'exit') { bad.push(`${m}: nothing after "exit" (the prop is off the frame)`); break; }
    if (affordance(prop, a)) {  // a part act: the prop stays where it is, only its part turns; one at a time (partTrack)
      if (!num(a.at) || a.at < 0 || (num(dur) && a.at >= dur)) bad.push(`${m}: "at" = seconds 0..dur`);
      if (a.d !== undefined && !(num(a.d) && a.d > 0.05 && a.d < 5)) bad.push(`${m}: "d" = seconds 0.05..5`);
      if (num(a.at) && a.at < partEnd - 1e-6) bad.push(`${m}: starts before the previous ${can.part} act ends (${f2(partEnd)} s)`);
      if (num(a.at)) partEnd = a.at + (a.d ?? can.acts[a.do][2]);
      continue;
    }
    if (!ACTS.includes(a?.do)) { bad.push(`${m}: "do" = ${[...ACTS, ...Object.keys(can?.acts ?? {})].join(', ')}`); continue; }
    if (!num(a.at) || a.at < 0 || (num(dur) && a.at >= dur)) bad.push(`${m}: "at" = seconds 0..dur`);
    if (a.d !== undefined && !(num(a.d) && a.d > 0.05 && a.d < 5)) bad.push(`${m}: "d" = seconds 0.05..5`);
    if (['enter', 'exit'].includes(a.do) && !SIDES[a.do === 'enter' ? a.from : a.to]) bad.push(`${m}: "${a.do === 'enter' ? 'from' : 'to'}" = left, right, top or bottom`);
    if (a.do === 'move' && !(Array.isArray(a.to) && a.to.length === 2 && a.to.every(num))) bad.push(`${m}: "to" = [dx, dy] px from the prop's x/y`);
    if (a.do === 'enter' && i > 0) bad.push(`${m}: "enter" only as the first act`);
    if (num(a.at) && a.at < end - 1e-6) bad.push(`${m}: starts before the previous act ends (${f2(end)} s)`);
    if (num(a.at)) end = a.at + (a.d ?? DUR[a.do]);
  }
  if (can && !acts.some(a => affordance(prop, a))) bad.push(`${n}: prop "${prop}" can ${Object.keys(can.acts).join(' / ')} (its ${can.part}); use it on the word (${can.words}), not only a gesture`);
  return bad;
}

// Kamil 2026-12-05 "co do ikon ty ich nie animowales ich ruch tylko po prostu one sobie wiszą zawieszone" (readiness K49):
// in a 9:16 scene (the shorts loop) every prop, drawn or an icon, does something on its word: at least one act (a gesture
// of ACTS or its own PROP_CAN act); an "idle" float alone is hanging. The long keeps its old props (scene_check only, "v").
export function hangingProps(sp) {
  if (sp?.canvas !== 'v') return [];
  return (sp.els ?? []).filter(e => e?.k === 'prop' && !(Array.isArray(e.acts) && e.acts.length))
    .map(e => `${sp.id}: prop ${e.id ?? e.src} only hangs there (no "acts"): give it an act on its word (enter, hop, strike or its own: ${Object.keys(PROP_CAN[propName(e.src)]?.acts ?? {}).join(' / ') || 'icons use the gestures'})`);
}

// the part acts of a prop -> CSS for its part inside the piece (sel = a selector unique to the piece), '' when none. Before the
// first act the part holds that act's first pose (a barrier comes in open and closes on the word).
export function partTrack(acts, prop, sel, name) {
  const can = PROP_CAN[prop], own = (acts ?? []).filter(a => affordance(prop, a)).sort((a, b) => a.at - b.at);
  if (!can || !own.length) return '';
  const pts = [];
  for (const a of own) {
    const [from, to, d0] = can.acts[a.do], d = a.d ?? d0;
    pts.push([a.at, can.poses[from], OUT], [a.at + d, can.poses[to], LIN]);
  }
  const span = Math.max(pts.at(-1)[0], 0.01);
  const frames = [[0, pts[0][1], LIN], ...pts].map(([t, tf, e]) => `${(t / span * 100).toFixed(3)}%{transform:${tf};animation-timing-function:${e}}`).join('');
  return `@keyframes ${name}{${frames}}${sel} .pp-${can.part}{transform-box:view-box;transform-origin:${can.origin};animation:${name} ${f2(span)}s linear 0s both}${sel} svg{overflow:visible}`;
}

// act list -> { css, style, bursts }: css = one @keyframes, style = the wrapper's animation, bursts = [seconds] of impacts
export function actsTrack(acts, name) {
  let p = { x: 0, y: 0, r: 0, s: 1, sy: 1 };
  const pts = [];
  const key = (t, q, ease) => { pts.push([t, { ...q }, ease]); p = { ...q }; };
  const bursts = [];
  acts = acts.filter(a => ACTS.includes(a.do));  // part acts (PROP_CAN) are drawn by partTrack
  if (acts[0]?.do === 'enter') { const [x, y] = SIDES[acts[0].from]; p = { ...p, x, y }; }
  key(0, p, LIN);
  for (const a of acts) {
    const t = a.at, d = a.d ?? DUR[a.do], home = { ...p };
    key(t, p, a.do === 'shake' ? LIN : a.do === 'exit' ? IN : a.do === 'enter' ? OUT : INOUT);
    if (a.do === 'enter') key(t + d, { ...p, x: 0, y: 0 }, LIN);
    else if (a.do === 'exit') key(t + d, { ...p, x: SIDES[a.to][0], y: SIDES[a.to][1] }, LIN);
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
  const frames = pts.map(([t, q, e]) => `${(t / span * 100).toFixed(3)}%{transform:${tf(q)};animation-timing-function:${e}}`).join('');
  return { css: `@keyframes ${name}{${frames}}`, style: `animation:${name} ${f2(span)}s linear 0s both`, bursts };
}
