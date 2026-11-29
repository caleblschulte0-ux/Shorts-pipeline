"""THE MAILBOX JUDGES LIKE THE RUN — one brain verdict per wording, kept on the story.

Doctor aaeb12de3ebd (restore explainer delivery), triage 2026-11-29. The
explainer posted 0 on 11-27 and 0 on 11-28; the last run of 11-28 held all
81 queued stories (23 on the premise brain, 11 on the thesis brain, 38 on
their data, 5 narration readouts, 3 scorecard) and 42 rewrite requests
were open. Read against the run log (job 141144177207):

  * `rewrite_mailbox.validate` checked ChatGPT's answer against the
    DETERMINISTIC gate only. The back-to-sleep rewrite was APPLIED at 13:03
    and held by the thesis BRAIN at 18:26 ("adds a separate statistic
    without a direct causal link"), then filed again with the same ask.
    The mailbox and the run disagreed by design, and the loop never closed.
  * Nothing remembered what a brain said. Every run re-asked the premise
    judge and the thesis judge about every queued story (34 brain-held
    stories, eight runs a day) — the budget groq and gemini kept 429-ing on
    in that same log — and a story had to pass a fresh roll of a judge that
    "never answers twice the same way" on every run until it rendered.

Held here, each failing on the old code:
  1. the claim refuses an answer the thesis brain holds, with the brain's
     reason, and accepts one it passes — carrying the verdict on the story;
  2. `editorial_gate.judged` asks once per wording: the same words cost no
     second call (pass or hold), changed words earn a fresh verdict, and a
     deterministic-only verdict (no brain) is never remembered;
  3. an older `JUDGED` stamp is judged again;
  4. the posting run and the claim both call `judged` (code, not prose).
"""
from __future__ import annotations

import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared import rewrite_mailbox as RW                     # noqa: E402
from scripts import editorial_gate as EG                     # noqa: E402
from shared import pacing                                    # noqa: E402

from tests.test_a_held_story_is_reauthored_not_parked import (  # noqa: E402
    _story, GOOD_ANSWER)

PASS = '{"verdict": "PASS", "reason": "a concrete reversal"}'
REJECT = '{"verdict": "REJECT", "reason": "a flat fun fact with no stake"}'
BRIDGES = '{"bridges": {"0": true, "1": true}}'
NO_BRIDGE = ('{"bridges": {"0": true, "1": false}, "why": {"1": "another fact, '
             'not a consequence of beat 0"}}')


class _Brain:
    """A fake `_call_llm` that answers the premise judge and the thesis
    judge by the prompt each sends, and counts every call."""

    def __init__(self, premise=PASS, thesis=BRIDGES):
        self.premise, self.thesis, self.calls = premise, thesis, []

    def __call__(self, sysmsg, user):
        kind = "thesis" if "bridges" in user else "premise"
        self.calls.append(kind)
        ans = self.thesis if kind == "thesis" else self.premise
        if isinstance(ans, Exception):
            raise ans
        return ans


class _Box(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp(prefix="rw-judged-"))
        self.rewrites = self.td / "rewrites"
        self._p = [mock.patch.object(EG, "DATA_DIR", self.td),
                   mock.patch.object(EG, "beats_are_distinct",
                                     lambda sc: {"ok": True, "reasons": []}),
                   mock.patch.object(pacing, "too_few_beats", lambda sc, b=None: None),
                   mock.patch.object(RW, "REWRITES_DIR", self.rewrites),
                   mock.patch.object(RW, "PLANS_DIR", self.td / "plans"),
                   mock.patch.object(RW, "REPO", self.td)]
        for p in self._p:
            p.start()
        self.sc = _story(self.td)

    def tearDown(self):
        for p in self._p:
            p.stop()

    def _passing(self):
        """The fixture story with words the deterministic gate passes, so a
        verdict here is the BRAIN's."""
        sc = dict(self.sc)
        for f in ("title", "hook", "closing", "question"):
            sc[f] = GOOD_ANSWER[f]
        sc["segments"] = [dict(s, **w) for s, w in zip(self.sc["segments"],
                                                      GOOD_ANSWER["segments"])]
        self.assertEqual(RW.word_holds(sc), [], "the fixture passes the floor")
        return sc


