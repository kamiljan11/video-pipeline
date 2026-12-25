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
  covered   a "retake" whose twin is under SIM because the second take says it in other words:
            plan "retake_covered" {"w<a>-<b>": [{"quote": "<short quote of the cut take>",
            "kept": "w<x>-<y>"}]} maps each point to the kept words that say it again. A point passes when its quote is in
            the cut take, its kept range is all kept and holds the quote's content stems (COVER_STEMS); a synonym is
            declared in the point, "same": {"<quote word>": "<kept word>"} (the quote word in the quote, the kept word
            in its range: open to the reader passes, not guessed by the tool); a quote has >= MIN_QUOTE_STEMS content
            words, a kept range <= KEPT_PER_WORD words per quote word + KEPT_SLACK; every sentence of the cut take with
            >= MIN_CONTENT content words needs points quoting >= COVER_SENTENCE of its content stems. A twin >= SIM
            passes with no map.
Whisper results are cached in <work>/transcript_check.json by source file, size, mtime and window.
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import cuts

MIN_WORDS = 15  # a shorter cut is a false start or a slip: build_edl / words_check see those
SIM = 0.6  # whisper of the same speech twice agrees ~0.9; another sentence ~0.1-0.3
HEAR_MAX_S = 30.0  # the first 30 s of a cut are enough to tell what it is
SAMPLE_EVERY = 300.0
SAMPLE_S = 20.0
CACHE = "transcript_check.json"
# the only things a long may cut (Kamil 2026-12-06): his mistakes. The reason of a cut starts with one of these words
MISTAKES = ("retake", "false start", "slip")
# content Kamil himself asked to cut: "Kamil YYYY-MM-DD: his words" (cuts.py KINDS); dated, so the cut points at his message
KAMIL_CUT = re.compile(r"Kamil \d{4}-\d{2}-\d{2}")
TIMEOUT_CUT_S = 120  # ffmpeg cutting <= 30 s of audio
TIMEOUT_WHISPER_S = 600  # whisper of <= 30 s on the CPU build
EDGE_SLACK_S = 0.25  # an explicit t0 / t1 this far into a word skips speech (build_edl's own snaps stay inside ~0.1 s)
EDGE_MIN_WORDS = 3  # fewer words skipped = a false start; a whole phrase lost has more
EDGE_MORE_S = 3.0  # the second go may be said slower than the first: listen a little longer than what was skipped
MIN_HEARD = 8  # a window with this many words said must be heard too
EDGE_KEEP_S = 10.0  # kept audio next to a moved edge where its skipped content words must be said again

# retake_covered: a content word = >= 4 letters and not a filler; its stem = the first STEM letters (Polish inflection)
STEM = 5
MIN_CONTENT = 4  # a cut sentence with this many content words carries content: it needs a point
COVER_STEMS = 0.6  # share of a point's content stems that must be in its kept range (and in the cut take, and its sentence)
MIN_QUOTE_STEMS = 2  # a point quotes at least this many content words: one word proves nothing
COVER_SENTENCE = 0.5  # share of a cut sentence's content stems its points must quote: a sentence is mapped, not touched
KEPT_PER_WORD, KEPT_SLACK = 3, 15  # a kept range is at most 3 words per quote word + 15: it points at the phrase, not the take
FILLERS = frozenset([
    "sobie", "prostu", "właśnie", "generalnie", "powiedzmy", "kurwa", "kurde", "więc", "tutaj", "teraz", "jakby",
    "jeżeli", "jeśli", "które", "który", "która", "tego", "temu", "tych", "takie", "taki", "taka", "także", "można",
    "będzie", "jest", "żeby", "tylko", "bardzo", "naprawdę", "przykład", "wtedy", "potem", "jeszcze", "akurat",
    "ogólnie", "wiesz", "trochę", "dobra", "okej", "albo", "którego", "której", "którym",
])

# a moved edge may skip only these besides content said again next to it: talk fillers plus the shortest connectors.
# Never "nie" (not), a number or a name: those are content
EDGE_FILLERS = FILLERS | frozenset(["no", "i", "to", "a", "czyli"])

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


def best_twin(heard: list[str], kept: list[list[str]], step: int = 3) -> float:
    """the best match of HEARD inside any kept run (a window of the same length, every STEP words)"""
    n, best = len(heard), 0.0
    for run in kept:
        if len(run) <= n: best = max(best, sim(heard, run)); continue
        for i in range(0, len(run) - n + 1, step): best = max(best, sim(heard, run[i:i + n]))
    return best


def stems(text: str) -> set[str]:
    """content stems of a text: words of >= 4 letters that are not fillers, cut to STEM letters"""
    return {w[:STEM] for w in norm(text) if len(w) >= 4 and w not in FILLERS}


