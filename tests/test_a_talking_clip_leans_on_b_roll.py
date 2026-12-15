"""Operator, 2026-12-08: "we need to be more prone to showing clips, even
if it's more B-roll than what they're actually talking about. Just
something to like make it so we're not just watching their face move and
talk ... I didn't say this has to be forced." """
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

import sports_samples as ss  # noqa: E402
from third_capture import cut_in  # noqa: E402

WORDS = [{"w": f"word{i}", "s": i * 0.5, "e": i * 0.5 + 0.4}
         for i in range(80)]            # 40 seconds of talk


class GapsGetBRoll(unittest.TestCase):
    def test_a_long_stretch_with_nothing_gets_filler(self):
        got = ss.fill({"who": "Kevin Durant"}, WORDS, [], 0.0, 40.0)
        fill = [g for g in got if g.get("filler")]
        self.assertGreaterEqual(len(fill), 3)
        self.assertTrue(all(g["who"] == "Kevin Durant" for g in fill))

    def test_filler_stays_clear_of_a_real_cut_in(self):
        real = [{"who": "Shaq", "look": "x", "at": 12.0}]
        got = ss.fill({"who": "Kevin Durant"}, WORDS, real, 0.0, 40.0)
        for g in got:
            if g.get("filler"):
                self.assertGreaterEqual(abs(g["at"] - 12.0), 3.0)

    def test_filler_survives_planning(self):
        got = ss.fill({"who": "Kevin Durant"}, WORDS, [], 0.0, 40.0)
        planned = cut_in.plan(got, 40.0)
        self.assertGreaterEqual(len(planned), 3)

    def test_filler_with_nothing_found_is_not_a_picture(self):
        item = {"who": "Kevin Durant", "look": "x", "at": 6.0, "secs": 4.0,
                "filler": True}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_footage.any_play",
                           return_value=None), \
                mock.patch("third_capture.cut_in.still") as st:
            self.assertEqual(cut_in.ready([item], Path("/tmp")), [])
        st.assert_not_called()


class AThingNotFoundFallsBackToWhoItIsAbout(unittest.TestCase):
    def test_picture_first_then_b_roll(self):
        item = {"who": "Istanbul commentators", "look": "x", "at": 6.0,
                "secs": 4.0, "game": False, "about": "Kevin Durant"}
        hit = {"path": "/tmp/x.mp4", "url": "u", "from_s": 1.0, "secs": 3}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_footage.any_play",
                           return_value=hit) as ap, \
                mock.patch("third_capture.cut_in.verify",
                           return_value=True), \
                mock.patch("third_capture.cut_in.still",
                           return_value=None), \
                mock.patch("third_capture.shot_plan.fill_crop",
                           return_value=None):
            got = cut_in.ready([item], Path("/tmp"))
        self.assertEqual(len(got), 1)
        self.assertEqual(ap.call_args[0][0], "Kevin Durant")

    def test_the_renderer_cuts_in_the_fill(self):
        src = (ROOT / "third_capture" / "clip_edit.py").read_text()
        self.assertIn('direct.get("fill")', src)

    def test_the_brain_is_asked_for_more(self):
        self.assertIn("8-10 seconds", ss.BROLL_SYSTEM)


if __name__ == "__main__":
    unittest.main()
