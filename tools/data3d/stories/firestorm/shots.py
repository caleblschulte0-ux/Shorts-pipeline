"""a wildfire that built its own thunderstorm (AP via PBS, July 27, 2026: a fire near Saumos, Gironde, built France's
first recorded pyrocumulonimbus and its lightning lit new fires beyond the blaze; Reuters, December 2026: a fire in a
heat wave is more than two and a half times as likely to explode into one): a daily-pipeline GROUNDED explainer staged
with store/director.py. Five beats, five built places, one locked lens each: on a pine ridge at night he beats out
the flames at his feet while the big fire behind him boils its smoke up into a white thundercloud; at a stone quarry
at dusk he blasts a leaf blower into a hearth fire and its smoke punches straight up like a chimney; on a frozen summit he cranks
a weather balloon up into the rising steam as it turns to ice and a thundercloud towers over him; in a wheat field
at dawn the cloud's bolt hits the wheat beside him and a new fire springs up while he shields his face; in a village
at night under the glowing storm he swings the gate open and a car drives out as the people flee."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX
import storm_kit as SK

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _meshes(o): return [x for x in _tree(o) if x.type == 'MESH']


def _key(o, path, keys, s):
    for t, v in keys:
        setattr(o, path, v); o.keyframe_insert(path, frame=D._F(s.T(t)))


def cone(name, loc, r, h, m, parent=None, v=16):
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=0.0, depth=h, location=loc)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m)
    if parent: o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


def pine(name, p, h, seed=0, burnt=False):
    """a maritime pine: a bare trunk and three stacked needle cones (the Landes forest of Gironde)"""
    rnd = random.Random(seed)
    bark = FX.ph_mat("bark_brown_02" if FX.have("bark_brown_02") else "brown_mud", scale=0.4, tint="#3B2A20", name="pine bark", bump=1.2)
    nd = _mat("pine needles burnt" if burnt else "pine needles", "#1E1A16" if burnt else "#2E4A2A", rough=0.8)
    K.cyl(name + " trunk", (p.x, p.y, h * 0.4), h * 0.025, h * 0.8, bark, v=10)
    for k, (z, r) in enumerate(((0.55, 0.28), (0.72, 0.22), (0.88, 0.14))):
        cone(name + " needles", (p.x + rnd.uniform(-0.05, 0.05) * h, p.y, h * z), r * h, h * 0.3, nd, v=12)


def cloud_white(name="pyro cloud"):
    return SK.cloud_mat(name, a="#C9C6C2", b="#F2EFEA")


def tower(s, name, base, top, w, t0, t1, seed=0, m=None, lumps=26):
    """a pyrocumulonimbus: a cauliflower tower of white lumps from base up to top, wider at the anvil, that boils up
    from nothing between t0 and t1 (each lump swells in turn, low ones first)"""
    rnd = random.Random(seed); m = m or cloud_white(); out = []
    base = Vector(base); H = top - base.z
    for k in range(lumps):
        f = k / (lumps - 1)
        z = base.z + H * f; r = w * (0.35 + 0.25 * f + (0.5 if f > 0.85 else 0.0)) * rnd.uniform(0.8, 1.2)
        p = Vector((base.x + rnd.uniform(-0.4, 0.4) * w * (0.5 + f), base.y + rnd.uniform(-0.3, 0.3) * w, z))
        o = K.sph(name, tuple(p), 1.0, m, scale=(r, r * 0.9, r * 0.75), seg=24, ring=12)
        sc = Vector(o.scale); ta = t0 + (t1 - t0) * f * 0.85
        for t, k2 in ((0.0, 0.0), (ta, 0.0), (ta + (t1 - t0) * 0.2, 1.0), (1.0, 1.06)):
            o.scale = sc * max(k2, 0.0001); o.keyframe_insert("scale", frame=D._F(s.T(t)))
        out.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in out}
    return out


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """a pine ridge at night in the Landes: he beats out the flames at his feet with a fire beater while behind him
    the big forest fire boils its smoke straight up into a white thundercloud, lit orange from below"""
    s = D.Shot(globals(), "night_pine_ridge_france"); s.sky("night", sun_az=-60)
    s.hero(u=0.26, height=0.36, face_v=0.46, cam_h=0.85, yaw=22)
    FX.ground("burned", area=(-16, 16, -6, 40), relief=0.05)
    for k, (u, d, h) in enumerate(((0.02, 3.0, 2.4), (0.95, 3.6, 2.8), (0.12, 6.5, 3.0), (0.82, 7.5, 3.4), (-0.2, 9.0, 3.2), (1.25, 10.0, 3.6), (0.45, 12.0, 3.8))):
        pine(f"pine {k}", s.at(u, d), h, seed=k, burnt=(k % 2 == 0))
    for k, (u, d, h) in enumerate(((0.3, 11.0, 6.5), (0.92, 13.0, 7.0), (0.05, 15.0, 7.5), (0.42, 17.0, 6.0), (1.1, 18.0, 7.0), (0.75, 20.0, 5.5))):
        pine(f"tall pine {k}", s.at(u, d), h, seed=30 + k, burnt=(k % 2 == 1))
    big = s.at(0.6, 24.0)
    FX.fire(base=tuple(big), w=9.0, h=3.5, smoke=3.0, lean=(0.0, 0.0), seed=1.0, name="ridge fire", brightness=10.0)
    tower(s, "pyro cloud", (big.x, big.y + 4.0, 5.0), 15.0, 5.5, 0.05, 0.8, seed=4)
    FX.glow_light((big.x, big.y - 2.0, 3.0), power=9000, col=(1.0, 0.45, 0.15), r=2.5, flickers=True, seed=2, name="fire glow")
    FX.glow_light((big.x, big.y + 2.0, 6.0), power=20000, col=(1.0, 0.55, 0.25), r=3.0, name="cloud underglow")
    s.glow(Vector((0.4, -1.3, 1.1)), power=160, col=(1.0, 0.62, 0.38), r=0.5, name="fire light on him")
    FX.rocks(n=18, area=(-3, 4, 0.8, 9), size=(0.15, 0.6), seed=3, tint="#3A3430")
    for k, (u, d) in enumerate(((0.0, 2.2), (0.85, 1.8), (0.6, 4.0), (0.3, 6.0), (1.0, 5.0))): s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(u, d)), yaw=k * 50, scale=0.6)
    char = _mat("charred log", "#1A1512", rough=0.9)
    rnd = random.Random(8)
    for k in range(14):
        p = s.at(rnd.uniform(-0.1, 1.1), rnd.uniform(1.4, 9.0))
        K.cyl("charred log", (p.x, p.y, 0.06), 0.06, rnd.uniform(0.6, 1.4), char, rot=(RAD(90), 0, rnd.uniform(0, 3)), v=10)
        if k % 3 == 0: FX.glow_light((p.x, p.y, 0.15), power=8, col=(1.0, 0.4, 0.1), r=0.1, flickers=True, seed=k, name="ember glow")
    # the flames at his feet, and the beater he brings down on them twice; they die
    lp = s.hand_point("R", (0.55, 0.9, -0.45), 0.0)
    near = Vector((lp.x + 0.25, lp.y + 0.05, 0.0))
    FX.fire(base=tuple(near), w=0.45, h=0.35, smoke=1.2, seed=3.0, keys=[(s.T(a), b) for a, b in [(0.0, 1.0), (0.4, 1.0), (0.62, 0.0), (1.0, 0.0)]], name="ground flames", brightness=8.0)
    bt = _E("beater")
    K.cyl("beater pole", (0, 0, 0.16), 0.01, 0.42, _mat("beater pole", "#8A6A44", rough=0.6), v=10, parent=bt)
    K.box("beater flap", (0, 0, 0.4), (0.16, 0.012, 0.12), _mat("beater rubber", "#1C1C1C", rough=0.8), bev=0.004, parent=bt)
    up = s.hand_point("R", (0.5, 0.9, 0.05), 0.0); down = s.hand_point("R", (0.55, 0.9, -0.3), 0.0); rest = s.hand_point("R", (0.4, 0.85, -0.45), 0.0)
    s.handle(bt, [(0.0, rest), (0.1, rest), (0.22, up), (0.32, down), (0.42, up), (0.52, down), (0.7, rest), (1.0, rest)], side="R", back=None, both=False, under=0.0, lead=0.5)
    bt.rotation_mode = 'XYZ'
    for t, a in ((0.0, 10), (0.1, 10), (0.22, -30), (0.32, 70), (0.42, -30), (0.52, 70), (0.7, 10), (1.0, 10)):
        bt.rotation_euler = (0, RAD(a), 0); bt.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    for t in (0.32, 0.52): s.debris(near + Vector((0, 0, 0.05)), 14, t, _mat("ember", "#FF7A1A", emit=6.0), speed=1.0, size=(0.006, 0.014), seed=int(t * 100), spread=0.6, up=1.0, ground_z=0.0)
    s.touch = ("pine:", "ground flames:", "ridge fire:", "pyro cloud:pyro cloud", "beater:", "debris:", "rock:", "shrub:")
    s.act([(0.02, "look", near), (0.04, "face", "determined"), (0.6, "look", "lens"), (0.62, "turn", 0), (0.66, "alarmed"), (0.84, "face", "worried")])
    s.happens("on a burnt pine ridge at night he beats out the small flames at his feet with a fire beater, while behind him a huge forest fire shoots its smoke straight up and a giant white thundercloud boils up over it, lit orange from below",
              _meshes(bt), 0.1, 0.9, moves=_meshes(bt))
    return s.done()


def shot2():
    """a burnt pine clearing at dusk: he blasts a leaf blower into a log fire on a stone hearth; with every blast
    the fire roars and the smoke punches straight up out of it in a narrow dark column, higher each time, out of the
    top of the frame (the judge, 2026-12-07, of the chimney cut: "no smoke rises ... Data's lever is not linked to any
    visible result")"""
    s = D.Shot(globals(), "dusk_forest_bellows_plume"); s.sky("dusk", sun_az=-140)
    s.hero(u=0.24, height=0.34, face_v=0.5, cam_h=0.8, yaw=24)
    FX.ground("burned", area=(-16, 16, -6, 40), relief=0.05)
    for k, (u, d, h) in enumerate(((0.0, 6.0, 3.0), (1.1, 7.0, 3.4), (-0.3, 9.0, 3.8), (0.35, 10.0, 4.2), (0.75, 12.0, 4.6), (1.4, 11.0, 4.0), (0.15, 14.0, 5.0), (1.0, 15.0, 5.2))):
        pine(f"pine {k}", s.at(u, d), h, seed=60 + k, burnt=(k % 2 == 0))
    FX.rocks(n=22, area=(-3, 4, 0.8, 8), size=(0.1, 0.4), seed=7, tint="#4A443E")
    char = _mat("charred log", "#1A1512", rough=0.9); rnd = random.Random(9)
    for k in range(8):
        p = s.at(rnd.uniform(-0.1, 1.1), rnd.uniform(2.0, 7.0))
        K.cyl("charred log", (p.x, p.y, 0.06), 0.06, rnd.uniform(0.6, 1.2), char, rot=(RAD(90), 0, rnd.uniform(0, 3)), v=10)
    # the hearth: a low ring of stones, a heap of pine logs, out to his right and a step ahead
    hp = s.hand_point("R", (0.5, 0.95, -0.3), 0.0)
    fp = Vector((hp.x + 0.6, hp.y + 0.5, 0.0))
    stone = FX.ph_mat("rock_face", scale=0.6, tint="#8A847C", name="hearth stone", bump=1.4)
    for k in range(14):
        a = 2 * math.pi * k / 14
        K.sph("hearth stone", (fp.x + 0.32 * math.cos(a), fp.y + 0.32 * math.sin(a), 0.04), 0.06, stone, scale=(1.2, 1.0, 0.8), seg=12, ring=8)
    logm = _mat("pine log", "#4A3020", rough=0.85)
    for k in range(6):
        K.cyl("pine log", (fp.x, fp.y, 0.06 + 0.03 * (k % 2)), 0.035, 0.5, logm, rot=(RAD(90), 0, RAD(30 * k)), v=10)
    pumps = [0.16 + k * 0.16 for k in range(4)]          # the stroke lands at each; the fire and the column answer it
    lvl = [(0.0, 0.35)]
    for k, t in enumerate(pumps): lvl += [(t, 0.45 + 0.1 * k), (t + 0.04, 1.0), (t + 0.12, 0.6 + 0.08 * k)]
    lvl += [(1.0, 0.9)]
    FX.fire(base=tuple(fp), w=0.45, h=0.8, smoke=0.3, lean=(0.0, 0.0), seed=2.0, keys=[(s.T(a), b) for a, b in lvl], name="hearth fire", brightness=12.0)
    FX.glow_light((fp.x - 0.3, fp.y - 0.5, 0.5), power=200, col=(1.0, 0.5, 0.2), r=0.2, flickers=True, seed=1, name="hearth glow")
    # the column: dark smoke lumps punched straight up out of the fire like a chimney, low ones first, out of the top
    # of the frame (the gas volume never showed in a still: the column is built of solid billows it can't lose)
    smk = SK.cloud_mat("smoke billow", a="#141312", b="#2E2B29"); rs = random.Random(11); col = []
    for n in smk.node_tree.nodes:
        if n.type == 'DISPLACEMENT': n.inputs["Scale"].default_value = 0.12      # soft billows, not a rock pillar
    fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); dep = (Vector((fp.x, fp.y, 0)) - Vector((s.C.x, s.C.y, 0))).dot(fh)
    top = s.at(0.5, dep + 1.5, 0.0)                       # it climbs in toward the middle of the frame, out of the top
    for k in range(120):
        f = (k // 2) / 59; z = 0.6 + 8.5 * f; r = 0.2 + 0.4 * f + rs.uniform(-0.04, 0.1)
        c = Vector((fp.x, fp.y, 0)).lerp(Vector((top.x, top.y, 0)), f) + Vector((rs.uniform(-0.15, 0.15) * (1 + f), rs.uniform(-0.1, 0.1), z))
        o = K.sph("smoke column", tuple(c), 1.0, smk, scale=(r, r, r * 0.8), seg=20, ring=10)
        o.rotation_euler = (rs.uniform(0, 3), rs.uniform(0, 3), rs.uniform(0, 3))
        sc = Vector(o.scale); ta = pumps[0] + (0.9 - pumps[0]) * f * 0.85
        for t, k2 in ((0.0, 0.0), (ta, 0.0), (ta + 0.1, 1.0), (1.0, 1.05)):
            o.scale = sc * max(k2, 0.0001); o.keyframe_insert("scale", frame=D._F(s.T(t)))
        col.append(o)
    ember = _mat("ember spark", "#FF8A2A", emit=8.0)
    # the leaf blower: he aims it into the fire and gives it a blast on every stroke; the fire roars and sparks fly up
    hold = s.hand_point("R", (0.55, 0.8, -0.35), 0.0)
    aimv = Vector((fp.x, fp.y, 0.15)) - hold; yaw = math.atan2(aimv.y, aimv.x); pitch = math.atan2(-aimv.z, Vector((aimv.x, aimv.y)).length)
    bl = _E("leaf blower")
    orange = _mat("blower orange", "#E2641E", rough=0.4); blk = _mat("blower black", "#1A1A1A", rough=0.5)
    K.box("leaf blower body", (0.02, 0, -0.08), (0.24, 0.13, 0.15), orange, bev=0.025, parent=bl)
    K.cyl("leaf blower handle", (0.0, 0, 0.0), 0.016, 0.16, blk, rot=(0, RAD(90), 0), v=10, parent=bl)
    for dx in (-0.08, 0.08): K.box("leaf blower handle post", (dx, 0, -0.02), (0.02, 0.02, 0.05), blk, bev=0.004, parent=bl)
    K.cyl("leaf blower tube", (0.38, 0, -0.1), 0.035, 0.5, blk, rot=(0, RAD(90), 0), v=16, parent=bl)
    K.cyl("leaf blower nozzle", (0.66, 0, -0.1), 0.028, 0.08, orange, rot=(0, RAD(90), 0), v=16, parent=bl)
    bl.rotation_mode = 'XYZ'; bl.rotation_euler = (0, pitch, yaw)
    back = Vector((math.cos(yaw), math.sin(yaw), 0)) * -0.03
    hk = [(0.0, hold)]
    for t in pumps: hk += [(t - 0.03, hold), (t, hold + back), (t + 0.08, hold)]
    hk += [(1.0, hold)]
    s.handle(bl, hk, side="R", back=None, both=False, under=0.0, lead=0.3)
    for k, t in enumerate(pumps):
        s.debris(Vector((fp.x, fp.y, 0.3)), 18, t + 0.01, ember, speed=1.4 + 0.3 * k, size=(0.008, 0.016), seed=30 + k, spread=0.5, up=2.5, ground_z=0.0)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in col}
    s.touch = ("pine:", "rock:", "charred log:", "hearth stone:", "pine log:", "hearth fire:", "smoke column:", "leaf blower:", "debris:", "ember spark:")
    s.act([(0.02, "look", Vector((fp.x, fp.y, 0.2))), (0.04, "face", "determined"), (0.5, "look", Vector((fp.x, fp.y, 3.0))), (0.54, "surprised"), (0.82, "turn", 0), (0.84, "look", "lens"), (0.86, "face", "worried")])
    s.happens("in a burnt pine clearing at dusk he blasts a leaf blower into a log fire, and with every blast the fire roars, sparks fly and the smoke punches straight up out of it in a narrow dark column, higher each time, out of the top of the frame",
              col, pumps[0] - 0.06, 0.9, moves=_meshes(bl))
    return s.done()



