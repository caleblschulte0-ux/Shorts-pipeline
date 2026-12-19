"""One dead vape pen in the trash set a garbage truck on fire (Boise State Public Radio, April 22, 2026: a Republic
Services driver ejected a burning load in a Boise parking lot on January 22, 2026 after a lithium-ion battery ignited
it; batteries get hot, bulge and catch fire; five trucks destroyed in two years). Five places, five events: a truck
rolls down his street with fire jetting from its hopper (medium, push); the button he slams swings the tailgate up and
the burning load pours onto a parking lot (wide, crane); the night before he drops a vape pen into his trash cart
(close, push); the wheel he spins drives the packer blade into the bags until the vape swells and bursts (medium,
push); in a yard of five burnt trucks he drops the next vape into a battery drum and a rat pops up (medium-wide, orbit)."""
import math, random
import bpy
from mathutils import Vector, Euler, Matrix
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


def quad(name, rt, fh, r0, r1, f0, f1, z, m):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(W(rt, fh, r, f, z)) for (r, f) in ((r0, f0), (r1, f0), (r1, f1), (r0, f1))], [], [(0, 1, 2, 3)]); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(m)
    return o


def asphalt(name="street asphalt", tint="#55575B"):
    return FX.ph_mat("asphalt_02", scale=1.6, name=name, bump=1.3, tint=tint) if FX.have("asphalt_02") else _mat(name, "#4A4C50", rough=0.85)


def suburb(s, rt, fh, yc, night=False, houses=4, seed=0):
    """a suburban street in the lens frame: he stands on the near pavement (f < 0.9), the road runs across behind
    him, then the far pavement, lawns and a row of real houses"""
    quad("street", rt, fh, -40, 40, 0.9, 6.2, 0.0, asphalt())
    cm = conc("pavement concrete", scale=1.2)
    slab("near pavement", rt, fh, yc, -40, 40, -9, 0.9, -0.3, -0.02, cm)
    slab("far pavement", rt, fh, yc, -40, 40, 6.2, 7.4, -0.3, 0.05, cm)
    FX.ground("lawn", area=(-30, 30, -30, 30), relief=0.03, seed=seed, name="lawn")
    for o in bpy.data.objects:
        if o.name == "lawn": o.location.z = -0.07
    hs = []
    for k in range(houses):
        r_ = (k - (houses - 1) / 2) * 6.5 + 1.0
        hs.append(s.real("house", at=tuple(W(rt, fh, r_, 15.0, 0.0)), yaw=math.degrees(yc), pick=(k + seed) % 4, name=f"house {k}"))
    for k, (r, f, h) in enumerate(((-6.5, 8.6, 7.0), (4.2, 8.8, 8.0), (10.5, 9.0, 7.5), (-1.6, 16.5, 9.0), (15.0, 15.0, 9.0), (-12.0, 14.0, 9.0))):
        s.real("oak" if k % 2 else "spruce", at=tuple(W(rt, fh, r, f)), yaw=40.0 * k, height=h, name=f"street tree {k}")
    return hs


def model_point(root, p):
    """a point given in the model's own (import) coordinates, in the world"""
    bpy.context.view_layer.update()
    return root.children[0].matrix_world @ Vector(p)


def hinge(root, part, pivot, name="hinge"):
    """the model's own part(s) whose name holds `part`, re-hung on a pivot at `pivot` (model coordinates): rotate the
    pivot's local Y to swing them"""
    bpy.context.view_layer.update()
    foot = root.children[0]; M = foot.matrix_world
    piv = _E(name); piv.matrix_world = Matrix.Translation(M @ Vector(pivot)) @ M.to_quaternion().to_matrix().to_4x4()
    bpy.context.view_layer.update()
    for c in list(root.children_recursive):
        if part in c.name and c.type == 'MESH':
            mw = c.matrix_world.copy(); c.parent = piv; c.matrix_parent_inverse = piv.matrix_world.inverted(); c.matrix_basis = Matrix.Identity(4)
            c.matrix_parent_inverse = piv.matrix_world.inverted() @ mw
    mw = piv.matrix_world.copy(); piv.parent = root; piv.matrix_parent_inverse = root.matrix_world.inverted()
    piv.rotation_mode = 'XYZ'
    return piv


