"""a dust storm swallowed Chicago (NWS Chicago, 16 May 2025: the first Dust Storm Warnings ever issued for the Chicago
metropolitan area; the last dust storm of this magnitude to hit Chicago was in the Dust Bowl of the early to mid 1930s;
near zero visibility on I-55. CBS: drivers pulled over. NBC: high winds blowing topsoil from recently tilled fields.
EHN: row-crop fields left bare). Five built places, one locked lens each: on a Loop office roof Data cranks the flag
down as a brown wall swallows the skyline; on the interstate shoulder he signals with a torch as the road vanishes in
brown; on a 1934 Dust Bowl farmstead a black roller buries the fence and hits him; in a spring field plowed bare the
clod in his hand crumbles and blows away behind a harrowing tractor; at the field edge he lifts a rooted seedling whose
roots hold its soil while the bare field streams away toward the far skyline."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX
import fx_vehicles as FXV

RAD = math.radians


def _P(o, parent):
    """parent o to `parent` keeping its coordinates LOCAL to it (scene_kit takes absolute positions)"""
    o.parent = parent; o.matrix_parent_inverse.identity(); return o


class _Local:
    """scene_kit's builders, but a part given parent= is placed in the parent's own coordinates"""
    def __getattr__(self, n):
        f = getattr(K, n)
        def g(*a, parent=None, **kw):
            o = f(*a, **kw)
            return _P(o, parent) if parent is not None else o
        return g


LK = _Local()


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)

def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _key(o, path, keys, s):
    for t, v in keys:
        setattr(o, path, v); o.keyframe_insert(path, frame=D._F(s.T(t)))


def _lin_keys(o, path, fn, s, step=1):
    """o.path = fn(t) keyed on every `step`th frame of the shot"""
    for f in range(1, s.NF + 1, step):
        setattr(o, path, fn((f - 1) / D.FPS)); o.keyframe_insert(path, frame=f)
    for fc in (o.animation_data.action.fcurves if o.animation_data and o.animation_data.action and hasattr(o.animation_data.action, "fcurves") else []):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def his_step(s, t, dist):
    """a step straight AHEAD along the way he faces: walk_to always turns him to face where he walks, so any other
    direction swings his whole body round first and back after (a root whip the motion check rightly fails)"""
    f = s.hand_point("R", (1.0, 0.0, 0.0), t) - s.hand_point("R", (0.0, 0.0, 0.0), t)
    f = Vector((f.x, f.y, 0)).normalized() * dist
    return (f.x, f.y)


def caused(s, *objs):
    s._caused = getattr(s, "_caused", set()) | {o.name for o in objs}

def person(name, shirt, pants="#3A4458", skin="#8A5A3E", hair="#1A1410", h=1.2):
    """a standing person, every part a direct child of the root at the feet, front -Y"""
    root = _E(name); k = h / 1.2
    sk = _mat(f"skin {skin}", skin, rough=0.55); sh = _mat(f"shirt {shirt}", shirt, rough=0.8)
    tr = _mat(f"trousers {pants}", pants, rough=0.8); hr = _mat(f"hair {hair}", hair, rough=0.7)
    shoe = _mat("shoe dark", "#2A2624", rough=0.6)
    for sx in (-1, 1):
        LK.box(name + " shoe", (sx * 0.06 * k, -0.03 * k, 0.03 * k), (0.08 * k, 0.15 * k, 0.06 * k), shoe, bev=0.02 * k, parent=root)
        LK.capsule(name + " leg", (sx * 0.06 * k, 0, 0.08 * k), (sx * 0.06 * k, 0, 0.5 * k), 0.05 * k, tr, parent=root, seg=12)
    LK.capsule(name + " torso", (0, 0, 0.56 * k), (0, 0, 0.84 * k), 0.13 * k, sh, parent=root, seg=16)
    LK.cyl(name + " neck", (0, 0, 0.93 * k), 0.035 * k, 0.08 * k, sk, parent=root, v=12)
    LK.sph(name + " head", (0, 0, 1.04 * k), 0.095 * k, sk, scale=(0.92, 1.0, 1.1), parent=root, seg=22, ring=12)
    LK.sph(name + " hair", (0, 0.02 * k, 1.09 * k), 0.094 * k, hr, scale=(0.96, 1.0, 0.72), parent=root, seg=22, ring=12)
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        LK.sph(name + " eye", (sx * 0.03 * k, -0.085 * k, 1.06 * k), 0.011 * k, eye, parent=root, seg=10, ring=8)
        LK.capsule(name + " upper arm", (sx * 0.16 * k, 0, 0.82 * k), (sx * 0.18 * k, 0, 0.62 * k), 0.038 * k, sh, parent=root, seg=10)
        LK.capsule(name + " forearm", (sx * 0.18 * k, 0, 0.62 * k), (sx * 0.18 * k, -0.08 * k, 0.48 * k), 0.032 * k, sk, parent=root, seg=10)
    return root


def haboob_mat(name, col, dens=0.06, glow=0.009):
    """the storm's body: churned soil hanging in the air. A HOMOGENEOUS volume inside each billow (constant density, so
    Cycles samples it in one step instead of marching through noise: the noise-driven wall cost hours a frame), so the
    billows read soft at their edges and solid at their hearts, lit gold on top by the sun and brown underneath"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (*K.lin(col), 1); pv.inputs["Density"].default_value = dens
    pv.inputs["Anisotropy"].default_value = 0.25
    # a dense dust cloud is bright inside from light bouncing around in it; the renderer's volume bounces are off (they
    # cost minutes a frame), so the bounce light it would have is given back as a faint glow of its own colour
    pv.inputs["Emission Color"].default_value = (*K.lin(col), 1); pv.inputs["Emission Strength"].default_value = glow
    nt.links.new(pv.outputs[0], out.inputs["Volume"])
    return m


def haboob(s, name, W, yc, y0, y1, H, x_from, x_to, t0=0.0, t1=1.0, r=None, lean=0.28, depth=None, seed=1, col="#A9825A", dens=0.06,
           along=None, z0=-2.0):
    """THE WALL OF DUST as a thing with a FRONT: a cliff of billowing cauliflower lumps from y0 to y1 (away from the
    lens), H high, its top edge torn and its upper billows curling forward over its own foot, the rest of the storm
    banked up behind it. It rolls along `along` (default across the lens, +x) from x_from to x_to between t0 and t1,
    and its billows keep boiling as it comes."""
    rnd = random.Random(seed); m = haboob_mat(f"haboob {col} {dens}", col, dens)
    r = r or H / 9.0; depth = depth or H * 1.2
    rt, fh, _ = basis(s); ax = (along or rt).normalized(); side = Vector((-ax.y, ax.x, 0)).normalized()
    if side.dot(fh) < 0: side = -side
    root = _E(name); lumps = []; L = depth
    ny = max(3, int((y1 - y0) / (r * 1.15))); rows = max(3, int(H / (r * 0.95)))
    pts = []
    for i in range(rows + 1):                               # its FRONT: the leading face, curling forward as it climbs
        zr = H * i / rows
        for j in range(ny + 1):
            pts.append((lean * zr, y0 + (y1 - y0) * (j + rnd.uniform(-0.35, 0.35)) / ny, zr, i == rows))
    nx = max(3, int(L / (r * 1.1)))
    for c in range(1, nx + 1):                              # its FLANK toward the lens: the wall itself, banked back from the front
        xb = -L * c / nx; hc = H * (0.8 + 0.25 * rnd.random())
        for i in range(rows + 1):
            zr = hc * i / rows
            pts.append((xb + lean * zr * 0.4, y0 + rnd.uniform(-0.4, 0.4) * r, zr, i == rows))
        for j in range(1, 4):                               # and its top, ragged, going away
            pts.append((xb + rnd.uniform(-0.5, 0.5) * r, y0 + (y1 - y0) * j / 4.0, hc, True))
    for xx, yy, zr, top in pts:
        k = zr / max(H, 1e-3)
        rr = r * (0.8 + 0.8 * k) * rnd.uniform(0.85, 1.3)
        xx += rnd.uniform(-0.35, 0.35) * rr
        zz = z0 + zr + rnd.uniform(-0.2, 0.2) * rr + (rnd.uniform(0.0, 0.5) * rr if top else 0.0)
        l_ = K.sph(f"{name} billow", (0, 0, 0), 1.0, m, scale=(rr * rnd.uniform(0.85, 1.1), rr * rnd.uniform(0.9, 1.2), rr * rnd.uniform(0.55, 0.8)), seg=18, ring=10)
        _P(l_, root); l_.location = tuple(ax * xx + side * yy + Vector((0, 0, zz)))
        l_.rotation_euler = (rnd.uniform(0, 6.3), rnd.uniform(0, 6.3), rnd.uniform(0, 6.3))
        sc = Vector(l_.scale); g = rnd.uniform(1.05, 1.2); sp = rnd.uniform(-0.6, 0.6)
        l_.scale = sc * 0.92; l_.keyframe_insert("scale", frame=D._F(s.T(0.0)))
        l_.scale = sc * g; l_.keyframe_insert("scale", frame=D._F(s.T(1.0)))
        e0 = Euler(l_.rotation_euler); l_.keyframe_insert("rotation_euler", frame=D._F(s.T(0.0)))
        l_.rotation_euler = (e0.x + sp, e0.y, e0.z + sp * 0.5); l_.keyframe_insert("rotation_euler", frame=D._F(s.T(1.0)))
        lumps.append(l_)
    for l_ in lumps:
        ad = l_.animation_data
        if ad and ad.action:
            for fc in D_fcurves(ad.action):
                for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    p0 = ax * x_from; p1 = ax * x_to
    root.location = p0; root.keyframe_insert("location", frame=D._F(s.T(0.0)))
    root.location = p0; root.keyframe_insert("location", frame=D._F(s.T(t0)))
    root.location = p1; root.keyframe_insert("location", frame=D._F(s.T(t1)))
    if root.animation_data and root.animation_data.action:
        for fc in D_fcurves(root.animation_data.action):
            for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    caused(s, *lumps)
    for l_ in lumps: l_.visible_shadow = True
    return root, lumps


def D_fcurves(action):
    return FX._fcurves(action)


# ======================================================================================================= shot 1


# ======================================================================================================= the jellyfish
def ease(u): u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