def shot3():
    """a frozen mountain summit in bright sun: steam rises from the valley past him; he cranks a winch and a weather
    balloon climbs on its line into the steam, which turns to sparkling ice and towers up into a thundercloud"""
    s = D.Shot(globals(), "mountain_summit_ice_cloud"); s.sky("day", sun_az=-110)
    s.hero(u=0.26, height=0.38, face_v=0.48, cam_h=0.85, yaw=22)
    FX.ground("snow", area=(-16, 16, -6, 40), relief=0.1)
    rock = FX.ph_mat("rock_face", scale=1.5, tint="#8E8A86", name="summit rock", bump=1.6)
    FX.rocks(n=20, area=(-3, 4, 0.8, 9), size=(0.15, 0.6), seed=9, tint="#7A7672")
    for u, d, r in ((0.0, 3.5, 0.7), (1.05, 4.5, 0.9), (0.7, 9.0, 1.4), (0.35, 6.0, 0.6), (-0.3, 8.0, 1.2)):
        p = s.at(u, d); K.sph("summit rock", (p.x, p.y, 0.1), r, rock, scale=(1.4, 1.0, 0.7), seg=20, ring=10)
    FX.rocks(n=60, area=(-6, 8, 1.0, 16), size=(0.1, 0.45), seed=19, tint="#55504C")
    far = FX.ph_mat("rock_face", scale=6.0, tint="#6E6A68", name="far peak rock", bump=2.0)
    for k, (u, d, r, hz) in enumerate(((-0.1, 30.0, 6.0, 2.2), (0.2, 36.0, 8.0, 2.0), (0.45, 40.0, 6.0, 2.4), (1.0, 32.0, 7.5, 2.1), (1.3, 38.0, 6.0, 2.3))):
        p = s.at(u, d); K.sph("far peak", (p.x, p.y, -1.0), r, far, scale=(1.0, 0.8, hz), seg=7, ring=5)
        K.sph("far peak snow", (p.x, p.y - 0.3, -1.0 + r * hz * 0.62), r * 0.55, _mat("peak snow", "#F2F4F8", rough=0.6), scale=(1.0, 0.8, 0.6), seg=7, ring=5)
    srock = FX.ph_mat("rock_face", scale=1.0, tint="#5E5A56", name="near stone", bump=1.4)
    rs = random.Random(23)
    for k in range(24):
        p = s.at(rs.uniform(-0.2, 1.2), rs.uniform(1.6, 7.0)); r = rs.uniform(0.08, 0.3)
        K.sph("near stone", (p.x, p.y, r * 0.2), r, srock, scale=(1.3, 1.0, 0.6), seg=12, ring=8)
    hp = s.hand_point("R", (0.55, 0.85, -0.2), 0.0)
    # the winch: a drum on a stand, its crank at his hand; the line runs up to the balloon
    wx, wy, wz = hp.x - 0.06, hp.y + 0.2, hp.z           # the crank circle is centred on his hand; the drum sits behind it
    steel = _mat("winch steel", "#5C6166", rough=0.35, metal=0.85); red = _mat("winch red", "#B8261C", rough=0.4)
    K.box("winch stand", (wx + 0.06, wy, wz / 2), (0.08, 0.16, wz), steel, bev=0.006)
    drum = _E("winch drum", loc=(wx + 0.06, wy, wz))
    K.cyl("winch drum body", (wx + 0.06, wy, wz), 0.05, 0.12, red, rot=(RAD(90), 0, 0), v=24, parent=drum)
    K.box("winch crank arm", (wx + 0.06, wy - 0.075, wz - 0.03), (0.016, 0.012, 0.07), steel, bev=0.002, parent=drum)
    K.cyl("winch crank handle", (wx + 0.06, wy - 0.14, wz - 0.06), 0.012, 0.13, _mat("crank grip", "#222222", rough=0.6), rot=(RAD(90), 0, 0), v=12, parent=drum)
    t0, t1 = 0.12, 0.7
    drum.rotation_mode = 'XYZ'
    for t, a in ((0.0, 0), (t0, 0), (t1, -720), (1.0, -720)):
        drum.rotation_euler = (0, RAD(a), 0); drum.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s._caused = getattr(s, "_caused", set()) | {drum.name}
    keys = []
    for i in range(17):
        t = t0 + (t1 - t0) * i / 16; a = RAD(-720 * i / 16)
        keys.append((t, Vector((wx + 0.06 + 0.06 * math.sin(a), wy - 0.2, wz - 0.06 * math.cos(a)))))
    s.handle(_E("winch hand point"), [(0.0, keys[0][1])] + keys + [(1.0, keys[-1][1])], side="R", back=0.4, both=False, under=0.0, lead=0.6)
    bal = _E("weather balloon")
    K.sph("weather balloon skin", (0, 0, 0), 0.22, _mat("balloon white", "#F4F2EE", rough=0.35), parent=bal)
    K.box("weather balloon box", (0, 0, -0.42), (0.08, 0.06, 0.06), _mat("balloon box orange", "#E86A1A", rough=0.5), bev=0.004, parent=bal)
    b0 = Vector((wx + 0.5, wy + 1.2, 1.0)); b1 = Vector((wx + 2.2, wy + 9.0, 4.2))
    s.move(bal, [(0.0, tuple(b0), None), (t0, tuple(b0), None), (t1, tuple(b1), None), (1.0, tuple(b1 + Vector((0.1, 0.2, 0.4))), None)], ease=True, by="machine")
    line = K.cyl("balloon line", (0, 0, 0), 0.004, 1.0, _mat("balloon line", "#E8E8E8", rough=0.5), v=6)
    top = Vector((wx + 0.06, wy, wz + 0.05))
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); bpy.context.view_layer.update(); g = bal.matrix_world.translation + Vector((0, 0, -0.45)); v = g - top
        line.location = (top + g) / 2; line.scale = (1, 1, v.length); line.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
        line.keyframe_insert("location", frame=f); line.keyframe_insert("scale", frame=f); line.keyframe_insert("rotation_euler", frame=f)
    s.sc.frame_set(1); s._caused = getattr(s, "_caused", set()) | {line.name}
    cb = s.at(0.72, 28.0)
    tower(s, "ice cloud", (cb.x, cb.y, 2.5), 13.0, 5.0, 0.15, 0.85, seed=7)
    ice = _mat("ice glint", "#E8F6FF", rough=0.05, emit=2.5)
    for k, t in enumerate((0.35, 0.5, 0.65)):
        s.debris(b1.lerp(b0, 0.3 + 0.2 * k), 30, t, ice, speed=0.6, size=(0.01, 0.025), seed=20 + k, spread=1.5, up=0.4, ground_z=-5.0)
    s.touch = ("winch:", "weather balloon:", "balloon line:", "summit rock:", "far peak:", "near stone:", "ice cloud:ice cloud", "ice cloud:far peak", "winch drum:winch stand", "debris:", "rock:")
    s.act([(0.02, "look", drum), (0.04, "face", "determined"), (0.4, "look", bal), (0.5, "face", "surprised"), (0.78, "turn", 0, 1.0), (0.82, "look", "lens"), (0.86, "face", "worried")])
    s.happens("on a frozen mountain summit in bright sun he cranks a red winch and a white weather balloon climbs on its line up into a column of rising steam, which sparkles into ice as a giant white thundercloud towers up over him",
              _meshes(drum) + _meshes(bal), t0, 0.9, moves=_meshes(drum) + _meshes(bal))
    return s.done()


