"""music/bed_quality.py: a bed's production against the music under the reference channels (NOTES_LOG 215)."""
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "music"))
bq = importlib.import_module("bed_quality")  # music/ is on the path only at run time
FIX = json.loads((ROOT / "tests" / "fixtures" / "bed_quality_beds.json").read_text())
SR = bq.SR


def test_the_stored_scale_holds_its_date_its_rows_and_its_judged_measures():
    ref = bq.refs()
    assert ref["n"] == len(ref["references"]) >= 5 and ref["built"]
    assert ref["scale"] == bq.scale(ref["references"])  # the scale is its own rows, not typed by hand
    assert ref["channels"] == len({r["channel"] for r in ref["references"]})
    # judged = what the mix-and-separate path keeps, never the level under a voice nor the redundant low/mid pair
    assert ref["judged"] == bq.judged_of(ref["transfer"])
    assert not {"lufs_i", "true_peak", "low_db", "mid_db"} & set(ref["judged"])
    assert len(ref["calibration"]) >= 2 and len(ref["judged"]) >= bq.FAIL_MIN


def test_five_real_beds_judged_as_measured():
    """the numbers measured on five generated beds: short D is bass-light and wider than the references (tilt and width off:
    FAIL), so is short C; short A is off in one measure only (tilt): OK; short B sits inside; the long's bed opens inside
    and from 10:00 is bass-heavy and narrow (FAIL)"""
    ref = bq.refs()
    got = {}
    for b in FIX["beds"]:
        why = bq.judge(b["measures"], ref["scale"], ref["judged"])
        assert (len(why) >= bq.FAIL_MIN) == b["fail"], (b["bed"], why)
        got[(b["bed"], b["at"])] = why
    light = got[("short D", 0.0)]
    assert len(light) == 2 and any(w.startswith("tilt_db") and "under p10" in w for w in light) and any(w.startswith("width_db") and "over p90" in w for w in light)
    assert [w.split()[0] for w in got[("short A", 0.0)]] == ["tilt_db"]
    assert got[("short B", 0.0)] == []
    assert got[("long", 0.0)] == []
    long10 = got[("long", 600.0)]
    assert any(w.startswith("tilt_db") and "over p90" in w for w in long10) and any(w.startswith("width_db") and "under p10" in w for w in long10)


def test_the_level_alone_never_fails_a_bed():
    """a bed 20 dB louder or quieter than the stems is not worse produced: only judged measures count"""
    ref = bq.refs()
    mid = {k: v["p50"] for k, v in ref["scale"].items()}
    assert bq.judge({**mid, "lufs_i": -5.0, "true_peak": 0.0, "lra": 30.0, "crest_db": 3.0, "high_db": -60.0}, ref["scale"], ref["judged"]) == []


def tone(freq, seconds=4.0, amp=0.3):
    t = np.arange(int(seconds * SR)) / SR
    return amp * np.sin(2 * np.pi * freq * t)


def test_shape_reads_balance_and_width():
    bass = np.stack([tone(80), tone(80)], 1)  # mono bass: all low, no side
    s = bq.shape(bass.astype(np.float32))
    assert s["tilt_db"] > 30 and s["width_db"] == bq.WIDTH_FLOOR
    rng = np.random.default_rng(3)
    wide = np.stack([tone(1000) + 0.1 * rng.standard_normal(4 * SR), -tone(1000) + 0.1 * rng.standard_normal(4 * SR)], 1)
    w = bq.shape(wide.astype(np.float32))
    assert w["tilt_db"] < -10 and w["width_db"] > 5  # out of phase: side over mid
    assert 2.5 < bq.shape(np.stack([tone(440), tone(440)], 1).astype(np.float32))["crest_db"] < 3.5  # a sine: peak/RMS = 3 dB


def test_windows_cover_joins_and_a_long_bed(monkeypatch):
    class R: stdout = "1260.0"
    monkeypatch.setattr(bq.subprocess, "run", lambda *a, **k: R())
    assert bq.windows("music.wav", [100.0]) == [0.0, 110.0, 300.0, 600.0, 900.0, 1200.0]
    R.stdout = "47.0"
    assert bq.windows("music.wav") == [0.0]


