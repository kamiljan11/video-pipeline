#!/usr/bin/env python3
"""words_check: no word of the speaker lost on the way to the finished film.

    python3 words_check.py cut <edl.txt> <rough.mkv>       the plan's kept words vs what whisper hears in the cut
    python3 words_check.py sound <rough.mkv> <final.mp4>   the cut vs the finished film (voice chain, mix, mux)
    [--json out.json]

Kamil, many times (latest 2026-11-08 "0:04 uciales moje gadanie ... juz ktorys raz ci zglaszam"): words cut at the
edges or eaten later. Film 2026-11-04 long lost "Przez" (0.65 s dropped in stage 2) and "I" of "I wtedy" (the noise
gate); verify_cut.py flagged only runs of 2+ words and ran by hand. Here:
  cut   (plan text vs whisper of rough.mkv): whisper also mishears, so FAIL = a run of >= 2 missing words or one
        missing word of >= 4 letters; shorter single words = WARN
  sound (whisper of rough vs whisper of final, the same model on nearly the same sound): FAIL = any missing word
        that whisper heard in the cut, except the 3 words at either end of the film, unless assemble's audio graph
        rendered as two stems shows the voice MASK_DB over music+sfx at that word (then WARN: whisper misheard)
"""
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import terms
import timeline
import whisper_bin
from cpu_budget import low_priority
from progress import progress_file

SPEECH_DB = -40.0  # mean level of a said word in rough.mkv (speech measured -15..-25 dB, the cut-out pauses -51..-61 dB)
MASK_DB = 10.0  # voice over music+sfx at a said word; the misheard words of 2026-11-08 s02/s04 sat 25-38 dB above the bed
SR = 16000
WORD = re.compile(r"[a-ząćęłńóśźż0-9%]+")


def norm(text: str) -> list[str]:
    return WORD.findall(text.lower())


USED: dict[str, str] = {}  # media -> the whisper build ('gpu'/'cpu') its words came from in this run


def transcribe(media: str, backend: str | None = None) -> list[str]:
    """whisper's words of a film; cached next to it as <media>.heard.txt keyed by size, mtime and the whisper build
    (cut + sound read the same rough; the GPU and CPU builds differ in ~0.4 % of the words, whisper_bin)"""
    want = backend or whisper_bin.choice()
    st = os.stat(media); key = f"{st.st_size}:{int(st.st_mtime)}"
    cache = Path(media + ".heard.txt")
    if cache.exists():
        head, _, body = cache.read_text(encoding="utf-8").partition("\n")
        if head in (f"{key}:{want}", key if want == "cpu" else None):  # a key without a build: written by the CPU build
            USED[media] = want; return body.split()
    words, used = _whisper(media, backend=want)
    rep = looped(words)
    if rep:  # whisper fed its own text back and repeated one phrase (dry7 2026-11-23: one 6-word phrase 1382 times,
        # 9434 words heard of 4367, seven passages swallowed): hear it again without the text context
        print(f"WARN words_check: whisper looped on {media} ({rep}); heard again with -mc 0", file=sys.stderr)
        words, used = _whisper(media, backend=want, context=False)
        if looped(words): print(f"WARN words_check: whisper still loops on {media} with -mc 0 ({looped(words)})", file=sys.stderr)
    USED[media] = used
    try: cache.write_text(f"{key}:{used}\n" + " ".join(words), encoding="utf-8")
    except OSError as e: print(f"words_check: no cache for {media}: {e}", file=sys.stderr)
    return words


LOOP_N, LOOP_MAX = 6, 20  # a 6-word phrase heard more than 20 times = a whisper loop, not speech (real repeats stay under 5)


def looped(words: list[str]) -> str:
    """the phrase whisper repeats with its count, "" when no 6-word phrase is heard over LOOP_MAX times"""
    seen: dict[tuple[str, ...], int] = {}
    for i in range(len(words) - LOOP_N + 1):
        k = tuple(words[i:i + LOOP_N]); seen[k] = seen.get(k, 0) + 1
    top = max(seen.items(), key=lambda kv: kv[1], default=None)
    return f"{' '.join(top[0])!r} x{top[1]}" if top and top[1] > LOOP_MAX else ""


