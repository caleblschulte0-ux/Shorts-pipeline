"""A public title is cut at a WORD, never mid-word, and nothing hangs off it.

2026-12-05: `third_capture.author._postprocess` returned `title[:95]`, and
Baller Bro posted "Devin Booker Explains Why The Jalen Green Trade Happened
After Sit Downs With Just The Four Of " — 95 characters, a sentence that
stops mid-thought, a trailing space. The posted log (append-only) now holds
exactly that, the near-duplicate corpus strips what it reads, and the
authoring-takeover brief test compared the two raw — the auto-merge gate
went red for every PR. The story author in the same file already clamped at
a word boundary; `clamp_title` is that rule once, for both callers."""
import ast
import inspect
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from third_capture import author  # noqa: E402

LIVE = ("Devin Booker Explains Why The Jalen Green Trade Happened After "
        "Sit Downs With Just The Four Of Them In The Room")


class TheCutLandsOnAWord(unittest.TestCase):
    def test_a_long_title_ends_on_a_whole_word_under_the_cap(self):
        got = author.clamp_title(LIVE)
        self.assertLessEqual(len(got), author.TITLE_MAX)
        self.assertEqual(got, got.strip())
        # the live cut ended "...The Four Of": on a word, but mid-thought
        self.assertFalse(got.endswith(" Of"), got)
        # every word of the result is a whole word of the source
        self.assertTrue(LIVE.startswith(got), got)
        self.assertEqual(LIVE[len(got)], " ", "cut fell inside a word")

    def test_a_short_title_is_untouched_but_tidied(self):
        self.assertEqual(author.clamp_title("  JJ Redick  Says One Win "),
                         "JJ Redick Says One Win")
        self.assertEqual(author.clamp_title(None), "")

    def test_nothing_hangs_off_the_end(self):
        t = ("A" * 40) + " and, " + ("B" * 60)
        got = author.clamp_title(t)
        # the comma goes, and so does the joining word left dangling
        self.assertEqual(got, "A" * 40)
        t = ("A" * 40) + " then, " + ("B" * 60)
        self.assertEqual(author.clamp_title(t), "A" * 40 + " then")

    def test_one_unbroken_word_is_still_cut_to_the_cap(self):
        got = author.clamp_title("X" * 200)
        self.assertEqual(len(got), author.TITLE_MAX)


class BothAuthorsUseIt(unittest.TestCase):
    SRC = (ROOT / "third_capture" / "author.py").read_text()

    def test_no_raw_slice_caps_a_title_any_more(self):
        """A slice `title[:95]` is the defect — it is not a word boundary.
        Asserted on CODE (the AST), never on prose: the docstring that
        explains the defect is allowed to name it."""
        slices = [n for n in ast.walk(ast.parse(self.SRC))
                  if isinstance(n, ast.Subscript)
                  and getattr(n.value, "id", "") == "title"
                  and isinstance(n.slice, ast.Slice)
                  and isinstance(n.slice.upper, ast.Constant)
                  and n.slice.upper.value == author.TITLE_MAX]
        self.assertEqual(slices, [],
                         "a title is clamped with clamp_title(), not sliced")

    def test_postprocess_returns_a_clamped_title(self):
        src = inspect.getsource(author._postprocess)
        self.assertIn('"title": clamp_title(title)', src)

    def test_the_story_author_uses_the_same_rule(self):
        tree = ast.parse(self.SRC)
        calls = [n for n in ast.walk(tree)
                 if isinstance(n, ast.Call)
                 and getattr(n.func, "id", "") == "clamp_title"]
        self.assertGreaterEqual(len(calls), 2,
                                "both the clip author and the story author "
                                "clamp through the one helper")


class TheLiveDefectIsOnRecord(unittest.TestCase):
    def test_the_posted_log_entry_that_taught_this(self):
        """The ledger is append-only, so the mid-word title stays; what
        changes is that nothing after it is cut that way."""
        posted = json.loads((ROOT / "state" / "posted_log.json").read_text())
        hit = [e for e in posted.get("posted", [])
               if str(e.get("title", "")).startswith("Devin Booker Explains")]
        if not hit:
            self.skipTest("the 12-05 entry is not in this checkout's log")
        self.assertTrue(hit[-1]["title"].endswith(" "),
                        "the record of the defect, kept as posted")
        self.assertNotEqual(author.clamp_title(hit[-1]["title"]),
                            hit[-1]["title"])


if __name__ == "__main__":
    unittest.main()
