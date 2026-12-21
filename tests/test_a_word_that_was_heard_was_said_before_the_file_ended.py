"""A word that was heard was said before the file ended.

2026-12-21, sports dry run 50724341663, Bucky Irving, four renders: the
quote the post is named for ended on "...each and every day." 0.43s after
the file did by the transcript's clock. One cut "ended mid-sentence" and
went back six seconds to "man."; three stayed and never drew "DAY". The
judge, each time: "the cut seems to stop mid-sentence on 'EVERY'", "the
key line does not land before the cut ends".
"""
import inspect
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.append(str(REPO / "scripts"))

from third_capture import clip_edit  # noqa: E402

DUR = 22.17


def _quote():
    txt = ("Like I say, man. I live and breathe football. I love what I do "
           "each and every day. So I always just try to go out there, man. "
           "The moment it stops being fun I walk away from it because I "
           "truly love what I do each and every day.")
    toks = txt.split()
    step = (22.6 - 0.3) / len(toks)
    ws, t = [], 0.3
    for k in toks:
        ws.append({"w": k, "s": round(t, 2), "e": round(t + step * 0.8, 2)})
        t += step
    ws[-1]["e"] = 22.62
    return ws


class WordsAreInsideTheFile(unittest.TestCase):
    def test_no_word_ends_after_the_file(self):
        got = clip_edit.within(_quote(), DUR)
        self.assertLessEqual(max(w["e"] for w in got), DUR)
        self.assertEqual([w["w"] for w in got], [w["w"] for w in _quote()])

    def test_a_moved_word_still_has_time_on_screen_and_keeps_its_order(self):
        ws = [{"w": "every", "s": 22.0, "e": 22.4},
              {"w": "day.", "s": 22.4, "e": 22.6}]
        got = clip_edit.within(ws, DUR)
        for w in got:
            self.assertGreaterEqual(w["e"] - w["s"],
                                    clip_edit.WORD_FLOOR_S - 1e-6)
        self.assertLessEqual(got[0]["e"], got[1]["s"])

    def test_words_already_inside_are_untouched(self):
        ws = [{"w": "hello", "s": 1.0, "e": 1.4}]
        self.assertEqual(clip_edit.within(ws, 10.0), ws)

    def test_an_unknown_length_changes_nothing(self):
        self.assertEqual(clip_edit.within(_quote(), 0.0), _quote())

    def test_every_transcript_goes_through_it(self):
        src = inspect.getsource(clip_edit.transcribe_words)
        self.assertIn("within(_transcribe_words(", src)
        with mock.patch.object(clip_edit, "_transcribe_words",
                               return_value=_quote()), \
                mock.patch.object(clip_edit, "_file_dur", return_value=DUR):
            got = clip_edit.transcribe_words(Path("x.mp4"))
        self.assertLessEqual(got[-1]["e"], DUR)


class TheCutEndsOnTheQuote(unittest.TestCase):
    def test_it_no_longer_goes_back_or_stops_short(self):
        import sports_samples as ss
        edit = {"cut": {"start": 0.3, "end": 22.1}}
        got = ss.land_ending(edit, clip_edit.within(_quote(), DUR), DUR,
                             min_s=15)
        self.assertAlmostEqual(got["cut"]["end"], DUR, places=2)


if __name__ == "__main__":
    unittest.main()
