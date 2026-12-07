"""a healthy pilot killed by a burger (NBC News, 2025: a 47-year-old New Jersey pilot bitten by lone star tick larvae in
2024 developed alpha-gal syndrome, a red-meat allergy; weeks after a violent reaction to a steak while camping, he ate
a hamburger at a barbecue and died that night, the first death linked to it): a daily-pipeline GROUNDED story staged
with store/director.py. Five beats, five built places, one locked lens each: at a sunny backyard grill he flips the
burger and the grill flares up in his face; on a summer lawn a stream of tiny ticks pours out of the long grass to
his ankle and he swats them; at a campsite at night he jabs the campfire under a steak, it roars, then he doubles
over sick as the fire sinks to embers; on a potting bench he swings a big magnifier over a tray of specks and a lone
star tick, white spot and all, fills the glass; on the patio at evening he lifts the cover off a burger and a tick
sits on the bun, a lawn chair knocked over behind him."""
import math, random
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
    """a tick, built about an empty at `loc`, `L` long, facing +X then turned `yaw` degrees. A larva (the "chiggers")
    is a plain round reddish-brown seed on six legs; an adult lone star female has the dark shield behind her head and
    the one white spot on it that gives her the name."""
    root = _E(name); at = loc; loc = (0.0, 0.0, 0.0)
    body = _mat("tick body", TICK_BODY if adult else "#7A4626", rough=0.45)
    leg = _mat("tick leg", "#3A2012", rough=0.6)
    b = K.sph(name + " body", (loc[0], loc[1], loc[2] + L * 0.18), 1.0, body, scale=(L * 0.5, L * 0.4, L * 0.2), seg=24, ring=12)
    _par(b, root)
    h = K.sph(name + " head", (loc[0] + L * 0.52, loc[1], loc[2] + L * 0.16), 1.0, leg, scale=(L * 0.12, L * 0.09, L * 0.07), seg=12, ring=8)
    _par(h, root)
    if adult:
        sh = K.sph(name + " shield", (loc[0] + L * 0.22, loc[1], loc[2] + L * 0.3), 1.0, _mat("tick shield", "#3E2010", rough=0.35),
                   scale=(L * 0.24, L * 0.26, L * 0.1), seg=20, ring=10)
        _par(sh, root)
        sp = K.sph(name + " white spot", (loc[0] + L * 0.18, loc[1], loc[2] + L * 0.375), 1.0, _mat("tick spot", "#F4EEDC", rough=0.4),
                   scale=(L * 0.09, L * 0.09, L * 0.035), seg=16, ring=8)
        _par(sp, root)
    n = 4 if adult else 3
    for side in (-1, 1):
        for k in range(n):
            a = RAD(-55 + 110 * k / (n - 1))
            dx, dy = math.cos(a) * 0.5, math.sin(a) * 0.5
            px, py = loc[0] + L * (0.05 + dx * 0.6), loc[1] + side * L * (0.3 + abs(dy) * 0.2)
            c = K.cyl(name + " leg", (px, py, loc[2] + L * 0.1), L * 0.025, L * 0.55, leg,
                      rot=(RAD(90 - 25) * side, 0, a * side * 0.6), v=6)
            _par(c, root)
    root.rotation_euler = (0, 0, RAD(yaw)); root.location = at
    bpy.context.view_layer.update()
    if parent: _par(root, parent)
    return root


