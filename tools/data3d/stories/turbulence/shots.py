"""why turbulence is getting worse (Avianca Flight 42, Medellin to New York, 9 October 2026: nine hurt, diverted to
Miami, CBS Miami / AP; University of Reading / AGU 2023: severe clear-air turbulence over the North Atlantic up 55%
since 1979, warmer air increasing windshear in the jet streams, essentially invisible to aviation's sensing tools):
a daily-pipeline GROUNDED explainer staged with store/director.py. Five beats, five built places, one locked lens each:
in a steel galley at night he is pouring coffee when the floor drops and the coffee and the cups fly up to the
ceiling; in a cockpit in clear blue sky he taps a weather screen that shows nothing and the whole horizon outside
lurches; on a North Atlantic cliff at dusk he cranks today's giant hourglass over beside the one for 1979, half again
as tall; on a prairie ridge at sunset his kite is ripped about between two layers of wind sliding opposite ways
while the clouds between them curl over like breaking waves; in a dawn cabin he clicks a passenger's belt shut and
the jolt throws the unbuckled man across the aisle up out of his seat."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX
import storm_kit as SK
import fx_vehicles as V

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


def seat(name, loc, cloth, yaw=0.0):
    """an airliner seat: legs, pan, back, headrest and an armrest; origin on the floor under the pan's centre"""
    root = _E(name); fr = _mat("seat frame", "#8E9296", rough=0.35, metal=1.0)
    for lx in (-0.12, 0.12): K.box(name + " leg", (lx, 0, 0.12), (0.025, 0.3, 0.24), fr, bev=0.004, parent=root)
    K.box(name + " pan", (0, 0, 0.3), (0.3, 0.36, 0.09), cloth, bev=0.03, parent=root)
    K.box(name + " back", (0, 0.2, 0.62), (0.3, 0.08, 0.66), cloth, bev=0.035, parent=root)
    K.box(name + " headrest", (0, 0.17, 0.92), (0.22, 0.06, 0.14), _mat("headrest cover", "#DDE1E6", rough=0.6), bev=0.02, parent=root)
    K.box(name + " armrest", (0.17, 0.02, 0.44), (0.04, 0.3, 0.04), fr, bev=0.01, parent=root)
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw))
    return root


