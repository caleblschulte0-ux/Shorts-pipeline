"""The CLIPPING check, for every 3D shot (caaleb, 2026-11-12: "there were some clipping issues when data moves
sometimes ... we can't take 4 days of me constantly certifying it").

MEASURED on the posed, evaluated meshes, every STEP frames:
  his hands and forearms never sink into his own coat, head or legs
  no part of him sinks into anything in the set (a jar, a sack, a lever, a kiosk)
A point of one mesh counts as inside another when the nearest surface of the other faces away from it and it is
deeper than DEPTH. A shot with more than GRACE clipped frames for any pair is refused before it renders, with the
frames and the pair named. The hand that GRIPS a thing may touch it; that is what a grip is.
"""
import numpy as _np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DEPTH = 0.012          # metres: a graze is not a clip; this is deep enough to see on a phone
DEPTH_SELF = 0.02      # a hand resting on his own coat dents its soft flare a little; a sunk hand is deeper
GRACE = 2              # frames
SINK = 0.02            # metres: a hand this deep in anything is seen at full quality even on one frame (2026-12-10,
                       # fjordwave: a mitten 3.9 cm inside his coat for one sample passed on GRACE)
FX = ("dust", "ember", "debris", "smoke", "spark", "splash", "beam", "glow", "mist", "haze", "fog", "rain", "snow", "flame",
      "steam", "puff", "spray", "light cone", "shaft")   # effects, not things: nothing solid to pass through
HANDS = ("Mitten", "Thumb", "Forearm")
GRIPPED = ("sack", "lever", "handle", "grip", "page", "cart")   # the things a shot hands him to hold
OWN = ("Coat", "Head", "Neck", "Thigh", "Shin")
SKIP = ("floor", "Floor", "shadow", "Shadow", "proto", "glint", "Pupil", "Lid", "Eye", "Lips", "Mouth", "Cube", "ground", "wall", "Wall")


def _world_mesh(o, dg):
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    vs = [o.matrix_world @ v.co for v in me.vertices]; ps = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear(); return vs, ps


_SOLID = {}


def _solid(o, ws):
    """only a CLOSED mesh with real thickness has an inside: a bill, a sign face or a shadow card has none, and the
    nearest-face test would call everything behind it 'inside'"""
    key = (o.name, len(ws[0]), len(ws[1]))
    if key not in _SOLID:
        thin = min(o.dimensions) < 0.02          # its OWN thickness, not a world box a tilted page fills
        edges = {}
        for poly in ws[1]:
            for i in range(len(poly)):
                e = tuple(sorted((poly[i], poly[(i + 1) % len(poly)]))); edges[e] = edges.get(e, 0) + 1
        closed = bool(edges) and all(c == 2 for c in edges.values())
        shell = False
        if closed and not thin:   # a closed SHELL (a leaf or a sheet given a few mm by Solidify) is still a sheet: it
            vs, ps = ws          # has no inside a body could be in, only two faces a point is always 'behind' one of
            vol = abs(sum(vs[p[0]].dot(vs[p[i]].cross(vs[p[i + 1]])) for p in ps for i in range(1, len(p) - 1))) / 6
            box = [max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]
            shell = vol < 0.05 * max(1e-9, box[0] * box[1] * box[2])
        _SOLID[key] = not thin and closed and not shell
    return _SOLID[key]


def _inside(points, tree, depth):
    n = 0; deepest = 0.0
    for p in points:
        hit = tree.find_nearest(p)
        if hit[0] is None: continue
        loc, nor, _, d = hit
        if d > depth and (p - loc).dot(nor) < 0 and _odd(p, tree): n += 1; deepest = max(deepest, d)
    return n, deepest


def _odd(p, tree, d=Vector((0.0123, 0.0071, 1.0)).normalized()):
    """a point is INSIDE a closed mesh when a ray from it crosses the surface an odd number of times. The nearest-face
    test alone called a point in a bowl's open mouth 'inside' its bottom (2026-11-13: an eye 60 cm 'into' a basket)."""
    o, n = Vector(p), 0
    for _ in range(40):
        hit = tree.ray_cast(o, d)
        if hit[0] is None: break
        n += 1; o = hit[0] + d * 1e-4
    return n % 2 == 1


