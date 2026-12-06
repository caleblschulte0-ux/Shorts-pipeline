"""a wildfire that built its own thunderstorm (AP via PBS, July 27, 2026: a fire near Saumos, Gironde, built France's
first recorded pyrocumulonimbus and its lightning lit new fires beyond the blaze; Reuters, December 2026: a fire in a
heat wave is more than two and a half times as likely to explode into one): a daily-pipeline GROUNDED explainer staged
with store/director.py. Five beats, five built places, one locked lens each: on a pine ridge at night he beats out
the flames at his feet while the big fire behind him boils its smoke up into a white thundercloud; at a stone quarry
at dusk he pumps a bellows into a firebox and smoke and steam shoot up the tall chimney; on a frozen summit he cranks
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
    FX.fire(base=tuple(near), w=0.45, h=0.35, smoke=1.2, seed=3.0, keys=[(0.0, 1.0), (0.4, 1.0), (0.62, 0.0), (1.0, 0.0)], name="ground flames", brightness=8.0)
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
    s.act([(0.02, "look", near), (0.04, "face", "determined"), (0.6, "look", "lens"), (0.66, "face", "alarmed"), (0.84, "face", "worried")])
    s.happens("on a burnt pine ridge at night he beats out the small flames at his feet with a fire beater, while behind him a huge forest fire shoots its smoke straight up and a giant white thundercloud boils up over it, lit orange from below",
              _meshes(bt), 0.1, 0.9, moves=_meshes(bt))
    return s.done()


def shot2():
    """a stone quarry at dusk: a firebox at the foot of a tall stone chimney; he pumps a bellows into it, the fire
    roars and the smoke and steam shoot straight up the chimney and out of its top in a rising column"""
    s = D.Shot(globals(), "dusk_quarry_chimney_bellows"); s.sky("dusk", sun_az=-140)
    s.hero(u=0.26, height=0.4, face_v=0.48, cam_h=0.85, yaw=24)
    FX.ground("gravel", area=(-16, 16, -6, 40), relief=0.04)
    cliff = FX.ph_mat("rock_face", scale=2.0, name="quarry wall", bump=1.5)
    rnd = random.Random(4)
    for k in range(7):
        p = s.at(-0.4 + 0.3 * k, rnd.uniform(9.0, 11.0)); h = rnd.uniform(3.0, 5.5)
        b = K.box("quarry wall", (p.x, p.y, h / 2), (rnd.uniform(1.6, 2.6), 1.2, h), cliff, bev=0.08); b.rotation_euler = (0, 0, rnd.uniform(-0.2, 0.2))
        K.box("quarry ledge", (p.x + rnd.uniform(-0.3, 0.3), p.y - 0.8, rnd.uniform(0.3, 0.8)), (rnd.uniform(0.8, 1.6), 0.6, 0.6), cliff, bev=0.05)
    hp = s.hand_point("R", (0.55, 0.85, -0.3), 0.0) - Vector((0.08, -0.05, -0.05))   # the bellows grip lands ON his reach point
    ch = s.at(0.74, 4.6); cx, cy = ch.x, ch.y
    stone = FX.ph_mat("red_brick_03", scale=0.5, name="chimney brick", bump=1.0)
    K.box("chimney stack", (cx, cy + 0.05, 1.1), (0.5, 0.5, 2.2), stone, bev=0.01)
    K.box("chimney firebox", (cx, cy - 0.3, 0.3), (0.8, 0.5, 0.6), stone, bev=0.01)
    K.box("chimney firebox mouth", (cx, cy - 0.555, 0.25), (0.4, 0.01, 0.3), _mat("firebox dark", "#120C08", rough=0.9), bev=0.0)
    FX.fire(base=(cx, cy - 0.62, 0.0), w=0.4, h=0.3, smoke=0.1, seed=2.0, keys=[(0.0, 0.4), (0.2, 0.4), (0.3, 1.0), (1.0, 1.0)], name="firebox fire", brightness=10.0)
    FX.glow_light((cx, cy - 0.9, 0.3), power=120, col=(1.0, 0.5, 0.2), r=0.15, flickers=True, seed=1, name="firebox glow")
    FX.smoke_column(base=(cx, cy + 0.05, 2.2), w=0.8, h=3.0, lean=(0.0, 0.0), dens=2.0, col=(0.35, 0.33, 0.31), seed=3.0, keys=[(0.0, 0.1), (0.25, 0.1), (0.5, 1.0), (1.0, 1.0)], name="chimney smoke")
    # the bellows: two boards and a leather middle; his hand pumps the top board, the nozzle in the firebox mouth
    bel = _E("bellows", loc=(hp.x + 0.12, hp.y - 0.05, hp.z - 0.06))
    wood = _mat("bellows wood", "#7A5230", rough=0.6); lea = _mat("bellows leather", "#4A2E1C", rough=0.8)
    K.box("bellows bottom board", (hp.x + 0.12, hp.y - 0.05, hp.z - 0.1), (0.22, 0.14, 0.015), wood, bev=0.003, parent=bel)
    K.cyl("bellows nozzle", (hp.x + 0.28, hp.y - 0.05, hp.z - 0.09), 0.012, 0.12, _mat("bellows brass", "#B08A3A", rough=0.3, metal=0.9), rot=(0, RAD(90), 0), v=12, parent=bel)
    top = _E("bellows top", loc=(hp.x + 0.12, hp.y - 0.05, hp.z - 0.06))
    K.box("bellows top board", (hp.x + 0.12, hp.y - 0.05, hp.z - 0.06), (0.22, 0.14, 0.015), wood, bev=0.003, parent=top)
    mid = K.box("bellows leather", (hp.x + 0.15, hp.y - 0.05, hp.z - 0.08), (0.13, 0.13, 0.03), lea, bev=0.006)
    K.box("bellows stand", (hp.x + 0.12, hp.y - 0.05, (hp.z - 0.11) / 2), (0.08, 0.08, hp.z - 0.11), _mat("stand stone", "#7C766C", rough=0.8), bev=0.004)
    pumps = []
    for k in range(4):
        t = 0.14 + k * 0.18
        pumps += [(t, 1.0), (t + 0.08, 0.0)]
    hi = Vector((hp.x + 0.08, hp.y - 0.05, hp.z - 0.05)); lo = hi + Vector((0, 0, -0.035))
    keys = [(0.0, hi)] + [(t, hi if v > 0.5 else lo) for t, v in pumps] + [(1.0, hi)]
    for t, p in keys:
        top.location = p - Vector((hp.x + 0.08 - (hp.x + 0.12), 0, 0)) - Vector((0.04, 0, 0)) + Vector((0.04, 0, 0)); top.keyframe_insert("location", frame=D._F(s.T(t)))
        mid.scale = (1, 1, 1.0 if p.z == hi.z else 0.35); mid.keyframe_insert("scale", frame=D._F(s.T(t)))
    for o in (top, mid): s._caused = getattr(s, "_caused", set()) | {o.name}
    s.handle(_E("bellows grip"), [(t, p + Vector((0, 0, 0.03))) for t, p in keys], side="R", back=0.5, both=False, under=0.0, lead=0.5)
    nz = Vector((hp.x + 0.34, hp.y - 0.05, hp.z - 0.09)); fb = Vector((cx, cy - 0.56, 0.12))
    v = fb - Vector((nz.x, nz.y, 0.03))
    K.cyl("air hose", tuple((Vector((nz.x, nz.y, 0.03)) + fb) / 2), 0.025, v.length, _mat("air hose", "#2A2420", rough=0.7), rot=tuple(v.to_track_quat('Z', 'Y').to_euler()), v=12)
    K.cyl("air hose drop", (nz.x + 0.02, nz.y, (nz.z + 0.03) / 2), 0.025, nz.z, _mat("air hose", "#2A2420", rough=0.7), v=12)
    s.model("wooden_crate_01", at=tuple(s.at(0.95, 3.2)), yaw=20, scale=0.7)
    s.model("cement_bag", at=tuple(s.at(0.05, 4.0)), yaw=40, scale=0.8)
    FX.rocks(n=22, area=(-3, 4, 0.8, 9), size=(0.15, 0.7), seed=5, tint="#9A8E80")
    for k, (u, d) in enumerate(((0.05, 6.0), (1.0, 7.0))): s.model("barrel_03", at=tuple(s.at(u, d)), yaw=k * 40, scale=0.7)
    s.touch = ("bellows:", "chimney:", "firebox:", "quarry wall:", "wooden_crate:", "air hose:", "cement_bag:", "rock:", "barrel:", "quarry ledge:")
    s.act([(0.02, "look", top), (0.04, "face", "determined"), (0.45, "look", Vector((cx, cy, 3.6))), (0.5, "face", "surprised"), (0.82, "look", "lens"), (0.86, "face", "worried")])
    s.happens("at a stone quarry at dusk he pumps a bellows into the firebox at the foot of a tall brick chimney; the fire roars and a column of smoke and white steam shoots straight up out of the chimney's top",
              _meshes(bel) + _meshes(top) + [mid], 0.14, 0.9, moves=_meshes(top) + [mid])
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
    s.touch = ("winch:", "weather balloon:", "balloon line:", "summit rock:", "far peak:", "near stone:", "ice cloud:ice cloud", "debris:", "rock:")
    s.act([(0.02, "look", drum), (0.04, "face", "determined"), (0.4, "look", bal), (0.5, "face", "surprised"), (0.82, "look", "lens"), (0.86, "face", "worried")])
    s.happens("on a frozen mountain summit in bright sun he cranks a red winch and a white weather balloon climbs on its line up into a column of rising steam, which sparkles into ice as a giant white thundercloud towers up over him",
              _meshes(drum) + _meshes(bal), t0, 0.9, moves=_meshes(drum) + _meshes(bal))
    return s.done()


def shot4():
    """a wheat field at dawn under the dark anvil of the storm: a bolt cracks down into the wheat a few steps from him,
    the field flashes white, he throws his arm up over his face, and a new fire springs up where it hit"""
    s = D.Shot(globals(), "dawn_wheat_field_strike"); s.sky("heavy", sun_az=-150)
    s.hero(u=0.26, height=0.38, face_v=0.48, cam_h=0.85, yaw=22)
    FX.ground("meadow", area=(-16, 16, -6, 40), relief=0.04, tint="#B89A50")
    rnd = random.Random(3)
    straw = _mat("wheat straw", "#D4B060", rough=0.7); head = _mat("wheat head", "#C69A3E", rough=0.8)
    for k in range(1700):
        u = rnd.uniform(-0.5, 1.5); d = rnd.uniform(1.0, 5.0) if k < 800 else rnd.uniform(5.0, 14.0)
        if 0.12 < u < 0.42 and d < 2.6: continue
        p = s.at(u, d); h = rnd.uniform(0.32, 0.46)
        st = K.cyl("wheat stalk", (p.x, p.y, h / 2), 0.004, h, straw, v=5); st.rotation_euler = (rnd.uniform(-0.12, 0.12), rnd.uniform(-0.12, 0.12), 0)
        K.sph("wheat head", (p.x + st.rotation_euler[1] * h * 0.5, p.y - st.rotation_euler[0] * h * 0.5, h), 0.012, head, scale=(0.8, 0.8, 2.6), seg=8, ring=6)
    anvil = SK.cloud_mat("storm anvil", a="#3A3D44", b="#8C9098"); rnd2 = random.Random(5)
    for k in range(30):    # the storm's base overhead hangs in heavy grey pouches (mammatus), each its own shadowed lump
        p = s.at(rnd2.uniform(-0.5, 1.5), rnd2.uniform(24.0, 36.0)); r = rnd2.uniform(2.8, 5.0)
        K.sph("storm anvil", (p.x, p.y, rnd2.uniform(9.0, 14.5)), 1.0, anvil, scale=(r * 1.5, r, r * 0.5), seg=24, ring=12)
    for k in range(16):
        u = -0.3 + 1.6 * k / 15; pine(f"far tree {k}", s.at(u, 16.0 + 3.0 * (k % 3)), rnd2.uniform(3.0, 4.5), seed=40 + k)
    hit = s.at(0.62, 3.0)
    t_hit = 0.36
    b = SK.bolt("field bolt", Vector((hit.x + 0.6, hit.y + 2.0, 9.0)), Vector((hit.x, hit.y, 0.0)), seed=4, branches=4, width=0.02, glow=4.0)
    SK.strike(b, [s.T(t_hit)], s.NF, light_at=Vector((hit.x, hit.y - 0.5, 0.8)), energy=400.0)
    for n in b["parts"]: bpy.data.objects[n].hide_viewport = False
    s.flash(Vector((hit.x, hit.y - 0.3, 0.5)), t_hit, power=600.0, col=(0.85, 0.9, 1.0), dur=0.25, r=0.4, name="strike flash")
    s.shake(t_hit + 0.01, amp=0.03, dur=0.4)
    s.debris(Vector((hit.x, hit.y, 0.1)), 40, t_hit, _mat("burning straw", "#FF8A2A", emit=6.0), speed=2.2, size=(0.006, 0.016), seed=9, spread=1.2, up=1.2, ground_z=0.0)
    FX.fire(base=tuple(hit), w=0.9, h=0.7, smoke=2.0, seed=6.0, keys=[(0.0, 0.0), (t_hit + 0.02, 0.0), (t_hit + 0.2, 1.0), (1.0, 1.0)], name="new fire", brightness=10.0)
    # he throws his forearm up over his face at the flash, then lowers it to stare
    shield = s.hand_point("R", (0.3, 0.95, 0.45), 0.0); rest = s.hand_point("R", (0.35, 0.75, -0.45), 0.0)
    s.handle(_E("shield hand"), [(0.0, rest), (t_hit - 0.02, rest), (t_hit + 0.06, shield), (0.6, shield), (0.75, rest), (1.0, rest)], side="R", back=0.5, both=False, under=0.0, lead=0.3)
    s.touch = ("wheat:", "field bolt:", "new fire:", "debris:", "storm anvil:", "far tree:", "pine:")
    s.act([(0.02, "look", hit), (0.04, "face", "worried"), (t_hit, "face", "alarmed"), (0.62, "look", hit), (0.82, "look", "lens"), (0.86, "face", "worried")])
    s.happens("in a golden wheat field at dawn under a dark storm cloud a bolt of lightning cracks down into the wheat a few steps from him; the field flashes white, he throws his arm up over his face, and a new fire springs up where it hit",
              [bpy.data.objects[n] for n in b["parts"]], t_hit - 0.05, 0.9, moves=[bpy.data.objects[n] for n in b["parts"]])
    return s.done()


def shot5():
    """a village at night under the glowing storm: he swings the yard gate open and a car full of luggage drives out
    past him onto the road, while the storm cloud over the trees glows orange from the fire under it"""
    s = D.Shot(globals(), "gironde_village_evacuation_night"); s.sky("night", sun_az=-30)
    s.hero(u=0.26, height=0.38, face_v=0.48, cam_h=0.85, yaw=22)
    FX.ground("lawn", area=(-16, 16, -6, 40), relief=0.03)
    for k, (u, d, yaw) in enumerate(((1.05, 8.0, 20), (-0.15, 11.0, -15), (0.5, 14.0, 5))):
        FX.house(f"village house {k}", loc=tuple(s.at(u, d)), yaw=yaw, seed=k + 3, lit=(0, 1))
    fp = s.at(0.7, 34.0)
    tower(s, "glowing storm", (fp.x, fp.y, 3.0), 16.0, 6.0, 0.0, 0.5, seed=11, m=SK.cloud_mat("glowing storm", a="#8A5A40", b="#E8B080"))
    FX.glow_light((fp.x, fp.y - 6.0, 6.0), power=40000, col=(1.0, 0.5, 0.2), r=4.0, name="storm underglow")
    s.glow(Vector((-0.8, -1.4, 1.6)), power=40, col=(0.7, 0.8, 1.0), r=0.5, name="moon fill on him")
    for u, d in ((0.15, 4.5), (0.9, 10.0)): s.model("street_lamp_01", at=tuple(s.at(u, d)), yaw=0)
    for u, d in ((0.15, 4.5), (0.9, 10.0)):
        p = s.at(u, d); FX.glow_light((p.x, p.y, 2.0), power=120, col=(1.0, 0.8, 0.5), r=0.2, name="street lamp light")
    FX.road(a=tuple(s.at(1.3, 6.5))[:2], b=tuple(s.at(-0.8, 3.0))[:2], width=1.6, line=True, seed=2)
    FX.glow_light((fp.x, fp.y - 4.0, 4.0), power=60000, col=(1.0, 0.45, 0.15), r=4.0, flickers=True, seed=3, name="fire on the horizon")
    for k, u in enumerate((0.4, 0.9, 1.3)):
        pine(f"far pine {k}", s.at(u, 14.0 + 3 * k), 3.2, seed=10 + k)
    for k, (u, d, h) in enumerate(((-0.3, 18.0, 10.0), (-0.05, 20.0, 11.5), (0.15, 22.0, 12.0), (0.3, 19.0, 10.5), (0.45, 24.0, 11.0), (0.6, 19.0, 8.5), (1.2, 21.0, 10.0), (1.45, 17.0, 9.0))):
        pine(f"far pine tall {k}", s.at(u, d), h, seed=50 + k)
    hp = s.hand_point("R", (0.6, 0.85, -0.15), 0.0)
    FX.rocks(n=14, area=(-3, 4, 0.8, 8), size=(0.1, 0.35), seed=12, tint="#6A6660")
    for k, (u, d) in enumerate(((0.0, 2.5), (0.95, 3.0), (0.4, 6.5), (-0.2, 5.0))): s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(u, d)), yaw=k * 70, scale=0.7)
    s.model("planter_box_01", at=tuple(s.at(0.85, 1.9)), yaw=20, scale=0.8)
    for k, (u, d) in enumerate(((1.0, 1.6), (0.75, 2.6), (1.1, 3.6), (0.55, 4.2))): s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(u, d)), yaw=k * 40 + 15, scale=0.5)
    # the gate: a wooden gate hinged at its far post; his hand on its near end swings it open toward us
    hx, hy = hp.x + 0.5, hp.y + 0.05
    wood = _mat("gate wood", "#E8E2D4", rough=0.6)
    K.box("gate post", (hx + 0.04, hy, 0.3), (0.06, 0.06, 0.6), wood, bev=0.004)
    for k in range(1, 12):
        K.box("yard fence slat", (hx + 0.04 + 0.13 * k, hy, 0.27), (0.05, 0.025, 0.42), wood, bev=0.003)
    for z in (0.12, 0.42): K.box("yard fence rail", (hx + 0.04 + 0.13 * 6, hy + 0.02, z), (1.5, 0.03, 0.04), wood, bev=0.003)
    gate = _E("yard gate", loc=(hx, hy, 0.0))
    for z in (0.12, 0.42): K.box("gate rail", (hx - 0.25, hy, z), (0.5, 0.03, 0.04), wood, bev=0.003, parent=gate)
    for k in range(4): K.box("gate slat", (hx - 0.06 - 0.13 * k, hy, 0.27), (0.05, 0.025, 0.42), wood, bev=0.003, parent=gate)
    gate.rotation_mode = 'XYZ'
    t0, t1, tp = 0.1, 0.42, 0.22      # he shoves it the first 22 degrees, lets go, and it swings on open
    for t, a in ((0.0, 0), (t0, 0), (tp, -22), (t1, -60), (1.0, -60)):
        gate.rotation_euler = (0, 0, RAD(a)); gate.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s._caused = getattr(s, "_caused", set()) | {gate.name}
    grip = []
    for i in range(5):
        t = t0 + (tp - t0) * i / 4; a = RAD(22 * i / 4)
        grip.append((t, Vector((hx - 0.46 * math.cos(a) - 0.09 * math.sin(a), hy + 0.46 * math.sin(a) - 0.09 * math.cos(a), 0.42))))   # the hand on the gate's front face, not in it
    s.handle(_E("gate hand point"), [(0.0, grip[0][1])] + grip + [(tp + 0.06, grip[-1][1]), (tp + 0.24, s.hand_point("R", (0.35, 0.75, -0.45), 0.0)), (1.0, s.hand_point("R", (0.35, 0.75, -0.45), 0.0))], side="R", back=0.4, both=False, under=0.0, lead=0.5)
    import fx_vehicles as V
    c0 = s.at(0.95, 6.5); c1 = s.at(-0.6, 3.5)
    car = V.car("fleeing car", loc=tuple(c0), yaw=-110, kind="hatch", col="#3A5A8C", lights=True, seed=2)
    root = car["root"] if isinstance(car, dict) else car
    s.move(root, [(0.0, tuple(c0), None), (0.4, tuple(c0), None), (1.0, tuple(c1), None)], ease=True, by="machine")
    s.touch = ("yard gate:", "gate:", "yard fence:", "village house:", "fleeing car:", "glowing storm:glowing storm", "far pine:", "pine:", "street_lamp:", "road:", "rock:", "shrub:", "planter:")
    s.act([(0.02, "look", gate), (0.04, "face", "determined"), (0.42, "look", root), (0.5, "face", "worried"), (0.82, "look", "lens"), (0.86, "face", "alarmed")])
    s.happens("in a village at night, under a giant storm cloud glowing orange from the fire beneath it, he swings the yard gate open and a car packed to flee drives out past him onto the road",
              _meshes(gate) + _meshes(root), t0, 0.95, moves=_meshes(gate) + _meshes(root))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
