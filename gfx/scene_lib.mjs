// "scene" card: a full-screen explainer drawn as a dark canvas of small app pieces (windows, files, a terminal, chips, chat,
// lines between them) that come in one by one while they are named, with an optional camera that pans and zooms between
// them. The face sits in the PiP circle bottom right (gfx_types.PIP), so the canvas keeps that corner free.
// Every piece animates with CSS keyframes and inline delays, so render.mjs seeks any frame (document.getAnimations()).
// Spec: {"id", "type": "scene", "dur", "els": [piece…], "cam": [stop…] | "none"}; piece kinds and keys: README › Scena.
// Camera: without "cam" the whole drawing is framed to fill the free part of the frame (left of the face circle). A stop is
// {t, on: "<piece id>" | [ids] | "*", pad, zmax, move} (frame these pieces) or {t, x, y, z} (world point x, y at the top
// left, zoom z). Pieces are measured in the browser (render.mjs calls sceneFit), so nobody has to guess their size.

import { EASE, F, STAGGER, sec } from './motion_tokens.mjs';
import { keepTogether as kt } from './html_lib.mjs';  // a short Polish word stays with its neighbour when a line wraps (side column)
import { annotation, autoShape, seedOf } from './rough_lib.mjs';  // rough box / underline (visual upgrade item 3)
import { actsTrack, checkActs, checkCan, partTrack, propName } from './prop_acts.mjs';  // prop acts: enter, move, strike, roll... on the spoken word (Kamil 2026-12-05)

export const W = 2560, H = 1440;
// the PiP circle (assemble.py: pip_size 600, margin 72, 20 px up) + its 40 px frame, with some air
export const PIP_ZONE = { x: W - 600 - 72 - 60, y: H - 600 - 72 - 20 - 60 };
// where a framed drawing goes: left of the face circle (PiP on) or the whole frame ("pip": false), with a margin
// 9:16 (canvas "v", a short): the part above the face box (layout split: gfx_types.SPLIT, box from y 1240, captions at 1150) or
// above the captions over the corner circle (layout corner); 130 px kept free at the top (the Shorts shelf crops covers there)
// 16:9 layout "side" (Kamil 2026-11-05: "zagospodarować dookoła mnie przestrzeń… rzeczy latające dookoła mnie"): the drawing
// on a see-through board in the free field right of the speaker (head x 0.29-0.61 in film 2), he stays full frame, no PiP
export const SIDE = { x: 1640, y: 150, w: 820, h: 1000 };
// layout "full" (screen only, 27-37 % of a reference Short, C1): no face, the band runs down to the captions (MarginV 540 -> y 1380)
// layout "split_full" (the references' speaker at the bottom: face over the bottom half, captions on the seam at y 960): 130..890
// sp.safe_h: a short with one caption level (plan caption_level) lets a full-screen scene fill down to just above the caption
// band (build_edl checks 130 + safe_h stays above it); without it the heights below, as before
// a news page (sp.news) starts under the news bar at the top (news_frame.py TOP_Y + BAR_H + air) and ends at the face seam
export const NEWS_SAFE = { y: 250, h: 690 };
export const sceneSafe = sp => (sp.canvas === 'v' && sp.news === true && sp.layout === 'split_full' && sp.safe_h === undefined ? { x: 60, w: 960, ...NEWS_SAFE }
  : sp.canvas === 'v' ? { x: 60, y: 130, w: 960, h: (typeof sp.safe_h === 'number' && sp.safe_h >= 300 && sp.safe_h <= 1700 ? sp.safe_h : null) ?? { corner: 1010, full: 1170, split_full: 760 }[sp.layout] ?? 930 }
  : sp.layout === 'side' ? { x: SIDE.x + 40, y: SIDE.y + 40, w: SIDE.w - 80, h: SIDE.h - 80 }
  : sp.pip === false ? { x: 120, y: 100, w: W - 240, h: H - 200 } : { x: 110, y: 100, w: PIP_ZONE.x - 140, h: H - 200 });
export const TONES = { acc: 'var(--acc)', ok: '#3ecf8e', bad: '#ff5f57', warn: '#f5b84a', blue: '#6ea8fe', orange: '#ff8a3d', mute: '#8b9096',
  lime: '#c6f135', teal: '#0891B2', coral: '#E2735D' };  // teal, coral: the channel's own palette (2026-12-24)  // lime = the highlighter on a paper scene (arjay rozbiór 2026-11-16: one lime marker colour, style/REF-shorts-arjay.md)
// pieces tied to another piece's place (a line between two, a cursor path, a ring around a box): a scene with one stays laid
// out as drawn, so it cannot be stacked into the column beside the speaker (screen_grammar keeps it full screen)
// pieces meant to sit on others: a stamp lands on a card, a check or ring marks it, a cursor points at it, a line joins them. The one list:
// card_camera.py OVERLAY is held equal to it by tests/test_card_camera.py
export const OVERLAY_KINDS = new Set(['stamp', 'check', 'ring', 'cursor', 'line']);
export const TIED = ['line', 'cursor', 'ring', 'stamp', 'check', 'tag'];  // pieces placed on another piece (screen_grammar.py TIED, tests/test_screen_grammar.py checks both match)
// text [band] (clone test 2026-12-05): its CSS goes in only when a text piece uses one
const BAND_CSS = `<style>.scene .text .tband{position:relative;display:inline-block;padding:0 .18em;color:#fff}.scene .text .tband em{position:relative;font-family:VpLining,Georgia,'DejaVu Serif',serif;font-style:italic;font-weight:700}
.scene .text .tbg{position:absolute;inset:4% 0 0 0;transform-origin:left}</style>`;
// fan (clone test 2026-12-05, morenicksaraev1 AHnu2aWEiX0 "5 design skills"): numbered cards in an overlapping fan, each with a
// serif italic number, an icon tile and a label, dealt in one by one (drop, overshoot, settle on its own tilt); Kamil 2026-12-05
// on our flat 5-step row next to his: "jaka różnica potężna jakościowa ... ma animacje przy tych kartach"
const FAN_MIN = 34;
const FAN_CSS = `<style>.scene .fan{position:relative}.scene .fan .fc{position:absolute;top:0;box-sizing:border-box;border-radius:22px;background:#fff;
border:4px solid;box-shadow:0 18px 40px rgba(20,24,30,.16);padding:22px 20px;transform-origin:50% 120%}
.scene .fan .fn{font-family:VpLining,Georgia,'DejaVu Serif',serif;font-style:italic;font-weight:700;line-height:1}
.scene .fan .fi{display:flex;align-items:center;justify-content:center;border-radius:18px;margin:14px 0}.scene .fan .fi svg{width:55%;height:55%}
.scene .fan .fl{font-weight:800;line-height:1.05;color:#16181d;hyphens:manual}
.scene .fan .fc.fcf{border:0;background:none;box-shadow:none;padding:0}.scene .fan .fx{position:absolute;inset:0;box-sizing:border-box;border-radius:22px;
background:#fff;border:4px solid;box-shadow:0 18px 40px rgba(20,24,30,.16);padding:22px 20px}
.scene .fan .fb{position:absolute;inset:-4px;border-radius:22px;display:flex;align-items:center;justify-content:center;color:#fff;
font-family:VpLining,Georgia,'DejaVu Serif',serif;font-style:italic;font-weight:700;box-shadow:inset 0 0 0 6px rgba(255,255,255,.22)}
@keyframes fanflip{0%{transform:scaleX(1)}50%{transform:scaleX(0)}100%{transform:scaleX(1)}}@keyframes fanbackoff{to{visibility:hidden}}
@keyframes fandeal{0%{opacity:0;transform:translateY(-140px) rotate(calc(var(--r) - 14deg)) scale(.9)}60%{opacity:1;transform:translateY(10px) rotate(calc(var(--r) + 3deg)) scale(1.02)}100%{opacity:1;transform:translateY(0) rotate(var(--r)) scale(1)}}</style>`;
// yt (Kamil 2026-12-14, 20:41 of the koszt AI long, NOTES_LOG 211: "mogles zasymulowac wyglad youtuba pod filmem czyli ze jest
// filmik ... przewija sie ekran na dol i sa komentarze"): the watch page of the film. The player on top ("img" = a frame of
// the film), title and channel row under it; on "scroll_at" the page scrolls down to the comments; the comment box is typed
// from "type_at" ("t") and sent on "send_at" (it lands as the first comment); "msgs" = comments of others, each on its "at"
// Every text of the page is 40 px type or more (long koszt AI 2026-12-14: names at 30 px and likes at 28 px were 29-38 px on
// the frame, scene_check MIN_TEXT_PX), the likes sit on the name's line so three rows still fit the page; the placeholder
// and the typed comment are two values of one cell (.swv: one goes as the other comes, scene_check textOnText)
// 1 komentarz, 2-4 komentarze (not 12-14), else komentarzy
export const plComments = c => { const k = Number(String(c).replace(/\D/g, '')); return k === 1 ? 'komentarz' : (k % 10 >= 2 && k % 10 <= 4 && !(k % 100 >= 12 && k % 100 <= 14) ? 'komentarze' : 'komentarzy'); };
export const YT = { w: 1100, ratio: 0.8, strip: 0.12, scroll_s: 0.9, min_w: 700, max_msgs: 3 };  // 1100 x 880: a full-frame scene's safe area beside the corner face
// a drawn phone that shows REAL screenshots of his own app (Kamil 2026-12-14: "narysuj telefon i na nim niech sie pojawiaja ekrany
// z real aplikacji"): the body is a paper cut-out, the screen is never drawn; own_screen.py takes "shots" as the real thing
// "screen" = the shape of the phone's screen (a 390x844 viewport), so a capture of that shape is shown whole; "ratio" = the
// body around it (PHONE_CSS insets: 4.2 % each side, 2 % top and bottom). scene_check shotFitProblems holds the captures to it
const PHONE_SCREEN = 844 / 390;
export const PHONE = { w: 420, min_w: 300, screen: PHONE_SCREEN, ratio: PHONE_SCREEN * (1 - 2 * 0.042) / (1 - 2 * 0.02), max_shots: 6, swipe_s: 0.45 };
const PHONE_CSS = `<style>.scene .phn{position:relative;background:#16181d;border-radius:13% / 6%;box-shadow:0 0 0 10px #fff,0 26px 60px rgba(20,24,30,.28),0 3px 8px rgba(20,24,30,.16)}
.scene .phn .phs{position:absolute;left:4.2%;right:4.2%;top:2%;bottom:2%;border-radius:10% / 4.6%;overflow:hidden;background:#fff}
.scene .phn .phs img{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;object-position:50% 0;display:block}
.scene .phn .phc{position:absolute;left:50%;top:3.1%;width:26%;height:2.6%;margin-left:-13%;border-radius:20px;background:#16181d}
@keyframes phswipe{from{transform:translateX(100%)}to{transform:translateX(0)}}</style>`;
const YT_CSS = `<style>.scene .ytp{position:relative;overflow:hidden;background:#fff;border-radius:22px;box-shadow:0 24px 60px rgba(20,24,30,.2),0 2px 6px rgba(20,24,30,.1);font-family:Inter,'DejaVu Sans',sans-serif;color:#0f0f0f}
.scene .ytp .ytg{position:absolute;left:0;top:0;width:100%}
.scene .ytp .ytv{position:relative;width:100%;aspect-ratio:16/9;background:#0f0f0f;overflow:hidden}.scene .ytp .ytv img{width:100%;height:100%;object-fit:cover;display:block}
.scene .ytp .ytv .ytb{position:absolute;left:0;right:0;bottom:0;height:10px;background:rgba(255,255,255,.3)}.scene .ytp .ytv .ytb i{display:block;height:100%;width:97%;background:#f03}
.scene .ytp .ytv .ytpl{position:absolute;inset:0;display:flex;align-items:center;justify-content:center}.scene .ytp .ytv .ytpl svg{width:120px;height:120px;stroke:#fff;fill:#fff;opacity:.85}
.scene .ytp .ytm{padding:26px 34px 0}.scene .ytp .ytt{font-weight:700;font-size:46px;line-height:1.2}
.scene .ytp .ytc{display:flex;align-items:center;gap:20px;margin-top:22px}.scene .ytp .yta{width:76px;height:76px;border-radius:50%;flex:none;color:#fff;font:700 40px/76px Inter,sans-serif;text-align:center;overflow:hidden}
.scene .ytp .yta img{width:100%;height:100%;object-fit:cover}.scene .ytp .ytn{font-weight:700;font-size:40px;flex:1}
.scene .ytp .yts{background:#0f0f0f;color:#fff;font-weight:700;font-size:40px;padding:12px 30px;border-radius:40px}
.scene .ytp .ytk{font-weight:700;font-size:40px;margin:30px 0 18px}
.scene .ytp .yti{display:flex;align-items:flex-start;gap:20px;margin-bottom:22px}.scene .ytp .yti .yta{width:64px;height:64px;line-height:64px;font-size:40px}
.scene .ytp .ytf{flex:1;position:relative;border-bottom:3px solid #c9c9c9;min-height:58px;font-size:40px;line-height:1.3;padding-bottom:8px}
.scene .ytp .ytf .ph{position:absolute;left:0;top:0;color:#777}.scene .ytp .ytf .ytl{position:absolute;left:0;right:0;bottom:-3px;height:3px;background:#0f0f0f;transform-origin:0 50%}
.scene .ytp .yto{overflow:hidden}.scene .ytp .ytr{display:flex;align-items:flex-start;gap:20px;margin-bottom:18px}.scene .ytp .ytr .yta{width:64px;height:64px;line-height:64px;font-size:40px}
.scene .ytp .ytr .ytx{flex:1;font-size:40px;line-height:1.3}.scene .ytp .ytr .ytx b{display:flex;justify-content:space-between;font-weight:700;margin-bottom:2px}
.scene .ytp .ytq{border-radius:8px;padding:0 8px;margin:0 -2px}
.scene .ytp .ytr .ytx small{font-size:40px;font-weight:400;color:#606060}
@keyframes ytscroll{to{transform:translateY(var(--ys))}}@keyframes ytnew{from{max-height:0;opacity:0;margin-bottom:0}to{max-height:260px;opacity:1}}
@keyframes ytline{from{transform:scaleX(0)}to{transform:scaleX(1)}}</style>`;
export const KINDS = ['win', 'file', 'term', 'chip', 'node', 'chat', 'you', 'line', 'stamp', 'text', 'bar', 'stat', 'check', 'cursor', 'ring', 'say', 'toggle', 'steps',
  'table', 'code', 'big', 'tag', 'flow', 'grid', 'bars', 'timeline', 'quiz', 'form', 'quote', 'head', 'panel', 'post', 'prop', 'fan', 'yt', 'phone'];
// explainer pieces (style/REF-shorts-arjay.md, 2026-11-16): a table with real rows whose cells change, code typed line by line
// with a marker on the phrase being said, a big number, a callout tag with a leader line; their CSS goes into a scene only
// when one is used, so scenes without them are drawn byte for byte as before
const pct = v => `${+(v * 100).toFixed(3)}%`;
export const cropStyle = e => {
  if (!Array.isArray(e.crop)) return '';
  const [x, y, w] = e.crop;
  const anim = typeof e.crop_at === 'number' ? `;animation:pnzoom .8s cubic-bezier(.65,0,.35,1) ${e.crop_at}s both` : '';
  return ` style="max-width:none;width:${pct(1 / w)};margin-left:-${pct(x / w)};margin-top:-${pct(y / w)}${anim}"`;
};
// the verbs a big word can do on its word (phase C kinetic word): seconds and curve; "shake" and "fall" end where they say
export const KV_D = { grow: 0.4, shrink: 0.4, shake: 0.45, fall: 0.55, rise: 0.45, sink: 0.5 };
const KV_EASE = { grow: 'cubic-bezier(.16,1,.3,1)', shrink: 'cubic-bezier(.16,1,.3,1)', shake: 'linear', fall: 'cubic-bezier(.5,0,.9,.4)', rise: 'cubic-bezier(.16,1,.3,1)', sink: 'cubic-bezier(.16,1,.3,1)' };
export const REVEAL_HIDDEN = [0.6, 2.5];  // seconds a revealed piece stays blurred (ref lesson R45)
// kinds drawn as raw html (no box to wrap): an "unveil" on them would never draw, so checkScene refuses it (pg-review phase C code-1)
export const NO_UNVEIL = ['tag', 'cursor', 'ring', 'line'];
export const EXPLAIN = ['table', 'code', 'big', 'tag', 'flow', 'grid', 'bars', 'timeline', 'quiz', 'form', 'quote', 'head', 'panel', 'post', 'prop'];
// pieces whose shown value can change while the scene is on ("set": [[s, "new value"], ...]): the old value leaves, the
// new one lands with a lime flash behind it (arjay: "version 5" -> "6" on the word, the same box, not a new card)
export const SETTABLE = ['chip', 'text', 'big', 'stat'];
export const LOOKS = ['paper', 'glow'];
export const BARS_W = 1500;  // a bars piece without "w": label 340 + track + value 220
export const BARS_NARROW = 1000;  // below it the label sits above its track (house-style 9: a short's band)
// "cam": "grow": the camera frames only what is on screen at each moment, so the first piece fills the free area and the
// framing widens as pieces come in (the drawing is always whole: NOTES_LOG 50), instead of the whole final drawing small
// from second 0 (2026-11-16: our s_gotowe window filled ~15 % of the frame for 10 s); zoom capped at GROW_ZMAX
export const GROW_ZMAX = 1.5;
// "grow_alone": true (with "cam": "grow"): while ONE piece is on the card (marks placed on it aside) the camera closes onto it
// until it fills the free area (zoom up to GROW_ALONE.z, GROW_ALONE.pad px of air), and eases back to make room as the next
// piece comes in on its word (the grow move, 0.55 s). Kamil 2026-12-14 "nie rysowac do przodu": a piece waits for its word,
// so the first drawing of a two-drawing card stood alone for 3-7 s at the size of its half of the card (long koszt AI, 15
// cards near empty); scene_map.py --on-word sets it on a card it moved a piece on
export const GROW_ALONE = { z: 2.4, pad: 16 };
// pieces placed by two points or a box, not by x/y alone
const FREE = ['line', 'cursor'];
const ANIMS = { pop: 'scpop .5s cubic-bezier(.2,1.4,.4,1)', up: 'scup .55s cubic-bezier(.2,.9,.2,1)', fade: 'scfade .45s ease-out',
  left: 'scleft .55s cubic-bezier(.2,.9,.2,1)', right: 'scright .55s cubic-bezier(.2,.9,.2,1)', drop: 'scdrop .6s cubic-bezier(.2,1.3,.4,1)',
  blur: 'scblur .4s cubic-bezier(.215,.61,.355,1)' };
// motion budget (render/ref/research/motion.md › 9): word blur-in 0.3 s power3.out, phrase out 0.18 s, cursor move 0.7 s,
// press 0.09 s, ripple 0.5 s, check ring 0.28 s + tick 0.22 s + burst 0.4 s, highlighter 0.4 s, strike 0.25 s
const EASE_IN = 'cubic-bezier(.215,.61,.355,1)', EASE_MOVE = 'cubic-bezier(.45,0,.55,1)', EASE_POP = 'cubic-bezier(.34,1.56,.64,1)';
export const BGS = ['dots', 'blobs', 'grid', 'flow'];  // grid: faint 26 px squares on paper (house-style 1b rule 4, nickautomates 25.5 px)
// flow (Kamil 2026-12-05 "subtelne tło, żeby się coś ruszało, falowało, jak na kamiljan.com, nie rozpraszające, więcej
// dopaminki", NOTES_LOG 111): the kamiljan.com hero recipe on paper: the grid, two blurred aurora patches drifting (16 / 20 s)
// and three thin waves sliding sideways (26 / 38 / 52 s per period); behind the world, so the camera never moves it
const WAVES = [['M0 120 C 180 60 360 180 540 120 C 720 60 900 180 1080 120 C 1260 60 1380 150 1440 120', 2.4],
  ['M0 140 C 200 200 400 80 600 140 C 800 200 1000 80 1200 140 C 1320 174 1400 120 1440 140', 2.8],
  ['M0 100 C 240 40 480 160 720 100 C 960 40 1200 160 1440 100', 2]];
const wave = ([d, sw], i) => `<div class="fw fw${i + 1}">${[0, 1].map(() => `<svg viewBox="0 0 1440 240" preserveAspectRatio="none"><path d="${d}" fill="none" stroke-width="${sw}" vector-effect="non-scaling-stroke"/></svg>`).join('')}</div>`;
export const FLOW_BG = `<div class="flowbg"><i class="au au1"></i><i class="au au2"></i>${WAVES.map(wave).join('')}</div>`;
export const FLOW_CSS = `<style>.scene .flowbg{position:absolute;inset:0;overflow:hidden;pointer-events:none}.scene.side.paper .flowbg{opacity:.5}
.scene .flowbg .au{position:absolute;width:80%;aspect-ratio:1;border-radius:50%;filter:blur(90px)}
.scene .flowbg .au1{left:-20%;top:-12%;background:radial-gradient(circle,rgba(34,211,238,.30),transparent 62%);animation:flau1 16s ease-in-out infinite}
.scene .flowbg .au2{right:-18%;bottom:-12%;background:radial-gradient(circle,rgba(8,145,178,.24),transparent 62%);animation:flau2 20s ease-in-out infinite}
.scene .flowbg .fw{position:absolute;left:0;width:200%;height:13%;display:flex;animation:flwd 26s linear infinite}
.scene .flowbg .fw svg{width:50%;height:100%;flex:none}
.scene .flowbg .fw1{top:20%;stroke:#22a6bd;opacity:.34}.scene .flowbg .fw2{top:47%;stroke:#0891b2;opacity:.24;animation-duration:38s;animation-direction:reverse}
.scene .flowbg .fw3{top:74%;stroke:#5cc8db;opacity:.2;animation-duration:52s}
@keyframes flau1{0%,100%{transform:translate(0,0) scale(1)}50%{transform:translate(12%,10%) scale(1.25)}}
@keyframes flau2{0%,100%{transform:translate(0,0) scale(1.1)}50%{transform:translate(-10%,-8%) scale(.9)}}
@keyframes flwd{from{transform:translateX(0)}to{transform:translateX(-50%)}}</style>`;
const MOVE = 0.9;      // default seconds a camera move takes, ending at its stop's "t"
// L17 (research ledger) "canvas_zoom": a punch-in inside the drawing, the camera closes 1.0 -> 1.25 onto a piece's box in 0.4 s,
// so a long scene gets the emphasis beat a talking shot gets from a punch-in; build_edl.py lists its times (overlay "zooms")
export const CANVAS_ZOOM = { k: 1.25, d: 0.4 };
// every second a piece changes on screen: its "at", the "at" of its steps / items / acts / messages / fields, and the
// times in its timed lists (words ["word", s]; set / lit / packet / read_along [s, ...]). The still of a scene is taken
// after the last of them (render.mjs stillTime): with "at" alone a flow whose steps come in later, or a prop whose acts
// draw its parts later, was shot empty (long 2026-12-06 stills: ch4_program, ch6_leniwie)
export const pieceTimes = e => [
  e.at,
  ...['steps', 'items', 'acts', 'msgs', 'fields'].flatMap(k => (Array.isArray(e[k]) ? e[k] : []).map(x => x?.at)),
  ...(Array.isArray(e.words) ? e.words : []).map(w => w?.[1]),
  ...(e.k === 'yt' ? [e.scroll_at, e.type_at, e.send_at] : []),
  ...(e.k === 'phone' ? (e.show ?? []).map(x => x?.[0]) : []),
  ...['set', 'lit', 'packet', 'read_along'].flatMap(k => (Array.isArray(e[k]) ? e[k] : []).map(x => (Array.isArray(x) ? x[0] : undefined))),
].filter(Number.isFinite);
// S11 (research ledger): a list item ("item": n on a piece) stays at least this long, else it is gone before it is read
export const ITEM_HOLD = 3;
const TYPE_CPS = 28;   // terminal typing speed, characters per second
const LINE_STEP = 0.09; // terminal output lines come in this far apart
// how pieces move: "legacy" = the timings every card had before motion tokens (cards without "motion" draw byte for byte
// as before, so finished films do not change), "tokens" = gfx/motion_tokens.mjs (opt in per card: "motion": "tokens")
const MOTION = {
  legacy: { anims: ANIMS, mark: 'scpop .4s cubic-bezier(.2,1.6,.4,1)', hl: 'scgrow .45s ease-out', rowStep: 0.12, lineStep: LINE_STEP,
    chatStep: 0.5, outLine: 'scfade .15s', msg: 'scup .4s cubic-bezier(.2,.9,.2,1)', draw: EASE_MOVE, lineDraw: 'cubic-bezier(.4,0,.2,1)',
    strike: EASE_MOVE, gone: 'scgone .35s ease-in', out: 'scblurout .18s ease-in', fadeOut: 'scfadeout .3s ease-in' },
  tokens: { anims: { pop: `scpop ${sec(F.base)}s ${EASE.pop}`, up: `scup ${sec(F.base)}s ${EASE.land}`, fade: `scfade ${sec(F.fast)}s ${EASE.land}`,
    left: `scleft ${sec(F.base)}s ${EASE.land}`, right: `scright ${sec(F.base)}s ${EASE.land}`, drop: `scdrop ${sec(F.base)}s ${EASE.land}`,  // R48: a card falls in and settles, no bounce (pop peaked 1.10)
    blur: `scblur ${sec(F.base)}s ${EASE.land}` },
    mark: `scpop ${sec(F.base)}s ${EASE.pop}`, hl: `scgrow ${sec(F.base)}s ${EASE.land}`, rowStep: sec(STAGGER.step), lineStep: sec(STAGGER.word),
    chatStep: sec(STAGGER.object), outLine: `scfade ${sec(F.micro)}s ${EASE.land}`, msg: `scup ${sec(F.base)}s ${EASE.land}`, draw: EASE.land,
    lineDraw: EASE.land, strike: EASE.land, gone: `scgone ${sec(F.fast)}s ${EASE.leave}`, out: `scblurout ${sec(F.fast)}s ${EASE.leave}`,
    fadeOut: `scfadeout ${sec(F.fast)}s ${EASE.leave}` },
};
export const MOTIONS = Object.keys(MOTION);

const num = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v : d);
const tone = t => TONES[t] ?? TONES.acc;
// words in a light tone on paper (long 2026-12-06 stills: a cyan or amber headline on #f4f3ee is ~1.7:1, "Nic poważnego"
// and "AI nie pamięta całej rozmowy" unreadable; the shorts' headlines were ok/bad only): the text of those tones is mixed
// toward the paper ink. Fills (bars, bands, rings) keep the tone; only letters change
const PAPER_DARK = new Set(['acc', 'warn', 'lime', 'blue', 'orange']);
export const ink = (e, tn, pp) => (pp && PAPER_DARK.has(e.tone ?? 'acc') ? `color-mix(in srgb, ${tn} 60%, #16181d)` : tn);
const f2 = x => (+x).toFixed(2);