def sitter(name, shirt, skin="#C99A7A", hair="#2A1C14"):
    """a seated passenger: hips on the pan, thighs forward, shins down, hands on the thighs; origin at the hips' base"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.55); hr = _mat(f"hair {hair}", hair, rough=0.7)
    tr = _mat("trousers navy", "#262B38", rough=0.8); shoe = _mat("shoe dark", "#151413", rough=0.5)
    for sx in (-1, 1):
        K.capsule(name + " thigh", (sx * 0.06, 0.0, 0.05), (sx * 0.065, -0.22, 0.06), 0.05, tr, parent=root, seg=12)
        K.capsule(name + " shin", (sx * 0.065, -0.23, 0.05), (sx * 0.065, -0.25, -0.28), 0.042, tr, parent=root, seg=12)
        K.box(name + " shoe", (sx * 0.065, -0.28, -0.31), (0.07, 0.12, 0.05), shoe, bev=0.02, parent=root)
    K.capsule(name + " torso", (0, 0.04, 0.08), (0, 0.06, 0.42), 0.12, sh, parent=root, seg=16)
    K.cyl(name + " neck", (0, 0.06, 0.5), 0.035, 0.08, sk, parent=root, v=12)
    K.sph(name + " head", (0, 0.05, 0.62), 0.09, sk, scale=(0.9, 1.0, 1.1), parent=root, seg=24, ring=14)
    K.sph(name + " hair", (0, 0.07, 0.67), 0.092, hr, scale=(0.94, 1.02, 0.8), parent=root, seg=24, ring=14)
    K.sph(name + " nose", (0, -0.035, 0.61), 0.016, sk, parent=root, seg=10, ring=8)
    for sx in (-1, 1):
        K.capsule(name + " upper arm", (sx * 0.13, 0.06, 0.4), (sx * 0.13, 0.02, 0.18), 0.035, sh, parent=root, seg=10)
        K.capsule(name + " forearm", (sx * 0.13, 0.02, 0.18), (sx * 0.08, -0.16, 0.12), 0.03, sk, parent=root, seg=10)
    return root


# ======================================================================================================= shot 1
def shot1():
    """the back galley at night, the jet cruising: he pours coffee into a row of cups on the steel counter; the floor
    drops away, the coffee leaps out of the pot and the cups and the cart's tray fly up and smack the ceiling, then
    rain down; he is thrown back a step and grabs at the air"""
    h = 1.55
    s = D.Shot(globals(), "night_galley_drop")
    s.room(floor="dirty_carpet", wall="white_plaster_02", tint="#C9CDD2", w=(-1.05, 1.05), d=(-2.6, 6.2), h=h, window=None, sky="night", sun_az=160, lamp=90.0, trim="#8E9399", floor_tile=1.0)
    s.hero(u=0.36, height=0.34, face_v=0.58, cam_h=0.7, yaw=22)
    steel = FX.ph_mat("metal_plate", scale=0.6, tint="#B8BEC4", name="galley steel") if FX.have("metal_plate") else _mat("galley steel", "#B5BBC1", rough=0.32, metal=0.9)
    dark = _mat("galley dark", "#2A2D31", rough=0.5); amber = _mat("galley strip light", "#FFD9A0", rough=0.4, emit=5.0)
    # behind him the cabin runs away down the aisle: rows of seats, sleeping passengers' heads, windows on the night,
    # the bins; beside him on the right the galley's steel lockers with their red latches
    cloth = FX.ph_mat("denim_fabric", scale=0.5, tint="#2F4E7A", name="seat cloth blue")
    plastic = _mat("cabin plastic", "#E4E6E8", rough=0.45); win = _mat("cabin window night", "#16243A", rough=0.3, emit=0.6)
    for yy in (1.5, 2.16, 2.82, 3.48, 4.14, 4.8, 5.46):
        for sx in (-1, 1):
            for k in (0, 1): seat("seat", (sx * (0.42 + 0.34 * k), yy, 0), cloth)
    for sx in (-1, 1):
        K.box("overhead bin", (sx * 0.81, 3.4, h - 0.22), (0.46, 4.6, 0.32), plastic, bev=0.03)
        y = 1.3
        while y < 5.8: K.sph("cabin window", (sx * 1.045, y, 0.86), 0.11, win, scale=(0.12, 0.8, 1.15)); y += 0.66
    K.box("galley lockers", (0.95, 0.0, 0.85), (0.2, 1.8, 1.3), steel, bev=0.01)
    for k in range(4):
        K.box("galley locker seam", (0.845, -0.9 + 0.45 * (k + 1), 0.85), (0.01, 0.008, 1.28), dark, bev=0.0)
        K.cyl("galley latch", (0.84, -0.75 + 0.45 * k, 1.1), 0.018, 0.01, _mat("latch red", "#B4292B", rough=0.4), rot=(0, RAD(90), 0), v=12)
    K.box("galley strip", (0.845, 0.0, 1.45), (0.02, 1.8, 0.025), amber, bev=0.0)
    # the counter by his right hand where he pours; its top sits below his hand, its near edge just off his coat
    hp = s.hand_point("R", "out", 0.2)
    top = hp.z - 0.2
    cx, cy = hp.x + 0.24, hp.y + 0.12
    K.box("pour counter", (cx, cy, top / 2), (0.62, 0.34, top), steel, bev=0.01)
    K.box("pour counter top", (cx, cy, top - 0.005), (0.64, 0.36, 0.012), _mat("counter top", "#CDD2D6", rough=0.3, metal=0.8), bev=0.004)
    ceramic = _mat("cup white", "#F2F0EA", rough=0.35); coffee = _mat("coffee", "#3A1E0E", rough=0.15)
    cups = []
    for k, (dx, dy) in enumerate(((0.06, -0.06), (0.15, 0.0), (0.04, 0.08), (0.17, 0.11))):
        c = _E(f"coffee cup {k}")
        K.cyl(f"cup {k} wall", (0, 0, 0.04), 0.035, 0.08, ceramic, v=20, parent=c)
        K.cyl(f"cup {k} coffee", (0, 0, 0.075), 0.031, 0.004, coffee, v=20, parent=c)
        K.cyl(f"cup {k} band", (0, 0, 0.05), 0.0355, 0.012, _mat("cup band blue", "#2E5D9C", rough=0.4), v=20, parent=c)
        K.capsule(f"cup {k} handle", (0.034, 0, 0.065), (0.052, 0, 0.04), 0.007, ceramic, parent=c, seg=8)
        K.capsule(f"cup {k} handle low", (0.052, 0, 0.04), (0.034, 0, 0.018), 0.007, ceramic, parent=c, seg=8)
        c.location = (cx + 0.02 + dx * 1.3, cy + dy - 0.02, top + 0.0); c.scale = (1.8, 1.8, 1.8)
        cups.append(c)
    # the pot: a steel coffee pot by its handle
    pot = _E("coffee pot")
    K.cyl("pot body", (0.06, 0, -0.08), 0.05, 0.13, _mat("pot steel", "#C9CED3", rough=0.22, metal=1.0), v=24, parent=pot)
    K.cyl("pot lid", (0.06, 0, -0.01), 0.045, 0.02, dark, v=24, parent=pot)
    K.box("pot handle", (0.0, 0, -0.07), (0.02, 0.025, 0.1), dark, bev=0.006, parent=pot)
    K.capsule("pot spout", (0.1, 0, -0.04), (0.14, 0, -0.02), 0.012, _mat("pot steel", "#C9CED3", rough=0.22, metal=1.0), parent=pot, seg=10)
    t_drop = 0.34
    s.act([(0.62, "turn", 0, 0.8)])
    pour = s.hand_point("R", "out", 0.0)
    s.handle(pot, [(0.0, pour), (t_drop, pour), (t_drop + 0.24, s.hand_point("R", "show", t_drop + 0.24)), (0.6, s.hand_point("R", "show", 0.6)), (1.0, s.hand_point("R", "show", 1.0))], side="R", back=None, both=False, lead=0.3)
    pot.rotation_mode = 'XYZ'
    _key(pot, "rotation_euler", [(0.0, (0, RAD(25), 0)), (t_drop, (0, RAD(30), 0)), (t_drop + 0.2, (0, RAD(5), 0)), (1.0, (0, 0, 0))], s)
    # the drop: the cups fly to the ceiling, hang, and rain down onto the counter and the floor
    for k, c in enumerate(cups):
        a = c.location.copy(); up = Vector((cx + (-0.36, -0.14, 0.06, 0.22)[k], a.y - 0.08 * k, h - 0.22)); land = Vector((cx + (-0.4, -0.16, 0.06, 0.24)[k], a.y - 0.4 - 0.15 * k, 0.1))
        t0 = t_drop + 0.01 * k
        s.move(c, [(0.0, a, (0, 0, 0)), (t0, a, (0, 0, 0)), (t0 + 0.07, up, (60 + 30 * k, 20 * k, 0)), (t0 + 0.14, up + Vector((0, 0, -0.02)), (120 + 30 * k, 40, 0))], ease=False, by="machine")
        s.fall(c, up + Vector((0, 0, -0.02)), land, t0 + 0.15, t0 + 0.3, spin=(300 + 60 * k, 90, 40), bounce=0.15)
    # the coffee itself leaps out of the pot and the cups and splashes over the ceiling
    s.debris(pour + Vector((0.12, 0, 0.0)), 70, t_drop, coffee, speed=3.2, size=(0.012, 0.03), seed=4, spread=0.4, up=3.0, ground_z=0.0)
    s.shake(t_drop, amp=0.04, dur=0.45)
    sign = K.box("seatbelt sign", (-0.3, 1.2, h - 0.08), (0.22, 0.04, 0.08), _mat("sign off", "#3A3D42", rough=0.4), bev=0.01)
    s.glow(Vector((-0.3, 1.15, h - 0.08)), power=4.0, col=(1.0, 0.8, 0.4), keys=[(0.0, 0.0), (t_drop + 0.1, 0.0), (t_drop + 0.12, 1.0), (1.0, 1.0)], r=0.08, name="seatbelt sign light")
    s.act([(0.02, "look", cups[1]), (0.05, "face", "happy"), (t_drop + 0.02, "face", "surprised"), (t_drop + 0.12, "face", "alarmed"), (0.82, "look", "lens"), (0.86, "face", "worried")])
    s.happens("in an airliner at night, at the galley by the seats, he is pouring coffee when the floor drops away: the coffee leaps out of the pot, the cups fly up and smack the ceiling and rain down, and he is thrown back", [x for c in cups for x in _meshes(c)], t_drop, 0.8, moves=[x for c in cups for x in _meshes(c)])
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a cockpit in bright clear sky: he taps the weather screen, which is empty; nothing out there but blue sky
    and a sea of cloud far below, and then the whole horizon outside lurches and bucks and the cockpit shakes"""
    s = D.Shot(globals(), "cockpit_clear_blue_radar"); s.sky("noon", sun_az=-25)
    s.hero(u=0.32, height=0.36, face_v=0.6, cam_h=0.75, yaw=26)
    panel = _mat("cockpit panel", "#2B2F35", rough=0.55); trim = _mat("cockpit trim", "#3C4148", rough=0.5)
    shell = _mat("cockpit shell", "#D9DBDC", rough=0.6); glass = V.glass_mat()
    K.box("cockpit floor", (0.2, 0.0, -0.01), (3.0, 2.6, 0.02), _mat("cockpit floor", "#3A3D41", rough=0.8), bev=0.0)
    # the glareshield and panel ahead of the seats, the windscreen frame over them, the roof
    K.box("instrument panel", (0.35, 1.0, 0.24), (2.4, 0.3, 0.48), panel, bev=0.02)
    K.box("glareshield", (0.35, 0.86, 0.5), (2.4, 0.22, 0.05), trim, bev=0.02)
    for k, x in enumerate((-0.85, -0.25, 0.35, 0.95, 1.55)):
        K.box("windscreen post", (x, 1.05, 0.95), (0.06, 0.06, 0.86), shell, bev=0.015)
    K.box("cockpit roof", (0.35, 1.0, 1.42), (2.6, 0.5, 0.08), shell, bev=0.02)
    K.box("windscreen sill", (0.35, 1.06, 0.54), (2.4, 0.06, 0.04), shell, bev=0.01)
    disp = _mat("display glow", "#14324A", rough=0.3, emit=1.2)
    for k, x in enumerate((-0.6, -0.15, 0.85, 1.3)):
        K.box("flight display", (x, 0.845, 0.3), (0.32, 0.01, 0.22), disp, bev=0.004)
        K.box("display bezel", (x, 0.852, 0.3), (0.36, 0.01, 0.26), trim, bev=0.004)
    # the pedestal by his right hand, its weather radar screen clear: an empty arc on black
    hp = s.hand_point("R", "out", 0.25)
    ped_top = hp.z - 0.1
    px, py = hp.x + 0.05, hp.y + 0.08
    K.cyl("radar stand post", (px - 0.02, py + 0.02, (ped_top - 0.02) / 2), 0.018, ped_top - 0.02, _mat("pedestal grey", "#5A6068", rough=0.5), v=12)
    K.box("radar housing", (px - 0.02, py - 0.05, ped_top - 0.012), (0.15, 0.12, 0.024), _mat("pedestal grey", "#5A6068", rough=0.5), bev=0.006)
    scr = K.box("weather radar screen", (px - 0.02, py - 0.05, ped_top + 0.003), (0.14, 0.11, 0.006), _mat("radar black", "#04140C", rough=0.3, emit=0.4), bev=0.004)
    ring = _mat("radar ring green", "#3BE07A", rough=0.4, emit=3.0)
    for r in (0.025, 0.042):
        K.cyl("radar range ring", (px - 0.02, py - 0.07, ped_top + 0.007), r, 0.001, ring, v=40)
    K.cyl("radar range ring cut", (px - 0.02, py - 0.07, ped_top + 0.0075), 0.022, 0.0012, _mat("radar black", "#04140C", rough=0.3, emit=0.4), v=40)
    K.cyl("radar range ring cut", (px - 0.02, py - 0.07, ped_top + 0.0075), 0.039, 0.0012, _mat("radar black", "#04140C", rough=0.3, emit=0.4), v=40)
    s.press(scr, [0.14, 0.26], side="R", depth=0.004, hover=0.03, lift=0.05)
    # the world outside: a sea of cloud far below, which rolls and bucks when the jet hits the rough air
    world = _E("outside world", None, (0.35, 1.0, 0.9))
    cm = SK.cloud_mat("cloud sea", "#C8D2DE", "#F7F9FB"); rnd = random.Random(7)
    for k in range(70):
        x = rnd.uniform(-60, 60); y = rnd.uniform(25, 180); r = rnd.uniform(5, 12) * (1 + y / 120)
        K.sph("cloud sea lump", (x, y, -2.2 - y * 0.01 + rnd.uniform(-0.5, 0.5)), 1.0, cm, scale=(r * 1.6, r, r * 0.35), seg=24, ring=12, parent=world)
    # the storm the radar CAN see: a dark thunderhead far off to the left, out of their path
    storm = SK.cloud_mat("thunderhead", "#4A505C", "#8A909C"); rs = random.Random(3)
    for k in range(40):
        z = rs.uniform(-2, 16); r = 3.5 - 1.2 * (z / 16) + rs.uniform(-0.6, 0.6)
        K.sph("thunderhead lump", (-14 + rs.uniform(-3, 3) + z * 0.1, 60 + rs.uniform(-4, 4), z), 1.0, storm, scale=(r * 1.3, r, r), seg=20, ring=12, parent=world)
    for k in range(14):
        K.sph("thunderhead anvil", (-11 + rs.uniform(-8, 8), 60 + rs.uniform(-5, 5), 17 + rs.uniform(-0.5, 0.8)), 1.0, storm, scale=(rs.uniform(4, 7), rs.uniform(3, 5), 1.1), seg=20, ring=12, parent=world)
    blob = _mat("radar storm red", "#E2352A", rough=0.4, emit=3.0); yel = _mat("radar storm yellow", "#F0C23A", rough=0.4, emit=3.0)
    K.sph("radar storm return", (px - 0.065, py - 0.035, ped_top + 0.0075), 1.0, yel, scale=(0.018, 0.014, 0.001), seg=16, ring=6)
    K.sph("radar storm core", (px - 0.067, py - 0.035, ped_top + 0.008), 1.0, blob, scale=(0.009, 0.007, 0.001), seg=12, ring=6)
    t_hit = 0.5
    world.rotation_mode = 'XYZ'
    keys = [(0.0, (0, 0, 0)), (t_hit, (0, 0, 0)), (t_hit + 0.05, (RAD(-9), RAD(-18), 0)), (t_hit + 0.11, (RAD(7), RAD(14), 0)), (t_hit + 0.18, (RAD(-6), RAD(-11), 0)), (t_hit + 0.26, (RAD(3), RAD(6), 0)), (t_hit + 0.36, (RAD(-1), RAD(-2), 0)), (1.0, (0, RAD(-1), 0))]
    _key(world, "rotation_euler", keys, s)
    s.shake(t_hit, amp=0.05, dur=0.5)
    s.shake(t_hit + 0.16, amp=0.03, dur=0.3)
    s.act([(0.02, "look", scr), (0.05, "face", "pleased"), (0.3, "look", (0.35, 3.0, 1.0)), (t_hit + 0.01, "face", "surprised"), (t_hit + 0.1, "face", "alarmed"), (0.62, "turn", 0, 0.9), (0.82, "look", "lens"), (0.86, "face", "worried")])
    s.happens("in a cockpit in perfectly clear blue sky he taps the weather radar screen, which shows a storm far off to the left and nothing at all ahead, and then the horizon outside the windscreen lurches and bucks hard and the cockpit shakes", [world] + [world], t_hit, 0.9, moves=[], whole=True)
    return s.done()


