"""Some wildfires keep burning under the snow (NASA Earth Observatory, "Overwintering Fires on the Rise": the Soda
Creek Fire in Alaska smoldered in the soil under snow from September 2015 and flamed again when the snow melted in
late May 2016; Eos: after surface flames are out they smolder belowground through peat, insulated by snow). Five
places, five events, and Data's tool touches each: his pickaxe breaks a drift and smoke and glow burst out (medium,
push); his watering can kills the summer flames while the ground cracks go on glowing (medium-wide, crane); the
probe he drives into a cut bank vents smoke and a glowing front eats the roots (close, push); the snow he brooms
over a vent shuts it while the tunnel under the white layer grows and a yeti rises at the next vent (wide, reveal);
the fan he switches on blows a smoking hole into flames that climb a spruce (medium, orbit)."""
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



def _keyrot(s, o, keys):
    o.rotation_mode = 'XYZ'
    for t, v in keys:
        o.rotation_euler = tuple(RAD(a) for a in v); o.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))


def snowm(name="snow white", scale=1.2, bump=2.0):
    return FX.ph_mat("snow_02", scale=scale, name=name, bump=bump) if FX.have("snow_02") else _mat(name, "#F1F5F8", rough=0.8)


def peatm(name="black peat", scale=1.0):
    return FX.ph_mat(first("brown_mud", "burned_ground_01"), scale=scale, name=name, bump=1.6, tint="#2A211D")


def ember(name="peat ember", fresh=0.9):
    return FX.lava_mat(name, heat=2.4, scale=9.0, glow="#FF5A0A", fresh=fresh)


def trees(s, rt, fh, yc, spots, snow=False, name="spruce", burnt=False):
    out = []
    for k, (r, f, h) in enumerate(spots):
        o = s.real("spruce", at=tuple(W(rt, fh, r, f)), yaw=37.0 * k, height=h, name=f"{name} {k}", snow=snow)
        out.append(o)
    return out


def drift(name, p, r, rnd, squash=0.45, m=None):
    """a rounded heap of real snow (never an angular block)"""
    o = K.sph(name, tuple(p), r, m or snowm(), scale=(rnd.uniform(0.9, 1.25), rnd.uniform(0.8, 1.1), squash), seg=32, ring=16)
    o.rotation_euler.z = rnd.uniform(0, 6.28)
    return o


def chunks(s, p, t, n=18, seed=0, name="snow chunk", size=(0.02, 0.06), speed=1.6, up=1.4):
    return s.debris(Vector(p), n, t, snowm("snow chunk white"), speed=speed, size=size, seed=seed, spread=1.0, up=up, ground_z=p[2] - 0.02, life=None)


def patch(name, p, r, m, rnd, n=6, squash=0.12):
    """an irregular flat patch (never a neat disc): n flattened lumps scattered round p"""
    out = []
    for k in range(n):
        a = rnd.uniform(0, 6.28); d = rnd.uniform(0.0, 0.55) * r
        o = K.sph(f"{name} {k}", (p[0] + math.cos(a) * d, p[1] + math.sin(a) * d, p[2]), r * rnd.uniform(0.4, 0.62), m, scale=(rnd.uniform(0.9, 1.4), rnd.uniform(0.7, 1.1), squash), seg=18, ring=10)
        o.rotation_euler.z = rnd.uniform(0, 6.28); out.append(o)
    return out


def run_along(s, name, a, b, rad, m, t0, t1):
    """a glowing run that GROWS from a to b (a moving front, not blobs popping in)"""
    a = Vector(a); b = Vector(b); d = b - a; L = d.length
    piv = _E(f"{name} pivot", loc=tuple(a)); piv.rotation_mode = 'QUATERNION'; piv.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    o = K.cyl(name, (0, 0, L / 2), rad, L, m, v=12, bev=0.0)
    o.parent = piv; o.location = (0, 0, L / 2)
    _keyscale(s, piv, [(0.0, (1, 1, 0.001)), (t0, (1, 1, 0.001)), (t1, (1, 1, 1)), (1.0, (1, 1, 1))])
    s.appear(o, 0.0, show=False); s.appear(o, t0)
    return piv, o


def grow(s, o, t0, t1, full=(1, 1, 1), seed=(0.001, 0.001, 0.001)):
    _keyscale(s, o, [(0.0, seed), (t0, seed), (t1, full), (1.0, full)])
    s.appear(o, 0.0, show=False); s.appear(o, t0)


