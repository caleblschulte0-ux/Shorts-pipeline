"""THE TAKE IS AN OPINION, READ TWICE, AND ITS CLOSE HAS A HOME.

Dry run sports.yml 49483016611 (2026-12-16), the first with takes voiced
on most cuts. What they said:

  * "Bengals on the brink, Lawrence's sack decides the game", over the
    first second: the ending, given away. Two more the same.
  * "Ted Williams sees teenage Mike Piazza crushing pitches, future
    greatness looming": a description of the picture, the one thing
    YouTube says does not count as original.
  * "Curry's cold streak could flip the game": untrue (he was hot).
  * closes like "Lawrence proved the defense can win championships":
    poster slogans nobody could disagree with.
  * all of them written after the Claude brain ran out mid-run, by a
    fallback text model, and read by nobody.
  * the closing line dropped on nine of about sixteen takes: "no footage
    of 'Tom Brady' was found" (the finder's converters time out from the
    runner, and its check had no brain).
  * "names 'hara', which neither the post title nor the transcript
    does", three drafts, of a post titled with Jamie O'Hara.

So: the open is the question or the stakes and never the ending, the
close is an opinion; a SECOND call reads every draft and code decides
from its four answers; whoever writes, the same checks apply, and an
unchecked take is not spoken; the close lives on footage after the
payoff, else on seconds of the SAME video the cut does not show
(measured: never a frame the cut shows, never black, frozen or held),
else on checked b-roll, else nowhere, and the ledger says which.
"""
from __future__ import annotations

import inspect
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from shared import channel_registry as reg            # noqa: E402
from third_capture import take                        # noqa: E402

CFG = dict(reg.take("trending", "sports_moment"), state="on")
FF = shutil.which("ffmpeg")

TITLE = "Trevor Lawrence on the Jaguars defense after the Bengals game"
SAID = ("everybody keeps telling me this offense cannot be stopped. well "
        "our defense had something to say about that tonight. they got "
        "home when it mattered and that is the whole game.")
PAYOFF = "they got home when it mattered and that is the whole game."
POST = {"post_title": TITLE, "who": "Trevor Lawrence", "sub": "nfl",
        "permalink": "/r/nfl/lawrence"}
OPEN = "everybody calls this offense unstoppable and nobody asked the defense."
CLOSE = "giving the defense the credit is why that locker room follows him."
SPOILER = "the defense got home when it mattered and won the whole game."
SLOGAN = "that is proof defense still wins games when it matters the most."


def verdict(**over):
    v = {"open_reveals_payoff": False, "describes_screen": False,
         "untrue": False, "close_is_opinion": True, "why": ""}
    v.update(over)
    return v


def passes(user, system, wrote=""):
    return verdict(), "reader"


class _Fresh(unittest.TestCase):
    def setUp(self):
        take._WRITTEN.clear()

    def tearDown(self):
        take._WRITTEN.clear()


class ANameWithAnApostropheIsStillAName(unittest.TestCase):
    """"no take: refused: open: names 'hara'"."""

    def _bad(self, title, opened, close):
        return take.problems({"open": opened, "close": close}, title=title,
                             transcript="i am telling you this is a joke.",
                             cfg=CFG)

    def test_ohara_dangelo_and_a_double_barrel(self):
        for title, name in (
                ("Jamie O'Hara goes off on the panel", "O'Hara"),
                ("Jamie O’Hara goes off on the panel", "O'Hara"),
                ("Jamie O'Hara goes off on the panel", "O’Hara"),
                ("D'Angelo Russell answers the trade talk", "D'Angelo"),
                ("Shai Gilgeous-Alexander on the award",
                 "Gilgeous-Alexander")):
            with self.subTest(title=title, name=name):
                bad = self._bad(
                    title, f"{name} has been waiting all season to say it.",
                    f"nobody on that panel has earned it the way {name} "
                    "has.")
                self.assertEqual(bad, [])

    def test_a_name_the_post_never_says_is_still_refused(self):
        bad = self._bad("Jamie O'Hara goes off on the panel",
                        "O'Neal has been waiting all season to say it.",
                        "nobody on that panel has earned it the way he has.")
        self.assertTrue(any("'neal'" in b for b in bad), bad)


