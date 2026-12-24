"""Cut edges: where a kept range may start/end so a cut never opens on dead air or chops a sound in half.

One place for the edge rules of plan key "edge_fix" (build_edl.py) and the critic checks C12/C13 (critic.py).
  "edge_fix": true                       -> a computed edge inside a silence > 0.4 s moves to that silence's boundary,
                                            explicit plan t0/t1 are final (never re-snapped)
  "edge_fix": {"dips": true, ...}        -> also: a computed edge in loud speech moves to the nearest energy dip
     keys: wav (16-bit PCM of the recording; default: the words file with .cw.json -> .wav), loud_db (-32),
           dip_db (-35), win (0.25 s)
Energy = 10 ms RMS frames in dBFS; the level "at" a time is the loudest of the 3 frames around it (as heard at a cut).
"""
import array
import math
import re
import sys
import wave
from pathlib import Path

LONG_SIL = 0.4        # silences shorter than this are breaths between words, not dead air
IN_PAD, OUT_PAD = 0.08, 0.12  # same margins as build_edl's own snap rules: just before the sound, just after it
DEAD_AIR = 0.6        # C12: more than this of silence right at a cut edge is heard as a gap
LOUD_DB, DIP_DB, WIN = -32.0, -35.0, 0.25
FRAME = 0.01
VALLEY_TOL = 4.0  # dB: in running speech a cut is at the dip when it is within this of the quietest frame in reach
INTO_WORD = 0.2  # s: how far inside the kept word (by its transcript time) a cut may move to reach a quiet frame
HEARD_DB = -45.0  # dBFS: quieter than this is not heard at a cut, whatever the room
QUIET_ABOVE_FLOOR = 8.0  # dB over the local noise floor: a cut there is heard as silence (no letter, no click)


BAD_WAV = (ValueError, wave.Error, EOFError, OSError)  # what Energy() raises for a file it cannot use


def options(plan):
    """plan["edge_fix"] -> dict of settings, or None when the key is off (absent, null, false). Bad values stop with a named error."""
    v = plan.get("edge_fix")
    if v is None or v is False: return None
    if v is True: v = {}
    if not isinstance(v, dict): sys.exit(f"edge_fix: expected true or an object, got {v!r}")
    if not isinstance(v.get("dips", False), bool): sys.exit(f"edge_fix.dips: expected true or false, got {v['dips']!r}")
    o = {"dips": v.get("dips", False), "wav": v.get("wav"), "loud_db": v.get("loud_db", LOUD_DB),
         "dip_db": v.get("dip_db", DIP_DB), "win": v.get("win", WIN)}
    for k in ("loud_db", "dip_db", "win"):
        if isinstance(o[k], bool) or not isinstance(o[k], (int, float)) or not math.isfinite(o[k]):
            sys.exit(f"edge_fix.{k}: expected a number, got {o[k]!r}")
    if not 0 < o["win"] <= 1: sys.exit(f"edge_fix.win: expected 0 < win <= 1 s, got {o['win']!r}")
    return o


def wav_path(plan, opts=None):
    """The recording's audio: edge_fix.wav, else <words stem>.wav next to the words file; None when missing."""
    p = (opts or {}).get("wav") or str(plan.get("words", "")).replace(".cw.json", ".wav")
    return p if p.endswith(".wav") and Path(p).is_file() else None


