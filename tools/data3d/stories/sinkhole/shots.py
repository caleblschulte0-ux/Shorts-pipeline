"""the sinkhole insurance won't pay for (Smyrna, Tennessee, 2026): a daily-pipeline short staged with store/director.py.
Five beats, five BUILT places, one locked lens each, five different events: the turf at the rim of a black hole in a
back lawn crumbles and the board over it slides in as he jumps back; his mower's front wheel drops into a hole the
size of a softball and the mower lurches nose-down under his hands; he lowers a yellow tape measure into the hole and
the tape runs out with no bottom; as the adjuster he slams a red DENIED stamp onto a SINKHOLE INSURANCE policy; and
he tips junk into the hole and it drops away into the dark."""
import math, random
import bpy
from mathutils import Vector, Matrix, Euler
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


SOIL = "#3E2C1E"


def pit(s, hc, r, depth=2.6, lip=0.12, seed=0):
    """a round hole in a lawn at hc (x, y), radius r: the lawn's own ground drops away at a broken lip of bare soil,
    a raw soil wall goes straight down and the bottom is never seen (a black void under the wall). Returns its parts."""
    cx, cy = hc; rnd = random.Random(seed)
    soil = _mat("raw soil", SOIL, rough=0.95); void = _mat("void black", "#020202", rough=1.0)
    n = 40; vs = []; faces = []
    rr = [r * (1.0 + 0.08 * math.sin(3 * k * 2 * math.pi / n + seed) + 0.04 * rnd.uniform(-1, 1)) for k in range(n)]
    for ring, (z, grow) in enumerate(((0.012, lip), (0.0, 0.0), (-0.12, -0.01), (-depth, -0.04))):       # polish 1: the hook read as a shallow brown bowl; the soil is a band, black below it
        for k in range(n):
            a = 2 * math.pi * k / n; q = rr[k] + grow
            vs.append((cx + q * math.cos(a), cy + q * math.sin(a), z))
    low = []
    for ring in range(3):
        for k in range(n):
            a, b = ring * n + k, ring * n + (k + 1) % n; (faces if ring < 2 else low).append((a, b, b + n, a + n))
    wall = _mesh("hole wall", vs, faces, soil, smooth=True)
    dark = _mesh("hole wall dark", vs, low, void, smooth=True)         # the look, rev 1: the inside read shallow; below a third of a metre it is black all the way down
    disc = K.cyl("hole dark", (cx, cy, -depth + 0.1), r * 1.02, 0.02, void, v=40)
    return [wall, dark, disc]


def fence(s, x0, x1, y, h=0.55):
    """a white picket fence along y"""
    w = _mat("fence white", "#ECE9E1", rough=0.6); x = x0
    while x < x1:
        K.box("picket", (x, y, h / 2), (0.07, 0.025, h), w, bev=0.008); x += 0.16
    for z in (h * 0.3, h * 0.75): K.box("fence rail", ((x0 + x1) / 2, y + 0.02, z), (x1 - x0, 0.02, 0.05), w, bev=0.004)


def house(s, loc, yaw, seed=5, wall="#D9CBB0"):
    return s.kit("house", loc=loc, yaw=yaw, seed=seed, storeys=1, wall=wall, roof="#4A3F38", weather=0.2)


# ------------------------------------------------------------------------------------------------------------ the beats
# He is about 0.75 tall and his arms are short (a hand is never more than about 0.11 from its shoulder), so what he
# works is in his hand or right beside him, and every built thing is sized to him. L is frame left, R is frame right.

