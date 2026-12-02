"""Baller Bro may not post the same story twice from two Reddit posts.

2026-12-02: "Luka Doncic Throws An Item At A Fan And Her Husband Fires
Back" went out on 11-28 and "Luka Doncic Gets Shoved By A Fan After Spurs
vs. Lakers, See What Led To It" on 12-01, from a second post about the
same altercation; Josh Hokit went out three times in four days. The only
dedupe was the permalink. `scripts/run_sports.py` now asks the shared
guard (`shared/near_duplicate`) before a post is cut: the same story in
the window is refused, and so is the same person inside the registry's
`repeat.same_person_days` unless a brain ANSWERS that it is clearly a
different story.
"""
from __future__ import annotations

import ast
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from scripts import run_sports as rs  # noqa: E402
from shared import channel_registry as reg  # noqa: E402
from shared import near_duplicate as nd  # noqa: E402

LUKA_1 = {"title": "Luka Doncic Throws An Item At A Fan And Her Husband "
                   "Fires Back",
          "topic": "https://www.reddit.com/r/nba/comments/1y7e0k2/"
                   "highlight_luka_dončić_throws_item_at_fan_and_her",
          "channel": "trending", "at": "2026-11-28T12:42:12Z",
          "url": "https://youtube.com/shorts/RtqSYBjiXKI"}
# the second post, as the run saw it before the cut
LUKA_2 = {"post_title": "The full altercation between Luka Dončić and fans",
          "who": "Luka Dončić", "sub": "nba",
          "permalink": "/r/nba/comments/1y7ecay/"
                       "the_full_altercation_between_luka_doncic_and_fans"}
LUKA_2_TITLE = ("Luka Doncic Gets Shoved By A Fan After Spurs vs. Lakers, "
                "See What Led To It")
THEN = datetime(2026, 12, 1, 0, 40, tzinfo=timezone.utc)


def _utc(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=timezone.utc)


class NoBrain(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {"SUBJECT_BRAIN": "off"})
        p.start()
        self.addCleanup(p.stop)

    def test_the_luka_pair_is_refused_before_the_cut(self):
        why = rs.repeats(LUKA_2, [LUKA_1], now=THEN)
        self.assertTrue(why, "the 12-01 Luka post was let through")
        self.assertIn(LUKA_1["title"], why, "the refusal names the video")
        self.assertIn("same person", why)

    def test_the_luka_pair_is_refused_under_our_own_title(self):
        why = rs.repeats(LUKA_2, [LUKA_1], title=LUKA_2_TITLE, now=THEN)
        self.assertIn(LUKA_1["title"], why)

    def test_the_same_person_after_the_window_is_fine(self):
        later = datetime(2026, 12, 5, tzinfo=timezone.utc)
        self.assertEqual(rs.repeats(LUKA_2, [LUKA_1], now=later), "")

    def test_a_reworded_title_is_a_repeat_whenever_it_was(self):
        old = dict(LUKA_1, at="2026-10-01T00:00:00Z")
        c = {"post_title": "Luka Doncic throws an item at a fan and her "
                           "husband fires back", "who": ""}
        why = rs.repeats(c, [old], now=THEN)
        self.assertIn("same story", why)
        self.assertIn(old["title"], why)

    def test_josh_hokit_three_times_in_four_days(self):
        """Replayed on the real posted log: the 11-29 and 11-30 Hokit posts
        would each have been refused, the 11-26 one (12 days after the
        last) allowed."""
        log = json.loads((ROOT / "state" / "posted_log.json").read_text())
        posts = [e for e in log["posted"]
                 if e.get("format") == "sports_moment"]
        hokit = [e for e in posts if "Hokit" in e["title"]
                 and e["posted_at"] >= "2026-11-26"]
        self.assertEqual(len(hokit), 3)
        verdicts = []
        for e in hokit:
            now = _utc(e["posted_at"])
            with tempfile.TemporaryDirectory() as d:
                st = Path(d) / "state"
                st.mkdir()
                before = [p for p in posts if p["posted_at"] < e["posted_at"]]
                (st / "posted_log.json").write_text(
                    json.dumps({"posted": before, "uploads": []}))
                corpus = nd.posted_corpus(120, channels=("trending",),
                                          root=Path(d), now=now, claims=True)
            verdicts.append(rs.repeats(
                {"post_title": e["title"], "who": "Josh Hokit"}, corpus,
                now=now))
        self.assertEqual(verdicts[0], "")
        self.assertIn("same person", verdicts[1])
        self.assertIn("same person", verdicts[2])


