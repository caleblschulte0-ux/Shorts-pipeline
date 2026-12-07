"""A 3D short's script is judged as a STORY before a shot is built (caaleb 2026-11-23: "Ok but why do our scripts
suck"). Lightning's payoff did not pay off its title and honey's first draft was three beats of trivia; every gate we
had looked at the picture. Offline: no brain is called here."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "tools" / "data3d" / "store"
sys.path.insert(0, str(STORE))
import story_gate as G  # noqa: E402

S = {"title": "T", "lines": ["hook", "a", "b", "c"], "links": ["so", "but", "so"]}


def test_a_line_must_follow_from_the_one_before():
    assert G.link_problems(S) == []
    assert G.link_problems(dict(S, links=["so", "and then", "so"]))
    assert G.link_problems(dict(S, links=["so", "but"])), "one link per line after the hook"
    assert G.link_problems({k: v for k, v in S.items() if k != "links"})


def test_no_verdict_or_a_stale_one_blocks(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "STORIES", tmp_path); (tmp_path / "new").mkdir()
    assert any("no story verdict" in p for p in G.problems("new", S))
    (tmp_path / "new" / G.NAME).write_text(json.dumps({"key": G.key(S), "pass": True}))
    assert G.problems("new", S) == []
    assert any("older script" in p for p in G.problems("new", dict(S, lines=["hook", "a", "b", "changed"])))
    (tmp_path / "new" / G.NAME).write_text(json.dumps({"key": G.key(S), "pass": False, "score": 60, "cut": [3]}))
    assert any("failed" in p for p in G.problems("new", S))


def test_a_pass_needs_a_twist_the_bar_and_nothing_to_cut():
    good = '{"retell": "x", "twist": "y", "payoff": "z", "cut": [], "score": 80, "pass": true}'
    assert G.parse(good)["pass"]
    assert not G.parse(good.replace('"twist": "y"', '"twist": ""'))["pass"]
    assert not G.parse(good.replace('"cut": []', '"cut": [3]'))["pass"]
    assert not G.parse(good.replace('"score": 80', '"score": 70'))["pass"]
    assert G.parse("no json") is None


def test_shots_refuse_to_build_a_script_that_is_not_a_story():
    src = (STORE / "shots.py").read_text()
    assert "story_gate.problems(STORY, SCRIPT)" in src
    assert src.index("story_gate.problems(STORY, SCRIPT)") < src.index("# ---------------------------------------------------------------- timing from the voice")


def test_only_old_stories_are_grandfathered_and_the_list_only_shrinks():
    have = {p.name for p in (ROOT / "tools" / "data3d" / "stories").iterdir() if (p / "script.json").exists()}
    assert G.GRANDFATHERED <= have, "a grandfathered story that no longer exists comes off the list"
    assert "honey" not in G.GRANDFATHERED


def test_a_line_that_cannot_be_a_physical_event_fails_the_story():
    """2026-11-23: honey's lab tests and prices could only be props on tables, and the board failed every shot"""
    good = '{"retell": "x", "twist": "y", "payoff": "z", "cut": [], "physical": [], "score": 80, "pass": true}'
    assert G.parse(good)["pass"]
    assert not G.parse(good.replace('"physical": []', '"physical": [3]'))["pass"]
    assert "big physical event in a real place" in G.PROMPT


def test_a_script_is_said_not_written():
    """operator 2026-12-06, "Our scripts suck": the links were obeyed with the words ("But ... So ... So ... But ...",
    "So how? Near Bordeaux, ..."). A link is the logic between lines; a person has to be able to say every line."""
    new = {"pick": {"date": "2026-12-06"}}
    stiff = dict(new, lines=["A spoon's worth of plastic is in your brain.", "But it didn't start there.",
                             "So the flakes ride your blood.", "So they pile up.", "But it is growing."])
    ps = G.voice_problems(stiff)
    assert ps and "line 2 opens on 'but'" in ps[0] and "line 5 opens on 'but'" in ps[0]
    assert any("clears its throat" in p for p in G.voice_problems(dict(new, lines=["hook", "So how? The fire got hot."])))
    said = dict(new, lines=["There's a plastic spoon in your head.", "It started as a water bottle.",
                            "Sun and waves crack it into flakes too small to see.", "But your blood carries them in.",
                            "And brains from 2024 hold half again what brains from 2016 did."])
    assert G.voice_problems(said) == [] or all("opens on" in p for p in G.voice_problems(said)) and len(G.voice_problems(said)) == 1
    assert G.voice_problems(dict(said, lines=said["lines"][:4])) == [], "one connector opener is fine"
    assert G.voice_problems(dict(stiff, pick={"date": "2026-12-05"})) == [], "older stories are not re-judged"
    good = '{"retell": "x", "twist": "y", "payoff": "z", "cut": [], "stiff": [], "score": 80, "pass": true}'
    assert G.parse(good)["pass"]
    assert not G.parse(good.replace('"stiff": []', '"stiff": [2]'))["pass"], "a cold reader who trips on a line fails it"
    assert "stiff" in G.PROMPT


def test_the_readers_are_told_the_closing_question_is_the_house_rule():
    """every closing must end on a short question (test_a_3d_short_ends_on_a_question, the operator's rule), and the
    cold readers marked that same question down as "a dodge, not a payoff" in nearly every verdict of 2026-12-07's
    tick drafts: two rules of this channel fighting each other inside one gate"""
    assert "required comment prompt" in G.PROMPT and "never count the question itself against it" in G.PROMPT
