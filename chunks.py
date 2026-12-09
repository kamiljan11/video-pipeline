"""Stage 2 of assemble.py in time windows (Kamil 2026-11-08: the long must render to the end).

One ffmpeg run with every card as its own input holds every card's decoder at once: the 95-card long of 2026-11-04
took 55-60 GB of anon memory in 30 s, thrashed under a 60 GB cap and was killed under 32 GB. A window opens only the
cards on screen in it; every other card input becomes a 16x16 transparent frame, so input numbers and the filter
graph stay exactly as assemble.py built them. Each window seeks rough.mkv (and the head tracks cut frame for frame
with it) with -copyts, so every time in the graph (card offsets, enable=between(t,..), the progress bar) stays the
film time. Windows land in <out>/chunks/ named by their command and input files (key): a render killed half-way
starts again where it stopped, a changed input makes its windows again. Pure functions here, the run in assemble.py; tests/test_chunks.py."""
import hashlib
import json
import os
import sys
from pathlib import Path

FPS = 30
CHUNK_S = 120.0
# a card outside the window: one transparent frame, nothing to decode or hold (alpha 0 = the overlay leaves the picture)
PLACEHOLDER = ["-f", "lavfi", "-i", "color=c=black@0.0:s=16x16:r=30:d=0.034,format=rgba"]


# windows made at once: measured 2026-11-29 on the long's stage-2 graph (1440p, 43 overlays, balanced power profile):
# 900 frames: 1 = 30.5 fps on 13 of 32 cores (9.5 GB), 2 = 39.9 fps (+31 %, 2 x 7.7-8.5 GB), 3 = 41.4 fps, 4 = 41.1 fps;
# the CPU tops out near 21-25 cores (power limit), so past 2 the memory grows and the time does not (docs/gpu-2026-11-28.md).
# 2-min A/B (3600 frames), performance profile: 1 = 87-109 s, 2 = 72 s; there each window took up to ~10 GB, so plan ~20 GB
# for 2 windows: they do not fit one MemoryMax=16G unit (use 1 there)
DEFAULT_JOBS = 2


def jobs(value: str | None, cap: int = 4) -> int:
    """VP_WINDOW_JOBS -> windows made at once: DEFAULT_JOBS when unset or not a whole number, 1 to `cap`
    (each window holds its own decoders and filter graph in memory: ~8-14 GB on the long; 4 = ~52 GB, the most measured)."""
    if not value:
        return DEFAULT_JOBS
    try:
        n = int(value)
    except ValueError:
        print(f"chunks: VP_WINDOW_JOBS={value!r} is not a whole number; {DEFAULT_JOBS} windows at a time", file=sys.stderr)
        return DEFAULT_JOBS
    return max(1, min(n, cap))


WINDOW_GB = 14   # memory of one long window at most (measured ~8-14 GB, see jobs())
RESERVE_GB = 4   # the rest of assemble (audio, Python, the concat) under the same cap
LONG_UNIT_GB = 16  # a unit capped at this or more is a long's render: WINDOW_GB applies


def cgroup_memory_max(cgroup_file: str = "/proc/self/cgroup", root: str = "/sys/fs/cgroup") -> int | None:
    """the tightest MemoryMax over this process's cgroup and every parent up to the root (cgroup v2 memory.max), in bytes;
    None without a cap or outside cgroup v2. Parents too (pg-review 2026-12-09): a cap on the slice or unit above the leaf
    the process sits in (a sub-scope, a delegated child) bounds it just the same"""
    try:
        rel = next(ln.split("::", 1)[1].strip() for ln in Path(cgroup_file).read_text().splitlines() if ln.startswith("0::"))
    except (OSError, StopIteration, IndexError):
        return None
    caps, d = [], Path(rel.strip("/"))
    while True:
        try:
            raw = (Path(root) / d / "memory.max").read_text().strip()
            if raw != "max": caps.append(int(raw))
        except (OSError, ValueError):
            pass  # the root has no memory.max; a level without the controller says nothing
        if d == Path("."): break
        d = d.parent
    return min(caps) if caps else None


