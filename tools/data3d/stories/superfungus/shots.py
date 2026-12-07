"""why a fungus medicine can't kill is spreading (Candida auris: CDC, 8,780 US clinical cases in 2025, up every
year since the first in 2016; it persists on surfaces for months and some common disinfectants don't kill it; Johns
Hopkins, 2019: it may have adapted to heat in warming wetlands, beating the body heat that keeps most fungi out):
a daily-pipeline GROUNDED explainer staged with store/director.py. The microbe is drawn the channel's way, scaled up:
a lumpy purple crust a viewer can watch creep. Five built places, one locked lens each: in a dim ward at night it
creeps along a bed rail toward his hand; in a lab at dusk he starts the pump and a glass column for each year fills,
2025 towering over 2016; in a tiled cleaning room he scrubs a rail and the crust grows back behind his cloth; in a hot
swamp at sunset he turns up a heat lamp and the ordinary mould shrivels while this one spreads; in a sunny nursing
home sunroom he wipes the armrest with the right cleaner and the crust is gone."""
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


def _bump(s, t, up=0.05, dur=0.22):
    """the floor drops out from under him: his whole body lifts `up` metres and lands again (a stagger with a course)"""
    d = s.data; arm = d.arm
    for tt, z in ((t, 0.0), (t + dur * 0.4, up), (t + dur, 0.0), (t + dur + 0.08, -0.012), (t + dur + 0.2, 0.0)):
        F = D._F(s.T(tt)); s.sc.frame_set(F); bpy.context.view_layer.update()
        arm.location = (arm.location.x, arm.location.y, z); arm.keyframe_insert("location", frame=F)
    s.sc.frame_set(1)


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



PURPLE = "#8A4BA8"


def crust_mat(): return _mat("candida crust", PURPLE, rough=0.55, emit=0.35)


def crust(name, pts, times, s, r=0.02, grow=0.05, seed=1, m=None):
    """a lumpy crust of blobs at pts, each arriving (growing from nothing) at its share of the shot in times"""
    rnd = random.Random(seed); m = m or crust_mat(); out = []
    for k, (p, t) in enumerate(zip(pts, times)):
        rr = r * rnd.uniform(0.7, 1.25)
        b = K.sph(f"{name} {k}", tuple(p), rr, m, scale=(1.0, 1.0, rnd.uniform(0.55, 0.8)), seg=12, ring=8)
        full = tuple(b.scale)
        _key(b, "scale", [(0.0, (0.001, 0.001, 0.001)), (max(0.0, t), (0.001, 0.001, 0.001)), (min(1.0, t + grow), full)], s)
        b["full"] = full; out.append(b)
    return out


def _gone(blobs, times, s, dur=0.04):
    for b, t in zip(blobs, times):
        full = tuple(b["full"]); _key(b, "scale", [(t, full), (t + dur, (0.001, 0.001, 0.001))], s)


def _back(blobs, times, s, dur=0.06):
    for b, t in zip(blobs, times):
        full = tuple(b["full"]); _key(b, "scale", [(t, (0.001, 0.001, 0.001)), (t + dur, full)], s)


