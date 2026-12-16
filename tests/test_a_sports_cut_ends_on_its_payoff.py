"""A sports cut ENDS ON ITS PAYOFF.

2026-12-15: over ten days and 264 sports verdicts the judge's `payoff`
dimension averaged 1.0 of 3, the worst of all. Its own words: "ends on
'It's frustrating, but' instead of landing the quote", "the ending cuts
mid-sentence ('BUT I GOT'), so the 'body went limp' payoff never clearly
lands", "the ending runs past the punchline into a reporter question",
"about 25s of ordinary teammate praise after the payoff dilutes it", "it
ends on about 5s of security standing on an empty court".

Three things made it:
- `whole_thought` ended the cut on the last word of a sentence, and when
  the speaker went straight on, `clip_edit.finish_the_line` heard a word
  "just after the end" and carried the cut into the NEXT sentence, to
  wherever they next drew breath ("...frustrating, but");
- every other pass (the author's window, `hold_length`, a card's edge)
  ends a cut by the second, and nothing read the words afterwards;
- a repair's notes reached the author only, and `whole_thought` then
  chose the end again from the transcript alone.
"""
from __future__ import annotations

import inspect
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.append(str(REPO / "scripts"))

from scripts import run_sports, sports_samples as ss  # noqa: E402
from third_capture import clip_edit  # noqa: E402
from third_capture.clip_edit import finish_the_line  # noqa: E402


def _say(lines, t=0.0, word=0.3, gap=0.1):
    """Words spoken back to back; a number in `lines` is a pause."""
    out = []
    for x in lines:
        if not isinstance(x, str):
            t += x
            continue
        for w in x.split():
            out.append({"w": w, "s": round(t, 2), "e": round(t + word, 2)})
            t += word + gap
    return out


def _last_word(words, end):
    return [w for w in words if w["e"] <= end + 0.01][-1]["w"]


# a coach who never draws breath between sentences, then pauses on "but"
COACH = _say([
    "We lost three in a row and everybody in that room knows it.",
    "Nobody is pointing fingers at anybody in here.",
    "We brought that one on ourselves.",
    "It's frustrating, but", 0.7,
    "we will be back at it tomorrow morning with the whole group and",
    "that's all I have for you guys today.",
])
C = {"post_title": "Coach: 'We brought that one on ourselves'"}
DUR = 60.0


def _thought(answer, edit=None, words=COACH, notes="", floor=5):
    edit = edit or {"cut": {"start": 0.0, "end": DUR}}
    with mock.patch.object(ss, "_brain", return_value=answer) as b, \
            mock.patch.object(ss.sports_scope, "policy",
                              return_value={"min_cut_s": floor}):
        ss.whole_thought(C, edit, words, DUR, notes=notes)
    return edit, b


class TheRenderDoesNotCarryACutIntoTheNextSentence(unittest.TestCase):
    """The mid-sentence end, reproduced: sentence-accurate going in,
    "frustrating, but" coming out."""

    def test_the_cut_the_brain_chose_is_the_cut_that_plays(self):
        edit, _ = _thought({"first": 0, "last": 2, "payoff": 2})
        end = finish_the_line(COACH, edit["cut"]["end"], DUR)
        self.assertEqual(_last_word(COACH, end), "ourselves.")

    def test_an_end_on_a_finished_sentence_is_left_there(self):
        e = next(w for w in COACH if w["w"] == "ourselves.")["e"]
        self.assertEqual(finish_the_line(COACH, e + 0.05, DUR), e + 0.05)

    def test_a_breath_after_but_is_not_the_end_of_the_line(self):
        # the cut stops inside "frustrating,": it runs to the sentence's
        # end, not to the pause after "but"
        said = _say(["It's frustrating, but", 0.7, "we move on.", 1.0,
                     "Next question."])
        t1 = said[1]["s"] + 0.1
        self.assertEqual(_last_word(said, finish_the_line(said, t1, DUR)),
                         "on.")

    def test_a_word_across_the_end_is_still_finished(self):
        w = next(w for w in COACH if w["w"] == "fingers")
        self.assertGreater(finish_the_line(COACH, w["s"] + 0.1, DUR),
                           w["e"])


