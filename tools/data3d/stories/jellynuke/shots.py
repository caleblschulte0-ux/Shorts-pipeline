"""Jellyfish shut down France's biggest nuclear plant (Fortune/Bloomberg, 11 Aug 2026: a massive influx of jellyfish
forced EDF to shut three units at Gravelines and cut a fourth; CP24/AP: three of six reactors offline just before
midnight, jellyfish in the cooling systems, likely because of rising water temperatures). Five places, five events,
and Data's hands start each: he hauls up one jellyfish in a bucket while a pink carpet drifts into the intake bars
(medium, push); he cranks the sluice wheel and the sea races up the channel to six domes (wide, crane); he pours a
kettle off a pier and one jellyfish becomes a swarm (medium, orbit); the giant filter drum packs pink and stops as he
sweeps (medium-wide, push); he plunges a glass pipe stuffed with jellyfish as three of six lamps go dark (close)."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
SEA = "#2C5A57"
PINK = "#F08AB4"


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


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


def held(s, what, keys, height, at=(0, 0, 0), yaw=0, name=None, side="R", tilt=None, lead=0.9):
    """a real scanned tool in his hand, riding body-relative keys"""
    e = _E(name or what)
    m = s.real(what, at=at, yaw=yaw, height=height, name=f"{name or what} model"); m.parent = e
    if tilt: m.rotation_mode = 'XYZ'; m.rotation_euler = tuple(RAD(a) for a in tilt)
    s.handle(e, rel(keys, n=40), side=side, back=None, both=False, under=0.0, lead=lead)
    return e, m


def W(rt, fh, r, f, z=0.0):
    p = rt * r + fh * f
    return Vector((p.x, p.y, z))


def slab(name, rt, fh, yc, r0, r1, f0, f1, z0, z1, m, bev=0.0):
    """a block laid in the lens's own frame: r across the picture, f into it"""
    c = W(rt, fh, (r0 + r1) / 2, (f0 + f1) / 2, (z0 + z1) / 2)
    o = K.box(name, tuple(c), (r1 - r0, f1 - f0, z1 - z0), m, bev=bev); o.rotation_euler.z = yc
    return o


def sea(yc, area, z, col=SEA, wave=0.3, drift=(0.0, 0.25), name="sea"):
    """FX.water laid in the lens's frame: area is (r0, r1, f0, f1)"""
    w = FX.water(area=area, z=z, col=col, wave=wave, rough=0.1, drift=drift, name=name)
    w["water"].rotation_euler.z = yc
    return w


def conc(name="quay concrete", scale=1.4):
    return FX.ph_mat(first("concrete_floor_worn_001", "concrete_floor_02"), scale=scale, name=name, bump=1.3)


def first(*aids):
    return FX.first(*aids)[0]


def wallm(name="plant concrete", scale=2.0, tint=None):
    return FX.ph_mat("concrete_wall_008", scale=scale, name=name, bump=1.2, tint=tint) if FX.have("concrete_wall_008") else _mat(name, "#9A9A94", rough=0.8)


def steel(name="plant steel", tint=None, scale=1.0):
    return FX.ph_mat("metal_plate_02", scale=scale, name=name, bump=1.0, tint=tint) if FX.have("metal_plate_02") else _mat(name, "#6E7478", rough=0.4, metal=0.8)


def glass(name="pipe glass"):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.86, 0.95, 0.96, 1); bs.inputs["Roughness"].default_value = 0.04
    bs.inputs["Transmission Weight"].default_value = 1.0; bs.inputs["IOR"].default_value = 1.2
    return m


def jelly(s, p, k, h=2.0, yaw=0.0, squash=1.0):
    """one REAL jellyfish (the scan). h is its whole length in metres, bell to tentacle tips"""
    o = s.real("jellyfish", at=tuple(p), yaw=yaw, height=h, name=f"jellyfish {k}")
    if squash != 1.0: o.scale = (1, 1, squash)
    return o


def carpet(s, rt, fh, n, r0, r1, f0, f1, wz, seed, h=(1.6, 2.3), dip=0.6, k0=0):
    """jellyfish at the surface: the bell rides just out of the water, the tentacles hang under it"""
    rnd = random.Random(seed); out = []
    for k in range(n):
        hh = rnd.uniform(*h); r = rnd.uniform(r0, r1); f = rnd.uniform(f0, f1)
        o = jelly(s, W(rt, fh, r, f, wz - hh * D.U * dip), k0 + k, h=hh, yaw=rnd.uniform(0, 360))
        out.append((o, r, f, hh))
    return out


def dome(k, p, R=1.2, H=2.4):
    """one reactor building: a concrete drum under a low dome, a steel band and a service box"""
    m = wallm(); K.cyl(f"reactor dome {k} wall", (p.x, p.y, H / 2), R, H, m, v=48, bev=0.0)
    c = K.sph(f"reactor dome {k} cap", (p.x, p.y, H), R, m, scale=(1, 1, 0.5), seg=48, ring=20)
    K.cyl(f"reactor dome {k} band", (p.x, p.y, H * 0.98), R + 0.02, 0.08, steel("dome band steel", tint="#8A9096"), v=48, bev=0.0)
    return c


def plant(rt, fh, yc, f, rs, R=1.2, H=2.4, hall=True):
    """the plant on its coast: a row of reactor domes, the long turbine hall in front of them and a striped stack"""
    for k, r in enumerate(rs): dome(k, W(rt, fh, r, f + R + 1.6), R, H)
    if hall:
        hm = FX.ph_mat("box_profile_metal_sheet", scale=1.5, name="turbine hall sheet", tint="#C9D2D6", paint=True) if FX.have("box_profile_metal_sheet") else _mat("turbine hall sheet", "#B9C2C6", rough=0.5)
        slab("turbine hall", rt, fh, yc, min(rs) - R, max(rs) + R, f, f + 1.3, 0.0, H * 0.55, hm)
        slab("turbine hall roof", rt, fh, yc, min(rs) - R - 0.05, max(rs) + R + 0.05, f - 0.05, f + 1.35, H * 0.55, H * 0.55 + 0.06, steel("hall roof steel", tint="#5E666C"))
        st = W(rt, fh, max(rs) + R + 1.4, f + 1.0)
        K.cyl("plant stack", (st.x, st.y, H * 1.3), 0.2, H * 2.6, wallm("stack concrete", tint="#D8D4CC"), v=24, bev=0.0)
        K.cyl("plant stack band", (st.x, st.y, H * 2.45), 0.205, 0.3, _mat("stack red band", "#B6382C", rough=0.6), v=24, bev=0.0)


