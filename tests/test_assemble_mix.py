"""assemble.py: the progress bar fills with the film time, music_duck reaches sidechaincompress, edl_guard checks it.

  python3 -m unittest tests.test_assemble_mix   (needs ffmpeg; about 10 s)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import edl_guard  # after the path insert: the scripts are not a package
import ingest_check

W, H, DUR = 320, 180, 2.0


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


class AssembleMixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="assemble-mix-"))
        cls.src = cls.tmp / "src.mp4"
        ffmpeg("-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r=30:d={DUR}", "-f", "lavfi", "-i", f"sine=f=220:d={DUR}",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(cls.src))
        ffmpeg("-f", "lavfi", "-i", f"sine=f=440:d={DUR + 1}", "-ac", "2", str(cls.tmp / "music.wav"))
        ffmpeg("-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={DUR + 1}", str(cls.tmp / "sfx.wav"))

    def render(self, **keys) -> Path:
        out = Path(tempfile.mkdtemp(dir=self.tmp))
        edl = {"sources": {"A": str(self.src)}, "segments": [{"src": "A", "in": 0.0, "out": DUR}], "w": W, "h": H,
               "src_w": W, "src_h": H, "out_name": "final.mp4", "seg_exact": True, **keys}
        self.assertEqual(edl_guard.problems(edl), [])
        (out / "edl.json").write_text(json.dumps(edl))
        r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(out / "edl.json"), str(out)],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return out / "final.mp4"

    def bar_px(self, video: Path, t: float) -> int:
        """lit pixels in the middle row of the bottom 8 px at time t"""
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1",
                              "-vf", f"crop={W}:1:0:{H - 4},format=gray", "-f", "rawvideo", "-"],
                             capture_output=True, check=True).stdout
        return sum(1 for b in raw if b > 60)

    def test_progress_fill_grows_with_time(self):
        v = self.render(progress="fill")
        widths = [self.bar_px(v, t) for t in (0.5, 1.0, 1.5)]
        for got, want in zip(widths, (W * 0.25, W * 0.5, W * 0.75)):
            self.assertAlmostEqual(got, want, delta=W * 0.06, msg=widths)

    def test_progress_true_is_the_old_full_bar(self):  # kept for old EDLs (test_pipeline_compat)
        v = self.render(progress=True)
        self.assertEqual([self.bar_px(v, t) for t in (0.5, 1.5)], [W, W])

    def test_no_progress_key_no_bar(self):
        self.assertEqual(self.bar_px(self.render(), 1.5), 0)

    def music_db_under_voice(self, **duck) -> float:
        """level of the 440 Hz music under the 220 Hz voice in the final mix (dBFS RMS)"""
        v = self.render(music=str(self.tmp / "music.wav"), sfx=str(self.tmp / "sfx.wav"), music_db=-12, **duck)
        r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-ss", "0.5", "-t", "1", "-i", str(v), "-af",
                            "bandpass=f=440:width_type=q:w=8,bandpass=f=440:width_type=q:w=8,astats=measure_overall=RMS_level:measure_perchannel=none",
                            "-f", "null", "-"], capture_output=True, text=True, check=True)
        return float(r.stderr.rsplit("RMS level dB:", 1)[1].split()[0])

    def test_music_duck_reaches_the_sidechain(self):
        none = self.music_db_under_voice(music_duck={"ratio": 1})  # ratio 1 = no ducking
        hard = self.music_db_under_voice(music_duck={"threshold": 0.001, "ratio": 20})
        default = self.music_db_under_voice()  # 0.015 / 6
        self.assertGreater(none - hard, 10, (none, default, hard))
        self.assertGreater(none - default, 3, (none, default, hard))
        self.assertGreater(default - hard, 1, (none, default, hard))

    def sfx_db_under_voice(self, **duck) -> float:
        """level of a 660 Hz SFX bed under the 220 Hz voice in the final mix (dBFS RMS)"""
        sfx = self.tmp / "sfx_tone.wav"
        if not sfx.exists():
            ffmpeg("-f", "lavfi", "-i", f"sine=f=660:d={DUR + 1}", "-ac", "2", str(sfx))
        v = self.render(music=str(self.tmp / "music.wav"), sfx=str(sfx), music_db=-40, **duck)
        r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-ss", "0.5", "-t", "1", "-i", str(v), "-af",
                            "bandpass=f=660:width_type=q:w=8,bandpass=f=660:width_type=q:w=8,astats=measure_overall=RMS_level:measure_perchannel=none",
                            "-f", "null", "-"], capture_output=True, text=True, check=True)
        return float(r.stderr.rsplit("RMS level dB:", 1)[1].split()[0])

    def test_sfx_dip_under_the_voice(self):  # 2026-11-04 long 443 s: a chapter riser covered a sentence
        """a plan's sfx_duck still dips the SFX under the voice; by default they are not ducked (2026-12-14: the duck took
        ~12 dB off every sound while he spoke, S7 heard 56 % vs 100 % without it; a sound over his words now fails
        sfx_audible REL_MAX instead)"""
        none = self.sfx_db_under_voice(sfx_duck={"ratio": 1})
        ducked = self.sfx_db_under_voice(sfx_duck={"threshold": 0.015, "ratio": 6})
        default = self.sfx_db_under_voice()
        self.assertGreater(none - ducked, 6, (none, ducked))
        self.assertAlmostEqual(none, default, delta=0.5)

    def test_music_dips_lower_the_music_in_their_window_only(self):
        """a dip rides the music down inside [t0, t1] (dB measured at the 440 Hz music), not outside it"""
        def level(t0: float, dips) -> float:
            v = self.render(music=str(self.tmp / "music.wav"), sfx=str(self.tmp / "sfx.wav"), music_db=-12,
                            music_duck={"ratio": 1}, **({"music_dips": dips} if dips else {}))
            r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-ss", f"{t0}", "-t", "0.4", "-i", str(v), "-af",
                                "bandpass=f=440:width_type=q:w=8,bandpass=f=440:width_type=q:w=8,astats=measure_overall=RMS_level:measure_perchannel=none",
                                "-f", "null", "-"], capture_output=True, text=True, check=True)
            return float(r.stderr.rsplit("RMS level dB:", 1)[1].split()[0])
        dips = [[0.5, 1.5, -10]]
        self.assertAlmostEqual(level(0.8, None) - level(0.8, dips), 10, delta=1.5)  # inside, past both ramps
        self.assertAlmostEqual(level(1.7, None), level(1.7, dips), delta=0.5)       # outside: untouched

    def test_guard_checks_music_dips(self):
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        for bad in ([[1, 1.2, -8]], [[1, 2, 3]], [[1, 2]], "x", [[-1, 2, -8]]):
            self.assertTrue(any("music_dips" in p for p in edl_guard.problems({**base, "music_dips": bad})), bad)
        self.assertFalse(any("music_dips" in p for p in edl_guard.problems({**base, "music_dips": [[1, 2, -8]]})))
        # overlapping windows multiply in the chained volume filters, touching ones pump the music up between them
        for bad in ([[1, 2, -8], [1.5, 2.5, -8]], [[1, 2, -8], [1, 2, -8]], [[3, 4, -8], [1, 2, -8]], [[1, 2, -8], [2.1, 3, -8]]):
            self.assertTrue(any("music_dips" in p for p in edl_guard.problems({**base, "music_dips": bad})), bad)
        self.assertFalse(any("music_dips" in p for p in edl_guard.problems({**base, "music_dips": [[1, 2, -8], [2.2, 3, -4]]})))

    def test_merge_dips_joins_overlapping_and_touching_windows_with_the_deeper_db(self):
        m = edl_guard.merge_dips
        self.assertEqual(m([[0.01, 0.64, -16]] * 10), [[0.01, 0.64, -16]])               # duplicates: one window, not -160 dB
        self.assertEqual(m([[1.5, 2.5, -4], [1, 2, -8]]), [[1, 2.5, -8]])                # overlap: union, deepest dip
        self.assertEqual(m([[1, 2, -6], [2.15, 3, -9]]), [[1, 3, -9]])                    # 0.15 s apart < 2 ramps: joined
        self.assertEqual(m([[1, 2, -6], [2.2, 3, -9]]), [[1, 2, -6], [2.2, 3, -9]])     # 2 ramps apart: kept apart
        self.assertEqual(m("x"), "x")                                                      # bad input left for dips_ok
        merged = m([[0.01, 0.64, -16]] * 3 + [[70.47, 71.15, -6], [71.08, 71.81, -8], [183.66, 184.27, -4], [182.72, 183.65, -6]])
        self.assertTrue(edl_guard.dips_ok(merged), merged)

    def test_music_dips_follow_music_offset_of_a_preview_slice(self):
        """a slice reads the bed with -ss music_offset: a dip at film 1.5-2.5 s lands at 0.5-1.5 s of the slice"""
        def level(t0: float, dips) -> float:
            v = self.render(music=str(self.tmp / "music.wav"), sfx=str(self.tmp / "sfx.wav"), music_db=-12, music_offset=1.0,
                            music_duck={"ratio": 1}, **({"music_dips": dips} if dips else {}))
            r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-ss", f"{t0}", "-t", "0.4", "-i", str(v), "-af",
                                "bandpass=f=440:width_type=q:w=8,bandpass=f=440:width_type=q:w=8,astats=measure_overall=RMS_level:measure_perchannel=none",
                                "-f", "null", "-"], capture_output=True, text=True, check=True)
            return float(r.stderr.rsplit("RMS level dB:", 1)[1].split()[0])
        dips = [[1.5, 2.5, -10]]
        self.assertAlmostEqual(level(0.8, None) - level(0.8, dips), 10, delta=1.5)

    def test_guard_refuses_bad_sfx_duck(self):
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        self.assertTrue(any("sfx_duck" in p for p in edl_guard.problems({**base, "sfx_duck": {"ratio": 0.5}})))
        self.assertFalse(any("sfx_duck" in p for p in edl_guard.problems({**base, "sfx_duck": {"threshold": 0.02, "ratio": 4}})))

    def test_segment_cache_follows_face_target_y(self):
        """a re-render into the same folder after a face_target_y change cuts the segments again (not the old head line)"""
        out = Path(tempfile.mkdtemp(dir=self.tmp))
        names = []
        for ty in (0.35, 0.55, 0.35):
            edl = {"sources": {"A": str(self.src)}, "segments": [{"src": "A", "in": 0.0, "out": DUR, "zoom": 1.3, "face": [0.5, 0.5]}],
                   "w": 180, "h": 320, "src_w": W, "src_h": H, "vertical": True, "face_target_y": ty, "out_name": "final.mp4"}
            self.assertEqual(edl_guard.problems(edl), [])
            (out / "edl.json").write_text(json.dumps(edl))
            r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(out / "edl.json"), str(out)],
                               capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            names.append((out / "concat.txt").read_text())
        self.assertNotEqual(names[0], names[1])
        self.assertEqual(names[0], names[2])  # same value: the cache still works
        self.assertEqual(len(list((out / "segs").glob("*.mkv"))), 2)

    def test_without_face_target_y_segment_names_stay_as_before(self):  # old EDLs keep their cached segments
        # deliberate breaks: "_sx" (2026-12-06, timeline.exact_sound: exact pieces cut before it lost sound samples) and
        # "_s<key>" (2026-12-09: the recording's content; a changed recording under the same path kept its old pieces)
        names = [p.name for p in (self.render().parent / "segs").glob("*.mkv")]
        key = ingest_check.content_key(self.src)[:8]
        self.assertEqual(names, [f"0000_0.000_2.000_1.0__x_sx_s{key}.mkv"])

    def test_a_changed_recording_is_cut_again_and_dry_pieces_serve_the_full_render(self):
        """B 2026-12-09: pieces keyed by the recording's content; a dry run cuts them at full quality for the full render"""
        out = Path(tempfile.mkdtemp(dir=self.tmp))
        rec = out / "rec.mp4"; rec.write_bytes(self.src.read_bytes())
        edl = {"sources": {"A": str(rec)}, "segments": [{"src": "A", "in": 0.0, "out": DUR}], "w": W, "h": H,
               "src_w": W, "src_h": H, "out_name": "final.mp4", "seg_exact": True}
        (out / "edl.json").write_text(json.dumps(edl))

        def run(*flags):
            r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(out / "edl.json"), str(out), *flags],
                               capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            return sorted(p.name for p in (out / "segs").glob("*.mkv"))
        dry = run("--dry")
        self.assertEqual(run(), dry)                       # the full render joins the dry run's pieces, cuts nothing
        self.assertEqual(run("--proxy"), dry)             # a panel preview takes the full-quality piece there is
        # the recording repaired in place (ingest_check.py repair, same path): its own pieces, not the old one
        ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r=30:d={DUR}", "-f", "lavfi", "-i", f"sine=f=330:d={DUR}",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(rec))
        prev = run("--proxy")
        self.assertEqual(len(prev), 2)                    # no full piece of this recording yet: a quick "_pv" one
        self.assertTrue(any(n.endswith("_pv.mkv") for n in prev))
        self.assertEqual(len(run()), 3)                   # the full render never joins the "_pv" piece: it cuts its own

    def test_cards_are_read_with_few_threads_and_a_short_queue(self):
        """every card input carries CARD_IN (the defaults buffered a frame per core per card: 66 GB on a 21-min long)"""
        card = self.tmp / "card.mov"
        if not card.exists():
            ffmpeg("-f", "lavfi", "-i", f"color=c=red@0.5:s={W}x{H}:r=30:d=0.6,format=yuva444p10le", "-c:v", "prores_ks",
                   "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(card))
        v = self.render(overlays=[{"at": 0.2, "dur": 0.6, "file": str(card)}, {"at": 1.0, "dur": 0.6, "file": str(card)}])
        args = json.loads((v.parent / "assemble.args.json").read_text())
        cards = [i for i, a in enumerate(args) if a == "-i" and args[i + 1] == str(card)]
        self.assertEqual(len(cards), 2)
        for i in cards:
            self.assertEqual(args[i - 6:i - 2], ["-threads", "2", "-thread_queue_size", "4"], args[i - 6:i + 2])
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(v), "-frames:v", "1", "-vf",
                              f"format=rgb24,crop=1:1:{W // 2}:{H // 2}", "-f", "rawvideo", "-"],
                             capture_output=True, check=True).stdout
        self.assertGreater(raw[0], 60, list(raw))  # the half-transparent red card is in the picture

    def test_duck_mix_is_a_floor_under_the_voice(self):
        hard = self.music_db_under_voice(music_duck={"threshold": 0.001, "ratio": 20})
        floor = self.music_db_under_voice(music_duck={"threshold": 0.001, "ratio": 20, "mix": 0.75})
        none = self.music_db_under_voice(music_duck={"ratio": 1})
        self.assertAlmostEqual(none - floor, 12, delta=2.5, msg=(none, floor, hard))  # a quarter of the undipped music = -12 dB
        self.assertGreater(floor - hard, 5, (none, floor, hard))

    def test_sfx_duck_mix_reaches_the_sfx_sidechain(self):
        out = self.render(music=str(self.tmp / "music.wav"), sfx=str(self.tmp / "sfx.wav"), sfx_duck={"threshold": 0.004, "ratio": 6, "mix": 0.7})
        graph = json.loads((out.parent / "assemble.audio.args.json").read_text())["audio"]
        sx = next(p for p in graph[graph.index("-filter_complex") + 1].split(";") if p.endswith("[sx]"))
        self.assertIn("threshold=0.004:ratio=6", sx); self.assertIn("mix=0.7", sx)
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        self.assertTrue(any("sfx_duck" in p for p in edl_guard.problems({**base, "sfx_duck": {"mix": 2}})))

    def test_voice_clean_feeds_the_cleaned_voice_to_the_mix(self):
        exe = self.tmp / "deep-filter"  # stands in for DeepFilterNet: the voice 20 dB down
        exe.write_text('#!/bin/sh\nmkdir -p "$3" && ffmpeg -v error -y -i "$4" -af volume=0.1 "$3/$(basename "$4")"\n'); exe.chmod(0o755)
        def voice_db(**keys):
            v = self.render(audio="anull", **keys)
            r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", str(v), "-af", "astats=measure_overall=RMS_level:measure_perchannel=none",
                                "-f", "null", "-"], capture_output=True, text=True, check=True)
            return float(r.stderr.rsplit("RMS level dB:", 1)[1].split()[0])
        os.environ["VP_DEEP_FILTER"] = str(exe); self.addCleanup(os.environ.pop, "VP_DEEP_FILTER", None)
        self.assertAlmostEqual(voice_db() - voice_db(voice_clean="dfn", mic_raw="raw test tone, cleaner under test"), 20, delta=1.5)

    def test_guard_refuses_bad_music_duck(self):
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        for bad in ({"threshold": 0}, {"threshold": 0.0001}, {"threshold": 2}, {"ratio": 0.5}, {"ratio": 30}, {"ratio": "6"}, {"knee": 2},
                    {"ratio": True}, {"mix": 1.5}, {"mix": -0.1}, {"mix": "0.8"}, [0.05, 2.5], "0.05", None):
            with self.subTest(bad=bad):
                self.assertTrue(any("music_duck" in p for p in edl_guard.problems({**base, "music_duck": bad})))
        for ok in ({"threshold": 0.05, "ratio": 2.5}, {"threshold": edl_guard.DUCK_MIN_THRESHOLD}, {"threshold": 0.004, "ratio": 8, "mix": 0.8}, {}):
            self.assertEqual(edl_guard.problems({**base, "music_duck": ok}), [], ok)

    def test_build_edl_refuses_them_at_plan_time(self):
        for key, bad in (("progress", "Fill"), ("music_duck", {"threshold": 0})):
            with self.subTest(key=key):
                d = Path(tempfile.mkdtemp(dir=self.tmp))
                (d / "rec.cw.json").write_text(json.dumps({"transcription": [{"offsets": {"from": 1000, "to": 1500}, "text": " a"}]}))
                (d / "rec.sil").write_text("")
                (d / "plan.json").write_text(json.dumps({"words": "rec.cw.json", "sil": "rec.sil", "src": "rec.mp4",
                                                         "keeps": [[0, 0]], "edl_out": "edl.json", key: bad}))
                r = subprocess.run([sys.executable, str(ROOT / "build_edl.py"), "plan.json"], cwd=d, capture_output=True,
                                   text=True, check=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(f"{key}:", r.stderr)

    def test_guard_progress_values(self):
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        for ok in (True, False, "fill"):
            self.assertEqual(edl_guard.problems({**base, "progress": ok}), [], ok)
        for bad in ("Fill", "true", 1.5, None):
            with self.subTest(bad=bad):
                self.assertTrue(any("progress" in p for p in edl_guard.problems({**base, "progress": bad})))

    def test_guard_head_track_values(self):  # 1 or "yes" would silently give the old window from the zoomed picture
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        for ok in (True, False):
            self.assertEqual(edl_guard.problems({**base, "head_track": ok}), [], ok)
        for bad in (1, "yes", None):
            with self.subTest(bad=bad):
                self.assertTrue(any("head_track" in p for p in edl_guard.problems({**base, "head_track": bad})))


class LoudnormStampTest(unittest.TestCase):
    """shorts 2026-11-10: loudnorm stamped its last ~3 s (look-ahead flush) 35 ms late over a rough.mkv joined from pieces
    of uneven length; the AAC encoder filled the jump with one 56 ms packet and av_check failed every short"""

    def test_pieces_of_uneven_length_keep_the_sound_gapless(self):
        import av_check  # after the path insert: the scripts are not a package
        tmp = Path(tempfile.mkdtemp(prefix="assemble-loudnorm-"))
        src = tmp / "src.mp4"
        ffmpeg("-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r=30:d=10", "-f", "lavfi",
               "-i", "sine=f=220:d=10,volume='0.5+0.4*sin(2*PI*t*3)':eval=frame",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src))
        cuts = [(0.0, 1.013), (1.4, 3.67), (3.9, 4.811), (5.0, 8.807), (8.9, 9.9)]
        edl = {"sources": {"A": str(src)}, "segments": [{"src": "A", "in": a, "out": b} for a, b in cuts], "w": W, "h": H,
               "src_w": W, "src_h": H, "out_name": "final.mp4", "seg_exact": True}
        self.assertEqual(edl_guard.problems(edl), [])
        (tmp / "edl.json").write_text(json.dumps(edl))
        r = subprocess.run([sys.executable, str(ROOT / "assemble.py"), str(tmp / "edl.json"), str(tmp)],
                           capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertEqual(av_check.check(str(tmp / "final.mp4")), [])


if __name__ == "__main__":
    unittest.main()
