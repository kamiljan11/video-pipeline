#!/usr/bin/env python3
"""check_done.py: is the episode finished? Runs the measurable done-criteria on out/odcinek.mp4.

    python3 check_done.py            # all checks; exit 0 = DONE (only the human steps remain), 1 = list of gaps
    python3 check_done.py --no-asr   # skip the speech check (whisper takes a few minutes)

Checks (each PASS / FAIL with the reason):
  1 voice-text   every segment WAV was generated from the current script text (audio/<id>.txt == text)
  2 speech       whisper transcript of each WAV covers the script: no run of >=10 script words missing
  3 picture      OCR of a frame every 10 s: no block page, consent or cookie banner on screen
  4 loudness     integrated -14 LUFS +-1, true peak <= -1.0 dBTP
  5 sources      every news segment names >=2 outlets on its card and its page is linked in opis-youtube.txt
  6 file         1920x1080 with audio; built after the last script/voice/recording change; each recording as long
                 as its voice; total length = intro + segments + gaps
  7 month        month_gate.py: each story dated inside the episode month (or a stated reason); no repeat of an earlier episode
Human steps that stay with Kamil: one full listen, the title, the AI-content box in YouTube Studio, publishing.
Report: check/report.md (+ check/frames.png contact sheet for a quick look).
"""
import difflib
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from urllib.parse import urlparse

import month_gate
import numpy as np
import paths
import voice_joins as vj

ROOT = paths.EPISODE  # episode folder (ADR-0050)
OUT = ROOT / "out/odcinek.mp4"
CHECK = ROOT / "check"
WHISPER = paths.WHISPER
GAP_S = 0.5  # build.sh GAP_S default
BLOCK_RE = re.compile(r"you have been blocked|unable to access|access denied|attention required|just a moment|"
                      r"verify you are human|checking your browser|security check|jesteś człowiekiem|"
                      r"weryfikacj\w* zabezpiecze", re.IGNORECASE)
CONSENT_RE = re.compile(r"accept all|akceptuj wszystk|zaakceptuj|zgadzam się|cookie settings|ustawienia cookies|"
                        r"we value your privacy|cenimy twoją prywatność|manage (cookie|consent)", re.IGNORECASE)
# Polish number words the voice reads and whisper writes as digits: ignored when looking for dropped text
NUM_RE = re.compile(r"^(zer|jed|dw|trz|czter|czw|pię|pięć|sze|sześ|sied|siód|osi|ośm|ósm|dziew|dzies|jedenast|"
                    r"nast|dziest|set|sta|stu|sto|tysi|milion|miliard|pierwsz|drug|trzec|kropk|procent|połow)", re.IGNORECASE)


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, check=False, **kw)


