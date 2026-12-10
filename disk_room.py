"""Disk room for a render, and the segment cache of older runs moved off the disk.

2026-11-23: dry7 of the Dworak long died in assemble with "No space left on device": render/long/segs had grown to 40 GB
over seven dry runs, of which 9.3 GB were the pieces of the current cut. No step checked the free space or pruned the cache.

  disk_room.py need <edl.json> <render dir>   exit 1 when the disk of <render dir> has less than the estimate free
  disk_room.py prune <render dir>             after a good run: segments neither in concat.txt nor in the previous run's list
                                              move to VP_TRASH (default ~/_to_delete/<date>-render-cache;
                                              it must be another disk, else nothing moves)
"""
import datetime
import os
import re
import shutil
import sys
from pathlib import Path

GB = 1e9
FALLBACK_BPS = 5.0e6  # bytes per second of cut when no segment was measured yet (the 2026-11-23 long: 9.3 GB / 1880 s)
OVERHEAD = 2.2        # segments + rough.mkv (a copy of them) + pip, chunks and the film
MARGIN = 5 * GB       # beds, logs, the stills and whatever another job writes meanwhile
KEEP_LIST = "concat.prev.txt"


def cut_seconds(edl: dict) -> float:
    return sum(max(0.0, float(s["out"]) - float(s["in"])) for s in edl.get("segments", []))


def listed(concat: Path) -> set[str]:
    """segment file names in an ffmpeg concat list"""
    if not concat.is_file(): return set()
    return {os.path.basename(m.group(1)) for ln in concat.read_text().splitlines() if (m := re.match(r"file '(.*)'", ln.strip()))}


def measured_bps(render: Path) -> float | None:
    """bytes per second of the segments the last run cut (concat.txt), None when nothing is there to measure"""
    concat, segs = render / "concat.txt", render / "segs"
    sizes, secs = 0, 0.0
    for ln in concat.read_text().splitlines() if concat.is_file() else []:
        m = re.match(r"file '(.*)'", ln.strip())
        if m and (segs / os.path.basename(m.group(1))).is_file():
            sizes += (segs / os.path.basename(m.group(1))).stat().st_size
            d = re.match(r"\d+_([\d.]+)_([\d.]+)_", os.path.basename(m.group(1)))
            if d: secs += float(d.group(2)) - float(d.group(1))
    return sizes / secs if sizes and secs > 0 else None


def estimate(edl: dict, render: Path) -> float:
    return cut_seconds(edl) * (measured_bps(render) or FALLBACK_BPS) * OVERHEAD + MARGIN


def same_disk(a: Path, b: Path) -> bool:
    """a move between them is a rename and frees nothing"""
    def dev(p: Path) -> int:
        while not p.exists(): p = p.parent
        return p.stat().st_dev
    return dev(a) == dev(b)


def free_bytes(path: Path) -> int:
    p = path
    while not p.exists(): p = p.parent
    return shutil.disk_usage(p).free


def need(edl_path: str, render_dir: str) -> int:
    import json
    render = Path(render_dir)
    edl = json.loads(Path(edl_path).read_text())
    if cut_seconds(edl) <= 0:  # nothing to measure is not "room enough" (pg-review ops-2)
        print(f"FAILED disk_room: {edl_path} has no cut (no segments with out > in), the space cannot be estimated", file=sys.stderr)
        return 1
    if measured_bps(render) is None:
        print(f"disk_room: no segments of a last cut in {render}, rate = {FALLBACK_BPS / 1e6:.0f} MB/s of the 2026-11-23 long", file=sys.stderr)
    want, free = estimate(edl, render), free_bytes(render)
    if free < want:
        print(f"FAILED disk_room: {free / GB:.1f} GB free on the disk of {render}, the render needs ~{want / GB:.1f} GB "
              f"(cut x {OVERHEAD} + {MARGIN / GB:.0f} GB); prune old caches (disk_room.py prune) or free space first", file=sys.stderr)
        return 1
    print(f"disk_room: {free / GB:.1f} GB free, needs ~{want / GB:.1f} GB", file=sys.stderr)
    return 0


def prune(render_dir: str, trash: str | None = None) -> int:
    render = Path(render_dir); segs = render / "segs"
    if not segs.is_dir(): return 0
    keep = listed(render / "concat.txt") | listed(render / KEEP_LIST)
    if not keep:  # no list of the current cut = no way to tell old from new: move nothing
        print(f"disk_room prune: no concat.txt in {render}, nothing moved", file=sys.stderr); return 0
    old = sorted(f.name for f in segs.iterdir() if f.is_file() and f.suffix == ".mkv" and f.name not in keep)
    if old:
        dst = Path(trash or os.environ.get("VP_TRASH") or
                   Path.home() / "_to_delete" / f"{datetime.datetime.now(datetime.UTC):%Y-%m-%d}-render-cache") / render.name
        size = sum((segs / n).stat().st_size for n in old)
        # the trash on the render disk frees nothing, a full trash disk breaks mid-move (pg-review code-1, ops-1): move nothing
        if same_disk(segs, dst):
            print(f"WARN disk_room prune: {dst} is on the disk of {segs}; set VP_TRASH to another disk, nothing moved", file=sys.stderr); return 1
        if free_bytes(dst) < size + MARGIN:
            print(f"WARN disk_room prune: {free_bytes(dst) / GB:.1f} GB free at {dst}, {size / GB:.1f} GB to move, nothing moved", file=sys.stderr); return 1
        dst.mkdir(parents=True, exist_ok=True)
        for n in old: shutil.move(str(segs / n), str(dst / n))
        with open(dst / "LISTA.txt", "a") as fh:
            fh.write(f"{datetime.datetime.now(datetime.UTC):%Y-%m-%d %H:%M} UTC from {segs}: segments of older runs (not in the last two cut lists); "
                     f"assemble.py cuts any of them again when needed\n" + "\n".join(old) + "\n")
        print(f"disk_room prune: {len(old)} old segment(s), {size / GB:.1f} GB -> {dst}", file=sys.stderr)
    if (render / "concat.txt").is_file(): shutil.copyfile(render / "concat.txt", render / KEEP_LIST)
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["need"] and len(a) == 3: sys.exit(need(a[1], a[2]))
    if a[:1] == ["prune"] and len(a) == 2: sys.exit(prune(a[1]))
    sys.exit(__doc__)
