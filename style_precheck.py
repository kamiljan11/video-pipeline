#!/usr/bin/env python3
"""style_precheck.py <work dir>: the pace of a short against the reference channels, before the music is made.

The cards (gfx/render.mjs, kept for run_short.sh) and the picture of the test render without its sound (assemble.py --dry,
ASM_UNTIL=picture) go to <work dir>/.precheck_style; the film's own files are not touched. style_diff then judges that picture with
the exceptions of the plan, as it does after the render: style is read from frames, never from sound. One short failed it twice,
each time only after its music had been made (2026-12-19).
Exit 0 ok, 1 a value outside the references without an exception, 2 could not render or measure.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = ".precheck_style"
GFX_TIMEOUT = 900  # s: the cards of a short take 1-4 minutes, more on a busy machine
ASM_TIMEOUT = 600  # s: the test picture of a short of 30-60 s


def render(work: Path) -> Path:
    """the cards, then the test picture into work/.precheck_style; the film's path"""
    od = work / OUT_DIR
    od.mkdir(exist_ok=True)
    subprocess.run(["node", str(HERE / "gfx" / "render.mjs"), "gfx_specs.json", "gfx"], cwd=work, check=True,
                   env={**os.environ, "STILLS": "off"}, timeout=GFX_TIMEOUT)
    name = json.loads((work / "edl.json").read_text()).get("out_name", "final.mp4")
    film = od / name
    film.unlink(missing_ok=True)  # a failed run must not leave the last picture to be measured
    subprocess.run([sys.executable, str(HERE / "assemble.py"), "edl.json", ".", "--dry"], cwd=work, check=True, timeout=ASM_TIMEOUT,
                   env={**os.environ, "ASM_UNTIL": "picture", "ASM_PICTURE_DIR": str(od), "VP_ROUGH_SMOOTH": "off",
                        "VP_ENCODER": "x264"})
    if not film.is_file():
        raise FileNotFoundError(f"assemble.py made no {film}")
    return film


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    work = Path(argv[0]).resolve()
    try:
        film = render(work)
    except (OSError, ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        print(f"style_precheck: cannot render the picture of {work}: {e}", file=sys.stderr)
        return 2
    sys.stdout.flush()
    # style_diff's own verdict; its numbers are kept next to the picture
    r = subprocess.run([sys.executable, str(HERE / "style_diff.py"), str(film), "--plan", str(work / "plan.json"),
                        "--json", str(work / OUT_DIR / "style.json")], check=False)
    return r.returncode if r.returncode in (0, 1) else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