def wav_seconds(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def words(text):
    return re.findall(r"[a-ząćęłńóśźż0-9']+", text.lower())


def check_voice_text(segs):
    bad = []
    for s in segs:
        side = ROOT / f"audio/{s['id']}.txt"
        if not (ROOT / f"audio/{s['id']}.wav").exists() or not side.exists() or side.read_text(encoding="utf-8") != s["text"]:
            bad.append(s["id"])
    return not bad, f"{len(segs) - len(bad)}/{len(segs)} current" + (f"; stale: {', '.join(bad)}" if bad else "")


def sentence_clips(wav, out_dir):
    """audio/<id>.wav -> 16 kHz WAV per sentence (tts.py joins sentences with exact-zero gaps)."""
    with wave.open(str(wav)) as w:
        sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    clips = []
    for i, part in enumerate(vj.split_joined(x.astype(np.float32) / 32768, sr)):
        raw = out_dir / f"{i:04d}.raw.wav"
        with wave.open(str(raw), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((part * 32768).clip(-32768, 32767).astype("<i2").tobytes())
        q = out_dir / f"{i:04d}.wav"
        r = sh(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-ar", "16000", "-ac", "1", str(q)])
        if r.returncode:
            raise RuntimeError(f"ffmpeg 16k for {wav.name} #{i}: {r.stderr.strip()}")
        raw.unlink()
        clips.append(q)
    return clips


def transcribe(seg_id, text):
    """whisper transcript of audio/<id>.wav, sentence by sentence (whisper on a whole long WAV skips sentences:
    v2 2026-12-11, six segments reported "dropped text" that each sentence clip had in full).
    Cached per text hash so unchanged segments are not sent again."""
    key = hashlib.sha1(text.encode()).hexdigest()[:10]
    cache = CHECK / "asr" / f"{seg_id}.{key}.sent.txt"
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        clips = sentence_clips(ROOT / f"audio/{seg_id}.wav", Path(td))
        r = sh([sys.executable, str(WHISPER), "-np", "-otxt", *map(str, clips)], cwd=WHISPER.parent)
        if r.returncode:
            raise RuntimeError(f"whisper for {seg_id} exit {r.returncode}: {r.stderr.strip()[-300:]}")
        heard = " ".join(Path(f"{c}.txt").read_text(encoding="utf-8").strip() for c in clips if Path(f"{c}.txt").exists())
    cache.write_text(heard, encoding="utf-8")
    return heard


def missing_runs(script_text, heard_text):
    """runs of script words (number words ignored) that the transcript does not contain, longest first"""
    a = [w for w in words(script_text) if not NUM_RE.match(w)]
    b = [w for w in words(heard_text) if not re.search(r"\d", w) and not NUM_RE.match(w)]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    runs, covered = [], 0
    for op, i1, i2, _, _ in sm.get_opcodes():
        if op == "equal":
            covered += i2 - i1
        elif op in ("delete", "replace") and i2 - i1 >= 10:
            runs.append(" ".join(a[i1:i2]))
    return covered / max(1, len(a)), sorted(runs, key=len, reverse=True)


def check_speech(segs):
    fails, lines = [], []
    for s in segs:
        cov, runs = missing_runs(s["text"], transcribe(s["id"], s["text"]))
        lines.append(f"{s['id']}: {cov:.0%} words matched")
        if runs:
            fails.append(s["id"])
            lines += [f"   missing: \"{r[:160]}\"" for r in runs[:3]]
    return not fails, (f"dropped text in: {', '.join(fails)}" if fails else "no dropped text"), lines


def quoted_text(segs):
    """article sentences the script highlights on screen (scroll_text), lowercased"""
    return " ".join(a.get("scroll_text", "") for s in segs for a in s.get("actions", [])).lower()


def check_picture(segs):
    fr = CHECK / "frames"
    fr.mkdir(parents=True, exist_ok=True)
    for f in fr.glob("*.png"):
        f.unlink()
    r = sh(["ffmpeg", "-y", "-v", "error", "-i", str(OUT), "-vf", "fps=1/10", str(fr / "f%04d.png")])
    if r.returncode:
        return False, f"frame extraction failed: {r.stderr.strip()}", []
    sh(["ffmpeg", "-y", "-v", "error", "-i", str(OUT), "-vf", "fps=1/30,scale=384:-1,tile=6x7:padding=3",
        "-frames:v", "1", str(CHECK / "frames.png")])
    hits = []
    quoted = quoted_text(segs)  # v2 12-wallet: the article itself says "a security check such as Face ID"
    frames = sorted(fr.glob("*.png"))
    for f in frames:
        t = (int(f.stem[1:]) - 1) * 10
        txt = sh(["tesseract", str(f), "-", "-l", "pol+eng", "--psm", "3"]).stdout
        for name, rx in (("block page", BLOCK_RE), ("consent/cookies", CONSENT_RE)):
            m = rx.search(txt)
            if m and m.group(0).lower() not in quoted:
                hits.append(f"{t // 60}:{t % 60:02d} {name}: \"{m.group(0)}\"")
    return not hits, f"{len(frames)} frames OCR'd, {len(hits)} problems", hits


def check_loudness():
    r = sh(["ffmpeg", "-nostats", "-i", str(OUT), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    if not i or not tp:
        return False, "could not measure (no ebur128 summary)"
    lufs, peak = float(i[-1]), float(tp[-1])
    return abs(lufs + 14) <= 1 and peak <= -1.0, f"{lufs:.1f} LUFS (target -14 +-1), true peak {peak:.1f} dBTP (max -1.0)"


def check_sources(segs):
    opis = (ROOT / "opis-youtube.txt").read_text(encoding="utf-8")
    bad, exempt = [], []
    for s in segs:
        if s.get("sources_exempt"):
            exempt.append(f"{s['id']} ({s['sources_exempt']})")
            continue
        outlets = [x for x in re.split(r"[,;]| wg ", (s.get("card") or {}).get("source", "")) if x.strip()]
        host = (urlparse(s["url"]).hostname or "").removeprefix("www.")
        why = []
        if len(outlets) < 2:
            why.append(f"card names {len(outlets)} outlet(s)")
        if s["url"] not in opis and host not in opis:
            why.append(f"{host} not in opis-youtube.txt")
        if why:
            bad.append(f"{s['id']}: {'; '.join(why)}")
    msg = f"{len(segs) - len(bad) - len(exempt)} news segments ok, exempt: {', '.join(exempt) or 'none'}"
    return not bad, msg, bad


def check_file(segs):
    probs = []
    pr = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                        "-of", "json", str(OUT)]).stdout or "{}")
    streams = pr.get("streams", [])
    v = [s for s in streams if s.get("codec_type") == "video"]
    if not v or (v[0].get("width"), v[0].get("height")) != (1920, 1080):
        probs.append(f"video is not 1920x1080: {v[0] if v else 'no video stream'}")
    if not any(s.get("codec_type") == "audio" for s in streams):
        probs.append("no audio stream")
    dur = float(pr.get("format", {}).get("duration", 0))
    built = OUT.stat().st_mtime
    inputs = [ROOT / "script.json", ROOT / "video/meta.json", *[ROOT / f"audio/{s['id']}.wav" for s in segs]]
    newer = [p.relative_to(ROOT).as_posix() for p in inputs if p.exists() and p.stat().st_mtime > built]
    if newer:
        probs.append(f"changed after the build: {', '.join(newer[:6])}")
    meta = json.loads((ROOT / "video/meta.json").read_text())
    expect = float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                       str(ROOT / "intro/intro.mp4")]).stdout or 0)
    for s in segs:
        m, wav = meta.get(s["id"]), ROOT / f"audio/{s['id']}.wav"
        if not m:
            probs.append(f"{s['id']}: not recorded")
            continue
        expect += m["seconds"] + GAP_S
        tail = 20 if s["id"].endswith("koniec") else 0.6  # record.mjs: voice + 0.6 s (+20 s end screen on the outro)
        if wav.exists() and abs(m["seconds"] - wav_seconds(wav) - tail) > 0.3:
            probs.append(f"{s['id']}: recording {m['seconds']:.1f} s != voice {wav_seconds(wav):.1f} s + {tail} s (re-record)")
    if abs(dur - expect) > 3:
        probs.append(f"length {dur:.0f} s, expected {expect:.0f} s")
    return not probs, f"{int(dur // 60)}:{int(dur % 60):02d} min, 1080p", probs


