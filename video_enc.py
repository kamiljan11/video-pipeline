"""video_enc: the video encoder of a finished picture (assemble.py stage 2; shorts once make_d.py uses it), in one place,
with a fallback to libx264.

    VP_ENCODER=auto (default)  h264_vaapi on the GPU's encoder block when the render node is there and usable, else
                               libx264; the choice and its reason go to stderr (describe() for the log line)
    VP_ENCODER=vaapi           the same, said explicitly; a run that fails is made again with libx264 (assemble.py)
    VP_ENCODER=x264            libx264 medium crf 18 on the CPU, as before 2026-11-29
    VP_VAAPI_DEVICE            another render node

Measured 2026-11-28 (docs/gpu-2026-11-28.md, 120 s of the 4K recording scaled to 1440p30, against the lossless source):
libx264 medium crf 18 = 25.1 Mb/s, SSIM-Y 0.9710, XPSNR-Y 37.91, 55 s on all 32 cores; h264_vaapi CQP 18 = 30.6 Mb/s,
SSIM-Y 0.9704, XPSNR-Y 37.85 (just under); CQP 16 = 47.3 Mb/s, SSIM-Y 0.9757, XPSNR-Y 38.64. So VAAPI takes QP 16:
never below the libx264 picture, at a 1.6x (long, stage 2) to 2x (short) bigger file (an upload, not a download for the viewer).
Default since 2026-11-29 (docs/gpu-2026-11-28.md section 7): one run alone is as fast on either (the filter graph is the
bottleneck), with 3 shorts at once VAAPI is 12 % faster and leaves ~1.5 cores per run to the graph.
Previews (--proxy / --dry) stay on libx264 ultrafast: small pictures, quick on the CPU.

Scripts outside Python: `python3 video_enc.py` prints the choice as JSON {name, pre, tail, codec, describe}.
"""
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

RENDER_NODE = "/dev/dri/renderD128"
VAAPI_QP = 16  # the lowest QP step that measured >= libx264 crf 18 (see above)
# 2026-12-08 "VAAPI QP 16 gave 131 doubled frames": the phone's, not the encoder's (ADR-0048: on the repaired recording 0;
# VAAPI only shows the phone's near copies as exact ones). ingest_check.py keeps such recordings out


@dataclass(frozen=True)
class Encoder:
    name: str           # "x264" or "vaapi"
    pre: list[str]      # global options before the inputs (the VAAPI device)
    tail: str           # filter text the graph's last label goes through before the encoder ("" = none)
    codec: list[str]    # video codec options


def x264(proxy: bool) -> Encoder:
    # a preview at crf 18, not 30 (U12, eed4aa0; assemble.py SEG_ENC note): at crf 30 every keyframe pulses (2.80x > the
    # smooth_check 1.8x bar); 18fb6d2 brought crf 30 back and the long dry of 2026-12-06 failed smooth_check at 3.03x.
    # crf 16: the redrawn long dry (vp-long-dry9) still read 1.81x at crf 18; on its chunk 003 re-encoded: crf 18 1.62x,
    # crf 16 1.55x, crf 14 1.51x (veryfast 18 1.73x, ipratio no change), so 16 = under the bar at +~20 % size
    preset = ["-preset", "ultrafast", "-crf", "16"] if proxy else ["-preset", "medium", "-crf", "18"]
    return Encoder("x264", [], "", ["-c:v", "libx264", *preset, "-pix_fmt", "yuv420p"])


def vaapi(node: str = RENDER_NODE, qp: int = VAAPI_QP) -> Encoder:
    return Encoder("vaapi", ["-vaapi_device", node], "format=nv12,hwupload",
                   ["-c:v", "h264_vaapi", "-profile:v", "high", "-rc_mode", "CQP", "-qp", str(qp)])


def usable(node: str) -> bool:
    """The render node exists and this user may open it (the `render` group)."""
    return Path(node).exists() and os.access(node, os.R_OK | os.W_OK)


def choose(proxy: bool, env: dict[str, str] | None = None, node: str | None = None) -> Encoder:
    """The encoder for this render from VP_ENCODER (auto by default; VP_VAAPI_DEVICE: another render node). VAAPI without
    a usable render node, or for a preview, is libx264; every fallback says why on stderr."""
    env = env if env is not None else dict(os.environ)
    node = node or env.get("VP_VAAPI_DEVICE") or RENDER_NODE
    mode = env.get("VP_ENCODER", "auto").strip().lower() or "auto"
    if mode not in ("auto", "x264", "vaapi"):
        print(f"video_enc: VP_ENCODER={mode!r} is not auto, x264 or vaapi; using libx264", file=sys.stderr)
        return x264(proxy)
    if mode == "x264" or proxy:
        return x264(proxy)
    if usable(node):
        return vaapi(node)
    print(f"video_enc: VP_ENCODER={mode} but no usable render node {node}; using libx264 on the CPU", file=sys.stderr)
    return x264(proxy)


def describe(enc: Encoder) -> str:
    """One log line: which encoder and on which device actually runs."""
    if enc.name == "vaapi":
        return f"h264_vaapi QP {enc.codec[-1]} on the GPU ({enc.pre[-1]})"
    return "libx264 " + " ".join(enc.codec[enc.codec.index("-preset") + 1:enc.codec.index("-pix_fmt")]) + " on the CPU"


def map_label(fc: list[str], last: str, enc: Encoder, out_label: str = "venc") -> tuple[list[str], str]:
    """The filter graph with the encoder's tail after `last` -> (graph parts, label to -map)."""
    if not enc.tail:
        return fc, last
    return [*fc, f"[{last}]{enc.tail}[{out_label}]"], out_label


if __name__ == "__main__":
    e = choose(False)
    print(json.dumps({**asdict(e), "describe": describe(e)}))