REHEAR_MAX = 24  # short-window re-hearings a check (2-4 whisper passes each, ~10 s a pass: the 2026-11-14 long had 12 flags, 24 passes in 3:47); a run with more flags fails, it does not stall


def _whisper(media: str, timeout: int = 7200, backend: str | None = None, context: bool = True) -> tuple[list[str], str]:
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", media, "-vn", "-ac", "1", "-ar", "16000", wav], check=True, timeout=1800)
        # render_status reads the % for the widget; one file a run (cut and sound may hear the same media at once), and a
        # folder we cannot write only loses the %, never the check
        prog = progress_file(media, os.getpid())
        try:
            prog.parent.mkdir(parents=True, exist_ok=True)
            pf = prog.open("w")
        except OSError as e:
            print(f"words_check: no progress file {prog}: {e}", file=sys.stderr)
            pf = None
        try:
            _, used = whisper_bin.run(["-pp", "-otxt", "-of", os.path.join(tmp, "a"), *([] if context else ["-mc", "0"]), wav], backend=backend,
                                      stdout=subprocess.DEVNULL, stderr=pf or subprocess.DEVNULL, check=True, preexec_fn=low_priority, timeout=timeout)
        finally:
            if pf is not None:
                pf.close(); prog.unlink(missing_ok=True)
        return norm(Path(tmp, "a.txt").read_text(encoding="utf-8")), used


def missing(expected: list[str], heard: list[str]) -> list[tuple[int, list[str], list[str]]]:
    """(index in expected, missing words, what was heard there instead) for every gap"""
    out = []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, expected, heard, autojunk=False).get_opcodes():
        # the same letters split another way ("nie sprawdzone" / "niesprawdzone", 2026-11-08 s04) is not a lost word
        if op == "replace" and "".join(expected[a1:a2]) == "".join(heard[b1:b2]):
            continue
        if op == "delete" or (op == "replace" and a2 - a1 > b2 - b1):
            out.append((a1, expected[a1:a2], heard[b1:b2]))
    return out


def context(words: list[str], i: int, n: int) -> str:
    return f"{' '.join(words[max(0, i - 4):i])} [[{' '.join(words[i:i + n])}]] {' '.join(words[i + n:i + n + 4])}"


def judge(mode: str, expected: list[str], heard: list[str]) -> tuple[list[str], list[str]]:
    bad, warn = [], []
    for i, gone, instead in missing(expected, heard):
        line = f"missing: {context(expected, i, len(gone))} | heard: {' '.join(instead) or '-'}"
        if mode == "sound":
            if i < 3 or i + len(gone) > len(expected) - 3: warn.append(line + " (film edge)")
            else: bad.append(line)
        elif len(gone) >= 2 or any(len(w) >= 4 for w in gone): bad.append(line)
        else: warn.append(line)
    return bad, warn


def token_times(plan: dict, words: list[dict]) -> list[tuple[float, float]]:
    """source (start, end) of every token of the plan text, in the order norm() reads edl_<n>.txt (build_edl joins the
    kept words' text); [] when the tokens do not line up one to one (then nothing is confirmed, the check stays as strict)"""
    # the text build_edl writes, from the same function: a repaired word may be more tokens than the one heard ("Klod" ->
    # "Claude Code"), so the tokens are counted on the caption's words (2026-12-16: 21510 tokens against 21465 timed)
    texts = terms.caption_texts(words, plan.get("word_fix"))
    out = []
    for k in plan["keeps"]:  # [w0, w1] or [w0, w1, {"t0", "t1"}] (build_edl.py plan format)
        for i in range(k[0], k[1] + 1):
            w = words[i]; out += [(w["offsets"]["from"] / 1000, w["offsets"]["to"] / 1000)] * len(norm(texts[i]))
    return out


# a word start this far before a piece's in-point counts from the in-point: transcript starts run early (v5 s04 2026-11-10:
# "Claude" stamped 279.786 s, before "W" at 279.890 s, speech from 279.87 s, the piece from 279.814 s in silence)
WORD_LEAD = 0.15


def film_time(segments: list[dict], t: float, lead: float = 0.0) -> float | None:
    """film time of source time t: the piece that holds it (seg_exact lengths); a piece starting at most `lead` s after t
    gives its own start; None when t was cut out"""
    starts = timeline.starts(segments, True)
    for s, start in zip(segments, starts, strict=True):
        if s["in"] <= t <= s["out"]:
            return start + (t - s["in"])
    for s, start in zip(segments, starts, strict=True):
        if 0 < s["in"] - t <= lead:
            return start
    return None