class ThePromptAsksForAQuestionAndAnOpinion(unittest.TestCase):
    def test_the_writer_is_told_the_open_never_gives_away_the_ending(self):
        s = take.SYSTEM
        self.assertIn("NEVER GIVES AWAY THE ENDING", s)
        self.assertIn("play-by-play", s)
        self.assertIn("could type \"nah\" under", s)
        for kind in ("JUDGMENT", "COMPARISON", "PREDICTION",
                     "ABOUT THE PERSON"):
            self.assertIn(kind, s)
        self.assertIn("HOW THE GOOD ONES SOUND", s)
        self.assertIn("HOW THE BAD ONES SOUND", s)

    def test_the_examples_are_shapes_not_the_runs_own_names(self):
        for text in (take.SYSTEM, take.CHECK_SYSTEM):
            for name in ("Lawrence", "Bengals", "Brady", "LeBron", "Piazza",
                         "Curry", "Tottenham", "76ers"):
                self.assertNotIn(name, text)

    def test_the_writer_is_shown_the_payoff_it_may_not_give_away(self):
        seen = {}
        take.write(dict(POST, permalink="/p"), SAID,
                   lambda u, s: seen.update(u=u) or None, payoff=PAYOFF,
                   cfg=CFG)
        take._WRITTEN.clear()
        self.assertIn(PAYOFF, seen["u"])
        self.assertIn("NEVER gives it away", seen["u"])

    def test_filler_the_run_spoke_is_refused_in_code(self):
        for opened in ("this is where it turns, the stakes are massive.",
                       "he was this good at sixteen, future greatness "
                       "looming."):
            bad = take.problems({"open": opened, "close": CLOSE},
                                title=TITLE, transcript=SAID, cfg=CFG)
            self.assertTrue(any("any video could carry" in b for b in bad),
                            (opened, bad))


