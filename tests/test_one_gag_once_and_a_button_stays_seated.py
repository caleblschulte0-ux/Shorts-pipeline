"""Operator, 2026-12-02, of the fake video call 3D short the judge scored 96: "it's definitely not a 96 ... that gag only
is good once, maybe twice ... not very exciting or retention worthy", and "The button sticks to his hand. The button
should be seated on the whatever, and then his hand moves."

Held here: the stranger's look is not ok when a gag repeats across the video; the topic pick refuses a batch that is
not pitched as five different pictures and never picks a one-gag story; the director has a press that keeps the
thing seated, and no daily story written after the ruling carries a pressed thing in his palm."""
import ast, importlib.util, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; D3 = ROOT / "tools" / "data3d"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, D3 / "daily" / f"{name}.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def test_a_gag_in_more_than_two_shots_is_not_a_clean_look():
    look = _load("look"); lines = ["a", "b", "c"]
    shots = [{"shot": i + 1, "problems": [], "props": []} for i in range(3)]
    assert look.verdict({"shots": shots, "repeats": []}, lines)["ok"]
    v = look.verdict({"shots": shots, "repeats": [{"what": "a face comes off a robot head", "shots": [1, 2, 3]}]}, lines)
    assert not v["ok"] and v["repeats"][0]["shots"] == [1, 2, 3]
    assert "repeats" in look.PROMPT and "once, maybe twice" in look.PROMPT


def _cand(i, beats):
    return {"id": i, "hook": "h", "story": "s", "seen": "p", "stake": "money", "when": 2026, "sources": ["u"], "beats": beats}


def test_a_candidate_is_pitched_as_five_different_pictures():
    pick = _load("pick"); five = [f"picture {k}" for k in range(5)]
    doc = {"date": "2026-12-03", "candidates": [_cand(f"c{k}", five) for k in range(pick.MIN_CANDIDATES)]}
    assert pick.problems(doc, {"stories": []}) == []
    doc["candidates"][0]["beats"] = five[:3]; doc["candidates"][1]["beats"] = ["same"] * 5
    ps = pick.problems(doc, {"stories": []})
    assert any("c0" in p and "beats" in p for p in ps) and any("c1" in p and "same picture" in p for p in ps)


def test_a_one_gag_story_is_never_the_pick():
    pick = _load("pick"); five = [f"picture {k}" for k in range(5)]
    doc = {"date": "2026-12-03", "candidates": [_cand("twist", five), _cand("varied", five)]}
    raw = {"ranking": [{"id": "twist", "stop": 10, "send": 10, "pictures": 3, "so_what": False, "message_to_friend": "wow"},
                       {"id": "varied", "stop": 8, "send": 7, "pictures": 8, "so_what": False, "message_to_friend": "look"}]}
    res = pick.decide(doc, raw)
    assert res["pick"] == "varied" and "twist" not in res["order"]


def test_the_director_presses_a_thing_that_stays_seated():
    src = (D3 / "store" / "director.py").read_text(); tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "press")
    body = ast.get_source_segment(src, fn)
    assert "depth" in [a.arg for a in fn.args.args] and "reach" in body and "keyframe_insert" in body
    assert "self.move(o" not in body and "self.handle(" not in body        # the thing never rides his palm


def test_no_new_story_carries_a_button_in_his_palm():
    used = {s["slug"]: s.get("date", "") for s in json.loads((D3 / "daily" / "used.json").read_text())["stories"]}
    for f in (D3 / "stories").glob("*/shots.py"):
        slug = f.parent.name
        if slug in used and used[slug] <= "2026-12-02": continue       # made before the ruling: left as posted
        if not (f.parent / "script.json").exists() or json.loads((f.parent / "script.json").read_text()).get("pipeline") != "daily": continue
        for m in re.finditer(r"s\.handle\(\s*(\w+)", f.read_text()):
            assert not re.search(r"btn|button|lever|plunger|switch|key\b", m.group(1), re.I), f"{slug}: s.handle({m.group(1)}...) carries a fixed thing; use s.press"
