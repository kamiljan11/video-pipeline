"""color_ref.py <work> <plan.json>: hold the colour of the room still while the phone changes its exposure and white balance.

Kamil 2026-11-22: "barwy kolorow tez powinienes pilnowac ujednolicona", "tutaj sie paleta barw zmienia to blad 2:02".
Measured on the Dworak podcast: the phone moves its exposure (wall 151 -> 156 grey in 1.5 s) and white balance (R/B 1.044
-> 1.035 -> 1.041) while nothing in the room changes; a cut from the wide shot to a single then jumps and drifts.

How: the wall behind the people (style/color_ref.json "box", fractions of the frame: nobody stands there) is the reference.
Its mean R, G, B is read SAMPLE times a second over the whole recording, smoothed over SMOOTH_S, and brought back to the
wall's median over "ref_s" around it: one exposure factor (1 +- "max_gain") times a white balance per channel (1 +- "max_wb"). assemble.py applies the
gains piece by piece with a colorchannelmixer that sendcmd updates every STEP_S seconds (changes of < 0.3 % per step).
The answer is kept in <work>/color_ref.json per recording (kind.key: size + mtime), so a second run reads it.
A plan with "color_ref": false is not measured (a recording with no still background: the box would follow people).
"""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

import edl_guard
import kind

ROOT = Path(__file__).resolve().parent
CFG = ROOT / "style" / "color_ref.json"
W, H = 64, 36
STEP_S = 0.2


def load_cfg(path: Path = CFG) -> dict:
    return load_cfg_from(json.loads(path.read_text()), str(path))


def load_cfg_from(raw: dict, where: str = "plan") -> dict:
    c = {k: v for k, v in raw.items() if not k.startswith("_")}
    path = where  # named in the messages below
    b = c.get("box")
    if not (isinstance(b, list) and len(b) == 4 and 0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1):
        raise SystemExit(f"color_ref: {path} \"box\" = [x0, y0, x1, y1] fractions of the frame, got {b!r}")
    if not (0 < c.get("max_gain", 0) < 0.5 and c.get("sample", 0) > 0 and c.get("smooth_s", 0) > 0
            and 0 < c.get("max_wb", 0) < 0.2 and c.get("ref_s", 0) >= c.get("smooth_s", 0) * 4):
        raise SystemExit(f"color_ref: {path} needs 0 < max_gain < 0.5, 0 < max_wb < 0.2, sample > 0, smooth_s > 0, ref_s >= 4 x smooth_s, got {c}")
    return c


STILL_MAX = 4.0  # median grey change of the box between two reads: above it something moves there (a person), not a wall


def cache_key(work: Path, plan: dict, cfg: dict) -> dict:
    """the recording (kind.key) and every setting the gains depend on: a new box or smoothing measures again"""
    return {**kind.key(work, plan), "cfg": {k: cfg[k] for k in ("box", "sample", "smooth_s", "max_gain", "max_wb", "ref_s")}}


def settings(plan: dict, path: Path = CFG) -> dict:
    """style/color_ref.json, the plan's own "color_ref": {"box": [...]} on top (another room, another wall)"""
    cfg = load_cfg(path)
    over = plan.get("color_ref")
    if isinstance(over, dict):
        if set(over) - {"box"}: raise SystemExit(f"color_ref: the plan may set only \"box\", got {sorted(over)}")
        cfg = load_cfg_from({**cfg, "box": over["box"]})
    elif over not in (None, True): raise SystemExit(f"color_ref: the plan key is true, false or {{\"box\": [x0, y0, x1, y1]}}, got {over!r}")
    return cfg


def current(work: Path, plan: dict) -> dict | None:
    """the gains of this recording measured with today's settings, else None (stale, off or never measured)"""
    f = work / "color_ref.json"
    if plan.get("color_ref") is False or not f.is_file(): return None
    e = (json.loads(f.read_text()).get("sources") or {}).get(plan["src"])
    return e if e and e.get("gain") and e.get("key") == cache_key(work, plan, settings(plan)) else None


