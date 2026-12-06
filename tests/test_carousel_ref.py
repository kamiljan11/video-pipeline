"""carousel_ref: one measurement for refs and ours, bands from the refs, the ref gate (Kamil 2026-12-05, roadmap step 3)"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import carousel_ref as C

HAS_OCR = shutil.which("tesseract") is not None


def png(path: Path, drawn: bool) -> Path:
    """a 540x675 paper slide; drawn = a dark block over a third of it (a drawing), else blank paper"""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (540, 675), (250, 250, 248))
    if drawn: ImageDraw.Draw(im).rectangle((60, 300, 480, 620), fill=(10, 125, 140), outline=(22, 24, 29), width=6)
    im.save(path)
    return path


def band(**kw) -> dict:
    base = {"slides": (6, 8, 10, "range"), "words_max": (20, 25, 30, "max"), "art_med": (0.1, 0.2, 0.3, "min")}
    base.update(kw)
    return {k: {"p25": a, "med": m, "p75": b, "dir": d, "n": 10} for k, (a, m, b, d) in base.items()}


class MetricsTest(unittest.TestCase):
    def test_metrics_per_carousel(self):
        rows = [{"words": 6, "art_area": 0.3, "text": "Hook"}, {"words": 20, "art_area": 0.2, "text": "a"},
                {"words": 30, "art_area": 0.01, "text": "b"}, {"words": 5, "art_area": 0.0, "text": "Zapisz na później"}]
        m = C.metrics(rows, "Pierwsza linia posta.\n\nreszta")
        self.assertEqual((m["slides"], m["hook_words"], m["words_med"], m["words_max"]), (4, 6, 25, 30))
        self.assertEqual(m["art_slides"], 0.5)  # 0.2 >= ART_MIN, 0.01 not
        self.assertEqual(m["cta_last"], 1)
        self.assertEqual(m["line1_chars"], len("Pierwsza linia posta."))

    def test_one_image_post_is_its_own_content(self):
        m = C.metrics([{"words": 40, "art_area": 0.25, "text": ""}], "Hak.")
        self.assertEqual((m["slides"], m["words_max"], m["art_med"]), (1, 40, 0.25))

    def test_quantile_and_bands_skip_slide_metrics_for_images(self):
        self.assertEqual(C.quantile([1, 2, 3, 4, 5], 0.5), 3)
        self.assertEqual(C.quantile([], 0.5), 0.0)
        rows = [{"slides": 1, "words_max": w, "art_med": 0.2, "hook_words": 3} for w in (10, 20, 30, 40)]
        b = C.bands(rows, "image")
        self.assertNotIn("slides", b)
        self.assertEqual((b["words_max"]["p25"], b["words_max"]["p75"], b["words_max"]["n"]), (17.5, 32.5, 4))
        self.assertEqual(b["words_max"]["dir"], "max")  # one image: fewer words than an infographic is no gap
        self.assertEqual(C.bands(rows, "document")["words_max"]["dir"], "max")


class CellCoverTest(unittest.TestCase):
    def test_an_outline_covers_its_cells_like_a_filled_block(self):
        import numpy as np
        filled = np.zeros((1350, 1080), dtype=bool)
        filled[400:800, 200:800] = True
        outline = np.zeros_like(filled)
        outline[400:406, 200:800] = outline[794:800, 200:800] = outline[400:800, 200:206] = outline[400:800, 794:800] = True
        a, b = C.cell_cover(filled), C.cell_cover(outline)
        self.assertGreater(a, 0.15)
        self.assertLess(b, a)  # inner cells of an outline stay empty
        self.assertEqual(C.cell_cover(np.zeros_like(filled)), 0.0)


class DiffTest(unittest.TestCase):
    def test_direction_decides(self):
        b = band()
        self.assertEqual(C.diff({"slides": 8, "words_max": 25, "art_med": 0.2}, b), [])
        gaps = C.diff({"slides": 12, "words_max": 45, "art_med": 0.02}, b)
        self.assertEqual(len(gaps), 3, gaps)
        self.assertTrue(any(g.startswith("art_med 0.02 below") for g in gaps))
        self.assertTrue(any(g.startswith("words_max 45 above") for g in gaps))
        self.assertEqual(C.diff({"words_max": 5, "art_med": 0.9}, b), [])  # under a "max", over a "min": fine


class BoxTest(unittest.TestCase):
    def test_a_drawing_read_as_a_huge_word_is_not_text(self):
        head = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
        rows = ["5\t1\t1\t1\t1\t1\t84\t453\t332\t54\t96\tpoważnego.", "5\t1\t2\t1\t1\t1\t81\t582\t928\t538\t60\tLL",
                "5\t1\t3\t1\t1\t1\t10\t10\t50\t40\t12\tszum"]
        self.assertEqual(C.parse_boxes("\n".join([head, *rows]), 1350), [(84, 453, 332, 54, "poważnego.")])


class QualifyTest(unittest.TestCase):
    def test_a_post_without_author_has_no_typical_post(self):
        kept, dropped = C.qualifying([{"id": "1", "author": None, "followers": 9, "reactions": 9000}])
        self.assertEqual((kept, dropped[0]["why"]), ([], "no author: the typical post is unknown"))

    def test_proof_of_reach_and_above_the_authors_typical_post(self):
        posts = [{"id": str(i), "author": "A", "followers": 1000, "reactions": r} for i, r in enumerate((100, 400, 450, 2000))]
        posts += [{"id": "3", "author": "A", "followers": 1000, "reactions": 2000},  # the same post twice counts once
                  {"id": "9", "author": "B", "followers": None, "reactions": 5000}]
        kept, dropped = C.qualifying(posts)
        self.assertEqual([p["id"] for p in kept], ["3"])  # 450 vs the median of A's other posts 400: not 20 % above
        why = {p["id"]: p["why"] for p in dropped}
        self.assertIn("< 300", why["0"])
        self.assertIn("author median", why["2"])
        self.assertEqual(why["9"], "no follower count")

    def test_an_author_with_one_post_has_no_typical_post(self):
        posts = [{"id": "1", "author": "A", "followers": 9, "reactions": 900},
                 {"id": "2", "author": "B", "followers": 9, "reactions": 900}, {"id": "3", "author": "B", "followers": 9, "reactions": 400}]
        kept, dropped = C.qualifying(posts)  # the post itself never counts in its author's median
        self.assertEqual(kept, [])
        self.assertTrue(all("the typical post needs" in p["why"] for p in dropped), dropped)

    def test_the_typical_post_counts_every_captured_post_and_a_post_needs_an_id(self):
        posts = [{"id": "1", "author": "A", "followers": 9, "reactions": 900}, {"id": None, "author": "A", "followers": 9, "reactions": 950}]
        pool = posts + [{"id": "v1", "author": "A", "reactions": 1000}, {"id": "v2", "author": "A", "reactions": 1100}]  # video posts: not measured
        kept, dropped = C.qualifying(posts, pool)
        self.assertEqual(kept, [])  # 900 vs the median of A's video posts 1050: below, so not a ref
        self.assertEqual(sorted(p["why"][:5] for p in dropped), ["900 r", "no id"])

    def test_bands_rebuild_keeps_the_mode_and_its_log(self):
        with tempfile.TemporaryDirectory() as t:
            for i, r in enumerate((900, 400, 300, 310, 320)):
                d = Path(t) / f"p{i}"
                d.mkdir()
                (d / "metrics.json").write_text(json.dumps({"id": f"p{i}", "author": "A", "followers": 5000, "reactions": r,
                    "media": "image", "per_slide": [{}], "slides": 1, "words_max": 20, "art_med": 0.3}))
            out = Path(t) / "bands.json"
            out.write_text(json.dumps({"mode": "maintenance", "mode_log": [{"mode": "maintenance"}]}))
            self.assertEqual(C.main(["bands", t, "--out", str(out)]), 0)
            data = json.loads(out.read_text())
            self.assertEqual((data["mode"], data["mode_log"]), ("maintenance", [{"mode": "maintenance"}]))
            self.assertEqual(data["measured"], 5)

    def test_build_bands_writes_evidence_per_kind(self):
        with tempfile.TemporaryDirectory() as t:
            for i, (media, r) in enumerate((("document", 900), ("document", 1200), ("image", 800), ("image", 300), ("image", 310))):
                d = Path(t) / f"p{i}"
                d.mkdir()
                (d / "metrics.json").write_text(json.dumps({"id": f"p{i}", "author": "A", "followers": 5000, "reactions": r,
                    "media": media, "per_slide": [{}], "slides": 8 if media == "document" else 1, "words_max": 20, "art_med": 0.3}))
            data = C.build_bands(Path(t))
            self.assertEqual(data["mode"], "calibration")
            self.assertEqual(len(data["evidence"]["document"]), 2)
            self.assertNotIn("author", data["evidence"]["document"][0])  # names stay in the ref folder, the repo is public
            self.assertEqual(data["bands"]["document"]["slides"]["med"], 8)
            self.assertEqual(data["authors"]["document"], 1)
            self.assertNotIn("slides", data["bands"]["image"])


@unittest.skipUnless(HAS_OCR, "tesseract not installed")
class GateTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name) / "k1"
        self.d.mkdir()
        self.bands = Path(self.t.name) / "bands.json"

    def tearDown(self):
        self.t.cleanup()

    def carousel(self, drawn: bool, n: int = 7):
        for i in range(1, n + 1):
            png(self.d / f"slide_{i:02d}.png", drawn)
            (self.d / f"slide_{i:02d}.txt").write_text("Zapisz na później" if i == n else "jedna myśl na slajd")

    def write_bands(self, mode="calibration", n=C.BANDS_MIN_N, authors=C.BANDS_MIN_AUTHORS):
        self.bands.write_text(json.dumps({"mode": mode, "bands": {"document": band(words_max=(1, 3, 6, "max"))},
                                          "evidence": {"document": [{"id": str(i)} for i in range(n)]}, "authors": {"document": authors}}))

    def test_a_bands_file_without_an_author_count_stops_calibration(self):  # review 2026-12-06 r2 data-2: fail closed
        self.carousel(drawn=True)
        self.write_bands()
        data = json.loads(self.bands.read_text()); del data["authors"]; self.bands.write_text(json.dumps(data))
        bad, _ = C.gate(self.d, self.bands)
        self.assertTrue(any('no "authors" count' in b for b in bad), bad)

    def test_an_image_without_transcript_brings_its_ocr_text(self):
        from PIL import Image, ImageDraw, ImageFont
        im = Image.new("RGB", (900, 400), (255, 255, 255))
        ImageDraw.Draw(im).text((40, 150), "SPRAWDZAJ DOWODY", fill=(0, 0, 0), font=ImageFont.load_default(size=72))
        f = self.d / "ocr.png"
        im.save(f)
        self.assertIn("DOWODY", C.slide_metrics(f, None)["text"])
        self.assertEqual(C.slide_metrics(f, "dany tekst")["text"], "dany tekst")

    def test_slide_metrics_sees_a_drawing(self):
        self.assertGreater(C.slide_metrics(png(self.d / "a.png", True), "x")["art_area"], 0.25)
        blank = C.slide_metrics(png(self.d / "b.png", False), "x")
        self.assertLess(blank["art_area"], 0.01)
        self.assertTrue(blank["bg_light"])

    def test_text_only_slides_fail_calibration_and_only_warn_in_maintenance(self):
        self.carousel(drawn=False)
        self.write_bands()
        bad, _warn = C.gate(self.d, self.bands)
        self.assertTrue(any("art_med" in b for b in bad), bad)
        self.assertTrue((self.d / "ref_diff.json").exists())
        self.write_bands("maintenance")
        bad, warn = C.gate(self.d, self.bands)
        self.assertEqual(bad, [])
        self.assertTrue(any("art_med" in w for w in warn), warn)

    def test_drawn_slides_pass(self):
        self.carousel(drawn=True)
        self.write_bands()
        self.assertEqual(C.gate(self.d, self.bands), ([], []))

    def test_no_bands_file_or_too_few_refs_is_a_warning(self):
        self.carousel(drawn=True)
        bad, warn = C.gate(self.d, self.bands)  # bands file missing: a repo without refs
        self.assertEqual(bad, [])
        self.assertTrue(any("no ref bands" in w for w in warn), warn)
        self.write_bands(n=1)  # one ref = that ref's numbers, not a band
        bad, warn = C.gate(self.d, self.bands)
        self.assertEqual(bad, [])
        self.assertTrue(any("a band needs" in w for w in warn), warn)
        self.write_bands(authors=1)  # enough refs from one creator = that creator's style, not a band (orchestrator 2026-12-06)
        bad, warn = C.gate(self.d, self.bands)
        self.assertEqual(bad, [])
        self.assertTrue(any("from 1 author" in w for w in warn), warn)

    def test_unmeasurable_slides_fail_closed_while_calibrating(self):
        self.carousel(drawn=True)
        (self.d / "slide_01.png").write_bytes(b"png")  # not a picture
        self.write_bands()
        bad, _ = C.gate(self.d, self.bands)
        self.assertTrue(any("cannot be measured" in b for b in bad), bad)
        self.write_bands("maintenance")
        bad, warn = C.gate(self.d, self.bands)
        self.assertEqual(bad, [])
        self.assertTrue(any("cannot be measured" in w for w in warn), warn)

    def test_a_run_that_does_not_compare_leaves_no_old_result(self):
        self.carousel(drawn=True)
        self.write_bands()
        C.gate(self.d, self.bands)
        self.assertEqual(json.loads((self.d / "ref_diff.json").read_text())["gaps"], [])
        (self.d / "slide_01.png").write_bytes(b"png")  # now unmeasurable: the old "at the refs' level" must not count
        C.gate(self.d, self.bands)
        self.assertFalse((self.d / "ref_diff.json").exists())
        self.assertEqual(C.mode_status([self.d] * 3, self.bands)[0], "calibration")

    def test_a_replayed_drawing_is_a_problem(self):
        self.carousel(drawn=True)
        self.write_bands()
        (self.d / "s01.svg").write_text("<svg><path d='M0 0'/></svg>")
        (self.d / "s02.svg").write_text("<svg><path d='M0 0'/></svg>")
        bad, _ = C.gate(self.d, self.bands)
        self.assertTrue(any("s02.svg is the same drawing as s01.svg" in b for b in bad), bad)

    def test_a_broken_bands_file_is_a_problem(self):
        self.carousel(drawn=True)
        self.bands.write_text(json.dumps({"mode": "strict", "bands": {"document": band()}}))
        bad, _ = C.gate(self.d, self.bands)
        self.assertTrue(any("calibration or maintenance" in b for b in bad), bad)

    def test_mode_follows_items_in_a_row(self):
        self.write_bands()
        items = []
        for i, gaps in enumerate(([], ["ref gap: x"], [], [], [])):
            d = Path(self.t.name) / f"i{i}"
            d.mkdir()
            (d / "ref_diff.json").write_text(json.dumps({"gaps": gaps}))
            items.append(d)
        self.assertEqual(C.mode_status(items[:4], self.bands)[0], "calibration")  # 2 in a row after the gap
        self.assertEqual(C.mode_status(items, self.bands)[0], "maintenance")
        self.write_bands("maintenance")
        self.assertEqual(C.mode_status(items, self.bands), ("calibration", "i1 fell below the refs"))


if __name__ == "__main__":
    unittest.main()
