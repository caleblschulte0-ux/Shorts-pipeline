"""the video call where every face was fake (Hong Kong, 2024): a daily-pipeline short staged with store/director.py.
Five beats, five BUILT places, one locked lens each. Data is the worker: the faces fall off the call and he catches
one, he bins the email he doubted, he presses the button that sends the money, he lifts a fresh face off the machine
that prints them, and he cannot tell which of two calls from mom is real."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent is not None: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _put(root, loc=(0, 0, 0), yaw=0.0, scale=1.0, parent=None):
    """K.* builds children at ABSOLUTE positions, so a thing is built at the origin and only then stood where it goes"""
    if parent is not None: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw)); root.scale = (scale,) * 3 if not isinstance(scale, tuple) else scale
    bpy.context.view_layer.update(); return root


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


INK = lambda: _mat("board ink #0C0C0C", "#0C0C0C", rough=0.6)
RED = lambda: _mat("alarm red", "#D0201A", rough=0.45)
STEEL = lambda: _mat("brushed steel", "#AEB4BA", rough=0.3, metal=1.0)
DARK = lambda: _mat("device black", "#15171B", rough=0.45)

# who is on the call: name, skin, hair, shirt, hair style
PEOPLE = [("BOSS", "#E2B48C", "#5A5F66", "#1F3A5F", "side"), ("AMY", "#F0C8A8", "#C8872E", "#B8324A", "long"),
          ("RAJ", "#B98558", "#17130F", "#2E7D5B", "short"), ("TOM", "#F2D2B6", "#7A4A22", "#6B4FA0", "short")]
MOM = ("MOM", "#EFC6A6", "#C9CCD2", "#B55A8A", "bun")


def _board(name, lines, w=0.9, h=0.42, sizes=None, col="#F6F4EC", ink="#0C0C0C", parent=None, th=0.02):
    """a light board with dark words on its -Y face; its origin is its centre. Returns (root, texts)"""
    root = _E(name, parent)
    K.box(name + " card", (0, 0, 0), (w, th, h), _mat(f"card {col}", col, rough=0.6), bev=0.006, parent=root)
    im = _mat(f"board ink {ink}", ink, rough=0.6); n = len(lines); out = []
    sizes = sizes or [h / n * 0.7] * n; z = sum(sizes) * 1.25 / 2
    for wd, sz in zip(lines, sizes):
        z -= sz * 1.25 / 2; out.append(K.text(f"{name} {wd}", wd, (0, -th / 2 - 0.004, z), sz, (RAD(90), 0, 0), im, extrude=0.003, parent=root)); z -= sz * 1.25 / 2
    return root, out


def face_mask(name, who, r=0.1):
    """a person's FACE as a rubber mask: the whole head as a shell, skin, hair, eyes, brows, a smile. Looks along
    local -Y; origin at the head's centre. It sits over a dummy head of radius r and comes off in one piece."""
    _, skin, hair, _, style = who
    root = _E(name); sk = _mat(f"skin {skin}", skin, rough=0.55); hr = _mat(f"hair {hair}", hair, rough=0.7)
    dk = _mat("eye dark", "#1B1410", rough=0.3); wh = _mat("eye white", "#F7F5F0", rough=0.3); lip = _mat("smile", "#8A2F2A", rough=0.5)
    K.sph(name + " head", (0, 0, 0), r * 1.06, sk, scale=(1, 1, 1.08), parent=root, seg=28, ring=16)
    K.sph(name + " hair", (0, r * 0.22, r * 0.36), r * 1.1, hr, scale=(1.02, 1.0, 0.92), parent=root, seg=28, ring=16)
    if style == "long":
        for sx in (-1, 1): K.capsule(name + " hair side", (sx * r * 0.95, r * 0.15, r * 0.3), (sx * r * 1.0, r * 0.2, -r * 1.1), r * 0.3, hr, parent=root, seg=12)
    if style == "side": K.sph(name + " hair part", (r * 0.35, -r * 0.45, r * 0.82), r * 0.5, hr, scale=(1.3, 0.9, 0.5), parent=root, seg=16, ring=10)
    if style == "bun": K.sph(name + " hair bun", (0, r * 0.35, r * 1.3), r * 0.42, hr, parent=root, seg=16, ring=10)
    for sx in (-1, 1):
        K.sph(name + " eye white", (sx * r * 0.36, -r * 0.93, r * 0.18), r * 0.2, wh, scale=(1, 0.5, 1.1), parent=root, seg=14, ring=8)
        K.sph(name + " eye", (sx * r * 0.36, -r * 1.02, r * 0.17), r * 0.1, dk, parent=root, seg=12, ring=8)
        K.capsule(name + " brow", (sx * r * 0.2, -r * 0.98, r * 0.46), (sx * r * 0.54, -r * 0.9, r * 0.5), r * 0.045, hr, parent=root, seg=8)
        K.sph(name + " ear", (sx * r * 1.05, r * 0.05, r * 0.05), r * 0.2, sk, scale=(0.5, 0.8, 1), parent=root, seg=12, ring=8)
    K.sph(name + " nose", (0, -r * 1.08, -r * 0.05), r * 0.13, sk, parent=root, seg=12, ring=8)
    pts = [Vector((r * 0.4 * math.sin(a), -r * (1.02 - 0.1 * abs(math.sin(a))), -r * (0.5 - 0.14 * (1 - math.cos(a))))) for a in (RAD(k) for k in (-90, -45, 0, 45, 90))]
    for p, q in zip(pts, pts[1:]): K.capsule(name + " smile", tuple(p), tuple(q), r * 0.05, lip, parent=root, seg=8)
    if style == "bun":                                       # mom wears glasses
        for sx in (-1, 1):
            for a in range(0, 360, 30):
                p = Vector((sx * r * 0.36 + r * 0.27 * math.cos(RAD(a)), -r * 1.06, r * 0.18 + r * 0.27 * math.sin(RAD(a)))); q = Vector((sx * r * 0.36 + r * 0.27 * math.cos(RAD(a + 30)), -r * 1.06, r * 0.18 + r * 0.27 * math.sin(RAD(a + 30))))
                K.capsule(name + " glasses", tuple(p), tuple(q), r * 0.03, dk, parent=root, seg=6)
        K.capsule(name + " glasses bridge", (-r * 0.09, -r * 1.08, r * 0.2), (r * 0.09, -r * 1.08, r * 0.2), r * 0.03, dk, parent=root, seg=6)
    return root