def shot1():
    """a back lawn on a hazy afternoon, a brick-red house behind: at his feet a black hole as wide as he is tall, two
    boards laid over it; the turf at its rim breaks off in lumps and drops in, a board tips and slides into the dark,
    and he jumps back from the edge"""
    s = D.Shot(globals(), "afternoon_backyard_hole"); s.sky("afternoon", sun_az=-110)
    s.hero(u=0.72, height=0.28, face_v=0.55, cam_h=1.3)            # the look, rev 1: three shots had him left of the pit; here he is right of it, the lens looking down into it
    hc = (-0.68, 0.2); r = 0.5
    FX.ground("lawn", area=(-14, 14, -4, 30), zfn=lambda x, y: -2.0 if (x - hc[0]) ** 2 + (y - hc[1]) ** 2 < (r + 0.03) ** 2 else 0.03 * FX.fbm(x * 0.35, y * 0.35, 0), step=0.06)
    pit(s, hc, r, seed=1)
    house(s, (1.2, 6.5, 0), -16, seed=3, wall="#A9573E")
    fence(s, -6.0, 6.0, 10.5)
    s.model("garden_hose_wall_mounted_01", at=(-1.4, 6.6, 0), yaw=10, scale=1.0)
    for k in range(7): s.model("shrub_0%d" % (1 + k % 3), at=(-4.0 + 1.3 * k, 9.6 + 0.3 * (k % 2), 0), yaw=50 * k, scale=1.1)
    s.model("planter_box_01", at=(1.6, 2.6, 0), yaw=-20, scale=1.0)
    s.model("wooden_picnic_table", at=(-2.1, 3.6, 0), yaw=25, scale=1.0)          # polish 1: the higher lens saw an open lawn (EMPTY 23%); a lived-in yard
    s.model("rock_moss_set_02", at=(0.4, 1.5, 0), yaw=40, scale=0.6)
    for k, (x, y) in enumerate(((-0.4, 5.0), (2.6, 4.2), (-3.2, 6.0))): s.model("shrub_0%d" % (1 + k), at=(x, y, 0), yaw=70 * k, scale=0.9)
    plank = FX.ph_mat("weathered_planks", scale=0.6, name="board planks")
    b2 = K.box("board", (hc[0] + 0.02, hc[1] - 0.15, 0.03), (1.0, 0.2, 0.03), plank, bev=0.006); b2.rotation_mode = 'XYZ'
    t_go = 0.3
    s.move(b2, [(0.0, tuple(b2.location), (0, 0, 0)), (t_go, tuple(b2.location), (0, 0, 0)), (t_go + 0.06, (hc[0] + 0.1, hc[1] - 0.1, -0.1), (0, -35, 8)), (t_go + 0.18, (hc[0] + 0.05, hc[1], -2.4), (0, -80, 15)), (1.0, (hc[0] + 0.05, hc[1], -2.4), (0, -85, 15))], ease=False, by="slide")
    soil = _mat("rim soil", SOIL, rough=0.95); turf = FX.ph_mat("leafy_grass", scale=0.5, tint="#B9D98E", name="rim turf")
    rnd = random.Random(4); lumps = []
    for k in range(7):
        a = math.radians(-20 + 26 * k); p = Vector((hc[0] + (r + 0.05) * math.cos(a), hc[1] + (r + 0.05) * math.sin(a), 0.02))
        o = _E(f"rim lump {k}"); K.sph("lump soil", (0, 0, -0.03), 0.07, soil, scale=(1.3, 1.0, 0.7), parent=o, seg=12, ring=8)
        K.box("lump turf", (0, 0, 0.01), (0.16, 0.13, 0.02), turf, bev=0.01, parent=o); o.location = p; o.rotation_mode = 'XYZ'
        t0 = t_go - 0.06 + 0.05 * k
        s.fall(o, tuple(p), (hc[0] + 0.3 * (p.x - hc[0]), hc[1] + 0.3 * (p.y - hc[1]), -2.4), t0, t0 + 0.16, spin=(rnd.uniform(-180, 180), rnd.uniform(-180, 180), 0))
        lumps.append(o)
    s.dust(Vector((hc[0], hc[1], 0.05)), t_go + 0.02, w=0.7, h=0.5, dur=1.4, col=(0.36, 0.27, 0.19), dens=1.6)
    s.act([(0.02, "look", Vector((hc[0], hc[1], 0))), (0.05, "worried"), (t_go - 0.02, "whoa"), (t_go + 0.02, "alarmed"), (t_go + 0.03, "step", (0.14, -0.1)), (0.6, "look", "lens"), (0.66, "face", "alarmed"), (0.82, "look", Vector((hc[0], hc[1], 0)))])
    s.happens("in a back lawn in front of a red house, a round black hole as wide as he is tall opens at his feet with two boards laid across it; lumps of turf break off its rim and drop in, one board tips and slides down into the dark, dust puffs up, and he jumps back from the edge", lumps + [b2], t_go - 0.06, 0.95, moves=lumps + [b2])
    return s.done()


