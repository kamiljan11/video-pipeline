"""Sound effects that belong to the picture: the scene says what happens and when, a table says how it sounds.

The scene's events are [real_s, action, what]. sounds.json maps an action to a role of the sound library
(music/sfx_lib.json) with its level and place:
  {"switch": {"role": "toggle", "db": -8, "align": "onset", "class": "main", "limit": 4, "min_gap": 0.2}, ...}
  align  onset: the first loud sample falls on the event (a click); peak: the loudest moment does (a whoosh)
  class  main: must be heard; side: small life of the picture, silent under a spoken word
  limit  most sounds of this action in one film; min_gap: seconds between two of them

`check` measures the finished mix, not the plan: is every sound where its event is, can it be heard over voice and music in
its own part of the spectrum, does it stay under the voice, and does the effects track hold nothing without an event.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import numpy as np

from film3d.wav import SR, decode

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "music"))
sfx_lib = importlib.import_module("sfx_lib")   # the shared sound library of music/

MAX_OFFSET_S = 0.04
OVER_SPEECH_DB = 0.0                             # an effect's peak never passes the usual peaks of the speech
AUDIBLE_DB = {"main": 3.0, "side": 0.0}          # over voice and music, in the octave where the effect is strongest
UNDER_WORD_DB = -3.0                             # a main sound under a word is played softer
REPEAT_DB, REPEAT_WINDOW_S, REPEAT_FLOOR_DB = -1.5, 2.0, -6.0   # the same action again and again gets softer
OCTAVES = [(88 * 2 ** k, 176 * 2 ** k) for k in range(8)]


# --- synthetic sounds, only when film.json asks for them ("sfx_source": "synth") ---

def _env(n: int, attack: float, release: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1, t / attack) * np.exp(-t / release)


def _tone(seconds: float, freq: float, release: float, noise: float, rng: np.random.Generator) -> np.ndarray:
    n = int(seconds * SR)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * freq * t) + noise * rng.standard_normal(n)) * _env(n, 0.0005, release)


def _whoosh(rng: np.random.Generator) -> np.ndarray:
    n = int(0.7 * SR)
    swell = np.sin(np.pi * np.arange(n) / n) ** 2
    air = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(air * np.exp(-((f - 900) / 700) ** 2), n) * swell


SYNTH = {
    "click": lambda rng: _tone(0.05, 2400, 0.005, 0.6, rng),
    "toggle": lambda rng: _tone(0.09, 1500, 0.012, 0.5, rng),
    "keytick": lambda rng: _tone(0.04, 3100, 0.004, 0.9, rng),
    "card": lambda rng: _tone(0.16, 720, 0.04, 0.15, rng),
    "ding": lambda rng: _tone(0.9, 1318, 0.25, 0.0, rng) + 0.4 * _tone(0.9, 2637, 0.15, 0.0, rng),
    "impact": lambda rng: _tone(0.6, 62, 0.2, 0.1, rng),
    "swoosh": _whoosh,
}


class Library:
    """files of the recorded library by role, or synthetic sounds. The same file is never played twice in a row"""

    def __init__(self, source: str) -> None:
        self.source = source
        self.taken: dict[str, int] = {}
        self.cache: dict[str, np.ndarray] = {}
        if source == "synth":
            return
        if source != "library":
            raise ValueError(f'"sfx_source" is {source!r}: "library" or "synth"')
        gone = sfx_lib.missing()
        if gone:
            raise ValueError(f'{gone.split(" Synthetic")[0]} Synthetic effects only on request: "sfx_source": "synth" in film.json')

    def next(self, role: str) -> str:
        i = self.taken[role] = self.taken.get(role, -1) + 1
        if self.source == "synth":
            if role not in SYNTH:
                raise ValueError(f"no synthetic sound for the role {role!r}; there are: {', '.join(sorted(SYNTH))}")
            return f"synth:{role}:{i % 4}"
        files = sfx_lib.pools().get(role)
        if not files:
            raise ValueError(f"the sound library has no role {role!r} (music/sfx_lib.json)")
        return files[i % len(files)]

    def sound(self, name: str) -> np.ndarray:
        if name not in self.cache:
            if name.startswith("synth:"):
                _, role, k = name.split(":")
                y = SYNTH[role](np.random.default_rng(int(k)))
            else:
                y = decode(sfx_lib.ROOT / name)
            self.cache[name] = y / max(1e-9, np.abs(y).max())
        return self.cache[name]


def anchor(y: np.ndarray, align: str) -> int:
    """the sample of a sound that belongs on the event"""
    if align == "peak":
        hop = int(0.01 * SR)
        return int(np.argmax(np.convolve(y ** 2, np.ones(hop), mode="same")))
    return int(np.flatnonzero(np.abs(y) >= 0.1)[0])


def under_word(t: float, words: list[dict]) -> bool:
    return any(w["from"] - 0.15 <= t <= w["to"] + 0.05 for w in words)


def plan(events: list[list], table: dict, words: list[dict], library: Library) -> tuple[list[dict], list[dict]]:
    """(sounds, events left silent with the reason)"""
    placed, silent, times = [], [], {}
    for t, action, what in events:
        row = table.get(action)
        before = times.setdefault(action, [])
        why = ("not in the sound table" if row is None
               else "too soon after the last one" if before and t - before[-1] < row.get("min_gap", 0.0)
               else "limit reached" if len(before) >= row["limit"]
               else "small sound under a word" if row["class"] == "side" and under_word(t, words) else "")
        if row is None or why:
            silent.append({"t": t, "action": action, "what": what, "why": why})
            continue
        near = sum(t - b < REPEAT_WINDOW_S for b in before)
        db = row["db"] + max(REPEAT_FLOOR_DB, REPEAT_DB * near) + (UNDER_WORD_DB if under_word(t, words) else 0.0)
        before.append(t)
        placed.append({"t": t, "action": action, "what": what, "class": row["class"], "file": library.next(row["role"]),
                       "db": round(db, 1), "align": row["align"]})
    return placed, silent


def lay(placed: list[dict], library: Library, samples: int) -> np.ndarray:
    """the effects track; writes into every sound the sample at which it starts"""
    track = np.zeros(samples)
    for p in placed:
        y = library.sound(p["file"]) * 10 ** (p["db"] / 20)
        p["start"] = round(p["t"] * SR) - anchor(y / np.abs(y).max(), p["align"])
        a, b = max(0, p["start"]), min(samples, p["start"] + len(y))
        if b > a:
            track[a:b] += y[a - p["start"]:b - p["start"]]
    return track


# --- the gate ---

def find_in(mix: np.ndarray, track: np.ndarray, search: int) -> int:
    """samples by which the effects track sits late in the mix"""
    nfft = 1 << (len(mix) + len(track) - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(mix, nfft) * np.conj(np.fft.rfft(track, nfft)), nfft)
    lags = np.r_[c[:search + 1], c[-search:]]
    k = int(np.argmax(lags))
    return k if k <= search else k - len(lags)


def speech_peak(voice: np.ndarray) -> float:
    blocks = voice[:len(voice) // SR * SR].reshape(-1, SR)
    peaks = np.abs(blocks).max(axis=1)
    loud = peaks[peaks > 0.05]
    return float(np.median(loud)) if len(loud) else 1.0


def octave_db(rest: np.ndarray, y: np.ndarray, start: int) -> float:
    """a sound against everything else, in the octave where it is strongest, over its loudest 50 ms"""
    hop = int(0.05 * SR)
    y = np.pad(y, (0, max(0, hop - len(y))))
    k = int(np.argmax(np.convolve(y ** 2, np.ones(hop), mode="valid")))
    a = start + k
    if a < 0 or a + hop > len(rest):
        return -240.0
    window, f = np.hanning(hop), np.fft.rfftfreq(hop, 1 / SR)
    own, other = (np.abs(np.fft.rfft(x * window)) ** 2 for x in (y[k:k + hop], rest[a:a + hop]))
    pairs = [(own[(f >= lo) & (f < hi)].sum(), other[(f >= lo) & (f < hi)].sum()) for lo, hi in OCTAVES]
    o, r = max(pairs, key=lambda q: q[0])
    return float(10 * np.log10((o + 1e-12) / (r + 1e-12)))


def check(events: list[list], table: dict, placed: list[dict], track: np.ndarray, mix: np.ndarray, library: Library) -> list[str]:
    """problems of the finished mix, [] when every sound is right; adds the measured numbers to every sound"""
    if not events:
        return ["the scene names no events: nothing in the picture is heard"]
    bad = [f"{t:.2f} s: {action} ({what}) is not in the sound table" for t, action, what in events if action not in table]
    lag = find_in(mix, track, int(0.2 * SR))
    shifted = np.zeros(len(mix))
    a, b = max(0, lag), min(len(mix), lag + len(track))
    shifted[a:b] = track[a - lag:b - lag]
    gain = float(np.dot(mix, shifted) / max(1e-12, float(np.dot(shifted, shifted))))
    rest = mix - gain * shifted                    # voice and music, without the effects
    loudest = speech_peak(rest)
    rebuilt = np.zeros(len(track))
    event_times = {(round(t, 3), action) for t, action, _ in events}
    for p in placed:
        where = f"{p['t']:.2f} s: {p['action']} ({p['what']})"
        if (round(p["t"], 3), p["action"]) not in event_times:
            bad.append(f"{where} sounds without an event")
        y = library.sound(p["file"]) * 10 ** (p["db"] / 20)
        a, b = max(0, p["start"]), min(len(track), p["start"] + len(y))
        if b - a < int(0.02 * SR):
            bad.append(f"{where} falls outside the film")
            continue
        piece = y[a - p["start"]:b - p["start"]]
        rebuilt[a:b] += piece
        at = (p["start"] + anchor(y / np.abs(y).max(), p["align"]) + lag) / SR
        p["offset_ms"] = round((at - p["t"]) * 1000, 1)
        p["over_rest_db"] = round(octave_db(rest, gain * piece, a + lag), 1)
        p["against_speech_db"] = round(20 * np.log10(max(1e-9, gain * np.abs(piece).max()) / loudest), 1)
        if abs(at - p["t"]) > MAX_OFFSET_S:
            bad.append(f"{where} sounds {p['offset_ms']:+.0f} ms off its event (allowed {MAX_OFFSET_S * 1000:.0f})")
        elif gain <= 0 or p["over_rest_db"] < AUDIBLE_DB[p["class"]]:
            bad.append(f"{where} cannot be heard: {p['over_rest_db']} dB over voice and music (at least {AUDIBLE_DB[p['class']]})")
        elif p["against_speech_db"] > OVER_SPEECH_DB:
            bad.append(f"{where} is louder than the voice ({p['against_speech_db']:+.1f} dB)")
    stray = float(np.abs(track - rebuilt).max(initial=0.0))
    if stray > 1e-3:
        bad.append("the effects track holds a sound that belongs to no event")
    heard = {(round(p["t"], 3), p["action"]) for p in placed}
    for t, action, what in events:
        row = table.get(action)
        if row and row["class"] == "main" and (round(t, 3), action) not in heard and not any(
                k == action and 0 <= t - x < row.get("min_gap", 0.0) for x, k in heard):
            bad.append(f"{t:.2f} s: {action} ({what}) must be heard and has no sound")
    if not any(p["class"] == "main" for p in placed):
        bad.append("no main sound in the whole film")
    return bad


def load_table(path: Path) -> dict:
    table = json.loads(path.read_text(encoding="utf-8"))
    for action, row in table.items():
        lost = {"role", "db", "align", "class", "limit"} - set(row)
        if lost or row["align"] not in ("onset", "peak") or row["class"] not in AUDIBLE_DB:
            raise ValueError(f"{path.name}: {action!r} needs role, db, align (onset or peak), class (main or side) and limit")
    return table
