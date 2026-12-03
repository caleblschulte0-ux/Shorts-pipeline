"""Baller Bro's picker obeys its own per-video numbers (operator,
2026-12-03: "one of them just the girl singing the national anthem, like
that one sucked ... look at what the YouTube analytics is telling us")."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from shared import sports_scope  # noqa: E402


class APerformanceIsNotAMoment(unittest.TestCase):
    def test_anthems_and_singing_are_refused(self):
        for t in ("NATIONAL ANTHEM: Sarrah Strimel Bentley sings the "
                  "Canadian anthem before the Leafs game",
                  "Halftime show at the Super Bowl"):
            self.assertIn("performance", sports_scope.out_of_scope("nfl", t),
                          t)

    def test_a_moment_still_passes(self):
        for t in ("Tony Gonzalez calls out Aaron Rodgers on live TV",
                  "Jameis Winston Sings Who Let The Dogs Out To Make The "
                  "Defense Jump"):
            self.assertEqual(sports_scope.out_of_scope("nfl", t), "", t)


class AWeakLeagueGetsOneSlot(unittest.TestCase):
    def _files(self, d: Path):
        vids, log = [], []
        for sub, views in (("nfl", 1000), ("nba", 1000), ("hockey", 150)):
            for k in range(4):
                t = f"{sub} post {k}"
                vids.append({"format": "sports_moment", "age_hours": 72,
                             "title": t, "views": views,
                             "published_at": f"2026-11-{10 + k}"})
                log.append({"title": t,
                            "topic": f"https://www.reddit.com/r/{sub}/x/"})
        a, p = d / "a.json", d / "p.json"
        a.write_text(json.dumps({"videos": vids}))
        p.write_text(json.dumps(log))
        return a, p

    def test_caps_come_from_the_medians(self):
        import sports_samples as ss
        with tempfile.TemporaryDirectory() as td:
            a, p = self._files(Path(td))
            self.assertEqual(ss.sub_caps(a, p), {"hockey": 1})

    def test_pick_honours_the_cap(self):
        import sports_samples as ss
        pool = [{"sub": "hockey", "upvotes": 100 - i, "platform": "reddit",
                 "post_title": f"Player {i} trash talks a rival",
                 "url": f"u{i}"} for i in range(4)]
        brain = {"picks": [{"i": i, "who": "x"} for i in range(4)]}
        with mock.patch.object(ss, "_brain", return_value=brain), \
                mock.patch.object(ss, "sub_caps",
                                  return_value={"hockey": 1}), \
                mock.patch.object(ss, "track_record", return_value=""):
            got = ss.pick(pool, 4)
        self.assertEqual(len(got), 1)


class ThePickerIsToldWhatBrokeOut(unittest.TestCase):
    def test_the_prompt_names_stars_on_stars_and_skips_ceremonies(self):
        import sports_samples as ss
        self.assertIn("Tony Gonzalez", ss.PICK_SYSTEM)
        self.assertIn("CEREMONY WITH NO LINE SAID", ss.PICK_SYSTEM)


if __name__ == "__main__":
    unittest.main()
