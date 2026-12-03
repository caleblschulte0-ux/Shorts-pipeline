"""A format the registry switched OFF is not made, prepared or posted.

Operator, 2026-12-03: *"No more 2D videos."* The explainer channel stays on
(it posts the 3D Data shorts, one at a time, on the operator's word through
data3d_upload.yml); its daily 2D `data_story` format is `disabled` in
`config/channel_registry.json`.

The registry was already the one place that says so. What did not exist was
anything that READ a format's state before spending on it: `post_stories`
took its count from the workflow, the story forge ran twice a day on its own
cron and drew scenes for it, the mailbox claim could still upload a held
render, and the clock dispatches the explainer by hand when GitHub's cron is
late. The two uploaders and the two workflows now ask
`channel_registry.format_off`.

These tests are about the MECHANISM, so they hold whether the format is on
or off: flipping the registry back is the whole of turning 2D back on.

    python -m unittest tests.test_no_more_2d_videos -v
"""
from __future__ import annotations

import ast
import copy
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared import channel_registry as reg                    # noqa: E402

WF = ROOT / ".github" / "workflows"

#: The two scripts that can UPLOAD the explainer's data_story. The story
#: forge and the predraw only prepare one, and run from exactly two
#: workflows, each of which the registry gates before the job starts.
ASKERS = ["scripts/post_stories.py", "scripts/claim_reviews.py"]


def _calls_format_off(path: Path) -> bool:
    """AST, not text: a comment that mentions the guard is not the guard."""
    for node in ast.walk(ast.parse(path.read_text())):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "format_off"
                and [getattr(a, "value", None) for a in node.args[:2]]
                == ["explainer", "data_story"]):
            return True
    return False


class TheRegistryAnswers(unittest.TestCase):

    def _with_state(self, state: str, target: int):
        r = copy.deepcopy(reg.load())
        ch = r["channels"]["explainer"]
        ch["formats"]["data_story"]["state"] = state
        ch["formats"]["data_story"]["target"] = target
        ch["target_count"] = target
        return r

    def test_an_active_format_is_not_off(self):
        self.assertIsNone(
            reg.format_off("explainer", "data_story",
                           self._with_state("active", 4)))

    def test_a_disabled_or_retired_format_is_off_and_says_why(self):
        for state in ("disabled", "retired"):
            why = reg.format_off("explainer", "data_story",
                                 self._with_state(state, 0))
            self.assertTrue(why)
            self.assertIn(state, why)

    def test_an_unknown_format_fails_closed(self):
        self.assertTrue(reg.format_off("explainer", "no_such_format"))

    def test_the_registry_is_valid_either_way(self):
        for state, target in (("active", 4), ("disabled", 0)):
            self.assertEqual(reg.validate(self._with_state(state, target)),
                             [])

    def test_the_explainer_channel_itself_stays_on(self):
        """The 3D shorts post to it. Off is the FORMAT, not the channel."""
        self.assertTrue(reg.is_enabled("explainer"))


class EveryPathAsks(unittest.TestCase):

    def test_each_script_asks_before_it_spends(self):
        for rel in ASKERS:
            self.assertTrue(_calls_format_off(ROOT / rel),
                            f"{rel} makes or posts the explainer's "
                            f"data_story and never asks the registry "
                            f"whether the format is on")

    def test_post_stories_asks_before_it_touches_the_queue(self):
        src = (ROOT / "scripts" / "post_stories.py").read_text()
        self.assertLess(src.index("format_off("), src.index("claim_all("),
                        "an off format must change no config: the check "
                        "comes before the rewrite claim")

    def test_the_posting_workflow_cannot_start_the_job_while_off(self):
        d = yaml.safe_load((WF / "explainer.yml").read_text())
        plan, job = d["jobs"]["plan"], d["jobs"]["explainer"]
        self.assertIn("format_on", plan["outputs"])
        self.assertIn("format_off('explainer', 'data_story')",
                      "\n".join(s.get("run", "") for s in plan["steps"]))
        self.assertIn("needs.plan.outputs.format_on == 'true'", job["if"])
        # the only modes that run while off post nothing
        self.assertNotRegex(job["if"],
                            r"inputs\.mode == '(schedule|all|canary|author)'")

    def test_the_forge_and_predraw_run_only_from_gated_workflows(self):
        for wf in sorted(WF.glob("*.yml")):
            src = wf.read_text()
            if "scripts/story_forge.py" in src or \
                    "scripts/predraw_scenes.py" in src:
                self.assertIn(wf.name, ("explainer.yml", "story_forge.yml"),
                              f"{wf.name} runs the forge or the predraw "
                              f"with no registry gate in front of it")

    def test_the_forge_workflow_cannot_start_the_job_while_off(self):
        d = yaml.safe_load((WF / "story_forge.yml").read_text())
        self.assertEqual(d["jobs"]["forge"]["needs"], "gate")
        self.assertEqual(d["jobs"]["forge"]["if"],
                         "needs.gate.outputs.format_on == 'true'")

    def test_the_morning_alarm_does_not_cry_forge_silent_for_an_off_format(
            self):
        src = (ROOT / "scripts" / "daily_alarm.py").read_text()
        at = src.index("forge_out = _forge_silence(date)")
        self.assertIn("format_off(", src[at:at + 300])


if __name__ == "__main__":
    unittest.main()
