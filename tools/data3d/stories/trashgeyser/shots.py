"""Why a landfill erupted like a volcano (Chiquita Canyon, November 2026). Built on the 12-21 defaults: the film lens,
scanned things under his hands, volume smoke, captions kept off the subject. Every beat is a hands-on verb."""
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
BROWN = (0.36, 0.27, 0.15)       # landfill gas carrying dirt and rot
STEAM = (0.86, 0.87, 0.88)
DUMP = "#8A8174"                 # the soil cover over the garbage


def dump(s, rt, fh, yc, seed=0, bags=(), things=(), name="dump cover", pit=None, n=18, cut=None):
    """the top of the covered garbage hill: a grey-brown soil cover that heaves into mounds away from where he stands,
    garbage bags breaking through it everywhere, and the crew's own machines (each a scanned model). pit: a world
    point where the cover is dug open."""
    def z(x, y):
        d = math.hypot(x, y); k = max(0.0, min(1.0, (d - 1.6) / 6.0)); k = k * k * (3 - 2 * k)
        h = 0.05 * FX.fbm(x * 0.5, y * 0.5, seed) + k * (0.15 + 0.7 * FX.fbm(x * 0.13 + 3.0, y * 0.13 - 5.0, seed + 1))
        if pit is not None: h -= 0.55 * math.exp(-((x - pit.x) ** 2 + (y - pit.y) ** 2) / (2 * 0.3 ** 2))
        return cut(x, y, top=h) if cut is not None else h
    FX.ground("mud", area=(-34, 34, -34, 34), zfn=z, seed=seed, step=0.16 if (pit is not None or cut is not None) else 0.22, name=name, tint=DUMP)
    rnd = random.Random(seed * 31 + 7); spots = list(bags)
    for _ in range(6):
        spots.append((rnd.uniform(-7.0, 9.0), rnd.uniform(1.6, 13.0), rnd.uniform(0.5, 0.9), rnd.uniform(0, 360)))
    for k, (r, f, h, yw) in enumerate(spots):
        q = W(rt, fh, r, f)
        s.real("garbage_bag", at=(q.x, q.y, z(q.x, q.y) - h * 0.25), yaw=yw, height=h, name=f"dump bag {k}")
    protos = trash(s, rt, fh, h=0.75, tag="heap")
    mm = -1 if seed % 2 else 1
    for k, (r, f, rad, hh, cnt) in enumerate(((-3.0 * mm, 4.6, 1.5, 1.3, 46), (2.6 * mm, 5.4, 1.9, 1.7, 60), (-6.5 * mm, 7.5, 2.4, 2.4, 80),
                                             (7.0 * mm, 8.0, 2.6, 2.6, 80), (0.0, 9.5, 3.0, 2.8, 90))):
        q = W(rt, fh, r, f)
        if pit is not None and (q - pit).length < rad + 0.8: continue
        FX.heap(protos, (q.x, q.y), n=cnt, radius=rad, height=hh, seed=seed * 13 + k, name=f"dump bag heap {k}", zfn=z)
    m = -1 if seed % 2 else 1                       # the crew's camp stands behind him, mirrored from shot to shot
    camp = [("garbage_truck", -5.0 * m, 5.6, 3.4, 20 * m), ("excavator", 5.2 * m, 5.0, 3.2, -30 * m), ("dumpster", -0.6 * m, 6.6, 1.5, 0),
            ("pickup", 9.5 * m, 6.5, 1.7, 70), ("trash_cart", 1.6 * m, 2.8, 0.9, 40)]
    have = {t[0] for t in things}
    for k, (kind, r, f, h, yw) in enumerate(list(things) + [c for c in camp if c[0] not in have or c[0] in ("dumpster", "hesco")]):
        q = W(rt, fh, r, f)
        s.real(kind, at=(q.x, q.y, z(q.x, q.y) - 0.05), yaw=math.degrees(yc) + yw, height=h, name=f"dump {kind} {k}")
    return z


JUNK = (("garbage_bag", 1.0), ("sack", 0.9), ("trash_bin", 1.25), ("bucket", 0.6), ("garbage_bag", 0.8), ("pedestal_fan", 1.3),
        ("watering_can", 0.6), ("pail", 0.55), ("glass_bottle", 0.5), ("kettle", 0.5))


