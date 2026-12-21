"""A ROUNDUP is one thing that happened, seen from several streams.

Operator, 2026-12-16, of one clip tightened and punched up: "How is that
different". It was not. `third_capture/roundup.py`.
"""
import ast
import unittest
from pathlib import Path

from shared import channel_registry
from third_capture import roundup as ru

REPO = Path(__file__).resolve().parent.parent


def _clip(streamer, created=1000.0, dur=30.0, n=40):
    return {"streamer": streamer, "created": created, "dur": dur,
            "title": "t", "url": f"https://x/{streamer}/{created}",
            "path": f"/tmp/{streamer}.mp4",
            "words": [{"w": f"w{i}", "s": i * 0.5, "e": i * 0.5 + 0.3}
                      for i in range(n)]}


CLIPS = [_clip("adapt"), _clip("silky"), _clip("marlon"), _clip("lacy")]
GOOD = {"parts": [{"clip": 0, "start": 1, "end": 8},
                  {"clip": 1, "start": 9, "end": 17},
                  {"clip": 2, "start": 5, "end": 14}],
        "line": "The snow trip went wrong for everybody 😭"}


class AnEventIsSeveralStreamersAtOnce(unittest.TestCase):
    def test_three_streamers_in_one_window_is_an_event(self):
        self.assertEqual(ru.event_problems(CLIPS), [])

    def test_one_streamer_clipped_five_times_is_not(self):
        self.assertTrue(ru.event_problems([_clip("silky")] * 5))

    def test_clips_a_week_apart_are_not_one_event(self):
        late = _clip("marlon", created=1000.0 + 200 * 3600)
        self.assertTrue(ru.event_problems(CLIPS[:2] + [late]))

    def test_no_brain_no_event(self):
        from third_capture import author
        old = author._call_claude, author._call_text_fallback
        author._call_claude = lambda *a, **k: None
        author._call_text_fallback = lambda *a, **k: None
        try:
            self.assertEqual(ru.find(CLIPS, 2000.0), [])
        finally:
            author._call_claude, author._call_text_fallback = old

    def test_a_padded_proposal_is_refused_by_code(self):
        from third_capture import author
        old = author._call_claude
        author._call_claude = lambda *a, **k: {"events": [
            {"what": "two of them fell", "clips": [0, 1]},
            {"what": "the trip went wrong", "clips": [0, 1, 2, 99]}]}
        try:
            got = ru.find(CLIPS, 2000.0)
        finally:
            author._call_claude = old
        self.assertEqual([e["what"] for e in got], ["the trip went wrong"])
        self.assertEqual(len(got[0]["clips"]), 3)