def mower(name):
    """a push mower sized to him: a red deck on four wheels, an engine on top, a handle rising back to a bar.
    Origin on the ground under the deck's centre; the handle bar at local (-0.5, 0, 0.5)"""
    root = _E(name); red = _mat("mower red", "#B5231C", rough=0.35); blk = _mat("mower black", "#151515", rough=0.6)
    steel = _mat("mower steel", "#8E949A", rough=0.3, metal=1.0)
    K.box(name + " deck", (0, 0, 0.1), (0.46, 0.4, 0.08), red, bev=0.03, parent=root)
    K.cyl(name + " engine", (0.02, 0, 0.19), 0.1, 0.12, blk, parent=root, v=20)
    K.cyl(name + " cap", (0.02, 0, 0.26), 0.05, 0.03, steel, parent=root, v=16)
    for (x, y) in ((0.17, 0.21), (0.17, -0.21), (-0.17, 0.21), (-0.17, -0.21)):
        K.cyl(name + " wheel", (x, y, 0.065), 0.065, 0.04, blk, rot=(RAD(90), 0, 0), parent=root, v=20)
        K.cyl(name + " hub", (x, y * 1.06, 0.065), 0.03, 0.01, steel, rot=(RAD(90), 0, 0), parent=root, v=12)
    for y in (0.15, -0.15): K.capsule(name + " handle", (-0.2, y, 0.13), (-0.5, y * 1.1, 0.5), 0.014, steel, parent=root, seg=8)
    K.capsule(name + " bar", (-0.5, 0.17, 0.5), (-0.5, -0.17, 0.5), 0.018, blk, parent=root, seg=8)
    return root


