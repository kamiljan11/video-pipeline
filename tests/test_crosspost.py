"""crosspost: a short on YouTube has its LinkedIn video post; the case of 2026-12-19 (11 shorts of "Ile kosztuje AI" on
YouTube 19-29.12 at 16:00Z, none on LinkedIn) is the fixture."""
import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import crosspost as cp

S01 = "DRqKcY0JsOk"  # short 01 "Kto płaci", YouTube publishAt 2026-12-19T16:00:00Z = 17:00 Warsaw
AT = cp.instant("2026-12-19T16:00:00Z")
NOW = cp.instant("2026-12-19T12:00:00Z")


def video(vid, duration, privacy, publish_at=None, published=None, title="t"):
    st = {"privacyStatus": privacy, **({"publishAt": publish_at} if publish_at else {})}
    return {"id": vid, "status": st, "contentDetails": {"duration": duration},
            "snippet": {"title": title, **({"publishedAt": published} if published else {})}}


class Short(unittest.TestCase):
    def setUp(self):
        clock = mock.patch.object(cp, "utc_now", return_value=NOW); clock.start(); self.addCleanup(clock.stop)
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.d = Path(t.name); self.queue = self.d / "queue.jsonl"; self.lines = []

    def spec(self, name, **spec):
        p = self.d / name / "linkedin.json"; p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"text": "t", **spec})); return p

    def queued(self, spec, when):
        self.lines.append(json.dumps({"when": when, "spec": str(spec), "approve": "x"}))
        self.queue.write_text("\n".join(self.lines) + "\n")

    def problem(self):
        return cp.short_problem(S01, AT, cp.linkedin_items(self.queue)) or ""  # "" = no problem

    def test_the_case_of_2026_12_19_a_short_without_a_linkedin_post_fails(self):
        post = self.spec("p4", carousel={"title": "x", "slides": []}, first_comment="Film: https://youtu.be/6sbutNsnNws")
        self.queued(post, "2026-12-19 17:30")  # the FILM post of that day links the long, not the short
        p = self.problem()
        self.assertIn(f"short {S01} (YouTube 2026-12-19 17:00", p)
        self.assertIn("no LinkedIn post links it", p)
        self.assertIn("queue add", p)  # the message says how to fix it

    def test_the_video_post_on_the_day_after_youtube_passes(self):
        s = self.spec("s01", video="short.mp4", first_comment=f"Ten short: https://youtube.com/shorts/{S01}")
        self.queued(s, "2026-12-19 19:30")
        self.assertEqual(self.problem(), "")

    def test_before_youtube_another_day_or_not_a_video_fails(self):
        cases = {"before YouTube": ("2026-12-19 16:30", {"video": "short.mp4"}),  # 15:30Z: the link does not work yet
                 "is not on 2026-12-19": ("2026-12-20 19:30", {"video": "short.mp4"}),
                 "no video post": ("2026-12-19 19:30", {})}
        for want, (when, extra) in cases.items():
            with self.subTest(want=want):
                self.lines = []
                self.queued(self.spec(want.replace(" ", "_"), first_comment=f"https://youtu.be/{S01}", **extra), when)
                self.assertIn(want, self.problem())

    def test_a_stuck_or_late_post_does_not_count(self):
        s = self.spec("s01", video="short.mp4", first_comment=f"https://youtu.be/{S01}")
        self.queued(s, "2026-12-19 19:30")
        (s.parent / "linkedin.published.json").write_text(json.dumps({"state": "unknown"}))
        self.assertIn("will not go out (stuck unknown)", self.problem())
        (s.parent / "linkedin.published.json").unlink()
        late = cp.short_problem(S01, AT, cp.linkedin_items(self.queue, now=cp.instant("2026-12-20T12:00:00Z")))
        self.assertIn("will not go out (late)", late or "")
        (s.parent / "linkedin.published.json").write_text(json.dumps({"state": "published"}))
        done = cp.short_problem(S01, AT, cp.linkedin_items(self.queue, now=cp.instant("2026-12-20T12:00:00Z")))
        self.assertIsNone(done)  # published long ago is fine

    def test_out_of_attempts_counts_on_every_path_to_the_queue(self):
        s = self.spec("s01", video="short.mp4", first_comment=f"https://youtu.be/{S01}")
        self.queued(s, "2026-12-19 19:30")
        (self.d / "attempts.json").write_text(json.dumps({str(s): cp.linkedin.MAX_ATTEMPTS}))
        self.assertIn("will not go out (out of publish attempts)", self.problem())  # explicit queue, like publish_check

    def test_a_queue_timer_that_is_off_is_named(self):
        s = self.spec("s01", video="short.mp4", first_comment=f"https://youtu.be/{S01}")
        self.queued(s, "2026-12-19 19:30")
        items = cp.linkedin_items(self.queue, now=NOW)
        for code, want in ((0, None), (3, "is not active")):
            with self.subTest(code=code), mock.patch.object(cp.subprocess, "run", return_value=mock.Mock(returncode=code)):
                got = cp.queue_timer_off(items, NOW)
                self.assertEqual(got, None) if want is None else self.assertIn(want, got or "")
        with mock.patch.object(cp.subprocess, "run") as run:
            self.assertIsNone(cp.queue_timer_off([], NOW)); run.assert_not_called()  # nothing waits: no question

    def test_an_unreadable_spec_is_named_not_hidden(self):
        self.queued(self.d / "gone" / "linkedin.json", "2026-12-19 19:30")
        self.assertIn("unreadable queue specs", self.problem())

    def test_the_cli_exits_1_then_0(self):
        with mock.patch.object(cp.linkedin, "QUEUE", self.queue):
            self.queue.write_text("")
            self.assertEqual(cp.main(["short", S01, "2026-12-19T16:00:00Z"]), 1)
            self.queued(self.spec("s01", video="short.mp4", first_comment=f"https://youtu.be/{S01}"), "2026-12-19 19:30")
            self.assertEqual(cp.main(["short", S01, "2026-12-19T16:00:00Z"]), 0)

    def test_article_needs_a_card_with_a_thumbnail_utm_does_not_matter(self):
        url = "https://kamiljan.com/blog/ile-naprawde-kosztuje-ai-w-firmie"
        self.assertIn("no LinkedIn article post", cp.article_problem(url, cp.linkedin_items(self.queue)) or "")
        a = self.spec("art", article={"url": url + "/?utm_source=linkedin", "title": "x"})
        self.queued(a, "2026-12-20 08:30")
        self.assertIn("has no grafika.png", cp.article_problem(url, cp.linkedin_items(self.queue)) or "")
        (a.parent / "grafika.png").write_bytes(b"png")
        self.assertEqual(cp.article_problem(url, cp.linkedin_items(self.queue)) or "", "")


