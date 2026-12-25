#!/usr/bin/env python3
"""sfx_audible.py <work_dir>: the sound effects are HEARD in the film's own mix, and they are not one sound over and over.

Why (Kamil 2026-12-13 NOTES_LOG 184, again 2026-12-14 "ani jednego FX dalej nie slysze bramka wgl tego nie pilnuje"): the
gates checked that SFX were planned (short.sfx_nature / sfx_variety), never that they could be heard. The long of 2026-12-14
had an SFX stem at -30 dBFS, then sfx_db -20 and a voice-keyed duck (threshold 0.004, ratio 8): ~40 dB under the voice.

How: assemble.py's own audio graph (assemble.audio.args.json, written by every assemble) is run again with its last amix
replaced, so the voice [vm] and the SFX after its gain and duck [sx] come out as two stems. Each SFX event (a rise of the dry
sfx.wav after silence) is measured: the sample peak of the processed SFX against the voice's peak level around it (median
of the 50 ms window peaks of speech over EV_WIN; the research rule is SFX peak vs speech peak, docs/research/sound-effects.md). rel_db >= REL_MIN = heard. A fingerprint per event (log energy in 12 bands + length) groups the events into
distinct sounds, so "one sound over and over" is a number.

Exit 0 ok, 1 named problems, 2 could not measure. --json prints the report.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from itertools import pairwise
from pathlib import Path

import numpy as np

import limits  # style/limits.json

SR = 24000
HOP = 0.05  # s, the level window
# dB: an SFX event REL_MIN under the voice around it or closer is heard (pro range: SFX ~6-12 dB under dialogue), one louder than
# REL_MAX covers words. These limits and the ones named below are data: style/limits.json "effects"
REL_MIN, REL_MAX = limits.get("effects", "over_voice_db")
# the film's median SFX may sit at most this close under the voice (Kamil 2026-12-14, after hearing them at a median of 5.5 dB
# under: "te FX troche ciszej bo za mocne sa glosne - przekaz do bramki")
MEDIAN_MAX = limits.get("effects", "median_max_db")
HEARD_MIN = limits.get("effects", "heard_share_min")  # share of events that must be heard
SHARE_MAX = 0.40  # one distinct sound may be at most this share of all events (more = "jeden FX w kolko")
DISTINCT_MIN = 4  # distinct sounds in a film with >= 8 events
# families (the role of each put sound, sfx.events.json next to the stem; typing ticks are a texture and do not count): one
# family may be at most this share of a film with >= ROLES_FROM sounds, which then needs >= ROLES_MIN families (Kamil
# 2026-12-14 "masz realnie na krzyz 3 fx, same szzz": 42 % of S7 was the whoosh)
ROLE_SHARE_MAX, ROLES_FROM, ROLES_MIN = 0.3, 12, 6
TEXTURE = ("keytick",)
PER_MIN_MIN = {k: v[0] for k, v in limits.get("effects", "per_minute").items()}  # events per minute at least (a short of 50 s with fewer than 5 sounds is silent)
# at most this many a minute (Kamil 2026-12-14 "jak duzo ich moze byc zeby nie przeszkadzaly w odbiorze"; research
# docs/research/sound-effects.md: a long 2-6 section sounds + <= 10 small UI sounds a minute, > 12 together = noise; a short
# is cut faster and animated, so twice that). The long of 2026-12-14 carried 345 in 21 min = 16/min
PER_MIN_MAX = {k: v[1] for k, v in limits.get("effects", "per_minute").items()}
# heard SFX in every full minute of a long (Kamil 2026-12-07 on the long of 2026-12-06: "pilnowac FX bardziej bo nie bylo
# realnych fx", NOTES_LOG 181; docs/research/sound-effects.md: a long carries 2-6 section sounds a minute): a film-wide
# average hides minutes where nothing is heard
LONG_EACH_MIN = limits.get("effects", "heard_in_each_minute_of_a_long")
EV_GAP = 0.08  # s of silence in the dry stem that separates two events
EV_WIN = (-0.2, 0.35)  # s around an event for the voice level
SPEECH_PEAK = -20.0  # dBFS: a 50 ms window of the voice with a peak over this holds words (speech peaks sit near -5; -16 = a breath)
FP_DIST = 0.9  # fingerprint distance under which two events are the same sound


def _db(x: np.ndarray) -> np.ndarray:
    return 20 * np.log10(np.maximum(x, 1e-9))


def _load(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def _rms(y: np.ndarray) -> np.ndarray:
    n = int(SR * HOP)
    k = len(y) // n
    return np.sqrt(np.mean(y[: k * n].reshape(k, n) ** 2, axis=1)) if k else np.zeros(0)


def _peak(y: np.ndarray) -> np.ndarray:
    """the sample peak of each level window: a 5 ms click is as loud to the ear as its peak, not its 50 ms RMS"""
    n = int(SR * HOP)
    k = len(y) // n
    return np.abs(y[: k * n].reshape(k, n)).max(axis=1) if k else np.zeros(0)


def stems(args_json: Path, out: Path) -> tuple[Path, Path]:
    """the voice and the processed SFX of assemble.py's own graph, as wavs (its input paths are relative to the work dir)"""
    a = json.loads(args_json.read_text())["audio"]
    i = a.index("-filter_complex")
    parts = a[i + 1].split(";")
    last = [p for p in parts if "amix=" in p]
    if len(last) != 1 or "[vm]" not in last[0] or "[sx]" not in last[0]:
        raise ValueError(f"{args_json}: no single [vm]..[sx] amix in the audio graph")
    mix_in = last[0].split("amix=")[0]
    other = [lab for lab in ("[mud]", "[mu]") if lab in mix_in]
    sinks = [f"{lab}anullsink" for lab in other]
    fc = ";".join([p for p in parts if p is not last[0]] + ["[vm]anull[vo]", "[sx]anull[so]", *sinks])
    ins = a[1:i]  # -v error -y -i ... -i ... -i ...
    vo, so = out / "voice.wav", out / "sfx_heard.wav"
    subprocess.run(["ffmpeg", *[x for x in ins if x not in ("-y",)], "-y", "-filter_complex", fc,
                    "-map", "[vo]", "-ac", "1", str(vo), "-map", "[so]", "-ac", "1", str(so)], check=True, capture_output=True,
                   cwd=args_json.parent)
    return vo, so


