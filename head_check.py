#!/usr/bin/env python3
"""head_check.py video.mp4 [edl.json] [step_s]  — C10: is the head fully inside the frame in the FINAL render?
Samples a frame every step seconds, detects the face (YuNet), grows the box sideways and flags frames where the head
touches the left/right frame edge (<1.5% margin); the head's top is head_measure.head_top (landmarks: eye line - K_TOP
eye-to-nose distances) >= head_measure.TOP_AIR, judged on 0.3 s runs (a breaching sparse sample gets its +-0.1 s neighbours
measured, head_measure.run_worst). Skips times covered by full-screen cards (chap/slide/end) and stock b-roll
when edl given. Inside a split card's face tile the chin is tile_head.py's shared measurement (the tall tile box,
detect_tile, landmark chin, worst 0.3 s), the one head_plan takes from the recording before the render."""
import json
import sys
from pathlib import Path

import cv2

import head_measure
import tile_head
from tile_head import sample_times

# a vertical film: the chin (the face box's bottom) at least CHIN_AIR px of 1920 over the frame's bottom edge, which is the
# face tile's bottom edge in a split (Kamil 2026-12-13 NOTES_LOG 186 "za nisko jest ta broda"; again 2026-12-18:
# the estimate in build_edl passed while the film had the chin on the edge in every frame of a tile)
CHIN_AIR = 60 / 1920
ROUNDS = 50  # neighbour passes of the head top: a breach that still grows after them is a FAIL, not half a measurement


def read(cap, frames):
    """(frame index, picture or None) for the sorted frames: read in order, decode-only between them (~200 seeks per short
    each decoded from a keyframe)"""
    pos = -1
    for fi in frames:
        ok, fr = False, None
        while pos < fi:
            ok = cap.grab(); pos += 1
            if not ok: break
        if ok and pos == fi: ok, fr = cap.retrieve()
        yield fi, fr if ok else None


