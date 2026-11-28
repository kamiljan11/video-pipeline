"""video_enc: the video encoder of assemble.py's finished picture (stage 2), in one place, with a fallback to libx264.

    VP_ENCODER=x264 (default)  libx264 medium crf 18 on the CPU, as before
    VP_ENCODER=vaapi           h264_vaapi on the GPU's encoder block (the CPU keeps the filter graph); a run that fails
                               is made again with libx264 (assemble.py); VP_VAAPI_DEVICE = another render node

Measured 2026-11-28 (docs/gpu-2026-11-28.md, 120 s of the 4K recording scaled to 1440p30, against the lossless source):
libx264 medium crf 18 = 25.1 Mb/s, SSIM-Y 0.9710, XPSNR-Y 37.91, 55 s on all 32 cores; h264_vaapi CQP 18 = 30.6 Mb/s,
SSIM-Y 0.9704, XPSNR-Y 37.85 (just under); CQP 16 = 47.3 Mb/s, SSIM-Y 0.9757, XPSNR-Y 38.64. So VAAPI takes QP 16:
never below the libx264 picture, at about twice the file size (an upload, not a download for the viewer).
Previews (--proxy / --dry) stay on libx264 ultrafast: small pictures, quick on the CPU.
"""
import os
import sys
from dataclasses import dataclass
from pathlib import Path

RENDER_NODE = "/dev/dri/renderD128"
VAAPI_QP = 16  # the lowest QP step that measured >= libx264 crf 18 (see above)


@dataclass(frozen=True)
class Encoder:
    name: str           # "x264" or "vaapi"
    pre: list[str]      # global options before the inputs (the VAAPI device)
    tail: str           # filter text the graph's last label goes through before the encoder ("" = none)
    codec: list[str]    # video codec options


def x264(proxy: bool) -> Encoder:
    preset = ["-preset", "ultrafast", "-crf", "30"] if proxy else ["-preset", "medium", "-crf", "18"]
    return Encoder("x264", [], "", ["-c:v", "libx264", *preset, "-pix_fmt", "yuv420p"])


def vaapi(node: str = RENDER_NODE, qp: int = VAAPI_QP) -> Encoder:
    return Encoder("vaapi", ["-vaapi_device", node], "format=nv12,hwupload",
                   ["-c:v", "h264_vaapi", "-profile:v", "high", "-rc_mode", "CQP", "-qp", str(qp)])


def choose(proxy: bool, env: dict[str, str] | None = None, node: str | None = None) -> Encoder:
    """The encoder for this render from VP_ENCODER (VP_VAAPI_DEVICE: another render node); VAAPI asked for without a
    render node, or for a preview, is libx264."""
    env = env if env is not None else dict(os.environ)
    node = node or env.get("VP_VAAPI_DEVICE") or RENDER_NODE
    mode = env.get("VP_ENCODER", "x264").strip().lower() or "x264"
    if mode not in ("x264", "vaapi"):
        print(f"video_enc: VP_ENCODER={mode!r} is not x264 or vaapi; using libx264", file=sys.stderr)
        return x264(proxy)
    if mode == "vaapi" and not proxy:
        if Path(node).exists():
            return vaapi(node)
        print(f"video_enc: VP_ENCODER=vaapi but no {node}; using libx264", file=sys.stderr)
    return x264(proxy)


def map_label(fc: list[str], last: str, enc: Encoder, out_label: str = "venc") -> tuple[list[str], str]:
    """The filter graph with the encoder's tail after `last` -> (graph parts, label to -map)."""
    if not enc.tail:
        return fc, last
    return [*fc, f"[{last}]{enc.tail}[{out_label}]"], out_label
