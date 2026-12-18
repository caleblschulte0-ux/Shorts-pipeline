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


def salted(s, e, bm, t0, deg=65.0):
    """the bucket is FULL OF SALT (a white heap at its rim) and tips as he throws it"""
    heap = K.sph("salt heap", (0, 0, 0), 0.06, _mat("road salt", "#FFFFFF", rough=0.6), scale=(1, 1, 0.45), seg=16, ring=8)
    bm.rotation_mode = 'XYZ'
    heap.parent = bm; heap.matrix_parent_inverse = bm.matrix_basis.inverted(); heap.location = (0, 0, -0.075)
    for t_, a in ((0.0, 0.0), (t0 - 0.08, 0.0), (t0, deg), (t0 + 0.1, deg), (t0 + 0.26, 0.0), (1.0, 0.0)):
        bm.rotation_euler.x = RAD(a); bm.keyframe_insert("rotation_euler", index=0, frame=D._F(s.T(t_)))
    return heap


def throw_salt(s, p, t, n=170, seed=7, speed=1.8):
    return s.debris(p, n, t, _mat("road salt", "#FFFFFF", rough=0.6), speed=speed, size=(0.012, 0.026), seed=seed, spread=0.7, up=0.7, ground_z=0.02, life=None)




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


# ============================================================ shared: snow, the cut street, the stream
def snow_lumps(s, c, n, r0, r1, seed, melt=None, keep=None):
    """ploughed snow in small uneven lumps round c (never one smooth blob); melt=(t0, t1): they sink into slush"""
    snow = FX.ph_mat("snow_02", scale=0.5, name="lumpy snow", bump=2.0) if FX.have("snow_02") else _mat("lumpy snow", "#F1F4F8", rough=0.95)
    rnd = random.Random(seed); out = []
    for k in range(n):
        a = rnd.uniform(0, 6.283); d = rnd.uniform(r0, r1)
        if keep and not keep(Vector((c.x + math.cos(a) * d, c.y + math.sin(a) * d, 0.0))): continue
        o = K.sph(f"snow lump {seed} {k}", (c.x + math.cos(a) * d, c.y + math.sin(a) * d, 0.0), rnd.uniform(0.09, 0.2), snow,
                  scale=(rnd.uniform(1.2, 2.2), rnd.uniform(0.9, 1.5), rnd.uniform(0.12, 0.22)), seg=18, ring=8)
        o.rotation_euler.z = rnd.uniform(0, 3.14)
        if melt:
            ta = melt[0] + rnd.uniform(0, 0.08); tb_ = rnd.uniform(melt[0] + 0.2, melt[1])
            _keyscale(s, o, [(0.0, tuple(o.scale)), (ta, tuple(o.scale)), (tb_, (o.scale.x * 0.4, o.scale.y * 0.4, 0.03)), (1.0, (o.scale.x * 0.3, o.scale.y * 0.3, 0.02))])
        out.append(o)
    return out