class HeadCheck:
    """the measurements of one film. Inside a split card's face tile the chin is measured as tile_head.py measures it on the
    recording: the tall tile box cropped, head_measure.detect_tile, the landmark chin, every head_measure.tile_frames frame, the worst
    0.3 s (head_measure.run_worst). The bottom of the face box on the whole frame read 53 px where the crop of the tile read 58-86
    (2026-12-19): two instruments, so the check on the plan passed what this one failed. The edge rule stays on the whole frame."""

    def __init__(self, video: str, edl: dict | None, work: Path, step: float):
        self.video, self.step = video, step
        self.skip, self.dense, tiles = [], [], []
        if edl:
            # the windows (full cards without the speaker and stock b-roll skipped, split tiles and other face-box cards dense) are
            # tile_head.face_spans: tile_head.whole_check reads the same ones from the recording
            self.skip, self.dense = tile_head.face_spans(edl, work)
            tiles = tile_head.split_tiles(edl)
        self.cap = cv2.VideoCapture(video)
        self.W, self.H, self.nframes, self.fps = self.cap.get(3), self.cap.get(4), self.cap.get(7), self.cap.get(5) or 30
        self.vert = self.H > self.W
        self.tiles = tiles if self.vert else []
        self.bad, self.chin, self.none, self.checked, self.tried = [], [], [], 0, 0
        self.wtop: dict = {}  # film frame -> whole-frame head top (frame fraction, head_measure.head_top) or None (no face)
        self.tile_air: dict = {o["id"]: [] for o in self.tiles}
        self.tile_top: dict = {o["id"]: [] for o in self.tiles}

    def readable(self) -> bool: return self.cap.isOpened() and self.nframes > 0

    def whole(self, fi, fr, judge=True) -> bool:
        """head_check's whole-frame measurement of one picture: the head top into wtop; with judge (the sampled frames, not the
        head-top neighbours) also the side edges and the chin per frame. False = no face"""
        t, sw, sh = fi / self.fps, *self.size
        _, f = self.det.detect(cv2.resize(fr, (sw, sh)))
        if f is None or not len(f):
            self.wtop[fi] = None; return False
        q = max(f, key=lambda r: r[2] * r[3])
        x, y, w, h = q[:4] / [sw, sh, sw, sh]
        ht = head_measure.head_top(head_measure.row_face(q, 1 / sw, 1 / sh))
        self.wtop[fi] = None if ht is None else float(ht)
        if not judge: return True
        hx0, hx1 = x - 0.15 * w, x + w * 1.15
        if min(hx0, 1 - hx1) < 0.015:
            self.bad.append((round(t, 1), round(hx0, 3), round(self.wtop[fi] if self.wtop[fi] is not None else -1, 3), round(1 - hx1, 3)))
        # the whole-frame chin rule is not applied inside a tile
        if self.vert and not any(o["at"] <= t <= o["at"] + o["dur"] for o in self.tiles) and 1 - (y + h) < CHIN_AIR:
            self.chin.append((round(t, 1), round(float(1 - (y + h)) * 1920)))
        return True

    def in_tile(self, fi, fr, o: dict) -> None:
        """the face in the tall box of tile o; fr None = the frame could not be read"""
        face = None
        if fr is not None:
            # the tall box is in 1080x1920 output px: a test render (360x640) is cut at the same place scaled (detect_tile
            # resizes the region to its own inputs, so the result stays in output px)
            bx, by, bw, bh = head_measure.tall_box(o); kx, ky = self.W / 1080, self.H / 1920
            reg = fr[max(round(by * ky), 0):round((by + bh) * ky), max(round(bx * kx), 0):round((bx + bw) * kx)]
            face = head_measure.detect_tile(reg, o) if reg.size else None
        t = round(fi / self.fps, 2)
        self.tile_air[o["id"]].append((t, head_measure.face_air(face, o) if face else None))
        self.tile_top[o["id"]].append((t, head_measure.head_top(face) if face else None))

    def sample(self) -> None:
        """every sampled frame of the film, and every frame of a tile the plan was measured on"""
        self.size = (360, 640) if self.vert else (640, 360)
        self.det = cv2.FaceDetectorYN.create(str(Path(__file__).resolve().parent / "models" / "face_detection_yunet_2023mar.onnx"), "", self.size, 0.6)
        tile_at = {k: o for o in self.tiles for k in head_measure.tile_frames(o, self.fps)}
        frames = sorted({round(t * self.fps) for t in sample_times(self.nframes / self.fps, self.step, self.skip, self.dense)} | set(tile_at))
        for fi, fr in read(self.cap, frames):
            self.tried += 1
            if fr is not None:
                self.checked += 1
                if not self.whole(fi, fr): self.none.append(round(fi / self.fps, 1))
            if fi in tile_at: self.in_tile(fi, fr, tile_at[fi])
        self.cap.release()

    def head_tops(self) -> tuple[list, bool]:
        """[(second, worst 0.3 s mean)] of each stretch with the head too high, and True when a stretch was still growing. The head top is
        judged on 0.3 s runs, as the chin: a breaching frame's neighbours +-0.1 s (K frames) are measured when the grid did not
        sample them (the 1.5 s grid; the dense windows already have them), again for a breaching neighbour, then
        head_measure.run_worst on each chain of frames K apart (YuNet's landmarks jitter frame to frame like its box)"""
        K = max(round(tile_head.DENSE_STEP * self.fps), 1)
        capped = False
        for _ in range(ROUNDS):
            # neighbours inside a skipped card/b-roll are not the speaker's frame: never measured
            want = sorted({n for fi, x in self.wtop.items() if x is not None and x < head_measure.TOP_AIR for n in (fi - K, fi + K)
                           if 0 <= n < self.nframes and n not in self.wtop and not any(a <= n / self.fps <= b for a, b in self.skip)})
            if not want: break
            cap = cv2.VideoCapture(self.video)
            for fi, fr in read(cap, want):
                if fr is None: self.wtop[fi] = None
                else: self.whole(fi, fr, judge=False)
            cap.release()
        else:  # a breach over ROUNDS * K frames is still growing: no pass on a half-measured chain (code-2/ops-2)
            capped = True
            print(f"  head top: neighbour passes stopped after {ROUNDS} rounds ({ROUNDS * tile_head.DENSE_STEP:.0f} s of breach each way): FAIL")
        top, chain = [], []
        for fi in [*sorted(self.wtop), None]:
            if chain and (fi is None or fi != chain[-1] + K):
                worst = head_measure.run_worst([(n / self.fps, self.wtop[n]) for n in chain])
                if worst and worst[0] < head_measure.TOP_AIR: top.append((round(worst[1], 1), round(worst[0], 3)))
                chain = []
            if fi is not None: chain.append(fi)
        return top, capped

    def judge_tiles(self) -> tuple[list, list[str]]:
        """each tile's chin (into self.chin when too low) and head top: [(second, head top)] too high, the ids of the tiles without a face"""
        top, unmeasured = [], []
        for o in self.tiles:
            worst = head_measure.run_worst(self.tile_air[o["id"]])
            if worst is None:  # no face in the speaker's own tile is no pass (exit 2, as in tile_head.py)
                print(f"  tile {o['id']}: no face in the tile: chin not measured"); unmeasured.append(o["id"]); continue
            air, at = worst
            print(f"  tile {o['id']} ({o['at']:.1f}-{o['at'] + o['dur']:.1f} s): chin {air:.0f} px over the tile's bottom edge, worst 0.3 s at {at:.1f} s")
            print(head_measure.verdict_line("render", o, air, at))
            if air < head_measure.CHIN_AIR: self.chin.append((round(at, 1), round(air)))  # the same threshold as the HEADCHIN kind
            tt = head_measure.run_worst(self.tile_top[o["id"]])  # head_plan's TOP_EDGE rule on the render, the same head_top and run
            if tt:
                print(f"  tile {o['id']}: head top at y {tt[0]:.0f} of 1920, worst 0.3 s at {tt[1]:.1f} s (want >= {head_measure.TOP_EDGE:.0f})")
                if tt[0] < head_measure.TOP_EDGE: top.append((round(tt[1], 1), round(tt[0] / 1920, 3)))
        return top, unmeasured

    def report(self, top: list) -> None:
        wt = [(fi, x) for fi, x in self.wtop.items() if x is not None]
        if wt:
            fi, x = min(wt, key=lambda q: q[1])
            print(f"  head top (landmarks): lowest single frame {x:.3f} of the height at {fi / self.fps:.1f} s (want >= {head_measure.TOP_AIR})")
        print(f"C10 {self.video.split('/')[-1]}: sprawdzono {self.checked} klatek, głowa przy krawędzi: {len(self.bad) + len(top)}, brak twarzy: {len(self.none)}")
        for b in self.bad[:15]: print("  krawędź t={:.1f}s (lewo {:.3f}, góra {:.3f}, prawo {:.3f})".format(*b))
        for tp in top[:15]: print("  głowa przy górnej krawędzi t={:.1f}s: góra {:.3f} (średnia 0.3 s)".format(*tp))
        if self.chin: print(f"  broda przy dolnej krawędzi (< {CHIN_AIR * 1920:.0f} px): {len(self.chin)} klatek, t/px:", self.chin[:15])
        if self.none: print("  brak twarzy t=", self.none[:20])