class TheLastPassReadsTheWords(unittest.TestCase):
    def test_an_end_inside_a_sentence_moves_to_its_end(self):
        w = next(w for w in COACH if w["w"] == "brought")
        edit = {"cut": {"start": 0.0, "end": w["e"]}}
        ss.land_ending(edit, COACH, DUR, min_s=5)
        self.assertEqual(_last_word(COACH, edit["cut"]["end"]),
                         "ourselves.")

    def test_the_last_word_of_the_video_is_not_past_its_end(self):
        # Bucky Irving, 2026-12-16: the quote ends 0.1s after the file
        # does by the transcript's clock; the cut went back to "man."
        said = _say(["I live and breathe football, man.",
                     "The moment I stop having fun I will walk away",
                     "because I love what I do each and every day."])
        dur = said[-1]["e"] - 0.1
        edit = {"cut": {"start": 0.0, "end": dur}}
        ss.land_ending(edit, said, dur, min_s=1)
        self.assertGreaterEqual(edit["cut"]["end"], dur - 0.01)

    def test_a_sentence_that_really_runs_past_the_end_is_not_kept(self):
        said = _say(["I live and breathe football, man.",
                     "The moment I stop having fun I will walk away",
                     "because I love what I do each and every day."])
        dur = said[-1]["e"] - 1.5         # the file stops mid-sentence
        edit = {"cut": {"start": 0.0, "end": dur}}
        ss.land_ending(edit, said, dur, min_s=1)
        self.assertEqual(_last_word(said, edit["cut"]["end"]), "man.")

    def test_an_end_on_but_goes_back_to_the_line_that_landed(self):
        # nothing closes within reach after "but" (a card cuts it off)
        but = next(w for w in COACH if w["w"] == "but")
        edit = {"cut": {"start": 0.0, "end": but["e"] + 0.3},
                "card_at": but["e"] + 0.4}
        ss.land_ending(edit, COACH, DUR, min_s=5)
        self.assertEqual(_last_word(COACH, edit["cut"]["end"]),
                         "ourselves.")
        self.assertLess(edit["cut"]["end"],
                        next(w for w in COACH if w["w"] == "It's")["s"])

    def test_it_is_never_shorter_than_the_floor(self):
        but = next(w for w in COACH if w["w"] == "but")
        edit = {"cut": {"start": 0.0, "end": but["e"] + 0.3},
                "card_at": but["e"] + 0.4}
        floor = but["e"]                 # going back would break the floor
        ss.land_ending(edit, COACH, DUR, min_s=floor)
        self.assertGreaterEqual(edit["cut"]["end"] - edit["cut"]["start"],
                                floor)

    def test_the_floor_is_the_registrys(self):
        from shared import sports_scope
        self.assertEqual(
            inspect.signature(ss.land_ending).parameters["min_s"].default,
            None)
        self.assertGreaterEqual(
            float(sports_scope.policy().get("min_cut_s") or 0), 15)

    def test_a_tail_with_nobody_talking_is_trimmed(self):
        # "it ends on about 5s of security standing on an empty court"
        said = COACH[:next(i for i, w in enumerate(COACH)
                           if w["w"] == "ourselves.") + 1]
        edit = {"cut": {"start": 0.0, "end": said[-1]["e"] + 20.0}}
        ss.land_ending(edit, said, DUR, min_s=5)
        self.assertAlmostEqual(edit["cut"]["end"],
                               said[-1]["e"] + ss.TAIL_MAX_S, places=2)

    def test_a_hit_after_the_last_word_is_kept(self):
        said = COACH[:next(i for i, w in enumerate(COACH)
                           if w["w"] == "ourselves.") + 1]
        hit = said[-1]["e"] + 4.0
        edit = {"cut": {"start": 0.0, "end": said[-1]["e"] + 20.0},
                "moves": [{"move": "zoom", "at": hit}]}
        ss.land_ending(edit, said, DUR, min_s=5)
        self.assertAlmostEqual(edit["cut"]["end"], hit + ss.TAIL_MAX_S,
                               places=2)

    def test_a_clip_that_is_not_talk_is_left_alone(self):
        few = _say(["Oh my God!"], t=3.0)
        edit = {"cut": {"start": 0.0, "end": 25.0}}
        ss.land_ending(edit, few, 30.0, min_s=5)
        self.assertEqual(edit["cut"]["end"], 25.0)

    def test_a_good_ending_is_not_touched(self):
        e = next(w for w in COACH if w["w"] == "ourselves.")["e"]
        edit = {"cut": {"start": 0.0, "end": e + 0.05}}
        ss.land_ending(edit, COACH, DUR, min_s=5)
        self.assertEqual(edit["cut"]["end"], e + 0.05)

    def test_make_runs_it_last(self):
        body = inspect.getsource(ss.make)
        self.assertLess(body.index("hold_length(meta["),
                        body.index("land_ending(meta["))
        self.assertLess(body.index("land_ending(meta["),
                        body.index("clip_edit.edit("))


