"""the jet that flipped on its roof at Toronto (Delta Connection 4819, 17 February 2025): a daily-pipeline short staged
with store/director.py. Five beats, five BUILT places, one locked lens each. The jet is built here from its parts (no
airline's name or logo on it). In every beat Data does it or it happens to him."""
import math, random
import bpy, bmesh
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

R = 0.74                     # the fuselage's radius: he could stand in the cabin
LEN = 11.0


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _mesh(name, verts, faces, m, parent=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update(); me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if parent is not None: o.parent = parent
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return o


def _slab(name, root_pts, tip_pts, th0, th1, m, parent):
    """a wing or a fin: a tapered slab from a root outline (two points: leading, trailing) to a tip outline; thickness
    is laid along `n`, the slab's normal"""
    (a, b), (c, d) = [Vector(p) for p in root_pts], [Vector(p) for p in tip_pts]
    n = (b - a).cross(c - a).normalized()
    vs = [a + n * th0 / 2, b + n * th0 / 2, d + n * th1 / 2, c + n * th1 / 2, a - n * th0 / 2, b - n * th0 / 2, d - n * th1 / 2, c - n * th1 / 2]
    o = _mesh(name, vs, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m, parent)
    md = o.modifiers.new("bevel", "BEVEL"); md.width = min(th1 * 0.45, 0.03); md.segments = 3
    for p in o.data.polygons: p.use_smooth = True
    return o


def jet(name="jet", right_wing=True, left_wing=True, gear=False, door=False, gear_scale=1.6, word=None):
    """a regional jet with its engines at the tail and a T-tail, nose along +X, up +Z, its RIGHT side at -Y. Returns
    dict(root, wingR, wingL, gears, parts). Plain white with a navy tail: nobody's livery."""
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    white = _mat("jet white paint", "#EEF0F2", rough=0.32); navy = _mat("jet navy", "#14264A", rough=0.35); red = _mat("jet red", "#B3201E", rough=0.4)
    glass = _mat("jet window glass", "#0B1016", rough=0.12); metal = _mat("jet bare metal", "#9A9EA3", rough=0.3, metal=1.0); dark = _mat("jet dark", "#101214", rough=0.6)
    belly = _mat("jet belly grey", "#B9BEC4", rough=0.4)
    N, SEG = 40, 28; vs = []; faces = []
    def prof(u):                                             # u: 0 at the nose, 1 at the tail -> (radius, lift of the centre line)
        if u < 0.11: k = u / 0.11; return R * math.sqrt(max(0.0, 1 - (1 - k) ** 2)) * (0.985 if k > 0.05 else 1.0) + 0.012, -0.12 * R * (1 - k) ** 2
        if u < 0.66: return R, 0.0
        k = (u - 0.66) / 0.34; return R * (1 - 0.74 * k ** 1.25), 0.52 * R * k ** 1.5
    for i in range(N + 1):
        u = i / N; r, zc = prof(u); x = LEN / 2 - u * LEN
        for j in range(SEG):
            a = 2 * math.pi * j / SEG; vs.append((x, r * math.cos(a), zc + r * math.sin(a)))
    for i in range(N):
        for j in range(SEG):
            a, b = i * SEG + j, i * SEG + (j + 1) % SEG; faces.append((a, b, b + SEG, a + SEG))
    faces.append(tuple(range(SEG))[::-1]); faces.append(tuple(N * SEG + j for j in range(SEG)))
    fus = _mesh(name + " fuselage", vs, faces, white, root, smooth=True); parts = [fus]
    for sgn in (-1, 1):                                      # the cabin windows, a row a side, and the grey belly line
        x = LEN / 2 - 0.15 * LEN
        while x > LEN / 2 - 0.62 * LEN:
            parts.append(K.box(f"{name} window", (x, sgn * R * 0.972, 0.2 * R), (0.15, 0.035, 0.21), glass, bev=0.02, parent=root)); x -= 0.42
        if not word: parts.append(K.box(f"{name} cheat line", (LEN / 2 - 0.39 * LEN, sgn * R * 0.9, -0.42 * R), (0.5 * LEN, 0.02, 0.05), navy, bev=0.004, parent=root))
        if word:                                             # the flight's number down the side: upside down when the jet is
            parts.append(K.text(f"{name} side word", word, (LEN / 2 - 0.36 * LEN, sgn * R * 0.8, 0.62 * R), 0.4, (math.radians(52), 0, 0 if sgn < 0 else math.radians(180)), navy, extrude=0.012, parent=root))
    for sgn in (-1, 1):                                      # the windscreen
        o = K.box(f"{name} windscreen", (LEN / 2 - 0.05 * LEN, sgn * 0.26, 0.3 * R), (0.42, 0.34, 0.2), glass, bev=0.03, parent=root); o.rotation_euler = (math.radians(-28 * sgn), math.radians(-32), math.radians(22 * sgn)); parts.append(o)
    if door:                                                 # the forward door, on the LEFT, standing open on a dark cabin
        parts.append(K.box(f"{name} doorway", (LEN / 2 - 0.125 * LEN, R * 0.97, -0.08 * R), (0.5, 0.06, 1.0), dark, bev=0.02, parent=root))
        o = K.box(f"{name} door leaf", (LEN / 2 - 0.125 * LEN + 0.55, R * 1.2, -0.08 * R), (0.5, 0.05, 1.0), white, bev=0.03, parent=root); o.rotation_euler = (0, 0, math.radians(35)); parts.append(o)
    xr = LEN / 2 - 0.47 * LEN; span = 4.6; wings = {}
    for sgn, key, on in ((-1, "wingR", right_wing), (1, "wingL", left_wing)):
        hub = bpy.data.objects.new(f"{name} {key}", None); bpy.context.collection.objects.link(hub); hub.parent = root; wings[key] = hub
        if not on:                                           # torn off at the root: a ragged dark stub
            parts.append(K.box(f"{name} {key} stub", (xr - 0.2, sgn * (R * 0.8 + 0.12), -0.5 * R), (1.5, 0.3, 0.2), dark, bev=0.04, parent=root)); continue
        w = _slab(f"{name} {key} panel", [(xr + 0.95, sgn * R * 0.55, -0.56 * R), (xr - 1.15, sgn * R * 0.55, -0.56 * R)], [(xr - 1.15, sgn * (R + span), -0.56 * R + 0.42), (xr - 1.95, sgn * (R + span), -0.56 * R + 0.42)], 0.2, 0.07, white, hub)
        wl = _slab(f"{name} {key} winglet", [(xr - 1.2, sgn * (R + span), -0.56 * R + 0.42), (xr - 1.95, sgn * (R + span), -0.56 * R + 0.42)], [(xr - 1.75, sgn * (R + span + 0.12), -0.56 * R + 1.0), (xr - 2.05, sgn * (R + span + 0.12), -0.56 * R + 1.0)], 0.06, 0.04, navy, hub)
        parts += [w, wl]
    xe = LEN / 2 - 0.76 * LEN
    for sgn in (-1, 1):                                      # the engines on the tail, on stub pylons
        parts.append(K.cyl(f"{name} engine", (xe, sgn * (R * 0.8 + 0.42), 0.42 * R), 0.36, 1.7, white, rot=(0, math.radians(90), 0), parent=root))
        parts.append(K.cyl(f"{name} engine lip", (xe + 0.86, sgn * (R * 0.8 + 0.42), 0.42 * R), 0.365, 0.07, metal, rot=(0, math.radians(90), 0), parent=root))
        parts.append(K.cyl(f"{name} engine intake", (xe + 0.87, sgn * (R * 0.8 + 0.42), 0.42 * R), 0.3, 0.08, dark, rot=(0, math.radians(90), 0), parent=root))
        parts.append(K.box(f"{name} pylon", (xe, sgn * (R * 0.8 + 0.05), 0.42 * R), (1.0, 0.5, 0.1), white, bev=0.02, parent=root))
    xt = -LEN / 2 + 0.2; zt = 0.52 * R                       # the T-tail
    fin = _slab(f"{name} fin", [(xt + 1.9, 0, zt + 0.2), (xt + 0.1, 0, zt + 0.25)], [(xt + 0.35, 0, zt + 2.1), (xt - 0.75, 0, zt + 2.1)], 0.16, 0.1, navy, root)
    parts.append(fin); parts.append(K.box(f"{name} fin stripe", (xt + 0.35, 0, zt + 1.35), (1.2, 0.18, 0.1), red, bev=0.01, parent=root)); parts[-1].rotation_euler = (0, math.radians(38), 0)
    for sgn in (-1, 1):
        parts.append(_slab(f"{name} stabiliser", [(xt + 0.4, 0, zt + 2.12), (xt - 0.8, 0, zt + 2.12)], [(xt - 0.6, sgn * 1.75, zt + 2.16), (xt - 1.15, sgn * 1.75, zt + 2.16)], 0.1, 0.05, white, root))
    gears = []
    if gear:
        for gx, gy in ((LEN / 2 - 0.1 * LEN, 0.0), (xr - 0.3, -R * 0.9), (xr - 0.3, R * 0.9)):
            g = bpy.data.objects.new(f"{name} gear", None); bpy.context.collection.objects.link(g); g.parent = root; g.location = (gx, gy, -R * 0.9); q = gear_scale
            K.cyl(f"{name} gear strut", (0, 0, -0.3 * q), 0.05 * q, 0.6 * q, metal, parent=g)
            for s_ in (-1, 1): K.cyl(f"{name} gear wheel", (0, s_ * 0.1 * q, -0.6 * q), 0.17 * q, 0.09 * q, dark, rot=(math.radians(90), 0, 0), parent=g)
            gears.append(g)
    return dict(root=root, parts=parts, gears=gears, gear_h=R * 0.9 + 0.77 * gear_scale, **wings)


def _tree(o): return [o] + list(o.children_recursive)


def _runway(a, b, width=9.0):
    """the runway: black asphalt with its white centre dashes, lying in the snow"""
    rd = FX.road(a=a, b=b, width=width, line=False, shoulders=0.0, name="runway")
    A, B = Vector((a[0], a[1], 0)), Vector((b[0], b[1], 0)); dv = (B - A); n = int(dv.length // 4); yaw = math.atan2(dv.y, dv.x); wm = _mat("runway paint", "#E8E8E2", rough=0.7)
    for k in range(n):
        p = A + dv * ((k + 0.5) / n); o = K.box("runway dash", (p.x, p.y, 0.05), (1.8, 0.22, 0.012), wm, bev=0.0); o.rotation_euler = (0, 0, yaw)
    return rd


def _snowbank(s, x0, x1, y, seed=0, n=14):
    rnd = random.Random(seed); m = FX.ph_mat("snow_02", scale=1.5, name="snow bank")
    for k in range(n):
        r = rnd.uniform(0.35, 0.8); K.sph("snow bank", (rnd.uniform(x0, x1), y + rnd.uniform(-0.4, 0.4), r * 0.15), r, m, scale=(1.6, 1.0, 0.45))


def _bag(name, col, size=(0.3, 0.16, 0.38), handle=True):
    """a roller bag: a hard shell with ribs, two wheels and a pull handle; its origin is the top of the handle"""
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root); w, d, h = size
    m = _mat(f"bag shell {col}", col, rough=0.4); dk = _mat("bag trim", "#17181A", rough=0.5); mt = _mat("bag metal", "#B8BCC0", rough=0.3, metal=1.0)
    top = -0.34 if handle else 0.0
    K.box(name + " shell", (0, 0, top - h / 2), (w, d, h), m, bev=0.035, parent=root)
    for i in (-1, 0, 1): K.box(name + " rib", (i * w * 0.27, -d / 2 - 0.004, top - h / 2), (0.018, 0.012, h * 0.86), dk, bev=0.004, parent=root)
    for sx in (-1, 1): K.cyl(name + " wheel", (sx * w * 0.38, 0, top - h - 0.02), 0.035, 0.03, dk, rot=(0, math.radians(90), 0), parent=root)
    if handle:
        for sx in (-1, 1): K.cyl(name + " handle rod", (sx * 0.07, d * 0.3, -0.17), 0.008, 0.34, mt, parent=root)
        K.box(name + " grip", (0, d * 0.3, 0.0), (0.18, 0.03, 0.03), dk, bev=0.01, parent=root)
    return root


def _person(name, shirt, skin="#C99A7A", hair="#2A1C14", tail=False):
    """a passenger hanging upside down in a seat that hangs from the carpet: the origin is the hips; the thighs lie
    toward -Y, the body, head, hair and both arms hang straight down"""
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.6); hr = _mat(f"hair {hair}", hair, rough=0.7); tr = _mat("trousers", "#2B2F3A", rough=0.8); so = _mat("shoe", "#15161A", rough=0.5)
    K.box(name + " body", (0, 0.06, -0.24), (0.25, 0.14, 0.42), sh, bev=0.05, parent=root)
    K.sph(name + " head", (0, 0.03, -0.56), 0.1, sk, parent=root, seg=20, ring=12)
    K.sph(name + " hair", (0, 0.05, -0.6), 0.1, hr, scale=(1.02, 1.0, 0.8), parent=root, seg=20, ring=12)
    if tail: K.cyl(name + " long hair", (0, 0.08, -0.76), 0.045, 0.26, hr, parent=root, v=12)
    for sx in (-1, 1):
        K.cyl(name + " arm", (sx * 0.16, 0.0, -0.6), 0.036, 0.46, sh, parent=root, v=12)
        K.sph(name + " hand", (sx * 0.16, 0.0, -0.86), 0.045, sk, parent=root, seg=12, ring=8)
        K.cyl(name + " thigh", (sx * 0.07, -0.16, 0.0), 0.055, 0.34, tr, rot=(math.radians(90), 0, 0), parent=root, v=12)
        K.cyl(name + " shin", (sx * 0.07, -0.33, 0.1), 0.045, 0.26, tr, parent=root, v=12)
        K.box(name + " shoe", (sx * 0.07, -0.38, 0.24), (0.08, 0.2, 0.06), so, bev=0.02, parent=root)
    K.box(name + " lap belt", (0, -0.06, -0.02), (0.3, 0.2, 0.03), _mat("belt strap", "#1B1C1E", rough=0.7), bev=0.005, parent=root)
    bu = K.box(name + " buckle", (0, -0.15, -0.035), (0.07, 0.02, 0.05), _mat("belt buckle", "#C9CCD0", rough=0.25, metal=1.0), bev=0.004, parent=root)
    return root, bu