def trash(s, rt, fh, h=0.7, tag="trash"):
    """scanned garbage to copy (FX.heap, FX.fling, FX.cutaway): bags, bins, buckets, a fan, bottles... parked out of
    sight behind the lens (the look, 2026-12-21: "the same black and tan bin bags are the only garbage in every shot")"""
    out = []
    for k, (kind, kh) in enumerate(JUNK):
        o = s.real(kind, at=tuple(W(rt, fh, 3.0 * k, -60.0, -8.0)), yaw=37 * k, height=h * kh, name=f"{tag} {kind} proto {k}")
        bpy.context.view_layer.update(); w = max(span(o, rt), span(o, fh))
        if w > 2.2 * h * kh:                                 # a scan that is flat and wide came in huge when sized by its height
            o.scale = tuple(v * 2.2 * h * kh / w for v in o.scale)
        out.append(o)
    return out


def hill(rt, fh, r, f, h=11.0, w=9.0, name="dump hill"):
    """the garbage hill seen from below: a real mound of covered ground behind the houses"""
    c = W(rt, fh, r, f)
    def z(x, y): return h * math.exp(-((x - c.x) ** 2 + (y - c.y) ** 2) / (2 * w * w)) - 0.4
    FX.ground("gravel", area=(c.x - 3 * w, c.x + 3 * w, c.y - 3 * w, c.y + 3 * w), zfn=z, seed=3, step=0.6, name=name, tint=DUMP)
    return Vector((c.x, c.y, h - 0.4))


def geyser(s, name, p, t0, t1, lean, size=0.3, n=60, up=3.0, seed=0, life=60, col=None):
    """the hill letting go: brown gas blasting UP out of one hole, the way the crew's drill let it out"""
    return FX.billow(name, [tuple(p)], tuple(Vector(lean) + Vector((0, 0, up))), D._F(s.T(t0)), D._F(s.T(t1)), n=n, size=size, life=life,
                     col=col or BROWN, rise=up * 0.4, spread=size * 1.2, seed=seed, grow=2.6)


# ============================================================ 1: the hill erupts over his street
def shot1():
    """FEELING: dread. TECHNIQUE: WIDE (0.16), the lens trucks with him. Blocking: his street under the garbage hill, a
    pickup at the kerb. Performance: he carries a full sack to the pickup while the hill blows behind the houses."""
    s = D.Shot(globals(), "street_below_dump_sack_to_pickup")
    s.sky("day", sun_az=-140, strength=1.0)
    s.hero(u=0.25, height=0.16, yaw=70)
    rt, fh, yc = basis(s)
    suburb(s, rt, fh, yc, houses=0, seed=2)
    for k, (r_, pk) in enumerate(((-9.0, 0), (11.0, 2))):               # the houses stand ASIDE: the hill is the picture
        s.real("house", at=tuple(W(rt, fh, r_, 13.0, 0.0)), yaw=math.degrees(yc), pick=pk, name=f"house {k}")
    HH, HW = 2.7, 5.0                                   # the vent sits BELOW the hook title: the title covered where the plume leaves the hill
    top = hill(rt, fh, 1.0, 24.0, h=HH, w=HW)
    s.far_clear = [(top.x, top.y, 22.0)]
    big = trash(s, rt, fh, h=1.5, tag="hill")
    hz = lambda x, y: HH * math.exp(-((x - top.x) ** 2 + (y - top.y) ** 2) / (2 * HW * HW)) - 0.4
    FX.heap(big, (top.x, top.y), n=420, radius=9.0, height=0.8, seed=4, name="dump hill garbage heap", zfn=hz, core=None)
    geyser(s, "dump gas smoke geyser", top, -0.6, 0.99, rt * 1.6, size=0.7, n=190, up=9.0, seed=1, life=85, col=(0.2, 0.15, 0.11))
    FX.fling(big, top, -45, D._F(s.T(0.95)), n=110, up=(3.0, 7.0), out=(1.0, 5.0), size=(1.4, 2.4), flight=(40, 64), seed=2, name="debris hill trash")
    s.real("pickup", at=tuple(W(rt, fh, 2.2, 0.2)), yaw=math.degrees(yc) + 90, height=1.5, name="his pickup")
    # the blast MOVES him (preview judge 2026-12-26: "Data walks a small bag toward a pickup with no visible reaction
    # to the eruption behind him"): he is walking to his truck with free hands, spins to the hill and is driven back
    s.enter((-0.4, 0.0), t1=0.14)
    s.subject(top, 2.0)
    s.act([(0.0, "face", "worried"), (0.16, "turn", 15), (0.3, "recoil", (0.05, -0.32)), (0.34, "look", top)])
    nm = ["street", "pavement", "lawn", "house", "street tree", "dump hill", "dump gas smoke", "debris", "trash", "hill", "his pickup", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a street of houses under a garbage hill, Data walks to his pickup truck, spins round and is thrown back on his heels as a brown geyser of gas and garbage blasts from the top of the hill behind the houses",
              [], 0.1, 0.95)
    return s.done()


