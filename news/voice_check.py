"""voice_check.py: did the cloned voice say the sentence: its hard words (names, words with ł) and the whole of it?

The model misreads at random (Kamil 2026-12-11: "polskie nazwy źle czytasz"; the same sentence alone came out right),
so a misread sentence is generated again. whisper large-v3 is the ear. Common words garble too
(v1 15b: "to na razie" came out as "jest to dla nas", Kamil heard Russian), so every sentence is checked as a whole.

    <venv>/bin/python voice_check.py script.json audio/    # check every sentence, regenerate the misread ones (GPU, via gpu-job)
    ... --dry                                               # only list the misread sentences
"""
import difflib
import itertools
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import paths
import voice_joins as vj

WHISPER = paths.WHISPER
LONG = 10        # parts shorter than this must be heard exactly ("Kamisz" for "Kamysz" is the misreading itself)
MATCH_LONG = 0.9 # longer parts may differ a little (whisper spelling of long names)
TRIES = 4        # generations per misread sentence; the best one is kept
SENT_MATCH = 0.75 # whole sentence: share of words heard as written
GARBLE = 2        # ...and no run of this many written words heard as something else (v1 15b: "to na razie" ->
                  # "jest to dla nas"; a long sentence hides that in the share, 0.83)
# numbers are spoken as words but transcribed as digits, in any inflection: left out of the whole-sentence score
NUMWORD = re.compile(r"^(jeden|jedn|dwa|dwu|dwie|dwó|trzy|trzech|trzec|trzyn|trzyd|czter|pięć|pięci|piąt|sześ|szóst|siedem|siedm|"
                     r"siódm|osiem|ośm|ósm|dziewię|dziesię|dziesiąt|naście|nastu|dzieści|set|sto$|stu$|tysi|milion|miliard|"
                     r"procent|pierwsz|drugi|drugie|kropk|zero)", re.IGNORECASE)


HEARD_AS = {k: v for k, v in json.loads((Path(__file__).with_name("heard_as.json")).read_text(encoding="utf-8")).items()
            if not k.startswith("_")}
# whisper writes these abbreviations for words read out in full
ABBREV = ((r"\bnp\.?", "na przykład"), (r"\bm\.\s?in\.?", "między innymi"), (r"\btzw\.?", "tak zwane"))
TRUNC_RATE = 0.85  # whisper stops after a pause: a transcript that is a clean start of the sentence counts when the clip
                   # is at least this share of the length the sentence needs at the segment's own speaking rate


def canon(heard):
    """Transcript with abbreviations spelled out and known pronunciations of foreign names written as in the script."""
    for pat, full in ABBREV:
        heard = re.sub(pat, full, heard, flags=re.IGNORECASE)
    for written, forms in HEARD_AS.items():
        for f in sorted(forms, key=len, reverse=True):
            heard = re.sub(rf"(?<![\w]){re.escape(f)}(?![\w])", written, heard, flags=re.IGNORECASE)
    return heard


def words(text):
    return re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", text)


def hard_words(sentence):
    """Words worth checking: capitalised ones after the first word (names) and any word with ł/Ł."""
    ws = words(sentence)
    return [w for i, w in enumerate(ws) if (i > 0 and w[0].isupper()) or "ł" in w.lower()]


def said(part, heard_parts):
    if len(part) < LONG:
        return part in heard_parts
    return any(difflib.SequenceMatcher(None, part, h).ratio() >= MATCH_LONG for h in heard_parts)


def missed(sentence, heard):
    """Hard words of `sentence` that were not heard (each part of a hyphenated name on its own)."""
    glued = unjoin([w.lower() for w in words(sentence)], [w.lower() for w in words(heard)])
    hp = {p for w in glued for p in re.split(r"['’-]", w) if p}
    return [w for w in hard_words(sentence) if any(len(p) > 2 and not said(p, hp) for p in re.split(r"['’-]", w.lower()))]


TEENS = re.compile(r"na(ście|stu|sty|stego|stej|stym)$", re.IGNORECASE)  # piętnaście, czternastu, jedenastego...


def is_number(w):
    return bool(NUMWORD.match(w) or TEENS.search(w))


def plain(text):
    """Words compared as text: number words left out (transcribed as digits), and so is the "i" between them
    ("sto piętnaście i osiem dziesiątych" = "115,8"); "nie-matematyków" = "niematematyków"."""
    ws = words(text)
    out = []
    for i, w in enumerate(ws):
        between = w.lower() == "i" and 0 < i < len(ws) - 1 and is_number(ws[i - 1]) and is_number(ws[i + 1])
        if not (is_number(w) or between):
            out.append(w.lower().replace("-", ""))
    return out


def unjoin(written, heard):
    """Whisper writes two short words as one ("od łączności" -> "odłączności"): split such a word back."""
    pairs = {a + b: (a, b) for a, b in itertools.pairwise(written)}
    out = []
    for w in heard:
        out.extend(pairs.get(w, (w,)))
    return out


def sentence_match(sentence, heard):
    """(share of written words heard, longest run of written words heard as something else)"""
    a = plain(sentence)
    b = unjoin(a, plain(heard))
    if not a:
        return 1.0, 0
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    run = max((i2 - i1 for op, i1, i2, _, _ in m.get_opcodes() if op != "equal"), default=0)
    return m.ratio(), run


