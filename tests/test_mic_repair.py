"""mic_repair: pops found and lowered, a stretch with another tone brought back to the film's median, silence not boosted
(Kamil 2026-12-16: "naplułem do mikrofonu", "czy jest bramka, co mi sprawdzi czy pluję do mikrofonu i to naprawi?")."""
import numpy as np

import mic_repair as m

SR = m.SR
rng = np.random.default_rng(7)


def voice(seconds: float, bright_db: float = 0.0) -> np.ndarray:
    """speech-like: noise through 300-3000 Hz, syllables at 4 Hz, a gentle low body; bright_db then lifts 1.6-6.4 kHz
    (after the level is set, as a mic held nearer brightens the voice)"""
    n = int(seconds * SR)
    X = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    shape = np.where((f > 300) & (f < 3000), 1.0, 0.0) + np.where((f > 80) & (f <= 300), 0.25, 0.0) + np.where((f >= 3000) & (f < 8000), 0.3, 0.0)
    y = np.fft.irfft(X * shape, n)
    y = 0.1 * y / np.sqrt(np.mean(y ** 2))
    if bright_db:
        Y = np.fft.rfft(y); Y *= np.where((f > 1600) & (f < 6400), 10 ** (bright_db / 20), 1.0); y = np.fft.irfft(Y, n)
    env = 0.55 + 0.45 * np.sin(2 * np.pi * 4 * np.arange(n) / SR)
    return (y * env).astype(np.float32)


def with_pops(y: np.ndarray, at: list[float]) -> np.ndarray:
    y = y.copy()
    for t in at:  # a pop: a 50 ms 60 Hz thump, ~20 dB over the low band of the voice
        i = int(t * SR); k = np.arange(int(0.05 * SR))
        y[i:i + len(k)] += (0.6 * np.sin(2 * np.pi * 60 * k / SR) * np.hanning(len(k))).astype(np.float32)
    return y


def test_pops_found_where_they_are_and_lowered():
    y = with_pops(voice(40), [5.0, 17.3, 31.6])
    L, M, B = m.frames_db(y)
    ev = m.events(m.pops(L, M))
    assert len(ev) == 3
    for (a, b), t in zip(ev, [5.0, 17.3, 31.6], strict=True):
        assert a - 0.1 <= t <= b + 0.1
    pop, tone, level = m.gains(L, M, B)
    z = m.apply(y, pop, tone, level)
    L2, M2, _ = m.frames_db(z)
    assert len(m.events(m.pops(L2, M2))) == 0


def test_clean_voice_has_no_pops_and_stays_nearly_the_same():
    y = voice(30)
    L, M, B = m.frames_db(y)
    assert len(m.pops(L, M)) == 0
    z = m.apply(y, *m.gains(L, M, B))
    assert len(z) == len(y)
    diff = 10 * np.log10(np.mean((z - y) ** 2) / np.mean(y ** 2))
    assert diff < -20  # one tone, one level: the voice comes out within 1 % of itself


def test_a_brighter_stretch_is_brought_back_to_the_film_median():
    y = np.concatenate([voice(60), voice(30, bright_db=8.0)])
    L, M, B = m.frames_db(y)
    band = 5  # 1600-3200 Hz
    fps = SR / m.HOP
    sp = m.speech_mask(M)
    before = np.median(B[int(70 * fps):][sp[int(70 * fps):], band]) - np.median(B[:int(50 * fps)][sp[:int(50 * fps)], band])
    z = m.apply(y, *m.gains(L, M, B))
    _, M2, B2 = m.frames_db(z)
    sp2 = m.speech_mask(M2)
    after = np.median(B2[int(70 * fps):][sp2[int(70 * fps):], band]) - np.median(B2[:int(50 * fps)][sp2[:int(50 * fps)], band])
    assert before > 6.0
    assert abs(after) < 3.0


def test_silence_is_not_boosted():
    y = np.concatenate([voice(20), np.zeros(10 * SR, np.float32) + 1e-5 * rng.standard_normal(10 * SR).astype(np.float32), voice(20)])
    z = m.apply(y, *m.gains(*m.frames_db(y)))
    quiet = slice(int(22 * SR), int(28 * SR))
    assert np.sqrt(np.mean(z[quiet] ** 2)) <= 2 * np.sqrt(np.mean(y[quiet] ** 2))


def test_the_gain_curves_are_clamped():
    y = np.concatenate([voice(40), 0.2 * voice(40, bright_db=20.0)])
    pop, tone, level = m.gains(*m.frames_db(y))
    assert tone.max() <= m.TONE_MAX_DB + 1e-6 and tone.min() >= -m.TONE_MAX_DB - 1e-6
    assert level.max() <= m.LEVEL_MAX_DB + 1e-6 and level.min() >= -m.LEVEL_MAX_DB - 1e-6
    assert pop.max() <= 0.0


def test_wav_round_trip(tmp_path):
    y = voice(2)
    p = tmp_path / "v.wav"
    m.write(str(p), y)
    back = m.read(str(p))
    assert abs(len(back) - len(y)) < 10


def test_the_gate_wants_a_repair_when_the_recording_pops(tmp_path):
    import json
    y = with_pops(voice(60), [5.0 + 4 * i for i in range(12)])  # 12 pops in a minute
    m.write(str(tmp_path / "rec.wav"), y)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"src": "rec.wav"}))
    rc, msg = m.gate(str(plan))
    assert rc == 1 and "voice_clean" in msg and "12 pops" in msg
    plan.write_text(json.dumps({"src": "rec.wav", "voice_clean": "repair", "mic_raw": "measured"}))
    assert m.gate(str(plan))[0] == 0
    m.write(str(tmp_path / "rec.wav"), voice(60))
    plan.write_text(json.dumps({"src": "rec.wav"}))
    rc, msg = m.gate(str(plan))
    assert rc == 0 and "0 pops" in msg
    m.write(str(tmp_path / "rec.wav"), with_pops(voice(60), [20.0]))  # one pop in a 1-min short: no habit
    assert m.gate(str(plan))[0] == 0
    m.write(str(tmp_path / "rec.wav"), np.zeros(0, np.float32))  # nothing to measure is no pass
    rc, msg = m.gate(str(plan))
    assert rc == 1 and "no audio" in msg


def test_pops_in_a_stretch_the_level_lifts_stay_down(tmp_path):
    """2026-12-17: 45 pops -> 11 left. The pop was set to the speech median + POP_KEEP_DB
    before the level and tone gains, which then lifted the same frames back over the repaired file's own threshold"""
    loud, quiet = voice(60), voice(60) * 0.4  # mic held further away: ~8 dB quieter, the level curve lifts it
    y = np.concatenate([loud, with_pops(quiet, [5.0 + 6 * i for i in range(9)])]).astype(np.float32)
    m.write(str(tmp_path / "in.wav"), y)
    done = m.repair(str(tmp_path / "in.wav"), str(tmp_path / "out.wav"))
    assert done["pops_before"] >= 8
    assert done["pops_after"] <= max(2, 0.1 * done["pops_before"]), done
