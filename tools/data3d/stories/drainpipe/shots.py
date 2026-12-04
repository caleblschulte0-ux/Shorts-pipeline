"""a man stuck three days in an 18-inch drain pipe (Riverside, California, 31 October 2026): a daily-pipeline short
staged with store/director.py. Five beats, five BUILT places, one locked lens each, five different events: at dusk a
pair of white sneakers kicks out of a culvert in a canal wall and he grabs the ankles and hauls, and they are yanked
back in; at noon the embankment is cut open and the beam of his torch runs twenty feet down the dark pipe to the man
lying in it; on a sunny corner he heaves a storm grate up and cries for help ring out of the hole; at a night rail
crossing he swings a red lantern and a locomotive brakes to a stop in a spray of sparks; under floodlights he and the
fire crew haul on a strap and the man slides out of the pipe feet first."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX
import fx_vehicles as V

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent is not None: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)
def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _put(root, loc=(0, 0, 0), yaw=0.0, scale=1.0):
    root.location = loc; root.rotation_mode = 'XYZ'; root.rotation_euler = (0, 0, RAD(yaw)); root.scale = (scale,) * 3
    bpy.context.view_layer.update(); return root


def _to_lens(s, p):
    d = s.C - Vector(p); return math.degrees(math.atan2(d.x, -d.y))


# ---------------------------------------------------------------------------------------------------------- the props
ART = ["#F2C230", "#2F6FD1", "#D63A2E", "#6B3FA0", "#1F9E6E", "#F07A1F"]

JEANS, SHOE, SOLE = "#34465E", "#F2F2EE", "#C8C2B4"


def person(name, shirt, skin="#C99A7A", hair="#2A1C14"):
    """a passenger, standing, arms by the sides; the origin is at the feet"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.6); hr = _mat(f"hair {hair}", hair, rough=0.7); tr = _mat("trousers", "#2B2F3A", rough=0.8)
    for sx in (-1, 1): K.cyl(name + " leg", (sx * 0.07, 0, 0.24), 0.055, 0.48, tr, parent=root, v=12)
    K.box(name + " body", (0, 0, 0.7), (0.3, 0.17, 0.46), sh, bev=0.06, parent=root)
    K.sph(name + " head", (0, 0, 1.06), 0.11, sk, parent=root, seg=20, ring=12)
    K.sph(name + " hair", (0, 0.02, 1.11), 0.11, hr, scale=(1.02, 1.0, 0.75), parent=root, seg=20, ring=12)
    for sx in (-1, 1):
        K.cyl(name + " arm", (sx * 0.19, 0, 0.7), 0.04, 0.44, sh, parent=root, v=12)
        K.sph(name + " hand", (sx * 0.19, 0, 0.46), 0.045, sk, parent=root, seg=12, ring=8)
    return root




def legs(name, length=0.62, sep=0.13):
    """the man's legs and white sneakers lying along +X (hips at the origin, feet at -length), soles up (he went in
    face down). Returns (root, [left, right]): each leg an empty at its hip that can kick."""
    root = _E(name); jm = _mat("jeans", JEANS, rough=0.85); sm = _mat("sneaker white", SHOE, rough=0.5); so = _mat("sneaker sole", "#4E3E30", rough=0.8)
    lace = _mat("sneaker lace", "#2A3550", rough=0.6); out = []
    for sy in (-1, 1):
        hip = _E(f"{name} hip", parent=root, loc=(0, sy * sep / 2, 0)); hip.rotation_mode = 'XYZ'
        K.cyl(name + " thigh", (-length * 0.25, 0, 0), 0.055, length * 0.5, jm, rot=(0, RAD(90), 0), v=14, parent=hip)
        K.cyl(name + " shin", (-length * 0.72, 0, 0), 0.047, length * 0.46, jm, rot=(0, RAD(90), 0), v=14, parent=hip)
        K.box(name + " shoe", (-length - 0.035, 0, -0.015), (0.06, 0.09, 0.16), sm, bev=0.025, parent=hip).rotation_euler = (0, 0, 0)
        K.box(name + " sole", (-length - 0.068, 0, -0.015), (0.018, 0.095, 0.165), so, bev=0.006, parent=hip)
        K.box(name + " laces", (-length - 0.01, 0, 0.03), (0.02, 0.05, 0.08), lace, bev=0.004, parent=hip)
        K.sph(name + " toe", (-length - 0.035, 0, -0.09), 0.045, sm, scale=(0.75, 1.0, 0.7), parent=hip, seg=14, ring=8)
        for sy2 in (-1, 1): K.box(name + " flash", (-length - 0.035, sy2 * 0.046, -0.02), (0.03, 0.004, 0.09), _mat("sneaker red", "#D0302A", rough=0.5), bev=0.0, parent=hip)
        out.append(hip)
    return root, out