def events(dry: np.ndarray) -> list[tuple[int, int]]:
    """(first, last) level-window index of each sound in the dry SFX stem: above -50 dBFS after >= EV_GAP of silence"""
    lv = _db(_rms(dry))
    on = lv > -50
    gap = max(1, round(EV_GAP / HOP))
    out: list[tuple[int, int]] = []
    i = 0
    while i < len(on):
        if on[i]:
            j = i
            quiet = 0
            while j + 1 < len(on) and quiet < gap:
                j += 1
                quiet = quiet + 1 if not on[j] else 0
            out.append((i, j - quiet))
            i = j + 1
        else:
            i += 1
    return out


def fingerprint(seg: np.ndarray) -> np.ndarray:
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n=4096)) + 1e-9
    edges = np.geomspace(60, SR / 2, 13)
    fr = np.fft.rfftfreq(4096, 1 / SR)
    bands = np.array([spec[(fr >= a) & (fr < b)].sum() for a, b in pairwise(edges)])
    v = np.log10(bands / bands.sum())
    return np.append(v - v.mean(), np.log2(max(len(seg) / SR, 0.02)) * 0.5)


def groups(fps: list[np.ndarray]) -> list[int]:
    """greedy grouping: an event joins the first group whose first member is within FP_DIST"""
    heads: list[np.ndarray] = []
    lab: list[int] = []
    for f in fps:
        d = [float(np.linalg.norm(f - h)) for h in heads]
        if d and min(d) < FP_DIST:
            lab.append(int(np.argmin(d)))
        else:
            heads.append(f)
            lab.append(len(heads) - 1)
    return lab