def _windsock(name):
    """a windsock on a hand pole, blown out stiff along +X; origin where he grips it. Returns (root, sock)"""
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    K.cyl(name + " pole", (0, 0, 0.25), 0.014, 1.0, _mat("sock pole", "#D8DADC", rough=0.35, metal=1.0), parent=root, v=12)
    sock = bpy.data.objects.new(name + " sock", None); bpy.context.collection.objects.link(sock); sock.parent = root; sock.location = (0, 0, 0.72)
    og = _mat("sock orange", "#E8641A", rough=0.8); wh = _mat("sock white", "#F1F1EC", rough=0.8); n = 14; L = 0.62; r0, r1 = 0.1, 0.045
    for b in range(4):
        xa, xb = L * b / 4, L * (b + 1) / 4; ra, rb = r0 + (r1 - r0) * b / 4, r0 + (r1 - r0) * (b + 1) / 4; vs = []
        for x, r in ((xa, ra), (xb, rb)):
            for j in range(n): a = 2 * math.pi * j / n; vs.append((x + 0.02, r * math.cos(a), r * math.sin(a)))
        _mesh(f"{name} band {b}", vs, [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)], og if b % 2 == 0 else wh, sock, smooth=True)
    return root, sock


def _board(name, lines, w=0.9, h=0.42, sizes=None, col="#F6F4EC", ink="#0C0C0C", parent=None, th=0.02):
    """a light board with dark words on its -Y face; its origin is its centre. Returns (root, texts)"""
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    if parent is not None: root.parent = parent
    K.box(name + " card", (0, 0, 0), (w, th, h), _mat(f"{name} card", col, rough=0.6), bev=0.006, parent=root)
    im = _mat("board ink", ink, rough=0.6); n = len(lines); out = []; z = h / 2
    sizes = sizes or [h / n * 0.7] * n; tot = sum(sizes) * 1.25; z = tot / 2
    for wd, sz in zip(lines, sizes):
        z -= sz * 1.25 / 2; out.append(K.text(f"{name} {wd}", wd, (0, -th / 2 - 0.004, z), sz, (math.radians(90), 0, 0), im, extrude=0.003, parent=root)); z -= sz * 1.25 / 2
    return root, out


