"""how thieves steal a keyless car without the key (Help Net Security, June 5, 2026; Stichting VbV: 59% of passenger
cars stolen in the Netherlands in 2025 had keyless entry): a daily-pipeline GROUNDED explainer staged with
store/director.py. Five beats, five built places, one locked lens each: in a hallway at night he sets his key fob in
the dish on the hall table, and through the window behind it the car in the drive blinks, lights up and backs away;
on the front porch outside he holds the thief's box against the wall by the door and its lights climb green as it
catches the key; at the lamplit kerb he holds a second box by the driver's door and the car blinks, its cabin light
comes on and it rocks on its springs as it unlocks; on a Dutch canal street at dawn he comes out with his coffee as
the car pulls out of its bay and drives off, and the mug drops and breaks; in a bright kitchen he zips the fob into a
silver pouch on the counter and the thief's box on the garden wall outside goes red and stays dark."""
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


def _meshes(o): return [x for x in _tree(o) if x.type == 'MESH']


def _lit(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*col, 1.0); e.inputs["Strength"].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], o.inputs[0])
    return m


def fob(name, loc=(0, 0, 0), s=1.6):
    """a car key fob at the shorts' scale (about twice true size, so it reads): a black rounded body with three
    buttons, a red status light and a steel ring; origin at its middle, lying flat"""
    root = _E(name)
    body = _mat("fob black", "#141516", rough=0.35); btn = _mat("fob button", "#3A3D41", rough=0.5)
    steel = _mat("fob ring steel", "#B9BCC0", rough=0.25, metal=0.9)
    K.box(name + " body", (0, 0, 0), (0.05 * s, 0.024 * s, 0.014 * s), body, bev=0.006 * s, parent=root)
    for k in range(3): K.box(name + " button", ((-0.014 + 0.014 * k) * s, -0.004 * s, 0.0075 * s), (0.009 * s, 0.009 * s, 0.002 * s), btn, bev=0.002, parent=root)
    led = K.sph(name + " light", (0.019 * s, 0.006 * s, 0.0072 * s), 0.0024 * s, _lit(name + " light red", (1.0, 0.12, 0.08), 6.0), parent=root, seg=12, ring=8)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.009 * s, minor_radius=0.0018 * s, location=(-0.032 * s, 0, 0))
    r = bpy.context.active_object; r.name = name + " ring"; r.data.materials.append(steel); r.parent = root
    root.location = loc
    return root, led


def relay_box(name, loc=(0, 0, 0), s=1.0):
    """the thief's relay box: a dark grey case with a stubby antenna and a bar of five lights on its face (-Y) that
    climb green as it catches a signal (lit(t) per light) or sit dull red; origin at its middle"""
    root = _E(name)
    case = FX.ph_mat("rusty_painted_metal", scale=0.3, tint="#3C4044", name="relay case", bump=0.3)
    K.box(name + " case", (0, 0, 0), (0.1 * s, 0.05 * s, 0.14 * s), case, bev=0.008 * s, parent=root)
    K.cyl(name + " antenna", (0.03 * s, 0, 0.12 * s), 0.006 * s, 0.11 * s, _mat("antenna black", "#18191A", rough=0.4), v=10, parent=root)
    K.sph(name + " antenna tip", (0.03 * s, 0, 0.178 * s), 0.01 * s, _mat("antenna tip red", "#C8261E", rough=0.4), parent=root, seg=12, ring=8)
    dull = _lit(name + " light off", (0.35, 0.05, 0.04), 1.2); on = _lit(name + " light on", (0.15, 1.0, 0.3), 9.0)
    offs, ons = [], []
    for k in range(5):
        z = (-0.045 + 0.022 * k) * s
        offs.append(K.box(name + " light off", (0, -0.026 * s, z), (0.06 * s, 0.004 * s, 0.012 * s), dull, bev=0.0, parent=root))
        ons.append(K.box(name + " light on", (0, -0.029 * s, z), (0.062 * s, 0.004 * s, 0.014 * s), on, bev=0.0, parent=root))
    root.location = loc
    return root, ons


def climb(s, ons, t0, t1, hide_at=None):
    """the box's lights come on one after another between t0 and t1 (and go out at hide_at)"""
    for o in ons: s.appear(o, 0.0, show=False)
    for k, o in enumerate(ons):
        s.appear(o, t0 + (t1 - t0) * k / max(1, len(ons) - 1))
        if hide_at is not None: s.appear(o, hide_at, show=False)