// a written text writes itself on word by word at "cps" letters a second (Kamil 2026-12-06 "teksty ... one sie moga pisac a nie
// tylko pojawiac"): quotes and posts by default; "write": false keeps it whole (with "write_why", scene_check unwritten)
export const WRITE_CPS = 24;
const writes = e => e.write !== false && typeof e.t === 'string';
export const writeEnd = (e, start) => (writes(e) ? start + e.t.replace(/\*/g, '').length / num(e.cps, WRITE_CPS) : start);
export function writeOn(e, start, html) {
  if (!writes(e)) return html;
  const cps = num(e.cps, WRITE_CPS); let n = 0;
  return html.replace(/(<[^>]+>)|([^<\s]+)/g, (all, tag, word) => {
    if (tag) return tag;
    const t = start + n / cps; n += word.replace(/&[a-z#0-9]+;/gi, '_').length + 1;
    return `<span class="wro" style="animation:scfade .12s linear ${f2(t)}s both">${word}</span>`;
  });
}
// a piece of a 9:16 card that comes in by OPEN_S opens the card: its entrance is shifted PLAYED_S back (longer than any
// entrance), so the first frame shows its end state; scene_check (START_MAX_S) asks every 9:16 card for one such piece
export const OPEN_S = 0.05;
const PLAYED_S = 10;
// when a piece comes in: its "at", a kinetic line just before its first word, else the card start
const pieceAt = e => num(e.at, e.k === 'say' && Array.isArray(e.words) && e.words.length ? Math.max(0, Math.min(...e.words.map(w => w[1])) - 0.05) : 0);
// lines a "read_along" may point at: a terminal's output lines, a window's or file's rows
const readLines = e => (e.k === 'term' ? (Array.isArray(e.out) ? e.out.length : 0) : (Array.isArray(e.rows) ? e.rows : ['~80', '~55', '~70']).length);

// camera stops -> one keyframes rule over the whole card; each move eases in the "move" seconds before its stop's t
// (self-contained: render.mjs ships its source into the page, where the stops are resolved)
export function camKeyframes(cam, dur) {
  if (!cam || !cam.length) return null;
  const num = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v : d), MOVE = 0.9;
  const pts = [];
  const put = (t, s) => pts.push([Math.min(Math.max(t, 0), dur), s]);
  cam.forEach((s, i) => {
    const prev = cam[i - 1];
    if (i === 0) { put(0, s); return; }
    const mv = num(s.move, MOVE), start = Math.max(prev.t, s.t - mv);
    put(start, prev); put(s.t, s);
  });
  put(dur, cam.at(-1));
  const tf = s => `transform:translate(${-num(s.x, 0) * num(s.z, 1)}px,${-num(s.y, 0) * num(s.z, 1)}px) scale(${num(s.z, 1)})`;
  return pts.map(([t, s]) => `${((t / dur) * 100).toFixed(3)}%{${tf(s)};animation-timing-function:cubic-bezier(.65,0,.35,1)}`).join('');
}

// L17 canvas_zoom: each zoom {t, d, k, cx, cy} (cx, cy = world centre of the pieces it frames, measured by sceneFit) becomes
// one more camera stop: from the framing in effect at t, d seconds to the same framing k times closer, the centre staying
// where it is on screen ((c - x') z k = (c - x) z). The next stop of "cam" moves on from there. Self-contained: render.mjs
// ships its source into the page like camKeyframes.
// view (optional, the visible area in scene px) and z.box ([x0, y0, x1, y1] of the pieces it frames): k stops where those pieces
// would leave the view (a push-in on a wide line cut it at both edges, stills 2026-11-08); a zoom left under 1.03 is skipped.
// z.keep (piece indexes) goes on the stop: soloKeys never hides the pieces a stop frames.
export function zoomStops(stops, zooms, view) {
  const num = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v : d);
  const out = [...stops];
  for (const z of zooms) {
    let i = 0;
    out.forEach((s, j) => { if (num(s.t, 0) <= z.t) i = j; });
    const b = out[i], bz = num(b.z, 1), bx = num(b.x, 0), by = num(b.y, 0);
    let k = z.k;
    if (view && z.box) {
      const sx = (z.cx - bx) * bz, sy = (z.cy - by) * bz, hw = ((z.box[2] - z.box[0]) / 2) * bz, hh = ((z.box[3] - z.box[1]) / 2) * bz;
      k = Math.min(k, (Math.min(sx - view.x, view.x + view.w - sx) / hw) * 0.97, (Math.min(sy - view.y, view.y + view.h - sy) / hh) * 0.97);
      if (!(k >= 1.03)) continue;
    }
    out.splice(i + 1, 0, { t: z.t + z.d, move: z.d, z: bz * k, x: z.cx - (z.cx - bx) / k, y: z.cy - (z.cy - by) / k, zoom: true, keep: z.keep });
  }
  return out;
}

// 9:16 "solo" (a short): a camera that frames the piece being said in a narrow frame cuts its wide neighbours at the edge
// (film 2 shorts, 2026-11-04: "same się odpalają" half off screen). So in a 9:16 scene a piece that does not fit the free area
// at a camera stop fades out for that stop and back in when a stop frames it again; the last stop ("*") shows the whole
// drawing. pieces: [{x, y, w, h}] in world px; stops: resolved {t, x, y, z, move}; returns per piece [[t, opacity], ...]
// or null when it never hides. Self-contained: render.mjs ships its source into the page like camKeyframes.
export function soloKeys(pieces, stops, dur, safe, tol = 24, keepCut = false) {
  const num = (v, d) => (typeof v === 'number' && Number.isFinite(v) ? v : d), FADE = 0.25, MOVE = 0.9;
  const fits = (p, s) => {
    const z = num(s.z, 1), x0 = (p.x - num(s.x, 0)) * z, y0 = (p.y - num(s.y, 0)) * z;
    return x0 >= safe.x - tol && y0 >= safe.y - tol && x0 + p.w * z <= safe.x + safe.w + tol && y0 + p.h * z <= safe.y + safe.h + tol;
  };
  return pieces.map((p, i) => {
    const vis = stops.map(s => (Array.isArray(s.keep) && s.keep.includes(i)) || fits(p, s));  // a stop never hides what it frames
    if (vis.every(Boolean) || (keepCut && !vis.some(Boolean))) return null;  // keepCut (16:9, board): never whole stays, scene_check names it
    const keys = [[0, vis[0] ? 1 : 0]];
    for (let i = 1; i < stops.length; i++) {
      if (vis[i] === vis[i - 1]) continue;
      const t = num(stops[i].t, 0), start = Math.max(num(stops[i - 1].t, 0), t - num(stops[i].move, MOVE));
      const [a, b] = vis[i] ? [Math.max(t - FADE, start), t] : [start, Math.min(start + FADE, t)];
      keys.push([a, vis[i] ? 0 : 1], [b, vis[i] ? 1 : 0]);
    }
    keys.push([dur, vis.at(-1) ? 1 : 0]);
    return keys.map(([t, o]) => [Math.min(Math.max(t, 0), dur), o]);
  });
}

// the explainer pieces (table, code, big, tag; round 2: flow, grid, bars, timeline, quiz, form), split out of checkScene
// one check per kind; c = {n, dur, bad, sec0, at0, str, fr01, evs} (evs: a list of [seconds, index] inside 0..max-1)
const EXPLAIN_CHECKS = {
  // a metaphor object (gfx/prop_lib.mjs resolves "src" into "svg"/"img"); "idle" keeps it alive after it lands
  prop(e, { n, bad, dur }) {
    if (e.src === undefined && e.svg === undefined && e.img === undefined) bad.push(`${n}: "src" = ph:<name>, tb:<name> or file:<path>`);
    if (e.img !== undefined && !(typeof e.img === 'string' && /^(file:|data:image\/)/.test(e.img))) bad.push(`${n}: "img" = a file: or data:image URL`);
    if (!(Number.isFinite(e.w) && e.w >= 80)) bad.push(`${n}: "w" = the prop width in px (>= 80)`);
    if (e.idle !== undefined && !['float', 'tilt', 'pulse', 'none'].includes(e.idle)) bad.push(`${n}: "idle" = float, tilt, pulse or none`);
    if (e.label !== undefined && typeof e.label !== 'string') bad.push(`${n}: "label" = text under the prop`);
    if (e.over !== undefined && typeof e.over !== 'string') bad.push(`${n}: "over" = the id of the piece the prop is laid on`);
    bad.push(...checkCan(e.can, e.svg, n), ...checkActs(e.acts, n, dur, e.can ?? propName(e.src)));
  },
  table(e, { n, bad, sec0 }) {
    const nc = Array.isArray(e.cols) ? e.cols.length : 0;
    if (!nc || !e.cols.every(c => typeof c === 'string')) bad.push(`${n}: "cols" = the column names`);
    if (!Array.isArray(e.rows) || !e.rows.length || !e.rows.every(r => Array.isArray(r) && r.length === nc && r.every(c => typeof c === 'string')))
      bad.push(`${n}: "rows" = [["cell", ...], ...], ${nc} cells each (real rows, not placeholders)`);
    const nr = Array.isArray(e.rows) ? e.rows.length : 0;
    for (const x of Array.isArray(e.state) ? e.state : []) if (!Array.isArray(x)) bad.push(`${n}: "state" entries are lists [seconds, row, state], got ${JSON.stringify(x)}`);
    for (const x of Array.isArray(e.set_cell) ? e.set_cell : []) if (!Array.isArray(x)) bad.push(`${n}: "set_cell" entries are lists [seconds, row, column, value], got ${JSON.stringify(x)}`);
    for (const [t, r, st] of Array.isArray(e.state) ? e.state.filter(Array.isArray) : []) if (!(sec0(t) && Number.isInteger(r) && r >= 0 && r < nr && ['bad', 'ok', 'hl', 'off'].includes(st)))
      bad.push(`${n}: "state" = [[seconds, row 0..${nr - 1}, "bad"|"ok"|"hl"|"off"], ...]`);
    for (const [t, r, c, v] of Array.isArray(e.set_cell) ? e.set_cell.filter(Array.isArray) : []) if (!(sec0(t) && Number.isInteger(r) && r >= 0 && r < nr && Number.isInteger(c) && c >= 0 && c < nc && typeof v === 'string'))
      bad.push(`${n}: "set_cell" = [[seconds, row, column, "new value"], ...]`);
    if (e.state !== undefined && !Array.isArray(e.state)) bad.push(`${n}: "state" is a list`);
    if (e.set_cell !== undefined && !Array.isArray(e.set_cell)) bad.push(`${n}: "set_cell" is a list`);
  },
  code(e, { n, bad, sec0 }) {
    if (!Array.isArray(e.lines) || !e.lines.length || !e.lines.every(l => typeof l === 'string')) bad.push(`${n}: "lines" = the code, one string per line`);
    if (e.lang !== undefined && !['sql', 'js', 'py', 'sh', 'txt'].includes(e.lang)) bad.push(`${n}: "lang" one of sql, js, py, sh, txt`);
    for (const m of Array.isArray(e.mark) ? e.mark : [])
      if (!(Array.isArray(m) && sec0(m[0]) && Number.isInteger(m[1]) && typeof m[2] === 'string' && (e.lines?.[m[1]] ?? '').includes(m[2])))
        bad.push(`${n}: "mark" = [[seconds, line, "text on that line"], ...]; ${JSON.stringify(m?.[2])} is not on line ${m?.[1]}`);
  },
  big(e, { n, bad, dur }) {
    if (!(typeof e.t === 'string' && e.t)) bad.push(`${n}: "t" = the number or word, as text`);
    if (e.verb !== undefined && !KV_D[e.verb]) bad.push(`${n}: "verb" = ${Object.keys(KV_D).join(', ')}`);
    if (e.verb !== undefined && !(Number.isFinite(e.verb_at) && e.verb_at >= (Number(e.at) || 0) && (!Number.isFinite(dur) || e.verb_at + KV_D[e.verb] <= dur)))
      bad.push(`${n}: "verb_at" = seconds in the card, after the word lands and done before the card ends`);
  },
  // card shell (house-style 1b rule 2, C6 G2 6/8): white card, soft shadow, radius ~26, optional accent edge and a real screenshot
  panel(e, { n, bad }) {
    if (!(e.w > 0 && e.h > 0)) bad.push(`${n}: "w" and "h" = the card size in px`);
    if (e.img !== undefined && !(typeof e.img === 'string' && /^(file:|data:image\/|https:)/.test(e.img))) bad.push(`${n}: "img" = a file:, https: or data:image URL of the screenshot`);
    if (e.title !== undefined && typeof e.title !== 'string') bad.push(`${n}: "title" is text`);
    const c = e.crop;
    if (c !== undefined && !(Array.isArray(c) && c.length === 3 && c.every(v => typeof v === 'number') && c[0] >= 0 && c[1] >= 0
      && c[2] > 0 && c[0] + c[2] <= 1)) bad.push(`${n}: "crop" = [x, y, w] of the detail as parts of the screenshot width (0-1, x + w <= 1)`);
    if (c !== undefined && !e.img) bad.push(`${n}: "crop" needs "img"`);
    if (e.crop_at !== undefined && c === undefined) bad.push(`${n}: "crop_at" needs "crop"`);
  },
  // screen header (arjay: "GROUP 3 OF 5" kicker in the accent, serif title, accent rule, a stat on the right "17% of 54")
  head(e, { n, bad }) {
    if (!(typeof e.title === 'string' && e.title.trim())) bad.push(`${n}: "title" = what this screen is about, as said`);
    for (const k of ['kicker', 'sub', 'stat', 'stat_sub']) if (e[k] !== undefined && typeof e[k] !== 'string') bad.push(`${n}: "${k}" is text`);
    if (e.hook !== undefined && e.hook !== true) bad.push(`${n}: "hook": true (the short's title, drawn) or leave it out`);
    if (e.hook && typeof e.title === 'string' && (e.title.match(/\*/g) ?? []).length !== 2) bad.push(`${n}: a "hook" title marks one *part* (the words on the block)`);
  },
  // quote card (house-style 4, C4 quote_card 7.7 % of screen time; arjay: a quote gets a highlighter sweep on the word)
  quote(e, { n, bad }) {
    if (!(typeof e.t === 'string' && e.t.trim())) bad.push(`${n}: "t" = the quote as said, the highlighted part between *stars*`);
    else if ((e.t.match(/\*/g) ?? []).length % 2) bad.push(`${n}: "t" opens a *highlight* it does not close`);
    if (e.sweep_at !== undefined && !/\*[^*]+\*/.test(e.t ?? '')) bad.push(`${n}: "sweep_at" needs a *highlighted part* in "t"`);
    if (e.hl_at !== undefined) bad.push(`${n}: "hl_at" lights the whole card; the marker on the *part* is "sweep_at"`);
    if (e.by !== undefined && !(typeof e.by === 'string' && e.by)) bad.push(`${n}: "by" = who said it or the source`);
  },
  // a social post / pinned comment / follow box (C4 types L and O: 13 of 44 reference Shorts)
  post(e, { n, bad }) {
    if (!(typeof e.name === 'string' && e.name.trim())) bad.push(`${n}: "name" = who posted it`);
    if (e.t !== undefined && !(typeof e.t === 'string' && e.t.trim())) bad.push(`${n}: "t" = the post text as said, the lit part between *stars*`);
    else if (((e.t ?? '').match(/\*/g) ?? []).length % 2) bad.push(`${n}: "t" opens a *highlight* it does not close`);
    if (e.t === undefined && e.follow_at === undefined) bad.push(`${n}: a post needs "t" (the text) or "follow_at" (a follow box)`);
    if (e.sweep_at !== undefined && !/\*[^*]+\*/.test(e.t ?? '')) bad.push(`${n}: "sweep_at" needs a *highlighted part* in "t"`);
    if (e.likes !== undefined && !(typeof e.likes === 'string' && e.likes)) bad.push(`${n}: "likes" is text as shown ("3.5k")`);
    for (const k of ['handle', 'kicker']) if (e[k] !== undefined && typeof e[k] !== 'string') bad.push(`${n}: "${k}" is text`);
  },
  tag(e, { n, bad }) {
    if (!(typeof e.text === 'string' && e.text)) bad.push(`${n}: "text" = what the tag says`);
    const pt = p => Array.isArray(p) && p.length === 2 && p.every(Number.isFinite);
    // checkScene runs only inside scene(), after resolveAnchors turned a piece id in "to" into [x, y] (anchor_lib place)
    if (e.to !== undefined && !pt(e.to)) bad.push(`${n}: "to" = [x, y] or a piece id (gfx/anchor_lib.mjs places it)`);
  },
  flow(e, { n, bad, sec0, str, evs }) {
    const ns = Array.isArray(e.steps) ? e.steps.length : 0;
    if (!(ns >= 2 && ns <= 8 && e.steps.every(s => s && str(s.text) && (s.at === undefined || sec0(s.at)))))
      bad.push(`${n}: "steps" = 2..8 of {"text", "icon", "sub", "at"} (a process drawn as steps; one step is a chip)`);
    if (e.dir !== undefined && !['row', 'col'].includes(e.dir)) bad.push(`${n}: "dir" = "row" or "col"`);
    if (e.step_w !== undefined && !(Number.isFinite(e.step_w) && e.step_w >= 180 && e.step_w <= 300)) bad.push(`${n}: "step_w" = 180..300 px (the width of one step, its arrows 0.3 of it; default 300 and 130 px arrows)`);
    evs('lit', ns, 'step'); evs('packet', Math.max(ns - 1, 0), 'step it leaves');
    evs('fail', ns, 'step its arrow goes into');
    if ((e.fail ?? []).some(x => Array.isArray(x) && x[1] === 0)) bad.push(`${n}: "fail" names the step the broken arrow goes into (1..${ns - 1}); step 0 has no arrow in`);
    // "back": the way back (NOTES_LOG 116, Kamil 2026-12-05 "wraca do poprawek = strzałka, która się rysuje")
    for (const b of [].concat(e.back ?? [])) {
      if (!(b && sec0(b.at) && Number.isInteger(b.from) && Number.isInteger(b.to) && b.from > b.to && b.to >= 0 && b.from < ns && (b.text === undefined || str(b.text))))
        bad.push(`${n}: "back" = [{"at", "from", "to", "text"}]: an arrow drawn under the row from step "from" back to an earlier step "to" (0..${ns - 1})`);
    }
    if (e.back !== undefined && e.dir === 'col') bad.push(`${n}: "back" is drawn under a row ("dir": "row")`);
  },
  grid(e, { n, bad, sec0, at0 }) {
    if (!(Number.isInteger(e.n) && e.n >= 1 && e.n <= 400)) bad.push(`${n}: "n" = how many tiles, 1..400 (one tile = one thing)`);
    if (e.cols !== undefined && !(Number.isInteger(e.cols) && e.cols >= 1 && e.cols <= 40)) bad.push(`${n}: "cols" = 1..40`);
    const sh = e.show;
    if (sh !== undefined && !(Array.isArray(sh) && sh.length && sh.every((x, j) => Array.isArray(x) && sec0(x[0]) && x[0] >= at0 && Number.isInteger(x[1]) && x[1] >= 1 && x[1] <= e.n
      && (!j || (x[0] > sh[j - 1][0] && x[1] > sh[j - 1][1]))))) bad.push(`${n}: "show" = [[seconds, tiles shown], ...], both growing, up to "n"`);
    const fl = e.fill;
    if (fl !== undefined && !(Array.isArray(fl) && fl.every(x => Array.isArray(x) && sec0(x[0]) && Number.isInteger(x[1]) && x[1] > 0 && (x[2] === undefined || x[2] in TONES))
      && fl.reduce((a, x) => a + (Array.isArray(x) ? x[1] : 0), 0) <= e.n)) bad.push(`${n}: "fill" = [[seconds, how many, tone], ...], together at most "n"`);
  },
  bars(e, { n, bad, sec0, str, fr01, evs }) {
    const ok = Array.isArray(e.items) && e.items.length >= 1 && e.items.length <= 8
      && e.items.every(it => it && str(it.label) && fr01(it.v) && (it.b === undefined || fr01(it.b)) && (it.at === undefined || sec0(it.at)) && (it.b_at === undefined || sec0(it.b_at)) && (it.tone === undefined || it.tone in TONES));
    if (!ok) bad.push(`${n}: "items" = 1..8 of {"label", "v": 0..1, "text", "b": 0..1 (two dots), "b_at", "at", "tone"}`);
    evs('lit', ok ? e.items.length : 0, 'row');
  },
  timeline(e, { n, bad, sec0, str, fr01 }) {
    const ok = Array.isArray(e.lanes) && e.lanes.length >= 1 && e.lanes.length <= 4 && e.lanes.every(l => l && str(l.label) && Array.isArray(l.segs ?? [])
      && (l.segs ?? []).every(g => g && fr01(g.from) && fr01(g.to) && g.to > g.from && (g.at === undefined || sec0(g.at)) && (g.tone === undefined || g.tone in TONES)));
    if (!ok) bad.push(`${n}: "lanes" = 1..4 of {"label", "segs": [{"from": 0..1, "to": 0..1, "text", "tone", "at"}]}`);
    if (e.ticks !== undefined && !(Array.isArray(e.ticks) && e.ticks.every(str))) bad.push(`${n}: "ticks" = the moments written on top, as text`);
    if (e.w !== undefined && !(Number.isFinite(e.w) && e.w >= 700 && e.w <= 2400)) bad.push(`${n}: "w" = width 700..2400 (under 1400 the lane names go above the tracks)`);
    if (e.head !== undefined && !(Array.isArray(e.head) && e.head.every((x, j, a) => Array.isArray(x) && sec0(x[0]) && fr01(x[1]) && (!j || x[0] > a[j - 1][0] + 0.6))))
      bad.push(`${n}: "head" = [[seconds, place 0..1], ...], at least 0.6 s apart`);
  },
  quiz(e, { n, bad, sec0, str, evs }) {
    const no = Array.isArray(e.opts) ? e.opts.length : 0;
    if (!(no >= 2 && no <= 6 && e.opts.every(str))) bad.push(`${n}: "opts" = 2..6 options, as text`);
    evs('pick', no, 'option');
    const rv = e.reveal;
    if (rv !== undefined && !(rv && sec0(rv.at) && Number.isInteger(rv.right) && rv.right >= 0 && rv.right < no && (rv.pct === undefined || (Array.isArray(rv.pct) && rv.pct.length === no))))
      bad.push(`${n}: "reveal" = {"at": seconds, "right": option 0..${no - 1}, "pct": [one per option]}`);
  },
  form(e, { n, bad, sec0, at0, str }) {
    if (!str(e.title)) bad.push(`${n}: "title" = what the card is ("Product #42")`);
    if (!(Array.isArray(e.fields) && e.fields.every(f => f && str(f.label) && typeof f.value === 'string'
      && (f.set === undefined || (Array.isArray(f.set) && f.set.every((v, j, a) => Array.isArray(v) && sec0(v[0]) && v[0] > at0 && typeof v[1] === 'string' && (!j || v[0] > a[j - 1][0])))))))
      bad.push(`${n}: "fields" = [{"label", "value", "set": [[seconds, "new value"], ...]}]`);
    if (e.button !== undefined && !(e.button && str(e.button.text) && (e.button.press_at === undefined || sec0(e.button.press_at)))) bad.push(`${n}: "button" = {"text", "press_at"}`);
    if (e.note !== undefined && !(e.note && str(e.note.text) && sec0(e.note.at))) bad.push(`${n}: "note" = {"text", "at": seconds, "tone", "icon"}`);
  },
};

function checkExplainPiece(e, n, dur, bad) {
  const sec0 = v => typeof v === 'number' && v >= 0 && v < dur;
  const at0 = pieceAt(e), str = v => typeof v === 'string' && v.length > 0, fr01 = v => typeof v === 'number' && v >= 0 && v <= 1;
  const evs = (key, max, what) => {
    if (e[key] === undefined) return;
    if (!Array.isArray(e[key]) || !e[key].every(x => Array.isArray(x) && sec0(x[0]) && Number.isInteger(x[1]) && x[1] >= 0 && x[1] < max))
      bad.push(`${n}: "${key}" = [[seconds, ${what} 0..${max - 1}], ...]`);
  };
  EXPLAIN_CHECKS[e.k](e, { n, bad, sec0, at0, str, fr01, evs, dur });
}

