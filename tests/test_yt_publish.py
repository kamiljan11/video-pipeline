"""yt_publish.py without a network: a scripted fake for the HTTP layer, synthetic files, synthetic profiles."""
import argparse
import contextlib
import datetime
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import yt_publish as Y

REAL_PROFILE = Y.profile  # the patched lookup falls back to it for other ids

MD = """## Tytuły

| wariant | kąt | tytuł | znaki | źródło |
|---|---|---|---|---|
| A | wynik | Kod pisze AI, a ja się wstydziłem | 33 | x |
| B | problem | AI mówi gotowe, a nic nie działa | 32 | y |

## Opis
Pierwsza linia opisu.

Rozdziały:
0:00 Start

## Tagi
ai, kod, wywiad z gościem
"""
CHAN = {"id": "t", "name": "T", "expected_handle": "thandle", "expected_channel_id": None, "client_id_env": "CID", "client_secret_env": "CSEC",
        "refresh_token_env": "RT", "language": "pl", "category_id": "28", "made_for_kids": False, "contains_synthetic_media": False,
        "playlists": {"main": "PL123"}}
ENV = {"CID": "id", "CSEC": "sec", "RT": "refresh"}
NOW = datetime.datetime(2026, 12, 1, 12, 0, tzinfo=datetime.timezone.utc)
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100


class Fake:
    """answers by (method, url fragment) in order; records every call"""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, body))
        for i, (m, frag, resp) in enumerate(self.script):
            if m == method and frag in url:
                self.script.pop(i)
                return resp
        raise AssertionError(f"unscripted call {method} {url}")


def ok(obj, status=200, headers=None):
    return Y.Resp(status, headers or {}, json.dumps(obj).encode())


def me(handle="thandle", cid="UC1"):
    return ok({"items": [{"id": cid, "snippet": {"title": "T", "customUrl": "@" + handle}}]})


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.video = self.tmp / "film.mp4"; self.video.write_bytes(b"v" * 1000)
        self.md = self.tmp / "long.md"; self.md.write_text(MD)
        self.jpg = self.tmp / "t.jpg"; self.jpg.write_bytes(JPEG)
        self.seen = self.tmp / "sent.jsonl"
        p = mock.patch.object(Y, "SEEN", self.seen); p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(Y, "TOKEN_DIR", self.tmp / "tok"); p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(Y, "profile", lambda c: CHAN if c == "t" else REAL_PROFILE(c)); p.start(); self.addCleanup(p.stop)

    def args(self, **kw):
        d = {"channel": "t", "file": str(self.video), "md": str(self.md), "variant": "A", "thumb": None, "playlist": None, "publish_at": None,
             "privacy": "private", "short": False, "synthetic": False, "made_for_kids": False, "send": False, "approve": None, "again": False}
        return argparse.Namespace(**{**d, **kw})

    def code(self, **kw):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            Y.run_upload(self.args(**kw), ENV, Fake([]))
        return out.getvalue().split("--approve ")[1].split()[0]



class DryRun(Base):
    def test_dry_run_sends_nothing_and_needs_no_token(self):
        fake, out = Fake([]), io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = Y.run_upload(self.args(), {}, fake)  # empty env: no secret is read in a dry run
        self.assertEqual((rc, fake.calls), (0, []))
        text = out.getvalue()
        self.assertIn("DRY RUN: nothing was sent", text)
        self.assertIn("privacy     private", text)
        self.assertIn("Kod pisze AI", text)
        self.assertIn("approval code", text)

    def test_privacy_defaults_to_private_and_kids_and_synthetic_are_stated(self):
        plan = Y.build_plan(CHAN, self.video, Y.read_meta(MD))
        self.assertEqual(plan.body["status"], {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False})
        plan = Y.build_plan(CHAN, self.video, Y.read_meta(MD), synthetic=True, made_for_kids=True)
        self.assertTrue(plan.body["status"]["containsSyntheticMedia"] and plan.body["status"]["selfDeclaredMadeForKids"])

    def test_quota_is_counted_per_call(self):
        plan = Y.build_plan(CHAN, self.video, Y.read_meta(MD), thumb=self.jpg, playlist="main")
        self.assertEqual(plan.quota, {"videos.insert": 1, "thumbnails.set": 50, "playlistItems.insert": 50})
        self.assertEqual(plan.playlist, "PL123")  # a profile name resolves to its id

    def test_the_approval_code_changes_with_anything_that_goes_out(self):
        base = self.code()
        self.assertEqual(base, self.code())
        self.assertNotEqual(base, self.code(variant="B"))
        self.assertNotEqual(base, self.code(privacy="unlisted"))
        self.assertNotEqual(base, self.code(thumb=str(self.jpg)))


