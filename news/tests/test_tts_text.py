"""speakable(): what the voice model is actually given. Needs the voice environment (soundfile + ~/Dane/avatar-test
text_norm): skipped where it is missing, e.g. in CI; run it with the VoxCPM venv on the laptop."""
import sys
import types

import pytest

pytest.importorskip("soundfile", reason="voice environment only (VoxCPM venv)")
try:
    import tts
except ModuleNotFoundError as e:  # text_norm lives in ~/Dane/avatar-test, outside the repo
    pytest.skip(f"voice clone code missing: {e}", allow_module_level=True)


def test_polish_acronyms_are_spelled_out():
    out = tts.speakable("AI w HR, czyli kto czyta CV.")
    assert "ha er" in out and "ce fał" in out and "HR" not in out


def test_acronyms_inside_words_are_left_alone():
    assert "ha er" not in tts.speakable("SCHRONISKO, HRABIA i CVS")


def test_voice_runs_on_cpu_unless_gpu_is_asked_for():
    assert tts.tts_device(None) == "cpu" and tts.tts_device("") == "cpu"
    assert tts.tts_device("gpu") is None


def test_loaded_model_gets_the_chosen_device(monkeypatch):
    seen = []
    fake = types.SimpleNamespace(VoxCPM=types.SimpleNamespace(from_pretrained=lambda *a, **kw: seen.append((kw["device"], kw["optimize"]))))
    monkeypatch.setitem(sys.modules, "voxcpm", fake)
    monkeypatch.delenv("NEWS_TTS_DEVICE", raising=False)
    tts.load_model()
    monkeypatch.setenv("NEWS_TTS_DEVICE", "gpu")
    tts.load_model()
    assert seen == [("cpu", False), (None, True)]