class AnEventKeepsItsDayAndIsWidenedFromMore(unittest.TestCase):
    def test_a_stray_clip_from_another_day_is_dropped_not_the_event(self):
        h = 3600.0
        clips = [{"streamer": w, "url": w, "created": t * h}
                 for w, t in (("a", 0), ("b", 1), ("c", 3), ("d", 200))]
        self.assertTrue(ru.event_problems(clips))
        kept = ru.densest(clips)
        self.assertEqual([c["url"] for c in kept], ["a", "b", "c"])
        self.assertEqual(ru.event_problems(kept), [])
        self.assertEqual(ru.densest(clips[:3]), clips[:3])
        self.assertEqual(ru.densest([{"url": "x"}]), [{"url": "x"}])

    def test_an_event_is_widened_from_the_deeper_list(self):
        from third_capture import author
        h = 3600.0
        pool = [{"streamer": w, "url": w, "title": "t", "views": 9,
                 "created": 1000 * h} for w in "abc"]
        deep = pool + [{"streamer": "a", "url": "a2", "title": "",
                        "views": 1, "created": 1000.5 * h},
                       {"streamer": "z", "url": "z1", "title": "",
                        "views": 99, "created": 1000 * h}]
        old = (author._call_claude, author._call_text_fallback)
        author._call_claude = lambda *a, **k: {"events": [
            {"what": "It happened to all three", "clips": [0, 1, 2]}]}
        author._call_text_fallback = lambda *a, **k: None
        try:
            got = ru.find(pool, 1001 * h, deep)
            shallow = ru.find(pool, 1001 * h)
        finally:
            author._call_claude, author._call_text_fallback = old
        self.assertEqual([c["url"] for c in got[0]["clips"]],
                         ["a", "b", "c", "a2"])
        self.assertEqual(len(shallow[0]["clips"]), 3)

    def test_every_streamer_gets_a_turn_and_named_guests_join(self):
        h = 3600.0
        ev = [{"streamer": w, "url": w, "title": "trip", "views": 9,
               "game": "Just Chatting", "created": 100 * h} for w in "abc"]
        ev[0]["title"] = "silkyfan falls over"
        pool = ev + [{"streamer": "a", "url": f"a{i}", "views": 900 - i,
                      "created": 100 * h} for i in range(30)] + [
            {"streamer": "b", "url": "b1", "views": 1, "created": 100 * h},
            {"streamer": "c", "url": "c1", "views": 1, "created": 100 * h},
            {"streamer": "silkyfan", "url": "s1", "views": 2,
             "game": "Just Chatting", "created": 100 * h},
            {"streamer": "stranger", "url": "x1", "views": 999,
             "game": "Just Chatting", "created": 100 * h},
            {"streamer": "a", "url": "late", "views": 9999,
             "created": 300 * h}]
        got = [c["url"] for c in ru.widen(ev, pool)]
        self.assertEqual(len(got), ru.CANDIDATES)
        self.assertIn("b1", got)
        self.assertIn("c1", got)
        self.assertIn("s1", got)
        self.assertNotIn("x1", got)
        self.assertNotIn("late", got)

    def test_a_game_event_takes_guests_from_its_category(self):
        h = 3600.0
        ev = [{"streamer": w, "url": w, "title": "t", "views": 9,
               "game": "Fortnite", "created": 100 * h} for w in "abc"]
        pool = ev + [
            {"streamer": "dddd", "url": "d1", "views": 5,
             "game": "Fortnite", "created": 100 * h},
            {"streamer": "eeee", "url": "e1", "views": 5,
             "game": "Chess", "created": 100 * h}]
        got = [c["url"] for c in ru.widen(ev, pool)]
        self.assertIn("d1", got)
        self.assertNotIn("e1", got)

    def test_the_sample_widens_from_more_than_the_finder_reads(self):
        src = (Path(ru.__file__).parent.parent / "scripts"
               / "run_third.py").read_text()
        src = src[src.index("def _roundup_sample("):]
        src = src[:src.index("\ndef main(")]
        self.assertIn("roundup.DEEP_TOP", src)
        self.assertIn("roundup.find(rows, now, deep)", src)