class Rules(Base):
    def test_publish_at_forces_private_and_is_normalised_to_utc(self):
        plan = Y.build_plan(CHAN, self.video, Y.read_meta(MD), privacy="unlisted", publish_at="2026-12-02T18:00:00+01:00", now=NOW)
        self.assertEqual(plan.body["status"]["privacyStatus"], "private")
        self.assertEqual(plan.body["status"]["publishAt"], "2026-12-02T17:00:00Z")

    def test_publish_at_refused_when_public_past_or_without_zone(self):
        cases: list[tuple[dict[str, Any], str]] = [({"privacy": "public", "publish_at": "2026-12-02T18:00:00Z"}, "private video"),
                         ({"publish_at": "2026-11-01T18:00:00Z"}, "past"),
                         ({"publish_at": "2026-12-01T12:02:00Z"}, "past"),  # inside the 5 minute lead
                         ({"publish_at": "2026-12-02T18:00:00"}, "no time zone"),
                         ({"publish_at": "tomorrow"}, "not an ISO")]
        for kw, frag in cases:
            with self.assertRaises(Y.YtError, msg=str(kw)) as c:
                Y.build_plan(CHAN, self.video, Y.read_meta(MD), now=NOW, **kw)
            self.assertIn(frag, str(c.exception))

    def test_thumbnail_limits(self):
        self.assertEqual(Y.check_thumb(self.jpg), "image/jpeg")
        png = self.tmp / "t.png"; png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 10)
        self.assertEqual(Y.check_thumb(png), "image/png")
        gif = self.tmp / "t.gif"; gif.write_bytes(b"GIF89a" + b"0" * 10)
        empty = self.tmp / "e.jpg"; empty.write_bytes(b"")
        for bad in (gif, empty, self.tmp / "none.jpg"):
            with self.assertRaises(Y.YtError): Y.check_thumb(bad)
        with mock.patch.object(Y, "THUMB_MAX", 50), self.assertRaises(Y.YtError) as c:
            Y.check_thumb(self.jpg)
        self.assertIn("bytes (want 1..50)", str(c.exception))

    def test_metadata_limits_of_the_videos_resource(self):
        long_title = MD.replace("Kod pisze AI, a ja się wstydziłem", "x" * 101)
        for md, frag in ((long_title, "title 101"), (MD.replace("Pierwsza linia", "a" * 5001), "bytes (max 5000)"),
                         (MD.replace("ai, kod", ", ".join(f"tag{i:03d}" for i in range(80))), "tags"),
                         (MD.replace("Pierwsza", "a <b> Pierwsza"), "< or >"), (MD.replace("Pierwsza", "{{LONG_URL}} Pierwsza"), "LONG_URL")):
            with self.assertRaises(Y.YtError, msg=frag) as c: Y.read_meta(md)
            self.assertIn(frag, str(c.exception))
        with self.assertRaises(Y.YtError): Y.read_meta(MD, "Z")

    def test_tags_are_counted_the_way_the_api_counts_them(self):
        self.assertEqual(Y.tags_length(["ab", "cd ef"]), 2 + (5 + 2) + 1)  # a tag with a space counts as quoted, commas count
        self.assertEqual(Y.read_meta(MD).tags, ["ai", "kod", "wywiad z gościem"])

    def test_unknown_channel_is_named(self):
        with self.assertRaises(Y.YtError) as c: REAL_PROFILE("nope")
        self.assertIn("unknown channel", str(c.exception))
        self.assertTrue({"kamiljan", "dylematy"} <= set(Y.profiles()))  # the real profiles load and carry no secret
        self.assertNotIn("secret", json.dumps(Y.profiles(Y.PROFILES)).replace("client_secret_env", ""))

    def test_a_readable_token_file_is_refused(self):
        p = Y.save_token("t", "tok")
        self.assertEqual(p.stat().st_mode & 0o777, 0o600)
        self.assertEqual(Y.read_token("t"), "tok")
        p.chmod(0o644)
        with self.assertRaises(Y.YtError): Y.read_token("t")


