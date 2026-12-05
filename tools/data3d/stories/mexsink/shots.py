"""why Mexico City is sinking (NASA JPL, April 29, 2026: NISAR measured parts of the city dropping more than half an
inch a month, about 14 inches a year in places, because groundwater pumped out of the ancient lakebed under it lets
the lakebed compact): a daily-pipeline GROUNDED explainer staged with store/director.py. Five beats, five built
places, one locked lens each: on a sunny plaza the paving round the golden Angel of Independence sinks away and new
steps come up out of the ground under its column; at night at a Metro entrance the street splits in front of him and
the far side drops a foot below a painted line of where it was; in a lamplit stone vault he works a well pump and the
water level in the glass column of grey lakebed beside him falls with every stroke; at dusk in a work yard he pulls
the lever of a press and a soaked block of lakebed squeezes flat, water running out of it; at noon on a street of
painted houses he fills a glass at a street tap and the far side of the street sinks with the Angel behind it."""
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


def _glow(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*col, 1); e.inputs["Strength"].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], o.inputs[0])
    return m, e


def alpha(m, a):
    try:
        bs = m.node_tree.nodes.get("Principled BSDF"); bs.inputs["Alpha"].default_value = a; m.blend_method = 'BLEND'
    except Exception:
        pass
    return m


def water_mat(name="clear water"):
    return alpha(_mat(name, "#5FB4E0", rough=0.05, emit=0.1), 0.75)


def gold():
    return _mat("angel gold", "#E2B43C", rough=0.22, metal=1.0)