def _data_parts(data):
    return [o for o in bpy.data.objects if o.type == 'MESH' and o.parent == data.arm and not o.hide_render]


def check(data, nf, step=3, name="shot", grips=()):
    grips = tuple(grips)
    """grips: names of objects a hand holds on purpose (the hand may touch them)"""
    sc = bpy.context.scene; parts = _data_parts(data); bad = {}; worst = {}
    hands = [o for o in parts if o.name.startswith(HANDS)]
    own = [o for o in parts if o.name.startswith(OWN)]
    for f in range(1, nf + 1, step):
        sc.frame_set(f); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        mesh = {o: _world_mesh(o, dg) for o in parts}
        lo = Vector([min(v[i] for o in parts for v in mesh[o][0]) for i in range(3)]) - Vector((0.05,) * 3)
        hi = Vector([max(v[i] for o in parts for v in mesh[o][0]) for i in range(3)]) + Vector((0.05,) * 3)
        trees = {o: BVHTree.FromPolygons(*mesh[o], all_triangles=False) for o in own}
        for h in hands:
            for o, tr in trees.items():
                if o.name.startswith("Coat") and h.name.startswith("Forearm"): continue   # the sleeve meets the coat at the shoulder
                k, dd = _inside(mesh[h][0][::3], tr, DEPTH_SELF if o.name.startswith("Coat") else DEPTH)
                if k: key = f"{h.name} into {o.name}"; bad.setdefault(key, set()).add(f); worst[key] = max(worst.get(key, 0), dd)
        # the set: anything near him he must not pass through
        for s in bpy.context.scene.objects:
            if s.type != 'MESH' or s in parts or s.hide_render or s.name.startswith(SKIP) or s.parent == data.arm: continue
            if any(w in s.name.lower() for w in FX): continue          # dust, sparks, a beam: an effect has no body to pass through
            bb = [s.matrix_world @ Vector(c) for c in s.bound_box]
            if any(min(c[i] for c in bb) > hi[i] or max(c[i] for c in bb) < lo[i] for i in range(3)): continue
            held = any(s.name.startswith(g) or (s.parent and s.parent.name.startswith(g)) for g in grips + GRIPPED)
            ws = _world_mesh(s, dg)
            if not ws[1] or not _solid(s, ws): continue
            tr = BVHTree.FromPolygons(*ws, all_triangles=False)
            for o in parts:
                if o.name.startswith(("Pen", "Pocket", "Lapel", "Tie", "Shirt", "Coat button")): continue
                if held and o.name.startswith(HANDS): continue      # the hand that holds it may touch it; nothing else of him may
                k, dd = _inside(mesh[o][0][::4], tr, DEPTH)
                if k: key = f"{o.name} into {s.name}"; bad.setdefault(key, set()).add(f); worst[key] = max(worst.get(key, 0), dd)
            # and the other way round: a THIN prop through his body has no vertex of his inside it (helium shot 2, round 2:
            # a valve wheel's 1 cm ring stood inside his coat on every frame, with this check reporting nothing)
            for o, otr in trees.items():
                k, dd = _inside(ws[0][::2], otr, DEPTH)
                if k: key = f"{s.name} into {o.name}"; bad.setdefault(key, set()).add(f); worst[key] = max(worst.get(key, 0), dd)
    fails = {r for r, fr in bad.items() if len(fr) > GRACE or worst[r] >= SINK}
    if not bad: print(f"CLIPPING {name}: nothing of him passes through anything -> OK", flush=True)
    for r, fr in sorted(bad.items()):
        fr = sorted(fr)
        print(f"CLIPPING {name}: {r} on {len(fr)} frames (deepest {worst[r] * 100:.1f} cm), frames {fr[:6]}{'...' if len(fr) > 6 else ''}"
              f" -> {'FAIL' if r in fails else 'within grace'}", flush=True)
    return not fails


