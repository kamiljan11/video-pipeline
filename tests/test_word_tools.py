"""words_check (lost words) and word_times (word starts on the voice): the pure parts, no whisper run.
Film 2026-11-04: "Przez" and "I" lost in the long; whisper word starts up to 1.07 s off the voice."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import word_times as T
import words_check as C


def _heard(f, build: str = "cpu"):
    """a fake _whisper_window from one that returns words: (words, build) or None"""
    def window(m, t0, d, backend=None):
        r = f(m, t0, d)
        return None if r is None else (r, build)
    return window


def w(text: str, s: int, e: int) -> dict:
    return {"offsets": {"from": s, "to": e}, "text": f" {text}"}


class WordsCheckTest(unittest.TestCase):
    EXP = C.norm("Dzisiaj muszę się przyznać. Przez długi czas wstydziłem się. I wtedy zmieniłem pytanie, już nie czy wypada")

    def test_sound_mode_fails_on_any_lost_word_inside_the_film(self):
        heard = [x for x in self.EXP if x not in ("przez", "i")]
        bad, _ = C.judge("sound", self.EXP, heard)
        self.assertEqual(len(bad), 2, bad)
        self.assertTrue(any("[[przez]]" in b for b in bad) and any("[[i]]" in b for b in bad), bad)

    def test_sound_mode_only_warns_at_the_film_edges(self):
        bad, warn = C.judge("sound", self.EXP, self.EXP[1:])
        self.assertEqual(bad, [])
        self.assertTrue(warn and "film edge" in warn[0])

    def test_cut_mode_tolerates_short_single_mishearings(self):
        heard = [x for x in self.EXP if x != "i"]
        self.assertEqual(C.judge("cut", self.EXP, heard)[0], [])  # "i" alone: WARN, whisper drops it by itself
        heard = [x for x in self.EXP if x != "przez"]
        self.assertTrue(C.judge("cut", self.EXP, heard)[0])  # a 5-letter word gone: FAIL
        heard = [x for x in self.EXP if x not in ("już", "nie")]
        self.assertTrue(C.judge("cut", self.EXP, heard)[0])  # 2 in a row: FAIL

    def test_identical_text_passes(self):
        self.assertEqual(C.judge("sound", self.EXP, list(self.EXP)), ([], []))

    def test_the_same_letters_split_another_way_is_not_lost(self):  # 2026-11-08 s04: "nie sprawdzone" heard "niesprawdzone"
        exp = C.norm("to jest kod nie sprawdzone i jest też napisane dalej")
        heard = C.norm("to jest kod niesprawdzone i jest też napisane dalej")
        self.assertEqual(C.judge("cut", exp, heard), ([], []))
        self.assertEqual(C.judge("cut", heard, exp), ([], []))  # and joined in the plan, split by whisper
        lost = C.norm("to jest kod sprawdzone i jest też napisane dalej")  # a real loss still fails
        self.assertTrue(C.judge("sound", exp, lost)[0])  # "nie" really gone inside the film: still a FAIL


class WordTimesTest(unittest.TestCase):
    def test_dtw_start_reads_the_first_real_token(self):
        item = {"tokens": [{"text": "[_BEG_]", "t_dtw": 0}, {"text": " Pr", "t_dtw": 932}, {"text": "ze", "t_dtw": 940}]}
        self.assertEqual(T.dtw_start_ms(item), 9320)
        self.assertIsNone(T.dtw_start_ms({"tokens": [{"text": " Pr", "t_dtw": -1}]}))

    def test_transfer_keeps_hand_fixed_text_and_takes_matching_starts(self):
        words = [w("Dzisiaj", 1000, 1400), w("Halloweenowo", 1600, 6480), w("muszę", 6500, 6800)]
        dtw = [w("dzisiaj", 1050, 1400), w("Halloween", 1700, 2300), w("owo", 2300, 2700), w("muszę", 2900, 3200)]
        moved = T.transfer(words, dtw)
        self.assertEqual([x["text"] for x in words], [" Dzisiaj", " Halloweenowo", " muszę"])  # text untouched
        self.assertEqual(words[0]["offsets"]["from"], 1050)
        self.assertEqual(words[1]["offsets"]["from"], 1600)  # no match: kept
        self.assertEqual(words[2]["offsets"]["from"], 6500)  # matched but 3.6 s away: another occurrence, kept
        self.assertEqual(moved, 1)

    def test_snap_moves_a_start_after_a_pause_onto_the_onset_only(self):
        words = [w("a", 1000, 1500), w("b", 2200, 2600), w("c", 2620, 2900)]
        n = T.snap(words, np.array([1.98, 2.64]))
        self.assertEqual(words[1]["offsets"]["from"], 1980)  # after a 0.7 s pause, onset 0.22 s earlier: snapped
        self.assertEqual(words[2]["offsets"]["from"], 2620)  # inside the phrase: left alone
        self.assertEqual(n, 1)

    def test_onsets_and_error_on_a_synthetic_voice(self):
        sr = 16000
        a = np.zeros(sr * 3, np.int16)
        for t0 in (0.5, 1.6):
            a[int(t0 * sr):int((t0 + 0.4) * sr)] = (8000 * np.sin(np.arange(int(0.4 * sr)) * 2 * np.pi * 200 / sr)).astype(np.int16)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "v.wav"
            with wave.open(str(f), "wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(a.tobytes())
            on = T.onsets(str(f))
            self.assertEqual([round(x, 2) for x in on], [0.5, 1.6])
            e = T.error([w("x", 700, 900), w("y", 1600, 1900)], on)
            self.assertEqual((e["n"], e["over_150ms_pct"]), (2, 50.0))




SEGS = ({"in": 10.0, "out": 12.0}, {"in": 20.0, "out": 22.0}, {"in": 30.0, "out": 31.0})  # film 0-2, 2-4, 4-5 s


class ConfirmKeptTest(unittest.TestCase):
    """cut mode confirms a word whisper did not hear against rough.mkv: speech at its film time = kept (WARN), silence or
    a source time outside every piece = still a problem (2026-11-08 long: 8 misheard names and fillers)"""

    def test_film_time_through_the_pieces(self):
        self.assertEqual(C.film_time(list(SEGS), 10.5), 0.5)
        self.assertEqual(C.film_time(list(SEGS), 21.0), 3.0)
        self.assertIsNone(C.film_time(list(SEGS), 15.0))  # cut out

    def test_a_word_starting_just_before_a_piece_counts_from_the_piece(self):  # v5 s04: "Claude" stamped 28 ms early
        self.assertEqual(C.film_time(list(SEGS), 19.9, C.WORD_LEAD), 2.0)
        self.assertIsNone(C.film_time(list(SEGS), 19.9))  # without the lead: as strict as before
        self.assertIsNone(C.film_time(list(SEGS), 19.8, C.WORD_LEAD))  # 0.2 s before: really cut out

    def test_token_times_follow_norm(self):
        words = [{"text": " Ala", "offsets": {"from": 10000, "to": 10300}}, {"text": " kamiljan.com", "offsets": {"from": 10400, "to": 11000}}]
        self.assertEqual(C.token_times({"keeps": [[0, 1]]}, words), [(10.0, 10.3), (10.4, 11.0), (10.4, 11.0)])

    def test_token_times_count_the_plan_word_fix_text(self):  # 2026-12-16: word_fix changed the token count
        words = [{"text": " Klod", "offsets": {"from": 10000, "to": 10300}}, {"text": " pisze", "offsets": {"from": 10400, "to": 11000}}]
        plan = {"keeps": [[0, 1]], "word_fix": {"0": [" Klod", " Claude Code"]}}
        self.assertEqual(C.token_times(plan, words), [(10.0, 10.3), (10.0, 10.3), (10.4, 11.0)])
        self.assertEqual(len(C.token_times(plan, words)), len(C.norm(" Claude Code pisze")))

    def test_the_build_and_the_check_read_a_repaired_word_the_same_way(self):
        """a word_fix row on a word style/terms.json rewrites: build_edl took the rewritten form, words_check the raw one, so no
        spelling of the row passed both (review 2026-12-24)"""
        words = [{"text": f" {t}", "offsets": {"from": 1000 + 500 * i, "to": 1400 + 500 * i}} for i, t in enumerate(("otwórz", "obsydianę", "teraz"))]
        for named in ("obsydianę", "Obsydiana"):
            plan = {"words": "rec.cw.json", "sil": "rec.sil", "src": "rec.mp4", "keeps": [[0, 2]], "edl_out": "edl.json", "word_fix": {"1": [named, " Dziennik Kasi"]}}
            with self.subTest(named), tempfile.TemporaryDirectory() as d:
                (Path(d) / "rec.cw.json").write_text(json.dumps({"transcription": words})); (Path(d) / "rec.sil").write_text("")
                (Path(d) / "plan.json").write_text(json.dumps(plan))
                r = subprocess.run([sys.executable, str(Path(C.__file__).parent / "build_edl.py"), "plan.json"], cwd=d, capture_output=True, text=True, check=False)
                self.assertEqual(r.returncode, 0, r.stderr)
                text = (Path(d) / "edl.txt").read_text()
            self.assertIn("otwórz Dziennik Kasi teraz", " ".join(text.split()))
            self.assertEqual(len(C.token_times(plan, words)), len(C.norm(text)))

    def test_token_times_read_a_keep_with_its_t0_t1_overrides(self):  # v5 long 2026-11-10: [w0, w1, {"t1": ...}] crashed
        words = [{"text": " Ala", "offsets": {"from": 10000, "to": 10300}}, {"text": " ma", "offsets": {"from": 10400, "to": 10600}}]
        self.assertEqual(C.token_times({"keeps": [[0, 0, {"t0": 9.9}], [1, 1]]}, words), [(10.0, 10.3), (10.4, 10.6)])

    def test_plan_mode_reads_the_plan_before_the_render(self):  # run_v4 preflight; v5 long crashed only after 50 min
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        words = [{"text": " Ala", "offsets": {"from": 10000, "to": 10300}}, {"text": " ma", "offsets": {"from": 10400, "to": 10600}},
                 {"text": " kota", "offsets": {"from": 10700, "to": 11000}}]
        (d / "x.cw.json").write_text(json.dumps({"transcription": words}), encoding="utf-8")
        (d / "plan_f.json").write_text(json.dumps({"words": "x.cw.json", "keeps": [[0, 1, {"t1": 10.65}], [2, 2]]}), encoding="utf-8")
        (d / "edl_f.json").write_text(json.dumps({"segments": [{"in": 9.9, "out": 10.65}, {"in": 10.7, "out": 11.1}]}), encoding="utf-8")
        (d / "edl_f.txt").write_text("Ala ma\nkota\n", encoding="utf-8")
        run = lambda: subprocess.run([sys.executable, str(Path(C.__file__)), "plan", str(d / "edl_f.txt")], capture_output=True, text=True, check=False)
        r = run()
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "words plan: 3 tokens timed, 2 pieces OK"), r.stderr)
        (d / "edl_f.txt").write_text("Ala ma kota i psa\n", encoding="utf-8")  # text that the plan does not time
        self.assertEqual(run().returncode, 1)
        (d / "plan_f.json").unlink()
        self.assertEqual(run().returncode, 1)

    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_speech_kept_silence_and_cut_out_stay(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        rough = f"{d}/rough.wav"  # film 0-2 s a loud tone (speech), 2-5 s silence
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=2", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                        "-filter_complex", "[1:a]atrim=0:3[s];[0:a][s]concat=n=2:v=0:a=1", rough], check=True)
        exp = ["aa", "bb", "cc", "dd"]
        times = [(10.2, 10.4), (10.8, 11.0), (20.5, 20.7), (15.0, 15.2)]  # bb in the tone, cc in the silence, dd cut out
        real = C.transcribe
        try:
            for gone, want in (("bb", "kept in the cut"), ("cc", "silence"), ("dd", "cut out")):
                C.transcribe = lambda m, g=gone: [w for w in exp if w != g]
                bad = [f"missing: {C.context(exp, exp.index(gone), 1)} | heard: -"]
                still, kept = C.confirm_kept(bad, exp, times, list(SEGS), rough)
                self.assertIn(want, (kept if gone == "bb" else still)[0], (gone, still, kept))
                self.assertEqual(len(still) + len(kept), 1)
        finally:
            C.transcribe = real

    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_a_word_stamped_early_in_a_pause_is_measured_to_its_end(self):  # 2026-12-07 long "roku" at 10.79 s
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        rough = f"{d}/rough.wav"  # film 0-0.5 s silence, 0.5-1.0 s a tone (the word said late), 1.0-5 s silence
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-f", "lavfi", "-i", "sine=f=300:d=0.5",
                        "-filter_complex", "[0:a]atrim=0:0.5[a];[0:a]atrim=0:4[b];[a][1:a][b]concat=n=3:v=0:a=1", rough], check=True)
        exp = ["aa", "bb", "cc"]
        real = C.transcribe
        try:
            C.transcribe = lambda m: ["aa", "cc"]
            bad = [f"missing: {C.context(exp, 1, 1)} | heard: -"]
            # bb stamped 10.0-10.95 s (film 0-0.95): its start sits in the pause, the tone comes 0.5 s later
            still, kept = C.confirm_kept(bad, exp, [(9.0, 9.5), (10.0, 10.95), (11.5, 11.7)], list(SEGS), rough)
            self.assertEqual((len(still), len(kept)), (0, 1), (still, kept))
            # the end held inside its piece: a span run past the piece's out-point measures only up to it
            self.assertEqual(C.piece_clamp(list(SEGS), 11.8, 15.0), 12.0)
            self.assertEqual(C.piece_clamp(list(SEGS), 15.0, 16.0), 15.0)
            # the same word with silence over its whole span stays a problem
            still, kept = C.confirm_kept(bad, exp, [(9.0, 9.5), (11.2, 11.6), (11.7, 11.9)], list(SEGS), rough)
            self.assertEqual(len(kept), 0); self.assertIn("silence", still[0])
        finally:
            C.transcribe = real

    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_no_measurement_is_a_problem_not_a_fake_level(self):  # ffmpeg failed: never "silence at -99 dB"
        self.assertIsNone(C.mean_db("/nonexistent/rough.mkv", 1.0, 0.5))
        exp = ["aa", "bb"]
        real = C.transcribe
        try:
            C.transcribe = lambda m: ["aa"]
            still, kept = C.confirm_kept([f"missing: {C.context(exp, 1, 1)} | heard: -"], exp, [(10.2, 10.4), (10.8, 11.0)],
                                         list(SEGS), "/nonexistent/rough.mkv")
        finally:
            C.transcribe = real
        self.assertEqual(kept, [])
        self.assertIn("not measured", still[0])


class ConfirmAudibleTest(unittest.TestCase):
    """sound mode confirms a word whisper heard in the cut but not in the film against assemble's own audio graph
    rendered as voice and bed stems (2026-11-08 s02 "no" 20 dB over the music, s04 English words 24 dB: mishearings)"""

    def test_locate_spans_the_shared_words_around_the_gap(self):
        plan = ["coś", "jest", "nie", "tak", "no", "to", "zatrzymuje"]
        times = [(10.0 + 0.3 * k, 10.2 + 0.3 * k) for k in range(len(plan))]  # all inside piece 1 (film 0-2 s)
        heard_cut = ["coś", "jest", "nie", "tak", "mhm", "to", "zatrzymuje"]  # whisper's words of the cut, misheard
        span = C.locate(heard_cut, 4, 1, plan, times, list(SEGS))
        assert span is not None
        self.assertAlmostEqual(span[0], 0.9); self.assertAlmostEqual(span[1], 1.5 + 0.3)  # "tak" start .. "to" start
        self.assertIsNone(C.locate(heard_cut, 0, 1, plan, times, list(SEGS)))  # nothing shared before it
        self.assertIsNone(C.locate(heard_cut, 4, 1, plan, times[:-1], list(SEGS)))  # tokens do not line up

    def test_locate_steps_over_a_neighbour_the_cut_took_out(self):
        # 2026-11-14 long, 640 s: the word next to the gap started just outside its piece -> "no place on the timeline"
        plan = ["coś", "jest", "nie", "tak", "no", "to", "zatrzymuje"]
        times = [(10.0 + 0.3 * k, 10.2 + 0.3 * k) for k in range(len(plan))]
        times[3] = (15.0, 15.2)  # "tak" sits between the pieces: no film time
        heard_cut = ["coś", "jest", "nie", "tak", "mhm", "to", "zatrzymuje"]
        span = C.locate(heard_cut, 4, 1, plan, times, list(SEGS))
        assert span is not None
        self.assertAlmostEqual(span[0], 0.6); self.assertAlmostEqual(span[1], 1.5 + 0.3)  # "nie" start .. "to" start

    def test_voice_over_bed_reads_speech_windows_only(self):
        sr = C.SR; t = np.arange(3 * sr) / sr
        voice = np.where((t > 1) & (t < 2), 0.3 * np.sin(2 * np.pi * 200 * t), 0.0).astype(np.float32)
        quiet, loud = (0.003 * np.sin(2 * np.pi * 900 * t)).astype(np.float32), (0.3 * np.sin(2 * np.pi * 900 * t)).astype(np.float32)
        clear, masked = C.voice_over_bed(voice, quiet, 1.0, 2.0), C.voice_over_bed(voice, loud, 1.0, 2.0)
        assert clear is not None and masked is not None
        self.assertGreater(clear, C.MASK_DB); self.assertLess(masked, C.MASK_DB)
        self.assertIsNone(C.voice_over_bed(voice, quiet, 2.2, 2.9))  # no speech there

    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_a_word_under_loud_music_stays_a_problem(self):
        d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d)
        mk = lambda name, src: subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", src, str(d / name)], check=True)
        mk("rough.wav", "sine=f=200:d=5"); mk("sfx.wav", "anullsrc=r=44100:cl=mono:d=5")
        exp = ["aa", "bb", "cc", "dd", "ee", "ff", "gg"]
        plan_toks, times = exp, [(10.0 + 0.25 * k, 10.2 + 0.25 * k) for k in range(len(exp))]
        loc = {"toks": plan_toks, "times": times, "segments": list(SEGS)}
        bad = [f"missing: {C.context(exp, 3, 1)} | heard: -"]
        heard = [x for x in exp if x != "dd"]
        for music_db, want in (("-30dB", "whisper did not hear it"), ("0dB", "music within")):
            mk(f"music{music_db}.wav", "sine=f=900:d=5")
            graph = (f"[0:a]asplit=2[vm][vsc];[1:a]volume={music_db}[mu];[mu][vsc]sidechaincompress=threshold=0.5:ratio=1.1[mud];"
                     "[2:a]anull[sx];[vm][mud][sx]amix=inputs=3:normalize=0:duration=first,alimiter=limit=0.89[a]")
            args = d / "assemble.audio.args.json"
            args.write_text(json.dumps({"audio": ["ffmpeg", "-v", "error", "-y", "-i", str(d / "rough.wav"), "-i",
                                                  str(d / f"music{music_db}.wav"), "-i", str(d / "sfx.wav"),
                                                  "-filter_complex", graph, "-map", "[a]", str(d / "out.m4a")]}))
            still, kept = C.confirm_audible(bad, exp, heard, loc, args)
            self.assertIn(want, (kept or still)[0], (music_db, still, kept))
            self.assertEqual(len(still) + len(kept), 1)

    def test_reheard_takes_a_word_from_any_of_the_films_windows(self):
        # whole long 2026-11-14: "no" at 230 s lost in the film's first window, heard in one starting 1.5 s earlier
        real, ar, calls = C._whisper_window, ["a", "b"], []
        def window(m, t0, d):
            calls.append((m, t0))
            if "rough" in m: return ["a", "x", "b"]
            return ["a", "b"] if len([c for c in calls if "film" in c[0]]) < 3 else ["a", "x", "b"]
        try:
            C._whisper_window = _heard(window)
            self.assertIn("heard in the film", C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0) or "")
            self.assertEqual(len({t for m, t in calls if "film" in m}), 3)  # three different starts
        finally:
            C._whisper_window = real

    def test_reheard_asks_the_film_for_what_the_cuts_window_hears(self):
        # "haczyk co ja lubię ...": the cut's window has 2 of the 3 missing words, the film's the same 2 -> named, listen
        real, ar = C._whisper_window, ["a", "b"]
        try:
            C._whisper_window = _heard(lambda m, t0, d: ["a", "x", "y", "b"] if "rough" in m else ["a", "y", "x", "q", "b"])
            why = C.reheard(["x", "y", "z"], ar, "rough.mkv", "film.mp4", 10.0, 12.0) or ""
            self.assertIn("2 of the 3 words, the cut's own 2; not in the film's: z", why)
            C._whisper_window = _heard(lambda m, t0, d: ["a", "x", "y", "b"] if "rough" in m else ["a", "x", "q", "b"])
            self.assertFalse(C.reheard(["x", "y", "z"], ar, "rough.mkv", "film.mp4", 10.0, 12.0))  # the film hears fewer than the cut
            gone = [f"w{k}" for k in range(20)]  # a long gap: 2 of 20 may be misheard in the film, 3 may not
            C._whisper_window = _heard(lambda m, t0, d: ["a", *gone, "b"] if "rough" in m else ["a", *gone[2:], "b"])
            self.assertIn("18 of the 20 words", C.reheard(gone, ar, "rough.mkv", "film.mp4", 10.0, 12.0) or "")
            C._whisper_window = _heard(lambda m, t0, d: ["a", *gone, "b"] if "rough" in m else ["a", *gone[3:], "b"])
            self.assertFalse(C.reheard(gone, ar, "rough.mkv", "film.mp4", 10.0, 12.0))
        finally:
            C._whisper_window = real

    def test_reheard_compares_the_same_short_window(self):
        real = C._whisper_window
        ar = ["a", "b"]  # the words around the gap
        try:
            C._whisper_window = _heard(lambda m, t0, d: ["a", "b"])
            self.assertIn("missing in both", C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0) or "")  # the same: named, Kamil listens
            C._whisper_window = _heard(lambda m, t0, d: ["a", "x", "b"] if "rough" in m else ["a", "b"])
            self.assertFalse(C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0))  # gone in the film's window too
            C._whisper_window = _heard(lambda m, t0, d: ["a", "x", "b"] if "rough" in m else ["a", "x", "b", "c"])
            self.assertIn("heard in the film", C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0) or "")  # the word is heard in the film
            C._whisper_window = _heard(lambda m, t0, d: ["q", "r"])
            self.assertFalse(C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0))  # same text, wrong place: no proof
            C._whisper_window = _heard(lambda m, t0, d: ["a", "x", "b"])
            self.assertIn("heard in the film", C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0) or "")  # the same and the word is there: heard, not "missing in both"
            C._whisper_window = _heard(lambda m, t0, d: ["a", "k", "b"] if "rough" in m else ["a", "q", "b"])
            self.assertFalse(C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0))  # neither window has it and they differ: 0 against 0 is no proof
            C._whisper_window = _heard(lambda m, t0, d: None)
            self.assertFalse(C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0))  # no whisper: stays a problem
        finally:
            C._whisper_window = real

    def test_reheard_never_mixes_whisper_builds(self):
        # the GPU falls back to the CPU between the cut's window and the film's: the whole check again on the CPU (ADR-0032)
        real, ar, asked = C._whisper_window, ["a", "b"], []
        def window(m, t0, d, backend=None):
            asked.append((m, backend))
            if backend == "cpu": return (["a", "x", "b"], "cpu")
            return (["a", "x", "b"], "gpu") if "rough" in m else (["a", "b"], "cpu")  # the film's window fell back
        try:
            C._whisper_window = window
            self.assertIn("heard in the film", C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0) or "")
            self.assertEqual(asked[2:4], [("rough.mkv", "cpu"), ("film.mp4", "cpu")])
            C._whisper_window = lambda m, t0, d, backend=None: (["a", "x", "b"], "gpu" if "rough" in m else "cpu")
            self.assertIsNone(C.reheard(["x"], ar, "rough.mkv", "film.mp4", 10.0, 12.0, "cpu"))  # pinned and still mixed: no proof
        finally:
            C._whisper_window = real

    def test_rehearing_stops_at_the_budget(self):  # each re-hearing = 2 whisper passes: many flags fail fast, not stall the night
        saved = {k: getattr(C, k) for k in ("stems", "voice_over_bed", "locate", "reheard", "REHEAR_MAX")}
        calls = []
        try:
            C.stems = lambda a: (np.zeros(10, np.float32), np.zeros(10, np.float32))
            C.voice_over_bed = lambda v, b, t0, t1: 5.0  # under MASK_DB: only a re-hearing could clear it
            C.locate = lambda *a, **k: (1.0, 2.0)
            C.reheard = lambda *a: calls.append(a) or "heard in the film's short window"
            C.REHEAR_MAX = 1
            exp = ["aa", "bb", "cc", "dd", "ee", "ff", "gg", "hh", "ii", "jj", "kk"]
            heard = [x for x in exp if x not in ("cc", "ii")]
            bad = [f"missing: {C.context(exp, 2, 1)} | heard: -", f"missing: {C.context(exp, 8, 1)} | heard: -"]
            still, kept = C.confirm_audible(bad, exp, heard, {"toks": exp, "times": [], "segments": []}, Path("x.json"), "rough.mkv", "film.mp4")
        finally:
            for k, v in saved.items(): setattr(C, k, v)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(kept), 1); self.assertEqual(len(still), 1)
        self.assertIn("not re-heard", still[0])

    def test_no_stems_keeps_the_problem(self):
        bad = ["missing: a b c [[dd]] e f g | heard: -"]
        self.assertEqual(C.confirm_audible(bad, [], [], {}, Path("/nonexistent/assemble.audio.args.json")), (bad, []))


class ChunkJsonTest(unittest.TestCase):
    """chunked_whisper resume: whisper-cli -ojf writes <chunk>.wav.json; the resume check looked only for <chunk>.json, so a
    restarted run sent every chunk to whisper again (2026-11-22, podcast: 50 of 68 chunks redone)"""

    def test_finds_the_wav_json_that_whisper_writes_and_the_old_name(self):
        with tempfile.TemporaryDirectory() as t:
            wav = f"{t}/003_96.154.wav"
            self.assertIsNone(T.chunk_json(wav))
            Path(wav[:-4] + ".json").write_text("{}")
            self.assertEqual(T.chunk_json(wav), Path(wav[:-4] + ".json"))
            Path(wav + ".json").write_text("{}")
            self.assertEqual(T.chunk_json(wav), Path(wav + ".json"))  # the whisper-cli name wins over the old one



class VoiceEnds(unittest.TestCase):
    """whisper's ends clamped to start + 40 ms (2026-12-15; the times as measured, the words invented)"""
    WORDS = ((140, 180, " trzy"), (440, 480, " puszki"), (700, 740, " i"), (840, 880, " dwa"),
             (1020, 1060, " wałki"), (1200, 1240, " na"), (1480, 1860, " ścianę."),
             (2305, 2400, " Cennik"), (2720, 2760, " farb"), (3780, 4540, " stoi:"),
             (4770, 8370, " example.com/paint"))
    SIL = ((4.381562, 4.711563), (5.950563, 6.409938))

    def words(self):
        return [{"offsets": {"from": a, "to": b}, "text": t} for a, b, t in self.WORDS]

    def test_a_word_ends_where_the_next_one_starts(self):
        w = self.words(); T.voice_ends(w, self.SIL)
        self.assertEqual(w[0]["offsets"]["to"], 440)  # "trzy" 40 ms -> 300 ms
        self.assertFalse([x["text"] for x in w if x["offsets"]["to"] - x["offsets"]["from"] <= 50])

    def test_a_silence_ends_the_word_and_whispers_longer_end_stays(self):
        w = self.words(); T.voice_ends(w, self.SIL)
        self.assertEqual(w[9]["offsets"]["to"], 4540)  # silence 4.38 starts before whisper's end: whisper's end stays
        self.assertEqual(w[10]["offsets"]["to"], 8370)  # a word longer than its voice keeps its length (edges C15 reads it)

    def test_a_pause_stays_a_pause_for_snap(self):
        w = [{"offsets": {"from": 1000, "to": 1040}, "text": " a"}, {"offsets": {"from": 2000, "to": 2040}, "text": " b"}]
        T.voice_ends(w, [(1.30, 1.95)])
        self.assertEqual(w[0]["offsets"]["to"], 1300)  # ends at the silence, not at the next word