class ThePlanIsChecked(unittest.TestCase):
    def test_a_good_plan_can_be_cut(self):
        self.assertEqual(ru.problems(GOOD, CLIPS), [])
        plan = ru.to_plan(GOOD, CLIPS)
        self.assertEqual([p["streamer"] for p in plan["parts"]],
                         ["adapt", "silky", "marlon"])
        self.assertTrue(all(1 - 0.05 <= w["s"] and w["e"] <= 8.05
                            for w in plan["parts"][0]["words"]))

    def test_two_streamers_is_a_clip_and_a_reply(self):
        bad = dict(GOOD, parts=[dict(p, clip=p["clip"] % 2)
                                for p in GOOD["parts"]])
        self.assertTrue(ru.problems(bad, CLIPS))

    def test_a_part_outside_its_clip_or_too_long_is_refused(self):
        for part in ({"clip": 0, "start": 25, "end": 34},
                     {"clip": 0, "start": 0, "end": 20},
                     {"clip": 9, "start": 0, "end": 5}):
            bad = dict(GOOD, parts=GOOD["parts"][:2] + [part])
            self.assertTrue(ru.problems(bad, CLIPS), part)

    def test_the_same_seconds_are_never_used_twice(self):
        bad = dict(GOOD, parts=GOOD["parts"] + [
            {"clip": 0, "start": 4, "end": 10}])
        self.assertTrue(ru.problems(bad, CLIPS))

    def test_no_line_or_a_paragraph_is_refused(self):
        self.assertTrue(ru.problems(dict(GOOD, line=""), CLIPS))
        self.assertTrue(ru.problems(dict(GOOD, line="x" * 90), CLIPS))

    def test_a_refused_plan_is_fed_back_then_dropped(self):
        from third_capture import author
        asked = []
        old = author._call_claude
        author._call_claude = lambda user, system=None, **k: (
            asked.append(user) or dict(GOOD, line=""))
        try:
            self.assertIsNone(ru.author_plan("what", CLIPS))
        finally:
            author._call_claude = old
        self.assertEqual(len(asked), 2)
        self.assertIn("COULD NOT BE CUT", asked[1])


class SomebodyLooksBeforeItIsCut(unittest.TestCase):
    """Dry run 50633638410: the first roundup the pipeline cut by itself
    put a streamer at his desk into a ski trip and ended on a fall too
    far away to see."""
    PLAN = {"parts": [{"streamer": "adapt"}, {"streamer": "silky"},
                      {"streamer": "marlon"}]}

    def _look(self, claude=None, gemini=None):
        import tempfile
        from third_capture import author
        old = (author._call_claude, author._call_gemini_vision, ru.sheet)
        author._call_claude = lambda *a, **k: claude
        author._call_gemini_vision = lambda *a, **k: gemini
        ru.sheet = lambda plan, out: out
        try:
            return ru.look(self.PLAN, "the trip went wrong",
                           Path(tempfile.mkdtemp()))
        finally:
            author._call_claude, author._call_gemini_vision, ru.sheet = old

    def _rows(self, *flags):
        return {"parts": [{"row": i + 1, "about": f[0], "seen": f[1],
                           "moment": (f[2] if len(f) > 2 else True),
                           "why": "w"} for i, f in enumerate(flags)]}

    def test_a_part_where_nothing_happens_is_named(self):
        """Dry run 50664799353: on the event, and half of it was people
        standing outside a lodge under a line about wiping out."""
        got = self._look(self._rows((True, True, True), (True, True, False),
                                    (True, True, True)))
        self.assertEqual(got[0], "")
        self.assertIn("nothing happens", got[1])

    def test_a_part_that_is_not_the_event_or_cannot_be_seen_is_named(self):
        got = self._look(self._rows((True, True), (False, True),
                                    (True, False)))
        self.assertEqual(got[0], "")
        self.assertIn("not about", got[1])
        self.assertIn("cannot be seen", got[2])

    def test_nobody_looking_is_no_roundup(self):
        self.assertIsNone(self._look(None, None))

    def test_half_an_answer_is_no_answer(self):
        self.assertIsNone(self._look(self._rows((True, True)), None))

    def test_the_other_viewer_looks_when_the_first_cannot(self):
        got = self._look(None, self._rows((True, True), (True, True),
                                          (True, True)))
        self.assertEqual(got, ["", "", ""])

    def test_a_yes_has_to_be_said(self):
        got = self._look({"parts": [{"row": 1}, {"row": 2}, {"row": 3}]})
        self.assertTrue(all(got))

    def test_make_looks_before_it_renders(self):
        import inspect
        src = inspect.getsource(ru.make)
        self.assertLess(src.index("look("), src.index("render("))


