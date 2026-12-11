"""Tests for voice_joins: no hard cut at a sentence end, pause by punctuation, re-joining is idempotent."""
import numpy as np
import pytest
import voice_joins as vj

SR = 1000


def tone(seconds, level=0.5):
    return (np.sin(np.arange(int(SR * seconds)) * 0.3) * level).astype(np.float32)


def test_sentence_end_fades_to_silence():
    x = vj.finish(tone(1.0), SR)
    tail = np.abs(x[-int(SR * 0.01):]).max()
    assert tail < 0.02, tail  # was 0.5 at the cut before the fade


def test_trailing_silence_is_trimmed_and_empty_stays_empty():
    x = np.concatenate([tone(0.5), np.zeros(300, np.float32)])
    assert len(vj.finish(x, SR)) <= int(SR * 0.5)
    assert len(vj.finish(np.zeros(100, np.float32), SR)) == 0


def test_pause_depends_on_punctuation_and_breath():
    assert vj.pause_after("Pytanie?") > vj.pause_after("Zdanie.") > vj.pause_after("Wstęp:")
    assert vj.pause_after("Zdanie.", "Co z tego dla Was?") == vj.pause_after("Zdanie.") + vj.BREATH_S


def test_join_puts_the_right_pause_after_each_sentence():
    texts = ["Raz.", "Dwa?"]
    y = vj.join([tone(0.5), tone(0.5)], texts, SR)
    expected = 2 * len(vj.finish(tone(0.5), SR)) + int(SR * vj.PAUSE["."]) + int(SR * vj.PAUSE["?"])
    assert len(y) == expected


def test_split_recovers_parts_and_gaps_of_a_joined_wav():
    texts = ["Raz.", "Dwa!", "Trzy."]
    once = vj.join([tone(0.4), tone(0.6), tone(0.3)], texts, SR)
    gaps = []
    parts = vj.split_joined(once, SR, gaps)
    assert len(parts) == 3
    want = [int(SR * vj.PAUSE["."]), int(SR * vj.PAUSE["!"]), int(SR * vj.PAUSE["."])]
    assert all(abs(g - w) <= vj.JOIN_SLACK for g, w in zip(gaps, want, strict=True)), gaps


def test_rejoin_file_fixes_an_old_wav_once(tmp_path):
    sf = pytest.importorskip("soundfile", reason="voice environment only (VoxCPM venv)")
    old = np.concatenate([tone(0.4), np.zeros(280, np.float32), tone(0.5), np.zeros(280, np.float32)])
    p = tmp_path / "s.wav"
    sf.write(p, old, SR)
    assert vj.rejoin_file(p, "Raz. Dwa?").startswith("ok")
    first = sf.read(p, dtype="float32")[0]
    assert vj.rejoin_file(p, "Raz. Dwa?").startswith("already joined")
    assert np.array_equal(sf.read(p, dtype="float32")[0], first)


def test_split_ignores_short_zero_runs_inside_speech():
    x = np.concatenate([tone(0.3), np.zeros(50, np.float32), tone(0.3), np.zeros(400, np.float32)])
    assert len(vj.split_joined(x, SR)) == 1


def test_sentences_split_on_end_punctuation():
    assert vj.sentences("Druga sprawa: umowa. Co z tego? Dużo!") == ["Druga sprawa:", "umowa.", "Co z tego?", "Dużo!"]