def main():
    asr = "--no-asr" not in sys.argv
    CHECK.mkdir(exist_ok=True)
    if not OUT.exists():
        sys.exit("FAIL: out/odcinek.mp4 does not exist (run ./run_all.sh final)")
    segs = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))["segments"]
    results = []

    def add(n, name, res):
        ok, msg, *det = res
        results.append((n, name, ok, msg, det[0] if det else []))
        print(f"[{'PASS' if ok else 'FAIL'}] {n} {name}: {msg}", flush=True)

    add(1, "voice-text", check_voice_text(segs))
    if asr:
        try:
            add(2, "speech", check_speech(segs))
        except RuntimeError as e:
            add(2, "speech", (False, f"could not run: {e}"))
    add(3, "picture", check_picture(segs))
    add(4, "loudness", check_loudness())
    add(5, "sources", check_sources(segs))
    add(6, "file", check_file(segs))
    add(7, "month", month_gate.check(json.loads((ROOT / "script.json").read_text(encoding="utf-8")), month_gate.load_history()))

    done = all(r[2] for r in results) and asr
    rep = ["# check_done: " + ("DONE, only the human steps remain" if done else "NOT DONE"), ""]
    for n, name, ok, msg, det in results:
        rep.append(f"- **{'PASS' if ok else 'FAIL'}** {n} {name}: {msg}")
        rep += [f"  - {d}" for d in det if not ok or name == "speech"]
    if not asr:
        rep.append("- **SKIPPED** 2 speech (--no-asr): DONE needs it")
    rep += ["", "## Kamil", "- [ ] one full listen", "- [ ] title", "- [ ] YouTube Studio: altered/synthetic content = yes",
            "- [ ] publish", "", "Contact sheet: check/frames.png"]
    (CHECK / "report.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("DONE: only the human steps remain" if done else "NOT DONE: see check/report.md")
    sys.exit(0 if done else 1)


if __name__ == "__main__":
    main()
