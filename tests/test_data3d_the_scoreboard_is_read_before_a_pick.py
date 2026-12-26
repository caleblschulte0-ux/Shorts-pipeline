"""Operator, 2026-12-03: "we need to be sure we're frequently checking the analytics ... on every video we post every
day ... it's very clear what types of videos get views and what types don't." The 3D topic picker was calibrated on
state/analytics/ (Baller Bro's sports file, stale since 11-20, every row filtered out), so it saw nothing. These hold
that it now reads the 3D shorts' own numbers."""
import json, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "data3d" / "daily"))
import scoreboard, pick  # noqa: E402


def _v(vid, cat, views, age, eng=None, title=None):
    return {"video_id": vid, "catalog_id": cat, "views": views, "age_hours": age, "engaged_views": eng if eng is not None else views,
            "usable_for_retention": eng is not None, "likes": 1, "title": title or cat, "published_at": "2026-12-01T00:00:00Z"}


def _analytics(tmp):
    vs = [_v("a", "big-3d", 5000, 100, 2000), _v("b", "mid-3d", 1000, 100, 400), _v("c", "mid2-3d", 900, 100),
          _v("d", "flop-3d", 20, 100), _v("e", "young-3d", 5, 3), _v("f", "not-ours", 99999, 100)]
    p = tmp / "a.json"; p.write_text(json.dumps({"videos": vs})); return p


def test_every_3d_short_is_judged_against_the_3d_median(tmp_path):
    b = scoreboard.build(_analytics(tmp_path))
    got = {r["slug"]: r["verdict"] for r in b["videos"]}
    assert "not-ours" not in got
    assert got == {"big-3d": "HIT", "mid-3d": "STALLED", "mid2-3d": "STALLED", "flop-3d": "FLOP", "young-3d": "too young"}
    assert b["judged"] == 4


def test_the_stranger_is_shown_our_own_hits_and_flops(tmp_path):
    ev = pick.evidence(_analytics(tmp_path))
    assert "THIS channel's own 3D shorts" in ev and "big-3d" in ev and "flop-3d" in ev and "IGNORED" in ev
    assert "young-3d" not in ev


def test_the_pick_run_reads_the_explainer_analytics_not_the_sports_file():
    wf = (REPO / ".github" / "workflows" / "data3d_pick.yml").read_text()
    assert "state/analytics_explainer/latest.json" in wf
    assert "ls main/state/analytics/2" not in wf


def test_the_daily_run_reads_the_scoreboard_first():
    readme = (REPO / "tools" / "data3d" / "daily" / "README.md").read_text()
    assert readme.index("scoreboard.py") < readme.index("1. **Topic")
