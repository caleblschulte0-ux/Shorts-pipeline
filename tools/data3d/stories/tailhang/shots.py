"""the skydiver who hung from the plane's tail (Tully, Queensland, September 2025): a daily-pipeline short staged with
store/director.py. Five beats, five different PICTURES (operator, 2026-12-02: a gag is good once, maybe twice): he
hangs under the tail by an orange chute; at the jump door the handle catches and the tail slams in; seen wide the
plane tips up and thirteen jumpers pour out past him; close up he cuts eleven lines with a small hook knife; on the
grass strip his canopy settles, the plane lands, and he holds up the knife. Data is the skydiver."""
import math, random
import bpy
from mathutils import Vector, Euler, Matrix
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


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


def _mesh(name, verts, faces, m, parent=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update(); me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if parent is not None: o.parent = parent
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return o


def _slab(name, root_pts, tip_pts, th0, th1, m, parent):
    """a wing or a fin: a tapered slab from a root outline (leading, trailing) to a tip outline"""
    (a, b), (c, d) = [Vector(p) for p in root_pts], [Vector(p) for p in tip_pts]
    n = (b - a).cross(c - a).normalized()
    vs = [a + n * th0 / 2, b + n * th0 / 2, d + n * th1 / 2, c + n * th1 / 2, a - n * th0 / 2, b - n * th0 / 2, d - n * th1 / 2, c - n * th1 / 2]
    o = _mesh(name, vs, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m, parent)
    md = o.modifiers.new("bevel", "BEVEL"); md.width = min(th1 * 0.45, 0.03); md.segments = 3
    for p in o.data.polygons: p.use_smooth = True
    return o


def _board(name, lines, w=0.9, h=0.42, sizes=None, col="#F6F4EC", ink="#0C0C0C", th=0.02):
    root = _E(name)
    K.box(name + " card", (0, 0, 0), (w, th, h), _mat(f"card {col}", col, rough=0.6), bev=0.006, parent=root)
    im = _mat(f"board ink {ink}", ink, rough=0.6); n = len(lines)
    sizes = sizes or [h / n * 0.7] * n; z = sum(sizes) * 1.25 / 2
    for wd, sz in zip(lines, sizes):
        z -= sz * 1.25 / 2; K.text(f"{name} {wd}", wd, (0, -th / 2 - 0.004, z), sz, (RAD(90), 0, 0), im, extrude=0.003, parent=root); z -= sz * 1.25 / 2
    return root


ORANGE = lambda k=0: _mat(f"chute orange {k}", ("#F26A12", "#D9530A", "#FF8126")[k % 3], rough=0.75)
LINE = lambda: _mat("chute line", "#F3F1EA", rough=0.6)
STEEL = lambda: _mat("brushed steel", "#AEB4BA", rough=0.3, metal=1.0)
DARK = lambda: _mat("dark trim", "#15171B", rough=0.6)

L_, W_, H_ = 5.2, 0.4, 0.48                                  # the jump plane: length, half width, half height
ZT = 0.26                                                    # the tail's height over the centre line
STAB = Vector((L_ / 2 - 0.38, -0.62, ZT + 0.03))             # the middle of the LEFT tailplane (the side the lens sees)
DOOR = Vector((0.38, -W_ - 0.05, -0.43))                     # just outside the jump door's sill
FLAP = Vector((0.1, -0.62, H_ + 0.02))                       # the wing flap's edge over the door


def plane(name="jump plane", wrap_dent=False):
    """a single-engine high-wing jump plane, nose along -X, up +Z, its LEFT side (the jump door) at -Y. White with a
    yellow stripe: nobody's livery. Returns dict(root, prop)."""
    root = _E(name); white = _mat("plane white paint", "#ECEEF0", rough=0.33); yel = _mat("plane yellow", "#E8B21A", rough=0.4)
    glass = _mat("plane glass", "#0C1218", rough=0.12); grey = _mat("plane grey", "#9AA0A6", rough=0.4); dk = DARK(); st = STEEL()
    N, SEG = 36, 24; vs = []; faces = []
    def prof(u):
        if u < 0.12: k = u / 0.12; return 0.42 + 0.58 * math.sin(k * math.pi / 2), -0.06 * (1 - k)
        if u < 0.52: return 1.0, 0.0
        k = (u - 0.52) / 0.48; return 1 - 0.8 * k ** 1.15, 0.36 * H_ * k ** 1.3
    for i in range(N + 1):
        u = i / N; f, zc = prof(u); x = -L_ / 2 + u * L_
        for j in range(SEG):
            a = 2 * math.pi * j / SEG; vs.append((x, W_ * f * math.cos(a), zc + H_ * f * math.sin(a)))
    for i in range(N):
        for j in range(SEG):
            a, b = i * SEG + j, i * SEG + (j + 1) % SEG; faces.append((a, a + SEG, b + SEG, b))
    faces.append(tuple(range(SEG))); faces.append(tuple(N * SEG + j for j in range(SEG))[::-1])
    _mesh(name + " fuselage", vs, faces, white, root, smooth=True)
    K.box(name + " stripe", (-0.3, -W_ * 0.985, -0.1), (3.4, 0.03, 0.09), yel, bev=0.004, parent=root)
    x = -1.75
    while x < -0.15: K.box(name + " window", (x, -W_ * 0.975, 0.16), (0.3, 0.04, 0.24), glass, bev=0.03, parent=root); x += 0.42
    ws = K.box(name + " windscreen", (-L_ / 2 + 0.78, 0, 0.27), (0.4, 0.62, 0.3), glass, bev=0.05, parent=root); ws.rotation_euler = (0, RAD(-38), 0)
    K.box(name + " cowl vent", (-L_ / 2 + 0.3, -W_ * 0.62, -0.05), (0.3, 0.04, 0.1), dk, bev=0.01, parent=root)
    # the jump door: a tall dark opening aft of the wing, its roll-up door open, a step under it
    K.box(name + " doorway", (0.38, -W_ * 0.96, -0.0), (0.62, 0.06, 0.8), _mat("cabin dark", "#0E1013", rough=0.9), bev=0.02, parent=root)
    K.box(name + " door frame top", (0.38, -W_ * 0.99, 0.42), (0.7, 0.05, 0.05), grey, bev=0.01, parent=root)
    for sx in (-1, 1): K.box(name + " door frame side", (0.38 + sx * 0.33, -W_ * 0.99, 0.0), (0.05, 0.05, 0.86), grey, bev=0.01, parent=root)
    K.box(name + " door step", (0.38, -W_ - 0.07, -0.45), (0.6, 0.16, 0.03), st, bev=0.006, parent=root)
    K.capsule(name + " door rail", (0.08, -W_ - 0.03, 0.3), (0.68, -W_ - 0.03, 0.3), 0.014, st, parent=root, seg=8)
    # the high wing, its struts and the flap over the door
    for sg in (-1, 1):
        _slab(f"{name} wing {sg}", [(-0.95, sg * 0.05, H_ + 0.04), (-0.05, sg * 0.05, H_ + 0.04)], [(-0.8, sg * 3.3, H_ + 0.16), (-0.2, sg * 3.3, H_ + 0.16)], 0.13, 0.06, white, root)
        K.box(f"{name} wing tip {sg}", (-0.5, sg * 3.3, H_ + 0.16), (0.62, 0.06, 0.07), yel, bev=0.02, parent=root)
        K.capsule(f"{name} strut {sg}", (-0.5, sg * W_ * 0.9, -0.3), (-0.5, sg * 1.7, H_ + 0.05), 0.03, white, parent=root, seg=10)
        fl = K.box(f"{name} flap {sg}", (0.04, sg * 0.95, H_ + 0.02), (0.22, 1.3, 0.035), grey, bev=0.008, parent=root); fl.rotation_euler = (0, RAD(16), 0)
    # fixed gear and the cargo pod under the belly
    K.box(name + " pod", (-0.5, 0, -H_ - 0.06), (2.2, 0.5, 0.2), white, bev=0.08, parent=root)
    for sg in (-1, 1):
        K.capsule(f"{name} gear leg {sg}", (-0.3, sg * 0.3, -0.45), (-0.3, sg * 0.8, -0.82), 0.035, st, parent=root, seg=10)
        K.cyl(f"{name} wheel {sg}", (-0.3, sg * 0.82, -0.82), 0.16, 0.1, dk, rot=(RAD(90), 0, 0), parent=root, v=20)
    K.capsule(name + " nose leg", (-1.9, 0, -0.4), (-1.9, 0, -0.84), 0.03, st, parent=root, seg=10); K.cyl(name + " nose wheel", (-1.9, 0, -0.84), 0.13, 0.08, dk, rot=(RAD(90), 0, 0), parent=root, v=20)
    # the propeller: a spinner and three blades on a hub that turns
    hub = _E(name + " prop", root, (-L_ / 2 - 0.02, 0, -0.03)); K.sph(name + " spinner", (0, 0, 0), 0.13, st, scale=(1.5, 1, 1), parent=hub, seg=16, ring=10)
    for k in range(3):
        b = K.box(f"{name} blade {k}", (0, 0, 0.5), (0.03, 0.13, 0.9), dk, bev=0.01, parent=hub); pv = _E(f"{name} blade pivot {k}", hub); b.parent = pv; pv.rotation_euler = (RAD(120 * k), 0, 0)
    # the tail: a fin, a rudder stripe and the two tailplanes
    xt = L_ / 2
    _slab(name + " fin", [(xt - 1.05, 0, ZT - 0.05), (xt - 0.03, 0, ZT - 0.05)], [(xt - 0.4, 0, ZT + 1.05), (xt + 0.08, 0, ZT + 1.05)], 0.09, 0.05, white, root)
    fs = K.box(name + " fin stripe", (xt - 0.25, 0, ZT + 0.62), (0.5, 0.1, 0.1), yel, bev=0.01, parent=root); fs.rotation_euler = (0, RAD(-50), 0)
    for sg in (-1, 1):
        dent = wrap_dent and sg < 0
        _slab(f"{name} tailplane {sg}", [(xt - 0.78, 0, ZT + 0.02), (xt - 0.04, 0, ZT + 0.02)], [(xt - 0.58, sg * 1.2, ZT + (0.04 if not dent else -0.1)), (xt - 0.1, sg * 1.2, ZT + (0.04 if not dent else -0.14))], 0.075, 0.04, white, root)
    return dict(root=root, prop=hub)


def _spin(s, hub, rps=9.0):
    hub.rotation_mode = 'XYZ'
    for f in (1, s.NF): hub.rotation_euler = (2 * math.pi * rps * (f - 1) / D.FPS, 0, 0); hub.keyframe_insert("rotation_euler", frame=f)
    for fc in D.FX._fcurves(hub.animation_data.action) if hasattr(D, "FX") else FX._fcurves(hub.animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'


def _stand(pl, anchor, P, yaw=0.0, pitch=0.0, scale=1.0):
    """put the plane so that its local point `anchor` is at the world point P"""
    r = pl["root"]; r.rotation_mode = 'XYZ'; r.rotation_euler = (0, RAD(pitch), RAD(yaw)); r.scale = (scale,) * 3; r.location = (0, 0, 0)
    bpy.context.view_layer.update(); r.location = Vector(P) - r.matrix_world @ Vector(anchor); bpy.context.view_layer.update(); return r


def wrap(name="reserve on the tail", rnd=None):
    """the orange spare chute wrapped round the tailplane: bunched cloth in gores, a seam between each, loose panels
    streaming aft (+X). Origin at the middle of the tailplane; it lies along Y. Returns (root, streamers)."""
    rnd = rnd or random.Random(4); root = _E(name); seam = _mat("chute seam", "#7A2C06", rough=0.8); st = []
    for k in range(9):
        y = -0.5 + k * 0.125
        K.sph(f"{name} bunch {k}", (rnd.uniform(-0.2, 0.12), y, rnd.uniform(-0.03, 0.06)), rnd.uniform(0.15, 0.23), ORANGE(k), scale=(1.5, 0.75, 0.6), parent=root, seg=18, ring=10)
        if k < 8: K.capsule(f"{name} seam {k}", (-0.34, y + 0.06, 0.02), (0.3, y + 0.06, 0.04), 0.012, seam, parent=root, seg=6)
    for k in range(3):                                       # loose cloth trailing behind the tail: three hinged lengths each
        par = root; loc = (0.2, -0.36 + k * 0.36, 0.02)
        for j in range(3):
            pv = _E(f"{name} tail pivot {k}{j}", par, loc); pv.rotation_mode = 'XYZ'
            K.box(f"{name} tail {k}{j}", (0.13, 0, 0), (0.3 - 0.03 * j, 0.2 - 0.04 * j, 0.014), ORANGE(k + j), bev=0.006, parent=pv)
            st.append(pv); par = pv; loc = (0.26, 0, 0)
    return root, st


def _flutter(s, pivots, amp=16.0, seed=0):
    for k, pv in enumerate(pivots):
        for f in range(1, s.NF + 1, 2):
            t = (f - 1) / D.FPS; pv.rotation_euler = (RAD(5 * math.sin(t * 9 + k)), RAD(amp * math.sin(t * 12 - k * 0.9 + seed) + 3), RAD(amp * 0.4 * math.sin(t * 8 - k * 1.3)))
            pv.keyframe_insert("rotation_euler", frame=f)


def line(name, top, bottom, parent=None, r=0.006):
    """one parachute line from `top` to `bottom` (world points): a pivot at the top, so a cut line swings away from it"""
    pv = _E(name + " pivot"); K.capsule(name, (0, 0, 0), tuple(Vector(bottom) - Vector(top)), r, LINE(), parent=pv, seg=6)
    pv.location = tuple(top); pv.rotation_mode = 'XYZ'
    if parent is not None: pv.parent = parent
    return pv


def _clouds(s, seed=1, n=34, z=(-48.0, -24.0), drift=10.0, near=16.0):
    """a broken deck of cloud far below, sliding past (+X: the plane flies toward frame left)"""
    rnd = random.Random(seed); root = _E("cloud deck"); m = _mat("cloud white", "#FBFCFD", rough=1.0, emit=0.18)
    for k in range(n):
        cx, cy, cz = rnd.uniform(-70, 60), rnd.uniform(near, 110), rnd.uniform(*z); sc = rnd.uniform(2.2, 5.0) * (1 + cy / 60)
        for j in range(11):
            K.sph(f"cloud {k} {j}", (cx + rnd.uniform(-1.8, 1.8) * sc, cy + rnd.uniform(-1.0, 1.0) * sc, cz + rnd.uniform(-0.1, 0.55) * sc), sc * rnd.uniform(0.4, 0.9), m, scale=(1.15, 1.0, 0.7), parent=root, seg=16, ring=10)
    for o in root.children: o.visible_shadow = False
    s.move(root, [(0.0, (0, 0, 0), None), (1.0, (drift, 0, 0), None)], ease=False)
    return root


def _wear(s, o, bone="chest"):
    """o rides one of his bones from where it now stands"""
    d = s.data; bpy.context.view_layer.update(); mw = o.matrix_world.copy()
    o.parent = d.arm; o.parent_type = 'BONE'; o.parent_bone = bone; bpy.context.view_layer.update(); o.matrix_world = mw; bpy.context.view_layer.update()
    return o


def rig(s, handle=True):
    """his skydiving rig: a navy container on his back, two shoulder straps and a chest strap, the red spare handle on
    his chest. Rides his chest. Returns dict(root, handle, shoulders=(L, R world points))"""
    d = s.data; s.sc.frame_set(1); bpy.context.view_layer.update(); M = d.arm.matrix_world
    c = d.pb["chest"]; a, b = M @ c.head, M @ c.tail; mid = (a + b) / 2
    fw = Vector(d.forward()); fw = Vector((fw[0], fw[1], 0)).normalized(); yaw = math.degrees(math.atan2(fw.x, -fw.y))
    shL, shR = M @ d.pb["arm.L"].head, M @ d.pb["arm.R"].head; half = (shL - shR).length / 2
    navy = _mat("rig navy", "#1B2B52", rough=0.7); strap = _mat("rig strap", "#101827", rough=0.8); red = _mat("handle red", "#E0201A", rough=0.4)
    root = _E("skydiving rig")
    K.box("rig container", (0, 0.105, 0.0), (half * 1.7, 0.09, 0.27), navy, bev=0.035, parent=root)
    K.box("rig flap", (0, 0.152, 0.05), (half * 1.2, 0.012, 0.1), _mat("rig flap", "#27407A", rough=0.6), bev=0.006, parent=root)
    for sx in (-1, 1): K.box("rig shoulder strap", (sx * half * 0.6, -0.085, 0.02), (0.028, 0.014, 0.24), strap, bev=0.005, parent=root)
    K.box("rig chest strap", (0, -0.09, 0.03), (half * 1.3, 0.014, 0.026), strap, bev=0.005, parent=root)
    hd = _E("reserve handle", root, (half * 0.6, -0.1, -0.03))
    if handle:
        for k in range(8): a0, a1 = RAD(45 * k), RAD(45 * k + 45); K.capsule("handle ring", (0.024 * math.cos(a0), 0, 0.024 * math.sin(a0)), (0.024 * math.cos(a1), 0, 0.024 * math.sin(a1)), 0.007, red, parent=hd, seg=6)
    _put(root, tuple(mid), yaw); _wear(s, root)
    return dict(root=root, handle=hd, shL=shL.copy(), shR=shR.copy())


def harness(top_pts, shL, shR, parent=None, conf=None):
    """the lines from the chute down to him: every line meets at a link over his shoulders, two risers go from it
    to his shoulders. Returns (pivots, confluence point)"""
    if conf is None:
        mid = (Vector(shL) + Vector(shR)) / 2; c = sum((Vector(p) for p in top_pts), Vector()) / len(top_pts); d = c - mid; d.z = 0; d = d.normalized() if d.length > 1e-6 else Vector((-1, 0, 0))
        conf = mid + d * 0.2 + Vector((0, 0.03, 0.15))
    conf = Vector(conf)
    out = [line(f"line {k}", p, conf, parent) for k, p in enumerate(top_pts)]
    root = _E("risers", parent)
    for nm, sh in (("L", shL), ("R", shR)): K.capsule(f"riser {nm}", tuple(conf), tuple(Vector(sh) + Vector((0, 0, 0.02))), 0.012, _mat("riser webbing", "#E8D9A8", rough=0.7), parent=root, seg=8)
    K.sph("riser link", tuple(conf), 0.022, STEEL(), parent=root, seg=10, ring=6)
    return out, conf, root


def jumper(name, suit, helmet="#1A1C20"):
    """another skydiver in free fall, belly down, arms and legs spread: origin at the belly, head toward -X"""
    root = _E(name); su = _mat(f"suit {suit}", suit, rough=0.7); hm = _mat(f"helmet {helmet}", helmet, rough=0.3); pk = _mat("rig navy", "#1B2B52", rough=0.7)
    K.box(name + " body", (0, 0, 0), (0.3, 0.2, 0.11), su, bev=0.04, parent=root); K.box(name + " pack", (0.02, 0, 0.08), (0.22, 0.16, 0.07), pk, bev=0.03, parent=root)
    K.sph(name + " helmet", (-0.22, 0, 0.03), 0.085, hm, parent=root, seg=14, ring=8); K.box(name + " visor", (-0.28, 0, 0.0), (0.05, 0.11, 0.05), _mat("visor", "#8FD3F2", rough=0.15), bev=0.015, parent=root)
    for sy in (-1, 1):
        K.capsule(name + " arm", (-0.1, sy * 0.1, 0.0), (-0.24, sy * 0.3, 0.05), 0.035, su, parent=root, seg=8)
        K.capsule(name + " leg", (0.14, sy * 0.07, 0.0), (0.4, sy * 0.2, 0.08), 0.045, su, parent=root, seg=8)
        K.sph(name + " boot", (0.42, sy * 0.21, 0.09), 0.05, DARK(), parent=root, seg=10, ring=6)
    return root


def knife(name="hook knife", sc=1.0):
    """a hook knife: an orange handle with a finger hole, a steel hook with the blade inside its throat. Origin at the
    handle's middle; the hook is at +Z, its mouth toward -X."""
    root = _E(name); og = _mat("knife orange", "#FF6A00", rough=0.45); st = STEEL()
    K.box(name + " handle", (0, 0, 0), (0.03, 0.014, 0.085), og, bev=0.006, parent=root)
    for k in range(10): a0, a1 = RAD(36 * k), RAD(36 * k + 36); K.capsule(name + " finger ring", (0.022 * math.cos(a0), 0, -0.062 + 0.022 * math.sin(a0)), (0.022 * math.cos(a1), 0, -0.062 + 0.022 * math.sin(a1)), 0.007, og, parent=root, seg=6)
    pts = [(0, 0, 0.04), (0.006, 0, 0.075), (-0.008, 0, 0.1), (-0.034, 0, 0.103), (-0.05, 0, 0.082), (-0.05, 0, 0.058)]
    for a, b in zip(pts, pts[1:]): K.capsule(name + " hook", a, b, 0.0075, st, parent=root, seg=8)
    K.box(name + " blade", (-0.02, 0, 0.066), (0.05, 0.003, 0.012), _mat("blade edge", "#E9EDF0", rough=0.15, metal=1.0), bev=0.001, parent=root).rotation_euler = (0, RAD(35), 0)
    root.scale = (sc,) * 3
    return root


def _tops(P, R, n=11):
    """n points on the wrapped chute, spread along the tailplane, in the world (R: the plane's rotation)"""
    return [Vector(P) + R @ Vector((-0.16 + 0.05 * (k % 3), -0.5 + k * 0.1, -0.1)) for k in range(n)]


def _hang(s, P, yaw=-18.0, pitch=0.0, sky="noon", sun=-120, clouds=1, drift=9.0, rock=2.5, dent=False):
    """the picture three beats share and each frames differently: the plane's tail at P, the orange chute wrapped
    round its left tailplane, eleven lines down to the link over his shoulders. Returns dict(...)"""
    s.sky(sky, sun_az=sun); cl = _clouds(s, seed=clouds, drift=drift)
    g = rig(s, handle=False)
    piv = _E("tail pivot", None, tuple(P)); piv.rotation_mode = 'XYZ'
    pl = plane(wrap_dent=dent); _stand(pl, STAB, P, yaw=yaw, pitch=pitch); _spin(s, pl["prop"])
    R = pl["root"].matrix_world.to_3x3().normalized()
    wr, st = wrap(); wr.rotation_mode = 'XYZ'; wr.rotation_euler = (0, RAD(pitch), RAD(yaw)); wr.location = tuple(P); _flutter(s, st)
    bpy.context.view_layer.update()
    for o in (pl["root"], wr): o.parent = piv; o.matrix_parent_inverse = piv.matrix_world.inverted()
    if rock:
        for f in range(1, s.NF + 1, 2): t = (f - 1) / D.FPS; piv.rotation_euler = (RAD(rock * 0.5 * math.sin(t * 2.3)), RAD(rock * math.sin(t * 1.7 + 0.6)), 0); piv.keyframe_insert("rotation_euler", frame=f)
    lines, conf, ris = harness(_tops(P, R), g["shL"], g["shR"])
    return dict(plane=pl, wrap=wr, lines=lines, conf=conf, risers=ris, pivot=piv, rig=g, clouds=cl, R=R)


# ------------------------------------------------------------------------------------------------------------ the beats
# He is about 0.75 tall and his arms are short. The plane flies toward frame LEFT (the jump door and the struck
# tailplane are on its left side, the side the lens sees), so the tail is up and to the left of him and he trails it.

def shot1():
    """nearly three miles up: he hangs under the plane's tail by the orange chute wrapped round it, cloud far below"""
    s = D.Shot(globals(), "tail_over_the_clouds")
    s.hero(u=0.66, height=0.3, face_v=0.34, cam_h=0.42)
    P = Vector((-0.62, 0.05, 1.2))
    h = _hang(s, P, yaw=-16, sky="noon", sun=-120, clouds=1, drift=9.0, rock=3.0)
    s.act([(0.02, "look", h["wrap"]), (0.04, "alarmed"), (0.22, "look", "lens"), (0.3, "whoa"), (0.5, "look", h["wrap"]), (0.62, "worried"), (0.78, "look", "lens"), (0.9, "alarmed")])
    s.happens("high over a deck of cloud he hangs in the air under the tail of a small white plane, held by the lines of an orange parachute that is wrapped round its tailplane and streaming behind it, while the plane rocks", _meshes(h["wrap"])[:10] + _meshes(h["plane"]["root"])[:6] + sum((_meshes(l) for l in h["lines"]), []), 0.0, 0.95, moves=_meshes(h["wrap"]))
    return s.done()


def shot2():
    """the side of the plane at the open jump door: he steps out, the red handle on his chest catches the wing flap,
    the orange spare bursts out behind him, and the plane runs on until its tail slams in beside him and the chute
    wraps it"""
    s = D.Shot(globals(), "jump_door_side")
    s.sky("day", sun_az=-70); _clouds(s, seed=5, drift=14.0, z=(-50.0, -26.0))
    s.hero(u=0.36, height=0.36, face_v=0.46, cam_h=0.55, yaw=10)
    g = rig(s, handle=True)
    pl = plane(); r = pl["root"]
    for k, (col, hx) in enumerate((("#C63A2E", 0.24), ("#2E8F5A", 0.5))):      # two more jumpers waiting in the doorway
        K.sph(f"waiting helmet {k}", (hx, -W_ * 0.9 + 0.16, 0.16), 0.09, _mat(f"helmet {col}", col, rough=0.3), parent=r, seg=14, ring=8)
        K.box(f"waiting body {k}", (hx, -W_ * 0.9 + 0.16, -0.1), (0.2, 0.14, 0.3), _mat(f"suit {col}", col, rough=0.7), bev=0.05, parent=r)
    _stand(pl, DOOR, (0.0, 0.14, -0.02), yaw=0.0); _spin(s, pl["prop"]); p0 = r.location.copy()
    t_snag, t_burst, t_run, t_hit = 0.2, 0.3, 0.4, 0.6
    # the handle's cable goes taut to the flap
    bpy.context.view_layer.update(); hw = g["handle"].matrix_world.translation.copy(); fp = r.matrix_world @ (FLAP + Vector((0.12, 0.1, -0.02)))
    cab = _E("snag"); K.capsule("snagged cable", tuple(hw), tuple(fp), 0.008, _mat("handle red", "#E0201A", rough=0.4), parent=cab, seg=6); K.sph("snag point", tuple(fp), 0.03, _mat("handle red", "#E0201A", rough=0.4), parent=cab, seg=10, ring=6)
    s.appear(cab, t_snag); s.appear(cab, t_run, show=False); s.flash(fp, t_snag, power=40.0, col=(1.0, 0.3, 0.2), dur=0.3, r=0.1, name="snag light")
    # the spare bursts out of his back: a small orange dome that swells behind and above him
    dome = _E("spare chute"); rnd = random.Random(3)
    for k in range(7): a = RAD(51 * k); K.sph(f"spare gore {k}", (0.2 * math.cos(a), 0.2 * math.sin(a), 0.0), 0.3, ORANGE(k), scale=(1, 1, 0.7), parent=dome, seg=16, ring=10)
    K.sph("spare crown", (0, 0, 0.12), 0.3, ORANGE(1), scale=(1, 1, 0.6), parent=dome, seg=16, ring=10)
    c0 = Vector((0.1, 0.16, 0.5)); c1 = Vector((0.62, 0.05, 0.95)); dome.location = c0
    for f in range(1, s.NF + 1):
        u = D._ease(((f - 1) / D.FPS - s.T(t_burst)) / max(1e-6, s.T(0.1))); dome.scale = (0.02 + 0.98 * u,) * 3; dome.keyframe_insert("scale", frame=f)
        dome.location = c0.lerp(c1, u); dome.keyframe_insert("location", frame=f)
    s.appear(dome, t_burst); s.appear(dome, t_hit, show=False)
    dl = _E("spare lines"); [K.capsule(f"spare line {k}", tuple(c1 + Vector((0.25 * math.cos(RAD(72 * k)), 0.2 * math.sin(RAD(72 * k)), -0.1))), tuple((g["shL"] + g["shR"]) / 2 + Vector((0, 0.05, 0.08))), 0.006, LINE(), parent=dl, seg=6) for k in range(5)]
    s.appear(dl, t_burst + 0.08); s.appear(dl, t_hit, show=False)
    # the plane runs on (he is dragged back along it): the tail arrives and stops beside him with the chute round it
    end = Vector((0.6, -0.02, 0.84)); bpy.context.view_layer.update(); stab0 = r.matrix_world @ STAB; p1 = p0 + (end - stab0)
    s.move(r, [(0.0, tuple(p0), None), (t_run, tuple(p0), None), (t_hit, tuple(p1), None), (1.0, tuple(p1 + Vector((-0.02, 0, 0.03))), None)], ease=False)
    wr, st = wrap(); wr.parent = r; wr.location = tuple(STAB); _flutter(s, st); s.appear(wr, t_hit)
    wl, conf, ris = harness([end + Vector((-0.16 + 0.05 * (k % 3), -0.5 + k * 0.1, -0.1)) for k in range(11)], g["shL"], g["shR"])
    for o in wl + [ris]: s.appear(o, t_hit)
    s.flash(end + Vector((-0.2, -0.4, 0)), t_hit, power=160.0, col=(1.0, 0.75, 0.5), dur=0.4, r=0.3, name="tail hit"); s.shake(t_hit, amp=0.03, dur=0.45)
    s.act([(0.02, "look", "lens"), (0.05, "determined"), (0.12, "thumbs_up"), (t_snag + 0.03, "look", cab), (t_snag + 0.06, "surprised"), (t_burst + 0.04, "look", dome), (t_burst + 0.08, "alarmed"), (t_hit + 0.04, "look", wr), (0.74, "whoa"), (0.9, "look", "lens")])
    s.happens("on the step outside the open jump door of a small plane he gives a thumbs up; the red handle on his chest catches on the wing flap above him, an orange parachute bursts out of the pack on his back, and the plane runs on until its tail slams in beside him and the orange chute is wrapped round the tailplane", _meshes(dome)[:6] + _meshes(wr)[:8] + _meshes(cab) + _meshes(r)[:6], 0.1, 0.95, moves=_meshes(dome) + _meshes(r)[:3])
    return s.done()


def shot3():
    """seen wide: the whole plane, nose high, mushing along with him on a string under its tail, and thirteen other
    jumpers pour out of the door one after another and fall away past him"""
    s = D.Shot(globals(), "stalling_plane_wide_sky")
    s.hero(u=0.76, height=0.2, face_v=0.3, cam_h=0.5)
    P = Vector((-0.62, 0.25, 1.3))
    h = _hang(s, P, yaw=-58, pitch=13, sky="afternoon", sun=-30, clouds=9, drift=5.0, rock=4.0)
    r = h["plane"]["root"]; bpy.context.view_layer.update()
    door = r.matrix_world @ (DOOR + Vector((0, -0.15, 0.4))); out = (r.matrix_world.to_3x3() @ Vector((0.2, -1, 0))).normalized()
    suits = ("#D9342B", "#2E8F5A", "#E8B21A", "#2F6FD0", "#8A3FB0", "#F26A12", "#1FA6A0", "#C2185B", "#5B7F1E", "#3A3F8F", "#B0413E", "#0F8F6A", "#D08A1E")
    js = []; rnd = random.Random(7)
    for k, col in enumerate(suits):                          # thirteen, about a third of a second apart
        j = jumper(f"jumper {k}", col); j.rotation_mode = 'XYZ'; t0 = 0.1 + k * 0.058; t1 = min(0.99, t0 + 0.3)
        mid = door + out * 0.9 + Vector((0.5, 0, -0.5)); end = door + out * (1.6 + rnd.uniform(0, 1.2)) + Vector((2.6 + rnd.uniform(-0.5, 0.8), rnd.uniform(-0.5, 0.3), -4.2))
        s.appear(j, t0); s.appear(j, t1, show=False)
        for f in range(D._F(s.T(t0)), D._F(s.T(t1)) + 1):
            u = ((f - 1) / D.FPS - s.T(t0)) / max(1e-6, s.T(t1) - s.T(t0)); p = door.lerp(mid, min(1, u * 2.2)) if u < 0.45 else mid.lerp(end, ((u - 0.45) / 0.55) ** 1.6)
            j.location = p; j.keyframe_insert("location", frame=f); j.rotation_euler = (RAD(40 * u * (1 if k % 2 else -1)), RAD(-25 + 60 * u), RAD(-58 + 90 * u + 20 * k)); j.keyframe_insert("rotation_euler", frame=f)
        js.append(j)
    s.act([(0.02, "look", h["wrap"]), (0.05, "alarmed"), (0.16, "look", js[0]), (0.3, "whoa"), (0.42, "look", js[5]), (0.55, "wave"), (0.7, "look", js[10]), (0.82, "worried"), (0.92, "look", "lens")])
    s.happens("seen from far back, a small white plane flies with its nose pitched high and him dangling on lines under its tail from an orange chute, and thirteen other skydivers in bright suits leap out of its side door one after another and fall away past him", sum((_meshes(j)[:2] for j in js), []) + _meshes(r)[:6] + _meshes(h["wrap"])[:6], 0.05, 0.98, moves=sum((_meshes(j) for j in js), []))
    return s.done()


def shot4():
    """close on him and the lines: he saws at them with a small orange hook knife and they whip away one by one, all
    eleven, until the last goes and the tail shoots up out of the picture"""
    s = D.Shot(globals(), "knife_on_the_lines")
    s.hero(u=0.6, height=0.5, face_v=0.36, cam_h=0.6, yaw=-14)
    P = Vector((-0.42, 0.06, 1.38))
    h = _hang(s, P, yaw=-22, sky="noon", sun=150, clouds=14, drift=7.0, rock=0.0)
    piv, conf = h["pivot"], h["conf"]
    bpy.context.view_layer.update()
    for l in h["lines"]: l.parent = piv; l.matrix_parent_inverse = piv.matrix_world.inverted()
    kn = knife(sc=1.5); kn.rotation_mode = 'XYZ'; kn.rotation_euler = (0, RAD(-20), 0)
    cuts = [0.12 + k * 0.058 for k in range(11)]; t_free = cuts[-1] + 0.05
    a_ = conf + Vector((-0.045, -0.04, 0.035)); b_ = conf + Vector((-0.085, -0.04, 0.085)); keys = [(0.0, "chest"), (0.07, a_)]
    for k, t in enumerate(cuts): keys += [(t - 0.02, b_ if k % 2 else a_), (t + 0.012, a_ if k % 2 else b_)]
    s.handle(kn, keys + [(t_free + 0.04, a_), (0.9, "show"), (1.0, "show")], side="L", back=None, under=0.0)
    order = [5, 2, 8, 0, 10, 4, 7, 1, 9, 3, 6]
    for t, k in zip(cuts, order):                            # a cut line springs away from the knife, up toward the tail
        l = h["lines"][k]; f0 = D._F(s.T(t)); sg = 1 if k % 2 else -1
        for f in range(f0, min(s.NF, f0 + 10) + 1):
            u = (f - f0) / 10.0; l.rotation_euler = (RAD(sg * 28 * u), RAD(-70 * u), 0); l.scale = (1, 1, 1 - 0.55 * u); l.keyframe_insert("rotation_euler", frame=f); l.keyframe_insert("scale", frame=f)
        l.rotation_euler = (0, 0, 0); l.scale = (1, 1, 1); l.keyframe_insert("rotation_euler", frame=max(1, f0 - 1)); l.keyframe_insert("scale", frame=max(1, f0 - 1))
        s.flash(a_, t, power=6.0, col=(1.0, 0.9, 0.7), dur=0.12, r=0.05, name=f"cut {k}")
    s.appear(h["risers"], t_free, show=False)
    s.move(piv, [(0.0, tuple(P), None), (t_free, tuple(P), None), (t_free + 0.1, tuple(P + Vector((-2.5, 0.5, 5.0))), None)], ease=False)
    cl = h["clouds"]; f0 = D._F(s.T(t_free))                  # he drops: the cloud deck rushes up at him
    for f in range(f0, s.NF + 1): u = (f - f0) / max(1, s.NF - f0); cl.location.z = 9.0 * u ** 1.4; cl.keyframe_insert("location", index=2, frame=f)
    s.shake(t_free, amp=0.02, dur=0.4)
    s.act([(0.02, "look", h["wrap"]), (0.05, "determined"), (0.3, "look", kn), (0.5, "angry"), (0.66, "look", h["wrap"]), (t_free + 0.02, "surprised"), (t_free + 0.1, "look", kn), (0.9, "look", "lens"), (0.93, "happy")])
    s.happens("close up, hanging by eleven white lines from an orange chute wrapped round the plane's tail above him, he saws at the lines with a small orange hook knife and they spring away one after another until the last is cut and the tail shoots up out of the picture as he drops", sum((_meshes(l) for l in h["lines"]), []) + _meshes(kn) + _meshes(h["wrap"])[:6], 0.05, 0.95, moves=_meshes(kn) + sum((_meshes(l) for l in h["lines"]), []))
    return s.done()


def shot5():
    """a grass airstrip: he is down, his blue and yellow canopy settling on the grass behind him; the plane lands on
    the strip with the orange rag still on its bent tail; he holds up the little knife beside a board that says it
    is not required"""
    s = D.Shot(globals(), "grass_airstrip")
    s.sky("day", sun_az=-50); s.ground("grass", area=(-30, 30, -8, 70), relief=0.04, seed=3)
    s.hero(u=0.3, height=0.4, face_v=0.56, cam_h=0.6)
    g = rig(s, handle=False)
    K.box("airstrip", (0, 5.4, 0.06), (70, 3.2, 0.04), _mat("strip gravel", "#8D8778", rough=0.95), bev=0.0)
    for k in range(-7, 8): K.box(f"strip marker {k}", (k * 2.5, 3.65, 0.14), (0.5, 0.12, 0.22), _mat("marker white", "#F2F2EE", rough=0.7), bev=0.02)
    s.kit("house", loc=(-7.5, 18, 0), w=6.0, d=4.5, h=2.4, wall="#B9C1C7", roof="#6C7A86", seed=2)
    # his main canopy, seven cells, settling behind him
    can = _E("main canopy"); cells = ("#1E63C8", "#F2C21A")
    for k in range(7):
        a = RAD(-36 + 12 * k); K.box(f"canopy cell {k}", (1.9 * math.sin(a), 0, 1.9 * math.cos(a) - 1.9), (0.42, 1.0, 0.12), _mat(f"canopy {cells[k % 2]}", cells[k % 2], rough=0.7), bev=0.05, parent=can).rotation_euler = (0, a, 0)
    can.rotation_mode = 'XYZ'
    s.move(can, [(0.0, (-0.1, 0.5, 2.05), (0, 0, 12)), (0.12, (-0.15, 0.6, 1.95), (6, 0, 12)), (0.36, (-0.5, 1.7, 0.42), (62, 6, 20)), (1.0, (-0.52, 1.75, 0.4), (64, 6, 20))])
    cl = _E("main lines"); [K.capsule(f"main line {k}", (-0.1 + 1.9 * math.sin(RAD(-36 + 12 * k)), 0.5, 2.0 + 1.9 * math.cos(RAD(-36 + 12 * k)) - 1.9), tuple((g["shL"] + g["shR"]) / 2 + Vector((0, 0.04, 0.06))), 0.005, LINE(), parent=cl, seg=6) for k in range(7)]
    s.appear(cl, 0.1, show=False)
    # the plane comes down the strip, the orange rag on its bent tail
    pl = plane("landing plane", wrap_dent=True); r = pl["root"]; r.rotation_mode = 'XYZ'; _spin(s, pl["prop"], rps=6.0)
    wr, st = wrap("rag on the tail", random.Random(8)); wr.parent = r; wr.location = tuple(STAB); wr.scale = (0.8,) * 3; _flutter(s, st, amp=10.0)
    s.move(r, [(0.0, (13.0, 5.4, 1.7), (0, -5, 0)), (0.28, (6.0, 5.4, 1.0), (0, -2, 0)), (0.7, (0.5, 5.4, 0.98), (0, 0, 0)), (1.0, (0.0, 5.4, 0.98), (0, 0, 0))], ease=False)
    s.dust((6.0, 5.2, 0.1), 0.3, w=1.4, h=0.8, dur=1.2, col=(0.6, 0.56, 0.48), dens=1.0)
    # the knife, and the board beside him
    kn = knife(sc=2.6); kn.rotation_mode = 'XYZ'
    s.handle(kn, [(0.0, "low"), (0.4, "chest"), (0.56, "show"), (1.0, "show")], side="R", back=None, under=0.0)
    hp = s.hand_point("R", "show", 0.0)
    bd = _board("gear board", ["HOOK KNIFE", "NOT REQUIRED"], w=0.62, h=0.26, sizes=[0.07, 0.062], th=0.02)
    bp = Vector((hp.x + 0.42, hp.y + 0.25, hp.z - 0.1)); _put(bd, tuple(bp), math.degrees(math.atan2((s.C - bp).x, -(s.C - bp).y)))
    K.box("gear board post", (bp.x, bp.y + 0.02, (bp.z - 0.13) / 2), (0.05, 0.04, bp.z - 0.13), _mat("post wood", "#7A5A3A", rough=0.8), bev=0.006)
    s.act([(0.02, "look", can), (0.06, "surprised"), (0.2, "happy"), (0.34, "look", r), (0.46, "whoa"), (0.58, "look", kn), (0.7, "look", bd), (0.8, "wry"), (0.9, "look", "lens")])
    s.happens("on a grass airstrip he stands safe as his blue and yellow parachute settles onto the grass behind him, the small white plane lands on the strip with an orange rag still wrapped on its bent tail, and he holds up a little orange hook knife beside a board that reads HOOK KNIFE NOT REQUIRED", _meshes(kn) + _meshes(can)[:7] + _meshes(r)[:6] + _meshes(bd), 0.0, 0.95, moves=_meshes(kn) + _meshes(can) + _meshes(r)[:3])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
