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
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ACE_HOME = Path(os.environ.get("ACE_HOME", str(Path.home() / "Dane" / "bakeoff" / "acestep")))
CACHE = Path(os.environ.get("ACE_CACHE", str(Path.home() / ".cache" / "ace-beds")))
MODEL = "acestep-v15-turbo"  # DiT turbo only, no LM (bakeoff: the LM adds minutes and nothing for instrumentals)
# Kamil 2026-12-13 (S1 koszt AI): "muzyka musi byc zdecydowanie robiona czyms mocnym" -> the engine is a plan choice:
# "tier" (the DiT: turbo 2B / XL-sft 4B, ACE-Step 1.5 MIT), "lm" (the 5Hz LM planner, "thinking"), "structure" (section
# tags in ACE's lyrics field, e.g. "[Intro - sparse] [Main Theme] [Outro - fade out]", the official tutorial's way of
# shaping an instrumental), "device": "gpu" (the ROCm venv through gpu-job; the CPU venv is ~10x slower). Defaults keep the
# old request, so old cache keys and old films stay as they were. A/B of the tiers: ~/Dane/music-ab-2026-12-13
TIERS = {"turbo": {"model": MODEL, "steps": 8}, "xl-sft": {"model": "acestep-v15-xl-sft", "steps": 50}}
LMS = ("none", "acestep-5Hz-lm-1.7B")
STRUCT_TAG = r"\[[A-Za-z][A-Za-z0-9 ,.'-]{0,40}\]"
LUFS = -14.8
FADE_S = 1.5
ONE_RUN_S = 600.0  # one ACE-Step generation
PART_S = 540.0  # a part of a longer bed: under one run, so a part never fails on the model's limit
XFADE_S = 6.0  # parts join by a crossfade this long: no click, no gap in the bed
MAX_S = 3600.0  # the longest bed (an hour-long long): ~2.5x on CPU = 2.5 h, cached after
# a one-run bed is asked TAIL_PAD_S longer than the film and cut to it (finish_cmd): ACE writes a song with its own ending, and
# a short of 2026-12-18 got 30 s of music and 6 s of silence for a 36 s film, refused by bed_scale after a 7.5 min run; the
# pad puts that ending past the cut. A bed already made without the pad (a previewed film's) is reused as it was
TAIL_PAD_S = 6.0
KEYS = {f"{n} {m}" for n in ("C", "C#", "Db", "D", "D#", "Eb", "E", "F", "F#", "Gb", "G", "G#", "Ab", "A", "A#", "Bb", "B")
        for m in ("major", "minor")}


def request(eng: dict, seconds: float) -> dict:
    """edl["music_engine"] -> a checked request; ValueError names the bad field (make_beds then falls back to the synth)"""
    cap = eng.get("caption")
    if not isinstance(cap, str) or not 10 <= len(cap) <= 500:
        raise ValueError(f"music_engine.caption: a genre + instruments prompt of 10-500 chars, got {cap!r}")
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
    extra = {}
    tier, lm = eng.get("tier", "turbo"), eng.get("lm", "none")
    if tier not in TIERS:
        raise ValueError(f"music_engine.tier: one of {'/'.join(TIERS)}, got {tier!r}")
    if lm not in LMS:
        raise ValueError(f"music_engine.lm: one of {'/'.join(LMS)}, got {lm!r}")
    if eng.get("device", "cpu") not in ("cpu", "gpu"):
        raise ValueError(f"music_engine.device: cpu or gpu, got {eng.get('device')!r}")
    st = eng.get("structure")
    if st is not None and (not isinstance(st, str) or len(st) > 300 or not re.fullmatch(rf"\s*(?:{STRUCT_TAG}\s*)+", st)):
        raise ValueError(f"music_engine.structure: section tags only, like '[Intro - sparse] [Main Theme] [Outro]', got {st!r}")
    steps = eng.get("steps", TIERS[tier]["steps"])
    if not isinstance(steps, int) or isinstance(steps, bool) or not 4 <= steps <= 100:
        raise ValueError(f"music_engine.steps: whole number 4-100, got {steps!r}")
    if tier != "turbo" or steps != TIERS[tier]["steps"]:  # only what differs from the old request: old cache keys stay valid
        extra["tier"], extra["steps"] = tier, steps  # steps in the key: a new step count is a new bed
    if lm != "none": extra["lm"] = lm
    if st: extra["structure"] = " ".join(st.split())
    if not 5 <= seconds <= MAX_S:
        raise ValueError(f"bed length {seconds:.1f} s: ACE-Step beds are 10-{MAX_S:g} s (longer than {ONE_RUN_S:g} s in parts)")
    secs = eng.get("sections")  # a bed of several styles, one per part (music/brief.py: "card": [ids]; Kamil 2026-12-14)
    if secs is not None:
        if not (isinstance(secs, list) and 2 <= len(secs) <= 8 and all(isinstance(x, dict) for x in secs)):
            raise ValueError(f"music_engine.sections: 2-8 objects of caption, bpm, key, structure, got {secs!r}")
        base = {k: v for k, v in eng.items() if k != "sections"}
        own = [request({**base, **x}, seconds) for x in secs]
        extra["sections"] = [{k: v for k, v in r.items() if k in ("caption", "bpm", "key", "structure")} for r in own]
    return {"caption": cap, "bpm": bpm, "key": key, "seed": seed, "seconds": round(max(seconds, 10.0), 2), **extra}


