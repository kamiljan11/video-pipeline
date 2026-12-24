#!/usr/bin/env python3
"""From a script to a finished film: voice, captions, sounds, 3D plate, drawn layer, gates, receipt.

    python3 film3d/make_film.py film3d/example --out /tmp/lighthouse
    ... --size 270x480        a small, quick version of the same film
    ... --until check         everything that costs seconds (voice, captions, sounds), stops before the first render
    ... --plate <folder>      use these plate frames (f_0001.png, ...) instead of rendering them

A gate that refuses the film writes the reason to refused.json; a picture made by then is kept as film.FAILED.mp4. film.mp4 and its
receipt exist only after every gate.
What each exit code means: film3d/README.md.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import typing
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from film3d import captions, clock, mix, sounds, voice
from film3d import picture_gates as gates
from film3d.wav import SR, decode, write

EXIT = {"fit": 2, "voice": 3, "speed": 4, "jumps": 5, "colours": 6, "captions": 7, "standing": 10, "first_frame": 11,
        "text_clear": 12, "sounds": 13, "playable": 14}
DEFAULTS = {"language": "en", "fps": 30, "size": "1080x1920", "plate": None, "signs": [], "listen": {"model": "small"},
            "sfx_source": "library", "music": None, "colours": None, "reference": None, "max_still_s": 1.0}
REQUIRED = ("title", "script", "scene", "length_s", "voices", "sounds")
SLICE = 60                         # frames per Blender run: a crash loses at most this many
RENDER_TIMEOUT_S = 6 * 3600


class Refused(Exception):
    """a gate said no: the film is wrong"""

    def __init__(self, gate: str, problems: list[str]) -> None:
        super().__init__(f"{gate}: " + "; ".join(problems))
        self.gate, self.problems = gate, problems


def load(folder: Path) -> tuple[dict, dict]:
    film = json.loads((folder / "film.json").read_text(encoding="utf-8"))
    lost, unknown = [k for k in REQUIRED if k not in film], sorted(set(film) - set(REQUIRED) - set(DEFAULTS))
    if lost or unknown:
        raise ValueError(f"film.json: missing {lost}, unknown {unknown}")   # a typo in a setting must not be a silent default
    film = {**DEFAULTS, **film}
    script = json.loads((folder / film["script"]).read_text(encoding="utf-8"))
    at = [b["at"] for b in script["beats"]]
    if not at or at != sorted(set(at)) or at[-1] >= script["end"]:
        raise ValueError("script.json: the beats need rising times, all before the end")
    if not 12 <= film["fps"] <= 60:
        raise ValueError(f"film.json: fps is {film['fps']}, allowed 12 to 60")
    speakers = {b.get("voice", "narrator") for b in script["beats"]} - set(film["voices"])
    if speakers:
        raise ValueError(f"film.json has no voice named {', '.join(sorted(speakers))}")
    return film, script


def check_size(size: str) -> str:
    """upright 9:16 with even sides (the video format needs them), asked before anything is rendered"""
    m = re.fullmatch(r"(\d+)x(\d+)", size)
    w, h = (int(m[1]), int(m[2])) if m else (0, 0)
    if not h or w % 2 or h % 2 or abs(w / h - 9 / 16) > 0.002:
        raise ValueError(f"the size {size!r} must have the shape of 1080x1920 and even sides, for example 540x960 or 270x480")
    return size


def require(gate: str, problems: list[str], passed: list[str]) -> None:
    if problems:
        raise Refused(gate, problems)
    passed.append(gate)
    print(f"  passed: {gate}")


def skip(what: str, unchecked: list[str]) -> None:
    """a check that could not be made is said aloud and stands in the receipt; it never reads as passed"""
    unchecked.append(what)
    print(f"  NOT CHECKED: {what}")


def run(cmd: list[str], log: Path) -> None:
    with log.open("ab") as fh:
        done = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=RENDER_TIMEOUT_S, check=False)
    if done.returncode:
        tail = log.read_text(encoding="utf-8", errors="replace")[-600:]
        raise RuntimeError(f"{Path(cmd[0]).name} stopped with code {done.returncode} ({log}):\n{tail}")


def sha(*paths: Path) -> str:
    h = hashlib.sha256()
    for p in paths:
        h.update(p.read_bytes())
    return h.hexdigest()


def say_and_listen(film: dict, script: dict, folder: Path, out: Path, passed: list[str], unchecked: list[str]) -> dict:
    try:
        made = voice.make(film, script, folder, out / "voice.wav")
    except voice.NoFit as e:
        raise Refused("fit", [str(e)]) from e
    passed.append("fit")
    if any(w["hum"] for w in made["words"]):
        skip("voice: a hum stands in for words", unchecked)
    if not film["listen"]:
        skip('voice: nobody listened to it ("listen": null)', unchecked)
    elif not all(w["hum"] for w in made["words"]):
        made["words"] = voice.hear(made["words"], voice.listen(out / "voice.wav", film["listen"]["model"], film["language"]))
        require("voice", voice.missing_words(made["words"]), passed)
    slow = clock.speeds(made["warp"])
    require("speed", [f"the picture would play at {s:.2f} of its speed (allowed {clock.SPEED_MIN} to {clock.SPEED_MAX}): "
                      "move the beats in script.json closer to the voice" for s in (min(slow), max(slow))
                      if not clock.SPEED_MIN <= s <= clock.SPEED_MAX][:1], passed)
    made["captions"] = captions.pieces(made["words"])
    (out / "voice.json").write_text(json.dumps(made, ensure_ascii=False, indent=1), encoding="utf-8")
    return made


def make_sound(film: dict, folder: Path, out: Path, track: dict, words: list[dict], passed: list[str]) -> dict:
    library, table = sounds.Library(film["sfx_source"]), sounds.load_table(folder / film["sounds"])
    placed, silent = sounds.plan(track["events"], table, words, library)
    effects = sounds.lay(placed, library, round(film["length_s"] * SR))
    if np_peak(effects) > 0.98:
        raise ValueError("the effects are too loud together: lower their levels in the sound table")
    music = None
    if film["music"] == "synth":
        music = out / "music.wav"
        write(music, mix.pad_music(film["length_s"]))
    elif film["music"]:
        music = folder / film["music"]
    levels = mix.mix(out / "voice.wav", effects, music, out / "mix.wav", film["length_s"])
    problems = sounds.check(track["events"], table, placed, effects, decode(out / "mix.wav"), library)
    (out / "sounds.json").write_text(json.dumps({"placed": placed, "silent": silent, **levels}, ensure_ascii=False, indent=1), encoding="utf-8")
    require("sounds", problems, passed)
    return {"source": film["sfx_source"], "count": len(placed), "files": sorted({p["file"] for p in placed}), **levels}


def np_peak(y) -> float:
    return float(abs(y).max(initial=0.0))


def set_files(film: dict, folder: Path) -> list[Path]:
    return sorted({*folder.glob("*.py"), *(folder / f for f in (film["plate"]["set"], *film["plate"].get("uses", [])))})


def made_from(film: dict, script: dict, folder: Path, own_plate: bool) -> dict[str, str]:
    """sha256 of every file of the author's that went into the film"""
    files = [folder / f for f in ("film.json", film["script"], film["scene"], film["sounds"])]
    files += set_files(film, folder) if own_plate else []
    files += [folder / film["music"]] if film["music"] and film["music"] != "synth" else []
    for i, beat in enumerate(script["beats"]):
        engine = film["voices"][beat.get("voice", "narrator")]
        files += [voice.recording(engine, i, folder)] if engine["engine"] == "files" else []
    # a file from elsewhere by its name only: a receipt is passed on, the folders of this computer are not
    return {str(p.relative_to(folder)) if p.is_relative_to(folder) else p.name: sha(p) for p in files}