class WhatTheViewerPassedIsKept(unittest.TestCase):
    """Dry run 50644249889: the viewer left two parts out of each of two
    plans, and the roundup was thrown away with good parts in hand."""

    def _parts(self, *who, secs=6.0):
        return [{"src": f"/{w}{i}", "streamer": w, "start": 0.0,
                 "end": secs} for i, w in enumerate(who)]

    def test_enough_passed_parts_are_a_roundup(self):
        self.assertTrue(ru.still_a_roundup(self._parts("a", "b", "c")))
        self.assertFalse(ru.still_a_roundup(self._parts("a", "b", "b")))
        self.assertFalse(ru.still_a_roundup(self._parts("a", "b")))
        self.assertFalse(ru.still_a_roundup(
            self._parts("a", "b", "c", secs=3.0)))

    def _make(self, verdicts, who):
        import tempfile
        from third_capture import shot_plan
        plans, drawn = [], []
        old = (ru.author_plan, ru._framed, ru.look, ru.render,
               ru.one_seat_each, shot_plan._probe_wh_dur, ru.screen)
        ru.screen = lambda clips, what, work: clips

        def plan(what, clips, tries=2):
            plans.append(len(clips))
            return {"line": "x", "parts": [
                {"src": c["path"], "streamer": c["streamer"], "start": 0.0,
                 "end": 6.0, "url": c["url"]} for c in clips]}

        def render(plan, out, work):
            drawn.extend(p["streamer"] for p in plan["parts"])
            return {"secs": 6.0 * len(plan["parts"]),
                    "parts": len(plan["parts"])}
        ru.author_plan, ru._framed = plan, lambda plan, clips: None
        ru.look = lambda plan, what, work: verdicts.pop(0)[:len(plan["parts"])]
        ru.render, ru.one_seat_each = render, lambda clips: clips
        shot_plan._probe_wh_dur = lambda p: (1920, 1080, 30.0)
        try:
            ev = {"what": "w", "clips": [
                {"streamer": w, "url": f"u{i}", "created": 0.0}
                for i, w in enumerate(who)]}
            led = ru.make(ev, Path(tempfile.mkdtemp()) / "o.mp4",
                          Path(tempfile.mkdtemp()),
                          fetch=lambda c, path: str(path),
                          transcribe=lambda p: [])
            return led, plans, drawn
        finally:
            (ru.author_plan, ru._framed, ru.look, ru.render,
             ru.one_seat_each, shot_plan._probe_wh_dur, ru.screen) = old

    def test_the_passed_parts_are_cut_without_a_second_plan(self):
        led, plans, drawn = self._make(
            [["", "no", "", "", "no"]], "abcde")
        self.assertEqual(plans, [5])
        self.assertEqual(drawn, ["a", "c", "d"])
        self.assertEqual(led["streamers"], ["a", "c", "d"])

    def test_too_few_passed_parts_are_not_cut(self):
        led, plans, drawn = self._make(
            [["", "no", "no", "no", ""], ["", "", ""]], "abcbd")
        self.assertIsNone(led)          # a, d: two streamers are no event
        self.assertEqual(drawn, [])


