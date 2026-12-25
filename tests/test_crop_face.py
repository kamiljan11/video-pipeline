"""framing.crop_face: the crop centre assemble.py cuts a piece on, and keys its cached piece on (2026-12-19:
a film-wide face change re-used the pieces cut for the old face).
  python3 -m pytest -q tests/test_crop_face.py"""
import unittest
from pathlib import Path

import framing

ROOT = Path(__file__).resolve().parent.parent


class CropFaceTest(unittest.TestCase):
    def test_the_piece_face_wins(self):
        self.assertEqual(framing.crop_face({"face": [0.6, 0.3]}, {"face": [0.5, 0.4]}), (0.6, 0.3))

    def test_the_film_face_when_the_piece_has_none(self):
        self.assertEqual(framing.crop_face({}, {"face": [0.56, 0.4]}), (0.56, 0.4))

    def test_the_default_when_neither_names_one(self):
        self.assertEqual(framing.crop_face({}, {}), framing.FILM_FACE_DEFAULT)

    def test_assemble_crops_and_names_from_the_same_point(self):
        src = (ROOT / "assemble.py").read_text()
        # one default for the crop and the name: assemble takes it from framing
        self.assertIn('edl.get("face", list(framing.FILM_FACE_DEFAULT))', src)
        # the cached piece's name carries the film face when the piece has no own face
        self.assertRegex(src, r'if not s\.get\("face"\) and "face" in edl: dst = .*framing\.crop_face\(s, edl\)')


if __name__ == "__main__":
    unittest.main()
