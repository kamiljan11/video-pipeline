"""blog_ref.py (refs with proof of reach, bands), blog_art.py (post/carousel drawings re-used as blog pictures),
blog_ready.py (video slot + ready gate) and the slot in article_check / publish_post; no network"""
import email.message
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_article import YT, article, save

import article_check as A
import blog_art as BA
import blog_ready as BR
import blog_ref as R
import publish_post as P

DRAWING = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 400" width="100%"><rect x="10" y="10" width="480" height="380" fill="#22D3EE" stroke="#16181d" stroke-width="6"/><text x="250" y="200" font-size="40">objaw</text></svg>'
HAS_INKSCAPE = shutil.which("inkscape") is not None


def social(d: Path) -> Path:
    """a posts-carousels output like ~/Dane/social-<film>: one carousel with two drawn slides + caption alt, one post"""
    k = d / "karuzele" / "k1"; k.mkdir(parents=True)
    (k / "carousel.json").write_text(json.dumps({"slides": [{"type": "hook", "title": "T", "art": "s01.svg"},
                                                            {"type": "idea", "text": "bez rysunku"},
                                                            {"type": "call", "call": "C", "art": "s03.svg"}]}))
    (k / "caption.json").write_text(json.dumps({"alt": ["Mapa z siedmioma punktami, w których AI zawodzi", "", "Wachlarz kart"]}))
    for n in ("s01.svg", "s03.svg"): (k / n).write_text(DRAWING)
    p = d / "posty" / "p1"; p.mkdir(parents=True)
    (p / "grafika.json").write_text(json.dumps({"type": "split", "art": "art.svg"}))
    (p / "art.svg").write_text(DRAWING.replace("500 400", "300 600"))
    return d


class RefTest(unittest.TestCase):
    HTML = ("<html><body><nav><p>menu menu menu menu menu menu menu menu menu</p></nav><article>"
            "<p>2026 by me</p><p>" + "lead word " * 20 + "</p><h2>One</h2><p>" + "body " * 300 + "<h2>Two</h2>"  # unclosed <p>
            "<p>" + "more " * 100 + "</p><img src='a.png' width='800'><img src='avatar.png'><ul><li>x y</li></ul>"
            "<p>What do you think?</p><a href='/s'>Subscribe</a></article><footer><p>foot</p></footer></body></html>")

    def test_measure_html_counts_the_article_only(self):
        m = R.measure_html(self.HTML)
        self.assertEqual(m["h2"], 2)
        self.assertEqual(m["lead_words"], 40)  # the byline "2026 by me" is too short to be the lead
        self.assertEqual(m["para_max"], 300)   # the unclosed <p> ends at the next <h2>, it does not swallow the page
        self.assertEqual(round(m["visuals_per_1000"] * m["words"] / 1000), 1)  # the avatar is not a picture
        self.assertEqual((m["lists"], m["cta"], m["ends_question"]), (1, 1, True))

    def test_qualifies_needs_points_and_beating_the_site(self):
        self.assertFalse(R.qualifies(150, [1, 2, 3])[0])
        self.assertFalse(R.qualifies(500, [1, 2])[0])          # no typical post to beat
        self.assertFalse(R.qualifies(600, [500, 600, 700])[0])  # a corporate blog: every post is big
        ok, why = R.qualifies(300, [2, 3, 4])
        self.assertTrue(ok, why)

    def test_bands_drop_unmeasurable_and_use_p10_p90(self):
        refs = [{"ok": True, "url": f"u{i}", "hn": {"link": "l", "points": 300, "comments": 9}, "metrics": {**R._metrics(["w " * 50] * k, [], k, 1, 0, 0)}}
                for i, k in enumerate(range(10, 21))]
        refs.append({"ok": True, "url": "idx", "hn": {"link": "l", "points": 999, "comments": 1}, "metrics": R._metrics(["a b"], [], 0, 0, 0, 0)})
        b = R.bands(refs)
        self.assertEqual(len(b["refs"]), 11)  # the 2-word index page is out
        self.assertEqual((b["bands"]["h2"]["lo"], b["bands"]["h2"]["hi"]), (11.0, 19.0))

    def test_check_blocks_only_listed_metrics_and_applies_fixed_rules(self):
        with tempfile.TemporaryDirectory() as t:
            a = article(Path(t))
        m = R.measure_article(a)
        bands = {"block": ["words_per_h2", "ends_question"], "fixed": {"ends_question": True},
                 "bands": {"words_per_h2": {"lo": 1, "hi": m["words_per_h2"] - 1, "median": 2, "n": 5},
                           "lists": {"lo": 50, "hi": 60, "median": 55, "n": 5}, "ends_question": {"share_true": 0.0, "n": 5}}}
        bad, warn = R.check(a, bands)
        self.assertEqual(len(bad), 1); self.assertIn("words_per_h2", bad[0])
        self.assertEqual(len(warn), 1); self.assertIn("lists", warn[0])  # outside, but not blocking
        a["body"]["pl"]["blocks"][-1]["text"] = "Koniec."
        self.assertTrue(any("ends_question" in x for x in R.check(a, bands)[0]))  # our rule beats 0/11 refs

    def test_bands_file_in_the_repo_is_valid(self):
        b = json.loads(R.BANDS.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(b["refs"]), 5)
        self.assertTrue(all(r["points"] >= R.MIN_POINTS for r in b["refs"]))
        self.assertTrue(set(b["block"]) <= set(b["bands"]))


