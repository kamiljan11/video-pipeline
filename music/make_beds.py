#!/usr/bin/env python3
"""make_beds.py edl.json outdir -> outdir/music.wav (own generated bed), outdir/sfx.wav (sound effects timed to graphics/zooms, from the sound library: docs/sfx-library.md)
Adds edl["music"], edl["sfx"] in place."""
import fcntl
import json
import os
import subprocess
import sys
import time
import wave
from itertools import pairwise
from pathlib import Path

import numpy as np
import scene_sfx  # music/ = the script's own dir, on sys.path when run as a script
import sfx_lib

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import limits  # one folder up

SR = 44100
edl_p, od = sys.argv[1], sys.argv[2]; os.makedirs(od, exist_ok=True)
edl = json.loads(Path(edl_p).read_text())
segs = edl["segments"]; body = sum(s["out"] - s["in"] for s in segs); total = body + edl.get("tail", 0)
specs = {s["id"]: s for s in json.loads(Path(edl["gfx_specs"]).read_text())} if edl.get("gfx_specs") else {}
rng = np.random.default_rng(3)
if edl.get("sfx_source", "library") not in ("library", "synth"): sys.exit(f'sfx_source: "library" or "synth", got {edl["sfx_source"]!r}')
if edl.get("sfx_source") == "synth":
    sfx_lib.use_synth(); print("sfx: synthetic effects, as the plan asks (sfx_source)")
elif why := sfx_lib.missing():
    sys.exit(f"make_beds: {why}")
MOODS = ("tension", "story", "upbeat", "resolve", "drop")  # = music/gen_music.py
v2 = edl.get("sfx_style") == "v2"  # sounds by motion type (typing ticks, list clicks, riser + impact...); absent or "v1" = the classic set
# "sfx_density": "sparse" = the refs' grammar (ref study 2026-12-05 cause 10): no card whoosh, no punch whoosh, per scene one pop + hits
SPARSE = edl.get("sfx_density") == "sparse"
if edl.get("sfx_density") not in (None, "full", "sparse"): sys.exit(f"sfx_density: \"full\" or \"sparse\", got {edl.get('sfx_density')!r}")
if edl.get("sfx_style") not in (None, "v1", "v2"): sys.exit(f'sfx_style: "v1" or "v2", got {edl["sfx_style"]!r}')
moods = edl.get("music_moods") or None  # [[t_out_seconds, mood], ...]: the bed follows the mood of each moment
if moods is not None:
    ok = isinstance(moods, list) and all(isinstance(e, list) and len(e) == 2 and type(e[0]) in (int, float) and np.isfinite(e[0]) and e[0] >= 0
                                         and e[1] in MOODS for e in moods)
    if not ok: sys.exit(f"music_moods: [[seconds >= 0, one of {'/'.join(MOODS)}], ...], got {edl['music_moods']!r}")
    if any(b[0] <= a[0] for a, b in pairwise(moods)): sys.exit("music_moods: the times must increase")

def lp(x, fc):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (f / fc) ** 4), len(x))
def bp(x, lo, hi):
    return lp(x, hi) - lp(x, lo)

def whoosh(d=0.7, up=True):
    n = int(d * SR); t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    # sweep: blend of bands, crossfaded over time
    a = bp(noise, 300, 1200); b = bp(noise, 1500, 6000)
    k = t / d if up else 1 - t / d
    sig = a * (1 - k) + b * k
    env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return sig * env * 0.5
def pop(k=1.0):
    n = int(0.12 * SR); t = np.arange(n) / SR
    f = (520 + 600 * np.exp(-t * 40)) * k
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 32) * 0.55
    click = rng.standard_normal(n) * np.exp(-t * 900) * 0.15
    return s + click
def pen(d=0.45):
    """a marker scribbling on paper/whiteboard: scratchy band noise with stroke-rate flutter"""
    n = int(d * SR); t = np.arange(n) / SR
    s = bp(rng.standard_normal(n), 1800, 7000) * (0.55 + 0.45 * np.sin(2 * np.pi * 11 * t) ** 2)
    return s * np.sin(np.pi * np.clip(t / d, 0, 1)) ** 0.6 * 0.35
