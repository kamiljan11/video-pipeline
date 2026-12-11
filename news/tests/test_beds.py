"""Tests for beds.edl_for: intro sounds at the cue times, a whoosh at each later cut, music levels from the timeline."""
import json

import beds


def test_edl_places_intro_cues_cuts_and_levels(tmp_path):
    script = {"title": "t", "month": "2026-11", "segments": [{"id": "00-haczyk"}, {"id": "p1"}, {"id": "17-koniec"}]}
    meta = {"00-haczyk": {"seconds": 30.0, "cues": [["hello", 0.0], ["c0", 5.0], ["go", 28.0]]},
            "p1": {"seconds": 40.0}, "17-koniec": {"seconds": 25.0}}
    edl, levels = beds.edl_for(script, meta, tmp_path)
    specs = {s["id"]: s for s in json.loads((tmp_path / "specs.json").read_text())}
    intro = specs["cues-00-haczyk"]["sfx"]
    assert [0.0, "swoosh"] in intro
    assert [5.0, "pop"] in intro                       # a chip
    assert [28.0 - beds.GO_RISER_S, "riser"] in intro  # the riser leads into the impact
    assert [28.0, "impact"] in intro
    assert specs["cut-p1"]["type"] == "scene"
    assert "cut-00-haczyk" not in specs                # no whoosh on the very first frame
    at = {o["id"]: o["at"] for o in edl["overlays"]}
    assert at["cut-p1"] == 30.0 + beds.GAP_S
    assert at["cut-17-koniec"] == 30.0 + 40.0 + 2 * beds.GAP_S
    assert levels["intro_end"] == 30.0 + beds.GAP_S
    assert levels["words_end"] == at["cut-17-koniec"] + 25.0 - beds.OUTRO_TAIL_S
    assert edl["segments"][0]["out"] == levels["total"] == 95.0 + 3 * beds.GAP_S


def test_music_is_ace_news_bed_with_a_seed_per_month(tmp_path):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("ace_bed", Path(__file__).resolve().parents[2] / "music" / "ace_bed.py")
    assert spec and spec.loader
    ace_bed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ace_bed)
    script = {"title": "t", "month": "2026-11", "segments": [{"id": "00-haczyk"}, {"id": "17-koniec"}]}
    meta = {"00-haczyk": {"seconds": 30.0}, "17-koniec": {"seconds": 25.0}}
    edl, _ = beds.edl_for(script, meta, tmp_path)
    eng = edl["music_engine"]
    assert eng["name"] == "ace" and "news" in eng["caption"] and "no vocals" in eng["caption"]
    ace_bed.request(eng, 60.0)                         # make_beds accepts it (caption, bpm, key, seed in range)
    assert beds.news_music("2026-12")["seed"] != eng["seed"]  # next month: another piece in the same style
