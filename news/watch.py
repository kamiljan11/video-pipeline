"""G6: watch the whole episode before it can be called ready (Kamil 2026-12-11: "bramka, co ogląda i pilnuje całości";
the monthly automatic task builds on this, so a film nobody looked at must never pass).

Two layers, both required:
  1. measured   on out/odcinek.mp4, split into its real parts (out/list.txt + out/parts/*.mp4 lengths):
                frozen picture inside a story, black frames, silence, air time vs the story's tier (story_strength.py),
                the same phrase repeated across segments (a person does not say it three times in one episode)
  2. looked at  check/watch/<id>.png: a sheet of frames every SHEET_EVERY s for every segment. The reviewer (the Claude
                session that runs the task) opens every sheet, goes through CHECKLIST and writes check/watch/review.json:
                {"video": <fingerprint printed by `sheets`>, "segments": {"<id>": {"ok": true|false, "notes": "..."}}}
                The review counts only for the exact film it was written for (fingerprint) and must cover every segment.
    python3 watch.py sheets    # measured layer + sheets; prints the fingerprint and the checklist; exit 1 on a measured fail
    python3 watch.py gate      # exit 0 only when the measured layer passes and review.json is complete, current and all ok
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import blocks
import paths

ROOT = paths.EPISODE  # episode folder (ADR-0050)
OUT = ROOT / "out/odcinek.mp4"
WATCH = ROOT / "check/watch"
SHEET_EVERY = 3          # seconds between frames on a sheet
FREEZE_S = 6.0           # picture standing still longer than this inside a story = the scroll or the recording stalled
STILL_OK = ("00-intro", "17-koniec", "00-haczyk")  # parts where a still picture is the design (end screen, title)
BLACK_S = 0.5
SILENCE_S = 2.5          # longer quiet in the mix = a dropped sentence or a broken join (gaps between parts are 0.5 s)
TIER_SLACK = 0.25        # air time may miss the tier range by this share before it fails
REPEAT_N = 5             # the same 5 words in 3 or more segments = a verbal tic
REPEAT_MIN_SEGMENTS = 3
CHECKLIST = """For every sheet (one segment), answer ok only if all hold; otherwise ok=false and say what to fix:
 1. The screen shows the page or picture the voice talks about in this segment (not another story, not a card instead of a page).
 2. The page moves with the story: scroll or highlight changes across the frames, no long stretch of the same frame.
 3. Nothing on screen that must not be there: cookie or consent banner, login wall, error page, captcha, ad over the text,
    private data, a broken layout, a blank page.
 4. Text on screen is readable at 1080p (not tiny, not cut off), the date or headline the voice quotes is visible at some point.
 5. Card or caption (if any) matches the story: right name, right number, Polish spelling.
 6. The segment fits the episode: its block, its order, its length for how strong the story is (tier on the sheet title).