// checks the spec by name before anything is drawn; returns the list of problems (empty = fine)
export function checkScene(sp) {
  const bad = [], dur = sp.dur;
  if (!(dur > 0)) bad.push('dur must be > 0');
  if (!Array.isArray(sp.els) || !sp.els.length) bad.push('"els": a list of pieces is required');
  (sp.els || []).forEach((e, i) => {
    const n = `els[${i}]${e && e.k ? ` (${e.k})` : ''}`;
    if (!e || !KINDS.includes(e.k)) { bad.push(`${n}: "k" must be one of ${KINDS.join(', ')}`); return; }
    for (const key of ['at', 'gone', 'dim'])
      if (e[key] !== undefined && !(typeof e[key] === 'number' && e[key] >= 0 && e[key] < dur)) bad.push(`${n}: "${key}" = seconds 0..dur, got ${JSON.stringify(e[key])}`);
    const pt = p => Array.isArray(p) && p.length === 2 && p.every(Number.isFinite);
    if (FREE.includes(e.k)) {
      if (!pt(e.from) || !pt(e.to)) bad.push(`${n}: "from" and "to" = [x, y] or a piece id ("e1", a row "md.0"; gfx/anchor_lib.mjs resolveAnchors places it)`);
    } else if (!Number.isFinite(e.x) || !Number.isFinite(e.y)) bad.push(`${n}: "x" and "y" are required${['ring', 'stamp', 'check'].includes(e.k) ? ' (or "on": a piece id, placed by gfx/anchor_lib.mjs resolveAnchors)' : ''}`);
    for (const key of ['click_at', 'on_at', 'back_at', 'out_at', 'out_start', 'strike_at', 'hl_at', 'packet_at', 'x_at', 'type_at', 'sweep_at', 'crop_at', 'follow_at'])
      if (e[key] !== undefined && !(typeof e[key] === 'number' && e[key] >= 0 && e[key] < dur)) bad.push(`${n}: "${key}" = seconds 0..dur, got ${JSON.stringify(e[key])}`);
    if (e.pulse_at !== undefined && ![].concat(e.pulse_at).every(t => typeof t === 'number' && t >= 0 && t < dur)) bad.push(`${n}: "pulse_at" = seconds 0..dur (one or a list)`);
    // withhold-and-reveal (phase C: Kamil "blur i odkrycie" K52, ref lesson R45: hidden 0.6-2.5 s, sharp in 2-3 frames): the
    // piece lands blurred and turns sharp on its word; hidden shorter reads as a glitch, longer as a broken card
    if (e.unveil !== undefined && NO_UNVEIL.includes(e.k)) bad.push(`${n}: "unveil" does not draw on a ${e.k} (no box to blur): put it on the piece it marks`);
    else if (e.unveil !== undefined && !(typeof e.unveil === 'number' && e.unveil < dur && e.unveil - num(e.at, 0) >= REVEAL_HIDDEN[0] && e.unveil - num(e.at, 0) <= REVEAL_HIDDEN[1]))
      bad.push(`${n}: "unveil" = seconds in the card, ${REVEAL_HIDDEN[0]}-${REVEAL_HIDDEN[1]} s after "at" (hidden, then sharp on the word), got ${JSON.stringify(e.unveil)}`);
    if (e.k === 'check' && e.x_at !== undefined && !(e.x_at >= num(e.at, 0) + 0.6)) bad.push(`${n}: "x_at" = after the tick has drawn ("at" + 0.6 s or later)`);
    if (e.out_start !== undefined && e.out_at !== undefined && !(e.out_start < e.out_at)) bad.push(`${n}: "out_start" (the output starts) = before "out_at" (the terminal leaves)`);
    if (e.k === 'toggle' && e.back_at !== undefined && !(e.back_at > num(e.on_at, num(e.at, 0) + 0.8))) bad.push(`${n}: "back_at" = after the switch flips on ("on_at")`);
    if (e.size !== undefined && !(Number.isFinite(e.size) && e.size >= 24))  // 2026-11-28: a node "size": 1.3 (a scale) drew a 1 px icon, no check caught it
      bad.push(`${n}: "size" = pixels (>= 24; node 200, text 64, big 220 by default), got ${JSON.stringify(e.size)}: a scale is not a size`);
    if (e.k === 'fan' && e.flip !== undefined && typeof e.flip !== 'boolean') bad.push(`${n}: "flip" = true (dealt face down, turned on each card's "flip_at")`);
    if (e.k === 'fan' && !(Array.isArray(e.cards) && e.cards.length >= 2 && e.cards.length <= 6 && e.cards.every(c => c && typeof c.text === 'string' && c.text)))
      bad.push(`${n}: "cards" = 2-6 cards, each {"text", "icon"?, "at"?}`);
    if (e.k === 'phone') {
      if (!(Array.isArray(e.shots) && e.shots.length >= 1 && e.shots.length <= PHONE.max_shots && e.shots.every(u => typeof u === 'string' && /^(file:|data:image\/)/.test(u))))
        bad.push(`${n}: "shots" = 1-${PHONE.max_shots} real screenshots of the app (file: or data:image URLs, phone layout); a phone never shows a drawn screen`);
      if (e.w !== undefined && !(e.w >= PHONE.min_w)) bad.push(`${n}: "w" >= ${PHONE.min_w} px (a smaller phone shows a screen nobody can read)`);
      const sw = e.show ?? [];
      if (!(Array.isArray(sw) && sw.every((x, i) => Array.isArray(x) && Number.isFinite(x[0]) && Number.isInteger(x[1]) && x[1] >= 1 && x[1] < (e.shots?.length ?? 0) && (!i || x[0] >= sw[i - 1][0] + PHONE.swipe_s && x[1] > sw[i - 1][1]))))
        bad.push(`${n}: "show" = [[second, shot index]] in time order, ${PHONE.swipe_s} s apart or more, index 1..shots-1 and growing (shot 0 is there from "at"; to go back to a screen, list it again in "shots")`);
    }
    if (e.k === 'yt') {
      if (!(typeof e.title === 'string' && e.title.trim())) bad.push(`${n}: "title" = the film's title under the player`);
      if (!(typeof e.channel === 'string' && e.channel.trim())) bad.push(`${n}: "channel" = the channel name`);
      for (const k of ['img', 'avatar']) if (e[k] !== undefined && !(typeof e[k] === 'string' && /^(file:|data:image\/)/.test(e[k]))) bad.push(`${n}: "${k}" = a file: or data:image URL`);
      if (e.w !== undefined && !(e.w >= YT.min_w)) bad.push(`${n}: "w" >= ${YT.min_w} px (a page, read as one)`);
      if (!(Number.isFinite(e.scroll_at) && e.scroll_at >= num(e.at, 0) + 0.4)) bad.push(`${n}: "scroll_at" = when the page scrolls down to the comments (the film is seen first: "at" + 0.4 s or later)`);
      if (e.msgs !== undefined && !(Array.isArray(e.msgs) && e.msgs.length <= YT.max_msgs && e.msgs.every(g => g && typeof g.name === 'string' && g.name.trim() && typeof g.t === 'string' && g.t.trim())))
        bad.push(`${n}: "msgs" = up to ${YT.max_msgs} comments (more run off the page), each {"name", "t", "at"?, "likes"?}`);
      if ((e.msgs ?? []).some?.(g => g?.avatar !== undefined && !(typeof g.avatar === 'string' && /^(file:|data:image\/)/.test(g.avatar)))) bad.push(`${n}: a comment's "avatar" = a file: or data:image URL`);
      if (e.t !== undefined && !(typeof e.t === 'string' && e.t.trim() && Number.isFinite(e.type_at) && e.type_at >= num(e.scroll_at, 0) + YT.scroll_s))
        bad.push(`${n}: a typed comment "t" needs "type_at", after the page has scrolled ("scroll_at" + ${YT.scroll_s} s)`);
      if (e.send_at !== undefined && !(e.t && e.send_at >= num(e.type_at, 0) + String(e.t).replace(/\*/g, '').length / num(e.cps, WRITE_CPS)))
        bad.push(`${n}: "send_at" = after the comment is typed ("type_at" + its letters / ${WRITE_CPS} a second)`);
      if (Array.isArray(e.msgs) && e.msgs.length + (e.send_at !== undefined ? 1 : 0) > YT.max_msgs) bad.push(`${n}: ${e.msgs.length} comments and the sent one do not fit the page: at most ${YT.max_msgs} rows`);
      if (e.t === undefined && !(e.msgs ?? []).length) bad.push(`${n}: comments to scroll to: "msgs" and / or a typed "t"`);
    }
    if (e.k === 'ring' && !(e.w > 0 && e.h > 0)) bad.push(`${n}: "w" and "h" = the box to circle`);
    if (e.k === 'ring' && e.shape !== undefined && !['circle', 'box', 'underline'].includes(e.shape)) bad.push(`${n}: "shape" = "circle", "box" or "underline", got ${JSON.stringify(e.shape)}`);
    if (e.k === 'say') {
      if (!Array.isArray(e.words) || !e.words.length || !e.words.every(w => Array.isArray(w) && typeof w[0] === 'string' && typeof w[1] === 'number' && w[1] >= 0 && w[1] < dur))
        bad.push(`${n}: "words" = [["word", seconds], ...], each said inside the card`);
      for (const w of e.words ?? []) if (typeof w?.[0] === 'string' && /^[*[~!]/.test(w[0]) && !/^([*[~!]).+[*\]~!]$/.test(w[0]))
        bad.push(`${n}: word ${JSON.stringify(w[0])} opens a marker it does not close; each word carries its own (*a* *b*, not *a b*)`);
    }
    if (e.k === 'steps') {
      if (!(Number.isInteger(e.total) && e.total > 0)) bad.push(`${n}: "total" = how many items the list has`);
      if (!Array.isArray(e.steps) || !e.steps.length || !e.steps.every(s => Array.isArray(s) && s[0] >= 0 && s[0] < dur && Number.isInteger(s[1])))
        bad.push(`${n}: "steps" = [[seconds, number], ...]`);
    }
    if (e.read_along !== undefined) {  // L16b: the line lights up when it is said
      const lines = readLines(e);
      if (!['term', 'win', 'file'].includes(e.k)) bad.push(`${n}: "read_along" only on a term, win or file (its lines)`);
      else if (!Array.isArray(e.read_along) || !e.read_along.length || !e.read_along.every((s, j, a) => Array.isArray(s) && typeof s[0] === 'number'
        && s[0] >= 0 && s[0] < dur && Number.isInteger(s[1]) && s[1] >= 0 && s[1] < lines && (!j || s[0] > a[j - 1][0])))
        bad.push(`${n}: "read_along" = [[seconds, line], ...] forward in time, line 0..${lines - 1}, said inside the card`);
      else if (e.k !== 'term') for (const [, i] of e.read_along) {  // a grey "~" line stands for text nobody reads
        const r = (e.rows ?? ['~80', '~55', '~70'])[i], t = typeof r === 'string' ? r : r?.t;
        if (typeof t !== 'string' || /^~\d*$/.test(t)) bad.push(`${n}: "read_along" row ${i} is a placeholder line, nothing to read`);
      }
    }
    if (e.item !== undefined) {  // S11: a list item stays long enough to be read
      if (!(Number.isInteger(e.item) && e.item > 0)) bad.push(`${n}: "item" = its number in the list (1, 2, ...)`);
      else {
        const on = Math.min(dur, ...[e.gone, e.out_at].filter(t => typeof t === 'number')) - pieceAt(e);
        if (on < ITEM_HOLD - 1e-9) bad.push(`${n}: list item ${e.item} is on ${on.toFixed(2)} s, it needs ${ITEM_HOLD} s (S11)`);
      }
    }
    if (e.k === 'stat' && e.count !== undefined && !(e.count && Number.isFinite(e.count.to))) bad.push(`${n}: "count" = {"from", "to", "d"} numbers`);
    if (e.k === 'term' && typeof e.cmd !== 'string') bad.push(`${n}: "cmd" = the command, as it was typed`);
    if (e.k === 'term' && e.out !== undefined && !(Array.isArray(e.out) && e.out.every(l => typeof l === 'string'))) bad.push(`${n}: "out" = the real output, a list of lines`);
    const sec0 = v => typeof v === 'number' && v >= 0 && v < dur;
    if (e.set !== undefined) {  // a value that changes on the word
      if (!SETTABLE.includes(e.k)) bad.push(`${n}: "set" only on ${SETTABLE.join(', ')}`);
      else if (e.k === 'stat' && e.count) bad.push(`${n}: "set" and "count" both change the number; use one`);
      else if (!Array.isArray(e.set) || !e.set.length || !e.set.every((v, j, a) => Array.isArray(v) && sec0(v[0]) && v[0] > pieceAt(e)
        && typeof v[1] === 'string' && (!j || v[0] > a[j - 1][0]))) bad.push(`${n}: "set" = [[seconds, "new value"], ...] forward in time, after the piece came in`);
    }
    if (EXPLAIN.includes(e.k)) checkExplainPiece(e, n, dur, bad);
    if (e.tone !== undefined && !(e.tone in TONES)) bad.push(`${n}: "tone" one of ${Object.keys(TONES).join(', ')}`);
    if (e.anim !== undefined && !(e.anim in ANIMS)) bad.push(`${n}: "anim" one of ${Object.keys(ANIMS).join(', ')}`);
  });
  // pieces kept from the scene it "extends" (resolveExtends) can be framed too
  const ids = new Set([...(sp._held || []), ...(sp.els || [])].map(e => e && e.id).filter(Boolean));
  if (Array.isArray(sp.cam)) {
    if (!sp.cam.length) bad.push('"cam": a list of stops, "none" or nothing (frame the whole drawing)');
    sp.cam.forEach((s, i) => {
      if (!(typeof s.t === 'number' && s.t >= 0 && s.t <= dur)) bad.push(`cam[${i}]: "t" = seconds 0..dur`);
      if (i && s.t < sp.cam[i - 1].t) bad.push(`cam[${i}]: stops go forward in time`);
      if (s.z !== undefined && !(s.z >= 0.3 && s.z <= 4)) bad.push(`cam[${i}]: "z" = zoom 0.3..4`);
      if (s.zmax !== undefined && !(s.zmax >= 0.3 && s.zmax <= 4)) bad.push(`cam[${i}]: "zmax" = zoom 0.3..4`);
      for (const on of s.on === undefined || s.on === '*' ? [] : [].concat(s.on))
        if (!ids.has(on)) bad.push(`cam[${i}]: "on" names ${JSON.stringify(on)}, no piece has that "id"`);
    });
  } else if (sp.cam !== undefined && sp.cam !== 'none' && sp.cam !== 'grow') bad.push('"cam": a list of stops, "none", "grow" or nothing (frame the whole drawing)');
  if (sp.cam === 'grow') {
    if (sp.canvas_zoom !== undefined) bad.push('"cam": "grow" frames what is on screen; "canvas_zoom" would fight it');
  }
  if (sp.grow_alone !== undefined && !(sp.grow_alone === true && sp.cam === 'grow')) bad.push('"grow_alone" = true, with "cam": "grow" (one piece alone on the card fills the free area)');
  if (sp.focus !== undefined) {  // scene_fit.pace: [[card second, index in "els", seconds held], ...], numbers only (not words: the review key)
    if (sp.cam !== 'grow' || !Array.isArray(sp.focus)) bad.push('"focus" = [[t, piece index, d], ...], with "cam": "grow"');
    else sp.focus.forEach((f, i) => {
      const ok = Array.isArray(f) && f.length === 3 && f.every(v => typeof v === 'number' && Number.isFinite(v)) && Number.isInteger(f[1]);
      if (!ok || !(f[0] > 0 && f[2] >= 0.5 && f[0] + f[2] <= dur) || !sp.els?.[f[1]]?.id || (i && f[0] < sp.focus[i - 1][0] + sp.focus[i - 1][2]))
        bad.push(`focus[${i}]: [t > 0, index of a piece with an "id", d >= 0.5], inside the card, one after the other`);
    });
  }
  if (sp.grow_zmax !== undefined && !(sp.grow_zmax >= 0.5 && sp.grow_zmax <= 3)) bad.push('"grow_zmax" = the largest zoom of "cam": "grow", 0.5..3');
  if (sp.look !== undefined && !LOOKS.includes(sp.look)) bad.push(`"look" one of ${LOOKS.join(', ')} (or nothing: the dark canvas)`);
  if (sp.extends !== undefined && !(typeof sp.extends === 'string' && sp.extends && sp.extends !== sp.id))
    bad.push('"extends" = the id of another scene, whose pieces still on at its end stay on here');
  if (sp.canvas_zoom !== undefined) {  // L17
    if (sp.cam === 'none') bad.push('"canvas_zoom" moves the camera, "cam": "none" has none');
    if (!Array.isArray(sp.canvas_zoom) || !sp.canvas_zoom.length) bad.push('"canvas_zoom" = [{"t", "on", "k", "d"}, ...]');
    else sp.canvas_zoom.forEach((z, i) => {
      const d = num(z?.d, CANVAS_ZOOM.d), k = num(z?.k, CANVAS_ZOOM.k), prev = sp.canvas_zoom[i - 1];
      if (!(typeof z?.t === 'number' && z.t >= 0 && z.t + d <= dur)) bad.push(`canvas_zoom[${i}]: "t" = seconds, the zoom (${d} s) ends inside the card`);
      if (i && !(z?.t >= num(prev?.t, 0) + num(prev?.d, CANVAS_ZOOM.d))) bad.push(`canvas_zoom[${i}]: zooms go forward in time, one after the other`);
      if (!(d >= 0.2 && d <= 1)) bad.push(`canvas_zoom[${i}]: "d" = seconds 0.2..1`);
      if (!(k >= 1.05 && k <= 1.6)) bad.push(`canvas_zoom[${i}]: "k" = how much closer, 1.05..1.6`);
      if (z?.on === undefined) bad.push(`canvas_zoom[${i}]: "on" = the piece id (or ids, or "*") to zoom onto`);
      for (const on of z?.on === undefined || z.on === '*' ? [] : [].concat(z.on))
        if (!ids.has(on)) bad.push(`canvas_zoom[${i}]: "on" names ${JSON.stringify(on)}, no piece has that "id"`);
      // the zoom is one more camera stop (zoomStops): inside a move of "cam" the two would fight over the frame
      if (typeof z?.t === 'number' && Array.isArray(sp.cam)) sp.cam.forEach((s, j) => {
        if (!j || typeof s?.t !== 'number') return;
        const m0 = Math.max(num(sp.cam[j - 1]?.t, 0), s.t - num(s.move, MOVE));
        if (z.t < s.t && z.t + d > m0) bad.push(`canvas_zoom[${i}]: runs into the camera move to cam[${j}] (${m0.toFixed(2)}-${s.t.toFixed(2)} s)`);
      });
    });
  }
  if (sp.bg !== undefined && !BGS.includes(sp.bg)) bad.push(`"bg" one of ${BGS.join(', ')}`);
  // "news": true = the page of a news short (2026-12-24, chosen on stills): flat paper, Poppins headlines in navy with a turquoise
  // marker behind the *key* word, coral only for danger; the bar at the top (news_frame.py) is one layer over the whole film
  // (build_edl "news_frame"), never inside a card
  if (sp.news !== undefined && sp.news !== true) bad.push('"news" = true (the news series page) or nothing');
  if (sp.news === true && sp.look !== 'paper') bad.push('"news": true is a paper page: "look": "paper"');
  if (sp.news === true && (sp.canvas !== 'v' || sp.layout !== 'split_full' || sp.safe_h !== undefined))
    bad.push('"news": true is a 9:16 "split_full" card without "safe_h" (its page starts under the news bar: NEWS_SAFE)');
  if (sp.news === true && sp.bg !== undefined) bad.push('"news": true is flat paper: no "bg" (grid, flow and blobs belong to the other shorts)');
  if (sp.motion !== undefined && sp.motion !== 'tokens') bad.push('"motion" = "tokens" (gfx/motion_tokens.mjs) or nothing (the timings before tokens)');
  if (sp.canvas === 'v' && sp.cam === 'none') bad.push('canvas "v": the camera frames the drawing above the face box, "cam": "none" has no place there');
  if (sp.canvas === 'v' && !['split', 'split_full', 'corner', 'full'].includes(sp.layout)) bad.push('canvas "v": "layout" = "split", "split_full" (face over the bottom half), "corner" or "full" (screen only, no face)');
  if (sp.canvas !== 'v' && sp.layout !== undefined && sp.layout !== 'side') bad.push('16:9: "layout" = "side" (beside the speaker) or none (full screen)');
  if (sp.layout === 'side' && sp.cam === 'none') bad.push('layout "side": the camera fits the drawing into the field beside the speaker, "cam": "none" has no place there');
  if (sp.cam === 'none' && sp.pip !== false && sp.canvas !== 'v') {
    // no camera: the frame is the canvas, so a piece reaching into the PiP corner would sit under the face
    (sp.els || []).forEach((e, i) => {
      if (!e || FREE.includes(e.k) || e.k === 'text' || e.k === 'say' || !Number.isFinite(e.x)) return;
      const w = num(e.w, 0), h = num(e.h, 0);
      if (e.x + w > PIP_ZONE.x && e.y + h > PIP_ZONE.y && w && h) bad.push(`els[${i}] (${e.k}): reaches the face corner (x+w > ${PIP_ZONE.x} and y+h > ${PIP_ZONE.y}); move it or give "pip": false`);
    });
  }
  return bad;
}

// one row of a window or file: "~" / "~60" = a placeholder line (60 % wide), "text" = a line of text, or
// {t, mark: "ok"|"bad"|"warn", mark_at, hl, hl_at, tone}
function row(r, esc, icon, at, m = MOTION.legacy) {
  if (typeof r === 'string' && /^~\d*$/.test(r)) return `<div class="sk" style="width:${r.length > 1 ? +r.slice(1) : 70}%"></div>`;
  const o = typeof r === 'string' ? { t: r } : r;
  const mk = o.mark ? `<span class="mk ${o.mark}" style="animation:${m.mark} ${f2(num(o.mark_at, at + 0.4))}s both">${icon({ ok: 'check', bad: 'x', warn: 'triangle-alert' }[o.mark] ?? 'check')}</span>` : '';
  const hl = o.hl ? `<span class="rhl" style="background:${tone(o.tone ?? (o.mark === 'bad' ? 'bad' : 'acc'))};animation:${m.hl} ${f2(num(o.hl_at, at + 0.6))}s both"></span>` : '';
  const body = typeof o.t === 'string' && /^~\d*$/.test(o.t) ? `<div class="sk" style="width:${o.t.length > 1 ? +o.t.slice(1) : 70}%"></div>` : `<span class="rt">${esc(kt(o.t))}</span>`;
  return `<div class="row">${hl}${body}${mk}</div>`;
}

// L16b read_along: [[t, line], ...] -> per line the [from, until] spans it is lit (until = the next step, null = to the end)
const readSpans = e => {
  const out = {};
  (e.read_along ?? []).forEach(([t, i], j, a) => { (out[i] ??= []).push([t, a[j + 1]?.[0] ?? null]); });
  return out;
};
// the band behind a line while it is said: grows in on the word, fades when the next line is said (motion tokens: land / leave)
const readBand = spans => (spans ?? []).map(([t, u]) => `<span class="rhl rd" style="background:${TONES.acc};opacity:.34;animation:scgrow ${sec(F.fast)}s ${EASE.land} ${f2(t)}s both`
  + `${u === null ? '' : `,scfadeout ${sec(F.fast)}s ${EASE.leave} ${f2(u)}s forwards`}"></span>`).join('');

// a short stable id from a piece's spec (keyframes per piece need a unique name; same spec = same name, renders repeat)
const uid = e => 'u' + Math.abs([...JSON.stringify(e)].reduce((h, c) => (h * 31 + c.charCodeAt(0)) | 0, 7)).toString(36);
const OWN_HL = new Set(['term']);  // pieces whose drawer uses "hl_at" for its "hl" lines (no whole-box highlight)
const DEF_ANIM = { stamp: 'drop', line: 'fade', check: 'fade', cursor: 'fade', ring: 'fade', say: 'fade', steps: 'blur' };

// one drawer per piece kind (KINDS): (e, c) -> { inner, style } for a piece in the common box (entrance, pulse, dim, gone added
// by piece()), or { html } for a kind that draws its own box (cursor, ring, line). c = { esc, icon, at, tn }.
// A new kind = one entry here + its name in KINDS + its keys in checkScene (and README "Scena").
const idAttr = (e, esc) => (e.id ? ` data-id="${esc(e.id)}"` : '');
const winFile = (e, { esc, icon, at, m }) => {
  const head = e.k === 'win'
    ? `<div class="tb"><i></i><i></i><i></i><span class="ti">${e.icon ? icon(e.icon) : ''}${esc(e.title ?? '')}</span></div>`
    : `<div class="tb fb">${icon(e.icon ?? 'file-text')}<span class="ti">${esc(e.name ?? e.title ?? '')}</span>${e.badge ? `<span class="bdg" style="color:${tone(e.badge.tone)};border-color:${tone(e.badge.tone)};animation:${m.mark} ${f2(num(e.badge.at, at + 0.5))}s both">${esc(e.badge.text)}</span>` : ''}</div>`;
  const rd = readSpans(e);
  const rows = (e.rows ?? ['~80', '~55', '~70']).map((r, i) => {
    const h = row(r, esc, icon, at + 0.15 + i * num(e.step, m.rowStep), m);
    // no read_along on this row: drawn as before; a read row is a text row (checkScene), its band goes first in the row box
    return rd[i] ? h.replace('<div class="row">', `<div class="row">${readBand(rd[i])}`) : h;
  }).join('');
  return { inner: `${head}<div class="bd">${rows}</div>` };
};
// "set": the values a piece shows over time, stacked in one grid cell (the box is as wide as the widest, so nothing jumps);
// each value lands when it is said and leaves when the next one does, a lime flash behind every change. vals = [[t | null, html]]
const swap = (vals, m) => {
  if (vals.length < 2) return vals[0][1];
  return `<span class="sw">${vals.map(([t, h], i) => {
    const nx = vals[i + 1]?.[0], parts = [];
    if (i) parts.push(`scswin .32s ${EASE_POP} ${f2(t)}s both`);
    if (nx !== undefined) parts.push(`${m.fadeOut} ${f2(nx)}s forwards`);
    const flash = i ? `<i class="swf" style="animation:scflash .9s ${EASE_IN} ${f2(t)}s both"></i>` : '';
    return `${flash}<span class="swv"${parts.length ? ` style="animation:${parts.join(',')}"` : ''}>${h}</span>`;
  }).join('')}</span>`;
};
// "set" on a big text (Kamil 2026-12-07 long review 501.9 / 532.1 / 805.2: "żeby rzeczy się realnie pisały na bieżąco",
// "podkreślaj po prostu jakieś słowa"): each value writes itself on word by word when it is said and gets its marker once
// written, in the one cell of the swap (the box as wide as the widest value, so no other piece is covered, the lime flash
// of a change as before); the value before leaves as it starts
// the value before (and the first title's sub) is gone in 0.08 s, under the lime flash, before the next one writes on: with
// the 0.3 s fade both sat in the one cell at once, "Dwie" over a fading "Do filmu AI przejrzało" and the sub "dwie rzeczy"
// fading under the new "Dwie rzeczy" (long 2026-12-06, 94.0-94.4 s: a faded duplicate title)
export const SWAP_OUT = 'scfadeout .08s linear';
const bigSwap = (e, vals, { esc, at, tn, m }) => `<span class="sw">${vals.map(([t, raw], i) => {
  const t0 = i ? num(t, at) : at + 0.2, nx = vals[i + 1]?.[0], w = { t: raw, cps: e.cps, write: e.write };  // "write": false keeps each value whole
  const body = writeOn(w, t0, `<span class="qch" style="--qc:${tn};animation:scsweep .4s ${m.draw} ${f2(writeEnd(w, t0))}s both">${esc(raw)}</span>`);
  // "flash": false = no lime flash behind a change (a paper card: on the light page it read as an underline left unrendered,
  // orchestrator frame check S1 koszt AI 2026-12-13)
  const flash = i && e.flash !== false ? `<i class="swf" style="animation:scflash .9s ${EASE_IN} ${f2(t0)}s both"></i>` : '';
  return `${flash}<span class="swv"${nx !== undefined ? ` style="animation:${SWAP_OUT} ${f2(nx)}s forwards"` : ''}>${body}</span>`;
}).join('')}</span>`;
const setVals = (e, first, fmt) => [[null, first], ...(Array.isArray(e.set) ? e.set.map(([t, v]) => [t, fmt(v)]) : [])];
// code colouring: keywords, strings, numbers, comments (a token at a time, each escaped)
const KW = {
  sql: 'select|from|where|and|or|not|null|update|set|insert|into|values|delete|join|left|inner|on|group|by|order|limit|begin|commit|rollback|create|table|index|returning|as|in|is|for|lock|exists|primary|key|unique|transaction',
  js: 'const|let|var|function|return|if|else|for|while|await|async|new|import|from|export|class|try|catch|throw|true|false|null|undefined|of',
  py: 'def|return|if|else|elif|for|while|import|from|class|try|except|raise|True|False|None|with|as|in|not|and|or|lambda|yield|async|await',
  sh: 'git|npm|npx|node|python3?|cd|ls|echo|sudo|rm|cat|grep|curl|export|claude',
  txt: '',
};
export function codeHtml(line, lang, esc) {
  const kw = KW[lang] ?? '', ci = lang === 'sql' ? 'i' : '';
  const re = new RegExp(`(--.*$|//.*$|#.*$)|('[^']*'|"[^"]*"|\`[^\`]*\`)|\\b(\\d+(?:\\.\\d+)?)\\b${kw ? `|\\b(${kw})\\b` : ''}`, `g${ci}`);
  let out = '', last = 0;
  for (const mt of line.matchAll(re)) {
    if (mt[1] && !((lang === 'sql' && mt[1].startsWith('--')) || (['js'].includes(lang) && mt[1].startsWith('//')) || (['py', 'sh'].includes(lang) && mt[1].startsWith('#')))) continue;
    out += esc(line.slice(last, mt.index));
    const cls = mt[1] ? 'cc' : mt[2] ? 'cs' : mt[3] ? 'cn' : 'ck';
    out += `<span class="${cls}">${esc(mt[0])}</span>`;
    last = mt.index + mt[0].length;
  }
  return out + esc(line.slice(last));
}
const PIECES = {
  win: winFile,
  file: winFile,
  term: (e, { esc, at, tn, m }) => {
    const cmdAt = num(e.cmd_at, at + 0.5), typed = e.cmd.length / TYPE_CPS, outAt = num(e.out_start, num(e.out_at, cmdAt + typed + 0.35));  // out_start = the output starts; out_at = the terminal leaves (old specs: out_at alone still starts the output too)
    const rd = readSpans(e);
    const lines = (e.out ?? []).map((l, i) => `<div class="ol${(e.hl ?? []).includes(i) ? ' hot' : ''}" style="animation:${m.outLine} ${f2(outAt + i * m.lineStep)}s both">`
      + `${readBand(rd[i])}${(e.hl ?? []).includes(i) ? `<span class="rhl" style="background:${tn};animation:${m.hl} ${f2(num(e.hl_at, outAt + (e.out.length) * m.lineStep + 0.4))}s both"></span>` : ''}<span>${esc(l)}</span></div>`).join('');
    return { inner: `<div class="tb"><i></i><i></i><i></i><span class="ti">${esc(e.title ?? 'terminal')}</span></div>`
      + `<div class="bd"><div class="cl" style="min-width:${(e.prompt ?? '$').length + 1 + e.cmd.length}ch"><span class="ps">${esc(e.prompt ?? '$')}</span> <span class="cmd" style="--n:${e.cmd.length};animation:sctype ${f2(Math.max(typed, 0.1))}s steps(${Math.max(e.cmd.length, 1)}) ${f2(cmdAt)}s both">${esc(e.cmd)}</span></div>${lines}</div>` };
  },
  chip: (e, { esc, icon, tn, m }) => ({ inner: `<span class="ci" style="background:${tn}">${icon(e.icon ?? 'zap')}</span><span>${e.set ? swap(setVals(e, esc(kt(e.text)), v => esc(kt(v))), m) : esc(kt(e.text))}</span>` }),
  node: (e, { esc, icon, tn }) => {
    const s = num(e.size, 200);
    return { inner: `<div class="nt" style="width:${s}px;height:${s}px;color:${tn};border-color:${tn}">${icon(e.icon ?? 'box')}</div>${e.text ? `<div class="nl">${esc(kt(e.text))}</div>` : ''}${e.sub ? `<div class="ns">${esc(kt(e.sub))}</div>` : ''}` };
  },
  you: (e, { esc, icon }) => ({ inner: `<div class="nt you">${icon('user')}</div><div class="nl">${esc(kt(e.text ?? 'Ty'))}</div>` }),
  chat: (e, { esc, at, m }) => ({
    inner: (e.msgs ?? []).map((g, i) => {
      const t = num(g.at, at + i * num(e.step, m.chatStep)), sk = typeof g.t !== 'string' || /^~\d*$/.test(g.t);
      return `<div class="msg ${g.who === 'me' ? 'me' : 'ai'}" style="animation:${m.msg} ${f2(t)}s both">${sk ? `<div class="sk" style="width:${((g.t ?? '~').length > 1 ? +(g.t ?? '~').slice(1) : 70) * 6}px"></div>` : esc(g.t)}</div>`;
    }).join(''),
  }),
  stamp: (e, { esc, tn }) => ({ style: `color:${tn};border-color:${tn};--r:${num(e.rot, -6)}deg;`, inner: esc(e.text ?? '') }),
  // *x* accent colour; [x] band (clone test 2026-12-05, morenicksaraev1 / morensaraev / nicksaraev.daily1): serif italic words
  // in white on a block of the tone that grows in behind them 0.2 s after the line lands
  text: (e, { esc, at, tn, m, pp }) => {
    const band = `<span class="tband"><i class="tbg" style="background:${e.tone ? tn : 'var(--acc)'};animation:scgrow .4s ${m.draw} ${f2(at + 0.2)}s both"></i><em>$1</em></span>`;
    const fmt = v => esc(kt(v)).replace(/\*([^*]+)\*/g, '<b>$1</b>').replace(/\[([^\]]+)\]/g, band);
    return { style: `font-size:${num(e.size, 64)}px;color:${e.tone ? ink(e, tn, pp) : pp ? '#16181d' : '#f1f2f4'};${e.w ? '' : 'white-space:nowrap;'}`,
      inner: e.set ? swap(setVals(e, fmt(e.t), fmt), m) : fmt(e.t) };
  },
  bar: (e, { esc, at, tn }) => {
    const v = Math.min(Math.max(num(e.v, 1), 0), 1);
    return { inner: `${e.label ? `<div class="bl">${esc(kt(e.label))}</div>` : ''}<div class="tr"><div class="fl" style="width:${(v * 100).toFixed(1)}%;background:${tn};animation:scgrow ${f2(num(e.d, 1))}s cubic-bezier(.2,.8,.2,1) ${f2(at + 0.3)}s both"></div></div>` };
  },
  stat: (e, { esc, at, tn, m }) => {
    if (!e.count) return { inner: `<div class="sv" style="color:${tn}">${e.set ? swap(setVals(e, esc(e.value ?? ''), esc), m) : esc(e.value ?? '')}</div><div class="sl">${esc(kt(e.label))}</div>` };
    const c = e.count, u = uid(e), d = num(c.d, 1);  // the number counts up to its value while it is said (@property --cnt, seekable)
    return { inner: `<style>@keyframes cnt_${u}{from{--cnt:${Math.round(num(c.from, 0))}}to{--cnt:${Math.round(c.to)}}}</style>`
      + `<div class="sv cnt" data-pre="${esc(c.pre ?? '')}" data-suf="${esc(c.suf ?? '')}" style="color:${tn};animation:cnt_${u} ${f2(d)}s ${EASE_IN} ${f2(num(c.at, at + 0.2))}s both"></div><div class="sl">${esc(kt(e.label))}</div>` };
  },
  check: (e, { at, tn, m }) => {  // ring draws, tick draws, a burst ring and ten sparks fly out (deterministic angles)
    const sz = num(e.size, 120), r = sz / 2 - 6, c = (2 * Math.PI * r).toFixed(0), tk = (sz * 0.9).toFixed(0);
    const sparks = Array.from({ length: 10 }, (_, i) => {
      const a = (i * 36 + 13) * Math.PI / 180, d = sz * (0.62 + 0.09 * (i % 3));
      return `<i class="pt" style="background:${tn};--dx:${(Math.cos(a) * d).toFixed(0)}px;--dy:${(Math.sin(a) * d).toFixed(0)}px;animation:scpart .45s ${EASE_IN} ${f2(at + 0.3)}s both"></i>`;
    }).join('');
    // x_at (visual upgrade item 4, "action instead of a word"): the tick turns into an X, the mark goes red and shakes once;
    // the same two-segment path (M L M L) on both sides so CSS interpolates "d"; without x_at the card is drawn byte for byte as before
    const xa = e.x_at !== undefined ? num(e.x_at, at + 1) : null, u = uid(e), P = (x, y) => `${f2(sz * x)} ${f2(sz * y)}`;
    const xcss = xa === null ? '' : `<style>@keyframes ${u}x{to{d:path("M${P(0.33, 0.33)} L${P(0.67, 0.67)} M${P(0.67, 0.33)} L${P(0.33, 0.67)}");stroke:${TONES.bad}}}`
      + `@keyframes ${u}c{to{stroke:${TONES.bad};fill:${TONES.bad}}}@keyframes ${u}s{0%,100%{transform:none}25%{transform:translateX(-9px)}75%{transform:translateX(9px)}}</style>`;
    const tick = xa === null
      ? `<path d="M${f2(sz * 0.3)} ${f2(sz * 0.52)} L${f2(sz * 0.45)} ${f2(sz * 0.66)} L${f2(sz * 0.72)} ${f2(sz * 0.36)}" fill="none" stroke="${tn}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" style="stroke-dasharray:${tk};stroke-dashoffset:${tk};animation:scdraw .22s ${m.draw} ${f2(at + 0.26)}s forwards"/>`
      : `<path d="M${P(0.3, 0.52)} L${P(0.45, 0.66)} M${P(0.45, 0.66)} L${P(0.72, 0.36)}" fill="none" stroke="${tn}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" style="stroke-dasharray:${(sz * 1.2).toFixed(0)};stroke-dashoffset:${(sz * 1.2).toFixed(0)};animation:scdraw .22s ${m.draw} ${f2(at + 0.26)}s forwards,${u}x .32s ${EASE_POP} ${f2(xa)}s forwards"/>`;
    return { style: `width:${sz}px;height:${sz}px;`,
      inner: `${xcss}<svg viewBox="0 0 ${sz} ${sz}" width="${sz}" height="${sz}" style="overflow:visible${xa === null ? '' : `;animation:${u}s .3s ease-out ${f2(xa + 0.1)}s both`}">`
        + `<circle cx="${sz / 2}" cy="${sz / 2}" r="${r}" fill="${tn}" fill-opacity=".14" stroke="${tn}" stroke-width="7" style="stroke-dasharray:${c};stroke-dashoffset:${c};transform:rotate(-90deg);transform-origin:center;animation:scdraw .28s ${m.draw} ${f2(at)}s forwards${xa === null ? '' : `,${u}c .24s ${EASE_IN} ${f2(xa)}s forwards`}"/>`
        + `${tick}</svg>`
        + `<i class="bst" style="border-color:${tn};animation:scburst .4s ${EASE_IN} ${f2(at + 0.3)}s both"></i>${sparks}` };
  },
  cursor: (e, { esc, at, tn, m }) => {  // moves from -> to, arriving at click_at; presses; a ripple where it clicked
    const [x1, y1] = e.from, [x2, y2] = e.to, ca = num(e.click_at, at + 0.75), mv = Math.min(0.7, Math.max(0.2, ca - at - 0.05));
    const gone = e.gone !== undefined ? `,${m.fadeOut} ${f2(e.gone)}s forwards` : '';
    return { html: `<div class="p cursor"${idAttr(e, esc)} data-bb="${Math.min(x1, x2)} ${Math.min(y1, y2)} ${Math.abs(x2 - x1) + 60} ${Math.abs(y2 - y1) + 60}" style="left:0;top:0">`
      + `<i class="rip" style="left:${x2}px;top:${y2}px;border-color:${tn};animation:scrip .5s ${EASE_IN} ${f2(ca)}s both"></i>`
      + `<div class="cur" style="--fx:${x1}px;--fy:${y1}px;--tx:${x2}px;--ty:${y2}px;animation:scfade .2s ${f2(at)}s both,sccur ${f2(mv)}s ${EASE_MOVE} ${f2(ca - mv)}s both${gone}">`
      + `<svg viewBox="0 0 32 32" style="animation:scpress .18s ease-out ${f2(ca)}s"><path d="M5 3 L5 26 L11 20 L15 29 L19 27 L15 18 L23 18 Z" fill="#fff" stroke="#0c0d0f" stroke-width="2" stroke-linejoin="round"/></svg></div></div>` };
  },
  ring: (e, { esc, at, tn, m }) => {  // a hand-drawn circle around a box: one turn and a bit, the radius wobbling a few per cent
    // a flat box (a row: wider than 3x its height) gets a rough box instead, "shape": "underline" a rough underline (item 3)
    const shape = e.shape ?? autoShape(e.w, e.h);
    if (shape !== 'circle') {
      const { paths } = annotation(shape, e.x, e.y, e.w, e.h, seedOf(JSON.stringify([e.x, e.y, e.w, e.h, e._on ?? '', e.id ?? ''])), e.pad);
      const d = num(e.d, 0.6), gone = e.gone !== undefined ? `;animation:${m.fadeOut} ${f2(e.gone)}s forwards` : '', p = shape === 'box' ? num(e.pad, 14) : 0;
      const bb = shape === 'box' ? `${e.x - p} ${e.y - p} ${e.w + 2 * p} ${e.h + 2 * p}` : `${e.x} ${e.y + e.h} ${e.w} ${num(e.pad, 10) + 8}`;
      // two pen passes, each revealed along its own length (pathLength 1), the second starting before the first ends
      const strokes = paths.map((pd, i) => { const t0 = f2(at + i * d * 0.55); return `<path d="${pd}" pathLength="1" stroke="${shape === 'underline' ? `color-mix(in srgb,${tn} 45%,#fff)` : tn}"${shape === 'underline' ? ' stroke-opacity=".5"' : ''} style="stroke-width:${shape === 'underline' ? (i ? 8 : 12) : (i ? 4 : 6)};stroke-dasharray:1 2;stroke-dashoffset:1;opacity:0;`
        + `animation:scdraw ${f2(d * (i ? 0.8 : 1))}s ${m.draw} ${t0}s forwards,scon .01s linear ${t0}s forwards"/>`; }).join('');
      return { html: `<svg class="ln"${idAttr(e, esc)} data-bb="${bb}" viewBox="0 0 ${W} ${H}" style="overflow:visible${gone}">${strokes}</svg>` };
    }
    const pad = num(e.pad, 24), cx = e.x + e.w / 2, cy = e.y + e.h / 2, rx = e.w / 2 + pad, ry = e.h / 2 + pad;
    const pts = Array.from({ length: 57 }, (_, i) => {
      const a = -2.2 + (i / 50) * 2 * Math.PI, w = 1 + 0.03 * Math.sin(i * 1.7);
      return `${(cx + Math.cos(a) * rx * w).toFixed(1)} ${(cy + Math.sin(a) * ry * w * (1 + (i / 56) * 0.05)).toFixed(1)}`;
    });
    // pathLength 1: the dash is exactly the path (a length estimate was short on a flat ellipse, so the circle's end showed
    // before it was drawn, Kamil 2026-11-15 note 49 "jakby ktoś markerem zaznaczył, gdzie kółko będzie"); hidden until "at"
    // so no round cap dot shows either
    const gone = e.gone !== undefined ? `;animation:${m.fadeOut} ${f2(e.gone)}s forwards` : '';
    return { html: `<svg class="ln"${idAttr(e, esc)} data-bb="${e.x - pad} ${e.y - pad} ${e.w + 2 * pad} ${e.h + 2 * pad}" viewBox="0 0 ${W} ${H}" style="overflow:visible${gone}"><path d="M${pts.join(' L')}" pathLength="1" stroke="${tn}" style="stroke-width:7;stroke-dasharray:1 2;stroke-dashoffset:1;opacity:0;animation:scdraw ${f2(num(e.d, 0.6))}s ${m.draw} ${f2(at)}s forwards,scon .01s linear ${f2(at)}s forwards"/></svg>` };
  },
  say: (e, { esc, tn, m }) => ({  // a kinetic line: each word blurs in when it is said; *em* serif accent, [pill], ~strike~, !red!
    style: `font-size:${num(e.size, 84)}px;${e.w ? '' : 'white-space:nowrap;'}`,
    inner: e.words.map(([w, t]) => {
      const mk = /^([*[~!])(.+)([*\]~!])$/.exec(w), cls = mk ? { '*': 'em', '[': 'pill', '~': 'strk', '!': 'bad' }[mk[1]] : '', txt = mk ? mk[2] : w;
      const extra = cls === 'pill' ? `<i class="hlp" style="background:${tn};animation:scgrow .4s ${EASE_IN} ${f2(t + 0.15)}s both"></i>`
        : cls === 'strk' ? `<i class="sk2" style="animation:scgrow .25s ${m.strike} ${f2(t + 0.35)}s both"></i>` : '';
      // a word said before the card (a piece kept by "extends", t < 0) stays in the past, not clamped to 0 where it would come in again
      return `<span class="w ${cls}" style="animation:scword .3s ${EASE_IN} ${f2(t >= 0 ? Math.max(0, t - 0.03) : t - 0.03)}s both">${extra}<span>${esc(txt)}</span></span>`;
    }).join(' '),
  }),
  toggle: (e, { esc, at, tn, m }) => {  // a switch flips on at on_at: knob slides with a little overshoot, the track takes the colour
    // back_at (Kamil 2026-11-05 "ODMOWA" -> a switch that snaps back and glows red): the knob returns, the track stays red
    const on = num(e.on_at, at + 0.8), back = e.back_at !== undefined ? num(e.back_at, on + 1) : null;
    const bg = `sctgbg .2s ${m.draw} ${f2(on)}s both${back !== null ? `,sctgbad .6s ${EASE_IN} ${f2(back)}s forwards` : ''}`;
    const kn = `sctgk .25s ${EASE_POP} ${f2(on)}s both${back !== null ? `,sctgkback .3s ${EASE_POP} ${f2(back)}s forwards` : ''}`;
    // its keyframes only with back_at: a card without it is drawn byte for byte as before (motion.test golden)
    const css = back !== null ? '<style>@keyframes sctgkback{from{transform:translateX(60px)}to{transform:none}}'
      + '@keyframes sctgbad{0%{background:var(--on)}35%{background:#ff5f57;box-shadow:0 0 48px #ff5f57}100%{background:#c8423c;box-shadow:0 0 26px rgba(255,95,87,.7)}}</style>' : '';
    return { inner: `${css}<span class="tg"><i class="tgb" style="--on:${tn};animation:${bg}"></i><i class="tgk" style="animation:${kn}"></i></span>${e.text ? `<span class="tgl">${esc(kt(e.text))}</span>` : ''}` };
  },
  steps: (e, { esc, tn }) => {  // a progress pill "label N / total": the number changes and the bar grows at each step
    const st = e.steps;
    const nums = st.map(([t, n], i) => `<b class="sn" style="animation:scfade .15s ${f2(t)}s both${i + 1 < st.length ? `,scfadeout .12s ${f2(st[i + 1][0])}s forwards` : ''}">${n}</b>`).join('');
    const fills = st.map(([t, n], i) => `<i class="sf" style="background:${tn};--w0:${(((st[i - 1]?.[1]) ?? 0) / e.total * 100).toFixed(1)}%;--w1:${(n / e.total * 100).toFixed(1)}%;animation:scfill .35s ${EASE_IN} ${f2(t)}s both"></i>`).join('');
    return { inner: `<span class="stl">${esc(e.label ?? '')}</span><span class="sbox">${nums}</span><span class="stot">/ ${e.total}</span><span class="str">${fills}</span>` };
  },
  // a table with real rows (arjay: "products: 41 Red kettle 3 / 42 Blue mug 5"): rows come in one by one, a row lights up
  // ("state": bad = red, ok = green, hl = lime, off = back to plain) and a cell changes its value ("set_cell") on the word
  table: (e, { esc, icon, at, m }) => {
    const nc = e.cols.length, step = num(e.step, m.rowStep);
    const fr = e.cols.map((c, j) => Math.max(c.length, ...e.rows.map(r => r[j].length)) + 2);
    const tpl = `grid-template-columns:${fr.map(f => `${f}fr`).join(' ')}`;
    const st = {}, sc = {};
    for (const [t, r, v] of e.state ?? []) (st[r] ??= []).push([t, v]);
    for (const [t, r, c, v] of e.set_cell ?? []) (sc[`${r}.${c}`] ??= []).push([t, v]);
    const head = e.title ? `<div class="tbt">${icon(e.icon ?? 'database')}<span>${esc(e.title)}</span></div>` : '';
    const rows = e.rows.map((r, i) => {
      const lit = (st[i] ?? []).sort((a, b) => a[0] - b[0]).map(([t, v], j, a) => (v === 'off' ? '' : `<i class="tst ${v}" style="animation:scfade .25s ${EASE_IN} ${f2(t)}s both${a[j + 1] ? `,scfadeout .2s ${f2(a[j + 1][0])}s forwards` : ''}"></i>`)).join('');
      const cells = r.map((c, j) => `<span class="tc">${swap([[null, esc(c)], ...(sc[`${i}.${j}`] ?? []).sort((a, b) => a[0] - b[0]).map(([t, v]) => [t, esc(v)])], m)}</span>`).join('');
      return `<div class="trw td" style="${tpl};animation:scfade .3s ${EASE_IN} ${f2(at + 0.2 + i * step)}s both">${lit}${cells}</div>`;
    }).join('');
    return { inner: `${head}<div class="tbx"><div class="trw th" style="${tpl}">${e.cols.map(c => `<span class="tc">${esc(c)}</span>`).join('')}</div><div class="bd">${rows}</div></div>` };
  },
  // code typed line by line (monospace: a line reveals 1ch per character), coloured; "mark": [[s, line, "phrase"]] = a lime
  // marker grows under that phrase when it is said (arjay: "AND version = 5" marked on "only if the version is still 5")
  code: (e, { esc, at, m }) => {
    const lang = e.lang ?? 'sql', cps = num(e.cps, 40), typed = e.type !== false;
    let t = num(e.type_at, at + 0.3);
    const starts = e.lines.map(l => { const s0 = t; t += (typed ? Math.max(l.length / cps, 0.05) : 0) + num(e.step, typed ? 0.1 : m.rowStep); return s0; });
    const marks = {};
    for (const [mt, li, ph] of e.mark ?? []) (marks[li] ??= []).push([mt, ph]);
    const lines = e.lines.map((l, i) => {
      // a mark never runs ahead of its typed phrase (Kamil 2026-12-04: the band came before the text): it starts once the phrase is typed
      const typedAt = ph => (typed ? starts[i] + Math.max(l.indexOf(ph), 0) / cps + ph.length / cps : starts[i]);
      const band = (marks[i] ?? []).map(([mt, ph]) => `<i class="cdm" style="left:${l.indexOf(ph)}ch;width:${ph.length}ch;animation:scgrow .35s ${EASE_IN} ${f2(Math.max(mt, typedAt(ph)))}s both"></i>`).join('');
      const anim = typed ? `sctype ${f2(Math.max(l.length / cps, 0.05))}s steps(${Math.max(l.length, 1)}) ${f2(starts[i])}s both` : `${m.outLine} ${f2(starts[i])}s both`;
      // the line keeps its typed width from the start (--n ch): the card is framed at its final size, it does not grow while
      // typed and run off the frame (short "bramka" 2026-12-05, NOTES_LOG 113)
      return `<div class="cdl" style="min-width:${l.length}ch">${band}<span class="cdt" style="--n:${l.length};animation:${anim}">${codeHtml(l, lang, esc) || ' '}</span></div>`;
    }).join('');
    return { inner: `${e.title ? `<div class="cdh">${esc(e.title)}</div>` : ''}<div class="bd">${lines}</div>` };
  },
  // a metaphor object: inline library SVG coloured by the tone, or a cut-out picture; "idle" float/tilt/pulse after it lands.
  // Default = settle and hold ("none"): a prop that floats forever reads as hanging (Kamil 2026-12-05; huashu-art-motion rule:
  // the subject settles, only the environment keeps moving). Ask for "float" by name when a hover is the point.
  prop: (e, { esc, tn, at, pp }) => {
    const idle = e.idle ?? 'none';
    const loop = idle === 'none' ? '' : `animation:pr${idle} ${idle === 'pulse' ? 1.6 : 3.2}s ease-in-out ${f2(at + 0.5)}s infinite both`;
    const art = e.svg ?? `<img class="pri" src="${esc(e.img)}" alt="">`;
    // the label rides inside the act wrapper (ref lesson R44: labels travel with their prop; a sibling stayed behind when
    // the prop entered or moved)
    const label = e.label ? `<div class="prl">${esc(kt(e.label))}</div>` : '';
    const prw = `<div class="prw" style="${loop}">${art}</div>`;
    let body = `${prw}${label}`;
    if (Array.isArray(e.acts) && e.acts.length) {  // acts (gfx/prop_acts.mjs): one track on a wrapper, impacts get a burst ring
      const tr = actsTrack(e.acts, `pa${uid(e)}`), parts = partTrack(e.acts, e.can ?? propName(e.src), `.pp${uid(e)}`, `pp${uid(e)}`);
      const rings = tr.bursts.map(t => `<i class="prb" style="border-color:${tn};animation:scburst .45s ${EASE_IN} ${f2(t)}s both"></i>`).join('');
      // the rings sit in a box the size of the art, so a label under it does not push them down (pg-review phase C code-3)
      body = `<style>${tr.css}${parts}</style><div class="pra pp${uid(e)}" style="${tr.style}"><div style="position:relative">${prw}${rings}</div>${label}</div>`;
    }
    return { style: `color:${e.tone ? tn : pp ? '#16181d' : '#f1f2f4'};`, inner: body };
  },
  // "cards": [{text, icon, at?}] (2-6); "w" total width; "tilt" degrees between neighbours (default 6); card i is dealt at
  // its own "at" or at + i * "step" (0.18 s)
  phone: (e, { esc }) => {
    const W = num(e.w, PHONE.w), H = Math.round(W * PHONE.ratio), when = new Map((e.show ?? []).map(([t, i]) => [i, t]));
    const shots = (e.shots ?? []).map((u, i) => (i === 0 || when.has(i))
      ? `<img src="${esc(u)}" alt=""${i ? ` style="animation:phswipe ${PHONE.swipe_s}s ${EASE_MOVE} ${f2(when.get(i))}s both"` : ''}>` : '').join('');
    return { style: `width:${W}px;height:${H}px;`, inner: `<div class="phn" style="width:${W}px;height:${H}px"><div class="phs">${shots}</div><i class="phc"></i></div>` };
  },
  yt: (e, { esc, icon, tn, at }) => {
    const W = num(e.w, YT.w), H = Math.round(W * YT.ratio), vh = Math.round(W * 9 / 16), sa = f2(num(e.scroll_at, at + 1));
    const ys = -(vh - Math.round(H * YT.strip));  // the page scrolls until a strip of the film stays on top: the viewer sees it is under the film
    const ava = (name, src, col) => `<span class="yta" style="background:${col}">${src ? `<img src="${esc(src)}">` : esc(String(name).trim()[0].toUpperCase())}</span>`;
    const mark = t => esc(t).replace(/\*([^*]+)\*/g, `<span class="ytq" style="background:color-mix(in srgb,${tn} 28%,transparent)">$1</span>`);  // the topic the comments share
    const cols = ['#6b7c93', '#b0763a', '#4f8a5b', '#8a5b86'];
    const row = (g, i, anim) => `<div class="ytr"${anim ? ` style="animation:${anim}"` : ''}>${ava(g.name, g.avatar, g.you ? tn : cols[i % cols.length])}`
      + `<div class="ytx"><b><span>${esc(g.name)}</span>${g.likes ? `<small>\u{1F44D} ${esc(g.likes)}</small>` : ''}</b>${mark(g.t)}</div></div>`;
    let box = '', mine = '';
    if (e.t) {
      const ta = num(e.type_at, num(e.scroll_at, at + 1) + YT.scroll_s), plain = String(e.t).replace(/\*/g, ''), cps = num(e.cps, WRITE_CPS);
      const end = ta + plain.length / cps, sd = e.send_at !== undefined ? f2(num(e.send_at, end)) : null;
      let k = 0;
      const typed = esc(plain).replace(/[^\s]+/g, w => { const t = ta + k / cps; k += w.length + 1; return `<span class="wro" style="animation:scfade .12s linear ${f2(t)}s both">${w}</span>`; });
      box = `<div class="yti">${ava(e.me ?? 'Ty', null, tn)}<div class="ytf"><span class="ph swv" style="animation:scfadeout .1s ${f2(ta)}s forwards">Dodaj komentarz…</span>`
        + `<span class="swv"${sd ? ` style="animation:scfadeout .15s ${sd}s forwards"` : ''}>${typed}</span><i class="ytl" style="animation:ytline .25s ${f2(ta)}s both"></i></div></div>`;
      if (sd) mine = `<div class="yto" style="animation:ytnew .4s ease-out ${sd}s both">${row({ name: e.me ?? 'Ty', t: e.t, you: true }, 0, '')}</div>`;
    }
    const msgs = (e.msgs ?? []).map((g, i) => row(g, i, Number.isFinite(g.at) ? `scup .4s cubic-bezier(.2,.9,.2,1) ${f2(g.at)}s both` : '')).join('');
    const count = e.total ?? (e.msgs ?? []).length;
    return { style: `width:${W}px;height:${H}px;`, inner: `<div class="ytp" style="width:${W}px;height:${H}px"><div class="ytg" style="--ys:${ys}px;animation:ytscroll ${YT.scroll_s}s cubic-bezier(.4,0,.2,1) ${sa}s both">`
      + `<div class="ytv">${e.img ? `<img src="${esc(e.img)}">` : `<div class="ytpl">${icon('play')}</div>`}<div class="ytb"><i></i></div></div>`
      + `<div class="ytm"><div class="ytt">${esc(kt(e.title))}</div><div class="ytc">${ava(e.channel, e.avatar, tn)}<span class="ytn">${esc(e.channel)}</span><span class="yts">Subskrybuj</span></div>`
      + `<div class="ytk">${count ? `${esc(String(count))} ${esc(plComments(count))}` : 'Komentarze'}</div>${box}${mine}${msgs}</div></div></div>` };
  },
  fan: (e, { esc, icon, tn, at }) => {
    const cs = Array.isArray(e.cards) ? e.cards : [], n = Math.max(cs.length, 1), W = num(e.w, 940), tilt = num(e.tilt, 6);
    // tilted cards reach out past their own box: the fan is laid in 88 % of "w", centred, so the outer corners stay in it
    const cw = Math.round(W * 0.88 / (n * 0.82 + 0.18)), step = cw * 0.82, ch = Math.round(cw * 1.62), mid = (n - 1) / 2, x0 = W * 0.06;
    const longest = Math.max(4, ...cs.flatMap(c => String(c.text ?? '').split(/\s+/).map(w => w.length)));
    // the longest word fits the card width, but never under FAN_MIN px (phone floor, scene_check MIN_TEXT_PX): a longer word
    // breaks with a hyphen (soft hyphens, hyphens: manual) instead of running under the next card
    const fs = Math.max(FAN_MIN, Math.round(Math.min(cw * 0.17, (cw - 44) / (longest * 0.62)))), fit = Math.max(3, Math.floor((cw - 44) / (fs * 0.62)));
    const soft = t => esc(kt(String(t).split(' ').map(w => w.length <= fit ? w : w.match(new RegExp(`.{1,${fit - 1}}`, 'g')).join('\u0001')).join(' ')))
      .replace(/\u0001/g, '&shy;');  // break marks set on the raw words: kt() may glue a short word on with a no-break space
    const cards = cs.map((c, i) => {
      const r = (i - mid) * tilt, t = num(c.at, at + i * num(e.step, 0.18)), lift = Math.round(Math.abs(i - mid) ** 2 * cw * 0.03);
      const face = `<div class="fn" style="color:${tn};font-size:${Math.round(cw * 0.3)}px">${i + 1}</div>`
        + `<div class="fi" style="width:${Math.round(cw * 0.62)}px;height:${Math.round(cw * 0.62)}px;background:color-mix(in srgb,${tn} 14%,#fff);color:${tn}">${icon(c.icon ?? 'sparkles')}</div>`
        + `<div class="fl" style="font-size:${fs}px">${soft(c.text ?? '')}</div>`;
      const box = `left:${Math.round(x0 + i * step)}px;top:${lift}px;width:${cw}px;height:${ch}px;border-color:${tn};--r:${r}deg;z-index:${i + 1};animation:fandeal .55s ${EASE_IN} ${f2(t)}s both`;
      if (!e.flip) return `<div class="fc" style="${box}">${face}</div>`;
      // "flip" (morenicksaraev1 AHnu2aWEiX0, Kamil 2026-12-05 "jaka różnica potężna jakościowa"): dealt face down, a coloured
      // back with the big number; on its word ("flip_at") the card turns (scaleX 1 -> 0 -> 1) and shows its face
      const ft = num(c.flip_at, at + n * num(e.step, 0.18) + 0.5 + i * 0.3);
      return `<div class="fc fcf" style="${box}"><div class="fx" style="border-color:${tn};animation:fanflip .5s ${EASE_MOVE} ${f2(ft)}s both">${face}`
        + `<div class="fb" style="background:${tn};font-size:${Math.round(cw * 0.62)}px;animation:fanbackoff .01s linear ${f2(ft + 0.25)}s forwards">${i + 1}</div></div></div>`;
    }).join('');
    return { style: `width:${W}px;height:${ch + Math.round(mid ** 2 * cw * 0.03) + 30}px;`, inner: `<div class="fan">${cards}</div>` };
  },
  // a big number or word with a label under it (arjay: a red serif "0 rows", "55% got it wrong"); "set" changes it on the word
  // phase C (Kamil 2026-12-05 "teksty ... mają taką głębię jak je ludzie robią, nie są takie płaskie", K50; ref lesson R31
  // hero word): in a 9:16 scene the word has depth (a 3-step extrusion + a soft drop, .bgd) and may do the verb it says on
  // the word: "verb" grow / shrink / shake / fall / rise / sink at "verb_at" (seconds in the card)
  big: (e, { esc, at, tn, m, pp, v, nw }) => ({
    inner: `<div class="bgv${v || e.depth ? ' bgd' : ''}"${nw ? ` data-t="${esc(e.tone ?? '')}"` : ''} style="font-size:${num(e.size, 220)}px;color:${e.tone ? ink(e, tn, pp) : pp ? '#16181d' : '#f1f2f4'}${e.verb ? `;animation:kv${e.verb} ${KV_D[e.verb]}s ${KV_EASE[e.verb]} ${f2(e.verb_at)}s both` : ''}">${Array.isArray(e.set) && e.set.length ? bigSwap(e, setVals(e, e.t, v => v), { esc, at, tn, m }) : nw ? esc(e.t).replace(/\*([^*]+)\*/g, '<span class="bgm">$1</span>') : esc(e.t)}</div>`
      // the sub belongs to the first title only: it leaves with it at the first "set" swap (long 2026-12-07, Kamil review
      // 95.9 / 392.5 / 489.8: "jeden tekst zmieniasz a drugi zostawiasz na stałe", "baza notatek" written twice)
      + `${e.sub ? `<div class="bgs"${Array.isArray(e.set) && e.set.length ? ` style="animation:${SWAP_OUT} ${f2(e.set[0][0])}s forwards"` : ''}>${esc(kt(e.sub))}</div>` : ''}`,
  }),
  // "crop" [x, y, w] (parts of the screenshot width): the card shows only that detail, zoomed to the card width, so its text reads
  // on a phone (references zoom one button until its text is 40-70 px, house-style 9); "crop_at": the push-in from the whole
  // page to the detail starts then (0.8 s). Margins in % are taken from the card width, so the crop needs no image size; the
  // image sits in its own clip box (.pnv), so a negative margin never slides it over the browser bar (v5 still, 2026-12-01).
  // the card: pieces listed after it sit on top of it; "img" = a screenshot at the full card width, top aligned, the bottom cut by
  // the card (object-fit cover cut the left edge of a wide page: "tem e-Faktur" in mock v3, 2026-12-01); "title" = a browser-like bar
  panel: (e, { esc, tn }) => ({ style: `width:${num(e.w, 940)}px;height:${num(e.h, 600)}px;`,
    inner: `<div class="pnl"${e.edge ? ` style="box-shadow:0 0 0 6px ${tn},0 24px 60px rgba(20,24,30,.18)"` : ''}>`
      + `${e.title ? `<div class="pnb"><i></i><i></i><i></i><span>${esc(e.title)}</span></div>` : ''}`
      + `${e.img ? `<div class="pnv"><img class="pni" src="${esc(e.img)}" alt=""${cropStyle(e)}></div>` : ''}</div>` }),
  // header: kicker (caps, accent), serif title, accent rule drawn left to right, optional stat on the right
  // *part* of the title = serif italic in the accent (arjay "You're on the *wrong effort setting*"; short loop 2026-12-04 drew the stars)
  head: (e, { esc, at, tn, m, pp }) => {
    const w = num(e.w, 940), ink = pp ? '#16181d' : '#f1f2f4';
    // "hook": true = the title of a short as the refs draw it (Kamil 2026-12-05 "tytuł na czarno zamienić na ładnie sformatowany
    // jak na refach"): bold sans lines, the *part* on its own line in white serif italic on a tilted block of the tone.
    // "accent_at" (scene_fit.opening, 2026-12-19): the block pops in then even when the title opens the card (drawn from its
    // first frame): the first movement over the picture lands in the refs' 0.1-0.3 s (style hook.first_overlay_change_s)
    if (e.hook) {
      const body = esc(kt(e.title)).split(/\*([^*]+)\*/).map((t, i) => (!t.trim() ? '' : i % 2
        ? `<span class="hkb" style="background:${tn};animation:scpopin .35s ${m.draw} ${f2(num(e.accent_at, at + 0.15))}s both">${t.trim()}</span>` : `<span class="hkp">${t.trim()}</span>`)).join('');
      return { style: `width:${w}px;`, inner: `<div class="hkt" style="font-size:${num(e.size, 76)}px;color:${ink}">${body}</div>` };
    }
    return { style: `width:${w}px;`, inner: `<div class="hdr">${e.kicker ? `<div class="hdk" style="color:${tn}">${esc(e.kicker)}</div>` : ''}`
      + `${e.stat ? `<div class="hds" style="color:${tn}">${esc(e.stat)}${e.stat_sub ? `<small>${esc(e.stat_sub)}</small>` : ''}</div>` : ''}</div>`
      + `<div class="hdt" style="font-size:${num(e.size, 66)}px;color:${ink}">${esc(kt(e.title)).replace(/\*([^*]+)\*/g, `<em class="hda" style="color:${tn};font-family:VpLining,Georgia,'DejaVu Serif',serif;font-style:italic;font-weight:700">$1</em>`)}</div>`
      + `<i class="hdr-rule" style="background:${tn};animation:scgrow .5s ${m.draw} ${f2(at + 0.25)}s both"></i>`
      + `${e.sub ? `<div class="hdsub">${esc(kt(e.sub))}</div>` : ''}` };
  },
  // the highlighted part (*...*) gets a marker sweep left to right on "sweep_at" (default: 0.4 s after the card lands)
  quote: (e, { esc, at, tn, m, pp }) => {
    // the marker never runs ahead of its text (Kamil 2026-12-04: "najpierw idzie podkreslenie a potem tekst"): it starts once the entrance (0.4 s) is done
    // and, when the words write themselves on, once they are written
    const ha = f2(Math.max(num(e.sweep_at, at + 0.4), at + 0.4, writeEnd(e, at + 0.4))), w = num(e.w, 860);
    const body = writeOn(e, at + 0.4, esc(e.t).replace(/\*([^*]+)\*/g, `<span class="qch" style="--qc:${tn};animation:scsweep .4s ${m.draw} ${ha}s both">$1</span>`));
    return { style: `width:${w}px;`, inner: `<div class="qcm" style="color:${tn}"></div><div class="qct" style="font-size:${num(e.size, 64)}px;color:${pp ? '#16181d' : '#f1f2f4'}">${body}</div>`
      + `${e.by ? `<div class="qcb">${esc(kt(e.by))}</div>` : ''}` };
  },
  // avatar (initial in the accent), name + handle, optional kicker ("Pinned comment"), text with a swept *part*, likes,
  // and a Follow button that flips to "Following" on "follow_at" (the end card of 15 of 15 Saraev-family Shorts)
  post: (e, { esc, at, tn, m, pp }) => {
    const ha = f2(Math.max(num(e.sweep_at, at + 0.5), at + 0.5, writeEnd(e, at + 0.5))), w = num(e.w, 900), ink = pp ? '#16181d' : '#f1f2f4';
    const body = e.t ? writeOn(e, at + 0.5, esc(e.t).replace(/\*([^*]+)\*/g, `<span class="qch" style="--qc:${tn};animation:scsweep .4s ${m.draw} ${ha}s both">$1</span>`)) : '';
    const fa = e.follow_at !== undefined ? f2(num(e.follow_at, at)) : null;
    const btn = fa === null ? '' : `<span class="psb"><span class="psf" style="background:${tn};animation:scfadeout .2s ${fa}s forwards">Follow</span>`
      + `<span class="psd" style="animation:scfade .2s ${fa}s both"></span></span>`;  // "Following" from CSS: the two states share one place
    return { style: `width:${w}px;`, inner: `<div class="pst">`
      + `${e.kicker ? `<div class="psk">${esc(e.kicker)}</div>` : ''}`
      + `<div class="psh"><span class="psa" style="background:${tn}">${esc(e.name.trim()[0].toUpperCase())}</span>`
      + `<span class="psn" style="color:${ink}">${esc(e.name)}${e.handle ? `<small>${esc(e.handle)}</small>` : ''}</span>${btn}</div>`
      + `${body ? `<div class="psx" style="color:${ink}">${body}</div>` : ''}`
      + `${e.likes ? `<div class="psl">\u2665 ${esc(e.likes)}</div>` : ''}</div>` };
  },
  // a callout tag in a person's / thing's colour with a leader line to what it is about (arjay: "Sam: "Blue mug, 350 ml""
  // pointing at the row); the line starts under the tag (inside it), so the tag's width needs no measuring
  tag: (e, { esc, at, tn, m }) => {
    const fs = num(e.size, 52), wEst = e.text.length * fs * 0.55 + 56, sx = e.x + Math.round(wEst * 0.3), sy = e.y + Math.round(fs * 0.62 + 14);
    const gone = e.gone !== undefined ? `,${m.gone} ${f2(e.gone)}s forwards` : '';
    const line = Array.isArray(e.to) ? (() => {
      const [x2, y2] = e.to, len = Math.hypot(x2 - sx, y2 - sy) + 20;
      // inside the tag's own box (one DOM piece per spec piece: scene_check and soloKeys pair them by index), drawn in world px
      return `<svg class="tagl" viewBox="0 0 ${W} ${H}" style="left:${-e.x}px;top:${-e.y}px;overflow:visible${e.gone !== undefined ? `;animation:${m.fadeOut} ${f2(e.gone)}s forwards` : ''}">`
        + `<path d="M${sx} ${sy} L${x2} ${y2}" stroke="${tn}" style="stroke-width:4;stroke-dasharray:${len.toFixed(0)};stroke-dashoffset:${len.toFixed(0)};animation:scdraw .35s ${m.lineDraw} ${f2(at + 0.15)}s forwards"/>`
        + `<circle cx="${x2}" cy="${y2}" r="8" fill="${tn}" style="animation:scfade .15s ${f2(at + 0.5)}s both"/></svg>`;
    })() : '';
    return { html: `<div class="p tag"${idAttr(e, esc)} data-at="${f2(at)}"${typeof e.gone === 'number' ? ` data-gone="${f2(e.gone)}"` : ''} style="left:${e.x}px;top:${e.y}px">${line}`
      + `<div class="pi" style="font-size:${fs}px;background:${tn};animation:${m.anims[e.anim ?? 'pop']} ${f2(at)}s both${gone}">${esc(kt(e.text))}</div></div>` };
  },
  // round 2 (style/REF-shorts-arjay.md › "Gramatyka obrazu", 2026-11-16): the thought drawn, not written. A process = numbered
  // steps joined by arrows, a step lights on the word ("lit"), a dot runs to the next ("packet"), an arrow breaks ("fail");
  // arjay qH2kD: Server -> 1. db transaction -> 2. read outbox -> worker -> 3. mq, "server crashes" on the arrow
  flow: (e, { esc, icon, at, m }) => {
    const col = e.dir === 'col', sAt = e.steps.map((s, i) => num(s.at, at + i * num(e.step, 0.5)));
    // "back": [{at, from, to, text}] = the way back (fixes, a retry): a U arrow under the row draws from step "from" to step
    // "to" on the word, a dot runs it, the text sits in its bottom (NOTES_LOG 116). Step centres: 150 + i * 430 px (.fst 300,
    // .fc 130); the arrow leaves under the icon tiles, so it does not cross the labels
    const back = col ? '' : [].concat(e.back ?? []).map(b => {
      const x1 = 150 + b.from * 430, x0 = 150 + b.to * 430, y0 = 14, y1 = 104, r = 40, wide = e.steps.length * 300 + (e.steps.length - 1) * 130;
      const d = `M${x1} ${y0} L${x1} ${y1 - r} Q${x1} ${y1} ${x1 - r} ${y1} L${x0 + r} ${y1} Q${x0} ${y1} ${x0} ${y1 - r} L${x0} ${y0 + 6}`;
      const len = Math.round((y1 - y0) * 2 + (x1 - x0)), dd = num(b.d, 0.7), tn = tone(b.tone ?? 'bad');
      return `<div class="fbk" style="width:${wide}px"><svg viewBox="0 0 ${wide} 130" width="${wide}" height="130" style="overflow:visible">`
        + `<path d="${d}" fill="none" stroke="${tn}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" style="stroke-dasharray:${len};stroke-dashoffset:${len};animation:scdraw ${f2(dd)}s ${m.lineDraw} ${f2(b.at)}s forwards"/>`
        + `<g transform="translate(${x0} ${y0})"><path d="M0 -6 L-20 26 L20 26 Z" fill="${tn}" style="transform-box:fill-box;transform-origin:center top;animation:scpop .16s ${EASE_POP} ${f2(b.at + dd - 0.05)}s both"/></g></svg>`
        + `<i class="pk" style="background:${tn};color:${tn};offset-path:path('${d}');animation:scpath ${f2(dd)}s ${EASE_MOVE} ${f2(b.at + dd)}s both"></i>`
        + (b.text ? `<span class="fbt" style="left:${(x0 + x1) / 2}px;color:${tn};animation:scfade .25s ${EASE_IN} ${f2(b.at + dd * 0.5)}s both">${esc(kt(b.text))}</span>` : '') + `</div>`;
    }).join('');
    const ev = k => { const o = {}; for (const [t, i] of e[k] ?? []) (o[i] ??= []).push(t); return o; };
    const lit = ev('lit'), fail = ev('fail'), pk = ev('packet');
    return { inner: `<div class="bd${col ? ' col' : ''}">${e.steps.map((s, i) => {
      const lits = (lit[i] ?? []).map(t => `<i class="fsl" style="animation:scfade .25s ${EASE_IN} ${f2(t)}s both"></i>`).join('');
      // step_w: a narrower step, so four steps fit a 9:16 row without the camera zooming the words under 40 px
      const box = `<div class="fst" style="animation:${m.anims.pop} ${f2(sAt[i])}s both${e.step_w ? `;width:${e.step_w}px` : ''}">${lits}<div class="fsi" style="color:${tone(s.tone ?? e.tone)}">${icon(s.icon ?? 'box')}`
        + `${e.num === false ? '' : `<span class="fsn">${i + 1}</span>`}</div><div class="fsx">${esc(kt(s.text))}</div>${s.sub ? `<div class="fss">${esc(kt(s.sub))}</div>` : ''}</div>`;
      if (!i) return box;
      const c0 = Math.max(sAt[i - 1], sAt[i] - 0.25);
      const runs = (pk[i - 1] ?? []).map(t => `<i class="fcp" style="animation:scrun${col ? 'v' : ''} ${f2(num(e.packet_d, 0.6))}s ${EASE_MOVE} ${f2(t)}s both"></i>`).join('');
      const brk = (fail[i] ?? []).map(t => `<i class="fcb" style="animation:scfade .2s ${f2(t)}s both"></i><span class="fcx" style="animation:scpop .3s ${EASE_POP} ${f2(t)}s both">${icon('x')}</span>`).join('');
      return `<div class="fc"${e.step_w && !col ? ` style="width:${Math.round(e.step_w * 0.3)}px"` : ''}><i class="fcl" style="animation:scgrow${col ? 'v' : ''} .3s ${EASE_IN} ${f2(c0)}s both"></i>${runs}${brk}</div>${box}`;
    }).join('')}</div>${back}` };
  },
  // a quantity as things you can count: one tile = one answer / request / user (arjay: "144 answers, 1 tile each", waffle 55 %);
  // "show": [[s, n]] = tiles 1..n are there from s (16 x 8 x 4 x 3 grows to 144), "fill": [[s, n, tone]] = the next n turn a colour
  grid: (e, { esc, at, m }) => {
    const n = e.n, cols = num(e.cols, Math.ceil(Math.sqrt(n))), cs = num(e.cell, 40), shows = e.show ?? [[at + 0.2, n]];
    const appear = [], filled = [];
    let prev = 0;
    for (const [t, c] of shows) { const st = Math.min(0.012, 0.6 / Math.max(c - prev, 1)); for (let i = prev; i < c; i++) appear[i] = t + (i - prev) * st; prev = c; }
    let from = 0;
    for (const [t, c, tn] of e.fill ?? []) { const st = Math.min(0.012, 0.6 / Math.max(c, 1)); for (let i = from; i < from + c && i < n; i++) filled[i] = [t + (i - from) * st, tone(tn ?? 'acc')]; from += c; }
    const cells = Array.from({ length: n }, (_, i) => `<i class="gc" style="animation:scpop .2s ${EASE_POP} ${f2(appear[i] ?? at)}s both">`
      + `${filled[i] ? `<b style="background:${filled[i][1]};animation:scfade .15s ${f2(filled[i][0])}s both"></b>` : ''}</i>`).join('');
    return { inner: `${e.title ? `<div class="gtt">${esc(kt(e.title))}</div>` : ''}<div class="gg" style="grid-template-columns:repeat(${cols},${cs}px);gap:${Math.round(cs * 0.22)}px">${cells}</div>` };
  },
  // a comparison you see by length: one bar per thing ("v" 0..1, the value written at its end); with "b" two dots on one track,
  // "v" -> "b" (arjay: "asked 61 % -> built 10 %"); "lit": [[s, row]] puts the lime band behind a row on the word
  // narrower than BARS_NARROW (a short's band, w 760): the label goes above its track, so the track keeps the width (the
  // 340 + 220 px label and value columns left a 100 px bar, v8 still 2026-12-01)
  bars: (e, { esc, at, m }) => {
    const ev = {}; for (const [t, i] of e.lit ?? []) (ev[i] ??= []).push(t);
    // without "w" the box shrinks to its labels and the 1fr track column to 0 px: no bar at all (2026-11-28)
    return { style: e.w ? '' : `width:${BARS_W}px;`, inner: `${e.title ? `<div class="gtt">${esc(kt(e.title))}</div>` : ''}<div class="bd${e.w && e.w < BARS_NARROW ? ' nar' : ''}">${e.items.map((it, i) => {
      const a = num(it.at, at + 0.2 + i * num(e.step, 0.35)), tn = tone(it.tone ?? e.tone), pc = x => `${(Math.min(Math.max(x, 0), 1) * 100).toFixed(1)}%`;
      const lits = (ev[i] ?? []).map(t => `<i class="tst hl" style="animation:scfade .25s ${EASE_IN} ${f2(t)}s both"></i>`).join('');
      const track = it.b === undefined
        ? `<i class="brf" style="width:${pc(it.v)};background:${tn};animation:scgrow .6s ${EASE_IN} ${f2(a)}s both"></i>`
        : (() => { const bAt = num(it.b_at, a + 0.6), l = Math.min(it.v, it.b), r = Math.max(it.v, it.b);
          return `<i class="brd" style="left:${pc(l)};width:calc(${pc(r)} - ${pc(l)});background:${tn};transform-origin:${it.b < it.v ? 'right' : 'left'};animation:scgrow .45s ${EASE_IN} ${f2(bAt)}s both"></i>`
            + `<i class="bro" style="left:${pc(it.v)};border-color:${tn};animation:scpop .25s ${EASE_POP} ${f2(a)}s both"></i><i class="bro on" style="left:${pc(it.b)};background:${tn};border-color:${tn};animation:scpop .25s ${EASE_POP} ${f2(bAt + 0.4)}s both"></i>`; })();
      return `<div class="brw" style="animation:scfade .25s ${EASE_IN} ${f2(a - 0.1)}s both">${lits}<span class="brl">${esc(kt(it.label))}</span><span class="brt">${track}</span>`
        + `<span class="brv" style="animation:scfade .3s ${f2((it.b === undefined ? a : num(it.b_at, a + 0.6)) + 0.45)}s both">${esc(kt(it.text ?? ''))}</span></div>`;
    }).join('')}</div>` };
  },
  // time and how long something holds: ticks on top ("open", "editing...", "save"), one lane per way of doing it, a segment grows
  // from its start ("locked the whole time"); "head": [[s, x]] = a now-line that glides to x (0..1) on the word
  timeline: (e, { esc, at, m }) => {
    const pc = x => `${(Math.min(Math.max(x, 0), 1) * 100).toFixed(1)}%`, u = uid(e), hs = [...(e.head ?? [])].sort((a, b) => a[0] - b[0]);
    const ticks = (e.ticks ?? []).map((tk, i, a) => `<span class="tlk" style="left:${pc(a.length > 1 ? i / (a.length - 1) : 0)}">${esc(kt(tk))}</span>`).join('');
    const lanes = e.lanes.map((ln, li) => `<div class="tll" style="animation:scfade .25s ${f2(at + 0.2 + li * 0.3)}s both"><span class="tln">${esc(kt(ln.label))}</span><span class="tlt">`
      + (ln.segs ?? []).map((sg, j) => `<span class="tls" style="left:${pc(sg.from)};width:calc(${pc(sg.to)} - ${pc(sg.from)});background:${tone(sg.tone ?? 'warn')};animation:scgrow .6s ${EASE_IN} ${f2(num(sg.at, at + 0.5 + li * 0.3 + j * 0.3))}s both">${sg.text ? esc(kt(sg.text)) : ''}</span>`).join('')
      + `</span></div>`).join('');
    const head = hs.length ? `<style>${hs.map(([, x], k) => `@keyframes th_${u}_${k}{from{left:calc(var(--pl) + (100% - var(--pl)) * ${k ? hs[k - 1][1] : x})}to{left:calc(var(--pl) + (100% - var(--pl)) * ${x})}}`).join('')}</style>`
      + `<i class="tlh" style="animation:${hs.map(([t], k) => `th_${u}_${k} ${k ? '.6s' : '.01s'} ${EASE_MOVE} ${f2(t)}s ${k ? 'forwards' : 'both'}`).join(',')}"></i>` : '';
    // narrow (a short's panel): each lane's name goes above its track, the track takes the whole width
    const w = num(e.w, 1830), top = w < 1400;
    return { inner: `<div class="tlx${top ? ' top' : ''}" style="width:${w}px"><div class="tlr">${ticks}</div><div class="bd">${lanes}</div>${head}</div>` };
  },
  // a choice made visible (arjay: a question, options A-D, the one people pick lit, then the right one green with the share)
  quiz: (e, { esc, icon, at, m }) => {
    const rv = e.reveal, pick = {}; for (const [t, i] of e.pick ?? []) (pick[i] ??= []).push(t);
    return { inner: `${e.q ? `<div class="qq">${esc(kt(e.q))}</div>` : ''}<div class="bd">${e.opts.map((o, i) => {
      const a = at + 0.3 + i * num(e.step, 0.25), right = rv && rv.right === i;
      const lits = (pick[i] ?? []).map(t => `<i class="tst hl" style="animation:scfade .25s ${EASE_IN} ${f2(t)}s both"></i>`).join('');
      const out = rv ? (right ? `<i class="tst ok" style="animation:scfade .25s ${f2(rv.at)}s both"></i>` : '') : '';
      const dim = rv && !right ? `,scdim .4s ease-out ${f2(rv.at)}s forwards` : '';
      return `<div class="qo" style="animation:scfade .25s ${EASE_IN} ${f2(a)}s both${dim}">${lits}${out}<span class="qk">${right ? `<b style="animation:scpop .3s ${EASE_POP} ${f2(rv.at)}s both">${icon('check')}</b>` : ''}<span>${'ABCDEFGH'[i]}</span></span>`
        + `<span class="qt">${esc(kt(o))}</span>${rv?.pct?.[i] ? `<span class="qp" style="animation:scfade .3s ${f2(rv.at + 0.3)}s both">${esc(rv.pct[i])}</span>` : ''}</div>`;
    }).join('')}</div>` };
  },
  // the thing on screen as the user sees it (arjay: "Product #42", Description "Blue mug", version 5, [Save]): fields whose value
  // changes on the word ("set"), a button pressed on the word, a note that lands under it ("saved", "Stale edit detected")
  form: (e, { esc, icon, at, m }) => {
    const bt = e.button, nt = e.note;
    const fields = (e.fields ?? []).map((f, i) => `<div class="ffd" style="animation:scfade .25s ${EASE_IN} ${f2(at + 0.25 + i * 0.2)}s both"><span class="ffl">${esc(kt(f.label))}</span>`
      + `<span class="ffv">${f.set ? swap(setVals(f, esc(f.value), esc), m) : esc(f.value)}</span></div>`).join('');
    const btn = bt ? `<span class="ffb" style="background:${tone(bt.tone ?? 'lime')};animation:scfade .25s ${f2(at + 0.4)}s both${bt.press_at !== undefined ? `,scpulse .45s ${EASE_POP} ${f2(bt.press_at)}s` : ''}">${esc(kt(bt.text))}</span>` : '';
    const note = nt ? `<div class="ffn" style="color:${tone(nt.tone ?? 'ok')};animation:scpop .3s ${EASE_POP} ${f2(nt.at)}s both">${icon(nt.icon ?? 'circle-check')}<span>${esc(kt(nt.text))}</span></div>` : '';
    return { inner: `<div class="ffh">${e.icon ? icon(e.icon) : ''}<span>${esc(kt(e.title))}</span></div><div class="bd">${fields}${btn}${note}</div>` };
  },
  line: (e, { esc, at, tn, m }) => {
    const [x1, y1] = e.from, [x2, y2] = e.to, len = Math.hypot(x2 - x1, y2 - y1) * 1.3 + 40;
    const c = num(e.curve, 0.35), mx = x1 + (x2 - x1) * c, d = `M${x1} ${y1} C${mx} ${y1},${x2 - (x2 - x1) * c} ${y2},${x2} ${y2}`;
    let dx = (x2 - x1) * c, dy = 0;  // the curve ends level with its last control point; a straight vertical line has no such tangent
    if (Math.abs(dx) < 1) { dx = x2 - x1; dy = y2 - y1; }
    const ang = (Math.atan2(dy, dx) * 180 / Math.PI).toFixed(1), hat = f2(at + num(e.d, 0.7) - 0.05);
    const head = e.arrow === false ? '' : e.head === 'arrow'
      ? `<g transform="translate(${x2} ${y2}) rotate(${ang})"><path d="M4 0 L-30 -17 L-22 0 L-30 17 Z" style="fill:${tn};stroke:none;transform-box:fill-box;transform-origin:right center;animation:scpop .14s ${EASE_POP} ${hat}s both"/></g>`
      : `<circle cx="${x2}" cy="${y2}" r="9" fill="${tn}" style="animation:scfade .2s ${f2(at + num(e.d, 0.7))}s both"/>`;
    const pk = e.packet_at !== undefined ? `<i class="pk" style="background:${tn};color:${tn};offset-path:path('${d}');animation:scpath ${f2(num(e.packet_d, 0.8))}s ${EASE_MOVE} ${f2(e.packet_at)}s both"></i>` : '';
    return { html: `<svg class="ln"${idAttr(e, esc)} data-bb="${Math.min(x1, x2)} ${Math.min(y1, y2)} ${Math.abs(x2 - x1)} ${Math.abs(y2 - y1)}" viewBox="0 0 ${W} ${H}" style="overflow:visible"><path d="${d}" stroke="${tn}" style="stroke-dasharray:${len.toFixed(0)};stroke-dashoffset:${len.toFixed(0)};animation:scdraw ${f2(num(e.d, 0.7))}s ${m.lineDraw} ${f2(at)}s forwards"/>${head}</svg>${pk}` };
  },
};

// the common box of a piece: place and size, then the drawer's inner HTML wrapped in its entrance and later moves
function piece(e, esc, icon, m = MOTION.legacy, pp = false, v = false, nw = false) {
  // a 9:16 card's opening pieces are on from its first frame, their entrance and their drawer's own build (typed words, a
  // prop sliding in) already played: a card follows another with a hard cut, never a few frames of bare paper while they
  // come in (orch-reopen3-d1-blank-top; frame sheet of finale 05 2026-12-06: 2-5 empty frames at every card start although
  // each first piece came in at 0). Their acts at their own times (prop "acts", "mark_at", say words) play as before.
  const open = v && pieceAt(e) <= OPEN_S;
  const at = open ? pieceAt(e) - PLAYED_S : pieceAt(e);
  // a prop's own "enter" act at the card's start (prop_acts.mjs: it slides in from a side) is that build too: it stands
  if (open && Array.isArray(e.acts) && e.acts[0]?.do === 'enter' && num(e.acts[0].at, 0) <= OPEN_S) e = { ...e, acts: e.acts.slice(1) };  // checkCard: "enter" only as the first act
  const anim = m.anims[e.anim ?? DEF_ANIM[e.k] ?? 'up'];
  const tn = tone(e.tone);
  const drawn = PIECES[e.k]?.(e, { esc, icon, at, tn, m, pp, v, nw }) ?? { inner: '' };
  if (drawn.html !== undefined) return drawn.html;
  const style = `left:${e.x}px;top:${e.y}px;${e.w ? `width:${e.w}px;` : ''}${e.h ? `height:${e.h}px;` : ''}${drawn.style ?? ''}`;
  let inner = drawn.inner;
  // "hl_at" lights the whole box, except where the piece's own drawer times its "hl" lines with it (a terminal: D3 2026-12-05,
  // the whole dark terminal turned maroon instead of its two lines)
  if (e.hl_at !== undefined && !OWN_HL.has(e.k)) inner = `<i class="ghl" style="background:${tn};animation:scgrow .4s ${EASE_IN} ${f2(e.hl_at)}s both"></i><span class="ght">${inner}</span>`;
  if (e.strike_at !== undefined) inner += `<i class="gstrk" style="animation:scgrow .25s ${m.strike} ${f2(e.strike_at)}s both"></i>`;
  if (e.unveil !== undefined) inner = `<span class="rvl" style="display:block;animation:screveal .1s linear ${f2(e.unveil)}s both">${inner}</span>`;
  const outs = [`${anim} ${f2(at)}s both`];
  for (const t of [].concat(e.pulse_at ?? [])) outs.push(`scpulse .45s ${EASE_POP} ${f2(t)}s`);  // no fill: the entrance's end state stays
  if (e.strike_at !== undefined) outs.push(`scdimh .25s ease-out ${f2(e.strike_at + 0.1)}s forwards`);
  if (e.out_at !== undefined) outs.push(`${m.out} ${f2(e.out_at)}s forwards`);
  if (e.dim !== undefined) outs.push(`scdim .4s ease-out ${f2(e.dim)}s forwards`);
  if (e.gone !== undefined) outs.push(`${m.gone} ${f2(e.gone)}s forwards`);
  // data-at / data-gone: when it comes in and leaves, so the camera (sceneFit) keeps a piece in the picture while it is read
  const when = ` data-at="${f2(pieceAt(e))}"${typeof e.gone === 'number' ? ` data-gone="${f2(e.gone)}"` : ''}`;
  return `<div class="p ${e.k}"${idAttr(e, esc)}${when} style="${style}"><div class="pi" style="animation:${outs.join(',')}">${inner}</div></div>`;
}

// S11 "extends": a scene that goes on from an earlier one ("extends": "<its id>") starts with that scene's pieces still on at its
// end, already in their final state (typed, marked, counted), and adds its own; so a list or a diagram grows over several
// cards without coming in again each time. Every time of a kept piece is moved back by the earlier scene's "dur" plus PAST:
// times derived from "at" (a command typing at + 0.5, chat messages, rows) are not in the spec, so a piece that came in late
// must still land before 0; a seeked frame shows its final state. render.mjs and scene_check.mjs call this on the whole
// specs file; a spec without "extends" comes back as the same object (drawn byte for byte as before).
const PAST = 600;
const TIME_KEYS = ['gone', 'dim', 'click_at', 'on_at', 'back_at', 'out_at', 'out_start', 'strike_at', 'hl_at', 'packet_at', 'cmd_at', 'unveil', 'scroll_at', 'send_at'];
export function shiftPiece(e, d) {
  const add = v => (typeof v === 'number' ? +(v + d).toFixed(3) : v), s = JSON.parse(JSON.stringify(e));
  s.at = +(pieceAt(e) + d).toFixed(3);
  for (const k of TIME_KEYS) if (k in s) s[k] = add(s[k]);
  if (s.pulse_at !== undefined) s.pulse_at = Array.isArray(s.pulse_at) ? s.pulse_at.map(add) : add(s.pulse_at);
  if (Array.isArray(s.words)) s.words = s.words.map(w => (Array.isArray(w) ? [w[0], add(w[1])] : w));
  for (const k of ['steps', 'read_along']) if (Array.isArray(s[k])) s[k] = s[k].map(x => (Array.isArray(x) ? [add(x[0]), x[1]] : x));
  if (Array.isArray(s.msgs)) s.msgs = s.msgs.map(g => (g && typeof g.at === 'number' ? { ...g, at: add(g.at) } : g));
  // a row object (win / file) gets its times moved; a table row is a list of cells and stays as it is
  if (Array.isArray(s.rows)) s.rows = s.rows.map(r => (r && typeof r === 'object' && !Array.isArray(r) ? { ...r, ...(typeof r.mark_at === 'number' ? { mark_at: add(r.mark_at) } : {}),
    ...(typeof r.hl_at === 'number' ? { hl_at: add(r.hl_at) } : {}) } : r));
  for (const k of ['badge', 'count']) if (s[k] && typeof s[k].at === 'number') s[k] = { ...s[k], at: add(s[k].at) };
  // round 2 pieces: [[s, ...]] lists, times inside steps / items / fields / lanes, reveal, note, button
  if (typeof s.type_at === 'number') s.type_at = add(s.type_at);
  for (const k of ['set', 'state', 'set_cell', 'mark', 'lit', 'fail', 'packet', 'show', 'fill', 'pick', 'head']) if (Array.isArray(s[k])) s[k] = s[k].map(x => (Array.isArray(x) ? [add(x[0]), ...x.slice(1)] : x));
  const atOf = o => (o && typeof o === 'object' ? { ...o, ...(typeof o.at === 'number' ? { at: add(o.at) } : {}), ...(typeof o.b_at === 'number' ? { b_at: add(o.b_at) } : {}),
    ...(Array.isArray(o.set) ? { set: o.set.map(x => (Array.isArray(x) ? [add(x[0]), x[1]] : x)) } : {}),
    ...(Array.isArray(o.segs) ? { segs: o.segs.map(atOf) } : {}) } : o);
  if (s.k !== 'steps') for (const k of ['steps', 'items', 'fields', 'lanes']) if (Array.isArray(s[k]) && s[k].some(x => x && typeof x === 'object' && !Array.isArray(x))) s[k] = s[k].map(atOf);
  for (const k of ['reveal', 'note']) if (s[k] && typeof s[k].at === 'number') s[k] = { ...s[k], at: add(s[k].at) };
  if (s.button && typeof s.button.press_at === 'number') s.button = { ...s.button, press_at: add(s.button.press_at) };
  return s;
}
export function resolveExtends(specs) {
  const byId = new Map(specs.map(s => [s?.id, s])), done = new Map();
  const resolve = (sp, seen) => {
    if (sp?.type !== 'scene' || sp.extends === undefined) return sp;
    if (done.has(sp.id)) return done.get(sp.id);
    if (seen.includes(sp.id)) throw new Error(`"${sp.id}": scene: "extends" goes round in a circle (${[...seen, sp.id].join(' -> ')})`);
    const p = byId.get(sp.extends);
    if (!p || p.type !== 'scene' || !(p.dur > 0)) throw new Error(`"${sp.id}": scene: "extends" names ${JSON.stringify(sp.extends)}, no scene (with a "dur") has that "id"`);
    const pr = resolve(p, [...seen, sp.id]);
    // still on at its end: no "gone", no "out_at" (both take a piece off before the card ends)
    const kept = [...(pr._held ?? []), ...(pr.els ?? [])].filter(e => e && e.gone === undefined && e.out_at === undefined);
    const out = { ...sp, _held: kept.map(e => shiftPiece(e, -(pr.dur + PAST))) };
    done.set(sp.id, out);
    return out;
  };
  return specs.map(s => resolve(s, []));
}

// the pieces in the order they are drawn (DOM order; scene_check measures by this index). Beside the speaker the pieces
// stack in one column in reading order (top to bottom, then left to right), so the camera fits a tall narrow block into
// the tall narrow board and the text stays big (Kamil 2026-11-05: on a phone held sideways a wide drawing shrunk into the
// side field cannot be read; "większe i pionowo narysowane"). Kept pieces of "extends" come first: under the new ones.
// the cursors of a card are one mouse (Kamil 2026-12-05 D2: "myszka jest zacięta, są dwa kursory"): every cursor stayed to the
// end of its card, so a second one stood next to the first; a cursor without "gone" now leaves the moment the next one comes in
export function oneMouse(els) {
  const cur = els.filter(e => e.k === 'cursor').sort((a, b) => num(a.at, 0) - num(b.at, 0));
  const gone = new Map(cur.slice(0, -1).filter(e => e.gone === undefined).map(e => [e, num(cur[cur.indexOf(e) + 1].at, 0)]));
  return gone.size ? els.map(e => (gone.has(e) ? { ...e, gone: gone.get(e) } : e)) : els;
}

export function drawnEls(sp) {
  const all = oneMouse([...(sp._held ?? []), ...sp.els]);
  const col = sp.layout === 'side' && sp.canvas !== 'v' && all.every(e => !TIED.includes(e.k));
  return { els: col ? [...all].sort((a, b) => (a.y ?? 0) - (b.y ?? 0) || (a.x ?? 0) - (b.x ?? 0)) : all, col };
}


// root style: the side clip, and "no_fade_in" (the first card of a short is opaque on frame 0, as the reference shorts open)
function rootStyle(sp, side) {
  const st = [];
  if (side) st.push(`clip-path:inset(${SIDE.y}px ${W - SIDE.x - SIDE.w}px ${H - SIDE.y - SIDE.h}px ${SIDE.x}px round 48px)`);
  if (sp.no_fade_in) st.push('animation:none');
  return st.length ? ` style="${st.join(';')}"` : '';
}
export function scene(sp, esc, icon) {
  const bad = checkScene(sp);
  if (sp.extends !== undefined && !Array.isArray(sp._held)) bad.push('"extends": run resolveExtends(specs) on the specs file first');
  if (bad.length) throw new Error(`"${sp.id}": scene: ${bad.join('; ')}`);
  const safeIcon = n => { try { return icon(n); } catch { throw new Error(`"${sp.id}": no icon "${n}" in lucide-static`); } };
  const cam = sp.cam === 'none' ? null : sp.cam ?? [{ t: 0, on: '*' }];
  const side = sp.layout === 'side' && sp.canvas !== 'v', { els, col } = drawnEls(sp), pp = sp.look === 'paper', gl = sp.look === 'glow';
  const world = els.map(e => piece(e, esc, safeIcon, MOTION[sp.motion ?? 'legacy'], pp, sp.canvas === 'v', sp.news === true)).join('');
  // extra CSS only for a scene that uses it: every scene without these keys stays byte for byte as before (motion.test golden)
  const extra = (els.some(e => EXPLAIN.includes(e.k) || e.set !== undefined) ? EXPLAIN_CSS : '') + (pp ? PAPER_CSS : '') + (gl ? GLOW_CSS : '')
    + (els.some(e => e.k === 'big' && (sp.canvas === 'v' || e.depth || e.verb)) ? KINETIC_CSS : '') + (els.some(e => e.unveil !== undefined) ? REVEAL_CSS : '')
    + (els.some(e => e.k === 'text' && /\[[^\]]+\]/.test(String(e.t ?? ''))) ? BAND_CSS : '') + (els.some(e => e.k === 'fan') ? FAN_CSS : '') + (els.some(e => e.k === 'yt') ? YT_CSS : '') + (els.some(e => e.k === 'phone') ? PHONE_CSS : '') + (sp.bg === 'flow' ? FLOW_CSS : '') + (sp.news === true ? NEWS_CSS : '');  // only with a [band] / a fan / bg flow: other scenes stay byte for byte
  const grow = sp.cam === 'grow' ? ` data-growz="${num(sp.grow_zmax, GROW_ZMAX)}"${sp.grow_alone === true ? ` data-growa="${GROW_ALONE.z} ${GROW_ALONE.pad}"` : ''}`
    + (Array.isArray(sp.focus) && sp.focus.length ? ` data-focus="${esc(JSON.stringify(sp.focus.map(([t, i, d]) => ({ t, id: sp.els[i].id, d })))).replace(/"/g, '&quot;')}"` : '') : '';
  const bg = side ? `<div class="board" style="left:${SIDE.x}px;top:${SIDE.y}px;width:${SIDE.w}px;height:${SIDE.h}px"></div>`
    : sp.bg === 'blobs' ? '<div class="blobs"><i class="b1"></i><i class="b2"></i><i class="b3"></i></div>' : sp.bg === 'flow' ? FLOW_BG : '';
  const zoom = sp.canvas_zoom ? ` data-zoom="${esc(JSON.stringify(sp.canvas_zoom.map(z => ({ t: z.t, on: z.on, k: num(z.k, CANVAS_ZOOM.k), d: num(z.d, CANVAS_ZOOM.d) }))))
    .replace(/"/g, '&quot;')}"` : '';
  return `${SCENE_CSS}${extra}<div class="scene${side ? ' side' : ''}${col ? ' col' : ''}${pp ? ' paper' : ''}${sp.bg === 'grid' || sp.bg === 'flow' ? ' bggrid' : ''}${gl ? ' glow' : ''}${sp.news === true ? ' news' : ''}"${rootStyle(sp, side)}>${bg}<div class="world"${cam ? ` data-cam="${esc(JSON.stringify(cam)).replace(/"/g, '&quot;')}" data-dur="${sp.dur}"${sp.canvas === 'v' ? ' data-solo="1"' : ''}${zoom}${grow}` : ''}>${world}</div></div>`;
}

