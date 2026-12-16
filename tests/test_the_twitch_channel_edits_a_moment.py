"""Operator, 2026-12-14: "We need to change from a clip channel to an edit
channel." Of a beat montage of shouts, 2026-12-15: "Terrible". The edit
is ONE moment kept whole: dead air cut, the words on screen, the named
thing shown, the reaction hit. The brain writes the plan; these hold the
rules it is checked against, all offline."""
import unittest

from third_capture import hard_edit as he


def _words(n=40, step=0.5, pause_at=None, pause=2.0):
    out, t = [], 0.0
    for i in range(n):
        if pause_at is not None and i == pause_at:
            t += pause
        out.append({"w": f"w{i}", "s": round(t, 2), "e": round(t + 0.3, 2)})
        t += step
    return out


class DeadAirIsCut(unittest.TestCase):
    def test_a_long_pause_becomes_a_cut_and_a_short_one_does_not(self):
        keep = he.gaps(_words(20, pause_at=10))
        self.assertEqual(len(keep), 2)
        self.assertLess(keep[0][1], keep[1][0])
        self.assertEqual(len(he.gaps(_words(20))), 1)

    def test_dropped_words_leave_the_cut(self):
        w = _words(20)
        keep = he.gaps(w, drop=[[5, 9]])
        self.assertEqual(len(keep), 2)
        for i in range(5, 10):
            self.assertIsNone(he.out_time(keep, w[i]["s"] + 0.15))
        self.assertIsNotNone(he.out_time(keep, w[10]["s"] + 0.1))

    def test_nothing_is_reordered_or_overlapped(self):
        keep = he.gaps(_words(30, pause_at=7), drop=[[12, 14], [20, 21]])
        for (a, b), (c, d) in zip(keep, keep[1:]):
            self.assertLess(a, b)
            self.assertLessEqual(b, c)


class ThePlanIsChecked(unittest.TestCase):
    def setUp(self):
        self.w = _words(40)
        self.ok = {"drop": [[3, 5]], "loud": [10, 30], "hits": [10, 39],
                   "popups": [{"at": 10, "thing": "KFC", "look": "a KFC"}],
                   "fix": {"10": "KFC"}, "line": "Speed finds KFC 💀"}

    def test_a_good_plan_draws(self):
        self.assertEqual(he.problems(self.ok, self.w), [])
        plan = he.to_plan(self.ok, self.w)
        self.assertEqual(len(plan["words"]), 37)
        self.assertEqual([x["w"] for x in plan["words"] if x["loud"]],
                         ["KFC", "w30"])
        self.assertEqual(plan["hits"][-1]["sound"], "vine_boom")
        self.assertEqual(plan["popups"][0]["at"], self.w[10]["s"])

    def test_the_payoff_is_never_dropped(self):
        bad = dict(self.ok, drop=[[36, 39]], hits=[10])
        self.assertTrue(any("payoff" in p for p in he.problems(bad, self.w)))

    def test_everything_yellow_is_refused(self):
        bad = dict(self.ok, loud=list(range(0, 40, 2)))
        self.assertTrue(any("loud" in p for p in he.problems(bad, self.w)))

    def test_a_popup_or_a_hit_on_a_cut_word_is_refused(self):
        self.assertTrue(he.problems(dict(self.ok, popups=[
            {"at": 4, "thing": "x"}]), self.w))
        self.assertTrue(he.problems(dict(self.ok, hits=[4]), self.w))

    def test_an_edit_too_short_to_be_one_is_refused(self):
        bad = dict(self.ok, drop=[[1, 37]], loud=[0], hits=[0], popups=[])
        self.assertTrue(any("run" in p for p in he.problems(bad, self.w)))

    def test_a_fix_is_one_word_never_a_rewrite(self):
        bad = dict(self.ok, fix={"10": "a whole new sentence"})
        self.assertTrue(he.problems(bad, self.w))

    def test_garbage_is_refused_not_crashed_on(self):
        for bad in (None, [], {"drop": [["a", 2]], "line": "x"},
                    {"loud": [999], "line": "x"}, {}):
            self.assertTrue(he.problems(bad, self.w))

    def test_two_hits_are_never_on_top_of_each_other(self):
        plan = he.to_plan(dict(self.ok, hits=[10, 11, 39]), self.w)
        ats = [h["at"] for h in plan["hits"]]
        self.assertTrue(all(b - a >= he.HIT_GAP for a, b in zip(ats, ats[1:])))


class TheWordsAreOnScreenAsSaid(unittest.TestCase):
    def test_a_caption_never_spans_a_cut_and_never_overlaps_the_next(self):
        w = _words(30, pause_at=9)
        keep = he.gaps(w)
        caps = he.captions(w, keep)
        cut = keep[0][1] - keep[0][0]
        for c in caps:
            self.assertLessEqual(len(c["words"]), he.MAX_WORDS)
            self.assertFalse(c["s"] < cut - 0.05 < c["words"][-1]["s"])
        for a, b in zip(caps, caps[1:]):
            self.assertLessEqual(a["e"], b["s"] + 1e-6)

    def test_a_loud_word_ends_its_caption(self):
        w = _words(12)
        w[4]["loud"] = True
        for c in he.captions(w, he.gaps(w)):
            for x in c["words"][:-1]:
                self.assertFalse(x.get("loud"))


class NoBrainNoPlan(unittest.TestCase):
    def test_without_a_brain_there_is_no_stock_plan(self):
        from third_capture import author
        old = author._call_claude, author._call_text_fallback
        author._call_claude = lambda *a, **k: None
        author._call_text_fallback = lambda *a, **k: None
        try:
            self.assertIsNone(he.author_plan("IShowSpeed", "t", _words(40)))
        finally:
            author._call_claude, author._call_text_fallback = old

    def test_a_refused_plan_is_fed_back_then_dropped(self):
        from third_capture import author
        asked = []
        old = author._call_claude
        author._call_claude = lambda user, system=None, **k: (
            asked.append(user) or {"drop": [[36, 39]], "line": "x"})
        try:
            self.assertIsNone(he.author_plan("IShowSpeed", "t", _words(40)))
        finally:
            author._call_claude = old
        self.assertEqual(len(asked), 2)
        self.assertIn("COULD NOT BE DRAWN", asked[1])


if __name__ == "__main__":
    unittest.main()
