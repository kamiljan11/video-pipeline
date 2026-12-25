#!/usr/bin/env python3
"""ingest_check: the recording is checked, and repaired once, before any edit is made from it.

    python3 ingest_check.py scan <rec.mp4>                  fps, timestamps, sound, doubled frames -> JSON (cached)
    python3 ingest_check.py repair <rec.mp4> <out.mp4>      every copied frame -> optical-flow midpoint (flowmid.py),
                                                            the video's start offset against the sound kept (-itsoffset)
    python3 ingest_check.py gate <work> <film>              run_v4.sh: every source recording of the film passes, or exit 1

Why (Kamil 2026-12-08): the phone doubled ~8 % of the frames of the 2026-12-04 recording. It was found only after two days
and five failed full 2K renders (smooth_check 131, 35, 65 doubled), because the low-quality dry run cannot see it. The
repair that worked (~/.cache/vp-long-2026-12-06/fix_rec.py + flowmid.py: 5347 exact copies replaced, then 0 doubled on the
rough cut) is this module now, run at ingest, so the full render only meets a clean recording.

Doubled frames, at the smooth_check scale (40x22 grey, smooth_check.changes):
  - exact: a frame equal to the next one (change 0),
  - near: a change under NEAR_ABS that is also under NEAR_RATIO of both changes around it (the picture moves, this frame
    does not). Calibrated on the 2026-12-04 recording: exact + near = 7431 frames, all 7131 of the list that repaired it
    (rec_dups_wide.json) plus 300 more, which the midpoint replaces with a frame between two close ones (harmless).
  The gate counts copies IN MOTION (smooth_check.doubled, what fails a render): fewer than GATE_MAX or a clear refusal.
Index convention: frame k is listed when frame k equals frame k+1; repair replaces frame k with the midpoint of k-1 and k+1.

The scan is cached in ~/.cache/vp-ingest/<content key>.json (key = size + sha256 of the first and last 8 MB), so the gate
costs nothing on a recording seen before and a changed recording is never judged by an old scan.
"""
import argparse
import contextlib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

import numpy as np

import smooth_check

# copies in motion a recording may keep (the 2026-12-08 2K bar was 1.0/min, ~35 in 35 min); VP_INGEST_GATE_MAX for one run
GATE_MAX = int(os.environ.get("VP_INGEST_GATE_MAX", "20"))
NEAR_ABS = 0.1         # a near copy changes less than this (smooth_check grey scale)
NEAR_RATIO = 0.25      # ... and less than this share of both changes around it
RUN_MAX = 30          # longest run of copies the repair rebuilds (frames held in memory); a longer one is a still, kept
FPS_TOL = 0.01         # r_frame_rate vs avg_frame_rate, relative
CACHE = Path(os.environ.get("VP_INGEST_CACHE", Path.home() / ".cache" / "vp-ingest"))