def main(argv: list[str]) -> int:
    """a head cut by the frame edge fails the short (run_short.sh step head_check, phase A 2026-12-05: it only printed);
    frames with no face (b-roll, a card the EDL does not name) are listed, not failed. Nothing measured is no pass (pg-review
    2026-12-05, like music_check / loudness_check exit 2): no frame read outside full cards, or no face in any checked frame
    (a broken model or video), exits 2; a film that is full cards from start to end has nothing to check and passes"""
    video = argv[1]; edl_path = Path(argv[2]) if len(argv) > 2 and argv[2].endswith(".json") else None
    hc = HeadCheck(video, json.loads(edl_path.read_text()) if edl_path else None, edl_path.resolve().parent if edl_path else Path(), float(argv[3]) if len(argv) > 3 else 1.5)
    if not hc.readable():  # an unreadable video is no pass, whatever the EDL skips
        print(f"head_check: {video} could not be read: nothing measured"); return 2
    hc.sample()
    top, capped = hc.head_tops()
    in_tiles, unmeasured = hc.judge_tiles()
    top += in_tiles
    hc.report(top)
    if hc.checked == 0 and hc.tried:  # frames outside the full cards existed but none could be read
        print("head_check: no frame could be read: nothing measured"); return 2
    if hc.checked and len(hc.none) == hc.checked:
        print(f"head_check: no face in any of {hc.checked} checked frames: the detector or the video is broken"); return 2
    if hc.bad or hc.chin or top or capped: return 1
    if unmeasured:
        print(f"head_check: no face in split tile(s) {', '.join(unmeasured)}: nothing measured"); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