def char(root, k=0.9, patchy=False):
    """burn a real model down to a shell: every part wears scanned coarse rust, darkened to soot"""
    m = FX.ph_mat("rust_coarse_01", scale=1.2, name="burnt shell", tint="#6A4430" if patchy else "#4A3328", bump=1.5) if FX.have("rust_coarse_01") else _mat("burnt shell", "#2A1E18", rough=0.95)
    tyre = _mat("burnt tyre", "#0C0B0A", rough=0.98)
    for c in root.children_recursive:
        if c.type != 'MESH': continue
        low = c.name.lower()
        for i, sl in enumerate(c.material_slots):
            sl.link = 'OBJECT'; sl.material = tyre if ("wheel" in low or "tire" in low or "tyre" in low) else m


def ride(root, o):
    """a built thing (a fire volume, a light) rides a moving model"""
    bpy.context.view_layer.update()
    o.parent = root; o.matrix_parent_inverse = root.matrix_world.inverted()


def fat(o, k=2.6):
    """the scanned pen made chunky enough to read on a phone: thicker, not longer"""
    o.scale = (o.scale[0] * k, o.scale[1], o.scale[2] * k)
    return o


def wisps(s, pts, name, dens=3.0):
    for k, q in enumerate(pts):
        FX.smoke_column(base=tuple(q), w=0.5, h=4.0, lean=(0.08, 0.0), col=(0.22, 0.22, 0.23), dens=dens, seed=2.0 + k, name=f"{name} {k}")


TRUCK_H = 4.0
HOPPER = (2.0, 0.0, 1.65)          # the open hopper behind the cab, model coordinates
TAIL_HINGE = (5.3, 0.0, 1.75)


# ============================================================ 1: the truck in flames
def shot1():
    """FEELING: dread. TECHNIQUE: MEDIUM (0.24), a slow push toward the truck as it comes. Blocking: a suburban street
    on collection morning, Data on the near pavement at frame left beside his trash cart; the blue truck comes down
    the street toward the lens at frame right. Performance: a jet of fire bursts from its hopper; he stumbles back."""
    s = D.Shot(globals(), "suburb_kerb_truck_fire_jet")
    s.sky("day", sun_az=-50, strength=1.0)
    s.hero(u=0.22, height=0.24, face_v=0.32, cam_h=0.45, yaw=30)
    rt, fh, yc = basis(s)
    suburb(s, rt, fh, yc, seed=1)
    p0 = W(rt, fh, 3.4, 3.8); p1 = W(rt, fh, 1.7, 3.0)
    YT = math.degrees(yc) + 12
    tr = s.real("garbage_truck", at=tuple(p1), yaw=YT, name="garbage truck")
    hop = model_point(tr, HOPPER)
    t0 = 0.0
    fz = FX.fire(base=tuple(hop), w=1.5, h=3.4, smoke=7.0, lean=(0.0, 0.0), seed=1.0, name="hopper fire jet", brightness=17.0,
                 keys=[(0.0, 0.8), (s.T(0.3), 1.0), (s.T(1.0), 1.0)])
    for v in fz.values():
        if hasattr(v, "name"): ride(tr, v)
    s.move(tr, [(0.0, p0, (0, 0, YT)), (0.72, p1, (0, 0, YT)), (1.0, p1, (0, 0, YT))], by="self")
    FX.embers(origin=tuple(hop), n=40, speed=3.5, cone=0.7, size=(0.008, 0.02), t0=s.T(0.0), t1=s.T(1.0), period=0.8, seed=3, ground_z=0.0, wind=(0.3, -0.4), splats=0, name="hopper embers")
    s.enter((-0.3, 0.75), t1=0.3)
    look = Vector((p1.x, p1.y, 1.6))
    show_ = (0.78, 0.3, -0.3)
    vp, vm = held(s, "vape_mod", [(0.0, (0.3, 0.3, -0.3)), (0.42, (0.3, 0.3, -0.3)), (0.56, show_), (1.0, show_)], height=0.45, name="vape pen", lead=0.9)
    vm.location.z += 0.06
    for o in [vm] + list(vm.children_recursive): s.appear(o, 0.0, show=False); s.appear(o, 0.42)
    caused(s, vp, vm)
    s.act([(0.04, "look", look, 1.2), (0.05, "face", "alarmed", 1.2), (0.6, "look", s.hand_point("R", show_, 0.62), 1.0), (0.62, "face", "worried", 1.0)])
    nm = ["vape pen", "street", "pavement", "lawn", "house", "street tree", "garbage truck", "hopper fire", "hopper embers", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a suburban street of houses on collection morning, a blue garbage truck rolls down the road toward us and a jet of white-orange fire and black smoke pours up out of its hopper; Data walks up the pavement, stops dead, then lifts a white box vape out of his coat pocket and looks from it to the fire",
              [tr, vp], 0.1, 0.95, moves=[tr, vp])
    s.push(0.0, 1.0, to=look, k=0.05)
    return s.done()


