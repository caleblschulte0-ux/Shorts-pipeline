"""how the ground under an Italian town is rising (NPR, Ruth Sherlock, 25 Nov 2025: at the old port in Pozzuoli boats
stand in long grass on land risen out of the sea; up 4.6 feet since 2005, swelling faster; gases push superheated water
up through the earth; an unprecedented June 2025 quake cracked walls and sent people fleeing; families who cannot go
home. INGV: about 144 cm of uplift by April 2025). Five built places, one locked lens each, five different events: on
the old harbour floor a slab of seabed heaves up out of the sea and tips a fishing boat over beside him; on the quay
wall he lowers a weighted tape from the old green sea line down to the water far below; in a cutaway of the rock he
throws a lever, gas from the magma drives hot water up and the lid of rock with the town on it bulges up; in a lane of
painted houses the quake splits the street under his feet and cracks the walls; in a park at night he hauls a
family's tent up by its guy rope."""
import math, random
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix
import director as D
import scene_kit as K, fx_kit as FX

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


def caused(s, *objs):
    s._caused = getattr(s, "_caused", set()) | {o.name for o in objs}


def hop(s, keys):
    """his whole body leaves the ground: keys of (t, height)"""
    arm = s.data.arm
    for t, dz in keys:
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()

def tussocks(n, area, zfn, avoid=lambda x, y: False, seed=0, tint="#8C8052", size=(0.07, 0.2), name="sedge tussocks"):
    """the tundra's own cover: clumps of dry sedge, each a fan of thin blades bent outward from a mossy hump, all built
    into ONE mesh so a field of hundreds costs one object"""
    import bmesh
    rnd = random.Random(seed); bm = bmesh.new()
    x0, x1, y0, y1 = area; made = 0; tries = 0
    while made < n and tries < n * 6:
        tries += 1
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        if avoid(x, y): continue
        made += 1; z0 = zfn(x, y) - 0.01; h = rnd.uniform(*size)
        for b in range(9):
            a = rnd.uniform(0, 2 * math.pi); lean = rnd.uniform(0.25, 0.9); w = h * 0.07
            bx, by = x + math.cos(a) * h * 0.08, y + math.sin(a) * h * 0.08
            px, py = -math.sin(a) * w, math.cos(a) * w
            mid = (bx + math.cos(a) * h * lean * 0.4, by + math.sin(a) * h * lean * 0.4, z0 + h * 0.6)
            tip = (bx + math.cos(a) * h * lean, by + math.sin(a) * h * lean, z0 + h * (1.0 - 0.3 * lean))
            v = [bm.verts.new((bx - px, by - py, z0)), bm.verts.new((bx + px, by + py, z0)),
                 bm.verts.new((mid[0] + px * 0.6, mid[1] + py * 0.6, mid[2])), bm.verts.new((mid[0] - px * 0.6, mid[1] - py * 0.6, mid[2])),
                 bm.verts.new(tip)]
            bm.faces.new((v[0], v[1], v[2], v[3])); bm.faces.new((v[3], v[2], v[4]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    m = bpy.data.materials.get(name) or K.mat(name, tint, rough=0.8)
    m.use_backface_culling = False; me.materials.append(m)
    for f in me.polygons: f.use_smooth = True
    return o



# ======================================================================================================= the village kit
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




# ======================================================================================================= the port kit
def hull_mesh(name, L=2.6, W=0.9, H=0.5, mats=("#F2EFE6", "#2A5C9A", "#8A3A2A")):
    """a Mediterranean wooden fishing boat's hull (a gozzo): pointed at both ends, round in section, its open top at
    z=H, its keel at z=0, length along local X. Painted white above, a blue band at the sheer, red-brown antifouling
    below the waterline. ONE mesh."""
    bm = bmesh.new(); NS, NP = 18, 9; rows = []
    for i in range(NS + 1):
        x = -L / 2 + L * i / NS; a = abs(x) / (L / 2)
        w = W / 2 * max(0.04, (1 - a ** 2.2)) ** 0.55; d = H * (0.55 + 0.45 * (1 - a ** 3))
        sheer = H + 0.12 * a ** 2.5
        row = []
        for j in range(NP + 1):
            th = math.pi * j / NP                                  # 0 = port gunwale, pi = starboard gunwale
            y = -w * math.cos(th); z = sheer - d * math.sin(th) ** 0.9 - (H - d) * 0.0
            row.append(bm.verts.new((x, y, max(z, sheer - H))))
        rows.append(row)
    ms = [_mat(f"boat paint {c}", c, rough=0.45 if k < 2 else 0.6) for k, c in enumerate(mats)]
    for i in range(NS):
        for j in range(NP):
            f = bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
            zc = sum(v.co.z for v in f.verts) / 4
            f.material_index = 1 if zc > H - 0.08 else (0 if zc > H * 0.42 else 2)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in ms: me.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    sol = o.modifiers.new("hull planking", 'SOLIDIFY'); sol.thickness = 0.03
    return o


def fishing_boat(name, loc, yaw, L=2.6, W=0.9, H=0.5, col="#2A5C9A", seed=0):
    """a whole small fishing boat: hull, gunwale rail, thwarts, a little bow post, oars and a coil of net inside. Root
    at the keel's middle, length along local X"""
    r = _E(name, loc=tuple(loc)); r.rotation_euler = (0, 0, yaw); rnd = random.Random(seed)
    h = hull_mesh(name + " hull", L, W, H, mats=("#F2EFE6", col, "#8A3A2A")); _P(h, r)
    wood = _mat("boat varnished wood", "#8A5A32", rough=0.45)
    for sd in (-1, 1):
        rail = LK.box(name + " gunwale rail", (0, sd * (W / 2 - 0.02), H + 0.015), (L * 0.78, 0.04, 0.03), wood, bev=0.008, parent=r)
    for k, x in enumerate((-0.35, 0.3)):
        LK.box(name + f" thwart {k}", (x * L / 2.6 * 2, 0, H - 0.12), (0.12, W * 0.82, 0.03), wood, bev=0.006, parent=r)
    LK.cyl(name + " bow post", (L / 2 - 0.05, 0, H + 0.15), 0.025, 0.3, wood, v=8, parent=r)
    for sd in (-1, 1):
        o = LK.cyl(name + " oar", (0.1, sd * 0.18, H - 0.06), 0.014, L * 0.7, wood, v=8, parent=r); o.rotation_euler = (0, RAD(90), sd * 0.08)
    net = LK.sph(name + " net coil", (-L * 0.28, 0.05, H - 0.2), 0.16, _mat("fishing net green", "#3E6A4A", rough=0.9), scale=(1.2, 1.0, 0.45), parent=r, seg=14, ring=8)
    LK.box(name + " name board", (0.0, -(W / 2 + 0.005), H - 0.12), (0.4, 0.01, 0.07), _mat("boat name white", "#E8E4D8", rough=0.5), bev=0.0, parent=r)
    return r


def italian_house(name, loc, yaw, w=2.0, d=1.8, storeys=3, wall="#D9A86A", seed=0, st_h=0.95, lit=False):
    """a house of the old town on the Bay of Naples: painted plaster walls, a flat roof behind a low parapet, tall
    windows with green louvred shutters, a little iron balcony on the upper floors. Root at its front-bottom middle,
    facing -Y of its own frame (yaw turns it)."""
    r = _E(name, loc=tuple(loc)); r.rotation_euler = (0, 0, yaw); rnd = random.Random(seed)
    H = storeys * st_h
    pl = FX.ph_mat("painted_plaster_wall", scale=0.9, tint=wall, name=f"town plaster {wall}", bump=0.8)
    LK.box(name + " walls", (0, d / 2, H / 2), (w, d, H), pl, bev=0.01, parent=r)
    LK.box(name + " parapet", (0, d / 2, H + 0.06), (w + 0.04, d + 0.04, 0.12), _mat("parapet cream", "#E8DCC4", rough=0.7), bev=0.01, parent=r)
    LK.box(name + " plinth", (0, -0.005, 0.12), (w + 0.02, 0.03, 0.24), _mat("plinth grey", "#8A8478", rough=0.8), bev=0.005, parent=r)
    shut = _mat("shutter green", rnd.choice(("#3E6A4A", "#2E5A5A", "#5A6A3A")), rough=0.6)
    glass = _mat("window dark", "#FFD58A" if lit else "#1E2428", rough=0.15, emit=2.0 if lit else 0.0)
    rail = _mat("balcony iron", "#22201E", rough=0.5, metal=0.6)
    nw = max(1, int(w / 0.7))
    for fl in range(storeys):
        z0 = fl * st_h + 0.28
        for k in range(nw):
            x = -w / 2 + w * (k + 0.5) / nw
            if fl == 0 and k == nw // 2:
                LK.box(name + " door", (x, -0.008, 0.36), (0.32, 0.02, 0.62), _mat("door brown", "#4A2E1E", rough=0.6), bev=0.005, parent=r)
                continue
            LK.box(name + " window", (x, -0.006, z0 + 0.3), (0.22, 0.02, 0.44), glass, bev=0.003, parent=r)
            for sd in (-1, 1):
                op = rnd.random() < 0.6
                o = LK.box(name + " shutter", (x + sd * (0.17 if op else 0.06), -0.02 - (0.02 if op else 0), z0 + 0.3), (0.11 if op else 0.11, 0.015, 0.46), shut, bev=0.003, parent=r)
            LK.box(name + " sill", (x, -0.03, z0 + 0.06), (0.3, 0.06, 0.03), _mat("sill stone", "#D8D0C0", rough=0.7), bev=0.004, parent=r)
            if fl >= 1 and rnd.random() < 0.45:
                LK.box(name + " balcony slab", (x, -0.1, z0 + 0.03), (0.42, 0.2, 0.04), _mat("sill stone", "#D8D0C0", rough=0.7), bev=0.004, parent=r)
                for b in range(7):
                    LK.box(name + " balcony bar", (x - 0.2 + b * 0.0667, -0.19, z0 + 0.16), (0.008, 0.008, 0.24), rail, bev=0.0, parent=r)
                LK.box(name + " balcony rail", (x, -0.19, z0 + 0.28), (0.42, 0.012, 0.012), rail, bev=0.0, parent=r)
    return r


def town_row(s, name, u0, u1, depth, z, n, seed, hill=0.0, lit=False):
    """a row of the old town's houses in ochre, pink and cream, stepped up the hill behind the port"""
    rnd = random.Random(seed); _, fh, yc = basis(s)
    walls = ["#D9A86A", "#E2B7A0", "#EAD9B8", "#C97E5A", "#E8C88A", "#D4A0A0", "#F0E2C8"]
    for k in range(n):
        u = u0 + (u1 - u0) * k / max(1, n - 1) + rnd.uniform(-0.02, 0.02)
        q = s.at(u, depth + rnd.uniform(-0.6, 0.6)); q.z = z + hill * rnd.random()
        italian_house(f"{name} {k}", q, yc + math.radians(rnd.uniform(-8, 8)), w=rnd.uniform(1.6, 2.4), d=1.8,
                      storeys=rnd.choice((2, 3, 3, 4)), wall=rnd.choice(walls), seed=seed * 10 + k, lit=lit and rnd.random() < 0.5)


# ======================================================================================================= shot 1
def shot1():
    """a bright morning in the old port of Pozzuoli: the harbour floor has come up out of the sea, mud and long grass
    where the water was, blue-and-white fishing boats lying in it. Beside Data a slab of the seabed heaves up out of
    the water, streaming, with two boats on it, and the near one keels over toward him"""
    s = D.Shot(globals(), "pozzuoli_dry_harbour_boats_in_grass")
    s.sky("day", sun_az=60)
    s.hero(u=0.58, height=0.14, face_v=0.4, cam_h=1.0, yaw=-30)
    rt, fh, yc = basis(s)
    c0 = rt * -0.7 + fh * 0.95; c0.z = 0.0                # the slab is under HIM: he stands on the seabed, ankle-deep
    hole = lambda x, y, m=0.0: abs(x - c0.x) < 2.45 + m and abs(y - c0.y) < 1.65 + m
    gz0 = lambda x, y: 0.03 * FX.fbm(x * 0.6, y * 0.6, 3) - 0.04 * max(0.0, (y - 6.0) * 0.3)
    gz = lambda x, y: -0.8 if hole(x, y, 0.05) else gz0(x, y)
    s.ground("mud", area=(-25, 25, -6, 45), zfn=gz, step=0.18, tint="#7A6A52")
    sea = FX.water(area=(-60, 60, 9.0, 140), z=-0.35, col="#1E4A58", wave=0.5, rough=0.05, drift=(0.2, 0.06), name="harbour sea")
    FX.water(area=(c0.x - 2.6, c0.x + 2.6, c0.y - 1.8, c0.y + 1.8), z=-0.3, col="#1E4A58", wave=0.4, rough=0.05, drift=(0.1, 0.04), name="harbour sea pool")
    near = lambda x, y: math.hypot(x, y) < 0.42 or hole(x, y, 0.3)
    onme = lambda x, y: math.hypot(x, y) < 0.45
    gr = tussocks(900, (-9, 9, -2, 8.5), gz, avoid=near, seed=3, tint="#8E9A4E", size=(0.12, 0.32), name="harbour long grass")
    # the boats already stranded in the grass, where the water used to float them
    for k, (u, dp, rl, col) in enumerate(((1.1, 5.2, 16, "#2A5C9A"), (0.05, 6.0, -14, "#2E7A5A"))):
        q = s.at(u, dp); q.z = gz(q.x, q.y) + 0.02
        b = fishing_boat(f"stranded boat {k}", q, yc + math.radians(20 + 35 * k), col=col, seed=k); b.rotation_euler = (RAD(rl), 0, b.rotation_euler.z)
    # the harbour floor's own clutter: a lifebuoy, a buoy, crates of nets, puddles left by the sea
    s.model("wooden_crate_01", u=1.05, depth=4.4, yaw=25, scale=0.9)
    pud = _mat("harbour puddle", "#5A7A86", rough=0.04)
    rp = random.Random(9)
    for k in range(9):
        q = s.at(rp.uniform(0.45, 1.05), rp.uniform(2.2, 8.0))
        if hole(q.x, q.y, 0.4) or math.hypot(q.x, q.y) < 0.8: continue
        o = K.sph(f"harbour puddle {k}", (q.x, q.y, gz(q.x, q.y) + 0.005), rp.uniform(0.25, 0.6), pud, scale=(1.0, rp.uniform(0.5, 0.9), 0.01), seg=20, ring=6)
        o.rotation_euler = (0, 0, rp.uniform(0, 3))
    gr2 = tussocks(1400, (-5, 5, -2.5, 4.0), gz, avoid=near, seed=4, tint="#7E8A44", size=(0.08, 0.22), name="harbour near grass")
    # the old port's stone mole and the town stepping up the hill behind it
    rs = random.Random(5); rk = FX.ph_mat("rocky_terrain_02", scale=1.2, tint="#8A8278", name="mole stone", bump=1.4)
    for k in range(34):
        q = s.at(-0.1 + 1.25 * k / 33, 12.0 + rs.uniform(-0.4, 0.4)); q.z = -0.1
        FX.block(f"mole rock {k}", tuple(q), rs.uniform(0.45, 0.8), rk, rs)
    town_row(s, "port house", -0.1, 1.1, 22.0, 0.2, 9, 11, hill=0.6)
    town_row(s, "hill house", -0.05, 1.05, 30.0, 2.2, 8, 12, hill=1.2)
    # THE seabed: a slab of the harbour floor, under the sea at first, that heaves up out of the water streaming
    SZ0, SZ1 = -0.33, 0.5
    sl = _E("seabed slab", loc=(0, 0, SZ0))
    g = FX.grid("seabed slab mud", c0.x - 2.4, c0.x + 2.4, c0.y - 1.6, c0.y + 1.6, lambda x, y: 0.04 * FX.fbm(x * 0.8, y * 0.8, 9), FX.ph_mat("brown_mud", scale=0.9, tint="#5A5038", name="wet seabed", bump=1.2), step=0.2)
    _P(g, sl); g.location = (0, 0, 0)
    side = LK.box("seabed slab side", (c0.x, c0.y, -0.62), (4.8, 3.2, 1.24), FX.ph_mat("rock_face", scale=0.45, tint="#8A7A62", name="wet seabed side", bump=2.0), bev=0.02, parent=sl)
    wg = tussocks(180, (c0.x - 2.2, c0.x + 2.2, c0.y - 1.4, c0.y + 1.4), lambda x, y: 0.0, avoid=onme, seed=8, tint="#5E7A3A", size=(0.1, 0.26), name="seabed weed")
    _P(wg, sl)
    # the slab's own boats: the near one sits on its edge and keels over toward him as the ground lifts it
    bA = fishing_boat("lifted boat near", Vector((0, 0, 0.02)) + rt * -0.8 + fh * 0.6, yc + RAD(78), col="#2A5C9A", seed=21); _P(bA, sl)
    bA.location = tuple(Vector((0, 0, 0.02)) + rt * -0.8 + fh * 0.6)
    bB = fishing_boat("lifted boat far", Vector((c0.x - 1.0, c0.y + 0.3, 0.02)), yc + RAD(-20), col="#C88A2A", seed=22); _P(bB, sl)
    bB.location = (c0.x - 1.0, c0.y + 0.3, 0.02)
    # the old quay wall behind the slab does NOT move: the sea's old line is painted bright along it at the water,
    # and the slab with its boats comes up past it, so it is the GROUND that rises, not the water that drains
    qs = FX.ph_mat("rock_face", scale=0.8, tint="#9A9088", name="old quay wall stone", bump=1.4)
    for k, (cx, cy, wx, wy) in enumerate(((c0.x, c0.y + 1.95, 6.0, 0.5), (c0.x - 2.75, c0.y + 0.1, 0.5, 4.2))):
        K.box(f"old quay wall {k}", (cx, cy, -0.45), (wx, wy, 1.1), qs, bev=0.02)
    K.box("old sea line stripe", (c0.x, c0.y + 1.69, -0.24), (6.0, 0.02, 0.09), _mat("old sea line blue", "#1E8AD8", rough=0.4, emit=0.4), bev=0.0)
    K.box("old sea line stripe side", (c0.x - 2.49, c0.y + 0.1, -0.24), (0.02, 4.2, 0.09), _mat("old sea line blue", "#1E8AD8", rough=0.4, emit=0.4), bev=0.0)
    for k in range(4):                                   # the old mooring rings, down at the old sea line
        q = Vector((c0.x - 2.0 + 1.3 * k, c0.y + 1.68, -0.12))
        bpy.ops.mesh.primitive_torus_add(major_segments=24, minor_segments=8, major_radius=0.06, minor_radius=0.012, location=tuple(q), rotation=(RAD(90), 0, 0))
        rg = bpy.context.active_object; rg.name = f"old quay ring {k}"; rg.data.materials.append(_mat("ring iron", "#3A3430", rough=0.5, metal=0.7))
    TR0, TR1 = 0.08, 0.62
    def rise(t):
        u = min(1.0, max(0.0, (t - TR0) / (TR1 - TR0))); u = u * u * (3 - 2 * u)
        return SZ0 + (SZ1 - SZ0) * u + (0.02 * min(1.0, max(0.0, (t - TR1) / (1 - TR1))) if t > TR1 else 0.0)
    arm_ = s.data.arm
    for f in range(1, s.NF + 1):
        t = (f - 1) / max(1, s.NF - 1)
        sl.location = (0, 0, rise(t)); sl.keyframe_insert("location", index=2, frame=f)
        arm_.location.z = rise(t); arm_.keyframe_insert("location", index=2, frame=f)   # the ground lifts HIM with it
    caused(s, sl)
    zA = bA.rotation_euler.z
    _key(bA, "rotation_euler", [(0.0, Euler((0, 0, zA))), (0.5, Euler((RAD(3), 0, zA))), (0.7, Euler((RAD(-9), 0, zA))), (1.0, Euler((RAD(-8), 0, zA)))], s)
    zB = bB.rotation_euler.z
    _key(bB, "rotation_euler", [(0.0, Euler((0, 0, zB))), (0.55, Euler((RAD(-3), 0, zB))), (0.8, Euler((RAD(12), 0, zB))), (1.0, Euler((RAD(11), 0, zB)))], s)
    caused(s, bA, bB)
    # the sea pours off it as it comes up: sheets of spray off each edge, and puddles left shining on the mud
    foam = _mat("harbour spray", "#EAF0F0", rough=0.3)
    sp = []
    for k, (dx, dy) in enumerate(((-2.3, 0), (2.3, 0), (0, -1.5), (0, 1.5), (-1.2, -1.5), (1.2, -1.5))):
        sp += s.debris(Vector((c0.x + dx, c0.y + dy, -0.3)), 40, 0.26 + 0.04 * k, foam, speed=1.6, size=(0.012, 0.03), seed=70 + k, up=1.4, spread=1.0, ground_z=-0.35)
    for k in range(4):
        s.dust(Vector((c0.x + (k - 1.5) * 1.3, c0.y - 1.5, -0.25)), 0.3 + 0.05 * k, w=0.8, h=0.9, dur=1.2, col=(0.9, 0.93, 0.95), dens=0.8, seed=40 + k)
    nm = ["old quay", "old sea line", "harbour sea", "mud", "ground", "harbour long grass", "harbour near grass", "harbour puddle", "lifebuoy", "ocean_buoy", "wooden_crate", "stranded boat", "mole rock", "port house", "hill house", "seabed", "lifted boat", "debris", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", bA), (0.04, "face", "surprised"), (0.3, "whoa"), (0.42, "face", "alarmed"), (0.6, "look", Vector((0, 0, -0.3)) + fh * -1.2, 1.2)])
    s.happens("a sunny old fishing port where the harbour floor has risen out of the sea: mud and long grass where water was, fishing boats lying in it; Data stands ankle-deep on the seabed beside a big blue-and-white fishing boat, and the ground under him and the boats heaves up out of the water, streaming spray, lifting them all far above the sea",
              [sl, bA, bB] + sp, 0.05, 0.9, moves=[sl, bA, bB] + sp)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """noon on the old stone quay of Pozzuoli: the quay wall drops far down to the water now, and a green band of old
    sea-slime runs along the wall just under its top, where the sea stood in 2005. Data, at the edge, lets down a
    weighted measuring tape from the old sea line; the lead weight sinks all the way down to today's water, and the
    tag at the bottom reads 4.5 FT"""
    s = D.Shot(globals(), "old_port_quay_wall_tide_line")
    s.sky("day", sun_az=-35)
    s.hero(u=0.68, height=0.26, face_v=0.6, cam_h=1.0, yaw=-52)
    rt, fh, yc = basis(s)
    QH = 1.35                                                        # today's water is this far under the quay top
    # the wall's face turns toward the lens on his left, so the drop to the water is seen
    n = (-rt * math.cos(RAD(50)) - fh * math.sin(RAD(50))).normalized(); e = Vector((-n.y, n.x, 0))
    if e.dot(fh) < 0: e = -e
    yb = math.atan2(-n.y, -n.x)
    best = None
    for sd_ in ("R", "L"):                                           # the hand that reaches furthest out over the edge
        for fa in (0.2, 0.4, 0.6, 0.8):
            for ou in (0.2, 0.5, 0.7, 0.9):
                q_ = s.hand_point(sd_, (fa, ou, -0.2), 0.0)
                if best is None or q_.dot(n) > best[0]: best = (q_.dot(n), sd_, (fa, ou, -0.2))
    sideH, SH = best[1], best[2]
    hp = s.hand_point(sideH, SH, 0.0)
    print(f"QUAY shot 2: hand {sideH} {SH} reaches {best[0]:.2f} toward the water", flush=True)
    E = max(0.1, hp.dot(n) - 0.08)                                   # the edge: short of his hand, his toes at the stone's lip
    top = FX.ph_mat("brick_floor", scale=0.8, tint="#8A8680", name="quay basalt paving", bump=1.0)
    wall = FX.ph_mat("rock_face", scale=0.9, tint="#C2B49A", name="quay tufa wall", bump=1.5)
    def Q(a, b, z=0.0): return n * a + e * b + Vector((0, 0, z))     # a: out over the water (+) or back onto the quay (-), b: along the edge
    c = Q(E - 10.0, 6.0); q = K.box("quay top", (c.x, c.y, -0.06), (20.0, 40.0, 0.12), top, bev=0.01); q.rotation_euler = (0, 0, yb)
    w_ = K.box("quay wall", (c.x, c.y, -0.12 - (QH + 0.5) / 2), (20.0, 40.0, QH + 0.5), wall, bev=0.03); w_.rotation_euler = (0, 0, yb)
    # the old sea line: dark green weed and white barnacle crust along the face just under its top
    for k, (z0, h_, col) in enumerate(((-0.17, 0.11, "#3E5A2E"), (-0.27, 0.09, "#56683A"), (-0.34, 0.05, "#D2CCBA"))):
        c = Q(E + 0.006 * (k + 1), 6.0); b = K.box(f"old sea line band {k}", (c.x, c.y, z0), (0.01, 40.0, h_), _mat(f"sea line {col}", col, rough=0.85), bev=0.0); b.rotation_euler = (0, 0, yb)
    FX.water(area=(-60, 60, -20, 120), z=-QH, col="#1C4A5A", wave=0.4, rough=0.05, drift=(0.15, 0.05), name="port water")
    # the wet foot of the wall at today's water, mussel crust on it, and rust streaks down the face
    for k, (z0, h_, col) in enumerate(((-QH + 0.12, 0.24, "#2E2A22"), (-QH + 0.02, 0.06, "#1E2A2A"))):
        c = Q(E + 0.007 * (k + 1), 6.0); b = K.box(f"wet stone band {k}", (c.x, c.y, z0), (0.01, 40.0, h_), _mat(f"wet stone {col}", col, rough=0.3), bev=0.0); b.rotation_euler = (0, 0, yb)
    rm_ = random.Random(19); mus = _mat("mussel black", "#16181C", rough=0.35)
    for k in range(260):
        p = Q(E + 0.012, rm_.uniform(-4.0, 12.0), -QH + rm_.uniform(0.0, 0.22))
        K.sph(f"wall mussel {k}", tuple(p), rm_.uniform(0.012, 0.025), mus, scale=(0.6, 1.0, 1.4), seg=8, ring=5)
    for k in range(70):
        p = Q(E + 0.012, rm_.uniform(-4.0, 12.0), -rm_.uniform(0.35, 1.1))
        K.box(f"wall stain streak {k}", tuple(p), (0.01, rm_.uniform(0.03, 0.08), rm_.uniform(0.12, 0.45)), _mat("stain rust", rm_.choice(("#5A3A22", "#3A3A30", "#6A5A40")), rough=0.8), bev=0.0).rotation_euler = (0, 0, yb)
    sw = _mat("drift weed", "#3E5A2A", rough=0.8)
    for k in range(40):
        p = Q(E + rm_.uniform(0.3, 4.0), rm_.uniform(-4.0, 10.0), -QH + 0.005)
        K.sph(f"floating weed {k}", tuple(p), rm_.uniform(0.05, 0.14), sw, scale=(1.0, rm_.uniform(0.3, 0.7), 0.04), seg=10, ring=5)
    for k, (da, db, col) in enumerate(((1.5, 4.2, "#2A5C9A"), (1.1, 2.6, "#2E7A5A"), (1.6, 6.0, "#B8402E"), (2.2, -3.5, "#C88A2A"))):
        p = Q(E + da, db, -QH - 0.2)
        b = fishing_boat(f"moored boat {k}", p, math.atan2(e.y, e.x) + RAD(8 * k), col=col, seed=30 + k); b.rotation_euler = (RAD(3 * (k - 1)), 0, b.rotation_euler.z)
        ring = Q(E + 0.02, db + 0.3, -0.06)
        K.cyl(f"mooring ring {k}", tuple(ring), 0.05, 0.015, _mat("ring iron", "#3A3632", rough=0.5, metal=0.8), rot=(0, RAD(90), yb), v=16)
        a_ = Vector(ring); b_ = p + Vector((0, 0, 0.55)) - n * 0.6; m_ = (a_ + b_) / 2 - Vector((0, 0, 0.2))
        K.capsule(f"mooring rope a {k}", tuple(a_), tuple(m_), 0.012, _mat("rope hemp", "#B89A6A", rough=0.9), seg=8)
        K.capsule(f"mooring rope b {k}", tuple(m_), tuple(b_), 0.012, _mat("rope hemp", "#B89A6A", rough=0.9), seg=8)
    # an iron ladder bolted to the face, its rungs ending in the air long before the water
    rust = _mat("ladder rust", "#6A3A22", rough=0.7, metal=0.6)
    for sd in (-0.13, 0.13):
        p = Q(E + 0.03, 1.4 + sd, -0.4); K.cyl(f"quay ladder rail {sd}", tuple(p), 0.015, 0.8, rust, v=8)
    for k in range(6):
        p = Q(E + 0.03, 1.4, -0.06 - 0.13 * k); K.cyl(f"quay ladder rung {k}", tuple(p), 0.012, 0.26, rust, rot=(RAD(90), 0, math.atan2(n.y, n.x)), v=8)
    # the quay's own things: bollards, a coil of rope, crates of nets, a fisherman's handcart
    for k, (da, db) in enumerate(((-0.35, 1.0), (-0.35, 4.5), (-0.35, 8.0))):
        p = Q(E + da, db); K.cyl(f"quay bollard {k}", (p.x, p.y, 0.14), 0.09, 0.28, _mat("bollard iron", "#2A2A2C", rough=0.5, metal=0.7), v=16)
    for k, (da, db) in enumerate(((-1.6, 2.4), (-2.4, 0.4), (-1.2, 5.6))):
        p = Q(E + da, db); s.model("wooden_crate_01", at=(p.x, p.y, 0.0), yaw=20 * k, scale=0.8)
        K.sph(f"net heap {k}", (p.x + 0.3, p.y, 0.05), 0.22, _mat("fishing net green", "#3E6A4A", rough=0.9), scale=(1.2, 1.0, 0.35), seg=16, ring=8)
    for k, (da, db) in enumerate(((-0.6, 3.0), (-0.8, -0.9))):
        p = Q(E + da, db); K.cyl(f"rope coil {k}", (p.x, p.y, 0.03), 0.16, 0.06, _mat("rope hemp", "#B89A6A", rough=0.9), v=20)
    s.model("lifebuoy", at=tuple(Q(E - 0.5, 6.4)), yaw=10, scale=1.0)
    rs_ = random.Random(14)
    for k in range(60):
        p = Q(E - rs_.uniform(0.3, 6.0), rs_.uniform(-3.0, 12.0))
        if (p - Vector((0, 0, 0))).length < 0.6: continue
        K.box(f"quay litter stone {k}", (p.x, p.y, 0.005), (rs_.uniform(0.03, 0.08), rs_.uniform(0.03, 0.06), 0.01), _mat("paving chip", rs_.choice(("#6A6660", "#9A948A", "#4A4642")), rough=0.8), bev=0.003)
    town_row(s, "quay house", 0.55, 1.2, 13.0, 0.0, 6, 21, hill=0.0)
    town_row(s, "far shore house", -0.15, 0.5, 34.0, 1.0, 8, 22, hill=2.0)
    vq = s.at(0.25, 90.0)                                 # Vesuvius across the bay, over Naples
    bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=34.0, radius2=3.0, depth=16.0, location=(vq.x, vq.y, 7.0))
    ve = bpy.context.active_object; ve.name = "far shore vesuvius"; ve.data.materials.append(_mat("vesuvius haze", "#7E8C9C", rough=0.9))
    # HIS tape: a reel in his hand out over the edge; the weight drops from the old sea line to the water far below
    reel = _E("tape reel", loc=tuple(hp))
    LK.cyl("tape reel case", (0, 0, 0.0), 0.06, 0.035, _mat("reel orange", "#E06A1A", rough=0.45), rot=(RAD(90), 0, yc), v=20, parent=reel)
    LK.cyl("tape reel hub", (0, 0, 0.0), 0.02, 0.045, _mat("reel hub", "#2A2A2A", rough=0.4, metal=0.5), rot=(RAD(90), 0, yc), v=12, parent=reel)
    x0 = Vector(hp) - Vector((0, 0, 0.09))
    if x0.dot(n) < E + 0.06: x0 += n * (E + 0.06 - x0.dot(n))
    zb = -QH + 0.08
    # once the weight is down he steps back off the edge in shock, the reel still in his hand (act BEFORE handle, carry sampled from his walk)
    TB = 0.68
    s.act([(0.02, "look", x0), (0.04, "face", "determined"), (0.6, "look", Vector((x0.x, x0.y, zb)), 1.2), (0.66, "face", "surprised"), (TB, "step", (-0.14, -0.08), 1.0)])
    ck = [(0.0, Vector(hp))] + [(t_, s.hand_point(sideH, SH, t_)) for t_ in [TB - 0.04 + i / s.NF for i in range(int(0.3 * s.NF))]] + [(1.0, s.hand_point(sideH, SH, 1.0))]   # every frame of the walk
    s.handle(reel, ck, side=sideH, both=False, back=None, under=0.0, lead=0.5)
    wt = _E("lead weight", loc=tuple(x0))
    LK.sph("lead weight body", (0, 0, -0.05), 0.045, _mat("lead grey", "#5A5E62", rough=0.35, metal=0.8), scale=(1, 1, 1.3), parent=wt, seg=16, ring=10)
    T0, T1 = 0.14, 0.66
    # the port's own tide gauge, bolted to the wall beside his tape: foot marks from today's water up to the old sea
    # line, "2005" painted at the old line, and "4.5 FT" big between them, lit up once his weight touches the water
    gb = x0.dot(e) + 0.34; zt, zw = -0.2, -QH
    zrot = math.atan2(n.x, -n.y)
    gc_ = Q(E + 0.012, 0.0) + e * gb; gc_.z = (zt + zw) / 2
    gbd = K.box("tide gauge board", tuple(gc_), (0.012, 0.22, zt - zw), _mat("gauge white", "#F4F1E8", rough=0.45), bev=0.004); gbd.rotation_euler = (0, 0, yb)
    gm = _mat("gauge mark black", "#141414", rough=0.5)
    for k in range(int((zt - zw) / 0.06) + 1):
        q = Q(E + 0.02, 0.0) + e * (gb - 0.05); q.z = zw + 0.06 * k
        K.box(f"tide gauge mark {k}", tuple(q), (0.006, 0.12 if k % 5 == 0 else 0.07, 0.012), gm, bev=0.0).rotation_euler = (0, 0, yb)
    ink = _mat("gauge ink red", "#C81E1A", rough=0.45)
    q = Q(E + 0.022, 0.0) + e * (gb + 0.02); q.z = zt - 0.06
    K.text("tide gauge 2005", "2005", tuple(q), 0.12, (math.pi / 2, 0, zrot), gm)
    hl = K.box("tide gauge rise band", tuple(Q(E + 0.016, 0.0) + e * gb + Vector((0, 0, (zt + zw) / 2))), (0.006, 0.2, zt - zw - 0.02), _mat("gauge rise yellow", "#FFD21A", rough=0.4, emit=0.5), bev=0.0)
    hl.rotation_euler = (0, 0, yb)
    q = Q(E + 0.024, 0.0) + e * (gb + 0.42); q.z = (zt + zw) / 2
    big = K.text("tide gauge 4.5 FT", "4.5 FT", tuple(q), 0.2, (math.pi / 2, 0, zrot), _mat("gauge paint black", "#101010", rough=0.4))
    pl_ = K.box("tide gauge label plate", tuple(Q(E + 0.016, 0.0) + e * (gb + 0.42) + Vector((0, 0, (zt + zw) / 2 + 0.07))), (0.006, 0.78, 0.3), _mat("gauge rise yellow", "#FFD21A", rough=0.4, emit=0.5), bev=0.0)
    pl_.rotation_euler = (0, 0, yb); s.appear(pl_, 0.0, show=False); s.appear(pl_, T1 + 0.02)
    s.appear(hl, 0.0, show=False); s.appear(hl, T1 + 0.02); s.appear(big, 0.0, show=False); s.appear(big, T1 + 0.02)
    _key(wt, "location", [(0.0, x0), (T0, x0), (T1, Vector((x0.x, x0.y, zb))), (0.74, Vector((x0.x, x0.y, zb + 0.04))), (1.0, Vector((x0.x, x0.y, zb + 0.03)))], s)
    caused(s, wt)
    tp = K.box("measuring tape strip", (0, 0, 0), (0.035, 0.004, 1.0), _mat("tape yellow", "#F2C81A", rough=0.4), bev=0.0)
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); bpy.context.view_layer.update()
        a_ = reel.matrix_world.translation - Vector((0, 0, 0.03)); b_ = wt.matrix_world.translation + Vector((0, 0, 0.16))
        L_ = max(0.01, (a_ - b_).length)
        tp.location = (a_ + b_) / 2; tp.scale = (1, 1, L_)
        tp.rotation_euler = (a_ - b_).to_track_quat('Z', 'Y').to_euler()
        for path in ("location", "scale", "rotation_euler"): tp.keyframe_insert(path, frame=f)
    caused(s, tp)
    s.debris(Vector((x0.x, x0.y, -QH + 0.02)), 24, T1, _mat("port splash", "#E8EEF0", rough=0.3), speed=0.9, size=(0.008, 0.02), seed=12, up=1.2, spread=0.6, ground_z=-QH)
    nm = ["tide gauge", "far shore", "quay", "old sea line", "port water", "moored boat", "mooring", "quay ladder", "quay bollard", "quay house", "far shore house", "tape", "lead weight", "measuring tape", "debris", "fx ", "wooden_crate", "net heap", "rope coil", "lifebuoy", "quay litter", "wet stone", "wall mussel", "wall stain", "floating weed"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("noon on an old stone quay: the wall drops far down to the water, a green band of old sea-slime runs along it just under the top where the sea used to be; Data at the edge lowers a weighted yellow measuring tape from that old sea line, and the weight sinks all the way down to today's water, its tag reading 4.5 FT",
              [wt, tp], T0, T1 + 0.05, moves=[wt, tp, reel])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """dusk on the Solfatara crater's yellow ground, cut open in front of the lens like a slice of cake: under Data's
    feet the layers go down through pale tuff, a grey cap of rock and a chamber of hot water to cracked rock and a
    glowing dome of magma. Gas streams up the cracks into the water, which boils from blue to orange and swells, and the
    lid of rock with the town on it bulges up into a dome beside him as he turns to it, steam jetting from its vents"""
    s = D.Shot(globals(), "volcano_cutaway_steam_valve_chamber")
    s.sky("evening", sun_az=150)
    s.hero(u=0.3, height=0.13, face_v=0.68, cam_h=0.12, yaw=36)
    rt, fh, yc = basis(s)
    CF = -0.3                                            # the cut face: everything nearer the lens than this is gone
    W0, W1 = -3.0, 6.0                                   # its extent across the frame (along rt)
    BK = 6.0                                             # how far back the block runs
    def slab(name, z0, z1, m, a0, a1, root=None):
        c = rt * ((a0 + a1) / 2) + fh * ((CF + BK) / 2) + Vector((0, 0, (z0 + z1) / 2))
        if root is not None: c = c - root.location
        o = K.box(name, tuple(c), (a1 - a0, BK - CF, z1 - z0), m, bev=0.004); o.rotation_euler = (0, 0, yc)
        if root is not None: _P(o, root); o.location = tuple(c)
        return o
    tuff = FX.ph_mat("cliff_side", scale=0.8, tint="#E2CFA0", name="tuff rock", bump=1.4)
    cap = FX.ph_mat("rock_face", scale=0.7, tint="#6A6662", name="cap rock", bump=1.4)
    frac = FX.ph_mat("rock_face_01", scale=0.6, tint="#3A2C26", name="fractured deep rock", bump=1.6)
    sulfur = FX.ph_mat("coast_sand_01", scale=1.2, tint="#E0CC70", name="solfatara sulfur ground", bump=1.0)
    hotw = _mat("hot water chamber", "#1E5A8A", rough=0.08, emit=0.25)
    magma = _mat("magma molten", "#7A1804", rough=0.6, emit=0.45)
    crust = _mat("magma crust", "#2A1410", rough=0.9)
    LA, LB = 0.35, 4.6                                   # the stretch of the lid that bulges (to his right)
    for nm_, a0, a1 in (("left", W0, LA), ("far", LB, W1)):
        slab(f"crater ground {nm_}", -0.06, 0.0, sulfur, a0, a1); slab(f"tuff {nm_}", -0.42, -0.06, tuff, a0, a1); slab(f"cap rock {nm_}", -0.66, -0.42, cap, a0, a1)
    lid = []
    for k, (a0, a1) in enumerate([(LA + (LB - LA) * i / 7, LA + (LB - LA) * (i + 1) / 7) for i in range(7)]):
        root = _E(f"rock lid {k}", loc=tuple(rt * ((a0 + a1) / 2) + fh * 1.0 + Vector((0, 0, -0.66))))
        slab(f"rock lid ground {k}", -0.06, 0.0, sulfur, a0 + 0.004, a1 - 0.004, root); slab(f"rock lid tuff {k}", -0.42, -0.06, tuff, a0 + 0.004, a1 - 0.004, root)
        slab(f"rock lid cap {k}", -0.66, -0.42, cap, a0 + 0.004, a1 - 0.004, root)
        lid.append(root)
    walls = ["#D9A86A", "#E2B7A0", "#EAD9B8", "#C97E5A", "#E8C88A"]
    for k in range(14):
        a = LA + 0.25 + (LB - LA - 0.5) * (k % 7) / 6; dd = 1.6 + (k // 7) * 1.0
        seg = min(6, max(0, int((a - LA) / ((LB - LA) / 7))))
        hz = italian_house(f"lid town house {k}", rt * a + fh * dd, yc, w=0.34, d=0.3, storeys=2 + k % 2, wall=walls[k % 5], seed=60 + k, st_h=0.15)
        wp = Vector(hz.location); _P(hz, lid[seg]); hz.location = tuple(wp - lid[seg].location)
    wc = slab("hot water chamber", -1.1, -0.66, hotw, W0, W1)
    slab("fractured rock", -1.55, -1.1, frac, W0, W1)
    slab("deep rock", -3.6, -1.55, frac, W0, W1)
    MX, MZ = 1.6, -2.5                                   # the magma chamber: a glowing dome-topped pool in the deep rock
    K.sph("magma chamber", tuple(rt * MX + fh * (CF - 0.02) + Vector((0, 0, MZ))), 1.0, magma, scale=(2.1, 0.04, 0.72), seg=48, ring=24).rotation_euler = (0, 0, yc)
    0 and K.capsule("magma conduit", tuple(rt * MX + fh * (CF - 0.03) + Vector((0, 0, MZ + 0.6))), tuple(rt * (MX + 0.1) + fh * (CF - 0.03) + Vector((0, 0, -1.15))), 0.1, magma, seg=12, ra=0.22, rb=0.07)
    rk = random.Random(17)
    for k in range(40):                                  # dark crust floating on the magma, seen on the cut face
        a = rk.uniform(MX - 1.6, MX + 1.6); z = rk.uniform(MZ - 0.4, MZ + 0.45); p = rt * a + fh * (CF - 0.07)
        o = FX.block(f"magma crust {k}", (p.x, p.y, z), rk.uniform(0.06, 0.16), crust, rk, squash=0.5); o.scale = (o.scale[0], 0.05, o.scale[2])
    vein = _mat("magma vein hot", "#FFC040", rough=0.4, emit=7.0)
    for k in range(10):                                  # white-hot veins running through the melt
        a = rk.uniform(MX - 1.5, MX + 1.0); z = rk.uniform(MZ - 0.35, MZ + 0.35); p0 = rt * a + fh * (CF - 0.075)
        for jj in range(5):
            a2 = a + rk.uniform(0.1, 0.3); z2 = z + rk.uniform(-0.08, 0.08); p1 = rt * a2 + fh * (CF - 0.075)
            K.capsule(f"magma vein {k} {jj}", (p0.x, p0.y, z), (p1.x, p1.y, z2), 0.012, vein, seg=6); a, z, p0 = a2, z2, p1
    FX.glow_light(tuple(rt * 1.5 + fh * (CF - 0.7) + Vector((0, 0, -2.0))), power=200.0, name="magma glow")
    FX.glow_light(tuple(rt * 0.0 + fh * (CF - 1.6) + Vector((0, 0, 0.6))), power=90.0, col=(1.0, 0.85, 0.7), name="face fill glow")
    crk = _mat("rock crack dark", "#0A0604", rough=0.9)
    rc = random.Random(31); paths = []
    for k in range(8):
        a = rc.uniform(LA, LB); z = -1.55; pts = [(a, z)]
        while z < -1.1:
            z2 = min(-1.1, z + rc.uniform(0.08, 0.14)); a2 = a + rc.uniform(-0.12, 0.12)
            p0 = rt * a + fh * (CF - 0.004); p1 = rt * a2 + fh * (CF - 0.004)
            K.capsule(f"rock crack {k}", (p0.x, p0.y, z), (p1.x, p1.y, z2), 0.016, crk, seg=6); pts.append((a2, z2)); a, z = a2, z2
        paths.append(pts)
    G0, G1 = 0.12, 0.3
    # the gas cooks the water: it turns from blue to a boiling orange as the gas pours in
    bsdf = hotw.node_tree.nodes["Principled BSDF"]
    for t_, col_, em_ in ((0.0, (0.012, 0.1, 0.25, 1), 0.25), (G1, (0.012, 0.1, 0.25, 1), 0.25), (0.82, (0.75, 0.16, 0.02, 1), 0.7), (1.0, (0.8, 0.18, 0.02, 1), 0.8)):
        f_ = D._F(s.T(t_))
        bsdf.inputs["Base Color"].default_value = col_; bsdf.inputs["Base Color"].keyframe_insert("default_value", frame=f_)
        bsdf.inputs["Emission Color"].default_value = col_; bsdf.inputs["Emission Color"].keyframe_insert("default_value", frame=f_)
        bsdf.inputs["Emission Strength"].default_value = em_; bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f_)
    gm = _mat("magma gas glow", "#FF9A40", rough=0.3, emit=8.0); gas = []
    rg = random.Random(7)
    for k in range(56):
        pts = paths[k % len(paths)]; t0 = G1 - 0.05 + 0.42 * (k / 56) + rg.uniform(0, 0.03); t1 = min(0.98, t0 + 0.2)
        o = K.sph(f"gas glow bubble {k}", (0, 0, 0), rg.uniform(0.045, 0.075), gm, seg=12, ring=8)
        a0, z0 = pts[0]; a1, z1 = pts[-1]
        p0 = rt * a0 + fh * (CF - 0.03) + Vector((0, 0, z0)); p1 = rt * (a1 + rg.uniform(-0.1, 0.1)) + fh * (CF - 0.03) + Vector((0, 0, -0.85 + rg.uniform(-0.08, 0.08)))
        _key(o, "location", [(0.0, p0), (t0, p0), (t1, p1), (1.0, p1)], s)
        s.appear(o, t0); s.appear(o, t1, show=False); gas.append(o)
    W_0 = Vector(wc.location)
    _key(wc, "scale", [(0.0, Vector((1, 1, 1))), (G1 + 0.05, Vector((1, 1, 1))), (0.9, Vector((1, 1, 1.55))), (1.0, Vector((1, 1, 1.56)))], s)
    _key(wc, "location", [(0.0, W_0), (G1 + 0.05, W_0), (0.9, W_0 + Vector((0, 0, 0.12))), (1.0, W_0 + Vector((0, 0, 0.122)))], s)
    caused(s, wc)
    for k, rise in enumerate([0.46 * math.sin(math.pi * (i + 0.5) / 7) for i in range(7)]):
        L0 = Vector(lid[k].location)
        _key(lid[k], "location", [(0.0, L0), (G1 + 0.08, L0), (0.9, L0 + Vector((0, 0, rise))), (1.0, L0 + Vector((0, 0, rise + 0.004)))], s)
        caused(s, lid[k])
    for k in range(7):                                    # each strip tips with the dome's slope, so it swells instead of stepping
        tl = -math.cos(math.pi * (k + 0.5) / 7) * 9
        _key(lid[k], "rotation_euler", [(0.0, Euler((0, 0, 0))), (G1 + 0.08, Euler((0, 0, 0))), (0.9, Euler(fh * RAD(tl))), (1.0, Euler(fh * RAD(tl)))], s)
    s.act([(0.04, "look", Vector(rt * MX + Vector((0, 0, MZ))), 1.0), (0.05, "face", "worried"), (0.3, "turn", 70, 1.6), (0.34, "look", lid[3], 1.4), (G1 + 0.06, "face", "alarmed")])
    for k, a in enumerate((1.4, 2.7, 3.9)):
        p = rt * a + fh * 0.9; FX.steam(base=(p.x, p.y, 0.25), w=0.3, h=1.4, keys=[(0.0, 0.0), (s.T(0.64), 0.0), (s.T(0.74), 1.0), (s.DUR, 1.0)], seed=k, name=f"vent steam {k}")
    rs_ = random.Random(3)
    for k in range(30):
        p = rt * rs_.uniform(W0, LA - 0.2) + fh * rs_.uniform(0.4, 5.0)
        if p.length < 0.5: continue
        FX.block(f"crater stone {k}", (p.x, p.y, 0.0), rs_.uniform(0.05, 0.14), tuff, rs_)
    nm = ["crater ground", "tuff", "cap rock", "rock lid", "lid town house", "hot water chamber", "fractured rock", "magma", "rock crack", "magma", "deep rock", "gas glow", "crater stone", "fx ", "steam"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("dusk on yellow volcanic ground cut open like a slice of cake: under Data's feet the layers run down through pale rock, a grey cap of rock and a blue chamber of hot water to cracked rock and glowing orange magma at the bottom. Glowing gas streams up the cracks from the domed magma chamber into the water, which turns from blue to a boiling orange and swells, and the lid of rock with a little town on it bulges up into a dome, right beside Data, who stumbles back from it, while steam jets from its vents",
              lid + gas + [wc], G0, 0.95, moves=lid + gas)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """dusk, close in a narrow lane of the old town, the nearest house front filling the left of the frame, washing on
    lines overhead. The quake hits: the lane shakes, a jagged crack rips the house wall open from the ground to the
    roof until there is a dark gap, bricks and plaster tumble out of it in dust, the quake throws Data off his feet,
    and a family bursts out of a doorway down the lane and runs past him toward the lens"""
    s = D.Shot(globals(), "cracking_lane_of_painted_houses")
    s.sky("dusk", sun_az=-120)
    s.hero(u=0.66, height=0.27, face_v=0.5, cam_h=0.7, yaw=-8)
    rt, fh, yc = basis(s)
    XL, XR = -0.8, 1.5                                   # the house fronts left and right
    pav = FX.ph_mat("brick_floor", scale=0.7, tint="#C4BEB2", name="lane basalt paving", bump=1.2)
    c = rt * ((XL + XR) / 2) + fh * 5.0
    o = K.box("lane paving", (c.x, c.y, -0.15), (XR - XL + 0.8, 18.0, 0.3), pav, bev=0.005); o.rotation_euler = (0, 0, yc)
    walls = ["#D9A86A", "#E2B7A0", "#EAD9B8", "#C97E5A", "#E8C88A", "#D4A0A0", "#F0E2C8"]; rw = random.Random(4)
    near = None
    for side, x, yaw in ((-1, XL, yc + RAD(90)), (1, XR, yc - RAD(90))):
        b = -2.6 if side < 0 else -1.0
        while b < 13.0:
            first = side < 0 and near is None and b > -1.0
            w = rw.uniform(1.8, 2.4) if not first else 3.0; p = rt * x + fh * (b + w / 2)
            h_ = italian_house(f"lane house {side} {int(b * 10)}", p, yaw, w=w, d=2.0, storeys=rw.choice((3, 4)), wall=rw.choice(walls), seed=int(b * 10) + (50 if side > 0 else 0), lit=rw.random() < 0.4)
            if first: near = (p, w)
            b += w
    rr = random.Random(8); cloth = []
    for k, (bb, z) in enumerate(((2.4, 2.3), (5.5, 2.6), (8.5, 2.4))):
        a_ = rt * (XL + 0.05) + fh * bb + Vector((0, 0, z)); b_ = rt * (XR - 0.05) + fh * bb + Vector((0, 0, z))
        K.capsule(f"washing line {k}", tuple(a_), tuple(b_), 0.004, _mat("line white", "#E8E8E0", rough=0.6), seg=6)
        for j in range(5):
            cc = a_.lerp(b_, 0.15 + 0.17 * j) - Vector((0, 0, 0.15))
            o = K.box(f"washing cloth {k} {j}", tuple(cc), (0.22, 0.01, 0.28), _mat(f"cloth {j}", rr.choice(("#E8E4DA", "#3A6AA0", "#C84A3A", "#E8C84A", "#6A9A6A")), rough=0.8), bev=0.0)
            o.rotation_euler = (0, 0, yc); cloth.append(o)
    for k, bb in enumerate((2.0, 7.0)):
        p = rt * (XR - 0.25) + fh * bb; s.model("street_lamp_01", at=(p.x, p.y, 0.0), yaw=math.degrees(yc) - 90, scale=0.8)
        FX.glow_light((p.x, p.y, 1.9), power=60.0, col=(1.0, 0.7, 0.4), name=f"lane lamp glow {k}")
    for k, bb in enumerate((1.4, 4.6)):
        p = rt * (XR - 0.25) + fh * bb; s.model("potted_plant_02", at=(p.x, p.y, 0.0), scale=0.9)
    FX.glow_light(tuple(rt * 0.4 + fh * -1.2 + Vector((0, 0, 1.6))), power=70.0, col=(1.0, 0.85, 0.7), name="lane fill")
    TQ, TS = 0.1, 0.3                                   # the quake starts, and the wall rips open
    s.shake(TQ, amp=0.06, dur=2.6)
    # the near house front rips open: a dark gap from the ground to the roof, its jagged edges pulling apart
    p0, w0 = near; gc = p0 + fh * 0.2 + rt * 0.012; GH = 3.0; GW = 1.0
    gap = _E("wall split gap", loc=tuple(gc)); gap.rotation_euler = (0, 0, yc)
    LK.box("wall split gap dark", (0, 0, GH / 2), (0.02, 1.0, GH), _mat("split inside dark", "#0C0806", rough=0.95), bev=0.0, parent=gap)
    s.appear(gap, TS)
    _key(gap, "scale", [(0.0, Vector((1, 0.001, 1))), (TS, Vector((1, 0.001, 1))), (TS + 0.06, Vector((1, GW * 0.7, 1))), (TS + 0.14, Vector((1, GW, 1))), (1.0, Vector((1, GW * 1.04, 1)))], s)
    caused(s, gap)
    crk = _mat("wall crack dark", "#1A1410", rough=0.9); rc = random.Random(12)
    for sd in (-1, 1):                                   # the two torn edges, zigzag, carried apart with the gap
        ed = _E(f"wall split edge {sd}", loc=tuple(gc + rt * 0.004)); z = 0.0; off = 0.0; prev = Vector((0, 0, 0))
        for j in range(12):
            z2 = z + GH / 12; off2 = rc.uniform(-0.06, 0.06); q = Vector((0, 0, 0)) + fh * off2 + Vector((0, 0, z2))
            LK.capsule(f"wall split edge {sd} {j}", tuple(prev), tuple(q), 0.03, crk, seg=6, parent=ed); prev = q; z = z2
        _key(ed, "location", [(0.0, Vector(gc)), (TS, Vector(gc)), (TS + 0.06, Vector(gc) + fh * sd * GW * 0.35), (TS + 0.14, Vector(gc) + fh * sd * GW * 0.5), (1.0, Vector(gc) + fh * sd * GW * 0.52)], s)
        s.appear(ed, TS); caused(s, ed)
    for j in range(7):                                   # hairline cracks racing out from the split
        a = gc + fh * rc.choice((-1, 1)) * 0.3; z = rc.uniform(0.4, 2.4); tk = TS + 0.02 + 0.015 * j
        for i in range(4):
            a2 = a + fh * rc.uniform(-0.25, 0.25); z2 = z + rc.uniform(-0.25, 0.25)
            o = K.capsule(f"wall crack {j} {i}", (a.x, a.y, z), (a2.x, a2.y, z2), 0.014, crk, seg=6); s.appear(o, tk + 0.01 * i); a, z = a2, z2
    brick = FX.ph_mat("plastered_wall", scale=0.4, tint="#B07A5A", name="wall bricks")
    pl = FX.ph_mat("plastered_wall", scale=0.4, tint="#D8C8A8", name="fallen plaster")
    falls = []
    for j in range(12):                                  # bricks and plaster tumble out of the gap onto the paving
        zz = rc.uniform(0.9, 2.8); q = gc + rt * 0.05 + fh * rc.uniform(-0.15, 0.15)
        o = K.box(f"falling brick {j}", (q.x, q.y, zz), (rc.uniform(0.16, 0.24), rc.uniform(0.08, 0.11), rc.uniform(0.06, 0.08)), brick if j % 3 else pl, bev=0.006)
        t0 = TS + 0.04 + 0.035 * j; e = q + rt * rc.uniform(0.25, 0.7) + fh * rc.uniform(-0.3, 0.3)
        s.fall(o, (q.x, q.y, zz), (e.x, e.y, 0.05), t0, t0 + 0.1, spin=(rc.uniform(-300, 300), rc.uniform(-300, 300), 0), bounce=0.04)
        falls.append(o)
    for k in range(3):
        s.dust(gc + rt * 0.4 + Vector((0, 0, 0.0)), TS + 0.05 + 0.08 * k, w=0.9, h=1.2, dur=1.4, col=(0.78, 0.72, 0.64), dens=1.0, seed=30 + k)
    # a family bursts out of a door down the lane and runs past him, toward the lens
    fam = []
    for k, (shirt, h, dx, d0) in enumerate((("#3A6AA0", 1.25, 0.98, 3.0), ("#C84A3A", 0.82, 1.25, 3.5), ("#E8C84A", 0.7, 1.1, 3.25))):
        pr = person(f"running family {k}", shirt, h=h); pr.rotation_euler = (0, 0, yc)
        t0 = TQ + 0.06 + 0.03 * k; t1 = 0.95
        def pos(t, dx=dx, d0=d0, t0=t0, t1=t1, h=h):
            u = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
            q = rt * dx + fh * (d0 - (d0 + 2.6) * u)
            return Vector((q.x, q.y, abs(math.sin(u * 40)) * 0.05 * h if 0 < u < 1 else 0.0))
        _lin_keys(pr, "location", lambda t, pos=pos: pos(t / s.DUR), s, step=1)
        _key(pr, "rotation_euler", [(0.0, Euler((0, 0, yc))), (t0, Euler((0, 0, yc))), (t0 + 0.04, Euler((RAD(12), 0, yc)) if False else Euler((0, 0, yc)))], s)
        caused(s, pr); fam.append(pr)
    for k, o in enumerate(cloth):
        if k == 2: continue
        z0 = o.rotation_euler.copy()
        _lin_keys(o, "rotation_euler", lambda t, k=k, z0=z0: Euler((z0.x + (0.3 * math.sin(t * 9 + k) * min(1.0, max(0.0, t - s.T(TQ)) * 2) * math.exp(-max(0.0, t - s.T(TQ)) * 0.35)), z0.y, z0.z)), s, step=2)
        caused(s, o)
    s.fall(cloth[2], tuple(cloth[2].location), (cloth[2].location.x + rt.x * 0.3, cloth[2].location.y + rt.y * 0.3, 0.01), TS + 0.06, TS + 0.18, spin=(120, 40, 0))   # a cloth snaps loose
    cam = s.cam; R0 = cam.rotation_euler.to_matrix()                # the lens tips into a shuddering Dutch angle with the quake
    for f in range(1, s.NF + 1):
        x = (f - 1) / max(1, s.NF - 1)
        rl = 0.0 if x < TQ else RAD(4.0) * (1 - math.exp(-(x - TQ) * 12)) + RAD(2.2) * math.sin((x - TQ) * 70) * math.exp(-(x - TQ) * 4)
        cam.rotation_euler = (R0 @ Matrix.Rotation(rl, 3, 'Z')).to_euler(cam.rotation_mode if cam.rotation_mode in ('XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX') else 'XYZ')
        cam.keyframe_insert("rotation_euler", frame=f)
    # the quake throws him off his feet, away from the wall
    hop(s, [(0.0, 0.0), (TS + 0.02, 0.0), (TS + 0.06, 0.16), (TS + 0.1, 0.18), (TS + 0.15, 0.0), (TS + 0.18, 0.03), (TS + 0.21, 0.0)])
    arm_ = s.data.arm; a0_ = Vector(arm_.location)
    for t_, u_ in ((0.0, 0.0), (TS + 0.02, 0.0), (TS + 0.1, 0.14), (TS + 0.15, 0.22), (TS + 0.21, 0.24), (1.0, 0.24)):
        f_ = D._F(s.T(t_)); arm_.location.x = a0_.x + rt.x * u_; arm_.location.y = a0_.y + rt.y * u_
        arm_.keyframe_insert("location", index=0, frame=f_); arm_.keyframe_insert("location", index=1, frame=f_)
    nm = ["lane", "lane house", "washing", "street_lamp", "potted_plant", "debris", "wall crack", "wall split", "falling brick", "running family", "fx ", "washing cloth"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", fh * 5 + Vector((0, 0, 0.8))), (0.04, "face", "worried"), (TQ + 0.02, "face", "alarmed"), (TQ + 0.03, "whoa"),
           (TS + 0.04, "look", gc + Vector((0, 0, 1.4)), 0.8), (0.62, "look", fam[0], 1.2)])
    s.happens("dusk, close in a narrow lane of painted houses: the quake shakes it hard, a jagged crack rips the near house wall open from the ground to the roof into a dark gap, bricks and plaster tumble out in dust, Data is thrown off his feet, and a family runs out of a doorway past him toward the camera",
              _meshes(gap) + falls, TQ, 0.9, moves=[gap] + falls + fam)
    return s.done()


# ======================================================================================================= shot 5
def tent(name, loc, yaw, col, r=0.55, h=0.6):
    """a camping dome tent: a fabric dome on two crossing poles, a door flap. Root on the ground at its middle"""
    root = _E(name, loc=tuple(loc)); root.rotation_euler = (0, 0, yaw)
    LK.sph(name + " fly", (0, 0, 0), r, _mat(f"tent nylon {col}", col, rough=0.55), scale=(1.0, 0.85, h / r), parent=root, seg=24, ring=12)
    pole = _mat("tent pole", "#2A2A2A", rough=0.4, metal=0.6)
    for sd in (-1, 1):
        o = LK.cyl(name + " pole", (0, 0, h * 0.02), 0.008, 2.0 * r, pole, v=6, parent=root); o.rotation_euler = (0, RAD(90), sd * RAD(40))
    LK.box(name + " door", (0, -r * 0.82, h * 0.32), (r * 0.6, 0.01, h * 0.55), _mat("tent door dark", "#1A2230", rough=0.7), bev=0.0, parent=root)
    return root


def shot5():
    """dusk in a town park full of tents under the street lamps, families standing by them, the crater rim long on the
    sky. Behind the camp the family's own cracked house, taped off with a NO ENTRY sign, keeps rising on its patch of
    ground past a post with the old ground line painted on it; Data carries their suitcase out toward their tent"""
    s = D.Shot(globals(), "red_zone_park_tents_at_night")
    s.sky("day", sun_az=40)
    s.hero(u=0.24, height=0.45, face_v=0.57, cam_h=0.6, yaw=30)
    rt, fh, yc = basis(s)
    gz = lambda x, y: 0.03 * FX.fbm(x * 0.5, y * 0.5, 2)
    s.ground("grass", area=(-25, 25, -6, 45), zfn=gz, step=0.3, tint="#3E5A2E")
    tussocks(900, (-6, 6, -2, 8), gz, avoid=lambda x, y: math.hypot(x, y) < 0.5, seed=2, tint="#4A6A34", size=(0.05, 0.12), name="park lawn tufts")
    town_row(s, "camp hill house", -0.15, 1.15, 18.0, 0.4, 10, 41, hill=1.6)      # the town up the hill closes the sky
    town_row(s, "camp far house", -0.1, 1.1, 26.0, 1.6, 9, 42, hill=2.2)
    # the camp: tents in rows, a family by each, camping chairs, a lantern
    cols = ["#2A5CA8", "#E07A1A", "#2E8A5A", "#C83A2A", "#3A7AC8", "#E0B020"]; rc = random.Random(6)
    for k, (u, dp) in enumerate(((0.66, 4.4), (0.52, 7.4), (0.06, 9.5), (0.62, 10.5), (0.85, 7.5), (0.98, 4.6), (0.3, 12.0), (0.75, 13.0), (0.5, 16.0))):
        q = s.at(u, dp); tent(f"camp tent {k}", q, yc + RAD(rc.uniform(-30, 30)), cols[k % len(cols)], r=0.55 + 0.05 * (k % 2), h=0.6)
        if k % 2 == 0:
            for j, (sh, hh) in enumerate((("#3A5A8A", 0.95), ("#A84A5A", 0.7))):
                pp = person(f"camp person {k} {j}", sh, h=hh); pp.location = tuple(q - fh * 0.9 + rt * (0.35 * j - 0.15)); pp.rotation_euler = (0, 0, yc + RAD(rc.uniform(-40, 40)))
    for k, (u, dp) in enumerate(((0.2, 3.0), (0.9, 6.0))):
        q = s.at(u, dp); FX.glow_light((q.x, q.y, 0.3), power=6.0, col=(1.0, 0.75, 0.45), name=f"camp lantern glow {k}")
        K.cyl(f"camp lantern {k}", (q.x, q.y, 0.08), 0.04, 0.16, _mat("lantern lit", "#FFD08A", rough=0.3, emit=4.0), v=12)
    for k, (u, dp) in enumerate(((0.02, 6.0), (0.62, 11.0), (1.05, 10.0))):
        q = s.at(u, dp); s.model("street_lamp_01", at=(q.x, q.y, 0.0), yaw=math.degrees(yc), scale=1.0)
        FX.glow_light((q.x, q.y, 2.3), power=120.0, col=(1.0, 0.62, 0.3), r=0.3, name=f"park lamp glow {k}")
    # the town behind, dark and cracked, a few windows lit, and the crater rim long on the sky
    town_row(s, "dark apartment", -0.2, 1.2, 22.0, 0.0, 9, 41, hill=0.0, lit=True)
    rim = FX.grid("crater rim hills", -80, 80, 60, 120, lambda x, y: 6.0 + 5.0 * FX.fbm(x * 0.03, y * 0.03, 5) - 0.02 * abs(x), _mat("rim dark", "#141816", rough=0.9), step=2.0)
    # light on the near camp: a street lamp over his shoulder and a lantern hung on the family's tent pole
    kq = s.at(0.85, 1.4); FX.glow_light((kq.x, kq.y, 1.9), power=650.0, col=(1.0, 0.66, 0.36), r=0.4, name="near park lamp glow")
    s.model("street_lamp_01", at=tuple(s.at(1.02, 2.2)), yaw=math.degrees(yc), scale=1.0)
    lq = s.at(0.3, 2.2); FX.glow_light((lq.x, lq.y, 0.5), power=40.0, col=(1.0, 0.78, 0.5), name="family lantern glow")
    K.cyl("family lantern", (lq.x, lq.y, 0.09), 0.045, 0.18, _mat("lantern lit", "#FFD08A", rough=0.3, emit=4.0), v=12)
    # the family's things on the grass: folding chairs, a cool box, bottles of water, a rolled sleeping mat
    rc2 = random.Random(16)
    for k, (u, dp) in enumerate(((0.12, 2.4), (0.55, 4.6), (0.95, 3.2), (0.22, 5.4), (0.7, 2.0))):
        q = s.at(u, dp)
        kind = k % 3
        if kind == 0:
            K.box(f"camp cool box {k}", (q.x, q.y, 0.1), (0.3, 0.2, 0.2), _mat("cool box blue", "#2A6AA8", rough=0.5), bev=0.02)
        elif kind == 1:
            K.cyl(f"camp sleeping mat {k}", (q.x, q.y, 0.07), 0.07, 0.45, _mat("mat green", "#3E7A4A", rough=0.7), rot=(RAD(90), 0, rc2.uniform(0, 3)), v=14)
        else:
            for jj in range(3): K.cyl(f"camp water bottle {k} {jj}", (q.x + 0.06 * jj, q.y, 0.09), 0.03, 0.18, _mat("bottle clear", "#9AC8E0", rough=0.15), v=10)
    # THEIR home, just behind the camp: cracked, taped off, NO ENTRY, and the ground under it still rising out of the
    # park lawn past a painted mark on a post that does not move
    hq = s.at(0.7, 5.6); hq.z = 0.0
    home = _E("their home rising", loc=tuple(hq))
    soil = FX.ph_mat("brown_mud", scale=0.6, tint="#6A5240", name="raw soil face", bump=1.6)
    LK.box("their home ground slab", tuple(-fh * 0.2 + Vector((0, 0, -0.4))), (3.0, 2.8, 0.8), soil, bev=0.01, parent=home)
    LK.box("their home lawn top", tuple(-fh * 0.2 + Vector((0, 0, 0.005))), (3.0, 2.8, 0.01), _mat("lawn top", "#4A6A34", rough=0.9), bev=0.0, parent=home)
    hh = italian_house("their home house", Vector((0, 0, 0)), yc, w=2.2, d=1.8, storeys=4, wall="#E2B7A0", seed=91, lit=False)
    _P(hh, home); hh.location = (0, 0, 0)
    tape = _mat("police tape", "#E8201A", rough=0.5); crk = _mat("home crack dark", "#120C08", rough=0.9)
    for sd in (-1, 1):
        LK.capsule(f"their home door tape {sd}", tuple(rt * (-0.35 * sd) - fh * 0.02 + Vector((0, 0, 0.15))), tuple(rt * (0.35 * sd) - fh * 0.02 + Vector((0, 0, 0.95))), 0.018, tape, seg=6, parent=home)
    rh = random.Random(23); pz = rt * 0.6 - fh * 0.02 + Vector((0, 0, 0.1))
    for j in range(10):
        q = pz + rt * rh.uniform(-0.12, 0.12) + Vector((0, 0, 0.26))
        LK.capsule(f"their home crack {j}", tuple(pz), tuple(q), 0.022, crk, seg=6, parent=home); pz = q
    _key(home, "location", [(0.0, Vector(hq)), (0.1, Vector(hq)), (0.8, Vector(hq) + Vector((0, 0, 1.0))), (1.0, Vector(hq) + Vector((0, 0, 1.08)))], s)
    lc = _mat("lawn crack dark", "#100A06", rough=0.9); rl_ = random.Random(31); cp = hq - fh * 1.3 + rt * 0.6   # a fresh crack runs across the lawn toward the camp
    for j in range(9):
        cq = cp - fh * 0.22 + rt * rl_.uniform(-0.12, 0.12)
        o = K.capsule(f"lawn crack {j}", (cp.x, cp.y, 0.012), (cq.x, cq.y, 0.012), 0.022, lc, seg=6); s.appear(o, 0.18 + 0.06 * j); cp = cq
    caused(s, home)
    bp = hq - fh * 1.55 - rt * 0.95                       # the post with the old ground line painted on it, fixed
    K.cyl("ground mark post", (bp.x, bp.y, 0.6), 0.03, 1.2, _mat("post grey", "#8A8E92", rough=0.4, metal=0.6), v=12)
    K.cyl("ground mark post band", (bp.x, bp.y, 0.04), 0.034, 0.06, _mat("mark yellow", "#FFD21A", rough=0.4, emit=0.6), v=12)
    sq = hq - fh * 1.75 - rt * 0.55
    K.cyl("no entry sign post", (sq.x, sq.y, 0.45), 0.02, 0.9, _mat("post grey", "#8A8E92", rough=0.4, metal=0.6), v=8)
    sb = K.box("no entry sign board", (sq.x, sq.y, 0.95), (0.62, 0.02, 0.26), _mat("sign white", "#F4F1E8", rough=0.5), bev=0.006); sb.rotation_euler = (0, 0, yc)
    fr = Vector((sq.x, sq.y, 0.9)) - fh * 0.014
    K.text("no entry sign words", "NO ENTRY", (fr.x, fr.y, fr.z), 0.13, (math.pi / 2, 0, yc), _mat("sign red", "#C81E1A", rough=0.5))
    wq = s.at(0.8, 3.8)                                  # the question, on a picket the camp put up
    K.cyl("question picket", (wq.x, wq.y, 0.5), 0.02, 1.0, _mat("picket wood", "#8A6A45", rough=0.7), v=8)
    wb = K.box("question board", (wq.x, wq.y, 1.02), (0.6, 0.02, 0.28), _mat("sign white", "#F4F1E8", rough=0.5), bev=0.006); wb.rotation_euler = (0, 0, yc)
    wf = Vector((wq.x, wq.y, 1.0)) - fh * 0.014
    K.text("question board words", "WOULD YOU STAY?", (wf.x, wf.y, wf.z), 0.085, (math.pi / 2, 0, yc), _mat("board ink", "#141414", rough=0.5))
    FX.glow_light(tuple(hq - fh * 1.6 + Vector((0, 0, 1.8))), power=160.0, col=(1.0, 0.72, 0.45), name="home front light")
    tussocks(1600, (-4, 4, -2, 4), gz, avoid=lambda x, y: math.hypot(x, y) < 0.45, seed=5, tint="#3E5A2E", size=(0.06, 0.14), name="park near tufts")
    # THE tent: the family's tent sags half down in front of him, and he hauls it up by its guy rope
    tq = s.at(0.38, 3.2)
    T = tent("family tent", tq, yc + RAD(15), "#2A5CA8", r=0.6, h=0.65)
    pp = person("tent family mother", "#7A3A5A", h=0.95); pp.location = tuple(tq + rt * 0.9 + fh * 0.2); pp.rotation_euler = (0, 0, yc - RAD(100))
    pk = person("tent family child", "#E0A030", h=0.62); pk.location = tuple(tq + rt * 1.2 - fh * 0.1); pk.rotation_euler = (0, 0, yc - RAD(70))
    # HE carries the family's suitcase out, away from the house the ground is lifting, toward their tent
    s.act([(0.0, "step", (0.03, -0.15), 1.0), (0.02, "look", hq + Vector((0, 0, 1.2)), 1.0), (0.05, "face", "worried"), (0.42, "step", (0.02, -0.13), 1.0),
           (0.66, "look", "lens", 1.4), (0.7, "face", "sad")])
    CW = (0.1, 0.8, -0.7)
    case = _E("family suitcase")
    LK.box("family suitcase body", (0, 0, -0.16), (0.17, 0.07, 0.24), _mat("suitcase navy", "#24345A", rough=0.45), bev=0.02, parent=case)
    LK.box("family suitcase handle", (0, 0, -0.035), (0.1, 0.02, 0.025), _mat("handle black", "#1A1A1A", rough=0.5), bev=0.006, parent=case)
    LK.box("family suitcase strap", (0, 0, -0.16), (0.175, 0.075, 0.02), _mat("strap tan", "#B8905A", rough=0.6), bev=0.004, parent=case)
    ck = [(i / s.NF, s.hand_point("R", CW, i / s.NF)) for i in range(0, s.NF + 1)]
    s.handle(case, ck, side="R", both=False, back=None, under=0.0, lead=0.5)
    caused(s, case)
    nm = ["their home", "ground mark", "no entry", "question", "lawn crack", "grass", "ground", "park lawn", "park near tufts", "camp cool box", "camp sleeping mat", "camp water bottle", "family lantern", "camp tent", "camp person", "camp lantern", "street_lamp", "dark apartment", "crater rim", "family tent", "tent family", "family suitcase", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("behind the camp the family's own cracked, taped-off house with a NO ENTRY sign keeps rising on its patch of ground, lifting up out of the park lawn past a fixed post with the old ground line painted on it",
              _meshes(home), 0.12, 0.9, moves=[home])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