def angel_column(name, base, h=2.6, r=0.14, fs=1.0):
    """the Angel of Independence at the shorts' scale: a pale stone column with gold bands, a gold capital and the
    gold winged figure on top (fs: the figure's scale), built at absolute positions round base (the column's foot)"""
    B = Vector(base); stone_m = FX.ph_mat("white_plaster_02", scale=0.5, tint="#E8E2D6", name="angel column stone", bump=0.8)
    K.cyl(name + " shaft", tuple(B + Vector((0, 0, h / 2))), r, h, stone_m, v=32)
    g = gold()
    for z in (0.35, 0.9, 1.6):
        K.cyl(name + " band", tuple(B + Vector((0, 0, z * h / 1.6 * 0.95))), r * 1.08, 0.05 * fs, g, v=32)
    K.cyl(name + " capital", tuple(B + Vector((0, 0, h + 0.05 * fs))), r * 1.5, 0.1 * fs, g, v=32)
    T = B + Vector((0, 0, h + 0.1 * fs)); F = lambda x, y, z: tuple(T + Vector((x, y, z)) * fs)
    K.capsule(name + " figure body", F(0, 0, 0.05), F(0, 0, 0.42), 0.06 * fs, g, seg=16)
    K.sph(name + " figure head", F(0, 0, 0.5), 0.05 * fs, g, seg=16, ring=10)
    for sd in (-1, 1):
        w = K.sph(name + " figure wing", F(sd * 0.16, 0.03, 0.4), 0.16 * fs, g, scale=(1.0, 0.12, 0.5), seg=16, ring=10)
        w.rotation_euler = (0, sd * RAD(-35), 0)
    K.capsule(name + " figure arm", F(0.03, 0, 0.36), F(0.12, -0.02, 0.62), 0.018 * fs, g, seg=10)
    K.cyl(name + " wreath", F(0.13, -0.02, 0.66), 0.05 * fs, 0.012 * fs, g, v=20)


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """a sunny plaza: he stands at the front of the paving facing us; behind him the golden Angel stands on its column
    and the square of paving round its base sinks away in two jolts, dust at its edges, and new steps come up out of
    the ground under the column's base"""
    s = D.Shot(globals(), "sunny_plaza_golden_angel_steps"); s.sky("day", sun_az=-130)
    s.hero(u=0.3, height=0.3, face_v=0.44, cam_h=0.85, yaw=25)
    c = s.at(0.64, 3.4); cx, cy = c.x, c.y
    pave = FX.ph_mat("brick_floor", scale=0.5, tint="#D8CDBE", name="plaza paving", bump=0.8)
    H = 2.2; th = 0.9; X0, X1, Y0, Y1 = -9.0, 9.0, -3.0, 16.0
    a0, a1, b0, b1 = cx - H / 2, cx + H / 2, cy - H / 2, cy + H / 2
    for n, (xa, xb, ya, yb) in (("l", (X0, a0, Y0, Y1)), ("r", (a1, X1, Y0, Y1)), ("f", (a0, a1, Y0, b0)), ("b", (a0, a1, b1, Y1))):
        K.box(f"plaza paving {n}", ((xa + xb) / 2, (ya + yb) / 2, -th / 2), (xb - xa, yb - ya, th), pave, bev=0.0)
    sink = K.box("sinking paving", (cx, cy, -th / 2), (H - 0.01, H - 0.01, th), FX.ph_mat("brick_floor", scale=0.5, tint="#CFC2B0", name="sinking paving stone", bump=0.8), bev=0.0)
    step_m = FX.ph_mat("white_plaster_02", scale=0.6, tint="#DDD5C6", name="angel step stone", bump=0.6)
    K.box("angel plinth", (cx, cy, 0.18), (0.8, 0.8, 0.36), step_m, bev=0.01)
    steps = []
    for k in range(4):
        w = 0.8 + 0.22 * (k + 1)
        zt = -0.15 * k
        steps.append(K.box(f"angel step {k}", (cx, cy, (zt - 1.1) / 2), (w, w, zt + 1.1), step_m, bev=0.006))
    angel_column("angel", (cx, cy, 0.36), h=1.55, r=0.12)
    drop = [(0.0, 0.0), (0.2, 0.0), (0.26, 0.28), (0.5, 0.28), (0.56, 0.6), (1.0, 0.6)]
    s.move(sink, [(t, (cx, cy, -th / 2 - z), None) for t, z in drop], ease=True, by="machine")
    for t in (0.2, 0.5):
        for (dx, dy) in ((-H / 2, 0), (H / 2, 0), (0, -H / 2)):
            s.dust(Vector((cx + dx, cy + dy, 0.02)), t, w=0.5, h=0.35, dur=1.0, col=(0.82, 0.78, 0.7), dens=0.8, seed=float(t * 10 + dx))
        s.shake(t + 0.04, amp=0.02, dur=0.4)
    for k, (u, dpt) in enumerate(((0.05, 6.5), (0.95, 6.0), (0.2, 9.5), (0.85, 10.5))): s.model("street_lamp_01", at=tuple(s.at(u, dpt)), yaw=180)
    for k, (x, y, st, wall) in enumerate(((-6.0, 13.0, 3, "#E8C9A0"), (-2.0, 14.0, 4, "#D9D2C4"), (2.5, 14.5, 4, "#E7B9A4"), (6.5, 13.0, 3, "#CFD8DC"))):
        s.kit("house", loc=(x, y, 0), yaw=RAD(0), seed=21 + k, storeys=st, wall=wall, weather=0.1)
    for k, (u, dpt) in enumerate(((0.0, 3.2), (1.0, 3.0), (0.12, 7.5), (0.9, 8.0))): s.model("island_tree_01", at=tuple(s.at(u, dpt)), yaw=40 * k, scale=0.5)
    s.model("planter_box_01", at=tuple(s.at(0.85, 2.0)), yaw=20)
    s.touch = ("sinking paving:angel step", "sinking paving:angel plinth", "sinking paving:plaza paving")
    s.act([(0.02, "look", "lens"), (0.04, "face", "neutral"), (0.18, "look", steps[0]), (0.22, "face", "surprised"), (0.52, "face", "alarmed"),
           (0.7, "look", "lens"), (0.74, "face", "worried")])
    s.happens("on a sunny plaza the square of paving round the golden Angel's column sinks away in two jolts and new steps come up out of the ground under its base", [sink] + steps, 0.2, 0.62, moves=[sink])
    return s.done()