def ding():
    n = int(1.2 * SR); t = np.arange(n) / SR
    s = sum(np.sin(2 * np.pi * f * t) * a for f, a in ((1318.5, .5), (1975.5, .25), (2637, .12))) * np.exp(-t * 4) * 0.4
    return s

# --- sfx_style v2: one sound per motion (all peak-normalised here, the level is set where they are placed) ---
def pk(x, peak):
    return x * (peak / max(1e-9, np.abs(x).max()))
def keytick(k=1.0):
    """a soft key press: a short dull click on top of a low thock"""
    n = int(0.06 * SR); t = np.arange(n) / SR
    return pk(bp(rng.standard_normal(n), 1800, 6500) * np.exp(-t * 330) * 0.5 + np.sin(2 * np.pi * 190 * k * t) * np.exp(-t * 90) * 0.6, 0.5)
def click(k=1.0):
    """a UI click: higher and glassier than a key (no thock)"""
    n = int(0.04 * SR); t = np.arange(n) / SR
    return pk(np.sin(2 * np.pi * 2400 * k * t) * np.exp(-t * 220) * 0.6 + bp(rng.standard_normal(n), 3000, 9000) * np.exp(-t * 700) * 0.4, 0.5)
def typing(d=0.6):
    """a burst of key presses: uneven rhythm, every key a bit different"""
    out = np.zeros(int(d * SR) + int(0.06 * SR)); t = 0.0
    while t < d:
        s = int(t * SR); tk = keytick(2 ** (rng.uniform(-2, 2) / 12)) * rng.uniform(0.6, 1.0); out[s:s + len(tk)] += tk
        t += rng.uniform(0.035, 0.065)
    return pk(out, 0.6)
def swoosh(d=0.35):
    """a soft slide: smoother and lower than whoosh, quick in and gentle out"""
    n = int(d * SR); t = np.arange(n) / SR; x = np.clip(t / d, 0, 1); noise = rng.standard_normal(n)
    return pk((bp(noise, 400, 1800) * (1 - x) + bp(noise, 900, 4000) * x) * np.sin(np.pi * x ** 0.7) ** 2, 0.55)
def riser(d=0.9):
    """filtered noise and a tone climbing together, swelling to the end, then cut for the impact"""
    n = int(d * SR); t = np.arange(n) / SR; x = t / d; noise = rng.standard_normal(n)
    tone = np.sin(2 * np.pi * np.cumsum(250 * 4 ** x) / SR) * 0.35
    return pk((bp(noise, 400, 1500) * (1 - x) + bp(noise, 2500, 9000) * x + tone) * x ** 2 * np.clip((d - t) / 0.01, 0, 1), 0.7)
def impact():
    """a soft impact: low sine falling in pitch, a puff of low noise"""
    n = int(0.9 * SR); t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(45 + 65 * np.exp(-t * 7)) / SR) * np.exp(-t * 5)
    return pk((body + lp(rng.standard_normal(n), 300) * np.exp(-t * 12) * 3) * np.clip(t / 0.004, 0, 1), 0.8)
def thud():
    n = int(0.4 * SR); t = np.arange(n) / SR
    return pk(np.sin(2 * np.pi * np.cumsum(38 + 45 * np.exp(-t * 30)) / SR) * np.exp(-t * 14) + lp(rng.standard_normal(n), 800) * np.exp(-t * 90) * 0.5, 0.9)
def paper():
    """paper rustle: noisy crackle in sparse little bursts"""
    n = int(0.5 * SR); t = np.arange(n) / SR; env = np.zeros(n)
    for c in rng.uniform(0, 0.45, 26):
        i = int(c * SR); m = min(n - i, int(0.03 * SR)); env[i:i + m] += rng.uniform(0.3, 1.0) * np.exp(-np.arange(m) / SR * 110)
    return pk(bp(rng.standard_normal(n), 2000, 9000) * np.minimum(env, 1.2) * np.sin(np.pi * t / 0.5) ** 0.5, 0.6)
