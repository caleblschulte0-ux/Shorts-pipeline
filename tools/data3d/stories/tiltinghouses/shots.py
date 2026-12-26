"""Why houses in Alaska are sinking into the ground (Wilson Twitchell's house, Kasigluk; NPR 2024). Built on the 12-25
defaults (the opening is its own shot, real water, heaps with a body, an in-frame recoil). The rule this story is
staged by: in EVERY shot the event is done by Data's own two hands, medium-close, and the thing he works changes."""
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
    quad("street", rt, fh, -40, 40, 0.88, 6.22, -0.07, asphalt())   # BELOW the kerbs: a street laid above its pavement left an open black seam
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
    m = FX.ph_mat("rust_coarse_01", scale=1.2, name="burnt shell", tint="#3A2C26" if patchy else "#4A3328", bump=1.5) if FX.have("rust_coarse_01") else _mat("burnt shell", "#2A1E18", rough=0.95)
    tyre = _mat("burnt tyre", "#0C0B0A", rough=0.98)
    for c in root.children_recursive:
        if c.type != 'MESH': continue
        low = c.name.lower()
        nmesh = getattr(char, "_n", 0); char._n = nmesh + 1
        if patchy and nmesh % 3 == 0: continue                                  # some panels keep their paint: still the company's truck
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





POLLEN = FX.POLLEN
GREEN = "#C4E08E"


def pollm(name="pollen yellow"):
    """the pollen itself, heaped: two yellows broken by noise, matt"""
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = K.mat(name, "#D9C02A", rough=0.95)
    nt = m.node_tree; bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 38.0; nz.inputs["Detail"].default_value = 6.0
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.35; rp.color_ramp.elements[0].color = (*K.lin("#B79A1C"), 1)
    rp.color_ramp.elements[1].position = 0.7; rp.color_ramp.elements[1].color = (*K.lin("#E9D548"), 1)
    nt.links.new(nz.outputs["Fac"], rp.inputs["Fac"]); nt.links.new(rp.outputs["Color"], bs.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], bs.inputs["Normal"])
    return m


GROUNDS = ("street", "pavement", "lawn", "garden lawn")


def coat(s, lo=0.55, ground=1.12, only=None, skip=()):
    """pollen lies on everything that faces up: every mesh in the scene but Data wears it (lo: higher coats less)"""
    arm = s.data.arm; mine = {arm} | set(arm.children_recursive)
    for o in list(bpy.data.objects):
        if o.type != 'MESH' or o in mine or any(m.type == 'ARMATURE' for m in o.modifiers): continue
        if only and not any(k in o.name for k in only): continue
        if any(k in o.name for k in skip) or 'dust' in o.name or 'parked car' in o.name: continue
        for sl in o.material_slots:
            m0 = sl.material
            if m0 is None or not m0.use_nodes or " coated " in m0.name or m0.name.startswith("pollen"): continue
            g = any(k in o.name for k in GROUNDS)
            sl.link = 'OBJECT'; sl.material = FX._snowed(m0, col=POLLEN, lo=(ground + 0.2 if 'lawn' in o.name else ground) if g else (0.85 if 'car' in o.name else lo), lie=2.2 if g else None)


def puff(s, p, t, w=1.6, h=2.0, dur=3.0, dens=1.6, seed=0.0, name="pollen cloud", lean=(0.3, 0.0)):
    d = FX.dust_puff(tuple(p), w=w, h=h, t0=s.T(t), dur=dur, col=(0.8, 0.62, 0.06), dens=dens * 1.6, seed=seed, lean=lean, name=name)
    for o in d["objects"]: o.visible_shadow = False; o.visible_diffuse = False
    return d


def haze(s, p, t0, t1=None, w=1.8, h=2.6, lean=(2.4, 0.3), dens=2.0, seed=0.0, name="pollen smoke"):
    """pollen pouring off a thing like smoke: a yellow column that comes up at t0 and keeps pouring (to t1 or the end)"""
    a = s.T(t0); keys = [(s.T(0.0), 0.0), (a, 0.0), (a + 0.7, 1.0)] + ([(s.T(t1), 1.0), (s.T(t1) + 1.2, 0.0)] if t1 else [(s.T(1.0), 0.9)])
    d = FX.smoke_column(base=tuple(p), w=w, h=h, lean=lean, col=(0.8, 0.62, 0.06), dens=dens, seed=seed, keys=keys, rise=0.9, name=name)
    for o in d["objects"]: o.visible_shadow = False; o.visible_diffuse = False
    return d


