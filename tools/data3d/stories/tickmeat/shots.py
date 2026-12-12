"""a healthy pilot killed by a burger (NBC News, 2025: a 47-year-old New Jersey pilot bitten by lone star tick larvae in
2024 developed alpha-gal syndrome, a red-meat allergy; weeks after a violent reaction to a steak while camping, he ate
a hamburger at a barbecue and died that night, the first death linked to it): a daily-pipeline GROUNDED story staged
with store/director.py. Five beats, five built places, one locked lens each: at a sunny backyard grill he flips the
burger and the grill flares up in his face; on a summer lawn a stream of tiny ticks pours out of the long grass to
his ankle and he swats them; at a campsite at night he jabs the campfire under a steak, it roars, then he doubles
over sick as the fire sinks to embers; on a potting bench he swings a big magnifier over a tray of specks and a lone
star tick, white spot and all, fills the glass; on the patio at evening he lifts the cover off a burger and a tick
sits on the bun, a lawn chair knocked over behind him."""
import math, random, os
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


def _meshes(o): return [x for x in _tree(o) if x.type == 'MESH']


def _par(o, parent):
    o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted(); return o


def _key(o, path, keys, s):
    for t, v in keys:
        setattr(o, path, v); o.keyframe_insert(path, frame=D._F(s.T(t)))


# ---------------------------------------------------------------------------------------------------- the lone star tick
TICK_BODY = "#6E3A1C"


def tick(name, loc, L, adult=False, yaw=0.0, parent=None):
    """a tick, built about an empty at `loc`, `L` long, facing +X then turned `yaw` degrees: a flat teardrop body on
    long, kinked, splayed legs, so it reads as a BUG at phone size and not a crumb or an egg (the look, 2026-12-07:
    "brown specks ... read as crumbs", "brown egg or acorn inside a gold ring"). A larva has six legs; an adult lone
    star female has eight, the dark shield behind her head and the one white spot on it that gives her the name."""
    root = _E(name); at = loc
    body = _mat("tick body", TICK_BODY if adult else "#6A3418", rough=0.3)
    leg = _mat("tick leg", "#24140A", rough=0.5)
    b = K.sph(name + " body", (L * 0.02, 0, L * 0.12), 1.0, body, scale=(L * 0.5, L * 0.38, L * 0.13), seg=24, ring=12); _par(b, root)
    h = K.sph(name + " mouth", (L * 0.52, 0, L * 0.1), 1.0, leg, scale=(L * 0.13, L * 0.08, L * 0.05), seg=12, ring=8); _par(h, root)
    if adult:
        sh = K.sph(name + " shield", (L * 0.26, 0, L * 0.2), 1.0, _mat("tick shield", "#3A1E0E", rough=0.3), scale=(L * 0.22, L * 0.26, L * 0.06), seg=20, ring=10); _par(sh, root)
        sp = K.sph(name + " white spot", (L * 0.22, 0, L * 0.255), 1.0, _mat("tick spot", "#FBF6E8", rough=0.35), scale=(L * 0.1, L * 0.1, L * 0.03), seg=16, ring=8); _par(sp, root)
    n = 4 if adult else 3
    for side in (-1, 1):
        for k in range(n):
            a = RAD(-50 + 115 * k / (n - 1))                     # fanned from forward-reaching to back-reaching
            base = Vector((L * (0.25 - 0.18 * k), side * L * 0.3, L * 0.1))
            knee = base + Vector((math.sin(a) * L * 0.28, side * math.cos(a) * L * 0.38, L * 0.12))
            foot = knee + Vector((math.sin(a) * L * 0.3, side * math.cos(a) * L * 0.18, -L * 0.22))
            for p, q in ((base, knee), (knee, foot)):
                v = q - p
                c = K.cyl(name + " leg", tuple((p + q) / 2), L * 0.035, v.length, leg, rot=tuple(v.to_track_quat('Z', 'Y').to_euler()), v=6); _par(c, root)
    root.rotation_mode = 'XYZ'; root.rotation_euler = (0, 0, RAD(yaw)); root.location = at
    bpy.context.view_layer.update()
    if parent: _par(root, parent)
    return root


def burger(name, loc, r, bitten=False):
    """a cheeseburger about an empty: bun, patty, cheese, lettuce, a domed top bun with seeds"""
    root = _E(name)
    bun = _mat("bun", "#C98A3E", rough=0.55); seed_m = _mat("bun seed", "#F2E6C8", rough=0.6)
    parts = [K.cyl(name + " bun base", (0, 0, r * 0.15), r, r * 0.3, bun, v=32, bev=r * 0.08),
             patty(name + " patty", (0, 0, r * 0.42), r * 1.04),
             K.box(name + " cheese", (0, 0, r * 0.6), (r * 1.7, r * 1.7, r * 0.05), _mat("cheese", "#F2B830", rough=0.4), bev=0.002),
             K.cyl(name + " lettuce", (0, 0, r * 0.68), r * 1.1, r * 0.07, _mat("lettuce", "#6EA83A", rough=0.6), v=24),
             K.sph(name + " bun top", (0, 0, r * 0.72), r * 1.02, bun, scale=(1, 1, 0.62), seg=32, ring=16)]
    parts[2].rotation_euler = (0, 0, RAD(45))
    rnd = random.Random(3)
    for k in range(10):
        a = rnd.uniform(0, 6.28); u = rnd.uniform(0.2, 0.8)
        p = Vector((math.cos(a) * u * r, math.sin(a) * u * r, r * 0.72 + r * 0.62 * math.sqrt(max(0.0, 1 - u * u))))
        parts.append(K.sph(name + " seed", tuple(p), r * 0.05, seed_m, scale=(1.6, 0.8, 0.5), seg=8, ring=6))
    if bitten:                                     # a bite out of the near rim: a dark crescent of crumb
        parts.append(K.sph(name + " bite", (r * 0.85, -r * 0.2, r * 0.5), r * 0.42, _mat("crumb", "#E8D4A8", rough=0.8), scale=(1, 1, 1.1), seg=16, ring=8))
    for p in parts: _par(p, root)
    root.location = loc; bpy.context.view_layer.update()
    return root


def orient(o, x_to, z_to):
    """turn o so its +X points along x_to and its +Z (a tick's back) along z_to"""
    x = Vector(x_to).normalized(); z = Vector(z_to); z = (z - x * z.dot(x)).normalized(); y = z.cross(x)
    o.rotation_mode = 'XYZ'; o.rotation_euler = Matrix((x, y, z)).transposed().to_euler()


def patty(name, loc, r, m=None):
    m = m or FX.ph_mat("brown_mud", scale=0.08, tint="#5A3220", name="patty sear", bump=2.0)
    return K.cyl(name, loc, r, r * 0.32, m, v=24, bev=r * 0.12)


# ------------------------------------------------------------------------------------------------ on HIS body (the look, 2026-12-07:
# "The pilot, the bites on the ankle, the sickness, the swelling, the death and the son are never on screen")
from mathutils import Matrix