def box_means(frames: np.ndarray, box: list[float]) -> np.ndarray:
    """[n, H, W, 3] RGB -> [n, 3] mean of the box"""
    x0, y0, x1, y1 = int(box[0] * W), int(box[1] * H), max(int(box[2] * W), int(box[0] * W) + 1), max(int(box[3] * H), int(box[1] * H) + 1)
    return frames[:, y0:y1, x0:x1].reshape(len(frames), -1, 3).mean(axis=1)


def still_change(frames: np.ndarray, box: list[float]) -> float:
    """median over reads of the box's mean absolute grey change from the read before, after taking out the box's own
    mean (an exposure step moves every pixel alike and is what we correct; a person moves some pixels)"""
    x0, y0, x1, y1 = int(box[0] * W), int(box[1] * H), max(int(box[2] * W), int(box[0] * W) + 1), max(int(box[3] * H), int(box[1] * H) + 1)
    g = frames[:, y0:y1, x0:x1].mean(axis=3)
    if len(g) < 2: return 0.0
    g = g - g.mean(axis=(1, 2), keepdims=True)
    return float(np.median(np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))))


def smooth(x: np.ndarray, n: int) -> np.ndarray:
    """a running median over n samples (a person's hand through the box for a moment does not count), then a running mean"""
    if n <= 1 or len(x) < 3: return x
    h = n // 2; pad = np.pad(x, ((h, h), (0, 0)), mode="edge")
    med = np.stack([np.median(pad[i:i + n], axis=0) for i in range(len(x))])
    pad = np.pad(med, ((h, h), (0, 0)), mode="edge")
    k = np.ones(n) / n
    return np.stack([np.convolve(pad[:, c], k, mode="valid")[:len(x)] for c in range(3)], axis=1)


