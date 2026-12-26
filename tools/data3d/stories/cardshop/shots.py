"""the card shop rammed for Pokemon cards (Northwest Sportscards, Tacoma, 2 November 2026): a daily-pipeline short
staged with store/director.py. Five beats, five BUILT places, one locked lens each, five different events: a black
pickup bursts backwards through a stockroom's roll-up door and knocks him off his feet as boxes rain off the shelves;
in a blue-hour alley he heaves armloads of sealed card boxes into its bed until it is heaped; in a sunny back lot he
hauls on the bent door the August break-in left and the whole panel tears off its track and slams flat; at his desk
at night he turns a sealed box under a big magnifier and finds no number anywhere; under floodlights he swings a
sledgehammer and drives a yellow steel post into the ground beside the patched door."""
import math, random
import bpy
from mathutils import Vector, Matrix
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


def card_box(name, col, s=1.0, seed=0):
    """a sealed booster box of trading cards, at the shorts' 2x prop scale: a printed carton in one bold colour with a
    white top band, a printed burst on its face, a darker spine, and the clear shrink wrap over all of it (its sheen
    and its creased corners). No words and no logo on it. Origin at its base."""
    root = _E(name); w, d, h = 0.24 * s, 0.13 * s, 0.11 * s
    rnd = random.Random(seed)
    K.box(name + " carton", (0, 0, h / 2), (w, d, h), _mat(f"card art {col}", col, rough=0.45), bev=0.004, parent=root)
    K.box(name + " band", (0, 0, h - 0.012 * s), (w + 0.002, d + 0.002, 0.022 * s), _mat("card band white", "#F4F2EA", rough=0.4), bev=0.002, parent=root)
    K.box(name + " spine", (w / 2 - 0.02 * s, 0, h / 2 - 0.012 * s), (0.04 * s, d + 0.002, h - 0.024 * s), _mat(f"card spine {col}", col, rough=0.5), bev=0.002, parent=root)
    burst = K.cyl(name + " burst", (-0.03 * s, -d / 2 - 0.001, h * 0.45), 0.032 * s, 0.002, _mat("card burst", "#FFF3B0", rough=0.4, emit=0.15), rot=(RAD(90), 0, 0), v=10, bev=0.0, parent=root)
    K.cyl(name + " burst core", (-0.03 * s, -d / 2 - 0.002, h * 0.45), 0.016 * s, 0.002, _mat("card burst red", "#E0402A", rough=0.4), rot=(RAD(90), 0, 0), v=16, bev=0.0, parent=root)
    for k in range(3):
        K.box(name + " print", (0.035 * s, -d / 2 - 0.001, h * (0.25 + 0.12 * k)), (0.06 * s * rnd.uniform(0.6, 1.0), 0.002, 0.008 * s), _mat("card print dark", "#1C1C24", rough=0.5), bev=0.0, parent=root)
    K.box(name + " wrap", (0, 0, h / 2), (w + 0.006, d + 0.006, h + 0.006), wrap_mat(), bev=0.003, parent=root)
    return root


def wrap_mat():
    m = bpy.data.materials.get("shrink wrap clear")
    if m: return m
    m = bpy.data.materials.new("shrink wrap clear"); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (1, 1, 1, 1); b.inputs["Roughness"].default_value = 0.08
    for k in ("Transmission Weight", "Transmission"):
        if k in b.inputs: b.inputs[k].default_value = 1.0; break
    b.inputs["Alpha"].default_value = 0.18
    try: m.blend_method = 'BLEND'
    except Exception: pass
    return m


def shelving(name, loc, yaw=0.0, w=1.2, d=0.4, h=1.5, levels=4, fill=None, seed=0):
    """a grey steel stockroom shelving unit, four angle posts and `levels` shelves, each shelf lined with card boxes
    (fill: share of each shelf that is full). Returns (root, boxes by shelf)."""
    root = _E(name); st = FX.ph_mat("metal_plate_02", scale=0.5, tint="#8F969C", name="shelf steel")
    for sx in (-1, 1):
        for sy in (-1, 1): K.box(name + " post", (sx * (w / 2 - 0.015), sy * (d / 2 - 0.015), h / 2), (0.03, 0.03, h), st, bev=0.003, parent=root)
    rnd = random.Random(seed); boxes = []
    for k in range(levels):
        z = 0.08 + k * (h - 0.12) / (levels - 1)
        K.box(name + " shelf", (0, 0, z), (w, d, 0.02), st, bev=0.003, parent=root)
        row = []
        if fill is not None and k < levels - 1 or fill is not None and h - z > 0.2:
            n = int((w - 0.06) / 0.25 * (fill if isinstance(fill, float) else fill[k]))
            for j in range(n):
                b = card_box(f"{name} box {k} {j}", ART[rnd.randrange(len(ART))], s=1.0, seed=seed * 17 + k * 5 + j)
                b.parent = root; b.location = (-w / 2 + 0.15 + j * 0.25, rnd.uniform(-0.03, 0.03), z + 0.01); b.rotation_euler = (0, 0, RAD(rnd.uniform(-4, 4)))
                row.append(b)
        boxes.append(row)
    _put(root, loc, yaw); return root, boxes