def shot2():
    """a front lawn in bright morning sun, a white house and a hedge behind: he pushes a red mower over the grass,
    clippings spraying; its front wheel drops into a hole no bigger than a softball with a clunk, the mower lurches
    nose-down and he is jerked forward on the handle"""
    s = D.Shot(globals(), "morning_front_lawn_mower"); s.sky("noon", sun_az=-140)
    s.hero(u=0.16, height=0.33, face_v=0.5, cam_h=0.35, yaw=60)          # polish 2: "the mower barely moves" from far off; a low lens close to the wheel, unlike the hook's high one
    d = s.data
    pR = s.hand_point("R", (0.75, 0.15, -0.2), 0.0); pL = s.hand_point("L", (0.75, 0.15, -0.2), 0.0)
    bar = (pR + pL) / 2; fw = Vector(d.forward()); fw = Vector((fw.x, fw.y, 0)).normalized(); yaw = math.degrees(math.atan2(fw.y, fw.x))
    m = mower("mower"); m.rotation_mode = 'XYZ'
    sc = bar.z / 0.5
    base = bar + fw * 0.5 * sc; base.z = 0.0
    m.location = base; m.rotation_euler = (0, 0, RAD(yaw)); m.scale = (sc,) * 3
    bpy.context.view_layer.update()
    front = m.matrix_world @ Vector((0.17 + 0.2, -0.21, 0.0)); hc = (front.x, front.y); r = 0.05     # polish 1: the wheel rolled 0.08 and the hole sat 0.16 ahead, so it never dropped in; the hole now sits where the wheel arrives, softball-sized     # the look, rev 1: no hole in frame; it sits a wheel's width ahead and the mower rolls onto it
    FX.ground("lawn", area=(-14, 14, -4, 30), zfn=lambda x, y: -2.0 if (x - hc[0]) ** 2 + (y - hc[1]) ** 2 < (r + 0.03) ** 2 else 0.02 * FX.fbm(x * 0.35, y * 0.35, 3), step=0.05)
    pit(s, hc, r, lip=0.04, seed=2)
    ball = _E("softball"); K.sph("softball leather", (0, 0, 0.045), 0.045, _mat("softball white", "#F1EEE2", rough=0.55), parent=ball, seg=20, ring=14)
    for k in (-1, 1): K.cyl("softball seam", (0, 0.0, 0.045), 0.0455, 0.006, _mat("seam red", "#B52020", rough=0.6), rot=(RAD(90), RAD(25 * k), 0), parent=ball, v=24, bev=0.0)
    ball.location = (hc[0] - 0.06, hc[1] - 0.15, 0.0)      # a softball beside the hole, on the lens side of it: the size it was (polish 1, moved into frame polish 2)
    house(s, (1.6, 7.0, 0), -14, seed=8, wall="#EDEBE4")
    for k in range(9): s.model("shrub_0%d" % (1 + k % 3), at=(-3.6 + 0.9 * k, 5.2 + 0.2 * (k % 2), 0), yaw=40 * k, scale=1.0)
    t_drop = 0.42
    keys = []
    for f in range(1, s.NF + 1):                              # it hums, then the wheel drops and it pitches nose-down about the rear axle
        tt = (f - 1) / D.FPS; u = max(0.0, min(1.0, (tt - s.T(t_drop)) / 0.18))
        bump = 1.0 - (1 - u) ** 3 if u < 1 else 1.0
        roll = max(0.0, min(1.0, (tt - (s.T(t_drop) - 1.0)) / 1.0)) * 0.2 * sc      # polish 2: it rolls a visible distance in the last second before the drop, as he walks it (his step below)
        e = Euler((RAD(14 * bump), RAD(22 * bump + 0.6 * math.sin(tt * 70) * (1 - bump)), RAD(yaw)), 'XYZ')
        rear = Vector((-0.17, 0.0, 0.0)) * sc                 # it pivots on the REAR axle: the front wheel drops into the hole, the handle barely moves in his hands
        pivot = base + fw * roll + Euler((0, 0, RAD(yaw)), 'XYZ').to_matrix() @ rear
        m.rotation_euler = e; m.location = pivot - e.to_matrix() @ rear + Vector((0, 0, 0.003 * math.sin(tt * 90) * (1 - bump)))
        m.keyframe_insert("rotation_euler", frame=f); m.keyframe_insert("location", frame=f)
    s._caused = getattr(s, "_caused", set()) | {m.name}       # he pushes it: his hands are on the bar every frame
    for side, off in (("R", -0.12), ("L", 0.12)):
        def at_bar(t, off=off):
            bpy.context.view_layer.update(); s.sc.frame_set(int(t * D.FPS) + 1); bpy.context.view_layer.update(); return m.matrix_world @ Vector((-0.5, off, 0.5))
        s.data.reach(side, at_bar, 0.0, s.T(1.0), back=None)
    grass = _mat("clippings", "#5E8A35", rough=0.8)
    side_out = m.matrix_world @ Vector((0.0, 0.25, 0.08))
    for k in range(4): s.debris(side_out, 18, 0.02 + 0.09 * k, grass, speed=1.6, size=(0.01, 0.025), seed=40 + k, spread=0.5, up=0.8)
    s.dust(Vector((hc[0], hc[1], 0.03)), t_drop + 0.02, w=0.35, h=0.3, dur=1.2, col=(0.4, 0.3, 0.2), dens=1.6)
    s.shake(t_drop + 0.01, amp=0.012, dur=0.3)
    t_step = t_drop - 1.0 / (s.NF / D.FPS); stp = fw * 0.2 * sc
    s.act([(t_step, "step", (stp.x, stp.y)), (0.02, "look", m), (0.04, "happy"), (t_drop + 0.01, "whoa"), (t_drop + 0.04, "surprised"), (0.56, "look", Vector((hc[0], hc[1], 0))), (0.6, "worried"), (0.72, "look", "lens"), (0.76, "face", "alarmed")])
    s.happens("on a sunny front lawn he pushes a red lawn mower, grass clippings spraying out of its side; its front wheel drops into a small round hole in the lawn with a jolt, the mower pitches nose-down and his hands are jerked forward on the handle", _meshes(m), 0.0, 0.95, moves=_meshes(m))
    return s.done()