def _bone_mw(s, bname):
    d = s.data; pb = d.pb[bname]
    return d.arm.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))


def wear(s, o, bname, frame=1):
    """o rides his `bname` bone from now on, where it sits at `frame` (the way his own coat parts are attached)"""
    s.sc.frame_set(frame); bpy.context.view_layer.update()
    mw = o.matrix_world.copy(); pinv = _bone_mw(s, bname).inverted()
    o.parent = s.data.arm; o.parent_type = 'BONE'; o.parent_bone = bname
    o.matrix_parent_inverse = pinv; o.matrix_basis = mw
    s.sc.frame_set(1)
    return o


def on_fore(s, side, along, t):
    """a point on the lens side of his forearm at share t of the shot (along: 0 at the elbow, 1 at the wrist), and the
    frame it was measured on"""
    f = D._F(s.T(t)); s.sc.frame_set(f); bpy.context.view_layer.update()
    d = s.data; pb = d.pb[f"fore.{side}"]; M = d.arm.matrix_world
    a = M @ pb.head; b = M @ pb.tail; p = a.lerp(b, along); to = (s.C - p).normalized()
    return p + to * 0.036, to, f


def arm_welts(s, n, t0, t1, seed=0, sides=("L", "R")):
    """hives on his forearms, coming up between t0 and t1"""
    rnd = random.Random(seed); out = []; m = _mat("welt", "#D8443A", rough=0.5)
    for k in range(n):
        sd = sides[k % len(sides)]; p, to, f = on_fore(s, sd, rnd.uniform(0.15, 0.85), 0.0)
        p = p + Vector((rnd.uniform(-0.015, 0.015), rnd.uniform(-0.015, 0.015), rnd.uniform(-0.02, 0.02)))
        o = K.sph("welt", tuple(p), rnd.uniform(0.008, 0.013), m, scale=(1, 1, 0.6), seg=10, ring=6)
        o.rotation_euler = to.to_track_quat('Z', 'Y').to_euler(); wear(s, o, f"fore.{sd}", f)
        sc = Vector(o.scale); ta = t0 + (t1 - t0) * k / max(1, n - 1)
        _key(o, "scale", [(0.0, sc * 0.0001), (ta, sc * 0.0001), (ta + 0.06, sc), (1.0, sc * 1.1)], s)
        s._caused = getattr(s, "_caused", set()) | {o.name}; out.append(o)
    return out


def head_ball(s):
    """his head at frame 1: (centre, radius, the way his face points)"""
    s.sc.frame_set(1); bpy.context.view_layer.update()
    hs = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.split(".")[0] == "Head"]
    pts = [o.matrix_world @ Vector(c) for o in hs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    r = ((hi.x - lo.x) + (hi.y - lo.y)) / 4; c = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + r))   # the ball, not the ears
    fw = Vector(s.data.forward()); fw.z = 0; fw.normalize()
    return c, r, fw


def pilot_cap(s):
    """his pilot's cap: a navy crown, the black peak, the gold badge, on the back of his head between his ears"""
    c, r, fw = head_ball(s)
    navy = _mat("cap navy", "#1C2438", rough=0.55); black = _mat("cap peak", "#0C0C0E", rough=0.25); gold = _mat("cap gold", "#D4A838", rough=0.3, metal=0.9)
    top = c + Vector((0, 0, r * 0.78)) - fw * r * 0.1
    parts = [K.cyl("pilot cap band", tuple(top), r * 0.74, r * 0.26, black, v=40),
             K.cyl("pilot cap crown", tuple(top + Vector((0, 0, r * 0.22))), r * 0.86, r * 0.26, _mat("cap white", "#F2F2F0", rough=0.4), v=40, bev=r * 0.06)]
    pk = K.sph("pilot cap peak", tuple(top + fw * r * 0.62 - Vector((0, 0, r * 0.08))), 1.0, black, scale=(r * 0.5, r * 0.5, r * 0.06), seg=24, ring=10)
    pk.rotation_euler = (0, 0, math.atan2(fw.y, fw.x)); parts.append(pk)
    parts.append(K.sph("pilot cap badge", tuple(top + fw * r * 0.7 + Vector((0, 0, r * 0.18))), r * 0.1, gold, scale=(1, 1, 0.8), seg=16, ring=8))
    parts.append(K.box("pilot cap braid", tuple(top + fw * r * 0.64 + Vector((0, 0, r * 0.03))), (r * 0.9, r * 0.02, r * 0.04), gold, bev=0.002))
    parts[-1].rotation_euler = (0, 0, math.atan2(fw.y, fw.x) + RAD(90))
    rt = Vector((fw.y, -fw.x, 0))
    for sd in (-1, 1):                     # the pilot's WINGS either side of the badge (the look: "reads as a sailor")
        for k in range(3):
            w = K.sph("pilot cap wing", tuple(top + fw * r * 0.72 + Vector((0, 0, r * (0.2 - 0.035 * k))) + rt * sd * r * (0.2 + 0.05 * k)), 1.0, gold,
                      scale=(r * 0.02, r * (0.2 - 0.04 * k), r * 0.025), seg=12, ring=6)
            w.rotation_euler = (RAD(-12 * sd), 0, math.atan2(fw.y, fw.x)); parts.append(w)
    for p in parts: wear(s, p, "head")
    return parts


def ball_cap(s, col="#B8282C"):
    """the son's red baseball cap: a dome on his head between his ears and a bill toward where he faces"""
    c, r, fw = head_ball(s); m = _mat("ball cap", col, rough=0.7)
    top = c + Vector((0, 0, r * 0.62)) - fw * r * 0.05
    parts = [K.sph("ball cap crown", tuple(top), 1.0, m, scale=(r * 0.78, r * 0.78, r * 0.5), seg=32, ring=12)]
    bl = K.sph("ball cap bill", tuple(top + fw * r * 0.78 - Vector((0, 0, r * 0.12))), 1.0, m, scale=(r * 0.5, r * 0.55, r * 0.05), seg=24, ring=8)
    bl.rotation_euler = (0, 0, math.atan2(fw.y, fw.x)); parts.append(bl)
    parts.append(K.sph("ball cap button", tuple(top + Vector((0, 0, r * 0.5))), r * 0.07, m, seg=12, ring=6))
    for p in parts: wear(s, p, "head")
    return parts


