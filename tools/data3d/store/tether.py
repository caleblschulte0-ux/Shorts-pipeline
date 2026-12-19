"""TETHER: everything that joins two things stays joined (caaleb 2026-12-12, of the jellyfish fire hose: "the hose doesn't
connect to the bottom of it, or the part that's in his hand ... we take so many shortcuts in our animations").

Two measurements, both run in the PHYS gate:
  ENDS   every line made with s.tether has both ends on the things it joins, on every frame (within END_M).
  LOOSE  a hose, rope, cable, halyard, leash or chain built BY HAND (capsules, cylinders) that moves is refused: a
         hand-built line is drawn once, between where its ends were on one frame, and the moment either end moves it
         leaves the nozzle, the tank or the hand. Build it with s.tether. A hand-built line that never moves (a fence
         wire between two posts, a power line between poles) passes.
"""
import bpy
from mathutils import Vector

END_M = 0.01                     # metres: an end further than this from its anchor has come off
LINES = ("hose", "rope", "cable", "halyard", "leash", "chain", "tow line", "lanyard", "tube line", "wire run")
NOT_LINES = ("cable tray", "chain link fence", "chainsaw", "rope ladder rung", "hose reel", "hose nozzle barrel", "hose nozzle tip",
             "hose nozzle collar", "hose jet", "rope coil", "hose hydrant")   # rigid hardware and effects, not lines
MOVE_M = 0.01


def _is_line(name):
    n = name.lower()
    return any(w in n for w in LINES) and not any(w in n for w in NOT_LINES)


def _end(e, at):
    return (e.matrix_world @ at) if hasattr(e, "matrix_world") else Vector(e)


def check(nf, tethers=(), name="shot"):
    sc = bpy.context.scene; ok = True
    mine = {t["obj"].name for t in tethers}
    # ENDS
    worst = {}
    for f in range(1, nf + 1, 3):
        sc.frame_set(f); bpy.context.view_layer.update()
        for t in tethers:
            pts = t["obj"].data.splines[0].points
            for k, (p, e, at) in enumerate(((pts[0], t["a"], t["a_at"]), (pts[-1], t["b"], t["b_at"]))):
                d = (t["obj"].matrix_world @ Vector(p.co[:3]) - _end(e, at)).length
                key = (t["obj"].name, k)
                if d > worst.get(key, (0, 0))[0]: worst[key] = (d, f)
    for (n, k), (d, f) in sorted(worst.items()):
        if d > END_M:
            ok = False
            print(f"TETHER {name}: {n} {'first' if k == 0 else 'last'} end {d * 100:.1f} cm off what it holds at f{f} -> FAIL", flush=True)
    # LOOSE
    cand = [o for o in sc.objects if o.type in ('MESH', 'CURVE') and o.name not in mine and _is_line(o.name)
            and not (o.parent and o.parent.name in mine)]
    sc.frame_set(1); bpy.context.view_layer.update()
    p0 = {o.name: o.matrix_world.translation.copy() for o in cand}; moved = {}
    for f in range(1, nf + 1, 3):
        sc.frame_set(f); bpy.context.view_layer.update()
        for o in cand:
            if (o.matrix_world.translation - p0[o.name]).length > MOVE_M:
                moved.setdefault(o.name, f)
    sc.frame_set(1)
    for n, f in sorted(moved.items()):
        ok = False
        print(f"TETHER {name}: {n} is a hand-built line that moves (from f{f}) -> FAIL: its ends leave what they join; build it with s.tether", flush=True)
    if ok:
        print(f"TETHER {name}: {len(tethers)} tethered lines hold both ends, {len(cand)} hand-built lines stay put -> OK", flush=True)
    return ok
