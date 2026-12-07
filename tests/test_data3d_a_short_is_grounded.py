"""Operator, 2026-12-04, of a freight-train heist and a pickup driven into a card shop: "did we forget this is supposed
to be a data explainer channel ... there's no what, when, where, why, how, who ... are they real men? When did this
happen?" and "not everything needs to be ... all pure data ... but our stories are getting very ungrounded". From
GROUNDED_SINCE a topic is an explainer with a real event as its face, and a script says its five Ws. Offline."""
import datetime, importlib.util, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pick", ROOT / "tools/data3d/daily/pick.py"); pick = importlib.util.module_from_spec(spec); spec.loader.exec_module(pick)
sys.path.insert(0, str(ROOT / "tools/data3d/store"))
import story_gate as G  # noqa: E402
Y = datetime.date.today().year

# the candidate the 2026-12-04 batch was picked from, verbatim in substance
HEIST = {"id": "freight_train_heist", "stake": "villain", "when": Y,
         "hook": "A 21-year-old ran a crew that robbed more than 30 moving freight trains of $22 million in sneakers and tools.",
         "story": "A crew in Southern California climbed onto freight trains and threw out boxes of Nike sneakers.",
         "seen": "boxes of sneakers tumble out beside the tracks", "sources": ["https://www.nbclosangeles.com/x"],
         "beats": ["a", "b", "c", "d", "e"]}
HAIL = {"id": "hail", "stake": "you", "when": Y, "hook": "Hail the size of grapefruit keeps hitting Texas.",
        "story": "Hail damage claims in Texas keep breaking records; the storms are fed by warmer Gulf air.",
        "seen": "a grapefruit-size hailstone punches through a windshield", "sources": ["https://noaa.example/hail"],
        "beats": ["a", "b", "c", "d", "e"], "question": "Why is hail getting bigger?",
        "data": {"finding": "giant hail reports have doubled since 2000", "publisher": "NOAA", "url": "https://noaa.example/hail"},
        "w5": {"who": "Texas drivers", "what": "giant hail", "when": "this spring", "where": "Texas", "why": "warmer Gulf air"}}


def batch(*cs): return {"date": pick.GROUNDED_SINCE, "candidates": [dict(c, id=f"{c['id']}{k}") for k in range(pick.MIN_CANDIDATES) for c in cs]}


def test_the_heist_as_pitched_explains_nothing_and_is_refused_before_any_brain():
    ps = pick.problems(batch(HEIST), {"stories": []})
    for word in ("question", "data.finding", "w5"): assert any(word in p for p in ps), word


def test_no_topic_is_banned_by_name_a_crime_that_explains_passes():
    # operator, 2026-12-04: "we don't need to do anything crazy like, oh, block crime, block heist"
    why = dict(HEIST, question="Why are freight trains so easy to rob?",
               data={"finding": "more than 30 trains hit, $22 million taken", "publisher": "NBC Los Angeles", "url": "https://www.nbclosangeles.com/x"},
               w5={"who": "a crew led by a 21-year-old", "what": "freight train robberies", "when": "November 2026",
                   "where": "Los Angeles", "why": "trains stop in the open and the cars are easy to open"})
    assert pick.problems(batch(why), {"stories": []}) == []


def test_a_grounded_explainer_meets_the_floor():
    assert pick.problems(batch(HAIL), {"stories": []}) == []


def test_old_batches_are_left_alone():
    assert pick.problems({"date": "2026-12-04", "candidates": [dict(HEIST, id=f"h{k}") for k in range(pick.MIN_CANDIDATES)]}, {"stories": []}) == []


def test_the_stranger_scores_what_they_learned_and_code_holds_it():
    assert "LEARN" in pick.PROMPT
    raw = {"ranking": [{"id": "hail0", "stop": 9, "send": 9, "so_what": False, "message_to_friend": "look", "learn": 2},
                       {"id": "hail1", "stop": 8, "send": 7, "so_what": False, "message_to_friend": "look", "learn": 8}]}
    assert pick.decide(batch(HAIL), raw)["order"] == ["hail1"]


SCRIPT = {"pick": {"date": G.GROUNDED_SINCE}, "lines": ["This spring, hail the size of grapefruit smashed cars across Texas.",
                                                       "Drivers in Dallas watched it punch through windshields.", "So why?"],
          "sources": [{"url": "https://noaa.example/hail"}]}


