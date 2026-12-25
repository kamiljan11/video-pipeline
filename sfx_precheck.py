#!/usr/bin/env python3
"""sfx_precheck.py <work dir>: can the sound effects of a short be heard? sfx_audible's question before the music is made.

The effects come from make_beds.py (MAKE_BEDS_ONLY=sfx: no music engine), the mix from audio_mix.graph (the graph assemble.py
uses) over the precheck's rough.mkv, the verdict from sfx_audible with its own limits. Everything goes to
<work dir>/.precheck_audio; the film's own music and cut are not touched. The effects are measured against the voice, so silence
stands in for the music when there is none yet. A failure names the sfx_db to set.
Exit 0 ok, 1 named problems, 2 could not measure.
"""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import audio_mix
import sfx_audible

HERE = Path(__file__).resolve().parent


def args_json(work: Path, od: Path) -> Path:
    """od/assemble.audio.args.json: assemble.py's audio command for this edl, with od's SFX stem"""
    edl = json.loads((work / "edl.json").read_text())
    total = sum(s["out"] - s["in"] for s in edl["segments"]) + edl.get("tail", 0)
    music = work / "music.wav"
    if not music.is_file():
        music = od / "silence.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{total + 1:.3f}",
                        str(music)], check=True)
    edl = {**edl, "music": str(music), "sfx": str(od / "sfx.wav")}
    ainputs, afc = audio_mix.graph(edl, str(work / "rough.mkv"), str(od), edl.get("tail", 0))
    p = od / "assemble.audio.args.json"
    p.write_text(json.dumps({"audio": ["ffmpeg", "-v", "error", "-y", *ainputs, "-filter_complex", ";".join(afc), "-map", "[a]",
                                       str(od / "mix.m4a")], "mux": []}, ensure_ascii=False))
    return p


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    work = Path(argv[0]).resolve()
    od = work / ".precheck_audio"
    od.mkdir(exist_ok=True)
    try:
        subprocess.run([sys.executable, str(HERE / "music" / "make_beds.py"), str(work / "edl.json"), str(od)], check=True,
                       env={**os.environ, "MAKE_BEDS_ONLY": "sfx"}, cwd=work)
        args_json(work, od)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, SystemExit) as e:  # voice_clean stops by SystemExit
        print(f"sfx_precheck: cannot build the SFX mix of {work}: {e}", file=sys.stderr)
        return 2
    try:
        r = sfx_audible.measure(od)
    except (OSError, ValueError, KeyError, IndexError, subprocess.CalledProcessError) as e:
        print(f"sfx_precheck: cannot measure {od}: {e}", file=sys.stderr)
        return 2
    bad = sfx_audible.problems(r, "short")
    print(f"sfx_audible {work.name}: {r['events']} SFX, {r['per_min']}/min, heard {r['heard_share']:.0%}, median "
          f"{r['rel_db_median']} dB vs voice, {r['distinct']} distinct, top {r['top_share']:.0%}")
    for b in bad:
        print("  FAIL", b)
    rc = 1 if bad else 0
    if rc == 1 and r["heard_share"] < sfx_audible.HEARD_MIN:
        edl = json.loads((work / "edl.json").read_text())
        if r["lift_db"] is None:
            print("sfx_precheck: no sfx_db passes it (quiet sounds in the pauses), see the FAIL line above")
        elif r["lift_db"]:
            now = edl.get("sfx_db", audio_mix.SFX_DB)
            print(f"sfx_precheck: set the plan's \"sfx_db\": {now + math.ceil(r['lift_db']):g} (now {now:g}, "
                  f"lift_needed {r['lift_db']} dB)")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