class TheEventIsSortedOutOnThePictures(unittest.TestCase):
    """Dry runs 50644249889 and 50654647069: the finder reads titles
    ("a", "LMAO"), named a desk stream and a Roblox clip as a ski trip,
    and the trip's real clips were in the pool the whole time."""

    def _pool(self):
        rows = [("adapt", 0, 50), ("silky", 1, 40), ("marlon", 2, 30),
                ("adapt", 1.5, 900), ("silky", 3.5, 800),
                ("adapt", 30, 999), ("xqc", 1, 999)]
        return [{"url": f"u{i}", "streamer": w, "created": 1e6 + h * 3600,
                 "views": v} for i, (w, h, v) in enumerate(rows)]

    def test_the_same_streamers_same_hours_are_brought_in(self):
        pool = self._pool()
        got = [c["url"] for c in ru.widen(pool[:3], pool)]
        self.assertEqual(got, ["u0", "u1", "u2", "u3", "u4"])

    def test_no_more_than_the_candidates(self):
        pool = self._pool() + [
            {"url": f"x{i}", "streamer": "adapt", "created": 1e6 + 60 * i,
             "views": i} for i in range(40)]
        self.assertEqual(len(ru.widen(pool[:3], pool)), ru.CANDIDATES)

    def _screen(self, rows):
        import tempfile
        from third_capture import author
        old = (ru.strip, ru._framed, author._call_claude,
               author._call_gemini_vision)

        def framed(plan, clips):
            for p in plan["parts"]:
                p["crop"], p["own_captions"] = [0, 0, 9, 16], False
        ru._framed, ru.strip = framed, lambda clips, out: out
        author._call_claude = lambda *a, **k: (
            None if rows is None else {"clips": rows})
        author._call_gemini_vision = lambda *a, **k: None
        try:
            clips = [{"path": f"/{i}", "streamer": f"s{i}", "dur": 24.0}
                     for i in range(3)]
            return ru.screen(clips, "w", Path(tempfile.mkdtemp()))
        finally:
            (ru.strip, ru._framed, author._call_claude,
             author._call_gemini_vision) = old

    def test_a_clip_is_kept_with_the_second_its_moment_is_seen_at(self):
        """Dry runs 50664799353 and 50673435035: the planner reads words
        and cut the talk round the falls."""
        got = self._screen([{"clip": 1, "about": True, "at": 9},
                            {"clip": 2, "about": False, "at": 4},
                            {"clip": 3, "about": True, "at": None}])
        self.assertEqual([(c["path"], c["seen"]) for c in got],
                         [("/0", 9.0)])

    def test_a_second_outside_the_clip_is_no_moment(self):
        got = self._screen([{"clip": 1, "about": True, "at": 99},
                            {"clip": 2, "about": True, "at": True},
                            {"clip": 3, "about": True}])
        self.assertEqual(got, [])

    def test_nobody_looking_is_no_roundup(self):
        self.assertIsNone(self._screen(None))
        self.assertIsNone(self._screen([{"clip": 1, "about": True,
                                         "at": 3}]))

    def test_a_part_has_to_hold_the_seen_moment(self):
        clips = [{"streamer": w, "dur": 60.0, "seen": 30.0} for w in "abc"]
        ans = {"line": "It went wrong for all of them 😭", "parts": [
            {"clip": 0, "start": 26, "end": 34},
            {"clip": 1, "start": 27, "end": 35},
            {"clip": 2, "start": 2, "end": 10}]}
        self.assertTrue(any("misses its moment" in w
                            for w in ru.problems(ans, clips)))
        ans["parts"][2].update(start=28, end=36)
        self.assertEqual(ru.problems(ans, clips), [])

    def test_a_part_that_misses_is_moved_onto_the_moment(self):
        clips = [{"streamer": w, "dur": 60.0, "seen": 30.0} for w in "abc"]
        clips[1]["seen"] = 2.0
        clips[2]["seen"] = 59.0
        ans = {"line": "It went wrong for all of them 😭", "parts": [
            {"clip": 0, "start": 2, "end": 10},
            {"clip": 1, "start": 40, "end": 48},
            {"clip": 2, "start": 2, "end": 10}]}
        self.assertTrue(ru.problems(ans, clips))
        got = ru.onto_moment(ans, clips)
        self.assertEqual(ru.problems(got, clips), [])
        for p, c in zip(got["parts"], clips):
            self.assertAlmostEqual(p["end"] - p["start"], 8.0)
            self.assertLessEqual(p["start"], c["seen"])
            self.assertGreaterEqual(p["end"], min(c["seen"] + 1, 60.0))
            self.assertGreaterEqual(p["start"], 0)
            self.assertLessEqual(p["end"], 60.0)
        self.assertEqual(ans["parts"][0]["start"], 2)

    def test_a_part_that_holds_its_moment_is_left_alone(self):
        clips = [{"streamer": "a", "dur": 60.0, "seen": 30.0},
                 {"streamer": "b", "dur": 60.0}]
        ans = {"line": "x", "parts": [{"clip": 0, "start": 26, "end": 34},
                                      {"clip": 1, "start": 2, "end": 10},
                                      {"clip": 9, "start": 1, "end": 2},
                                      {"clip": 0}]}
        self.assertEqual(ru.onto_moment(ans, clips), ans)
        self.assertEqual(ru.onto_moment("no", clips), "no")

    def test_the_planner_is_told_where_it_is_seen(self):
        from third_capture import author
        seen = []
        old = (author._call_claude, author._call_text_fallback)
        author._call_claude = lambda u, s, **k: seen.append(u)
        author._call_text_fallback = lambda *a, **k: None
        try:
            ru.author_plan("w", [{"streamer": "a", "dur": 30, "title": "t",
                                  "words": [], "seen": 12.0}])
        finally:
            author._call_claude, author._call_text_fallback = old
        self.assertIn("SEEN AT ABOUT 12s", seen[0])

    def test_the_maker_screens_before_it_listens(self):
        src = Path(ru.__file__).read_text()
        src = src[src.index("def make("):]
        self.assertLess(src.index("screen("), src.index("transcribe(Path"))
        self.assertLess(src.index("transcribe(Path"),
                        src.index("author_plan("))


