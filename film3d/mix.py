"""Voice, effects and music into one track: the music steps back under the voice, the whole is set to one loudness.

The loudness is measured and corrected with one gain for the whole film. A single dynamic loudness pass makes clips this short about 2 LU
too quiet, and it pumps the music between the sentences.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

from film3d.wav import SR, write

LUFS, PEAK_DB = -14.8, -1.5      # loudness and highest true peak of the finished film
MUSIC_DB = -19.0                 # the bed before it steps back under the voice (a bed file is at about -15 LUFS)
TIMEOUT_S = 600


def pad_music(seconds: float) -> np.ndarray:
    """a slow chord made of sines: a stand-in, asked for with "music": "synth" """
    t = np.arange(round(seconds * SR)) / SR
    y = sum(np.sin(2 * np.pi * f * t + k) * (0.6 + 0.4 * np.sin(2 * np.pi * t / (7 + 2 * k))) for k, f in enumerate((110, 164.8, 220, 277.2)))
    return 0.25 * y / np.abs(y).max()


def measure(path: Path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
                        f"loudnorm=I={LUFS}:TP={PEAK_DB}:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, check=True, timeout=TIMEOUT_S)
    return json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])


def mix(voice: Path, effects: np.ndarray, music: Path | None, out: Path, seconds: float) -> dict:
    fx, raw = out.with_name("effects.wav"), out.with_name("mix.raw.wav")
    write(fx, effects)
    inputs, fade = ["-i", str(voice), "-i", str(fx)], f"afade=t=out:st={max(0.0, seconds - 1.2):.3f}:d=1.2"
    graph = "[0:a]asplit=2[v][key];[1:a]anull[fx];"
    if music:
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        graph += (f"[2:a]aresample={SR},aformat=channel_layouts=mono,volume={MUSIC_DB}dB,atrim=0:{seconds:.4f},{fade}[bed];"
                  "[bed][key]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=350[low];[v][fx][low]amix=inputs=3:normalize=0[o]")
    else:
        graph += "[key]anullsink;[v][fx]amix=inputs=2:normalize=0[o]"
    end = f"atrim=0:{seconds:.4f},apad=whole_dur={seconds:.4f}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", f"{graph};[o]{end}[out]", "-map", "[out]",
                    "-ar", str(SR), "-c:a", "pcm_f32le", str(raw)], check=True, timeout=TIMEOUT_S)
    loudness = float(measure(raw)["input_i"])
    if not np.isfinite(loudness):
        raise ValueError("the mix is silent")
    limit = 10 ** ((PEAK_DB - 0.5) / 20)
    gain, m = LUFS - loudness, {}
    for _ in range(3):                             # holding back the peaks costs some loudness: measure again and give it back
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af",
                        f"volume={gain:.2f}dB,alimiter=limit={limit:.4f}:attack=1:release=50:level=false:latency=1,aresample={SR},{end}",
                        "-c:a", "pcm_s16le", str(out)], check=True, timeout=TIMEOUT_S)
        m = measure(out)
        if abs(LUFS - float(m["input_i"])) < 0.3:
            break
        gain += LUFS - float(m["input_i"])
    raw.unlink()
    return {"lufs": float(m["input_i"]), "true_peak_db": float(m["input_tp"])}
