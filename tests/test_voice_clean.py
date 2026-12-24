"""voice_clean.py: the voice through DeepFilterNet before the chain; a missing binary stops the render, named."""
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import edl_guard
import voice_clean

# stands in for deep-filter: writes <out>/<name> at half the level and records its arguments
STUB = """#!/bin/sh
echo "$@" > "$(dirname "$0")/args.txt"
[ "$1" = "-D" ] && [ "$2" = "-o" ] || exit 9
mkdir -p "$3" && ffmpeg -v error -y -i "$4" -af volume=0.5 "$3/$(basename "$4")"
"""


class VoiceCleanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="voice-clean-test-"))
        self.media = self.tmp / "rough.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=1", "-c:a", "aac", str(self.media)], check=True)
        self.exe = self.tmp / "deep-filter"
        self.exe.write_text(STUB); self.exe.chmod(self.exe.stat().st_mode | stat.S_IXUSR)

    def level(self, f: Path) -> float:
        r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", str(f), "-af", "astats=measure_overall=RMS_level:measure_perchannel=none",
                            "-f", "null", "-"], capture_output=True, text=True, check=True)
        return float(r.stderr.rsplit("RMS level dB:", 1)[1].split()[0])

    def test_the_cleaned_voice_is_what_the_binary_wrote(self):
        with mock.patch.dict(os.environ, {"VP_DEEP_FILTER": str(self.exe)}):
            dst = voice_clean.clean(str(self.media), str(self.tmp / "rough.voice.wav"))
        self.assertAlmostEqual(self.level(Path(dst)), self.level(self.media) - 6.0, delta=1.0)  # the stub's volume=0.5
        self.assertTrue((self.tmp / "args.txt").read_text().startswith("-D -o "))  # -D: the model's delay taken back

    def test_holes_between_the_pieces_stay_as_silence(self):
        # whole long 2026-11-14: the rough cut's sound had holes between its 338 pieces; closed, the voice ran 39 ms ahead
        piece, lst, holed = self.tmp / "piece.mkv", self.tmp / "pieces.txt", self.tmp / "holed.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=1", "-c:a", "pcm_s16le", str(piece)], check=True)
        lst.write_text(f"file {piece}\nduration 1.04\nfile {piece}\nduration 1.04\nfile {piece}\n")  # 3 x 1 s, each 40 ms after the last one's end
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(holed)], check=True)
        with mock.patch.dict(os.environ, {"VP_DEEP_FILTER": str(self.exe)}):
            out = voice_clean.clean(str(holed), str(self.tmp / "holed.voice.wav"))
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                                   capture_output=True, text=True, check=True).stdout)
        self.assertAlmostEqual(dur, 3.08, delta=0.01)  # holes closed: 3.00 s

    def test_a_missing_binary_stops_with_its_path(self):
        with mock.patch.dict(os.environ, {"VP_DEEP_FILTER": str(self.tmp / "nope")}), self.assertRaises(SystemExit) as e:
            voice_clean.clean(str(self.media), str(self.tmp / "v.wav"))
        self.assertIn(str(self.tmp / "nope"), str(e.exception))
        self.assertFalse((self.tmp / "v.wav").exists())

    def test_a_failing_binary_stops_and_writes_nothing(self):
        self.exe.write_text("#!/bin/sh\necho broken model >&2\nexit 3\n")
        with mock.patch.dict(os.environ, {"VP_DEEP_FILTER": str(self.exe)}), self.assertRaises(SystemExit) as e:
            voice_clean.clean(str(self.media), str(self.tmp / "v.wav"))
        self.assertIn("broken model", str(e.exception))
        self.assertFalse((self.tmp / "v.wav").exists())

    def test_the_guard_knows_the_key_and_the_default_chain(self):
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        self.assertEqual(edl_guard.problems({**base, "voice_clean": "dfn", "audio": voice_clean.CHAIN, "mic_raw": "phone, no noise filter"}), [])
        for bad in ("resemble", True, 1, ""):
            self.assertTrue(any("voice_clean" in p for p in edl_guard.problems({**base, "voice_clean": bad})), bad)
        self.assertNotIn("afftdn", voice_clean.CHAIN); self.assertNotIn("acompressor", voice_clean.CHAIN)

    def test_a_boost_on_a_cleaned_mic_is_refused(self):  # Kamil 2026-12-05 NOTES_LOG 121: the mic already removes noise
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        mic = lambda **e: [p for p in edl_guard.problems({**base, **e}) if "NOTES_LOG 121" in p]
        old = "highpass=f=70,afftdn=nf=-30,acompressor=threshold=-20dB:ratio=3:attack=10:release=150:makeup=2,loudnorm=I=-14:TP=-1.0:LRA=9"
        self.assertIn("acompressor, afftdn", mic(audio=old)[0])  # the default chain of every short before 2026-12-05
        self.assertTrue(mic(voice_clean="dfn"))
        self.assertTrue(mic(audio=old, mic_raw="raw"))  # a reason under 10 chars is no reason
        self.assertEqual(mic(audio=old, mic_raw="phone recording, no noise filter"), [])
        self.assertEqual(mic(audio=voice_clean.CHAIN), []); self.assertEqual(mic(), [])
        self.assertEqual(mic(audio=123), []); self.assertTrue(edl_guard.problems({**base, "audio": ["afftdn"]}))  # r4: named, no crash
        self.assertFalse(set(voice_clean.ENHANCE) & set(voice_clean.CHAIN.replace("=", ",").split(",")))  # the default is loudness only
        self.assertNotIn("afftdn", (ROOT / "audio_mix.py").read_text().split("audio = edl.get(\"audio\"")[1].split("\n")[0])


