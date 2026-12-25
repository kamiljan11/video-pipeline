#!/usr/bin/env python3
"""CPU budget for heavy jobs (whisper): leave cores for the desktop and run at low priority.

Whisper on 30 of 32 threads at nice 0 starved the compositor (load ~40-100, CPU PSI ~60%) and the
screen stuttered while rendering. One place decides how many threads heavy jobs get.

    python3 cpu_budget.py          -> prints the thread count (for shell scripts)
    from cpu_budget import heavy_threads, low_priority
"""
import contextlib
import fcntl
import os
import sys
import time
from collections.abc import Iterator
from pathlib import Path

RESERVED_CORES = 8  # kept free for gnome-shell, browser, editor
MIN_THREADS = 4
NICE = 10
# one heavy job on the processor at a time: two person mattes of 24 threads each, one of a precheck and one of a render, made a load
# of 95 on 32 cores (2026-12-19). A second one waits instead of halving the cores. The matte holds it (assemble.py); behind.py and whisper
# take heavy_threads() without it
HEAVY_LOCK = Path.home() / ".cache" / "vp-heavy-cpu.lock"  # one path for every shell and unit of the same user
WAIT_REPORT_S = 300  # a job that waits says so again every 5 minutes, so a stuck holder shows in the log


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


@contextlib.contextmanager
def heavy_slot(what: str, lock: Path | None = None) -> Iterator[None]:
    """hold this machine's one place for heavy work on the processor; wait, and say so on stderr, while another job has it"""
    p = lock or HEAVY_LOCK
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a+") as f:
        said, t0 = 0.0, time.monotonic()
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); break
            except BlockingIOError:
                if not said or time.monotonic() - said >= WAIT_REPORT_S:
                    said = time.monotonic(); f.seek(0)
                    print(f"cpu_budget: {what} waits for the heavy-CPU slot, {said - t0:.0f} s so far ({f.read().strip() or 'another job'})", file=sys.stderr, flush=True)
                time.sleep(2)
        if said: print(f"cpu_budget: {what} got the slot after {time.monotonic() - t0:.0f} s", file=sys.stderr, flush=True)
        f.seek(0); f.truncate(); f.write(f"{what} pid {os.getpid()} cwd {os.getcwd()}\n"); f.flush()
        try:
            yield
        finally:
            f.seek(0); f.truncate(); f.flush()


if __name__ == "__main__":
    print(heavy_threads())