SECTION_MIN_S = 240.0  # a bed of several styles changes style no more often than this


def parts(req: dict) -> list[dict]:
    """one request per ACE run: the bed itself when it fits one run, else n parts of exactly PART_S that overlap by
    XFADE_S, each its own seed (seed + i: a new piece, the same caption, tempo and key) and its own cache entry. The parts
    do not depend on the film's exact length (finish_cmd cuts the stitched bed to it), so a re-cut long reuses them.
    With "sections" (several styles) part i plays section i (round the list): as many parts as the length needs, at least
    one per style while each still lasts SECTION_MIN_S; their length is rounded up to 30 s so a re-cut reuses them"""
    total, secs = req["seconds"], req.get("sections")
    base = {k: v for k, v in req.items() if k != "sections"}
    if secs:
        n = max(math.ceil((total - XFADE_S) / (PART_S - XFADE_S)), min(len(secs), int(total // SECTION_MIN_S)), 1)
        if n == 1:
            return [{**base, **secs[0]}]
        each = min(PART_S, math.ceil((total + (n - 1) * XFADE_S) / n / 30) * 30)
        return [{**base, **secs[i % len(secs)], "seed": req["seed"] + i, "seconds": float(each)} for i in range(n)]
    if total <= ONE_RUN_S:
        return [req]
    n = math.ceil((total - XFADE_S) / (PART_S - XFADE_S))
    return [{**req, "seed": req["seed"] + i, "seconds": PART_S} for i in range(n)]


def joins(ps: list[dict]) -> list[float]:
    """the second of the bed at which each part hands over to the next (the middle of its crossfade)"""
    out, t = [], 0.0
    for p in ps[:-1]:
        t += p["seconds"] - XFADE_S
        out.append(round(t + XFADE_S / 2, 2))
    return out


def loudness(path: Path, run=subprocess.run) -> float:
    """integrated loudness of a file in LUFS (ffmpeg ebur128)"""
    r = run(["ffmpeg", "-v", "info", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, check=True)
    m = re.findall(r"\bI:\s*(-?[0-9.]+) LUFS", r.stderr)
    if not m:
        raise ValueError(f"no loudness measured for {path}")
    return float(m[-1])


GAIN_MAX_DB = 12.0


def part_gains(lufs: list[float]) -> list[float]:
    """dB to add to each part so every part plays at LUFS before they are joined (Kamil 2026-12-14, 9:20 of the long: "wlaczyla
    inna muzyka i byla podglosniona na poczatku": the parts were joined as generated and one loudnorm ran over the whole bed,
    so a louder part started loud until it adapted)"""
    return [round(max(-GAIN_MAX_DB, min(GAIN_MAX_DB, LUFS - x)), 2) for x in lufs]


def stitch_cmd(srcs: list[Path], out: Path, gains: list[float] | None = None) -> list[str]:
    """parts -> one flac, each joined to the next by an XFADE_S crossfade (equal-power curves); gains = dB per part
    (part_gains): every part at the same loudness before the join"""
    if len(srcs) == 1:
        return ["ffmpeg", "-v", "error", "-y", "-i", str(srcs[0]), "-c:a", "flac", str(out)]
    g = gains or [0.0] * len(srcs)
    chain = [f"[{i}:a]volume={g[i]:g}dB[g{i}]" for i in range(len(srcs))]
    last = "[g0]"
    for i in range(1, len(srcs)):
        lab = f"[x{i}]"
        chain.append(f"{last}[g{i}]acrossfade=d={XFADE_S:g}:c1=qsin:c2=qsin{lab}")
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


def gen_timeout(seconds: float, tier: str = "turbo") -> int:
    """ACE-Step's own limit on one run (ACESTEP_GENERATION_TIMEOUT, default 600 s: it killed the long's 540 s part on CPU
    2026-12-06 at 600 s, ~3 s of compute per second of music): 8x the music, never under its default"""
    # XL-sft: 50 steps at ~19 s each on gfx1151 = 876 s for a 47 s bed (A/B 2026-12-13), so 40x the music
    return max(600, int(seconds * (40 if tier == "xl-sft" else 8)))


def generate(req: dict, dest: Path) -> None:
    """ACE-Step venv only: text -> flac at dest"""
    src = ACE_HOME / "src"
    sys.path.insert(0, str(src))
    os.environ.setdefault("ACESTEP_GENERATION_TIMEOUT", str(gen_timeout(req["seconds"], req.get("tier", "turbo"))))  # read when acestep is imported below
    os.environ["HF_HUB_OFFLINE"] = "1"  # weights are local; never the network at render time, even if the shell set it to 0 (before the imports read it)
    # loaded by name: the package exists only in ACE's venv (ACE_HOME/src), the pipeline's own python has no torch
    handler, infer, llm_inf = (importlib.import_module(f"acestep.{m}") for m in ("handler", "inference", "llm_inference"))
    AceStepHandler, LLMHandler = handler.AceStepHandler, llm_inf.LLMHandler
    GenerationConfig, GenerationParams, generate_music = infer.GenerationConfig, infer.GenerationParams, infer.generate_music
    dit, llm = AceStepHandler(), LLMHandler()
    tier, lm, dev = TIERS[req.get("tier", "turbo")], req.get("lm", "none"), os.environ.get("ACE_DEVICE", "cpu")
    dit.initialize_service(project_root=str(src), config_path=tier["model"], device=dev)
    if lm != "none":
        llm.initialize(checkpoint_dir=str(src / "checkpoints"), lm_model_path=lm, backend="pt", device=dev)
    p = GenerationParams(task_type="text2music", caption=req["caption"], duration=req["seconds"], bpm=req["bpm"],
                         keyscale=req["key"], instrumental=True, lyrics=req.get("structure") or "[Instrumental]",
                         thinking=lm != "none", use_cot_metas=False, use_cot_caption=False, use_cot_language=False,
                         seed=req["seed"], inference_steps=req.get("steps", tier["steps"]))
    c = GenerationConfig(batch_size=1, audio_format="flac", use_random_seed=False, seeds=[req["seed"]])
    tmp = dest.parent / (dest.stem + ".work")
    r = generate_music(dit, llm, p, c, save_dir=str(tmp))
    files = [a["path"] for a in (r.audios or [])]
    if not r.success or not files:
        raise RuntimeError(f"ACE-Step failed: {r.error!r}")
    os.replace(files[0], dest)
    shutil.rmtree(tmp, ignore_errors=True)  # the run's own folder (json, other formats): the cache keeps only <key>.flac


# peak RAM (GiB, graphics memory included on a chip that shares it) the bed declares to the queue (gpu-job -p). Undeclared, the
# queue started it beside other heavy work, free memory fell from 36 to 5 GB and the watchdog stopped the bed twice in a row
# (2026-12-18, exit 70). Measured: about 30 GB between the start and the stop. ACE_PEAK_GB overrides.
ACE_PEAK_GB = os.environ.get("ACE_PEAK_GB", "32")
GPU_LOCK_WAIT_S = 7200  # gpu-job waits this long for the lock, then exit 75 says "queued", not a silent hang
# the longest a bed of a short (<= SHORT_BED_S) may take inside make_beds: the wait for the lock plus the run (gpu_run's own
# timeout) and a margin. run_short.sh gives its beds step this limit: the generic 5400 s would kill a bed still in the queue
SHORT_BED_S = 90.0
BEDS_STEP_LIMIT_S = GPU_LOCK_WAIT_S + max(3600, int(SHORT_BED_S * 40)) + 600
GPU_EXIT = {70: "gpu-job watchdog: RAM fell under its floor, job stopped", 71: "gpu-job HOLD file exists after a GPU hang: check the GPU, remove ~/.cache/gpu-job.HOLD",
            72: "GPU hang during the job: queue held (~/.cache/gpu-job.HOLD)", 75: f"the GPU lock stayed busy {GPU_LOCK_WAIT_S} s (another job): the bed only queued"}


def gpu_run(cmd: list[str], seconds: float, run=subprocess.run) -> None:
    """the bed on the GPU through ~/.local/bin/gpu-job (one heavy GPU job at a time, its own memory cap; XL-sft ~19 s/step
    on gfx1151). gpu-job runs the job in a systemd scope gpu-<name>-<its pid>: a timeout here kills only gpu-job, so the
    scope is killed by its name too (else ACE keeps the GPU and the lock). Its exit codes are named (log: ~/.cache/gpu-job.log)"""
    name = f"ace-bed-{os.getpid()}"
    try:
        run(["gpu-job", "-m", "60G", "-p", ACE_PEAK_GB, "-n", name, "-a", "30", "-w", str(GPU_LOCK_WAIT_S), "--", "env", "ACE_DEVICE=cuda", *cmd],
            check=True, timeout=GPU_LOCK_WAIT_S + max(3600, int(seconds * 40)))
    except subprocess.TimeoutExpired:
        run(["systemctl", "--user", "kill", "--signal=KILL", f"gpu-{name}-*.scope"], check=False)
        raise
    except subprocess.CalledProcessError as e:
        if e.returncode in GPU_EXIT:
            raise subprocess.SubprocessError(f"{GPU_EXIT[e.returncode]} (gpu-job exit {e.returncode})") from e
        raise


def bed_or_stop(eng: dict, seconds: float, out: str, run=subprocess.run, environ=os.environ) -> bool:
    """make_beds' call: True = out holds the ACE bed. A failure (bad field, no venv, generation error or timeout) stops
    the film with SystemExit (Kamil 2026-12-06: a gate that lets it through is no gate; the 2026-12-06 long got the synth
    bed without a word); only ACE_FALLBACK=synth in the environment returns False, said on stderr, for the synth bed"""
    gpu = eng.get("device") == "gpu"
    apy = ACE_HOME / (".venv-rocm" if gpu else ".venv") / "bin" / "python"
    try:
        request(eng, seconds)
        if not apy.exists():
            raise FileNotFoundError(f"no ACE-Step venv {apy} (set ACE_HOME)")
        cmd = [str(apy), str(Path(__file__).resolve()), out, f"{seconds:.2f}",
               json.dumps({k: v for k, v in eng.items() if k not in ("name", "device")})]
        if gpu:
            gpu_run(cmd, seconds, run)
        else:
            run(cmd, check=True, timeout=max(3600, int(seconds * 6)))  # CPU ~3x the bed (parts of a long one after another), 2x margin
        return True
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        if environ.get("ACE_FALLBACK") != "synth":
            raise SystemExit(f"make_beds: ACE-Step bed failed ({e}); the plan asks for ACE. Fix it, or ACE_FALLBACK=synth for the synth bed") from e
        print(f"make_beds: ACE-Step bed failed, synth bed instead (ACE_FALLBACK=synth): {e}", file=sys.stderr)
        return False


def to_generate(part: dict, one_run: bool, exists=lambda p: p.exists()) -> tuple[dict, Path]:
    """the request ACE runs for a part and its cache file: a one-run bed TAIL_PAD_S longer, unless the bed without the pad
    is in the cache already (made before the pad, or previewed): that one is reused"""
    plain = CACHE / f"{cache_key(part)}.flac"
    if not one_run or exists(plain):
        return part, plain
    padded = {**part, "seconds": round(min(part["seconds"] + TAIL_PAD_S, ONE_RUN_S), 2)}  # never over one ACE run
    return padded, CACHE / f"{cache_key(padded)}.flac"


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    out, seconds = Path(argv[0]), float(argv[1])
    req = request(json.loads(argv[2]), seconds)
    CACHE.mkdir(parents=True, exist_ok=True)
    raws = []
    for i, part in enumerate(ps := parts(req)):
        part, raw = to_generate(part, len(ps) == 1)
        if raw.exists():
            print(f"ace_bed: reuse {raw}")
        else:
            t = time.time()
            print(f"ace_bed: generating part {i + 1}/{len(ps)}, {part['seconds']} s on {os.environ.get('ACE_DEVICE', 'cpu')} "
                  f"({part['caption'][:60]}...)", flush=True)
            generate(part, raw)
            print(f"ace_bed: {time.time() - t:.0f} s -> {raw}", flush=True)
        raws.append(raw)
    lufs: list[float] = []
    if len(raws) > 1:
        lufs = [loudness(r) for r in raws]
        # by its parts, not the film's length; "level": parts matched in loudness (a bed stitched before 2026-12-14 was not)
        whole = CACHE / f"{cache_key({**req, 'seconds': sum(p['seconds'] for p in ps), 'parts': len(raws), 'level': 1})}.flac"
        if not whole.exists():
            tmp = whole.with_suffix(".tmp.flac")
            subprocess.run(stitch_cmd(raws, tmp, part_gains(lufs)), check=True)
            os.replace(tmp, whole)
        raws = [whole]
    subprocess.run(finish_cmd(raws[0], out, seconds), check=True)
    # where the bed changes part: music_check.py holds the level across each join (an empty list for a one-part bed, so a
    # file left by an older, longer bed never judges this one)
    out.with_suffix(".joins.json").write_text(json.dumps({"joins": [t for t in joins(ps) if t < seconds], "part_lufs": lufs}))
    print(f"ace_bed: {out} ({seconds:.2f} s, {LUFS} LUFS)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
