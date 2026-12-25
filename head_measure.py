"""head_measure.py: where the head of the speaker is in a picture. ONE measurement for the plan (tile_head.py, from the recording) and for the
finished film (head_check.py): read on the whole frame, on the tile and at full size, the same moment gave 53, 58 and 85 px. Both cut the
same picture, the tall box of the tile (tile + breakout rows), and give it to detect_tile. The chin and the hair come from the landmarks
(chin_y, head_top), averaged over DET_SCALES sizes of the detector, every STEP_FRAMES-th frame (tile_frames); a card's number is its
worst 0.3 s (run_worst). How far the hair and the chin lie from the eyes and the mouth belongs to the speaker: style/limits.json "speaker",
with a way to measure yours in docs/another-speaker.md."""
from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

import gfx_types
import limits

CHIN_AIR = 60  # px of 1920 between the chin (face box bottom) and the tile's bottom edge = head_check.CHIN_AIR * 1920
TOP_AIR = 0.015  # the head top (head_top) at least this fraction of the frame height under the frame's top edge
TOP_EDGE = TOP_AIR * 1920  # the same in output px of 1920 (head_plan, head_check's split tile rule)
K_TOP = limits.get("speaker", "hair_over_eyes")  # head_top: the top of the hair over the eye line, in eye-to-nose distances
STEP_FRAMES = 3  # every 3rd film frame of 30 (0.1 s), the same frames on both sides (tile_frames)
SCORE = 0.6  # head_check's detector score
DET_SCALES = (1 / 3, 0.4, 0.5)  # detector px per output px of the tall box (1/3 = head_check's whole-frame 1080x1920 -> 360x640)
K_CHIN = limits.get("speaker", "chin_under_mouth")  # chin_y: the chin under the mouth line, in eye-to-mouth distances
RUN = 3  # samples (0.3 s) averaged by run_worst
EDGE = 0.1  # s inside a card's window: its first and last frames may still show the cut


def tall_box(o: dict) -> tuple[int, int, int, int]:
    """the split tile's tall box in the 1080x1920 output, breakout rows included: x, y, w, h (assemble.py's split group)"""
    bx, by, bw, bh = o.get("face_box") or gfx_types.SPLIT["face_box"]
    hr = int(o.get("breakout", 0))
    return int(bx), int(by) - hr, int(bw), int(bh) + hr


def det_size(o: dict, scale: float) -> tuple[int, int]:
    """the detector input for the tall box at `scale` detector px per output px"""
    _x, _y, w, h = tall_box(o)
    return max(round(w * scale), 32), max(round(h * scale), 32)


_DETS: dict = {}