class EntrySpanTest(unittest.TestCase):
    SRC = """export const posts: Post[] = [
  {
    // Kamil's note: an apostrophe in a comment, a { brace } too
    title: "A {tricky} \\"title\\"",
    meta: { lang: "pl" },
    slug: "second-key",
    blocks: [{ t: "p", text: "it's } here" }],
  },
  /* block comment with slug: "second-key" inside */
  {
    slug: "next",
    blocks: [],
  },
];
"""

    def test_span_skips_comments_and_strings_and_ends_at_its_own_brace(self):
        a, b = P.entry_span(self.SRC, "second-key") or (0, 0)
        chunk = self.SRC[a:b]
        self.assertTrue(chunk.lstrip().startswith("{") and chunk.endswith("},"), chunk)
        self.assertNotIn("next", chunk)
        self.assertIsNone(P.entry_span(self.SRC, "nope"))
        out = P.replace_post(self.SRC, '  { slug: "second-key", blocks: [] },', "second-key")
        self.assertIn('slug: "next"', out); self.assertNotIn("tricky", out)

    @unittest.skipUnless((P.REPO / P.POSTS).is_file(), "no clone of the site")
    def test_every_real_post_spans_alone(self):
        src = (P.REPO / P.POSTS).read_text(encoding="utf-8")
        slugs = re.findall(r'(?:"slug"|slug):\s*"([^"]+)"', src)
        spans = [P.entry_span(src, x) for x in slugs]
        self.assertTrue(all(spans), slugs)
        for x, sp in zip(slugs, spans, strict=True):
            assert sp is not None
            self.assertEqual(re.findall(r'(?:"slug"|slug):\s*"([^"]+)"', src[sp[0]:sp[1]]), [x])


class BotPromptTest(unittest.TestCase):
    SRC = "x `- Blog, 11 posts so far: kamiljan.com/blog/a (y). Point people to them.` z"

    def test_new_post_named_counted_and_template_safe(self):
        out = P.add_bot_post(self.SRC, "nowy", "AI says done `code` ${x}")
        self.assertIn("12 posts so far", out)
        self.assertIn("kamiljan.com/blog/nowy (AI says done 'code' $ {x}). Point", out)
        self.assertEqual(P.add_bot_post(out, "nowy", "again"), out)  # --update: already there
        with self.assertRaises(SystemExit): P.add_bot_post("no blog line", "nowy", "b")

    def test_a_slug_that_prefixes_a_listed_one_is_still_added(self):
        src = "`- Blog, 1 post so far: kamiljan.com/blog/bramki-dla-agenta (y). Point people to them.`"
        out = P.add_bot_post(src, "bramki", "b")
        self.assertIn("2 posts so far", out); self.assertIn("kamiljan.com/blog/bramki (b). Point", out)

    def test_blurb_stays_on_its_line_and_never_carries_the_tail(self):
        src = "`- Blog, 1 post so far: kamiljan.com/blog/old (y). Point people to them.`"
        out = P.add_bot_post(src, "nowy", "a (b)\nc. Point people to them.")
        self.assertEqual(out.count("Point people to them"), 1); self.assertNotIn("\n", out)
        self.assertIn("kamiljan.com/blog/nowy (a b c;.). Point people to them.`", out)

    def test_new_post_becomes_the_newest_in_the_sites_e2e(self):
        src = 'x.blog-item h2 a").first();\n  await expect(first).toHaveAttribute("href", "/blog/old");\n"/blog/old"'
        out = P.set_newest(src, "nowy")
        self.assertIn('toHaveAttribute("href", "/blog/nowy")', out); self.assertTrue(out.endswith('"/blog/old"'))
        with self.assertRaises(SystemExit): P.set_newest("nothing", "nowy")