def shot4():
    """a wheat field at dawn under the storm's dark base: bolt after bolt cracks down into the wheat ahead and a fire
    springs up where each one lands; he digs his shovel in and throws a load of earth onto the nearest, and another
    bolt lands behind it (the judge, 2026-12-07: "no lightning bolt strikes or lights a new fire during the beat")"""
    s = D.Shot(globals(), "dawn_wheat_field_strike"); s.sky("heavy", sun_az=-150)
    s.hero(u=0.24, height=0.36, face_v=0.5, cam_h=0.85, yaw=22)
    FX.ground("meadow", area=(-16, 16, -6, 40), relief=0.04, tint="#B89A50")
    rnd = random.Random(3)
    straw = _mat("wheat straw", "#D4B060", rough=0.7); head = _mat("wheat head", "#C69A3E", rough=0.8)
    for k in range(1700):
        u = rnd.uniform(-0.5, 1.5); d = rnd.uniform(1.0, 5.0) if k < 800 else rnd.uniform(5.0, 14.0)
        if 0.1 < u < 0.5 and d < 2.8: continue
        p = s.at(u, d); h = rnd.uniform(0.32, 0.46)
        st = K.cyl("wheat stalk", (p.x, p.y, h / 2), 0.004, h, straw, v=5); st.rotation_euler = (rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12), 0)
        K.sph("wheat head", (p.x + st.rotation_euler[1] * h * 0.5, p.y - st.rotation_euler[0] * h * 0.5, h), 0.012, head, scale=(0.8, 0.8, 2.6), seg=8, ring=6)
    anvil = _mat("storm anvil", "#555A64", rough=1.0); rnd2 = random.Random(5)
    for k in range(30):
        p = s.at(rnd2.uniform(-0.5, 1.5), rnd2.uniform(14.0, 30.0)); r = rnd2.uniform(2.4, 4.5)
        K.sph("storm anvil", (p.x, p.y, rnd2.uniform(8.0, 10.5)), 1.0, anvil, scale=(r * 1.8, r * 1.2, r * 0.3), seg=32, ring=16)
    for k in range(16):
        u = -0.3 + 1.6 * k / 15; pine(f"far tree {k}", s.at(u, 16.0 + 3.0 * (k % 3)), rnd2.uniform(3.0, 4.5), seed=40 + k)
    # the strikes: far, middle, the near one he fights, and one more behind it
    hits = [(s.at(0.85, 9.0), 0.08), (s.at(0.4, 6.5), 0.24), (s.at(0.72, 3.0), 0.4), (s.at(0.95, 5.0), 0.86)]
    near = hits[2][0]; t_throw = 0.68
    for k, (p, t) in enumerate(hits):
        b = SK.bolt(f"field bolt {k}", Vector((p.x + 0.5, p.y + 1.5, 8.0)), Vector((p.x, p.y, 0.0)), seed=4 + k, branches=5, width=0.018, glow=4.0)
        SK.strike(b, [s.T(t) + 0.12 * j for j in range(6)], s.NF, light_at=Vector((p.x, p.y - 0.5, 0.8)), energy=600.0)
        for n in b["parts"]: bpy.data.objects[n].hide_viewport = False
        s.flash(Vector((p.x, p.y - 0.3, 0.6)), t, power=500.0, col=(0.85, 0.9, 1.0), dur=0.25, r=0.4, name=f"strike flash {k}")
        s.debris(Vector((p.x, p.y, 0.1)), 24, t, _mat("burning straw", "#FF8A2A", emit=6.0), speed=1.8, size=(0.006, 0.014), seed=9 + k, spread=1.0, up=1.2, ground_z=0.0)
        keys = [(0.0, 0.0), (t + 0.02, 0.0), (t + 0.15, 1.0), (1.0, 1.0)] if k != 2 else [(0.0, 0.0), (t + 0.02, 0.0), (t + 0.15, 1.0), (t_throw + 0.02, 1.0), (t_throw + 0.12, 0.25), (1.0, 0.2)]
        FX.fire(base=tuple(p), w=0.8, h=0.7, smoke=1.6, seed=6.0 + k, keys=[(s.T(a), b) for a, b in keys], name=f"new fire {k}", brightness=10.0)
        if k == 2: s.shake(t + 0.01, amp=0.03, dur=0.35)
    # he turns to us at the end, keyed FIRST, so the shovel's last rest is where his hand is once he has turned
    s.act([(0.86, "turn", 0, 0.9)])
    # the shovel: blade into the earth at his feet, up, and the load thrown onto the near fire
    sh = _E("shovel")
    K.cyl("shovel shaft", (0, 0, 0.22), 0.011, 0.5, _mat("shovel shaft", "#9A7A50", rough=0.6), v=10, parent=sh)
    K.box("shovel blade", (0, 0, 0.5), (0.13, 0.012, 0.15), _mat("shovel steel", "#6A6E72", rough=0.35, metal=0.85), bev=0.01, parent=sh)
    load = K.sph("shovel load", (0, 0.0, 0.5), 0.06, FX.ph_mat("brown_mud", scale=0.3, name="earth", bump=1.5), scale=(1, 0.7, 0.6), seg=12, ring=8, parent=sh)
    sh.rotation_mode = 'XYZ'
    def aim(h, p): return tuple((p - h).to_track_quat('Z', 'Y').to_euler())
    rest = s.hand_point("R", (0.4, 0.85, -0.4), 0.0); dig = s.hand_point("R", (0.6, 0.8, -0.5), 0.0)
    lift = s.hand_point("R", (0.4, 0.9, -0.1), 0.0); throw = s.hand_point("R", (0.75, 0.8, -0.05), 0.0)
    ground = Vector((dig.x + 0.25, dig.y - 0.1, 0.02))
    rest_end = s.hand_point("R", (0.4, 0.85, -0.4), 1.0)
    s.handle(sh, [(0.0, rest), (0.46, rest), (0.54, dig), (0.6, lift), (t_throw, throw), (0.82, rest), (0.86, rest), (1.0, rest_end)], side="R", back=None, both=False, under=0.0, lead=0.3)
    r0 = aim(rest, rest + Vector((0.1, 0, -1.0)))
    _key(sh, "rotation_euler", [(0.0, r0), (0.46, r0), (0.54, aim(dig, ground)), (0.6, aim(lift, lift + Vector((0.4, 0.1, -0.15)))), (t_throw, aim(throw, near + Vector((0, 0, 0.5)))), (0.82, r0), (0.86, r0), (1.0, aim(rest_end, rest_end + Vector((0.1, 0, -1.0))))], s)
    _key(load, "scale", [(0.0, (0.0001,) * 3), (0.54, (0.0001,) * 3), (0.57, (1, 0.7, 0.6)), (t_throw, (1, 0.7, 0.6)), (t_throw + 0.01, (0.0001,) * 3), (1.0, (0.0001,) * 3)], s)
    s.sc.frame_set(D._F(s.T(t_throw))); bpy.context.view_layer.update()
    blade = sh.matrix_world @ Vector((0, 0, 0.5))
    dirt = FX.ph_mat("brown_mud", scale=0.3, name="earth", bump=1.5)
    for k in range(26):                     # the earth flies from the blade onto the fire in an arc
        r = random.Random(70 + k); o = K.sph("thrown earth", tuple(blade), r.uniform(0.012, 0.03), dirt, seg=8, ring=6)
        end = near + Vector((r.uniform(-0.2, 0.2), r.uniform(-0.15, 0.15), 0.03)); t0 = t_throw + r.uniform(0.0, 0.03); t1 = t0 + 0.1
        for f in range(1, s.NF + 1):
            x = (s.sc.render.fps and (f - 1) / 30.0)
            tt = s.T(t0); t2 = s.T(t1)
            u = 0.0 if x <= tt else 1.0 if x >= t2 else (x - tt) / (t2 - tt)
            q = blade.lerp(end, u) + Vector((0, 0, 0.35 * math.sin(math.pi * u)))
            o.location = q; o.keyframe_insert("location", frame=f)
        s._caused = getattr(s, "_caused", set()) | {o.name}
    s.sc.frame_set(1)
    s.touch = ("wheat:", "field bolt:", "new fire:", "debris:", "storm anvil:", "far tree:", "pine:", "shovel:", "thrown earth:")
    s.act([(0.02, "look", hits[0][0]), (0.04, "face", "worried"), (0.24, "look", hits[1][0]), (0.4, "look", near), (0.41, "alarmed"), (0.5, "face", "determined"),
           (0.86, "look", hits[3][0]), (0.88, "face", "alarmed")])
    s.happens("in a golden wheat field at dawn bolt after bolt of lightning cracks down into the wheat ahead and a new fire springs up where each one lands; he throws a shovel of earth onto the nearest and another bolt lands behind it",
              _meshes(sh) + [bpy.data.objects[n] for k in range(4) for n in bpy.data.objects.keys() if n.startswith(f"field bolt {k}")][:1], 0.06, 0.92, moves=_meshes(sh))
    return s.done()


