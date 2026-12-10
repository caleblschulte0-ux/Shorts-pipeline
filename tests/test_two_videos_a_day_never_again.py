"""Operator, 2026-12-09: "I'm only seeing 2 videos from today. What
happened? And one of them was a clip of the same event we posted the day
before ... that's lazy."

Three causes, each held here: a clock run wedged "queued" for two days
kept every later tick from spawning, so the afternoon top-up never came;
every Reddit route refused the runner and two runs found 0 posts; and a
brain cleared Wayne Rooney two days running as "a different story"."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from scripts import clock  # noqa: E402
from scripts import run_sports as rs  # noqa: E402
import sports_samples as ss  # noqa: E402

NOW = datetime(2026, 12, 9, 19, 0, tzinfo=timezone.utc)


class AWedgedClockRunIsNotAlive(unittest.TestCase):
    def _runs(self, created):
        def fake(*args):
            if "queued" in args:
                return json.dumps([{"databaseId": 1, "createdAt": created}])
            return "[]"
        return mock.patch.object(clock, "_gh", side_effect=fake)

    def test_two_days_queued_is_ignored(self):
        with self._runs("2026-12-07T19:15:03Z"):
            self.assertFalse(clock.other_clock_alive("2", NOW))

    def test_a_fresh_queued_run_still_counts(self):
        with self._runs((NOW - timedelta(minutes=5)).strftime(
                "%Y-%m-%dT%H:%M:%SZ")):
            self.assertTrue(clock.other_clock_alive("2", NOW))


class ARefusedRedditKeepsTheLastPool(unittest.TestCase):
    def test_the_last_pool_stands_in(self):
        f = Path(tempfile.mkdtemp()) / "pool.json"
        ss.remembered([{"post_title": "a"}], "week", f, now=1000.0)
        got = ss.remembered([], "week", f, now=1000.0 + 3600 * 10)
        self.assertEqual(got, [{"post_title": "a"}])

    def test_a_stale_pool_is_not_used(self):
        f = Path(tempfile.mkdtemp()) / "pool.json"
        ss.remembered([{"post_title": "a"}], "week", f, now=0.0)
        self.assertEqual(ss.remembered([], "week", f,
                                       now=3600.0 * (ss.POOL_MAX_H + 1)), [])

    def test_the_workflow_commits_it(self):
        wf = (ROOT / ".github" / "workflows" / "sports.yml").read_text()
        self.assertIn("state/sports_pool.json", wf)


class TheSamePersonTwoDaysRunningIsAllowed(unittest.TestCase):
    ROONEY_1 = {"title": "Wayne Rooney Is Crowned King Of The Jungle And "
                         "Can't Hold It Together",
                "topic": "https://www.reddit.com/r/soccer/comments/1yfhw3f/"
                         "wayne_rooney_is_crowned_champion_of_i_am_a_celeb",
                "channel": "trending", "at": "2026-12-08T13:00:00Z"}
    ROONEY_2 = {"post_title": "Wayne Rooney is finally told the current "
                              "state of Manchester United",
                "who": "Wayne Rooney", "sub": "soccer"}

    def test_a_different_clip_the_next_day_can_post(self):
        # operator, 2026-12-10: no hard block on the same person two days
        # running; a brain that says it is a different clip clears it
        with mock.patch("shared.near_duplicate.brain_says_different",
                        return_value=True), \
                mock.patch("shared.near_duplicate.brain_duplicate_of",
                           return_value=None):
            why = rs.repeats(self.ROONEY_2, [self.ROONEY_1], now=NOW)
        self.assertEqual(why, "")
        self.assertFalse(hasattr(rs, "person_hard_days"))


if __name__ == "__main__":
    unittest.main()