def pickup(name="pickup", col="#121316", seed=0, load=0):
    """a black full-size pickup at the shorts' scale (3.2 long, 1.14 wide), nose to -Y, tail and tailgate at +Y: a
    long bonnet, a crew cab with tinted glass, an open bed with a tailgate, chrome bumper, red tail lamps and white
    reversing lamps. load: rows of card boxes heaped in the bed. Returns dict(root, bed_z, bed_y, tail_y, lamps)."""
    root = _E(name); paint = V.body_metal(col, weather=0.25, seed=seed); glass = V.glass_mat(); dk = V.dark_mat(); ch = V.chrome_mat()
    L, W = 3.2, 1.14; yn, yt = -L / 2, L / 2; ycab0, ycab1 = -0.55, 0.3
    K.box(name + " sill", (0, 0, 0.36), (W, L - 0.1, 0.24), paint, bev=0.05, parent=root)
    K.box(name + " bonnet", (0, (yn + ycab0) / 2 - 0.02, 0.58), (W - 0.02, ycab0 - yn - 0.08, 0.22), paint, bev=0.07, parent=root)
    K.box(name + " grille", (0, yn + 0.03, 0.52), (W - 0.18, 0.04, 0.24), dk, bev=0.02, parent=root)
    K.box(name + " cab", (0, (ycab0 + ycab1) / 2, 0.82), (W - 0.04, ycab1 - ycab0, 0.48), paint, bev=0.07, parent=root)
    K.box(name + " windscreen", (0, ycab0 - 0.01, 0.9), (W - 0.16, 0.03, 0.28), glass, bev=0.02, parent=root).rotation_euler = (RAD(-18), 0, 0)
    K.box(name + " back glass", (0, ycab1 + 0.005, 0.92), (W - 0.24, 0.02, 0.2), glass, bev=0.01, parent=root)
    for sx in (-1, 1):
        K.box(name + " side glass", (sx * (W / 2 - 0.015), (ycab0 + ycab1) / 2, 0.92), (0.02, ycab1 - ycab0 - 0.14, 0.22), glass, bev=0.01, parent=root)
        K.box(name + " pillar", (sx * (W / 2 - 0.012), (ycab0 + ycab1) / 2 + 0.02, 0.92), (0.024, 0.04, 0.24), paint, bev=0.005, parent=root)
        K.box(name + " door handle", (sx * (W / 2 + 0.006), -0.25, 0.68), (0.012, 0.08, 0.02), ch, bev=0.004, parent=root)
        K.box(name + " door seam", (sx * (W / 2 + 0.004), -0.12, 0.6), (0.006, 0.006, 0.4), dk, bev=0.0, parent=root)
        K.box(name + " mirror", (sx * (W / 2 + 0.06), ycab0 + 0.05, 0.86), (0.1, 0.04, 0.08), dk, bev=0.01, parent=root)
        K.box(name + " bed wall", (sx * (W / 2 - 0.03), (ycab1 + yt) / 2 + 0.03, 0.62), (0.06, yt - ycab1 - 0.06, 0.28), paint, bev=0.02, parent=root)
        K.box(name + " bed rail cap", (sx * (W / 2 - 0.03), (ycab1 + yt) / 2 + 0.03, 0.765), (0.08, yt - ycab1 - 0.06, 0.02), dk, bev=0.005, parent=root)
        K.box(name + " head lamp", (sx * (W / 2 - 0.12), yn + 0.02, 0.62), (0.18, 0.03, 0.08), V.lens_mat("head", True), bev=0.01, parent=root)
        K.box(name + " tail lamp", (sx * (W / 2 - 0.03), yt - 0.01, 0.62), (0.07, 0.04, 0.2), _mat("tail lamp red", "#C2120E", rough=0.3, emit=4.0), bev=0.01, parent=root)
        K.box(name + " reverse lamp", (sx * (W / 2 - 0.03), yt - 0.005, 0.49), (0.07, 0.04, 0.06), _mat("reverse lamp", "#FFF6E0", rough=0.3, emit=8.0), bev=0.01, parent=root)
        for wy in (-0.95, 1.0):
            K.box(name + " arch", (sx * (W / 2 + 0.01), wy, 0.38), (0.04, 0.6, 0.12), dk, bev=0.02, parent=root)
            V.wheel(f"{name} wheel", (sx * (W / 2 - 0.07), wy, 0.26), 0.26, 0.2, root, side=sx)
    K.box(name + " bed floor", (0, (ycab1 + yt) / 2, 0.49), (W - 0.12, yt - ycab1 - 0.08, 0.02), FX.ph_mat("metal_plate_02", scale=0.4, tint="#3A3C40", name="bed liner"), bev=0.0, parent=root)
    K.box(name + " bulkhead", (0, ycab1 + 0.04, 0.62), (W - 0.06, 0.05, 0.28), paint, bev=0.02, parent=root)
    tg = K.box(name + " tailgate", (0, yt - 0.03, 0.6), (W - 0.04, 0.05, 0.3), paint, bev=0.02, parent=root)
    K.box(name + " bumper", (0, yt + 0.05, 0.32), (W + 0.02, 0.1, 0.1), ch, bev=0.025, parent=root)
    K.box(name + " front bumper", (0, yn - 0.03, 0.34), (W + 0.02, 0.1, 0.12), ch, bev=0.025, parent=root)
    heap = []
    rnd = random.Random(seed + 3)
    for layer in range(load):
        for j in range(4):
            for i in range(3):
                b = card_box(f"{name} load {layer} {j} {i}", ART[rnd.randrange(len(ART))], seed=seed * 31 + layer * 13 + j * 3 + i)
                b.parent = root; b.location = (-0.3 + 0.3 * i + rnd.uniform(-0.03, 0.03), ycab1 + 0.22 + 0.3 * j, 0.5 + 0.11 * layer); b.rotation_euler = (0, 0, RAD(90 + rnd.uniform(-12, 12)))
                heap.append(b)
    return dict(root=root, bed_z=0.5, bed_y=(ycab1 + 0.1, yt - 0.06), tail_y=yt, tailgate=tg, heap=heap, W=W)


def tote(name, col="#5E6670", full=True, seed=0):
    """a grey plastic storage tub, loaded with card boxes standing on end. Origin at its base."""
    root = _E(name); m = _mat(f"tote plastic {col}", col, rough=0.5)
    K.box(name + " base", (0, 0, 0.01), (0.32, 0.22, 0.02), m, bev=0.006, parent=root)
    for sx in (-1, 1): K.box(name + " side", (sx * 0.155, 0, 0.08), (0.012, 0.22, 0.16), m, bev=0.004, parent=root)
    for sy in (-1, 1): K.box(name + " end", (0, sy * 0.105, 0.08), (0.32, 0.012, 0.16), m, bev=0.004, parent=root)
    K.box(name + " lip", (0, 0, 0.162), (0.34, 0.24, 0.012), m, bev=0.004, parent=root)
    if full:
        rnd = random.Random(seed)
        for i in range(3):
            b = card_box(f"{name} box {i}", ART[rnd.randrange(len(ART))], s=0.8, seed=seed + i)
            b.parent = root; b.location = (-0.1 + 0.1 * i, 0, 0.02); b.rotation_euler = (0, RAD(90), RAD(90))
    return root


def rollup_door(name, w, h, col="#8E9AA4", seed=0):
    """a roll-up steel door: horizontal ribbed slats in a frame, its drum box on top. Returns (root, slats)."""
    root = _E(name); m = FX.ph_mat("metal_plate_02", scale=0.5, tint=col, name=f"door slats {col}", paint=True)
    sl = []; n = int(h / 0.09)
    for k in range(n):
        sl.append(K.box(f"{name} slat", (0, 0, 0.045 + k * h / n), (w, 0.03, h / n - 0.006), m, bev=0.004, parent=root))
    K.box(name + " bottom bar", (0, 0, 0.02), (w, 0.05, 0.04), _mat("door bar", "#3A3E42", rough=0.4, metal=0.6), bev=0.006, parent=root)
    return root, sl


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