def piece_clamp(segments: list[dict], start: float, end: float) -> float:
    """end, held inside the piece that plays start (a word's end time may run into a pause the cut took out)"""
    for s in segments:
        if s["in"] <= start <= s["out"]:
            return min(end, s["out"])
    return start


def mean_db(media: str, t0: float, d: float) -> float | None:
    """mean level of media over [t0, t0+d]; None when ffmpeg gave no measurement (the caller keeps the word a problem)"""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{t0:.3f}", "-t", f"{d:.3f}", "-i", media, "-vn",
                            "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, check=False, timeout=120)
    except (subprocess.TimeoutExpired, OSError) as e:  # hung or missing ffmpeg: no measurement, never a fake level
        print(f"words_check: volumedetect on {media} at {t0:.2f} s failed: {e}", file=sys.stderr)
        return None
    m = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr)
    if not m:
        print(f"words_check: no volumedetect on {media} at {t0:.2f} s: {r.stderr.strip().splitlines()[-1:]}", file=sys.stderr)
    return float(m.group(1)) if m else None


def confirm_kept(bad: list[str], expected: list[str], times: list[tuple[float, float]], segments: list[dict], rough: str
                 ) -> tuple[list[str], list[str]]:
    """cut mode: a word whisper did not hear in rough.mkv is kept when its source time lies in a piece of the cut and
    rough.mkv has speech there (2026-11-08 long: 8 FAILs, all names and fillers whisper misheard; the pauses cut out
    around them were silence). Problems that stay: a word outside every piece, or silence where it should be."""
    if len(times) != len(expected):
        return bad, []
    still, kept = [], []
    for i, gone, _ in missing(expected, transcribe(rough)):
        line = next((x for x in bad if x.startswith(f"missing: {context(expected, i, len(gone))} ")), None)
        if line is None:
            continue
        # pieces are found by word starts: the transcript's end times run late (2026-11-08 "Claude." ended 0.1 s after its
        # piece, the cut-out pause after it was silence, -60 dB); the last end only widens the level window below, held
        # inside the piece that plays its start (piece_clamp), so a cut-out pause is never measured
        f0, f1 = film_time(segments, times[i][0], WORD_LEAD), film_time(segments, times[i + len(gone) - 1][0], WORD_LEAD)
        if f0 is not None and f1 is not None and f1 < f0:  # word starts out of order in the transcript
            f0, f1 = f1, f0
        if f0 is None or f1 is None:
            still.append(line + " (cut out)")
            continue
        # to the last word's end, inside its own piece: a start stamped early in a pause put the 0.3 s window on silence
        # (2026-12-07 long "roku": stamped 23.08 s, said 23.5-23.9 s, film 10.79 s measured -50 dB, the film = the recording)
        e1 = film_time(segments, piece_clamp(segments, times[i + len(gone) - 1][0], times[i + len(gone) - 1][1]))
        db = mean_db(rough, f0, max(max(f1, e1 or f1) - f0, 0.0) + 0.3)
        if db is None:
            still.append(line + f" (level at {f0:.2f} s not measured, see the ffmpeg line above)")
        elif db > SPEECH_DB:
            kept.append(f"{line} (whisper did not hear it; kept in the cut at {f0:.2f} s, speech {db:.1f} dB)")
        else:
            still.append(line + f" (silence at {f0:.2f} s: {db:.1f} dB)")
    return still, kept


