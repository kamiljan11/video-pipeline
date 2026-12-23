"""Generate one WAV per script segment with the cloned voice (VoxCPM2, reference clip from avatar-test).

usage: <venv-voxcpm>/bin/python tts.py script.json audio/
Loads the model once, splits each segment into sentences, joins them with short pauses.
Skips segments whose WAV exists AND whose .txt sidecar matches the current text (edited segments are regenerated).
"""
import json
import os
import re
import sys
from pathlib import Path

import paths
import soundfile as sf

AVATAR = paths.AVATAR
sys.path.insert(0, str(AVATAR / "voice"))
from text_norm import normalize_pl
from voice_joins import (  # how sentences are joined: fade + pause by punctuation
    join,
    sentences,
)

# voice reference: voice/ref_choice.txt may name another clip (path without extension, .wav + .txt next to it)
_choice = paths.EPISODE / "voice/ref_choice.txt"
_REF = Path(_choice.read_text().strip()) if _choice.exists() else AVATAR / "input/ref_voice_10s"
REF_WAV = str(_REF.with_suffix(".wav"))
REF_TXT = _REF.with_suffix(".txt").read_text(encoding="utf-8").strip()


# Acronyms read letter by letter the Polish way; left alone, the model reads them in English
# (Kamil 2026-12-11: "HR" came out as "haj er"). AI, GPT and FBI stay: Polish speakers say them the English way too.
SPELLED = {"HR": "ha er", "CV": "ce fał", "BP": "be pe", "PKO": "pe ka o", "AGH": "a gie ha", "API": "a pe i"}


def tts_device(choice: str | None) -> str | None:
    """Device for VoxCPM2. Default CPU: on 2026-12-12 a long generation on the GPU hung the whole GPU 5 times and
    killed the desktop (amdgpu MES firmware); on the CPU the same text is slower but safe. NEWS_TTS_DEVICE=gpu
    restores the library default."""
    return None if choice == "gpu" else "cpu"


def load_model():
    """The one place that loads the voice, so tts.py and voice_check.py always use the same device."""
    from voxcpm import VoxCPM
    device = tts_device(os.environ.get("NEWS_TTS_DEVICE"))
    # optimize = torch.compile plus a warm-up generation: on the CPU the load did not finish in 25 min (2026-12-23),
    # without it 45 s
    return VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, optimize=device is None, device=device)


def speakable(text: str) -> str:
    text = re.sub(r"\b(" + "|".join(SPELLED) + r")\b", lambda m: SPELLED[m.group(1)], text)
    text = re.sub(r"(\d)\.(\d)", r"\1 kropka \2", text)   # model versions: 6.2 -> 6 kropka 2
    text = re.sub(r"([A-Za-z])-(\d)", r"\1 \2", text)      # GPT-6 -> GPT 6
    return normalize_pl(text)


def main() -> None:
    for seg in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["segments"]:  # fail fast before the model loads
        paths.segment_id(seg["id"])
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    model = load_model()
    sr = model.tts_model.sample_rate
    # Re-read the script before every segment, so edits made while TTS runs are picked up.
    # A WAV counts as done only when its .txt sidecar holds exactly the current text.
    def todo():
        script = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        for seg in script["segments"]:
            out = out_dir / f"{paths.segment_id(seg['id'])}.wav"
            side = out.with_suffix(".txt")
            if not (out.exists() and side.exists() and side.read_text(encoding="utf-8") == seg["text"]):
                return seg
        return None
    while (seg := todo()) is not None:
        out = out_dir / f"{paths.segment_id(seg['id'])}.wav"
        if out.exists():
            print("STALE", seg["id"], "-> regenerate", flush=True)
        texts = sentences(seg["text"])
        parts = [model.generate(text=speakable(t), prompt_wav_path=REF_WAV, prompt_text=REF_TXT,
                                reference_wav_path=REF_WAV, cfg_value=2.0, inference_timesteps=10) for t in texts]
        tmp = out.with_suffix(".part.wav")
        sf.write(tmp, join(parts, texts, sr), sr)
        tmp.rename(out)
        out.with_suffix(".txt").write_text(seg["text"], encoding="utf-8")
        print("OK", seg["id"], flush=True)


if __name__ == "__main__":
    main()