def hives(s, n, t0, t1, seed=0, size=0.12, where="cheeks", col="#D8443A"):
    """red welts that come up on his face between t0 and t1 (the reaction: hives, swelling)"""
    c, r, fw = head_ball(s); rt = Vector((fw.y, -fw.x, 0)); rnd = random.Random(seed); out = []
    m = _mat("welt", col, rough=0.5)
    for k in range(n):
        sd = rnd.choice((-1, 1)) if where == "cheeks" else rnd.uniform(-1, 1)
        if where == "lips": d = (fw + rt * rnd.uniform(-0.35, 0.35) + Vector((0, 0, rnd.uniform(-0.75, -0.5)))).normalized()
        else: d = (fw + rt * sd * rnd.uniform(0.45, 0.85) + Vector((0, 0, rnd.uniform(-0.45, -0.1) if where == "cheeks" else rnd.uniform(-0.5, 0.4)))).normalized()
        o = K.sph("welt", tuple(c + d * r * 0.97), r * size * rnd.uniform(0.7, 1.2), m, scale=(1, 1, 0.6), seg=12, ring=8)
        o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        wear(s, o, "head"); sc = Vector(o.scale); ta = t0 + (t1 - t0) * k / max(1, n - 1)
        _key(o, "scale", [(0.0, sc * 0.0001), (ta, sc * 0.0001), (ta + 0.06, sc), (1.0, sc * 1.1)], s)
        s._caused = getattr(s, "_caused", set()) | {o.name}; out.append(o)
    return out


def on_shin(s, side, along, around=0.0):
    """a point on the front of his shin (along: 0 at the knee, 1 at the ankle), turned toward the lens, now"""
    d = s.data; pb = d.pb[f"shin.{side}"]; M = d.arm.matrix_world
    a = M @ pb.head; b = M @ pb.tail; p = a.lerp(b, along)
    to = s.C - p; to.z = 0; to.normalize(); rt = Vector((to.y, -to.x, 0))
    return p + (to * math.cos(around) + rt * math.sin(around)) * 0.034


# ---------------------------------------------------------------------------------------------------------- the shots
def _yard(s, seed=0):
    """a back yard: lawn, a fence, a house, trees over the fence"""
    FX.ground("lawn", area=(-16, 16, -6, 40), relief=0.03)
    fence = FX.ph_mat("weathered_plank_siding", scale=1.2, tint="#B89A78", name="yard fence wood", bump=1.0)
    for k in range(18):
        p = s.at(-0.7 + 0.14 * k, 7.0); K.box("yard fence", (p.x, p.y, 0.45), (0.5, 0.04, 0.9), fence, bev=0.004)
    for k, (u, d, sc) in enumerate(((0.35, 12.0, 1.8), (1.25, 11.0, 2.0), (-0.25, 10.0, 1.7), (0.62, 15.0, 2.2), (0.05, 13.0, 1.9))):
        s.model("island_tree_01", at=tuple(s.at(u, d)), yaw=k * 70 + seed * 20, scale=sc)


def shot1():
    """the pilot (Data, in his pilot's cap) at a sunny backyard barbecue: he takes a big bite of a cheeseburger off the
    grill, chews, and it hits him: the burger drops from his hands and he grabs his throat while the grill flares"""
    s = D.Shot(globals(), "afternoon_backyard_barbecue_grill"); s.sky("day", sun_az=-125)
    s.hero(u=0.36, height=0.44, face_v=0.64, cam_h=0.85, yaw=18)
    _yard(s)
    FX.house("back house", loc=tuple(s.at(0.85, 10.0)), yaw=-12, seed=5, lit=())
    for k, (u, d) in enumerate(((0.05, 5.5), (0.95, 6.0), (1.2, 5.0))): s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(u, d)), yaw=k * 50, scale=0.8)
    s.model("wooden_picnic_table", at=tuple(s.at(0.1, 4.0)), yaw=15, scale=1.0)
    cap = pilot_cap(s)
    # the grill behind him on the right, flaring
    gp = s.at(0.76, 2.1); gx, gy = gp.x, gp.y; gz = 0.42
    black = _mat("grill enamel", "#151515", rough=0.25, metal=0.3); steel = _mat("grill steel", "#8A8C90", rough=0.3, metal=0.9)
    K.sph("grill bowl", (gx, gy, gz - 0.115), 0.2, black, scale=(1, 1, 0.55), seg=32, ring=16)
    for k in range(3):
        a = RAD(90 + 120 * k); K.cyl("grill leg", (gx + 0.15 * math.cos(a), gy + 0.15 * math.sin(a), (gz - 0.1) / 2), 0.008, gz - 0.06, steel, v=8)
    for k in range(9): K.cyl("grill grate", (gx, gy - 0.16 + 0.04 * k, gz + 0.005), 0.003, 0.34, steel, rot=(0, RAD(90), 0), v=6)
    for k in range(3): patty("grill patty", (gx - 0.08 + 0.08 * k, gy + 0.02 * k, gz + 0.02), 0.05)
    t_bite, t_hit = 0.2, 0.48
    FX.fire(base=(gx, gy, gz), w=0.3, h=0.45, smoke=1.4, seed=4.0, keys=[(s.T(a), b) for a, b in [(0.0, 0.9), (t_hit, 0.9), (t_hit + 0.05, 1.2), (1.0, 1.0)]], name="grill flare", brightness=12.0)
    # the burger: in both hands at his chest, up to his mouth for the bite, then it falls from his hands to the grass
    c, r, fw = head_ball(s)
    mouth = s.hand_point("R", (0.82, 0.45, 0.0), 0.0)     # the bite: as high and close to his face as his arm goes
    chest = s.hand_point("R", "chest", 0.0); chest = Vector((chest.x, chest.y, chest.z)) + fw * 0.1 - Vector((0, 0, 0.06))
    bg = burger("burger", tuple(chest), 0.09)
    s.handle(bg, [(0.0, chest), (0.02, chest), (t_bite, mouth), (t_bite + 0.12, mouth - Vector((0, 0, 0.04))), (t_hit, mouth - Vector((0, 0, 0.08)))],
             side="R", back=1.5, both=False, lead=0.6)
    cvb = s.C - chest; cvb.z = 0; cvb.normalize()
    bite = K.sph("burger bite", tuple(chest + cvb * 0.07 + Vector((0, 0, 0.05))), 0.035, _mat("crumb", "#EAD8AE", rough=0.8), scale=(1, 1, 1.2), seg=14, ring=8)
    _par(bite, bg); _key(bite, "scale", [(0.0, (0.0001,) * 3), (t_bite + 0.03, (0.0001,) * 3), (t_bite + 0.05, (1, 1, 1.2)), (1.0, (1, 1, 1.2))], s)
    s.sc.frame_set(D._F(s.T(t_hit))); bpy.context.view_layer.update()
    p_drop = bg.matrix_world.translation.copy(); p_land = Vector((p_drop.x, p_drop.y, 0.0)) + cvb * 0.25 + Vector((0, 0, 0.03))
    s.move(bg, [(t_hit, tuple(p_drop), None), (t_hit + 0.12, tuple(p_land), (35, 0, 20)), (1.0, tuple(p_land), (35, 0, 20))], ease=False, by="slide")
    clutch = s.hand_point("L", (0.45, 0.35, -0.15), 0.0)
    s.handle(_E("chest hand"), [(0.0, s.hand_point("L", (0.3, 0.6, -0.5), 0.0)), (t_hit, s.hand_point("L", (0.3, 0.6, -0.5), 0.0)), (t_hit + 0.3, clutch), (1.0, clutch)],
             side="L", back=None, both=False, under=0.0, lead=0.6)
    s.touch = ("grill:", "grill patty:", "grill flare:", "burger:", "burger bite:", "chest hand:", "pilot cap:", "shrub:", "yard fence:", "wooden_picnic_table:", "back house:", "island_tree:")
    s.act([(0.02, "look", bg), (0.04, "face", "happy"), (t_bite + 0.1, "look", "lens"), (t_bite + 0.12, "face", "pleased"), (t_hit, "face", "alarmed"), (t_hit + 0.02, "alarmed")])
    s.happens("the pilot, in his pilot's cap, takes a big bite of a cheeseburger at a sunny backyard barbecue; then it hits him: the burger drops from his hands and he clutches his chest as the grill flares behind him",
              _meshes(bg), 0.12, 0.8, moves=_meshes(bg))
    return s.done()