def measure(work: Path, args_json: Path | None = None) -> dict:
    args_json = args_json or work / "assemble.audio.args.json"
    a = json.loads(args_json.read_text())["audio"]
    dry_p = str(args_json.parent / a[[k for k, x in enumerate(a) if x == "-i"][2] + 1])  # input 2 = the sfx stem (assemble.py order)
    with tempfile.TemporaryDirectory() as td:
        vo, so = stems(args_json, Path(td))
        voice, heard, dry = _load(str(vo)), _load(str(so)), _load(dry_p)
    lv_v, lv_s, lv_d = _db(_peak(voice)), _db(_peak(heard)), _db(_rms(dry))
    n = min(len(lv_v), len(lv_s), len(lv_d))
    evs = [(s, e) for s, e in events(dry) if s < n]
    rows = []
    for s, e in evs:
        top = s + int(np.argmax(lv_s[s:min(e + 1, n)]))
        w0, w1 = max(0, s + round(EV_WIN[0] / HOP)), min(n, s + round(EV_WIN[1] / HOP))
        vw = lv_v[w0:w1]
        speech = vw[vw > SPEECH_PEAK]  # a pause under the event: no voice to be heard over, the SFX only needs to sound
        ref = float(np.median(speech)) if len(speech) else None
        rel = round(float(lv_s[top]) - ref, 1) if ref is not None else None
        seg = dry[s * int(SR * HOP):(e + 1) * int(SR * HOP)]
        rows.append({"t": round(s * HOP, 2), "len": round((e - s + 1) * HOP, 2), "sfx_db": round(float(lv_s[top]), 1),
                     "voice_db": None if ref is None else round(ref, 1), "rel_db": rel,
                     "heard": rel is None and float(lv_s[top]) > -45 or rel is not None and rel >= REL_MIN,
                     "fp": fingerprint(seg if len(seg) >= 256 else np.pad(seg, (0, 256 - len(seg))))})
    lab = groups([r.pop("fp") for r in rows])
    for r, g in zip(rows, lab):
        r["sound"] = g
    dur = n * HOP
    ev_p = Path(dry_p).with_name("sfx.events.json")  # make_beds: [t, gain, "role:file" | null] per put sound
    roles = [str(e[2]).split(":")[0] for e in (json.loads(ev_p.read_text()) if ev_p.is_file() else []) if e[2]]
    roles = [r for r in roles if r not in TEXTURE]
    cnt = np.bincount(lab) if lab else np.zeros(0, int)
    rel = [r["rel_db"] for r in rows if r["rel_db"] is not None]
    # how many dB to add to sfx_db so HEARD_MIN of the events reach REL_MIN + 1 (the duck makes it approximate: re-measure)
    lift = lift_needed(rel, len(rows), sum(1 for r in rows if r["rel_db"] is None and r["heard"]))
    return {"work": str(work), "dur_s": round(dur, 1), "events": len(rows), "per_min": round(len(rows) / dur * 60, 1) if dur else 0,
            "heard_share": round(sum(r["heard"] for r in rows) / len(rows), 2) if rows else 0.0,
            "rel_db_median": round(float(np.median(rel)), 1) if rel else None,
            "lift_db": lift, "distinct": len(cnt), "top_share": round(float(cnt.max() / cnt.sum()), 2) if len(cnt) else 0.0, "rows": rows,
            "roles": {r: roles.count(r) for r in sorted(set(roles))}, "events_file": ev_p.is_file()}


def lift_needed(rel: list[float], n: int | None = None, pause_heard: int = 0) -> float | None:
    """dB to add to sfx_db so that the gate passes, counted as the gate counts: n events in all (default len(rel)), of them
    pause_heard over a pause (no voice: heard without rel_db); the gate wants round(heard / n, 2) >= HEARD_MIN, so the
    k-th loudest event under the voice must reach REL_MIN (+1 dB margin). None: no lift passes it (too many quiet events
    in pauses). 2026-12-19: np.quantile interpolated between events and said "~0.1 dB" where a short needed 1.8."""
    n = len(rel) if n is None else n
    if not n:
        return None
    k = next(k for k in range(n + 1) if round(k / n, 2) >= HEARD_MIN)
    need = k - pause_heard
    if need <= 0:
        return 0.0
    if need > len(rel):
        return None
    return round(max(REL_MIN + 1 - sorted(rel, reverse=True)[need - 1], 0.0), 1)


