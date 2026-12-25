"""flowmid: the midpoint frame between prev and next by optical flow (OpenCV DIS) on yuv420p planes.

ingest_check.py repair puts it in place of a frame the phone doubled. Moved from ~/.cache/vp-long-2026-12-06/flowmid.py,
the tool that repaired the 2026-12-04 recording (5347 exact copies -> 0 doubled on the rough cut, 2026-12-08 15:16 UTC).
2026-12-08: a 50/50 mean ghosted on fast hands (A/B frames 29079, 48147); the flow midpoint did not.
"""
import cv2
import numpy as np

DIS = cv2.DISOpticalFlow.create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
S = 4  # flow at 1/4 size, upscaled
def _planes(buf, w, h):
    y = buf[:w * h].reshape(h, w); c = w * h // 4
    return y, buf[w * h:w * h + c].reshape(h // 2, w // 2), buf[w * h + c:].reshape(h // 2, w // 2)
_GRID: dict = {}
def _warp(img, fx, fy, k):
    hh, ww = img.shape
    if (ww, hh) not in _GRID: _GRID[(ww, hh)] = np.meshgrid(np.arange(ww, dtype=np.float32), np.arange(hh, dtype=np.float32))
    gx, gy = _GRID[(ww, hh)]
    return cv2.remap(img, gx + k * fx, gy + k * fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
def mid(prev, nxt, w, h):
    return between(prev, nxt, w, h, 0.5)


def between(prev, nxt, w, h, t):
    """the frame at t (0 < t < 1) of the way from prev to nxt; t = 0.5 is the midpoint"""
    py, pu, pv = _planes(prev, w, h); ny, nu, nv = _planes(nxt, w, h)
    a = cv2.resize(py, (w // S, h // S), interpolation=cv2.INTER_AREA); b = cv2.resize(ny, (w // S, h // S), interpolation=cv2.INTER_AREA)
    f_pn = DIS.calc(a, b, np.zeros((*a.shape, 2), np.float32))
    f_np = DIS.calc(b, a, np.zeros((*a.shape, 2), np.float32))
    out = []
    for p, n, ww, hh in ((py, ny, w, h), (pu, nu, w // 2, h // 2), (pv, nv, w // 2, h // 2)):
        s = S * ww / w
        fp = cv2.resize(f_np, (ww, hh), interpolation=cv2.INTER_LINEAR) * s   # a pixel at t came from prev at x + t*f(next->prev)
        fn = cv2.resize(f_pn, (ww, hh), interpolation=cv2.INTER_LINEAR) * s
        wp = _warp(p, fp[..., 0], fp[..., 1], t).astype(np.float32); wn = _warp(n, fn[..., 0], fn[..., 1], 1 - t)
        out.append(np.floor((1 - t) * wp + t * wn + 0.5).astype(np.uint8).ravel())  # t = 0.5: (a + b + 1) >> 1 as before
    return np.concatenate(out)