def pencil(d=0.55):
    """a pencil writing on paper: uneven strokes (no steady flutter: a fixed rate sounds like a rattle), graphite grain
    as dense tiny ticks on soft friction noise, up-strokes a little brighter than down-strokes"""
    n = int(d * SR); out = np.zeros(n); i, up = int(rng.uniform(0, 0.02) * SR), False
    while i < n:
        m = min(n - i, int(rng.uniform(0.06, 0.15) * SR)); t = np.arange(m) / SR
        grain = (rng.random(m) < rng.uniform(0.04, 0.09)) * rng.uniform(0.3, 1.0, m)  # graphite catching on the fibres
        lo, hi = (2200, 7000) if up else (1200, 4500)
        body = bp(grain + 0.35 * rng.standard_normal(m), lo, hi)
        env = np.minimum(1, t / 0.006) * np.minimum(1, (m / SR - t) / 0.02) * (0.7 + 0.3 * rng.uniform() * np.sin(np.pi * t / max(t[-1], 1e-3)))
        out[i:i + m] += body * env * rng.uniform(0.6, 1.0)
        i += m + int(rng.uniform(0.012, 0.05) * SR); up = not up
    return pk(out, 0.5)
def scatter():
    """things falling apart: little clatter hits, dense at first, then fewer and quieter"""
    n = int(0.9 * SR); out = np.zeros(n)
    for i, c in enumerate(np.sort(rng.uniform(0, 1, 16)) ** 1.6 * 0.6):
        m = int(0.15 * SR); t = np.arange(m) / SR; f = rng.uniform(700, 3800)
        hit = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.3 * t)) * np.exp(-t * rng.uniform(50, 200)) + rng.standard_normal(m) * np.exp(-t * 500) * 0.5
        s = int(c * SR); out[s:s + m] += hit * rng.uniform(0.4, 1.0) * (1 - 0.6 * i / 16)
    return pk(out, 0.7)
def roar(d=1.2):
    """a cartoon dinosaur roar: a rising, falling growl (saw, 30 Hz amplitude wobble) shaped by an open-to-closed mouth"""
    n = int(d * SR); t = np.arange(n) / SR; x = t / d
    f0 = np.interp(x, [0, 0.08, 0.3, 0.7, 1], [70, 120, 170, 110, 55]) * (1 + 0.04 * np.sin(2 * np.pi * 5.5 * t)) * (1 + 0.05 * lp(rng.standard_normal(n), 25) / 0.3)
    src = 2 * (np.cumsum(f0) / SR % 1.0) - 1 + rng.standard_normal(n) * 0.12
    mouth = bp(src, 200, 600) * (0.5 + 0.5 * x) + bp(src, 600, 1400) * (1.2 * (1 - x) + 0.2) + bp(src, 1400, 3200) * 0.5 * (1 - x)
    env = np.clip(t / 0.05, 0, 1) * np.exp(-np.maximum(t - 0.35, 0) * 2.2) * np.clip((d - t) / 0.15, 0, 1)
    return pk(np.tanh(2.5 * pk(mouth, 1.0) * (0.65 + 0.35 * np.sin(2 * np.pi * 30 * t)) * env), 0.8)

# recorded sounds from the CC0 library replace the synthesised ones (Kamil 2026-12-14, NOTES_LOG 190: "sciagnij sobie
# biblioteke i dopasowuj do danej sytuacji"). Without the library the run stops; "sfx_source": "synth" asks for the synth.
# The k of a pop/click/tick (its pitch variation) pitches the recording; d/up of a whoosh are the synth's own.


def _lib(role, synth, pitch=False):
    def f(*a, **kw):
        k = (a[0] if a else kw.get("k", 1.0)) if pitch else 1.0
        y = sfx_lib.sample(role, k if isinstance(k, (int, float)) else 1.0)
        return y if y is not None else synth(*a, **kw)
    return f


def _typing(d=0.6):
    """keys typed over d: library key ticks 0.07-0.12 s apart, each a little different"""
    out = np.zeros(int((d + 0.4) * SR)); t = 0.0
    while t < d:
        y = sfx_lib.sample("keytick", 2 ** (vr.uniform(-1.5, 1.5) / 12))
        if y is None: return _synth_typing(d)
        s = int(t * SR); e = min(len(out), s + len(y)); out[s:e] += y[:e - s] * vr.uniform(0.85, 1.0); t += vr.uniform(0.07, 0.12)
    return out