def shot2():
    """night at a Metro entrance: the street in front of him splits along a jagged crack and the far side drops a foot,
    the entrance's orange canopy and a lamp post tilting with it; a yellow line painted on the near wall stays where
    the street used to be"""
    s = D.Shot(globals(), "night_street_metro_crack"); s.sky("night", sun_az=-60)
    s.hero(u=0.3, height=0.32, face_v=0.46, cam_h=0.9, yaw=25)
    asphalt = FX.ph_mat("worn_asphalt", scale=0.5, tint="#5A5A5C", name="street asphalt", bump=1.0)
    walk = FX.ph_mat("brick_floor", scale=0.35, tint="#A8A096", name="sidewalk", bump=1.0)
    K.box("sidewalk", (0.0, 0.0, -0.1), (14.0, 1.8, 0.2), walk, bev=0.0)
    yc = 1.2                                              # the crack, a jagged line across the street in front of him
    K.box("near street", (0.0, (0.9 + yc) / 2, -0.12), (14.0, yc - 0.9, 0.24), asphalt, bev=0.0)
    far = _E("far street root", loc=(0.0, yc, 0.0))
    K.box("far street", (0.0, yc + 4.0, -0.35), (14.0, 8.0, 0.7), asphalt, bev=0.0, parent=far)
    paint = _mat("lane paint", "#E8E2C8", rough=0.6)
    for k in range(6): K.box("lane dash", (-4.5 + 1.8 * k, yc + 2.6, 0.002), (0.8, 0.08, 0.004), paint, bev=0.0, parent=far)
    car = s.model("covered_car", at=(s.at(0.15, 5.0).x, yc + 3.8, 0.0), yaw=90); car.parent = far; car.location = car.location - Vector((0, yc, 0))
    bar = s.model("concrete_road_barrier", at=(s.at(0.9, 4.0).x, yc + 0.6, 0.0), yaw=0); bar.parent = far; bar.location = bar.location - Vector((0, yc, 0))
    rnd = random.Random(3)
    for k in range(14):                                    # the broken lip: chunks along the edge
        x = -4.0 + 0.6 * k + rnd.uniform(-0.1, 0.1)
        K.box("street lip chunk", (x, yc + rnd.uniform(0.02, 0.12), -0.06), (rnd.uniform(0.25, 0.5), rnd.uniform(0.1, 0.2), 0.12), asphalt, bev=0.01, parent=far).rotation_euler = (0, 0, rnd.uniform(-0.3, 0.3))
    # the Metro entrance across the street: rails round a stair hole and an orange canopy on posts, a lit glow
    mx, my = s.at(0.7, 3.4).x, yc + 1.75
    rail = _mat("metro rail", "#2E3133", rough=0.4, metal=0.7); orange = _mat("metro orange", "#E8701E", rough=0.4, emit=0.4)
    for (dx, dy) in ((-0.6, -0.5), (0.6, -0.5), (-0.6, 0.6), (0.6, 0.6)): K.cyl("metro post", (mx + dx, my + dy, 0.55), 0.025, 1.1, rail, v=12, parent=far)
    K.box("metro canopy", (mx, my, 1.12), (1.4, 1.3, 0.06), orange, bev=0.01, parent=far)
    K.box("metro rail side", (mx - 0.6, my, 0.4), (0.03, 1.1, 0.03), rail, bev=0.0, parent=far)
    K.box("metro rail side", (mx + 0.6, my, 0.4), (0.03, 1.1, 0.03), rail, bev=0.0, parent=far)
    K.box("metro stair hole", (mx, my, 0.002), (1.1, 1.0, 0.01), _mat("metro stair dark", "#101010", rough=0.9), bev=0.0, parent=far)
    s.glow(Vector((mx, my, 0.9)), power=120, col=(1.0, 0.65, 0.3), r=0.3, name="metro canopy light")
    for k, (x, wall) in enumerate(((-5.0, "#C9B79C"), (-1.8, "#B7C6CC"), (1.6, "#D7B8A8"), (4.8, "#C2C9B3"))):
        h = s.kit("house", loc=(x, yc + 7.5, 0), yaw=0.0, seed=41 + k, storeys=3, wall=wall, lit=(0, 2, 4), weather=0.2)
        h["root"].parent = far; h["root"].location = Vector((x, 7.5, 0))
    lamp_far = s.model("street_lamp_01", at=(s.at(0.35, 3.2).x, yc + 0.8, 0), yaw=180); lamp_far.parent = far; lamp_far.location = lamp_far.location - Vector((0, yc, 0))
    s.glow(Vector((s.at(0.35, 3.2).x, yc + 0.8, 1.8)), power=80, col=(1.0, 0.85, 0.6), r=0.2, name="lamp glow")
    # the near wall at frame left, with the old street level painted on it as a bright yellow line
    s.glow(Vector((0.6, -0.9, 1.3)), power=260, col=(1.0, 0.86, 0.65), r=0.4, name="key on him")
    s.glow(Vector((0.4, yc + 1.0, 1.2)), power=220, col=(0.85, 0.9, 1.0), r=0.6, name="street fill")
    # the near curb's edge is painted yellow: the line the far side used to be level with
    K.box("old street level line", (0.0, yc - 0.03, 0.002), (14.0, 0.06, 0.006), _mat("old level paint", "#F2D21E", rough=0.5, emit=0.8), bev=0.0)
    s.model("fire_hydrant", at=(0.9, 0.5, 0.0), yaw=30)
    s.model("metal_trash_can", at=tuple(s.at(0.96, 1.9)), yaw=10)
    s.model("cardboard_box_01", at=tuple(s.at(0.86, 1.6)), yaw=25, scale=0.8)
    s.model("cement_bag", at=tuple(s.at(0.04, 1.7)), yaw=-20)
    K.cyl("manhole cover", tuple(s.at(0.62, 2.1) + Vector((0, 0, 0.002))), 0.22, 0.006, _mat("manhole iron", "#2C2C2E", rough=0.5, metal=0.7), v=32)
    rnd2 = random.Random(9); leaf = _mat("dry leaf", "#8A6A3A", rough=0.9)
    for k in range(30):
        p = s.at(rnd2.uniform(0.0, 1.0), rnd2.uniform(1.0, 2.6)); K.box("leaf litter", (p.x, p.y, 0.003), (0.03, 0.02, 0.003), leaf, bev=0.0).rotation_euler = (0, 0, rnd2.uniform(0, 3))
    tc = 0.3; td = 0.62
    s.move(far, [(0.0, (0.0, yc, 0.0), (0, 0, 0)), (tc, (0.0, yc, 0.0), (0, 0, 0)), (tc + 0.05, (0.0, yc + 0.02, -0.12), (-2.0, 0, 0)), (td - 0.02, (0.0, yc + 0.02, -0.12), (-2.0, 0, 0)),
                (td + 0.04, (0.0, yc + 0.06, -0.42), (-4.0, 0, 0.8)), (1.0, (0.0, yc + 0.06, -0.42), (-4.0, 0, 0.8))], ease=True, by="machine")
    grit = _mat("asphalt grit", "#3E3E40", rough=0.95)
    for t in (tc, td):
        s.debris(Vector((0.6, yc, 0.0)), 16, t, grit, speed=1.2, size=(0.015, 0.04), seed=int(t * 100), spread=1.2, up=0.6, ground_z=-0.1)
        s.dust(Vector((0.3, yc, 0.0)), t, w=1.6, h=0.4, dur=1.2, col=(0.55, 0.52, 0.5), dens=1.0, seed=t)
        s.shake(t + 0.02, amp=0.03, dur=0.5)
    s.touch = ("far street:near street", "street lip chunk:near street", "far street:sidewalk", "house:far street")
    s.act([(0.02, "look", "lens"), (0.04, "face", "neutral"), (tc, "look", far), (tc + 0.02, "face", "alarmed"), (tc + 0.06, "step", (0.0, -0.18)),
           (td + 0.02, "face", "surprised"), (0.8, "look", "lens"), (0.84, "face", "worried")])
    s.happens("at night at a Metro entrance the street in front of him splits along a jagged crack and the far side drops a foot in two jolts, the orange canopy and a lamp post tilting with it, below a yellow line painted where the street used to be", _meshes_of([far]), tc, 0.75, moves=[far])
    return s.done()