class TheSecondReadDecides(_Fresh):
    def test_every_question_names_a_key_the_reader_is_asked_for(self):
        self.assertEqual(len(take.VERDICT), 4)
        for key, want, say in take.VERDICT:
            self.assertIn(f'"{key}"', take.CHECK_SYSTEM)
            self.assertIsInstance(want, bool)
            self.assertTrue(say)

    def test_each_wrong_answer_refuses_and_says_which(self):
        self.assertEqual(take.verdict_problems(verdict()), [])
        for key, want, say in take.VERDICT:
            bad = take.verdict_problems(verdict(**{key: not want}))
            self.assertEqual(len(bad), 1, key)
            self.assertIn(say, bad[0])

    def test_half_an_answer_is_no_answer(self):
        for v in (None, "yes", {}, {"open_reveals_payoff": False},
                  verdict(untrue="no"), verdict(close_is_opinion=None),
                  {"open": OPEN, "close": CLOSE}):
            self.assertIsNone(take.verdict_problems(v), v)

    def test_the_reader_sees_the_title_the_words_the_payoff_and_both_lines(
            self):
        seen = {}

        def judge(user, system, wrote=""):
            seen.update(u=user, s=system)
            return verdict()
        take.write(POST, SAID, lambda u, s: {"open": OPEN, "close": CLOSE},
                   payoff=PAYOFF, cfg=CFG, judge=judge)
        self.assertIs(seen["s"], take.CHECK_SYSTEM)
        for part in (TITLE, SAID, PAYOFF, OPEN, CLOSE):
            self.assertIn(part, seen["u"])

    def test_an_open_that_gives_the_ending_away_goes_back_with_its_reason(
            self):
        asks, reads = [], []
        drafts = [{"open": SPOILER, "close": CLOSE},
                  {"open": OPEN, "close": CLOSE}]

        def brain(user, system):
            asks.append(user)
            return drafts[len(asks) - 1]

        def judge(user, system, wrote=""):
            reads.append(user)
            return verdict(open_reveals_payoff=SPOILER in user,
                           why="the open says who wins")
        got, why = take.write(POST, SAID, brain, payoff=PAYOFF, cfg=CFG,
                              judge=judge)
        self.assertEqual(why, "")
        self.assertEqual(got["open"], take._tidy(OPEN))
        self.assertEqual(len(asks), 2)
        self.assertEqual(len(reads), 2)
        self.assertIn("A SECOND READER THREW YOUR LAST DRAFT AWAY", asks[1])
        self.assertIn("gives away the ending", asks[1])
        self.assertIn("the open says who wins", asks[1])

    def test_no_draft_that_passes_is_no_take_and_the_why_says_so(self):
        asks = []
        got, why = take.write(
            POST, SAID,
            lambda u, s: asks.append(1) or {"open": OPEN, "close": SLOGAN},
            payoff=PAYOFF, cfg=CFG,
            judge=lambda u, s, w="": verdict(close_is_opinion=False))
        self.assertIsNone(got)
        self.assertTrue(why.startswith("refused by the second read"), why)
        self.assertIn("not an opinion", why)
        self.assertEqual(len(asks), CFG["tries"])

    def test_a_description_or_an_untruth_is_refused_too(self):
        for key in ("describes_screen", "untrue"):
            take._WRITTEN.clear()
            got, why = take.write(
                POST, SAID, lambda u, s: {"open": OPEN, "close": CLOSE},
                payoff=PAYOFF, cfg=dict(CFG, tries=1),
                judge=lambda u, s, w="", k=key: verdict(**{k: True}))
            self.assertIsNone(got, key)
            self.assertIn("second read", why)

    def test_an_unchecked_take_is_not_spoken(self):
        """No reader given, a reader that fails, one that does not
        answer, one that half answers: no take, asked once."""
        def boom(user, system, wrote=""):
            raise RuntimeError("down")
        for judge in (None, boom, lambda u, s, w="": None,
                      lambda u, s, w="": (None, ""),
                      lambda u, s, w="": {"close_is_opinion": True}):
            take._WRITTEN.clear()
            asks = []
            got, why = take.write(
                POST, SAID,
                lambda u, s: asks.append(1) or {"open": OPEN,
                                                "close": CLOSE},
                payoff=PAYOFF, cfg=CFG, judge=judge)
            self.assertIsNone(got)
            self.assertTrue(why.startswith("not checked"), why)
            self.assertIn("an unchecked take is not spoken", why)
            self.assertEqual(len(asks), 1)      # no draft is better checked


class WhoeverWritesTheSameChecksApply(_Fresh):
    def _write(self, wrote, reader):
        return take.write(
            POST, SAID, lambda u, s: {"open": OPEN, "close": CLOSE},
            payoff=PAYOFF, cfg=CFG, by=lambda: wrote,
            judge=lambda u, s, w="": (verdict(), reader))

    def test_a_fallback_model_does_not_read_its_own_lines(self):
        got, why = self._write("groq", "groq")
        self.assertIsNone(got)
        self.assertTrue(why.startswith("not checked"), why)
        self.assertIn("the one that wrote it", why)
        self.assertIn("groq", why)

    def test_a_different_model_may_and_the_take_says_who(self):
        got, why = self._write("groq", "gemini")
        self.assertEqual(why, "")
        self.assertEqual(got["by"], {"wrote": "groq", "checked": "gemini"})

    def test_the_strong_brain_reads_its_own_in_a_second_call(self):
        got, why = self._write(take.STRONG, take.STRONG)
        self.assertEqual(why, "")
        self.assertEqual(got["by"]["checked"], take.STRONG)

    def test_the_reader_is_told_who_wrote(self):
        told = []

        def judge(user, system, wrote=""):
            told.append(wrote)
            return verdict(), "gemini"
        take.write(POST, SAID, lambda u, s: {"open": OPEN, "close": CLOSE},
                   payoff=PAYOFF, cfg=CFG, by=lambda: "groq", judge=judge)
        self.assertEqual(told, ["groq"])

    def test_who_wrote_and_who_read_reach_the_ledger(self):
        got, _why = self._write("groq", "gemini")
        with tempfile.TemporaryDirectory() as td:
            lines = take.draft_lines(got, CFG, Path(td))
            edit = take.make_room({"cut": {"start": 0.0, "end": 12.0}},
                                  [{"w": "a.", "s": 1.0, "e": 9.0}], 30.0,
                                  lines)
            p = take.plan(edit["take"], 20.0, 0.0, CFG)
        self.assertEqual(p["by"], {"wrote": "groq", "checked": "gemini"})
        p["lines"] = [dict(ln, wav="x") for ln in p["lines"]]
        self.assertEqual(take.summary(p)["by"]["wrote"], "groq")