if __name__ == "__main__":
    unittest.main()


class VoiceRepairTest(unittest.TestCase):
    """voice_clean "repair" (mic_repair.py, Kamil 2026-12-16 "czy jest bramka, co sprawdzi czy pluję do mikrofonu i to naprawi?")"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="voice-repair-test-"))
        self.media = self.tmp / "rough.mkv"  # pink noise with a voice-like low body (from 90 Hz) and two 60 Hz thumps
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anoisesrc=d=12:c=pink:a=0.05:seed=3", "-f", "lavfi",
                        "-i", "sine=f=60:d=12", "-filter_complex",
                        "[0]highpass=f=90[v];[1]volume='if(between(t,3,3.05)+between(t,8,8.05),0.3,0)':eval=frame[p];[v][p]amix=inputs=2:normalize=0",
                        "-c:a", "aac", "-b:a", "256k", str(self.media)], check=True)

    def test_repair_writes_the_voice_and_lowers_the_pops(self):
        dst = voice_clean.repair(str(self.media), str(self.tmp / "v.wav"))
        self.assertTrue(Path(dst).stat().st_size > 1000)
        import mic_repair
        L, M, _ = mic_repair.frames_db(mic_repair.read(dst))
        self.assertEqual(mic_repair.events(mic_repair.pops(L, M)), [])

    def test_pops_left_after_the_repair_stop_the_render(self):
        with mock.patch("mic_repair.repair", return_value={"pops_before": 20, "pops_after": 5, "tone_db": [0, 0], "level_db": [0, 0]}), \
             self.assertRaises(SystemExit) as e:
            voice_clean.repair(str(self.media), str(self.tmp / "v.wav"))
        self.assertIn("5 pops left of 20", str(e.exception))
        with mock.patch("mic_repair.repair", return_value={"pops_before": 20, "pops_after": 2, "tone_db": [0, 0], "level_db": [0, 0]}):
            voice_clean.repair(str(self.media), str(self.tmp / "v.wav"))  # 2 of 20: within the gate

    def test_the_guard_takes_repair_with_a_reason_only(self):
        base = {"sources": {"A": "a.mp4"}, "segments": [{"src": "A", "in": 0.0, "out": 1.0}]}
        self.assertEqual(edl_guard.problems({**base, "voice_clean": "repair", "mic_raw": "hand-held microphone: 59 pops, tone +10 dB (mic_repair --scan)"}), [])
        self.assertTrue(any("NOTES_LOG 121" in p for p in edl_guard.problems({**base, "voice_clean": "repair"})))
