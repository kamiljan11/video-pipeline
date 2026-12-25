"""film_check.py: the checklist gate (style/checklist.json) before the render and on the out folder after it.

  python3 -m unittest tests.test_film_check
"""
from __future__ import annotations

import contextlib
import datetime
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_article  # an article folder that passes article_check
import test_ig_check  # an Instagram carousel that passes ig_check

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
FACE_MODEL = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
BRAND = json.loads((ROOT / "style" / "brand.json").read_text())["lower_sub"]


def words(n: int, step: float = 1.0) -> dict:
    return {"transcription": [{"offsets": {"from": round(i * step * 1000), "to": round((i * step + 0.5) * 1000)}, "text": f" w{i}"}
                              for i in range(n)]}



# a drawn scene that meets the long's drawing gates (Kamil 2026-12-06: the long held to the shorts' scene_beat, scene_visual,
# scene_unique 0.8, scene_variety, scene_map, prop acts): five pieces 2 s apart, three Phosphor props that act, a big word
# and a number or a chip; the last prop moves its own place per scene, so no two scenes share a layout
ICONS = ["rocket", "scales", "gavel", "lightbulb", "key", "anchor", "bell", "book", "bug", "camera", "clock", "compass",
         "cube", "flag", "gear", "globe", "hammer", "heart"]
SHAPE = {"p1": "thing", "b": "title", "p2": "proof", "n": "quantity", "p3": "sequence"}


# the plan items a complete long sets beside its cards (2026-12-06: these gates fail instead of warning); the content gates a
# fixture of cards has no words for are skipped with their reason, as a plan does
COMPLETE_LONG = {
    "music_engine": {"name": "ace", "caption": "warm lofi hip hop, felt piano, soft drums, vinyl", "bpm": 84, "key": "D minor", "seed": 7},
    "music_brief": {"style_reason": "A fixture explainer about money and tools: a warm steady lo-fi groove keeps a calm, rhythmic flow under the voice.", "mood": ["hiphop", "calm"]},
    "skip": {k: "fixture film: its words are 'w<i>' placeholders, no roadmap / recap / bookend / action word / chapter style to say"
             for k in ("long.roadmap", "long.recap", "long.end_bookend", "long.action_word", "long.chap_roadmap", "long.framing")},
}


# p2, p3 hang on the wall (props.supported: a prop at rest stands on the ground line or says why it does not);
# the rule itself is tested on real cards in gfx/test/scene_check_support.test.mjs
WALL = {"airborne": True, "airborne_why": "a sign hung on the wall behind the main drawing"}


def drawn_scene(k: int) -> dict:
    """a long's drawn 16:9 card that passes scene_check: the headline, the main drawing and a second one in with the card
    (orch-long-empty-boards 2026-12-06: no blank start, the band and the pane under the headline filled), the rest on words;
    scenes 6-11 mirror 0-5 (main drawing right), so no two share a layout"""
    ic = [ICONS[(3 * k + i) % len(ICONS)] for i in range(3)]
    m = k >= 6
    nx, ny = (560, 300) if m else (1500, 300)
    third = ({"k": "stat", "id": "n", "x": nx, "y": ny, "w": 420, "n": f"{k + 3}", "label": f"wyników {k}", "at": 6.3} if k % 2 == 0 else
             {"k": "chip", "id": "n", "x": nx, "y": ny, "text": f"etap numer {k}", "at": 6.3})
    return {"id": f"s{k}", "type": "scene", "dur": 12, "els": [
        {"k": "prop", "id": "p1", "x": 1010 if m else 140, "y": 260, "w": 780 if m else 900, "src": f"ph:{ic[0]}", "at": 0.0,
         "acts": [{"do": "strike", "at": 1.0}, {"do": "strike", "at": 9.0, "sfx": "metal"}]},  # the act names its own sound (sfx_variety 2026-12-14: no family > 30 %)
        # the marked words are said at the marker (long.said_marks, K137): the card is in at 14 + 50 k s, word i said at i s
        {"k": "big", "id": "b", "x": 140, "y": 60, "t": f"Hasło w{14 + 50 * k}", "at": 0.0, "set": [[3.0, f"Hasło w{17 + 50 * k}: tak"]]},
        {"k": "prop", "id": "p2", "x": 140 if m else 1100, "y": 260, "w": 360, "src": f"ph:{ic[1]}", "at": 0.0, "acts": [{"do": "roll", "at": 5.0}],
         **WALL},
        third,
        {"k": "prop", "id": "p3", "x": (140 if m else 1100) + 60 * (k % 6), "y": 760 if m else 700, "w": 240, "src": f"ph:{ic[2]}", "at": 8.3,
         "acts": [{"do": "strike", "at": 9.0, "sfx": "wood"}], **WALL}]}


def scene_thoughts(sp: dict, word: int) -> list[dict]:
    """the scene_map thoughts of a drawn_scene placed on transcript word `word` (one word a second): each piece on the word
    said at its "at" (whole seconds), its own shape"""
    shape = {**SHAPE, "n": "quantity" if sp["els"][3]["k"] == "stat" else "list"}
    return [{"w": [word + int(e["at"])] * 2, "shape": shape[e["id"]], "idea": f"{sp['id']} {e['id']}", "card": sp["id"],
             "pieces": [e["id"]], "picture": "what the sentence shows", "device": "object"} for e in sp["els"]]


LONG_MD = """## Tytuły

| wariant | kąt | tytuł | źródło |
|---|---|---|---|
| A | wynik | Kod z AI, który sam się sprawdza | kanał X: Kod z AI bez błędów |
| B | ciekawość | AI agent mówi gotowe | kanał Y: Agent mówi done |
| C | problem | Agent AI kłamie, że kod działa | kanał X: Agent AI kłamie |

## Fraza kluczowa

kod z AI, agent AI

## Opis
Kod z AI, który sam się sprawdza.
Artykuł: https://kamiljan.com/blog/x?utm_source=youtube&utm_medium=long&utm_campaign=t

Rozdziały:
0:00 a
1:00 b
2:00 c

Strona: https://KamilJan.com
## Tagi
x
"""


HOOKS = ["AI mówi „gotowe”. A nic nie działa.", "92% zmian bez przeglądu. A dziś?", "Na katar nikt nie robi rezonansu"]


def thumb(f: Path, text: str) -> None:
    """a long thumbnail with one big readable word and no face (thumb_check reads it at 320 px)"""
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
    f.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x0A1430:s=1280x720", "-frames:v", "1",
                    "-vf", f"drawtext=fontfile={font}:text='{text}':fontsize=200:fontcolor=0xECF0F6:x=80:y=200", str(f)], check=True)


def opening(d: Path) -> None:
    """the long's words (with "siedemnaście" for the article's numbers) and an EDL: what the titles promise is said in the first 30 s"""
    said = ["siedemnaście", "agent", "AI", "mówi", "gotowe", "kod", "działa", "sprawdza"]
    (d / "w.json").write_text(json.dumps({"transcription": [{"offsets": {"from": i * 1000, "to": i * 1000 + 500}, "text": f" {w}"}
                                                            for i, w in enumerate(said)]}))
    (d / "edl_long.json").write_text(json.dumps({"segments": [{"src": "A", "in": 0.0, "out": 20.0, "zoom": 1.0}]}))


POST_LINES = ["Każdy błąd zostawia bliznę", "Nowe sprawdzenie w systemie", "Ten sam błąd nie przejdzie drugi raz",
              "Jak nowy punkt w procedurze pilota"]


def post_graphic(d: Path) -> None:
    """a readable post graphic and its words (what gfx/post_gfx.mjs writes), for post_check.py"""
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
    draw = ",".join(f"drawtext=fontfile={font}:text='{ln}':fontsize=56:fontcolor=0xECF0F6:x=80:y={120 + 140 * k}" for k, ln in enumerate(POST_LINES))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x0A1430:s=1080x1350", "-frames:v", "1", "-vf", draw,
                    str(d / "grafika.png")], check=True)
    (d / "grafika.txt").write_text(" ".join(POST_LINES) + "\n")


def stamp_out(out: Path) -> None:
    """every film and folder of out stamped with HEAD as made by clean code (the test tree itself may be dirty)"""
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    e = {"commit": head, "dirty": False, "at": "test"}
    for d in ("long", "shorts"):
        if (out / d).is_dir(): (out / d / "manifest.json").write_text(json.dumps({f.name: e for f in (out / d).glob("*.mp4")}))
    (out / "manifest.json").write_text(json.dumps({d.name: e for d in out.iterdir() if d.name not in ("long", "shorts", "manifest.json")}))


