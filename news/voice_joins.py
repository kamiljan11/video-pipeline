"""voice_joins.py: how sentences are joined in a segment WAV (the one place that knows it).

The TTS model speaks one sentence at a time and sometimes stops while the sound is still loud; joined with digital
silence that is a hard cut (Kamil 2026-12-11: "jak kończysz zdanie, to tak dziwnie, nienaturalnie ucinasz").
So every sentence ends with a short fade, and the pause after it depends on how the sentence ends.

    python3 voice_joins.py script.json audio/            # re-join existing WAVs in place (a joined file is left as it is; no model, no GPU)
    python3 voice_joins.py timeline script.json audio/   # audio/<id>.timeline.json: when each sentence is spoken (record.mjs syncs to it)
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

FADE_S = 0.09           # fade at the end of each sentence
HEAD_S = 0.008          # tiny fade-in, no click at the start
PAUSE = {".": 0.46, "!": 0.5, "?": 0.52, ":": 0.34}
PAUSE_DEFAULT = 0.46
BREATH_S = 0.5          # extra breath before a "so what for you" turn (tts.py)
BREATH_STARTS = ("Co z tego", "Co to znaczy")
JOIN_SLACK = 3          # samples: a faded end and a sentence start can each add an exact zero to a gap
MIN_GAP_S = 0.2         # a run of exact zeros at least this long is a join written by tts.py


def sentences(text):
    return [p for p in re.split(r"(?<=[.!?:])\s+", text.strip()) if p]


def pause_after(sentence, next_sentence=None):
    p = PAUSE.get(sentence.rstrip()[-1:], PAUSE_DEFAULT)
    if next_sentence and next_sentence.startswith(BREATH_STARTS):
        p += BREATH_S
    return p


def finish(wav, sr):
    """One sentence as the model gave it -> trailing silence trimmed, soft start, faded end."""
    x = np.asarray(wav, dtype=np.float32).copy()
    nz = np.flatnonzero(np.abs(x) > 1e-4)
    if nz.size == 0:
        return x[:0]
    x = x[: nz[-1] + 1]
    h = min(len(x), int(sr * HEAD_S))
    x[:h] *= np.linspace(0, 1, h, dtype=np.float32)
    f = min(len(x), int(sr * FADE_S))
    x[len(x) - f:] *= (np.cos(np.linspace(0, np.pi, f)) * 0.5 + 0.5).astype(np.float32)
    return x


def join(parts, texts, sr):
    """Finished sentences + their texts -> one segment, each followed by its pause."""
    out = []
    for i, (w, t) in enumerate(zip(parts, texts, strict=True)):
        nxt = texts[i + 1] if i + 1 < len(texts) else None
        out += [finish(w, sr), np.zeros(int(sr * pause_after(t, nxt)), dtype=np.float32)]
    return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)


def split_joined(x, sr, gaps=None):
    """A WAV written by tts.py -> its sentences (cut at runs of exact zeros >= MIN_GAP_S); gap lengths go to `gaps`."""
    zero = x == 0
    parts, start, i, n, min_run = [], 0, 0, len(x), int(sr * MIN_GAP_S)
    gaps = [] if gaps is None else gaps
    while i < n:
        if zero[i]:
            j = i
            while j < n and zero[j]:
                j += 1
            if j - i >= min_run:
                if i > start:
                    parts.append(x[start:i])
                    gaps.append(j - i)
                start = j
            i = j
        else:
            i += 1
    if start < n and np.any(x[start:] != 0):
        parts.append(x[start:])
    return parts


def rejoin_file(path, text):
    import soundfile as sf  # only the file step needs it (the venv has it; the pure functions do not)

    x, sr = sf.read(path, dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    gaps = []
    parts, texts = split_joined(x, sr, gaps), sentences(text)
    if len(parts) != len(texts):
        return f"skip {path.name}: {len(parts)} sound parts vs {len(texts)} sentences"
    want = [int(sr * pause_after(t, texts[i + 1] if i + 1 < len(texts) else None)) for i, t in enumerate(texts)]
    if len(gaps) == len(want) and all(abs(g - w) <= JOIN_SLACK for g, w in zip(gaps, want, strict=True)):
        return f"already joined {path.name}"  # a second run changes nothing
    y = join(parts, texts, sr)
    tmp = path.with_suffix(".part.wav")
    sf.write(tmp, y, sr)
    tmp.rename(path)
    return f"ok {path.name}: {len(x) / sr:.1f}s -> {len(y) / sr:.1f}s"


def timeline(parts, gaps, text, sr):
    """Sentences of `text` + their sound parts -> [[char_start, char_end, t_start, t_end], ...] (seconds into the WAV)."""
    out, pos, t = [], 0, 0.0
    for sent, part, gap in zip(sentences(text), parts, gaps + [0] * (len(parts) - len(gaps)), strict=True):
        c0 = text.index(sent, pos)
        pos = c0 + len(sent)
        t1 = t + len(part) / sr
        out.append([c0, pos, round(t, 3), round(t1, 3)])
        t = t1 + gap / sr
    return out


def write_timeline(path, text):
    import soundfile as sf

    x, sr = sf.read(path, dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    gaps = []
    parts = split_joined(x, sr, gaps)
    if len(parts) != len(sentences(text)):
        return f"no timeline {path.name}: {len(parts)} sound parts vs {len(sentences(text))} sentences (record.mjs estimates)"
    lead = int(np.flatnonzero(x)[0]) / sr  # zeros before the first sentence shift every sentence
    tl = [[a, b, round(c + lead, 3), round(d + lead, 3)] for a, b, c, d in timeline(parts, gaps, text, sr)]
    path.with_suffix(".timeline.json").write_text(json.dumps(tl), encoding="utf-8")
    return f"timeline {path.name}: {len(tl)} sentences"


def main():
    args = sys.argv[1:]
    step = rejoin_file
    if args and args[0] == "timeline":
        step, args = write_timeline, args[1:]
    script = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    audio = Path(args[1])
    for seg in script["segments"]:
        p = audio / f"{seg['id']}.wav"
        print(step(p, seg["text"]) if p.exists() else f"missing {p.name}", flush=True)


if __name__ == "__main__":
    main()