# ============================================================ 2: the hill under their boots is hot
def shot2():
    """FEELING: unease. TECHNIQUE: MEDIUM-CLOSE (0.3). Blocking: the flat top of the covered dump, the crew's rig and
    truck behind. Performance: he drives a tall thermometer into the cover and steam bursts out of the ground."""
    s = D.Shot(globals(), "dump_hilltop_thermometer_steam")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.35, height=0.42, yaw=35)
    rt, fh, yc = basis(s)
    s.enter((0.15, 0.6), t1=0.16)                       # he comes up out of the depth of the shot, toward the lens
    dump(s, rt, fh, yc, seed=1, bags=((-1.6, 2.2, 0.6, 20), (1.9, 3.0, 0.7, 110), (-0.6, 4.4, 0.6, 60), (3.2, 1.8, 0.5, 200)),
         things=(("drill_rig", 0.85, 4.6, 3.6, -20), ("firefighter", -1.15, 2.7, 1.0, 150), ("farmer", -1.75, 3.3, 1.0, 200), ("trap_gate", -2.6, 4.4, 1.3, 10)))   # the whole rig in frame, the crew seen
    # the rig is WORKING: its drill string turns down into the cover and throws up dirt where it bites
    rig = next(o for o in bpy.data.objects if o.name.startswith("dump drill_rig"))
    bpy.context.view_layer.update(); rq = rig.matrix_world.translation; dq = Vector((rq.x, rq.y, 0)) - rt * 0.55 - fh * 0.35
    bit = K.cyl("drill string", (dq.x, dq.y, 1.7), 0.045, 2.6, steel("drill string steel"), v=18)
    s.move(bit, [(0.0, Vector((dq.x, dq.y, 1.75)), None), (0.12, Vector((dq.x, dq.y, 1.75)), None), (0.9, Vector((dq.x, dq.y, 0.75)), None), (1.0, Vector((dq.x, dq.y, 0.75)), None)], by="machine")
    FX.billow("drill dirt dust", [(dq.x, dq.y, 0.06)], tuple(-rt * 0.25 + Vector((0, 0, 0.35))), D._F(s.T(0.14)), D._F(s.T(0.95)), n=18, size=0.05, life=30,
              col=(0.42, 0.36, 0.28), rise=0.25, spread=0.12, seed=9, grow=2.0)
    th = s.real("thermometer", at=(0, 0, 0.3), yaw=math.degrees(yc), height=1.0, name="probe thermometer")
    s.lever(th, 0.36, throw=0.16)
    bpy.context.view_layer.update(); s.sc.frame_set(1)
    foot = Vector((th.matrix_world.translation.x, th.matrix_world.translation.y, 0.02))
    FX.billow("ground steam smoke", [tuple(foot + rt * a + fh * b) for a, b in ((0.0, 0.0), (0.18, 0.1), (-0.15, 0.12), (0.3, -0.05))],
              tuple(rt * 0.25 + Vector((0, 0, 0.9))), D._F(s.T(0.42)), D._F(s.T(0.99)), n=16, size=0.075, life=50, col=STEAM, rise=0.6, spread=0.1, seed=2, grow=2.0, dense=0.55)
    caused(s, th)
    s.act([(0.05, "face", "determined"), (0.5, "look", foot + Vector((0, 0, 0.8))), (0.58, "face", "surprised", 1.0)])
    nm = ["dump cover", "dump bag", "dump", "heap", "probe thermometer", "ground steam smoke", "debris", "drill string", "drill dirt dust"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on the flat top of a covered garbage hill, Data drives a tall thermometer down into the ground with his hand and white steam bursts out of the ground around it",
              [th], 0.1, 0.95, moves=[th])
    return s.done()