def tall_window(s):
    """the room's back window down to the floor (a glass door to the garden), so what is outside is seen at ground level"""
    for o in list(bpy.context.scene.objects):
        if o.name.startswith("room wall back sill") or o.name.startswith("room frame b"):
            bpy.data.objects.remove(o, do_unlink=True)


def blink(s, p, times, col=(1.0, 0.72, 0.25), power=60.0, name="indicator"):
    """a car's indicators flash at each t (the unlock wink)"""
    ks = [(0.0, 0.0)]
    for t in times: ks += [(t - 0.005, 0.0), (t, 1.0), (t + 0.035, 1.0), (t + 0.04, 0.0)]
    ks.append((1.0, 0.0))
    return s.glow(p, power=power, col=col, keys=ks, r=0.08, name=name)


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """a hallway at night: he sets his key fob in the dish on the hall table; behind the table the window shows the
    drive, where the car blinks twice, its headlights come on and it backs out into the dark"""
    s = D.Shot(globals(), "night_hallway_key_table")
    s.room(floor="herringbone_parquet", wall="painted_plaster_wall", tint="#C9B48E", w=(-1.9, 2.4), d=(-3.6, 1.6), h=1.75,
           window=(0.25, 1.75), sky="night", sun_az=-120, lamp=70.0, trim="#F0EADC", floor_tile=1.0)
    s.hero(u=0.28, height=0.4, face_v=0.5, cam_h=0.62, yaw=25)
    tall_window(s)
    FX.ground("grass", area=(-14, 14, 1.7, 30), relief=0.02)
    FX.road(a=(1.0, 1.7), b=(1.0, 14.0), width=1.6, line=False, name="drive")
    hp = s.hand_point("R", (0.65, 0.8, -0.15), 0.0)
    tt = Vector((hp.x, hp.y, 0.0))
    wood = FX.ph_mat("wood_floor", scale=0.4, tint="#6A4A32", name="hall table wood", bump=0.4)
    top = hp.z - 0.04
    K.box("hall table top", (tt.x + 0.24, tt.y + 0.05, top - 0.015), (0.6, 0.3, 0.03), wood, bev=0.008)
    for dx in (-0.04, 0.52):
        for dy in (-0.08, 0.18): K.box("hall table leg", (tt.x + dx, tt.y + dy, (top - 0.03) / 2), (0.03, 0.03, top - 0.03), wood, bev=0.004)
    dish = K.cyl("key dish", (tt.x, tt.y, top + 0.008), 0.07, 0.016, _mat("dish glaze", "#2D5C7A", rough=0.25), v=32)
    K.cyl("hall lamp base", (tt.x + 0.32, tt.y + 0.18, top + 0.08), 0.035, 0.16, _mat("lamp brass", "#B08A4A", rough=0.3, metal=0.8), v=20)
    K.cyl("hall lamp shade", (tt.x + 0.32, tt.y + 0.18, top + 0.21), 0.07, 0.1, _mat("lamp shade linen", "#EFE4CC", rough=0.8, emit=0.6), v=24)
    s.glow(Vector((tt.x + 0.32, tt.y + 0.1, top + 0.2)), power=25, col=(1.0, 0.78, 0.5), r=0.15, name="hall lamp")
    f, led = fob("key fob", s=2.4)
    rest = Vector((tt.x, tt.y, top + 0.034))
    s.handle(f, [(0.0, "out"), (0.08, "out"), (0.26, rest)], side="R", back=0.45, both=False, lead=0.5)
    s.glow(rest + Vector((0, -0.05, 0.05)), power=3.0, col=(1.0, 0.2, 0.1), keys=[(0.0, 0.0), (0.3, 0.0)] + [(0.34 + 0.08 * k + d, v) for k in range(8) for d, v in ((0, 1.0), (0.03, 0.0))], r=0.03, name="fob pulse")
    # the drive through the window: a dark hatchback nose-in, that winks, lights up and backs away
    car = FX.car(name="drive car", loc=(1.0, 3.6, 0.0), yaw=0.0, kind="hatch", col="#B8282A", lights=False, seed=3, dirt=0.2)
    blink(s, Vector((1.0, 2.3, 0.45)), (0.46, 0.52), power=160.0, name="car indicators")
    hl = s.glow(Vector((1.0, 2.25, 0.4)), power=400.0, col=(0.95, 0.95, 1.0), keys=[(0.0, 0.0), (0.58, 0.0), (0.62, 1.0), (1.0, 1.0)], r=0.15, name="car headlights")
    s.glow(Vector((2.2, 3.0, 2.2)), power=260.0, col=(1.0, 0.82, 0.55), r=0.3, name="drive lamp")
    s.move(car["root"], [(0.0, (1.0, 3.6, 0.0), None), (0.66, (1.0, 3.6, 0.0), None), (1.0, (1.0, 9.6, 0.0), None)], ease=True, by="self")
    s.move(hl, [(0.0, (1.0, 2.25, 0.4), None), (0.66, (1.0, 2.25, 0.4), None), (1.0, (1.0, 8.25, 0.4), None)], ease=True, by="machine")
    for k, (x, y, wall) in enumerate(((-3.0, 11.0, "#B9A48C"), (4.6, 12.0, "#8E9DA6"))):
        FX.house(name=f"street house {k}", loc=(x, y, 0), yaw=0.0, seed=31 + k, storeys=2, wall=wall, lit=(1, 3), weather=0.2)
    s.model("street_lamp_01", at=(3.2, 6.0, 0), yaw=180); s.glow(Vector((3.2, 6.0, 1.9)), power=120, col=(1.0, 0.8, 0.5), r=0.2, name="street lamp glow")
    s.model("hanging_picture_frame_01", at=(-1.2, 1.56, 0.95), yaw=0)
    s.model("hanging_picture_frame_01", at=(2.1, 1.56, 1.1), yaw=0, scale=0.8)
    s.model("wall_clock", at=(-0.4, 1.58, 1.35), yaw=0)
    s.model("potted_plant_02", at=(-1.3, 0.9, 0), yaw=20)
    K.box("hall runner", (0.3, -0.2, 0.004), (0.7, 2.6, 0.008), FX.ph_mat("dirty_carpet", scale=0.4, tint="#7A3B33", name="hall runner rug", bump=0.6), bev=0.0)
    s.touch = ("key fob:key dish", "key dish:hall table", "hall lamp:hall table", "key fob body:key dish", "key fob ring:key dish")
    s.act([(0.02, "look", f), (0.04, "face", "neutral"), (0.3, "look", car["root"]), (0.46, "face", "surprised"), (0.62, "face", "alarmed"),
           (0.86, "look", "lens"), (0.9, "face", "worried")])
    s.happens("in a hallway at night he sets his car key in the dish on the hall table; through the window behind it his car in the drive blinks, its headlights come on and it backs away into the dark with the key still on the table",
              _meshes(f) + _meshes(car["root"]), 0.0, 0.95, moves=_meshes(f) + _meshes(car["root"]))
    return s.done()