# ============================================================ 2: the dump
def shot2():
    """FEELING: dread. TECHNIQUE: WIDE (0.16), a slow crane up over the pile. Blocking: an empty parking lot, the truck
    tail toward the lens at centre right, Data at frame left by a control post. Performance: he slams the red button;
    the tailgate swings up and the whole burning load pours onto the asphalt."""
    s = D.Shot(globals(), "parking_lot_dumped_burning_load")
    s.sky("day", sun_az=-130, strength=1.0)
    s.hero(u=0.2, height=0.16, face_v=0.4, cam_h=0.55, yaw=80)
    rt, fh, yc = basis(s)
    quad("parking lot", rt, fh, -40, 40, -10, 40, 0.0, asphalt("lot asphalt", tint="#5E6064"))
    wl = _mat("bay line white", "#E8E8E2", rough=0.7)
    for k in range(14):
        slab(f"bay line {k}", rt, fh, yc, -9 + k * 1.5, -9 + k * 1.5 + 0.07, 5.5, 8.4, 0.0, 0.006, wl)
    for k, (r, f, pk) in enumerate(((-4.6, 8.5, 0), (-1.6, 8.5, 1), (5.9, 8.5, 2), (8.9, 8.5, 3), (-7.6, 8.5, 3))):
        s.real("car", at=tuple(W(rt, fh, r, f)), yaw=math.degrees(yc), pick=pk, name=f"parked car {k}")
    for k, (r, f, h) in enumerate(((-7.0, 13.0, 8.0), (-1.0, 14.0, 9.0), (5.0, 13.5, 8.5), (11.0, 13.0, 8.0), (-13.0, 12.0, 8.5), (16.0, 14.0, 9.0))):
        s.real("oak" if k % 2 else "spruce", at=tuple(W(rt, fh, r, f)), yaw=31.0 * k, height=h, name=f"lot tree {k}")
    for k in range(7):
        s.real("spruce" if k % 2 else "oak", at=tuple(W(rt, fh, -6.0 + 2.6 * k, 9.5 + 0.4 * (k % 3))), yaw=47.0 * k, height=13.0 + 1.5 * (k % 3), name=f"lot tree tall {k}")
    s.real("house", at=tuple(W(rt, fh, -9.0, 17.0)), yaw=math.degrees(yc), pick=1, name="house 0")
    s.real("house", at=tuple(W(rt, fh, 9.5, 17.5)), yaw=math.degrees(yc), pick=2, name="house 1")
    fwd = (rt * -0.96 + fh * 0.28).normalized()
    c = W(rt, fh, 2.6, 4.9)
    YT = math.degrees(math.atan2(fwd.y, fwd.x)) + 90
    tr = s.real("garbage_truck", at=tuple(c), yaw=YT, name="garbage truck")
    LV = (0.32, 0.5, -0.05)
    hl = s.hand_point("R", LV, 0.2)
    bpy.context.view_layer.update()
    cands = [model_point(tr, (4.3, sy, 0.0)) for sy in (-1.32, 1.32)]
    P = min(cands, key=lambda p: Vector((p.x, p.y, 0)).dot(fh))
    sh = Vector((hl.x - P.x, hl.y - P.y, 0.0)) + fh * 0.07
    tr.location = Vector(tr.location) + sh; bpy.context.view_layer.update()
    tail = model_point(tr, (5.9, 0.0, 0.0)); tail.z = 0.0
    piv = hinge(tr, "Tailgate", TAIL_HINGE, name="garbage truck tailgate hinge")
    s.enter((-0.5, -0.1), t1=0.14)
    t0 = 0.3
    _keyrot(s, piv, [(0.0, (0, 0, 0)), (t0, (0, 0, 0)), (t0 + 0.12, (0, -72, 0)), (1.0, (0, -72, 0))])
    heap = tail - fwd * 0.5 + rt * 0.3
    print("HEAP from Data", round(Vector((heap.x, heap.y, 0)).length, 2))
    rnd = random.Random(7); load = []
    for k in range(26):
        a = rnd.uniform(0, 6.28); d_ = rnd.uniform(0.0, 1.25)
        end = Vector((heap.x + math.cos(a) * d_, heap.y + math.sin(a) * d_, 0.0 if k < 15 else (0.3 if k < 22 else 0.6)))
        start = tail + fwd * rnd.uniform(0.5, 1.4) + Vector((0, 0, 0.75))
        b = s.real("garbage_bag", at=tuple(start), yaw=rnd.uniform(0, 360), height=rnd.uniform(0.6, 0.85), name=f"dumped bag {k}")
        ta = t0 + 0.08 + 0.02 * k
        s.move(b, [(0.0, start, None), (ta, start, None), (ta + 0.12, end, None), (1.0, end, None)], by="machine")
        s.appear(b, 0.0, show=False); s.appear(b, ta)
        load.append(b)
    pm = _mat("dumped paper", "#D9D2C2", rough=0.8)
    for k in range(4):
        s.debris(Vector((tail.x, tail.y, 0.8)), 26, t0 + 0.1 + 0.05 * k, pm, speed=1.6, size=(0.03, 0.07), seed=30 + k, spread=0.9, up=0.4, ground_z=0.0, life=None)
    FX.smoke_column(base=(heap.x, heap.y, 0.3), w=1.6, h=5.5, lean=(0.0, 0.0), col=(0.1, 0.1, 0.11), dens=9.0, seed=2.0, name="dumped load smoke",
                    keys=[(0.0, 0.0), (s.T(t0 + 0.14), 0.0), (s.T(t0 + 0.3), 1.0), (s.T(1.0), 1.0)])
    s.glow((heap.x, heap.y, 0.5), power=160.0, col=(1.0, 0.35, 0.08), keys=[(0.0, 0.0), (t0 + 0.2, 0.0), (t0 + 0.34, 1.0), (1.0, 1.0)], r=0.2, name="load glow")
    FX.fire(base=(heap.x, heap.y, 0.15), w=1.5, h=1.6, smoke=0.0, lean=(0.0, 0.0), seed=2.0, name="dumped load fire", brightness=12.0,
            keys=[(0.0, 0.0), (s.T(t0 + 0.16), 0.0), (s.T(t0 + 0.32), 1.0), (s.T(1.0), 1.0)])
    hopw = model_point(tr, (4.6, 0.0, 1.8))
    FX.smoke_column(base=tuple(hopw), w=0.7, h=5.0, lean=(0.0, 0.0), col=(0.12, 0.12, 0.13), dens=8.0, seed=5.0, name="truck smoke",
                    keys=[(0.0, 1.0), (s.T(t0 + 0.2), 1.0), (s.T(t0 + 0.45), 0.25), (s.T(1.0), 0.15)])
    slab("dump control box", rt, fh, yc, Vector((hl.x, hl.y, 0)).dot(rt) - 0.09, Vector((hl.x, hl.y, 0)).dot(rt) + 0.09, Vector((hl.x, hl.y, 0)).dot(fh) + 0.05, Vector((hl.x, hl.y, 0)).dot(fh) + 0.09, hl.z - 0.3, hl.z + 0.02, _mat("control box grey", "#8A8F94", rough=0.5, metal=0.6), bev=0.01)
    lev = K.cyl("dump lever handle", (hl.x, hl.y, hl.z - 0.055), 0.02, 0.19, _mat("dump lever red", "#F0281C", rough=0.4, emit=1.5), rot=(0, RAD(90), yc), v=14)
    p_ = Vector(lev.location); dn = p_ - Vector((0, 0, 0.14))
    s.move(lev, [(0.0, p_, None), (t0, p_, None), (t0 + 0.05, dn, None), (1.0, dn, None)], by="hand")
    e = _E("lever grip"); gd = (LV[0], LV[1], LV[2] - 0.5)
    s.handle(e, rel([(0.22, LV), (t0, LV), (t0 + 0.05, gd), (1.0, gd)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    caused(s, lev, piv, *load)
    s.act([(0.05, "face", "determined"), (t0 + 0.1, "look", Vector((heap.x, heap.y, 0.5)), 0.6), (t0 + 0.22, "face", "alarmed", 1.2)])
    nm = ["parking lot", "bay line", "parked car", "lot tree", "house", "garbage truck", "dumped bag", "dumped load smoke", "dumped load fire", "load glow", "truck smoke", "dump control", "dump lever", "lever grip", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a parking lot Data stands at the side of a smoking blue garbage truck and yanks down the red dump lever on its flank; right beside him the tailgate swings up and the whole load of black bags and paper pours onto the asphalt in a smoking, glowing heap, and he backs away",
              [lev, piv] + load[:3], 0.1, 0.95, moves=[lev, piv] + load[:3])
    s.crane(0.0, 1.0, 0.25, to=Vector((heap.x, heap.y, 0.6)), k=0.03)
    return s.done()


# ============================================================ 3: the night before
def shot3():
    """FEELING: curiosity. TECHNIQUE: CLOSE (0.46), a slow push to the cart's mouth. Blocking: the kerb at blue hour
    under a street lamp, an open trash cart full of bags at Data's right hand, lit houses behind. Performance: he
    holds up a purple box vape, looks at it, and drops it in among the bags."""
    s = D.Shot(globals(), "kerb_cart_vape_drop")
    s.sky("night", sun_az=-140, strength=0.6)
    s.hero(u=0.3, height=0.46, face_v=0.56, cam_h=0.6, yaw=30)
    rt, fh, yc = basis(s)
    s.enter((-0.2, 0.7), t1=0.24)
    suburb(s, rt, fh, yc, night=True, seed=2)
    over = (0.27, 0.56, 0.0); show_ = (0.78, 0.25, -0.42)
    hp = s.hand_point("R", over, 0.42)
    CH = 0.72
    cart = s.real("trash_cart", at=(hp.x, hp.y, 0.0), yaw=math.degrees(yc), height=CH, name="open trash cart")
    for c_ in list(cart.children_recursive):
        if "Cap" in c_.name or "Handle" in c_.name: bpy.data.objects.remove(c_, do_unlink=True)
    top = CH * D.U
    for k, (dr, df) in enumerate(((0.0, 0.0),)):
        s.real("garbage_bag", at=(hp.x + rt.x * dr + fh.x * df, hp.y + rt.y * dr + fh.y * df, top - 0.1), yaw=80.0 * k, height=0.3, name=f"cart bag {k}")
    lp = W(rt, fh, 1.5, 1.2)
    K.cyl("street lamp post", (lp.x, lp.y, 1.5), 0.035, 3.0, steel("lamp steel", tint="#50565C"), v=12, bev=0.0)
    K.sph("street lamp head", (lp.x, lp.y, 3.02), 0.1, _mat("lamp glow", "#FFE2A8", rough=0.4, emit=14.0), seg=16, ring=8)
    s.glow((lp.x - rt.x * 0.6, lp.y - rt.y * 0.6, 2.4), power=420.0, col=(1.0, 0.86, 0.62), r=0.3, name="lamp light")
    s.glow(tuple(W(rt, fh, 0.2, -1.4, 1.1)), power=120.0, col=(0.75, 0.84, 1.0), r=1.0, name="face fill")
    t0 = 0.6
    vp, vm = held(s, "vape_mod", [(0.0, show_), (0.4, show_), (t0 - 0.06, over), (t0, over), (t0 + 0.16, (0.3, 0.3, -0.3)), (1.0, (0.3, 0.3, -0.3))], height=0.45, name="vape pen", lead=0.9)
    vm.location.z += 0.06
    hv = s.hand_point("R", over, t0)
    v2 = s.real("vape_mod", at=(hv.x, hv.y, hv.z - 0.1), yaw=math.degrees(yc) + 80, height=0.45, name="falling vape")
    a = Vector((hv.x, hv.y, hv.z - 0.02)); b = Vector((hv.x, hv.y, top + 0.09))
    s.move(v2, [(0.0, a, None), (t0, a, None), (t0 + 0.07, b, None), (1.0, b, None)], by="hand")
    s.appear(v2, 0.0, show=False); s.appear(v2, t0)
    for o in [vm] + list(vm.children_recursive): s.appear(o, t0, show=False)
    caused(s, vp, vm, v2)
    s.act([(0.3, "look", s.hand_point("R", show_, 0.36), 0.6), (0.08, "face", "wry"), (0.44, "face", "neutral", 0.8), (0.5, "look", Vector((hp.x, hp.y, top)), 0.6), (0.86, "face", "worried", 1.0)])
    nm = ["street", "pavement", "lawn", "house", "street tree", "open trash cart", "cart bag", "street lamp", "vape pen", "falling vape", "debris"]
    s.touch = tuple(f"{a_}:{b_}" for a_ in nm for b_ in nm)
    s.happens("at the kerb in the evening under a street lamp, Data holds up a small purple box vape, then drops it into an open trash cart full of black bags",
              [vp, v2], 0.1, 0.95, moves=[vp, v2])
    s.push(0.0, 1.0, to=Vector((hp.x, hp.y, top)), k=0.12)
    return s.done()


# ============================================================ 4: the squeeze
def shot4():
    """FEELING: unease. TECHNIQUE: MEDIUM (0.22), a slow push to the vape. Blocking: the truck's blue hopper cut open
    to the lens, bags inside, the yellow packer blade standing at its open end; Data walks up to the blade from frame
    left. Performance: he puts both hands on the blade and shoves it into the bags himself; they squash against the
    far wall, and the vape among them swells, glows red and bursts into a jet of flame."""
    s = D.Shot(globals(), "cut_hopper_blade_battery_burst")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.12, height=0.22, face_v=0.36, cam_h=0.7, yaw=84)
    rt, fh, yc = basis(s)
    s.enter((-0.35, 0.0), t1=0.16)
    quad("yard floor", rt, fh, -40, 40, -10, 40, 0.0, conc("yard concrete", scale=1.6))
    sm = _mat("hopper blue", "#2F6FC2", rough=0.45, metal=0.3)
    bm_ = _mat("blade yellow", "#E2B21C", rough=0.45, metal=0.3)
    GR = (0.82, 0.2, -0.1)
    hpR = s.hand_point("R", GR, 0.33); hpL = s.hand_point("L", GR, 0.33); hm = (hpR + hpL) / 2
    hr, hf = Vector((hm.x, hm.y, 0)).dot(rt), Vector((hm.x, hm.y, 0)).dot(fh)
    PUSH = 0.75
    B0 = hr + 0.045; R1 = B0 + 1.75; F0, F1, H = hf - 0.42, hf + 0.42, 0.72
    slab("hopper wall right", rt, fh, yc, R1, R1 + 0.06, F0, F1, 0.0, H, sm)
    slab("hopper wall back", rt, fh, yc, B0 - 1.6, R1 + 0.06, F1, F1 + 0.06, 0.0, H + 1.5, sm)
    slab("hopper roof", rt, fh, yc, B0 - 1.6, R1 + 0.06, F1 - 0.5, F1 + 0.06, H + 1.44, H + 1.5, sm)
    slab("hopper floor", rt, fh, yc, B0 + 0.1, R1 + 0.06, F0 - 0.05, F1, 0.0, 0.012, sm)
    for k in range(-5, 6):
        slab(f"hopper rib {k}", rt, fh, yc, B0 + 0.05 + 0.3 * k, B0 + 0.11 + 0.3 * k, F1 - 0.03, F1, 0.012, H + 1.44, _mat("hopper rib", "#2559A0", rough=0.45, metal=0.3))
    for k, (r, f, h) in enumerate(((-3.0, 7.0, 8.0), (0.2, 8.5, 9.0), (3.6, 7.5, 8.5), (7.0, 7.0, 8.0))):
        s.real("oak" if k % 2 else "spruce", at=tuple(W(rt, fh, r, f)), yaw=31.0 * k, height=h, name=f"yard tree {k}")
    t0 = 0.34; t1 = 0.6; tb = 0.8
    blade = slab("packer blade", rt, fh, yc, B0, B0 + 0.07, F0 + 0.02, F1 - 0.02, 0.02, 0.53, bm_)
    s.shove(blade, (PUSH, 0.0), t0, t1, grip=GR)
    B1 = B0 + PUSH
    rnd = random.Random(9); bags = []
    for k in range(9):
        r_ = B0 + 0.3 + 0.15 * k; f_ = hf + (0.2 if k % 2 else -0.2)
        end_r = B1 + 0.2 + 0.085 * k
        z1 = 0.02 + (0.26 if k % 3 == 2 else 0.0)
        a_ = W(rt, fh, r_, f_, 0.02); b_ = W(rt, fh, end_r, f_, z1)
        b = s.real("garbage_bag", at=tuple(a_), yaw=rnd.uniform(0, 360), height=rnd.uniform(0.5, 0.66), name=f"hopper bag {k}")
        s.move(b, [(0.0, a_, None), (t0 + 0.04, a_, None), (t1, b_, None), (1.0, b_, None)], by="hand")
        sb = tuple(b.scale); _keyscale(s, b, [(0.0, sb), (t0 + 0.04, sb), (t1, (sb[0] * 0.74, sb[1] * 0.74, sb[2] * 1.12)), (1.0, (sb[0] * 0.74, sb[1] * 0.74, sb[2] * 1.12))])
        bags.append(b)
    v0 = W(rt, fh, B0 + 1.2, F0 + 0.0, 0.02); vp_ = W(rt, fh, R1 - 0.3, F0 + 0.0, 0.02)
    vape = s.real("battery_cell", at=tuple(v0), yaw=math.degrees(yc), height=0.6, name="squeezed vape battery")
    m0 = v0 - rt * 0.24; m1 = vp_ - rt * 0.24
    mod = s.real("vape_mod", at=tuple(m0), yaw=math.degrees(yc) + 20, height=0.5, name="squeezed vape body")
    s.move(mod, [(0.0, m0, None), (t0 + 0.04, m0, None), (t1, m1, None), (1.0, m1, None)], by="hand")
    s.move(vape, [(0.0, v0, None), (t0 + 0.04, v0, None), (t1, vp_, None), (1.0, vp_, None)], by="hand")
    sc = tuple(vape.scale)
    _keyscale(s, vape, [(0.0, sc), (t1, sc), (0.75, (sc[0] * 1.9, sc[1] * 1.9, sc[2] * 1.15)), (1.0, (sc[0] * 1.9, sc[1] * 1.9, sc[2] * 1.15))])
    s.glow((vp_.x - fh.x * 0.1, vp_.y - fh.y * 0.1, vp_.z + 0.02), power=500.0, col=(1.0, 0.25, 0.05), keys=[(0.0, 0.0), (t1, 0.0), (0.73, 1.0), (1.0, 1.4)], r=0.1, name="battery glow")
    FX.fire(base=(vp_.x, vp_.y, vp_.z), w=0.32, h=1.0, smoke=0.0, lean=(0.0, 0.0), seed=4.0, name="battery fire jet", brightness=15.0,
            keys=[(0.0, 0.0), (s.T(tb), 0.0), (s.T(tb + 0.05), 1.0), (s.T(1.0), 1.0)])
    FX.embers(origin=(vp_.x, vp_.y, vp_.z + 0.1), n=30, speed=3.0, cone=0.6, size=(0.006, 0.014), t0=s.T(tb), t1=s.T(1.0), period=0.7, seed=5, ground_z=0.0, wind=(0.0, 0.0), splats=0, name="battery sparks")
    print("FIRE from Data's last spot", round((Vector((vp_.x, vp_.y, 0)) - rt * PUSH).length, 2))
    caused(s, blade, vape, mod, *bags)
    s.act([(0.05, "face", "determined"), (t1 + 0.04, "look", vp_, 0.6), (0.68, "face", "worried", 1.0), (tb + 0.04, "face", "alarmed", 1.2)])
    nm = ["yard floor", "hopper", "yard tree", "packer", "hopper bag", "squeezed vape", "battery fire", "battery sparks", "debris"]
    s.touch = tuple(f"{a_}:{b_}" for a_ in nm for b_ in nm)
    s.happens("a garbage truck's blue steel hopper cut open to us, full of black bags with a purple vape and its blue battery cell among them; Data puts both hands on the yellow packer blade and shoves it into the bags, squashing them against the far wall; the battery cell swells, glows red and bursts into a jet of flame",
              [blade, vape] + bags[:2], 0.1, 0.95, moves=[blade, vape] + bags[:2])
    s.follow(0.5, t0, t1)
    return s.done()


# ============================================================ 5: five burnt trucks
def shot5():
    """FEELING: curiosity. TECHNIQUE: WIDE (0.16), an orbit along the row. Blocking: a hauler's yard, five burnt black
    trucks nose-on in a row behind, an orange battery drum at Data's hand, a dumpster beside. Performance: he drops a
    vape pen into the drum; a rat pops up on the dumpster and he starts."""
    s = D.Shot(globals(), "truck_yard_five_burnt_hulks")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.22, height=0.16, face_v=0.3, cam_h=0.7, yaw=30)
    rt, fh, yc = basis(s)
    s.enter((-0.5, 2.2), t1=0.46)
    FX.ground("gravel", area=(-30, 30, -12, 40), relief=0.04, seed=6, name="yard gravel")
    tp = []
    for k in range(5):
        q = W(rt, fh, -2.6 + 1.3 * k, 6.5 + 1.7 * k)
        t_ = s.real("garbage_truck", at=tuple(q), yaw=math.degrees(yc) + 62, name=f"burnt truck {k}")
        char(t_, patchy=True); tp.append(q)
    for k, (r, f, h) in enumerate(((-6.0, 13.0, 9.0), (-2.5, 14.0, 9.5), (1.5, 14.5, 9.0), (5.0, 14.0, 9.5), (9.0, 13.5, 9.0), (13.0, 13.0, 9.0))):
        s.real("oak" if k % 2 else "spruce", at=tuple(W(rt, fh, r, f)), yaw=31.0 * k, height=h, name=f"yard tree {k}")
    over = (0.5, 0.58, 0.0); show_ = (0.68, 0.4, 0.0)
    hp = s.hand_point("R", over, 0.58)
    DH = hp.z - 0.1
    red = _mat("battery box red", "#D8281C", rough=0.4)
    h2 = Vector((hp.x, hp.y, 0)); br, bf = h2.dot(rt) + 0.15, h2.dot(fh) + 0.02
    bc = W(rt, fh, br, bf)
    slab("battery box", rt, fh, yc, br - 0.17, br + 0.17, bf - 0.17, bf + 0.17, 0.0, DH, red, bev=0.01)
    K.box("battery box slot", (hp.x, hp.y, DH + 0.003), (0.16, 0.16, 0.006), _mat("slot dark", "#111111", rough=0.9), bev=0.0)
    ink = _mat("box white", "#FFFFFF", rough=0.5, emit=0.3)
    fq = bc - fh * 0.173
    K.text("battery box word 1", "BATTERIES", (fq.x, fq.y, DH * 0.6), 0.062, (RAD(90), 0, yc), ink, extrude=0.002)
    K.text("battery box word 2", "ONLY", (fq.x, fq.y, DH * 0.3), 0.1, (RAD(90), 0, yc), ink, extrude=0.002)
    t0 = 0.74
    vp, vm = held(s, "vape_mod", [(0.56, (0.3, 0.3, -0.3)), (0.64, show_), (t0 - 0.06, over), (t0, over), (1.0, over)], height=0.45, name="vape pen", lead=0.9)
    vm.location.z += 0.06
    for o in [vm] + list(vm.children_recursive): s.appear(o, 0.0, show=False); s.appear(o, 0.56)
    hv = s.hand_point("R", over, t0)
    v2 = s.real("vape_mod", at=(hv.x, hv.y, hv.z - 0.1), yaw=math.degrees(yc) + 80, height=0.45, name="falling vape")
    a = Vector((hv.x, hv.y, hv.z - 0.02)); b = Vector((hv.x, hv.y, DH - 0.05))
    s.move(v2, [(0.0, a, None), (t0, a, None), (t0 + 0.06, b, None), (1.0, b, None)], by="hand")
    s.appear(v2, 0.0, show=False); s.appear(v2, t0); s.appear(v2, t0 + 0.06, show=False)
    for o in [vm] + list(vm.children_recursive): s.appear(o, t0, show=False)
    caused(s, vp, vm, v2)
    s.act([(0.07, "face", "determined"), (0.6, "look", s.hand_point("R", show_, 0.62), 0.5), (0.68, "look", Vector((hp.x, hp.y, DH)), 0.5), (t0 + 0.1, "face", "pleased", 1.0), (0.85, "look", "lens", 1.0)])
    nm = ["yard gravel", "burnt truck", "yard tree", "battery box", "vape pen", "falling vape", "debris"]
    s.touch = tuple(f"{a_}:{b_}" for a_ in nm for b_ in nm)
    s.happens("in a hauler's gravel yard five burnt black garbage trucks stand in a row; Data holds up a purple box vape and drops it into a red box marked BATTERIES ONLY",
              [vp, v2], 0.1, 0.95, moves=[vp, v2])
    s.push(0.0, 1.0, to=Vector((hp.x, hp.y, DH * 0.7)), k=0.4)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