import re
_FIRE = re.compile(r'\bfire( \d+)?(\.\d+)?$')   # an FX.fire gas volume ("hearth fire", "new fire 2"): its box is not a body
PROP_DEPTH = 0.015     # metres: a prop resting on another grazes it; one passing THROUGH sinks deeper than this
PROP_GRACE = 1         # sampled frames: one sampled frame is a contact, two is a thing going through a thing


def _shrunk(ws, d=PROP_DEPTH):
    """the mesh pulled in by d on every side (about its own box centre), so a thing RESTING on another (a cup on a
    table, still water against a tub's wall) no longer touches it, and one passing through it still does."""
    vs, fs = ws
    lo = [min(v[i] for v in vs) for i in range(3)]; hi = [max(v[i] for v in vs) for i in range(3)]
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    k = [max(0.0, (hi[i] - lo[i] - 2 * d) / (hi[i] - lo[i])) if hi[i] - lo[i] > 1e-9 else 1.0 for i in range(3)]
    return [Vector([c[i] + (v[i] - c[i]) * k[i] for i in range(3)]) for v in vs], fs


def _crossing(wa, wb):
    """two SURFACES that cross, whatever either is made of (2026-12-10, caaleb: "props were glitching into each other"
    in fjordwave, where a tilted sheet of bathwater cut through the tub's walls with PROPS=OK: the test above asks
    whether points sit INSIDE a closed body, and a sheet of water has no inside and its corners stood outside the
    tub). A crossing counts only when it survives pulling EACH of them in by PROP_DEPTH in turn: contact is not a
    crossing, a thing through a thing is."""
    if not wa[1] or not wb[1]: return False
    def ov(x, y):
        return bool(BVHTree.FromPolygons(*x, all_triangles=False).overlap(BVHTree.FromPolygons(*y, all_triangles=False)))
    return ov(_shrunk(wa), wb) and ov(wa, _shrunk(wb))


def _root(o):
    while o.parent is not None: o = o.parent
    return o


