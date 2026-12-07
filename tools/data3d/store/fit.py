"""FIT and BODY: two physical checks the tick video showed were missing (caaleb, 2026-12-07, of the tickmeat short:
"what the fuck happened to our animations?" and "shit clipping into each other ... things are sitting weird. Like
things are glitching").

FIT  -- what he WEARS sits on him. CLIPPING skips everything riding his bones, so a pilot cap floated a hand's width
        over his head for a whole video while his ears stood up through its crown, every check green. A worn thing
        may not hover more than GAP off his body, and no ear, eye or the glasses may sink into it.
BODY -- he ACTS with his body. Three dailies in a row (brainplastic, tickmeat, firestorm) staged every beat as Data
        planted on the spot moving one arm, because that is the easiest staging to pass CLIPPING. A shot in which
        his root neither travels MOVE_M nor his torso turns or leans TURN_DEG is a statue holding a prop: refused.
Both are pure measurement on the posed, evaluated scene, like store/clipping.py, and run in the physical gate.
"""
import math
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from clipping import _world_mesh, _solid, _inside, SKIP

GAP = 0.02            # metres: a worn thing further than this off his body is floating
POKE = ("Ear", "Eye", "Glasses", "Lens", "Nose")
POKE_DEPTH = 0.01
GRACE = 1             # sampled frames
MOVE_M = 0.15         # metres his root travels over the shot ...
TURN_DEG = 20.0       # ... or degrees his torso turns, leans or bows


def _own(data):
    own = getattr(data, "_own", None)
    parts = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent == data.arm and not o.hide_render]
    if own is None: return parts, []
    return [o for o in parts if o.name in own], [o for o in parts if o.name not in own and not o.name.startswith(SKIP) and "shadow" not in o.name.lower()]


def worn(data, nf, name="shot", samples=8):
    sc = bpy.context.scene; body, kit = _own(data)
    if not kit:
        print(f"FIT {name}: he wears nothing extra -> OK", flush=True); return True
    frames = sorted({1, nf} | set(range(1, nf + 1, max(1, nf // samples))))
    bad, worst = {}, {}
    for f in frames:
        sc.frame_set(f); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        bm = {o: _world_mesh(o, dg) for o in body}
        btrees = [BVHTree.FromPolygons(*bm[o], all_triangles=False) for o in body if bm[o][1]]
        pokers = [o for o in body if o.name.startswith(POKE)]
        km = {k: _world_mesh(k, dg) for k in kit}; km = {k: w for k, w in km.items() if w[0]}
        # a worn thing is an ASSEMBLY (a cap is a band, a crown, a peak, a badge): parts within GAP of each other are one
        # piece, and the piece hovers when NONE of its parts comes within GAP of him
        ks = list(km); grp = {k: k for k in ks}
        def root(k):
            while grp[k] is not k: k = grp[k]
            return k
        trees = {k: BVHTree.FromPolygons(*km[k], all_triangles=False) for k in ks if km[k][1]}
        for i, a in enumerate(ks):
            for b in ks[i + 1:]:
                if b in trees and any((h := trees[b].find_nearest(v))[0] is not None and h[3] <= GAP for v in km[a][0][::3]):
                    grp[root(a)] = root(b)
        gap = {}
        for k in ks:
            g = min(((h := t.find_nearest(v))[3] for t in btrees for v in km[k][0][::3] if t.find_nearest(v)[0] is not None), default=0.0)
            r = root(k); gap[r] = min(gap.get(r, 9.0), g)
        for r, g in gap.items():
            if g > GAP:
                key = f"{r.name} (worn) hovers off him"; bad.setdefault(key, set()).add(f); worst[key] = max(worst.get(key, 0), g)
        for k in ks:
            ws = km[k]
            if ws[1] and _solid(k, ws):
                kt = trees[k]
                for o in pokers:
                    n, dd = _inside(bm[o][0][::2], kt, POKE_DEPTH)
                    if n >= 3:
                        key = f"{o.name} through {k.name}"; bad.setdefault(key, set()).add(f); worst[key] = max(worst.get(key, 0), dd)
    fails = {r for r, fr in bad.items() if len(fr) > GRACE}
    if not bad: print(f"FIT {name}: {len(kit)} worn things, all sit on him, nothing of him through them -> OK", flush=True)
    for r, fr in sorted(bad.items()):
        print(f"FIT {name}: {r} on {len(fr)} frames (worst {worst[r] * 100:.1f} cm) -> {'FAIL' if r in fails else 'within grace'}", flush=True)
    return not fails


def body(data, nf, name="shot"):
    sc = bpy.context.scene; M = lambda: data.arm.matrix_world
    pts, rots = [], []
    for f in range(1, nf + 1, 2):
        sc.frame_set(f); bpy.context.view_layer.update()
        r = data.pb['root']; c = data.pb['chest']
        pts.append(M() @ r.head)
        rots.append((M() @ c.matrix).to_quaternion())
    travel = max((a - b).length for a in pts for b in pts[:: max(1, len(pts) // 12)])
    turn = max(math.degrees(q.rotation_difference(rots[0]).angle) for q in rots)
    ok = travel >= MOVE_M or turn >= TURN_DEG
    print(f"BODY {name}: his root travels {travel:.2f} m, his torso turns or leans up to {turn:.0f} deg (needs {MOVE_M} m or {TURN_DEG:.0f} deg)"
          + (" -> OK" if ok else " -> FAIL: he stands planted moving one arm; give him a walk, a step, a turn, or an emotion his whole body plays"), flush=True)
    return ok
