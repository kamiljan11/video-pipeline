"""Sound files in and out: mono, 48 kHz, as float arrays (ffmpeg reads whatever format comes in)."""
from __future__ import annotations

import struct
import subprocess
from pathlib import Path

import numpy as np

SR = 48000


def decode(path: Path | str, rate: int = SR) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"],
                         check=True, capture_output=True, timeout=300).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def write(path: Path | str, y: np.ndarray) -> None:
    """32-bit float wav, without a sound library"""
    data = y.astype("<f4").tobytes()
    head = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 3, 1, SR, SR * 4, 4, 32)
    Path(path).write_bytes(head + b"data" + struct.pack("<I", len(data)) + data)
