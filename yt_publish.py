#!/usr/bin/env python3
"""yt_publish.py: upload a film to a YouTube channel through the Data API v3 (ADR-0035), one profile per channel.

Profiles are data (style/youtube_channels.json): handle the token must belong to, names of the vault secrets, defaults.
Title, description and tags come from out/youtube/<long|short>.md (`## Tytuły`, `## Opis`, `## Tagi`) as the other
checks read them (title_check.titles, desc_check.section); nothing is typed in again.

  python3 yt_publish.py channels
  python3 yt_publish.py auth   <channel>                           one-time consent in a browser (Desktop client, PKCE)
  python3 yt_publish.py upload <channel> VIDEO.mp4 --md out/youtube/long.md [--variant A] [--thumb F.jpg]
                               [--playlist ID|name] [--publish-at 2026-12-01T17:00:00Z] [--privacy private|unlisted|public]
                               [--short] [--synthetic] [--made-for-kids] [--send --approve CODE]
  python3 yt_publish.py finish <channel> VIDEO_ID [--thumb F.jpg] [--playlist ID|name] [--short]

upload without --send is a DRY RUN: it validates everything, prints what would be sent, the quota it would cost and an
approval code, and touches neither the network nor the token. --send needs that code: what was approved is exactly what
goes out (any change to the file size, title, description, tags, privacy, time or thumbnail changes the code). The same
approval is sent once; a rerun is refused until --again. Privacy defaults to private; --publish-at forces private (the
API accepts publishAt only on a private video); public needs --privacy public on purpose.
Secrets only from the environment (vault bridge): see docs/youtube-upload.md. Exit 0 = ok / dry run, 1 = refused or failed.
"""
from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import json
import logging
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import NamedTuple

import desc_check
import title_check

ROOT = Path(__file__).resolve().parent
PROFILES = ROOT / "style" / "youtube_channels.json"
TOKEN_DIR = Path(os.environ.get("VP_YT_TOKEN_DIR", "~/.config/vp-youtube")).expanduser()
SEEN = Path(os.environ.get("VP_YT_SEEN", "~/.local/state/vp-youtube/sent.jsonl")).expanduser()
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
AUTH_URL, TOKEN_URL = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
# developers.google.com/youtube/v3/determine_quota_cost (read 2026-11-29): videos.insert 1 in its own bucket of 100 a day,
# everything else 10,000 a day: thumbnails.set 50, playlistItems.insert 50, videos.list 1, channels.list 1
QUOTA = {"videos.insert": 1, "thumbnails.set": 50, "playlistItems.insert": 50, "videos.list": 1, "channels.list": 1}
# thumbnails.set: jpeg or png, 50 MB (developers.google.com/youtube/v3/docs/thumbnails/set, read 2026-11-29)
THUMB_MAX, THUMB_MAGIC = 50 * 1024 * 1024, {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}
TITLE_MAX, DESC_MAX_BYTES, TAGS_MAX = 100, 5000, 500  # videos resource: snippet.title, snippet.description, snippet.tags[]
CHUNK = 8 * 1024 * 1024  # a multiple of 256 KiB, as the resumable protocol asks
MIN_LEAD = datetime.timedelta(minutes=5)  # a publishAt closer than this is a typo: a past time publishes at once
RETRIES, BACKOFF_S = 4, 2.0
PRIVACY = ("private", "unlisted", "public")
log = logging.getLogger("yt_publish")


class YtError(Exception):
    """a refusal or a failed call; the message carries the film, the channel and the call"""


class Resp(NamedTuple):
    status: int
    headers: dict
    body: bytes

    def json(self) -> dict:
        return json.loads(self.body or b"{}")


Http = Callable[[str, str, dict, bytes | None], Resp]  # (method, url, headers, body) -> Resp; replaced by a fake in the tests


