"""Black words on a yellow box are captions too.

The judge, 2026-12-21 (sports dry run 50724341663), of a Kevin Durant
repost: "our line covers the source's subtitles through the whole video,
and it is a re-upload of another channel's edit". `clip_edit.own_captions`
kept only near-white pixels and read 0 of 8 frames on it.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from third_capture import clip_edit  # noqa: E402

HAVE = bool(shutil.which("ffmpeg") and shutil.which("tesseract"))
LINES = ["somebody stole my chair", "where did everybody go",
         "this stream is cursed", "nobody believes me today"]


def _words(lines=LINES):
    return [{"w": w, "s": i * 2.0 + j * 0.4, "e": i * 2.0 + j * 0.4 + 0.35}
            for i, ln in enumerate(lines) for j, w in enumerate(ln.split())]


class TheSecondRead(unittest.TestCase):
    """The frame is read again as it is when the white read misses."""

    def _run(self, white: str, plain: str) -> tuple[bool, int]:
        again = []

        def as_is(_img):
            again.append(1)
            return plain

        with mock.patch("shutil.which", return_value="/usr/bin/tesseract"), \
                mock.patch.object(clip_edit.subprocess, "run"), \
                mock.patch.object(clip_edit, "_ocr_text",
                                  return_value=white), \
                mock.patch.object(clip_edit, "_ocr_as_is",
                                  side_effect=as_is):
            got = clip_edit.own_captions(Path("x.mp4"), _words())
        return got, len(again)

    def test_words_only_the_plain_read_sees_count(self):
        got, n = self._run("", "somebodystolemychair wheredideverybodygo "
                               "thisstreamiscursed nobodybelievesmetoday")
        self.assertTrue(got)
        self.assertGreater(n, 0, "the frame was never read a second time")

    def test_a_frame_with_no_such_words_is_still_no(self):
        got, _ = self._run("", "espn pittsburgh pirates starting pitcher")
        self.assertFalse(got)

    def test_a_white_hit_is_not_read_twice(self):
        got, n = self._run("somebodystolemychair wheredideverybodygo "
                           "thisstreamiscursed nobodybelievesmetoday", "")
        self.assertTrue(got)
        self.assertEqual(n, 0)


@unittest.skipUnless(HAVE, "ffmpeg or tesseract unavailable")
class OnRealFrames(unittest.TestCase):
    def _video(self, td: Path, lines, color: str, box: str) -> Path:
        filt = []
        for i, ln in enumerate(lines):
            f = td / f"l{i}.txt"
            f.write_text(ln)
            filt.append(
                f"drawtext=textfile={f}:fontsize=44:fontcolor={color}"
                f":box=1:boxcolor={box}:boxborderw=10"
                f":x=(w-text_w)/2:y=h*0.8"
                f":enable='between(t,{i * 2.0},{i * 2.0 + 2.0})'")
        out = td / "v.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=1280x720:rate=30:d=8", "-vf",
                        ",".join(filt), str(out)], check=True)
        return out

    def test_black_on_yellow_is_seen(self):
        with tempfile.TemporaryDirectory() as td:
            v = self._video(Path(td), LINES, "black", "0xffd400")
            self.assertTrue(clip_edit.own_captions(v, _words()))

    def test_a_name_bar_that_is_not_what_is_said_is_not(self):
        with tempfile.TemporaryDirectory() as td:
            v = self._video(Path(td), ["Pittsburgh Pirates starting pitcher"]
                            * 4, "black", "0xffd400")
            self.assertFalse(clip_edit.own_captions(v, _words()))


if __name__ == "__main__":
    unittest.main()
