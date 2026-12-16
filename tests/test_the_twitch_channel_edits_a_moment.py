"""Operator, 2026-12-14: "We need to change from a clip channel to an edit
channel." Of a beat montage of shouts, 2026-12-15: "Terrible". The edit
is ONE moment kept whole: dead air cut, the words on screen, the named
thing shown, the reaction hit. The brain writes the plan; these hold the
rules it is checked against, all offline."""
import unittest
import unittest.mock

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
            asked.append(user) or {"drop": [[36, 39]], "line": ""})
        try:
            self.assertIsNone(he.author_plan("IShowSpeed", "t", _words(40)))
        finally:
            author._call_claude = old
        self.assertEqual(len(asked), 2)
        self.assertIn("COULD NOT BE DRAWN", asked[1])



class _Face:
    def __init__(self, cx, cy, h, presence, talk, sway=0.2):
        self.cx, self.cy, self._h = cx, cy, h
        self.presence, self.talk, self._sway = presence, talk, sway

    def jitter(self):
        return self._sway * self._h

    def med_h(self):
        return self._h


class ThePictureIsFacesBelowAndWhatTheyWatchOnTop(unittest.TestCase):
    # the GTA 6 trailer reaction, as analysed on 2026-12-15
    AN = {"sw": 1280, "sh": 720, "cuts": [], "subjects": [
        _Face(674, 120, 77, 1.0, 12), _Face(327, 319, 68, 0.99, 11),
        _Face(249, 502, 109, 0.83, 2672), _Face(420, 578, 82, 0.67, 2611)]}

    def test_the_panel_is_built_round_the_faces_that_talk(self):
        c = he.crops(self.AN)
        x, y, w, h = c["bottom"]
        for f in self.AN["subjects"][2:]:
            self.assertTrue(x < f.cx < x + w and y < f.cy < y + h)
        for f in self.AN["subjects"][:2]:      # the game's own faces
            self.assertFalse(x < f.cx < x + w and y < f.cy < y + h)

    def test_the_two_panels_fill_the_frame_and_never_overlap(self):
        c = he.crops(self.AN)
        tx, ty, tw, th = c["top"]
        bx, by, bw, bh = c["bottom"]
        self.assertAlmostEqual(tw / th, he.W / he.TOP_H, delta=0.02)
        self.assertAlmostEqual(bw / bh, he.W / he.BOT_H, delta=0.02)
        self.assertEqual(he.TOP_H + he.BOT_H, he.H)
        self.assertTrue(tx >= bx + bw or tx + tw <= bx or ty + th <= by)
        # the source's bottom bar (socials, its own captions) is left out
        self.assertLessEqual(ty + th, 720 * (1 - he.FOOT) + 2)

    def test_a_guest_across_the_frame_stays_in_the_picture(self):
        an = dict(self.AN, subjects=[_Face(1172, 218, 64, 0.5, 579),
                                     _Face(241, 522, 110, 0.43, 2292)])
        x, y, w, h = he.crops(an)["bottom"]
        self.assertTrue(x < 241 < x + w)
        self.assertFalse(x < 1172 < x + w)

    def test_no_live_face_or_a_speck_of_one_is_not_this_edit(self):
        self.assertIsNone(he.crops(None))
        self.assertIsNone(he.crops(dict(self.AN, subjects=[])))
        self.assertIsNone(he.crops(dict(self.AN, subjects=[
            _Face(132, 377, 67, 0.73, 1902)])))      # a 6x blow-up
        self.assertIsNone(he.crops(dict(self.AN, subjects=[
            _Face(640, 360, 420, 1.0, 900)])))       # the face IS the frame


class AWatchAlongFramesTheStreamerNotTheShow(unittest.TestCase):
    """Cinna's award-show watch-along, as analysed on 2026-12-16: the
    winner at the microphone talks three times as much as the cam."""
    AN = {"sw": 2560, "sh": 1440, "cuts": [], "subjects": [
        _Face(562, 118, 128, 0.83, 497, 0.06),      # on the facecam
        _Face(1213, 289, 262, 0.81, 1457, 0.21),    # on the show
        _Face(225, 226, 158, 0.14, 178, 0.25)]}     # the streamer, hooded

    def test_the_panel_is_the_facecam(self):
        c = he.crops(self.AN)
        x, y, w, h = c["bottom"]
        self.assertTrue(x < 562 < x + w and y < 118 < y + h)
        self.assertFalse(x < 1213 < x + w)

    def test_the_seat_mate_the_finder_glimpsed_is_in_it(self):
        x, y, w, h = he.crops(self.AN)["bottom"]
        self.assertTrue(x < 225 < x + w and y < 226 < y + h)

    def test_the_show_is_the_picture_above(self):
        x, y, w, h = he.crops(self.AN)["top"]
        self.assertTrue(x < 1213 < x + w and y < 289 < y + h)


