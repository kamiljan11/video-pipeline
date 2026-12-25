#!/usr/bin/env python3
"""bed_scale.py <music file> [...]: is a bed on the scale of the music we measured and Kamil accepted, or a drone?

Kamil 2026-12-14 (S7 koszt AI, NOTES_LOG 192): "tragiczna muzyka ... musisz sobie miec jakas skale porownania do stockowych
muzyk wysoko ocenianych ... albo robic nowa albo jak dalej nie pewny to utrzymuj muzyke ciszej". The scale (style/REF-music.md
and the A/B of 2026-12-14, measured with librosa): the reference channels and the six beds Kamil heard play 2.8-7.2 note
onsets a second with a level swing of 11-27 dB; the bed he called a wail ("wycie", the long's first DRY) had 0.67 onsets a
second and swung 34 dB. Two numbers, numpy only (the pipeline's python has no librosa; this detector reads the same files
as 1.8-6.4 onsets a second for the references and accepted beds, 0.41 for the wail, swing 12-24 dB against 33.6):
  onsets_s  note starts a second (peaks of the spectral flux): under ONSETS_MIN the bed is a drone, nothing to nod to
  dyn_db    95th minus 10th percentile of the level: over DYN_MAX it swells and drops under the voice
The scale stops a drone or a swelling bed; it does not judge taste (S7's bed, "tragiczna", reads 4.8 onsets, 12 dB): taste
is the verdict on the style card (style_cards.json: only cards Kamil heard and accepted play).
Exit 1 = off the scale (make_beds then needs another seed or card), 2 = could not read. The first WINDOW_S seconds are judged.
"""
from __future__ import annotations

import subprocess
import sys

import numpy as np

SR, WINDOW_S = 22050, 64.0
# the bed's own fade-out (ace_bed.FADE_S): a window that reaches the bed's end leaves it out. With it in, a 35 s short's bed
# read as "swells and drops" from the fade alone (2026-12-18: 31.4 dB with the last 1.5 s, 19.0 without; the bed itself
# never swung). A bed that goes quiet before its fade (6 s of silence after the track ended) still fails
FADE_TAIL_S = 1.5
N_FFT, HOP = 1024, 512
ONSETS_MIN, DYN_MAX = 1.2, 29.0


def load(path: str, seconds: float = WINDOW_S, skip: float = 0.0) -> np.ndarray:
    """mono float32 at SR through ffmpeg (wav, flac, mp3 alike); ValueError when nothing is decoded"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{skip:g}", "-t", f"{seconds:g}", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=False)
    y = np.frombuffer(r.stdout, dtype=np.float32)
    if r.returncode != 0 or len(y) < SR:
        raise ValueError(f"{path}: no audio decoded ({r.stderr.decode(errors='replace').strip()[:200]})")
    return y


def feats(y: np.ndarray) -> dict:
    """onsets_s and dyn_db of a mono signal at SR"""
    n = 1 + (len(y) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n)[:, None]
    mag = np.abs(np.fft.rfft(y[idx] * np.hanning(N_FFT), axis=1))
    logm = np.log1p(100 * mag / (mag.max() + 1e-12))
    flux = np.maximum(0.0, np.diff(logm, axis=0)).sum(axis=1)  # energy that appears from one frame to the next
    flux = flux / (np.median(flux) + 1e-12)  # in units of the bed's own usual change: a hit stands out of it, a swell does not
    w = int(0.1 * SR / HOP)  # a peak: the highest frame within +-0.1 s, one usual change over the local average
    avg = np.convolve(flux, np.ones(4 * w + 1) / (4 * w + 1), mode="same")
    peaks = [i for i in range(w, len(flux) - w) if flux[i] == flux[i - w:i + w + 1].max() and flux[i] > avg[i] + 1.0]
    rms = np.sqrt((y[idx] ** 2).mean(axis=1))
    lev = 20 * np.log10(rms + 1e-6)
    return {"onsets_s": round(len(peaks) / (len(y) / SR), 2), "dyn_db": round(float(np.percentile(lev, 95) - np.percentile(lev, 10)), 1)}


def problems(f: dict) -> list[str]:
    out = []
    if f["onsets_s"] < ONSETS_MIN:
        out.append(f"a drone: {f['onsets_s']} note starts a second (the beds Kamil accepted and the reference channels play >= {ONSETS_MIN:g})")
    if f["dyn_db"] > DYN_MAX:
        out.append(f"swells and drops: the level swings {f['dyn_db']} dB (at most {DYN_MAX:g})")
    return out


def bed_problems(path: str, joins: list[float] | tuple = ()) -> list[str]:
    """the bed's opening and the opening of each later part (10 s after its join, past the crossfade); ValueError = unreadable"""
    out = []
    for k, t in enumerate([0.0, *[j + 10.0 for j in joins]]):
        try:
            y = load(path, skip=t)
            if len(y) < int(WINDOW_S * SR) - SR:  # the window reached the bed's end: its fade-out is no part of the judgement
                y = y[:max(SR, len(y) - int(FADE_TAIL_S * SR))]
            f = feats(y)
        except ValueError:
            if k: continue  # a join in the film's last second: nothing after it
            raise
        out += [f"{'part ' + str(k + 1) + ' of the bed' if joins else 'the bed'} ({int(t // 60)}:{t % 60:02.0f}): {b}" for b in problems(f)]
    return out


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr); return 2
    rc = 0
    for p in argv:
        try: f = feats(load(p))
        except ValueError as e:
            print(f"bed_scale: FAILED to measure ({e})"); return 2
        bad = problems(f)
        print(f"bed_scale: {p}: onsets {f['onsets_s']}/s, swing {f['dyn_db']} dB: {'FAIL ' + '; '.join(bad) + ': another seed or card' if bad else 'OK'}")
        rc = rc or (1 if bad else 0)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