# ============================================================ 3: it is cooking from the inside
def shot3():
    """FEELING: curiosity. TECHNIQUE: MEDIUM (0.22), the lens trucks with him. Blocking: a pit dug into the hill, a red
    glow in it. Performance: he carries a garbage bag out of the pit and it pours smoke the whole way."""
    s = D.Shot(globals(), "dump_pit_smoking_bag_lifted")
    s.sky("day", sun_az=-120, strength=0.9)
    s.hero(u=0.5, height=0.22, yaw=62)
    rt, fh, yc = basis(s)
    pit = W(rt, fh, -0.82, 0.2)
    # the heat is INSIDE: the hill is cut open behind him and its core glows red-hot through the buried garbage
    H = 3.4
    cut = FX.cutaway(trash(s, rt, fh, h=0.5, tag="buried"), rt, fh, f0=1.15, H=H, width=12.0, n=620, cover=0.4, seed=11, name="dump buried", rise=True)
    dump(s, rt, fh, yc, seed=5, bags=(), things=(), cut=cut["zfn"])
    ck = cut["P"](-0.9, 1.3, out=0.14)
    core = FX.ember("pit glow core", ck, r=1.25, strength=0.7, seed=2, normal="wall", yaw=yc, cols=((0.1, 0.0, 0.0), (0.75, 0.07, 0.01), (1.0, 0.42, 0.08)))   # a slow cook, not a fireball
    for t_, k in ((0.0, 0.55), (0.5, 0.8), (1.0, 1.1)):                # and it is spreading
        core.scale = (k, k, 1); core.keyframe_insert("scale", frame=D._F(s.T(t_)))
    for k, (dx, dz, pw) in enumerate(((0.0, 0.0, 40.0), (0.5, 0.4, 20.0), (-0.5, -0.3, 20.0))):
        s.glow(ck + rt * dx + Vector((0, 0, dz)) - fh * 0.9, power=pw, col=(1.0, 0.25, 0.04), r=0.2, name=f"pit glow {k}")
    FX.billow("pit smoke", [tuple(ck + Vector((0, 0, 0.6)) - fh * 0.1), tuple(ck + rt * 0.5 + Vector((0, 0, 0.8)) - fh * 0.1)], (0.0, 0.0, 1.5), 1, D._F(s.T(0.99)), n=50, size=0.08, life=60,
              col=(0.8, 0.8, 0.8), rise=1.1, spread=0.07, seed=4, grow=2.0, dense=0.6)
    bag = s.real("kettle", at=(0, 0, 0.3), yaw=20, height=0.26, name="boiling kettle")
    s.haul(bag, (0.32, 0.0), 0.2, 0.6)
    bpy.context.view_layer.update(); s.sc.frame_set(1)
    tr = FX.billow("bag smoke trail", [tuple(bag.matrix_world.translation + Vector((0, 0, 0.12)))], tuple(-rt * 0.5 + Vector((0, 0, 0.7))), 1, D._F(s.T(0.99)),
                   n=60, size=0.07, life=40, col=(0.95, 0.95, 0.96), rise=1.1, spread=0.05, seed=6, grow=2.6, dense=0.9)
    tr["root"].parent = bag; tr["root"].matrix_parent_inverse = bag.matrix_world.inverted()
    caused(s, bag)
    s.subject(ck, 3.0)
    s.act([(0.05, "face", "worried"), (0.72, "look", ck), (0.8, "face", "alarmed", 1.0)])
    nm = ["dump cover", "dump bag", "dump", "heap", "hot", "buried", "cutaway", "pit glow", "pit smoke", "boiling kettle", "bag smoke", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at the foot of a garbage hill cut open in cross-section, whose buried core glows red-hot and steams, Data carries a kettle away from the wall in both hands and it boils over, steam pouring from it, then looks back at the spreading glow",
              [bag], 0.1, 0.95, moves=[bag])
    return s.done()