def shot2():
    """the front porch at night: he holds the thief's grey box flat against the brick beside the front door, and its
    bar of lights climbs from red to green as it catches the key inside; the hallway window glows behind"""
    s = D.Shot(globals(), "night_porch_relay_box"); s.sky("night", sun_az=-70)
    s.hero(u=0.32, height=0.38, face_v=0.48, cam_h=0.6, yaw=20)
    brick = FX.ph_mat("red_brick_03", scale=0.6, tint="#B07A62", name="porch brick", bump=1.0)
    K.box("house front wall", (0.6, 0.62, 1.0), (6.0, 0.2, 2.0), brick, bev=0.0)
    step = FX.ph_mat("concrete_floor_worn_001", scale=0.6, tint="#B8B2A6", name="porch step", bump=0.6)
    K.box("porch slab", (0.6, 0.0, -0.03), (3.0, 1.3, 0.06), step, bev=0.004)
    FX.ground("grass", area=(-12, 12, -6, 0.5), relief=0.01)
    door_m = _mat("front door green", "#1E4A3A", rough=0.4); trim = _mat("door frame white", "#ECE8DE", rough=0.4)
    dx = 0.72
    K.box("front door", (dx, 0.5, 0.62), (0.46, 0.04, 1.24), door_m, bev=0.01)
    for (x, w) in ((dx - 0.26, 0.05), (dx + 0.26, 0.05)): K.box("door frame", (x, 0.49, 0.65), (w, 0.05, 1.3), trim, bev=0.004)
    K.box("door frame", (dx, 0.49, 1.31), (0.57, 0.05, 0.05), trim, bev=0.004)
    K.box("door glass", (dx, 0.47, 0.98), (0.26, 0.01, 0.22), _lit("door glass glow", (1.0, 0.78, 0.45), 1.6), bev=0.0)
    K.cyl("door knob", (dx + 0.16, 0.46, 0.55), 0.025, 0.03, _mat("knob brass", "#C49A4E", rough=0.25, metal=0.9), rot=(RAD(90), 0, 0), v=16)
    K.box("letter slot", (dx, 0.475, 0.72), (0.16, 0.01, 0.03), _mat("slot brass", "#C49A4E", rough=0.25, metal=0.9), bev=0.002)
    for wx in (-1.3, 2.2):
        K.box("lit window", (wx, 0.5, 1.05), (0.7, 0.02, 0.6), _lit("window glow", (1.0, 0.8, 0.5), 1.2), bev=0.0)
        K.box("window frame", (wx, 0.49, 1.05), (0.76, 0.03, 0.66), trim, bev=0.004)
    s.glow(Vector((dx, 0.3, 1.45)), power=50, col=(1.0, 0.82, 0.55), r=0.12, name="porch lamp")
    K.cyl("porch lamp", (dx + 0.36, 0.48, 1.42), 0.04, 0.12, _lit("porch lamp glass", (1.0, 0.85, 0.6), 4.0), v=16)
    s.glow(Vector((-0.6, -1.0, 1.1)), power=140, col=(0.75, 0.82, 1.0), r=0.5, name="moon fill on him")
    K.box("door mat", (dx, 0.15, 0.002), (0.6, 0.35, 0.012), FX.ph_mat("dirty_carpet", scale=0.3, tint="#6B4E34", name="coir mat", bump=0.8), bev=0.0)
    s.model("potted_plant_02", at=(dx + 0.55, 0.3, 0), yaw=40); s.model("metal_trash_can", at=(2.8, 0.25, 0), yaw=10)
    K.box("house number", (dx - 0.4, 0.5, 1.2), (0.12, 0.01, 0.12), _mat("number plate brass", "#C49A4E", rough=0.3, metal=0.8), bev=0.004)
    wp = s.hand_point("R", (0.5, 0.95, 0.0), 0.0)
    box, ons = relay_box("thief box", s=1.0)
    s.handle(box, [(0.0, "out"), (0.12, "out"), (0.3, Vector((wp.x, min(wp.y, 0.44), wp.z)))], side="R", back=None, both=False, lead=0.5)
    climb(s, ons, 0.38, 0.7)
    s.glow(Vector((wp.x, 0.3, wp.z + 0.05)), power=4.0, col=(0.2, 1.0, 0.35), keys=[(0.0, 0.0), (0.38, 0.0), (0.72, 1.0), (1.0, 1.0)], r=0.06, name="box green glow")
    s.model("planter_box_01", at=(-0.9, 0.2, 0), yaw=0); s.model("shrub_02", at=(2.4, 0.1, 0), yaw=30)
    s.touch = ("thief box:house front wall", "porch slab:house front wall", "front door:house front wall", "door frame:house front wall", "door glass:front door",
               "door knob:front door", "letter slot:front door", "lit window:house front wall", "window frame:house front wall", "porch lamp:house front wall", "door mat:porch slab", "house number:house front wall")
    s.act([(0.02, "look", box), (0.04, "face", "determined"), (0.36, "look", ons[0]), (0.5, "face", "surprised"), (0.78, "look", "lens"), (0.82, "face", "wry")])
    s.happens("at night on a front porch he holds a grey box with an antenna against the brick beside the front door, and the bar of lights on its face climbs from dull red to bright green as it catches the key inside the house",
              _meshes(box), 0.12, 0.85, moves=_meshes(box))
    return s.done()


