"""music_check.py: the music is heard under the voice (2026-11-14 fragment: the bed sat 48 dB under it)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import music_check

SR = 16000


def tone(db: float, secs: float) -> np.ndarray:
    t = np.arange(int(secs * SR)) / SR
    return (10 ** (db / 20) * np.sqrt(2) * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


class MusicCheckTest(unittest.TestCase):
    def over(self, voice_db: float, bed_db: float) -> dict:
        return music_check.measure(tone(voice_db, 6), tone(bed_db, 6), SR)

    def test_a_bed_48_db_under_the_voice_is_not_heard(self):
        m = self.over(-16, -64)
        self.assertAlmostEqual(m["over"], 48, delta=0.5)
        self.assertIn("not heard", music_check.judge(m))

    def test_a_bed_20_db_under_the_voice_passes(self):
        self.assertEqual(music_check.judge(self.over(-16, -36)), "")

    def test_a_bed_close_to_the_voice_is_too_loud(self):
        self.assertIn("too loud", music_check.judge(self.over(-16, -24)))

    def test_short_range_is_quieter(self):  # Kamil 2026-12-24: "za glosno muzyke dajemy w shortach"
        lo, hi = music_check.SHORT_MIN_DB, music_check.SHORT_MAX_DB
        self.assertIn("too loud", music_check.judge(self.over(-16, -36), lo, hi))  # shorts made at -12: 20 dB
        self.assertEqual(music_check.judge(self.over(-16, -42), lo, hi), "")       # -18 music_db: about 26 dB
        self.assertIn("not heard", music_check.judge(self.over(-16, -50), lo, hi))  # 34 dB: hardly there

    def test_pauses_are_measured_apart_and_no_speech_is_named(self):
        voice = np.concatenate([tone(-16, 3), np.zeros(3 * SR, np.float32)])
        m = music_check.measure(voice, tone(-30, 6), SR)
        self.assertAlmostEqual(m["bed_pause"], -30, delta=0.5)
        self.assertEqual(music_check.judge(music_check.measure(np.zeros(SR, np.float32), tone(-30, 1), SR)), "no speech measured")



class JoinStepTest(unittest.TestCase):
    """Kamil 2026-12-14 (9:20 of the long): "jak muzyke zmieniasz to musi byc bramka co pilnuje poziomu glosnosci muzyki w tle" """

    def test_a_bed_louder_after_its_join_is_named(self):
        voice = tone(-18, 120)
        steps = music_check.join_steps(voice, np.concatenate([tone(-40, 60), tone(-33, 60)]), SR, [60.0])
        self.assertEqual(len(steps), 1); self.assertIn("jumps up 7.0 dB", steps[0]); self.assertIn("1:00.0", steps[0])
        self.assertIn("drops", music_check.join_steps(voice, np.concatenate([tone(-33, 60), tone(-40, 60)]), SR, [60.0])[0])

    def test_a_level_held_across_the_join_passes(self):
        voice = tone(-18, 120)
        self.assertEqual(music_check.join_steps(voice, np.concatenate([tone(-40, 60), tone(-38, 60)]), SR, [60.0]), [])
        self.assertEqual(music_check.join_steps(voice, tone(-40, 120), SR, []), [])  # a one-part bed has no join
        self.assertEqual(music_check.join_steps(voice, tone(-40, 120), SR, [118.0]), [])  # the film ends: nothing after it to compare


def film_levels() -> tuple[np.ndarray, np.ndarray]:
    """voice and bed level of every 0.3 s of a 20 min film, the shape of a dry run measured on 2026-12-14: the bed gone under 40 %
    of the words of the first nine minutes, one level after that, and one minute 8 dB under it from 17:30"""
    rng = np.random.default_rng(7)
    vd = np.where(rng.random(4100) < 0.8, -20.0, -60.0) + rng.normal(0, 2, 4100)  # speech with pauses
    bd = -44 + rng.normal(0, 1.5, 4100)
    bd[:1800][rng.random(1800) < 0.4] = -90.0
    bd[3500:3700] -= 8.0
    return vd, bd


def test_k136_a_bed_gone_for_minutes_is_named_though_the_median_passes():
    """K136 (NOTES_LOG 182, Kamil 2026-12-07 "nie slysze muzyki wcale ... staly poziom glosnosci muzyki"): on the median such a film
    sits in the range"""
    vd, bd = film_levels()
    speech = vd > music_check.SPEECH_DB
    assert music_check.MIN_DB < float(np.median(vd[speech] - bd[speech])) < music_check.MAX_DB
    bad = music_check.level_steps(vd, bd)
    assert any("leaves its level" in b for b in bad) and any("gone under his words" in b for b in bad)
    a, b = int(9.5 * 60 / 0.3), int(17 * 60 / 0.3)  # 9:30-17:00 the bed holds one level
    assert music_check.level_steps(vd[a:b], bd[a:b]) == []
    late = music_check.level_steps(vd[a:], bd[a:])  # the part at 17:30-18:30 sits 8 dB under it
    assert len(late) == 1 and "8:00 -52, 8:30 -52" in late[0]


def test_k136_one_level_passes_and_a_step_fails():
    rng = np.random.default_rng(1)
    vd = np.full(4000, -20.0)
    bd = -44 + rng.normal(0, 1.5, 4000)
    assert music_check.level_steps(vd, bd) == []
    bd[1000:1300] -= 9  # a block 9 dB down
    assert any("leaves its level" in b for b in music_check.level_steps(vd, bd))


class JoinsFileTest(unittest.TestCase):
    """make_beds.py writes the bed and its list of joins in one folder, assemble.py its audio graph in another (run_v4.sh)"""

    def run_main(self, d: str, bed_steps: bool, joins: bool) -> tuple[int, str]:
        beds, work = Path(d) / "beds_long", Path(d) / "long"
        beds.mkdir(); work.mkdir()
        if joins: (beds / "music.joins.json").write_text(json.dumps({"joins": [60.0]}))
        args = work / "assemble.audio.args.json"
        args.write_text(json.dumps({"audio": ["ffmpeg", "-i", str(work / "voice.wav"), "-i", str(beds / "music.wav"), "-filter_complex", "x"]}))
        bed = np.concatenate([tone(-40, 60), tone(-33 if bed_steps else -40, 60)])
        out = io.StringIO()
        with mock.patch.object(music_check.words_check, "stems", return_value=(tone(-18, 120), bed)), \
                mock.patch.object(music_check.words_check, "SR", SR), contextlib.redirect_stdout(out):
            return music_check.main([str(args)]), out.getvalue()

    def test_a_jump_at_a_join_stops_the_film(self):
        with tempfile.TemporaryDirectory() as d:
            rc, said = self.run_main(d, bed_steps=True, joins=True)
        self.assertEqual(rc, 1, said); self.assertIn("jumps up", said)

    def test_a_level_bed_passes_and_a_missing_list_is_said(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_main(d, bed_steps=False, joins=True)[0], 0)
        with tempfile.TemporaryDirectory() as d:
            rc, said = self.run_main(d, bed_steps=True, joins=False)
        self.assertEqual(rc, 0); self.assertIn("no list of joins", said)


if __name__ == "__main__":
    unittest.main()