class WithABrain(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {"SUBJECT_BRAIN": "on"})
        p.start()
        self.addCleanup(p.stop)

    def _brain(self, answer):
        return mock.patch("shared.script_generator._call_llm",
                          return_value=answer)

    def test_a_brain_can_clear_a_clearly_different_story(self):
        c = {"post_title": "Malika Andrews says Luka Doncic invited her "
                           "to his home", "who": "Luka Doncic"}
        with self._brain("NONE"):
            self.assertEqual(rs.repeats(c, [LUKA_1], now=THEN), "")

    def test_a_brain_that_sees_the_same_story_keeps_it_out(self):
        with self._brain(LUKA_1["title"]):
            why = rs.repeats(LUKA_2, [LUKA_1], now=THEN)
        self.assertIn(LUKA_1["title"], why)

    def test_no_brain_answering_keeps_the_same_person_out(self):
        with mock.patch("shared.script_generator._call_llm",
                        side_effect=RuntimeError("no backend")):
            why = rs.repeats(LUKA_2, [LUKA_1], now=THEN, log=lambda *_: 0)
        self.assertIn("same person", why)

    def test_the_window_brain_fails_open(self):
        c = {"post_title": "Shohei Ohtani hits a walk-off", "who": "Shohei "
                                                                  "Ohtani"}
        with mock.patch("shared.script_generator._call_llm",
                        side_effect=RuntimeError("no backend")):
            self.assertEqual(rs.repeats(c, [LUKA_1], now=THEN,
                                        log=lambda *_: 0), "")


class TheGuardIsTheSharedOne(unittest.TestCase):
    def test_people_fold_accents(self):
        self.assertTrue(nd.person_in("Luka Dončić", LUKA_1["title"]))
        self.assertTrue(nd.person_in("Luka Doncic", LUKA_1["topic"]))
        self.assertFalse(nd.person_in("Luka Doncic", "Luka Garza scores"))

    def test_an_open_claim_is_in_the_corpus(self):
        with tempfile.TemporaryDirectory() as d:
            st = Path(d) / "state"
            st.mkdir()
            (st / "posted_log.json").write_text(json.dumps(
                {"posted": [], "uploads": [
                    {"title": LUKA_1["title"], "topic": LUKA_1["topic"],
                     "claimed_at": "2026-11-28T12:42:04Z",
                     "state": "uploading", "url": None}]}))
            got = nd.posted_corpus(120, channels=("trending",), root=Path(d),
                                   now=THEN, claims=True)
            self.assertEqual([r["title"] for r in got], [LUKA_1["title"]])
            self.assertEqual(nd.posted_corpus(
                120, channels=("trending",), root=Path(d), now=THEN), [])

    def test_the_person_window_is_the_registry_s(self):
        spec = reg.format_spec("trending", "sports_moment")
        self.assertIsInstance(spec["repeat"]["same_person_days"], int)
        self.assertEqual(rs.person_days(),
                         spec["repeat"]["same_person_days"])

    def test_it_is_asked_before_the_download(self):
        tree = ast.parse((ROOT / "scripts" / "run_sports.py").read_text())
        main = next(n for n in tree.body
                    if isinstance(n, ast.FunctionDef) and n.name == "main")
        code = ast.unparse(main)
        self.assertIn("recent_posts()", code)
        self.assertLess(code.index("repeats(c, corpus)"),
                        code.index("ss.fetch(c, work)"))
        self.assertIn("corpus.append(", code)


if __name__ == "__main__":
    unittest.main()