# ============================================================ 4: gas and black liquid with nowhere to go
def shot4():
    """FEELING: unease. TECHNIQUE: CLOSE (0.42). Blocking: the foot of the hill, a pipe out of the slope into an open
    the open, the rubber cover behind it. Performance: he winds the valve shut and the cover swells into a dome."""
    s = D.Shot(globals(), "tank_yard_valve_black_liquid")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.22, height=0.3, yaw=40)
    rt, fh, yc = basis(s)
    s.enter((-0.4, 0.2), t1=0.14)
    hp = s.hand_point("R", (0.5, 0.55, -0.1), 0.2)
    hr, hf = Vector((hp.x, hp.y, 0)).dot(rt), Vector((hp.x, hp.y, 0)).dot(fh)
    shd = s.data.arm.matrix_world @ s.data.pb["arm.R"].head; back = max(Vector((shd.x, shd.y, 0)).dot(fh), hf) + 0.14
    z = dump(s, rt, fh, yc, seed=7)
    wheel = s.real("valve_wheel", at=(hp.x + fh.x * 0.03, hp.y + fh.y * 0.03, hp.z - 0.09), yaw=math.degrees(yc), height=0.18, name="pipe valve wheel")
    st = steel("pipe steel")
    # a standpipe out of the ground BEHIND the wheel (his arm reaches the wheel from in front and never crosses a pipe), its spout off to frame right
    # a standpipe out of the ground BEHIND the wheel, and its line running off along the ground under the cover
    ps = W(rt, fh, hr, hf + 0.15); pm = W(rt, fh, hr + 0.75, hf + 0.9)
    K.cyl("valve pipe stand", (ps.x, ps.y, (hp.z + 0.05) / 2 - 0.03), 0.05, hp.z + 0.11, st, v=20)
    run = (W(rt, fh, hr + 1.5, hf + 1.65) - ps); run.z = 0
    K.cyl("valve pipe run", (ps.x + run.x / 2, ps.y + run.y / 2, 0.05), 0.05, run.length, st, rot=(0, RAD(90), math.atan2(run.y, run.x)), v=20)
    turns = s.crank(wheel, 0.3, 0.75, turns=1.0, r=0.045)
    # it has nowhere to go: it floods the yard, out across the ground toward the lens and round his feet
    # he shuts it off, and what was draining has nowhere to go: the liner behind the pipe swells into a dome
    dq = W(rt, fh, hr + 1.5, hf + 1.7)
    dome = FX.membrane("dump liner cover", (dq.x, dq.y, -0.02), r=1.5, h=1.7, seed=2, tint="#17191B")
    sk = trash(s, rt, fh, h=0.3, tag="anchor")[1]                       # the cover is pinned down by sandbags all round its rim
    for k in range(11):
        a = 2 * math.pi * k / 11 + 0.3
        c = sk.copy(); bpy.context.collection.objects.link(c); c.location = (dq.x + 1.5 * math.cos(a), dq.y + 1.5 * math.sin(a), 0.1); c.rotation_euler = (0, 0, a)
        for ch in sk.children:
            cc = ch.copy(); bpy.context.collection.objects.link(cc); cc.parent = c; cc.matrix_parent_inverse = ch.matrix_parent_inverse.copy()
        c.name = f"dump liner sandbag {k}"
    for t_, k in ((0.0, 0.07), (0.46, 0.09), (0.7, 0.55), (0.9, 0.92), (1.0, 1.0)):
        dome.scale = (1, 1, k); dome.keyframe_insert("scale", frame=D._F(s.T(t_)))
    oq = W(rt, fh, hr + 0.75, hf - 0.35)                                # it runs out from under the rim toward the lens, in front of him
    ooze = FX.spill("black liquid ooze", (oq.x, oq.y, 0.0), r=0.75, seed=7, z=0.05)
    for t_, k in ((0.0, 0.01), (0.42, 0.01), (1.0, 1.3)):
        ooze.scale = (k * 1.6, k, 1); ooze.keyframe_insert("scale", frame=D._F(s.T(t_)))
    caused(s, wheel, dome, ooze)
    s.subject(Vector((dq.x, dq.y, 1.0)), 2.0)
    s.act([(0.05, "face", "determined"), (0.86, "face", "alarmed", 1.0)])
    nm = ["dump cover", "dump", "heap", "pipe valve wheel", "valve pipe", "black liquid", "dump liner cover", "dump liner sandbag", "anchor", "debris", "ground", "Data"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at the foot of a garbage hill Data winds a valve wheel on a steel pipe that comes out of the hill, and the rubber cover over the garbage behind him swells up into a tight dome with black liquid oozing from under its rim",
              [wheel, dome], 0.1, 0.95, moves=[wheel, dome])
    return s.done()


