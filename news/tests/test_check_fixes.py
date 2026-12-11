"""v2 2026-12-11 false alarms: article text quoted on screen is not a block page; the description names the page on screen;
the speech check whispers each sentence clip of a joined WAV."""
import wave

import check_done
import description
import numpy as np


def test_quoted_article_phrase_is_not_a_block_page():
    segs = [{"actions": [{"scroll_text": "approves it with a Security Check such as Face ID"}, {"wait": 1}]}]
    quoted = check_done.quoted_text(segs)
    m = check_done.BLOCK_RE.search("... a security check such as Face ID ...")
    assert m and m.group(0).lower() in quoted
    assert "just a moment" not in quoted


def test_description_names_the_page_on_screen():
    seg = {"id": "12-wallet", "block": "Dla każdego", "url": "https://9to5mac.com/x",
           "sources": ["https://openai.com/y", "https://9to5mac.com/x"], "card": {"title": "Wallet"}}
    lines = description.sources([seg], every=False)
    assert "  na ekranie: https://9to5mac.com/x" in lines
    same = dict(seg, url="https://openai.com/y")
    assert not any("na ekranie" in x for x in description.sources([same], every=False))


def test_sentence_clips_split_at_exact_zero_gaps(tmp_path, monkeypatch):
    sr = 16000
    tone = (0.3 * np.sin(np.arange(sr) / 5)).astype(np.float32)
    x = np.concatenate([tone, np.zeros(sr, np.float32), tone])
    wav = tmp_path / "seg.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    out = tmp_path / "clips"
    out.mkdir()
    clips = check_done.sentence_clips(wav, out)
    assert len(clips) == 2 and all(c.exists() for c in clips)
