#!/usr/bin/env python3
"""transcript_check: a long cuts only what the AUDIO proves is a mistake, never content.

    python3 transcript_check.py <work> [plan_long.json]     prints the problems, exit 1 when there are any

Kamil 2026-12-06: "na poczatku ogolnie miales miec zasade ze tylko tniesz faile i powtorzenia a nie tniesz ogolnie
tresci bo tresc jest dobrze napisana - zapisz to w zasadach blokadach na stale". The long of 2026-12-06 lost its whole
opening (recording 0-240 s: Jason Lemkin's database, who I am, the 7 behaviours, behaviour 1 "AI przytakuje"): its
base.cw.json was merged from part transcripts and the first part (the loop short, recording ~301-541 s) was placed at
0 s (parts.json offset 0). The words at 0-240 s were then a copy of words 673-1213, so cuts.py's named cut
"retake: take 1 of words 667-1207" looked right on paper (difflib 0.99 against itself) and nobody listened.

cuts.py checks that every cut is named; this checks the name against what whisper hears in the recording itself:
  heard     every cut run of >= MIN_WORDS words: the plan's words at that time must match the audio (SIM), else the
            transcript is not the recording (re-transcribe before cutting anything)
  twin      a "retake" cut of >= MIN_WORDS words: what he says there must also be in the kept words (SIM over the best
            window), else it is content said once and must stay
  sample    a SAMPLE_S window every SAMPLE_EVERY s of the recording: words vs audio (a misplaced part that is kept
            shows up here)
Whisper results are cached in <work>/transcript_check.json by source file, size, mtime and window.
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

import cuts

MIN_WORDS = 15  # a shorter cut is a false start or a slip: build_edl / words_check see those
SIM = 0.6  # whisper of the same speech twice agrees ~0.9; another sentence ~0.1-0.3
HEAR_MAX_S = 30.0  # the first 30 s of a cut are enough to tell what it is
SAMPLE_EVERY = 300.0
SAMPLE_S = 20.0
CACHE = "transcript_check.json"

Hear = Callable[[float, float], str]  # (start s, end s) of the recording -> what whisper hears there


def norm(text: str) -> list[str]:
    """lower-case words without punctuation: whisper's commas and capitals are not the speech"""
    return re.findall(r"[0-9a-ząćęłńóśźż]+", text.lower())


def sim(a: list[str], b: list[str]) -> float:
    if not a and not b: return 1.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def words_in(W: list[dict], t0: float, t1: float) -> list[str]:
    """the transcript's words that start inside [t0, t1)"""
    return [x for w in W if t0 <= w["offsets"]["from"] / 1000 < t1 for x in norm(w["text"])]


def best_twin(heard: list[str], kept: list[list[str]]) -> float:
    """the best match of HEARD inside any kept run (a window of the same length, step 3 words)"""
    n, best = len(heard), 0.0
    for run in kept:
        if len(run) <= n: best = max(best, sim(heard, run)); continue
        for i in range(0, len(run) - n + 1, 3): best = max(best, sim(heard, run[i:i + n]))
    return best


def problems(plan: dict, W: list[dict], hear: Hear, total_s: float) -> list[str]:
    bad: list[str] = []
    t = lambda i, k="from": W[i]["offsets"][k] / 1000
    keeps = plan.get("keeps") or []
    kept = [[x for i in range(int(a), int(b) + 1) for x in norm(W[i]["text"])] for a, b in keeps]
    named = {}
    for k, v in (plan.get("cuts") or {}).items():
        m = cuts.KEY.match(k)
        if m: named[(int(m.group(1)), int(m.group(2) or m.group(1)))] = v
    for a, b in cuts.dropped(keeps, len(W)):
        if b - a + 1 < MIN_WORDS: continue
        t0 = t(a); t1 = min(t(b, "to"), t0 + HEAR_MAX_S)
        heard, said = norm(hear(t0, t1)), words_in(W, t0, t1)
        s = sim(heard, said)
        if s < SIM:
            bad.append(f"w{a}-{b} ({t0:.0f}-{t1:.0f} s): the transcript is not what the recording says there "
                       f"(sim {s:.2f} < {SIM}): heard {' '.join(heard[:14])!r}, words say {' '.join(said[:14])!r}; "
                       f"re-transcribe the recording before cutting")
            continue
        why = next((v for (x, y), v in named.items() if x <= a and b <= y), "")
        if isinstance(why, str) and why.split(":", 1)[0].strip() == "retake":
            tw = best_twin(heard, kept)
            if tw < SIM:
                bad.append(f"w{a}-{b} ({t0:.0f}-{t1:.0f} s) is cut as a retake but no kept words say it again "
                           f"(best {tw:.2f} < {SIM}): {' '.join(heard[:14])!r}... is content said once: keep it")
    s0 = 0.0
    while s0 + SAMPLE_S <= total_s:
        heard, said = norm(hear(s0, s0 + SAMPLE_S)), words_in(W, s0, s0 + SAMPLE_S)
        if len(heard) >= 8 and (s := sim(heard, said)) < SIM:  # fewer words heard = a pause or music: nothing to compare
            bad.append(f"sample {s0:.0f}-{s0 + SAMPLE_S:.0f} s: the transcript is not the recording (sim {s:.2f} < {SIM}): "
                       f"heard {' '.join(heard[:12])!r}, words say {' '.join(said[:12])!r}")
        s0 += SAMPLE_EVERY
    return bad


def whisper_hear(src: Path, cache_file: Path) -> Hear:
    """whisper of the recording's audio in a window, cached by file identity and window"""
    import whisper_bin
    st = src.stat(); ident = f"{src.resolve()}|{st.st_size}|{int(st.st_mtime)}"
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    if cache.get("src") != ident: cache = {"src": ident, "heard": {}}

    def hear(t0: float, t1: float) -> str:
        key = f"{t0:.2f}-{t1:.2f}"
        if key not in cache["heard"]:
            with tempfile.TemporaryDirectory() as d:
                wav = Path(d) / "w.wav"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(src),
                                "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
                whisper_bin.run(["-nt", "-otxt", "-of", str(Path(d) / "w"), str(wav)], check=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                cache["heard"][key] = (Path(d) / "w.txt").read_text()
            cache_file.write_text(json.dumps(cache, ensure_ascii=False, indent=0))
        return cache["heard"][key]
    return hear


def check(work: Path, plan: dict) -> list[str]:
    """problems of a long's plan in WORK against its recording (plan "src"); no src or words = one problem"""
    if not plan.get("src") or not plan.get("words"): return ["plan has no \"src\" or \"words\": the cuts cannot be heard"]
    src = Path(plan["src"]); src = src if src.is_absolute() else work / src
    if not src.exists(): return [f"recording {src} is missing: the cuts cannot be heard"]
    W = json.loads((work / plan["words"]).read_text())["transcription"]
    total = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)]))
    return problems(plan, W, whisper_hear(src, work / CACHE), total)


def main(argv: list[str]) -> int:
    if len(argv) < 2: print((__doc__ or "").split("\n\n")[1]); return 2
    work = Path(argv[1]); plan = json.loads((work / (argv[2] if len(argv) > 2 else "plan_long.json")).read_text())
    bad = check(work, plan)
    for b in bad: print("FAIL", b)
    print("transcript_check:", "OK" if not bad else f"{len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