# ============================================================ 5: the drill hits a pocket and the hill lets go
def shot5():
    """FEELING: dread. TECHNIQUE: MEDIUM-WIDE (0.2) against a CROSS-SECTION: the hill is cut open behind him, a wall of
    buried garbage. Blocking: the drill string comes down the face from the rig above to a glowing gas pocket beside
    him. Performance: he pulls the lever, the drill goes down, hits the pocket, and the blast bursts out of the wall."""
    s = D.Shot(globals(), "dump_drill_rig_lever_geyser")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.3, height=0.2, yaw=70)
    rt, fh, yc = basis(s)
    s.enter((-0.45, 0.35), t1=0.14)
    H = 1.7
    cut = FX.cutaway(trash(s, rt, fh, h=0.5, tag="buried"), rt, fh, f0=1.15, H=H, width=12.0, n=460, cover=0.4, seed=3, name="dump buried", rise=True)
    dump(s, rt, fh, yc, seed=9, bags=(), things=(), cut=cut["zfn"])
    lev = K.cyl("drill rig lever", (0, 0, 0.5), 0.013, 0.12, _mat("lever red", "#F0281C", rough=0.4), rot=(0, RAD(90), yc), v=14)
    s.lever(lev, 0.3, until=0.44)
    K.cyl("drill rig lever stand", (lev.location.x + fh.x * 0.05, lev.location.y + fh.y * 0.05, lev.location.z / 2 - 0.04), 0.022, lev.location.z + 0.06, steel("lever stand steel"), v=14)
    c = Vector(lev.location); cr = Vector((c.x, c.y, 0)).dot(rt)
    hr_ = cr + 1.15                                                    # the drill line: frame right of him
    s.real("drill_rig", at=tuple(W(rt, fh, hr_ + 0.3, 2.6, H)), yaw=math.degrees(yc), height=2.2, name="drill rig")
    deep = 0.7
    pk = cut["P"](hr_, deep, out=0.14)
    pocket = FX.ember("gas pocket glow", pk, r=1.0, cols=((0.02, 0.12, 0.0), (0.45, 0.9, 0.05), (0.95, 1.0, 0.5)), strength=3.2, seed=5, normal="wall", yaw=yc)
    for t_, k in ((0.0, 0.8), (0.3, 0.9), (0.46, 1.15), (0.56, 0.25), (1.0, 0.2)):
        pocket.scale = (k, k, 1); pocket.keyframe_insert("scale", frame=D._F(s.T(t_)))
    s.glow(pk - fh * 0.9, power=110.0, col=(0.8, 1.0, 0.2), r=0.3, name="gas pocket glow lamp")
    L = H - deep + 1.5; top = cut["P"](hr_, H, out=0.1)
    bit = K.cyl("drill string", (top.x, top.y, H + L / 2), 0.06, L, steel("drill string steel"), v=18)
    s.move(bit, [(0.0, Vector((top.x, top.y, H + L / 2 - 0.2)), None), (0.3, Vector((top.x, top.y, H + L / 2 - 0.2)), None),
                 (0.46, Vector((top.x, top.y, deep + L / 2)), None), (1.0, Vector((top.x, top.y, deep + L / 2)), None)], by="machine")
    out = -rt * 0.7 - fh * 0.7
    mouth = cut["P"](hr_, H + 0.1, out=0.25)                           # the blast leaves by the hole the drill made, up into the open sky
    FX.billow("drill hole gas smoke geyser", [tuple(mouth), tuple(pk - fh * 0.1)], tuple(out * 0.3 + Vector((0, 0, 1.6))), D._F(s.T(0.46)), D._F(s.T(0.99)), n=210, size=0.15, life=46,
              col=(0.2, 0.15, 0.11), rise=0.8, spread=0.2, seed=3, grow=2.2, dense=1.3)   # many small dense puffs: a column with lumps and an edge, not one soft cloud
    FX.fling(trash(s, rt, fh, h=0.34, tag="geyser"), mouth, D._F(s.T(0.47)), D._F(s.T(0.97)), n=120, up=(1.0, 2.6), out=(0.3, 1.6), size=(1.0, 1.7), flight=(26, 46), seed=6,
             lean=(-rt.x * 0.7 - fh.x * 0.5, -rt.y * 0.7 - fh.y * 0.5), name="debris geyser trash")
    caused(s, lev, bit)
    s.subject(pk, 3.0)
    s.act([(0.05, "face", "determined"), (0.4, "look", pk), (0.62, "recoil", (-0.16, 0.0))])
    nm = ["dump cover", "dump bag", "dump", "heap", "drill rig", "drill hole gas smoke", "drill string", "gas pocket", "debris", "geyser", "lever", "buried", "cutaway"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at the foot of a garbage hill cut open in cross-section, Data pulls down a red lever, a drill string comes down through the buried garbage into a glowing gas pocket in the wall beside him, and a brown blast bursts out of the wall flinging garbage bags",
              [lev, bit], 0.1, 0.95, moves=[lev, bit])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
