#!/usr/bin/env python3
"""words_windows.py <rough> <final> [--win 60] [--json out.json] — no word of the cut lost in the finished film, compared
window by window on the same film times, a disagreement settled by the sound itself.

Why: words_check sound hears the cut and the film each in ONE long whisper pass. Over 2 h 18 min that pass loops (three words
2272 times, 2026-12-17) and splits the text another way on the two sides: 128 "missing" words, 16 of 16 sampled were whisper's
own drops (the words are in a 14 s window of the film). Letting a missing word pass wherever the voice is heard would also pass
a word eaten in the middle of speech. Here:
  1. both files are cut at the SAME silences of the cut (the film has the cut's timeline) into windows of about WIN_S s;
  2. each window is heard on its own, names whisper spells many ways are one word (style/heard_names.json), the words compared
     per window;
  3. a window with a word heard in the cut and not in the film is compared as sound: band levels of the two frame by frame
     (each band's median over the window taken out, so the voice repair's EQ of up to +-10 dB does not count), smoothed
     over 0.2 s, on the cut's speech frames. Measured on that film: the same speech 2.5-6.5 dB at worst over a
     window, 0.4 s of speech zeroed 122-141 dB, cut out and spliced 24.9-141 dB. SIG_FAIL_DB between them: under it the
     word is in the film and whisper heard it another way (a warning, with the number); over it the sound differs there
     (FAIL, with the film time).
Exit 0 = no word lost, 1 = lost (named with film time and dB), 2 = could not measure (nothing heard, no silence to cut at,
a tool failed): never a pass.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import whisper_bin
from cpu_budget import low_priority
from mic_repair import HOP, frames_db, speech_mask
from retake_check import silences
from words_check import context, missing, norm

WIN_S = 60.0       # window length aimed at: long enough for whisper's context, short enough that it cannot loop or drift
MAX_WIN = 3.0      # a window over MAX_WIN * WIN_S = no silence to cut at (music under the voice?): not measured
EDGE_WORDS = 3     # the film's first and last words (fade in/out), as words_check sound
SR = 48000         # mic_repair's frame grid
SIG_FAIL_DB = 12.0  # see 3. above: the same speech <= 6.5 dB, a lost 0.4 s >= 24.9 dB (2026-12-17)
SMOOTH_S, SHIFT_FRAMES = 0.2, 10  # a lost syllable is ~0.2 s; the film may sit up to 10 hops (107 ms) off the cut
# names whisper spells many ways on the same sound, as data: {"names": {"<name>": "<regular expression of a whole word>"}}
NAMES = [(re.compile(rx), name) for name, rx in
         json.loads((Path(__file__).resolve().parent / "style" / "heard_names.json").read_text(encoding="utf-8"))["names"].items()]


def canon(word: str) -> str:
    for rx, name in NAMES:
        if rx.fullmatch(word): return name
    return word


def windows(sil: list[tuple[str, float]], length: float, win: float = WIN_S) -> list[tuple[float, float]]:
    """[a, b) spans covering [0, length], cut in the middle of a silence once a span reached `win` seconds: no word is
    split between two windows (the cut and the film share these times)"""
    mids, start = [], None
    for kind, t in sil:
        if kind == "start": start = t
        elif start is not None: mids.append((start + t) / 2); start = None
    out, a = [], 0.0
    for m in mids:
        if m - a >= win and length - m >= win / 3:  # never leave a sliver of a window at the end
            out.append((a, m)); a = m
    out.append((a, length))
    return out


def hear(media: str, spans: list[tuple[float, float]], backend: str | None, scratch: str) -> tuple[list[list[str]], str]:
    """each window's words (canonical names), one whisper run over all windows; and the build that heard them.
    The windows' wav files go to `scratch` (next to the media: ~265 MB for 2 h, /tmp may be memory)"""
    with tempfile.TemporaryDirectory(prefix="words-win-", dir=scratch) as d:
        files = []
        for i, (a, b) in enumerate(spans):
            f = f"{d}/{i:04d}.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", media, "-vn", "-ac", "1",
                            "-ar", "16000", f], check=True, timeout=300)
            files += ["-f", f]
        log = f"{d}/whisper.log"
        with open(log, "w", encoding="utf-8") as lf:
            try:
                _, used = whisper_bin.run(["-nt", "-otxt", *files], backend=backend, stdout=subprocess.DEVNULL, stderr=lf,
                                          check=True, preexec_fn=low_priority, timeout=14400)
            except subprocess.SubprocessError as e:
                tail = Path(log).read_text(encoding="utf-8", errors="replace")[-400:]
                raise RuntimeError(f"whisper on {media}: {e}; its log ends: {tail}") from e
        texts = [Path(f"{d}/{i:04d}.wav.txt").read_text(encoding="utf-8") for i in range(len(spans))]
    return [[canon(w) for w in norm(t)] for t in texts], used