def patty(name, loc, r, m=None):
    m = m or FX.ph_mat("brown_mud", scale=0.08, tint="#5A3220", name="patty sear", bump=2.0)
    return K.cyl(name, loc, r, r * 0.32, m, v=24, bev=r * 0.12)


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """a sunny backyard: he flips the burger on the kettle grill with his spatula and the fat lights, the grill flares
    up in a sheet of flame and he leans back from it"""
    s = D.Shot(globals(), "afternoon_backyard_barbecue_grill"); s.sky("day", sun_az=-125)
    s.hero(u=0.26, height=0.4, face_v=0.47, cam_h=0.85, yaw=24)
    FX.ground("lawn", area=(-16, 16, -6, 40), relief=0.03)
    FX.house("back house", loc=tuple(s.at(0.8, 11.0)), yaw=-12, seed=5, lit=())
    FX.house("next house", loc=tuple(s.at(-0.3, 14.0)), yaw=10, seed=8, lit=())
    fence = FX.ph_mat("weathered_plank_siding", scale=1.2, tint="#B89A78", name="yard fence wood", bump=1.0)
    for k in range(16):
        p = s.at(-0.6 + 0.14 * k, 7.0)
        K.box("yard fence", (p.x, p.y, 0.45), (0.5, 0.04, 0.9), fence, bev=0.004)
    for k, (u, d) in enumerate(((0.05, 5.5), (0.95, 6.0), (0.45, 6.4), (1.2, 5.0))):
        s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(u, d)), yaw=k * 50, scale=0.8)
    s.model("wooden_picnic_table", at=tuple(s.at(0.95, 4.2)), yaw=15, scale=1.0)
    s.model("plastic_monobloc_chair_01", at=tuple(s.at(0.05, 4.0)), yaw=-30, scale=1.0)
    # the kettle grill at his hand: a black bowl on three legs, the grate at hand height, three burgers on it
    for k, (u, d, sc) in enumerate(((0.35, 13.0, 1.4), (1.25, 12.0, 1.6), (-0.25, 10.0, 1.3), (0.62, 16.0, 1.5))):
        s.model("island_tree_01", at=tuple(s.at(u, d)), yaw=k * 70, scale=sc)
    gc = s.hand_point("R", (0.45, 1.05, -0.3), 0.0); gx, gy, gz = gc.x + 0.1, gc.y, gc.z
    black = _mat("grill enamel", "#151515", rough=0.25, metal=0.3); steel = _mat("grill steel", "#8A8C90", rough=0.3, metal=0.9)
    K.sph("grill bowl", (gx, gy, gz - 0.115), 0.2, black, scale=(1, 1, 0.55), seg=32, ring=16)
    for k in range(3):
        a = RAD(90 + 120 * k)
        K.cyl("grill leg", (gx + 0.15 * math.cos(a), gy + 0.15 * math.sin(a), (gz - 0.1) / 2), 0.008, gz - 0.06, steel, v=8)
    lid = K.sph("grill lid", (gx + 0.26, gy + 0.08, gz - 0.12), 0.17, black, scale=(0.35, 1, 1.0), seg=32, ring=16)   # hung on its side hook
    for k in range(9):
        K.cyl("grill grate", (gx, gy - 0.16 + 0.04 * k, gz + 0.005), 0.003, 0.34, steel, rot=(0, RAD(90), 0), v=6)
    coals = _mat("coal glow", "#FF5A14", emit=3.0)
    for k in range(18):
        rnd = random.Random(k); K.sph("grill coal", (gx + rnd.uniform(-0.12, 0.12), gy + rnd.uniform(-0.12, 0.12), gz - 0.05), 0.018, coals, seg=8, ring=6)
    sear = FX.ph_mat("brown_mud", scale=0.08, tint="#5A3220", name="patty sear", bump=2.0)
    p0 = Vector((gx - 0.05, gy - 0.05, gz + 0.02))
    hero = patty("burger patty", tuple(p0), 0.055, sear)
    patty("burger patty", (gx + 0.08, gy + 0.03, gz + 0.02), 0.055, sear)
    patty("burger patty", (gx - 0.04, gy + 0.09, gz + 0.02), 0.055, sear)
    # the flip: blade under it (0.12-0.2), up and over (0.2-0.34), it slaps down (0.34) and the fat flares (0.36)
    hero.rotation_mode = 'XYZ'
    up = p0 + Vector((0.0, 0.0, 0.16)); t_land = 0.34
    s.move(hero, [(0.0, tuple(p0), (0, 0, 0)), (0.2, tuple(p0), (0, 0, 0)), (0.27, tuple(up), (0, 90, 0)), (t_land, tuple(p0), (0, 180, 0)), (1.0, tuple(p0), (0, 180, 0))], ease=True, by="hand")
    sp = _E("spatula")
    K.box("spatula blade", (0.0, 0.0, 0.0), (0.1, 0.08, 0.005), steel, bev=0.002, parent=sp)
    K.cyl("spatula handle", (-0.14, 0.0, 0.025), 0.009, 0.2, _mat("spatula handle", "#2A1C14", rough=0.5), rot=(0, RAD(76), 0), v=10, parent=sp)
    off = Vector((0.0, 0.0, -0.012))
    rest = s.hand_point("R", (0.55, 0.75, -0.4), 0.0)
    s.handle(sp, [(0.0, p0 + Vector((-0.1, -0.02, 0.0))), (0.12, p0 + Vector((-0.1, -0.02, 0.0))), (0.2, p0 + off), (0.27, up + off),
                  (t_land, p0 + Vector((0.03, 0, 0.06))), (0.5, p0 + Vector((-0.12, -0.04, 0.1))), (1.0, p0 + Vector((-0.12, -0.04, 0.1)))],
             side="R", back=None, both=False, under=0.0, lead=0.25)
    sp.rotation_mode = 'XYZ'
    _key(sp, "rotation_euler", [(0.0, (0, 0, 0)), (0.2, (0, 0, 0)), (0.27, (0, RAD(-50), 0)), (t_land, (0, RAD(-10), 0)), (1.0, (0, RAD(-10), 0))], s)
    FX.fire(base=(gx, gy, gz), w=0.32, h=0.5, smoke=1.2, seed=4.0,
            keys=[(0.0, 0.15), (t_land, 0.15), (t_land + 0.05, 1.0), (0.7, 0.8), (1.0, 0.5)], name="grill flare", brightness=12.0)
    s.flash(Vector((gx - 0.2, gy - 0.3, gz + 0.3)), t_land + 0.03, power=180.0, col=(1.0, 0.55, 0.25), dur=0.5, r=0.2, name="flare flash")
    s.debris(Vector((gx, gy, gz + 0.05)), 18, t_land + 0.02, _mat("spark", "#FFB040", emit=8.0), speed=1.0, size=(0.004, 0.009), seed=7, spread=0.5, up=1.4, ground_z=0.0)
    s.touch = ("grill:", "burger patty:", "spatula:", "debris:", "shrub:", "yard fence:", "wooden_picnic_table:", "plastic_monobloc_chair:", "back house:", "next house:")
    s.act([(0.02, "look", hero), (0.04, "face", "happy"), (t_land + 0.02, "face", "alarmed"), (0.62, "look", "lens"), (0.66, "face", "worried")])
    s.happens("at a sunny backyard barbecue he flips a burger on the kettle grill with his spatula and the grill flares up in a sheet of flame in front of him",
              [hero] + _meshes(sp), 0.12, 0.8, moves=[hero] + _meshes(sp))
    return s.done()