// a side column follows the newest pieces: each stop frames what came in since the stop before (cumulative "on" lists
// from the plan), so the column scrolls inside its board; framed whole, a tall stack fell to 0.5-0.7 scale and its text
// under 40 px on a phone (2026-11-08). Self-contained: render.mjs ships its source into the page like zoomStops.
export function colFollow(cam) {
  return cam.map((s, i) => {
    const p = cam[i - 1];
    if (!i || !Array.isArray(s.on) || !Array.isArray(p && p.on)) return s;
    const fresh = s.on.filter(x => !p.on.includes(x));
    return fresh.length ? { ...s, on: fresh } : s;
  });
}

// the framing of the camera stops from the measured pieces [{id, x, y, w, h, ln?, at?, gone?}] (world px), safe = the free area,
// view = the visible part in scene px or null; -> {frame(stop) -> {t, move, z, x, y, keep}, centre(on, t)}. Pure: sceneFit runs
// it in the page from its source, tests run it in Node.
export function frameStops(pieces, safe, view) {
  // the pieces being read at t (in for less than READ_HOLD s, not gone): a stop frames them too, so the camera does not cut
  // or hide a line the viewer is still reading when it moves on to the next piece (64 such pieces, 2026-11-08)
  // (+ the 0.9 s move: the camera leaves the old framing when its move to t starts)
  const READ_HOLD = 2.0, MOVE = 0.9;
  const reading = t => pieces.filter(p => !p.ln && p.at !== undefined && p.at <= t + 0.6 && p.at >= t - MOVE - READ_HOLD && !(p.gone <= t - MOVE));
  // a piece's box at t: its grown box from its verb on (sceneFit p.grow)
  // and where it stands then along its row (p.shift = [[t, dx]], piecewise linear: compose_lib composeLayout's slide)
  const dxAt = (p, t) => {
    const sh = p.shift;
    if (!Array.isArray(sh) || !sh.length || t === undefined) return 0;
    if (t <= sh[0][0]) return sh[0][1];
    for (let k = 1; k < sh.length; k++) if (t <= sh[k][0]) { const [a0, v0] = sh[k - 1], [a1, v1] = sh[k]; return a1 > a0 ? v0 + (v1 - v0) * (t - a0) / (a1 - a0) : v1; }
    return sh.at(-1)[1];
  };
  // (a grow stop is 0.05 s after its word, when compose_lib's slide ends: the camera frames the row where it then stands)
  const boxAt = (p, t) => {
    const b = p.grow && t !== undefined && t >= p.grow.at - 0.05 ? { ...p, x: p.grow.x, y: p.grow.y, w: p.grow.w, h: p.grow.h } : p, dx = dxAt(p, t);
    return dx ? { ...b, x: b.x + dx } : b;
  };
  const fit = (got0, s) => {
    const got = got0.map(p => boxAt(p, s.t));
    const x0 = Math.min(...got.map(p => p.x)), y0 = Math.min(...got.map(p => p.y));
    const x1 = Math.max(...got.map(p => p.x + p.w)), y1 = Math.max(...got.map(p => p.y + p.h));
    const pad = s.pad ?? 50, bw = x1 - x0 + 2 * pad, bh = y1 - y0 + 2 * pad;
    const z = Math.min(safe.w / bw, safe.h / bh, s.zmax ?? 1.8);
    return { t: s.t, move: s.move, z, x: (x0 + x1) / 2 - (safe.x + safe.w / 2) / z, y: (y0 + y1) / 2 - (safe.y + safe.h / 2) / z };
  };
  // a piece the framing cuts at the edge of the view is taken into the framing (a word half off the frame reads as a mistake,
  // stills 2026-11-08), while the camera stays at >= 0.85 of its zoom (text size on a phone, scene_check readProblems); what is
  // still cut then hides for that stop (soloKeys)
  const frame = s => {
    const want = s.on === undefined || s.on === '*' ? null : [].concat(s.on);
    // s.idx (cam "grow"): exactly these pieces, the ones on screen; nothing still to come is framed or read-held
    let got = s.idx ? pieces.filter((p, i) => s.idx.includes(i)) : pieces.filter(p => !want || want.includes(p.id) || reading(s.t ?? 0).includes(p)), st = fit(got, s);
    const z0 = st.z;
    for (let k = 0; view && !s.idx && k < 6; k++) {  // grow stops (idx): a piece still to come is not on screen to be cut
      const v0 = st.x + view.x / st.z, v1 = st.x + (view.x + view.w) / st.z, w0 = st.y + view.y / st.z, w1 = st.y + (view.y + view.h) / st.z;
      const cut = pieces.filter(p => !p.ln && !got.includes(p) && p.x < v1 && p.x + p.w > v0 && p.y < w1 && p.y + p.h > w0 &&
        !(p.x >= v0 - 2 && p.x + p.w <= v1 + 2 && p.y >= w0 - 2 && p.y + p.h <= w1 + 2));
      if (!cut.length) break;
      const wider = fit([...got, ...cut], s);
      if (wider.z < z0 * 0.85) break;
      got = [...got, ...cut]; st = wider;
    }
    return { ...st, keep: got.map(p => pieces.indexOf(p)) };
  };
  // canvas_zoom's target: the centre and box of the pieces it names plus those still being read at t
  const centre = (on, t) => {
    const want = on === '*' ? null : [].concat(on), got = pieces.filter(p => !want || want.includes(p.id) || reading(t).includes(p));
    const box = [Math.min(...got.map(p => p.x)), Math.min(...got.map(p => p.y)), Math.max(...got.map(p => p.x + p.w)), Math.max(...got.map(p => p.y + p.h))];
    return { cx: (box[0] + box[2]) / 2, cy: (box[1] + box[3]) / 2, box, keep: got.map(p => pieces.indexOf(p)) };
  };
  // "cam": "grow": a stop at each entrance (entrances closer than GAP s share one, framing all of them), framing the pieces on
  // screen then; the camera's move ends as the first piece of the group lands, so the room for it is made before it comes in.
  // alone ({z, pad}, "grow_alone"): a stop with one piece on screen (p.tied marks on it aside) frames it up to alone.z with
  // alone.pad px of air, so it fills the free area until the next piece comes
  // focus ([{t, id, d}], scene_fit.pace, 2026-12-19): on a spoken beat the camera closes onto the piece being said (FOCUS.z,
  // FOCUS.pad; the others the frame cuts hide for that stop) and at t + d goes back to the pieces on screen; each move FOCUS.move s.
  // A focus whose moves would run into a grow move, or onto a piece not on screen, is left out.
  // Kamil 2026-12-24 (a drawing, back, the same drawing, back: "czasami sie zapętla"; card_camera.py): the camera moves
  // only TO a piece and goes back wide once, as its last move. So one focus a card, after its last grow stop (its way back is
  // that last move), and a grow stop whose pieces already fit the framing before it holds that framing (no
  // zoom-out for a piece that fitted the frame)
  const grow = (dur, zmax, alone, focus = []) => {
    const GAP = 0.6, MV = 0.55, FOCUS = { z: 2.0, pad: 40, move: 0.35 }, on = t => pieces.map((p, i) => [p, i])
      .filter(([p]) => !p.ln && (p.at ?? 0) <= t + 1e-6 && !(p.gone !== undefined && p.gone <= t)).map(([, i]) => i);
    const ev = [...new Set(pieces.filter(p => !p.ln).flatMap(p => [p.at ?? 0, ...(p.gone !== undefined ? [p.gone] : []), ...(p.grow ? [p.grow.at] : [])]))]
      .filter(t => t >= 0 && t < dur).sort((a, b) => a - b);
    const groups = [];
    for (const t of ev) { const g = groups.at(-1); if (g && t - g[1] < GAP) g[1] = t; else groups.push([t, t]); }
    const stops = [];
    for (const [a, b] of groups) {
      const idx = on(b), last = stops.at(-1);
      const grows = pieces.some((p, i) => p.grow && idx.includes(i) && p.grow.at >= a - 1e-6 && p.grow.at <= b + 1e-6);
      if (!idx.length || (last && last.idx.join() === idx.join() && !grows)) continue;
      const t = last ? Math.min(dur, a + 0.05) : 0;
      const solo = alone && idx.filter(i => !pieces[i].tied).length === 1;
      stops.push({ t, move: last ? Math.max(0.2, Math.min(MV, t - last.t)) : undefined, idx, zmax: solo ? Math.max(zmax, alone.z) : zmax, ...(solo ? { pad: alone.pad } : {}) });
    }
    let focused = false;
    for (const f of focus) {
      const pi = pieces.findIndex(p => p.id === f.id && !p.ln), t0 = f.t - FOCUS.move, t1 = f.t + f.d;
      if (focused || pi < 0 || !on(f.t).includes(pi) || !on(t1).includes(pi) || t0 < 0 || t1 > dur) continue;
      if (stops.some(s => s.t > t0 - 0.05)) continue;  // a grow move in the way or after it: its way back would not be the last move
      const back = stops.filter(s => s.t <= f.t).at(-1);
      if (!back || (back.idx.length === 1 && back.idx[0] === pi)) continue;  // already framed alone: no move to make
      const k = stops.indexOf(back) + 1;
      stops.splice(k, 0, { t: f.t, move: FOCUS.move, idx: [pi], zmax: Math.max(zmax, FOCUS.z), pad: FOCUS.pad, focus: true },
        { ...back, t: t1, move: FOCUS.move, idx: on(t1) });
      focused = true;
    }
    if (!stops.length) return [frame({ t: 0, zmax })];
    const out = stops.map(frame);
    const k = stops.findIndex(q => q.focus);  // a close-up that hardly closes in (< 1.1x, scene_check FOCUS_ZOOM) only hides the rest
    if (k > 0 && out[k].z < out[k - 1].z * 1.1) { stops.splice(k, 2); out.splice(k, 2); }
    const inside = (p, s) => {  // the piece wholly in the free area under the framing s (soloKeys fits, no tolerance)
      const x0 = (p.x - s.x) * s.z, y0 = (p.y - s.y) * s.z;
      return x0 >= safe.x && y0 >= safe.y && x0 + p.w * s.z <= safe.x + safe.w && y0 + p.h * s.z <= safe.y + safe.h;
    };
    for (let i = 1; i < out.length; i++) {
      if (stops[i].focus || stops[i - 1].focus) continue;  // a close-up and its way back are moves of their own
      if (stops[i].idx.every(j => inside(boxAt(pieces[j], stops[i].t), out[i - 1]))) out[i] = { ...out[i], z: out[i - 1].z, x: out[i - 1].x, y: out[i - 1].y };
    }
    return out;
  };
  return { frame, centre, grow };
}

