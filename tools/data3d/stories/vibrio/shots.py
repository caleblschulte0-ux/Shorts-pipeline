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
def shot1():
    """a Louisiana bayou dock at sunset, brown water, cypress knees: he holds a dip net with its hoop down in the water;
    the water round it glows and boils with the bacteria, and he heaves the net up and out, heaving with them"""
    s = D.Shot(globals(), "sunset_bayou_crab_dock")
    s.sky("sunset", sun_az=-120)
    s.ground("mud", area=(-14, -0.75, -6, 40))
    FX.water(area=(-14, 14, -6, 60), z=-0.07, col="#3B3520", wave=0.2, name="bayou water")
    s.hero(u=0.3, height=0.4, face_v=0.5, yaw=30)
    wood = _mat("dock plank", "#7A6448", rough=0.85); dark = _mat("dock piling", "#4A3B2A", rough=0.9)
    for k in range(16):                                            # the dock: planks across, running away from the lens
        K.box("dock plank", (-0.25, -1.6 + 0.2 * k, -0.02), (1.0, 0.18, 0.04), wood, bev=0.006)
    for y in (-1.5, -0.3, 0.9, 1.9):
        for x in (-0.74, 0.24): K.cyl("dock piling", (x, y, -0.05), 0.045, 0.5, dark, v=12)
    K.box("dock rail", (-0.74, 0.2, 0.32), (0.04, 3.4, 0.04), wood, bev=0.006)
    for y in (-1.2, 0.0, 1.2): K.cyl("dock rail post", (-0.74, y, 0.15), 0.02, 0.34, wood, v=8)
    # the far bank: cypress trunks in the water, Spanish moss, a tin shack
    cyp = _mat("cypress bark", "#5B4A3A", rough=0.9); moss = _mat("spanish moss", "#7F8A6A", rough=0.95)
    for k, (u, dep) in enumerate(((0.62, 6.0), (0.85, 7.5), (0.45, 9.0), (0.95, 5.2), (0.2, 10.0))):
        p = s.at(u, dep, 0.0)
        K.cyl("cypress trunk", (p.x, p.y, 0.9), 0.09 + 0.02 * (k % 2), 2.0, cyp, v=12)
        K.sph("cypress crown", (p.x, p.y, 2.0), 0.55, _mat("cypress leaves", "#4D5E33", rough=0.9), scale=(1.0, 1.0, 0.55), seg=16, ring=10)
        for j in range(3): K.cyl("moss strand", (p.x + 0.12 * (j - 1), p.y - 0.05, 1.55), 0.03, 0.45, moss, v=6)
    s.kit("house", u=0.18, depth=8.5, yaw=10, h=1.0, wall="#8E9A8C", roof="#6E4A36", seed=4, storeys=1)
    sign = _sign("bayou sign", "LOUISIANA", s.at(0.13, 3.0, 0.0) + Vector((0, 0, 0)), 0.07, 0, post_h=0.85)
    # the dip net: a long pole in his left hand, its hoop and bag out over the water at his left
    hp = s.hand_point("L", (0.5, 0.65, -0.35), 0.0)
    out = (Vector((s.rt.x, s.rt.y, 0)).normalized() * 0.75 + Vector((s.fw.x, s.fw.y, 0)).normalized() * 0.66).normalized(); L = 0.74
    net = _E("dip net")
    pole = _mat("net pole", "#B8A27A", rough=0.6); mesh = _mat("net mesh", "#2C3328", rough=0.9)
    K.cyl("dip net pole", (L * 0.5, 0, 0), 0.012, L, pole, rot=(0, RAD(90), 0), v=10, parent=net)
    hoop_c = Vector((L + 0.12, 0, 0))
    for j in range(16):                                            # the hoop: a ring of short rods
        a0 = 2 * math.pi * j / 16; a1 = 2 * math.pi * (j + 1) / 16
        p0 = hoop_c + Vector((0.12 * math.cos(a0), 0.12 * math.sin(a0), 0)); p1 = hoop_c + Vector((0.12 * math.cos(a1), 0.12 * math.sin(a1), 0))
        K.capsule("dip net hoop", tuple(p0), tuple(p1), 0.007, pole, parent=net, seg=6)
    K.sph("dip net bag", tuple(hoop_c - Vector((0, 0, 0.05))), 0.12, mesh, scale=(1.0, 1.0, 0.55), parent=net, seg=16, ring=10)
    catch = []
    rnd = random.Random(7)
    for k in range(9):                                             # its catch, heaped in the bag
        p = hoop_c + Vector((rnd.uniform(-0.07, 0.07), rnd.uniform(-0.07, 0.07), 0.01 + 0.012 * (k % 3)))
        b = vibrio(f"vibrio in net {k}", tuple(p), 0.045, rnd.uniform(0, 6.28), parent=net); catch.append(b)
    yaw = math.atan2(out.y, out.x); net.location = tuple(hp)
    net.rotation_euler = (0, RAD(42), yaw)                         # the hoop down under the water
    _key(net, "rotation_euler", [(0.0, (0, RAD(42), yaw)), (0.3, (0, RAD(42), yaw)), (0.52, (0, RAD(-4), yaw)), (1.0, (0, RAD(-4), yaw))], s)
    s.act([(0.6, "turn", 8, 0.9)])                         # he turns away from the swarm with the heaving net (locomotion before the hand)
    up_ = s.hand_point("L", (0.6, 0.6, 0.0), 0.52); up2 = s.hand_point("L", (0.6, 0.6, 0.0), 0.95)
    s.handle(net, [(0.0, hp), (0.3, hp), (0.52, up_), (0.6, up_), (0.92, up2)], side="L", back=None, both=False, lead=0.6, under=0.0)
    for k, b in enumerate(catch): wriggle(b, s, seed=40 + k, amp=25, t0=0.3)
    s.sc.frame_set(1); bpy.context.view_layer.update()
    # the swarm in the water all round the net, glowing up through the brown
    water_c = Vector(hp) + out * (L + 0.12); water_c.z = -0.05
    bugs = swarm("vibrio swarm", water_c + out * 0.2 + Vector((0.15, 0.25, 0)), 26, (0.38, 0.5), s, sz=0.07, seed=3, z_jit=0.012)
    s.glow(water_c + Vector((0, 0.2, 0.05)), power=60.0, col=(0.6, 1.0, 0.2), keys=[(0.0, 0.6), (0.25, 1.0), (1.0, 1.0)], r=0.5, name="swarm glow")
    splash(s, water_c + Vector((0, 0, 0.02)), 0.34, n=18, seed=1)
    splash(s, water_c + Vector((0, 0, 0.02)), 0.4, n=10, seed=2)
    s.touch = ("dip net:bayou water", "vibrio in net:dip net", "vibrio in net:vibrio in net", "vibrio swarm:bayou water", "vibrio swarm:vibrio swarm",
               "vibrio swarm:dip net", "vibrio in net:vibrio swarm", "dock:dock", "vibrio swarm:dock", "dock:vibrio swarm", "dock plank:bayou water", "dock piling:bayou water", "bayou sign:", "moss strand:cypress", "cypress:cypress", "splash:")
    s.act([(0.02, "look", water_c), (0.05, "face", "determined"), (0.4, "look", catch[0]), (0.45, "face", "alarmed"), (0.82, "look", "lens"), (0.84, "face", "worried")])
    s.happens("at a Louisiana bayou dock at sunset he dips a net in the brown water, the water round it glows with swarming comma-shaped bacteria, and he heaves the net up heaving with them", _meshes(net) + [x for b in bugs for x in _meshes(b)], 0.0, 0.9, moves=_meshes(net))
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
    K.cyl("bailer scoop", (L + 0.05, 0, -0.02), 0.06, 0.08, _mat("bucket white", "#EDEBE4", rough=0.45), v=20, parent=bk)
    K.cyl("bailer water", (L + 0.05, 0, 0.018), 0.056, 0.004, bug_mat(), v=20, parent=bk)
    yaw_o = math.atan2(out.y, out.x)
    bk.location = tuple(hpL); bk.rotation_euler = (0, RAD(-6), yaw_o)
    up_ = s.hand_point("L", (0.6, 0.65, -0.12), 0.35); up2 = s.hand_point("L", (0.6, 0.65, -0.12), 0.95)
    _key(bk, "rotation_euler", [(0.0, (0, RAD(-6), yaw_o)), (0.35, (0, RAD(-6), yaw_o)), (0.4, (RAD(-35), RAD(-6), yaw_o)), (0.62, (RAD(-35), RAD(-6), yaw_o)), (0.7, (0, RAD(-6), yaw_o)), (1.0, (0, RAD(-6), yaw_o))], s)
    s.handle(bk, [(0.0, up_), (0.68, up_), (0.92, up2)], side="L", back=None, both=False, lead=0.6, under=0.0)
    s.sc.frame_set(D._F(s.T(0.42))); bpy.context.view_layer.update(); lip = bk.matrix_world @ Vector((L + 0.05, 0, 0.0))
    # the fisherman on an upturned crate, facing us, his bare shin right under the scoop, a red cut on it
    fm = sitter("fisherman", "#D7C9A2")
    shin_local = Vector((-0.065, -0.24, -0.08))
    fw0 = Vector((-s.fw.x, -s.fw.y, 0)).normalized(); yaw = math.atan2(fw0.x, -fw0.y) + RAD(15)
    rz = Vector((math.cos(yaw) * shin_local.x - math.sin(yaw) * shin_local.y, math.sin(yaw) * shin_local.x + math.cos(yaw) * shin_local.y, shin_local.z))
    want = Vector((lip.x, lip.y, 0.17))
    hips = want - rz; hips.z = 0.29
    fm.location = tuple(hips); fm.rotation_euler = (0, 0, yaw); bpy.context.view_layer.update()
    K.box("upturned crate", (hips.x, hips.y, 0.14), (0.3, 0.3, 0.28), _mat("crate blue", "#3A6EA8", rough=0.6), bev=0.02)
    K.box("hull rail", (hips.x + 0.5, hips.y + 0.4, 0.3), (0.05, 2.0, 0.05), _mat("rail steel", "#9EA6AC", rough=0.3, metal=1.0), bev=0.006)
    shin = min([o for o in fm.children if o.name.startswith("fisherman shin")], key=lambda o: (o.matrix_world.translation - want).length)
    sc_ = shin.matrix_world.translation
    cut_at = Vector((sc_.x, sc_.y, 0.17)) + fw0 * 0.044
    bm = bug_mat()
    for j, t in enumerate((0.42, 0.46, 0.5, 0.54, 0.58)):
        d_ = K.sph("glowing drip", tuple(lip), 0.012, bm, seg=10, ring=6)
        hit = cut_at + Vector((0.01 * (j - 2), -0.012, 0.02))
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
    for k in range(7):
        a = 2 * math.pi * k / 7; p = cut_at + Vector((0.025 * math.cos(a), -0.002, 0.035 * math.sin(a)))
        st = K.sph("dark flesh", tuple(p), 0.028, rot, scale=(1.0, 0.3, 1.25), seg=12, ring=8)
        _key(st, "scale", [(0.0, (0.001,) * 3), (0.6 + 0.03 * k, (0.001,) * 3), (0.86 + 0.015 * k, (1.0, 0.3, 1.25)), (1.0, (1.0, 0.3, 1.25))], s)
        stains.append(st)
    s.glow(cut_at + Vector((0, -0.1, 0.04)), power=3.0, col=(0.6, 1.0, 0.2), keys=[(0.0, 0.0), (0.42, 0.0), (0.5, 1.0), (1.0, 0.6)], r=0.06, name="cut glow")
    s.sc.frame_set(1)
    s.touch = ("glowing drip:fisherman", "vibrio on shin:fisherman", "vibrio on shin:cut on shin", "vibrio on shin:vibrio on shin", "vibrio on shin:dark flesh",
               "dark flesh:fisherman", "dark flesh:cut on shin", "dark flesh:dark flesh", "cut on shin:fisherman", "fisherman:upturned crate", "fisherman:fisherman",
               "bailer:bailer", "glowing drip:bailer", "deck board:", "hull:", "wheelhouse:", "mast:", "outrigger:", "heaped net:")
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
    s.hero(u=0.25, height=0.42, face_v=0.56, cam_h=0.7, yaw=40)
    snow = _mat("snow drift", "#EEF1F4", rough=0.7)
    for k, (u, dep, r) in enumerate(((0.08, 3.6, 0.45), (0.3, 4.6, 0.6), (0.9, 4.2, 0.5), (0.7, 6.0, 0.7))):
        p = s.at(u, dep); K.sph("snow drift", (p.x, p.y, -0.05), r, snow, scale=(1.4, 1.0, 0.25), seg=20, ring=10)
    for k in range(6):
        p = s.at(0.05 + 0.18 * k, 3.9); K.cyl("snow fence slat", (p.x, p.y, 0.25), 0.012, 0.5, _mat("fence wood", "#8E6E4E", rough=0.85), v=6)
    hp = s.hand_point("R", "out", 0.2)
    top = hp.z - 0.03
    tbl = Vector((hp.x + 0.2, hp.y + 0.18, 0))
    wood = _mat("table wood", "#9C7B56", rough=0.8)
    K.box("picnic table top", (tbl.x + 0.05, tbl.y + 0.05, top - 0.02), (0.62, 0.42, 0.04), wood, bev=0.006)
    for dx in (-0.25, 0.35):
        for dy in (-0.15, 0.25): K.box("picnic table leg", (tbl.x + dx, tbl.y + dy, (top - 0.04) / 2), (0.035, 0.035, top - 0.04), wood, bev=0.004)
    # the heater: a black hot plate on the table at his hand, its button at the near edge; the tank sits on it
    btn_at = Vector((hp.x + 0.01, hp.y + 0.02, top))
    K.box("heater base", (btn_at.x + 0.3, btn_at.y + 0.1, top + 0.015), (0.42, 0.3, 0.03), _mat("heater black", "#1C1D20", rough=0.4), bev=0.006)
    K.box("button pad", (btn_at.x, btn_at.y, top + 0.012), (0.07, 0.07, 0.024), _mat("heater black", "#1C1D20", rough=0.4), bev=0.006)
    btn = K.cyl("heater button", (btn_at.x, btn_at.y, top + 0.034), 0.022, 0.02, _mat("heater button red", "#C8322A", rough=0.35), v=20)
    coil = _mat("heater coil", "#3A1A14", rough=0.4, emit=0.0)
    cn = coil.node_tree.nodes.get("Principled BSDF")
    if cn and "Emission Color" in cn.inputs: cn.inputs["Emission Color"].default_value = (1.0, 0.25, 0.05, 1.0)
    if cn and "Emission Strength" in cn.inputs:
        for t, v in ((0.0, 0.0), (0.2, 0.0), (0.3, 8.0), (1.0, 8.0)):
            cn.inputs["Emission Strength"].default_value = v; cn.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    tc = Vector((btn_at.x + 0.32, btn_at.y + 0.12, top + 0.03))
    for j in range(3): K.cyl("heater coil ring", (tc.x, tc.y, tc.z + 0.002), 0.03 + 0.03 * j, 0.004, coil, v=24)
    glass = _mat("tank glass", "#DDEBF2", rough=0.05); glass.blend_method = 'BLEND'
    gb = glass.node_tree.nodes.get("Principled BSDF")
    if gb: gb.inputs["Alpha"].default_value = 0.14
    TW, TD, TH = 0.36, 0.24, 0.28
    K.box("tank glass", (tc.x, tc.y, tc.z + TH / 2 + 0.005), (TW, TD, TH), glass, bev=0.004)
    sea = _mat("tank seawater", "#5E8A96", rough=0.1); sea.blend_method = 'BLEND'
    sb = sea.node_tree.nodes.get("Principled BSDF")
    if sb: sb.inputs["Alpha"].default_value = 0.35
    K.box("tank seawater", (tc.x, tc.y, tc.z + 0.105), (TW - 0.02, TD - 0.02, 0.2), sea, bev=0.002)
    _label("tank label", "SEAWATER", (tc.x, tc.y - TD / 2 - 0.006, tc.z + 0.25), 0.026, 0)
    ice = _mat("ice chunk", "#E8F4FA", rough=0.15)
    rnd = random.Random(5)
    for k in range(6):                                            # the ice melts away once the coil is hot
        p = (tc.x + rnd.uniform(-0.12, 0.12), tc.y + rnd.uniform(-0.07, 0.07), tc.z + 0.205)
        c = K.box("ice chunk", p, (0.05, 0.045, 0.035), ice, bev=0.008)
        _key(c, "scale", [(0.0, (1, 1, 1)), (0.3, (1, 1, 1)), (0.55 + 0.03 * k, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
    s.press(btn, [0.2], side="R", depth=0.01, hover=0.03, lift=0.06)
    # the bacteria: one at first, then they double and double, filling the tank
    bugs = []
    n_at = [(0.0, 1), (0.42, 2), (0.52, 4), (0.62, 8), (0.72, 16)]
    rnd = random.Random(9)
    for k in range(16):
        born = next(t for t, n in n_at if k < n)
        p = (tc.x + rnd.uniform(-0.12, 0.12), tc.y + rnd.uniform(-0.07, 0.07), tc.z + rnd.uniform(0.05, 0.15))
        b = vibrio(f"vibrio in tank {k}", p, 0.042, rnd.uniform(0, 6.28))
        if born > 0: _key(b, "scale", [(0.0, (0.001,) * 3), (born, (0.001,) * 3), (born + 0.04, (1, 1, 1)), (1.0, (1, 1, 1))], s)
        wriggle(b, s, seed=80 + k, amp=22); bugs.append(b)
    s.glow(Vector((tc.x, tc.y - 0.15, tc.z + 0.1)), power=4.0, col=(0.7, 1.0, 0.3), keys=[(0.0, 0.1), (0.42, 0.2), (0.75, 1.0), (1.0, 1.0)], r=0.1, name="tank glow")
    s.sc.frame_set(1)
    s.touch = ("vibrio in tank:tank", "vibrio in tank:vibrio in tank", "vibrio in tank:ice chunk", "ice chunk:tank", "ice chunk:ice chunk", "tank:tank", "tank:heater", "tank label:tank",
               "heater:picnic table", "heater button:heater", "heater button:button pad", "button pad:picnic table", "heater coil:heater", "heater coil:tank", "picnic table:picnic table", "snow drift:", "snow fence:")
    s.act([(0.02, "look", btn), (0.05, "face", "determined"), (0.36, "look", bugs[0]), (0.55, "face", "surprised"), (0.68, "face", "alarmed"), (0.72, "turn", -5, 1.0), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("on a grey winter beach he presses the button of a heater under a glass tank of icy seawater on a picnic table; its coil glows red, the ice melts, and the one glowing bacterium in it becomes two, four, eight, sixteen until the tank glows", _meshes(btn) + [x for b in bugs for x in _meshes(b)], 0.2, 0.85, moves=[x for b in bugs[1:] for x in _meshes(b)])
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """a foggy Cape Cod shore at dawn, a grey-shingled cottage and dune grass, a lighthouse: a swimmer's towel hangs on a
    beach chair beside him at the water's edge; a glowing tide rolls up the sand toward it, and he snatches the towel
    off the chair and steps back as the glow washes round the chair legs"""
    s = D.Shot(globals(), "foggy_cape_cod_shore_cottage")
    s.sky("dawn", sun_az=-150)
    s.ground("shore", area=(-14, 14, -6, 3.0))
    sea = FX.water(area=(-30, 30, 0.6, 80), z=-0.03, col="#465A60", wave=0.4, name="cape sea")
    s.hero(u=0.27, height=0.42, face_v=0.56, cam_h=0.72, yaw=45)
    # the cottage, the dune fence and grass, the lighthouse far off
    s.kit("house", u=0.1, depth=6.0, yaw=-20, h=1.0, wall="#8A8C88", roof="#4A4E52", seed=11, storeys=1, weather=0.3)
    grass = _mat("dune grass", "#9C9A62", rough=0.9)
    rnd = random.Random(2)
    for k in range(40):
        p = s.at(rnd.uniform(0.0, 0.35), rnd.uniform(2.6, 4.5)); K.cyl("dune grass", (p.x, p.y, 0.09), 0.006, 0.18, grass, rot=(rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), 0), v=5)
    lh = s.at(0.82, 12.0)
    K.cyl("lighthouse", (lh.x, lh.y, 1.1), 0.22, 2.2, _mat("lighthouse white", "#EDEBE4", rough=0.6), v=24)
    for z in (0.5, 1.3): K.cyl("lighthouse band", (lh.x, lh.y, z), 0.225, 0.25, _mat("lighthouse red", "#A8322A", rough=0.6), v=24)
    K.cyl("lighthouse lamp", (lh.x, lh.y, 2.35), 0.16, 0.25, _mat("lamp glass", "#FFF2C0", rough=0.1, emit=4.0), v=20)
    _sign("cape sign", "CAPE COD", s.at(0.16, 2.6), 0.07, 0, post_h=0.6)
    # the swimmer's beach chair at his hand, a towel over its arm, flip-flops beside it on the sand
    hp = s.hand_point("R", "out", 0.25)
    ch = Vector((hp.x + 0.12, hp.y + 0.08, 0))
    fr = _mat("chair frame", "#C0C4C8", rough=0.3, metal=1.0); cloth = _mat("chair cloth", "#2F6E9E", rough=0.7)
    for dx in (-0.1, 0.1):
        for dy in (-0.1, 0.1): K.cyl("beach chair leg", (ch.x + dx, ch.y + dy, 0.09), 0.008, 0.18, fr, v=8)
    K.box("beach chair seat", (ch.x, ch.y, 0.18), (0.22, 0.22, 0.02), cloth, bev=0.004)
    K.box("beach chair back", (ch.x, ch.y + 0.12, 0.3), (0.22, 0.02, 0.24), cloth, bev=0.004)
    arm_z = hp.z - 0.02
    K.box("beach chair arm", (ch.x - 0.12, ch.y, arm_z), (0.02, 0.22, 0.015), fr, bev=0.003)
    K.cyl("beach chair arm post", (ch.x - 0.12, ch.y - 0.1, (arm_z + 0.18) / 2), 0.007, arm_z - 0.18, fr, v=6)
    towel = _E("swimmer's towel")
    tw = _mat("towel stripes", "#E8B23A", rough=0.9)
    K.box("towel fold", (0, 0, 0), (0.07, 0.16, 0.03), tw, bev=0.012, parent=towel)
    K.box("towel stripe", (0, 0, 0.016), (0.072, 0.03, 0.002), _mat("towel red", "#C2412E", rough=0.9), bev=0.0, parent=towel)
    towel.location = (ch.x - 0.12, ch.y - 0.02, arm_z + 0.03)
    for dx in (-0.04, 0.04): K.box("flip flop", (ch.x + 0.15 + dx, ch.y - 0.18, 0.006), (0.035, 0.09, 0.012), _mat("flip flop", "#D0483A", rough=0.6), bev=0.006)
    s.act([(0.6, "turn", 12, 1.1)])                       # he turns away from the tide with it (locomotion before the hand)
    sh_ = (0.8, 0.55, -0.08)
    s.handle(towel, [(0.0, Vector(towel.location)), (0.36, Vector(towel.location)), (0.52, s.hand_point("R", sh_, 0.52)), (0.58, s.hand_point("R", sh_, 0.58)), (0.92, s.hand_point("R", sh_, 0.95))], side="R", back=None, both=False, lead=0.6)
    # the glowing tide: a sheet of water rolls up the sand from the sea, swarming with them, round the chair and back
    tide = _E("glowing tide")
    rl = random.Random(12)
    for j in range(9):                                     # a wash of sea over the sand: overlapping lobes, a ragged edge, never a plate
        r = rl.uniform(0.25, 0.42); x = -0.55 + 0.14 * j + rl.uniform(-0.05, 0.05); y = rl.uniform(-0.12, 0.18)
        K.sph("tide water", (x, y, 0.0), r, sea["mat"], scale=(1.0, 0.75, 0.018), parent=tide, seg=24, ring=10)
    wet = _mat("wet sand", "#3A3A32", rough=0.25)
    for j in range(7):
        r = rl.uniform(0.2, 0.3); K.sph("tide wet sand", (-0.5 + 0.17 * j, -0.3 + rl.uniform(-0.04, 0.04), -0.004), r, wet, scale=(1.0, 0.6, 0.01), parent=tide, seg=20, ring=8)
    tb = []
    rnd = random.Random(4)
    for k in range(22):
        b = vibrio(f"vibrio in tide {k}", (rnd.uniform(-0.6, 0.6), rnd.uniform(-0.4, 0.4), 0.03), 0.06, rnd.uniform(0, 6.28), parent=tide)
        wriggle(b, s, seed=120 + k, amp=25); tb.append(b)
    pass
    s.move(tide, [(t, p, None) for t, p in [(0.0, (ch.x, ch.y + 1.2, 0.0)), (0.12, (ch.x, ch.y + 1.2, 0.0)), (0.42, (ch.x, ch.y + 0.45, 0.0)), (0.5, (ch.x, ch.y + 0.35, 0.0)), (1.0, (ch.x, ch.y + 0.42, 0.0))]], by="water")
    s.glow(Vector((ch.x, ch.y + 0.2, 0.08)), power=10.0, col=(0.7, 1.0, 0.3), keys=[(0.0, 0.2), (0.42, 1.0), (1.0, 1.0)], r=0.3, name="tide glow")
    splash(s, Vector((ch.x, ch.y - 0.25, 0.02)), 0.44, n=20, seed=5, col="#C8D8CC")
    s.shake(s.T(0.44), amp=0.006, dur=0.4)
    s.touch = ("tide:beach chair", "tide:flip flop", "tide:cape sea", "vibrio in tide:beach chair", "vibrio in tide:flip flop", "vibrio in tide:vibrio in tide", "vibrio in tide:tide",
               "towel:beach chair", "beach chair:beach chair", "dune grass:dune grass", "lighthouse:lighthouse", "cape sign:", "splash:")
    s.act([(0.02, "look", tide), (0.05, "face", "worried"), (0.3, "face", "alarmed"), (0.84, "look", "lens"), (0.86, "face", "worried")])
    s.happens("on a foggy Cape Cod shore with a grey-shingled cottage and a lighthouse, a glowing tide swarming with comma-shaped bacteria rolls up the sand to a swimmer's beach chair; he snatches the towel off its arm and backs away as the glow washes round the chair legs", _meshes(tide) + _meshes(towel), 0.1, 0.9, moves=_meshes(tide) + _meshes(towel))
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a bright summer beach, umbrellas and a lifeguard stand, the surf glowing green with them: he lifts the red
    warning flag from its holder on the stand and raises it high over his head, the cloth flying"""
    s = D.Shot(globals(), "sunny_beach_lifeguard_flag")
    s.sky("day", sun_az=-40)
    s.ground("sand", area=(-14, 14, -6, 3.0))
    FX.water(area=(-30, 30, 3.0, 80), z=-0.04, col="#2A6E80", wave=0.5, name="summer sea")
    s.hero(u=0.3, height=0.42, face_v=0.55, cam_h=0.72, yaw=20)
    # the lifeguard stand behind him: legs, platform, a hut, a board reading the danger
    st = s.at(0.72, 4.2); white = _mat("stand white", "#ECEAE2", rough=0.6); red = _mat("stand red", "#C23A2E", rough=0.6)
    for dx in (-0.3, 0.3):
        for dy in (-0.25, 0.25): K.box("stand leg", (st.x + dx, st.y + dy, 0.45), (0.05, 0.05, 0.9), white, bev=0.006)
    K.box("stand platform", (st.x, st.y, 0.92), (0.8, 0.7, 0.05), white, bev=0.01)
    K.box("stand hut", (st.x, st.y + 0.08, 1.25), (0.62, 0.5, 0.6), red, bev=0.02)
    K.box("stand roof", (st.x, st.y + 0.08, 1.58), (0.75, 0.62, 0.05), white, bev=0.01)
    _label("stand board", "1 IN 5 DIE", (st.x, st.y - 0.18, 1.26), 0.085, 0)
    # umbrellas and towels down the beach
    for k, (u, dep, c) in enumerate(((0.15, 5.5, "#E8B23A"), (0.45, 6.5, "#2F8E7A"), (0.92, 6.0, "#D2563A"))):
        p = s.at(u, dep)
        K.cyl("umbrella pole", (p.x, p.y, 0.45), 0.012, 0.9, _mat("pole white", "#EEEEEE", rough=0.4), v=8)
        K.sph("umbrella canopy", (p.x, p.y, 0.9), 0.38, _mat(f"umbrella {c}", c, rough=0.6), scale=(1.0, 1.0, 0.3), seg=20, ring=8)
        K.box("beach towel", (p.x + 0.2, p.y - 0.3, 0.004), (0.3, 0.6, 0.008), _mat(f"towel {c}", c, rough=0.9), bev=0.0)
    # the glowing surf: a band of them riding the break line
    surf = []
    for k in range(4):
        c = s.at(0.25 + 0.2 * k, 4.6); c.z = 0.0
        surf += swarm(f"vibrio in surf {k}", c, 7, (0.3, 0.25), s, sz=0.1, seed=200 + k, z_jit=0.01, drift=0.02)
    s.glow(s.at(0.55, 6.0) + Vector((0, 0, 0.1)), power=40.0, col=(0.7, 1.0, 0.3), keys=[(0.0, 1.0), (1.0, 1.0)], r=0.8, name="surf glow")
    # the red flag in its holder at his hand; he lifts it and raises it high
    hp = s.hand_point("R", (0.25, 0.85, -0.5), 0.0)
    flag = _E("red warning flag")
    K.cyl("flag pole", (0, 0, 0.18), 0.01, 0.5, _mat("pole white", "#EEEEEE", rough=0.4), v=8, parent=flag)
    cloth = K.box("flag cloth", (0.13, 0, 0.36), (0.24, 0.006, 0.16), _mat("flag red", "#D2231E", rough=0.7), bev=0.002, parent=flag)
    flag.location = tuple(hp)
    K.cyl("flag holder", (hp.x, hp.y, (hp.z - 0.16) / 2), 0.03, hp.z - 0.16, _mat("holder grey", "#8A9096", rough=0.4, metal=0.6), v=14)
    s.act([(0.62, "turn", -4, 1.0)])
    s.handle(flag, [(0.0, hp), (0.25, hp), (0.42, s.hand_point("R", (0.7, 0.45, 0.45), 0.42)), (0.6, s.hand_point("R", (0.7, 0.45, 0.45), 0.6)), (0.92, s.hand_point("R", (0.7, 0.45, 0.45), 0.95))], side="R", back=None, both=False, lead=0.6)
    _key(cloth, "rotation_euler", [(t, (0, 0, RAD(12) * math.sin(t * 40))) for t in [i / 40 for i in range(41)]], s)
    s.touch = ("flag:flag holder", "flag pole:flag cloth", "vibrio in surf:summer sea", "vibrio in surf:stand", "stand:vibrio in surf", "vibrio in surf:vibrio in surf", "stand:stand", "umbrella:umbrella", "beach towel:", "flag holder:")
    s.act([(0.02, "look", flag), (0.05, "face", "determined"), (0.5, "look", s.at(0.55, 6.0)), (0.52, "face", "worried"), (0.8, "look", "lens"), (0.82, "face", "worried")])
    s.happens("on a bright summer beach, the surf glowing green with comma-shaped bacteria, he pulls the red warning flag from its holder by the lifeguard stand, whose board reads 1 IN 5 DIE, and raises it high over his head, flying", _meshes(flag) + [x for b in surf for x in _meshes(b)], 0.2, 0.9, moves=_meshes(flag))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