def shot2():
    """a summer lawn: baby ticks crawl out of the long grass, up over his shoe and onto his ankle and shin, and a red
    bite comes up where each one stops; he looks down, swats at his own ankle and knocks them flying, and scratches"""
    s = D.Shot(globals(), "summer_lawn_ankle_bites"); s.sky("day", sun_az=-100)
    s.hero(u=0.32, height=0.5, face_v=0.66, cam_h=0.36, yaw=20)
    _yard(s, seed=1)
    cap = pilot_cap(s)
    rnd = random.Random(2)
    for k in range(14):            # the unmown edge of the garden the ticks come out of: a hedge of shrubs, frame right
        r = random.Random(20 + k); s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(0.62 + 0.09 * k + r.uniform(-0.04, 0.04), 2.2 + 0.35 * (k % 4))), yaw=k * 47, scale=r.uniform(0.8, 1.2))
    s.model("garden_gnome", at=tuple(s.at(0.06, 2.2)), yaw=30, scale=1.0)
    s.model("shrub_01", at=tuple(s.at(-0.1, 4.0)), yaw=0, scale=0.9)
    FX.house("garden house", loc=tuple(s.at(0.1, 12.0)), yaw=8, seed=2, lit=())
    # the ticks: from the grass edge across the lawn to his right foot, then up onto the shin, each to its own spot
    src = s.at(0.75, 1.9)
    n = 12; t_swat = 0.66; ticks = []; welts = []
    wm = _mat("bite welt", "#D8443A", rough=0.5)
    for k in range(n):
        r = random.Random(50 + k)
        along = 0.45 + 0.5 * k / (n - 1) + r.uniform(-0.03, 0.03); around = r.uniform(-1.1, 1.1)
        a = Vector((src.x + r.uniform(-0.3, 0.3), src.y + r.uniform(-0.3, 0.3), 0.005))
        ts = 0.02 + 0.025 * k; tf = ts + 0.18; tu = tf + 0.12            # crawl the lawn, reach the shoe, climb to the spot
        tk = tick(f"tick {k}", tuple(a), 0.06, adult=False, yaw=0)
        wl = K.sph("bite welt", (0, 0, -1), 0.026, wm, scale=(1, 1, 0.6), seg=10, ring=6)
        for f in range(1, s.NF + 1):
            s.sc.frame_set(f); bpy.context.view_layer.update(); x = (f - 1) / 30.0
            ank = on_shin(s, "R", 1.0, around); spot = on_shin(s, "R", along, around)
            foot = Vector((ank.x, ank.y, 0.02))
            T = lambda q: s.T(q)
            if x <= T(ts): p = a; dirv = foot - a
            elif x <= T(tf): u = (x - T(ts)) / (T(tf) - T(ts)); p = a.lerp(foot, u); dirv = foot - a
            elif x <= T(tu): u = (x - T(tf)) / (T(tu) - T(tf)); p = foot.lerp(spot, u); dirv = spot - foot
            else: p = spot; dirv = Vector((0, 0, 1))
            tk.location = p
            if dirv.length > 1e-6:
                hx = dirv.normalized()
                if abs(hx.z) > 0.7:                       # climbing his leg: head up, back to the lens
                    to = s.C - p; to.z = 0; to.normalize()
                    tk.rotation_euler = (0, RAD(-80), math.atan2(-to.y, -to.x))
                else:
                    tk.rotation_euler = (0, 0, math.atan2(hx.y, hx.x))
            tk.keyframe_insert("location", frame=f); tk.keyframe_insert("rotation_euler", frame=f)
            wl.location = spot - (s.C - spot).normalized() * -0.004; wl.keyframe_insert("location", frame=f)
        _key(wl, "scale", [(0.0, (0.0001,) * 3), (tu + 0.05, (0.0001,) * 3), (tu + 0.12, (1, 1, 0.6)), (1.0, (1.15, 1.15, 0.7))], s)
        s._caused = getattr(s, "_caused", set()) | {tk.name, wl.name} | {o.name for o in _tree(tk)}
        ticks.append(tk); welts.append(wl)
    s.sc.frame_set(1)
    s.sc.frame_set(1); bpy.context.view_layer.update()
    ankle = on_shin(s, "R", 0.85, 0.0)
    s.touch = ("tick:", "bite welt:", "garden_gnome:", "shrub:", "yard fence:", "garden house:", "island_tree:", "pilot cap:")
    s.act([(0.02, "look", Vector((src.x, src.y, 0.0))), (0.04, "face", "neutral"), (0.3, "look", ankle), (0.34, "face", "surprised"), (0.46, "face", "alarmed"),
           (0.78, "look", "lens"), (0.8, "face", "worried")])
    s.happens("on a summer lawn a dozen baby ticks crawl out of the long grass, over his shoe and up onto his ankle and shin, and a big red bite comes up where each one stops while he stares down at them",
              ticks + welts, 0.02, 0.9, moves=ticks)
    return s.done()