_synth_typing = typing
pop, click, keytick = _lib("pop", pop, True), _lib("click", click, True), _lib("keytick", keytick, True)
whoosh, swoosh, paper, impact, thud = _lib("swoosh", whoosh), _lib("swoosh", swoosh), _lib("paper", paper), _lib("impact", impact), _lib("drop", thud)
ding, pencil, pen, scatter, typing = _lib("ding", ding), _lib("pencil", pencil), _lib("pencil", pen), _lib("scatter", scatter), _typing
coins, error, toggle, glitch = (_lib(r, click) for r in ("coins", "error", "toggle", "glitch"))
# one family per kind of thing (music/sfx_catalog.py RULES, scene_sfx.ENTER / MATERIAL); with "sfx_source": "synth" each is
# the nearest synthesised sound
_synth_pop, _synth_paper, _synth_click, _synth_thud = pop, paper, click, thud
FAMILY = {r: _lib(r, syn) for r, syn in (
    ("window", _synth_pop), ("window_close", _synth_pop), ("card", _synth_paper), ("select", _synth_click), ("scroll", _synth_paper),
    ("question", _synth_pop), ("stack", _synth_thud), ("glass", _synth_click), ("lock", _synth_click), ("metal", _synth_thud),
    ("wood", _synth_thud))}

sfx = np.zeros(int(total * SR) + SR * 2)
# a recorded sound is never put softer than LIB_FLOOR of the loudest (the synth gains of 0.12-0.2 for ticks made 89 % of
# S7's sounds 17-38 dB under the voice, sfx_audible 2026-12-14): the level spread of a film stays within ~2.5 dB
# and never louder than LIB_CEIL (a 0.9 whoosh sat 9-12 dB over the speech peaks, S7 2026-12-14): recorded sounds are already
# even (peak-normalised), so the synth-era gains only need a narrow window
LIB_FLOOR, LIB_CEIL = 0.45, 0.6
def _g(g):
    return min(max(g, LIB_FLOOR), LIB_CEIL) if sfx_lib.pools() else g
EVENTS = []  # (t, gain, role:file) of every sound put: sfx.events.json, read when sfx_audible names a quiet event
WHOOSH_GAP = 4.0 if edl.get("vertical") else 8.0  # s between two whooshes: one per cut made 13 in a 48 s short (S7 2026-12-14)


def _skip(t):
    """a recorded whoosh this soon after the last one stays silent (sfx_audible PER_MIN_MAX, Kamil 2026-12-14 "jak duzo")"""
    if not (sfx_lib.last or "").startswith("swoosh:"): return False
    if any((e[2] or "").startswith("swoosh:") and abs(e[0] - t) < WHOOSH_GAP for e in EVENTS):
        sfx_lib.last = None; return True
    return False


def _log(t, g):
    EVENTS.append([round(t, 3), round(g, 3), sfx_lib.last]); sfx_lib.last = None
def put(t, sig, g=1.0):
    if _skip(t): return
    g = _g(g); _log(t, g); s = max(0, int(t * SR)); e = min(len(sfx), s + len(sig)); sfx[s:e] += sig[:e - s] * g

def put2(t, sig, g=1.0, db=0.0):  # put() that keeps the sound's own start when it begins before 0; db: an element's "el_sfx_db" (under LIB_FLOOR on purpose)
    if _skip(t): return
    g = _g(g) * 10 ** (min(0.0, db) / 20); _log(t, g); s = round(t * SR); a = max(0, -s); e = min(len(sfx), s + len(sig))
    if e > s + a: sfx[s + a:e] += sig[a:e - s] * g
