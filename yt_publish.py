#!/usr/bin/env python3
"""yt_publish.py: upload a film to a YouTube channel through the Data API v3 (ADR-0059), one profile per channel.

Profiles are data (style/youtube_channels.json is the example; yours: style/youtube_channels.local.json, not in git): the
handle the token must belong to, the NAMES of the secrets, defaults, the publishing hours. Title, description, tags, category, language and the pinned comment come from out/youtube/<long|short>.md
(`## Tytuły`, `## Opis`, `## Tagi`, `## Kategoria`, `## Język`, `## Przypięty komentarz`), the files the other checks
read (title_check.titles, desc_check.section); nothing is typed in again.

  python3 yt_publish.py channels
  python3 yt_publish.py slots  --channel mine                      what is scheduled and the next free times
  python3 yt_publish.py auth   --channel mine [--remote]           one-time consent; the refresh token is stored (SecretStore)
  python3 yt_publish.py upload --channel mine VIDEO.mp4 --md out/youtube/long.md [--variant A] [--thumb F.jpg]
                               [--playlist ID|name] [--publish-at 2026-12-01T17:00:00Z] [--privacy private|unlisted|public]
                               [--short] [--no-thumb REASON] [--news | --same-day REASON] [--synthetic] [--made-for-kids] [--send --approve CODE [--again]]
  python3 yt_publish.py finish --channel mine VIDEO_ID [--thumb F.jpg] [--playlist ID|name] [--short] [--send]

upload without --send is a DRY RUN: it checks every limit of the videos resource, prints what would be sent, every
problem found, the quota and a confirmation code; it touches neither the network nor the vault. --send needs that code:
exactly what the dry run showed (the film itself, title, description, tags, privacy, time, thumbnail, playlist)
goes out, once (a second run needs --again). The code confirms that the command is the one that was shown; it is not a
human approval: the OK for a film is the channel owner's, given before --send. Privacy defaults to private; --publish-at
forces private (the API accepts publishAt only on a private video). The API cannot pin a comment: the text of
`## Przypięty komentarz` is printed for pasting in Studio. Secrets come from the environment, else from files only you can
read (~/.config/vp-youtube, mode 600), or from an Infisical vault when VP_INFISICAL_DIR names its bridge. See docs/youtube-upload.md. Exit 0 = ok / clean dry
run, 1 = refused, a problem found or failed, 3 = the film is on the channel, but not with the privacy or the hour asked for.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import datetime
import fcntl
import hashlib
import http.client
import importlib
import json
import logging
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import NamedTuple, Protocol

import desc_check
import title_check
import yt_slots

ROOT = Path(__file__).resolve().parent
EXAMPLE, LOCAL = ROOT / "style" / "youtube_channels.json", ROOT / "style" / "youtube_channels.local.json"
PROFILES = LOCAL if LOCAL.is_file() else EXAMPLE
SEEN = Path(os.environ.get("VP_YT_SEEN") or "~/.local/state/vp-youtube/sent.jsonl").expanduser()
VAULT_DIR = os.environ.get("VP_INFISICAL_DIR", "")  # the folder of infisical_bridge.py; empty = no vault, FileStore
STORE_DIR = Path(os.environ.get("VP_YT_SECRETS") or "~/.config/vp-youtube").expanduser()
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
AUTH_URL, TOKEN_URL = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
REMOTE_PORT = 8771  # --remote: nothing listens on it; the browser's address bar after the consent is what is pasted back
# developers.google.com/youtube/v3/determine_quota_cost (read 2026-11-29): videos.insert 1 in its own bucket of 100 a day,
# everything else 10,000 a day: thumbnails.set 50, playlistItems.insert 50, videos.list 1, channels.list 1
QUOTA = {"videos.insert": 1, "thumbnails.set": 50, "playlistItems.insert": 50, "playlistItems.list": 1, "videos.list": 1, "channels.list": 1}
# thumbnails.set: jpeg or png, 50 MB (developers.google.com/youtube/v3/docs/thumbnails/set, read 2026-11-29)
THUMB_MAX, THUMB_MAGIC = 50 * 1024 * 1024, {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}
TITLE_MAX, DESC_MAX_BYTES, TAGS_MAX = 100, 5000, 500  # videos resource: snippet.title, snippet.description, snippet.tags[]
SHORT_MAX_S = 180  # YouTube counts a vertical video up to 3 minutes as a Short
CHUNK = 8 * 1024 * 1024  # a multiple of 256 KiB, as the resumable protocol asks
MIN_LEAD = datetime.timedelta(minutes=5)  # a publishAt closer than this is a typo: a past time publishes at once
RETRIES, BACKOFF_S = 4, 2.0
PATIENT, BACKOFF_MAX_S = 14, 60.0  # inside an upload: about ten minutes without progress before several GB are given up
AUTH_WAIT_S = 600
PROCESSING_TRIES = 60
NOT_AS_ASKED = 3  # exit code: a script must not take such a film for scheduled
PRIVACY = ("private", "unlisted", "public")
PLACEHOLDER = re.compile(r"\{\{[A-Z_]+\}\}|\[LINK:[^\]]*\]")  # {{LONG_URL}} (desc_check --fill-long) and [LINK: ...] gaps
LANGUAGE = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*")
PLAYLIST_ID = re.compile(r"(PL|UU|FL|LL|OLAK5uy_)[A-Za-z0-9_-]{10,62}")
REQUIRED = ("id", "name", "expected_handle", "client_secret_json_env", "refresh_token_env", "language")
DECLARED = ("made_for_kids", "contains_synthetic_media")  # what you declare to YouTube about your films: said in the profile, never assumed
log = logging.getLogger("yt_publish")


class YtError(Exception):
    """a refusal or a failed call; the message carries the film, the channel and the call"""


class Resp(NamedTuple):
    status: int
    headers: dict
    body: bytes

    def json(self) -> dict:
        try:
            return json.loads(self.body or b"{}")
        except ValueError as e:
            raise YtError(f"HTTP {self.status}: the answer is not JSON ({e}), {len(self.body)} bytes") from None  # never the body: it may hold a token


Http = Callable[[str, str, dict, bytes | None], Resp]  # (method, url, headers, body) -> Resp; replaced by a fake in the tests


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """these calls expect none, and following one would carry the access token to whatever host it names"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def urllib_http(method: str, url: str, headers: dict, body: bytes | None) -> Resp:
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "video-pipeline", **headers}, method=method)
    try:
        with OPENER.open(req, timeout=120) as r:
            return Resp(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        return Resp(e.code, {k.lower(): v for k, v in e.headers.items()}, e.read())
    except (OSError, http.client.HTTPException) as e:  # URLError, timeouts, resets, a body cut short: no answer, retried like a 5xx
        return Resp(0, {}, str(e).encode())


# ---------- profiles and the vault ----------

def profiles(path: Path = PROFILES) -> dict[str, dict]:
    out: dict[str, dict] = {}
    try: listed = json.loads(path.read_text())["channels"]
    except (ValueError, LookupError, TypeError) as e: raise YtError(f"{path}: not a list of channels ({e!r}); the example is {EXAMPLE.name}") from None
    if not isinstance(listed, list) or not all(isinstance(c, dict) for c in listed): raise YtError(f"{path}: \"channels\" is a list of objects; the example is {EXAMPLE.name}")
    for c in listed:
        missing = [k for k in REQUIRED if not c.get(k)]
        if missing: raise YtError(f"{path.name}: profile {c.get('id', '?')!r} lacks {', '.join(missing)}")
        if wrong := [k for k in DECLARED if type(c.get(k)) is not bool]: raise YtError(f"{path.name}: profile {c['id']!r}: {', '.join(wrong)} has to be true or false")
        if c["id"] in out: raise YtError(f"{path.name}: profile id {c['id']!r} twice")
        out[c["id"]] = c
    return out


def profile(channel: str, path: Path = PROFILES) -> dict:
    p = profiles(path)
    if channel not in p: raise YtError(f"unknown channel {channel!r}; profiles: {', '.join(sorted(p)) or 'none'} ({path.name})")
    return p[channel]


class Vault(Protocol):
    def get(self, name: str) -> str | None: ...
    def put(self, name: str, value: str) -> None: ...


class FileStore:
    """one file per secret in a folder only the owner can open; the default, needs nothing installed"""

    def __init__(self, folder: Path | None = None):
        self.folder = folder or STORE_DIR

    def private(self, path: Path, mode: str) -> None:
        st = path.stat()
        if st.st_uid != os.getuid() or st.st_mode & 0o077: raise YtError(f"{path} is open to other users: chmod {mode} {path} (and it has to be yours)")

    def get(self, name: str) -> str | None:
        path = self.folder / name
        if not path.is_file(): return None
        self.private(self.folder, "700")
        self.private(path, "600")
        return path.read_text().strip()

    def put(self, name: str, value: str) -> None:
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.private(self.folder, "700")
        part = self.folder / f".{name}.part"
        part.unlink(missing_ok=True)
        with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: f.write(value)
        part.replace(self.folder / name)


class BridgeVault:
    """An Infisical vault through the infisical_bridge.py in VP_INFISICAL_DIR; the value never reaches a log or the screen.
    That module is ours and not in this repository. Another one needs: DEFAULT_PROJECT, ua_login() -> token, find_workspace(token, name) ->
    {"id"}, get_secret(token, id, env, name) -> str, _req(method, path, token=, body=); failures as SystemExit, a missing secret with
    " 404:" in its text."""

    def __init__(self, env: str = "dev"):
        self.env = env

    def _ids(self):
        sys.path.insert(0, str(Path(VAULT_DIR).expanduser()))
        try:
            b = importlib.import_module("infisical_bridge")  # lives outside the repo, in the vault folder
        except ImportError as e:
            raise YtError(f"vault bridge not found in {VAULT_DIR} (VP_INFISICAL_DIR): {e}") from None
        try:
            tok = b.ua_login()
            return b, tok, b.find_workspace(tok, os.environ.get("INFISICAL_PROJECT", b.DEFAULT_PROJECT))["id"]
        except SystemExit as e:
            raise YtError(f"vault: no way in: {str(e)[:200]}") from None

    def get(self, name: str) -> str | None:
        b, tok, wid = self._ids()
        try:
            return b.get_secret(tok, wid, self.env, name)
        except SystemExit as e:
            if "BRAK SEKRETU" in str(e) or " 404:" in str(e): return None
            raise YtError(f"vault read of {name} failed: {str(e)[:200]}") from None

    def put(self, name: str, value: str) -> None:
        b, tok, wid = self._ids()
        path = f"/api/v3/secrets/raw/{urllib.parse.quote(name)}"
        body = {"workspaceId": wid, "environment": self.env, "secretPath": "/", "secretValue": value, "type": "shared"}
        try:
            try:
                b._req("POST", path, token=tok, body=body)
            except SystemExit as e:
                if " 400:" not in str(e) and " 409:" not in str(e): raise
                b._req("PATCH", path, token=tok, body=body)  # it exists: update
        except SystemExit as e:
            raise YtError(f"vault write of {name} failed: {str(e).partition(':')[0][:80]}") from None  # not the whole answer: it may repeat what was sent


def secret_store() -> Vault:
    return BridgeVault() if VAULT_DIR else FileStore()


def with_stored(chan: dict, env: dict, store: Vault) -> dict:
    """the environment, plus this channel's secrets from the store when the environment does not have them"""
    names = [n for n in (chan["client_secret_json_env"], chan["refresh_token_env"]) if not env.get(n)]
    return {**env, **{n: v for n in names if (v := store.get(n))}}


class ClientSecret(NamedTuple):
    client_id: str
    client_secret: str


def parse_client_secret(text: str) -> ClientSecret:
    """the client_secret_*.json of a Desktop client: {"installed": {"client_id", "client_secret", ...}}"""
    try:
        d = json.loads(text)
        inner = d.get("installed") or d.get("web") or d
        return ClientSecret(inner["client_id"], inner["client_secret"])
    except (ValueError, KeyError, AttributeError, TypeError):
        raise YtError("client secret: not the JSON of an OAuth client (Desktop app) with client_id and client_secret") from None


def client_secret_of(chan: dict, env: dict) -> ClientSecret:
    raw = env.get(chan["client_secret_json_env"])
    if not raw: raise YtError(f"channel {chan['id']}: {chan['client_secret_json_env']} is not in the environment and not stored (docs/youtube-upload.md, step 2)")
    return parse_client_secret(raw)


# ---------- metadata and limits ----------

def tags_length(tags: list[str]) -> int:
    """the API's count of snippet.tags[]: commas between items count, a tag with a space counts as if in quotes"""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(len(tags) - 1, 0)


class Meta(NamedTuple):
    title: str
    description: str
    tags: list[str]
    category: str | None
    language: str | None
    pinned: str
    problems: list[str]


def first_line(md: str, name: str) -> str | None:
    lines = (desc_check.section(md, name) or "").strip().splitlines()
    return lines[0].strip() if lines else None


def read_meta(md: str, variant: str = "A") -> Meta:
    """one `## Tytuły` variant, `## Opis`, `## Tagi` (+ optional `## Kategoria`, `## Język`, `## Przypięty komentarz`) of an
    out/youtube md; every limit of the videos resource is checked and ALL problems are listed (Meta.problems), not only the first"""
    rows = {r["variant"]: r["title"] for r in title_check.titles(md)}
    bad = []
    if variant not in rows: bad.append(f"no title variant {variant!r} in `## Tytuły` (have: {', '.join(rows) or 'none'})")
    title, desc = rows.get(variant, "").strip(), (desc_check.section(md, "Opis") or "").strip()
    pinned = (desc_check.section(md, "Przypięty komentarz") or "").strip()
    tags = [t.strip().lstrip("#") for t in re.split(r"[,\n]", desc_check.section(md, "Tagi") or "") if t.strip()]
    if not title and variant in rows: bad.append("empty title")
    if len(title) > TITLE_MAX: bad.append(f"title {len(title)} characters (max {TITLE_MAX})")
    if not desc: bad.append("no `## Opis`")
    if len(desc.encode()) > DESC_MAX_BYTES: bad.append(f"description {len(desc.encode())} bytes (max {DESC_MAX_BYTES})")
    if re.search(r"[<>]", title + desc): bad.append("title or description holds < or > (the API refuses them)")
    left = sorted(set(PLACEHOLDER.findall(title + "\n" + desc + "\n" + pinned)))
    if left: bad.append(f"placeholders left: {', '.join(left)} (desc_check.py --fill-long for {{{{LONG_URL}}}}; fill [LINK: ...] by hand)")
    if tags_length(tags) > TAGS_MAX: bad.append(f"tags {tags_length(tags)} characters (max {TAGS_MAX})")
    category, language = first_line(md, "Kategoria"), first_line(md, "Język")
    if category and not category.isdigit(): bad.append(f"`## Kategoria` {category!r}: YouTube wants the number of the category (27 Education, 28 Science & Technology)")
    if language and not LANGUAGE.fullmatch(language): bad.append(f"`## Język` {language!r}: YouTube wants a code (en, pl, pt-BR)")
    return Meta(title, desc, tags, category, language, pinned, bad)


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
    with path.open("rb") as f: head = f.read(8)
    for magic, mime in THUMB_MAGIC.items():
        if head.startswith(magic): return mime
    raise YtError(f"thumbnail {path.name}: not a jpeg or png")


def resolve_playlist(chan: dict, value: str | None) -> str | None:
    """a name from the profile, or a playlist id; anything else is a typo, refused before the upload"""
    if not value: return None
    pl = chan.get("playlists", {}).get(value, value)
    if not PLAYLIST_ID.fullmatch(pl): raise YtError(f"playlist {value!r}: not a name of the profile ({', '.join(chan.get('playlists', {})) or 'none yet'}) and not a playlist id")
    return pl


def fingerprint(path: Path) -> str:
    """of the whole file: a few seconds for several GB, and any other film gets another code"""
    with path.open("rb") as f: return f"{path.stat().st_size}:{hashlib.file_digest(f, 'sha256').hexdigest()[:16]}"


def probe(path: Path) -> tuple[int, int, float] | None:
    """(width, height, seconds) of the picture; None = ffprobe cannot read it"""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation:format=duration", "-of", "json", str(path)],
                             capture_output=True, text=True, check=True, timeout=60).stdout
        d = json.loads(out)
        film = d["streams"][0]
        width, height = int(film["width"]), int(film["height"])
        if any(round(float(x.get("rotation", 0))) % 180 for x in film.get("side_data_list", [])): width, height = height, width  # a phone's film, stored lying down
        return width, height, float(d["format"]["duration"])
    except (OSError, subprocess.SubprocessError, ValueError, LookupError) as e:
        log.warning("ffprobe %s: %s", path, e)
        return None