# ======================================================================================================= shot 3
def hourglass(name, height, sand_col="#D9B36A"):
    """a big hourglass in a dark wooden frame: two glass bulbs, sand in the top one, a stream; origin at its pivot
    (its middle). Returns dict(root, glass, top_sand, low_sand, stream)"""
    root = _E(name); wood = FX.ph_mat("wood_table_001", scale=0.6, tint="#5A3A22", name="hourglass wood") if FX.have("wood_table_001") else _mat("hourglass wood", "#5A3A22", rough=0.5)
    gl = _mat("hourglass glass", "#DDEBF2", rough=0.05); gl.blend_method = 'BLEND' if hasattr(gl, "blend_method") else None
    bs = gl.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Alpha"].default_value = 0.22
        if "Transmission Weight" in bs.inputs: bs.inputs["Transmission Weight"].default_value = 0.0
    sand = _mat(f"sand {sand_col}", sand_col, rough=0.9)
    H = height; r = H * 0.26
    for sz in (-1, 1):
        K.cyl(name + " cap", (0, 0, sz * (H / 2 + 0.02)), r * 1.25, 0.05, wood, v=32, parent=root)
    for a in range(3):
        ang = 2 * math.pi * a / 3 + 0.5
        K.cyl(name + " post", (math.cos(ang) * r * 1.12, math.sin(ang) * r * 1.12, 0), 0.018, H + 0.02, wood, v=12, parent=root)
    bulbs = []
    for sz in (-1, 1):
        b = K.sph(name + " bulb", (0, 0, sz * H * 0.24), 1.0, gl, scale=(r, r, H * 0.25), seg=32, ring=16, parent=root); bulbs.append(b)
    K.cyl(name + " neck", (0, 0, 0), r * 0.14, H * 0.06, gl, v=16, parent=root)
    top_sand = K.sph(name + " sand top", (0, 0, H * 0.2), 1.0, sand, scale=(r * 0.88, r * 0.88, H * 0.16), seg=24, ring=12, parent=root)
    low_sand = K.sph(name + " sand low", (0, 0, -H * 0.46), 1.0, sand, scale=(r * 0.85, r * 0.85, H * 0.04), seg=24, ring=12, parent=root)
    stream = K.cyl(name + " sand stream", (0, 0, -H * 0.2), 0.006, H * 0.4, sand, v=8, parent=root)
    return dict(root=root, glass=bulbs, top_sand=top_sand, low_sand=low_sand, stream=stream, H=H, r=r)


