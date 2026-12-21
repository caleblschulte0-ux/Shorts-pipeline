"""One person talking is the tall window on their head, never a wider
window between two blurred bands (the judge, sports dry run 50742415191,
2026-12-21: D.J. Moore "sits between blurred bands" 62-66, Bucky Irving
"runs as a letterboxed band on a blur" 79; 49 of that week's 125 Baller
Bro verdicts named a band on a blur)."""
from __future__ import annotations

import inspect
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shared import shot_relevance as sr
from third_capture import shot_plan as sp

SW, SH = 1280, 720


def _an(dets):
    ts = sorted({d[0] for d in dets}) or [0.0]
    return {"sw": SW, "sh": SH, "dur": 16.0, "ts": ts, "dets": dets,
            "subjects": []}


def _leaning_head():
    # a close-up head 300px tall that leans across 200px of the frame:
    # every place it went is wider than a 404px window
    return [(i * 0.5, 540 + (i % 9) * 25, 330, 300, "f") for i in range(32)]


def _framed(answer, dets=()):
    an = _an(list(dets))
    with tempfile.TemporaryDirectory() as td, \
            mock.patch.object(sr, "enabled", return_value=True), \
            mock.patch.object(sp, "shots_of", return_value=[(0.0, 16.0)]), \
            mock.patch.object(sp, "_column_frame",
                              side_effect=lambda v, t, w, h, p: p), \
            mock.patch.object(sr, "frame_shots", return_value={0: answer}):
        return an, sp.framed(an, Path("x.mp4"), Path(td), "t")


class OnePersonTalkingFillsThePhone(unittest.TestCase):
    def test_the_framer_is_asked_and_its_answer_is_kept(self):
        self.assertIn("one=true", sr._FRAME)
        self.assertIn("HEAD", sr._FRAME)
        got = sr.framing({"shots": [
            {"index": 0, "first": 4, "last": 7, "whole": False,
             "one": True, "why": "Moore in a hood"},
            {"index": 1, "first": 2, "last": 6, "whole": False,
             "one": False, "why": "two players"}]}, [0, 1])
        self.assertTrue(got[0].get("one"))
        self.assertNotIn("one", got[1])

    def test_a_hood_four_columns_wide_is_still_a_tall_window(self):
        # D.J. Moore: columns 4-7 are 512px, the old answer was 540x720
        self.assertEqual(sp.crop_from_cols(SW, SH, 4, 7)[0], 540)
        _an_, cams = _framed({"cols": (4, 7), "one": True, "why": "Moore"})
        w, h, x, _y = cams[0]["crop"]
        self.assertEqual((w, h), (404, 720))
        self.assertAlmostEqual(x + w / 2, 768, delta=2)
        self.assertTrue(cams[0]["one"])
        self.assertIn("one person talking", cams[0]["why"])

    def test_a_framer_that_says_whole_of_one_person_is_overruled(self):
        _a, cams = _framed({"whole": True, "cols": (3, 6), "one": True,
                            "why": "Spoelstra at a podium"})
        self.assertEqual(cams[0]["crop"][:2], (404, 720))

    def test_two_people_are_framed_as_before(self):
        _a, cams = _framed({"cols": (4, 7), "why": "two players"})
        self.assertEqual(cams[0]["crop"][0], 540)
        self.assertFalse(cams[0]["one"])

    def test_a_head_as_wide_as_the_frame_is_not_a_head(self):
        _a, cams = _framed({"cols": (1, 8), "one": True, "why": "?"})
        self.assertFalse(cams[0]["one"])

    def test_a_leaning_head_no_longer_widens_the_window(self):
        an = _an(_leaning_head())
        tall = sp.tall_on(SW, SH, 4, 6)
        old = sp.keep_faces(an, tall, 0.0, 16.0)
        self.assertGreater(old[0], 500)              # Bucky's 662-wide band
        cams = sp.whole_faces(an, [{"t0": 0.0, "t1": 16.0, "crop": tall,
                                    "one": True, "why": ""}], (1, 1))
        self.assertEqual(cams[0]["crop"][:2], (404, 720))
        wide = sp.whole_faces(an, [{"t0": 0.0, "t1": 16.0, "crop": tall,
                                    "why": ""}], (1, 1))
        self.assertGreater(wide[0]["crop"][0], 500)  # not one: as before

    def test_a_tall_window_is_still_moved_onto_the_head(self):
        an = _an([(i * 0.5, 900, 330, 200, "f") for i in range(32)])
        cams = sp.whole_faces(an, [{"t0": 0.0, "t1": 16.0, "one": True,
                                    "crop": (404, 720, 566, 0), "why": ""}],
                              (1, 1))
        w, _h, x, _y = cams[0]["crop"]
        self.assertEqual(w, 404)
        self.assertLessEqual(x, 780)
        self.assertGreaterEqual(x + w, 1020)

    def test_the_run_passes_it_on(self):
        self.assertIn('widen=not c.get("one")',
                      inspect.getsource(sp.whole_faces))


if __name__ == "__main__":
    unittest.main()
