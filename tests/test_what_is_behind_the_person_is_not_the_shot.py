"""A logo behind a close-up and a ticker under a talk show are not the shot.

The judge, 2026-12-21 (sports dry run 50724341663), four times of Bucky
Irving in a close-up between two team logos: "the footage fills only about
40% of the frame in a thin band over a dark blur". And of Paul Skenes on a
talk show with a name bar and a ticker under him: "a small letterboxed
strip". 49 of the week's 125 Baller Bro verdicts named a band on a blur.
"""
import ast
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from third_capture import shot_plan as sp  # noqa: E402

SW, SH = 1280, 720


def _an(faces, n=40):
    """faces: [(cx, cy, h)] seen in every one of n samples."""
    ts = [round(i / 6, 3) for i in range(n)]
    dets = [(t, cx + (i % 3) - 1, cy, h, "front")
            for i, t in enumerate(ts) for (cx, cy, h) in faces]
    return {"sw": SW, "sh": SH, "dur": n / 6, "ts": ts, "dets": dets,
            "subjects": [], "cuts": []}


class ALogoBehindACloseUp(unittest.TestCase):
    CLOSE = (640, 300, 360)          # his face, half the frame tall
    LOGOS = [(130, 260, 80), (1060, 255, 110)]   # one on the crop's edge

    def test_the_logos_are_not_faces_to_keep(self):
        got = sp.face_extents(_an([self.CLOSE] + self.LOGOS))
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0][0] < 640 < got[0][1])

    def test_the_tall_crop_on_him_stays_tall(self):
        an = _an([self.CLOSE] + self.LOGOS)
        crop = sp.crop_from_cols(SW, SH, 4, 7)
        kept = sp.keep_faces(an, crop)
        self.assertLessEqual(kept[0], SH * 3 / 4 + 2,
                             "widened to keep a logo whole")

    def test_two_people_talking_are_both_kept(self):
        got = sp.face_extents(_an([(400, 300, 200), (900, 310, 150)]))
        self.assertEqual(len(got), 2)

    def test_a_face_alone_is_kept_whatever_its_size(self):
        self.assertEqual(len(sp.face_extents(_an([(640, 300, 90)]))), 1)

    def test_the_share_is_a_named_constant_under_one(self):
        self.assertTrue(0 < sp.BACKGROUND_SHARE < 1)


class ATickerIsNotASubtitle(unittest.TestCase):
    def _build(self, captioned):
        an = _an([])
        with mock.patch.object(sp, "burned_subtitles", return_value=True), \
                mock.patch.object(sp, "_probe_wh_dur",
                                  return_value=(SW, SH, an["dur"])), \
                mock.patch.object(sp, "live_subjects", side_effect=lambda a: a), \
                mock.patch.object(sp, "framed", return_value=None), \
                mock.patch.object(sp, "cameras", return_value=None), \
                mock.patch.object(sp, "wide_window", return_value=None), \
                mock.patch.object(sp, "action_window", return_value=None):
            return sp.build(Path("x.mp4"), Path("/tmp/none"), an=an,
                            broadcast=True, captioned=captioned)[1]

    def test_unread_words_are_still_subtitles(self):
        s = self._build(None)
        self.assertIn("subtitles", s["reason"])
        self.assertNotIn("graphics_not_subtitles", s)

    def test_words_read_as_captions_are_subtitles(self):
        self.assertIn("subtitles", self._build(True)["reason"])

    def test_words_that_are_not_what_is_said_do_not_stop_the_framing(self):
        s = self._build(False)
        self.assertTrue(s.get("graphics_not_subtitles"))
        self.assertNotIn("subtitles", s["reason"])


class TheEditorSaysWhatItRead(unittest.TestCase):
    """clip_edit reads the screen against the transcript ONCE and tells the
    framer; it never says False for a cut nobody was heard speaking in."""

    def setUp(self):
        self.tree = ast.parse((REPO / "third_capture" / "clip_edit.py")
                              .read_text())

    def test_build_is_told(self):
        calls = [n for n in ast.walk(self.tree) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "build"
                 and any(k.arg == "captioned" for k in n.keywords)]
        self.assertEqual(len(calls), 1)
        name = next(k.value for k in calls[0].keywords
                    if k.arg == "captioned").id
        src = ast.unparse(next(
            n.value for n in ast.walk(self.tree)
            if isinstance(n, ast.Assign)
            and getattr(n.targets[0], "id", "") == name))
        for need in ("broadcast", "said_words", "_read_subs", "None"):
            self.assertIn(need, src)


if __name__ == "__main__":
    unittest.main()
