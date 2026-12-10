#!/usr/bin/env python3
"""CPU budget for heavy jobs (whisper): leave cores for the desktop and run at low priority.

Whisper on 30 of 32 threads at nice 0 starved the compositor (load ~40-100, CPU PSI ~60%) and the
screen stuttered while rendering. One place decides how many threads heavy jobs get.

    python3 cpu_budget.py          -> prints the thread count (for shell scripts)
    from cpu_budget import heavy_threads, low_priority
"""
import os

RESERVED_CORES = 8  # kept free for gnome-shell, browser, editor
MIN_THREADS = 4
NICE = 10


def heavy_threads(cpus: int | None = None) -> int:
    """Threads a heavy job may use: all cores minus the reserve, never below MIN_THREADS."""
    total = cpus if cpus is not None else (os.cpu_count() or MIN_THREADS)
    return max(MIN_THREADS, total - RESERVED_CORES)


def per_job(jobs: int, cpus: int | None = None) -> int:
    """Threads for each of `jobs` heavy processes run at once (assemble's stage-2 windows, its piece cuts): the heavy
    budget shared, never below 2. 2026-12-08: windows at ffmpeg's default (a thread per core for the graph and again for
    the encoder, per window) made 13695 tasks in assemble, the unit hit MemoryMax 28G and oomd took the Claude app."""
    return max(2, heavy_threads(cpus) // max(1, jobs))


def low_priority() -> None:
    """subprocess preexec_fn / in-process call: lower CPU priority of the current process."""
    os.nice(NICE)


if __name__ == "__main__":
    print(heavy_threads())