def shot3():
    """the kerb under a street lamp: his hatchback is parked at the kerb; he holds a second grey box by its driver's
    door, the box lights up green, the car's indicators wink twice, its cabin light comes on and it rocks on its
    springs as the locks let go"""
    s = D.Shot(globals(), "lamplit_kerb_second_box"); s.sky("night", sun_az=40)
    s.hero(u=0.24, height=0.36, face_v=0.48, cam_h=0.55, yaw=30)
    FX.road(a=(-14, 1.7), b=(14, 1.7), width=2.4, line=True, name="street")
    walk = FX.ph_mat("concrete_floor_02", scale=0.5, tint="#A6A39C", name="pavement", bump=0.6)
    K.box("pavement", (0.0, -0.1, -0.03), (28.0, 1.6, 0.06), walk, bev=0.0)
    K.box("kerb", (0.0, 0.7, 0.0), (28.0, 0.12, 0.08), _mat("kerb stone", "#8F8C86", rough=0.8), bev=0.01)
    hp = s.hand_point("R", (0.5, 0.95, -0.05), 0.0)
    car = FX.car(name="kerb car", loc=(hp.x + 0.9, 1.35, 0.0), yaw=RAD(90), kind="hatch", col="#7A1E22", lights=False, seed=5, dirt=0.25)
    box, ons = relay_box("second box", s=1.0)
    held = Vector((hp.x, min(hp.y, 0.78), hp.z))
    s.handle(box, [(0.0, "out"), (0.1, "out"), (0.28, held)], side="R", back=None, both=False, lead=0.5)
    climb(s, ons, 0.32, 0.46)
    cx = car["root"].location.x
    for sx in (-1, 1):
        blink(s, Vector((cx + sx * 1.15, 1.3, 0.48)), (0.5, 0.58), power=90.0, name="indicator")
    s.glow(Vector((cx, 1.35, 0.78)), power=18.0, col=(1.0, 0.86, 0.6), keys=[(0.0, 0.0), (0.6, 0.0), (0.64, 1.0), (1.0, 1.0)], r=0.2, name="cabin light")
    base = car["root"].location.copy()
    s.move(car["root"], [(0.0, tuple(base), None), (0.6, tuple(base), None), (0.63, tuple(base - Vector((0, 0, 0.025))), None),
                         (0.68, tuple(base + Vector((0, 0, 0.01))), None), (0.74, tuple(base), None), (1.0, tuple(base), None)], ease=True, by="machine")
    s.model("street_lamp_01", at=(hp.x - 1.6, 0.4, 0.0), yaw=0); s.glow(Vector((hp.x - 1.6, 0.6, 2.0)), power=160, col=(1.0, 0.78, 0.45), r=0.25, name="street lamp glow")
    for k, (x, wall) in enumerate(((-4.0, "#7C8C78"), (-0.4, "#A88E70"), (3.2, "#8A8FA3"), (6.8, "#B49C8C"))):
        FX.house(name=f"terrace {k}", loc=(x, 5.6, 0), yaw=0.0, seed=51 + k, storeys=2, wall=wall, lit=(0, 2), weather=0.25)
    s.model("metal_trash_can", at=(hp.x - 1.5, 0.35, 0.0), yaw=15, scale=0.8)
    s.glow(Vector((hp.x - 0.8, -1.2, 1.2)), power=160, col=(1.0, 0.82, 0.6), r=0.5, name="lamp fill on him")
    s.glow(Vector((cx, 0.2, 1.4)), power=120, col=(1.0, 0.8, 0.55), r=0.5, name="lamp on car")
    s.model("fire_hydrant", at=(hp.x + 2.4, 0.2, 0.0), yaw=20); s.model("planter_box_01", at=(hp.x - 1.2, 0.3, 0.0), yaw=0)
    s.touch = ("pavement:kerb", "pavement:street", "kerb:street", "metal_trash_can:pavement", "street_lamp_01:pavement", "fire_hydrant:pavement", "planter_box_01:pavement")
    s.act([(0.02, "look", car["root"]), (0.04, "face", "determined"), (0.3, "look", ons[0]), (0.5, "look", car["root"]), (0.52, "face", "surprised"),
           (0.8, "look", "lens"), (0.84, "face", "alarmed")])
    s.happens("at a lamplit kerb at night he holds a second grey box by the driver's door of a parked red hatchback; the box's lights go green, the car's indicators wink twice, its cabin light comes on and it rocks on its springs as it unlocks",
              _meshes(box) + _meshes(car["root"]), 0.1, 0.8, moves=_meshes(box) + _meshes(car["root"]))
    return s.done()


