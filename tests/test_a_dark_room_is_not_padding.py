"""A close-up in a dark room is the picture, not a strip of it (the judge,
2026-12-21, sports dry run 50742415191, of Erik Spoelstra at a podium:
"a band on a blur that cuts Spoelstra's eyes off"; the log: "the post is
padded — using its picture 1280x232 at 0,224")."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from third_capture import shot_plan as sp

need_ffmpeg = unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")


def _ff(out: Path, *args: str) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-pix_fmt",
                    "yuv420p", str(out)], check=True)
    return out


def _presser(tmp: Path) -> Path:
    """1280x720: a lit, detailed face band across the middle that fades,
    with no straight edge, into a dark soft backdrop above and a dark
    soft shirt below."""
    return _ff(
        tmp / "presser.mp4", "-f", "lavfi", "-i",
        "mandelbrot=s=1280x720:r=25", "-t", "3", "-vf",
        "format=gray,geq=lum='"
        "24+6*sin(X/90)+(lum(X,Y)*0.9)"
        "*exp(-pow((Y-340+40*sin(X/200))/95,4))'")


class ADarkRoomIsNotPadding(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.tmp = Path(self._d.name)

    def tearDown(self):
        self._d.cleanup()

    @need_ffmpeg
    def test_a_lit_face_in_a_dark_room_is_left_whole(self):
        self.assertIsNone(sp.picture_area(_presser(self.tmp)))

    @need_ffmpeg
    def test_no_picture_is_a_ribbon(self):
        # even with ruler-straight bars: 1280x200 inside 1280x720
        post = _ff(self.tmp / "r.mp4", "-f", "lavfi", "-i",
                   "mandelbrot=s=1280x200:r=25", "-t", "2", "-vf",
                   "pad=1280:720:0:260:black")
        self.assertIsNone(sp.picture_area(post))

    @need_ffmpeg
    def test_a_broadcast_laid_on_a_blur_of_itself_still_is(self):
        b = _ff(self.tmp / "b.mp4", "-f", "lavfi", "-i",
                "mandelbrot=s=640x360:r=25", "-t", "3")
        post = _ff(self.tmp / "p.mp4", "-i", str(b), "-filter_complex",
                   "[0:v]split[a][c];[a]scale=540:960:force_original_aspect"
                   "_ratio=increase,crop=540:960,gblur=sigma=24[bg];"
                   "[c]scale=540:-2[fg];[bg][fg]overlay=0:(H-h)/2")
        got = sp.picture_area(post)
        self.assertIsNotNone(got)
        self.assertEqual(got[0], 540)

    def test_a_seam_is_a_straight_line_in_every_sample(self):
        rng = np.random.default_rng(1)
        pic = [rng.integers(60, 200, (60, 80)).astype(np.int16)
               for _ in range(4)]
        ruled = []
        soft = []
        fade = np.clip(1 - np.abs(np.arange(120) - 60) / 45, 0, 1)
        for p in pic:
            g = np.full((120, 80), 40, np.int16)
            g[30:90] = p
            ruled.append(g)
            full = rng.integers(60, 200, (120, 80)).astype(np.int16)
            soft.append((20 + full * fade[:, None] ** 3).astype(np.int16))
        self.assertTrue(sp.laid_in(ruled, 30, 90, 0, 80))
        self.assertFalse(sp.laid_in(soft, 30, 90, 0, 80))

    def test_flat_black_bars_need_no_seam(self):
        # a dark picture edge against black bars steps by almost nothing
        g = np.zeros((120, 80), np.int16)
        g[30:90] = 14
        g[40:80] = 120
        self.assertTrue(sp.laid_in([g, g.copy()], 30, 90, 0, 80))

    def test_the_picture_finder_asks(self):
        import inspect
        src = inspect.getsource(sp.picture_area)
        self.assertIn("laid_in(frames, y0, y1, x0, x1)", src)
        self.assertIn("RIBBON", src)


if __name__ == "__main__":
    unittest.main()