def mask(root, name, z=1.06):
    """a black knit ski mask over a person's head, eye slot and all"""
    K.sph(name + " mask", (0, 0, z + 0.01), 0.118, _mat("ski mask black", "#121214", rough=0.95), scale=(1.0, 1.0, 1.08), parent=root, seg=20, ring=12)
    K.box(name + " eye slot", (0, -0.112, z + 0.02), (0.13, 0.02, 0.035), _mat("skin slot", "#C99A7A", rough=0.6), bev=0.008, parent=root)


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """the stockroom before dawn, grey steel shelves of sealed card boxes down both sides, a roll-up steel door in the
    back wall: the door bulges, bursts inward and a black pickup's tailgate rams through it, reversing lamps blazing;
    boxes rain off the shelves and he is thrown back, arms up"""
    s = D.Shot(globals(), "stockroom_rollup_door_dawn"); s.sky("blue_hour", sun_az=150)
    s.hero(u=0.36, height=0.32, face_v=0.5, cam_h=0.75, yaw=30)
    x0, x1, y0, y1, h = -2.6, 2.8, -3.4, 2.6, 2.0
    fl = FX.ph_mat("concrete_floor_02", scale=1.2, tint="#A8A6A0", name="stockroom floor")
    wm = FX.ph_mat("concrete_wall_008", scale=1.4, tint="#C9C6BE", name="stockroom wall")
    K.box("floor", ((x0 + x1) / 2, (y0 + y1) / 2, -0.04), (x1 - x0, y1 - y0, 0.08), fl, bev=0.0)
    K.box("ceiling", ((x0 + x1) / 2, (y0 + y1) / 2, h + 0.04), (x1 - x0, y1 - y0, 0.08), _mat("ceiling grey", "#8C8C88", rough=0.9), bev=0.0)
    for x in (x0, x1): K.box("side wall", (x, (y0 + y1) / 2, h / 2), (0.08, y1 - y0, h), wm, bev=0.0)
    da, db, dh = 0.2, 1.9, 1.35                                   # the door opening in the back wall, frame right of him
    for n, loc, size in (("back wall l", ((x0 + da) / 2, y1, h / 2), (da - x0, 0.1, h)), ("back wall r", ((db + x1) / 2, y1, h / 2), (x1 - db, 0.1, h)),
                         ("back wall head", ((da + db) / 2, y1, (dh + h) / 2), (db - da, 0.1, h - dh))):
        K.box(n, loc, size, wm, bev=0.0)
    for x in (da, db): K.box("door guide", (x, y1 - 0.06, dh / 2), (0.05, 0.05, dh), _mat("guide steel", "#5C6268", rough=0.4, metal=0.8), bev=0.006)
    K.box("door drum", ((da + db) / 2, y1 - 0.12, dh + 0.12), (db - da + 0.1, 0.22, 0.22), _mat("drum grey", "#6E767E", rough=0.5, metal=0.5), bev=0.03)
    for xx in (-1.4, 0.0, 1.4): K.box("strip light", (xx, 0.2, h - 0.02), (0.08, 1.2, 0.03), _mat("tube light", "#EEF4FF", rough=0.3, emit=7.0), bev=0.005)
    ld = bpy.data.lights.new("strip lamp", 'AREA'); ld.energy = 220.0; ld.size = 3.0; ld.color = (0.9, 0.95, 1.0)
    lo = bpy.data.objects.new("strip lamp", ld); bpy.context.collection.objects.link(lo); lo.location = (0.0, 0.0, h - 0.1)
    sh_l, bx_l = shelving("left shelves", (-1.15, y1 - 0.3, 0), yaw=0, w=2.4, d=0.45, h=1.6, fill=[0.9, 0.8, 0.9, 0.7], seed=1)
    sh_r, bx_r = shelving("right shelves", (2.35, y1 - 1.3, 0), yaw=-90, w=1.6, d=0.45, h=1.6, fill=[0.8, 0.9, 0.6, 0.9], seed=2)
    sh_m, bx_m = shelving("near shelves", (-1.6, 0.6, 0), yaw=90, w=1.6, d=0.45, h=1.6, fill=[0.9, 0.9, 0.8, 0.9], seed=3)
    sh_f, bx_f = shelving("front shelves", (-0.95, 0.35, 0), yaw=90, w=1.2, d=0.45, h=1.6, fill=[0.9, 1.0, 0.9, 1.0], seed=5)
    s.model("cardboard_box_01", at=(1.95, -0.9, 0), yaw=20, scale=0.9); s.model("cardboard_box_01", at=(2.05, -0.8, 0.32), yaw=-10, scale=0.8)
    s.model("wooden_crate_01", at=(-1.2, -0.6, 0), yaw=35, scale=0.8); s.model("plastic_broom", at=(2.5, 1.5, 0), yaw=-30, scale=1.0)
    K.box("floor line", (0.9, 0.5, 0.002), (0.06, 3.5, 0.004), _mat("floor paint yellow", "#E0B21C", rough=0.6), bev=0.0)
    door, slats = rollup_door("roll door", db - da - 0.04, dh, seed=3)
    _put(door, ((da + db) / 2, y1 - 0.08, 0))
    out = FX.ph_mat("asphalt_02", scale=1.4, tint="#55585C", name="yard asphalt")
    K.box("yard", ((da + db) / 2, y1 + 4.0, -0.04), (8.0, 8.0, 0.08), out, bev=0.0)
    tr = pickup("pickup", seed=4); r = tr["root"]
    t_hit = 0.07                     # polish 1 (judge: "open on the pickup bursting through"): the ram lands in the first half-second
    ty0 = y1 + 0.2 + 3.6; ty1 = y1 - 1.05                       # its tail ends a metre inside the room
    s.move(r, [(0.0, ((da + db) / 2, ty0, 0), (0, 0, 180)), (t_hit, ((da + db) / 2, y1 + 1.75, 0), (0, 0, 180)), (t_hit + 0.08, ((da + db) / 2, ty1, 0), (0, 0, 181.5)), (1.0, ((da + db) / 2, ty1 + 0.05, 0), (0, 0, 181.5))], ease=False, by="self")
    for k, o in enumerate(slats):                               # the slats burst in ahead of the bumper and are flung aside, flat on the floor in two heaps clear of the truck
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
        p = mw.translation.copy(); rnd = random.Random(k)
        side = -1 if k % 2 == 0 else 1; idx = k // 2
        rx = (da + db) / 2 + side * (0.74 + 0.07 * (idx % 3)); rz = 0.017 + 0.034 * (idx // 3)
        rest = (rx, y1 - 1.25 - 0.04 * (idx % 2), rz); rrot = (90, 0, 90 + rnd.uniform(-2, 2))
        s.move(o, [(0.0, tuple(p), (0, 0, 0)), (t_hit - 0.01, tuple(p), (0, 0, 0)),
                   (t_hit + 0.012, ((da + db) / 2 + side * 0.25, p.y - 0.9, max(0.2, p.z * 0.8)), (side * 20, 0, side * 25)),
                   (t_hit + 0.035, (rx, p.y - 1.15, 0.35 + 0.3 * rnd.random()), (70, 0, 80 * side + 0)),
                   (t_hit + 0.1, rest, rrot), (1.0, rest, rrot)], ease=False, by="machine")
    s.flash(Vector(((da + db) / 2, y1, 0.6)), t_hit, power=600.0, col=(1.0, 0.95, 0.85), dur=0.25, r=0.4, name="ram flash")
    s.dust(Vector(((da + db) / 2, y1 - 0.6, 0.1)), t_hit + 0.02, w=2.2, h=1.0, dur=2.2, col=(0.6, 0.6, 0.58), dens=1.4)
    s.debris(Vector(((da + db) / 2, y1 - 0.2, 0.7)), 24, t_hit, FX.ph_mat("concrete_wall_008", scale=0.3, name="wall chips"), speed=2.6, size=(0.015, 0.05), seed=5, spread=1.0, up=0.6)
    s.shake(t_hit, amp=0.05, dur=0.7)
    rnd = random.Random(9); slot = 0
    for row in bx_l[1:]:                                       # the jolt shakes the boxes nearest the door off the back shelves, each to its own spot on the floor
        for b in row[-4:]:
            bpy.context.view_layer.update(); mw = b.matrix_world.copy(); b.parent = None; b.matrix_world = mw; p = mw.translation.copy()
            t0 = t_hit + 0.03 + rnd.uniform(0, 0.08)
            gx, gy = -1.0 + 0.3 * (slot % 4), y1 - 0.8 - 0.32 * (slot // 4); slot += 1
            s.fall(b, tuple(p), (gx + rnd.uniform(-0.03, 0.03), gy, 0.0), t0, t0 + 0.12, spin=(0, 0, rnd.uniform(-60, 60)), bounce=0.04)
    s.act([(0.0, "look", r), (0.02, "worried"), (t_hit + 0.02, "whoa"), (0.5, "look", r), (0.62, "face", "alarmed"), (0.8, "look", "lens"), (0.84, "face", "surprised")])
    s.happens("in a grey stockroom lined with steel shelves of sealed card boxes, a black pickup reverses at full speed through the roll-up steel door in the back wall: the slats burst inward and scatter across the floor, its tailgate and red lamps end a metre inside the room, boxes rain off the shelves, and he is thrown back with his arms up", [r] + slats, 0.05, 0.95, moves=[r] + slats)
    return s.done()


def shot2():
    """a blue-hour alley behind the shop, the pickup backed up to the broken door, its bed already heaped with boxes:
    he lifts a tub of sealed boxes off a crate, swings it over the side into the bed, then a second and a third, until
    the bed is full"""
    s = D.Shot(globals(), "alley_truck_bed_blue_hour"); s.sky("dawn", sun_az=-120)
    s.hero(u=0.3, height=0.32, face_v=0.58, cam_h=1.45, yaw=40)
    FX.ground("gravel", area=(-14, 14, -6, 30), tint="#6F6C66")
    K.box("alley asphalt", (0.5, 6.0, 0.005), (5.0, 24.0, 0.01), FX.ph_mat("worn_asphalt", scale=1.6, tint="#6A6C70", name="alley asphalt"), bev=0.0)
    wall = FX.ph_mat("red_brick_03", scale=1.0, tint="#B07A64", name="shop brick")
    K.box("shop back wall", (-1.0, 6.0, 1.4), (12.0, 0.2, 2.8), wall, bev=0.0)
    K.box("doorway glow", (0.9, 5.88, 0.68), (1.5, 0.04, 1.3), _mat("doorway glow", "#FFE2B0", rough=0.6, emit=2.0), bev=0.0)
    K.box("door lintel", (0.9, 5.86, 1.38), (1.7, 0.08, 0.1), _mat("bent steel", "#5C6268", rough=0.4, metal=0.8), bev=0.01)
    s.model("street_lamp_01", at=(-1.6, 3.6, 0), yaw=20, scale=1.0)
    s.glow(Vector((-1.2, 2.6, 1.6)), power=90.0, col=(1.0, 0.85, 0.6), r=0.3, name="lamp pool")
    s.model("metal_trash_can", at=(-1.4, 5.2, 0), yaw=20, scale=0.9)
    s.model("exterior_aircon_unit", at=(2.6, 5.5, 0), yaw=180, scale=1.0)
    hp = s.hand_point("R", "out", 0.0)
    tr = pickup("getaway pickup", seed=7, load=3); r = tr["root"]
    _thrown = {24 + j * 3 + i for i, j in ((0, 1), (2, 2), (1, 3))}
    _rest = [b for k, b in enumerate(tr["heap"]) if k not in _thrown]
    for k, b in enumerate(_rest):                         # polish 1 (judge: "the bed barely changes"): it starts EMPTY and heaps up, box by box
        s.appear(b, 0.04 + 0.8 * k / len(_rest))
    # the two minutes, on the shop wall: a big clock whose red hand sweeps round twice while the bed fills
    ck = _E("wall clock"); ck.rotation_mode = 'XYZ'
    K.cyl("clock rim", (0, 0, 0), 0.4, 0.06, _mat("clock rim", "#1C1E22", rough=0.4), rot=(RAD(90), 0, 0), v=40, bev=0.01, parent=ck)
    K.cyl("clock face", (0, -0.032, 0), 0.36, 0.01, _mat("clock face", "#F6F3EA", rough=0.5, emit=0.3), rot=(RAD(90), 0, 0), v=40, bev=0.0, parent=ck)
    for i in range(12):
        a = RAD(30 * i); K.box("clock tick", (0.31 * math.sin(a), -0.04, 0.31 * math.cos(a)), (0.02, 0.006, 0.06), _mat("clock tick", "#1C1E22", rough=0.5), bev=0.0, parent=ck).rotation_euler = (0, -a, 0)
    hand = _E("clock hand", parent=ck); hand.rotation_mode = 'XYZ'
    K.box("clock hand bar", (0, -0.045, 0.14), (0.025, 0.006, 0.3), _mat("clock hand red", "#D42A1E", rough=0.4), bev=0.0, parent=hand)
    K.cyl("clock hub", (0, -0.05, 0), 0.03, 0.01, _mat("clock rim", "#1C1E22", rough=0.4), rot=(RAD(90), 0, 0), v=16, bev=0.0, parent=ck)
    ck.location = (0.2, 5.86, 2.05)
    for f in range(1, s.NF + 1, 2):
        u = (f - 1) / max(1, s.NF - 1); hand.rotation_euler = (0, RAD(720 * min(1.0, u / 0.9)), 0); hand.keyframe_insert("rotation_euler", frame=f)
    _put(r, (hp.x + 0.62, 1.75, 0), yaw=180)                    # tail toward the lens, its near bed wall just past his right hand
    # polish 1: the alley floor in front read bare (EMPTY 50%): what a smash-and-grab leaves on it
    for k, (fx, fy, yw) in enumerate(((-0.5, -0.3, 25), (0.55, -0.4, -40), (0.15, -0.55, 70))):
        b = card_box(f"dropped box {k}", ART[(k + 2) % len(ART)], seed=90 + k); _put(b, (hp.x + fx, hp.y + fy, 0), yaw=yw)
        if k == 1: b.rotation_euler = (RAD(90), 0, RAD(yw))
    K.cyl("oil stain", (hp.x + 0.9, hp.y - 0.3, 0.011), 0.3, 0.003, _mat("oil stain", "#24221F", rough=0.6), v=24, bev=0.0)
    s.model("wooden_crate_01", at=(hp.x - 0.9, hp.y - 0.2, 0), yaw=15, scale=0.8)
    for k in range(6): K.box("glass shard", (hp.x + 0.3 + 0.12 * math.sin(k * 2.1), hp.y - 0.45 + 0.1 * math.cos(k * 1.7), 0.012), (0.04, 0.03, 0.003), _mat("shard glass", "#BFD4DC", rough=0.05, metal=0.3), bev=0.0).rotation_euler = (0, 0, RAD(37 * k))
    # Data is small: his arm is under 20 cm and his coat is 12 cm round, so nothing big rides in front of him (a tub
    # there sat inside his coat). He TOSSES: a small sealed box off a crate at his right hand, a wind-up, and it arcs
    # over the bed wall onto the heap, three times. The box in his hand and the box in the air are two objects: the
    # first goes at the release, the second takes over.
    o0 = s.hand_point("R", (0, 0, 0), 0.0)
    fw2 = s.hand_point("R", (1, 0, 0), 0.0) - o0; fw2.z = 0; fw2.normalize()
    rt2 = s.hand_point("R", (0, 1, 0), 0.0) - o0; rt2.z = 0; rt2.normalize()
    grab = s.hand_point("R", (0.6, 0.5, -0.45), 0.0)
    # his hand holds the box by its INNER side, mid-height: the box sits out beyond his hand, clear of his coat and arm,
    # on the inner edge of a crate that runs on out away from him (the crate never comes under his hand)
    OFF = 0.1; LO = 0.04
    cz = grab.z - LO - 0.002
    ryaw = math.degrees(math.atan2(rt2.y, rt2.x))
    stk = _E("box crate"); K.box("stack pallet", (0, 0, 0.05), (0.32, 0.3, 0.1), FX.ph_mat("weathered_planks", scale=0.4, name="pallet wood"), bev=0.01, parent=stk)
    K.box("stack crate", (0, 0, (0.1 + cz) / 2), (0.3, 0.28, cz - 0.1), FX.ph_mat("weathered_planks", scale=0.4, tint="#9A8060", name="crate wood"), bev=0.01, parent=stk)
    cc = grab + rt2 * (0.06 + 0.16)
    _put(stk, (cc.x, cc.y, 0), yaw=ryaw)
    byaw = math.degrees(math.atan2(fw2.y, fw2.x))
    bpy.context.view_layer.update()
    bed = r.matrix_world @ Vector((0.0, 0.9, 0.6))
    slots = [(0, 1), (2, 2), (1, 3)]                              # three top-layer spots in the bed: the thrown boxes land there
    held = []; loads = []
    for k in range(3):
        t0 = 0.2 + 0.24 * k; t_rel = t0 + 0.16; t_land = t_rel + 0.07
        e = _E(f"held {k}"); e.rotation_mode = 'XYZ'
        a = card_box(f"held box {k}", ART[(k + 1) % len(ART)], s=0.7, seed=60 + k); a.parent = e; a.location = (OFF, 0, -LO); a.rotation_euler = (0, 0, RAD(90))
        e.location = grab; e.rotation_euler = (0, 0, RAD(ryaw))
        if k: s.appear(a, t0 - 0.04)
        s.handle(e, [(t0, Vector(grab)), (t0 + 0.055, (0.6, 0.6, -0.15)), (t0 + 0.11, (0.55, 0.7, -0.05)), (t_rel, (0.4, 0.8, 0.25))], side="R", back=0.4, under=0.0, both=False, lead=0.55 if k == 0 else 0.4)
        s.appear(a, t_rel, show=False)
        fr = int(s.T(t_rel) * D.FPS) + 2; e.location = (e.location.x, e.location.y, -6.0); e.keyframe_insert("location", frame=fr)
        held.append(a)
        i, j = slots[k]; hb = tr["heap"][24 + j * 3 + i]                 # the heap box in that spot is never there: this one is
        hb.hide_render = True; hb.location.z = -6.0
        dst = r.matrix_world @ Vector((-0.3 + 0.3 * i, 0.3 + 0.22 + 0.3 * j, 0.72))
        bpy.context.view_layer.update(); src = s.hand_point("R", (0.4, 0.8, 0.25), t_rel) + rt2 * OFF + Vector((0, 0, -LO))
        fl = card_box(f"thrown box {k}", ART[(k + 1) % len(ART)], s=0.7, seed=60 + k)
        keys = [(0.0, (src.x, src.y, -6.0), (0, 0, ryaw + 90)), (t_rel - 0.004, (src.x, src.y, -6.0), (0, 0, ryaw + 90))]
        n = 10; yaw_end = math.degrees(r.rotation_euler.z) + 90
        for q in range(n + 1):
            u = q / n; p = src.lerp(dst, u) + Vector((0, 0, 0.5 * 4 * u * (1 - u)))
            keys.append((t_rel + (t_land - t_rel) * u, tuple(p), (0, 0, ryaw + 90 + (yaw_end - ryaw - 90) * u)))
        keys.append((1.0, tuple(dst), (0, 0, yaw_end)))
        s.move(fl, keys, ease=False, by="machine"); s.appear(fl, t_rel)
        loads.append(fl)
    bpy.context.view_layer.update()
    th = person("second thief", "#1E2126", skin="#C99A7A"); mask(th, "second thief")
    tp = r.matrix_world @ Vector((-(tr["W"] / 2 + 0.5), 0.2, 0.0)); _put(th, (tp.x, tp.y + 0.4, 0), yaw=_to_lens(s, tp) + 70, scale=0.82)      # on the FAR side of the truck, clear of its wheels and mirror
    tt = tote("thief tub", col="#4B4F55", seed=33); tt.parent = th; tt.location = (0.0, -0.2, 0.5); tt.rotation_euler = (0, 0, 0)
    s.move(th, [(0.0, (tp.x, tp.y + 1.2, 0), (0, 0, _to_lens(s, tp) + 160)), (0.5, (tp.x, tp.y + 0.1, 0), (0, 0, _to_lens(s, tp) + 160)), (1.0, (tp.x, tp.y - 0.3, 0), (0, 0, _to_lens(s, tp) + 160))], by="self")
    s.act([(0.0, "look", Vector(grab)), (0.03, "face", "determined"), (0.26, "look", bed), (0.37, "look", Vector(grab)), (0.53, "look", bed), (0.64, "look", Vector(grab)), (0.8, "look", bed), (0.9, "look", "lens"), (0.92, "face", "wry")])
    s.happens("in a dawn alley behind a brick shop, a black pickup is backed up with an empty bed that heaps up with sealed card boxes while a big wall clock's red hand sweeps round twice; he picks a sealed card box off a crate at his side and tosses it in an arc over the side wall onto the heap in the bed, then a second and a third", [r] + loads + held + [m for b in tr['heap'] for m in _meshes(b)], 0.03, 0.95, moves=loads + held)
    return s.done()


def shot3():
    """a sunny back lot of the same brick shop, months earlier: the roll-up door the August break-in buckled hangs
    crooked in its guides beside him; he swings a crowbar into it, hooks it and shoves, and the whole bent door tears
    out of its track and crashes down flat into the dark stockroom in a burst of dust"""
    s = D.Shot(globals(), "sunny_back_lot_bent_door"); s.sky("afternoon", sun_az=-70)
    s.hero(u=0.45, height=0.34, face_v=0.55, cam_h=0.8, yaw=35)
    FX.ground("gravel", area=(-14, 14, -6, 30))
    K.box("lot concrete", (0.6, 2.0, 0.005), (6.0, 6.0, 0.01), FX.ph_mat("concrete_floor_worn_001", scale=1.4, tint="#C8C2B6", name="lot slab"), bev=0.0)
    hp = s.hand_point("R", "out", 0.0)
    s.model("wooden_crate_01", at=(hp.x - 0.7, hp.y - 0.35, 0), yaw=20, scale=0.7)          # polish 1: the bare lot in front (EMPTY 29%)
    s.model("cardboard_box_01", at=(hp.x + 0.15, hp.y - 0.75, 0), yaw=-30, scale=0.7)
    # Data is small (an arm under 20 cm) and he faces the lens, so the door is built at his RIGHT, where his crowbar
    # reaches it (polish 2 put it behind him and his arm went round his back). The set is laid out with the wall at +Y
    # and then turned about his striking hand H so that +Y points out to his right.
    H = s.hand_point("R", (0.75, 0.3, -0.1), 0.0)
    o0 = s.hand_point("R", (0, 0, 0), 0.0)
    rt = s.hand_point("R", (0, 1, 0), 0.0) - o0; rt.z = 0; rt.normalize()
    th = math.atan2(-rt.x, rt.y); R = Matrix.Rotation(th, 4, 'Z')
    def W(p): return H + R.to_3x3() @ (Vector(p) - H)
    before = set(bpy.data.objects)
    wy = H.y + 0.575
    wall = FX.ph_mat("red_brick_03", scale=1.0, tint="#C89070", name="sun brick")
    da, db, dh = H.x - 1.28, H.x + 0.12, 1.0                     # the door runs from just ahead of him back into the shot
    for n, loc, size in (("wall l", ((-4 + da) / 2, wy + 0.1, 1.4), (da + 4, 0.2, 2.8)), ("wall r", ((db + db + 1.2) / 2, wy + 0.1, 1.4), (1.2, 0.2, 2.8)), ("wall head", ((da + db) / 2, wy + 0.1, (dh + 2.8) / 2), (db - da, 0.2, 2.8 - dh))):
        K.box(n, loc, size, wall, bev=0.0)
    K.box("dark inside", ((da + db) / 2, wy + 1.3, dh / 2), (db - da, 0.05, dh), _mat("stockroom dark", "#14161A", rough=0.9), bev=0.0)
    for x in (da, db): K.box("guide", (x, wy - 0.02, dh / 2), (0.05, 0.06, dh), _mat("guide steel", "#5C6268", rough=0.4, metal=0.8), bev=0.006)
    door, slats = rollup_door("bent door", db - da - 0.04, dh, col="#E8E2D2", seed=8)
    # polish 1 (judge: "a calendar showing two break-in dates"): two calendars on the wall beside the door, AUGUST and
    # NOVEMBER, a red X on a day of each; on the wall just past the door's near end, toward the lens
    for ci, (mon, xi, yi) in enumerate((("AUGUST", 2, 1), ("NOVEMBER", 0, 0))):
        cal = _E(f"wall calendar {ci}"); K.box("calendar page", (0, 0, 0), (0.42, 0.01, 0.34), _mat("calendar paper", "#F7F5EE", rough=0.7), bev=0.004, parent=cal)
        K.box("calendar band", (0, -0.006, 0.12), (0.42, 0.004, 0.1), _mat("calendar red band", "#C8322A", rough=0.6), bev=0.0, parent=cal)
        K.text("calendar month", mon, (0, -0.01, 0.12), 0.06, (RAD(90), 0, 0), _mat("calendar white ink", "#FFFFFF", rough=0.6), extrude=0.001, parent=cal)
        for i in range(4):
            for j in range(5): K.box("calendar day", (-0.16 + 0.08 * j, -0.006, 0.02 - 0.055 * i), (0.06, 0.003, 0.04), _mat("day grey", "#D4D0C6", rough=0.7), bev=0.0, parent=cal)
        for sgn in (-1, 1):
            K.box("calendar x", (-0.16 + 0.08 * xi, -0.01, 0.02 - 0.055 * yi), (0.075, 0.004, 0.012), _mat("x red", "#D01A10", rough=0.5), bev=0.0, parent=cal).rotation_euler = (0, RAD(45 * sgn), 0)
        cal.scale = (0.72,) * 3; _put(cal, (db + 0.3, wy - 0.01, 1.12 - 0.28 * ci))
    hl = ((da + db) / 2, wy - 0.05, 0.0); hinge = _E("door foot", loc=hl)
    door.parent = hinge; door.location = (0, 0, 0)
    for k, o in enumerate(slats):                                # the August dent: the lower slats bowed out toward him
        bow = max(0.0, 0.5 - k / len(slats)) * 0.16
        o.location.y -= bow; o.rotation_euler = (RAD(6 * bow / 0.16), 0, RAD(4 * math.sin(k)))
    s.model("barrel_03", at=(da - 0.8, wy - 0.5, 0), yaw=30, scale=0.9)
    for k in range(3): K.cyl("wall pipe", (da - 0.35 - 0.12 * k, wy - 0.03, 1.4), 0.025, 2.8, _mat("pipe grey", "#7A7E80", rough=0.4, metal=0.7), v=12)      # polish 2: EMPTY 25% on the brick
    K.box("deliveries sign", (da - 1.1, wy - 0.01, 1.55), (0.6, 0.01, 0.2), _mat("sign blue", "#2A4C8C", rough=0.5), bev=0.004)
    K.text("deliveries text", "DELIVERIES", (da - 1.1, wy - 0.02, 1.52), 0.07, (RAD(90), 0, 0), _mat("sign white ink", "#FFFFFF", rough=0.6))
    s.model("metal_trash_can", at=(da - 1.6, wy - 0.35, 0), yaw=10, scale=0.8)
    s.model("cardboard_box_01", at=(da - 2.1, wy - 0.4, 0), yaw=-15, scale=0.8)
    pv = _E("set pivot"); pv.location = H; pv.rotation_euler = (0, 0, th)
    bpy.context.view_layer.update()
    for o in set(bpy.data.objects) - before:                     # turn the whole set about his hand
        if o is pv or o.parent is not None: continue
        o.parent = pv; o.matrix_parent_inverse = Matrix.Translation(-H)
    bpy.context.view_layer.update()
    t_grab, t_go, t_down = 0.12, 0.38, 0.52
    bar = slats[0]
    # polish 1 (judge: "make him the cause: he swings a pry bar into the shutter and it buckles on the strike"): a red
    # crowbar, one wind-up, one strike that dents the slats, then he hooks and hauls; the claw does the reaching
    cb = _E("crowbar"); steelr = _mat("crowbar red", "#B3201A", rough=0.4, metal=0.6)
    K.capsule("crowbar shaft", (0, -0.3, 0), (0, 0.4, 0), 0.026, steelr, parent=cb)      # polish 2: the 12 mm bar read as a pin
    K.capsule("crowbar claw", (0, 0.4, 0), (0, 0.5, -0.09), 0.024, steelr, parent=cb)
    cb.rotation_mode = 'XYZ'; cb.rotation_euler = (0, 0, th)
    t_strike = 0.21
    push = W(H + Vector((0, 0.05, 0.004)))                         # he shoves the hooked slat 5 cm IN as the door starts to go
    s.handle(cb, [(0.0, (0.5, 0.2, -0.55)), (0.02, (0.5, 0.2, -0.55)), (t_strike - 0.09, (0.55, 0.55, 0.15)), (t_strike, H), (t_strike + 0.04, H), (t_grab + 0.14, H), (t_go - 0.04, push), (t_go + 0.08, (0.6, 0.3, -0.35)), (1.0, (0.5, 0.25, -0.5))], side="R", back=None, under=0.0, both=False)
    for k, o in enumerate(slats):                                # the strike buckles the slats it lands on
        y0 = o.location.y; dent = max(0.0, 0.6 - abs(k / len(slats) - 0.35) * 2.0) * 0.05
        for t, yy in ((t_strike - 0.01, y0), (t_strike + 0.01, y0 + dent)):      # pushed IN, away from the blow
            o.location.y = yy; o.keyframe_insert("location", frame=int(s.T(t) * D.FPS) + 1)
        o.location.y = y0 + dent
    s.shake(t_strike, amp=0.02, dur=0.2)
    hinge.rotation_mode = 'XYZ'
    s.move(hinge, [(0.0, hl, (0, 0, 0)), (t_grab + 0.12, hl, (0, 0, 0)), (t_go - 0.04, hl, (-6, 0, 1)), (t_go + 0.02, hl, (-14, 0, 3)), (t_down, hl, (-86, 0, 7)), (t_down + 0.03, hl, (-80, 0, 7)), (t_down + 0.06, hl, (-85, 0, 7)), (1.0, hl, (-85, 0, 7))], ease=False, by="hand")      # it falls IN, away from him, flat on the stockroom floor
    s.dust(W(((da + db) / 2, wy + 0.5, 0.05)), t_down, w=1.8, h=0.6, dur=1.6, col=(0.7, 0.64, 0.55), dens=1.5)
    s.debris(W(((da + db) / 2, wy + 0.3, 0.05)), 14, t_down, FX.ph_mat("gravel_floor_02", scale=0.3, name="lot grit"), speed=1.4, size=(0.01, 0.03), seed=12, spread=0.8, up=0.5)
    s.shake(t_down, amp=0.035, dur=0.45)
    s.act([(0.0, "look", bar), (0.04, "face", "determined"), (t_down - 0.04, "face", "surprised"), (0.78, "look", "lens"), (0.84, "face", "wry")])
    s.happens("on a sunny back lot of a brick shop, a white roll-up steel door beside him; he swings a red crowbar into it and it buckles on the strike, then he hooks it and shoves and the whole bent door tears out of its track and crashes down flat into the dark stockroom in a burst of dust", [door] + slats + _meshes(cb), 0.05, 0.95, moves=slats + _meshes(cb))
    return s.done()


def shot4():
    """the owner's office at night, one desk lamp: behind his desk he presses the button of a little turntable under a
    big magnifying glass on an arm; a sealed card box turns slowly round behind the lens, the lens filling with its
    print, and there is no number anywhere on it"""
    s = D.Shot(globals(), "night_desk_magnifier")
    s.room(floor="dirty_carpet", wall="painted_plaster_wall", tint="#4E5A6E", w=(-2.2, 2.4), d=(-3.4, 1.4), h=1.8, window=(-1.8, -0.7), sky="night", sun_az=40, lamp=25.0, trim="#2C3038", floor_tile=1.0)
    s.hero(u=0.3, height=0.48, face_v=0.6, cam_h=1.0, yaw=30)
    # Data is small (an arm under 20 cm, a coat 12 cm round), so the desk stands IN FRONT of him, its near edge just
    # off his coat, and nothing he works is more than a hand away: he presses a button, a motor turns the box.
    # (Polish 2 had him lift a box bigger than his reach and spin it: it sat in his coat and his head.)
    o0 = s.hand_point("R", (0, 0, 0), 0.0)
    fw = s.hand_point("R", (1, 0, 0), 0.0) - o0; fw.z = 0; fw.normalize()
    rt = s.hand_point("R", (0, 1, 0), 0.0) - o0; rt.z = 0; rt.normalize()
    c0 = (s.hand_point("R", (0, 0, 0), 0.0) + s.hand_point("L", (0, 0, 0), 0.0)) / 2; c0.z = 0
    bt = s.hand_point("R", (0.75, 0.2, -0.7), 0.0)              # low: his head is 46 cm across and overhangs his chest, so a hand at shoulder height is under his chin
    dz = bt.z - 0.075                                             # the desk top: the button's housing stands 6 cm proud of it, so his thumb clears the desk
    yaw = math.degrees(math.atan2(rt.y, rt.x))
    def at(f, r, z): return c0 + fw * f + rt * r + Vector((0, 0, z))
    wood = FX.ph_mat("wood_floor", scale=0.6, tint="#6A4430", name="desk dark wood")
    near, far, left, right = 0.14, 0.5, -0.5, 0.85
    desk = _E("desk"); dw, dd = right - left, far - near
    K.box("desk top", (0, 0, dz - 0.02), (dw, dd, 0.04), wood, bev=0.01, parent=desk)
    K.box("desk front panel", (0, -dd / 2 + 0.02, (dz - 0.04) / 2), (dw - 0.04, 0.02, dz - 0.06), wood, bev=0.006, parent=desk)
    for ox in (-dw / 2 + 0.03, dw / 2 - 0.03): K.box("desk side", (ox, 0, (dz - 0.04) / 2), (0.03, dd - 0.02, dz - 0.04), wood, bev=0.006, parent=desk)
    dc = at((near + far) / 2, (left + right) / 2, 0); _put(desk, (dc.x, dc.y, 0), yaw=yaw)
    s.glow(at(0.35, 0.1, dz + 0.5), power=60.0, col=(1.0, 0.82, 0.55), r=0.15, name="desk lamp pool")
    s.model("wooden_bookshelf_worn", at=(1.5, 1.1, 0), yaw=180, scale=1.0)
    s.model("wall_clock", at=(0.2, 1.36, 1.35), yaw=180, scale=0.8)
    rnd = random.Random(4)
    for k in range(15):                                          # polish 1 (judge: "pile the boxes into a visible $50K stack"): three columns rise on the desk's far end
        col, lv = k % 3, k // 3
        b = card_box(f"desk box {k}", ART[k % len(ART)], s=0.8, seed=40 + k); p = at(0.36, 0.36 + 0.2 * col, dz + 0.088 * lv)
        _put(b, (p.x, p.y, p.z), yaw=yaw + rnd.uniform(-3, 3))
        if k >= 3: s.appear(b, 0.05 + 0.6 * k / 15)
    # the turntable and its button
    tc = at(0.3, -0.12, dz)
    steel = _mat("arm steel", "#2A2D31", rough=0.35, metal=0.9)
    K.cyl("turntable base", (tc.x, tc.y, dz + 0.02), 0.13, 0.04, steel, v=48, bev=0.006)
    plat = _E("turntable top", loc=(tc.x, tc.y, dz + 0.04)); plat.rotation_mode = 'XYZ'
    K.cyl("turntable plate", (0, 0, 0.01), 0.12, 0.02, _mat("plate felt", "#3A3F48", rough=0.8), v=48, bev=0.004, parent=plat)
    hs = _E("turntable control"); K.box("turntable control housing", (0, 0, 0.025), (0.045, 0.045, 0.05), _mat("control black", "#1A1B1E", rough=0.5), bev=0.004, parent=hs)
    _put(hs, (bt.x, bt.y, dz), yaw=yaw)
    K.cyl("turntable control stem", (bt.x, bt.y, dz + 0.06), 0.01, 0.02, _mat("control black", "#1A1B1E", rough=0.5), v=12, bev=0.0)
    btn = K.cyl("spin button", (bt.x, bt.y, dz + 0.085), 0.034, 0.03, _mat("button red", "#D0201A", rough=0.35, emit=0.6), v=20, bev=0.003)
    box = card_box("checked box", "#F2C230", s=0.8, seed=77); box.parent = plat; box.location = (0, 0, 0.02); box.rotation_euler = (0, 0, RAD(yaw))
    # polish 1 (judge: "have the magnifier find a blank space where a serial number should be"): a white label on the
    # box with a frame and NOTHING in it, the place a number would be
    K.box("serial label", (0.02, -0.13 * 0.8 / 2 - 0.003, 0.05), (0.075, 0.003, 0.034), _mat("label white", "#FFFFFF", rough=0.5), bev=0.0, parent=box)
    for zz in (0.036, 0.064): K.box("label rule", (0.02, -0.13 * 0.8 / 2 - 0.005, zz), (0.068, 0.002, 0.002), _mat("label rule", "#9A9A9A", rough=0.5), bev=0.0, parent=box)
    t_press = 0.34
    s.press(btn, [t_press], side="R", dur=0.07, depth=0.012, lift=0.04)
    s.move(plat, [(0.0, (tc.x, tc.y, dz + 0.04), (0, 0, 0)), (t_press + 0.02, (tc.x, tc.y, dz + 0.04), (0, 0, 0)), (0.9, (tc.x, tc.y, dz + 0.04), (0, 0, 540)), (1.0, (tc.x, tc.y, dz + 0.04), (0, 0, 540))], ease=True, by="machine")
    s.touch = ("spin button:turntable control", "checked box:turntable", "serial label:turntable", "label rule:turntable")
    # the magnifier on its arm, clamped to the desk's left end: the lens stands between the box and the lens of the camera
    lens_c = at(0.46, -0.12, dz + 0.16)
    base = at(0.42, left + 0.06, dz)
    stand = _E("magnifier")
    K.box("mag clamp", tuple(base + Vector((0, 0, 0.03))), (0.06, 0.08, 0.06), steel, bev=0.008, parent=stand)
    elbow = base + Vector((0, 0, 0.42)) + fw * 0.02
    K.capsule("mag rod 1", tuple(base + Vector((0, 0, 0.06))), tuple(elbow), 0.012, steel, parent=stand)
    K.capsule("mag rod 2", tuple(elbow), tuple(lens_c + rt * -0.13 + Vector((0, 0, 0.04))), 0.012, steel, parent=stand)
    ly = _to_lens(s, lens_c)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.12, minor_radius=0.014, major_segments=48, minor_segments=12, location=tuple(lens_c), rotation=(RAD(90), 0, RAD(ly)))
    ring = bpy.context.active_object; ring.name = "mag ring"; ring.data.materials.append(_mat("ring black", "#141414", rough=0.4))
    for pg in ring.data.polygons: pg.use_smooth = True
    gl = K.cyl("mag glass", tuple(lens_c), 0.115, 0.012, wrap_mat(), rot=(RAD(90), 0, RAD(ly)), v=48, bev=0.0, parent=stand)
    note = _E("loss note"); K.box("note paper", (0, 0, 0), (0.2, 0.14, 0.003), _mat("note paper", "#F4F0E2", rough=0.7), bev=0.0, parent=note)
    K.text("note sum", "-$50,000", (0, 0.0, 0.003), 0.04, (0, 0, 0), _mat("note ink", "#B01818", rough=0.6), extrude=0.001, parent=note)
    np_ = at(0.42, 0.12, dz + 0.002); _put(note, (np_.x, np_.y, np_.z)); note.rotation_euler = (0, 0, RAD(_to_lens(s, np_)))
    s.act([(0.0, "look", box), (0.04, "face", "neutral"), (0.38, "look", box), (0.3, "face", "worried"), (0.55, "face", "sad"), (0.74, "look", "lens")])
    s.happens("in a dark office at night under one desk lamp, he stands behind his desk and presses the red button of a small turntable; a sealed yellow card box turns slowly round on it behind a big magnifying glass on an arm, and the glass finds a white label where a serial number should be and it is blank, while beside it the pile of boxes on the desk grows tall; he looks up sad", _meshes(box) + [ring, gl, btn], 0.1, 0.95, moves=_meshes(box) + [btn])
    return s.done()


def shot5():
    """night, the shop's back lot under floodlights, the roll-up door patched: a row of yellow steel posts stands in
    front of it, the last one only half sunk; he swings a sledgehammer down on its cap three times and it drives into
    the ground with sparks and grit flying, and he turns to the lens"""
    s = D.Shot(globals(), "floodlit_lot_steel_posts"); s.sky("night", sun_az=20)
    s.hero(u=0.32, height=0.38, face_v=0.55, cam_h=0.75, yaw=34)
    FX.ground("gravel", area=(-14, 14, -6, 30), tint="#7A776F")
    hp = s.hand_point("R", "out", 0.0)
    out = Vector((hp.x, hp.y, 0)).normalized()
    pc = Vector((hp.x + out.x * 0.35, hp.y + out.y * 0.35 + 0.05, 0.0))      # the post he drives, just past his right hand's reach of the hammer head
    wy = pc.y + 1.6
    wall = FX.ph_mat("red_brick_03", scale=1.0, tint="#8A6458", name="night brick")
    K.box("shop wall", (0.5, wy + 0.1, 1.4), (9.0, 0.2, 2.8), wall, bev=0.0)
    ply = FX.ph_mat("weathered_planks", scale=0.5, tint="#C9A57A", name="plywood boards")
    for k in range(4): K.box("board over door", (pc.x + 0.2, wy - 0.03, 0.17 + 0.33 * k), (1.7, 0.03, 0.3), ply, bev=0.004)
    K.box("cross board", (pc.x + 0.2, wy - 0.06, 0.65), (1.9, 0.03, 0.18), ply, bev=0.004).rotation_euler = (0, RAD(32), 0)
    gd = person("night guard", "#2E3B52"); K.box("guard vest", (0, -0.002, 0.72), (0.31, 0.18, 0.3), _mat("hi vis", "#D8F02A", rough=0.6, emit=0.2), bev=0.05, parent=gd)
    _put(gd, (pc.x + 1.5, wy - 0.9, 0), yaw=_to_lens(s, (pc.x + 1.5, wy - 0.9, 0)) - 30, scale=0.85)
    s.glow(Vector((pc.x + 1.3, wy - 1.1, 0.4)), power=25.0, col=(1.0, 0.95, 0.8), r=0.05, name="guard torch")
    yl = FX.ph_mat("rusty_painted_metal", scale=0.4, tint="#F2C21B", name="post yellow", paint=True)
    posts = []
    for k, x in enumerate((-0.9, -0.3, 0.3, 0.9)):
        p = Vector((pc.x + 0.2 + x, wy - 0.7, 0))
        if k == 3: continue
        K.cyl("steel post", (p.x, p.y, 0.4), 0.07, 0.8, yl, v=24, bev=0.01); K.sph("post cap", (p.x, p.y, 0.8), 0.07, yl, scale=(1, 1, 0.5), seg=20, ring=10)
        for z in (0.55, 0.65): K.cyl("post band", (p.x, p.y, z), 0.072, 0.04, _mat("post black band", "#151515", rough=0.5), v=24, bev=0.0)
    s.model("flood_lights", at=(pc.x - 1.8, wy - 0.3, 0), yaw=160, scale=1.0)
    s.glow(Vector((pc.x - 0.6, pc.y - 0.6, 1.8)), power=160.0, col=(1.0, 0.97, 0.9), r=0.3, name="flood")
    s.model("plastic_monobloc_chair_01", at=(pc.x + 2.2, wy - 0.7, 0), yaw=200, scale=1.0)
    # Data is small (an arm under 20 cm, his head at his shoulders): the sledge swings OUT TO HIS SIDE, in the plane
    # of his right arm, never over his head (polish 2's overhead swing put the head through his ears and the handle
    # through his coat). The hand empty is turned so its X is his right; the hammer turns about its Y.
    o0 = s.hand_point("R", (0, 0, 0), 0.0)
    rt = s.hand_point("R", (0, 1, 0), 0.0) - o0; rt.z = 0; rt.normalize()
    hh = _E("hammer in his hand"); hh.rotation_mode = 'XYZ'; hh.rotation_euler = (0, 0, math.atan2(rt.y, rt.x)); hm = _E("sledgehammer"); hm.rotation_mode = 'XYZ'
    wood = FX.ph_mat("wood_floor", scale=0.2, tint="#A07A50", name="hammer handle wood")
    K.capsule("hammer handle", (0, 0, -0.04), (0, 0, 0.42), 0.018, wood, parent=hm, seg=12)
    K.box("hammer head", (0, 0, 0.46), (0.2, 0.085, 0.085), _mat("hammer steel", "#3C3F44", rough=0.35, metal=0.9), bev=0.012, parent=hm)
    hits = [0.3, 0.5, 0.7]; up_, dn_ = (0.25, 0.8, 0.25), (0.45, 0.8, -0.2)      # his head is 46 cm across and starts at his shoulders: the wind-up stays below it
    rk = [(0.0, (0, 0, 0), (0, 30, 0))]; hk = [(0.0, (0.5, 0.6, -0.3))]
    for i, t in enumerate(hits):                                 # each blow comes down 6 degrees further: the post is 5 cm lower each time
        ph = 90 + 6 * i
        rk += [(t - 0.1, (0, 0, 0), (0, 20, 0)), (t, (0, 0, 0), (0, ph, 0)), (t + 0.05, (0, 0, 0), (0, ph, 0))]
        hk += [(t - 0.1, up_), (t, dn_), (t + 0.05, dn_)]
    rk += [(1.0, (0, 0, 0), (0, 30, 0))]; hk += [(0.85, (0.5, 0.6, -0.3)), (1.0, (0.5, 0.6, -0.3))]
    s.move(hm, rk, ease=False, by="hand"); hm.parent = hh
    s.handle(hh, hk, side="R", back=None, under=0.0, both=False)      # ONE hand on the handle (a both-hands carry put the hammer in his belly)
    s.sc.frame_set(int(s.T(hits[0]) * D.FPS) + 1); bpy.context.view_layer.update()
    head = hm.matrix_world @ Vector((0, 0, 0.46)); s.sc.frame_set(1)
    pc = Vector((head.x, head.y, 0.0)); top0 = head.z - 0.1 - 0.035      # the post stands where the head comes down, its cap under the sledge face
    print(f"POST at {tuple(round(v, 2) for v in head)} seen at {s.see(head) if hasattr(s, 'see') else ''}")
    post = _E("new post"); L0 = top0
    K.cyl("new post body", (0, 0, L0 / 2), 0.07, L0, yl, v=24, bev=0.01, parent=post); K.sph("new post cap", (0, 0, L0), 0.07, yl, scale=(1, 1, 0.5), seg=20, ring=10, parent=post)
    for z in (L0 * 0.65, L0 * 0.78): K.cyl("new post band", (0, 0, z), 0.072, 0.04, _mat("post black band", "#151515", rough=0.5), v=24, bev=0.0, parent=post)
    post.location = (pc.x, pc.y, 0.0)
    for k in range(6): K.box("dug soil", (pc.x + 0.13 * math.cos(k), pc.y + 0.13 * math.sin(k), 0.015), (0.06, 0.05, 0.03), _mat("dug dirt", "#4A3A2C", rough=0.95), bev=0.01)
    sink = [0.0, 0.05, 0.1, 0.15]
    s.move(post, [(0.0, (pc.x, pc.y, 0.0), None)] + sum(([(t - 0.005, (pc.x, pc.y, -sink[i]), None), (t + 0.02, (pc.x, pc.y, -sink[i + 1]), None)] for i, t in enumerate(hits)), []) + [(1.0, (pc.x, pc.y, -sink[3]), None)], ease=False, by="hand")
    cap = Vector((pc.x, pc.y, top0 + 0.03))
    for i, t in enumerate(hits):
        s.flash(cap - Vector((0, 0, sink[i + 1])), t, power=300.0, col=(1.0, 0.7, 0.3), dur=0.15, r=0.1, name=f"strike {i}")
        s.debris(Vector((pc.x, pc.y, 0.02)), 10, t, _mat("grit", "#5A4A3A", rough=0.95), speed=1.4, size=(0.008, 0.02), seed=30 + i, spread=0.7, up=0.6)
        s.shake(t, amp=0.02, dur=0.25)
    s.act([(0.0, "look", post), (0.05, "face", "determined"), (hits[0] + 0.02, "face", "angry"), (hits[2] + 0.04, "face", "pleased"), (0.84, "look", "lens"), (0.88, "face", "wry")])
    s.happens("at night under floodlights behind a brick shop with a patched roll-up door, a row of yellow steel posts stands in front of the door; he swings a sledgehammer down onto the last post's cap, three times, sparks and grit flying, and it drives down into the ground", _meshes(hm) + _meshes(post), 0.15, 0.95, moves=_meshes(hm) + _meshes(post))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