// in the page, before the first frame (render.mjs): measures the pieces as laid out (their final place, not mid-animation),
// turns every "on" stop into x, y, z that put those pieces in the middle of the free area, and starts the camera animation.
// Self-contained: its source is evaluated in the page with the sources of camKeyframes, soloKeys, zoomStops, colFollow and
// frameStops as arguments (render.mjs, scene_check.mjs).
export function sceneFit(safe, kfSrc, soloSrc, zoomSrc, followSrc, fitSrc) {
  if (!fitSrc) throw new Error('sceneFit needs the source of frameStops');  // before any page access: a missing source never frames silently
  const camKeyframes = new Function(`return ${kfSrc}`)();
  const world = document.querySelector('.scene .world');
  if (!world || !world.dataset.cam) return null;
  const cam0 = JSON.parse(world.dataset.cam), dur = +world.dataset.dur, growing = cam0 === 'grow', cam = growing ? [] : cam0;
  const pieces = [...world.querySelectorAll(':scope > .p, :scope > svg.ln')].map(el => {
    if (el.dataset.bb) { const [x, y, w, h] = el.dataset.bb.split(' ').map(Number); return { id: el.dataset.id, x, y, w, h, ln: true }; }
    // with what sticks out of it (a node's label is wider than its icon: "Księgarnia" was cut, 2026-11-08); offset geometry,
    // so an entrance animation's transform does not move the box
    let x0 = 0, y0 = 0, x1 = el.offsetWidth, y1 = el.offsetHeight, grown = null;
    for (const d of el.querySelectorAll ? el.querySelectorAll('*') : []) {
      if (!(d.offsetWidth > 0 && d.offsetHeight > 0)) continue;
      // a word written on (.wro) and its marker span (.qch) inside a big text: their inline box is the font's content area,
      // taller than the big's line-height .95, so they grew the piece and zoomed the camera out; the text block holds them
      if (d.closest && d.closest('.bgv') && d.classList && (d.classList.contains('wro') || d.classList.contains('qch'))) continue;
      // a span wrapped over two lines (a swept *part* of a quote or post) reports one box as wide as both lines: the camera
      // zoomed out to fit a box that is not there (post at 0.89 instead of 1.23, 2026-12-01); its block parent holds it anyway
      if (d.getClientRects && d.getClientRects().length > 1) continue;
      // what a clipped window scrolls (the page inside a "yt" piece): the window's own box is what shows, the page under it
      // is 1.5x taller and zoomed the camera out to 0.6 (2026-12-14)
      if (d.closest && d.closest('.ytp') && !(d.classList && d.classList.contains('ytp'))) continue;
      let x = 0, y = 0, n = d;
      for (; n && n !== el; n = n.offsetParent) { x += n.offsetLeft; y += n.offsetTop; }
      if (n !== el) continue;
      // a static centring shift (a prop's label: left 50% + translateX(-50%)) is where the box is drawn: offset geometry put
      // the label half its width right of its prop, so a labelled prop framed off centre and the camera zoomed out for room
      // it did not need (2026-12-24: a prop measured 574 px wide, drawn 424). Animated transforms stay out
      for (let a = d; a && a !== el && typeof getComputedStyle === 'function'; a = a.parentElement) {
        const tf = getComputedStyle(a).transform;
        if (!tf || tf === 'none' || (a.getAnimations && a.getAnimations().length)) continue;
        const m = new DOMMatrixReadOnly(tf);
        if (m.a === 1 && m.b === 0 && m.c === 0 && m.d === 1) { x += m.e; y += m.f; }
      }
      // a big word's "verb": "grow" scales it 1.3x about its centre (@keyframes kvgrow) and a long word runs past its box
      // (scrollWidth): the camera frames that size, or the grown word ran off the frame (D9 2026-12-05 "ODHACZONYCH")
      const big = d.classList && d.classList.contains('bgv');
      const w = big ? Math.max(d.offsetWidth, d.scrollWidth || 0) : d.offsetWidth, h = big ? Math.max(d.offsetHeight, d.scrollHeight || 0) : d.offsetHeight;
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + w); y1 = Math.max(y1, y + h);
      // a big word with "set" has one .bgv per text: the union of every grown text, from the first grow on
      if (big && typeof getComputedStyle === 'function' && /\bkvgrow\b/.test(getComputedStyle(d).animationName || '')) {
        const g = { x: x - w * 0.15, y: y - h * 0.15, w: w * 1.3, h: h * 1.3, at: parseFloat(getComputedStyle(d).animationDelay) || 0 };
        if (grown) {
          const gx = Math.min(grown.x, g.x), gy = Math.min(grown.y, g.y);
          grown = { x: gx, y: gy, w: Math.max(grown.x + grown.w, g.x + g.w) - gx, h: Math.max(grown.y + grown.h, g.y + g.h) - gy, at: Math.min(grown.at, g.at) };
        } else grown = g;
      }
    }
    const at = el.dataset.at === undefined ? undefined : +el.dataset.at, gone = el.dataset.gone === undefined ? undefined : +el.dataset.gone;
    const p = { id: el.dataset.id, x: el.offsetLeft + x0, y: el.offsetTop + y0, w: x1 - x0, h: y1 - y0, at, gone };
    // gfx/compose_lib.mjs composeLayout: a piece that slides along its row while the row fills ([[t, dx]], frameStops boxAt)
    if (el.dataset.shift) p.shift = JSON.parse(el.dataset.shift);
    // a mark placed on another piece (scene_lib TIED): the piece it marks is still alone on the card ("grow_alone")
    if (el.classList && ['cursor', 'ring', 'stamp', 'check', 'tag'].some(k => el.classList.contains(k))) p.tied = true;
    // a big word's "verb": "grow" (scale 1.3 about its centre, @keyframes kvgrow) from its verb_at on: the camera frames that
    // size from then (frameStops: a grow stop on the verb), or the grown word ran off the frame (D9 2026-12-05 "ODHACZONYCH")
    if (grown) {
      const gx0 = Math.min(p.x, el.offsetLeft + grown.x), gy0 = Math.min(p.y, el.offsetTop + grown.y);
      p.grow = { at: grown.at, x: gx0, y: gy0, w: Math.max(p.x + p.w, el.offsetLeft + grown.x + grown.w) - gx0, h: Math.max(p.y + p.h, el.offsetTop + grown.y + grown.h) - gy0 };
    }
    return p;
  });
  // what the viewer sees, in the scene's own px: the frame, or a side scene's board (its clip-path inset)
  const sc = world.parentElement, view = (() => {  // null outside a page (a test's stand-in world): no closure, no 16:9 solo
    if (!sc || typeof sc.getBoundingClientRect !== 'function' || typeof getComputedStyle !== 'function') return null;
    const sr = sc.getBoundingClientRect(), ins = (getComputedStyle(sc).clipPath.match(/inset\(([^)]*)\)/) || [])[1];
    const [it, ir, ib, il] = ins ? ins.split('round')[0].trim().split(/\s+/).map(parseFloat) : [0, 0, 0, 0];
    return { x: il, y: it, w: sr.width - il - ir, h: sr.height - it - ib };
  })();
  const col = world.parentElement && world.parentElement.classList.contains('col');
  if (col && !followSrc) throw new Error('side column: sceneFit needs the source of colFollow');
  const follow = col ? new Function(`return ${followSrc}`)()(cam) : cam;
  const fr = new Function(`return ${fitSrc}`)()(pieces, safe, view);
  if (growing && !fr.grow) throw new Error('"cam": "grow": sceneFit needs the source of frameStops with grow');
  const [az, apad] = (world.dataset.growa || '').split(' ').map(Number);
  let stops = growing ? fr.grow(dur, +world.dataset.growz || 1.5, az > 0 ? { z: az, pad: apad } : undefined, world.dataset.focus ? JSON.parse(world.dataset.focus) : [])
    : follow.map(s => (s.on !== undefined || (s.x === undefined && s.y === undefined) ? fr.frame(s) : s));
  if (world.dataset.zoom) {  // L17 canvas_zoom: one more stop per zoom, onto the centre of the pieces it names (zoomStops)
    if (!zoomSrc) throw new Error('canvas_zoom: sceneFit needs the source of zoomStops');
    const zoomStops = new Function(`return ${zoomSrc}`)();
    stops = zoomStops(stops, JSON.parse(world.dataset.zoom).map(z => ({ ...z, ...fr.centre(z.on, z.t + (z.d ?? 0)) })), view);
  }
  const st = document.createElement('style');
  st.textContent = `@keyframes cam_fit{${camKeyframes(stops, dur)}}`;
  document.head.appendChild(st);
  world.style.animation = `cam_fit ${dur}s linear both`;
  if (soloSrc && (world.dataset.solo || view)) {  // a piece cut by the edge hides for that stop (soloKeys): 9:16 against its free area, else the view
    const soloKeys = new Function(`return ${soloSrc}`)();
    const els = [...world.querySelectorAll(':scope > .p, :scope > svg.ln')];
    const v = !!world.dataset.solo;
    soloKeys(pieces, stops, dur, v ? safe : view, v ? 24 : 4, !v).forEach((keys, i) => {
      const el = els[i];
      if (!keys || !el.classList.contains('p') || el.style.animation) return;  // lines stay: a cut line reads as going on
      st.textContent += `@keyframes solo_${i}{${keys.map(([t, o]) => `${((t / dur) * 100).toFixed(3)}%{opacity:${o}}`).join('')}}`;
      el.style.animation = `solo_${i} ${dur}s linear both`;
    });
  }
  return stops;
}