def shot3():
    """the campsite in the middle of the night: beside the half-eaten T-bone he just ate, it hits him; he knocks the
    plate flying off the stump, clutches his stomach, and hives break out over his face and arms (the judge, 66: "show
    the steak being eaten ... he doubled over, hives appearing")"""
    s = D.Shot(globals(), "night_campsite_campfire_tent"); s.sky("night", sun_az=-40)
    s.hero(u=0.36, height=0.42, face_v=0.52, cam_h=0.9, yaw=8)
    FX.ground("trail", area=(-16, 16, -6, 40), relief=0.04)
    pine = FX.ph_mat("leafy_grass", scale=0.5, tint="#4A6A40", name="pine needles", bump=2.0); bark = FX.ph_mat("brown_mud", scale=0.4, tint="#5A4030", name="pine bark", bump=1.5)
    rnd = random.Random(6)
    for k in range(30):
        p = s.at(rnd.uniform(-0.6, 1.6), rnd.uniform(9.0, 18.0)); h = rnd.uniform(3.0, 6.0)
        K.cyl("camp pine", (p.x, p.y, h * 0.3), h * 0.022, h * 0.6, bark, v=8)
        for z, r in ((0.42, 0.22), (0.62, 0.16), (0.82, 0.1)):
            bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=r * h, radius2=0.0, depth=h * 0.3, location=(p.x, p.y, h * z))
            o = bpy.context.active_object; o.name = "camp pine needles"; o.data.materials.append(pine)
    s.glow(Vector(tuple(s.at(0.5, 7.0, 3.0))), power=2500, col=(0.55, 0.65, 1.0), r=2.0, name="moonlight on the pines")
    s.glow(Vector(tuple(s.at(0.5, 9.0, 6.0))), power=6000, col=(0.55, 0.65, 1.0), r=3.0, name="moonlight on the crowns")
    FX.rocks(n=20, area=(-3, 4, 0.8, 7), size=(0.08, 0.3), seed=4, tint="#7A746C")
    cap = pilot_cap(s)
    # his tent right behind him: he starts in its door and stumbles out toward us
    canvas = _mat("tent canvas", "#D0702E", rough=0.75)
    fw = Vector(s.data.forward()); tp = s.at(0.78, 3.0); cvt = s.C - tp; cvt.z = 0; cvt.normalize(); fw = -cvt   # its door to the lens
    w, h, ln = 0.95, 0.75, 1.3
    vs = [(-w / 2, -ln / 2, 0), (w / 2, -ln / 2, 0), (0, -ln / 2, h), (-w / 2, ln / 2, 0), (w / 2, ln / 2, 0), (0, ln / 2, h)]
    me = bpy.data.meshes.new("tent"); me.from_pydata(vs, [], [(0, 2, 5, 3), (1, 4, 5, 2), (0, 1, 2), (3, 5, 4)]); me.update()
    tent = bpy.data.objects.new("tent canvas", me); bpy.context.collection.objects.link(tent); me.materials.append(canvas)
    tent.location = (tp.x, tp.y, 0.0); tent.rotation_euler = (0, 0, math.atan2(cvt.y, cvt.x) - RAD(90))
    s.glow(Vector((tp.x, tp.y, 0.35)), power=40, col=(1.0, 0.7, 0.4), r=0.2, name="tent glow")
    door = K.box("tent door glow", tuple(tp + cvt * 0.67 + Vector((0, 0, 0.2))), (0.36, 0.01, 0.36), _mat("tent door glow", "#FFB060", emit=1.2), bev=0.0)
    door.rotation_euler = (0, 0, math.atan2(cvt.y, cvt.x) + RAD(90))
    lan = s.at(0.08, 2.4)
    s.model("Lantern_01", at=tuple(lan), yaw=0, scale=1.0)
    s.glow(Vector((lan.x, lan.y - 0.15, 0.3)), power=40, col=(1.0, 0.78, 0.45), r=0.1, name="lantern light")
    # the dead campfire in front with the steak dinner beside it: a tin plate, a half-eaten steak, a fork
    fp = s.at(0.3, 1.8)
    stone = FX.ph_mat("rock_face", scale=0.6, tint="#8A847C", name="pit stone", bump=1.4)
    for k in range(12):
        a = 2 * math.pi * k / 12; K.sph("pit stone", (fp.x + 0.2 * math.cos(a), fp.y + 0.2 * math.sin(a), 0.03), 0.045, stone, scale=(1.2, 1.0, 0.8), seg=12, ring=8)
    for k in range(4): K.cyl("fire log", (fp.x, fp.y, 0.04), 0.022, 0.3, _mat("charred log", "#2A1A10", rough=0.9), rot=(RAD(90), 0, RAD(45 * k)), v=10)
    FX.glow_light((fp.x, fp.y, 0.08), power=25, col=(1.0, 0.35, 0.1), r=0.15, flickers=True, seed=3, name="embers")
    for k in range(4): K.cyl("fire log glow", (fp.x, fp.y, 0.025), 0.012, 0.24, _mat("log embers", "#FF5A14", emit=2.0), rot=(RAD(90), 0, RAD(45 * k + 20)), v=8)
    s.model("wooden_crate_01", at=tuple(s.at(1.0, 2.8)), yaw=15, scale=0.6)
    # the dinner he ate, close to the lens on a stump at his right hand: a half-eaten T-bone, a bite out of it, the
    # fork stuck in it. It hits him: his hand knocks the plate off the stump, he clutches his stomach, hives come up
    hp = s.hand_point("R", (0.35, 1.05, -0.45), 0.0)
    cvs = s.C - hp; cvs.z = 0; cvs.normalize(); rts = Vector((cvs.y, -cvs.x, 0))
    away = Vector((hp.x, hp.y, 0)).normalized()       # out from his body through his hand
    sp = hp + away * 0.1; sp.z = 0; sz = hp.z - 0.07
    K.cyl("stump", (sp.x, sp.y, sz / 2), 0.13, sz, FX.ph_mat("brown_mud", scale=0.4, tint="#8A6A4E", name="stump bark", bump=1.5), v=16)
    K.cyl("stump top", (sp.x, sp.y, sz + 0.002), 0.12, 0.006, _mat("stump rings", "#C8A070", rough=0.8), v=24)
    dn = _E("dinner")            # built about the world origin, then set on the stump (the kit parents keep the world place)
    K.cyl("tin plate", (0, 0, 0.012), 0.19, 0.012, _mat("tin plate", "#A8AEB4", rough=0.3, metal=0.9), v=32, parent=dn)
    tb = _E("t-bone steak", parent=dn)
    stk = K.sph("t-bone steak", (0, 0, 0), 1.0, FX.ph_mat("brown_mud", scale=0.1, tint="#6A2414", name="t-bone sear", bump=2.0), scale=(0.16, 0.11, 0.022), seg=24, ring=10, parent=tb)
    pink = K.sph("t-bone steak pink", (0.015, 0.0, 0.019), 1.0, _mat("t-bone pink", "#D04040", rough=0.6), scale=(0.115, 0.08, 0.008), seg=20, ring=8, parent=tb)
    bone = _mat("t-bone bone", "#EFE6D2", rough=0.5)
    K.box("t-bone steak bone", (-0.01, 0.0, 0.026), (0.016, 0.2, 0.012), bone, bev=0.004, parent=tb)
    K.box("t-bone steak bone", (-0.05, 0.0, 0.026), (0.08, 0.016, 0.012), bone, bev=0.004, parent=tb)
    for k in range(4): K.box("t-bone steak grill mark", (-0.06 + 0.035 * k, 0.0, 0.021), (0.006, 0.12, 0.002), _mat("grill mark", "#2A1008", rough=0.7), bev=0.0, parent=tb).rotation_euler = (0, 0, RAD(35))
    cut = K.sph("t-bone steak bite cutter", (0.15, 0.03, 0.0), 0.085, bone, scale=(1, 1, 1), seg=16, ring=8, parent=tb)
    for o in (stk, pink):
        m = o.modifiers.new("bitten", "BOOLEAN"); m.object = cut; m.operation = 'DIFFERENCE'
    cut.hide_render = True; cut.hide_viewport = True
    tb.location = (0, 0, 0.03); tb.rotation_euler = (0, 0, math.atan2(cvs.y, cvs.x) + RAD(180))
    dn.location = (sp.x, sp.y, sz); bpy.context.view_layer.update()
    s.glow(hp + Vector((0, 0, 0.6)) + cvs * 0.3, power=30, col=(1.0, 0.8, 0.55), r=0.15, name="lantern on the steak")
    # a forkful of the steak up to his mouth, the bite gone, the fork back down on the plate; then it hits him
    t_bite, t_knock = 0.2, 0.44
    fk = _E("fork")
    K.box("fork handle", (-0.05, 0, 0), (0.12, 0.01, 0.005), _mat("fork steel", "#C8CCD0", rough=0.2, metal=1.0), bev=0.001, parent=fk)
    fbite = K.box("fork steak bite", (0.05, 0, 0.02), (0.08, 0.06, 0.04), _mat("t-bone pink", "#D04040", rough=0.6), bev=0.008, parent=fk)
    _key(fbite, "scale", [(0.0, (1, 1, 1)), (t_bite + 0.04, (1, 1, 1)), (t_bite + 0.06, (0.0001,) * 3), (1.0, (0.0001,) * 3)], s)
    mouth = s.hand_point("R", (0.82, 0.45, 0.0), 0.0); top = Vector((sp.x, sp.y, sz + 0.05)) - away * 0.15
    s.handle(fk, [(0.0, top), (0.04, top), (t_bite, mouth), (t_bite + 0.08, mouth), (t_knock - 0.04, top), (1.0, top)],
             side="R", back=None, both=False, under=0.0, lead=0.4)
    belly = s.hand_point("L", (0.55, 0.2, -0.4), 0.0)
    s.handle(_E("belly hand"), [(0.0, s.hand_point("L", (0.3, 0.6, -0.5), 0.0)), (t_knock, s.hand_point("L", (0.3, 0.6, -0.5), 0.0)), (t_knock + 0.1, belly), (1.0, belly)], side="L", back=None, both=False, under=0.0, lead=0.1)
    s.shake(t_knock + 0.04, amp=0.02, dur=0.35); s.shake(t_knock + 0.3, amp=0.015, dur=0.3)
    welts = arm_welts(s, 22, t_knock + 0.05, 0.7, seed=5) + hives(s, 14, t_knock + 0.06, 0.6, seed=12, size=0.14, where="cheeks", col="#C9453C")
    s.glow(Vector((-0.6, -1.2, 1.2)), power=60, col=(0.75, 0.82, 1.0), r=0.6, name="moon fill on him")
    s.glow(Vector((0.5, -0.6, 0.5)), power=20, col=(1.0, 0.75, 0.45), r=0.3, name="lantern fill on him")
    s.touch = ("tent:", "Lantern:", "rock:", "pit stone:", "fire log:", "camp pine:", "camp pine needles:", "welt:", "belly hand:", "fork handle:", "fork steak bite:", "pilot cap:", "wooden_crate:", "stump:", "dinner:", "tin plate:", "t-bone steak:", "fork:")
    s.act([(0.02, "look", Vector((sp.x, sp.y, sz))), (0.04, "face", "happy"), (t_bite + 0.1, "face", "pleased"), (t_knock, "face", "alarmed"), (0.62, "look", "lens"), (0.64, "face", "sad")])
    s.happens("at the campsite in the middle of the night, he eats a forkful of his T-bone off the plate on the stump and puts the fork down; then it hits him: he clutches his stomach, shudders, and red hives break out all over his face and arms",
              welts, t_knock, 0.9, moves=_meshes(fk))
    return s.done()


