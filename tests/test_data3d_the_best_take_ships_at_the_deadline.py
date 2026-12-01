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