def detect_tile(region, o: dict) -> dict | None:
    """THE measurement of a face in a tile, shared by this file (region = the recording's pixels under the tall box) and
    head_check (region = the film's pixels of the tall box): the same crop, resized to the same detector inputs, YuNet, the
    largest face. Returns x, y, w, h and the 5 landmarks (eyes, nose, mouth corners) in output px, each the mean over
    DET_SCALES (a size at which no face was found is left out), or None.

    Why several sizes: the bottom of YuNet's box moved by 15-40 px with the size of its input alone, up and down (one moment
    at 1/3, 0.4, 0.5, 0.75 and 1.0 of the output: 64, 59, 70, 52, 55 px). The mean over three cheap sizes cancels part of it."""
    import cv2
    found = []
    for sc in DET_SCALES:
        size = det_size(o, sc)
        if size not in _DETS:
            cv2.setNumThreads(2)
            _DETS[size] = cv2.FaceDetectorYN.create(str(Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"), "", size, SCORE)
        _, f = _DETS[size].detect(cv2.resize(region, size, interpolation=cv2.INTER_AREA))
        if f is not None and len(f):
            q = max(f, key=lambda r: r[2] * r[3])
            sx, sy = 1 / size[0], 1 / size[1]
            found.append([float(q[j]) * (sx if j % 2 == 0 else sy) for j in range(14)])
    if not found:
        return None
    m = [sum(v[j] for v in found) / len(found) for j in range(14)]  # 0..1 of the tall box
    x0, y0, w, h = tall_box(o)
    return {"x": x0 + m[0] * w, "y": y0 + m[1] * h, "w": m[2] * w, "h": m[3] * h,
            "lm": [[round(x0 + m[j] * w, 2), round(y0 + m[j + 1] * h, 2)] for j in range(4, 14, 2)], "n": len(found)}


def chin_y(face: dict) -> float:
    """the chin (output row) from the landmarks: the mouth line + K_CHIN eye-to-mouth distances. On nine shorts (2026-12-19)
    the bottom of the face box let the one bad card pass at some sizes of the detector; the chin from the landmarks put it
    under CHIN_AIR and every good short over it at each of the five sizes tried"""
    lm = face["lm"]
    eye = (lm[0][1] + lm[1][1]) / 2
    mouth = (lm[3][1] + lm[4][1]) / 2
    return mouth + K_CHIN * (mouth - eye)


def face_air(face: dict, o: dict) -> float:
    """px between the chin and the tile's bottom edge"""
    _bx, by, _bw, bh = o.get("face_box") or gfx_types.SPLIT["face_box"]
    return by + bh - chin_y(face)


def head_top(face: dict) -> float | None:
    """the head's top (hair) from the landmarks: the eye line - K_TOP eye-to-nose distances, in the face's units (output px
    for a tile, frame fractions for head_check's whole frame). Shared by head_check and this file.

    Why not the box: head_check used to grow the face box upwards, and stopped a good short at a zoom of 1.27 while there were
    0.13 of the height free over the hair. Measured on 672 frames of ten films (2026-12-19, the real top of the hair from the
    person matte): the distance from the eyes to the hair varies by 18 % in box heights, by 10 % in eye-to-mouth distances (the
    mouth moves with speech) and by 8 % in eye-to-nose distances (rigid). K_TOP is the 99.5th percentile rounded up, so the
    estimate lay over the real hair in 671 of the 672 frames"""
    lm = face["lm"]
    eye = (lm[0][1] + lm[1][1]) / 2
    if lm[2][1] - eye <= 0:  # nose at or over the eye line (head far down or turned, a bad detection): not measurable, and
        return None          # never an estimate at the eye line, which would pass the rule for the top
    return eye - K_TOP * (lm[2][1] - eye)


WHOLE_DET = (360, 640)  # head_check's whole-frame detector input for a 9:16 film (640x360 for 16:9), score SCORE
SIDE_AIR = 0.015  # head_check: the head box grown 0.15 w sideways keeps this fraction of the width from the side edges
SIDE_GROW = 0.15


def detect_whole(region) -> dict | None:
    """head_check's whole-frame measurement (the region = what fills the output frame): resized to WHOLE_DET (its 16:9
    transpose for a wide region), YuNet at SCORE, the largest face, in fractions of the frame"""
    import cv2
    vert = region.shape[0] > region.shape[1]
    size = WHOLE_DET if vert else (WHOLE_DET[1], WHOLE_DET[0])
    if size not in _DETS:
        cv2.setNumThreads(2)
        _DETS[size] = cv2.FaceDetectorYN.create(str(Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"), "", size, SCORE)
    _, f = _DETS[size].detect(cv2.resize(region, size, interpolation=cv2.INTER_AREA))
    if f is None or not len(f):
        return None
    q = max(f, key=lambda r: r[2] * r[3])
    return row_face([float(v) for v in q], 1 / size[0], 1 / size[1])


def side_air(face: dict) -> float:
    """head_check's side rule: the smaller gap between the grown head box and the left / right frame edge (fraction)"""
    return min(face["x"] - SIDE_GROW * face["w"], 1 - (face["x"] + face["w"] * (1 + SIDE_GROW)))


def row_face(q: Sequence[float], sx: float, sy: float) -> dict:
    """a YuNet row (box, 5 landmarks, score) scaled by sx, sy as detect_tile's face dict"""
    return {"x": q[0] * sx, "y": q[1] * sy, "w": q[2] * sx, "h": q[3] * sy,
            "lm": [[float(q[j]) * sx, float(q[j + 1]) * sy] for j in range(4, 14, 2)], "n": 1}


GREY_HI = 68  # chin px under which a passing tile is marked GREY: look at that second yourself. The two ratios were measured on the
# same nine films they were tried on, so 8 px over the limit is no proof


def verdict_line(side: str, o: dict, air: float, at: float) -> str:
    """one line a program can read per tile and side ("plan" here, "render" in head_check): the two can be compared"""
    kind = "FAIL" if air < CHIN_AIR else "GREY" if air < GREY_HI else "ok"
    return f"HEADCHIN {side} {o['id']} {air:.1f} {at:.2f} {kind}"


def tile_frames(o: dict, fps: float = 30.0) -> list[int]:
    """the film frames both gates measure in a split card's tile: every STEP_FRAMES-th frame of the film, EDGE s inside the
    card's window (its first and last frames may still show the cut)"""
    n0, n1 = math.ceil((o["at"] + EDGE) * fps), math.floor((o["at"] + o["dur"] - EDGE) * fps)
    return [n for n in range(n0, n1 + 1) if n % STEP_FRAMES == 0]


def run_worst(series: Sequence[tuple[float, float | None]], run: int = RUN) -> tuple[float, float] | None:
    """the worst (smallest) mean of `run` consecutive measured samples and the time of its middle one; a frame with no face
    breaks the run. The detector jitters by 6-9 px from frame to frame and dips by 15-25 px in single ones: the mean of
    0.3 s keeps a lean-in held that long and drops a dip of one frame. With fewer than `run` measured frames in a row
    anywhere: the smallest single value (no pass on too little)."""
    best: tuple[float, float] | None = None
    for i in range(len(series) - run + 1):
        win = series[i:i + run]
        if any(v is None for _t, v in win):
            continue
        m = sum(v for _t, v in win if v is not None) / run
        if best is None or m < best[0]:
            best = (m, win[run // 2][0])
    if best is None:
        vals = [(v, t) for t, v in series if v is not None]
        if vals:
            v, t = min(vals)
            best = (v, t)
    return best