def shot1():
    """the runway: the jet lies on its roof in the snow, one wing gone, burning at the root; he has just walked out of it,
    pulling his bag, and looks back"""
    s = D.Shot(globals(), "runway_wreck"); s.sky("heavy", sun_az=40); s.ground("snow", area=(-26, 26, -8, 44), relief=0.03)
    s.hero(u=0.28, height=0.3, face_v=0.34, cam_h=0.5)
    _runway((-26, 8.6), (26, 8.6), width=12.0); _snowbank(s, -9, -3, 3.4, seed=1)
    j = jet("wreck", right_wing=False, gear=True, gear_scale=2.1, word="FLIGHT 4819"); j["root"].scale = (1.1, 1.1, 1.1); j["root"].location = (3.4, 8.9, R * 1.1 + 0.02); j["root"].rotation_euler = (math.radians(152), 0, math.radians(198))
    bpy.context.view_layer.update()
    base = (5.6, 7.3, 0.0)
    fr = s.kit("fire", base=base, w=2.6, h=2.6, smoke=9.0, lean=(0.45, 0.1), seed=3.0, keys=[(0.0, 1.0), (s.T(0.5), 0.9), (s.T(1.0), 0.6)])
    s.kit("smoke_column", base=(6.0, 8.6, 0.4), w=1.4, h=10.0, lean=(0.4, 0.1), dens=1.4, seed=5.0)
    foam = _mat("fire foam", "#F4F6F7", rough=0.8)
    for k in range(9): K.sph("foam", (-1.8 + 0.5 * k + (k % 3) * 0.2, 4.3 + (k % 4) * 0.3, 0.04), 0.35, foam, scale=(1.5, 1.0, 0.18))
    rnd = random.Random(2); sm = _mat("scorched metal", "#2A2B2D", rough=0.6, metal=0.6)
    for k in range(10): K.box("wreck scrap", (rnd.uniform(-2.5, 4.5), rnd.uniform(4.4, 6.6), 0.03), (rnd.uniform(0.1, 0.4), rnd.uniform(0.08, 0.3), 0.02), sm, bev=0.004).rotation_euler = (0, 0, rnd.uniform(0, 3))
    bag = _bag("his roller bag", "#C8372D"); bag.location = (-0.42, 0.5, 0.77)
    toy = jet("the model jet"); hand = bpy.data.objects.new("model jet in his hand", None); bpy.context.collection.objects.link(hand)
    toy["root"].parent = hand; toy["root"].scale = (0.048,) * 3; toy["root"].rotation_mode = 'XYZ'      # he shows what it did: right way up, then over onto its roof
    s.move(toy["root"], [(0.0, (0, 0, 0.1), (0, 0, 20)), (0.1, (0, 0, 0.1), (0, 0, 20)), (0.24, (0, 0, 0.1), (180, 0, 20)), (1.0, (0, 0, 0.1), (180, 0, 20))])
    s.handle(hand, [(0.0, (0.5, 0.8, -0.4)), (0.1, (0.55, 0.8, -0.3)), (0.24, (0.55, 0.8, -0.22)), (0.6, (0.55, 0.85, -0.3)), (1.0, (0.55, 0.8, -0.26))], side="R", back=None, under=0.0)
    s.shake(0.3, amp=0.008, dur=0.4)
    s.act([(0.02, "whoa"), (0.12, "look", "lens"), (0.3, "look", j["root"]), (0.4, "alarmed"), (0.6, "look", "lens"), (0.72, "worried"), (0.86, "look", j["root"])])
    s.happens("a white passenger jet lies upside down on its roof on a snowy runway, one wing torn off, burning and smoking; he holds a model of it and turns the model over onto its roof", _tree(j["root"])[:8] + _tree(hand)[:6] + [fr["volume"]], 0.0, 0.95, moves=_tree(hand)[:6])
    return s.done()