def shot4():
    """a Dutch canal street at dawn: he steps out of his door with a mug of coffee; the car in the bay in front of
    him starts, its lights come on and it pulls out and drives off along the canal; the mug slips from his hand and
    breaks on the cobbles"""
    s = D.Shot(globals(), "dawn_canal_street_empty_bays"); s.sky("sunset", sun_az=95)
    s.hero(u=0.24, height=0.34, face_v=0.46, cam_h=0.62, yaw=28)
    cob = FX.ph_mat("brick_floor", scale=0.35, tint="#B4A595", name="canal cobbles", bump=1.2)
    K.box("canal street", (0.0, 1.6, -0.03), (30.0, 5.0, 0.06), cob, bev=0.0)
    water = _mat("canal water", "#22343A", rough=0.08)
    K.box("canal water", (0.0, 6.6, -0.35), (30.0, 5.0, 0.1), water, bev=0.0)
    K.box("canal edge", (0.0, 4.1, -0.15), (30.0, 0.2, 0.3), FX.ph_mat("concrete_wall_008", scale=0.5, tint="#8B857C", name="canal quay", bump=0.6), bev=0.0)
    for k, (x, wall) in enumerate(((-6.5, "#6B3A2E"), (-3.4, "#7E4A36"), (-0.3, "#5C3427"), (2.8, "#8A5A44"), (5.9, "#6E4032"))):
        FX.house(name=f"canal house {k}", loc=(x, 11.0, 0), yaw=0.0, seed=71 + k, storeys=3, wall=wall, roof="#2E2A28", weather=0.2)
    for k, x in enumerate((-5.0, -2.0, 4.0, 7.0)): s.model("island_tree_01", at=(x, 4.6, 0.0), yaw=30 * k, scale=0.45)
    paint = _mat("bay paint", "#E8E4D8", rough=0.6)
    for x in (-2.4, 0.0, 2.4, 4.8): K.box("bay line", (x + 0.3, 2.2, 0.002), (0.05, 1.6, 0.004), paint, bev=0.0)
    car = FX.car(name="bay car", loc=(1.5, 2.2, 0.0), yaw=RAD(90), kind="hatch", col="#7A1E22", lights=False, seed=5, dirt=0.25)
    FX.car(name="next car", loc=(-1.4, 2.2, 0.0), yaw=RAD(90), kind="suv", col="#C9CACB", lights=False, seed=8, dirt=0.3)
    s.glow(Vector((0.3, 1.2, 0.4)), power=40.0, keys=[(0.0, 0.0), (0.22, 0.0), (0.25, 1.0), (1.0, 1.0)], col=(1.0, 0.2, 0.12), r=0.1, name="tail glow")
    s.glow(Vector((2.9, 2.2, 0.4)), power=300.0, keys=[(0.0, 0.0), (0.22, 0.0), (0.26, 1.0), (1.0, 1.0)], col=(0.95, 0.95, 1.0), r=0.15, name="head glow")
    smoke = FX.dust_puff((0.2, 2.3, 0.15), w=0.4, h=0.25, t0=s.T(0.24), dur=1.2, col=(0.75, 0.75, 0.78), dens=0.6, seed=2.0)
    for o in smoke["objects"]: o.visible_shadow = False
    b = car["root"].location.copy()
    s.move(car["root"], [(0.0, tuple(b), (0, 0, 90)), (0.3, tuple(b), (0, 0, 90)), (0.42, tuple(b + Vector((0.8, 0.5, 0))), (0, 0, 110)),
                         (0.55, tuple(b + Vector((2.4, 1.0, 0))), (0, 0, 90)), (0.8, tuple(b + Vector((9.0, 1.0, 0))), (0, 0, 90)), (1.0, tuple(b + Vector((14.0, 1.0, 0))), (0, 0, 90))], ease=True, by="self")
    mug = _E("coffee mug")
    K.cyl("coffee mug body", (0, 0, 0), 0.028, 0.06, _mat("mug white", "#F2EFE8", rough=0.3), v=24, parent=mug)
    K.cyl("coffee mug coffee", (0, 0, 0.026), 0.025, 0.006, _mat("coffee", "#3B2416", rough=0.15), v=24, parent=mug)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.016, minor_radius=0.005, location=(0.03, 0, 0.0), rotation=(RAD(90), 0, 0))
    h = bpy.context.active_object; h.name = "coffee mug handle"; h.data.materials.append(_mat("mug white", "#F2EFE8", rough=0.3)); h.parent = mug
    held = s.hand_point("R", (0.55, 0.85, -0.1), 0.0)
    s.handle(mug, [(0.0, "out"), (0.3, "out"), (0.44, held)], side="R", back=0.4, both=False, lead=0.5)
    s.fall(mug, held, Vector((held.x, held.y, 0.03)), 0.46, 0.52, spin=(70, 20, 0))
    s.appear(mug, 0.53, show=False)
    s.debris(Vector((held.x, held.y, 0.02)), 14, 0.52, _mat("mug white", "#F2EFE8", rough=0.3), speed=0.8, size=(0.01, 0.025), seed=4, spread=0.6, up=0.4, ground_z=0.0)
    s.debris(Vector((held.x, held.y, 0.02)), 10, 0.52, _mat("coffee splash", "#3B2416", rough=0.15), speed=0.6, size=(0.008, 0.018), seed=9, spread=0.8, up=0.3, ground_z=0.0)
    s.model("street_lamp_01", at=(-3.6, 3.9, 0.0), yaw=180)
    s.model("planter_box_01", at=(-1.6, 0.4, 0.0), yaw=0); s.model("wooden_crate_01", at=(3.6, 0.6, 0.0), yaw=20)
    s.model("old_tyre", at=(3.0, 0.2, 0.0), yaw=0) if False else None
    for k, x in enumerate((-0.9, 3.4)): K.cyl("street bollard", (x, 1.25, 0.25), 0.05, 0.5, _mat("bollard red brown", "#5A2A22", rough=0.5), v=16)
    s.touch = ("canal street:canal edge", "canal water:canal edge", "bay line:canal street", "coffee mug:debris", "debris:canal street", "street bollard:canal street", "planter_box_01:canal street", "wooden_crate_01:canal street")
    s.act([(0.02, "look", car["root"]), (0.04, "face", "happy"), (0.26, "face", "surprised"), (0.42, "face", "alarmed"), (0.6, "look", car["root"]),
           (0.84, "look", "lens"), (0.88, "face", "sad")])
    s.happens("on a canal street at dawn he holds his morning coffee as his red hatchback in the bay in front of him starts by itself, its lights come on and it pulls out and drives off along the canal; the mug slips from his hand and smashes on the cobbles",
              _meshes(car["root"]) + _meshes(mug), 0.22, 0.85, moves=_meshes(car["root"]) + _meshes(mug))
    return s.done()


