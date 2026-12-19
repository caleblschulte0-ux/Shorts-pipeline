"""Operator, 2026-12-12, after three 3D shorts built the same way (the headline, the headline again with a date, two
facts, "Would you ...?"): "the scripts are still pretty weak". From STORY_SINCE a script carries an IDEA BRIEF written
before any line (the repo's story-first playbook, sections 4-5): what a viewer believes, what is really true, the ONE
question the opening leaves open, the late line that answers it, five different hooks; every line teaches something
new; and the cold readers must find the loop, see it paid off late, find no repeats and no could-end-anything
question. Offline."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools/data3d/store"))
import story_gate as G  # noqa: E402

LINES = ["Jellyfish shut down four nuclear reactors in France.",
         "In August 2025, engineers at the Gravelines nuclear plant watched a pink swarm pour into its cooling water.",
         "The jellyfish jammed the plant's giant filter drums until four reactors switched themselves off.",
         "It wasn't a fluke: one year later, a new swarm knocked out three of its six reactors.",
         "Scientists say the warming North Sea turns a few jellyfish into giant swarms. Would you swim in it?"]
BRIEF = {"belief": "a nuclear plant is the toughest machine people build", "surprise": "a soft animal with no brain stops it",
         "question": "how can jellyfish stop a reactor?", "payoff": "the warming sea breeds swarms big enough to choke the intake",
         "payoff_line": 5, "hooks": ["a", "b", "c", "d", "e"]}


def script(date, **kw):
    s = {"pick": {"date": date}, "lines": list(LINES), "links": ["so", "so", "but", "so"]}
    s.update(kw)
    return s


def test_a_story_picked_before_the_ruling_is_not_rejudged():
    assert G.story_problems(script("2026-12-11")) == []


def test_no_brief_no_story():
    ps = G.story_problems(script(G.STORY_SINCE))
    for k in G.BRIEF:
        assert any(f"no {k!r}" in p for p in ps), k
    assert any("hook concepts" in p for p in ps) and any("payoff_line" in p for p in ps) and any("learns" in p for p in ps)


def test_a_full_brief_passes_the_floor():
    s = script(G.STORY_SINCE, brief=dict(BRIEF), learns=["1", "2", "3", "4", "5"])
    assert G.story_problems(s) == []


def test_the_payoff_comes_late_and_the_hooks_differ():
    s = script(G.STORY_SINCE, brief=dict(BRIEF, payoff_line=2, hooks=["same"] * 5), learns=["1", "2", "3", "4", "5"])
    ps = G.story_problems(s)
    assert any("payoff_line 2" in p for p in ps) and any("1 hook concepts" in p for p in ps)


def test_two_lines_that_teach_the_same_thing_are_a_repeat():
    s = script(G.STORY_SINCE, brief=dict(BRIEF), learns=["1", "2", "2", "4", "5"])
    assert any("teach the same thing" in p for p in G.story_problems(s))


def test_line_two_may_not_be_the_headline_again():
    lines = ["Jellyfish shut down a nuclear plant in France.", "Last August a pink jellyfish swarm shut down the French nuclear plant."] + LINES[2:]
    s = script(G.STORY_SINCE, lines=lines, brief=dict(BRIEF), learns=["1", "2", "3", "4", "5"])
    assert any("line 2 repeats the hook" in p for p in G.story_problems(s))


GOOD = ('{"retell": "x", "twist": "x", "payoff": "x", "chain": "x", "cut": [], "physical": [], "pictures": ["1","2","3","4","5"], '
        '"unshowable": [], "stiff": [], "score": 85, "pass": true, "loop": "how can a jellyfish stop a reactor?", '
        '"answered_at": 5, "repeats": [], "generic_question": false}')


def test_the_cold_readers_must_find_a_loop_paid_off_late():
    assert G.parse(GOOD, lines=5, story=True)["pass"]
    assert not G.parse(GOOD.replace('"loop": "how can a jellyfish stop a reactor?"', '"loop": ""'), lines=5, story=True)["pass"]
    assert not G.parse(GOOD.replace('"answered_at": 5', '"answered_at": 2'), lines=5, story=True)["pass"]
    assert not G.parse(GOOD.replace('"repeats": []', '"repeats": [2]'), lines=5, story=True)["pass"]
    assert not G.parse(GOOD.replace('"generic_question": false', '"generic_question": true'), lines=5, story=True)["pass"]
    # an older story's readers are not asked, so they are not held to it
    assert G.parse(GOOD.replace('"loop": "how can a jellyfish stop a reactor?"', '"loop": ""'), lines=5)["pass"]


def test_the_readers_are_asked_the_new_questions_only_for_a_new_story():
    new, old = script(G.STORY_SINCE, title="t"), script("2026-12-11", title="t")
    for k in ("answered_at", "generic_question", "repeats"):
        assert k in G.prompt_for(new) and k not in G.prompt_for(old), k


def test_the_floor_is_wired_into_the_check():
    import inspect
    assert "story_problems(script)" in inspect.getsource(G.problems)
