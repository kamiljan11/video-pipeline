"""sfx_precheck.py: the sound effects of a short, heard or not, before there is any music: the effects make_beds.py makes, the mix
assemble.py makes, the verdict of sfx_audible.py. On a generated voice and the built-in effects ("sfx_source": "synth")."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# a scene in which a thing comes in every three seconds, each of another make
THINGS = ("kartka", "waga", "sloik", "laptop", "polka", "kasa", "klienci", "kartka2", "waga2")
SPECS = [{"id": "c", "type": "scene", "dur": 29, "els": [{"k": "prop", "id": n, "at": 0, "acts": [{"do": "enter", "at": 1.0 + 3 * i, "from": "left"}]} for i, n in enumerate(THINGS)]}]


@unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
class SfxPrecheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.w = Path(cls.tmp.name)
        # a voice: tones between 120 and 900 Hz that rise and fall four times a second, a short rest every three seconds
        voice = "0.5*(sin(2*PI*140*t)+0.6*sin(2*PI*420*t)+0.3*sin(2*PI*900*t))*(0.55+0.45*sin(2*PI*4*t))*lt(mod(t,3),2.6)"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:r=30:d=30", "-f", "lavfi", "-i", f"aevalsrc='{voice}':s=48000:d=30",
                        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "pcm_s16le", str(cls.w / "rough.mkv")], check=True)
        (cls.w / "gfx_specs.json").write_text(json.dumps(SPECS))

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def run_it(self, sfx_db: float) -> subprocess.CompletedProcess:
        (self.w / "edl.json").write_text(json.dumps({"vertical": True, "w": 1080, "h": 1920, "sources": {"A": str(self.w / "rough.mkv")}, "segments": [{"src": "A", "in": 0.0, "out": 30.0, "zoom": 1.0}],
                                                     "overlays": [{"id": "c", "at": 0.5, "dur": 29}], "gfx_specs": str(self.w / "gfx_specs.json"), "sfx_source": "synth", "sfx_style": "v2", "sfx_db": sfx_db}))
        return subprocess.run([sys.executable, str(ROOT / "sfx_precheck.py"), str(self.w)], capture_output=True, text=True, check=False, timeout=120)

    def test_effects_nobody_hears_fail_and_the_level_it_names_passes(self):
        r = self.run_it(-34)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        named = re.search(r"set the plan's \"sfx_db\": (-?\d+) \(now -34", r.stdout); assert named, r.stdout
        r = self.run_it(float(named[1]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.w / "music.wav").exists() or (self.w / "sfx.wav").exists(), "the film's own sound is not touched")

    def test_a_cut_that_is_not_there_yet_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "edl.json").write_text(json.dumps({"segments": [{"in": 0, "out": 3}], "sfx_source": "synth"}))
            r = subprocess.run([sys.executable, str(ROOT / "sfx_precheck.py"), d], capture_output=True, text=True, check=False, timeout=120)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertIn("cannot measure", r.stderr)


if __name__ == "__main__":
    unittest.main()