def shot3():
    """dusk, the yard cut open like a slice of cake: he stands on the lawn holding a yellow tape measure over the hole,
    and below the grass we see the shaft in the cut earth, its yellow blade running down it, past layer after layer of
    soil and limestone, to the bottom of the frame and on, and never touching anything"""
    s = D.Shot(globals(), "dusk_yard_cutaway"); s.sky("sunset", sun_az=-30)
    s.hero(u=0.42, height=0.2, face_v=0.84, cam_h=0.2, yaw=40)     # the look, rev 1: the tape's length hid in the black and the shot repeated the others; here the earth is cut away and its whole run is seen
    hp = s.hand_point("R", "out", 0.0)
    hc = (hp.x + 0.04, hp.y + 0.02); r = 0.16
    yf = hc[1] - 0.04                                            # the cut face: just in front of the shaft's centre, so the shaft is open to the lens
    soil = _mat("earth soil", "#4A3424", rough=0.95)
    earth = K.box("earth block", (0, yf + 2.0, -2.5), (9.0, 4.0, 5.0), soil, bev=0.0)
    cut = K.cyl("shaft cutter", (hc[0], hc[1], -2.4), r, 5.2, soil, v=40)
    md = earth.modifiers.new("shaft", "BOOLEAN"); md.operation = 'DIFFERENCE'; md.object = cut
    cut.hide_render = True; cut.hide_viewport = True
    layers = [("#5B3F2A", 0.0, -0.35), ("#7A5A3A", -0.35, -0.9), ("#8C7A64", -0.9, -1.5), ("#A39A88", -1.5, -2.4), ("#8E8778", -2.4, -3.4), ("#B0A894", -3.4, -5.0)]
    for k, (col, z0, z1) in enumerate(layers):                   # soil, clay, then limestone: bands on the cut face either side of the shaft
        m = FX.ph_mat("gray_rocks" if k >= 2 else "brown_mud", scale=0.6, tint=col, name=f"stratum {k}")
        for x0, x1 in ((-4.5, hc[0] - r), (hc[0] + r, 4.5)):
            K.box("stratum", ((x0 + x1) / 2, yf - 0.004, (z0 + z1) / 2), (x1 - x0, 0.01, z0 - z1), m, bev=0.0)
    void = _mat("shaft dark", "#050404", rough=1.0)
    K.box("shaft back", (hc[0], hc[1] + r * 0.7, -2.6), (r * 1.6, 0.02, 5.0), void, bev=0.0)
    FX.ground("lawn", area=(-14, 14, yf, 30), zfn=lambda x, y: -2.0 if (x - hc[0]) ** 2 + (y - hc[1]) ** 2 < (r + 0.02) ** 2 else 0.0, step=0.05)
    K.box("turf edge", (0, yf + 0.01, -0.03), (9.0, 0.02, 0.06), FX.ph_mat("leafy_grass", scale=0.4, tint="#9DB878", name="turf edge"), bev=0.0)
    for k in range(5): s.model("shrub_0%d" % (1 + k % 3), at=(-1.8 + 0.9 * k, 3.2 + 0.3 * (k % 2), 0), yaw=70 * k, scale=1.0)
    s.kit("house", loc=(-1.6, 5.0, 0), yaw=20, seed=11, storeys=1, wall="#6E8A9A", roof="#2F3236", weather=0.4)
    case = _E("tape case"); yl = _mat("tape yellow", "#F2C21B", rough=0.4); bk = _mat("tape black", "#1A1A1A", rough=0.5)
    K.box("tape body", (0, 0, 0), (0.12, 0.06, 0.12), yl, bev=0.03, parent=case)
    K.cyl("tape hub", (0, -0.032, 0), 0.035, 0.006, bk, rot=(RAD(90), 0, 0), parent=case, v=16)
    K.box("tape grip", (0, 0, -0.065), (0.07, 0.045, 0.014), bk, bev=0.004, parent=case)
    s.handle(case, [(0.0, "chest"), (0.1, "out"), (1.0, "out")], side="R", back=None, under=0.06)
    reel = _E("tape blade root")
    blade = K.box("tape blade", (0, 0, -0.5), (0.035, 0.004, 1.0), _mat("tape blade yellow", "#F0C628", rough=0.35, metal=0.2, emit=0.4), bev=0.0, parent=reel)
    for k in range(10): K.box("tape mark", (0, -0.003, -0.05 - 0.1 * k), (0.02, 0.002, 0.005), bk, bev=0.0, parent=blade)
    t0, t1 = 0.1, 0.8
    for f in range(1, s.NF + 1):
        tt = (f - 1) / D.FPS; s.sc.frame_set(f); bpy.context.view_layer.update()
        reel.location = case.matrix_world @ Vector((0.0, 0.0, -0.065)); reel.keyframe_insert("location", frame=f)
        u = max(0.0, min(1.0, (tt - s.T(t0)) / max(1e-6, s.T(t1) - s.T(t0))))
        reel.scale = (1.0, 1.0, 0.01 + 4.6 * u); reel.keyframe_insert("scale", frame=f)
    s.glow(Vector((hc[0], yf - 0.3, -0.6)), power=30.0, col=(1.0, 0.85, 0.6), r=0.2, name="shaft fill light")
    s.shake(t1, amp=0.006, dur=0.2)
    s.act([(0.02, "look", case), (0.05, "determined"), (0.2, "look", Vector((hc[0], hc[1], -0.4))), (0.45, "face", "wry"), (t1 - 0.02, "surprised"), (t1 + 0.02, "whoa"), (0.86, "look", "lens"), (0.9, "worried")])
    s.happens("the yard is cut open like a slice of cake: he stands on the lawn holding a yellow tape measure over a hole, and below the grass a narrow shaft runs down through bands of soil and pale limestone; the yellow tape runs down it, longer and longer, past the bottom of the picture, and never touches anything", _meshes(case) + [blade], 0.1, 0.95, moves=[blade] + _meshes(case))
    return s.done()


