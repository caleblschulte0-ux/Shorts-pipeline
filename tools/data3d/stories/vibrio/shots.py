"""why a flesh-eating bacteria is creeping up the coast (Vibrio vulnificus: Louisiana documented 26 cases and five
deaths in 2025 against a usual seven; the CDC: it lives in warm coastal and brackish water, gets in through cuts, and
kills about one in five people it infects, and its range has moved north about 48 km a year; August 2025: a swimmer
with an open wound caught it at Old Silver Beach on Cape Cod): a daily-pipeline GROUNDED explainer staged with
store/director.py. The microbe is drawn the channel's way, scaled up: a glowing yellow-green comma with a whip of a
tail, the shape Vibrio has under a microscope. Five built places, one locked lens each, five different events: at a
Louisiana bayou dock at sunset he scoops a dip net out of the brown water and it comes up heaving with them; on a
shrimp boat's deck he hauls a dripping crab trap over the rail and the drips run into the cut on a fisherman's shin,
and the flesh round it darkens; on a grey winter beach he switches on a heater under a tank of icy seawater and as
the ice melts they double and double; on a foggy Cape Cod shore a glowing tide creeps up the sand to the swimmer's
towel and he snatches it off the chair; on a bright summer beach he raises the red warning flag over the surf."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _key(o, path, keys, s):
    for t, v in keys:
        setattr(o, path, v); o.keyframe_insert(path, frame=D._F(s.T(t)))


def _label(name, body, loc, size, yaw, parent=None):
    """dark ink on a light band, standing up, facing the lens (yaw degrees about Z)"""
    root = _E(name)
    w = size * 0.62 * len(body) + size * 0.6
    K.box(name + " band", (0, 0.004, 0), (w, 0.01, size * 1.5), _mat("label band", "#EEEBE3", rough=0.6), bev=0.004, parent=root)
    K.text(name + " ink", body, (0, -0.004, -size * 0.36), size, (RAD(90), 0, 0), _mat("label ink", "#14161A", rough=0.6), extrude=0.002, parent=root)
    if parent: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw))
    return root


def _sign(name, body, base, size, yaw, post_h=0.5):
    """a sign on a wooden post standing on the ground at base: the board faces the lens"""
    wood = _mat("post wood", "#6B5236", rough=0.85)
    K.cyl(name + " post", (base.x, base.y, post_h / 2), 0.018, post_h, wood, v=10)
    return _label(name, body, (base.x, base.y - 0.022, post_h - size * 0.4), size, yaw)


# ------------------------------------------------------------------------------------------------------- the microbe
def bug_mat():
    """Vibrio's body: a glassy yellow-green that glows from inside, mottled so it is never one flat colour"""
    m = bpy.data.materials.get("vibrio body")
    if m: return m
    m = _mat("vibrio body", "#7DC21E", rough=0.35, emit=2.2); nt = m.node_tree; bs = nt.nodes.get("Principled BSDF")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 60.0; nz.inputs["Detail"].default_value = 4.0
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].color = (0.08, 0.32, 0.01, 1.0); rmp.color_ramp.elements[1].color = (0.42, 0.85, 0.05, 1.0)
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.5; bump.inputs["Distance"].default_value = 0.002
    nt.links.new(nz.outputs["Fac"], rmp.inputs["Fac"]); nt.links.new(rmp.outputs["Color"], bs.inputs["Base Color"])
    if "Emission Color" in bs.inputs: nt.links.new(rmp.outputs["Color"], bs.inputs["Emission Color"])
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def tail_mat(): return bpy.data.materials.get("vibrio tail") or _mat("vibrio tail", "#7C9A2E", rough=0.5, emit=0.6)


def vibrio(name, loc, sz=0.04, yaw=0.0, parent=None):
    """one Vibrio, scaled up: a curved comma of a body (two capsules meeting at a bend) and a whip of a tail; its origin
    at the middle of the body. sz: the body's half length"""
    root = _E(name); bm = bug_mat()
    K.capsule(name + " body a", (-sz, 0, -0.12 * sz), (0, 0, 0.12 * sz), 0.3 * sz, bm, parent=root, seg=14, ra=0.26 * sz, rb=0.32 * sz)
    K.capsule(name + " body b", (0, 0, 0.12 * sz), (sz, 0, -0.06 * sz), 0.3 * sz, bm, parent=root, seg=14, ra=0.32 * sz, rb=0.24 * sz)
    K.capsule(name + " tail", (sz * 1.05, 0, -0.07 * sz), (sz * 2.1, 0, -0.38 * sz), 0.05 * sz, tail_mat(), parent=root, seg=8)
    # its maw at the head end: a dark red mouth ringed with white fangs, so it reads as a thing that eats, never a pill
    maw = bpy.data.materials.get("vibrio maw") or _mat("vibrio maw", "#4A060C", rough=0.4)
    fang = bpy.data.materials.get("vibrio fang") or _mat("vibrio fang", "#F4F0E2", rough=0.3)
    K.sph(name + " maw", (-sz * 1.12, 0, -0.1 * sz), 0.2 * sz, maw, scale=(0.5, 1.0, 1.0), parent=root, seg=12, ring=8)
    for j in range(6):
        a = 2 * math.pi * j / 6 + 0.3; cy, cz = math.cos(a) * 0.22 * sz, math.sin(a) * 0.22 * sz - 0.1 * sz
        K.capsule(name + " fang", (-sz * 1.1, cy, cz), (-sz * 1.42, cy * 0.55, cz * 0.55 - 0.045 * sz), 0.06 * sz, fang, parent=root, seg=6, ra=0.07 * sz, rb=0.012 * sz)
    if parent: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, yaw)
    return root


def wriggle(o, s, seed=0, amp=18.0, t0=0.0, t1=1.0, step=0.04):
    """it swims: its heading swings side to side and it rolls a little, every frame band, never a sine lock-step"""
    rnd = random.Random(seed); base = tuple(o.rotation_euler); ph = rnd.uniform(0, 6.28); fr = rnd.uniform(2.2, 3.4)
    t = t0
    while t <= t1 + 1e-6:
        w = math.sin(ph + t * s.DUR * fr * 2 * math.pi)
        o.rotation_euler = (base[0] + RAD(6) * w, base[1], base[2] + RAD(amp) * w); o.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
        t += step


def swarm(name, centre, n, spread, s, sz=0.035, seed=1, z_jit=0.02, drift=0.04):
    """n of them drifting about centre within spread (x, y), each wriggling on its own"""
    rnd = random.Random(seed); out = []
    for k in range(n):
        p = Vector(centre) + Vector((rnd.uniform(-1, 1) * spread[0], rnd.uniform(-1, 1) * spread[1], rnd.uniform(-1, 1) * z_jit))
        b = vibrio(f"{name} {k}", tuple(p), sz * rnd.uniform(0.8, 1.2), rnd.uniform(0, 6.28))
        q = p + Vector((rnd.uniform(-1, 1) * drift, rnd.uniform(-1, 1) * drift, 0))
        _key(b, "location", [(0.0, tuple(p)), (1.0, tuple(q))], s)
        wriggle(b, s, seed=seed * 101 + k)
        out.append(b)
    return out


def splash(s, p, t, n=14, seed=0, col="#8C7A52"):
    s.debris(Vector(p), n, s.T(t), _mat("splash water " + col, col, rough=0.1), speed=1.4, size=(0.008, 0.02), seed=seed, up=1.4, spread=0.6,
             ground_z=Vector(p).z - 0.05, life=0.6)


