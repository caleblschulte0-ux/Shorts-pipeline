"""A repair takes our word captions off only when ONE note says they sit
on the footage's own text (sports dry run 50742415191, 2026-12-21, Bucky
Irving: "our line runs over the TV scorebug" beside "with no captions the
payoff only lands with sound on" turned the captions off, and the next two
verdicts asked for them back: 79, then 66)."""
from __future__ import annotations

import unittest

from scripts import run_sports as rs


class ANoteThatCaptionsAreMissingIsNotAClash(unittest.TestCase):
    def test_the_bucky_irving_verdict_keeps_the_words(self):
        self.assertFalse(rs.words_collide({
            "one_line": "A clean, correctly framed Bucky Irving presser, "
                        "but our line runs over the TV scorebug in the game "
                        "cut-in and the quit/fun payoff is never shown",
            "problems": ["With no captions the payoff line only lands for "
                         "viewers with sound on."]}))

    def test_asking_for_captions_is_not_a_clash(self):
        for note in ("Add burned-in word captions for the key quote.",
                     "It needs captions; the scorebug is fine.",
                     "A talking head on a blur band without captions, "
                     "stacked over a scorebug."):
            self.assertFalse(rs.words_collide({"problems": [note]}), note)

    def test_two_notes_about_two_things_are_not_one_clash(self):
        self.assertFalse(rs.words_collide({"problems": [
            "Our line covers the scorebug.",
            "The captions are small."]}))

    def test_a_real_clash_still_turns_them_off(self):
        for v in ({"one_line": "Real Kerr presser, but our captions collide "
                               "with the clip's own burned-in captions"},
                  {"problems": ["our word captions sit on top of the "
                                "broadcast scorebug"]},
                  {"problems": ["Word captions overlap the source's "
                                "subtitles in the lower third"]},
                  {"auto_fails": ["two sets of subtitles stacked"]}):
            self.assertTrue(rs.words_collide(v), v)


if __name__ == "__main__":
    unittest.main()