def shot2():
    """the touchdown: the jet drops onto the runway beside him far too fast, its right gear folds, the right wing tears
    off in a ball of fire and skids to his feet, and the rest rolls onto its roof"""
    s = D.Shot(globals(), "hard_landing"); s.sky("evening", sun_az=-70); s.ground("snow", area=(-30, 30, -8, 44), relief=0.03, seed=4)
    s.hero(u=0.24, height=0.27, face_v=0.36, cam_h=0.5)
    ry = 7.4; _runway((-30, ry), (30, ry), width=10.0); _snowbank(s, -10, 10, 2.6, seed=6)
    j = jet("lander", gear=True); root = j["root"]; gh = j["gear_h"]; root.rotation_mode = 'XYZ'
    t_td, t_tear, t_roof = 0.2, 0.36, 0.78
    s.move(root, [(0.0, (-9.0, ry, gh + 3.0), (0, 6, 0)), (t_td, (-1.6, ry, gh), (-7.5, -3, 0)), (t_tear, (1.2, ry, R + 0.35), (-22, 0, 0)), (0.56, (3.8, ry + 0.2, R + 0.5), (-95, 0, 6)), (t_roof, (6.0, ry + 0.4, R + 0.02), (-180, 0, 14)), (1.0, (6.6, ry + 0.45, R + 0.02), (-180, 0, 16))], ease=False)
    for g in j["gears"][1:2]:                                # the right main gear folds on touchdown
        s.appear(g, t_td + 0.02, show=False)
    for g in j["gears"]: s.appear(g, t_tear + 0.05, show=False)
    s.appear(j["wingR"], t_tear, show=False)
    loose = jet("torn wing only", left_wing=False); keep = set(_tree(loose["wingR"]))
    for o in _tree(loose["root"]):
        if o not in keep and o.type == 'MESH': bpy.data.objects.remove(o)
    lw = loose["root"]; lw.rotation_mode = 'XYZ'
    s.sc.frame_set(D._F(s.T(t_tear))); bpy.context.view_layer.update(); p0 = root.matrix_world.translation.copy()
    s.move(lw, [(0.0, p0, (-22, 0, 0)), (t_tear, p0, (-22, 0, 0)), (0.6, (2.6, ry - 2.6, 0.5), (-6, 4, -50)), (0.74, (3.0, ry - 3.0, 0.42), (-2, 2, -64)), (1.0, (3.0, ry - 3.0, 0.42), (-2, 2, -64))], ease=False)
    s.appear(lw, t_tear)
    fb = (1.2, ry - 1.4, 0.0)
    fr = s.kit("fire", base=fb, w=2.6, h=2.2, smoke=7.0, lean=(0.5, 0.0), seed=2.0, keys=[(0.0, 0.0), (s.T(t_tear), 0.0), (s.T(t_tear + 0.05), 1.0), (s.T(0.7), 0.75), (s.T(1.0), 0.55)])
    s.flash(Vector((1.2, ry - 1.2, 1.0)), t_tear, power=2500.0, dur=0.4, r=0.6)
    snow = FX.ph_mat("snow_02", scale=1.0, name="snow spray"); sm = _mat("scorched metal", "#2A2B2D", rough=0.6, metal=0.6)
    sp = s.debris(Vector((-1.6, ry - 0.8, 0.1)), 60, t_td, snow, speed=3.2, size=(0.03, 0.09), seed=3, up=1.3)
    sc = s.debris(Vector((1.2, ry - 1.2, 0.4)), 34, t_tear, sm, speed=4.0, size=(0.03, 0.1), seed=5, up=1.2)
    s.shake(t_td, amp=0.03, dur=0.5); s.shake(t_tear, amp=0.035, dur=0.6)
    pole, sock = _windsock("his windsock"); sock.rotation_mode = 'XYZ'; rnd = random.Random(7)     # the gusts: the sock stands out stiff and whips
    for f in range(1, s.NF + 1, 3):
        sock.rotation_euler = (0, math.radians(rnd.uniform(-16, 10)), math.radians(rnd.uniform(-22, 22))); sock.keyframe_insert("rotation_euler", frame=f)
    s.handle(pole, [(0.0, (0.35, 0.35, 0.1)), (t_td, (0.35, 0.4, 0.2)), (t_tear + 0.05, (0.3, 0.3, 0.0)), (1.0, (0.3, 0.35, 0.05))], side="L", back=None, under=0.0); ws = _tree(pole)
    s.act([(0.02, "look", root), (0.1, "worried"), (t_td, "alarmed"), (t_tear, "whoa"), (0.4, "look", lw), (0.55, "look", root), (0.7, "alarmed"), (0.86, "look", "lens")])
    s.happens("a white passenger jet slams down onto a snowy runway beside him, its right landing gear folds, the right wing tears off in a ball of fire and skids toward him, and the jet rolls over onto its roof", _tree(root)[:6] + _tree(lw) + [fr["volume"]] + ws, 0.0, 0.9, moves=_tree(root)[:6] + _tree(lw) + ws)
    return s.done()