Then one line for the whole film: flow between blocks, anything that would make a viewer leave."""


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def fingerprint(path=OUT):
    """size + hash of the first and last MiB: changes whenever the film is rebuilt, fast on a 300 MB file."""
    h = hashlib.sha256(str(path.stat().st_size).encode())
    with path.open("rb") as f:
        h.update(f.read(1 << 20))
        f.seek(max(0, path.stat().st_size - (1 << 20)))
        h.update(f.read())
    return h.hexdigest()[:16]


def seconds(path):
    return float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).stdout or 0)


def timeline(list_txt, length=seconds):
    """[(part id, start s, end s)] in the order the film was concatenated."""
    out, t = [], 0.0
    for line in list_txt.read_text().splitlines():
        m = re.match(r"file '(.+)'", line.strip())
        if not m:
            continue
        p = list_txt.parent / m.group(1)
        d = length(p)
        out.append((Path(m.group(1)).stem, t, t + d))
        t += d
    return out


def part_at(parts, t):
    return next((pid for pid, a, b in parts if a <= t < b), "?")


def intervals(stderr, start_key, end_key):
    starts = [float(x) for x in re.findall(rf"{start_key}:\s*(-?[\d.]+)", stderr)]
    ends = [float(x) for x in re.findall(rf"{end_key}:\s*(-?[\d.]+)", stderr)]
    return list(zip(starts, ends, strict=False))


def frozen(parts, spans):
    return [f"{part_at(parts, a)} {a:.0f}-{b:.0f}s picture frozen {b - a:.0f} s"
            for a, b in spans if b - a > FREEZE_S and part_at(parts, (a + b) / 2) not in STILL_OK]


def tier_problems(segments, parts, slack=TIER_SLACK):
    length = {pid: b - a for pid, a, b in parts}
    out = []
    for s in segments:
        tier = (s.get("strength") or {}).get("tier")
        if tier not in blocks.TIER_SECONDS or s["id"] not in length:
            continue
        lo, hi = blocks.TIER_SECONDS[tier]
        d = length[s["id"]]
        if d < lo * (1 - slack) or d > hi * (1 + slack):
            out.append(f"{s['id']} {d:.0f} s, tier {tier} wants {lo}-{hi} s")
    return out


def repeats(segments, n=REPEAT_N, min_segments=REPEAT_MIN_SEGMENTS):
    where = {}
    for s in segments:
        ws = re.findall(r"[^\W\d_]+", s.get("text", "").lower())
        for gram in {" ".join(ws[i:i + n]) for i in range(len(ws) - n + 1)}:
            where.setdefault(gram, set()).add(s["id"])
    return [f"\"{g}\" in {len(ids)} segments: {', '.join(sorted(ids))}" for g, ids in sorted(where.items())
            if len(ids) >= min_segments]


def measured(script, parts):
    """List of problems found without looking: each one fails the gate."""
    probs = []
    r = sh(["ffmpeg", "-nostats", "-i", str(OUT), "-vf", "freezedetect=n=0.003:d=2,blackdetect=d=0.3:pix_th=0.05",
            "-af", "silencedetect=n=-45dB:d=1", "-f", "null", "-"])
    probs += frozen(parts, intervals(r.stderr, "freeze_start", "freeze_end"))
    probs += [f"{part_at(parts, a)} {a:.1f}s black {b - a:.1f} s" for a, b in intervals(r.stderr, "black_start", "black_end")
              if b - a > BLACK_S]
    probs += [f"{part_at(parts, a)} {a:.1f}s silence {b - a:.1f} s" for a, b in intervals(r.stderr, "silence_start", "silence_end")
              if b - a > SILENCE_S and part_at(parts, a) not in STILL_OK]
    probs += tier_problems(script["segments"], parts)
    probs += [f"repeated phrase {x}" for x in repeats(script["segments"])]
    return probs


def sheets(script, parts):
    WATCH.mkdir(parents=True, exist_ok=True)
    tiers = {s["id"]: (s.get("strength") or {}).get("tier", "") for s in script["segments"]}
    for pid, a, b in parts:
        n = max(1, int((b - a) // SHEET_EVERY))
        cols = min(6, n)
        rows = -(-n // cols)
        title = f"{pid}  {a // 60:.0f}:{a % 60:02.0f}-{b // 60:.0f}:{b % 60:02.0f}  {b - a:.0f}s  {tiers.get(pid, '')}"
        tf = WATCH / f".{pid}.title"  # in a file: drawtext's own escaping breaks on the ':' of the times
        tf.write_text(title, encoding="utf-8")
        vf = (f"fps=1/{SHEET_EVERY},scale=480:-1,drawtext=text='%{{pts\\:hms}}':x=8:y=8:fontsize=20:fontcolor=white:"
              f"box=1:boxcolor=black@0.6,tile={cols}x{rows}:padding=4,pad=iw:ih+40:0:40,"
              f"drawtext=textfile='{tf}':x=10:y=8:fontsize=24:fontcolor=white")
        r = sh(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.2f}", "-t", f"{b - a:.2f}", "-i", str(OUT), "-vf", vf,
                "-frames:v", "1", str(WATCH / f"{pid}.png")])
        if r.returncode:
            raise RuntimeError(f"sheet {pid}: {r.stderr.strip()[-300:]}")


def review_problems(review, parts, fp):
    if review.get("video") != fp:
        return [f"review.json is for film {review.get('video')}, this film is {fp}: look again"]
    segs = review.get("segments", {})
    out = [f"{pid}: not reviewed" for pid, _, _ in parts if pid not in segs]
    out += [f"{pid}: {v.get('notes', '')}" for pid, v in segs.items() if not v.get("ok")]
    if not str(review.get("whole", "")).strip():
        out.append("no line on the film as a whole")
    return out


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gate"
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    parts = timeline(ROOT / "out/list.txt")
    fp = fingerprint()
    probs = measured(script, parts)
    if cmd == "sheets":
        sheets(script, parts)
        print(f"film {fp}: {len(parts)} sheets in {WATCH}")
        print(CHECKLIST)
    else:
        rp = WATCH / "review.json"
        review = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
        probs += review_problems(review, parts, fp)
    for p in probs:
        print("FAIL", p)
    print(f"G6 {'OK' if not probs else 'FAILED'}: {len(probs)} problem(s)")
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
