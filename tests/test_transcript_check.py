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

    def test_content_cut_on_kamils_own_dated_words_passes_and_an_undated_or_empty_one_does_not(self):
        # the owner of the film may cut content himself: his words with a date, as cuts.py takes them
        W = words(INTRO, 0.0) + words(LOOP, 30.0)
        heard = lambda a, b: INTRO if a < 20 else LOOP
        ok = {"keeps": [[23, len(W) - 1]], "cuts": {"w0-22": "Kamil 2026-12-15: tak mozesz uciac"}}
        self.assertEqual(tc.problems(ok, W, heard, total_s=40.0), [])
        for why in ("Kamil: tak mozesz uciac", "Kamil 2026-12-15", "Kamil 2026-12-15:", "Kamil 2026-12-15: ok", "kamil 2026-12-15: tak mozesz uciac"):
            plan = {"keeps": [[23, len(W) - 1]], "cuts": {"w0-22": why}}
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


# written for this test, on the times of a real case (2026-12-14): whisper put the second go of "a rowery stoją zawsze przy lewej burcie"
# inside one word ("burcie", 77.10-79.20), so the words hold one copy while the audio holds two
TWO_GOES = [(70.52, 70.76, "Prom"), (70.76, 71.36, "odpływa"), (71.36, 71.54, "o"), (71.54, 71.96, "ósmej"),
            (72.64, 73.20, "rano."), (73.20, 73.76, "Samochody"), (73.76, 73.98, "wjeżdżają"), (73.98, 74.20, "od"),
            (74.20, 74.38, "strony"), (74.38, 74.96, "latarni,"), (75.08, 75.60, "a"), (75.60, 75.80, "rowery"),
            (75.80, 76.08, "stoją"), (76.08, 76.36, "zawsze"), (76.36, 76.62, "przy"), (76.62, 77.02, "lewej"),
            (77.10, 79.20, "burcie"), (79.20, 79.62, "i"), (79.62, 79.74, "wiąże"), (79.74, 80.14, "je"),
            (80.20, 80.78, "tam"), (80.78, 81.46, "załoga")]


def two_goes_heard(t0: float, t1: float) -> str:
    """what whisper hears there (74.9+2.3: the first go; 77.72+2.4: the second go and on)"""
    if t1 <= 75.1: return "Prom odpływa o ósmej rano. Samochody wjeżdżają od strony latarni,"  # the words kept before
    if t0 >= 79.0: return "i wiąże je tam załoga, linami z kosza"
    if t0 >= 77.5: return "A rowery stoją zawsze przy lewej burcie i wiąże je tam załoga"
    if t1 <= 77.8: return "A rowery stoją przy lewej burcie"
    return "A rowery stoją przy lewej burcie. A rowery stoją zawsze przy lewej burcie"


TWO_GOES_W = tuple({"offsets": {"from": round(a * 1000), "to": round(b * 1000)}, "text": " " + w} for a, b, w in TWO_GOES)


class MovedEdgeTest(unittest.TestCase):
    W = TWO_GOES_W

    def test_an_edge_onto_the_second_go_passes(self):
        self.assertEqual(tc.moved_edges([[0, 9], [10, 21, {"t0": 77.72}]], list(self.W), two_goes_heard), [])

    def test_an_edge_past_both_goes_fails(self):
        bad = tc.moved_edges([[0, 9], [10, 21, {"t0": 79.3}]], list(self.W), two_goes_heard)
        self.assertEqual(len(bad), 1)
        self.assertIn("does not say it again", bad[0])

    def test_a_moved_end_that_cuts_the_only_copy_fails(self):
        bad = tc.moved_edges([[0, 21, {"t1": 77.0}]], list(self.W),
                             lambda a, b: "burcie i wiąże je tam załoga" if a >= 76.9 else "a rowery stoją zawsze przy lewej")
        self.assertEqual(len(bad), 1)

    def test_an_edge_in_a_pause_is_not_a_cut(self):
        self.assertEqual(tc.moved_edges([[10, 21, {"t0": 75.3}]], list(self.W), lambda a, b: "" if b <= 75.4 else "x"), [])

    def test_the_other_go_kept_before_the_edge_passes(self):
        """the first go stays in the keep before, its second go is what the edge cuts"""
        hear = lambda a, b: "W naszej pracowni są dwa okna na północ," if a >= 3.0 and b <= 9.0 else (
            "światło jest równe" if a >= 9.0 else "W pracowni są dwa okna na północ,")
        Wx = [{"offsets": {"from": 0, "to": 3000}, "text": " W pracowni są dwa okna na północ,"},
              {"offsets": {"from": 3100, "to": 10000}, "text": " światło"}, {"offsets": {"from": 10000, "to": 10500}, "text": " jest"}]
        self.assertEqual(tc.moved_edges([[0, 0], [1, 2, {"t0": 9.0}]], Wx, hear), [])
        self.assertEqual(len(tc.moved_edges([[1, 2, {"t0": 9.0}]], Wx, hear)), 1)  # no keep before it: the only copy goes

    def test_a_broken_first_go_is_a_false_start(self):
        """'w tram-' heard as one word"""
        Wx = [{"offsets": {"from": 74160, "to": 74500}, "text": " W"}, {"offsets": {"from": 74500, "to": 76560}, "text": " tramwaju"}]
        self.assertEqual(tc.moved_edges([[0, 1, {"t0": 76.02}]], Wx, lambda a, b: "wtram" if b <= 76.1 else "w tramwaju numer dziewięć"), [])

    def test_silence_from_whisper_over_said_words_fails(self):
        self.assertEqual(len(tc.moved_edges([[0, 9], [10, 21, {"t0": 77.72}]], list(self.W), lambda a, b: "")), 1)

    def test_the_other_go_in_cut_audio_does_not_count(self):
        """the window after t0 stops at the keep's own end: a second go only in audio cut after it is no kept copy"""
        clipped = lambda a, b: "a" if a >= 77.5 and b <= 78.0 else two_goes_heard(a, b)  # 0.18 s of the second go = "a"
        bad = tc.moved_edges([[0, 9], [10, 16, {"t0": 77.72, "t1": 77.9}]], list(self.W), clipped)
        self.assertTrue(any("t0=77.72" in b for b in bad), bad)

    def test_problems_runs_it(self):
        plan = {"keeps": [[0, 9], [10, 21, {"t0": 79.3}]], "cuts": {}}
        self.assertTrue(any("moved edge" in p for p in tc.problems(plan, list(self.W), two_goes_heard, 0.0)))