def sentences(W: list[dict], a: int, b: int) -> list[str]:
    """the transcript words a..b split into sentences at . ? ! …"""
    out, cur = [], []
    for i in range(a, b + 1):
        cur.append(W[i]["text"].strip())
        if re.search(r"[.?!…]$", cur[-1]): out.append(" ".join(cur)); cur = []
    if cur: out.append(" ".join(cur))
    return out


def covered(plan: dict, W: list[dict], a: int, b: int) -> list[str] | None:
    """problems of the "retake_covered" map of the cut run a..b; None = the run has no map"""
    pts = next((v for k, v in (plan.get("retake_covered") or {}).items()
                if (m := cuts.KEY.match(k)) and int(m.group(1)) <= a and b <= int(m.group(2) or m.group(1))), None)
    if pts is None: return None
    bad: list[str] = []
    if not isinstance(pts, list) or not pts: return [f"w{a}-{b}: \"retake_covered\" is a list of {{\"quote\", \"kept\"}} points"]
    keeps = [(int(k[0]), int(k[1])) for k in plan.get("keeps") or []]
    cut_stems = stems(" ".join(W[i]["text"] for i in range(a, b + 1)))
    quotes = []
    for p in pts:
        q, m = str(p.get("quote", "")), cuts.KEY.match(str(p.get("kept", "")))
        qs = stems(q)
        if len(qs) < MIN_QUOTE_STEMS or not m:
            bad.append(f"w{a}-{b} point {q!r}: a point needs a quote with >= {MIN_QUOTE_STEMS} content words and "
                       f"\"kept\": \"w<x>-<y>\""); continue
        x, y = int(m.group(1)), int(m.group(2) or m.group(1))
        if y - x + 1 > KEPT_PER_WORD * len(norm(q)) + KEPT_SLACK:
            bad.append(f"w{a}-{b} point {q!r}: w{x}-{y} is {y - x + 1} words for a {len(norm(q))}-word quote: point at the "
                       f"phrase that says it (<= {KEPT_PER_WORD * len(norm(q)) + KEPT_SLACK})"); continue
        if len(qs & cut_stems) < COVER_STEMS * len(qs):
            bad.append(f"w{a}-{b} point {q!r}: the quote is not in the cut take"); continue
        if not all(any(k0 <= i <= k1 for k0, k1 in keeps) for i in range(x, y + 1)):
            bad.append(f"w{a}-{b} point {q!r}: w{x}-{y} is not kept (it points at cut words)"); continue
        kept_stems = stems(" ".join(W[i]["text"] for i in range(x, y + 1)))
        wrong = [f"{qw!r} -> {kw!r}" for qw, kw in (p.get("same") or {}).items()
                 if not (stems(qw) and stems(qw) <= qs and stems(kw) and stems(kw) <= kept_stems)]
        if wrong:  # a declared synonym: the quote word must be in the quote, the kept word in the range
            bad.append(f"w{a}-{b} point {q!r}: \"same\" {', '.join(wrong)} needs the first word in the quote and the second in w{x}-{y}")
            continue
        for qw in p.get("same") or {}: kept_stems |= stems(qw)
        if len(qs & kept_stems) < COVER_STEMS * len(qs):
            bad.append(f"w{a}-{b} point {q!r}: the kept words w{x}-{y} do not say it "
                       f"(stems {sorted(qs & kept_stems)} of {sorted(qs)})"); continue
        quotes.append(qs)
    for sent in sentences(W, a, b):
        ss = stems(sent)
        said = set().union(*[qs & ss for qs in quotes if len(qs & ss) >= COVER_STEMS * len(qs)])
        if len(ss) >= MIN_CONTENT and len(said) < COVER_SENTENCE * len(ss):
            bad.append(f"w{a}-{b}: the cut sentence {sent[:80]!r} has no point in \"retake_covered\": map it or keep it")
    return bad