def dummy(name, who, r=0.1, parent=None):
    """what is under the face: a bare grey machine head, one red lens for an eye, seams, a speaker grille, on the
    person's own shoulders. Looks along local -Y; origin at the head's centre."""
    root = _E(name); g = _mat("dummy grey", "#8C9299", rough=0.35, metal=0.6); dk = DARK(); sh = _mat(f"shirt {who[3]}", who[3], rough=0.7)
    K.sph(name + " head", (0, 0, 0), r, g, scale=(1, 1, 1.08), parent=root, seg=28, ring=16)
    K.cyl(name + " lens ring", (0, -r * 0.9, r * 0.2), r * 0.3, r * 0.2, dk, rot=(RAD(90), 0, 0), parent=root, v=20)
    K.sph(name + " lens", (0, -r * 0.99, r * 0.2), r * 0.17, _mat("lens red", "#FF2A1A", rough=0.2, emit=6.0), parent=root, seg=14, ring=8)
    for k in (-1, 0, 1): K.box(name + " grille", (k * r * 0.2, -r * 0.93, -r * 0.42), (r * 0.1, r * 0.12, r * 0.3), dk, bev=0.002, parent=root)
    K.cyl(name + " seam", (0, 0, r * 0.62), r * 0.82, r * 0.03, dk, parent=root, v=24, bev=0.0)
    K.capsule(name + " neck", (0, 0, -r * 0.8), (0, 0, -r * 1.5), r * 0.36, g, parent=root, seg=12)
    K.box(name + " shoulders", (0, 0, -r * 2.25), (r * 3.0, r * 1.3, r * 1.5), sh, bev=r * 0.4, parent=root)
    if parent is not None: root.parent = parent
    return root


def call_screen(name, people, tw=0.6, th=0.5, r=0.14):
    """a wall screen with a video call on it: a dark frame, one lit tile a person (a dummy in each: the faces are
    separate, see face_mask), a name plate under each and a red FAKE plate behind it, a bar of call buttons.
    Faces local -Y; origin at the screen's centre. Returns dict(root, heads=[local points], real=[plates], fake=[plates])"""
    root = _E(name); n = len(people); cols = 2; rows = (n + 1) // 2; gap = 0.05; bar = 0.16
    W = cols * tw + (cols + 1) * gap; H = rows * th + (rows + 1) * gap + bar
    K.box(name + " frame", (0, 0.04, 0), (W + 0.08, 0.08, H + 0.08), DARK(), bev=0.02, parent=root)
    K.box(name + " glass", (0, 0.0, 0), (W, 0.02, H), _mat("screen black", "#0B0D11", rough=0.2), bev=0.0, parent=root)
    tints = ("#5E86B8", "#C99A5A", "#6FA58A", "#9A86C2", "#B88A9A")
    heads, real, fake = [], [], []
    for k, who in enumerate(people):
        c, rw = k % cols, k // cols
        x = -W / 2 + gap + tw / 2 + c * (tw + gap); z = H / 2 - gap - th / 2 - rw * (th + gap)
        K.box(f"{name} tile {k}", (x, -0.012, z), (tw, 0.012, th), _mat(f"tile {tints[k]}", tints[k], rough=0.6, emit=0.9), bev=0.0, parent=root)
        hz = z + th * 0.16
        d = dummy(f"{name} dummy {who[0]}", who, r * 0.8); _put(d, (x, -0.02 - r * 0.9, hz), parent=root)
        heads.append(Vector((x, -0.02 - r * 0.9, hz)))
        pr, _ = _board(f"{name} plate {who[0]}", [who[0]], w=tw * 0.5, h=0.085, sizes=[0.055], th=0.012); _put(pr, (x - tw * 0.2, -0.24, z - th / 2 + 0.06), parent=root); real.append(pr)
        pf, _ = _board(f"{name} fake {who[0]}", ["FAKE"], w=tw * 0.62, h=0.12, sizes=[0.085], col="#F6F4EC", ink="#C8140E", th=0.012); _put(pf, (x, -0.24, z - th / 2 + 0.075), parent=root); fake.append(pf)
    zb = -H / 2 + gap / 2 + bar / 2
    for k, col in enumerate(("#3A3F47", "#3A3F47", "#D0201A")): K.cyl(f"{name} call button {k}", (-0.18 + k * 0.18, -0.02, zb), 0.055, 0.02, _mat(f"call button {col}", col, rough=0.4, emit=0.5 if k == 2 else 0.0), rot=(RAD(90), 0, 0), parent=root, v=24)
    return dict(root=root, heads=heads, real=real, fake=fake, W=W, H=H)


def _to_lens(s, p):
    """the yaw that turns a thing's local -Y face toward the lens from p"""
    d = s.C - Vector(p); return math.degrees(math.atan2(d.x, -d.y))


def cash(name, loc=(0, 0, 0), s=1.0, parent=None):
    """a banded brick of banknotes; origin at its middle"""
    root = _E(name); K.box(name + " notes", (0, 0, 0), (0.2 * s, 0.11 * s, 0.07 * s), _mat("banknote green", "#5E9A62", rough=0.7), bev=0.006, parent=root)
    K.box(name + " band", (0, 0, 0), (0.05 * s, 0.114 * s, 0.074 * s), _mat("cash band", "#F3EFE2", rough=0.6), bev=0.002, parent=root)
    K.box(name + " edge", (0, -0.056 * s, 0), (0.19 * s, 0.004, 0.05 * s), _mat("banknote edge", "#D9E6D2", rough=0.7), bev=0.0, parent=root)
    return _put(root, loc, parent=parent)