def hospital_bed(name, loc, rail_z, yaw=0.0):
    """a ward bed: frame, mattress, sheet, pillow, a steel side rail along its near (-y) side at rail_z. Returns
    (root, rail_y_local)"""
    root = _E(name); steel = _mat("bed steel", "#C3C8CC", rough=0.3, metal=1.0)
    for x in (-0.95, 0.95):
        for y in (-0.42, 0.42): K.cyl(name + " leg", (x, y, 0.2), 0.025, 0.4, steel, v=12, parent=root)
    K.box(name + " frame", (0, 0, 0.42), (2.0, 0.9, 0.06), steel, bev=0.01, parent=root)
    K.box(name + " mattress", (0, 0, 0.52), (1.96, 0.86, 0.14), _mat("mattress blue", "#8FB4CE", rough=0.7), bev=0.04, parent=root)
    K.box(name + " sheet", (0.25, 0, 0.6), (1.4, 0.9, 0.04), _mat("sheet white", "#EEF1F2", rough=0.8), bev=0.02, parent=root)
    K.box(name + " pillow", (-0.75, 0.0, 0.64), (0.34, 0.6, 0.1), _mat("pillow white", "#F4F4F2", rough=0.8), bev=0.04, parent=root)
    K.box(name + " headboard", (-1.02, 0, 0.75), (0.05, 0.9, 0.55), _mat("headboard", "#D9DEE2", rough=0.5), bev=0.02, parent=root)
    ry = -0.5
    K.cyl(name + " rail", (0, ry, rail_z), 0.016, 1.3, steel, rot=(0, math.radians(90), 0), v=16, parent=root)
    for x in (-0.6, 0.0, 0.6): K.cyl(name + " rail post", (x, ry, (rail_z + 0.45) / 2), 0.012, rail_z - 0.45, steel, v=10, parent=root)
    root.location = loc; root.rotation_euler = (0, 0, math.radians(yaw))
    return root, ry


