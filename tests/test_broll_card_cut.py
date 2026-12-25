"""broll.card_clash: a clip may end on a card's first frame (one cut, Kamil 2026-12-24 "glowa moja pusta"), but not
run under the card or leave a sliver of face before it (the 7 frames of face that cut showed)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import broll

CARD = [{"at": 26.623, "dur": 5.0}]


class CardCut(unittest.TestCase):
    def test_a_clip_ending_on_the_cards_first_frame_is_one_cut(self):
        self.assertEqual(broll.card_clash(22.223, 26.623, CARD), "")

    def test_a_clip_running_under_the_card_is_refused(self):
        self.assertEqual(broll.card_clash(22.223, 26.8, CARD), "pod grafiką")

    def test_seven_frames_of_face_between_clip_and_card_are_refused(self):
        self.assertEqual(broll.card_clash(22.0, 26.623 - 7 / 30, CARD), "szczelina przed kartą")

    def test_a_clear_gap_and_a_clip_after_the_card_pass(self):
        self.assertEqual(broll.card_clash(18.0, 26.623 - 0.5, CARD), "")
        self.assertEqual(broll.card_clash(31.7, 34.0, CARD), "pod grafiką")  # within 0.3 s after the card: as before
        self.assertEqual(broll.card_clash(32.0, 34.0, CARD), "")


if __name__ == "__main__":
    unittest.main()
