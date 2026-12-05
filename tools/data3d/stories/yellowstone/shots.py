"""how a hot spring in Yellowstone exploded (Biscuit Basin, 23 July 2024, and again 13 June 2026, USGS): a daily-pipeline
GROUNDED explainer staged with store/director.py. Five beats, five built places, one locked lens each: on a sunny
boardwalk he photographs a steaming blue pool while tourists stroll past, and it starts to heave; the pool blows up in a
column of steam and mud that rains past him onto the boardwalk as the tourists run; the ground is cut open below the
pool and he presses the white mineral lid down over the crack where the near-boiling water sits; in the same cutaway he
turns the vent valve, the pressure drops, a steam bubble swells from a cup to a bathtub and the lid blows apart; at dawn
two years on, by the wrecked boardwalk, a fresh crack steams and spits stones while he probes it."""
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


def _tree(o): return [o] + list(o.children_recursive)
def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def alpha(m, a):
    try:
        bs = m.node_tree.nodes.get("Principled BSDF"); bs.inputs["Alpha"].default_value = a; m.blend_method = 'BLEND'
    except Exception:
        pass
    return m


# ---------------------------------------------------------------------------------------------------------- the props
def person(name, shirt, skin="#C99A7A", hair="#2A1C14", hat=None):
    """a tourist, standing, arms by the sides; the origin is at the feet"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.6); hr = _mat(f"hair {hair}", hair, rough=0.7); tr = _mat("hiking shorts", "#7A6A50", rough=0.8)
    for sx in (-1, 1):
        K.cyl(name + " leg", (sx * 0.07, 0, 0.24), 0.05, 0.48, _mat(f"skin {skin}", skin, rough=0.6), parent=root, v=12)
        K.box(name + " boot", (sx * 0.07, -0.03, 0.035), (0.085, 0.16, 0.07), _mat("hiking boot", "#4A3A2A", rough=0.7), bev=0.02, parent=root)
    K.box(name + " shorts", (0, 0, 0.44), (0.3, 0.17, 0.16), tr, bev=0.04, parent=root)
    K.box(name + " body", (0, 0, 0.72), (0.3, 0.17, 0.42), sh, bev=0.06, parent=root)
    K.sph(name + " head", (0, 0, 1.06), 0.11, sk, parent=root, seg=20, ring=12)
    K.sph(name + " hair", (0, 0.02, 1.11), 0.11, hr, scale=(1.02, 1.0, 0.75), parent=root, seg=20, ring=12)
    if hat:
        hm = _mat(f"hat {hat}", hat, rough=0.8)
        K.cyl(name + " hat brim", (0, 0, 1.15), 0.17, 0.012, hm, parent=root, v=24)
        K.cyl(name + " hat crown", (0, 0, 1.2), 0.1, 0.09, hm, parent=root, v=20)
    K.box(name + " backpack", (0, 0.13, 0.75), (0.24, 0.1, 0.3), _mat("backpack", "#2E5E8C", rough=0.7), bev=0.03, parent=root)
    for sx in (-1, 1):
        K.cyl(name + " arm", (sx * 0.19, 0, 0.7), 0.04, 0.42, sh, parent=root, v=12)
        K.sph(name + " hand", (sx * 0.19, 0, 0.47), 0.045, sk, parent=root, seg=12, ring=8)
    return root


def boardwalk(name, x0, x1, y0, y1, z=0.0, rail_y=None, seed=0):
    """a grey weathered plank boardwalk on posts, its top at z; a rail along rail_y (or none)"""
    wd = FX.ph_mat("wood_floor_deck", scale=0.9, tint="#8E8A84", name="boardwalk planks", bump=1.6, rough=0.85); post = _mat("boardwalk post", "#5E5244", rough=0.9)
    K.box(name, ((x0 + x1) / 2, (y0 + y1) / 2, z - 0.03), (x1 - x0, y1 - y0, 0.06), wd, bev=0.004)
    along_x = (x1 - x0) >= (y1 - y0)
    n = int(((x1 - x0) if along_x else (y1 - y0)) / 0.16)
    for k in range(n):                                    # the plank seams
        if along_x: K.box(name + " seam", (x0 + 0.16 * (k + 0.5), (y0 + y1) / 2, z + 0.0005), (0.008, y1 - y0, 0.002), _mat("plank seam", "#3E362C", rough=0.9), bev=0.0)
        else: K.box(name + " seam", ((x0 + x1) / 2, y0 + 0.16 * (k + 0.5), z + 0.0005), (x1 - x0, 0.008, 0.002), _mat("plank seam", "#3E362C", rough=0.9), bev=0.0)
    for k in range(max(2, int(((x1 - x0) if along_x else (y1 - y0)) / 0.9) + 1)):
        for e in (0, 1):
            if along_x: p = (x0 + 0.1 + 0.9 * k, y0 + 0.06 if e == 0 else y1 - 0.06)
            else: p = (x0 + 0.06 if e == 0 else x1 - 0.06, y0 + 0.1 + 0.9 * k)
            if (along_x and p[0] > x1) or (not along_x and p[1] > y1): continue
            K.box(name + " post", (p[0], p[1], z - 0.2), (0.06, 0.06, 0.34), post, bev=0.005)
    if rail_y is not None:
        rm = _mat("rail wood", "#6A5A48", rough=0.85)
        K.box(name + " rail", ((x0 + x1) / 2, rail_y, z + 0.36), (x1 - x0, 0.03, 0.03), rm, bev=0.004)
        for k in range(int((x1 - x0) / 0.6) + 1): K.box(name + " rail post", (x0 + 0.05 + 0.6 * k, rail_y, z + 0.18), (0.035, 0.035, 0.36), rm, bev=0.004)


def hot_pool(name, c, r, z, seed=0, fresh=False):
    """a Yellowstone hot spring: a deep blue throat, turquoise shallows, a ledge of orange microbial mat and a wide
    apron of pale grey-white sinter (scanned plaster, tinted) around it. Returns the water disc."""
    rnd = random.Random(seed)
    sinter = FX.ph_mat("white_rough_plaster", scale=1.2, tint="#CFC6B2", name="sinter apron", bump=1.6)
    mat_o = FX.ph_mat("white_rough_plaster", scale=0.9, tint="#B8692E", name="orange mat", bump=1.2)
    mat_y = FX.ph_mat("white_rough_plaster", scale=0.9, tint="#C9A04A", name="yellow mat", bump=1.2)
    o = K.cyl(f"{name} apron", (c.x, c.y, z - 0.01), r * 1.9, 0.02, sinter, v=56); o.scale = (1.15, 0.9, 1.0); o.rotation_euler = (0, 0, rnd.uniform(0, 3))
    for k, (m, sc) in enumerate(() if fresh else ((mat_y, 1.45), (mat_o, 1.22))):
        o = K.cyl(f"{name} crust", (c.x + 0.05 * rnd.uniform(-1, 1), c.y + 0.05 * rnd.uniform(-1, 1), z + 0.004 * (k + 1)), r * sc, 0.02, m, v=48)
        o.scale = (1.0 + 0.12 * rnd.uniform(-1, 1), 1.0 + 0.1 * rnd.uniform(-1, 1), 1.0)
    K.cyl(f"{name} lip", (c.x, c.y, z + 0.016), r * 1.04, 0.014, FX.ph_mat("white_rough_plaster", scale=0.8, tint="#E4DCCB", name="sinter lip"), v=48)
    wm = _mat("grey boiling water", "#7C8E8C", rough=0.04, emit=0.05) if fresh else _mat("hot spring turquoise", "#2FB4C8", rough=0.03, emit=0.18)
    dm = _mat("grey pool deep", "#3E4A4A", rough=0.04) if fresh else _mat("hot spring deep", "#0A3F7A", rough=0.03, emit=0.1)
    w = K.cyl(f"{name} water", (c.x, c.y, z + 0.02), r, 0.01, wm, v=48)
    K.cyl(f"{name} throat", (c.x, c.y, z + 0.0255), r * 0.58, 0.002, dm, v=40)
    return w


def mug(name, loc):
    """a white mug: the cup of water"""
    root = _E(name); wm = _mat("mug white", "#F4F2EC", rough=0.3)
    K.cyl(name + " body", (0, 0, 0.045), 0.035, 0.09, wm, parent=root, v=24)
    K.cyl(name + " water", (0, 0, 0.085), 0.03, 0.004, _mat("mug water", "#3FA9D6", rough=0.05), parent=root, v=24)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.025, minor_radius=0.007, location=(0.04, 0, 0.05), rotation=(RAD(90), 0, 0))
    h = bpy.context.active_object; h.name = name + " handle"; h.data.materials.append(wm); h.parent = root
    root.location = loc
    return root


def pine(name, loc, h=3.2, seed=0):
    """a lodgepole pine: a tall bare trunk and a narrow dark crown of stacked, ragged cones (Yellowstone's tree)"""
    rnd = random.Random(seed); tr = _mat("pine bark", "#5A4636", rough=0.9)
    needles = FX.ph_mat("leafy_grass", scale=0.5, tint="#2E4A2E", name="pine needles", bump=1.5)
    K.cyl(name + " trunk", (loc[0], loc[1], loc[2] + h * 0.5), 0.05 * h / 3, h, tr, v=10)
    for k in range(5):
        z = loc[2] + h * (0.45 + 0.12 * k); rr = 0.42 * h / 3 * (1.0 - 0.17 * k) * rnd.uniform(0.85, 1.15)
        bpy.ops.mesh.primitive_cone_add(vertices=9, radius1=rr, radius2=0.02, depth=h * 0.26, location=(loc[0] + rnd.uniform(-0.04, 0.04), loc[1], z))
        o = bpy.context.active_object; o.name = name + " crown"; o.data.materials.append(needles); o.rotation_euler = (0, 0, rnd.uniform(0, 3))


def dressing_far(s, seed=0, n_trees=14, u0=-0.1, u1=1.1, depth=(7.0, 12.0), z=-0.16):
    """the basin's far edge: a stand of lodgepole pines, so the sky is not bare"""
    rnd = random.Random(seed)
    for k in range(n_trees):
        u = u0 + (u1 - u0) * (k + rnd.uniform(0.1, 0.9)) / n_trees
        p = s.at(u, rnd.uniform(*depth), z); pine(f"pine {k}", (p.x, p.y, z), h=rnd.uniform(2.6, 4.0), seed=seed * 31 + k)


def bench(name, loc, yaw=0.0):
    root = _E(name); wd = _mat("bench wood", "#7A5A3A", rough=0.8)
    K.box(name + " seat", (0, 0, 0.2), (0.6, 0.16, 0.025), wd, bev=0.005, parent=root)
    K.box(name + " back", (0, 0.07, 0.32), (0.6, 0.02, 0.12), wd, bev=0.005, parent=root)
    for sx in (-0.26, 0.26): K.box(name + " leg", (sx, 0, 0.1), (0.03, 0.14, 0.2), _mat("bench iron", "#2A2A2A", rough=0.5, metal=0.6), bev=0.004, parent=root)
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw))
    return root


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """a sunny morning on the Biscuit Basin boardwalk: a deep blue hot spring steams beside it, two tourists stroll on
    the far branch, and he holds up his phone to photograph it. Then the water starts to heave and bubble."""
    s = D.Shot(globals(), "morning_boardwalk_blue_pool"); s.sky("day", sun_az=-60)
    s.hero(u=0.3, height=0.3, face_v=0.5, cam_h=0.75, yaw=40)
    gz = -0.16
    FX.ground("trail", area=(-14, 14, -6, 30), zfn=lambda x, y: gz + 0.03 * FX.fbm(x * 0.5, y * 0.5, 3), tint="#C9BBA4")
    boardwalk("boardwalk", -3.0, 3.2, -0.45, 0.45, rail_y=None)
    c = s.at(0.7, 2.7, gz); r = 0.85
    boardwalk("far boardwalk", c.x - 3.0, c.x + 3.0, c.y + r * 1.9 + 0.3, c.y + r * 1.9 + 1.1, rail_y=c.y + r * 1.9 + 0.35)
    w = hot_pool("black diamond pool", c, r, gz + 0.01, seed=1)
    FX.steam(base=(c.x, c.y, gz), w=1.4, h=3.0, dens=1.6, lean=(0.25, 0.1), name="pool steam")
    bub = []
    for k in range(7):                                    # the water starts to heave: domes rise and swell in the throat
        a = 2 * math.pi * k / 7; q = c + Vector((0.35 * math.cos(a) * (k % 3 + 1) / 3, 0.35 * math.sin(a) * (k % 3 + 1) / 3, 0))
        b = K.sph(f"boil dome {k}", (q.x, q.y, gz + 0.02), 0.06 + 0.02 * (k % 3), alpha(_mat("boil dome", "#8FE0EA", rough=0.02, emit=0.05), 0.55), scale=(1, 1, 0.45), seg=16, ring=8)
        s.move(b, [(0.0, (q.x, q.y, gz - 0.06), None), (0.55 + 0.03 * k, (q.x, q.y, gz - 0.06), None), (0.7 + 0.03 * k, (q.x, q.y, gz + 0.03), None), (1.0, (q.x, q.y, gz + 0.05), None)], ease=True, by="water")
        bub.append(b)
    s.glow(c + Vector((0, -0.4, 0.4)), power=60.0, col=(0.6, 0.95, 1.0), r=0.6, keys=[(0.0, 0.3), (0.6, 0.3), (0.9, 1.0), (1.0, 1.0)], name="pool glow")
    fy = c.y + r * 1.9 + 0.7
    t1 = person("tourist in red", "#C8402E", hat="#D8C9A0"); t1.location = (c.x + 0.1, fy, 0.0); t1.rotation_euler = (0, 0, RAD(160))
    t2 = person("tourist in green", "#3F7A4E", skin="#8A5A3C"); t2.location = (c.x + 0.9, fy + 0.1, 0.0); t2.rotation_euler = (0, 0, RAD(200))
    FX.rocks(n=8, area=(c.x + 1.8, c.x + 5.0, c.y - 1.0, c.y + 4.0), seed=2, size=(0.2, 0.5))
    for k, (x, y) in enumerate(((-1.6, 1.6), (-2.4, 3.0), (c.x + 2.2, c.y - 1.2), (-0.6, 4.0))):
        s.model("shrub_0%d" % (1 + k % 3), at=(x, y, gz), yaw=40 * k, scale=0.8)
    dressing_far(s, seed=4)
    bench("bench", (c.x - 1.6, c.y + r * 1.9 + 0.9, 0.0), yaw=180)
    for k in range(9):                                    # dead white snags in the runoff, the look of a thermal basin
        K.cyl("snag", (-2.2 + 0.7 * k, 6.0 + 0.4 * (k % 3), gz + 0.5), 0.025, 1.0 + 0.3 * (k % 2), _mat("bleached snag", "#D9D4C8", rough=0.8), rot=(RAD(4 * (k % 3 - 1)), RAD(5 * (k % 2)), 0), v=8)
    ph = _E("phone"); K.box("phone body", (0, 0, 0), (0.045, 0.008, 0.085), _mat("phone black", "#16181C", rough=0.3, metal=0.3), bev=0.006, parent=ph)
    K.box("phone screen", (0, -0.0045, 0.002), (0.039, 0.001, 0.072), _mat("phone screen", "#9FD8E8", rough=0.2, emit=1.2), bev=0.0, parent=ph)
    s.handle(ph, [(0.0, "low"), (0.15, "low"), (0.35, "show"), (1.0, "show")], side="R", back=None, both=False)
    s.act([(0.02, "look", w), (0.05, "face", "happy"), (0.55, "face", "pleased"), (0.72, "look", bub[0]), (0.75, "face", "surprised"), (0.88, "look", "lens"), (0.9, "face", "worried")])
    s.happens("on a grey plank boardwalk in a steaming thermal basin, a deep blue hot spring ringed with orange and white crust; he holds up his phone to photograph it while tourists in sun hats stand on the boardwalk beyond; then the blue water starts to heave and bubble", [w] + bub, 0.55, 0.95, moves=bub)
    return s.done()