def stems(args_json: Path) -> tuple[np.ndarray, np.ndarray] | None:
    """the voice and the bed (ducked music + sfx) of the finished film, rendered apart by assemble's own audio graph
    (assemble.audio.args.json): the mix is exactly voice + bed, so their ratio says if a word is still audible.
    None when the graph is not the known shape or ffmpeg fails (then nothing is confirmed)."""
    try:
        cmd = json.loads(args_json.read_text(encoding="utf-8"))["audio"]
        i = cmd.index("-filter_complex")
    except (OSError, ValueError, KeyError) as e:
        print(f"words_check: no audio graph in {args_json}: {e}", file=sys.stderr); return None
    if no_bed(args_json):  # the voice alone (MUSIC_CHECK=off): the graph's output is the voice, nothing lies under it.
        # sound mode then keeps a word whisper missed where the voice is there and fails one where it went silent
        # (2026-12-17: 128 mishearings in a 2 h film stayed FAIL on 'unknown mix')
        lab = cmd.index("-map", i) + 1
        with tempfile.TemporaryDirectory() as tmp:
            v = os.path.join(tmp, "v.raw")
            try:
                subprocess.run([*cmd[:i], "-filter_complex", cmd[i + 1], "-map", cmd[lab], "-ac", "1", "-ar", str(SR), "-f", "f32le", v],
                               capture_output=True, check=True, preexec_fn=low_priority, timeout=1800)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
                print(f"words_check: voice of {args_json} failed: {e}", file=sys.stderr); return None
            a = np.fromfile(v, np.float32)
        return a, np.zeros_like(a)
    head, _, tail = cmd[i + 1].rpartition(";")
    if not tail.startswith("[vm][mud][sx]amix"):
        print(f"words_check: unknown mix in {args_json}: {tail[:60]}", file=sys.stderr); return None
    graph = head + ";[mud][sx]amix=inputs=2:normalize=0:duration=first[bg]"
    with tempfile.TemporaryDirectory() as tmp:
        v, bg = os.path.join(tmp, "v.raw"), os.path.join(tmp, "b.raw")
        out = ["-ac", "1", "-ar", str(SR), "-f", "f32le"]
        try:
            subprocess.run([*cmd[:i], "-filter_complex", graph, "-map", "[vm]", *out, v, "-map", "[bg]", *out, bg],
                           capture_output=True, check=True, preexec_fn=low_priority, timeout=1800)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
            print(f"words_check: stems of {args_json} failed: {e}", file=sys.stderr); return None
        a, b = np.fromfile(v, np.float32), np.fromfile(bg, np.float32)
    n = min(len(a), len(b))
    return a[:n], b[:n]


def _db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(x.astype(np.float64) ** 2) + 1e-12))


def voice_over_bed(voice: np.ndarray, bed: np.ndarray, t0: float, t1: float) -> float | None:
    """lowest voice-minus-bed level (dB) over the 0.3 s windows of [t0, t1] that hold speech; None when none do"""
    w, h, lows = int(0.3 * SR), int(0.05 * SR), []
    for s in range(int(t0 * SR), max(int(t1 * SR) - w, int(t0 * SR)) + 1, h):
        vv, bb = voice[s:s + w], bed[s:s + w]
        if len(vv) == w and _db(vv) > -35:
            lows.append(_db(vv) - _db(bb))
    return min(lows) if lows else None


def locate(expected: list[str], i: int, n: int, plan_toks: list[str], times: list[tuple[float, float]],
           segments: list[dict], max_span: float = 6.0) -> tuple[float, float] | None:
    """film time span of expected[i:i+n] (whisper's words of the cut, no times): from the start of the nearest word
    before it that the plan text shares to the start of the nearest shared word after it; None when unsure"""
    if len(times) != len(plan_toks):
        return None
    pairs = [(a + k, b + k) for a, b, size in difflib.SequenceMatcher(None, expected, plan_toks, autojunk=False).get_matching_blocks()
             for k in range(size)]
    before = [p for e, p in pairs if e < i]
    after = [p for e, p in pairs if e >= i + n]
    if not before or not after:
        return None
    # the nearest shared word may start in what the cut took out (a piece's edge moved past it): the next one out is taken
    # (2026-11-14 long, 640 s: "no place on the timeline" for a gap whose neighbour sat 0.1 s outside its piece)
    t0 = next((t for p in reversed(before[-NEAR:]) if (t := film_time(segments, times[p][0])) is not None), None)
    t1 = next((t for p in after[:NEAR] if (t := film_time(segments, times[p][0])) is not None), None)
    if t0 is None or t1 is None or not 0 < t1 - t0 <= max_span:
        return None
    return t0, t1 + 0.3