if __name__ == "__main__":
    unittest.main()


class WhisperLoopTest(unittest.TestCase):  # dry7 2026-11-23: "także to jest bardzo ważna kwestia" x1382, 7 passages swallowed
    def test_a_looped_phrase_is_named_and_real_repeats_are_not(self):
        loop = ["także", "to", "jest", "bardzo", "ważna", "kwestia"] * 30
        self.assertIn("x", C.looped(["a", "b"] + loop + ["c"]))
        self.assertEqual(C.looped(["tak", "tak", "tak", "no", "i", "tak", "tak", "tak"] * 3), "")

    def test_a_loop_is_heard_again_without_the_text_context(self):
        calls: list[bool] = []

        def fake(media, timeout=7200, backend=None, context=True):
            calls.append(context)
            return (["także", "to", "jest", "bardzo", "ważna", "kwestia"] * 30 if context else ["dobre", "słowa"]), backend or "cpu"
        real = C._whisper
        try:
            C._whisper = fake
            with tempfile.TemporaryDirectory() as d:
                m = Path(d) / "f.mp4"; m.write_bytes(b"x")
                self.assertEqual(C.transcribe(str(m)), ["dobre", "słowa"])
                self.assertEqual(calls, [True, False])
                self.assertEqual(C.transcribe(str(m)), ["dobre", "słowa"])  # the cache keeps the clean hearing
                self.assertEqual(calls, [True, False])
        finally:
            C._whisper = real
