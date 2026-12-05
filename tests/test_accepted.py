"""accepted.py: the shorts loop's regression gate (Kamil 2026-12-05 "jak upewnimy się, żeby nie było regresu")."""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import accepted

NOTES = Path(__file__).resolve().parent.parent / "style" / "NOTES_LOG.md"
TILE = {"split": True, "layout": "split_full", "breakout": 340}


def cap(y, t):
    return f"Dialogue: 0,0:00:00.00,0:00:00.50,Cap,,0,0,0,,{{\\an5\\pos(540,{y})}}{t}"


class AcceptedTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.plan = {"edl_out": "edl.json", "gfx_specs": "s.json", "ass_out": "c.ass", "caption_level": 1090,
                     "music_db": -12, "music_engine": {"name": "ace", "caption": "calm ambient, soft synth pads, slow, minimal, no drums, without percussion"}}
        self.edl = {"overlays": [{"id": "a", "at": 0, "dur": 2, **TILE}], "sources": {"A": self.wav([(1.5, True), (0.5, False), (4.5, True), (0.5, False)])},
                    "segments": [{"src": "A", "in": 0, "out": 2, "zoom": 1.0}, {"src": "A", "in": 5, "out": 7, "zoom": 1.15}]}  # both cuts end on silence
        self.specs = [{"id": "a", "type": "scene", "bg": "flow", "els": [{"k": "prop", "id": "p", "src": "file:pp/box.svg", "w": 300}]}, {"id": "e", "type": "end"}]
        self.ass = "\n".join([cap(1090, "AI MÓWI"), cap(1090, "ZROBIONE")])

    def run_check(self):
        (self.d / "plan.json").write_text(json.dumps(self.plan)); (self.d / "edl.json").write_text(json.dumps(self.edl))
        (self.d / "s.json").write_text(json.dumps(self.specs)); (self.d / "c.ass").write_text(self.ass)
        return accepted.check(self.d)

    def test_the_accepted_look_passes(self):
        self.assertEqual(self.run_check(), [])  # the zoom at 2-4 s is on the full face, not under the card

    def test_each_regression_is_named_with_its_notes_log_row(self):
        cases = [
            (lambda: self.plan.update(caption_case="as_said"), "NOTES_LOG 86"),
            (lambda: setattr(self, "ass", self.ass + "\n" + cap(930, "INNY POZIOM")), "captions at heights"),
            (lambda: self.plan.pop("caption_level"), "no plan caption_level"),
            (lambda: (self.plan.update(caption_level=1740), setattr(self, "ass", cap(1740, "NISKO"))), "platforms' UI"),
            (lambda: setattr(self, "ass", cap(1090, "ZA DŁUGA LINIA NAPISU TU")), "exceed 18"),
            (lambda: self.edl["overlays"][0].pop("breakout"), "cut-out speaker"),
            (lambda: self.edl["segments"][0].update(zoom={"a": 1.0, "b": 1.1}), "under a split card"),
            (lambda: self.specs[0]["els"][0].update(src="file:pp/box.png"), "flat SVG"),
            (lambda: self.specs[0]["els"][0].update(w=600), "too big"),
            (lambda: self.specs.pop(), "end card"),
            (lambda: self.edl["overlays"].append({"id": "e", "at": 4.0, "dur": 0.0}), "end card on screen under 1 s"),
            (lambda: self.specs[0].update(bg="grid"), "NOTES_LOG 111"),
            (lambda: self.plan.update(music_db=-9), "NOTES_LOG 114"),  # short "bramka" i5: "lekko za głośna"
            (lambda: self.plan["music_engine"].update(caption="calm electronic, plucked arpeggio, light glitchy percussion"), "busy bed"),
            (lambda: setattr(self, "ass", cap(1090, "AI \u2014 MÓWI")), "NOTES_LOG 117"),  # ZASADY: no long dash anywhere
            (lambda: self.specs[0]["els"].append({"k": "chip", "id": "t", "text": "certyfikat tuv nord"}), "NOTES_LOG 118"),  # folded case
        ]
        for change, want in cases:
            with self.subTest(want=want):
                self.setUp(); change()
                got = self.run_check()
                self.assertEqual(len(got), 1, got); self.assertIn(want, got[0])

    def test_names_and_paths_of_a_spec_are_not_shown_text(self):  # pg-review 2026-12-05: id "tuv" is not on screen
        self.specs[0]["els"].append({"k": "chip", "id": "tuv", "note": "a \u2014 b", "text": "certyfikat"})
        self.assertEqual(self.run_check(), [])

    def test_a_card_ending_on_the_cut_is_not_under_the_next_piece(self):
        self.edl["overlays"][0]["dur"] = 2 + 1e-9  # float dust of summed piece lengths: touching, not over the zoomed piece
        self.assertEqual(self.run_check(), [])
        self.edl["overlays"][0]["dur"] = 2.1  # 3 frames over the zoomed piece: still a regression
        got = self.run_check()
        self.assertEqual(len(got), 1, got); self.assertIn("under a split card", got[0])

    def test_a_blink_of_the_bare_face_is_a_regression(self):
        self.edl["overlays"][0].update(at=0.07, dur=1.93)
        got = self.run_check()
        self.assertEqual(len(got), 1, got); self.assertIn("NOTES_LOG 95", got[0])

    def test_an_edl_without_overlays_cannot_pass_the_flash_rule(self):
        del self.edl["overlays"]
        self.assertTrue(any("NOTES_LOG 95" in g and "no overlays" in g for g in self.run_check()))

    def test_a_short_title_is_drawn_in_the_first_card_not_in_a_black_box(self):  # Kamil 2026-12-05 D1/D2: "tytuł na czarno"
        self.plan["hook_text"] = "NIE MÓW AI, CO MYŚLISZ: BĘDZIE PRZYTAKIWAĆ"
        self.ass += "\nDialogue: 1,0:00:00.00,0:00:03.00,Hook,,0,0,0,,{\\an5}NIE MÓW AI"
        got = self.run_check()
        self.assertEqual(len(got), 2, got); self.assertTrue(all("NOTES_LOG 128" in g for g in got))
        self.assertIn("black title box", got[0]); self.assertIn("no drawn title", got[1])
        self.ass = self.ass.rsplit("\n", 1)[0]
        self.specs[0]["els"].append({"k": "head", "id": "t", "hook": True, "title": "Nie mów AI: *zadaj pytanie*", "at": 0})
        self.assertIn("is not the hook", self.run_check()[0])  # another sentence than the plan's hook
        self.specs[0]["els"][-1]["title"] = "Nie mów AI, co myślisz: *będzie przytakiwać*"
        self.assertEqual(self.run_check(), [])  # sentence case and the *part* marks do not matter, the words do

    def test_a_mascot_prop_is_a_regression(self):
        self.specs[0]["els"].append({"k": "prop", "id": "guru_ok", "src": "file:g/smile.svg", "w": 170})
        got = self.run_check()
        self.assertEqual(len(got), 1, got); self.assertIn("NOTES_LOG 92", got[0])

    def test_a_prop_turning_around_is_a_regression(self):  # Kamil 2026-12-05 i5: the question mark's 360 "kiczowato"
        self.specs[0]["els"].append({"k": "prop", "id": "pyt", "src": "file:pp/question.svg", "w": 300,
                                     "acts": [{"do": "enter", "at": 0}, {"do": "roll", "at": 1}, {"do": "hop", "at": 2}]})
        got = self.run_check()
        self.assertEqual(len(got), 1, got); self.assertIn("NOTES_LOG 99", got[0]); self.assertIn("'roll'", got[0])

    def test_a_full_screen_with_little_to_show_is_a_regression(self):  # Kamil 2026-12-05 i5: the empty shield on a full screen
        full = {"id": "f", "type": "scene", "bg": "flow", "canvas": "v", "layout": "full", "els": [{"k": "prop", "id": "t", "y": 400}]}
        self.specs.append(full)
        got = self.run_check()
        self.assertEqual(len(got), 1, got); self.assertIn("NOTES_LOG 100", got[0]); self.assertIn("without caption_band", got[0])
        full["caption_band"] = [1000, 1180]
        self.assertIn("fixed camera", self.run_check()[0])
        full["cam"] = [{"t": 0, "x": 0, "y": 0, "z": 1}]
        self.assertIn("one side", self.run_check()[0])
        full["els"].append({"k": "bars", "id": "b", "y": 1230})
        self.assertEqual(self.run_check(), [])
        full["cam"] = [{"t": 0, "x": 0, "y": 300, "z": 1}]  # camera 300 lower: the bars sit at frame 930, over the band
        self.assertIn("one side", self.run_check()[0])
        full["cam"] = [{"t": 0, "x": 0, "y": 0, "z": 1}]
        full["els"].append({"k": "tag", "id": "noy"})
        self.assertIn("no number y", self.run_check()[0])

    def test_tail_onsets_finds_a_new_word_after_a_pause_only(self):
        loud, q = 3000.0, 90.0
        self.assertEqual(accepted.tail_onsets([loud] * 6 + [q] * 6 + [loud] * 4, 0.05, 300), 0.2)  # "czyli" after 0.3 s pause
        self.assertIsNone(accepted.tail_onsets([loud] * 10 + [q] * 6, 0.05, 300))  # word ends, silence to the cut
        self.assertIsNone(accepted.tail_onsets([loud] * 6 + [q] * 3 + [loud] * 7, 0.05, 300))  # 0.15 s dip inside a word
        # a whole short word after a breath, quiet to the cut: finished, not cut in (D1 2026-12-05 "skąd ... to wie.")
        self.assertIsNone(accepted.tail_onsets([loud] * 2 + [q] * 5 + [loud] * 6 + [q] * 3, 0.05, 300))
        self.assertEqual(accepted.tail_onsets([loud] * 2 + [q] * 6 + [loud] * 2 + [q] * 3, 0.05, 300), 0.25)  # a 0.1 s start of a word, dropped
        self.assertEqual(accepted.tail_onsets([loud] * 2 + [q] * 6 + [loud] * 6 + [q] * 1, 0.05, 300), 0.35)  # voice up to the cut

    def wav(self, parts):  # [(seconds, loud?)] -> a mono wav of 440 Hz tone and silence
        f = self.d / "a.wav"
        src = "".join(f"aevalsrc=0.5*sin(440*2*PI*t)*{int(loud)}:d={d}:s=16000[a{i}];" for i, (d, loud) in enumerate(parts))
        cat = "".join(f"[a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-filter_complex", src + cat, str(f)], check=True)
        return str(f)

    def test_the_cetus_logo_is_the_whale_never_the_star(self):  # NOTES_LOG 119 (K66): the star from the zip passed before
        star = self.d / "logo_star.svg"; star.write_text("<svg>star</svg>")
        whale = self.d / "cetus_whale.svg"; whale.write_text("<svg>whale</svg>")
        other = self.d / "obsidian.svg"; other.write_text("<svg>obsidian</svg>")
        def sha(f): return accepted.hashlib.sha256(f.read_bytes()).hexdigest()
        brand = self.d / "brand.json"
        brand.write_text(json.dumps({"cetus_logo": {"forbidden_sha256": [sha(star)], "approved_sha256": []}}))
        plan: dict = {}
        with mock.patch.object(accepted, "BRAND", brand), mock.patch.object(accepted, "SPECS_DIR", self.d):
            self.assertIn("is the star", accepted.r_brand_logo(plan, {}, [{"id": "end", "logo": "logo_star.svg"}], "")[0])
            renamed = self.d / "logo.svg"; renamed.write_bytes(star.read_bytes())  # pg-review r5 code-1: same bytes, no "cetus" in the name
            self.assertIn("is the star", accepted.r_brand_logo(plan, {}, [{"id": "end", "logo": "logo.svg"}], "")[0])
            prop = [{"id": "s", "type": "scene", "els": [{"k": "prop", "src": "file:logo.svg"}]}]  # the star as a prop
            self.assertIn("is the star", accepted.r_brand_logo(plan, {}, prop, "")[0])
            self.assertIn("not approved", accepted.r_brand_logo(plan, {}, [{"id": "end", "logo": "cetus_whale.svg"}], "")[0])
            self.assertIn("not approved", accepted.r_brand_logo(plan, {}, [{"id": "end", "logo": "obsidian.svg"}], "")[0])  # fail closed
            self.assertEqual(accepted.r_brand_logo(plan, {}, [{"id": "s", "type": "scene", "els": [{"k": "prop", "src": "file:obsidian.svg"}]}], ""), [])
            brand.write_text(json.dumps({"cetus_logo": {"forbidden_sha256": [sha(star)], "approved_sha256": [sha(whale)]}}))
            self.assertEqual(accepted.r_brand_logo(plan, {}, [{"id": "end", "logo": "cetus_whale.svg"}], ""), [])

    def test_clean_ends_on_real_audio(self):
        bad = {"sources": {"A": self.wav([(1.0, True), (0.4, False), (0.3, True)])}, "segments": [{"src": "A", "in": 0, "out": 1.7}]}
        self.assertIn("new word after a pause", accepted.r_clean_ends({}, bad, [], "")[0])  # "czyli" kept after the pause
        ok = {"sources": {"A": self.wav([(1.2, True), (0.5, False)])}, "segments": [{"src": "A", "in": 0, "out": 1.7}]}
        self.assertEqual(accepted.r_clean_ends({}, ok, [], ""), [])

    def test_clean_ends_never_passes_what_it_cannot_measure(self):  # pg-review 2026-12-05 r2 major: silent skip
        gone = {"sources": {"A": str(self.d / "missing.wav")}, "segments": [{"src": "A", "in": 0, "out": 1.0}]}
        self.assertIn("missing", accepted.r_clean_ends({}, gone, [], "")[0])
        past = {"sources": {"A": self.wav([(0.5, True)])}, "segments": [{"src": "A", "in": 3.0, "out": 4.0}]}
        self.assertIn("cannot be checked", accepted.r_clean_ends({}, past, [], "")[0])
        junk = self.d / "junk.mp4"; junk.write_text("not a film")
        bad = {"sources": {"A": str(junk)}, "segments": [{"src": "A", "in": 0, "out": 1.0}]}
        self.assertIn("ffmpeg could not read", accepted.r_clean_ends({}, bad, [], "")[0])

    def test_safe_h_defaults_match_the_renderer(self):  # build_edl.SAFE_H vs gfx/scene_lib.mjs sceneSafe
        js = (Path(__file__).resolve().parent.parent / "gfx" / "scene_lib.mjs").read_text()
        m = re.search(r"\{ corner: (\d+), full: (\d+), split_full: (\d+) \}\[sp\.layout\] \?\? (\d+)", js)
        assert m is not None
        src = (Path(__file__).resolve().parent.parent / "build_edl.py").read_text()
        py = re.search(r'SAFE_H = \{"corner": (\d+), "full": (\d+), "split_full": (\d+), None: (\d+)\}', src)
        assert py is not None
        self.assertEqual(m.groups(), py.groups())

    def test_every_rule_points_at_an_existing_notes_log_row(self):
        rows = {int(m.group(1)) for m in re.finditer(r"^\| (\d+) \|", NOTES.read_text(), re.MULTILINE)}
        for row, _, _ in accepted.RULES:
            self.assertIn(row, rows)


if __name__ == "__main__":
    unittest.main()
