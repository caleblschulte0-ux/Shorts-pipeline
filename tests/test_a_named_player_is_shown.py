"""Operator, 2026-12-03, of Shaq naming five centers better than him: "we
do one really good cut in but he starts talking about other players and
we just don't show anything". Footage for Ewing, Robinson and Shaq never
checked, the repair re-asked from nothing and lost the Wilt cut-in it had,
and a list of five was capped at three."""
from __future__ import annotations

import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from third_capture import cut_in  # noqa: E402


class NoFootageMeansTheirPicture(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")
    def test_a_named_player_with_no_footage_gets_a_picture(self):
        import tempfile
        work = Path(tempfile.mkdtemp())
        pic = work / "ewing.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc=s=400x500", "-frames:v", "1", str(pic)],
                       check=True)
        item = {"who": "Patrick Ewing", "look": "Patrick Ewing dunk",
                "at": 6.0, "secs": 4.0}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_image.find",
                           return_value={"path": pic, "url": "u"}):
            got = cut_in.ready([item], work)
        self.assertEqual(len(got), 1)
        self.assertTrue(Path(got[0]["mp4"]).exists())
        self.assertLessEqual(got[0]["secs"], cut_in.STILL_S)

    def test_no_checked_picture_is_no_cut_in(self):
        item = {"who": "Patrick Ewing", "look": "x", "at": 6.0, "secs": 4.0}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_image.find", return_value=None):
            self.assertEqual(cut_in.ready([item], Path("/tmp")), [])


class AListIsShownWhole(unittest.TestCase):
    def test_five_names_fit(self):
        items = [{"who": n, "at": 3 + 3.5 * i}
                 for i, n in enumerate(["Kareem", "Wilt", "Hakeem",
                                        "Ewing", "Robinson"])]
        with mock.patch("funnel.find_footage.MIN_MOMENT", 1.0,
                        create=True):
            self.assertEqual(len(cut_in.plan(items, dur=40.0)), 5)

    def test_the_question_asks_for_every_name(self):
        import sports_samples as ss
        self.assertIn("LIST of people", ss.BROLL_SYSTEM)


class ARepairKeepsWhatWorked(unittest.TestCase):
    def test_worked_reads_the_ledger(self):
        import sports_samples as ss
        made = {"meta": {"edit": {"broll": [
            {"who": "Wilt Chamberlain", "look": "Wilt", "at": 50.0},
            {"who": "Shaquille O'Neal", "look": "Shaq", "at": 60.0}],
            "show": [{"thing": "Wilt's 100-point game", "at": 55.0}]}},
            "ledger": {"cut_in": ["Wilt Chamberlain@1.89"],
                       "shown": ["Wilt's 100-point game@8.35"]}}
        got = ss.worked(made)
        self.assertEqual([r["who"] for r in got["broll"]],
                         ["Wilt Chamberlain"])
        self.assertEqual(len(got["show"]), 1)

    def test_the_repair_starts_from_them(self):
        import sports_samples as ss
        edit = {"cut": {"start": 40.0, "end": 80.0},
                "broll": [{"who": "Patrick Ewing", "look": "e", "at": 47.0}]}
        carry = {"broll": [{"who": "Wilt Chamberlain", "look": "w",
                            "at": 52.0},
                           {"who": "Patrick Ewing", "look": "e2",
                            "at": 47.0}]}
        ss.broll({"who": "Shaq", "post_title": "t"}, [], 90.0, edit,
                 carry=carry)
        self.assertEqual([r["who"] for r in edit["broll"]],
                         ["Patrick Ewing", "Wilt Chamberlain"])

    def test_the_repair_loop_passes_them(self):
        src = (ROOT / "scripts" / "run_sports.py").read_text()
        self.assertIn("carry=ss.worked(made)", src)


if __name__ == "__main__":
    unittest.main()