def shot5():
    """a bright kitchen in the morning: he drops his key fob into a silver pouch on the counter and folds its flap
    shut; through the window the thief's box on the garden wall flickers green, then goes red and stays dark, and
    his car in the drive stays where it is"""
    s = D.Shot(globals(), "morning_kitchen_pouch")
    s.room(floor="laminate_floor_02", wall="white_plaster_02", tint="#DDE6E2", w=(-1.8, 2.6), d=(-3.6, 1.7), h=1.8,
           window=(0.2, 1.9), sky="day", sun_az=-140, lamp=120.0, trim="#F4F2EC", floor_tile=1.0)
    s.hero(u=0.28, height=0.4, face_v=0.5, cam_h=0.62, yaw=25)
    tall_window(s)
    FX.ground("grass", area=(-14, 14, 1.8, 30), relief=0.02)
    hp = s.hand_point("R", (0.65, 0.85, -0.1), 0.0)
    top = hp.z - 0.14
    oak = FX.ph_mat("wood_floor_deck", scale=0.3, tint="#C9A77E", name="counter oak", bump=0.3)
    cab = _mat("kitchen cabinet sage", "#7E9A8A", rough=0.45)
    cx0, cy0 = hp.x, hp.y
    K.box("kitchen counter top", (cx0 + 0.39, cy0 + 0.1, top - 0.02), (0.9, 0.36, 0.04), oak, bev=0.006)
    K.box("kitchen cabinet", (cx0 + 0.39, cy0 + 0.16, (top - 0.04) / 2), (0.86, 0.26, top - 0.04), cab, bev=0.006)
    pouch_m = _mat("pouch silver", "#C9CDD2", rough=0.35, metal=0.6)
    pr = _E("signal pouch", loc=(cx0, cy0, top))
    K.box("signal pouch body", (cx0, cy0, top + 0.035), (0.16, 0.1, 0.07), pouch_m, bev=0.012, parent=pr)
    flap_h = _E("signal pouch hinge", parent=pr, loc=(cx0, cy0 + 0.05, top + 0.07))
    flap = K.box("signal pouch flap", (cx0, cy0 + 0.05 - 0.05, top + 0.072), (0.16, 0.1, 0.006), pouch_m, bev=0.003, parent=flap_h)
    K.box("signal pouch zip", (cx0, cy0 - 0.049, top + 0.068), (0.11, 0.004, 0.006), _mat("zip dark", "#2A2B2D", rough=0.4, metal=0.6), bev=0.0, parent=pr)
    flap_h.rotation_mode = 'XYZ'
    for t, a in ((0.0, 160.0), (0.5, 160.0), (0.62, 0.0), (1.0, 0.0)):
        flap_h.rotation_euler = (RAD(a), 0, 0); flap_h.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s._caused = getattr(s, "_caused", set()) | {flap_h.name, flap.name}
    f, led = fob("kitchen key fob", s=2.2)
    s.handle(f, [(0.0, "out"), (0.12, "out"), (0.4, Vector(hp))], side="R", back=0.4, both=False, lead=0.5)
    s.appear(f, 0.5, show=False)                                    # it drops into the pouch as his hand opens
    s.model("potted_plant_01", at=(cx0 + 0.6, cy0 + 0.16, top), yaw=10, scale=0.5)
    # through the window: the drive, his car, and the thief's box on the garden wall, green until the flap shuts
    FX.car(name="drive car", loc=(1.2, 4.2, 0.0), yaw=RAD(80), kind="hatch", col="#7A1E22", lights=False, seed=5, dirt=0.2)
    gw = FX.ph_mat("red_brick_03", scale=0.6, tint="#A87A66", name="garden wall brick", bump=1.0)
    K.box("garden wall", (0.9, 2.6, 0.2), (5.0, 0.22, 0.4), gw, bev=0.0)
    bx, ons = relay_box("wall box", loc=(1.55, 2.6, 0.52), s=1.8)
    for o in ons: s.appear(o, 0.0, show=True)
    for k, o in enumerate(ons): s.appear(o, 0.56 + 0.02 * k, show=False)
    s.glow(Vector((1.55, 2.4, 0.56)), power=8.0, col=(0.2, 1.0, 0.35), keys=[(0.0, 1.0), (0.55, 1.0), (0.66, 0.0), (1.0, 0.0)], r=0.06, name="wall box glow")
    for k, (x, y, wall) in enumerate(((-3.6, 10.0, "#D8C6A8"), (4.4, 11.0, "#B7C7CF"))):
        FX.house(name=f"over the road {k}", loc=(x, y, 0), yaw=0.0, seed=91 + k, storeys=2, wall=wall, weather=0.15)
    s.model("wall_clock", at=(-0.9, 1.66, 1.25), yaw=0)
    s.model("hanging_picture_frame_01", at=(-1.5, 1.66, 0.95), yaw=0)
    s.model("desk_lamp_arm_01", at=(cx0 + 0.55, cy0 + 0.2, top), yaw=200, scale=0.7)
    s.touch = ("kitchen key fob:signal pouch", "signal pouch:kitchen counter", "signal pouch flap:signal pouch", "kitchen counter top:kitchen cabinet",
               "potted_plant_01:kitchen counter", "desk_lamp_arm_01:kitchen counter", "wall box:garden wall", "signal pouch zip:signal pouch")
    s.act([(0.02, "look", f), (0.04, "face", "determined"), (0.48, "look", bx), (0.6, "face", "happy"), (0.82, "look", "lens"), (0.86, "face", "wry")])
    s.happens("in a bright kitchen he drops his car key into a silver signal-blocking pouch on the counter and its flap folds shut; through the window the thief's grey box on the garden wall goes from green to dark, and his car stays parked in the drive",
              _meshes(f) + [flap] + _meshes(bx), 0.12, 0.8, moves=_meshes(f) + [flap])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
