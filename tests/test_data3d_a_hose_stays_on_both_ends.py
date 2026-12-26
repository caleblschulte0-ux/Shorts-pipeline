"""caaleb, 2026-12-12, of the jellyfish fire hose: "the hose doesn't connect to the bottom of it, or the part that's in
his hand ... we take so many shortcuts in our animations". A line joining two things is built with s.tether, whose
ends ride the two things every frame, and the PHYS gate's TETHER refuses a hand-built line that moves."""
import importlib
import sys
from pathlib import Path

import pytest

STORE = Path(__file__).resolve().parents[1] / "tools/data3d/store"


def test_the_physical_gate_runs_tether():
    src = (STORE / "shots.py").read_text()
    gate = src[src.index('if os.environ.get("PHYS")'):src.index('sys.exit(0 if all(_ph.values()) else 3)')]
    assert "tether.check(" in gate


def test_the_director_keys_tethers_after_every_hand_has_moved():
    src = (STORE / "director.py").read_text()
    done = src[src.index("    def done(self):"):]
    assert done.index("d.finish()") < done.index("self._key_tethers()")
    assert "tethers=" in done


def test_a_hose_rides_the_hand_and_a_hand_built_one_is_refused():
    bpy = pytest.importorskip("bpy")
    from mathutils import Vector
    sys.path.insert(0, str(STORE))
    tether = importlib.import_module("tether")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; nf = 30
    noz = bpy.data.objects.new("nozzle", None); sc.collection.objects.link(noz)
    for f in (1, nf):
        noz.location = (0, 0, 1.0) if f == 1 else (1.5, 0.5, 1.4); noz.keyframe_insert("location", frame=f)
    tank = (3.0, 0.0, 0.2)

    class Shot:            # just what tether needs from director.Shot
        NF = nf; sc = bpy.context.scene

    D = importlib.import_module("director")
    s = Shot(); s.tether = D.Shot.tether.__get__(s); s._key_tethers = D.Shot._key_tethers.__get__(s)
    s.tether_end = D.Shot.tether_end
    s.tether("fire hose", noz, tank, r=0.02, sag=0.2)
    s._key_tethers()
    assert tether.check(nf, s._tethers, name="test")
    # the old way: a hose segment parented to the nozzle, drawn once
    me = bpy.data.meshes.new("seg"); me.from_pydata([(0, 0, 0), (0.1, 0, 0), (0, 0.1, 0)], [], [(0, 1, 2)])
    seg = bpy.data.objects.new("hose nozzle hose 0", me); sc.collection.objects.link(seg); seg.parent = noz
    assert not tether.check(nf, s._tethers, name="test")
    # a fence wire between two posts never moves, and passes
    bpy.data.objects.remove(seg)
    me2 = bpy.data.meshes.new("w"); me2.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    wire = bpy.data.objects.new("field fence wire run", me2); sc.collection.objects.link(wire)
    assert tether.check(nf, s._tethers, name="test")
