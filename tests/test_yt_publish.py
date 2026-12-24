"""yt_publish.py without a network or a vault: a scripted fake for the HTTP layer, a fake vault, synthetic files and profiles."""
import argparse
import base64
import contextlib
import datetime
import hashlib
import http.client
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.error
import urllib.parse
import urllib.request
from email.message import Message
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import yt_publish as Y

REAL_PROBE = Y.probe
REAL_PROFILE = Y.profile  # the patched lookup falls back to it for other ids

MD = """## Tytuły

| wariant | kąt | tytuł | znaki | źródło |
|---|---|---|---|---|
| A | wynik | Kod pisze AI, a ja się wstydziłem | 33 | x |
| B | problem | AI mówi gotowe, a nic nie działa | 32 | y |

## Tytuł

Kod pisze AI, a ja się wstydziłem

## Opis
Pierwsza linia opisu.

Rozdziały:
0:00 Start

## Tagi
ai, kod, wywiad z gościem

## Kategoria
27

## Język
pl

## Przypięty komentarz
Jaki problem wraca w Twojej firmie?
"""
CHAN = {"id": "t", "name": "T", "expected_handle": "thandle", "expected_channel_id": None, "client_secret_json_env": "CS", "refresh_token_env": "RT",
        "language": "pl", "category_id": "28", "made_for_kids": False, "contains_synthetic_media": False, "playlists": {"main": "PL1234567890ab"}}
ENV = {"CS": json.dumps({"installed": {"client_id": "cid", "client_secret": "csec"}}), "RT": "refresh"}
NOW = datetime.datetime(2026, 12, 1, 12, 0, tzinfo=datetime.timezone.utc)
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100


class Fake:
    """answers by (method, url fragment) in order; records every call"""

    def __init__(self, script):
        self.script: list[Any] = list(script)
        self.calls: list[tuple] = []

    def __call__(self, method, url, headers, body) -> Y.Resp:
        self.calls.append((method, url, headers, body))
        for i, (m, frag, resp) in enumerate(self.script):
            if m == method and frag in url:
                self.script.pop(i)
                return resp if isinstance(resp, Y.Resp) else resp(self.calls)
        raise AssertionError(f"unscripted call {method} {url}")


class FakeVault:
    def __init__(self, drop=False):
        self.store: dict[str, str] = {}
        self.drop, self.writes = drop, []

    def get(self, name):
        return self.store.get(name)

    def put(self, name, value):
        self.writes.append(name)
        if not self.drop: self.store[name] = value


def ok(obj, status=200, headers=None):
    return Y.Resp(status, headers or {}, json.dumps(obj).encode())


def me(handle="thandle", cid="UC1"):
    return ok({"items": [{"id": cid, "snippet": {"title": "T", "customUrl": "@" + handle}}]})


def as_asked(calls):
    """the film is there, with the privacy and the hour that were asked for"""
    asked = json.loads(next(c for c in calls if "uploadType=resumable" in c[1])[3])["status"]
    return ok({"id": "V1", "status": asked})


def session():
    return ("POST", "uploadType=resumable", Y.Resp(200, {"location": "https://up/s"}, b""))


def quiet():
    return contextlib.redirect_stdout(io.StringIO())


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.video = self.tmp / "film.mp4"
        self.video.write_bytes(b"v" * 1000)
        self.md = self.tmp / "long.md"
        self.md.write_text(MD)
        self.jpg = self.tmp / "t.jpg"
        self.jpg.write_bytes(JPEG)
        self.ledger = Y.Ledger(self.tmp / "sent.jsonl")
        for p in (mock.patch.object(Y, "profile", lambda c: self.chan if c == "t" else REAL_PROFILE(c)),
                  mock.patch.object(Y, "probe", lambda path: self.size)):
            p.start()
            self.addCleanup(p.stop)
        self.chan, self.size = CHAN, (1920, 1080, 600.0)

    def args(self, **kw):
        d = {"channel": "t", "file": str(self.video), "md": str(self.md), "variant": "A", "thumb": None, "playlist": None, "publish_at": None,
             "privacy": "private", "short": False, "synthetic": False, "made_for_kids": False, "send": False, "approve": None, "again": False,
             "no_thumb": None, "news": False, "same_day": None}
        return argparse.Namespace(**{**d, **kw})

    def dry(self, **kw):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = Y.run_upload(self.args(**kw), {}, Fake([]), ledger=self.ledger)
        return rc, out.getvalue()

    def code(self, **kw):
        return self.dry(**kw)[1].split("--approve ")[1].split()[0]

    def script(self, handle="thandle", extra=()):
        return [("POST", "oauth2.googleapis.com", ok({"access_token": "AT"})), ("GET", "channels?part=snippet", me(handle)), *extra]

    def send(self, fake, **kw):
        kw.setdefault("approve", self.code(**{k: v for k, v in kw.items() if k not in ("send", "approve", "again")}))
        with quiet():
            return Y.run_upload(self.args(send=True, **kw), ENV, fake, lambda s: None, ledger=self.ledger)


