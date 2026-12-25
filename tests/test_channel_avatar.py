"""The subscribe card shows the picture of the channel, not a frame of the film (channel_avatar.py)."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import channel_avatar as A
import crosspost


class ChannelAvatar(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name)
        p = mock.patch.object(A, "STATE", self.d / "state" / "channel.jpg"); p.start(); self.addCleanup(p.stop)
        self.film = self.d / "work"; self.film.mkdir()

    def known(self, data: bytes = b"channel"):
        A.STATE.parent.mkdir(exist_ok=True); A.STATE.write_bytes(data)

    def test_another_picture_is_named_and_the_copied_one_passes(self):
        self.known(); own = self.film / "face.jpg"; own.write_bytes(b"a frame of the film")
        self.assertIn("is not the picture of the channel", str(A.check(own)))
        self.assertIsNone(A.check(A.copy(self.film)))
        self.assertIn("is missing", str(A.check(self.film / "gone.jpg")))

    def test_a_machine_that_does_not_know_the_picture_says_so_and_lets_the_card_pass(self):
        own = self.film / "face.jpg"; own.write_bytes(b"x"); err = io.StringIO()
        with contextlib.redirect_stderr(err): self.assertIsNone(A.check(own))
        self.assertIn("was not compared", err.getvalue())
        with self.assertRaises(SystemExit) as e: A.copy(self.film)
        self.assertIn("channel_avatar.py fetch", str(e.exception))

    def test_fetch_takes_the_picture_of_the_one_channel_the_token_belongs_to(self):
        def answer(items):
            return mock.patch.object(crosspost, "_get", return_value={"items": items})
        item = {"snippet": {"thumbnails": {"default": {"url": "https://yt.example/a=s88-c"}, "high": {"url": "https://yt.example/a=s240-c"}}}}
        with mock.patch.object(crosspost, "_access", return_value="t"):
            with answer([item]), mock.patch.object(A.urllib.request, "urlopen", return_value=contextlib.closing(io.BytesIO(b"new"))) as op:
                self.assertEqual(A.fetch().read_bytes(), b"new")
                self.assertTrue(op.call_args.args[0].startswith("https://yt.example/a=s800-"))
            for items in ([], [item, item]):
                with answer(items), self.assertRaises(SystemExit): A.fetch()
            with answer([item]), mock.patch.object(A.urllib.request, "urlopen", side_effect=OSError("no network")), self.assertRaises(OSError): A.fetch()
        self.assertEqual(A.STATE.read_bytes(), b"new")  # a failed download leaves the known picture alone

    def test_the_command_line(self):
        self.known(b"x"); f = self.film / "f.jpg"; f.write_bytes(b"y")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual([A.main(["check", str(f)]), A.main(["copy", str(self.film)]), A.main(["check", str(self.film / A.NAME)]), A.main([])], [1, 0, 0, 2])


if __name__ == "__main__":
    unittest.main()
