"""a crew that robbed freight trains of $22 million in sneakers and tools (Southern California, charged November
2026): a daily-pipeline short staged with store/director.py. Five beats, five BUILT places, one locked lens each, five
different events: under sodium lamps a thief in a boxcar door flings orange shoe boxes down the embankment and he
catches the last; at a red signal at dusk he snaps the air hose between two cars with bolt cutters and the brakes lock
in a blast of air and sparks; inside the dark boxcar he lifts a stolen drill out of its case and revs it, and it backs
the screws out of a crate lid that falls away on rows of sneakers; in the stash garage he poses for the group chat,
the ring light flashing and the post coming up on the screen; in the morning he swings the ram, the stash-house door
caves in and the boxes spill out on the step."""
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


def him(s):
    """his own frame: (at(fwd, out_R, z) -> world point, fw, rt (toward his right hand), yaw of rt in degrees)"""
    o0 = s.hand_point("R", (0, 0, 0), 0.0)
    fw = s.hand_point("R", (1, 0, 0), 0.0) - o0; fw.z = 0; fw.normalize()
    rt = s.hand_point("R", (0, 1, 0), 0.0) - o0; rt.z = 0; rt.normalize()
    c0 = (s.hand_point("R", (0, 0, 0), 0.0) + s.hand_point("L", (0, 0, 0), 0.0)) / 2; c0.z = 0
    return (lambda f, r, z: c0 + fw * f + rt * r + Vector((0, 0, z))), fw, rt, math.degrees(math.atan2(rt.y, rt.x)), c0


def event_side(s):
    """the hand on the frame-right side of him (the side the event is on when he stands left of centre)"""
    pr = s.see(s.hand_point("R", (0.3, 0.9, -0.2), 0.0))[0]; pl = s.see(s.hand_point("L", (0.3, 0.9, -0.2), 0.0))[0]
    return "R" if pr > pl else "L"


def cam_axes(s):
    """camera right and camera forward, flat on the ground"""
    r = Vector((s.rt.x, s.rt.y, 0)).normalized(); f = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return r, f


# ---------------------------------------------------------------------------------------------------------- the props
ORANGE = "#E8641C"


def shoe_box(name, s=1.0, col=ORANGE, seed=0):
    """a sneaker box at the shorts' 2x prop scale: an orange carton with a darker lid that overhangs it, a white
    swoosh-like stripe on its end and a printed size label. No brand name. Origin at its base."""
    root = _E(name); w, d, h = 0.24 * s, 0.15 * s, 0.09 * s
    rnd = random.Random(seed)
    K.box(name + " carton", (0, 0, h * 0.45), (w, d, h * 0.9), _mat(f"shoe box {col}", col, rough=0.6), bev=0.003, parent=root)
    K.box(name + " lid", (0, 0, h * 0.92), (w + 0.008 * s, d + 0.008 * s, h * 0.2), _mat("shoe lid", "#C94F12", rough=0.55), bev=0.004, parent=root)
    K.box(name + " stripe", (-w / 2 - 0.002, 0, h * 0.45), (0.002, d * 0.7, 0.014 * s), _mat("shoe stripe", "#F4F2EA", rough=0.5), bev=0.0, parent=root).rotation_euler = (RAD(18 if rnd.random() > 0.5 else -18), 0, 0)
    K.box(name + " label", (w * 0.2, -d / 2 - 0.002, h * 0.4), (0.06 * s, 0.002, 0.035 * s), _mat("shoe label", "#F4F2EA", rough=0.5), bev=0.0, parent=root)
    K.box(name + " barcode", (w * 0.2, -d / 2 - 0.004, h * 0.4), (0.04 * s, 0.002, 0.012 * s), _mat("barcode ink", "#202020", rough=0.6), bev=0.0, parent=root)
    return root


def tool_case(name, s=1.0, seed=0):
    """a red power-tool case: a moulded shell with a black handle and two latches. Origin at its base."""
    root = _E(name); w, d, h = 0.3 * s, 0.2 * s, 0.1 * s
    K.box(name + " shell", (0, 0, h / 2), (w, d, h), _mat("tool case red", "#B8191C", rough=0.4), bev=0.015, parent=root)
    K.box(name + " seam", (0, 0, h * 0.55), (w + 0.004, d + 0.004, 0.006), _mat("case seam", "#2A2A2A", rough=0.5), bev=0.0, parent=root)
    K.box(name + " handle", (0, -d / 2 - 0.012, h * 0.7), (0.1 * s, 0.02, 0.02), _mat("case handle", "#1A1A1A", rough=0.5), bev=0.006, parent=root)
    for sx in (-1, 1): K.box(name + " latch", (sx * w * 0.3, -d / 2 - 0.006, h * 0.55), (0.03 * s, 0.01, 0.03 * s), _mat("latch black", "#1A1A1A", rough=0.4), bev=0.003, parent=root)
    return root