def shot4():
    """an insurance office with green walls and a big window on a grey day: on the desk lies a policy reading
    SINKHOLE INSURANCE; he swings a big rubber stamp up and slams it down, and DENIED is printed across the policy in red"""
    s = D.Shot(globals(), "insurance_office_stamp")
    s.room(floor="herringbone_parquet", wall="painted_plaster_wall", tint="#7E9A84", w=(-2.4, 2.6), d=(-3.6, 1.6), h=1.9, window=(-2.0, -0.6), sky="overcast", sun_az=-120, lamp=150.0, trim="#3E4A42", floor_tile=1.2)
    s.hero(u=0.28, height=0.46, face_v=0.6, cam_h=1.05)
    hp = s.hand_point("R", "low", 0.0); dz = hp.z - 0.02
    wood = FX.ph_mat("wood_floor", scale=0.6, tint="#8A5A3A", name="desk wood")
    dx, dy = hp.x + 0.35, hp.y + 0.22
    K.box("desk top", (dx, dy, dz - 0.02), (1.1, 0.6, 0.04), wood, bev=0.01)
    for (ox, oy) in ((-0.5, -0.25), (0.5, -0.25), (-0.5, 0.25), (0.5, 0.25)): K.box("desk leg", (dx + ox, dy + oy, (dz - 0.04) / 2), (0.05, 0.05, dz - 0.04), wood, bev=0.006)
    s.model("desk_lamp_arm_01", at=(dx + 0.4, dy + 0.15, dz), yaw=200, scale=0.8)
    s.model("wooden_bookshelf_worn", at=(1.2, 1.3, 0), yaw=180, scale=1.0)
    pp = Vector((hp.x + 0.3, hp.y + 0.2, dz + 0.003))
    pol = _E("policy"); K.box("policy paper", (0, 0, 0), (0.42, 0.56, 0.003), _mat("paper white", "#F5F3EC", rough=0.7), bev=0.0, parent=pol)
    ink = _mat("paper ink", "#1E2A3A", rough=0.6)
    K.text("policy title", "SINKHOLE", (0, 0.2, 0.003), 0.075, (0, 0, 0), ink, extrude=0.001, parent=pol)
    K.text("policy title 2", "INSURANCE", (0, 0.12, 0.003), 0.062, (0, 0, 0), ink, extrude=0.001, parent=pol)
    for k in range(6): K.box("policy line", (0, 0.04 - 0.045 * k, 0.002), (0.32, 0.01, 0.001), _mat("print grey", "#9AA0A8"), bev=0.0, parent=pol)
    red = _mat("stamp red", "#C41E1E", rough=0.5); ink_red = _mat("denied ink", "#9E1010", rough=0.7)
    den = K.text("denied", "DENIED", (0, -0.03, 0.004), 0.11, (0, 0, RAD(12)), ink_red, extrude=0.001, parent=pol)    # made BEFORE the policy is moved: a child made after it keeps its world place (the first stills printed DENIED on the floor)
    pol.location = pp; pol.rotation_mode = 'XYZ'; pol.rotation_euler = (0, 0, RAD(_to_lens(s, pp)))      # the print reads the right way up to the lens
    swood = FX.ph_mat("wood_floor", scale=0.3, tint="#8A5A32", name="stamp wood")      # the look, rev 1: a red slab read as a book; a rubber stamp is a wooden handle over a thin rubber pad
    st = _E("stamp"); K.box("stamp rubber", (0, 0, 0.006), (0.2, 0.11, 0.012), _mat("stamp rubber", "#2A2A2A", rough=0.8), bev=0.002, parent=st)
    K.box("stamp mount", (0, 0, 0.025), (0.2, 0.11, 0.026), swood, bev=0.006, parent=st)
    K.cyl("stamp neck", (0, 0, 0.075), 0.022, 0.08, swood, parent=st, v=16)
    K.sph("stamp knob", (0, 0, 0.135), 0.05, swood, scale=(1.0, 1.0, 0.85), parent=st, seg=20, ring=12)
    t_slam = 0.44
    s.handle(st, [(0.0, "chest"), (0.28, "up"), (t_slam - 0.04, "up"), (t_slam, pp + Vector((0, 0, 0.005))), (t_slam + 0.12, pp + Vector((0, 0, 0.005))), (0.7, "chest"), (1.0, "chest")], side="R", back=None, under=0.0)
    s.appear(den, t_slam)
    s.shake(t_slam, amp=0.01, dur=0.25)
    s.act([(0.02, "look", pol), (0.05, "face", "wry"), (0.26, "angry"), (t_slam + 0.02, "determined"), (0.62, "look", "lens"), (0.66, "face", "wry"), (0.85, "shrug")])
    s.happens("in an insurance office with green walls, a policy lies on a wooden desk reading SINKHOLE INSURANCE; he raises a big red rubber stamp and slams it down, and DENIED appears printed across the policy in red", _meshes(st) + [den] + _meshes(pol)[:3], 0.2, 0.95, moves=_meshes(st) + [den])
    return s.done()