// the look: near-black canvas with a faint dot grid, flat dark cards with thin borders, skeleton lines for text that does
// not need reading, colour only where the eye should go (accent, ok, bad); Montserrat for UI, a monospace for the terminal
// VpLining: the digits 0-9 of every serif stack from Noto Serif (lining figures). Georgia draws old-style figures, so "0" read
// as the letter "o" (2026-12-24); scene_check digitFontProblems fails a number set in such a font. The font: Ubuntu's
// fonts-noto-core, or any installed Noto Serif
const SCENE_CSS = `<style>
@font-face{font-family:VpLining;src:url('file:///usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf'),local('NotoSerif-Regular');font-weight:100 599;font-style:normal;unicode-range:U+0030-0039}
@font-face{font-family:VpLining;src:url('file:///usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf'),local('NotoSerif-Bold');font-weight:600 900;font-style:normal;unicode-range:U+0030-0039}
@font-face{font-family:VpLining;src:url('file:///usr/share/fonts/truetype/noto/NotoSerif-Italic.ttf'),local('NotoSerif-Italic');font-weight:100 599;font-style:italic;unicode-range:U+0030-0039}
@font-face{font-family:VpLining;src:url('file:///usr/share/fonts/truetype/noto/NotoSerif-BoldItalic.ttf'),local('NotoSerif-BoldItalic');font-weight:600 900;font-style:italic;unicode-range:U+0030-0039}
.scene{position:absolute;inset:0;overflow:hidden;background:#0c0d0f;background-image:radial-gradient(rgba(255,255,255,.055) 2px,transparent 2.5px);background-size:56px 56px;animation:scfade .35s both}
.scene.side{background:none}
.scene.col .world{display:flex;flex-direction:column;align-items:flex-start;gap:48px;padding:60px}
.scene.col .p{position:relative;left:auto!important;top:auto!important;flex:none}
.scene.col .p.file,.scene.col .p.term,.scene.col .p.win,.scene.col .p.bar,.scene.col .p.chat{max-width:640px}
.scene.col .p.text,.scene.col .p.say{max-width:640px;white-space:normal!important}
.scene.col .chip .pi{max-width:640px;white-space:normal;border-radius:44px}
.scene.side .board{position:absolute;border-radius:48px;background:rgba(12,13,15,.72);box-shadow:0 30px 90px rgba(0,0,0,.45);border:2px solid rgba(255,255,255,.08);animation:scboard .5s cubic-bezier(.2,1.3,.4,1) both}
@keyframes scboard{from{opacity:0;transform:translateX(80px) scale(.92)}to{opacity:1;transform:none}}
.scene .world{position:absolute;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0}
.scene .p{position:absolute}
.scene .pi{position:relative;width:100%;height:100%}
.scene .blobs i{position:absolute;width:1200px;height:1200px;border-radius:50%;filter:blur(110px);opacity:.30}
.scene .blobs .b1{left:-300px;top:-420px;background:var(--acc);animation:scb1 17s ease-in-out infinite alternate}
.scene .blobs .b2{left:1500px;top:200px;background:#6ea8fe;animation:scb2 21s ease-in-out infinite alternate}
.scene .blobs .b3{left:500px;top:820px;background:#a78bfa;opacity:.22;animation:scb3 15s ease-in-out infinite alternate}
.scene .ghl{position:absolute;left:-14px;right:-14px;top:10%;bottom:4%;border-radius:14px;opacity:.32;transform-origin:left;transform:rotate(-1deg)}
.scene .ght{position:relative}
.scene .gstrk{position:absolute;left:-8px;right:-8px;top:50%;height:9px;margin-top:-4px;border-radius:5px;background:#ff5f57;transform-origin:left}
.scene .check .pi{overflow:visible}
.scene .check .bst{position:absolute;inset:0;border:5px solid;border-radius:50%}
.scene .check .pt{position:absolute;left:50%;top:50%;width:14px;height:14px;margin:-7px;border-radius:50%}
.scene .cursor{width:0;height:0}
.scene .cur{position:absolute;left:0;top:0;width:76px;height:76px}
.scene .cur svg{width:76px;height:76px;transform-origin:16% 10%;filter:drop-shadow(0 8px 14px rgba(0,0,0,.5))}
.scene .rip{position:absolute;width:90px;height:90px;margin:-45px 0 0 -45px;border:6px solid;border-radius:50%}
.scene .say .pi{font-weight:800;line-height:1.15;letter-spacing:-1px;color:#f1f2f4}
.scene .say .w{position:relative;display:inline-block}
.scene .say .w>span{position:relative}
.scene .say .w.em>span{font-family:VpLining,Georgia,'DejaVu Serif',serif;font-style:italic;font-weight:700;color:var(--acc)}
.scene .say .w.bad>span{color:#ff5f57}
.scene .say .w.strk>span{opacity:.6}
.scene .say .hlp{position:absolute;left:-10px;right:-10px;top:12%;bottom:4%;border-radius:12px;opacity:.38;transform-origin:left;transform:rotate(-1deg)}
.scene .say .sk2{position:absolute;left:-4px;right:-4px;top:52%;height:9px;border-radius:5px;background:#ff5f57;transform-origin:left}
.scene .toggle .pi{display:inline-flex;align-items:center;gap:26px;width:auto;height:auto;color:#eef0f2;font-weight:700;font-size:46px;white-space:nowrap}
.scene .tg{position:relative;width:132px;height:72px;flex:none}
.scene .tgb{position:absolute;inset:0;border-radius:36px;background:#3a3e45}
.scene .tgk{position:absolute;left:8px;top:8px;width:56px;height:56px;border-radius:50%;background:#fff;box-shadow:0 4px 10px rgba(0,0,0,.4)}
.scene .steps .pi{display:inline-flex;align-items:center;gap:16px;width:auto;height:auto;padding:18px 36px 24px;background:#16181c;border:2px solid #2a2d33;border-radius:999px;color:#eef0f2;font-weight:700;font-size:44px;white-space:nowrap;overflow:hidden}
.scene .sbox{position:relative;display:inline-block;width:1.6em;height:1.2em}
.scene .sn{position:absolute;right:0;top:0;color:var(--acc)}
.scene .stot{color:#8b9096}
.scene .str{position:absolute;left:0;right:0;bottom:0;height:8px;background:#23262b}
.scene .sf{position:absolute;left:0;top:0;bottom:0}
.scene .pk{position:absolute;left:0;top:0;width:26px;height:26px;border-radius:50%;box-shadow:0 0 26px currentColor}
.scene .sv.cnt{counter-reset:cnt var(--cnt)}
.scene .sv.cnt::after{content:attr(data-pre) counter(cnt) attr(data-suf)}
.scene .win .pi,.scene .file .pi,.scene .term .pi{background:#16181c;border:2px solid #2a2d33;border-radius:22px;box-shadow:0 30px 80px rgba(0,0,0,.45);overflow:hidden}
.scene .tb{display:flex;align-items:center;gap:14px;height:80px;padding:0 28px;border-bottom:2px solid #24272c;color:#c9ccd1;font-weight:600;font-size:42px}
.scene .tb i{width:18px;height:18px;border-radius:50%;background:#ff5f57}.scene .tb i:nth-child(2){background:#febc2e}.scene .tb i:nth-child(3){background:#28c840;margin-right:14px}
.scene .tb svg{width:34px;height:34px;stroke:#9aa0a8;stroke-width:2;vertical-align:-6px;margin-right:10px}
.scene .tb .ti{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.scene .tb.fb svg{margin-right:0}
.scene .bdg{flex:none;font-size:26px;font-weight:700;padding:6px 18px;border:2px solid;border-radius:999px}
.scene .bd{padding:22px 30px 28px}
.scene .row{position:relative;display:flex;align-items:center;gap:20px;min-height:78px;padding:0 14px;margin:4px -14px;border-radius:12px}
.scene .rt{position:relative;flex:1;color:#e7e9ec;font-weight:500;font-size:46px;line-height:1.2}
.scene .sk{position:relative;height:16px;border-radius:8px;background:#2b2e34}
.scene .row .sk{flex:none}
.scene .rhl{position:absolute;inset:0;border-radius:12px;opacity:.18;transform-origin:left}
.scene .mk{position:relative;margin-left:auto;flex:none;width:48px;height:48px;border-radius:50%;display:flex;align-items:center;justify-content:center}
.scene .mk svg{width:30px;height:30px;stroke:#0c0d0f;stroke-width:3.4}
.scene .mk.ok{background:#3ecf8e}.scene .mk.bad{background:#ff5f57}.scene .mk.warn{background:#f5b84a}
.scene .term .bd{font-family:'DejaVu Sans Mono',monospace;font-size:42px;line-height:1.5;color:#d6d9de}
.scene .term .cl{white-space:pre;margin-bottom:10px}
.scene .term .ps{color:#3ecf8e}
.scene .term .cmd{display:inline-block;vertical-align:bottom;overflow:hidden;white-space:pre;color:#fff}
.scene .term .ol{position:relative;white-space:pre-wrap;padding:2px 12px;margin:0 -12px;border-radius:10px}
.scene .term .ol span{position:relative}
.scene .term .ol.hot span{color:#fff;font-weight:700}
.scene .chip .pi{display:inline-flex;align-items:center;gap:22px;width:auto;height:auto;padding:16px 34px 16px 16px;background:#16181c;border:2px solid #2a2d33;border-radius:999px;color:#eef0f2;font-weight:700;font-size:46px;white-space:nowrap}
.scene .chip .ci{width:70px;height:70px;border-radius:50%;display:flex;align-items:center;justify-content:center}
.scene .chip .ci svg{width:40px;height:40px;stroke:#0c0d0f;stroke-width:2.6}
.scene .node .pi,.scene .you .pi{display:flex;flex-direction:column;align-items:center;width:auto;height:auto}
.scene .nt{display:flex;align-items:center;justify-content:center;border:3px solid;border-radius:30%;background:#16181c}
.scene .nt svg{width:52%;height:52%;stroke:currentColor;stroke-width:2}
.scene .nt.you{width:150px;height:150px;border-radius:50%;border-color:#3a3e45;color:#c9ccd1}
.scene .nl{margin-top:20px;color:#f1f2f4;font-weight:800;font-size:44px;white-space:nowrap}
.scene .ns{margin-top:6px;color:#8b9096;font-weight:600;font-size:38px;white-space:nowrap}
.scene .chat .pi{display:flex;flex-direction:column;gap:18px}
.scene .msg{max-width:78%;padding:24px 32px;border-radius:26px;font-weight:600;font-size:42px;line-height:1.25;color:#eef0f2;background:#1d2025;border:2px solid #2a2d33}
.scene .msg.me{align-self:flex-end;background:#232a35;border-color:#2f3a4a;border-bottom-right-radius:8px}
.scene .msg.ai{align-self:flex-start;border-bottom-left-radius:8px}
.scene .stamp .pi{display:inline-block;width:auto;height:auto;padding:18px 44px;border:7px solid;border-radius:18px;font-weight:900;font-size:84px;letter-spacing:6px;background:rgba(12,13,15,.86)}
.scene .stamp{transform:rotate(var(--r))}
.scene .text .pi{font-weight:800;line-height:1.12;letter-spacing:-1px}
.scene .text b{color:var(--acc)}
.scene .bl{color:#c9ccd1;font-weight:700;font-size:40px;margin-bottom:14px}
.scene .tr{height:30px;border-radius:15px;background:#23262b;overflow:hidden}
.scene .fl{height:100%;border-radius:15px;transform-origin:left}
.scene .stat .pi{display:flex;flex-direction:column;width:auto;height:auto}
.scene .sv{font-weight:900;font-size:140px;line-height:1;letter-spacing:-3px}
.scene .sl{color:#c9ccd1;font-weight:600;font-size:46px;margin-top:10px}
.scene svg.ln{position:absolute;left:0;top:0;width:${W}px;height:${H}px;pointer-events:none}
.scene svg.ln path{fill:none;stroke-width:5;stroke-linecap:round}
@keyframes scpop{from{opacity:0;transform:scale(.6)}to{opacity:1;transform:none}}
@keyframes scup{from{opacity:0;transform:translateY(46px)}to{opacity:1;transform:none}}
@keyframes scleft{from{opacity:0;transform:translateX(-120px)}to{opacity:1;transform:none}}
@keyframes scright{from{opacity:0;transform:translateX(120px)}to{opacity:1;transform:none}}
@keyframes scdrop{0%{opacity:0;transform:scale(2.2)}60%{opacity:1;transform:scale(.94)}to{opacity:1;transform:scale(1)}}
@keyframes scfade{from{opacity:0}to{opacity:1}}
@keyframes scdim{to{opacity:.28}}
@keyframes scgone{to{opacity:0;transform:scale(.92)}}
@keyframes scgrow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes sctype{from{width:0}to{width:calc(var(--n) * 1ch)}}
@keyframes scdraw{to{stroke-dashoffset:0}}
@keyframes scon{to{opacity:1}}
@property --cnt{syntax:'<integer>';inherits:false;initial-value:0}
@keyframes scblur{from{opacity:0;filter:blur(12px);transform:translateX(24px)}to{opacity:1;filter:none;transform:none}}
@keyframes scword{from{opacity:0;filter:blur(12px);transform:translateX(24px)}to{opacity:1;filter:none;transform:none}}
@keyframes scblurout{to{opacity:0;filter:blur(8px);transform:translateY(-8px)}}
@keyframes scfadeout{to{opacity:0}}
@keyframes scdimh{to{opacity:.55}}
@keyframes scpulse{0%{transform:none}40%{transform:scale(1.09)}100%{transform:none}}
@keyframes scpart{from{opacity:1;transform:none}to{opacity:0;transform:translate(var(--dx),var(--dy)) scale(.4)}}
@keyframes scburst{from{opacity:.6;transform:scale(.6)}to{opacity:0;transform:scale(1.6)}}
@keyframes sccur{from{transform:translate(var(--fx),var(--fy))}to{transform:translate(var(--tx),var(--ty))}}
@keyframes scpress{0%{transform:none}50%{transform:scale(.86)}100%{transform:none}}
@keyframes scrip{from{opacity:.6;transform:scale(0)}to{opacity:0;transform:scale(2.4)}}
@keyframes sctgbg{to{background:var(--on)}}
@keyframes sctgk{to{transform:translateX(60px)}}
@keyframes scfill{from{width:var(--w0)}to{width:var(--w1)}}
@keyframes scpath{0%{offset-distance:0%;opacity:0}8%{opacity:1}88%{opacity:1}100%{offset-distance:100%;opacity:0}}
@keyframes scb1{to{transform:translate(160px,120px)}}
@keyframes scb2{to{transform:translate(-180px,-100px)}}
@keyframes scb3{to{transform:translate(120px,-140px)}}
</style>`;