def vault(s, rt, fh, yc, CUT, VR0, VR1, VZ0, VZ1, LR, CZ=-0.8):
    """the street cut open toward the lens: soil, a brick vault under the road, two banded lead cables, the shaft
    under the lid. Returns (hit, the point on the near cable right under the lid)."""
    soil = FX.ph_mat("brown_mud", scale=0.8, name="street soil", bump=1.5, tint="#8A6A50")
    brick = FX.ph_mat("red_brick_03", scale=0.7, name="vault brick", bump=1.4) if FX.have("red_brick_03") else _mat("vault brick", "#7A3A2A", rough=0.8)
    def slab(name, r0, r1, z0, z1, m, f0=CUT, f1=CUT + 0.9):
        c = W(rt, fh, (r0 + r1) / 2, (f0 + f1) / 2, (z0 + z1) / 2)
        o = K.box(name, tuple(c), (r1 - r0, f1 - f0, z1 - z0), m, bev=0.0); o.rotation_euler.z = yc; return o
    slab("soil left", -8, VR0, -2.4, -0.02, soil); slab("soil right", VR1, 8, -2.4, -0.02, soil)
    slab("soil under", VR0, VR1, -2.4, VZ0, soil); slab("road bed", VR0, VR1, VZ1, -0.02, _mat("road bed", "#55585C", rough=0.8))
    slab("vault back", VR0, VR1, VZ0, VZ1, brick, f0=CUT + 0.75, f1=CUT + 0.9)
    slab("vault floor", VR0, VR1, VZ0, VZ0 + 0.05, _mat("vault floor", "#5A564E", rough=0.7), f1=CUT + 0.75)
    cab = _mat("old cable lead", "#34363B", rough=0.4, metal=0.5); band = _mat("cable band", "#6E7178", rough=0.35, metal=0.8)
    for k, (cz, cf) in enumerate(((CZ, 0.3), (CZ - 0.24, 0.5))):
        c = W(rt, fh, (VR0 + VR1) / 2, CUT + cf, cz)
        K.cyl(f"power cable {k}", tuple(c), 0.075, VR1 - VR0, cab, rot=(0, RAD(90), yc), v=24)
        n = max(3, int((VR1 - VR0) / 0.22))
        for q in range(n):
            r_ = VR0 + (q + 0.5) * (VR1 - VR0) / n
            if abs(r_ - LR) < 0.2 and k == 0: continue
            K.cyl(f"power cable {k} band {q}", tuple(W(rt, fh, r_, CUT + cf, cz)), 0.082, 0.03, band, rot=(0, RAD(90), yc), v=24)
    hit = W(rt, fh, LR, CUT + 0.3, CZ)
    K.cyl("manhole shaft", tuple(W(rt, fh, LR, CUT + 0.3, (VZ1 - 0.02) / 2)), 0.2, 0.0 - VZ1, _mat("shaft dark", "#141414", rough=0.9), v=24)
    s.glow(tuple(W(rt, fh, (VR0 + VR1) / 2 - 0.4, CUT - 1.6, -0.5)), power=320.0, col=(1.0, 0.96, 0.9), r=1.2, name="cut face fill")
    return hit


def stream(s, top, H, keys, name="melt water stream", r=0.018, col="#8FC6DC"):
    """a thin stream of water that grows DOWN from `top` to length H: keys [(t, share of H)]"""
    o = K.cyl(name, (top.x, top.y, top.z - H / 2), r, H, _mat(f"{name} water", col, rough=0.08, emit=0.5), v=12)
    for t_, k in keys:
        f = D._F(s.T(t_)); k = max(k, 0.005)
        o.scale = (1, 1, k); o.location.z = top.z - k * H / 2
        o.keyframe_insert("scale", frame=f); o.keyframe_insert("location", frame=f)
    return o