def render_plate(film: dict, script: dict, folder: Path, out: Path) -> tuple[Path, dict | None]:
    """frames of the 3D set in written time. The stamp names what they were made from: other frames are never mixed in"""
    plan, plate = film["plate"], out / "plate"
    blender = os.environ.get("BLENDER", "blender")
    if not shutil.which(blender):
        raise ValueError(f"Blender not found ({blender}): install it or set BLENDER to its path")
    set_file, script_file = folder / plan["set"], folder / film["script"]
    # every Python file beside the set (it may import them) and the files named in "uses", for example pictures
    sources = (*set_files(film, folder), HERE / "blender" / "kit.py", HERE / "blender" / "plate.py")
    settings = [film["size"], str(film["fps"]), plan.get("engine", "cycles"), str(plan.get("samples", 16)), str(script["end"])]
    stamp = f"{sha(*sources)} {' '.join(settings)}"
    marker = plate / "STAMP"
    if plate.exists() and (not marker.is_file() or marker.read_text() != stamp):
        old = next(p for i in range(1, 1000) if not (p := out / f"plate.old{i}").exists())
        plate.rename(old)
        print(f"  the set or its settings changed: the old frames are in {old}")
    plate.mkdir(exist_ok=True)
    marker.write_text(stamp)
    base = [blender, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(HERE / "blender" / "plate.py"), "--",
            "--set", str(set_file), "--script", str(script_file), "--fps", str(film["fps"]), "--size", film["size"]]
    signs = None
    if film["signs"]:
        run([*base, "--signs", str(out / "signs.json"), "--names", ",".join(film["signs"])], out / "blender.log")
        signs = json.loads((out / "signs.json").read_text())
    count = round(script["end"] * film["fps"])
    for a in range(1, count + 1, SLICE):
        b = min(count, a + SLICE - 1)
        if not lost_frames(plate, range(a, b + 1)):
            continue
        run([*base, "--engine", settings[2], "--samples", settings[3], "--range", str(a), str(b), "--out", str(plate / "f_####")],
            out / "blender.log")
        print(f"  3D plate: {b} of {count} frames")
    if not stamp.startswith(sha(*sources)):        # Blender reads the files again for every slice
        marker.write_text("mixed")
        raise ValueError("the set was edited while it was being rendered: its frames do not belong together, run again")
    return plate, signs


