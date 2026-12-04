"""THE HOOK TITLE IS NOT ON HIS FACE (judge, 2026-12-04, on the tarantulas: "the hook title sits on top of Data's face
and glasses"). A 3D story with `hook_text` lays that title big at the top of shot 1 and the cold-open shot
(tools/data3d/story/assemble.py). The director's hero() checks where his crown lands in those shots and lowers his
face under the title when it would sit on it. These tests hold the two ends together without Blender."""
import ast, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "tools" / "data3d"
DIRECTOR = (ROOT / "store" / "director.py").read_text()
ASSEMBLE = (ROOT / "story" / "assemble.py").read_text()


def _const(src, name):
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} not found")


def test_hero_checks_the_title():
    tree = ast.parse(DIRECTOR)
    hero = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "hero")
    calls = {getattr(c.func, "attr", None) for c in ast.walk(hero) if isinstance(c, ast.Call)}
    assert "_under_title" in calls, "hero() must keep the hook title off his face"


def test_the_title_band_covers_two_lines_of_the_title():
    top = _const(ASSEMBLE, "HOOK_TOP")
    size = int(re.search(r"Style: Title,[^,]+,(\d+),", ASSEMBLE).group(1))
    bottom_px = top + 2 * size * 1.2                 # two lines, with leading
    assert (1 - _const(DIRECTOR, "TITLE_V")) * 1920 >= bottom_px, "TITLE_V must sit under two lines of the title"


def test_only_the_title_shots_move():
    fn = next(n for n in ast.walk(ast.parse(DIRECTOR)) if isinstance(n, ast.FunctionDef) and n.name == "_under_title")
    src = ast.get_source_segment(DIRECTOR, fn)
    assert "hook_text" in src and "cold_open_shot" in src
