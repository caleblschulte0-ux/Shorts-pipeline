"""The proving ground for the director's hands-on verbs: one verb a shot on a plain yard. Not a video."""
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




def yard(s, name="yard"):
    rt, fh, yc = basis(s)
    quad(f"{name} floor", rt, fh, -40, 40, -10, 40, 0.0, conc(f"{name} concrete", scale=1.6))
    for k, (r, f, h) in enumerate(((-3.0, 7.0, 8.0), (0.2, 8.5, 9.0), (3.6, 7.5, 8.5), (7.0, 7.0, 8.0))):
        s.real("oak" if k % 2 else "spruce", at=tuple(W(rt, fh, r, f)), yaw=31.0 * k, height=h, name=f"{name} tree {k}")
    return rt, fh, yc


def shot1():
    """SHOVE: he walks up to a crate and pushes it across the yard with both hands."""
    s = D.Shot(globals(), "prove_shove")
    s.sky("day", sun_az=-150); s.hero(u=0.15, height=0.22, face_v=0.36, cam_h=0.7, yaw=84)
    rt, fh, yc = yard(s)
    s.enter((-0.4, 0.0), t1=0.16)
    box = slab("shove trash bin", rt, fh, yc, 0.0, 0.4, -0.2, 0.2, 0.0, 0.5, _mat("crate yellow", "#E2B21C", rough=0.5))
    s.shove(box, (0.8, 0.0), 0.34, 0.62)
    s.follow(0.6, 0.34, 0.62)
    s.act([(0.05, "face", "determined")])
    s.touch = ("yard:shove",)
    s.happens("Data pushes a yellow crate across the yard with both hands", [box], 0.1, 0.95, moves=[box])
    return s.done()


def shot2():
    """HAUL: he carries a sack across the yard in both hands."""
    s = D.Shot(globals(), "prove_haul")
    s.sky("day", sun_az=-150); s.hero(u=0.2, height=0.22, face_v=0.36, cam_h=0.7, yaw=84)
    rt, fh, yc = yard(s)
    bag = s.real("garbage_bag", at=(0, 0, 0.3), yaw=20, height=0.3, name="hauled bag")
    s.haul(bag, (0.9, 0.0), 0.2, 0.6)
    s.follow(0.6, 0.2, 0.6)
    s.act([(0.05, "face", "determined")])
    s.touch = ("yard:hauled",)
    s.happens("Data carries a black bag across the yard in both hands", [bag], 0.1, 0.95, moves=[bag])
    return s.done()


def shot3():
    """LEVER: he walks up to a machine and throws the handle on its flank; its lid opens."""
    s = D.Shot(globals(), "prove_lever")
    s.sky("day", sun_az=-150); s.hero(u=0.3, height=0.2, face_v=0.4, cam_h=0.6, yaw=80)
    rt, fh, yc = yard(s)
    s.enter((-0.5, -0.1), t1=0.14)
    lev = K.cyl("machine lever", (0, 0, 0.5), 0.02, 0.16, _mat("lever red", "#F0281C", rough=0.4), rot=(0, RAD(90), yc), v=14)
    sh = s.lever(lev, 0.34)
    c = Vector(lev.location)
    cr, cf = Vector((c.x, c.y, 0)).dot(rt), Vector((c.x, c.y, 0)).dot(fh)
    slab("machine body", rt, fh, yc, cr - 0.5, cr + 0.9, cf + 0.05, cf + 0.9, 0.0, 0.9, _mat("machine blue", "#2F6FC2", rough=0.45, metal=0.3))
    lid = slab("machine lid", rt, fh, yc, cr - 0.5, cr + 0.9, cf + 0.05, cf + 0.9, 0.9, 0.96, _mat("lid yellow", "#E2B21C", rough=0.5))
    p = Vector(lid.location)
    s.move(lid, [(0.0, p, None), (0.36, p, None), (0.5, p + Vector((0, 0, 0.5)), None), (1.0, p + Vector((0, 0, 0.5)), None)], by="machine")
    caused(s, lev, lid)
    s.act([(0.05, "face", "determined")])
    s.touch = ("yard:machine", "machine:machine")
    s.happens("Data pulls down the red handle on the side of a blue machine and its yellow lid rises", [lev, lid], 0.1, 0.95, moves=[lev, lid])
    return s.done()


def shot4():
    """CRANK: he winds a wheel on a winch and a weight rises."""
    s = D.Shot(globals(), "prove_crank")
    s.sky("day", sun_az=-150); s.hero(u=0.25, height=0.24, face_v=0.4, cam_h=0.6, yaw=40)
    rt, fh, yc = yard(s)
    s.enter((-0.4, 0.2), t1=0.14)
    hp = s.hand_point("R", (0.5, 0.55, -0.1), 0.2)
    shd = s.data.arm.matrix_world @ s.data.pb["arm.R"].head; back = max(Vector((shd.x, shd.y, 0)).dot(fh), Vector((hp.x, hp.y, 0)).dot(fh)) + 0.14
    wheel = s.real("valve_wheel", at=(hp.x + fh.x * 0.03, hp.y + fh.y * 0.03, hp.z - 0.09), yaw=math.degrees(yc), height=0.18, name="winch wheel")
    hr, hf = Vector((hp.x, hp.y, 0)).dot(rt), Vector((hp.x, hp.y, 0)).dot(fh)
    slab("winch body", rt, fh, yc, hr - 0.25, hr + 0.25, back, back + 0.4, 0.0, hp.z + 0.15, _mat("machine blue", "#2F6FC2", rough=0.45, metal=0.3))
    slab("winch axle", rt, fh, yc, hr - 0.012, hr + 0.012, hf + 0.04, back, hp.z - 0.012, hp.z + 0.012, steel("winch steel"))
    turns = s.crank(wheel, 0.3, 0.75, turns=1.0, r=0.06)
    wt = slab("winch weight", rt, fh, yc, hr + 0.4, hr + 0.7, hf + 0.2, hf + 0.5, 0.0, 0.3, _mat("weight yellow", "#E2B21C", rough=0.5))
    p = Vector(wt.location)
    s.move(wt, [(0.0, p, None)] + [(t, p + Vector((0, 0, 0.6 * dg / turns[-1][1])), None) for t, dg in turns[::6]] + [(1.0, p + Vector((0, 0, 0.6)), None)], by="machine")
    caused(s, wheel, wt)
    s.act([(0.05, "face", "determined")])
    s.touch = ("yard:winch", "winch:winch")
    s.happens("Data winds a wheel on a post and a yellow block rises beside him", [wheel, wt], 0.1, 0.95, moves=[wheel, wt])
    return s.done()


def shot5():
    """SHOVE the other way: mirrored, pushing toward frame left, the thing a scanned model."""
    s = D.Shot(globals(), "prove_shove_left")
    s.sky("day", sun_az=-150); s.hero(u=0.8, height=0.22, face_v=0.36, cam_h=0.7, yaw=-84)
    rt, fh, yc = yard(s)
    s.enter((0.4, 0.0), t1=0.16)
    cart = s.real("trash_cart", at=(0, 0, 0), yaw=math.degrees(yc) + 90, height=0.6, name="shoved cart")
    s.shove(cart, (-0.8, 0.0), 0.34, 0.62)
    s.follow(0.6, 0.34, 0.62)
    s.act([(0.05, "face", "determined")])
    s.touch = ("yard:shoved",)
    s.happens("Data pushes a trash cart across the yard to the left with both hands", [cart], 0.1, 0.95, moves=[cart])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