def shot2():
    """a summer back garden at noon: a stream of tiny ticks pours out of the long grass and across the pale stepping
    stones to his shoe; he winds up and swats down at them twice with a fly swatter and they scatter, and he stares
    at his ankle"""
    s = D.Shot(globals(), "summer_lawn_ankle_bites"); s.sky("day", sun_az=-100)
    s.hero(u=0.3, height=0.44, face_v=0.5, cam_h=0.7, yaw=26)
    FX.ground("lawn", area=(-16, 16, -6, 40), relief=0.02)
    rnd = random.Random(2)
    grass = _mat("long grass", "#6E8A3A", rough=0.7); seed_m = _mat("grass seed", "#B8A46A", rough=0.8)
    src = s.at(0.85, 2.8)
    for k in range(1600):        # the long grass the ticks come out of: the unmown edge of the garden, frame right
        u = rnd.uniform(0.62, 1.6); d = rnd.uniform(2.6, 8.0)
        p = s.at(u, d); h = rnd.uniform(0.25, 0.5)
        st = K.cyl("long grass", (p.x, p.y, h / 2), 0.003, h, grass, v=4); st.rotation_euler = (rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), 0)
        if k % 4 == 0: K.sph("long grass", (p.x + st.rotation_euler[1] * h * 0.5, p.y - st.rotation_euler[0] * h * 0.5, h), 0.008, seed_m, scale=(0.7, 0.7, 2.4), seg=6, ring=4)
    fence = FX.ph_mat("weathered_plank_siding", scale=1.2, tint="#B89A78", name="garden fence wood", bump=1.0)
    for k in range(18):
        p = s.at(-0.7 + 0.14 * k, 8.5); K.box("garden fence", (p.x, p.y, 0.5), (0.6, 0.04, 1.0), fence, bev=0.004)
    for k, (u, d, sc) in enumerate(((0.1, 10.5, 2.3), (0.55, 12.0, 2.6), (1.1, 10.0, 2.2), (-0.4, 9.5, 2.0), (0.85, 13.0, 2.5), (0.35, 9.8, 2.0), (1.4, 12.0, 2.4))):
        s.model("island_tree_01", at=tuple(s.at(u, d)), yaw=k * 60, scale=sc)
    for k, (u, d) in enumerate(((-0.15, 5.0), (0.2, 7.0), (-0.3, 3.2), (0.4, 7.8))):
        s.model("shrub_0%d" % (k % 3 + 1), at=tuple(s.at(u, d)), yaw=k * 60, scale=0.9)
    s.model("garden_gnome", at=tuple(s.at(0.06, 2.4)), yaw=30, scale=1.0)
    s.model("potted_plant_02", at=tuple(s.at(0.3, 5.5)), yaw=0, scale=1.2)
    FX.house("garden house", loc=tuple(s.at(0.0, 13.0)), yaw=8, seed=2, lit=())
    # the stepping stones from the long grass to his feet: pale, so the ticks on them read
    lp = s.hand_point("R", (0.55, 0.9, -0.45), 0.0)
    shoe = Vector((lp.x * 0.3, lp.y * 0.3, 0.0))
    near = Vector((lp.x + 0.18, lp.y + 0.05, 0.0))
    paver = _mat("stepping stone", "#B4AC9E", rough=0.9)
    for k in range(6):
        p = near.lerp(src, k / 5) + Vector((0.0, 0.0, 0.0))
        K.cyl("stepping stone", (p.x, p.y, 0.008), 0.15 + 0.01 * (k % 2), 0.016, paver, v=24, bev=0.004)
    ticks = []
    for k in range(80):
        r = random.Random(100 + k)
        a = Vector((src.x + r.uniform(-0.25, 0.25), src.y + r.uniform(-0.2, 0.2), 0.016))
        b = near + Vector((r.uniform(-0.12, 0.12), r.uniform(-0.1, 0.1), 0.016)) if k % 4 else shoe + Vector((r.uniform(-0.04, 0.04), r.uniform(-0.04, 0.04), r.uniform(0.0, 0.1)))
        mid = a.lerp(b, 0.5) + Vector((r.uniform(-0.1, 0.1), r.uniform(-0.1, 0.1), 0.0))
        yaw = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
        tk = tick(f"tick {k}", tuple(a), 0.032, adult=False, yaw=yaw)
        ts = r.uniform(0.0, 0.14); te = ts + r.uniform(0.28, 0.4)
        s.move(tk, [(0.0, tuple(a), (0, 0, yaw)), (ts, tuple(a), (0, 0, yaw)), ((ts + te) / 2, tuple(mid), (0, 0, yaw)), (te, tuple(b), (0, 0, yaw)), (1.0, tuple(b), (0, 0, yaw))], ease=False, by="self")
        ticks.append(tk)
    # the swatter: wind up, strike flat on the stone, up, strike (0.6, 0.76); the ticks under it fly
    sw = _E("swatter")
    K.cyl("swatter handle", (0, 0, 0.16), 0.006, 0.36, _mat("swatter handle", "#2F6FB0", rough=0.4), v=8, parent=sw)
    K.box("swatter mesh", (0, 0, 0.38), (0.12, 0.006, 0.12), _mat("swatter mesh", "#3A86D0", rough=0.5), bev=0.01, parent=sw)
    upk = s.hand_point("R", (0.45, 0.9, 0.15), 0.0); down = s.hand_point("R", (0.6, 0.95, -0.6), 0.0); rest = s.hand_point("R", (0.4, 0.85, -0.45), 0.0)
    strikes = (0.6, 0.76)
    s.handle(sw, [(0.0, rest), (0.46, rest), (0.54, upk), (strikes[0], down), (0.68, upk), (strikes[1], down), (0.86, rest), (1.0, rest)], side="R", back=None, both=False, under=0.0, lead=0.3)
    sw.rotation_mode = 'XYZ'
    def aim(h, p): return tuple((p - h).to_track_quat('Z', 'Y').to_euler())
    hit = near + Vector((0, 0, 0.03))
    ra = aim(rest, rest + Vector((0.05, 0, 1.0))); ua = aim(upk, upk + Vector((-0.3, 0.1, 1.0))); da = aim(down, hit)
    _key(sw, "rotation_euler", [(0.0, ra), (0.46, ra), (0.54, ua), (strikes[0], da), (0.68, ua), (strikes[1], da), (0.86, ra), (1.0, ra)], s)
    tm = _mat("tick body", "#7A4626", rough=0.45)
    for t in strikes:
        s.debris(near + Vector((0, 0, 0.02)), 16, t, tm, speed=0.9, size=(0.008, 0.014), seed=int(t * 100), spread=0.7, up=0.8, ground_z=0.0)
        s.shake(t, amp=0.008, dur=0.15)
    ankle = Vector((shoe.x, shoe.y, 0.1))
    s.touch = ("tick:", "long grass:", "swatter:", "debris:", "shrub:", "garden_gnome:", "garden fence:", "garden house:", "island_tree:", "potted_plant:", "stepping stone:")
    s.act([(0.02, "look", Vector((src.x, src.y, 0.0))), (0.04, "face", "surprised"), (0.3, "look", near), (0.32, "face", "alarmed"), (0.5, "face", "determined"),
           (0.86, "look", ankle), (0.88, "face", "worried")])
    s.happens("in a summer back garden a stream of tiny ticks pours out of the long grass across the stepping stones to his shoe; he swats down at them twice with a fly swatter and they scatter",
              ticks + _meshes(sw), 0.05, 0.9, moves=ticks + _meshes(sw))
    return s.done()