# ============================================================ 1: the blast
def shot1():
    """FEELING: shock. TECHNIQUE: MEDIUM-WIDE (about 0.22), Data low in the frame, the lens pushing up toward the lid in
    the air. Blocking: a dusk street of brownstones, a rattling iron lid with fire licking round it at his right, snow
    in lumps. Performance: he flings road salt from a bucket over the lid; a column of fire throws the lid up past the
    windows, it turns in the air and slams down on the road beside the hole."""
    s = D.Shot(globals(), "dusk_street_glowing_lid")
    s.sky("dusk", sun_az=-60, strength=0.7)
    s.hero(u=0.22, height=0.3, face_v=0.3, cam_h=0.45, yaw=32)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    t0 = 0.16; tb = 0.22; back_ = (0.3, 0.5, 0.0); fling = (0.4, 0.8, 0.1)
    hp = s.hand_point("R", fling, t0)
    la = W(rt, fh, 1.08, 1.2)
    street(s, rt, fh, yc, lit=(0, 1, 2, 3), car=(3.6, 3.4, 1), seed=1)
    snow_lumps(s, la, 34, 0.5, 1.5, 11)
    K.cyl("melt ring", (la.x, la.y, 0.006), 0.42, 0.006, _mat("wet asphalt", "#1E2022", rough=0.2), v=48)
    lo, R = lid(s, (la.x, la.y, 0.016))
    K.cyl("lid hot rim", (la.x, la.y, 0.0165), R + 0.012, 0.004, _mat("lid ember", "#FF6A14", rough=0.4, emit=6.0), v=48)
    s.glow((la.x, la.y, 0.12), power=60.0, col=HOTC, keys=[(0.0, 0.6), (0.08, 1.0), (tb, 0.8), (tb + 0.03, 3.0), (0.6, 1.6), (1.0, 1.2)], r=0.3, name="lid glow")
    FX.fire(base=(la.x, la.y, 0.0), w=0.6, h=3.8, smoke=4.0, lean=(0.08, 0.05), seed=2.0, name="lid fire", brightness=11.0,
            keys=[(0.0, 0.14), (s.T(tb - 0.01), 0.16), (s.T(tb + 0.03), 1.0), (s.T(0.7), 0.8), (s.T(1.0), 0.6)])
    p0 = Vector(lo.location); land = Vector((la.x, la.y, 0.03)) + rt * 0.55 - fh * 0.75
    up_ = lambda z, k: p0.lerp(land, k) + Vector((0, 0, z))
    s.move(lo, [(0.0, p0, (0, 0, 0)), (0.07, p0 + Vector((0, 0, 0.02)), (3, 0, 0)), (0.11, p0, (0, 0, 0)), (tb, p0, (0, 0, 0)),
                (tb + 0.04, up_(0.55, 0.1), (140, 20, 0)), (tb + 0.09, up_(0.85, 0.25), (300, 50, 0)), (0.38, up_(1.0, 0.45), (470, 80, 0)),
                (0.46, up_(0.9, 0.62), (600, 100, 0)), (0.54, up_(0.55, 0.82), (700, 115, 0)), (0.6, land, (720, 120, 0)), (1.0, land, (720, 120, 0))], by="self", ease=False)
    FX.embers(origin=(la.x, la.y, 0.05), n=50, speed=3.6, cone=0.7, size=(0.006, 0.016), t0=s.T(tb), t1=s.T(tb + 0.25), period=0.5, seed=3, ground_z=0.0, splats=0, name="lid sparks")
    s.debris(Vector(land), 16, 0.6, _mat("road chips", "#3A3C40", rough=0.9), speed=1.8, size=(0.01, 0.03), seed=5, spread=1.0, up=0.9, ground_z=0.0)
    throw_salt(s, Vector((hp.x, hp.y, hp.z)) + rt * 0.1, t0 + 0.01, speed=2.4)
    bk, bm = held(s, "bucket", [(0.0, back_), (t0 - 0.1, back_), (t0, fling), (t0 + 0.08, fling), (t0 + 0.3, back_), (1.0, back_)], height=0.32, name="salt bucket", at=(0, 0, -0.3 * D.U))
    salted(s, bk, bm, t0)
    s.flash((la.x, la.y, 0.5), tb + 0.01, power=1500.0, col=(1.0, 0.7, 0.3), dur=0.3, r=0.4, name="blast flash")
    s.debris(Vector((la.x, la.y, 0.05)), 26, tb + 0.01, _mat("road chips", "#3A3C40", rough=0.9), speed=3.4, size=(0.02, 0.05), seed=12, spread=1.0, up=1.4, ground_z=0.0)
    s.shake(tb + 0.01, amp=0.05, dur=0.5); s.shake(0.6, amp=0.03, dur=0.3)
    caused(s, lo, bk, bm)
    s.act([(0.04, "look", la, 0.8), (0.05, "face", "pleased"), (tb + 0.02, "face", "alarmed", 1.0), (tb + 0.08, "look", up_(1.0, 0.45), 0.5), (0.62, "look", land, 0.5), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["street", "pavement", "snow", "melt ring", "iron lid", "lid", "salt bucket", "brownstone", "parked car", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at dusk on a snowy street of brownstone houses Data flings white road salt from a bucket over a glowing iron manhole lid; a column of fire bursts out of the hole and throws the heavy iron lid spinning up past the lit windows, and it slams down on the road beside the burning hole",
              [lo, bk], 0.05, 0.9, moves=[bk, lo])
    s.push(0.0, 1.0, to=Vector((la.x, la.y, 0.8)), k=0.1)
    return s.done()


# ============================================================ 2: one after another
def shot2():
    """FEELING: chaos. TECHNIQUE: WIDE (about 0.16), a slow orbit. Blocking: a fire engine fills the block behind
    Data, a firefighter stands by, three manholes run away down the street, the nearest one burning. Performance: he
    hoses the nearest fire out with the engine's hose; the next manhole catches, then the one after."""
    s = D.Shot(globals(), "brownstone_block_smoking_lids")
    s.sky("dusk", sun_az=-30, strength=0.8)
    s.hero(u=0.2, height=0.16, face_v=0.34, cam_h=1.0, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    aim = (0.4, 0.8, 0.0)
    hp = s.hand_point("R", aim, 0.3)
    street(s, rt, fh, yc, lit=(0, 1, 2, 3), seed=2, houses=7)
    pts = [W(rt, fh, 1.4, 0.2), W(rt, fh, 1.75, 1.5), W(rt, fh, 2.0, 2.6)]
    los = [lid(s, (p.x, p.y, 0.004), name=f"iron lid {k}")[0] for k, p in enumerate(pts)]
    burn = [[(0.0, 1.0), (0.2, 1.0), (0.46, 0.0), (1.0, 0.0)],
            [(0.0, 0.0), (0.3, 0.0), (0.34, 1.0), (1.0, 0.9)],
            [(0.0, 0.0), (0.56, 0.0), (0.6, 1.0), (1.0, 1.0)]]
    for k, p in enumerate(pts):
        FX.fire(base=(p.x, p.y, 0.0), w=0.5, h=2.8, smoke=4.0, lean=(0.1, 0.03), seed=4.0 + k, name=f"lid fire {k}", brightness=10.0, keys=[(s.T(t_), v) for t_, v in burn[k]])
        snow_lumps(s, p, 10, 0.45, 0.9, 20 + k)
    truck = s.real("fire_truck", at=tuple(W(rt, fh, 0.5, 3.3)), yaw=math.degrees(yc) + 90, height=3.0, name="fire engine")
    ff = s.real("firefighter", at=tuple(W(rt, fh, 0.75, 1.3)), yaw=math.degrees(yc) + 200, name="firefighter")
    e = _E("spray nozzle")
    K.cyl("brass nozzle", (0, 0, 0), 0.02, 0.16, _mat("nozzle brass", "#C9A03A", rough=0.3, metal=1.0), rot=(0, RAD(90), 0), v=14, parent=e)
    s.handle(e, rel([(0.0, aim), (1.0, aim)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    s.tether("fire hose", tuple(W(rt, fh, 0.3, 2.5, 0.45)), e, r=0.02, m=_mat("fire hose", "#C8B88A", rough=0.8), sag=0.5)
    tgt = Vector((pts[0].x, pts[0].y, 0.25)); a_ = Vector((hp.x, hp.y, hp.z)); a_ = a_ + (tgt - a_).normalized() * 0.12; d = tgt - a_
    jet = K.cyl("water jet", tuple((a_ + tgt) / 2), 0.032, d.length, _mat("hose water", "#6FC3EE", rough=0.1, emit=1.2), v=12)
    jet.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    s.appear(jet, 0.0, show=False); s.appear(jet, 0.08); s.appear(jet, 0.52, show=False)
    for k in range(5):
        splash(s, tuple(tgt), 0.1 + 0.08 * k, n=26, seed=30 + k, col="#8FD0F2", name="hose splash")
    FX.steam(base=(pts[0].x, pts[0].y, 0.03), w=0.3, h=2.0, dens=3.0, seed=9.0, name="doused steam", keys=[(0.0, 0.0), (s.T(0.3), 0.0), (s.T(0.48), 1.0), (s.T(1.0), 0.5)])
    caused(s, e, jet, *los)
    s.act([(0.04, "look", pts[0], 0.8), (0.05, "face", "determined"), (0.36, "look", pts[1], 0.6), (0.38, "face", "surprised", 1.0), (0.62, "look", pts[2], 0.6), (0.64, "face", "alarmed", 1.0), (0.9, "look", "lens", 1.0), (0.92, "face", "worried")])
    nm = ["street", "pavement", "snow", "iron lid", "lid", "hose", "brownstone", "fire engine", "firefighter", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a snowy block of brownstone houses a red fire engine and a firefighter stand behind Data as he hoses a burning manhole with the engine's hose; the fire dies in steam, and at once the next manhole down the street bursts into flame, and then the one after it",
              [e] + los, 0.05, 0.94, moves=[e])
    s.orbit(0.0, 1.0, 6)
    return s.done()


# ============================================================ 3: the melt runs down onto the cables
def shot3():
    """FEELING: curiosity. TECHNIQUE: MEDIUM-CLOSE (about 0.36), a push down into the vault. Blocking: the street is cut
    open toward the lens: Data on the road at frame left with his bucket, a snowy lid at his right, and under it a brick
    vault with two banded cables. Performance: he throws salt on the snow; it sinks to slush and a stream of melt
    water runs down through the lid onto the cable and pools on the vault floor."""
    s = D.Shot(globals(), "snowy_curb_salt_bucket")
    s.sky("day", sun_az=-50, strength=0.9)
    s.hero(u=0.3, height=0.36, face_v=0.74, cam_h=0.5, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    t0 = 0.2; back_ = (0.3, 0.5, 0.0); fling = (0.4, 0.8, 0.1)
    hp = s.hand_point("R", fling, t0)
    CUT = -0.45; VZ0 = -1.05; VZ1 = -0.2; VR0 = 0.12; VR1 = 1.0; LR = 0.56; CZ = -0.66
    street(s, rt, fh, yc, lit=(), cut=CUT, seed=3)
    hit = vault(s, rt, fh, yc, CUT, VR0, VR1, VZ0, VZ1, LR, CZ=CZ)
    lo, R = lid(s, tuple(W(rt, fh, LR, CUT + 0.3, 0.004)), frame=False)
    la = Vector(lo.location)
    lumps = snow_lumps(s, la, 44, 0.0, 0.42, 4, melt=(t0 + 0.06, 0.62), keep=lambda q: q.dot(fh) > CUT + 0.1)
    sl = K.cyl("slush pool", (la.x, la.y, 0.012), 0.4, 0.005, _mat("grey slush", "#8E979D", rough=0.12), v=40)
    _keyscale(s, sl, [(0.0, (0.05, 0.05, 1)), (t0 + 0.08, (0.05, 0.05, 1)), (0.6, (1, 1, 1)), (1.0, (1, 1, 1))])
    throw_salt(s, Vector((hp.x, hp.y, hp.z)) + rt * 0.1, t0 + 0.01, speed=1.5)
    top = Vector((la.x, la.y, 0.0))
    st = stream(s, top, 0.0 - (CZ + 0.07), [(0.0, 0.0), (0.4, 0.0), (0.56, 1.0), (1.0, 1.0)], r=0.035, col="#3FA6E0")
    pool = K.cyl("vault puddle", tuple(W(rt, fh, LR, CUT + 0.36, VZ0 + 0.056)), 0.36, 0.006, _mat("vault water", "#3FA6E0", rough=0.05, emit=0.4), v=32)
    _keyscale(s, pool, [(0.0, (0.02, 0.02, 1)), (0.58, (0.02, 0.02, 1)), (0.95, (1, 0.7, 1)), (1.0, (1, 0.7, 1))])
    for k in range(5):
        splash(s, (hit.x, hit.y, CZ + 0.09), 0.57 + 0.08 * k, n=12, seed=40 + k, col="#6FC3EE", name="cable splash")
    bk, bm = held(s, "bucket", [(0.0, back_), (t0 - 0.12, back_), (t0, fling), (t0 + 0.08, fling), (t0 + 0.3, back_), (1.0, back_)], height=0.32, name="salt bucket", at=(0, 0, -0.3 * D.U))
    salted(s, bk, bm, t0)
    caused(s, bk, bm, sl, st, pool, *lumps)
    s.act([(0.04, "look", la, 0.8), (0.05, "face", "pleased"), (0.58, "look", hit, 0.7), (0.6, "face", "surprised", 1.0), (0.9, "face", "worried")])
    nm = ["street", "pavement", "snow", "slush", "soil", "road bed", "vault", "power cable", "manhole shaft", "melt water", "iron lid", "lid", "salt bucket", "brownstone", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("the street is cut open toward the lens: Data stands on the road and throws white salt from a bucket over the snow on an iron manhole lid; the snow sinks into grey slush, and a stream of melt water runs down through the lid into a brick vault under the road, onto a fat old power cable, and pools on the vault floor",
              [bk, st], 0.05, 0.94, moves=[bk])
    s.push(0.3, 1.0, to=Vector((hit.x, hit.y, CZ)), k=0.07)
    return s.done()


# ============================================================ 4: under the street, and the blast
def shot4():
    """FEELING: dread. TECHNIQUE: MEDIUM-WIDE (about 0.22), a slow push on the vault. Blocking: the cut street again but
    at dusk and wider: the vault and its dripping cable in the lower frame, Data on the road at far left, a car parked
    across the street. Performance: he tips the last of the salt onto the lid; the wet cable rots to frayed copper with
    a green crust, arcs, the vault fills with orange light, and the lid is thrown up on fire and comes down on the car."""
    s = D.Shot(globals(), "cutaway_cable_vault_blast")
    s.sky("dusk", sun_az=-80, strength=0.8)
    s.hero(u=0.85, height=0.22, face_v=0.6, cam_h=0.7, yaw=-30)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (-0.06, -0.14), 0.9)])
    CUT = -0.5; VZ0 = -1.25; VZ1 = -0.22; VR0 = -2.05; VR1 = -0.6; LR = -1.38; CZ = -0.8
    tip = (0.4, 0.8, 0.1); hold = (0.3, 0.5, 0.0)
    hp = s.hand_point("L", tip, 0.14)
    street(s, rt, fh, yc, lit=(0, 1, 2, 3), cut=CUT, car=(-1.5, 3.1, 3), seed=4)
    hit = vault(s, rt, fh, yc, CUT, VR0, VR1, VZ0, VZ1, LR, CZ=CZ)
    lo, R = lid(s, tuple(W(rt, fh, LR, CUT + 0.3, 0.004)), frame=False)
    la = Vector(lo.location)
    snow_lumps(s, la, 24, 0.4, 0.9, 15, keep=lambda q: q.dot(fh) > CUT + 0.12)
    ts = 0.36; tb = 0.5
    st = stream(s, Vector((la.x, la.y, 0.0)), 0.0 - (CZ + 0.07), [(0.0, 1.0), (tb - 0.02, 1.0), (tb + 0.02, 0.0), (1.0, 0.0)], name="salt water stream")
    cu = _mat("bare copper", "#D9782A", rough=0.25, metal=1.0, emit=0.5); green = _mat("copper rot", "#3FA98A", rough=0.9)
    rnd = random.Random(8); rot = []
    for k in range(9):                                                 # the sheath rots open: frayed copper strands and a green crust
        a = rnd.uniform(-0.9, 0.9); off = rnd.uniform(-0.13, 0.13)
        c = hit + rt * off + Vector((0, 0, 0.07))
        o = K.cyl(f"copper strand {k}", tuple(c), 0.014, rnd.uniform(0.18, 0.32), cu, rot=(rnd.uniform(-0.6, 0.6), a, yc), v=8); rot.append(o)
        _keyscale(s, o, [(0.0, (1, 1, 0.02)), (0.1, (1, 1, 0.02)), (ts - 0.02, (1, 1, 1)), (1.0, (1, 1, 1))])
    for k in range(10):
        c = hit + rt * rnd.uniform(-0.17, 0.17) + Vector((0, 0, 0.06)) - fh * rnd.uniform(0.0, 0.05)
        o = K.sph(f"green crust {k}", tuple(c), rnd.uniform(0.035, 0.06), green, scale=(1.3, 1, 0.7), seg=10, ring=6); rot.append(o)
        _keyscale(s, o, [(0.0, (0.02, 0.02, 0.02)), (0.06 + 0.02 * k, (0.02, 0.02, 0.02)), (ts - 0.04, tuple(o.scale)), (1.0, tuple(o.scale))])
    for k in range(4):
        s.flash(tuple(hit + Vector((0, 0, 0.12))), ts + k * 0.035, power=600.0, col=(0.7, 0.85, 1.0), dur=0.12, r=0.1, name=f"arc light {k}")
    FX.embers(origin=(hit.x, hit.y, hit.z + 0.08), n=30, speed=1.8, cone=1.2, size=(0.005, 0.012), t0=s.T(ts), t1=s.T(tb), period=0.3, seed=6, ground_z=VZ0 + 0.05, splats=0, name="arc sparks")
    s.glow(tuple(W(rt, fh, LR - 0.1, CUT + 0.35, -0.6)), power=180.0, col=HOTC, keys=[(0.0, 0.0), (ts, 0.0), (ts + 0.05, 0.4), (tb - 0.02, 1.0), (tb + 0.05, 2.5), (1.0, 1.2)], r=0.3, name="vault glow")
    FX.fire(base=(la.x, la.y, 0.0), w=0.55, h=3.2, smoke=4.0, lean=(-0.08, 0.03), seed=3.0, name="lid fire", brightness=11.0,
            keys=[(0.0, 0.0), (s.T(tb - 0.01), 0.0), (s.T(tb + 0.03), 1.0), (s.T(0.85), 0.75), (s.T(1.0), 0.55)])
    carp = W(rt, fh, -1.5, 3.1)
    roof = Vector((carp.x, carp.y, 1.42 * D.U - 0.02))
    arc = lambda z, k: la.lerp(roof, k) + Vector((0, 0, z))
    s.move(lo, [(0.0, la, (0, 0, 0)), (tb, la, (0, 0, 0)), (tb + 0.05, arc(1.0, 0.08), (160, 30, 0)), (tb + 0.11, arc(1.4, 0.2), (330, 60, 0)), (0.68, arc(1.6, 0.4), (520, 90, 0)),
                (0.78, arc(1.4, 0.62), (700, 120, 0)), (0.87, arc(0.9, 0.84), (860, 150, 0)), (0.94, roof, (1080, 180, 0)), (1.0, roof, (1080, 180, 0))], by="self", ease=False)
    s.debris(Vector((roof.x, roof.y, roof.z)), 16, 0.94, _mat("car glass", "#BFD6E0", rough=0.1), speed=1.6, size=(0.01, 0.03), seed=9, spread=1.0, up=0.9, ground_z=0.0)
    throw_salt(s, Vector((hp.x, hp.y, hp.z)) - rt * 0.1, 0.15, n=120, speed=1.6)
    bk, bm = held(s, "bucket", [(0.0, hold), (0.04, hold), (0.14, tip), (0.22, tip), (0.42, hold), (1.0, hold)], height=0.32, name="salt bucket", at=(0, 0, -0.3 * D.U), side="L")
    salted(s, bk, bm, 0.14)
    for k in range(14):                                                # salt crusted white on the wet cable
        K.sph(f"salt crust {k}", tuple(hit + rt * rnd.choice((-1, 1)) * rnd.uniform(0.24, 0.45) + Vector((0, 0, 0.072)) - fh * rnd.uniform(0.0, 0.04)), rnd.uniform(0.012, 0.022), _mat("road salt", "#FFFFFF", rough=0.6), seg=8, ring=5)
    FX.steam(base=tuple(W(rt, fh, LR, CUT + 0.3, VZ0 + 0.06)), w=0.45, h=0.8, dens=5.0, col=(0.78, 0.8, 0.3), seed=5.0, name="vault gas",
             keys=[(0.0, 0.0), (s.T(0.2), 0.0), (s.T(tb - 0.04), 1.0), (s.T(tb + 0.02), 0.0), (s.T(1.0), 0.0)])
    s.shake(tb, amp=0.05, dur=0.6); s.shake(0.94, amp=0.025, dur=0.3)
    caused(s, lo, bk, bm, st, *rot)
    s.act([(0.04, "look", la, 0.8), (0.05, "face", "pleased"), (ts + 0.02, "face", "surprised", 1.0), (tb + 0.01, "face", "alarmed", 1.0), (tb + 0.1, "look", arc(1.9, 0.4), 0.4), (0.9, "look", roof, 0.4), (0.96, "face", "worried")])
    nm = ["street", "pavement", "snow", "soil", "road bed", "vault", "power cable", "copper", "green crust", "manhole shaft", "salt water", "iron lid", "lid", "salt bucket", "brownstone", "parked car", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("the street is cut open toward the lens to show a brick vault under the road: Data tips salt onto an iron manhole lid and a stream of salt water runs down onto a fat old power cable; the cable rots open into frayed copper strands with a green crust and arcs blue-white, the vault fills with orange light, and the iron lid is thrown up out of the street on a column of fire, turns in the air and comes down on the roof of a parked car",
              [lo, st], 0.04, 0.95, moves=[lo, bk])
    s.push(0.0, 0.45, to=Vector((hit.x, hit.y, CZ)), k=0.1)
    return s.done()


# ============================================================ 5: the lid with vents
def shot5():
    """FEELING: uneasy calm. TECHNIQUE: CLOSE (about 0.42), a slow push to the lid. Blocking: Data at frame RIGHT on
    the street, an open manhole glowing at his left hand, brownstones lit behind. Performance: he lowers a new lid
    with long vent slots into the hole; thin smoke breathes out through the glowing slots and nothing blows."""
    s = D.Shot(globals(), "vented_lid_crosswalk")
    s.sky("blue_hour", sun_az=-140, strength=1.0)
    s.hero(u=0.66, height=0.42, face_v=0.62, yaw=-32)
    rt, fh, yc = basis(s)
    s.act([(0.02, "step", (-0.06, -0.14), 0.9)])
    t0 = 0.2; t1 = 0.4; td = 0.3; hi = (0.35, 0.6, -0.15); lowp = (0.4, 0.8, -0.3)
    hl = s.hand_point("L", lowp, td)
    street(s, rt, fh, yc, lit=(0, 1, 2, 3), car=(-3.6, 3.4, 4), seed=5)
    away = Vector((hl.x, hl.y, 0.0)).normalized() * 0.16
    la = Vector((hl.x, hl.y, 0.0)) + away
    snow_lumps(s, la, 18, 0.5, 1.1, 25)
    K.cyl("open manhole", (la.x, la.y, 0.003), 0.3, 0.006, _mat("shaft glow", "#3A1206", rough=0.95, emit=0.12), v=40)
    K.cyl("open manhole frame", (la.x, la.y, 0.002), 0.36, 0.004, _mat("lid frame iron", IRON, rough=0.6, metal=0.7), v=40)
    seat, R = lid(s, (la.x, la.y, 0.008), kind="vent_lid", name="vented lid", height=0.035, frame=False)
    s.appear(seat, 0.0, show=False); s.appear(seat, td)
    s.fall(seat, Vector((hl.x, hl.y, hl.z - 0.03)), Vector((la.x, la.y, 0.008)), td, t1, spin=(0, 0, 40))
    s.debris(Vector((la.x, la.y, 0.03)), 14, t1, _mat("lid ember", "#FF6A14", rough=0.4, emit=6.0), speed=1.6, size=(0.006, 0.014), seed=3, spread=1.0, up=1.0, ground_z=0.0, life=0.5)
    s.shake(t1, amp=0.02, dur=0.25)
    bpy.context.view_layer.update(); ztop = 0.008 + seat.dimensions.z + 0.004
    slotm = _mat("vent slot glow", "#FF8A2A", rough=0.6, emit=5.0)
    for k in range(6):                                                 # the vents: long slots the fire under shows through
        a = k * math.pi / 3
        b = K.box(f"vent slot {k}", (la.x + math.cos(a) * R * 0.55, la.y + math.sin(a) * R * 0.55, ztop), (R * 0.62, R * 0.17, 0.004), slotm, bev=0.0)
        b.rotation_euler.z = a
        s.appear(b, 0.0, show=False); s.appear(b, t1)
    e = _E("vented lid in hand")
    hm = s.real("vent_lid", at=(0, 0, -0.035 * D.U), yaw=0, height=0.035, name="vented lid carried"); hm.parent = e
    s.handle(e, rel([(0.0, hi), (t0, hi), (td, lowp), (td + 0.06, lowp), (td + 0.3, (0.3, 0.3, 0.0)), (1.0, (0.3, 0.3, 0.0))], n=40), side="L", back=None, both=False, under=0.0, lead=0.9)
    s.appear(e, td, show=False); s.appear(hm, td, show=False)
    FX.steam(base=(la.x, la.y, 0.1), w=0.1, h=1.4, dens=5.0, col=(0.6, 0.6, 0.62), seed=8.0, name="vent steam",
             keys=[(0.0, 0.0), (s.T(t1 + 0.2), 0.0), (s.T(t1 + 0.34), 1.0), (s.T(1.0), 0.9)])
    s.glow((la.x, la.y, 0.15), power=40.0, col=HOTC, keys=[(0.0, 1.0), (t1, 1.0), (t1 + 0.1, 0.5), (1.0, 0.45)], r=0.2, name="hole glow")
    caused(s, seat, e, hm)
    s.act([(0.04, "look", la, 0.8), (0.05, "face", "determined"), (t1 + 0.16, "face", "pleased", 1.0), (0.8, "face", "worried", 1.0), (0.9, "look", "lens", 1.0)])
    nm = ["street", "pavement", "snow", "open manhole", "vented lid", "vent slot", "lid", "brownstone", "parked car", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("just after sunset on a snowy street of lit brownstone houses Data lowers a new iron lid with long vent slots into an open manhole that glows orange; the slots glow, and thin grey smoke breathes gently out through them instead of a blast; he looks at it, then at us",
              [seat, e], 0.05, 0.92, moves=[e])
    s.push(0.0, 1.0, to=Vector((la.x, la.y, 0.2)), k=0.1)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