def shot3():
    """a lamplit stone vault: he works the lever of an old iron well pump; water gushes from its spout into a trough
    with every stroke, and in the tall glass column of grey lakebed beside him the water in the ground falls"""
    s = D.Shot(globals(), "lamplit_well_pump_vault")
    s.room(floor="brick_floor", wall="red_brick_03", tint="#B89A82", w=(-1.8, 2.8), d=(-3.6, 2.2), h=1.9, window=None, sun_az=-140, lamp=200.0)
    s.hero(u=0.26, height=0.36, face_v=0.5, cam_h=1.0, yaw=30)
    iron = _mat("pump iron", "#2F3336", rough=0.45, metal=0.7)
    kp = s.hand_point("R", (0.5, 0.75, -0.15), 0.0)
    knob = K.box("pump handle grip", (kp.x, kp.y, kp.z - 0.03), (0.05, 0.05, 0.05), _mat("pump grip red", "#B8281C", rough=0.4), bev=0.01)
    px, py = kp.x + 0.25, kp.y + 0.1
    K.cyl("pump body", (px, py, 0.32), 0.07, 0.64, iron, v=24)
    K.cyl("pump cap", (px, py, 0.66), 0.09, 0.05, iron, v=24)
    K.cyl("pump spout", (px + 0.1, py, 0.52), 0.025, 0.2, iron, rot=(0, RAD(90), 0), v=12)
    K.box("pump lever", ((kp.x + px) / 2, (kp.y + py) / 2, kp.z - 0.02), (abs(px - kp.x) + 0.02, 0.025, 0.025), iron, bev=0.004)
    stone = FX.ph_mat("gray_rocks", scale=0.5, tint="#8A8478", name="trough stone", bump=1.0)
    tx = px + 0.3
    K.box("trough", (tx, py, 0.1), (0.5, 0.3, 0.2), stone, bev=0.01)
    fill = K.box("trough water", (tx, py, 0.06), (0.44, 0.24, 0.04), water_mat("trough water"), bev=0.0)
    stream = K.cyl("pump water stream", (px + 0.2, py, 0.36), 0.018, 0.3, water_mat("pump stream"), v=12); stream.scale = (1, 1, 0.0)
    presses = [0.14, 0.3, 0.46, 0.62]
    s.press(knob, presses, side="R", depth=0.06, dur=0.06, lift=0.05, back=None, lead=0.6)
    for k, t in enumerate(presses):
        for tt, w in ((t, 0.0), (t + 0.03, 1.0), (t + 0.1, 1.0), (t + 0.14, 0.0)):
            stream.scale = (1, 1, w); stream.keyframe_insert("scale", frame=int(s.T(tt) * D.FPS) + 1)
    for tt, z, h in ((0.0, 0.03, 0.02), (presses[0], 0.03, 0.02), (0.75, 0.1, 0.16), (1.0, 0.1, 0.16)):
        fill.scale = (1, 1, h / 0.04); fill.location = (tx, py, z); fr = int(s.T(tt) * D.FPS) + 1
        fill.keyframe_insert("scale", frame=fr); fill.keyframe_insert("location", frame=fr)
    s._caused = getattr(s, "_caused", set()) | {stream.name, fill.name}
    # the ground he is pumping: a tall glass column of grey lakebed, soaked blue to near the top, the blue falling
    gx, gy = s.at(0.78, 2.2).x, s.at(0.78, 2.2).y + 0.3
    K.cyl("lakebed column glass", (gx, gy, 0.75), 0.24, 1.5, alpha(_mat("column glass", "#DDEEF4", rough=0.05), 0.08), v=40)
    K.cyl("lakebed column cap", (gx, gy, 1.51), 0.26, 0.04, iron, v=40); K.cyl("lakebed column foot", (gx, gy, 0.02), 0.27, 0.04, iron, v=40)
    soil = _mat("lakebed grey", "#57534C", rough=0.9)
    K.cyl("lakebed column soil", (gx, gy, 0.7), 0.225, 1.36, soil, v=40)
    wet_m, _ = _glow("lakebed water", (0.08, 0.35, 0.95), 2.2)
    wet = K.cyl("lakebed water band", (gx, gy, 0.7), 0.228, 1.3, wet_m, v=40)
    lv = [(0.0, 1.3), (presses[0], 1.3)] + [(t + 0.06, 1.3 - 0.26 * (k + 1)) for k, t in enumerate(presses)] + [(1.0, 1.3 - 0.26 * len(presses))]
    for tt, h in lv:
        wet.scale = (1, 1, h / 1.3); wet.location = (gx, gy, 0.04 + h / 2); fr = int(s.T(tt) * D.FPS) + 1
        wet.keyframe_insert("scale", frame=fr); wet.keyframe_insert("location", frame=fr)
    s._caused = getattr(s, "_caused", set()) | {wet.name}
    pipe = _mat("feed pipe", "#4A5054", rough=0.4, metal=0.7)
    K.cyl("feed pipe", ((px + gx) / 2, (py + gy) / 2 + 0.05, 0.05), 0.03, (Vector((gx, gy)) - Vector((px, py))).length, pipe, rot=(RAD(90), 0, math.atan2(-(gx - px), gy - py)), v=12)
    s.model("Lantern_01", at=(tx + 0.1, py + 0.35, 0.0), yaw=20)
    s.model("barrel_03", at=(-1.2, 1.4, 0.0), yaw=30)
    s.model("wooden_crate_01", at=(gx + 0.5, gy + 0.6, 0.0), yaw=15)
    s.glow(Vector((gx - 0.3, gy - 0.5, 1.0)), power=40, col=(0.5, 0.75, 1.0), r=0.3, name="column light")
    s.touch = ("pump water stream:trough", "trough water:trough", "lakebed column:lakebed", "lakebed water band:lakebed", "feed pipe:", "pump lever:pump", "pump handle grip:pump lever")
    s.act([(0.02, "look", knob), (0.04, "face", "determined"), (0.4, "look", wet), (0.46, "face", "surprised"), (0.8, "look", "lens"), (0.84, "face", "worried")])
    s.happens("in a lamplit stone vault he works the lever of an iron well pump; water gushes from the spout into a trough with every stroke, and in the glass column of grey lakebed beside him the blue water in the ground falls", [knob, stream, fill, wet], presses[0], 0.85, moves=[knob, wet, fill])
    return s.done()


