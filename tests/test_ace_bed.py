"""music/ace_bed.py plan half: request checks, cache key, finishing command (no torch, no model)."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location("ace_bed", Path(__file__).resolve().parent.parent / "music" / "ace_bed.py")
assert _spec and _spec.loader
ace_bed = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ace_bed)

OK = {"caption": "warm lo-fi, Rhodes piano, soft brushes, calm podcast background", "bpm": 84, "key": "D minor", "seed": 3}


def test_request_forces_instrumental_and_keeps_fields():
    r = ace_bed.request(OK, 59.2)
    assert r["caption"].startswith("instrumental, ") and (r["bpm"], r["key"], r["seed"], r["seconds"]) == (84, "D minor", 3, 59.2)
    assert ace_bed.request(OK, 6)["seconds"] == 10.0  # the model's floor; finish_cmd cuts it back


def test_request_refuses_bad_fields():
    for bad in ({"caption": "x"}, {**OK, "bpm": 300}, {**OK, "bpm": "84"}, {**OK, "key": "H minor"}, {**OK, "seed": -1}):
        with unittest.TestCase().assertRaises(ValueError):
            ace_bed.request(bad, 60)


def test_cache_key_follows_the_request():
    a = ace_bed.cache_key(ace_bed.request(OK, 60))
    assert a == ace_bed.cache_key(ace_bed.request(dict(OK), 60))
    assert a != ace_bed.cache_key(ace_bed.request({**OK, "seed": 4}, 60))
    assert a != ace_bed.cache_key(ace_bed.request(OK, 61))


def test_finish_cuts_fades_and_levels():
    cmd = " ".join(ace_bed.finish_cmd(Path("a.flac"), Path("m.wav"), 59.0))
    assert "-t 59.000" in cmd and "afade=t=out:st=57.500:d=1.5" in cmd and f"loudnorm=I={ace_bed.LUFS}" in cmd


def test_a_long_bed_is_made_in_parts_that_cover_it():
    r = ace_bed.request(OK, 2235.0)  # the 2026-12-06 long: refused as "10-600 s" before
    ps = ace_bed.parts(r)
    assert len(ps) == 5 and all(p["seconds"] == ace_bed.PART_S for p in ps)
    assert ace_bed.parts(ace_bed.request(OK, 2200.0)) == ps  # a re-cut long reuses the parts it has
    assert [p["seed"] for p in ps] == [3, 4, 5, 6, 7] and {p["caption"] for p in ps} == {r["caption"]}
    assert sum(p["seconds"] for p in ps) - ace_bed.XFADE_S * (len(ps) - 1) >= r["seconds"]  # stitched, never short
    assert len({ace_bed.cache_key(p) for p in ps}) == 5
    assert ace_bed.parts(ace_bed.request(OK, 600)) == [ace_bed.request(OK, 600)]  # one run when it fits
    with unittest.TestCase().assertRaises(ValueError):
        ace_bed.request(OK, ace_bed.MAX_S + 1)


def test_parts_are_joined_by_crossfades():
    cmd = " ".join(ace_bed.stitch_cmd([Path("a.flac"), Path("b.flac"), Path("c.flac")], Path("o.flac")))
    assert "[g0][g1]acrossfade=d=6:c1=qsin:c2=qsin[x1]" in cmd and "[x1][g2]acrossfade" in cmd and "-map [x2]" in cmd
    assert "acrossfade" not in " ".join(ace_bed.stitch_cmd([Path("a.flac")], Path("o.flac")))


def test_parts_play_at_one_loudness_before_they_are_joined():
    """Kamil 2026-12-14, 9:20 of the long: the second part of the bed came in louder ("podglosniona na poczatku")"""
    gains = ace_bed.part_gains([-11.8, -17.8, -14.8, -40.0])
    assert gains == [-3.0, 3.0, 0.0, ace_bed.GAIN_MAX_DB]  # each to LUFS; a near-silent part is not blown up
    cmd = " ".join(ace_bed.stitch_cmd([Path("a.flac"), Path("b.flac")], Path("o.flac"), gains[:2]))
    assert "[0:a]volume=-3dB[g0]" in cmd and "[1:a]volume=3dB[g1]" in cmd

    class R:
        stderr = "[Parsed_ebur128_0 @ 0x1] Summary:\n\n  Integrated loudness:\n    I:         -16.4 LUFS\n    Threshold: -26.5 LUFS\n"
    assert ace_bed.loudness(Path("a.flac"), run=lambda *a, **k: R()) == -16.4


def test_a_failed_ace_bed_stops_the_film(tmp_path, monkeypatch):
    monkeypatch.setattr(ace_bed, "ACE_HOME", tmp_path / "no-ace")  # no venv
    calls = []
    with unittest.TestCase().assertRaises(SystemExit) as stop:
        ace_bed.bed_or_stop(OK, 60, str(tmp_path / "m.wav"), run=lambda *a, **k: calls.append(a), environ={})
    assert "ACE-Step bed failed" in str(stop.exception.code) and "ACE_FALLBACK=synth" in str(stop.exception.code)
    assert calls == []
    with unittest.TestCase().assertRaises(SystemExit):  # a bad field stops it the same way
        ace_bed.bed_or_stop({**OK, "bpm": 300}, 60, str(tmp_path / "m.wav"), run=lambda *a, **k: None, environ={})


def test_a_failed_ace_bed_falls_back_only_when_asked(tmp_path, monkeypatch):
    monkeypatch.setattr(ace_bed, "ACE_HOME", tmp_path / "no-ace")
    assert ace_bed.bed_or_stop(OK, 60, str(tmp_path / "m.wav"), run=lambda *a, **k: None, environ={"ACE_FALLBACK": "synth"}) is False


def test_a_generation_error_stops_and_a_good_run_says_ace(tmp_path, monkeypatch):
    import subprocess
    py = tmp_path / ".venv" / "bin" / "python"
    py.parent.mkdir(parents=True)
    py.write_text("")
    monkeypatch.setattr(ace_bed, "ACE_HOME", tmp_path)
    seen = {}

    def ok(cmd, **kw):
        seen.update(cmd=cmd, **kw)

    assert ace_bed.bed_or_stop(OK, 2235.0, str(tmp_path / "m.wav"), run=ok, environ={}) is True
    assert seen["check"] is True and seen["timeout"] >= 2235 * 6 and seen["cmd"][0] == str(py) and seen["cmd"][3] == "2235.00"

    def boom(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1)

    with unittest.TestCase().assertRaises(SystemExit):
        ace_bed.bed_or_stop(OK, 60, str(tmp_path / "m.wav"), run=boom, environ={})


def test_ace_own_run_limit_fits_a_part_on_cpu():  # 2026-12-06: part 1/5 (540 s) died at ACE-Step's default 600 s
    assert ace_bed.gen_timeout(ace_bed.PART_S) >= ace_bed.PART_S * 3 * 2
    assert ace_bed.gen_timeout(30) == 600


def test_the_engine_tier_lm_and_structure_are_plan_choices():  # Kamil 2026-12-13 "czyms mocnym"
    old = ace_bed.request(OK, 60)
    assert "tier" not in old and "lm" not in old  # the old request (and its cache key) unchanged
    xl = ace_bed.request({**OK, "tier": "xl-sft", "lm": "acestep-5Hz-lm-1.7B", "structure": "[Intro - sparse]  [Main Theme] [Outro - fade out]"}, 60)
    assert (xl["tier"], xl["lm"], xl["structure"]) == ("xl-sft", "acestep-5Hz-lm-1.7B", "[Intro - sparse] [Main Theme] [Outro - fade out]")
    assert xl["steps"] == ace_bed.TIERS["xl-sft"]["steps"]  # in the cache key
    assert ace_bed.cache_key(xl) != ace_bed.cache_key(old)
    for bad in ({"tier": "xxl"}, {"lm": "gpt"}, {"device": "cuda"}, {"structure": "intro then drop"}, {"structure": "[Intro] la la"}):
        with unittest.TestCase().assertRaises(ValueError):
            ace_bed.request({**OK, **bad}, 60)
    assert ace_bed.gen_timeout(47, "xl-sft") >= 876 * 1.5  # the A/B's XL bed must fit ACE's own limit


def test_a_gpu_bed_runs_in_the_rocm_venv_through_gpu_job(tmp_path, monkeypatch):
    py = tmp_path / ".venv-rocm" / "bin" / "python"
    py.parent.mkdir(parents=True); py.write_text("")
    monkeypatch.setattr(ace_bed, "ACE_HOME", tmp_path)
    seen = {}
    assert ace_bed.bed_or_stop({**OK, "device": "gpu", "tier": "xl-sft"}, 47, str(tmp_path / "m.wav"), run=lambda c, **k: seen.update(cmd=c), environ={})
    c = seen["cmd"]
    assert c[0] == "gpu-job" and "ACE_DEVICE=cuda" in c and str(py) in c and '"device"' not in c[-1] and "-w" in c
    assert c[c.index("-p") + 1] == ace_bed.ACE_PEAK_GB  # the peak is declared, or the queue starts it beside other heavy work


def test_a_failed_gpu_bed_kills_its_scope_names_the_reason_and_stops(tmp_path, monkeypatch):  # pg-review 2026-12-13 ops
    import subprocess
    py = tmp_path / ".venv-rocm" / "bin" / "python"
    py.parent.mkdir(parents=True); py.write_text("")
    monkeypatch.setattr(ace_bed, "ACE_HOME", tmp_path)
    calls = []

    def slow(cmd, **kw):
        calls.append(cmd)
        if cmd[0] == "gpu-job":
            raise subprocess.TimeoutExpired(cmd, 1)

    gpu = {**OK, "device": "gpu"}
    with unittest.TestCase().assertRaises(SystemExit):
        ace_bed.bed_or_stop(gpu, 47, str(tmp_path / "m.wav"), run=slow, environ={})
    assert calls[-1][:3] == ["systemctl", "--user", "kill"] and calls[-1][-1].startswith("gpu-ace-bed-")

    def held(cmd, **kw):
        raise subprocess.CalledProcessError(71, cmd)

    with unittest.TestCase().assertRaises(SystemExit) as stop:
        ace_bed.bed_or_stop(gpu, 47, str(tmp_path / "m.wav"), run=held, environ={})
    assert "HOLD" in str(stop.exception.code)
    assert ace_bed.bed_or_stop(gpu, 47, str(tmp_path / "m.wav"), run=held, environ={"ACE_FALLBACK": "synth"}) is False


def test_a_one_run_bed_is_made_longer_than_the_film_and_a_made_bed_is_reused():  # 2026-12-18: 6 s of silence
    part = ace_bed.request(OK, 36.0)
    run, raw = ace_bed.to_generate(part, True, exists=lambda p: False)
    assert run["seconds"] == 36.0 + ace_bed.TAIL_PAD_S and raw.name == f"{ace_bed.cache_key(run)}.flac"
    run, raw = ace_bed.to_generate(part, True, exists=lambda p: True)  # the bed without the pad is there: reused as it was
    assert run == part and raw.name == f"{ace_bed.cache_key(part)}.flac"
    long_part = ace_bed.parts(ace_bed.request(OK, 1500.0))[0]
    assert ace_bed.to_generate(long_part, False, exists=lambda p: False)[0] == long_part  # parts are stitched and cut already


def test_the_pad_never_takes_a_one_run_bed_over_one_ace_run():
    part = ace_bed.request(OK, ace_bed.ONE_RUN_S - 2)
    assert ace_bed.to_generate(part, True, exists=lambda p: False)[0]["seconds"] == ace_bed.ONE_RUN_S