def shot4():
    """a potting bench: he holds a big magnifying glass over a leaf and in the glass the "chigger" is a lone star tick,
    legs splayed, the white star on her back; then he takes a bite of steak off his fork and his cheeks swell up red"""
    s = D.Shot(globals(), "naturalist_magnifier_bench"); s.sky("dusk", sun_az=-150)
    s.hero(u=0.3, height=0.46, face_v=0.52, cam_h=0.9, yaw=22)
    FX.ground("gravel", area=(-16, 16, -6, 40), relief=0.03)
    siding = FX.ph_mat("weathered_plank_siding", scale=1.0, tint="#C9C2B0", name="shed siding", bump=1.0)
    K.box("shed wall", tuple(s.at(0.6, 3.2, 1.5)), (4.6, 0.08, 3.0), siding, bev=0.01)
    wp = s.at(0.9, 3.12, 1.0)
    K.box("shed window", tuple(wp), (0.5, 0.02, 0.4), _mat("shed window glass", "#3A4A55", rough=0.08, metal=0.2), bev=0.0)
    trim = _mat("shed window trim", "#E8E2D4", rough=0.6)
    for dz in (-0.21, 0.21): K.box("shed window frame", (wp.x, wp.y - 0.02, wp.z + dz), (0.56, 0.03, 0.04), trim, bev=0.003)
    for dx in (-0.27, 0.0, 0.27): K.box("shed window frame", (wp.x + dx, wp.y - 0.02, wp.z), (0.03 if dx else 0.02, 0.03, 0.44), trim, bev=0.003)
    s.glow(Vector(tuple(s.at(0.55, 2.6, 1.4))), power=40, col=(1.0, 0.85, 0.6), r=0.15, name="porch light")
    s.model("metal_toolbox", at=tuple(s.at(0.02, 2.6)), yaw=20, scale=1.0)
    s.model("potted_plant_01", at=tuple(s.at(0.95, 2.4)), yaw=0, scale=1.0)
    cap = pilot_cap(s)
    bc = s.hand_point("R", (0.7, 1.15, -0.4), 0.0); bx, by, bz = bc.x + 0.38, bc.y + 0.14, bc.z
    wood = FX.ph_mat("weathered_planks", scale=0.6, tint="#9C7A56", name="bench wood", bump=1.0)
    K.box("potting bench top", (bx + 0.1, by + 0.05, bz - 0.03), (0.9, 0.42, 0.04), wood, bev=0.006)
    for dx in (-0.32, 0.52):
        for dy in (-0.16, 0.24): K.box("potting bench leg", (bx + dx, by + dy, (bz - 0.05) / 2), (0.04, 0.04, bz - 0.05), wood, bev=0.004)
    leaf = K.sph("oak leaf", (bx, by, bz - 0.005), 0.09, _mat("leaf green", "#5A8A30", rough=0.55), scale=(1.4, 0.8, 0.04), seg=24, ring=8)
    K.cyl("tin plate", (bx + 0.22, by + 0.08, bz - 0.005), 0.11, 0.012, _mat("tin plate", "#A8AEB4", rough=0.3, metal=0.9), v=32)
    K.box("steak", (bx + 0.22, by + 0.08, bz + 0.014), (0.15, 0.1, 0.024), _mat("red meat", "#B42828", rough=0.55), bev=0.01)
    for k in range(3): K.box("steak fat", (bx + 0.17 + 0.05 * k, by + 0.08, bz + 0.027), (0.006, 0.08, 0.002), _mat("steak fat", "#F2DCD0", rough=0.6), bev=0.0)
    mg = _E("magnifier")
    brass = _mat("magnifier brass", "#B8923E", rough=0.3, metal=0.9)
    rim_r = 0.12
    bpy.ops.mesh.primitive_torus_add(major_radius=rim_r, minor_radius=0.01, major_segments=48, minor_segments=10, location=(0.24, 0.0, 0.0), rotation=(RAD(90), 0, 0))
    rim = bpy.context.active_object; rim.name = "magnifier rim"; rim.data.materials.append(brass); rim.parent = mg
    K.cyl("magnifier glass tint", (0.24, 0.01, 0.0), rim_r * 0.98, 0.002, _mat("magnifier glass", "#F4F0E0", rough=0.3), rot=(RAD(90), 0, 0), v=40).parent = mg
    K.cyl("magnifier handle", (0.08, 0.0, -0.045), 0.012, 0.17, _mat("magnifier handle", "#2A1A10", rough=0.4), rot=(0, RAD(-64), 0), v=10).parent = mg
    held0 = s.hand_point("R", (0.75, 0.85, -0.05), 0.0)
    rest = s.hand_point("R", (0.45, 0.85, -0.45), 0.0)
    t_in, t_bite = 0.3, 0.6
    mg.rotation_mode = 'XYZ'
    cv = (s.C - held0); cv.z = 0; cv.normalize()
    th = math.atan2(-cv.x, cv.y); mg.rotation_euler = (0, 0, th)          # the glass faces the camera
    held = held0; centre = held + Vector((0.24 * math.cos(th), 0.24 * math.sin(th), 0.0))
    s.handle(mg, [(0.0, rest), (0.08, rest), (t_in, held), (1.0, held)], side="R", back=None, both=False, under=0.0, lead=0.3)
    # in the glass: a clutch of tiny baby ticks (what he took for chiggers) crawling round their mother, the white
    # star on her back -- all seen from the top, backs to the lens
    rtg = Vector((cv.y, -cv.x, 0)); brood = []
    mom = tick("lone star tick", tuple(centre + cv * 0.02), 0.08, adult=True, yaw=0); orient(mom, (0, 0, 1), cv); brood.append(mom)
    rb = random.Random(8)
    for k in range(9):
        a = 2 * math.pi * k / 9 + rb.uniform(-0.2, 0.2); rr = rb.uniform(0.055, 0.09)
        bb = tick(f"baby tick {k}", tuple(centre + cv * 0.025 + rtg * rr * math.cos(a) + Vector((0, 0, rr * math.sin(a)))), 0.03, adult=False, yaw=0)
        orient(bb, tuple(rtg * -math.sin(a) + Vector((0, 0, math.cos(a)))), cv); brood.append(bb)
        _key(bb, "location", [(0.0, tuple(bb.location)), (t_in, tuple(bb.location)), (1.0, tuple(Vector(bb.location) + rtg * 0.012 * math.cos(a + 1.5) + Vector((0, 0, 0.012 * math.sin(a + 1.5)))))], s)
    for o in brood:
        _key(o, "scale", [(0.0, (0.0001,) * 3), (t_in - 0.04, (0.0001,) * 3), (t_in + 0.08, (1.0,) * 3), (1.0, (1.0,) * 3)], s)
        for x in _tree(o): s._caused = getattr(s, "_caused", set()) | {x.name}
    # the fork: a bite of steak up to his mouth in his left hand; the swelling comes up on his cheeks after it
    c, r, fw = head_ball(s)
    mouth = s.hand_point("L", (0.82, 0.45, 0.0), 0.0)
    fk = _E("fork")
    K.box("fork handle", (-0.05, 0, 0), (0.12, 0.01, 0.005), _mat("fork steel", "#C8CCD0", rough=0.2, metal=1.0), bev=0.001, parent=fk)
    K.box("steak bite", (0.05, 0, 0.02), (0.08, 0.06, 0.04), _mat("red meat", "#B42828", rough=0.55), bev=0.008, parent=fk)
    lrest = s.hand_point("L", (0.4, 0.7, -0.4), 0.0)
    s.handle(fk, [(0.0, lrest), (0.42, lrest), (t_bite, mouth), (t_bite + 0.05, mouth - Vector((0, 0, 0.08))), (t_bite + 0.2, mouth - Vector((0, 0, 0.08))), (t_bite + 0.32, lrest), (1.0, lrest)], side="L", back=None, both=False, under=0.0, lead=0.5)
    sw = hives(s, 7, t_bite + 0.06, t_bite + 0.18, seed=9, size=0.09, where="lips", col="#D0453E") + arm_welts(s, 8, t_bite + 0.1, t_bite + 0.22, seed=10, sides=("R",))
    s.touch = ("shed wall:", "shed window:", "metal_toolbox:", "potted_plant:", "potting bench:", "oak leaf:", "tin plate:", "steak:", "magnifier:", "lone star tick:", "baby tick:", "steak fat:", "fork:", "steak bite:", "welt:", "pilot cap:")
    s.act([(0.02, "look", Vector((bx, by, bz))), (0.04, "face", "worried"), (t_in + 0.04, "look", centre), (t_in + 0.06, "face", "alarmed"),
           (0.52, "look", "lens"), (0.54, "face", "wry"), (t_bite + 0.08, "face", "alarmed"), (0.84, "face", "worried")])
    s.happens("at a potting bench he holds a big magnifying glass over a leaf and in the glass the tiny bugs are a clutch of baby ticks round a lone star tick with the white star on her back; then he takes a bite of red steak off his fork and his lips swell and hives come up his arms",
              [m for o in brood for m in _meshes(o)] + sw, t_in - 0.04, 0.9, moves=_meshes(mg) + _meshes(fk))
    return s.done()


