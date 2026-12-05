// prop "acts" (Kamil 2026-12-05): a prop does something on the spoken word instead of only floating. The reference shorts move
// their objects: a thief walks in, a drone flies over and fires, a window cracks, a phone drops in. One act list per prop:
//   {"do": "enter", "from": "left"|"right"|"top"|"bottom", "at": s}   slides in from off the frame (overshoots, settles)
//   {"do": "move", "to": [dx, dy], "at": s}                            goes to an offset from its home x/y (walk, fly)
//   {"do": "hop" | "strike" | "roll" | "shake" | "spin", "at": s}      a gesture in place; strike and roll land with a burst
//   {"do": "exit", "to": "left"|"right"|"top"|"bottom", "at": s}       leaves the frame
// Every act has an optional "d" (seconds). The list becomes ONE keyframe track on a wrapper around the idle loop, so the
// acts and the idle float never fight over the same transform; the track is time-absolute (0 = scene start), so seeking works.

const SIDES = { left: [-1300, 0], right: [1300, 0], top: [0, -1500], bottom: [0, 1500] };
export const DUR = { enter: 0.6, move: 0.6, hop: 0.45, strike: 0.5, roll: 0.9, shake: 0.4, spin: 0.6, exit: 0.5 };
export const ACTS = Object.keys(DUR);
const OUT = 'cubic-bezier(.2,.9,.3,1.15)', INOUT = 'cubic-bezier(.65,0,.35,1)', IN = 'cubic-bezier(.5,0,.9,.4)', LIN = 'linear';

const f2 = v => (Math.round(v * 100) / 100).toFixed(2);
const num = v => typeof v === 'number' && Number.isFinite(v);

// problems with an act list (empty = fine); n = piece name for the message
export function checkActs(acts, n, dur) {
  if (acts === undefined) return [];
  if (!Array.isArray(acts) || !acts.length) return [`${n}: "acts" = a list of {"do", "at"}`];
  const bad = [];
  let end = -1;
  for (const [i, a] of acts.entries()) {
    const m = `${n} act ${i + 1}`;
    if (i > 0 && acts[i - 1]?.do === 'exit') { bad.push(`${m}: nothing after "exit" (the prop is off the frame)`); break; }
    if (!ACTS.includes(a?.do)) { bad.push(`${m}: "do" = ${ACTS.join(', ')}`); continue; }
    if (!num(a.at) || a.at < 0 || (num(dur) && a.at >= dur)) bad.push(`${m}: "at" = seconds 0..dur`);
    if (a.d !== undefined && !(num(a.d) && a.d > 0.05 && a.d < 5)) bad.push(`${m}: "d" = seconds 0.05..5`);
    if (['enter', 'exit'].includes(a.do) && !SIDES[a.do === 'enter' ? a.from : a.to]) bad.push(`${m}: "${a.do === 'enter' ? 'from' : 'to'}" = left, right, top or bottom`);
    if (a.do === 'move' && !(Array.isArray(a.to) && a.to.length === 2 && a.to.every(num))) bad.push(`${m}: "to" = [dx, dy] px from the prop's x/y`);
    if (a.do === 'enter' && i > 0) bad.push(`${m}: "enter" only as the first act`);
    if (num(a.at) && a.at < end - 1e-6) bad.push(`${m}: starts before the previous act ends (${f2(end)} s)`);
    if (num(a.at)) end = a.at + (a.d ?? DUR[a.do]);
  }
  return bad;
}

// act list -> { css, style, bursts }: css = one @keyframes, style = the wrapper's animation, bursts = [seconds] of impacts
export function actsTrack(acts, name) {
  let p = { x: 0, y: 0, r: 0, s: 1, sy: 1 };
  const pts = [];
  const key = (t, q, ease) => { pts.push([t, { ...q }, ease]); p = { ...q }; };
  const bursts = [];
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
      key(t + d * 0.55, { ...home, r: home.r - 38 }, IN);             // wind up
      key(t + d * 0.7, { ...home, r: home.r + 16, y: home.y + 10 }, 'ease-out');  // hit
      bursts.push(t + d * 0.7);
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
