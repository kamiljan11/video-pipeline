"""tile_head.py: the face tile of a card framed on its worst moment, and the way from the recording over the EDL to the tile.

  python3 -m pytest tests/test_tile_head.py   (the last two need ffmpeg and the YuNet model in models/)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import framing
import head_measure
import tile_head

# the geometry of a real card: split_full tile [90, 1400, 900, 520], breakout 370, face 0.4 / target 0.4 of the height
CARD = {"id": "top", "at": 11.066, "dur": 10.65, "split": True, "face_box": [90, 1400, 900, 520], "breakout": 370, "face_anchor": 0.47}
FP = (0.4 + 0.4) / 2 * 1920


def test_zoom_at_matches_vf_for_shapes():
    assert tile_head.zoom_at(1.0, 3.0) == 1.0
    z = {"a": 1.0, "b": 1.12, "t0": 1.459, "t1": 1.759}
    assert tile_head.zoom_at(z, 0.0) == 1.0 and abs(tile_head.zoom_at(z, 5.0) - 1.12) < 1e-9
    assert abs(tile_head.zoom_at(z, (1.459 + 1.759) / 2) - 1.06) < 1e-9  # smoothstep half way
    k = {"keys": [[0.0, 1.0], [1.0, 1.2], [2.0, 1.1]]}
    assert tile_head.zoom_at(k, -1) == 1.0 and abs(tile_head.zoom_at(k, 1.5) - 1.15) < 1e-9 and tile_head.zoom_at(k, 9) == 1.1


def test_tile_geometry_is_framings_tall_crop():
    g = tile_head.tile_geom(CARD, 1080, 1920, FP)
    assert (g["bt"], g["ch"], g["y0"]) == framing.tall_crop(1080, 1920, FP, 900, 520, 370, 0.47) == (890, 1068, 266)
    assert tile_head.to_out(g["y0"], g) == 1400 - 370  # the crop top is the tall box's top
    assert tile_head.to_out(g["y0"] + g["ch"], g) == 1920  # its bottom the tile's bottom edge
    assert tile_head.chin_air(g["y0"] + g["ch"], g) == 0


def test_fit_anchor_lowers_to_the_largest_anchor_that_holds_the_chin():
    # a lean-in: the chin at rough row 1301 (28 px of air at 0.47)
    g = tile_head.tile_geom(CARD, 1080, 1920, FP)
    assert round(tile_head.chin_air(1301, g)) == 28
    assert abs(tile_head.to_rough(tile_head.to_out(1301, g), g) - 1301) < 1e-9  # to_rough inverts to_out
    anc, why = tile_head.fit_anchor(1301, CARD, 1080, 1920, FP)
    assert anc == 0.42 and why.startswith("lowered")
    g2 = tile_head.tile_geom({**CARD, "face_anchor": anc}, 1080, 1920, FP)
    assert tile_head.chin_air(1301, g2) >= head_measure.CHIN_AIR + tile_head.MARGIN_PX
    # 0.01 higher would not hold it: the largest anchor that does
    g3 = tile_head.tile_geom({**CARD, "face_anchor": anc + 0.01}, 1080, 1920, FP)
    assert tile_head.chin_air(1301, g3) < head_measure.CHIN_AIR + tile_head.MARGIN_PX


def test_fit_keeps_a_card_whose_worst_frame_has_air_and_never_raises():
    assert tile_head.fit_anchor(1180, CARD, 1080, 1920, FP) == (0.47, "ok")


def test_fit_with_no_room_keeps_the_anchor_and_says_why():
    anc, why = tile_head.fit_anchor(1919, CARD, 1080, 1920, FP)
    assert anc == 0.47 and why.startswith("no crop")


def test_card_spans_map_film_time_to_source_over_cuts():
    edl = {"seg_exact": True, "segments": [{"src": "A", "in": 3652.174, "out": 3662.11}, {"src": "A", "in": 3670.771, "out": 3692.235}]}
    spans = tile_head.card_spans(edl, {"at": 9.0, "dur": 3.0})
    first = round((3662.11 - 3652.174) * 30) / 30  # 9.933 s: the first piece's whole-frame length
    assert len(spans) == 2
    (s0, a0, b0, t0), (s1, a1, b1, t1) = spans
    assert s0["in"] == 3652.174 and abs(a0 - 3661.174) < 1e-6 and abs(b0 - (3652.174 + first)) < 1e-6 and t0 == 9.0
    assert s1["in"] == 3670.771 and abs(a1 - 3670.771) < 1e-6 and abs(t1 - first) < 1e-6 and abs(b1 - (3670.771 + 12.0 - first)) < 1e-6


def test_only_vertical_split_tiles_at_full_zoom():
    ovs = [CARD, {"id": "c", "corner": True}, {"id": "z", "split": True, "face_zoom": 0.8}]
    assert [o["id"] for o in tile_head.split_tiles({"vertical": True, "overlays": ovs})] == ["top"]
    assert tile_head.split_tiles({"vertical": False, "overlays": ovs}) == []
    assert tile_head.split_tiles({"vertical": True, "podcast": {"x": 1}, "overlays": ovs}) == []


def test_face_cache_key_follows_the_real_file(tmp_path):
    """a symlink repointed to another recording gets its own cache entry"""
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    a.write_bytes(b"x")
    b.write_bytes(b"yy")
    link = tmp_path / "rec_fixed.mp4"
    link.symlink_to(a)
    k1 = tile_head.Faces.key(str(link))
    link.unlink()
    link.symlink_to(b)
    assert tile_head.Faces.key(str(link)) != k1


def test_head_check_samples_split_tiles_densely():
    """a lean-in of half a second fell between two samples 1.5 s apart (2026-12-19); inside a face tile every 0.1 s"""
    ts = tile_head.sample_times(30.0, 1.5, skip=[(25.0, 27.0)], dense=[(11.1, 21.7)])
    assert 13.6 in ts and 13.7 in ts
    assert all(not (24.7 <= t <= 27.3) for t in ts)
    assert len([t for t in ts if 11.1 <= t <= 21.7]) >= 100
    assert max(ts) < 29.5 and min(ts) >= 0.5


# --- the shared measurement of a tile (detect_tile -> chin_y -> run_worst), used by this file and by head_check ---

def _face(chin_air: float, eye_mouth: float = 200.0, o: dict = CARD) -> dict:
    """a face whose landmark chin sits chin_air px over the tile's bottom edge"""
    _bx, by, _bw, bh = o["face_box"]
    mouth = by + bh - chin_air - head_measure.K_CHIN * eye_mouth
    eye = mouth - eye_mouth
    return {"x": 400.0, "y": eye - 100, "w": 300.0, "h": 400.0, "lm": [[450, eye], [650, eye], [550, eye + 100], [480, mouth], [620, mouth]]}