class Energy:
    """10 ms RMS frames of a 16-bit PCM wav, read lazily around the times asked for (never the whole file)."""

    def __init__(self, path):
        """ValueError / wave.Error / EOFError when the file is not a readable 16-bit PCM wav."""
        self.path = path
        with wave.open(path) as w:
            if w.getsampwidth() != 2: raise ValueError(f"{path} must be 16-bit PCM")
            self.sr, self.ch, self.n = w.getframerate(), w.getnchannels(), w.getnframes()
        if Path(path).stat().st_size < 44 + self.n * self.ch * 2:  # cut short (interrupted conversion): the missing end is no silence
            raise ValueError(f"{path} is shorter than its header says")
        self.hop = max(1, round(self.sr * FRAME)); self.cache = {}

    def frame_db(self, i):
        """dBFS of 10 ms frame i (frame i covers i*10 ms .. (i+1)*10 ms); outside the file = silence."""
        if i in self.cache: return self.cache[i]
        if i < 0 or i * self.hop >= self.n: return -120.0
        with wave.open(self.path) as w:  # a few hundred frames per film, each read once (cache)
            w.setpos(i * self.hop)
            a = array.array("h", w.readframes(self.hop))
        if sys.byteorder == "big": a.byteswap()
        db = 20 * math.log10(math.sqrt(sum(x * x for x in a) / max(1, len(a))) / 32768 + 1e-9)
        self.cache[i] = db
        return db

    def at(self, t):
        """Level heard at a cut at time t: the loudest of the frames just before, at and just after it."""
        i = int(t / FRAME)
        return max(self.frame_db(j) for j in (i - 1, i, i + 1))

    def floor(self, t, span=1.5):
        """the room's noise floor near t: the 10th percentile of 10 ms frames within +-span s (a mic that sits at -51 dB
        between words makes a -38 dB vowel tail audible, Kamil 2026-12-14 at 14:03 "rynek prac-")"""
        fr = sorted(self.frame_db(j) for j in range(int((t - span) / FRAME), int((t + span) / FRAME)))
        return fr[len(fr) // 10] if fr else -120.0

    def quiet_db(self, t, dip_db=DIP_DB):
        """the level under which a cut at t is silent: QUIET_ABOVE_FLOOR over the local floor, never above dip_db and never
        under HEARD_DB (in a -80 dB room a -55 dB frame is still not heard)"""
        return max(HEARD_DB, min(dip_db, self.floor(t) + QUIET_ABOVE_FLOOR))

    def valley(self, lo, hi):
        """(time, dB) of the quietest frame in [lo, hi]; None when the span holds no frame centre."""
        best = None
        for j in range(int(lo / FRAME), int(hi / FRAME) + 1):
            c = (j + 0.5) * FRAME
            if lo <= c <= hi and (best is None or self.at(c) < best[1]): best = (c, self.at(c))
        return best

    def dip(self, t, lo, hi, dip_db):
        """Nearest time in [lo, hi] to t whose level is <= dip_db (frame centre), or None."""
        best = None
        for j in range(int(lo / FRAME), int(hi / FRAME) + 1):
            c = (j + 0.5) * FRAME
            if lo <= c <= hi and self.at(c) <= dip_db and (best is None or abs(c - t) < abs(best - t)): best = c
        return best


def reach(words, t, is_in):
    """[lo, hi] a cut at t may move in without playing a dropped word or eating the kept one: from the end of the word
    before to INTO_WORD inside the kept word (a take's start), mirrored for its end. words = [(start, end, ...)]; the same
    bounds build_edl snaps in."""
    if is_in:
        a = min(range(len(words)), key=lambda i: abs(words[i][0] - t))  # the kept word: the one starting nearest the cut
        lo = words[a - 1][1] - 0.06 if a > 0 else 0.0
        return min(lo, t), max(words[a][0] + INTO_WORD, t)
    b = min(range(len(words)), key=lambda i: abs(words[i][1] - t))  # the last kept word: the one ending nearest the cut
    hi = words[b + 1][0] + 0.06 if b + 1 < len(words) else t + WIN
    return min(words[b][1] - INTO_WORD, t), max(hi, t)


def inside(t, sil):
    """The silence (ss, se) longer than LONG_SIL that strictly contains t, or None."""
    for ss, se in sil:
        if se - ss > LONG_SIL and ss < t < se: return ss, se
    return None


def trim_dead_air(t0, t1, sil, fix0=True, fix1=True):
    """A start inside a long silence moves to just before the sound after it; an end, to just after the sound before it.
    Only when at least 0.3 s of the range is left; fix0/fix1 False = that edge is the editor's own value, left alone."""
    s = inside(t0, sil) if fix0 else None
    if s and s[1] - IN_PAD < t1 - 0.3: t0 = max(t0, s[1] - IN_PAD)
    s = inside(t1, sil) if fix1 else None
    if s and s[0] + OUT_PAD > t0 + 0.3: t1 = min(t1, s[0] + OUT_PAD)
    return t0, t1


def snap_loud(t, lo, hi, energy, opts):
    """t in sound (louder than energy.quiet_db: the local floor + QUIET_ABOVE_FLOOR, at most dip_db) -> the nearest quiet
    frame within +-win, never outside [lo, hi]; else t unchanged. Relative to the floor since 2026-12-14: the absolute
    -32/-35 dB let a cut at 14:03 chop the "-y" of "pracy" (-38 dB over a -51 dB room) and start 16:42 in "jeżeli" """
    q = energy.quiet_db(t, opts["dip_db"])
    if energy.at(t) <= q: return t
    lo, hi = max(lo, t - opts["win"]), min(hi, t + opts["win"])
    d = energy.dip(t, lo, hi, q)
    if d is not None: return d
    # running speech, no silent frame between the two words (shorts S04 "też błędy", S05 "ale około"): the quietest frame
    # between them, when it is clearly quieter than where the cut stands; assemble's 12 ms fade does the rest
    v = energy.valley(lo, hi)
    return v[0] if v and v[1] <= energy.at(t) - VALLEY_TOL else t


def mmss(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


def findings(segments, sil, energy=None, loud_db=LOUD_DB, words=None):
    """Cut edges of an EDL that sound wrong, as (code, msg, output time): C12 dead air > DEAD_AIR at an edge, C13 a cut in loud sound.
    An edge where the next segment continues the same source (gap < 20 ms) is no cut and is not checked.
    With words ([(start, end, ...)] of the recording) a loud edge is judged by what was in reach (reach()): a silent frame
    there, or a clearly quieter one, = C13; running speech with the cut at its dip = C14, a note (nothing better exists)."""
    out = []; acc = 0.0
    for k, s in enumerate(segments):
        d = s["out"] - s["in"]
        cut_in = k == 0 or abs(s["in"] - segments[k - 1]["out"]) > 0.02
        cut_out = k + 1 == len(segments) or abs(segments[k + 1]["in"] - s["out"]) > 0.02
        for is_in, cut, t, at in ((True, cut_in, s["in"], acc), (False, cut_out, s["out"], acc + d)):
            if not cut: continue
            for ss, se in sil:
                dead = (se - t) if is_in else (t - ss)
                if ss <= t <= se and dead > DEAD_AIR:
                    out.append(("C12", f"{mmss(at)} {'początek' if is_in else 'koniec'} ujęcia: {dead:.1f} s ciszy przy cięciu (źródło {t:.2f}s)", at))
                    break
            if energy is not None and (db := energy.at(t)) > min(loud_db, energy.quiet_db(t)):
                side = "początek" if is_in else "koniec"
                if words:
                    lo, hi = reach(words, t, is_in)
                    q = energy.dip(t, lo, hi, energy.quiet_db(t)); v = energy.valley(lo, hi)
                    if q is None and (v is None or db <= v[1] + VALLEY_TOL):
                        out.append(("C14", f"{mmss(at)} cięcie w ciągłej mowie, w najcichszym miejscu między słowami ({db:.0f} dB, {side} ujęcia, źródło {t:.2f}s)", at))
                        continue
                    near = q if q is not None else v[0]
                    what = "cisza" if q is not None else "cichsze miejsce"
                    out.append(("C13", f"{mmss(at)} cięcie w mowie ({db:.0f} dB, szum {energy.floor(t):.0f} dB, {side} ujęcia, źródło {t:.2f}s; {what} o {near - t:+.2f} s)", at))
                    continue
                out.append(("C13", f"{mmss(at)} cięcie w mowie ({db:.0f} dB, szum {energy.floor(t):.0f} dB, {side} ujęcia, źródło {t:.2f}s)", at))
        acc += d
    return out


FAIL_CODES = ("C13", "C15")
BROKEN_GAP = 0.35   # s of silence inside one transcript word: nobody holds a word that long, the word was started twice
BROKEN_SIDE = 0.15  # s of the word kept on each side of that silence


def word_room(text):
    """s a word may take before it holds more than itself: ~85 ms a letter said slowly, 0.25 s of whisper's slack, 0.6 s of a
    pause it may carry (measured 2026-12-14 on the koszt AI long: 3064 words, the two false starts 2.06 and 2.10 s)"""
    return 0.085 * len(text.strip()) + 0.25 + 0.6


def _tok(text):
    return re.findall(r"[a-ząćęłńóśźż0-9%]+", text.lower())


def _same(x, y):
    return x == y or (min(len(x), len(y)) >= 4 and x[:4] == y[:4])


def two_goes(before, go1, go2):
    """what the two halves of a stretched word hold, heard each alone: None = clean speech (whisper's word edge slipped over
    a pause: the first half is the words before it), else why it is a false start. before = the plan's words just before
    the word; go1 / go2 = whisper of each half alone, None = it could not be heard"""
    if go1 is None or go2 is None: return "nie dało się odsłuchać"
    odd = [x for x in go1 if not any(_same(x, y) for y in before)]
    if odd: return f"pierwszy kawałek brzmi „{' '.join(go1)}”, tego nie ma w słowach przed nim (urwane podejście)"
    for i in range(len(go2) - 1):
        for j in range(len(before) - 1):
            if _same(go2[i], before[j]) and _same(go2[i + 1], before[j + 1]):
                return f"drugi kawałek zaczyna od nowa słowa sprzed niego: „{' '.join(go2[:6])}” (powtórzenie)"
    return None


def broken_words(segments, sil, words, hear=None):
    """C15: a kept transcript word said in two goes. Whisper writes a false start into the word that follows ("Przy wyb...
    [1 s] Przy wyborze" = one word "wyborze" 174.50-176.56 s; "no ale AI zna ty... no ale AI zna tylko to, co" = one word
    "co" 2.1 s long: Kamil 2026-12-14 at 2:51 and 6:12 of the koszt AI long, NOTES_LOG 195), so the plan's words read clean
    and the cut keeps both goes. words = [(start, end, text)] of the recording. A candidate = a word longer than
    word_room() with BROKEN_GAP of silence inside and BROKEN_SIDE of it kept on both sides; whisper's word edges slip over
    pauses (7 of 9 candidates of that long were clean speech), so hear(t0, d) -> tokens | None hears each half alone and
    two_goes() decides. Without hear every candidate is named."""
    def kept(a, b):
        return sum(max(0.0, min(b, s["out"]) - max(a, s["in"])) for s in segments)

    def film(t):
        acc = 0.0
        for s in segments:
            if s["in"] <= t <= s["out"]: return acc + t - s["in"]
            if t < s["in"]: return acc
            acc += s["out"] - s["in"]
        return acc
    out = []
    for i, (f, t, text) in enumerate(words):
        if t - f < max(BROKEN_GAP + 2 * BROKEN_SIDE, word_room(text)): continue  # whisper's word edges slip ~0.2 s over a pause
        for ss, se in sil:
            if se <= f or ss >= t: continue
            a, b = max(ss, f), min(se, t)
            if b - a >= BROKEN_GAP and kept(f, a) >= BROKEN_SIDE and kept(b, t) >= BROKEN_SIDE:
                why = "nieodsłuchane"
                if hear is not None:
                    before = [x for w in words[max(0, i - 6):i] for x in _tok(w[2])]
                    why = two_goes(before, hear(f - 0.9, a - f + 1.0), hear(b - 0.15, t - b + 1.6))
                    if why is None: break
                msg = (f"{mmss(film(f))} słowo „{text.strip()}” powiedziane na dwa razy: mowa {f:.2f}-{a:.2f} s, cisza "
                       f"{b - a:.2f} s, mowa {b:.2f}-{t:.2f} s (źródło); {why}; w transkrypcie jedno słowo, w cięciu "
                       f"zostają oba podejścia: zacznij ujęcie od drugiego (keep \"t0\")")
                out.append(("C15", msg, film(f)))
                break
    return out


def hearer(src, cache_file):
    """hear(t0, d) over the recording with whisper, each window alone; answers kept in cache_file (the recording does not
    change between runs: keyed by its size and mtime)"""
    import json

    import words_check
    st = Path(src).stat(); key = f"{src}|{st.st_size}|{int(st.st_mtime)}"
    try: store = json.loads(Path(cache_file).read_text())
    except (OSError, ValueError): store = {}
    if store.get("src") != key: store = {"src": key, "heard": {}}

    def hear(t0, d):
        k = f"{t0:.2f}+{d:.2f}"
        if k not in store["heard"]:
            r = words_check._whisper_window(src, max(0.0, t0), d)
            if r is None: return None
            store["heard"][k] = r[0]
            Path(cache_file).write_text(json.dumps(store, ensure_ascii=False, indent=1))
        return store["heard"][k]
    return hear


def main(argv):
    """python3 edges.py <plan.json> <edl.json>: the cut edges of a built EDL; exit 1 on a cut in speech (C13) or a word kept
    in two goes (C15; "--words" first = only those), 2 = cannot
    measure (no wav / no silence file). The shorts loop's gate (run_short.sh); critic.py runs the same check for a long."""
    import json
    only_words = argv[:1] == ["--words"]  # the long's loop: its cut edges go through critic.py, the words kept twice here
    if only_words: argv = argv[1:]
    if len(argv) != 2:
        print(main.__doc__); return 2
    plan, edl = (json.loads(Path(a).read_text()) for a in argv)
    wav = wav_path(plan, options(plan) or {})
    if wav is None or not Path(str(plan.get("sil", ""))).is_file():
        print(f"edges: cannot measure (wav {wav!r}, sil {plan.get('sil')!r}): the recording's wav and silence file are needed", file=sys.stderr)
        return 2
    sv = [float(x) for x in re.findall(r"silence_(?:start|end): ([0-9.]+)", Path(plan["sil"]).read_text())]
    words = [(x["offsets"]["from"] / 1000, x["offsets"]["to"] / 1000) for x in json.loads(Path(plan["words"]).read_text())["transcription"]]
    try: energy = Energy(wav)
    except BAD_WAV as e:
        print(f"edges: cannot measure {wav}: {e} (16-bit PCM wav wanted)", file=sys.stderr)
        return 2
    found = findings(edl["segments"], list(zip(sv[::2], sv[1::2])), energy, words=words)
    sils = list(zip(sv[::2], sv[1::2]))
    found += broken_words(edl["segments"], sils, [(x["offsets"]["from"] / 1000, x["offsets"]["to"] / 1000, x["text"])
                                                  for x in json.loads(Path(plan["words"]).read_text())["transcription"]],
                          hearer(plan["src"], "broken_words.json") if Path(str(plan.get("src", ""))).is_file() else None)
    if only_words: found = [x for x in found if x[0] == "C15"]
    cuts = [msg for code, msg, _at in found if code in FAIL_CODES]
    for code, msg, _at in found: print(f"  {'FAIL' if code in FAIL_CODES else 'note'} {code} {msg}")
    print(f"edges: {len(edl['segments'])} segments, {len(cuts)} cut(s) in speech or word(s) kept in two goes")
    return 1 if cuts else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
