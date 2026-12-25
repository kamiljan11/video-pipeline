#!/usr/bin/env python3
"""mic_repair: plosive pops out, tone and level of a voice held to the film's own median (EDL "voice_clean": "repair").

Kamil 2026-12-16, on a film cut from three recordings, the last one with the microphone held in the hand: "naplułem do
mikrofonu" at 9 places, "czy jest bramka, co mi sprawdzi czy pluję do mikrofonu i to naprawi?". Measured on those recordings
(48 kHz, 2048-point frames, 10 ms hop): the 30-150 Hz band of speech sits at a median of 28-29 dB in every file; a pop is a
burst of that band to 45-50 dB. The hand-held recording has ~59 bursts over 41 dB, the other two 5 and 1. Holding the
microphone at another distance moved the speech spectrum by up to 6 dB per band.

    python3 mic_repair.py SRC DST            # SRC: any media with sound; DST: 48 kHz mono wav, the repaired voice
    python3 mic_repair.py --scan SRC         # the pops it finds (seconds), nothing written
    python3 mic_repair.py --gate PLAN.json   # preflight: many pops in the plan's recording and no "voice_clean": "repair" -> exit 1

What it does, in the short-time spectrum (numpy only, chunked: a 2 h film in ~1.5 GB):
1. pops: a frame whose low band (30-150 Hz) is POP_DB over the median low band of speech is a pop; the bins under 200 Hz
   (fading to none at 300 Hz) of it and POP_PAD frames each side are lowered to the speech median + POP_KEEP_DB, so the
   voice keeps its body and the thump goes;
2. tone: the speech spectrum in TONE_WIN s windows, per half-octave-ish band, against the median of the whole film; the
   difference (clamped to TONE_MAX_DB, smoothed over time) is applied back: the film converges on its own median sound, no
   foreign reference, a stretch that already sounds like the rest gets ~0 dB;
3. level: the speech level in LEVEL_WIN s windows against the film's median, clamped to LEVEL_MAX_DB, smoothed: a voice
   held nearer or farther comes back to one level before the plan's loudnorm.
Silence and breath frames (under the speech gate) take the gains of the speech around them, nothing is boosted out of
silence. No new dependency: the wav is read with the standard library and numpy.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import wave
from itertools import pairwise

import numpy as np

import limits  # style/limits.json

SR = 48000
N, HOP = 2048, 512                       # 42.7 ms frames, 10.7 ms hop: a pop (20-60 ms) spans 2-6 frames
LOW = (30.0, 150.0)                      # pop band
MID = (300.0, 3000.0)                    # speech band (the gate and the level)
POP_DB, POP_KEEP_DB, POP_PAD = 12.0, 4.0, 3  # a pop: low band > speech median + 12 dB; kept at median + 4 dB; 3 frames each side
POP_CUT_HZ, POP_FADE_HZ = 200.0, 300.0
BANDS = (50, 100, 200, 400, 800, 1600, 3200, 6400, 12800, 20000)
TONE_WIN, TONE_MAX_DB = 20.0, 10.0       # s, dB: the hand-held recording sat +10 dB at 1.6-3.2 kHz, +15 dB over 12.8 kHz
LEVEL_WIN, LEVEL_MAX_DB = 4.0, 6.0
SMOOTH_S = 2.0                           # gain curves smoothed over this many seconds
CHUNK_S = 30.0


def _window() -> np.ndarray:
    return np.sqrt(np.hanning(N + 1)[:N]).astype(np.float32)  # periodic sqrt-hann: analysis x synthesis = hann, sums flat at N/4


def frames_db(y: np.ndarray, sr: int = SR) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """per frame (hop HOP, frame j centred on sample j*HOP): low-band dB, speech-band dB, band dB (frames x len(BANDS)-1)"""
    f = np.fft.rfftfreq(N, 1 / sr)
    pad = np.pad(y.astype(np.float32), (N // 2, N // 2))
    k = max(0, (len(pad) - N) // HOP + 1)
    lo_m, mid_m = (f >= LOW[0]) & (f < LOW[1]), (f >= MID[0]) & (f < MID[1])
    bm = [(f >= a) & (f < b) for a, b in pairwise(BANDS)]
    w = _window() ** 2
    L, M, B = np.empty(k, np.float32), np.empty(k, np.float32), np.empty((k, len(bm)), np.float32)
    for c in range(0, k, 4096):
        idx = np.arange(N)[None, :] + HOP * np.arange(c, min(k, c + 4096))[:, None]
        S = np.abs(np.fft.rfft(pad[idx] * w, axis=1)) ** 2
        L[c:c + len(idx)] = 10 * np.log10(S[:, lo_m].sum(1) + 1e-12)
        M[c:c + len(idx)] = 10 * np.log10(S[:, mid_m].sum(1) + 1e-12)
        B[c:c + len(idx)] = np.stack([10 * np.log10(S[:, m].sum(1) + 1e-12) for m in bm], 1)
    return L, M, B


def speech_mask(M: np.ndarray) -> np.ndarray:
    """frames that carry speech: the speech band within 15 dB of its 90th percentile"""
    return M > (np.percentile(M, 90) - 15.0) if len(M) else np.zeros(0, bool)


def pops(L: np.ndarray, M: np.ndarray) -> np.ndarray:
    """frame indices of pops: low band POP_DB over its median on speech frames, for 2+ frames in a row"""
    sp = speech_mask(M)
    if not sp.any(): return np.zeros(0, int)
    hot = L > np.median(L[sp]) + POP_DB
    run = hot & (np.r_[hot[1:], False] | np.r_[False, hot[:-1]])  # a pop is 20-60 ms = 2+ frames; one hot frame is noise
    return np.where(run)[0]


def events(idx: np.ndarray, gap: int = 10) -> list[tuple[float, float]]:
    """pop frames -> (start s, end s) runs, frames closer than `gap` joined"""
    out: list[list[int]] = []
    for i in idx.tolist():
        if out and i - out[-1][1] <= gap: out[-1][1] = i
        else: out.append([i, i])
    return [(a * HOP / SR, (b + 1) * HOP / SR) for a, b in out]


def _smooth(x: np.ndarray, frames: int) -> np.ndarray:
    if frames <= 1 or len(x) < 2: return x
    k = np.hanning(frames + 2)[1:-1]; k /= k.sum()
    pad = frames // 2
    xp = np.pad(x, [(pad, pad)] + [(0, 0)] * (x.ndim - 1), mode="edge")
    if x.ndim == 1: return np.convolve(xp, k, mode="same")[pad:pad + len(x)]
    return np.stack([np.convolve(xp[:, j], k, mode="same")[pad:pad + len(x)] for j in range(x.shape[1])], 1)


def _windowed(v: np.ndarray, ok: np.ndarray, win_frames: int) -> np.ndarray:
    """mean of v over the speech frames (ok) of a centred window, per frame; no speech in the window -> nan"""
    v2 = np.where(ok[:, None] if v.ndim > 1 else ok, v, 0.0)
    c = np.cumsum(np.pad(v2, [(1, 0)] + [(0, 0)] * (v.ndim - 1)), axis=0)
    n = np.cumsum(np.pad(ok.astype(np.float64), (1, 0)))
    i = np.arange(len(v)); a = np.clip(i - win_frames // 2, 0, len(v)); b = np.clip(i + win_frames // 2 + 1, 0, len(v))
    cnt = (n[b] - n[a])
    s = c[b] - c[a]
    with np.errstate(invalid="ignore", divide="ignore"):
        return s / (cnt[:, None] if v.ndim > 1 else cnt)


def gains(L: np.ndarray, M: np.ndarray, B: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(pop_db per frame <= 0, tone_db frames x bands, level_db per frame), every curve smoothed and clamped"""
    sp = speech_mask(M)
    fps = SR / HOP
    if not sp.any():
        z = np.zeros(len(L), np.float32)
        return z, np.zeros_like(B), z
    lmed = float(np.median(L[sp]))
    pop = np.minimum(0.0, (lmed + POP_KEEP_DB) - L)
    hot = np.zeros(len(L), bool); hot[pops(L, M)] = True
    for d in range(1, POP_PAD + 1):  # the pop's edges too
        hot[d:] |= hot[:-d].copy(); hot[:-d] |= hot[d:].copy()
    pop = np.where(hot, pop, 0.0)
    pop = np.minimum(pop, _smooth(pop, 3))  # never less cut than measured on the pop itself, soft edges
    tw = _windowed(B, sp, int(TONE_WIN * fps))
    ref = np.nanmedian(tw[sp], axis=0)  # the median of the windowed curve itself: a steady voice gets 0 dB, not mean-vs-median bias
    tone = np.clip(ref[None, :] - tw, -TONE_MAX_DB, TONE_MAX_DB)
    tone = np.where(np.isnan(tone), 0.0, tone)
    tone = _smooth(tone, int(SMOOTH_S * fps))
    lw = _windowed(M, sp, int(LEVEL_WIN * fps))
    level = np.clip(float(np.nanmedian(lw[sp])) - lw, -LEVEL_MAX_DB, LEVEL_MAX_DB)
    level = np.where(np.isnan(level), 0.0, level)
    level = _smooth(level, int(SMOOTH_S * fps))
    return pop.astype(np.float32), tone.astype(np.float32), level.astype(np.float32)