# ============================================================ 1: the drift breaks and the fire is under it
def shot1():
    """FEELING: a cold shock. TECHNIQUE: MEDIUM (0.3), a slow push to the hole. Blocking: a white snowfield ringed
    with snowy spruces, thin smoke standing out of the snow far off; Data at frame left beside a drift.
    Performance: he swings a pickaxe into the drift; it breaks, smoke bursts out and the hole glows orange."""
    s = D.Shot(globals(), "snowfield_pickaxe_smoke")
    s.sky("overcast", sun_az=-50, strength=0.9)
    s.hero(u=0.16, height=0.26, face_v=0.46, cam_h=0.7, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.0, "step", (0.06, -0.14), 0.9)])
    FX.ground("snow", area=(-26, 26, -10, 40), relief=0.1, seed=3, name="snowfield")
    trees(s, rt, fh, yc, [(-2.6, 6.5, 6.5), (-0.6, 9.0, 8.0), (1.6, 7.5, 7.0), (3.6, 9.5, 8.5), (5.6, 7.0, 6.5), (-4.6, 10.0, 8.0), (2.8, 5.0, 4.5), (-1.8, 12.5, 9.0), (7.5, 11.0, 9.0), (0.6, 13.5, 9.0)], snow=True)
    rnd = random.Random(1)
    for k, (r, f) in enumerate(((-1.4, 2.8), (2.4, 2.4), (3.4, 4.2), (-0.4, 4.6))):
        drift(f"far drift {k}", W(rt, fh, r, f, 0.02), rnd.uniform(0.5, 0.8), rnd, squash=0.3)
    for k, (r, f) in enumerate(((2.6, 5.5), (-0.9, 7.2), (4.4, 6.4))):
        FX.smoke_column(base=tuple(W(rt, fh, r, f, 0.05)), w=0.35, h=4.5, lean=(0.12, 0.0), col=(0.55, 0.55, 0.56), dens=2.2, seed=4.0 + k, name=f"far snow smoke {k}")
    t0 = 0.3
    rest = (0.3, 0.42, 0.0); up_ = (0.26, 0.54, 0.3); strike = (0.4, 0.48, -0.16)
    hp = s.hand_point("R", strike, 0.2)
    hole = Vector((hp.x, hp.y, 0.0)) + rt * 0.74
    d0 = drift("smoking drift", (hole.x, hole.y, 0.02), 0.42, rnd, squash=0.5, m=snowm("drift snow soft", scale=0.5, bump=0.5))
    _keyscale(s, d0, [(0.0, tuple(d0.scale)), (t0, tuple(d0.scale)), (t0 + 0.05, (d0.scale[0] * 1.15, d0.scale[1] * 1.15, d0.scale[2] * 0.12)), (1.0, (d0.scale[0] * 1.15, d0.scale[1] * 1.15, d0.scale[2] * 0.12))])
    patch("burn hole black", (hole.x, hole.y, 0.03), 0.42, peatm("hole peat"), rnd, n=8, squash=0.1)
    ems = patch("burn hole ember", (hole.x, hole.y, 0.05), 0.24, ember(), rnd, n=6, squash=0.16)
    em = ems[0]
    for e_ in ems: s.appear(e_, 0.0, show=False); s.appear(e_, t0)
    for k in range(7):
        a_ = 0.9 * k + 0.3
        drift(f"far drift rim {k}", (hole.x + math.cos(a_) * 0.5, hole.y + math.sin(a_) * 0.5, 0.0), rnd.uniform(0.14, 0.22), rnd, squash=0.45, m=snowm("drift snow soft", scale=0.5, bump=0.5))
    for k in range(3): chunks(s, (hole.x, hole.y, 0.2), t0 + 0.01 * k, n=22, seed=k, size=(0.03, 0.09), speed=2.2, up=1.8)
    FX.smoke_column(base=(hole.x, hole.y, 0.08), w=0.6, h=4.2, lean=(0.0, 0.0), col=(0.16, 0.16, 0.17), dens=10.0, seed=1.0, rise=2.2, name="drift smoke",
                    keys=[(0.0, 0.0), (s.T(t0), 0.0), (s.T(t0 + 0.08), 1.0), (s.T(1.0), 0.85)])
    s.glow((hole.x, hole.y, 0.3), power=160.0, col=(1.0, 0.42, 0.08), keys=[(0.0, 0.0), (t0, 0.0), (t0 + 0.05, 1.0), (1.0, 0.9)], r=0.3, name="hole glow")
    pk, pm = held(s, "pickaxe", [(0.0, rest), (t0 - 0.2, rest), (t0 - 0.08, up_), (t0, strike), (0.7, strike), (0.86, rest), (1.0, rest)], height=0.8, yaw=90, name="pickaxe", side="R", lead=1.1)
    YC = math.degrees(yc) + 90
    _keyrot(s, pm, [(0.0, (12, 0, YC)), (t0 - 0.2, (12, 0, YC)), (t0 - 0.08, (-35, 0, YC)), (t0, (104, 0, YC)), (0.7, (104, 0, YC)), (0.86, (12, 0, YC)), (1.0, (12, 0, YC))])
    s.shake(t0, amp=0.02, dur=0.3)
    caused(s, pk, pm, d0, *ems)
    s.act([(0.06, "look", hole + Vector((0, 0, 0.2)), 0.6), (0.07, "face", "determined"), (t0 + 0.06, "face", "alarmed", 1.2), (0.7, "look", hole + Vector((0, 0, 1.6)), 0.6), (0.9, "look", "lens", 1.0), (0.92, "face", "worried")])
    nm = ["snowfield", "spruce", "far drift", "smoking drift", "burn hole", "pickaxe", "snow smoke", "drift smoke", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a white snowfield ringed with snowy spruce trees, thin smoke standing out of the snow far off, Data swings a pickaxe down into a snowdrift; the drift breaks open, a thick jet of grey smoke bursts out of it and the hole glows orange with embers",
              [pk, d0, em], 0.1, 0.95, moves=[pk])
    s.push(0.0, 1.0, to=Vector((hole.x, hole.y, 0.5)), k=0.06)
    return s.done()