def lost_frames(plate: Path, wanted) -> list[int]:
    return [f for f in sorted(set(wanted)) if not (p := plate / f"f_{f:04d}.png").is_file() or not p.stat().st_size]


def compose(film: dict, script: dict, out: Path, plate: Path | None, layer: Path, warp: list, part: Path) -> None:
    """plate in the voice's time + drawn layer + sound"""
    fps, seconds, (w, h) = film["fps"], film["length_s"], film["size"].split("x")
    end = ["-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-t", str(seconds), str(part)]
    if plate is None:
        run(["ffmpeg", "-v", "error", "-y", "-i", str(layer), "-i", str(out / "mix.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", *end], out / "ffmpeg.log")
        return
    order = clock.plate_frames(seconds, fps, round(script["end"] * fps), warp)
    lost = lost_frames(plate, order)
    if lost:
        raise ValueError(f"the plate is not complete: {len(lost)} frames missing in {plate}, first {lost[:5]}")
    # one picture per film frame, as numbered links: ffmpeg's list of files loses the length of its last entry
    links = out / "in_time"
    shutil.rmtree(links, ignore_errors=True)
    links.mkdir()
    for k, f in enumerate(order):
        (links / f"{k:06d}.png").symlink_to((plate / f"f_{f:04d}.png").resolve())
    run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", str(links / "%06d.png"), "-i", str(layer), "-i", str(out / "mix.wav"),
         "-filter_complex", f"[0]scale={w}:{h}:flags=lanczos[plate];[plate][1]overlay=format=auto,format=yuv420p[v]", "-map", "[v]", "-map", "2:a",
         "-c:v", "libx264", "-crf", "16", *end], out / "ffmpeg.log")
    shutil.rmtree(links)


def length_of(film: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(film)],
                                capture_output=True, text=True, check=True, timeout=60).stdout)


def check_picture(film: dict, folder: Path, part: Path, track: dict, signs: dict | None, warp: list, passed: list[str], unchecked: list[str]) -> None:
    got = length_of(part)
    if abs(got - film["length_s"]) > 0.1:
        raise ValueError(f"the film is {got:.2f} s long, {film['length_s']} s were asked for")
    require("playable", gates.playable(part), passed)
    require("first_frame", gates.first_frame(part), passed)
    require("jumps", gates.jumps(part, film["fps"], track["cuts"]), passed)
    reference = folder / film["reference"] if film["reference"] else None
    require("standing", gates.standing(part, reference, film["max_still_s"]), passed)
    if film["colours"]:
        require("colours", gates.colours(part, film["colours"]), passed)
    letters = int(film["size"].split("x")[0]) >= gates.LETTERS_FROM_W
    if not letters:
        skip(f"readable texts: contrast and covered words cannot be judged in a film under {gates.LETTERS_FROM_W} pixels wide", unchecked)
    if letters or signs:
        require("text_clear", gates.text_clear(part, track, signs, warp, letters), passed)