def test_chin_from_landmarks_and_air_over_the_tile_edge():
    f = _face(60.0)
    assert abs(head_measure.face_air(f, CARD) - 60.0) < 1e-9
    # the chin follows the eye-to-mouth distance: a bigger face (closer) reaches lower from the same mouth line
    g = _face(60.0, eye_mouth=250.0)
    assert abs(head_measure.chin_y(g) - (g["lm"][3][1] + head_measure.K_CHIN * 250.0)) < 1e-9


def test_head_top_from_the_eye_line_and_the_eye_to_nose_distance():
    f = _face(60.0)  # eyes at eye, nose 100 px under them
    eye = f["lm"][0][1]
    assert abs(head_measure.head_top(f) - (eye - head_measure.K_TOP * 100)) < 1e-9
    # the box does not enter it: a taller box (a big face's YuNet box) leaves the head top where the landmarks put it
    assert head_measure.head_top({**f, "y": f["y"] - 200, "h": f["h"] + 200}) == head_measure.head_top(f)
    # the mouth does not enter it either (it moves with speech)
    g = {**f, "lm": [*f["lm"][:3], [480, eye + 400], [620, eye + 400]]}
    assert head_measure.head_top(g) == head_measure.head_top(f)


def test_head_top_is_none_when_the_nose_is_not_under_the_eyes():  # never an estimate at the eye line
    f = _face(60.0)
    eye = f["lm"][0][1]
    assert head_measure.head_top({**f, "lm": [f["lm"][0], f["lm"][1], [550, eye - 5], *f["lm"][3:]]}) is None
    assert head_measure.head_top({**f, "lm": [f["lm"][0], f["lm"][1], [550, eye], *f["lm"][3:]]}) is None