def _whisper_window(media: str, t0: float, d: float, backend: str | None = None) -> tuple[list[str], str] | None:
    """whisper's words of media over [t0, t0+d] alone and the build that heard them; None when it could not run"""
    with tempfile.TemporaryDirectory() as tmp:
        clip = os.path.join(tmp, "w.wav")
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{d:.3f}", "-i", media, "-vn", "-ac", "1",
                            "-ar", "16000", clip], check=True, timeout=300)
            return _whisper(clip, timeout=600, backend=backend)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
            print(f"words_check: no short-window whisper of {media} at {t0:.2f} s: {e}", file=sys.stderr)
            return None


NEAR = 4  # shared words each side of a gap that may place it on the timeline
LEADS = (1.0, 2.5, 1.5)  # s of film before the gap in each short window; whisper drops a weak word in one window and hears it in the next


def reheard(gone: list[str], around: list[str], rough: str, final: str, t0: float, t1: float,
            backend: str | None = None) -> str | None:
    """the last word on a flag: whisper the same short window of the cut and of the film. The words around the gap
    (around) must be heard in the film's window, so the window sits on the right place; then the same words in both,
    or the missing words heard in the film = whisper misheard the whole film (2026-11-08 long: "to jest to co się
    dzieje" at 443 s was not in the cut's own window either; the outro read the same word for word in both).
    Whole long 2026-11-14 (1078 s, 12 flags): whisper over the whole film dropped 57 words; the film's short window
    heard as many of them as the cut's in 10 places ("haczyk co ja lubię..." 27 of 28 against 26 of 28: one window is
    never word for word the other), and lost one filler in two ("no" at 230 s, "mam" at 640 s) that a window starting
    1.5 s earlier heard; with the music 5 dB lower "mam" stayed lost, without any music "no" was lost. So a word counts
    as heard when any of the film's windows (LEADS) has it, and the film must hear as many of the missing words as the
    cut's own window does (whisper rewords a long gap: "co ja lubię" / "który lubię"); the words the film's windows do
    not have are named for Kamil's ear (ADR-0021).
    All windows come from one whisper build: a GPU run that falls back to the CPU midway starts the check again on the CPU
    (ADR-0032: one comparison never mixes the builds).
    Returns which evidence held, for the WARN line; None = no proof."""
    ra = _whisper_window(rough, max(t0 - LEADS[0], 0.0), t1 - t0 + LEADS[0] + 1.0, backend)
    if ra is None or not around: return None
    a, used = ra
    heard: set[str] = set(); placed = False
    for lead in LEADS:
        rb = _whisper_window(final, max(t0 - lead, 0.0), t1 - t0 + lead + 1.0, backend or used)
        if rb is None: return None
        b, used_b = rb
        if used_b != used:
            print(f"words_check: short windows heard by the {used} and the {used_b} build; again on the CPU", file=sys.stderr)
            return reheard(gone, around, rough, final, t0, t1, "cpu") if backend != "cpu" else None
        placed = placed or all(w in b for w in around)
        heard |= set(b)
        if placed and all(w in heard for w in gone): return "heard in the film's short window"
        if lead == LEADS[0] and a == b: return "missing in both short windows of the cut and the film: listen" if placed else None
    in_cut, in_film = sum(w in a for w in gone), sum(w in heard for w in gone)
    # a long gap: one word in ten may be misheard, not lost ("z AI" read "za jaj" in every window of the film at 569 s, the
    # 28-word gap of the 2026-11-14 long: 26 in the film's windows against 27 in the cut's); under ten words: none
    # the cut's window hears none of them and reads differently from the film's: nothing to hold the film to (review
    # 2026-11-15: "0 of 1 against 0" passed as proof)
    if not placed or not in_cut or in_film < in_cut - len(gone) // 10: return None
    weak = [w for w in gone if w not in heard]
    return f"the film's short windows hear {in_film} of the {len(gone)} words, the cut's own {in_cut}; not in the film's: {' '.join(weak)}: listen"