def problems(plan: dict, W: list[dict], hear: Hear, total_s: float) -> list[str]:
    bad: list[str] = []
    t = lambda i, k="from": W[i]["offsets"][k] / 1000
    keeps = plan.get("keeps") or []
    kept = [[x for i in range(int(k[0]), int(k[1]) + 1) for x in norm(W[i]["text"])] for k in keeps]  # [w0, w1, {"t0","t1"}] too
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
        kind = why.split(":", 1)[0].strip() if isinstance(why, str) else ""
        if kind not in MISTAKES and KAMIL_CUT.fullmatch(kind) and len(why.partition(":")[2].strip()) >= 5:
            continue  # his own call, quoted: content may go
        if kind not in MISTAKES:
            bad.append(f"w{a}-{b} ({t0:.0f}-{t1:.0f} s) is cut with no mistake named ({why!r}): a long cuts only "
                       f"{' / '.join(MISTAKES)} (\"cuts\": {{\"w{a}-{b}\": \"retake: ...\"}}), content stays")
            continue
        if kind == "retake":
            tw = best_twin(heard, kept)
            if tw < SIM and (cov := covered(plan, W, a, b)) is not None:
                bad += cov  # said again in other words: every point mapped to kept words
            elif tw < SIM:
                bad.append(f"w{a}-{b} ({t0:.0f}-{t1:.0f} s) is cut as a retake but no kept words say it again "
                           f"(best {tw:.2f} < {SIM}): {' '.join(heard[:14])!r}... is content said once: keep it")
    bad += moved_edges(keeps, W, hear)
    s0 = 0.0
    while s0 + SAMPLE_S <= total_s:
        heard, said = norm(hear(s0, s0 + SAMPLE_S)), words_in(W, s0, s0 + SAMPLE_S)
        if len(said) >= MIN_HEARD and len(heard) < MIN_HEARD:  # speech in the words, nothing heard: not measured is not a pass
            bad.append(f"sample {s0:.0f}-{s0 + SAMPLE_S:.0f} s: the words say {' '.join(said[:12])!r} but the recording gives "
                       f"{len(heard)} word(s) there: the transcript is not the recording")
        elif len(heard) >= MIN_HEARD and (s := sim(heard, said)) < SIM:  # fewer words both ways = a pause or music
            bad.append(f"sample {s0:.0f}-{s0 + SAMPLE_S:.0f} s: the transcript is not the recording (sim {s:.2f} < {SIM}): "
                       f"heard {' '.join(heard[:12])!r}, words say {' '.join(said[:12])!r}")
        s0 += SAMPLE_EVERY
    return bad


def lost_content(skipped: list[str], kept: list[list[str]]) -> list[str]:
    """the skipped content words (not EDGE_FILLERS) that the kept audio next to the edge does not say again: matched by their
    first STEM letters (Polish inflection: "plików" ~ "pliki"), a word under 4 letters ("nie", "ai", "2") whole, and counted
    (skipped twice = said again twice). Empty = only fillers skipped, or every content word said again. Limit: a word
    counts as said again wherever it falls in the kept windows, not in the same place ("nie" cut, another "nie" 8 s on
    passes); the windows are EDGE_KEEP_S short so that stays the same thought"""
    key = lambda x: x[:STEM] if len(x) >= 4 else x
    have = Counter(key(x) for run in kept for x in run)
    lost = []
    for x in skipped:
        if x in EDGE_FILLERS: continue
        if have[key(x)] > 0: have[key(x)] -= 1
        else: lost.append(x)
    return lost


def moved_edges(keeps: list, W: list[dict], hear: Hear) -> list[str]:
    """a keep's explicit t0 / t1 that skips speech: an edge moved into a run of words cuts what it skips with no named cut
    (cuts.py counts word indices, whisper may hold both goes in one word). Audio against audio: what the skipped stretch says must be said again in kept audio on either side of it (the
    other go: after a moved t0 / before a moved t1, or in the next keep when it joins on), else the only copy is gone =
    FAIL. Fewer than EDGE_MIN_WORDS heard = a false start ("przy wyb-"), not content"""
    bad: list[str] = []
    spans = [(int(k[0]), int(k[1])) for k in keeps]
    opt = lambda i: keeps[i][2] if len(keeps[i]) > 2 and isinstance(keeps[i][2], dict) else {}
    start_of = lambda i: float(opt(i).get("t0", W[spans[i][0]]["offsets"]["from"] / 1000 - 0.1))
    end_of = lambda i: float(opt(i).get("t1", W[spans[i][1]]["offsets"]["to"] / 1000 + 0.1))
    for n, k in enumerate(keeps):
        o = k[2] if len(k) > 2 and isinstance(k[2], dict) else {}
        a, b = spans[n]
        edges = []  # (name, skipped from, to, [kept windows that may hold the other go], [EDGE_KEEP_S windows of kept audio])
        if "t0" in o and float(o["t0"]) > W[a]["offsets"]["from"] / 1000 + EDGE_SLACK_S:
            s0, s1 = W[a]["offsets"]["from"] / 1000 - 0.1, float(o["t0"])
            wins = [(s1, min(s1 + (s1 - s0) + EDGE_MORE_S, end_of(n)))]  # only audio this keep plays
            near = [(s1, min(s1 + EDGE_KEEP_S, end_of(n)))]
            if n and spans[n - 1][1] == a - 1:  # the keep before joins on: its end is kept audio too
                wins.append((max(start_of(n - 1), s0 - (s1 - s0) - EDGE_MORE_S), s0))
                near.append((max(start_of(n - 1), s0 - EDGE_KEEP_S), s0))
            edges.append(("t0", s0, s1, wins, near))
        if "t1" in o and float(o["t1"]) < W[b]["offsets"]["to"] / 1000 - EDGE_SLACK_S:
            s0, s1 = float(o["t1"]), W[b]["offsets"]["to"] / 1000 + 0.1
            wins = [(max(start_of(n), s0 - (s1 - s0) - EDGE_MORE_S), s0)]
            near = [(max(start_of(n), s0 - EDGE_KEEP_S), s0)]
            if n + 1 < len(spans) and spans[n + 1][0] == b + 1:
                wins.append((s1, min(end_of(n + 1), s1 + (s1 - s0) + EDGE_MORE_S)))
                near.append((s1, min(end_of(n + 1), s1 + EDGE_KEEP_S)))
            edges.append(("t1", s0, s1, wins, near))
        for name, s0, s1, wins, near in edges:
            skipped = norm(hear(s0, min(s1, s0 + HEAR_MAX_S)))
            said = words_in(W, s0, s1)
            if not skipped and len(said) >= EDGE_MIN_WORDS:  # the words say speech, whisper heard none: not measured != a pause
                bad.append(f"w{a}-{b} {name}: {' '.join(said[:10])!r} ({s0:.2f}-{s1:.2f} s) gave no words from whisper: "
                           f"the moved edge cannot be checked; hear it again"); continue
            if len(skipped) < EDGE_MIN_WORDS: continue  # a pause, a breath or a broken first go
            heard = [norm(hear(k0, min(k1, k0 + HEAR_MAX_S))) for k0, k1 in wins]
            if (tw := best_twin(skipped, heard, step=1)) < SIM:
                lost = lost_content(skipped, [norm(hear(k0, min(k1, k0 + HEAR_MAX_S))) for k0, k1 in near if k1 > k0])
                if not lost: continue  # only fillers skipped, or every content word said again within EDGE_KEEP_S
                bad.append(f"w{a}-{b} {name}={float(o[name]):.2f}: the moved edge cuts {' '.join(skipped[:14])!r} "
                           f"({s0:.2f}-{s1:.2f} s) and the kept audio next to it does not say it again (best {tw:.2f} < {SIM}): "
                           f"heard {' / '.join(' '.join(h[:10]) for h in heard)!r}; not said again within {EDGE_KEEP_S:.0f} s: {' '.join(lost)!r}; "
                           f"move the edge to the other go or keep the words")
    return bad


