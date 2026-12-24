"""publish_check: the publish step after the long's upload is a file with proof, checked (Kamil 2026-12-08)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import publish_check as pc


class PublishCheck(unittest.TestCase):
    def setUp(self):
        clock = mock.patch.object(pc.crosspost, "utc_now", return_value=pc.instant("2026-12-19T12:00:00Z"))  # the fixture day
        clock.start(); self.addCleanup(clock.stop)
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.d = Path(t.name); self.out = self.d / "out"; (self.out / "publish").mkdir(parents=True)
        (self.out / "publish" / "ab.png").write_bytes(b"png")
        self.p1 = self.d / "posty" / "p1" / "linkedin.json"; self.p1.parent.mkdir(parents=True); self.p1.write_text("{}")
        self.p2 = self.d / "posty" / "p2" / "linkedin.json"; self.p2.parent.mkdir(parents=True); self.p2.write_text("{}")
        (self.p2.parent / "linkedin.published.json").write_text(json.dumps({"state": "published", "at": "2026-12-09T07:31Z"}))
        # the crosspost rule (style/crosspost.json): a short on YouTube has its LinkedIn video post, the blog its article card
        self.s1 = self.d / "shorts" / "s01" / "linkedin.json"; self.s1.parent.mkdir(parents=True)
        self.s1.write_text(json.dumps({"text": "t", "video": "short.mp4", "first_comment": "Short: https://youtube.com/shorts/DRqKcY0JsOk"}))
        self.art = self.d / "artykul" / "linkedin.json"; self.art.parent.mkdir(parents=True)
        self.art.write_text(json.dumps({"text": "t", "article": {"url": "https://kamiljan.com/blog/x/", "title": "x"}}))
        (self.art.parent / "grafika.png").write_bytes(b"png")
        self.queue = self.d / "queue.jsonl"
        self.queue.write_text("".join(json.dumps(x) + "\n" for x in (
            {"when": "2026-12-10T08:30+01:00", "spec": str(self.p1), "approve": "x"},
            {"when": "2026-12-19T19:30+01:00", "spec": str(self.s1), "approve": "x"},
            {"when": "2026-12-11T08:30+01:00", "spec": str(self.art), "approve": "x"})))
        self.pub = {"youtube": {"video_id": "Y9b6oxJnbE0"}, "ab_test": {"pairs": 3, "proof": "publish/ab.png"},
                    "yt_posts": [{"id": "p1", "at": "2026-12-10T07:30Z", "linkedin": str(self.p1)},
                                 {"id": "p2", "at": "2026-12-09T07:30Z", "linkedin": str(self.p2)}],
                    "linkedin": [str(self.p1), str(self.p2)],
                    "shorts": [{"video_id": "DRqKcY0JsOk", "publish_at": "2026-12-19T16:00:00Z"}],
                    "blog": {"url": "https://kamiljan.com/blog/x", "http": 200, "checked_at": "2026-12-09T20:10Z"}}

    def check(self):
        (self.out / "publish.json").write_text(json.dumps(self.pub))
        return pc.problems(self.out, self.queue)

    def test_complete_publish_passes(self):
        self.assertEqual(self.check(), [])  # 07:30Z == 08:30+01:00; p2 already published

    def test_no_file_is_a_failure(self):
        self.assertIn("no ", pc.problems(self.out, self.queue)[0])

    def test_each_gap_is_named(self):
        self.pub["ab_test"] = {"pairs": 2, "proof": "publish/missing.png"}
        self.pub["yt_posts"][0]["at"] = "2026-12-10T09:30+01:00"
        self.pub["yt_posts"].append({"id": "p3", "at": "2026-12-11T07:30", "linkedin": str(self.p1)})
        self.pub["linkedin"].append(str(self.d / "posty" / "k1" / "linkedin.json"))  # the k1 carousel of 2026-12-08
        self.pub["blog"] = {"url": "https://kamiljan.com/blog/x"}
        del self.pub["youtube"]
        bad = "\n".join(self.check())
        for want in ("video_id missing", "pairs 2 < 3", "ab_test.proof", "!= its LinkedIn time", "p3: 'at'",
                     "k1/linkedin.json neither in the queue nor published", "not seen live"):
            self.assertIn(want, bad)

    def test_bad_values_and_a_broken_queue_are_named_failures(self):
        """pg-review 2026-12-09: pairs "three" raised ValueError, a list publish.json AttributeError, a broken queue line was
        skipped and showed up as a missing post"""
        self.pub["ab_test"]["pairs"] = "three"
        self.assertTrue(any("ab_test.pairs" in b for b in self.check()))
        (self.out / "publish.json").write_text("[]")
        self.assertIn("not an object", pc.problems(self.out, self.queue)[0])
        for k, v in (("ab_test", "x"), ("youtube", []), ("yt_posts", ["p1"])):  # round 2 data: AttributeError before
            bad = dict(self.pub, **{k: v}); (self.out / "publish.json").write_text(json.dumps(bad))
            self.assertTrue(any(k in b for b in pc.problems(self.out, self.queue)), k)
        self.pub["ab_test"]["pairs"] = 3
        with self.queue.open("a") as f: f.write("{broken\n")
        bad = self.check()
        self.assertTrue(any("queue.jsonl:4 is not JSON" in b for b in bad), bad)

    def test_a_relative_or_linked_spec_path_is_the_same_post(self):
        link = self.d / "posty_link"; link.symlink_to(self.d / "posty")
        self.pub["linkedin"][0] = str(link / "p1" / "linkedin.json")
        self.pub["yt_posts"][0]["linkedin"] = str(link / "p1" / "linkedin.json")
        self.assertEqual(self.check(), [])

    def test_a_short_or_the_article_missing_on_linkedin_is_named(self):
        """2026-12-19: 11 shorts of "Ile kosztuje AI" on YouTube, none on LinkedIn; the blog had no article card either"""
        self.pub["shorts"].append({"video_id": "uUNguA8vjIc", "publish_at": "2026-12-20T16:00:00Z"})
        self.pub["blog"]["url"] = "https://kamiljan.com/blog/y"
        bad = "\n".join(self.check())
        self.assertIn("short uUNguA8vjIc", bad)
        self.assertNotIn("DRqKcY0JsOk", bad)
        self.assertIn("article https://kamiljan.com/blog/y: no LinkedIn article post", bad)
        self.pub["shorts"] = []
        self.assertTrue(any("shorts: none listed" in b for b in self.check()))

    def test_a_post_without_its_linkedin_pair(self):
        self.pub["yt_posts"][0]["linkedin"] = ""
        self.assertTrue(any("is not in the linkedin list" in b for b in self.check()))


class Wiring(unittest.TestCase):
    def test_checklist_item_runs_only_in_the_publish_phase(self):
        items = {x["id"]: x for x in json.loads((ROOT / "style" / "checklist.json").read_text())["items"]}
        it = items["out.published"]
        self.assertEqual((it["phase"], it["fmt"], it["metric"]), ("publish", "out", "out_published"))
        import film_check
        with tempfile.TemporaryDirectory() as t:
            ok, why = film_check.Out(ROOT, Path(t)).out_published()
        self.assertFalse(ok)
        self.assertIn("publish.json", why)


if __name__ == "__main__":
    unittest.main()
