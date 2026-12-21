"""A cut may open after the speaker's throat-clearing.

The judge, 2026-12-21 (sports dry run 50724341663), of Bucky Irving: "the
hook is filler ('like I say, man')". The pass that chose the cut had opened
on "I live and breathe football"; the never-open-mid-sentence rule moved it
back onto the warm-up. The rule stays for everything that is not a warm-up
(Brisker opened on "baby in the quarterback").
"""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.append(str(REPO / "scripts"))

import sports_samples as ss  # noqa: E402


def _w(txt, t=0.5, step=0.3):
    out = []
    for k in txt.split():
        out.append({"w": k, "s": round(t, 2), "e": round(t + step * 0.8, 2)})
        t += step
    return out


def _open(words, k):
    lo = words[k]["s"] - 0.05
    return ss.hold_length({"cut": {"start": lo, "end": 20}}, words, 30,
                          min_s=5)["cut"]["start"], lo


class AWarmUpMayBeSkipped(unittest.TestCase):
    def test_like_i_say_man(self):
        w = _w("Like I say, man, I live and breathe football and I love "
               "it. Next sentence here now.")
        got, lo = _open(w, 4)
        self.assertAlmostEqual(got, lo, places=2)

    def test_yeah_i_mean(self):
        w = _w("Yeah, I mean, nobody wanted to guard him that night.")
        got, lo = _open(w, 3)
        self.assertAlmostEqual(got, lo, places=2)


class EverythingElseStillOpensOnItsSentence(unittest.TestCase):
    def test_a_clause_that_says_something(self):
        w = _w("When he hit me, I was shocked and I fell down hard.")
        got, lo = _open(w, 4)
        self.assertLess(got, lo - 0.5)

    def test_the_middle_of_a_sentence(self):
        w = _w("We built this team with baby in the quarterback room.")
        got, lo = _open(w, 5)
        self.assertLess(got, lo - 0.5)

    def test_filler_with_no_comma_after_it(self):
        w = _w("You know I mean what I say about this football team.")
        got, lo = _open(w, 3)
        self.assertLess(got, lo - 0.5)

    def test_a_long_run_of_filler_is_not_a_warm_up(self):
        w = _w("So like you know I mean well look man, we lost the game.")
        got, lo = _open(w, 9)
        self.assertLess(got, lo - 0.5)

    def test_every_filler_word_is_lower_case_letters(self):
        for f in ss.FILLER:
            self.assertRegex(f, r"^[a-z]+$")


if __name__ == "__main__":
    unittest.main()
