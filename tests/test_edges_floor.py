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
    assert "odsłuchać" in edges.broken_words(SEGS, SIL, WORDS, lambda _t, _d: None)[0][1]  # whisper down: fails closed


def test_a_second_go_that_restarts_earlier_words_is_a_repeat():
    before = ["biegu", "no", "ale", "ai", "zna", "tylko", "to"]
    why = edges.two_goes(before, ["zna", "tylko"], ["no", "ale", "ai", "zna", "tylko", "to", "co", "dostanie"])
    assert why and "powtórzenie" in why
    assert edges.two_goes(before, ["zna", "tylko", "to"], ["co", "dostanie", "na", "piśmie"]) is None
    assert edges.two_goes(["no", "i"], ["no", "i"], ["no", "wynikał", "to", "też"]) is None  # one shared word is no restart


def test_a_recording_that_cannot_be_measured_is_named(tmp_path, capsys):
    (tmp_path / "sil").write_text(""); (tmp_path / "words.json").write_text('{"transcription": []}')
    (tmp_path / "r.wav").write_bytes(b"not a wav")
    (tmp_path / "plan.json").write_text(json.dumps({"sil": str(tmp_path / "sil"), "words": str(tmp_path / "words.json"), "audio": str(tmp_path / "r.wav"), "raw": str(tmp_path / "r.wav")}))
    (tmp_path / "edl.json").write_text(json.dumps({"segments": [], "sources": {"r": str(tmp_path / "r.wav")}}))
    assert edges.main([str(tmp_path / "plan.json"), str(tmp_path / "edl.json")]) == 2
    assert "cannot measure" in capsys.readouterr().err
