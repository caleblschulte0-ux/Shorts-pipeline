"""Why New York's streets keep exploding (CBS New York, 5 Aug 2026: FDNY manhole fire reports 1,300 in 2023, 2,800 in
2024, 4,400 in 2025, and 2026 on pace for the most since 2015; Con Edison: the top cause is the salt used to treat
snow, which corrodes the wires; grated covers. News 12: 98 manhole fire emergencies in Brooklyn in a weekend. CBS News:
covers weigh as much as 300 pounds, a spark ignites trapped gases). One Brooklyn block, five different events, and
Data's hands start each: a glowing lid spits sparks at his wrench (medium, push); lids smoke one after another as he
stamps them with a broom (wide, orbit); the salt he throws melts the snow into slush that drains at the lid (close,
push); the street cut open, the drip, the spark and the lid blasted onto a car (medium-wide, crane); a vented lid he
seats that only smokes (medium, push)."""
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians





def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def _keyrot(s, o, keys):
    o.rotation_mode = 'XYZ'
    for t, v in keys:
        o.rotation_euler = tuple(RAD(a) for a in v); o.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))


def caused(s, *objs):
    flat = []
    for o in objs:
        if isinstance(o, (list, tuple)): flat += [x for x in o if hasattr(x, "name")]
        elif hasattr(o, "name"): flat.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in flat}


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def rel(pts, n=20):
    """dense body-relative hand keys through [(t, (fwd, out, up))], so the hand rides his body as it turns"""
    out = []
    for k in range(n + 1):
        t = k / n
        for (t0, a), (t1, b) in zip(pts, pts[1:]):
            if t0 <= t <= t1:
                u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u)
                out.append((t, tuple(a[i] + (b[i] - a[i]) * u for i in range(3)))); break
    return out


def yaw_to(a, b):
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x)) + 90


def held(s, what, keys, height, at=(0, 0, 0), yaw=0, name=None, side="R", tilt=None, lead=0.9):
    """a real scanned tool in his hand, riding body-relative keys"""
    e = _E(name or what)
    m = s.real(what, at=at, yaw=yaw, height=height, name=f"{name or what} model"); m.parent = e
    if tilt: m.rotation_mode = 'XYZ'; m.rotation_euler = tuple(RAD(a) for a in tilt)
    s.handle(e, rel(keys, n=40), side=side, back=None, both=False, under=0.0, lead=lead)
    return e, m




def terrain(name, zfn, aid="gravel_floor_02", tint=None, scale=1.4, area=(-60, 60, -8, 62), step=0.5, bump=1.5):
    m = FX.ph_mat(aid, scale=scale, tint=tint, name=f"{name} {aid}", bump=bump)
    return FX.grid(name, area[0], area[1], area[2], area[3], zfn, m, step=step)




def splash(s, p, t, n=26, seed=0, col="#EAF6FA", name="splash"):
    m = _mat(f"{name} drop", col, rough=0.15)
    return s.debris(Vector(p), n, t, m, speed=1.3, size=(0.012, 0.028), seed=seed, spread=0.9, up=1.3, ground_z=p[2] - 0.05, life=0.5)




IRON = "#2B2D30"
HOTC = (1.0, 0.42, 0.08)


def hop(s, keys):
    """his whole body leaves the ground: keys of (t, height)"""
    arm = s.data.arm
    for t, dz in keys:
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        arm.location.z = dz; arm.keyframe_insert("location", index=2, frame=D._F(s.T(t)))


def W(rt, fh, r, f, z=0.0):
    p = rt * r + fh * f
    return Vector((p.x, p.y, z))


