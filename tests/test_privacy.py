"""No client data readable on a picture or a clip the film shows (privacy.py, gate privacy.ocr; NOTES_LOG 216, ADR-0053).

Every picture here is drawn by the test itself (screen(): ffmpeg, the font of fonts/), with invented values: no capture of a real
app is kept in this repository.
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import privacy as P  # after the path insert: the scripts are not a package
import privacy_names as N
import privacy_patterns as X
import privacy_read as R
import privacy_shown as S
from privacy_markup import pictures_in

HAVE_OCR = bool(shutil.which("tesseract") and shutil.which("ffmpeg"))
# values that read like real ones (the checksums hold) and can belong to nobody:
FAKE = {"email": "jan.testowy@example.com",  # example.com is kept for examples (RFC 2606)
        "phone_pl": "+48 361 234 567",  # prefix 36 is a technical reserve of the Polish numbering plan (Dz.U. 2024 poz. 1862)
        "phone_is": "800 0012",  # 800 = freephone in Iceland: a service, never a person
        "plate_pl": "RZ 4721B",  # no B, D, I, O, Z in the vehicle's part of a Polish plate
        "plate_is": "QW 123",  # Q and W are no Icelandic letters
        "pesel": "44651401357",  # born in 2244 (month 05 + 60)
        "nip": "000-456-32-14",  # no tax office has a code that begins with 0
        "kennitala": "120174-0029"}  # the serial number of a kennitala starts at 20, here 00


def screen(path: Path, lines: list[str], blurred: tuple[str, ...] = (), width: int = 780) -> Path:
    """an app screen drawn: one text a line, 30 px black on white; the lines in `blurred` go through a blur, as a capture is blurred"""
    font, d, h = ROOT / "fonts" / "Montserrat-VF.ttf", path.parent, 60 + 60 * len(lines)
    def text(n: int, line: str) -> str:
        f = d / f"{path.stem}_{n}.txt"; f.write_text(line, encoding="utf-8")
        return f"drawtext=fontfile={font}:textfile={f}:fontsize=30:fontcolor=black:x=30:y={30 + 60 * n}"
    soft = [text(n, ln) for n, ln in enumerate(lines) if ln in blurred]
    sharp = [text(n, ln) for n, ln in enumerate(lines) if ln not in blurred]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=white:s={width}x{h}", "-frames:v", "1", "-vf",
                    ",".join([*soft, *(["gblur=sigma=9"] if soft else []), *sharp]) or "null", str(path)], check=True)
    return path


def clip(path: Path, picture: Path, seconds: float, shown: tuple[float, float]) -> Path:
    """a white clip that shows the picture between two of its seconds"""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=white:s=780x300:d={seconds}:r=30", "-i", str(picture), "-filter_complex",
                    f"[0][1]overlay=0:60:enable='between(t,{shown[0]},{shown[1]})'", "-c:v", "mpeg4", "-q:v", "2", str(path)], check=True)
    return path


def words(text: str) -> list[X.Word]:
    return [X.Word(t, (i * 50, 10, 40, 20)) for i, t in enumerate(text.split())]


def kinds(text: str, names: list[str] | None = None) -> set[str]:
    return {h.kind for h in R.line_hits(words(text), names or [])}


class Patterns(unittest.TestCase):
    def test_every_fake_value_is_found_by_its_kind(self):
        for kind, v in FAKE.items():
            with self.subTest(kind=kind):
                self.assertIn(kind, kinds(f"Klient {v} dzisiaj"))

    def test_ordinary_app_text_is_not_client_data(self):  # prices, sizes, dates, part names of a workshop app
        for line in ("Cena wymiany: 18.000 kr", "205/55 R18", "11/03/2026 18:00", "W5W/T10", "10000", "4000",
                     "NISSAN NOTE", "na poniedziałek 14.12, godz. 9:00", "Zaległe (4) Dziś (1) 7 dni (1)",
                     "Listopad 2026", "18\" x 1.000 kr za komplet 4 szt.", "numery OEM", "R18"):
            with self.subTest(line=line):
                self.assertEqual(kinds(line), set())

    def test_numbers_are_found_the_ways_people_write_them(self):
        """glued to a label, with brackets, dots, dashes, a country code: 24 of these 43 went past the gate until 2026-12-24"""
        ways = {"phone_pl": ("tel:361234567", "tel:+48361234567", "tel.361234567", "telefon361234567", "(36) 123 45 67", "Biuro (36) 123 45 67 czynne",
                             "(0-36) 123-45-67", "036 123 45 67", "0 36 123 45 67", "36 123 45 67", "36-123-45-67", "36/123 45 67", "36 1234567",
                             "361.234.567", "361-234-567", "361–234–567", "361 23 45 67", "48361234567", "(+48) 361 234 567", "0048 361 234 567",
                             "+48 36 123 45 67", "+48 (36) 123 45 67", "361 234 567, e-mail", "tel. 361-234-567."),
                "phone_is": ("sími:8000012", "sími 800.0012", "s. 800-0012", "+3548000012", "3548000012", "(+354) 800 0012", "00354 800 0012"),
                "nip": ("NIP:0004563214", "NIP 0004563214", "NIP: 000 456 32 14", "NIP:PL0004563214", "000-45-63-214"),
                "pesel": ("PESEL:44651401357", "PESEL 446514 01357", "44651401357"),
                "kennitala": ("kt:1201740029", "kt. 120174-0029", "kt 120174 0029", "kennitala: 1201740029")}
        for kind, lines in ways.items():
            for line in lines:
                with self.subTest(kind=kind, line=line): self.assertIn(kind, kinds(line))

    def test_a_digit_read_as_a_letter_or_a_bracket_is_still_a_digit(self):  # what tesseract made of two drawn numbers, 2026-12-24
        self.assertEqual(kinds("tel. +48 36] 254 567"), {"phone_pl"}); self.assertEqual(kinds("Simi 800 OO12"), {"phone_is"})
        for line in ("Ola i Iga [4]", "O2 lub l2", "(1) !! || [12]", "OLOOL Oil"): self.assertEqual((X.mend(line), kinds(line)), (line.replace("O2", "02").replace("l2", "12"), set()))

    def test_times_dates_amounts_versions_and_addresses_are_none(self):
        for line in ("12:30:45", "10:30-11:45", "24.12.2026", "2026-12-24", "24/12/2026 18:00", "2026-12-24T15:30:00", "20261224153000", "v2.1.270",
                     "512.0.1", "192.168.100.200", "10.0.36.123", "36.123.45.67", "1 234 567 zł", "361 234 567 zł", "361.234.567 kr.", "kr. 361.234.567",
                     "4.990.000 kr", "4990000 kr", "ISK 8000012", "€8000012", "1.234.567,89", "1.361.234.567", "61.234.567 zł", "800.0012",
                     "0,3612345678", "52.2296756, 21.0122287", "361 234 567 km", "8000012 B", "8000012 MB"):
            with self.subTest(line=line): self.assertEqual(kinds(line), set())

    def test_a_number_with_a_wrong_checksum_is_not_an_id(self):
        self.assertTrue(X.pesel_ok(FAKE["pesel"]) and X.nip_ok(FAKE["nip"]) and X.kennitala_ok(FAKE["kennitala"]))
        self.assertFalse(X.pesel_ok("44651401358"))
        self.assertFalse(X.nip_ok("0004563215"))
        self.assertFalse(X.kennitala_ok("1201740039"))

    def test_a_misread_id_under_its_label_still_fails(self):  # OCR reads a "3" as a "5" now and then
        self.assertFalse(X.pesel_ok("44651401557"))
        self.assertEqual(kinds("PESEL: 44651401557"), {"pesel"})
        self.assertEqual(kinds("nr 44651401557"), set())

    def test_a_digit_run_inside_a_longer_number_is_not_a_phone(self):
        self.assertNotIn("phone_pl", kinds("nr 12345123456789"))
        self.assertNotIn("phone_is", kinds("kod 8000012.5"))

    def test_client_names_from_the_list_match_without_accents(self):
        self.assertEqual(kinds("Wizyta: Jozef Kowalczyk", ["Józef Kowalczyk"]), {"client_name"})
        self.assertEqual(kinds("Wizyta: Józef", ["Józef Kowalczyk"]), set())

    def test_the_value_is_masked_and_never_printed_whole(self):
        for v in FAKE.values():
            m = X.mask(v)
            self.assertNotEqual(m, v)
            self.assertEqual(len(m), len(v))
            self.assertLessEqual(sum(c.isalnum() for c in m), 2)

    def test_the_box_covers_the_words_of_the_match(self):
        hits = R.line_hits(words("tel 361 234 567 jutro"), [])
        self.assertEqual([(h.kind, h.box) for h in hits], [("phone_pl", (50, 10, 140, 20))])

    def test_names_file_skips_comments_and_short_entries(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "n.txt"
            f.write_text("# klienci\nJan  Nowak\n\nAl\n", encoding="utf-8")
            self.assertEqual(N.load_names(f), ["Jan Nowak"])
        self.assertEqual(N.load_names(None), [])


class Settings(unittest.TestCase):  # style/privacy.json: what counts is data, so another country adds its own
    def test_own_patterns_join_the_built_in_ones_that_are_on(self):
        rx = X.patterns({"kinds": ["email"], "extra": {"iban_de": r"\bDE\d{2}(?: ?\d{4}){4} ?\d{2}\b"}})
        with mock.patch.object(R, "RX", rx):
            self.assertEqual(kinds("Konto DE89 3704 0044 0532 0130 00, tel. 361 234 567"), {"iban_de"})
            self.assertEqual(kinds("jan.testowy@example.com"), {"email"})
        self.assertEqual(kinds("tel. 361 234 567"), {"phone_pl"})  # the settings in the repository: every built-in kind

    def test_a_kind_nobody_knows_stops_it_by_name(self):
        with self.assertRaises(SystemExit) as e: X.patterns({"kinds": ["email", "fax"], "extra": {}})
        self.assertIn("fax", str(e.exception))


class OneListOfKeys(unittest.TestCase):
    """privacy_shown.SHOWN is the one list of the keys that put a picture or a clip on the screen. These tests find such keys in the code:
    a new one fails here until it stands in the list"""
    # the address a picture tag takes -> the key it comes from
    TAGS: ClassVar = {"esc(e.img)": "img", "esc(u)": "shots", "esc(src)": "avatar", "String(avatarHref).replace(/\"/g, '%22')": "avatar",
            "pathToFileURL(f).href.replace(/\"/g, '%22')": "logo", "pathToFileURL(path.resolve(`${base}.png`)).href": "url",
            "pathToFileURL(`${MEMES}/${m.img}`).href": "meme", "pathToFileURL(`${MEMES}/${img}`).href": "meme"}
    # what the assembly hands to ffmpeg -> the EDL key it comes from ...
    INPUTS: ClassVar = {'edl["sources"][s["src"]]': "sources", 'o["file"]': "overlays", 'b["file"]': "broll", 'e["file"]': "srcwin", 'edl["music"]': "music",
                        'edl["sfx"]': "sfx", 'fr["png"]': "frames"}
    # ... or it is made on the way: the cut, its parts, masks, frames of a card already rendered, a pipe
    MADE: ClassVar = {"rough", "lst", "vpart", "apart", "BRK[i]", "mask", "cmask", "hmask", "cring", "frame", "pip_track", "corner_track", "frame_of(e)", "str(src)", "str(mov)",
                      "str(front)", '"-"', "_vc(rough"}

    def card_code(self) -> dict[str, str]:
        """the files a card is drawn with: gfx/render.mjs and everything it imports"""
        seen: dict[str, str] = {}
        todo = [ROOT / "gfx" / "render.mjs"]
        while todo:
            f = todo.pop()
            if f.name in seen: continue
            seen[f.name] = "\n".join(ln for ln in f.read_text().splitlines() if not ln.strip().startswith("//"))
            todo += [f.parent / m for m in re.findall(r"from '\./([^']+)'", seen[f.name])]
        self.assertGreater(len(seen), 10)
        return seen

    def test_every_picture_tag_of_a_card_takes_its_address_from_a_listed_key(self):
        found = {}
        for name, code in self.card_code().items():
            for m in re.finditer(r"<(?:img|image|video|source|iframe|object|embed)\b[^>]*?\b(?:src|href|data)=\"\$\{((?:[^{}`]|`[^`]*`|\{[^{}]*\})*)\}", code): found.setdefault(m.group(1), name)
            tags = len(re.findall(r"<(?:img|image|video|source|iframe|object|embed)\b[^>]*?\b(?:src|href|data)=", code))
            self.assertEqual(tags, sum(1 for _ in re.finditer(r"<(?:img|image|video|source|iframe|object|embed)\b[^>]*?\b(?:src|href|data)=\"\$\{", code)), f"{name}: a picture tag this test cannot read")
        self.assertEqual({e: n for e, n in found.items() if e not in self.TAGS}, {}, "a card draws a picture from a new address: add its key to privacy_shown.SHOWN and here")
        self.assertLessEqual(set(self.TAGS.values()), set(S.SHOWN["card"]))

    def test_every_field_a_card_checks_as_an_address_is_listed(self):
        keys, lines = set(), 0
        for name, code in self.card_code().items():
            for ln in code.splitlines():
                if not re.search(r"\^\(\?*:?file:|\(ph\|tb\|file\)", ln): continue
                lines += 1
                got = re.findall(r"\.test\(\w+\.(\w+)\)", ln) + re.findall(r"\w+\.(\w+)\.every\(", ln) + [k for m in re.findall(r"for \(const k of \[([^\]]*)\]\)", ln) for k in re.findall(r"'(\w+)'", m)] \
                    + re.findall(r"String\((src) \?\?", ln)
                self.assertTrue(got, f"{name}: an address checked in a way this test cannot read: {ln.strip()[:160]}")
                keys |= set(got)
        self.assertGreaterEqual(lines, 5)
        self.assertLessEqual(keys, set(S.SHOWN["card"]), "a field takes an address: add it to privacy_shown.SHOWN")

    def test_every_file_the_edl_hands_to_ffmpeg_is_listed(self):
        unknown = {}
        for name in ("assemble.py", "behind.py", "breakout.py", "source_window.py", "audio_mix.py"):
            for m in re.finditer(r'"-i", ((?:[^,\]\[]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])+)', (ROOT / name).read_text()):
                e = m.group(1).strip()
                if e not in self.INPUTS and e not in self.MADE and "color=c=" not in e and "pip_mask.png" not in e: unknown[e] = name
        self.assertEqual(unknown, {}, "ffmpeg gets a new input: when it comes from the EDL, add its key to privacy_shown.SHOWN and to INPUTS; when the assembly makes it, to MADE")
        self.assertLessEqual(set(self.INPUTS.values()), set(S.SHOWN["edl"]))


def film(w: Path, cards: object = (), edl: dict | None = None, names: str | None = "# none: every value in this test is invented\n", **plan) -> Path:
    (w / "specs.json").write_text(json.dumps(cards)); (w / "edl_long.json").write_text(json.dumps(edl or {}))
    (w / "plan_long.json").write_text(json.dumps({"name": "long", "gfx_specs": "specs.json", "edl_out": "edl_long.json", **plan}))
    if names is not None: (w / P.NAMES_FILE).write_text(names, encoding="utf-8")
    return w / "plan_long.json"


def run(plan: Path, *flags: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out): rc = P.main(["check", str(plan), *flags])
    return rc, out.getvalue()


class WhatAFilmShows(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.w = Path(t.name)
        t2 = tempfile.TemporaryDirectory(); self.addCleanup(t2.cleanup); self.tmp = Path(t2.name)

    def shown(self, plan: Path) -> dict[str, S.Shown]:
        return {s.what: s for s in S.shown(plan, self.tmp)}

    def test_a_picture_on_any_kind_of_card_or_piece_is_found(self):
        png = "data:image/png;base64," + base64.b64encode(b"x").decode()
        plan = film(self.w, [
            {"id": "c1", "type": "scene", "els": [{"k": "phone", "id": "tel", "shots": ["file:///x/a.png"]}, {"k": "panel", "id": "win", "img": "file:///x/b.png"},
                                                   {"k": "prop", "id": "cup", "src": "file:pp/cup.svg"}, {"k": "prop", "id": "icon", "src": "ph:bread"},
                                                   {"k": "yt", "id": "yt", "avatar": png, "msgs": [{"name": "x", "avatar": "file:///x/c.png"}]},
                                                   {"k": "prop", "id": "drawn", "svg": '<svg><use href="#a"/><image href="file:///x/d.png"/></svg>'}]},
            {"id": "w1", "type": "web", "img": "own.png", "src": "Source: a page"}, {"id": "end", "type": "end", "logo": "logo.png"},
            {"id": "s1", "type": "slide", "html": '<p style="background:url(file:///x/e.png)"><img src="file:///x/f.png"></p>'},
            {"id": "new", "type": "scene", "els": [{"k": "poster", "id": "p", "photo": "file:///x/g.png"}]}])
        got = self.shown(plan)
        self.assertEqual({s.path.name for s in S.shown(plan, self.tmp) if s.path},
                         {"a.png", "b.png", "cup.svg", "data1.png", "c.png", "d.png", "own.png", "logo.png", "e.png", "f.png", "g.png"})
        self.assertEqual(got["card c1 tel shots"].path, Path("/x/a.png"))
        self.assertEqual(got["card c1 cup src"].path, self.w / "pp/cup.svg")  # a prop's file lies next to the specs
        self.assertTrue(got["card c1 tel shots"].app and not got["card c1 win img"].app)  # a phone must show words, a photo in a window need not

    def test_the_edl_gives_its_windows_and_its_b_roll(self):
        got = self.shown(film(self.w, edl={"srcwin": [{"id": "page", "url": "https://example.com", "file": "s/c.webm"}, {"id": "tool", "demo": {}, "file": "s/k.webm"}],
                                           "broll": [{"id": "broll_7", "file": "/b/mine.mp4", "at": 3.0, "dur": 2.5, "ss": 1.0},
                                                     {"id": "broll_9", "file": "/b/pexels_12_1920x1080.mp4", "at": 9.0, "dur": 2.0}]}))
        self.assertEqual(got["b-roll broll_7"].span, (1.0, 2.5))  # the part the film plays
        self.assertEqual([got[k].public for k in ("source window page", "source window tool", "b-roll broll_7", "b-roll broll_9")], [True, False, False, True])

    def test_an_address_is_followed_the_way_a_browser_does(self):
        """%20, ?x=1 and #part belong to an address, not to the name of the file; a file that has such a name keeps it"""
        for f in ("a b.png", "c.png", "d%20e.png"): (self.w / f).write_bytes(b"x")
        for ref, want in (("a%20b.png", "a b.png"), ("c.png?x=1", "c.png"), ("c.png#part", "c.png"), ("d%20e.png", "d%20e.png"), ("file:c.png?x=1", "c.png")):
            with self.subTest(ref): self.assertEqual(S.resolve(ref, self.w, self.tmp), (self.w / want, ""))

    def test_a_news_bar_is_trusted_only_where_this_films_run_drew_it(self):
        """any png under "frames" was laid over the film unread (review of 2026-12-25)"""
        import news_frame
        own = self.w / "news_frame" / news_frame._name("{}"); own.mkdir(parents=True); (own / "frame.json").write_text("{}")
        for f in (own / "bg.png", own / "capture.png", self.w / "capture.png"): f.write_bytes(b"x")
        frame = lambda f: {"png": str(f), "y": 160, "t0": 0, "t1": 2}
        shown = lambda *fs: [s.path.name for s in S.shown(film(self.w, edl={"frames": [frame(f) for f in fs]}), self.tmp) if s.path]
        self.assertEqual(shown(own / "bg.png"), []); self.assertEqual(shown(self.w / "capture.png", own / "capture.png"), ["capture.png"] * 2)
        (own / "frame.json").write_text('{"name": "other words"}'); self.assertEqual(shown(own / "bg.png"), ["bg.png"])  # not the words it was drawn from

    def test_a_file_nobody_can_read_is_named_and_never_skipped(self):
        (self.w / "app_screens" / "sub").mkdir(parents=True)
        for f in ("app_screens/list.heic", "app_screens/sub/two.png"): (self.w / f).write_bytes(b"x")
        got = S.shown(film(self.w, [{"id": "c", "els": [{"k": "panel", "id": "p", "img": "https://example.com/x.png"}, {"k": "panel", "id": "q", "img": "data:image/png;base64,%%%"}]}]), self.tmp)
        self.assertEqual({s.ref[:22]: bool(s.path) for s in got}, {"list.heic": False, "two.png": True, "https://example.com/x.": False, "data:image/png;base64,": False})
        self.assertTrue(all(s.why for s in got if s.path is None))

    def test_a_drawing_that_holds_itself_does_not_run_for_ever(self):
        (self.w / "loop.svg").write_text('<svg><image href="loop.svg"/></svg>')
        got = S.shown(film(self.w, [{"id": "c", "els": [{"k": "prop", "src": "file:loop.svg"}]}]), self.tmp)
        self.assertEqual([bool(s.path) for s in got], [True, True, False]); self.assertIn("flatten", got[-1].why)

    def test_a_web_card_is_read_where_the_capture_tool_puts_its_page(self):
        plan = film(self.w, [{"id": "w1", "type": "web", "url": "https://example.com/a", "find": "a sentence of the page"}])
        page = self.shown(plan)["web card w1"]
        self.assertIsNone(page.path); self.assertIn("webshot.mjs", page.why)  # not taken yet: stops the film, never "nothing to read"
        where = json.loads(subprocess.run(["node", str(ROOT / "gfx/webshot.mjs"), "--where", str(self.w / "specs.json"), str(self.w / "gfx")], capture_output=True, text=True, check=True).stdout)
        Path(where[0]["file"]).parent.mkdir(parents=True); Path(where[0]["file"]).write_bytes(b"x")
        self.assertEqual(self.shown(plan)["web card w1"].path, Path(where[0]["file"]))


