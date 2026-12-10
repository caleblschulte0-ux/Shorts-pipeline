"""2026-12-09: the picker chose eleven of 192 fresh posts, the judge passed
one, and the run stopped at "shipped 1/6" with an hour of its job left.
A run whose picks are spent picks again from the untried posts, inside a
time budget, and the channel has a third, late top-up."""
from __future__ import annotations

import re
from pathlib import Path

from scripts import run_sports as rs

ROOT = Path(__file__).resolve().parents[1]


def _posts(n, tag="p"):
    return [{"url": f"https://x/{tag}{i}", "sub": f"s{i}"} for i in range(n)]


def test_spent_picks_pick_again_from_untried_posts():
    fresh = _posts(10)
    asked = []

    def pick(left, n):
        asked.append([c["url"] for c in left])
        return left[:2]

    got = list(rs.candidates(fresh[:3], fresh, 5, started=0.0, pick=pick,
                             clock=lambda: 0.0, rounds=2))
    urls = [c["url"] for c in got]
    assert urls == [c["url"] for c in fresh[:7]]
    assert len(set(urls)) == len(urls)               # nothing tried twice
    assert not set(asked[0]) & set(urls[:3])         # only untried go back


def test_the_caller_stopping_stops_the_repick():
    calls = []
    gen = rs.candidates(_posts(2), _posts(10), 5, started=0.0,
                        pick=lambda l, n: calls.append(1) or l,
                        clock=lambda: 0.0)
    for i, _ in enumerate(gen):
        if i == 1:
            break                                    # the day is full
    assert not calls


def test_no_new_candidate_after_the_budget():
    t = [0.0]

    def clock():
        t[0] += 60 * 60
        return t[0]

    got = list(rs.candidates(_posts(5), _posts(5), 5, started=0.0,
                             clock=clock, budget_s=rs.BUDGET_S,
                             pick=lambda l, n: l))
    assert 0 < len(got) < 5
    assert rs.BUDGET_S < 150 * 60 - 20 * 60          # room to commit the log


def test_the_main_loop_uses_it():
    src = (ROOT / "scripts" / "run_sports.py").read_text()
    assert re.search(r"for c in candidates\(picks, fresh", src)


def test_three_runs_a_day():
    wf = (ROOT / ".github" / "workflows" / "sports.yml").read_text()
    assert len(re.findall(r"- cron: '", wf)) >= 3


def test_the_per_sub_cap_holds_across_picks():
    from scripts import sports_samples as ss
    mma = [{"url": f"https://x/m{i}", "sub": "MMA"} for i in range(20)]
    nba = [{"url": f"https://x/n{i}", "sub": "nba"} for i in range(20)]
    first = mma[:ss.PER_SUB]
    got = list(rs.candidates(first, mma + nba, 5, started=0.0,
                             pick=lambda l, n: l[:6], clock=lambda: 0.0))
    assert sum(c["sub"] == "MMA" for c in got) == ss.PER_SUB
    assert any(c["sub"] == "nba" for c in got)