class Send(Base):
    def script(self, handle="thandle", extra=()):
        return [("POST", "oauth2.googleapis.com", ok({"access_token": "AT"})), ("GET", "channels?part=snippet", me(handle)), *extra]

    def test_wrong_channel_is_refused_before_any_upload(self):
        code = self.code()
        fake = Fake(self.script(handle="someoneelse"))
        with self.assertRaises(Y.YtError) as c:
            Y.run_upload(self.args(send=True, approve=code), ENV, fake)
        self.assertIn("@someoneelse", str(c.exception))
        self.assertFalse([x for x in fake.calls if "upload/youtube" in x[1]])  # no insert was attempted
        self.assertFalse(self.seen.exists())

    def test_expected_channel_id_is_enforced_too(self):
        chan = {**CHAN, "expected_channel_id": "UC_OTHER"}
        with self.assertRaises(Y.YtError): Y.verify_channel(chan, {"id": "UC1", "handle": "thandle", "title": "T"})

    def test_send_needs_the_approval_of_exactly_this_upload(self):
        for approve in (None, "deadbeef0000"):
            fake = Fake([])
            with self.assertRaises(Y.YtError): Y.run_upload(self.args(send=True, approve=approve), ENV, fake)
            self.assertEqual(fake.calls, [])

    def test_full_upload_sends_the_planned_body_and_the_same_approval_once(self):
        code = self.code(thumb=str(self.jpg), playlist="main", publish_at="2027-01-01T10:00:00Z")
        fake = Fake(self.script(extra=[
            ("POST", "uploadType=resumable", Y.Resp(200, {"location": "https://up/session"}, b"")),
            ("PUT", "up/session", ok({"id": "VID1"})),
            ("POST", "thumbnails/set", ok({})), ("POST", "playlistItems", ok({}))]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = Y.run_upload(self.args(send=True, approve=code, thumb=str(self.jpg), playlist="main", publish_at="2027-01-01T10:00:00Z"), ENV, fake)
        self.assertEqual(rc, 0)
        self.assertIn("https://youtu.be/VID1", out.getvalue())
        start = next(c for c in fake.calls if "uploadType=resumable" in c[1])
        body = json.loads(start[3])
        self.assertEqual(body["status"]["privacyStatus"], "private")
        self.assertEqual(body["status"]["publishAt"], "2027-01-01T10:00:00Z")
        self.assertEqual(body["snippet"]["title"], "Kod pisze AI, a ja się wstydziłem")
        self.assertEqual(start[2]["X-Upload-Content-Length"], "1000")
        self.assertEqual(json.loads(fake.calls[-1][3])["snippet"]["playlistId"], "PL123")
        with self.assertRaises(Y.YtError) as c:  # the same approval a second time
            Y.run_upload(self.args(send=True, approve=code, thumb=str(self.jpg), playlist="main", publish_at="2027-01-01T10:00:00Z"), ENV, Fake([]))
        self.assertIn("already sent", str(c.exception))

    def test_resumable_upload_goes_in_chunks_and_continues_from_the_servers_offset(self):
        code = self.code()
        fake = Fake(self.script(extra=[
            ("POST", "uploadType=resumable", Y.Resp(200, {"location": "https://up/s"}, b"")),
            ("PUT", "up/s", Y.Resp(308, {"range": "bytes=0-399"}, b"")),
            ("PUT", "up/s", Y.Resp(308, {"range": "bytes=0-799"}, b"")),
            ("PUT", "up/s", ok({"id": "V2"}))]))
        with mock.patch.object(Y, "CHUNK", 400), contextlib.redirect_stdout(io.StringIO()):
            Y.run_upload(self.args(send=True, approve=code), ENV, fake)
        ranges = [c[2]["Content-Range"] for c in fake.calls if c[0] == "PUT"]
        self.assertEqual(ranges, ["bytes 0-399/1000", "bytes 400-799/1000", "bytes 800-999/1000"])

    def test_5xx_is_retried_with_backoff_then_a_4xx_stops_with_context(self):
        sleeps = []
        fake = Fake([("POST", "oauth2", Y.Resp(503, {}, b"busy")), ("POST", "oauth2", Y.Resp(0, {}, b"timeout")), ("POST", "oauth2", ok({"access_token": "AT"})),
                     ("GET", "channels?part=snippet", Y.Resp(403, {}, b'{"error":"quotaExceeded"}'))])
        cl = Y.Client(CHAN, ENV, fake, sleeps.append, film="film1")
        cl.authorise()
        self.assertEqual(sleeps, [2.0, 4.0])
        with self.assertLogs("yt_publish", "ERROR") as lg, self.assertRaises(Y.YtError) as c:
            cl.whoami()
        for part in ("film film1", "channel t", "channels.list", "HTTP 403", "quotaExceeded"):
            self.assertIn(part, str(c.exception))
        self.assertIn("film film1", lg.output[0])
        self.assertEqual(len(fake.calls), 4)  # the 403 was not retried

    def test_a_failing_thumbnail_keeps_the_video_and_says_how_to_finish(self):
        code = self.code(thumb=str(self.jpg))
        fake = Fake(self.script(extra=[("POST", "uploadType=resumable", Y.Resp(200, {"location": "https://up/s"}, b"")), ("PUT", "up/s", ok({"id": "V3"})),
                                       ("POST", "thumbnails/set", Y.Resp(400, {}, b"bad"))]))
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err), self.assertLogs("yt_publish", "ERROR"):
            rc = Y.run_upload(self.args(send=True, approve=code, thumb=str(self.jpg)), ENV, fake)
        self.assertEqual(rc, 1)
        self.assertIn("finish t V3", err.getvalue())
        self.assertIn(code, self.seen.read_text())  # recorded: a rerun cannot upload the video twice

    def test_a_short_waits_for_processing_before_its_thumbnail(self):
        sleeps = []
        fake = Fake([("GET", "processingDetails", ok({"items": [{"processingDetails": {"processingStatus": "processing"}}]})),
                     ("GET", "processingDetails", ok({"items": [{"processingDetails": {"processingStatus": "succeeded"}}]})),
                     ("POST", "thumbnails/set", ok({}))])
        cl = Y.Client(CHAN, ENV, fake, sleeps.append)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(Y.finish(cl, "V", self.jpg, None, True), 0)
        self.assertEqual(sleeps, [10])
        self.assertEqual([c[0] for c in fake.calls], ["GET", "GET", "POST"])


class Consent(unittest.TestCase):
    def test_pkce_and_the_consent_url(self):
        v, ch = Y.pkce()
        import base64
        import hashlib
        self.assertEqual(ch, base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode())
        url = Y.auth_url("cid", "http://127.0.0.1:1", ch, "st")
        for part in ("code_challenge_method=S256", "access_type=offline", "youtube.upload", "state=st"):
            self.assertIn(part, url)
        self.assertNotIn("client_secret", url)


if __name__ == "__main__":
    unittest.main()
