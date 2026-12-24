#!/usr/bin/env python3
"""music_check.py <assemble.audio.args.json> [--long] — the music is heard: under the voice, not under the floor.

Kamil 2026-11-14 on the fragment test: "muzyka tech chyba w tle nie gra". Measured on the fragment's own audio graph
(words_check.stems: the voice and the bed rendered apart): with music_duck threshold 0.004 / ratio 8 the bed sat at
-64 dBFS under speech, 48 dB under the voice (median); only the pauses (5 % of the film) had it at -32 dBFS. Nothing
judged that: words_check only asks the voice to stay >= 10 dB over the bed.

Gate: the median of voice minus bed over the 0.3 s windows with speech lies in [MIN_DB, MAX_DB]. Below MIN_DB the music
fights the words; above MAX_DB it is not heard. Same fragment, threshold 0.04 / ratio 2.5 / music_db -9: 22.7 dB, 5th
percentile 11.5 dB, 3.7 % of speech windows under 10 dB. Exit 1 = out of the range (named), 2 = could not measure.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

import limits  # style/limits.json: this channel's values, or yours
import words_check

MIN_DB, MAX_DB = limits.get("music", "under_voice_db", "long")  # voice over the bed while he speaks (median); dialogue mixes keep the bed roughly 15-25 dB under
# shorts (Kamil 2026-12-24: "zeby muzyka byla ciszej jako zasada na stale bo za glosno muzyke dajemy w shortach"): shorts made at
# music_db -12 sat 19-21 dB under the voice; 6 dB less = 25-27 dB. Not past 31: 48 dB was "chyba nie gra" (2026-11-14). The long
# keeps MIN_DB-MAX_DB.
SHORT_MIN_DB, SHORT_MAX_DB = limits.get("music", "under_voice_db", "short")
SPEECH_DB = -35.0            # a 0.3 s voice window louder than this holds speech (words_check.voice_over_bed uses the same)


def measure(voice: np.ndarray, bed: np.ndarray, sr: int) -> dict:
    """median voice-minus-bed under speech, the bed's median level under speech and in pauses (dBFS)"""
    w = int(0.3 * sr)
    vd = np.array([words_check._db(voice[s:s + w]) for s in range(0, len(voice) - w, w)])
    bd = np.array([words_check._db(bed[s:s + w]) for s in range(0, len(voice) - w, w)])
    sp, pa = vd > SPEECH_DB, vd < -50
    if not sp.any(): return {}
    out = {"over": float(np.median(vd[sp] - bd[sp])), "bed_speech": float(np.median(bd[sp])), "speech_windows": int(sp.sum())}
    if pa.any(): out["bed_pause"] = float(np.median(bd[pa]))
    return out


JOIN_STEP_DB = 4.0  # the bed's level under the voice may differ this much across a change of part
JOIN_NEAR_S, JOIN_SPAN_S = 5.0, 35.0  # compared: the 30 s before and after the join, its crossfade left out


def join_steps(voice: np.ndarray, bed: np.ndarray, sr: int, joins: list[float]) -> list[str]:
    """Kamil 2026-12-14 (9:20 of the long): "jak muzyke zmieniasz to musi byc bramka co pilnuje poziomu glosnosci muzyki w tle
    ... wlaczyla inna muzyka i byla podglosniona na poczatku". For each second the bed changes part (music.joins.json,
    ace_bed.py): the bed's median level under speech before and after it; a step over JOIN_STEP_DB is named"""
    w = int(0.3 * sr); out = []
    vd = np.array([words_check._db(voice[s:s + w]) for s in range(0, len(voice) - w, w)])
    bd = np.array([words_check._db(bed[s:s + w]) for s in range(0, len(voice) - w, w)])
    for t in joins:
        lev = []
        for a, b in ((t - JOIN_SPAN_S, t - JOIN_NEAR_S), (t + JOIN_NEAR_S, t + JOIN_SPAN_S)):
            i, j = max(0, int(a / 0.3)), max(0, int(b / 0.3))
            m = vd[i:j] > SPEECH_DB
            lev.append(float(np.median(bd[i:j][m])) if m.sum() >= 10 else None)
        if None in lev: continue  # the film ends, or nobody speaks there: nothing to compare
        if abs(lev[1] - lev[0]) > JOIN_STEP_DB:
            out.append(f"the music {'jumps up' if lev[1] > lev[0] else 'drops'} {abs(lev[1] - lev[0]):.1f} dB where the bed changes at "
                       f"{int(t // 60)}:{t % 60:04.1f} ({lev[0]:.1f} -> {lev[1]:.1f} dBFS under the voice, at most {JOIN_STEP_DB:g} dB)")
    return out


LEVEL_BLOCK_S = 30.0  # the film in blocks this long; each block's bed under the voice is compared with the film's
LEVEL_BAND_DB = limits.get("music", "block_off_db")  # a block's median may sit this far from the median of all blocks (1.5 x JOIN_STEP_DB: a part change)
GAP_DB, GAP_MAX = 20.0, 0.10  # a speech window with the bed this far under the film's level has no music; at most this share