def props(data, nf, step=4, name="shot", allow=()):
    """PROPS (caaleb, 2026-12-04: "those props were constantly going through each other"): the check above only
    watches HIM. This one watches every thing that MOVES in the shot (a truck, a door, a held torch, a strap, a man
    being pulled out of a pipe) and refuses one whose solid body sinks into another solid thing, or another into it,
    on more than PROP_GRACE sampled frames. Parts of one assembly (a car and its wheels, a sock and the spider in it)
    share a root and never count against each other; `allow` names pairs a story puts together on purpose, as
    substrings ("man:pipe")."""
    sc = bpy.context.scene
    mine = set(_data_parts(data)) | {data.arm}
    cand = [o for o in bpy.context.scene.objects if o.type == 'MESH' and not o.hide_render and o not in mine and o.parent != data.arm
            and not o.name.startswith(SKIP) and not any(w in o.name.lower() for w in FX) and not _FIRE.search(o.name.lower())]
    samples = sorted({1, nf} | set(range(1, nf + 1, max(1, nf // 8))))
    pose = {}
    for f in samples:
        sc.frame_set(f); bpy.context.view_layer.update()
        for o in cand: pose.setdefault(o, []).append(o.matrix_world.copy())
    moving = [o for o in cand if any(max(abs(a - b) for ra, rb in zip(m, pose[o][0]) for a, b in zip(ra, rb)) > 1e-4 for m in pose[o][1:])]
    moving_set = set(moving)
    # parts of one assembly skip each other only while they stay put on each other: a wheel on a car, yes; water
    # tilting INSIDE its tub, no (fjordwave, 2026-12-10: the sloshing water was a child of the tub and cut through its
    # walls with PROPS=OK, because one root was read as one rigid thing)
    def rigid(a, b):
        rel = [pa.inverted_safe() @ pb for pa, pb in zip(pose[a], pose[b])]
        return all(max(abs(x - y) for rx, ry in zip(r, rel[0]) for x, y in zip(rx, ry)) <= 1e-4 for r in rel[1:])
    pairs = [tuple(p.split(":")) for p in allow if all(x.strip() for x in p.split(":")[:2]) and ":" in p]
    # an entry with an empty side ("stump:") used to match EVERY name ("" is in any string), so a story's touch list of
    # bare names switched this check off for each of them: tickmeat's plate fell through its stump with PROPS=OK
    # (2026-12-07). A pair names BOTH things it lets meet.
    # which allow entries each name matches, once per thing, and whether two parts of one root stay rigid, once per
    # pair: both were recomputed for every near pair on every sampled frame, so a dense swarm next to a long touch list
    # (screwworm shot 4, 2026-12-13: ~500 flies, 81 pairs) ran this check past the 40-minute physical job. Same pairs,
    # same answers.
    _side = {}
    def sides(o):
        if o not in _side:
            n = o.name; _side[o] = ({i for i, (a, b) in enumerate(pairs) if a in n}, {i for i, (a, b) in enumerate(pairs) if b in n})
        return _side[o]
    def allowed(m, s):
        am, bm = sides(m); as_, bs = sides(s)
        return bool(am & bs) or bool(as_ & bm)
    _rig = {}
    def rigid_c(a, b):
        k = (a, b)
        if k not in _rig: _rig[k] = rigid(a, b)
        return _rig[k]
    bad, worst = {}, {}
    for f in range(1, nf + 1, step):
        sc.frame_set(f); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        cache = {}

        def mesh(o):
            if o not in cache:
                ws = _world_mesh(o, dg); cache[o] = (ws, _solid(o, ws) if ws[1] else False, None)
            return cache[o]

        def tree(o):
            ws, solid, tr = mesh(o)
            if tr is None and solid: tr = BVHTree.FromPolygons(*ws, all_triangles=False); cache[o] = (ws, solid, tr)
            return tr

        def box(o):
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            return [min(c[i] for c in bb) for i in range(3)], [max(c[i] for c in bb) for i in range(3)]

        # every box once a frame, and the box test for a moving thing against all of them in one array step: the same
        # pairs as testing them one by one, without the moving x candidates Python loop (jellyfish, 2026-12-11: 1824
        # moving jellies ran this check past the 40-minute physical job and the whole ship run was cancelled)
        bx = _np.array([sum(box(o), []) for o in cand], dtype=_np.float64).reshape(len(cand), 6)
        for m in moving:
            mlo, mhi = box(m); rm = _root(m)
            near = _np.nonzero(~((bx[:, 0:3] > _np.array(mhi)) | (bx[:, 3:6] < _np.array(mlo))).any(axis=1))[0]
            for j in near:
                s = cand[j]
                if s is m or (_root(s) is rm and rigid_c(m, s)): continue
                if s in moving_set and s.name < m.name: continue      # each moving pair once
                if allowed(m, s): continue
                hits = []
                st = tree(s)
                if st is not None: hits.append((m, s, _inside(mesh(m)[0][0][::3], st, PROP_DEPTH)))
                mt = tree(m)
                if mt is not None: hits.append((s, m, _inside(mesh(s)[0][0][::3], mt, PROP_DEPTH)))
                for a, b, (k, dd) in hits:
                    if k >= 3:                                  # three points deep inside, not one stray vertex at a seam
                        key = f"{a.name} into {b.name}"; bad.setdefault(key, set()).add(f); worst[key] = max(worst.get(key, 0), dd)
                if not any(k >= 3 for _, _, (k, _) in hits) and _crossing(mesh(m)[0], mesh(s)[0]):
                    key = f"{m.name} through {s.name}"; bad.setdefault(key, set()).add(f); worst[key] = max(worst.get(key, 0), PROP_DEPTH)
    fails = {r for r, fr in bad.items() if len(fr) > PROP_GRACE}
    if not bad: print(f"PROPS {name}: {len(moving)} moving things, none passes through anything -> OK", flush=True)
    for r, fr in sorted(bad.items()):
        fr = sorted(fr)
        print(f"PROPS {name}: {r} on {len(fr)} frames (deepest {worst[r] * 100:.1f} cm), frames {fr[:6]}{'...' if len(fr) > 6 else ''}"
              f" -> {'FAIL' if r in fails else 'within grace'}", flush=True)
    return not fails
