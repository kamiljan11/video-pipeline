"""rough.mkv comes out byte-identical for the same pieces (2026-12-19): the breakout matte cache is keyed on its bytes,
and a random Matroska segment UID made the precheck, the style check and the test render each make the matte again"""
import hashlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _concat_args() -> list[str]:
    src = (ROOT / "assemble.py").read_text()
    m = re.search(r'subprocess\.run\((\["ffmpeg", "-v", "error", "-y", "-f", "concat".*?rough\])', src, re.DOTALL)
    assert m, "assemble.py: the rough.mkv concat is not where this test looks"
    return re.findall(r'"([^"]*)"', m.group(1))


def test_the_rough_concat_is_bitexact():
    args = _concat_args()
    assert "+bitexact" in args, args
    if not shutil.which("ffmpeg"): return
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        for i in (1, 2):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=64x64:rate=10:duration=1,hue=h={i * 40}",
                            "-c:v", "libx264", "-preset", "ultrafast", str(d / f"p{i}.mkv")], check=True)
        (d / "l.txt").write_text("".join(f"file '{d / f'p{i}.mkv'}'\n" for i in (1, 2)))
        sums = []
        for n in (1, 2):
            out = d / f"rough{n}.mkv"
            # assemble's own flags after "-c copy" (the source names its paths lst / rough, so the head is rebuilt here)
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(d / "l.txt"), "-c", "copy",
                   *args[args.index("copy") + 1:], str(out)]
            subprocess.run(cmd, check=True)
            sums.append(hashlib.md5(out.read_bytes()).hexdigest())
        assert sums[0] == sums[1], sums
