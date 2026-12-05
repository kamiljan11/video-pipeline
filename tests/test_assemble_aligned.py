"""Inputs that run frame for frame with rough.mkv (pip, corner, breakout matte) must be in `aligned`: windowed stage 2
(chunks.window_args) seeks only those, so a missing one plays from t=0 in every window after the first (pg-review 2026-12-05)."""
import re
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "assemble.py").read_text()
TRACKS = ("pip_track", "corner_track", "BRK[i]")


def test_every_frame_for_frame_track_is_aligned():
    for name in TRACKS:
        lines = [ln for ln in SRC.splitlines() if re.search(r'inputs \+= \["-i", ' + re.escape(name) + r"\]", ln)]
        assert lines, f"{name}: no input line found (renamed? update this test)"
        for ln in lines:
            assert "aligned.append(len(inputs))" in ln, f"{name} is added without aligned.append: {ln.strip()}"
