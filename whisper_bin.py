#!/usr/bin/env python3
"""whisper_bin: which whisper.cpp build a heavy job runs (CPU or GPU), in one place, with a fallback to the CPU.

    VP_WHISPER=auto (default)  the GPU build when it is there and the machine has a render node, else the CPU build
    VP_WHISPER=cpu             always the CPU build (whisper.cpp/build)
    VP_WHISPER=gpu             the GPU build (whisper.cpp/build-vulkan); missing -> the CPU build, with a warning

    from whisper_bin import run
    proc, backend = run(["-pp", "-otxt", "-of", out, wav], check=True, ...)   # -m, -l pl and -t are added here
    python3 whisper_bin.py -nt clip.wav                                        # the same from a shell script

Measured 2026-11-28 on the laptop (Radeon 8060S, RADV, whisper.cpp 231638a, large-v3 q5_0; docs/gpu-2026-11-28.md):
5 min of speech in 69 s on the GPU (words_check flags) using half a core, where the CPU build takes all 24 heavy
threads; 0.44 % of the words differ between the two builds (3 of 688). So one comparison never mixes the builds:
a GPU run that fails falls back to the CPU and every later run of the same process stays on the CPU, and callers
that compare two transcripts keep the backend next to each (words_check's cache key).
"""
import os
import subprocess
import sys
from pathlib import Path

from cpu_budget import heavy_threads

ROOT = Path(__file__).resolve().parent  # whisper.cpp/ and models/ live in the checkout
CPU_BIN = ROOT / "whisper.cpp/build/bin/whisper-cli"
GPU_BIN = ROOT / "whisper.cpp/build-vulkan/bin/whisper-cli"  # install/build_whisper_gpu.sh
MODEL = ROOT / "models/ggml-large-v3-q5_0.bin"
RENDER_NODE = Path("/dev/dri/renderD128")
MODES = ("auto", "cpu", "gpu")

_gpu_failed = False  # sticky for the process: after one failure on the GPU every later run takes the CPU build


def choice(env: dict[str, str] | None = None, gpu_bin: Path | None = None, node: Path | None = None) -> str:
    """'gpu' or 'cpu' for the next run, from VP_WHISPER and what the machine has."""
    gpu_bin, node = gpu_bin or GPU_BIN, node or RENDER_NODE
    mode = (env if env is not None else os.environ).get("VP_WHISPER", "auto").strip().lower() or "auto"
    if mode not in MODES:
        print(f"whisper_bin: VP_WHISPER={mode!r} is not one of {'/'.join(MODES)}; using the CPU build", file=sys.stderr)
        return "cpu"
    if mode == "cpu" or _gpu_failed:
        return "cpu"
    usable = os.access(gpu_bin, os.X_OK) and node.exists()
    if mode == "gpu" and not usable:
        print(f"whisper_bin: VP_WHISPER=gpu but no GPU build at {gpu_bin} or no {node}; using the CPU build", file=sys.stderr)
    return "gpu" if usable else "cpu"


BUSY_LOAD = float(os.cpu_count() or 8)  # a 1-min load above the number of cores = the machine is shared: whisper gets BUSY_THREADS
BUSY_THREADS = 6  # 2026-12-23: 24 threads at load 73 on 32 cores ran 37 min on 57 s of audio (they wait for each other)


def threads(load: float | None = None) -> int:
    """whisper's -t: the heavy budget on a quiet machine, BUSY_THREADS when the load says the cores are taken"""
    if load is None:
        load = os.getloadavg()[0]
    return min(BUSY_THREADS, heavy_threads()) if load > BUSY_LOAD else heavy_threads()


def command(backend: str, args: list[str]) -> list[str]:
    exe = GPU_BIN if backend == "gpu" else CPU_BIN
    return [str(exe), "-m", str(MODEL), "-l", "pl", "-t", str(threads()), *args]


def run(args: list[str], *, backend: str | None = None, check: bool = False, **kw) -> tuple[subprocess.CompletedProcess, str]:
    """whisper-cli with ARGS on the chosen build -> (the finished process, 'gpu' or 'cpu' that made the output).
    A GPU run that exits non-zero, cannot start or times out is run again on the CPU build (logged on stderr)."""
    global _gpu_failed
    b = backend or choice()
    if b == "gpu":
        try:
            p = subprocess.run(command("gpu", args), check=False, **kw)
            if p.returncode == 0:
                return p, "gpu"
            why = f"exit {p.returncode}"
        except (OSError, subprocess.TimeoutExpired) as e:
            why = f"{type(e).__name__}: {e}"
        _gpu_failed = True
        print(f"whisper_bin: the GPU build failed ({why}); running {' '.join(args[-1:])} on the CPU build", file=sys.stderr)
    cmd = command("cpu", args)
    p = subprocess.run(cmd, check=False, **kw)
    if check and p.returncode != 0:
        raise subprocess.CalledProcessError(p.returncode, cmd, p.stdout, p.stderr)
    return p, "cpu"


CLI_TIMEOUT = 7200  # s a run from a shell script (run_whisper.sh); a hung GPU run then still falls back to the CPU

if __name__ == "__main__":
    proc, used = run(sys.argv[1:], timeout=CLI_TIMEOUT)
    print(f"whisper_bin: {used}", file=sys.stderr)
    sys.exit(proc.returncode)