def shot3():
    """inside the upside-down cabin: the seats hang from what is now the ceiling, belts dangling; bags rain down round him,
    and he reaches up and unclips a belt"""
    h = 1.6; x0, x1, y0, y1 = -1.0, 1.0, -3.4, 5.2
    s = D.Shot(globals(), "cabin_upside_down"); rm = s.room(floor="white_plaster_02", tint="#D5DADF", w=(x0, x1), d=(y0, y1), h=h, window=None, sky="heavy", sun_az=160, lamp=110.0, floor_tile=1.4)
    s.hero(u=0.42, height=0.37, face_v=0.5, cam_h=0.6, yaw=14)
    carpet = FX.ph_mat("dirty_carpet", scale=1.0, tint="#8A2F2A", name="cabin carpet"); K.box("cabin carpet (overhead)", (0, (y0 + y1) / 2, h - 0.012), (x1 - x0, y1 - y0, 0.02), carpet, bev=0.0)
    cloth = FX.ph_mat("denim_fabric", scale=0.5, tint="#3F68B0", name="seat cloth"); frame = _mat("seat frame", "#8E9296", rough=0.35, metal=1.0); strap = _mat("belt strap", "#1B1C1E", rough=0.7); buckle = _mat("belt buckle", "#C9CCD0", rough=0.25, metal=1.0)
    plastic = _mat("cabin plastic", "#E4E6E8", rough=0.45); lit = _mat("cabin window light", "#BFD6F2", rough=0.4, emit=5.0); strip = _mat("cabin strip light", "#FFF3D8", rough=0.4, emit=7.0)
    belts = []; seats = []; people = []; shirts = ("#C8372D", "#E0B030", "#2E8B57", "#E8E8E8", "#7A3B8F", "#E07020", "#3A7BD5", "#D05080")
    yy = 0.25
    while yy < y1 - 0.3:                                     # rows: two seats a side, hung by their legs from the carpet, facing the lens
        for sx in (-1, 1):
            for k in (0, 1):
                x = sx * (0.42 + 0.34 * k); zp = h - 0.34
                for lx in (-0.12, 0.12): K.box("seat leg", (x + lx, yy, h - 0.17), (0.025, 0.3, 0.32), frame, bev=0.004)
                pan = K.box("seat pan", (x, yy, zp), (0.3, 0.36, 0.09), cloth, bev=0.03); bk = K.box("seat back", (x, yy + 0.2, zp - 0.36), (0.3, 0.08, 0.66), cloth, bev=0.035)
                K.box("seat headrest", (x, yy + 0.17, zp - 0.64), (0.22, 0.06, 0.14), _mat("headrest cover", "#DDE1E6", rough=0.6), bev=0.02)
                seats.append((pan, bk))
                if yy < 2.3:                                 # the people: hung by their lap belts, heads down, arms down
                    n = len(people); pr, bu = _person(f"passenger {n}", shirts[n % len(shirts)], skin=("#C99A7A", "#8A5A3C", "#E3B594")[n % 3], hair=("#2A1C14", "#6B4A2A", "#111111", "#B58A3C")[n % 4], tail=n % 3 == 1)
                    pr.location = (x, yy - 0.02, zp - 0.07); pr.rotation_mode = 'XYZ'; people.append((pr, bu)); continue
                for bx in (-0.09, 0.09):
                    ln = 0.2 + 0.08 * ((int(yy * 7) + k) % 3); st = K.box("belt strap", (x + bx, yy - 0.1, zp - 0.05 - ln / 2), (0.028, 0.006, ln), strap, bev=0.0)
                    bu = K.box("belt buckle", (x + bx, yy - 0.1, zp - 0.07 - ln), (0.045, 0.012, 0.05), buckle, bev=0.004); belts.append((st, bu))
        yy += 0.66
    for sx in (-1, 1):                                       # the overhead bins, now along the floor, and the windows, and the strip lights
        K.box("overhead bin", (sx * (x1 - 0.2), (y0 + y1) / 2, 0.16), (0.4, y1 - y0, 0.32), plastic, bev=0.03)
        K.box("aisle floor light (overhead now)", (sx * 0.2, (y0 + y1) / 2, h - 0.03), (0.03, y1 - y0, 0.02), strip, bev=0.0)
        yq = -0.6
        while yq < y1: K.sph("reading light", (sx * 0.5, yq, 0.004), 0.05, strip, scale=(1, 1, 0.15), seg=12, ring=6); K.sph("air vent", (sx * 0.5, yq + 0.14, 0.004), 0.04, _mat("vent grey", "#7C8085", rough=0.5), scale=(1, 1, 0.3), seg=12, ring=6); yq += 0.66
        y = -0.7
        while y < y1: K.sph("cabin window", (sx * (x1 - 0.005), y, h - 0.78), 0.12, lit, scale=(0.12, 0.8, 1.15)); y += 0.66
    K.box("cabin end wall", (0, y1 - 0.05, h / 2), (x1 - x0, 0.06, h), plastic, bev=0.0); K.box("cabin doorway", (0, y1 - 0.09, h * 0.52), (0.5, 0.04, 1.2), _mat("jet dark", "#101214", rough=0.6), bev=0.02)
    ex = _mat("exit sign green", "#18D060", rough=0.4, emit=9.0); sg = K.box("exit sign", (0, y1 - 0.1, 0.32), (0.5, 0.03, 0.17), _mat("exit sign case", "#0E3A20", rough=0.5), bev=0.01)
    K.text("exit sign word", "EXIT", (0, y1 - 0.12, 0.32), 0.12, (math.radians(90), math.radians(180), 0), ex, extrude=0.004)      # upside down, like everything else
    s.glow(Vector((0.92, 1.4, 0.8)), power=30.0, col=(1.0, 0.5, 0.18), keys=[(0.0, 0.5), (0.2, 1.0), (0.35, 0.6), (0.5, 1.0), (0.7, 0.7), (1.0, 1.0)], r=0.3, name="fire outside")
    rnd = random.Random(8); bags = []
    cols = ("#C8372D", "#2E6B4A", "#D9A520", "#5B5F66", "#7A3B8F", "#1F6FB5", "#B5651D")
    for k in range(4):                                       # what was in the bins and on the laps comes down round him
        b = _bag(f"falling bag {k}", cols[k], size=(rnd.uniform(0.22, 0.32), 0.15, rnd.uniform(0.26, 0.36)), handle=False)
        x = rnd.choice((-1, 1)) * rnd.uniform(0.3, 0.62); y = rnd.uniform(-0.9, 1.9)
        if abs(x) < 0.34 and abs(y) < 0.3: x = 0.5
        b.rotation_euler = (rnd.uniform(0, 1), rnd.uniform(0, 1), rnd.uniform(0, 3)); t0 = 0.02 + 0.035 * k
        s.fall(b, (x, y, h - 0.5), (x, y, 0.36 if abs(x) > 0.55 else 0.2), t0, t0 + 0.11, spin=(rnd.uniform(60, 200), rnd.uniform(-90, 90), rnd.uniform(-60, 60)), bounce=0.05); bags.append(b)
    who, target = min(people, key=lambda q: (q[0].location - Vector((0.42, 0.25, h))).length)      # the one he lets down
    bpy.context.view_layer.update(); bp = target.matrix_world.translation.copy(); hp0 = tuple(who.location)
    s.data.reach("R", lambda t: bp, s.T(0.4), s.T(0.6), back=0.3)
    s._held = getattr(s, "_held", []) + [("R", s.T(0.4) - 0.5, s.T(0.6) + 0.3)]; s.grips = tuple(s.grips) + (target.name,)
    s.move(who, [(0.0, hp0, (0, 0, 0)), (0.58, hp0, (0, 0, 0)), (0.66, (hp0[0] + 0.12, hp0[1] - 0.2, 0.75), (0, 90, 0)), (0.74, (hp0[0] + 0.2, hp0[1] - 0.35, 0.32), (0, 180, 0)), (1.0, (hp0[0] + 0.2, hp0[1] - 0.35, 0.32), (0, 180, 0))], ease=False)
    cush = who
    s.shake(0.03, amp=0.02, dur=0.6)
    s.act([(0.02, "whoa"), (0.1, "look", bags[2]), (0.2, "alarmed"), (0.34, "look", target), (0.42, "determined"), (0.62, "surprised"), (0.7, "look", who), (0.82, "look", "lens"), (0.9, "worried")])
    s.happens("inside an upside-down airliner cabin the passengers hang head down from seats that hang from the carpet overhead, arms dangling; he reaches up, unclips one passenger's seat belt, and that passenger drops down and lands the right way up", _tree(who)[:6] + [p for p, _ in people[:5]] + bags, 0.02, 0.85, moves=_tree(who)[:6] + bags)
    return s.done()