def shot2():
    """the pool blows up: a column of steam and grey mud blasts up out of it, chunks of rock and mud arc out and rain
    onto the boardwalk beyond him, planks are knocked loose, and the two tourists run back along the boardwalk"""
    s = D.Shot(globals(), "debris_boardwalk_run"); s.sky("afternoon", sun_az=-110)
    s.hero(u=0.24, height=0.26, face_v=0.42, cam_h=0.6, yaw=55)
    gz = -0.16
    FX.ground("mud", area=(-14, 14, -6, 30), zfn=lambda x, y: gz + 0.03 * FX.fbm(x * 0.5, y * 0.5, 7), tint="#A89C88")
    boardwalk("boardwalk", -3.0, 3.4, -0.45, 0.45)
    c = s.at(0.66, 3.4, gz); r = 0.85
    w = hot_pool("black diamond pool", c, r, gz + 0.01, seed=2)
    fy = c.y + r * 1.9 + 0.7
    boardwalk("far boardwalk", c.x - 3.5, c.x + 3.0, fy - 0.4, fy + 0.4, rail_y=fy - 0.35)
    tb = 0.18
    FX.steam(base=(c.x, c.y, gz), w=1.8, h=7.0, dens=5.0, keys=[(0.0, 0.25), (s.T(tb) - 0.05, 0.25), (s.T(tb) + 0.3, 1.0), (s.T(1.0), 0.8)], lean=(0.1, 0.0), name="blast steam")
    s.dust(c + Vector((0, 0, 0.1)), tb, w=2.2, h=3.2, dur=2.5, col=(0.45, 0.42, 0.38), dens=4.0)
    FX.steam(base=(c.x, c.y, gz), w=1.1, h=4.5, dens=7.0, col=(0.36, 0.32, 0.28), keys=[(0.0, 0.0), (s.T(tb) - 0.05, 0.0), (s.T(tb) + 0.25, 1.0), (s.T(tb) + 1.6, 0.6), (s.T(1.0), 0.3)], name="mud jet steam")
    mud = FX.ph_mat("brown_mud", scale=0.6, tint="#6E665C", name="flung mud")
    rock = _mat("sinter chunk", "#D8CDB8", rough=0.85)
    s.debris(c + Vector((0, 0, 0.15)), 60, tb, mud, speed=4.6, size=(0.05, 0.13), seed=3, spread=0.6, up=1.7, ground_z=gz)
    s.debris(c + Vector((0, 0, 0.15)), 18, tb + 0.05, rock, speed=4.0, size=(0.04, 0.1), seed=5, spread=0.55, up=1.6, ground_z=gz)
    s.flash(c + Vector((0, -0.4, 0.6)), tb, power=250.0, col=(0.85, 0.9, 1.0), dur=0.5, r=0.8, name="blast light")
    s.shake(tb, amp=0.03, dur=0.6)
    planks = []
    for k in range(3):                                     # boardwalk planks near the pool are knocked up and fall back askew
        p0 = Vector((c.x + 0.95 + 0.55 * k, fy - 0.1 + 0.1 * k, 0.012))
        pl = K.box(f"loose plank {k}", (0, 0, 0), (0.5, 0.13, 0.025), FX.ph_mat("weathered_planks", scale=0.6, tint="#B5A48C", name="loose plank wood"), bev=0.004)
        pl.location = p0; pl.rotation_mode = 'XYZ'
        s.move(pl, [(0.0, tuple(p0), (0, 0, 0)), (tb + 0.04, tuple(p0), (0, 0, 0)), (tb + 0.14, tuple(p0 + Vector((0.1, 0.05, 0.35))), (20 + 9 * k, -15, 30 * k)), (tb + 0.26, tuple(p0 + Vector((0.18, 0.1, 0.03))), (0, 0, 25 + 15 * k)), (1.0, tuple(p0 + Vector((0.18, 0.1, 0.03))), (0, 0, 25 + 15 * k))], ease=True, by="machine")
        planks.append(pl)
    s._caused = getattr(s, "_caused", set()) | {p.name for p in planks}
    runners = []
    for k, (col, x0) in enumerate((("#C8402E", 2.9), ("#3F7A4E", 2.4))):
        t = person(f"tourist {k}", col, hat="#D8C9A0" if k == 0 else None, skin="#8A5A3C" if k else "#C99A7A"); t.rotation_mode = 'XYZ'
        a = (c.x - 0.4 + 0.8 * k, fy + 0.05 * k, 0.0); b = (c.x - 3.0 + 0.5 * k, fy + 0.1 * k, 0.0)
        s.move(t, [(0.0, a, (0, 0, 170)), (tb + 0.05, a, (0, 0, 170)), (tb + 0.15, a, (0, 0, 270)), (0.85, b, (0, 0, 270)), (1.0, b, (0, 0, 270))], ease=True, by="self")
        runners.append(t)
    FX.rocks(n=8, area=(c.x + 1.8, c.x + 5.0, c.y - 1.0, c.y + 4.0), seed=6, size=(0.2, 0.5))
    for k, (x, y) in enumerate(((-1.4, 1.8), (-2.6, 3.2), (c.x + 2.0, c.y - 1.3))):
        if abs(y - fy) > 0.7: s.model("shrub_0%d" % (1 + k % 3), at=(x, y, gz), yaw=50 * k, scale=0.8)
    dressing_far(s, seed=9, n_trees=18, depth=(6.0, 10.0))
    for k in range(6):                                     # the near stand at the frame's edges breaks the sky round the column
        p = s.at(-0.05 + 0.22 * k, 5.2 + 0.6 * (k % 2), -0.16)
        if abs(p.x - c.x) > 1.4 and abs(p.y - fy) > 0.6: pine(f"near pine {k}", (p.x, p.y, -0.16), h=4.6, seed=70 + k)
    bench("bench", (c.x + 1.7, fy + 0.2, 0.0), yaw=180)
    mudm = _mat("mud splat", "#3A3028", rough=0.15)
    rs = random.Random(11)
    for k in range(22):                                    # mud splatters land on the boardwalk in front of him
        q = s.spot(0.3 + 0.03 * k + rs.uniform(-0.02, 0.02), 0.1 + 0.25 * rs.random(), 0.002)
        sp = K.sph(f"mud splat {k}", (q.x, q.y, 0.0), 0.012 + 0.012 * rs.random(), mudm, scale=(1.6, 1.0, 0.25), seg=10, ring=6); sp.rotation_euler = (0, 0, rs.uniform(0, 3))
        s.appear(sp, tb + 0.12 + 0.012 * k)
    ph = _E("phone"); K.box("phone body", (0, 0, 0), (0.045, 0.008, 0.085), _mat("phone black", "#16181C", rough=0.3, metal=0.3), bev=0.006, parent=ph)
    K.box("phone screen", (0, -0.0045, 0.002), (0.039, 0.001, 0.072), _mat("phone screen", "#9FD8E8", rough=0.2, emit=1.2), bev=0.0, parent=ph)
    s.handle(ph, [(0.0, "show"), (1.0, "show")], side="R", back=None, both=False)
    s.act([(0.02, "look", w), (tb + 0.02, "face", "alarmed"), (0.5, "look", runners[0]), (0.55, "face", "surprised"), (0.82, "look", "lens"), (0.86, "face", "worried")])
    s.happens("a blue hot spring beside a plank boardwalk explodes: a white column of steam and grey mud blasts up out of it, chunks of mud and rock fly out in arcs and rain down on the boardwalk, planks are knocked loose, and two tourists run back along the boardwalk while he films it on his phone", runners + planks, tb, 0.95, moves=runners + planks)
    return s.done()