# ============================================================ 2: the flames die, the ground does not
def shot2():
    """FEELING: false relief. TECHNIQUE: MEDIUM-WIDE (0.2), a slow crane up to show the glowing cracks. Blocking: a
    burnt summer forest floor at dusk, a red fire truck and a firefighter behind; Data at frame left, a line of low
    flames at his right. Performance: he waters the flames; they hiss out to steam, the cracks keep glowing."""
    s = D.Shot(globals(), "summer_burn_watering_can")
    s.sky("dusk", sun_az=-70, strength=0.9)
    s.hero(u=0.18, height=0.19, face_v=0.4, cam_h=1.0, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.0, "step", (0.06, -0.14), 0.9)])
    FX.ground("burned", area=(-26, 26, -10, 40), relief=0.08, seed=5, name="burnt ground")
    trees(s, rt, fh, yc, [(-3.0, 7.5, 7.5), (0.2, 9.5, 8.5), (5.2, 9.0, 8.0), (7.5, 7.0, 7.0), (-5.5, 10.5, 8.5), (2.6, 12.0, 9.0)])
    bark = FX.ph_mat(first("bark_brown_02", "burned_ground_01"), scale=0.6, name="charred bark", bump=1.6, tint="#1C1917")
    rnd = random.Random(2)
    for k, (r, f) in enumerate(((-1.6, 3.2), (0.4, 4.4), (1.9, 5.6), (3.6, 3.4), (-0.6, 6.0), (4.6, 5.8), (-2.8, 5.0))):
        h = rnd.uniform(1.6, 2.8); c = W(rt, fh, r, f, h / 2)
        o = K.cyl(f"charred trunk {k}", tuple(c), rnd.uniform(0.06, 0.1), h, bark, v=10, bev=0.0); o.rotation_euler = (RAD(rnd.uniform(-5, 5)), RAD(rnd.uniform(-5, 5)), 0)
    s.real("fire_truck", at=tuple(W(rt, fh, 3.4, 7.0)), yaw=math.degrees(yc) + 70, height=3.0, name="fire truck")
    t0 = 0.34; FR = 1.2
    spots = [(FR, 0.25), (FR + 0.2, 1.0), (FR - 0.05, 1.8)]
    em = ember("crack ember", fresh=0.6)
    for k, (r, f) in enumerate(spots):
        b = W(rt, fh, r, f, 0.0); td = t0 + 0.06 + 0.07 * k
        FX.fire(base=tuple(b), w=0.6, h=1.3, smoke=2.6, lean=(0.0, 0.0), seed=2.0 + k, name=f"ground fire {k}", brightness=10.0,
                keys=[(0.0, 1.0), (s.T(td), 1.0), (s.T(td + 0.1), 0.0), (s.T(1.0), 0.0)])
        FX.steam(base=(b.x, b.y, 0.03), w=0.5, h=1.6, dens=4.0, seed=6.0 + k, name=f"doused steam {k}", keys=[(0.0, 0.0), (s.T(td), 0.0), (s.T(td + 0.08), 1.0), (s.T(td + 0.4), 0.2), (s.T(1.0), 0.1)])
        patch(f"scorched patch {k}", (b.x, b.y, 0.0), 0.4, peatm("scorch peat"), rnd, n=6, squash=0.06)
        FX.smoke_column(base=(b.x, b.y, 0.03), w=0.16, h=2.4, lean=(0.0, 0.0), col=(0.5, 0.5, 0.51), dens=7.0, seed=11.0 + k, rise=0.8, name=f"ground seep smoke {k}",
                        keys=[(0.0, 0.0), (s.T(td + 0.3), 0.0), (s.T(td + 0.42), 1.0), (s.T(1.0), 1.0)])
    can = s.real("watering_can", at=(0, 0, 0), height=0.24, name="watering can")
    rest = (0.34, 0.44, -0.16); pour = (0.36, 0.54, -0.08)
    s.handle(can, rel([(0.0, rest), (t0 - 0.16, rest), (t0 - 0.04, pour), (0.74, pour), (0.86, rest), (1.0, rest)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    _keyrot(s, can, [(0.0, (0, 0, math.degrees(yc) - 90)), (t0 - 0.16, (0, 0, math.degrees(yc) - 90)), (t0 - 0.04, (0, 38, math.degrees(yc) - 90)), (0.74, (0, 38, math.degrees(yc) - 90)), (0.86, (0, 0, math.degrees(yc) - 90)), (1.0, (0, 0, math.degrees(yc) - 90))])
    hp = s.hand_point("R", pour, 0.4)
    a = Vector(hp) + rt * 0.16 + Vector((0, 0, 0.05)); wm = _mat("can water", "#BFE6F2", rough=0.08, emit=0.5)
    arc = []
    for k in range(16):
        u = (k + 1) / 16; tgt = W(rt, fh, FR + 0.1, 0.2 + 1.0 * u * 0.0, 0.05)
        p = a + (tgt - a) * u; p.z = a.z + (0.05 - a.z) * u + 0.35 * 4 * u * (1 - u)
        o = K.sph(f"can water drop {k}", tuple(p), 0.02, wm, scale=(1.6, 1, 1), seg=8, ring=6); o.rotation_euler.z = yc
        s.appear(o, 0.0, show=False); s.appear(o, t0 - 0.03 + 0.004 * k); s.appear(o, 0.74 + 0.004 * k, show=False)
        arc.append(o)
    caused(s, can, *arc)
    look = W(rt, fh, FR, 0.8, 0.1)
    s.act([(0.06, "look", look, 0.6), (0.07, "face", "determined"), (0.62, "face", "pleased", 1.0), (0.78, "look", look, 0.5), (0.84, "face", "worried", 1.0), (0.93, "look", "lens", 1.0)])
    nm = ["burnt ground", "spruce", "charred trunk", "fire truck", "ground fire", "doused steam", "scorched patch", "ground seep smoke", "watering can", "can water", "debris"]
    s.touch = tuple(f"{a_}:{b_}" for a_ in nm for b_ in nm)
    s.happens("at dusk on a burnt black forest floor with charred trunks, a red fire truck far behind, Data tips a watering can held low at his side and a stream of water arcs onto a line of flames; the flames hiss out into white steam, but thin grey smoke goes on seeping straight up out of the scorched ground where each fire was",
              [can] + arc[:3], 0.1, 0.95, moves=[can])
    s.crane(0.0, 1.0, 0.25, to=Vector((look.x, look.y, 0.2)), k=0.04)
    return s.done()


def bank(s, rt, fh, yc, top, snow=False, LED=0.22, F0=-0.35, F1=0.33, DEEP=-1.6):
    """a cut bank in the lens's frame: he stands on a ledge at frame left, and right of r=LED the ground is cut back to
    f=F1 so the section of black peat under the surface faces the lens. Returns the peat material."""
    pm = peatm()
    slab("bank ledge", rt, fh, yc, -12, LED, F0, 30, DEEP, -0.06, pm)
    slab("bank body", rt, fh, yc, LED, 14, F1, 30, DEEP, -0.06, pm)
    slab("bank ledge top", rt, fh, yc, -12, LED, F0, 30, -0.06, 0.0, top)
    slab("bank body top", rt, fh, yc, LED, 14, F1, 30, -0.06, 0.0, top)
    if snow:
        sm = snowm("snow layer", scale=0.8)
        slab("snow layer ledge", rt, fh, yc, -12, LED, F0 - 0.01, 30, -0.3, -0.02, sm)
        slab("snow layer body", rt, fh, yc, LED, 14, F1 - 0.01, 30, -0.3, -0.02, sm)
    slab("pit floor", rt, fh, yc, -12, 14, -9, F1, DEEP - 0.1, DEEP, pm)
    return pm


def roots(rt, fh, yc, F1, spots, name="peat root"):
    bm = FX.ph_mat(first("bark_brown_02", "brown_mud"), scale=0.4, name="root bark", bump=1.5, tint="#6A4A30")
    out = []
    for k, (r, z, L, a) in enumerate(spots):
        c = W(rt, fh, r, F1 - 0.02, z)
        o = K.cyl(f"{name} {k}", tuple(c), 0.03, L, bm, rot=(0, RAD(90 - a), yc), v=10, bev=0.0)
        out.append(o)
    return out


# ============================================================ 3: no flame, and no water gets down there
def shot3():
    """FEELING: unease. TECHNIQUE: CLOSE (0.42), a slow push down the cut face. Blocking: Data on a ledge of burnt
    ground at frame left; right of him the bank is cut open: black peat and roots in section. Performance: he drives
    a steel probe into the ground; smoke puffs from the hole and an orange front creeps along the roots; a spruce sinks."""
    s = D.Shot(globals(), "peat_cut_face_probe")
    s.sky("evening", sun_az=-60, strength=0.8)
    s.hero(u=0.2, height=0.42, face_v=0.74, cam_h=0.5, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.0, "step", (0.06, -0.14), 0.9)])
    F1 = 0.36
    top = FX.ph_mat(first("burned_ground_01", "brown_mud"), scale=1.2, name="burnt turf", bump=1.5)
    bank(s, rt, fh, yc, top, F1=F1)
    RS = [(0.5, -0.36, 0.5, 20), (0.72, -0.5, 0.55, -14), (0.52, -0.74, 0.55, 30), (0.74, -0.9, 0.55, -8)]
    roots(rt, fh, yc, F1, RS)
    slab("soaked top soil", rt, fh, yc, 0.22, 14, F1 - 0.012, F1, -0.17, -0.06, _mat("soaked soil blue", "#2F5F8A", rough=0.12, emit=0.15))
    wm = _mat("rain drop", "#BFE6F2", rough=0.08, emit=0.5)
    for k in range(9):
        s.debris(W(rt, fh, 0.45 + 0.22 * (k % 3), F1 + 0.12, 1.5), 7, 0.02 + 0.1 * k, wm, speed=0.25, size=(0.008, 0.014), seed=40 + k, spread=1.0, up=0.0, ground_z=0.0, life=0.5)
    trees(s, rt, fh, yc, [(-1.2, 4.5, 6.0), (2.2, 5.5, 7.0), (0.3, 7.0, 8.0)])
    sp = s.real("spruce", at=tuple(W(rt, fh, 0.86, F1 + 0.5)), yaw=20, height=2.6, name="sinking spruce")
    p0 = Vector(sp.location)
    s.move(sp, [(0.0, p0, (0, 0, 20)), (0.6, p0, (0, 0, 20)), (0.9, p0 - Vector((0, 0, 0.22)), (10, -14, 20)), (1.0, p0 - Vector((0, 0, 0.24)), (11, -15, 20))], by="slide")
    s.glow(tuple(W(rt, fh, 0.3, -1.6, -0.3)), power=260.0, col=(0.8, 0.88, 1.0), r=1.2, name="face fill")
    t0 = 0.26
    hi = (0.36, 0.5, 0.04); lo = (0.36, 0.5, -0.16)
    hp = s.hand_point("R", lo, 0.2)
    PL = 1.0
    pr = _E("steel probe")
    rod = K.cyl("steel probe rod", (0, 0, -PL / 2 + 0.06), 0.014, PL, steel("probe steel", tint="#B8C0C6"), v=12, bev=0.0); rod.parent = pr
    tb = K.cyl("steel probe grip", (0, 0, 0.07), 0.012, 0.14, steel("probe steel", tint="#B8C0C6"), rot=(0, RAD(90), yc + RAD(90)), v=12, bev=0.0); tb.parent = pr
    s.handle(pr, rel([(0.0, hi), (t0 - 0.1, hi), (t0, lo), (1.0, lo)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    tip = Vector((hp.x, hp.y, hp.z - PL + 0.06))
    FX.steam(base=(hp.x + rt.x * 0.05, hp.y + rt.y * 0.05, 0.0), w=0.22, h=1.1, dens=4.5, col=(0.4, 0.4, 0.41), seed=3.0, name="probe smoke",
             keys=[(0.0, 0.0), (s.T(t0), 0.0), (s.T(t0 + 0.06), 1.0), (s.T(1.0), 0.7)])
    em = ember("root ember", fresh=1.0); fr = []
    for k, (r, z, L, a) in enumerate(RS):
        dv = rt * math.cos(RAD(a)) + Vector((0, 0, math.sin(RAD(a))))
        c = W(rt, fh, r, F1 - 0.04, z); sgn = 1 if k % 2 == 0 else -1
        ta = t0 + 0.06 + 0.15 * k
        piv, o = run_along(s, f"root ember {k}", c - dv * (L / 2) * sgn, c + dv * (L / 2) * sgn, 0.036, em, ta, ta + 0.17)
        fr += [piv, o]
    s.glow(tuple(W(rt, fh, 0.7, F1 - 0.4, -0.55)), power=70.0, col=(1.0, 0.4, 0.08), keys=[(0.0, 0.0), (t0 + 0.06, 0.0), (0.5, 0.5), (0.85, 1.0), (1.0, 1.0)], r=0.4, name="peat glow")
    caused(s, pr, rod, tb, sp, *fr)
    lk = W(rt, fh, 0.7, F1, -0.55)
    s.act([(0.05, "look", Vector((hp.x, hp.y, 0.0)), 0.6), (0.06, "face", "determined"), (t0 + 0.08, "face", "surprised", 1.0), (0.5, "look", lk, 0.5), (0.66, "face", "alarmed", 1.0), (0.92, "look", "lens", 1.0)])
    nm = ["bank", "pit floor", "soaked top soil", "peat root", "spruce", "sinking spruce", "steel probe", "probe smoke", "root ember", "debris"]
    s.touch = tuple(f"{a_}:{b_}" for a_ in nm for b_ in nm)
    s.happens("on a ledge of burnt ground beside a bank cut open to show black peat and tree roots in section, Data drives a long steel probe down into the ground; smoke puffs out of the hole; rain falls and only a thin blue band at the top of the cut face is soaked, while below it an orange glowing line creeps along one root after another with no flame, and a small spruce above sinks and tilts",
              [pr] + fr[:4] + [sp], 0.1, 0.95, moves=[pr, sp])
    s.orbit(0.0, 1.0, -6)
    return s.done()


# ============================================================ 4: the blanket
def shot4():
    """FEELING: a wrongness. TECHNIQUE: WIDE (0.16), a reveal pull-back off Data to the whole section. Blocking: a
    winter cutaway: a white layer of snow over black peat with a glowing tunnel in it; Data on top at frame left, a
    smoking vent at his right, a second vent far right. Performance: he brooms a heap of snow over the vent; its
    smoke stops, the tunnel below burns brighter and longer, and a yeti rises at the far vent warming its hands."""
    s = D.Shot(globals(), "snow_blanket_cutaway_yeti")
    s.sky("overcast", sun_az=-40, strength=0.85)
    s.hero(u=0.22, height=0.16, face_v=0.7, cam_h=0.5, yaw=30)
    rt, fh, yc = basis(s)
    s.act([(0.0, "step", (0.06, -0.14), 0.9)])
    F1 = 0.4
    bank(s, rt, fh, yc, snowm("snow top", scale=1.6), snow=True, F1=F1, DEEP=-1.9)
    trees(s, rt, fh, yc, [(-2.0, 5.5, 7.0), (0.8, 6.5, 8.0), (3.4, 5.5, 7.5), (5.6, 7.0, 8.5), (-4.2, 8.0, 8.5), (2.0, 9.0, 9.0)], snow=True)
    roots(rt, fh, yc, F1, [(0.9, -0.55, 0.8, 15), (1.8, -0.7, 0.9, -10), (2.7, -0.5, 0.7, 25), (1.3, -1.5, 1.0, 5), (2.4, -1.7, 0.9, -20), (3.4, -1.2, 0.8, 12)])
    em = ember("tunnel ember", fresh=1.0)
    TZ, T0r, T1r = -1.0, 0.35, 2.6
    tun = K.cyl("peat fire tunnel", tuple(W(rt, fh, (T0r + T1r) / 2, F1 - 0.04, TZ)), 0.2, T1r - T0r, em, rot=(0, RAD(90), yc), v=24, bev=0.0)
    piv = _E("tunnel pivot", loc=tuple(W(rt, fh, T0r, F1 - 0.04, TZ))); piv.rotation_euler.z = yc
    bpy.context.view_layer.update(); tun.parent = piv; tun.matrix_parent_inverse = piv.matrix_world.inverted()
    _keyscale(s, piv, [(0.0, (0.3, 1, 1)), (0.34, (0.34, 1, 1)), (0.9, (1, 1, 1)), (1.0, (1, 1, 1))])
    for k, r in enumerate((0.6, 1.2, 1.8, 2.4)):
        s.glow(tuple(W(rt, fh, r, F1 - 0.5, TZ)), power=120.0, col=(1.0, 0.42, 0.08), keys=[(0.0, 1.0 if k == 0 else 0.0), (0.34 + 0.16 * k, 1.0 if k == 0 else 0.0), (0.44 + 0.16 * k, 1.6), (1.0, 1.6)], r=0.4, name=f"tunnel glow {k}")
    s.glow(tuple(W(rt, fh, 0.6, -2.4, -0.6)), power=900.0, col=(0.8, 0.88, 1.0), r=1.5, name="face fill")
    t0 = 0.34
    a_ = (0.3, 0.38, 0.0); b_ = (0.44, 0.52, 0.0)
    hp = s.hand_point("R", a_, 0.2)
    vent = Vector((hp.x, hp.y, 0.0)) + rt * 0.5 + fh * 0.12
    K.cyl("snow vent 0", (vent.x, vent.y, 0.004), 0.12, 0.02, peatm("vent peat"), v=20, bev=0.0)
    FX.smoke_column(base=(vent.x, vent.y, 0.03), w=0.28, h=3.2, lean=(0.08, 0.0), col=(0.4, 0.4, 0.41), dens=7.0, seed=2.0, name="vent smoke 0",
                    keys=[(0.0, 1.0), (s.T(t0), 1.0), (s.T(t0 + 0.08), 0.0), (s.T(1.0), 0.0)])
    rnd = random.Random(3)
    heap = drift("broomed snow heap", (hp.x, hp.y, 0.02), 0.2, rnd, squash=0.5)
    h0 = Vector((hp.x, hp.y, 0.02)) + rt * 0.16
    s.move(heap, [(0.0, h0, None), (t0 - 0.12, h0, None), (t0, Vector((vent.x, vent.y, 0.03)), None), (1.0, Vector((vent.x, vent.y, 0.03)), None)], by="hand")
    be, bm = held(s, "push_broom", [(0.0, a_), (t0 - 0.12, a_), (t0, b_), (0.6, b_), (0.74, a_), (1.0, a_)], height=1.35, name="push broom", at=(0, 0, -hp.z + 0.004))
    v2 = W(rt, fh, 1.3, F1 + 0.5, 0.0)
    K.cyl("snow vent 1", (v2.x, v2.y, 0.004), 0.14, 0.02, peatm("vent peat"), v=20, bev=0.0)
    FX.smoke_column(base=(v2.x, v2.y, 0.03), w=0.3, h=3.6, lean=(0.08, 0.0), col=(0.4, 0.4, 0.41), dens=3.5, seed=5.0, name="vent smoke 1")
    drift("yeti drift", W(rt, fh, 1.75, F1 + 0.5, 0.02), 0.55, rnd, squash=0.5)
    pile = []; sm_ = snowm("drift snow soft", scale=0.5, bump=0.5); fl = _mat("snowflake", "#FFFFFF", rough=0.6, emit=0.6)
    for k, (r, f, rr) in enumerate(((0.75, F1 + 0.9, 0.5), (2.5, F1 + 0.45, 0.6), (3.2, F1 + 1.2, 0.7), (-0.9, F1 + 1.0, 0.55), (0.3, F1 + 1.9, 0.7), (2.2, F1 + 2.2, 0.8))):
        o_ = drift(f"blanket drift {k}", W(rt, fh, r, f, 0.0), rr, rnd, squash=0.55, m=sm_); sc = tuple(o_.scale); pile.append(o_)
        _keyscale(s, o_, [(0.0, (sc[0] * 0.5, sc[1] * 0.5, sc[2] * 0.1)), (0.7, sc), (1.0, sc)])
    for k in range(18):
        s.debris(W(rt, fh, -0.6 + 0.75 * (k % 6), F1 + 0.2 + 0.5 * (k % 3), 2.3), 14, 0.0 + 0.05 * k, fl, speed=0.5, size=(0.03, 0.05), seed=60 + k, spread=1.0, up=0.0, ground_z=0.0, life=0.6)
    yp = W(rt, fh, 1.75, F1 + 1.05, 0.0)
    ye = s.real("yeti", at=tuple(yp), yaw=math.degrees(yc) + 200, height=2.0, name="yeti")
    y0 = Vector(ye.location)
    s.move(ye, [(0.0, y0 - Vector((0, 0, 1.3)), None), (0.6, y0 - Vector((0, 0, 1.3)), None), (0.72, y0, None), (1.0, y0, None)], by="self")
    caused(s, be, bm, heap, tun, piv, ye, *pile)
    s.act([(0.05, "look", vent, 0.6), (0.06, "face", "determined"), (0.48, "face", "pleased", 1.0), (0.74, "look", yp + Vector((0, 0, 1.0)), 0.6), (0.76, "face", "alarmed", 1.2)])
    nm = ["bank", "snow layer", "pit floor", "peat root", "spruce", "peat fire tunnel", "snow vent", "vent smoke", "broomed snow heap", "push broom", "yeti drift", "blanket drift", "yeti", "debris"]
    s.touch = tuple(f"{a_}:{b_}" for a_ in nm for b_ in nm)
    s.happens("in winter, a bank cut open shows a white layer of snow lying on black peat with a glowing orange tunnel burning inside it; snow is falling and drifts pile up deeper; on top Data pushes a heap of snow over a smoking vent with a broom and the smoke stops, while below the glowing tunnel grows longer and brighter under the snow, and a white yeti rises from behind a drift at the next smoking vent",
              [be, heap, tun, ye], 0.1, 0.95, moves=[be, heap, ye])
    s.reveal(0.0, 0.5, tight=0.34, face=(0.3, 0.78))
    return s.done()


# ============================================================ 5: spring, and it climbs back out
def shot5():
    """FEELING: dread. TECHNIQUE: MEDIUM (0.26), a slow orbit as the fire climbs. Blocking: a thawed brown clearing
    with patches of old snow, spruces behind; Data at frame left beside a tall fan, a smoking hole at the right.
    Performance: he presses the fan's switch; the smoke turns to flames that climb out and up a spruce."""
    s = D.Shot(globals(), "spring_thaw_fan_flames")
    s.sky("day", sun_az=-50, strength=1.0)
    s.hero(u=0.16, height=0.26, face_v=0.46, cam_h=0.75, yaw=30)
    rt, fh, yc = basis(s)
    FX.ground("mud", area=(-26, 26, -10, 40), relief=0.07, seed=8, name="thawed ground")
    rnd = random.Random(4); melt = []
    for k, (r, f, rr) in enumerate(((-1.2, 1.6, 0.7), (2.6, 2.6, 0.9), (0.6, 3.4, 0.8), (-2.6, 4.0, 1.0), (4.0, 4.4, 1.0), (1.2, -0.4, 0.4))):
        o_ = drift(f"old snow patch {k}", W(rt, fh, r, f, 0.0), rr, rnd, squash=0.1); sc = tuple(o_.scale); melt.append(o_)
        _keyscale(s, o_, [(0.0, (sc[0] * 2.2, sc[1] * 2.2, sc[2] * 3.0)), (0.5, sc), (1.0, (sc[0] * 0.8, sc[1] * 0.8, sc[2] * 0.6))])
    trees(s, rt, fh, yc, [(-2.4, 6.5, 7.0), (0.2, 8.0, 8.5), (3.6, 7.0, 7.5), (5.8, 8.5, 8.5), (-4.6, 9.0, 8.5), (7.4, 6.0, 7.0)])
    hole = W(rt, fh, 1.22, 0.75, 0.0)
    patch("thaw hole", (hole.x, hole.y, 0.0), 0.42, peatm("hole peat"), rnd, n=8, squash=0.08)
    hs = drift("thaw hole last snow", (hole.x, hole.y, 0.0), 0.36, rnd, squash=0.3); sc = tuple(hs.scale); melt.append(hs)
    _keyscale(s, hs, [(0.0, sc), (0.1, sc), (0.34, (sc[0] * 0.2, sc[1] * 0.2, sc[2] * 0.05)), (1.0, (sc[0] * 0.2, sc[1] * 0.2, sc[2] * 0.05))])
    em = btn_ = None
    t0 = 0.36
    sw = (0.34, 0.5, -0.06)
    hp = s.hand_point("R", sw, 0.2)
    fp = Vector((hp.x, hp.y, 0.0)) + fh * 0.1
    s.real("pedestal_fan", at=tuple(fp), yaw=math.degrees(yc) + 215, height=1.45, name="thaw fan")
    box = K.box("fan switch box", (hp.x, hp.y, hp.z - 0.045), (0.05, 0.05, 0.05), _mat("switch box grey", "#3A3F44", rough=0.5), bev=0.004)
    btn = K.cyl("fan switch", (hp.x, hp.y, hp.z - 0.012), 0.022, 0.016, _mat("switch red", "#D8382A", rough=0.4, emit=1.5), v=14)
    s.press(btn, [0.12, t0], side="R", lift=0.04, back=None, lead=0.9)
    FX.smoke_column(base=(hole.x, hole.y, 0.04), w=0.4, h=3.0, lean=(0.05, 0.0), col=(0.4, 0.4, 0.41), dens=3.5, seed=2.0, name="hole smoke",
                    keys=[(0.0, 1.0), (s.T(t0 + 0.06), 1.0), (s.T(t0 + 0.2), 0.0), (s.T(1.0), 0.0)])
    FX.fire(base=(hole.x, hole.y, 0.0), w=0.55, h=1.9, smoke=4.5, lean=(0.0, 0.0), seed=1.0, name="reborn fire", brightness=11.0,
            keys=[(0.0, 0.0), (s.T(t0 + 0.06), 0.0), (s.T(t0 + 0.2), 0.6), (s.T(0.6), 1.0), (s.T(1.0), 1.0)])
    tp = W(rt, fh, 1.5, 2.6, 0.0)
    s.real("spruce", at=tuple(tp), yaw=40, height=4.0, name="burning spruce")
    FX.fire(base=(tp.x, tp.y, 0.5), w=1.0, h=2.6, smoke=4.0, lean=(0.0, 0.0), seed=3.0, name="spruce fire", brightness=11.0,
            keys=[(0.0, 0.0), (s.T(0.56), 0.0), (s.T(0.74), 0.8), (s.T(1.0), 1.0)])
    FX.embers(origin=(hole.x, hole.y, 0.1), n=40, speed=3.2, cone=0.8, size=(0.006, 0.016), t0=s.T(t0 + 0.08), t1=s.T(1.0), period=0.8, seed=3, ground_z=0.0, wind=(0.6, 0.2), splats=0, name="wind embers")
    wm = _mat("wind streak", "#F4F6F8", rough=0.6)
    for k in range(5):
        s.debris(Vector(fp) + rt * 0.3 + Vector((0, 0, 0.75)), 8, t0 + 0.03 + 0.12 * k, wm, speed=2.6, size=(0.006, 0.012), seed=20 + k, spread=0.25, up=0.1, ground_z=0.0, life=0.4)
    caused(s, btn, *melt)
    s.act([(0.05, "look", Vector((hp.x, hp.y, hp.z)), 0.5), (0.06, "face", "determined"), (t0 + 0.1, "look", hole + Vector((0, 0, 0.8)), 0.5), (t0 + 0.16, "face", "surprised", 1.0), (0.62, "look", tp + Vector((0, 0, 1.2)), 1.2), (0.66, "face", "alarmed", 1.2), (0.7, "turn", 58, 1.6)])
    nm = ["thawed ground", "old snow patch", "spruce", "burning spruce", "thaw hole", "thaw hole last snow", "thaw fan", "fan switch", "hole smoke", "reborn fire", "spruce fire", "wind embers", "debris"]
    s.touch = tuple(f"{a_}:{b_}" for a_ in nm for b_ in nm)
    s.happens("in spring on brown thawed ground where the last patches of snow shrink away, Data presses the red switch of a tall fan that points at a hole in the ground the melting snow has just uncovered; its smoke turns into flames that climb out of the hole and spread up a spruce tree behind it",
              [btn, hs], 0.1, 0.95, moves=[btn, hs])
    s.orbit(0.0, 1.0, 7)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
