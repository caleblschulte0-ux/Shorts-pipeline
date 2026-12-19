"""A 3D short ships at the deadline (tools/data3d/daily/ship.py, 2026-11-28).

The operator: "a shot should take 2-3 render+judge rounds max" (2026-11-25) and, after the lava short spent 90 hours in
the judge loop with no video, "make this into a fully autonomous system that produces a new 3d video in a timely
manner like at the very least 1 a day" (2026-11-28). The only way out of the loop used to be a pass."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "data3d" / "daily"))
import ship

SCRIPT = {"lines": ["a", "b", "c"]}


def _round(rows):
    return "## 2026-11-28 00:00Z · storyboard\n\n| shot | score | panel | result |\n|---|---|---|---|\n" + \
        "".join(f"| {n} | {s} | - | {r} |\n" for n, s, r in rows) + "\n"


def test_a_shot_that_never_passed_holds_the_video_only_until_its_third_round():
    two = _round([(1, 72, "PASS"), (2, 40, "FAIL"), (3, 71, "PASS")]) + _round([(2, 55, "FAIL")])
    assert ship.owed("x", SCRIPT, two) and "shot 2" in ship.owed("x", SCRIPT, two)[0]
    assert ship.owed("x", SCRIPT, two + _round([(2, 0, "FAIL")])) == []


def test_a_shot_nobody_judged_is_owed_its_rounds():
    assert len(ship.owed("x", SCRIPT, "")) == 3


def test_a_kept_pass_counts_as_a_pass():
    assert ship.owed("x", {"lines": ["a"]}, _round([(1, 74, "PASS (kept)")])) == []


def test_a_story_of_the_daily_pipeline_ships_without_a_panel():
    assert ship.owed("x", dict(SCRIPT, pipeline="daily"), "") == []


def test_the_ship_workflow_asks_the_rule_and_never_posts():
    wf = (ROOT / ".github" / "workflows" / "data3d_ship.yml").read_text()
    assert "daily/ship.py check" in wf
    assert "STAGING: 'on'" in wf
    for word in ("post_data3d", "videos.insert", "data3d_upload", "YOUTUBE", "TIKTOK"):
        assert word not in wf.split("\njobs:\n", 1)[1], word


def test_lava_has_had_its_rounds():
    assert ship.owed("lava") == []


def test_review_samples_the_rendered_middle_shots_under_the_matching_segment_labels():
    script = {"slug": "hailstone", "lines": ["hook", "ditch", "can", "throw", "closing"]}
    windows = [[0, 5.6], [5.6, 11.07], [11.07, 15.93], [15.93, 20.81], [20.81, 27.5]]
    narration = {"slug": "hailstone", "lines": script["lines"], "windows": windows}
    context = ship.review_context(script, narration)
    assert context["segments"] == ["ditch", "can", "throw"]
    assert context["manifest"]["segment_windows"] == windows[1:-1]


def test_a_previous_narration_cannot_silently_voice_an_edited_script():
    import pytest

    script = {"slug": "hailstone", "lines": ["new hook", "closing"]}
    with pytest.raises(ValueError, match="different story or script revision"):
        ship.review_context(script, {"slug": "hailstone", "lines": ["old hook", "closing"],
                                     "windows": [[0, 4], [4, 8]]})


def test_the_delivery_artifact_is_saved_before_optional_vision_review():
    import yaml

    workflow = ROOT / ".github" / "workflows" / "data3d_ship.yml"
    steps = yaml.safe_load(workflow.read_text())["jobs"]["assemble"]["steps"]
    artifact = next(i for i, step in enumerate(steps) if step.get("with", {}).get("name") == "short")
    review = next(i for i, step in enumerate(steps) if "review_video" in step.get("run", ""))
    assert artifact < review
    assert steps[review]["continue-on-error"] and steps[review]["timeout-minutes"] <= 15
    assert steps[-1]["run"].rstrip().endswith("exit 1")


def test_daily_render_measures_full_shot_staging_on_the_first_shard_only():
    import yaml

    workflow = ROOT / ".github" / "workflows" / "data3d_ship.yml"
    steps = yaml.safe_load(workflow.read_text())["jobs"]["frames"]["steps"]
    render = next(step for step in steps if "render_range.py" in step.get("run", ""))
    assert render["env"]["STAGING"] == "on"
    assert render["env"]["MEASURE_STAGING"] == "${{ matrix.part == 0 && '1' || '0' }}"


def test_a_seventy_is_not_brought_until_it_is_polished():
    """operator, 2026-12-01, of a short the judge shipped at 70: "that's mid ... it's a video, but it's not great"."""
    mid = {"verdict": "ship", "score": 70, "fixes": ["show the jet upside down"]}
    assert ship.deliver(mid)["deliver"] is False and ship.deliver(mid)["fixes"] == mid["fixes"]
    assert ship.deliver({"verdict": "ship", "score": ship.TARGET})["deliver"] is True
    assert ship.deliver({"verdict": "block", "score": 95})["deliver"] is False
    assert ship.deliver(mid, ship.POLISH)["deliver"] is True      # the day still gets its video, the score said plainly
    assert ship.deliver(None)["deliver"] is False


# THE STRANGER LOOKS BEFORE THE RENDER (operator, 2026-12-06: "the next video better be better"). The plastic-brain
# short rendered on the session's own eye: a hammer that never struck, comparisons that never showed a difference.
NEW = dict(SCRIPT, pipeline="daily", pick={"date": "2026-12-07"})


def test_a_new_daily_story_does_not_render_without_the_strangers_look():
    assert "look" in ship.look_owed("x", NEW, look={}, current="h")[0]


def test_a_look_with_problems_holds_the_render_until_its_third_look():
    bad = {"ok": False, "round": 1, "shots": [{"shot": 2, "problems": ["the hammer never touches the bottle"]}]}
    assert "1 problem" in ship.look_owed("x", NEW, look=bad, current="h")[0]
    assert ship.look_owed("x", NEW, look=dict(bad, round=2), current="h")
    assert ship.look_owed("x", NEW, look=dict(bad, round=3), current="h") == []


def test_a_clean_look_counts_only_for_the_shots_it_saw():
    clean = {"ok": True, "round": 1, "shots": [], "shots_hash": "h"}
    assert ship.look_owed("x", NEW, look=clean, current="h") == []
    assert "changed" in ship.look_owed("x", NEW, look=clean, current="other")[0]


def test_a_look_that_never_finished_is_no_look():
    assert ship.look_owed("x", NEW, look={"ok": False, "error": "no judge answered"}, current="h")


def test_older_daily_stories_are_not_re_held():
    assert ship.look_owed("x", dict(NEW, pick={"date": "2026-12-05"}), look={}, current="h") == []
    assert ship.look_owed("firestorm", NEW, look={}, current="h") == []


def test_the_look_asks_what_the_plastic_brain_short_got_wrong_and_records_what_it_saw():
    src = (ROOT / "tools" / "data3d" / "daily" / "look.py").read_text()
    for words in ("COMPARISON", "CONTACT", "MADE of", "does nothing", "rude"):
        assert words in src, words
    assert 'v["shots_hash"] = ship.shots_hash' in src and 'v["round"]' in src
    wf = (ROOT / ".github" / "workflows" / "data3d_look.yml").read_text()
    assert "LOOK_ROUND" in wf


def test_the_deadline_brings_the_best_take_not_the_last():
    """tickmeat, 2026-12-07: polish 1 scored 74 (ship), polish 2 scored 57 (block) on near the same cut, and the 57
    was delivered as "the best take". The chain remembers every round's best and the deadline names its run."""
    r1 = {"verdict": "ship", "score": 74, "fixes": ["a"]}
    d1 = ship.deliver(r1, 1, earlier={"verdict": "block", "score": 66, "run": "r0"}, run="r1")
    assert d1["deliver"] is False and d1["best_take"]["run"] == "r1"
    r1["run"] = "r1"; r1["best_take"] = d1["best_take"]
    d2 = ship.deliver({"verdict": "block", "score": 57}, ship.POLISH, earlier=r1, run="r2")
    assert d2["deliver"] is True and d2["best_take"]["run"] == "r1" and "r1" in d2["why"]
    d3 = ship.deliver({"verdict": "ship", "score": 80}, ship.POLISH, earlier=r1, run="r2")
    assert d3["best_take"]["run"] == "r2"
    old = {"verdict": "block", "score": 50, "best_take": {"run": "r0", "verdict": "ship", "score": 79}}
    assert ship.deliver({"verdict": "ship", "score": 74}, ship.POLISH, earlier=old, run="r2")["best_take"]["run"] == "r0"