vr = np.random.default_rng(11)  # v2 variation (pitch, level), apart from rng so the classic draws stay as they were
def maxim_ticks(sp, dur):
    """per letter of a "maxim" card: when it is typed (= gfx/maxim_lib.mjs wordTimes + charTimes; stars removed as maximWords does)"""
    words = [w.replace("*", "") for w in ("" if sp.get("text") is None else str(sp["text"])).split() if set(w) != {"*"}]
    at, latest = sp.get("at"), max(0.0, dur - 0.3)  # LAST_SHOWN
    if isinstance(at, list) and len(at) == len(words) and all(type(x) in (int, float) and np.isfinite(x) for x in at):
        times, prev = [], 0.0
        for x in at: prev = max(prev, min(max(0.0, x), latest)); times.append(prev)
    else:
        lens = [len(w) + 1 for w in words]; total_l = sum(lens) or 1; span = max(0.0, min(dur * 0.6 - 0.25, total_l * 0.05))  # TYPE_START, CHAR_EVEN
        times, cum = [], 0
        for ln in lens: times.append(0.25 + span * cum / total_l); cum += ln
    out = []
    for i, w in enumerate(words):
        step = min(0.045, max(0.0, (times[i + 1] if i + 1 < len(times) else dur) - times[i]) / max(1, len(w)))  # CHAR_MAX
        out += [times[i] + j * step for j in range(len(w))]
    return out
def card_v2(o, sp, ty):
    at = o["at"]; dur = sp.get("dur", o["dur"]) if type(sp.get("dur", o["dur"])) in (int, float) else o["dur"]
    if ty in ("kw", "count", "lower"): put2(at + 0.03, pop(2 ** (vr.uniform(-1.2, 1.2) / 12)), 0.8 * vr.uniform(0.88, 1.0))
    if ty == "count":  # ticks rise while the digits count (gfx/count_lib.mjs countSeconds, starting COUNT_DELAY after the card)
        cs = max(0.0, min(1.6, dur * 0.4, dur - 0.8)); k = min(32, int(cs / 0.05))
        for i in range(k): put2(at + 0.35 + cs * i / k, click(1 + i / max(1, k)), 0.12 + 0.2 * i / max(1, k))
    if ty == "list":
        put2(at, swoosh(0.45), 0.4)
        for dl in sp.get("delays", []):
            if type(dl) in (int, float) and np.isfinite(dl):
                put2(at + dl - 0.05, swoosh(0.16), 0.2); put2(at + dl, click(2 ** (vr.uniform(-1, 1) / 12)), 0.5)
    if ty == "chap": put2(at - 0.9, riser(0.9), 0.55); put2(at, impact(), 0.7)
    # a screen comes in with the sound of what it is (Kamil 2026-12-14 "same szzz"): a paper scene on paper, a source
    # window as a window opening, only a slide still flies in on a whoosh
    # (a drawn scene has no entrance sound of its own: its first piece is what appears, and that piece's sound is kept
    # through any thinning below; one paper slide per scene made 52 % of S7's sounds)
    if ty == "web" and not SPARSE: put2(at - 0.1, FAMILY["window"](), 0.6)
    if ty == "slide" and not SPARSE: put2(at - 0.3, whoosh(0.8), 0.9)
    if ty == "end": put2(at - 0.3, whoosh(0.9, False), 0.8)
    if ty == "cta": put2(at + 0.1, ding(), 0.6)
    if ty == "maxim":  # a soft key press per letter, under the voice; no whoosh. ("float": only its own "sfx" moments)
        for t in maxim_ticks(sp, dur): put2(at + t, keytick(2 ** (vr.uniform(-2, 2) / 12)), 0.2 * vr.uniform(0.6, 1.0))

for o in edl.get("overlays", []):
    sp = specs.get(o["id"], {}); ty = sp.get("type")
    # a chapter "part_tag" (gfx/cards_lib.mjs, plan2:L9) is a small corner tag over the speaker: the pop of a lower third,
    # not the riser + impact + whoosh of a full-screen chapter card
    if ty == "chap" and sp.get("chap_style") == "part_tag": ty = "lower"
    if v2:
        card_v2(o, sp, ty)
        continue
    if ty in ("kw", "count", "lower"): put(o["at"] + 0.03, pop(), 0.8)
    if ty == "list":
        put(o["at"], whoosh(0.5), 0.5)
        # null = an item already on an "upto" list card (gfx/cards_lib.mjs, plan2:L8): no pop for it
        for dl in sp.get("delays", []):
            if type(dl) in (int, float): put(o["at"] + dl + 0.05, pop(), 0.7)
    if ty in ("chap", "slide", "web", "scene") and not SPARSE: put(o["at"] - 0.3, whoosh(0.8), 0.9)  # = gfx_types.CARD_WHOOSH
    if ty == "end": put(o["at"] - 0.3, whoosh(0.9, False), 0.8)
    if ty == "cta": put(o["at"] + 0.1, ding(), 0.6)
    if ty == "maxim": put(o["at"] - 0.1, whoosh(0.45), 0.45)  # the sentence comes in softly; its own moments via "sfx"