def silent_minutes(r: dict) -> list[int]:
    """the full minutes of the film with fewer than LONG_EACH_MIN heard events"""
    heard = [int(x["t"] // 60) for x in r["rows"] if x["heard"]]
    return [m for m in range(int(r["dur_s"] // 60)) if heard.count(m) < LONG_EACH_MIN]


def problems(r: dict, fmt: str = "short") -> list[str]:
    bad = []
    if r["per_min"] > PER_MIN_MAX[fmt]:
        bad.append(f"{r['events']} SFX in {r['dur_s']} s = {r['per_min']}/min, want <= {PER_MIN_MAX[fmt]:g}/min for a {fmt}: too many, they get in the way")
    if r["per_min"] < PER_MIN_MIN[fmt]:
        bad.append(f"{r['events']} SFX in {r['dur_s']} s = {r['per_min']}/min, want >= {PER_MIN_MIN[fmt]:g}/min")
    if r["events"] and r["heard_share"] < HEARD_MIN:
        quiet = [f"{x['t']}s ({x['rel_db']} dB)" for x in r["rows"] if not x["heard"]][:8]
        bad.append(f"only {r['heard_share']:.0%} of SFX heard (want >= {HEARD_MIN:.0%}; under the voice by more than "
                   f"{-REL_MIN:g} dB): {', '.join(quiet)} - "
                   + (f"raise sfx_db by ~{r['lift_db']} dB / ease sfx_duck" if r["lift_db"] is not None
                      else "no sfx_db lift passes it: quiet sounds in the pauses, make them louder in make_beds"))
    if fmt == "long":
        quiet_min = silent_minutes(r)
        if quiet_min:
            bad.append(f"{len(quiet_min)} minute(s) of the long with fewer than {LONG_EACH_MIN} heard SFX: "
                       f"{', '.join(f'{m}:00' for m in quiet_min[:10])} (real FX on the drawn events of every minute)")
    loud = [f"{x['t']}s (+{x['rel_db']} dB)" for x in r["rows"] if x["rel_db"] is not None and x["rel_db"] > REL_MAX][:8]
    if loud:
        bad.append(f"SFX louder than the voice by > {REL_MAX:g} dB (covers words): {', '.join(loud)}")
    if r["events"] >= 8 and r["distinct"] < DISTINCT_MIN:
        bad.append(f"{r['distinct']} distinct sounds for {r['events']} SFX, want >= {DISTINCT_MIN}")
    if r.get("rel_db_median") is not None and r["rel_db_median"] > MEDIAN_MAX:
        bad.append(f"SFX too loud: median {r['rel_db_median']} dB vs the voice, want <= {MEDIAN_MAX:g} (lower sfx_db by ~{r['rel_db_median'] - MEDIAN_MAX + 1:.0f} dB)")
    roles = r.get("roles") or {}
    if r.get("events_file") is False:  # said, not silent: without the list of put sounds the family gates cannot run
        print("sfx_audible: no sfx.events.json beside the dry track, the sound families were not checked", file=sys.stderr)
    if sum(roles.values()) >= ROLES_FROM:
        top = max(roles, key=lambda k: roles[k])
        if roles[top] / sum(roles.values()) > ROLE_SHARE_MAX:
            bad.append(f"the {top!r} family is {roles[top] / sum(roles.values()):.0%} of the sounds (> {ROLE_SHARE_MAX:.0%}): map the elements to their own sounds (music/scene_sfx.py)")
        if len(roles) < ROLES_MIN:
            bad.append(f"{len(roles)} sound families for {sum(roles.values())} sounds, want >= {ROLES_MIN}: {sorted(roles)}")
    if r["events"] >= 8 and r["top_share"] > SHARE_MAX:
        bad.append(f"one sound is {r['top_share']:.0%} of all SFX (> {SHARE_MAX:.0%}): the same FX over and over")
    return bad


def film_format(work: Path, argv: list[str]) -> str:
    """"long" for a long: --long, a work dir with plan_long.json, or run_v4's render dir of the long ($R/long; it passes
    no flag, so until 2026-12-14 the long's mix was judged as a short: 24/min allowed, no minute floor)"""
    return "long" if "--long" in argv or (work / "plan_long.json").exists() or work.name == "long" else "short"


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    work = Path(argv[0])
    try:
        r = measure(work)
    except (OSError, ValueError, KeyError, IndexError, subprocess.CalledProcessError) as e:
        print(f"sfx_audible: cannot measure {work}: {e}", file=sys.stderr)
        return 2
    fmt = film_format(work, argv)
    bad = problems(r, fmt)
    if "--json" in argv:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    print(f"sfx_audible {work.name} (judged as a {fmt}): {r['events']} SFX, {r['per_min']}/min, heard {r['heard_share']:.0%}, median "
          f"{r['rel_db_median']} dB vs voice, {r['distinct']} distinct, top {r['top_share']:.0%}")
    for b in bad:
        print("  FAIL", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