def test_row_face_scales_a_yunet_row():
    row = [10, 20, 30, 40, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0.9]
    f = head_measure.row_face(row, 2.0, 0.5)
    assert (f["x"], f["y"], f["w"], f["h"]) == (20, 10, 60, 20)
    assert f["lm"] == [[2, 1], [6, 2], [10, 3], [14, 4], [18, 5]]


def test_tall_box_and_detector_inputs():
    assert head_measure.tall_box(CARD) == (90, 1030, 900, 890)
    assert [head_measure.det_size(CARD, s) for s in head_measure.DET_SCALES] == [(300, 297), (360, 356), (450, 445)]


def test_tile_frames_every_third_film_frame_inside_the_window():
    ns = head_measure.tile_frames(CARD)
    assert all(n % head_measure.STEP_FRAMES == 0 for n in ns)
    assert ns[0] / 30 >= CARD["at"] + head_measure.EDGE and ns[-1] / 30 <= CARD["at"] + CARD["dur"] - head_measure.EDGE
    assert 408 in ns  # 13.6 s
    assert len(ns) == 105  # frames 336..648: 11.2..21.6 s


def test_run_worst_keeps_a_held_lean_in_and_drops_a_one_frame_dip():
    base = [(i / 10, 100.0) for i in range(30)]
    dip = list(base); dip[10] = (1.0, 20.0)  # one frame 80 px low: YuNet noise
    w = head_measure.run_worst(dip)
    assert w is not None and w[0] == (20 + 100 + 100) / 3 and w[0] > head_measure.CHIN_AIR
    held = list(base); held[10:13] = [(1.0, 50.0), (1.1, 52.0), (1.2, 54.0)]  # 0.3 s low: a lean-in
    assert head_measure.run_worst(held) == (52.0, 1.1)


def test_run_worst_a_missing_face_breaks_the_run_and_little_data_is_no_pass():
    s = [(0.0, 100.0), (0.1, None), (0.2, 40.0), (0.3, 100.0), (0.4, None)]
    assert head_measure.run_worst(s) == (40.0, 0.2)  # no 3 in a row: the smallest single value
    assert head_measure.run_worst([(0.0, None)]) is None
    assert head_measure.run_worst([]) is None


def test_detect_tile_averages_the_scales_and_maps_to_output_px(monkeypatch):
    import numpy as np

    class Fake:
        def __init__(self, rows):
            self.rows = rows

        def detect(self, img):
            return 1, (np.array(self.rows, dtype=np.float32) if self.rows else None)

    def row(sz, y_frac):  # one face at the same place of the box (fractions), scaled to the detector input
        w, h = sz
        q = [0.3 * w, y_frac * h, 0.4 * w, 0.4 * h]
        for fx, fy in ((0.4, 0.3), (0.6, 0.3), (0.5, 0.4), (0.42, 0.5), (0.58, 0.5)):
            q += [fx * w, (fy + y_frac - 0.2) * h]
        return q + [0.9]

    sizes = [head_measure.det_size(CARD, s) for s in head_measure.DET_SCALES]
    fakes = {sizes[0]: Fake([row(sizes[0], 0.20)]), sizes[1]: Fake([row(sizes[1], 0.22)]), sizes[2]: Fake([])}
    monkeypatch.setattr(head_measure, "_DETS", fakes)
    f = head_measure.detect_tile(np.zeros((890, 900, 3), dtype=np.uint8), CARD)
    assert f is not None and f["n"] == 2  # the scale with no face is left out of the mean
    assert abs(f["y"] - (1030 + 0.21 * 890)) < 0.5 and abs(f["x"] - (90 + 0.3 * 900)) < 0.5
    assert abs(f["lm"][3][1] - (1030 + 0.51 * 890)) < 0.5  # mouth: 0.5 + mean dy 0.01
    monkeypatch.setattr(head_measure, "_DETS", {s: Fake([]) for s in sizes})
    assert head_measure.detect_tile(np.zeros((890, 900, 3), dtype=np.uint8), CARD) is None


