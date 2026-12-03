"""Baller Bro stops making the kind of clip that keeps flopping (operator,
2026-12-03: "that one baseball guy standing there with his jersey ... got
no views ... We don't need to be doing anything like this ever again ...
not everything is, like, oh, one time and you can call it off, but ...
the hockey shit, like, no one really gives a fuck. We need to cut that
shit out.")."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from shared import sports_flops as f  # noqa: E402
import sports_samples as ss  # noqa: E402


def vids(spec):
    return [{"title": f"{k} {i}", "views": v, "format": "sports_moment",
             "age_hours": 100}
            for k, views in spec.items() for i, v in enumerate(views)]


class KindsAreDropped(unittest.TestCase):
    def test_a_kind_that_keeps_flopping_is_dropped(self):
        j = vids({"ceremony": [10, 20, 5, 30],
                  "star_talk": [1000, 1200, 900, 1500, 800, 1100]})
        kinds = {f.norm(v["title"]): v["title"].split()[0] for v in j}
        out = f.dropped_kinds(j, kinds)
        self.assertEqual(list(out), ["ceremony"])

    def test_one_flop_is_not_a_pattern(self):
        j = vids({"ceremony": [10, 20, 1300],
                  "star_talk": [1000, 1200, 900, 1500, 800, 1100]})
        kinds = {f.norm(v["title"]): v["title"].split()[0] for v in j}
        self.assertEqual(f.dropped_kinds(j, kinds), {})

    def test_a_recovered_kind_comes_back(self):
        j = vids({"ceremony": [900, 1100, 1000, 950],
                  "star_talk": [1000, 1200, 900, 1500]})
        kinds = {f.norm(v["title"]): v["title"].split()[0] for v in j}
        self.assertEqual(f.dropped_kinds(j, kinds), {})

    def test_a_league_that_keeps_flopping_gets_no_slot(self):
        rows = [(1142, 30, "nfl"), (1090, 24, "nba"), (217, 8, "hockey"),
                (404, 4, "CollegeBasketball")]
        self.assertEqual(list(f.dropped_subs(rows)), ["hockey"])

    def test_classify_remembers_and_asks_only_new_titles(self):
        asked = []

        def ask(user, system):
            asked.append(user)
            return {"kinds": {str(i): "ceremony"
                              for i in range(user.count("["))}}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "k.json"
            f.classify(["Jersey reveal"], ask, path=p)
            got = f.classify(["Jersey reveal", "Anthem"], ask, path=p)
            self.assertEqual(got, {"jersey reveal": "ceremony",
                                   "anthem": "ceremony"})
            self.assertEqual(len(asked), 2)
            self.assertNotIn("Jersey", asked[1])

    def test_an_unknown_kind_is_not_remembered(self):
        with tempfile.TemporaryDirectory() as d:
            got = f.classify(["x"], lambda u, s: {"kinds": {"0": "vibes"}},
                             path=Path(d) / "k.json")
            self.assertEqual(got, {})


class ThePickerObeys(unittest.TestCase):
    def test_a_pick_of_a_dropped_kind_is_refused(self):
        pool = [{"sub": "nba", "upvotes": 9, "platform": "v",
                 "post_title": "Jersey retired", "url": "a"},
                {"sub": "nba", "upvotes": 9, "platform": "v",
                 "post_title": "Shaq roasts Kendrick", "url": "b"}]
        old = (ss._brain, ss.dropped, ss.sub_caps, ss.track_record,
               ss.in_scope)
        ss._brain = lambda u, s: {"picks": [
            {"i": 0, "who": "x", "kind": "ceremony"},
            {"i": 1, "who": "Shaq", "kind": "star_talk"}]}
        ss.dropped = lambda: ({"ceremony": "4 videos"}, {})
        ss.sub_caps = lambda: {}
        ss.track_record = lambda: ""
        ss.in_scope = lambda p: p
        try:
            got = ss.pick(pool, 2)
        finally:
            (ss._brain, ss.dropped, ss.sub_caps, ss.track_record,
             ss.in_scope) = old
        self.assertEqual([c["url"] for c in got], ["b"])

    def test_a_dropped_league_gets_no_slot_even_without_a_brain(self):
        pool = [{"sub": "hockey", "upvotes": 99, "platform": "v",
                 "post_title": "Hockey fight", "url": "a"},
                {"sub": "nba", "upvotes": 9, "platform": "v",
                 "post_title": "Shaq", "url": "b"}]
        old = (ss._brain, ss.dropped, ss.sub_caps, ss.track_record,
               ss.in_scope)
        ss._brain = lambda u, s: None
        ss.dropped = lambda: ({}, {"hockey": "8 videos"})
        ss.sub_caps = lambda: {"hockey": 0}
        ss.track_record = lambda: ""
        ss.in_scope = lambda p: p
        try:
            got = ss.pick(pool, 2)
        finally:
            (ss._brain, ss.dropped, ss.sub_caps, ss.track_record,
             ss.in_scope) = old
        self.assertEqual([c["url"] for c in got], ["b"])

    def test_the_picker_is_asked_for_a_kind(self):
        self.assertIn("ceremony", ss.PICK_SYSTEM)
        self.assertNotIn("KIND_LIST", ss.PICK_SYSTEM)

    def test_the_kinds_are_committed_by_the_run(self):
        wf = (ROOT / ".github/workflows/sports.yml").read_text()
        self.assertIn("state/sports_kinds.json", wf)


if __name__ == "__main__":
    unittest.main()