class TheSportsRunReadsEveryTakeTwice(unittest.TestCase):
    def setUp(self):
        import sports_samples as ss
        from third_capture import author
        self.ss, self.author = ss, author
        self.old = (author._call_claude, author._call_groq,
                    author._call_gemini, author._call_text_fallback)
        self.asked = []

    def tearDown(self):
        a = self.author
        (a._call_claude, a._call_groq, a._call_gemini,
         a._call_text_fallback) = self.old

    def _backends(self, claude=None, groq=None, gemini=None):
        a = self.author
        a._call_claude = lambda u, system="", **k: (
            self.asked.append("claude") or claude)
        a._call_groq = lambda u, system="": (
            self.asked.append("groq") or groq)
        a._call_gemini = lambda u, system="", **k: (
            self.asked.append("gemini") or gemini)

    def test_the_writer_says_which_backend_answered(self):
        self._backends(claude={"open": "x"})
        self.ss._brain("u", "s")
        self.assertEqual(self.ss._LAST_BRAIN["by"], "claude")
        self._backends()
        a = self.author

        def fallback(u, system="", tag=""):
            a._LAST_FALLBACK["provider"] = "groq"
            return {"open": "x"}
        a._call_text_fallback = fallback
        self.ss._brain("u", "s")
        self.assertEqual(self.ss._LAST_BRAIN["by"], "groq")
        a._call_text_fallback = lambda u, system="", tag="": None
        self.assertIsNone(self.ss._brain("u", "s"))
        self.assertEqual(self.ss._LAST_BRAIN["by"], "")

    def test_the_strong_brain_reads_when_it_answers(self):
        self._backends(claude=verdict(), groq=verdict(), gemini=verdict())
        self.assertEqual(self.ss._take_judge("u", "s", "groq"),
                         (verdict(), "claude"))
        self.assertEqual(self.asked, ["claude"])

    def test_out_of_budget_a_fallback_reads_but_never_the_one_that_wrote(
            self):
        self._backends(groq=verdict(), gemini=verdict())
        self.assertEqual(self.ss._take_judge("u", "s", "groq")[1], "gemini")
        self.assertNotIn("groq", self.asked)
        self.asked.clear()
        self.assertEqual(self.ss._take_judge("u", "s", "gemini")[1], "groq")
        self.assertNotIn("gemini", self.asked)

    def test_nobody_left_to_read_is_nobody(self):
        self._backends(groq=verdict())
        self.assertEqual(self.ss._take_judge("u", "s", "groq"), (None, ""))

    def test_add_take_hands_the_writer_its_reader(self):
        src = inspect.getsource(self.ss.add_take)
        self.assertIn("judge=_take_judge", src)
        self.assertIn("_LAST_BRAIN", src)

    def test_with_no_reader_the_cut_is_made_without_a_take(self):
        ss = self.ss
        old = (ss._brain, ss._take_judge, take.config)
        ss._brain = lambda u, s: {"open": OPEN, "close": CLOSE}
        ss._take_judge = lambda u, s, w="": (None, "")
        take.config = lambda r=None: dict(CFG)
        take.set_run(publishing=False)
        take._WRITTEN.clear()
        try:
            words = [{"w": w, "s": 1.0 + i * 0.3, "e": 1.25 + i * 0.3}
                     for i, w in enumerate(SAID.split())]
            with tempfile.TemporaryDirectory() as td:
                edit = {"cut": {"start": 0.0, "end": 12.0}}
                note = ss.add_take(dict(POST, permalink="/r/nfl/none"),
                                   edit, words, 30.0, Path(td))
            self.assertTrue(note.startswith("not checked"), note)
            self.assertNotIn("take", edit)
        finally:
            ss._brain, ss._take_judge, take.config = old
            take.set_run(publishing=True)
            take._WRITTEN.clear()