def shot4():
    """dusk in a work yard: he hauls down the long lever of a heavy press; the steel plate comes down on a soaked
    block of grey lakebed, the block squeezes flat like a wrung sponge and water runs out of it across the tray"""
    s = D.Shot(globals(), "dusk_yard_soil_press"); s.sky("sunset", sun_az=150)
    s.hero(u=0.24, height=0.32, face_v=0.46, cam_h=1.05, yaw=30)
    FX.ground("gravel", area=(-14, 14, -6, 26), relief=0.02)
    steel = _mat("press steel", "#5C6268", rough=0.35, metal=0.85); red = _mat("press red", "#B02A1E", rough=0.4)
    c = s.at(0.66, 2.3); cx, cy = c.x, c.y
    K.box("press tray", (cx, cy, 0.04), (1.2, 0.9, 0.08), steel, bev=0.01)
    K.box("press tray water", (cx, cy, 0.081), (1.1, 0.8, 0.002), water_mat("tray water"), bev=0.0)
    puddle = K.cyl("press puddle", (cx, cy, 0.083), 0.3, 0.003, water_mat("puddle water"), v=40); puddle.scale = (0.0, 0.0, 1.0)
    for dx in (-0.55, 0.55): K.box("press post", (cx + dx, cy, 0.8), (0.1, 0.1, 1.6), red, bev=0.01)
    K.box("press beam", (cx, cy, 1.62), (1.3, 0.14, 0.14), red, bev=0.01)
    mud = FX.ph_mat("brown_mud", scale=0.4, tint="#6E6A62", name="soaked lakebed", bump=1.4, rough=0.25)
    dark = FX.ph_mat("brown_mud", scale=0.4, tint="#4E4A44", name="soaked lakebed dark", bump=1.4, rough=0.2)
    blk = _E("lakebed block", loc=(cx, cy, 0.08))
    H0 = 0.7
    for k in range(5):
        K.box("lakebed layer", (cx, cy, 0.08 + H0 * (k + 0.5) / 5), (0.8, 0.6, H0 / 5 - 0.004), mud if k % 2 == 0 else dark, bev=0.01, parent=blk)
    plate = _E("press plate", loc=(cx, cy, 0.08 + H0 + 0.05))
    K.box("press plate steel", (cx, cy, 0.08 + H0 + 0.05), (0.95, 0.75, 0.08), steel, bev=0.01, parent=plate)
    K.cyl("press screw", (cx, cy, 0.08 + H0 + 0.45), 0.04, 0.8, steel, v=16, parent=plate)
    # the lever: a long red bar from a pivot on the near post to his hand; it goes down as he hauls it
    P = Vector((cx - 0.65, cy - 0.2, 1.0))
    up_h = s.hand_point("R", (0.45, 0.8, 0.3), 0.0); dn_h = s.hand_point("R", (0.55, 0.8, -0.25), 0.0)
    grip = _E("press lever grip", loc=tuple(up_h))
    K.cyl("press lever handle", tuple(up_h), 0.022, 0.12, _mat("lever grip black", "#1A1A1A", rough=0.6), rot=(RAD(90), 0, 0), v=12, parent=grip)
    t0, t1 = 0.18, 0.5
    keys = [(0.0, up_h), (t0, up_h)]
    for i in range(1, 7):
        u = i / 6; keys.append((t0 + (t1 - t0) * u, up_h.lerp(dn_h, u)))
    keys.append((1.0, dn_h))
    s.handle(grip, [(t, Vector(p)) for t, p in keys], side="R", back=None, under=0.0, both=False, lead=0.6)
    bar = K.cyl("press lever bar", (0, 0, 0), 0.02, 1.0, red, v=12)
    s._caused = getattr(s, "_caused", set()) | {bar.name}
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); bpy.context.view_layer.update(); g = grip.matrix_world.translation
        v = g - P; bar.location = (P + g) / 2; bar.scale = (1, 1, v.length); bar.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
        bar.keyframe_insert("location", frame=f); bar.keyframe_insert("scale", frame=f); bar.keyframe_insert("rotation_euler", frame=f)
    s.sc.frame_set(1)
    K.cyl("press pivot", tuple(P), 0.05, 0.12, steel, rot=(RAD(90), 0, 0), v=16)
    sq = 0.42                                   # it squeezes to 58% of its height
    for tt, k in ((0.0, 1.0), (t0, 1.0), (t1, 1.0 - sq), (1.0, 1.0 - sq)):
        blk.scale = (1.0 + 0.08 * (1 - k), 1.0 + 0.08 * (1 - k), k); fr = int(s.T(tt) * D.FPS) + 1
        blk.keyframe_insert("scale", frame=fr)
        plate.location = (cx, cy, 0.08 + H0 * k + 0.05); plate.keyframe_insert("location", frame=fr)
    for tt, w in ((0.0, 0.0), (t0 + 0.05, 0.0), (t1 + 0.1, 1.0), (1.0, 1.15)):
        puddle.scale = (w * 2.0, w * 1.6, 1.0); puddle.keyframe_insert("scale", frame=int(s.T(tt) * D.FPS) + 1)
    s._caused = getattr(s, "_caused", set()) | {blk.name, plate.name, puddle.name}
    wm = water_mat("squeezed water")
    for k, t in enumerate((t0 + 0.08, t0 + 0.16, t0 + 0.24)):
        for sd in (-1, 1):
            s.debris(Vector((cx + sd * 0.42, cy - 0.2, 0.08 + H0 * 0.4)), 10, t, wm, speed=0.9, size=(0.012, 0.03), seed=10 * k + sd + 5, spread=0.5, up=0.2, ground_z=0.08)
    for k, (u, dpt) in enumerate(((0.05, 5.0), (0.95, 5.5))): s.model("flood_lights", at=tuple(s.at(u, dpt)), yaw=180)
    s.model("cement_bag", at=tuple(s.at(0.95, 1.6)), yaw=30); s.model("wooden_crate_01", at=tuple(s.at(1.0, 3.2)), yaw=10)
    s.model("ladder_sectioned_01", at=tuple(s.at(0.3, 4.5)), yaw=180)
    for k, (x, y) in enumerate(((-5, 9), (-1, 10), (3, 11), (7, 9))):
        s.kit("house", loc=(x, y, 0), yaw=0.0, seed=61 + k, storeys=2, weather=0.3)
    s.model("modular_electricity_poles", at=tuple(s.at(0.85, 7.0)), yaw=90)
    s.touch = ("lakebed layer:lakebed layer", "lakebed layer:press tray", "press plate:lakebed", "press puddle:", "press tray water:", "press lever bar:", "press screw:press beam", "press lever handle:press lever bar", "debris:")
    s.act([(0.02, "look", grip), (0.04, "face", "determined"), (t1 - 0.06, "look", blk), (t1, "face", "surprised"), (0.78, "look", "lens"), (0.82, "face", "wry")])
    s.happens("at dusk in a work yard he hauls down the long red lever of a press; the steel plate comes down on a soaked block of grey lakebed, the block squeezes flat and water runs out of it across the tray", _meshes_of([blk, plate]) + [puddle], t0, 0.85, moves=[blk, plate, puddle])
    return s.done()


