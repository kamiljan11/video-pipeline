#!/bin/bash
# install/build_whisper_gpu.sh -> whisper.cpp/build-vulkan: the GPU (Vulkan) build that whisper_bin.py picks when it is
# there; the CPU build in whisper.cpp/build stays and is the fallback. Optional: without it everything runs on the CPU.
#   needs glslc + the Vulkan headers:   sudo apt install glslc libvulkan-dev
#   without sudo: VK_SYSROOT=<dir> with those packages unpacked (apt-get download glslc libshaderc1 libvulkan-dev
#   spirv-headers && for d in *.deb; do dpkg -x "$d" <dir>; done) - only used to build, not to run
# Ends with a 2 s test run that must report the Vulkan backend (docs/gpu-2026-11-28.md: measurements and why).
set -euo pipefail
VP="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$VP/whisper.cpp"; OUT="$SRC/build-vulkan"
[ -f "$SRC/CMakeLists.txt" ] || { echo "FAILED: no whisper.cpp in $VP (README: Postawienie od zera, step 4)" >&2; exit 2; }
args=(-DGGML_VULKAN=ON -DCMAKE_BUILD_TYPE=Release)
S="${VK_SYSROOT:-}"
if [ -n "$S" ]; then
  [ -x "$S/usr/bin/glslc" ] && [ -f "$S/usr/include/vulkan/vulkan.h" ] || { echo "FAILED: no usr/bin/glslc or vulkan.h in VK_SYSROOT=$S" >&2; exit 2; }
  export LD_LIBRARY_PATH="$S/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  lib=$(ldconfig -p | awk '/libvulkan\.so\.1 /{print $NF; exit}')
  [ -n "$lib" ] || { echo "FAILED: no libvulkan.so.1 on the system (sudo apt install libvulkan1)" >&2; exit 2; }
  args+=(-DVulkan_INCLUDE_DIR="$S/usr/include" -DVulkan_LIBRARY="$lib" -DVulkan_GLSLC_EXECUTABLE="$S/usr/bin/glslc" -DCMAKE_PREFIX_PATH="$S/usr")
else
  command -v glslc >/dev/null || { echo "FAILED: no glslc (sudo apt install glslc libvulkan-dev, or VK_SYSROOT=...)" >&2; exit 2; }
fi
cmake -S "$SRC" -B "$OUT" "${args[@]}"
nice -n 10 cmake --build "$OUT" -j "$(python3 "$VP/cpu_budget.py")" --target whisper-cli
[ -f "$VP/models/ggml-large-v3-q5_0.bin" ] || { echo "built $OUT; no model yet, so no test run (bash install/fetch_models.sh)"; exit 0; }
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
ffmpeg -v error -f lavfi -i anullsrc=r=16000:cl=mono -t 2 "$t/s.wav"
if "$OUT/bin/whisper-cli" -m "$VP/models/ggml-large-v3-q5_0.bin" -l pl -t 4 -nt "$t/s.wav" 2>"$t/log" >/dev/null && grep -q "using Vulkan0 backend" "$t/log"; then
  echo "OK: $(grep -m1 'ggml_vulkan: 0 =' "$t/log")"
else
  echo "FAILED: the GPU build did not run on the Vulkan backend (log below); whisper_bin.py will fall back to the CPU build" >&2
  tail -20 "$t/log" >&2; exit 1
fi