acc = 0.0
for s in segs:
    z = s.get("zoom")
    # emphasis punch-in; with an editing grammar (beat_fx) punches are silent unless their moment asks for a sound
    if "beat_fx" not in edl and not SPARSE and isinstance(z, dict) and z["t0"] > 0.01 and z["b"] > z["a"] + 0.1:
        put(acc + z["t0"] - 0.05, whoosh(0.35), 0.35)
    acc += s["out"] - s["in"]
BEAT_SFX = {"pop": lambda: (pop(), 0.7, 0.0), "whoosh": lambda: (whoosh(0.35), 0.35, -0.05), "ding": lambda: (ding(), 0.5, 0.0)}
for r in edl.get("beat_fx", []):
    if r.get("fx") == "punch" and r.get("sfx") in BEAT_SFX:
        sig, g, dt = BEAT_SFX[r["sfx"]]()
        put(r["at"] + dt, sig, g)
# a card's own moments (spec "sfx": [[t, name], ...], t from the card's start): items popping in, pen strokes, the key fact
def pen_sfx():  # a card sound only, not an editing-grammar moment sound (those are BEAT_SFX)
    return pen(), 0.6, 0.0
def sfx_of(fn, g, dt=0.0):  # a card sound for CARD_SFX
    return lambda: (fn(), g, dt)
CARD_SFX = {**BEAT_SFX, "pen": pen_sfx, "pencil": sfx_of(pencil, 0.5), "tick": sfx_of(keytick, 0.4), "type": sfx_of(typing, 0.4), "click": sfx_of(click, 0.5), "riser": sfx_of(riser, 0.55), "impact": sfx_of(impact, 0.7), "paper": sfx_of(paper, 0.6), "scatter": sfx_of(scatter, 0.6), "roar": sfx_of(roar, 0.8), "swoosh": sfx_of(swoosh, 0.45), "drop": sfx_of(thud, 0.8),
            "coins": sfx_of(coins, 0.7), "error": sfx_of(error, 0.6), "ok": sfx_of(ding, 0.5), "toggle": sfx_of(toggle, 0.5), "glitch": sfx_of(glitch, 0.4),
            **{r: sfx_of(f, 0.55) for r, f in FAMILY.items()}}
SCENE_EV = []  # (film t, name, the scene's first sound, dB of its element's "el_sfx_db") of every drawn piece's sound, thinned below before it is played
for o in edl.get("overlays", []):
    if v2:  # every element, act and mark of a drawn scene makes its sound (sfx_auto: false in the spec = none)
        sp_ = specs.get(o["id"], {})
        try: gdb, heard = scene_sfx.gains(sp_), scene_sfx.events(sp_, sparse=SPARSE)
        except scene_sfx.UnknownSound as err: sys.exit(f"make_beds: card {o['id']}: {err}")
        SCENE_EV += [(o["at"] + t, name, k == 0, gdb.get(t, 0.0)) for k, (t, name) in enumerate(heard)]
    for e in specs.get(o["id"], {}).get("sfx") or []:  # a malformed entry is skipped: a sound never stops the render
        if isinstance(e, list) and len(e) == 2 and isinstance(e[0], (int, float)) and np.isfinite(e[0]) and isinstance(e[1], str) and e[1] in CARD_SFX:
            sig, g, dt = CARD_SFX[e[1]]()
            put(o["at"] + e[0] + dt, sig, g)

