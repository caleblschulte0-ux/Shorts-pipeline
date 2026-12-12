"""caaleb 2026-12-12, of the orange 3D short: "those fucking times where 90% of this frame is dirt ... our framing and
where we put our camera, where we put our subjects, how things sit in the frame, it's atrocious", and of every cold
open: "give it a couple seconds to fucking breathe before you switch to something else".

store/floor.py measures the share of the frame the lens spends on the ground he stands on (FLOOR), shots.py fails a
held shot over FLOOR_MAX, and story/assemble.py holds the cold open COLD_S long enough to read."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "tools" / "data3d" / "store"
sys.path.insert(0, str(STORE))


def _const(path, name):
    return float(re.search(rf"^{name} = ([0-9.]+)", path.read_text(), re.M).group(1))


def test_floor_is_calibrated_on_the_frames_caaleb_named():
    named = {"orange 1, the opening": 0.43, "orange 3, the gravel yard": 0.45, "orange 2, the boardwalk": 0.52}
    passed = {"pozzuoli 1, the rising slab": 0.27, "pozzuoli 3, the cut-away": 0.09}
    mx = _const(STORE / "floor.py", "FLOOR_MAX")
    assert max(passed.values()) < mx < min(named.values())
    assert _const(STORE / "floor.py", "KNEE") == 0.3 and _const(STORE / "floor.py", "UP") == 0.8, \
        "the numbers above were measured at these settings"


def test_floor_runs_in_the_shot_harness_and_stops_a_held_shot():
    src = (STORE / "shots.py").read_text()
    assert "_floor.append(floor.share(sc, sc.camera, data))" in src
    i = src.index("_floor.append("); j = src.index("if os.path.exists(path) and os.path.getmtime(path) > SOURCE_MTIME: continue")
    assert i < j, "measured on every frame looked at, also when its png is already there"
    k = src.index("fails the FLOOR check"); assert "raise SystemExit" in src[k - 120:k]
    assert "floor.check(_floor" in src and "_bind" in src[src.index("floor.check(_floor") - 10:k]


def test_the_proof_loop_reads_the_floor_line():
    loop = (STORE / "proof_loop.py").read_text()
    rx = re.search(r'CHECKS = re\.compile\(r"(.*)"\)', loop).group(1)
    assert re.match(rx, "FLOOR shot 1: x -> FAIL")


def test_the_cold_open_breathes():
    cold = _const(ROOT / "tools" / "data3d" / "story" / "assemble.py", "COLD_S")
    assert cold >= 2.5, "1.3 s of the most violent frames was a blur nobody could read"


def test_a_lens_looking_at_the_ground_fails_and_one_on_him_passes():
    bpy = pytest.importorskip("bpy")
    import floor
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 6, 1.5)); bpy.context.active_object.scale = (8, 1, 3)   # the event, a wall
    arm = bpy.data.objects.new("arm", None); sc.collection.objects.link(arm)
    cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    data = type("D", (), {"arm": arm})()

    def aim(loc, at):
        cam.location = loc; cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.view_layer.update()
        return floor.share(sc, cam, data)

    down = aim((0, -3, 3.0), (0, 1, 0))        # high, looking down at the ground
    level = aim((0, -3, 0.6), (0, 6, 1.2))     # low, on the wall
    assert down > floor.FLOOR_MAX > level
    assert not floor.check([down] * 3) and floor.check([level] * 3)


def test_the_first_caption_does_not_repeat_the_hook_title():
    src = (ROOT / "tools" / "data3d" / "story" / "assemble.py").read_text()
    assert "all(_k(w) in _HOOKW for w in c): continue" in src, \
        "jellyfish 2026-12-11: the title and the caption 'JELLYFISH SHUT DOWN' stacked over Data, the same words twice"


def test_a_short_is_cut_from_wide_medium_and_close():
    import shot_sizes as S
    one_size = {1: 0.3, 2: 0.3, 3: 0.3, 4: 0.3, 5: 0.3}          # kipnuk: "5/16 of the screen at almost all times"
    assert len(S.problems(one_size)) >= 3
    cut = {1: 0.14, 2: 0.26, 3: 0.13, 4: 0.27, 5: 0.45}
    assert S.problems(cut) == []
    src = "def shot1():\n    s.hero(u=0.3, height=0.14, face_v=0.5)\ndef shot2():\n    s.hero(u=0.3)\n"
    assert S.heights(src) == {1: 0.14, 2: 0.42}
    assert S.owed({"pick": {"date": "2026-12-01"}}, "") == []


def test_the_ship_run_refuses_one_size():
    src = (ROOT / "tools" / "data3d" / "daily" / "ship.py").read_text()
    assert "shot_sizes.owed(script, src) + look_owed(story, script)" in src