def cutaway(s, x0, x1, ay, top, depth_m=0.9, rock_tint="#B09C86", sinter_tint="#D8CFBC", seed=0):
    """the ground cut open toward the lens, like an ant farm: a slab of layered rock from x0 to x1 whose cut face is at
    y = ay, its top at `top`. Returns the rock material."""
    rock = FX.ph_mat("rock_face", scale=0.7, tint=rock_tint, name=f"cut rock {seed}", bump=1.5)
    band = FX.ph_mat("rocky_terrain_02", scale=0.8, tint="#6E6052", name=f"cut band {seed}", bump=1.3)
    sin = FX.ph_mat("white_rough_plaster", scale=1.0, tint=sinter_tint, name=f"cut sinter {seed}", bump=1.4)
    zb = top - depth_m
    K.box("cut rock", ((x0 + x1) / 2, ay + 1.0, (zb + top - 0.05) / 2), (x1 - x0, 2.0, top - 0.05 - zb), rock, bev=0.0)
    for k, (z, h) in enumerate(((top - 0.12, 0.03), (top - 0.32, 0.06), (top - 0.5, 0.025), (top - 0.6, 0.05), (top - 0.8, 0.04))):
        if z - h / 2 > zb: K.box("rock band", ((x0 + x1) / 2, ay - 0.004, z), (x1 - x0, 0.01, h), band, bev=0.0)
    rnd = random.Random(seed); peb = FX.ph_mat("rocky_trail", scale=0.4, tint="#9A8C7C", name=f"cut pebbles {seed}", bump=1.2)
    for k in range(70):                                   # stones bedded in the cut face, so it reads as ground, not a wall
        r = rnd.uniform(0.012, 0.05)
        K.sph("cut stone", (rnd.uniform(x0 + 0.05, x1 - 0.05), ay - r * 0.35, rnd.uniform(zb + 0.05, top - 0.08)), r, peb, seg=8, ring=6)
    K.box("sinter layer", ((x0 + x1) / 2, ay + 1.0, top - 0.025), (x1 - x0, 2.0, 0.05), sin, bev=0.0)
    return rock