def given_plate(film: dict, plate: Path, unchecked: list[str]) -> dict | None:
    """pictures somebody else rendered: their signs are known only when signs.json lies beside them"""
    if not film["signs"]:
        return None
    if (plate / "signs.json").is_file():
        signs = json.loads((plate / "signs.json").read_text(encoding="utf-8"))
        lost = sorted(set(film["signs"]) - set(signs.get("names", [])))
        if lost:
            raise ValueError(f"{plate / 'signs.json'} was not measured for {', '.join(lost)}: it belongs to another render")
        return signs
    skip("signs: the given plate has no signs.json, so no headline was compared with the signs of the set", unchecked)
    return None


def make(folder: Path, out: Path, size: str | None, until: str, plate: Path | None) -> int:
    film, script = load(folder)
    film["size"] = check_size(size or film["size"])
    out.mkdir(parents=True, exist_ok=True)
    final, failed, part = out / "film.mp4", out / "film.FAILED.mp4", out / "film.UNCHECKED.mp4"
    refused, receipt_file = out / "refused.json", out / "film.receipt.json"
    refused.unlink(missing_ok=True)
    if until != "check":                           # a film of an earlier run must not pass for this one; a quick check leaves it
        for old in (final, failed, part, receipt_file):
            old.unlink(missing_ok=True)
    passed: list[str] = []
    unchecked: list[str] = []
    own_plate = bool(film["plate"]) and plate is None
    try:
        print("voice")
        spoken = say_and_listen(film, script, folder, out, passed, unchecked)
        print("what the screen shows")
        scene, times = str(folder / film["scene"]), str(out / "voice.json")
        run(["node", str(HERE / "browser.mjs"), "read", scene, times, str(out / "track.json"), "--fps", str(film["fps"])], out / "browser.log")
        track = json.loads((out / "track.json").read_text(encoding="utf-8"))
        require("captions", captions.problems(track["frames"], spoken["words"]), passed)
        print("sound")
        sound = make_sound(film, folder, out, track, spoken["words"], passed)
        if until == "check":
            print("stopped before the first render, as asked")
            return 0
        signs = None
        if film["plate"]:
            print("3D plate")
            if plate is None:
                plate, signs = render_plate(film, script, folder, out)
            else:
                signs = given_plate(film, plate, unchecked)
        else:
            plate = None
        print("drawn layer")
        layer = out / ("layer.mov" if plate else "layer.mp4")
        run(["node", str(HERE / "browser.mjs"), "render", scene, times, str(layer), "--fps", str(film["fps"]), "--size", film["size"]], out / "browser.log")
        compose(film, script, out, plate, layer, spoken["warp"], part)
        print("finished picture")
        check_picture(film, folder, part, track, signs, spoken["warp"], passed, unchecked)
    except Refused as e:
        if part.exists() and until != "check":
            part.replace(failed)
        refused.write_text(json.dumps({"gate": e.gate, "problems": e.problems, "passed_before": passed,
                                       "asked_for": "a quick check; a film.mp4 beside this file is from an earlier run" if until == "check" else "a film"}, ensure_ascii=False, indent=1), encoding="utf-8")
        for problem in e.problems:
            print(f"REFUSED by {e.gate}: {problem}", file=sys.stderr)
        return EXIT[e.gate]
    part.replace(final)
    receipt = {"film": final.name, "title": film["title"], "sha256": sha(final), "made": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
               "size": film["size"], "length_s": film["length_s"], "gates_passed": passed, "not_checked": unchecked, "sound": sound,
               "plate": "rendered from the set" if own_plate else "given as pictures" if plate else None,
               "made_from": made_from(film, script, folder, own_plate)}
    receipt_file.write_text(json.dumps(receipt, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"done: {final}")
    return 0


class Options(argparse.ArgumentParser):
    def error(self, message: str) -> typing.NoReturn:
        self.exit(1, f"{self.format_usage()}NOT MADE: {message}\n")      # argparse's own code is 2, which means "too long" here


def main() -> int:
    p = Options(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path, help="the folder with film.json")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--size", help="for example 270x480")
    p.add_argument("--until", choices=("check", "film"), default="film")
    p.add_argument("--plate", type=Path)
    a = p.parse_args()
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)          # progress shows at once in a log file too
    try:
        return make(a.folder.resolve(), a.out.resolve(), a.size, a.until, a.plate.resolve() if a.plate else None)
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as e:
        print(f"NOT MADE: {type(e).__name__}: {e}", file=sys.stderr)   # something is broken or missing: no verdict on the film
        return 1


if __name__ == "__main__":
    sys.exit(main())
