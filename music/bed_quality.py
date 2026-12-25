#!/usr/bin/env python3
"""bed_quality.py <music file> [...]: does a bed sound produced like the music under highly rated channels, or like a demo?

Kamil 2026-12-14 (NOTES_LOG 215): the music must reach "takiej jakosci produkcji jak stockowe muzyki", "musisz sobie miec
jakas skale porownania do stockowych muzyk wysoko ocenianych ... jak nie pewny to utrzymuj muzyke ciszej".
bed_scale.py stops a drone or a swelling bed; this gate measures the production of the bed against a stored distribution:
  lufs_i      integrated loudness (EBU R128, ffmpeg ebur128)
  true_peak   true peak, dBTP (ffmpeg ebur128 peak=true)
  lra         loudness range, LU (ffmpeg ebur128)
  crest_db    sample peak over the RMS of the playing frames, dB
  low_db      share of the 20-250 Hz power in 20-16000 Hz, dB
  mid_db      share of the 250-4000 Hz power, dB
  high_db     share of the 4000-16000 Hz power, dB (16 kHz: the AAC cut of YouTube audio)
  tilt_db     low over mid power (20-250 Hz vs 250-4000 Hz), dB: the band balance as one number
  width_db    side over mid power (S=(L-R)/2, M=(L+R)/2), dB; mono reads WIDTH_FLOOR
References (music/bed_refs.json: date, one row of numbers per reference, p10/p50/p90; no recording and no channel names): the
music Demucs (htdemucs) separated from the first 60 s of 40 videos of 10 reference channels (style/REF-music.md). Such a stem is
the bed as it sits in a finished video: under a voice, ducked, with the video's sound effects in it. A measure is judged only when it survives that path: four of our own A/B beds were measured raw and as a stem of their
A/B mix (the same Demucs run), and only the measures that moved <= TRANSFER_MAX there are judged (bed_refs.json "transfer",
"judged"; built 2026-12-14: tilt_db and width_db moved <= 1.5 dB (0.9, 1.4); lra +3..+6 LU, crest +7..+11 dB and high_db +3..+54 dB
moved with the ducking and the SFX, lufs_i / true_peak are the level under the voice: these are reported, not judged; low_db
and mid_db are reported, tilt_db judges them once). With two judged measures FAIL_MIN 2 means both off the scale.
FAIL when a window lies outside p10-p90 of the references in >= FAIL_MIN judged measures.
A scale of your own references (docs/music-scale.md: Demucs, the folders, step by step):
  bed_quality.py --build-refs <out json> <references dir> <calibration dir>
    <references dir>/<id>.json = {"id", "channel", "music_frac": share of the time with music} and its music
    <references dir>/sep/htdemucs/<id>/no_vocals.wav (Demucs: --two-stems vocals); an id "mix__<name>" is one of your own mixes,
    separated the same way, and <calibration dir>/<name>.bed.wav is the bed it was made with (at least 2 of them)
Windows judged: the opening WINDOW_S, 10 s past each join of an ACE bed, and every EVERY_S of a long bed.
Exit 1 = FAIL (another seed or card; or, when not sure, the music quieter: Kamil "utrzymuj muzyke ciszej"), 2 = unreadable.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

SR, WINDOW_S, EVERY_S = 44100, 60.0, 300.0
MEASURES = ("lufs_i", "true_peak", "lra", "crest_db", "low_db", "mid_db", "high_db", "tilt_db", "width_db")
# low_db and mid_db are near complements (the 4-16 kHz share is a few %): a bass-light bed is under in one and over in the other,
# one fact counted twice (2026-12-14: every reference that failed leave-one-out failed on that pair alone). tilt_db holds it once
REDUNDANT = ("low_db", "mid_db")
FAIL_MIN = 2
TRANSFER_MAX = 1.5  # a measure the mix-and-separate path moves more than this (dB / LU) is not judged against the stems
WIDTH_FLOOR = -40.0
BANDS = {"low_db": (20.0, 250.0), "mid_db": (250.0, 4000.0), "high_db": (4000.0, 16000.0)}
REFS = Path(__file__).with_name("bed_refs.json")
# reference stems kept: the reference channels only (ids of our own films start with two digits and "__short"), and only a video
# whose stem holds music most of the time ("music_frac"; a stem of sound effects and silence is no music scale)
MUSIC_FRAC_MIN = 0.5
NOT_REFERENCE = re.compile(r"^(\d\d__short|mix__)")
CALIBRATION = re.compile(r"^mix__(.+)$")  # our own beds mixed under a voice and separated again


def load(path: str, seconds: float = WINDOW_S, skip: float = 0.0) -> np.ndarray:
    """stereo float32 (n, 2) at SR through ffmpeg (a mono file is doubled); ValueError when under a second is decoded"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{skip:g}", "-t", f"{seconds:g}", "-i", path, "-ac", "2", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True, check=False)
    y = np.frombuffer(r.stdout, dtype=np.float32)
    if r.returncode != 0 or len(y) < 2 * SR:
        raise ValueError(f"{path}: no audio decoded at {skip:g} s ({r.stderr.decode(errors='replace').strip()[:200]})")
    return y[: len(y) // 2 * 2].reshape(-1, 2)


def r128(path: str, seconds: float = WINDOW_S, skip: float = 0.0) -> dict:
    """integrated loudness, loudness range and true peak of the window (ffmpeg ebur128 summary)"""
    r = subprocess.run(["ffmpeg", "-nostats", "-v", "info", "-ss", f"{skip:g}", "-t", f"{seconds:g}", "-i", path,
                        "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, check=False)
    txt = r.stderr.decode(errors="replace")
    summ = txt[txt.rfind("Summary:"):]
    vals = {k: re.search(rf"{k}:\s+(-?[\d.]+|-inf)", summ) for k in ("I", "LRA", "Peak")}
    if r.returncode != 0 or not all(vals.values()):
        raise ValueError(f"{path}: ebur128 gave no summary at {skip:g} s")
    num = {k: float(m.group(1)) if m and m.group(1) != "-inf" else -120.0 for k, m in vals.items()}
    return {"lufs_i": num["I"], "lra": num["LRA"], "true_peak": num["Peak"]}


def shape(y: np.ndarray) -> dict:
    """crest, band balance and stereo width of a stereo window at SR (numpy only)"""
    mono = y.mean(axis=1)
    frame = int(0.05 * SR)
    n = len(mono) // frame
    fr = mono[: n * frame].reshape(n, frame)
    frms = np.sqrt((fr ** 2).mean(axis=1))
    playing = frms > frms.max() * 10 ** (-40 / 20)  # silence gaps of a stem do not dilute the RMS
    rms = float(np.sqrt((fr[playing] ** 2).mean())) if playing.any() else 0.0
    crest = 20 * np.log10(float(np.abs(y).max()) / rms) if rms > 0 else 0.0
    nfft, hop = 4096, 2048
    m = 1 + (len(mono) - nfft) // hop
    idx = np.arange(nfft)[None, :] + hop * np.arange(m)[:, None]
    # power of both channels, not of their sum: what is out of phase between them is still heard on headphones
    psd = (np.abs(np.fft.rfft(y[:, 0][idx] * np.hanning(nfft), axis=1)) ** 2).mean(axis=0) \
        + (np.abs(np.fft.rfft(y[:, 1][idx] * np.hanning(nfft), axis=1)) ** 2).mean(axis=0)
    f = np.fft.rfftfreq(nfft, 1 / SR)
    tot = psd[(f >= 20) & (f < 16000)].sum() + 1e-20
    pw = {k: float(psd[(f >= lo) & (f < hi)].sum()) for k, (lo, hi) in BANDS.items()}
    out = {k: round(float(10 * np.log10(v / tot + 1e-12)), 2) for k, v in pw.items()}
    out["tilt_db"] = round(float(10 * np.log10((pw["low_db"] + 1e-20) / (pw["mid_db"] + 1e-20))), 2)
    mid, side = (y[:, 0] + y[:, 1]) / 2, (y[:, 0] - y[:, 1]) / 2
    em, es = float((mid ** 2).mean()), float((side ** 2).mean())
    width = 10 * np.log10(es / em) if es > 0 and em > 0 else WIDTH_FLOOR
    return {"crest_db": round(float(crest), 2), **out, "width_db": round(max(WIDTH_FLOOR, float(width)), 2)}


def measure(path: str, skip: float = 0.0, seconds: float = WINDOW_S) -> dict:
    """every measure of one window; ValueError = unreadable"""
    return {**r128(path, seconds, skip), **shape(load(path, seconds, skip))}


def scale(rows: list[dict]) -> dict:
    """p10 / p50 / p90 of each measure over the reference rows"""
    return {k: {f"p{q}": round(float(np.percentile([r[k] for r in rows], q)), 2) for q in (10, 50, 90)} for k in MEASURES}


def refs(path: Path = REFS) -> dict:
    """the stored scale; ValueError when it lacks the judged measures' p10/p90"""
    d = json.loads(path.read_text())
    if not isinstance(d, dict) or not isinstance(d.get("scale"), dict) or not d.get("judged") \
            or any(k not in d["scale"] or k not in MEASURES for k in d["judged"]):
        raise ValueError(f"{path}: no judged measures with a p10/p90 scale")
    return d


def judged_of(transfer: dict) -> list[str]:
    """the measures the mix-and-separate path keeps (every calibration pair moved them <= TRANSFER_MAX)"""
    return [k for k in MEASURES if k not in REDUNDANT and k in transfer and transfer[k]["max_abs"] <= TRANSFER_MAX]


def judge(m: dict, sc: dict, judged: list[str] | tuple) -> list[str]:
    """the judged measures outside p10-p90 of the references (each one a reason); FAIL needs >= FAIL_MIN of them"""
    out = []
    for k in judged:
        lo, hi = sc[k]["p10"], sc[k]["p90"]
        if m[k] < lo: out.append(f"{k} {m[k]:g} under p10 {lo:g}")
        elif m[k] > hi: out.append(f"{k} {m[k]:g} over p90 {hi:g}")
    return out


def windows(path: str, joins: list[float] | tuple = ()) -> list[float]:
    """the opening, 10 s past each join, and every EVERY_S of a long bed (a start within 30 s of another is dropped)"""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, check=False)
    try: dur = float(r.stdout.strip())
    except ValueError: dur = WINDOW_S
    cand = sorted({0.0, *[j + 10.0 for j in joins], *np.arange(EVERY_S, max(0.0, dur - 30.0), EVERY_S).tolist()})
    out: list[float] = []
    for t in cand:
        if t < dur - 5.0 and all(abs(t - s) >= 30.0 for s in out): out.append(float(t))
    return out


def bed_report(path: str, joins: list[float] | tuple = (), ref: dict | None = None) -> list[dict]:
    """one row per window: start, measures, reasons, fail; ValueError when the opening cannot be read"""
    ref = ref or refs()
    sc, judged = ref["scale"], ref["judged"]
    rows = []
    for k, t in enumerate(windows(path, joins)):
        try: m = measure(path, skip=t)
        except ValueError:
            if k: continue  # a late window in the bed's last seconds
            raise
        why = judge(m, sc, judged)
        rows.append({"at": t, **m, "outside": why, "fail": len(why) >= FAIL_MIN})
    return rows


def bed_problems(path: str, joins: list[float] | tuple = ()) -> list[str]:
    """what make_beds stops on: each failing window with its reasons (empty = on the scale)"""
    ref = refs()
    return [f"{int(r['at'] // 60)}:{r['at'] % 60:02.0f}: {len(r['outside'])} of {len(ref['judged'])} measures off the reference scale ({'; '.join(r['outside'])})"
            for r in bed_report(path, joins, ref) if r["fail"]]


def document(head: dict, pairs: list[dict], rows: list[dict]) -> str:
    """the scale's JSON: the head indented, the calibration pairs and the references one row a line"""
    one = lambda xs: "[\n" + ",\n".join(f"  {json.dumps(x, ensure_ascii=False)}" for x in xs) + "\n ]"
    return json.dumps(head, indent=1, ensure_ascii=False)[:-2] + f',\n "calibration": {one(pairs)},\n "references": {one(rows)}\n}}\n'


def build_refs(out: str, ref_dir: str, ab_dir: str) -> int:
    """measure the reference stems (kept by music_frac) and the calibration pairs (stem of a mix vs its raw bed) -> the scale
    JSON with the judged measures. Numbers only: no path, no video id, channels as letters"""
    base = Path(ref_dir)
    rows, pairs = [], []
    for j in sorted(base.glob("*.json")):
        info = json.loads(j.read_text())
        stem = base / "sep" / "htdemucs" / info["id"] / "no_vocals.wav"
        cal = CALIBRATION.match(info["id"])
        raw = Path(ab_dir) / f"{cal.group(1)}.bed.wav" if cal else None
        if raw is not None and raw.exists() and stem.exists():
            s, r = measure(str(stem)), measure(str(raw))
            pairs.append({k: round(s[k] - r[k], 2) for k in MEASURES})
            continue
        if NOT_REFERENCE.match(info["id"]) or (info.get("music_frac") or 0) < MUSIC_FRAC_MIN or not stem.exists():
            continue
        try: m = measure(str(stem))
        except ValueError as e:
            print(f"skip {stem}: {e}", file=sys.stderr); continue
        rows.append({"channel": info.get("channel"), "music_frac": info.get("music_frac"), **m})
        print(f"ref {info['id']}: " + ", ".join(f"{k} {m[k]:g}" for k in MEASURES), flush=True)
    if len(rows) < 5:
        print(f"bed_quality: only {len(rows)} reference stems with music under {base}: no scale (want >= 5)", file=sys.stderr); return 2
    if len(pairs) < 2:
        print(f"bed_quality: {len(pairs)} calibration pairs (mix__<name> stem + {ab_dir}/<name>.bed.wav): cannot tell which measures survive", file=sys.stderr); return 2
    transfer = {k: {"median": round(float(np.median([p[k] for p in pairs])), 2), "max_abs": round(max(abs(p[k]) for p in pairs), 2)}
                for k in MEASURES}
    judged = judged_of(transfer)
    if len(judged) < FAIL_MIN:
        print(f"bed_quality: only {judged} survive the mix-and-separate path: no gate", file=sys.stderr); return 2
    names = sorted({str(r["channel"]) for r in rows})
    rows = [{**r, "channel": f"{names.index(str(r['channel'])) + 1:02d}"} for r in rows]
    Path(out).write_text(document({
        "_doc": "music/bed_quality.py reference scale: the music (Demucs, two stems) of the first 60 s of the reference channels' videos, "
                "numbers only; judged = the measures the calibration pairs (our own beds, raw and separated from their mix) moved <= "
                f"{TRANSFER_MAX} dB; the rest are reported only",
        "built": time.strftime("%Y-%m-%d"), "music_frac_min": MUSIC_FRAC_MIN, "window_s": WINDOW_S, "n": len(rows),
        "channels": len(names), "judged": judged, "fail_min": FAIL_MIN, "transfer": transfer, "scale": scale(rows)}, pairs, rows))
    print(f"bed_quality: {len(rows)} references from {len(names)} channels, {len(pairs)} calibration pairs, judged {judged} -> {out}")
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr); return 2
    if argv[0] == "--build-refs":
        if len(argv) != 4:
            print("bed_quality.py --build-refs <out json> <references dir> <calibration dir>", file=sys.stderr); return 2
        return build_refs(argv[1], argv[2], argv[3])
    as_json = argv[0] == "--json"
    rc, report = 0, {}
    for p in argv[1:] if as_json else argv:
        jf = Path(p).with_name("music.joins.json")
        try:
            joins = json.loads(jf.read_text())["joins"] if jf.exists() else []
            rows = bed_report(p, joins)
        except (ValueError, KeyError, TypeError) as e:
            print(f"bed_quality: FAILED to measure ({e})"); return 2
        report[p] = rows
        bad = [r for r in rows if r["fail"]]
        if not as_json:
            for r in rows:
                print(f"bed_quality: {p} @{r['at']:g}s: " + ", ".join(f"{k} {r[k]:g}" for k in MEASURES)
                      + f": {'FAIL ' + '; '.join(r['outside']) if r['fail'] else 'OK' + (' (' + '; '.join(r['outside']) + ')' if r['outside'] else '')}")
        rc = rc or (1 if bad else 0)
    if as_json: print(json.dumps(report, indent=1))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
