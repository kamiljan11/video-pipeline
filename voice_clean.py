"""voice_clean: the voice of the rough cut through DeepFilterNet before the voice chain (plan/EDL "voice_clean": "dfn").

Kamil 2026-11-14 after the fragment test: "audio mikrofon ... zeby byl dzwiek jak studyjny" -> "wybierz se najlepszy".
Measured on two 30 s pieces of the 2026-11-04 recording (TorchAudio-SQUIM, no reference; raw microphone PESQ 3.80 / 3.74):
the old chain (afftdn + acompressor + loudnorm) 3.02 / 3.02, DeepFilterNet + highpass + loudnorm 3.77 / 3.72, the same with
acompressor ratio 3: 3.52 / 3.37; Resemble Enhance 2.43 and ~28 min per 4 min of film on this CPU. afftdn and the
compressor both lowered the score, the loudness range stayed the same without them (2.4 / 3.5 LU against 2.2 / 3.4).
So a film with voice_clean "dfn" sets "audio" to a chain without afftdn and acompressor (plan data, edl_guard checks it).

The binary is the author's static release build (github.com/Rikorose/DeepFilterNet v0.5.6, MIT / Apache-2.0), not in the
repo: VP_DEEP_FILTER or ~/.local/share/vp-voice/dfn/deep-filter. A missing binary stops the render with its path named;
there is no silent fall back to the uncleaned voice. -D takes the model's own delay back, sync_check measures the result.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

DEFAULT_BIN = Path.home() / ".local/share/vp-voice/dfn/deep-filter"
CHAIN = "highpass=f=70,loudnorm=I=-14:TP=-1.0:LRA=9"  # assemble.py's default voice chain (loudness only), also behind DeepFilterNet
# Kamil 2026-12-05 (NOTES_LOG 121): "mikrofon już ma usuwanie szumów, boostowanie jakości daje efekt odwrotny". Measured
# 2026-11-14 (above): the raw microphone scored best (3.80 / 3.74), every cleaner lowered it. So a voice is not cleaned,
# compressed or equalised unless the EDL says the microphone was raw ("mic_raw": the reason, edl_guard checks it).
ENHANCE = frozenset({"afftdn", "anlmdn", "acompressor", "agate", "deesser", "dynaudnorm", "equalizer"})
# The rough cut's sound has small holes between its pieces (each piece's sound ends a fraction of a ms before the next
# one's timestamp). A wav has no timestamps: written as it comes, the holes close and the voice runs ahead of the picture,
# more with every cut. Whole long 2026-11-14, 338 pieces: the wav 37 ms shorter than the track, lip_check "voice before
# the lips by 22 ms (median)", 39 ms at the end of the film. So the holes are filled with silence on the way out.
KEEP_TIME = "aresample=async=1:min_hard_comp=0.00005:first_pts=0"


def binary() -> Path:
    return Path(os.environ.get("VP_DEEP_FILTER") or DEFAULT_BIN)


def clean(media: str, dst: str) -> str:
    """dst = the sound of `media` (48 kHz wav) through deep-filter; returns dst. Raises SystemExit with the reason."""
    exe = binary()
    if not (exe.is_file() and os.access(exe, os.X_OK)):
        raise SystemExit(f"voice_clean: no DeepFilterNet binary at {exe} (set VP_DEEP_FILTER, or drop \"voice_clean\" from the plan)")
    with tempfile.TemporaryDirectory(prefix="voice-clean-") as tmp:
        raw, outdir = os.path.join(tmp, "voice.wav"), os.path.join(tmp, "out")
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", media, "-vn", "-af", KEEP_TIME, "-ar", "48000", "-c:a", "pcm_s16le", raw], check=True, timeout=3600)
            subprocess.run([str(exe), "-D", "-o", outdir, raw], check=True, capture_output=True, timeout=7200)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
            err = getattr(e, "stderr", b"") or b""
            raise SystemExit(f"voice_clean: FAILED on {media}: {e} {err[-400:].decode('utf-8', 'replace')}") from e
        made = Path(outdir, "voice.wav")
        if not made.is_file() or made.stat().st_size < 1000:
            raise SystemExit(f"voice_clean: {exe} wrote no sound for {media}")
        shutil.move(str(made), dst)
    return dst


POPS_LEFT = 0.1  # mic_repair: the pops still found after the repair, as a share of those before (and never more than 2)


def repair(media: str, dst: str) -> str:
    """dst = the sound of `media` through mic_repair (pops lowered, tone and level held to the film's median); returns dst.
    The render stops when the repaired voice still has pops (more than POPS_LEFT of them and more than 2): Kamil 2026-12-16
    "czy jest bramka, co mi sprawdzi czy pluję do mikrofonu i to naprawi?"."""
    import mic_repair
    with tempfile.TemporaryDirectory(prefix="voice-repair-") as tmp:
        raw = os.path.join(tmp, "voice.wav")  # the rough cut's holes filled first (KEEP_TIME), as for DeepFilterNet
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", media, "-vn", "-af", KEEP_TIME, "-ar", "48000", "-c:a", "pcm_s16le", raw], check=True, timeout=3600)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
            raise SystemExit(f"voice_clean repair: FAILED reading {media}: {e}") from e
        r = mic_repair.repair(raw, dst)
    print(f"voice_clean repair: pops {r['pops_before']} -> {r['pops_after']}, tone {r['tone_db']} dB, level {r['level_db']} dB", flush=True)
    if r["pops_after"] > max(2, POPS_LEFT * r["pops_before"]):
        raise SystemExit(f"voice_clean repair: {r['pops_after']} pops left of {r['pops_before']} in {media} (mic_repair.py --scan {dst})")
    return dst
