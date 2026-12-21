"""Why a whole city turned yellow (Atlanta, March 2025). Every beat is a hands-on verb on a thing Data's size."""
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


def coat(s, lo=0.55, ground=1.36, only=None, skip=()):
    """pollen lies on everything that faces up: every mesh in the scene but Data wears it (lo: higher coats less)"""
    arm = s.data.arm; mine = {arm} | set(arm.children_recursive)
    for o in list(bpy.data.objects):
        if o.type != 'MESH' or o in mine or any(m.type == 'ARMATURE' for m in o.modifiers): continue
        if only and not any(k in o.name for k in only): continue
        if any(k in o.name for k in skip): continue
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
        out.append(s.real("car", at=tuple(W(rt, fh, r, f)), yaw=math.degrees(yc), pick=pk, name=f"{name} {k}"))
    return out


# ============================================================ 1: the yellow morning
def shot1():
    """FEELING: curiosity. TECHNIQUE: MEDIUM-WIDE (0.2), the lens trucks with him. Blocking: his street, every car,
    lawn and the road coated yellow; a wide yard pusher stands on the pavement. Performance: he walks up, puts both
    hands on it and shoves it down the pavement; a clean dark strip opens behind it and a yellow drift builds in front."""
    s = D.Shot(globals(), "yellow_street_pusher_drift")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.3, height=0.3, face_v=0.44, cam_h=0.36, yaw=84)
    rt, fh, yc = basis(s)
    s.enter((-0.4, 0.0), t1=0.16)
    suburb(s, rt, fh, yc, seed=1)
    cars(s, rt, fh, yc, ((-3.2, 5.0, 0), (0.4, 5.0, 1), (3.8, 5.0, 2), (2.2, 2.2, 3)))
    for k, r in enumerate((-2.6, 0.2, 2.6)):
        s.real("pine" if k % 2 else "oak", at=tuple(W(rt, fh, r, 7.9)), yaw=70.0 * k, height=12.0, name=f"street tree tall {k}")
    coat(s)
    GR = (0.82, 0.2, -0.1); t0, t1 = 0.34, 0.64; PUSH = 0.85
    blade = slab("yard pusher blade", rt, fh, yc, 0.0, 0.06, -0.42, 0.42, 0.012, 0.42, _mat("pusher blue", "#2F6FD0", rough=0.45, metal=0.2))
    s.shove(blade, (PUSH, 0.0), t0, t1, grip=GR)
    bpy.context.view_layer.update()
    s.sc.frame_set(1); b0 = blade.matrix_world.translation.copy(); pm = pollm()
    heap = _E("pollen drift"); heap.location = (b0.x + rt.x * 0.2, b0.y + rt.y * 0.2, 0.0); heap.rotation_euler.z = yc
    rnd = random.Random(11)
    for k in range(46):
        x = rnd.uniform(0.12, 0.62); r_ = rnd.uniform(0.1, 0.17) * (1.25 - x)
        lump = K.sph(f"pollen drift lump {k}", (x + r_, rnd.uniform(-0.42, 0.42), rnd.uniform(0.0, 0.5 * r_)), r_, pm,
                     scale=(rnd.uniform(0.9, 1.3), rnd.uniform(0.9, 1.4), rnd.uniform(0.7, 1.0)), seg=16, ring=10)
        lump.rotation_euler.z = rnd.uniform(-0.5, 0.5); lump.parent = heap
    lay = FX.powder("pavement pollen dust layer", W(rt, fh, 0.9, 0.05, 0.0), (5.4, 1.6), yaw=yc, thick=0.05, step=0.035, seed=3)
    strip = slab("swept cutter", rt, fh, yc, -0.5, 0.5, -0.42, 0.42, -0.05, 0.3, _mat("cutter", "#000000"))
    FX.powder_cut(lay, strip)
    r_start = Vector((b0.x, b0.y, 0)).dot(rt); f_mid = Vector((b0.x, b0.y, 0)).dot(fh)
    for f in frames(s):
        s.sc.frame_set(f); q = blade.matrix_world.translation.copy(); k = max(0.0, Vector((q.x, q.y, 0)).dot(rt) - r_start)
        heap.location = (q.x + rt.x * 0.06, q.y + rt.y * 0.06, 0.0); g = 0.15 + 0.85 * min(1.0, k / PUSH)
        heap.scale = (g, 0.75 + 0.25 * g, g)
        heap.keyframe_insert("location", frame=f); heap.keyframe_insert("scale", frame=f)
        c = W(rt, fh, r_start - 0.02 + max(0.02, k) / 2, f_mid, 0.125); strip.location = c; strip.scale = (max(0.02, k), 1, 1)
        strip.keyframe_insert("location", frame=f); strip.keyframe_insert("scale", frame=f)
    caused(s, blade, heap, strip)
    s.follow(0.62, t0, t1)
    s.act([(0.05, "face", "surprised"), (0.3, "face", "determined"), (t1 + 0.08, "look", "lens", 0.8), (t1 + 0.1, "face", "worried", 1.0)])
    nm = ["street", "pavement", "lawn", "house", "street tree", "parked car", "yard pusher", "pollen drift", "pavement pollen dust", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a suburban street where the road, the lawns and every parked car are coated yellow, Data shoves a wide blue pusher blade down the pavement with both hands; a clean dark strip opens behind it and a drift of yellow dust builds in front of it up to his knees",
              [blade, heap, lay], 0.1, 0.95, moves=[blade, heap])
    return s.done()