# --------------------------------------------------------------------------
# Somewhere reliable to live.
# --------------------------------------------------------------------------
class WhatTheCutDoesNotShow(unittest.TestCase):
    def test_the_gaps_are_clear_of_everything_shown(self):
        m = take.OWN_MARGIN_S
        self.assertEqual(take.own_gaps([[10, 25]], 40),
                         [(25 + m, 40.0), (0.0, 10 - m)])
        # never past the broadcast's own card
        self.assertEqual(take.own_gaps([[10, 25]], 40, 27)[0],
                         (25 + m, 27.0))
        # a spliced cut: between its spans, and before the first
        self.assertEqual(take.own_gaps([[20, 30], [4, 8]]),
                         [(0.0, 4 - m), (8 + m, 20 - m)])
        self.assertEqual(take.own_gaps([[0, 30]], 30), [])
        self.assertEqual(take.own_gaps([], 30), [])

    def test_the_homes_are_named_in_the_order_they_are_tried(self):
        self.assertEqual(take.CLOSE_HOMES, ("after_payoff", "own_footage",
                                            "broll", "none"))


def _lines(td, by=None):
    return take.draft_lines({"open": take._tidy(OPEN),
                             "close": take._tidy(CLOSE)}, CFG, Path(td))


class RoomIsLookedForInTheVideoItself(unittest.TestCase):
    """A source that ends on its payoff, and nobody to find footage of."""
    WORDS = [{"w": "home.", "s": 12.0, "e": 29.8}]

    def _room(self, cut, tail=None, **edit):
        with tempfile.TemporaryDirectory() as td:
            return take.make_room(dict(edit, cut=cut), self.WORDS, 30.0,
                                  _lines(td), tail=tail)["take"]

    def test_seconds_before_the_cut_are_somewhere_to_live(self):
        spec = self._room({"start": 12.0, "end": 30.0})
        self.assertNotIn("close_skipped", spec)
        self.assertTrue(spec["close_on"]["own"])
        self.assertEqual(spec["close_on"]["who"], "")

    def test_a_cut_that_shows_its_whole_source_has_none(self):
        spec = self._room({"start": 0.0, "end": 30.0})
        self.assertIn("close_skipped", spec)
        self.assertNotIn("close_on", spec)

    def test_with_somebody_named_both_are_carried_own_first(self):
        spec = self._room({"start": 12.0, "end": 30.0},
                          tail={"who": "Trevor Lawrence"})
        self.assertTrue(spec["close_on"]["own"])
        self.assertEqual(spec["close_on"]["who"], "Trevor Lawrence")
        spec = self._room({"start": 0.0, "end": 30.0},
                          tail={"who": "Trevor Lawrence"})
        self.assertFalse(spec["close_on"]["own"])

    def test_a_spliced_cut_reads_the_gap_between_its_spans(self):
        spec = self._room({"start": 0.0, "end": 30.0},
                          spliced={"spans": [[2.0, 8.0], [40.0, 64.0]]})
        self.assertTrue(spec["close_on"]["own"])

    def test_the_plan_carries_it_to_the_editor(self):
        spec = self._room({"start": 12.0, "end": 30.0})
        p = take.plan(spec, 18.0, 12.0, CFG)
        self.assertTrue(p["tail"]["own"])