def fit_memory(jobs_wanted: int, mem_max: int | None, window_gb: float = WINDOW_GB, reserve_gb: float = RESERVE_GB) -> int:
    """windows at once that fit the unit's MemoryMax (never below 1). 2026-12-08: 2 windows in a MemoryMax 28G unit sat at
    the cap with 13695 tasks and systemd-oomd took the Claude app instead"""
    if not mem_max or mem_max < LONG_UNIT_GB * 2**30:
        return jobs_wanted  # no cap, or a short's scope (run_short.sh asm 8G: its windows are small, 2 at once measured fine)
    fit = int((mem_max / 2**30 - reserve_gb) // window_gb)
    return max(1, min(jobs_wanted, fit))


def windows(frames: int, chunk_s: float = CHUNK_S) -> list[tuple[int, int | None]]:
    """[(first frame, end frame or None for the last window)] over `frames` frames; the last window runs to the end
    of the graph (the tail pad). One window when the film is not longer than two chunks' worth."""
    step = max(1, round(chunk_s * FPS))
    if frames <= step:
        return [(0, None)]
    starts = list(range(0, frames, step))
    if frames - starts[-1] < step // 4:  # no stub window of a few seconds at the end
        starts.pop()
    return [(f0, starts[i + 1] if i + 1 < len(starts) else None) for i, f0 in enumerate(starts)]


def on_screen(at: float, dur: float, t0: float, t1: float | None) -> bool:
    """A card [at, at+dur) touches the window [t0, t1) (1 frame of slack on both sides for rounding)."""
    slack = 1 / FPS
    return at < (t1 + slack if t1 is not None else float("inf")) and at + dur > t0 - slack


def window_args(inputs: list[str], cards: list[tuple[int, float, float]], aligned: list[int], fc: list[str],
                win: tuple[int, int | None], last_label: str, tail_pad: str, encode: list[str], dst: str,
                pre: list[str] | None = None, tail: str = "", threads: int = 0) -> list[str]:
    """The ffmpeg command of one window.
    inputs: assemble.py's input arguments; cards: (index in `inputs` of the card's first argument, at, dur), each card
    taking [*CARD_IN, -itsoffset, at, -i, file] (its slot ends at its first -i and file); aligned: indices in `inputs` of the "-i" of inputs cut
    frame for frame with the film (rough.mkv, head tracks), which get the window's seek; fc: the filter graph parts;
    tail_pad: the tpad text in fc[0] that only the last window keeps; encode: video codec arguments; pre: global options
    before the inputs and tail: filter text before the encoder (video_enc.Encoder, the VAAPI device and its upload);
    threads: the window's filter graph and encoder threads (0 = ffmpeg's own choice, one per core each: 2026-12-08 the long's
    assemble ran 13695 tasks in its MemoryMax 28G unit, cpu_budget.per_job)."""
    f0, f1 = win
    t0, t1 = f0 / FPS, (f1 / FPS if f1 is not None else None)
    args = list(inputs)
    seek = ["-ss", f"{t0:.6f}"] + (["-t", f"{t1 - t0 + 1:.6f}"] if t1 is not None else [])
    for i in aligned:
        if args[i] != "-i":
            raise ValueError(f"aligned input {i} is not an -i: {args[i]}")
    # every edit from the highest index down: a stand-in is shorter than a card and a seek adds arguments, and either
    # would move the positions after it
    edits = [(i, "card", at, dur) for i, at, dur in cards] + [(i, "seek", 0.0, 0.0) for i in aligned]
    for i, kind, at, dur in sorted(edits, reverse=True):
        if kind == "seek":
            args[i:i] = seek
        elif not on_screen(at, dur, t0, t1):
            end = args.index("-i", i) + 2  # the card's options, its -i and its file
            args[i:end] = ["-itsoffset", f"{at:.3f}", *PLACEHOLDER]
    graph = list(fc)
    if f1 is not None and tail_pad:
        graph[0] = graph[0].replace(tail_pad, "")
    graph.append(f"[{last_label}]setpts=PTS-STARTPTS{',' + tail if tail else ''}[vwin]")
    frames = ["-frames:v", str(f1 - f0)] if f1 is not None else []
    cap_in = ["-filter_complex_threads", str(threads)] if threads else []
    cap_out = ["-threads", str(threads)] if threads else []
    return ["ffmpeg", "-v", "error", "-y", *(pre or []), *cap_in, "-copyts", *args, "-filter_complex", ";".join(graph), "-map", "[vwin]",
            "-an", *encode, *cap_out, *frames, dst]


def key(args: list[str]) -> str:
    """Cache name of a window: its whole command (cards, times, graph, codec) minus the output path, plus size and mtime
    of every file it reads. rough.mkv and the cards are made again under the same names (run_v4.sh removes rough.mkv,
    a correction round re-renders a card), so a key of the command alone would reuse a window of the old picture."""
    files = [[a, st.st_size, st.st_mtime_ns] for a in args[:-1] if os.path.isfile(a) and (st := os.stat(a))]
    return hashlib.sha256(json.dumps([args[:-1], files]).encode()).hexdigest()[:16]