def street(s, rt, fh, yc, lit=(0, 1, 2, 3), cut=None, car=None, seed=0, houses=5):
    """one Brooklyn block: wet asphalt, a far curb with a snow bank and pavement, a row of brownstones. cut: the street
    ends at that depth toward the lens (shot 4's cake slice)."""
    f0 = cut if cut is not None else -8.0
    asp = FX.ph_mat("asphalt_02", scale=1.6, name="street asphalt", bump=1.3, tint="#4A4C50")
    road = FX.grid("street", -30, 30, 0, 1, lambda x, y: 0.0, asp, step=1.0)
    # the grid is laid in world axes: rebuild it in the lens frame
    bpy.data.objects.remove(road, do_unlink=True)
    me = bpy.data.meshes.new("street"); vs = []; fs = []
    for (r, f) in ((-30, f0), (30, f0), (30, 4.4), (-30, 4.4)): vs.append(tuple(W(rt, fh, r, f)))
    me.from_pydata(vs, [], [(0, 1, 2, 3)]); me.update()
    road = bpy.data.objects.new("street", me); bpy.context.collection.objects.link(road); road.data.materials.append(asp)
    conc = FX.ph_mat("concrete_floor_02", scale=1.2, name="pavement concrete", bump=1.0) if FX.have("concrete_floor_02") else _mat("pavement concrete", "#8C8C88", rough=0.8)
    pv = K.box("pavement", tuple(W(rt, fh, 0, 5.6, 0.04)), (60, 2.4, 0.08), conc, bev=0.01); pv.rotation_euler.z = yc
    snow = _mat("old snow", "#EEF2F6", rough=0.85)
    rnd = random.Random(seed)
    for k in range(26):
        r_ = -14 + k * 1.1 + rnd.uniform(-0.2, 0.2)
        K.sph(f"snow bank {k}", tuple(W(rt, fh, r_, 4.45 + rnd.uniform(-0.1, 0.1), 0.0)), rnd.uniform(0.45, 0.7), snow, scale=(1.3, 0.6, rnd.uniform(0.3, 0.5)), seg=20, ring=10)
    walls = ("#6B4636", "#5A3A2E", "#7A5140", "#4E3830", "#6A4A3A", "#5C4034", "#70483A")
    hs = []
    for k in range(houses):
        r_ = (k - (houses - 1) / 2) * 3.45
        h = FX.house(f"brownstone {k}", tuple(W(rt, fh, r_, 8.4, 0.0)), yaw=yc, w=3.4, d=3.2, storeys=2, base=0.75, wall=walls[(k + seed) % len(walls)],
                     roof="#2E2A2A", pitch=12, lit=tuple(lit) if k % 2 == 0 else tuple(x for x in lit if x % 2), seed=31 + k + seed, weather=0.7)
        hs.append(h)
    if car is not None:
        s.real("car", at=tuple(W(rt, fh, car[0], car[1], 0.0)), yaw=math.degrees(yc) + 90, pick=car[2] if len(car) > 2 else 1, name="parked car", snow=True)
    return hs


def lid(s, at, kind="manhole_lid", name="iron lid", height=0.035, frame=True):
    o = s.real(kind, at=tuple(at), yaw=0, height=height, name=name)
    bpy.context.view_layer.update()
    R = max(o.dimensions.x, o.dimensions.y) / 2 if max(o.dimensions) > 0.01 else 0.25
    if frame:
        K.cyl(f"{name} frame", (at[0], at[1], at[2] + 0.004), R + 0.05, 0.008, _mat("lid frame iron", IRON, rough=0.6, metal=0.7), v=40)
    return o, R


