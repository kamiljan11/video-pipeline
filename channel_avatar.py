#!/usr/bin/env python3
"""channel_avatar.py: the subscribe card (cta "channel") shows the picture of the channel, never a frame of the film.

Kamil 2026-12-16: "zobacz jakiej używamy na kanale na yt, a nie wkleiłeś moją mordę z filmu klatki". Two films had carried a crop of
their own recording there.

    channel_avatar.py fetch              the picture of the channel, from YouTube (the token of crosspost.py, read only)
    channel_avatar.py copy <work dir>    that file -> <work dir>/avatar_channel.jpg, the name for a plan's "channel.avatar"
    channel_avatar.py check <file>       exit 1 when the file is another picture

The picture is kept in ~/.local/state/vp/channel_avatar.jpg (VP_CHANNEL_AVATAR). Without a token save yours there. Until that file exists the check asks for it once and
lets the card pass: a channel without the file is not a wrong picture.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
import urllib.request
from pathlib import Path

STATE = Path(os.environ.get("VP_CHANNEL_AVATAR") or "~/.local/state/vp/channel_avatar.jpg").expanduser()
NAME = "avatar_channel.jpg"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(avatar: Path) -> str | None:
    """None when avatar is the picture of the channel, or when that is not known on this machine; else what is wrong"""
    if not avatar.is_file():
        return f"avatar file {avatar} is missing: channel_avatar.py copy <work dir>"
    if not STATE.is_file():
        print(f"note: the picture of the channel is not on this machine ({STATE}), so {avatar.name} was not compared: channel_avatar.py fetch", file=sys.stderr)
        return None
    if sha(avatar) != sha(STATE):
        return f"{avatar.name} is not the picture of the channel: channel_avatar.py copy <work dir>, then \"avatar\": \"{NAME}\""
    return None


def copy(workdir: Path) -> Path:
    if not STATE.is_file(): raise SystemExit(f"channel_avatar: {STATE} is not there yet: channel_avatar.py fetch, or save the picture of your channel there")
    dst = workdir / NAME
    shutil.copyfile(STATE, dst)
    return dst


def fetch() -> Path:
    """written whole, then moved into place: a broken download never becomes the picture everything is compared with"""
    import crosspost  # the one place that reads the YouTube token
    items = crosspost._get(f"{crosspost.YT_API}/channels?part=snippet&mine=true", crosspost._access()).get("items") or []
    if len(items) != 1: raise SystemExit(f"channel_avatar: YouTube names {len(items)} channels for this token, one is needed")
    pics = items[0]["snippet"]["thumbnails"]
    url = (pics.get("high") or pics.get("medium") or pics["default"])["url"].split("=s")[0] + "=s800-c-k-c0x00ffffff-no-rj"
    if not url.startswith("https://"): raise SystemExit("channel_avatar: not an https address")
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".part")
    with urllib.request.urlopen(url, timeout=60) as r: tmp.write_bytes(r.read())
    tmp.replace(STATE)
    return STATE


def main(argv: list[str]) -> int:
    if argv[:1] == ["fetch"]:
        print(f"channel_avatar: {fetch()}"); return 0
    if argv[:1] == ["copy"] and len(argv) == 2:
        print(f"channel_avatar: {copy(Path(argv[1]))}"); return 0
    if argv[:1] == ["check"] and len(argv) == 2:
        why = check(Path(argv[1])); print(why or "channel avatar OK"); return 1 if why else 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