def whisper_hear(src: Path, cache_file: Path) -> Hear:
    """whisper of the recording's audio in a window, cached by file identity and window"""
    import whisper_bin
    st = src.stat(); ident = f"{src.resolve()}|{st.st_size}|{int(st.st_mtime)}"
    try: cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    except (OSError, ValueError): cache = {}  # a cache cut by a killed run: hear again
    if not isinstance(cache, dict) or cache.get("src") != ident or not isinstance(cache.get("heard"), dict):
        cache = {"src": ident, "heard": {}}

    def hear(t0: float, t1: float) -> str:
        key = f"{t0:.2f}-{t1:.2f}"
        if key not in cache["heard"]:
            with tempfile.TemporaryDirectory() as d:
                wav = Path(d) / "w.wav"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(src),
                                "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True, timeout=TIMEOUT_CUT_S)
                whisper_bin.run(["-nt", "-otxt", "-of", str(Path(d) / "w"), str(wav)], check=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=TIMEOUT_WHISPER_S)
                cache["heard"][key] = (Path(d) / "w.txt").read_text()
            tmp = cache_file.with_name(cache_file.name + ".tmp")  # atomic: a killed run leaves the old cache whole
            tmp.write_text(json.dumps(cache, ensure_ascii=False, indent=0)); tmp.replace(cache_file)
        return cache["heard"][key]
    return hear


def check(work: Path, plan: dict) -> list[str]:
    """problems of a long's plan in WORK against its recording (plan "src"); no src or words = one problem"""
    if not plan.get("src") or not plan.get("words"): return ["plan has no \"src\" or \"words\": the cuts cannot be heard"]
    src = Path(plan["src"]); src = src if src.is_absolute() else work / src
    if not src.exists(): return [f"recording {src} is missing: the cuts cannot be heard"]
    try:
        W = json.loads((work / plan["words"]).read_text())["transcription"]
        total = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                               str(src)], timeout=TIMEOUT_CUT_S))
        return problems(plan, W, whisper_hear(src, work / CACHE), total)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:  # fail closed, with a name
        return [f"the cuts could not be heard ({type(e).__name__}: {e}): fix the tool or the file and run again"]


def main(argv: list[str]) -> int:
    if len(argv) < 2: print((__doc__ or "").split("\n\n")[1]); return 2
    work = Path(argv[1]); plan = json.loads((work / (argv[2] if len(argv) > 2 else "plan_long.json")).read_text())
    bad = check(work, plan)
    for b in bad: print("FAIL", b)
    print("transcript_check:", "OK" if not bad else f"{len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