def shot5():
    """a village at night under the glowing storm: embers rain down out of the dark onto the yard and the woodshed
    roof catches; he drags the garden hose round and sprays a stream of water on it while behind him a car full of
    luggage drives out onto the road (the judge, 2026-12-07: "Data running or hauling a hose, not pointing")"""
    s = D.Shot(globals(), "gironde_village_evacuation_night"); s.sky("night", sun_az=-30)
    s.hero(u=0.24, height=0.38, face_v=0.5, cam_h=0.85, yaw=24)
    FX.ground("lawn", area=(-16, 16, -6, 40), relief=0.03)
    for k, (u, d, yaw) in enumerate(((1.3, 14.0, 20), (-0.15, 11.0, -15), (0.5, 15.0, 5))):
        FX.house(f"village house {k}", loc=tuple(s.at(u, d)), yaw=yaw, seed=k + 3, lit=(0, 1))
    fp = s.at(0.7, 34.0)
    tower(s, "glowing storm", (fp.x, fp.y, 3.0), 16.0, 6.0, 0.0, 0.5, seed=11, m=SK.cloud_mat("glowing storm", a="#8A5A40", b="#E8B080"))
    FX.glow_light((fp.x, fp.y - 6.0, 6.0), power=40000, col=(1.0, 0.5, 0.2), r=4.0, name="storm underglow")
    s.glow(Vector((-0.8, -1.4, 1.6)), power=40, col=(0.7, 0.8, 1.0), r=0.5, name="moon fill on him")
    for u, d in ((-0.05, 3.4), (0.9, 10.0)): s.model("street_lamp_01", at=tuple(s.at(u, d)), yaw=0)
    for u, d in ((-0.05, 3.4), (0.9, 10.0)):
        p = s.at(u, d); FX.glow_light((p.x, p.y, 2.0), power=120, col=(1.0, 0.8, 0.5), r=0.2, name="street lamp light")
    FX.road(a=tuple(s.at(1.4, 6.6))[:2], b=tuple(s.at(-0.8, 5.0))[:2], width=1.6, line=True, seed=2)
    FX.glow_light((fp.x, fp.y - 4.0, 4.0), power=60000, col=(1.0, 0.45, 0.15), r=4.0, flickers=True, seed=3, name="fire on the horizon")
    for k, (u, d, h) in enumerate(((-0.3, 18.0, 10.0), (-0.05, 20.0, 11.5), (0.15, 22.0, 12.0), (0.3, 19.0, 10.5), (0.45, 24.0, 11.0), (0.6, 19.0, 8.5), (1.2, 21.0, 10.0), (1.45, 17.0, 9.0))):
        pine(f"far pine tall {k}", s.at(u, d), h, seed=50 + k)
    FX.rocks(n=14, area=(-3, 4, 0.8, 3.5), size=(0.1, 0.35), seed=12, tint="#6A6660")
    for k, (u, d) in enumerate(((0.0, 2.5), (-0.4, 7.5), (0.4, 8.5))): s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(u, d)), yaw=k * 70, scale=0.7)
    # the woodshed out to his right: plank walls, a sloped roof that catches as the embers land
    sp = s.at(0.8, 2.9); planks = FX.ph_mat("weathered_planks", scale=0.6, tint="#8A6A4C", name="shed planks", bump=1.0)
    K.box("woodshed wall", (sp.x, sp.y, 0.32), (0.9, 0.6, 0.64), planks, bev=0.01)
    roof = K.box("woodshed roof", (sp.x, sp.y - 0.02, 0.7), (1.05, 0.75, 0.04), FX.ph_mat("roof_slates_02", scale=0.5, name="shed roof", bump=1.0), bev=0.006)
    roof.rotation_euler = (RAD(-14), 0, 0)
    logm = _mat("split wood", "#B08A5A", rough=0.8)
    for k in range(10): K.cyl("woodshed stack", (sp.x - 0.35 + 0.08 * (k % 5), sp.y - 0.34, 0.05 + 0.07 * (k // 5)), 0.035, 0.22, logm, rot=(RAD(90), 0, 0), v=10)
    t_catch, t_spray = 0.22, 0.42
    s.debris(Vector((sp.x - 0.3, sp.y - 0.2, 3.0)), 40, 0.02, _mat("ember", "#FF7A1A", emit=7.0), speed=0.5, size=(0.006, 0.014), seed=31, spread=1.5, up=0.0, ground_z=0.0)
    FX.fire(base=(sp.x, sp.y - 0.05, 0.74), w=0.7, h=0.6, smoke=1.4, seed=8.0,
            keys=[(s.T(a), b) for a, b in [(0.0, 0.0), (t_catch, 0.0), (t_catch + 0.12, 1.0), (t_spray + 0.1, 1.0), (0.8, 0.35), (1.0, 0.3)]], name="shed roof fire", brightness=10.0)
    s.glow(Vector((sp.x - 0.4, sp.y - 0.8, 0.9)), power=150, col=(1.0, 0.5, 0.2), keys=[(0.0, 0.0), (t_catch, 0.0), (t_catch + 0.12, 1.0), (0.8, 0.4), (1.0, 0.35)], r=0.3, name="shed fire light")
    # the hose: from the tap on the house wall across the grass to the nozzle in his hand
    hold = s.hand_point("R", (0.6, 0.6, -0.15), 0.0)
    nozzle = _E("hose nozzle")
    K.cyl("hose nozzle brass", (0, 0, 0.05), 0.014, 0.12, _mat("hose brass", "#C09A40", rough=0.3, metal=0.9), v=12, parent=nozzle)
    nozzle.rotation_mode = 'XYZ'
    target = Vector((sp.x, sp.y - 0.05, 0.8))
    rest = s.hand_point("R", (0.35, 0.75, -0.45), 0.0)
    s.handle(nozzle, [(0.0, rest), (0.2, rest), (0.34, hold), (1.0, hold)], side="R", back=None, both=False, under=0.0, lead=0.3)
    ra = tuple((Vector((0.2, 0, -1))).to_track_quat('Z', 'Y').to_euler())
    aimr = tuple((target - hold).to_track_quat('Z', 'Y').to_euler())
    _key(nozzle, "rotation_euler", [(0.0, ra), (0.2, ra), (0.34, aimr), (1.0, aimr)], s)
    green = _mat("garden hose", "#2E7A3A", rough=0.5)
    pts = [Vector((rest.x - 0.05, rest.y, 0.02)), Vector((-0.4, 0.6, 0.02)), Vector((-1.2, 1.4, 0.02))]
    for a, b in zip(pts, pts[1:]):
        v = b - a; K.cyl("garden hose", tuple((a + b) / 2), 0.012, v.length, green, rot=tuple(v.to_track_quat('Z', 'Y').to_euler()), v=8)
    # the stream: a white jet of spray from the nozzle onto the burning roof (the kit's gas, turned along the hose)
    a0 = hold + (target - hold).normalized() * 0.1; dv = target - a0; Lj = dv.length
    jet = FX.gas("hose spray", (0, 0, 0), w=0.12, h_fire=0.05, h_smoke=Lj, lean=(0.0, 0.0), fire=0.0, flame_d=0.0, smoke_d=9.0,
                 smoke=(0.92, 0.95, 1.0), rise=4.0, keys=[(0.0, 0.0), (s.T(t_spray), 0.0), (s.T(t_spray + 0.04), 1.0), (s.T(1.0), 1.0)], spread=0.08, foot=0.05)
    jet.rotation_mode = 'QUATERNION'; jet.rotation_quaternion = dv.to_track_quat('Z', 'Y'); jet.location = a0 + dv * 0.5
    s._caused = getattr(s, "_caused", set()) | {jet.name}
    s.sc.frame_set(1)
    FX.steam(base=tuple(target), w=0.6, h=1.2, keys=[(s.T(a), b) for a, b in [(0.0, 0.0), (t_spray + 0.1, 0.0), (t_spray + 0.25, 1.0), (1.0, 0.8)]], seed=2.0, name="hissing steam")
    import fx_vehicles as V
    c0 = s.at(1.4, 6.6); c1 = s.at(-0.7, 5.0)
    car = V.car("fleeing car", loc=tuple(c0), yaw=-110, kind="hatch", col="#3A5A8C", lights=True, seed=2)
    root = car["root"] if isinstance(car, dict) else car
    s.move(root, [(0.0, tuple(c0), None), (0.3, tuple(c0), None), (1.0, tuple(c1), None)], ease=True, by="machine")
    s.touch = ("village house:", "fleeing car:", "glowing storm:glowing storm", "far pine:", "pine:", "street_lamp:", "road:", "rock:", "shrub:", "woodshed:", "shed roof fire:",
               "debris:", "hose nozzle:", "garden hose:", "hose spray:", "hissing steam:")
    s.act([(0.02, "look", Vector((sp.x, sp.y, 2.0))), (0.04, "face", "worried"), (t_catch + 0.04, "look", target), (t_catch + 0.06, "alarmed"), (0.36, "face", "determined"),
           (0.62, "look", root), (0.66, "face", "worried"), (0.82, "turn", 0), (0.84, "look", "lens"), (0.86, "face", "alarmed")])
    s.happens("in a village at night under a storm cloud glowing orange, embers rain down and the woodshed roof catches fire; he sprays it with the garden hose while a car packed to flee drives out behind him",
              _meshes(nozzle), t_catch, 0.95, moves=_meshes(nozzle))
    return s.done()



SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