def _clip(out: Path, secs: float, size: str = "640x360", hz: int = 440,
          src: str = "testsrc2", sound: bool = True):
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
           f"{src}{':' if '=' in src else '='}s={size}:r=30:d={secs}"]
    if sound:
        cmd += ["-f", "lavfi", "-i", f"sine=f={hz}:d={secs}"]
    subprocess.run(cmd + ["-c:v", "libx264", "-preset", "ultrafast",
                          "-pix_fmt", "yuv420p"]
                   + (["-c:a", "aac"] if sound else []) + [str(out)],
                   check=True)


def _joined(out: Path, parts: list[Path]):
    """`parts` end to end, one file."""
    ins, tags = [], ""
    for i, p in enumerate(parts):
        ins += ["-i", str(p)]
        tags += f"[{i}:v][{i}:a]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex",
                    f"{tags}concat=n={len(parts)}:v=1:a=1[v][a]", "-map",
                    "[v]", "-map", "[a]", "-c:v", "libx264", "-preset",
                    "ultrafast", "-pix_fmt", "yuv420p", "-r", "30", "-c:a",
                    "aac", str(out)], check=True)


@unittest.skipUnless(FF, "needs ffmpeg")
class ItsOwnFootageIsMeasured(unittest.TestCase):
    NEED, LEAST = 4.0, 3.5

    def setUp(self):
        self.td = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def _own(self, src, shown, **kw):
        return take.own_footage({"path": str(src), "shown": shown, **kw},
                                self.NEED, self.LEAST, self.td / "w")

    def test_moving_footage_the_cut_does_not_show_is_taken(self):
        src = self.td / "src.mp4"
        _clip(src, 24.0)
        got, why = self._own(src, [[10.0, 24.0]], dur=24.0)
        self.assertEqual(why, "")
        self.assertTrue(got["own"] and got["sound"])
        self.assertAlmostEqual(got["secs"], self.NEED, delta=0.2)
        # NEVER A FRAME THE CUT SHOWS
        self.assertLessEqual(got["from_s"] + got["secs"],
                             10.0 - take.OWN_MARGIN_S + 0.01)
        # ...and the nearest such seconds to the cut
        self.assertGreaterEqual(got["from_s"], 10.0 - take.OWN_MARGIN_S
                                - self.NEED - 0.51)
        self.assertAlmostEqual(take._media_secs(Path(got["path"])),
                               self.NEED, delta=0.2)
        self.assertGreater(take.moving(Path(got["path"])), take.OWN_MOVING)

    def test_after_the_cut_is_taken_first_and_never_past_the_card(self):
        src = self.td / "src.mp4"
        _clip(src, 24.0)
        got, _why = self._own(src, [[6.0, 14.0]], dur=24.0)
        self.assertGreaterEqual(got["from_s"], 14.0 + take.OWN_MARGIN_S)
        got, _why = self._own(src, [[6.0, 14.0]], dur=24.0, card_at=16.0)
        self.assertLess(got["from_s"], 6.0)         # the card is not footage
        got, _why = self._own(src, [[6.0, 14.0]], after=False)
        self.assertLess(got["from_s"], 6.0)

    def test_black_is_refused(self):
        a, b, src = (self.td / n for n in ("a.mp4", "b.mp4", "src.mp4"))
        _clip(a, 8.0, src="color=c=black")
        _clip(b, 10.0)
        _joined(src, [a, b])
        got, why = self._own(src, [[8.0, 18.0]], dur=18.0)
        self.assertIsNone(got)
        self.assertIn("black or a frozen frame", why)

    def test_a_frozen_frame_or_a_card_is_refused(self):
        a, b, src = (self.td / n for n in ("a.mp4", "b.mp4", "src.mp4"))
        _clip(a, 8.0, src="smptebars")              # a card: nothing moves
        _clip(b, 10.0)
        _joined(src, [a, b])
        got, why = self._own(src, [[8.0, 18.0]], dur=18.0)
        self.assertIsNone(got)
        self.assertTrue("frozen" in why or "held" in why, why)

    def test_the_live_part_of_a_gap_is_found_past_its_dead_part(self):
        a, b, c, src = (self.td / n for n in ("a.mp4", "b.mp4", "c.mp4",
                                              "src.mp4"))
        _clip(a, 6.0)                               # moving
        _clip(b, 3.0, src="color=c=black")          # then black
        _clip(c, 10.0)                              # then the cut
        _joined(src, [a, b, c])
        got, why = self._own(src, [[9.0, 19.0]], dur=19.0)
        self.assertEqual(why, "")
        self.assertLessEqual(got["from_s"] + got["secs"], 6.1)

    def test_a_cut_that_shows_everything_has_nothing(self):
        src = self.td / "src.mp4"
        _clip(src, 12.0)
        got, why = self._own(src, [[0.0, 12.0]], dur=12.0)
        self.assertIsNone(got)
        self.assertIn("unshown", why)

    def test_repeated_frames_are_not_motion(self):
        """Slow motion made by repeating frames, or a held frame."""
        fast, slow = self.td / "fast.mp4", self.td / "slow.mp4"
        _clip(fast, 4.0)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=s=640x360:r=10:d=4", "-vf", "fps=30",
                        "-c:v", "libx264", "-preset", "ultrafast", "-qp",
                        "0", "-pix_fmt", "yuv420p", str(slow)], check=True)
        self.assertGreater(take.moving(fast), take.OWN_MOVING)
        self.assertLess(take.moving(slow), take.OWN_MOVING)
        self.assertEqual(take.moving(self.td / "missing.mp4"), 0.0)