def test_a_failing_window_is_named_with_its_time(monkeypatch):
    ref = bq.refs()
    good = {k: v["p50"] for k, v in ref["scale"].items()}
    bad = {**good, **{k: ref["scale"][k]["p90"] + 5 for k in ref["judged"]}}
    monkeypatch.setattr(bq, "windows", lambda path, joins=(): [0.0, 300.0])
    monkeypatch.setattr(bq, "measure", lambda path, skip=0.0, seconds=bq.WINDOW_S: bad if skip == 300.0 else good)
    out = bq.bed_problems("music.wav")
    assert len(out) == 1 and out[0].startswith("5:00:") and "off the reference scale" in out[0], out


def test_a_scale_of_ones_own_references_keeps_numbers_only(tmp_path, monkeypatch):
    """--build-refs: a stranger's folder of separated videos and two calibration mixes becomes a scale without a path, an id or a
    channel's name in it, and the gate reads it"""
    refs_dir, cal = tmp_path / "refs", tmp_path / "cal"
    cal.mkdir()
    for i in range(6):
        vid = f"private-channel-{i % 2}__video{i}"
        stem = refs_dir / "sep/htdemucs" / vid / "no_vocals.wav"
        stem.parent.mkdir(parents=True); stem.touch()
        (refs_dir / f"{vid}.json").write_text(json.dumps({"id": vid, "channel": f"private-channel-{i % 2}", "music_frac": 0.9}))
    for name in ("a", "b"):
        stem = refs_dir / f"sep/htdemucs/mix__{name}/no_vocals.wav"
        stem.parent.mkdir(parents=True); stem.touch(); (cal / f"{name}.bed.wav").touch()
        (refs_dir / f"mix__{name}.json").write_text(json.dumps({"id": f"mix__{name}"}))
    monkeypatch.setattr(bq, "measure", lambda path, skip=0.0, seconds=bq.WINDOW_S: dict.fromkeys(bq.MEASURES, 1.0 + len(path) % 3 / 10))
    out = tmp_path / "scale.json"
    assert bq.build_refs(str(out), str(refs_dir), str(cal)) == 0
    text = out.read_text()
    assert "private" not in text and str(tmp_path) not in text and "video" not in json.dumps(json.loads(text)["references"])
    got = bq.refs(out)
    assert got["n"] == 6 and got["channels"] == 2 and len(got["calibration"]) == 2 and "tilt_db" in got["judged"]


def test_make_beds_stops_on_a_badly_made_bed_and_says_what_it_lets_through(tmp_path):
    """the film's own step, with a bed from the model's cache: kicks in mono, all bass and no width"""
    ace = importlib.import_module("ace_bed")
    eng = {"name": "ace", "device": "cpu", "caption": "light tech hip hop, soft kick, muted plucks, steady groove, clean mix", "bpm": 120, "key": "D minor", "seed": 1}
    part = ace.parts(ace.request(eng, 13.0))[0]
    run, raw = ace.to_generate(part, True, exists=lambda p: False)
    t = np.arange(int(run["seconds"] * SR)) / SR
    kick = (0.2 + 0.7 * np.exp(-14 * (t % 0.5))) * np.sin(2 * np.pi * 70 * t)
    (tmp_path / "cache").mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", str(tmp_path / "cache" / raw.name)],
                   input=np.stack([kick, kick], 1).astype(np.float32).tobytes(), check=True)
    (tmp_path / "ace/.venv/bin").mkdir(parents=True); (tmp_path / "ace/.venv/bin/python").symlink_to(sys.executable)
    (tmp_path / "edl.json").write_text(json.dumps({"segments": [{"src": "A", "in": 0.0, "out": 12.0, "zoom": 1.0}], "overlays": [], "sfx_source": "synth", "music_engine": eng}))

    def beds(**env):
        return subprocess.run([sys.executable, str(ROOT / "music/make_beds.py"), str(tmp_path / "edl.json"), str(tmp_path / "beds")],
                              capture_output=True, text=True, check=False, cwd=tmp_path,
                              env={**os.environ, "ACE_HOME": str(tmp_path / "ace"), "ACE_CACHE": str(tmp_path / "cache"), **env})
    r = beds()
    assert r.returncode == 1 and "production is off the reference scale" in r.stderr and "tilt_db" in r.stderr, r.stderr
    r = beds(BED_QUALITY="off")
    assert "BED_QUALITY=off, this bed is let through" in r.stdout, r.stdout + r.stderr