def urllib_http(method: str, url: str, headers: dict, body: bytes | None) -> Resp:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return Resp(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        return Resp(e.code, {k.lower(): v for k, v in e.headers.items()}, e.read())
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        return Resp(0, {}, str(e).encode())  # status 0 = no answer: retried like a 5xx


# ---------- data ----------

def profiles(path: Path = PROFILES) -> dict[str, dict]:
    return {c["id"]: c for c in json.loads(path.read_text())["channels"]}


def profile(channel: str, path: Path = PROFILES) -> dict:
    p = profiles(path)
    if channel not in p: raise YtError(f"unknown channel {channel!r}; profiles: {', '.join(sorted(p)) or 'none'} ({path.name})")
    return p[channel]


def tags_length(tags: list[str]) -> int:
    """the API's count of snippet.tags[]: commas between items count, a tag with a space counts as if in quotes"""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(len(tags) - 1, 0)


class Meta(NamedTuple):
    title: str
    description: str
    tags: list[str]


def read_meta(md: str, variant: str = "A") -> Meta:
    """title of one `## Tytuły` variant, `## Opis`, `## Tagi` of an out/youtube md; every limit of the videos resource is checked"""
    rows = {r["variant"]: r["title"] for r in title_check.titles(md)}
    if variant not in rows: raise YtError(f"no title variant {variant!r} in `## Tytuły` (have: {', '.join(rows) or 'none'})")
    title, desc = rows[variant].strip(), (desc_check.section(md, "Opis") or "").strip()
    raw = desc_check.section(md, "Tagi") or ""
    tags = [t.strip().lstrip("#") for t in re.split(r"[,\n]", raw) if t.strip()]
    bad = []
    if not title: bad.append("empty title")
    if len(title) > TITLE_MAX: bad.append(f"title {len(title)} characters (max {TITLE_MAX})")
    if not desc: bad.append("no `## Opis`")
    if len(desc.encode()) > DESC_MAX_BYTES: bad.append(f"description {len(desc.encode())} bytes (max {DESC_MAX_BYTES})")
    if re.search(r"[<>]", title + desc): bad.append("title or description holds < or > (the API refuses them)")
    if "{{LONG_URL}}" in desc: bad.append("description still has {{LONG_URL}} (desc_check.py --fill-long after the long is out)")
    if tags_length(tags) > TAGS_MAX: bad.append(f"tags {tags_length(tags)} characters (max {TAGS_MAX})")
    if bad: raise YtError("metadata refused: " + "; ".join(bad))
    return Meta(title, desc, tags)


def check_publish_at(value: str, now: datetime.datetime | None = None) -> str:
    """RFC 3339 with a zone, at least MIN_LEAD ahead; returned in UTC with Z (what the API shows back)"""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    try: t = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as e: raise YtError(f"publishAt {value!r}: not an ISO 8601 time ({e})") from None
    if t.tzinfo is None: raise YtError(f"publishAt {value!r}: no time zone (write ...Z or +01:00)")
    if t < now + MIN_LEAD: raise YtError(f"publishAt {value} is in the past or within {int(MIN_LEAD.total_seconds() // 60)} min: YouTube would publish at once")
    return t.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_thumb(path: Path) -> str:
    """the MIME type of a thumbnail that the API takes: jpeg or png by its first bytes, at most THUMB_MAX"""
    if not path.is_file(): raise YtError(f"thumbnail {path}: no such file")
    size = path.stat().st_size
    if size == 0 or size > THUMB_MAX: raise YtError(f"thumbnail {path.name}: {size} bytes (want 1..{THUMB_MAX})")
    head = path.open("rb").read(8)
    for magic, mime in THUMB_MAGIC.items():
        if head.startswith(magic): return mime
    raise YtError(f"thumbnail {path.name}: not a jpeg or png")


class Plan(NamedTuple):
    channel: str
    file: Path
    size: int
    body: dict
    thumb: Path | None
    playlist: str | None
    short: bool
    quota: dict
    code: str


def build_plan(chan: dict, video: Path, meta: Meta, *, privacy: str = "private", publish_at: str | None = None,
               thumb: Path | None = None, playlist: str | None = None, short: bool = False, synthetic: bool | None = None,
               made_for_kids: bool | None = None, now: datetime.datetime | None = None) -> Plan:
    """everything that would be sent, validated; no network. Privacy is private unless asked, publishAt forces private"""
    if privacy not in PRIVACY: raise YtError(f"privacy {privacy!r}: one of {', '.join(PRIVACY)}")
    if not video.is_file() or video.stat().st_size == 0: raise YtError(f"video {video}: missing or empty")
    status = {"privacyStatus": privacy,
              "selfDeclaredMadeForKids": chan.get("made_for_kids", False) if made_for_kids is None else made_for_kids,
              "containsSyntheticMedia": chan.get("contains_synthetic_media", False) if synthetic is None else synthetic}
    if publish_at:
        if privacy == "public": raise YtError("publishAt needs a private video: drop --privacy public")
        status["privacyStatus"], status["publishAt"] = "private", check_publish_at(publish_at, now)
    mime = check_thumb(thumb) if thumb else None
    pl = chan.get("playlists", {}).get(playlist, playlist) if playlist else None
    lang = chan.get("language", "pl")
    body = {"snippet": {"title": meta.title, "description": meta.description, "tags": meta.tags,
                        "categoryId": chan.get("category_id", "28"), "defaultLanguage": lang, "defaultAudioLanguage": lang},
            "status": status}
    quota = {"videos.insert": QUOTA["videos.insert"]}
    if thumb: quota["thumbnails.set"] = QUOTA["thumbnails.set"]
    if pl: quota["playlistItems.insert"] = QUOTA["playlistItems.insert"]
    size = video.stat().st_size
    code = hashlib.sha256(json.dumps([chan["id"], video.name, size, body, str(thumb and thumb.stat().st_size), mime, pl, short],
                                     sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    return Plan(chan["id"], video, size, body, thumb, pl, short, quota, code)


def show(plan: Plan) -> str:
    sn, st = plan.body["snippet"], plan.body["status"]
    return "\n".join([
        f"DRY RUN: nothing was sent. channel {plan.channel}, file {plan.file.name} ({plan.size / 1e6:.1f} MB)",
        f"  title       {sn['title']}", f"  description {len(sn['description'].encode())} bytes, first line: {sn['description'].splitlines()[0][:100]!r}",
        f"  tags        {len(sn['tags'])} ({tags_length(sn['tags'])}/{TAGS_MAX} characters)",
        f"  privacy     {st['privacyStatus']}" + (f", publishAt {st['publishAt']}" if "publishAt" in st else ""),
        f"  kids/synth  selfDeclaredMadeForKids {st['selfDeclaredMadeForKids']}, containsSyntheticMedia {st['containsSyntheticMedia']}",
        f"  thumbnail   {plan.thumb.name if plan.thumb else '-'}   playlist {plan.playlist or '-'}   {'short' if plan.short else 'long'}",
        f"  quota       {sum(plan.quota.values())} units ({', '.join(f'{k} {v}' for k, v in plan.quota.items())}; default 10,000 a day plus 100 uploads a day)",
        f"  approval code {plan.code}   -> add: --send --approve {plan.code}"])


# ---------- the API ----------

class Client:
    """one authorised channel: access token from the refresh token, retries on 5xx, errors named with film + channel + call"""

    def __init__(self, chan: dict, env: dict, http: Http = urllib_http, sleep: Callable[[float], None] = time.sleep, film: str = "-"):
        self.chan, self.env, self.http, self.sleep, self.film = chan, env, http, sleep, film
        self.access: str | None = None

    def fail(self, call: str, r: Resp) -> YtError:
        detail = r.body[:300].decode("utf-8", "replace")
        msg = f"film {self.film}, channel {self.chan['id']}, {call}: HTTP {r.status} {detail}"
        log.error(msg)
        return YtError(msg)

    def call(self, name: str, method: str, url: str, headers: dict | None = None, body: bytes | None = None, ok=(200, 201)) -> Resp:
        for attempt in range(RETRIES):
            r = self.http(method, url, {**(headers or {}), **({"Authorization": f"Bearer {self.access}"} if self.access else {})}, body)
            if r.status in ok: return r
            if (r.status == 0 or r.status >= 500) and attempt < RETRIES - 1:
                log.warning("film %s, channel %s, %s: HTTP %s, retry %d in %.0f s", self.film, self.chan["id"], name, r.status, attempt + 1, BACKOFF_S * 2 ** attempt)
                self.sleep(BACKOFF_S * 2 ** attempt)
                continue
            raise self.fail(name, r)
        raise YtError("unreachable")

    def authorise(self) -> None:
        c = self.chan
        tok = self.env.get(c["refresh_token_env"]) or read_token(c["id"])
        cid, sec = self.env.get(c["client_id_env"]), self.env.get(c["client_secret_env"])
        if not (tok and cid and sec):
            raise YtError(f"channel {c['id']}: missing {c['client_id_env']} / {c['client_secret_env']} (vault bridge) or the refresh token "
                          f"(run `yt_publish.py auth {c['id']}`)")
        data = urllib.parse.urlencode({"client_id": cid, "client_secret": sec, "refresh_token": tok, "grant_type": "refresh_token"}).encode()
        r = self.call("oauth2.token", "POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, data)
        self.access = r.json()["access_token"]

    def whoami(self) -> dict:
        r = self.call("channels.list", "GET", f"{API}/channels?part=snippet&mine=true")
        items = r.json().get("items", [])
        if not items: raise YtError(f"channel {self.chan['id']}: this Google account has no YouTube channel")
        return {"id": items[0]["id"], "handle": (items[0]["snippet"].get("customUrl") or "").lstrip("@").lower(), "title": items[0]["snippet"]["title"]}

    def verify(self) -> dict:
        me = self.whoami()
        verify_channel(self.chan, me)
        return me

    def upload(self, plan: Plan) -> str:
        """resumable upload (videos.insert, uploadType=resumable): session URL, then 8 MiB chunks; after an error the offset is asked for"""
        init = self.call("videos.insert (start)", "POST", f"{UPLOAD}?uploadType=resumable&part=snippet,status",
                         {"Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(plan.size), "X-Upload-Content-Type": "video/*"},
                         json.dumps(plan.body).encode())
        session = init.headers.get("location")
        if not session: raise YtError(f"film {self.film}, channel {self.chan['id']}, videos.insert (start): no Location header")
        offset = 0
        with plan.file.open("rb") as f:
            while True:
                f.seek(offset)
                chunk = f.read(CHUNK)
                end = offset + len(chunk) - 1
                r = self.call("videos.insert (chunk)", "PUT", session, {"Content-Length": str(len(chunk)), "Content-Range": f"bytes {offset}-{end}/{plan.size}"}, chunk, ok=(200, 201, 308))
                if r.status in (200, 201): return r.json()["id"]
                rng = r.headers.get("range", "")  # "bytes=0-N" = what the server has
                offset = int(rng.rsplit("-", 1)[1]) + 1 if "-" in rng else offset + len(chunk)
                log.info("film %s: upload %d%%", self.film, 100 * offset // plan.size)

    def thumbnail(self, vid: str, path: Path) -> None:
        mime = check_thumb(path)
        self.call("thumbnails.set", "POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media",
                  {"Content-Type": mime}, path.read_bytes())

    def processed(self, vid: str, tries: int = 60) -> None:
        """Shorts: thumbnails.set only after processingDetails.processingStatus is succeeded (docs: else the thumbnail may not apply)"""
        for _ in range(tries):
            items = self.call("videos.list", "GET", f"{API}/videos?part=processingDetails&id={vid}").json().get("items", [])
            if items and items[0].get("processingDetails", {}).get("processingStatus") == "succeeded": return
            self.sleep(10)
        raise YtError(f"film {self.film}, channel {self.chan['id']}, videos.list: {vid} not processed after {tries} checks; run `finish` later")

    def playlist(self, vid: str, playlist_id: str) -> None:
        body = {"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}}
        self.call("playlistItems.insert", "POST", f"{API}/playlistItems?part=snippet", {"Content-Type": "application/json"}, json.dumps(body).encode())


def verify_channel(chan: dict, me: dict) -> None:
    """refuse a token that belongs to another channel than the profile's"""
    want_h, want_id = chan["expected_handle"].lstrip("@").lower(), chan.get("expected_channel_id")
    if me["handle"] != want_h or (want_id and me["id"] != want_id):
        raise YtError(f"channel {chan['id']}: the token is for @{me['handle']} ({me['id']}), the profile expects @{want_h}"
                      + (f" ({want_id})" if want_id else "") + "; nothing was sent")


def read_token(channel: str) -> str | None:
    p = TOKEN_DIR / f"{channel}.token.json"
    if not p.is_file(): return None
    if p.stat().st_mode & 0o077: raise YtError(f"{p}: readable by others, chmod 600 it")
    return json.loads(p.read_text()).get("refresh_token")


def save_token(channel: str, refresh_token: str) -> Path:
    TOKEN_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    p = TOKEN_DIR / f"{channel}.token.json"
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f: f.write(json.dumps({"refresh_token": refresh_token, "saved": datetime.datetime.now(datetime.timezone.utc).isoformat()}))
    os.chmod(p, 0o600)
    return p


# ---------- one-time consent (Desktop client + PKCE + loopback), run by the channel owner ----------

def pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    return verifier, base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def auth_url(client_id: str, redirect: str, challenge: str, state: str) -> str:
    q = {"client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": " ".join(SCOPES), "code_challenge": challenge,
         "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent", "state": state}
    return f"{AUTH_URL}?{urllib.parse.urlencode(q)}"


def auth(chan: dict, env: dict, http: Http = urllib_http) -> Path:
    cid, sec = env.get(chan["client_id_env"]), env.get(chan["client_secret_env"])
    if not (cid and sec): raise YtError(f"missing {chan['client_id_env']} / {chan['client_secret_env']}: run through the vault bridge (docs/youtube-upload.md)")
    got: dict = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            got.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write(b"Done, you can close this tab.")
        def log_message(self, format, *args): pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    redirect = f"http://127.0.0.1:{srv.server_port}"
    verifier, challenge = pkce()
    state = secrets.token_urlsafe(16)
    print(f"Open this URL, choose the Google account that OWNS @{chan['expected_handle']}, Allow:\n{auth_url(cid, redirect, challenge, state)}", flush=True)
    srv.handle_request()
    if got.get("state", [""])[0] != state or "code" not in got: raise YtError(f"consent not completed: {got.get('error', ['no code or wrong state'])[0]}")
    data = urllib.parse.urlencode({"client_id": cid, "client_secret": sec, "code": got["code"][0], "code_verifier": verifier,
                                   "grant_type": "authorization_code", "redirect_uri": redirect}).encode()
    cl = Client(chan, env, http)
    tok = cl.call("oauth2.token (code)", "POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, data).json()
    if "refresh_token" not in tok: raise YtError("Google returned no refresh token (revoke the app in the account's security page and retry)")
    cl.access = tok["access_token"]
    me = cl.verify()  # a token for the wrong channel is dropped here, before it is saved
    print(f"channel: {me['title']} @{me['handle']} {me['id']}; put this id in style/youtube_channels.json as expected_channel_id")
    return save_token(chan["id"], tok["refresh_token"])


# ---------- the commands ----------

def seen_codes(path: Path | None = None) -> set[str]:
    path = path or SEEN
    if not path.is_file(): return set()
    return {json.loads(ln)["code"] for ln in path.read_text().splitlines() if ln.strip()}


def note_sent(plan: Plan, vid: str, path: Path | None = None) -> None:
    path = path or SEEN
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f: f.write(json.dumps({"code": plan.code, "channel": plan.channel, "video": vid, "at": datetime.datetime.now(datetime.timezone.utc).isoformat()}) + "\n")


def run_upload(a: argparse.Namespace, env: dict, http: Http = urllib_http, sleep: Callable[[float], None] = time.sleep) -> int:
    chan = profile(a.channel)
    meta = read_meta(Path(a.md).read_text(), a.variant)
    plan = build_plan(chan, Path(a.file), meta, privacy=a.privacy, publish_at=a.publish_at, thumb=Path(a.thumb) if a.thumb else None,
                      playlist=a.playlist, short=a.short, synthetic=a.synthetic or None, made_for_kids=a.made_for_kids or None)
    if not a.send:
        print(show(plan))
        return 0
    if a.approve != plan.code: raise YtError(f"--approve {a.approve!r} != {plan.code}: the dry run shows the code of exactly this upload")
    if plan.code in seen_codes() and not a.again: raise YtError(f"this approval ({plan.code}) was already sent; --again to send it a second time")
    cl = Client(chan, env, http, sleep, film=Path(a.file).stem)
    cl.authorise()
    cl.verify()
    vid = cl.upload(plan)
    note_sent(plan, vid)  # recorded right after the id exists: a failing thumbnail must not cause a second upload
    print(f"OK uploaded https://youtu.be/{vid} privacy {plan.body['status']['privacyStatus']}", flush=True)
    return finish(cl, vid, plan.thumb, plan.playlist, plan.short)


def finish(cl: Client, vid: str, thumb: Path | None, playlist: str | None, short: bool) -> int:
    try:
        if thumb:
            if short: cl.processed(vid)
            cl.thumbnail(vid, thumb)
            print("OK thumbnail", flush=True)
        if playlist:
            cl.playlist(vid, playlist)
            print(f"OK playlist {playlist}", flush=True)
    except YtError as e:
        print(f"FAILED after upload: {e}\nthe video exists ({vid}); retry the rest with: yt_publish.py finish {cl.chan['id']} {vid} ...", file=sys.stderr)
        return 1
    return 0


def run_finish(a: argparse.Namespace, env: dict, http: Http = urllib_http, sleep: Callable[[float], None] = time.sleep) -> int:
    chan = profile(a.channel)
    pl = chan.get("playlists", {}).get(a.playlist, a.playlist) if a.playlist else None
    thumb = Path(a.thumb) if a.thumb else None
    if thumb: check_thumb(thumb)
    cl = Client(chan, env, http, sleep, film=a.video_id)
    cl.authorise()
    cl.verify()
    return finish(cl, a.video_id, thumb, pl, a.short)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("channels")
    sub.add_parser("auth").add_argument("channel")
    u = sub.add_parser("upload")
    u.add_argument("channel"); u.add_argument("file"); u.add_argument("--md", required=True); u.add_argument("--variant", default="A")
    u.add_argument("--thumb"); u.add_argument("--playlist"); u.add_argument("--publish-at"); u.add_argument("--privacy", default="private", choices=PRIVACY)
    u.add_argument("--short", action="store_true"); u.add_argument("--synthetic", action="store_true"); u.add_argument("--made-for-kids", action="store_true")
    u.add_argument("--send", action="store_true"); u.add_argument("--approve"); u.add_argument("--again", action="store_true")
    f = sub.add_parser("finish")
    f.add_argument("channel"); f.add_argument("video_id"); f.add_argument("--thumb"); f.add_argument("--playlist"); f.add_argument("--short", action="store_true")
    return ap


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    a = parser().parse_args(argv)
    try:
        if a.cmd == "channels":
            for c in profiles().values(): print(f"{c['id']:10} @{c['expected_handle']:14} {c['name']}  id {c.get('expected_channel_id') or '(set after auth)'}")
            return 0
        if a.cmd == "auth":
            print("SAVED", auth(profile(a.channel), dict(os.environ)))
            return 0
        return (run_upload if a.cmd == "upload" else run_finish)(a, dict(os.environ))
    except YtError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
