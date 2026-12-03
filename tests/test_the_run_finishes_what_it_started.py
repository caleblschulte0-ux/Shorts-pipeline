"""A posting run finishes the story the last run started drawing.

Doctor finding aaeb12de3ebd (explainer delivery), triage 2026-12-03.

The illustrated arm draws a brain scene per beat under a ~20-minute clock
(`scene_author.BUDGET_S`), keeps every scene that passes on the story, and
holds the video `not_current` until all its beats are drawn — "kept for the
next render". `post_stories.main` orders the un-posted queue so the story
with the FEWEST beats left to draw renders first, which is what makes that
promise true: the next run spends its clock where the last one stopped.

explainer.yml broke the promise from outside. When no slugs were given, its
posting step narrowed the queue to the stories the forge had just written
(`state/forge_last.json`) and passed only those as `--slugs` — so
`post_stories` never saw the half-drawn stories at all. On 2026-12-02 the
forge wrote on five of the seven runs; each of those runs drew one beat of
its own fresh story and the next run abandoned it. Six stories sat one
scene in, three sat at three of four, nothing from the illustrated arm
posted, and `state/explainer_runs.json` held the same `not_current` reason
every run. Only the two cron runs (`mode=auto`, which passed no `--slugs`)
ever continued a drawing.

The rule these tests hold: a blank-slug run hands post_stories the WHOLE
un-posted queue and lets it order the work. Nothing in the workflow picks
the slate for it.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows" / "explainer.yml"


def _post_step() -> str:
    """The run script of the step that calls post_stories — CODE only, every
    comment line dropped, so these tests read what the step does and never
    the prose that explains it."""
    wf = yaml.safe_load(WF.read_text())
    for job in wf["jobs"].values():
        for step in job.get("steps") or []:
            run = step.get("run") or ""
            if "scripts/post_stories.py" in run and "--max-per-run" in run:
                return "\n".join(ln for ln in run.splitlines()
                                 if not ln.lstrip().startswith("#"))
    raise AssertionError("explainer.yml has no post_stories step")


class TheRunFinishesWhatItStarted(unittest.TestCase):

    def test_the_slate_is_not_narrowed_to_the_forge_s_last_run(self):
        run = _post_step()
        self.assertNotIn("forge_last", run,
                         "the posting step must not pick its slate from the "
                         "forge's last run — post_stories orders the whole "
                         "un-posted queue drawn-first")

    def test_slugs_come_only_from_the_operator(self):
        """Every assignment to SLUGS is the operator's `inputs.slugs` or a
        whitespace clean-up of it — the workflow never fills it in itself."""
        run = _post_step()
        # any assignment, wherever it sits on the line (`[ -n "$X" ] &&
        # SLUGS="$X"` was how the forge's list got in) — an expansion
        # `${SLUGS...}` is not one
        assigns = re.findall(r'(?<![\w$#{])SLUGS=(.*)$', run, flags=re.M)
        self.assertTrue(assigns, "SLUGS is read from inputs.slugs")
        for rhs in assigns:
            self.assertTrue(
                "inputs.slugs" in rhs or rhs.startswith('"${SLUGS'),
                f"SLUGS is filled in by the workflow itself: SLUGS={rhs!r}")

    def test_a_blank_slug_run_passes_no_slugs_flag(self):
        run = _post_step()
        self.assertIn('SLUGFLAG=""; [ -n "$SLUGS" ] && SLUGFLAG="--slugs $SLUGS"',
                      run)
        # and the scheduled publish uses that flag, not a list of its own
        sched = re.search(r'schedule\)\s*(.*?);;', run, flags=re.S)
        self.assertIsNotNone(sched, "the schedule mode calls post_stories")
        self.assertIn("$SLUGFLAG", sched.group(1))
        self.assertNotIn("--slugs ", sched.group(1).replace("$SLUGFLAG", ""))

    def test_post_stories_still_orders_the_queue_drawn_first(self):
        """The ordering this hands the whole queue to (held in full by
        tests/test_draw_first_render_second.py): fewest beats to draw first."""
        import sys
        sys.path.insert(0, str(ROOT))
        from scripts import post_stories as PS
        stories = {
            "fresh": {"segments": [{}, {}, {}, {}]},
            "three-of-four": {"segments": [{"illustrated_scene": "a"},
                                           {"illustrated_scene": "b"},
                                           {"illustrated_scene": "c"}, {}]},
            "one-of-three": {"segments": [{"illustrated_scene": "a"}, {}, {}]},
        }
        slugs = ["fresh", "one-of-three", "three-of-four"]
        slugs.sort(key=lambda s: (False, PS._beats_to_draw(stories[s]),
                                  PS._opening_to_draw(stories[s])))
        self.assertEqual(slugs, ["three-of-four", "one-of-three", "fresh"])


if __name__ == "__main__":
    unittest.main()
