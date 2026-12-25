"""news_frame.py: the bar of a news short: which source runs when, what lies over what, and what a wrong plan is told."""
import tempfile
import unittest
from pathlib import Path

import news_frame as nfm
import themes

NF = {"name": "Wieści znad rzeki", "date": "26.12.2026", "label": "MOSTY", "sources": ["Kurier Testowy, 21.12.2026", "Daily Example, 21.12.2026"],
      "card_source": {"a": 0, "b": 1}, "face_source": 0}
# real EDL overlays carry no "type": the end card is known from its spec (build_edl passes end_ids)
OVS = [{"id": "a", "at": 0.0, "dur": 5.0}, {"id": "b", "at": 8.0, "dur": 4.0}, {"id": "outro", "at": 20.0, "dur": 2.0}]


class NewsFrameTest(unittest.TestCase):
    def test_the_ticker_names_each_cards_source_at_its_start_and_the_face_source_on_a_long_face_beat(self):
        its = nfm.items(OVS, NF, {"outro"})
        # a: 0-5 s (Kurier, at the end of the intro), the face 5-8 s (3 s >= FACE_GAP_S, Kurier again: said once), b: Daily at 8 s
        self.assertEqual(its, [{"t": 3.0, "text": "Źródło: Kurier Testowy, 21.12.2026"}, {"t": 8.0, "text": "Źródło: Daily Example, 21.12.2026"}])
        short = [{"id": "a", "at": 0.0, "dur": 5.0}, {"id": "b", "at": 6.0, "dur": 4.0}, {"id": "a2", "at": 13.0, "dur": 2.0}]
        nf = {**NF, "card_source": {"a": 1, "b": 1, "a2": 1}}
        self.assertEqual([x["t"] for x in nfm.items(short, nf)], [3.0, 10.0, 13.0])  # 1 s face beat: no face source; 3 s: Kurier

    def test_the_bar_stays_at_the_top_for_the_whole_film_intro_first_then_label_over_the_running_strip(self):
        w = nfm.windows(NF, 22.0, 140)
        self.assertEqual([(x["png"], x["y"], x["t0"], x["t1"]) for x in w], [
            ("bg", nfm.TOP_Y, 0.0, 22.0), ("intro", nfm.TOP_Y, 0.0, 3.0), ("strip", nfm.TOP_Y, 3.0, 22.0), ("label", nfm.TOP_Y, 3.0, 22.0)])
        self.assertEqual(w[2]["scroll"], {"x0": 140, "t0": 3.0, "speed": nfm.SPEED})
        self.assertEqual([x["png"] for x in nfm.windows({**NF, "intro_s": 0}, 10.0, 140)], ["bg", "strip", "label"])

    def test_a_source_queued_far_behind_its_card_is_named(self):
        lay = {"label_w": 200, "enter_x": 1040, "items": [{"kind": "source", "t": 3.0, "p": 840, "text": "a"}, {"kind": "fact", "t": None, "p": 900, "text": "f"},
                                         {"kind": "source", "t": 4.0, "p": 840 + 120 * 1 + 120 * 2, "text": "b"}]}
        self.assertEqual(nfm.late(lay, NF), [{"text": "b", "late_s": 2.0}])

    def test_every_card_needs_a_source_and_the_fields_are_named(self):
        self.assertEqual(nfm.problems(NF, ["a", "b"]), [])
        self.assertEqual(nfm.items(OVS, {**NF, "source_word": "Source"}, {"outro"})[0]["text"], "Source: Kurier Testowy, 21.12.2026")
        self.assertTrue(any("card 'c' has no source" in b for b in nfm.problems(NF, ["a", "b", "c"])))
        for bad in ({"card_source": {"a": 5, "b": 0}}, {"face_source": True}, {"sources": ["x" * 61]},
                    {"source_word": ""}, {"date": "26.12"}, {"name": ""}, {"label": None}, {"facts": ["x" * 61]}, {"top_y": 50}, {"top_y": 200}, {"speed": 0}, {"intro_s": 9}, {"intro_s": None}, {"top_y": "160"}):
            self.assertTrue(nfm.problems({**NF, **bad}, ["a", "b"]), bad)

    def test_the_theme_of_the_news_comes_with_its_frame(self):
        """build_edl.py stops on a theme that has none"""
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "theme.json").write_text('{"theme": "news"}')
            self.assertTrue(Path(themes.pip_frame(themes.load(d))).is_file())

    def test_frames_ok_takes_only_existing_local_pngs_and_real_windows(self):
        with tempfile.TemporaryDirectory() as d:
            png = Path(d) / "mast.png"; png.write_bytes(b"x")
            good = {"png": str(png), "y": 0, "t0": 0.0, "t1": 2.0}
            self.assertTrue(nfm.frames_ok([good, {**good, "scroll": {"x0": 140, "t0": 3.0, "speed": 120}}]))
            for bad in ({"png": "http://x/a.png"}, {"png": str(Path(d) / "none.png")}, {"png": str(png)[:-4] + ".txt"},
                        {"t1": 0.0}, {"y": True}, {"y": 1920}, {"scroll": {"x0": 1, "t0": 0}}, {"scroll": {"x0": 1, "t0": 0, "speed": 0}}):
                self.assertFalse(nfm.frames_ok([{**good, **bad}]), bad)


if __name__ == "__main__":
    unittest.main()