def cut_short(sentence, heard, seconds, rate):
    """True when the transcript is a clean start of the sentence and the clip is long enough for all of it."""
    a, b = plain(sentence), plain(heard)
    if not (seconds and rate and b) or len(b) >= len(a):
        return False
    share, run = sentence_match(" ".join(a[:len(b)]), " ".join(b))
    return share >= SENT_MATCH and run < GARBLE and seconds * rate >= TRUNC_RATE * len(sentence)


def problems(sentence, heard, seconds=None, rate=None):
    """Missed hard words, plus "~sentence" when the sentence as a whole was not heard as written.
    seconds/rate (clip length, segment speaking rate in chars/s) let a transcript cut short by whisper pass."""
    heard = canon(heard)
    short = cut_short(sentence, heard, seconds, rate)
    out = [w for w in missed(sentence, heard) if not (short and w.lower() not in heard.lower() and
                                                      sentence.find(w) > len(heard) * 0.8)]
    share, run = sentence_match(sentence, heard)
    if (share < SENT_MATCH or run >= GARBLE) and not short:
        out.append("~sentence")
    return out


def speaking_rate(parts, texts, sr):
    """Median characters per second of the segment's sentences."""
    rates = sorted(len(t) / (len(p) / sr) for p, t in zip(parts, texts, strict=True) if len(p))
    return rates[len(rates) // 2] if rates else None


def transcribe(wavs):
    """Many WAVs, one whisper run (the model loads once) -> transcript per WAV."""
    if not wavs:
        return []
    with tempfile.TemporaryDirectory() as td:
        ins = []
        for i, w in enumerate(wavs):
            p = Path(td) / f"{i:04d}.wav"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(w), "-ar", "16000", "-ac", "1", str(p)], check=True)
            ins.append(str(p))
        r = subprocess.run([sys.executable, str(WHISPER), "-np", "-otxt", *ins], cwd=WHISPER.parent,
                           capture_output=True, text=True, check=False)
        if r.returncode:
            raise RuntimeError(f"whisper exit {r.returncode}: {r.stderr.strip()[-300:]}")
        return [Path(p + ".txt").read_text(encoding="utf-8").strip() if Path(p + ".txt").exists() else "" for p in ins]


def main():
    import soundfile as sf

    dry = "--dry" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--dry"]
    script = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    audio = Path(args[1])
    todo = []  # (segment, wav path, sound parts, texts)
    with tempfile.TemporaryDirectory() as td:
        pieces, where = [], []
        for seg in script["segments"]:
            p = audio / f"{seg['id']}.wav"
            if not p.exists():
                continue
            x, sr = sf.read(p, dtype="float32")
            parts, texts = vj.split_joined(x, sr), vj.sentences(seg["text"])
            if len(parts) != len(texts):
                print(f"skip {seg['id']}: {len(parts)} parts vs {len(texts)} sentences", flush=True)
                continue
            todo.append((seg, p, parts, texts, sr))
            for i, part in enumerate(parts):
                q = Path(td) / f"{seg['id']}.{i}.wav"
                sf.write(q, part, sr)
                pieces.append(q)
                where.append((len(todo) - 1, i))
        heard = transcribe(pieces)
    bad = {}
    for (k, i), h in zip(where, heard, strict=True):
        seg, _, parts, texts, sr = todo[k]
        m = problems(texts[i], h, len(parts[i]) / sr, speaking_rate(parts, texts, sr))
        if m:
            bad.setdefault(k, []).append(i)
            print(f"MISREAD {todo[k][0]['id']} #{i}: {m} | heard: {h}", flush=True)
    print(f"{sum(len(v) for v in bad.values())} misread sentence(s) in {len(bad)} segment(s)", flush=True)
    if dry or not bad:
        return
    import tts  # loads nothing heavy at import; the model is loaded below
    from voxcpm import VoxCPM
    model = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False)
    with tempfile.TemporaryDirectory() as td:
        for k, idxs in bad.items():
            seg, p, parts, texts, sr = todo[k]
            for i in idxs:
                best, best_miss, tries = parts[i], len(hard_words(texts[i])) + 1, 0
                for n in range(TRIES):
                    tries = n + 1
                    wav = model.generate(text=tts.speakable(texts[i]), prompt_wav_path=tts.REF_WAV, prompt_text=tts.REF_TXT,
                                         reference_wav_path=tts.REF_WAV, cfg_value=2.0, inference_timesteps=10)
                    q = Path(td) / f"try.{n}.wav"
                    sf.write(q, wav, sr)
                    h = transcribe([q])[0]
                    m = problems(texts[i], h, len(wav) / sr, speaking_rate(parts, texts, sr))
                    if len(m) < best_miss:
                        best, best_miss = wav, len(m)
                    if not m:
                        break
                print(f"{'FIXED' if best_miss == 0 else 'STILL'} {seg['id']} #{i} after {tries} tries", flush=True)
                parts[i] = best
            tmp = p.with_suffix(".part.wav")
            sf.write(tmp, vj.join(parts, texts, sr), sr)
            tmp.rename(p)


if __name__ == "__main__":
    main()
