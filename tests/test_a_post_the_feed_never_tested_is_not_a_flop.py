"""A post made while YouTube was not showing the channel says nothing
about its kind (2026-12-20: eleven big plays posted in the feed's dark
days got 2-50 views like everything else then, and the picker refused
every big play, "median 53 views against 587")."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "scripts"))

from shared import sports_flops  # noqa: E402


def _v(day, hour, views, title):
    return {"title": title, "views": views, "format": "sports_moment",
            "age_hours": 100,
            "published_at": f"2026-12-{day:02d}T{hour:02d}:00:00Z"}


def _channel():
    """Twenty days carried by the feed, then five dark ones in which
    every post is a big play."""
    rows, kinds = [], {}
    for d in range(1, 21):
        for h, (k, n) in enumerate([("star_talk", 1100), ("big_play", 1300),
                                    ("ceremony", 240)]):
            t = f"{k} {d} {h}"
            rows.append(_v(d, 8 + h, n + d, t))
            kinds[t] = k
    for d in range(21, 26):
        for h in range(3):
            t = f"dark big play {d} {h}"
            rows.append(_v(d, 8 + h, 5 + h, t))
            kinds[t] = "big_play"
    return rows, kinds


def test_the_dark_days_are_left_out_and_the_rest_kept():
    rows, _ = _channel()
    kept = sports_flops.lit(rows)
    assert not [v for v in kept if v["title"].startswith("dark")]
    assert len(kept) == 60


def test_a_kind_posted_in_the_dark_is_not_dropped_for_it():
    rows, kinds = _channel()
    dark = {k: v for k, v in kinds.items()}
    # on the raw numbers a kind with most of its posts in the dark looks
    # like a flop; on the posts the feed tested it is the best kind
    only = [v for v in rows if kinds[v["title"]] != "big_play"
            or v["title"].startswith("dark")]
    assert "big_play" in sports_flops.dropped_kinds(only, dark)
    assert "big_play" not in sports_flops.dropped_kinds(
        sports_flops.lit(rows), kinds)


def test_a_kind_that_flops_while_the_feed_is_on_is_still_dropped():
    rows, kinds = _channel()
    assert "ceremony" in sports_flops.dropped_kinds(
        sports_flops.lit(rows), kinds)


def test_a_post_that_ran_in_a_dark_week_still_counts():
    rows, _ = _channel()
    rows.append(_v(23, 20, 1015, "the one the feed carried"))
    assert "the one the feed carried" in [
        v["title"] for v in sports_flops.lit(rows)]


def test_too_few_posts_to_tell_changes_nothing():
    rows = [_v(1, h, 3, f"t{h}") for h in range(6)]
    assert sports_flops.lit(rows) == rows


def test_the_picker_reads_only_tested_posts():
    import inspect
    import sports_samples
    assert "sports_flops.lit(" in inspect.getsource(sports_samples._judged)
