"""A caption says the word that was said, not the one a machine heard.

The judge, 2026-12-16, on four renders of Damian Lillard saying he has no
blood clot: "the payoff caption says 'CLOCK' instead of 'clot'". The
transcript is read against the post's title once a post
(`sports_samples.heard_right`), and code keeps a respelling only where it
is the same sounds in the same words (`respell`).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.append(str(Path(__file__).resolve().parents[1] / "scripts"))
import sports_samples as ss  # noqa: E402


def _words(text):
    return [{"w": " " + w, "s": i * 0.4, "e": i * 0.4 + 0.3}
            for i, w in enumerate(text.split())]


def _text(words):
    return " ".join(w["w"].strip() for w in words)


LILLARD = "So, I do not have a blood clock. The shot clock ran out."
FIX = [{"heard": "blood clock", "right": "blood clot"}]


class AMisheardWordIsRespelled(unittest.TestCase):
    def test_the_phrase_is_respelled_and_only_there(self):
        out, done = ss.respell(_words(LILLARD), FIX)
        self.assertEqual(
            _text(out), "So, I do not have a blood clot. The shot clock "
            "ran out.")
        self.assertEqual(done, [("blood clock", "blood clot")])

    def test_times_spacing_and_the_other_words_are_untouched(self):
        words = _words(LILLARD)
        out, _ = ss.respell(words, FIX)
        self.assertEqual(len(out), len(words))
        for a, b in zip(words, out):
            self.assertEqual((a["s"], a["e"]), (b["s"], b["e"]))
            self.assertTrue(b["w"].startswith(" "))
        self.assertEqual(_text(words), LILLARD, "the input is not changed")

    def test_a_name_is_respelled_every_time_it_is_said(self):
        out, _ = ss.respell(
            _words("Yannis went off. Then Yannis went off again."),
            [{"heard": "Yannis went", "right": "Giannis went"}])
        self.assertEqual(_text(out).count("Giannis"), 2)


class ARespellingIsNotARewrite(unittest.TestCase):
    def _same(self, fixes):
        out, done = ss.respell(_words(LILLARD), fixes)
        self.assertEqual(_text(out), LILLARD, fixes)
        self.assertEqual(done, [])

    def test_a_different_word_is_refused(self):
        self._same([{"heard": "blood clock", "right": "blood injury"}])

    def test_a_dropped_or_added_word_is_refused(self):
        self._same([{"heard": "a blood clock", "right": "blood clot"}])
        self._same([{"heard": "blood clock", "right": "a blood clot"}])

    def test_one_word_alone_is_refused(self):
        # no neighbour to say WHICH "clock": the shot clock would go too
        self._same([{"heard": "clock", "right": "clot"}])

    def test_a_phrase_that_was_never_said_changes_nothing(self):
        self._same([{"heard": "blood clocks", "right": "blood clots"}])

    def test_junk_is_ignored(self):
        self._same(None)
        self._same("blood clot")
        self._same([None, 3, {"heard": "", "right": ""}])

    def test_no_more_than_the_cap(self):
        text = " ".join(f"aa{i} clock" for i in range(10))
        fixes = [{"heard": f"aa{i} clock", "right": f"aa{i} clot"}
                 for i in range(10)]
        _, done = ss.respell(_words(text), fixes)
        self.assertEqual(len(done), ss.HEARD_MAX)


class TheTitleIsReadOnceAPost(unittest.TestCase):
    def test_the_brain_is_asked_once_and_every_cut_gets_the_fix(self):
        c = {"post_title": "Lillard says he does not have a blood clot",
             "who": "Damian Lillard"}
        with mock.patch.object(ss, "_brain",
                               return_value={"fixes": FIX}) as brain:
            a = ss.heard_right(c, _words(LILLARD))
            b = ss.heard_right(c, _words(LILLARD))
        self.assertEqual(brain.call_count, 1)
        self.assertIn("blood clot", brain.call_args[0][0])
        self.assertIn("blood clot.", _text(a))
        self.assertEqual(_text(a), _text(b))

    def test_no_brain_leaves_the_transcript_as_it_was(self):
        for answer in (None, {}, {"fixes": "x"}, []):
            with mock.patch.object(ss, "_brain", return_value=answer):
                out = ss.heard_right({"post_title": "t"}, _words(LILLARD))
            self.assertEqual(_text(out), LILLARD)

    def test_the_cut_is_made_from_the_respelled_words(self):
        import inspect
        src = inspect.getsource(ss.make)
        self.assertIn("heard_right(c, clip_edit.transcribe_words(raw))", src)


if __name__ == "__main__":
    unittest.main()
