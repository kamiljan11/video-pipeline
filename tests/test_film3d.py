"""film3d/: the parts that decide whether a film is good, each fed with a good case and the fault it exists for."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from film3d import captions, clock, make_film, mix, sounds, voice
from film3d import picture_gates as gates
from film3d.wav import SR, decode, write

WARP = [[0.0, 0.0], [1.0, 1.0], [5.0, 3.0], [7.0, 3.0], [9.0, 6.0]]


class Clock(unittest.TestCase):
    def test_there_and_back(self):
        for real, written in ((0.5, 0.5), (3.0, 2.0), (8.0, 4.5), (20.0, 6.0)):
            self.assertAlmostEqual(clock.to_written(real, WARP), written)
        self.assertAlmostEqual(clock.to_real(2.0, WARP), 3.0)

    def test_an_event_in_a_held_picture_sounds_when_the_hold_starts(self):
        self.assertAlmostEqual(clock.to_real(3.0, WARP), 5.0)

    def test_a_hold_is_not_a_speed(self):
        self.assertEqual([round(s, 2) for s in clock.speeds(WARP)], [1.0, 0.5, 1.5])

    def test_plate_frames_stay_on_the_plate(self):
        got = clock.plate_frames(12.0, 10, 60, WARP)
        self.assertEqual((len(got), got[0], got[-1], max(got)), (120, 1, 60, 60))

    def test_the_browser_uses_the_same_map(self):
        code = (f"const window = globalThis; {(ROOT / 'film3d' / 'film.js').read_text()}\n"
                f"const w = {json.dumps(WARP)}; console.log(JSON.stringify([...Array(100).keys()].map(k => [Film.toWritten(k / 10, w), Film.toReal(k / 15, w)])))")
        got = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True, timeout=60).stdout)
        for k, (written, real) in enumerate(got):
            self.assertAlmostEqual(written, clock.to_written(k / 10, WARP))
            self.assertAlmostEqual(real, clock.to_real(k / 15, WARP))


def said(text, start=0.0, end=4.0, heard=True):
    return [{**w, "heard": heard, "hum": False} for w in voice.spread(text, start, end)]


class Voice(unittest.TestCase):
    def test_a_voice_that_does_not_fit_is_refused_not_sped_up(self):
        with self.assertRaisesRegex(voice.NoFit, "shorten the text"):
            voice.lay_out([4.0, 4.0], 8.0)

    def test_spare_time_goes_into_the_pauses(self):
        a, b, c = voice.lay_out([2.0, 2.0, 2.0], 8.0)
        self.assertEqual(a, voice.LEAD)
        self.assertAlmostEqual(b - a, c - b)
        self.assertGreater(b - a, 2.0 + voice.GAP)

    def test_words_take_the_times_at_which_they_were_heard(self):
        got = voice.align(said("The boat is late", heard=False), [(0.5, 0.7, "the"), (0.8, 1.2, "boats"), (2.0, 2.4, "late.")])
        self.assertEqual([w["heard"] for w in got], [True, True, False, True])
        self.assertEqual((got[1]["from"], got[3]["from"]), (0.8, 2.0))
        self.assertLessEqual(got[2]["from"], 2.0)

    def test_a_word_never_starts_before_its_beat(self):
        got = voice.align(said("Every night", 3.8, 5.0, heard=False), [(2.9, 4.2, "Every"), (4.3, 4.8, "night")])
        self.assertEqual(got[0]["from"], 3.8)

    def test_a_dropped_piece_of_text_is_named(self):
        words = said("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty")
        self.assertEqual(voice.missing_words(words), [])
        for w in words[5:8]:
            w["heard"] = False
        self.assertEqual(voice.missing_words(words), ["not heard: 'six seven eight'"])
        for w in words[10:12]:
            w["heard"] = False
        self.assertIn("only 15 of 20", voice.missing_words(words)[0])

    def test_only_the_hummed_beats_are_left_out_of_listening(self):
        words = [*({**w, "hum": True} for w in said("one two three", 0, 2, heard=False)), *said("four five six", 3, 5, heard=False)]
        got = voice.hear(words, [(3.1, 3.4, "four"), (3.5, 3.9, "five"), (4.0, 4.4, "six")])
        self.assertEqual(([w["heard"] for w in got], voice.missing_words(got)), ([False] * 3 + [True] * 3, []))
        self.assertEqual(voice.missing_words(voice.hear(words, []))[1], "not heard: 'four five six'")

    def test_silence_is_not_a_take(self):
        with self.assertRaisesRegex(ValueError, "silent"):
            voice.trim(np.zeros(SR))

    def test_a_missing_voice_program_is_named(self):
        with self.assertRaisesRegex(ValueError, "'no-such-voice' is not installed"):
            voice.speak({"engine": "command", "command": ["no-such-voice", "{out}"]}, "hello", 0, ROOT)


def moment(t, caption="", cards=(), y=0.55, lines=1, texts=()):
    return {"t": t, "caption": caption, "captionY": y if caption else None, "captionLines": lines if caption else 0,  "cards": list(cards), "texts": list(texts)}


def box(name, x0=200, y0=300, x1=800, y1=400, font=60):
    return {"id": name, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "font": font, "opacity": 1, "words": [["word", x0, y0, x1, y1]]}


class Captions(unittest.TestCase):
    def test_pieces_keep_the_limits_and_never_cross_a_sentence(self):
        words = said("Tonight the boat is late. So the extraordinarily patient lamp keeps turning, and turning.", 0, 8)
        got = captions.pieces(words)
        self.assertEqual([w for p in got for w in p["words"]], words)
        for p in got:
            text = " ".join(w["word"] for w in p["words"])
            self.assertLessEqual(len(p["words"]), captions.MAX_WORDS)
            self.assertLessEqual(len(text), captions.MAX_CHARS)
            self.assertIsNone(re.search(r"[.,]\s", text))
        self.assertNotIn("late.", [" ".join(w["word"] for w in p["words"]) for p in got])

    def rules(self, frames, words=()):
        return [p.split(":")[0] for p in captions.problems(frames, list(words))]

    def test_a_good_screen_passes(self):
        words = said("the boat", 0, 1)
        self.assertEqual(self.rules([moment(k / 10, "the boat", texts=[box("caption")]) for k in range(10)], words), [])

    def test_a_card_can_carry_the_words_instead(self):
        self.assertEqual(self.rules([moment(k / 10, cards=["The boat!"]) for k in range(10)], said("the boat", 0, 1)), [])

    def test_every_fault_is_found(self):
        cases = {
            "unread": ([moment(k / 10) for k in range(10)], said("the boat", 0, 1)),
            "level": ([moment(0, "a"), moment(0.1, "a", y=0.60)], ()),
            "band": ([moment(0, "a", y=0.9)], ()),
            "lines": ([moment(0, "a long one", lines=2)], ()),
            "twice": ([moment(0, "the boat", cards=["The boat is late"])], ()),
            "margin": ([moment(0, texts=[box("title", x0=20)])], ()),
            "small": ([moment(0, texts=[box("title", font=18)])], ()),
            "overlap": ([moment(0, texts=[box("title"), box("log", y0=390, y1=500)])], ()),
        }
        for rule, (frames, words) in cases.items():
            with self.subTest(rule):
                self.assertEqual(self.rules(frames, words), [rule])


TABLE = {"click": {"role": "click", "db": -8, "align": "onset", "class": "main", "limit": 2, "min_gap": 0.1},
         "whoosh": {"role": "swoosh", "db": -8, "align": "peak", "class": "main", "limit": 3},
         "key": {"role": "keytick", "db": -12, "align": "onset", "class": "side", "limit": 9}}


class Sounds(unittest.TestCase):
    """the gate is asked about a real mix: a hum as the voice, effects laid over it"""

    def setUp(self):
        self.library = sounds.Library("synth")
        self.voice = np.zeros(8 * SR)
        hum = 0.6 * voice.trim(voice.murmur("a voice that speaks for a while"))
        self.voice[SR:SR + len(hum)] = hum
        self.events = [[0.5, "click", "a key"], [5.0, "whoosh", "a page"]]

    def judge(self, change=None, events=None, track_change=None):
        placed, _ = sounds.plan(self.events, TABLE, [], self.library)
        track = sounds.lay(placed, self.library, len(self.voice))
        if track_change:
            track = track_change(track)
        if change:
            placed = change(placed)
        return " | ".join(sounds.check(events or self.events, TABLE, placed, track, self.voice + track, self.library))

    def test_a_good_mix_passes_and_sits_on_its_events(self):
        self.assertEqual(self.judge(), "")

    def test_a_late_track_is_measured_in_the_mix(self):
        placed, _ = sounds.plan(self.events, TABLE, [], self.library)
        track = sounds.lay(placed, self.library, len(self.voice))
        late = np.r_[np.zeros(int(0.08 * SR)), track][:len(track)]
        self.assertIn("+80 ms off its event", " | ".join(sounds.check(self.events, TABLE, placed, track, self.voice + late, self.library)))

    def test_a_moved_sound_is_found(self):
        def move(placed):
            placed[0]["start"] += SR // 5
            return placed
        got = self.judge(move)
        self.assertIn("off its event", got)
        self.assertIn("belongs to no event", got)

    def test_an_event_without_its_sound(self):
        self.assertIn("must be heard and has no sound", self.judge(lambda p: p[1:], events=self.events))

    def test_a_sound_nobody_planned(self):
        extra = self.library.sound("synth:click:0")
        self.assertIn("belongs to no event", self.judge(track_change=lambda t: np.r_[t[:6 * SR], t[6 * SR:6 * SR + len(extra)] + 0.3 * extra, t[6 * SR + len(extra):]]))

    def test_too_quiet_and_too_loud(self):
        for db, words in ((-75, "cannot be heard"), (6, "louder than the voice")):
            with self.subTest(db):
                table = {k: {**row, "db": db} for k, row in TABLE.items()}
                self.voice += 1e-3 * np.random.default_rng(1).standard_normal(len(self.voice))
                placed, _ = sounds.plan(self.events, table, [], self.library)
                track = sounds.lay(placed, self.library, len(self.voice))
                self.assertIn(words, " | ".join(sounds.check(self.events, table, placed, track, self.voice + track, self.library)))

    def test_unknown_events_and_no_events(self):
        self.assertIn("not in the sound table", self.judge(events=[*self.events, [6.0, "explosion", "?"]]))
        self.assertIn("no events", sounds.check([], TABLE, [], np.zeros(9), np.zeros(9), self.library)[0])

    def test_small_sounds_keep_quiet_under_a_word(self):
        words = said("boat", 1.0, 2.0)
        placed, silent = sounds.plan([[1.5, "key", "k"], [3.0, "key", "k"]], TABLE, words, self.library)
        self.assertEqual([p["t"] for p in placed], [3.0])
        self.assertEqual(silent[0]["why"], "small sound under a word")

    def test_the_same_file_is_not_played_twice_in_a_row(self):
        placed, _ = sounds.plan([[k, "key", "k"] for k in range(4)], TABLE, [], self.library)
        self.assertTrue(all(a["file"] != b["file"] for a, b in pairwise(placed)))

    def test_without_the_recorded_library_the_film_stops(self):
        with mock.patch.object(sounds.sfx_lib, "ROOT", Path("/nowhere/at/all")), self.assertRaisesRegex(ValueError, r'VP_SFX_LIB.*"sfx_source": "synth" in film.json'):
            sounds.Library("library")

    def test_a_typo_in_the_table_is_named(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "sounds.json")
            p.write_text(json.dumps({"click": {"role": "click", "db": -8, "align": "start", "class": "main", "limit": 1}}))
            with self.assertRaisesRegex(ValueError, "'click' needs"):
                sounds.load_table(p)


class Mix(unittest.TestCase):
    def test_loudness_length_and_place(self):
        with tempfile.TemporaryDirectory() as d:
            v, m, out = Path(d, "voice.wav"), Path(d, "music.wav"), Path(d, "mix.wav")
            hum = voice.trim(voice.murmur("a voice that speaks for quite a while so that it can be measured"))[:5 * SR]
            write(v, np.r_[np.zeros(SR), 0.5 * hum, np.zeros(6 * SR - len(hum))])
            write(m, mix.pad_music(3.0))
            got = mix.mix(v, np.zeros(7 * SR), m, out, 7.0)
            self.assertAlmostEqual(got["lufs"], mix.LUFS, delta=0.5)
            self.assertLessEqual(got["true_peak_db"], mix.PEAK_DB + 0.3)
            y = decode(out)
            self.assertAlmostEqual(len(y) / SR, 7.0, places=2)
            self.assertLess(abs(sounds.find_in(y, decode(v), SR // 5)), 0.005 * SR)


def film_of(frames, path, fps=10, flags=("-movflags", "+faststart")):
    """a film from grey pictures 90 x 160 or colour ones"""
    a = np.asarray(frames, np.uint8)
    kind = "rgb24" if a.ndim == 4 else "gray"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", kind, "-s", f"{a.shape[2]}x{a.shape[1]}", "-r", str(fps), "-i", "-",
                    "-c:v", "libx264", "-qp", "4", "-pix_fmt", "yuv444p", *flags, str(path)], input=a.tobytes(), check=True, timeout=120)
    return path


def moving(count, speed=3.0, level=60, h=160, w=90):
    y, x = np.mgrid[0:h, 0:w]
    return [level + 40 * np.sin((x + speed * k) / 6) * np.cos(y / 9) for k in range(count)]


class Picture(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.film = Path(d.name, "f.mp4")

    def test_a_flash_is_refused_unless_planned(self):
        f = moving(30)
        f[14] = np.full((160, 90), 235)
        film_of(f, self.film)
        self.assertIn("1.40 s", gates.jumps(self.film, 10, [])[0])
        self.assertEqual(gates.jumps(self.film, 10, [1.4]), [])

    def test_the_first_frame_belongs_to_the_first_shot(self):
        f = moving(20, speed=0.5)
        self.assertEqual(gates.first_frame(film_of(f, self.film)), [])
        f[0] = np.full((160, 90), 200)
        self.assertIn("another shot", gates.first_frame(film_of(f, self.film))[0])

    def test_a_standing_picture(self):
        f = moving(40)
        self.assertEqual(gates.standing(film_of(f, self.film), None, 1.0), [])
        held = [*f[:10], *[f[10]] * 20, *f[10:20]]
        self.assertIn("stands still for", gates.standing(film_of(held, self.film), None, 1.0)[0])

    def test_a_pause_the_reference_has_is_allowed(self):
        f = moving(40)
        held = [*f[:10], *[f[10]] * 20, *f[10:20]]
        film_of(held, self.film)
        same, other = self.film.with_name("same.mp4"), self.film.with_name("other.mp4")
        self.assertEqual(gates.standing(self.film, film_of(held, same), 1.0), [])
        self.assertIn("where the reference moves", gates.standing(self.film, film_of(f, other), 1.0)[0])

    def colour(self, *bands):
        img = np.zeros((160, 90, 3), np.uint8)
        for rgb, a, b in bands:
            img[a:b] = rgb
        return gates.colours(film_of([img] * 20, self.film), [165, 240])

    def test_colours(self):
        teal, coral, green = (8, 145, 178), (255, 120, 80), (60, 190, 60)
        self.assertEqual(self.colour((teal, 0, 130), (coral, 130, 160)), [])
        self.assertIn("neither the film's colours", self.colour((teal, 0, 100), (coral, 100, 130), (green, 130, 160))[0])
        self.assertIn("only", self.colour((teal, 0, 40), (coral, 40, 160))[0])
        self.assertEqual(self.colour(((90, 90, 90), 0, 160)), [])

    def screen(self, ground, ink):
        img = np.full((960, 540), ground, float)
        for x in range(120, 400, 20):
            img[160:200, x:x + 8] = ink
        film_of([img] * 10, self.film)
        return {"every": 1, "frames": [moment(k / 10, texts=[box("title", 230, 310, 810, 410)]) for k in range(10)]}

    def test_letters_need_contrast(self):
        self.assertEqual(gates.text_clear(self.film, self.screen(20, 240), None, [[0, 0], [1, 1]]), [])
        self.assertIn("contrast", gates.text_clear(self.film, self.screen(200, 240), None, [[0, 0], [1, 1]])[0])
        self.assertIn("contrast", gates.text_clear(self.film, self.screen(240, 240), None, [[0, 0], [1, 1]])[0])

    def test_a_dark_patch_beside_it_does_not_make_a_word_readable(self):
        track = self.screen(240, 240)
        img = np.full((960, 540), 240.0)
        img[155:205, 115:200] = 20                 # something dark of the set behind the first word only
        film_of([img] * 10, self.film)
        for m in track["frames"]:
            m["texts"][0]["words"] = [["one", 230, 310, 400, 410], ["two", 430, 310, 810, 410]]
        self.assertIn("contrast", gates.text_clear(self.film, track, None, [[0, 0], [1, 1]])[0])

    def test_see_through_and_fading_headlines_are_judged_too(self):
        for opacity in (lambda k: 0.8, lambda k: 0.5 + 0.05 * k):
            track = self.screen(240, 240)
            for k, m in enumerate(track["frames"]):
                m["texts"][0]["opacity"] = opacity(k)
            self.assertIn("contrast", " ".join(gates.text_clear(self.film, track, None, [[0, 0], [1, 1]])))

    def test_a_headline_that_drifts_onto_white_is_caught(self):
        frames = []
        for k in range(20):                        # white letters: the ground under them is dark, then white
            img = np.full((960, 540), 20.0 if k < 10 else 240.0)
            for x in range(120, 400, 20):
                img[160 + k:200 + k, x:x + 8] = 240
            frames.append(img)
        film_of(frames, self.film)
        track = {"every": 1, "frames": [moment(k / 10, texts=[box("title", 230, 310 + 2 * k, 810, 410 + 2 * k)]) for k in range(20)]}
        self.assertIn("1.0 s: 'word' in #title has a contrast", " ".join(gates.text_clear(self.film, track, None, [[0, 0], [2, 2]])))

    def test_a_caption_under_something_is_caught(self):
        track = self.screen(20, 240)
        for m in track["frames"]:
            m["texts"][0]["id"] = "caption"
        self.assertEqual(gates.text_clear(self.film, track, None, [[0, 0], [1, 1]]), [])
        film_of([np.full((960, 540), 90.0)] * 10, self.film)       # a layer over it, whatever drew it
        self.assertIn("in #caption", gates.text_clear(self.film, track, None, [[0, 0], [1, 1]])[0])

    def judged(self, readings):
        """film and page together: per reading the ground, and the texts [(id, word, opacity, ink, x)]"""
        pictures, moments = [], []
        for k, (ground, texts) in enumerate(readings):
            img = np.full((960, 540), float(ground))
            for _, _, _, ink, x in texts:
                for stripe in range(x + 10, x + 90, 20):
                    img[160:200, stripe:stripe + 8] = ink
            pictures.append(img)
            boxes = [{**box(name, 2 * x, 310, 2 * x + 200, 410), "opacity": opacity, "words": [[word, 2 * x, 310, 2 * x + 200, 410]]}
                     for name, word, opacity, _, x in texts]
            moments.append(moment(k / 10, texts=boxes))
        return " | ".join(gates.text_clear(film_of(pictures, self.film), {"every": 1, "frames": moments}, None, [[0, 0], [9, 9]]))

    def test_every_word_that_is_shown_is_judged(self):
        good = (20, [("caption", "first", 1, 240, 60)])
        cases = {"a caption read only once": [good] * 5 + [(20, [("caption", "second", 1, 20, 60)])] + [good] * 4,
                 "a text that later only pulses": [(20, [("log", "wait", 1, 240, 60)])] * 4 + [(240, [("log", "wait", 0.5 + 0.1 * (k % 3), 240, 60)]) for k in range(6)],
                 "a number beside its label": [(240, [("log", "count", 1, 20, 60), ("log", str(k), 1, 240, 300)]) for k in range(10)],
                 "a word that flies past": [(240, [("log", "fast", 1, 240, 40 * k + 10)]) for k in range(10)]}
        for name, readings in cases.items():
            with self.subTest(name):
                self.assertIn("has a contrast of", self.judged(readings))

    def test_good_texts_pass_whatever_they_do(self):
        cases = {"a counter": [(20, [("count", str(k), 1, 240, 60)]) for k in range(10)],
                 "a fade": [(20, [("title", "hello", o, 20 + 220 * o, 60)]) for o in (0.5, 0.6, 0.8, 1, 1, 1, 0.8, 0.6, 0.5, 0.5)],
                 "a flight": [(20, [("title", "fast", 1, 240, 40 * k + 10)]) for k in range(10)],
                 "one reading": [(20, [])] * 4 + [(20, [("title", "blink", 1, 240, 60)])] + [(20, [])] * 5}
        for name, readings in cases.items():
            with self.subTest(name):
                self.assertEqual(self.judged(readings), "")

    def test_a_word_that_stands_twice_and_fades_in(self):
        words = [["the", 100, 300, 200, 350], ["boat", 210, 300, 300, 350], ["the", 310, 300, 400, 350]]
        track = {"frames": [moment(k / 10, texts=[{**box("t"), "opacity": o, "words": words}]) for k, o in enumerate((0.5, 0.6, 0.8, 1, 1))]}
        self.assertEqual(sorted({(k, w[1]) for k, _, w in gates.words_to_judge(track)}), [(k, x) for k in (3, 4) for x in (100, 210, 310)])

    def test_a_headline_that_drops_in_from_above(self):
        pictures, moments = [], []
        for k in range(10):
            y = min(160, -100 + 50 * k)
            img = np.full((960, 540), 20.0)
            for x in range(120, 400, 20):
                img[max(0, y):max(0, y + 40), x:x + 8] = 240
            pictures.append(img)
            moments.append(moment(k / 10, texts=[box("title", 230, 2 * y - 10, 810, 2 * y + 90)]))
        self.assertEqual(gates.text_clear(film_of(pictures, self.film), {"every": 1, "frames": moments}, None, [[0, 0], [1, 1]]), [])

    def test_the_whole_time_at_full_strength_is_judged(self):
        track = {"frames": [moment(k / 10, texts=[{**box("t"), "opacity": o}]) for k, o in enumerate((0.5, 0.7, 0.955, 0.97, 0.985, 1))]}
        self.assertEqual([k for k, _, _ in gates.words_to_judge(track)], [2, 3, 4, 5])

    def test_no_headline_over_a_sign_of_the_set(self):
        track = self.screen(20, 240)
        clear, under = [["harbour", 100, 900, 500, 1000]], [["harbour", 700, 350, 900, 450]]
        warp = [[0, 0], [1, 2]]                    # the picture runs twice as fast: second 0.5 of the film shows plate frame 11
        self.assertEqual(gates.text_clear(self.film, track, {"fps": 10, "frames": [clear] * 20}, warp), [])
        got = gates.text_clear(self.film, track, {"fps": 10, "frames": [clear] * 10 + [under] * 10}, warp)
        self.assertEqual(got, ["0.5 s: #title lies over the sign 'harbour' of the 3D set"])

    def test_the_index_stands_first(self):
        self.assertEqual(gates.playable(film_of(moving(20), self.film)), [])
        self.assertEqual(len(gates.playable(film_of(moving(20), self.film, flags=()))), 1)
        self.film.write_bytes(b"\0\0\0\0free" * 3)   # a length of zero must not loop
        self.assertEqual(len(gates.playable(self.film)), 1)

    def test_what_cannot_be_measured_is_not_a_pass(self):
        self.film.write_bytes(b"no film")
        for gate in (gates.first_frame, lambda f: gates.jumps(f, 10, []), lambda f: gates.standing(f, None, 1), lambda f: gates.colours(f, [0, 1])):
            with self.assertRaises((subprocess.CalledProcessError, ValueError)):
                gate(self.film)


class WholeFilm(unittest.TestCase):
    """the example from script to receipt with a hum as the voice and drawn plate frames instead of Blender"""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.work = Path(d.name)
        shutil.copytree(ROOT / "film3d", self.work / "film3d")
        shutil.copytree(ROOT / "fonts", self.work / "fonts")
        (self.work / "node_modules").symlink_to(ROOT / "node_modules")
        self.folder, self.out = self.work / "film3d" / "example", self.work / "out"
        self.change("film.json", lambda f: f.update(voices={"narrator": {"engine": "murmur"}}, fps=12))

    def change(self, name, edit):
        p = self.folder / name
        data = json.loads(p.read_text())
        edit(data)
        p.write_text(json.dumps(data))

    def make(self, *options):
        r = subprocess.run([sys.executable, str(ROOT / "film3d" / "make_film.py"), str(self.folder), "--out", str(self.out), *options],
                           capture_output=True, text=True, timeout=600, check=False)
        return r.returncode, r.stdout + r.stderr

    def plate(self, level=40):
        folder = self.work / "plate"
        folder.mkdir()
        y, x = np.mgrid[0:480, 0:270]
        frames = [np.stack([0.2 * v, 0.8 * v, v], axis=-1) for k in range(204) for v in [level + 30 * np.sin((x + 5 * k) / 15) * np.cos(y / 20)]]
        subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "270x480", "-r", "12", "-i", "-", str(folder / "f_%04d.png")],
                       input=np.asarray(frames, np.uint8).tobytes(), check=True, timeout=120)
        return folder

    def test_a_good_film_gets_a_receipt(self):
        code, log = self.make("--plate", str(self.plate()))
        self.assertEqual(code, 0, log)
        receipt = json.loads((self.out / "film.receipt.json").read_text())
        self.assertAlmostEqual(make_film.length_of(self.out / "film.mp4"), 18, delta=0.1)
        self.assertEqual(receipt["sha256"], make_film.sha(self.out / "film.mp4"))
        self.assertEqual(receipt["gates_passed"], ["fit", "speed", "captions", "sounds", "playable", "first_frame", "jumps", "standing", "colours", "text_clear"])
        self.assertEqual([x.split(":")[0] for x in receipt["not_checked"]], ["voice", "signs"])      # a hum, and a plate without signs.json
        self.assertIn("NOT CHECKED: signs", log)
        self.assertNotIn("set.py", receipt["made_from"])
        self.assertEqual(self.make("--until", "check")[0], 0)
        self.assertTrue((self.out / "film.mp4").is_file())      # a quick check leaves the finished film alone

        # with signs.json beside the pictures the headline is compared with the signs
        (self.work / "plate" / "signs.json").write_text(json.dumps({"fps": 12, "names": ["harbour_sign"], "frames": [[["harbour_sign", 100, 200, 600, 400]]] * 204}))
        code, log = self.make("--plate", str(self.work / "plate"))
        self.assertEqual(code, make_film.EXIT["text_clear"], log)
        small, _ = self.make("--plate", str(self.work / "plate"), "--size", "270x480")
        self.assertEqual(small, make_film.EXIT["text_clear"])      # a small preview still compares the signs
        self.assertIn("lies over the sign 'harbour_sign'", (self.out / "refused.json").read_text())
        (self.work / "plate" / "signs.json").write_text(json.dumps({"fps": 12, "names": ["another_sign"], "frames": [[]] * 204}))
        code, log = self.make("--plate", str(self.work / "plate"))
        self.assertEqual(code, 1)
        self.assertIn("not measured for harbour_sign", log)
        (self.work / "plate" / "signs.json").write_text(json.dumps({"fps": 12, "names": ["harbour_sign"], "frames": [[]] * 204}))

        # a later run that is refused leaves no finished film of the earlier one behind
        self.change("film.json", lambda f: f.update(colours=[0, 60]))
        code, log = self.make("--plate", str(self.work / "plate"))
        self.assertEqual(code, make_film.EXIT["colours"], log)
        self.assertTrue((self.out / "film.FAILED.mp4").is_file())
        self.assertFalse((self.out / "film.mp4").exists() or (self.out / "film.receipt.json").exists())

    def test_a_missing_plate_frame_is_no_verdict(self):
        plate = self.plate()
        (plate / "f_0050.png").unlink()
        code, log = self.make("--plate", str(plate))
        self.assertEqual(code, 1, log)
        self.assertIn("1 frames missing", log)

    def test_the_cheap_checks_stop_before_any_render(self):
        faults = [("script.json", lambda s: s["beats"][0].update(text="far too many words " * 12), "fit"),
                  ("script.json", lambda s: s["beats"][1].update(at=1.0), "speed"),
                  ("sounds.json", lambda s: s.pop("boat seen"), "sounds")]
        for name, edit, gate in faults:
            with self.subTest(gate):
                before = (self.folder / name).read_text()
                self.change(name, edit)
                code, log = self.make("--until", "check")
                self.assertEqual(code, make_film.EXIT[gate], log)
                self.assertIn(f"REFUSED by {gate}", log)
                (self.folder / name).write_text(before)
        page = self.folder / "scene.html"
        good = page.read_text()
        page.write_text(good.replace("top: 1060px", "top: 1660px"))
        self.assertEqual(self.make("--until", "check")[0], make_film.EXIT["captions"])

    def test_a_layer_over_half_of_the_caption_is_seen_in_the_film(self):
        page = self.folder / "scene.html"
        page.write_text(page.read_text().replace("</style>", "#title::before { content: ''; position: fixed; left: 0; top: 1040px; width: 520px; height: 180px; background: #0E4457; z-index: 9; }\n</style>"))
        code, log = self.make("--plate", str(self.plate()))
        self.assertEqual(code, make_film.EXIT["text_clear"], log)
        self.assertIn("in #caption", log)

    def test_a_typo_in_the_settings_is_named(self):
        self.change("film.json", lambda f: f.update(colour=[1, 2]))
        code, log = self.make("--until", "check")
        self.assertEqual(code, 1)
        self.assertIn("unknown ['colour']", log)

    def test_wrong_options_are_no_verdict_on_the_film(self):
        self.assertEqual(self.make("--until", "tomorrow")[0], 1)
        code, log = self.make("--size", "500x500", "--until", "check")
        self.assertEqual(code, 1)
        self.assertIn("must have the shape of 1080x1920", log)

    def test_missing_npm_packages_are_named(self):
        # a fresh worktree without node_modules failed five of these tests with a page of Node's insides (2026-12-25)
        (self.work / "node_modules").unlink()
        r = subprocess.run(["node", str(self.work / "film3d" / "browser.mjs"), "read", "scene.html", "voice.json", "track.json"],
                           cwd=self.folder, capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr.strip(), "browser: the package playwright-core is not installed: run npm ci in the folder of this repository")

    def test_a_scene_that_throws_is_no_film(self):
        page = self.folder / "scene.html"
        page.write_text(page.read_text().replace("texts: ['title', 'log']", "texts: ['titel', 'log']"))
        code, log = self.make("--until", "check")
        self.assertEqual(code, 1)
        self.assertIn("titel", log)


if __name__ == "__main__":
    unittest.main()
