"""paper_art.py: the shared look only (primitives + the robot); a thought's drawing belongs to its short (NOTES_LOG 131)."""
import unittest
import xml.dom.minidom

import paper_art as a


class PaperArtTest(unittest.TestCase):
    def test_the_robot_is_one_valid_svg_with_ink_outlines(self):
        out = a.svg("0 0 300 400", a.shadow(150, 380, 100) + a.head(40, 60, eyes="happy", mouth="smile", glasses=True) + a.body(40, 60))
        xml.dom.minidom.parseString(out)
        self.assertIn(f'stroke="{a.INK}" stroke-width="6"', out)
        self.assertEqual(out.count(a.MOTIF), 1)  # one robot = one mark, counted by film_check motif_share
        self.assertTrue(out.startswith('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400"'))

    def test_only_the_look_lives_here_no_drawing_of_a_thought(self):
        public = {n for n in dir(a) if not n.startswith("_")}
        self.assertEqual(public, {"INK", "MOTIF", "S", "S4", "svg", "solid", "shadow", "rrect", "head", "body"})  # a new name = a shelf drawing


if __name__ == "__main__":
    unittest.main()