def shot3():
    """a campsite at night: a steak sizzles on a little grate over the campfire; he jabs the logs with a long poker, the
    fire roars up round the steak in a shower of sparks; then he doubles over, hand on his stomach, as the fire sinks
    to embers and only the lantern by the tent is left"""
    s = D.Shot(globals(), "night_campsite_campfire_tent"); s.sky("night", sun_az=-40)
    s.hero(u=0.24, height=0.4, face_v=0.5, cam_h=0.95, yaw=24)
    FX.ground("trail", area=(-16, 16, -6, 40), relief=0.04)
    pine = FX.ph_mat("leafy_grass", scale=0.5, tint="#4A6A40", name="pine needles", bump=2.0); bark = FX.ph_mat("brown_mud", scale=0.4, tint="#5A4030", name="pine bark", bump=1.5)
    rnd = random.Random(6)
    for k in range(26):
        p = s.at(rnd.uniform(-0.6, 1.6), rnd.uniform(5.0, 14.0)); h = rnd.uniform(2.0, 4.5)
        K.cyl("camp pine", (p.x, p.y, h * 0.3), h * 0.025, h * 0.6, bark, v=8)
        for z, r in ((0.45, 0.24), (0.65, 0.18), (0.85, 0.11)):
            bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=r * h, radius2=0.0, depth=h * 0.32, location=(p.x, p.y, h * z))
            o = bpy.context.active_object; o.name = "camp pine needles"; o.data.materials.append(pine)
    for k in range(9):
        p = s.at(-0.5 + 0.25 * k, 8.0 + (k % 3)); h = 6.5 + (k % 4) * 0.8
        K.cyl("camp pine", (p.x, p.y, h * 0.3), h * 0.02, h * 0.6, bark, v=8)
        for z, r in ((0.4, 0.2), (0.6, 0.15), (0.8, 0.1)):
            bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=r * h, radius2=0.0, depth=h * 0.3, location=(p.x, p.y, h * z))
            o = bpy.context.active_object; o.name = "camp pine needles"; o.data.materials.append(pine)
    s.glow(Vector(tuple(s.at(0.5, 7.0, 3.0))), power=2500, col=(0.55, 0.65, 1.0), r=2.0, name="moonlight on the pines")
    FX.rocks(n=24, area=(-3, 4, 0.8, 7), size=(0.08, 0.3), seed=4, tint="#7A746C")
    # the tent: an orange A-frame across the clearing, its door lit by the lantern
    tp = s.at(0.82, 3.6); canvas = _mat("tent canvas", "#D0702E", rough=0.75)
    w, h, ln = 0.9, 0.62, 1.2
    vs = [(-w / 2, -ln / 2, 0), (w / 2, -ln / 2, 0), (0, -ln / 2, h), (-w / 2, ln / 2, 0), (w / 2, ln / 2, 0), (0, ln / 2, h)]
    me = bpy.data.meshes.new("tent"); me.from_pydata(vs, [], [(0, 2, 5, 3), (1, 4, 5, 2), (0, 1, 2), (3, 5, 4)]); me.update()
    tent = bpy.data.objects.new("tent canvas", me); bpy.context.collection.objects.link(tent); me.materials.append(canvas)
    tent.location = (tp.x, tp.y, 0.0); tent.rotation_euler = (0, 0, RAD(-15))
    door = K.box("tent door", (tp.x + 0.08, tp.y - 0.62, 0.17), (0.3, 0.01, 0.3), _mat("tent door glow", "#FFB060", emit=1.5), bev=0.0); door.rotation_euler = (0, 0, RAD(-15))
    for k in range(3):
        K.cyl("tent guy rope", (tp.x - 0.6 + 0.6 * k, tp.y - 0.4, 0.15), 0.003, 0.4, _mat("rope", "#D8D0B8"), rot=(RAD(40), 0, 0), v=4)
    lan = s.at(0.66, 2.9)
    s.model("Lantern_01", at=tuple(lan), yaw=0, scale=1.0)
    s.glow(Vector((lan.x, lan.y - 0.15, 0.3)), power=40, col=(1.0, 0.78, 0.45), r=0.1, name="lantern light")
    s.model("barrel_03", at=tuple(s.at(1.0, 4.4)), yaw=30, scale=0.6)
    s.model("plastic_monobloc_chair_01", at=tuple(s.at(0.45, 3.2)), yaw=-40, scale=1.0)
    s.model("wooden_crate_01", at=tuple(s.at(0.05, 3.0)), yaw=15, scale=0.6)
    s.model("cardboard_box_01", at=tuple(s.at(0.9, 2.4)), yaw=-20, scale=0.7)
    logm2 = _mat("firewood", "#6A4A30", rough=0.85)
    for k in range(9):
        p = s.at(-0.05 + 0.04 * (k % 3), 2.2); K.cyl("firewood", (p.x + 0.02 * k, p.y, 0.03 + 0.05 * (k // 3)), 0.025, 0.4, logm2, rot=(RAD(90), 0, RAD(80)), v=10)
    # the campfire on the ground beside him: a low ring of stones, logs, a grate on the stones, the steak on the grate
    fc = s.hand_point("R", (0.6, 1.25, -0.3), 0.0); fx, fy = fc.x + 0.15, fc.y
    stone = FX.ph_mat("rock_face", scale=0.6, tint="#8A847C", name="pit stone", bump=1.4)
    for k in range(12):
        a = 2 * math.pi * k / 12
        K.sph("pit stone", (fx + 0.2 * math.cos(a), fy + 0.2 * math.sin(a), 0.03), 0.045, stone, scale=(1.2, 1.0, 0.8), seg=12, ring=8)
    logm = _mat("fire log", "#3A2618", rough=0.9)
    for k in range(4):
        K.cyl("fire log", (fx, fy, 0.04), 0.022, 0.3, logm, rot=(RAD(90), 0, RAD(45 * k)), v=10)
    steel = _mat("grate steel", "#3A3A3A", rough=0.4, metal=0.8)
    gz = 0.09
    for k in range(7):
        K.cyl("pit grate", (fx, fy - 0.12 + 0.04 * k, gz), 0.004, 0.36, steel, rot=(0, RAD(90), 0), v=6)
    stk = K.box("steak", (fx + 0.03, fy + 0.0, gz + 0.016), (0.16, 0.1, 0.022), FX.ph_mat("brown_mud", scale=0.1, tint="#7A2E1A", name="steak sear", bump=2.0), bev=0.012)
    t_jab, t_sick = 0.24, 0.52
    FX.fire(base=(fx, fy, 0.02), w=0.3, h=0.3, smoke=0.8, seed=5.0,
            keys=[(0.0, 0.45), (t_jab, 0.45), (t_jab + 0.05, 1.0), (0.48, 1.0), (0.72, 0.1), (1.0, 0.05)], name="campfire", brightness=12.0)
    s.glow(Vector((fx - 0.3, fy - 0.3, 0.3)), power=90, col=(1.0, 0.5, 0.2), keys=[(0.0, 0.45), (t_jab, 0.45), (t_jab + 0.05, 1.0), (0.48, 1.0), (0.72, 0.08), (1.0, 0.05)], r=0.2, name="campfire light")
    # the poker: wound back, jabbed into the logs under the grate, drawn out; then his hand goes to his stomach
    pk = _E("poker")
    L = 0.6
    K.cyl("poker rod", (L / 2, 0, 0), 0.006, L, _mat("poker iron", "#2A2626", rough=0.4, metal=0.8), rot=(0, RAD(90), 0), v=8, parent=pk)
    K.cyl("poker grip", (0.0, 0, 0), 0.012, 0.09, _mat("poker grip", "#5A3A22", rough=0.6), rot=(0, RAD(90), 0), v=10, parent=pk)
    pk.rotation_mode = 'XYZ'
    rest = s.hand_point("R", (0.45, 0.8, -0.35), 0.0)
    back = s.hand_point("R", (0.3, 0.8, -0.05), 0.0)
    jab = s.hand_point("R", (0.6, 0.95, -0.3), 0.0)
    s.handle(pk, [(0.0, rest), (0.1, rest), (0.18, back), (t_jab, jab), (0.32, back), (0.4, rest)], side="R", back=0.5, both=False, under=0.0, lead=0.3)
    def aim(h, tip):    # the rod's pitch down from his hand to a point
        v = tip - h; return (0, math.atan2(-v.z, math.hypot(v.x, v.y)), math.atan2(v.y, v.x))
    tip = Vector((fx - 0.04, fy, 0.05))
    _key(pk, "rotation_euler", [(0.0, aim(rest, tip + Vector((-0.2, 0, 0.1)))), (0.18, aim(back, tip + Vector((-0.1, 0, 0.2)))), (t_jab, aim(jab, tip)), (0.32, aim(back, tip + Vector((-0.1, 0, 0.2)))),
                                (0.4, aim(rest, tip + Vector((-0.2, 0, 0.1)))), (1.0, aim(rest, tip + Vector((-0.2, 0, 0.1))))], s)
    s.debris(Vector((fx, fy, 0.1)), 30, t_jab, _mat("ember", "#FF7A1A", emit=7.0), speed=1.4, size=(0.004, 0.01), seed=11, spread=0.6, up=1.6, ground_z=0.0)
    belly = s.hand_point("L", (0.35, -0.2, -0.3), 0.0)
    s.handle(_E("belly hand"), [(0.0, s.hand_point("L", (0.3, 0.6, -0.5), 0.0)), (t_sick - 0.04, s.hand_point("L", (0.3, 0.6, -0.5), 0.0)), (t_sick + 0.06, belly), (1.0, belly)],
             side="L", back=None, both=False, under=0.0, lead=0.3)
    s.touch = ("camp pine:", "camp pine needles:", "tent:", "Lantern:", "barrel:", "plastic_monobloc_chair:", "wooden_crate:", "cardboard_box:", "firewood:", "rope:", "rock:", "pit stone:", "fire log:", "pit grate:", "steak:", "campfire:", "poker:", "debris:", "belly hand:")
    s.act([(0.02, "look", stk), (0.04, "face", "happy"), (t_jab, "face", "determined"), (t_sick, "face", "sad"), (t_sick + 0.02, "look", Vector((fx, fy, 0.1))),
           (0.8, "look", "lens"), (0.82, "face", "worried")])
    s.happens("at a campsite at night he jabs the campfire under a steak on the grate with a long poker and the fire roars up round it in a shower of sparks; then he doubles over with his hand on his stomach, sick, as the fire sinks to embers",
              _meshes(pk) + [stk], 0.1, 0.9, moves=_meshes(pk))
    return s.done()


def shot4():
    """a potting bench under a porch light: a white tray of reddish specks; he swings a big magnifying glass in over it
    and, in the glass, one speck is a lone star tick, the white spot on her back, her legs reaching"""
    s = D.Shot(globals(), "naturalist_magnifier_bench"); s.sky("dusk", sun_az=-150)
    s.hero(u=0.26, height=0.42, face_v=0.48, cam_h=0.9, yaw=24)
    FX.ground("gravel", area=(-16, 16, -6, 40), relief=0.03)
    siding = FX.ph_mat("weathered_plank_siding", scale=1.0, tint="#C9C2B0", name="shed siding", bump=1.0)
    K.box("shed wall", tuple(s.at(0.6, 3.2, 1.5)), (4.6, 0.08, 3.0), siding, bev=0.01)
    wp = s.at(0.9, 3.12, 1.0)
    K.box("shed window", tuple(wp), (0.5, 0.02, 0.4), _mat("shed window glass", "#3A4A55", rough=0.08, metal=0.2), bev=0.0)
    trim = _mat("shed window trim", "#E8E2D4", rough=0.6)
    for dz in (-0.21, 0.21): K.box("shed window frame", (wp.x, wp.y - 0.02, wp.z + dz), (0.56, 0.03, 0.04), trim, bev=0.003)
    for dx in (-0.27, 0.0, 0.27): K.box("shed window frame", (wp.x + dx, wp.y - 0.02, wp.z), (0.03 if dx else 0.02, 0.03, 0.44), trim, bev=0.003)
    for k in range(5): K.box("shed shelf jar", (wp.x - 1.3 + 0.12 * k, wp.y - 0.08, 0.95), (0.06, 0.06, 0.1 + 0.03 * (k % 2)), _mat("jar glass", "#8FA89A", rough=0.2), bev=0.01)
    K.box("shed shelf", (wp.x - 1.06, wp.y - 0.08, 0.89), (0.8, 0.14, 0.02), trim, bev=0.003)
    s.glow(Vector(tuple(s.at(0.55, 2.6, 1.4))), power=40, col=(1.0, 0.85, 0.6), r=0.15, name="porch light")
    s.model("metal_toolbox", at=tuple(s.at(0.02, 2.6)), yaw=20, scale=1.0)
    s.model("potted_plant_01", at=tuple(s.at(0.95, 2.4)), yaw=0, scale=1.0)
    s.model("plastic_broom", at=tuple(s.at(0.12, 2.9)), yaw=60, scale=1.0)
    # the bench at hand height, the white tray on it, its specks; the magnifier swings in from his side over the tray
    bc = s.hand_point("R", (0.45, 1.1, -0.32), 0.0); bx, by, bz = bc.x + 0.12, bc.y + 0.04, bc.z
    wood = FX.ph_mat("weathered_planks", scale=0.6, tint="#9C7A56", name="bench wood", bump=1.0)
    K.box("potting bench top", (bx + 0.1, by + 0.05, bz - 0.03), (0.9, 0.42, 0.04), wood, bev=0.006)
    for dx in (-0.32, 0.52):
        for dy in (-0.16, 0.24): K.box("potting bench leg", (bx + dx, by + dy, (bz - 0.05) / 2), (0.04, 0.04, bz - 0.05), wood, bev=0.004)
    K.box("specimen tray", (bx, by, bz + 0.0), (0.26, 0.2, 0.012), _mat("tray white", "#F2F0EA", rough=0.4), bev=0.004)
    rnd = random.Random(14)
    sp = _mat("speck", "#7A4626", rough=0.5)
    for k in range(26):
        K.sph("speck", (bx + rnd.uniform(-0.11, 0.11), by + rnd.uniform(-0.08, 0.08), bz + 0.008), 0.004, sp, scale=(1.0, 0.8, 0.5), seg=8, ring=6)
    # the magnifier: a brass rim round a glass, on a handle; held upright facing the lens over the tray
    mg = _E("magnifier")
    brass = _mat("magnifier brass", "#B8923E", rough=0.3, metal=0.9)
    rim_r = 0.11
    bpy.ops.mesh.primitive_torus_add(major_radius=rim_r, minor_radius=0.009, major_segments=48, minor_segments=10, location=(0.22, 0.0, 0.0), rotation=(RAD(90), 0, 0))
    rim = bpy.context.active_object; rim.name = "magnifier rim"; rim.data.materials.append(brass); rim.parent = mg
    K.cyl("magnifier handle", (0.07, 0.0, -0.04), 0.012, 0.16, _mat("magnifier handle", "#2A1A10", rough=0.4), rot=(0, RAD(-64), 0), v=10).parent = mg
    centre = Vector((bx, by - 0.02, bz + 0.15))       # where the glass ends up: over the tray, facing us
    held = centre - Vector((0.22, 0.0, 0.0))
    rest = s.hand_point("R", (0.5, 0.75, -0.4), 0.0)
    t_in = 0.42
    s.handle(mg, [(0.0, rest), (0.14, rest), (0.28, held + Vector((-0.08, -0.06, 0.12))), (t_in, held), (1.0, held)], side="R", back=None, both=False, under=0.0, lead=0.3)
    # the tick seen in the glass: she grows out of a speck as the glass arrives and fills it
    cv = (s.C - centre); cv.z = 0; cv.normalize()
    big = tick("lone star tick", tuple(centre + cv * 0.02 - Vector((0, 0, 0.01))), 0.15, adult=True, yaw=0)
    big.rotation_mode = 'XYZ'; big.rotation_euler = (0, RAD(78), math.atan2(cv.y, cv.x))     # stood up in the glass, her back to the lens: the white spot faces us
    _key(big, "scale", [(0.0, (0.0001,) * 3), (t_in - 0.04, (0.0001,) * 3), (t_in + 0.1, (1.0,) * 3), (1.0, (1.06,) * 3)], s)
    for o in _tree(big): s._caused = getattr(s, "_caused", set()) | {o.name}
    s.touch = ("shed wall:", "shed window:", "shed shelf:", "jar:", "metal_toolbox:", "potted_plant:", "plastic_broom:", "potting bench:", "specimen tray:", "speck:", "magnifier:", "lone star tick:")
    s.act([(0.02, "look", Vector((bx, by, bz))), (0.04, "face", "worried"), (0.2, "face", "determined"), (t_in + 0.06, "look", centre), (t_in + 0.08, "face", "alarmed"),
           (0.8, "look", "lens"), (0.82, "face", "worried")])
    s.happens("at a potting bench he swings a big magnifying glass in over a tray of tiny reddish specks, and in the glass one of them is a lone star tick with the white spot on her back",
              _meshes(mg) + _meshes(big), 0.14, 0.9, moves=_meshes(mg))
    return s.done()


def shot5():
    """the patio at evening: a burger on a plate under a steel cover on the table; he lifts the cover off with both
    hands and a lone star tick sits on the bun; behind him a lawn chair lies knocked over"""
    s = D.Shot(globals(), "evening_patio_picnic_table"); s.sky("evening", sun_az=-160)
    s.hero(u=0.26, height=0.42, face_v=0.48, cam_h=0.9, yaw=24)
    FX.ground("gravel", area=(-16, 16, -6, 40), relief=0.02)
    deck = FX.ph_mat("wood_floor_deck", scale=0.8, tint="#8A6A4C", name="patio deck", bump=1.0)
    K.box("patio deck", tuple(s.at(0.5, 3.0, 0.02)), (5.0, 5.0, 0.04), deck, bev=0.0)
    FX.house("patio house", loc=tuple(s.at(0.5, 7.5)), yaw=-4, seed=11, lit=(0, 1))
    for k, (u, d) in enumerate(((1.15, 4.5), (-0.2, 4.0))):
        p = s.at(u, d); K.cyl("string light pole", (p.x, p.y, 0.8), 0.015, 1.6, _mat("pole wood", "#4A3626", rough=0.8), v=8)
    a, b = s.at(1.15, 4.5, 1.55), s.at(-0.2, 4.0, 1.55)
    bulb = _mat("string bulb", "#FFD9A0", emit=6.0)
    for k in range(12):
        p = a.lerp(b, k / 11); p.z -= 0.18 * math.sin(math.pi * k / 11)
        K.sph("string bulb", tuple(p), 0.02, bulb, seg=10, ring=6)
    s.glow(Vector(tuple(a.lerp(b, 0.5))) - Vector((0, 0, 0.3)), power=60, col=(1.0, 0.8, 0.55), r=0.6, name="string lights")
    ch = s.model("plastic_monobloc_chair_01", at=tuple(s.at(0.95, 3.0)), yaw=40, scale=1.0)
    ch.rotation_euler = (RAD(88), 0, RAD(40))          # knocked over on its back
    s.model("potted_plant_02", at=tuple(s.at(0.02, 3.4)), yaw=0, scale=1.0)
    # the table at hand height, a plate, the burger, the steel cover over it
    tc = s.hand_point("R", (0.45, 1.1, -0.32), 0.0); tx, ty, tz = tc.x + 0.12, tc.y + 0.04, tc.z
    wood = FX.ph_mat("weathered_planks", scale=0.6, tint="#8A6448", name="table wood", bump=1.0)
    K.box("patio table top", (tx + 0.1, ty + 0.1, tz - 0.05), (0.8, 0.5, 0.04), wood, bev=0.006)
    for dx in (-0.25, 0.45):
        for dy in (-0.1, 0.3): K.box("patio table leg", (tx + dx, ty + dy, (tz - 0.07) / 2), (0.04, 0.04, tz - 0.07), wood, bev=0.004)
    K.cyl("plate", (tx, ty, tz - 0.022), 0.1, 0.008, _mat("plate white", "#F4F2EC", rough=0.3), v=32)
    bun = _mat("bun", "#C98A3E", rough=0.55)
    K.cyl("burger bun base", (tx, ty, tz - 0.008), 0.06, 0.02, bun, v=24, bev=0.006)
    patty("burger patty", (tx, ty, tz + 0.01), 0.064)
    K.cyl("burger lettuce", (tx, ty, tz + 0.022), 0.066, 0.006, _mat("lettuce", "#6EA83A", rough=0.6), v=24)
    K.sph("burger bun top", (tx, ty, tz + 0.026), 0.062, bun, scale=(1, 1, 0.55), seg=24, ring=12)
    cv = (s.C - Vector((tx, ty, tz))); cv.z = 0; cv.normalize()
    bt = tick("lone star tick on the bun", (tx + cv.x * 0.02, ty + cv.y * 0.02, tz + 0.056), 0.075, adult=True, yaw=0)
    bt.rotation_mode = 'XYZ'; bt.rotation_euler = (0, RAD(-25), math.atan2(cv.y, cv.x) + RAD(180))   # head away, her back tipped up to the lens
    cover = _E("cover")
    dome = K.sph("cover dome", (0, 0, 0.0), 0.12, _mat("cover steel", "#C4C8CC", rough=0.18, metal=1.0), scale=(1, 1, 0.8), seg=32, ring=16)
    dome.parent = cover
    K.sph("cover knob", (0, 0, 0.1), 0.014, _mat("cover knob", "#2A2A2A", rough=0.4), seg=12, ring=8).parent = cover
    away = Vector((-cv.x, -cv.y, 0.0))
    c0 = Vector((tx, ty, tz - 0.018)); c1 = c0 + away * 0.1 + Vector((0, 0, 0.24))
    t_lift = 0.3
    s.handle(cover, [(0.0, c0), (0.12, c0), (t_lift, c0 + Vector((0, 0, 0.1))), (0.45, c1), (1.0, c1)], side="R", back=None, both=True, under=0.0, lead=0.3)
    s.touch = ("patio deck:", "patio house:", "string light pole:", "string bulb:", "plastic_monobloc_chair:", "potted_plant:", "patio table:", "plate:", "burger:",
               "lone star tick on the bun:", "cover:")
    s.act([(0.02, "look", c0), (0.04, "face", "happy"), (t_lift + 0.04, "look", Vector((tx, ty, tz + 0.05))), (t_lift + 0.06, "face", "alarmed"),
           (0.72, "look", "lens"), (0.74, "face", "sad")])
    s.happens("on the patio at evening he lifts a steel cover off a burger with both hands and a lone star tick sits on the bun; behind him a lawn chair lies knocked over",
              _meshes(cover), 0.12, 0.6, moves=_meshes(cover))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