def _meshes_of(roots):
    out = []
    for r in roots:
        for o in [r] + list(r.children_recursive):
            if o.type == 'MESH': out.append(o)
    return out


def shot5():
    """noon on a street of painted houses: he fills a glass at a street tap; as it fills, the far side of the street
    and its houses sink below the bright line painted where they stood, with the golden Angel behind them"""
    s = D.Shot(globals(), "noon_colonia_street_tap"); s.sky("day", sun_az=-100)
    s.hero(u=0.3, height=0.34, face_v=0.46, cam_h=0.95, yaw=25)
    walk = FX.ph_mat("concrete_floor_02", scale=0.5, tint="#CFC6B8", name="tap sidewalk", bump=0.8)
    asphalt = FX.ph_mat("asphalt_02", scale=0.5, tint="#6A6A6C", name="colonia street", bump=0.8)
    K.box("tap sidewalk", (0.0, 0.2, -0.1), (16.0, 2.4, 0.2), walk, bev=0.0)
    far = _E("far side root", loc=(0.0, 0.0, 0.0))
    K.box("colonia street", (0.0, 4.4, -0.3), (20.0, 6.0, 0.6), asphalt, bev=0.0, parent=far)
    K.box("far sidewalk", (0.0, 8.0, -0.05), (20.0, 2.2, 0.3), walk, bev=0.0, parent=far)
    for k, (x, wall) in enumerate(((-5.6, "#E0574A"), (-3.0, "#F2C14E"), (-0.6, "#4FA3C7"), (1.8, "#8CC56B"), (4.2, "#E989B8"), (6.6, "#F09A3E"))):
        h = s.kit("house", loc=(x * 1.4, 9.0, 0.1), yaw=0.0, seed=81 + k, storeys=1, wall=wall, weather=0.15)
        h["root"].parent = far
    angel_column("angel far", (s.at(0.62, 13.0).x, 13.5, 0.0), h=5.5, r=0.3, fs=2.4)
    car = s.model("covered_car", at=(s.at(0.8, 5.5).x, 5.2, 0.0), yaw=90); car.parent = far
    for u in (0.2, 0.9):
        lp = s.model("street_lamp_01", at=(s.at(u, 9.0).x, 7.6, 0.1), yaw=180); lp.parent = far
    # the tap: a pipe post at his right hand, the tap handle at his hand, the spout over where he holds the glass
    # he holds a glass under the spout in his right hand: the water starts as the glass comes under it
    gp = s.hand_point("R", (0.55, 0.75, -0.2), 0.0) + Vector((0, 0, 0.055)); g0 = s.hand_point("R", (0.4, 0.55, -0.45), 0.0) + Vector((0, 0, 0.055))
    pipe = _mat("tap pipe", "#8E9296", rough=0.35, metal=0.85)
    sx, sy = gp.x + 0.1, gp.y + 0.1; top = gp.z + 0.24
    K.cyl("tap post", (sx, sy, top / 2), 0.03, top + 0.04, pipe, v=16)
    K.cyl("tap spout", (sx - 0.05, sy - 0.05, top), 0.015, 0.15, pipe, rot=(RAD(90), 0, RAD(45)), v=12)
    knob = K.box("tap handle", (sx, sy, top + 0.05), (0.06, 0.02, 0.03), _mat("tap handle blue", "#2C5EA8", rough=0.4), bev=0.008)
    gl = _E("water glass", loc=tuple(g0))
    glass_m = alpha(_mat("glass", "#E6F2F6", rough=0.05), 0.3)
    K.cyl("water glass wall", tuple(g0), 0.035, 0.11, glass_m, v=24, parent=gl)
    wfill = K.cyl("water glass fill", tuple(g0 - Vector((0, 0, 0.05))), 0.031, 0.01, water_mat("glass water"), v=24, parent=gl)
    s.handle(gl, [(0.0, Vector(g0)), (0.1, Vector(gp)), (1.0, Vector(gp))], side="R", back=None, under=0.055, both=False, lead=0.5)
    stream = K.cyl("tap water stream", (gp.x, gp.y, (top + gp.z) / 2), 0.008, top - gp.z, water_mat("tap stream"), v=10); stream.scale = (1, 1, 0.0)
    for tt, w in ((0.0, 0.0), (0.1, 0.0), (0.12, 1.0), (0.8, 1.0), (0.84, 0.0), (1.0, 0.0)):
        stream.scale = (1, 1, w); stream.keyframe_insert("scale", frame=int(s.T(tt) * D.FPS) + 1)
    for tt, h in ((0.0, 0.01), (0.16, 0.01), (0.8, 0.09), (1.0, 0.09)):
        wfill.scale = (1, 1, h / 0.01); fr = int(s.T(tt) * D.FPS) + 1
        wfill.keyframe_insert("scale", frame=fr)
    s._caused = getattr(s, "_caused", set()) | {stream.name, wfill.name}
    # the old level: a bright line painted along the front of a low wall on his side, the far side sinking below it
    K.box("old level line", (0.0, 1.37, 0.002), (16.0, 0.06, 0.006), _mat("old level paint yellow", "#F2D21E", rough=0.5, emit=0.8), bev=0.0)
    drop = [(0.0, 0.0), (0.3, 0.0), (0.38, -0.12), (0.55, -0.12), (0.64, -0.3), (1.0, -0.3)]
    s.move(far, [(t, (0.0, 0.0, z), None) for t, z in drop], ease=True, by="machine")
    for t in (0.3, 0.55):
        s.dust(Vector((0.0, 1.5, 0.0)), t, w=3.0, h=0.4, dur=1.2, col=(0.8, 0.75, 0.68), dens=0.8, seed=t)
        s.shake(t + 0.04, amp=0.02, dur=0.4)
    s.model("potted_plant_02", at=(-0.9, 0.7, 0.0), yaw=30)
    s.model("street_lamp_01", at=(1.5, 0.9, 0.0), yaw=180)
    s.touch = ("colonia street:tap sidewalk", "far sidewalk:", "house:", "tap water stream:", "water glass:tap", "tap handle:tap post", "tap spout:tap post", "water glass fill:water glass")
    s.act([(0.02, "look", gl), (0.04, "face", "neutral"), (0.32, "look", far), (0.34, "face", "surprised"), (0.6, "face", "worried"),
           (0.8, "look", "lens"), (0.84, "face", "sad")])
    s.happens("at noon on a street of painted houses he fills a glass at a street tap; as it fills, the far side of the street and its houses sink in two jolts below a yellow line painted where they stood, the golden Angel behind them", _meshes_of([far]) + [stream, wfill], 0.12, 0.85, moves=[far, wfill])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
