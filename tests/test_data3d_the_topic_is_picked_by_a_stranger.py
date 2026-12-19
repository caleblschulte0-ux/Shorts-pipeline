"""Operator, 2026-11-30: "What's picking these topics? ... it's still a video about tumbleweeds." The nightly run
wrote one topic and took it. tools/data3d/daily/pick.py: a batch with stakes, ranked blind, and code decides."""
import datetime, importlib.util, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pick", ROOT / "tools/data3d/daily/pick.py"); pick = importlib.util.module_from_spec(spec); spec.loader.exec_module(pick)
Y = datetime.date.today().year


def cand(i, **kw):
    c = {"id": i, "hook": "h", "story": "s", "seen": "p", "stake": "threat", "when": Y, "sources": ["https://example.org"],
         "beats": [f"picture {k}" for k in range(pick.BEATS)],
         "question": "Why are hailstones getting bigger?", "data": {"finding": "grapefruit-size hail is 3 times as common", "publisher": "NOAA", "url": "https://example.org"},
         "w5": {k: k for k in pick.W5}}; c.update(kw); return c


def batch(n=10, **kw): return {"date": "2099-01-01", "candidates": [cand(f"c{k}", **kw) for k in range(n)]}


def test_one_idea_is_not_a_batch():
    assert any("at least" in p for p in pick.problems(batch(1), {"stories": []}))
    assert pick.problems(batch(10), {"stories": []}) == []


def test_a_curiosity_with_no_stake_is_refused_before_any_brain():
    assert any("stake" in p for p in pick.problems(batch(10, stake="neat"), {"stories": []}))


def test_history_and_repeats_are_refused():
    assert any("history" in p for p in pick.problems(batch(10, when=Y - 9), {"stories": []}))
    assert any("already made" in p for p in pick.problems(batch(10), {"stories": [{"slug": "c3"}]}))


def test_code_decides_from_the_strangers_numbers():
    raw = {"ranking": [{"id": "c1", "stop": 9, "send": 9, "so_what": True, "message_to_friend": "lol", "learn": 8, "rare": 8, "mine": 7, "why_score": 8},
                       {"id": "c2", "stop": 8, "send": 6, "so_what": False, "message_to_friend": "look at this", "learn": 8, "rare": 8, "mine": 7, "why_score": 8},
                       {"id": "c3", "stop": 9, "send": 8, "so_what": False, "message_to_friend": "", "learn": 8, "rare": 8, "mine": 7, "why_score": 8},
                       {"id": "c4", "stop": 6, "send": 9, "so_what": False, "message_to_friend": "wow", "learn": 8, "rare": 8, "mine": 7, "why_score": 8},
                       {"id": "zz", "stop": 10, "send": 10, "so_what": False, "message_to_friend": "x", "learn": 8}]}
    d = pick.decide(batch(10), raw)
    assert d["ok"] and d["pick"] == "c2" and d["order"] == ["c2"]          # "so what", nothing to send, under 7, not a candidate: all out
    none = pick.decide(batch(10), {"ranking": [{"id": "c1", "stop": 5, "send": 5, "so_what": False, "message_to_friend": "x", "learn": 8}]})
    assert not none["ok"] and none["pick"] is None and none["why_not"]


def test_the_stranger_is_not_told_whose_videos_these_are():
    low = pick.PROMPT.lower()
    for w in (" our ", " we ", "3d", "mascot", "pipeline", "explainer"): assert w not in low, w


def test_a_new_daily_story_must_name_its_pick_and_old_ones_are_left_alone():
    used = json.loads((ROOT / "tools/data3d/daily/used.json").read_text())
    for s in used["stories"]:
        sc = json.loads((ROOT / "tools/data3d/stories" / s["slug"] / "script.json").read_text()); assert pick.check(sc, used) == []
    assert pick.check({"slug": "brand_new", "pipeline": "daily"}, used)
    assert pick.check({"slug": "legacy_story"}, used) == []
    assert pick.check({"slug": "brand_new", "pipeline": "daily", "pick": {"date": "1999-01-01"}}, used)


def test_it_is_wired_into_the_ship_run_and_the_nightly_readme():
    assert "daily/pick.py check" in (ROOT / ".github/workflows/data3d_ship.yml").read_text()
    assert "pick.py rank" in (ROOT / ".github/workflows/data3d_pick.yml").read_text()
    assert "data3d_pick" in (ROOT / "tools/data3d/daily/README.md").read_text()


def test_a_second_batch_the_same_day_keeps_the_first_batchs_picks_valid():
    """2026-12-05: a second batch was ranked for the third video and written over <date>.pick.json; the yellowstone
    polish then died in cfg because its pick was in the first batch. The earlier batch is kept as <date>.<name>.pick.json
    and still counts."""
    used = {"stories": []}
    for slug in ("yellowstone", "meteorite"):
        sc = json.loads((ROOT / "tools/data3d/stories" / slug / "script.json").read_text())
        assert pick.check(sc, used) == [], slug
    sc = json.loads((ROOT / "tools/data3d/stories/yellowstone/script.json").read_text()); sc["pick"] = dict(sc["pick"], id="never_ranked")
    assert pick.check(sc, used)


def test_from_why_since_a_topic_is_a_why_about_a_thing_you_can_see_changing():
    """operator, 2026-12-06: "why is hail getting bigger? That's a good idea" and the car-key batch "all bad"."""
    doc = {"date": pick.WHY_SINCE, "candidates": [{"id": "hail"}, {"id": "keys"}]}
    base = {"stop": 9, "send": 9, "so_what": False, "message_to_friend": "look", "learn": 8, "rare": 8, "pictures": 8}
    raw = {"ranking": [dict(base, id="keys", mine=9, why_score=2), dict(base, id="hail", mine=2, why_score=9)]}
    res = pick.decide(doc, raw)
    assert res["order"] == ["hail"]                     # MINE no longer refuses; WHY does
    old = pick.decide({"date": "2026-12-05", "candidates": doc["candidates"]}, raw)
    assert "keys" in old["order"]                       # earlier batches judged as they were


def test_the_question_starts_with_why_or_how_and_the_seeds_reach_the_stranger():
    c = {"id": "x", "question": "What did thieves steal?"}
    doc = {"date": pick.WHY_SINCE, "candidates": [c]}
    assert any("Why or How" in p for p in pick.problems(doc, {"stories": []}))
    s = pick.seeds()
    assert "hailstones" in s and "car without the key" in s
    assert "{seeds}" in pick.PROMPT


def test_a_trailing_comma_in_the_strangers_reply_does_not_lose_the_pick():
    """2026-12-09: a ranking with one trailing comma failed the whole pick run"""
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location("pick", pathlib.Path(__file__).parents[1] / "tools/data3d/daily/pick.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert m._json('ranking: {"ranking": [{"id": "a", "stop": 8,},], "x": 1}') == {"ranking": [{"id": "a", "stop": 8}], "x": 1}