def span(o, ax):
    bpy.context.view_layer.update()
    vs = [(x.matrix_world @ Vector(c)).dot(ax) for x in [o] + list(o.children_recursive) if x.type == 'MESH' for c in x.bound_box]
    return (max(vs) - min(vs)) if vs else 0.5


def garden(s, rt, fh, yc, f=5.2, r0=-6.0, r1=8.0, things=()):
    """a back garden behind him: a picket fence across it and the things people leave on a lawn"""
    first = s.real("picket", at=tuple(W(rt, fh, r0, f)), yaw=math.degrees(yc), height=1.1, name="garden fence 0")
    wd = max(0.3, span(first, rt)); k = 1; r = r0 + wd
    while r < r1 and k < 40:
        s.real("picket", at=tuple(W(rt, fh, r, f)), yaw=math.degrees(yc), height=1.1, name=f"garden fence {k}"); r += wd; k += 1
    for k, (kind, r, ff, h, yw) in enumerate(things):
        s.real(kind, at=tuple(W(rt, fh, r, ff)), yaw=math.degrees(yc) + yw, height=h, name=f"garden {kind} {k}")


def tips(o, n, rt, lo=0.14, hi=0.5, seed=0, near=0.25, far_=1.4, fh=None):
    """n points out on the branches of a scanned tree, on its frame-right side: where what it sheds leaves from"""
    bpy.context.view_layer.update(); rnd = random.Random(seed); pts = []
    for x in [o] + list(o.children_recursive):
        if x.type != 'MESH': continue
        vs = x.data.vertices; M = x.matrix_world
        for k in range(0, len(vs), max(1, len(vs) // 4000)): pts.append(M @ vs[k].co)
    if not pts: return [o.matrix_world.translation.copy()]
    zs = [q.z for q in pts]; z0, z1 = min(zs), max(zs); c = o.matrix_world.translation
    far = sorted([q for q in pts if z0 + (z1 - z0) * lo <= q.z <= z0 + (z1 - z0) * hi and near < (q - c).dot(rt) < far_ and (fh is None or -0.25 < (q - c).dot(fh) < 1.2)],
                 key=lambda q: -(Vector((q.x - c.x, q.y - c.y, 0)).length))[:max(n * 12, 40)]
    out = []
    for q in far:
        if all((q - r_).length > 0.3 for r_ in out): out.append(q)
        if len(out) >= n: break
    return out or [c + Vector((0, 0, (z0 + z1) / 2))]


def frames(s):
    return range(D._F(s.T(0.0)), D._F(s.T(1.0)) + 1)


def cars(s, rt, fh, yc, spots, name="parked car"):
    out = []
    for k, (r, f, pk) in enumerate(spots):
        c = s.real("car", at=tuple(W(rt, fh, r, f)), yaw=math.degrees(yc), pick=pk, name=f"{name} {k}"); out.append(c)
        FX.coating(f"{name} pollen dust coat {k}", c, thick=0.03, step=0.05, seed=k)
    return out


# ============================================================ 1: the yellow morning

TUNDRA = "#7C7358"                # wet summer tundra soil
POOL = "#3B4A44"                  # meltwater: dark, clear, peaty


def tundra(s, rt, fh, yc, seed=0, sink=None, sr=1.6, sd=0.22, trees=True, name="tundra ground", cut=None):
    """the village ground: wet, lumpy tundra soil, a hollow where it has slumped (`sink`, a world point), leaning
    spruces behind (the drunken forest: every one tipped its own way)"""
    def z(x, y):
        h = 0.05 * FX.fbm(x * 0.6, y * 0.6, seed) + 0.1 * FX.fbm(x * 0.17 + 2.0, y * 0.17 - 4.0, seed + 1)
        if sink is not None: h -= sd * math.exp(-((x - sink.x) ** 2 + (y - sink.y) ** 2) / (2 * sr * sr))
        return cut(x, y, top=h) if cut is not None else h
    FX.ground("mud", area=(-34, 34, -34, 34), zfn=z, seed=seed, step=0.16 if cut is not None else 0.2, name=name, tint=TUNDRA)
    if trees:
        rnd = random.Random(seed * 17 + 3)
        for k, (r, f, h) in enumerate(((-7.5, 9.0, 5.5), (-4.0, 12.5, 6.5), (6.5, 10.0, 6.0), (10.5, 13.0, 7.0), (-11.5, 14.0, 7.0), (2.0, 15.5, 6.5), (14.0, 9.5, 5.0))):
            q = W(rt, fh, r, f)
            t = s.real("spruce", at=(q.x, q.y, z(q.x, q.y) - 0.15), yaw=rnd.uniform(0, 360), height=h, name=f"drunken spruce {k}")
            t.rotation_mode = 'XYZ'; e = t.rotation_euler; t.rotation_euler = (e.x + RAD(rnd.uniform(-16, 16)), e.y + RAD(rnd.uniform(-16, 16)), e.z)
    return z


def meltwater(s, centre, keys, r=7.0, name="meltwater pool"):
    """a pool that RISES: a level sheet of real water (FX.water) keyed up through the hollow the ground has slumped
    into, so its shore is wherever the ground meets it and it spreads as it rises. keys [(share, level z)]."""
    w = FX.water(area=(centre.x - r, centre.x + r, centre.y - r, centre.y + r), z=0.0, col=POOL, wave=0.06, drift=(0.02, 0.01), name=name, swell=0.012, foam=0.15)["water"]
    for t_, lv in keys:
        w.location.z = lv; w.keyframe_insert("location", frame=D._F(s.T(t_)))
    caused(s, w, bpy.data.objects.get(name + " wave drift"))        # the thaw moves it, not a hand
    return w


def tipped(s, house, pivot, keys, name="house tip"):
    """the house goes down by one corner: it turns about `pivot` (a world point on the ground at its low side) by
    keys [(share, degrees about the lens's depth axis, metres sunk)]"""
    e = _E(name, loc=tuple(pivot)); bpy.context.view_layer.update()
    house.parent = e; house.matrix_parent_inverse = e.matrix_world.inverted()
    e.rotation_mode = 'XYZ'
    fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    for t, deg, dz in keys:
        e.rotation_euler = tuple(fh * RAD(deg)); e.location = (pivot.x, pivot.y, pivot.z - dz)
        e.keyframe_insert("rotation_euler", frame=D._F(s.T(t))); e.keyframe_insert("location", frame=D._F(s.T(t)))
    caused(s, e, house)                                              # the ground gives way under it
    return e


# ============================================================ 1: the house is going down, one side first
def shot1():
    """FEELING: dread. TECHNIQUE: MEDIUM (0.3), the house fills the frame behind him. Blocking: the low corner of the
    grey wooden house, a pool of meltwater at its foot. Performance: both hands on the wall, he shoves against it
    and it keeps going down; the pool spreads round his boots; he is driven back a step."""
    s = D.Shot(globals(), "tundra_house_sinking_corner_braced")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.3, height=0.3, yaw=42)
    rt, fh, yc = basis(s)
    s.enter((-0.3, 0.0), t1=0.2)
    grip = (0.82, 0.3, -0.05)
    hm = s._hands_mid(grip, 0.12); f = Vector(s.data.forward()); f = Vector((f[0], f[1], 0)).normalized()
    house = s.real("house", at=(0, 0, 0), yaw=math.degrees(yc), pick=0, height=3.4, name="twitchell house")
    cs = s._extent(house); near = min(c.dot(f) for c in cs); cen = sum(cs, Vector()) / len(cs)
    side = Vector((-f.y, f.x, 0)); lo = min(c.dot(fh) for c in cs)
    # its wall stands where his hands end; it is set back so its near face is just behind him in depth
    shift = f * (hm.dot(f) + 0.06 - near) + fh * (Vector((hm.x, hm.y, 0)).dot(fh) + 0.25 - lo)
    house.location = Vector(house.location) + Vector((shift.x, shift.y, 0)); bpy.context.view_layer.update()
    piv = Vector((hm.x, hm.y, 0.0)) + f * 0.1
    hollow = piv + f * 1.2 + fh * 0.3                                 # the ground has slumped UNDER the house, just past his boots
    z = tundra(s, rt, fh, yc, seed=3, sink=hollow, sr=1.25, sd=0.4)
    tipped(s, house, piv, [(0.0, -7.0, 0.3), (0.45, -10.0, 0.45), (1.0, -15.0, 0.7)])
    s.lean(house, 0.38, 0.52, grip=grip, step=0.03, place=False)
    pool = meltwater(s, hollow, [(0.0, -0.2), (0.5, -0.12), (1.0, -0.045)])
    caused(s, house, pool)
    s.subject(piv + Vector((0, 0, 0.5)), 2.0)
    s.act([(0.0, "face", "determined"), (0.55, "face", "alarmed", 1.5)])
    nm = ["tundra ground", "twitchell house", "house tip", "meltwater pool", "drunken spruce", "ground", "Data"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on wet tundra Data shoves with both hands against the wall of a grey wooden house that is tipped to one side, and the house keeps sinking lower on that side into a spreading pool of dark meltwater at his feet",
              [house], 0.1, 0.95, moves=[house])
    return s.done()


# ============================================================ 2: the kitchen window is down at knee height
def shot2():
    """FEELING: unease. TECHNIQUE: MEDIUM (0.3), mirrored from shot 1: the house on the left, sunk to its window sill.
    Performance: he carries a pail of the water out past the kitchen window, which is level with his knees."""
    s = D.Shot(globals(), "kitchen_window_at_knee_height")
    s.sky("day", sun_az=-30, strength=1.0)
    s.hero(u=0.62, height=0.16, yaw=-50)
    rt, fh, yc = basis(s)
    hq = W(rt, fh, -0.75, 2.3)
    house = s.real("house", at=(hq.x, hq.y, 0.0), yaw=math.degrees(yc) + 18, pick=0, height=3.4, name="twitchell house")
    piv = W(rt, fh, -0.3, 1.3)
    z = tundra(s, rt, fh, yc, seed=8, sink=hq, sr=1.5, sd=0.4)
    tipped(s, house, piv, [(0.0, 6.0, 0.6), (1.0, 8.0, 0.72)])
    meltwater(s, hq, [(0.0, -0.1), (1.0, -0.06)])
    pail = s.real("pail", at=(0, 0, 0.3), yaw=0, height=0.27, name="bailing pail")
    s.haul(pail, (-0.3, -0.12), 0.16, 0.7)
    s.subject(piv + Vector((0, 0, 0.35)), 2.0)
    s.act([(0.0, "face", "worried"), (0.75, "look", piv + Vector((0, 0, 0.3)))])
    nm = ["tundra ground", "twitchell house", "house tip", "meltwater pool", "drunken spruce", "bailing pail", "ground", "Data"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("beside a grey wooden house that has sunk so deep into wet tundra that its window is level with his knees, Data carries a pail of water in both hands away from the house through a pool of dark meltwater",
              [pail], 0.1, 0.95, moves=[pail])
    return s.done()


# ============================================================ 3: the ground was frozen hard as rock
def shot3():
    """FEELING: curiosity. TECHNIQUE: MEDIUM-WIDE (0.2) against a CROSS-SECTION: the ground cut open behind him, dark
    soil packed with blue-white ice. Performance: he drives a steel rod down with his hand and it stops dead."""
    s = D.Shot(globals(), "frozen_ground_cut_rod_stops_dead")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.36, height=0.22, yaw=35)
    rt, fh, yc = basis(s)
    s.enter((-0.35, 0.0), t1=0.14)
    H = 2.3
    ice = [s.real("ice_seracs", at=(60 + 3 * k, 60, 0), yaw=70 * k, height=0.5 + 0.1 * k, name=f"buried ice proto {k}") for k in range(3)]
    cut = FX.cutaway(ice, rt, fh, f0=1.1, H=H, width=12.0, n=340, cover=0.3, seed=5, name="frozen ground ice", rise=True)
    tundra(s, rt, fh, yc, seed=11, trees=False, cut=cut["zfn"])
    rod = K.cyl("steel probe rod", (0, 0, 0.5), 0.02, 0.9, steel("probe rod steel"), v=14)
    s.lever(rod, 0.34, throw=0.07)
    bpy.context.view_layer.update(); foot = Vector((rod.location.x, rod.location.y, 0.0))
    FX.billow("frost dust", [tuple(foot + Vector((0, 0, 0.03)))], (0.0, 0.0, 0.3), D._F(s.T(0.36)), D._F(s.T(0.6)), n=10, size=0.04, life=26,
              col=(0.9, 0.93, 0.96), rise=0.2, spread=0.1, seed=4, grow=1.8, dense=0.6)
    caused(s, rod)
    s.subject(cut["P"](0.4, 1.2), 2.0)
    s.act([(0.05, "face", "determined"), (0.46, "face", "surprised", 1.2)])
    nm = ["tundra ground", "frozen ground ice", "buried ice", "steel probe rod", "frost dust", "cutaway", "ground", "Data"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in front of ground cut open in cross-section, a wall of blue-white ice under a cap of dark soil, Data drives a steel rod down into the ground with his hand and it stops dead with a puff of frost",
              [rod], 0.1, 0.95, moves=[rod])
    return s.done()


# ============================================================ 4: it thaws, the ice drains off, and what is left is mush
def shot4():
    """FEELING: unease. TECHNIQUE: CLOSE (0.42). Blocking: a sunny bank, the cut ground far behind. Performance: he
    carries a block of the frozen ground in both arms; it shrinks as he walks and water pools where it drips."""
    s = D.Shot(globals(), "thawed_block_slumps_in_his_arms")
    s.sky("day", sun_az=40, strength=1.25)
    s.hero(u=0.3, height=0.42, yaw=60)
    rt, fh, yc = basis(s)
    hollow = W(rt, fh, 0.2, -0.45)
    z = tundra(s, rt, fh, yc, seed=14, sink=hollow, sr=0.5, sd=0.2)
    blk = s.real("ice_seracs", at=(0, 0, 0.3), yaw=30, height=0.2, name="frozen block")
    s.haul(blk, (0.3, 0.0), 0.15, 0.62)
    sc0 = tuple(blk.scale)
    for t_, k in ((0.0, 1.0), (0.2, 1.0), (0.62, 0.62), (1.0, 0.4)):
        blk.scale = tuple(v * k for v in sc0); blk.keyframe_insert("scale", frame=D._F(s.T(t_)))
    drip = meltwater(s, hollow, [(0.0, -0.3), (0.25, -0.3), (0.62, -0.13), (1.0, -0.06)], r=3.0)
    caused(s, blk, drip)
    s.act([(0.05, "face", "determined"), (0.66, "face", "surprised", 1.2)])
    nm = ["tundra ground", "frozen block", "meltwater pool", "drunken spruce", "ground", "Data"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on sunny tundra Data carries a block of ice-filled frozen ground in both arms; it shrinks away as he walks and a pool of dark water spreads on the ground under it",
              [blk], 0.1, 0.95, moves=[blk])
    return s.done()


# ============================================================ 5: so the jack sinks too
def shot5():
    """FEELING: frustration. TECHNIQUE: CLOSE (0.42) under the low corner. Performance: he pumps the jack's handle
    down; the house does not rise, the jack goes down into the mud and brown water wells up round it."""
    s = D.Shot(globals(), "house_corner_jack_sinks_in_mud")
    s.sky("day", sun_az=-110, strength=1.05)
    s.hero(u=0.27, height=0.3, yaw=42)
    rt, fh, yc = basis(s)
    s.enter((-0.3, 0.1), t1=0.12)
    lev = K.cyl("jack handle", (0, 0, 0.5), 0.013, 0.34, steel("jack handle steel"), rot=(0, RAD(90), math.atan2(rt.y, rt.x)), v=14)
    s.lever(lev, 0.3, throw=0.13)
    bpy.context.view_layer.update(); f = Vector(s.data.forward()); f = Vector((f[0], f[1], 0)).normalized()
    f = Vector((rt.x, rt.y, 0)).normalized()
    jq = Vector((lev.location.x, lev.location.y, 0.0)) + f * 0.2
    jack = s.real("bottle_jack", at=(jq.x, jq.y, 0.0), yaw=math.degrees(yc) + 30, height=1.0, name="bottle jack")
    house = s.real("house", at=(0, 0, 0), yaw=math.degrees(yc) - 12, pick=0, height=3.4, name="twitchell house")
    cs = s._extent(house); near = min(c.dot(f) for c in cs); lo = min(c.dot(fh) for c in cs)
    shift = f * (jq.dot(f) + 0.1 - near) + fh * (jq.dot(fh) + 0.05 - lo)
    house.location = Vector(house.location) + Vector((shift.x, shift.y, 0)); bpy.context.view_layer.update()
    hollow = jq + f * 1.0 - fh * 0.2
    z = tundra(s, rt, fh, yc, seed=21, sink=hollow, sr=0.7, sd=0.4)
    tipped(s, house, jq + f * 0.1, [(0.0, -9.0, 0.5), (0.34, -9.0, 0.5), (1.0, -13.0, 0.72)])
    j0 = Vector(jack.location)
    for t_, dz in ((0.0, 0.0), (0.34, 0.0), (0.7, 0.1), (1.0, 0.17)):
        jack.location = (j0.x, j0.y, j0.z - dz); jack.keyframe_insert("location", frame=D._F(s.T(t_)))
    mud = meltwater(s, hollow, [(0.0, -0.32), (0.34, -0.3), (1.0, -0.13)], r=4.0)
    caused(s, lev, jack, mud, house)
    s.subject(jq + Vector((0, 0, 0.2)), 2.0)
    s.act([(0.05, "face", "determined"), (0.6, "face", "alarmed", 1.5)])
    nm = ["tundra ground", "twitchell house", "house tip", "meltwater pool", "drunken spruce", "bottle jack", "jack handle", "ground", "Data"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("under the low corner of a tipped grey wooden house on wet tundra, Data pumps the handle of a red bottle jack down with his hand; the house does not rise, the jack sinks into the ground and brown water wells up around it",
              [lev, jack], 0.1, 0.95, moves=[lev, jack])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