def phone(name, who, s=1.0, masked=True, name_top=False):
    """a phone with a video call on it: a dark slab, a lit screen, the caller's head on it, the name, a green and a
    red button. Faces local -Y; origin at its centre. Returns dict(root, mask, dummy)"""
    root = _E(name); w, h = 0.2 * s, 0.38 * s
    K.box(name + " body", (0, 0.012 * s, 0), (w, 0.024 * s, h), DARK(), bev=0.012 * s, parent=root)
    K.box(name + " screen", (0, -0.002 * s, 0), (w * 0.9, 0.006 * s, h * 0.93), _mat("phone screen", "#3C587A", rough=0.4, emit=0.8), bev=0.0, parent=root)
    r = 0.062 * s; hp = (0, -0.006 * s - r * 0.32, h * 0.14)
    d = dummy(name + " dummy", who, r * 0.78); _put(d, hp, 0.0, (1, 0.34, 1), parent=root)
    m = face_mask(name + " face", who, r) if masked else None
    if m: _put(m, hp, 0.0, (1, 0.34, 1), parent=root)
    pl, _ = _board(name + " name", [who[0]], w=w * 0.7, h=0.06 * s, sizes=[0.042 * s], th=0.006 * s); _put(pl, (0.05 * s, -0.03 * s, h * 0.5 + 0.04 * s) if name_top else (0, -0.05 * s, -h * 0.22), parent=root)
    for sx, col in ((-1, "#2FA84F"), (1, "#D0201A")): K.cyl(f"{name} button {col}", (sx * w * 0.24, -0.008 * s, -h * 0.36), 0.026 * s, 0.008 * s, _mat(f"call button {col}", col, rough=0.4, emit=0.6), rot=(RAD(90), 0, 0), parent=root, v=20)
    return dict(root=root, mask=m, dummy=d, head=Vector(hp), r=r)


# ------------------------------------------------------------------------------------------------------------ the beats
# He is about 0.75 tall and his arms are short (a hand is never more than about 0.11 from its shoulder), so what he
# works is in his hand or right beside him, and every built thing is sized to him. L is frame left, R is frame right.

def shot1():
    """a dark office at night: the call fills a wall screen, four smiling coworkers; then all four faces drop off at
    once, a bare machine head under each and FAKE under every name, and the boss's face lands in his hand"""
    s = D.Shot(globals(), "call_screen_office")
    s.room(floor="dirty_carpet", tint="#3A4A6E", w=(-2.2, 2.6), d=(-3.6, 2.4), h=2.3, window=None, sky="night", sun_az=-150, lamp=75.0, trim="#1C2434", floor_tile=1.4)
    s.hero(u=0.24, height=0.3, face_v=0.3, cam_h=0.42)
    SC = 1.2; c = s.air(0.635, 0.475, 3.05); yaw = _to_lens(s, c)
    sc = call_screen("call", PEOPLE); _put(sc["root"], tuple(c), yaw, SC); sc["H"] *= SC
    W = lambda p: sc["root"].matrix_world @ Vector(p)
    K.box("screen stand", (c.x, c.y + 0.1, (c.z - sc["H"] / 2) / 2), (0.12, 0.08, c.z - sc["H"] / 2), DARK(), bev=0.01)
    K.box("screen foot", (c.x, c.y + 0.06, 0.02), (0.7, 0.4, 0.04), DARK(), bev=0.01)
    s.glow(W((0, -0.9, 0.1)), power=90.0, col=(0.72, 0.84, 1.0), r=0.5, name="screen light")
    t_off = 0.2; masks = []
    for k, who in enumerate(PEOPLE):
        m = face_mask(f"face {who[0]}", who, 0.14); p0 = W(sc["heads"][k]); _put(m, tuple(p0), yaw, SC); m.rotation_mode = 'XYZ'; masks.append(m)
        tp = t_off + 0.03 * k + 0.09
        s.appear(sc["real"][k], tp, show=False); s.appear(sc["fake"][k], tp)
    catch = s.hand_point("R", (0.4, 0.95, -0.85), 0.0)
    for k, m in enumerate(masks):
        p0 = m.location.copy(); td = t_off + 0.03 * k
        if k == 0:                                         # the boss's face comes off the screen and he catches it
            slip = p0 + Vector((0.03, 0, -0.03)) + (s.C - p0).normalized() * 0.05
            s.move(m, [(0.0, tuple(slip), (-12, 22, yaw)), (td, tuple(slip + Vector((0, 0, -0.03))), (-14, 26, yaw)), (td + 0.07, tuple(p0 + (s.C - p0).normalized() * 0.3 + Vector((0, 0, -0.08))), (-25, 0, yaw)), (td + 0.2, tuple(catch + Vector((0, 0, 0.1))), (0, 0, yaw + 8))], ease=False)
            for f in range(1, s.NF + 1):                    # off the screen it is the size of a face in his hand
                u = D._ease(((f - 1) / D.FPS - s.T(td + 0.05)) / max(1e-6, s.T(0.15))); m.scale = (SC * (1 - 0.42 * u),) * 3; m.keyframe_insert("scale", frame=f)
            s.handle(m, [(td + 0.21, (0.4, 0.95, -0.85)), (0.8, (0.45, 0.95, -0.75)), (1.0, (0.45, 0.95, -0.78))], side="R", back=None, under=0.1)
        else:
            end = p0 + (s.C - p0).normalized() * (0.35 + 0.1 * k); end.z = 0.1
            s.move(m, [(0.0, tuple(p0), (0, 0, yaw)), (td, tuple(p0), (0, 0, yaw))], ease=False)
            s.fall(m, tuple(p0), tuple(end), td, td + 0.16, spin=(-52, 0, 25 * (k - 2)), bounce=0.04)
    s.flash(W((0, -0.5, 0.0)), t_off, power=120.0, col=(1.0, 0.3, 0.25), dur=0.5, r=0.4); s.shake(t_off + 0.04, amp=0.012, dur=0.3)
    s.act([(0.02, "look", sc["root"]), (0.05, "surprised"), (t_off + 0.05, "alarmed"), (0.5, "look", masks[0]), (0.62, "worried"), (0.74, "look", "lens"), (0.84, "look", sc["root"]), (0.93, "look", "lens")])
    s.happens("in a dark office a wall screen shows a video call with four smiling coworkers named BOSS, AMY, RAJ and TOM; all four faces drop off like masks at once, a bare grey machine head with a red lens is under each, every name plate turns to a red FAKE, and he catches the boss's face in his hand", masks + _meshes(sc["root"])[:8], 0.0, 0.9, moves=masks)
    return s.done()