def confirm_audible(bad: list[str], expected: list[str], heard: list[str], loc: dict, args_json: Path,
                    rough: str = "", final: str = "") -> tuple[list[str], list[str]]:
    """sound mode: a word whisper heard in the cut but not in the film is kept when the voice there is MASK_DB over the
    music and sfx (2026-11-08 s02 "no" 28 dB over the bed, s04 English words 25 dB: mishearings, not losses).
    Problems that stay: no place on the timeline, no stems, or a bed within MASK_DB of the voice."""
    st = stems(args_json)
    if st is None:
        return bad, []
    still, kept, reheard_n = [], [], 0
    for i, gone, _ in missing(expected, heard):
        line = next((x for x in bad if x.startswith(f"missing: {context(expected, i, len(gone))} ")), None)
        if line is None:
            continue
        span = (locate(expected, i, len(gone), loc["toks"], loc["times"], loc["segments"])
                or locate(expected, i, len(gone), loc["toks"], loc["times"], loc["segments"], max_span=30.0))
        snr = voice_over_bed(*st, *span) if span else None
        if span is None:
            still.append(line + " (no place on the timeline to measure)")
        elif snr is not None and snr >= MASK_DB:
            kept.append(f"{line} (whisper did not hear it; voice {snr:.1f} dB over the music at {span[0]:.2f} s)")
        elif snr is not None and rough and final and reheard_n >= REHEAR_MAX:
            still.append(line + f" (music within {snr:.1f} dB at {span[0]:.2f} s; not re-heard: over {REHEAR_MAX} flags)")
        elif snr is not None and rough and final:
            reheard_n += 1  # counts every attempt, a heard one too: the budget is whisper time
            why = reheard(gone, expected[max(0, i - 2):i] + expected[i + len(gone):i + len(gone) + 2], rough, final, *span)
            if why:
                kept.append(f"{line} ({why} at {span[0]:.2f} s; music within {snr:.1f} dB)")
            else:
                still.append(line + f" (music within {snr:.1f} dB of the voice at {span[0]:.2f} s)")
        else:
            still.append(line + (f" (music within {snr:.1f} dB of the voice at {span[0]:.2f} s)" if snr is not None
                                 else f" (no speech to measure at {span[0]:.2f} s)"))
    return still, kept


def plan_times(edl_txt: Path) -> dict | None:
    """plan tokens, their source times and the EDL pieces next to edl_<n>.txt; None when a file is missing"""
    edl_json = edl_txt.with_suffix(".json")
    plan_p = edl_json.with_name(edl_json.name.replace("edl_", "plan_", 1))
    # not edl_<n>: no plan of its own (the EDL itself would be read as the plan: KeyError 'words', found 2026-12-09)
    if not (edl_json.name.startswith("edl_") and edl_txt.exists() and edl_json.exists() and plan_p.exists()):
        return None
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    words = json.loads((plan_p.parent / plan["words"]).read_text(encoding="utf-8"))["transcription"]
    return {"toks": norm(edl_txt.read_text(encoding="utf-8")), "times": token_times(plan, words),
            "segments": json.loads(edl_json.read_text(encoding="utf-8"))["segments"]}


def preflight(edl_txt: Path) -> int:
    """read the plan the way cut and sound do when they confirm a flag (plan_times), so a plan they cannot read fails
    before the render, not after it: 1 when a file is missing or the plan's tokens do not line up with edl_<n>.txt"""
    loc = plan_times(edl_txt)
    if loc is None:
        print(f"words plan: FAIL no plan, EDL or words next to {edl_txt}"); return 1
    if len(loc["times"]) != len(loc["toks"]):
        print(f"words plan: FAIL {len(loc['toks'])} tokens in {edl_txt}, {len(loc['times'])} timed from the plan"); return 1
    print(f"words plan: {len(loc['toks'])} tokens timed, {len(loc['segments'])} pieces OK"); return 0


def masked(voice: np.ndarray, bed: np.ndarray, loc: dict) -> tuple[list[tuple[float, float]], int]:
    """the said words whose voice is under MASK_DB over the bed, as (margin dB, film time), worst first; and how many said
    words were measured"""
    lows = []
    for t0, t1 in loc["times"]:
        a, b = film_time(loc["segments"], t0), film_time(loc["segments"], t1)
        if a is None or b is None:
            continue  # a word the cut left out
        m = voice_over_bed(voice, bed, a, max(b, a + 0.3))
        if m is not None:
            lows.append((m, a))
    return sorted(x for x in lows if x[0] < MASK_DB), len(lows)