class Channel(unittest.TestCase):
    def test_only_shorts_that_go_or_went_public_in_the_window_count(self):
        vids = [video(S01, "PT59S", "private", publish_at="2026-12-19T16:00:00Z"),          # scheduled short: counts
                video("longLONGlon", "PT16M2S", "public", published="2026-12-18T16:00:00Z"),  # the long: not a short
                video("privNOdate1", "PT40S", "private"),                                     # never goes public
                video("unlisted001", "PT40S", "unlisted"),
                video("oldSHORT001", "PT40S", "public", published="2026-12-07T16:00:00Z"),    # outside back_days
                video("kursS11xxxx", "PT58S", "private", publish_at="2026-12-30T16:00:00Z")]
        got = [v for v, _, _ in cp.shorts_in(vids, NOW, cp.rules())]
        self.assertEqual(got, [S01, "kursS11xxxx"])

    def test_durations(self):
        self.assertEqual([cp.seconds(x) for x in ("PT59S", "PT1M5S", "PT2H", "P0D", "P1DT1S")], [59, 65, 7200, 0, 86401])
        with self.assertRaises(ValueError): cp.seconds("59s")

    def test_channel_names_each_short_without_a_post(self):
        vids = [video(S01, "PT59S", "private", publish_at="2026-12-19T16:00:00Z")]
        items = [{"spec": "/x/s01/linkedin.json", "at": datetime.datetime(2026, 12, 19, 18, 30, tzinfo=datetime.UTC),
                  "kind": "video", "yt_ids": {S01}}]
        self.assertEqual(cp.channel_problems(vids, items, NOW), ([], 1))
        bad, n = cp.channel_problems(vids, [], NOW)
        self.assertEqual(n, 1); self.assertIn(S01, bad[0])


class Failures(unittest.TestCase):
    """the channel check at 08:00 with no network, a revoked token or no token file: exit 2 (not a verdict) with a named error"""
    def run_channel(self, **patch):
        with mock.patch.object(cp, "linkedin_items", return_value=[]), mock.patch.multiple(cp, **patch), \
                mock.patch("sys.stderr") as err:
            code = cp.main(["channel"])
        return code, "".join(c.args[0] for c in err.write.call_args_list)

    def test_http_errors_and_a_missing_token_exit_2(self):
        import email.message
        import urllib.error
        cases = {"HTTPError": urllib.error.HTTPError(cp.TOKEN_URI, 400, "invalid_grant", email.message.Message(), None),  # revoked refresh token
                 "URLError": urllib.error.URLError("timed out"),
                 "TimeoutError": TimeoutError("read timed out")}
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        tok = Path(d.name) / "token.json"  # CI has no real token: _access reads this one, then _get fails
        tok.write_text(json.dumps({"client_id": "c", "client_secret": "s", "refresh_token": "r"}))
        for name, ex in cases.items():
            with self.subTest(name):
                code, err = self.run_channel(_get=mock.Mock(side_effect=ex), YT_TOKEN=tok)
                self.assertEqual(code, 2); self.assertIn(f"FAILED crosspost channel: {name}", err)
        code, err = self.run_channel(YT_TOKEN=Path("/nonexistent/token.json"))
        self.assertEqual(code, 2); self.assertIn("FileNotFoundError", err)


class Wiring(unittest.TestCase):
    def test_the_rule_is_data_and_matches_kamils_words(self):
        r = cp.rules()
        self.assertEqual(set(r["youtube"]), {"long", "shorts", "posts", "carousels"})
        self.assertEqual(set(r["linkedin"]), {"posts", "carousels", "shorts", "article"})

    def test_the_timer_runs_the_channel_check(self):
        svc = (ROOT / "deploy" / "vp-crosspost-check.service").read_text()
        self.assertIn("crosspost.py channel", svc)
        self.assertIn("OnFailure=vp-crosspost-failed.service", svc)


if __name__ == "__main__":
    unittest.main()
