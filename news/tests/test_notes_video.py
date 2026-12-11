"""notes_check video pass: a segment dropped from the script but still in video/meta.json does not fail the gate."""
import json

import notes_check


def _episode(tmp_path, meta):
    (tmp_path / "video").mkdir()
    (tmp_path / "video/meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (tmp_path / "script.json").write_text(json.dumps({"segments": [{"id": "02-ipo"}]}), encoding="utf-8")


def _card_check(monkeypatch, tmp_path):
    monkeypatch.setattr(notes_check, "ROOT", tmp_path)
    monkeypatch.setattr(notes_check, "probe", lambda path, entry: {"format": {"duration": "60"}})
    monkeypatch.setattr(notes_check, "results", [])
    notes_check.video_pass()
    return next(r for r in notes_check.results if "planszę" in r[1])


def test_stale_blocked_segment_is_ignored(tmp_path, monkeypatch):
    _episode(tmp_path, {"02-ipo": {"seconds": 50}, "01-start": {"seconds": 17, "blocked": True}})
    ok, _, how = _card_check(monkeypatch, tmp_path)
    assert ok, how


def test_blocked_segment_in_the_script_still_fails(tmp_path, monkeypatch):
    _episode(tmp_path, {"02-ipo": {"seconds": 50, "blocked": True}})
    ok, _, how = _card_check(monkeypatch, tmp_path)
    assert not ok and "02-ipo" in how