def test_source_region_maps_the_tile_back_into_the_recording():
    edl = {"w": 1080, "h": 1920, "face": [0.5, 0.4], "face_target_y": 0.4}
    sg = {"in": 100.0, "zoom": 1.0}
    x, y, w, h = tile_head.source_region(edl, sg, 101.0, CARD, 2560, 1440)
    g = tile_head.tile_geom(CARD, 1080, 1920, FP)
    # zoom 1: the 9:16 strip of the full height around x 0.5, the tile's rough rows y0..y0+ch scaled 1440/1920
    assert abs(w - 810) < 1e-6 and abs(x - (1280 - 405)) < 1e-6
    assert abs(y - g["y0"] * 0.75) < 1e-6 and abs(h - g["ch"] * 0.75) < 1e-6
    # zoom 1.12 after the move: 1/1.12 of the strip, the face point fy kept at TY of the crop
    sz = {"in": 100.0, "zoom": {"a": 1.0, "b": 1.12, "t0": 0.0, "t1": 0.3}}
    _x2, y2, w2, h2 = tile_head.source_region(edl, sz, 101.0, CARD, 2560, 1440)
    chs = 1440 / 1.12
    assert abs(w2 - 810 / 1.12) < 1e-6 and abs(h2 - g["ch"] / 1920 * chs) < 1e-6
    assert abs(y2 - (0.4 * 1440 - chs * 0.4 + g["y0"] / 1920 * chs)) < 1e-6


def test_piece_crop_is_vf_for_static_and_punch_windows():
    edl = {"vertical": True, "face": [0.56, 0.4], "face_target_y": 0.4}
    x, y, w, h = tile_head.piece_crop(edl, {"in": 0.0, "zoom": 1.0}, 1.0, 2560, 1440)
    assert (round(w), round(h)) == (810, 1440) and abs(x - (0.56 * 2560 - 405)) < 1e-6 and y == 0
    # a punch is cut inside vf_for's first 9:16 crop of zoom 1 (rx even), so its window stays in that strip
    zz = {"in": 0.0, "zoom": {"a": 1.0, "b": 1.12, "t0": 0.0, "t1": 0.1}}
    x2, _y2, w2, _h2 = tile_head.piece_crop({**edl, "face": [0.99, 0.4]}, zz, 1.0, 2560, 1440)
    rw = int(1440 * 9 / 16) // 2 * 2
    lo = int(min(max(0.99 * 2560 - rw / 2, 0), 2560 - rw)) // 2 * 2
    assert abs(w2 - 810 / 1.12) < 1e-6 and abs(x2 - (lo + rw - w2)) < 1e-6  # pinned to the pre crop's right edge
    # a piece's own face wins over the film's (framing.crop_face)
    x3, *_ = tile_head.piece_crop(edl, {"in": 0.0, "zoom": 1.0, "face": [0.5, 0.4]}, 1.0, 2560, 1440)
    assert abs(x3 - (1280 - 405)) < 1e-6


def test_side_air_is_head_checks_grown_box():
    assert abs(head_measure.side_air({"x": 0.3, "w": 0.4}) - min(0.3 - 0.06, 1 - 0.76)) < 1e-9
    assert head_measure.side_air({"x": 0.62, "w": 0.4}) < 0  # the grown box past the right edge


def test_film_piece_and_face_spans(tmp_path):
    import json
    edl = {"segments": [{"in": 10.0, "out": 12.0}, {"in": 50.0, "out": 53.0, "stack": [[0, 0], [1, 1]]}, {"in": 5.0, "out": 6.0}],
           "overlays": [{"id": "c", "at": 0.5, "dur": 1.0}, {"id": "t", "at": 3.0, "dur": 1.0, "split": True}],
           "broll": [{"at": 5.0, "dur": 0.5}], "gfx_specs": "specs.json", "vertical": True}
    (tmp_path / "specs.json").write_text(json.dumps([{"id": "c", "type": "chap"}, {"id": "t", "type": "chap", "face_box": [0, 0, 1, 1]}]))
    assert tile_head.film_piece(edl, 1.0) == (edl["segments"][0], 11.0)
    assert tile_head.film_piece(edl, 3.0) is None  # stacked
    assert tile_head.film_piece(edl, 5.5) == (edl["segments"][2], 5.5)
    assert tile_head.film_piece(edl, 9.0) is None
    skip, dense = tile_head.face_spans(edl, tmp_path)
    assert (0.5, 1.5) in skip and (5.0, 5.5) in skip and dense == []  # the split tile has its own rule


