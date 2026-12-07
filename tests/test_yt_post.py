"""yt_post.py: the YouTube post from the LinkedIn post's words (Kamil 2026-12-06: one format for LinkedIn and YouTube)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yt_post as Y

LI = "AI zgadło, kto obsługuje płatności.\n\nCały film: link w pierwszym komentarzu.\n\nJak wyłapujesz zmyślenia?"


class YtPostTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "linkedin.json").write_text(json.dumps({"text": LI, "hashtags": [], "first_comment": "Cały film: {{LONG_URL}}"}))
        Image.new("RGB", (1080, 1350), "white").save(self.d / "grafika.png")
        self.bands = Path(self.t.name) / "bands.json"  # no refs: the band gate says nothing (its own tests are below)
        self.bands.write_text(json.dumps({"mode": "calibration", "proven": 0, "authors": 0, "bands": {}}))
        self._env = os.environ.get(Y.BANDS_ENV); os.environ[Y.BANDS_ENV] = str(self.bands)

    def tearDown(self):
        if self._env is None: os.environ.pop(Y.BANDS_ENV, None)
        else: os.environ[Y.BANDS_ENV] = self._env
        self.t.cleanup()

    def test_the_youtube_refs_band_blocks_only_when_it_is_strong_enough(self):
        Y.make(self.d)
        band = {"text_words": {"p25": 3, "med": 5, "p75": 8, "dir": "max", "n": 9}}  # our test post: 10 words (the link placeholder is not one)
        self.bands.write_text(json.dumps({"mode": "calibration", "proven": 9, "authors": 5, "bands": band}))
        self.assertTrue(any("text_words 10" in b and "p75 8" in b for b in Y.check(self.d)[0]))
        self.bands.write_text(json.dumps({"mode": "calibration", "proven": 9, "authors": 3, "bands": band}))
        bad, warn = Y.check(self.d)
        self.assertFalse(any("text_words" in b for b in bad)); self.assertTrue(any("warn only" in w for w in warn))

    def test_the_same_words_with_the_film_link_in_place_of_the_comment_pointer(self):
        Y.make(self.d)
        yt = json.loads((self.d / Y.FILE).read_text())
        self.assertEqual(yt["text"], LI.replace("Cały film: link w pierwszym komentarzu.", "Cały film: {{LONG_URL}}"))
        self.assertEqual(yt["images"], ["yt_01.png"])
        self.assertEqual(Image.open(self.d / "yt_01.png").size, (1350, 1350))  # the 4:5 graphic whole on a square
        bad, warn = Y.check(self.d)
        self.assertEqual(bad, [])
        self.assertTrue(any("not filled" in w for w in warn), warn)

    def test_the_renderers_own_square_wins_over_padding_unless_it_is_stale(self):
        import os
        Image.new("RGB", (1080, 1080), "red").save(self.d / "grafika_1x1.png")
        Y.make(self.d)
        self.assertEqual(Image.open(self.d / "yt_01.png").size, (1080, 1080))  # the square layout itself
        st = (self.d / "grafika.png").stat().st_mtime
        os.utime(self.d / "grafika_1x1.png", (st - 60, st - 60))  # a new 4:5 page after the square: the square is stale
        Y.make(self.d)
        self.assertEqual(Image.open(self.d / "yt_01.png").size, (1350, 1350))
        self.assertEqual(Y.images(self.d), ["grafika.png"])  # a square never counts as a picture of its own

    def test_only_the_pointer_sentence_goes_the_rest_of_its_line_stays(self):  # review 2026-12-06 r2 code-1
        self.assertEqual(Y.youtube_text("Wnioski z testu: trzy błędy. Link w komentarzu.\nPytanie?"),
                         "Wnioski z testu: trzy błędy.\nCały film: {{LONG_URL}}\nPytanie?")
        self.assertEqual(Y.youtube_text("A\n\nCały film: link w pierwszym komentarzu.\n\nB"), "A\n\nCały film: {{LONG_URL}}\n\nB")
        self.assertEqual(Y.main(["fill", "https://youtu.be/abc123def45"]), 2)  # a URL and no folder: usage, not silence

    def test_a_carousel_brings_its_slides_in_order(self):
        (self.d / "grafika.png").unlink()
        for i in (2, 1, 3): Image.new("RGB", (1080, 1350)).save(self.d / f"slide_{i:02d}.png")
        Image.new("RGB", (1080, 1080)).save(self.d / "slide_01_1x1.png")
        self.assertEqual(Y.images(self.d), ["slide_01.png", "slide_02.png", "slide_03.png"])

    def test_drift_from_linkedin_a_pointer_and_hashtags_fail(self):
        Y.make(self.d)
        yt = json.loads((self.d / Y.FILE).read_text())
        yt["text"] = yt["text"].replace("zmyślenia", "błędy") + "\n#AI"
        (self.d / Y.FILE).write_text(json.dumps(yt))
        bad, _ = Y.check(self.d)
        self.assertTrue(any("drifted" in b for b in bad), bad)
        self.assertTrue(any("hashtags" in b for b in bad), bad)

    def test_fill_puts_the_url_and_the_text_still_matches_its_source(self):
        Y.make(self.d)
        self.assertTrue(Y.fill("https://youtu.be/abc123def45", self.d))
        self.assertIn("https://youtu.be/abc123def45", json.loads((self.d / Y.FILE).read_text())["text"])
        self.assertEqual(json.loads((self.d / "linkedin.json").read_text())["first_comment"], "Cały film: https://youtu.be/abc123def45")  # LinkedIn too
        self.assertEqual(Y.check(self.d), ([], []))
        for bad in ("https://example.com/x", "https://www.youtube.com/redirect?q=https://evil.example", "https://youtu.be/short"):
            with self.assertRaises(ValueError): Y.fill(bad, self.d)
        Y.make(self.d)  # a new make after fill keeps the link (it reads the filled LinkedIn comment)
        self.assertIn("https://youtu.be/abc123def45", json.loads((self.d / Y.FILE).read_text())["text"])
        self.assertEqual(Y.check(self.d), ([], []))

    def test_images_over_the_limit_or_a_wrong_shape_fail(self):
        Y.make(self.d)
        Image.new("RGB", (3000, 500)).save(self.d / "wide.png")
        yt = json.loads((self.d / Y.FILE).read_text())
        Image.new("RGB", (3000, 500)).save(self.d / "yt_02.png")
        yt["images"] = ["yt_02.png"] * 11
        (self.d / Y.FILE).write_text(json.dumps(yt))
        bad, _ = Y.check(self.d)
        self.assertTrue(any("11 images" in b for b in bad), bad)
        yt["images"] = ["../linkedin.json"]; (self.d / Y.FILE).write_text(json.dumps(yt))
        self.assertTrue(any("not a yt_NN.png" in b for b in Y.check(self.d)[0]))
        self.assertTrue(any("aspect" in b for b in bad), bad)
        self.assertTrue(any("square" in b for b in bad), bad)

    def test_squares_older_than_their_pictures_or_a_changed_count_fail(self):  # review 2026-12-06 r3 code-1 / data-1
        import os
        Y.make(self.d)
        st = (self.d / "grafika.png").stat().st_mtime
        os.utime(self.d / "yt_01.png", (st - 60, st - 60))  # the graphic redrawn after make
        self.assertTrue(any("older than grafika.png" in b for b in Y.check(self.d)[0]))
        Y.make(self.d)
        self.assertEqual(Y.check(self.d)[0], [])
        Image.new("RGB", (1080, 1080)).save(self.d / "grafika_1x1.png")  # a new native square after make
        os.utime(self.d / "yt_01.png", (st - 60, st - 60))
        self.assertTrue(any("older than" in b for b in Y.check(self.d)[0]))
        (self.d / "grafika.png").unlink(); (self.d / "grafika_1x1.png").unlink()
        for i in (1, 2, 3): Image.new("RGB", (1080, 1350)).save(self.d / f"slide_{i:02d}.png")
        self.assertTrue(any("the source now picks" in b for b in Y.check(self.d)[0]))
        Y.make(self.d)
        self.assertEqual(Y.check(self.d)[0], [])

    def test_the_post_links_the_film_in_the_linkedin_comment_and_fill_refuses_a_wrong_folder(self):  # r3 code-2 / code-3
        Y.make(self.d); Y.fill("https://youtu.be/abc123def45", self.d)
        yt = json.loads((self.d / Y.FILE).read_text())
        yt["text"] = yt["text"].replace("abc123def45", "zzz999zzz99"); (self.d / Y.FILE).write_text(json.dumps(yt))
        self.assertTrue(any("is not the film" in b for b in Y.check(self.d)[0]))
        self.assertEqual(Y.main(["fill", "https://youtu.be/abc123def45", str(self.d / "nope")]), 1)

    def test_an_own_youtube_text_and_picked_slides_make_the_post(self):  # Kamil 2026-12-06: a format of its own per platform
        (self.d / "grafika.png").unlink()
        for i in (1, 2, 3): Image.new("RGB", (1080, 1350)).save(self.d / f"slide_{i:02d}.png")
        (self.d / Y.SOURCE).write_text(json.dumps({"text": "Krótko: AI zgaduje.\n\nA Ty?", "images": ["slide_01.png", "slide_03.png"]}))
        Y.make(self.d)
        yt = json.loads((self.d / Y.FILE).read_text())
        self.assertEqual(yt["text"], "Krótko: AI zgaduje.\n\nA Ty?\n\nCały film: {{LONG_URL}}")  # the link line added
        self.assertEqual(yt["images"], ["yt_01.png", "yt_02.png"])
        self.assertEqual(Y.check(self.d)[0], [])
        (self.d / Y.SOURCE).write_text(json.dumps({"text": "Krótko: AI zgaduje.\n\nA Ty?", "images": ["slide_01.png", "slide_02.png"]}))
        self.assertTrue(any("the source now picks" in b for b in Y.check(self.d)[0]))  # review code-1: same count, other slide
        (self.d / Y.SOURCE).write_text(json.dumps({"text": "Inny tekst.", "images": ["slide_01.png", "slide_03.png"]}))
        self.assertTrue(any("drifted from youtube.json" in b for b in Y.check(self.d)[0]))
        (self.d / Y.SOURCE).write_text(json.dumps({"text": "x", "images": ["../linkedin.json"]}))
        self.assertTrue(any("not a grafika.png / slide_NN.png" in b for b in Y.check(self.d)[0]))
        (self.d / Y.SOURCE).write_text(json.dumps({"text": "W 7 krokach.", "images": ["slide_01.png"]}))
        Y.make(self.d)
        self.assertTrue(any("film does not say: 7" in b for b in Y.check(self.d, said={"3"})[0]))
        self.assertTrue(Y.fill("https://youtu.be/abc123def45", self.d))
        self.assertIn("abc123def45", json.loads((self.d / Y.FILE).read_text())["text"])
        self.assertFalse(any("123" in b for b in Y.check(self.d, said={"7"})[0]))  # the link's digits are not the post's numbers
        self.assertFalse(any("drifted" in b for b in Y.check(self.d)[0]))  # a filled link is the same post

    def test_no_file_is_a_problem(self):
        self.assertIn("no youtube_post.json", Y.check(self.d)[0][0])


if __name__ == "__main__":
    unittest.main()