def half_pipe(name, x0, x1, ay, az, r, th, m, front=False):
    """the BACK half of a concrete pipe along X (its axis at y=ay, z=az): what a cutaway shows of it. front=True: the
    whole round shell"""
    n = 24; a0, a1 = (0.0, math.pi) if not front else (0.0, 2 * math.pi)
    ring = lambda rr, x: [(x, ay + rr * math.sin(a0 + (a1 - a0) * i / n), az + rr * math.cos(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    v = ring(r, x0) + ring(r, x1) + ring(r + th, x0) + ring(r + th, x1); N = n + 1; f = []
    for i in range(n):
        f.append((i, i + 1, N + i + 1, N + i))                        # inside
        f.append((2 * N + i, 3 * N + i, 3 * N + i + 1, 2 * N + i + 1))  # outside
        f.append((i, 2 * N + i, 2 * N + i + 1, i + 1))                  # the near rim
        f.append((N + i, N + i + 1, 3 * N + i + 1, 3 * N + i))          # the far rim
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    return o


def concrete(name="canal concrete", tint="#A8A49A", scale=1.4):
    return FX.ph_mat("concrete_wall_008", scale=scale, tint=tint, name=name)


def rails(x0, x1, y, z, name="track"):
    """a railway on the top of a bank: dark sleepers and two steel rails along X at height z"""
    wood = _mat("sleeper wood", "#3E3329", rough=0.9); st = _mat("rail steel", "#6E6A66", rough=0.35, metal=1.0)
    K.box(name + " ballast", ((x0 + x1) / 2, y, z + 0.03), (x1 - x0, 0.9, 0.06), FX.ph_mat("gravel_floor_02", scale=0.6, tint="#8A8276", name="ballast"), bev=0.0)
    n = int((x1 - x0) / 0.3)
    for i in range(n): K.box(name + " sleeper", (x0 + 0.15 + 0.3 * i, y, z + 0.075), (0.12, 0.7, 0.03), wood, bev=0.004)
    for sy in (-0.22, 0.22): K.box(name + " rail", ((x0 + x1) / 2, y + sy, z + 0.105), (x1 - x0, 0.035, 0.035), st, bev=0.004)


def locomotive(name="locomotive"):
    """a freight locomotive at the shorts' scale, nose to -X: a long hood, a cab, a yellow nose stripe, a headlight
    and ditch lights, bogies of wheels. Returns dict(root, head)."""
    root = _E(name); body = V.body_metal("#1F3A5F", weather=0.4, seed=5); dk = V.dark_mat(); yl = _mat("loco stripe", "#F0B81E", rough=0.5)
    L, W, H = 4.2, 0.95, 1.25
    K.box(name + " frame", (0, 0, 0.32), (L, W + 0.06, 0.14), dk, bev=0.02, parent=root)
    K.box(name + " hood", (0.4, 0, 0.84), (L - 1.4, W - 0.25, 0.9), body, bev=0.05, parent=root)
    K.box(name + " cab", (-L / 2 + 0.55, 0, 0.98), (0.9, W, 1.18), body, bev=0.05, parent=root)
    K.box(name + " nose", (-L / 2 + 0.06, 0, 0.62), (0.22, W - 0.1, 0.46), body, bev=0.04, parent=root)
    K.box(name + " stripe", (-L / 2 - 0.05, 0, 0.5), (0.02, W - 0.05, 0.08), yl, bev=0.0, parent=root)
    for sy in (-1, 1): K.box(name + " cab window", (-L / 2 + 0.11, sy * 0.22, 1.28), (0.02, 0.32, 0.26), V.glass_mat(), bev=0.01, parent=root)
    head = K.cyl(name + " headlight", (-L / 2 + 0.09, 0, 1.45), 0.07, 0.03, _mat("loco headlight", "#FFF4D6", rough=0.2, emit=30.0), rot=(0, RAD(90), 0), v=16, parent=root)
    for sy in (-1, 1): K.cyl(name + " ditch light", (-L / 2 - 0.04, sy * 0.36, 0.42), 0.04, 0.03, _mat("loco ditch light", "#FFF4D6", rough=0.2, emit=20.0), rot=(0, RAD(90), 0), v=12, parent=root)
    for bx in (-L / 2 + 0.8, L / 2 - 0.8):
        K.box(name + " bogie", (bx, 0, 0.17), (1.1, W - 0.1, 0.12), dk, bev=0.02, parent=root)
        for wx in (-0.35, 0.0, 0.35):
            for sy in (-1, 1): V.wheel(f"{name} wheel", (bx + wx, sy * 0.3, 0.12), 0.12, 0.06, root, side=sy, steel=True)
    for k in range(5): K.box(name + " grille", (0.6 + 0.35 * k, -(W - 0.25) / 2 - 0.004, 1.0), (0.2, 0.01, 0.3), dk, bev=0.0, parent=root)
    return dict(root=root, L=L, head=head)


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """dusk in a concrete canal: a round culvert opens in the canal wall at his chest and a pair of white sneakers
    sticks out of it, kicking. He grips both ankles and hauls; the legs give a few inches, then are yanked back in and
    he staggers"""
    s = D.Shot(globals(), "dusk_canal_culvert_mouth"); s.sky("dusk", sun_az=-150)
    s.hero(u=0.26, height=0.32, face_v=0.56, cam_h=1.0, yaw=68)
    FX.ground("gravel", area=(-14, 14, -6, 30), tint="#7A746A")
    K.box("canal floor", (0.5, 1.0, 0.004), (8.0, 6.0, 0.008), concrete("canal floor", "#8C877D", 1.8), bev=0.0)
    hl = s.hand_point("L", (0.75, -0.1, -0.35), 0.0); hr = s.hand_point("R", (0.75, -0.1, -0.35), 0.0)
    ank = (hl + hr) / 2; az = max(0.24, ank.z)              # the look, rev 1: the legs floated at his waist; the pipe opens at the foot of the wall
    L = 0.42; wx = ank.x + L + 0.06                       # the canal wall along the right of the frame, its face toward him
    K.box("canal wall", (wx + 0.5, ank.y + 1.0, 0.9), (1.0, 8.0, 1.8), concrete(), bev=0.0)
    K.box("wall cap", (wx + 0.5, ank.y + 1.0, 1.82), (1.1, 8.0, 0.06), concrete("cap concrete", "#BDB8AC", 0.8), bev=0.01)
    for k in range(6): K.box("wall seam", (wx - 0.003, ank.y - 1.5 + 1.0 * k, 0.9), (0.01, 0.012, 1.8), _mat("seam", "#6E6A62", rough=0.9), bev=0.0)
    pm = concrete("pipe concrete", "#9C978C", 0.6)
    half_pipe("culvert", wx - 0.1, wx + 0.9, ank.y, az, 0.21, 0.07, pm, front=True)
    K.cyl("culvert dark", (wx + 0.5, ank.y, az), 0.205, 0.02, _mat("pipe dark", "#050505", rough=1.0), rot=(0, RAD(90), 0), v=24)
    K.box("apron", (wx - 0.3, ank.y, 0.02), (0.6, 0.8, 0.04), concrete("apron", "#9A958A", 0.6), bev=0.01)
    K.box("stain", (wx - 0.006, ank.y, az / 2), (0.01, 0.32, az), _mat("water stain", "#4A4740", rough=0.9), bev=0.0)
    for k, ox in enumerate((0.0, 0.18, 0.36)):           # the look, rev 1: "a porthole or a tyre": a pipe has joints, grime and rust streaks
        bpy.ops.mesh.primitive_torus_add(major_radius=0.285, minor_radius=0.018, major_segments=40, minor_segments=8, location=(wx - 0.1 + ox, ank.y, az), rotation=(0, RAD(90), 0))
        jr = bpy.context.active_object; jr.name = "pipe joint"; jr.data.materials.append(_mat("pipe joint grime", "#5E5A50", rough=0.95))
    K.box("rust streak", (wx - 0.007, ank.y + 0.12, az + 0.45), (0.01, 0.04, 0.5), _mat("rust streak", "#7A4A2A", rough=0.9), bev=0.0)
    band = _mat("stencil band", "#E9E4D6", rough=0.6); ink = _mat("stencil ink", "#1A1A1A", rough=0.7)
    K.box("size band", (wx - 0.008, ank.y, az + 0.42), (0.01, 0.42, 0.13), band, bev=0.0)
    K.text("size stencil", "18 IN", (wx - 0.016, ank.y, az + 0.42), 0.09, (RAD(90), 0, RAD(-90)), ink, extrude=0.001)
    for k in range(3): K.box("day tally", (wx - 0.008, ank.y - 0.42 + 0.045 * k, az + 0.3), (0.01, 0.014, 0.16), _mat("tally scratch", "#F2EEE4", rough=0.6), bev=0.0)
    K.box("canal trickle", (ank.x - 0.2, ank.y + 0.4, 0.012), (2.0, 0.5, 0.006), _mat("trickle water", "#2E3A38", rough=0.05), bev=0.0)
    K.box("far wall", (ank.x, ank.y + 2.6, 0.9), (8.0, 0.4, 1.8), concrete("far wall", "#A39E93", 1.6), bev=0.0)
    rails(ank.x - 4.0, ank.x + 4.0, ank.y + 2.9, 1.8)
    s.model("old_tyre", at=(ank.x - 0.5, ank.y + 1.4, 0), yaw=30, scale=0.9)
    s.model("metal_trash_can", at=(wx - 0.35, ank.y + 1.1, 0), yaw=0, scale=0.8)
    s.model("street_lamp_01", at=(ank.x + 0.4, ank.y + 2.8, 1.8), yaw=200, scale=1.0)
    s.glow(Vector((wx - 0.5, ank.y - 0.4, 1.4)), power=120.0, col=(1.0, 0.72, 0.42), r=0.3, name="lamp pool")
    lg, (lL, lR) = legs("the man's legs", length=L)
    lg.rotation_mode = 'XYZ'; lg.location = (wx + 0.02, ank.y, az - 0.03); bpy.context.view_layer.update()
    for k, hip in enumerate((lL, lR)):                    # they kick, hard, until he grabs them
        for f in range(1, s.NF + 1, 2):
            tt = (f - 1) / D.FPS; on = tt < s.T(0.2) or tt > s.T(0.62)
            w = math.sin(tt * 13 + 1.7 * k) if on else 0.0
            hip.rotation_euler = (0, RAD(-9 * w), RAD(5 * w)); hip.keyframe_insert("rotation_euler", frame=f)
    t_grab, t_haul, t_snap = 0.2, 0.42, 0.56
    base = Vector(lg.location)
    s.move(lg, [(0.0, tuple(base), (0, 0, 0)), (t_haul - 0.08, tuple(base), (0, 0, 0)), (t_haul, tuple(base + Vector((-0.12, 0, 0))), (0, 0, 0)), (t_snap - 0.03, tuple(base + Vector((-0.14, 0, 0))), (0, 0, 0)), (t_snap, tuple(base + Vector((0.04, 0, 0))), (0, 0, 0)), (1.0, tuple(base + Vector((0.04, 0, 0))), (0, 0, 0))], ease=False, by="hand")
    shoe = lambda hip: (lambda t: hip.matrix_world @ Vector((-L - 0.02, 0, 0.0)))
    s.data.reach("L", shoe(lL), s.T(t_grab), s.T(t_snap), lead=0.35, back=0.4)
    s.data.reach("R", shoe(lR), s.T(t_grab), s.T(t_snap), lead=0.35, back=0.4)
    s.shake(t_snap, amp=0.02, dur=0.25)
    s.dust(Vector((wx - 0.15, ank.y, az - 0.15)), t_snap, w=0.6, h=0.5, dur=1.2)
    s.act([(0.02, "look", lg), (0.05, "alarmed"), (t_grab, "determined"), (t_snap + 0.02, "step", (-0.06, -0.22)), (t_snap + 0.04, "whoa"), (0.82, "look", "lens"), (0.86, "face", "worried")])
    s.happens("at dusk in a concrete canal, a pair of white sneakers sticks out of a round drain pipe in the canal wall, kicking; he grabs both ankles and hauls, the legs slide out a little, then are yanked back into the pipe and he staggers back", _meshes(lg), 0.02, 0.95, moves=_meshes(lg))
    return s.done()


def shot2():
    """noon, the railway embankment cut open like a diagram you can stand in: the dark concrete pipe runs through the
    earth under the tracks; at its mouth he switches on a torch and points it in, and the beam runs twenty feet down
    the pipe until it lands on the man lying wedged in it"""
    s = D.Shot(globals(), "cutaway_embankment_noon"); s.sky("noon", sun_az=-40)
    s.hero(u=0.2, height=0.27, face_v=0.52, cam_h=0.7, yaw=70)
    FX.ground("sparse" if False else "grass", area=(-14, 14, -6, 30))
    hp = s.hand_point("R", "show", 0.0); az = hp.z
    x0 = hp.x + 0.25; x1 = x0 + 4.0; ay = hp.y + 0.45; r = 0.21
    earth = FX.ph_mat("brown_mud", scale=0.8, tint="#B08A64", name="cut earth")
    top = az + 0.75
    K.box("earth below", ((x0 + x1) / 2, ay + 1.0, (az - r - 0.07) / 2), (x1 - x0, 2.0, az - r - 0.07), earth, bev=0.0)
    K.box("earth above", ((x0 + x1) / 2, ay + 1.0, (az + r + 0.07 + top) / 2), (x1 - x0, 2.0, top - az - r - 0.07), earth, bev=0.0)
    K.box("earth behind", ((x0 + x1) / 2, ay + 1.15, az), (x1 - x0, 1.7, 2 * r + 0.15), earth, bev=0.0)
    K.box("grass lip", ((x0 + x1) / 2, ay + 1.0, top + 0.02), (x1 - x0, 2.0, 0.04), FX.ph_mat("sparse_grass", scale=0.8, name="bank grass"), bev=0.0)
    for k in range(7): K.box("cut root", (x0 + 0.4 + 0.55 * k, ay - 0.005, top - 0.12 - 0.05 * (k % 3)), (0.02, 0.01, 0.14), _mat("root", "#4A3524", rough=0.9), bev=0.0).rotation_euler = (0, RAD(25 * ((k % 3) - 1)), 0)
    pm = _mat("pipe concrete dark", "#24221F", rough=0.98)          # the look, rev 1: "evenly lit and shiny, not dark"
    half_pipe("drain pipe", x0, x1, ay, az, r, 0.07, pm)
    K.box("pipe dark floor", ((x0 + x1) / 2, ay + 0.12, az - r + 0.01), (x1 - x0, 0.2, 0.01), _mat("pipe silt", "#2C2620", rough=1.0), bev=0.0)
    rails(x0 - 0.2, x1 + 0.4, ay + 0.45, top + 0.02)            # the look, rev 1: the tracks and the canal were not in the frame
    K.box("canal bank", (x0 - 0.7, ay + 0.6, (az - r) / 2), (1.2, 2.0, az - r), concrete("canal bank", "#A8A398", 1.0), bev=0.01)
    K.box("canal water", (x0 - 0.7, ay + 0.05, az - r + 0.01), (1.1, 0.5, 0.02), _mat("canal water", "#2E4A44", rough=0.05), bev=0.0)
    # the man, 20 feet in: lying face down along the pipe, head first, his white sneakers toward the mouth
    man = person("the man", "#6E7F5A"); man.rotation_mode = 'XYZ'; man.rotation_euler = (0, RAD(90), 0); man.scale = (0.8,) * 3      # head first, away from the mouth: his shoes are what the torch finds
    deep = x0 + 0.85                                      # the look, rev 2: "lying right at the mouth, not deep in the dark"
    man.location = (deep, ay + 0.02, az - 0.02)
    rk = _mat("ballast stone", "#8A847A", rough=0.95)        # the EMPTY check: the dirt in front was a third of the frame
    for k in range(26):
        rx = hp.x - 0.6 + 0.19 * (k % 13) + 0.05 * (k % 3); ry = hp.y - 0.55 - 0.32 * (k // 13) - 0.07 * (k % 4)
        K.sph("bank stone", (rx, ry, 0.01), 0.014 + 0.006 * (k % 3), rk, scale=(1.3, 1.0, 0.6), seg=10, ring=6)
    for k in range(5): K.box("dry reed", (hp.x - 0.4 + 0.3 * k, hp.y - 0.9 - 0.1 * (k % 2), 0.12), (0.012, 0.012, 0.24 + 0.05 * (k % 3)), _mat("reed", "#B49A5A", rough=0.9), bev=0.0).rotation_euler = (RAD(10 * (k % 3 - 1)), RAD(8 * (k % 2)), 0)
    lo2 = locomotive("train above"); lo2["root"].location = (x0 + 2.2, ay + 0.45, top + 0.02)      # the EMPTY check: the sky above the cut was bare; the train sits on the tracks over him
    s.model("modular_electricity_poles", at=(x0 + 0.6, ay + 1.4, top), yaw=0, scale=1.0)
    s.model("modular_electricity_poles", at=(x0 + 3.8, ay + 1.4, top), yaw=0, scale=1.0)
    s.model("old_tyre", at=(hp.x + 0.75, hp.y - 0.7, 0), yaw=30, scale=0.6)
    s.model("wooden_crate_01", at=(hp.x - 0.55, hp.y - 0.75, 0), yaw=15, scale=0.5)
    for k in range(3):                                     # the feet-marks of how far he crawled, on the pipe floor
        K.box("mark", (x0 + 0.6 + 0.6 * k, ay + 0.1, az - r + 0.02), (0.1, 0.04, 0.004), _mat("scuff", "#5A5048", rough=1.0), bev=0.0)
    tor = _E("torch"); tm = _mat("torch yellow", "#E8B820", rough=0.45)
    K.cyl("torch body", (0.06, 0, 0), 0.022, 0.16, tm, rot=(0, RAD(90), 0), v=16, parent=tor)
    K.cyl("torch lens", (0.145, 0, 0), 0.03, 0.02, _mat("torch lens", "#FFF6D8", rough=0.2, emit=12.0), rot=(0, RAD(90), 0), v=16, parent=tor)
    at = Vector((x0 - 0.12, ay, az))
    s.handle(tor, [(0.0, "low"), (0.1, "chest"), (0.2, at), (1.0, at)], side="R", back=None, under=None)
    t_on = 0.24
    keys = [(0.0, 0.0), (t_on - 0.005, 0.0), (t_on, 1.0), (1.0, 1.0)]
    s.glow(Vector((x0 + 0.1, ay, az)), power=4.0, col=(1.0, 0.95, 0.8), r=0.15, keys=keys, name="torch beam near")
    beam = s.glow(Vector((x0 + 0.3, ay, az)), power=10.0, col=(1.0, 0.95, 0.8), r=0.12, keys=keys, name="torch beam spot")
    try:
        bo = bpy.data.objects.get("torch beam spot") or (beam if hasattr(beam, "location") else None)
        if bo is not None:
            for t, x in ((t_on, x0 + 0.3), (0.62, deep - 0.08), (1.0, deep - 0.08)):
                bo.location = (x, ay, az); bo.keyframe_insert("location", frame=int(s.T(t) * D.FPS) + 1)
    except Exception as e:
        print("beam move:", e)
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.17, radius2=0.012, depth=1.0, location=(0, 0, 0), rotation=(0, RAD(-90), 0))
    cone = bpy.context.active_object; cone.name = "torch beam cone"; cm = _mat("torch beam", "#FFF3C4", rough=1.0, emit=1.6)
    try:
        bs = cm.node_tree.nodes.get("Principled BSDF"); bs.inputs["Alpha"].default_value = 0.35; cm.blend_method = 'BLEND'
    except Exception:
        pass
    cone.data.materials.append(cm); cone.rotation_mode = 'XYZ'
    s.appear(cone, t_on)
    a0 = at.x + 0.08
    for t, x in ((t_on, x0 + 0.1), (0.62, deep - 0.05), (1.0, deep - 0.05)):
        ln = x - a0; cone.location = (a0 + ln / 2, ay, az); cone.scale = (1.0, 1.0, max(0.05, ln))
        f = int(s.T(t) * D.FPS) + 1; cone.keyframe_insert("location", frame=f); cone.keyframe_insert("scale", frame=f)
    sign = _E("depth sign"); K.box("sign post", (0, 0, 0.3), (0.03, 0.03, 0.6), _mat("post wood", "#6A5038", rough=0.8), bev=0.003, parent=sign)
    K.box("sign board", (0, -0.02, 0.62), (0.34, 0.02, 0.16), _mat("sign white", "#F4F1E8", rough=0.6), bev=0.006, parent=sign)
    K.text("sign words", "20 FT", (0, -0.035, 0.62), 0.09, (RAD(90), 0, 0), _mat("sign ink", "#1A1A1A", rough=0.6), extrude=0.001, parent=sign)
    _put(sign, (deep + 0.1, ay - 0.05, top + 0.02))
    s.act([(0.02, "look", at), (0.05, "determined"), (t_on + 0.05, "look", man), (0.5, "surprised"), (0.6, "alarmed"), (0.84, "look", "lens"), (0.88, "face", "worried")])
    s.happens("a railway embankment cut open in cross-section: a dark concrete drain pipe runs through the earth under the tracks; at its mouth he points a yellow torch into it, and the light runs twenty feet down the pipe to a man lying wedged inside it, face down, under a sign reading 20 FT", _meshes(tor) + _meshes(man) + [cone], 0.1, 0.95, moves=_meshes(tor))
    return s.done()


def shot3():
    """a sunny street corner by the tracks: a heavy storm drain grate in the gutter; he gets his fingers under it and
    heaves it up, and rings of a cry for help pulse up out of the hole; he drops the grate and grabs his phone"""
    s = D.Shot(globals(), "sunny_corner_storm_grate"); s.sky("afternoon", sun_az=-70)
    s.hero(u=0.35, height=0.42, face_v=0.56, cam_h=1.3, yaw=30)
    FX.ground("gravel", area=(-14, 14, -6, 30), tint="#9A9488")
    K.box("road", (0.0, 2.0, 0.005), (16.0, 2.2, 0.01), FX.ph_mat("worn_asphalt", scale=1.6, tint="#5E6064", name="street asphalt"), bev=0.0)
    hp = s.hand_point("R", "low", 0.0)
    K.box("sidewalk", (0.0, -0.1, 0.04), (16.0, 1.8, 0.08), FX.ph_mat("concrete_floor_worn_001", scale=1.2, tint="#CFC9BD", name="sidewalk slab"), bev=0.005)
    K.box("curb", (0.0, 0.82, 0.05), (16.0, 0.14, 0.1), concrete("curb", "#D8D3C8", 0.5), bev=0.01)
    for k in range(9): K.box("slab joint", (-4.0 + k, -0.1, 0.081), (0.01, 1.8, 0.002), _mat("joint", "#8E897F", rough=0.9), bev=0.0)
    g = Vector((hp.x + 0.15, hp.y + 0.05, 0.08))
    K.box("drain hole", (g.x, g.y, 0.079), (0.42, 0.3, 0.004), _mat("drain black", "#040404", rough=1.0), bev=0.0)
    grate = _E("storm grate"); im = _mat("cast iron", "#2E2C2A", rough=0.55, metal=0.8)
    K.box("grate frame", (0, 0, 0.012), (0.44, 0.32, 0.024), im, bev=0.006, parent=grate)
    for i in range(7): K.box("grate bar", (-0.18 + 0.06 * i, 0, 0.026), (0.022, 0.3, 0.008), im, bev=0.002, parent=grate)
    _put(grate, tuple(g))
    s.model("fire_hydrant", at=(hp.x - 0.8, hp.y - 0.2, 0.08), yaw=20, scale=0.9)
    s.model("street_lamp_01", at=(hp.x + 1.6, hp.y + 0.3, 0.08), yaw=200, scale=1.0)
    s.model("modular_electricity_poles", at=(hp.x - 2.0, hp.y + 4.5, 0), yaw=0, scale=1.0)
    rails(-6.0, 6.0, hp.y + 3.6, 0.0)
    fence = _mat("fence wire", "#9AA0A4", rough=0.4, metal=0.8)
    for k in range(13): K.box("fence post", (-6.0 + k, hp.y + 2.9, 0.5), (0.03, 0.03, 1.0), fence, bev=0.003)
    K.box("fence mesh", (0.0, hp.y + 2.9, 0.5), (12.0, 0.01, 0.95), _mat("fence mesh", "#A8AEB2", rough=0.5, metal=0.6), bev=0.0)
    t_lift, t_drop = 0.16, 0.6
    s.handle(grate, [(0.0, g), (t_lift - 0.06, g), (t_lift + 0.12, "chest"), (t_drop, "chest"), (t_drop + 0.08, g + Vector((-0.45, -0.05, 0))), (1.0, g + Vector((-0.45, -0.05, 0)))], side="R", back=None, under=None, both=True, weight=0.6)
    hm = _mat("help words", "#FFE14A", rough=0.4, emit=2.5)
    for k in range(4):                                 # the look, rev 1: "no screaming is shown": HELP! rises out of the open hole
        t0 = t_lift + 0.1 + 0.1 * k
        w = K.text(f"help {k}", "HELP!", (0, 0, 0), 0.09, (RAD(90), 0, RAD(_to_lens(s, g))), hm, extrude=0.006)
        w.rotation_mode = 'XYZ'
        s.appear(w, t0); s.appear(w, t0 + 0.22, show=False)
        for t, z, sc in ((t0, 0.15, 0.6), (t0 + 0.22, 0.75, 1.8)):
            w.location = (g.x + 0.05 * (k % 2), g.y, z); w.scale = (sc,) * 3; f = int(s.T(t) * D.FPS) + 1
            w.keyframe_insert("location", frame=f); w.keyframe_insert("scale", frame=f)
    s.act([(0.02, "look", grate), (0.05, "face", "wry"), (t_lift + 0.1, "look", Vector((g.x, g.y, 0.6))), (t_lift + 0.14, "face", "worried"), (t_drop + 0.2, "look", Vector((g.x, g.y, 0.1))), (0.9, "face", "worried")])      # the look, rev 2: his open mouth beside HELP! read as HIM screaming
    ear = lambda t: s.hand_point("L", (0.05, 0.1, 0.9), t)
    s.data.reach("L", ear, s.T(t_drop + 0.12), s.T(1.0), lead=0.25, back=0.3)          # hand cupped to his ear, leaning to the hole
    s.happens("on a sunny street corner by the train tracks he heaves a heavy iron storm drain grate up off the gutter, and the words HELP! rise out of the dark hole, a cry from the pipe below; he sets the grate down and waves for help", _meshes(grate), 0.1, 0.95, moves=_meshes(grate))
    return s.done()


def shot4():
    """night at a rail crossing: red lights flashing, a freight locomotive bearing down with its headlight blazing; he
    swings a red lantern over the tracks and the train brakes, sparks spraying from its wheels, and stops short"""
    s = D.Shot(globals(), "night_rail_crossing"); s.sky("night", sun_az=40)
    s.hero(u=0.3, height=0.36, face_v=0.55, cam_h=0.9, yaw=40)
    FX.ground("gravel", area=(-20, 20, -6, 30), tint="#6A645C")
    hp = s.hand_point("R", "up", 0.0)
    ty = hp.y + 1.1
    gp = Vector((hp.x + 0.32, ty - 0.62, 0.0))
    rails(-12.0, 12.0, ty, 0.0)
    for sx in (-1.4, 1.4):
        K.box("crossing post", (sx + 0.2, ty - 0.7, 0.75), (0.06, 0.06, 1.5), _mat("post white", "#E9E7E0", rough=0.5), bev=0.005)
        K.box("crossbuck", (sx + 0.2, ty - 0.72, 1.4), (0.5, 0.02, 0.08), _mat("crossbuck white", "#F2F0EA", rough=0.5), bev=0.004).rotation_euler = (0, RAD(35), 0)
        K.box("crossbuck", (sx + 0.2, ty - 0.72, 1.4), (0.5, 0.02, 0.08), _mat("crossbuck white", "#F2F0EA", rough=0.5), bev=0.004).rotation_euler = (0, RAD(-35), 0)
        for k, dx in enumerate((-0.1, 0.1)):
            K.cyl("crossing lamp", (sx + 0.2 + dx, ty - 0.76, 1.15), 0.045, 0.03, _mat("crossing red", "#FF2A1A", rough=0.3, emit=6.0), rot=(RAD(90), 0, 0), v=16)
            keys = [(i / 12.0, 1.0 if (i + k) % 2 == 0 else 0.0) for i in range(13)]
            s.glow(Vector((sx + 0.2 + dx, ty - 0.9, 1.15)), power=6.0, col=(1.0, 0.12, 0.06), r=0.08, keys=keys, name=f"crossing flash {sx} {k}")
    s.model("street_lamp_01", at=(hp.x - 1.2, ty - 1.4, 0), yaw=30, scale=1.0)
    s.model("modular_electricity_poles", at=(hp.x + 2.5, ty + 1.6, 0), yaw=0, scale=1.0)
    lo = locomotive("the freight train"); r = lo["root"]
    stop_x = gp.x + 0.25 + lo["L"] / 2
    s.move(r, [(0.0, (stop_x + 7.0, ty, 0.0), (0, 0, 0)), (0.18, (stop_x + 3.0, ty, 0.0), (0, 0, 0)), (0.55, (stop_x + 0.1, ty, 0.0), (0, 0, 0)), (0.6, (stop_x, ty, 0.0), (0, 0, 0)), (1.0, (stop_x, ty, 0.0), (0, 0, 0))], ease=False, by="machine")
    hl = s.glow(Vector((0, 0, 0)), power=400.0, col=(1.0, 0.95, 0.8), r=0.25, name="loco beam")
    bo = bpy.data.objects.get("loco beam")
    if bo is not None: bo.parent = r; bo.location = (-lo["L"] / 2 - 0.4, 0, 1.45)
    sp = _mat("spark", "#FFC46A", rough=0.3, emit=40.0)
    for k, bx in enumerate((-lo["L"] / 2 + 0.8, lo["L"] / 2 - 0.8)):
        FX.embers(origin=(stop_x + bx, ty - 0.35, 0.1), n=60, speed=2.4, cone=0.9, size=(0.004, 0.01), t0=s.T(0.2), t1=s.T(0.58), seed=k, splats=0, period=0.4)
    s.glow(Vector((stop_x, ty - 0.4, 0.15)), power=80.0, col=(1.0, 0.6, 0.2), r=0.3, keys=[(0.0, 0.0), (0.2, 0.0), (0.22, 1.0), (0.56, 1.0), (0.6, 0.0), (1.0, 0.0)], name="brake glow")
    # the look, rev 1: "a glowing box at his mouth ... nothing shows the tracks closing": HE swings the crossing gate's
    # striped arm down across the tracks, and the train brakes to a stop at it
    piv = Vector((gp.x, gp.y, max(0.7, hp.z - 0.05)))
    K.box("gate post", (gp.x, gp.y, piv.z / 2), (0.08, 0.08, piv.z), _mat("gate post grey", "#9EA2A6", rough=0.4, metal=0.6), bev=0.006)
    K.box("gate counterweight", (gp.x - 0.12, gp.y, piv.z), (0.16, 0.1, 0.12), _mat("gate weight", "#2A2C2E", rough=0.5), bev=0.01)
    arm = _E("gate arm"); arm.rotation_mode = 'XYZ'
    for k in range(9): K.box("gate arm stripe", (0.08 + 0.22 * k + 0.11, 0, 0), (0.22, 0.05, 0.06), _mat("gate red" if k % 2 == 0 else "gate white", "#D42A1E" if k % 2 == 0 else "#F2F0EA", rough=0.45, emit=0.4 if k % 2 == 0 else 0.0), bev=0.006, parent=arm)
    for k in range(3): K.cyl("gate arm lamp", (0.5 + 0.6 * k, 0, 0.045), 0.02, 0.02, _mat("gate lamp red", "#FF2A1A", rough=0.3, emit=8.0), v=12, parent=arm)
    arm.location = tuple(piv)
    t_dn = 0.3
    s.move(arm, [(0.0, tuple(piv), (0, -82, 0)), (0.1, tuple(piv), (0, -82, 0)), (t_dn, tuple(piv), (0, 0, 0)), (t_dn + 0.03, tuple(piv), (0, -4, 0)), (t_dn + 0.06, tuple(piv), (0, 0, 0)), (1.0, tuple(piv), (0, 0, 0))], ease=True, by="hand")
    s.data.reach("R", lambda t: arm.matrix_world @ Vector((0.3, -0.03, 0.0)), s.T(0.08), s.T(t_dn + 0.08), lead=0.3, back=0.4)
    pc = V.car("police car", loc=(hp.x - 1.6, ty + 1.3, 0), yaw=200, kind="hatch", col="#F2F2F0", lights=True, power=120.0)
    pr = pc["root"] if isinstance(pc, dict) else pc
    for k, (dx, col) in enumerate(((-0.12, (1.0, 0.1, 0.08)), (0.12, (0.1, 0.3, 1.0)))):
        K.box("light bar", (pr.location.x + dx, pr.location.y, 0.92), (0.2, 0.1, 0.05), _mat("bar red" if k == 0 else "bar blue", "#FF2020" if k == 0 else "#2050FF", rough=0.3, emit=10.0), bev=0.01)
        s.glow(Vector((pr.location.x + dx, pr.location.y - 0.3, 1.1)), power=60.0, col=col, r=0.15, keys=[(i / 16.0, 1.0 if (i + k) % 2 == 0 else 0.0) for i in range(17)], name=f"police flash {k}")
    cop = person("police officer", "#1E2A44", skin="#C9946C"); cop.scale = (0.72,) * 3      # the look, rev 2: "no police"
    K.box("police badge", (0.06, -0.1, 0.8), (0.04, 0.01, 0.05), _mat("badge gold", "#E2B84A", rough=0.3, metal=0.9), bev=0.002, parent=cop)
    K.box("police vest", (0, -0.005, 0.68), (0.3, 0.2, 0.05), _mat("hi vis", "#D8F23A", rough=0.5, emit=0.6), bev=0.0, parent=cop)
    cop.rotation_mode = 'XYZ'; cp = Vector((gp.x - 0.1, ty - 0.75, 0)); cop.location = tuple(cp); cop.rotation_euler = (0, 0, RAD(_to_lens(s, cp) + 180))
    s.glow(Vector((hp.x - 0.5, hp.y - 1.5, 1.5)), power=380.0, col=(0.8, 0.86, 1.0), r=0.8, name="moon fill")      # the look: his face was dark against the headlight
    s.shake(0.55, amp=0.02, dur=0.3)
    s.act([(0.02, "look", r), (0.04, "alarmed"), (0.12, "determined"), (0.6, "look", r), (0.64, "face", "worried"), (0.86, "look", "lens"), (0.9, "face", "determined")])
    s.happens("at a rail crossing at night with red lights flashing, a freight locomotive with its headlight blazing bears down; he hauls the red-and-white crossing gate arm down across the tracks and the train brakes hard, sparks spraying from its wheels, and stops at the gate; a police car flashes red and blue behind", _meshes(r) + _meshes(arm), 0.0, 0.95, moves=_meshes(r) + _meshes(arm))
    return s.done()


def shot5():
    """floodlit canal bank at night under the tracks: the culvert opens at the foot of the wall facing the lens; two
    firefighters in helmets and coats haul on the strap at his ankles beside him, and the man comes out feet first,
    knees, body, head, onto the concrete, and lifts his head"""
    s = D.Shot(globals(), "floodlit_canal_rescue"); s.sky("night", sun_az=-30)
    s.hero(u=0.7, height=0.3, face_v=0.56, cam_h=1.25, yaw=-50)
    FX.ground("gravel", area=(-14, 14, -6, 30), tint="#6E685E")
    hp = s.hand_point("R", (0.7, -0.1, -0.3), 0.0)
    K.box("canal floor", (0.0, 1.0, 0.004), (10.0, 8.0, 0.008), concrete("canal floor", "#7E796F", 1.8), bev=0.0)
    end = Vector((hp.x - 0.45, hp.y + 0.05, 0.0))             # where his feet are when he is all the way out
    Y = end.y + 1.25; mx = end.x; az = 0.22
    K.box("canal wall", (mx, Y + 0.5, 0.8), (10.0, 1.0, 1.6), concrete("wall concrete", "#9E998E", 1.6), bev=0.0)
    K.box("wall cap", (mx, Y + 0.5, 1.62), (10.0, 1.1, 0.05), concrete("cap concrete", "#BDB8AC", 0.8), bev=0.01)
    rails(mx - 5.0, mx + 5.0, Y + 0.6, 1.62)
    pm = concrete("pipe concrete", "#9C978C", 0.6)
    cv = half_pipe("culvert", 0.0, 1.0, 0.0, 0.0, 0.21, 0.07, pm, front=True); cv.rotation_euler = (0, 0, RAD(90)); cv.location = (mx, Y - 0.08, az)
    K.cyl("culvert dark", (mx, Y + 0.6, az), 0.205, 0.02, _mat("pipe dark", "#050505", rough=1.0), rot=(RAD(90), 0, 0), v=24)
    for k in range(-4, 5):                                 # the look, rev 2: the wall was 39% bare: panel joints, weep holes, a ladder, graffiti-grey patches
        K.box("wall joint", (mx + 0.9 * k + 0.45, Y - 0.004, 0.8), (0.012, 0.01, 1.6), _mat("wall joint", "#77736A", rough=0.9), bev=0.0)
        if k % 2: K.cyl("weep hole", (mx + 0.9 * k, Y - 0.004, 1.15), 0.035, 0.01, _mat("weep dark", "#1A1816", rough=1.0), rot=(RAD(90), 0, 0), v=12)
        K.box("damp streak", (mx + 0.9 * k + 0.2, Y - 0.005, 0.75 + 0.1 * (k % 3)), (0.1 + 0.05 * (k % 2), 0.01, 0.6), _mat("damp", "#7F7A6E", rough=1.0), bev=0.0)
    lm = _mat("ladder steel", "#B8BBBE", rough=0.35, metal=0.9)
    for sx in (-0.18, 0.18): K.box("ladder rail", (mx + 1.6 + sx, Y - 0.06, 0.8), (0.03, 0.03, 1.6), lm, bev=0.004)
    for k in range(6): K.box("ladder rung", (mx + 1.6, Y - 0.06, 0.15 + 0.27 * k), (0.36, 0.02, 0.02), lm, bev=0.003)
    K.box("canal sign", (mx - 1.2, Y - 0.01, 1.2), (0.5, 0.01, 0.3), _mat("sign yellow", "#E8C21E", rough=0.5), bev=0.004)
    K.text("canal sign text", "NO ENTRY", (mx - 1.2, Y - 0.02, 1.17), 0.07, (RAD(90), 0, 0), _mat("sign ink", "#141414", rough=0.6))
    for k in range(4):                                     # the EMPTY check: the canal floor read bare: puddles, a hose, cones of kit
        K.cyl("puddle", (end.x - 0.6 + 0.5 * k, end.y - 0.3 + 0.2 * (k % 2), 0.009), 0.18 + 0.06 * (k % 2), 0.002, _mat("puddle", "#6A665E", rough=0.15), v=24).scale = (1.4, 0.8, 1.0)
    hm2 = _mat("fire hose", "#E8D9B0", rough=0.7)
    for k in range(10): K.cyl("hose", (mx - 1.6 + 0.3 * k, Y - 0.9 - 0.15 * ((k % 4) - 1.5) ** 2 * 0.3, 0.03), 0.03, 0.32, hm2, rot=(0, RAD(90), RAD(12 * ((k % 3) - 1))), v=12)
    s.model("metal_trash_can", at=(mx + 2.2, Y - 0.3, 0), yaw=10, scale=0.8)
    s.model("wooden_crate_01", at=(mx - 1.0, Y - 0.35, 0), yaw=25, scale=0.5)
    s.model("cardboard_box_01", at=(mx + 1.4, Y - 0.9, 0), yaw=-20, scale=0.6)
    K.box("stain", (mx, Y - 0.006, az / 2), (0.32, 0.01, az), _mat("water stain", "#4A4740", rough=0.9), bev=0.0)
    s.model("flood_lights", at=(mx + 1.0, Y - 0.5, 0), yaw=200, scale=1.0)
    s.glow(Vector((mx + 0.5, Y - 1.0, 1.5)), power=420.0, col=(1.0, 0.97, 0.9), r=0.5, name="flood pool")
    s.glow(Vector((hp.x + 0.2, hp.y - 1.4, 1.4)), power=90.0, col=(0.8, 0.85, 1.0), r=0.6, name="fill")
    V.truck("fire engine", loc=(mx - 2.4, Y - 0.2, 0), yaw=160, col="#B5121B", body_col="#B5121B", lights=True)
    s.glow(Vector((mx - 1.3, Y - 1.6, 1.2)), power=40.0, col=(1.0, 0.12, 0.08), r=0.15, keys=[(i / 14.0, 1.0 if i % 2 == 0 else 0.2) for i in range(15)], name="engine beacon")
    man = person("the man", "#6E7F5A"); man.rotation_mode = 'XYZ'
    strap = K.box("rescue strap", (0, 0, -0.3), (0.035, 0.012, 0.6), _mat("strap orange", "#FF7A1A", rough=0.7), bev=0.0, parent=man)
    man.scale = (0.78,) * 3
    rot = (-90, 0, 0)                                    # lying along +Y: head into the pipe, feet toward the lens
    inside = Vector((mx, Y + 0.25, 0.14)); outp = Vector((end.x, end.y, 0.12))
    s.move(man, [(0.0, tuple(inside), rot), (0.12, tuple(inside), rot), (0.7, tuple(outp), rot), (0.78, tuple(outp), rot), (0.88, tuple(outp), (-68, 0, 0)), (1.0, tuple(outp), (-68, 0, 0))], ease=True, by="hand")      # the look, rev 2: he ends free, sitting up
    tip = lambda t, dx: man.matrix_world @ Vector((dx, 0, -0.55))
    s.data.reach("R", lambda t: tip(t, -0.03), s.T(0.08), s.T(0.72), lead=0.35, back=0.4)
    s.data.reach("L", lambda t: tip(t, 0.03) + Vector((0.07, 0, 0)), s.T(0.08), s.T(0.72), lead=0.35, back=0.4)
    for k, dx in enumerate((-0.42, 0.42)):               # the look, rev 1: firefighters read as men in yellow shirts: helmets, coats, stripes
        ff = person(f"firefighter {k}", "#2E2A22", skin="#D3A383")
        K.sph(f"firefighter {k} helmet", (0, 0, 1.14), 0.125, _mat("helmet yellow", "#F2C21B", rough=0.4), scale=(1.1, 1.25, 0.7), parent=ff, seg=20, ring=10)
        K.box(f"firefighter {k} brim", (0, 0.03, 1.08), (0.28, 0.32, 0.02), _mat("helmet yellow", "#F2C21B", rough=0.4), bev=0.008, parent=ff)
        for z in (0.55, 0.78): K.box(f"firefighter {k} stripe", (0, 0, z), (0.32, 0.19, 0.035), _mat("reflective stripe", "#DDE37A", rough=0.3, emit=0.8), bev=0.0, parent=ff)
        for sx in (-1, 1): K.box(f"firefighter {k} cuff", (sx * 0.19, 0, 0.5), (0.09, 0.09, 0.03), _mat("reflective stripe", "#DDE37A", rough=0.3, emit=0.8), bev=0.0, parent=ff)
        ff.scale = (0.72,) * 3
        a = (mx + dx, Y - 0.35, 0); b = (end.x + dx * 0.9, end.y + 0.55, 0)
        s.move(ff, [(0.0, a, (0, 0, 180 + 10 * (1 if dx < 0 else -1))), (0.12, a, (-18, 0, 180)), (0.7, b, (-18, 0, 180)), (0.76, b, (0, 0, 180)), (1.0, b, (0, 0, 180))], ease=True, by="self")      # the look, rev 2: leaning back, hauling
    s.act([(0.02, "look", man), (0.05, "determined"), (0.12, "step", (0.05, -0.3), 0.6), (0.8, "look", man), (0.84, "happy"), (0.92, "look", "lens"), (0.94, "face", "pleased")])
    s.happens("at night under floodlights on a concrete canal bank below the train tracks, a man comes out of a round drain pipe at the foot of the wall feet first, knees, body and head, as he hauls on an orange strap at the man's ankles and two firefighters in yellow helmets walk him out; the man lifts his head", _meshes(man), 0.1, 0.95, moves=_meshes(man))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
