"""FLOOR: the frame is mostly dirt (caaleb 2026-12-12, of the orange short: "those fucking times where 90% of this
frame is dirt ... our framing and where we put our camera, where we put our subjects, how things sit in the frame,
it's atrocious. We have no movie director mindset").

The orange's opening and its quarry beat were a lens up high looking down at Data, small, over a field of stones and
gravel; EMPTY passed both, because textured gravel is not SMOOTH. What was wrong is not texture, it is WHERE THE LENS
LOOKS: a director spends the frame on the subject and the event, and the ground he stands on is a strip.

What is measured: a grid of rays from the lens through the frame (NX x NY, the frame at phone proportions). A ray is
FLOOR when the first thing it hits is no higher than KNEE above his feet, is not part of him, and is either ground
(an upward-facing surface, normal z >= UP, moving or not) or a low, still thing lying on it (stones, grass, a kerb:
normal z > 0.3 and nothing keys it). Walls, cut-away faces, raised props and anything that moves are not floor. The
share of rays that are floor, MEDIAN over the frames looked at, must be at most FLOOR_MAX.

Calibration (the KEYS frames of each shot, its own lens; FLOORDIAG runs 2026-12-12):
  orange 2   boardwalk under a net, Data small                  0.52
  orange 3   gravel yard, Data small at the left                0.45   caaleb: "90% of this frame is dirt"
  orange 1   stony shore, the opening                           0.43   the same
  pozzuoli 5 camp lawn, a suitcase                              0.40   look 3: "nothing he does", sign cut off
  orange 5   pump on a dirt yard                                0.39
  pozzuoli 2 quay top over the gauge                            0.38
  pozzuoli 4 lane, split wall, family                           0.33
  pozzuoli 1 rising slab, boats                                 0.27
  pozzuoli 3 the cut-away (walls of rock, not floor)            0.09
FLOOR_MAX 0.33: a third of the frame. A strip of ground under his feet passes; a field of it fails, and so does every
frame caaleb named.

bpy only (scene.ray_cast); no render needed, so it runs in the QUICK pass before any frame is drawn."""
import bpy
from mathutils import Vector

NX, NY = 18, 32
UP = 0.8
KNEE = 0.3
FLOOR_MAX = 0.33


def _his(o, arm):
    while o is not None:
        if o == arm: return True
        o = o.parent
    return False


def _moves(o):
    """keyed (itself or what it rides): the event, not the dirt"""
    while o is not None:
        ad = o.animation_data
        if ad is not None and ad.action is not None: return True
        o = o.parent
    return False


def share(scene, cam, data):
    """the share of the frame that is floor, at the current frame"""
    dg = bpy.context.evaluated_depsgraph_get()
    arm = data.arm
    feet = arm.matrix_world.translation.z
    mw = cam.matrix_world
    frame = [mw @ v for v in cam.data.view_frame(scene=scene)]      # tr, br, bl, tl
    origin = mw.translation
    tr, br, bl, tl = frame
    n = fl = 0
    for j in range(NY):
        v = (j + 0.5) / NY
        left = tl.lerp(bl, v); right = tr.lerp(br, v)
        for i in range(NX):
            p = left.lerp(right, (i + 0.5) / NX)
            d = (p - origin).normalized()
            hit, loc, nrm, _idx, ob, _m = scene.ray_cast(dg, origin, d, distance=500.0)
            n += 1
            if not hit or ob is None or _his(ob, arm): continue
            if loc.z <= feet + KNEE and (nrm.z >= UP or (nrm.z > 0.3 and not _moves(ob))): fl += 1
    return fl / max(1, n)


def check(values, name="shot"):
    """values: the floor share at each frame looked at. Prints the FLOOR line; True when the frame is not mostly floor"""
    v = sorted(values)
    if not v:
        print(f"FLOOR {name}: no frames to measure -> OK", flush=True); return True
    med = v[len(v) // 2]; ok = med <= FLOOR_MAX
    print(f"FLOOR {name}: the ground he stands on fills {med:.0%} of the frame (median of {len(v)} frames, worst {v[-1]:.0%}; "
          f"max {FLOOR_MAX:.0%}) -> {'OK' if ok else 'FAIL: the lens looks at the dirt; bring it down and in, onto him and the event, so the ground is a strip under his feet'}",
          flush=True)
    return ok
