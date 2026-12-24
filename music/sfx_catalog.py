#!/usr/bin/env python3
"""sfx_catalog.py: rebuild music/sfx_lib.json (role -> files) from the CC0 library by name rules.

    python3 music/sfx_catalog.py [--check]

Why (Kamil 2026-12-14 "masz realnie na krzyz 3 fx, same szzz a pelno jest przeciez efektow ... masz uboga biblioteke albo nie
masz zmapowane co kiedy"): the first catalogue put 14 roles over 575 files and let a window, a card and a quiz share one pop.
A role is one family of sound for one kind of thing on screen (scene_sfx.ENTER maps the kinds); RULES names the files of each
by glob, relative to the library root. A file longer than MAX_S is left out (a UI sound is short; a long one covers words).
--check: exit 1 when the committed catalogue differs from what the rules give on this machine's library.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import sfx_lib

MAX_S = 1.6  # s: the longest file a role may hold (whooshes and coin handling run longest)
K, C, R, H, U, V = "kenney_interfaceSounds/Audio/", "kenney_casino-audio/Audio/", "80-CC0-RPG-SFX_0/", "100-CC0-SFX_0/", "UI_SFX_Set/", "sfx_100_v2/"
# role -> globs. One family per role: what the thing on screen is decides the role (scene_sfx.ENTER, make_beds card sounds)
RULES: dict[str, list[str]] = {
    "click": [U + "click*", K + "click_*", K + "tick_*"],          # a chip, a tag, a cursor press
    "select": [K + "select_*"],                                    # a node / an option picked
    "pop": [H + "plop*", K + "pluck_*", U + "rollover*"],          # a short text or a bubble appearing
    "window": [K + "maximize_*", K + "open_*"],                    # a window, a panel, a form opening
    "window_close": [K + "minimize_*", K + "close_*", K + "back_*"],  # the same leaving
    "card": [C + "card-slide*", C + "card-place*", C + "card-shove*", C + "card-fan*"],  # a post, a file, a quote dealt in
    "paper": [H + "paper*", R + "book*"],                          # a sheet, a page turned: paper cut-out scenes coming in
    "scroll": [K + "scroll_*"],                                    # a list, steps, a timeline running
    "question": [K + "question_*"],                                # a quiz, a question asked
    "stack": [C + "chips-stack*", C + "chip-lay*"],                # bars, piles, things stacked one on another
    "drop": [K + "drop_*", R + "item_stone*", R + "item_wood*"],   # a big number, a stamp landing
    "metal": [H + "metal*", V + "**/sfx100v2_metal_*"],            # a machine, a tool, a till, a scale set down
    "wood": [H + "wooden*", R + "wood*", V + "**/sfx100v2_wood_0*"],  # a shelf, a box, a signpost set down
    "glass": [K + "glass_*"],                                      # a stat, a value shown
    "lock": [R + "lock*", H + "key_open*", V + "**/sfx100v2_lock_open*"],  # locks, access, safety
    "swoosh": ["swishes/**/swish*", V + "**/sfx100v2_air*", "air_whoosh/*"],  # real flight: a prop flying in, a slide
    "impact": [H + "hit*", H + "slam*", V + "**/sfx100v2_hit*", V + "**/sfx100v2_wood_hit*"],
    "ding": [K + "confirmation_*", K + "bong_*", H + "bell*"],
    "error": [K + "error_*"],
    "coins": [R + "item_coins*", C + "chips-collide*", C + "chips-handle*"],
    "scatter": [C + "dice-throw*", C + "die-throw*"],
    "keytick": [U + "switch*"],
    "pencil": [K + "scratch_*"],
    "glitch": [K + "glitch_*"],
    "toggle": [K + "switch_*", K + "toggle_*"],
}
AUDIO = (".wav", ".ogg", ".mp3", ".flac")


def seconds(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def build(root: Path = sfx_lib.ROOT) -> dict[str, list[str]]:
    pools: dict[str, list[str]] = {}
    for role, globs in RULES.items():
        files = sorted({str(p.relative_to(root)) for g in globs for p in root.glob(g) if p.suffix.lower() in AUDIO and seconds(p) <= MAX_S})
        if not files:
            sys.exit(f"sfx_catalog: role {role!r}: no file under {root} for {globs}")
        pools[role] = files
    return pools


def main(argv: list[str]) -> int:
    pools = build()
    doc = {"_doc": "role -> CC0 files relative to the library root (env VP_SFX_LIB, default ~/.local/share/vp-sfx-lib; packs "
                   "and licences: docs/sfx-library.md). Built by music/sfx_catalog.py RULES (do not edit by hand); music/sfx_lib.py plays a role round-robin.",
           "pools": pools}
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    if "--check" in argv:
        same = sfx_lib.CATALOG.read_text() == text
        print("sfx_catalog: catalogue matches the rules" if same else "sfx_catalog: music/sfx_lib.json differs from RULES: run music/sfx_catalog.py")
        return 0 if same else 1
    sfx_lib.CATALOG.write_text(text)
    print("sfx_catalog:", {r: len(f) for r, f in pools.items()}, "=", sum(len(f) for f in pools.values()), "files,", len(pools), "roles")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