# ======================================================================================================= shot 1
def shot1():
    """a dim ward at night: he reaches for the bed rail beside him, and a purple crust creeps along it from the far end
    toward his hand; he snatches the hand back and turns to us"""
    h = 1.7
    s = D.Shot(globals(), "night_ward_bed_rail")
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#B9CBC4", w=(-1.4, 2.6), d=(-2.6, 3.4), h=h, window=(0.2, 1.4), sky="night", sun_az=160, lamp=40.0, trim="#8FA39C", floor_tile=1.0)
    s.hero(u=0.32, height=0.42, face_v=0.55, cam_h=0.7, yaw=24)
    hp = s.hand_point("R", "out", 0.2)
    rail_z = hp.z
    bed, ry = hospital_bed("ward bed", (hp.x + 0.57, hp.y + 0.05, 0), rail_z, yaw=-90)     # its length runs away from us at his right
    bpy.context.view_layer.update()
    a = bed.matrix_world @ Vector((-0.6, ry, rail_z)); b = bed.matrix_world @ Vector((0.6, ry, rail_z))
    # the monitor and a drip stand behind the bed, a second bed far off in the dark
    mon = _mat("monitor glow", "#2FD27A", rough=0.3, emit=3.0)
    K.box("bedside monitor", (hp.x + 1.25, hp.y + 2.0, 1.05), (0.34, 0.06, 0.26), _mat("monitor case", "#2A2E33", rough=0.4), bev=0.02)
    K.box("monitor trace", (hp.x + 1.25, hp.y + 1.965, 1.05), (0.28, 0.005, 0.02), mon, bev=0.0)
    K.cyl("drip stand", (hp.x + 1.25, hp.y + 1.3, 0.8), 0.012, 1.6, _mat("bed steel", "#C3C8CC", rough=0.3, metal=1.0), v=10)
    K.box("drip bag", (hp.x + 1.25, hp.y + 1.27, 1.45), (0.1, 0.03, 0.16), _mat("drip bag", "#DDEBF0", rough=0.2), bev=0.02)
    hospital_bed("far bed", (hp.x - 0.9, hp.y + 2.8, 0), 0.62, yaw=-90)
    # the crust: from the far end of the rail toward the near end where his hand is
    n = 22; pts = []; ts = []
    for k in range(n):
        f = k / (n - 1); p = a.lerp(b, f * 0.97)
        pts.append(p + Vector((0, -0.005, 0.012))); ts.append(0.06 + 0.5 * f)
    blobs = crust("crust on rail", pts, ts, s, r=0.034, seed=3)
    for k in range(26):                                   # and over the mattress's near edge, the whole length
        f = k / 25; p = a.lerp(b, -0.15 + f * 1.05) + Vector((0.1 + 0.05 * math.sin(k * 1.7), 0, 0.17))
        blobs += crust(f"crust on sheet {k}", [p], [0.06 + 0.44 * f], s, r=0.055, seed=10 + k)
    near = a.lerp(b, (a.y - hp.y) / (a.y - b.y)) + Vector((0, 0, 0.06))
    s.touch = ("crust on:crust on", "crust on rail:ward bed", "crust on sheet:ward bed")
    s.data.reach("R", lambda t: near, s.T(0.06), s.T(0.42), back=0.35)
    s.glow(near + Vector((0, -0.05, 0.1)), power=2.0, col=(0.7, 0.4, 1.0), keys=[(0.0, 0.0), (0.3, 0.0), (0.5, 1.0), (1.0, 1.0)], r=0.06, name="crust glow")
    s.act([(0.02, "look", near), (0.05, "face", "neutral"), (0.38, "face", "alarmed"), (0.5, "turn", -5, 0.8), (0.72, "look", "lens"), (0.76, "face", "worried")])
    s.happens("in a dim hospital ward at night he reaches for the bed rail, and a purple crust of fungus creeps along the rail toward his hand; he snatches it back", blobs, 0.08, 0.6, moves=blobs)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a white lab at dusk, a city in the window: he presses the pump button on the bench and a row of glass columns,
    one a year from 2016 to 2025, fills with the purple culture one after another, the last towering over him"""
    s = D.Shot(globals(), "window_lab_culture_columns")
    s.room(floor="concrete_floor_02", wall="white_rough_plaster", tint="#F2F4F5", w=(-1.6, 3.4), d=(-2.6, 3.0), h=2.4, window=(-1.0, 0.6), sky="dusk", sun_az=-150, lamp=150.0, trim="#C9CED2", floor_tile=1.0)
    s.hero(u=0.25, height=0.4, face_v=0.56, cam_h=0.75, yaw=48)
    s.act([(0.78, "turn", 15, 1.0)])                      # at the end he turns from the columns to us
    hp = s.hand_point("R", "out", 0.0)
    # the pump's hand controller: a yellow pendant on a cable to the manifold, a big red button on its face
    pend = _E("pump pendant")
    K.box("pendant case", (0.0, 0, 0.06), (0.07, 0.05, 0.13), _mat("pendant yellow", "#E8B92E", rough=0.45), bev=0.012, parent=pend)
    btn = K.cyl("pump button", (0.0, -0.028, 0.09), 0.02, 0.012, _mat("button red", "#D2332B", rough=0.35, emit=0.0), rot=(math.radians(90), 0, 0), v=20, parent=pend)
    em = btn.data.materials[0].node_tree.nodes.get("Principled BSDF")
    if em and "Emission Strength" in em.inputs:
        for t, v in ((0.0, 0.0), (0.19, 0.0), (0.21, 6.0), (1.0, 6.0)):
            em.inputs["Emission Strength"].default_value = v; em.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    if em and "Emission Color" in em.inputs: em.inputs["Emission Color"].default_value = (1.0, 0.2, 0.1, 1.0)
    glass = _mat("column glass", "#DDEBF2", rough=0.05); glass.blend_method = 'BLEND'
    bs = glass.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Alpha"].default_value = 0.12
        if "Transmission Weight" in bs.inputs: bs.inputs["Transmission Weight"].default_value = 0.0
    culture = _mat("culture purple", PURPLE, rough=0.35, emit=1.2)
    heights = [0.03, 0.06, 0.1, 0.18, 0.3, 0.45, 0.72, 0.98, 1.3, 1.6]   # shares of the 2025 column (CDC counts, rounded to the eye)
    H = 1.5; fills = []; x0 = hp.x + 0.14
    for k, hh in enumerate(heights):
        x = x0 + 0.088 * k; y = hp.y + 0.6
        K.cyl("column glass", (x, y, 0.06 + H / 2), 0.04, H, glass, v=24)
        K.cyl("column base", (x, y, 0.03), 0.044, 0.06, _mat("column base", "#3A3F45", rough=0.4, metal=0.6), v=24)
        K.cyl("column cap", (x, y, 0.06 + H), 0.043, 0.03, _mat("column base", "#3A3F45", rough=0.4, metal=0.6), v=24)
        rise = _E(f"column rise {k}")
        K.cyl(f"column culture {k}", (0, 0, 0.5), 0.034, 1.0, culture, v=24, parent=rise)
        rise.location = (x, y, 0.06)
        t0 = 0.24 + 0.045 * k; t1 = t0 + 0.08
        _key(rise, "scale", [(0.0, (1, 1, 0.001)), (t0, (1, 1, 0.001)), (t1, (1, 1, H * hh / 1.6)), (1.0, (1, 1, H * hh / 1.6))], s)
        fills.append(rise)
        K.box("feed pipe", (x, y - 0.12, 0.05), (0.03, 0.16, 0.03), _mat("pipe grey", "#8A9096", rough=0.35, metal=0.8), bev=0.005)
    K.box("feed manifold", (x0 + 0.4, hp.y + 0.46, 0.05), (0.9, 0.04, 0.04), _mat("pipe grey", "#8A9096", rough=0.35, metal=0.8), bev=0.005)
    _label("label 2016", "2016", (x0, hp.y + 0.53, 0.16), 0.03, 0)
    _label("label 2025", "2025", (x0 + 0.79, hp.y + 0.53, 0.16), 0.03, 0)
    s.handle(pend, [(0.0, "out"), (0.16, (0.4, 0.7, 0.2)), (0.3, "out"), (1.0, "out")], side="R", back=None, both=False, lead=0.6)     # he lifts it and thumbs the button
    s.act([(0.02, "look", pend), (0.05, "face", "determined"), (0.3, "look", fills[5]), (0.6, "look", fills[9]), (0.62, "face", "surprised"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("in a white lab at dusk he presses the pump button and a row of glass columns, one a year from 2016 to 2025, fills with purple culture one after another, each taller than the last, the 2025 one towering over him", [x for r in fills for x in r.children], 0.2, 0.7, moves=[x for r in fills for x in r.children])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a green-tiled cleaning room under strip lights: the steel grab rail beside him is crusted purple; he scrubs it
    clean with a cloth, and behind the cloth the crust grows right back"""
    s = D.Shot(globals(), "green_tiled_sluice_room")
    s.room(floor="concrete_floor_worn_001", wall="white_plaster_02", tint="#9FC7B4", w=(-1.3, 2.2), d=(-2.6, 1.6), h=2.0, window=None, sky="day", sun_az=-150, lamp=170.0, trim="#5E8A78", floor_tile=1.0)
    s.hero(u=0.3, height=0.44, face_v=0.55, cam_h=0.65, yaw=30)
    tile = _mat("tile grout", "#7FA898", rough=0.5)
    for k in range(12): K.box("tile line", (-1.3 + 0.3 * k, 1.595, 1.0), (0.008, 0.005, 2.0), tile, bev=0.0)
    for k in range(7): K.box("tile line", (0.45, 1.595, 0.3 * k), (3.5, 0.005, 0.008), tile, bev=0.0)
    hp = s.hand_point("R", "out", 0.1)
    steel = _mat("rail steel", "#C6CBCF", rough=0.25, metal=1.0)
    q0 = hp + Vector((0, 0, -0.05)); q1 = hp.lerp(s.hand_point("R", "show", 0.1), 0.6) + Vector((0, 0, -0.05)); q1.z = q0.z
    dv = (q1 - q0).normalized()
    a = q1 - dv * 0.06 - Vector((0, 0, 0.095)); b = q0 - dv * 0.5 - Vector((0, 0, 0.095))      # out past his reach, away from him
    v = b - a
    rail = K.cyl("grab rail", tuple((a + b) / 2), 0.016, v.length, steel, v=16)
    rail.rotation_mode = 'QUATERNION'; rail.rotation_quaternion = v.to_track_quat('Z', 'Y')
    K.cyl("rail post", (b.x, b.y, b.z / 2), 0.014, b.z, steel, v=12)
    K.box("sluice sink", (hp.x + 0.9, 1.25, 0.45), (0.8, 0.6, 0.9), _mat("sink steel", "#B9BEC2", rough=0.3, metal=1.0), bev=0.02)
    K.box("shelf", (hp.x + 0.9, 1.45, 1.3), (0.8, 0.25, 0.03), steel, bev=0.005)
    for k, c in enumerate(("#2F7FD0", "#E6D24A", "#D0402F")):
        K.cyl("cleaner bottle", (hp.x + 0.65 + 0.2 * k, 1.45, 1.42), 0.04, 0.2, _mat(f"bottle {c}", c, rough=0.3), v=16)
    n = 16; pts = [a.lerp(b, 0.08 + 0.84 * k / (n - 1)) + Vector((0, -0.006, 0.03)) for k in range(n)]
    blobs = crust("crust on grab rail", pts, [0.0] * n, s, r=0.026, seed=5, grow=0.01)
    cloth = _E("cleaning cloth")
    K.box("cloth", (0, 0, 0.025), (0.1, 0.07, 0.04), _mat("cloth blue", "#3A7BC8", rough=0.9), bev=0.01, parent=cloth)
    p0 = q0 + Vector((0, 0, 0.0)); p1 = q1
    t_a, t_b = 0.2, 0.44
    up = s.hand_point("R", "out", 0.0) + Vector((0, 0, 0.08))
    cloth.location = p0
    p0 = p0 + Vector((0, 0, -0.012)); p1 = p1 + Vector((0, 0, -0.012)); cloth.location = p0
    s.handle(cloth, [(0.13, p0), (0.2, p0), (t_b, p1), (0.5, p0.lerp(p1, 0.5))], side="R", back=1.2, both=False, lead=0.9)     # he picks it up off the rail, scrubs, and leaves it there
    L = (b - a).length; fq0 = (q0 - a).dot((b - a).normalized()) / L; fq1 = (q1 - a).dot((b - a).normalized()) / L
    fk = [0.08 + 0.84 * k / (n - 1) for k in range(n)]
    under = [k for k in range(n) if min(fq0, fq1) - 0.02 <= fk[k] <= max(fq0, fq1) + 0.02]        # the stretch his cloth covers
    wipe = [t_a + (t_b - t_a) * (fq0 - fk[k]) / (fq0 - fq1) for k in under]
    _gone([blobs[k] for k in under], wipe, s)
    _back([blobs[k] for k in under], [w + 0.14 + 0.012 * j for j, w in enumerate(wipe)], s, dur=0.08)
    s.touch = ("cloth:crust on", "crust on:crust on", "crust on grab rail:grab rail", "cloth:grab rail")
    s.act([(0.02, "look", cloth), (0.05, "face", "determined"), (0.72, "turn", 0, 0.8), (0.58, "look", blobs[3]), (0.6, "face", "angry"), (0.84, "look", "lens"), (0.86, "face", "sad")])
    s.happens("in a green-tiled cleaning room he scrubs a purple fungus crust off a steel grab rail with a cloth, and right behind the cloth the crust grows back", blobs, t_a, 0.8, moves=blobs)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """a hot mangrove swamp at sunset: on a fallen log beside him an ordinary green mould and the purple crust sit side
    by side under a heat lamp; he turns the lamp's dial up, the lamp glows orange, the green mould shrivels black and
    the purple crust spreads over the whole log"""
    s = D.Shot(globals(), "sunset_mangrove_heat_lamp"); s.sky("sunset", sun_az=-120)
    s.hero(u=0.3, height=0.42, face_v=0.57, cam_h=0.6, yaw=26)
    s.ground("mud", area=(-8, 8, -4, 2.8))
    FX.water(area=(-60, 60, 2.6, 80), z=0.02, col="#3E4A2E", wave=0.15, name="swamp water")
    rnd = random.Random(4); bark = _mat("mangrove bark", "#4A3A2C", rough=0.85); leaf = _mat("mangrove leaf", "#3F5A2A", rough=0.7)
    for k in range(18):
        x = rnd.uniform(-6, 7); y = rnd.uniform(3.5, 14); hh = rnd.uniform(2.2, 4.5)
        K.cyl("mangrove trunk", (x, y, hh / 2), 0.08, hh, bark, v=10)
        for j in range(5):
            ang = 2 * math.pi * j / 5 + rnd.uniform(-0.3, 0.3); rx, ry_ = math.cos(ang) * 0.5, math.sin(ang) * 0.5
            K.capsule("mangrove root", (x, y, 0.6), (x + rx, y + ry_, -0.05), 0.03, bark, seg=8)
        K.sph("mangrove crown", (x, y, hh + 0.3), 1.0, leaf, scale=(1.4, 1.2, 0.8), seg=16, ring=10)
    hp = s.hand_point("R", "out", 0.1)
    log_z = hp.z - 0.2
    lg = K.cyl("fallen log", (hp.x + 0.5, hp.y - 0.1, log_z / 2 + 0.06), log_z / 2 + 0.06, 0.9, bark, rot=(0, math.radians(90), math.radians(15)), v=20)
    top = Vector((hp.x + 0.5, hp.y - 0.1, log_z + 0.12))
    lamp_p = top + Vector((0.05, 0.25, 0.0))
    steel = _mat("lamp steel", "#9AA0A6", rough=0.35, metal=0.9)
    K.cyl("lamp stand", (lamp_p.x, lamp_p.y, 0.6), 0.02, 1.2, steel, v=12)
    K.capsule("lamp arm", (lamp_p.x, lamp_p.y, 1.2), (top.x, top.y + 0.05, top.z + 0.47), 0.016, steel, seg=8)
    K.cyl("lamp hood", (top.x, top.y + 0.05, top.z + 0.42), 0.12, 0.1, _mat("lamp hood", "#2A2D31", rough=0.4, metal=0.5), v=24)
    coil = K.cyl("lamp coil", (top.x, top.y + 0.05, top.z + 0.365), 0.09, 0.012, _mat("lamp coil", "#FF7A2A", rough=0.4, emit=0.0), v=24)
    em = coil.data.materials[0].node_tree.nodes.get("Principled BSDF")
    if em and "Emission Strength" in em.inputs:
        for t, v in ((0.0, 0.5), (0.22, 0.5), (0.34, 25.0), (1.0, 25.0)):
            em.inputs["Emission Strength"].default_value = v; em.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    dial_box = K.box("lamp control box", (hp.x + 0.04, hp.y + 0.08, (hp.z - 0.05) / 2), (0.14, 0.12, hp.z - 0.05), _mat("control box", "#3A3F45", rough=0.4), bev=0.01)
    dial = K.cyl("heat dial", (hp.x + 0.04, hp.y + 0.06, hp.z - 0.02), 0.04, 0.025, _mat("dial red", "#C8362E", rough=0.35), v=20)
    K.capsule("lamp cable", (hp.x + 0.04, hp.y + 0.14, 0.05), (lamp_p.x, lamp_p.y, 0.05), 0.008, _mat("cable", "#111111", rough=0.6), seg=6)
    s.press(dial, [0.2], side="R", depth=0.006, hover=0.03, lift=0.05)
    s.glow(top + Vector((0, 0.05, 0.3)), power=40.0, col=(1.0, 0.5, 0.2), keys=[(0.0, 0.0), (0.22, 0.0), (0.34, 1.0), (1.0, 1.0)], r=0.1, name="heat glow")
    # the ordinary mould: green, shrivels black; the crust: spreads along the log
    green = _mat("ordinary mould", "#6FA040", rough=0.6); dead = _mat("dead mould", "#1E1A14", rough=0.9)
    rnd2 = random.Random(8); molds = []
    ax = Vector((math.cos(math.radians(15)), math.sin(math.radians(15)), 0))
    for k in range(10):
        p = top + ax * (-0.38 + 0.03 * k) + Vector((0, rnd2.uniform(-0.04, 0.04), 0))
        m_ = K.sph(f"green mould {k}", tuple(p), 0.065, green, scale=(1, 1, 0.6), seg=12, ring=8); molds.append(m_)
        _key(m_, "scale", [(0.0, (1, 1, 0.6)), (0.32 + 0.01 * k, (1, 1, 0.6)), (0.5 + 0.01 * k, (0.35, 0.35, 0.15))], s)
    for m_ in molds: m_.data.materials.append(dead)
    pts = []; ts = []
    for k in range(24):
        f = k / 23; p = top + ax * (-0.05 + 0.45 * f) + Vector((0, random.Random(k).uniform(-0.05, 0.05), 0))
        pts.append(p); ts.append(0.0 if f < 0.15 else 0.34 + 0.3 * f)
    blobs = crust("crust on log", pts, ts, s, r=0.065, seed=7)
    s.touch = ("crust on:crust on", "crust on log:fallen log", "green mould:fallen log", "green mould:green mould", "green mould:crust on")
    s.act([(0.02, "look", dial), (0.05, "face", "determined"), (0.42, "turn", 50, 0.9), (0.38, "look", molds[3]), (0.55, "look", blobs[-1]), (0.56, "face", "surprised"), (0.84, "look", "lens"), (0.86, "face", "wry")])
    s.happens("in a hot mangrove swamp at sunset he turns a heat lamp up over a log: the ordinary green mould shrivels and dies, and the purple fungus spreads across the whole log", blobs + molds, 0.34, 0.8, moves=blobs + molds)
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a sunny nursing-home sunroom: an old woman dozes in her armchair; the armrest beside him is crusted purple; he
    sprays it with the right cleaner and wipes it, and it is gone; then he turns to us"""
    s = D.Shot(globals(), "sunny_nursing_home_sunroom")
    s.room(floor="herringbone_parquet", wall="beige_wall_001", tint="#F3E6CC", w=(-1.5, 2.6), d=(-2.6, 2.4), h=2.1, window=(-0.6, 1.8), sky="day", sun_az=-140, lamp=120.0, trim="#D9C7A6", floor_tile=1.0)
    s.hero(u=0.28, height=0.42, face_v=0.55, cam_h=0.7, yaw=26)
    hp = s.hand_point("R", "out", 0.1)
    arm_z = hp.z - 0.03
    chair = _E("armchair")
    fab = _mat("chair fabric", "#7A8F5C", rough=0.85)
    K.box("chair seat", (0, 0, arm_z - 0.17), (0.6, 0.55, 0.16), fab, bev=0.05, parent=chair)
    K.box("chair back", (0, 0.27, arm_z + 0.12), (0.6, 0.12, 0.6), fab, bev=0.05, parent=chair)
    for sx in (-1, 1): K.box("chair arm", (sx * 0.33, 0, arm_z - 0.06), (0.1, 0.55, 0.12), fab, bev=0.03, parent=chair)
    K.box("chair base", (0, 0, (arm_z - 0.25) / 2), (0.62, 0.55, arm_z - 0.25), _mat("chair wood", "#6A4A30", rough=0.5), bev=0.02, parent=chair)
    chair.location = (hp.x + 0.55, hp.y + 0.55, 0); chair.rotation_euler = (0, 0, math.radians(-20))
    bpy.context.view_layer.update()
    granny = sitter("resident", "#C98FA6", skin="#E2B999", hair="#D8D8D8")
    granny.location = chair.matrix_world @ Vector((0, 0.03, arm_z - 0.06)); granny.rotation_euler = (0, 0, math.radians(-20))
    armtop = chair.matrix_world @ Vector((-0.33, 0, arm_z))
    q0 = hp + Vector((0, 0, -0.05)); q1 = hp.lerp(s.hand_point("R", "show", 0.1), 0.6) + Vector((0, 0, -0.05)); q1.z = q0.z
    dv = (q1 - q0).normalized(); mid = (q0 + q1) / 2; tz = q0.z - 0.05
    tray = K.box("tray table top", (mid.x, mid.y, tz - 0.012), (0.34, 0.26, 0.024), _mat("tray top", "#E9E2D3", rough=0.4), bev=0.006)
    tray.rotation_euler = (0, 0, math.atan2(dv.y, dv.x))
    off = Vector((-dv.y, dv.x, 0)) * 0.09
    K.cyl("tray table post", (mid.x + off.x, mid.y + off.y, (tz - 0.024) / 2), 0.015, tz - 0.024, _mat("tray steel", "#B9BEC2", rough=0.3, metal=1.0), v=12)
    K.box("tray table foot", (mid.x + off.x, mid.y + off.y, 0.02), (0.36, 0.06, 0.03), _mat("tray steel", "#B9BEC2", rough=0.3, metal=1.0), bev=0.006).rotation_euler = (0, 0, math.atan2(dv.y, dv.x))
    rnd = random.Random(9); n = 12; pts = []
    for k in range(n):
        f = -0.15 + 1.3 * k / (n - 1); pts.append(q0.lerp(q1, f) + Vector((0, 0, -0.05 + 0.012)) + Vector((-dv.y, dv.x, 0)) * rnd.uniform(-0.05, 0.05))
    blobs = crust("crust on tray", pts, [0.0] * n, s, r=0.034, seed=9, grow=0.01)
    s.model("potted_plant_01", at=(hp.x + 1.4, hp.y + 1.1, 0), scale=1.0)
    s.model("side_table_01", at=(hp.x + 1.0, hp.y + 0.7, 0), scale=1.0)
    cloth = _E("cleaning cloth")
    K.box("cloth", (0, 0, 0.025), (0.1, 0.07, 0.04), _mat("cloth yellow", "#E8C83A", rough=0.9), bev=0.01, parent=cloth)
    p0 = q0 + Vector((0, 0, 0.0)); p1 = q1
    t_a, t_b = 0.14, 0.4
    up = s.hand_point("R", "out", 0.0) + Vector((0, 0, 0.08))
    cloth.location = p0
    s.handle(cloth, [(0.08, p0), (t_a, p0), (t_b, p1), (0.46, p0.lerp(p1, 0.5))], side="R", back=1.5, both=False, lead=0.9)
    _gone(blobs, [t_a + (t_b - t_a) * min(1.0, max(0.0, (pp - q0).dot(dv) / max(1e-3, (q1 - q0).length))) for pp in pts], s, dur=0.05)
    s.touch = ("cloth:crust on", "crust on:crust on", "crust on tray:tray table", "cloth:tray table")
    s.act([(0.02, "look", cloth), (0.05, "face", "determined"), (0.46, "look", granny), (0.48, "face", "pleased"), (0.62, "turn", 0, 0.9), (0.76, "look", "lens"), (0.78, "face", "happy"), (0.8, "talk", 1.0)])
    s.happens("in a sunny nursing-home sunroom he wipes a purple fungus crust off the armrest of a dozing old woman's armchair with the right cleaner, and it is gone", blobs, t_a, 0.5, moves=blobs)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