class ThePlannerIsToldWhereItGetsLoud(unittest.TestCase):
    """The planner reads words and cannot see: it cut the talk before
    and after the falls (dry run 50664799353)."""

    def test_the_seconds_that_stand_out_are_found(self):
        lv = [1.0] * 30
        lv[7], lv[8], lv[20] = 9.0, 8.0, 5.0
        self.assertEqual(ru.loudest(lv), [7.0, 20.0])

    def test_an_even_clip_has_none(self):
        self.assertEqual(ru.loudest([1.0, 1.1, 0.9, 1.2] * 5), [])
        self.assertEqual(ru.loudest([1.0, 9.0]), [])

    def test_the_planner_reads_them(self):
        from third_capture import author
        seen = []
        old = (author._call_claude, author._call_text_fallback)
        author._call_claude = lambda u, s, **k: seen.append(u)
        author._call_text_fallback = lambda *a, **k: None
        try:
            ru.author_plan("w", [{"streamer": "a", "dur": 30, "title": "t",
                                  "words": [], "loud": [7.0, 20.0]}])
        finally:
            author._call_claude, author._call_text_fallback = old
        self.assertIn("loudest at 7s, 20s", seen[0])


class TheFinderReadsMoreThanTitles(unittest.TestCase):
    """Five dry runs on 12-20: every event proposed from titles alone
    ("a", "LMAO") carried desk streams and game clips as a ski trip."""

    def test_the_category_and_what_was_seen_are_on_the_line(self):
        line = ru.catalogue([{"streamer": "adapt", "created": 0.0,
                              "views": 5, "title": "a", "game": "IRL",
                              "evidence": "saw: a man falls off a board"}],
                            3600.0)
        self.assertIn("[IRL] a | saw: a man falls off a board", line)

    def test_a_clip_nobody_knows_more_about_reads_as_before(self):
        line = ru.catalogue([{"streamer": "adapt", "created": 0.0,
                              "views": 5, "title": "LMAO"}], 3600.0)
        self.assertTrue(line.endswith("5v LMAO"))

    def test_the_run_hands_both_over(self):
        src = (Path(__file__).resolve().parent.parent / "scripts"
               / "run_third.py").read_text()
        src = src[src.index("def _roundup_sample("):]
        src = src[:src.index("\ndef ", 10)]
        self.assertIn('"game":', src)
        self.assertIn('"evidence":', src)


