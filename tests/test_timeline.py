"""timeline: film times of seg_exact pieces are whole frames (film 2026-11-04: cards up to 287 ms off the words)"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import timeline as T

SEGS = [{"in": 0.0, "out": 1.01}, {"in": 5.0, "out": 6.02}, {"in": 9.0, "out": 9.5}]


class TimelineTest(unittest.TestCase):
    def test_exact_pieces_last_whole_frames(self):
        self.assertEqual([T.piece_frames(s) for s in SEGS], [30, 31, 15])
        self.assertAlmostEqual(T.piece_len(SEGS[1], True), 31 / 30)
        self.assertAlmostEqual(T.piece_len(SEGS[1], False), 1.02)

    def test_starts_and_total_add_the_film_lengths(self):
        self.assertEqual([round(x, 4) for x in T.starts(SEGS, True)], [0.0, 1.0, round(61 / 30, 4)])
        self.assertAlmostEqual(T.total(SEGS, True), 76 / 30)
        self.assertAlmostEqual(T.total(SEGS, False), 2.53)

    def test_src2out_maps_inside_between_and_after_pieces(self):
        self.assertAlmostEqual(T.src2out(5.5, SEGS, True), 1.0 + 0.5)  # inside piece 2
        self.assertAlmostEqual(T.src2out(3.0, SEGS, True), 1.0)  # in a cut gap: the next piece start
        self.assertAlmostEqual(T.src2out(1.01, SEGS, True), 1.0)  # past the frame-rounded end: clamped to the piece
        self.assertAlmostEqual(T.src2out(99, SEGS, True), 76 / 30)
        self.assertAlmostEqual(T.src2out(5.5, SEGS, False), 1.01 + 0.5)



class FilmCheckUsesTimelineTest(unittest.TestCase):  # film_check measured with raw piece lengths (up to 287 ms off on 2026-11-04)
    def test_src2out_follows_pieces_out_of_source_order(self):  # 2026-11-09 v5: promise moved before the problem
        segs = [{"in": 0.0, "out": 2.0}, {"in": 10.0, "out": 12.0}, {"in": 4.0, "out": 6.0}]  # film: 0-2, 10-12, 4-6
        self.assertAlmostEqual(T.src2out(11.0, segs, False), 3.0)
        self.assertAlmostEqual(T.src2out(5.0, segs, False), 5.0)  # was 2.0: every time before 10 s stuck to piece 2
        self.assertAlmostEqual(T.src2out(3.0, segs, False), 4.0)  # in a gap: the piece next in the source (4 s), film 4
        self.assertAlmostEqual(T.src2out(8.0, segs, False), 2.0)  # gap before 10 s: piece 2 starts at film 2
        self.assertAlmostEqual(T.src2out(99, segs, False), 6.0)

    def test_film_times_follow_whole_frame_pieces(self):
        import film_check
        segs = [{"in": 0.0, "out": 1.016, "zoom": 1.0}, {"in": 2.0, "out": 3.016, "zoom": {"a": 1.0, "b": 1.2, "t0": 0.5}},
                {"in": 4.0, "out": 5.0, "zoom": 1.3}]
        edl = {"segments": segs, "seg_exact": True}
        self.assertAlmostEqual(film_check.body_len(edl), T.total(segs, True))
        self.assertAlmostEqual(film_check.punches(edl)[0], 1.5)  # 1.016 s = 30 frames
        self.assertAlmostEqual(film_check.zoom_steps(edl)[0], 2.0)
        self.assertAlmostEqual(film_check.src2out(segs, 4.5, True), 2.5)
        self.assertAlmostEqual(film_check.body_len({"segments": segs}), 3.032)

    def test_a_punch_on_the_cut_counts_a_drift_does_not(self):  # 2026-11-08 s09: 2 of 3 punches opened their piece
        import film_check
        segs = [{"in": 0.0, "out": 1.0, "zoom": {"a": 1.0, "b": 1.2, "t0": 0.0, "t1": 0.3}},
                {"in": 2.0, "out": 6.0, "zoom": {"a": 1.0, "b": 1.15, "t0": 0.0, "t1": 4.0}},  # slow: a drift
                {"in": 7.0, "out": 11.0, "zoom": {"a": 1.0, "b": 1.05, "t0": 0.0, "t1": 4.0}}]
        self.assertEqual(film_check.punches({"segments": segs, "seg_exact": True}), [0.0])

    def test_covered_is_the_union_of_spans(self):
        import film_check
        self.assertAlmostEqual(film_check.covered([(5.7, 12.2), (13.8, 27.5), (27.5, 41.6), (40.0, 50.0)], 46.4), 6.5 + 32.6)

    def test_short_punch_is_judged_on_the_face_time(self):  # 2026-11-08 s09: 1 punch, 34 of 46 s under cards
        import film_check
        ovs = [{"at": 5.7, "dur": 6.5}, {"at": 13.8, "dur": 13.7}, {"at": 27.5, "dur": 14.1}]
        segs = [{"in": 0.0, "out": 46.4, "zoom": {"a": 1.0, "b": 1.12, "t0": 42.0, "t1": 42.3}}]
        f = film_check.Film.__new__(film_check.Film)  # only len and edl are read
        f.len, f.edl = 46.4, {"segments": segs, "overlays": ovs, "seg_exact": True}
        self.assertEqual(f.punches_per_face_min()[0], round(1 / ((46.4 - 34.3) / 60), 2))  # ~5 a face minute
        self.assertLess(f.punches_per_min(), 3)  # the old measure: 1.29 a film minute
        f.edl["overlays"] = [{**ovs[0], "zooms": [7.0, 9.0]}, *ovs[1:]]  # zooms inside a card: not on the face
        self.assertEqual(f.punches_per_face_min()[0], round(1 / ((46.4 - 34.3) / 60), 2))
        f.edl["overlays"] = [{"at": 0.0, "dur": 40.0}]
        self.assertEqual(f.punches_per_face_min()[0], 99.0)
        f.edl["overlays"] = ovs
        f.edl["segments"] = [{**segs[0], "zmax": 1.0}]  # the head fills the frame: no punch fits (2026-11-08 s17)
        v, why = f.punches_per_face_min()
        self.assertEqual(v, 99.0)  # 6.4 s of face: the card rules judge it
        self.assertIn("not judged", why)  # shown in the report, never a silent pass
        f.edl["segments"] = segs  # no zmax: face_track never limited the shot, it must carry punches
        self.assertEqual(f.punches_per_face_min()[0], round(1 / ((46.4 - 34.3) / 60), 2))


class ConcatListTest(unittest.TestCase):
    def test_list_has_each_exact_length_and_none_leaves_it_out(self):
        self.assertEqual(T.concat_list(["/a.mkv", "/b.mkv"], [44 / 30, None]), "file '/a.mkv'\nduration 1.466667\nfile '/b.mkv'\n")

    def test_bad_input_is_refused(self):
        with self.assertRaises(ValueError):
            T.concat_list(["/a.mkv"], [])
        with self.assertRaises(ValueError):
            T.concat_list(["/it's.mkv"], [1.0])


@unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
class ConcatKeepsFrameTimeTest(unittest.TestCase):
    """40 pieces of 44 frames in .mkv (assemble.py's head track): glued with the exact lengths every frame sits at k/30;
    the old list (no lengths) loses up to 0.7 ms a piece: the 2026-11-04 corner head ran 3+ frames before the voice"""

    def test_frames_stay_on_the_film_clock(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        piece = f"{d}/p.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=64x64:r=30", "-frames:v", "44", "-c:v", "libx264",
                        "-preset", "ultrafast", piece], check=True)
        files = [piece] * 40

        def last_pts(text):
            lst = f"{d}/l.txt"; Path(lst).write_text(text); out = f"{d}/o.mkv"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out], check=True)
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "json", out],
                               capture_output=True, text=True, check=True)
            return max(float(p["pts_time"]) for p in json.loads(r.stdout)["packets"])

        exact = (40 * 44 - 1) / 30
        self.assertAlmostEqual(last_pts(T.concat_list(files, [44 / 30] * 40)), exact, delta=0.002)
        self.assertGreater(abs(last_pts("".join(f"file '{f}'\n" for f in files)) - exact), 0.015)  # control: the old drift


class ExactSoundTest(unittest.TestCase):
    """a seg_exact piece of n frames carries exactly n * SR / FPS samples (long 2026-12-06: -t f"{d:.3f}" cut 16 samples
    off each x.xxx333 s piece, 33 ms by the end of the film, voice before the lips)"""
    def cut(self, n: int, t_out: str, trim: str) -> tuple[int, int]:
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        src, out = f"{d}/rec.mkv", f"{d}/p.mkv"  # a recording with picture and sound, cut the way assemble.py cuts a piece
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=64x64:r=30:d=12", "-f", "lavfi", "-i",
                        "sine=f=440:r=44100:d=12", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "pcm_s16le", src], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1.0000", "-i", src, "-t", t_out, "-vf", "setpts=PTS-STARTPTS", "-frames:v", str(n),
                        "-af", f"asetpts=PTS-STARTPTS,aresample={T.SOUND_SR},apad,{trim}", "-c:v", "libx264", "-preset", "ultrafast",
                        "-c:a", "pcm_s16le", "-ac", "1", out], check=True)
        r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries", "stream=nb_read_packets",
                            "-of", "csv=p=0", out], capture_output=True, text=True, check=True)
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-map", "0:a", "-c", "copy", "-f", "s16le", "-"], capture_output=True, check=True)
        return int(r.stdout.strip()), len(pcm.stdout) // 2

    def test_every_piece_has_its_frames_worth_of_samples(self):
        for n in (232, 230, 112, 1):  # 7.733333 s (lost 16 samples), 7.666667 s, 3.733333 s, one frame
            frames, samples = self.cut(n, *T.exact_sound(n))
            self.assertEqual((frames, samples), (n, n * 1600), n)

    def test_control_the_ms_clock_lost_samples(self):  # the old cut: -t f"{d:.3f}", atrim=0:{d:.6f}
        frames, samples = self.cut(232, f"{232 / 30:.3f}", f"atrim=0:{232 / 30:.6f}")
        self.assertEqual(frames, 232)
        self.assertEqual(232 * 1600 - samples, 16)


if __name__ == "__main__":
    unittest.main()