def local_ref(means: np.ndarray, n: int) -> np.ndarray:
    """[k, 3] the running median of the box over n samples (centred), on a grid of n/10 and interpolated between: the wall
    as the slow light of the room leaves it (daylight over 30 min: +17 % on the Dworak recording), the reference a jump is
    taken back to"""
    if len(means) <= n: return np.repeat(np.median(means, axis=0)[None], len(means), axis=0)
    step = max(1, n // 10); h = n // 2; idx = np.arange(0, len(means), step)
    med = np.stack([np.median(means[max(0, i - h):i + h + 1], axis=0) for i in idx])
    return np.stack([np.interp(np.arange(len(means)), idx, med[:, c]) for c in range(3)], axis=1)


def gains(means: np.ndarray, sample: float, smooth_s: float, max_gain: float, max_wb: float = 0.04, ref_s: float = 0.0) -> np.ndarray:
    """[n, 3] box means -> [n, 3] gains that bring the smoothed box to its reference: the median over ref_s around it (0 =
    the whole recording). Exposure (one factor, the mean of the three) and white balance (each channel over it) are
    clamped apart: a clamp per channel broke the ratio when the exposure reached it (G and B at -12 %, R not: dry5 2:02)."""
    s = smooth(means, max(1, round(smooth_s * sample)))
    ref = local_ref(means, max(3, round(ref_s * sample))) if ref_s > 0 else np.median(means, axis=0)[None]
    g = ref / np.maximum(s, 1e-3)
    expo = g.mean(axis=1, keepdims=True)
    wb = np.clip(g / expo, 1 - max_wb, 1 + max_wb)
    return np.clip(expo, 1 - max_gain, 1 + max_gain) * wb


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


def chain(first: list[float], cmds: str, cmd_file: str | None) -> str:
    """the filter text before a piece's own chain: the gains at its first frame, moved by sendcmd when the piece is long
    enough to have steps (a piece under STEP_S has none, and sendcmd with an empty file stops ffmpeg: dry5 2026-11-22,
    a 0.133 s piece at 1448.77 s)"""
    mix = f"colorchannelmixer=rr={first[0]:.4f}:gg={first[1]:.4f}:bb={first[2]:.4f},"
    return f"sendcmd=f='{cmd_file}',{mix}" if cmds.strip() and cmd_file else mix


def measure(src: Path, cfg: dict) -> dict:
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(src), "-an", "-vf",
                        f"fps={cfg['sample']},scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, check=False, timeout=4 * 3600)
    if r.returncode != 0: raise SystemExit(f"color_ref: ffmpeg could not read {src}: {r.stderr.decode(errors='replace')[-200:]}")
    fr = np.frombuffer(r.stdout, np.uint8).reshape(-1, H, W, 3).astype(np.float32)
    if len(fr) < 2: raise SystemExit(f"color_ref: {src}: ffmpeg gave {len(fr)} frame(s), nothing measured (nothing cached)")
    m = box_means(fr, cfg["box"])
    move = still_change(fr, cfg["box"])
    if move > STILL_MAX:  # people in the box: holding it still would pump the picture with every move
        return {"off": f"box {cfg['box']} is not still (median change {move:.1f} > {STILL_MAX}): set the plan's \"color_ref\": {{\"box\": ...}} on a bare wall", "box": cfg["box"]}
    g = gains(m, cfg["sample"], cfg["smooth_s"], cfg["max_gain"], cfg["max_wb"], cfg["ref_s"])
    return {"t": [round(i / cfg["sample"], 3) for i in range(len(m))], "gain": np.round(g, 4).tolist(),
            "means": np.round(m, 2).tolist(),  # the readings: a change of the settings recomputes without a new 20 min decode
            "box_rgb_median": np.round(np.median(m, axis=0), 2).tolist(), "box": cfg["box"],
            "spread": {"luma_sd": round(float(m.mean(axis=1).std()), 2), "rb_sd": round(float((m[:, 0] / np.maximum(m[:, 2], 1e-3)).std()), 4)}}


def main(argv: list[str]) -> int:
    if len(argv) != 2: print(__doc__, file=sys.stderr); return 2
    work = Path(argv[0]); plan = json.loads((work / argv[1]).read_text())
    if plan.get("color_ref") is False: print("color_ref: off (plan)"); return 0
    if not isinstance(plan.get("src"), str) or edl_guard.PROTOCOL.match(plan["src"]):  # ADR-0006: a plan never names an ffmpeg protocol
        raise SystemExit(f"color_ref: plan src must be a file in the work folder, got {plan.get('src')!r}")
    cfg = settings(plan)
    out, key = work / "color_ref.json", cache_key(work, plan, cfg)
    old = json.loads(out.read_text()) if out.is_file() else {}
    prev = (old.get("sources") or {}).get(plan["src"], {})
    if prev.get("key") == key: print(f"color_ref: cached ({out.name})"); return 0
    pk = prev.get("key") or {}
    if prev.get("means") and {k: v for k, v in pk.items() if k != "cfg"} == {k: v for k, v in key.items() if k != "cfg"} \
            and all((pk.get("cfg") or {}).get(k) == cfg[k] for k in ("box", "sample")):  # same readings: new settings only
        m = np.asarray(prev["means"], np.float32)
        e = {**prev, "gain": np.round(gains(m, cfg["sample"], cfg["smooth_s"], cfg["max_gain"], cfg["max_wb"], cfg["ref_s"]), 4).tolist(), "key": key}
        print("color_ref: gains recomputed from the stored readings (no decode)")
    else:
        e = {**measure(work / plan["src"], cfg), "key": key}
    with open(out.with_name(out.name + ".lock"), "w") as lock:  # the long and a short of one folder at once
        fcntl.flock(lock, fcntl.LOCK_EX)
        m = json.loads(out.read_text()) if out.is_file() else {}
        if not isinstance(m.get("sources"), dict): m = {"sources": {}}
        m["sources"][plan["src"]] = e
        tmp = out.with_name(f"{out.name}.{os.getpid()}.tmp"); tmp.write_text(json.dumps(m) + "\n"); os.replace(tmp, out)
    if "off" in e: print(f"WARN color_ref: {e['off']} -> picture as recorded"); return 0
    g = np.asarray(e["gain"])
    print(f"color_ref: {len(e['t'])} samples, wall spread luma sd {e['spread']['luma_sd']}, R/B sd {e['spread']['rb_sd']}; "
          f"gains R {g[:, 0].min():.3f}-{g[:, 0].max():.3f}, G {g[:, 1].min():.3f}-{g[:, 1].max():.3f}, B {g[:, 2].min():.3f}-{g[:, 2].max():.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