def shot5():
    """the patio at evening, afterwards: his lawn chair knocked over, his pilot's cap on the deck beside it, the
    half-eaten burger dropped on the boards with a tick on its bun. Data, bare-headed now (his son, coming out to find
    him), stops dead, kneels for the cap and lifts it, and looks to us"""
    s = D.Shot(globals(), "evening_patio_picnic_table"); s.sky("sunset", sun_az=-160)
    s.hero(u=0.26, height=0.42, face_v=0.5, cam_h=0.85, yaw=24)
    FX.ground("gravel", area=(-16, 16, -6, 40), relief=0.02)
    deck = FX.ph_mat("wood_floor_deck", scale=0.8, tint="#8A6A4C", name="patio deck", bump=1.0)
    K.box("patio deck", tuple(s.at(0.5, 3.0, -0.02)), (5.0, 5.0, 0.04), deck, bev=0.0)
    for k in range(16):            # a garden hedge and trees behind the deck, no house (the look: "a stranger could mistake shot 1 for shot 5")
        rr = random.Random(90 + k); s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(-0.5 + 0.13 * k, 5.2 + rr.uniform(-0.3, 0.3))), yaw=k * 53, scale=rr.uniform(2.2, 2.8))
    for k, (u, d, sc) in enumerate(((0.2, 10.0, 2.0), (0.9, 11.5, 2.2), (-0.3, 12.0, 1.9), (1.4, 9.5, 1.8))):
        s.model("island_tree_01", at=tuple(s.at(u, d)), yaw=k * 80, scale=sc)
    for k, (u, d) in enumerate(((1.15, 4.5), (-0.2, 4.0))):
        p = s.at(u, d); K.cyl("string light pole", (p.x, p.y, 0.8), 0.015, 1.6, _mat("pole wood", "#4A3626", rough=0.8), v=8)
    a, b = s.at(1.15, 4.5, 1.55), s.at(-0.2, 4.0, 1.55)
    bulb = _mat("string bulb", "#FFD9A0", emit=6.0)
    for k in range(12):
        p = a.lerp(b, k / 11); p.z -= 0.18 * math.sin(math.pi * k / 11); K.sph("string bulb", tuple(p), 0.02, bulb, seg=10, ring=6)
    s.glow(Vector(tuple(a.lerp(b, 0.5))) - Vector((0, 0, 0.3)), power=60, col=(1.0, 0.8, 0.55), r=0.6, name="string lights")
    s.model("potted_plant_02", at=tuple(s.at(0.02, 3.4)), yaw=0, scale=1.0)
    s.model("wooden_picnic_table", at=tuple(s.at(1.0, 3.6)), yaw=10, scale=1.0)
    # the scene he walks into, right in front of him
    hp = s.hand_point("R", (1.25, 0.9, -0.3), 0.0)
    ch = s.model("plastic_monobloc_chair_01", at=tuple(s.at(0.78, 2.2)), yaw=40, scale=1.0)
    ch.rotation_euler = (RAD(88), 0, RAD(40))
    # the cap on the deck at his feet; he bends and lifts it to his chest
    cp = Vector((hp.x, hp.y, hp.z + 0.02))
    dt = Vector((hp.x, hp.y, 0)).normalized(); tc = hp + dt * 0.1
    K.box("side table top", (tc.x, tc.y, hp.z - 0.01), (0.46, 0.46, 0.03), deck, bev=0.004)
    K.cyl("side table post", (tc.x, tc.y, (hp.z - 0.02) / 2), 0.03, hp.z - 0.02, _mat("table post", "#3A2A1C", rough=0.6), v=12)
    capo = _E("fallen pilot cap")
    navy = _mat("cap navy", "#1C2438", rough=0.55); black = _mat("cap peak", "#0C0C0E", rough=0.25); gold = _mat("cap gold", "#D4A838", rough=0.3, metal=0.9)
    K.cyl("fallen pilot cap band", (0, 0, 0.02), 0.08, 0.04, black, v=40, parent=capo)
    K.cyl("fallen pilot cap crown", (0, 0, 0.06), 0.105, 0.04, _mat("cap white", "#F2F2F0", rough=0.4), v=40, bev=0.012, parent=capo)
    K.sph("fallen pilot cap peak", (0.08, 0, 0.005), 1.0, black, scale=(0.065, 0.075, 0.01), seg=24, ring=8, parent=capo)
    K.sph("fallen pilot cap badge", (0.088, 0, 0.05), 0.024, gold, scale=(0.5, 1, 1), seg=16, ring=8, parent=capo)
    K.box("fallen pilot cap braid", (0.082, 0, 0.026), (0.01, 0.12, 0.008), gold, bev=0.002, parent=capo)
    capo.location = cp; capo.rotation_mode = 'XYZ'; capo.scale = (1.3, 1.3, 1.3)
    s.sc.frame_set(1); bpy.context.view_layer.update(); cc = s.C - cp; cc.z = 0
    capo.rotation_euler = (0, RAD(-12), math.atan2(cc.y, cc.x))
    # beside the cap on the table, nearer the lens: the burger from the barbecue on its plate, a big bite out of it
    ccn = cc.normalized(); rtc = Vector((ccn.y, -ccn.x, 0))
    bq = tc + rtc * 0.1 + ccn * 0.03
    K.cyl("burger plate", (bq.x, bq.y, hp.z + 0.008), 0.1, 0.01, _mat("plate white", "#F4F2EC", rough=0.3), v=32)
    bg = burger("half-eaten burger", (bq.x, bq.y, hp.z + 0.014), 0.1, bitten=True)
    bg.rotation_euler = (0, 0, math.atan2(ccn.y, ccn.x))
    capo.location = Vector((tc.x, tc.y, cp.z)) - rtc * 0.1
    tk = tick("lone star tick on the bun", (bq.x, bq.y, hp.z + 0.15), 0.08, adult=True, yaw=0)
    orient(tk, (0, 0, 1), ccn + Vector((0, 0, 0.8)))
    son = ball_cap(s)
    chest = s.hand_point("R", (0.75, 0.25, -0.2), 0.0)
    # then the answer: he turns his bare left forearm to us, and a lone star tick is dug into it
    t_show = 0.7
    lr = s.hand_point("L", (0.2, 0.6, -0.5), 0.0); lu = s.hand_point("L", (0.9, 0.55, 0.0), 0.0)
    s.handle(_E("arm show"), [(0.0, lr), (0.64, lr), (t_show + 0.08, lu), (1.0, lu)], side="L", back=None, both=False, under=0.0, lead=0.2)
    p, to, f = on_fore(s, "L", 0.25, 0.9)
    atk = tick("lone star tick on his arm", tuple(p + to * 0.01), 0.07, adult=True, yaw=0)
    orient(atk, (0, 0, 1), to); wear(s, atk, "fore.L", f)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in _tree(atk)}
    bm = K.sph("tick bite welt", tuple(p - to * 0.003), 0.03, _mat("bite welt", "#D8443A", rough=0.5), scale=(1, 1, 0.4), seg=16, ring=8)
    bm.rotation_euler = to.to_track_quat('Z', 'Y').to_euler(); wear(s, bm, "fore.L", f)
    s.touch = ("patio deck:", "string light pole:", "string bulb:", "potted_plant:", "wooden_picnic_table:", "plastic_monobloc_chair:", "dropped burger:",
               "lone star tick on the bun:", "half-eaten burger:", "burger plate:", "ball cap:", "fallen pilot cap:", "side table:", "table post:", "shrub:", "island_tree:", "lone star tick on his arm:", "tick bite welt:", "arm show:")
    s.act([(0.02, "look", ch), (0.04, "face", "alarmed"), (0.2, "look", cp), (0.24, "face", "sad"), (t_show, "look", "lens"), (t_show + 0.04, "face", "worried")])
    s.happens("on the patio that evening his lawn chair lies knocked over and the half-eaten burger from the barbecue sits on its plate beside the dead pilot's cap; his son (Data, in a red ball cap) stares at them, then turns his bare forearm to us: a lone star tick is dug into it",
              _meshes(atk), 0.6, 0.95)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
