"""ONE PLAY IS THAT PLAY OR NOTHING.

The judge, 2026-12-16, of four renders of D.J. Moore explaining why he
stayed down short of the end zone: "the cut never shows the play he is
explaining", "an unrelated Bears/Browns clip", "a watermarked college
stock photo", "years-old Panthers footage from an unrelated game". The
finder had not found the play, and any other play of his stood in.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from funnel import find_footage  # noqa: E402
from third_capture import cut_in  # noqa: E402


class OnePlay(unittest.TestCase):
    def test_parse_keeps_one(self):
        got = cut_in.parse([{"who": "D.J. Moore", "at": 5, "one": True,
                             "look": "D.J. Moore stays down goal line"}])
        self.assertIs(got[0].get("one"), True)

    def test_one_is_only_for_a_play(self):
        got = cut_in.parse([
            {"who": "a show", "at": 5, "one": True, "game": False},
            {"who": "Patrick Ewing", "at": 9, "one": "yes"},
            {"who": "David Robinson", "at": 14}])
        self.assertTrue(all("one" not in g for g in got))

    def test_another_play_never_stands_in(self):
        item = {"who": "D.J. Moore", "look": "D.J. Moore stays down",
                "at": 6.0, "secs": 4.0, "one": True}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_footage.any_play") as ap, \
                mock.patch("funnel.find_image.find") as pic:
            got = cut_in.ready([item], Path("/tmp"))
        self.assertEqual(got, [])
        ap.assert_not_called()
        pic.assert_not_called()

    def test_a_player_only_named_still_gets_any_play(self):
        item = {"who": "Patrick Ewing", "look": "Patrick Ewing Knicks",
                "at": 6.0, "secs": 4.0}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_footage.any_play",
                           return_value=None) as ap, \
                mock.patch("funnel.find_image.find", return_value=None):
            cut_in.ready([item], Path("/tmp"))
        ap.assert_called_once()

    def test_the_author_is_asked(self):
        import sports_samples as ss
        self.assertIn('"one": bool', ss.BROLL_SYSTEM)


class TheStandInIsThemNow(unittest.TestCase):
    def test_loose_footage_is_their_team_today(self):
        self.assertIn("no longer play for",
                      find_footage.play_look("D.J. Moore", "Chicago Bears"))

    def test_a_picture_has_no_watermark(self):
        self.assertIn("watermark", cut_in.TODAY)


if __name__ == "__main__":
    unittest.main()
