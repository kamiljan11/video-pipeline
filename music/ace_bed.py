#!/usr/bin/env python3
"""ace_bed.py: a music bed from ACE-Step 1.5 (MIT code and weights, local, CPU) instead of our numpy synth.

Kamil 2026-11-15 / 11-22 (NOTES_LOG 47, 60): "inne źródło muzyki niż własny syntezator", "ciągle tę samą muzykę"; bakeoff
2026-11-22 (~/Dane/bakeoff/acestep, research MUSIC-GAP): real instruments and any genre from a text prompt, BPM, key,
exact length. Kamil 2026-12-05: "nie chcemy zostawiać rzeczy, które staramy się ulepszyć" -> wired into make_beds.py.

  ace_bed.py out.wav seconds '{"caption": "...", "bpm": 84, "key": "D minor", "seed": 11}'

A long (Kamil 2026-12-06 "czy realnie sie generuje unikatowa muzyka z silnikiem ktory mamy na longach?") is longer than one
ACE run (<= 600 s): parts() splits it into runs of <= PART_S with their own seeds, joined by XFADE_S crossfades (stitch_cmd),
then finished as one bed. Before this a 31-min long raised "ACE-Step makes 10-600 s" and make_beds drew the synth bed.

Two halves: the plan (request(), cache_key(), finish_cmd()) runs in any python and is tested; generate() runs in ACE-Step's
own venv (ACE_HOME/.venv, torch CPU), which make_beds.py calls. A bed for the same request is reused from CACHE (CPU
generation is ~2.5x the track length). The result is cut to `seconds`, faded out and set to LUFS, the loudness of our
synth beds (gen_music.py, measured -14.8 LUFS on short "zrobione" i8b), so music_db means the same for both engines.
Install on a clean machine and the decision: docs/adr/0039-ace-step-music-bed.md. Risk (engine-stack doc): ACE's training data is not disclosed, so a published track needs a Content ID check (Kamil).
"""
from __future__ import annotations

import hashlib
import importlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ACE_HOME = Path(os.environ.get("ACE_HOME", str(Path.home() / "Dane" / "bakeoff" / "acestep")))
CACHE = Path(os.environ.get("ACE_CACHE", str(Path.home() / ".cache" / "ace-beds")))
MODEL = "acestep-v15-turbo"  # DiT turbo only, no LM (bakeoff: the LM adds minutes and nothing for instrumentals)
LUFS = -14.8
FADE_S = 1.5
ONE_RUN_S = 600.0  # one ACE-Step generation
PART_S = 540.0  # a part of a longer bed: under one run, so a part never fails on the model's limit
XFADE_S = 6.0  # parts join by a crossfade this long: no click, no gap in the bed
MAX_S = 3600.0  # the longest bed (an hour-long long): ~2.5x on CPU = 2.5 h, cached after
KEYS = {f"{n} {m}" for n in ("C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B")
        for m in ("major", "minor")}


def request(eng: dict, seconds: float) -> dict:
    """edl["music_engine"] -> a checked request; ValueError names the bad field (make_beds then falls back to the synth)"""
    cap = eng.get("caption")
    if not isinstance(cap, str) or not 10 <= len(cap) <= 400:
        raise ValueError(f"music_engine.caption: a genre + instruments prompt of 10-400 chars, got {cap!r}")
    if "instrumental" not in cap.lower():
        cap = "instrumental, " + cap  # a voice under the speaker is never wanted
    bpm = eng.get("bpm", 90)
    if type(bpm) is not int or not 50 <= bpm <= 180:
        raise ValueError(f"music_engine.bpm: int 50-180, got {bpm!r}")
    key = eng.get("key", "A minor")
    if key not in KEYS:
        raise ValueError(f"music_engine.key: like 'D minor' / 'F# major', got {key!r}")
    seed = eng.get("seed", 11)
    if type(seed) is not int or seed < 0:
        raise ValueError(f"music_engine.seed: int >= 0, got {seed!r}")
    if not 5 <= seconds <= MAX_S:
        raise ValueError(f"bed length {seconds:.1f} s: ACE-Step beds are 10-{MAX_S:g} s (longer than {ONE_RUN_S:g} s in parts)")
    return {"caption": cap, "bpm": bpm, "key": key, "seed": seed, "seconds": round(max(seconds, 10.0), 2)}


