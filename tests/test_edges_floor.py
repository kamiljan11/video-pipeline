"""a cut edge is silent against the room's floor (Kamil 2026-12-14: 14:03 "rynek prac-" cut in a -37 dB vowel tail over a
-54 dB room; 16:42 a cut that started inside "jeżeli")."""
import json
import math
import struct
import wave

import edges


def wav(path, levels_db, sr=16000):
    """10 ms frames of a 200 Hz tone at the given dBFS levels"""
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        out = bytearray()
        for i, db in enumerate(levels_db):
            a = 10 ** (db / 20) * 32767 * math.sqrt(2)
            for n in range(sr // 100):
                out += struct.pack("<h", int(a * math.sin(2 * math.pi * 200 * (i * 160 + n) / sr)))
        w.writeframes(bytes(out))


def test_a_vowel_tail_over_a_quiet_room_is_speech_and_snaps_to_silence(tmp_path):
    lv = [-54.0] * 150 + [-20.0] * 30 + [-37.0] * 8 + [-54.0] * 150  # word, its tail, the room
    wav(tmp_path / "r.wav", lv)
    en = edges.Energy(str(tmp_path / "r.wav"))
    t = 1.83  # inside the -37 dB tail
    assert en.at(t) > en.quiet_db(t)  # the old absolute -32 dB called this silence
    opts = {"loud_db": edges.LOUD_DB, "dip_db": edges.DIP_DB, "win": 0.25}
    s = edges.snap_loud(t, 1.5, 2.3, en, opts)
    assert s > 1.88 and en.at(s) <= en.quiet_db(s)


def test_a_very_quiet_room_does_not_flag_inaudible_frames(tmp_path):
    wav(tmp_path / "q.wav", [-80.0] * 150 + [-55.0] * 10 + [-80.0] * 150)
    en = edges.Energy(str(tmp_path / "q.wav"))
    assert en.quiet_db(1.55) == edges.HEARD_DB and en.at(1.55) <= en.quiet_db(1.55)


# Kamil 2026-12-14, the koszt AI long (NOTES_LOG 195): "2.51 tam sie zaciąlem przy wyb/.." and "6:12 ... no ale AI zna ty... no
# ale ai zna tylko": whisper wrote each false start into the word that follows; real times, silences and hearings below
WORDS = [(172.80, 173.18, " jednym"), (173.18, 173.70, " narzędziu."), (174.16, 174.50, " Przy"), (174.50, 176.56, " wyborze"),
         (176.56, 176.90, " planu"), (497.90, 498.30, " wynikło"), (498.30, 498.50, " to"), (498.50, 498.88, " z"),
         (498.88, 500.26, " chęci"), (500.26, 500.90, " podążania")]
SIL = [(173.75, 174.15), (175.06, 176.14), (499.45, 499.97)]
SEGS = [{"in": 164.87, "out": 173.86}, {"in": 174.13, "out": 175.21}, {"in": 176.02, "out": 182.90}, {"in": 495.0, "out": 505.0}]
HEARD = {174.50: (["przewodniczący"], ["przy", "wyborze", "planu", "jest"]), 498.88: (["to", "z"], ["chęci", "podążania", "za"])}


def hear_real(t0, _d):
    f = min(HEARD, key=lambda k: min(abs(k - 0.9 - t0), abs(k - t0)))
    return HEARD[f][0 if abs(f - 0.9 - t0) < 0.01 else 1]


def test_a_word_kept_in_two_goes_fails_and_a_slipped_word_edge_does_not():
    found = edges.broken_words(SEGS, SIL, WORDS, hear_real)
    assert len(found) == 1 and found[0][0] == "C15", found
    assert "„wyborze”" in found[0][1] and "przewodniczący" in found[0][1] and found[0][1].startswith("0:09.36")  # film time of this 4-segment cut
    fixed = [SEGS[0], SEGS[2], SEGS[3]]  # the keep starts at the second go (t0 176.02)
    assert edges.broken_words(fixed, SIL, WORDS, hear_real) == []
    assert len(edges.broken_words(SEGS, SIL, WORDS)) == 2  # unheard: every candidate is named
    assert "could not be heard" in edges.broken_words(SEGS, SIL, WORDS, lambda _t, _d: None)[0][1]  # whisper down: fails closed


def test_a_second_go_that_restarts_earlier_words_is_a_repeat():
    before = ["biegu", "no", "ale", "ai", "zna", "tylko", "to"]
    why = edges.two_goes(before, ["zna", "tylko"], ["no", "ale", "ai", "zna", "tylko", "to", "co", "dostanie"])
    assert why and "said twice" in why
    assert edges.two_goes(before, ["zna", "tylko", "to"], ["co", "dostanie", "na", "piśmie"]) is None
    assert edges.two_goes(["no", "i"], ["no", "i"], ["no", "wynikał", "to", "też"]) is None  # one shared word is no restart


def test_a_recording_that_cannot_be_measured_is_named(tmp_path, capsys):
    (tmp_path / "sil").write_text(""); (tmp_path / "words.json").write_text('{"transcription": []}')
    (tmp_path / "r.wav").write_bytes(b"not a wav")
    (tmp_path / "plan.json").write_text(json.dumps({"sil": str(tmp_path / "sil"), "words": str(tmp_path / "words.json"), "audio": str(tmp_path / "r.wav"), "raw": str(tmp_path / "r.wav")}))
    (tmp_path / "edl.json").write_text(json.dumps({"segments": [], "sources": {"r": str(tmp_path / "r.wav")}}))
    assert edges.main([str(tmp_path / "plan.json"), str(tmp_path / "edl.json")]) == 2
    assert "cannot measure" in capsys.readouterr().err



def test_the_first_half_may_hold_the_whole_word_never_a_piece_of_it():
    # the word "globus" held the pause after it: clean speech, named by C15 until 2026-12-15
    before = ["z", "antykwariatu", "za", "rogiem", "przyniosła", "stary"]
    assert edges.two_goes(before, ["rogiem", "przyniosła", "stary", "globus"], ["w", "pudle", "po"], own=["globus"]) is None
    assert edges.two_goes(before, ["rogiem", "przyniosła", "stary", "globus"], ["w", "pudle", "po"]) is not None  # without own: as before
    assert edges.two_goes(["przy"], ["przy", "wyb"], ["przy", "wyborze"], own=["wyborze"])  # a piece of the word: false start
    before = ["z", "antykwariatu", "za", "rogiem", "przyniosła"]  # "stary" held the pause, "globus" was placed after it
    assert edges.two_goes(before, ["przyniosła", "stary", "globus"], ["w", "pudle"], own=["stary", "globus"]) is None
    why = edges.two_goes(["a", "klucz", "wisi", "pod"], ["pod", "schodami"], ["a", "klucz", "wisi", "pod", "schodami"], own=["schodami", "z"])
    assert why and "said twice" in why  # own words in the first half, the second half restarts the words before: a repeat

def test_the_heard_words_cache_is_keyed_by_the_recording_and_the_model(tmp_path, monkeypatch):
    """the same recording under another path spelling keeps its answers, another model hears again, and the file is replaced
    whole"""
    import json

    import whisper_bin
    import words_check
    src = tmp_path / "rec.mkv"; src.write_bytes(b"x" * 10)
    cache = tmp_path / "work" / "broken_words.json"; cache.parent.mkdir()
    calls = []
    monkeypatch.setattr(words_check, "_whisper_window", lambda s, t0, d: (calls.append((t0, d)) or (["raz"], "cpu")))
    assert edges.hearer(str(src), cache)(1.0, 2.0) == ["raz"]
    assert edges.hearer(str(tmp_path / "work" / ".." / "rec.mkv"), cache)(1.0, 2.0) == ["raz"]  # the same file, another spelling
    assert len(calls) == 1
    assert str(src.resolve()) in json.loads(cache.read_text())["src"] and not cache.with_name("broken_words.json.tmp").exists()
    monkeypatch.setattr(whisper_bin, "MODEL", whisper_bin.MODEL.with_name("ggml-other.bin"))
    edges.hearer(str(src), cache)(1.0, 2.0)
    assert len(calls) == 2  # another model: heard again



# written for this test, on the times of a real case: a plant's name with a pause in it, which whisper mishears in the halves
NAME_WORDS = [(8.82, 9.14, " przy"), (9.14, 9.62, " oknie."), (9.841, 10.1, " Obok"), (9.94, 10.36, " kwitnie"),
              (10.06, 10.82, " biała"), (10.24, 11.73, " begonia"), (10.7, 11.76, " ciotki"), (11.9, 12.54, " Zuzy,"),
              (12.54, 13.08, " podlewana"), (13.08, 13.25, " tylko"), (13.22, 13.4, " deszczówką")]
NAME_SIL = [(9.324, 9.839), (11.035, 11.464)]
NAME_WINDOW = ["obok", "kwitnie", "biała", "begonia", "ciotki", "zuzy", "podlewana", "tylko", "deszczówką"]  # the whole window: the name once
NAME_HEARD = {"9.34+1.79": ["obok", "kwitnie", "wegonia", "ciotki"], "11.31+1.87": ["zuzy", "podlewana", "tylko"],  # each half alone
              "9.34+3.99": NAME_WINDOW}
NAME_SEGS = [{"in": 0.0, "out": 20.0}]


def name_hear(t0, d):
    return NAME_HEARD.get(f"{t0:.2f}+{d:.2f}")


def test_a_whole_word_said_twice_is_a_repetition():
    """„przy wyborze [pause] wyborze domu”: the word's own tokens are free in the first half (it may be said before the pause), so nobody saw
    that the second half says it again (review 2026-12-24)"""
    assert "said twice" in str(edges.two_goes(["przy"], ["przy", "wyborze"], ["wyborze", "domu"], own=["wyborze", "domu"]))
    assert "said twice" in str(edges.two_goes(["przy"], ["przy", "wyborze"], ["no", "przy", "wyborze", "domu"], own=["wyborze", "domu"]))
    assert edges.two_goes(["przy"], ["przy", "wyborze"], ["domu", "liczy", "się"], own=["wyborze", "domu"]) is None  # once, before the pause
    assert edges.two_goes(["przy"], ["przy"], ["wyborze", "domu"], own=["wyborze", "domu"]) is None  # once, after it
    # the plan says it twice itself: „tak, tak” and „i potem i dalej”
    assert edges.two_goes(["no"], ["no", "tak"], ["tak", "właśnie"], own=["tak", "tak"]) is None
    assert edges.two_goes(["dom"], ["dom", "i"], ["potem", "i", "dalej"], own=["i", "potem"], after=["i", "dalej"]) is None


def test_words_the_plan_repeats_by_itself_are_no_second_go():
    """„dom i [pause] potem i dalej”: "i" stands in both halves because the plan says it twice; heard once more, it was said again"""
    words = [(0.0, 0.5, " dom"), (0.6, 2.6, " i"), (2.6, 2.9, " potem"), (2.9, 3.0, " i"), (3.0, 3.4, " dalej")]
    hear = lambda second: lambda t0, _d: ["dom", "i"] if t0 < 0.5 else second
    cut = [{"in": 0.0, "out": 5.0}]
    assert edges.broken_words(cut, [(0.9, 1.9)], words, hear(["potem", "i", "dalej"])) == []
    bad = edges.broken_words(cut, [(0.9, 1.9)], words, hear(["i", "potem", "i", "dalej"]))
    assert len(bad) == 1 and "both halves say „i” (said twice)" in bad[0][1], bad


def test_c15_heard_turns_a_misheard_clean_word_into_a_note_only_while_its_audio_and_hearing_hold(tmp_path):
    wav(tmp_path / "r.wav", [-30.0] * 2000)
    sha = lambda a, b, segs=NAME_SEGS: edges.kept_sha(tmp_path / "r.wav", segs, a, b)
    w0, d = edges.heard_window(10.24, 11.73)
    good = {"10.24": {"word": "begonia", "sha": sha(w0, w0 + d), "heard": NAME_WINDOW, "why": "a plant's name, heard once"}}
    found = edges.broken_words(NAME_SEGS, NAME_SIL, NAME_WORDS, name_hear)
    assert [c for c, _m, _t in found] == ["C15"] and "wegonia" in found[0][1]  # the halves alone: whisper hears "wegonia"
    found = edges.broken_words(NAME_SEGS, NAME_SIL, NAME_WORDS, name_hear, good, sha)
    assert [c for c, _m, _t in found] == ["C15h"] and "listen to it" in found[0][1]  # a note to listen to, no FAIL
    draft = edges.heard_draft(NAME_SEGS, NAME_SIL, NAME_WORDS, name_hear, sha)  # what --heard-draft prints
    assert draft == {"10.24": {"word": "begonia", "sha": good["10.24"]["sha"], "heard": NAME_WINDOW, "why": ""}}
    for heard, why in [({}, "no entry"),
                       ({"10.24": {**good["10.24"], "sha": "0" * 64}}, "another sha"),
                       ({"10.24": {**good["10.24"], "why": " "}}, "no reason"),
                       ({"10.24": {**good["10.24"], "heard": ["begonia"]}}, "a hand-written hearing, not the window's")]:
        assert [c for c, _m, _t in edges.broken_words(NAME_SEGS, NAME_SIL, NAME_WORDS, name_hear, heard, sha)] == ["C15"], why
    twice = {"10.24": {**good["10.24"], "heard": [*NAME_WINDOW, "begonia"]}}  # the window says it twice: a repeat
    found = edges.broken_words(NAME_SEGS, NAME_SIL, NAME_WORDS, lambda a, d: twice["10.24"]["heard"] if d > 3 else name_hear(a, d),
                               twice, sha)
    assert [c for c, _m, _t in found] == ["C15"] and "more often than the plan" in found[0][1]  # the FAIL says why the entry fails
    cut = [{"in": 0.0, "out": 10.6}, {"in": 11.0, "out": 20.0}]  # another cut inside the window: the entry no longer holds
    resha = lambda a, b: edges.kept_sha(tmp_path / "r.wav", cut, a, b)
    # no live hearing (recording gone, whisper down): a hand-written entry with the right sha cannot pass
    entry = {"why": "x", "sha": "s", "heard": ["a", "b"]}
    assert "cannot be heard" in (edges.heard_holds(entry, "a", "s", ["a", "b"], None) or "")
    assert edges.heard_holds(entry, "a", "s", ["a", "b"], ["a", "b"]) is None
    found = edges.broken_words(cut, NAME_SIL, NAME_WORDS, name_hear, good, resha)
    assert [c for c, _m, _t in found] == ["C15"] and "audio changed" in found[0][1]


def test_a_word_heard_more_often_than_the_plan_says_it_is_a_repeat_and_a_twice_said_word_is_not():
    # the plan says "Dobrze, kleimy" while the window says "dobrze" three times
    heard = ["dobrze", "tu", "dobrze", "klej", "dobrze", "kleimy", "na", "zimno"]
    assert not edges.once("dobrze,", heard, ["dobrze", "kleimy", "na", "zimno"])
    # "raz igła, raz nitka" = twice in the plan, twice heard
    assert edges.once("raz", ["raz", "igła", "raz", "nitka"], ["raz", "igła", "raz", "nitka"])
    assert not edges.once("raz", ["raz"], [])  # a word the plan does not hold in the window proves nothing