def shot4():
    """the fire line: beside the upside-down fuselage he holds a fire hose on the burning fuel, the white stream arcs
    into it and the flames go down; bags and footprints lead away from the open door"""
    s = D.Shot(globals(), "foam_line"); s.sky("dusk", sun_az=110); s.ground("snow", area=(-26, 26, -8, 40), relief=0.03, seed=9)
    s.hero(u=0.24, height=0.3, face_v=0.36, cam_h=0.5)
    _runway((-26, 7.6), (26, 7.6), width=10.0)
    j = jet("roof down", right_wing=False, door=True, gear=True); j["root"].location = (2.8, 6.4, R + 0.02); j["root"].rotation_euler = (math.radians(180), 0, math.radians(196))
    fb = Vector((2.3, 4.9, 0.0))
    fr = s.kit("fire", base=tuple(fb), w=2.0, h=1.7, smoke=6.0, lean=(0.4, 0.05), seed=4.0, keys=[(0.0, 1.0), (s.T(0.2), 1.0), (s.T(0.55), 0.45), (s.T(0.8), 0.08), (s.T(1.0), 0.0)])
    st = s.kit("steam", base=tuple(fb), w=1.8, h=4.5, keys=[(0.0, 0.0), (s.T(0.2), 0.0), (s.T(0.4), 0.8), (s.T(0.8), 1.0), (s.T(1.0), 0.7)], lean=(0.3, 0.0), dens=3.0, seed=6.0)
    brass = _mat("hose brass", "#C9A23A", rough=0.3, metal=1.0); redh = _mat("fire hose red", "#B3201E", rough=0.6)
    noz = bpy.data.objects.new("fire hose nozzle", None); bpy.context.collection.objects.link(noz)
    aim = Vector((0.75, 0.55, 0.22)).normalized(); q = Vector((0, 0, 1)).rotation_difference(aim).to_euler()
    K.cyl("nozzle barrel", tuple(aim * 0.12), 0.03, 0.3, brass, rot=tuple(q), parent=noz); K.cyl("nozzle collar", tuple(aim * -0.02), 0.042, 0.06, redh, rot=tuple(q), parent=noz)
    dn = Vector((-0.25, -0.2, -0.95)).normalized(); q2 = Vector((0, 0, 1)).rotation_difference(dn).to_euler()
    K.cyl("hose line", tuple(aim * -0.05 + dn * 0.45), 0.024, 0.9, redh, rot=tuple(q2), parent=noz)
    hold = (0.6, 0.6, 0.15)
    s.handle(noz, [(0.0, hold), (0.5, (0.65, 0.6, 0.25)), (1.0, hold)], side="R", back=None, under=0.0)
    s.sc.frame_set(D._F(s.T(0.3))); bpy.context.view_layer.update(); tip = noz.matrix_world.translation + aim * 0.3
    water = _mat("hose water", "#EAF3F8", rough=0.2); drops = []; rnd = random.Random(3); NF = s.NF
    f0 = D._F(s.T(0.14)); f1 = D._F(s.T(0.9)); flight = int(0.55 * D.FPS)
    for k in range(170):                                      # the stream: drops leave the nozzle one after another and arc into the fire
        d = K.sph(f"hose drop {k}", tuple(tip), rnd.uniform(0.04, 0.075), water, seg=10, ring=6); fa = f0 + int((f1 - f0) * k / 170); end = fb + Vector((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.4, 0.4), rnd.uniform(0.1, 0.9)))
        d.hide_render = True; d.keyframe_insert("hide_render", frame=max(1, fa - 1)); d.hide_render = False; d.keyframe_insert("hide_render", frame=fa)
        for f in range(fa, min(NF, fa + flight) + 1):
            u = (f - fa) / flight; d.location = tip.lerp(end, u) + Vector((0, 0, 0.7 * 4 * u * (1 - u))); d.keyframe_insert("location", frame=f)
        d.hide_render = True; d.keyframe_insert("hide_render", frame=min(NF, fa + flight + 1)); drops.append(d)
    rnd = random.Random(5); pm = _mat("footprint", "#8FA0AE", rough=0.9)
    for k in range(14): K.sph("footprint", (-0.6 - 0.45 * k + rnd.uniform(-0.1, 0.1), 5.0 - 0.12 * k + (0.14 if k % 2 else -0.14), 0.035), 0.09, pm, scale=(1.5, 0.8, 0.1))
    for k, c in enumerate(("#2E6B4A", "#D9A520", "#1F6FB5")):
        b = _bag(f"left behind {k}", c, handle=False); b.location = (-1.6 - 1.1 * k, 5.6 + 0.3 * k, 0.2); b.rotation_euler = (math.radians(90), 0, 0.7 * k)
    s.act([(0.02, "look", fr["volume"]), (0.1, "determined"), (0.4, "look", fr["volume"]), (0.6, "look", "lens"), (0.7, "look", fr["volume"]), (0.84, "happy"), (0.92, "look", "lens")])
    s.happens("beside a passenger jet lying on its roof in the snow he holds a fire hose on burning fuel; the white stream arcs into the flames and they die down into steam; bags and footprints lead away from the jet's open door", _tree(noz) + drops[:12] + [fr["volume"], st["volume"]] + _tree(j["root"])[:5], 0.1, 0.92, moves=drops + [fr["volume"]])
    return s.done()


