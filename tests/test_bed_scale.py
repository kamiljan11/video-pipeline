"""music/bed_scale.py: a generated bed is held to the music Kamil accepted (NOTES_LOG 192: "tragiczna muzyka ... skale porownania")."""
import importlib
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "music"))
bed_scale = importlib.import_module("bed_scale")  # music/ is on the path only at run time

SR = bed_scale.SR


def beat(seconds=20, per_s=4.0):
    """short decaying hits, per_s a second, over a quiet steady chord"""
    t = np.arange(int(seconds * SR)) / SR
    y = 0.02 * np.sin(2 * np.pi * 220 * t)
    hit = np.exp(-np.arange(int(0.08 * SR)) / (0.015 * SR)) * np.random.default_rng(1).standard_normal(int(0.08 * SR))
    for k in range(int(seconds * per_s)):
        i = int(k / per_s * SR); y[i:i + len(hit)] += 0.5 * hit[:len(y) - i]
    return y.astype(np.float32)


def wail(seconds=20):
    """a held tone that swells and falls every 8 s: the bed Kamil called "wycie jak w kosciele" """
    t = np.arange(int(seconds * SR)) / SR
    air = 0.003 * np.random.default_rng(2).standard_normal(len(t))  # a real recording is never a pure tone
    return ((0.01 + 0.5 * (0.5 - 0.5 * np.cos(2 * np.pi * t / 8)) ** 3) * np.sin(2 * np.pi * 180 * t) + air).astype(np.float32)


def test_a_beat_is_on_the_scale():
    f = bed_scale.feats(beat())
    assert 3.0 <= f["onsets_s"] <= 5.0 and f["dyn_db"] <= bed_scale.DYN_MAX, f
    assert bed_scale.problems(f) == []


def test_a_swelling_drone_is_off_the_scale():
    f = bed_scale.feats(wail())
    bad = bed_scale.problems(f)
    assert f["onsets_s"] < bed_scale.ONSETS_MIN and f["dyn_db"] > bed_scale.DYN_MAX, f
    assert any("drone" in b for b in bad) and any("swells" in b for b in bad), bad


def test_each_part_of_a_long_bed_is_judged(tmp_path, monkeypatch):
    parts = {0.0: beat(), 110.0: wail()}  # the part after the join at 1:40 is the drone
    monkeypatch.setattr(bed_scale, "load", lambda path, seconds=bed_scale.WINDOW_S, skip=0.0: parts[skip])
    bad = bed_scale.bed_problems("music.wav", [100.0])
    assert bad and all(b.startswith("part 2 of the bed (1:50)") for b in bad), bad
    assert bed_scale.bed_problems("music.wav") == []


def test_the_beds_own_fade_out_is_no_swell(tmp_path, monkeypatch):  # 2026-12-18: 31.4 dB from the fade alone
    ace_bed = importlib.import_module("ace_bed")
    assert bed_scale.FADE_TAIL_S == ace_bed.FADE_S  # the tail left out is the fade ace_bed puts on
    y = beat(35).copy()
    n = int(ace_bed.FADE_S * SR); y[-n:] *= np.linspace(1.0, 0.0, n) ** 4  # the fade-out, down to silence
    monkeypatch.setattr(bed_scale, "load", lambda path, seconds=bed_scale.WINDOW_S, skip=0.0: y)
    assert bed_scale.bed_problems("music.wav") == []
    early = beat(35).copy(); early[int(29 * SR):] = 1e-5  # the music stops 6 s before the end: still a swing
    monkeypatch.setattr(bed_scale, "load", lambda path, seconds=bed_scale.WINDOW_S, skip=0.0: early)
    assert any("swells" in b for b in bed_scale.bed_problems("music.wav"))