def test_a_script_must_say_its_five_ws_up_front_and_its_finding():
    ps = G.context_problems(SCRIPT)
    assert any("'who'" in p for p in ps) and any("finding" in p for p in ps)
    ok = dict(SCRIPT, context={"who": "drivers in dallas", "what": "hail the size of grapefruit", "when": "this spring",
                               "where": "texas", "why": "so why"},
              data={"finding": "giant hail reports doubled", "source": "https://noaa.example/hail"})
    assert G.context_problems(ok) == []
    late = dict(ok, context=dict(ok["context"], where="so why"))
    assert any("first two lines" in p for p in G.context_problems(late))
    assert G.context_problems(dict(SCRIPT, pick={"date": "2026-12-04"})) == []


def test_the_cold_readers_must_name_all_five_and_what_they_learned():
    good = '{"score": 90, "pass": true, "twist": "t", "cut": [], "physical": [], "unshowable": [], "pictures": ["a"], ' \
           '"context": {"who": "a", "what": "b", "when": "c", "where": "d", "why": "e"}, "learned": "x"}'
    assert G.parse(good, lines=1, ground=True)["pass"]
    bad = good.replace('"when": "c"', '"when": ""')
    assert not G.parse(bad, lines=1, ground=True)["pass"]
    assert not G.parse(good.replace('"learned": "x"', '"learned": ""'), lines=1, ground=True)["pass"]
    assert G.parse(bad, lines=1)["pass"]                      # a story picked before the rule is judged as it was


def test_a_year_before_a_comma_is_a_date_not_a_count():
    # a grounded line says WHEN, and "In May 2024, a jet..." was read as a count of 2024
    assert G.showable_problems({"lines": ["In May 2024, a jet over Myanmar dropped 178 feet in under five seconds."]}) == []
    assert G.numbers("2,500 people")[0][0] == 2500


def test_an_everyday_thing_is_not_picked_however_well_it_explains():
    """operator, 2026-12-05, of a buckled Texas highway that launched a pickup: "no one gives a fuck about some truck
    ramping. Things ramp trucks all the time." """
    assert "RARE" in pick.PROMPT and '"rare": 0-10' in pick.PROMPT
    day = dict(batch(HAIL), date=pick.RARE_SINCE)
    raw = {"ranking": [{"id": "hail0", "stop": 9, "send": 9, "so_what": False, "message_to_friend": "look", "learn": 9, "rare": 2, "mine": 9, "why_score": 8},
                       {"id": "hail1", "stop": 8, "send": 7, "so_what": False, "message_to_friend": "look", "learn": 8, "rare": 8, "mine": 7, "why_score": 8}]}
    assert pick.decide(day, raw)["order"] == ["hail1"]
    raw["ranking"][1]["rare"] = pick.MIN_RARE - 1
    assert not pick.decide(day, raw)["ok"]
    assert pick.decide(dict(day, date="2026-12-05"), raw)["order"] == ["hail0", "hail1"]    # an earlier batch is not re-judged


def test_a_strangers_freak_event_far_away_is_not_picked_however_spectacular(monkeypatch):
    """operator, 2026-12-05, after a sinking city, a meteorite and a geyser blast: "these topics suck I think there is
    just somthing your getting fundamentally wrong". The hits touched the viewer's own life; the far-off spectacles flopped."""
    assert "MINE" in pick.PROMPT and '"mine": 0-10' in pick.PROMPT
    # the floor as it stood until the WHY ruling of the same day (operator 2026-12-06: MINE had taught car keys and scams)
    monkeypatch.setattr(pick, "WHY_SINCE", "2099-01-01")
    day = dict(batch(HAIL), date=pick.MINE_SINCE)
    raw = {"ranking": [{"id": "hail0", "stop": 10, "send": 10, "so_what": False, "message_to_friend": "look", "learn": 9, "rare": 10, "mine": 2},
                       {"id": "hail1", "stop": 8, "send": 7, "so_what": False, "message_to_friend": "look", "learn": 8, "rare": 8, "mine": 7}]}
    assert pick.decide(day, raw)["order"] == ["hail1"]
    raw["ranking"][1]["mine"] = pick.MIN_MINE - 1
    assert not pick.decide(day, raw)["ok"]
    assert pick.decide(dict(day, date="2026-12-05"), raw)["order"] == ["hail0", "hail1"]    # an earlier batch is not re-judged