def parts(req: dict) -> list[dict]:
    """one request per ACE run: the bed itself when it fits one run, else n parts of exactly PART_S that overlap by
    XFADE_S, each its own seed (seed + i: a new piece, the same caption, tempo and key) and its own cache entry. The parts
    do not depend on the film's exact length (finish_cmd cuts the stitched bed to it), so a re-cut long reuses them"""
    total = req["seconds"]
    if total <= ONE_RUN_S:
        return [req]
    n = math.ceil((total - XFADE_S) / (PART_S - XFADE_S))
    return [{**req, "seed": req["seed"] + i, "seconds": PART_S} for i in range(n)]


def stitch_cmd(srcs: list[Path], out: Path) -> list[str]:
    """parts -> one flac, each joined to the next by an XFADE_S crossfade (equal-power curves)"""
    if len(srcs) == 1:
        return ["ffmpeg", "-v", "error", "-y", "-i", str(srcs[0]), "-c:a", "flac", str(out)]
    chain, last = [], "[0:a]"
    for i in range(1, len(srcs)):
        lab = f"[x{i}]"
        chain.append(f"{last}[{i}:a]acrossfade=d={XFADE_S:g}:c1=qsin:c2=qsin{lab}")
        last = lab
    return ["ffmpeg", "-v", "error", "-y", *[a for s in srcs for a in ("-i", str(s))], "-filter_complex", ";".join(chain),
            "-map", last, "-c:a", "flac", str(out)]


def cache_key(req: dict) -> str:
    return hashlib.sha256(json.dumps({**req, "model": MODEL}, sort_keys=True).encode()).hexdigest()[:16]


def finish_cmd(src: Path, out: Path, seconds: float) -> list[str]:
    """raw ACE file -> out.wav: 44.1 kHz stereo, exactly `seconds`, faded out, at LUFS"""
    fo = max(0.0, seconds - FADE_S)
    return ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", f"{seconds:.3f}", "-af",
            f"afade=t=out:st={fo:.3f}:d={FADE_S},loudnorm=I={LUFS}:TP=-1.5:LRA=11,aresample=44100", "-ac", "2",
            "-c:a", "pcm_s16le", str(out)]


def gen_timeout(seconds: float) -> int:
    """ACE-Step's own limit on one run (ACESTEP_GENERATION_TIMEOUT, default 600 s: it killed the long's 540 s part on CPU
    2026-12-06 at 600 s, ~3 s of compute per second of music): 8x the music, never under its default"""
    return max(600, int(seconds * 8))


