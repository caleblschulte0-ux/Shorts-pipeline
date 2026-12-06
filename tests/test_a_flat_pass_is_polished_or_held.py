"""Operator, 2026-12-05: "This recent string of videos we posted are all
kind of ass." The judge was shipping 70-78 cuts it called "a flat talking
head". A pass under quality.target is repaired again; one still under
quality.ship_min does not post. Code only ever ADDS a block."""
from __future__ import annotations

import unittest

from scripts import run_sports as rs
from shared import channel_registry as reg

Q = {"target": 82, "ship_min": 75, "polish_rounds": 1}


def g(score, blocked=False):
    return {"blocked": blocked, "verdict": {"score": score}}


class FlatPass(unittest.TestCase):
    def test_a_pass_under_target_is_polished(self):
        self.assertTrue(rs.wants_repair(g(74), Q, 0))
        self.assertFalse(rs.wants_repair(g(85), Q, 0))
        self.assertFalse(rs.wants_repair(g(74), Q, 3))

    def test_a_pass_under_the_bar_does_not_post(self):
        self.assertTrue(rs.below_bar(g(70), Q))
        self.assertEqual(rs.below_bar(g(75), Q), "")

    def test_the_bar_never_ships_a_block(self):
        self.assertEqual(rs.below_bar(g(90, True), Q), "")
        self.assertGreater(rs._rank(g(60)), rs._rank(g(90, True)))

    def test_the_registry_sets_it(self):
        q = reg.quality("trending", "sports_moment")
        self.assertGreaterEqual(q["ship_min"], 75)
        self.assertGreaterEqual(q["target"], q["ship_min"])

    def test_a_bad_ship_min_is_refused(self):
        self.assertTrue(reg.quality_problems({"target": 80,
                                              "ship_min": 90}))


if __name__ == "__main__":
    unittest.main()