class TwoStreamsOfOneCameraAreOneSeat(unittest.TestCase):
    """Sample 12-20: two streamers on the same trip carried the SAME
    camera feed, so a "third streamer" was the second one again."""

    def _frames(self, seed, n=20):
        import numpy as np
        a = np.random.default_rng(seed).random((n, 32 * 18)).astype("float32")
        a -= a.mean(1, keepdims=True)
        a /= a.std(1, keepdims=True) + 1e-6
        return a

    def test_the_same_picture_is_measured(self):
        a = self._frames(1)
        self.assertGreater(ru.shared(a[4:14], a), 0.9)
        self.assertEqual(ru.shared(a, self._frames(2)), 0.0)
        self.assertEqual(ru.shared(None, a), 0.0)

    def test_the_more_watched_copy_is_kept_and_order_is_not_changed(self):
        t = {"a": self._frames(1), "b": self._frames(1)[3:],
             "c": self._frames(3), "d": self._frames(4)}
        clips = [{"path": k, "streamer": k, "views": v}
                 for k, v in (("a", 5), ("b", 90), ("c", 7), ("d", 1))]
        kept = ru.one_seat_each(clips, thumbs=lambda p: t[p])
        self.assertEqual([c["path"] for c in kept], ["b", "c", "d"])

    def test_a_clip_that_cannot_be_read_is_kept(self):
        clips = [{"path": k, "streamer": k, "views": 1} for k in "abc"]
        self.assertEqual(len(ru.one_seat_each(clips, thumbs=lambda p: None)), 3)

    def test_the_maker_asks_before_it_counts_streamers(self):
        src = ast.get_source_segment(
            Path(ru.__file__).read_text(),
            next(n for n in ast.parse(Path(ru.__file__).read_text()).body
                 if isinstance(n, ast.FunctionDef) and n.name == "make"))
        self.assertLess(src.index("one_seat_each("),
                        src.index("event_problems("))


class ThePictureKeepsItsSubject(unittest.TestCase):
    def test_a_wide_shot_is_cropped_to_where_it_moves(self):
        energy = [0.0] * 1920
        for i in range(1300, 1500):
            energy[i] = 5.0
        x, y, w, h = ru.window({"sw": 1920, "sh": 1080, "subjects": [],
                                "col_energy": energy})
        self.assertAlmostEqual(w / h, 9 / 16, delta=0.01)
        self.assertTrue(x <= 1300 and x + w >= 1500)

    def test_a_chat_box_at_the_edge_does_not_pull_the_crop(self):
        energy = [0.0] * 1920
        for i in range(1800, 1920):
            energy[i] = 50.0
        x, _, w, _ = ru.window({"sw": 1920, "sh": 1080, "subjects": [],
                                "col_energy": energy})
        self.assertAlmostEqual(x + w / 2, 960, delta=8)

    def test_a_picture_nobody_read_is_the_middle(self):
        x, y, w, h = ru.window(None, 1920, 1080)
        self.assertAlmostEqual(x + w / 2, 960, delta=2)
        self.assertEqual(h, 1080)


