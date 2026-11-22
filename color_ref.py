"""color_ref.py <work> <plan.json>: hold the colour of the room still while the phone changes its exposure and white balance.

Kamil 2026-11-22: "barwy kolorow tez powinienes pilnowac ujednolicona", "tutaj sie paleta barw zmienia to blad 2:02".
Measured on the Dworak podcast: the phone moves its exposure (wall 151 -> 156 grey in 1.5 s) and white balance (R/B 1.044
-> 1.035 -> 1.041) while nothing in the room changes; a cut from the wide shot to a single then jumps and drifts.

How: the wall behind the people (style/color_ref.json "box", fractions of the frame: nobody stands there) is the reference.
Its mean R, G, B is read SAMPLE times a second over the whole recording, smoothed over SMOOTH_S, and every channel gets a
gain that brings it back to the wall's median over the recording (clamped to 1 +- "max_gain"). assemble.py applies the
gains piece by piece with a colorchannelmixer that sendcmd updates every STEP_S seconds (changes of < 0.3 % per step).
The answer is kept in <work>/color_ref.json per recording (kind.key: size + mtime), so a second run reads it.
A plan with "color_ref": false is not measured (a recording with no still background: the box would follow people).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

import kind

ROOT = Path(__file__).resolve().parent
CFG = ROOT / "style" / "color_ref.json"
W, H = 64, 36
STEP_S = 0.2


def load_cfg(path: Path = CFG) -> dict:
    c = {k: v for k, v in json.loads(path.read_text()).items() if not k.startswith("_")}
    b = c.get("box")
    if not (isinstance(b, list) and len(b) == 4 and 0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1):
        raise SystemExit(f"color_ref: {path} \"box\" = [x0, y0, x1, y1] fractions of the frame, got {b!r}")
    if not (0 < c.get("max_gain", 0) < 0.5 and c.get("sample", 0) > 0 and c.get("smooth_s", 0) > 0):
        raise SystemExit(f"color_ref: {path} needs 0 < max_gain < 0.5, sample > 0, smooth_s > 0, got {c}")
    return c


def box_means(frames: np.ndarray, box: list[float]) -> np.ndarray:
    """[n, H, W, 3] RGB -> [n, 3] mean of the box"""
    x0, y0, x1, y1 = int(box[0] * W), int(box[1] * H), max(int(box[2] * W), int(box[0] * W) + 1), max(int(box[3] * H), int(box[1] * H) + 1)
    return frames[:, y0:y1, x0:x1].reshape(len(frames), -1, 3).mean(axis=1)


def smooth(x: np.ndarray, n: int) -> np.ndarray:
    """a running median over n samples (a person's hand through the box for a moment does not count), then a running mean"""
    if n <= 1 or len(x) < 3: return x
    h = n // 2; pad = np.pad(x, ((h, h), (0, 0)), mode="edge")
    med = np.stack([np.median(pad[i:i + n], axis=0) for i in range(len(x))])
    pad = np.pad(med, ((h, h), (0, 0)), mode="edge")
    k = np.ones(n) / n
    return np.stack([np.convolve(pad[:, c], k, mode="valid")[:len(x)] for c in range(3)], axis=1)


def gains(means: np.ndarray, sample: float, smooth_s: float, max_gain: float) -> np.ndarray:
    """[n, 3] box means -> [n, 3] gains that bring the smoothed box to its median over the recording"""
    s = smooth(means, max(1, round(smooth_s * sample)))
    ref = np.median(means, axis=0)
    return np.clip(ref / np.maximum(s, 1e-3), 1 - max_gain, 1 + max_gain)


def at(g: dict, t: float) -> list[float]:
    """the gains at recording second t (linear between samples)"""
    ts = np.asarray(g["t"]); v = np.asarray(g["gain"])
    return [float(np.interp(t, ts, v[:, c])) for c in range(3)]


def commands(g: dict, t_in: float, dur: float) -> tuple[list[float], str]:
    """(gains at the piece's first frame, sendcmd text for the piece: local time -> new gains every STEP_S)"""
    first = at(g, t_in); lines = []
    for k in range(1, int(dur / STEP_S) + 1):
        r, gg, b = at(g, t_in + k * STEP_S)
        lines.append(f"{k * STEP_S:.2f} colorchannelmixer rr {r:.4f}, colorchannelmixer gg {gg:.4f}, colorchannelmixer bb {b:.4f};")
    return first, "\n".join(lines) + "\n"


def measure(src: Path, cfg: dict) -> dict:
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(src), "-an", "-vf",
                        f"fps={cfg['sample']},scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, check=False, timeout=4 * 3600)
    if r.returncode != 0: raise SystemExit(f"color_ref: ffmpeg could not read {src}: {r.stderr.decode(errors='replace')[-200:]}")
    fr = np.frombuffer(r.stdout, np.uint8).reshape(-1, H, W, 3).astype(np.float32)
    m = box_means(fr, cfg["box"])
    g = gains(m, cfg["sample"], cfg["smooth_s"], cfg["max_gain"])
    return {"t": [round(i / cfg["sample"], 3) for i in range(len(m))], "gain": np.round(g, 4).tolist(),
            "box_rgb_median": np.round(np.median(m, axis=0), 2).tolist(), "box": cfg["box"],
            "spread": {"luma_sd": round(float(m.mean(axis=1).std()), 2), "rb_sd": round(float((m[:, 0] / np.maximum(m[:, 2], 1e-3)).std()), 4)}}


def main(argv: list[str]) -> int:
    if len(argv) != 2: print(__doc__, file=sys.stderr); return 2
    work = Path(argv[0]); plan = json.loads((work / argv[1]).read_text())
    if plan.get("color_ref") is False: print("color_ref: off (plan)"); return 0
    out, key = work / "color_ref.json", kind.key(work, plan)
    old = json.loads(out.read_text()) if out.is_file() else {}
    if (old.get("sources") or {}).get(plan["src"], {}).get("key") == key: print(f"color_ref: cached ({out.name})"); return 0
    cfg = load_cfg()
    e = {**measure(work / plan["src"], cfg), "key": key}
    m = old if isinstance(old.get("sources"), dict) else {"sources": {}}
    m["sources"][plan["src"]] = e
    tmp = out.with_suffix(".json.tmp"); tmp.write_text(json.dumps(m) + "\n"); os.replace(tmp, out)
    g = np.asarray(e["gain"])
    print(f"color_ref: {len(e['t'])} samples, wall spread luma sd {e['spread']['luma_sd']}, R/B sd {e['spread']['rb_sd']}; "
          f"gains R {g[:, 0].min():.3f}-{g[:, 0].max():.3f}, G {g[:, 1].min():.3f}-{g[:, 1].max():.3f}, B {g[:, 2].min():.3f}-{g[:, 2].max():.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
