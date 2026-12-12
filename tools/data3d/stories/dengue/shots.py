"""how a tropical fever moved into Los Angeles (dengue: in October 2025 Los Angeles County confirmed a resident who had
not travelled caught it locally; 14 local cases in the county in 2024; the striped Aedes mosquito arrived about a
decade ago with international trade, passes the virus from an infected person to the next it bites, and lays its eggs
in the water of flower pots): a daily-pipeline GROUNDED explainer staged with store/director.py. The mosquito is
drawn big, black with white bands on its legs and body, so it reads at phone size. Five built places, one locked lens
each, five different events: on a backyard patio at dusk he swats at it and misses and it bites the resident's ankle;
on a bungalow street at night his flashlight sweeps the houses and their porch lights turn red; at a container port he
presses the button that swings a container open and they pour out of old tyres full of water; at a hot hillside picnic
he swats at one and misses and it carries the virus from a sick traveller to his friend; on a garden patio he tips out a pot saucer
squirming with larvae."""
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


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _key(o, path, keys, s):
    for t, v in keys:
        setattr(o, path, v); o.keyframe_insert(path, frame=D._F(s.T(t)))


def _label(name, body, loc, size, yaw, parent=None):
    """dark ink on a light band, standing up, facing the lens (yaw degrees about Z)"""
    root = _E(name)
    w = size * 0.62 * len(body) + size * 0.6
    K.box(name + " band", (0, 0.004, 0), (w, 0.01, size * 1.5), _mat("label band", "#EEEBE3", rough=0.6), bev=0.004, parent=root)
    K.text(name + " ink", body, (0, -0.004, -size * 0.36), size, (RAD(90), 0, 0), _mat("label ink", "#14161A", rough=0.6), extrude=0.002, parent=root)
    if parent: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw))
    return root


def _sign(name, body, base, size, yaw, post_h=0.5):
    """a sign on a wooden post standing on the ground at base: the board faces the lens"""
    wood = _mat("post wood", "#6B5236", rough=0.85)
    K.cyl(name + " post", (base.x, base.y, post_h / 2), 0.018, post_h, wood, v=10)
    return _label(name, body, (base.x, base.y - 0.022, post_h - size * 0.4), size, yaw)