def windows_db(voice: np.ndarray, bed: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """voice and bed level (dBFS) of each 0.3 s window, as measure() reads them"""
    w = int(0.3 * sr)
    return (np.array([words_check._db(voice[s:s + w]) for s in range(0, len(voice) - w, w)]),
            np.array([words_check._db(bed[s:s + w]) for s in range(0, len(voice) - w, w)]))


def level_steps(vd: np.ndarray, bd: np.ndarray, win_s: float = 0.3) -> list[str]:
    """one music level under the voice over the whole long (K136, Kamil 2026-12-07 on the long of 2026-12-06: "nie slysze
    muzyki wcale ... staly poziom glosnosci muzyki", NOTES_LOG 182): the film median of voice minus
    bed says nothing of a bed that is gone for minutes and loud for others. Per LEVEL_BLOCK_S block with speech: its median
    bed level under speech within LEVEL_BAND_DB of the median of the blocks, and at most GAP_MAX of its speech windows with
    the bed GAP_DB under that level (the music gone under him)"""
    n = round(LEVEL_BLOCK_S / win_s)
    sp = vd > SPEECH_DB
    blocks = [(i, bd[i:i + n][sp[i:i + n]]) for i in range(0, len(vd), n)]
    blocks = [(i, x) for i, x in blocks if len(x) >= n // 5]
    if len(blocks) < 2: return []
    ref = float(np.median([np.median(x) for _, x in blocks]))
    off, gone = [], []
    for i, x in blocks:
        at = f"{int(i * win_s // 60)}:{i * win_s % 60:02.0f}"
        if abs(float(np.median(x)) - ref) > LEVEL_BAND_DB: off.append(f"{at} {float(np.median(x)):.0f}")
        if float(np.mean(x < ref - GAP_DB)) > GAP_MAX: gone.append(f"{at} {float(np.mean(x < ref - GAP_DB)):.0%}")
    out = []
    if off:
        out.append(f"the music under the voice leaves its level ({ref:.1f} dBFS, +-{LEVEL_BAND_DB:g} dB) in {len(off)} of "
                   f"{len(blocks)} blocks of {LEVEL_BLOCK_S:g} s: {', '.join(off[:8])} (one bed level: no dips, parts at one loudness)")
    if gone:
        out.append(f"the music is gone under his words (> {GAP_DB:g} dB under its level) for over {GAP_MAX:.0%} of the speech in "
                   f"{len(gone)} blocks: {', '.join(gone[:8])} (a bed with gaps: another part or seed)")
    return out


def judge(m: dict, lo: float = MIN_DB, hi: float = MAX_DB) -> str:
    """"" when the music sits in the range (lo-hi dB under the voice), else why"""
    if not m: return "no speech measured"
    if m["over"] > hi: return f"music not heard: the voice is {m['over']:.1f} dB over it (max {hi:g}); raise music_db or ease music_duck"
    if m["over"] < lo: return f"music too loud: the voice is only {m['over']:.1f} dB over it (min {lo:g}); lower music_db or duck deeper"
    return ""


def joins_file(args_json: Path) -> Path | None:
    """music/ace_bed.py writes <bed>.joins.json beside the bed; the bed is an input of assemble's audio graph. Until
    2026-12-24 the list was looked for in the render folder, where it never is, and the check was skipped without a word"""
    cmd = json.loads(args_json.read_text(encoding="utf-8"))["audio"]
    beds = [Path(cmd[i + 1]) for i, x in enumerate(cmd[:-1]) if x == "-i"]
    return next((j for bed in beds if (j := bed.with_suffix(".joins.json")).is_file()), None)


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 2) or argv[1:] not in ([], ["--long"]): print(__doc__, file=sys.stderr); return 2
    st = words_check.stems(Path(argv[0]))
    if st is None: print(f"music_check: FAILED to measure (no stems from {argv[0]})"); return 2
    m = measure(*st, words_check.SR)
    long = "--long" in argv[1:] or Path(argv[0]).parent.name == "long"
    why = judge(m) if long else judge(m, SHORT_MIN_DB, SHORT_MAX_DB)
    if long:  # run_v4's render dir of the long; a short's bed may breathe
        why = "; ".join(x for x in (why, *level_steps(*windows_db(*st, words_check.SR))) if x)
    jf = joins_file(Path(argv[0]))
    if jf is None:
        print("music_check: no list of joins beside the bed (one piece, or not made by music/ace_bed.py): the level across joins is not checked")
    else:
        try: joins = [float(t) for t in json.loads(jf.read_text())["joins"]]
        except (ValueError, KeyError, TypeError) as e:
            print(f"music_check: FAILED to measure ({jf}: {e})"); return 2
        steps = join_steps(*st, words_check.SR, joins)
        m["joins"] = len(joins)
        why = "; ".join(x for x in (why, *steps) if x)
    shown = ", ".join(f"{k} {v:.1f}" if isinstance(v, float) else f"{k} {v}" for k, v in m.items())
    print(f"music_check: {shown}: {'FAIL ' + why if why else 'OK'}")
    return 1 if why else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