# a moved edge whose first go differs from the second only by fillers loses no content
STUMBLE_A = "no więc to tylko a to jeszcze no i wtedy to"
KEPT_A = "no więc farba schnie dwie godziny a potem drugie malowanie"
STUMBLE_B = "czyli jeśli popada to"
KEPT_B = "jeśli popada dłużej zamknij okno od strony tarasu"


class LostContentTest(unittest.TestCase):
    def test_two_filler_stumbles_lose_nothing(self):
        self.assertEqual(tc.lost_content(tc.norm(STUMBLE_A), [tc.norm(KEPT_A)]), [])
        self.assertEqual(tc.lost_content(tc.norm(STUMBLE_B), [tc.norm(KEPT_B)]), [])

    def test_a_cut_nie_is_content(self):
        self.assertEqual(tc.lost_content(tc.norm("to nie działa"), [tc.norm("to działa")]), ["nie"])

    def test_another_content_word_is_lost(self):
        self.assertEqual(tc.lost_content(tc.norm("czyli jeśli popada to zadzwoń"), [tc.norm(KEPT_B)]), ["zadzwoń"])

    def test_one_content_word_with_no_pair_is_lost(self):
        self.assertEqual(tc.lost_content(tc.norm("czyli plik"), [tc.norm("no to tak")]), ["plik"])

    def test_inflection_matches_by_stem_and_counts(self):
        self.assertEqual(tc.lost_content(tc.norm("modelu modelu"), [tc.norm("dwa modele")]), ["modelu"])

    def test_an_edge_over_a_filler_stumble_passes_and_without_the_second_go_fails(self):
        Wx = [{"offsets": {"from": 52065, "to": 52585}, "text": " donice."},
              {"offsets": {"from": 52585, "to": 53385}, "text": " Jeśli"}, {"offsets": {"from": 52925, "to": 54305}, "text": " popada"},
              {"offsets": {"from": 55245, "to": 55525}, "text": " dłużej"}, {"offsets": {"from": 55525, "to": 56063}, "text": " zamknij"}]
        before = "na tarasie stoją leżaki i trzy donice"  # the keep before, up to 52.49
        hear = lambda a, b: before if b <= 52.6 else STUMBLE_B if b <= 54.0 else KEPT_B
        self.assertEqual(tc.moved_edges([[0, 0], [1, 4, {"t0": 53.98}]], Wx, hear), [])
        bad = tc.moved_edges([[0, 0], [1, 4, {"t0": 53.98}]], Wx,
                             lambda a, b: before if b <= 52.6 else STUMBLE_B if b <= 54.0 else "dłużej zamknij")
        self.assertTrue(bad and "'popada'" in bad[0], bad)


# retake_covered: the second take says the same how-to in other words (twin under SIM), every point of the cut take is mapped
# to the kept words that say it again
HOWTO_CUT = ("Najpierw mierzysz ścianę miarką i zaznaczasz ołówkiem punkt na wysokości oczu. "
             "Potem wiercisz otwór, wkładasz kołek i dokręcasz haczyk kluczem. "
             "Ciężkie lustro wymaga dwóch haczyków i poziomicy. "
             "Na koniec odkurz podłogę, bo pył roznosi się po mieszkaniu.")
HOWTO_KEPT = ("Wysokość wyznacza wzrok domowników, dlatego ołówkiem zaznaczasz punkt dopiero wtedy, gdy mierzysz ścianę od podłogi. "
              "Wiertło robi otwór, w otwór wchodzi kołek, w kołek haczyk, który dokręcasz do oporu. Przy lustrze haczyki są dwa, a poziomica "
              "pilnuje, żeby nie wisiało krzywo. Zbierz jeszcze pył z podłogi, zanim rozejdzie się po całym mieszkaniu.")