def sitter(name, shirt, skin="#C99A7A", hair="#9A9A98", shorts="#3B4A5E"):
    """a seated fisherman: hips on a seat, thighs forward, shins down, a bare shin; origin at the hips' base"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.55); hr = _mat(f"hair {hair}", hair, rough=0.7)
    tr = _mat(f"shorts {shorts}", shorts, rough=0.8); shoe = _mat("boot white", "#E8E6DE", rough=0.5)
    for sx in (-1, 1):
        K.capsule(name + " thigh", (sx * 0.06, 0.0, 0.05), (sx * 0.065, -0.22, 0.06), 0.05, tr, parent=root, seg=12)
        K.capsule(name + " shin", (sx * 0.065, -0.23, 0.05), (sx * 0.065, -0.25, -0.28), 0.042, sk, parent=root, seg=12)
        K.box(name + " boot", (sx * 0.065, -0.27, -0.3), (0.08, 0.13, 0.07), shoe, bev=0.025, parent=root)
    K.capsule(name + " torso", (0, 0.04, 0.08), (0, 0.06, 0.42), 0.12, sh, parent=root, seg=16)
    K.cyl(name + " neck", (0, 0.06, 0.5), 0.035, 0.08, sk, parent=root, v=12)
    K.sph(name + " head", (0, 0.05, 0.62), 0.09, sk, scale=(0.9, 1.0, 1.1), parent=root, seg=24, ring=14)
    K.sph(name + " hair", (0, 0.07, 0.67), 0.092, hr, scale=(0.94, 1.02, 0.8), parent=root, seg=24, ring=14)
    K.sph(name + " nose", (0, -0.035, 0.61), 0.016, sk, parent=root, seg=10, ring=8)
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        K.sph(name + " eye", (sx * 0.03, -0.028, 0.645), 0.011, eye, parent=root, seg=10, ring=8)
        K.box(name + " brow", (sx * 0.03, -0.03, 0.668), (0.03, 0.008, 0.006), hr, bev=0.002, parent=root)
    K.box(name + " mouth", (0, -0.033, 0.585), (0.035, 0.006, 0.006), _mat("mouth dark", "#5A2A24", rough=0.5), bev=0.002, parent=root)
    K.cyl(name + " cap", (0, 0.04, 0.72), 0.095, 0.05, _mat("cap red", "#A8332A", rough=0.7), parent=root, v=20)
    K.box(name + " cap bill", (0, -0.06, 0.705), (0.12, 0.1, 0.012), _mat("cap red", "#A8332A", rough=0.7), bev=0.004, parent=root)
    for sx in (-1, 1):
        K.capsule(name + " upper arm", (sx * 0.13, 0.06, 0.4), (sx * 0.13, 0.02, 0.18), 0.035, sh, parent=root, seg=10)
        K.capsule(name + " forearm", (sx * 0.13, 0.02, 0.18), (sx * 0.08, -0.16, 0.12), 0.03, sk, parent=root, seg=10)
    return root


def wader(name, skin="#D9B59C", trunks="#2F5E9E", hair="#C9C9C4"):
    """an older swimmer: grey hair and brows, swim trunks, bare arms and legs; origin at his feet, front -Y. Every part is
    a direct child of the root"""
    root = _E(name)
    sk = _mat(f"skin {skin}", skin, rough=0.55); tr = _mat(f"trunks {trunks}", trunks, rough=0.7); hr = _mat(f"hair {hair}", hair, rough=0.7)
    for sx in (-1, 1):
        K.capsule(name + " leg", (sx * 0.07, 0, 0.05), (sx * 0.07, 0, 0.5), 0.055, sk, parent=root, seg=12)
    K.capsule(name + " trunks", (0, 0, 0.46), (0, 0, 0.58), 0.14, tr, parent=root, seg=16)
    K.capsule(name + " torso", (0, 0, 0.58), (0, 0.01, 0.88), 0.145, sk, parent=root, seg=16)
    K.sph(name + " belly", (0, -0.03, 0.66), 0.13, sk, scale=(1.0, 0.9, 0.9), parent=root, seg=16, ring=10)
    K.cyl(name + " neck", (0, 0.01, 0.97), 0.04, 0.08, sk, parent=root, v=12)
    K.sph(name + " head", (0, 0.0, 1.08), 0.1, sk, scale=(0.92, 1.0, 1.1), parent=root, seg=24, ring=14)
    K.sph(name + " hair", (0, 0.03, 1.13), 0.098, hr, scale=(0.96, 1.0, 0.72), parent=root, seg=24, ring=14)
    K.sph(name + " nose", (0, -0.095, 1.07), 0.017, sk, parent=root, seg=10, ring=8)
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        K.sph(name + " eye", (sx * 0.032, -0.088, 1.1), 0.011, eye, parent=root, seg=10, ring=8)
        K.box(name + " brow", (sx * 0.032, -0.09, 1.126), (0.034, 0.008, 0.009), hr, bev=0.002, parent=root)
    K.box(name + " mouth", (0, -0.093, 1.035), (0.035, 0.006, 0.006), _mat("mouth dark", "#5A2A24", rough=0.5), bev=0.002, parent=root)
    for sx in (-1, 1):
        K.capsule(name + " upper arm", (sx * 0.17, 0.01, 0.86), (sx * 0.21, -0.01, 0.64), 0.04, sk, parent=root, seg=10)
        K.capsule(name + " forearm", (sx * 0.21, -0.01, 0.64), (sx * 0.2, -0.09, 0.46), 0.034, sk, parent=root, seg=10)
    return root


# ------------------------------------------------------------------------------------------------------ the mosquito
def _alpha(m, a):
    m.blend_method = 'BLEND'
    b = m.node_tree.nodes.get("Principled BSDF")
    if b: b.inputs["Alpha"].default_value = a
    return m


def mosquito(name, sz=0.06, loc=(0, 0, 0), yaw=0.0):
    """an Aedes mosquito, scaled up: black body, white bands on its belly and legs, a white stripe down its back, a long
    beak, glassy wings on two pivots that beat. Seen side on (its head toward +X). Returns (root, belly, wings): belly is
    the blood that fills it, scaled 0 until it feeds. sz: half its body length"""
    root = _E(name)
    blk = bpy.data.materials.get("mosquito black") or _mat("mosquito black", "#141416", rough=0.45)
    wht = bpy.data.materials.get("mosquito white") or _mat("mosquito white", "#F2F2EE", rough=0.5)
    K.sph(name + " thorax", (0, 0, 0), 0.34 * sz, blk, scale=(1.1, 0.9, 0.95), parent=root, seg=16, ring=10)
    K.box(name + " stripe", (0.02 * sz, 0, 0.31 * sz), (0.42 * sz, 0.06 * sz, 0.04 * sz), wht, bev=0.01 * sz, parent=root)
    K.sph(name + " head", (0.48 * sz, 0, 0.04 * sz), 0.2 * sz, blk, parent=root, seg=14, ring=10)
    K.sph(name + " eye", (0.56 * sz, 0, 0.08 * sz), 0.12 * sz, _mat("mosquito eye", "#3A0E10", rough=0.25), scale=(0.8, 1.2, 1.0), parent=root, seg=12, ring=8)
    K.capsule(name + " beak", (0.62 * sz, 0, -0.02 * sz), (1.45 * sz, 0, -0.42 * sz), 0.05 * sz, blk, parent=root, seg=6)
    K.capsule(name + " abdomen", (-0.25 * sz, 0, -0.02 * sz), (-1.35 * sz, 0, -0.2 * sz), 0.24 * sz, blk, parent=root, seg=14)
    for j in range(4):
        x = -0.42 * sz - 0.25 * sz * j
        K.sph(name + " band", (x, 0, -0.05 * sz - 0.04 * sz * j), 0.235 * sz, wht, scale=(0.3, 1.06, 1.06), parent=root, seg=14, ring=8)
    belly = K.sph(name + " blood", (-0.8 * sz, 0, -0.12 * sz), 0.31 * sz, _mat("mosquito blood", "#B0101A", rough=0.3, emit=0.6), scale=(1.9, 1.0, 1.0), parent=root, seg=14, ring=8)
    belly.scale = (0.001,) * 3
    for k, x in enumerate((0.22, 0.02, -0.18)):
        for sy in (-1, 1):
            a = Vector((x * sz, sy * 0.14 * sz, -0.12 * sz)); kn = Vector((x * sz + (0.5 - 0.35 * k) * sz, sy * 0.55 * sz, 0.25 * sz))
            ft = Vector((x * sz + (0.9 - 0.75 * k) * sz, sy * 0.85 * sz, -1.0 * sz))
            K.capsule(name + " leg", tuple(a), tuple(kn), 0.035 * sz, blk, parent=root, seg=6)
            for j in range(3):                                     # the shin in black and white bands
                p0 = kn.lerp(ft, j / 3); p1 = kn.lerp(ft, (j + 1) / 3)
                K.capsule(name + " leg", tuple(p0), tuple(p1), 0.032 * sz, (blk, wht)[j % 2], parent=root, seg=6)
    gl = bpy.data.materials.get("mosquito wing") or _alpha(_mat("mosquito wing", "#DCE6EE", rough=0.1), 0.35)
    wings = []
    for sy in (-1, 1):
        pv = _E(name + " wing pivot", parent=root, loc=(-0.05 * sz, sy * 0.12 * sz, 0.24 * sz))
        K.sph(name + " wing", (-0.55 * sz, sy * 0.45 * sz, 0.1 * sz), 0.5 * sz, gl, scale=(1.5, 0.75, 0.05), parent=pv, seg=14, ring=8)
        wings.append(pv)
    root.location = loc; root.rotation_euler = (0, 0, yaw)
    return root, belly, wings


def buzz(s, wings, t0=0.0, t1=1.0, amp=40.0):
    """its wings beat, a frame up, a frame down, while it flies"""
    n0, n1 = D._F(s.T(t0)), D._F(s.T(t1))
    for f in range(n0, n1 + 1):
        a = RAD(amp) * (1 if f % 2 else -0.6)
        for k, w in enumerate(wings):
            w.rotation_euler = ((a if k else -a), 0, 0); w.keyframe_insert("rotation_euler", frame=f)


def fly(o, s, keys, seed=0, wob=0.02):
    """it flies through keys [(t, point)], wobbling the way a mosquito does, never a straight glide"""
    rnd = random.Random(seed); out = []
    for i, (t, p) in enumerate(keys):
        p = Vector(p)
        if 0 < i < len(keys) - 1: p = p + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * wob
        out.append((t, tuple(p), None))
    s.move(o, out, ease=False, by="self")


def feed(belly, s, t0, t1):
    _key(belly, "scale", [(0.0, (0.001,) * 3), (t0, (0.001,) * 3), (t1, (1, 1, 1)), (1.0, (1, 1, 1))], s)


def flush(matname, s, t0, t1, strength=0.7):
    """his skin goes hot and red: the fever"""
    m = bpy.data.materials.get(matname); b = m.node_tree.nodes.get("Principled BSDF") if m else None
    if not b: return
    if "Emission Color" in b.inputs: b.inputs["Emission Color"].default_value = (1.0, 0.18, 0.08, 1.0)
    if "Emission Strength" in b.inputs:
        for t, v in ((0.0, 0.0), (t0, 0.0), (t1, strength), (1.0, strength)):
            b.inputs["Emission Strength"].default_value = v; b.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))


def facing(s, p):
    v = Vector((s.C.x - p.x, s.C.y - p.y, 0)); return math.atan2(v.x, -v.y)


def palm(name, base, h=3.2, seed=0, lean=0.12):
    """a Los Angeles fan-topped palm: a tall thin ringed trunk that leans a little, and a burst of drooping green fronds"""
    rnd = random.Random(seed); base = Vector(base)
    bark = bpy.data.materials.get("palm bark") or _mat("palm bark", "#8A7558", rough=0.9)
    ring = bpy.data.materials.get("palm ring") or _mat("palm ring", "#6A5840", rough=0.9)
    leaf = bpy.data.materials.get("palm frond") or _mat("palm frond", "#3F7A32", rough=0.75)
    a = rnd.uniform(0, 6.28); top = base + Vector((lean * h * math.cos(a), lean * h * math.sin(a), h)); v = top - base
    K.cyl(name + " trunk", tuple((base + top) / 2), 0.07, v.length, bark, rot=tuple(v.to_track_quat('Z', 'Y').to_euler()), v=12)
    for j in range(1, 9):
        p = base.lerp(top, j / 9); K.cyl(name + " ring", tuple(p), 0.076, 0.03, ring, rot=tuple(v.to_track_quat('Z', 'Y').to_euler()), v=12)
    K.sph(name + " crown", tuple(top), 0.16, ring, seg=12, ring=8)
    for k in range(11):
        b = 2 * math.pi * k / 11 + rnd.uniform(-0.15, 0.15); d = Vector((math.cos(b), math.sin(b), 0))
        mid = top + d * 0.55 + Vector((0, 0, -0.05 if k % 2 else 0.08))
        f = K.sph(name + " frond", tuple(mid), 1.0, leaf, scale=(0.62, 0.16, 0.03), seg=12, ring=6)
        f.rotation_euler = (0, RAD(25 + 12 * (k % 3)), b)


def person(name, shirt, pants="#3A4458", skin="#C99A7A", hair="#2A2018", h=1.2):
    """a standing person, every part a direct child of the root at the feet, front -Y: shoes, long trousers, a shirt,
    bare forearms and a face; its own skin and shirt materials, so it alone can flush red"""
    root = _E(name); k = h / 1.2
    sk = _mat(f"skin {name}", skin, rough=0.55); sh = _mat(f"shirt {name}", shirt, rough=0.8)
    tr = bpy.data.materials.get(f"trousers {pants}") or _mat(f"trousers {pants}", pants, rough=0.8)
    hr = bpy.data.materials.get(f"hair {hair}") or _mat(f"hair {hair}", hair, rough=0.7)
    shoe = bpy.data.materials.get("shoe dark") or _mat("shoe dark", "#2A2624", rough=0.6)
    for sx in (-1, 1):
        K.box(name + " shoe", (sx * 0.06 * k, -0.03 * k, 0.03 * k), (0.08 * k, 0.15 * k, 0.06 * k), shoe, bev=0.02 * k, parent=root)
        K.capsule(name + " leg", (sx * 0.06 * k, 0, 0.08 * k), (sx * 0.06 * k, 0, 0.5 * k), 0.05 * k, tr, parent=root, seg=12)
    K.capsule(name + " torso", (0, 0, 0.56 * k), (0, 0, 0.84 * k), 0.13 * k, sh, parent=root, seg=16)
    K.cyl(name + " neck", (0, 0, 0.93 * k), 0.035 * k, 0.08 * k, sk, parent=root, v=12)
    K.sph(name + " head", (0, 0, 1.04 * k), 0.095 * k, sk, scale=(0.92, 1.0, 1.1), parent=root, seg=22, ring=12)
    K.sph(name + " hair", (0, 0.02 * k, 1.09 * k), 0.094 * k, hr, scale=(0.96, 1.0, 0.72), parent=root, seg=22, ring=12)
    eye = bpy.data.materials.get("eye dark") or _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        K.sph(name + " eye", (sx * 0.03 * k, -0.085 * k, 1.06 * k), 0.011 * k, eye, parent=root, seg=10, ring=8)
        K.capsule(name + " upper arm", (sx * 0.16 * k, 0, 0.82 * k), (sx * 0.18 * k, 0, 0.62 * k), 0.038 * k, sh, parent=root, seg=10)
        K.capsule(name + " forearm", (sx * 0.18 * k, 0, 0.62 * k), (sx * 0.18 * k, -0.02 * k, 0.44 * k), 0.032 * k, sk, parent=root, seg=10)
    return root


# ======================================================================================================= shot 1
def shot1():
    """a Los Angeles backyard patio at dusk, a stucco house with a tile roof, a lemon tree, a LOS ANGELES sign: a
    resident sits in a deck chair; a big striped mosquito flies in, he swings a fly swatter at it and misses, it flies
    to the resident's ankle and bites, its belly fills red, and the resident flushes red with fever"""
    s = D.Shot(globals(), "san_gabriel_backyard_patio_dusk")
    s.sky("dusk", sun_az=-110)
    s.ground("lawn", area=(-14, 14, -6, 40))
    s.hero(u=0.22, height=0.36, face_v=0.55, cam_h=0.72, yaw=28)
    pav = _mat("patio pavers", "#B9A88E", rough=0.85)
    pc = s.at(0.55, 1.8)
    K.box("patio slab", (pc.x, pc.y, 0.005), (3.4, 2.6, 0.02), pav, bev=0.004)
    for k in range(8): K.box("patio joint", (pc.x - 1.5 + 0.43 * k, pc.y, 0.016), (0.012, 2.6, 0.003), _mat("joint grey", "#8E8270", rough=0.9), bev=0.0)
    s.kit("house", u=0.55, depth=5.2, yaw=-8, h=1.0, wall="#E3C9A4", roof="#A8553A", seed=31, storeys=1, weather=0.2, lit=(0, 1))
    s.kit("house", u=0.05, depth=7.5, yaw=12, h=1.0, wall="#D9D2C2", roof="#8C4A32", seed=33, storeys=1, weather=0.2)
    lt = s.at(0.92, 3.0)                                         # the lemon tree
    K.cyl("lemon trunk", (lt.x, lt.y, 0.45), 0.05, 0.9, _mat("lemon bark", "#6A5440", rough=0.9), v=10)
    K.sph("lemon crown", (lt.x, lt.y, 1.05), 0.5, _mat("lemon leaves", "#3E6A2E", rough=0.85), scale=(1.0, 1.0, 0.8), seg=18, ring=10)
    rl = random.Random(4)
    for k in range(9):
        a = rl.uniform(0, 6.28); K.sph("lemon", (lt.x + 0.42 * math.cos(a), lt.y + 0.42 * math.sin(a) - 0.1, 1.0 + rl.uniform(-0.25, 0.25)), 0.045, _mat("lemon yellow", "#F2C81E", rough=0.5), scale=(1.0, 1.0, 1.25), seg=10, ring=8)
    s.model("potted_plant_01", u=0.78, depth=3.6)
    sg = s.at(0.42, 3.4)
    _sign("la sign", "LOS ANGELES", sg, 0.06, 0, post_h=0.78)
    _label("la date", "OCT 2025", (sg.x, sg.y - 0.024, 0.56), 0.055, 0)
    s.glow(s.at(0.5, 4.4, 0.8), power=25.0, col=(1.0, 0.75, 0.45), r=0.3, name="porch lamp")
    # the resident in his deck chair, facing us a little
    rp = s.at(0.64, 2.3); rp.z = 0.34
    man = sitter("resident", "#4F7FA8", skin="#B98A68", hair="#2A2018")
    man.location = tuple(rp); man.rotation_euler = (0, 0, facing(s, rp) + RAD(-15))
    ch = _E("deck chair")
    web = _mat("chair webbing", "#2E8A7A", rough=0.7); alu = _mat("chair frame", "#C8CCD0", rough=0.3, metal=0.8)
    K.box("deck chair seat", (0, -0.06, 0.27), (0.34, 0.34, 0.025), web, bev=0.006, parent=ch)
    K.box("deck chair back", (0, 0.12, 0.5), (0.34, 0.025, 0.44), web, bev=0.006, parent=ch)
    for sx in (-1, 1):
        for sy in (-0.2, 0.1): K.cyl("deck chair leg", (sx * 0.17, sy, 0.13), 0.01, 0.26, alu, v=8, parent=ch)
    ch.location = (rp.x, rp.y, 0); ch.rotation_euler = (0, 0, facing(s, rp) + RAD(-15))
    bpy.context.view_layer.update()
    ankle = man.matrix_world @ Vector((0.065, -0.29, -0.08))     # the front of his bare shin
    for k, (u, d, h) in enumerate(((0.1, 6.2, 3.6), (1.0, 5.6, 3.1), (0.78, 8.5, 3.9))): palm(f"palm {k}", s.at(u, d), h, seed=k)
    # the mosquito: in from the right, past his swatter, round, and its needle into the shin
    SZ = 0.15; ROT = (0, RAD(35), RAD(180))
    mq, belly, wings = mosquito("mosquito", SZ, yaw=RAD(180))
    from mathutils import Euler
    land = ankle - Euler(ROT, 'XYZ').to_matrix() @ Vector((1.45 * SZ, 0, -0.42 * SZ))
    hp = s.hand_point("R", "out", 0.3)
    fly(mq, s, [(0.0, s.at(1.08, 1.4, 0.85)), (0.12, hp + Vector((0.18, -0.05, 0.25))), (0.26, hp + Vector((0.05, -0.08, 0.3))),
                (0.34, hp + Vector((0.12, -0.12, 0.42))), (0.42, hp.lerp(ankle, 0.5) + Vector((0, -0.1, 0.35))), (0.52, land + Vector((0.04, -0.06, 0.12))),
                (0.56, land), (1.0, land)], seed=3, wob=0.03)
    _key(mq, "rotation_euler", [(0.0, (0, 0, RAD(180))), (0.46, (0, 0, RAD(180))), (0.54, (0, RAD(35), RAD(180))), (1.0, (0, RAD(35), RAD(180)))], s)
    buzz(s, wings, 0.0, 0.56); buzz(s, wings, 0.56, 1.0, amp=8.0)
    feed(belly, s, 0.58, 0.78)
    flush("skin #B98A68", s, 0.66, 0.88, strength=1.3)
    welt = K.sph("bite welt", tuple(ankle + Vector((0, -0.022, 0.0))), 0.026, _mat("welt red", "#D8302A", rough=0.4, emit=1.2), scale=(1, 0.6, 1), seg=12, ring=8)
    _key(welt, "scale", [(0.0, (0.001,) * 3), (0.6, (0.001,) * 3), (0.8, (1.2, 0.7, 1.2)), (1.0, (1.3, 0.75, 1.3))], s)
    s.glow(Vector((rp.x, rp.y - 0.3, 0.7)), power=6.0, col=(1.0, 0.25, 0.15), keys=[(0.0, 0.0), (0.66, 0.0), (0.88, 1.0), (1.0, 1.0)], r=0.2, name="fever glow")
    # the fly swatter: he raises it at his side and strikes where it was, and it is gone
    sw = _E("fly swatter")
    K.cyl("fly swatter handle", (0, 0, 0.11), 0.007, 0.24, _mat("swatter handle", "#E8E4DA", rough=0.5), v=8, parent=sw)
    K.box("fly swatter head", (0, 0, 0.28), (0.12, 0.006, 0.12), _mat("swatter red", "#D23A2A", rough=0.5), bev=0.01, parent=sw)
    for j in range(4): K.box("fly swatter mesh", (-0.045 + 0.03 * j, -0.004, 0.28), (0.005, 0.003, 0.11), _mat("swatter dark", "#8E1E16", rough=0.5), bev=0.0, parent=sw)
    sw.rotation_euler = (0, RAD(28), 0)
    s.act([(0.5, "turn", 52, 0.7)])                        # locomotion before the hand, so his hand keys follow the turned body
    s.handle(sw, [(0.0, "out"), (0.2, (0.1, 0.8, 0.32)), (0.3, (0.4, 0.8, 0.38)), (0.37, (0.55, 0.7, 0.05)), (0.42, (0.5, 0.72, 0.02)), (0.48, "out"), (1.0, "out")],
             side="R", back=None, both=False, lead=0.6, under=0.0)
    s.touch = ("mosquito:resident", "resident:resident", "resident:deck chair", "deck chair:deck chair", "deck chair:resident", "patio:patio", "lemon:lemon",
               "la sign:", "la date:", "fly swatter:fly swatter", "patio joint:patio slab", "palm:", "bite welt:", "mosquito:bite welt", "bite welt:resident")
    s.act([(0.02, "look", mq), (0.05, "face", "determined"), (0.36, "face", "surprised"), (0.5, "look", man),
           (0.62, "face", "alarmed"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("on a Los Angeles backyard patio at dusk a big black-and-white striped mosquito flies in; he swings a red fly swatter at it and misses; it flies to the resident in the deck chair, bites his ankle, its belly fills red with blood and the man flushes red with fever",
              _meshes(mq) + _meshes(sw), 0.1, 0.9, moves=_meshes(sw))
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a sunny Los Angeles street of palms and bungalows: fourteen neighbours stand along the sidewalk, and one after
    another they go red with fever: he walks up to a tally post and each press of its red button turns the next few red
    while the count over the street jumps to 14 under LOS ANGELES 2024"""
    s = D.Shot(globals(), "palm_street_afternoon")
    s.sky("afternoon", sun_az=-130)
    s.ground("lawn", area=(-14, 14, -6, 40))
    s.hero(u=0.14, height=0.32, face_v=0.5, cam_h=0.95, yaw=18)
    for k, (u, d, yw, wl, rf) in enumerate(((0.3, 7.5, -10, "#E3C9A4", "#A8553A"), (0.85, 8.0, 8, "#C9D6D2", "#8C4A32"), (1.35, 7.0, 15, "#EAD9B8", "#9A5A3C"))):
        s.kit("house", u=u, depth=d, yaw=yw, h=1.0, wall=wl, roof=rf, seed=40 + k, storeys=1, weather=0.15)
    for k, (u, d, h) in enumerate(((0.05, 5.8, 3.6), (0.58, 6.3, 4.0), (1.1, 6.0, 3.4), (1.45, 7.5, 3.8))): palm(f"palm {k}", s.at(u, d), h, seed=10 + k)
    walk = _mat("sidewalk", "#C8C2B6", rough=0.85); c0 = s.at(0.2, 3.3); c1 = s.at(1.3, 3.3); v = c1 - c0
    K.box("sidewalk", tuple((c0 + c1) / 2 + Vector((0, 0, 0.01))), (v.length + 2.0, 1.6, 0.02), walk, bev=0.004).rotation_euler = (0, 0, math.atan2(v.y, v.x))
    # the fourteen: two rows along the sidewalk, each its own skin and shirt
    shirts = ("#3A6A9A", "#D8B040", "#5A8A4A", "#B84A3A", "#7A5A9A", "#E08A3A", "#3A8A8A", "#9A9A9A", "#C86A8A", "#4A5AAA", "#8A6A4A", "#6AAAD0", "#D0D0C0", "#AA4A6A")
    skins = ("#C99A7A", "#8A5A40", "#E2C0A0", "#B98A68", "#6E4630", "#D9B59C", "#A87A58")
    folk = []
    for n in range(14):
        row = n % 2; i = n // 2
        p = s.at(0.34 + 0.095 * i + 0.045 * row, 2.9 + 0.7 * row)
        f = person(f"neighbour {n}", shirts[n], skin=skins[n % 7], hair=("#2A2018", "#5A3A20", "#9A9A98", "#1A1512")[n % 4], h=1.0 + 0.08 * ((n * 7) % 3))
        f.location = tuple(p); f.rotation_euler = (0, 0, facing(s, p)); folk.append(f)
    order = sorted(range(14), key=lambda n: (folk[n].location.x))
    s.act([(0.02, "step", (0.07, -0.15), 0.9)])                 # he walks up to the tally post first (before any hand)
    # the tally post at his hand: each press of its big red button counts the next ones who fell sick
    hp = s.hand_point("R", (0.5, 0.95, -0.42), 0.3)
    pb = Vector((hp.x, hp.y, 0)); top = hp.z - 0.035
    K.box("tally post", (pb.x, pb.y, top / 2), (0.1, 0.1, top), _mat("tally post white", "#E8E6E0", rough=0.5), bev=0.01)
    K.box("tally pad", (pb.x, pb.y, top + 0.012), (0.12, 0.12, 0.024), _mat("pad black", "#1C1D20", rough=0.4), bev=0.006)
    btn = K.cyl("tally button", (pb.x, pb.y, top + 0.034), 0.035, 0.022, _mat("button red", "#D8302A", rough=0.35, emit=0.6), v=20)
    presses = [0.3, 0.45, 0.6, 0.75]; upto = [4, 8, 11, 14]
    s.press(btn, presses, side="R", depth=0.01, hover=0.03, lift=0.06, dur=0.04)
    for k, (tp, n1) in enumerate(zip(presses, upto)):          # each press: the next ones go red with fever, the count jumps
        n0 = upto[k - 1] if k else 0
        for j in range(n0, n1):
            n = order[j]; t0 = tp + 0.01 + 0.012 * (j - n0)
            flush(f"skin neighbour {n}", s, t0, t0 + 0.04, strength=1.4); flush(f"shirt neighbour {n}", s, t0, t0 + 0.04, strength=0.9)
    # the count over the street: LOS ANGELES 2024, and the number that jumps with each press, up to 14
    bc = s.at(0.66, 4.6); wood = _mat("board post", "#5A4632", rough=0.85)
    for dx in (-0.55, 0.55): K.cyl("count board post", (bc.x + dx, bc.y, 1.0), 0.03, 2.0, wood, v=10)
    K.box("count board", (bc.x, bc.y + 0.02, 1.85), (1.5, 0.04, 0.62), _mat("board navy", "#1E2A44", rough=0.6), bev=0.01)
    _label("count head", "LOS ANGELES 2024", (bc.x, bc.y - 0.02, 2.06), 0.1, 0)
    nums = []
    for k, (tp, n1) in enumerate(zip(presses, upto)):
        o = _label(f"count {n1}", f"{n1} SICK", (bc.x, bc.y - 0.02, 1.76), 0.17, 0)
        s.appear(o, 0.0, show=False); s.appear(o, tp + 0.01, show=True)
        if k < len(presses) - 1: s.appear(o, presses[k + 1] + 0.01, show=False)
        nums.append(o)
    s.touch = ("neighbour:", "count:", "count board:", "count board post:", "count head:", "palm:", "sidewalk:", "tally button:tally pad", "tally pad:tally post", "tally:tally")
    s.act([(0.02, "look", btn), (0.05, "face", "determined"), (0.22, "look", folk[order[1]]), (0.4, "face", "surprised"), (0.5, "look", folk[order[7]]),
           (0.66, "look", folk[order[12]]), (0.86, "look", "lens"), (0.88, "face", "alarmed")])
    s.happens("on a sunny Los Angeles street of palms and bungalows fourteen neighbours stand along the sidewalk; each press of the big red button on the tally post at his hand turns the next few red with fever while the count on the board over the street jumps 4, 8, 11, 14 SICK under LOS ANGELES 2024",
              _meshes(btn) + [x for f in folk for x in _meshes(f)][:40] + [x for o in nums for x in _meshes(o)], 0.3, 0.8, moves=[])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a container port at hard noon, stacks of corrugated shipping containers and a gantry crane: beside him a red
    container on the dock, its doors shut; he presses the big green button on the post at his hand and its doors swing
    open: inside, old tyres holding rainwater, and out of them a swarm of the striped mosquitoes pours into the air"""
    s = D.Shot(globals(), "container_port_yard_noon")
    s.sky("noon", sun_az=-30)
    s.ground("gravel", area=(-14, 14, -6, 40))
    s.hero(u=0.2, height=0.34, face_v=0.55, cam_h=0.75, yaw=34)
    rib = lambda o, w, h, m, n: None
    def container(name, c, yaw, col, label=None):
        root = _E(name); m = _mat(f"container {col}", col, rough=0.55, metal=0.3); dk = _mat(f"container rib {col}", col, rough=0.6, metal=0.3)
        L, W, H = 2.4, 0.95, 1.0
        if label:                                                   # the cargo one is open at its near end: walls, floor, roof, back
            for (x, z, w, h) in ((-W / 2 + 0.015, H / 2, 0.03, H), (W / 2 - 0.015, H / 2, 0.03, H), (0, 0.015, W, 0.03), (0, H - 0.015, W, 0.03)):
                K.box(name + " shell", (x, 0, z), (w, L, h), m, bev=0.004, parent=root)
            K.box(name + " shell", (0, L / 2 - 0.015, H / 2), (W, 0.03, H), m, bev=0.004, parent=root)
            K.box(name + " floor", (0, 0, 0.035), (W - 0.06, L - 0.06, 0.012), _mat("container floor", "#5A4632", rough=0.8), bev=0.0, parent=root)
        else:
            K.box(name + " shell", (0, 0, H / 2), (W, L, H), m, bev=0.01, parent=root)
        for j in range(16):                                         # its corrugation down both long sides
            y = -L / 2 + 0.08 + j * (L - 0.16) / 15
            for sx in (-1, 1): K.box(name + " rib", (sx * (W / 2 + 0.008), y, H / 2), (0.016, 0.05, H - 0.06), dk, bev=0.002, parent=root)
        if label: _label(name + " label", label, (-W / 2 - 0.03, 0, H * 0.72), 0.09, 90, parent=root)
        root.location = c; root.rotation_euler = (0, 0, yaw)
        return root
    cols = ("#2F5E9E", "#C8A232", "#3E7E5A", "#8E3A2E", "#5A6E7E", "#D2702A")
    rnd = random.Random(5)
    for j, dep in enumerate((6.0, 7.2, 8.4)):                     # the stacks behind, three high
        for i in range(5):
            c = s.at(0.05 + 0.24 * i, dep)
            for z in range(3 - (i + j) % 2): container(f"stack container {j}{i}{z}", (c.x, c.y, z * 1.02), RAD(90), cols[(i + j + z) % 6])
    for sx in (-1, 1):                                              # the gantry crane over them
        p = s.at(0.5 + 0.38 * sx, 9.5)
        K.box("crane leg", (p.x, p.y, 2.6), (0.22, 0.22, 5.2), _mat("crane blue", "#2A5EA8", rough=0.5, metal=0.5), bev=0.01)
    a = s.at(0.12, 9.5); b = s.at(0.88, 9.5); m = (a + b) / 2
    bm = K.box("crane beam", (m.x, m.y, 5.2), ((b - a).length + 0.6, 0.3, 0.3), _mat("crane blue", "#2A5EA8", rough=0.5, metal=0.5), bev=0.01)
    bm.rotation_euler = (0, 0, math.atan2((b - a).y, (b - a).x))
    # the button post at his hand
    hp = s.hand_point("R", (0.5, 0.95, -0.42), 0.0)              # low and out at his side, clear of his head and his hanging arm
    pb = Vector((hp.x, hp.y, 0)); top = hp.z - 0.035
    K.box("button post", (pb.x, pb.y, top / 2), (0.1, 0.1, top), _mat("post yellow", "#E2B42A", rough=0.5), bev=0.01)
    K.box("button pad", (pb.x, pb.y, top + 0.012), (0.12, 0.12, 0.024), _mat("pad black", "#1C1D20", rough=0.4), bev=0.006)
    btn = K.cyl("green button", (pb.x, pb.y, top + 0.034), 0.035, 0.022, _mat("button green", "#2EB84A", rough=0.35, emit=0.6), v=20)
    # the container beside him, its doors toward us, and what rode inside it
    cc = s.at(0.64, 4.4)
    box = container("cargo container", (cc.x, cc.y, 0), RAD(90) + math.atan2(s.rt.y, s.rt.x) - RAD(90), "#B23A2A", label="IMPORT")
    bpy.context.view_layer.update()
    M = box.matrix_world
    sh = _E("container shutter")                             # built at the origin, then placed: K takes absolute positions
    K.box("container shutter panel", (0, 0, -0.48), (0.92, 0.02, 0.96), _mat("container #B23A2A", "#B23A2A", rough=0.55, metal=0.3), bev=0.006, parent=sh)
    for j in range(9): K.box("container shutter slat", (0, -0.012, -0.92 + 0.11 * j), (0.9, 0.006, 0.012), _mat("bar steel", "#8A8E92", rough=0.4, metal=0.8), bev=0.0, parent=sh)
    sh.location = tuple(M @ Vector((0, -1.215, 0.98))); sh.rotation_euler = box.rotation_euler.copy()
    s.press(btn, [0.13], side="R", depth=0.01, hover=0.03, lift=0.06)
    s0 = Vector(sh.location)                                # it rolls up into the drum at the top of the opening
    s.move(sh, [(0.0, tuple(s0), None), (1.0, tuple(s0), None)], by="machine")
    _key(sh, "scale", [(0.0, (1, 1, 1)), (0.2, (1, 1, 1)), (0.34, (1, 1, 0.04)), (1.0, (1, 1, 0.04))], s)
    doors = [(sh, 1)]
    tyres = []
    for k, (x, y, z) in enumerate(((-0.2, -0.85, 0.0), (0.22, -0.8, 0.0), (0.0, -0.75, 0.22), (-0.2, -0.4, 0.0), (0.22, -0.35, 0.0))):
        p = M @ Vector((x, y, z))
        t = s.model("old_tyre", at=(p.x, p.y, p.z + 0.01), yaw=rnd.uniform(0, 90), scale=1.0)
        tyres.append(p)
    s.glow(M @ Vector((0, -0.6, 0.6)), power=20.0, col=(1.0, 0.95, 0.85), keys=[(0.0, 0.0), (0.24, 0.0), (0.36, 1.0), (1.0, 1.0)], r=0.3, name="container inside light")
    pt = s.at(0.84, 3.1); palm("dock palm", pt, 1.55, seed=7, lean=0.06)          # the palm they settle on, and stay
    _sign("ca sign", "WELCOME TO CALIFORNIA", s.at(0.68, 1.6), 0.045, 0, post_h=1.05)
    crown = Vector((pt.x, pt.y, 1.55)); rl = random.Random(17)
    swarm_ = []
    for k in range(18):                                             # they pour out of the tyres, up and out of the doors
        p0 = Vector(tyres[k % len(tyres)]) + Vector((0, 0, 0.2)); mq, belly, wings = mosquito(f"swarm mosquito {k}", rnd.uniform(0.13, 0.16), loc=tuple(p0), yaw=rnd.uniform(-0.6, 0.6) + (math.pi if k % 2 else 0))
        t0 = 0.3 + 0.025 * k
        out = M @ Vector((rnd.uniform(-0.4, 0.4), -1.8 - rnd.uniform(0, 0.8), 0.5 + rnd.uniform(0, 0.4)))
        b = 2 * math.pi * k / 18 + rl.uniform(-0.1, 0.1); d = Vector((math.cos(b), math.sin(b), 0))
        land = crown + d * rl.uniform(0.35, 0.8) + Vector((0, 0, 0.06))
        s.appear(mq, t0); t1 = min(0.9, t0 + 0.38)
        fly(mq, s, [(0.0, p0), (t0, p0), (t0 + 0.12, out), (t1, land), (1.0, land)], seed=60 + k, wob=0.06)
        buzz(s, wings, t0, t1); buzz(s, wings, t1, 1.0, amp=6.0)
        swarm_.append(mq)
    s.touch = ("cargo container:cargo container", "container shutter:cargo container", "cargo container:container shutter", "container shutter slat:container shutter", "old_tyre:cargo container",
               "old_tyre:old_tyre", "swarm mosquito:swarm mosquito", "old_tyre:swarm mosquito", "swarm mosquito:old_tyre", "swarm mosquito:cargo container", "swarm mosquito:", "dock palm:", "ca sign:", "swarm mosquito:dock palm", "stack container:", "crane:", "button:button", "green button:button pad", "button pad:button post", "container door bar:container door")
    s.act([(0.02, "look", btn), (0.05, "face", "determined"), (0.36, "look", box), (0.4, "face", "surprised"), (0.5, "turn", 60, 0.8), (0.62, "face", "alarmed"),
           (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("at a container port at noon he presses a big green button on a post and the shutter of a red IMPORT shipping container rolls up; inside are old tyres holding rainwater, and a swarm of big black-and-white striped mosquitoes pours out of them, flies to the palm tree by the WELCOME TO CALIFORNIA sign and settles on it to stay",
              _meshes(btn) + [x for pv, sx in doors for x in _meshes(pv)] + [x for m in swarm_ for x in _meshes(m)], 0.13, 0.9, moves=[x for pv, sx in doors for x in _meshes(pv)])
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """a picnic on dry golden hills on a hot afternoon: a traveller just back from the tropics, suitcase at his feet,
    flushed with dengue, and his friend beside him; the striped mosquito bites the traveller's arm and its belly fills
    red, flies to the friend and bites him, and the friend flushes red too; Data swats at it as it passes him and misses"""
    s = D.Shot(globals(), "golden_hills_picnic_noon")
    s.sky("afternoon", sun_az=-60)
    s.ground("meadow", area=(-14, 14, -6, 40), tint="#C8A860")
    s.hero(u=0.2, height=0.33, face_v=0.55, cam_h=0.8, yaw=30)
    hill = _mat("golden hill", "#C9A45A", rough=0.95)
    for k, (u, dep, r) in enumerate(((0.1, 14.0, 5.0), (0.5, 17.0, 6.5), (0.95, 13.0, 4.5))):
        p = s.at(u, dep); K.sph("golden hill", (p.x, p.y, -r * 0.7), r, hill, scale=(1.6, 1.0, 1.0), seg=28, ring=14)
    for u, dep in ((0.85, 6.5), (0.15, 8.0)):                       # a valley oak or two
        p = s.at(u, dep)
        K.cyl("oak trunk", (p.x, p.y, 0.5), 0.08, 1.0, _mat("oak bark", "#5A4838", rough=0.9), v=10)
        K.sph("oak crown", (p.x, p.y, 1.25), 0.85, _mat("oak leaves", "#5A6A34", rough=0.9), scale=(1.3, 1.1, 0.7), seg=18, ring=10)
    bl = s.at(0.72, 2.6)
    blanket = K.box("picnic blanket", (bl.x, bl.y, 0.006), (1.6, 1.1, 0.01), _mat("blanket red", "#B8322A", rough=0.9), bev=0.0)
    for j in range(5): K.box("blanket check", (bl.x - 0.64 + 0.32 * j, bl.y, 0.012), (0.08, 1.1, 0.004), _mat("blanket white", "#EEE8DA", rough=0.9), bev=0.0)
    s.model("wooden_picnic_table", u=1.0, depth=4.6, scale=0.9)
    for k, (u, dep) in enumerate(((0.62, 1.6), (0.95, 1.9), (0.05, 2.8), (0.3, 3.6), (0.82, 3.4), (0.5, 4.0), (0.48, 1.2), (0.8, 1.25), (0.98, 1.5), (0.66, 1.1))):   # dry grass and stones on the hillside
        s.model("grass_medium_01" if k % 2 == 0 else "boulder_01", u=u, depth=dep, scale=(1.6 if k % 2 == 0 else 0.25))
    # the traveller (flushed, sun hat, suitcase) and his friend, side by side on the blanket, facing us
    tp = s.at(0.58, 2.8); fp = s.at(0.86, 2.8)
    tr = wader("traveller", skin="#C99A7A", trunks="#3A4458", hair="#3A2A20"); fr = wader("friend", skin="#B07A58", trunks="#5A4A3A", hair="#1E1A16")
    K.cyl("traveller sun hat", (0, 0.02, 1.2), 0.17, 0.02, _mat("straw hat", "#E2C88A", rough=0.8), v=24, parent=tr)
    K.cyl("traveller sun hat crown", (0, 0.02, 1.25), 0.1, 0.1, _mat("straw hat", "#E2C88A", rough=0.8), v=20, parent=tr)
    for o, col in ((tr, "#E8D8A8"), (fr, "#4A7A4E")):                # dressed for a picnic, not a swim
        K.capsule(o.name + " shirt", (0, 0, 0.6), (0, 0.01, 0.88), 0.152, _mat(f"shirt {col}", col, rough=0.8), parent=o, seg=16)
        K.sph(o.name + " shirt belly", (0, -0.03, 0.66), 0.137, _mat(f"shirt {col}", col, rough=0.8), scale=(1.0, 0.9, 0.9), parent=o, seg=16, ring=10)
        for sx in (-1, 1): K.capsule(o.name + " sleeve", (sx * 0.17, 0.01, 0.86), (sx * 0.2, 0.0, 0.72), 0.046, _mat(f"shirt {col}", col, rough=0.8), parent=o, seg=10)
        pm = _mat(f"picnic trousers {col}", "#3A4458" if o is tr else "#5A4A3A", rough=0.8)
        for sx in (-1, 1): K.capsule(o.name + " trouser", (sx * 0.07, 0, 0.06), (sx * 0.07, 0, 0.56), 0.062, pm, parent=o, seg=12)
    K.capsule("traveller thermometer", (0.0, -0.09, 1.035), (0.05, -0.2, 1.0), 0.008, _mat("thermo glass", "#F2F2F0", rough=0.2), parent=tr, seg=6)
    K.sph("traveller thermometer tip", (0.05, -0.2, 1.0), 0.012, _mat("thermo red", "#E02A1A", rough=0.3, emit=2.0), parent=tr, seg=8, ring=6)
    for o, p in ((tr, tp), (fr, fp)):
        o.location = tuple(p); o.rotation_euler = (0, 0, facing(s, p))
    sc = tp + Vector((-0.28, 0.3, 0))                               # his suitcase, airline tags on it
    K.box("suitcase", (sc.x, sc.y, 0.2), (0.3, 0.14, 0.4), _mat("suitcase teal", "#2E7E8A", rough=0.5), bev=0.02)
    for j, (dx, dz) in enumerate(((0.08, 0.3), (-0.06, 0.24), (0.02, 0.12))): K.box("suitcase tag", (sc.x + dx, sc.y - 0.075, dz), (0.07, 0.006, 0.05), _mat("tag orange", ("#F2F0EA", "#F0A030", "#3A7AD0")[j], rough=0.6), bev=0.0)
    K.box("suitcase handle", (sc.x, sc.y, 0.43), (0.12, 0.03, 0.03), _mat("handle black", "#1A1A1A", rough=0.5), bev=0.01)
    flush("skin #C99A7A", s, 0.0, 0.02, strength=1.1)            # he is already burning with it
    bpy.context.view_layer.update()
    arm_t = tr.matrix_world @ Vector((0.215, -0.065, 0.72)); arm_f = fr.matrix_world @ Vector((-0.215, -0.065, 0.72))   # the front of each sleeve
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])               # he steps in after it first (before any hand)
    hp = s.hand_point("R", "out", 0.25)
    SZ = 0.22; mq, belly, wings = mosquito("mosquito", SZ, yaw=RAD(135))
    from mathutils import Euler
    Y1, Y2 = RAD(135) + tr.rotation_euler.z, RAD(45) + fr.rotation_euler.z      # its body out toward us and to the side, its needle on the sleeve
    off = -(Euler((0, 0, Y1)).to_matrix() @ Vector((1.45 * SZ, 0, -0.42 * SZ))); offf = -(Euler((0, 0, Y2)).to_matrix() @ Vector((1.45 * SZ, 0, -0.42 * SZ)))
    vir = _mat("virus glow", "#FF6A1A", rough=0.3, emit=8.0); rv = random.Random(3)
    for j in range(7):                                                # the virus it picks up, glowing in its belly
        d = K.sph("mosquito virus", (-0.8 * SZ + rv.uniform(-0.25, 0.25) * SZ, rv.uniform(-0.1, 0.1) * SZ, -0.12 * SZ + rv.uniform(-0.1, 0.1) * SZ), 0.05 * SZ, vir, parent=mq, seg=8, ring=6)
        _key(d, "scale", [(0.0, (0.001,) * 3), (0.34 + 0.012 * j, (0.001,) * 3), (0.37 + 0.012 * j, (1, 1, 1)), (1.0, (1, 1, 1))], s)
    near = hp + Vector((0.3, -0.05, 0.42))                            # it buzzes by his head; he swings and misses; it darts to the traveller
    fly(mq, s, [(0.0, s.at(0.45, 1.6, 1.0)), (0.14, near), (0.22, near + Vector((0.06, 0.0, 0.04))), (0.26, near + Vector((0.22, 0.05, 0.12))),
                (0.32, arm_t + off + Vector((0.04, -0.08, 0.1))), (0.35, arm_t + off), (0.46, arm_t + off),
                (0.52, arm_t.lerp(arm_f, 0.5) + Vector((0, -0.2, 0.3))), (0.58, arm_f + offf + Vector((-0.02, -0.08, 0.1))), (0.61, arm_f + offf), (1.0, arm_f + offf)], seed=9, wob=0.03)
    _key(mq, "rotation_euler", [(0.0, (0, 0, RAD(180))), (0.3, (0, 0, Y1)), (0.48, (0, 0, Y1)), (0.55, (0, 0, Y2)), (1.0, (0, 0, Y2))], s)
    buzz(s, wings, 0.0, 0.35); buzz(s, wings, 0.35, 0.46, amp=8.0); buzz(s, wings, 0.46, 0.61); buzz(s, wings, 0.61, 1.0, amp=8.0)
    feed(belly, s, 0.36, 0.45)
    for j in range(9):                                                # the dotted arc it carries the virus along
        u = (j + 1) / 10; p = arm_t.lerp(arm_f, u) + Vector((0, -0.25, 0.35 * math.sin(math.pi * u) + 0.12))
        d = K.sph("virus trail", tuple(p), 0.02, vir, seg=8, ring=6)
        _key(d, "scale", [(0.0, (0.001,) * 3), (0.47 + 0.015 * j, (0.001,) * 3), (0.49 + 0.015 * j, (1, 1, 1)), (1.0, (1, 1, 1))], s)
    for p, t0 in ((arm_t, 0.37), (arm_f, 0.63)):                       # where it bit, a welt
        w = K.sph("bite welt", tuple(p), 0.03, _mat("welt red", "#D8302A", rough=0.4, emit=1.2), scale=(1, 1, 0.8), seg=10, ring=8)
        _key(w, "scale", [(0.0, (0.001,) * 3), (t0, (0.001,) * 3), (t0 + 0.1, (1.2, 1.2, 1.0)), (1.0, (1.3, 1.3, 1.05))], s)
    flush("skin #B07A58", s, 0.66, 0.84, strength=1.3)
    s.glow(Vector((fp.x, fp.y - 0.3, 0.8)), power=6.0, col=(1.0, 0.25, 0.15), keys=[(0.0, 0.0), (0.66, 0.0), (0.84, 1.0), (1.0, 1.0)], r=0.2, name="fever glow")
    r0 = fr.rotation_euler.z                                          # the friend flinches round at the bite
    _key(fr, "rotation_euler", [(0.0, (0, 0, r0)), (0.62, (0, 0, r0)), (0.68, (0, 0, r0 + RAD(25))), (1.0, (0, 0, r0 + RAD(25)))], s)
    # his fly swatter: raised as it buzzes by him, struck where it was, and it is already gone
    sw = _E("fly swatter")
    K.cyl("fly swatter handle", (0, 0, 0.11), 0.007, 0.24, _mat("swatter handle", "#E8E4DA", rough=0.5), v=8, parent=sw)
    K.box("fly swatter head", (0, 0, 0.28), (0.12, 0.006, 0.12), _mat("swatter red", "#D23A2A", rough=0.5), bev=0.01, parent=sw)
    for j in range(4): K.box("fly swatter mesh", (-0.045 + 0.03 * j, -0.004, 0.28), (0.005, 0.003, 0.11), _mat("swatter dark", "#8E1E16", rough=0.5), bev=0.0, parent=sw)
    sw.rotation_euler = (0, RAD(28), 0)
    s.handle(sw, [(0.0, "out"), (0.14, "out"), (0.2, (0.1, 0.8, 0.32)), (0.25, (0.4, 0.8, 0.38)), (0.29, (0.55, 0.7, 0.05)), (0.33, (0.5, 0.72, 0.02)), (0.42, (0.3, 0.5, -0.35)), (1.0, (0.3, 0.5, -0.35))],
             side="R", back=None, both=False, lead=0.6, under=0.0)
    s.touch = ("mosquito:traveller", "mosquito:friend", "traveller:traveller", "friend:friend", "traveller sun hat:traveller", "shirt:", "sleeve:", "traveller:picnic blanket", "friend:picnic blanket",
               "blanket check:picnic blanket", "suitcase:picnic blanket", "suitcase tag:suitcase", "suitcase handle:suitcase", "trouser:", "thermometer:", "mosquito virus:", "virus trail:", "virus trail:mosquito", "mosquito:virus trail", "bite welt:", "mosquito:bite welt", "bite welt:traveller", "bite welt:friend", "golden hill:", "oak:oak", "fly swatter:fly swatter", "grass_medium_01:", "boulder_01:")
    s.act([(0.02, "look", mq), (0.05, "face", "determined"), (0.3, "face", "surprised"), (0.4, "look", tr), (0.56, "look", fr), (0.66, "face", "alarmed"),
           (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("at a picnic on dry golden hills a traveller back from the tropics, flushed with dengue, suitcase at his feet, sits beside his friend; a big striped mosquito buzzes past Data, he swings a red fly swatter and misses, it bites the traveller's arm and its belly fills red and glowing with virus, flies along a dotted trail to the friend and bites him, and the friend flinches and flushes red too",
              _meshes(mq) + _meshes(sw), 0.14, 0.9, moves=_meshes(sw))
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a garden patio in the morning sun, a potting bench in front of him with clay flower pots on water-filled
    saucers: striped mosquitoes climb out of the water of the far saucers and fly up; he lifts the near saucer, its water
    squirming with larvae, and tips it out over the gravel: the water and the larvae pour out and are gone"""
    s = D.Shot(globals(), "garden_patio_pots_morning")
    s.sky("dawn", sun_az=-150)
    s.ground("trail", area=(-14, 14, -6, 40))
    s.hero(u=0.22, height=0.36, face_v=0.55, cam_h=0.72, yaw=30)
    s.kit("house", u=0.55, depth=6.0, yaw=-12, h=1.0, wall="#EDE3D0", roof="#7A3E30", seed=61, storeys=1, weather=0.15, lit=(0,))
    fence = _mat("garden fence", "#9C7A56", rough=0.85)
    for k in range(14):
        p = s.at(0.0 + 0.08 * k, 4.2); K.box("garden fence board", (p.x, p.y, 0.45), (0.13, 0.025, 0.9), fence, bev=0.004)
    for u, dep in ((0.9, 3.0), (0.05, 3.6)):
        s.model("shrub_02", u=u, depth=dep)
    s.model("garden_hose_wall_mounted_01", u=0.72, depth=4.0)
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])           # he walks up to the bench first (before any hand)
    hp = s.hand_point("R", (0.45, 0.7, -0.1), 0.4)       # ahead of him and out, where the arm hangs easy, once he is there
    top = hp.z
    wood = _mat("bench wood", "#8E6A48", rough=0.85)
    tb = Vector((hp.x + 0.52, hp.y + 0.2, 0))
    K.box("potting bench top", (tb.x, tb.y + 0.05, top - 0.02), (1.05, 0.4, 0.04), wood, bev=0.006)
    for dx in (-0.22, 0.46):                                    # its left legs set in, clear of the pot as it tips over the end
        for dy in (-0.12, 0.22): K.box("potting bench leg", (tb.x + dx, tb.y + dy, (top - 0.04) / 2), (0.035, 0.035, top - 0.04), wood, bev=0.004)
    clay = _mat("clay pot", "#B8643A", rough=0.75); dish = _mat("saucer clay", "#A85A34", rough=0.7)
    water = _alpha(_mat("saucer water", "#4E9AA0", rough=0.05, emit=0.2), 0.8)
    rnd = random.Random(21); adults = []
    egg = _mat("mosquito egg", "#F4F2EA", rough=0.4, emit=0.3)
    for k, dx in enumerate((0.45, 0.8)):                         # the far pots: a mother on each saucer rim, her eggs on the water
        c = Vector((hp.x + dx, hp.y + 0.2, top))
        K.cyl("far saucer", (c.x, c.y, c.z + 0.008), 0.11, 0.016, dish, v=24)
        K.cyl("far saucer water", (c.x, c.y, c.z + 0.016), 0.098, 0.004, water, v=24)
        K.cyl("far pot", (c.x, c.y, c.z + 0.1), 0.075, 0.17, clay, v=20)
        K.sph("far pot plant", (c.x, c.y, c.z + 0.24), 0.11, _mat("pot leaves", "#4E7A34", rough=0.85), scale=(1.0, 1.0, 0.8), seg=14, ring=8)
        for j in range(8):
            a = -1.9 + 0.12 * j; e = K.sph("far egg", (c.x + 0.088 * math.cos(a), c.y + 0.088 * math.sin(a), c.z + 0.02), 0.012, egg, scale=(1.6, 1, 1), seg=8, ring=6)
            _key(e, "scale", [(0.0, (0.001,) * 3), (0.08 + 0.03 * j, (0.001,) * 3), (0.1 + 0.03 * j, (1.6, 1, 1)), (1.0, (1.6, 1, 1))], s)
        p0 = Vector((c.x + 0.1 * math.cos(-1.4), c.y + 0.1 * math.sin(-1.4), c.z + 0.05))
        m, belly, wings = mosquito(f"mother mosquito {k}", 0.13, loc=tuple(p0), yaw=RAD(150 + 40 * k))
        if k == 0:                                               # with the water gone she has nowhere to lay: she flies off
            fly(m, s, [(0.0, p0), (0.62, p0), (0.7, p0 + Vector((0.15, -0.1, 0.35))), (1.0, p0 + Vector((0.6, -0.2, 0.9)))], seed=31, wob=0.03)
            buzz(s, wings, 0.0, 0.62, amp=6.0); buzz(s, wings, 0.62, 1.0)
        else:
            s.move(m, [(0.0, tuple(p0), None), (1.0, tuple(p0), None)], by="self")
            buzz(s, wings, 0.0, 1.0, amp=6.0)
        adults.append(m)
    # the near pot at his hand: no plant, just rainwater, squirming with larvae, a raft of eggs on it
    sau = _E("near pot")
    K.capsule("near pot body", (0.06, 0.11, 0.085), (0.06, 0.11, 0.1), 0.09, clay, parent=sau, seg=24, ra=0.07, rb=0.095)
    K.cyl("near pot water", (0.06, 0.11, 0.198), 0.092, 0.006, water, v=24, parent=sau)
    K.cyl("near pot rim", (0.06, 0.11, 0.2), 0.112, 0.04, _mat("clay rim", "#C4703F", rough=0.75), v=24, parent=sau)
    larvae = []; lm = _mat("larva dark", "#2A2620", rough=0.5)
    for j in range(7):                                                # built with the pot at the origin: K takes absolute positions
        a = 2 * math.pi * j / 7; p = Vector((0.06 + 0.05 * math.cos(a), 0.11 + 0.05 * math.sin(a), 0.208)); d = Vector((math.cos(a + 1.6), math.sin(a + 1.6), 0))
        larvae.append(K.capsule(f"larva {j} body", tuple(p - d * 0.02), tuple(p + d * 0.02), 0.009, lm, parent=sau, seg=6))
    for j in range(6):
        larvae.append(K.sph(f"larva egg {j}", (0.06 + 0.016 * (j - 2.5), 0.172, 0.205), 0.009, egg, scale=(1.6, 1, 1), parent=sau, seg=8, ring=6))
    b0 = Vector((hp.x, hp.y, top))   # he holds it by the rim that hangs over the bench edge
    sau.location = tuple(b0)
    up1 = s.hand_point("R", (0.55, 0.9, -0.05), 0.46); up2 = s.hand_point("R", (0.5, 0.8, 0.55), 0.56)     # straight up off the bench, then out over the gravel
    s.handle(sau, [(0.38, b0), (0.46, up1), (0.56, up2), (1.0, up2)], side="R", back=None, both=False, lead=0.6, under=0.0)
    _key(sau, "rotation_euler", [(0.0, (0, 0, 0)), (0.44, (0, 0, 0)), (0.54, (0, RAD(22), 0)), (0.6, (0, RAD(22), 0)), (0.76, (0, RAD(78), 0)), (1.0, (0, RAD(78), 0))], s)
    s.appear(bpy.data.objects["near pot water"], 0.74, show=False)
    for lv in larvae:
        s.appear(lv, 0.73, show=False)
    from mathutils import Euler
    tip = up2 + Euler((0, RAD(78), 0), 'XYZ').to_matrix() @ Vector((0.06, 0.11, 0.2)) + Vector((0.02, 0.06, -0.02))   # the stream falls from its mouth
    splash_ = s.debris(Vector((tip.x + 0.05, tb.y - 0.3, 0.05)), 40, 0.7, _mat("splash water", "#3E8AA8", rough=0.05), speed=1.0, size=(0.01, 0.022), seed=5, up=0.3, spread=0.6, ground_z=0.0, life=0.9)
    sy = min(tip.y - 0.06, tb.y - 0.24)                          # it falls just in front of the bench edge, to the gravel
    st = K.cyl("pour stream", (tip.x, sy, tip.z / 2), 0.03, tip.z, _alpha(_mat("stream water", "#4E9AB8", rough=0.05, emit=0.3), 0.75), v=16)
    s.appear(st, 0.0, show=False); s.appear(st, 0.68, show=True); s.appear(st, 0.8, show=False)
    pd = K.cyl("splash puddle", (tip.x, sy - 0.05, 0.004), 0.3, 0.004, _alpha(_mat("puddle water", "#4E8A9A", rough=0.05), 0.7), v=28)
    _key(pd, "scale", [(0.0, (0.001,) * 3), (0.72, (0.001,) * 3), (0.82, (1, 1, 1)), (1.0, (1.1, 1.1, 1))], s)
    s.touch = ("mother mosquito:far pot", "mother mosquito:potting bench", "mother mosquito:far saucer", "mother mosquito:", "far egg:", "far egg:mother mosquito", "mother mosquito:far egg", "far saucer:", "far pot:", "near pot:near pot", "larva:near pot", "larva:larva", "larva egg:near pot", "larva:larva egg", "potting bench:potting bench", "far pot plant:far pot",
               "garden fence board:", "shrub_02:", "splash water:", "splash puddle:", "pour stream:")
    s.act([(0.02, "look", adults[0]), (0.05, "face", "worried"), (0.3, "look", sau), (0.36, "face", "determined"), (0.78, "face", "happy"),
           (0.86, "look", "lens"), (0.88, "face", "wry")])
    s.happens("on a garden patio in the morning sun big striped mosquitoes sit on the rims of flower pot saucers on a potting bench, laying rows of white eggs on the water; Data lifts the near clay pot full of rainwater squirming with dark larvae and dumps it over: a big splash of water, eggs and larvae pours onto the gravel and the pot is empty",
              _meshes(sau) + [x for m in adults for x in _meshes(m)], 0.08, 0.9, moves=_meshes(sau))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