def frame(s, world=False):
    """local ground coordinates: x across the lens, y away from it, Data at the origin (world=True: the world's own
    axes, for a built room, whose walls stand on them)"""
    rt, fh, yc = basis(s)
    if world: rt, fh, yc = Vector((1, 0, 0)), Vector((0, 1, 0)), 0.0
    def W(x, y, z=0.0): return rt * x + fh * y + Vector((0, 0, z))
    def ob(name, x, y, z, sx, sy, sz, m, bev=0.01):
        o = K.box(name, tuple(W(x, y, z)), (sx, sy, sz), m, bev=bev); o.rotation_euler = (0, 0, yc); return o
    return W, ob, yc


def facing(fh_vec):
    """the yaw that turns a person() (front -Y) to look along fh_vec"""
    return math.atan2(fh_vec.x, -fh_vec.y)


def worker(name, loc, yaw, vest="#E8781E", helmet="#F2F2EE", h=1.2):
    """a plant engineer: a person() in a hi-vis vest with a reflective band and a hard hat"""
    p = person(name, "#2E3A4A", pants="#2A3038", skin="#C89A7A", hair="#3A2A1E", h=h); k = h / 1.2
    vm = _mat(f"vest {vest}", vest, rough=0.6); band = _mat("vest reflective band", "#DADCD6", rough=0.3, metal=0.3)
    LK.capsule(name + " vest", (0, 0, 0.6 * k), (0, 0, 0.8 * k), 0.14 * k, vm, parent=p, seg=16)
    LK.cyl(name + " vest band", (0, 0, 0.66 * k), 0.142 * k, 0.03 * k, band, v=20, parent=p)
    hm = _mat(f"hard hat {helmet}", helmet, rough=0.3)
    LK.sph(name + " hard hat", (0, 0.0, 1.1 * k), 0.105 * k, hm, scale=(1.0, 1.05, 0.7), parent=p, seg=20, ring=10)
    LK.cyl(name + " hard hat brim", (0, -0.02 * k, 1.07 * k), 0.12 * k, 0.012 * k, hm, v=20, parent=p)
    p.location = tuple(loc); p.rotation_euler = (0, 0, yaw)
    return p


def concrete(name="quay concrete", tint="#A8A49C", scale=2.0):
    return FX.ph_mat("concrete_floor_02", scale=scale, tint=tint, name=name, bump=1.0)


def wallcrete(name="wall concrete", tint="#9A968E"):
    return FX.ph_mat("concrete_wall_008", scale=2.5, tint=tint, name=name, bump=1.0)


def steel(name="grate steel", col="#59616A"):
    return _mat(name, col, rough=0.38, metal=0.85)


def emissive(name, col, strength):
    m = bpy.data.materials.get(name)
    if m: return m
    m = K.mat(name, col, rough=0.4); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*K.lin(col), 1); b.inputs["Emission Strength"].default_value = strength
    return m


def dim(s, m, keys, full):
    """a lit material's glow, keyed: keys [(t, 0..1)] shares of the shot"""
    b = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for t, v in keys: b.default_value = full * v; b.keyframe_insert("default_value", frame=D._F(s.T(t)))



DUST = (0.56, 0.43, 0.29)              # the one colour of Illinois topsoil in the air, in every shot


def glassm(): return _mat("tower glass", "#34465A", rough=0.08, metal=0.55)


def tower(name, W, yc, x, y, w, d, h, wall, z0=-28.0, band=1.7):
    """an office tower standing up from the street far below the roof: a shaft with rows of dark glass on its faces"""
    q = W(x, y, 0); H = h - z0
    o = K.box(name, (q.x, q.y, z0 + H / 2), (w, d, H), wall, bev=0.05); o.rotation_euler = (0, 0, yc)
    g = glassm(); z = max(z0, -6.0) + 0.6; k = 0
    while z < h - 0.6:
        for face, (fx, fy, sx, sy) in enumerate(((0, -d / 2 - 0.02, w * 0.92, 0.04), (-w / 2 - 0.02, 0, 0.04, d * 0.92))):
            p = W(x + fx, y + fy, 0); b = K.box(f"{name} glass {k} {face}", (p.x, p.y, z), (sx, sy, band * 0.55), g, bev=0.0); b.rotation_euler = (0, 0, yc)
        z += band; k += 1
    p = W(x, y, 0); K.box(f"{name} crown", (p.x, p.y, h + 0.25), (w * 0.7, d * 0.7, 0.5), wall, bev=0.03).rotation_euler = (0, 0, yc)
    return o


def dust_wall(s, name, W, y0, y1, x=0.0, w=16.0, h=34.0, z=-10.0, dens=2.2, t0=0.0, t1=1.0, col=DUST, seed=0.0, keys=None, n=None):
    """the storm front: a towering brown WALL of soil, `w` wide across the lens, made of billowing columns shoulder
    to shoulder (one column reads as a tornado), that rolls in toward the lens from y0 to y1 between t0 and t1"""
    n = n or max(3, int(w / 7.0)); cw = w / n; vs = []
    for k in range(n):
        xx = x - w / 2 + cw * (k + 0.5); hh = h * (0.85 + 0.3 * ((k * 0.618 + seed) % 1.0)); yy = y0 + 3.0 * math.sin(k * 2.1 + seed)
        v = FX.gas(f"{name} {k}", tuple(W(xx, yy, z)), w=cw * 1.3, h_fire=0.3, h_smoke=hh, lean=(0.0, 0.0), seed=seed + k * 3.7, fire=0.0,
                   smoke_d=dens, smoke=col, rise=0.5, keys=keys or [(0.0, 0.8), (s.T(1.0), 1.0)], flame_d=0.0, spread=0.3, foot=0.02 * hh)
        p0 = v.location.copy(); off = W(xx, y1, z) - W(xx, y0, z)
        s.move(v, [(t0, p0, None), (t1, p0 + off, None)], by="wind", ease=False)
        v.visible_shadow = False; vs.append(v)
    caused(s, *vs)
    return vs