def generate(req: dict, dest: Path) -> None:
    """ACE-Step venv only: text -> flac at dest"""
    src = ACE_HOME / "src"
    sys.path.insert(0, str(src))
    os.environ.setdefault("ACESTEP_GENERATION_TIMEOUT", str(gen_timeout(req["seconds"])))  # read when acestep is imported below
    os.environ["HF_HUB_OFFLINE"] = "1"  # weights are local; never the network at render time, even if the shell set it to 0 (before the imports read it)
    # loaded by name: the package exists only in ACE's venv (ACE_HOME/src), the pipeline's own python has no torch
    handler, infer, llm_inf = (importlib.import_module(f"acestep.{m}") for m in ("handler", "inference", "llm_inference"))
    AceStepHandler, LLMHandler = handler.AceStepHandler, llm_inf.LLMHandler
    GenerationConfig, GenerationParams, generate_music = infer.GenerationConfig, infer.GenerationParams, infer.generate_music
    dit, llm = AceStepHandler(), LLMHandler()
    dit.initialize_service(project_root=str(src), config_path=MODEL, device=os.environ.get("ACE_DEVICE", "cpu"))
    p = GenerationParams(task_type="text2music", caption=req["caption"], duration=req["seconds"], bpm=req["bpm"],
                         keyscale=req["key"], instrumental=True, lyrics="[Instrumental]", thinking=False, use_cot_metas=False,
                         use_cot_caption=False, use_cot_language=False, seed=req["seed"])
    c = GenerationConfig(batch_size=1, audio_format="flac", use_random_seed=False, seeds=[req["seed"]])
    tmp = dest.parent / (dest.stem + ".work")
    r = generate_music(dit, llm, p, c, save_dir=str(tmp))
    files = [a["path"] for a in (r.audios or [])]
    if not r.success or not files:
        raise RuntimeError(f"ACE-Step failed: {r.error!r}")
    os.replace(files[0], dest)
    shutil.rmtree(tmp, ignore_errors=True)  # the run's own folder (json, other formats): the cache keeps only <key>.flac


def bed_or_stop(eng: dict, seconds: float, out: str, run=subprocess.run, environ=os.environ) -> bool:
    """make_beds' call: True = out holds the ACE bed. A failure (bad field, no venv, generation error or timeout) stops
    the film with SystemExit (Kamil 2026-12-06: a gate that lets it through is no gate; the 2026-12-06 long got the synth
    bed without a word); only ACE_FALLBACK=synth in the environment returns False, said on stderr, for the synth bed"""
    apy = ACE_HOME / ".venv" / "bin" / "python"
    try:
        request(eng, seconds)
        if not apy.exists():
            raise FileNotFoundError(f"no ACE-Step venv {apy} (set ACE_HOME)")
        run([str(apy), str(Path(__file__).resolve()), out, f"{seconds:.2f}", json.dumps({k: v for k, v in eng.items() if k != "name"})],
            check=True, timeout=max(3600, int(seconds * 6)))  # CPU ~3x the bed (parts of a long one after another), 2x margin
        return True
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        if environ.get("ACE_FALLBACK") != "synth":
            raise SystemExit(f"make_beds: ACE-Step bed failed ({e}); the plan asks for ACE. Fix it, or ACE_FALLBACK=synth for the synth bed") from e
        print(f"make_beds: ACE-Step bed failed, synth bed instead (ACE_FALLBACK=synth): {e}", file=sys.stderr)
        return False


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    out, seconds = Path(argv[0]), float(argv[1])
    req = request(json.loads(argv[2]), seconds)
    CACHE.mkdir(parents=True, exist_ok=True)
    raws = []
    for i, part in enumerate(ps := parts(req)):
        raw = CACHE / f"{cache_key(part)}.flac"
        if raw.exists():
            print(f"ace_bed: reuse {raw}")
        else:
            t = time.time()
            print(f"ace_bed: generating part {i + 1}/{len(ps)}, {part['seconds']} s on {os.environ.get('ACE_DEVICE', 'cpu')} "
                  f"({part['caption'][:60]}...)", flush=True)
            generate(part, raw)
            print(f"ace_bed: {time.time() - t:.0f} s -> {raw}", flush=True)
        raws.append(raw)
    if len(raws) > 1:
        whole = CACHE / f"{cache_key({**req, 'seconds': PART_S * len(raws), 'parts': len(raws)})}.flac"  # by its parts, not the film's length
        if not whole.exists():
            tmp = whole.with_suffix(".tmp.flac")
            subprocess.run(stitch_cmd(raws, tmp), check=True)
            os.replace(tmp, whole)
        raws = [whole]
    subprocess.run(finish_cmd(raws[0], out, seconds), check=True)
    print(f"ace_bed: {out} ({seconds:.2f} s, {LUFS} LUFS)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