class TheClaimPutsTheAnswerToTheRunsJudges(_Box):
    def test_an_answer_the_thesis_brain_holds_is_refused_with_its_reason(self):
        brain = _Brain(thesis=NO_BRIDGE)
        with mock.patch("shared.script_generator._call_llm", brain):
            cand, problems = RW.validate(self.sc, GOOD_ANSWER, narration=True,
                                         brain=True)
        self.assertIsNone(cand, problems)
        self.assertTrue(any("thesis:" in p and "another fact" in p for p in problems),
                        problems)
        self.assertIn("thesis", brain.calls)

    def test_an_answer_the_premise_brain_holds_is_refused_with_its_reason(self):
        brain = _Brain(premise=REJECT)
        with mock.patch("shared.script_generator._call_llm", brain):
            cand, problems = RW.validate(self.sc, GOOD_ANSWER, narration=True,
                                         brain=True)
        self.assertIsNone(cand, problems)
        self.assertTrue(any("premise: brain:" in p and "flat fun fact" in p
                            for p in problems), problems)

    def test_an_answer_the_brains_pass_carries_their_verdict(self):
        brain = _Brain()
        with mock.patch("shared.script_generator._call_llm", brain):
            cand, problems = RW.validate(self.sc, GOOD_ANSWER, narration=True,
                                         brain=True)
        self.assertEqual(problems, [])
        kept = cand["editorial"]
        self.assertEqual(kept["fp"], EG.fingerprint(cand))
        self.assertEqual(kept["judged"], EG.JUDGED)
        self.assertTrue(kept["ok"])
        self.assertEqual(kept["brain"]["premise"]["judge"], "llm-pass")
        self.assertEqual(kept["brain"]["thesis"]["judge"], "llm")
        # ...and the run, given the same words, asks nothing again
        brain.calls.clear()
        with mock.patch("shared.script_generator._call_llm", brain):
            v = EG.judged(cand, persist=False)
        self.assertTrue(v["ok"])
        self.assertEqual(brain.calls, [])
        self.assertEqual(v["remembered"], ["premise", "thesis"])

    def test_without_the_brain_flag_the_claim_is_the_deterministic_gate(self):
        """The brain's own retell and tighten validate without it; they are
        judged by the run a moment later."""
        brain = _Brain(thesis=NO_BRIDGE)
        with mock.patch("shared.script_generator._call_llm", brain):
            cand, problems = RW.validate(self.sc, GOOD_ANSWER, narration=True)
        self.assertEqual(problems, [])
        self.assertNotIn("editorial", cand)
        self.assertEqual(brain.calls, [])

    def test_claim_all_asks_the_brain(self):
        seen = {}

        def _validate(sc, ans, **kw):
            seen.update(kw)
            return None, ["x"]
        RW.file_request(self.sc, ["premise: brain: flat"], rewrites_dir=self.rewrites)
        req = RW.open_requests(self.rewrites)[0]
        a = dict(GOOD_ANSWER, request_id=req["id"], slug=req["slug"], by="chatgpt")
        (Path(req["_path"]).parent / f"{req['id']}.answer.json").write_text(json.dumps(a))
        cfg = self.td / "niche.config.json"
        cfg.write_text(json.dumps({"stories": [self.sc]}))
        with mock.patch.object(RW, "validate", _validate):
            RW.claim_all(cfg, rewrites_dir=self.rewrites, dry_run=True,
                         log_path=self.td / "none.json")
        self.assertIs(seen.get("brain"), True)


