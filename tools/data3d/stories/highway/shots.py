"""how a Texas highway exploded in the heat (U.S. 69, Greenville, late July 2026, Washington Post; blowups, Pavement
Interactive): a daily-pipeline GROUNDED explainer staged with store/director.py. Five beats, five built places, one
locked lens each: at noon on a concrete highway through golden fields a joint beside him bursts up in a blast of
concrete chunks and dust; on an afternoon road past a feed store a black pickup hits the two-foot ramp, flies and
slams down on its front tires while he waves a flag; in a grey lab he switches on a heat lamp over a model road and
its slabs grow into their gaps; at sunset on a desert test strip he aims a thermometer gun at a joint packed with grit
and the two slabs shove and snap up; in the evening by a long road of packed joints he sweeps the grit out of the
nearest one with a broom under a giant roadside thermometer."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent is not None: o.parent = parent
    return o


SLAB_T = 0.12                                             # a slab's thickness


def concrete(tint="#C9C3B8", seed=0, tex="concrete_floor_worn_001"):
    return FX.ph_mat(tex, scale=0.7, tint=tint, name=f"road concrete {tint} {tex}", bump=1.4, rough=0.92)


def seam(name, loc, size):
    return K.box(name, loc, size, _mat("joint seal", "#2B2824", rough=0.9), bev=0.0)


def road_slabs(name, axis, a0, a1, c, width, z, joints, mat, skip=()):
    """a concrete road of slabs along `axis` ('x' or 'y') from a0 to a1, centred across at c, its top at z, with a
    dark joint at every value in `joints`; slabs whose index is in `skip` are left out (built by the shot itself)"""
    edges = [a0] + sorted(joints) + [a1]; out = []
    for k, (p, q) in enumerate(zip(edges, edges[1:])):
        if k in skip: continue
        L = q - p - 0.012; m = (p + q) / 2
        if axis == "x": o = K.box(f"{name} slab {k}", (m, c, z - SLAB_T / 2), (L, width, SLAB_T), mat, bev=0.006)
        else: o = K.box(f"{name} slab {k}", (c, m, z - SLAB_T / 2), (width, L, SLAB_T), mat, bev=0.006)
        out.append(o)
    for j in joints:
        if axis == "x": seam(f"{name} joint", (j, c, z - 0.004), (0.014, width, 0.01))
        else: seam(f"{name} joint", (c, j, z - 0.004), (width, 0.014, 0.01))
    for sg in (-1, 1):                                    # the painted edge lines
        pm = _mat("road paint", "#E8E2CC", rough=0.6)
        if axis == "x": K.box(f"{name} edge line", ((a0 + a1) / 2, c + sg * (width / 2 - 0.06), z + 0.001), (a1 - a0, 0.04, 0.003), pm, bev=0.0)
        else: K.box(f"{name} edge line", (c + sg * (width / 2 - 0.06), (a0 + a1) / 2, z + 0.001), (0.04, a1 - a0, 0.003), pm, bev=0.0)
    return out


def hinged_slab(name, pivot, local, size, mat):
    """a slab on a hinge: an empty at `pivot` (world) and the slab under it at `local`; key the empty's rotation"""
    hp = _E(name + " hinge", loc=pivot)
    o = K.box(name, (0, 0, 0), size, mat, bev=0.006)
    o.parent = hp; o.location = local
    return hp, o


