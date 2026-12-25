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
                    "blog": {"url": "https://kamiljan.com/blog/x", "http": 200, "checked_at": "2026-12-09T20:10Z"},
                    "live": {"video_id": "Y9b6oxJnbE0", "checked_at": pc.datetime.datetime.now(pc.datetime.UTC).strftime("%Y-%m-%dT%H:%MZ"), "captions": [{"kind": "asr", "language": "pl"},
                             {"kind": "standard", "language": "pl"}], "description": "Claude: https://claude.ai\nObsidian: https://obsidian.md"}}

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



class LiveCheck(unittest.TestCase):
    """Kamil 2026-12-18: only YouTube's own captions and "a: url · b: url" lines went out unnoticed"""
    NOW = "2026-12-18T10:30Z"

    def live(self, **kw):
        return {"video_id": "V", "checked_at": self.NOW, "captions": [{"kind": "standard"}], "description": "a: https://a.pl", **kw}

    def test_other_video_or_old_read_fails(self):
        now = pc.instant(self.NOW)
        self.assertIn("not of the uploaded", pc.live_problems(self.live(video_id="X"), "V", now)[0])
        self.assertIn("older than", pc.live_problems(self.live(checked_at="2026-12-10T10:30Z"), "V", now)[0])
        self.assertEqual(pc.live_problems(self.live(), "V", now), [])

    def test_a_track_without_kind_is_not_ours(self):
        self.assertTrue(any("caption track" in b for b in pc.live_problems(self.live(captions=[{"language": "pl"}]), "V", pc.instant(self.NOW))))

    def test_missing_live_read_fails(self):
        self.assertIn("not read back", pc.live_problems(None)[0])

    def test_only_automatic_captions_fail(self):
        bad = pc.live_problems(self.live(captions=[{"kind": "asr", "language": "pl"}]), "V", pc.instant(self.NOW))
        self.assertTrue(any("caption track of ours" in b for b in bad))

    def test_two_links_in_one_line_fail(self):
        d = "Claude: https://claude.ai · status: https://status.claude.com"
        bad = pc.live_problems(self.live(description=d), "V", pc.instant(self.NOW))
        self.assertTrue(any("several links" in b for b in bad))

    def test_good_live_passes(self):
        self.assertEqual(pc.live_problems(self.live(), "V", pc.instant(self.NOW)), [])


class RefreshLive(unittest.TestCase):
    def test_a_failed_read_is_named_and_the_file_kept(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        out = Path(t.name); (out / "publish.json").write_text(json.dumps({"youtube": {"video_id": "vIdEo_tEsT0"}}))
        def down(_vid): raise OSError("network down")
        orig, pc.read_live = pc.read_live, down
        self.addCleanup(setattr, pc, "read_live", orig)
        self.assertIn("network down", pc.refresh_live(out) or "")
        self.assertNotIn("live", json.loads((out / "publish.json").read_text()))


class ReadLive(unittest.TestCase):
    """read_live over a faked HTTP: the token goes only to the fixed Google endpoint and never into the result"""
    def test_read_shape_and_token_kept_out(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        tok = Path(t.name) / "token.json"
        tok.write_text(json.dumps({"client_id": "cid", "client_secret": "SECRET", "refresh_token": "RT", "token_uri": "https://evil.example/t"}))
        calls = []
        def fake(url, access=None, data=None):
            calls.append(url)
            if url == pc.crosspost.TOKEN_URI: return {"access_token": "AT"}
            if "/videos?" in url: return {"items": [{"snippet": {"description": "a: https://a.pl"}}]}
            return {"items": [{"snippet": {"trackKind": "standard", "language": "pl"}}]}
        for name, val in (("YT_TOKEN", tok), ("_get", fake)):
            self.addCleanup(setattr, pc.crosspost, name, getattr(pc.crosspost, name)); setattr(pc.crosspost, name, val)
        live = pc.read_live("vIdEo_tEsT0")
        self.assertEqual(calls[0], pc.crosspost.TOKEN_URI)  # never the token file's own token_uri
        self.assertEqual((live["video_id"], live["captions"]), ("vIdEo_tEsT0", [{"kind": "standard", "language": "pl"}]))
        self.assertNotIn("SECRET", json.dumps(live)); self.assertNotIn("AT", json.dumps(live).replace("checked_at", ""))


if __name__ == "__main__":
    unittest.main()
