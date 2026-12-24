"""The voice of a film: speak every beat, lay the beats on the film's length, listen to the result.

script.json: {"end": 16.0, "beats": [{"at": 0.0, "text": "...", "voice": "narrator"}, ...]}
film.json "voices": one engine per voice name
  {"engine": "command", "command": ["espeak-ng", "-w", "{out}", "{text}"]}   any program that writes a wav file
  {"engine": "files", "folder": "voice"}                                     your own recordings: 00.wav, 01.wav, ...
  {"engine": "murmur"}                                                       a hum in place of speech, to try the rest

Three rules from films that went wrong:
- the voice is never sped up. A text that does not fit is too long: shorten it, or make the film longer;
- the finished voice is listened to by speech recognition. A generated voice drops and changes words, and nobody hears it on
  the fifth listening;
- captions show the words of the script at the times at which they were heard, not at guessed ones.
"""
from __future__ import annotations

import difflib
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import numpy as np

from film3d import clock
from film3d.wav import SR, decode, write

LEAD, TAIL = 0.25, 0.5       # quiet before the first word and after the last one
GAP, MAX_GAP = 0.3, 1.2      # pause between two beats
QUIET = 10 ** (-45 / 20)     # under this a sample is silence (the file's peak is 1)
ALIKE = 0.75                 # spelling slips of the recogniser still match the written word
HEARD_MIN = 0.85             # share of the script's words that must be heard
MISSED_RUN = 3               # this many words in a row not heard = a piece of the text is missing
COMMAND_TIMEOUT_S = 900      # a voice model on a slow processor; a hang must not hold the run forever


class NoFit(ValueError):
    """the voice is longer than the film"""


def murmur(text: str) -> np.ndarray:
    """a hum with one swell per syllable, about as long as the text would take: for trying the rest without a voice"""
    parts = []
    for word in text.split():
        n = max(1, len(re.findall(r"[aeiouyąęó]+", word.lower())))
        t = np.arange(int(0.19 * n * SR)) / SR
        swell = np.abs(np.sin(np.pi * t / 0.19)) ** 0.7
        tone = sum(np.sin(2 * np.pi * 130 * k * t) / k for k in range(1, 7))
        parts += [swell * tone, np.zeros(int((0.22 if word[-1] in ".,!?" else 0.05) * SR))]
    y = np.concatenate(parts)
    return y / np.abs(y).max()


def recording(engine: dict, index: int, folder: Path) -> Path:
    return folder / engine.get("folder", "voice") / f"{index:02d}.wav"


def speak(engine: dict, text: str, index: int, folder: Path) -> np.ndarray:
    kind = engine.get("engine")
    if kind == "murmur":
        return murmur(text)
    if kind == "files":
        path = recording(engine, index, folder)
        if not path.is_file():
            raise ValueError(f"there is no recording {path} for beat {index} (film.json, voices)")
        return decode(path)
    if kind != "command":
        raise ValueError(f"unknown voice engine {kind!r}: command, files or murmur")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d, "beat.wav")
        cmd = [part.replace("{out}", str(out)).replace("{text}", text) for part in engine["command"]]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=COMMAND_TIMEOUT_S, cwd=folder)
        except FileNotFoundError as e:
            raise ValueError(f"the voice program {cmd[0]!r} is not installed (film.json, voices)") from e
        except subprocess.CalledProcessError as e:
            raise ValueError(f"{cmd[0]} failed on beat {index}: {e.stderr.decode(errors='replace')[-300:]}") from e
        if not out.is_file():
            raise ValueError(f"{cmd[0]} wrote no file for beat {index}: is {{out}} in its command?")
        return decode(out)


def trim(y: np.ndarray) -> np.ndarray:
    """no silence at the ends, peak 1; a take without any sound is an error, not a quiet beat"""
    peak = np.abs(y).max(initial=0.0)
    if peak < 1e-4:
        raise ValueError("the voice is silent")
    y = y / peak
    loud = np.flatnonzero(np.abs(y) > QUIET)
    return y[max(0, loud[0] - int(0.01 * SR)):loud[-1] + int(0.06 * SR)]


def lay_out(lengths: list[float], target: float) -> list[float]:
    """start of every beat in the film. Spare time goes into the pauses, the rest stays at the end"""
    gaps = len(lengths) - 1
    spare = target - LEAD - TAIL - sum(lengths) - GAP * gaps
    if spare < 0:
        raise NoFit(f"the voice needs {target - spare:.1f} s, the film has {target:.1f} s: shorten the text or set a longer "
                    f"length_s (the voice is never sped up)")
    gap = min(MAX_GAP, GAP + spare / gaps) if gaps else GAP
    starts, t = [], LEAD
    for length in lengths:
        starts.append(round(t, 3))
        t += length + gap
    return starts


