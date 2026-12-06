"""transcript_check: a long cuts only what the recording's audio proves is a mistake (Kamil 2026-12-06)."""
import unittest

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

    def test_norm_drops_punctuation_and_case(self):
        self.assertEqual(tc.norm("Nie mów mu, co myślisz."), ["nie", "mów", "mu", "co", "myślisz"])

    def test_no_recording_is_a_problem_not_a_pass(self):
        self.assertTrue(tc.check(__import__("pathlib").Path("/nonexistent"), {"words": "x.json"}))


if __name__ == "__main__":
    unittest.main()
