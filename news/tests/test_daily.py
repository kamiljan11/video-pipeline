"""news/daily.py: feeds -> stories, no network."""
import http.client
import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import daily as z

RSS = b"""<rss><channel><item><title>OpenAI ships GPT-6 mini &amp;amp; cuts prices - Reuters</title><link>https://a</link><source>Reuters</source>
<pubDate>Wed, 23 Dec 2026 10:00:00 GMT</pubDate></item><item><title>Phone review</title><link>https://b</link><pubDate>Wed, 23 Dec 2026 11:00:00 GMT</pubDate></item>
<item><title>AI without a date</title><link>https://c</link></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>GPT-6 mini from OpenAI: prices cut in half</title><link href="https://d"/>
<published>2026-12-23T12:00:00+01:00</published></entry></feed>"""


class Collect(unittest.TestCase):
    def test_rss_atom_dates_and_filter(self):
        got = z.parse("Feed", RSS, all_ai=False)
        self.assertEqual([(i["title"], i["outlet"], i["at"]) for i in got], [("OpenAI ships GPT-6 mini & cuts prices", "Reuters", "2026-12-23T10:00+00:00")])
        self.assertEqual(z.parse("The Verge", ATOM, True)[0] | {"title": ""}, {"title": "", "outlet": "The Verge", "link": "https://d", "at": "2026-12-23T11:00+00:00"})

    def test_same_story_counts_outlets_and_ranks_first(self):
        other = {"title": "Town opens a new library", "outlet": "Local Paper", "link": "", "at": "2026-12-24T01:00+00:00"}
        got = z.group(z.parse("Feed", RSS, False) + z.parse("The Verge", ATOM, True) + [other])
        self.assertEqual([s["outlets"] for s in got], [["Reuters", "The Verge"], ["Local Paper"]])

    def test_too_few_feeds_keep_the_old_list(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)), mock.patch.object(z.urllib.request, "urlopen", side_effect=OSError("down")):
            (Path(d) / "latest.json").write_text('{"collected": "old", "stories": []}')
            self.assertEqual(z.main([]), 1)
            self.assertEqual(json.loads((Path(d) / "latest.json").read_text())["collected"], "old")

    def test_old_stories_leave_the_list(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)):
            z.paths.write_json(Path(d) / "2026-12-10.json", {"items": [{"title": "Old AI story here", "outlet": "A", "link": "", "at": "2026-12-09T10:00+00:00"}]})
            z.paths.write_json(Path(d) / "2026-12-24.json", {"items": [{"title": "New AI story today", "outlet": "A", "link": "", "at": "2026-12-23T10:00+00:00"}]})
            self.assertEqual(z.rank(datetime(2026, 12, 24, 9, tzinfo=timezone.utc), "x", []), 1)

    def test_a_day_is_saved_and_a_broken_feed_is_named(self):
        def answer(req, timeout):
            if "openai.com" in req.full_url:
                raise OSError("down")
            if "huggingface" in req.full_url:
                raise http.client.IncompleteRead(b"")   # not an OSError
            return io.BytesIO(fresh)
        fresh = RSS.replace(b"23 Dec 2026", f"{datetime.now(timezone.utc):%d %b %Y}".encode()).replace(b"10:00:00", b"00:00:00")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)), mock.patch.object(z.urllib.request, "urlopen", side_effect=answer):
            self.assertEqual(z.main([]), 0)
            day = json.loads(next(Path(d).glob("????-??-??.json")).read_text())
            self.assertEqual(day["failed"], ["OpenAI", "Hugging Face"])
            self.assertEqual(json.loads((Path(d) / "latest.json").read_text())["collected"], day["collected"])
            self.assertIn("Reuters", {i["outlet"] for i in day["items"]})

    def test_the_second_run_of_a_day_adds_to_the_first(self):
        today = f"{datetime.now(timezone.utc):%d %b %Y}".encode()
        morning = RSS.replace(b"23 Dec 2026", today).replace(b"10:00:00", b"00:00:00")
        evening = morning.replace(b"OpenAI ships GPT-6 mini &amp;amp; cuts prices", b"Robots learn to fold laundry with AI")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)):
            for raw in (morning, evening, evening):
                with mock.patch.object(z.urllib.request, "urlopen", side_effect=lambda *a, _raw=raw, **k: io.BytesIO(_raw)):
                    self.assertEqual(z.main([]), 0)
            titles = [i["title"] for i in json.loads(next(Path(d).glob("????-??-??.json")).read_text())["items"] if i["outlet"] == "Reuters"]
            self.assertIn("OpenAI ships GPT-6 mini & cuts prices", titles)
            self.assertIn("OpenAI ships GPT-6 mini & cuts prices", [s["title"] for s in json.loads((Path(d) / "latest.json").read_text())["stories"]])

    def test_one_malformed_feed_never_ends_the_run(self):
        for bad in (b'<?xml version="1.0" encoding="nope"?><rss/>', b"<rss", b"<rss><channel/></rss>",
                    RSS.replace(b"Wed, 23 Dec 2026 10:00:00 GMT", b"0001-01-01T00:00:00+05:00")):
            def answer(req, timeout, _bad=bad):
                return io.BytesIO(_bad if "openai.com" in req.full_url else RSS)
            with self.subTest(bad), tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)), mock.patch.object(z.urllib.request, "urlopen", side_effect=answer):
                self.assertEqual(z.main([]), 0)

    def test_a_quiet_general_feed_is_not_a_failed_one_and_atom_summaries_count(self):
        self.assertEqual(z.parse("Feed", RSS.replace(b"OpenAI ships GPT-6 mini &amp;amp; cuts prices", b"Garden news").replace(b"AI without", b"Item without"), False), [])
        self.assertEqual(len(z.parse("Feed", ATOM.replace(b"GPT-6 mini from OpenAI: prices cut in half", b"Weekly notes").replace(b"<published>", b"<summary>All about OpenAI</summary><published>"), False)), 1)

    def test_the_story_and_not_its_comments_is_linked(self):
        entry = ATOM.replace(b'<link href="https://d"/>', b'<link rel="replies" href="https://comments"/><link rel="alternate" href="https://story"/>')
        self.assertEqual(z.parse("Feed", entry, True)[0]["link"], "https://story")

    def test_a_date_without_a_weekday_counts(self):
        self.assertEqual(len(z.parse("Feed", RSS.replace(b"Wed, 23", b"23"), True)), 2)

    def test_a_long_picture_address_does_not_hide_the_subject(self):
        for summary in (b"&lt;img src='" + b"x" * 500 + b"'&gt; OpenAI ships", b"<![CDATA[<img src='" + b"x" * 500 + b"'> OpenAI ships]]>"):
            raw = RSS.replace(b"<title>Phone review</title>", b"<title>Notes</title><description>" + summary + b"</description>")
            self.assertIn("Notes", [i["title"] for i in z.parse("Feed", raw, False)])

    def test_a_feed_that_trickles_is_given_up(self):
        with mock.patch.object(z, "FEED_S", -1), mock.patch.object(z.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(RSS)), self.assertRaises(TimeoutError):
            z.fetch("https://feed")

    def test_a_run_that_takes_too_long_keeps_what_it_has(self):
        """slow feeds must not take the run past the limit of the timer: the rest is named as failed, what was read is saved"""
        clock = iter([0, *[0] * 6, *[z.RUN_S + 1] * 50])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)), mock.patch.object(z.time, "monotonic", side_effect=lambda: next(clock)), \
                mock.patch.object(z, "fetch", return_value=RSS):
            self.assertEqual(z.main([]), 0)
            self.assertEqual(len(json.loads((Path(d) / "latest.json").read_text())["failed"]), len(z.FEEDS) - 6)

    def test_rank_again_keeps_the_date_and_the_failed_feeds(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)):
            item = {"title": "New AI story today", "outlet": "A", "link": "", "at": datetime.now(timezone.utc).isoformat(timespec="minutes")}
            z.paths.write_json(Path(d) / "2026-12-24.json", {"collected": "then", "failed": ["B"], "items": [item]})
            self.assertEqual(z.main(["--rank"]), 0)
            got = json.loads((Path(d) / "latest.json").read_text())
        self.assertEqual((got["collected"], got["failed"], len(got["stories"])), ("then", ["B"], 1))

    def test_rank_without_saved_days_says_so(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)):
            self.assertEqual(z.main(["--rank"]), 1)
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_an_endless_feed_is_cut_off_and_counts_as_failed(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(z, "DATA", Path(d)), mock.patch.object(z, "MAX_BYTES", 50), \
                mock.patch.object(z.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(RSS)):
            self.assertEqual(z.main([]), 1)
            self.assertEqual(list(Path(d).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
