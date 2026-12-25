"""readiness.py: an item counts as done only while its gate file exists and holds its token (phase A, Kamil 2026-12-05)."""
import contextlib
import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import readiness


class ReadinessTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "style").mkdir()
        (self.d / "gate.py").write_text("def r_calm_music(): pass\n# r_old_rule was here\ndef r_hook_long(): pass\nRULES = [r_calm_music, r_hook_long]\n")
        (self.d / "side.py").write_text("def r_side(): pass\nSIDE = [r_side]\n")
        (self.d / "run_short.sh").write_text("step accepted python3 gate.py .\n# step side python3 side.py\n")
        (self.d / "style/NOTES_LOG.md").write_text("| 1 | x | y | z | a | b | zrobione |\n| 2 | x | y | z | a | b | do zrobienia |\n")

    def write(self, kamil, refs=()):
        (self.d / "style/readiness_kamil.json").write_text(json.dumps(kamil))
        (self.d / "style/readiness_refs.json").write_text(json.dumps(list(refs)))

    def state(self):
        return {i["id"]: i["state"] for i in readiness.items(self.d)}

    def test_a_gate_counts_only_while_its_token_is_in_the_file(self):
        self.write([{"id": "K1", "quote": "muzyka za głośna", "requirement": "quiet bed", "gate": {"file": "gate.py", "token": "r_calm_music"}},
                    {"id": "K2", "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_renamed"}},
                    {"id": "K3", "quote": "q", "requirement": "r", "gate": {"file": "gone.py", "token": "x"}},
                    {"id": "K4", "quote": "q", "requirement": "r", "gate": None, "why_no_gate": "nothing measures it"},
                    {"id": "K5", "quote": "q", "requirement": "r", "gate": None, "skip": "long only, shorts first (ADR-0038)", "scope": "long"}])
        self.assertEqual({k: v for k, v in self.state().items() if k.startswith("K")}, {"K1": "done", "K2": "open", "K3": "open", "K4": "open", "K5": "skipped"})

    def test_a_missing_item_list_is_open_not_silently_empty(self):
        self.write([])
        (self.d / "style/readiness_refs.json").unlink()
        self.assertIn("missing", self.state().values())

    def test_report_names_every_item_and_the_notes_log_counts(self):
        self.write([{"id": "K1", "quote": "q", "requirement": "quiet | calm", "gate": {"file": "gate.py", "token": "r_calm_music"}}],
                   [{"id": "R1", "source": "s", "lesson": "hook in 3 s", "gate": None, "why_no_gate": "w"}])
        md = readiness.report(readiness.items(self.d), readiness.notes_rows(self.d))
        self.assertIn("| K1 | done | quiet / calm | `gate.py` › `r_calm_music` |", md)
        self.assertIn("| R1 | open | hook in 3 s | w |", md)
        self.assertIn("do zrobienia 1, zrobione 1", md)

    def test_an_empty_list_is_missing(self):
        self.write([], [])
        self.assertEqual(set(self.state().values()), {"missing", "open"})  # open = NOTES_LOG row 2

    def test_an_open_notes_log_row_is_open_until_an_item_gates_it(self):
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}}], [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertEqual(self.state()["NOTES_LOG 2"], "open")
        self.write([{"id": "K1", "notes_log": 2, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}}], [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertNotIn("NOTES_LOG 2", self.state())

    def test_a_done_notes_log_row_with_its_gate_only_in_prose_is_open(self):  # Kamil 2026-12-05: 56 "zrobione" rows nothing re-checked
        self.write([{"id": "K1", "notes_log": 2, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}}], [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertEqual(self.state()["NOTES_LOG 1"], "open")
        self.write([{"id": "K1", "notes_log": 2, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}},
                    {"id": "L1", "notes_log": 1, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_old_rule"}}], [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertEqual(self.state()["NOTES_LOG 1"], "open")  # a gate that only sits in a comment does not cover the row
        self.write([{"id": "K1", "notes_log": 2, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}},
                    {"id": "L1", "notes_log": 1, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_hook_long"}}], [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertNotIn("NOTES_LOG 1", self.state())

    def test_an_orchestrator_ask_in_the_inbox_blocks_like_a_preview_note(self):  # NOTES_LOG 126: "short": "ORCH" lines
        base = [{"id": "K1", "notes_log": 2, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}},
                {"id": "L1", "notes_log": 1, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_hook_long"}}]
        (self.d / "style/kamil_inbox.jsonl").write_text('{"id": "orch-ref-gaps", "short": "ORCH", "work": "asks.md", "t": 0, "words": "", "text": "cards too small"}\n')
        self.write(base, [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertEqual(self.state()["INBOX orch-ref-gaps"], "inbox")
        self.write([*base, {"id": "K9", "quote": "cards too small", "requirement": "r", "inbox": ["orch-ref-gaps"], "gate": {"file": "gate.py", "token": "r_calm_music"}}],
                   [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertNotIn("INBOX orch-ref-gaps", self.state())

    def test_a_demo_run_kamil_asked_for_goes_on_with_the_inbox_open_and_no_other_run_does(self):  # NOTES_LOG 130
        import contextlib
        import io
        import os
        self.write([{"id": "K1", "notes_log": 2, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}},
                    {"id": "L1", "notes_log": 1, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_hook_long"}}],
                   [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        (self.d / "style/kamil_inbox.jsonl").write_text('{"id": "n1", "short": "D1", "t": 1, "text": "za male"}\n')
        demo, other = self.d / "w_demo", self.d / "w_other"
        demo.mkdir(); other.mkdir()

        def run(cwd, rows):
            (self.d / "style/demo_runs.json").write_text(json.dumps(rows))
            old, root = os.getcwd(), readiness.ROOT
            os.chdir(cwd); readiness.ROOT = self.d
            try:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    return readiness.main(["--check"]), out.getvalue()
            finally:
                os.chdir(old); readiness.ROOT = root
        today = datetime.datetime.now().astimezone().date()
        row = {"work": str(demo), "quote": "zrob mi dwa shorty", "date": today.isoformat()}
        rc, out = run(demo, [row])
        self.assertEqual(rc, 0); self.assertIn("DEMO run", out); self.assertIn("1 inbox notes not learned", out)
        self.assertEqual(run(other, [row])[0], 1)  # every other work dir still waits for the notes
        self.assertEqual(run(demo, [{"work": str(demo), "date": today.isoformat()}])[0], 1)  # no words of Kamil's: no demo
        stale = (today - datetime.timedelta(days=readiness.DEMO_DAYS + 1)).isoformat()
        self.assertEqual(run(demo, [{**row, "date": stale}])[0], 1)  # the ask ran out: a stale entry never reopens the gate
        self.assertEqual(run(demo, [{**row, "date": "wczoraj"}])[0], 1)
        self.assertTrue(readiness.demo_fresh("2026-12-05", datetime.date(2026, 12, 7)))
        self.assertFalse(readiness.demo_fresh("2026-12-08", datetime.date(2026, 12, 7)))  # a date ahead is not an ask
        self.assertEqual(run(demo, [row, {**row, "work": str(other)}, {**row, "work": str(self.d)}])[0], 1)  # three = a batch

    def test_an_inbox_line_without_an_id_is_its_own_note_not_a_crash(self):  # pg-review session data-2
        base = [{"id": "K1", "notes_log": 2, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}}]
        (self.d / "style/kamil_inbox.jsonl").write_text('{"text": "a"}\n{"text": "b"}\n[1, 2]\n{"id": 7, "text": "c"}\n')
        self.write(base, [])
        st = self.state()
        self.assertEqual(len([k for k in st if k.startswith("INBOX bad")]), 4)  # none merged into another, none dropped

    def test_a_note_sent_from_the_preview_blocks_a_full_render_until_learned(self):  # Kamil 2026-12-05, NOTES_LOG 124
        base = [{"id": "K1", "notes_log": 2, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music"}},
                {"id": "L1", "notes_log": 1, "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_hook_long"}}]
        refs = [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}]
        (self.d / "style/kamil_inbox.jsonl").write_text('{"id": "a1", "short": "D1", "t": 3.2, "text": "napis na twarzy"}\nnot json\n'
                                                     '{"id": "a1", "short": "D1", "t": 3.2, "text": "napis na twarzy"}\n')  # sent twice
        self.write(base, refs)
        st = self.state()
        self.assertEqual(len([k for k in st if k.startswith("INBOX")]), 2)  # the note sent twice is one note (pg-review r2 data-1)
        bad = next(k[6:] for k in st if k.startswith("INBOX bad"))  # id from the text: a line added above keeps it
        self.assertEqual((st["INBOX a1"], st["INBOX " + bad]), ("inbox", "inbox"))  # an unreadable line is a note too, not dropped
        old = readiness.ROOT
        try:
            readiness.ROOT = self.d
            import io
            from contextlib import redirect_stdout
            with redirect_stdout(io.StringIO()):
                self.assertEqual(readiness.main(["--check"]), 1)  # a dry run waits too: seven shorts repeated two shorts' notes (NOTES_LOG 126)
                self.assertEqual(readiness.main(["--check", "--full"]), 1)  # a full render waits for the lesson
        finally:
            readiness.ROOT = old
        self.write([*base, {"id": "K9", "quote": "napis na twarzy", "requirement": "r", "inbox": ["a1"], "gate": {"file": "gate.py", "token": "r_renamed"}},
                    {"id": "K10", "quote": "x", "requirement": "r", "inbox": [bad], "gate": None, "one_off": "a typo in one card"}], refs)
        self.assertEqual(self.state()["INBOX " + bad], "inbox")  # one_off without the film fixed is not learned (pg-review product-1)
        self.write([*base, {"id": "K9", "quote": "napis na twarzy", "requirement": "r", "inbox": ["a1"], "gate": {"file": "gate.py", "token": "r_renamed"}},
                    {"id": "K10", "quote": "x", "requirement": "r", "inbox": [bad], "gate": None, "one_off": "a typo in one card", "fixed": "work_short4 gen.py"}], refs)
        st = self.state()
        self.assertEqual(st["INBOX a1"], "inbox")  # its gate does not exist: not learned
        self.assertNotIn("INBOX " + bad, st); self.assertEqual(st["K10"], "skipped")  # one film's fix, listed for Kamil
        self.write([*base, {"id": "K9", "quote": "napis na twarzy", "requirement": "r", "inbox": ["a1", bad], "gate": {"file": "gate.py", "token": "r_calm_music"}}], refs)
        self.assertFalse([k for k in self.state() if k.startswith("INBOX")])

    def test_a_token_only_in_a_comment_or_inside_a_longer_name_is_no_gate(self):
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_old_rule"}},
                    {"id": "K2", "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_hook"}}])
        st = self.state()
        self.assertEqual((st["K1"], st["K2"]), ("open", "open"))

    def test_a_report_only_check_is_no_gate(self):
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_calm_music", "enforced": False}}])
        self.assertEqual(self.state()["K1"], "open")

    def test_a_gate_the_shorts_loop_does_not_run_is_no_gate(self):
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": {"file": "side.py", "token": "r_side"}}])
        self.assertEqual(self.state()["K1"], "open")
        self.assertIn("not run by run_short.sh", next(i["why"] for i in readiness.items(self.d) if i["id"] == "K1"))

    def test_a_notes_log_that_no_longer_parses_is_an_error(self):
        (self.d / "style/NOTES_LOG.md").write_text("row 1: zrobione\n")
        self.write([])
        with self.assertRaises(SystemExit):
            readiness.items(self.d)

    def test_film_check_and_style_diff_gates_are_read_from_their_switch(self):  # not a hand-set "enforced" flag
        (self.d / "film_check.py").write_text("def scene_beat(): pass\n")
        (self.d / "style_diff.py").write_text('METRICS = ["cuts.per_min"]\n')
        (self.d / "style/checklist.json").write_text(json.dumps({"items": [{"id": "short.scene_beat", "fmt": "short", "metric": "scene_beat", "level": "warn"}]}))
        (self.d / "run_short.sh").write_text('step film_check python3 "$P/film_check.py" . short\nstep style_diff python3 "$P/style_diff.py" "$out"\n')
        self.write([], [{"id": "R14", "source": "s", "lesson": "l", "gate": {"file": "film_check.py", "token": "scene_beat", "kind": "film_check"}},
                        {"id": "R10", "source": "s", "lesson": "l", "gate": {"file": "style_diff.py", "token": "cuts.per_min", "kind": "style_diff"}}])
        self.assertEqual((self.state()["R14"], self.state()["R10"]), ("open", "open"))  # a warning, a report
        (self.d / "style/checklist.json").write_text(json.dumps({"items": [{"id": "short.scene_beat", "fmt": "short", "metric": "scene_beat"}]}))
        (self.d / "run_short.sh").write_text('step film_check python3 "$P/film_check.py" . short\nstep style_diff python3 "$P/style_diff.py" "$out" --plan plan.json\n')
        self.assertEqual((self.state()["R14"], self.state()["R10"]), ("done", "done"))

    def test_deferred_is_listed_and_fails_only_the_phase_d_check(self):
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": None, "defer": "phase C builds the form", "defer_phase": "C"}],
                   [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "rejected: x"}])
        st = self.state()
        self.assertEqual((st["K1"], st["R1"]), ("deferred", "skipped"))
        md = readiness.report(readiness.items(self.d), readiness.notes_rows(self.d))
        self.assertIn("deferred 1", md); self.assertIn("| K1 | deferred |", md)

    def test_a_remark_deferred_to_the_next_long_fails_the_long_only(self):
        self.write([{"id": "K1", "notes_log": 1, "quote": "q", "requirement": "r", "gate": None, "defer": "Kamil: nastepnym razem na longu",
                     "defer_phase": "next_long"}], [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertEqual(self.state()["K1"], "deferred")
        (self.d / "style/NOTES_LOG.md").write_text("| 1 | x | y | z | a | b | do zrobienia |\n")  # no done row without its gate
        out = io.StringIO()
        with mock.patch.object(readiness, "ROOT", self.d), contextlib.redirect_stdout(out):
            self.assertEqual(readiness.main(["--check"]), 0, out.getvalue())  # a short's run is not stopped
            self.assertEqual(readiness.main(["--check", "--film", "long"]), 1)  # the long's is

    def test_a_remark_for_this_long_needs_its_fix_in_the_film_too(self):  # its row stays open until the film carries it
        (self.d / "gate.py").write_text("def r_level(): pass\nRULES = [r_level]\n")
        self.write([{"id": "K1", "notes_log": 1, "quote": "q", "requirement": "r", "film_fix": "long",
                     "gate": {"file": "gate.py", "token": "r_level", "kind": "accepted"}}],
                   [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "x"}])
        self.assertEqual(self.state()["K1"], "done")
        notes = self.d / "style/NOTES_LOG.md"
        notes.write_text("| 1 | x | y | z | a | b | do zrobienia |\n")
        out = io.StringIO()
        with mock.patch.object(readiness, "ROOT", self.d), contextlib.redirect_stdout(out):
            self.assertEqual(readiness.main(["--check"]), 0, out.getvalue())  # the shorts are not stopped by a long's film fix
            self.assertEqual(readiness.main(["--check", "--film", "long"]), 0)  # a dry run is how the fix gets in
            self.assertEqual(readiness.main(["--check", "--film", "long", "--render"]), 1)  # the full render waits for it
            notes.write_text("| 1 | x | y | z | a | b | zrobione |\n")
            self.assertEqual(readiness.main(["--check", "--film", "long", "--render"]), 0, out.getvalue())
        self.assertIn("the fix is not in this long yet", out.getvalue())

    def test_a_rule_defined_but_never_used_is_not_armed(self):  # pg-review r3 code-1: r_dead out of accepted.RULES stayed done
        (self.d / "gate.py").write_text("def r_dead(): pass\ndef r_live(): pass\nRULES = [r_live]\n")
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_dead", "kind": "accepted"}},
                    {"id": "K2", "quote": "q", "requirement": "r", "gate": {"file": "gate.py", "token": "r_live", "kind": "accepted"}}])
        st = self.state()
        self.assertEqual((st["K1"], st["K2"]), ("open", "done"))
        (self.d / "side.py").write_text("from gate import r_dead\nr_dead()\n")  # an export another script calls is used
        self.assertEqual(self.state()["K1"], "done")

    def test_a_gate_looser_than_its_lesson_is_deferred_not_done(self):  # pg-review r3 product-1: R12 8 s vs refs 5 s
        self.write([], [{"id": "R1", "source": "s", "lesson": "l", "gate": {"file": "gate.py", "token": "r_calm_music"},
                         "gap": "gate at 8 s, refs 5 s", "defer_phase": "B"},
                        {"id": "R2", "source": "s", "lesson": "l", "gate": {"file": "gate.py", "token": "r_calm_music"}, "gap": "x"}])
        st = self.state()
        self.assertEqual((st["R1"], st["R2"]), ("deferred", "open"))  # a gap with no phase to close it has no owner

    def test_rejected_kamil_remarks_are_listed_for_him_on_top(self):  # pg-review r3 product-2
        self.write([{"id": "K9", "quote": "q", "requirement": "covers", "gate": None, "skip": "publishing package", "scope": "publishing"}])
        md = readiness.report(readiness.items(self.d), readiness.notes_rows(self.d))
        self.assertLess(md.index("- **K9** (publishing) covers: publishing package"), md.index("## Kamil's remarks ("))

    def test_a_kamil_remark_on_the_short_is_never_skipped(self):  # pg-review r4 product-3: K66 logo skipped by the session
        self.write([{"id": "K1", "quote": "q", "requirement": "logo whale", "gate": None, "skip": "no logo file"},
                    {"id": "K2", "quote": "q", "requirement": "long captions", "gate": None, "skip": "long only", "scope": "long"}],
                   [{"id": "R1", "source": "s", "lesson": "l", "gate": None, "skip": "no measure"}])  # a ref lesson may be rejected
        st = self.state()
        self.assertEqual((st["K1"], st["K2"], st["R1"]), ("open", "skipped", "skipped"))

    def test_a_deferred_kamil_remark_closes_with_a_gate_not_an_opinion(self):  # pg-review r5 product-3, orchestrator rule
        base = {"quote": "q", "requirement": "r", "gate": None, "defer_phase": "C", "skip": "looks fine", "scope": "long"}
        self.write([{"id": "K1", **base}, {"id": "K2", **base, "measure_proof": "render/x.json: 0 of 12 shorts"},
                    {"id": "K3", **base, "gate": {"file": "gate.py", "token": "r_calm_music"}}])
        st = self.state()
        self.assertEqual((st["K1"], st["K2"], st["K3"]), ("open", "skipped", "done"))

    def test_a_threshold_looser_than_the_remark_is_open(self):  # pg-review r4 product-2: K60 "<= 8 words" on a 12-word limit
        (self.d / "style/hook_lint.json").write_text('{"max_words": 12, "deep": {"min_share": 0.62}}')
        g = {"file": "gate.py", "token": "r_calm_music"}
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": {**g, "expect": {"file": "style/hook_lint.json", "key": "max_words", "max": 8}}},
                    {"id": "K2", "quote": "q", "requirement": "r", "gate": {**g, "expect": {"file": "style/hook_lint.json", "key": "max_words", "max": 12}}},
                    {"id": "K3", "quote": "q", "requirement": "r", "gate": {**g, "expect": {"file": "style/hook_lint.json", "key": "deep.min_share", "min": 0.8}}},
                    {"id": "K4", "quote": "q", "requirement": "r", "gate": {**g, "expect": {"file": "style/hook_lint.json", "key": "nope", "max": 1}}}])
        st = self.state()
        self.assertEqual((st["K1"], st["K2"], st["K3"], st["K4"]), ("open", "done", "open", "open"))

    def test_a_deferral_with_no_closing_phase_is_open(self):  # pg-review r2 product-3: R54/K50 deferred with no owner
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": None, "defer": "revisit later"},
                    {"id": "K2", "quote": "q", "requirement": "r", "gate": None, "defer": "x", "defer_phase": "D"}])
        st = self.state()
        self.assertEqual((st["K1"], st["K2"]), ("open", "open"))

    def test_a_test_gate_names_one_test_and_the_loop_file_it_pins(self):  # pg-review r2 code-2 + product-1
        (self.d / "tests").mkdir()
        (self.d / "tests/test_x.py").write_text("def test_calm(): assert_no(1)\ndef test_other(): assert_no(2)\n")
        (self.d / "music.py").write_text("x = 1\n")
        (self.d / "gate.py").write_text("import music\ndef r_calm_music(): pass\n")
        t = {"file": "tests/test_x.py", "kind": "test"}
        self.write([{"id": "K1", "quote": "q", "requirement": "r", "gate": {**t, "token": "test_calm", "covers": "music.py"}},
                    {"id": "K2", "quote": "q", "requirement": "r", "gate": {**t, "token": "test_calm"}},
                    {"id": "K3", "quote": "q", "requirement": "r", "gate": {**t, "token": "assert_no", "covers": "music.py"}},
                    {"id": "K4", "quote": "q", "requirement": "r", "gate": {**t, "token": "test_calm", "covers": "side.py"}}])
        st = self.state()
        # K1: music.py is imported by gate.py, which run_short.sh runs; K2 no covers; K3 a shared call; K4 side.py is not in the loop
        self.assertEqual((st["K1"], st["K2"], st["K3"], st["K4"]), ("done", "open", "open", "open"))
        self.assertFalse(readiness.in_loop("tests/test_x.py", self.d))  # run_short.sh runs no test

    def test_a_module_two_imports_deep_is_in_the_loop(self):  # assemble -> audio_mix -> voice_clean
        (self.d / "deep.py").write_text("x = 1\n")
        (self.d / "mid.py").write_text("import deep\n")
        (self.d / "gate.py").write_text("import mid\n")
        (self.d / "lone.py").write_text("import deep\n")
        self.assertTrue(readiness.in_loop("deep.py", self.d))
        self.assertTrue(readiness.in_loop("mid.py", self.d))
        self.assertFalse(readiness.in_loop("lone.py", self.d))  # imports deep, but nothing of the loop imports it
        self.assertFalse(readiness.in_loop("deep.py", self.d, depth=1))


class RepoReadinessTest(unittest.TestCase):
    def test_the_repo_has_no_open_item(self):  # pg-review 2026-12-05: a renamed gate must turn pytest red, not only a report
        bad = [f"{i['id']}: {i['why']}" for i in readiness.items() if i["state"] in ("open", "missing")]
        self.assertEqual(bad, [])

    def test_the_report_in_the_repo_is_the_one_its_data_make(self):
        """the report said "open 2" beside data with nothing open: it had been written before the last change (review 2026-12-24)"""
        its = [i for i in readiness.items() if i["state"] != "inbox"]  # the notes of a preview stay on this machine
        made = readiness.report(its, readiness.notes_rows(readiness.ROOT)) + "\n"
        self.assertTrue(made == (readiness.ROOT / "docs" / "PRODUCTION-READINESS.md").read_text(), "docs/PRODUCTION-READINESS.md is out of date: python3 readiness.py")


if __name__ == "__main__":
    unittest.main()