def read(media: str, a: float, b: float) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", media, "-vn", "-ac", "1", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True, check=True, timeout=300)
    return np.frombuffer(r.stdout, np.float32).copy()


def sound_gap(cut: np.ndarray, film: np.ndarray) -> tuple[float, float]:
    """(worst band-level difference in dB, its time in s from the window start) on the cut's speech frames: each band's
    median difference over the window removed (EQ), the film shifted to the cut first, smoothed over SMOOTH_S"""
    # nothing measured is never "the same sound": a film window shorter than the cut's, an empty
    # one, a cut window with no speech or a flat side cannot be compared -> ValueError -> exit 2
    if len(film) < len(cut) - SHIFT_FRAMES * HOP:
        raise ValueError(f"the film window is {len(film) / SR:.2f} s, the cut's {len(cut) / SR:.2f} s")
    _, mc, bc = frames_db(cut); _, mf, bf = frames_db(film)
    n = min(len(mc), len(mf))
    if n < 2 * SHIFT_FRAMES + 2:
        raise ValueError(f"a window of {len(cut) / SR:.2f} s is too short to compare as sound")
    if float(np.std(mc)) == 0.0 or float(np.std(mf)) == 0.0:
        raise ValueError("one side of the window is flat (digital silence)")

    def corr(s: int) -> float:
        r = float(np.corrcoef(mc[max(0, s):n + min(0, s)], mf[max(0, -s):n - max(0, s)])[0, 1])
        return r if np.isfinite(r) else -1.0
    best = max(range(-SHIFT_FRAMES, SHIFT_FRAMES + 1), key=corr)
    c0, f0, m = max(0, best), max(0, -best), n - abs(best)
    bc, bf, mc = bc[c0:c0 + m], bf[f0:f0 + m], mc[c0:c0 + m]
    sp = speech_mask(mc)
    if not sp.any():
        raise ValueError("no speech in the cut's window to compare")
    band_diff = bc - bf
    frame_gap = np.abs(band_diff - np.median(band_diff[sp], axis=0)).mean(axis=1)
    smooth = max(1, round(SMOOTH_S * SR / HOP))
    gap = np.where(sp, np.convolve(frame_gap, np.ones(smooth) / smooth, mode="same"), 0.0)
    worst = int(np.argmax(gap))
    return float(gap[worst]), (worst + c0) * HOP / SR


def judge(spans: list[tuple[float, float]], cut: list[list[str]], film: list[list[str]]) -> list[tuple[int, str]]:
    """(window index, '<a>-<b> s: missing <words in context> | film: ...') for every word of a cut window absent from the
    film's same window"""
    total, seen, bad = sum(len(w) for w in cut), 0, []
    for j, ((a, b), exp, got) in enumerate(zip(spans, cut, film, strict=True)):
        for i, gone, instead in missing(exp, got):
            k = seen + i
            if k < EDGE_WORDS or k + len(gone) > total - EDGE_WORDS:
                continue
            bad.append((j, f"{a:.1f}-{b:.1f} s: missing {context(exp, i, len(gone))} | film: {' '.join(instead) or '-'}"))
        seen += len(exp)
    return bad