// explainer pieces (table, code, big, tag) and "set" values: only in scenes that use them (scene())
// phase C forms: drawn only into a scene that uses them, so older scenes stay byte for byte (golden test)
const KINETIC_CSS = `<style>
.scene .bgd{text-shadow:0 3px 0 rgba(0,0,0,.14),0 6px 0 rgba(0,0,0,.10),0 9px 0 rgba(0,0,0,.07),0 22px 34px rgba(0,0,0,.24)}
@keyframes kvgrow{to{transform:scale(1.3)}}@keyframes kvshrink{to{transform:scale(.62)}}@keyframes kvrise{to{transform:translateY(-120px)}}
@keyframes kvsink{to{transform:translateY(70px) scaleY(.86)}}@keyframes kvfall{to{transform:translateY(180px) rotate(9deg);opacity:.35}}
@keyframes kvshake{0%,100%{transform:none}20%{transform:translateX(-18px)}40%{transform:translateX(16px)}60%{transform:translateX(-12px)}80%{transform:translateX(8px)}}
</style>`;
const REVEAL_CSS = '<style>@keyframes screveal{from{filter:blur(16px);opacity:.5}to{filter:none;opacity:1}}</style>';
const EXPLAIN_CSS = `<style>
.scene .prw,.scene .pra{transform-origin:50% 85%}.scene .pra{position:relative}.scene .prb{position:absolute;left:10%;top:60%;width:80%;height:40%;border:6px solid;border-radius:50%;opacity:0}.scene .prw .prs,.scene .prw .pri{display:block;width:100%;height:auto}
.scene .prl{margin-top:18px;width:max-content;max-width:900px;position:relative;left:50%;transform:translateX(-50%);text-align:center;font-size:44px;font-weight:700;line-height:1.15;white-space:nowrap}
@keyframes prfloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-14px)}}
@keyframes prtilt{0%,100%{transform:rotate(-4deg)}50%{transform:rotate(4deg)}}
@keyframes prpulse{0%,100%{transform:scale(1)}50%{transform:scale(1.05)}}
.scene .pnl{width:100%;height:100%;display:flex;flex-direction:column;background:#fff;border-radius:26px;overflow:hidden;box-shadow:0 24px 60px rgba(20,24,30,.18),0 2px 6px rgba(20,24,30,.08)}
.scene .pnb{display:flex;align-items:center;gap:10px;height:64px;padding:0 22px;background:#f1f1ee;border-bottom:1px solid #e4e3dc;font-size:34px;color:#5b616a}
.scene .pnb i{width:14px;height:14px;border-radius:50%;background:#d6d5cf}.scene .pnb span{margin-left:14px}
.scene .pst{background:#fff;border-radius:26px;padding:34px 38px;box-shadow:0 24px 60px rgba(20,24,30,.18),0 2px 6px rgba(20,24,30,.08);font-family:Inter,'DejaVu Sans',sans-serif}
.scene .psk{font-size:34px;color:#5b616a;margin-bottom:16px}.scene .psh{display:flex;align-items:center;gap:20px}
.scene .psa{width:76px;height:76px;border-radius:50%;color:#fff;font:700 38px/76px Inter,sans-serif;text-align:center;flex:none}
.scene .psn{font-weight:700;font-size:36px;display:flex;flex-direction:column;flex:1}.scene .psn small{font-weight:400;font-size:34px;color:#5b616a}
.scene .psb{position:relative;display:inline-grid}.scene .psb>span{grid-area:1/1;padding:14px 30px;border-radius:40px;font:700 34px Inter,sans-serif;text-align:center}
.scene .psf{color:#fff}.scene .psd{color:#16181d;border:3px solid #d6d5cf;background:#fff}.scene .psd::before{content:'Following'}
.scene .psx{font-size:40px;line-height:1.3;margin-top:24px;white-space:normal}.scene .psl{font-size:34px;color:#5b616a;margin-top:20px}
.scene .pnv{flex:1;min-height:0;overflow:hidden}.scene .pni{flex:none;display:block;width:100%;height:auto}
@keyframes pnzoom{from{width:100%;margin-left:0;margin-top:0}}
.scene .hkt{display:flex;flex-direction:column;align-items:center;gap:.14em;font-family:Montserrat,'DejaVu Sans',sans-serif;font-weight:800;line-height:1.1;letter-spacing:-.01em;text-align:center;white-space:normal}
.scene .hkp{text-wrap:balance}
.scene .hkb{display:inline-block;padding:.06em .34em .14em;border-radius:.16em;color:#fff;font-family:VpLining,Georgia,'DejaVu Serif',serif;font-style:italic;font-weight:700;transform:rotate(-1.5deg);box-shadow:0 .06em 0 rgba(0,0,0,.14)}
@keyframes scpopin{from{opacity:0;transform:rotate(-1.5deg) scale(.86)}to{opacity:1;transform:rotate(-1.5deg) scale(1)}}
.scene .hdr{display:flex;justify-content:space-between;align-items:flex-end}
.scene .hdk{font-weight:800;font-size:34px;letter-spacing:3px;text-transform:uppercase}
.scene .hds{font-family:VpLining,Georgia,'DejaVu Serif',serif;font-style:italic;font-size:80px;line-height:.9}
.scene .hds small{font-family:inherit;font-style:normal;font-size:32px;margin-left:8px;opacity:.8}
.scene .hdt{font-family:VpLining,Georgia,'DejaVu Serif',serif;line-height:1.1;margin-top:10px;white-space:normal}
.scene .hdr-rule{display:block;height:5px;margin-top:22px;border-radius:3px;transform-origin:left;width:100%}
.scene .hdsub{margin-top:18px;font-size:38px;color:#8a9099;white-space:normal}
/* the quote mark sits right over its text (long 2026-12-07 review 1132.5 "znaczek cytatu powinien być bliżej tekstu": 135 px
   box under a glyph ~70 px tall left a gap of a text line) */
.scene .qcm{font-family:VpLining,Georgia,'DejaVu Serif',serif;font-size:150px;line-height:.6;height:84px}
/* the mark is drawn by CSS, not a text node: its glyph box (taller than its ink) is no word over the quote's first line */
.scene .qcm::before{content:'\\201C'}
.scene .qct{font-family:VpLining,Georgia,'DejaVu Serif',serif;font-style:italic;line-height:1.18;white-space:normal}
/* the marker under a word is a light see-through tint of its tone, never the text's own colour (Kamil 2026-12-14: "podkreslasz je ta sama barwa co
   tekst ... musisz duzo jasniej i przezroczysciej", red on red and green on green merged): 45 % of the tone in white, 45 % opaque; a rough underline the same at stroke-opacity .5, the maxim marker in template.html too */
.scene .qch{--qm:color-mix(in srgb,color-mix(in srgb,var(--qc) 45%,#fff) 45%,transparent);background:linear-gradient(var(--qm),var(--qm)) no-repeat 0 88%/0% 38%;padding:0 4px}
.scene .qcb{margin-top:22px;font-weight:700;font-size:40px;color:#9aa0a8}
@keyframes scsweep{to{background-size:100% 38%}}
.scene .sw{position:relative;display:inline-grid;vertical-align:top}
.scene .sw>*{grid-area:1/1}
.scene .swf{position:absolute;inset:-4px -12px;border-radius:10px;background:#c6f135}
.scene .swv{position:relative}
@keyframes scswin{from{opacity:0;transform:translateY(-.35em) scale(1.25)}to{opacity:1;transform:none}}
@keyframes scflash{0%{opacity:0;transform:scaleX(.2)}22%{opacity:.9;transform:none}70%{opacity:.75}100%{opacity:0}}
.scene .table .pi{width:auto;height:auto;min-width:900px}
.scene .tbt{display:flex;align-items:center;gap:18px;margin-bottom:22px;font-family:'DejaVu Sans Mono',monospace;font-weight:700;font-size:50px;color:#f1f2f4}
.scene .tbt svg{width:56px;height:56px;stroke:currentColor;stroke-width:2}
.scene .tbx{background:#16181c;border:2px solid #2a2d33;border-radius:18px;overflow:hidden}
.scene .trw{position:relative;display:grid;align-items:center;column-gap:28px;padding:0 34px;min-height:96px;border-top:2px solid #24272c}
.scene .trw.th{min-height:88px;border-top:none;background:#1e2126;font-family:'DejaVu Sans Mono',monospace;font-weight:700;font-size:40px;color:#c9ccd1}
.scene .trw .tc{position:relative;font-size:46px;font-weight:500;color:#e7e9ec;white-space:nowrap}
.scene .table .bd{padding:0}
.scene .tst{position:absolute;inset:0}
.scene .tst.bad{background:rgba(229,72,77,.32);box-shadow:inset 0 0 0 4px #e5484d}
.scene .tst.ok{background:rgba(62,207,142,.26);box-shadow:inset 0 0 0 4px #3ecf8e}
.scene .tst.hl{background:rgba(198,241,53,.55)}
.scene .code .pi{width:auto;min-width:max-content;height:auto;background:#16181c;border:2px solid #2a2d33;border-radius:18px;overflow:hidden}
.scene .cdh{padding:18px 34px;border-bottom:2px solid #24272c;font-weight:700;font-size:44px;color:#9aa0a8}
.scene .code .bd{padding:30px 40px 34px;font-family:'DejaVu Sans Mono',monospace;font-size:50px;line-height:1.45;color:#e7e9ec}
.scene .cdl{position:relative;white-space:pre}
.scene .cdt{position:relative;display:inline-block;vertical-align:bottom;overflow:hidden;white-space:pre}
.scene .cdm{position:absolute;top:6%;bottom:2%;margin-left:-.25ch;padding-right:.5ch;box-sizing:content-box;border-radius:8px;background:#c6f135;opacity:.85;transform-origin:left}
.scene .ck{color:#6ea8fe;font-weight:700}.scene .cs{color:#3ecf8e}.scene .cn{color:#ff8a3d}.scene .cc{color:#8b9096;font-style:italic}
.scene .big .pi{display:flex;flex-direction:column;width:auto;height:auto}
.scene .bgv{font-family:VpLining,Georgia,'DejaVu Serif',serif;font-weight:400;line-height:.95;letter-spacing:-4px}
.scene .bgs{margin-top:16px;font-weight:700;font-size:54px;color:#c9ccd1}
.scene .tagl{position:absolute;width:${W}px;height:${H}px;pointer-events:none}.scene .tagl path{fill:none;stroke-linecap:round}
.scene .tag .pi{display:inline-block;width:auto;height:auto;padding:14px 28px;border-radius:12px;color:#111;font-weight:800;white-space:nowrap;box-shadow:0 8px 24px rgba(0,0,0,.18)}
.scene :is(.flow,.grid,.bars,.timeline,.quiz,.form) .pi{width:auto;height:auto}
.scene .flow .bd{display:flex;align-items:flex-start;padding:0}.scene .flow .bd.col{flex-direction:column;align-items:center}
.scene .fst{position:relative;display:flex;flex-direction:column;align-items:center;width:300px;padding:10px 6px 14px;border-radius:22px}
/* the lit step: a lime line under it, no tile behind it (Kamil 2026-11-23 "tlo zolte jest kompletnie bez sensu napisy wychodza
   z poza niego": a 50 % lime tile on the dark scene read as olive and the label ran past its sides) */
.scene .fsl{position:absolute;left:28%;right:28%;bottom:0;height:6px;border-radius:3px;background:#c6f135}
.scene .fsi{position:relative;display:flex;align-items:center;justify-content:center;width:150px;height:150px;border:4px solid currentColor;border-radius:30%;background:#16181c}
.scene .fsi svg{width:78px;height:78px;stroke:currentColor;stroke-width:2}
.scene .fsn{position:absolute;left:-16px;top:-16px;display:flex;align-items:center;justify-content:center;width:56px;height:56px;border-radius:50%;background:#c6f135;color:#111;font-weight:800;font-size:34px}
.scene .fsx{position:relative;margin-top:18px;font-weight:700;font-size:46px;line-height:1.15;text-align:center;color:#f1f2f4}
.scene .fss{position:relative;margin-top:6px;font-size:34px;text-align:center;color:#9aa0a8}
.scene .fc{position:relative;flex:none;width:130px;height:150px;margin-top:10px}
.scene .fbk{position:relative;height:150px}
.scene .fbk .pk{margin:-13px 0 0 -13px}
.scene .fbt{position:absolute;top:118px;transform:translateX(-50%);white-space:nowrap;font-weight:800;font-size:44px;line-height:1}
.scene .flow .col .fc{width:150px;height:90px;margin-top:0}
.scene .fcl{position:absolute;left:8px;right:8px;top:73px;height:5px;border-radius:3px;background:#8b9096;transform-origin:left}
.scene .flow .col .fcl{left:73px;right:auto;top:6px;bottom:6px;width:5px;height:auto;transform-origin:top}
.scene .fcl::after{content:'';position:absolute;right:-6px;top:-10px;border:12px solid transparent;border-left:16px solid #8b9096;border-right:0}
.scene .flow .col .fcl::after{right:-10px;top:auto;bottom:-6px;border:12px solid transparent;border-top:16px solid #8b9096;border-bottom:0}
.scene .fcp{position:absolute;left:0;top:64px;width:24px;height:24px;margin-left:-12px;border-radius:50%;background:#c6f135;box-shadow:0 0 18px #c6f135}
.scene .flow .col .fcp{left:75px;top:0;margin-top:-12px}
@keyframes scrun{0%{left:8px;opacity:0}12%{opacity:1}85%{opacity:1}100%{left:calc(100% - 8px);opacity:0}}
@keyframes scrunv{0%{top:6px;opacity:0}12%{opacity:1}85%{opacity:1}100%{top:calc(100% - 6px);opacity:0}}
@keyframes scgrowv{from{transform:scaleY(0)}to{transform:scaleY(1)}}
.scene .fcb{position:absolute;left:8px;right:8px;top:72px;height:7px;background:repeating-linear-gradient(90deg,#ff5f57 0 16px,transparent 16px 26px)}
.scene .flow .col .fcb{left:72px;right:auto;top:6px;bottom:6px;width:7px;height:auto;background:repeating-linear-gradient(180deg,#ff5f57 0 16px,transparent 16px 26px)}
.scene .fcx{position:absolute;left:50%;top:50%;width:76px;height:76px;margin:-38px 0 0 -38px;border-radius:50%;background:#ff5f57;display:flex;align-items:center;justify-content:center}
.scene .fcx svg{width:52px;height:52px;stroke:#fff;stroke-width:3.5}
.scene .gtt{margin-bottom:24px;font-family:'DejaVu Sans Mono',monospace;font-weight:700;font-size:40px;color:#c9ccd1}
.scene .gg{display:grid}
.scene .gc{position:relative;display:block;aspect-ratio:1;border-radius:22%;background:#3a3d43;overflow:hidden}
.scene .gc b{position:absolute;inset:0}
.scene .bars .bd,.scene .quiz .bd,.scene .form .bd{padding:0}
/* label and value columns at least 340 / 220 px and as wide as their text: a longer label ran under its track and the value
   wrapped a word a line (long 2026-12-07 review 264.9, "AI przytakuje na stwierdzenia" under the red bar) */
.scene .brw{position:relative;display:grid;grid-template-columns:minmax(340px,max-content) 1fr minmax(220px,max-content);align-items:center;column-gap:30px;min-height:104px;padding:0 20px;border-radius:14px}
.scene .bd.nar .brw{grid-template-columns:1fr auto;row-gap:8px;padding:14px 20px}.scene .bd.nar .brl{grid-column:1/-1}
.scene .brl{position:relative;font-weight:700;font-size:46px;color:#f1f2f4;white-space:nowrap}
.scene .brt{position:relative;height:40px;border-radius:20px;background:#2a2d33}
.scene .brf,.scene .brd{position:absolute;left:0;top:0;bottom:0;border-radius:20px;transform-origin:left}
.scene .brd{top:16px;bottom:16px}
.scene .bro{position:absolute;top:50%;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:6px solid;background:#16181c;box-sizing:border-box}
.scene .brv{position:relative;font-family:VpLining,Georgia,'DejaVu Serif',serif;font-size:54px;color:#f1f2f4;text-align:right}
.scene .tlx{--pl:330px;position:relative;box-sizing:border-box;padding-left:var(--pl)}.scene .tlx.top{--pl:0px}
.scene .tlr{position:relative;height:80px;margin-bottom:10px}
.scene .tlk{position:absolute;top:0;transform:translateX(-50%);font-family:'DejaVu Sans Mono',monospace;font-size:46px;color:#9aa0a8;white-space:nowrap}
.scene .tlk:first-child{transform:none}.scene .tlk:last-child{transform:translateX(-100%)}
.scene .timeline .bd{padding:0}
.scene .tll{position:relative;display:flex;align-items:center;height:140px}.scene .tlx.top .tll{height:200px;padding-top:60px;box-sizing:border-box}
.scene .tln{position:absolute;left:-330px;width:300px;font-weight:700;font-size:50px;color:#f1f2f4}.scene .tlx.top .tln{left:0;top:0;width:auto}
.scene .tlt{position:relative;flex:1;height:8px;border-radius:4px;background:#3a3d43}
.scene .tls{position:absolute;top:-30px;height:84px;margin-top:-8px;border-radius:12px;transform-origin:left;display:flex;align-items:center;padding:0 22px;box-sizing:border-box;font-weight:800;font-size:46px;color:#111;white-space:nowrap;overflow:hidden}
.scene .tlh{position:absolute;top:60px;bottom:-10px;width:5px;margin-left:-2px;background:#ff5f57;border-radius:3px}
.scene .qq{max-width:1500px;margin-bottom:30px;font-weight:800;font-size:56px;line-height:1.2;color:#f1f2f4}
.scene .qo{position:relative;display:flex;align-items:center;gap:30px;min-height:110px;margin-top:14px;padding:0 30px;border:3px solid #2a2d33;border-radius:18px;background:#16181c;max-width:1500px}
.scene .qk{position:relative;flex:none;display:flex;align-items:center;justify-content:center;width:64px;height:64px;border-radius:12px;background:#2a2d33;color:#f1f2f4;font-weight:800;font-size:36px}
.scene .qk b{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;border-radius:12px;background:#3ecf8e}.scene .qk b svg{width:44px;height:44px;stroke:#fff;stroke-width:3.5}
.scene .qt{position:relative;flex:1;font-size:44px;line-height:1.25;color:#e7e9ec}
.scene .qp{position:relative;font-family:VpLining,Georgia,'DejaVu Serif',serif;font-size:52px;color:#f1f2f4}
.scene .form .pi{min-width:760px;background:#16181c;border:2px solid #2a2d33;border-radius:22px;overflow:hidden}
.scene .ffh{display:flex;align-items:center;gap:18px;padding:26px 36px;border-bottom:2px solid #24272c;font-weight:800;font-size:48px;color:#f1f2f4}
.scene .ffh svg{width:52px;height:52px;stroke:currentColor;stroke-width:2}
.scene .form .bd{padding:26px 36px 34px}
.scene .ffd{margin-bottom:26px}
.scene .ffl{display:block;margin-bottom:10px;font-size:34px;color:#9aa0a8}
.scene .ffv{display:block;padding:16px 22px;border:2px solid #2a2d33;border-radius:12px;font-size:44px;color:#f1f2f4}
.scene .ffb{display:inline-block;padding:16px 40px;border-radius:12px;font-weight:800;font-size:42px;color:#111}
.scene .ffn{display:flex;align-items:center;gap:14px;margin-top:24px;font-weight:800;font-size:40px}.scene .ffn svg{width:46px;height:46px;stroke:currentColor;stroke-width:2.5}
</style>`;