def _bin_curves(sr: int = SR) -> tuple[np.ndarray, np.ndarray]:
    """per-bin weights: the pop shape (1 under POP_CUT_HZ, 0 from POP_FADE_HZ) and band interpolation (bins x bands)"""
    f = np.fft.rfftfreq(N, 1 / sr)
    popw = np.clip((POP_FADE_HZ - f) / (POP_FADE_HZ - POP_CUT_HZ), 0, 1)
    cen = np.sqrt(np.array(BANDS[:-1], float) * np.array(BANDS[1:], float))
    lf = np.log(np.maximum(f, 1.0))
    W = np.zeros((len(f), len(cen)))
    for j in range(len(cen)):
        e = np.zeros(len(cen)); e[j] = 1.0
        W[:, j] = np.interp(lf, np.log(cen), e)
    return popw.astype(np.float32), W.astype(np.float32)


def apply(y: np.ndarray, pop: np.ndarray, tone: np.ndarray, level: np.ndarray) -> np.ndarray:
    """y through the per-frame gains (frame j centred on sample j*HOP), chunked overlap-add; same length as y"""
    win = _window(); popw, W = _bin_curves()
    out = np.zeros(len(y) + N, np.float32); norm = np.zeros(len(y) + N, np.float32)
    pad = np.pad(y.astype(np.float32), (N // 2, N // 2))
    k = len(pop)
    step = int(CHUNK_S * SR / HOP)
    for c in range(0, k, step):
        js = np.arange(c, min(k, c + step))
        idx = np.arange(N)[None, :] + HOP * js[:, None]
        idx = idx[idx[:, -1] < len(pad)]; js = js[:len(idx)]
        X = np.fft.rfft(pad[idx] * win, axis=1)
        g_db = tone[js] @ W.T + level[js][:, None] + pop[js][:, None] * popw[None, :]
        X *= (10.0 ** (g_db / 20.0)).astype(np.float32)
        fr = np.fft.irfft(X, n=N, axis=1).astype(np.float32) * win
        np.add.at(out, idx.ravel(), fr.ravel())
        np.add.at(norm, idx.ravel(), np.broadcast_to(win * win, fr.shape).ravel())
    res = out[N // 2:N // 2 + len(y)] / np.maximum(norm[N // 2:N // 2 + len(y)], 1e-3)
    return res


def read(media: str) -> np.ndarray:
    """the sound of media as 48 kHz mono float32"""
    with tempfile.TemporaryDirectory(prefix="mic-repair-") as tmp:
        wav = os.path.join(tmp, "a.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", media, "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", wav],
                       check=True, timeout=3600)
        with wave.open(wav) as w:
            return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768.0


def write(path: str, y: np.ndarray) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


def repair(src: str, dst: str) -> dict:
    """dst = the repaired voice of src (48 kHz mono wav); returns what was done (pops before/after, gain ranges)"""
    y = read(src)
    L, M, B = frames_db(y)
    _, tone, level = gains(L, M, B)
    # two passes: tone and level first, then the pops found and lowered on that result against ITS speech median, the
    # measure the scan after the repair uses. One pass set a pop to the old median + POP_KEEP_DB and the level gain lifted
    # the same frames back over it (2026-12-17: 45 pops -> 11 left)
    z1 = apply(y, np.zeros(len(L), np.float32), tone, level)
    L1, M1, B1 = frames_db(z1)
    pop, _, _ = gains(L1, M1, B1)
    flat = np.zeros(len(L1), np.float32)
    z = apply(z1, pop, np.zeros_like(tone), flat)
    peak = float(np.max(np.abs(z))) if len(z) else 0.0
    if peak > 0.99: z *= 0.99 / peak  # headroom for the plan's loudnorm; never clipped
    write(dst, z)
    L2, M2, _ = frames_db(z)
    return {"pops_before": len(events(pops(L, M))), "pops_after": len(events(pops(L2, M2))),
            "tone_db": [round(float(tone.min()), 1), round(float(tone.max()), 1)], "level_db": [round(float(level.min()), 1), round(float(level.max()), 1)]}


GATE_PER_HOUR = limits.get("microphone", "pops_per_hour")  # over this many pops an hour the plan must repair the voice (a hand-held recording: ~118/h)
GATE_MIN_HOURS = 0.25  # the rate of a shorter recording is taken over 15 min: one pop in a 1-min short is no habit


def gate(plan_path: str) -> tuple[int, str]:
    """preflight: the plan's recording scanned for pops; many and no "voice_clean": "repair" -> (1, why); else (0, what)"""
    import json
    from pathlib import Path
    p = Path(plan_path); plan = json.loads(p.read_text(encoding="utf-8"))
    src = plan.get("src") or ""
    media = src if os.path.isabs(src) else str(p.parent / src)
    y = read(media); L, M, _ = frames_db(y); n = len(events(pops(L, M))); hours = len(y) / SR / 3600
    if not hours:  # nothing measured is no pass
        return 1, f"FAIL mic: {media} has no audio to scan"
    rate = n / max(hours, GATE_MIN_HOURS)
    what = f"{n} pops in {hours * 60:.0f} min ({rate:.0f}/h)"
    if rate > GATE_PER_HOUR and plan.get("voice_clean") != "repair":
        return 1, f"FAIL mic: {what} > {GATE_PER_HOUR:g}/h and the plan has no \"voice_clean\": \"repair\" (+ \"mic_raw\": why)"
    return 0, f"mic: {what}" + (", repaired in the render" if plan.get("voice_clean") == "repair" else "") + " OK"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="mic_repair: plosive pops out, tone and level held to the film median")
    ap.add_argument("src"); ap.add_argument("dst", nargs="?"); ap.add_argument("--scan", action="store_true")
    ap.add_argument("--gate", action="store_true", help="src = a plan json: FAIL when its recording pops and it does not repair")
    o = ap.parse_args(argv)
    if o.gate:
        rc, msg = gate(o.src); print(msg); return rc
    if o.scan or not o.dst:
        y = read(o.src); L, M, _ = frames_db(y); ev = events(pops(L, M))
        print(f"pops: {len(ev)}" + "".join(f"\n  {a:.2f}-{b:.2f}" for a, b in ev))
        return 0
    r = repair(o.src, o.dst)
    print(f"mic_repair: {o.dst}: pops {r['pops_before']} -> {r['pops_after']}, tone {r['tone_db']} dB, level {r['level_db']} dB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
