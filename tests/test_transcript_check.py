"""transcript_check: a long cuts only what the recording's audio proves is a mistake (Kamil 2026-12-06)."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import transcript_check as tc


def words(text: str, t0: float, step: float = 0.5) -> list[dict]:
    return [{"offsets": {"from": int((t0 + i * step) * 1000), "to": int((t0 + i * step + 0.4) * 1000)}, "text": w}
            for i, w in enumerate(text.split())]


INTRO = "AI skasowało przedsiębiorcy bazę danych a potem napisało mu że nie da się jej odzyskać a dało się to historia z lipca"
LOOP = "a u mnie kiedy AI kończy ważną zmianę w programie ocenia ją drugie AI to tak jakbyś zupełnie od nowa zaczął rozmowę"


class TranscriptCheck(unittest.TestCase):
    def plan(self, W, keep_from):
        return {"keeps": [[keep_from, len(W) - 1]], "cuts": {f"w0-{keep_from - 1}": "retake: take 1 of the later words"}}

    def test_a_transcript_from_another_place_fails(self):
        # the 2026-12-06 long: the words at 0 s were a copy of later words, the audio there was the intro
        W = words(LOOP, 0.0) + words(LOOP, 30.0)
        heard = lambda a, b: INTRO if a < 20 else LOOP
        bad = tc.problems(self.plan(W, 23), W, heard, total_s=40.0)
        self.assertTrue(any("not what the recording says" in b for b in bad), bad)

    def test_a_real_retake_with_its_twin_kept_passes(self):
        W = words(LOOP, 0.0) + words(LOOP, 30.0)
        self.assertEqual(tc.problems(self.plan(W, 23), W, lambda a, b: LOOP, total_s=40.0), [])

    def test_a_keep_with_its_live_end_is_read(self):  # 2026-12-06: [w0, w1, {"t1"}] raised "too many values to unpack"
        W = words(LOOP, 0.0) + words(LOOP, 30.0)
        plan = {**self.plan(W, 23), "keeps": [[23, len(W) - 1, {"t1": 99.0}]]}
        self.assertEqual(tc.problems(plan, W, lambda a, b: LOOP, total_s=40.0), [])  # read as the keep it is, no ValueError

    def test_content_said_once_cut_as_retake_fails(self):
        W = words(INTRO, 0.0) + words(LOOP, 30.0)
        heard = lambda a, b: INTRO if a < 20 else LOOP
        bad = tc.problems(self.plan(W, 23), W, heard, total_s=40.0)
        self.assertTrue(any("content said once" in b for b in bad), bad)

    def test_short_cuts_are_left_to_the_other_checks(self):
        W = words(INTRO, 0.0)
        plan = {"keeps": [[3, len(W) - 1]], "cuts": {"w0-2": "false start: x x x x x"}}
        self.assertEqual(tc.problems(plan, W, lambda a, b: "zupełnie coś innego " * 5, total_s=10.0), [])

    def test_a_sample_window_catches_a_kept_misplaced_part(self):
        W = words(LOOP, 0.0)
        bad = tc.problems({"keeps": [[0, len(W) - 1]], "cuts": {}}, W, lambda a, b: INTRO, total_s=25.0)
        self.assertTrue(any(b.startswith("sample 0-20") for b in bad), bad)

    def test_a_long_cut_without_a_named_mistake_fails(self):
        # Kamil 2026-12-06: a long cuts only fails and repeats, never content ("tresc jest dobrze napisana")
        W = words(INTRO, 0.0) + words(LOOP, 30.0)
        heard = lambda a, b: INTRO if a < 20 else LOOP
        for why in ("too long", "", "filler: he talks around it"):
            plan = {"keeps": [[23, len(W) - 1]], "cuts": {"w0-22": why} if why else {}}
            bad = tc.problems(plan, W, heard, total_s=40.0)
            self.assertTrue(any("no mistake named" in b for b in bad), (why, bad))

    def test_a_named_slip_heard_in_the_recording_passes(self):
        W = words(INTRO, 0.0) + words(LOOP, 30.0)
        plan = {"keeps": [[23, len(W) - 1]], "cuts": {"w0-22": "slip: a garbled sentence he drops"}}
        self.assertEqual(tc.problems(plan, W, lambda a, b: INTRO if a < 20 else LOOP, total_s=40.0), [])

    def test_a_sample_with_speech_in_the_words_but_silence_heard_fails(self):
        W = words(LOOP, 0.0)
        bad = tc.problems({"keeps": [[0, len(W) - 1]], "cuts": {}}, W, lambda a, b: "", total_s=25.0)
        self.assertTrue(any("gives 0 word(s)" in b for b in bad), bad)

    def test_whisper_hear_caches_by_window_and_survives_a_cut_cache(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "rec.mp4"; src.write_bytes(b"x"); cache = Path(d) / "c.json"; cache.write_text('{"src": "x", "hea')
            calls = []

            def fake_whisper(args, **kw):
                calls.append(kw.get("timeout")); Path(args[args.index("-of") + 1] + ".txt").write_text(" Nie mów mu")
                return subprocess.CompletedProcess(args, 0), "cpu"
            with mock.patch.object(tc.subprocess, "run") as ff, mock.patch("whisper_bin.run", side_effect=fake_whisper):
                hear = tc.whisper_hear(src, cache)
                self.assertEqual(hear(0, 5), " Nie mów mu"); self.assertEqual(hear(0, 5), " Nie mów mu")
            self.assertEqual(len(calls), 1); self.assertEqual(calls[0], tc.TIMEOUT_WHISPER_S)
            self.assertEqual(ff.call_args.kwargs["timeout"], tc.TIMEOUT_CUT_S)
            self.assertIn("0.00-5.00", json.loads(cache.read_text())["heard"])

    def test_a_tool_failure_is_a_named_problem_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "rec.mp4").write_bytes(b"x"); (Path(d) / "w.json").write_text('{"transcription": []}')
            with mock.patch.object(tc.subprocess, "check_output", side_effect=subprocess.TimeoutExpired("ffprobe", 1)):
                bad = tc.check(Path(d), {"src": "rec.mp4", "words": "w.json"})
            self.assertEqual(len(bad), 1); self.assertIn("could not be heard (TimeoutExpired", bad[0])

    def test_norm_drops_punctuation_and_case(self):
        self.assertEqual(tc.norm("Nie mów mu, co myślisz."), ["nie", "mów", "mu", "co", "myślisz"])

    def test_no_recording_is_a_problem_not_a_pass(self):
        self.assertTrue(tc.check(Path("/nonexistent"), {"words": "x.json"}))


if __name__ == "__main__":
    unittest.main()