class TheCutEndsOnThePayoffTheBrainNames(unittest.TestCase):
    def test_the_brain_is_asked_for_the_payoff(self):
        _, b = _thought({"first": 0, "last": 2, "payoff": 2})
        self.assertIn('"payoff"', b.call_args[0][1])
        self.assertIn('"hold"', b.call_args[0][1])

    def test_what_runs_on_after_the_payoff_is_cut(self):
        # the dragging tail: payoff at [2], the brain keeps to the sign-off
        sents = ss.sentences(COACH)
        edit, _ = _thought({"first": 0, "last": len(sents) - 1,
                            "payoff": 2, "whole": True})
        end = edit["cut"]["end"]
        self.assertLessEqual(end - sents[2]["e"],
                             ss.AFTER_PAYOFF_S + ss.HOLD_MAX_S)
        self.assertLess(end, sents[-1]["s"])

    def test_the_hold_is_the_brains_within_bounds(self):
        words = COACH[:next(i for i, w in enumerate(COACH)
                            if w["w"] == "ourselves.") + 1]
        words = words + _say(["Next question."], t=words[-1]["e"] + 9.0)
        e = next(w for w in words if w["w"] == "ourselves.")["e"]
        edit, _ = _thought({"first": 0, "last": 2, "payoff": 2,
                            "hold": 2.0}, words=words)
        self.assertAlmostEqual(edit["cut"]["end"], e + 2.0, places=2)
        edit, _ = _thought({"first": 0, "last": 2, "payoff": 2,
                            "hold": 30}, words=words)
        self.assertAlmostEqual(edit["cut"]["end"], e + ss.HOLD_MAX_S,
                               places=2)

    def test_the_payoff_cut_keeps_the_floor(self):
        sents = ss.sentences(COACH)
        edit, _ = _thought({"first": 0, "last": len(sents) - 1,
                            "payoff": 2, "whole": True}, floor=15)
        self.assertGreater(edit["cut"]["end"], sents[-1]["s"])


VERDICT = {"score": 70, "one_line": "A good quote that does not land.",
           "problems": ["The clip ends on 'It's frustrating, but' instead "
                        "of landing the quote",
                        "The hook line sits over the scorebug"],
           "fixes": ["End on 'We brought that one on ourselves' with a "
                     "punch-in so the payoff lands clearly"]}
META = {"title": "t", "hook": "h",
        "edit": {"cut": {"start": 0.0, "end": 13.3}}}


class ARepairHonoursTheJudgeOnTheEnding(unittest.TestCase):
    def test_the_notes_say_the_ending_was_refused_and_where(self):
        notes = run_sports.repair_notes(VERDICT, META)
        self.assertIn("THE ENDING WAS REFUSED", notes)
        self.assertIn("13.3", notes)

    def test_a_verdict_that_is_not_about_the_ending_says_no_such_thing(self):
        v = dict(VERDICT, problems=["The hook line sits over the scorebug"],
                 fixes=["Move the line to the top"])
        self.assertNotIn("THE ENDING WAS REFUSED",
                         run_sports.repair_notes(v, META))

    def test_the_judges_words_reach_the_brain_that_picks_the_end(self):
        notes = run_sports.repair_notes(VERDICT, META)
        _, b = _thought({"first": 0, "last": 2, "payoff": 2}, notes=notes)
        user = b.call_args[0][0]
        self.assertIn("THE JUDGE ON THE LAST CUT", user)
        self.assertIn("We brought that one on ourselves", user)
        self.assertNotIn("scorebug", user)     # only what is about the end

    def test_a_first_cut_is_not_told_of_a_judge(self):
        _, b = _thought({"first": 0, "last": 2, "payoff": 2})
        self.assertNotIn("THE JUDGE ON THE LAST CUT", b.call_args[0][0])

    def test_make_hands_the_notes_to_the_whole_thought(self):
        self.assertIn("whole_thought(c, meta[\"edit\"], words, dur, "
                      "notes=notes)", inspect.getsource(ss.make))


class EveryNameResolves(unittest.TestCase):
    def test_the_words_a_line_cannot_land_on(self):
        for w in ("but", "and", "because", "frustrating,", "the"):
            self.assertTrue(clip_edit.dangles({"w": w}), w)
        for w in ("ourselves.", "respectfully", "winning"):
            self.assertFalse(clip_edit.dangles({"w": w}), w)
        for w in ("ourselves.", "that?", "go!", 'it."'):
            self.assertTrue(clip_edit.ends_sentence({"w": w}), w)
        self.assertFalse(clip_edit.ends_sentence({"w": "but"}))


if __name__ == "__main__":
    unittest.main()