class AFacecamStreamIsStackedNotCropped(unittest.TestCase):
    STACK = {"top": [300, 40, 1200, 1000], "bottom": [0, 700, 560, 380],
             "top_h": 900}

    def test_a_stack_draws_both_panels_at_any_size(self):
        from third_capture import hard_edit
        for w, h in ((ru.W, ru.H), (180, 320), (270, 480)):
            vf = ru.picture(self.STACK, w, h)
            self.assertIn("crop=1200:1000:300:40", vf)
            self.assertIn("crop=560:380:0:700", vf)
            self.assertIn("vstack", vf)
            top = int(round(900 * h / ru.H)) // 2 * 2
            self.assertIn(f"scale={w}:{top}", vf)
            self.assertIn(f"scale={w}:{h - top}", vf)
        self.assertEqual(ru.picture([4, 0, 606, 1080]),
                         f"crop=606:1080:4:0,scale={ru.W}:{ru.H},setsar=1")
        self.assertEqual(ru.words_y(self.STACK), 900)
        self.assertEqual(ru.words_y([0, 0, 2, 2]), ru.WORDS_Y)
        self.assertEqual(ru.line_y([{"crop": self.STACK}]),
                         hard_edit.LINE_Y)
        self.assertEqual(ru.line_y([{"crop": [0, 0, 2, 2]}]), ru.LINE_Y)

    def test_a_face_beside_a_game_is_framed_as_a_stack(self):
        from third_capture import hard_edit
        old = hard_edit.crops
        hard_edit.crops = lambda an: {"top": [1, 2, 30, 40],
                                      "bottom": [5, 6, 70, 80],
                                      "lead": [9.0, 9.0, 9.0]}
        try:
            got = ru.frame({"sw": 1920, "sh": 1080, "subjects": []})
        finally:
            hard_edit.crops = old
        self.assertEqual(got["top"], [1, 2, 30, 40])
        self.assertEqual(got["bottom"], [5, 6, 70, 80])
        self.assertEqual(got["top_h"], hard_edit.TOP_H)

    def test_no_facecam_is_one_window(self):
        got = ru.frame({"sw": 1920, "sh": 1080, "subjects": [],
                        "col_energy": []})
        self.assertEqual(len(got), 4)

    def test_every_drawing_of_a_part_goes_through_the_one_picture(self):
        src = Path(ru.__file__).read_text()
        for fn in ("def render(", "def sheet(", "def strip("):
            body = src[src.index(fn):]
            body = body[:body.index("\ndef ", 10)]
            self.assertIn("picture(", body, fn)
            self.assertNotIn("crop={w}", body, fn)


class ADryRunMakesMoreThanOneRoundup(unittest.TestCase):
    def test_the_sample_goes_on_to_the_next_event(self):
        src = (REPO / "scripts" / "run_third.py").read_text()
        src = src[src.index("def _roundup_sample("):]
        src = src[:src.index("\ndef main(")]
        self.assertIn("roundup.SAMPLES", src)
        self.assertNotIn("return led", src)
        self.assertGreaterEqual(ru.SAMPLES, 2)

    def test_the_finder_is_asked_for_as_many_events_as_are_kept(self):
        self.assertIn(f"at most {ru.EVENTS} events", ru.FIND_SYSTEM)


class TheRegistrySaysWhenARoundupIsMade(unittest.TestCase):
    def test_it_is_a_sample_and_only_on_a_dry_run(self):
        self.assertEqual(channel_registry.roundup("third"), "sample")
        self.assertTrue(channel_registry.roundup_now("third", True))
        self.assertFalse(channel_registry.roundup_now("third", False))

    def test_a_state_nobody_defined_is_off(self):
        reg = {"channels": {"third": {"formats": {"clip": {
            "state": "active", "roundup": {"state": "on"}}}}}}
        try:
            got = channel_registry.roundup("third", reg=reg)
        except Exception:  # noqa: BLE001
            got = "off"
        self.assertEqual(got, "off")

    def test_the_run_asks_the_registry_and_the_sample_never_uploads(self):
        tree = ast.parse((REPO / "scripts" / "run_third.py").read_text())
        calls = {(getattr(c.func.value, "id", ""), c.func.attr)
                 for c in ast.walk(tree) if isinstance(c, ast.Call)
                 and isinstance(c.func, ast.Attribute)}
        self.assertIn(("channel_registry", "roundup_now"), calls)
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef)
                  and n.name == "_roundup_sample")
        inner = {(getattr(c.func.value, "id", ""), c.func.attr)
                 for c in ast.walk(fn) if isinstance(c, ast.Call)
                 and isinstance(c.func, ast.Attribute)}
        self.assertIn(("roundup", "make"), inner)
        self.assertFalse({a for _, a in inner} & {"upload", "_save_log",
                                                  "claim"})


if __name__ == "__main__":
    unittest.main()
