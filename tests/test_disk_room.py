"""disk_room.py: free space before assemble, old segments off the disk after a good run (2026-11-23 dry7 ENOSPC)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import disk_room


def seg(name: str, t0: float, t1: float) -> str:
    return f"{name}_{t0:.3f}_{t1:.3f}_1.0_0.5-0.5_x_crabc.mkv"


class DiskRoomTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.render = Path(self.tmp.name) / "long"; (self.render / "segs").mkdir(parents=True)
        self.trash = Path(self.tmp.name) / "trash"

    def put(self, names: list[str], size: int = 1000) -> None:
        for n in names: (self.render / "segs" / n).write_bytes(b"x" * size)

    def cut(self, names: list[str]) -> None:
        (self.render / "concat.txt").write_text("".join(f"file '{self.render / 'segs' / n}'\nduration 1\n" for n in names))

    def test_the_estimate_uses_the_bytes_per_second_of_the_last_cut(self):
        a, b = seg("0000", 0, 10), seg("0001", 10, 20)
        self.put([a, b], size=500); self.cut([a, b])  # 1000 B over 20 s = 50 B/s
        bps = disk_room.measured_bps(self.render)
        assert bps is not None
        self.assertAlmostEqual(bps, 50.0)
        edl = {"segments": [{"in": 0, "out": 100}, {"in": 200, "out": 300}]}
        self.assertAlmostEqual(disk_room.estimate(edl, self.render), 200 * 50 * disk_room.OVERHEAD + disk_room.MARGIN)

    def test_no_measured_cut_falls_back_to_the_long_rate(self):
        edl = {"segments": [{"in": 0, "out": 10}]}
        self.assertIsNone(disk_room.measured_bps(self.render))
        self.assertAlmostEqual(disk_room.estimate(edl, self.render), 10 * disk_room.FALLBACK_BPS * disk_room.OVERHEAD + disk_room.MARGIN)

    def test_too_little_free_space_fails_with_both_numbers(self):
        edl = Path(self.tmp.name) / "edl.json"; edl.write_text('{"segments": [{"in": 0, "out": 1000}]}')
        with mock.patch.object(disk_room, "free_bytes", return_value=int(3e9)), mock.patch("sys.stderr") as err:
            self.assertEqual(disk_room.need(str(edl), str(self.render)), 1)
        said = "".join(c.args[0] for c in err.write.call_args_list)
        self.assertIn("FAILED disk_room: 3.0 GB free", said); self.assertIn("needs ~", said)
        with mock.patch.object(disk_room, "free_bytes", return_value=int(100e9)):
            self.assertEqual(disk_room.need(str(edl), str(self.render)), 0)

    def test_prune_keeps_this_cut_and_the_previous_one_and_moves_the_rest(self):
        old, prev, now = seg("0000", 0, 1), seg("0001", 1, 2), seg("0002", 2, 3)
        self.put([old, prev, now]); (self.render / "segs" / "cr_x.cmd").write_text("keep")
        (self.render / disk_room.KEEP_LIST).write_text(f"file '{self.render / 'segs' / prev}'\n")
        self.cut([now])
        with mock.patch.object(disk_room, "same_disk", return_value=False):  # the temp trash shares the temp disk
            self.assertEqual(disk_room.prune(str(self.render), str(self.trash)), 0)
        self.assertEqual(sorted(os.listdir(self.render / "segs")), sorted([prev, now, "cr_x.cmd"]))
        self.assertTrue((self.trash / "long" / old).is_file())
        self.assertIn(old, (self.trash / "long" / "LISTA.txt").read_text())
        self.assertEqual(disk_room.listed(self.render / disk_room.KEEP_LIST), {now})  # the next run keeps this cut too

    def test_an_edl_without_a_cut_is_not_room_enough(self):  # pg-review ops-2
        edl = Path(self.tmp.name) / "edl.json"; edl.write_text('{"segments": []}')
        with mock.patch.object(disk_room, "free_bytes", return_value=int(100e9)):
            self.assertEqual(disk_room.need(str(edl), str(self.render)), 1)

    def test_prune_moves_nothing_to_the_same_disk_or_a_full_one(self):  # pg-review code-1, ops-1
        old, now = seg("0000", 0, 1), seg("0001", 1, 2)
        self.put([old, now]); self.cut([now])
        with mock.patch.object(disk_room, "same_disk", return_value=True):
            self.assertEqual(disk_room.prune(str(self.render), str(self.trash)), 1)
        with mock.patch.object(disk_room, "same_disk", return_value=False), mock.patch.object(disk_room, "free_bytes", return_value=0):
            self.assertEqual(disk_room.prune(str(self.render), str(self.trash)), 1)
        self.assertEqual(len(os.listdir(self.render / "segs")), 2); self.assertFalse(self.trash.exists())

    def test_prune_without_a_cut_list_moves_nothing(self):
        self.put([seg("0000", 0, 1)])
        disk_room.prune(str(self.render), str(self.trash))
        self.assertEqual(len(os.listdir(self.render / "segs")), 1); self.assertFalse(self.trash.exists())


if __name__ == "__main__":
    unittest.main()
