#!/usr/bin/env python3
"""style_diff.py: our short against the reference shorts, metric by metric, before it goes to Kamil.

Kamil 2026-12-05: "czy nie da się tego zrobić bardziej efektywnie, żeby realnie z większym prawdopodobieństwem sklonować
te style" - his eye was the only check of pacing and format shares (full face 3 % vs ~23 % in the refs surfaced only when he
asked). The numbers come from style_measure.analyse (calibrated on the refs 2026-12-01, ADR-0035).

  python3 style_diff.py bands <ref.mp4>... [-o style/ref_bands.json]   measure the refs, write p10/p50/p90 per metric, for
                                                                       all refs ("all") and per creator (the file's folder)
  python3 style_diff.py <short.mp4> [--bands ...] [--creator NAME]      table: ours vs the band, OUT where outside p10..p90
The creators differ on purpose (Kamil 2026-12-05: "style się trochę różnią, ale dzięki temu będziemy mieli wiedzę i
możliwości, które są składową wszystkich twórców"): --creator compares with one style; without it the table also names the
creator whose band ours fits best.

  python3 style_diff.py <short.mp4> --plan plan.json                  the gate of the shorts loop (run_short.sh): exit 1 while a
                                                                       metric is OUT and the plan does not name why in
                                                                       "style_ok": {"<metric path>": "<reason, >= 10 chars>"}
Without --plan it reports only (exit 0 after a measured run; 2 = usage / bands missing). Phase A 2026-12-05: as a report it
failed nothing, so short "bramka" went to Kamil 3/15 OUT; Kamil's bar is "equal or better than the refs" (DIRECTION.md).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BANDS = HERE / "style" / "ref_bands.json"
CREATORS = HERE / "style" / "ref_creators.json"
MIN_N = 5  # a numeric band from fewer refs, or with p10 == p90, gives "?" instead of a verdict

# (dotted path in style_measure.analyse output, what it means for Kamil)
METRICS: list[tuple[str, str]] = [
    ("layout.share_of_time.full_face", "share of time: face full screen"),
    ("layout.share_of_time.split", "share of time: speaker tile at the bottom"),
    ("layout.share_of_time.graphic", "share of time: full-screen explanation"),
    ("layout.switch_per_min", "format changes per minute"),
    ("layout.state_runs_s.full_face.p50", "median full-face shot, s"),
    ("layout.state_runs_s.split.p50", "median tile shot, s"),
    ("layout.state_runs_s.graphic.p50", "median explanation shot, s"),
    ("cuts.per_min", "hard cuts per minute"),
    ("change_major.interval_s.p50", "median time between big visual changes, s"),
    ("change_major.longest_static_hold_s", "longest stretch without a big change, s"),
    ("split.graphic_h_frac.p50", "drawing height over the tile, share of H"),
    ("elements_proxy.blobs.p50", "pieces on screen (proxy)"),
    ("hook.first_overlay_change_s", "first movement over the picture, s"),
    ("start_state", "format of the first second"),
    ("end_state", "format of the last second"),
]


def get(d: dict, path: str) -> Any:
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def edge_state(samples: list[dict], first: bool, span: float = 1.0) -> str | None:
    """the most common layout state in the first / last `span` seconds (style_measure samples every 0.25 s)"""
    if not samples:
        return None
    t_end = samples[-1]["t"]
    pick = [s["state"] for s in samples if (s["t"] < span if first else s["t"] > t_end - span) and s.get("state")]
    return max(set(pick), key=pick.count) if pick else None


# a whole-frame metric OUT over the band passes when the same count in the cards' zone alone is inside it: the excess is the
# room behind the face, not pieces (five shorts, 2026-12-18/19: 7.5-8.5 on the whole frame against 7.1 of the references, 3-4 on the
# cards). Conservative: the cards' zone is held to the references' WHOLE frames
CARD_ZONE_OK = {"elements_proxy.blobs.p50": "elements_proxy.blobs_cards.p50"}


def metrics(m: dict) -> dict[str, Any]:
    out = {path: get(m, path) for path, _ in METRICS if "." in path}
    out.update({alt: get(m, alt) for alt in CARD_ZONE_OK.values()})
    out["start_state"] = edge_state(m.get("_samples", []), True)
    out["end_state"] = edge_state(m.get("_samples", []), False)
    return out


def pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 3)


def bands(per_video: list[dict[str, Any]]) -> dict[str, Any]:
    """numbers -> p10/p50/p90 over the videos that have them; states -> share of videos per state"""
    out: dict[str, Any] = {}
    for path, _ in METRICS:
        vals = [v[path] for v in per_video if v.get(path) is not None]
        if not vals:
            continue
        if all(isinstance(x, (int, float)) for x in vals):
            out[path] = {"p10": pct(vals, 0.1), "p50": pct(vals, 0.5), "p90": pct(vals, 0.9), "n": len(vals)}
        else:
            out[path] = {"share": {s: round(vals.count(s) / len(vals), 2) for s in sorted(set(vals))}, "n": len(vals)}
    return out


def compare(ours: dict[str, Any], band: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    """(metric, ours, band, verdict) rows; verdict OUT when a number is outside p10..p90 or a state < 20 % of the refs"""
    rows = []
    for path, what in METRICS:
        b, v = band.get(path), ours.get(path)
        if b is None:
            rows.append((what, str(v), "no band", "?"))
        elif v is None:
            rows.append((what, "not measured", band_txt(b), "?"))
        elif "share" in b:
            s = b["share"].get(v, 0.0)
            rows.append((what, str(v), ", ".join(f"{k} {round(100 * x)} %" for k, x in b["share"].items()), "ok" if s >= 0.2 else "OUT"))
        elif b["n"] < MIN_N or b["p10"] == b["p90"]:  # too few refs or one value: a band that fails everything else (pg-review data-1)
            rows.append((what, f"{v:g}", band_txt(b), "?"))
        else:
            rows.append((what, f"{v:g}", band_txt(b), "ok" if b["p10"] <= v <= b["p90"] else "OUT"))
    return rows


WAIVE_MIN = 10  # a reason shorter than this is not a reason (film_check SKIP_MIN)


def gate(rows: list[tuple[str, str, str, str]], waive: dict, ours: dict | None = None,
         ref_band: dict | None = None) -> tuple[list[str], list[str]]:
    """(failures, notes) over compare()'s rows (METRICS order). A failure: an OUT row, or a metric of ours that was not
    measured (pg-review 2026-12-05: a measure that broke passed silently), the plan not waiving it with a reason. A note:
    a metric with no ref band or too few refs ("?"), printed so the gap is seen, not failed (the band is the refs' gap)"""
    bad, notes = [], []
    for (path, _), (what, v, band, verdict) in zip(METRICS, rows, strict=True):
        why = str(waive.get(path) or "")
        waived = len(why.strip()) >= WAIVE_MIN
        alt = CARD_ZONE_OK.get(path)
        b, cv = (ref_band or {}).get(path), (ours or {}).get(alt) if alt else None
        if verdict == "OUT" and not waived and b and cv is not None and (ours or {}).get(path, 0) > b["p90"] and b["p10"] <= cv <= b["p90"]:
            notes.append(f"{path} ({what}): ours {v}, refs {band_txt(b)}: OUT on the whole frame, the cards' zone {cv:g} is inside: passes")
            continue
        if (verdict == "OUT" or v == "not measured") and not waived:
            bad.append(f"{path} ({what}): ours {v}, refs {band}" + (f"; waiver {why!r} is no reason" if why else ""))
        elif verdict == "?":
            notes.append(f"{path} ({what}): ours {v}, refs {band}: no verdict")
    return bad, notes


def band_txt(b: dict) -> str:
    return f"{b['p10']:g} / {b['p50']:g} / {b['p90']:g}" if "p10" in b else str(b.get("share"))


def table(rows: list[tuple[str, str, str, str]]) -> str:
    lines = ["| metric | ours | refs p10 / p50 / p90 | |", "|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
    out = sum(1 for r in rows if r[3] == "OUT")
    return "\n".join(lines) + f"\n\nstyle_diff: {out} of {len(rows)} metrics outside the refs' band"


def creators(path: Path = CREATORS) -> dict[str, str]:
    """ref folder -> creator (style/ref_creators.json); a folder not in it is its own creator"""
    if not path.exists():
        return {}
    try:
        m = json.loads(path.read_text())
    except ValueError as e:  # a broken map only loses the grouping, not the comparison
        print(f"style_diff: {path} unreadable ({e}): each ref folder counts as its own creator", file=sys.stderr)
        return {}
    return {k: v for k, v in m.items() if not k.startswith("_") and isinstance(v, str)} if isinstance(m, dict) else {}


def closest(ours: dict[str, Any], allb: dict[str, Any], who: dict[str, str], top: int = 4) -> str:
    """the creators whose band ours fits best; a creator with several channels counts once, with its best channel"""
    fit: dict[str, tuple[int, str]] = {}
    for c, b in allb.items():
        if c == "all":
            continue
        n, name = sum(r[3] == "ok" for r in compare(ours, b)), who.get(c, c)
        if name not in fit or n > fit[name][0]:
            fit[name] = (n, c)
    return ", ".join(f"{name} {n}" + (f" ({c})" if name != c else "") for name, (n, c) in sorted(fit.items(), key=lambda x: -x[1][0])[:top])


def main(argv: list[str]) -> int:
    if argv[:1] == ["bands"]:
        ap = argparse.ArgumentParser(prog="style_diff.py bands")
        ap.add_argument("refs", nargs="+"); ap.add_argument("-o", default=str(BANDS))
        a = ap.parse_args(argv[1:])
        import style_measure  # heavy (cv2, YuNet): only when measuring
        per = []
        for r in a.refs:
            per.append({"file": r, **metrics(style_measure.analyse(r))})
            print(f"measured {r}", file=sys.stderr, flush=True)
        by: dict[str, list[dict]] = {}
        for v in per:
            by.setdefault(Path(v["file"]).parent.name, []).append(v)
        Path(a.o).write_text(json.dumps({"source": "style_diff.py bands (style_measure.analyse)", "videos": [f"{Path(p['file']).parent.name}/{Path(p['file']).name}" for p in per],
                                         "bands": {"all": bands(per), **{c: bands(vs) for c, vs in sorted(by.items())}}},
                                        ensure_ascii=False, indent=1) + "\n")
        print(f"bands of {len(per)} refs -> {a.o}")
        return 0
    ap = argparse.ArgumentParser(prog="style_diff.py")
    ap.add_argument("video"); ap.add_argument("--bands", default=str(BANDS)); ap.add_argument("--json", help="write ours here")
    ap.add_argument("--creator", default="all", help="one creator's band (folder name of its refs), default all refs")
    ap.add_argument("--plan", help="gate mode: the short's plan.json (its \"style_ok\" waivers); exit 1 on an unwaived OUT")
    a = ap.parse_args(argv)
    if not Path(a.bands).exists():
        print(f"style_diff: no bands at {a.bands} (style_diff.py bands <ref.mp4>...)", file=sys.stderr)
        return 2
    import style_measure
    ours = metrics(style_measure.analyse(a.video))
    if a.json:
        Path(a.json).write_text(json.dumps(ours, indent=1) + "\n")
    allb = json.loads(Path(a.bands).read_text())["bands"]
    if a.creator not in allb:
        print(f"style_diff: no creator {a.creator!r} in {a.bands}: {', '.join(allb)}", file=sys.stderr)
        return 2
    print(f"## vs {a.creator}\n\n" + table(compare(ours, allb[a.creator])))
    near = closest(ours, allb, creators())
    if near:
        print("closest styles (metrics inside the band): " + near)
    if not a.plan:
        return 0
    bad, notes = gate(compare(ours, allb[a.creator]), json.loads(Path(a.plan).read_text()).get("style_ok") or {}, ours,
                      allb[a.creator])
    for n in notes:
        print(f"NOTE style {n}")
    for b in bad:
        print(f"FAIL style {b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