def _run_sand(g, s, t0, t1, frac0=1.0, frac1=0.0):
    """the top sand drains from frac0 to frac1 of its fill between t0 and t1; the low pile grows to match"""
    H, r = g["H"], g["r"]
    for t, f in ((0.0, frac0), (t0, frac0), (t1, frac1), (1.0, frac1)):
        g["top_sand"].scale = (r * 0.88 * (0.4 + 0.6 * f), r * 0.88 * (0.4 + 0.6 * f), H * 0.16 * max(0.03, f)); g["top_sand"].keyframe_insert("scale", frame=D._F(s.T(t)))
        g["top_sand"].location = (0, 0, H * 0.06 + H * 0.14 * f); g["top_sand"].keyframe_insert("location", frame=D._F(s.T(t)))
        g["low_sand"].scale = (r * 0.85, r * 0.85, H * (0.04 + 0.16 * (1 - f))); g["low_sand"].keyframe_insert("scale", frame=D._F(s.T(t)))
        g["low_sand"].location = (0, 0, -H * 0.46 + H * 0.08 * (1 - f)); g["low_sand"].keyframe_insert("location", frame=D._F(s.T(t)))


def shot3():
    """a grassy sea cliff over the grey North Atlantic at dusk: two giant hourglasses on stone plinths, the one marked
    1979 and, beside it and half again as tall, the one marked NOW; he cranks the big one over on its frame and its
    sand starts to pour while the small one is already nearly out"""
    s = D.Shot(globals(), "atlantic_cliff_hourglasses"); s.sky("dusk", sun_az=-120)
    s.hero(u=0.8, height=0.3, face_v=0.62, cam_h=0.7, yaw=-30)
    FX.ground("grass", area=(-10, 10, -6, 7.0), relief=0.03)
    sea = _mat("north atlantic", "#26343E", rough=0.12)
    FX.water(area=(-80, 80, 8, 140), z=-12.0, col="#1C2C36", wave=0.7, name="north atlantic")
    rnd = random.Random(11); foam = _mat("whitecap", "#C9D3D8", rough=0.6)
    cliff = FX.ph_mat("rock_face", scale=2.0, tint="#6C6A64", name="cliff rock") if FX.have("rock_face") else _mat("cliff rock", "#6C6A64", rough=0.9)
    K.box("cliff face", (0, 7.4, -6.0), (40, 1.0, 12.2), cliff, bev=0.2)
    stone = FX.ph_mat("rock_face", scale=1.0, tint="#B4B0A6", name="plinth stone") if FX.have("rock_face") else _mat("plinth stone", "#8A8780", rough=0.85)
    # the plinths and the glasses: 1979 farther right, NOW right beside him so he can crank it
    p_old = s.at(0.18, 2.4); p_new = s.at(0.47, 2.4)
    Hn, Ho = 0.96, 0.62
    K.box("plinth 1979", (p_old.x, p_old.y, 0.12), (0.42, 0.42, 0.24), stone, bev=0.03)
    K.box("plinth now", (p_new.x, p_new.y, 0.12), (0.56, 0.56, 0.24), stone, bev=0.03)
    old = hourglass("hourglass 1979", Ho, "#C9A764"); old["root"].location = (p_old.x, p_old.y, 0.24 + Ho / 2 + 0.05)
    new = hourglass("hourglass now", Hn, "#E0B465")
    # the new glass hangs on a pivot between two uprights, upside down until he cranks it over
    piv = Vector((p_new.x, p_new.y, 0.24 + Hn / 2 + 0.16))
    wood = _mat("frame wood", "#4A2F1C", rough=0.55)
    for sx in (-1, 1):
        K.box("hourglass upright", (piv.x + sx * (new["r"] * 1.25 + 0.06), piv.y, 0.24 + (Hn + 0.14) / 2), (0.05, 0.08, Hn + 0.14), wood, bev=0.01)
        K.cyl("pivot pin", (piv.x + sx * (new["r"] * 1.25 + 0.03), piv.y, piv.z), 0.02, 0.06, _mat("pin iron", "#2A2A2C", rough=0.4, metal=0.8), rot=(0, RAD(90), 0), v=12)
    new["root"].location = piv; new["root"].rotation_mode = 'XYZ'
    # the crank: a wheel on a low post at his hand, a rod up to the pivot
    hp = s.hand_point("L", "out", 0.2)
    hub = Vector((hp.x - 0.05, hp.y - 0.05, hp.z))
    K.cyl("crank post", (hub.x, hub.y + 0.11, hub.z / 2), 0.03, hub.z, wood, v=12)
    wheel = _E("crank wheel")
    iron = _mat("crank iron red", "#8E2A20", rough=0.4, metal=0.6)
    for k in range(18):
        a0 = 2 * math.pi * k / 18; a1 = 2 * math.pi * (k + 1) / 18
        K.capsule("crank wheel rim", (0.13 * math.cos(a0), 0.02, 0.13 * math.sin(a0)), (0.13 * math.cos(a1), 0.02, 0.13 * math.sin(a1)), 0.011, iron, parent=wheel, seg=8)
    for k in range(6):
        a = 2 * math.pi * k / 6 + 0.3
        K.capsule("crank wheel spoke", (0, 0.02, 0), (0.125 * math.cos(a), 0.02, 0.125 * math.sin(a)), 0.007, iron, parent=wheel, seg=8)
    K.cyl("crank wheel hub", (0, 0.02, 0), 0.025, 0.04, iron, rot=(RAD(90), 0, 0), v=16, parent=wheel)
    K.cyl("crank arm", (0.0, -0.015, 0.03), 0.008, 0.06, _mat("crank iron", "#3A3A3D", rough=0.4, metal=0.8), v=8, parent=wheel)
    knob = K.cyl("crank knob", (0.0, -0.04, 0.06), 0.014, 0.05, _mat("knob red", "#9E2A22", rough=0.4), rot=(RAD(90), 0, 0), v=12, parent=wheel)
    wheel.location = hub + Vector((0, 0.03, 0))
    pin = piv + Vector((new["r"] * 1.25 + 0.06, 0, 0))
    rodv = pin - (hub + Vector((0.0, 0.03, 0)))
    rod = K.cyl("drive rod", tuple((hub + Vector((0, 0.03, 0)) + pin) / 2), 0.012, rodv.length, _mat("crank iron", "#3A3A3D", rough=0.4, metal=0.8), v=8)
    rod.rotation_mode = 'QUATERNION'; rod.rotation_quaternion = rodv.to_track_quat('Z', 'Y')
    t0c, t1c = 0.16, 0.5
    wheel.rotation_mode = 'XYZ'
    _key(wheel, "rotation_euler", [(0.0, (0, 0, 0)), (t0c, (0, 0, 0)), (t1c, (0, RAD(360), 0)), (1.0, (0, RAD(360), 0))], s)
    _key(new["root"], "rotation_euler", [(0.0, (RAD(180), 0, 0)), (t0c, (RAD(180), 0, 0)), (t1c, (0, 0, 0)), (1.0, (0, 0, 0))], s)
    # his hand rides the knob round
    def on_knob(t):
        return knob.matrix_world @ Vector((0, 0, 0))
    s.data.reach("L", lambda t: knob.matrix_world @ Vector((0, -0.045, 0)), s.T(t0c - 0.1), s.T(t1c + 0.04), back=0.3)
    _run_sand(old, s, 0.0, 0.9, 0.35, 0.08)
    _run_sand(new, s, t1c + 0.02, 1.0, 1.0, 0.6)
    _key(new["stream"], "scale", [(0.0, (0.001, 0.001, 0.001)), (t1c, (0.001, 0.001, 0.001)), (t1c + 0.02, (1, 1, 1)), (1.0, (1, 1, 1))], s)
    _label("label 1979", "1979", (p_old.x, p_old.y - 0.215, 0.12), 0.1, 0)
    _label("label now", "NOW", (p_new.x, p_new.y - 0.285, 0.12), 0.11, 0)
    s.act([(0.02, "look", knob), (0.05, "face", "determined"), (t1c + 0.04, "look", new["top_sand"]), (0.5, "face", "surprised"), (0.62, "turn", -5, 0.9), (0.66, "look", old["top_sand"]), (0.82, "look", "lens"), (0.85, "face", "worried")])
    s.happens("on a sea cliff over the grey North Atlantic at dusk he cranks a giant hourglass marked NOW over on its frame and its sand starts to pour, beside a smaller hourglass marked 1979; the NOW glass is half again as tall", _meshes(new["root"]) + _meshes(old["root"]), t0c, 0.95, moves=_meshes(new["root"]) + [wheel] + _meshes(wheel))
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """a golden prairie ridge at sunset: he flies a kite on a line from a reel in his hand; above, a high band of
    cloud streams one way and a lower band the other, and between them the cloud curls over in a row of breaking
    waves; the kite is caught where they meet, ripped side to side, and the line yanks him forward a step"""
    s = D.Shot(globals(), "sunset_prairie_kite_shear"); s.sky("sunset", sun_az=-140)
    s.hero(u=0.6, height=0.3, face_v=0.66, cam_h=0.55, yaw=-22)
    FX.ground("grass", area=(-16, 16, -6, 40), relief=0.05)
    rnd = random.Random(5); straw = _mat("prairie grass", "#C9A55A", rough=0.8)
    for k in range(900):
        u = rnd.uniform(-0.4, 1.4); d = rnd.uniform(0.8, 14.0)
        if 0.42 < u < 0.78 and d < 2.2: continue
        p = s.at(u, d); h = rnd.uniform(0.1, 0.22)
        g = K.cyl("prairie grass", (p.x, p.y, h / 2), 0.004, h, straw, v=4); g.rotation_euler = (rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), 0)
    # the two winds, made visible: a tall mast on the ridge with two windsocks, the high one streaming right and the
    # low one streaming left; when the shear hardens both stand out stiff and thrash, and the kite between them is torn
    mast_p = s.at(0.22, 7.5)
    K.cyl("windsock mast", (mast_p.x, mast_p.y, 2.6), 0.04, 5.2, _mat("mast steel", "#9AA0A6", rough=0.35, metal=0.9), v=12)
    for zz in (1.2, 3.4): K.cyl("mast collar", (mast_p.x, mast_p.y, zz), 0.05, 0.06, _mat("mast collar", "#4A4F55", rough=0.4, metal=0.8), v=12)
    red_s = _mat("sock orange", "#E8562A", rough=0.6); white_s = _mat("sock white", "#F2EFE8", rough=0.6); blue_s = _mat("sock blue", "#2F5FB8", rough=0.6)
    socks = []
    for k, (zz, sgn) in enumerate(((5.0, 1), (2.9, -1))):
        sk = _E(f"windsock {k}")
        K.cyl(f"windsock {k} hoop", (0, 0, 0), 0.2, 0.03, _mat("hoop steel", "#B8BEC4", rough=0.3, metal=1.0), rot=(0, RAD(90), 0), v=24, parent=sk)
        for j in range(5):
            r0 = 0.2 - 0.025 * j; r1 = 0.2 - 0.025 * (j + 1)
            bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r0, radius2=r1, depth=0.24, location=(0.12 + 0.24 * j, 0, 0), rotation=(0, RAD(90), 0))
            o = bpy.context.active_object; o.name = f"windsock {k} band"; o.data.materials.append((red_s if k == 0 else blue_s) if j % 2 == 0 else white_s); o.parent = sk
        sk.location = (mast_p.x + sgn * 0.05, mast_p.y, zz); sk.scale = (1.5, 1.5, 1.5); sk.rotation_mode = 'XYZ'
        for f in range(1, s.NF + 1):
            tt = (f - 1) / D.FPS; u = tt / max(1e-6, s.T(1.0))
            kk = 0.0 if u < 0.36 else min(1.0, (u - 0.36) / 0.08)
            droop = RAD(30) * (1 - kk) + RAD(4) * kk
            flap = (RAD(6) + RAD(16) * kk) * math.sin(tt * (5 + 9 * kk) + k)
            sk.rotation_euler = (0, droop if sgn > 0 else -droop, (0 if sgn > 0 else math.pi) + flap); sk.keyframe_insert("rotation_euler", frame=f)
        socks.append(sk)
    curls = socks
    # the kite and its line
    kite = _E("kite")
    red = _mat("kite red", "#C8362E", rough=0.5); yel = _mat("kite yellow", "#F0C23A", rough=0.5)
    verts = [(0, 0, 0.45), (0.3, 0, 0.05), (0, 0, -0.55), (-0.3, 0, 0.05)]
    me = bpy.data.meshes.new("kite sail"); me.from_pydata(verts, [], [(0, 1, 2, 3)]); me.update(); me.materials.append(red)
    sail = bpy.data.objects.new("kite sail", me); bpy.context.collection.objects.link(sail); sail.parent = kite
    sm = sail.modifiers.new("thick", "SOLIDIFY"); sm.thickness = 0.02
    K.box("kite spar", (0, -0.012, -0.05), (0.02, 0.01, 1.0), _mat("spar", "#3A2A1C"), bev=0.0, parent=kite)
    K.box("kite spar", (0, -0.012, 0.05), (0.6, 0.01, 0.02), _mat("spar", "#3A2A1C"), bev=0.0, parent=kite)
    for j in range(5): K.box("kite tail bow", (0.03 * math.sin(j), 0, -0.6 - 0.16 * j), (0.08, 0.01, 0.03), yel, bev=0.004, parent=kite)
    kite.scale = (1.6, 1.6, 1.6); kite.rotation_mode = 'XYZ'
    base = s.at(0.4, 6.5) + Vector((0, 0, 3.9))
    t_rip = 0.36
    reel = _E("kite reel")
    K.cyl("reel drum", (0, 0, 0), 0.05, 0.05, _mat("reel wood", "#B7853F", rough=0.5), rot=(0, RAD(90), 0), v=24, parent=reel)
    K.cyl("reel line", (0, 0, 0), 0.052, 0.03, _mat("kite string", "#F3EFE6", rough=0.6), rot=(0, RAD(90), 0), v=24, parent=reel)
    hp0 = s.hand_point("R", "out", 0.0); hp1 = s.hand_point("R", "out", 0.5)
    s.act([(0.02, "look", base), (0.05, "face", "determined"), (t_rip + 0.03, "face", "surprised"), (t_rip + 0.1, "turn", -45, 1.2), (0.6, "face", "alarmed"), (0.86, "look", "lens"), (0.88, "face", "determined")])
    s.handle(reel, [(0.0, hp0), (t_rip, hp0), (t_rip + 0.2, s.hand_point("R", "out", t_rip + 0.2)), (1.0, s.hand_point("R", "out", 1.0))], side="R", back=None, both=False, lead=0.3)
    s.touch = ("kite line:reel drum", "kite line:reel line")
    rr = random.Random(9); line = None
    pts = []
    for f in range(1, s.NF + 1):
        tt = (f - 1) / D.FPS; u = tt / max(1e-6, s.T(1.0))
        k = 0.0 if u < t_rip else min(1.0, (u - t_rip) / 0.08)
        off = Vector((math.sin(tt * 5.0) * 0.15 + k * (1.4 * math.sin(tt * 7.3) + 0.6 * math.sin(tt * 13.1)), 0, math.sin(tt * 3.1) * 0.1 + k * (0.9 * math.sin(tt * 9.7) - 0.3)))
        kite.location = base + off; kite.keyframe_insert("location", frame=f)
        kite.rotation_euler = (0, k * RAD(45) * math.sin(tt * 11.0) + RAD(8) * math.sin(tt * 4.0), RAD(-15)); kite.keyframe_insert("rotation_euler", frame=f)
    s._caused = getattr(s, "_caused", set()) | {kite.name}
    # the line: one thin rod from the reel to the kite every frame
    ln = K.cyl("kite line", (0, 0, 0), 0.0025, 1.0, _mat("kite string", "#F3EFE6", rough=0.6), v=6)
    ln.rotation_mode = 'QUATERNION'
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); bpy.context.view_layer.update()
        a = reel.matrix_world.translation.copy(); b = kite.matrix_world @ Vector((0, 0, 0.05)); v = b - a
        ln.location = (a + b) / 2; ln.scale = (1, 1, v.length); ln.rotation_quaternion = v.to_track_quat('Z', 'Y')
        for path in ("location", "scale", "rotation_quaternion"): ln.keyframe_insert(path, frame=f)
    s.sc.frame_set(1)
    s._caused = s._caused | {ln.name}
    s.happens("on a prairie ridge at sunset he flies a kite beside a tall mast whose high windsock streams one way and low windsock the other; when the two winds harden the socks thrash, the kite between them is ripped side to side and the line yanks him forward", _meshes(kite) + [ln] + [x for c in curls for x in _meshes(c)], t_rip, 0.95, moves=_meshes(kite) + [ln])
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a sunny cabin at dawn, the seatbelt sign dark: he does the safety demo, clicking a seatbelt shut in his hands; the jolt hits, the buckled man stays put, and the unbuckled man across the aisle is thrown up out of
    his seat"""
    h = 1.6; OX, OY = 0.0, 0.25                 # the cabin is built round the aisle; he stands just off its middle, by the near seat
    x0, x1, y0, y1 = -1.05 + OX, 1.05 + OX, -2.6, 5.5
    s = D.Shot(globals(), "dawn_window_row_seatbelt")
    s.room(floor="dirty_carpet", wall="white_plaster_02", tint="#EEE6D8", w=(x0, x1), d=(y0, y1), h=h, window=None, sky="dawn", sun_az=-110, lamp=120.0, trim="#C9BBA4", floor_tile=1.0)
    s.hero(u=0.3, height=0.34, face_v=0.56, cam_h=0.72, yaw=-20)
    cloth = FX.ph_mat("denim_fabric", scale=0.5, tint="#7C5A3A", name="seat cloth tan")
    plastic = _mat("cabin plastic", "#ECE7DE", rough=0.45); lit = _mat("cabin window dawn", "#FFD9A8", rough=0.3, emit=5.0)
    for sx in (-1, 1):
        K.box("overhead bin", (OX + sx * 0.81, (y0 + y1) / 2, h - 0.24), (0.46, y1 - y0, 0.34), plastic, bev=0.03)
        y = y0 + 0.4
        while y < y1: K.sph("cabin window", (OX + sx * 1.045, y, 0.86), 0.11, lit, scale=(0.12, 0.8, 1.15)); y += 0.66
    rows = [0.55 + OY + 0.66 * k for k in range(5)]
    for yy in rows:
        for sx in (-1, 1):
            for k in (0, 1):
                seat("seat", (OX + sx * (0.42 + 0.34 * k), yy, 0), cloth)
    sgn_p = Vector((OX + 0.25, rows[0] + 0.1, h - 0.14))
    K.box("seatbelt sign", tuple(sgn_p), (0.5, 0.05, 0.12), _mat("sign housing", "#2A2C30", rough=0.4), bev=0.01)
    lit_txt = K.text("seatbelt sign words", "FASTEN SEAT BELT", (sgn_p.x, sgn_p.y - 0.03, sgn_p.z - 0.022), 0.045, (RAD(90), 0, 0), _mat("sign amber", "#FFB43C", rough=0.4, emit=6.0), extrude=0.002)
    s.appear(lit_txt, 0.52)
    s.glow(sgn_p + Vector((0, -0.1, -0.05)), power=3.0, col=(1.0, 0.75, 0.35), keys=[(0.0, 0.0), (0.51, 0.0), (0.53, 1.0), (1.0, 1.0)], r=0.05, name="seatbelt sign light")
    near = sitter("buckled passenger", "#3E6E8C"); near.location = (OX + 0.76, rows[0] - 0.05, 0.39)
    far = sitter("unbuckled passenger", "#9C4A3A", skin="#8A5C40"); far.location = (OX + 0.42, rows[0] - 0.05, 0.39)
    belt = _mat("seatbelt webbing", "#46628F", rough=0.8); buckle = _mat("buckle steel", "#C9CDD2", rough=0.25, metal=1.0)
    for sx in (-1, 1): K.box("belt across lap", (near.location.x + sx * 0.11, near.location.y - 0.12, 0.5), (0.12, 0.03, 0.02), belt, bev=0.004)
    K.box("lap buckle", (near.location.x, near.location.y - 0.13, 0.505), (0.06, 0.02, 0.04), buckle, bev=0.006)
    # the safety demo: a belt in his two hands, the tongue in his right, the buckle in his left; he clicks them together
    halfR = _E("demo belt tongue half"); K.box("demo strap R", (0.07, 0, 0), (0.12, 0.012, 0.035), belt, bev=0.004, parent=halfR)
    K.box("demo strap R hang", (0.125, 0, -0.1), (0.035, 0.012, 0.2), belt, bev=0.004, parent=halfR)
    tongue = K.box("demo tongue", (-0.01, 0, 0), (0.05, 0.01, 0.03), buckle, bev=0.004, parent=halfR)
    halfL = _E("demo belt buckle half"); K.box("demo strap L", (-0.07, 0, 0), (0.12, 0.012, 0.035), belt, bev=0.004, parent=halfL)
    bk = K.box("demo buckle", (0.03, 0, 0), (0.08, 0.02, 0.05), buckle, bev=0.008, parent=halfL)
    K.box("demo strap L hang", (-0.125, 0, -0.1), (0.035, 0.012, 0.2), belt, bev=0.004, parent=halfL)
    t_click = 0.26
    s.act([(0.72, "turn", -40, 0.8)])
    rS = s.hand_point("R", "show", 0.0); lS = s.hand_point("L", "show", 0.0)
    mid = rS * 0.62 + lS * 0.38 + Vector((0, -0.02, 0.02))
    rC = mid + Vector((0.06, 0, 0)); lC = mid + Vector((-0.06, 0, 0))
    s.handle(halfR, [(0.0, rS), (0.1, rS), (t_click, rC), (0.44, rC), (0.56, rS), (1.0, s.hand_point("R", "show", 1.0))], side="R", back=None, both=False, lead=0.3)
    s.handle(halfL, [(0.0, lS), (0.1, lS), (t_click, lC), (0.44, lC), (0.56, lS), (1.0, s.hand_point("L", "show", 1.0))], side="L", back=None, both=False, lead=0.3)
    s.flash(mid, t_click, power=20.0, col=(1.0, 1.0, 0.95), dur=0.12, r=0.03, name="buckle click")
    t_jolt = 0.52
    s.shake(t_jolt, amp=0.05, dur=0.45)
    a = far.location.copy(); top = a + Vector((-0.08, -0.01, 0.18))
    s.move(far, [(0.0, a, (0, 0, 0)), (t_jolt, a, (0, 0, 0)), (t_jolt + 0.08, top, (-6, 6, 0)), (t_jolt + 0.12, top + Vector((0, 0, 0.02)), (0, 0, 0))], ease=False, by="machine")
    s.fall(far, top + Vector((0, 0, 0.02)), a, t_jolt + 0.13, t_jolt + 0.22, spin=(0, 0, 0), bounce=0.08)
    s.act([(0.02, "look", bk), (0.05, "face", "pleased"), (t_click + 0.04, "look", "lens"), (0.4, "face", "happy"), (t_jolt + 0.01, "whoa"), (t_jolt + 0.05, "look", far), (t_jolt + 0.06, "face", "alarmed"), (0.8, "look", "lens"), (0.84, "face", "wry")])
    s.happens("in a sunny airliner cabin at dawn he does the safety demo, clicking a seatbelt shut in his hands; then the jolt hits and the FASTEN SEAT BELT sign comes on: the buckled man at the window stays in his seat, and the unbuckled man beside him is thrown up out of his seat", _meshes(far) + _meshes(near) + _meshes(halfR) + _meshes(halfL), t_click, 0.85, moves=_meshes(far))
    return s.done()



SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