def norm(word: str) -> str:
    return re.sub(r"\W+", "", unicodedata.normalize("NFC", word).lower())


def same(a: str, b: str) -> bool:
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= ALIKE


def spread(text: str, start: float, end: float) -> list[dict]:
    """words of a beat shared out over its time by their length: the times used until the voice has been heard"""
    words = text.split()
    total, t, out = sum(len(w) + 1 for w in words), start, []
    for w in words:
        d = (end - start) * (len(w) + 1) / total
        out.append({"word": w, "from": round(t, 3), "to": round(t + d, 3), "heard": False, "beat": [round(start, 3), round(end, 3)]})
        t += d
    return out


def align(script: list[dict], heard: list[tuple[float, float, str]]) -> list[dict]:
    """the script's words with the times at which they were heard. A word the recogniser missed keeps its shared-out time,
    held between its neighbours"""
    a, b = [norm(w["word"]) for w in script], [norm(h[2]) for h in heard]
    n, m = len(a), len(b)
    best = np.zeros((n + 1, m + 1), int)              # longest common run of alike words, order kept
    alike = [[bool(x) and bool(y) and same(x, y) for y in b] for x in a]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best[i, j] = max(best[i + 1, j], best[i, j + 1], best[i + 1, j + 1] + 1 if alike[i][j] else 0)
    out, i, j = [dict(w) for w in script], 0, 0
    while i < n and j < m:
        if alike[i][j] and best[i, j] == best[i + 1, j + 1] + 1:
            out[i].update({"from": round(heard[j][0], 3), "to": round(heard[j][1], 3), "heard": True})
            i, j = i + 1, j + 1
        elif best[i + 1, j] >= best[i, j + 1]:
            i += 1
        else:
            j += 1
    for k, w in enumerate(out):
        if k and w["from"] < out[k - 1]["from"]:
            w["from"] = out[k - 1]["from"]
        following = next((x["from"] for x in out[k + 1:] if x["heard"]), None)
        if not w["heard"] and following is not None:
            w["from"], w["to"] = min(w["from"], following), min(w["to"], following)
        # the recogniser stretches a word back over the pause before it; the beat's own start is known exactly
        w["from"] = min(max(w["from"], w["beat"][0]), w["beat"][1])
        w["to"] = min(max(w["to"], w["from"]), w["beat"][1])
    return out


def missing_words(words: list[dict]) -> list[str]:
    """why the voice does not say the script, [] when it does"""
    said = [w for w in words if norm(w["word"]) and not w.get("hum")]
    lost = [w for w in said if not w["heard"]]
    problems = []
    if said and 1 - len(lost) / len(said) < HEARD_MIN:
        problems.append(f"only {len(said) - len(lost)} of {len(said)} words of the script were heard")
    run: list[str] = []
    for w in [*said, {"word": "", "heard": True}]:
        if not w["heard"]:
            run.append(w["word"])
            continue
        if len(run) >= MISSED_RUN:
            problems.append(f"not heard: {' '.join(run)!r}")
        run = []
    return problems


def listen(path: Path, model: str, language: str) -> list[tuple[float, float, str]]:
    """words with times from faster-whisper (downloads the model on its first run)"""
    from faster_whisper import WhisperModel

    segments, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(
        decode(path, 16000).astype(np.float32), language=language, beam_size=5, word_timestamps=True, condition_on_previous_text=False)
    return [(w.start, w.end, w.word.strip()) for s in segments for w in s.words or []]


def hear(words: list[dict], heard: list[tuple[float, float, str]]) -> list[dict]:
    """align(), but only for the beats that a voice really speaks; a hum has no words to hear"""
    aligned = iter(align([w for w in words if not w["hum"]], heard))
    return [w if w["hum"] else next(aligned) for w in words]


def make(film: dict, script: dict, folder: Path, out: Path) -> dict:
    """speak and lay out: writes voice.wav, returns {"length", "warp", "words"} with words not heard yet"""
    beats, voices = script["beats"], film["voices"]
    takes = [trim(speak(voices[b.get("voice", "narrator")], b["text"], i, folder)) for i, b in enumerate(beats)]
    lengths = [len(y) / SR for y in takes]
    starts = lay_out(lengths, film["length_s"])
    track = np.zeros(round(film["length_s"] * SR))
    words = []
    for beat, y, start in zip(beats, takes, starts, strict=True):
        a = round(start * SR)
        track[a:a + len(y)] += y * 0.7
        hum = voices[beat.get("voice", "narrator")]["engine"] == "murmur"
        words += [{**w, "hum": hum} for w in spread(beat["text"], start, start + len(y) / SR)]
    write(out, track)
    warp = clock.warp_points([b["at"] for b in beats], starts, script["end"], film["length_s"])
    return {"length": film["length_s"], "warp": warp, "words": words}