def crack(name, pts, w, mat, ay):
    """a crack in the cut face along pts [(x, z), ...], w wide, filled with `mat`; returns its pieces"""
    out = []
    for (xa, za), (xb, zb) in zip(pts, pts[1:]):
        L = math.hypot(xb - xa, zb - za); ang = math.atan2(zb - za, xb - xa)
        o = K.box(name, ((xa + xb) / 2, ay - 0.006, (za + zb) / 2), (L + w * 0.6, 0.012, w), mat, bev=0.0)
        o.rotation_mode = 'XYZ'; o.rotation_euler = (0, -ang, 0); out.append(o)
    return out


def shot3():
    """noon, the ground below a hot spring cut open toward the lens: under the blue pool, bright near-boiling water
    sits in cracks through the rock. Steam wisps out of the crack's mouth at the surface until he presses a slab of
    white mineral crust down over it like a lid on a pot; the wisp stops and bubbles crowd up under the lid"""
    s = D.Shot(globals(), "cutaway_under_the_pool"); s.sky("noon", sun_az=-40)
    s.hero(u=0.16, height=0.24, face_v=0.42, cam_h=0.7, yaw=70)
    FX.ground("scree", area=(-14, 14, -6, 30), tint="#B8AC98")
    hp = s.hand_point("R", (0.68, 0.3, -0.2), 0.0); top = hp.z - 0.02
    x0 = hp.x; x1 = x0 + 3.6; ay = hp.y + 0.06
    cutaway(s, x0, x1, ay, top, seed=3)
    hot = _mat("hot water", "#4FD3E6", rough=0.05, emit=1.6)
    mouth = x0 + 0.05
    crk = crack("water crack", [(mouth, top - 0.04), (mouth + 0.15, top - 0.25), (mouth + 0.05, top - 0.45), (mouth + 0.4, top - 0.7)], 0.05, hot, ay)
    crk += crack("water crack", [(mouth + 0.15, top - 0.25), (mouth + 0.9, top - 0.38), (mouth + 1.6, top - 0.3)], 0.035, hot, ay)
    crk += crack("water crack", [(mouth + 0.05, top - 0.45), (mouth + 1.1, top - 0.62), (mouth + 2.4, top - 0.55)], 0.04, hot, ay)
    pool_c = Vector((mouth + 1.1, ay + 0.6, top)); hot_pool("pool above", pool_c, 0.5, top, seed=3)
    K.box("pool throat", (mouth + 1.1, ay - 0.006, top - 0.15), (0.06, 0.012, 0.26), hot, bev=0.0)
    s.glow(Vector((mouth + 0.8, ay - 0.3, top - 0.4)), power=40.0, col=(0.5, 0.9, 1.0), r=0.5, name="crack glow")
    lid = K.box("mineral lid", (mouth, ay - 0.02, top + 0.03), (0.16, 0.14, 0.035), FX.ph_mat("white_rough_plaster", scale=0.6, tint="#EDE6D6", name="lid crust"), bev=0.012)
    s.press(lid, [0.45], side="R", depth=0.012, dur=0.06, lift=0.03, back=1.2, lead=0.9)
    FX.steam(base=(mouth, ay + 0.02, top + 0.04), w=0.25, h=1.4, dens=1.2, keys=[(0.0, 1.0), (s.T(0.45), 1.0), (s.T(0.5), 0.0), (s.T(1.0), 0.0)], name="crack wisp steam")
    bub = []
    for k in range(6):                                     # trapped: bubbles crowd up under the lid
        q = Vector((mouth + 0.03 * (k % 3 - 1), ay - 0.012, top - 0.07 - 0.035 * (k // 3)))
        b = K.sph(f"trapped bubble {k}", tuple(q), 0.014, _mat("steam bubble", "#F4FBFF", rough=0.1, emit=0.8), seg=10, ring=6)
        s.appear(b, 0.5 + 0.05 * k); bub.append(b)
    s._caused = getattr(s, "_caused", set()) | {b.name for b in bub}
    dressing_far(s, seed=13, n_trees=24, depth=(5.0, 9.0), z=top)
    s.model("magnifying_glass_01", at=(hp.x - 0.4, hp.y - 0.5, 0), yaw=30, scale=0.9)
    s.act([(0.02, "look", crk[0]), (0.05, "face", "determined"), (0.52, "look", bub[0]), (0.56, "face", "surprised"), (0.86, "face", "worried")])
    s.happens("the ground under a blue hot spring cut open like an ant farm: bright blue near-boiling water fills cracks through layered rock; steam wisps out of a crack at the surface until he presses a white slab of mineral crust down over it like a lid on a pot, and bubbles crowd up underneath", crk + [lid] + bub, 0.1, 0.95, moves=[lid])
    return s.done()


def shot4():
    """dusk, the same kind of cut through the ground: he pulls down the red lever of a vent, the pressure drops, a
    cup-sized blob of hot water in the crack turns to white steam and swells to the size of a bathtub beside a mug on
    a ledge, and the lid of crust above it blows apart in a burst of steam and rock"""
    s = D.Shot(globals(), "cutaway_flash_to_steam"); s.sky("dusk", sun_az=-140)
    s.hero(u=0.16, height=0.24, face_v=0.42, cam_h=0.7, yaw=70)
    FX.ground("rock", area=(-14, 14, -6, 30), tint="#9C8E7C")
    hp = s.hand_point("R", (0.75, 0.3, -0.2), 0.0); top = hp.z + 0.32
    x0 = hp.x + 0.05; x1 = x0 + 3.6; ay = hp.y + 0.08
    cutaway(s, x0, x1, ay, top, depth_m=1.1, rock_tint="#A28E7A", sinter_tint="#E2D8C4", seed=4)
    hot = _mat("hot water", "#4FD3E6", rough=0.05, emit=1.6)
    cx = x0 + 1.0; cz = top - 0.55
    crk = crack("water crack", [(cx - 0.5, cz - 0.3), (cx, cz), (cx + 0.1, top - 0.05)], 0.05, hot, ay)
    crk += crack("water crack", [(cx, cz), (cx + 0.9, cz - 0.15), (cx + 1.8, cz + 0.05)], 0.04, hot, ay)
    K.box("ledge", (cx - 0.42, ay - 0.04, cz + 0.02), (0.22, 0.08, 0.03), FX.ph_mat("rock_face", scale=0.5, tint="#6E5E50", name="ledge rock"), bev=0.006)
    mug("mug", (cx - 0.42, ay - 0.05, cz + 0.035))
    tf = 0.42; tb = 0.68
    blob = K.sph("hot water blob", (cx, ay - 0.04, cz), 0.04, _mat("water blob", "#5ED8EA", rough=0.05, emit=1.2), seg=24, ring=12)
    stm = K.sph("steam pocket", (cx, ay - 0.04, cz), 0.04, alpha(_mat("steam pocket", "#F4F8FA", rough=0.4, emit=0.6), 0.85), seg=32, ring=16)
    s.appear(blob, tf, show=False); s.appear(stm, tf)
    stm.scale = (0.01,) * 3; stm.keyframe_insert("scale", frame=1)
    for t, sc in ((tf, 1.0), (tb - 0.04, 7.5), (tb, 8.0)):
        stm.scale = (sc, sc * 0.8, sc * 0.75); stm.keyframe_insert("scale", frame=int(s.T(t) * D.FPS) + 1)
    s.appear(stm, tb + 0.02, show=False)
    s._caused = getattr(s, "_caused", set()) | {stm.name}
    s.touch = ("steam pocket:cut rock", "steam pocket:water crack", "steam pocket:rock band", "steam pocket:sinter layer", "steam pocket:ledge", "steam pocket:mug body", "steam pocket:mug water", "steam pocket:mug handle")
    lid = K.box("mineral lid", (cx + 0.1, ay + 0.3, top + 0.02), (0.5, 0.6, 0.06), FX.ph_mat("white_rough_plaster", scale=0.6, tint="#EDE6D6", name="lid crust"), bev=0.01)
    lid.rotation_mode = 'XYZ'; L0 = lid.location.copy()
    s.move(lid, [(0.0, tuple(L0), (0, 0, 0)), (tb, tuple(L0), (0, 0, 0)), (tb + 0.12, tuple(L0 + Vector((0.3, 0.6, 1.6))), (70, 30, 40)), (1.0, tuple(L0 + Vector((0.9, 1.6, 2.6))), (160, 70, 90))], ease=False, by="machine")
    s.debris(Vector((cx + 0.1, ay + 0.3, top + 0.05)), 30, tb, FX.ph_mat("white_rough_plaster", scale=0.6, tint="#E4DCCB", name="flung crust"), speed=3.8, size=(0.03, 0.08), seed=7, spread=0.6, up=1.7, ground_z=top)
    FX.steam(base=(cx + 0.1, ay + 0.3, top), w=1.0, h=5.0, dens=5.0, keys=[(0.0, 0.0), (s.T(tb) - 0.03, 0.0), (s.T(tb) + 0.3, 1.0), (s.T(1.0), 0.7)], name="blast steam")
    s.flash(Vector((cx, ay - 0.4, top + 0.3)), tb, power=200.0, col=(0.85, 0.92, 1.0), dur=0.5, r=0.6, name="blast light")
    s.shake(tb, amp=0.03, dur=0.6)
    valve = _E("vent valve")
    K.cyl("valve stem", (0, -0.005, 0), 0.008, 0.05, _mat("pipe steel", "#8A8E92", rough=0.35, metal=0.8), rot=(RAD(90), 0, 0), v=12, parent=valve)
    K.cyl("vent pipe", (0, 0.11, 0), 0.03, 0.18, _mat("pipe steel", "#8A8E92", rough=0.35, metal=0.8), rot=(RAD(90), 0, 0), v=16, parent=valve)
    lev = K.box("valve lever", (0, -0.05, 0.0), (0.05, 0.04, 0.05), _mat("valve red", "#C42A1E", rough=0.4), bev=0.01, parent=valve)
    vp = s.hand_point("R", (0.75, 0.3, -0.2), 0.0); valve.location = (vp.x, ay - 0.02, vp.z - 0.03)
    s.press(lev, [tf - 0.04], side="R", depth=0.03, dur=0.05, lift=0.03, back=1.2)
    s.glow(Vector((cx, ay - 0.3, cz)), power=35.0, col=(0.5, 0.9, 1.0), r=0.5, name="crack glow")
    FX.rocks(n=7, area=(x0 - 0.2, x1, ay - 1.6, ay - 0.6), seed=8, size=(0.08, 0.2))
    dressing_far(s, seed=17, n_trees=24, depth=(5.0, 9.0), z=top)
    s.act([(0.02, "look", lev), (0.05, "face", "determined"), (tf + 0.02, "look", stm), (tf + 0.05, "face", "surprised"), (tb, "face", "alarmed"), (0.88, "face", "worried")])
    s.happens("the ground cut open at dusk: he pulls the red lever of a vent pipe, the pressure drops, a cup-sized blob of bright blue hot water in a crack turns to white steam and swells to the size of a bathtub beside a white mug on a ledge, then the slab of crust on top blows off in a burst of steam and flying rock", [stm, lid], tf, 0.95, moves=[stm, lid])
    return s.done()


def shot5():
    """dawn, two years on: the wrecked boardwalk, closed off with orange barriers; a fresh crack across the ground
    steams and a small new pool of grey boiling water has opened beside it. It spits stones a few feet while he
    stands at the barrier holding a ranger's clipboard"""
    s = D.Shot(globals(), "dawn_basin_new_crack"); s.sky("dawn", sun_az=-100)
    s.hero(u=0.22, height=0.26, face_v=0.5, cam_h=1.25, yaw=45)
    gz = -0.16
    FX.ground("burned", area=(-14, 14, -6, 30), zfn=lambda x, y: gz + 0.03 * FX.fbm(x * 0.5, y * 0.5, 21), tint="#B4A894")
    boardwalk("boardwalk", -3.0, 3.0, -0.45, 0.45)
    c = s.at(0.64, 2.6, gz)
    w = hot_pool("new pool", c, 0.6, gz + 0.01, seed=5, fresh=True)
    crm = _mat("fresh crack", "#1A1512", rough=0.95)
    for k in range(7):                                     # the fresh crack runs from the pool across the ground
        a = c + Vector((-0.5 - 0.35 * k, 0.15 * math.sin(k * 1.3) + 0.08 * k, 0))
        o = K.box("fresh crack", (a.x, a.y, gz + 0.012), (0.4, 0.05 + 0.02 * (k % 2), 0.01), crm, bev=0.0); o.rotation_euler = (0, 0, RAD(15 * math.sin(k * 2.1)))
    FX.steam(base=(c.x - 0.8, c.y + 0.3, gz), w=0.8, h=2.2, dens=1.5, name="crack steam")
    FX.steam(base=(c.x, c.y, gz), w=0.9, h=2.8, dens=2.0, keys=[(0.0, 0.4), (s.T(0.4), 0.4), (s.T(0.48), 1.0), (s.T(1.0), 0.6)], name="pool steam")
    s.debris(c + Vector((0, 0, 0.05)), 18, 0.42, FX.ph_mat("rocky_trail", scale=0.5, tint="#8E8478", name="spat stones"), speed=2.8, size=(0.035, 0.07), seed=9, spread=0.5, up=1.3, ground_z=gz)
    wreck = FX.ph_mat("wood_floor_deck", scale=0.9, tint="#6E6A64", name="wrecked planks", bump=1.4, rough=0.9)
    for k in range(6):                                     # the far boardwalk, wrecked in 2024: planks broken and askew
        q = c + Vector((-1.2 + 0.5 * k, 1.5 + 0.1 * (k % 2), 0))
        o = K.box("broken plank", (q.x, q.y, 0.02 * (k % 2)), (0.48, 0.13, 0.025), wreck, bev=0.004); o.rotation_euler = (RAD(6 * (k % 3 - 1)), RAD(8 * (k % 2)), RAD(25 * math.sin(k)))
    bar = _mat("barrier orange", "#E8641E", rough=0.5); wht = _mat("barrier white", "#F2F0EA", rough=0.5)
    for k in range(3):                                     # orange barriers close the basin
        q = s.at(0.48 + 0.19 * k, 1.75, 0.0)
        for sx in (-0.2, 0.2): K.box("barrier leg", (q.x + sx, q.y + 0.3, 0.17), (0.03, 0.03, 0.34), wht, bev=0.004)
        for z, m in ((0.3, bar), (0.2, wht)): K.box("barrier rail", (q.x, q.y + 0.3, z), (0.5, 0.025, 0.05), m, bev=0.004)
    FX.rocks(n=8, area=(c.x + 1.2, c.x + 4.5, c.y - 1.0, c.y + 3.5), seed=10, size=(0.2, 0.5))
    dressing_far(s, seed=21)
    clip = s.model("clipboard", at=(0, 0, -5), scale=0.8)
    s.handle(clip, [(0.0, "show"), (1.0, "show")], side="R", back=None, both=False)
    s.act([(0.02, "look", w), (0.05, "face", "worried"), (0.44, "face", "alarmed"), (0.6, "look", w), (0.84, "look", "lens"), (0.88, "face", "determined")])
    s.happens("at dawn in a thermal basin, two years on: behind orange barriers and a wrecked plank boardwalk, a fresh crack in the ground steams and a small new pool of grey boiling water spits stones into the air while he watches holding a clipboard", [w], 0.4, 0.95)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