def dress(s, rt, fh, yc, rail=None, pipes=None, lamps=(), barriers=(), buoys=(), seed=0):
    """an industrial quay is never a bare slab: a steel handrail along the water (rail: (r, f0, f1)), a run of
    flanged pipes on saddles (pipes: (r, f0, f1)), real street lamps, concrete barriers and lifebuoys (Poly Haven)"""
    st = steel("rail steel", tint="#C9B23A")
    if rail:
        for r, f0, f1 in rail:
            n = max(2, int((f1 - f0) / 0.8))
            for k in range(n + 1):
                c = W(rt, fh, r, f0 + k * (f1 - f0) / n, 0.26)
                K.cyl(f"rail post {r:.1f} {k}", tuple(c), 0.018, 0.52, st, v=8)
            for z in (0.5, 0.28):
                c = W(rt, fh, r, (f0 + f1) / 2, z)
                K.cyl(f"rail bar {r:.1f} {z}", tuple(c), 0.014, f1 - f0, st, rot=(RAD(90), 0, yc), v=8)
    if pipes:
        pm = steel("pipe run steel", tint="#7F9AA6"); fm = steel("pipe run flange", tint="#4A5258")
        for q, (r, f0, f1) in enumerate(pipes):
            for j, (dr, z, rad) in enumerate(((0.0, 0.2, 0.09), (0.24, 0.16, 0.06))):
                c = W(rt, fh, r + dr, (f0 + f1) / 2, z)
                K.cyl(f"pipe run {q} {j}", tuple(c), rad, f1 - f0, pm, rot=(RAD(90), 0, yc), v=20, bev=0.0)
                n = max(2, int((f1 - f0) / 1.3))
                for k in range(n + 1):
                    c = W(rt, fh, r + dr, f0 + k * (f1 - f0) / n, z)
                    K.cyl(f"pipe run {q} {j} flange {k}", tuple(c), rad + 0.025, 0.05, fm, rot=(RAD(90), 0, yc), v=20, bev=0.0)
                    slab(f"pipe saddle {q} {j} {k}", rt, fh, yc, r + dr - 0.07, r + dr + 0.07, c.dot(fh) + 0.1, c.dot(fh) + 0.2, 0.0, z - rad + 0.02, wallm("saddle concrete"))
    for k, (r, f) in enumerate(lamps):
        if FX.have("street_lamp_01"): s.model("street_lamp_01", at=tuple(W(rt, fh, r, f)), yaw=math.degrees(yc) + 90, name=f"quay lamp {k}")
    for k, (r, f, a) in enumerate(barriers):
        if FX.have("concrete_road_barrier"): s.model("concrete_road_barrier", at=tuple(W(rt, fh, r, f)), yaw=math.degrees(yc) + a, name=f"quay barrier {k}")
    for k, (r, f) in enumerate(buoys):
        K.cyl(f"buoy post {k}", tuple(W(rt, fh, r, f, 0.3)), 0.025, 0.6, steel("rail steel", tint="#C9B23A"), v=8)
        if FX.have("lifebuoy"): s.model("lifebuoy", at=tuple(W(rt, fh, r, f - 0.04, 0.3)), yaw=math.degrees(yc), name=f"lifebuoy {k}")


def splash(s, p, t, n=26, seed=0, col="#EAF6FA", name="splash", speed=1.3, up=1.3):
    m = _mat(f"{name} drop", col, rough=0.15)
    return s.debris(Vector(p), n, t, m, speed=speed, size=(0.012, 0.03), seed=seed, spread=0.9, up=up, ground_z=p[2] - 0.05, life=0.5)


def stream(s, top, H, keys, name="water stream", r=0.012, col="#9FD6EA"):
    """a thin stream of water that grows DOWN from `top` to length H: keys [(t, share of H)]"""
    o = K.cyl(name, (top.x, top.y, top.z - H / 2), r, H, _mat(f"{name} water", col, rough=0.08, emit=0.4), v=12)
    for t_, k in keys:
        f = D._F(s.T(t_)); k = max(k, 0.005)
        o.scale = (1, 1, k); o.location.z = top.z - k * H / 2
        o.keyframe_insert("scale", frame=f); o.keyframe_insert("location", frame=f)
    return o


