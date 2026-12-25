"""The limits that belong to a speaker, a microphone and a taste stand in style/limits.json, limits.py reads them, and somebody else
sets his own in a file named by VP_LIMITS (review 2026-12-24: they were constants of five programs)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import limits

READ = ("import accepted, audio_mix, json, mic_repair, music_check as m, sfx_audible as s; print(json.dumps({'long': [m.MIN_DB, m.MAX_DB], 'short': [m.SHORT_MIN_DB, m.SHORT_MAX_DB], "
        "'max': accepted.MUSIC_DB_MAX, 'sfx': audio_mix.SFX_DB, 'per_min': [s.PER_MIN_MIN, s.PER_MIN_MAX], 'each': s.LONG_EACH_MIN, 'heard': [s.REL_MIN, s.REL_MAX], 'pops': mic_repair.GATE_PER_HOUR, "
        "'default': [audio_mix.default_music_db({'w': 1920, 'h': 1080}), audio_mix.default_music_db({'w': 1080, 'h': 1920})]}))")


def run(code: str, own: dict | str | None = None) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as d:
        env = {k: v for k, v in os.environ.items() if k != "VP_LIMITS"}
        if own is not None:
            f = Path(d) / "mine.json"; f.write_text(own if isinstance(own, str) else json.dumps(own)); env["VP_LIMITS"] = str(f)
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False, env=env, cwd=ROOT)


class Limits(unittest.TestCase):
    def test_the_values_a_film_is_held_to_without_a_file_of_your_own(self):
        """set by ear on this channel (NOTES_LOG 126, 181, 225, 226): a change here is a decision, not a refactor"""
        self.assertEqual(json.loads(run(READ).stdout), {"long": [14, 28], "short": [24, 31], "max": -18, "sfx": -10, "per_min": [{"long": 6, "short": 6}, {"long": 12, "short": 24}],
                                                        "each": 2, "heard": [-16, 0], "pops": 10, "default": [-13, -18]})

    def test_your_own_file_changes_only_what_it_names(self):
        r = run(READ, {"music": {"under_voice_db": {"short": [18, 26]}, "music_db": {"short": -14}, "music_db_max": {"short": -14}}, "microphone": {"pops_per_hour": 40},
                       "effects": {"per_minute": {"long": [2, 8]}, "heard_in_each_minute_of_a_long": 1}})
        got = json.loads(r.stdout)
        self.assertEqual((got["short"], got["long"], got["max"], got["default"], got["pops"]), ([18, 26], [14, 28], -14, [-13, -14], 40), r.stderr)
        self.assertEqual((got["per_min"], got["each"]), ([{"long": 2, "short": 6}, {"long": 8, "short": 24}], 1))

    def test_a_typo_or_a_wrong_kind_of_value_stops_by_name(self):
        for own, named in (({"musik": {}}, "musik"), ({"music": {"music_db": {"shorts": -14}}}, "music.music_db.shorts"), ({"music": {"music_db": {"short": "-14"}}}, "music.music_db.short"),
                           ({"music": {"under_voice_db": {"short": [31, 24]}}}, "music.under_voice_db.short"), ({"microphone": 10}, "microphone"), ("{bad", "the file")):
            r = run("import music_check", own)
            self.assertNotEqual(r.returncode, 0, own); self.assertIn(f"{named}:", r.stderr)

    def test_no_program_keeps_a_limit_of_its_own(self):
        """a constant typed in the code would be the old hole again: whoever sets the file would not know why nothing changes"""
        for name, constants in {"music_check.py": ("MIN_DB, MAX_DB", "SHORT_MIN_DB, SHORT_MAX_DB", "LEVEL_BAND_DB"), "accepted.py": ("MUSIC_DB_MAX",), "audio_mix.py": ("SFX_DB",),
                                "mic_repair.py": ("GATE_PER_HOUR",), "head_measure.py": ("K_TOP", "K_CHIN"), "sfx_audible.py": ("REL_MIN, REL_MAX", "MEDIAN_MAX", "HEARD_MIN", "LONG_EACH_MIN", "PER_MIN_MIN", "PER_MIN_MAX")}.items():
            code = (ROOT / name).read_text()
            for c in constants: self.assertRegex(code, rf"(?m)^{re.escape(c)} = .*limits\.get\(", f"{name}: {c}")
        self.assertRegex((ROOT / "music" / "make_beds.py").read_text(), r"limits\.get\(\"effects\", \"per_minute\"")

    def test_the_programs_in_gfx_get_the_same_values(self):
        r = subprocess.run([sys.executable, str(ROOT / "limits.py"), "--json"], capture_output=True, text=True, check=True, env={k: v for k, v in os.environ.items() if k != "VP_LIMITS"})
        self.assertEqual(json.loads(r.stdout), limits.load())
        self.assertEqual(limits.get("drawing"), {"centre_off_max": 0.12, "alone_off_max": 0.15, "row_width_min": 0.8, "bare_max": 0.39})
        self.assertEqual(limits.get("speaker"), {"hair_over_eyes": 3.4, "chin_under_mouth": 0.716})
        self.assertNotRegex((ROOT / "gfx" / "compose_lib.mjs").read_text(), r"(?m)^export const (?:COM_MAX|ORPHAN_OFF|USED_MIN|EMPTY_MAX)")

    def test_a_default_never_breaks_the_rule_beside_it(self):
        self.assertLessEqual(limits.get("music", "music_db", "short"), limits.get("music", "music_db_max", "short"))


if __name__ == "__main__":
    unittest.main()