def _tone(out: Path, secs: float):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-t",
                    f"{secs}", "-i", f"sine=f=900:d={secs}", "-ar", "24000",
                    "-ac", "1", str(out)], check=True)


def _loud(path: Path, a: float, b: float) -> float:
    """Mean volume (dB) of `path` between two seconds."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-ss", f"{a}", "-t",
                        f"{b - a}", "-i", str(path), "-vn", "-af",
                        "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True)
    import re
    m = re.search(r"mean_volume:\s*(-?[\d.]+)", r.stderr)
    return float(m.group(1)) if m else -99.0


@unittest.skipUnless(FF, "needs ffmpeg")
class TheCloseGoesOverItsOwnVideoBeforeAnyFinder(unittest.TestCase):
    def setUp(self):
        from funnel import find_footage
        from third_capture import cut_in
        self.ff, self.ci = find_footage, cut_in
        self.old = (find_footage.any_play, cut_in.verify)
        self.td = Path(tempfile.mkdtemp())
        self.src = self.td / "src.mp4"
        _clip(self.src, 24.0, hz=300)
        self.clip = self.td / "clip.mp4"             # the rendered cut
        _clip(self.clip, 6.0, size="1080x1920")
        self.secs = 3.2
        _tone(self.td / "c.wav", self.secs)
        self.p = {"lines": [], "colour": "#FF7A1A", "duck_db": -14,
                  "tail": {"name": "close", "text": take._tidy(CLOSE),
                           "wav": str(self.td / "c.wav"), "secs": self.secs,
                           "who": "Trevor Lawrence", "team": "",
                           "sport": "", "title": TITLE, "own": True}}
        self.asked = []
        find_footage.any_play = lambda who, **kw: (
            self.asked.append(who) or None)
        cut_in.verify = lambda *a, **k: self.fail("nothing to verify")
        self.source = {"path": str(self.src), "shown": [[12.0, 24.0]],
                       "dur": 24.0}

    def tearDown(self):
        self.ff.any_play, self.ci.verify = self.old
        shutil.rmtree(self.td, ignore_errors=True)

    def _tail(self, **kw):
        line, why = take.tail(self.clip, self.p, self.td / "w", w=1080,
                              h=1920, title=TITLE, **kw)
        if line is None and "would not join" in why:
            self.skipTest(f"this ffmpeg cannot join here: {why}")
        return line, why

    def test_it_plays_over_seconds_the_cut_does_not_show(self):
        line, why = self._tail(source=self.source)
        self.assertEqual(why, "")
        self.assertEqual(self.asked, [])             # no finder, no brain
        self.assertEqual(line["home"], "own_footage")
        self.assertIn("does not show", line["over"])
        need = take.GAP_S + self.secs + take.END_PAD_S
        self.assertAlmostEqual(take._media_secs(self.clip), 6.0 + need,
                               delta=0.3)
        # never a frame the cut shows
        self.assertLessEqual(line["from_s"] + need,
                             12.0 - take.OWN_MARGIN_S + 0.05)
        # the whole voiced line is inside it
        self.assertGreaterEqual(line["at"], 6.0 + take.TAIL_LEAD_S - 0.01)
        self.assertLessEqual(line["at"] + line["secs"],
                             take._media_secs(self.clip) + 0.05)
        # and the ledger says where the close lives
        s = take.summary(dict(self.p, lines=[]), tail_line=line)
        self.assertEqual(s["close_home"], "own_footage")

    def test_its_own_sound_is_under_the_voice_not_gone(self):
        line, why = self._tail(source=self.source)
        self.assertEqual(why, "")
        # the last 0.3s: the voice has stopped, the source's sound has not
        end = take._media_secs(self.clip)
        tail_only = _loud(self.clip, end - 0.3, end - 0.05)
        self.assertGreater(tail_only, -60.0)
        # ...and it sits well under the cut's own level (ducked)
        self.assertLess(tail_only, _loud(self.clip, 1.0, 5.0) - 6.0)

    def test_with_nothing_of_its_own_the_finder_is_asked(self):
        line, why = self._tail(source=dict(self.source,
                                           shown=[[0.0, 24.0]]))
        self.assertIsNone(line)
        self.assertEqual(self.asked, ["Trevor Lawrence"])
        self.assertIn("no footage of 'Trevor Lawrence' was found", why)
        self.assertAlmostEqual(take._media_secs(self.clip), 6.0, delta=0.1)

    def test_with_nothing_of_its_own_and_nobody_named_there_is_no_close(
            self):
        self.p["tail"]["who"] = ""
        line, why = self._tail(source=dict(self.source,
                                           shown=[[0.0, 24.0]]))
        self.assertIsNone(line)
        self.assertEqual(self.asked, [])
        self.assertIn("unshown", why)

    def test_broll_still_carries_it_and_is_named(self):
        reel = self.td / "reel.mp4"
        _clip(reel, 9.0, hz=300, src="testsrc")
        self.ff.any_play = lambda who, **kw: {
            "path": str(reel), "url": "https://x/reel", "from_s": 40.0}
        self.ci.verify = lambda *a, **k: True
        line, why = self._tail(source=dict(self.source,
                                           shown=[[0.0, 24.0]]))
        self.assertEqual(why, "")
        self.assertEqual(line["home"], "broll")


class TheLedgerSaysWhereTheCloseLives(unittest.TestCase):
    def test_after_the_payoff_and_none(self):
        base = {"engine": "gemini", "voice": "Fenrir", "duck_db": -14}
        o = {"name": "open", "text": "a", "at": 0.15, "secs": 2.0,
             "duck": (0.0, 2.4)}
        c = {"name": "close", "text": "b", "at": 9.0, "secs": 3.0,
             "duck": (8.8, 12.4)}
        self.assertEqual(take.summary(dict(base, lines=[o, c]))[
            "close_home"], "after_payoff")
        self.assertEqual(take.summary(dict(base, lines=[o]))["close_home"],
                         "none")
        for home in ("after_payoff", "own_footage", "broll", "none"):
            self.assertIn(home, take.CLOSE_HOMES)


class TheEditorHandsOverItsOwnSource(unittest.TestCase):
    def test_the_render_passes_the_source_and_what_the_cut_shows(self):
        from third_capture import clip_edit
        src = inspect.getsource(clip_edit.edit)
        self.assertIn("source=_own", src)
        self.assertIn('"shown": [[t0, t1]]', src)
        self.assertIn('"card_at"', src)

    def test_a_spliced_cut_remembers_the_video_it_came_from(self):
        from shared import setup_splice
        self.assertIn('edit["spliced"]["source"] = str(raw)',
                      inspect.getsource(setup_splice.splice))


if __name__ == "__main__":
    unittest.main()