class TypedMarkup(unittest.TestCase):
    """svg and html typed in a card, read the way a browser reads them (review 2026-12-24: only an address in quotes was seen, and only the
    first one of a tag; the rest passed as "the film shows no picture or clip")"""

    def test_an_address_is_found_however_it_is_written(self):
        for markup, want in (
                ("<img src=a.png>", ["a.png"]), ("<IMG SRC='a b.png'>", ["a b.png"]), ('<img data-src="ok.png" src="secret.png">', ["secret.png"]),
                ('<img srcset="a.png 1x, b.png 2x" src=c.png>', ["a.png", "b.png", "c.png"]), ('<picture><source srcset="w.webp 800w"><img src="y.png"></picture>', ["w.webp", "y.png"]),
                ('<img srcset="data:image/png;base64,AA==, b.png 2x">', ["b.png", "data:image/png;base64,AA=="]),
                ("<video poster=p.png src=v.mp4></video>", ["p.png", "v.mp4"]), ("<object data=a.svg></object><embed src=b.svg>", ["a.svg", "b.svg"]), ("<input type=image src=a.png>", ["a.png"]),
                ('<svg><image xlink:href="a.png"/><use href="#id"/><rect fill="url(#g)" filter="url(\'f.svg#blur\')"/></svg>', ["a.png", "f.svg#blur"]), ("<svg:image href='a.png'/>", ["a.png"]),
                ("<div style='background:url( a.png )'>", ["a.png"]), ("<div style='background-image:image-set(\"a.png\" 1x, url(b.png) 2x)'>", ["a.png", "b.png"]), ("<table background=a.png>", ["a.png"]),
                ('<style>.x{background:url("a b.png")} /* url(old.png) */ @font-face{src:url(f.woff2)}</style>', ["a b.png"]), ("<b style='background:url(sh\\6f t.png)'>", ["shot.png"]),
                ('<img src="a.png?x=1&amp;y=2">', ["a.png?x=1&y=2"]),
                ('<p>src="a.png"</p><a href="b.png">b</a><!-- <img src=c.png> --><img src="d.png" alt="no picture">', ["d.png"])):
            with self.subTest(markup): self.assertEqual((sorted(pictures_in(markup)[0]), pictures_in(markup)[1]), (want, []))

    def test_a_picture_whose_address_is_not_understood_is_named(self):
        for markup in ("<img>", '<img data-src="a.png">', '<img src="">', "<svg><image/></svg>", '<p><img src="a.png', "<img src=x.png onerror=\"this.src='b.png'\">", "<iframe srcdoc='<img src=a.png>'></iframe>",
                       "<div style='background:url(\"a.png)'>", "<style>@import 'x.css';</style>", "<object></object>", "<input type=image>"):
            with self.subTest(markup): self.assertTrue(pictures_in(markup)[1], markup)
        with tempfile.TemporaryDirectory() as d:
            rc, out = run(film(Path(d), [{"id": "f", "type": "float", "html": "<p>Plan</p><img data-src=a.png>"}]))
        self.assertEqual(rc, 1, out); self.assertIn("card f html", out); self.assertIn("could not be understood", out)


