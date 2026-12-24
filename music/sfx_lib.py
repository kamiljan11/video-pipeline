"""sfx_lib.py: real recorded sound effects from a CC0 library instead of code-synthesised ones.

Why (Kamil 2026-12-14, NOTES_LOG 190): "nie z jednym fx w kolko tylko sciagnij sobie biblioteke i dopasowuj do danej
sytuacji". make_beds.py used to build every sound from noise and sines, so a pop was the same pop everywhere.

The roles (click, pop, swoosh, paper, drop, impact, ding, error, coins, scatter, keytick, pencil, glitch, toggle) and their
files live in music/sfx_lib.json; the files in the library root (env VP_SFX_LIB, default ~/.local/share/vp-sfx-lib,
packs and licences: docs/sfx-library.md). Each role plays its pool round-robin from a seeded start and never the same file twice in a
row, so one sound does not repeat over and over. Every sample is peak-normalised, so a role's gain in make_beds means the
same loudness whichever file plays.

sample(role, k) -> mono float array at SR, or None when the role or the library is missing (make_beds then keeps its
synthesised sound and says so once on stderr).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 44100
ROOT = Path(os.environ.get("VP_SFX_LIB") or "~/.local/share/vp-sfx-lib").expanduser()
CATALOG = Path(__file__).with_name("sfx_lib.json")
_pools: dict[str, list[str]] | None = None
_next: dict[str, int] = {}
_cache: dict[str, np.ndarray] = {}
_warned: set[str] = set()
last: str | None = None  # the role:file of the latest sample (make_beds logs it per event)
# level of a role against the others (docs/research/sound-effects.md: whooshes sit 3-9 dB under the speech peaks, hits up to 0 dB;
# S7: a whoosh at the same peak as a click read 6-14 dB over the voice): dB added after peak normalisation
ROLE_DB = {"swoosh": -4.0, "drop": -3.0, "scatter": -3.0, "coins": -2.0, "metal": -4.0, "wood": -3.0, "lock": -2.0, "stack": -2.0}


def pools() -> dict[str, list[str]]:
    global _pools
    if _pools is None:
        cat = json.loads(CATALOG.read_text())["pools"]
        _pools = {r: [f for f in fs if (ROOT / f).is_file()] for r, fs in cat.items()}
        missing = sum(len(fs) for fs in cat.values()) - sum(len(fs) for fs in _pools.values())
        if missing:  # a half-copied library narrows the variety without a word (pg-review 2026-12-14 data-1)
            _warn(f"{missing} catalogue files missing under {ROOT}: e.g. {next(f for fs in cat.values() for f in fs if not (ROOT / f).is_file())}")
        _pools = {r: fs for r, fs in _pools.items() if fs}
    return _pools


def missing() -> str:
    """why a film may not be made with this library, "" when every catalogue file is there. The sounds were chosen by ear:
    a film with other ones, or with fewer, is another film, so a hole stops the run instead of being filled"""
    files = [f for fs in json.loads(CATALOG.read_text())["pools"].values() for f in fs]
    gone = sorted({f for f in files if not (ROOT / f).is_file()})
    if not gone:
        return ""
    return (f"the sound library is not complete: {len(gone)} of {len(set(files))} files are not in {ROOT} (first: {gone[0]}). "
            f"Set VP_SFX_LIB to its folder, or get it: docs/sfx-library.md. Synthetic effects only on request: \"sfx_source\": \"synth\" in the plan")


def use_synth() -> None:
    """the plan asks for synthetic effects ("sfx_source": "synth"): no recording is played, also where the library is"""
    global _pools
    _pools = {}


def _warn(msg: str) -> None:
    if msg not in _warned:
        _warned.add(msg)
        print(f"sfx_lib: {msg}", file=sys.stderr)


def _load(rel: str) -> np.ndarray:
    if rel not in _cache:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ROOT / rel), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                             check=True, capture_output=True).stdout
        y = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
        nz = np.flatnonzero(np.abs(y) > 10 ** (-50 / 20))  # trim leading silence: the sound starts on its frame
        y = y[nz[0]:] if len(nz) else y
        _cache[rel] = y / max(1e-9, np.abs(y).max())
    return _cache[rel]


def pick(role: str, seed: int = 0) -> str | None:
    """the next file of a role: round-robin from a seeded start, never the previous file again"""
    fs = pools().get(role) or []
    if not fs:
        _warn(f"no files for role {role!r} under {ROOT}")
        return None
    i = _next.get(role, seed % len(fs))
    _next[role] = (i + 1) % len(fs)
    global last
    last = f"{role}:{fs[i]}"
    return fs[i]


def sample(role: str, k: float = 1.0, seed: int = 0) -> np.ndarray | None:
    """one sound of the role, pitched by k (1 = as recorded, 2 ** (n / 12) = n semitones)"""
    if not pools():
        return None  # use_synth()
    rel = pick(role, seed)
    if rel is None:  # the library is there, the catalogue has no such role: the synth would play unnoticed
        sys.exit(f"sfx_lib: no recorded sound for {role!r} in {CATALOG.name}: add it to RULES in music/sfx_catalog.py")
    try:
        y = _load(rel)
    except (OSError, subprocess.CalledProcessError) as e:  # a synthetic sound in its place would go out unheard by anybody
        sys.exit(f"sfx_lib: cannot read {ROOT / rel}: {e}. Copy the library again (docs/sfx-library.md)")
    if abs(k - 1) > 1e-3:  # pitch by resampling (a few semitones of variation, as round-robin libraries do)
        n = max(2, round(len(y) / k))
        y = np.interp(np.linspace(0, len(y) - 1, n), np.arange(len(y)), y)
    return y * 10 ** (ROLE_DB.get(role, 0.0) / 20)


def reset() -> None:
    """forget the round-robin state (tests)"""
    _next.clear()