# ============================================================ 1: the lid that glows
def shot1():
    """FEELING: dread. TECHNIQUE: MEDIUM (about 0.3), a slow push to the lid. Blocking: Data at frame left on a dusk
    street, a round iron lid at his right in a ring of melted snow, glowing at its edge. Performance: he pokes it with
    a long wrench; sparks and smoke burst out; he jumps back."""
    s = D.Shot(globals(), "dusk_street_glowing_lid")
    s.sky("dusk", sun_az=-60, strength=0.7)
    s.hero(u=0.3, height=0.3, face_v=0.56, yaw=32)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    t0 = 0.4; poke = (0.5, 1.0, -0.6); rest = (0.5, 0.7, 0.0)
    hp = s.hand_point("R", poke, t0)
    L = 0.45 * D.U
    la = Vector((hp.x, hp.y, 0.0)) + rt * 0.3
    street(s, rt, fh, yc, lit=(0, 1, 2, 3), car=(3.4, 3.4, 1), seed=1)
    snow = _mat("old snow", "#EEF2F6", rough=0.85)
    K.cyl("melt ring", (la.x, la.y, 0.014), 0.42, 0.006, _mat("wet asphalt", "#1E2022", rough=0.2), v=48)
    lo, R = lid(s, (la.x, la.y, 0.016))
    s.glow((la.x, la.y, 0.1), power=45.0, col=HOTC, keys=[(0.0, 0.5), (0.1, 0.9), (0.2, 0.4), (0.3, 1.0), (t0, 0.6), (t0 + 0.03, 3.0), (0.6, 1.2), (0.8, 0.7), (1.0, 1.0)], r=0.3, name="lid glow")
    K.cyl("lid ember ring", (la.x, la.y, 0.0165), R + 0.012, 0.004, _mat("lid ember", "#FF6A14", rough=0.4, emit=6.0), v=48)
    s.move(lo, [(0.0, Vector(lo.location), (0, 0, 0)), (0.12, Vector(lo.location) + Vector((0, 0, 0.02)), (3, 0, 0)), (0.16, Vector(lo.location), (0, 0, 0)), (0.27, Vector(lo.location) + Vector((0, 0, 0.025)), (0, 4, 0)), (0.31, Vector(lo.location), (0, 0, 0)),
                (t0 + 0.01, Vector(lo.location), (0, 0, 0)), (t0 + 0.05, Vector(lo.location) + Vector((0, 0, 0.16)), (10, 6, 0)), (t0 + 0.12, Vector(lo.location), (0, 0, 0)), (1.0, Vector(lo.location), (0, 0, 0))], by="self", ease=False)
    FX.embers(origin=(la.x, la.y, 0.05), n=46, speed=3.2, cone=0.7, size=(0.006, 0.016), t0=s.T(t0), t1=s.T(t0 + 0.2), period=0.5, seed=3, ground_z=0.0, splats=0, name="lid sparks")
    FX.smoke_column(base=(la.x, la.y, 0.02), w=0.5, h=3.2, lean=(0.12, 0.05), dens=5.0, seed=2.0, name="lid smoke",
                    keys=[(0.0, 0.12), (s.T(t0), 0.15), (s.T(t0 + 0.05), 1.0), (s.T(0.8), 0.6), (s.T(1.0), 0.45)])
    wr, wm = held(s, "wrench", [(0.0, rest), (t0 - 0.14, rest), (t0, poke), (t0 + 0.03, poke), (t0 + 0.14, (0.3, 0.5, 0.2)), (1.0, (0.3, 0.5, 0.2))], height=0.3, name="pipe wrench", tilt=(0, 55, 0))
    hop(s, [(0.0, 0.0), (t0 + 0.03, 0.0), (t0 + 0.09, 0.22), (t0 + 0.16, 0.0)])
    s.shake(t0 + 0.02, amp=0.02, dur=0.4)
    caused(s, lo, wr, wm)
    s.act([(0.04, "look", la, 0.8), (0.05, "face", "worried"), (t0 + 0.02, "face", "alarmed", 1.0), (0.86, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["street", "pavement", "snow", "melt ring", "iron lid", "lid", "pipe wrench", "brownstone", "parked car", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at dusk on a snowy street of brownstone houses a round iron manhole lid glows orange at its rim and rattles in a ring of melted snow; Data pokes it with a long pipe wrench and a burst of sparks and dark smoke jumps out from under it; the lid hops and he jumps back",
              [lo, wr], 0.05, 0.9, moves=[wr, lo])
    s.push(0.0, 1.0, to=Vector((la.x, la.y, 0.3)), k=0.1)
    return s.done()


# ============================================================ 2: one after another
def shot2():
    """FEELING: unease. TECHNIQUE: WIDE (about 0.16), a slow orbit. Blocking: Data at frame left on a block of
    brownstones, three iron lids in a line running away to the right, a firefighter and a parked car at the far curb.
    Performance: he stamps the nearest smoking lid flat with a push broom; smoke pops from the next, then the next,
    then his own again, and he hops."""
    s = D.Shot(globals(), "brownstone_block_smoking_lids")
    s.sky("dusk", sun_az=-30, strength=0.8)
    s.hero(u=0.28, height=0.16, face_v=0.42, cam_h=1.1, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    t0 = 0.2; down = (0.5, 1.0, -0.5); up = (0.5, 0.8, 0.25)
    hp = s.hand_point("R", down, t0)
    A = Vector((hp.x, hp.y, 0.0)) + rt * 0.3
    street(s, rt, fh, yc, lit=(0, 1, 2, 3), car=(4.6, 3.5, 2), seed=2, houses=7)
    pts = [A, A + rt * 1.15 + fh * 0.5, A + rt * 2.2 + fh * 1.1]
    los = [lid(s, (p.x, p.y, 0.004), name=f"iron lid {k}")[0] for k, p in enumerate(pts)]
    pops = [[(0.0, 0.8), (t0 - 0.02, 0.8), (t0 + 0.03, 0.0), (0.72, 0.0), (0.76, 1.0), (1.0, 0.8)],
            [(0.0, 0.0), (0.32, 0.0), (0.36, 1.0), (0.6, 0.5), (1.0, 0.4)],
            [(0.0, 0.0), (0.52, 0.0), (0.56, 1.0), (0.8, 0.6), (1.0, 0.5)]]
    for k, p in enumerate(pts):
        FX.smoke_column(base=(p.x, p.y, 0.02), w=0.45, h=3.4, lean=(0.15, 0.04), dens=5.5, seed=4.0 + k, name=f"lid smoke {k}", keys=[(s.T(t), v) for t, v in pops[k]])
        s.glow((p.x, p.y, 0.12), power=30.0, col=HOTC, keys=[(t, v) for t, v in pops[k]], r=0.25, name=f"lid glow {k}")
    FX.embers(origin=(A.x, A.y, 0.05), n=30, speed=3.0, cone=0.6, size=(0.006, 0.014), t0=s.T(0.76), t1=s.T(0.92), period=0.5, seed=5, ground_z=0.0, splats=0, name="lid sparks")
    br, bm = held(s, "push_broom", [(0.0, up), (t0 - 0.1, up), (t0, down), (0.7, down), (0.8, up), (1.0, up)], height=0.8, name="push broom")
    ff = s.real("firefighter", at=tuple(W(rt, fh, 2.9, 3.6)), yaw=math.degrees(yc) + 200, name="firefighter")
    s.real("hydrant", at=tuple(W(rt, fh, 1.2, 4.9, 0.08)), yaw=0, name="hydrant", snow=True)
    hop(s, [(0.0, 0.0), (0.77, 0.0), (0.83, 0.2), (0.9, 0.0)])
    caused(s, br, bm, *los)
    s.act([(0.04, "look", A, 0.8), (0.05, "face", "determined"), (0.37, "look", pts[1], 0.6), (0.38, "face", "surprised", 1.0), (0.57, "look", pts[2], 0.6), (0.58, "face", "alarmed", 1.0), (0.77, "look", A, 0.5), (0.9, "look", "lens", 1.0), (0.92, "face", "worried")])
    nm = ["street", "pavement", "snow", "iron lid", "lid", "push broom", "brownstone", "parked car", "firefighter", "hydrant", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a snowy block of brownstone houses with a firefighter and a parked car, Data stamps a smoking iron manhole lid flat with a push broom and its smoke stops; smoke pops out of the next lid down the street, then the one after, then his own again with sparks, and he hops",
              [br] + los, 0.05, 0.94, moves=[br])
    s.orbit(0.0, 1.0, 6)
    return s.done()


# ============================================================ 3: the salt, the slush, the holes
def shot3():
    """FEELING: curiosity. TECHNIQUE: CLOSE (about 0.42), a push down to the lid. Blocking: Data at frame left at a
    snowy curb with a bucket; a lid in a blanket of snow at his right. Performance: he swings the bucket and white
    salt flies over the snow; the snow shrinks back into grey slush, and the slush runs to the lid and down its edge."""
    s = D.Shot(globals(), "snowy_curb_salt_bucket")
    s.sky("day", sun_az=-50, strength=0.9)
    s.hero(u=0.26, height=0.42, face_v=0.62, yaw=34)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    t0 = 0.24; back_ = (0.3, 0.5, -0.2); fling = (0.6, 1.0, -0.1)
    hp = s.hand_point("R", fling, t0)
    la = Vector((hp.x, hp.y, 0.0)) + rt * 0.45 - fh * 0.1
    street(s, rt, fh, yc, lit=(), seed=3)
    lo, R = lid(s, (la.x, la.y, 0.004))
    snow = _mat("fresh snow", "#F4F7FA", rough=0.9)
    slush = _mat("grey slush", "#7E868C", rough=0.15)
    sl = K.cyl("slush pool", (la.x, la.y, 0.006), 0.8, 0.006, slush, v=48)
    _keyscale(s, sl, [(0.0, (0.25, 0.25, 1)), (t0 + 0.05, (0.25, 0.25, 1)), (0.75, (1, 1, 1)), (1.0, (1.05, 1.05, 1))])
    rnd = random.Random(4)
    lumps = []
    for k in range(22):
        a = rnd.uniform(0, 6.283); d = rnd.uniform(R + 0.08, 0.7)
        p = Vector((la.x + math.cos(a) * d, la.y + math.sin(a) * d, 0.0))
        o = K.sph(f"snow lump {k}", tuple(p), rnd.uniform(0.1, 0.17), snow, scale=(1.2, 1.1, 0.4), seg=18, ring=10)
        t1 = rnd.uniform(0.55, 0.85)
        _keyscale(s, o, [(0.0, tuple(o.scale)), (t0 + 0.06 + rnd.uniform(0, 0.1), tuple(o.scale)), (t1, (0.3, 0.3, 0.02)), (1.0, (0.2, 0.2, 0.01))])
        lumps.append(o)
    s.debris(Vector((hp.x, hp.y, hp.z)) + rt * 0.1, 90, t0 + 0.01, _mat("road salt", "#FFFFFF", rough=0.6), speed=1.5, size=(0.006, 0.013), seed=7, spread=0.8, up=0.6, ground_z=0.02, life=None)
    for k in range(6):                                                 # the slush drains at the lid's rim
        a = k * 1.05
        q = Vector((la.x + math.cos(a) * (R + 0.01), la.y + math.sin(a) * (R + 0.01), 0.02))
        splash(s, tuple(q), 0.6 + 0.06 * k, n=6, seed=20 + k, col="#9AA4AA", name="slush drip")
    bk, bm = held(s, "bucket", [(0.0, back_), (t0 - 0.1, (0.2, 0.4, 0.05)), (t0, fling), (t0 + 0.08, fling), (t0 + 0.22, back_), (1.0, back_)], height=0.32, name="salt bucket", at=(0, 0, -0.3 * D.U))
    caused(s, bk, bm, sl, *lumps)
    s.act([(0.04, "look", la, 0.8), (0.05, "face", "pleased"), (0.5, "face", "surprised", 1.0), (0.6, "look", la, 0.6), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["street", "pavement", "snow", "slush", "iron lid", "lid", "salt bucket", "brownstone", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at a snowy curb Data swings a metal bucket and throws white road salt over the snow around an iron manhole lid; the snow shrinks away into a spreading pool of grey slush, and the slush runs to the lid and drips down round its rim",
              [bk, sl], 0.05, 0.92, moves=[bk])
    s.push(0.1, 1.0, to=Vector((la.x, la.y, 0.15)), k=0.12)
    return s.done()


# ============================================================ 4: under the street, and the blast
def shot4():
    """FEELING: dread. TECHNIQUE: MEDIUM-WIDE (about 0.22), the lens cranes up with the lid. Blocking: the street is cut
    open toward the lens; under the road a brick vault holds two fat cables; Data stands on the street at frame left
    beside the lid with his bucket; a car is parked behind. Performance: salt water drips from the lid onto a cable, the
    cable sparks, the vault glows orange, and the lid blasts up on a column of fire and lands on the car."""
    s = D.Shot(globals(), "cutaway_cable_vault_blast")
    s.sky("dusk", sun_az=-80, strength=0.8)
    s.hero(u=0.27, height=0.22, face_v=0.72, cam_h=0.7, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    CUT = -0.5; VZ0 = -1.25; VZ1 = -0.22; VR0 = 0.35; VR1 = 1.75
    la = W(rt, fh, 0.95, 0.0)
    street(s, rt, fh, yc, lit=(0, 1, 2, 3), cut=CUT, car=(2.9, 2.2, 3), seed=4)
    soil = FX.ph_mat("brown_mud", scale=0.8, name="street soil", bump=1.5, tint="#5A4636")
    brick = FX.ph_mat("red_brick_03", scale=0.7, name="vault brick", bump=1.4) if FX.have("red_brick_03") else _mat("vault brick", "#7A3A2A", rough=0.8)
    def slab(name, r0, r1, z0, z1, m, f0=CUT, f1=CUT + 0.9):
        c = W(rt, fh, (r0 + r1) / 2, (f0 + f1) / 2, (z0 + z1) / 2)
        o = K.box(name, tuple(c), (r1 - r0, f1 - f0, z1 - z0), m, bev=0.0); o.rotation_euler.z = yc; return o
    slab("soil left", -8, VR0, -1.9, -0.02, soil); slab("soil right", VR1, 8, -1.9, -0.02, soil)
    slab("soil under", VR0, VR1, -1.9, VZ0, soil); slab("road bed", VR0, VR1, VZ1, -0.02, _mat("road bed", "#3A3C40", rough=0.8))
    slab("vault back", VR0, VR1, VZ0, VZ1, brick, f0=CUT + 0.75, f1=CUT + 0.9)
    slab("vault floor", VR0, VR1, VZ0, VZ0 + 0.05, _mat("vault floor", "#4A4640", rough=0.7), f1=CUT + 0.75)
    cab = _mat("old cable lead", "#2C2E33", rough=0.45, metal=0.3); cu = _mat("bare copper", "#D9782A", rough=0.25, metal=1.0, emit=0.6)
    CZ = -0.8
    for k, (cz, cf) in enumerate(((CZ, 0.3), (CZ - 0.22, 0.5))):
        c = W(rt, fh, (VR0 + VR1) / 2, CUT + cf, cz)
        K.cyl(f"power cable {k}", tuple(c), 0.07, VR1 - VR0, cab, rot=(0, RAD(90), yc), v=20)
    hit = W(rt, fh, 0.95, CUT + 0.3, CZ)
    bare = K.cyl("bare copper patch", tuple(hit), 0.074, 0.3, cu, rot=(0, RAD(90), yc), v=20)
    _keyscale(s, bare, [(0.0, (0.2, 0.2, 0.02)), (0.12, (0.2, 0.2, 0.02)), (0.4, (1, 1, 1)), (1.0, (1, 1, 1))])
    shaft = K.cyl("manhole shaft", tuple(W(rt, fh, 0.95, CUT + 0.3, (VZ1 - 0.02) / 2)), 0.2, 0.0 - VZ1, _mat("shaft dark", "#141414", rough=0.9), v=24)
    lo, R = lid(s, (la.x, la.y + 0.0, 0.004), frame=False)
    lo.location = tuple(W(rt, fh, 0.95, CUT + 0.3, 0.004)); la = Vector(lo.location)
    drop = _mat("salt water drop", "#9CC4D8", rough=0.1, emit=0.3)
    for k in range(5):
        d = K.sph(f"brine drop {k}", (la.x, la.y, -0.3), 0.03, drop, scale=(1, 1, 1.5))
        td = 0.04 + k * 0.075
        s.fall(d, Vector((la.x, la.y, VZ1 - 0.02)), Vector((hit.x, hit.y, CZ + 0.08)), td, td + 0.06)
        s.appear(d, 0.0, show=False); s.appear(d, td); s.appear(d, td + 0.065, show=False)
    ts = 0.44; tb = 0.62
    for k in range(3):
        s.flash(tuple(hit + Vector((0, 0, 0.1))), ts + k * 0.05, power=500.0, col=(0.7, 0.85, 1.0), dur=0.12, r=0.1, name=f"cable arc {k}")
    FX.embers(origin=(hit.x, hit.y, hit.z + 0.06), n=26, speed=1.8, cone=1.2, size=(0.005, 0.012), t0=s.T(ts), t1=s.T(tb), period=0.3, seed=6, ground_z=VZ0 + 0.05, splats=0, name="cable sparks")
    s.glow(tuple(W(rt, fh, 1.05, CUT + 0.35, -0.6)), power=160.0, col=HOTC, keys=[(0.0, 0.0), (ts, 0.0), (ts + 0.05, 0.3), (tb - 0.02, 1.0), (tb + 0.05, 2.5), (1.0, 1.2)], r=0.3, name="vault glow")
    FX.fire(base=(la.x, la.y, 0.0), w=0.55, h=3.4, smoke=4.0, lean=(0.08, 0.03), seed=3.0, name="lid fire", brightness=11.0,
            keys=[(0.0, 0.0), (s.T(tb - 0.01), 0.0), (s.T(tb + 0.03), 1.0), (s.T(0.85), 0.75), (s.T(1.0), 0.55)])
    s.glow(tuple(W(rt, fh, 0.6, CUT - 1.6, -0.5)), power=260.0, col=(1.0, 0.95, 0.9), r=1.2, name="cut face fill")
    carp = W(rt, fh, 2.9, 2.2)
    roof = Vector((carp.x, carp.y, 1.42 * D.U - 0.02))
    apex = Vector(((la.x + roof.x) / 2, (la.y + roof.y) / 2, 5.2))
    s.move(lo, [(0.0, la, (0, 0, 0)), (tb, la, (0, 0, 0)), (tb + 0.05, la.lerp(apex, 0.5), (200, 40, 0)), (tb + 0.13, apex, (560, 90, 0)), (tb + 0.24, apex.lerp(roof, 0.6) + Vector((0, 0, 1.2)), (900, 140, 0)), (0.93, roof, (1080, 180, 0)), (1.0, roof, (1080, 180, 0))], by="self", ease=False)
    s.debris(Vector((roof.x, roof.y, roof.z)), 14, 0.93, _mat("car glass", "#BFD6E0", rough=0.1), speed=1.6, size=(0.01, 0.03), seed=9, spread=1.0, up=0.9, ground_z=0.0)
    bk, bm = held(s, "bucket", [(0.0, (0.3, 0.5, 0.0)), (1.0, (0.3, 0.5, 0.0))], height=0.32, name="salt bucket", at=(0, 0, -0.3 * D.U))
    hop(s, [(0.0, 0.0), (tb + 0.01, 0.0), (tb + 0.07, 0.25), (tb + 0.15, 0.0)])
    s.shake(tb, amp=0.05, dur=0.6); s.shake(0.93, amp=0.025, dur=0.3)
    caused(s, lo, bk, bm, bare)
    s.act([(0.04, "look", la, 0.8), (0.05, "face", "pleased"), (ts + 0.02, "face", "surprised", 1.0), (tb + 0.01, "face", "alarmed", 1.0), (tb + 0.08, "look", apex, 0.4), (0.9, "look", roof, 0.4), (0.96, "face", "worried")])
    nm = ["street", "pavement", "snow", "soil", "road bed", "vault", "power cable", "bare copper", "manhole shaft", "brine", "iron lid", "lid", "salt bucket", "brownstone", "parked car", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("the street is cut open toward the lens to show a brick vault under the road with two fat old power cables; salt water drips from the iron manhole lid onto a cable, the cable's cover rots to bare copper and sparks, the vault glows orange, and the iron lid blasts up out of the street on a column of fire past Data, who stands beside it holding his salt bucket, and it lands on the roof of a parked car",
              [lo, bare], 0.04, 0.95, moves=[lo])
    s.crane(tb - 0.02, 0.92, 0.55)
    return s.done()


# ============================================================ 5: the lid with vents
def shot5():
    """FEELING: curiosity. TECHNIQUE: MEDIUM (about 0.3), a slow push. Blocking: Data at frame RIGHT on the street,
    the open manhole at his left hand, brownstones lit behind. Performance: he lowers a new lid full of vent slots into
    the hole; a thin plume of smoke rises through it instead of a blast; he looks at it, then takes one step away."""
    s = D.Shot(globals(), "vented_lid_crosswalk")
    s.sky("dusk", sun_az=-140, strength=0.8)
    s.hero(u=0.68, height=0.3, face_v=0.56, yaw=-32)
    rt, fh, yc = basis(s)
    s.act([(0.02, "step", (-0.06, -0.14), 0.9)])
    t0 = 0.22; t1 = 0.42; hi = (0.5, 0.8, 0.3); lowp = (0.5, 1.0, -0.7)
    hl = s.hand_point("L", lowp, t1)
    street(s, rt, fh, yc, lit=(0, 1, 2, 3), car=(-3.6, 3.4, 4), seed=5)
    la = Vector((hl.x, hl.y, 0.0))
    K.cyl("open manhole", (la.x, la.y, 0.003), 0.3, 0.006, _mat("shaft dark", "#0C0C0C", rough=0.95), v=40)
    K.cyl("open manhole frame", (la.x, la.y, 0.002), 0.36, 0.004, _mat("lid frame iron", IRON, rough=0.6, metal=0.7), v=40)
    seat, R = lid(s, (la.x, la.y, 0.008), kind="vent_lid", name="vented lid", height=0.035, frame=False)
    s.appear(seat, 0.0, show=False); s.appear(seat, t1)
    e = _E("vented lid in hand")
    hm = s.real("vent_lid", at=(0, 0, -0.035 * D.U), yaw=0, height=0.035, name="vented lid carried"); hm.parent = e
    s.handle(e, rel([(0.0, hi), (t0, hi), (t1, lowp), (t1 + 0.12, (0.4, 0.6, 0.0)), (1.0, (0.4, 0.6, 0.0))], n=40), side="L", back=None, both=False, under=0.0, lead=0.9)
    s.appear(e, t1, show=False); s.appear(hm, t1, show=False)
    FX.steam(base=(la.x, la.y, 0.03), w=0.3, h=2.6, dens=3.0, col=(0.55, 0.55, 0.57), seed=8.0, name="vent plume",
             keys=[(0.0, 0.0), (s.T(t1 + 0.03), 0.0), (s.T(t1 + 0.14), 1.0), (s.T(1.0), 0.9)])
    s.glow((la.x, la.y, 0.15), power=14.0, col=HOTC, keys=[(0.0, 1.0), (t1, 1.0), (t1 + 0.1, 0.35), (1.0, 0.3)], r=0.2, name="hole glow")
    caused(s, seat, e, hm)
    s.act([(0.04, "look", la, 0.8), (0.05, "face", "determined"), (t1 + 0.16, "face", "pleased", 1.0), (0.7, "face", "worried", 1.0), (0.74, "step", (0.22, 0.05), 0.9), (0.9, "look", "lens", 1.0)])
    nm = ["street", "pavement", "snow", "open manhole", "vented lid", "lid", "brownstone", "parked car", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a snowy street of lit brownstone houses Data lowers a new iron lid full of vent slots into an open manhole that glows orange; a thin grey plume of smoke rises gently through the slots instead of a blast; he looks at it, then takes a careful step away from it",
              [seat, e], 0.05, 0.92, moves=[e])
    s.push(0.0, 1.0, to=Vector((la.x, la.y, 0.4)), k=0.08)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