def test_piece_crop_track_only_in_a_vertical_film_and_a_punch_centred_in_the_tracked_pre_crop():
    tr = [[0.0, 0.3], [10.0, 0.3]]
    wide = {"vertical": False, "face": [0.6, 0.45]}
    x, _y, w, _h = tile_head.piece_crop(wide, {"in": 0.0, "zoom": 1.2, "track": tr}, 1.0, 1920, 1080)
    assert abs(x - min(0.6 * 1920 - 1600 / 2, 1920 - 1600)) < 1e-6 and abs(w - 1600) < 1e-6  # vf_for ignores a 16:9 track (x 0.3 would give 0)
    vert = {"vertical": True, "face": [0.6, 0.4], "face_target_y": 0.4}
    zz = {"a": 1.0, "b": 1.2, "t0": 0.0, "t1": 0.1}
    x2, _y2, w2, _h2 = tile_head.piece_crop(vert, {"in": 0.0, "zoom": zz, "track": tr}, 1.0, 2560, 1440)
    rw = int(1440 * 9 / 16) // 2 * 2
    pre = 0.3 * 2560 - rw / 2
    assert abs(x2 - (pre + rw / 2 - w2 / 2)) < 1e-6  # rfx 0.5 of the tracked pre crop, not the film face x


class _Cap:
    def __init__(self, *_a):
        pass

    def isOpened(self):
        return True

    def get(self, k):
        return {3: 2560, 4: 1440}.get(k, 0)

    def release(self):
        pass


class _Faces(tile_head.Faces):
    def __init__(self, face):
        self.face = face

    def read(self, src: str, items: list[tuple[float, tuple[float, float, float, float]]], o: dict | None) -> list[dict | None]:
        return [self.face for _ in items]


def _wedl():
    return {"vertical": True, "face": [0.5, 0.4], "segments": [{"in": 0.0, "out": 4.0}], "overlays": [],
            "sources": {"A": "/none.mp4"}, "gfx_specs": None}


def _wface(x, w=0.3, y=0.3, h=0.2):  # eyes at y+0.3h, nose 0.12h under them: head top well inside the frame
    e, n, m = y + 0.3 * h, y + 0.42 * h, y + 0.7 * h
    return {"x": x, "y": y, "w": w, "h": h, "lm": [[x + 0.3 * w, e], [x + 0.7 * w, e], [x + 0.5 * w, n], [x + 0.35 * w, m], [x + 0.65 * w, m]]}


def test_whole_check_exit_codes(monkeypatch, capsys):
    import cv2
    monkeypatch.setattr(cv2, "VideoCapture", _Cap)
    assert tile_head.whole_check(_wedl(), Path("."), _Faces(_wface(0.35))) == 0
    assert tile_head.whole_check(_wedl(), Path("."), _Faces(_wface(0.66))) == 1  # grown box past the right edge
    assert "head side gap" in capsys.readouterr().out
    assert tile_head.whole_check(_wedl(), Path("."), _Faces(None)) == 2  # no face anywhere: nothing measured
    covered = {**_wedl(), "broll": [{"at": 0.0, "dur": 4.0}]}
    assert tile_head.whole_check(covered, Path("."), _Faces(None)) == 0  # all cards: nothing to check, as head_check
    stacked = {**_wedl(), "segments": [{"in": 0.0, "out": 4.0, "stack": [[0, 0], [1, 1]]}]}
    assert tile_head.whole_check(stacked, Path("."), _Faces(None)) == 0


def test_the_rows_of_the_landmarks_of_a_still(tmp_path, monkeypatch, capsys):
    """what a person needs to measure another speaker (docs/another-speaker.md)"""
    import cv2
    import numpy as np
    pic = tmp_path / "still.png"; cv2.imwrite(str(pic), np.zeros((1000, 600, 3), dtype=np.uint8))
    lm = [[0.4, 0.30], [0.6, 0.32], [0.5, 0.40], [0.42, 0.50], [0.58, 0.52]]
    monkeypatch.setattr(tile_head, "detect_whole", lambda img: {"lm": lm})
    assert tile_head.landmark_rows(pic) == {"eyes": 310.0, "nose": 400.0, "mouth": 510.0}
    assert tile_head.main(["--landmarks", str(pic)]) == 0 and "eyes 310, nose 400, mouth 510" in capsys.readouterr().out
    monkeypatch.setattr(tile_head, "detect_whole", lambda img: None)
    assert tile_head.main(["--landmarks", str(pic)]) == 2 and "no face found" in capsys.readouterr().out