class PicturesTest(unittest.TestCase):
    def test_a_filled_slot_poster_is_converted_with_the_pictures(self):
        a = {"cover": {"src": "cover.png"}, "youtube": None,
             "body": {"pl": {"blocks": [{"t": "img", "src": "a.png"}, {"t": "youtube", "id": None, "poster": "frame.png"}]}}}
        self.assertEqual(P.pictures(a), ["a.png", "cover.png"])  # --no-video: the slot is dropped, its poster is not shipped
        a["youtube"] = YT
        self.assertEqual(P.pictures(a), ["a.png", "cover.png", "frame.png"])


class UnmarkTest(unittest.TestCase):
    def test_no_film_marker_survives_in_any_field(self):
        b = {"lead": "[film](#film)", "description": "x [a](#film)", "blocks": [{"t": "img", "src": "a.png", "caption": "see [the film](#film)"},
                                                                               {"t": "list", "items": ["[f](#film)"]}]}
        out = json.dumps(P.unmark(b), ensure_ascii=False)
        self.assertNotIn("#film", out)
        self.assertIn("see the film (wideo dodam tutaj, gdy wyjdzie)", out)
        self.assertIn("the video goes here once it is out", json.dumps(P.unmark(b, "en")))


class FetchTest(unittest.TestCase):
    def test_get_retries_a_network_error_or_5xx_once_and_not_a_404(self):
        err = lambda code: urllib.error.HTTPError("https://x", code, "e", email.message.Message(), None)
        with mock.patch.object(R.time, "sleep"):
            for side, calls in ((urllib.error.URLError("dns"), 2), (err(503), 2), (err(404), 1)):
                with mock.patch.object(R.urllib.request, "urlopen", side_effect=side) as u, self.assertRaises(urllib.error.URLError):
                    R._get("https://example.com/a")
                self.assertEqual(u.call_count, calls, side)
        with self.assertRaises(ValueError): R._get("http://example.com/a")

    def test_check_fails_closed_on_a_blocking_metric_without_a_band(self):
        with tempfile.TemporaryDirectory() as t:
            bad, _ = R.check(article(Path(t)), {"block": ["para_max"], "bands": {}})
            self.assertTrue(any("no band" in x for x in bad), bad)


