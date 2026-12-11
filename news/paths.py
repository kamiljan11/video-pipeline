"""Every place the news path reads or writes outside its own code (ADR-0050). One module, so a move is one edit.

CODE     news/ in the repo this file runs from
REPO     that repo (never another checkout: the root tools below must be the ones of this commit)
EPISODE  the episode folder = the working directory, or NEWS_EPISODE
DATA     ~/Dane/nowosci-ai, or NEWS_DATA: registry, notes and history shared by every episode
"""
import json
import os
import re
from pathlib import Path

CODE = Path(__file__).resolve().parent
REPO = CODE.parent
EPISODE = Path(os.environ.get("NEWS_EPISODE") or Path.cwd()).resolve()
DATA = Path(os.environ.get("NEWS_DATA") or Path.home() / "Dane/nowosci-ai").expanduser()

REGISTRY = DATA / "blocks.json"     # which blocks were used each month
NOTES = DATA / "notes.jsonl"        # one notebook for every episode
HISTORY = DATA / "history.json"     # stories already told (month_gate)
COLLECT = DATA / "collect"          # candidates-YYYY-MM.json, candidates-pl-YYYY-MM.json
EPISODES = DATA / "episodes"        # one folder per month (new_episode.sh)

# root tools of THIS repo, run as separate programs only (never imported: test_isolation.py)
WHISPER = REPO / "whisper_bin.py"
MAKE_BEDS = REPO / "music/make_beds.py"

# outside the repo
AVATAR = Path(os.environ.get("NEWS_AVATAR") or Path.home() / "Dane/avatar-test").expanduser()  # VoxCPM voice clone
HUMANIZER = Path.home() / ".claude/skills/humanizer/scripts/humanizer_check.py"


def write_json(path: Path, obj, indent=1) -> None:
    """Write JSON so a reader or a crash never sees half a file (temp file + rename in the same folder)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")
    tmp.replace(path)


def segment_id(seg_id) -> str:
    """A segment id becomes file names (audio/<id>.wav, video/<id>.webm); script.json is written from news pages,
    so only a plain slug passes (same rule as news/targets.mjs and build.sh)."""
    if not isinstance(seg_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", seg_id):
        raise SystemExit(f"bad segment id {seg_id!r}: only a-z 0-9 -")
    return seg_id