MODEL = ROOT / "models" / "face_detection_yunet_2023mar.onnx"


def _film(tmp_path, lean: float) -> dict:
    """a recording of 3 s that shows the author's photo (gfx/test_kw.jpg), lower by `lean` of the height from 1.0 to 2.0 s, and
    the EDL of a short that puts a card over it"""
    import shutil
    import subprocess
    import unittest
    if not MODEL.is_file(): raise unittest.SkipTest("no face model (models/ is not in git; install/fetch_models.sh)")
    if not shutil.which("ffmpeg"): raise unittest.SkipTest("no ffmpeg")
    rec = tmp_path / "rec.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", "3", "-r", "30", "-i", str(ROOT / "gfx" / "test_kw.jpg"), "-filter_complex",
                    f"[0:v]scale=2560:1440,split[a][b];[a][b]overlay=x=0:y='if(between(t,1,2),{round(lean * 1440)},0)'", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset",
                    "ultrafast", str(rec)], check=True)
    face = head_measure.detect_whole(_frame(rec, 0.5))
    assert face is not None
    fy = (face["lm"][0][1] + face["lm"][3][1]) / 2
    return {"vertical": True, "w": 1080, "h": 1920, "face": [face["x"] + face["w"] / 2, round(fy, 3)], "face_target_y": 0.4, "sources": {"A": str(rec)}, "gfx_specs": None,
            "segments": [{"src": "A", "in": 0.0, "out": 3.0, "zoom": 1.0}], "overlays": [{**CARD, "at": 0.0, "dur": 3.0}]}


def _frame(video, t: float):
    import cv2
    cap = cv2.VideoCapture(str(video)); cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000); ok, fr = cap.read(); cap.release()
    assert ok
    return fr


def test_the_recording_and_the_picture_a_viewer_gets_say_the_same(tmp_path):
    """two ways of measuring said 53 and 85 px of one moment, so the check on the plan passed what the check of the film refused"""
    import cv2
    edl = _film(tmp_path, 0.0); o = edl["overlays"][0]
    plan = tile_head.measure(edl, o, tile_head.Faces(tmp_path / "faces.json"))
    x, y, w, h = tile_head.source_region(edl, edl["segments"][0], 1.5, o, 2560, 1440)
    fr = _frame(edl["sources"]["A"], 1.5)[round(y):round(y + h), round(x):round(x + w)]
    seen = head_measure.detect_tile(cv2.resize(fr, head_measure.tall_box(o)[2:], interpolation=cv2.INTER_AREA), o)  # the tile at the size of the film
    assert plan is not None and seen is not None
    assert abs(plan["air"] - head_measure.face_air(seen, o)) <= 8, (plan["air"], head_measure.face_air(seen, o))


def test_a_lean_in_lowers_the_anchor_until_the_chin_has_its_air(tmp_path, capsys):
    edl = _film(tmp_path, 0.05); o = edl["overlays"][0]
    still = tile_head.measure(edl, {**o, "at": 0.0, "dur": 0.9}, tile_head.Faces(tmp_path / "a.json"))
    lean = tile_head.measure(edl, o, tile_head.Faces(tmp_path / "b.json"))
    assert still is not None and lean is not None and lean["air"] < still["air"] - 20 and 1.0 <= lean["t"] <= 2.0  # the worst moment is the lean-in
    o["face_anchor"] = min(0.9, o["face_anchor"] + (lean["air"] - head_measure.CHIN_AIR + 30) / 890)  # 30 px too low now
    assert tile_head.main([str(_save(edl, tmp_path))]) == 1 and "HEADCHIN plan top" in capsys.readouterr().out
    notes = tile_head.frame_cards(edl, tmp_path)
    assert any("lowered for the chin" in n for n in notes), notes
    after = tile_head.measure(edl, o, tile_head.Faces(tmp_path / "c.json"))
    assert after is not None and after["air"] >= head_measure.CHIN_AIR


def _save(edl: dict, work: Path) -> Path:
    import json
    (work / "edl.json").write_text(json.dumps(edl))
    return work