REFEREE = """import { chromium } from 'playwright-core'; import fs from 'fs';
const [dir] = process.argv.slice(-1), list = JSON.parse(fs.readFileSync(0, 'utf8')), out = [];
const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', chromiumSandbox: true, args: ['--disable-gpu'] });
for (const m of list) {
  const p = await b.newPage(), asked = new Set(); p.on('request', r => asked.add(decodeURIComponent(r.url().split('/').pop())));
  await p.goto(`file://${dir}/page.html`); asked.clear();
  await p.evaluate(h => { document.body.innerHTML = h; }, m); await p.waitForTimeout(150); out.push([...asked]); await p.close();
}
await b.close(); console.log(JSON.stringify(out));"""


@unittest.skipUnless(shutil.which("node") and Path("/usr/bin/google-chrome").exists(), "no node or Chrome")
class ChromeIsTheReferee(unittest.TestCase):
    def test_whatever_chrome_asks_for_is_found_or_named(self):
        """no list of ours says what a browser does with a line of html: Chrome does"""
        ways = ["<img src=a.png>", "<img\nsrc\n=\na.png>", "<img/src=a.png>", "<img src=\"a.png\"class=x>", "<img src='a.png' src='b.png'>", "<img src=&#97;.png>", "<img src=`a.png`>", "<img src='a.png",
                '<img data-src="ok.png" src="secret.png">', '<img srcset="a.png 1x, b.png 2x" src=c.png>', "<video poster=p.png src=v.mp4></video>", "<video><source src=a.mp4></video>", "<object data=a.svg></object><embed src=b.svg>",
                "<input type=image src=a.png>", '<svg><image xlink:href="a.png"/></svg>', "<svg><image href='a.png'><set attributeName=href to='b.png'/></image></svg>",
                "<svg><filter id=f><feImage href='a.png'/></filter><rect filter='url(#f)' width=9 height=9 /></svg>", "<table background=a.png><tr><td>x</table>", "<div style='background:url(a.png)'>x</div>",
                "<div style='background:url(a.png'>x</div>", '<div style="background:URL(&quot;a.png&quot;)">x</div>', "<div style='background:image-set(\"a.png\" 1x, url(b.png) 2x)'>x</div>", "<div style='background:url(sh\\6f t.png)'>x</div>",
                "<div style='border-image:url(a.png) 3;border:3px solid'>x</div>", "<div style='mask:url(a.png)'>x</div>", "<ul style='list-style-image:url(a.png)'><li>x</ul>", "<style>p::before{content:url(a.png)}</style><p>x",
                "<style>@import 'a.css';</style>", "<link rel=stylesheet href=a.css>", "<iframe srcdoc='<img src=a.png>'></iframe>", "<iframe src=a.html></iframe>",
                "<!--><img src=a.png>-->", "<!---><img src=a.png>-->", "<!-- x --!><img src=a.png>-->", "<style/>p{background:url(a.png)}</style><p>x", "<div style='background:u\\72l(a.png)'>x</div>",
                "<div style='background:url(\"/*\"),url(a.png),url(\"*/\")'>x</div>", "<style><!-- p{background:url(a.png)} --></style><p>x"]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "page.html").write_text("<!doctype html><body></body>")
            r = subprocess.run(["node", "--input-type=module", "-e", REFEREE, d], input=json.dumps(ways), capture_output=True, text=True, check=False, cwd=ROOT, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        asked = json.loads(r.stdout); self.assertGreater(sum(map(len, asked)), 25)  # Chrome did ask
        for way, files in zip(ways, asked, strict=True):
            got, odd = pictures_in(way)
            with self.subTest(way): self.assertTrue(odd or set(files) <= {g.rsplit('/', 1)[-1] for g in got}, (files, got))


class NamesList(unittest.TestCase):
    def test_a_list_of_first_names_with_no_name_in_it_stops_the_film(self):
        """a rebuild that failed leaves the header alone: every name passed without a word (review 2026-12-24)"""
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "names.txt"; f.write_text("# first names\n\n")
            self.assertIn("has no name in it", N.people_problem(N.load_people(f)))
            f.write_text("# first names\nJan\n"); self.assertEqual(N.people_problem(N.load_people(f)), "")
        self.assertIn("no first-name list", N.people_problem(None))

    def test_a_missing_or_empty_list_is_a_problem_and_an_empty_list_with_a_reason_is_not(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / P.NAMES_FILE
            self.assertIn("no client list", N.names_problem(f))
            f.write_text("# klienci\n")
            self.assertIn("no names", N.names_problem(f))
            f.write_text("# none: short\n")
            self.assertIn("no names", N.names_problem(f))
            f.write_text("# none: the app showed only demo data, no client was ever entered\n")
            self.assertEqual(N.names_problem(f), "")
            f.write_text("Jan Nowak\n")
            self.assertEqual(N.names_problem(f), "")

    def test_a_film_without_app_captures_needs_no_list(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(film(Path(d), names=None))[0], 0)

    def test_no_tesseract_is_bad_usage_not_a_pass(self):
        old = P.TESSERACT
        P.TESSERACT = "tesseract-missing-for-the-test"
        try:
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(run(film(Path(d), names=None))[0], 2)
        finally:
            P.TESSERACT = old


PEOPLE = N.People(frozenset({"jan", "kamil", "anna", "jozef"}), frozenset({"kamil jan"}))


class PersonNames(unittest.TestCase):  # names found with no client list on disk
    def test_a_first_name_next_to_a_capitalised_word_is_a_person(self):
        self.assertEqual([h.kind for h in N.person_hits(words("Wizyta: Jan Kowalski jutro"), PEOPLE)], ["person_name"])
        self.assertEqual([h.kind for h in N.person_hits(words("Kowalski Anna, 9:00"), PEOPLE)], ["person_name"])
        self.assertEqual([h.kind for h in N.person_hits(words("Józef Kowalczyk"), PEOPLE)], ["person_name"])  # accents folded

    def test_double_names_and_capitals_are_people_too(self):
        for line in ("Anna-Maria Nowak", "Jan Kowalska-Nowak", "KOWALSKI JAN", "Kowalski JAN"):
            self.assertEqual([h.kind for h in N.person_hits(words(line), PEOPLE)], ["person_name"], line)
        self.assertEqual(N.person_hits(words("ZLECENIA NA DZIŚ"), PEOPLE), [])  # a heading with no first name

    def test_a_surname_with_an_initial_is_a_person(self):
        self.assertEqual([h.kind for h in N.person_hits(words("Klient: Kowalski J."), PEOPLE)], ["person_name"])
        self.assertEqual([h.kind for h in N.person_hits(words("Wiśniewska A., tel."), PEOPLE)], ["person_name"])
        self.assertEqual(N.person_hits(words("Etap B. Rozdział C."), PEOPLE), [])

    def test_icelandic_patronyms_are_people(self):  # their first names are not on a Polish list
        for line in ("Guðmundur Jónsson", "Sigríður Ólafsdóttir", "Jón Sigurðsson"):
            self.assertEqual([h.kind for h in N.person_hits(words(line), PEOPLE)], ["person_name"], line)
        for line in ("Helgi Gíslason", "Ólafur Arnarson", "Einar Hákonarson", "JÓN JÓNSSON"):
            self.assertEqual([h.kind for h in N.person_hits(words(line), PEOPLE)], ["person_name"], line)
        self.assertEqual([h.kind for h in N.person_hits(words("Klient: Guðmundsson J."), PEOPLE)], ["person_name"])
        for line in ("Total Comparison", "Cena Person", "Rynek Reason", "Tom Lesson"):  # English words, no name
            self.assertEqual(N.person_hits(words(line), N.People(frozenset({"jan"}), frozenset())), [], line)

    def test_ocr_noise_and_acronyms_are_not_people(self):  # "AI i z AI" read as "Ali ZAL"
        people = N.People(frozenset({"ali"}), frozenset())
        self.assertEqual(N.person_hits(words("stoperem przed Ali ZAL"), people), [])
        self.assertEqual(N.person_hits(words("Me LILLY EV Ley VY I"), N.People(frozenset({"lilly"}), frozenset())), [])

    def test_the_allow_list_and_lower_case_words_are_not_people(self):
        self.assertEqual(N.person_hits(words("Autor: Kamil Jan"), PEOPLE), [])
        self.assertEqual(N.person_hits(words("jan kowalski"), PEOPLE), [])  # a name is written with capitals
        self.assertEqual(N.person_hits(words("Nowe Zlecenie Opony"), PEOPLE), [])  # no first name of the register

    def test_the_value_is_masked(self):
        self.assertEqual(N.person_hits(words("Jan Kowalski"), PEOPLE)[0].masked, "J** *******i")

    def test_the_register_list_is_in_the_repo_and_read(self):
        people = N.load_people()
        self.assertIsNotNone(people)
        assert people is not None
        self.assertGreater(len(people.first), 1000)
        self.assertTrue({"jan", "anna", "piotr", "malgorzata"} <= people.first)
        self.assertIn("kamil jan", people.allow)

    def test_no_first_name_list_fails_the_film(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(N.load_people(Path(d) / "none.txt"))
        self.assertIn("no first-name list", N.people_problem(None))
        self.assertEqual(N.people_problem(PEOPLE), "")

    def test_a_film_adds_its_own_allowed_names_and_each_leaves_a_trace(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "first.txt"; f.write_text("# h\nJake\n")
            people = N.load_people(f, Path(d) / "no_allow.txt", {"Jake Example": "2026-12-24: the author of the quoted article"})
        assert people is not None
        self.assertEqual(N.person_hits(words("passenger Jake Example said"), people), [])
        self.assertEqual(people.let, {"jake example"})


class ExemptionsCarryADatedReason(unittest.TestCase):
    WHY = "2026-12-24: the author of the quoted article"

    def test_a_row_without_a_date_or_a_reason_leaves_nothing_out_and_is_named(self):
        for bad in ("the author of the article", "2026-12-24", "2026-12-24: ok", "", None):
            ex = P.exemptions({"privacy_allow": {"Jan Kowalski": bad}, "privacy_public": {"page": bad}, "privacy_people_public": {"page": bad}})
            self.assertEqual((ex.allow, ex.public, ex.people), ({}, {}, {}), bad)
            self.assertEqual(len(ex.bad), 3); self.assertNotIn("Kowalski", " ".join(ex.bad))  # the log never spells the name
        self.assertEqual(P.exemptions({"privacy_allow": ["Jan Kowalski"]}).allow, {})  # a bare list has no reason
        self.assertEqual(P.exemptions({"privacy_allow": {"Jan Kowalski": self.WHY}}).allow, {"Jan Kowalski": self.WHY})


@unittest.skipUnless(HAVE_OCR, "tesseract + ffmpeg needed")
class RealOcr(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.w = Path(t.name)

    def client(self, name: str = "client.png") -> Path:
        return screen(self.w / name, ["Klient tel. 361 234 567 dzisiaj", "Wizyta w czwartek"])

    def test_every_kind_of_client_data_drawn_on_a_screen_fails(self):
        f = screen(self.w / "s.png", ["Klient", f"e-mail: {FAKE['email']}", f"tel. {FAKE['phone_pl']}", f"Nr rej. {FAKE['plate_pl']}", f"Bílnúmer {FAKE['plate_is']}",
                                      f"Sími {FAKE['phone_is']}", f"PESEL {FAKE['pesel']}", f"NIP {FAKE['nip']}", f"Kennitala {FAKE['kennitala']}", "Wizyta: Józef Kowalczyk"])
        r = R.scan(f, ["Józef Kowalczyk"])[0]
        self.assertEqual({h.kind for h in r.hits}, set(FAKE) | {"client_name"})
        for h in r.hits:
            self.assertNotIn(h.masked, FAKE.values()); self.assertGreater(h.box[2], 0)

    def test_a_number_glued_to_its_label_or_in_brackets_is_read(self):
        for line in ("Zadzwoń tel:361234567 jutro", "Biuro (36) 123 45 67 czynne"):
            self.assertEqual([h.kind for h in R.scan(screen(self.w / "n.png", [line]), [])[0].hits], ["phone_pl"], line)

    def test_blurred_client_data_under_readable_app_text_passes(self):
        app = ["Zlecenie na dziś, czwartek 14.12, godz. 9:00", "Wymiana opon 205/55 R18, komplet 4 szt.", "Cena: 18.000 kr", "Nissan Note"]
        data = ("Wizyta: Józef Kowalczyk", f"tel. {FAKE['phone_pl']}", FAKE["email"])
        f = screen(self.w / "b.png", [app[0], *data[:2], app[1], app[2], data[2], app[3]], blurred=data)
        r = R.scan(f, ["Józef Kowalczyk"], N.load_people())[0]
        self.assertEqual((r.error, [(h.kind, h.masked) for h in r.hits]), ("", []))
        self.assertGreater(r.words, 10)  # the app text was read: the capture was checked, not skipped

    def test_client_data_stops_the_film_wherever_the_picture_stands(self):
        """red until 2026-12-24 for all but the phone: "OK (the film shows no app capture)" over a readable phone number"""
        png = self.client()
        data = "data:image/png;base64," + base64.b64encode(png.read_bytes()).decode()
        (self.w / "page.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg"><image href="{data}"/></svg>')
        places = {"phone": [{"id": "c", "els": [{"k": "phone", "shots": [png.as_uri()]}]}],
                  "panel": [{"id": "c", "els": [{"k": "panel", "w": 900, "h": 600, "img": png.as_uri()}]}],
                  "panel, data": [{"id": "c", "els": [{"k": "panel", "w": 900, "h": 600, "img": data}]}],
                  "web, own capture": [{"id": "w", "type": "web", "img": "client.png", "box": [0, 0, 700, 200], "url": "https://example.com", "title": "t"}],
                  "slide": [{"id": "s", "type": "slide", "html": f'<img src="{png.as_uri()}">'}],
                  "svg": [{"id": "c", "els": [{"k": "prop", "src": "file:page.svg"}]}],
                  "end card": [{"id": "e", "type": "end", "logo": "client.png"}]}
        for name, cards in places.items():
            with self.subTest(name):
                rc, out = run(film(self.w, cards))
                self.assertEqual(rc, 1, out); self.assertIn("phone_pl", out); self.assertNotIn("361 234 567", out)

    def test_a_page_in_the_browser_window_card_is_read(self):
        plan = film(self.w, [{"id": "w1", "type": "web", "url": "https://example.com/a", "find": "a sentence of the page"}])
        self.assertEqual(run(plan)[0], 1)  # its page is not taken yet
        f = Path(json.loads(subprocess.run(["node", str(ROOT / "gfx/webshot.mjs"), "--where", str(self.w / "specs.json"), str(self.w / "gfx")], capture_output=True, text=True, check=True).stdout)[0]["file"])
        f.parent.mkdir(parents=True); shutil.copy(self.client(), f)
        self.assertIn("phone_pl", run(plan)[1])
        d = json.loads(plan.read_text()); d["privacy_public"] = {"w1": "2026-12-24: the price page of a shop, open to everybody"}; plan.write_text(json.dumps(d))
        rc, out = run(plan); self.assertEqual(rc, 0, out); self.assertIn("web card w1 not read: 2026-12-24", out)

    def test_client_data_in_a_b_roll_clip_stops_the_film_only_in_the_part_it_plays(self):
        v = clip(self.w / "mine.mp4", self.client(), 6.0, (3.1, 3.4))
        shown = lambda ss, dur: run(film(self.w, edl={"broll": [{"id": "broll_4", "file": str(v), "at": 1.0, "dur": dur, "ss": ss}]}))
        rc, out = shown(2.5, 2.0); self.assertEqual(rc, 1, out); self.assertIn("phone_pl", out)
        self.assertTrue(all(3.0 <= float(t) <= 3.5 for t in re.findall(r"t=([\d.]+)s: phone_pl", out)), out)  # the clip's own seconds
        rc, out = shown(0.0, 2.0); self.assertEqual(rc, 0, out); self.assertIn("a picture without words", out)  # footage holds no words

    def test_a_picture_that_cannot_be_read_stops_the_film(self):
        for name, cards in {"on the web": [{"id": "c", "els": [{"k": "panel", "img": "https://example.com/x.png"}]}], "missing": [{"id": "c", "els": [{"k": "panel", "img": "file:///gone.png"}]}],
                            "broken data": [{"id": "c", "els": [{"k": "panel", "img": "data:image/png;base64,%%%"}]}]}.items():
            with self.subTest(name): self.assertEqual(run(film(self.w, cards))[0], 1)
        (self.w / "app_screens").mkdir(); (self.w / "app_screens" / "a.heic").write_bytes(b"x")
        rc, out = run(film(self.w)); self.assertEqual(rc, 1); self.assertIn("a.heic", out)

    def test_a_drawing_a_logo_or_a_stock_clip_needs_no_list_of_clients_and_a_capture_does(self):
        screen(self.w / "logo.png", ["Piekarnia"])
        self.assertEqual(run(film(self.w, [{"id": "e", "type": "end", "logo": "logo.png"}], names=None))[0], 0)
        plan = film(self.w, [{"id": "c", "els": [{"k": "phone", "shots": [screen(self.w / "a.png", ["Kalendarz na czwartek"]).as_uri()]}]}], names=None)
        rc, out = run(plan); self.assertEqual(rc, 1); self.assertIn("no client list", out)
        (self.w / P.NAMES_FILE).write_text("Józef Kowalczyk\n", encoding="utf-8")
        self.assertEqual(run(plan)[0], 0)

    def test_a_listed_client_name_left_readable_fails(self):
        f = screen(self.w / "a.png", ["Wizyta: Józef Kowalczyk"])
        self.assertEqual(run(film(self.w, [{"id": "c", "els": [{"k": "phone", "shots": [f.as_uri()]}]}], names="Józef Kowalczyk\n"))[0], 1)

    def test_an_allowed_name_needs_a_dated_reason_and_stands_in_the_report(self):
        cards = [{"id": "c", "els": [{"k": "phone", "shots": [screen(self.w / "a.png", ["Wizyta Jan Kowalski jutro"]).as_uri()]}]}]
        self.assertEqual(run(film(self.w, cards))[0], 1)
        self.assertEqual(run(film(self.w, cards, privacy_allow=["Jan Kowalski"]))[0], 1)  # silent until 2026-12-24
        plan = film(self.w, cards, privacy_allow={"Jan Kowalski": "2026-12-24: he is the author of the quoted book"})
        rc, out = run(plan); self.assertEqual(rc, 0, out); self.assertIn("let through, j** *******i: 2026-12-24", out); self.assertNotIn("Kowalski", out)
        js = json.loads(run(plan, "--json")[1]); self.assertEqual(len(js["let_through"]), 1); self.assertIn("2026-12-24", js["exempt"][0])

    def test_his_own_name_passes(self):  # style/privacy_allow.txt
        r = R.scan(screen(self.w / "own.png", ["Autor Kamil Jan"]), [], N.load_people())[0]
        self.assertEqual((r.hits, r.error), ([], ""))

    def test_a_capture_with_no_readable_word_fails(self):
        self.assertEqual(R.scan(screen(self.w / "blank.png", [" "]), [])[0].error, R.UNREAD)

    def test_an_ocr_timeout_fails_the_capture(self):
        f = self.client()
        with mock.patch.object(R, "OCR_TIMEOUT", 0.001): self.assertIn("OCR failed", R.scan(f, [])[0].error)

    def test_an_email_on_screen_for_a_third_of_a_second_in_a_recording_fails(self):  # one frame per dur/60 s missed it
        r = R.scan(clip(self.w / "demo.mp4", screen(self.w / "e.png", [f"e-mail: {FAKE['email']}"]), 6.0, (3.1, 3.4)), [])
        hit = [x for x in r if x.hits]
        self.assertEqual([h.kind for x in hit for h in x.hits][:1], ["email"])
        self.assertTrue(all(3.0 <= float(x.where.removeprefix("t=").removesuffix("s")) <= 3.5 for x in hit))


HTML = 'xmlns="http://www.w3.org/1999/xhtml"'


@unittest.skipUnless(HAVE_OCR and shutil.which("node") and Path("/usr/bin/google-chrome").exists(), "no tesseract, ffmpeg, node or Chrome")
class Drawings(unittest.TestCase):
    """an .svg is read as Chrome draws it (review 2026-12-24: only its <text> was read, so a screenshot saved as svg passed with 0 words)"""

    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.w = Path(t.name); (self.w / "app_screens").mkdir()

    def svg(self, inside: str, name: str = "app_screens/screen.svg", box: str = "390 300") -> Path:
        f = self.w / name; f.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {box}">{inside}</svg>'); return f

    def test_an_svg_is_an_icon_or_a_prop_and_never_a_capture(self):
        """what moves shows its words later, html inside and a drawing larger than a card hold more than is read (review 2026-12-25)"""
        words = f'<text x="10" y="40" font-size="20">{FAKE["email"]}</text>'
        bad = {"html inside": (f'<foreignObject width="390" height="300"><div {HTML}>{FAKE["email"]}</div></foreignObject>', "390 300"), "animate": (f'<g opacity="0">{words}<animate attributeName="opacity" to="1" dur="1s"/></g>', "390 300"),
               "set": ('<rect width="9" height="9"><set attributeName="x" to="5"/></rect>', "390 300"), "keyframes": ("<style>@keyframes a{to{opacity:1}}</style><rect/>", "390 300"), "transition": ('<rect style="transition:opacity 1s"/>', "390 300"),
               "script": ("<script>1</script><rect/>", "390 300"), "wide": ("<rect/>", "3840 2160"), "tall": ("<rect/>", "390 8000"), "square": ("<rect/>", "2000 2000")}
        for name, (inside, box) in bad.items():
            with self.subTest(name):
                f = self.svg(inside, box=box); self.assertIn("save the capture as PNG", R.scan(f, [], app=False)[0].error)
                rc, out = run(film(self.w)); self.assertEqual(rc, 1, out); self.assertIn("save the capture as PNG", out)
                f.unlink()
                if box != "390 300": continue
                rc, out = run(film(self.w, [{"id": "f", "type": "float", "html": f"<p>Plan</p><svg>{inside}</svg>"}]))  # typed on a card as well
                self.assertEqual(rc, 1, out); self.assertIn("save the capture as PNG", out)
        for wide in ('width="3000"', 'height="3000px"'):
            f = self.svg("<rect/>"); f.write_text(f.read_text().replace("<svg ", f"<svg {wide} ")); self.assertIn("PNG", R.scan(f, [], app=False)[0].error)

    def test_an_icon_and_a_prop_are_read_as_large_as_a_card_can_show_them(self):
        shot = base64.b64encode(screen(self.w / "s.png", ["Klient", FAKE["email"]]).read_bytes()).decode()
        for name, (inside, box) in {"a picture inside": (f'<image width="390" height="150" href="data:image/png;base64,{shot}"/>', "390 300"), "words": (f'<text x="10" y="40" font-size="20">{FAKE["email"]}</text>', "390 300"),
                                    "white words": (f'<text x="10" y="40" font-size="20" fill="#fff">{FAKE["email"]}</text>', "390 300")}.items():
            with self.subTest(name):
                f = self.svg(inside, box=box); hits, n = R.drawn(f, [], None)  # what Chrome shows, not the letters of the file
                self.assertIn("email", {h.kind for h in hits}); self.assertGreater(n, 0)
                rc, out = run(film(self.w)); self.assertEqual(rc, 1, out); self.assertIn("screen.svg: email", out)

    def test_a_drawing_is_never_read_smaller_than_a_card_can_show_it(self):
        for box, want in (("24 24", 2560), ("2560 1440", 2560), ("1080 1920", 1440)):
            with self.subTest(box):
                subprocess.run(["node", str(ROOT / "gfx/draw_svg.mjs"), str(self.svg("<rect width='9' height='9'/>", box=box)), str(self.w)], check=True)
                self.assertEqual(R.width_of(self.w / "white.png"), want)

    def test_an_app_screen_without_a_readable_word_was_not_checked(self):
        f = self.svg('<rect width="390" height="300" fill="#ccc"/>')
        self.assertEqual(R.scan(f, [])[0].error, R.UNREAD); self.assertEqual(R.scan(f, [], app=False)[0].error, "")  # a drawing may hold no words
        self.assertEqual(run(film(self.w))[0], 1)

    def test_a_drawing_that_cannot_be_drawn_is_not_a_pass(self):
        f = self.svg("<rect"); f.write_text("<svg><rect"); self.assertIn("could not be drawn", R.scan(f, [], app=False)[0].error)

    def test_a_png_or_webp_that_moves_is_refused(self):
        """tesseract sees its first picture only"""
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=200x100:r=5:d=1", "-f", "apng", str(self.w / "moves.png")], check=True)
        self.assertIn("moving picture", R.scan(self.w / "moves.png", [], app=False)[0].error)
        whole = (self.w / "moves.png").read_bytes(); at = whole.index(b"acTL") - 4  # a colour profile of 9 KB may stand before the mark
        (self.w / "moves.png").write_bytes(whole[:at] + b"\x00\x00\x23\x28iCCP" + b"x" * 9000 + b"\x00" * 4 + whole[at:])
        self.assertIn("moving picture", R.scan(self.w / "moves.png", [], app=False)[0].error)
        (self.w / "moves.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x02\x00\x00\x00" + b"\x00" * 6 + b"ICCP" + b"x" * 9000 + b"ANIM")
        self.assertIn("moving picture", R.scan(self.w / "moves.webp", [], app=False)[0].error)


if __name__ == "__main__":
    unittest.main()