def content_key(path: Path, chunk: int = 8 << 20) -> str:
    """the recording's size and three 8 MB samples (start, middle, end): a copy keeps the key, a repair (a new file, other
    size and container) gets a new one. A sample, not the whole file: a change that keeps the size and misses all three
    samples keeps the key (an in-place edit of single bytes; nothing in this pipeline does that)"""
    size = path.stat().st_size
    h = hashlib.sha256(str(size).encode())
    with path.open("rb") as f:
        for at in sorted({0, max(0, size // 2 - chunk // 2), max(0, size - chunk)}):
            f.seek(at); h.update(f.read(chunk))
    return h.hexdigest()[:32]


def _rule_version() -> str:
    """the scan cache's version: the rule's numbers and the code of the functions the counts come from, so tuning any of
    them reads every recording again (pg-review 2026-12-09: a hand-bumped number was easy to forget)"""
    import inspect
    src = "".join(inspect.getsource(f) for f in (copies, smooth_check.changes, smooth_check.doubled, smooth_check.grey,
                                                  smooth_check.uneven))
    return hashlib.sha256(f"{NEAR_ABS}|{NEAR_RATIO}|{smooth_check.FLAT}|{src}".encode()).hexdigest()[:12]


def copies(d: np.ndarray) -> list[int]:
    """frame indices k where frame k is a copy of frame k+1 (exact or near); d = smooth_check.changes"""
    out = []
    for i in range(len(d)):
        if d[i] == 0:
            out.append(i); continue
        if 0 < i < len(d) - 1 and d[i] < NEAR_ABS and d[i] < NEAR_RATIO * min(d[i - 1], d[i + 1]):
            out.append(i)
    return out



SCAN_VERSION = _rule_version()  # after copies(): its code is part of the version

def rate(x: str) -> float:
    """"30000/1001" -> 29.97; "0/0" -> 0.0"""
    num, _, den = x.partition("/")
    return int(num) / int(den) if den and int(den) else 0.0


def streams(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=index,codec_type,width,height,r_frame_rate,avg_frame_rate,start_time,sample_rate,channels",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True, timeout=120)
    v = a = None
    for s in json.loads(r.stdout).get("streams", []):
        if s.get("codec_type") == "video" and v is None: v = s
        if s.get("codec_type") == "audio" and a is None: a = s
    if v is None: raise ValueError(f"{path}: no video stream")
    return {"w": int(v["width"]), "h": int(v["height"]), "fps": rate(v["r_frame_rate"]), "avg_fps": rate(v["avg_frame_rate"]),
            "v_start": float(v.get("start_time") or 0), "a_start": float(a.get("start_time") or 0) if a else None,
            "audio": {"rate": int(a.get("sample_rate") or 0), "channels": int(a.get("channels") or 0)} if a else None}


def packet_times(path: Path) -> list[float]:
    """video packet times, sorted (no decode: seconds where ffprobe of every frame took 9+ min)"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0",
                        str(path)], capture_output=True, text=True, check=True, timeout=1800)
    return sorted(float(x) for x in r.stdout.split() if x not in ("", "N/A"))


def scan(path: Path, use_cache: bool = True) -> dict:
    key = content_key(path)
    cp = CACHE / f"{key}.json"
    if use_cache and cp.exists():
        try:
            rep = json.loads(cp.read_text())
            if rep.get("version") == SCAN_VERSION: return {**rep, "path": str(path)}  # a copy: name this file, not the first one scanned
        except ValueError:
            pass
    info = streams(path)
    frames = smooth_check.grey(str(path))
    d = smooth_check.changes(frames)
    flat = frames.reshape(len(frames), -1).std(axis=1) < smooth_check.FLAT
    ts = packet_times(path)
    rep = {"version": SCAN_VERSION, "key": key, "path": str(path), **info, "frames": len(frames),
           "uneven": len(smooth_check.uneven(ts, info["fps"])) if info["fps"] else None,
           "copies": copies(d), "in_motion": len(smooth_check.doubled(d, flat))}
    CACHE.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(rep) + "\n")
    return rep


def verdict(rep: dict) -> tuple[list[str], list[str]]:
    """(failures, warnings) of one scanned recording"""
    bad, warn = [], []
    if rep["in_motion"] >= GATE_MAX:
        bad.append(f"{rep['in_motion']} doubled frames in motion (>= {GATE_MAX}; {len(rep['copies'])} copies in all): "
                   f"python3 ingest_check.py repair {rep['path']} <rec_fixed.mp4>, then plan/edl src -> rec_fixed.mp4")
    if rep["audio"] is None: bad.append("no sound stream")
    if rep["avg_fps"] and abs(rep["fps"] - rep["avg_fps"]) > FPS_TOL * rep["fps"]:
        warn.append(f"variable frame rate: {rep['fps']:g} fps declared, {rep['avg_fps']:.3f} on average")
    if rep.get("uneven"): warn.append(f"{rep['uneven']} frame(s) not 1/{rep['fps']:g} s apart")
    return bad, warn


def filled(read: Callable[[], "np.ndarray | None"], fix: set[int], w: int, h: int) -> Iterator[tuple[np.ndarray, bool]]:
    """every frame in order, the listed copies drawn anew: (frame, was it). A run of copies (frame k..j-1 listed, frame j the last of the
    same picture) becomes even steps from the frame before the run to frame j; a pair (j = k+1) is the flow midpoint. 2026-12-16:
    one frame at a time left a run of three as a pair, still doubled"""
    import flowmid  # cv2 only for a repair
    prev, frame, k, still = None, read(), 0, False
    while frame is not None:
        if k in fix and prev is not None and not still:
            run, nxt = [frame], read()
            while nxt is not None and k + len(run) in fix and len(run) < RUN_MAX:
                run.append(nxt); nxt = read()
            # longer than RUN_MAX: the picture stands still (not a doubling), every copy of it stays as it is
            still = nxt is not None and k + len(run) in fix
            for i, f in enumerate(run):
                if nxt is None or still: yield f, False
                else: yield flowmid.between(prev, nxt, w, h, (i + 1) / (len(run) + 1)), True
            prev, frame, k = run[-1], nxt, k + len(run)
            continue
        still = still and k in fix
        yield frame, False
        prev, frame, k = frame, read(), k + 1


def repair(src: Path, out: Path, frames: "list[int] | None" = None) -> int:
    """out = src with every listed frame (default: the scan's copies) replaced by the flow midpoint of its neighbours"""
    info = streams(src)
    rep = scan(src)
    fix = set(rep["copies"] if frames is None else frames)
    w, h, fps = info["w"], info["h"], info["fps"]
    n = w * h * 3 // 2
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        raw = Path(tmp) / "video.mp4"
        # decoded exactly as smooth_check.grey decodes for scan(): the rawvideo default (constant rate). 2026-12-16: a
        # passthrough decode of a variable-rate recording gave 2 frames fewer than the scan, every index after the first
        # gap pointed one frame off, and the repair fixed a neighbour: 11058 doubled in motion -> 2627, not 0
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-i", str(src), "-an",
                                "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, bufsize=n * 4)
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}",
                                "-r", f"{fps:.6f}", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "13",
                                "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt470bg", str(raw)],
                               stdin=subprocess.PIPE, bufsize=n * 4)
        assert dec.stdout and enc.stdin
        pipe = dec.stdout

        def read():
            b = pipe.read(n)
            return np.frombuffer(b, np.uint8) if len(b) == n else None
        k = done = 0
        try:
            for frame, anew in filled(read, fix, w, h):
                enc.stdin.write(frame.tobytes()); k += 1; done += anew
        except BrokenPipeError:  # the encoder died: stop reading, its rc is named below
            dec.kill()
        with contextlib.suppress(BrokenPipeError):
            enc.stdin.close()
        if enc.wait() or dec.wait():
            print(f"FAIL repair: encoder rc={enc.returncode} decoder rc={dec.returncode}", file=sys.stderr); return 1
        if k != rep["frames"]:  # the indices of the scan would point at other frames
            print(f"FAIL repair: decoded {k} frames, the scan counted {rep['frames']} (nothing written at {out})",
                  file=sys.stderr); return 1
        offset = info["v_start"] - (info["a_start"] or 0.0)  # the video's start against the sound, as recorded
        mux = ["ffmpeg", "-v", "error", "-y", "-itsoffset", f"{offset:.6f}", "-i", str(raw), "-i", str(src),
               "-map", "0:v", *(["-map", "1:a", "-c:a", "copy"] if info["audio"] else []), "-c:v", "copy",
               "-movflags", "+faststart", "-f", "mp4", str(part := Path(tmp) / "out.mp4.part")]
        if subprocess.run(mux, check=False).returncode:
            print("FAIL repair: remux (nothing written at the final path)", file=sys.stderr); return 1
        os.replace(part, out)  # same filesystem (tmp sits in out.parent): a half file never lands at the final path
    print(f"ingest_check repair: {k} frames, {done} replaced, {len(fix) - done} copies kept (first/last frame or a still "
          f"over {RUN_MAX} frames: ingest_check gate shows if any is in motion), video offset {offset:+.3f} s -> {out}")
    return 0


def sources(work: Path, film: str) -> list[Path]:
    """the recordings a film is cut from: edl_<film>.json sources, else plan_<film>.json src (cards are not recordings).
    A short's work folder (run_short.sh) names them edl.json / plan.json"""
    edl, plan = work / f"edl_{film}.json", work / f"plan_{film}.json"
    if film == "short" and not edl.exists() and not plan.exists(): edl, plan = work / "edl.json", work / "plan.json"
    # a plan rebuilt after the edl (src switched to rec_fixed.mp4) wins: the edl is stale until build_edl runs,
    # and the gate runs before build_edl (run_v4.sh), so trusting it re-scanned the old recording (2026-12-16)
    if edl.exists() and not (plan.exists() and plan.stat().st_mtime > edl.stat().st_mtime):
        srcs = list((json.loads(edl.read_text()).get("sources") or {}).values())
    elif plan.exists(): srcs = [json.loads(plan.read_text()).get("src")]
    else: return []
    return [Path(s) if Path(s).is_absolute() else work / s for s in srcs if s]


def gate(work: Path, film: str) -> int:
    srcs = sources(work, film)
    if not srcs:
        print(f"ingest_check gate {film}: FAIL no recording named: edl_{film}.json \"sources\" / plan_{film}.json \"src\" "
              f"(a plan newer than its edl names it) in {work}"); return 1
    rc = 0
    for s in srcs:
        if not s.exists():
            print(f"ingest_check gate {film}: FAIL {s} missing"); rc = 1; continue
        rep = scan(s)
        bad, warn = verdict(rep)
        for x in warn: print(f"WARN ingest {s.name}: {x}")
        for x in bad: print(f"FAIL ingest {s.name}: {x}")
        print(f"ingest_check {s.name}: {rep['w']}x{rep['h']} {rep['fps']:g} fps, {rep['frames']} frames, "
              f"{len(rep['copies'])} copies, {rep['in_motion']} in motion -> {'FAIL' if bad else 'OK'}")
        rc |= 1 if bad else 0
    return rc


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("rec", type=Path); s.add_argument("--no-cache", action="store_true")
    r = sub.add_parser("repair"); r.add_argument("rec", type=Path); r.add_argument("out", type=Path)
    g = sub.add_parser("gate"); g.add_argument("work", type=Path); g.add_argument("film")
    a = ap.parse_args(argv)
    if a.cmd == "scan":
        rep = scan(a.rec, use_cache=not a.no_cache)
        print(json.dumps({k: v for k, v in rep.items() if k != "copies"} | {"copies": len(rep["copies"])}))
        return 1 if verdict(rep)[0] else 0
    if a.cmd == "repair":
        if a.out.resolve() == a.rec.resolve(): print("FAIL repair: out is the recording itself"); return 2
        return repair(a.rec, a.out)
    return gate(a.work, a.film)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