// "look": "paper\" (style/REF-shorts-arjay.md): a warm off-white page, white cards with hairline borders, near-black ink, one lime
// marker; a terminal stays dark (it is a real terminal). Only in a scene with the key.
// the news page (sp.news): after PAPER_CSS, so it wins; colours = style/themes/news.json
const NEWS_CSS = `<style>
.scene.paper.news{background:#FAFAF8;background-image:none}
.scene.news .bgv,.scene.news .bgv.bgd{font-family:Poppins,Montserrat,'DejaVu Sans',sans-serif;font-weight:800;letter-spacing:-.01em;line-height:1.4;text-shadow:none}
.scene.news .bgv:not([data-t="coral"]){color:#06101A!important}
.scene.news .bgm{background:#22D3EE;padding:0 .12em;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.scene.news .hkt,.scene.news .hkp{font-family:Poppins,Montserrat,'DejaVu Sans',sans-serif;font-weight:800;color:#06101A!important;line-height:1.4}
.scene.news .hkt{display:block;text-align:left}.scene.news .hkp,.scene.news .hkb{display:inline;margin-right:.25em}
.scene.news .hkb{background:#22D3EE!important;color:#06101A;font-family:Poppins,Montserrat,'DejaVu Sans',sans-serif;font-style:normal;font-weight:800;transform:none;box-shadow:none;border-radius:0}
.scene.news .fsn{background:#22D3EE!important;color:#06101A!important}
.scene.news .prl{color:#0E1E2A!important}
</style>`;
const PAPER_CSS = `<style>
.scene.paper{background:#f4f3ee;background-image:none}
/* a prop's label on paper in navy ink: turquoise words on off-white were hard to read */
.scene.paper .prl{color:#0E1E2A!important;font-size:50px}
/* the small words of a paper card at 48-50 px: at a 9:16 camera of 0.8-0.87 they stay >= 40 px on the frame */
.scene.paper .nl{font-size:50px}.scene.paper .gtt{font-size:48px}.scene.paper .bl{font-size:48px}
/* paper beside the speaker (long 2026-12-06 stills): the dark see-through board under paper ink made the sub and the
   outlines dark on dark; the paper look gets a paper board, see-through (Kamil 2026-12-06 on the long DRY: "jak pokazujesz
   po mojej stronie cos to zaaplikuj przezroczystosc dla okienka"): .76 lets the room show and keeps the ink on light */
.scene.side.paper .board{background:rgba(244,243,238,.76);border-color:rgba(22,24,29,.10)}
/* ... and the paper sheet itself (.scene.paper, clipped to the board) must not cover it again: only the board's .76 */
.scene.side.paper{background-color:transparent}
.scene.paper.bggrid{background-image:linear-gradient(#e6e5de 1.5px,transparent 1.5px),linear-gradient(90deg,#e6e5de 1.5px,transparent 1.5px);background-size:26px 26px}
.scene.paper .win .pi,.scene.paper .file .pi,.scene.paper .code .pi,.scene.paper .tbx{background:#fff;border:2px solid #e2e0d8;border-radius:16px;box-shadow:0 14px 40px rgba(40,36,20,.08)}
.scene.paper .tb{border-bottom-color:#ecebe4;color:#2a2c31}.scene.paper .tb svg{stroke:#6b6f76}
.scene.paper .rt{color:#1d1f24}.scene.paper .sk{background:#e6e4dc}
.scene.paper .rhl{opacity:.32}
.scene.paper .chip .pi,.scene.paper .steps .pi{background:#fff;border-color:#e2e0d8;color:#16181d}
.scene.paper .nt{background:#fff}.scene.paper .nt.you{border-color:#cfcdc4;color:#3a3d43}
.scene.paper .nl{color:#16181d}.scene.paper .ns{color:#6b6f76}
.scene.paper .msg{background:#fff;border-color:#e2e0d8;color:#1d1f24}.scene.paper .msg.me{background:#e8f0fe;border-color:#c9dbf7}
.scene.paper .stamp .pi{background:rgba(244,243,238,.94)}
.scene.paper .say .pi{color:#16181d}
.scene.paper .toggle .pi{color:#16181d}.scene.paper .tgb{background:#d9d7cf}
.scene.paper .stot{color:#6b6f76}.scene.paper .str{background:#e6e4dc}
.scene.paper .bl{color:#3a3d43}.scene.paper .tr{background:#e6e4dc}.scene.paper .sl{color:#4a4e55}
.scene.paper .mk svg{stroke:#fff}
.scene.paper .cur svg{filter:drop-shadow(0 6px 10px rgba(0,0,0,.25))}
.scene.paper .tbt{color:#16181d}
.scene.paper .trw{border-top-color:#ecebe4}.scene.paper .trw.th{background:#f0efe9;color:#2a2c31}.scene.paper .trw .tc{color:#1d1f24}
.scene.paper .cdh{border-bottom-color:#ecebe4;color:#6b6f76}
.scene.paper .code .bd{color:#1d1f24}
.scene.paper .ck{color:#1f4fd1}.scene.paper .cs{color:#16884a}.scene.paper .cn{color:#c2410c}.scene.paper .cc{color:#8b9096}
.scene.paper .bgs{color:#3a3d43}
.scene.paper .fsi,.scene.paper .bro{background:#fff}.scene.paper .fsx{color:#16181d}.scene.paper .fss{color:#6b6f76}
.scene.paper .fcl{background:#3a3d43}.scene.paper .fcl::after{border-left-color:#3a3d43}.scene.paper .flow .col .fcl::after{border-left-color:transparent;border-top-color:#3a3d43}
.scene.paper .gtt{color:#3a3d43}.scene.paper .gc{background:#dddbd2}
.scene.paper .brl,.scene.paper .brv,.scene.paper .tln,.scene.paper .qq,.scene.paper .qp{color:#16181d}.scene.paper .brt,.scene.paper .tlt{background:#e6e4dc}
.scene.paper .tlk{color:#6b6f76}
.scene.paper .qo{background:#fff;border-color:#e2e0d8}.scene.paper .qk{background:#f0efe9;color:#16181d}.scene.paper .qt{color:#1d1f24}
.scene.paper .form .pi{background:#fff;border-color:#e2e0d8;box-shadow:0 14px 40px rgba(40,36,20,.08)}.scene.paper .ffh{border-bottom-color:#ecebe4;color:#16181d}
.scene.paper .ffl{color:#6b6f76}.scene.paper .ffv{border-color:#e2e0d8;color:#16181d}
.scene.paper .term .pi{box-shadow:0 14px 40px rgba(40,36,20,.18)}
</style>`;

// "look": "glow" (Kamil 2026-11-23, drawing engines A + B merged): our underline-lit flow and big labels on a navy gradient with a
// faint grid; every node a round glowing disc in its own colour (blue, coral, green, violet), arrows dashed and marching in the
// colour of the node they point to, packets with a halo. A table gets a glass panel. Only in a scene with the key.
const GLOW_CSS = `<style>
.scene.glow{background:radial-gradient(120% 90% at 20% 0%,#16306b 0%,#0e1c44 48%,#09122c 100%);background-size:auto}
.scene.glow::before{content:'';position:absolute;inset:0;background-image:linear-gradient(rgba(140,180,255,.07) 2px,transparent 2px),linear-gradient(90deg,rgba(140,180,255,.07) 2px,transparent 2px);background-size:96px 96px}
.scene.glow .flow .fst:nth-child(1){--gc:#6ea8fe}.scene.glow .flow .fst:nth-child(3){--gc:#ff8a6b}.scene.glow .flow .fst:nth-child(5){--gc:#3ecf8e}.scene.glow .flow .fst:nth-child(7){--gc:#b58cff}.scene.glow .flow .fst:nth-child(9){--gc:#6ea8fe}
.scene.glow .flow .fc:nth-child(2){--gc:#ff8a6b}.scene.glow .flow .fc:nth-child(4){--gc:#3ecf8e}.scene.glow .flow .fc:nth-child(6){--gc:#b58cff}.scene.glow .flow .fc:nth-child(8){--gc:#6ea8fe}
.scene.glow .fsi{color:var(--gc,#6ea8fe)!important;border-radius:50%;border-width:6px;width:168px;height:168px;background:radial-gradient(circle at 32% 28%,color-mix(in srgb,var(--gc,#6ea8fe) 55%,#0b1633),color-mix(in srgb,var(--gc,#6ea8fe) 22%,#0b1633));box-shadow:0 0 0 16px color-mix(in srgb,var(--gc,#6ea8fe) 14%,transparent),0 0 80px color-mix(in srgb,var(--gc,#6ea8fe) 50%,transparent)}
.scene.glow .fsi svg{stroke:#fff;stroke-width:2.2}
.scene.glow .fsn{background:var(--gc,#6ea8fe);color:#0b1633}
.scene.glow .fsx{text-shadow:0 4px 24px rgba(0,0,0,.45)}
.scene.glow .fsl{background:var(--gc,#6ea8fe);box-shadow:0 0 22px var(--gc,#6ea8fe)}
.scene.glow .fcl{height:8px;border-radius:4px;background:repeating-linear-gradient(90deg,var(--gc,#6ea8fe) 0 26px,transparent 26px 46px);background-size:46px 100%;animation-name:scgrow,glowmarch;animation-duration:.3s,.9s;animation-timing-function:cubic-bezier(.215,.61,.355,1),linear;animation-iteration-count:1,infinite;filter:drop-shadow(0 0 10px var(--gc,#6ea8fe))}
.scene.glow .fcl::after{border-left-color:var(--gc,#6ea8fe);top:-12px;border-width:16px 0 16px 24px;right:-14px}
.scene.glow .flow .col .fcl{background:repeating-linear-gradient(180deg,var(--gc,#6ea8fe) 0 26px,transparent 26px 46px);background-size:100% 46px}
.scene.glow .flow .col .fcl::after{border-top-color:var(--gc,#6ea8fe);border-left-color:transparent}
.scene.glow .fcp{background:#fff;box-shadow:0 0 0 8px color-mix(in srgb,var(--gc,#6ea8fe) 45%,transparent),0 0 34px var(--gc,#6ea8fe)}
@keyframes glowmarch{to{background-position:46px 0}}
.scene.glow .tbx,.scene.glow .win .pi,.scene.glow .chip .pi,.scene.glow .steps .pi{background:rgba(14,28,68,.72);border:2px solid rgba(110,168,254,.4);box-shadow:0 0 60px rgba(110,168,254,.16),0 30px 80px rgba(0,0,0,.4)}
.scene.glow .trw{border-top-color:rgba(110,168,254,.18)}.scene.glow .trw.th{background:rgba(110,168,254,.12)}
.scene.glow .stamp .pi{background:rgba(9,18,44,.9)}
</style>`;
