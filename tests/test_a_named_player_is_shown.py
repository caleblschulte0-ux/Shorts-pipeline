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
                mock.patch("funnel.find_footage.any_play",
                           return_value=None), \
                mock.patch("funnel.find_image.find",
                           return_value={"path": pic, "url": "u"}):
            got = cut_in.ready([item], work)
        self.assertEqual(len(got), 1)
        self.assertTrue(Path(got[0]["mp4"]).exists())
        self.assertLessEqual(got[0]["secs"], cut_in.STILL_S)

    def test_no_checked_picture_is_no_cut_in(self):
        item = {"who": "Patrick Ewing", "look": "x", "at": 6.0, "secs": 4.0}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_footage.any_play",
                           return_value=None), \
                mock.patch("funnel.find_image.find", return_value=None):
            self.assertEqual(cut_in.ready([item], Path("/tmp")), [])


class AnyPlayOfTheirsIsEnough(unittest.TestCase):
    """Operator, 2026-12-03: "any video of the mentioned players playing
    is all that's needed"."""

    def test_the_exact_play_missing_falls_back_to_any_play(self):
        item = {"who": "David Robinson San Antonio Spurs",
                "look": "David Robinson spin move dunk", "at": 6.0,
                "secs": 4.0}
        hit = {"path": "/tmp/x.mp4", "url": "u", "from_s": 3.0,
               "secs": 3.0}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_footage.any_play",
                           return_value=hit) as ap, \
                mock.patch("third_capture.cut_in.verify",
                           return_value=True), \
                mock.patch("third_capture.shot_plan.fill_crop",
                           return_value=None), \
                mock.patch("funnel.find_image.find") as pic:
            got = cut_in.ready([item], Path("/tmp"))
        self.assertEqual(len(got), 1)
        self.assertEqual(ap.call_args[0][0], item["who"])
        pic.assert_not_called()

    def test_any_play_searches_their_name_and_judges_only_the_game(self):
        from funnel import find_footage as ff
        self.assertEqual(ff.surname("David Robinson San Antonio Spurs"),
                         "Robinson")
        self.assertEqual(ff.surname("Patrick Ewing"), "Ewing")
        with mock.patch.object(ff, "find", return_value=None) as f:
            ff.any_play("Patrick Ewing New York Knicks", work="/tmp")
        args, kw = f.call_args
        # 2026-12-15: this held `args[1] == ff.PLAY_LOOK` ("judges only
        # the game"), and any game passed: soccer under Max Kellerman, a
        # college game for Hart and Brunson. Any play of theirs is still
        # enough, and no particular play is asked for, but the frames
        # must be THEM or their team in their sport
        # (tests/test_a_cut_in_is_them_and_it_is_short.py)
        self.assertEqual(args[1], ff.play_look(
            "Patrick Ewing New York Knicks"))
        self.assertIn("Ewing", args[1])
        self.assertNotIn("dunk", args[1])
        self.assertEqual(kw["titled_with"], ["Ewing"])

    def test_a_reel_not_titled_with_them_is_never_downloaded(self):
        from funnel import find_footage as ff
        reels = [{"url": "a", "title": "Hakeem Olajuwon highlights"},
                 {"url": "b", "title": "Top 10 Knicks dunks"}]
        with mock.patch("funnel.hot_clips.youtube", return_value=reels), \
                mock.patch.object(ff, "_downloads",
                                  return_value=iter(())) as dl:
            ff.find("Patrick Ewing", ff.PLAY_LOOK, titled_with=["Ewing"],
                    work="/tmp")
        self.assertEqual(dl.call_args[0][0], [])

    def test_the_question_asks_for_any_footage_of_a_named_player(self):
        import sports_samples as ss
        self.assertIn("only NAMED", ss.BROLL_SYSTEM)


class AListIsShownWhole(unittest.TestCase):
    def test_five_names_fit(self):
        items = [{"who": n, "at": 3 + 3.5 * i}
                 for i, n in enumerate(["Kareem", "Wilt", "Hakeem",
                                        "Ewing", "Robinson"])]
        with mock.patch("funnel.find_footage.MIN_MOMENT", 1.0,
                        create=True):
            self.assertEqual(len(cut_in.plan(items, dur=40.0)), 5)

    def test_one_cut_in_a_person(self):
        items = [{"who": "Wilt Chamberlain", "at": 5.0},
                 {"who": "Wilt Chamberlain", "at": 12.0},
                 {"who": "Kareem", "at": 18.0}]
        with mock.patch("funnel.find_footage.MIN_MOMENT", 1.0,
                        create=True):
            got = cut_in.plan(items, dur=40.0)
        self.assertEqual([g["who"] for g in got],
                         ["Wilt Chamberlain", "Kareem"])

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