# at most sfx_max_per_min drawn sounds in any minute (Kamil 2026-12-14 "jak duzo ich moze byc zeby nie przeszkadzaly w
# odbiorze"; the limit: style/limits.json "per_minute"): the weightiest stay (scene_sfx.RANK: a hit, coins, an error
# before a pop or a tick), the rest of a crowded minute goes silent
CAP = float(edl.get("sfx_max_per_min", limits.get("effects", "per_minute", "short" if edl.get("vertical") else "long")[1])) * 0.75  # a quarter under the gate's limit: sounds put later count too
kept = scene_sfx.thin(SCENE_EV, [(e[0], e[2]) for e in EVENTS], CAP, total)  # any 30 s, the whole film, one family <= 30 %
for t, name, db in sorted(kept):
    sig, g, dt = CARD_SFX[name]()
    put2(t + dt, sig, g * 0.7, db)
if len(kept) < len(SCENE_EV): print(f"sfx: {len(SCENE_EV) - len(kept)} of {len(SCENE_EV)} drawn sounds left out (<= {CAP:.0f}/min, any 30 s and the whole film)")

# synth: scaled so the loudest sound peaks at 0.8 (its gains are relative). Recorded sounds are peak-normalised with absolute
# gains: dividing by the loudest one made every other sound's level hang on one event (2026-12-14), so they are only
# scaled down when sounds stacked over full scale
_pk = np.abs(sfx).max()
sfx /= ((_pk / 0.8) or 1.0) if not sfx_lib.pools() else max(1.0, _pk / 0.95)  # no sound at all = silence, not a division by 0
d16 = (np.stack([sfx, sfx], 1) * 32767).astype(np.int16)
with wave.open(os.path.join(od, "sfx.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d16.tobytes())
Path(od, "sfx.events.json").write_text(json.dumps(sorted(EVENTS, key=lambda e: e[0])))
if os.environ.get("MAKE_BEDS_ONLY") == "sfx":  # a new SFX stem only (the music bed and the edl stay as they are)
    sys.exit(0)
# "music_palette": {"name": "lofi"|"drive"|"cinematic"|"tech"|"bright"|"ambient", "key": -6..6} = another piece of music per film
# (gen_music.py PALETTES); without it the old bed
pal = edl.get("music_palette")
if pal is not None and not (isinstance(pal, dict) and isinstance(pal.get("name"), str) and type(pal.get("key", 0)) is int):
    sys.exit(f"music_palette: {{\"name\": <palette>, \"key\": <semitones -6..6>}}, got {pal!r}")
pal_args = ["--palette", pal["name"], "--key", str(pal.get("key", 0))] if pal else []
# "music_engine": {"name": "ace", "caption", "bpm", "key", "seed"} = a bed from ACE-Step 1.5 (music/ace_bed.py: real instruments,
# any genre; Kamil 2026-12-05 "nie zostawiamy rzeczy bez wprowadzania"). A failure (no venv, bad field, generation error)
# stops the film (Kamil 2026-12-06: a gate that lets it through is no gate; the 2026-12-06 long got the synth bed without a
# word): ACE_FALLBACK=synth in the environment draws the synth bed instead, said in the log and in edl music_source.
eng, ace_ok = edl.get("music_engine"), False
if isinstance(eng, dict) and eng.get("name") == "ace":
    sys.path.insert(0, os.path.dirname(__file__))
    import ace_bed  # next to this script; its plan half needs no torch
    if eng.get("card"):  # the style card (music/brief.py, Kamil 2026-12-13): caption, bpm, key, structure from the channel palette
        import brief
        try:
            eng = brief.resolve(eng, total + 1, edl)
        except ValueError as e:
            sys.exit(f"make_beds: music_engine.card: {e}")
    ace_ok = ace_bed.bed_or_stop(eng, total + 1, os.path.join(od, "music.wav"))
if not ace_ok:
    subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "gen_music.py"), os.path.join(od, "music.wav"), f"{total + 1:.2f}",
                    str(edl.get("music_seed", 7)), *([json.dumps(moods)] if moods else []), *pal_args], check=True)
