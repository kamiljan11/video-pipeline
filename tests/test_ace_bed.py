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