def person(name, shirt, skin="#C99A7A", hair="#2A1C14", cap=None):
    """a person standing, arms by the sides; origin at the feet"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.6); hr = _mat(f"hair {hair}", hair, rough=0.7)
    for sx in (-1, 1):
        K.cyl(name + " leg", (sx * 0.07, 0, 0.26), 0.05, 0.5, _mat("jeans", "#3A4A66", rough=0.8), parent=root, v=12)
        K.box(name + " boot", (sx * 0.07, -0.03, 0.035), (0.085, 0.16, 0.07), _mat("work boot", "#5A4028", rough=0.7), bev=0.02, parent=root)
    K.box(name + " body", (0, 0, 0.72), (0.3, 0.17, 0.44), sh, bev=0.06, parent=root)
    K.sph(name + " head", (0, 0, 1.06), 0.11, sk, parent=root, seg=20, ring=12)
    K.sph(name + " hair", (0, 0.02, 1.11), 0.11, hr, scale=(1.02, 1.0, 0.75), parent=root, seg=20, ring=12)
    if cap:
        cm = _mat(f"cap {cap}", cap, rough=0.7)
        K.sph(name + " cap", (0, 0.01, 1.14), 0.115, cm, scale=(1.0, 1.0, 0.55), parent=root, seg=20, ring=10)
        K.box(name + " cap bill", (0, -0.12, 1.13), (0.15, 0.1, 0.012), cm, bev=0.004, parent=root)
    for sx in (-1, 1):
        K.cyl(name + " arm", (sx * 0.19, 0, 0.7), 0.04, 0.42, sh, parent=root, v=12)
        K.sph(name + " hand", (sx * 0.19, 0, 0.47), 0.045, sk, parent=root, seg=12, ring=8)
    return root


def pole(name, loc, h=2.6):
    wd = _mat("pole wood", "#5E4A36", rough=0.9)
    K.cyl(name, (loc[0], loc[1], h / 2), 0.035, h, wd, v=10)
    K.box(name + " crossarm", (loc[0], loc[1], h - 0.15), (0.7, 0.05, 0.05), wd, bev=0.004)


def fence(name, x0, x1, y, n=None):
    wd = _mat("fence post", "#6A5640", rough=0.9); wire = _mat("fence wire", "#8A8A88", rough=0.4, metal=0.6)
    n = n or int((x1 - x0) / 1.2)
    for k in range(n + 1):
        K.box(name + " post", (x0 + (x1 - x0) * k / n, y, 0.22), (0.04, 0.04, 0.44), wd, bev=0.004)
    for z in (0.18, 0.32): K.box(name + " wire", ((x0 + x1) / 2, y, z), (x1 - x0, 0.006, 0.006), wire, bev=0.0)


def oak(name, loc, h=1.6, seed=0):
    """a round-crowned field tree: a trunk and a lumpy crown of a few overlapping leaf clumps"""
    rnd = random.Random(seed); bark = _mat("oak bark", "#4E3E30", rough=0.9)
    leaves = FX.ph_mat("leafy_grass", scale=0.5, tint="#4A6A32", name="oak leaves", bump=1.5)
    K.cyl(name + " trunk", (loc[0], loc[1], loc[2] + h * 0.3), 0.04 * h, h * 0.6, bark, v=10)
    for k in range(5):
        r = h * rnd.uniform(0.22, 0.32)
        K.sph(name + " crown", (loc[0] + rnd.uniform(-0.25, 0.25) * h, loc[1] + rnd.uniform(-0.15, 0.15) * h, loc[2] + h * rnd.uniform(0.62, 0.85)), r, leaves, scale=(1, 1, 0.85), seg=14, ring=10)


def tree_line(s, seed, n=16, depth=(8.0, 13.0), u0=-0.1, u1=1.1):
    rnd = random.Random(seed)
    for k in range(n):
        u = u0 + (u1 - u0) * (k + rnd.uniform(0.1, 0.9)) / n
        p = s.at(u, rnd.uniform(*depth), 0.0); oak(f"field tree {k}", (p.x, p.y, 0.0), h=rnd.uniform(1.4, 2.4), seed=seed * 7 + k)


def silo(name, loc, h=2.6, r=0.42):
    m = FX.ph_mat("metal_plate_02", scale=0.6, tint="#F2F4F6", name="silo steel", bump=1.2, rough=0.5)
    K.cyl(name, (loc[0], loc[1], h / 2), r, h, m, v=32)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=r * 1.04, radius2=0.04, depth=r * 0.7, location=(loc[0], loc[1], h + r * 0.35))
    o = bpy.context.active_object; o.name = name + " roof"; o.data.materials.append(m)
    for k in range(6): K.cyl(name + " ring", (loc[0], loc[1], 0.3 + h * k / 6), r * 1.01, 0.02, _mat("silo ring", "#8A8E92", rough=0.4, metal=0.7), v=32)


def chunks(s, p, n, t, seed, speed=3.4, size=(0.03, 0.08), up=1.6, spread=0.6):
    s.debris(p, n, t, concrete("#BDB7AC"), speed=speed, size=size, seed=seed, spread=spread, up=up, ground_z=0.0)


def pickup_flight(s, root, keys):
    s.move(root, keys, ease=False, by="self")


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """noon, a concrete highway through golden fields shimmering in the heat. He stands on the shoulder with a bottle
    of water; the joint beside him heaves, then bursts: the two slab ends kick up into a sharp ramp in a blast of
    concrete chunks and dust that rains toward him"""
    s = D.Shot(globals(), "noon_concrete_highway_fields"); s.sky("noon", sun_az=-35)
    s.hero(u=0.24, height=0.26, face_v=0.42, cam_h=0.55, yaw=45)
    FX.ground("meadow", area=(-16, 16, -6, 30), tint="#C9B26A")
    c = s.at(0.66, 2.7, 0.0); yr = c.y + 0.75; xj = c.x; W = 1.7
    mat = concrete()
    road_slabs("highway", "x", xj - 9, xj + 9, yr, W, 0.0, [xj - 2.8, xj - 1.4, xj, xj + 1.4, xj + 2.8], mat, skip=(2, 3))
    tb = 0.36; h = 0.34; th = math.degrees(math.asin(h / 1.4))
    ha, sa = hinged_slab("ramp slab A", (xj - 1.394, yr, -SLAB_T / 2), (0.694, 0, 0), (1.388, W, SLAB_T), mat)
    hb, sb = hinged_slab("ramp slab B", (xj + 1.394, yr, -SLAB_T / 2), (-0.694, 0, 0), (1.388, W, SLAB_T), mat)
    for hp, sg in ((ha, -1), (hb, 1)):
        hp.rotation_mode = 'XYZ'
        s.move(hp, [(0.0, tuple(hp.location), (0, 0, 0)), (0.18, tuple(hp.location), (0, 0, 0)), (tb - 0.03, tuple(hp.location), (0, sg * 1.2, 0)),
                    (tb, tuple(hp.location), (0, sg * 0.8, 0)), (tb + 0.05, tuple(hp.location), (0, sg * (th + 3), 0)), (tb + 0.09, tuple(hp.location), (0, sg * th, 0)),
                    (1.0, tuple(hp.location), (0, sg * th, 0))], ease=False, by="machine")
    s._caused = getattr(s, "_caused", set()) | {sa.name, sb.name}
    jp = Vector((xj, yr, 0.05))
    s.dust(jp, tb, w=2.4, h=1.6, dur=2.2, col=(0.8, 0.76, 0.68), dens=4.0)
    chunks(s, jp, 46, tb, seed=3, speed=3.6, size=(0.03, 0.09), up=1.5, spread=0.9)
    chunks(s, jp, 20, tb + 0.02, seed=5, speed=2.4, size=(0.02, 0.05), up=1.2, spread=0.7)
    s.shake(tb, amp=0.035, dur=0.6)
    fence("far fence", xj - 9, xj + 9, yr + W / 2 + 1.0)
    for k in range(5): pole(f"power pole {k}", (xj - 7 + 3.6 * k, yr + W / 2 + 1.5), h=2.8)
    s.kit("house", loc=(xj + 2.2, yr + 6.5, 0.0), yaw=RAD(-15), wall="#E8E1D2", seed=3)
    silo("grain silo", (xj - 2.4, yr + 7.0)); silo("grain silo b", (xj - 1.4, yr + 7.4), h=2.2, r=0.36)
    tree_line(s, 2, n=18, depth=(9.0, 14.0))
    for k, (x, y) in enumerate(((xj - 4.0, yr + 3.0), (xj + 4.5, yr + 3.5), (-2.2, 4.2))): oak(f"near tree {k}", (x, y, 0.0), h=2.2, seed=40 + k)
    for k, (x, y) in enumerate(((-1.6, yr + 3.4), (xj + 3.0, yr + 3.6), (xj - 3.5, yr + 4.2))):
        s.model("shrub_0%d" % (1 + 2 * (k % 2)), at=(x, y, 0.0), yaw=40 * k, scale=0.7)
    s.touch = ("meadow ground:ramp slab", "ground:ramp slab")
    bt = _E("water bottle")
    K.cyl("bottle body", (0, 0, 0), 0.022, 0.1, _mat("bottle plastic", "#BFE4F0", rough=0.08, emit=0.05), parent=bt, v=16)
    K.cyl("bottle cap", (0, 0, 0.058), 0.012, 0.016, _mat("bottle cap", "#2E6FBF", rough=0.4), parent=bt, v=12)
    s.handle(bt, [(0.0, "show"), (1.0, "show")], side="R", back=None, both=False)
    s.act([(0.02, "look", jp), (0.05, "face", "worried"), (tb + 0.01, "face", "alarmed"), (0.6, "look", sa), (0.84, "look", "lens"), (0.88, "face", "surprised")])
    s.happens("at noon on a concrete highway through golden fields, the joint between two slabs heaves and then bursts: both slab ends kick up into a sharp ramp in a blast of concrete chunks and dust right beside him on the shoulder, holding a water bottle", [sa, sb], tb, 0.95, moves=[sa, sb])
    return s.done()


def shot2():
    """a hazy afternoon on U.S. 69 where it runs through town: the two-foot ramp stands up out of the near lane. A black
    pickup comes down the highway toward us, hits it, flies through the air and slams down on its front tires right
    in front of the lens, while he waves an orange flag from the shoulder, too late"""
    s = D.Shot(globals(), "afternoon_town_road_feed_store"); s.sky("afternoon", sun_az=-120)
    s.hero(u=0.24, height=0.26, face_v=0.46, cam_h=1.1, yaw=30)
    FX.ground("gravel", area=(-16, 16, -6, 40), tint="#B5A890")
    W = 2.6; xc = 0.45 + W / 2; mat = concrete("#D8D3C8", tex="concrete_floor_02")
    jy = 4.2; L = 1.4
    joints = [jy - 2 * L, jy - L, jy, jy + L, jy + 2 * L] + [jy + 2 * L + 1.5 * k for k in range(1, 12)]
    road_slabs("town road", "y", -3.0, 32.0, xc, W, 0.0, [j for j in joints if j > -3.0], mat, skip=(2, 3))
    K.box("centre line", (xc, 14.5, 0.002), (0.05, 35.0, 0.003), _mat("centre paint", "#E8B820", rough=0.6), bev=0.0)
    h = 0.34; th = math.degrees(math.asin(h / L))
    ha, sa = hinged_slab("ramp slab A", (xc, jy - L + 0.006, -SLAB_T / 2), (0, L / 2, 0), (W, L - 0.012, SLAB_T), mat)
    hb, sb = hinged_slab("ramp slab B", (xc, jy + L - 0.006, -SLAB_T / 2), (0, -L / 2, 0), (W, L - 0.012, SLAB_T), mat)
    ha.rotation_euler = (RAD(th), 0, 0); hb.rotation_euler = (RAD(-th), 0, 0)
    rb = random.Random(12)
    for k in range(12):                                    # broken concrete round the ramp
        K.sph("broken concrete", (xc - W / 2 + 0.2 + 0.2 * k, jy + rb.uniform(-L - 0.3, -L - 0.1), 0.01), 0.025 + 0.01 * (k % 3), concrete("#B8B2A6"), scale=(1.3, 1, 0.6), seg=8, ring=6)
    xt = xc - W / 4
    car = s.kit("car", name="pickup", kind="pickup", col="#17181B", loc=(xt, 16.0, 0.0), yaw=0.0, lights=False, dirt=0.3)
    root = car["root"]; root.rotation_mode = 'XYZ'
    ta, tl = 0.26, 0.52
    pickup_flight(s, root, [
        (0.0, (xt, 16.0, 0.0), (0, 0, 0)), (ta - 0.06, (xt, jy + 2.8, 0.0), (0, 0, 0)), (ta, (xt, jy + 0.9, 0.14), (-12, 0, 0)),
        (ta + 0.04, (xt, jy - 0.2, 0.55), (-16, 0, 0)), (ta + 0.09, (xt, jy - 1.0, 0.95), (-10, 0, 0)), (ta + 0.15, (xt, jy - 1.7, 1.05), (0, 0, 0)),
        (tl - 0.05, (xt, jy - 2.4, 0.6), (12, 0, 0)), (tl, (xt, jy - 2.9, 0.02), (14, 0, 0)), (tl + 0.03, (xt, jy - 3.1, 0.06), (-5, 0, 0)),
        (tl + 0.07, (xt, jy - 3.25, 0.0), (2, 0, 0)), (tl + 0.12, (xt, jy - 3.35, 0.0), (0, 0, 0)), (1.0, (xt, jy - 3.4, 0.0), (0, 0, 0))])
    s.touch = ("pickup:ramp slab", "pickup:town road slab", "ground:ramp slab")
    s.dust(Vector((xt, jy - 2.9, 0.05)), tl, w=2.2, h=1.2, dur=1.8, col=(0.74, 0.68, 0.58), dens=3.5)
    s.dust(Vector((xt, jy - 0.2, 0.3)), ta + 0.02, w=1.6, h=1.1, dur=1.4, col=(0.8, 0.76, 0.68), dens=3.0)
    chunks(s, Vector((xt, jy, 0.3)), 30, ta + 0.02, seed=7, speed=3.0, size=(0.03, 0.07), up=1.5, spread=0.8)
    chunks(s, Vector((xt, jy - 2.9, 0.1)), 16, tl, seed=8, speed=2.4, size=(0.02, 0.05), up=1.2, spread=0.8)
    s.shake(ta, amp=0.03, dur=0.4); s.shake(tl, amp=0.05, dur=0.6)
    s.kit("house", loc=(xc + W / 2 + 2.4, 12.0, 0.0), yaw=RAD(-80), wall="#A8382C", seed=11)
    s.kit("house", loc=(xc + W / 2 + 2.6, 17.5, 0.0), yaw=RAD(-95), wall="#D9CBB0", seed=12)
    s.kit("house", loc=(-2.6, 14.0, 0.0), yaw=RAD(80), wall="#E8E1D2", seed=13)
    for k in range(6): pole(f"power pole {k}", (xc + W / 2 + 0.9, 3.0 + 5.0 * k), h=2.8)
    tree_line(s, 5, n=14, depth=(24.0, 30.0))
    for k, (x, yy) in enumerate(((-1.8, 5.0), (-2.6, 9.0), (xc + W / 2 + 3.6, 6.0))):
        oak(f"town tree {k}", (x, yy, 0.0), h=2.0, seed=60 + k)
    fl = _E("orange flag")
    K.cyl("flag stick", (0, 0, 0.09), 0.006, 0.22, _mat("flag stick", "#3A2A1C", rough=0.7), parent=fl, v=8)
    K.box("flag cloth", (0.06, 0, 0.16), (0.11, 0.004, 0.08), _mat("flag orange", "#F06A1A", rough=0.7), bev=0.0, parent=fl)
    s.handle(fl, [(0.0, "show"), (0.06, (0.72, 0.4, -0.1)), (0.14, (0.7, 0.3, -0.2)), (0.22, (0.72, 0.4, -0.1)), (0.3, (0.7, 0.3, -0.2)), (0.4, "show"), (1.0, "show")], side="R", back=None, both=False, lead=0.6)
    s.act([(0.02, "look", root), (0.05, "face", "alarmed"), (ta, "face", "alarmed"), (tl + 0.05, "look", root), (tl + 0.08, "face", "surprised"), (0.86, "look", "lens"), (0.9, "face", "worried")])
    s.happens("on a hazy afternoon highway through a small town, a black pickup truck coming toward us hits a two-foot concrete ramp sticking up out of the road, flies through the air and slams down on its front tires, while he waves an orange warning flag from the shoulder", [root], ta, tl + 0.12, moves=[root])
    return s.done()


def shot3():
    """a grey lab: on the bench beside him a model road of four concrete slabs with dark gaps between them, under a
    heat lamp. He presses the red switch, the lamp glows orange, and the slabs grow until the gaps nearly close"""
    s = D.Shot(globals(), "grey_lab_model_road")
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#AEB4B8", window=(0.9, 2.3), h=1.3)
    s.hero(u=0.2, height=0.42, face_v=0.5, cam_h=1.0, yaw=60)
    hp = s.hand_point("R", (0.68, 0.3, -0.2), 0.0); top = hp.z - 0.075
    x0 = hp.x + 0.04; x1 = x0 + 1.2; y0 = hp.y - 0.08; y1 = y0 + 1.0
    steel = _mat("bench steel", "#8C9196", rough=0.35, metal=0.7); dark = _mat("bench leg", "#3A3D40", rough=0.5, metal=0.5)
    K.box("lab bench top", ((x0 + x1) / 2, (y0 + y1) / 2, top - 0.02), (x1 - x0, y1 - y0, 0.04), steel, bev=0.006)
    for x in (x0 + 0.05, x1 - 0.05):
        for y in (y0 + 0.05, y1 - 0.05): K.box("lab bench leg", (x, y, (top - 0.04) / 2), (0.035, 0.035, top - 0.04), dark, bev=0.004)
    sw = K.box("heat switch", (hp.x + 0.07, hp.y, top + 0.035), (0.05, 0.05, 0.07), _mat("switch red", "#C42A1E", rough=0.4), bev=0.008)
    K.box("switch base", (hp.x + 0.07, hp.y, top + 0.002), (0.08, 0.08, 0.006), dark, bev=0.003)
    tp = 0.42
    s.press(sw, [tp], side="R", depth=0.01, dur=0.06, lift=0.03, back=1.4, lead=1.4)
    mat = concrete("#E4DED4", tex="concrete_floor_02"); Ls = 0.15; gap = 0.06; xm = x0 + 0.42
    ys0 = y0 + 0.08; slabs = []                            # the model road runs AWAY from the lens, so its gaps face it
    for k in range(4):
        cy = ys0 + k * (Ls + gap) + Ls / 2
        o = K.box(f"model slab {k}", (xm, cy, top + 0.035), (0.24, Ls, 0.07), mat, bev=0.005)
        o.scale = (1, 1, 1); o.keyframe_insert("scale", frame=1)
        for t, sc in ((tp + 0.05, 1.0), (0.8, 1.33), (1.0, 1.33)):
            o.scale = (1.0, sc, 1.0); o.keyframe_insert("scale", frame=int(s.T(t) * D.FPS) + 1)
        slabs.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in slabs}
    for k in range(3):                                     # the dark gaps between the slabs
        cy = ys0 + (k + 1) * (Ls + gap) - gap / 2
        seam("model gap", (xm, cy, top + 0.002), (0.24, gap, 0.004))
    K.box("model base", (xm, ys0 + 2 * (Ls + gap) - gap / 2, top + 0.001), (0.32, 4 * Ls + 3 * gap + 0.08, 0.002), _mat("model base", "#4A4E52", rough=0.7), bev=0.0)
    ym = ys0 + 2 * (Ls + gap) - gap / 2; xs0 = xm - 2 * (Ls + gap)
    lx = xm; arm = _mat("lamp arm", "#2C2F33", rough=0.4, metal=0.6); px = xm + 0.32
    K.cyl("heat lamp post", (px, ym, top + 0.3), 0.012, 0.6, arm, v=10)
    K.box("heat lamp arm", ((px + lx) / 2, ym, top + 0.6), (px - lx, 0.025, 0.025), arm, bev=0.004)
    K.cyl("heat lamp hood", (lx, ym, top + 0.57), 0.11, 0.08, _mat("lamp hood", "#B8BCC0", rough=0.3, metal=0.8), v=24)
    bulb = K.sph("heat lamp bulb", (lx, ym, top + 0.52), 0.045, _mat("lamp bulb hot", "#FF7A2A", rough=0.2, emit=6.0), seg=16, ring=10)
    off = K.sph("heat lamp bulb off", (lx, ym, top + 0.52), 0.046, _mat("lamp bulb off", "#6A5A50", rough=0.3), seg=16, ring=10)
    s.appear(bulb, tp + 0.02); s.appear(off, tp + 0.02, show=False)
    s.glow(Vector((lx, ym, top + 0.4)), power=60.0, col=(1.0, 0.45, 0.15), r=0.3, keys=[(0.0, 0.0), (tp, 0.0), (tp + 0.06, 1.0), (1.0, 1.0)], name="lamp glow")
    for k in range(4):                                     # shelves of the lab behind, stocked with test cylinders and boxes
        sx = x0 + 0.1 + 0.6 * k; sz = 0.45 + 0.32 * (k % 2)
        K.box("lab shelf", (sx, y1 + 0.9, sz), (0.5, 0.18, 0.02), steel, bev=0.004)
        for j in range(3): K.cyl("test cylinder", (sx - 0.15 + 0.15 * j, y1 + 0.9, sz + 0.06), 0.035, 0.1, concrete("#BDB7AC"), v=16)
    s.model("cardboard_box_01", at=(x1 + 0.3, y1 + 0.9, 0.0), yaw=10, scale=0.6)
    s.model("potted_plant_01", at=(x0 - 0.6, y1 + 0.8, 0.0), yaw=0, scale=0.7)
    s.model("wall_clock", at=(x0 + 1.2, y1 + 1.15, 1.25), yaw=0, scale=0.6)
    s.model("metal_toolbox", at=(x1 - 0.2, y0 + 0.12, top), yaw=-20, scale=0.5)
    s.model("wooden_crate_01", at=(x1 + 0.5, y1 + 0.4, 0.0), yaw=15, scale=0.7)
    s.act([(0.02, "look", sw), (0.05, "face", "determined"), (tp + 0.06, "look", slabs[1]), (0.4, "face", "pleased"), (0.86, "look", "lens"), (0.9, "face", "wry")])
    s.happens("in a grey lab, a model road of four concrete slabs with dark gaps between them sits on a steel bench under a heat lamp; he presses the red switch, the lamp glows orange and the slabs grow longer until the gaps between them nearly close", slabs + [sw], tp, 0.85, moves=slabs)
    return s.done()


def shot4():
    """high noon on the same kind of Texas highway, golden fields and heat: he stands on a slab, the joint at his side
    packed with grey grit, and pours one more pail of it in. Then the next slab strains against his and snaps up into
    a tall steep ramp right beside him, in a burst of grit, chunks and dust"""
    s = D.Shot(globals(), "sunset_desert_test_slabs"); s.sky("noon", sun_az=-60)
    s.hero(u=0.24, height=0.26, face_v=0.46, cam_h=0.8, yaw=30)
    FX.ground("meadow", area=(-16, 16, -6, 40), tint="#C9B26A")
    P = (0.5, 0.8, -0.1); hp = s.hand_point("R", P, 0.3)
    W = 1.7; y0 = hp.y - 0.6; yc = y0 + W / 2; jx = hp.x + 0.03; L = 1.4; GAP = 0.05
    mat = concrete("#E6E1D6", tex="concrete_floor_02")
    road_slabs("long road", "x", jx - 9.0, jx + 9.0, yc, W, 0.0, [jx - 2 * L, jx - L, jx, jx + L, jx + 2 * L], mat, skip=(3,))
    hb, sb = hinged_slab("test slab B", (jx + L - 0.006, yc, -SLAB_T / 2), (-(L - GAP) / 2, 0, 0), (L - GAP - 0.012, W, SLAB_T), mat)
    grit = FX.ph_mat("gravel_floor_02", scale=0.4, tint="#8E8578", name="packed grit", bump=1.6)
    gs = K.box("packed grit strip", (jx, yc, -0.012), (GAP + 0.01, W, 0.024), grit, bev=0.0)
    jy = hp.y
    rnd = random.Random(4); stones = []
    for k in range(12):                                    # the heap his pail tops up, at the near end of the joint
        st = K.sph(f"grit stone {k}", (jx + rnd.uniform(-0.015, 0.015), hp.y - 0.1 + 0.018 * k, 0.006), rnd.uniform(0.012, 0.018), grit, scale=(1.2, 1, 0.7), seg=8, ring=6)
        s.appear(st, 0.3 if k < 6 else 0.4); s.appear(st, 0.6, show=False); stones.append(st)
    # the pail: its bail in his right palm, the pail tipping out over the joint
    pl = _E("grit pail"); tilt = _E("grit pail tilt", parent=pl)
    zinc = _mat("pail zinc", "#9AA0A6", rough=0.35, metal=0.8)
    K.cyl("pail body", (0, 0, -0.075), 0.055, 0.09, zinc, parent=tilt, v=24)
    K.cyl("pail grit", (0, 0, -0.036), 0.05, 0.012, grit, parent=tilt, v=20)
    K.box("pail bail", (0, 0, -0.014), (0.11, 0.005, 0.005), _mat("pail wire", "#5A5E62", rough=0.4, metal=0.7), bev=0.0, parent=tilt)
    tilt.rotation_mode = 'XYZ'
    for t, a in ((0.0, 0), (0.22, 0), (0.3, -140), (0.42, -140), (0.5, 0), (1.0, 0)):
        tilt.rotation_euler = (0, RAD(a), 0); tilt.keyframe_insert("rotation_euler", frame=int(s.T(t) * D.FPS) + 1)
    s.handle(pl, [(0.0, "low"), (0.05, "low"), (0.22, P), (0.44, P), (0.58, "low"), (1.0, "low")], side="R", back=None, both=False, lead=0.8)
    for k in range(10):                                    # the grit pouring from the pail into the joint
        fs = K.sph(f"falling grit {k}", (0, 0, -5), 0.01, grit, seg=8, ring=6)
        t0 = 0.27 + 0.014 * k
        s.fall(fs, (jx, hp.y + 0.02, hp.z - 0.06), (jx + rnd.uniform(-0.01, 0.01), hp.y - 0.09 + 0.018 * k, 0.008), t0, t0 + 0.05)
        s.appear(fs, t0); s.appear(fs, 0.6, show=False)
    tb = 0.62; th = math.degrees(math.asin(0.62 / L))
    for hpv, sg in ((hb, -1),):
        hpv.rotation_mode = 'XYZ'
        s.move(hpv, [(0.0, tuple(hpv.location), (0, 0, 0)), (0.5, tuple(hpv.location), (0, 0, 0)), (tb - 0.02, tuple(hpv.location), (0, -sg * 1.8, 0)),
                     (tb + 0.04, tuple(hpv.location), (0, -sg * (th + 3), 0)), (tb + 0.08, tuple(hpv.location), (0, -sg * th, 0)), (1.0, tuple(hpv.location), (0, -sg * th, 0))], ease=False, by="machine")
    s._caused = getattr(s, "_caused", set()) | {sb.name}
    s.appear(gs, tb, show=False)
    s.touch = ("test slab:grit stone", "test slab:packed grit", "test slab:falling grit", "ground:test slab", "test slab:long road", "falling grit:packed grit", "falling grit:grit stone", "falling grit:long road")
    jp = Vector((jx, yc, 0.04))
    s.dust(jp, tb, w=2.0, h=1.4, dur=2.0, col=(0.82, 0.76, 0.64), dens=3.5)
    s.debris(jp, 40, tb, grit, speed=3.0, size=(0.012, 0.03), seed=6, spread=0.9, up=1.6, ground_z=0.0)
    chunks(s, jp, 18, tb + 0.02, seed=9, speed=2.6, size=(0.02, 0.06), up=1.4, spread=0.8)
    s.shake(tb, amp=0.035, dur=0.5)
    fence("field fence", jx - 9.0, jx + 9.0, y0 + W + 0.9)
    for k in range(5): pole(f"power pole {k}", (jx - 7.0 + 3.6 * k, y0 + W + 1.4), h=2.8)
    silo("grain silo", (jx + 2.6, y0 + 8.0)); silo("grain silo b", (jx + 3.6, y0 + 8.5), h=2.2, r=0.36)
    s.kit("house", loc=(jx - 2.4, y0 + 7.5, 0.0), yaw=RAD(12), wall="#B8C4CC", seed=21)
    tree_line(s, 9, n=18, depth=(10.0, 15.0))
    for k, (x, y) in enumerate(((jx - 4.5, y0 + 3.2), (jx + 4.0, y0 + 3.6), (jx + 1.2, y0 + 4.8))): oak(f"field oak {k}", (x, y, 0.0), h=2.2, seed=80 + k)
    s.act([(0.02, "look", gs), (0.05, "face", "determined"), (0.5, "look", sb), (0.52, "face", "worried"), (tb, "face", "alarmed"), (0.85, "look", "lens"), (0.88, "face", "surprised")])
    s.happens("at high noon on a concrete highway through golden fields, he pours a pail of grey grit into the joint at his side that is already packed with grit; then the slab beyond the joint strains against his and snaps up into a tall steep ramp right beside him in a burst of grit, concrete chunks and dust", [sb, pl], 0.22, 0.95, moves=[pl, sb])
    return s.done()


def shot5():
    """an orange evening on a long concrete road running to the horizon, every joint packed with grit, a giant
    roadside thermometer red to its top. He sweeps the grit out of the joint at his side with a broom while a car's
    headlights come up the road"""
    s = D.Shot(globals(), "evening_long_road_thermometer"); s.sky("day", sun_az=-150)
    s.hero(u=0.24, height=0.26, face_v=0.46, cam_h=0.8, yaw=30)
    FX.ground("burned", area=(-16, 16, -6, 40), tint="#B8A684")
    W = 1.6; xc = 0.3 + W / 2 + 0.05; mat = concrete("#EEEAE2", tex="concrete_floor_02")
    hb = s.hand_point("R", (0.45, 0.6, -0.15), 0.0); bx = hb.x + 0.22
    joints = [hb.y + 1.5 * k for k in range(20)]
    road_slabs("long road", "y", -3.0, 30.0, xc, W, 0.0, joints, mat)
    grit = FX.ph_mat("gravel_floor_02", scale=0.4, tint="#7E766A", name="joint grit", bump=1.6)
    gritl = FX.ph_mat("gravel_floor_02", scale=0.4, tint="#A89A82", name="joint grit pale", bump=1.6)
    for j in joints[1:]: K.box("joint grit", (xc, j, 0.004), (W - 0.1, 0.045, 0.012), gritl, bev=0.0)
    rnd = random.Random(8); j0 = joints[0]
    for k in range(16):                                    # the grit in the joint at his side, swept out stroke by stroke
        st = K.sph(f"swept grit {k}", (bx - 0.04 + 0.03 * k, j0 + rnd.uniform(-0.012, 0.012), 0.006), rnd.uniform(0.009, 0.015), gritl, scale=(1.2, 1, 0.7), seg=8, ring=6)
        s.appear(st, 0.33 if k < 6 else 0.63 if k < 11 else 0.93, show=False)
    for t, n in ((0.33, 10), (0.63, 10)):
        s.debris(Vector((bx, j0, 0.02)), n, t, gritl, speed=1.4, size=(0.008, 0.016), seed=int(t * 100), spread=0.5, up=0.8, ground_z=0.0)
    car = s.kit("car", name="far car", kind="suv", col="#8A1E1E", loc=(xc + 0.4, 24.0, 0.0), yaw=0.0, lights=False)
    s.move(car["root"], [(0.0, (xc + 0.4, 24.0, 0.0), None), (1.0, (xc + 0.4, 12.0, 0.0), None)], ease=False, by="self")
    th = _E("roadside thermometer")
    wht = _mat("sign white", "#F2EFE6", rough=0.5); red = _mat("mercury red", "#D8261C", rough=0.3, emit=0.6)
    K.box("thermometer post", (0, 0.05, 0.6), (0.06, 0.06, 1.2), _mat("sign post", "#5A5A5C", rough=0.5, metal=0.6), bev=0.005, parent=th)
    K.box("thermometer board", (0, 0, 1.6), (0.36, 0.04, 1.2), wht, bev=0.02, parent=th)
    K.sph("thermometer bulb", (0, -0.03, 1.1), 0.09, red, parent=th, seg=20, ring=12)
    col = K.box("thermometer column", (0, -0.03, 1.12), (0.06, 0.02, 0.02), red, bev=0.004, parent=th)
    col.scale = (1, 1, 1); col.keyframe_insert("scale", frame=1); col.keyframe_insert("location", frame=1)
    for t, hgt in ((0.15, 1.0), (0.55, 52.0), (1.0, 54.0)):
        col.scale = (1, 1, hgt); col.location = (0, -0.03, 1.12 + 0.01 * (hgt - 1)); f = int(s.T(t) * D.FPS) + 1
        col.keyframe_insert("scale", frame=f); col.keyframe_insert("location", frame=f)
    for k in range(9): K.box("thermometer tick", (-0.1, -0.025, 1.25 + 0.11 * k), (0.06, 0.004, 0.01), _mat("tick ink", "#2A2A2A", rough=0.6), bev=0.0, parent=th)
    th.location = (xc + W / 2 + 1.4, 9.0, 0.0)            # built at the origin, then moved (a parent's offset doubles otherwise)
    s._caused = getattr(s, "_caused", set()) | {col.name}
    for k in range(5): pole(f"power pole {k}", (xc - W / 2 - 1.2, 3.0 + 5.0 * k), h=2.8)
    for k, (x, y) in enumerate(((-1.6, 2.0), (-2.4, 4.5), (xc + 2.6, 8.0), (xc + 3.4, 2.5))):
        s.model("shrub_0%d" % (1 + k % 3), at=(x, y, 0.0), yaw=50 * k, scale=0.7)
    # the broom: its grip in his right hand, its head on the road at his side, sweeping along the joint at his feet
    br = _E("push broom")
    K.cyl("broom handle", (0.11, 0, -0.17), 0.008, 0.4, _mat("broom handle", "#B88A4A", rough=0.6), rot=(0, RAD(-33), 0), parent=br, v=8)
    K.box("broom head", (0.22, 0, -0.335), (0.04, 0.22, 0.03), _mat("broom head", "#2E5E2E", rough=0.6), bev=0.006, parent=br)
    K.box("broom bristles", (0.22, 0, -0.36), (0.035, 0.21, 0.02), _mat("broom bristle", "#3A3026", rough=0.9), bev=0.0, parent=br)
    a = (0.2, 0.6, -0.15); b = (0.7, 0.6, -0.15)
    s.handle(br, [(0.0, a), (0.2, a), (0.35, b), (0.5, a), (0.65, b), (0.8, a), (1.0, a)], side="R", back=None, both=False, under=0.0, lead=0.7)
    s.touch = ("broom:long road", "broom:joint grit", "broom:swept grit", "broom:ground")
    s.act([(0.02, "look", br), (0.05, "face", "determined"), (0.55, "look", th), (0.6, "face", "worried"), (0.85, "look", "lens"), (0.88, "face", "worried")])
    s.happens("on a long concrete road at evening, every joint packed with grit, he sweeps the grit out of the joint at his side with a push broom while a giant roadside thermometer's red climbs to its top and a car's headlights come up the road", [br, col], 0.15, 0.95, moves=[br])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