class FilmCheckTest(unittest.TestCase):
    """a 10-minute long with three parts (words 0, 200, 400 = 0 s, 200 s, 400 s; no cuts, so source time = film time)"""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="fcheck-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        import film_check  # the fixture has no recording: long.cuts_heard is stubbed here and has its own tests below
        stub = mock.patch.object(film_check.transcript_check, "check", return_value=[]); stub.start(); self.addCleanup(stub.stop)
        # the research ledger of this computer has open items: the fixture films get an empty one (own test below)
        self.research = self.d / "research.jsonl"; self.research.write_text("")
        w = words(600); w["transcription"][5]["text"] = " w5."  # the hook's first sentence ends at 5 s (long.open_on_face)
        (self.d / "w.json").write_text(json.dumps(w))
        (self.d / "story.json").write_text(json.dumps({"parts": [
            {"id": "p1", "title": "Wstęp", "start_word": 10}, {"id": "p2", "title": "Szlaban", "start_word": 200},
            {"id": "p3", "title": "Blizna", "start_word": 400}]}))
        self.ledger = self.d / "ledger.json"

    def project(self, overlays, specs, segments=None, **plan):
        # a complete long breathes (long.zoom_breath, Kamil 2026-12-14): the fixture piece eases 1.0 -> 1.05 over its length
        segs = segments or [{"src": "A", "in": 0.0, "out": 600.0, "zoom": {"a": 1.0, "b": 1.05, "t0": 0.0, "t1": 600.0}}]
        (self.d / "edl_long.json").write_text(json.dumps({"segments": segs, "overlays": overlays, "gfx_lead": -0.12}))  # build_edl copies plan gfx_lead
        (self.d / "specs.json").write_text(json.dumps(specs))
        # long.capabilities cannot be skipped (no_skip): the fixture skips each required feature by name, as a plan must
        import capabilities
        plan["skip"] = {**{f"cap.{c['id']}": "fixture film: feature coverage has its own tests (test_capabilities.py)"
                           for c in capabilities.load() if c["use"]["long"] == "required"},
                        **COMPLETE_LONG["skip"], **plan.get("skip", {})}
        plan.setdefault("music_engine", COMPLETE_LONG["music_engine"])
        plan.setdefault("music_brief", COMPLETE_LONG["music_brief"])
        kinds = {sp["id"]: sp.get("type") for sp in specs}  # note 19: every meme on screen reviewed, its sentence said (words w<i> at i s)
        cat = json.loads((Path(__file__).resolve().parents[1] / "style" / "memes.json").read_text(encoding="utf-8"))  # note 44: a picture meme maps each box to its role
        boxes = {sp["id"]: len(cat.get(str(sp.get("meme")), {}).get("roles") or []) for sp in specs if sp.get("type") == "meme"}
        plan.setdefault("meme_review", {o["id"]: {"sentence": " ".join(f"w{int(o['at']) + i}" for i in range(3)), "why": "fixture: the meme fits this line",
                                                  "year": datetime.datetime.now(datetime.UTC).year - 2, "source": "https://knowyourmeme.com/fixture",
                                                  **({"roles": ["fixture: the text plays this role"] * boxes[o["id"]]} if o["id"] in boxes else {})}
                                        for o in overlays if kinds.get(o["id"]) in ("meme", "sticker")})
        drawn = [(o, sp) for o in overlays for sp in specs if sp["id"] == o["id"] and sp.get("type") == "scene" and len(sp.get("els") or []) == 5]
        if drawn and "scene_map" not in plan:  # the thoughts written before the specs (long.scene_map, a failing gate since 2026-12-06)
            (self.d / "map.json").write_text(json.dumps({"thoughts": [th for o, sp in drawn for th in scene_thoughts(sp, int(o["at"]))]}))
            plan["scene_map"] = "map.json"
            plan.setdefault("gfx", [{"id": o["id"], "word": int(o["at"])} for o, _ in drawn])
        (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json", "edl_out": "edl_long.json", "gfx_specs": "specs.json", **plan}))
        if not (self.d / "bible.json").exists():  # long.named_screens: the fixture names no repo, site or tool
            (self.d / "bible.json").write_text(json.dumps({"screens": []}))
        self.accept_stills([o["id"] for o in overlays])
        self.review_meaning(specs)

    def review_meaning(self, specs):  # every card read for meaning (content_review.py, film_check long/short.meaning)
        import film_check
        (self.d / "content_review_long.json").write_text(json.dumps(
            {s["id"]: {"verdict": "ok", "why": "adds the step the viewer needs", "hash": film_check.card_text_hash(s)} for s in specs}))

    def accept_stills(self, ids):  # Kamil accepted a still of every card (stills.py accept, film_check long/short.stills)
        sd = self.d / "gfx" / "stills"; sd.mkdir(parents=True, exist_ok=True)
        (sd / "accepted.json").write_text(json.dumps({i: "key" for i in ids}))

    def run_check(self, *args):
        env_code = (f"import sys, film_check; film_check.LEDGER = __import__('pathlib').Path({str(self.ledger)!r}); "
                    f"film_check.research_gate.LEDGER = __import__('pathlib').Path({str(self.research)!r}); "
                    "film_check.transcript_check.check = lambda work, plan: []; "  # the fixture has no recording to hear
                    f"sys.exit(film_check.main(sys.argv[1:]))")
        # long.music_engine looks for ACE-Step's venv: a fixture one, not this computer's (CI has none: 2026-12-09 red on PR #22)
        venv = self.d / "ace-fixture" / ".venv" / "bin"; venv.mkdir(parents=True, exist_ok=True); (venv / "python").touch()
        env = {**os.environ, "ACE_HOME": str(self.d / "ace-fixture")}
        r = subprocess.run([sys.executable, "-c", env_code, str(self.d), *args, "--json"], cwd=ROOT, capture_output=True, text=True,
                           check=False, env=env)
        rep = json.loads(r.stdout) if r.stdout.strip().startswith("[") else []
        return r, {x["id"]: x for x in rep}

    def full_long(self):
        """a long that meets every item: chapters at each part start, an explainer in each part, dense cards and punches"""
        ovs, specs = [], []
        # the first 10 s are his hook to the camera, no screen (long.open_on_face, Kamil 2026-12-06); part 1 starts after it
        for k, at in enumerate((10.5, 200.5, 400.5)):
            ovs.append({"id": f"c{k}", "at": at, "dur": 3.5}); specs.append({"id": f"c{k}", "type": "chap", "look": "paper"})
        for k in range(12):  # an animated explanation every 50 s: the separate screen ~27 % of the film (long.layout_balance)
            ovs.append({"id": f"s{k}", "at": 14.0 + 50 * k, "dur": 12}); specs.append(drawn_scene(k))  # 0, 4, 8 right after a chapter: one screen  # drawable: long.scenes runs scene_check
        for k, at in enumerate(t for t in range(34, 600, 10) if (t - 14) % 50 > 13):  # beside him ~40 %, kw and floats (long.screen_types)
            kind = {"type": "kw", "title": f"{k + 2} kroki", "look": "paper"} if k % 2 else {"type": "float", "text": f"krok {k + 2}"}
            ovs.append({"id": f"k{k}", "at": at, "dur": 7.5}); specs.append({"id": f"k{k}", **kind})
        for k, at in enumerate((126.5, 276.5, 426.5)):  # his strongest lines typed at the bottom, alone on his face (long.maxim_quotes)
            ovs.append({"id": f"q{k}", "at": at, "dur": 4}); specs.append({"id": f"q{k}", "type": "maxim", "text": "w1 w2 w3", "at": [0, 0.4, 0.8]})
        for k, at in enumerate((150, 350, 550)):
            ovs.append({"id": f"m{k}", "at": at, "dur": 3}); specs.append({"id": f"m{k}", "type": "sticker", "meme": "drake"})  # beside him, not a screen
        ovs.append({"id": "low", "at": 6, "dur": 4}); specs.append({"id": "low", "type": "lower", "text": "Kamil Jan", "sub": BRAND, "look": "paper"})
        ovs.append({"id": "sub", "at": 300, "dur": 5}); specs.append({"id": "sub", "type": "cta", "text": "Subskrybuj", "sub": "po więcej", "look": "paper", "channel": {"name": "Kamil Jan"}})  # note 53
        ovs.append({"id": "end", "at": 590, "dur": 8}); specs.append({"id": "end", "type": "end", "look": "paper"})
        # every third piece punches, the rest breathe (long.zoom_breath, Kamil 2026-12-14: 1.0 -> 1.05 over the 3 s piece)
        segs = [{"src": "A", "in": i * 3.0, "out": i * 3.0 + 3.0,
                 "zoom": {"a": 1.0, "b": 1.2, "t0": 0.5, "t1": 0.8} if i % 3 == 0 else {"a": 1.0, "b": 1.05, "t0": 0.0, "t1": 3.0}}
                for i in range(200)]
        return ovs, specs, segs

    def test_film_two_gaps_are_named(self):
        """the plan of film 2026-11-04: no story, chapters at the end of thoughts, no scenes, no text behind, old bed"""
        ovs = [{"id": "c1", "at": 275, "dur": 3}, {"id": "k1", "at": 100, "dur": 5}]
        specs = [{"id": "c1", "type": "chap"}, {"id": "k1", "type": "kw"},
                 {"id": "low", "type": "lower", "sub": "Automatyzacje i wdrożenia AI · KamilJan.com"}]
        self.project(ovs, specs, sfx_style="v2")
        r, rep = self.run_check("long")
        self.assertEqual(r.returncode, 1, r.stderr)
        for item in ("long.chapters", "long.explainers", "long.maxim_quotes", "long.punch", "long.music_palette", "long.lower", "long.max_gap"):
            self.assertEqual(rep[item]["status"], "FAIL", item)
        self.assertIn("Szlaban", rep["long.chapters"]["detail"])  # the part whose chapter card is missing at its start

    def test_complete_long_passes(self):
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs, sfx_style="v2", music_palette={"name": "lofi", "key": 2},
                     music_moods=[[0, "story"], [200, "tension"], [400, "upbeat"]], **COMPLETE_LONG)
        r, rep = self.run_check("long")
        self.assertEqual(r.returncode, 0, json.dumps({k: v for k, v in rep.items() if v["status"] != "OK"}, ensure_ascii=False))

    def test_each_hard_long_gate_fails_its_own_mutation(self):  # pg-review code-1 2026-12-06: a gate shown failing, not only passing
        sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "music"))
        import film_check
        ace_bed = importlib.import_module("ace_bed")  # music/ is on the path only at run time
        items = {x["id"]: x for x in json.loads((ROOT / "style/checklist.json").read_text())["items"]}
        venv = self.d / "ace" / ".venv" / "bin"; venv.mkdir(parents=True); (venv / "python").write_text("")
        ace = mock.patch.object(ace_bed, "ACE_HOME", self.d / "ace"); ace.start(); self.addCleanup(ace.stop)  # not this laptop's venv
        # not this laptop's music ledger either: the real koszt AI long used the lofi_focus card, so "same ACE caption as the
        # last film" failed this test on the machine that rendered it (2026-12-14)
        led = mock.patch.object(film_check, "LEDGER", self.d / "music_ledger.json"); led.start(); self.addCleanup(led.stop)
        ovs, specs, segs = self.full_long()
        web = {"id": "w0", "type": "web", "url": "https://github.com/x/y"}
        ok_ovs, ok_specs = [*ovs, {"id": "w0", "at": 99.0, "dur": 3}], [*specs, web]
        (self.d / "bible.json").write_text(json.dumps({"screens": [{"say": r"\bw100\b", "what": "the repo"}]}))

        def gate(name, o=ok_ovs, sp=ok_specs, sg=segs, edl=None, **plan):
            self.project(o, sp, sg, **plan)
            if edl:
                e = json.loads((self.d / "edl_long.json").read_text()); e.update(edl); (self.d / "edl_long.json").write_text(json.dumps(e))
            item = items[f"long.{name}"]
            self.assertNotEqual(item.get("level"), "warn", name)  # hard: no warn level on any of them
            return film_check.judge(film_check.Film(self.d, "long"), item)

        for name in ("no_behind", "maxim_quotes", "tail_live", "music_engine", "zoom_pulse", "layout_balance", "sfx_variety", "named_screens", "card_look",
                     "open_on_face", "zoom_breath"):
            st, why = gate(name)
            self.assertEqual(st, "OK", f"{name}: {why}")
        bad = {
            "no_behind": {"o": [*ok_ovs, {"id": "b0", "at": 170, "dur": 2.5}],  # Kamil 2026-12-14: no text behind his head
                          "sp": [*ok_specs, {"id": "b0", "type": "float", "behind": {"edl": "edl_long.json"}}]},
            "maxim_quotes": {"o": [o for o in ok_ovs if not o["id"].startswith("q")]},
            # Kamil 2026-12-14: a quote under him while a drawn card is up = chaos
            "maxim_quotes ": {"o": [{**o, "at": 14.0} if o["id"] == "q0" else o for o in ok_ovs]},
            "tail_live": {"edl": {"tail": 2.0}},
            "music_engine": {"music_engine": {"name": "synth"}},
            "zoom_pulse": {"sg": [{**segs[0], "zoom": {"a": 1.0, "b": 1.2, "t0": 0, "t1": 1,
                                                        "keys": [[0, 1.0], [0.5, 1.2], [0.9, 1.0], [1.2, 1.2]]}}, *segs[1:]]},
            "layout_balance": {"o": [o for o in ok_ovs if not o["id"].startswith(("k", "m"))]},
            "sfx_variety": {"sp": [{**x, "els": [{k: v for k, v in e.items() if k not in ("acts", "set")} for e in x["els"]]}
                                    if x.get("type") == "scene" else x for x in ok_specs]},
            "named_screens": {"o": ovs, "sp": specs},
            "card_look": {"sp": [{k: v for k, v in x.items() if k != "look"} if x["id"] == "end" else x for x in ok_specs]},  # Kamil 2026-12-06 old style
            "open_on_face": {"o": [{"id": "w0", "at": 0.5, "dur": 3}, *ok_ovs]},  # Kamil 2026-12-06: a screen in the first seconds
            "zoom_breath": {"sg": [{**x, "zoom": 1.0} for x in segs]},  # Kamil 2026-12-14: a still long, no breathing
        }
        for name, mut in bad.items():
            st, why = gate(name.strip(), **mut)
            self.assertEqual(st, "FAIL", f"{name}: {why}")
        # pg-review r3 data-1: a skip of another item does not waive this no_skip gate
        st, why = gate("maxim_quotes", o=[o for o in ok_ovs if not o["id"].startswith("q")], skip={"long.behind_readable": "no wall behind him in this recording"})
        self.assertEqual(st, "FAIL", why)
        st, why = gate("music_engine", music_engine={**COMPLETE_LONG["music_engine"], "bpm": 300})
        self.assertEqual(st, "FAIL", why)
        # NOTES_LOG 214: the style is justified for the film: no reason or no shared mood tag stops the film
        card = {"name": "ace", "card": "tech_hiphop", "seed": 3, "device": "cpu"}  # the fixture has the CPU venv only
        good = {"style_reason": "A tech cautionary story: modern tech hip hop gives the AI feel with a steady head-nod rhythm.", "mood": ["tech", "rhythmic"]}
        st, why = gate("music_engine", music_engine=card, music_brief=good); self.assertEqual(st, "OK", why)
        st, why = gate("music_engine", music_engine=card, music_brief={"mood": ["tech"]}); self.assertEqual(st, "FAIL", why); self.assertIn("style_reason", why)
        st, why = gate("music_engine", music_engine={**card, "card": "lofi_focus"}, music_brief=good); self.assertEqual(st, "FAIL", why); self.assertIn("shares no mood tag", why)
        st, why = gate("music_engine", music_brief=None); self.assertEqual(st, "FAIL", why); self.assertIn("music_brief", why)
        # S1 2026-12-13: a plan with only "card" failed music_palette_new ("caption ... got None"): the card writes it
        card = {"name": "ace", "card": "lofi_focus", "seed": 3}
        st, why = gate("music_palette", music_engine=card, music_palette={"name": "lofi", "key": 2})
        self.assertEqual(st, "OK", why)
        ace.stop(); none = mock.patch.object(ace_bed, "ACE_HOME", self.d / "no-ace"); none.start(); self.addCleanup(none.stop)
        st, why = gate("music_engine")
        self.assertEqual(st, "FAIL", why); self.assertIn("venv", why)

    def test_a_bad_screens_regex_is_named_not_a_traceback(self):  # pg-review r2 2026-12-06
        sys.path.insert(0, str(ROOT))
        import film_check
        ovs, specs, segs = self.full_long()
        (self.d / "bible.json").write_text(json.dumps({"screens": [{"say": "higher (mind", "what": "the repo"}]}))
        self.project(ovs, specs, segs)
        err = io.StringIO()
        with self.assertRaises(SystemExit) as e, contextlib.redirect_stderr(err):
            film_check.Film(self.d, "long").named_screens()
        self.assertEqual(e.exception.code, 2)  # a broken input, not "items missing"
        self.assertIn("is not a regex", err.getvalue())

    def test_cuts_heard_runs_on_the_long_and_has_no_off_switch(self):  # Kamil 2026-12-06 "zapisz se te zasade i jej sie pilnuj"
        import film_check
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs)
        plan = json.loads((self.d / "plan_long.json").read_text())
        item = next(i for i in json.loads(film_check.CHECKLIST.read_text())["items"] if i["id"] == "long.cuts_heard")
        self.assertTrue(item.get("no_skip"))
        self.assertEqual(film_check.judge(film_check.Film(self.d, "long"), item)[0], "OK")
        with mock.patch.object(film_check.transcript_check, "check", return_value=["w0-40 is cut with no mistake named"]):
            st, detail = film_check.judge(film_check.Film(self.d, "long"), item)
            self.assertEqual(st, "FAIL"); self.assertIn("no mistake named", detail)
        (self.d / "plan_long.json").write_text(json.dumps({**plan, "skip": {**plan.get("skip", {}), "long.cuts_heard": "no time to hear the cuts today"}}))
        st, detail = film_check.judge(film_check.Film(self.d, "long"), item)
        self.assertEqual(st, "FAIL"); self.assertIn("is not allowed", detail)

    def test_the_capability_map_runs_on_the_film_and_has_no_off_switch(self):  # pg-review 2026-11-09 code-1, code-2
        import film_check
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs)
        plan = json.loads((self.d / "plan_long.json").read_text())
        item = next(i for i in json.loads(film_check.CHECKLIST.read_text())["items"] if i["id"] == "long.capabilities")

        def judged(skip):
            (self.d / "plan_long.json").write_text(json.dumps({**plan, "skip": skip}))
            return film_check.judge(film_check.Film(self.d, "long"), item)
        self.assertEqual(judged(plan["skip"])[0], "OK")
        rest = {k: v for k, v in plan["skip"].items() if k != "cap.plan.grade"}
        st, detail = judged(rest)  # one required feature neither used nor skipped: named
        self.assertEqual(st, "FAIL"); self.assertIn("plan.grade", detail)
        st, detail = judged({**plan["skip"], "cap.plan.gradee": "a typo waives nothing at all"})
        self.assertEqual(st, "FAIL"); self.assertIn("cap.plan.gradee: no such capability", detail)
        st, detail = judged({**rest, "long.capabilities": "one sentence for the whole map is not a reason"})
        self.assertEqual(st, "FAIL"); self.assertIn("is not allowed", detail)

    def test_a_one_word_card_that_says_nothing_fails(self):  # Kamil 2026-11-08 on "Najwięcej"
        import film_check
        ovs, specs, segs = self.full_long()
        ovs.append({"id": "nw", "at": 23, "dur": 3}); specs.append({"id": "nw", "type": "kw", "title": "Najwięcej", "icon": "sparkles"})
        self.project(ovs, specs, segs)
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.filler"]["status"], "FAIL")
        self.assertIn('nw "Najwięcej"', rep["long.filler"]["detail"])
        for title, sub in (("GitHub", ""), ("kamiljan.com", ""), ("92%", ""), ("Najwięcej", "z jednego promptu"), ("Dwa słowa", "")):
            self.assertFalse(film_check.says_nothing(title, sub), title)
        self.assertTrue(film_check.says_nothing("", ""))

    def test_a_new_camera_is_not_a_new_text(self):  # 2026-11-08: cam "on" ids made 48 reviewed cards "changed"
        import film_check
        sp = {"id": "s1", "type": "scene", "owner": "s01", "els": [{"k": "chip", "id": "c", "text": "ryzyko: wysokie"}],
              "cam": [{"t": 0, "on": ["c"]}]}
        moved = {**sp, "cam": [{"t": 0, "on": "*"}, {"t": 2, "on": ["c", "d"]}], "owner": "s02"}
        self.assertEqual(film_check.card_texts(sp), ["ryzyko: wysokie"])
        self.assertEqual(film_check.card_text_hash(sp), film_check.card_text_hash(moved))
        reworded = {**sp, "els": [{"k": "chip", "id": "c", "text": "ryzyko: niskie"}]}
        self.assertNotEqual(film_check.card_text_hash(sp), film_check.card_text_hash(reworded))

    def test_a_float_with_new_animation_times_is_not_a_new_text(self):  # 2026-11-15: 11 floats retimed to the new long cut
        import film_check
        h = '<div class="p" style="animation:flinr 0.5s cubic-bezier(.2,1.2,.4,1) {}s both"><div class="chip">każdy szlaban ma test</div></div>'
        sp = {"id": "f", "type": "float", "html": h.format("0.13")}
        self.assertEqual(film_check.card_texts(sp), ["każdy szlaban ma test"])
        self.assertEqual(film_check.card_text_hash(sp), film_check.card_text_hash({**sp, "html": h.format("7.70")}))
        self.assertNotEqual(film_check.card_text_hash(sp), film_check.card_text_hash({**sp, "html": h.replace("ma test", "nie ma testu")}))

    def test_every_card_is_read_for_meaning_before_the_render(self):
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs)
        f = self.d / "content_review_long.json"
        rev = json.loads(f.read_text())
        rev.pop("k0"); rev["k1"]["hash"] = "old"; rev["k2"]["verdict"] = "cut"; rev["k3"]["why"] = "ok"
        f.write_text(json.dumps(rev))
        _, rep = self.run_check("long")
        d = rep["long.meaning"]["detail"]
        self.assertEqual(rep["long.meaning"]["status"], "FAIL")
        for want in ("k0 not reviewed", "k1 changed after the review", "k2 judged 'cut'", "k3 ok without a reason"):
            self.assertIn(want, d)
        f.unlink()
        _, rep = self.run_check("long")
        self.assertIn("no content_review_long.json", rep["long.meaning"]["detail"])

    def test_content_review_lists_new_and_changed_cards_and_keeps_the_rest(self):
        import content_review
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs)
        specs[0] = {**specs[0], "title": "Nowy tytuł"}  # c0 changed after its review
        ovs.append({"id": "nw", "at": 23, "dur": 3}); specs.append({"id": "nw", "type": "kw", "title": "Najwięcej"})
        (self.d / "specs.json").write_text(json.dumps(specs))
        edl = json.loads((self.d / "edl_long.json").read_text()); edl["overlays"] = ovs
        (self.d / "edl_long.json").write_text(json.dumps(edl))
        self.assertEqual(content_review.main([str(self.d), "long"]), 0)
        rev = json.loads((self.d / "content_review_long.json").read_text())
        self.assertEqual(rev["nw"]["verdict"], "todo")
        self.assertEqual(rev["c0"]["verdict"], "todo")
        self.assertEqual(rev["k5"]["verdict"], "ok")
        md = (self.d / "content_review_long.md").read_text()
        self.assertIn("### nw (kw, 0:23.0, 3.0 s) **FILLER?**", md)
        self.assertIn("- said: w23", md)

    def test_thumbnail_words_are_read_by_a_stranger_before_use(self):  # 2026-11-08 "18% LECI NA SLEPO ... bez sensu"
        import content_review
        import film_check
        spec = {"long": [{"id": "A", "big": "18%", "sub": "leci na ślepo", "pick": {"t": 1, "score": 0.9}}],
                "shorts": [{"id": "s1", "big": "Kto sprawdza?", "sub": "AI", "pick": {"t": 2, "score": 0.8}}]}
        (self.d / "thumbs.json").write_text(json.dumps(spec))
        texts = film_check.thumb_texts(spec)
        with_panel = film_check.thumb_texts({"long": [{"id": "P", "big": "3 kroki", "panel": {"kind": "steps", "items": [{"label": "plan"}, {"label": "test"}, {"label": "recenzja"}]}}]})
        self.assertEqual(with_panel["long_P"]["panel"], "plan test recenzja")  # TH8 panel labels are read too
        self.assertEqual(texts, {"long_A": {"big": "18%", "sub": "leci na ślepo"}, "cover_s1": {"big": "Kto sprawdza?", "sub": "AI"}})
        f = self.d / "content_review_thumbs.json"
        self.assertIn("no content_review_thumbs.json", film_check.review_problems(f, texts, "x")[0])
        self.assertEqual(content_review.main([str(self.d), "thumbs"]), 0)
        self.assertIn("long_A judged 'todo'", film_check.review_problems(f, texts, "x")[0])
        self.assertIn("The stranger test", (self.d / "content_review_thumbs.md").read_text())
        rev = json.loads(f.read_text())
        for k in rev: rev[k].update(verdict="ok", why="a stranger reads: kto sprawdza zmiany AI")
        f.write_text(json.dumps(rev))
        self.assertEqual(film_check.review_problems(f, texts, "x"), [])
        spec["long"][0]["big"] = "92%"
        self.assertEqual(film_check.review_problems(f, film_check.thumb_texts(spec), "x"), ["long_A changed after the review"])

    def test_blog_cover_is_not_a_youtube_thumbnail(self):
        out = self.d / "out"; th = out / "thumbnails"; th.mkdir(parents=True)
        (th / "long_A_2560.png").write_bytes(b"thumb-bytes")
        art = out / "blog" / "a"; art.mkdir(parents=True)
        test_article.article(art)
        cover = art / json.loads((art / "article.json").read_text())["cover"]["src"]
        cover.write_bytes(b"thumb-bytes")
        if not (self.d / "plan_long.json").exists(): (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json"}))
        _, rep = self.run_check("--out", str(out))
        self.assertIn("the cover is a copy of a YouTube thumbnail", rep["out.article"]["detail"])

    def test_face_windows_must_be_cut_around_the_head(self):  # Kamil 5.11: PiP "scentruj", corner "nie ultra zoomed twarz"
        ovs, specs, segs = self.full_long()
        self.project([*ovs, {"id": "w1", "at": 300, "dur": 6, "pip": True}], specs, segs)
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.head_track"]["status"], "FAIL")
        edl = json.loads((self.d / "edl_long.json").read_text())
        (self.d / "edl_long.json").write_text(json.dumps({**edl, "head_track": True}))
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.head_track"]["status"], "OK")

    def test_the_count_he_says_must_be_the_count_on_the_card(self):  # count_check.py, long.counts
        ovs, specs, segs = self.full_long()
        ovs.append({"id": "tiles", "at": 300.5, "dur": 8}); specs.append({"id": "tiles", "type": "scene", "els": [{"k": "chip"}] * 6})
        w = words(600)
        w["transcription"][299]["text"] = " trzy"  # said at 299 s, 1.5 s before the card
        (self.d / "w.json").write_text(json.dumps(w))
        self.project(ovs, specs, segs)
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.counts"]["status"], "FAIL")
        self.assertIn("tiles: 6 on the card, says [3]", rep["long.counts"]["detail"])
        w["transcription"][299]["text"] = " sześć"
        (self.d / "w.json").write_text(json.dumps(w))
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.counts"]["status"], "OK")

    def test_graphics_must_enter_before_their_word(self):  # Skool CCC A19: entrance ~0.12 s before the word
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs)
        edl = json.loads((self.d / "edl_long.json").read_text())
        for lead, want in ((None, "FAIL"), (0.0, "FAIL"), (-0.12, "OK"), (-1.0, "FAIL")):
            (self.d / "edl_long.json").write_text(json.dumps({**{k: v for k, v in edl.items() if k != "gfx_lead"},
                                                               **({} if lead is None else {"gfx_lead": lead})}))
            _, rep = self.run_check("long")
            self.assertEqual(rep["long.gfx_lead"]["status"], want, lead)

    def with_behind(self, ovs, specs):  # cards behind his head, for the phase "behind" checks (a long keeps none since 2026-12-14)
        for k, at in enumerate((2, 165, 305, 455)):
            ovs.append({"id": f"b{k}", "at": at, "dur": 2.5}); specs.append({"id": f"b{k}", "type": "float", "behind": {"edl": "edl_long.json"}})
        return ovs, specs

    def test_text_behind_the_head_must_stay_readable(self):
        ovs, specs, segs = self.full_long()
        ovs, specs = self.with_behind(ovs, specs)
        self.project(ovs, specs, segs, music_palette={"name": "lofi", "key": 0})
        _, rep = self.run_check("long")
        self.assertNotIn("long.behind_readable", rep)  # phase "behind": not in the check before the render
        (self.d / "gfx").mkdir(exist_ok=True)
        (self.d / "gfx" / "b0.cover.json").write_text(json.dumps({"covered": 0.08}))
        r, rep = self.run_check("long", "--phase", "behind")
        self.assertEqual(rep["long.behind_readable"]["status"], "FAIL")  # b1 has no measure: counted as hidden
        self.assertIn("b1 100%", rep["long.behind_readable"]["detail"])
        self.assertEqual(r.returncode, 1)
        (self.d / "gfx" / "b1.cover.json").write_text(json.dumps({"covered": 0.31}))
        _, rep = self.run_check("long", "--phase", "behind")
        self.assertEqual(rep["long.behind_readable"]["status"], "FAIL")
        self.assertIn("b1 31%", rep["long.behind_readable"]["detail"])
        (self.d / "gfx" / "b1.cover.json").write_text(json.dumps({"covered": 0.12}))
        for k in (2, 3):  # the other cards behind him are measured too
            (self.d / "gfx" / f"b{k}.cover.json").write_text(json.dumps({"covered": 0.05}))
        r, rep = self.run_check("long", "--phase", "behind")
        self.assertEqual(rep["long.behind_readable"]["status"], "OK")
        self.assertEqual(list(rep), ["long.behind_readable"])  # only the items of that phase
        self.assertEqual(r.returncode, 0)
        self.assertIn("b0 8%", rep["long.behind_readable"]["detail"])
        r, _ = self.run_check("long", "--phase", "behnd")  # a typo is refused, not an empty pass
        self.assertEqual(r.returncode, 2)
        self.assertIn("known: behind", r.stderr)

    def test_a_drawing_behind_the_head_is_not_held_to_the_text_limit(self):  # Kamil 5.11: "narysuj szlaban" za mną
        ovs, specs, segs = self.full_long()
        ovs, specs = self.with_behind(ovs, specs)
        b = next(sp for sp in specs if "behind" in sp)
        specs.append({**b, "id": "d1", "behind": {**b["behind"], "drawing": True}})
        ovs.append({**next(o for o in ovs if o["id"] == b["id"]), "id": "d1"})
        self.project(ovs, specs, segs, music_palette={"name": "lofi", "key": 0})
        (self.d / "gfx").mkdir(exist_ok=True)
        for sp in specs:
            if "behind" in sp: (self.d / "gfx" / f"{sp['id']}.cover.json").write_text(json.dumps({"covered": 0.05}))
        (self.d / "gfx" / "d1.cover.json").write_text(json.dumps({"covered": 0.6}))  # the barrier's arm passes behind the head
        r, rep = self.run_check("long", "--phase", "behind")
        self.assertEqual(r.returncode, 0, rep["long.behind_readable"]["detail"])
        self.assertNotIn("d1", rep["long.behind_readable"]["detail"])

    def test_separate_screens_and_reading_time_are_measured(self):  # Kamil 5.11: "zbyt często osobny ekran", "nie zdąży się przeczytać"
        sys.path.insert(0, str(ROOT))
        import film_check
        specs = {"a": {"type": "scene", "els": [{"k": "node", "text": "AI pisze kod"}] * 5}, "b": {"type": "slide"},
                 "c": {"type": "kw", "text": "jedno dwa trzy cztery"},
                 "f": {"type": "float", "html": '<style>.x{a:b}</style><div><span>W</span><span>Y</span><b>Z</b></div><p>dwa słowa</p>'}}
        edl = {"overlays": [{"id": "a", "at": 0, "dur": 3}, {"id": "b", "at": 3.02, "dur": 4}, {"id": "c", "at": 8, "dur": 1},
                            {"id": "b", "at": 7.5, "dur": 2}, {"id": "f", "at": 20, "dur": 3}]}
        self.assertEqual(film_check.full_spans(edl, specs), [(0, 7.02), (7.5, 9.5)])  # back to back = one screen; kw and float are not
        self.assertEqual(film_check.read_words(specs["f"]), 3)  # css out, a word drawn letter by letter is one word
        many = {"type": "float", "html": "<p>" + " ".join(["słowo"] * 30) + "</p>"}
        self.assertGreater(film_check.reading_need(many), 6.0)  # a text float is read at once
        self.assertEqual(film_check.reading_need({**many, "drawn": True}), 6.0)  # written on the words: a scene's time (2026-11-15)
        self.assertEqual(film_check.read_words(specs["a"]), 15)  # "node" is a piece kind, not text
        self.assertEqual(film_check.read_words({"type": "list", "text": "Plan", "items": ["a b", "c"], "icons": ["shield", "bolt-circle", "x"]}), 4)  # icons are not words
        ovs, sp, segs = self.full_long()
        self.project(ovs, sp, segs)
        f = film_check.Film(self.d, "long")
        share, detail = f.full_screen_share()
        self.assertAlmostEqual(share, (12 * 12 + 3 * 3.5 + 8) / 600, places=2)  # scenes, chapters, end card; stickers are beside him
        self.assertIn("separate screens", detail)
        f.ovs.append({"id": "kx", "at": 1, "dur": 1.0}); f.specs["kx"] = {"type": "kw", "text": "jedno dwa trzy cztery pięć sześć"}
        f.ovs.append({"id": "s9", "at": 30, "dur": 3.0}); f.specs["s9"] = {"type": "scene", "els": []}
        n, detail = f.cards_shorter_than_reading()
        self.assertIn("kx 1.0 s < 5.5 s", detail)  # 4 words x 1.2 s + 2 more x 0.35 s
        self.assertIn("s9 3.0 s < 6.0 s", detail)  # a scene: 6 s at least, whatever its words
        self.assertNotIn("k1 ", detail)  # "kw" cards of the fixture: no words, 4 s >= 2.5 s
        self.assertEqual(n, 2)
        self.assertEqual(f.screen_switches_per_min()[0], round(len(film_check.full_spans(f.edl, f.specs)) / 10, 2))

    def test_face_full_counts_only_the_bare_face(self):  # PLAN 1.1: nothing of the EDL on the face (course author study, n=1)
        sys.path.insert(0, str(ROOT))
        import film_check
        ovs = [{"id": "a", "at": 0, "dur": 100}, {"id": "b", "at": 50, "dur": 100}, {"id": "k", "at": 580, "dur": 50}]  # overlap, past the end
        self.project(ovs, [{"id": "a", "type": "scene"}, {"id": "b", "type": "kw"}, {"id": "k", "type": "sticker"}])
        f = film_check.Film(self.d, "long")
        f.edl["broll"] = [{"at": 200, "dur": 100}, {"at": 250, "dur": 100}, {"dur": 5}]  # overlapping b-roll; one without "at" is ignored
        share, detail = f.face_full()
        self.assertEqual(share, round((600 - 150 - 150 - 20) / 600, 3))  # 0-150 cards, 200-350 b-roll, 580-600 sticker
        self.assertIn("280 s of 600 s", detail)
        f.edl["overlays"] = []; f.ovs = []; f.edl["broll"] = []
        self.assertEqual(f.face_full()[0], 1.0)

    def test_a_long_without_memes_is_named(self):  # Kamil 4.11: "miały być też memy, memów nie ma"
        ovs, specs, segs = self.full_long()
        ovs = [o for o in ovs if not o["id"].startswith("m")]
        self.project(ovs, specs, segs, sfx_style="v2", music_palette={"name": "lofi", "key": 2},
                     music_moods=[[0, "story"], [200, "tension"], [400, "upbeat"]], memes=True)
        r, rep = self.run_check("long")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(rep["long.memes"]["status"], "FAIL")
        self.assertEqual([k for k, v in rep.items() if v["status"] == "FAIL"], ["long.memes"])

    def test_a_short_needs_a_meme_or_a_reason(self):
        def short(ovs, specs, **plan):
            (self.d / "edl_s1.json").write_text(json.dumps({"segments": [{"src": "A", "in": 0.0, "out": 40.0, "zoom": 1.0}], "overlays": ovs}))
            (self.d / "specs.json").write_text(json.dumps(specs))
            (self.d / "plan_s1.json").write_text(json.dumps({"words": "w.json", "edl_out": "edl_s1.json", "gfx_specs": "specs.json",
                                                             "vertical": True, **plan}))
            return self.run_check("s1")[1]["short.meme"]
        meme = ([{"id": "m", "at": 5, "dur": 3}], [{"id": "m", "type": "meme", "canvas": "v", "meme": "drake"}])
        self.assertEqual(short(*meme, memes=True)["status"], "OK")
        self.assertEqual(short([], [], memes=True)["status"], "FAIL")
        self.assertEqual(short([], [], memes=True, skip={"short.meme": "no face gap of 3.5 s"})["status"], "SKIP")

    def test_memes_are_asked_only_when_the_plan_turns_them_on(self):  # Kamil 2026-11-23 "nie uzywaj memow"; build_edl drops them
        sys.path.insert(0, str(ROOT))
        import film_check

        work = self.d  # a whole film's work folder, not a fragment (long.memes is whole_film)

        class Obj:
            def __init__(self, plan): self.plan, self.work = plan, work
            def meme_cards(self): return 0
        items = {x["id"]: x for x in json.loads((ROOT / "style/checklist.json").read_text())["items"]}
        for iid in ("long.memes", "short.meme"):
            with self.subTest(item=iid):
                for plan in ({}, {"memes": False}, {"memes": "yes"}):
                    st, why = film_check.judge(Obj(plan), items[iid])
                    self.assertEqual(st, "SKIP"); self.assertIn('plan "memes" off', why)
                self.assertEqual(film_check.judge(Obj({"memes": True}), items[iid])[0], "FAIL")

    def test_a_short_hook_is_checked_against_the_six_killers(self):  # hook_check.py, short.hook_lint
        def lint(**plan):
            (self.d / "edl_s1.json").write_text(json.dumps({"segments": [{"src": "A", "in": 0.0, "out": 40.0, "zoom": 1.0}], "overlays": []}))
            (self.d / "specs.json").write_text("[]")
            (self.d / "plan_s1.json").write_text(json.dumps({"words": "w.json", "edl_out": "edl_s1.json", "gfx_specs": "specs.json",
                                                             "vertical": True, **plan}))
            return self.run_check("s1")[1]["short.hook_lint"]
        self.assertEqual(lint(hook_text=HOOKS[0])["status"], "OK")
        bad = lint(hook_text="Cześć, dzisiaj o moim systemie")
        self.assertEqual(bad["status"], "FAIL"); self.assertIn("greeting", bad["detail"]); self.assertIn("no stake", bad["detail"])
        self.assertIn("no text", lint()["detail"])  # nothing on screen in the first frame

    def test_opening_part_without_chapter(self):
        """the first part may say "chap": false (the hook stands there); it still needs its explainer"""
        ovs, specs, segs = self.full_long()
        ovs = [o for o in ovs if o["id"] != "c0"]
        self.project(ovs, specs, segs, sfx_style="v2", music_palette={"name": "lofi", "key": 2},
                     music_moods=[[0, "story"], [200, "tension"], [400, "upbeat"]])
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.chapters"]["status"], "FAIL")
        self.assertIn("Wstęp", rep["long.chapters"]["detail"])
        story = json.loads((self.d / "story.json").read_text()); story["parts"][0]["chap"] = False
        (self.d / "story.json").write_text(json.dumps(story))
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.chapters"]["status"], "OK")

    def test_skip_needs_a_reason(self):
        ovs, specs, segs = self.full_long()
        ovs = [o for o in ovs if o["id"] != "low" and not o["id"].startswith("q")]
        self.project(ovs, specs, segs, sfx_style="v2", music_palette={"name": "lofi", "key": 2},
                     music_moods=[[0, "story"], [200, "tension"], [400, "upbeat"]], skip={"long.lower": "ok"})
        r, rep = self.run_check("long")
        self.assertEqual(rep["long.lower"]["status"], "FAIL")  # "ok" is not a reason
        self.project(ovs, specs, segs, sfx_style="v2", music_palette={"name": "lofi", "key": 2},
                     music_moods=[[0, "story"], [200, "tension"], [400, "upbeat"]], skip={"long.lower": "a guest film, his name is said in the intro"})
        r, rep = self.run_check("long")
        self.assertEqual(rep["long.lower"]["status"], "SKIP")
        # long.maxim_quotes has no off switch (Kamil 2026-12-14): the long without quotes at the bottom fails there alone
        self.assertEqual(r.returncode, 1)
        self.assertEqual([k for k, v in rep.items() if v["status"] == "FAIL"], ["long.maxim_quotes"])

    def test_same_music_as_the_last_film_is_refused(self):
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs, sfx_style="v2", music_palette={"name": "lofi", "key": 2},
                     music_moods=[[0, "story"], [200, "tension"], [400, "upbeat"]])
        self.ledger.write_text(json.dumps({"x::long": {"work": "/elsewhere", "film": "long", "name": "lofi", "key": 2, "at": "2026-11-01T10:00:00"}}))
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.music_palette"]["status"], "FAIL")
        self.ledger.write_text(json.dumps({"x::long": {"work": "/elsewhere", "film": "long", "name": "lofi", "key": 0, "at": "2026-11-01T10:00:00"}}))
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.music_palette"]["status"], "OK")  # another key is another piece

    def test_a_fragment_test_folder_is_not_the_last_film(self):  # 2026-11-14: the long's own fragment refused the long
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs, sfx_style="v2", music_palette={"name": "lofi", "key": 2},
                     music_moods=[[0, "story"], [200, "tension"], [400, "upbeat"]])
        frag = self.d / "fragment-work"; frag.mkdir(); (frag / "FRAGMENT.json").write_text("{}")
        self.ledger.write_text(json.dumps({"f::long": {"work": str(frag), "film": "long", "name": "lofi", "key": 2, "at": "2026-11-02T10:00:00"}}))
        _, rep = self.run_check("long")
        self.assertEqual(rep["long.music_palette"]["status"], "OK")

    def test_a_broken_hook_lint_file_is_named_not_a_traceback(self):  # review 2026-11-07: KeyError came from the loop
        import film_check
        import hook_check
        (self.d / "clips.json").write_text(json.dumps({"items": [{"id": "s1", "make": True, "hook": HOOKS[0], "hooks": HOOKS, "hook_from": "mech-contrarian"}]}))
        real = hook_check.lists
        try:
            hook_check.lists = lambda path=None: {"max_words": 12}  # "greeting" and the rest gone
            ok, detail = film_check.Out(self.d, self.d / "out").out_hooks()
        finally:
            hook_check.lists = real
        self.assertFalse(ok)
        self.assertIn("cannot be read", detail)

    def test_stills_item_names_a_missing_sheet_and_a_card_without_acceptance(self):  # film_check long.stills (ADR-0018)
        import film_check
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segments=segs)
        f = film_check.Film(self.d, "long")
        self.assertTrue(f.stills_accepted()[0])
        self.accept_stills([o["id"] for o in ovs[1:]])
        ok, detail = f.stills_accepted()
        self.assertFalse(ok); self.assertIn(ovs[0]["id"], detail)
        self.accept_stills([o["id"] for o in ovs])
        (self.d / "gfx" / "stills" / f"{ovs[2]['id']}.key").write_text("newer")  # a still drawn after the acceptance
        ok, detail = f.stills_accepted()
        self.assertFalse(ok); self.assertIn(ovs[2]["id"], detail)
        (self.d / "gfx" / "stills" / "accepted.json").unlink()
        self.assertIn("no stills sheet yet", f.stills_accepted()[1])
        f.ovs = []
        self.assertEqual(f.stills_accepted(), (True, "no cards"))  # nothing to look at: never a check that cannot pass

    def test_out_folder(self):
        (self.d / "clips.json").write_text(json.dumps({"items": [{"id": "s1", "make": True, "hook": HOOKS[0], "hooks": HOOKS, "hook_from": "mech-contrarian"},
                                                              {"id": "s9", "make": False}]}))
        (self.d / "posts.json").write_text(json.dumps({"items": [{"id": "p1", "make": True}]}))
        out = self.d / "out"
        r, rep = self.run_check("--out", str(out))
        self.assertEqual(r.returncode, 1)
        self.assertIn("s1", rep["out.shorts_all"]["detail"])
        for p, body in {"long/film.mp4": "", "shorts/s1.mp4": "", 
                        "thumbnails/s1_cover.jpg": "", "posts/p1/post.md": "x", "posts/p1/slide.png": "",
                        "posts/p1/linkedin.json": json.dumps({"text": "Recenzent znalazł błąd w wydaniu.\n" + " ".join(["słowo"] * 80) + "\nRepo w komentarzu.\nA jak to wygląda u Ciebie?", "hashtags": ["AI"]}),
                        "youtube/shorts/s1.md": "## Tytuł\n## Tytuły\n| A | Kto sprawdza kod z AI? |\n| B | Claude Code + recenzent = 0 wpadek |\n## Opis\nJedno zdanie.\nPełny film: {{LONG_URL}}\n## Powiązany film\nlong\n",
                        "youtube/long.md": LONG_MD}.items():
            (out / p).parent.mkdir(parents=True, exist_ok=True); (out / p).write_text(body)
        (self.d / "thumbs.json").write_text(json.dumps({"long": [{"id": "A", "big": "BLIZNA", "pick": {"t": 1.0, "score": 0.9}, "placed": {"cx": 0.72}, "tone": "lift"}, {"id": "B", "big": "SZLABAN", "no_face": True, "layout": "object", "object": [{"icon": "shield"}]}]}))
        thumb(out / "thumbnails/long_A.jpg", "BLIZNA"); thumb(out / "thumbnails/long_B.jpg", "SZLABAN")
        import content_review  # the thumbnail words read by a stranger (content_review thumbs)
        content_review.main([str(self.d), "thumbs"])
        rv = json.loads((self.d / "content_review_thumbs.json").read_text())
        (self.d / "content_review_thumbs.json").write_text(json.dumps({k: {**v, "verdict": "ok", "why": "a stranger reads a scar"} for k, v in rv.items()}))
        r, rep = self.run_check("--out", str(out))
        self.assertIn("numbers in the posts cannot be checked", rep["out.posts"]["detail"])  # no words of the long: never a silent skip
        self.assertIn("no grafika.png", rep["out.posts"]["detail"])  # a picture alone is not enough: the graphic that says it (post_check)
        post_graphic(out / "posts/p1")
        self.assertIn("no out/blog", rep["out.article"]["detail"])
        (out / "blog/bramki-dla-agenta").mkdir(parents=True)
        test_article.article(out / "blog/bramki-dla-agenta")  # the blog article for kamiljan.com (article_check)
        r, rep = self.run_check("--out", str(out))
        self.assertIn("cannot be checked", rep["out.article"]["detail"])  # no words of the long: the numbers check must not pass quietly
        self.assertIn("opening cannot be checked", rep["out.titles"]["detail"])  # nor the titles' promise
        self.assertIn("Instagram captions cannot be checked", rep["out.instagram"]["detail"])
        self.assertIn("numbers in the descriptions cannot be checked", rep["out.youtube"]["detail"])  # review 2026-11-08: X3 never skips quietly
        test_ig_check.make(out)  # out/instagram/p01: one carousel that passes ig_check
        opening(self.d)
        if not (self.d / "plan_long.json").exists(): (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json"}))
        r, rep = self.run_check("--out", str(out))
        self.assertIn("3 chapters vs 0 chap cards", rep["out.chapters"]["detail"])  # L1: the description's chapters = the chap cards
        edl = json.loads((self.d / "edl_long.json").read_text())
        edl["overlays"] = [{"id": "cb", "at": 60, "dur": 3}, {"id": "cc", "at": 120, "dur": 3}]
        (self.d / "edl_long.json").write_text(json.dumps(edl))
        (self.d / "edl_s01.json").write_text(json.dumps({"segments": [], "overlays": [], "options_used": {"split_full": True}}))  # S19: one short tries split_full
        (self.d / "specs_long.json").write_text(json.dumps([{"id": "cb", "type": "chap", "text": "b"}, {"id": "cc", "type": "chap", "text": "c"}]))
        (self.d / "plan_long.json").write_text(json.dumps({**json.loads((self.d / "plan_long.json").read_text()), "gfx_specs": "specs_long.json"}))
        r, rep = self.run_check("--out", str(out))
        self.assertIn("long/film.mp4: no stamp", rep["out.manifest"]["detail"])  # made outside run_v4 / manifest.py
        stamp_out(out)
        r, rep = self.run_check("--out", str(out))
        bad = {k: v for k, v in rep.items() if v["status"] != "OK" and (k not in ("out.posts", "out.thumbs_read") or shutil.which("tesseract"))
               and (k != "out.thumbs_read" or FACE_MODEL.is_file())}
        self.assertEqual(bad, {}, json.dumps(bad, ensure_ascii=False))  # out.posts and out.thumbs_read read by OCR (tesseract: local and CI); the face model is not in git (models/), CI has none

    def test_posts_need_their_own_publish_day(self):  # round 2 LI6
        import film_check
        (self.d / "posts.json").write_text(json.dumps({"items": [{"id": "p1", "make": True, "publish_day": 1}, {"id": "p2", "make": True, "publish_day": 1},
                                                               {"id": "p3", "make": True}]}))
        o = film_check.Out(self.d, self.d / "out")
        self.assertEqual(o.publish_days(["p1", "p2", "p3"]), ["publish_day 1: p1, p2 (one post a day)"])
        self.assertTrue(any("p3: no publish_day" in w for _, w in o.warns), o.warns)
        (self.d / "posts.json").write_text(json.dumps({"items": ["junk", {"id": "p1", "publish_day": [1]}, {"id": "p2", "publish_day": "1"}]}))
        o = film_check.Out(self.d, self.d / "out")  # review 2026-11-07: code-3, data-2 (no TypeError, "1" is not 1)
        self.assertEqual(o.publish_days(["p1", "p2"]), ["p1: publish_day [1] is not a whole number of days >= 0", "p2: publish_day '1' is not a whole number of days >= 0"])

    def test_titles_are_checked_against_length_phrase_source_and_opening(self):  # title_check.py, out.titles
        opening(self.d)
        (self.d / "plan_long.json").write_text(json.dumps({"words": "w.json"}))
        yt = self.d / "out" / "youtube"; yt.mkdir(parents=True)
        cases = {"too long": (LONG_MD.replace("AI agent mówi gotowe", "AI agent mówi gotowe, a potem przez cały tydzień naprawiam to, co zepsuł"), "B: 72 characters"),
                 "phrase late": (LONG_MD.replace("Agent AI kłamie, że kod działa", "Dlaczego mój program kłamie o kodzie z AI"), "C: no word of the phrase"),
                 "no source": (LONG_MD.replace("| kanał X: Agent AI kłamie |", "|  |"), "C: empty źródło"),
                 "promise not said": (LONG_MD.replace("Kod z AI, który sam się sprawdza", "Kod: 92% mniej przeglądów w miesiąc"), "A: the first 30 s say")}
        for name, (md, want) in cases.items():
            with self.subTest(name):
                (yt / "long.md").write_text(md)
                _, rep = self.run_check("--out", str(self.d / "out"))
                self.assertEqual(rep["out.titles"]["status"], "FAIL")
                self.assertIn(want, rep["out.titles"]["detail"])
        (yt / "long.md").write_text(LONG_MD)
        _, rep = self.run_check("--out", str(self.d / "out"))
        self.assertEqual(rep["out.titles"]["status"], "OK", rep["out.titles"])

    def test_bad_inputs_are_named_with_exit_2(self):  # 1 means "items missing"; a broken file is another thing
        self.project(*self.full_long(), music_palette={"name": "lofi", "key": 2})
        (self.d / "story.json").write_text(json.dumps({"parts": [{"id": "p1", "start_word": 0}, {"id": "p9", "start_word": 999}]}))
        r, _ = self.run_check("long")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("p9", r.stderr); self.assertIn("start_word", r.stderr); self.assertNotIn("Traceback", r.stderr)
        (self.d / "story.json").write_text(json.dumps({"parts": [{"id": "p1", "start_word": 0}]}))
        for broken in ('{"a": ', "[]"):  # a cut write of make_beds.py; valid JSON of the wrong shape
            self.ledger.write_text(broken)
            r, _ = self.run_check("long")
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("music ledger", r.stderr); self.assertNotIn("Traceback", r.stderr)
        self.ledger.unlink()
        (self.d / "story.json").write_text(json.dumps({"parts": 5}))
        r, _ = self.run_check("long")
        self.assertEqual(r.returncode, 2, r.stderr); self.assertNotIn("Traceback", r.stderr)

    def test_out_thumbnails_one_variant_is_not_ab(self):
        # long_A.jpg + its 2560 copy is still one variant (thumbs.mjs stopped before B)
        (self.d / "clips.json").write_text(json.dumps({"items": []}))
        th = self.d / "out" / "thumbnails"; th.mkdir(parents=True)
        for f in ("long_A.jpg", "long_A_2560.png"): (th / f).write_text("")
        _, rep = self.run_check("--out", str(self.d / "out"))
        self.assertEqual(rep["out.thumbs"]["status"], "FAIL")
        self.assertIn("1 long thumbnail variants", rep["out.thumbs"]["detail"])

    def test_open_thumbnail_research_fails_the_thumbnails(self):  # research_gate thumbs (2026-11-08 "nic nie weszlo")
        (self.d / "clips.json").write_text(json.dumps({"items": []}))
        th = self.d / "out" / "thumbnails"; th.mkdir(parents=True)
        for f in ("long_A.jpg", "long_B.jpg"): (th / f).write_text("")
        _, rep = self.run_check("--out", str(self.d / "out"))
        self.assertEqual(rep["out.thumbs"]["status"], "OK", rep["out.thumbs"])
        self.research.write_text(json.dumps({"id": "TH4", "form": "Thumbs", "status": "todo", "ref": "", "rule": "twarz ostra"}) + "\n")
        _, rep = self.run_check("--out", str(self.d / "out"))
        self.assertEqual(rep["out.thumbs"]["status"], "FAIL")
        self.assertIn("research_gate thumbs: 1 open: TH4 open (todo)", rep["out.thumbs"]["detail"])

    def test_checklist_args_that_do_not_fit_the_metric_name_the_item(self):
        sys.path.insert(0, str(ROOT))
        import film_check  # review 2026-11-05: a typo in "args" gave a bare TypeError traceback

        class Obj:
            def __init__(self): self.plan = {}
            def metric(self, scene_min=3.0): return True
        item = {"id": "short.reading", "metric": "metric", "op": "true"}
        self.assertEqual(film_check.judge(Obj(), item)[0], "OK")
        for args in ({"scene_mni": 2}, [1]):
            with self.assertRaises(SystemExit) as e: film_check.judge(Obj(), {**item, "args": args})
            self.assertIn("short.reading", str(e.exception))


    def test_separate_screen_metrics_measure_switches_blocks_and_the_gap_between(self):
        # review 2026-11-05 r2: long.screen_switches, long.screen_block and long.speaker_back had no test of their values
        sys.path.insert(0, str(ROOT))
        import film_check
        f = film_check.Film.__new__(film_check.Film)
        f.specs = {"a": {"type": "web"}, "b": {"type": "web"}, "c": {"type": "web"}, "k": {"type": "kw"}}
        f.edl = {"overlays": [{"id": "a", "at": 10.0, "dur": 8.0}, {"id": "b", "at": 18.02, "dur": 4.0},  # back to back: one block
                              {"id": "c", "at": 24.0, "dur": 6.0}, {"id": "k", "at": 40.0, "dur": 3.0}]}  # a kw is not a separate screen
        f.len = 120.0
        self.assertEqual(film_check.full_spans(f.edl, f.specs), [(10.0, 22.02), (24.0, 30.0)])
        self.assertEqual(f.screen_switches_per_min()[0], 1.0)  # 2 screens in 2 min
        self.assertEqual(f.screen_block_median()[0], 12.0)  # blocks 6 and 12 s: the upper middle
        self.assertEqual(f.full_screen_min_gap()[0], 2.0)  # 22.02 -> 24.0: under long.speaker_back (3 s)
        f.edl = {"overlays": [{"id": "k", "at": 1.0, "dur": 2.0}]}
        self.assertEqual((f.screen_block_median()[0], f.full_screen_min_gap()[0]), (999.0, 999.0))  # none: nothing to fail

    def test_a_podcast_has_its_own_graphics_rules(self):  # Kamil 2026-11-22: two people talking, no drawings
        sys.path.insert(0, str(ROOT))
        import film_check

        class Obj:
            def __init__(self, plan): self.plan = plan
            def explainers_per_min(self): return 0.0
            def graphics_per_min(self): return 0.8
        items = {x["id"]: x for x in json.loads((ROOT / "style/checklist.json").read_text())["items"]}
        solo, pod = Obj({}), Obj({"podcast": True})
        self.assertEqual(film_check.judge(solo, items["long.explainer_count"])[0], "FAIL")
        st, why = film_check.judge(pod, items["long.explainer_count"])
        self.assertEqual(st, "SKIP"); self.assertTrue(why.startswith("podcast:"))
        self.assertEqual(film_check.judge(solo, items["long.graphics"])[0], "FAIL")  # 0.8 < 4
        self.assertEqual(film_check.judge(pod, items["long.graphics"])[0], "OK")  # 0.8 >= 0.5
        self.assertEqual(film_check.judge(Obj({"podcast": False}), items["long.graphics"])[0], "FAIL")

    def test_the_long_is_held_to_the_shorts_drawing_gates(self):  # Kamil 2026-12-06: "wymuś ... longi ... rysowane od zera"
        sys.path.insert(0, str(ROOT))
        import film_check
        items = {x["id"]: x for x in json.loads((ROOT / "style/checklist.json").read_text())["items"]}
        for m in ("scene_beat", "scene_concrete", "scene_visual", "scene_variety", "scene_unique", "scene_map", "own_drawings"):
            with self.subTest(metric=m):
                it = items[f"long.{m}"]
                self.assertNotEqual(it.get("level"), "warn")  # a miss fails the long, as it fails a short
                self.assertTrue(it.get("no_skip"))

                obj = types.SimpleNamespace(plan={"skip": {f"long.{m}": "a whole-film reason of enough words"}})
                st, why = film_check.judge(obj, it)
                self.assertEqual(st, "FAIL"); self.assertIn("is not allowed", why)
        self.assertEqual(items["long.scene_unique"]["args"], items["short.scene_unique"]["args"])  # 0.8, the shorts' bar
        self.assertIn("long.motif_share", items)

    def test_a_long_drawn_the_old_way_fails_the_drawing_gates(self):  # code-review adf4a36: behaviour, not only config
        sys.path.insert(0, str(ROOT))
        import film_check
        items = {x["id"]: x for x in json.loads((ROOT / "style/checklist.json").read_text())["items"]}
        ovs, specs, segs = self.full_long()
        self.project(ovs, specs, segs)
        f = film_check.Film(self.d, "long")
        for m in ("scene_beat", "scene_visual", "scene_variety", "scene_unique", "scene_map", "own_drawings", "motif_share"):
            self.assertEqual(film_check.judge(f, items[f"long.{m}"])[0], "OK", m)  # the fixture meets them
        old = [{"id": f"s{k}", "type": "scene", "dur": 12, "els": [{"k": "big", "id": "b", "x": 620, "y": 160, "t": "Hasło", "at": 0.5}]}
               for k in range(6)]  # one word standing still, the same layout six times, no thoughts written
        self.project(ovs, [*(sp for sp in specs if not sp["id"].startswith("s")), *old], segs)
        f = film_check.Film(self.d, "long")
        for m in ("scene_beat", "scene_visual", "scene_variety", "scene_unique", "scene_map"):
            st, why = film_check.judge(f, items[f"long.{m}"])
            self.assertEqual(st, "FAIL", f"{m}: {why}")

    def test_a_measured_talk_turns_on_the_podcast_rules(self):  # no "podcast" key: content_kind.json in the work folder decides
        sys.path.insert(0, str(ROOT))
        import film_check
        import kind
        d = Path(tempfile.mkdtemp()); (d / "rec.mp4").write_bytes(b"x")
        plan = {"src": "rec.mp4"}

        class Obj:
            def __init__(self): self.plan, self.work = plan, d
            def graphics_per_min(self): return 0.8
        item = {x["id"]: x for x in json.loads((ROOT / "style/checklist.json").read_text())["items"]}["long.graphics"]
        self.assertEqual(film_check.judge(Obj(), item)[0], "FAIL")  # not measured: solo
        (d / "content_kind.json").write_text(json.dumps({"sources": {"rec.mp4": {"kind": "talk", "key": kind.key(d, plan)}}}))
        self.assertEqual(film_check.judge(Obj(), item)[0], "OK")

    def test_a_type_error_inside_a_metric_is_not_blamed_on_args(self):
        sys.path.insert(0, str(ROOT))
        import film_check

        class Obj:
            def __init__(self): self.plan = {}
            def metric(self): raise TypeError("a bug inside the metric")
        with self.assertRaises(TypeError): film_check.judge(Obj(), {"id": "x.y", "metric": "metric", "op": "true"})


    def test_a_short_ends_on_its_last_word(self):
        sys.path.insert(0, str(ROOT))
        import film_check
        f = film_check.Film.__new__(film_check.Film)
        f.specs, f.ovs, f.edl, f.plan = {"e": {"type": "end"}}, [], {"tail": 0}, {}
        self.assertTrue(f.ends_on_the_last_word(tail_max=0.6)[0])
        f.edl = {"tail": 0.6}
        self.assertTrue(f.ends_on_the_last_word(tail_max=0.6)[0])  # the bound itself passes
        f.edl = {"tail": 3}
        self.assertFalse(f.ends_on_the_last_word(tail_max=0.6)[0])  # a 3 s end screen
        f.edl, f.ovs = {"tail": 0}, [{"id": "e", "at": 40.0, "dur": 3.5}]
        self.assertFalse(f.ends_on_the_last_word(tail_max=0.6)[0])  # an end card


if __name__ == "__main__":
    unittest.main()


class ShortLengthTest(unittest.TestCase):  # 2026-11-09: the 30-55 s rule of producent-shortow.md had no gate
    def test_a_short_outside_30_55_s_fails(self):
        import film_check as F
        items = {i["id"]: i for i in json.loads(F.CHECKLIST.read_text())["items"]}

        class Obj:
            def __init__(self, n): self.plan: dict = {}; self.n = n
            def film_len(self): return self.n
        self.assertEqual([F.judge(Obj(n), items["short.length_min"])[0] for n in (20.4, 30.0)], ["FAIL", "OK"])
        self.assertEqual([F.judge(Obj(n), items["short.length_max"])[0] for n in (55.0, 61.2)], ["OK", "FAIL"])


class JudgeLevelTest(unittest.TestCase):
    def test_a_warn_level_item_prints_warn_and_never_fails(self):  # review 2026-11-07: product-2 (face_full n=1)
        import film_check as F

        class Obj:
            def __init__(self): self.plan: dict = {}
            def face_full(self): return 0.58, "750 s bare"
        item = {"id": "long.face_full", "metric": "face_full", "op": "<=", "value": 0.35, "why": ""}
        self.assertEqual(F.judge(Obj(), item)[0], "FAIL")
        st, detail = F.judge(Obj(), {**item, "level": "warn"})
        self.assertEqual(st, "WARN"); self.assertIn("0.58 <= 0.35", detail)



class MusicNeighbourTest(unittest.TestCase):
    """music_palette_new compares the bed with the films next to it in the publish schedule (2026-12-16)"""

    def test_a_dry_run_written_last_is_not_the_neighbour_in_the_schedule(self):
        sys.path.insert(0, str(ROOT))
        import film_check as F
        lofi, piano = "jazzy lo-fi hip hop beat, warm Rhodes", "rhythmic piano hip hop beat, felt piano chords"
        ace = {"name": "ace", "caption": lofi}
        led = [{"work": "/w/04", "film": "s04", "caption": piano, "at": "2026-12-16T11:55", "publish_at": "2026-12-22T16:00:00Z"},
               {"work": "/w/06", "film": "s06", "caption": piano, "at": "2026-12-16T12:01", "publish_at": "2026-12-24T16:00:00Z"},
               {"work": "/w/11", "film": "s11", "caption": lofi, "at": "2026-12-16T12:55", "publish_at": "2026-12-28T16:00:00Z"}]
        # a short for 23.12 (lofi) made right after the one for 28.12 (lofi): its neighbours are 04 and 06, both piano
        ok, why = F.music_repeat(ace, {}, led, "2026-12-23T16:00:00Z")
        self.assertTrue(ok, why)
        ok, why = F.music_repeat(ace, {}, led, None)  # no date in the plan: the old rule, the last ledger entry (11, lofi)
        self.assertFalse(ok); self.assertIn("same ACE caption as the last film (/w/11, s11)", why)
        led[1]["caption"] = lofi  # the next film in the schedule repeats the bed: a failure, named as the neighbour
        ok, why = F.music_repeat(ace, {}, led, "2026-12-23T16:00:00Z")
        self.assertFalse(ok); self.assertIn("neighbour in the publish schedule (/w/06, s06)", why)
        # a dated plan and no dated film at all: there is no schedule to find a neighbour in, so the old rule again (it passed uncompared)
        undated = [{**v, "publish_at": ""} for v in led]
        ok, why = F.music_repeat(ace, {}, undated, "2026-12-23T16:00:00Z")
        self.assertFalse(ok); self.assertIn("the last film (/w/11, s11), no film of the ledger has a publish time", why)
        self.assertTrue(F.music_repeat({"name": "ace", "caption": piano}, {}, undated, "2026-12-23T16:00:00Z")[0])

    def test_a_film_with_an_unrendered_short_between_is_no_neighbour(self):
        sys.path.insert(0, str(ROOT))
        import film_check as F
        pulse = {"name": "ace", "caption": "modern tech electronic background"}
        led = [{"work": "/w/08", "film": "s08", "caption": pulse["caption"], "at": "1", "publish_at": "2027-01-07T16:00:00Z"}]
        self.assertFalse(F.music_repeat(pulse, {}, led, "2027-01-05T16:00:00Z")[0])  # without the schedule: neighbour
        ok, why = F.music_repeat(pulse, {}, led, "2027-01-05T16:00:00Z", ["2027-01-06T16:00:00Z", "2027-01-07T16:00:00Z"])
        self.assertTrue(ok, why)  # the short of 06.01 stands between them

    def test_a_synth_palette_compares_name_and_key_with_the_neighbour(self):
        sys.path.insert(0, str(ROOT))
        import film_check as F
        led = [{"work": "/w/a", "film": "a", "name": "drive", "key": 2, "at": "2", "publish_at": "2026-12-20"}]
        self.assertFalse(F.music_repeat({"name": "synth"}, {"name": "drive", "key": 2}, led, "2026-12-21")[0])
        self.assertTrue(F.music_repeat({"name": "synth"}, {"name": "drive", "key": 3}, led, "2026-12-21")[0])

    def test_the_publish_date_is_read_from_the_films_plan(self):
        sys.path.insert(0, str(ROOT))
        import film_check as F
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "plan.json").write_text(json.dumps({"publish_at": "2026-12-23T16:00:00Z"}))
            self.assertEqual(F._publish_at({"work": t}), "2026-12-23T16:00:00Z")
            self.assertEqual(F._publish_at({"work": t + "/gone"}), "")
            for damaged in ("[1]", '{"publish_at": "2026-12-2'):  # no date, no traceback, and a word about it: its music is compared with nobody's
                (Path(t) / "plan.json").write_text(damaged); err = io.StringIO()
                with contextlib.redirect_stderr(err): self.assertEqual(F._publish_at({"work": t}), "")
                self.assertIn(f"{Path(t) / 'plan.json'}", err.getvalue()); self.assertIn("publish time is not known", err.getvalue())
            (Path(t) / "plan.json").write_text(json.dumps({"name": "x"}))  # a plan.json without a date does not hide plan_short.json's
            (Path(t) / "plan_short.json").write_text(json.dumps({"publish_at": "2026-12-24T16:00:00Z"}))
            self.assertEqual(F._publish_at({"work": t}), "2026-12-24T16:00:00Z")
            (Path(t) / "publish_at").write_text("2027-01-12T16:00:00Z\n")  # the schedule's file wins over the plan
            self.assertEqual(F._publish_at({"work": t}), "2027-01-12T16:00:00Z")
            (Path(t) / "publish_at").write_text("2027-01-12")  # a date that would sort wrong: named, exit 2
            with self.assertRaises(SystemExit): F._publish_at({"work": t})

    def test_a_publish_time_of_a_plan_in_another_form_is_named_and_never_compared(self):
        """the times are compared as text: another form gave wrong neighbours in the schedule without a word, a number a TypeError
        (review 2026-12-24)"""
        import film_check as F
        with tempfile.TemporaryDirectory() as t:
            plan = Path(t) / "plan.json"
            for bad in ("2026-12-20 18:00+01:00", "2026-12-20", "20.12.2026", 20261220, "2026-13-45T16:00:00Z"):
                plan.write_text(json.dumps({"publish_at": bad})); err = io.StringIO()
                with self.assertRaises(SystemExit) as e, contextlib.redirect_stderr(err): F._publish_at({"work": t})
                self.assertEqual(e.exception.code, 2); self.assertIn(str(plan), err.getvalue()); self.assertIn("YYYY-MM-DDTHH:MM:SSZ", err.getvalue())
            for bad in ("2026-12-20 18:00+01:00", 20261220):
                with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()): F.utc_time(bad, "plan_x.json publish_at")
            self.assertEqual((F.utc_time(None, "x"), F.utc_time("2026-12-20T16:00:00Z", "x")), ("", "2026-12-20T16:00:00Z"))