def sitter(name, shirt, skin="#C99A7A", hair="#9A9A98", shorts="#3B4A5E"):
    """a seated fisherman: hips on a seat, thighs forward, shins down, a bare shin; origin at the hips' base"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.55); hr = _mat(f"hair {hair}", hair, rough=0.7)
    tr = _mat(f"shorts {shorts}", shorts, rough=0.8); shoe = _mat("boot white", "#E8E6DE", rough=0.5)
    for sx in (-1, 1):
        K.capsule(name + " thigh", (sx * 0.06, 0.0, 0.05), (sx * 0.065, -0.22, 0.06), 0.05, tr, parent=root, seg=12)
        K.capsule(name + " shin", (sx * 0.065, -0.23, 0.05), (sx * 0.065, -0.25, -0.28), 0.042, sk, parent=root, seg=12)
        K.box(name + " boot", (sx * 0.065, -0.27, -0.3), (0.08, 0.13, 0.07), shoe, bev=0.025, parent=root)
    K.capsule(name + " torso", (0, 0.04, 0.08), (0, 0.06, 0.42), 0.12, sh, parent=root, seg=16)
    K.cyl(name + " neck", (0, 0.06, 0.5), 0.035, 0.08, sk, parent=root, v=12)
    K.sph(name + " head", (0, 0.05, 0.62), 0.09, sk, scale=(0.9, 1.0, 1.1), parent=root, seg=24, ring=14)
    K.sph(name + " hair", (0, 0.07, 0.67), 0.092, hr, scale=(0.94, 1.02, 0.8), parent=root, seg=24, ring=14)
    K.sph(name + " nose", (0, -0.035, 0.61), 0.016, sk, parent=root, seg=10, ring=8)
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        K.sph(name + " eye", (sx * 0.03, -0.028, 0.645), 0.011, eye, parent=root, seg=10, ring=8)
        K.box(name + " brow", (sx * 0.03, -0.03, 0.668), (0.03, 0.008, 0.006), hr, bev=0.002, parent=root)
    K.box(name + " mouth", (0, -0.033, 0.585), (0.035, 0.006, 0.006), _mat("mouth dark", "#5A2A24", rough=0.5), bev=0.002, parent=root)
    K.cyl(name + " cap", (0, 0.04, 0.72), 0.095, 0.05, _mat("cap red", "#A8332A", rough=0.7), parent=root, v=20)
    K.box(name + " cap bill", (0, -0.06, 0.705), (0.12, 0.1, 0.012), _mat("cap red", "#A8332A", rough=0.7), bev=0.004, parent=root)
    for sx in (-1, 1):
        K.capsule(name + " upper arm", (sx * 0.13, 0.06, 0.4), (sx * 0.13, 0.02, 0.18), 0.035, sh, parent=root, seg=10)
        K.capsule(name + " forearm", (sx * 0.13, 0.02, 0.18), (sx * 0.08, -0.16, 0.12), 0.03, sk, parent=root, seg=10)
    return root


# ======================================================================================================= shot 1
COAST = ((-97.2, 25.9), (-97.4, 27.8), (-94.8, 29.3), (-93.5, 29.7), (-91.5, 29.4), (-90.0, 29.1), (-89.2, 29.3), (-89.6, 30.2),
         (-88.0, 30.4), (-85.6, 30.1), (-84.3, 30.0), (-83.0, 29.1), (-82.6, 27.8), (-82.0, 26.5), (-81.2, 25.2), (-80.2, 25.8),
         (-80.0, 26.9), (-80.6, 28.4), (-81.4, 30.4), (-81.0, 32.0), (-79.9, 32.8), (-77.9, 33.9), (-75.5, 35.2), (-76.0, 36.9),
         (-75.1, 38.3), (-74.0, 39.6), (-74.0, 40.5), (-72.0, 41.0), (-71.4, 41.5), (-70.0, 41.7), (-70.0, 42.05), (-70.9, 42.4),
         (-70.2, 43.6), (-68.5, 44.3), (-67.0, 44.8))   # the Gulf and East coasts, Texas to Maine (lon, lat)
SPREAD = ((-91.0, 29.5), (-89.4, 30.0), (-87.6, 30.4), (-85.5, 30.1), (-83.3, 29.4), (-82.4, 27.4), (-80.6, 26.4), (-80.5, 28.6),
          (-81.2, 30.9), (-80.0, 32.7), (-78.2, 34.0), (-76.2, 35.6), (-76.0, 37.3), (-74.9, 39.0), (-74.0, 40.3), (-72.6, 41.0),
          (-71.0, 41.6), (-70.2, 41.8))      # Louisiana to Cape Cod, the way it has crept


def coast_map(name, W=1.2, H=0.92):
    """a big wall map of the Gulf and East coasts on a board: sea blue, land a flat tan polygon; origin at the board's
    centre, its face toward -Y. Returns (root, to_board(lon, lat) -> local point on the face)"""
    import bmesh
    root = _E(name)
    K.box(name + " board", (0, 0.03, 0), (W + 0.1, 0.04, H + 0.1), _mat("map frame", "#5A4632", rough=0.8), bev=0.01, parent=root)
    K.box(name + " blue", (0, 0.008, 0), (W, 0.006, H), _mat("map blue", "#2E5F8A", rough=0.7), bev=0.0, parent=root)
    f = lambda lon, lat: Vector(((lon + 82.5) / 31.0 * W, 0.0, (lat - 35.5) / 23.5 * H))
    pts = [f(lo, la) for lo, la in COAST] + [f(-67.0, 47.0), f(-98.0, 47.0), f(-98.0, 25.9)]
    me = bpy.data.meshes.new(name + " land"); bm = bmesh.new()
    vs = [bm.verts.new((p.x, -0.0, p.z)) for p in pts]
    es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=es)
    bm.to_mesh(me); bm.free()
    land = bpy.data.objects.new(name + " land", me); bpy.context.collection.objects.link(land); land.parent = root
    lm = _mat("map land", "#C9B78A", rough=0.85); nt = lm.node_tree; bs = nt.nodes.get("Principled BSDF")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 14.0; nz.inputs["Detail"].default_value = 6.0
    rmp = nt.nodes.new("ShaderNodeValToRGB")                       # printed relief: greens and tans, never one flat slab
    rmp.color_ramp.elements[0].color = (0.33, 0.42, 0.2, 1.0); rmp.color_ramp.elements[1].color = (0.72, 0.62, 0.38, 1.0)
    nt.links.new(nz.outputs["Fac"], rmp.inputs["Fac"]); nt.links.new(rmp.outputs["Color"], bs.inputs["Base Color"])
    land.data.materials.append(lm)
    ink = _mat("map border ink", "#6A5A40", rough=0.8)
    for lon in (-94.0, -90.0, -85.0, -80.0):                 # faint state lines across the land
        K.box(name + " border", (f(lon, 41.0).x, -0.003, f(lon, 41.0).z), (0.004, 0.002, 0.4), ink, bev=0.0, parent=root)
    return root, f


def shot1():
    """a Louisiana bayou dock at sunset: a big map of the Gulf and East coasts stands on posts in the water beside him,
    five white gravestones on it at Louisiana; a glowing green stain of the bacteria crawls from Louisiana up the coast to
    Cape Cod, and he backs away from it and throws up his hands; below, the brown water round the posts glows with them"""
    s = D.Shot(globals(), "sunset_bayou_crab_dock")
    s.sky("sunset", sun_az=-120)
    s.ground("mud", area=(-14, -0.75, -6, 40))
    FX.water(area=(-14, 14, -6, 60), z=-0.07, col="#3B3520", wave=0.2, name="bayou water")
    s.hero(u=0.2, height=0.36, face_v=0.5, yaw=30)
    wood = _mat("dock plank", "#7A6448", rough=0.85); dark = _mat("dock piling", "#4A3B2A", rough=0.9)
    for k in range(16):                                            # the dock: planks across, running away from the lens
        K.box("dock plank", (-0.25, -1.6 + 0.2 * k, -0.02), (1.0, 0.18, 0.04), wood, bev=0.006)
    for y in (-1.5, -0.3, 0.9, 1.9):
        for x in (-0.74, 0.24): K.cyl("dock piling", (x, y, -0.05), 0.045, 0.5, dark, v=12)
    K.box("dock rail", (-0.74, 0.2, 0.32), (0.04, 3.4, 0.04), wood, bev=0.006)
    for y in (-1.2, 0.0, 1.2): K.cyl("dock rail post", (-0.74, y, 0.15), 0.02, 0.34, wood, v=8)
    cyp = _mat("cypress bark", "#5B4A3A", rough=0.9); moss = _mat("spanish moss", "#7F8A6A", rough=0.95)
    for k, (u, dep) in enumerate(((0.62, 6.0), (0.85, 7.5), (0.45, 9.0), (0.95, 5.2), (0.2, 10.0), (0.38, 8.0), (0.55, 9.5))):
        p = s.at(u, dep, 0.0)
        K.cyl("cypress trunk", (p.x, p.y, 1.0), 0.09 + 0.02 * (k % 2), 2.2, cyp, v=12)
        K.sph("cypress crown", (p.x, p.y, 2.2), 0.6, _mat("cypress leaves", "#4D5E33", rough=0.9), scale=(1.0, 1.0, 0.55), seg=16, ring=10)
        for j in range(3): K.cyl("moss strand", (p.x + 0.12 * (j - 1), p.y - 0.05, 1.7), 0.03, 0.45, moss, v=6)
    for k in range(12):                                                  # the far tree line along the bayou
        p = s.at(0.05 + 0.09 * k, 15.0 + 1.5 * (k % 3), 0.0)
        K.sph("far treeline", (p.x, p.y, 0.9), 1.1, _mat("far trees", "#3E4A2E", rough=0.95), scale=(1.0, 0.8, 0.9), seg=16, ring=10)
    s.kit("house", u=0.1, depth=8.5, yaw=10, h=1.0, wall="#8E9A8C", roof="#6E4A36", seed=4, storeys=1)
    for u, dep, zc in ((1.02, 2.8, 2.0), (0.45, 4.2, 2.3), (0.75, 4.6, 2.5)):   # near cypress over the map, moss hanging
        p = s.at(u, dep, 0.0)
        K.cyl("cypress trunk", (p.x, p.y, zc / 2), 0.13, zc, cyp, v=14)
        K.sph("cypress crown", (p.x, p.y, zc), 0.85, _mat("cypress leaves", "#4D5E33", rough=0.9), scale=(1.0, 1.0, 0.5), seg=18, ring=10)
        for j in range(4): K.cyl("moss strand", (p.x - 0.36 + 0.24 * j, p.y - 0.1, zc - 0.5), 0.035, 0.55, moss, v=6)
    # the map, on two posts in the water at the dock's edge, square to the lens
    mc = s.at(0.66, 2.5, 0.0); W, H = 1.2, 0.92; mz = 0.2 + H / 2 + 0.05
    v = Vector((s.C.x - mc.x, s.C.y - mc.y, 0)); yaw = math.atan2(v.x, -v.y)
    mp, f = coast_map("coast map", W, H)
    stone = _mat("grave stone", "#F2F0EA", rough=0.6); ink = _mat("label ink", "#14161A", rough=0.6)
    la = f(-91.6, 30.6)                                             # five gravestones standing out of the map at Louisiana
    for k in range(5):
        gx = la.x - 0.2 + 0.1 * k; gz = la.z - 0.06 + 0.02 * (k % 2)
        gx = la.x - 0.3 + 0.15 * k
        K.box("map gravestone", (gx, -0.035, gz), (0.11, 0.04, 0.14), stone, bev=0.016, parent=mp)
        K.cyl("map gravestone top", (gx, -0.035, gz + 0.07), 0.055, 0.04, stone, rot=(RAD(90), 0, 0), v=16, parent=mp)
        K.box("map gravestone cross", (gx, -0.057, gz + 0.015), (0.016, 0.004, 0.07), ink, bev=0.0, parent=mp)
        K.box("map gravestone cross", (gx, -0.057, gz + 0.03), (0.05, 0.004, 0.014), ink, bev=0.0, parent=mp)
    _label("map louisiana", "LOUISIANA", (la.x - 0.0, -0.04, la.z - 0.17), 0.06, 0, parent=mp)
    cc = f(-70.1, 41.9)
    _label("map cape cod", "CAPE COD", (cc.x - 0.16, -0.04, cc.z - 0.11), 0.05, 0, parent=mp)
    stain = []; sm = _mat("stain green", "#3CE01E", rough=0.4, emit=3.0)
    for k, (lo, la_) in enumerate(SPREAD):                          # the stain creeps up the coast, one blot after another
        q = f(lo, la_); t0 = 0.08 + 0.75 * k / (len(SPREAD) - 1)
        b = K.sph("map stain", (q.x, -0.012, q.z), 0.06 if k < 3 else 0.05, sm, scale=(1.0, 0.25, 1.0), parent=mp, seg=16, ring=8)
        b["t0"] = t0; stain.append(b)
    mp.location = (mc.x, mc.y, mz); mp.rotation_euler = (0, 0, yaw)
    for sx in (-1, 1):
        pp = Vector((mc.x, mc.y, 0)) + Vector((math.cos(yaw), math.sin(yaw), 0)) * (sx * W * 0.4) + Vector((-math.sin(yaw), math.cos(yaw), 0)) * 0.07
        K.cyl("map post", (pp.x, pp.y, (mz - 0.07) / 2), 0.03, mz + 0.07, dark, v=12)
    for b in stain:
        t0 = b["t0"]; _key(b, "scale", [(0.0, (0.001,) * 3), (t0, (0.001,) * 3), (t0 + 0.06, (1.25, 0.25, 1.25)), (t0 + 0.1, (1.0, 0.25, 1.0)), (1.0, (1.0, 0.25, 1.0))], s)
    s.glow(Vector((mc.x, mc.y, mz)) + Vector((-math.sin(yaw), math.cos(yaw), 0)) * -0.4, power=6.0, col=(0.6, 1.0, 0.2), keys=[(0.0, 0.1), (0.9, 1.0), (1.0, 1.0)], r=0.3, name="map glow")
    # the water at the foot of the map glows with them
    wc = Vector((mc.x - 0.1, mc.y - 0.5, -0.05))
    bugs = swarm("vibrio swarm", wc, 9, (0.35, 0.2), s, sz=0.1, seed=3, z_jit=0.01, drift=0.03)
    s.glow(wc + Vector((0, 0, 0.1)), power=30.0, col=(0.6, 1.0, 0.2), keys=[(0.0, 0.6), (0.25, 1.0), (1.0, 1.0)], r=0.4, name="swarm glow")
    s.act([(0.02, "look", stain[0]), (0.05, "face", "worried"), (0.3, "look", stain[8]), (0.5, "turn", 2, 0.8), (0.52, "face", "alarmed"),
           (0.7, "whoa"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.touch = ("map:map", "coast map:coast map", "coast map border:coast map", "map post:bayou water", "map post:coast map", "coast map:map post", "vibrio swarm:bayou water", "vibrio swarm:vibrio swarm",
               "vibrio swarm:map post", "map post:vibrio swarm", "dock:dock", "dock plank:bayou water", "dock piling:bayou water", "moss strand:cypress", "cypress:cypress",
               "far treeline:", "moss strand:bayou water", "cypress:bayou water")
    s.happens("at a Louisiana bayou dock at sunset a big map of the Gulf and East coasts stands in the water beside him with five white gravestones at Louisiana; a glowing green stain of the bacteria creeps from Louisiana up the coast to Cape Cod, and he backs away from it with his hands up while the water below glows with them", stain + [x for b in bugs for x in _meshes(b)], 0.08, 0.9, moves=stain)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a shrimp boat's deck at noon on the open Gulf: a fisherman sits on an upturned crate beside him, a red cut on his
    bare shin; he lifts the bait bucket of bay water off the rail and it slops over, glowing drips fall onto the shin,
    the bacteria crawl into the cut, and the flesh round it darkens and spreads"""
    s = D.Shot(globals(), "shrimp_boat_deck_noon")
    s.sky("noon", sun_az=-60)
    FX.water(area=(-30, 30, -10, 80), z=-0.55, col="#1F4A58", wave=0.55, name="gulf water")
    s.hero(u=0.24, height=0.4, face_v=0.56, cam_h=0.62, yaw=55)
    deck = _mat("deck boards", "#B9A27E", rough=0.8); hull = _mat("hull white", "#E9E7E0", rough=0.5); trim = _mat("hull trim", "#2F5E7A", rough=0.5)
    steel = _mat("rail steel", "#9EA6AC", rough=0.3, metal=1.0)
    for k in range(14): K.box("deck board", (0.3, -2.2 + 0.32 * k, -0.02), (3.0, 0.3, 0.04), deck, bev=0.004)
    K.box("hull side", (1.82, 0.0, -0.3), (0.06, 4.6, 0.62), hull, bev=0.01)
    K.box("hull side", (-1.22, 0.0, -0.3), (0.06, 4.6, 0.62), hull, bev=0.01)
    K.box("hull stripe", (1.86, 0.0, -0.08), (0.02, 4.6, 0.05), trim, bev=0.004)
    K.box("wheelhouse", (0.9, 2.4, 0.55), (1.2, 0.9, 1.1), hull, bev=0.03)
    K.box("wheelhouse roof", (0.9, 2.4, 1.13), (1.3, 1.0, 0.06), trim, bev=0.01)
    for wx in (0.6, 1.2): K.box("wheelhouse window", (wx, 1.94, 0.78), (0.3, 0.01, 0.22), _mat("window glass", "#2A3A44", rough=0.05, metal=0.3), bev=0.004)
    K.cyl("mast", (0.9, 2.0, 1.4), 0.03, 2.8, steel, v=10)
    K.cyl("outrigger", (1.8, 2.0, 1.9), 0.02, 2.4, steel, rot=(0, RAD(60), 0), v=8)
    K.sph("heaped net", (-0.6, 1.4, 0.05), 0.4, _mat("shrimp net", "#3E5A3A", rough=0.95), scale=(1.2, 0.8, 0.35), seg=18, ring=10)
    # the bailer: a long-handled scoop he dips over the side and swings up; it slops onto the fisherman's shin
    s.act([(0.7, "turn", 28, 1.0)])                      # he turns back toward us with it (locomotion before the hand)
    hpL = s.hand_point("L", (0.5, 0.65, -0.3), 0.0)
    out = (Vector((s.rt.x, s.rt.y, 0)).normalized() * 0.9 + Vector((s.fw.x, s.fw.y, 0)).normalized() * 0.44).normalized(); L = 0.5
    bk = _E("bailer")
    K.cyl("bailer handle", (L * 0.5, 0, 0), 0.011, L, _mat("bailer handle", "#B8A27A", rough=0.6), rot=(0, RAD(90), 0), v=10, parent=bk)
    K.cyl("bailer scoop", (L + 0.07, 0, -0.03), 0.1, 0.13, _mat("bucket galvanised", "#7E868C", rough=0.35, metal=0.8), v=20, parent=bk)
    K.cyl("bailer catch", (L + 0.07, 0, 0.03), 0.094, 0.004, bug_mat(), v=20, parent=bk)
    yaw_o = math.atan2(out.y, out.x)
    bk.location = tuple(hpL); bk.rotation_euler = (0, RAD(-6), yaw_o)
    up_ = s.hand_point("L", (0.6, 0.65, -0.12), 0.35); up2 = s.hand_point("L", (0.6, 0.65, -0.12), 0.95)
    _key(bk, "rotation_euler", [(0.0, (0, RAD(-6), yaw_o)), (0.35, (0, RAD(-6), yaw_o)), (0.42, (RAD(-70), RAD(-6), yaw_o)), (0.62, (RAD(-70), RAD(-6), yaw_o)), (0.7, (0, RAD(-6), yaw_o)), (1.0, (0, RAD(-6), yaw_o))], s)
    s.handle(bk, [(0.0, up_), (0.68, up_), (0.92, up2)], side="L", back=None, both=False, lead=0.6, under=0.0)
    s.sc.frame_set(D._F(s.T(0.42))); bpy.context.view_layer.update(); lip = bk.matrix_world @ Vector((L + 0.07, 0, 0.0))
    # the fisherman on an upturned crate, facing us, his bare shin right under the scoop, a red cut on it
    fm = sitter("fisherman", "#D7C9A2")
    shin_local = Vector((-0.065, -0.24, -0.08))
    fw0 = Vector((-s.fw.x, -s.fw.y, 0)).normalized(); yaw = math.atan2(fw0.x, -fw0.y) + RAD(15)
    rz = Vector((math.cos(yaw) * shin_local.x - math.sin(yaw) * shin_local.y, math.sin(yaw) * shin_local.x + math.cos(yaw) * shin_local.y, shin_local.z))
    want = Vector((lip.x, lip.y, 0.17))
    hips = want - rz; hips.z = 0.29
    fm.location = tuple(hips); fm.rotation_euler = (0, 0, yaw); bpy.context.view_layer.update()
    K.box("upturned crate", (hips.x, hips.y, 0.14), (0.3, 0.3, 0.28), _mat("crate blue", "#3A6EA8", rough=0.6), bev=0.02)
    _label("vibrio notice", "VIBRIO", tuple(Vector((hips.x, hips.y, 0.13)) + Vector((math.sin(yaw), -math.cos(yaw), 0)) * 0.158), 0.05, math.degrees(yaw))   # stencilled on the crate
    K.box("hull rail", (hips.x + 0.5, hips.y + 0.4, 0.3), (0.05, 2.0, 0.05), _mat("rail steel", "#9EA6AC", rough=0.3, metal=1.0), bev=0.006)
    shin = min([o for o in fm.children if o.name.startswith("fisherman shin")], key=lambda o: (o.matrix_world.translation - want).length)
    sc_ = shin.matrix_world.translation
    cut_at = Vector((sc_.x, sc_.y, 0.17)) + fw0 * 0.044
    bm = bug_mat()
    K.sph("cut on shin", tuple(cut_at + Vector((0, -0.004, 0.0))), 0.035, _mat("cut red", "#B3121E", rough=0.35), scale=(0.45, 0.35, 1.5), seg=14, ring=10)
    for j, t in enumerate((0.42, 0.44, 0.46, 0.48, 0.5, 0.52, 0.54, 0.56, 0.58)):   # it pours: a glowing stream onto the shin
        d_ = K.sph("glowing drip", tuple(lip), 0.024, bm, seg=10, ring=6)
        hit = cut_at + Vector((0.008 * (j - 4), -0.012, 0.02))
        _key(d_, "scale", [(0.0, (0.001,) * 3), (t - 0.005, (0.001,) * 3), (t, (1, 1, 1)), (t + 0.05, (1, 1, 1)), (t + 0.07, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
        s.move(d_, [(t, tuple(lip), None), (t + 0.05, tuple(hit), None)], ease=False, by="machine")
    crawl = []
    for k in range(5):
        b = vibrio(f"vibrio on shin {k}", tuple(cut_at + Vector((0.03 * (k - 2), -0.012, 0.05 - 0.01 * (k % 2)))), 0.028, RAD(90 + 15 * k))
        _key(b, "scale", [(0.0, (0.001,) * 3), (0.46 + 0.03 * k, (0.001,) * 3), (0.5 + 0.03 * k, (1, 1, 1)), (0.74 + 0.02 * k, (1, 1, 1)), (0.8 + 0.02 * k, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
        s.move(b, [(0.5 + 0.03 * k, tuple(b.location), None), (0.76 + 0.02 * k, tuple(cut_at + Vector((0, -0.008, 0))), None)], by="self")
        wriggle(b, s, seed=60 + k, amp=30, t0=0.46); crawl.append(b)
    rot = _mat("dead flesh", "#3A1E2C", rough=0.6)
    stains = []
    for k in range(14):                                         # the wound eats outward: an inner ring by 0.68, an outer ring by the end
        ring_ = k // 7; a = 2 * math.pi * (k % 7) / 7 + 0.4 * ring_; rr = (0.03, 0.06)[ring_]
        p = cut_at + Vector((rr * 0.8 * math.cos(a), -0.002 - 0.004 * ring_, rr * 1.3 * math.sin(a)))
        st = K.sph("dark flesh", tuple(p), 0.042, rot, scale=(1.0, 0.3, 1.25), seg=12, ring=8)
        ta, tb = ((0.55, 0.66), (0.7, 0.92))[ring_]
        _key(st, "scale", [(0.0, (0.001,) * 3), (ta + 0.012 * (k % 7), (0.001,) * 3), (tb + 0.008 * (k % 7), (1.0, 0.3, 1.25)), (1.0, (1.0, 0.3, 1.25))], s)
        stains.append(st)
    mouth = next(o for o in fm.children if o.name.startswith("fisherman mouth"))
    _key(mouth, "scale", [(0.0, (1, 1, 1)), (0.56, (1, 1, 1)), (0.6, (0.8, 1.0, 4.0)), (1.0, (0.8, 1.0, 4.0))], s)   # he cries out
    s.glow(cut_at + Vector((0, -0.1, 0.04)), power=3.0, col=(0.6, 1.0, 0.2), keys=[(0.0, 0.0), (0.42, 0.0), (0.5, 1.0), (1.0, 0.6)], r=0.06, name="cut glow")
    s.sc.frame_set(1)
    s.touch = ("glowing drip:fisherman", "vibrio on shin:fisherman", "vibrio on shin:cut on shin", "vibrio on shin:vibrio on shin", "vibrio on shin:dark flesh",
               "dark flesh:fisherman", "dark flesh:cut on shin", "dark flesh:dark flesh", "cut on shin:fisherman", "fisherman:upturned crate", "fisherman:fisherman",
               "bailer:bailer", "glowing drip:bailer", "glowing drip:cut on shin", "vibrio notice:upturned crate", "deck board:", "hull:", "wheelhouse:", "mast:", "outrigger:", "heaped net:")
    s.act([(0.02, "look", bk), (0.05, "face", "determined"), (0.4, "look", cut_at), (0.44, "face", "surprised"), (0.62, "face", "alarmed"), (0.84, "look", "lens"), (0.86, "face", "worried")])
    s.happens("on a shrimp boat's deck at noon he swings a long-handled bailer of bay water up over the deck and it slops; glowing drips fall onto the bare shin of the fisherman sitting beside him, glowing comma-shaped bacteria crawl into the red cut on it, and the flesh round the cut turns dark and spreads", _meshes(bk) + [x for b in crawl for x in _meshes(b)] + stains, 0.3, 0.95, moves=_meshes(bk))
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a grey winter beach, snow on the dune: on a picnic table beside him a glass tank of icy seawater, chunks of ice
    floating in it and one lone bacterium; he presses the heater's button, its coil glows red under the tank, the ice
    melts away and the bacteria double and double until the tank glows"""
    s = D.Shot(globals(), "winter_beach_tank_table")
    s.sky("overcast", sun_az=140)
    s.ground("sand", area=(-14, 14, -6, 4.5))
    FX.water(area=(-30, 30, 4.5, 80), z=-0.06, col="#3A4A52", wave=0.45, name="winter sea")
    s.hero(u=0.2, height=0.34, face_v=0.56, cam_h=0.7, yaw=40)
    s.kit("house", u=0.62, depth=6.5, yaw=15, h=0.9, wall="#9AA3A8", roof="#5A5E62", seed=21, storeys=1, weather=0.4)   # a shuttered beach shack
    s.kit("house", u=0.08, depth=8.5, yaw=-10, h=1.1, wall="#B8B2A4", roof="#4E4A46", seed=23, storeys=2, weather=0.4)
    for k in range(5):                                                   # the snowy dune ridge behind
        p = s.at(0.0 + 0.25 * k, 8.0 + (k % 2)); K.sph("dune ridge", (p.x, p.y, -0.2), 1.6, _mat("snowy dune", "#D9DCD8", rough=0.8), scale=(1.4, 1.0, 0.45), seg=20, ring=10)
    snow = _mat("snow drift", "#EEF1F4", rough=0.7)
    for k, (u, dep, r) in enumerate(((0.08, 3.6, 0.45), (0.3, 4.6, 0.6), (0.9, 4.2, 0.5), (0.7, 6.0, 0.7))):
        p = s.at(u, dep); K.sph("snow drift", (p.x, p.y, -0.05), r, snow, scale=(1.4, 1.0, 0.25), seg=20, ring=10)
    for k in range(6):
        p = s.at(0.05 + 0.18 * k, 3.9); K.cyl("snow fence slat", (p.x, p.y, 0.25), 0.012, 0.5, _mat("fence wood", "#8E6E4E", rough=0.85), v=6)
    hp = s.hand_point("R", "out", 0.2)
    top = hp.z - 0.03
    tbl = Vector((hp.x + 0.2, hp.y + 0.18, 0))
    wood = _mat("table wood", "#9C7B56", rough=0.8)
    tbl = Vector((hp.x + 0.45, hp.y + 0.18, 0))
    K.box("picnic table top", (tbl.x, tbl.y + 0.05, top - 0.02), (1.1, 0.42, 0.04), wood, bev=0.006)
    for dx in (-0.48, 0.48):
        for dy in (-0.15, 0.25): K.box("picnic table leg", (tbl.x + dx, tbl.y + dy, (top - 0.04) / 2), (0.035, 0.035, top - 0.04), wood, bev=0.004)
    # the heater: a black hot plate on the table at his hand, its button at the near edge; the tank sits on it
    btn_at = Vector((hp.x + 0.01, hp.y + 0.02, top))
    K.box("heater base", (btn_at.x + 0.6, btn_at.y + 0.1, top + 0.015), (0.34, 0.3, 0.03), _mat("heater black", "#1C1D20", rough=0.4), bev=0.006)
    K.box("button pad", (btn_at.x, btn_at.y, top + 0.012), (0.07, 0.07, 0.024), _mat("heater black", "#1C1D20", rough=0.4), bev=0.006)
    btn = K.cyl("heater button", (btn_at.x, btn_at.y, top + 0.034), 0.022, 0.02, _mat("heater button red", "#C8322A", rough=0.35), v=20)
    coil = _mat("heater coil", "#3A1A14", rough=0.4, emit=0.0)
    cn = coil.node_tree.nodes.get("Principled BSDF")
    if cn and "Emission Color" in cn.inputs: cn.inputs["Emission Color"].default_value = (1.0, 0.25, 0.05, 1.0)
    if cn and "Emission Strength" in cn.inputs:
        for t, v in ((0.0, 0.0), (0.08, 0.0), (0.11, 3.0), (0.37, 3.0), (0.4, 8.0), (1.0, 8.0)):
            cn.inputs["Emission Strength"].default_value = v; cn.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    tc = Vector((btn_at.x + 0.6, btn_at.y + 0.12, top + 0.03))
    K.cyl("heater wire", (btn_at.x + 0.24, btn_at.y + 0.27, top + 0.006), 0.006, 0.42, _mat("heater black", "#1C1D20", rough=0.4), rot=(0, RAD(90), 0), v=8)
    for j in range(3): K.cyl("heater coil ring", (tc.x, tc.y, tc.z + 0.002), 0.03 + 0.03 * j, 0.004, coil, v=24)
    glass = _mat("tank glass", "#DDEBF2", rough=0.05); glass.blend_method = 'BLEND'
    gb = glass.node_tree.nodes.get("Principled BSDF")
    if gb: gb.inputs["Alpha"].default_value = 0.14
    TW, TD, TH = 0.3, 0.22, 0.28
    K.box("tank glass", (tc.x, tc.y, tc.z + TH / 2 + 0.005), (TW, TD, TH), glass, bev=0.004)
    sea = _mat("tank seawater", "#5E8A96", rough=0.1); sea.blend_method = 'BLEND'
    sb = sea.node_tree.nodes.get("Principled BSDF")
    if sb: sb.inputs["Alpha"].default_value = 0.35
    K.box("tank seawater", (tc.x, tc.y, tc.z + 0.105), (TW - 0.02, TD - 0.02, 0.2), sea, bev=0.002)
    _label("tank label", "NOW", (tc.x, tc.y - TD / 2 - 0.008, tc.z + 0.24), 0.05, 0)
    # beside it, the ocean as it was: the same tank, ice that never melts, cold blue water, not one of them
    tc2 = tc - Vector((0.34, 0.0, 0.0))                     # THEN on the left, NOW on the right: time reads left to right
    K.box("cold tank glass", (tc2.x, tc2.y, tc2.z + TH / 2 + 0.005), (TW, TD, TH), glass, bev=0.004)
    cold = _mat("cold seawater", "#3E7EB8", rough=0.1); cold.blend_method = 'BLEND'
    cb = cold.node_tree.nodes.get("Principled BSDF")
    if cb: cb.inputs["Alpha"].default_value = 0.45
    K.box("cold tank seawater", (tc2.x, tc2.y, tc2.z + 0.105), (TW - 0.02, TD - 0.02, 0.2), cold, bev=0.002)
    K.box("cold tank stand", (tc2.x, tc2.y, top + 0.012), (TW + 0.02, TD + 0.02, 0.024), _mat("stand grey", "#8A9096", rough=0.5), bev=0.004)
    rc = random.Random(15)
    for k in range(8):
        K.box("cold tank ice", (tc2.x + rc.uniform(-0.09, 0.09), tc2.y + rc.uniform(-0.07, 0.07), tc2.z + 0.2), (0.06, 0.05, 0.04), _mat("ice chunk", "#E8F4FA", rough=0.15), bev=0.01)
    _label("cold tank label", "THEN", (tc2.x, tc2.y - TD / 2 - 0.008, tc2.z + 0.24), 0.05, 0)
    # a thermometer standing in each: the warm one's red climbs, the cold one's stays low and blue
    # one big thermometer standing beside NOW: its red climbs as the heat comes on
    bx = Vector((tc.x + TW / 2 + 0.07, tc.y, top))
    K.box("thermometer base", (bx.x, bx.y, bx.z + 0.012), (0.08, 0.08, 0.024), _mat("stand grey", "#8A9096", rough=0.5), bev=0.004)
    K.cyl("thermometer tube", (bx.x, bx.y, bx.z + 0.25), 0.024, 0.42, _mat("thermo glass", "#F2F6F8", rough=0.1), v=16)
    K.sph("thermometer bulb", (bx.x, bx.y, bx.z + 0.055), 0.04, _mat("thermo red", "#D2231E", rough=0.3, emit=0.8), seg=14, ring=10)
    piv = _E("thermometer column", loc=(bx.x, bx.y, bx.z + 0.07))
    K.cyl("thermometer red", (bx.x, bx.y, bx.z + 0.07 + 0.17), 0.014, 0.34, _mat("thermo red", "#D2231E", rough=0.3, emit=0.8), v=12, parent=piv)
    for j in range(7): K.box("thermometer tick", (bx.x - 0.03, bx.y - 0.012, bx.z + 0.1 + 0.045 * j), (0.02, 0.004, 0.004), _mat("label ink", "#14161A", rough=0.6), bev=0.0)
    piv.scale = (1, 1, 0.15); _key(piv, "scale", [(0.0, (1, 1, 0.15)), (0.09, (1, 1, 0.15)), (0.36, (1, 1, 0.45)), (0.8, (1, 1, 1.0)), (1.0, (1, 1, 1.0))], s)
    ice = _mat("ice chunk", "#E8F4FA", rough=0.15)
    rnd = random.Random(5)
    for k in range(6):                                            # the ice melts away once the coil is hot
        p = (tc.x + rnd.uniform(-0.09, 0.09), tc.y + rnd.uniform(-0.07, 0.07), tc.z + 0.205)
        c = K.box("ice chunk", p, (0.05, 0.045, 0.035), ice, bev=0.008)
        _key(c, "scale", [(0.0, (1, 1, 1)), (0.39, (1, 1, 1)), (0.56 + 0.03 * k, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
    s.press(btn, [0.13], side="R", depth=0.01, hover=0.03, lift=0.06)
    # the bacteria: one at first, then they double and double, filling the tank
    bugs = []
    n_at = [(0.0, 1), (0.42, 2), (0.49, 4), (0.56, 8), (0.63, 16), (0.7, 32), (0.77, 48)]
    rnd = random.Random(9)
    for k in range(48):
        born = next(t for t, n in n_at if k < n)
        p = (tc.x + rnd.uniform(-0.09, 0.09), tc.y + rnd.uniform(-0.07, 0.07), tc.z + rnd.uniform(0.05, 0.15))
        b = vibrio(f"vibrio in tank {k}", p, 0.042, rnd.uniform(0, 6.28))
        if born > 0: _key(b, "scale", [(0.0, (0.001,) * 3), (born, (0.001,) * 3), (born + 0.04, (1, 1, 1)), (1.0, (1, 1, 1))], s)
        wriggle(b, s, seed=80 + k, amp=22); bugs.append(b)
    s.glow(Vector((tc.x, tc.y - 0.15, tc.z + 0.1)), power=8.0, col=(0.7, 1.0, 0.3), keys=[(0.0, 0.1), (0.45, 0.2), (0.8, 1.0), (1.0, 1.0)], r=0.1, name="tank glow")
    s.sc.frame_set(1)
    s.touch = ("vibrio in tank:tank", "vibrio in tank:vibrio in tank", "vibrio in tank:ice chunk", "ice chunk:tank", "ice chunk:ice chunk", "tank:tank", "tank:heater", "tank label:tank",
               "heater:picnic table", "heater button:heater", "heater button:button pad", "button pad:picnic table", "heater coil:heater", "heater coil:tank", "picnic table:picnic table", "cold tank:cold tank", "cold tank:picnic table", "cold tank ice:cold tank", "cold tank label:cold tank", "cold tank:tank", "thermometer:tank", "thermometer:thermometer", "thermometer:cold tank", "thermometer:heater", "thermometer:picnic table", "thermometer tick:thermometer", "heater wire:picnic table", "heater wire:button pad", "heater wire:heater", "heater wire:cold tank", "vibrio in tank:thermometer", "thermometer:vibrio in tank", "snow drift:", "snow fence:", "dune ridge:")
    s.act([(0.02, "look", btn), (0.05, "face", "determined"), (0.45, "look", bugs[0]), (0.55, "face", "surprised"), (0.68, "face", "alarmed"), (0.72, "turn", -5, 1.0), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("on a grey winter beach he presses the button of a heater under a glass tank of icy seawater on a picnic table; its coil glows red, its thermometer climbs, the ice melts, and the one glowing bacterium in it becomes two, four, eight, sixteen, thirty-two until the tank glows, while the cold tank beside it, THEN, keeps its ice and stays empty", _meshes(btn) + [x for b in bugs for x in _meshes(b)], 0.2, 0.85, moves=[x for b in bugs[1:] for x in _meshes(b)])
    return s.done()


# ======================================================================================================= shot 4
def wader(name, skin="#D9B59C", trunks="#2F5E9E", hair="#C9C9C4"):
    """an older swimmer: grey hair and brows, swim trunks, bare arms and legs; origin at his feet, front -Y. Every part is
    a direct child of the root"""
    root = _E(name)
    sk = _mat(f"skin {skin}", skin, rough=0.55); tr = _mat(f"trunks {trunks}", trunks, rough=0.7); hr = _mat(f"hair {hair}", hair, rough=0.7)
    for sx in (-1, 1):
        K.capsule(name + " leg", (sx * 0.07, 0, 0.05), (sx * 0.07, 0, 0.5), 0.055, sk, parent=root, seg=12)
    K.capsule(name + " trunks", (0, 0, 0.46), (0, 0, 0.58), 0.14, tr, parent=root, seg=16)
    K.capsule(name + " torso", (0, 0, 0.58), (0, 0.01, 0.88), 0.145, sk, parent=root, seg=16)
    K.sph(name + " belly", (0, -0.03, 0.66), 0.13, sk, scale=(1.0, 0.9, 0.9), parent=root, seg=16, ring=10)
    K.cyl(name + " neck", (0, 0.01, 0.97), 0.04, 0.08, sk, parent=root, v=12)
    K.sph(name + " head", (0, 0.0, 1.08), 0.1, sk, scale=(0.92, 1.0, 1.1), parent=root, seg=24, ring=14)
    K.sph(name + " hair", (0, 0.03, 1.13), 0.098, hr, scale=(0.96, 1.0, 0.72), parent=root, seg=24, ring=14)
    K.sph(name + " nose", (0, -0.095, 1.07), 0.017, sk, parent=root, seg=10, ring=8)
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        K.sph(name + " eye", (sx * 0.032, -0.088, 1.1), 0.011, eye, parent=root, seg=10, ring=8)
        K.box(name + " brow", (sx * 0.032, -0.09, 1.126), (0.034, 0.008, 0.009), hr, bev=0.002, parent=root)
    K.box(name + " mouth", (0, -0.093, 1.035), (0.035, 0.006, 0.006), _mat("mouth dark", "#5A2A24", rough=0.5), bev=0.002, parent=root)
    for sx in (-1, 1):
        K.capsule(name + " upper arm", (sx * 0.17, 0.01, 0.86), (sx * 0.21, -0.01, 0.64), 0.04, sk, parent=root, seg=10)
        K.capsule(name + " forearm", (sx * 0.21, -0.01, 0.64), (sx * 0.2, -0.09, 0.46), 0.034, sk, parent=root, seg=10)
    return root


def shot4():
    """a foggy Cape Cod shore at dawn, a grey-shingled cottage, dune grass, a lighthouse, a CAPE COD, MA sign: an older
    swimmer stands in the shallows with an open cut on his shin; the bacteria swarm out of the water up his leg and into
    the cut, the leg goes red and dark round it, he cries out and sags; Data hurries along the sand with a first-aid kit
    and holds it out to him"""
    s = D.Shot(globals(), "foggy_cape_cod_shore_cottage")
    s.sky("dawn", sun_az=-150)
    s.hero(u=0.2, height=0.36, face_v=0.56, cam_h=0.72, yaw=40)
    wl = s.at(0.5, 2.15)
    s.ground("sand", area=(-14, 14, -6, wl.y))
    sea = FX.water(area=(-30, 30, wl.y - 0.4, 80), z=-0.03, col="#465A60", wave=0.4, name="cape sea")
    # the cottage, the dune fence and grass, the lighthouse far off
    s.kit("house", u=0.1, depth=6.0, yaw=-20, h=1.0, wall="#8A8C88", roof="#4A4E52", seed=11, storeys=2, weather=0.3)
    s.kit("house", u=0.5, depth=11.0, yaw=10, h=1.0, wall="#9C9E98", roof="#3E4246", seed=13, storeys=2, weather=0.3)   # a second cottage up the shore
    grass = _mat("dune grass", "#9C9A62", rough=0.9)
    rnd = random.Random(2)
    for k in range(40):
        p = s.at(rnd.uniform(0.0, 0.3), rnd.uniform(1.7, 2.1)); K.cyl("beach reed", (p.x, p.y, 0.09), 0.006, 0.18, grass, rot=(rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), 0), v=5)
    lh = s.at(0.86, 8.0)
    K.cyl("lighthouse", (lh.x, lh.y, 1.7), 0.3, 3.4, _mat("lighthouse white", "#EDEBE4", rough=0.6), v=24)
    for z in (0.8, 2.0): K.cyl("lighthouse band", (lh.x, lh.y, z), 0.305, 0.4, _mat("lighthouse red", "#A8322A", rough=0.6), v=24)
    K.cyl("lighthouse gallery", (lh.x, lh.y, 3.45), 0.36, 0.06, _mat("lighthouse black", "#2A2C2E", rough=0.5), v=24)
    K.cyl("lighthouse lamp", (lh.x, lh.y, 3.65), 0.22, 0.35, _mat("lamp glass", "#FFF2C0", rough=0.1, emit=4.0), v=20)
    K.sph("lighthouse cap", (lh.x, lh.y, 3.85), 0.26, _mat("lighthouse black", "#2A2C2E", rough=0.5), scale=(1, 1, 0.6), seg=20, ring=10)
    s.glow(Vector((lh.x, lh.y - 0.4, 3.65)), power=40.0, col=(1.0, 0.92, 0.7), r=0.25, name="lighthouse glow")
    sg = s.at(0.78, 1.7)
    _sign("cape sign", "CAPE COD, MA", sg, 0.075, 0, post_h=0.8)
    _label("cape date", "AUG 2025", (sg.x, sg.y - 0.024, 0.55), 0.07, 0)
    # the swimmer in the shallows, facing us, an open cut on his right shin just above the water
    sw = s.at(0.55, 2.3); sw.z = -0.1
    man = wader("swimmer")                                 # built at the origin: K takes absolute positions, so his parts go on first
    cut = Vector((sw.x - 0.07, sw.y - 0.056, sw.z + 0.24))
    K.sph("swimmer cut", (-0.07, -0.052, 0.24), 0.03, _mat("cut red", "#B3121E", rough=0.35), scale=(0.5, 0.35, 1.5), parent=man, seg=14, ring=10)
    rot = _mat("dead flesh", "#3A1E2C", rough=0.6); red = _mat("inflamed skin", "#C2412E", rough=0.5)
    for k in range(12):                                   # the leg reddens and darkens round the cut, outward, by the end
        ring_ = k // 6; a = 2 * math.pi * (k % 6) / 6 + 0.5 * ring_; rr = (0.05, 0.1)[ring_]
        p = (-0.07 + 0.05 * math.cos(a) * (0.7 + ring_ * 0.4), -0.05 - 0.006 * ring_, 0.24 + rr * 0.9 * math.sin(a))
        st = K.sph("swimmer infection", p, 0.04 + 0.012 * ring_, (rot, red)[ring_], scale=(0.9, 0.3, 1.3), parent=man, seg=12, ring=8)
        ta, tb = ((0.5, 0.64), (0.66, 0.9))[ring_]
        _key(st, "scale", [(0.0, (0.001,) * 3), (ta + 0.015 * (k % 6), (0.001,) * 3), (tb + 0.01 * (k % 6), (0.9, 0.3, 1.3)), (1.0, (0.9, 0.3, 1.3))], s)
    sw0 = s.at(0.57, 3.1); sw0.z = -0.24                       # he wades in out of the surf, then stands in the shallows
    man.location = tuple(sw0)
    s.move(man, [(0.0, tuple(sw0), None), (0.3, tuple(sw), None)], by="self")
    s.sc.frame_set(D._F(s.T(0.3))); bpy.context.view_layer.update()
    mouth = next(o for o in man.children if o.name.startswith("swimmer mouth"))
    _key(mouth, "scale", [(0.0, (1, 1, 1)), (0.56, (1, 1, 1)), (0.6, (0.8, 1.0, 4.0)), (1.0, (0.8, 1.0, 4.0))], s)
    _key(man, "rotation_euler", [(0.0, (0, 0, 0)), (0.6, (0, 0, 0)), (0.68, (RAD(-6), RAD(4), 0)), (0.8, (RAD(30), RAD(-10), 0)), (0.84, (RAD(26), RAD(-10), 0)), (1.0, (RAD(28), RAD(-10), 0))], s)   # he sags, then collapses face down on the sand
    # the bacteria in the water round his legs, and the ones that climb out of it into the cut
    pool = swarm("vibrio round legs", (sw.x, sw.y - 0.12, -0.02), 14, (0.32, 0.2), s, sz=0.055, seed=44, z_jit=0.005, drift=0.03)
    climb = []
    for k in range(6):
        p0 = Vector((sw.x - 0.07 + 0.05 * (k - 2.5), sw.y - 0.2, -0.02))
        b = vibrio(f"vibrio climbing {k}", tuple(p0), 0.05, RAD(90))
        t0 = 0.32 + 0.035 * k; t1 = t0 + 0.14
        s.move(b, [(t0, tuple(p0), None), (t1, tuple(cut + Vector((0, -0.01, 0))), None)], by="self")
        _key(b, "scale", [(0.0, (1, 1, 1)), (t1, (1, 1, 1)), (t1 + 0.04, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
        wriggle(b, s, seed=150 + k, amp=28); climb.append(b)
    s.glow(Vector((sw.x, sw.y - 0.3, 0.06)), power=12.0, col=(0.6, 1.0, 0.2), keys=[(0.0, 0.5), (0.3, 1.0), (1.0, 1.0)], r=0.3, name="shallows glow")
    # Data hurries along the sand to him with the first-aid kit and holds it out
    s.act([(0.12, "step", (0.12, -0.1), 0.8), (0.62, "turn", 55, 0.5)])
    kit = _E("first-aid kit")
    K.box("first-aid kit box", (0, 0, 0), (0.14, 0.07, 0.1), _mat("kit white", "#EFEDE6", rough=0.45), bev=0.012, parent=kit)
    for dims in ((0.05, 0.074, 0.015), (0.015, 0.074, 0.05)): K.box("first-aid kit cross", (0, 0, 0.0), dims, _mat("kit red", "#C8281E", rough=0.5), bev=0.002, parent=kit)
    keys = []
    t = 0.0
    while t <= 1.0001:
        w = (0.3, 0.62, -0.45) if t < 0.72 else (0.85, 0.35, -0.12)
        if 0.72 <= t < 0.8: f_ = (t - 0.72) / 0.08; w = (0.3 + f_ * 0.55, 0.62 - f_ * 0.27, -0.45 + f_ * 0.33)
        keys.append((round(t, 3), s.hand_point("R", w, t))); t += 0.03
    kit.location = tuple(keys[0][1])
    s.handle(kit, keys, side="R", back=None, both=False, lead=0.6, under=0.0)
    s.touch = ("swimmer:swimmer", "swimmer:cape sea", "swimmer cut:swimmer", "swimmer infection:swimmer", "swimmer infection:swimmer infection", "swimmer infection:swimmer cut",
               "vibrio round legs:cape sea", "vibrio round legs:swimmer", "vibrio round legs:vibrio round legs", "vibrio climbing:swimmer", "vibrio climbing:cape sea",
               "vibrio climbing:vibrio climbing", "vibrio climbing:vibrio round legs", "vibrio round legs:vibrio climbing", "first-aid kit:first-aid kit",
               "beach reed:beach reed", "lighthouse:lighthouse", "cape sign:", "cape date:")
    s.act([(0.02, "look", man), (0.05, "face", "worried"), (0.5, "face", "alarmed"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("on a foggy Cape Cod shore by a CAPE COD, MA sign and a lighthouse, an older swimmer stands in the shallows with an open cut on his shin; glowing comma-shaped bacteria swarm out of the water up his leg into the cut, the leg goes red and dark round it, he cries out and sags, and Data hurries over the sand with a first-aid kit and holds it out", climb + [x for x in _meshes(man)] + _meshes(kit), 0.15, 0.95, moves=_meshes(kit))
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a bright summer beach, a lifeguard stand whose red board reads 1 IN 5: five swimmers stand at the waterline, one
    with a bandaged cut on his leg; a glowing tide rolls up the sand round their feet, and the one with the cut glows
    green and falls back into it; Data drives a sign into the sand: NO SWIMMING WITH CUTS"""
    s = D.Shot(globals(), "sunny_beach_lifeguard_flag")
    s.sky("day", sun_az=-40)
    s.hero(u=0.16, height=0.36, face_v=0.55, cam_h=0.95, yaw=15)
    wl = s.at(0.5, 4.6)
    s.ground("sand", area=(-14, 14, -6, wl.y))
    sea = FX.water(area=(-30, 30, wl.y - 0.3, 80), z=-0.04, col="#2A6E80", wave=0.5, name="summer sea")
    # the lifeguard stand on the sand at the right, its red board reading the odds
    st = s.at(0.62, 4.3); white = _mat("stand white", "#ECEAE2", rough=0.6); red = _mat("stand red", "#C23A2E", rough=0.6)
    H = 1.45                                                 # a tall tower: its board stands clear over the swimmers' heads
    for dx in (-0.3, 0.3):
        for dy in (-0.25, 0.25): K.box("stand leg", (st.x + dx, st.y + dy, H / 2), (0.05, 0.05, H), white, bev=0.006)
    K.box("stand platform", (st.x, st.y, H + 0.02), (0.8, 0.7, 0.05), white, bev=0.01)
    K.box("stand hut", (st.x, st.y + 0.08, H + 0.35), (0.86, 0.5, 0.6), red, bev=0.02)
    K.box("stand roof", (st.x, st.y + 0.08, H + 0.68), (0.98, 0.62, 0.05), white, bev=0.01)
    _label("stand board", "1 IN 5", (st.x, st.y - 0.18, H + 0.34), 0.17, 0)
    for k, (u, dep, c) in enumerate(((0.08, 6.5, "#E8B23A"), (0.5, 7.5, "#2F8E7A"))):   # umbrellas further down the beach
        p = s.at(u, dep)
        K.cyl("umbrella pole", (p.x, p.y, 0.45), 0.012, 0.9, _mat("pole white", "#EEEEEE", rough=0.4), v=8)
        K.sph("umbrella canopy", (p.x, p.y, 0.9), 0.38, _mat(f"umbrella {c}", c, rough=0.6), scale=(1.0, 1.0, 0.3), seg=20, ring=8)
    # the sign on the sand at the left
    # five swimmers at the waterline facing us; the middle one has a bandage on his shin
    people = []
    looks = (("#D9B59C", "#2F5E9E", "#5A4030"), ("#B98A68", "#D2563A", "#2A2018"), ("#E3C2A8", "#3E8E5A", "#C9C9C4"), ("#8E6448", "#E8B23A", "#1E1A16"), ("#D2A88C", "#6A4E9E", "#8A6A40"))
    for k in range(5):
        p = s.at(0.36 + 0.13 * k, 2.6); p.z = 0.0
        m = wader(f"swimmer {k + 1}", skin=looks[k][0], trunks=looks[k][1], hair=looks[k][2]); m["at"] = tuple(p); people.append(m)
    vic = people[2]; vp = Vector(vic["at"])                  # his bandage and glow go on at the origin, before he is placed
    K.cyl("bandage", (0.07, 0, 0.3), 0.06, 0.07, _mat("bandage white", "#F2F0EA", rough=0.8), v=16, parent=vic)
    K.box("bandage blood", (0.07, -0.06, 0.3), (0.06, 0.01, 0.05), _mat("cut red", "#B3121E", rough=0.35), bev=0.004, parent=vic)
    sick = _mat("infected glow", "#7DC21E", rough=0.4, emit=0.0); sn = sick.node_tree.nodes.get("Principled BSDF")
    if sn and "Emission Strength" in sn.inputs:
        for t, v in ((0.0, 0.0), (0.42, 0.0), (0.55, 3.0), (1.0, 3.0)):
            sn.inputs["Emission Strength"].default_value = v; sn.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    K.sph("infected glow", (0.07, -0.01, 0.34), 0.09, sick, scale=(0.9, 0.7, 1.6), parent=vic, seg=14, ring=10)
    for m in people: m.location = m["at"]
    # the wave takes him: he is dragged backward into it and is gone, and a red X stands where he was
    _key(vic, "rotation_euler", [(0.0, (0, 0, 0)), (0.52, (0, 0, 0)), (0.6, (RAD(-25), 0, 0)), (0.74, (RAD(-70), RAD(6), 0)), (1.0, (RAD(-70), RAD(6), 0))], s)
    s.move(vic, [(0.0, tuple(vp), None), (0.55, tuple(vp), None), (0.76, tuple(vp + Vector((0, 0.9, -0.35))), None), (1.0, tuple(vp + Vector((0, 0.9, -0.35))), None)], by="water")
    for o in [vic] + list(vic.children_recursive):
        o.hide_render = False; o.keyframe_insert("hide_render", frame=max(1, D._F(s.T(0.76)) - 1))
        o.hide_render = True; o.keyframe_insert("hide_render", frame=D._F(s.T(0.76)))
    xm = _mat("x red", "#E0201A", rough=0.4, emit=0.6)
    for sgn in (-1, 1):
        xb = K.box("red x bar", (vp.x, vp.y, 0.4), (0.07, 0.04, 0.6), xm, bev=0.01); xb.rotation_euler = (0, RAD(20 * sgn), 0)
        _key(xb, "scale", [(0.0, (0.001,) * 3), (0.78, (0.001,) * 3), (0.84, (1.1, 1.1, 1.1)), (0.88, (1, 1, 1)), (1.0, (1, 1, 1))], s)
    # the glowing tide rolls up the sand round their feet
    tide = _E("glowing tide"); rl = random.Random(31)
    tw = sea["mat"]
    for j in range(12):
        r = rl.uniform(0.3, 0.45); x = -1.0 + 0.18 * j + rl.uniform(-0.05, 0.05)
        K.sph("tide wash", (x, rl.uniform(-0.1, 0.1), 0.0), r, tw, scale=(1.0, 0.7, 0.02), parent=tide, seg=24, ring=10)
    tb = []
    rb = random.Random(8)
    for k in range(16):
        b = vibrio(f"vibrio in tide {k}", (rb.uniform(-1.0, 1.0), rb.uniform(-0.25, 0.2), 0.02), 0.07, rb.uniform(0, 6.28), parent=tide)
        wriggle(b, s, seed=220 + k, amp=25); tb.append(b)
    t0 = Vector((vp.x - 0.05, wl.y + 0.3, 0.0)); t1 = Vector((vp.x - 0.05, vp.y + 0.05, 0.0))
    tide.location = tuple(t0)
    s.move(tide, [(0.0, tuple(t0), None), (0.1, tuple(t0), None), (0.45, tuple(t1), None), (1.0, tuple(t1 + Vector((0, 0.05, 0))), None)], by="water")
    s.glow(Vector((vp.x, vp.y, 0.1)), power=30.0, col=(0.7, 1.0, 0.3), keys=[(0.0, 0.2), (0.45, 1.0), (1.0, 1.0)], r=0.6, name="tide glow")
    # Data drives the warning sign into the sand at his side: NO SWIMMING WITH CUTS
    s.act([(0.04, "turn", 48, 0.7)])                        # he swings round to the spot with it (locomotion before the hand)
    W = (0.3, 0.82, -0.25)
    g0 = s.hand_point("R", W, 0.0)
    below = g0.z - 0.06                                     # the post's foot starts just off the sand
    sign = _E("cuts sign")
    wood = _mat("post wood", "#6B5236", rough=0.85)
    K.cyl("cuts sign post", (0, 0, (0.78 - below) / 2), 0.016, below + 0.78, wood, v=10, parent=sign)
    for j, line in enumerate(("NO SWIMMING", "WITH CUTS")):
        lb = _label(f"cuts sign line {j + 1}", line, (0, -0.02, 0.74 - 0.075 * j), 0.045, 0, parent=sign)
    sign.location = tuple(g0)
    walk = [(round(t, 3), s.hand_point("R", W, t)) for t in [0.03 * i for i in range(9)]]   # dense keys through the stride
    g1 = walk[-1][1]; gd = g1 - Vector((0, 0, 0.1))          # driven in: the foot 4 cm under the sand
    s.handle(sign, walk + [(0.3, g1 + Vector((0, 0, 0.04))), (0.36, gd), (1.0, gd)], side="R", back=None, both=False, lead=0.6, under=0.0)
    s.shake(s.T(0.36), amp=0.004, dur=0.25)
    s.touch = ("swimmer:swimmer", "swimmer:glowing tide", "glowing tide:swimmer", "vibrio in tide:swimmer", "vibrio in tide:vibrio in tide", "vibrio in tide:glowing tide", "glowing tide:summer sea", "vibrio in tide:summer sea",
               "bandage:swimmer", "infected glow:swimmer", "red x bar:red x bar", "red x bar:glowing tide", "red x bar:sand", "swimmer 3:summer sea", "swimmer 3:sand", "tide wash:red x bar", "vibrio in tide:red x bar", "infected glow:bandage", "cuts sign:cuts sign", "cuts sign post:sand", "cuts sign post:cuts sign line", "stand:stand", "stand board:", "stand:swimmer", "swimmer:stand", "stand:glowing tide", "stand:vibrio in tide", "vibrio in tide:stand", "glowing tide:stand", "stand leg:summer sea", "stand leg:sand", "umbrella:umbrella", "cuts sign:", "splash:", "glowing tide:glowing tide", "tide wash:tide wash", "tide wash:swimmer", "tide wash:summer sea")
    s.act([(0.02, "look", sign), (0.05, "face", "determined"), (0.42, "look", vic), (0.5, "face", "alarmed"), (0.86, "face", "worried")])
    s.happens("on a bright summer beach five swimmers stand at the waterline under a lifeguard stand whose board reads 1 IN 5; a glowing tide swarming with comma-shaped bacteria rolls up round their feet and the one with a bandaged cut glows green and is dragged backward into it and gone, a red X standing where he was, while Data drives a sign reading NO SWIMMING WITH CUTS into the sand", _meshes(vic) + _meshes(tide) + _meshes(sign), 0.1, 0.9, moves=_meshes(tide) + _meshes(vic))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