def no_bed(args_json: Path) -> bool:
    """assemble's audio graph is the voice alone: one input and no amix (MUSIC_CHECK=off, run_v4 drops music and sfx from
    the EDL; 2026-12-16: a dry run failed on it as 'unknown mix'). Any other shape is not this"""
    try:
        cmd = json.loads(args_json.read_text(encoding="utf-8"))["audio"]
        graph = cmd[cmd.index("-filter_complex") + 1]
    except (OSError, ValueError, KeyError, IndexError):
        return False
    return cmd.count("-i") == 1 and "amix" not in graph


def mix(args_json: Path, edl_txt: Path) -> int:
    """dip preflight (2026-12-07: a dry run went on for 40 min with the voice 9.5 dB over the bed at 110.6 s, heard only by
    the words check after the render): every said word's voice >= MASK_DB over the bed, from assemble's own audio graph,
    before the picture is made. The 2026-12-06 long that passed: 5187 words, the lowest 10.3 dB. Exit 1 names the words"""
    loc = plan_times(edl_txt)
    if loc is None:
        print(f"words mix: no plan next to {edl_txt}, not measured"); return 0  # a panel preview: the full checks still run
    if no_bed(args_json):
        print("words mix: the voice alone (no music, no sfx), nothing under it to mask a word OK"); return 0
    st = stems(args_json)
    if st is None:
        print(f"words mix: FAIL could not render the stems of {args_json}"); return 1
    bad, n = masked(*st, loc)
    if bad:
        print(f"words mix: FAIL {len(bad)} of {n} said words under {MASK_DB:.0f} dB over the bed (music dip too shallow), "
              f"worst {[(round(m, 1), round(t, 2)) for m, t in bad[:8]]} (dB, s)"); return 1
    print(f"words mix: {n} said words >= {MASK_DB:.0f} dB over the bed OK"); return 0


def main(argv: list[str]) -> int:
    out = None
    edl = None
    if "--json" in argv: i = argv.index("--json"); out = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    if "--edl" in argv: i = argv.index("--edl"); edl = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    if len(argv) == 2 and argv[0] == "plan":  # run_v4 before assemble: the code the checks run after the render, on this
        return preflight(Path(argv[1]))       # film's plan, in a second (2026-11-10: a 3-field keep crashed it after 50 min)
    if len(argv) == 3 and argv[0] == "mix":  # assemble.py before the picture: the dip preflight
        return mix(Path(argv[1]), Path(argv[2]))
    if len(argv) != 3 or argv[0] not in ("cut", "sound"):
        print("usage: words_check.py cut <edl.txt> <rough.mkv> | mix <assemble.audio.args.json> <edl.txt> | sound <rough.mkv> <final.mp4> [--edl edl_<n>.txt] [--json out.json]",
              file=sys.stderr); return 2
    mode, a, b = argv
    expected = norm(Path(a).read_text(encoding="utf-8")) if mode == "cut" else transcribe(a)
    heard = transcribe(b)
    if mode == "sound" and USED.get(a) != USED.get(b):  # a GPU run fell back: both sides from the CPU build, never one of each
        print(f"words_check: {a} heard by the {USED.get(a)} build, {b} by the {USED.get(b)} build; both again on the CPU", file=sys.stderr)
        expected, heard = transcribe(a, backend="cpu"), transcribe(b, backend="cpu")
    bad, warn = judge(mode, expected, heard)
    if mode == "cut" and bad:  # confirm against the sound: the plan says which source words are kept
        loc = plan_times(Path(a))
        if loc:
            bad, kept = confirm_kept(bad, expected, loc["times"], loc["segments"], b)
            warn += kept
    if mode == "sound" and bad:  # confirm against the mix: run_v4 runs in the work dir next to edl_<n>.txt
        loc = plan_times(Path(edl or f"edl_{Path(a).parent.name}.txt"))
        if loc:
            bad, kept = confirm_audible(bad, expected, heard, loc, Path(b).parent / "assemble.audio.args.json", a, b)
            warn += kept
    if out: Path(out).write_text(json.dumps({"mode": mode, "expected": len(expected), "heard": len(heard), "problems": bad, "warnings": warn}, ensure_ascii=False, indent=1), encoding="utf-8")
    for x in bad: print(x)
    for x in warn: print("WARN", x)
    print(f"words {mode}: expected {len(expected)}, heard {len(heard)}, {len(bad)} problems, {len(warn)} warnings" + ("" if bad else " OK"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