# ============================================================ 2: thick enough to write in
def deck(car, rt, fh, end=1):
    """the flat deck (bonnet or boot lid) at the frame-right (end=1) or frame-left end of a scanned car standing side-on
    to the lens: (r0, r1, f0, f1, z) of the rectangle a layer of powder can lie on"""
    bpy.context.view_layer.update()
    vs = [x.matrix_world @ v.co for x in [car] + list(car.children_recursive) if x.type == 'MESH' for v in x.data.vertices]
    rs = [q.dot(rt) for q in vs]; fs_ = [q.dot(fh) for q in vs]; r0, r1 = min(rs), max(rs); fc = (min(fs_) + max(fs_)) / 2; hw = (max(fs_) - min(fs_)) / 2
    n = 24; top = [0.0] * n
    for q in vs:
        if abs(q.dot(fh) - fc) < hw * 0.5:
            b = min(n - 1, int((q.dot(rt) - r0) / (r1 - r0) * n)); top[b] = max(top[b], q.z)
    roof = max(top); order = range(n - 2, -1, -1) if end > 0 else range(1, n)
    bins = []
    for b in order:
        if top[b] > roof * 0.8: break
        bins.append(b)
    if end == 0:                                                     # the roof
        bins = [b for b in range(n) if top[b] > roof * 0.93]; hw *= 0.78
    bins = bins[1:] if len(bins) > 3 and end != 0 else bins          # not the bumper's slope
    z = sorted(top[b] for b in bins)[len(bins) // 2]
    ra = r0 + (r1 - r0) * min(bins) / n; rb = r0 + (r1 - r0) * (max(bins) + 1) / n
    return ra, rb, fc - hw * 0.8, fc + hw * 0.8, z


def shot2():
    """FEELING: unease. TECHNIQUE: HIGH ANGLE over a parked car's bonnet, a slow push to his hand. Blocking: his own
    car at the kerb, its dark bonnet buried in yellow powder between him and the lens, the yellow street behind.
    Performance: he reaches onto the bonnet and writes DATA in the pollen with his hand; the dark paint shows in the
    furrows and a yellow puff comes up into his face."""
    s = D.Shot(globals(), "yellow_car_written_name")
    s.sky("day", sun_az=-140, strength=1.0)
    s.hero(u=0.45, height=0.32, face_v=0.72, cam_h=1.9, yaw=30)
    rt, fh, yc = basis(s)
    s.enter((-0.3, 0.12), t1=0.12)
    suburb(s, rt, fh, yc, seed=3)
    cars(s, rt, fh, yc, ((2.6, 4.6, 1), (-3.0, 5.0, 2)))
    t0, t1 = 0.34, 0.62
    car = s.real("car", at=(0, 0, 0), yaw=math.degrees(yc) + 90, pick=3, height=1.05, name="his car")
    ra, rb, f0, f1, zd = deck(car, rt, fh)
    sh = s.data.arm.matrix_world @ s.data.pb["arm.R"].head
    Lr = (s.data.pb["arm.R"].bone.length + s.data.pb["fore.R"].bone.length) * s.data.arm.matrix_world.to_scale().z * 0.92
    up = max(-0.6, min(0.1, (zd + 0.045 - sh.z) / Lr))
    A = (0.75, -0.25, up); B = (0.35, 0.95, up)
    pa = s.hand_point("R", A, t0); pb = s.hand_point("R", B, t1); mid = (pa + pb) / 2
    mv = rt * (Vector((mid.x, mid.y, 0)).dot(rt) + 0.08 - (ra + rb) / 2) + fh * (min(Vector((pa.x, pa.y, 0)).dot(fh), Vector((pb.x, pb.y, 0)).dot(fh)) + 0.03 - f1)
    car.location = Vector(car.location) + Vector((mv.x, mv.y, 0)); bpy.context.view_layer.update()
    ra, rb, f0, f1, zd = deck(car, rt, fh)
    coat(s, ground=1.2, skip=("his car",))
    for k_, en in enumerate((0, -1)):
        a_, b_, c_, d_, z_ = deck(car, rt, fh, end=en)
        FX.powder(f"car pollen dust layer {k_}", W(rt, fh, (a_ + b_) / 2, (c_ + d_) / 2, z_ + 0.004), (b_ - a_, d_ - c_), yaw=yc, thick=0.022, step=0.02, seed=7 + k_, edge=0.05)
    st = FX.powder("bonnet pollen dust layer", W(rt, fh, (ra + rb) / 2, (f0 + f1) / 2, zd + 0.004), (rb - ra, f1 - f0), yaw=yc, thick=0.026, step=0.008, seed=5, edge=0.04)
    e = _E("write grip")
    s.handle(e, rel([(0.2, A), (t0, A), (t1, B), (1.0, B)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    sz = min(0.3, (f1 - f0) * 0.31, (rb - ra - 0.05) / 3.4 * 0.72); wd = sz * 3.4
    org = W(rt, fh, ra + 0.05, max(f0 + 0.06, f1 - 0.2 - sz * 2.0), zd + 0.004)
    FX.powder_write(st, "DATA", org, rt, fh * 2.0, sz, max(0.02, sz * 0.2), D._F(s.T(t0)), D._F(s.T(t1)), gap=0.2)
    puff(s, (pb.x, pb.y, zd), t1 - 0.04, w=0.5, h=0.7, dur=2.2, dens=4.0, seed=3.0, name="bonnet pollen dust")
    caused(s, st)
    s.act([(0.05, "face", "worried"), (t1 + 0.02, "face", "surprised", 0.8)])
    nm = ["street", "pavement", "lawn", "house", "street tree", "parked car", "his car", "car pollen dust", "bonnet pollen dust", "write grip", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a yellow street Data stands at his parked car, whose bonnet is buried in thick yellow powder, and writes the letters D A T A in it with his hand; the dark paint shows in the furrows and a yellow puff comes up into his face",
              [st], 0.1, 0.95, moves=[])
    s.push(0.0, 1.0, to=Vector((mid.x, mid.y, zd)), k=0.08)
    return s.done()


YAW3 = 110


# ============================================================ 3: it pours off the pines
def shot3():
    """FEELING: unease. TECHNIQUE: WIDE (0.15), a crane up the pine. Blocking: a tall pine at the kerb, the yellow
    street and cars behind. Performance: he walks up and shoves the trunk with both hands; a huge yellow cloud bursts
    out of the branches and rolls down the street like smoke."""
    s = D.Shot(globals(), "pine_shove_pollen_cloud")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.3, height=0.27, face_v=0.34, cam_h=0.45, yaw=84)
    rt, fh, yc = basis(s)
    s.enter((-0.45, 0.0), t1=0.24)
    suburb(s, rt, fh, yc, seed=5)
    cars(s, rt, fh, yc, ((2.4, 2.4, 0), (-2.6, 5.0, 1), (5.4, 5.0, 3)))
    coat(s)
    t0, t1 = 0.34, 0.42
    pine = s.real("pine", at=(0, 0, 0), yaw=YAW3, height=6.5, name="kerb pine")
    s.lean(pine, t0, t1, r=0.1, grip=(0.82, 0.3, -0.1))
    bpy.context.view_layer.update()
    p = Vector(pine.location); H = 6.5 * D.U
    _keyrot(s, pine, [(0.0, (0, 0, YAW3)), (t1 - 0.02, (0, 0, YAW3)), (t1 + 0.04, (0, 2.2, YAW3)), (t1 + 0.1, (0, -1.2, YAW3)), (t1 + 0.18, (0, 0.5, YAW3)), (t1 + 0.26, (0, 0, YAW3)), (1.0, (0, 0, YAW3))])
    tp = [Vector((p.x, p.y, 0)) + rt * r_ + fh * f_ + Vector((0, 0, z_)) for r_, f_, z_ in
          ((0.25, 0.0, 1.25), (0.5, 0.15, 1.55), (0.75, -0.05, 1.05), (1.0, 0.2, 1.45), (0.4, 0.1, 1.85), (0.85, 0.0, 1.8), (1.15, 0.1, 1.2))]
    for k, q in enumerate(tp):
        haze(s, (q.x, q.y, q.z - 0.25), t1 + 0.02 * k, w=1.0, h=1.5, lean=(1.6, 0.1), dens=7.0, seed=4.0 + k, name=f"pine pollen smoke {k}")
        puff(s, (q.x, q.y, q.z - 0.2), t1 + 0.02 * k, w=0.7, h=0.8, dur=2.0, dens=4.0, seed=15.0 + k, lean=(0.9, 0.0), name=f"pine pollen dust {k}")
    s.act([(0.05, "face", "determined"), (t1 + 0.03, "look", Vector((p.x, p.y, H * 0.5)), 0.5), (t1 + 0.08, "face", "alarmed", 1.0)])
    nm = ["street", "pavement", "lawn", "house", "street tree", "parked car", "kerb pine", "pine pollen smoke", "pine pollen dust", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on the yellow street Data walks up to a tall pine at the kerb and shoves its trunk with both hands; the tree shakes and a huge yellow cloud bursts out of its branches and rolls away down the street over the parked cars like smoke",
              [pine], 0.1, 0.95, moves=[pine])
    s.crane(0.0, 1.0, 0.25, to=Vector((p.x + rt.x * 0.8, p.y + rt.y * 0.8, H * 0.2)), k=0.02)
    return s.done()


# ============================================================ 4: winter let go early
def shot4():
    """FEELING: curiosity. TECHNIQUE: MEDIUM-WIDE (0.2), the lens trucks with him. Blocking: a late-winter garden,
    a row of four bare trees behind, patches of old snow, the last block of ice in his arms. Performance: he carries
    the ice away across the garden, and behind him every bare tree bursts into leaf in a yellow puff, one after another."""
    s = D.Shot(globals(), "garden_last_snowman_trees_burst")
    s.sky("day", sun_az=-140, strength=1.0)
    s.hero(u=0.25, height=0.27, face_v=0.4, cam_h=0.45, yaw=84)
    rt, fh, yc = basis(s)
    s.enter((-0.4, 0.0), t1=0.24)
    FX.ground("grass", area=(-30, 30, -30, 30), relief=0.04, seed=4, name="garden lawn", tint=GREEN)
    for k in range(4):
        s.real("house", at=tuple(W(rt, fh, -9.0 + 6.5 * k, 11.0)), yaw=math.degrees(yc), pick=(k + 1) % 4, name=f"house {k}")
    for k, r in enumerate((-5.5, -3.0, 4.6, 7.0)):
        s.real("spruce", at=tuple(W(rt, fh, r, 6.5)), yaw=40.0 * k, height=6.0, name=f"hedge spruce {k}")
    garden(s, rt, fh, yc, f=5.0, things=(("grill", -1.4, 3.9, 1.0, 20), ("log_pile", 3.6, 4.2, 0.7, 0), ("watering_can", 0.9, 1.6, 0.35, 40), ("trash_bin", 4.6, 3.6, 1.0, 0)))
    rnd = random.Random(4)
    for k in range(7):
        patch(f"old snow {k}", tuple(W(rt, fh, -2.5 + 1.3 * k + rnd.uniform(-0.3, 0.3), 2.2 + rnd.uniform(0, 3.0), 0.0)), rnd.uniform(0.5, 0.9), snowm(), rnd, n=6, squash=0.12)
    sm = snowm(); man = _E("snowman")
    for k, (z, r) in enumerate(((0.2, 0.2), (0.5, 0.15), (0.72, 0.1))):
        b = K.sph(f"snowman ball {k}", (0.0, 0.0, z), r, sm, seg=32, ring=16); b.parent = man
    hat = K.cyl("snowman hat", (0.0, 0.0, 0.86), 0.075, 0.12, _mat("hat black", "#141414", rough=0.7)); hat.parent = man
    brim = K.cyl("snowman hat brim", (0.0, 0.0, 0.8), 0.12, 0.015, _mat("hat black", "#141414", rough=0.7)); brim.parent = man
    nose = K.cyl("snowman carrot", (-fh.x * 0.13, -fh.y * 0.13, 0.72), 0.018, 0.1, _mat("carrot", "#E8731A", rough=0.6), rot=(math.pi / 2, 0, yc)); nose.parent = man
    for k, dr in enumerate((-0.04, 0.04)):
        e_ = K.sph(f"snowman eye {k}", (rt.x * dr - fh.x * 0.085, rt.y * dr - fh.y * 0.085, 0.76), 0.016, _mat("coal", "#101010", rough=0.6)); e_.parent = man
    t0, t1 = 0.34, 0.74
    s.shove(man, (1.3, 0.0), t0, t1)
    ice = man
    spots = ((-0.5, 2.6), (0.5, 3.1), (1.5, 2.6), (2.5, 3.1))
    woke = []
    for k, (r, f) in enumerate(spots):
        q = W(rt, fh, r, f)
        bare = s.real("bare_tree", at=tuple(q), yaw=50.0 * k, height=4.2, name=f"bare tree {k}")
        leaf = s.real("oak", at=tuple(q), yaw=50.0 * k, height=4.4, name=f"woken tree {k}")
        tk = 0.4 + 0.1 * k
        s.appear(bare, tk, show=False); s.appear(leaf, 0.0, show=False); s.appear(leaf, tk)
        sc = tuple(leaf.scale)
        _keyscale(s, leaf, [(0.0, tuple(v * 0.7 for v in sc)), (tk, tuple(v * 0.7 for v in sc)), (tk + 0.06, tuple(v * 1.05 for v in sc)), (tk + 0.1, sc), (1.0, sc)])
        woke.append(leaf)
    caused(s, ice, *woke)
    s.follow(0.6, t0, t1)
    s.act([(0.05, "face", "determined"), (0.5, "look", "lens", 0.6), (0.78, "face", "surprised", 1.0)])
    nm = ["garden lawn", "garden", "house", "hedge spruce", "old snow", "snowman", "bare tree", "woken tree", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a late-winter garden with patches of old snow, Data shoves the last snowman out of the garden with both hands; as it goes, the row of four bare trees behind him bursts into green leaf one after another",
              [ice] + woke, 0.1, 0.95, moves=[ice])
    return s.done()


# ============================================================ 5: our exhaust does the rest
def shot5():
    """FEELING: unease. TECHNIQUE: MEDIUM (0.24), a slow push to the glass. Blocking: a glass greenhouse on a lawn
    with a small pine inside, a parked car whose exhaust pipe runs into it through a red valve at Data's hand.
    Performance: he winds the valve wheel; grey exhaust pours into the glass, the pine doubles and puffs yellow."""
    s = D.Shot(globals(), "greenhouse_exhaust_pine")
    s.sky("day", sun_az=-150, strength=1.0)
    s.hero(u=0.25, height=0.25, face_v=0.4, cam_h=0.5, yaw=40)
    rt, fh, yc = basis(s)
    s.enter((-0.4, 0.2), t1=0.19)
    FX.ground("grass", area=(-30, 30, -30, 30), relief=0.03, seed=6, name="garden lawn", tint=GREEN)
    for k, (r, f, h) in enumerate(((-4.5, 7.4, 9.0), (-1.6, 8.0, 10.0), (4.6, 7.6, 9.5), (8.0, 7.4, 9.0))):
        s.real("oak" if k % 2 else "pine", at=tuple(W(rt, fh, r, f)), yaw=31.0 * k, height=h, name=f"garden tree {k}")
    s.real("house", at=tuple(W(rt, fh, 2.5, 14.0)), yaw=math.degrees(yc), pick=1, name="house 0")
    garden(s, rt, fh, yc, f=6.0, r0=-7.0, r1=9.0, things=(("log_pile", -2.2, 3.6, 0.7, 0), ("watering_can", -0.9, 1.5, 0.35, 40), ("trash_bin", -3.0, 4.6, 1.0, 0)))
    hp = s.hand_point("R", (0.6, 0.6, -0.1), 0.22)
    shd = s.data.arm.matrix_world @ s.data.pb["arm.R"].head
    back = max(Vector((shd.x, shd.y, 0)).dot(fh), Vector((hp.x, hp.y, 0)).dot(fh)) + 0.14
    wheel = s.real("valve_wheel", at=(hp.x + fh.x * 0.03, hp.y + fh.y * 0.03, hp.z - 0.09), yaw=math.degrees(yc), height=0.18, name="exhaust valve wheel")
    hr, hf = Vector((hp.x, hp.y, 0)).dot(rt), Vector((hp.x, hp.y, 0)).dot(fh)
    st_ = steel("pipe steel")
    slab("exhaust valve body", rt, fh, yc, hr - 0.05, hr + 0.05, back, back + 0.1, 0.0, hp.z + 0.07, st_, bev=0.01)
    slab("exhaust valve axle", rt, fh, yc, hr - 0.012, hr + 0.012, hf + 0.04, back, hp.z - 0.012, hp.z + 0.012, st_)
    fm = back + 0.11
    slab("exhaust pipe run", rt, fh, yc, hr + 0.05, hr + 0.5, back + 0.01, back + 0.09, 0.1, 0.19, st_)
    slab("exhaust pipe back", rt, fh, yc, hr - 0.045, hr + 0.045, back + 0.1, fm + 1.5, 0.1, 0.19, st_)
    car = s.real("car", at=tuple(W(rt, fh, hr - 0.1, fm + 2.7)), yaw=math.degrees(yc) + 90, pick=0, name="idling car")
    gq = W(rt, fh, hr + 0.72, fm + 0.2)
    gh = s.real("greenhouse", at=tuple(gq), yaw=math.degrees(yc), height=2.2, name="glass greenhouse")
    small = s.real("pine", at=(gq.x, gq.y, 0.02), yaw=10, height=1.0, name="greenhouse pine")
    turns = s.crank(wheel, 0.3, 0.72, turns=1.0, r=0.05)
    sc = tuple(small.scale)
    _keyscale(s, small, [(0.0, sc)] + [(t, tuple(v * (1.0 + 2.4 * dg / turns[-1][1]) for v in sc)) for t, dg in turns[::6]] + [(1.0, tuple(v * 3.4 for v in sc))])
    FX.smoke_column(base=(gq.x, gq.y, 2.0 * D.U), w=0.8, h=1.4, lean=(0.3, 0.0), col=(0.4, 0.4, 0.42), dens=2.4, seed=3.0, name="exhaust smoke",
                    keys=[(s.T(0.0), 0.0), (s.T(0.32), 0.0), (s.T(0.5), 1.0), (s.T(1.0), 0.8)])
    haze(s, (gq.x, gq.y, 2.3 * D.U), 0.62, w=1.5, h=1.6, lean=(0.5, 0.0), dens=7.0, seed=9.0, name="greenhouse pollen dust")
    cq = W(rt, fh, hr - 0.1, fm + 1.6)
    FX.smoke_column(base=(cq.x, cq.y, 0.12), w=0.5, h=1.1, lean=(-0.4, 0.0), col=(0.3, 0.3, 0.32), dens=5.0, seed=5.0, name="tailpipe smoke",
                    keys=[(s.T(0.0), 0.9), (s.T(1.0), 0.9)])
    caused(s, wheel, small)
    s.act([(0.05, "face", "determined"), (0.78, "face", "alarmed", 1.0)])
    nm = ["garden lawn", "garden", "garden tree", "house", "exhaust valve", "exhaust pipe", "idling car", "glass greenhouse", "greenhouse pine", "exhaust smoke", "tailpipe smoke", "greenhouse pollen dust", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a lawn a parked car's exhaust pipe runs through a red valve into a glass greenhouse with a small pine inside; Data winds the valve wheel, grey exhaust fills the glass, the little pine grows to twice its height and puffs out a yellow cloud",
              [wheel, small], 0.1, 0.95, moves=[wheel, small])
    s.push(0.0, 1.0, to=Vector((gq.x, gq.y, 1.0)), k=0.1)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
