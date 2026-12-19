"""caaleb, 2026-12-07, of the tick video: "what the fuck happened to our animations?" and "shit clipping into each
other ... things are sitting weird". The physical gate gained FIT (a worn thing sits on him, no ear through it) and
BODY (he moves more than one arm), and PROPS lost a loophole: a touch entry "stump:" matched every name."""
import ast
from pathlib import Path

STORE = Path(__file__).resolve().parents[1] / "tools/data3d/store"


def test_the_physical_gate_runs_fit_and_body():
    src = (STORE / "shots.py").read_text()
    gate = src[src.index('if os.environ.get("PHYS")'):src.index('sys.exit(0 if all(_ph.values()) else 3)')]
    assert "fit.worn(" in gate and "fit.body(" in gate


def _pairs(allow):
    src = (STORE / "clipping.py").read_text()
    line = next(l for l in src.splitlines() if l.strip().startswith("pairs = [tuple(p.split"))
    ns = {"allow": allow}; exec(line.strip(), ns); return ns["pairs"]


def test_a_bare_name_no_longer_lets_a_prop_pass_through_everything():
    assert _pairs(("stump:", "pine:", "dinner")) == []
    assert _pairs(("ice cloud:far peak",)) == [("ice cloud", "far peak")]


def test_fit_thresholds_are_physical():
    tree = ast.parse((STORE / "fit.py").read_text())
    v = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets
         if isinstance(t, ast.Name) and isinstance(n.value, ast.Constant)}
    assert v["GAP"] <= 0.03 and v["MOVE_M"] >= 0.1 and v["TURN_DEG"] >= 15
