"""yt_ref.py: YouTube post refs with proof of reach -> bands (Kamil 2026-12-06: a format of its own for YouTube)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yt_ref as R


def _post(pid, likes, kind="image", text="Short line.\n\nSecond?"):
    att = {"backstageImageRenderer": {"image": {"thumbnails": [{"url": "https://yt3.ggpht.com/abc=s288-c-fcrop64", "width": 288, "height": 288}]}}} if kind == "image" else {"pollRenderer": {}}
    return {"backstagePostRenderer": {
        "postId": pid, "authorText": {"runs": [{"text": "Chan"}]}, "contentText": {"runs": [{"text": text}]},
        "publishedTimeText": {"runs": [{"text": "2 days ago"}]}, "voteCount": {"simpleText": "1.3K"}, "backstageAttachment": att,
        "actionButtons": {"commentActionButtonsRenderer": {
            "likeButton": {"toggleButtonRenderer": {"accessibility": {"label": f"Like this post along with {likes:,} other people"}}},
            "replyButton": {"buttonRenderer": {"text": {"simpleText": "42"}}}}}}}


def _html(posts):
    return f'<html>"4.35M subscribers"<script>var ytInitialData = {json.dumps({"contents": posts})};</script></html>'


class YtRefTest(unittest.TestCase):
    def test_parse_reads_exact_likes_comments_kind_and_the_uncropped_picture(self):
        ps = R.parse(_html([_post("A", 1388), _post("B", 50, kind="poll")]), "@chan")
        self.assertEqual([(p["id"], p["likes"], p["comments"], p["kind"]) for p in ps], [("A", 1388, 42, "image"), ("B", 50, 42, "poll")])
        self.assertEqual(ps[0]["subscribers"], 4350000)
        self.assertEqual(ps[0]["image_urls"], ["https://yt3.ggpht.com/abc=s1600"])  # not the feed's square crop
        with self.assertRaises(ValueError): R.parse("<html>consent</html>", "@chan")

    def test_metrics_count_words_without_links_hashtags_and_the_picture_shape(self):
        m = R.metrics("First line here\n\nMore words #ai https://youtu.be/abc123def45", [(1080, 1350), (1080, 1080)])
        self.assertEqual((m["text_words"], m["line1_chars"], m["paragraphs"], m["hashtags"], m["images"], m["img_aspect"], m["link"]),
                         (6, 15, 2, 1, 2, 0.8, True))

    def test_proof_of_reach_needs_the_floor_and_the_channels_own_median(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            for pid, likes, kind in (("a", 1000, "image"), ("b", 300, "poll"), ("c", 380, "image"), ("d", 90, "image"), ("e", 350, "text")):
                d = out / "chan" / pid; d.mkdir(parents=True)
                imgs = []
                if kind == "image": Image.new("RGB", (1080, 1080)).save(d / "image_01.jpg"); imgs = ["image_01.jpg"]
                (d / "post.json").write_text(json.dumps({"id": pid, "handle": "@chan", "likes": likes, "kind": kind, "text": "x y", "images": imgs}))
            ids = sorted(p["id"] for p in R.proven(R.load(out)))
            self.assertEqual(ids, ["a"])  # c: 380 <= 1.2 x median(1000, 300, 90, 350) = 390; d: under the floor
            b = R.bands(out)
            self.assertEqual((b["proven"], b["authors"]), (1, 1))
            self.assertEqual(R.problems({"text_words": 9, "images": 1}, {"bands": {"text_words": {"p75": 5, "dir": "max"}, "images": {"p25": 1, "p75": 2, "dir": "range"}}}),
                             ["text_words 9 above the refs' p75 5"])


if __name__ == "__main__":
    unittest.main()
