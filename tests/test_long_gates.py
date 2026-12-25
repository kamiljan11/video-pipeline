"""Three gates of a long film that came from remarks on one long (Kamil 2026-12-07), on an invented film that has all three faults

  python3 -m unittest tests.test_long_gates
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import film_check

FLOATS = 14  # white texts behind the speaker's head


def film(work: Path, quotes: int = 0, breathing: int = 2) -> film_check.Film:
    """ten minutes in 10 s pieces, `breathing` of every ten of them easing between two zoom levels; 14 texts behind the head;
    `quotes` typed quotes at the bottom, two minutes apart"""
    segs = [{"src": "A", "in": 10.0 * k, "out": 10.0 * (k + 1), "zoom": {"a": 1.0, "b": 1.03, "t0": 0.0, "t1": 9.0} if k % 10 < breathing else 1.0} for k in range(60)]
    ovs = [{"id": f"float{k}", "at": 30.0 + 40 * k, "dur": 3.0} for k in range(FLOATS)] + [{"id": f"quote{k}", "at": 60.0 + 120 * k, "dur": 5.0} for k in range(quotes)]
    specs = [{"id": f"float{k}", "type": "float", "dur": 3.0, "behind": {"edl": "edl_long.json"}} for k in range(FLOATS)]
    specs += [{"id": f"quote{k}", "type": "maxim", "dur": 5.0, "at": [0.0, 0.4, 0.9]} for k in range(quotes)]
    (work / "edl_long.json").write_text(json.dumps({"segments": segs, "overlays": ovs}))
    (work / "gfx_specs.json").write_text(json.dumps(specs))
    (work / "plan_long.json").write_text(json.dumps({"gfx_specs": "gfx_specs.json", "edl_out": "edl_long.json"}))
    return film_check.Film(work, "long")


class LongGates(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.work = Path(t.name)

    def test_no_quote_under_him_is_named(self):
        """K134 (NOTES_LOG 180): "tekstow cytatow przestalismy pisac podemna": long.maxim_quotes counts them per long"""
        ok, msg = film(self.work).maxim_quotes()
        self.assertFalse(ok); self.assertIn("0 quote(s) at the bottom", msg)
        self.assertTrue(film(self.work, quotes=2).maxim_quotes()[0])

    def test_text_over_the_head_is_named(self):
        """K134: "zamiast tych tekstów bialych za głowa ... cytat": texts behind the head fail long.no_behind, so a quote under
        him and a text over the head never meet"""
        ok, msg = film(self.work).no_behind()
        self.assertFalse(ok); self.assertIn(f"{FLOATS} text card(s) behind his head", msg); self.assertIn("float0", msg)

    def test_the_screen_that_stopped_pulsing_is_named(self):
        """K135 (NOTES_LOG 181): "fajnie nam pulsowal ekran ... nie ma bramki": long.zoom_breath wants >= 60 % of the time"""
        ok, msg = film(self.work).zoom_breath()  # 12 pieces ease for 9 s, less where a text covers the face: 102 s of the 558 s of full-screen face
        self.assertFalse(ok); self.assertIn("breathing 18% of 558 s of full-screen face", msg)
        self.assertTrue(film(self.work, breathing=7).zoom_breath()[0])


if __name__ == "__main__":
    unittest.main()