def shot5():
    """a grey overcast back lot behind the house, gravel, a rusted fence: beside the black hole sits a pile of junk;
    he carries a cardboard box over the hole and lets it drop away into the dark, then a tyre after it"""
    s = D.Shot(globals(), "overcast_back_lot_junk"); s.sky("overcast", sun_az=-60)
    s.hero(u=0.4, height=0.3, face_v=0.55, cam_h=0.85)          # the look, rev 1: the third shot of him left of the pit; here the pit is on his right hand, frame left
    hp = s.hand_point("R", "out", 0.0)
    out = Vector((hp.x, hp.y, 0)).normalized()
    hc = (hp.x + out.x * 0.3, hp.y + out.y * 0.3 + 0.1); r = 0.4
    FX.ground("grass", area=(-14, 14, -4, 30), zfn=lambda x, y: -2.0 if (x - hc[0]) ** 2 + (y - hc[1]) ** 2 < (r + 0.03) ** 2 else 0.04 * FX.fbm(x * 0.35, y * 0.35, 9), step=0.06)
    pit(s, hc, r, seed=5)
    s.kit("house", loc=(1.8, 6.5, 0), yaw=-20, seed=21, storeys=1, wall="#8B9AA6", roof="#3A3A3A", weather=0.5)
    s.model("old_tyre", at=(hc[0] - 0.7, hc[1] + 0.6, 0), yaw=20, scale=0.8)
    s.model("metal_trash_can", at=(hc[0] - 1.0, hc[1] + 1.2, 0), yaw=-15, scale=0.8)
    s.model("wooden_crate_01", at=(hc[0] - 0.3, hc[1] + 1.3, 0), yaw=35, scale=0.7)
    s.model("cardboard_box_01", at=(hc[0] - 0.9, hc[1] + 0.2, 0), yaw=10, scale=0.8)
    s.model("rusted_wheel_rim_01", at=(hc[0] + 0.9, hc[1] + 1.6, 0), yaw=60, scale=0.9)      # polish 1: a bare dirt field (EMPTY 26%); a back lot full of junk
    s.model("cement_bag", at=(hc[0] + 1.6, hc[1] + 2.4, 0), yaw=-30, scale=1.0)
    s.model("barrel_03", at=(hc[0] - 1.8, hc[1] + 2.6, 0), yaw=10, scale=0.9)
    s.model("wooden_picnic_table", at=(hc[0] + 2.4, hc[1] + 3.6, 0), yaw=-15, scale=1.0)
    for k, (x, y) in enumerate(((-2.8, 4.4), (0.6, 4.8), (3.4, 5.2))): s.model("shrub_0%d" % (1 + k), at=(hc[0] + x, hc[1] + y, 0), yaw=60 * k, scale=0.9)
    over = Vector((hc[0] - 0.05, hc[1] - 0.05, hp.z))
    box = _E("cardboard box"); K.box("box body", (0, 0, 0), (0.16, 0.14, 0.13), _mat("cardboard", "#A87B4F", rough=0.85), bev=0.008, parent=box)
    K.box("box tape", (0, 0, 0.066), (0.165, 0.03, 0.002), _mat("box tape", "#C9A46A", rough=0.4), bev=0.0, parent=box); box.rotation_mode = 'XYZ'
    t_let = 0.3
    s.handle(box, [(0.0, "low"), (t_let - 0.08, (0.35, 0.8, -0.5)), (t_let, (0.35, 0.85, -0.5))], side="R", back=0.25, under=None)
    s.sc.frame_set(int(s.T(t_let) * D.FPS) + 1); bpy.context.view_layer.update(); p0 = box.matrix_world.translation.copy()
    s.fall(box, tuple(p0), (hc[0], hc[1], -2.5), t_let + 0.01, t_let + 0.18, spin=(120, 60, 30)); s.appear(box, t_let + 0.2, show=False)
    rim = _mat("rim crumbs", SOIL, rough=0.95)
    ty = _E("small tyre"); rub = _mat("tyre rubber", "#1B1B1B", rough=0.8)
    bm = K.torus("tyre ring", (0, 0, 0), 0.075, 0.035, rub, parent=ty) if hasattr(K, "torus") else K.cyl("tyre ring", (0, 0, 0), 0.1, 0.06, rub, rot=(RAD(90), 0, 0), parent=ty, v=24)
    K.cyl("tyre hub", (0, 0, 0), 0.045, 0.065, _mat("rim steel", "#7A7F86", rough=0.4, metal=1.0), rot=(RAD(90), 0, 0), parent=ty, v=16)
    ty.rotation_mode = 'XYZ'
    t_grab, t_let2 = 0.38, 0.6
    s.handle(ty, [(t_grab, "low"), (t_let2 - 0.08, (0.35, 0.8, -0.6)), (t_let2, (0.35, 0.85, -0.6))], side="R", back=0.25, under=None)      # the look, rev 1: held at "out" it sat at his mouth
    s.appear(ty, t_grab - 0.02)
    s.sc.frame_set(int(s.T(t_let2) * D.FPS) + 1); bpy.context.view_layer.update(); p1 = ty.matrix_world.translation.copy()
    s.fall(ty, tuple(p1), (hc[0] + 0.02, hc[1], -2.5), t_let2 + 0.01, t_let2 + 0.26, spin=(200, 40, 90)); s.appear(ty, t_let2 + 0.28, show=False)     # polish 1: dropped straight down the middle, gone into the dark
    sign, _ = _board("city sign", ["NOT CITY", "PROPERTY"], w=0.5, h=0.26, sizes=[0.08, 0.08], col="#F2F0E6", ink="#1D2B4A", th=0.02)     # the city's answer, on a stake in the lawn
    K.box("sign stake", (-0.45, 0.75, 0.25), (0.04, 0.04, 0.5), _mat("stake wood", "#8A6A48", rough=0.8), bev=0.005)
    _put(sign, (-0.45, 0.73, 0.62), _to_lens(s, (-0.45, 0.75, 0)))
    s.act([(0.02, "look", box), (0.05, "determined"), (t_let - 0.04, "look", Vector((hc[0], hc[1], -0.3))), (t_let + 0.06, "surprised"), (t_grab - 0.02, "look", ty), (t_let2 + 0.04, "look", Vector((hc[0], hc[1], -0.3))), (t_let2 + 0.12, "face", "worried"), (0.86, "look", "lens"), (0.88, "wry")])
    s.happens("on a grey back lot beside a pile of junk, he carries a cardboard box over a round black hole in the ground and lets go; the box drops away into the dark and is gone; then he carries a small tyre over and drops it in after the box, under a sign on a stake reading NOT CITY PROPERTY", _meshes(box) + _meshes(ty), 0.05, 0.95, moves=_meshes(box) + _meshes(ty))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