class RetakeCovered(unittest.TestCase):
    def setUp(self):
        self.W = words(HOWTO_CUT, 0.0) + words(HOWTO_KEPT, 40.0)
        self.n = len(HOWTO_CUT.split())
        self.heard = lambda a, b: HOWTO_CUT if a < 39 else HOWTO_KEPT

    def at(self, phrase: str) -> str:
        """w<x>-<y> of PHRASE in the kept take"""
        toks = [tc.norm(w["text"]) for w in self.W]
        want = tc.norm(phrase)
        for i in range(self.n, len(self.W) - len(want) + 1):
            if [t[0] if t else "" for t in toks[i:i + len(want)]] == want: return f"w{i}-{i + len(want) - 1}"
        raise AssertionError(f"{phrase!r} not in the kept take")

    def plan(self, points):
        return {"keeps": [[self.n, len(self.W) - 1]], "cuts": {f"w0-{self.n - 1}": "retake: the how-to said again"},
                "retake_covered": {f"w0-{self.n - 1}": points}}

    def points(self):
        return [{"quote": "mierzysz ścianę miarką i zaznaczasz ołówkiem punkt", "kept": self.at("ołówkiem zaznaczasz punkt dopiero wtedy, gdy mierzysz ścianę")},
                {"quote": "wiercisz otwór, wkładasz kołek i dokręcasz haczyk", "same": {"wiercisz": "wiertło"},
                 "kept": self.at("Wiertło robi otwór, w otwór wchodzi kołek, w kołek haczyk, który dokręcasz")},
                {"quote": "lustro wymaga dwóch haczyków i poziomicy", "kept": self.at("Przy lustrze haczyki są dwa, a poziomica pilnuje")},
                {"quote": "odkurz podłogę, bo pył", "same": {"odkurz": "zbierz"}, "kept": self.at("Zbierz jeszcze pył z podłogi")},
                {"quote": "roznosi się po mieszkaniu", "same": {"roznosi": "rozejdzie"}, "kept": self.at("rozejdzie się po całym mieszkaniu")}]

    def test_a_take_said_in_other_words_needs_a_map(self):  # without one it is "content said once"
        plan = {k: v for k, v in self.plan(self.points()).items() if k != "retake_covered"}
        bad = tc.problems(plan, self.W, self.heard, total_s=30.0)
        self.assertTrue(any("content said once" in b for b in bad), bad)

    def test_every_point_mapped_to_kept_words_passes(self):
        self.assertEqual(tc.problems(self.plan(self.points()), self.W, self.heard, total_s=30.0), [])

    def test_a_point_at_cut_words_fails(self):
        pts = self.points(); pts[2] = {**pts[2], "kept": "w30-36"}  # inside the cut take
        bad = tc.problems(self.plan(pts), self.W, self.heard, total_s=30.0)
        self.assertTrue(any("is not kept" in b for b in bad), bad)

    def test_a_missing_point_fails(self):
        pts = self.points()[:2]  # the sentence about the mirror has no point
        bad = tc.problems(self.plan(pts), self.W, self.heard, total_s=30.0)
        self.assertTrue(any("has no point" in b and "lustro" in b for b in bad), bad)

    def test_kept_words_that_say_something_else_fail(self):
        pts = self.points(); pts[0] = {**pts[0], "kept": self.at("żeby nie wisiało krzywo")}
        bad = tc.problems(self.plan(pts), self.W, self.heard, total_s=30.0)
        self.assertTrue(any("do not say it" in b for b in bad), bad)

    def test_a_synonym_not_in_the_kept_words_fails(self):
        pts = self.points(); pts[3] = {**pts[3], "same": {"odkurz": "umyj"}}
        bad = tc.problems(self.plan(pts), self.W, self.heard, total_s=30.0)
        self.assertTrue(any('"same"' in b for b in bad), bad)

    def test_one_word_quotes_on_the_whole_take_fail(self):
        whole = f"w{self.n}-{len(self.W) - 1}"
        pts = [{"quote": q, "kept": whole} for q in ("ścianę", "otwór", "lustro", "podłogę")]
        bad = tc.problems(self.plan(pts), self.W, self.heard, total_s=30.0)
        self.assertTrue(any(">= 2 content words" in b for b in bad), bad)

    def test_a_point_at_the_whole_take_fails(self):
        pts = self.points(); pts[0] = {**pts[0], "kept": f"w{self.n}-{len(self.W) - 1}"}
        bad = tc.problems(self.plan(pts), self.W, self.heard, total_s=30.0)
        self.assertTrue(any("point at the phrase" in b for b in bad), bad)

    def test_a_sentence_only_touched_by_a_point_fails(self):
        pts = self.points(); pts[0] = {"quote": "zaznaczasz ołówkiem", "kept": self.at("ołówkiem zaznaczasz")}
        bad = tc.problems(self.plan(pts), self.W, self.heard, total_s=30.0)
        self.assertTrue(any("has no point" in b and "Najpierw" in b for b in bad), bad)


if __name__ == "__main__":
    unittest.main()
