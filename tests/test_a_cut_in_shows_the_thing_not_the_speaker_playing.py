"""Operator, 2026-12-04, of Kevin Durant talking about Istanbul's
commentators and their show, cut in with Durant shooting a jumper: "why
are we showing him playing basketball when he's not talking about
basketball ... these cut-ins are not just for clips of basketball ...
They're to show the fans what we're talking about."

Same day, the judge's most common hold: our line and words printed over
the TV scorebug of the game footage cut in."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from third_capture import cut_in  # noqa: E402


class NotAGameIsThatThingOrNothing(unittest.TestCase):
    def test_parse_keeps_game_false(self):
        got = cut_in.parse([{"who": "Istanbul commentators", "at": 5,
                             "look": "Turkish commentators stream",
                             "game": False}])
        self.assertIs(got[0]["game"], False)

    def test_a_show_never_falls_back_to_a_play(self):
        item = {"who": "Kevin Durant", "look": "Turkish commentator show",
                "at": 6.0, "secs": 4.0, "game": False}
        with mock.patch("funnel.find_footage.find", return_value=None), \
                mock.patch("funnel.find_footage.any_play") as ap, \
                mock.patch("funnel.find_image.find", return_value=None):
            cut_in.ready([item], Path("/tmp"))
        ap.assert_not_called()

    def test_the_brain_is_told_it_is_not_just_games(self):
        import sports_samples as ss
        s = ss.BROLL_SYSTEM
        self.assertIn("WHAT IS BEING TALKED ABOUT", s)
        self.assertIn("NEVER the speaker's own game highlights", s)
        self.assertIn('\\"game\\": bool', s.replace('"game": bool',
                                                     '\\"game\\": bool'))


class NothingOfOursOnTheCutIn(unittest.TestCase):
    CUTS = [{"at": 4.0, "secs": 3.0}, {"at": 12.0, "secs": 2.5}]

    def test_words_inside_a_cut_in_are_dropped(self):
        words = [{"w": "a", "s": 1.0, "e": 1.4},
                 {"w": "b", "s": 4.5, "e": 4.9},
                 {"w": "c", "s": 6.9, "e": 7.3},
                 {"w": "d", "s": 9.0, "e": 9.4},
                 {"w": "e", "s": 13.0, "e": 13.3}]
        self.assertEqual([w["w"] for w in cut_in.clear_of(words, self.CUTS)],
                         ["a", "d"])

    def test_the_line_is_off_while_a_cut_in_plays(self):
        e = cut_in.off_expr(self.CUTS)
        self.assertIn("not(between(t,4.00,7.00))", e)
        self.assertIn("not(between(t,12.00,14.50))", e)
        self.assertEqual(cut_in.off_expr([]), "")

    def test_the_renderer_uses_both(self):
        src = (ROOT / "third_capture" / "clip_edit.py").read_text()
        # (`_spoken`: the words worth captioning, clip_edit.said_words)
        self.assertIn("cut_in.clear_of(_spoken, cuts)", src)
        self.assertIn("cut_in.off_expr(cuts)", src)


if __name__ == "__main__":
    unittest.main()
