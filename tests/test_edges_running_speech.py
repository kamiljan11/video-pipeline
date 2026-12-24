"""edges.py in running speech (2026-12-14): 6 of the 11 koszt AI shorts began or ended a take between two words said with no
silence between them ("też błędy", "ale około"). No silent frame exists there, so the cut goes to the quietest frame in
reach and the gate tells that case (C14, a note) from a cut that left a letter while silence was next to it (C13)."""
import math
import struct
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import edges

SR = 16000


def wav(path, levels):
    """levels = [(seconds, dBFS)]: a tone at each level in turn"""
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        n = 0
        for dur, db in levels:
            amp = 32767 * 10 ** (db / 20) * math.sqrt(2)
            w.writeframes(b"".join(struct.pack("<h", int(max(-32767, min(32767, amp * math.sin(2 * math.pi * 220 * (n + i) / SR)))))
                                   for i in range(int(dur * SR))))
            n += int(dur * SR)


OPTS = {"dips": True, "wav": None, "loud_db": edges.LOUD_DB, "dip_db": edges.DIP_DB, "win": edges.WIN}
# a quiet room (2 s), then two words with only a -24 dB dip between them, then the room again
SPEECH = [(2.0, -60), (0.30, -10), (0.06, -24), (0.40, -10), (2.0, -60)]
WORDS = [(2.0, 2.30), (2.36, 2.76)]


def test_running_speech_cut_goes_to_the_dip_between_the_words(tmp_path):
    wav(tmp_path / "a.wav", SPEECH); en = edges.Energy(str(tmp_path / "a.wav"))
    t = edges.snap_loud(2.40, WORDS[0][1] - 0.06, WORDS[1][0] + edges.INTO_WORD, en, OPTS)
    assert 2.30 <= t <= 2.36, t  # no silent frame in reach: the quietest one
    found = edges.findings([{"in": t, "out": 4.2}], [], en, words=WORDS)
    assert [c for c, _m, _a in found] == ["C14"], found  # named, not failed: nothing better exists


def test_a_cut_beside_the_dip_fails(tmp_path):
    wav(tmp_path / "a.wav", SPEECH); en = edges.Energy(str(tmp_path / "a.wav"))
    found = edges.findings([{"in": 2.45, "out": 4.2}], [], en, words=WORDS)
    assert [c for c, _m, _a in found] == ["C13"] and "cichsze miejsce" in found[0][1], found


def test_a_cut_in_a_word_with_silence_in_reach_fails(tmp_path):  # 16:42: a letter left, the pause was next to it
    wav(tmp_path / "a.wav", [(2.0, -60), (0.30, -10), (0.30, -60), (0.40, -10), (2.0, -60)])
    en = edges.Energy(str(tmp_path / "a.wav")); words = [(2.0, 2.30), (2.60, 3.0)]
    found = edges.findings([{"in": 2.27, "out": 4.5}], [], en, words=words)
    assert [c for c, _m, _a in found] == ["C13"] and "cisza" in found[0][1], found
    assert edges.findings([{"in": 2.45, "out": 4.5}], [], en, words=words) == []