def settle(flags: list[tuple[int, str]], spans: list[tuple[float, float]], rough: str, film: str) -> tuple[list[str], list[str]]:
    """(lost, warnings): each flagged window compared as sound once (see 3. in the module text)"""
    lost, warn, gap = [], [], {}
    for j, line in flags:
        if j not in gap:
            a, b = spans[j]
            gap[j] = sound_gap(read(rough, a, b), read(film, a, b))
        db, at = gap[j]
        t = spans[j][0] + at
        if db >= SIG_FAIL_DB: lost.append(f"{line} (sound differs {db:.1f} dB at {t:.2f} s)")
        else: warn.append(f"{line} (same sound, worst {db:.1f} dB at {t:.2f} s: whisper heard it another way)")
    return lost, warn


def main(argv: list[str]) -> int:
    out, win = None, WIN_S
    try:
        if "--json" in argv: i = argv.index("--json"); out = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
        if "--win" in argv: i = argv.index("--win"); win = float(argv[i + 1]); argv = argv[:i] + argv[i + 2:]
        if len(argv) != 2: raise ValueError("two files expected")
        if win <= 0: raise ValueError(f"--win {win}: a window length in seconds > 0")
    except (IndexError, ValueError) as e:
        print(f"words windows: {e}\n{__doc__}", file=sys.stderr); return 2
    rough, film = argv
    scratch = os.path.dirname(os.path.abspath(rough))
    try:
        def dur(m: str) -> float:
            return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", m],
                                        capture_output=True, text=True, check=True, timeout=60).stdout)
        length, flen = dur(rough), dur(film)
        if abs(flen - length) > 1.0:  # the windows assume one timeline: another length is not this film
            raise ValueError(f"the film is {flen:.2f} s, the cut {length:.2f} s")
        spans = windows(silences(rough), length, win)
        long = [(a, b) for a, b in spans if b - a > MAX_WIN * win]
        if long: raise ValueError(f"no silence to cut at for {long[0][1] - long[0][0]:.0f} s from {long[0][0]:.0f} s")
        print(f"words windows: {len(spans)} windows; hearing the cut", file=sys.stderr, flush=True)
        cut, used = hear(rough, spans, None, scratch)
        print(f"words windows: hearing the film ({used} build)", file=sys.stderr, flush=True)
        heard, used_b = hear(film, spans, used, scratch)  # both sides on the same build (the GPU one may fall back)
        if used_b != used:
            print(f"words windows: the cut heard by the {used} build, the film by {used_b}; both again on the CPU", file=sys.stderr)
            cut, _ = hear(rough, spans, "cpu", scratch); heard, _ = hear(film, spans, "cpu", scratch)
        if not sum(map(len, cut)):
            raise ValueError("whisper heard no word in the cut")
        if not sum(map(len, heard)):  # no word on the film side is not a measurement either
            raise ValueError("whisper heard no word in the film")
        lost, warn = settle(judge(spans, cut, heard), spans, rough, film)
        if out:  # inside the try: a bad --json path is "not measured", not exit 1 = "a word lost"
            Path(out).write_text(json.dumps({"windows": len(spans), "cut_words": sum(map(len, cut)), "film_words": sum(map(len, heard)),
                                             "lost": lost, "warnings": warn, "spans": spans, "cut": cut, "film": heard},
                                            ensure_ascii=False), encoding="utf-8")
    # a tool or numpy failure is "not measured" (exit 2), never a traceback's exit 1 = "a word lost"
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, IndexError, KeyError, TypeError, ArithmeticError,
            MemoryError) as e:
        print(f"words windows: FAILED to measure {rough} / {film}: {type(e).__name__}: {e}", file=sys.stderr)
        print("words windows: not measured"); return 2
    for x in lost: print(x)
    for x in warn: print("WARN " + x)
    print(f"words windows: {len(spans)} windows, cut {sum(map(len, cut))} words, film {sum(map(len, heard))}, "
          f"{len(lost)} lost, {len(warn)} heard another way" + ("" if lost else " OK"))
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
