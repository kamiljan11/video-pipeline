"""one heavy job on the processor at a time (2026-12-19: two person mattes at once, a load of 95 on 32 cores)"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOLD = """import sys, time; sys.path.insert(0, sys.argv[1]); import cpu_budget
from pathlib import Path
with cpu_budget.heavy_slot(sys.argv[3], Path(sys.argv[2])):
    print(f"{sys.argv[3]} in {time.monotonic():.3f}", flush=True); time.sleep(0.6); print(f"{sys.argv[3]} out {time.monotonic():.3f}", flush=True)
"""


def test_a_second_heavy_job_waits_for_the_first():
    with tempfile.TemporaryDirectory() as td:
        lock = Path(td) / "heavy.lock"
        a = subprocess.Popen([sys.executable, "-c", HOLD, str(ROOT), str(lock), "a"], stdout=subprocess.PIPE, text=True)
        time.sleep(0.2)
        b = subprocess.run([sys.executable, "-c", HOLD, str(ROOT), str(lock), "b"], capture_output=True, text=True, timeout=30, check=True)
        out_a, _ = a.communicate(timeout=30)
        a_out = float(out_a.split()[-1]); b_in = float(b.stdout.split("\n")[0].split()[-1])
        assert b_in >= a_out, (out_a, b.stdout)
        assert "waits for the heavy-CPU slot, 0 s so far (a pid" in b.stderr, b.stderr
        assert lock.read_text() == ""  # released and cleared


def test_a_killed_holder_frees_the_slot():  # the kernel drops a flock with the holder's descriptors
    with tempfile.TemporaryDirectory() as td:
        lock = Path(td) / "heavy.lock"
        hold = HOLD.replace("time.sleep(0.6)", "time.sleep(60)")
        a = subprocess.Popen([sys.executable, "-c", hold, str(ROOT), str(lock), "a"], stdout=subprocess.PIPE, text=True)
        assert a.stdout is not None and " in " in a.stdout.readline()
        a.kill(); a.wait(timeout=10)
        b = subprocess.run([sys.executable, "-c", HOLD, str(ROOT), str(lock), "b"], capture_output=True, text=True, timeout=30, check=True)
        assert "b out" in b.stdout, b.stdout
