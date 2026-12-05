#!/usr/bin/env python3
"""ace_bed.py: a music bed from ACE-Step 1.5 (MIT code and weights, local, CPU) instead of our numpy synth.

Kamil 2026-11-15 / 11-22 (NOTES_LOG 47, 60): "inne źródło muzyki niż własny syntezator", "ciągle tę samą muzykę"; bakeoff
2026-11-22 (~/Dane/bakeoff/acestep, research MUSIC-GAP): real instruments and any genre from a text prompt, BPM, key,
exact length. Kamil 2026-12-05: "nie chcemy zostawiać rzeczy, które staramy się ulepszyć" -> wired into make_beds.py.

  ace_bed.py out.wav seconds '{"caption": "...", "bpm": 84, "key": "D minor", "seed": 11}'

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
    if not 5 <= seconds <= 600:
        raise ValueError(f"bed length {seconds:.1f} s: ACE-Step makes 10-600 s")
    return {"caption": cap, "bpm": bpm, "key": key, "seed": seed, "seconds": round(max(seconds, 10.0), 2)}


def cache_key(req: dict) -> str:
    return hashlib.sha256(json.dumps({**req, "model": MODEL}, sort_keys=True).encode()).hexdigest()[:16]


def finish_cmd(src: Path, out: Path, seconds: float) -> list[str]:
    """raw ACE file -> out.wav: 44.1 kHz stereo, exactly `seconds`, faded out, at LUFS"""
    fo = max(0.0, seconds - FADE_S)
    return ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", f"{seconds:.3f}", "-af",
            f"afade=t=out:st={fo:.3f}:d={FADE_S},loudnorm=I={LUFS}:TP=-1.5:LRA=11,aresample=44100", "-ac", "2",
            "-c:a", "pcm_s16le", str(out)]


def generate(req: dict, dest: Path) -> None:
    """ACE-Step venv only: text -> flac at dest"""
    src = ACE_HOME / "src"
    sys.path.insert(0, str(src))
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


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    out, seconds = Path(argv[0]), float(argv[1])
    req = request(json.loads(argv[2]), seconds)
    CACHE.mkdir(parents=True, exist_ok=True)
    raw = CACHE / f"{cache_key(req)}.flac"
    if raw.exists():
        print(f"ace_bed: reuse {raw}")
    else:
        t = time.time()
        print(f"ace_bed: generating {req['seconds']} s on {os.environ.get('ACE_DEVICE', 'cpu')} ({req['caption'][:60]}...)", flush=True)
        generate(req, raw)
        print(f"ace_bed: {time.time() - t:.0f} s -> {raw}", flush=True)
    subprocess.run(finish_cmd(raw, out, seconds), check=True)
    print(f"ace_bed: {out} ({seconds:.2f} s, {LUFS} LUFS)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