class ArtTest(unittest.TestCase):
    def test_art_problems_mirror_the_posts_sanitizer(self):
        self.assertEqual(BA.art_problems(DRAWING), [])
        for evil in ('<svg><script>x</script></svg>', '<svg><image href="http://x"/></svg>', '<svg><rect onload="x"/></svg>',
                     '<svg><rect style="fill:url(http://x)"/></svg>', '<svg><!ENTITY x></svg>', 'not svg'):
            self.assertTrue(BA.art_problems(evil), evil)

    def test_resolve_takes_the_drawing_not_the_slide_and_its_alt(self):
        with tempfile.TemporaryDirectory() as t:
            s = social(Path(t))
            _spec, art, alt = BA.resolve(f"{s}/karuzele/k1/carousel.json#1")
            self.assertEqual(art.name, "s01.svg")
            self.assertIn("Mapa", alt or "")
            self.assertEqual(BA.resolve(f"{s}/posty/p1/grafika.json")[1].name, "art.svg")
            for bad in ("#2", "#9", ""):  # a slide without a drawing, out of range, no slide number
                with self.assertRaises(ValueError, msg=bad): BA.resolve(f"{s}/karuzele/k1/carousel.json{bad}")
            with self.assertRaises(ValueError): BA.resolve(f"{s}/posty/p1/grafika.json#1")

    def test_layout_is_landscape_row_inside_the_margins(self):
        boxes = BA.layout([(500, 400), (300, 600)])
        self.assertEqual(len(boxes), 2)
        self.assertAlmostEqual(boxes[0][3], boxes[1][3])  # one common height
        self.assertGreaterEqual(boxes[0][0], BA.MARGIN - 0.01)
        self.assertLessEqual(boxes[-1][0] + boxes[-1][2], BA.W - BA.MARGIN + 0.01)
        self.assertLessEqual(boxes[0][3], BA.H - 2 * BA.MARGIN + 0.01)

    def test_frame_keeps_each_viewbox_and_adds_no_words(self):
        f = BA.frame([DRAWING, DRAWING], "#FAFAF8")
        self.assertEqual(f.count('viewBox="0 0 500 400"'), 2)
        self.assertEqual(f.count("<text"), 2)  # only the drawings' own labels, no slide text
        self.assertEqual(BA.art_problems(f), [])

    @unittest.skipUnless(HAS_INKSCAPE, "inkscape not installed (the logic runs in the fake-raster test below)")
    def test_build_with_inkscape_draws_1600x900(self):
        self._build_and_check(real=True)

    def test_build_and_check_record_origin_alt_and_stale_sources(self):
        """runs everywhere (CI has no inkscape): the raster step is faked, the plan, manifest and gate are real"""
        def fake(svg: str, dst: Path) -> None:
            self.assertEqual(BA.art_problems(svg), []); dst.write_bytes(b"png")
        with mock.patch.object(BA, "rasterise", fake): self._build_and_check(real=False)

    def test_rasterise_failures_raise_and_never_keep_an_old_picture(self):
        with tempfile.TemporaryDirectory() as t:
            dst = Path(t) / "old.png"; dst.write_bytes(b"from an earlier build")
            fail = subprocess.CompletedProcess([], 1, "", "boom")
            with mock.patch.object(BA.subprocess, "run", return_value=fail), self.assertRaises(RuntimeError): BA.rasterise(DRAWING, dst)
            self.assertFalse(dst.exists())
            with mock.patch.object(BA.subprocess, "run", side_effect=subprocess.TimeoutExpired("inkscape", 1)), self.assertRaises(RuntimeError):
                BA.rasterise(DRAWING, dst)

    def _build_and_check(self, real: bool):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "art"; d.mkdir()
            s = social(Path(t))
            (d / "nowy.svg").write_text(DRAWING)
            (d / BA.PLAN).write_text(json.dumps({"pictures": [
                {"out": "mapa.png", "from": [f"{s}/karuzele/k1/carousel.json#1", f"{s}/posty/p1/grafika.json"], "alt": {"en": "A map with seven spots where AI lets you down"}},
                {"out": "nowy.png", "fresh": "nowy.svg", "why": "short", "alt": {"pl": "Nowy rysunek do tej sekcji artykułu", "en": "A new drawing for this section of the post"}}]}))
            recs = BA.build(d)
            self.assertEqual([r["origin"] for r in recs], ["reuse", "fresh"])
            self.assertIn("Mapa", recs[0]["alt"]["pl"])  # taken from the carousel's caption.json
            if real:
                import cv2
                self.assertEqual(cv2.imread(str(d / "mapa.png")).shape[:2], (BA.H, BA.W))
            img = lambda src, alt: {"t": "img", "src": src, "alt": alt, "caption": "c", "width": BA.W, "height": BA.H}
            (d / "article.json").write_text(json.dumps({"body": {"pl": {"blocks": [img("mapa.png", "Mapa siedmiu miejsc, w których AI zawodzi"), img("nowy.png", "Nowy rysunek do tej sekcji artykułu")]},
                                                                  "en": {"blocks": [img("mapa.png", "A map with seven spots where AI fails"), img("inny.png", "x" * 30)]}}}))
            bad = " | ".join(BA.check(d))
            self.assertIn("nowy.png: a fresh drawing says why", bad)
            self.assertIn("inny.png': not made by blog_art", bad)
            (s / "karuzele" / "k1" / "s01.svg").write_text(DRAWING.replace("#22D3EE", "#B4442E"))
            self.assertIn("changed since the build", " | ".join(BA.check(d)))


class SlotTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = Path(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def draft(self) -> dict:
        """the test article before the film is up: no URL, one empty slot per language, film links as [label](#film)"""
        a = article(self.d, youtube=None)
        for lang, b in a["body"].items():
            b["lead"] = b["lead"].replace(f"({YT})", "(#film)")
            for x in b["blocks"]:
                if x["t"] == "p": x["text"] = x["text"].replace(f"({YT})", "(#film)")
            b["blocks"].insert(1, {"t": "youtube", "id": None, "title": f"Film do artykułu {lang}", "poster": "cover.png"})
        save(self.d, a)
        return a

    def test_draft_with_an_empty_slot_passes_and_ready_without_url_fails(self):
        a = self.draft()
        self.assertEqual(A.problems(self.d), [])
        a["status"] = "ready"; save(self.d, a)
        self.assertIn('status "ready" without', " | ".join(A.problems(self.d)))

    def test_draft_needs_the_film_marker_in_the_lead_and_ending(self):
        a = self.draft()
        a["body"]["pl"]["lead"] = a["body"]["pl"]["lead"].replace("(#film)", "(https://example.org/x)"); save(self.d, a)
        self.assertIn("(pl): the film ](#film) is not linked in the lead", " | ".join(A.problems(self.d)))

    def test_slot_must_match_the_film_and_have_a_poster(self):
        a = self.draft()
        a["youtube"] = YT; save(self.d, a)
        self.assertIn("slot is empty but", " | ".join(A.problems(self.d)))
        a["body"]["pl"]["blocks"][1].update(id="zzzzzzzzzzz", poster="nope.png"); save(self.d, a)
        bad = " | ".join(A.problems(self.d))
        self.assertIn("is not the film", bad); self.assertIn("poster 'nope.png' not in", bad)

    def test_fill_sets_url_and_every_slot(self):
        self.draft()
        self.assertEqual(BR.fill(self.d, YT), "abcdefghijk")
        a = BR.load(self.d)
        self.assertEqual(a["youtube"], YT)
        self.assertEqual(BR.embed_state(a), ([], "filled"))
        self.assertNotIn("#film", json.dumps(a))  # every draft link now points at the film
        self.assertIn(f"[Obejrzyj film na YouTube]({YT})", a["body"]["pl"]["lead"])
        self.assertEqual(A.problems(self.d), [])
        with self.assertRaises(ValueError): BR.fill(self.d, "https://evil.example/watch?v=abcdefghijk")

    def test_a_marker_left_after_the_url_fails(self):
        a = self.draft()
        BR.fill(self.d, YT)
        a = BR.load(self.d); a["body"]["en"]["blocks"][-1]["text"] = "See [the film](#film). Which gate first?"; save(self.d, a)
        self.assertIn("(en): a ](#film) link is left", " | ".join(A.problems(self.d)))

    def test_mark_refuses_without_the_film_and_writes_nothing(self):
        self.draft()
        bad = BR.mark(self.d, None)
        self.assertTrue(any("the long is not up yet" in x for x in bad))
        self.assertNotEqual(BR.load(self.d).get("status"), "ready")

    def test_mark_writes_ready_only_when_every_gate_is_green_and_the_slot_filled(self):
        self.draft()
        with mock.patch.object(BR, "gates", return_value=([], [], "filled")):
            self.assertEqual(BR.mark(self.d, None), [])
        self.assertEqual(BR.load(self.d)["status"], "ready")
        with mock.patch.object(BR, "gates", return_value=(["blog_ref: lead_words = 90"], [], "filled")):
            self.assertEqual(BR.mark(self.d, None), ["blog_ref: lead_words = 90"])

    def test_cli_return_codes(self):
        self.draft()
        with mock.patch.object(BR, "gates", return_value=([], ["w"], "pending")):
            self.assertEqual(BR.main(["status", str(self.d)]), 0)
        with mock.patch.object(BR, "gates", return_value=(["x"], [], "pending")):
            self.assertEqual(BR.main(["status", str(self.d)]), 1)
            self.assertEqual(BR.main(["mark", str(self.d)]), 1)
        self.assertEqual(BR.main(["status", str(self.d), "--words"]), 2)  # a flag without its file is usage, not a traceback
        self.assertEqual(BR.main(["fill", str(self.d), "https://example.com/v"]), 1)
        self.assertEqual(BR.main(["fill", str(self.d), YT]), 0)

    def test_gates_report_an_unreadable_bands_file(self):
        self.draft()
        with mock.patch.object(BR.blog_ref, "BANDS", self.d / "missing.json"):
            bad, _, _ = BR.gates(self.d, None)
        self.assertTrue(any("not readable" in x for x in bad), bad)

    def test_embed_state_wants_one_slot_per_language(self):
        a = self.draft()
        a["body"]["en"]["blocks"] = [x for x in a["body"]["en"]["blocks"] if x["t"] != "youtube"]
        self.assertEqual(BR.embed_state(a)[0], ["(en) video slot: want exactly one youtube block, got 0"])

    def test_publish_drops_the_empty_slot_then_update_fills_it_in_place(self):
        a = self.draft()
        entry = P.ts_post(a, a["slug"])
        self.assertNotIn('"t": "youtube"', entry)  # --no-video: the slot is left out
        self.assertNotIn("#film", entry)  # and the draft's film links go out as plain words
        self.assertIn("Obejrzyj film na YouTube (wideo dodam tutaj, gdy wyjdzie).", entry)  # the reader learns the video comes later
        src = 'export const POSTS: Post[] = [\n  {\n    slug: "old",\n    body: { pl: { text: "a } brace in a string" } },\n  },\n];\n'
        live = P.add_post(src, entry, a["slug"])
        BR.fill(self.d, YT)
        a = BR.load(self.d)
        new_entry = P.ts_post(a, a["slug"])
        post = json.loads(new_entry.strip().rstrip(","))
        vids = [x for x in post["body"]["pl"]["blocks"] if x["t"] == "youtube"]
        self.assertEqual(vids, [{"t": "youtube", "id": "abcdefghijk", "title": "Film do artykułu pl", "poster": "/blog/bramki-dla-agenta/cover.webp"}])
        self.assertEqual(post["body"]["pl"]["blocks"].index(vids[0]), 1)  # where the writer put the slot, not auto-placed
        upd = P.replace_post(live, new_entry, a["slug"])
        self.assertEqual(upd.count("bramki-dla-agenta\""), live.count("bramki-dla-agenta\""))  # replaced, not added
        self.assertIn('"id": "abcdefghijk"', upd)
        self.assertIn('slug: "old",\n    body: { pl: { text: "a } brace in a string" } },\n  },', upd)  # the old post untouched
        with self.assertRaises(SystemExit): P.replace_post(src, new_entry, a["slug"])

    def test_publish_cli_refuses_no_url_unless_no_video(self):
        self.draft()
        run = lambda *x: subprocess.run([sys.executable, str(ROOT / "publish_post.py"), str(self.d), "--repo", str(self.d / "nope"), *x],
                                        cwd=ROOT, capture_output=True, text=True, check=False)
        r = run()
        self.assertNotEqual(r.returncode, 0); self.assertIn("--no-video", r.stderr)
        r = run("--no-video")
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("(no film yet)", r.stdout)
        self.assertNotEqual(run("--update").returncode, 0)  # --update needs the URL
        (self.d / BA.PLAN).write_text(json.dumps({"pictures": []}))  # on the blog path every blog gate runs before a PR
        r = run("--no-video")
        self.assertNotEqual(r.returncode, 0); self.assertIn("blog_art", r.stdout)


if __name__ == "__main__":
    unittest.main()