if not ace_ok:  # the synth bed is one piece: a joins file of an older ACE bed must not judge it (music_check.py)
    Path(od, "music.joins.json").unlink(missing_ok=True)
else:
    # the generated bed on the scale of the music Kamil accepted (bed_scale.py, NOTES_LOG 192): a drone or a swelling bed
    # stops here, before it is mixed under the film; another seed (or card) makes another bed
    import bed_scale
    jf = Path(od, "music.joins.json")
    try: off = bed_scale.bed_problems(os.path.join(od, "music.wav"), json.loads(jf.read_text())["joins"] if jf.exists() else [])
    except (ValueError, KeyError, TypeError) as e:
        sys.exit(f"make_beds: the bed could not be measured ({e})")
    if off and os.environ.get("BED_SCALE") == "off":
        print("make_beds: BED_SCALE=off, this bed is let through although it is off the scale of accepted music: " + "; ".join(off))
    elif off:
        sys.exit("make_beds: the bed is off the scale of accepted music: " + "; ".join(off) + ". Give music_engine another \"seed\" or card "
                 "(BED_SCALE=off only after Kamil heard this bed and accepted it)")
    # its production against the music under the reference channels (bed_quality.py, NOTES_LOG 215): band balance and stereo
    # width both off the p10-p90 of the references stop it here
    import bed_quality
    try: worse = bed_quality.bed_problems(os.path.join(od, "music.wav"), json.loads(jf.read_text())["joins"] if jf.exists() else [])
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.exit(f"make_beds: the bed's production could not be measured ({e})")
    if worse and os.environ.get("BED_QUALITY") == "off":
        print("make_beds: BED_QUALITY=off, this bed is let through although its production is off the reference scale: " + "; ".join(worse))
    elif worse:
        sys.exit("make_beds: the bed's production is off the reference scale (music/bed_refs.json): " + "; ".join(worse)
                 + ". Give music_engine another \"seed\" or card, or when not sure keep the music quieter (lower music_db) "
                 "(BED_QUALITY=off only after somebody heard this bed and accepted it)")
edl["music_source"] = "ace" if ace_ok else "synth"  # what the viewer hears, for the report and the ledger
# the palette this project used: film_check.py keeps the next film from reusing it (Kamil: a new music every film). A fragment
# test (FRAGMENT.json, fragment.py) is a piece of a film, not a film: 2026-11-14 its entry made the whole long "the same
# music as the last film", although that entry was a piece of the same long. So a fragment test writes no entry.
if pal and not (Path(edl_p).resolve().parent / "FRAGMENT.json").exists():
    led_p = Path(__file__).resolve().parent.parent / "render" / "music_ledger.json"
    tmp = led_p.with_name(f"{led_p.name}.{os.getpid()}.tmp")
    try:
        led_p.parent.mkdir(parents=True, exist_ok=True)
        with open(led_p.with_name(led_p.name + ".lock"), "w") as lock:  # two films' make_beds at once: one update at a time
            fcntl.flock(lock, fcntl.LOCK_EX)
            led = json.loads(led_p.read_text()) if led_p.exists() else {}
            if not isinstance(led, dict): raise TypeError(f"not an object of entries: {type(led).__name__}")
            work = str(Path(edl_p).resolve().parent)
            led[f"{work}::{edl.get('name', '')}"] = {"work": work, "film": edl.get("name", ""), "name": pal["name"],
                                                     "key": pal.get("key", 0), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                     "source": edl["music_source"], **({"caption": eng["caption"], **({"card": eng["card"]} if eng.get("card") else {})} if ace_ok else {})}
            tmp.write_text(json.dumps(led, indent=1, ensure_ascii=False)); os.replace(tmp, led_p)  # whole file or none
    except (OSError, ValueError, TypeError) as e:  # the ledger only guards the next film; the bed itself is done
        tmp.unlink(missing_ok=True)
        print(f"make_beds: music ledger {led_p} not updated: {e}", file=sys.stderr)
edl["music"] = os.path.join(od, "music.wav"); edl["sfx"] = os.path.join(od, "sfx.wav")
Path(edl_p).write_text(json.dumps(edl, indent=1, ensure_ascii=False))
print("beds ok", round(total, 1))
