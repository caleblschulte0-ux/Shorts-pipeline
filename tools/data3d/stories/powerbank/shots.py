"""the power bank that burned an airliner (Air Busan 391, Gimhae, 28 January 2025): a daily-pipeline short staged with
store/director.py. Five beats, five BUILT places, one locked lens each, five different events: a fire rolls out of an
overhead bin over his row; he opens a bin on a battery pack swelling and smoking in a backpack; at the bottom of the
slide in the dark he pulls the passengers off as they come down; at dawn he aims a fire truck's cannon at the burning
roof; at security he pulls the same little charger out of his own bag. The airliner is built here from its parts,
nobody's livery on it."""
import math, random
import bpy, bmesh
from mathutils import Vector, Matrix
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
R = 0.78                     # the fuselage's radius: he could stand in the cabin
LEN = 13.0


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent is not None: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)
def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _put(root, loc=(0, 0, 0), yaw=0.0, scale=1.0, parent=None):
    if parent is not None: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw)); root.scale = (scale,) * 3 if not isinstance(scale, tuple) else scale
    bpy.context.view_layer.update(); return root


def _to_lens(s, p):
    d = s.C - Vector(p); return math.degrees(math.atan2(d.x, -d.y))


def _mesh(name, verts, faces, m, parent=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update(); me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if parent is not None: o.parent = parent
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return o


def _slab(name, root_pts, tip_pts, th0, th1, m, parent):
    (a, b), (c, d) = [Vector(p) for p in root_pts], [Vector(p) for p in tip_pts]
    n = (b - a).cross(c - a).normalized()
    vs = [a + n * th0 / 2, b + n * th0 / 2, d + n * th1 / 2, c + n * th1 / 2, a - n * th0 / 2, b - n * th0 / 2, d - n * th1 / 2, c - n * th1 / 2]
    o = _mesh(name, vs, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m, parent)
    md = o.modifiers.new("bevel", "BEVEL"); md.width = min(th1 * 0.45, 0.03); md.segments = 3
    for p in o.data.polygons: p.use_smooth = True
    return o


def _board(name, lines, w=0.9, h=0.42, sizes=None, col="#F6F4EC", ink="#0C0C0C", parent=None, th=0.02):
    root = _E(name, parent)
    K.box(name + " card", (0, 0, 0), (w, th, h), _mat(f"card {col}", col, rough=0.6), bev=0.006, parent=root)
    im = _mat(f"board ink {ink}", ink, rough=0.6); n = len(lines); out = []
    sizes = sizes or [h / n * 0.7] * n; z = sum(sizes) * 1.25 / 2
    for wd, sz in zip(lines, sizes):
        z -= sz * 1.25 / 2; out.append(K.text(f"{name} {wd}", wd, (0, -th / 2 - 0.004, z), sz, (RAD(90), 0, 0), im, extrude=0.003, parent=root)); z -= sz * 1.25 / 2
    return root, out


def airliner(name="airliner", burned=0.0, door=True, door_x=None):
    """a narrow-body twin, engines slung under the wings, a swept fin; nose along +X, up +Z, its LEFT side at +Y.
    White with a teal belly line: nobody's livery. burned (0..1): soot and a scorched rear roof (the holes are separate,
    see roof_holes). Returns dict(root, parts, door)."""
    root = _E(name)
    white = _mat("airliner white", "#EEF0F1", rough=0.3); teal = _mat("airliner teal", "#127A86", rough=0.35)
    glass = _mat("airliner window", "#0B1016", rough=0.12); metal = _mat("airliner metal", "#9A9EA3", rough=0.3, metal=1.0)
    dark = _mat("airliner dark", "#101214", rough=0.6); soot = _mat("soot black", "#151312", rough=0.95)
    N, SEG = 44, 30; vs = []; faces = []
    def prof(u):
        if u < 0.1: k = u / 0.1; return R * math.sqrt(max(0.0, 1 - (1 - k) ** 2)) + 0.012, -0.14 * R * (1 - k) ** 2
        if u < 0.7: return R, 0.0
        k = (u - 0.7) / 0.3; return R * (1 - 0.8 * k ** 1.2), 0.55 * R * k ** 1.4
    for i in range(N + 1):
        u = i / N; r, zc = prof(u); x = LEN / 2 - u * LEN
        for j in range(SEG):
            a = 2 * math.pi * j / SEG; vs.append((x, r * math.cos(a), zc + r * math.sin(a)))
    for i in range(N):
        for j in range(SEG):
            a, b = i * SEG + j, i * SEG + (j + 1) % SEG; faces.append((a, b, b + SEG, a + SEG))
    faces.append(tuple(range(SEG))[::-1]); faces.append(tuple(N * SEG + j for j in range(SEG)))
    fus = _mesh(name + " fuselage", vs, faces, soot if burned > 0.6 else white, root, smooth=True); parts = [fus]
    for sgn in (-1, 1):
        x = LEN / 2 - 0.14 * LEN
        while x > LEN / 2 - 0.68 * LEN:
            parts.append(K.box(f"{name} window", (x, sgn * R * 0.972, 0.22 * R), (0.13, 0.035, 0.19), glass, bev=0.02, parent=root)); x -= 0.38
        parts.append(K.box(f"{name} belly line", (LEN / 2 - 0.4 * LEN, sgn * R * 0.9, -0.4 * R), (0.62 * LEN, 0.02, 0.06), soot if burned > 0.6 else teal, bev=0.004, parent=root))
    for sgn in (-1, 1):
        o = K.box(f"{name} windscreen", (LEN / 2 - 0.045 * LEN, sgn * 0.27, 0.3 * R), (0.42, 0.34, 0.2), glass, bev=0.03, parent=root); o.rotation_euler = (RAD(-28 * sgn), RAD(-32), RAD(22 * sgn)); parts.append(o)
    dr = None
    if door:                                                 # the forward left door, open on the bright cabin
        dx = LEN / 2 - 0.15 * LEN if door_x is None else door_x
        dr = K.box(f"{name} doorway", (dx, R * 0.97, -0.05 * R), (0.55, 0.06, 1.05), _mat("doorway light", "#FFE9C4", rough=0.5, emit=3.0), bev=0.02, parent=root)
        o = K.box(f"{name} door leaf", (dx + 0.6, R * 1.25, -0.05 * R), (0.55, 0.05, 1.05), white, bev=0.03, parent=root); o.rotation_euler = (0, 0, RAD(40)); parts += [dr, o]
    xr = LEN / 2 - 0.44 * LEN; span = 5.2
    for sgn in (-1, 1):
        w = _slab(f"{name} wing", [(xr + 1.2, sgn * R * 0.55, -0.6 * R), (xr - 1.3, sgn * R * 0.55, -0.6 * R)], [(xr - 1.6, sgn * (R + span), -0.6 * R + 0.5), (xr - 2.4, sgn * (R + span), -0.6 * R + 0.5)], 0.24, 0.08, white, root)
        wl = _slab(f"{name} winglet", [(xr - 1.65, sgn * (R + span), -0.6 * R + 0.5), (xr - 2.4, sgn * (R + span), -0.6 * R + 0.5)], [(xr - 2.2, sgn * (R + span + 0.1), -0.6 * R + 1.1), (xr - 2.5, sgn * (R + span + 0.1), -0.6 * R + 1.1)], 0.06, 0.04, teal, root)
        ey = sgn * (R + 1.7); ex = xr + 0.35
        parts += [w, wl, K.cyl(f"{name} engine", (ex, ey, -0.6 * R - 0.42), 0.42, 1.9, white, rot=(0, RAD(90), 0), parent=root),
                  K.cyl(f"{name} engine lip", (ex + 0.96, ey, -0.6 * R - 0.42), 0.425, 0.08, metal, rot=(0, RAD(90), 0), parent=root),
                  K.cyl(f"{name} intake", (ex + 0.97, ey, -0.6 * R - 0.42), 0.34, 0.08, dark, rot=(0, RAD(90), 0), parent=root),
                  K.box(f"{name} pylon", (ex - 0.1, ey, -0.6 * R - 0.08), (1.2, 0.1, 0.4), white, bev=0.02, parent=root)]
    xt = -LEN / 2 + 0.3; zt = 0.55 * R
    parts.append(_slab(f"{name} fin", [(xt + 2.4, 0, zt + 0.1), (xt + 0.2, 0, zt + 0.15)], [(xt + 0.2, 0, zt + 2.5), (xt - 0.8, 0, zt + 2.5)], 0.16, 0.1, teal, root))
    for sgn in (-1, 1):
        parts.append(_slab(f"{name} stabiliser", [(xt + 1.4, 0, zt - 0.05), (xt + 0.1, 0, zt - 0.05)], [(xt - 0.3, sgn * 2.1, zt + 0.1), (xt - 0.9, sgn * 2.1, zt + 0.1)], 0.1, 0.05, white, root))
    for gx, gy in ((LEN / 2 - 0.12 * LEN, 0.0), (xr - 0.4, -R * 0.9), (xr - 0.4, R * 0.9)):
        K.cyl(f"{name} gear strut", (gx, gy, -R - 0.25), 0.05, 0.5, metal, parent=root)
        for s_ in (-1, 1): K.cyl(f"{name} gear wheel", (gx, gy + s_ * 0.1, -R - 0.5), 0.2, 0.1, dark, rot=(RAD(90), 0, 0), parent=root)
    return dict(root=root, parts=parts, door=dr, gear_h=R + 0.7)


def cabin(s, x0, x1, y0, y1, h, night=True, rows_to=None, seat_col="#2F4E7A"):
    """an airliner cabin seen down its aisle: two seats a side, bins over them, windows. Returns the bins' centre line"""
    cloth = FX.ph_mat("denim_fabric", scale=0.5, tint=seat_col, name=f"seat cloth {seat_col}"); frame = _mat("seat frame", "#8E9296", rough=0.35, metal=1.0)
    plastic = _mat("cabin plastic", "#E4E6E8", rough=0.45); strip = _mat("cabin strip light", "#FFE6C0" if night else "#F4F7FF", rough=0.4, emit=4.0 if night else 6.0)
    lit = _mat("cabin window", "#0E1622" if night else "#CFE3F7", rough=0.3, emit=0.2 if night else 4.0)
    yy = y0 + 0.6
    while yy < (rows_to or y1) - 0.3:
        for sx in (-1, 1):
            for k in (0, 1):
                x = sx * (0.42 + 0.34 * k)
                for lx in (-0.12, 0.12): K.box("seat leg", (x + lx, yy, 0.12), (0.025, 0.3, 0.24), frame, bev=0.004)
                K.box("seat pan", (x, yy, 0.3), (0.3, 0.36, 0.09), cloth, bev=0.03); K.box("seat back", (x, yy + 0.2, 0.62), (0.3, 0.08, 0.66), cloth, bev=0.035)
                K.box("seat headrest", (x, yy + 0.17, 0.92), (0.22, 0.06, 0.14), _mat("headrest cover", "#DDE1E6", rough=0.6), bev=0.02)
        yy += 0.66
    bz = h - 0.24
    for sx in (-1, 1):
        K.box("overhead bin", (sx * (x1 - 0.24), (y0 + y1) / 2, bz), (0.46, y1 - y0, 0.34), plastic, bev=0.03)
        y = y0 + 0.3
        while y < y1 - 0.4:
            K.box("bin seam", (sx * (x1 - 0.47), y, bz), (0.01, 0.01, 0.3), _mat("bin seam grey", "#A9ADB2", rough=0.5), bev=0.0); y += 0.66
        K.box("aisle light", (sx * 0.55, (y0 + y1) / 2, h - 0.06), (0.03, y1 - y0, 0.02), strip, bev=0.0)
        y = y0 + 0.4
        while y < y1: K.sph("cabin window", (sx * (x1 - 0.005), y, 0.86), 0.11, lit, scale=(0.12, 0.8, 1.15)); y += 0.66
    return bz


def power_bank(name, glow=False):
    """a phone power bank: a dark slab with rounded edges, a cable socket and four little charge lights"""
    root = _E(name)
    K.box(name + " body", (0, 0, 0), (0.07, 0.025, 0.12), _mat("power bank shell", "#1D2024", rough=0.4), bev=0.008, parent=root)
    for k in range(4): K.sph(name + " light", (-0.018 + 0.012 * k, -0.013, -0.045), 0.004, _mat("charge light", "#4FD1FF", rough=0.3, emit=6.0), parent=root, seg=8, ring=6)
    K.box(name + " port", (0, 0, 0.061), (0.03, 0.012, 0.004), _mat("port dark", "#0A0A0A"), bev=0.0, parent=root)
    if glow:                                 # polish 2 (judge: "a flat salmon-pink rectangle"): the heat is a thin split along the edge, not a lit face
        for sx in (-1, 1): K.box(name + " hot seam", (sx * 0.0352, 0, 0.0), (0.0016, 0.012, 0.1), _mat("battery hot", "#FF5A1A", rough=0.4, emit=3.0), bev=0.0, parent=root)
    K.capsule(name + " cable", (0, 0, 0.062), (0.02, 0.01, 0.1), 0.0035, _mat("cable white", "#ECEDEE", rough=0.5), parent=root, seg=8)
    K.capsule(name + " cable", (0.02, 0.01, 0.1), (0.05, 0.03, 0.09), 0.0035, _mat("cable white", "#ECEDEE", rough=0.5), parent=root, seg=8)
    return root


def backpack(name, col="#B23A2E", open_=True):
    """a soft backpack: a rounded body, a front pocket, straps; origin at its base"""
    root = _E(name); m = FX.ph_mat("denim_fabric", scale=0.4, tint=col, name=f"pack {col}"); dk = _mat("pack trim", "#1B1C1E", rough=0.7)
    K.sph(name + " body", (0, 0, 0.17), 1.0, m, scale=(0.15, 0.09, 0.18), parent=root, seg=20, ring=12)
    K.sph(name + " pocket", (0, -0.08, 0.11), 1.0, m, scale=(0.11, 0.03, 0.08), parent=root, seg=16, ring=10)
    K.box(name + " zip", (0, -0.075, 0.3), (0.2, 0.01, 0.012), dk, bev=0.002, parent=root)
    for sx in (-1, 1): K.capsule(name + " strap", (sx * 0.07, 0.08, 0.3), (sx * 0.08, 0.09, 0.04), 0.015, dk, parent=root, seg=8)
    return root


def person(name, shirt, skin="#C99A7A", hair="#2A1C14"):
    """a passenger, standing, arms by the sides; the origin is at the feet"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.6); hr = _mat(f"hair {hair}", hair, rough=0.7); tr = _mat("trousers", "#2B2F3A", rough=0.8)
    for sx in (-1, 1): K.cyl(name + " leg", (sx * 0.07, 0, 0.24), 0.055, 0.48, tr, parent=root, v=12)
    K.box(name + " body", (0, 0, 0.7), (0.3, 0.17, 0.46), sh, bev=0.06, parent=root)
    K.sph(name + " head", (0, 0, 1.06), 0.11, sk, parent=root, seg=20, ring=12)
    K.sph(name + " hair", (0, 0.02, 1.11), 0.11, hr, scale=(1.02, 1.0, 0.75), parent=root, seg=20, ring=12)
    for sx in (-1, 1):
        K.cyl(name + " arm", (sx * 0.19, 0, 0.7), 0.04, 0.44, sh, parent=root, v=12)
        K.sph(name + " hand", (sx * 0.19, 0, 0.46), 0.045, sk, parent=root, seg=12, ring=8)
    return root


def shot1():
    """the cabin at night, the plane waiting to take off: the bin over his row bursts open and fire rolls out along the
    ceiling over the seats; he stands in the aisle, throws his arms up and backs away"""
    h = 1.6; x0, x1, y0, y1 = -1.05, 1.05, -3.0, 6.5
    s = D.Shot(globals(), "cabin_bin_fire_night"); s.room(floor="dirty_carpet", tint="#3A2E2A", w=(x0, x1), d=(y0, y1), h=h, window=None, sky="night", sun_az=160, lamp=40.0, floor_tile=1.2)
    s.hero(u=0.4, height=0.3, face_v=0.42, cam_h=0.55, yaw=8)
    bz = cabin(s, x0, x1, y0, y1, h, night=True)
    bx = x1 - 0.24; by = -0.7                                  # the burning bin hangs over the lens side of his row
    lid = K.box("bin door", (bx - 0.24, by, bz), (0.03, 0.66, 0.32), _mat("bin door white", "#EDEFF0", rough=0.45), bev=0.02); lid.rotation_mode = 'XYZ'
    t_pop = 0.12
    s.move(lid, [(0.0, tuple(lid.location), (0, 0, 0)), (t_pop, tuple(lid.location), (0, 0, 0)), (t_pop + 0.04, (bx - 0.36, by, bz + 0.2), (0, 70, 0)), (1.0, (bx - 0.36, by, bz + 0.2), (0, 75, 0))], ease=False)
    fr = s.kit("fire", base=(bx - 0.2, by, bz - 0.12), w=1.3, h=0.8, smoke=1.0, lean=(-1.1, 0.4), seed=6.0, power=2500.0, keys=[(0.0, 0.0), (s.T(t_pop), 0.0), (s.T(t_pop + 0.06), 1.0), (s.T(1.0), 1.0)])
    s.kit("smoke_column", base=(0.2, by + 0.4, h - 0.3), w=1.8, h=0.35, lean=(0.0, 2.0), dens=3.0, seed=2.0, col=(0.12, 0.11, 0.1))
    s.flash(Vector((bx - 0.2, by, bz)), t_pop, power=500.0, col=(1.0, 0.55, 0.2), dur=0.3, r=0.3, name="bin burst")
    s.debris(Vector((bx - 0.25, by, bz)), 18, t_pop + 0.01, _mat("ember", "#FF8A2A", rough=0.4, emit=12.0), speed=1.0, size=(0.006, 0.014), seed=3, up=0.2, spread=0.6, ground_z=0.0)
    s.glow(Vector((bx - 0.3, by - 0.4, bz - 0.2)), power=60.0, col=(1.0, 0.45, 0.15), keys=[(0.0, 0.0), (t_pop, 0.0), (t_pop + 0.05, 1.0), (0.4, 0.7), (0.6, 1.0), (0.8, 0.75), (1.0, 1.0)], r=0.4, name="fire light")
    s.shake(t_pop, amp=0.012, dur=0.3)
    s.act([(0.02, "look", (bx, by, bz)), (0.06, "face", "wry"), (t_pop + 0.02, "whoa"), (t_pop + 0.04, "alarmed"), (0.36, "step", (-0.12, -0.2)), (0.6, "look", "lens"), (0.66, "face", "alarmed"), (0.8, "look", (bx, by, bz))])
    s.happens("inside an airliner cabin at night, waiting to take off, the overhead bin over a row bursts open and fire rolls out of it along the ceiling over the seats, embers falling; he throws his arms up and backs away down the aisle", [lid] + fr["objects"], t_pop, 0.95, moves=[lid] + fr["objects"])
    return s.done()


def shot2():
    """a row of overhead bins in the daylit cabin, boarding: he lifts a bin door and on the lip of the bin, on a green
    backpack, a black battery pack swells fat and puffs smoke; he snatches his hand back"""
    s = D.Shot(globals(), "boarding_rear_cabin_bin")
    s.room(floor="dirty_carpet", wall="white_plaster_02", tint="#E4E7EA", w=(-2.4, 2.4), d=(-3.6, 0.7), h=1.7, window=None, sky="day", sun_az=-120, lamp=170.0, trim="#B9BEC4", floor_tile=1.2)
    s.hero(u=0.3, height=0.36, face_v=0.55, cam_h=0.85, yaw=24)
    hp = s.hand_point("R", "up", 0.3)
    plastic = _mat("cabin plastic", "#E4E6E8", rough=0.45); seam = _mat("bin seam grey", "#A9ADB2", rough=0.5)
    cloth = FX.ph_mat("denim_fabric", scale=0.5, tint="#7A2F3A", name="seat cloth wine")
    bz0 = hp.z - 0.05; by = 0.42                              # the bins run along the wall behind him, their lip at his raised hand
    K.box("bins", (0, by, bz0 + 0.17), (4.6, 0.5, 0.34), plastic, bev=0.03)
    for k in range(-3, 4): K.box("bin seam", (k * 0.66 + 0.33, by - 0.252, bz0 + 0.17), (0.012, 0.01, 0.3), seam, bev=0.0)
    lit = _mat("cabin window day", "#CFE3F7", rough=0.3, emit=4.0)
    for k in range(-3, 4):
        K.sph("cabin window", (k * 0.66, 0.68, bz0 - 0.32), 0.11, lit, scale=(0.8, 0.12, 1.15))
        for sx in (-0.17, 0.17): K.box("seat back", (k * 0.66 + sx, 0.45, 0.45), (0.3, 0.08, 0.66), cloth, bev=0.035)
    door = _E("bin door"); K.box("bin door panel", (0, 0, -0.16), (0.64, 0.03, 0.32), _mat("bin door white", "#EDEFF0", rough=0.45), bev=0.02, parent=door)
    door.location = (hp.x + 0.1, by - 0.265, bz0 + 0.33); door.rotation_mode = 'XYZ'
    K.box("bin mouth", (hp.x + 0.1, by - 0.22, bz0 + 0.17), (0.6, 0.06, 0.28), _mat("bin inside dark", "#3A3D42", rough=0.7), bev=0.0)
    t_open = 0.14
    s.move(door, [(0.0, tuple(door.location), (0, 0, 0)), (t_open, tuple(door.location), (0, 0, 0)), (t_open + 0.07, tuple(door.location), (-95, 0, 0)), (1.0, tuple(door.location), (-100, 0, 0))], ease=False)
    s.data.reach("R", lambda t: door.matrix_world @ Vector((0.2, -0.03, -0.3)), s.T(0.04), s.T(t_open + 0.07), back=0.3)
    pk = backpack("backpack in the bin", "#2E6B4A"); _put(pk, (hp.x + 0.18, by - 0.2, bz0 + 0.01), 10.0, 0.9)
    pb = power_bank("power bank", glow=True); pb.rotation_mode = 'XYZ'; pb.rotation_euler = (RAD(-10), 0, RAD(_to_lens(s, (hp.x, by, bz0))))
    pbl = Vector((hp.x + 0.24, by - 0.33, bz0 + 0.16)); pb.location = pbl             # the judge, polish 1: his head sat over the bin; the bank is out past his hand
    for f in range(1, s.NF + 1):                             # it swells: a lithium cell going into runaway
        tt = (f - 1) / D.FPS; u = max(0.0, min(1.0, (tt - s.T(0.28)) / max(1e-6, s.T(0.8) - s.T(0.28))))
        k_ = 2.4; pb.scale = (k_ * (1.0 + 0.12 * u), k_ * (1.0 + 1.1 * u), k_ * (1.0 + 0.06 * u)); pb.keyframe_insert("scale", frame=f)
        pb.location = pbl + Vector((0.004 * math.sin(tt * 90) * u, 0, 0)); pb.keyframe_insert("location", frame=f)
    s.kit("smoke_column", base=tuple(pbl + Vector((0, 0, 0.04))), w=0.3, h=0.7, lean=(0.6, -0.2), dens=30.0, seed=7.0, col=(0.1, 0.1, 0.11), keys=[(0.0, 0.0), (s.T(0.26), 0.0), (s.T(0.38), 0.9), (s.T(1.0), 1.0)])      # polish 2 (judge: "no smoke"): thick black smoke off the bank itself, rolling out under the bin lid
    s.kit("smoke_column", base=tuple(pbl + Vector((0.3, 0.1, 0.25))), w=1.2, h=0.4, lean=(1.0, 0.0), dens=10.0, seed=17.0, col=(0.14, 0.14, 0.15), keys=[(0.0, 0.0), (s.T(0.45), 0.0), (s.T(0.7), 1.0), (s.T(1.0), 1.0)])     # dark smoke on a white cabin: grey on white did not read (polish 1)
    s.glow(pbl + Vector((0.05, -0.18, 0.1)), power=7.0, col=(1.0, 0.4, 0.12), keys=[(0.0, 0.0), (0.3, 0.0), (0.6, 0.6), (0.85, 1.0), (1.0, 1.0)], r=0.06, name="cell glow")
    s.act([(0.02, "look", door), (0.05, "happy"), (t_open + 0.06, "look", pb), (0.36, "face", "surprised"), (0.5, "whoa"), (0.56, "alarmed"), (0.64, "step", (-0.08, -0.14)), (0.82, "look", "lens"), (0.88, "worried")])
    s.happens("in a bright airliner cabin while people board, he lifts an overhead bin door; on the lip of the bin, on a green backpack, a black phone battery pack swells up fat, glows orange along its seam and puffs grey smoke, and he snatches his hand back", _meshes(pb) + _meshes(pk)[:3] + _meshes(door), 0.2, 0.95, moves=_meshes(pb) + _meshes(door))
    return s.done()


def shot3():
    """the apron at night: the airliner side-on with its door open and a yellow slide down from it, orange fire and
    smoke over its tail; passengers come down the slide one after another and he pulls each one up off the bottom"""
    s = D.Shot(globals(), "night_apron_slide"); s.sky("night", sun_az=40)          # the judge, polish 1: "dusk" read as daylight
    K.box("apron", (0, 6, -0.02), (80, 60, 0.04), FX.ph_mat("concrete_floor_02", scale=2.0, tint="#7C7F84", name="apron concrete"), bev=0.0)
    ln = _mat("apron line yellow", "#E0B22A", rough=0.6)
    for k in range(-6, 7): K.box("apron line", (k * 2.2, 1.6, 0.002), (1.2, 0.08, 0.004), ln, bev=0.0)
    s.hero(u=0.3, height=0.3, face_v=0.42, cam_h=0.55)
    al = airliner("airliner", door=True, door_x=-LEN / 2 + 0.22 * LEN); r = al["root"]     # the rear door, near the burning tail
    _put(r, (-2.2, 5.0, al["gear_h"]), 180.0)                 # nose to -X, its LEFT side (the open door) toward the lens
    bpy.context.view_layer.update()
    door_w = al["door"].matrix_world.translation
    foot = Vector((door_w.x + 0.2, 1.05, 0.0))
    top = Vector((door_w.x, door_w.y - 0.15, door_w.z - 0.45))
    ym = _mat("slide yellow", "#F2C230", rough=0.35); yd = _mat("slide yellow shade", "#D9A520", rough=0.45)
    d = foot - top; L = d.length; ang = math.atan2(-d.z, -d.y)
    sl = _E("slide"); K.box("slide bed", (0, -L / 2, 0), (0.9, L, 0.06), ym, bev=0.03, parent=sl)
    for sx in (-1, 1): K.capsule("slide rail", (sx * 0.47, 0, 0.06), (sx * 0.47, -L, 0.06), 0.09, yd, parent=sl, seg=12)
    sl.location = top; sl.rotation_mode = 'XYZ'; sl.rotation_euler = (-ang, 0, 0)
    bpy.context.view_layer.update()
    tail = r.matrix_world @ Vector((-LEN / 2 + 1.5, 0, R + 0.2))
    fr = s.kit("fire", base=tuple(tail), w=2.4, h=2.0, smoke=8.0, lean=(0.5, 0.1), seed=9.0, power=2500.0)
    s.kit("smoke_column", base=tuple(tail + Vector((0, 0, 1.6))), w=2.0, h=9.0, lean=(0.5, 0.2), dens=2.4, seed=4.0)
    for x, y in ((-3.0, -2.5), (3.5, -2.0)): s.glow(Vector((x, y, 3.0)), power=900.0, col=(0.95, 0.97, 1.0), r=0.5, name="apron flood light")
    rnd = random.Random(5); shirts = ("#E0B030", "#3A7BD5", "#C8372D", "#7A3B8F")
    people = []
    shirts = ("#E0B030", "#3A7BD5", "#C8372D", "#7A3B8F", "#2E8B57", "#E07A30", "#5C6B7A", "#D04A80")
    skins = ("#C99A7A", "#8A5A3C", "#E3B594", "#B07A55"); hairs = ("#2A1C14", "#111111", "#6B4A2A", "#B58A3C")
    for k in range(8):                                        # the judge, polish 1: two idle figures by an empty slide; now a stream, one every beat
        pr = person(f"passenger {k}", shirts[k], skin=skins[k % 4], hair=hairs[(k + 1) % 4]); pr.rotation_mode = 'XYZ'
        t0 = 0.02 + 0.105 * k; t1 = t0 + 0.09; t2 = t1 + 0.06
        side = 1 if k % 2 else -1
        off = foot + Vector((0.55 * side + 0.25, -0.15, 0))
        run = foot + Vector((-1.4 - 0.5 * k, 1.3 + 0.12 * (k % 2), 0))     # off the slide and away under the wing, a line that grows: the headcount
        s.move(pr, [(0.0, tuple(top), (-70, 0, 180)), (t0, tuple(top), (-70, 0, 180)), (t1, tuple(foot + Vector((0, 0, 0.05))), (-70, 0, 180)), (t2, tuple(foot + Vector((0.25, -0.15, 0))), (0, 0, 180 - 30 * side)), (min(1.0, t2 + 0.22), tuple(run), (0, 0, 90)), (1.0, tuple(run), (0, 0, 180))], ease=False, by="self")
        s.appear(pr, t0 - 0.01); people.append((pr, t1))
    for k, (pr, t1) in enumerate(people[:8]):                 # he takes each one by the hand at the bottom
        hand = (pr.matrix_world @ Vector((0.19, 0, 0.5)))
        def at_hand(t, pr=pr): bpy.context.view_layer.update(); return pr.matrix_world @ Vector((0.19, 0, 0.5))
        s.data.reach("R", at_hand, s.T(t1 - 0.01), s.T(t1 + 0.06), back=0.03)
    s.act([(0.02, "look", sl), (0.04, "determined"), (0.3, "look", people[2][0]), (0.55, "look", people[4][0]), (0.8, "look", people[6][0]), (0.9, "look", "lens"), (0.92, "worried")])
    s.happens("on a dark airport apron, an airliner stands side-on with its door open and a yellow escape slide down from it while fire and black smoke pour off its tail; eight passengers come down the slide one after another and he takes each one by the hand at the bottom and pulls them clear", _meshes(sl) + [p for p, _ in people] + fr["objects"], 0.05, 0.95, moves=sum((_meshes(p)[:3] for p, _ in people), []))
    return s.done()


def shot4():
    """the apron at dawn: the airliner's burned shell, its roof holed along its whole length, still smoking; he stands
    on a fire truck and aims its roof cannon, the jet of foam arcing onto the last flames"""
    s = D.Shot(globals(), "dawn_apron_burned_shell"); s.sky("dawn", sun_az=-150)
    K.box("apron", (0, 8, -0.02), (90, 70, 0.04), FX.ph_mat("asphalt_02", scale=2.4, name="apron asphalt"), bev=0.0)
    s.hero(u=0.3, height=0.3, face_v=0.45, cam_h=0.6)
    hp = s.hand_point("R", "out", 0.0)
    al = airliner("burned airliner", burned=0.0, door=False); r = al["root"]     # the judge, polish 1: the livery went white to black; it is the same white jet, burning
    fus = al["parts"][0]                                     # the char creeps from the tail to the nose: a black skin over the white, grown along it
    creep = _E("char creep", parent=r, loc=(-LEN / 2 - 0.05, 0, 0))
    char = fus.copy(); char.data = fus.data.copy(); char.name = "char skin"; bpy.context.collection.objects.link(char)
    char.data.materials.clear(); char.data.materials.append(_mat("char black", "#141110", rough=0.95))
    char.parent = creep; char.location = (LEN / 2 + 0.05, 0, 0); char.scale = (1.0, 1.02, 1.02)
    for f in range(1, s.NF + 1):
        u = max(0.0, min(1.0, ((f - 1) / D.FPS - s.T(0.04)) / max(1e-6, s.T(0.78) - s.T(0.04))))
        creep.scale = (0.04 + 0.96 * u, 1.0, 1.0); creep.keyframe_insert("scale", frame=f)
    holes = []; hm = _mat("hole black", "#050505", rough=1.0); ember = _mat("hole ember", "#FF6A1A", rough=0.6, emit=6.0)
    for k in range(9):                                       # built on the plane at the origin, THEN the plane is stood in place
        x = -LEN / 2 + 2.0 + k * 1.1
        o = K.sph("roof hole", (x, 0.0, R * 0.93), 1.0, hm, scale=(0.42, 0.5, 0.2), parent=r, seg=16, ring=8); holes.append(o)
        K.sph("hole rim", (x, 0.0, R * 0.9), 1.0, ember, scale=(0.46, 0.54, 0.16), parent=r, seg=16, ring=8)
        s.appear(o, 0.06 + 0.075 * k)                           # tail first, as the char reaches it
    _put(r, (4.0, 11.0, al["gear_h"]), 200.0)
    bpy.context.view_layer.update()
    for k in range(0, 9, 2):                                 # a fire opens in each hole as it burns through, the roof alight along its length
        tk = 0.06 + 0.075 * k; fp = r.matrix_world @ Vector((-LEN / 2 + 2.0 + k * 1.1, 0, R + 0.05))
        s.kit("fire", base=tuple(fp), w=1.1, h=1.0, smoke=4.0, lean=(0.3, 0.1), seed=30.0 + k, power=900.0, keys=[(0.0, 0.0), (s.T(tk), 0.0), (s.T(tk + 0.06), 1.0), (s.T(1.0), 0.8)])
    last = r.matrix_world @ Vector((LEN / 2 - 2.5, 0, R + 0.1))
    fr = s.kit("fire", base=tuple(last), w=1.6, h=1.2, smoke=6.0, lean=(0.3, 0.1), seed=11.0, power=1200.0, keys=[(0.0, 1.0), (s.T(0.35), 1.0), (s.T(0.7), 0.3), (s.T(0.95), 0.0)])
    s.kit("smoke_column", base=tuple(r.matrix_world @ Vector((0, 0, R + 0.4))), w=3.0, h=10.0, lean=(0.4, 0.1), dens=1.6, seed=8.0, col=(0.2, 0.19, 0.18))
    chrome = _mat("nozzle chrome", "#C9CCD0", rough=0.25, metal=1.0)
    # polish 2 (judge: "stands with a phone beside a hose"; a nozzle in his palm read as a phone): a red fire MONITOR on
    # a stand beside him, a barrel as long as his arm aimed at the fire, his hand on its tiller; the white jet comes out of its tip
    aimp = r.matrix_world @ Vector((-LEN / 2 + 2.0 + 8 * 1.1, 0, R + 0.05))     # the jet goes onto the fire at the nose end: off to the side in the picture, so it reads as an arc, not a pole
    red = _mat("monitor red", "#C0221A", rough=0.4, metal=0.3)
    fh = Vector((aimp.x - hp.x, aimp.y - hp.y, 0)).normalized()
    piv = Vector((hp.x, hp.y, hp.z)) + fh * 0.32
    K.cyl("monitor stand", (piv.x, piv.y, piv.z / 2), 0.05, piv.z, red, v=14, bev=0.004)
    K.cyl("monitor foot", (piv.x, piv.y, 0.02), 0.16, 0.04, red, v=18, bev=0.006)
    aim = (aimp - piv).normalized(); aim = (aim + Vector((0, 0, 0.35))).normalized()
    tip = piv + aim * 0.7; tail_ = piv - aim * 0.12
    K.capsule("monitor barrel", tuple(tail_), tuple(tip), 0.05, red, seg=12)
    K.capsule("monitor tip", tuple(tip - aim * 0.04), tuple(tip + aim * 0.08), 0.065, chrome, seg=12)
    grip = tail_ + Vector((0, 0, -0.02))
    K.capsule("monitor tiller", tuple(tail_), tuple(grip - aim * 0.12), 0.022, _mat("grip black", "#1A1A1A", rough=0.6), seg=8)
    hose = _mat("fire hose red", "#B81E18", rough=0.6)
    for k in range(7): K.capsule("fire hose", (piv.x - 0.1 - 0.35 * k, piv.y + 0.1 - 0.25 * k, 0.03), (piv.x - 0.45 - 0.35 * k, piv.y - 0.15 - 0.25 * k, 0.03), 0.035, hose, seg=8)
    s.data.reach("R", lambda t: grip - aim * 0.1, s.T(0.0), s.T(1.0), lead=0.05, back=0.02)
    water = _mat("hose water", "#F4FAFF", rough=0.1, emit=2.5)    # a bright white jet, thick at the tip, spreading into spray at the fire
    a0 = tip + aim * 0.1; NS = 30; prev = a0
    for k in range(1, NS + 1):
        u = k / NS; q = a0.lerp(aimp, u) + Vector((0, 0, 0.7 * 4 * u * (1 - u)))
        c = K.capsule("water jet", tuple(prev), tuple(q), 0.035 + 0.25 * u * u, water, seg=10); s.appear(c, 0.08 + 0.006 * k); prev = q
    s.kit("steam", base=tuple(aimp), w=1.8, h=2.0, keys=[(0.0, 0.0), (s.T(0.2), 0.0), (s.T(0.4), 1.0), (s.T(1.0), 1.0)])      # where the water hits, the fire turns to steam
    s.act([(0.02, "look", last), (0.04, "determined"), (0.4, "face", "determined"), (0.7, "look", r), (0.74, "sad"), (0.86, "look", "lens"), (0.9, "face", "sad")])
    s.happens("on an airport apron at dawn the burned shell of an airliner smokes, its roof holed black along its whole length and the last flames on it; his hand on the tiller of a red fire monitor beside him, he aims it and a white jet of water arcs onto the fire, which turns to steam", holes + _meshes(r)[:3], 0.05, 0.95, moves=holes)
    return s.done()


def shot5():
    """the airport security lane: under a sign NO POWER BANKS IN OVERHEAD BINS, he unzips his backpack in a grey tray
    on the rollers and pulls out a black power bank; it glows hot orange along its seam in his hand"""
    s = D.Shot(globals(), "airport_security_lane")
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#D9DDE2", w=(-2.2, 2.6), d=(-3.6, 1.6), h=1.9, window=(-2.0, -0.8), sky="day", sun_az=-120, lamp=220.0, trim="#59606A", floor_tile=1.3)
    s.hero(u=0.28, height=0.4, face_v=0.52, cam_h=0.7)
    hp = s.hand_point("R", "low", 0.0)
    steel = _mat("conveyor steel", "#9EA3A9", rough=0.3, metal=1.0); belt = _mat("roller dark", "#2A2C30", rough=0.6)
    K.box("conveyor", (hp.x + 0.6, hp.y + 0.3, hp.z - 0.06), (1.8, 0.5, 0.06), belt, bev=0.01)
    for k in range(12): K.cyl("roller", (hp.x - 0.25 + 0.15 * k, hp.y + 0.3, hp.z - 0.02), 0.025, 0.48, steel, rot=(RAD(90), 0, 0))
    K.box("conveyor frame", (hp.x + 0.6, hp.y + 0.3, (hp.z - 0.06) / 2), (1.8, 0.46, hp.z - 0.08), _mat("frame grey", "#6C727A", rough=0.5), bev=0.02)
    K.box("x-ray tunnel", (hp.x + 1.45, hp.y + 0.3, hp.z + 0.3), (0.7, 0.7, 0.8), _mat("x-ray cream", "#DCD6C8", rough=0.5), bev=0.06)
    K.box("x-ray curtain", (hp.x + 1.09, hp.y + 0.3, hp.z + 0.18), (0.02, 0.5, 0.42), _mat("curtain strips", "#3A3E44", rough=0.7), bev=0.0)
    tray = _E("tray"); tg = _mat("tray grey", "#7E848C", rough=0.5)
    K.box("tray floor", (0, 0, 0.0), (0.5, 0.36, 0.012), tg, bev=0.004, parent=tray)
    for (dx, dy, sx, sy) in ((0, -0.18, 0.5, 0.012), (0, 0.18, 0.5, 0.012), (-0.25, 0, 0.012, 0.36), (0.25, 0, 0.012, 0.36)): K.box("tray wall", (dx, dy, 0.04), (sx, sy, 0.08), tg, bev=0.004, parent=tray)
    tray.location = (hp.x + 0.25, hp.y + 0.3, hp.z)
    pk = backpack("his backpack", "#B23A2E"); _put(pk, (hp.x + 0.27, hp.y + 0.3, hp.z + 0.01), _to_lens(s, hp) + 20, 1.0)
    sign, _ = _board("rule sign", ["NO POWER BANKS", "IN OVERHEAD BINS"], w=0.9, h=0.24, sizes=[0.075, 0.06], col="#FFD23A", ink="#141414", th=0.02)
    sp = s.air(0.56, 0.8, (s.see(Vector((hp.x + 0.6, hp.y + 0.6, 1.3)))[2])); _put(sign, tuple(sp), _to_lens(s, sp))
    pb = power_bank("his power bank", glow=True); pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, RAD(_to_lens(s, hp))); pb.scale = (1.7,) * 3
    pb.location = (hp.x + 0.27, hp.y + 0.3, hp.z + 0.12)
    bin_c = Vector((hp.x + 0.44, hp.y + 0.22, hp.z))           # the judge, polish 1: he held it over his own face; now he drops it in a bin under the sign
    rb = _mat("surrender bin red", "#C2271F", rough=0.45)
    for (dx, dy, sx, sy) in ((0, -0.1, 0.22, 0.012), (0, 0.1, 0.22, 0.012), (-0.11, 0, 0.012, 0.2), (0.11, 0, 0.012, 0.2)): K.box("surrender bin wall", (bin_c.x + dx, bin_c.y + dy, bin_c.z + 0.08), (sx, sy, 0.16), rb, bev=0.004)
    K.box("surrender bin floor", (bin_c.x, bin_c.y, bin_c.z + 0.005), (0.22, 0.2, 0.01), rb, bev=0.003)
    t_take = 0.24
    V = Vector                                               # a world point is a Vector: a tuple is read as shares of his arm (that is why the bank never left his face)
    s.handle(pb, [(0.0, V((hp.x + 0.27, hp.y + 0.3, hp.z + 0.12))), (t_take, V((hp.x + 0.27, hp.y + 0.3, hp.z + 0.12))), (0.44, "out"), (0.58, "out"), (0.72, bin_c + V((0, 0, 0.22))), (0.8, bin_c + V((0, 0, 0.06)))], side="R", back=0.3, under=0.0)
    s.glow(Vector((hp.x + 0.15, hp.y - 0.15, hp.z + 0.3)), power=14.0, col=(1.0, 0.4, 0.12), keys=[(0.0, 0.0), (0.4, 0.0), (0.55, 1.0), (0.7, 0.0), (1.0, 0.0)], r=0.05, name="hot in his hand")
    s.act([(0.02, "look", pk), (0.05, "face", "wry"), (t_take - 0.04, "look", pb), (0.46, "look", pb), (0.5, "surprised"), (0.62, "look", bin_c), (0.82, "look", "lens"), (0.86, "worried")])
    s.happens("at an airport security lane under a yellow sign reading NO POWER BANKS IN OVERHEAD BINS, he pulls a black power bank out of his red backpack in a grey tray, sees a thin orange glow run along its seam, and drops it into a red bin on the belt", _meshes(pb) + _meshes(sign)[:3] + _meshes(pk)[:2], 0.3, 0.95, moves=_meshes(pb))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