class TheFacesPanelEndsWhereTheCamEnds(unittest.TestCase):
    AN = AWatchAlongFramesTheStreamerNotTheShow.AN

    def test_no_strip_of_the_show_under_a_small_cam(self):
        cr = he.to_the_cam(he.crops(self.AN), (5, 5, 736, 412))
        bx, by, bw, bh = cr["bottom"]
        self.assertLessEqual(by + bh, 412)
        tx, ty, tw, th = cr["top"]
        self.assertAlmostEqual(tw / th, he.W / cr["top_h"], delta=0.02)
        self.assertAlmostEqual(bw / bh, he.W / (he.H - cr["top_h"]),
                               delta=0.02)
        self.assertLessEqual(cr["top_h"], he.MAX_TOP_H)

    def test_no_edge_found_or_a_tall_cam_changes_nothing(self):
        cr = he.crops(self.AN)
        self.assertEqual(he.to_the_cam(cr, None), cr)
        self.assertEqual(he.to_the_cam(cr, (0, 0, 900, 1400)), cr)
        # an "edge" through the face is not the cam's floor
        self.assertEqual(he.to_the_cam(cr, (0, 0, 900, 150)), cr)

    def test_the_render_draws_the_heights_the_plan_gives(self):
        import inspect
        self.assertIn('plan.get("top_h"', inspect.getsource(he.render))


class AClipWithNoFacecamGetsTheSameEditOnOnePicture(unittest.TestCase):
    def test_the_window_is_nine_by_sixteen_and_full_height(self):
        f = he.full({"sw": 1280, "sh": 720, "subjects": []})
        x, y, w, h = f["full"]
        self.assertEqual(h, 720)
        self.assertAlmostEqual(w / h, he.W / he.H, delta=0.01)
        self.assertAlmostEqual(x + w / 2, 640, delta=2)
        self.assertNotIn("words_y", f)

    def test_it_follows_the_face_that_talks_not_the_one_on_a_poster(self):
        f = he.full({"sw": 1280, "sh": 720, "subjects": [
            _Face(1000, 300, 90, 1.0, 10), _Face(300, 300, 90, 0.8, 2000)]})
        x, y, w, h = f["full"]
        self.assertTrue(x < 300 < x + w)
        self.assertFalse(x < 1000 < x + w)

    def test_the_words_are_never_on_the_face(self):
        # a face right where the words would go
        cy = he.FULL_WORDS_Y / he.H * 720
        f = he.full({"sw": 1280, "sh": 720, "subjects": [
            _Face(640, cy, 120, 0.9, 2000)]})
        top = (cy - 120 * 0.7) / 720 * he.H
        bot = (cy + 120 * 0.7) / 720 * he.H
        self.assertTrue(f["words_y"] <= top - he.WORD_ROOM + 1
                        or f["words_y"] >= bot + he.WORD_ROOM - 1)

    def test_a_picture_nobody_could_read_is_no_edit(self):
        self.assertIsNone(he.full(None))
        self.assertIsNone(he.full({"sw": 0, "sh": 0}))


class TheRegistrySaysWhenEditsAreMade(unittest.TestCase):
    def test_sample_is_dry_runs_only(self):
        from shared import channel_registry as cr
        reg = {"channels": {"third": {"formats": {"clip": {
            "state": "active", "hard_edit": {"state": "sample"}}}}}}
        for state, dry, want in (("sample", True, True),
                                 ("sample", False, False),
                                 ("on", False, True), ("off", True, False),
                                 ("whatever", True, False)):
            with unittest.mock.patch.object(
                    cr, "format_spec",
                    lambda c, f, r=None, s=state: {"hard_edit": {"state": s}}):
                self.assertEqual(cr.hard_edit_now("third", dry), want,
                                 (state, dry))
        with unittest.mock.patch.object(cr, "format_spec",
                                        lambda c, f, r=None: {}):
            self.assertEqual(cr.hard_edit("third"), "off")

    def test_the_live_registry_names_a_real_state(self):
        from shared import channel_registry as cr
        self.assertIn(cr.hard_edit("third"), cr.HARD_EDIT_STATES)
        self.assertEqual(cr.hard_edit("trending", "sports_moment"), "off")

    def test_the_run_asks_the_registry_and_keeps_the_old_cut_behind_it(self):
        import ast
        from pathlib import Path
        src = (Path(__file__).resolve().parent.parent
               / "scripts" / "run_third.py").read_text()
        calls = [n for n in ast.walk(ast.parse(src))
                 if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Attribute)]
        names = {(getattr(c.func.value, "id", ""), c.func.attr) for c in calls}
        self.assertIn(("channel_registry", "hard_edit_now"), names)
        self.assertIn(("hard_edit", "make"), names)
        self.assertIn(("clip_edit", "edit"), names)



