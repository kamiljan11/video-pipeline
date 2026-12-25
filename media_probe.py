"""media_probe: ask ffprobe for the entries of a file; the one place that knows how the question is written.

The caller decides what an unreadable file means: check=True raises, otherwise the return code and stderr are its to read."""
from __future__ import annotations

import subprocess
from pathlib import Path

PICTURE = ("-select_streams", "v:0")   # only the first video stream


def ask(path: str | Path, entries: str, *select: str, form: str = "csv=p=0", check: bool = False,
        timeout: float | None = 60) -> subprocess.CompletedProcess[str]:
    """entries as ffprobe names them ("format=duration", "stream=width,height"); form = its output format"""
    return subprocess.run(["ffprobe", "-v", "error", *select, "-show_entries", entries, "-of", form, str(path)],
                          capture_output=True, text=True, check=check, timeout=timeout)