def shot2():
    """his desk by day: the email is open on a big laptop, SECRET PAYMENT from the boss, and he slaps a red SCAM?
    tag on it; then the call rings in on the same screen, four familiar faces, and he pulls his tag off, drops it
    in the bin and gives the call a thumbs up"""
    s = D.Shot(globals(), "email_desk")
    s.room(floor="laminate_floor_02", tint="#E9E2D0", w=(-2.0, 2.6), d=(-3.6, 2.2), h=1.8, window=(0.6, 2.2), sky="day", sun_az=-140, lamp=160.0, floor_tile=1.3)
    s.hero(u=0.22, height=0.42, face_v=0.56, cam_h=0.6)
    hp = s.hand_point("R", (0.3, 0.9, -0.6), 0.0); top = hp.z - 0.06; LS = 1.25
    lx, ly = hp.x + 0.27, hp.y + 0.3
    wood = FX.ph_mat("wood_floor", scale=0.6, name="desk wood")
    K.box("desk top", (lx + 0.03, ly - 0.02, top - 0.02), (0.86, 0.62, 0.04), wood, bev=0.008)
    for sx in (-1, 1):
        for sy in (-1, 1): K.box("desk leg", (lx + 0.03 + sx * 0.39, ly - 0.02 + sy * 0.27, (top - 0.04) / 2), (0.04, 0.04, top - 0.04), DARK(), bev=0.004)
    s.model("potted_plant_02", at=(lx + 1.0, ly + 0.9, 0)); s.model("wooden_bookshelf_worn", at=(-1.0, 2.0, 0), yaw=0)
    lp = _E("laptop"); al = STEEL(); wh = _mat("mail white", "#FFFFFF", rough=0.5, emit=0.5)
    K.box("laptop base", (0, 0, 0.012), (0.5, 0.34, 0.024), al, bev=0.006, parent=lp); K.box("laptop keys", (0, -0.03, 0.026), (0.42, 0.2, 0.004), DARK(), bev=0.0, parent=lp)
    lid = _E("laptop lid"); K.box("laptop lid back", (0, 0.012, 0.19), (0.5, 0.016, 0.38), al, bev=0.006, parent=lid)
    # the email on the screen
    em = _E("email"); em.parent = lid
    K.box("email page", (0, -0.002, 0.19), (0.46, 0.006, 0.34), _mat("email page", "#F4F2EA", rough=0.5, emit=0.55), bev=0.0, parent=em)
    K.box("email header", (0, -0.006, 0.33), (0.46, 0.004, 0.06), _mat("mail blue", "#2463C4", rough=0.5, emit=0.6), bev=0.0, parent=em)
    K.box("email envelope", (-0.185, -0.01, 0.33), (0.05, 0.004, 0.034), wh, bev=0.002, parent=em)
    K.text("email header words", "NEW EMAIL", (0.03, -0.01, 0.315), 0.036, (RAD(90), 0, 0), wh, extrude=0.002, parent=em)
    ink = _mat("board ink #0C0C0C", "#0C0C0C", rough=0.6)
    for wd, z, sz in (("FROM: THE BOSS", 0.27, 0.026), ("SECRET", 0.215, 0.054), ("PAYMENT", 0.148, 0.054)): K.text("email " + wd, wd, (0, -0.007, z), sz, (RAD(90), 0, 0), ink, extrude=0.002, parent=em)
    # the call that comes in over it
    on = _E("laptop call"); on.parent = lid
    K.box("laptop screen on", (0, -0.004, 0.19), (0.46, 0.006, 0.34), _mat("laptop call glow", "#27364E", rough=0.4, emit=0.6), bev=0.0, parent=on)
    for k, who in enumerate(PEOPLE):
        x = -0.115 + 0.23 * (k % 2); z = 0.275 - 0.165 * (k // 2)
        K.box(f"laptop tile {k}", (x, -0.008, z), (0.215, 0.004, 0.15), _mat(f"tile {('#5E86B8', '#C99A5A', '#6FA58A', '#9A86C2')[k]}", ("#5E86B8", "#C99A5A", "#6FA58A", "#9A86C2")[k], rough=0.6, emit=0.9), bev=0.0, parent=on)
        f = face_mask(f"laptop face {who[0]}", who, 0.05); _put(f, (x, -0.028, z + 0.005), 0.0, (1, 0.4, 1), parent=on)
    _put(lid, (0, 0.16, 0.02), parent=lp); lid.rotation_euler = (RAD(-10), 0, 0)
    lyaw = _to_lens(s, (lx, ly, top + 0.3)); _put(lp, (lx, ly - 0.2, top), lyaw, LS)
    bpy.context.view_layer.update()
    t_slap, t_call, t_peel, t_drop = 0.16, 0.46, 0.6, 0.72
    s.appear(em, t_call, show=False); s.appear(on, t_call)
    s.flash(lid.matrix_world @ Vector((0, -0.3, 0.2)), t_call, power=30.0, col=(0.7, 0.85, 1.0), dur=0.4, r=0.3, name="call light"); s.shake(t_call, amp=0.006, dur=0.2)
    # his tag: in his hand, onto the email, off again, into the bin
    st, _ = _board("scam tag", ["SCAM?"], w=0.3, h=0.11, sizes=[0.075], col="#F6F4EC", ink="#C8140E", th=0.01)
    K.box("scam tag edge", (0, 0.002, 0), (0.33, 0.008, 0.14), RED(), bev=0.004, parent=st)
    st.rotation_mode = 'XYZ'; st.rotation_euler = (RAD(-10), RAD(-8), RAD(lyaw))
    on_scr = lid.matrix_world @ Vector((-0.07, -0.03, 0.058)); hold = (0.6, 0.6, -0.35)
    binp = Vector((hp.x + 0.06, hp.y - 0.14, 0))
    bn = _E("waste bin"); K.cyl("bin wall", (0, 0, 0.12), 0.11, 0.24, _mat("bin grey", "#5B626B", rough=0.5, metal=0.4), parent=bn, v=24); K.cyl("bin dark", (0, 0, 0.236), 0.1, 0.012, _mat("bin inside", "#101214", rough=0.9), parent=bn, v=24, bev=0.0); _put(bn, tuple(binp), 0.0, 0.8)
    s.handle(st, [(0.0, hold), (t_slap - 0.07, (0.3, 0.7, -0.2)), (t_slap, on_scr), (t_peel, on_scr), (t_peel + 0.07, hold), (t_drop, (0.9, 0.3, -0.6))], side="R", back=0.3, under=0.0)
    a_ = s.hand_point("R", (0.9, 0.3, -0.6), 0.0)
    s.fall(st, tuple(a_), (binp.x, binp.y, 0.16), t_drop + 0.01, t_drop + 0.12, spin=(70, 20, 30))
    s.appear(st, t_drop + 0.13, show=False)
    s.flash(on_scr + Vector((0, -0.2, 0)), t_slap, power=20.0, col=(1.0, 0.3, 0.2), dur=0.25, r=0.15, name="slap light")
    s.act([(0.02, "look", lid), (0.06, "worried"), (t_slap + 0.06, "wry"), (0.34, "look", "lens"), (t_call + 0.02, "look", lid), (t_call + 0.07, "surprised"), (t_peel + 0.04, "happy"), (t_drop + 0.02, "look", bn), (0.86, "thumbs_up"), (0.92, "look", "lens")])
    s.happens("at a sunny office desk a big laptop shows an email that reads NEW EMAIL, FROM: THE BOSS, SECRET PAYMENT, and he slaps a red SCAM? tag onto it; then a video call of four smiling coworkers rings in on the same screen, and he pulls his SCAM? tag off, drops it in the waste bin and gives the call a thumbs up", _meshes(st) + _meshes(em)[:6] + _meshes(on)[:8] + _meshes(bn), 0.0, 0.95, moves=_meshes(st) + _meshes(on))
    return s.done()


def shot3():
    """the bank vault: he keeps pressing a big red SEND button, and with each press bricks of cash ride a belt out of
    the open vault and away through a hatch, under a board that reads $25,000,000 SENT"""
    s = D.Shot(globals(), "bank_vault")
    s.room(floor="concrete_floor_02", wall="concrete_wall_008", tint="#B9C2C9", w=(-2.2, 2.4), d=(-3.6, 2.0), h=1.9, window=None, sky="overcast", sun_az=-150, lamp=210.0, trim="#7C858D", floor_tile=1.4)
    s.hero(u=0.28, height=0.42, face_v=0.56, cam_h=0.6)
    st = STEEL(); dk = DARK(); gold = _mat("vault brass", "#C9A24A", rough=0.3, metal=1.0)
    # the vault in the back wall, its round door swung open, cash stacked inside
    vx, vz, vr = 1.1, 0.86, 0.5
    K.cyl("vault ring", (vx, 1.93, vz), vr + 0.1, 0.16, st, rot=(RAD(90), 0, 0), v=48); K.cyl("vault mouth", (vx, 1.9, vz), vr, 0.2, _mat("vault dark", "#14171B", rough=0.8), rot=(RAD(90), 0, 0), v=48, bev=0.0)
    for k in range(12): a = RAD(30 * k); K.cyl("vault bolt", (vx + (vr + 0.05) * math.cos(a), 1.84, vz + (vr + 0.05) * math.sin(a)), 0.03, 0.03, gold, rot=(RAD(90), 0, 0), v=12)
    dr = _E("vault door"); K.cyl("vault door disc", (0, 0, 0), vr, 0.14, st, rot=(RAD(90), 0, 0), parent=dr, v=48); K.cyl("vault door hub", (0, -0.09, 0), 0.16, 0.06, gold, rot=(RAD(90), 0, 0), parent=dr, v=24)
    for k in range(5): a = RAD(72 * k); K.capsule("vault wheel spoke", (0, -0.11, 0), (0.3 * math.cos(a), -0.11, 0.3 * math.sin(a)), 0.02, gold, parent=dr, seg=8)
    _put(dr, (vx - vr - 0.42, 1.55, vz), 62)
    rnd = random.Random(2)
    stacks = [[cash(f"vault stack {i}{j}", (vx - 0.36 + i * 0.18 + rnd.uniform(-0.01, 0.01), 1.8, vz - 0.08 + j * 0.075), 0.85) for j in range(5)] for i in range(5)]
    # the belt out of it, toward the lens and away past him
    bz = 0.36; A = Vector((vx - 0.05, 1.8, bz)); B = Vector((0.62, -0.7, bz)); L_ = (B - A).length; byaw = math.degrees(math.atan2(-(B - A).x, (B - A).y))
    bl = _E("belt root"); K.box("belt", (0, 0, 0), (0.34, L_, 0.05), _mat("belt rubber", "#22252A", rough=0.8), bev=0.01, parent=bl)
    for sx in (-1, 1): K.box("belt rail", (sx * 0.18, 0, 0.03), (0.025, L_, 0.06), st, bev=0.004, parent=bl)
    for k in range(5):
        for sx in (-1, 1): K.box("belt leg", (sx * 0.14, -L_ / 2 + 0.15 + k * (L_ - 0.3) / 4, -bz / 2), (0.04, 0.04, bz), st, bev=0.004, parent=bl)
    _put(bl, tuple((A + B) / 2), byaw)
    x0 = A; x1 = B
    bds = []
    for k, amt in enumerate(("$0", "$5,000,000", "$10,000,000", "$15,000,000", "$20,000,000", "$25,000,000")):
        b_, _ = _board(f"sent board {k}", ["COMPANY MONEY SENT", amt], w=1.15, h=0.38, sizes=[0.06, 0.15], th=0.03); _put(b_, (1.02, 1.9, 1.64)); bds.append(b_)
    bd = bds[-1]
    # the button at his hand
    hp = s.hand_point("R", (0.3, 0.9, -0.55), 0.0); px, py = hp.x + 0.02, hp.y + 0.02; pz = hp.z - 0.05
    K.box("console post", (px, py, pz / 2), (0.14, 0.14, pz), dk, bev=0.01); K.box("console head", (px, py, pz), (0.3, 0.24, 0.06), _mat("hazard yellow", "#E8B91A", rough=0.5), bev=0.012)
    lb, _ = _board("send label", ["SEND"], w=0.26, h=0.07, sizes=[0.048], th=0.006); _put(lb, (px, py - 0.123, pz - 0.0))
    btn = _E("send button"); K.cyl("send button cap", (0, 0, 0), 0.085, 0.05, RED(), parent=btn, v=28, bev=0.012); btn.location = (px, py, pz + 0.055)
    presses = [0.16, 0.3, 0.44, 0.58, 0.72]; keys = [(0.0, Vector((px, py, pz + 0.075)))]
    for t in presses: keys += [(t - 0.045, Vector((px, py, pz + 0.12))), (t, Vector((px, py, pz + 0.048))), (t + 0.04, Vector((px, py, pz + 0.075)))]
    s.handle(btn, keys + [(1.0, Vector((px, py, pz + 0.075)))], side="R", back=None, under=0.0)
    bricks = []
    for i, t in enumerate(presses):
        s.appear(bds[i], t + 0.02, show=False); s.appear(bds[i + 1], t + 0.02)
        for b_ in stacks[4 - i]: s.appear(b_, t + 0.02, show=False)
        for j in range(4):
            b = cash(f"brick {i}{j}", tuple(x0), 1.8); b.rotation_euler = (0, 0, RAD(byaw + 90 + rnd.uniform(-12, 12))); t0 = t + 0.02 + j * 0.03; t1 = min(0.995, t0 + 0.3); up = Vector((0, 0, 0.08)); jit = Vector((rnd.uniform(-0.05, 0.05), 0, 0))
            s.appear(b, t0); s.move(b, [(t0, tuple(x0 + up + jit), None), (t1, tuple(x1 + up + jit), None)], ease=False); s.appear(b, t1, show=False); bricks.append(b)
        s.flash(Vector((px, py - 0.1, pz + 0.2)), t, power=18.0, col=(1.0, 0.3, 0.2), dur=0.2, r=0.1, name=f"press light {i}")
    s.act([(0.02, "look", btn), (0.08, "determined"), (0.24, "look", bricks[1]), (0.4, "happy"), (0.52, "look", btn), (0.66, "look", bricks[10]), (0.8, "look", "lens"), (0.86, "happy"), (0.94, "look", bd)])
    s.happens("in a bank vault room he presses a big red SEND button again and again; with every press bricks of banknotes ride a conveyor belt out of the open round vault and away through a hatch in the wall, under a board whose count climbs with every press to COMPANY MONEY SENT $25,000,000, until the vault is bare", _meshes(btn) + bricks[:10] + _meshes(bd) + _meshes(bds[2]), 0.1, 0.95, moves=_meshes(btn) + bricks)
    return s.done()


def shot4():
    """the scammers' den: a machine fed by reels marked OLD VIDEOS pushes finished faces out of a slot; he lifts the
    boss's face off the tray and holds it up, more faces hang on the wall, and a phone card reads HEAD OFFICE: WHAT CALL?"""
    s = D.Shot(globals(), "mask_machine_den")
    s.room(floor="concrete_floor_worn_001", wall="painted_plaster_wall", tint="#4C6A62", w=(-2.0, 2.4), d=(-3.6, 1.9), h=1.8, window=None, sky="night", sun_az=-150, lamp=120.0, trim="#18211F", floor_tile=1.2)
    s.hero(u=0.28, height=0.42, face_v=0.56, cam_h=0.6)
    dk = DARK(); st = STEEL(); gn = _mat("machine green", "#2F6B58", rough=0.45); cream = _mat("machine cream", "#D9D2BE", rough=0.5)
    hp = s.hand_point("R", (0.3, 0.9, -0.5), 0.0); tz = hp.z - 0.03
    mx, my = hp.x + 0.36, hp.y + 0.3; mw, md, mh = 0.62, 0.5, 1.02
    K.box("machine body", (mx, my, mh / 2), (mw, md, mh), gn, bev=0.03); K.box("machine monitor", (mx - 0.03, my - md / 2 - 0.006, mh * 0.8), (mw * 0.8, 0.02, mh * 0.27), dk, bev=0.006); K.box("machine screen", (mx - 0.03, my - md / 2 - 0.018, mh * 0.8), (mw * 0.74, 0.006, mh * 0.23), _mat("computer screen", "#1F4E8C", rough=0.4, emit=1.2), bev=0.0)
    sf = face_mask("screen face", PEOPLE[0], 0.075); _put(sf, (mx - 0.16, my - md / 2 - 0.045, mh * 0.8), _to_lens(s, (mx, my - 1, mh)) * 0.0, (1, 0.3, 1))
    K.text("screen words", "COPYING", (mx + 0.08, my - md / 2 - 0.023, mh * 0.83), 0.04, (RAD(90), 0, 0), _mat("mail white", "#FFFFFF", rough=0.5, emit=1.0), extrude=0.002); K.text("screen words 2", "BOSS", (mx + 0.08, my - md / 2 - 0.023, mh * 0.765), 0.055, (RAD(90), 0, 0), _mat("mail white", "#FFFFFF", rough=0.5, emit=1.0), extrude=0.002)
    K.box("machine keyboard", (mx - 0.03, my - md / 2 - 0.05, tz + 0.235), (0.4, 0.1, 0.02), dk, bev=0.004).rotation_euler = (RAD(25), 0, 0)
    K.box("machine slot", (mx - 0.04, my - md / 2 - 0.006, tz + 0.1), (0.36, 0.014, 0.2), _mat("vault dark", "#14171B", rough=0.8), bev=0.0)
    K.box("machine tray", (mx - 0.2, my - md / 2 - 0.2, tz - 0.015), (0.56, 0.4, 0.03), st, bev=0.006)
    for k, col in enumerate(("#3BE06A", "#F2C52E", "#FF4A3A")): K.sph(f"machine lamp {k}", (mx - 0.2 + k * 0.07, my - md / 2 - 0.012, mh * 0.965), 0.018, _mat(f"lamp {col}", col, rough=0.3, emit=5.0), seg=12, ring=8)
    lb, _ = _board("old videos label", ["OLD VIDEOS"], w=0.46, h=0.1, sizes=[0.06], th=0.008); _put(lb, (mx - 0.045, my - md / 2 + 0.02, mh + 0.05))
    reels = []
    for k, x in enumerate((mx - 0.2, mx + 0.09)):                    # two film reels turning on top
        rl = _E(f"reel {k}"); K.cyl(f"reel {k} disc", (0, 0, 0), 0.14, 0.03, st, rot=(RAD(90), 0, 0), parent=rl, v=32); K.cyl(f"reel {k} film", (0, 0, 0), 0.1, 0.05, _mat("film brown", "#3A2A1E", rough=0.4), rot=(RAD(90), 0, 0), parent=rl, v=32)
        for a in range(0, 360, 120): K.cyl(f"reel {k} hole", (0.07 * math.cos(RAD(a)), -0.02, 0.07 * math.sin(RAD(a))), 0.03, 0.02, dk, rot=(RAD(90), 0, 0), parent=rl, v=14, bev=0.0)
        rl.location = (x, my - md / 2 + 0.06, mh + 0.16); rl.rotation_mode = 'XYZ'; reels.append(rl)
        for f in range(1, s.NF + 1): rl.rotation_euler = (0, (f - 1) / D.FPS * 2.4 * (1 if k == 0 else -1), 0); rl.keyframe_insert("rotation_euler", frame=f)
        K.box(f"reel {k} arm", (x, my - md / 2 + 0.1, mh + 0.08), (0.03, 0.03, 0.18), dk, bev=0.004)
    K.box("film strip", (mx - 0.055, my - md / 2 + 0.06, mh + 0.29), (0.3, 0.05, 0.006), _mat("film brown", "#3A2A1E", rough=0.4), bev=0.0)
    s.glow(Vector((mx - 0.3, my - 0.9, tz + 0.5)), power=45.0, col=(0.8, 1.0, 0.88), r=0.4, name="machine glow")
    # the faces it makes: the boss's first, at his hand; two more follow it out of the slot
    yawm = _to_lens(s, (mx - 0.2, my - 0.4, tz))
    boss = face_mask("printed face BOSS", PEOPLE[0], 0.1); boss.rotation_mode = 'XYZ'
    slot = Vector((mx - 0.04, my - md / 2 + 0.1, tz + 0.1)); rest0 = Vector((hp.x + 0.02, hp.y, tz + 0.1))
    t_out, t_lift = 0.12, 0.34
    s.move(boss, [(0.0, tuple(slot), (0, 0, yawm)), (t_out, tuple(slot), (0, 0, yawm)), (t_out + 0.14, tuple(rest0), (0, 0, yawm))], ease=True)
    s.handle(boss, [(t_lift - 0.06, tuple(rest0) if False else (0.3, 0.9, -0.5)), (t_lift + 0.12, (0.5, 0.85, -0.3)), (1.0, (0.52, 0.85, -0.26))], side="R", back=None, under=0.13)
    more = []
    for k, who in enumerate(PEOPLE[1:3]):
        m = face_mask(f"printed face {who[0]}", who, 0.1); m.rotation_mode = 'XYZ'; t0 = 0.46 + 0.2 * k; end = Vector((mx - 0.08 - 0.2 * (1 - k), my - md / 2 - 0.22, tz + 0.1))
        s.appear(m, t0); s.move(m, [(t0, tuple(slot), (0, 0, yawm)), (t0 + 0.14, tuple(end), (0, 0, yawm - 10 + 20 * k)), (1.0, tuple(end), (0, 0, yawm - 10 + 20 * k))]); more.append(m)
    # finished faces on the wall behind, each on a hook with its name
    for k, who in enumerate((PEOPLE[3], PEOPLE[1], PEOPLE[2])):
        x = -0.85 + k * 0.5; K.cyl(f"wall hook {k}", (x, 1.86, 1.33), 0.012, 0.08, st, rot=(RAD(90), 0, 0), v=10)
        m = face_mask(f"wall face {who[0]}", who, 0.1); _put(m, (x, 1.78, 1.2), 0, (1, 0.6, 1)); pl, _ = _board(f"wall name {who[0]}", [who[0]], w=0.2, h=0.06, sizes=[0.04], th=0.008); _put(pl, (x, 1.86, 1.02))
    # the phone, and what head office says
    ph = _E("desk phone"); K.box("phone base", (0, 0, 0.03), (0.2, 0.16, 0.06), RED(), bev=0.02, parent=ph); K.capsule("phone handset", (-0.1, 0, 0.085), (0.1, 0, 0.085), 0.03, RED(), parent=ph, seg=12)
    K.box("phone shelf", (0, 0.02, -0.012), (0.34, 0.24, 0.024), st, bev=0.004, parent=ph); _put(ph, (mx + 0.05, my - 0.1, mh + 0.0), yawm)
    t_ring = 0.6
    sp, _ = _board("head office card", ["HEAD OFFICE:", "WHAT CALL?"], w=0.48, h=0.22, sizes=[0.042, 0.07], th=0.012)
    for sx in (-1, 1): K.capsule("card rod", (sx * 0.18, 0, 0.11), (sx * 0.2, 0, 1.2), 0.008, st, parent=sp, seg=8)
    cpos = s.air(0.36, 0.85, (Vector((mx, my - md / 2, mh)) - s.C).length - 0.35); _put(sp, tuple(cpos), _to_lens(s, cpos)); s.appear(sp, t_ring + 0.04)
    s.flash(Vector((mx + 0.05, my - 0.4, mh + 0.2)), t_ring, power=30.0, col=(1.0, 0.4, 0.3), dur=0.4, r=0.2); s.shake(t_ring, amp=0.006, dur=0.25)
    s.act([(0.02, "look", reels[0]), (0.08, "worried"), (t_out + 0.1, "look", boss), (t_lift + 0.16, "surprised"), (0.52, "look", more[0]), (t_ring + 0.06, "look", sp), (t_ring + 0.12, "alarmed"), (0.84, "look", boss), (0.92, "look", "lens")])
    s.happens("in a dark den a green machine fed by two turning film reels marked OLD VIDEOS, its screen reading COPYING BOSS, pushes finished human faces out of a slot like masks; he lifts the boss's face off the tray and holds it up, more faces slide out and others hang named on the wall, and a card over a red phone reads HEAD OFFICE: WHAT CALL?", _meshes(boss) + sum((_meshes(m)[:3] for m in more), []) + _meshes(sp) + _meshes(reels[0]), 0.1, 0.95, moves=_meshes(boss) + sum((_meshes(m) for m in more), []))
    return s.done()


def shot5():
    """a living room in the evening: MOM is calling on a big phone on the table at his hand; he takes her face by the
    edge and it comes away like a mask, a grey machine head under it; a card says what to do about it"""
    from mathutils import Matrix
    s = D.Shot(globals(), "evening_sofa")
    s.room(floor="wood_floor", tint="#D9B58C", w=(-2.2, 2.4), d=(-3.6, 2.1), h=1.8, window=(-1.6, -0.3), sky="sunset", sun_az=150, lamp=120.0, floor_tile=1.2)
    s.hero(u=0.3, height=0.42, face_v=0.56, cam_h=0.6)
    s.model("sofa_02", at=(0.1, 1.45, 0), yaw=0); s.model("potted_plant_01", at=(1.75, 1.6, 0))
    on = (0.3, 0.95, 0.05); P = s.hand_point("R", on, 0.0) + Vector((0.07, 0.0, 0.0)); SZ = 1.7
    ph = phone("mom phone", MOM, SZ, masked=False, name_top=True); yb = _to_lens(s, P)
    root_p = P - Matrix.Rotation(RAD(yb), 3, 'Z') @ ph["head"]; _put(ph["root"], tuple(root_p), yb)
    top = root_p.z - 0.38 * SZ / 2
    K.cyl("side table top", (root_p.x, root_p.y + 0.06, top - 0.015), 0.3, 0.03, FX.ph_mat("wood_floor", scale=0.5, name="table wood"), v=40); K.cyl("side table leg", (root_p.x, root_p.y + 0.06, (top - 0.03) / 2), 0.03, top - 0.03, DARK(), v=16); K.cyl("side table foot", (root_p.x, root_p.y + 0.06, 0.012), 0.18, 0.024, DARK(), v=32)
    K.box("phone prop", (root_p.x, root_p.y + 0.07, top + 0.2), (0.12, 0.05, 0.4), DARK(), bev=0.006)
    m = face_mask("mom face", MOM, ph["r"]); m.rotation_mode = 'XYZ'; _put(m, tuple(P), yb, (1, 0.34, 1))
    t_pull = 0.36
    t_toss = 0.74; away = (0.8, 0.1, -1.0)
    s.handle(m, [(0.0, Vector(P)), (t_pull, Vector(P)), (t_pull + 0.16, away), (t_toss, away)], side="R", back=0.3, under=0.0)
    a_ = s.hand_point("R", away, 0.0); s.fall(m, tuple(a_), (a_.x + 0.3, a_.y + 0.05, 0.1), t_toss + 0.01, t_toss + 0.12, spin=(-70, 20, 40), bounce=0.04)
    fk, _ = _board("mom fake", ["FAKE"], w=0.3, h=0.11, sizes=[0.075], col="#F6F4EC", ink="#C8140E", th=0.01)
    fp = Vector(P) + Vector((0, 0, -0.2)) + (s.C - Vector(P)).normalized() * 0.06; _put(fk, tuple(fp), yb); s.appear(fk, t_pull + 0.2); s.shake(t_pull + 0.2, amp=0.008, dur=0.25)
    for f in range(1, s.NF + 1):                              # off the glass it is a whole face again, not a picture
        u = D._ease(((f - 1) / D.FPS - s.T(t_pull)) / max(1e-6, s.T(0.14))); m.scale = (1, 0.34 + 0.66 * u, 1); m.keyframe_insert("scale", frame=f)
    s.glow(Vector((P.x - 0.1, P.y - 0.5, P.z + 0.1)), power=10.0, col=(0.8, 0.88, 1.0), r=0.3, name="phone light")
    s.flash(Vector((P.x, P.y - 0.3, P.z)), t_pull + 0.08, power=24.0, col=(1.0, 0.3, 0.25), dur=0.4, r=0.2)
    cd, _ = _board("ask card", ["ASK WHAT ONLY", "SHE WOULD KNOW"], w=0.62, h=0.22, sizes=[0.06, 0.06], th=0.012)
    cp = s.air(0.62, 0.84, (P - s.C).length); _put(cd, tuple(cp), _to_lens(s, cp)); s.appear(cd, 0.66)
    s.act([(0.02, "look", ph["root"]), (0.07, "happy"), (0.2, "wave"), (t_pull + 0.1, "look", ph["dummy"]), (t_pull + 0.16, "alarmed"), (0.6, "look", m), (0.7, "look", cd), (t_toss + 0.04, "determined"), (0.9, "look", "lens")])
    s.happens("in a warm living room a big phone on the table shows MOM calling, a grey-haired woman in glasses; he takes hold of her face and it comes away in his hand like a mask, a grey machine head with a red lens is under it on the screen, a red FAKE tag comes up on the phone, he throws the face down, and a card appears reading ASK WHAT ONLY SHE WOULD KNOW", _meshes(m)[:6] + _meshes(ph["root"])[:8] + _meshes(cd) + _meshes(fk), 0.0, 0.95, moves=_meshes(m))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