# ============================================================ 1: one in the bucket, hundreds in the channel
def shot1():
    """FEELING: comic dread. TECHNIQUE: MEDIUM (0.3), a slow push toward the intake bars. Blocking: Data on a concrete
    quay at frame left; the intake channel runs past his right into a barred concrete mouth, reactor domes over it.
    Performance: he hauls a bucket up with one jellyfish in it, proud, then sees the pink carpet streaming past."""
    s = D.Shot(globals(), "intake_quay_bucket")
    s.sky("dusk", sun_az=-60, strength=0.9)
    s.hero(u=0.24, height=0.3, face_v=0.42, cam_h=0.75, yaw=32)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    C0, C1, HW, WZ = 0.62, 2.7, 4.6, -0.28
    cm = conc()
    slab("quay", rt, fh, yc, -30, C0, -8, 30, -1.4, 0.0, cm)
    slab("far bank", rt, fh, yc, C1, 30, -8, 30, -1.4, 0.0, cm)
    slab("channel bed", rt, fh, yc, C0, C1, -8, HW, -1.4, -1.2, cm)
    for nm, r in (("quay kerb", C0 - 0.06), ("far kerb", C1 + 0.06)):
        slab(nm, rt, fh, yc, r - 0.06, r + 0.06, -8, HW, 0.0, 0.07, _mat("kerb yellow", "#D9B43A", rough=0.7))
    wm = wallm()
    slab("intake headwall", rt, fh, yc, C0 - 0.4, C1 + 0.4, HW, HW + 0.7, -1.4, 1.5, wm)
    slab("intake mouth", rt, fh, yc, C0 + 0.15, C1 - 0.15, HW - 0.02, HW + 0.02, -1.2, 0.5, _mat("intake dark", "#050607", rough=0.95))
    bars = []
    for k in range(11):
        c = W(rt, fh, C0 + 0.2 + k * (C1 - C0 - 0.4) / 10, HW - 0.08, -0.35)
        bars.append(K.cyl(f"intake bar {k}", tuple(c), 0.03, 1.8, steel("intake bar steel", tint="#4C545A"), v=10))
    plant(rt, fh, yc, HW + 1.6, (-1.6, 2.3, 6.2), R=1.9, H=4.6)
    sea(yc, (C0, C1, -8, HW), WZ, drift=(0.0, 0.5), name="channel water")
    PFR = HW + 1.6; TD = (0.5, 0.58, 0.66, 0.74)
    won = _mat("hall window lit", "#FFD98A", rough=0.4, emit=9.0); wof = _mat("hall window dark", "#11151A", rough=0.3)
    for k in range(16):
        r0 = -3.2 + k * 0.72; td = TD[k // 4]
        g = slab(f"turbine hall window {k}", rt, fh, yc, r0, r0 + 0.5, PFR - 0.03, PFR, 1.75, 2.25, won)
        d = slab(f"turbine hall window {k} dark", rt, fh, yc, r0, r0 + 0.5, PFR - 0.035, PFR - 0.005, 1.75, 2.25, wof)
        s.appear(d, 0.0, show=False); s.appear(d, td); s.appear(g, td, show=False)
    for k, r in enumerate((-1.6, 2.3, 6.2)):
        c = W(rt, fh, r, PFR + 1.9 + 1.6, 4.6 + 0.95)
        FX.steam(base=tuple(c), w=1.1, h=3.2, keys=[(s.T(0.0), 1.0), (s.T(TD[k]), 1.0), (s.T(TD[k] + 0.1), 0.0), (s.T(1.0), 0.0)], lean=(0.25, 0.0), dens=5.0, seed=k, name=f"reactor steam {k}")
        b = K.sph(f"reactor dome beacon {k}", tuple(c + Vector((0, 0, 0.08))), 0.16, _mat("beacon red", "#FF2A1A", rough=0.3, emit=30.0), seg=12, ring=8)
        s.appear(b, 0.0, show=False); s.appear(b, TD[k] + 0.04)
    s.glow(tuple(W(rt, fh, 1.6, HW - 0.6, 1.9)), power=260.0, col=(1.0, 0.2, 0.12), keys=[(0.0, 0.0), (TD[0], 0.0), (TD[0] + 0.04, 0.4), (TD[3], 1.0), (1.0, 1.0)], r=0.6, name="intake alarm wash")
    dress(s, rt, fh, yc, rail=[(C1 + 0.2, -3.0, HW)], pipes=[(-1.9, -2.0, HW + 2.4)], lamps=[(-0.9, 3.4), (C1 + 0.9, 1.2)], barriers=[(-0.6, 2.2, 0), (-0.6, 3.7, 0)], buoys=[(0.2, 2.9)])
    jl = carpet(s, rt, fh, 34, C0 + 0.2, C1 - 0.2, -4.5, HW - 0.5, WZ, 3)
    V = 3.0
    for o, r, f, hh in jl:
        z = o.location.z; f1 = f + V
        s.move(o, [(0.0, W(rt, fh, r, f, z), None), (1.0, W(rt, fh, r, min(f1, HW + 0.2), z), None)], by="water", ease=False)
        if f1 > HW - 0.25: s.appear(o, max(0.02, (HW - 0.25 - f) / V), show=False)
    low = (0.3, 0.45, -0.14); high = (0.36, 0.5, -0.02)
    bk, bm = held(s, "bucket", [(0.0, low), (0.16, low), (0.34, high), (0.62, high), (0.8, (0.3, 0.45, -0.04)), (1.0, (0.3, 0.45, -0.04))], height=0.32, name="jellyfish bucket", at=(0, 0, -0.3 * D.U))
    jb = jelly(s, (0, 0, -0.09), 900, h=0.95, squash=0.3); jb.parent = bk; jb.location = (0, 0, -0.09)
    s.real("seagull", at=tuple(W(rt, fh, C1 + 0.25, 2.2, 0.0)), yaw=math.degrees(yc) + 120, name="seagull")
    caused(s, bk, bm, jb, *[j[0] for j in jl])
    look = W(rt, fh, 1.6, 2.6, WZ)
    s.act([(0.05, "look", W(rt, fh, 0.4, 0.3, 0.4), 0.6), (0.36, "face", "pleased", 1.0), (0.4, "look", "lens", 0.8), (0.62, "look", look, 0.6), (0.66, "face", "surprised", 1.0), (0.86, "face", "worried", 1.0)])
    nm = ["quay", "far bank", "channel", "kerb", "intake", "reactor dome", "reactor steam", "turbine hall", "plant stack", "jellyfish", "seagull", "quay lamp", "quay barrier", "rail", "pipe", "lifebuoy", "buoy post", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at dusk on a concrete quay under grey reactor domes Data hauls up a bucket with one pink jellyfish in it and holds it up, pleased; in the channel beside him a thick carpet of pink jellyfish drifts past and is pulled through the steel bars of the plant's water intake, and behind it the plant's lit windows go dark row by row, its steam stops and red beacons come on",
              [bk] + [j[0] for j in jl[:6]], 0.05, 0.95, moves=[bk])
    s.push(0.0, 1.0, to=Vector((look.x, look.y, 0.2)), k=0.025)
    return s.done()


# ============================================================ 2: the plant drinks the sea
def shot2():
    """FEELING: scale. TECHNIQUE: WIDE (0.16), a slow crane up to show the channel running to six domes. Blocking: Data
    small at frame left on the quay at a sluice wheel; the gate at his right, the sea in the right foreground with a
    fishing boat, the channel running away to the plant. Performance: he cranks the wheel, the steel gate rises and the
    sea races up the channel in white water."""
    s = D.Shot(globals(), "coast_plant_sluice_wheel")
    s.sky("day", sun_az=-50, strength=1.0)
    s.hero(u=0.2, height=0.16, face_v=0.26, cam_h=1.4, yaw=30)
    rt, fh, yc = basis(s)
    C0, C1, G, PF, WZ = 0.7, 2.7, 0.9, 10.0, -0.3
    cm = conc()
    slab("quay", rt, fh, yc, -40, C0, -10, 40, -1.6, 0.0, cm)
    slab("far bank", rt, fh, yc, C1, 40, G, 40, -1.6, 0.0, cm)
    slab("channel bed", rt, fh, yc, C0, C1, G, PF, -1.6, -1.3, cm)
    for nm, r in (("quay kerb", C0 - 0.06), ("far kerb", C1 + 0.06)):
        slab(nm, rt, fh, yc, r - 0.06, r + 0.06, G, PF, 0.0, 0.07, _mat("kerb yellow", "#D9B43A", rough=0.7))
    slab("intake headwall", rt, fh, yc, C0 - 0.4, C1 + 0.4, PF, PF + 0.6, -1.6, 1.2, wallm())
    slab("intake mouth", rt, fh, yc, C0 + 0.1, C1 - 0.1, PF - 0.02, PF + 0.02, -1.3, 0.4, _mat("intake dark", "#050607", rough=0.95))
    plant(rt, fh, yc, PF + 1.0, (-3.6, -1.6, 0.4, 2.4, 4.4, 6.4), R=0.95, H=3.0)
    dress(s, rt, fh, yc, rail=[(C1 + 0.2, G + 0.4, PF)], pipes=[(-1.6, -1.0, PF + 0.9)], lamps=[(-0.7, 3.0), (C1 + 0.8, 4.2), (-0.7, 7.2)], barriers=[(-0.5, 1.9, 0), (-0.5, 4.4, 0), (C1 + 1.5, 2.2, 90), (C1 + 1.5, 6.0, 90)], buoys=[(0.3, 2.4)])
    sea(yc, (C0, 60, -12, G), WZ, wave=0.45, drift=(0.1, 0.3), name="open sea")
    ch = sea(yc, (C0, C1, G, PF), 0.0, wave=0.6, drift=(0.0, 1.4), name="channel water")["water"]
    t0 = 0.28
    for t_, z in ((0.0, -1.1), (t0, -1.1), (0.6, WZ), (1.0, WZ)):
        ch.location.z = z; ch.keyframe_insert("location", index=2, frame=D._F(s.T(t_)))
    for k, r in enumerate((C0 - 0.14, C1 + 0.14)):
        slab(f"gate post {k}", rt, fh, yc, r - 0.14, r + 0.14, G - 0.16, G + 0.16, -1.6, 0.4, wallm("gate concrete"))
        K.cyl(f"gate screw {k}", tuple(W(rt, fh, r, G, 0.62)), 0.03, 0.44, steel("gate screw steel", tint="#9AA2A8"), v=10)
    gate = slab("sluice gate", rt, fh, yc, C0, C1, G - 0.05, G + 0.05, -1.3, 0.12, _mat("gate blue paint", "#2F78A8", rough=0.5))
    g0 = Vector(gate.location)
    s.move(gate, [(0.0, g0, None), (t0 - 0.06, g0, None), (t0 + 0.16, g0 - Vector((0, 0, 1.3)), None), (1.0, g0 - Vector((0, 0, 1.3)), None)], by="machine")
    fo = FX.ph_mat("snow_02", scale=0.4, name="surge foam white", bump=2.5) if FX.have("snow_02") else _mat("surge foam white", "#F2F7F8", rough=0.6)
    rnd = random.Random(4); bore = []
    for k in range(26):
        r = rnd.uniform(C0 + 0.15, C1 - 0.15); lag = rnd.uniform(0.0, 0.9)
        o = K.sph(f"surge foam {k}", tuple(W(rt, fh, r, G + 0.2, -1.0)), rnd.uniform(0.13, 0.26), fo, scale=(1.2, 1.5, 0.55), seg=14, ring=8)
        ta = t0 + 0.02; tb_ = t0 + 0.34
        s.move(o, [(0.0, W(rt, fh, r, G + 0.2 - lag, -1.2), None), (ta, W(rt, fh, r, G + 0.2 - lag, -1.2), None), (ta + 0.05, W(rt, fh, r, G + 0.9 - lag, -0.55), None),
                   (tb_, W(rt, fh, r, PF - 0.4 - lag, -0.3), None), (tb_ + 0.06, W(rt, fh, r, PF - 0.2, -0.8), None), (1.0, W(rt, fh, r, PF - 0.2, -0.8), None)], by="water", ease=False)
        bore.append(o)
    s.act([(0.0, "step", (0.06, -0.14), 0.9)])
    grip = (0.3, 0.42, 0.0)
    hp = s.hand_point("R", grip, 0.2)
    wh = s.real("valve_wheel", at=(hp.x, hp.y, 0.0), yaw=0, height=(hp.z - 0.012) / D.U, name="sluice wheel")
    p = Vector(wh.location)
    s.move(wh, [(0.0, p, (0, 0, 0)), (0.06, p, (0, 0, 0)), (t0 + 0.14, p, (0, 0, 540)), (1.0, p, (0, 0, 540))], by="hand")
    e = _E("wheel grip")
    ks = [(0.0, grip), (0.06, grip)]
    for k in range(1, 13):
        a = k * math.pi / 2; t_ = 0.06 + k * (t0 + 0.08) / 12
        ks.append((t_, (grip[0] + 0.05 * math.sin(a), grip[1] + 0.05 * (1 - math.cos(a)), grip[2])))
    ks += [(t0 + 0.2, grip), (1.0, grip)]
    s.handle(e, rel(ks, n=60), side="R", back=None, both=False, under=0.0, lead=0.9)
    for k in range(9):
        f = G + 0.3 + k * 1.15
        splash(s, tuple(W(rt, fh, (C0 + C1) / 2, f, -0.6)), t0 + 0.04 + 0.035 * k, n=40, seed=k, name="surge foam", speed=2.0, up=1.6)
        splash(s, tuple(W(rt, fh, (C0 + C1) / 2 + 0.3, f + 0.4, -0.5)), t0 + 0.06 + 0.035 * k, n=30, seed=20 + k, name="surge foam", speed=1.6, up=1.2)
    s.real("fishing_boat", at=tuple(W(rt, fh, 5.2, -1.6, WZ - 0.25)), yaw=math.degrees(yc) + 60, height=4.0, name="fishing boat")
    s.shake(t0 + 0.02, amp=0.02, dur=0.5)
    caused(s, gate, wh, e, ch, *bore)
    far = W(rt, fh, 1.5, PF, 0.5)
    s.act([(0.04, "look", p + Vector((0, 0, 0.5)), 0.6), (0.05, "face", "determined"), (t0 + 0.1, "look", W(rt, fh, 1.5, 3.0, 0.0), 0.5), (t0 + 0.14, "face", "surprised", 1.0), (0.7, "look", far, 0.6), (0.88, "face", "pleased", 1.0)])
    nm = ["quay", "far bank", "channel", "kerb", "intake", "reactor dome", "turbine hall", "plant stack", "gate", "sluice", "surge foam", "open sea", "fishing boat", "wheel", "quay lamp", "quay barrier", "rail", "pipe", "lifebuoy", "buoy post", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a bright day at the edge of the sea Data cranks a steel sluice wheel on a concrete quay; a steel gate lifts and white water races from the sea up a long concrete channel to a nuclear plant with six grey reactor domes in a row, a fishing boat riding offshore",
              [wh, gate], 0.05, 0.9, moves=[wh, gate])
    s.crane(0.0, 1.0, 0.15, to=Vector((far.x, far.y, 1.0)), k=0.0)
    return s.done()


# ============================================================ 3: warm water grows jellyfish
def shot3():
    """FEELING: unease that turns to alarm. TECHNIQUE: MEDIUM (0.3), a slow orbit as the water fills. Blocking: Data at
    the end of a wooden pier at frame left, green sea all round, a fishing boat and the plant's domes far off.
    Performance: he tips a steaming kettle into the sea beside ONE jellyfish; it becomes five, then a pink swarm that
    fills the water to the horizon."""
    s = D.Shot(globals(), "warm_sea_kettle_pier")
    s.sky("day", sun_az=-20, strength=0.95)
    s.hero(u=0.26, height=0.3, face_v=0.56, cam_h=0.68, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    WZ = -0.42
    dk = FX.ph_mat(first("wood_floor_deck", "weathered_planks"), scale=0.8, name="pier deck", bump=1.4)
    slab("pier deck", rt, fh, yc, -14, 0.5, -0.62, 0.62, -0.07, 0.0, dk)
    pm = FX.ph_mat("weathered_planks", scale=0.6, name="pier post wood", bump=1.2, tint="#5A4A3C") if FX.have("weathered_planks") else _mat("pier post wood", "#5A4A3C", rough=0.9)
    for k in range(12):
        for f_ in (-0.55, 0.55):
            c = W(rt, fh, 0.42 - k * 1.25, f_, -0.55)
            K.cyl(f"pier post {k} {f_}", tuple(c), 0.06, 1.3, pm, v=12)
    sea(yc, (-60, 60, -14, 70), WZ, wave=0.3, drift=(0.08, 0.15), name="warm sea")
    slab("far shore", rt, fh, yc, -60, 60, 40, 70, -1.0, WZ + 0.12, conc("shore concrete", scale=3.0))
    plant(rt, fh, yc, 42, (-3, 4, 11, 18, 25, 32), R=3.2, H=7.5)
    s.real("fishing_boat", at=tuple(W(rt, fh, 4.6, 9.0, WZ - 0.25)), yaw=math.degrees(yc) + 100, height=4.0, name="fishing boat")
    s.real("fishing_boat", at=tuple(W(rt, fh, -3.5, 16.0, WZ - 0.25)), yaw=math.degrees(yc) + 250, height=4.0, name="fishing boat far")
    for k, (r, f) in enumerate(((2.2, 4.6), (6.5, 14.0), (-1.5, 7.5))):
        if FX.have("ocean_buoy"): s.model("ocean_buoy", at=tuple(W(rt, fh, r, f, WZ - 0.05)), yaw=40 * k, name=f"ocean buoy {k}")
    t0 = 0.14; hold = (0.3, 0.45, 0.05); tip = (0.38, 0.55, 0.08)
    hp = s.hand_point("R", tip, t0 + 0.05)
    ke, km = held(s, "kettle", [(0.0, hold), (t0 - 0.08, hold), (t0, tip), (0.5, tip), (0.62, hold), (1.0, hold)], height=0.26, name="steaming kettle", at=(0, 0, -0.26 * D.U))
    km.rotation_mode = 'XYZ'
    for t_, a in ((0.0, 0.0), (t0 - 0.06, 0.0), (t0 + 0.02, 55.0), (0.5, 55.0), (0.6, 0.0), (1.0, 0.0)):
        km.rotation_euler.x = RAD(a); km.keyframe_insert("rotation_euler", index=0, frame=D._F(s.T(t_)))
    top = Vector((hp.x, hp.y, hp.z - 0.14)) + rt * 0.1
    st = stream(s, top, top.z - WZ, [(0.0, 0.0), (t0, 0.0), (t0 + 0.07, 1.0), (0.5, 1.0), (0.54, 0.0), (1.0, 0.0)], name="kettle water stream")
    hit = Vector((top.x, top.y, WZ))
    FX.steam(base=(hit.x, hit.y, WZ), w=0.3, h=0.9, dens=4.0, seed=3.0, name="kettle steam", keys=[(0.0, 0.0), (s.T(t0 + 0.04), 0.0), (s.T(t0 + 0.14), 1.0), (s.T(0.5), 0.9), (s.T(0.66), 0.0), (s.T(1.0), 0.0)])
    for k in range(4): splash(s, tuple(hit), t0 + 0.08 + 0.09 * k, n=14, seed=k, name="kettle splash", speed=0.7, up=0.8)
    rnd = random.Random(5); js = []
    def grow(k, r, f, ta, hh=None):
        hh = hh or rnd.uniform(1.5, 2.3)
        o = jelly(s, W(rt, fh, r, f, WZ - hh * D.U * 0.86), k, h=hh, yaw=rnd.uniform(0, 360))
        if ta > 0: _keyscale(s, o, [(0.0, (0.02, 0.02, 0.02)), (ta, (0.02, 0.02, 0.02)), (ta + 0.08, (1, 1, 1)), (1.0, (1, 1, 1))])
        p0 = Vector(o.location); p1 = p0 + fh * 0.7 + rt * 0.3
        s.move(o, [(0.0, p0, None), (max(ta, 0.3), p0, None), (1.0, p1, None)], by="water")
        js.append(o); return o
    hr, hf = hit.dot(rt), hit.dot(fh)
    j0 = grow(0, hr + 0.3, hf + 0.15, 0.0, hh=1.9)
    for k in range(5):
        a = k * 1.26 + 0.5
        grow(1 + k, hr + 0.3 + 0.55 * math.cos(a) + 0.2, hf + 0.5 + 0.55 * math.sin(a), 0.3 + 0.025 * k)
    for k in range(84):
        r = rnd.uniform(0.75, 8.5) if k % 3 else rnd.uniform(-6.0, 0.4); f = rnd.uniform(-2.2, 14.0) if k % 3 else rnd.uniform(0.9, 14.0)
        if abs(r - 4.6) < 1.3 and abs(f - 9.0) < 2.4: continue
        d = math.hypot(r - hr, f - hf)
        grow(10 + k, r, f, min(0.84, 0.44 + 0.035 * d + rnd.uniform(0, 0.05)))
    caused(s, ke, km, st, *js)
    s.act([(0.04, "look", hit, 0.6), (0.05, "face", "pleased"), (0.36, "face", "surprised", 1.0), (0.56, "look", W(rt, fh, 3.0, 5.0, WZ), 0.6), (0.6, "face", "alarmed", 1.0), (0.9, "look", "lens", 1.0), (0.92, "face", "worried")])
    nm = ["pier", "warm sea", "far shore", "reactor dome", "turbine hall", "plant stack", "fishing boat", "ocean buoy", "jellyfish", "kettle", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at the end of a wooden pier on a calm green sea, a nuclear plant's domes on the horizon, Data pours a steaming kettle into the water beside one pink jellyfish; the one jellyfish becomes six, then a pink swarm of jellyfish fills the sea around the pier and a fishing boat, out to the plant",
              [ke, j0], 0.05, 0.95, moves=[ke])
    s.orbit(0.0, 1.0, 7)
    return s.done()


# ============================================================ 4: the drum packs solid
def shot4():
    """FEELING: dread. TECHNIQUE: MEDIUM-WIDE (0.2), a slow push on the drum. Blocking: a dark wet hall; a steel
    filter drum as tall as a house turns in a pit of green water at frame right; Data on the walkway at frame left with
    a push broom. Performance: he sweeps fallen jellyfish off the walkway into the pit while the drum, turning, plasters
    pink with jellyfish, slows and stops."""
    s = D.Shot(globals(), "filter_drum_hall")
    s.sky("blue_hour", sun_az=-140, strength=0.25)
    s.hero(u=0.2, height=0.2, face_v=0.36, cam_h=0.95, yaw=30)
    rt, fh, yc = basis(s)
    PIT, BACK, WZ, R = 0.95, 5.2, -0.3, 1.35
    cm = conc("hall floor concrete"); wm = wallm("hall wall concrete", tint="#8E9690")
    slab("walkway", rt, fh, yc, -9, 9, -9, PIT, -1.6, 0.0, cm)
    slab("pit bed", rt, fh, yc, -9, 9, PIT, BACK, -1.6, -1.4, cm)
    slab("hall back wall", rt, fh, yc, -9, 9, BACK, BACK + 0.3, -1.6, 5.0, wm)
    slab("hall left wall", rt, fh, yc, -4.3, -4.0, -9, BACK, 0.0, 5.0, wm)
    slab("hall right wall", rt, fh, yc, 5.2, 5.5, -9, BACK, -1.6, 5.0, wm)
    slab("hall roof", rt, fh, yc, -9, 9, -9, BACK + 0.3, 4.6, 4.8, wm)
    slab("pit kerb", rt, fh, yc, -4, 5.2, PIT - 0.1, PIT, 0.0, 0.08, _mat("kerb yellow", "#D9B43A", rough=0.7))
    sea(yc, (-4, 5.2, PIT, BACK), WZ, col="#1F4A40", wave=0.25, drift=(0.0, 0.3), name="pit water")
    C = W(rt, fh, 1.75, PIT + 0.25 + R, 1.0)
    sm = steel("drum mesh steel", tint="#7C878C", scale=0.5); bandm = steel("drum band steel", tint="#3E464C")
    drum = K.cyl("filter drum", tuple(C), R, 3.3, sm, rot=(0, RAD(90), yc), v=72, bev=0.0)
    for k in range(6):
        K.cyl(f"filter drum band {k}", tuple(C + rt * (-1.65 + k * 0.66)), R + 0.03, 0.07, bandm, rot=(0, RAD(90), yc), v=72, bev=0.0)
    for k, r_ in enumerate((-1.95, 1.95)):
        c = W(rt, fh, 1.75 + r_, PIT + 0.25 + R, 0.2)
        K.box(f"drum bearing {k}", tuple(c), (0.4, 0.7, 2.6), wallm("bearing concrete"), bev=0.0).rotation_euler.z = yc
    TURN = [(0.0, 0.0), (0.2, -75.0), (0.4, -128.0), (0.55, -150.0), (0.64, -156.0), (1.0, -156.0)]
    def ang(t):
        for (ta, aa), (tb_, ab) in zip(TURN, TURN[1:]):
            if ta <= t <= tb_: return aa + (ab - aa) * (t - ta) / (tb_ - ta)
        return TURN[-1][1]
    def on_drum(x, a_deg, rr):
        a = RAD(a_deg)
        return C + rt * x + fh * (rr * math.cos(a)) + Vector((0, 0, rr * math.sin(a)))
    ribs = []
    for k in range(18):
        o = K.box(f"filter drum rib {k}", tuple(C), (3.3, 0.05, 0.05), bandm, bev=0.0); ribs.append((o, k * 20.0))
    TS = [k / 25 for k in range(26)]
    for o, a0 in ribs:
        s.move(o, [(t, on_drum(0.0, a0 + ang(t), R + 0.02), (a0 + ang(t), 0, math.degrees(yc))) for t in TS], by="machine", ease=False)
    rnd = random.Random(9); js = []
    for k in range(200):
        a0 = rnd.uniform(0, 360); x = rnd.uniform(-1.55, 1.55); hh = rnd.uniform(2.4, 3.2); sq = 0.5
        o = jelly(s, tuple(C), k, h=hh, yaw=0.0, squash=sq)
        rr = R - hh * D.U * sq * 0.84
        s.move(o, [(t, on_drum(x, a0 + ang(t), rr), (a0 + ang(t) - 90.0, 0, math.degrees(yc))) for t in TS], by="machine", ease=False)
        ta = 0.03 + 0.52 * k / 200
        _keyscale(s, o, [(0.0, (0.02, 0.02, 0.02)), (ta, (0.02, 0.02, 0.02)), (ta + 0.07, (1, 1, sq)), (1.0, (1, 1, sq))])
        js.append(o)
    rot = drum
    of_ = W(rt, fh, -0.9, BACK - 0.35, 2.3)
    K.cyl("outfall pipe", tuple(of_ + fh * 0.2), 0.26, 0.5, steel("outfall pipe steel", tint="#5A646A"), rot=(RAD(90), 0, yc), v=28, bev=0.0)
    K.cyl("outfall pipe flange", tuple(of_ - fh * 0.04), 0.31, 0.05, steel("pipe flange steel", tint="#4A5258"), rot=(RAD(90), 0, yc), v=28, bev=0.0)
    ow = stream(s, of_ - fh * 0.12 - Vector((0, 0, 0.1)), 2.5, [(0.0, 1.0), (0.4, 1.0), (0.55, 0.6), (0.66, 0.0), (1.0, 0.0)], name="outfall water", r=0.2, col="#CFEFF2")
    for k in range(5): splash(s, tuple(W(rt, fh, -0.9, BACK - 0.5, WZ)), 0.02 + 0.1 * k, n=30, seed=40 + k, name="outfall foam", speed=1.2, up=1.0)
    for k, z in enumerate((2.9, 3.2, 3.5)):
        c = W(rt, fh, 0.6, BACK - 0.12, z)
        K.cyl(f"hall pipe {k}", tuple(c), 0.07, 9.4, steel("hall pipe steel", tint=("#7F9AA6", "#B6382C", "#C9B23A")[k]), rot=(0, RAD(90), yc), v=16, bev=0.0)
        for q in range(8):
            K.cyl(f"hall pipe {k} flange {q}", tuple(c + rt * (-3.8 + q * 1.2)), 0.095, 0.05, steel("pipe flange steel", tint="#4A5258"), rot=(0, RAD(90), yc), v=16, bev=0.0)
    for k in range(5):
        slab(f"hall pilaster {k}", rt, fh, yc, -3.6 + k * 2.1, -3.3 + k * 2.1, BACK - 0.14, BACK, -1.4, 4.6, wallm("hall wall concrete", tint="#8E9690"))
    dress(s, rt, fh, yc, rail=[(-3.2, -2.5, PIT - 0.15)], lamps=(), barriers=(), buoys=[(-0.9, PIT - 0.3)])
    s.glow(tuple(W(rt, fh, 0.6, -0.6, 3.6)), power=900.0, col=(1.0, 0.95, 0.85), r=0.8, name="hall lamp near")
    s.glow(tuple(W(rt, fh, 2.6, 0.4, 3.9)), power=1200.0, col=(0.85, 0.95, 1.0), r=0.8, name="hall lamp drum")
    s.glow(tuple(W(rt, fh, -1.5, 3.5, 3.5)), power=500.0, col=(0.8, 0.95, 0.9), r=0.8, name="hall lamp back")
    s.glow(tuple(C + Vector((0, 0, 2.2)) - fh * 2.2), power=300.0, col=(1.0, 0.3, 0.2), keys=[(0.0, 0.0), (0.62, 0.0), (0.68, 1.0), (0.76, 0.2), (0.84, 1.0), (0.92, 0.2), (1.0, 1.0)], r=0.3, name="jam alarm lamp")
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    a_ = (0.32, 0.4, 0.0); b_ = (0.42, 0.62, 0.0)
    hp = s.hand_point("R", a_, 0.2)
    be, bm = held(s, "push_broom", [(0.0, a_), (0.14, a_), (0.26, b_), (0.36, a_), (0.48, b_), (0.58, a_), (1.0, a_)], height=1.35, name="push broom", at=(0, 0, -hp.z + 0.004))
    fl = []
    for k, (dr, df, ta, tb_) in enumerate(((0.34, 0.25, 0.16, 0.3), (0.42, 0.1, 0.38, 0.52))):
        p0 = Vector((hp.x, hp.y, 0.0)) + rt * dr + fh * df
        o = jelly(s, p0, 800 + k, h=2.6, yaw=40 * k, squash=0.45)
        p1 = W(rt, fh, p0.dot(rt) + 0.25, PIT + 0.25, 0.0); p2 = Vector((p1.x, p1.y, WZ - 0.3))
        s.move(o, [(0.0, p0, None), (ta, p0, None), (tb_, p1 - fh * 0.3, None), (tb_ + 0.05, p1, None), (tb_ + 0.12, p2, None), (1.0, p2, None)], by="hand")
        splash(s, (p1.x, p1.y, WZ), tb_ + 0.1, n=14, seed=k, name="pit splash", speed=0.8, up=0.9)
        fl.append(o)
    caused(s, be, bm, ow, *js, *fl, *[o for o, _ in ribs])
    s.act([(0.05, "look", Vector((hp.x, hp.y, 0.0)) + rt * 0.4, 0.6), (0.06, "face", "determined"), (0.56, "look", C, 0.6), (0.62, "face", "surprised", 1.0), (0.7, "face", "alarmed", 1.0), (0.92, "look", "lens", 1.0)])
    nm = ["walkway", "pit", "hall", "filter drum", "drum", "outfall", "jellyfish", "push broom", "rail", "lifebuoy", "buoy post", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a dark wet concrete hall a steel filter drum as tall as a house turns in a pit of green water; pink jellyfish plaster onto it until it is covered, and it slows and stops under a red alarm lamp as the thick stream of water pouring from a pipe on the back wall thins and dies, while Data sweeps fallen jellyfish off the walkway into the pit with a push broom",
              [js[0], be], 0.05, 0.95, moves=[be, js[0]])
    s.push(0.0, 1.0, to=Vector((C.x, C.y, 0.9)), k=0.04)
    return s.done()


# ============================================================ 5: three of six go dark
def shot5():
    """FEELING: dread. TECHNIQUE: CLOSE (0.42), a slow push to the lamps. Blocking: a night control room; Data at frame
    RIGHT, six round green reactor lamps in a row on the wall over his left shoulder, and beside his left hand a glass
    cooling pipe packed with jellyfish. Performance: he pumps a plunger on the pipe's side mouth; three of the six
    lamps go dark one after another and the room turns red."""
    s = D.Shot(globals(), "control_room_plunger")
    s.sky("blue_hour", sun_az=-140, strength=0.2)
    s.hero(u=0.76, height=0.42, face_v=0.56, yaw=-32)
    rt, fh, yc = basis(s)
    s.act([(0.02, "step", (-0.06, -0.14), 0.9)])
    BACK = 1.15
    fm = FX.ph_mat(first("rubberized_track", "laminate_floor_02"), scale=1.2, name="control room floor", tint="#4A5058")
    slab("control room floor", rt, fh, yc, -6, 6, -6, BACK, -0.1, 0.0, fm)
    wm = FX.ph_mat(first("painted_plaster_wall", "plastered_wall"), scale=1.5, name="control room wall", tint="#8FA39A", paint=True)
    slab("control room wall", rt, fh, yc, -6, 6, BACK, BACK + 0.2, 0.0, 3.0, wm)
    slab("control room roof", rt, fh, yc, -6, 6, -6, BACK + 0.2, 2.6, 2.7, wm)
    pan = steel("console steel", tint="#5C666C")
    slab("lamp panel", rt, fh, yc, -1.05, 0.2, BACK - 0.06, BACK, 1.2, 1.66, pan)
    slab("console desk", rt, fh, yc, -1.6, -0.62, BACK - 0.5, BACK, 0.0, 0.42, pan, bev=0.01)
    rnd = random.Random(2)
    for k in range(18):
        c = W(rt, fh, -1.5 + (k % 6) * 0.15, BACK - 0.4 + (k // 6) * 0.13, 0.43)
        K.cyl(f"console button {k}", tuple(c), 0.022, 0.02, _mat(f"button {k % 4}", ("#E7B93A", "#D9482E", "#E8E8E2", "#3A9AD8")[k % 4], rough=0.4, emit=0.6), v=12)
    for k, z in enumerate((1.72, 1.86)):
        c = W(rt, fh, 0.0, BACK - 0.1, z)
        K.cyl(f"wall pipe {k}", tuple(c), 0.045, 9.0, steel("wall pipe steel", tint="#7F9AA6"), rot=(0, RAD(90), yc), v=16, bev=0.0)
        for q in range(9):
            K.cyl(f"wall pipe {k} flange {q}", tuple(c + rt * (-3.2 + q * 0.8)), 0.06, 0.04, steel("pipe flange steel", tint="#4A5258"), rot=(0, RAD(90), yc), v=16, bev=0.0)
    on = _mat("reactor lamp on", "#3CFF7A", rough=0.3, emit=7.0); off = _mat("reactor lamp tripped", "#FF2A1A", rough=0.3, emit=7.0)
    lamps = []; tk = (0.42, 0.56, 0.7)
    for k in range(6):
        c = W(rt, fh, -0.86 + k * 0.17, BACK - 0.075, 1.43)
        K.cyl(f"reactor lamp {k} bezel", tuple(c + fh * 0.01), 0.08, 0.03, steel("lamp bezel steel", tint="#2E3438"), rot=(RAD(90), 0, yc), v=40)
        g = K.cyl(f"reactor lamp {k}", tuple(c), 0.064, 0.03, on, rot=(RAD(90), 0, yc), v=40)
        lamps.append(g)
        if k >= 3:
            d = K.cyl(f"reactor lamp {k} dark", tuple(c - fh * 0.004), 0.064, 0.03, off, rot=(RAD(90), 0, yc), v=40)
            s.appear(d, 0.0, show=False); s.appear(d, tk[k - 3]); s.appear(g, tk[k - 3], show=False)
            s.flash(tuple(c - fh * 0.2), tk[k - 3], power=60.0, col=(1.0, 0.3, 0.2), dur=0.2, r=0.1, name=f"lamp trip {k}")
    s.glow(tuple(W(rt, fh, -0.6, BACK - 0.5, 1.25)), power=22.0, col=(0.3, 1.0, 0.5), keys=[(0.0, 1.0), (tk[0], 1.0), (tk[0] + 0.02, 0.84), (tk[1], 0.84), (tk[1] + 0.02, 0.67), (tk[2], 0.67), (tk[2] + 0.02, 0.5), (1.0, 0.5)], r=0.5, name="lamp wash")
    s.glow(tuple(W(rt, fh, -0.2, -0.5, 2.2)), power=200.0, col=(1.0, 0.96, 0.9), keys=[(0.0, 1.0), (tk[2], 1.0), (tk[2] + 0.05, 0.5), (1.0, 0.5)], r=0.9, name="room lamp")
    s.glow(tuple(W(rt, fh, -0.7, 0.2, 2.2)), power=200.0, col=(1.0, 0.15, 0.1), keys=[(0.0, 0.0), (tk[0], 0.0), (tk[0] + 0.03, 0.3), (tk[1] + 0.03, 0.6), (tk[2] + 0.03, 1.0), (1.0, 1.0)], r=0.5, name="alarm wash")
    s.real("pressure_gauge", at=tuple(W(rt, fh, -1.25, BACK - 0.12, 0.6)), yaw=math.degrees(yc), height=0.5, name="pressure gauge")
    grip = (0.32, 0.31, 0.0); inn = (0.32, 0.36, 0.0)
    hl = s.hand_point("L", grip, 0.2)
    PL = 0.36 * D.U; TR = 0.075
    mouth = Vector((hl.x, hl.y, hl.z)) - rt * (PL + 0.05)
    tc = mouth - rt * (0.05 + TR)
    gm = glass(); fl_ = steel("pipe flange steel", tint="#4A5258")
    K.cyl("cooling pipe glass", (tc.x, tc.y, 0.62), TR, 1.2, gm, v=40, bev=0.0)
    K.cyl("cooling pipe mouth", tuple(mouth - rt * 0.03), 0.05, 0.06, gm, rot=(0, RAD(90), yc), v=24, bev=0.0)
    K.cyl("cooling pipe mouth flange", tuple(mouth), 0.062, 0.02, fl_, rot=(0, RAD(90), yc), v=24, bev=0.0)
    for k, z in enumerate((0.03, 1.2)):
        K.cyl(f"cooling pipe flange {k}", (tc.x, tc.y, z), TR + 0.03, 0.06, fl_, v=40, bev=0.0)
    K.cyl("cooling pipe riser", (tc.x, tc.y, 1.9), TR * 0.8, 1.4, steel("wall pipe steel", tint="#7F9AA6"), v=24, bev=0.0)
    pj = []
    for k in range(6):
        o = jelly(s, (tc.x, tc.y, 0.07 + k * 0.18), 700 + k, h=0.32, yaw=rnd.uniform(0, 360))
        pj.append((o, Vector(o.location)))
    pumps = (0.14, 0.28, 0.42, 0.56, 0.7)
    ks = [(0.0, grip)]
    for tp in pumps: ks += [(tp - 0.05, grip), (tp, inn), (tp + 0.05, grip)]
    ks.append((1.0, grip))
    pe, pm = held(s, "plunger", ks, height=0.36, name="plunger", side="L", at=(0, 0, 0))
    pm.rotation_mode = 'XYZ'; pm.rotation_euler = Euler((0, RAD(90), yc)); pm.location = tuple(-rt * PL)
    for o, p0 in pj:
        keys = [(0.0, p0, None)]
        for q, tp in enumerate(pumps): keys += [(tp - 0.04, p0, None), (tp, p0 - Vector((0, 0, 0.02)), None), (tp + 0.05, p0, None)]
        keys.append((1.0, p0, None))
        s.move(o, keys, by="hand")
    caused(s, pe, pm, *[o for o, _ in pj])
    lp = W(rt, fh, -0.5, BACK, 1.43)
    s.act([(0.04, "look", mouth, 0.6), (0.05, "face", "determined"), (tk[0] + 0.03, "look", lp, 0.5), (tk[0] + 0.05, "face", "surprised", 1.0), (tk[2] + 0.04, "face", "alarmed", 1.0), (0.92, "look", "lens", 1.0)])
    nm = ["control room", "lamp panel", "console", "reactor lamp", "cooling pipe", "wall pipe", "pressure gauge", "jellyfish", "plunger", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at night in a nuclear plant's control room six round green reactor lamps glow in a row on the wall; Data pumps a plunger on the mouth of a glass cooling pipe packed with pink jellyfish, and three of the six lamps turn red one after another as the room turns alarm red",
              [pe] + lamps[3:], 0.05, 0.95, moves=[pe])
    s.push(0.0, 1.0, to=Vector((lp.x, lp.y, 1.1)), k=0.06)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