class AQuietReactionIsNotDeadAir(unittest.TestCase):
    """Dry run 49753518006: 34.5s of a 46s GTA 6 ending was cut as
    silence, because the streamer watched it quietly."""

    def test_a_cutscene_watched_quietly_is_kept(self):
        ws = [{"w": f"w{i}", "s": i * 3.0, "e": i * 3.0 + 0.4}
              for i in range(15)]
        kept = sum(b - a for a, b in he.keeps(ws))
        self.assertGreaterEqual(kept, 42 * (1 - he.MAX_CUT))

    def test_one_long_pause_in_a_talking_clip_is_still_cut(self):
        ws = _words(40, pause_at=20, pause=3.0)
        self.assertEqual(he.keeps(ws), he.gaps(ws))
        self.assertEqual(len(he.keeps(ws)), 2)

    def test_the_plan_is_drawn_from_it(self):
        import inspect
        self.assertIn("keeps(", inspect.getsource(he.to_plan))
        self.assertIn("keeps(", inspect.getsource(he.problems))


class ABadDetailIsLeftOutNotTheWholeEdit(unittest.TestCase):
    """Dry run 49738007327: two of four clips lost their edit with a
    brain answering. A popup off the words is no reason to cut a clip
    the old way."""

    def _ask(self, ans, n=40):
        from third_capture import author
        old = author._call_claude, author._call_text_fallback
        author._call_claude = lambda *a, **k: ans
        author._call_text_fallback = lambda *a, **k: None
        try:
            return he.author_plan("jynxzi", "t", _words(n))
        finally:
            author._call_claude, author._call_text_fallback = old

    def test_a_popup_and_a_hit_off_the_words_are_left_out(self):
        plan = self._ask({"drop": [[3, 4]], "loud": [1, 999],
                          "popups": [{"at": 999, "thing": "KFC"},
                                     {"at": 4, "thing": "dropped"},
                                     {"at": 8, "thing": "GTA 6"}],
                          "hits": [3, 10, 500], "line": "Jynxzi lost it"})
        self.assertIsNotNone(plan)
        self.assertEqual([p["thing"] for p in plan["popups"]], ["GTA 6"])
        self.assertEqual(len(plan["hits"]), 1)

    def test_a_cut_that_is_no_edit_is_still_refused(self):
        self.assertIsNone(self._ask({"drop": [[0, 30]], "line": "x"}))
        self.assertIsNone(self._ask({"drop": [], "line": ""}))

    def test_a_minute_long_clip_can_be_edited(self):
        self.assertIsNotNone(self._ask({"line": "Jynxzi lost it"}, n=110))


class OurWordsAreNeverOverTheStreamsOwn(unittest.TestCase):
    def test_no_word_captions_when_the_video_captions_itself(self):
        import inspect
        src = inspect.getsource(he.render)
        self.assertIn('plan.get("own_captions")', src)
        self.assertIn("own_captions", inspect.getsource(he.make))

    def test_on_one_picture_our_line_leaves_the_streams_captions(self):
        import inspect
        src = inspect.getsource(he.make)
        self.assertIn('plan["line_y"] = LINE_TOP_Y', src)
        self.assertLess(he.LINE_TOP_Y, he.H / 3)


class TheLineSaysTheNamePeopleType(unittest.TestCase):
    def test_the_brain_is_given_the_name_not_the_handle(self):
        from third_capture import author
        asked = []
        old = author._call_claude, author._call_text_fallback
        author._call_claude = lambda user, system=None, **k: (
            asked.append(user) or None)
        author._call_text_fallback = lambda *a, **k: None
        try:
            he.author_plan("jynxzi", "t", _words(40))
        finally:
            author._call_claude, author._call_text_fallback = old
        self.assertIn("Streamer: Jynxzi", asked[0])


if __name__ == "__main__":
    unittest.main()