# ======================================================================================================= shot 1
def shot1():
    """FEELING: awe turning to fear (score: epic). TECHNIQUE: low angle, held still; the wall does the moving. Late
    afternoon on a Chicago office roof, the Loop all round and the black Willis Tower dead centre: a sharp-edged brown
    wall of dust twice the tower's height comes in across the city, its front reaches the tower, eats it top to bottom
    and the towers either side, and rolls over the roof; Data whirls round at it, throws his arms up and is blown
    stumbling back as the dust curls over him"""
    s = D.Shot(globals(), "chicago_rooftop_dust_wall_skyline")
    s.sky("day", sun_az=50)
    s.hero(u=0.3, height=0.22, face_v=0.28, cam_h=0.4, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    deck = FX.ph_mat("gravel_floor_02", scale=1.4, tint="#8C8780", name="roof gravel")
    ob("roof deck", 1.0, -1.1, -0.15, 16.0, 5.0, 0.3, deck, bev=0.0)
    par = wallcrete("parapet brick", "#8A5A48")
    ob("roof parapet", 1.0, 1.5, 0.3, 16.0, 0.3, 0.9, par, bev=0.02)
    ob("roof parapet cap", 1.0, 1.5, 0.78, 16.2, 0.4, 0.06, _mat("parapet cap", "#B8B2A6", rough=0.6), bev=0.01)
    hv = steel("rooftop unit steel", "#9EA2A4")
    ob("rooftop unit", 3.6, 0.6, 0.4, 1.4, 0.9, 0.8, hv, bev=0.04)
    for k in range(3): ob(f"rooftop unit fan {k}", 3.2 + 0.4 * k, 0.6, 0.82, 0.3, 0.3, 0.04, _mat("fan grille", "#2C3034", rough=0.5, metal=0.6), bev=0.0)
    for k, y in enumerate((0.9, 1.05)): ob(f"rooftop conduit {k}", 1.5, y, 0.03, 9.0, 0.05, 0.05, steel("conduit grey", "#8A8E90"), bev=0.01)
    # the Loop: towers of every height across the frame, nearest first
    walls = [wallcrete(f"tower stone {k}", c) for k, c in enumerate(("#B8AE9E", "#8E949A", "#C9C2B4", "#6E747A", "#A89A86"))]
    TW = [(-30, 60, 12, 12, 24), (-14, 75, 14, 14, 38), (2, 95, 12, 12, 52), (16, 62, 12, 13, 28), (30, 80, 14, 14, 44),
          (44, 66, 12, 12, 22), (58, 90, 16, 16, 56), (-44, 85, 14, 14, 32), (72, 70, 12, 12, 30),
          (-22, 110, 12, 12, 46), (36, 115, 12, 12, 40), (24, 48, 10, 10, 30), (-8, 52, 10, 10, 26), (40, 56, 11, 11, 36)]
    tows = [tower(f"loop tower {k}", W, yc, 1.6 * x, 2.2 * y, w, d, h, walls[k % 5], z0=-40.0, band=3.2) for k, (x, y, w, d, h) in enumerate(TW)]
    K.cyl("water tank", tuple(W(-8.5, 9.0, 3.6)), 1.1, 2.2, _mat("water tank wood", "#6A4A32", rough=0.8), v=24)
    K.sph("water tank roof", tuple(W(-8.5, 9.0, 4.7)), 1.15, _mat("water tank roof", "#3A3230", rough=0.7), scale=(1, 1, 0.45), seg=24, ring=8)
    for dx in (-0.7, 0.7):
        for dy in (-0.7, 0.7): K.cyl("water tank leg", tuple(W(-8.5 + dx, 9.0 + dy, 1.2)), 0.06, 2.6, steel(), v=8)
    ob("neighbour roof", -8.5, 9.0, -0.4, 7.0, 6.0, 0.8, par, bev=0.02)
    # THE WILLIS TOWER: black, nine bundled tubes stepping back as they rise, two white antennas on top
    wl = _mat("willis black", "#16181C", rough=0.35, metal=0.4); wx, wy = 20.0, 330.0
    SK = ((0, 0, 108), (1, 0, 90), (-1, 0, 90), (0, 1, 66), (0, -1, 108), (1, 1, 50), (-1, -1, 66), (1, -1, 90), (-1, 1, 50))
    willis = []
    for i, j, h in SK:
        q = W(wx + 7.0 * i, wy + 7.0 * j, 0); H = h + 40.0
        o = K.box(f"willis tower tube {i} {j}", (q.x, q.y, -40.0 + H / 2), (7.0, 7.0, H), wl, bev=0.05); o.rotation_euler = (0, 0, yc); willis.append(o)
        for zz in range(-30, int(h) - 2, 4):
            g = K.box(f"willis tower band {i} {j} {zz}", (q.x, q.y, zz + 1.6), (7.06, 7.06, 0.25), _mat("willis band", "#3A3E44", rough=0.3, metal=0.6), bev=0.0); g.rotation_euler = (0, 0, yc)
    for dx in (-2.0, 2.0):
        q = W(wx + dx, wy - 7.0, 0); willis.append(K.cyl("willis tower antenna", (q.x, q.y, 108 + 12.0), 0.35, 24.0, _mat("antenna white", "#E8E8E4", rough=0.4), v=8))
    # THE WALL: sharp-edged, twice the tower's height, far behind it at the start; it reaches the tower at the middle of
    # the shot, swallows it, and rolls over the roof at the end
    # THE WALL, already on the city when the shot opens: its front stands over the left of the skyline, the first towers
    # already gone inside it, and it rolls right across the Loop, eating the towers one after another
    hroot, wall = haboob(s, "fx dust wall", W, yc, 130.0, 900.0, 300.0, -110.0, 40.0, r=22.0, lean=0.3, seed=2, depth=900.0, col="#E0B886", dens=0.16)
    TH = 0.8
    for k, (x, y, tt) in enumerate(((-3.0, 1.0, 0.62), (-1.2, 0.8, 0.72), (0.6, 0.9, TH))):          # the first gusts come over the parapet
        s.dust(W(x, y, 0.9), tt, w=2.2, h=1.6, dur=1.6, col=DUST, dens=1.4, seed=3 + k)
    # a newspaper torn off a roof somewhere comes tumbling past him in the gale
    np_ = K.box("newspaper", tuple(W(-3.2, 0.9, 1.6)), (0.36, 0.26, 0.004), _mat("newsprint", "#D8D4C8", rough=0.8), bev=0.0)
    s.move(np_, [(0.0, W(-3.2, 0.9, 1.6), (0, 0, 0)), (0.3, W(-3.2, 0.9, 1.6), (20, 0, 0)), (0.42, W(-1.2, 0.5, 1.2), (160, 60, 40)),
                 (0.52, W(0.8, 0.2, 1.55), (330, 120, 90)), (0.66, W(3.6, -0.6, 2.4), (540, 200, 160)), (1.0, W(3.6, -0.6, 2.4), (540, 200, 160))], by="wind", ease=False)
    s.appear(np_, 0.66, False)
    caused(s, np_); wall = wall + [np_]
    s.act([(0.02, "look", W(-30.0, 200.0, 80.0)), (0.05, "face", "surprised"), (0.25, "whoa", None, 1.0), (0.45, "face", "alarmed"),
           (0.5, "step", (-0.06, -0.3), 0.9), (0.55, "look", W(0.0, 200.0, 70.0), 1.6), (TH, "face", "alarmed")])
    nm = ["roof", "rooftop", "loop tower", "willis tower", "water tank", "neighbour roof", "fx ", "newspaper"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("late afternoon on a Chicago office roof: a billowing brown wall of dust three times the skyscrapers' height already stands over the left of the skyline and rolls right across the Loop, swallowing the towers one after another, while a newspaper tumbles past Data in the gale and the first gusts blow over the parapet at him",
              tows + willis + wall, 0.0, 1.0, moves=wall)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """FEELING: danger, blindness (score: danger). TECHNIQUE: close on Data, held still; the road behind him does the moving.
    the interstate into Chicago at the moment the storm reaches it: Data on the shoulder beside his car with its
    hazards blinking, the stopped traffic in front of him with its brake lights on; the brown wall comes down the
    highway and swallows the cars one after another, their lights dying in it, while he waves his torch at the cars
    behind to stop, and it rolls over him"""
    s = D.Shot(globals(), "interstate55_shoulder_brown_out")
    s.sky("day", sun_az=50)
    s.hero(u=0.2, height=0.3, face_v=0.34, cam_h=0.65, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("grass", area=(-30, 30, -6, 120), tint="#9A9468")
    A = W(2.6, -8.0); B = W(2.6, 170.0)
    FX.road(a=(A.x, A.y), b=(B.x, B.y), width=3.2, line=True, shoulders=0.8, seed=2, z=0.01, name="interstate north")
    A2 = W(-5.4, -8.0); B2 = W(-5.4, 170.0)
    FX.road(a=(A2.x, A2.y), b=(B2.x, B2.y), width=3.2, line=True, shoulders=0.8, seed=5, z=0.01, name="interstate south")
    med = _mat("median barrier", "#B4B0A6", rough=0.8)
    for k in range(40): ob(f"median barrier {k}", -1.4, -2.0 + 4.2 * k, 0.17, 0.22, 4.1, 0.34, med, bev=0.03)
    # light poles down the median
    pm = steel("light pole", "#7E8286")
    for k in range(16):
        q = W(-1.4, 4.0 + 8.0 * k, 0); K.cyl(f"light pole {k}", (q.x, q.y, 2.6), 0.05, 5.2, pm, v=10)
        ob(f"light pole arm {k}", -0.6, 4.0 + 8.0 * k, 5.15, 1.6, 0.08, 0.06, pm, bev=0.005)
    for k in range(10):
        q = W(6.2, 10.0 + 9.0 * k, 0); K.cyl(f"verge light pole {k}", (q.x, q.y, 2.6), 0.05, 5.2, pm, v=10)
        ob(f"verge light pole arm {k}", 5.4, 10.0 + 9.0 * k, 5.15, 1.6, 0.08, 0.06, pm, bev=0.005)
    # an overpass across both carriageways, billboards on the verge, the city's towers far up the road
    oc = wallcrete("overpass concrete", "#A8A49A")
    ob("overpass deck", -1.0, 30.0, 3.4, 26.0, 2.2, 0.6, oc, bev=0.05)
    ob("overpass parapet", -1.0, 29.0, 3.95, 26.0, 0.2, 0.5, oc, bev=0.02)
    for x in (-8.8, -1.4, 5.8):
        ob(f"overpass pier {x}", x, 30.0, 1.6, 0.6, 1.4, 3.2, oc, bev=0.04)
    gsm = _mat("sign green", "#1E6A3A", rough=0.5); wm = _mat("sign white", "#F0F0EA", rough=0.5)
    ob("overpass sign", 2.6, 28.85, 3.3, 3.0, 0.08, 1.0, gsm, bev=0.02)
    ob("overpass sign border", 2.6, 28.8, 3.3, 3.1, 0.04, 1.1, wm, bev=0.01)
    ob("overpass sign arrow", 2.6, 28.78, 3.05, 0.14, 0.04, 0.45, wm, bev=0.01)
    for k, (x, y, c) in enumerate(((8.0, 14.0, "#C8362A"), (9.0, 44.0, "#2A6AB0"), (-10.5, 22.0, "#E0A020"))):
        q = W(x, y, 0); K.cyl(f"billboard post {k}", (q.x, q.y, 2.2), 0.08, 4.4, pm, v=10)
        ob(f"billboard face {k}", x, y, 4.6, 3.6, 0.12, 1.8, _mat(f"billboard {c}", c, rough=0.6), bev=0.02)
        ob(f"billboard frame {k}", x, y + 0.08, 4.6, 3.8, 0.1, 2.0, _mat("billboard back", "#3A3E42", rough=0.6), bev=0.02)
    tw = wallcrete("far tower", "#7E8894")
    for k, (x, y, w_, h_) in enumerate(((-14, 150, 8, 40), (-4, 165, 9, 62), (6, 155, 8, 48), (16, 170, 10, 75), (26, 150, 8, 36), (-24, 160, 9, 52))):
        tower(f"far tower {k}", W, yc, x, y, w_, w_, h_, tw, z0=0.0, band=3.0)
    for k in range(14):
        q = W(-16.0 + (k % 7) * 1.2 - 3, 6.0 + 7.0 * k, 0)
        K.sph(f"verge tree {k}", (q.x - 4, q.y, 1.6), 1.2, _mat("tree green dusty", "#5E6A3E", rough=0.9), scale=(1, 1, 1.2), seg=12, ring=8)
    # the stopped traffic, tails to him, brake lights on
    # the traffic: still DRIVING north into the city at the start; as the wall reaches each car its brake lights come
    # on and it swerves blind onto the shoulder and stops, one after another down the road toward him
    cars = []
    lanes = ((2.0, 13.0, "pickup"), (3.3, 17.0, "van"), (2.0, 22.0, "hatch"),
             (3.3, 27.0, "suv"), (2.0, 33.0, "hatch"), (3.3, 40.0, "pickup"), (2.0, 48.0, "suv"), (3.3, 56.0, "hatch"))
    for k, (x, y, kind) in enumerate(lanes):
        c = FXV.car(f"stopped car {k}", tuple(W(x, y, 0)), yaw=facing(fh), kind=kind, lights=True, brake=True, seed=10 + k, power=40.0)
        r_ = c["root"]; cars.append(r_)
        tb = max(0.06, (110.0 - y) / 100.0 - 0.12)           # the far cars are hit first: the wall comes down the road
        xs = 0.6 if x < 2.6 else 4.7; ya = math.degrees(facing(fh)); sw = 14.0 if x < 2.6 else -14.0
        s.move(r_, [(0.0, W(x, y - 9.0, 0), (0, 0, ya)), (tb, W(x, y - 2.0, 0), (0, 0, ya)), (tb + 0.08, W((x + xs) / 2, y - 0.6, 0), (0, 0, ya + sw)),
                    (tb + 0.16, W(xs, y, 0), (0, 0, ya)), (1.0, W(xs, y, 0), (0, 0, ya))], by="self")
    # oncoming traffic on the far side, headlights on in the gloom
    for k, (x, y) in enumerate(((-4.6, 20.0), (-6.0, 34.0), (-4.6, 52.0))):
        c = FXV.car(f"oncoming car {k}", tuple(W(x, y, 0)), yaw=facing(-fh), kind="hatch", lights=True, seed=30 + k, power=80.0)
        cars.append(c["root"])
    # THE CAR IN FRONT OF HIM: driving north in the right lane when the wall hits; it brakes, swerves blind onto the
    # shoulder and stops with its hazards going, its driver's hands up on the glass
    mine = FXV.car("stranded car", tuple(W(3.3, 2.0, 0)), yaw=facing(fh), kind="hatch", col="#B02A22", lights=True, brake=True, seed=4, power=60.0)
    ya = math.degrees(facing(fh)); TS = 0.42
    s.move(mine["root"], [(0.0, W(3.3, 2.0, 0), (0, 0, ya)), (TS, W(3.3, 6.2, 0), (0, 0, ya)), (TS + 0.1, W(4.1, 7.2, 0), (0, 0, ya - 16)),
                          (TS + 0.2, W(4.75, 7.7, 0), (0, 0, ya - 4)), (1.0, W(4.75, 7.7, 0), (0, 0, ya - 4))], by="self")
    drv = _E("stranded car driver", parent=mine["root"])
    LK.sph("stranded car driver head", (0.3, 0.05, 0.95), 0.12, _mat("driver silhouette", "#1A1C20", rough=0.7), parent=drv, seg=14, ring=8)
    for sx in (-1, 1):
        LK.capsule("stranded car driver arm", (0.3 + 0.16 * sx, 0.0, 0.78), (0.3 + 0.2 * sx, 0.45, 1.02), 0.035, _mat("driver silhouette", "#1A1C20", rough=0.7), parent=drv, seg=10)
    hz = emissive("hazard amber", "#FFA01E", 0.0)
    hzl = list(mine["tail"])
    for o in hzl:
        o.data.materials.clear(); o.data.materials.append(hz)
    b_ = hz.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f in range(1, s.NF + 1):
        x = (f - 1) / s.NF; on = x > TS + 0.08 and int((x - TS) * s.NF / (0.5 * D.FPS)) % 2 == 0
        b_.default_value = 14.0 if (x <= TS + 0.08 or on) else 0.0; b_.keyframe_insert("default_value", frame=f)
    caused(s, mine["root"], *hzl)
    cars.append(mine["root"])
    # THE WALL comes down the highway at them
    hroot, wall = haboob(s, "fx dust wall", W, yc, -70.0, 70.0, 55.0, -190.0, -14.0, r=7.0, lean=0.25, seed=7, depth=160.0,
                         along=-fh, col="#D8AE7C", dens=0.2)
    for k, (x, y, tt) in enumerate(((3.0, 14.0, 0.8), (1.0, 8.0, 0.9))):
        s.dust(W(x, y, 0.1), tt, w=3.0, h=1.6, dur=1.8, col=DUST, dens=1.0, seed=20 + k)
    # an overhead sign gantry across the northbound lanes, near
    gsm2 = _mat("gantry sign green", "#1E6A3A", rough=0.5)
    for x in (0.6, 4.6):
        q = W(x, 11.0, 0); K.cyl(f"sign gantry post {x}", (q.x, q.y, 2.3), 0.08, 4.6, pm, v=10)
    ob("sign gantry beam", 2.6, 11.0, 4.5, 4.4, 0.16, 0.2, pm, bev=0.01)
    ob("sign gantry board", 2.0, 10.9, 3.9, 2.4, 0.08, 1.1, gsm2, bev=0.02)
    ob("sign gantry board 2", 3.9, 10.9, 3.9, 1.3, 0.08, 1.1, gsm2, bev=0.02)
    for txt, x, z, sz in (("CHICAGO", 2.0, 4.05, 0.42), ("55 NORTH", 2.0, 3.6, 0.26), ("EXIT 1", 3.9, 3.9, 0.3)):
        q = W(x, 10.84, z); K.text(f"sign gantry words {txt}", txt, (q.x, q.y, q.z), sz, (math.pi / 2, 0, yc), _mat("sign white", "#F0F0EA", rough=0.5), extrude=0.004)
    # HIS torch: up and waving at the cars behind him to stop
    tor = _E("torch")
    tm = _mat("torch body", "#E2B22A", rough=0.4)
    tb = K.cyl("torch barrel", (0, 0, 0), 0.025, 0.16, tm, rot=(math.pi / 2, 0, 0), v=14); _P(tb, tor); tb.location = (0, 0.04, 0)
    tl = K.cyl("torch lens", (0, 0, 0), 0.03, 0.01, emissive("torch lens", "#FFF4D6", 6.0), rot=(math.pi / 2, 0, 0), v=14); _P(tl, tor); tl.location = (0, 0.125, 0)
    bl = bpy.data.lights.new("torch beam", 'SPOT'); bl.energy = 300.0; bl.spot_size = math.radians(30); bl.spot_blend = 0.4; bl.color = (1.0, 0.95, 0.85)
    bo = bpy.data.objects.new("torch beam", bl); bpy.context.collection.objects.link(bo); _P(bo, tor); bo.location = (0, 0.13, 0); bo.rotation_euler = (-math.pi / 2, 0, 0)
    tor.rotation_euler = (0.12, 0, yc)                      # it shines up the road, into the wall
    s.act([(0.5, "step", his_step(s, 0.5, 0.17), 0.9)])        # he steps out toward the road with it
    UP = (0.85, 0.5, -0.05)
    keys = [(0.0, (0.5, 0.45, -0.3))] + [(0.3 + i / s.NF, UP) for i in range(0, int(0.7 * s.NF))] + [(1.0, UP)]
    s.handle(tor, keys, side="R", back=None, both=False)
    # the beam, made after the grip so it is not counted as part of what his hand holds
    bm_ = bpy.data.materials.new("torch beam glow"); bm_.use_nodes = True; nt = bm_.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    o_ = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader"); gc = nt.nodes.new("ShaderNodeTexCoord"); sp_ = nt.nodes.new("ShaderNodeSeparateXYZ")
    rp = nt.nodes.new("ShaderNodeMapRange"); rp.inputs["From Min"].default_value = 0.0; rp.inputs["From Max"].default_value = 1.0
    rp.inputs["To Min"].default_value = 1.0; rp.inputs["To Max"].default_value = 0.9
    em.inputs["Color"].default_value = (1.0, 0.93, 0.78, 1); em.inputs["Strength"].default_value = 1.4
    nt.links.new(gc.outputs["Generated"], sp_.inputs[0]); nt.links.new(sp_.outputs[2], rp.inputs["Value"])
    nt.links.new(rp.outputs[0], mx.inputs["Fac"]); nt.links.new(em.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o_.inputs["Surface"])
    bm_.blend_method = 'BLEND' if hasattr(bm_, "blend_method") else None
    bmesh_ = __import__("bmesh"); bmm = bmesh_.new(); bmesh_.ops.create_cone(bmm, cap_ends=False, segments=20, radius1=0.025, radius2=0.28, depth=2.6)
    me = bpy.data.meshes.new("torch beam cone"); bmm.to_mesh(me); bmm.free(); me.materials.append(bm_)
    # the beam rides on the lens but keeps pointing up the road whatever way his wrist turns the torch
    bhold = _E("torch beam mount"); cc = bhold.constraints.new("COPY_LOCATION"); cc.target = tl
    cone = bpy.data.objects.new("torch beam cone", me); bpy.context.collection.objects.link(cone); _P(cone, bhold)
    cone.location = tuple((fh * math.cos(0.85) + rt * math.sin(0.85)) * 1.33 + Vector((0, 0, 0.08))); cone.rotation_euler = (-math.pi / 2 + 0.06, 0, yc - 0.85); cone.visible_shadow = False
    s.act([(0.02, "look", W(2.5, 40.0, 3.0), 1.0), (0.05, "face", "alarmed"), (0.45, "look", mine["root"], 1.0), (0.5, "face", "worried"),
           (0.75, "look", W(2.0, 20.0, 3.0), 1.0), (0.78, "face", "alarmed")])
    caused(s, tor)
    s.shake(0.86, amp=0.02, dur=0.6)
    nm = ["interstate", "median", "light pole", "sign gantry", "semi truck", "overpass", "billboard", "far tower", "verge tree", "stopped car", "oncoming car", "stranded car", "torch", "fx ", "grass", "sign gantry"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("on the interstate into Chicago under a CHICAGO sign, a towering billowing brown wall of dust comes down the highway swallowing the cars and the sign; the blue car in front of Data brakes blind, swerves onto the shoulder and stops with its hazards blinking, its driver's hands up on the glass, while Data shines his torch up the road and the beam dies a few metres into the brown",
              cars + wall + [tor], 0.0, 1.0, moves=wall + [tor])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """FEELING: history, loss (score: loss). TECHNIQUE: wide and held still; the farm comes apart in it.
    April 1934, a Dust Bowl farmstead on the plains under a sepia sky: a farmhouse and a red barn already half
    buried in drifted dirt, the fence line sinking under it, a windmill spinning hard in the gale. A black roller of
    dust a hundred metres high comes over the farm; Data hauls the windmill's brake lever down and the wheel stops
    as the drifts climb the fence and the barn wall, and the roller swallows the farm and hits him"""
    s = D.Shot(globals(), "dust_bowl_1934_farmstead_buried")
    s.sky("sunset", sun_az=-60)
    s.hero(u=0.24, height=0.15, face_v=0.24, cam_h=0.7, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    zf = lambda x, y: (0.08 * FX.fbm(x * 0.2, y * 0.2, 3) + 0.05 * math.sin(y * 4.2 + 0.6 * x + 0.8 * math.sin(x * 0.7))
                       + (0.5 * math.exp(-((x - 6) ** 2) / 30.0) if y > 6 else 0.0))
    s.ground("sand", area=(-40, 40, -6, 120), zfn=zf, tint="#A88A66", step=0.2)
    # the yard is half buried: a walking plow, a pail, a wagon wheel and fallen fence posts poke out of the drift
    rust = _mat("rusted iron", "#5A3A26", rough=0.8, metal=0.4); wood = _mat("grey weathered wood", "#7A6E60", rough=0.9)
    for k, (x, y, a_) in enumerate(((-1.6, 2.2, 0.4), (1.8, 2.8, -0.6), (-2.8, 3.6, 1.1), (2.9, 1.6, 0.2), (0.6, 4.2, -1.2))):
        q = W(x, y, 0.06); po = K.box(f"yard fallen post {k}", (q.x, q.y, q.z), (1.4, 0.12, 0.12), wood, bev=0.01); po.rotation_euler = (0.1, 0.15, yc + a_)
    q = W(-2.2, 2.9, 0.0); wh = K.cyl("yard wagon wheel", (q.x, q.y, 0.3), 0.45, 0.06, wood, v=24); wh.rotation_euler = (1.2, 0, yc + 0.5)
    for j in range(6):
        sp = K.box("yard wagon wheel spoke", (q.x, q.y, 0.3), (0.86, 0.04, 0.04), rust, bev=0.0); sp.rotation_euler = (1.2, j * 0.52, yc + 0.5)
    q = W(2.3, 3.4, 0.05); K.cyl("yard pail", (q.x, q.y, 0.12), 0.14, 0.24, rust, v=16).rotation_euler = (0.9, 0.2, yc)
    q = W(1.2, 2.0, 0.1); pw = K.box("yard plow beam", (q.x, q.y, 0.15), (1.2, 0.08, 0.08), rust, bev=0.01); pw.rotation_euler = (0, 0.25, yc - 0.4)
    for j in (-1, 1):
        hd = K.box("yard plow handle", (q.x + 0.4 * j * rt.x, q.y + 0.4 * j * rt.y, 0.35), (0.04, 0.7, 0.04), wood, bev=0.0); hd.rotation_euler = (0.7, 0, yc - 0.4)
    for k in range(14):
        q = W(-5.0 + 0.8 * k, 1.2 + 2.6 * ((k * 5) % 3), 0.0)
        for j in range(4):
            t_ = K.box("yard dead grass", (q.x + 0.06 * j, q.y, 0.08), (0.012, 0.012, 0.18), _mat("dead grass", "#9A845E", rough=0.9), bev=0.0); t_.rotation_euler = (0.3 * math.sin(j + k), 0.4 * math.cos(j * 2 + k), 0)
    hs = FX.house("farmhouse", tuple(W(1.2, 8.5, 0)), yaw=yc + 0.3, w=4.2, d=3.6, storeys=1, wall="#D8CCB0", roof="#5A4A3E", seed=11, weather=0.9)
    bn = FX.house("barn", tuple(W(9.0, 15.0, 0)), yaw=yc - 0.2, w=6.0, d=5.0, storeys=1, base=0.3, wall="#8E3A2A", roof="#4A4038", seed=12, weather=0.95, pitch=48)
    sand = FX.ph_mat("sand_01", scale=2.0, tint="#B4966E", name="drift sand", bump=1.2)
    drifts = []
    for k, (x, y, rx, ry, rz, g0_) in enumerate(((1.2, 6.3, 3.4, 1.3, 1.0, 0.45), (9.0, 12.6, 4.0, 1.4, 1.1, 0.45), (-1.0, 4.8, 6.0, 0.7, 0.55, 0.2),
                                                (3.0, 5.0, 4.0, 0.7, 0.5, 0.2), (9.0, 8.0, 4.0, 1.6, 0.8, 0.3), (-9.0, 9.0, 4.0, 1.6, 0.8, 0.3))):
        m_ = K.sph(f"drift {k}", tuple(W(x, y, 0)), 1.0, sand, scale=(rx, ry, rz * g0_), seg=28, ring=12)
        m_.rotation_euler = (0, 0, yc)
        for t, gz in ((0.0, g0_), (0.35, g0_ + 0.25 * (1 - g0_)), (1.0, 1.0)):
            m_.scale = (rx, ry, rz * gz); m_.keyframe_insert("scale", frame=D._F(s.T(t)))
        drifts.append(m_)
    caused(s, *drifts)
    # dead trees, hay bales and a stock tank in the yard
    bark = _mat("dead bark", "#4A3C30", rough=0.9)
    for k, (x, y, h_) in enumerate(((-8.0, 10.0, 4.0), (-11.0, 16.0, 5.0), (10.5, 12.0, 4.5), (12.0, 22.0, 5.5), (-6.0, 22.0, 4.5))):
        q = W(x, y, 0); K.cyl(f"dead tree {k}", (q.x, q.y, h_ / 2), 0.12, h_, bark, v=8)
        for j in range(4):
            a = j * 1.6 + k; br = K.cyl(f"dead tree {k} branch {j}", (q.x + 0.5 * math.cos(a), q.y + 0.5 * math.sin(a), h_ * (0.6 + 0.1 * j)), 0.04, 1.4, bark, v=6)
            br.rotation_euler = (0.9 * math.sin(a), 0.9 * math.cos(a), 0)
    # two big cottonwoods, killed by the drought, spread bare branches up against the oncoming roller
    for k, (x, y, h_) in enumerate(((-2.4, 5.5, 7.5), (6.8, 8.0, 9.0), (-0.5, 24.0, 12.0), (2.2, 15.0, 13.0), (4.8, 26.0, 15.0))):
        q = W(x, y, 0); K.cyl(f"dead tree big {k}", (q.x, q.y, h_ * 0.35), 0.22, h_ * 0.7, bark, v=10)
        for j in range(7):
            a = j * 0.9 + 0.4 * k; L = h_ * (0.35 - 0.02 * j); z0 = h_ * (0.45 + 0.06 * j); tilt = 0.55 + 0.08 * (j % 3)
            d = Vector((math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)))
            c = Vector((q.x, q.y, z0)) + d * (L / 2)
            br = K.cyl(f"dead tree big {k} branch {j}", tuple(c), 0.07, L, bark, v=6); br.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
            tip = Vector((q.x, q.y, z0)) + d * L
            for i in range(3):
                b_ = a + (i - 1) * 0.7; t2 = tilt * 0.6
                e = Vector((math.cos(b_) * math.sin(t2), math.sin(b_) * math.sin(t2), math.cos(t2))); l2 = L * 0.5
                tw_ = K.cyl(f"dead tree big {k} twig {j} {i}", tuple(tip + e * (l2 / 2) - d * 0.2), 0.03, l2, bark, v=5); tw_.rotation_euler = e.to_track_quat("Z", "Y").to_euler()
    # a telephone line sagging across the yard
    for k in range(5):
        q = W(-7.0 + 4.0 * k, 8.0 + 3.0 * k, 0); K.cyl(f"phone pole {k}", (q.x, q.y, 3.6), 0.1, 7.2, bark, v=8)
        ob(f"phone pole arm {k}", -7.0 + 4.0 * k, 8.0 + 3.0 * k, 6.8, 1.4, 0.08, 0.08, bark, bev=0.0)
    hay = _mat("hay bale", "#B89A5A", rough=0.9)
    for k, (x, y) in enumerate(((1.6, 6.8), (2.4, 7.1), (-5.8, 6.4), (7.2, 6.6))):
        q = W(x, y, 0.35); K.cyl(f"hay bale {k}", tuple(q), 0.38, 0.7, hay, rot=(math.pi / 2, 0, yc + 0.3 * k), v=20)
    # the fence line along the drifts, posts going under
    wood = _mat("old fence wood", "#6E5A44", rough=0.9)
    for k in range(16):
        x = -8.0 + 1.1 * k; q = W(x, 4.4, 0); K.cyl(f"fence post {k}", (q.x, q.y, 0.35), 0.04, 0.7, wood, v=8)
    for zz in (0.25, 0.5):
        ob(f"fence wire {zz}", 0.25, 4.4, zz, 16.5, 0.012, 0.012, _mat("fence wire", "#3A3632", rough=0.5, metal=0.5), bev=0.0)
    # an old truck abandoned in the yard, buried to its axles
    tr = FXV.car("old truck", tuple(W(-0.5, 5.8, -0.15)), yaw=yc + 1.2, kind="pickup", col="#3A4A3A", lights=False, seed=21, dirt=1.0)
    # the windmill in the yard spins flat out in the gale until the roller takes it
    gm = steel("windmill galvanised", "#8C9094"); TH = 5.5
    GRIP = (0.5, 0.78, 0.12)
    s.act([(0.02, "step", his_step(s, 0.02, 0.18), 0.8)])     # he staggers forward to the gate post as the wind rises
    TG = 0.3
    hp = s.hand_point("R", GRIP, TG); base = W(5.2, 10.5, 0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            K.cyl(f"windmill leg {sx} {sy}", tuple(base + rt * (0.45 * sx) + fh * (0.45 * sy) + Vector((0, 0, TH / 2))), 0.03, TH, gm, v=8)
    for zz in (1.5, 3.0, 4.5):
        K.box(f"windmill brace {zz}", (base.x, base.y, zz), (0.9, 0.9, 0.03), gm, bev=0.0).rotation_euler = (0, 0, yc)
    hub = _E("windmill wheel", loc=(base.x, base.y, TH + 0.5))
    for k in range(16):
        bl_ = K.box(f"windmill blade {k}", (0, 0, 0), (0.18, 0.012, 0.85), _mat("windmill blade", "#B8B2A6", rough=0.5, metal=0.4), bev=0.0)
        _P(bl_, hub); a_ = 2 * math.pi * k / 16; bl_.location = (0.7 * math.sin(a_), -0.05, 0.7 * math.cos(a_)); bl_.rotation_euler = (0, a_, 0)
    tail = K.box("windmill tail vane", (0, 0, 0), (0.02, 1.4, 0.6), gm, bev=0.0); _P(tail, hub); tail.location = (0, 1.0, 0)
    spin = 0.0; yh = math.atan2(fh.y, fh.x) - math.pi / 2 + 0.5
    for f in range(1, s.NF + 1):
        spin += 8.0 / D.FPS; hub.rotation_euler = (0, spin, yh); hub.keyframe_insert("rotation_euler", frame=f)
    piv = None
    # THE BLACK ROLLER comes over the farm and hits him
    hroot, wall = haboob(s, "fx black roller dust", W, yc, -60.0, 60.0, 45.0, -170.0, -12.0, r=6.0, lean=0.3, seed=4, depth=120.0,
                         along=-fh, col="#7A5638", dens=0.28)
    # the year, on the farm's own sign by the gate
    # the farm's gate sign, its post right at his hand: he hangs on to it as the roller comes
    sgn = _mat("sign board cream", "#D8CCAA", rough=0.85)
    pp = Vector((hp.x, hp.y, 0)) + fh * 0.085 + rt * 0.02
    K.cyl("farm sign post", (pp.x, pp.y, 0.65), 0.04, 1.3, wood, v=10)
    bc = pp + rt * 0.55 + fh * 0.02
    bd = K.box("farm sign board", (bc.x, bc.y, 1.0), (0.95, 0.05, 0.4), sgn, bev=0.01); bd.rotation_euler = (0, 0, yc)
    K.box("farm sign arm", tuple(pp + rt * 0.52 + Vector((0, 0, 1.25))), (1.05, 0.06, 0.06), wood, bev=0.005).rotation_euler = (0, 0, yc)
    q = bc - fh * 0.03; K.text("farm sign 1934", "1934", (q.x, q.y, 1.0), 0.32, (math.pi / 2, 0, yc), _mat("sign paint black", "#1A1612", rough=0.7), extrude=0.004)
    grip = _E("windmill grip", loc=tuple(hp))
    s.act([(0.02, "look", W(0.0, 60.0, 20.0)), (0.04, "face", "alarmed")])
    s.handle(grip, [(TG, GRIP), (1.0, GRIP)], side="R", back=None, both=False, lead=0.45)
    for k, (x, y, tt) in enumerate(((-3.0, 6.0, 0.55), (2.0, 3.0, 0.7), (0.5, 1.0, 0.84))):
        s.dust(W(x, y, 0.1), tt, w=3.0, h=1.4, dur=1.8, col=DUST, dens=1.0, seed=40 + k)
    # THE FARM BLOWS AWAY: a tin shed by the fence comes apart in the gale; its roof sheets, its boards and the fence
    # posts tear loose and tumble past him, end over end, out of the frame
    tin = _mat("shed tin", "#8A8478", rough=0.5, metal=0.6); shw = _mat("shed board", "#7A6448", rough=0.9)
    debris = []; rr = random.Random(7)
    for k in range(24):
        kind = k % 3
        x0, y0 = 0.2 + rr.uniform(0, 2.4), 7.6 + rr.uniform(0, 1.8); z0 = 2.4 + rr.uniform(0, 0.9)
        if kind == 0: o_ = K.box(f"shed roof sheet {k}", tuple(W(x0, y0, z0)), (1.2, 0.6, 0.02), tin, bev=0.0)
        elif kind == 1: o_ = K.box(f"shed board {k}", tuple(W(x0, y0, z0)), (1.0, 0.12, 0.03), shw, bev=0.005)
        else: o_ = K.cyl(f"shed fence post {k}", tuple(W(x0, y0, z0)), 0.045, 0.8, wood, v=8)
        t0_ = 0.28 + 0.02 * k; x1 = -12.0 - rr.uniform(0, 4.0); y1 = y0 - rr.uniform(3.0, 5.0); z1 = 1.5 + rr.uniform(0, 3.0)
        r0 = (0, 0, math.degrees(yc)); r1 = (rr.uniform(300, 720), rr.uniform(-300, 300), math.degrees(yc) + rr.uniform(-200, 200))
        s.move(o_, [(0.0, W(x0, y0, z0), r0), (t0_, W(x0, y0, z0), r0), (min(1.0, t0_ + 0.35), W(x1, y1, z1), r1), (1.0, W(x1, y1, z1), r1)], by="wind", ease=False)
        debris.append(o_)
    for k in range(3):                                       # the soil itself peels off the field in sheets
        s.dust(W(6.0 - 3.0 * k, 4.0 + k, 0.1), 0.38 + 0.08 * k, w=4.0, h=0.8, dur=1.6, col=(0.55, 0.4, 0.26), dens=1.4, seed=60 + k)
    s.shake(0.86, amp=0.025, dur=0.6)
    s.act([(0.45, "look", W(1.2, 8.5, 2.5), 1.0), (0.5, "face", "worried"), (0.75, "look", W(0.0, 20.0, 6.0), 1.0), (0.78, "face", "alarmed")])
    nm = ["farmhouse", "barn", "drift", "fence", "old truck", "windmill", "dead tree", "phone pole", "hay bale", "yard", "fx ", "sand", "shed", "farm sign", "windmill"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("1934 on a Dust Bowl farm, a sign by the gate reading 1934: a black billowing roller of dust rolls down on the farmhouse; its roof shingles and boards tear off and tumble past, the drifts climb the fence, while Data hangs on to the gate sign's post beside him, the farm's windmill spinning flat out behind",
              drifts + wall + debris + [hub], 0.05, 1.0, moves=wall + debris + [hub])
    return s.done()


def furrows(x, y):
    """a field plowed bare: straight ridges and furrows running away from the lens"""
    return 0.06 * math.sin(x * 9.0) + 0.02 * FX.fbm(x * 0.6, y * 0.6, 7)


def tractor(name, W, yc, x, y):
    """a green farm tractor pulling a disc harrow: big rear wheels, small fronts, a cab, an exhaust stack"""
    root = _E(name, loc=tuple(W(x, y, 0))); root.rotation_euler = (0, 0, yc)
    gr = _mat("tractor green", "#2E7A3A", rough=0.4); yl = _mat("tractor yellow", "#E2B42A", rough=0.4)
    bk = _mat("tractor tyre", "#161616", rough=0.85); gl = _mat("tractor glass", "#2A3A44", rough=0.1)
    LK.box(name + " body", (0.0, 0.0, 0.72), (1.6, 0.6, 0.5), gr, bev=0.06, parent=root)
    LK.box(name + " hood", (0.55, 0.0, 0.9), (0.9, 0.5, 0.3), gr, bev=0.06, parent=root)
    LK.box(name + " grille", (1.0, 0.0, 0.8), (0.04, 0.44, 0.34), _mat("grille dark", "#222222", rough=0.5), bev=0.01, parent=root)
    LK.box(name + " cab roof", (-0.45, 0.0, 1.9), (0.9, 0.9, 0.06), gr, bev=0.02, parent=root)
    for sx in (-1, 1):
        for sy in (-1, 1): LK.box(name + " cab post", (-0.45 + 0.42 * sx, 0.42 * sy, 1.4), (0.04, 0.04, 1.0), bk, bev=0.0, parent=root)
    LK.box(name + " cab glass", (-0.45, 0.0, 1.45), (0.86, 0.86, 0.85), gl, bev=0.02, parent=root)
    LK.cyl(name + " exhaust", (0.7, 0.18, 1.35), 0.035, 0.6, _mat("exhaust black", "#1A1A1A", rough=0.4, metal=0.6), v=10, parent=root)
    wheels = []
    for (wx, r, wd) in ((-0.5, 0.62, 0.32), (0.75, 0.32, 0.18)):
        for sy in (-1, 1):
            wh = _E(f"{name} wheel {wx} {sy}", parent=root); wh.location = (wx, sy * 0.48, r)
            t_ = K.cyl(name + " tyre", (0, 0, 0), r, wd, bk, rot=(math.pi / 2, 0, 0), v=28); _P(t_, wh)
            h_ = K.cyl(name + " hub", (0, 0, 0), r * 0.55, wd + 0.02, yl, rot=(math.pi / 2, 0, 0), v=20); _P(h_, wh)
            wheels.append((wh, r))
    # the disc harrow it drags
    LK.box(name + " hitch", (-1.4, 0.0, 0.35), (0.9, 0.06, 0.06), yl, bev=0.01, parent=root)
    LK.box(name + " harrow bar", (-1.9, 0.0, 0.3), (0.1, 2.4, 0.08), yl, bev=0.01, parent=root)
    for k in range(9):
        d_ = K.cyl(name + " harrow disc", (0, 0, 0), 0.2, 0.02, steel("disc steel", "#8A8E92"), rot=(math.pi / 2 - 0.3, 0, 0), v=18); _P(d_, root); d_.location = (-1.95, -1.1 + 0.275 * k, 0.17)
    return root, wheels


# ======================================================================================================= shot 4
def shot4():
    """FEELING: the cause, made small (score: mystery). TECHNIQUE: medium, held still; the dirt in his hand is the event.
    spring 2025 on the Illinois farmland south of the city: a field plowed bare for planting, furrows to the
    horizon, grain bins and a farmstead far off. A tractor drags a disc harrow across the field behind Data, leaving
    a trail of loose dust; the wind rises; in his hand the clod he picked up crumbles to powder and blows off his palm,
    and the bare furrows start to smoke with dust all round him"""
    s = D.Shot(globals(), "illinois_spring_field_plowed_bare")
    s.sky("day", sun_az=-60)
    s.hero(u=0.22, height=0.3, face_v=0.36, cam_h=0.6, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("mud", area=(-40, 40, -6, 140), zfn=furrows, tint="#8C6C4C", step=0.09)
    # clods the disc turned up, scattered over the furrows all the way to him
    cl = FX.ph_mat("brown_mud", scale=6.0, tint="#9A7854", name="field clod", bump=1.5)
    for k in range(90):
        x = -6.0 + 12.0 * ((k * 0.618) % 1.0); y = 0.8 + 14.0 * ((k * 0.381) % 1.0) ** 1.4
        if abs(x) < 0.7 and y < 1.4: continue
        r = 0.05 + 0.07 * ((k * 0.73) % 1.0) * (1 + y / 10)
        K.sph(f"field clod {k}", tuple(W(x, y, r * 0.3)), r, cl, scale=(1.2, 1.0, 0.6), seg=10, ring=6)
    # far off: the farmstead, grain bins, a line of trees
    bins = _mat("grain bin steel", "#C8CCCE", rough=0.35, metal=0.8)
    for k, (x, y, r, h) in enumerate(((-12, 50, 2.6, 7.0), (-6.5, 52, 3.0, 8.5), (-1, 50, 2.6, 7.0))):
        q = W(x, y, 0); K.cyl(f"grain bin {k}", (q.x, q.y, h / 2), r, h, bins, v=32)
        K.sph(f"grain bin roof {k}", (q.x, q.y, h), r, bins, scale=(1, 1, 0.35), seg=32, ring=8)
    FX.house("far farmhouse", tuple(W(8.0, 52.0, 0)), yaw=yc, w=5.0, d=4.0, storeys=2, wall="#E8E2D6", roof="#3A3A3E", seed=41)
    q = W(20.0, 60.0, 0); K.cyl("silo", (q.x, q.y, 6.0), 2.2, 12.0, _mat("silo concrete", "#B8B0A0", rough=0.7), v=28)
    K.sph("silo dome", (q.x, q.y, 12.0), 2.2, _mat("silo dome", "#8A8E92", rough=0.4, metal=0.7), scale=(1, 1, 0.6), seg=28, ring=8)
    for k in range(22):
        q = W(-30.0 + 3.0 * k, 90.0 + 4.0 * math.sin(k), 0)
        K.sph(f"far tree {k}", (q.x, q.y, 3.0), 2.6, _mat("tree green", "#4A5E32", rough=0.9), scale=(1, 1, 1.25), seg=12, ring=8)
    pm = _mat("pole wood", "#5A4A3A", rough=0.9)
    for k in range(7):
        q = W(-12.0 + 0.0 * k, 10.0 + 14.0 * k, 0); K.cyl(f"power pole {k}", (q.x, q.y, 3.5), 0.1, 7.0, pm, v=8)
        ob(f"power pole arm {k}", -12.0, 10.0 + 14.0 * k, 6.6, 1.6, 0.1, 0.1, pm, bev=0.0)
    # a shelterbelt of tall cottonwoods and a concrete grain elevator stand against the oncoming wall
    for k in range(9):
        q = W(2.0 + 3.6 * k, 30.0 + 3.0 * math.sin(1.3 * k), 0); hh = 9.0 + 2.0 * math.sin(2.1 * k)
        K.cyl(f"shelterbelt trunk {k}", (q.x, q.y, hh * 0.3), 0.3, hh * 0.6, _mat("trunk", "#4A3A2C", rough=0.9), v=8)
        for j in range(3):
            K.sph(f"shelterbelt tree {k} {j}", (q.x + 0.9 * math.cos(2.1 * j + k), q.y + 0.6 * math.sin(2.1 * j), hh * (0.62 + 0.14 * j)), 2.0 - 0.3 * j,
                  _mat("cottonwood", "#556B34" if j % 2 else "#465C2C", rough=0.9), scale=(1, 1, 1.2), seg=12, ring=8)
    # the field's sign at the edge of the plowing
    wht = _mat("sign board white", "#F2F0EA", rough=0.6); ink = _mat("sign paint dark", "#1E2A1E", rough=0.7); pw = _mat("pole wood", "#5A4A3A", rough=0.9)
    for dx in (-0.8, 0.8):
        q = W(-2.2 + dx, 7.5, 0); K.cyl("field sign post", (q.x, q.y, 0.75), 0.05, 1.5, pw, v=8)
    ob("field sign board", -2.2, 7.5, 1.25, 2.9, 0.06, 0.8, wht, bev=0.01)
    for txt, z, sz in (("ILLINOIS", 1.42, 0.3), ("SPRING PLANTING", 1.08, 0.17)):
        q = W(-2.2, 7.46, z); K.text(f"field sign {txt}", txt, (q.x, q.y, q.z), sz, (math.pi / 2, 0, yc), ink, extrude=0.004)
    # THE TRACTOR crosses the field behind him dragging the harrow, a trail of dust boiling up behind it
    for k in range(12):
        q = W(-3.0 + 1.6 * k, 16.0, 0); K.cyl(f"field fence post {k}", (q.x, q.y, 0.45), 0.05, 0.9, pm, v=8)
    ob("field fence wire", 6.0, 16.0, 0.7, 19.0, 0.015, 0.015, _mat("fence wire", "#3A3632", rough=0.5, metal=0.5), bev=0.0)
    pk = FXV.car("farm pickup", tuple(W(-6.5, 14.0, 0)), yaw=facing(rt), kind="pickup", col="#8A2A22", lights=False, seed=44)
    for k in range(10):
        q = W(14.0 + 2.5 * (k % 5), 26.0 + 5.0 * (k // 5), 0)
        K.sph(f"farm tree {k}", (q.x, q.y, 2.4), 2.0, _mat("tree green", "#4A5E32", rough=0.9), scale=(1, 1, 1.3), seg=12, ring=8)
    trc, wheels = tractor("tractor", W, yc, -5.0, 4.6)
    trc.scale = (1.35, 1.35, 1.35)
    p0 = trc.location.copy(); p1 = W(3.6, 4.6, 0)
    # last year's green stubble still standing ahead of it; the harrow turns it under into bare black furrows behind
    stub = FX.ph_mat("grass_medium_01", scale=1.5, tint="#A8A868", name="corn stubble", bump=1.2); stalk = _mat("stubble stalk", "#B8B068", rough=0.85)
    XR = 14.0; hx = lambda t: -5.0 + (3.6 + 5.0) * t - 1.95 * 1.35           # where the harrow is, along the row
    strip = K.box("stubble strip", tuple(W((hx(0.0) + XR) / 2, 4.6, 0.06)), (XR - hx(0.0), 3.6, 0.12), stub, bev=0.0); strip.rotation_euler = (0, 0, yc)
    for f in range(1, s.NF + 1):
        t = (f - 1) / s.NF; xl = hx(t); strip.location = tuple(W((xl + XR) / 2, 4.6, 0.06)); strip.scale = ((XR - xl) / (XR - hx(0.0)), 1, 1)
        strip.keyframe_insert("location", frame=f); strip.keyframe_insert("scale", frame=f)
    rs = random.Random(5); stalks = []
    for k in range(260):
        x = rs.uniform(hx(0.0) + 0.3, 9.0); y = rs.uniform(2.9, 6.3)
        st = K.cyl(f"stubble stalk {k}", tuple(W(x, y, 0.16)), 0.014, 0.2, stalk, v=5); st.rotation_euler = (rs.uniform(-0.3, 0.3), rs.uniform(-0.3, 0.3), 0)
        tg = (x + 1.95 * 1.35 + 5.0) / 8.6
        if tg < 1.0: s.appear(st, max(0.0, tg), False)
        stalks.append(st)
    caused(s, strip, *stalks)
    s.move(trc, [(0.0, p0, None), (1.0, p1, None)], by="self", ease=False)
    dist = (p1 - p0).length
    for wh, r in wheels:
        for f in range(1, s.NF + 1):
            t = (f - 1) / s.NF; wh.rotation_euler = (0, dist * t / r, 0); wh.keyframe_insert("rotation_euler", frame=f)
    for k in range(5):
        t = 0.08 + 0.17 * k; q = p0.lerp(p1, t) - (p1 - p0).normalized() * 2.8
        s.dust(q + Vector((0, 0, 0.1)), t, w=2.0, h=1.6, dur=2.0, col=DUST, dens=1.6, seed=50 + k)
    caused(s, trc)
    # far off, the wind is already lifting whole fields into the sky
    far = []
    # the bare furrows start to smoke as the wind rises
    for k, (x, y, tt) in enumerate(((-2.5, 2.6, 0.8), (-1.0, 1.4, 0.86), (0.6, 0.6, 0.9))):          # the first gust lifts a ribbon of it
        s.dust(W(x, y, 0.05), tt, w=2.4, h=0.9, dur=1.6, col=DUST, dens=2.0, seed=60 + k)
    # HIS clod: he holds it up to look at it, it crumbles to powder and blows off his palm
    clod = _E("soil clod")
    soil = FX.ph_mat("brown_mud", scale=6.0, tint="#B08A62", name="clod soil", bump=1.5)
    for k, (dx, dy, dz, r) in enumerate(((0, 0, 0, 0.09), (0.05, 0.02, 0.02, 0.06), (-0.045, -0.02, 0.025, 0.055), (0.0, 0.04, -0.025, 0.06), (0.03, -0.04, 0.0, 0.05), (-0.03, 0.03, 0.05, 0.045))):
        c_ = K.sph(f"soil clod lump {k}", (0, 0, 0), r, soil, scale=(1, 0.9, 0.8), seg=14, ring=8); _P(c_, clod); c_.location = (dx, dy, dz)
    HAND = (0.55, 0.42, -0.42)
    s.act([(0.04, "step", his_step(s, 0.04, 0.17), 0.9), (0.04, "face", "worried"), (0.3, "look", trc, 1.0), (0.66, "face", "sad"),
           (0.84, "look", W(-2.0, 2.0, 0.6), 1.0), (0.86, "face", "surprised")])
    s.handle(clod, [(i / s.NF, HAND) for i in range(0, s.NF)] + [(1.0, HAND)], side="R", back=None, both=False)
    s.act([(0.02, "look", clod, 1.0), (0.62, "look", clod, 1.0)])
    for f in range(1, s.NF + 1):
        t = (f - 1) / s.NF; k_ = max(0.25, 1.0 - 0.8 * t)
        clod.scale = (k_, k_, k_); clod.keyframe_insert("scale", frame=f)
    for k in range(9):                                       # it runs out of his fingers, a trickle at a time
        tk = 0.05 + 0.1 * k
        s.sc.frame_set(D._F(s.T(tk))); bpy.context.view_layer.update(); hp = clod.matrix_world.translation.copy()
        s.debris(hp + Vector((0, 0, -0.04)), 14, tk, soil, speed=0.25, size=(0.008, 0.018), seed=71 + k, spread=0.3, up=0.0, ground_z=0.0)
    caused(s, clod)
    nm = ["grain bin", "field clod", "grain elevator", "shelterbelt", "far farmhouse", "silo", "far tree", "farm tree", "field fence", "farm pickup", "power pole", "tractor", "soil clod", "fx ", "debris", "mud", "stubble", "field sign"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("a spring Illinois field under an ILLINOIS SPRING PLANTING sign: a big green tractor drags a disc harrow right across the frame behind Data, turning last year's green stubble under into bare black furrows; at the end the first gust lifts a ribbon of dirt off the furrows past his hand",
              [trc] + far, 0.05, 1.0, moves=[trc] + far)
    s.happens("the handful of field soil in Data's hand runs out between his fingers as the tractor turns the field to bare dirt", [clod], 0.05, 1.0, moves=[clod])
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """FEELING: the answer, shown (score: mystery). TECHNIQUE: close, held still; a test he runs himself.
    sunset at the field's edge: on the left a strip of field kept planted, green and still; on the right the bare
    plowed field streaming away in the wind in long low ribbons of dust, toward the far towers of Chicago on the
    horizon under a brown haze. Data lifts a seedling out of the tray on the crate at his side: its roots hold its
    block of soil together in his hand while the bare dirt beyond pours away"""
    s = D.Shot(globals(), "bare_field_edge_soil_streaming_to_city")
    s.sky("sunset", sun_az=-110)
    s.hero(u=0.2, height=0.42, face_v=0.44, cam_h=0.8, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("mud", area=(1.5, 40, -6, 140), zfn=furrows, tint="#8A6844", step=0.12)
    FX.ground("grass", area=(-40, 2.0, -6, 140), tint="#A8CC62", relief=0.08, name="planted rye")
    ob("far field", 0.0, 500.0, -0.06, 1400.0, 740.0, 0.1, _mat("far field soil", "#5A4632", rough=0.95), bev=0.0)
    tw = wallcrete("far tower", "#7E8894")
    for k, (x, y, w_, h_) in enumerate(((10, 180, 8, 40), (20, 190, 9, 62), (30, 182, 8, 48), (40, 195, 10, 75), (50, 185, 8, 36), (0, 188, 9, 52), (60, 192, 9, 44))):
        tower(f"far tower {k}", W, yc, 3.0 * x + 40.0, 3.2 * y, w_ * 1.5, w_ * 1.5, h_ * 1.2, tw, z0=0.0, band=4.0)
    # the haze the field becomes, drifting off toward the city
    haze = []
    for k in range(8):
        dp = FX.dust_puff(tuple(W(3.0 + 5.0 * (k % 4), 14.0 + 16.0 * (k // 4) + 3.0 * k, 0.05)), w=12.0, h=2.2, t0=s.T(0.02 * k),
                          dur=1.5 * (s.T(1.0) - s.T(0.0)), col=DUST, dens=0.7, seed=30 + k, lean=(0.9, 0.9), name=f"fx field haze {k}")
        for o in dp["objects"]: o.visible_shadow = False
        haze += dp["objects"]
    caused(s, *haze)
    # the windbreak the planted farm kept: a broken row of tall trees on the green side
    for k in range(9):
        q = W(-30.0 + 3.4 * k, 46.0 + 2.0 * math.sin(1.7 * k), 0); hh = 6.0 + 1.6 * math.sin(2.3 * k)
        K.cyl(f"windbreak trunk {k}", (q.x, q.y, hh * 0.3), 0.25, hh * 0.6, _mat("trunk", "#4A3A2C", rough=0.9), v=8)
        K.sph(f"windbreak tree {k}", (q.x, q.y, hh * 0.7), 2.2, _mat("tree green", "#3E5A2C", rough=0.9), scale=(1, 1, 1.6), seg=12, ring=8)
    for k in range(9):
        x = 1.0 + 3.2 * (k % 3) + 0.6 * (k // 3); y = 2.0 + 5.0 * (k // 3) + (k % 3); tt = 0.05 + 0.09 * k
        s.dust(W(x, y, 0.05), tt, w=3.0, h=1.2, dur=2.2, col=DUST, dens=2.2, seed=80 + k)
    # THE TEST on a bench at his side: two glass trays of the same field soil, one planted with rye whose white roots web
    # it, one bare; he blasts both with a leaf blower. The bare one blows off in a brown plume and buries the little
    # model of Chicago behind it; the planted one holds
    cw = _mat("bench wood", "#9A7448", rough=0.8)
    c = W(0.62, 1.0, 0.0)
    bn = K.box("test bench", (c.x, c.y, 0.2), (1.0, 0.5, 0.4), cw, bev=0.01); bn.rotation_euler = (0, 0, yc)
    glass = bpy.data.materials.get("tray glass") or K.mat("tray glass", "#DDE8EA", rough=0.04)
    bs = glass.node_tree.nodes["Principled BSDF"]
    for nm_ in ("Transmission Weight", "Transmission"):
        if nm_ in bs.inputs: bs.inputs[nm_].default_value = 1.0; break
    soilm = FX.ph_mat("brown_mud", scale=6.0, tint="#8A6444", name="tray soil", bump=1.5)
    rootm = _mat("rye roots", "#EEE6D2", rough=0.6)
    TWD, TDP, TH_ = 0.34, 0.26, 0.18
    plant_c = c - rt * 0.21; bare_c = c + rt * 0.21
    trays = {}
    for nm_, q in (("planted", plant_c), ("bare", bare_c)):
        parts = []
        for (dx, dy, sx, sy) in ((0, -TDP / 2, TWD, 0.008), (0, TDP / 2, TWD, 0.008), (-TWD / 2, 0, 0.008, TDP), (TWD / 2, 0, 0.008, TDP)):
            p_ = q + rt * dx + fh * dy; g = K.box(f"{nm_} test tray glass", (p_.x, p_.y, 0.4 + TH_ / 2), (sx, sy, TH_), glass, bev=0.0); g.rotation_euler = (0, 0, yc)
        K.box(f"{nm_} test tray floor", (q.x, q.y, 0.405), (TWD, TDP, 0.01), glass, bev=0.0).rotation_euler = (0, 0, yc)
        sl = K.box(f"{nm_} test tray soil", (q.x, q.y, 0.4 + 0.065), (TWD - 0.02, TDP - 0.02, 0.12), soilm, bev=0.004); sl.rotation_euler = (0, 0, yc)
        trays[nm_] = sl
        lab = W(0, 0, 0) + q - fh * (0.25 - 0.0)
        lb = K.box(f"{nm_} test tray label", (q.x - fh.x * 0.252, q.y - fh.y * 0.252, 0.3), (0.3, 0.01, 0.09), _mat("label white", "#F4F2EC", rough=0.6), bev=0.003)
        lb.rotation_euler = (0, 0, yc)
        tq = q - fh * 0.259
        K.text(f"{nm_} test tray label words", nm_.upper(), (tq.x, tq.y, 0.3), 0.06, (math.pi / 2, 0, yc), _mat("label ink", "#151515", rough=0.6), extrude=0.002)
    rr_ = random.Random(3)
    for k in range(34):                                   # the roots, white against the glass, holding the planted soil together
        x0 = rr_.uniform(-0.15, 0.15); y0 = -0.1245; a_ = plant_c + rt * x0 + fh * y0
        b_ = a_ + rt * rr_.uniform(-0.05, 0.05)
        K.capsule(f"planted test tray root {k}", (a_.x, a_.y, 0.52), (b_.x, b_.y, 0.42 + rr_.uniform(0, 0.03)), 0.005, rootm, seg=6)
    leaves = []
    for k in range(70):
        q = plant_c + rt * (-0.15 + 0.3 * ((k * 0.618) % 1.0)) + fh * (-0.1 + 0.2 * ((k * 0.381) % 1.0))
        l_ = K.sph(f"planted test tray rye {k}", (q.x, q.y, 0.56), 1.0, _mat("seedling green", "#5EA83A", rough=0.6), scale=(0.003, 0.005, 0.06), seg=8, ring=6)
        ph = k * 0.7
        _lin_keys(l_, "rotation_euler", lambda x, ph=ph: Euler((0.12 * math.sin(3 * x + ph), 0.35 if x > s.T(0.3) - s.T(0.0) else 0.0, ph)), s, step=3)
        leaves.append(l_)
    # the little Chicago behind the bare tray
    toy = []; tm_ = _mat("toy tower grey", "#8A929C", rough=0.5)
    for k, (dx, dy, h_) in enumerate(((-0.1, 0.0, 0.16), (-0.02, 0.04, 0.26), (0.06, -0.02, 0.2), (0.13, 0.03, 0.12), (0.0, -0.06, 0.1), (0.2, -0.02, 0.18))):
        q = bare_c + fh * 0.38 + rt * (0.0 + 0.8 * dx) + fh * dy
        toy.append(K.box(f"toy chicago tower {k}", (q.x, q.y, 0.4 + h_ / 2), (0.05, 0.05, h_), tm_, bev=0.002))
    tq = bare_c + fh * 0.38 + rt * 0.04
    K.box("toy chicago base", (tq.x, tq.y, 0.405), (0.32, 0.2, 0.01), _mat("toy base", "#3A3E42", rough=0.6), bev=0.0).rotation_euler = (0, 0, yc)
    for o in toy: o.rotation_euler = (0, 0, yc)
    TB = 0.32
    bare = trays["bare"]
    _key(bare, "scale", [(0.0, Vector((1, 1, 1))), (TB, Vector((1, 1, 1))), (TB + 0.3, Vector((1, 1, 0.15))), (1.0, Vector((1, 1, 0.15)))], s)
    _key(bare, "location", [(0.0, Vector(bare.location)), (TB, Vector(bare.location)), (TB + 0.3, Vector(bare.location) - Vector((0, 0, 0.05))), (1.0, Vector(bare.location) - Vector((0, 0, 0.05)))], s)
    mound = K.sph("toy chicago buried dust", (tq.x, tq.y, 0.4), 1.0, soilm, scale=(0.24, 0.14, 0.001), seg=24, ring=12); mound.rotation_euler = (0, 0, yc)
    _key(mound, "scale", [(0.0, Vector((0.24, 0.14, 0.001))), (TB + 0.1, Vector((0.24, 0.14, 0.001))), (TB + 0.45, Vector((0.26, 0.16, 0.24))), (1.0, Vector((0.26, 0.16, 0.24)))], s)
    for k in range(3):
        s.dust(bare_c + Vector((0, 0, 0.48)) + fh * (0.1 + 0.12 * k), TB + 0.05 * k, w=0.7, h=0.8, dur=1.8, col=DUST, dens=7.0, seed=95 + k)
    s.debris(bare_c + Vector((0, 0, 0.52)), 70, TB, soilm, speed=1.6, size=(0.008, 0.02), seed=96, spread=0.5, up=0.4, ground_z=0.4)
    caused(s, bare, mound, *leaves)
    # HIS LEAF BLOWER, a big orange one, aimed across both trays from his hip
    bl = _E("leaf blower")
    LK.box("leaf blower body", (0, 0, 0), (0.1, 0.17, 0.13), _mat("blower orange", "#E2742A", rough=0.4), bev=0.02, parent=bl)
    LK.cyl("leaf blower engine", (0.0, -0.05, -0.015), 0.05, 0.1, _mat("blower engine", "#3A3A3C", rough=0.5, metal=0.4), rot=(0, math.pi / 2, 0), v=16, parent=bl)
    LK.cyl("leaf blower tube", (0, 0.25, 0.03), 0.026, 0.36, _mat("blower tube", "#2A2A2C", rough=0.5), rot=(math.pi / 2 - 0.22, 0, 0), v=14, parent=bl)
    LK.box("leaf blower handle", (0, -0.01, 0.09), (0.03, 0.12, 0.03), _mat("blower handle", "#2A2A2C", rough=0.5), bev=0.008, parent=bl)
    aim = (rt * 0.5 + fh * 0.85).normalized(); bl.rotation_euler = (0, 0, math.atan2(-aim.x, aim.y))
    s.act([(0.03, "step", his_step(s, 0.03, 0.16), 0.8)])   # he steps forward to show us, blower at his hip
    s.act([(0.02, "look", plant_c, 1.0), (0.04, "face", "determined"), (TB + 0.04, "look", bare_c, 1.0), (TB + 0.06, "face", "surprised"),
           (0.62, "look", plant_c, 1.0), (0.66, "happy", None, 1.2), (0.82, "look", "lens", 1.2)])
    HIP = (0.5, 0.4, -0.3)
    cur = [(i / s.NF, HIP) for i in range(0, s.NF)]           # keyed on every frame: it rides his hip through the step and the reactions
    s.handle(bl, cur + [(1.0, HIP)], side="R", back=None, both=False, under=0.0, lead=0.5)
    caused(s, bl)
    nm = ["planted rye", "far field", "far tower", "windbreak", "test bench", "test tray", "leaf blower", "fx ", "mud", "debris", "toy chicago", "planted test tray", "bare test tray"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("at a field edge with the bare field streaming away toward far Chicago: on a bench beside Data, two glass trays of the same soil labelled PLANTED and BARE, the planted one webbed with white roots; he blasts both with a big orange leaf blower; the bare soil blows away in a brown plume and buries a little model of Chicago behind it while the planted tray holds, and he grins at the planted tray",
              haze + [bare, bl, mound] + leaves, 0.0, 1.0, moves=haze + [bare, bl, mound])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