def person(name, shirt, skin="#C99A7A", hair="#2A1C14", arm_pivot=False):
    """a man, standing, arms by the sides; the origin is at the feet. arm_pivot: the right arm hangs from an empty at
    the shoulder that can swing (returned as root['arm'])"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.6); hr = _mat(f"hair {hair}", hair, rough=0.7); tr = _mat("jeans", "#2E3A52", rough=0.85)
    for sx in (-1, 1):
        K.cyl(name + " leg", (sx * 0.07, 0, 0.24), 0.055, 0.48, tr, parent=root, v=12)
        K.box(name + " shoe", (sx * 0.07, -0.03, 0.03), (0.09, 0.16, 0.06), _mat("shoe dark", "#1E1E1E", rough=0.6), bev=0.02, parent=root)
    K.box(name + " body", (0, 0, 0.7), (0.3, 0.17, 0.46), sh, bev=0.06, parent=root)
    K.box(name + " hood", (0, 0.07, 0.93), (0.2, 0.08, 0.08), sh, bev=0.03, parent=root)
    K.sph(name + " head", (0, 0, 1.06), 0.11, sk, parent=root, seg=20, ring=12)
    K.sph(name + " hair", (0, 0.02, 1.11), 0.11, hr, scale=(1.02, 1.0, 0.75), parent=root, seg=20, ring=12)
    arm = None
    for sx in (-1, 1):
        if arm_pivot and sx == 1:
            arm = _E(name + " shoulder", parent=root, loc=(0.19, 0, 0.9)); arm.rotation_mode = 'XYZ'
            K.cyl(name + " arm", (0.19, 0, 0.7), 0.04, 0.44, sh, parent=arm, v=12)      # the kit parents keeping the world place: built where it hangs
            K.sph(name + " hand", (0.19, 0, 0.46), 0.045, sk, parent=arm, seg=12, ring=8)
            continue
        K.cyl(name + " arm", (sx * 0.19, 0, 0.7), 0.04, 0.44, sh, parent=root, v=12)
        K.sph(name + " hand", (sx * 0.19, 0, 0.46), 0.045, sk, parent=root, seg=12, ring=8)
    return {"root": root, "arm": arm}


def boxcar(name, L=3.4, W=0.95, H=1.2, fz=0.5, door=(-0.45, 0.45), col="#7A3A24", seed=0, inside=None):
    """a freight boxcar at the shorts' scale along local X, its door side facing -Y: a ribbed steel body on a frame,
    two trucks of steel wheels, a roof walk, end ladders and a brake wheel; the door opening (local x range) open, its
    sliding door parked beside it. fz: floor height. inside: n rows of shoe boxes stacked in the car behind the door.
    Returns dict(root, sill (local point at the door's sill middle), boxes)."""
    root = _E(name); rnd = random.Random(seed)
    body = FX.ph_mat("rusty_painted_metal", scale=0.8, tint=col, name=f"boxcar paint {col}", paint=True)
    dk = V.dark_mat(); steel = _mat("car steel", "#3A3634", rough=0.5, metal=0.7)
    K.box(name + " frame", (0, 0, fz - 0.06), (L, W - 0.05, 0.12), dk, bev=0.01, parent=root)
    K.box(name + " floor", (0, 0, fz + 0.01), (L - 0.04, W - 0.06, 0.02), FX.ph_mat("weathered_planks", scale=0.4, tint="#6A5A48", name="car floor planks"), bev=0.0, parent=root)
    d0, d1 = door
    for nm_, x0, x1 in (("wall l", -L / 2, d0), ("wall r", d1, L / 2)):
        K.box(name + " " + nm_, ((x0 + x1) / 2, -W / 2, fz + H / 2), (x1 - x0, 0.03, H), body, bev=0.004, parent=root)
    K.box(name + " over door", ((d0 + d1) / 2, -W / 2, fz + H - 0.08), (d1 - d0, 0.03, 0.16), body, bev=0.004, parent=root)
    K.box(name + " back wall", (0, W / 2, fz + H / 2), (L, 0.03, H), body, bev=0.004, parent=root)
    for sx in (-1, 1): K.box(name + " end wall", (sx * L / 2, 0, fz + H / 2), (0.03, W, H), body, bev=0.004, parent=root)
    K.box(name + " roof", (0, 0, fz + H + 0.03), (L + 0.04, W + 0.06, 0.06), body, bev=0.02, parent=root)
    K.box(name + " roof walk", (0, 0, fz + H + 0.07), (L - 0.2, 0.16, 0.02), _mat("roof walk", "#4A4440", rough=0.7, metal=0.4), bev=0.0, parent=root)
    for k in range(int(L / 0.24) + 1):                      # the ribs on the door side
        x = -L / 2 + 0.06 + 0.24 * k
        if d0 - 0.02 < x < d1 + 0.02: continue
        K.box(name + " rib", (x, -W / 2 - 0.018, fz + H / 2), (0.03, 0.012, H - 0.04), body, bev=0.003, parent=root)
    K.box(name + " door rail", (0, -W / 2 - 0.03, fz + H - 0.02), (L - 0.2, 0.025, 0.03), steel, bev=0.004, parent=root)
    K.box(name + " door", (d1 + (d1 - d0) / 2 + 0.02, -W / 2 - 0.05, fz + H / 2 - 0.02), (d1 - d0 + 0.02, 0.03, H - 0.06), body, bev=0.006, parent=root)
    for k in range(3): K.box(name + " door rib", (d1 + 0.08 + 0.3 * k, -W / 2 - 0.068, fz + H / 2), (0.03, 0.012, H - 0.1), body, bev=0.003, parent=root)
    K.box(name + " reporting mark", (-L / 2 + 0.55, -W / 2 - 0.026, fz + H * 0.7), (0.5, 0.004, 0.09), _mat("stencil white", "#E8E4D8", rough=0.6), bev=0.0, parent=root)
    for sx in (-1, 1):
        for k in range(5): K.box(name + " ladder rung", (sx * (L / 2 - 0.12), -W / 2 - 0.04, fz + 0.1 + 0.2 * k), (0.16, 0.012, 0.012), steel, bev=0.0, parent=root)
        bx = sx * (L / 2 - 0.55)
        K.box(name + " truck", (bx, 0, 0.2), (0.75, W - 0.15, 0.1), dk, bev=0.01, parent=root)
        for wx in (-0.22, 0.22):
            for sy in (-1, 1): V.wheel(f"{name} wheel", (bx + wx, sy * (W / 2 - 0.12), 0.12), 0.12, 0.05, root, side=sy, steel=True)
        K.box(name + " coupler", (sx * (L / 2 + 0.1), 0, fz - 0.05), (0.2, 0.1, 0.08), steel, bev=0.01, parent=root)
    K.cyl(name + " brake wheel", (L / 2 + 0.02, -0.2, fz + H * 0.8), 0.09, 0.015, steel, rot=(0, RAD(90), 0), v=20, parent=root)
    boxes = []
    if inside:
        for row in range(inside):
            for j in range(int((d1 - d0 + 0.6) / 0.26)):
                for depth in range(2):
                    b = shoe_box(f"{name} load {row} {j} {depth}", seed=seed * 100 + row * 10 + j); b.parent = root
                    b.location = (d0 - 0.3 + 0.26 * j + 0.13 + rnd.uniform(-0.01, 0.01), -W / 2 + 0.25 + 0.18 * depth, fz + 0.02 + 0.092 * row)
                    b.rotation_euler = (0, 0, RAD(rnd.uniform(-4, 4))); boxes.append(b)
    return {"root": root, "sill": Vector(((d0 + d1) / 2, -W / 2, fz)), "boxes": boxes, "L": L, "W": W, "fz": fz, "H": H}


def rails(x0, x1, y, z, name="track", axis=None, origin=None):
    """a railway: dark sleepers and two steel rails along X at y, height z"""
    wood = _mat("sleeper wood", "#3E3329", rough=0.9); st = _mat("rail steel", "#6E6A66", rough=0.35, metal=1.0)
    root = _E(name)
    K.box(name + " ballast", ((x0 + x1) / 2, y, z + 0.03), (x1 - x0, 1.1, 0.06), FX.ph_mat("gravel_floor_02", scale=0.6, tint="#8A8276", name="ballast"), bev=0.0, parent=root)
    n = int((x1 - x0) / 0.3)
    for i in range(n): K.box(name + " sleeper", (x0 + 0.15 + 0.3 * i, y, z + 0.075), (0.12, 0.85, 0.03), wood, bev=0.004, parent=root)
    for sy in (-0.29, 0.29): K.box(name + " rail", ((x0 + x1) / 2, y + sy, z + 0.105), (x1 - x0, 0.035, 0.035), st, bev=0.004, parent=root)
    return root


def lay(root, origin, r, yaw_extra=0.0):
    """lay a thing built along local X so its X runs along r (camera right) with its -Y side toward the lens"""
    _put(root, tuple(origin), yaw=math.degrees(math.atan2(r.y, r.x)) + yaw_extra)
    return root


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """night on the embankment under a sodium lamp: a long boxcar stands on the track behind him, its door open on a
    wall of orange shoe boxes; a thief in a hoodie in the doorway flings them out one after another, they sail down
    and tumble into a heap on the gravel beside him, and the last one he catches in his hands"""
    s = D.Shot(globals(), "sodium_lit_container_embankment"); s.sky("night", sun_az=-40)
    s.hero(u=0.3, height=0.3, face_v=0.52, cam_h=0.7, yaw=28)
    FX.ground("gravel", area=(-14, 14, -6, 30), tint="#5E5850")
    r, f = cam_axes(s)
    side = event_side(s)
    at, fw, rt, yaw, c0 = him(s)
    d0 = s.see(c0)[2]
    cc = s.at(0.66, d0 + 1.25)                                      # the car's door, behind him to frame right
    car = boxcar("the boxcar", inside=8, seed=3)
    rt0 = cc - f * 0.0
    lay(car["root"], (rt0.x, rt0.y, 0.0), r)
    tr = rails(-8, 8, 0.0, -0.06, name="near track"); lay(tr, (rt0.x, rt0.y, 0.0), r)
    car2 = boxcar("the next car", col="#4E5A62", seed=5); lay(car2["root"], tuple(rt0 - r * 3.7), r)
    car3 = boxcar("the car before", col="#6E4A2E", seed=7); lay(car3["root"], tuple(rt0 + r * 3.7), r)
    bpy.context.view_layer.update()
    sill = car["root"].matrix_world @ car["sill"]
    thief = person("the thief", "#2A2C30", skin="#B98A66", arm_pivot=True); thief["root"].scale = (0.62,) * 3
    tp = sill + f * 0.12 + r * 0.12
    _put(thief["root"], (tp.x, tp.y, sill.z + 0.02), yaw=_to_lens(s, tp), scale=0.62)
    bpy.context.view_layer.update()
    arm = thief["arm"]
    # the throws: his arm swings forward each time a box leaves his hand
    throws = [0.06, 0.18, 0.3, 0.42, 0.54, 0.66]
    ak = [(0.0, (0, 0, 0), (0, 0, 0))]
    for t in throws: ak += [(t - 0.06, (0.19, 0, 0.9), (60, 0, 0)), (t, (0.19, 0, 0.9), (-70, 0, 0)), (t + 0.04, (0.19, 0, 0.9), (-30, 0, 0))]
    s.move(arm, ak, ease=True, by="self")
    rnd = random.Random(11)
    heap = []
    sd = rt if side == "R" else -rt
    catch = s.hand_point(side, (0.75, 0.75, -0.32), 0.0)
    for k, t in enumerate(throws):
        b = shoe_box(f"flung box {k}", seed=20 + k)
        p0 = thief["root"].matrix_world @ Vector((0.19, -0.52, 0.72))       # just ahead of his hand at the release
        wait = Vector((tp.x, tp.y, -3.0)) + r * (0.5 * k)                    # out of the world until he picks it up
        if k == len(throws) - 1:
            land = catch
        else:
            land = c0 + sd * (0.42 + 0.12 * (k % 3)) - f * (0.05 + 0.1 * (k // 3)) + Vector((0, 0, 0.0 + 0.09 * (k // 3)))
        mid = (p0 + land) / 2 + Vector((0, 0, 0.35))
        t1 = t + 0.1
        keys = [(0.0, tuple(wait), (0, 0, 0)), (t - 0.012, tuple(wait), (0, 0, 0)), (t - 0.01, tuple(p0), (0, 0, 0)), (t, tuple(p0), (0, 0, 0)), (t + 0.05, tuple(mid), (rnd.uniform(-40, 40), rnd.uniform(-60, 60), 30)), (t1, tuple(land), (0, 0, rnd.uniform(-40, 40))), (1.0, tuple(land), (0, 0, rnd.uniform(-40, 40)))]
        s.move(b, keys, ease=False, by="hand")                    # the thief's hand throws it; it lands on the gravel (or in Data's hands)
        s.appear(b, t - 0.005)
        heap.append(b)
    last = heap[-1]
    held = shoe_box("caught box", seed=99); held.rotation_mode = 'XYZ'; held.rotation_euler = (0, 0, math.atan2(sd.y, sd.x))      # its length out along his arm, not across it
    s.appear(last, throws[-1] + 0.1, show=False)
    s.handle(held, [(throws[-1] + 0.1, catch), (0.85, (0.75, 0.78, -0.26)), (1.0, (0.75, 0.78, -0.26))], side=side, back=None, under=0.0, both=False, lead=0.9)
    s.appear(held, throws[-1] + 0.1)
    s.model("street_lamp_01", at=tuple(s.at(0.08, d0 + 2.2)), yaw=30, scale=1.1)
    s.glow(s.at(0.35, d0 + 0.2, 1.9), power=280.0, col=(1.0, 0.62, 0.28), r=0.6, name="sodium lamp")
    s.glow(sill + Vector((0, 0, 0.7)) - f * 0.5, power=160.0, col=(1.0, 0.85, 0.6), r=0.3, name="door light")
    s.glow(Vector((c0.x, c0.y, 1.2)) - f * 0.8, power=80.0, col=(0.7, 0.75, 1.0), r=0.6, name="moon fill")
    s.model("modular_electricity_poles", at=tuple(s.at(0.5, d0 + 4.5)), yaw=0, scale=1.0)
    s._caused = getattr(s, "_caused", set())
    s.act([(0.0, "look", car["root"]), (0.03, "face", "surprised"), (0.2, "whoa"), (0.45, "look", last), (0.5, "face", "alarmed"), (0.8, "look", "lens"), (0.84, "face", "wry")])
    s.happens("at night by a railway under an orange sodium lamp, a man in a dark hoodie stands in the open door of a rust-red boxcar packed with orange shoe boxes and flings them out one after another; they sail down and land in a heap on the gravel beside him, and he catches the last one in his hands", _meshes(thief["root"]) + heap + [held], 0.05, 0.9, moves=heap + [held])
    return s.done()


def shot2():
    """dusk at a red signal: two freight cars stand coupled beside him, the air hoses hanging in the gap between them,
    joined at their glad hands; he swings up a pair of long bolt cutters and snaps the hose, the halves drop, the air
    blasts out in a white cloud, and sparks spray as the brakes lock on every wheel"""
    s = D.Shot(globals(), "red_signal_coupling_dusk"); s.sky("dawn", sun_az=70)
    s.hero(u=0.28, height=0.3, face_v=0.55, cam_h=1.05, yaw=30)
    FX.ground("gravel", area=(-14, 14, -6, 30), tint="#7A6E62")
    r, f = cam_axes(s)
    side = event_side(s)
    at, fw, rt, yaw, c0 = him(s)
    H = s.hand_point(side, (0.55, 0.7, -0.45), 0.0)              # his hand at the cut: low, out at his side
    out = H - c0; out.z = 0; out.normalize()
    P = H + out * 0.3 - Vector((0, 0, 0.0))                       # the glad hands, where the cutter's jaws close
    W = 0.95; fz = 0.5; L = 3.4
    dP = (P - s.C).dot(f); dD = (c0 - s.C).dot(f)
    face = max(dP + 0.06, dD + 0.3)                                # the cars' near face: behind the hose and clear of him
    G = P + f * (face - dP + W / 2)                                # the gap's middle, on the cars' centre line
    G.z = 0.0
    carA = boxcar("car ahead", col="#3E5A6E", seed=11); lay(carA["root"], tuple(G - r * (L / 2 + 0.14)), r)
    carB = boxcar("car behind", col="#7A3A24", seed=12); lay(carB["root"], tuple(G + r * (L / 2 + 0.14)), r)
    tr = rails(-9, 9, 0.0, -0.06, name="signal track"); lay(tr, tuple(G), r)
    tr2 = rails(-9, 9, 0.0, -0.06, name="far track"); lay(tr2, tuple(G + f * 1.6), r)
    hose = _mat("air hose", "#3A3A3E", rough=0.45); gl = _mat("glad hand brass", "#D0A040", rough=0.3, metal=0.9)
    halves = []
    from mathutils import Quaternion
    for nm, sg in (("ahead", -1), ("behind", 1)):
        E = G + r * (sg * 0.1) + Vector((0, 0, fz - 0.12))
        pv = _E(f"air hose {nm} pivot"); pv.location = tuple(E); pv.rotation_mode = 'QUATERNION'
        q = P + r * (sg * 0.05)
        K.capsule(f"air hose {nm}", tuple(E), tuple(q), 0.03, hose, parent=pv)
        K.box(f"glad hand {nm}", tuple(q), (0.06, 0.05, 0.045), gl, bev=0.01, parent=pv)
        K.cyl(f"angle cock {nm}", tuple(E), 0.025, 0.06, gl, rot=(0, RAD(90), 0), v=12, parent=pv)
        halves.append((pv, E, q))
    t_cut = 0.4
    for pv, E, q in halves:                                        # cut: each half swings down on its own cock and hangs
        d = (q - E); ax = d.cross(Vector((0, 0, 1)));
        if ax.length < 1e-6: ax = Vector((1, 0, 0))
        ax.normalize()
        ang = math.acos(max(-1.0, min(1.0, d.normalized().dot(Vector((0, 0, -1))))))
        for f_ in range(1, s.NF + 1):
            t = (f_ - 1) / D.FPS
            u = max(0.0, min(1.0, (t - s.T(t_cut)) / 0.35))
            e = 1 - (1 - u) ** 3 if u < 1 else 1.0
            wob = 0.12 * math.sin(14 * max(0.0, t - s.T(t_cut) - 0.35)) * math.exp(-3 * max(0.0, t - s.T(t_cut) - 0.35)) if u >= 1 else 0.0
            pv.rotation_quaternion = Quaternion(ax, -(ang * e) - wob); pv.keyframe_insert("rotation_quaternion", frame=f_)
        s._caused = getattr(s, "_caused", set()) | {pv.name}
    # the bolt cutters in his hand, the jaws out along `out`
    hh = _E("cutters in his hand"); hh.rotation_mode = 'XYZ'; hh.rotation_euler = (0, 0, math.atan2(out.y, out.x))
    cut = _E("bolt cutters"); steel = _mat("cutter steel", "#5A5E63", rough=0.3, metal=0.9); grip = _mat("cutter grip red", "#C0201A", rough=0.5)
    for sy in (-1, 1):
        K.capsule("cutter arm", (-0.05, sy * 0.03, 0), (0.22, sy * 0.012, 0), 0.014, steel, parent=cut)
        K.capsule("cutter grip", (-0.04, sy * 0.034, 0), (0.06, sy * 0.03, 0), 0.02, grip, parent=cut)
    jaws = []
    for sy in (-1, 1):
        jw = _E("cutter jaw pivot", parent=cut, loc=(0.22, 0, 0)); jw.rotation_mode = 'XYZ'
        K.box("cutter jaw", (0.27, sy * 0.018, 0), (0.1, 0.024, 0.035), steel, bev=0.006, parent=jw)
        jaws.append((jw, sy))
    cut.parent = hh
    rest = (0.5, 0.72, -0.6)
    s.handle(hh, [(0.0, rest), (0.2, rest), (0.36, H), (0.5, H), (0.72, rest), (1.0, rest)], side=side, back=None, under=0.0, both=False, lead=0.6)
    for jw, sy in jaws:
        s.move(jw, [(0.0, (0.22, 0, 0), (0, 0, sy * 20)), (0.36, (0.22, 0, 0), (0, 0, sy * 20)), (t_cut, (0.22, 0, 0), (0, 0, 0)), (1.0, (0.22, 0, 0), (0, 0, 0))], ease=True, by="hand")
    s.touch = ("cutter jaw:air hose ahead", "cutter jaw:air hose behind", "cutter jaw:glad hand ahead", "cutter jaw:glad hand behind")
    # the air blast, the brakes
    FX.steam(base=tuple(P - Vector((0, 0, 0.2))), w=0.9, h=1.4, dens=9.0, keys=[(0.0, 0.0), (s.T(t_cut), 0.0), (s.T(t_cut) + 0.12, 1.0), (s.T(t_cut) + 1.2, 0.55), (s.T(1.0), 0.25)], name="air blast steam")      # the brake air bursts out of the cut hose
    s._caused = getattr(s, "_caused", set()) | {o.name for o in bpy.data.objects if o.name.startswith("air blast steam")}      # FLOAT: air blown out of the hose
    s.flash(P, t_cut, power=120.0, col=(1.0, 1.0, 1.0), dur=0.15, r=0.2, name="snap")
    for k, car in enumerate((carA, carB)):
        bpy.context.view_layer.update()
        for bx in (-1, 1):
            w = car["root"].matrix_world @ Vector((bx * (L / 2 - 0.55), -W / 2 + 0.12, 0.12))
            FX.embers(origin=tuple(w), n=40, speed=2.0, cone=1.0, size=(0.004, 0.01), t0=s.T(t_cut + 0.03), t1=s.T(t_cut + 0.45), seed=k * 2 + bx, splats=0, period=0.35)
            s.glow(w + Vector((0, 0, 0.05)), power=40.0, col=(1.0, 0.55, 0.2), r=0.12, keys=[(0.0, 0.0), (t_cut, 0.0), (t_cut + 0.03, 1.0), (t_cut + 0.5, 0.6), (0.8, 0.0), (1.0, 0.0)], name=f"brake glow {k} {bx}")
    s._caused = s._caused | {o.name for o in bpy.data.objects if o.name.startswith("embers")}      # FLOAT: sparks are thrown by the locked wheels
    s.shake(t_cut + 0.02, amp=0.03, dur=0.5)
    # the red signal behind the cars, and the yard round it
    sg_ = G + f * 1.15 - r * 1.3
    K.cyl("signal mast", (sg_.x, sg_.y, 1.1), 0.035, 2.2, _mat("mast grey", "#6A6E72", rough=0.4, metal=0.7), v=12)
    K.box("signal head", (sg_.x, sg_.y - 0.02, 2.05), (0.2, 0.12, 0.45), _mat("signal black", "#151515", rough=0.5), bev=0.02)
    K.cyl("signal red", (sg_.x, sg_.y - 0.09, 2.18), 0.05, 0.02, _mat("signal red lamp", "#FF2A1A", rough=0.3, emit=25.0), rot=(RAD(90), 0, 0), v=20)
    K.cyl("signal dark", (sg_.x, sg_.y - 0.09, 2.0), 0.05, 0.02, _mat("signal off", "#1E2A1E", rough=0.3), rot=(RAD(90), 0, 0), v=20)
    s.glow(Vector((sg_.x, sg_.y - 0.3, 2.18)), power=60.0, col=(1.0, 0.12, 0.06), r=0.1, name="red aspect")
    s.model("modular_electricity_poles", at=tuple(G + f * 2.6 + r * 1.5), yaw=0, scale=1.0)
    for k in range(5):
        wh = G + f * 4.5 + r * (-4 + 2.2 * k)
        K.box("far warehouse", (wh.x, wh.y, 1.1), (2.0, 1.2, 2.2), _mat(f"warehouse {k}", ("#8E8A82", "#A49A88", "#7E8A92", "#9A8070", "#B0A898")[k], rough=0.85), bev=0.02)
        K.box("warehouse door", (wh.x, wh.y - 0.61, 0.55), (0.9, 0.02, 1.1), _mat("warehouse door", "#5A6068", rough=0.5, metal=0.4), bev=0.0)
    s.glow(Vector((c0.x, c0.y, 1.4)) - f * 0.9, power=90.0, col=(0.95, 0.8, 0.7), r=0.6, name="dusk fill")
    s.act([(0.0, "look", Vector(P)), (0.03, "face", "determined"), (t_cut + 0.03, "face", "surprised"), (0.55, "look", carB["root"]), (0.6, "face", "alarmed"), (0.82, "look", "lens"), (0.86, "face", "wry")])
    s.happens("at dusk by a red railway signal, two freight cars stand coupled beside him with two black air hoses hanging in the gap, joined in the middle; he swings up long red-handled bolt cutters and snaps the hose; the two halves drop and hang, a white blast of air bursts out, and sparks spray from the locked wheels of both cars", _meshes(cut) + [pv for pv, E, q in halves], t_cut - 0.08, 0.9, moves=_meshes(cut))
    return s.done()


def shot3():
    """inside the dark boxcar in torchlight: orange shoe boxes stacked to the roof down the car and red tool cases in
    a wall beside them; an open tool case sits on a crate at his side; he lifts the drill out of it, points it out
    and pulls the trigger, and the chuck spins up with a spray of sparks off the bit"""
    s = D.Shot(globals(), "inside_boxcar_torchlight"); s.sky("night", sun_az=120)
    s.hero(u=0.3, height=0.36, face_v=0.55, cam_h=0.8, yaw=30)
    r, f = cam_axes(s)
    side = event_side(s)
    at, fw, rt, yaw, c0 = him(s)
    d0 = (c0 - s.C).dot(f)
    # the car round him: plank floor, ribbed steel walls, the roof; the open door behind the lens lets the moon in
    back = c0 + f * 1.05
    fl = FX.ph_mat("weathered_planks", scale=0.5, tint="#7A6650", name="boxcar planks")
    wallm = FX.ph_mat("rusty_corrugated_iron", scale=0.6, tint="#8A5A40", name="boxcar inside wall", paint=True)
    base = c0 - f * 0.3
    K.box("plank deck", tuple(base + f * 0.8 - Vector((0, 0, 0.03))), (0.1, 0.1, 0.06), fl, bev=0.0).scale = (60, 60, 1)
    bw = K.box("back bulkhead", tuple(back + Vector((0, 0, 0.75))), (6.0, 0.05, 1.5), wallm, bev=0.0); bw.rotation_euler = (0, 0, math.atan2(r.y, r.x))
    rf = K.box("roof sheeting", tuple(c0 + f * 0.4 + Vector((0, 0, 1.52))), (6.0, 2.6, 0.04), _mat("roof inside", "#4A3A30", rough=0.8), bev=0.0); rf.rotation_euler = (0, 0, math.atan2(r.y, r.x))
    for sg in (-1, 1):
        ew = K.box("end bulkhead", tuple(c0 + r * (sg * 2.4) + f * 0.4 + Vector((0, 0, 0.75))), (0.05, 2.6, 1.5), wallm, bev=0.0); ew.rotation_euler = (0, 0, math.atan2(r.y, r.x))
    for k in range(25):
        rb = K.box("wall rib", tuple(back - f * 0.03 + r * (-2.4 + 0.2 * k) + Vector((0, 0, 0.75))), (0.03, 0.02, 1.5), _mat("rib steel", "#5A4030", rough=0.6, metal=0.4), bev=0.0); rb.rotation_euler = (0, 0, math.atan2(r.y, r.x))
    rnd = random.Random(31)
    # the haul: walls of shoe boxes to the roof down the far side, a stack of red tool cases at the near end
    for col in range(16):
        for lv in range(14):
            if col < 4 and lv > 9 - col: continue
            p = back - f * (0.14 + 0.18 * (col % 2)) + r * (-0.3 + 0.27 * col) + Vector((0, 0, 0.002 + 0.092 * lv))
            b = shoe_box(f"stacked box {col} {lv}", seed=col * 31 + lv)
            _put(b, tuple(p), yaw=math.degrees(math.atan2(r.y, r.x)) + rnd.uniform(-3, 3))
    for k in range(10):
        p = back - f * 0.25 + r * (-1.5 + 0.33 * (k % 3)) + Vector((0, 0, 0.002 + 0.105 * (k // 3)))
        tc = tool_case(f"case stack {k}", seed=k); _put(tc, tuple(p), yaw=math.degrees(math.atan2(r.y, r.x)) + rnd.uniform(-4, 4))
    # the open case on a crate at his side, the drill lying in it
    rest = s.hand_point(side, (0.6, 0.85, -0.62), 0.0)
    sd = rest - c0; sd.z = 0; sd.normalize()
    cz = rest.z - 0.055
    crate_c = rest + sd * 0.1
    wood = FX.ph_mat("weathered_planks", scale=0.3, tint="#B08A5C", name="crate wood")
    cr = K.box("crate", (crate_c.x, crate_c.y, cz / 2), (0.36, 0.3, cz), wood, bev=0.01); cr.rotation_euler = (0, 0, math.atan2(sd.y, sd.x))
    for zz in (cz * 0.3, cz * 0.75): K.box("crate slat", (crate_c.x, crate_c.y, zz), (0.37, 0.31, 0.03), _mat("crate dark", "#7A5A38", rough=0.8), bev=0.003).rotation_euler = (0, 0, math.atan2(sd.y, sd.x))
    case = _E("open case")
    K.box("open case tray", (0, 0, 0.02), (0.3, 0.2, 0.04), _mat("tool case red", "#B8191C", rough=0.4), bev=0.01, parent=case)
    K.box("open case foam", (0, 0, 0.041), (0.27, 0.17, 0.004), _mat("case foam", "#1E1E20", rough=0.9), bev=0.0, parent=case)
    lid = K.box("open case lid", (0, 0.11, 0.12), (0.3, 0.02, 0.2), _mat("tool case red", "#B8191C", rough=0.4), bev=0.01, parent=case)
    _put(case, (crate_c.x, crate_c.y, cz), yaw=math.degrees(math.atan2(sd.y, sd.x)) - 90)
    # the drill, built along +X with its grip at the origin
    hh = _E("drill in his hand"); hh.rotation_mode = 'XYZ'; hh.rotation_euler = (0, 0, math.atan2(sd.y, sd.x))
    dr = _E("drill")
    red = _mat("drill red", "#C41E1A", rough=0.35); blk = _mat("drill black", "#151515", rough=0.5); st = _mat("bit steel", "#C8CCD0", rough=0.2, metal=1.0)
    K.box("drill grip", (0, 0, 0.0), (0.035, 0.03, 0.09), blk, bev=0.01, parent=dr)
    K.box("drill body", (0.03, 0, 0.06), (0.14, 0.045, 0.06), red, bev=0.015, parent=dr)
    K.box("drill battery", (0.0, 0, -0.06), (0.07, 0.05, 0.035), red, bev=0.008, parent=dr)
    K.box("drill trigger", (0.025, 0, 0.02), (0.012, 0.012, 0.02), blk, bev=0.003, parent=dr)
    ch = _E("drill chuck", parent=dr, loc=(0.1, 0, 0.06)); ch.rotation_mode = 'XYZ'
    K.cyl("drill chuck body", (0.12, 0, 0.06), 0.02, 0.05, blk, rot=(0, RAD(90), 0), v=16, parent=ch)
    for k in range(3): K.box("chuck rib", (0.12, 0.02 * math.cos(2.1 * k), 0.06 + 0.02 * math.sin(2.1 * k)), (0.045, 0.006, 0.006), _mat("chuck rib", "#444444", rough=0.4), bev=0.0, parent=ch)
    K.cyl("drill bit", (0.18, 0, 0.06), 0.006, 0.08, st, rot=(0, RAD(90), 0), v=10, parent=ch)
    K.box("bit flute", (0.18, 0, 0.066), (0.07, 0.002, 0.004), _mat("bit flute", "#7A7E82", rough=0.3, metal=1.0), bev=0.0, parent=ch)
    dr.scale = (1.7, 1.7, 1.7); dr.parent = hh
    t_up, t_rev = 0.32, 0.5
    s.handle(hh, [(0.0, Vector((rest.x, rest.y, cz + 0.19))), (0.16, Vector((rest.x, rest.y, cz + 0.19))), (t_up, (0.6, 0.85, -0.12)), (1.0, (0.6, 0.85, -0.12))], side=side, back=None, under=0.0, both=False, lead=0.6)
    for f_ in range(1, s.NF + 1):
        t = (f_ - 1) / D.FPS; u = max(0.0, t - s.T(t_rev))
        ch.rotation_euler = (40.0 * u * min(1.0, u / 0.3), 0, 0); ch.keyframe_insert("rotation_euler", frame=f_)
    s._caused = getattr(s, "_caused", set()) | {ch.name}      # the motor turns the chuck
    bpy.context.view_layer.update()
    s.sc.frame_set(int(s.T(t_rev + 0.1) * D.FPS) + 1); bpy.context.view_layer.update()
    tip = ch.matrix_world @ Vector((0.22, 0, 0.06)); s.sc.frame_set(1)
    # the floor of the car: boxes knocked down and torn open, a pry bar, cut strapping, scraps of packing paper
    for k, (pu, pv, rz) in enumerate([(0.06, 0.24, 20), (0.22, 0.17, -35), (0.66, 0.2, 60), (0.84, 0.28, -10), (0.94, 0.15, 40), (0.03, 0.33, 15)]):
        q = s.spot(pu, pv, 0.002); b = shoe_box(f"floor box {k}", seed=90 + k)
        _put(b, tuple(q), yaw=rz + 13 * k)
    paper = _mat("packing paper", "#D8CDB8", rough=0.9)
    for k in range(22):
        q = s.spot(0.02 + 0.045 * k, 0.02 + 0.3 * (((k * 5) % 11) / 10.0), 0.004)
        K.box("packing scrap", tuple(q), (0.06 + 0.02 * (k % 3), 0.04, 0.004), paper, bev=0.0).rotation_euler = (RAD(6 * (k % 4)), 0, RAD(37 * k))
    q = s.spot(0.33, 0.14, 0.012); K.box("pry bar", tuple(q), (0.55, 0.022, 0.022), _mat("pry bar", "#2A2C30", rough=0.4, metal=0.8), bev=0.004).rotation_euler = (0, 0, RAD(25))
    strap = _mat("cut strap", "#2E5FA8", rough=0.5)
    for k in range(6):
        q = s.spot(0.55 + 0.07 * k, 0.12 + 0.04 * math.sin(k), 0.003); K.box("cut strap", tuple(q), (0.18, 0.016, 0.003), strap, bev=0.0).rotation_euler = (0, 0, RAD(50 * k))
    # the roof: steel carlines across it and a caged bulb hanging off one
    for k in range(9):
        cl = K.box("roof carline", tuple(c0 + f * 0.4 + r * (-2.0 + 0.5 * k) + Vector((0, 0, 1.48))), (0.05, 2.6, 0.06), _mat("rib steel", "#5A4030", rough=0.6, metal=0.4), bev=0.0); cl.rotation_euler = (0, 0, math.atan2(r.y, r.x))
    bulb_at = c0 + f * 0.55 + r * 0.25 + Vector((0, 0, 1.18))
    K.cyl("bulb cord", tuple(bulb_at + Vector((0, 0, 0.15))), 0.005, 0.3, _mat("cord", "#111111"), v=8)
    K.cyl("bulb cage", tuple(bulb_at), 0.045, 0.09, _mat("cage", "#3A3A3A", rough=0.5, metal=0.6), v=12)
    s.glow(bulb_at - Vector((0, 0, 0.03)), power=40.0, col=(1.0, 0.75, 0.45), r=0.03, name="hanging bulb")
    FX.embers(origin=tuple(tip), n=30, speed=1.2, cone=1.4, size=(0.003, 0.007), t0=s.T(t_rev + 0.04), t1=s.T(0.85), seed=4, splats=0, period=0.3)
    s._caused = s._caused | {o.name for o in bpy.data.objects if o.name.startswith("embers")}      # FLOAT: sparks thrown off the spinning bit
    s.glow(tip, power=6.0, col=(1.0, 0.7, 0.3), r=0.03, keys=[(0.0, 0.0), (t_rev, 0.0), (t_rev + 0.04, 1.0), (0.85, 1.0), (0.9, 0.0), (1.0, 0.0)], name="bit sparks")
    # the light: a work lamp on the cases, and the moon through the door behind the lens
    s.model("Lantern_01", at=tuple(back - f * 0.3 + r * -1.0 + Vector((0, 0, 0.32))), yaw=0, scale=0.8)
    s.glow(back - f * 0.5 + r * -0.9 + Vector((0, 0, 0.55)), power=80.0, col=(1.0, 0.8, 0.5), r=0.08, name="lantern")
    s.glow(Vector((c0.x, c0.y, 1.0)) - f * 1.0, power=140.0, col=(0.6, 0.7, 1.0), r=0.5, name="moon through the door")
    s.glow(c0 + sd * 0.5 + f * 0.2 + Vector((0, 0, 0.9)), power=60.0, col=(1.0, 0.85, 0.6), r=0.2, name="torch")
    s.act([(0.0, "look", case), (0.04, "face", "surprised"), (t_up, "look", hh), (t_rev, "face", "happy"), (0.75, "look", "lens"), (0.8, "face", "wry")])
    s.happens("inside a dark boxcar by lantern and moonlight, orange shoe boxes are stacked to the roof down the whole car and red power-tool cases are piled at the end; he lifts a red cordless drill out of an open case on a crate beside him, points it out and pulls the trigger, and the chuck spins up with sparks flying off the bit", _meshes(dr), 0.15, 0.9, moves=_meshes(dr))
    return s.done()


def _torus(name, loc, R, r, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=40, minor_segments=10, location=tuple(loc), rotation=rot)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o


def cash_brick(name, s=1.0):
    """a banded brick of hundreds: a green-grey block with a paper band round its middle. Origin at its base."""
    root = _E(name); w, d, h = 0.16 * s, 0.07 * s, 0.045 * s
    K.box(name + " notes", (0, 0, h / 2), (w, d, h), _mat("cash notes", "#9DB08A", rough=0.75), bev=0.004, parent=root)
    K.box(name + " band", (0, 0, h / 2), (0.03 * s, d + 0.003, h + 0.003), _mat("cash band", "#E8D9A8", rough=0.6), bev=0.0, parent=root)
    return root


def shot4():
    """the stash garage at night, lit by a ring light: shoe boxes stacked to the rafters behind him and banded cash
    piled on a table at his side; he poses with a fan of hundreds and presses the shutter button, the ring light
    flashes on every press, and on the TV on the wall a group chat fills up with the photos as they post"""
    s = D.Shot(globals(), "stash_garage_ring_light"); s.sky("night", sun_az=200)
    s.hero(u=0.32, height=0.34, face_v=0.55, cam_h=0.78, yaw=26)
    r, f = cam_axes(s)
    side = event_side(s); other = "L" if side == "R" else "R"
    at, fw, rt, yaw, c0 = him(s)
    ry = math.atan2(r.y, r.x)
    back = c0 + f * 1.3
    conc = FX.ph_mat("worn_asphalt", scale=0.6, tint="#7E7A76", name="garage concrete")
    K.box("garage slab", tuple(c0 + f * 0.6 - Vector((0, 0, 0.03))), (0.1, 0.1, 0.06), conc, bev=0.0).scale = (60, 60, 1)
    blk = FX.ph_mat("white_rough_plaster", scale=0.5, tint="#B8B0A4", name="garage block wall")
    bw = K.box("garage back wall", tuple(back + Vector((0, 0, 1.0))), (6.0, 0.06, 2.0), blk, bev=0.0); bw.rotation_euler = (0, 0, ry)
    for k in range(10):          # block courses
        K.box("block course", tuple(back - f * 0.035 + Vector((0, 0, 0.2 * k + 0.1))), (6.0, 0.006, 0.008), _mat("mortar", "#8A847C", rough=0.9), bev=0.0).rotation_euler = (0, 0, ry)
    K.box("garage ceiling", tuple(c0 + f * 0.5 + Vector((0, 0, 1.66))), (6.0, 3.0, 0.03), _mat("ceiling board", "#6A5E52", rough=0.9), bev=0.0).rotation_euler = (0, 0, ry)
    for k in range(8):
        K.box("purlin", tuple(c0 + f * (-0.6 + 0.3 * k) + Vector((0, 0, 1.61))), (6.0, 0.04, 0.05), _mat("rafter pine", "#A07A50", rough=0.8), bev=0.003).rotation_euler = (0, 0, ry)
    for k in range(2):
        fx_ = c0 + f * (0.2 + 0.6 * k) + r * (-0.2 + 0.7 * k) + Vector((0, 0, 1.42))
        K.box("shop light housing", tuple(fx_), (0.6, 0.08, 0.03), _mat("shop light white", "#D8D8D2", rough=0.4, metal=0.3), bev=0.004).rotation_euler = (0, 0, ry)
        K.box("shop light tube", tuple(fx_ - Vector((0, 0, 0.02))), (0.56, 0.03, 0.012), _mat("tube glow", "#F4F0E0", emit=3.0), bev=0.0).rotation_euler = (0, 0, ry)
        for sx in (-0.25, 0.25): K.cyl("light chain", tuple(fx_ + r * sx + Vector((0, 0, 0.1))), 0.003, 0.2, _mat("chain", "#555555", metal=0.8), v=6)
    s.glow(c0 + f * 0.2 + Vector((0, 0, 1.3)), power=30.0, col=(0.9, 0.95, 1.0), r=0.3, name="shop light lamp")
    for k in range(13):
        K.box("rafter", tuple(c0 + f * 0.5 + r * (-1.8 + 0.3 * k) + Vector((0, 0, 1.55))), (0.05, 2.8, 0.09), _mat("rafter pine", "#A07A50", rough=0.8), bev=0.004).rotation_euler = (0, 0, ry)
    # the haul behind him: a wall of shoe boxes on pallets, tool cases on a steel shelf
    rnd = random.Random(44)
    for col in range(12):
        for lv in range(11 - (col % 3)):
            p = back - f * (0.16 + 0.17 * (col % 2)) + r * (-1.4 + 0.25 * col) + Vector((0, 0, 0.06 + 0.092 * lv))
            if abs((p - c0).dot(r)) < 0.35 and lv < 7: continue
            b = shoe_box(f"stash box {col} {lv}", seed=200 + col * 13 + lv); _put(b, tuple(p), yaw=math.degrees(ry) + rnd.uniform(-4, 4))
    for k in range(4):
        K.box("pallet", tuple(back - f * 0.25 + r * (-1.2 + 0.75 * k) + Vector((0, 0, 0.03))), (0.7, 0.4, 0.06), FX.ph_mat("weathered_planks", scale=0.3, tint="#B08A5C", name="pallet wood"), bev=0.004).rotation_euler = (0, 0, ry)
    sh0 = back - f * 0.2 + r * 1.75
    for z in (0.05, 0.4, 0.75, 1.1):
        K.box("shelf deck", tuple(sh0 + Vector((0, 0, z))), (0.8, 0.3, 0.02), _mat("shelf steel", "#3A4048", rough=0.5, metal=0.6), bev=0.0).rotation_euler = (0, 0, ry)
        for k in range(2):
            tc = tool_case(f"shelf case {z} {k}", seed=int(z * 10) + k); _put(tc, tuple(sh0 + r * (-0.17 + 0.34 * k) + Vector((0, 0, z + 0.01))), yaw=math.degrees(ry))
    for sx in (-0.38, 0.38):
        for sy in (-0.13, 0.13): K.box("shelf post", tuple(sh0 + r * sx + f * sy + Vector((0, 0, 0.6))), (0.02, 0.02, 1.2), _mat("shelf steel", "#3A4048"), bev=0.0)
    # the TV on the wall, the group chat on it
    tv_c = back - f * 0.05 + r * 0.55 + Vector((0, 0, 1.08))
    tv = K.box("wall tv", tuple(tv_c), (0.9, 0.04, 0.52), _mat("tv bezel", "#0C0C0E", rough=0.3), bev=0.006); tv.rotation_euler = (0, 0, ry)
    K.box("tv screen", tuple(tv_c - f * 0.021), (0.86, 0.004, 0.48), _mat("chat dark", "#14181E", rough=0.3, emit=0.6), bev=0.0).rotation_euler = (0, 0, ry)
    # the table at his side: cash bricks and the shutter button
    rest = s.hand_point(side, (0.5, 0.75, -0.62), 0.0)
    sd = rest - c0; sd.z = 0; sd.normalize()
    tz = rest.z - 0.04
    tc_ = rest + sd * 0.27; tc_.z = 0.0
    tbl = K.box("table top", (tc_.x, tc_.y, tz - 0.015), (0.5, 0.34, 0.03), FX.ph_mat("weathered_planks", scale=0.3, tint="#8A6A48", name="table wood"), bev=0.006); tbl.rotation_euler = (0, 0, math.atan2(sd.y, sd.x))
    sp = Vector((-sd.y, sd.x, 0))
    for a in (-1, 1):
        for b in (-1, 1): K.box("table leg", tuple(tc_ + sd * (a * 0.2) + sp * (b * 0.13) + Vector((0, 0, (tz - 0.03) / 2))), (0.03, 0.03, tz - 0.03), _mat("table leg", "#3A2A1C"), bev=0.0)
    for k in range(9):
        cb = cash_brick(f"cash brick {k}"); _put(cb, tuple(tc_ + sd * (0.04 + 0.08 * (k % 3)) + sp * (0.085 - 0.17 * (k // 3 % 2)) + Vector((0, 0, tz + 0.046 * (k // 6)))), yaw=math.degrees(math.atan2(sd.y, sd.x)) + 90 + rnd.uniform(-3, 3))
    btn = _E("shutter button")
    K.box("button base", (0, 0, 0.04), (0.07, 0.07, 0.08), _mat("remote black", "#151515", rough=0.4), bev=0.006, parent=btn)
    K.cyl("button cap", (0, 0, 0.086), 0.022, 0.014, _mat("button red", "#D0201C", rough=0.3), v=20, parent=btn)
    bp_ = rest + sd * 0.05; _put(btn, (bp_.x, bp_.y, tz), yaw=0)
    presses = [0.4, 0.55, 0.7]
    s.press(btn, presses, side=side)
    # a banded brick of hundreds on a stack of boxes at his other side; he picks it up and holds it by his face for the photo
    rest2 = s.hand_point(other, (0.5, 0.75, -0.6), 0.0)
    sd2 = rest2 - c0; sd2.z = 0; sd2.normalize()
    col_ = rest2 + sd2 * 0.2
    nlv = max(1, int(round((rest2.z - 0.004) / 0.092))); kz = (rest2.z - 0.004) / (0.092 * nlv)      # boxes stretched a touch so the top lands at his hand
    for lv in range(nlv):
        bx = shoe_box(f"side stack {lv}", seed=600 + lv); _put(bx, (col_.x, col_.y, 0.002 + 0.092 * kz * lv), yaw=math.degrees(math.atan2(sd2.y, sd2.x)) + 90 + 3 * (lv % 2)); bx.scale = (1.0, 1.0, kz)
    top2 = Vector((rest2.x + sd2.x * 0.05, rest2.y + sd2.y * 0.05, 0.004 + 0.092 * kz * nlv))
    fan = _E("brick in his hand")                                     # he holds it by its near end
    br = cash_brick("brick he poses with", s=1.25)
    fan.location = top2; br.parent = fan; br.location = tuple(sd2 * 0.075); br.rotation_euler = (0, 0, ry); bpy.context.view_layer.update()
    s.handle(fan, [(0.0, top2), (0.15, top2), (0.32, (0.55, 0.5, 0.05)), (1.0, (0.55, 0.5, 0.05))], side=other, back=None, under=0.0, both=False, lead=0.7)
    # the ring light on its stand, the phone in its middle, out at frame right facing him
    rl = tc_ + sd * 0.5 + f * 0.2 + Vector((0, 0, 0.72))
    face_dir = (c0 + Vector((0, 0, 0.62))) - rl; face_dir.z = 0; face_dir.normalize(); face_dir = (face_dir - f * 0.9).normalized()
    ring_m = _mat("ring light", "#FFF6E8", rough=0.3, emit=2.0)
    ring = _torus("ring light", rl, 0.16, 0.018, ring_m, rot=(RAD(90), 0, math.atan2(face_dir.y, face_dir.x) + RAD(90)))
    K.cyl("ring stand", tuple(rl - Vector((0, 0, 0.36))), 0.01, 0.56, _mat("stand black", "#1A1A1A", rough=0.4, metal=0.5), v=10)
    for k in range(3):
        a = 2.1 * k; K.box("stand leg", tuple(rl + Vector((0.09 * math.cos(a), 0.09 * math.sin(a), -0.6))), (0.2, 0.012, 0.012), _mat("stand black", "#1A1A1A"), bev=0.0).rotation_euler = (0, RAD(-25), a)
    for k in range(3): K.box("stand foot", tuple(Vector((rl.x + 0.17 * math.cos(2.1 * k), rl.y + 0.17 * math.sin(2.1 * k), 0.01))), (0.03, 0.03, 0.02), _mat("stand black", "#1A1A1A"), bev=0.0)
    ph = K.box("phone on the ring", tuple(rl + face_dir * 0.005), (0.075, 0.008, 0.15), _mat("phone black", "#0A0A0C", rough=0.2), bev=0.008); ph.rotation_euler = (0, 0, math.atan2(face_dir.y, face_dir.x) + RAD(90))
    ring_keys = [(0.0, 0.25)]
    for t in presses: ring_keys += [(t - 0.005, 0.25), (t + 0.005, 1.0), (t + 0.06, 0.25)]
    s.glow(rl + face_dir * 0.05, power=40.0, col=(1.0, 0.95, 0.88), r=0.16, keys=ring_keys, name="ring light lamp")
    for i, t in enumerate(presses):
        s.flash(rl + face_dir * 0.1, t + 0.005, power=500.0, col=(1.0, 0.97, 0.92), dur=0.25, r=0.18, name=f"shutter flash {i}")
    # the chat on the TV: a bubble with a photo pops up for each press, hearts under it
    for i, t in enumerate(presses):
        bub = _E(f"chat post {i}")
        bp = tv_c - f * 0.026 + r * (0.18 - 0.08 * (i % 2)) + Vector((0, 0, 0.13 - 0.14 * i))
        K.box(f"chat bubble {i}", (0, 0, 0), (0.42, 0.003, 0.12), _mat("chat bubble", "#2E8B57", rough=0.4, emit=0.8), bev=0.0, parent=bub)
        K.box(f"chat photo {i}", (-0.12, -0.003, 0.0), (0.14, 0.003, 0.1), _mat(f"chat photo {i}", ["#E8641C", "#9DB08A", "#C94F12"][i], rough=0.4, emit=0.9), bev=0.0, parent=bub)
        for h in range(3 + i):
            K.box(f"chat heart {i} {h}", (0.02 + 0.04 * h, -0.003, -0.03), (0.025, 0.003, 0.025), _mat("chat heart", "#E0245E", emit=1.2), bev=0.0, parent=bub).rotation_euler = (0, RAD(45), 0)
        _put(bub, tuple(bp), yaw=math.degrees(ry))
        s.appear(bub, t + 0.03)
    s.glow(tv_c - f * 0.3, power=25.0, col=(0.6, 0.8, 1.0), r=0.3, name="tv spill")
    s.glow(back - f * 0.6 + r * -1.3 + Vector((0, 0, 1.4)), power=60.0, col=(1.0, 0.85, 0.6), r=0.3, name="shop bulb")
    # the floor: a duffel, a knocked-over box, a dropped brick, a stack of tyres and a box pile in the near corner
    q = s.spot(0.1, 0.22, 0.0); K.box("duffel", (q.x, q.y, 0.07), (0.34, 0.16, 0.14), _mat("duffel black", "#1C1C20", rough=0.8), bev=0.05).rotation_euler = (0, 0, RAD(30))
    q = s.spot(0.86, 0.26, 0.002); _put(shoe_box("box on the floor", seed=77), tuple(q), yaw=55)
    q = s.spot(0.6, 0.2, 0.002); _put(cash_brick("dropped brick"), tuple(q), yaw=12)
    q = s.spot(0.97, 0.36, 0.0)
    for k in range(3): K.cyl("tyre", (q.x, q.y, 0.04 + 0.08 * k), 0.15, 0.075, _mat("tyre rubber", "#151515", rough=0.85), v=28)
    q = s.spot(0.02, 0.36, 0.0)
    for k in range(6): _put(shoe_box(f"corner box {k}", seed=300 + k), tuple(q + r * (0.26 * (k % 2)) + Vector((0, 0, 0.092 * (k // 2)))), yaw=math.degrees(ry) + 4 * k)
    for k, (pu, pv, yw) in enumerate([(0.52, 0.17, 20), (0.42, 0.3, -15), (0.74, 0.2, 40), (0.8, 0.38, 5), (0.2, 0.2, -30)]):
        q = s.spot(pu, pv, 0.002); _put(shoe_box(f"loose box {k}", seed=400 + k), tuple(q), yaw=yw)
    cord = _mat("extension cord", "#E8B623", rough=0.5)
    pts_ = [s.spot(0.25 + 0.06 * k, 0.17 + 0.04 * math.sin(0.9 * k), 0.008) for k in range(10)]
    for a_, b_ in zip(pts_, pts_[1:]): K.capsule("extension cord", tuple(a_), tuple(b_), 0.008, cord)
    paper = _mat("packing paper", "#D8CDB8", rough=0.9)
    for k in range(16):
        q = s.spot(0.05 + 0.06 * k, 0.04 + 0.32 * (((k * 7) % 11) / 10.0), 0.004)
        K.box("tissue scrap", tuple(q), (0.07, 0.05, 0.004), paper, bev=0.0).rotation_euler = (RAD(5 * (k % 3)), 0, RAD(41 * k))
    s.glow(c0 - f * 0.3 + Vector((0, 0, 0.9)), power=25.0, col=(1.0, 0.85, 0.65), r=0.4, name="floor fill")
    s.act([(0.0, "look", "lens"), (0.05, "face", "pleased"), (0.28, "look", ph), (0.5, "face", "happy"), (0.75, "look", "lens")])
    s.happens("in a garage stacked to the rafters with orange shoe boxes, he poses with a banded brick of hundred-dollar bills and presses a shutter button on the cash-covered table; the ring light flashes each time and the photos pop up in a group chat on the TV on the wall", [btn] + [o for o in bpy.data.objects if o.name.startswith("chat post")], 0.25, 0.9, moves=[btn])
    return s.done()


def shot5():
    """a quiet street at sunrise, the stash house: he drives a short steel door ram into its front door, the door bursts
    in off its frame in a burst of splinters, and the stacked shoe boxes inside topple into the hall; an unmarked SUV
    with its lights flashing and two agents in raid jackets wait on the drive behind him"""
    s = D.Shot(globals(), "morning_raid_driveway"); s.sky("dawn", sun_az=-60)
    s.hero(u=0.28, height=0.32, face_v=0.54, cam_h=0.72, yaw=40)
    FX.ground("lawn", area=(-14, 14, -6, 30))
    r, f = cam_axes(s)
    at, fw, rt, yaw, c0 = him(s)
    ry = math.atan2(r.y, r.x)
    # the ram: a short steel door ram carried by the grip on its back, swung in one hand at his side, nose to the door
    side = event_side(s)
    n_ = (-r - f * 1.3).normalized()                                 # the door faces him and, more, the lens: the hall is seen through it
    fw = -n_                                                         # into the house, the way the ram drives
    tv_ = Vector((-fw.y, fw.x, 0))                                   # along the house front
    if tv_.dot(f) < 0: tv_ = -tv_                                    # +tv_ runs away from the lens, behind him
    RL = 0.28
    ram = _E("battering ram"); ram.rotation_mode = 'XYZ'
    steel = _mat("ram steel", "#2B2F33", rough=0.4, metal=0.8)
    K.cyl("ram tube", (0.02, 0, -0.06), 0.04, RL, steel, rot=(0, RAD(90), 0), v=20, parent=ram)
    K.cyl("ram nose", (0.02 + RL / 2 + 0.01, 0, -0.06), 0.046, 0.025, _mat("ram nose", "#C8A020", rough=0.4, metal=0.6), rot=(0, RAD(90), 0), v=20, parent=ram)
    K.cyl("ram tail", (0.02 - RL / 2 - 0.006, 0, -0.06), 0.044, 0.014, steel, rot=(0, RAD(90), 0), v=20, parent=ram)
    K.box("ram grip", (0, 0, -0.005), (0.07, 0.016, 0.016), _mat("ram grip black", "#151515", rough=0.7), bev=0.004, parent=ram)
    for x in (-0.035, 0.035): K.box("ram grip post", (x, 0, -0.03), (0.014, 0.014, 0.04), steel, bev=0.003, parent=ram)
    ram.rotation_euler = (0, 0, math.atan2(fw.y, fw.x)); bpy.context.view_layer.update()
    t_back, t_hit = 0.3, 0.4
    hold = (0.45, 0.72, -0.5); back_ = (0.3, 0.8, -0.45); hit = (0.8, 0.85, -0.42)
    s.handle(ram, [(0.0, hold), (0.14, hold), (t_back, back_), (t_hit, hit), (0.5, (0.72, 0.82, -0.44)), (1.0, (0.66, 0.8, -0.46))], side=side, back=None, under=0.0, both=False, lead=0.6)
    s.sc.frame_set(int(s.T(t_hit) * D.FPS) + 1); bpy.context.view_layer.update()
    tip = ram.matrix_world @ Vector((0.02 + RL / 2 + 0.025, 0, -0.06)); s.sc.frame_set(1); bpy.context.view_layer.update()
    Dc = Vector((tip.x, tip.y, 0)) - fw * 0.02 - tv_ * 0.06          # the door's foot: its face (set 0.08 into the wall) under the nose, the nose a little toward the latch
    DW, DH, ST = 0.46, 0.98, 0.06
    plaster = FX.ph_mat("white_rough_plaster", scale=0.6, tint="#E8D8BE", name="stucco")
    wy = math.atan2(tv_.y, tv_.x)
    for sg, ln in ((1, 3.2), (-1, 0.5)):
        seg = K.box("stucco front wall", tuple(Dc + fw * 0.04 + tv_ * sg * (DW / 2 + ln / 2) + Vector((0, 0, 0.8))), (ln, 0.08, 1.6), plaster, bev=0.0); seg.rotation_euler = (0, 0, wy)
    K.box("stucco front wall", tuple(Dc + fw * 0.04 + Vector((0, 0, ST + DH + (1.6 - ST - DH) / 2))), (DW + 0.02, 0.08, 1.6 - ST - DH), plaster, bev=0.0).rotation_euler = (0, 0, wy)
    K.box("eave", tuple(Dc + fw * 0.0 + tv_ * 1.3 + Vector((0, 0, 1.64))), (4.4, 0.3, 0.08), _mat("eave white", "#F2EEE6", rough=0.6), bev=0.01).rotation_euler = (0, 0, wy)
    K.box("roof tiles", tuple(Dc + fw * 0.2 + tv_ * 1.3 + Vector((0, 0, 1.78))), (4.4, 0.6, 0.2), FX.ph_mat("rusty_painted_metal", scale=0.5, tint="#8A4A34", name="roof tile"), bev=0.0).rotation_euler = (RAD(-20) * 0, 0, wy)
    trim = _mat("door trim", "#F4F0E8", rough=0.5)
    for sg in (-1, 1): K.box("door frame", tuple(Dc - fw * 0.005 + tv_ * sg * (DW / 2 + 0.02) + Vector((0, 0, ST + DH / 2))), (0.04, 0.1, DH), trim, bev=0.004).rotation_euler = (0, 0, wy)
    K.box("door head", tuple(Dc - fw * 0.005 + Vector((0, 0, ST + DH + 0.02))), (DW + 0.08, 0.1, 0.04), trim, bev=0.004).rotation_euler = (0, 0, wy)
    K.box("front step", tuple(Dc - fw * 0.07 + Vector((0, 0, ST / 2))), (DW + 0.2, 0.14, ST), _mat("step concrete", "#A8A29A", rough=0.85), bev=0.008).rotation_euler = (0, 0, wy)
    # the hinge on the far side from the lens; it opens IN
    e1, e2 = Dc + tv_ * (DW / 2), Dc - tv_ * (DW / 2)
    hs = -1 if (e1 - s.C).length > (e2 - s.C).length else 1      # the hinge on the near jamb: the door folds against the near hall wall, out of the way of the view in
    H = Dc + tv_ * (hs * DW / 2)
    H = H + fw * 0.1
    piv = _E("door hinge", loc=(H.x, H.y, 0.0)); piv.rotation_mode = 'XYZ'
    dm = _mat("door navy", "#23344E", rough=0.45)
    door = K.box("front door", tuple(Dc + fw * 0.1 + Vector((0, 0, ST + DH / 2))), (DW - 0.01, 0.04, DH - 0.01), dm, bev=0.006, parent=piv); door.rotation_euler = (0, 0, wy)
    for zz in (0.3, 0.7):
        K.box("door panel", tuple(Dc + fw * 0.078 + Vector((0, 0, ST + DH * zz))), (DW * 0.7, 0.006, DH * 0.3), _mat("door panel", "#1C2A40", rough=0.5), bev=0.004, parent=piv).rotation_euler = (0, 0, wy)
    K.sph("door knob", tuple(Dc - tv_ * (hs * DW * 0.38) + fw * 0.065 + Vector((0, 0, ST + DH * 0.47))), 0.02, _mat("knob brass", "#C8A050", rough=0.25, metal=1.0), parent=piv, seg=12, ring=8)
    c = Dc - H; sgn = 1 if (-c.y * fw.x + c.x * fw.y) > 0 else -1
    s.move(piv, [(0.0, piv.location, (0, 0, 0)), (t_hit, piv.location, (0, 0, 0)), (t_hit + 0.07, piv.location, (0, 0, sgn * 86)), (t_hit + 0.17, piv.location, (0, 0, sgn * 80)), (1.0, piv.location, (0, 0, sgn * 81))], ease=False, by="hinge")
    # the hall inside, and the boxes stacked behind the door on the latch side that topple when it bursts
    K.box("hall floor", tuple(Dc + fw * 0.6 + Vector((0, 0, ST - 0.005))), (DW + 0.6, 1.1, 0.01), FX.ph_mat("wood_floor", scale=0.4, name="hall wood"), bev=0.0).rotation_euler = (0, 0, wy)
    K.box("hall back wall", tuple(Dc + fw * 1.1 + Vector((0, 0, 0.8))), (DW + 0.6, 0.04, 1.6), _mat("hall wall", "#7A6E62", rough=0.8), bev=0.0).rotation_euler = (0, 0, wy)
    K.box("hall ceiling", tuple(Dc + fw * 0.6 + Vector((0, 0, ST + DH + 0.06))), (DW + 0.6, 1.1, 0.02), _mat("hall ceiling", "#5A5048", rough=0.9), bev=0.0).rotation_euler = (0, 0, wy)
    for sg in (-1, 1): K.box("hall side", tuple(Dc + fw * 0.6 + tv_ * sg * (DW / 2 + 0.3) + Vector((0, 0, 0.8))), (0.04, 1.1, 1.6), _mat("hall wall", "#7A6E62"), bev=0.0).rotation_euler = (0, 0, wy)
    latch = -hs
    for k in range(40):
        col, lv = k % 4, k // 4
        p = Dc + fw * 0.92 + tv_ * (-0.36 + 0.25 * col) + Vector((0, 0, ST + 0.002 + 0.092 * lv))
        _put(shoe_box(f"hall stack {k}", seed=500 + k), tuple(p), yaw=math.degrees(wy) + 2 * (k % 3))
    for k in range(27):                                              # down the hall wall the lens looks at, past where the door folds
        col, lv = k % 3, k // 3
        p = Dc + fw * (0.6 + 0.16 * col) - tv_ * (DW / 2 + 0.17) + Vector((0, 0, ST + 0.002 + 0.092 * lv))
        _put(shoe_box(f"hall side stack {k}", seed=560 + k), tuple(p), yaw=math.degrees(wy) + 90 + 2 * (k % 3))
    rnd = random.Random(9)
    for k in range(6):
        b = shoe_box(f"toppling box {k}", seed=520 + k); b.rotation_mode = 'XYZ'
        a0 = Dc + fw * (0.34 + 0.04 * k) + tv_ * (latch * 0.15) + Vector((0, 0, ST + 0.002 + 0.092 * k))
        a1 = Dc + fw * (0.22 + 0.2 * (k % 3)) + tv_ * (latch * (0.06 + 0.26 * (k // 3))) + Vector((0, 0, ST + 0.002))
        _put(b, tuple(a0), yaw=math.degrees(wy))
        s.fall(b, a0, a1, t_hit + 0.05 + 0.03 * k, t_hit + 0.16 + 0.035 * k, spin=(0, 0, rnd.uniform(-15, 15)))
    s.glow(Dc + fw * 0.45 + Vector((0, 0, 0.95)), power=70.0, col=(1.0, 0.8, 0.6), r=0.2, name="hall lamp")
    # the hit: splinters off the latch, a puff of plaster, the lens jolts
    jamb = Dc - tv_ * (hs * DW / 2) + Vector((0, 0, ST + DH * 0.47))
    s.debris(jamb - fw * 0.03, 14, t_hit, FX.ph_mat("weathered_planks", scale=0.2, tint="#E8DCC8", name="splinters"), speed=1.6, size=(0.008, 0.035), seed=3, spread=0.8, up=0.6, ground_z=0.0)
    s.dust(jamb - fw * 0.05, t_hit + 0.01, w=0.6, h=0.5, dur=1.4, col=(0.85, 0.82, 0.76), dens=1.2)
    s.shake(t_hit, amp=0.03, dur=0.45)
    # the front of the house: a window with blinds, a porch light, a pot plant, a hose reel
    wc = Dc + fw * 0.0 + tv_ * 1.15 + Vector((0, 0, 0.78))
    K.box("window frame", tuple(wc), (0.6, 0.06, 0.5), trim, bev=0.006).rotation_euler = (0, 0, wy)
    K.box("window glass", tuple(wc - fw * 0.031), (0.54, 0.004, 0.44), _mat("window dark", "#2A3440", rough=0.1, metal=0.2), bev=0.0).rotation_euler = (0, 0, wy)
    for k in range(9): K.box("blind slat", tuple(wc - fw * 0.035 + Vector((0, 0, -0.19 + 0.046 * k))), (0.52, 0.003, 0.02), _mat("blind white", "#E6E2DA", rough=0.6), bev=0.0).rotation_euler = (RAD(20), 0, wy)
    pl = Dc - fw * 0.05 - tv_ * (DW / 2 + 0.12) + Vector((0, 0, 0.78))
    K.box("porch light", tuple(pl), (0.06, 0.05, 0.1), _mat("lamp glass", "#F8E8B8", emit=1.5), bev=0.01).rotation_euler = (0, 0, wy)
    for k, off in enumerate((DW / 2 + 0.6, 2.0)):
        q = Dc - fw * 0.18 + tv_ * off
        K.cyl("plant pot", (q.x, q.y, 0.08), 0.07, 0.16, _mat("terracotta", "#B5603A", rough=0.8), v=20)
        for j in range(7): K.sph("plant leaf", (q.x + 0.04 * math.cos(j), q.y + 0.04 * math.sin(j), 0.2 + 0.02 * (j % 3)), 0.045, _mat("leaf", "#3E6B32", rough=0.7), scale=(1.4, 0.6, 0.5), seg=10, ring=6)
    # the raid: an unmarked SUV out of shot behind the lens, its red and blue washing the house front
    keys_r = []; keys_b = []
    for k in range(40):
        tt = k / 40.0; on = k % 2 == 0
        keys_r += [(tt, 1.0 if on else 0.15)]; keys_b += [(tt, 0.15 if on else 1.0)]
    s.glow(c0 - f * 1.6 - r * 0.8 + Vector((0, 0, 0.8)), power=450.0, col=(1.0, 0.08, 0.08), r=0.1, keys=keys_r, name="raid red")
    s.glow(c0 - f * 1.6 + r * 0.8 + Vector((0, 0, 0.8)), power=450.0, col=(0.12, 0.25, 1.0), r=0.1, keys=keys_b, name="raid blue")
    for k in range(3):
        sh_ = Dc + tv_ * (1.9 + 0.5 * k) - fw * 0.25
        for j_ in range(5): K.sph("shrub", (sh_.x + 0.08 * math.cos(2 * j_), sh_.y + 0.08 * math.sin(2 * j_), 0.12 + 0.05 * (j_ % 2)), 0.12, _mat("shrub green", "#4A6E38", rough=0.8), scale=(1.0, 1.0, 0.8), seg=12, ring=8)
    # the street furniture: a mailbox, a lawn edge, a hose
    q = s.spot(0.9, 0.18, 0.0); K.box("mailbox post", (q.x, q.y, 0.25), (0.04, 0.04, 0.5), _mat("post white", "#EDE8E0"), bev=0.004)
    K.box("mailbox", (q.x, q.y, 0.53), (0.18, 0.09, 0.1), _mat("mailbox black", "#1A1A1A", rough=0.4, metal=0.5), bev=0.02)
    path_m = _mat("path concrete", "#B8B0A6", rough=0.85)
    for k in range(6):
        p = Dc - fw * (0.42 + 0.34 * k) - tv_ * 0.0
        K.box("path slab", tuple(p + Vector((0, 0, 0.004))), (0.42, 0.3, 0.012), path_m, bev=0.004).rotation_euler = (0, 0, wy)
    s.glow(c0 - f * 0.5 + Vector((0, 0, 1.2)), power=30.0, col=(1.0, 0.85, 0.7), r=0.5, name="sun fill")
    s.act([(0.0, "look", door), (0.03, "face", "determined"), (t_hit + 0.08, "face", "surprised"), (0.6, "look", "lens"), (0.66, "face", "wry")])
    s.happens("on a sunlit suburban front step he drives a short steel door ram in one hand into the navy front door of the stash house; the door bursts in off its latch in a spray of splinters and the shoe boxes stacked inside topple into the hall, while red and blue lights flash across the house front", [piv] + [o for o in bpy.data.objects if o.name.startswith("toppling box")], t_hit - 0.05, 0.9, moves=[ram, piv])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