class DryRun(Base):
    def test_dry_run_sends_nothing_and_needs_no_token_or_vault(self):
        fake, out = Fake([]), io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = Y.run_upload(self.args(), {}, fake, ledger=self.ledger)  # empty env: no secret is read in a dry run
        self.assertEqual((rc, fake.calls), (0, []))
        self.assertFalse(self.ledger.path.exists())
        for part in ("DRY RUN: nothing was sent", "privacy     private", "Kod pisze AI", "confirmation code", "category    27", "Jaki problem wraca"):
            self.assertIn(part, out.getvalue())

    def test_privacy_defaults_to_private_and_kids_and_synthetic_are_stated(self):
        plan = Y.build_plan(CHAN, self.video, Y.read_meta(MD))
        self.assertEqual(plan.body["status"], {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False})
        plan = Y.build_plan(CHAN, self.video, Y.read_meta(MD), synthetic=True, made_for_kids=True)
        self.assertTrue(plan.body["status"]["containsSyntheticMedia"] and plan.body["status"]["selfDeclaredMadeForKids"])
        self.assertEqual(plan.body["snippet"]["categoryId"], "27")  # the md's `## Kategoria` wins over the profile's default

    def test_quota_is_counted_per_call_and_a_short_counts_its_processing_polls(self):
        plan = Y.build_plan(CHAN, self.video, Y.read_meta(MD), thumb=self.jpg, playlist="main")
        self.assertEqual(plan.quota, {"videos.insert": 1, "channels.list": 1, "thumbnails.set": 50, "playlistItems.list": 1, "playlistItems.insert": 50})
        self.assertEqual(plan.playlist, "PL1234567890ab")
        short = Y.build_plan(CHAN, self.video, Y.read_meta(MD), thumb=self.jpg, short=True)
        self.assertEqual(short.quota["videos.list"], 60)

    def test_the_confirmation_code_changes_with_anything_that_goes_out_including_file_content(self):
        base = self.code()
        self.assertEqual(base, self.code())
        self.assertNotEqual(base, self.code(variant="B"))
        self.assertNotEqual(base, self.code(privacy="unlisted"))
        with_thumb = self.code(thumb=str(self.jpg))
        self.assertNotEqual(base, with_thumb)
        self.jpg.write_bytes(b"\xff\xd8\xff\xe0" + b"1" * 100)  # another picture of the same size
        self.assertNotEqual(with_thumb, self.code(thumb=str(self.jpg)))
        self.video.write_bytes(b"w" * 1000)  # a re-render of the same name and size
        self.assertNotEqual(base, self.code())

    def test_every_problem_is_listed_and_send_is_refused(self):
        bad = MD.replace("Kod pisze AI, a ja się wstydziłem", "x" * 101).replace("Pierwsza linia", "[LINK: kontakt] {{LONG_URL}} a <b>")
        self.md.write_text(bad)
        rc, text = self.dry()
        self.assertEqual(rc, 1)
        for part in ("PROBLEMS (3)", "title 101 characters", "placeholders left: [LINK: kontakt], {{LONG_URL}}", "< or >"):
            self.assertIn(part, text)
        self.assertNotIn("confirmation code", text)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = Y.run_upload(self.args(send=True, approve="x"), ENV, Fake([]), ledger=self.ledger)
        self.assertEqual(rc, 1)
        self.assertIn("--send refused", err.getvalue())

    def test_the_pinned_comment_is_printed_not_posted(self):
        self.assertIn("    | Jaki problem wraca w Twojej firmie?", self.dry()[1])
        self.md.write_text(MD.split("## Przypięty komentarz")[0])
        self.assertIn("pinned comment -", self.dry()[1])

    def test_channels_command_lists_the_real_profiles_without_a_secret(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = Y.main(["channels"])
        self.assertEqual(rc, 0)
        for c in Y.profiles().values():
            self.assertIn(c["id"], out.getvalue())
            self.assertNotIn(c["refresh_token_env"], out.getvalue())

    def test_main_reports_an_unknown_channel_with_exit_1(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = Y.main(["upload", "--channel", "nope", str(self.video), "--md", str(self.md)])
        self.assertEqual(rc, 1)
        self.assertIn("unknown channel", err.getvalue())


class Rules(Base):
    def test_publish_at_forces_private_and_is_normalised_to_utc(self):
        plan = Y.build_plan(CHAN, self.video, Y.read_meta(MD), privacy="unlisted", publish_at="2026-12-02T18:00:00+01:00", now=NOW)
        self.assertEqual(plan.body["status"]["privacyStatus"], "private")
        self.assertEqual(plan.body["status"]["publishAt"], "2026-12-02T17:00:00Z")

    def test_publish_at_refused_when_public_past_or_without_zone(self):
        cases: list[tuple[dict[str, Any], str]] = [
            ({"privacy": "public", "publish_at": "2026-12-02T18:00:00Z"}, "private video"),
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
        png = self.tmp / "t.png"
        png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 10)
        self.assertEqual(Y.check_thumb(png), "image/png")
        gif = self.tmp / "t.gif"
        gif.write_bytes(b"GIF89a" + b"0" * 10)
        empty = self.tmp / "e.jpg"
        empty.write_bytes(b"")
        for bad in (gif, empty, self.tmp / "none.jpg"):
            with self.assertRaises(Y.YtError): Y.check_thumb(bad)
        with mock.patch.object(Y, "THUMB_MAX", 50), self.assertRaises(Y.YtError) as c:
            Y.check_thumb(self.jpg)
        self.assertIn("bytes (want 1..50)", str(c.exception))

    def test_metadata_limits_of_the_videos_resource(self):
        cases = [(MD.replace("Kod pisze AI, a ja się wstydziłem", "x" * 101), "title 101"), (MD.replace("Pierwsza linia", "a" * 5001), "bytes (max 5000)"),
                 (MD.replace("ai, kod", ", ".join(f"tag{i:03d}" for i in range(80))), "tags"), (MD.replace("Pierwsza", "a <b> Pierwsza"), "< or >"),
                 (MD.replace("Pierwsza", "{{LONG_URL}} Pierwsza"), "LONG_URL"), (MD.replace("Pierwsza", "[LINK: x] Pierwsza"), "[LINK: x]")]
        for md, frag in cases:
            self.assertTrue(any(frag in p for p in Y.read_meta(md).problems), frag)
        for md, frag in ((MD.replace("\n27\n", "\nScience\n"), "number of the category"), (MD.replace("\npl\n", "\npolski\n"), "wants a code")):
            self.assertTrue(any(frag in p for p in Y.read_meta(md).problems), frag)
        self.assertEqual(Y.read_meta(MD).problems, [])
        self.assertTrue(any("'Z'" in p for p in Y.read_meta(MD, "Z").problems))

    def test_tags_are_counted_the_way_the_api_counts_them(self):
        self.assertEqual(Y.tags_length(["ab", "cd ef"]), 2 + (5 + 2) + 1)  # a tag with a space counts as quoted, commas count
        self.assertEqual(Y.read_meta(MD).tags, ["ai", "kod", "wywiad z gościem"])

    def test_profiles_are_validated_and_the_example_is_nobodys_channel(self):
        with self.assertRaises(Y.YtError) as c: REAL_PROFILE("nope")
        self.assertIn("unknown channel", str(c.exception))
        example = Y.profiles(Y.EXAMPLE)
        self.assertEqual(list(example), ["mine"])
        self.assertIsNone(example["mine"]["expected_channel_id"])
        self.assertIsNotNone(Y.yt_slots.of(example["mine"]))
        p = self.tmp / "p.json"
        p.write_text(json.dumps({"channels": [dict(CHAN), dict(CHAN)]}))
        with self.assertRaises(Y.YtError) as c: Y.profiles(p)
        self.assertIn("twice", str(c.exception))
        for declared in ({k: v for k, v in CHAN.items() if k != "made_for_kids"}, {**CHAN, "contains_synthetic_media": "no"}):
            p.write_text(json.dumps({"channels": [declared]}))
            with self.assertRaises(Y.YtError) as c: Y.profiles(p)
            self.assertIn("true or false", str(c.exception))
        p.write_text(json.dumps({"channels": [{k: v for k, v in CHAN.items() if k != "expected_handle"}]}))
        with self.assertRaises(Y.YtError) as c: Y.profiles(p)
        self.assertIn("lacks expected_handle", str(c.exception))

    def test_a_playlist_typo_is_refused_in_the_dry_run(self):
        self.assertEqual(Y.resolve_playlist(CHAN, "PLabcdefghijkl"), "PLabcdefghijkl")
        with self.assertRaises(Y.YtError) as c: Y.resolve_playlist(CHAN, "mian")
        self.assertIn("not a name of the profile", str(c.exception))


class Send(Base):
    def test_wrong_channel_is_refused_before_any_upload(self):
        code = self.code()
        fake = Fake(self.script(handle="someoneelse"))
        with self.assertRaises(Y.YtError) as c:
            Y.run_upload(self.args(send=True, approve=code), ENV, fake, ledger=self.ledger)
        self.assertIn("@someoneelse", str(c.exception))
        self.assertFalse([x for x in fake.calls if "upload/youtube" in x[1]])  # no insert was attempted

    def test_expected_channel_id_is_enforced_too(self):
        with self.assertRaises(Y.YtError): Y.verify_channel({**CHAN, "expected_channel_id": "UC_OTHER"}, {"id": "UC1", "handle": "thandle", "title": "T"})

    def test_send_needs_the_code_of_exactly_this_upload(self):
        for approve in (None, "deadbeef0000"):
            fake = Fake([])
            with self.assertRaises(Y.YtError): Y.run_upload(self.args(send=True, approve=approve), ENV, fake, ledger=self.ledger)
            self.assertEqual(fake.calls, [])

    def test_full_upload_sends_the_planned_body_and_the_same_code_once(self):
        kw = {"thumb": str(self.jpg), "playlist": "main", "publish_at": "2099-01-01T10:00:00Z"}
        code = self.code(**kw)
        fake = Fake(self.script(extra=[session(), ("PUT", "up/s", ok({"id": "VID1", "status": {"privacyStatus": "private", "publishAt": "2099-01-01T10:00:00Z"}})),
                                       ("POST", "thumbnails/set", ok({})), ("GET", "playlistItems?part=id", ok({"items": []})), ("POST", "playlistItems", ok({}))]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = Y.run_upload(self.args(send=True, approve=code, **kw), ENV, fake, lambda s: None, ledger=self.ledger)
        self.assertEqual(rc, 0)
        self.assertIn("https://youtu.be/VID1", out.getvalue())
        self.assertIn("PINNED COMMENT", out.getvalue())
        self.assertNotIn("WARN", out.getvalue())
        body = json.loads(next(c for c in fake.calls if "uploadType=resumable" in c[1])[3])
        self.assertEqual((body["status"]["privacyStatus"], body["status"]["publishAt"]), ("private", "2099-01-01T10:00:00Z"))
        self.assertEqual(body["snippet"]["title"], "Kod pisze AI, a ja się wstydziłem")
        self.assertEqual(json.loads(fake.calls[-1][3])["snippet"]["playlistId"], "PL1234567890ab")
        with self.assertRaises(Y.YtError) as c:  # the same code a second time
            Y.run_upload(self.args(send=True, approve=code, **kw), ENV, Fake([]), ledger=self.ledger)
        self.assertIn("already claimed", str(c.exception))

    def test_a_privacy_that_youtube_changed_is_reported(self):
        fake = Fake(self.script(extra=[session(), ("PUT", "up/s", ok({"id": "V9", "status": {"privacyStatus": "private"}}))]))
        code = self.code(privacy="public")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            Y.run_upload(self.args(send=True, approve=code, privacy="public"), ENV, fake, lambda s: None, ledger=self.ledger)
        self.assertIn("WARN requested privacy public, YouTube set private", out.getvalue())

    def test_a_crash_after_the_claim_blocks_a_rerun_until_again(self):
        code = self.code()
        fake = Fake(self.script(extra=[("POST", "uploadType=resumable", Y.Resp(500, {}, b"x"))] * 4))
        with self.assertRaises(Y.YtError), self.assertLogs("yt_publish"):
            Y.run_upload(self.args(send=True, approve=code), ENV, fake, lambda s: None, ledger=self.ledger)
        self.assertIn('"started"', self.ledger.path.read_text())
        with self.assertRaises(Y.YtError) as c: Y.run_upload(self.args(send=True, approve=code), ENV, Fake([]), ledger=self.ledger)
        self.assertIn("--again", str(c.exception))

    def test_two_claims_of_one_code_cannot_both_pass(self):
        self.ledger.claim("c1", "t", "f1", False)
        with self.assertRaises(Y.YtError): self.ledger.claim("c1", "t", "f1", False)
        self.ledger.claim("c1", "t", "f1", True)  # --again
        self.ledger.claim("c2", "t", "f2", False)

    def test_a_line_cut_short_does_not_hide_the_next_claim(self):
        self.ledger.path.write_text('{"code": "x", "ch')
        self.ledger.claim("c1", "t", "f1", False)
        with self.assertRaises(Y.YtError), self.assertLogs("yt_publish", "WARNING"): self.ledger.claim("c1", "t", "f1", False)

    def test_a_film_youtube_cannot_process_is_not_waited_for(self):
        fake = Fake([("GET", "videos?part=processingDetails", ok({"items": [{"processingDetails": {"processingStatus": "failed"}}]}))])
        with self.assertRaises(Y.YtError) as c: Y.Client(CHAN, ENV, fake, lambda s: None).processed("V1")
        self.assertIn("could not process", str(c.exception))

    def test_a_torn_ledger_line_is_skipped_with_a_warning(self):
        self.ledger.path.write_text('{"code": "de\n{"state": "done"}\n')
        with self.assertLogs("yt_publish", "WARNING") as lg: self.ledger.claim("c1", "t", "f1", False)
        self.assertEqual(len(lg.output), 1)
        self.assertIn("line 1 is not JSON", lg.output[0])

    def test_chunks_go_by_the_servers_offset_not_by_what_was_sent(self):
        """a 308 whose Range is shorter than the chunk, a 308 without Range (= nothing stored), a 5xx and a lost last answer"""
        put = lambda r: ("PUT", "up/s", r)
        fake = Fake(self.script(extra=[
            session(),
            put(Y.Resp(308, {"range": "bytes=0-399"}, b"")), put(Y.Resp(308, {"range": "bytes=0-199"}, b"")),  # chunk 0-399, the server holds 200
            put(Y.Resp(308, {}, b"")), put(Y.Resp(308, {}, b"")),  # chunk from 200, the server holds nothing
            put(Y.Resp(503, {}, b"")), put(Y.Resp(308, {"range": "bytes=0-799"}, b"")),  # chunk from 0 answered 5xx, the server holds 800
            put(Y.Resp(0, {}, b"timeout")), put(ok({"id": "V2"}))]))  # the last chunk's answer is lost, the status says finished
        with mock.patch.object(Y, "CHUNK", 400):
            self.send(fake)
        ranges = [c[2]["Content-Range"] for c in fake.calls if c[0] == "PUT"]
        self.assertEqual(ranges, ["bytes 0-399/1000", "bytes */1000", "bytes 200-599/1000", "bytes */1000",
                                  "bytes 0-399/1000", "bytes */1000", "bytes 800-999/1000", "bytes */1000"])
        self.assertTrue(all(c[3] == b"" for c in fake.calls if c[0] == "PUT" and c[2]["Content-Range"].startswith("bytes */")))

    def test_a_401_in_the_middle_of_an_upload_refreshes_the_token_once(self):
        fake = Fake(self.script(extra=[session(), ("PUT", "up/s", Y.Resp(401, {}, b"expired")), ("POST", "oauth2.googleapis.com", ok({"access_token": "AT2"})),
                                       ("PUT", "up/s", Y.Resp(308, {}, b"")), ("PUT", "up/s", ok({"id": "V4"}))]))
        self.send(fake)
        self.assertEqual(fake.calls[-1][2]["Authorization"], "Bearer AT2")

    def test_a_server_that_does_not_advance_stops_the_upload(self):
        stuck = [session()] + [("PUT", "up/s", Y.Resp(308, {}, b""))] * (2 * Y.PATIENT)
        with self.assertRaises(Y.YtError) as c: self.send(Fake(self.script(extra=stuck)))
        self.assertIn("does not advance", str(c.exception))

    def test_an_expired_upload_session_is_named(self):
        with self.assertRaises(Y.YtError) as c: self.send(Fake(self.script(extra=[session(), ("PUT", "up/s", Y.Resp(404, {}, b""))])))
        self.assertIn("session expired", str(c.exception))

    def test_5xx_is_retried_with_backoff_then_a_4xx_stops_with_context(self):
        sleeps = []
        fake = Fake([("POST", "oauth2", Y.Resp(503, {}, b"busy")), ("POST", "oauth2", Y.Resp(0, {}, b"timeout")), ("POST", "oauth2", ok({"access_token": "AT"})),
                     ("GET", "channels?part=snippet", Y.Resp(403, {}, b'{"error":"quotaExceeded"}'))])
        cl = Y.Client(CHAN, ENV, fake, sleeps.append, film="film1")
        with self.assertLogs("yt_publish"): cl.authorise()
        self.assertEqual(sleeps, [2.0, 4.0])
        with self.assertLogs("yt_publish", "ERROR") as lg, self.assertRaises(Y.YtError) as c: cl.whoami()
        for part in ("film film1", "channel t", "channels.list", "HTTP 403", "quotaExceeded"):
            self.assertIn(part, str(c.exception))
        self.assertIn("film film1", lg.output[0])
        self.assertEqual(len(fake.calls), 4)  # the 403 was not retried

    def test_a_revoked_refresh_token_says_to_run_auth(self):
        cl = Y.Client(CHAN, ENV, Fake([("POST", "oauth2", Y.Resp(400, {}, b'{"error":"invalid_grant"}'))]))
        with self.assertLogs("yt_publish", "ERROR"), self.assertRaises(Y.YtError) as c: cl.authorise()
        self.assertIn("auth --channel t", str(c.exception))
        self.assertIn("7 days", str(c.exception))

    def test_a_missing_token_or_client_secret_is_named(self):
        for env, frag in (({"CS": ENV["CS"]}, "RT is not in the environment"), ({"RT": "x"}, "CS is not in the environment"), ({"RT": "x", "CS": "nope"}, "not the JSON")):
            with self.assertRaises(Y.YtError) as c: Y.Client(CHAN, env, Fake([])).authorise()
            self.assertIn(frag, str(c.exception))

    def test_a_failing_thumbnail_keeps_the_video_and_says_how_to_finish(self):
        fake = Fake(self.script(extra=[session(), ("PUT", "up/s", ok({"id": "V3"})), ("POST", "thumbnails/set", Y.Resp(400, {}, b"bad"))]))
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertLogs("yt_publish", "ERROR"):
            rc = self.send(fake, thumb=str(self.jpg))
        self.assertEqual(rc, 1)
        self.assertIn("finish --channel t --send", err.getvalue())

    def test_a_short_waits_for_processing_before_its_thumbnail(self):
        sleeps = []
        fake = Fake([("GET", "processingDetails", ok({"items": [{"processingDetails": {"processingStatus": "processing"}}]})),
                     ("GET", "processingDetails", ok({"items": [{"processingDetails": {"processingStatus": "succeeded"}}]})), ("POST", "thumbnails/set", ok({}))])
        with quiet(): self.assertEqual(Y.finish(Y.Client(CHAN, ENV, fake, sleeps.append), "V", self.jpg, None, True), 0)
        self.assertEqual(sleeps, [10])
        self.assertEqual([c[0] for c in fake.calls], ["GET", "GET", "POST"])

    def finish_args(self):
        return argparse.Namespace(channel="t", video_id="V1", thumb=str(self.jpg), playlist="main", short=False, send=True)

    def test_finish_sends_thumbnail_and_playlist_to_the_right_channel_only(self):
        fake = Fake(self.script(extra=[("POST", "thumbnails/set", ok({})), ("GET", "playlistItems?part=id", ok({"items": []})), ("POST", "playlistItems", ok({}))]))
        with quiet(): self.assertEqual(Y.run_finish(self.finish_args(), ENV, fake, lambda s: None), 0)
        self.assertIn("videoId=V1", next(c[1] for c in fake.calls if "thumbnails/set" in c[1]))
        fake = Fake(self.script(handle="someoneelse"))
        with self.assertRaises(Y.YtError) as c: Y.run_finish(self.finish_args(), ENV, fake, lambda s: None)
        self.assertIn("@someoneelse", str(c.exception))
        self.assertEqual([m for m, *_ in fake.calls], ["POST", "GET"])  # the token and the question whose channel it is, nothing else

    def test_finish_is_a_dry_run_without_send(self):
        a = argparse.Namespace(channel="t", video_id="V", thumb=str(self.jpg), playlist="main", short=False, send=False)
        out, fake = io.StringIO(), Fake([])
        with contextlib.redirect_stdout(out): rc = Y.run_finish(a, {}, fake)
        self.assertEqual((rc, fake.calls), (0, []))
        self.assertIn("DRY RUN", out.getvalue())


class Consent(Base):
    def link(self, said):
        return urllib.parse.parse_qs(urllib.parse.urlparse(next(s for s in said if "accounts.google.com" in s).split("\n")[1]).query)

    def test_the_consent_link_is_pkce_offline_and_carries_no_secret(self):
        verifier, challenge = Y.pkce()
        self.assertEqual(challenge, base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode())
        url = Y.auth_url("cid", "http://127.0.0.1:1", challenge, "st")
        for part in ("code_challenge_method=S256", "access_type=offline", "youtube.upload", "state=st", "redirect_uri=http%3A%2F%2F127.0.0.1%3A1"):
            self.assertIn(part, url)
        self.assertNotIn("client_secret", url)

    def test_what_the_owner_pastes_back_is_understood_in_three_forms_and_a_foreign_state_is_refused(self):
        self.assertEqual(Y.parse_consent_answer("http://127.0.0.1:8771/?state=S&code=4%2F0AbC-d_e&scope=x", "S"), "4/0AbC-d_e")
        self.assertEqual(Y.parse_consent_answer("state=S&code=abc", "S"), "abc")
        self.assertEqual(Y.parse_consent_answer("  4/0AbCdEfGhIjK  ", "S"), "4/0AbCdEfGhIjK")
        for text, frag in (("http://127.0.0.1:8771/?state=OTHER&code=abc", "another consent request"), ("http://127.0.0.1:8771/?error=access_denied&state=S", "access_denied"),
                           ("", "nothing pasted"), ("this is not it", "no code")):
            with self.assertRaises(Y.YtError, msg=text) as c: Y.parse_consent_answer(text, "S")
            self.assertIn(frag, str(c.exception))

    def test_remote_auth_prints_a_link_with_the_fixed_port_exchanges_the_pasted_code_and_writes_the_token_to_the_vault(self):
        vault, seen, state, said = FakeVault(), {}, {}, []

        def http(method, url, headers, body):
            if "oauth2" in url:
                seen["form"] = urllib.parse.parse_qs(body.decode())
                return ok({"access_token": "AT", "refresh_token": "NEWREFRESH"})
            return me()

        orig = Y.secrets.token_urlsafe

        def token(n=32):
            return state.setdefault("s", "STATE_" + orig(4)) if n == 16 else orig(n)

        with mock.patch.object(Y.secrets, "token_urlsafe", side_effect=token):
            Y.run_auth(CHAN, ENV, vault, http, remote=True, read=lambda: f"http://127.0.0.1:8771/?state={state['s']}&code=CODE123", say=said.append)
        q = self.link(said)
        self.assertEqual((q["redirect_uri"], q["client_id"]), (["http://127.0.0.1:8771"], ["cid"]))
        self.assertEqual((seen["form"]["code"], seen["form"]["redirect_uri"]), (["CODE123"], ["http://127.0.0.1:8771"]))
        self.assertTrue(seen["form"]["code_verifier"][0])
        self.assertEqual(vault.store, {"RT": "NEWREFRESH"})
        self.assertNotIn("NEWREFRESH", "\n".join(said))  # the token is never printed
        self.assertIn("stored and read back", said[-1])

    def test_auth_with_a_token_of_the_wrong_channel_stores_nothing(self):
        vault = FakeVault()
        http = Fake([("POST", "oauth2.googleapis.com/token", ok({"access_token": "AT", "refresh_token": "R"})), ("GET", "channels?part=snippet", me("someoneelse"))])
        with self.assertRaises(Y.YtError) as c: Y.run_auth(CHAN, ENV, vault, http, remote=True, read=lambda: "CODE_1234567890", say=lambda s: None)
        self.assertIn("@someoneelse", str(c.exception))
        self.assertEqual(vault.writes, [])

    def test_auth_refuses_when_google_returns_no_refresh_token_or_the_vault_does_not_return_the_write(self):
        http = Fake([("POST", "oauth2.googleapis.com/token", ok({"access_token": "AT"}))])
        with self.assertRaises(Y.YtError) as c: Y.run_auth(CHAN, ENV, FakeVault(), http, remote=True, read=lambda: "CODE_1234567890", say=lambda s: None)
        self.assertIn("no refresh token", str(c.exception))
        http = Fake([("POST", "oauth2.googleapis.com/token", ok({"access_token": "AT", "refresh_token": "R"})), ("GET", "channels?part=snippet", me())])
        with self.assertRaises(Y.YtError) as c: Y.run_auth(CHAN, ENV, FakeVault(drop=True), http, remote=True, read=lambda: "CODE_1234567890", say=lambda s: None)
        self.assertIn("does not return", str(c.exception))

    def test_local_auth_uses_the_loopback_redirect_of_its_listener(self):
        class L:
            redirect = "http://127.0.0.1:43210"

            def __init__(self, state): self.state = state

            def code(self): return "LOCALCODE"

        http = Fake([("POST", "oauth2.googleapis.com/token", ok({"access_token": "AT", "refresh_token": "R2"})), ("GET", "channels?part=snippet", me())])
        vault, said = FakeVault(), []
        Y.run_auth(CHAN, ENV, vault, http, remote=False, say=said.append, listener=L)  # type: ignore[arg-type]
        self.assertEqual(self.link(said)["redirect_uri"], ["http://127.0.0.1:43210"])
        self.assertEqual(vault.store["RT"], "R2")

    def test_the_loopback_listener_ignores_a_probe_and_takes_the_request_with_its_state(self):
        lst = Y.Listener("GOOD", wait_s=5)
        port = int(lst.redirect.rsplit(":", 1)[1])
        for path, status in (("/", 404), ("/?state=BAD&code=x", 404), ("/?state=GOOD&code=THECODE", 200)):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", path)
            self.assertEqual(c.getresponse().status, status)
            c.close()
        self.assertEqual(lst.code(), "THECODE")
        with self.assertRaises(Y.YtError) as e: Y.Listener("S2", wait_s=1).code()  # nobody came
        self.assertIn("no consent within", str(e.exception))


RULED = {**CHAN, "slots": {"zone": "Europe/Warsaw", "hour": 17, "news_hour": 12, "news_gap_h": 3}}


class Slots(Base):
    """the publishing rule is asked before the first byte (yt_slots.py holds the rule, tests/test_yt_slots.py its cases)"""

    def schedule(self, *times):
        """two pages of the channel's uploads"""
        head = ("GET", "channels?part=contentDetails", ok({"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]}))
        pages = []
        for n, at in enumerate(times):
            more = {"nextPageToken": f"p{n + 1}"} if n + 1 < len(times) else {}
            pages += [("GET", "playlistItems?", ok({"items": [{"contentDetails": {"videoId": f"v{n}"}}], **more})),
                      ("GET", "videos?part=status", ok({"items": [{"status": {"publishAt": at} if at else {}, "snippet": {"title": f"film {n}"}}]}))]
        return self.script(extra=[head, *pages, session(), ("PUT", "up/s", as_asked)])

    def test_a_day_inside_the_queue_is_refused_before_anything_is_sent_or_claimed(self):
        self.chan = RULED
        fake = Fake(self.schedule("2099-01-05T16:00:00Z", "2099-01-06T16:00:00Z"))
        with self.assertRaises(Y.YtError) as c: self.send(fake, publish_at="2099-01-05T18:00:00Z")
        self.assertIn("next free: 2099-01-07T16:00:00Z", str(c.exception))
        self.assertFalse([x for x in fake.calls if "upload/youtube" in x[1]])
        self.assertFalse(self.ledger.path.exists())

    def test_the_end_of_the_queue_news_and_a_named_exception_go_out(self):
        self.chan = RULED
        for kw in ({"publish_at": "2099-01-07T16:00:00Z"}, {"publish_at": "2099-01-05T11:00:00Z", "news": True},
                   {"publish_at": "2099-01-05T18:00:00Z", "same_day": "two parts of one film"}):
            with self.subTest(kw):
                self.video.write_bytes(repr(kw).encode())  # three films
                self.assertEqual(self.send(Fake(self.schedule("2099-01-05T16:00:00Z", None, "2099-01-06T16:00:00Z")), **kw), 0)

    def test_the_slots_command_prints_the_queue_and_the_next_times(self):
        self.chan = RULED
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            Y.run_slots(argparse.Namespace(channel="t"), ENV, Fake(self.schedule("2026-12-05T16:00:00Z")), now=NOW)
        self.assertIn("film 0", out.getvalue())
        self.assertIn("next free: 2026-12-06T16:00:00Z", out.getvalue())
        self.assertIn("next news: 2026-12-02T11:00:00Z", out.getvalue())


    def test_a_channel_without_any_film_yet_has_an_empty_queue(self):
        self.chan = RULED
        head = ("GET", "channels?part=contentDetails", ok({"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]}))
        gone = ("GET", "playlistItems?", Y.Resp(404, {}, b'{"error": {"errors": [{"reason": "playlistNotFound"}]}}'))
        self.assertEqual(self.send(Fake(self.script(extra=[head, gone, session(), ("PUT", "up/s", as_asked)])), publish_at="2099-01-07T16:00:00Z"), 0)


    def test_a_film_that_went_out_today_has_taken_today(self):
        self.chan = RULED
        day = datetime.datetime(2099, 1, 5, 9, tzinfo=datetime.timezone.utc)
        head = ("GET", "channels?part=contentDetails", ok({"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]}))
        for published, refused in (("2099-01-05T07:00:00Z", True), ("2099-01-04T07:00:00Z", False)):
            films = [("GET", "playlistItems?", ok({"items": [{"contentDetails": {"videoId": "v"}}]})),
                     ("GET", "videos?part=status", ok({"items": [{"status": {"privacyStatus": "public"}, "snippet": {"title": "x", "publishedAt": published}}]}))]
            cl = Y.Client(RULED, ENV, Fake([head, *films]), lambda s: None)
            with self.subTest(published), self.assertRaises(Y.YtError) if refused else contextlib.nullcontext(), quiet():
                Y.check_slot(cl, "2099-01-05T16:00:00Z", False, None, day)

    def test_the_rule_flags_need_an_hour(self):
        with self.assertRaises(Y.YtError): self.dry(news=True)
        with self.assertRaises(Y.YtError): self.dry(same_day="why")


class LostAnswers(Base):
    def client(self, *script):
        fake = Fake(script)
        return Y.Client(CHAN, ENV, fake, lambda s: None, film="film"), fake

    def test_a_film_is_added_to_a_playlist_once_also_when_the_answer_got_lost(self):
        cl, fake = self.client(("GET", "playlistItems?part=id", ok({"items": []})), ("POST", "playlistItems", Y.Resp(0, {}, b"timed out")),
                               ("GET", "playlistItems?part=id", ok({"items": [{"id": "x"}]})))
        with self.assertRaises(Y.YtError), self.assertLogs("yt_publish"): cl.playlist("V1", "PL1234567890ab")
        cl.playlist("V1", "PL1234567890ab")  # `finish`: it is there after all
        self.assertEqual([c[0] for c in fake.calls], ["GET", "POST", "GET"])

    def test_an_outage_of_minutes_does_not_end_the_upload_and_a_longer_one_says_what_to_do(self):
        down = ("PUT", "up/s", Y.Resp(0, {}, b"network down"))
        with self.assertLogs("yt_publish"):
            self.assertEqual(self.send(Fake(self.script(extra=[session(), *[down] * 10, ("PUT", "up/s", as_asked)]))), 0)
        self.video.write_bytes(b"w" * 1000)
        with self.assertLogs("yt_publish"), self.assertRaises(Y.YtError) as c: self.send(Fake(self.script(extra=[session(), *[down] * 40])))
        self.assertIn("--again", str(c.exception))

    def test_minutes_of_server_errors_on_a_chunk_do_not_end_the_upload(self):
        """the server answers the question what it holds, but refuses the chunk"""
        busy = [("PUT", "up/s", Y.Resp(503, {}, b"busy")), ("PUT", "up/s", Y.Resp(308, {}, b""))]
        waited = []
        with contextlib.redirect_stdout(io.StringIO()):
            rc = Y.run_upload(self.args(send=True, approve=self.code()), ENV, Fake(self.script(extra=[session(), *busy * 10, ("PUT", "up/s", as_asked)])),
                              waited.append, ledger=self.ledger)
        self.assertEqual(rc, 0)
        self.assertGreater(sum(waited), 300)

    def test_the_address_of_the_film_is_printed_even_when_the_ledger_cannot_be_written(self):
        out = io.StringIO()
        code = self.code()
        with contextlib.redirect_stdout(out), self.assertLogs("yt_publish", "WARNING"), mock.patch.object(self.ledger, "append", side_effect=OSError("disk full")):
            rc = Y.run_upload(self.args(send=True, approve=code), ENV, Fake(self.script(extra=[session(), ("PUT", "up/s", as_asked)])), lambda s: None, ledger=self.ledger)
        self.assertEqual(rc, 0)
        self.assertIn("https://youtu.be/V1", out.getvalue())


class Network(unittest.TestCase):
    def test_the_real_transport_gives_back_every_status_and_no_answer_as_zero(self):
        class H(BaseHTTPRequestHandler):
            def do_PUT(self):
                self.send_response(308)
                self.send_header("Range", "bytes=0-9")
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_GET(self):
                self.send_response(302)
                self.send_header("Location", "http://localhost:1/elsewhere")
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, format, *args): pass
        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=lambda: [srv.handle_request() for _ in range(2)], daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_port}/"
        got = Y.urllib_http("PUT", url, {}, b"x")
        self.assertEqual((got.status, got.headers["range"]), (308, "bytes=0-9"))
        self.assertEqual(Y.urllib_http("GET", url, {"Authorization": "Bearer MADE-UP"}, None).status, 302)  # said, not followed: the token stays here
        srv.server_close()
        self.assertEqual(Y.urllib_http("PUT", url, {}, b"x").status, 0)


class Changes(Base):
    def test_the_code_belongs_to_one_channel_and_the_dry_run_names_it(self):
        before = self.code()
        self.assertIn("@thandle", self.dry()[1])
        self.chan = {**CHAN, "expected_handle": "another"}
        self.assertNotEqual(self.code(), before)


    def test_a_film_that_changes_after_the_code_is_not_sent(self):
        real = Y.Client.verify

        def swap(cl):
            self.video.write_bytes(b"x" * 1000)
            return real(cl)
        fake = Fake(self.script(extra=[session()]))
        with mock.patch.object(Y.Client, "verify", swap), self.assertRaises(Y.YtError) as c: self.send(fake)
        self.assertIn("changed after the dry run", str(c.exception))
        self.assertNotIn("PUT", [x[0] for x in fake.calls])

    def test_the_same_film_under_another_title_or_time_needs_again(self):
        sent = lambda: Fake(self.script(extra=[session(), ("PUT", "up/s", as_asked)]))
        self.assertEqual(self.send(sent()), 0)
        with self.assertRaises(Y.YtError) as c: self.send(Fake([]), variant="B")
        self.assertIn("video V1", str(c.exception))
        self.assertEqual(self.send(sent(), variant="B", again=True), 0)

    def test_two_uploads_to_one_channel_do_not_run_together(self):
        with Y.one_upload("t", self.tmp), self.assertRaises(Y.YtError) as c: self.send(Fake([]))
        self.assertIn("another upload is running", str(c.exception))

    def test_what_youtube_did_not_confirm_is_said(self):
        for answer, words in (({"id": "V1"}, "requested privacy"), ({"id": "V1", "status": {"privacyStatus": "private"}}, "asked for publishAt")):
            fake = Fake(self.script(extra=[session(), ("PUT", "up/s", Y.Resp(0, {}, b"")), ("PUT", "up/s", ok(answer))]))
            code = self.code(publish_at="2099-01-07T16:00:00Z")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = Y.run_upload(self.args(send=True, approve=code, publish_at="2099-01-07T16:00:00Z", again=True), ENV, fake, lambda s: None, ledger=self.ledger)
            self.assertEqual(rc, Y.NOT_AS_ASKED)
            self.assertIn("WARN " + words, out.getvalue())

    def test_a_malformed_list_of_channels_is_named(self):
        path = self.tmp / "p.json"
        for text in ("{}", "[]", "{", '{"channels": ["x"]}', '{"channels": {"a": 1}}'):
            path.write_text(text)
            with self.assertRaises(Y.YtError): Y.profiles(path)
        with self.assertRaises(Y.YtError): Y.resolve_playlist(CHAN, "tutorialz-main")


class Cover(Base):
    def test_a_short_without_a_cover_or_without_its_flag_is_refused_in_the_dry_run(self):
        self.size = (1080, 1920, 45.0)
        rc, text = self.dry()
        self.assertEqual(rc, 1)
        self.assertIn("add --short", text)
        self.assertIn("random frame", text)
        self.assertEqual(self.dry(short=True)[0], 1)
        self.assertEqual(self.dry(short=True, thumb=str(self.jpg))[0], 0)
        self.assertEqual(self.dry(short=True, no_thumb="test upload")[0], 0)

    def test_a_long_needs_no_cover_and_an_unreadable_file_is_named(self):
        self.size = (1080, 1920, 181.0)
        self.assertEqual(self.dry()[0], 0)
        self.size = None
        self.assertIn("cannot read the picture", self.dry()[1])

    def test_probe_reads_a_real_file_and_reports_a_broken_one(self):
        film = self.tmp / "real.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=90x160:d=1", str(film)], check=True)
        self.assertEqual(REAL_PROBE(film), (90, 160, 1.0))
        turned = self.tmp / "turned.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-display_rotation", "90", "-i", str(film), "-c", "copy", str(turned)], check=True)
        self.assertEqual(REAL_PROBE(turned), (160, 90, 1.0))
        with self.assertLogs("yt_publish", "WARNING"): self.assertIsNone(REAL_PROBE(self.video))


class Leaks(Base):
    def test_a_refused_send_does_not_hand_over_the_code(self):
        with self.assertRaises(Y.YtError) as c: Y.run_upload(self.args(send=True), ENV, Fake([]), ledger=self.ledger)
        self.assertNotIn(self.code(), str(c.exception))

    def test_the_whole_film_the_whole_description_and_the_tags_are_covered_and_shown(self):
        self.video.write_bytes(b"h" * 5_000_000)
        before = self.code()
        with self.video.open("r+b") as f:
            f.seek(2_500_000)
            f.write(b"x")
        self.assertNotEqual(self.code(), before)
        text = self.dry()[1]
        self.assertIn("    | 0:00 Start", text)
        self.assertIn("ai, kod, wywiad z gościem", text)

    def test_an_answer_that_is_not_json_is_not_quoted(self):
        with self.assertRaises(Y.YtError) as c: Y.Resp(200, {}, b'{"access_token": "MADE-UP", trunc').json()
        self.assertNotIn("MADE-UP", str(c.exception))

    def test_a_silent_connection_does_not_hold_up_the_consent(self):
        lst = Y.Listener("st", wait_s=20)
        port = lst.srv.server_port
        with socket.create_connection(("127.0.0.1", port)):
            time.sleep(0.2)
            with urllib.request.urlopen(f"{lst.redirect}/?state=st&code=abc", timeout=15) as r: self.assertEqual(r.status, 200)
        self.assertEqual(lst.code(), "abc")


class CommandLine(Base):
    """main(): a stored secret reaches the calls that need it, and a dry run opens no store"""

    def main(self, *argv, http=None):
        opened, store = [], Y.FileStore(self.tmp / "secrets")
        for name, value in ENV.items():
            if store.get(name) is None: store.put(name, value)
        clean = {k: v for k, v in os.environ.items() if k not in ENV}
        out = io.StringIO()
        with mock.patch.dict(os.environ, clean, clear=True), mock.patch.object(Y, "secret_store", lambda: opened.append(1) or store), \
                mock.patch.object(Y, "with_stored", side_effect=lambda *a, _real=Y.with_stored: opened.append(2) or _real(*a)), \
                mock.patch.object(Y, "SEEN", self.ledger.path), mock.patch.object(Y.OPENER, "open", side_effect=http or AssertionError("network")), \
                mock.patch.object(Y.time, "sleep"), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            return Y.main(list(argv)), out.getvalue(), opened

    def test_stored_secrets_are_used_for_slots_and_send_and_not_for_a_dry_run(self):
        self.chan = RULED
        upload = ("upload", "--channel", "t", str(self.video), "--md", str(self.md))
        rc, text, opened = self.main(*upload)
        self.assertEqual((rc, 2 in opened), (0, False))
        seen = []

        def google(req, timeout):
            seen.append(urllib.parse.parse_qs((req.data or b"").decode()).get("refresh_token"))
            raise urllib.error.HTTPError(req.full_url, 400, "no", Message(), io.BytesIO(b"stop here"))
        for argv in (("slots", "--channel", "t"), (*upload, "--send", "--approve", text.split("--approve ")[1].split()[0])):
            seen.clear()
            with self.subTest(argv[0]), self.assertLogs("yt_publish", "ERROR"):
                self.assertEqual(self.main(*argv, http=google)[0], 1)
            self.assertEqual(seen, [["refresh"]])       # the token from the store went to Google's token address


class FileStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = Y.FileStore(Path(tempfile.mkdtemp()) / "vp-youtube")

    def test_a_secret_is_only_for_its_owner_and_can_be_replaced(self):
        self.assertIsNone(self.store.get("RT"))
        for value in ("one", "two"):
            self.store.put("RT", value)
            self.assertEqual(self.store.get("RT"), value)
        self.assertEqual((self.store.folder / "RT").stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.store.folder.stat().st_mode & 0o777, 0o700)
        (self.store.folder / "RT").chmod(0o644)
        with self.assertRaises(Y.YtError): self.store.get("RT")
        (self.store.folder / "RT").chmod(0o600)
        self.store.folder.chmod(0o777)
        with self.assertRaises(Y.YtError): self.store.get("RT")
        with self.assertRaises(Y.YtError): self.store.put("RT", "three")

    def test_an_empty_setting_is_no_setting(self):
        """an empty VP_YT_SECRETS once meant the current folder: the token would lie in the checkout"""
        code = "import yt_publish as Y; print(Y.STORE_DIR.is_absolute(), Y.SEEN.is_absolute())"
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, "VP_YT_SECRETS": "", "VP_YT_SEEN": ""}, capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.split(), ["True", "True"])

    def test_the_environment_wins_over_the_store(self):
        self.store.put("RT", "stored")
        self.assertEqual(Y.with_stored(CHAN, {"CS": "x"}, self.store), {"CS": "x", "RT": "stored"})
        self.assertEqual(Y.with_stored(CHAN, {"CS": "x", "RT": "env"}, self.store)["RT"], "env")


class VaultTest(unittest.TestCase):
    def bridge(self, fail_post=False, missing=False, fail_all=False):
        calls = []

        def req(method, path, token=None, body=None):
            calls.append(method)
            if fail_all or (method == "POST" and fail_post): raise SystemExit(f"[BLAD API] {method} x -> {500 if fail_all else 400}: nope")

        def get_secret(tok, wid, env, name):
            if missing: raise SystemExit(f"[BRAK SEKRETU] '{name}'")
            return "stored"

        mod = types.SimpleNamespace(DEFAULT_PROJECT="P", ua_login=lambda: "tok", find_workspace=lambda tok, name: {"id": "W1"}, _req=req, get_secret=get_secret)
        return mod, calls

    def test_put_creates_then_updates_when_it_exists(self):
        for fail_post, expect in ((False, ["POST"]), (True, ["POST", "PATCH"])):
            mod, calls = self.bridge(fail_post=fail_post)
            with mock.patch.dict(sys.modules, {"infisical_bridge": mod}): Y.BridgeVault().put("YT_X", "v")
            self.assertEqual(calls, expect)

    def test_a_failed_write_is_an_error_without_the_value(self):
        mod, _ = self.bridge(fail_all=True)
        with mock.patch.dict(sys.modules, {"infisical_bridge": mod}), self.assertRaises(Y.YtError) as c: Y.BridgeVault().put("YT_X", "secretvalue")
        self.assertIn("vault write of YT_X failed", str(c.exception))
        self.assertNotIn("secretvalue", str(c.exception))

    def test_get_reads_or_returns_none_for_a_missing_secret(self):
        mod, _ = self.bridge()
        with mock.patch.dict(sys.modules, {"infisical_bridge": mod}): self.assertEqual(Y.BridgeVault().get("YT_X"), "stored")
        mod, _ = self.bridge(missing=True)
        with mock.patch.dict(sys.modules, {"infisical_bridge": mod}): self.assertIsNone(Y.BridgeVault().get("YT_X"))


if __name__ == "__main__":
    unittest.main()