def cover_problems(video: Path, short: bool, thumb: Path | None, no_thumb: str | None) -> list[str]:
    """a Short without its own cover shows a random frame on the shelf, and nothing on YouTube's side says so"""
    size = probe(video)
    if size is None: return [f"{video.name}: ffprobe cannot read the picture"]
    width, height, seconds = size
    bad = []
    if height > width and seconds <= SHORT_MAX_S and not short: bad.append(f"{width}x{height}, {seconds:.0f} s is a Short: add --short")
    if (short or bad) and not thumb and not no_thumb: bad.append("a Short without --thumb: the shelf would show a random frame; on purpose: --no-thumb REASON")
    return bad


def identity(st: os.stat_result) -> tuple[int, ...]:
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


class Plan(NamedTuple):
    channel: str
    handle: str
    file: Path
    size: int
    film: str                    # fingerprint
    seen: tuple[int, ...]        # the file as it was when it was read for the fingerprint: another one is not sent
    thumb_bytes: bytes | None
    body: dict
    thumb: Path | None
    playlist: str | None
    short: bool
    quota: dict
    code: str
    pinned: str
    problems: list[str]


def build_plan(chan: dict, video: Path, meta: Meta, *, privacy: str = "private", publish_at: str | None = None,
               thumb: Path | None = None, playlist: str | None = None, short: bool = False, synthetic: bool | None = None,
               made_for_kids: bool | None = None, by_the_rule: bool = False, now: datetime.datetime | None = None) -> Plan:
    """everything that would be sent, validated; no network. Privacy is private unless asked, publishAt forces private"""
    if by_the_rule and not publish_at: raise YtError("--news and --same-day are about the hour: they need --publish-at (`slots` shows the free ones)")
    if privacy not in PRIVACY: raise YtError(f"privacy {privacy!r}: one of {', '.join(PRIVACY)}")
    if not video.is_file() or video.stat().st_size == 0: raise YtError(f"video {video}: missing or empty")
    status = {"privacyStatus": privacy,
              "selfDeclaredMadeForKids": chan["made_for_kids"] if made_for_kids is None else made_for_kids,
              "containsSyntheticMedia": chan["contains_synthetic_media"] if synthetic is None else synthetic}
    if publish_at:
        if privacy == "public": raise YtError("publishAt needs a private video: drop --privacy public")
        status["privacyStatus"], status["publishAt"] = "private", check_publish_at(publish_at, now)
    mime = check_thumb(thumb) if thumb else None
    pl = resolve_playlist(chan, playlist)
    lang = meta.language or chan["language"]
    body = {"snippet": {"title": meta.title, "description": meta.description, "tags": meta.tags,
                        "categoryId": meta.category or chan.get("category_id", "28"), "defaultLanguage": lang, "defaultAudioLanguage": lang},
            "status": status}
    quota = {"videos.insert": QUOTA["videos.insert"], "channels.list": QUOTA["channels.list"]}
    if thumb: quota["thumbnails.set"] = QUOTA["thumbnails.set"]
    if pl: quota |= {k: QUOTA[k] for k in ("playlistItems.list", "playlistItems.insert")}
    if short and thumb: quota["videos.list"] = QUOTA["videos.list"] * PROCESSING_TRIES  # worst case of the wait for processing (Client.processed)
    thumb_bytes = thumb.read_bytes() if thumb else None
    thumb_id = hashlib.sha256(thumb_bytes).hexdigest()[:16] if thumb_bytes else None
    seen = identity(video.stat())
    film = fingerprint(video)
    code = hashlib.sha256(json.dumps([chan["id"], chan["expected_handle"], chan.get("expected_channel_id"), film, body, thumb_id, mime, pl, short], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    return Plan(chan["id"], chan["expected_handle"], video, seen[2], film, seen, thumb_bytes, body, thumb, pl, short, quota, code, meta.pinned, list(meta.problems))


def show(plan: Plan) -> str:
    sn, st = plan.body["snippet"], plan.body["status"]
    lines = [
        f"DRY RUN: nothing was sent. channel {plan.channel} (@{plan.handle}), file {plan.file.name} ({plan.size / 1e6:.1f} MB)",
        f"  title       {sn['title']}  ({len(sn['title'])}/{TITLE_MAX} characters)",
        f"  description {len(sn['description'].encode())}/{DESC_MAX_BYTES} bytes:",
        *(f"    | {ln}" for ln in sn["description"].splitlines()),
        f"  tags        {len(sn['tags'])} ({tags_length(sn['tags'])}/{TAGS_MAX} characters): {', '.join(sn['tags'])}",
        f"  privacy     {st['privacyStatus']}" + (f", publishAt {st['publishAt']}" if "publishAt" in st else ""),
        f"  kids/synth  selfDeclaredMadeForKids {st['selfDeclaredMadeForKids']}, containsSyntheticMedia {st['containsSyntheticMedia']}",
        f"  category    {sn['categoryId']}, language {sn['defaultLanguage']}",
        f"  thumbnail   {plan.thumb.name if plan.thumb else '-'}   playlist {plan.playlist or '-'}   {'short' if plan.short else 'long'}",
        f"  quota       {sum(plan.quota.values())} units at most ({', '.join(f'{k} {v}' for k, v in plan.quota.items())}); default 10,000 a day plus 100 uploads a day"]
    if plan.pinned: lines += ["  pinned comment (the API cannot pin: paste it in Studio after the upload):", *(f"    | {ln}" for ln in plan.pinned.splitlines())]
    else: lines.append("  pinned comment -")
    if plan.problems: lines += [f"PROBLEMS ({len(plan.problems)}): --send is refused until they are fixed", *(f"  - {p}" for p in plan.problems)]
    else: lines.append(f"  confirmation code {plan.code}   -> after the OK for this film: --send --approve {plan.code}")
    return "\n".join(lines)


# ---------- the API ----------

class Client:
    """one authorised channel: access token from the refresh token, retries on 5xx/429, one refresh on 401, errors named with film + channel + call"""

    def __init__(self, chan: dict, env: dict, http: Http = urllib_http, sleep: Callable[[float], None] = time.sleep, film: str = "-"):
        self.chan, self.env, self.http, self.sleep, self.film = chan, env, http, sleep, film
        self.access: str | None = None

    def fail(self, call: str, r: Resp) -> YtError:
        detail = r.body[:300].decode("utf-8", "replace")
        msg = f"film {self.film}, channel {self.chan['id']}, {call}: HTTP {r.status} {detail}"
        if "invalid_grant" in detail:
            msg += f" | the refresh token is revoked or expired (a consent screen in Testing expires it after 7 days): run `yt_publish.py auth --channel {self.chan['id']}`"
        log.error(msg)
        return YtError(msg)

    def bearer(self) -> dict:
        return {"Authorization": f"Bearer {self.access}"} if self.access else {}

    def call(self, name: str, method: str, url: str, headers: dict | None = None, body: bytes | None = None, ok=(200, 201), tries: int = RETRIES) -> Resp:
        """tries = 1 for a call that must not be repeated blindly: after a lost answer nobody knows whether it was carried out"""
        refreshed, attempt = False, 0
        while True:
            r = self.http(method, url, {**(headers or {}), **self.bearer()}, body)
            if r.status in ok: return r
            if r.status == 401 and self.access and not refreshed:  # the access token lives about an hour: a long upload outlives it
                refreshed = True
                log.warning("film %s, channel %s, %s: HTTP 401, refreshing the access token", self.film, self.chan["id"], name)
                self.authorise()
                continue
            if (r.status in (0, 429) or r.status >= 500) and attempt < tries - 1:
                pause = min(BACKOFF_S * 2 ** attempt, BACKOFF_MAX_S)
                log.warning("film %s, channel %s, %s: HTTP %s, retry %d in %.0f s", self.film, self.chan["id"], name, r.status, attempt + 1, pause)
                self.sleep(pause)
                attempt += 1
                continue
            raise self.fail(name, r)

    def authorise(self) -> None:
        c = self.chan
        tok = self.env.get(c["refresh_token_env"])
        if not tok: raise YtError(f"channel {c['id']}: {c['refresh_token_env']} is not in the environment and not stored: run `yt_publish.py auth --channel {c['id']}`")
        cs = client_secret_of(c, self.env)
        data = urllib.parse.urlencode({"client_id": cs.client_id, "client_secret": cs.client_secret, "refresh_token": tok, "grant_type": "refresh_token"}).encode()
        self.access = None  # the token request carries no bearer
        self.access = self.call("oauth2.token", "POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, data).json()["access_token"]

    def whoami(self) -> dict:
        items = self.call("channels.list", "GET", f"{API}/channels?part=snippet&mine=true").json().get("items", [])
        if not items: raise YtError(f"channel {self.chan['id']}: this Google account has no YouTube channel")
        return {"id": items[0]["id"], "handle": (items[0]["snippet"].get("customUrl") or "").lstrip("@").lower(), "title": items[0]["snippet"]["title"]}

    def scheduled(self, since: datetime.datetime | None = None) -> list[tuple[str, str]]:
        """(time, title) of every film of the channel that still waits for its hour, and of those that went public after `since`"""
        ch = self.call("channels.list", "GET", f"{API}/channels?part=contentDetails&mine=true").json().get("items", [])
        if not ch: raise YtError(f"channel {self.chan['id']}: this Google account has no YouTube channel")
        uploads, out, page = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"], [], ""
        while True:
            r = self.call("playlistItems.list", "GET", f"{API}/playlistItems?part=contentDetails&maxResults=50&playlistId={uploads}" + (f"&pageToken={page}" if page else ""), ok=(200, 404))
            if r.status == 404 and b"playlistNotFound" in r.body: return []  # a channel without a single upload has no such list yet
            if r.status == 404: raise self.fail("playlistItems.list", r)
            r = r.json()
            ids = ",".join(i["contentDetails"]["videoId"] for i in r.get("items", []))
            films = self.call("videos.list", "GET", f"{API}/videos?part=status,snippet&id={ids}").json().get("items", []) if ids else []
            for f in films:
                at, status = f["status"].get("publishAt"), f["status"].get("privacyStatus")
                if not at and since and status == "public" and yt_time(f["snippet"].get("publishedAt") or "1970-01-01T00:00:00Z") >= since: at = f["snippet"]["publishedAt"]
                if at: out.append((at, f["snippet"]["title"]))
            page = r.get("nextPageToken", "")
            if not page: return sorted(out)

    def verify(self) -> dict:
        me = self.whoami()
        verify_channel(self.chan, me)
        return me

    def offset_on_server(self, session: str, size: int) -> tuple[int, Resp | None]:
        """resumable protocol: an empty PUT with `bytes */size` returns 308 + Range (what is stored; no Range = nothing) or 200/201 (finished)"""
        r = self.call("videos.insert (offset)", "PUT", session, {"Content-Length": "0", "Content-Range": f"bytes */{size}"}, b"", ok=(200, 201, 308), tries=PATIENT)
        if r.status in (200, 201): return size, r
        rng = r.headers.get("range", "")
        return (int(rng.rsplit("-", 1)[1]) + 1 if "-" in rng else 0), None

    def upload(self, plan: Plan) -> tuple[str, dict]:
        """resumable upload (videos.insert, uploadType=resumable): session URL, 8 MiB chunks; after a failed chunk, and after every 308,
        the server is asked what it holds (no blind resend); a server that does not advance for PATIENT rounds stops the upload"""
        init = self.call("videos.insert (start)", "POST", f"{UPLOAD}?uploadType=resumable&part=snippet,status",
                         {"Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": str(plan.size), "X-Upload-Content-Type": "video/*"},
                         json.dumps(plan.body).encode())
        session = init.headers.get("location")
        where = f"film {self.film}, channel {self.chan['id']}, videos.insert (chunk)"
        if not session: raise YtError(f"{where}: no Location header in the answer that starts the upload")
        offset, stalls = 0, 0
        with plan.file.open("rb") as f:
            while True:
                f.seek(offset)
                chunk = f.read(CHUNK)
                if identity(os.fstat(f.fileno())) != plan.seen: raise YtError(f"{where}: {plan.file} changed after the dry run; nothing more is sent")
                r = self.http("PUT", session, {"Content-Length": str(len(chunk)), "Content-Range": f"bytes {offset}-{offset + len(chunk) - 1}/{plan.size}", **self.bearer()}, chunk)
                if r.status in (200, 201): return self.finished(r)
                if r.status in (404, 410): raise YtError(f"{where}: the upload session expired (HTTP {r.status}); start the upload again")
                if r.status == 401: self.authorise()
                elif r.status not in (308, 0, 429) and r.status < 500: raise self.fail("videos.insert (chunk)", r)
                before = offset
                offset, done = self.offset_on_server(session, plan.size)  # the Range header is the truth, not what was sent
                if done: return self.finished(done)
                stalls = stalls + 1 if offset <= before else 0
                if stalls >= PATIENT: raise YtError(f"{where}: the server holds {offset} of {plan.size} bytes and does not advance (HTTP {r.status})")
                if stalls: self.sleep(min(BACKOFF_S * 2 ** (stalls - 1), BACKOFF_MAX_S))
                log.info("film %s: upload %d%%", self.film, 100 * offset // plan.size)

    def finished(self, r: Resp) -> tuple[str, dict]:
        body = r.json()
        if "id" not in body: raise YtError(f"film {self.film}, channel {self.chan['id']}, videos.insert (chunk): the upload finished but the answer has no video id; look in Studio before sending again")
        return body["id"], body

    def thumbnail(self, vid: str, path: Path, data: bytes | None = None) -> None:
        """data = the picture as the dry run saw it"""
        mime = check_thumb(path)
        self.call("thumbnails.set", "POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}&uploadType=media",
                  {"Content-Type": mime}, data or path.read_bytes())

    def processed(self, vid: str, tries: int = PROCESSING_TRIES) -> None:
        """Shorts: thumbnails.set only after processingDetails.processingStatus is succeeded (docs: else the thumbnail may not apply)"""
        for _ in range(tries):
            items = self.call("videos.list", "GET", f"{API}/videos?part=processingDetails&id={vid}").json().get("items", [])
            state = items[0].get("processingDetails", {}).get("processingStatus") if items else None
            if state == "succeeded": return
            if state in ("failed", "terminated"): raise YtError(f"film {self.film}, channel {self.chan['id']}: YouTube could not process {vid} ({state}); look in Studio, waiting does not help")
            self.sleep(10)
        raise YtError(f"film {self.film}, channel {self.chan['id']}, videos.list: {vid} not processed after {tries} checks; run `finish` later")

    def playlist(self, vid: str, playlist_id: str) -> None:
        """added once: looked up first, and not repeated after a lost answer (`finish` looks again)"""
        there = self.call("playlistItems.list", "GET", f"{API}/playlistItems?part=id&playlistId={playlist_id}&videoId={vid}").json().get("items")
        if there: return
        body = {"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}}
        self.call("playlistItems.insert", "POST", f"{API}/playlistItems?part=snippet", {"Content-Type": "application/json"}, json.dumps(body).encode(), tries=1)


def verify_channel(chan: dict, me: dict) -> None:
    """refuse a token that belongs to another channel than the profile's"""
    want_h, want_id = chan["expected_handle"].lstrip("@").lower(), chan.get("expected_channel_id")
    if me["handle"] != want_h or (want_id and me["id"] != want_id):
        raise YtError(f"channel {chan['id']}: the token is for @{me['handle']} ({me['id']}), the profile expects @{want_h}"
                      + (f" ({want_id})" if want_id else "") + "; nothing was sent")


# ---------- one-time consent: Desktop client, PKCE, loopback redirect (docs: OOB is gone); the refresh token goes to the store ----------

def pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    return verifier, base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def auth_url(client_id: str, redirect: str, challenge: str, state: str) -> str:
    q = {"client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": " ".join(SCOPES), "code_challenge": challenge,
         "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent", "state": state}
    return f"{AUTH_URL}?{urllib.parse.urlencode(q)}"


def no_code() -> str:
    raise YtError("no code in what was pasted: paste the whole address of the page the browser ended on")


def parse_consent_answer(text: str, state: str) -> str:
    """the authorisation code from what the owner pastes back: the whole address of the page the browser ended on
    (http://127.0.0.1:8771/?state=...&code=...), only its query, or only the code; a state that is not ours is refused"""
    text = text.strip()
    if not text: raise YtError("nothing pasted")
    q = urllib.parse.parse_qs(urllib.parse.urlparse(text).query if "://" in text else text.lstrip("?"))
    if "error" in q: raise YtError(f"consent refused: {q['error'][0]}")
    if "code" not in q: return text if re.fullmatch(r"[A-Za-z0-9._/~+-]{10,}", text) else no_code()
    if q.get("state", [state])[0] != state: raise YtError("the pasted address is from another consent request (state differs): start `auth` again and use the new link")
    return q["code"][0]


class Listener:
    """local mode: a loopback listener on a free port; requests with another state (a probe, a prefetch) are answered 404 and ignored"""

    def __init__(self, state: str, wait_s: int = AUTH_WAIT_S):
        self.got: dict = {}
        self.done = threading.Event()
        got, done = self.got, self.done

        class H(BaseHTTPRequestHandler):
            timeout = 5  # a connection that says nothing must not hold up the one with the answer

            def do_GET(self):
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                ours = q.get("state", [""])[0] == state and bool({"code", "error"} & set(q))
                self.send_response(200 if ours else 404)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                if ours:
                    self.wfile.write(b"Done, you can close this tab.")
                    got.update(q)
                    done.set()

            def log_message(self, format, *args): pass

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.srv.timeout = 1
        self.redirect = f"http://127.0.0.1:{self.srv.server_port}"
        self.wait_s = wait_s
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self) -> None:
        end = time.monotonic() + self.wait_s
        while not self.done.is_set() and time.monotonic() < end: self.srv.handle_request()

    def code(self) -> str:
        self.thread.join()
        self.srv.server_close()
        if not self.done.is_set(): raise YtError(f"no consent within {self.wait_s} s: run `auth` again")
        if "error" in self.got: raise YtError(f"consent refused: {self.got['error'][0]}")
        return self.got["code"][0]


def run_auth(chan: dict, env: dict, vault: Vault, http: Http = urllib_http, remote: bool = False, read: Callable[[], str] = sys.stdin.readline,
             say: Callable[[str], None] = print, listener: Callable[[str], Listener] = Listener) -> None:
    """consent -> refresh token -> the channel it belongs to is checked -> the token is stored -> read back and compared.
    --remote: the owner is not at this computer; the link is sent to them, they open it, allow, and send back the address the browser
    ends on (it shows an error page on 127.0.0.1, that is expected). The PKCE verifier stays in this process: keep it running meanwhile."""
    cs = client_secret_of(chan, env)
    verifier, challenge = pkce()
    state = secrets.token_urlsafe(16)
    lst = None if remote else listener(state)
    redirect = f"http://127.0.0.1:{REMOTE_PORT}" if lst is None else lst.redirect
    say(f"Consent link for @{chan['expected_handle']} (open it signed in as the OWNER of that channel, choose the channel, Allow):\n{auth_url(cs.client_id, redirect, challenge, state)}")
    if lst is None:
        say(f"Then paste the whole address the browser ends on (it starts with http://127.0.0.1:{REMOTE_PORT}/?state=) and press Enter:")
        code = parse_consent_answer(read(), state)
    else:
        code = lst.code()
    data = urllib.parse.urlencode({"client_id": cs.client_id, "client_secret": cs.client_secret, "code": code, "code_verifier": verifier,
                                   "grant_type": "authorization_code", "redirect_uri": redirect}).encode()
    cl = Client(chan, env, http)
    tok = cl.call("oauth2.token (code)", "POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, data).json()
    if "refresh_token" not in tok: raise YtError("Google returned no refresh token (remove the app at myaccount.google.com/permissions and run `auth` again)")
    cl.access = tok["access_token"]
    me = cl.verify()  # a token for the wrong channel is dropped here, before it is stored
    vault.put(chan["refresh_token_env"], tok["refresh_token"])
    if vault.get(chan["refresh_token_env"]) != tok["refresh_token"]: raise YtError(f"the store does not return what was written to {chan['refresh_token_env']}")
    say(f"OK channel {me['title']} @{me['handle']} id {me['id']}; {chan['refresh_token_env']} stored and read back. "
        "Put the id in style/youtube_channels.local.json as expected_channel_id.")


# ---------- the commands ----------

def yt_time(value: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))


@contextlib.contextmanager
def one_upload(channel: str, folder: Path):
    """one upload per channel at a time: two films asking for the same free day would both be told that it is free"""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{re.sub(r'[^A-Za-z0-9_-]', '_', channel)}.lock").open("a") as f:
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise YtError(f"channel {channel}: another upload is running; wait for it") from None
        yield


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class Ledger:
    """sent.jsonl: one line per claimed or finished upload, claimed under an exclusive lock BEFORE the first byte goes out, so two
    runs of the same confirmation code cannot both pass; a line that does not parse is skipped with a warning, not fatal"""

    def __init__(self, path: Path | None = None):
        self.path = path or SEEN

    def fresh_line(self) -> str:
        """a line cut short by a full disk or a power loss must not swallow the next one"""
        with self.path.open("rb") as f:
            if not f.seek(0, os.SEEK_END): return ""
            f.seek(-1, os.SEEK_END)
            return "" if f.read(1) == b"\n" else "\n"

    def append(self, row: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(self.fresh_line() + json.dumps({**row, "at": now_iso()}) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def refuse_claimed(self, lines: Iterable[str], code: str, channel: str, film: str) -> None:
        last = None
        for n, ln in enumerate(lines, 1):
            try: row = json.loads(ln)
            except ValueError:
                log.warning("%s line %d is not JSON, skipped", self.path, n)
                continue
            if isinstance(row, dict) and (row.get("code") == code or (row.get("channel"), row.get("film")) == (channel, film)): last = row
        if last:
            raise YtError(f"this film was already claimed for {channel} ({last.get('state')}, video {last.get('video')}, {last.get('at')}); --again to send it a second time")

    def check(self, code: str, channel: str, film: str) -> None:
        """the early answer, before the network; claim() asks again under the lock"""
        if self.path.is_file(): self.refuse_claimed(self.path.read_text().splitlines(), code, channel, film)

    def claim(self, code: str, channel: str, film: str, force: bool) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            if not force: self.refuse_claimed(f, code, channel, film)
            f.write(self.fresh_line() + json.dumps({"code": code, "channel": channel, "film": film, "state": "started", "at": now_iso()}) + "\n")
            f.flush()
            os.fsync(f.fileno())


def check_slot(cl: Client, at: str | None, news: bool, same_day: str | None, now: datetime.datetime | None = None) -> None:
    """one film a day, a new one at the end of the queue, news beside it (yt_slots.py); refused before anything is sent"""
    rule = yt_slots.of(cl.chan)
    if not at or not rule: return
    now = now or datetime.datetime.now(datetime.timezone.utc)
    taken = [t for t, _ in cl.scheduled(yt_slots.midnight(now, rule))]
    why = yt_slots.refusal(at, taken, now, rule, news)
    if not why and not news and yt_time(at) != yt_slots.next_free(taken, now, rule): print(f"NOTE the rule would give {yt_slots.show(yt_slots.next_free(taken, now, rule), rule)}", flush=True)
    if why and not same_day: raise YtError(why)
    if why: print(f"SAME DAY on purpose: {same_day} ({why})", flush=True)


def run_slots(a: argparse.Namespace, env: dict, http: Http = urllib_http, now: datetime.datetime | None = None) -> int:
    chan, now = profile(a.channel), now or datetime.datetime.now(datetime.timezone.utc)
    rule = yt_slots.of(chan)
    if not rule: raise YtError(f"channel {chan['id']} has no `slots` in its profile")
    cl = Client(chan, env, http)
    cl.authorise()
    cl.verify()
    films = cl.scheduled(yt_slots.midnight(now, rule))
    for at, title in films: print(f"{yt_slots.parse(at, rule):%a %Y-%m-%d %H:%M}  {title}")
    taken = [at for at, _ in films]
    print(f"next free: {yt_slots.show(yt_slots.next_free(taken, now, rule), rule)}\nnext news: {yt_slots.show(yt_slots.next_news(taken, now, rule), rule)}")
    return 0


def run_upload(a: argparse.Namespace, env: dict, http: Http = urllib_http, sleep: Callable[[float], None] = time.sleep, ledger: Ledger | None = None) -> int:
    chan = profile(a.channel)
    meta = read_meta(Path(a.md).read_text(), a.variant)
    plan = build_plan(chan, Path(a.file), meta, privacy=a.privacy, publish_at=a.publish_at, thumb=Path(a.thumb) if a.thumb else None,
                      playlist=a.playlist, short=a.short, synthetic=a.synthetic or None, made_for_kids=a.made_for_kids or None, by_the_rule=bool(a.news or a.same_day))
    plan.problems.extend(cover_problems(plan.file, a.short, plan.thumb, a.no_thumb))
    if not a.send or plan.problems:
        print(show(plan))
        if a.publish_at and yt_slots.of(chan): print("  the publishing hour is checked against the channel's schedule at --send (`slots` shows it now; 2 units more per 50 films)")
        if a.send: print("FAILED: --send refused, see PROBLEMS", file=sys.stderr)
        return 1 if plan.problems else 0
    if a.approve != plan.code: raise YtError(f"--approve {a.approve!r} is not the code of this upload: run it without --send, look at what it shows, use the code from there")
    ledger = ledger or Ledger()
    if not a.again: ledger.check(plan.code, plan.channel, plan.film)
    with one_upload(chan["id"], ledger.path.parent):
        cl = Client(chan, env, http, sleep, film=Path(a.file).stem)
        cl.authorise()
        cl.verify()
        check_slot(cl, plan.body["status"].get("publishAt"), a.news, a.same_day)
        ledger.claim(plan.code, plan.channel, plan.film, a.again)  # before the first byte: a crash after this leaves a 'started' line, --again is the owner's call
        try: vid, resp = cl.upload(plan)
        except YtError as e: raise YtError(f"{e} | the upload broke off: look in Studio whether the film is there; if not, the same command with --again sends it from the start") from None
    status = resp.get("status", {})
    got, want = status.get("privacyStatus"), plan.body["status"]["privacyStatus"]
    print(f"OK uploaded https://youtu.be/{vid} privacy {got or '?'} publishAt {status.get('publishAt')}", flush=True)
    try: ledger.append({"code": plan.code, "channel": plan.channel, "film": plan.film, "state": "done", "video": vid})
    except OSError as e: log.warning("%s: the film is on the channel (%s) but this was not written down: %s", ledger.path, vid, e)
    asked_at, set_at = plan.body["status"].get("publishAt"), status.get("publishAt")
    warned = got != want
    if warned:
        print(f"WARN requested privacy {want}, YouTube set {got or 'nothing it told us'}: look in Studio (docs/youtube-upload.md, 'Privacy')", flush=True)
    if asked_at and (not set_at or yt_time(set_at) != yt_time(asked_at)):
        warned = True
        print(f"WARN asked for publishAt {asked_at}, YouTube says {set_at}: look in Studio whether the film is scheduled", flush=True)
    if plan.pinned: print("PINNED COMMENT to paste in Studio (the API cannot pin):\n" + "\n".join(f"  | {ln}" for ln in plan.pinned.splitlines()), flush=True)
    return finish(cl, vid, plan.thumb, plan.playlist, plan.short, plan.thumb_bytes) or (NOT_AS_ASKED if warned else 0)


def finish(cl: Client, vid: str, thumb: Path | None, playlist: str | None, short: bool, thumb_bytes: bytes | None = None) -> int:
    try:
        if thumb:
            if short: cl.processed(vid)
            cl.thumbnail(vid, thumb, thumb_bytes)
            print("OK thumbnail", flush=True)
        if playlist:
            cl.playlist(vid, playlist)
            print(f"OK playlist {playlist}", flush=True)
    except YtError as e:
        print(f"FAILED after upload: {e}\nthe video exists ({vid}); retry the rest with: yt_publish.py finish --channel {cl.chan['id']} --send{' --short' if short else ''} [--thumb ...] [--playlist ...] -- {vid}", file=sys.stderr)
        return 1
    return 0


def run_finish(a: argparse.Namespace, env: dict, http: Http = urllib_http, sleep: Callable[[float], None] = time.sleep) -> int:
    chan = profile(a.channel)
    pl = resolve_playlist(chan, a.playlist)
    thumb = Path(a.thumb) if a.thumb else None
    if thumb: check_thumb(thumb)
    if not a.send:
        print(f"DRY RUN: nothing was sent. finish: channel {chan['id']}, video {a.video_id}, thumbnail {thumb.name if thumb else '-'}, playlist {pl or '-'}"
              f"{', short (waits for processing)' if a.short else ''}; --send does it (thumbnails.set 50 + playlistItems.insert 50 units at most)")
        return 0
    cl = Client(chan, env, http, sleep, film=a.video_id)
    cl.authorise()
    cl.verify()
    return finish(cl, a.video_id, thumb, pl, a.short)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("channels")
    sl = sub.add_parser("slots")
    sl.add_argument("--channel", required=True)
    au = sub.add_parser("auth")
    au.add_argument("--channel", required=True)
    au.add_argument("--remote", action="store_true", help="the owner is elsewhere: paste back the address the browser ends on")
    u = sub.add_parser("upload")
    u.add_argument("--channel", required=True)
    u.add_argument("file")
    u.add_argument("--md", required=True)
    u.add_argument("--variant", default="A")
    u.add_argument("--thumb")
    u.add_argument("--no-thumb", metavar="REASON", help="a Short without its own cover, on purpose")
    u.add_argument("--playlist")
    when = u.add_mutually_exclusive_group()
    when.add_argument("--news", action="store_true", help="the news hour of the profile, beside the film of the day")
    when.add_argument("--same-day", metavar="REASON", help="a taken day or a day inside the queue, on purpose")
    u.add_argument("--publish-at")
    u.add_argument("--privacy", default="private", choices=PRIVACY)
    u.add_argument("--short", action="store_true")
    u.add_argument("--synthetic", action="store_true")
    u.add_argument("--made-for-kids", action="store_true")
    u.add_argument("--send", action="store_true")
    u.add_argument("--approve")
    u.add_argument("--again", action="store_true")
    f = sub.add_parser("finish")
    f.add_argument("--channel", required=True)
    f.add_argument("video_id")
    f.add_argument("--thumb")
    f.add_argument("--playlist")
    f.add_argument("--short", action="store_true")
    f.add_argument("--send", action="store_true")
    return ap


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    a = parser().parse_args(argv)
    try:
        if a.cmd == "channels":
            for c in profiles().values(): print(f"{c['id']:10} @{c['expected_handle']:14} {c['name']}  id {c.get('expected_channel_id') or '(set after auth)'}")
            return 0
        chan, store = profile(a.channel), secret_store()
        # a dry run needs no secret, so it opens no store
        env = with_stored(chan, dict(os.environ), store) if a.cmd in ("auth", "slots") or a.send else dict(os.environ)
        if a.cmd == "auth":
            run_auth(chan, env, store, remote=a.remote)
            return 0
        return {"upload": run_upload, "finish": run_finish, "slots": run_slots}[a.cmd](a, env)
    except YtError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("FAILED: interrupted. Was the address of the film printed? Then it is on the channel: use `finish`. If not, look in Studio; an upload that broke off starts again with --again", file=sys.stderr)
        return 1
    except (OSError, ValueError) as e:  # an unreadable --md or file, a malformed profile
        print(f"FAILED: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