class OneVerdictPerWording(_Box):
    def test_the_same_words_are_not_judged_twice(self):
        sc = self._passing()
        brain = _Brain()
        with mock.patch("shared.script_generator._call_llm", brain):
            v1 = EG.judged(sc, persist=False)
            v2 = EG.judged(sc, persist=False)
        self.assertTrue(v1["ok"] and v2["ok"])
        self.assertEqual(brain.calls, ["premise", "thesis"], "asked once")
        self.assertEqual(v2["remembered"], ["premise", "thesis"])

    def test_a_hold_is_remembered_too(self):
        sc = self._passing()
        brain = _Brain(thesis=NO_BRIDGE)
        with mock.patch("shared.script_generator._call_llm", brain):
            v1 = EG.judged(sc, persist=False)
            v2 = EG.judged(sc, persist=False)
        self.assertFalse(v1["ok"])
        self.assertFalse(v2["ok"])
        self.assertEqual(v2["reasons"], v1["reasons"])
        self.assertEqual(brain.calls, ["premise", "thesis"], "the mailbox has the ask")
        self.assertFalse(sc["editorial"]["ok"])

    def test_new_words_earn_a_fresh_verdict(self):
        sc = self._passing()
        brain = _Brain(thesis=NO_BRIDGE)
        with mock.patch("shared.script_generator._call_llm", brain):
            self.assertFalse(EG.judged(sc, persist=False)["ok"])
        sc["segments"][1]["say"] = ("Because of that, daily screen time more than "
                                    "doubled, to 7 hours.")
        brain.thesis = BRIDGES
        brain.calls.clear()
        with mock.patch("shared.script_generator._call_llm", brain):
            v = EG.judged(sc, persist=False)
        self.assertTrue(v["ok"], v["reasons"])
        self.assertEqual(brain.calls, ["premise", "thesis"])
        self.assertEqual(sc["editorial"]["fp"], EG.fingerprint(sc))

    def test_no_brain_is_not_remembered(self):
        """With both brains down the floor governs, unremembered: the next
        run asks again. A floor verdict must never travel as the brain's."""
        sc = self._passing()
        down = _Brain(premise=RuntimeError("429"), thesis=RuntimeError("429"))
        with mock.patch("shared.script_generator._call_llm", down):
            v = EG.judged(sc, persist=False)
        self.assertNotIn("editorial", sc)
        self.assertNotIn("remembered", v)
        brain = _Brain(thesis=NO_BRIDGE)
        with mock.patch("shared.script_generator._call_llm", brain):
            v = EG.judged(sc, persist=False)
        self.assertFalse(v["ok"])
        self.assertEqual(brain.calls, ["premise", "thesis"])

    def test_an_older_stamp_is_judged_again(self):
        sc = self._passing()
        brain = _Brain()
        with mock.patch("shared.script_generator._call_llm", brain):
            EG.judged(sc, persist=False)
        sc["editorial"]["judged"] = "editorial/v0"
        brain.calls.clear()
        with mock.patch("shared.script_generator._call_llm", brain):
            EG.judged(sc, persist=False)
        self.assertEqual(brain.calls, ["premise", "thesis"])
        self.assertEqual(sc["editorial"]["judged"], EG.JUDGED)

    def test_the_deterministic_checks_still_run_fresh(self):
        """Only the brain's answers are remembered; a data file that goes
        bad under unchanged words is still a hold."""
        sc = self._passing()
        brain = _Brain()
        with mock.patch("shared.script_generator._call_llm", brain):
            self.assertTrue(EG.judged(sc, persist=False)["ok"])
        (self.td / "myopia_share.json").unlink()
        with mock.patch("shared.script_generator._call_llm", brain):
            v = EG.judged(sc, persist=False)
        self.assertFalse(v["ok"])
        self.assertTrue(any(r.startswith("data:") for r in v["reasons"]), v["reasons"])

    def test_the_verdict_is_persisted_on_the_queued_story(self):
        sc = self._passing()
        cfg = self.td / "niche.config.json"
        cfg.write_text(json.dumps({"stories": [sc]}))
        brain = _Brain()
        with mock.patch("shared.script_generator._call_llm", brain):
            EG.judged(sc, config_path=cfg)
        on_disk = json.loads(cfg.read_text())["stories"][0]["editorial"]
        self.assertEqual(on_disk["fp"], EG.fingerprint(sc))
        self.assertTrue(on_disk["ok"])


class TheRunCallsTheRememberedJudge(unittest.TestCase):
    def _calls(self, path):
        tree = ast.parse((ROOT / path).read_text())
        out = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                out.append(n.func.attr)
        return out

    def test_post_stories_judges_through_the_memory(self):
        calls = self._calls("scripts/post_stories.py")
        self.assertIn("judged", calls)
        self.assertNotIn("pre_render_verdict", calls,
                         "the run must not roll the dice past the memory")

    def test_the_claim_judges_through_the_memory(self):
        calls = self._calls("shared/rewrite_mailbox.py")
        self.assertIn("judged", calls)


class TheClaimWorkflowCarriesAJudge(unittest.TestCase):
    """A claim with no judge secret can only check the floor; the run then
    holds hours later what the claim could have refused with a reason. The
    headless brain is installed BEFORE the claim, since it is the backend
    that answers when the free keys are benched (both were, 2026-11-28)."""

    def _steps(self):
        import yaml
        d = yaml.safe_load((ROOT / ".github/workflows/claim_reviews.yml").read_text())
        job = d["jobs"][next(iter(d["jobs"]))]
        return job["steps"]

    def test_the_claim_step_has_the_judge_secrets(self):
        steps = self._steps()
        claim = next(s for s in steps if "claim_rewrites.py claim" in str(s.get("run")))
        env = claim.get("env") or {}
        for k in ("CLAUDE_CODE_OAUTH_TOKEN", "GEMINI_API_KEY"):
            self.assertIn(k, env, f"the rewrite claim judges with no {k}")

    def test_the_headless_brain_is_installed_before_the_claim(self):
        steps = self._steps()
        names = [str(s.get("name") or "") + str(s.get("run") or "") for s in steps]
        i_brain = next(i for i, n in enumerate(names) if "@anthropic-ai/claude-code" in n)
        i_claim = next(i for i, n in enumerate(names) if "claim_rewrites.py claim" in n)
        self.assertLess(i_brain, i_claim)


if __name__ == "__main__":
    unittest.main()