def shot5():
    """the terminal: a jet stands outside the big window; a cheque for $30,000 drops into his hand, he holds it up beside
    his boarding pass, and banknotes come down round him"""
    s = D.Shot(globals(), "terminal_gate"); rm = s.room(floor="concrete_floor_02", tint="#E6ECF1", w=(-2.6, 2.8), d=(-3.6, 2.3), h=1.95, window=(-0.5, 2.5), sky="day", sun_az=-150, lamp=150.0, floor_tile=1.6)
    s.hero(u=0.27, height=0.33, face_v=0.5, cam_h=0.55)
    j = jet("at the gate", gear=True); j["root"].location = (3.2, 9.5, j["gear_h"]); j["root"].rotation_euler = (0, 0, math.radians(205))
    apron = FX.ph_mat("asphalt_02", scale=1.6, name="apron"); K.box("apron", (0, 16, -0.03), (60, 26, 0.04), apron, bev=0.0)
    for k, x in enumerate((-2.0, -1.4)): s.model("plastic_monobloc_chair_01", at=(x, 1.6, 0), yaw=180 + 8 * k)
    s.model("potted_plant_02", at=(-2.2, 0.4, 0))
    chq, txt = _board("cheque", ["PAY EACH PASSENGER", "$30,000"], w=0.8, h=0.36, sizes=[0.04, 0.15], col="#F4F8EE")
    K.box("cheque band", (0, -0.012, -0.15), (0.8, 0.004, 0.03), _mat("cheque band", "#2E7D4F", rough=0.6), bev=0.0, parent=chq)
    for o in chq.children: o.location.x += 0.42
    hold = (0.35, 0.8, 1.0)
    hp = s.hand_point("R", hold, 0.3) + Vector((0, 0, 0.2))
    s.fall(chq, (hp.x, hp.y, 2.4), tuple(hp), 0.06, 0.28, spin=(0, 0, 0))
    s.handle(chq, [(0.28, hold), (0.5, (0.35, 0.8, 1.08)), (1.0, (0.35, 0.8, 1.05))], side="R", back=None, under=0.2)
    bp, _ = _board("boarding pass", ["BOARDING", "PASS"], w=0.34, h=0.18, sizes=[0.04, 0.05], col="#FFFFFF")
    s.handle(bp, [(0.0, (0.7, 0.05, -0.35)), (0.5, (0.7, 0.05, -0.35)), (0.64, (0.8, 0.05, -0.15)), (1.0, (0.8, 0.05, -0.15))], side="L", back=None, under=0.09)
    note = _mat("banknote", "#6FA57A", rough=0.7); rnd = random.Random(12); notes = []
    for k in range(46):
        n = K.box(f"banknote {k}", (0, 0, 0), (0.13, 0.058, 0.003), note, bev=0.0)
        x = rnd.uniform(-1.4, 2.2); y = rnd.uniform(-0.9, 1.6)
        if abs(x) < 0.35 and abs(y) < 0.3: x += 0.6
        n.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3)); t0 = 0.3 + 0.011 * k
        s.fall(n, (x + rnd.uniform(-0.3, 0.3), y, 1.9), (x, y, 0.01), t0, t0 + rnd.uniform(0.22, 0.34), spin=(rnd.uniform(200, 500), rnd.uniform(100, 300), rnd.uniform(-200, 200))); notes.append(n)
    for n in notes: n.keyframe_insert("rotation_euler", frame=1)
    s.act([(0.02, "look", chq), (0.28, "surprised"), (0.36, "look", chq), (0.46, "happy"), (0.6, "look", bp), (0.7, "worried"), (0.8, "look", chq), (0.9, "look", "lens")])
    s.happens("in an airport terminal with a jet outside the window, a cheque reading $30,000 drops into his raised hand, he holds it beside his boarding pass, and banknotes flutter down round him", _tree(chq) + _tree(bp) + notes[:10], 0.06, 0.9, moves=_tree(chq) + notes + _tree(bp))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
