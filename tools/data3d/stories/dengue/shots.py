"""how a tropical fever moved into Los Angeles (dengue: in October 2025 Los Angeles County confirmed a resident who had
not travelled caught it locally; 14 local cases in the county in 2024; the striped Aedes mosquito arrived about a
decade ago with international trade, passes the virus from an infected person to the next it bites, and lays its eggs
in the water of flower pots): a daily-pipeline GROUNDED explainer staged with store/director.py. The mosquito is
drawn big, black with white bands on its legs and body, so it reads at phone size. Five built places, one locked lens
each, five different events: on a backyard patio at dusk he swats at it and misses and it bites the resident's ankle;
on a bungalow street at night his flashlight sweeps the houses and their porch lights turn red; at a container port he
presses the button that swings a container open and they pour out of old tyres full of water; at a hot hillside picnic
he follows one with a magnifier from a sick traveller to his friend; on a garden patio he tips out a pot saucer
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
    K.capsule(name + " beak", (0.62 * sz, 0, -0.02 * sz), (1.45 * sz, 0, -0.42 * sz), 0.035 * sz, blk, parent=root, seg=6)
    K.capsule(name + " abdomen", (-0.25 * sz, 0, -0.02 * sz), (-1.35 * sz, 0, -0.2 * sz), 0.24 * sz, blk, parent=root, seg=14)
    for j in range(4):
        x = -0.42 * sz - 0.25 * sz * j
        K.sph(name + " band", (x, 0, -0.05 * sz - 0.04 * sz * j), 0.235 * sz, wht, scale=(0.16, 1.03, 1.03), parent=root, seg=14, ring=8)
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
    ankle = man.matrix_world @ Vector((0.065, -0.27, -0.16))
    # the mosquito: in from the right, past his swatter, round, and onto the ankle
    mq, belly, wings = mosquito("mosquito", 0.1, yaw=RAD(180))
    hp = s.hand_point("R", "out", 0.3)
    fly(mq, s, [(0.0, s.at(1.08, 1.4, 0.85)), (0.12, hp + Vector((0.18, -0.05, 0.25))), (0.26, hp + Vector((0.05, -0.08, 0.3))),
                (0.34, hp + Vector((0.12, -0.12, 0.42))), (0.42, hp.lerp(ankle, 0.5) + Vector((0, -0.1, 0.35))), (0.52, ankle + Vector((0.02, -0.06, 0.12))),
                (0.56, ankle + Vector((0.0, -0.065, 0.075))), (1.0, ankle + Vector((0.0, -0.065, 0.075)))], seed=3, wob=0.03)
    _key(mq, "rotation_euler", [(0.0, (0, 0, RAD(180))), (0.46, (0, 0, RAD(180))), (0.54, (0, RAD(-35), RAD(180))), (1.0, (0, RAD(-35), RAD(180)))], s)
    buzz(s, wings, 0.0, 0.56); buzz(s, wings, 0.56, 1.0, amp=8.0)
    feed(belly, s, 0.58, 0.78)
    flush("skin #B98A68", s, 0.66, 0.88, strength=1.3)
    s.glow(Vector((rp.x, rp.y - 0.3, 0.7)), power=6.0, col=(1.0, 0.25, 0.15), keys=[(0.0, 0.0), (0.66, 0.0), (0.88, 1.0), (1.0, 1.0)], r=0.2, name="fever glow")
    # the fly swatter: he raises it at his side and strikes where it was, and it is gone
    sw = _E("fly swatter")
    K.cyl("fly swatter handle", (0, 0, 0.11), 0.007, 0.24, _mat("swatter handle", "#E8E4DA", rough=0.5), v=8, parent=sw)
    K.box("fly swatter head", (0, 0, 0.28), (0.12, 0.006, 0.12), _mat("swatter red", "#D23A2A", rough=0.5), bev=0.01, parent=sw)
    for j in range(4): K.box("fly swatter mesh", (-0.045 + 0.03 * j, -0.004, 0.28), (0.005, 0.003, 0.11), _mat("swatter dark", "#8E1E16", rough=0.5), bev=0.0, parent=sw)
    sw.rotation_euler = (0, RAD(28), 0)
    s.act([(0.46, "turn", 52, 0.7)])                       # locomotion before the hand, so his hand keys follow the turned body
    s.handle(sw, [(0.0, "out"), (0.18, (0.1, 0.8, 0.32)), (0.27, (0.4, 0.8, 0.36)), (0.32, (0.55, 0.7, 0.05)), (0.42, "out"), (1.0, "out")],
             side="R", back=None, both=False, lead=0.6, under=0.0)
    s.touch = ("mosquito:resident", "resident:resident", "resident:deck chair", "deck chair:deck chair", "deck chair:resident", "patio:patio", "lemon:lemon",
               "la sign:", "la date:", "fly swatter:fly swatter", "patio joint:patio slab")
    s.act([(0.02, "look", mq), (0.05, "face", "determined"), (0.36, "face", "surprised"), (0.5, "look", man),
           (0.62, "face", "alarmed"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("on a Los Angeles backyard patio at dusk a big black-and-white striped mosquito flies in; he swings a red fly swatter at it and misses; it flies to the resident in the deck chair, bites his ankle, its belly fills red with blood and the man flushes red with fever",
              _meshes(mq) + _meshes(sw), 0.1, 0.9, moves=_meshes(sw))
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a hilltop lookout over a Los Angeles neighbourhood at night: he sweeps a flashlight over the bungalows below, and
    as its beam reaches them fourteen of their lit windows turn red, far to near, by a LOS ANGELES 2024 sign"""
    s = D.Shot(globals(), "bungalow_street_night")
    s.sky("blue_hour", sun_az=60)
    s.ground("meadow", area=(-14, 14, -6, 40))
    s.hero(u=0.18, height=0.3, face_v=0.5, cam_h=1.3, yaw=20)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fw = Vector((s.fw.x, s.fw.y, 0)).normalized()
    roofs = [_mat(f"tile roof {c}", c, rough=0.8) for c in ("#8A4632", "#6E5446", "#9A5A3C", "#5A4E48")]
    wallm = [_mat(f"bungalow wall {c}", c, rough=0.85) for c in ("#D9C3A0", "#B8C7C9", "#E2D6C0", "#C9A890", "#AFC0A2")]
    warm = _mat("window warm", "#FFC86A", rough=0.3, emit=5.0); red = _mat("window red", "#FF2A1A", rough=0.3, emit=9.0)
    rnd = random.Random(12); homes = []
    for j in range(5):                                          # a neighbourhood of bungalows spread down the slope below
        for i in range(9):
            u = 0.3 + 0.085 * i + rnd.uniform(-0.02, 0.02); dep = 4.2 + 1.7 * j + rnd.uniform(-0.2, 0.2)
            c = s.at(u, dep); k = len(homes)
            hb = K.box("bungalow", (c.x, c.y, 0.17), (0.42, 0.34, 0.34), wallm[k % 5], bev=0.01)
            rf = K.box("bungalow roof", (c.x, c.y, 0.38), (0.48, 0.4, 0.1), roofs[k % 4], bev=0.03)
            wp = c - fw * 0.172; wp.z = 0.18
            K.box("bungalow window", (wp.x, wp.y, wp.z), (0.12, 0.012, 0.1), warm, bev=0.0)
            homes.append((wp, dep))
    pick = sorted(range(len(homes)), key=lambda k: (homes[k][1], rnd.random()))
    sick = sorted(random.Random(7).sample(pick[4:], 14), key=lambda k: -homes[k][1])
    lamps = []
    for n, k in enumerate(sick):                                # fourteen of them go red, far to near, as his beam reaches them
        wp, dep = homes[k]; t0 = 0.14 + 0.6 * n / 13
        r = K.box("bungalow window red", (wp.x, wp.y - 0.0, wp.z), (0.13, 0.016, 0.11), red, bev=0.0)
        r.location = tuple(wp - fw * 0.003)
        _key(r, "scale", [(0.0, (0.001,) * 3), (t0, (0.001,) * 3), (t0 + 0.03, (1.3, 1.3, 1.3)), (t0 + 0.05, (1, 1, 1)), (1.0, (1, 1, 1))], s)
        s.glow(wp - fw * 0.25 + Vector((0, 0, 0.1)), power=4.0, col=(1.0, 0.12, 0.06), keys=[(0.0, 0.0), (t0, 0.0), (t0 + 0.04, 1.0), (1.0, 1.0)], r=0.1, name="window red glow")
        lamps.append(r)
    wall = _mat("lookout stone", "#8E8676", rough=0.9)
    for i in range(6):                                          # the low stone wall of the lookout he stands at
        c = s.at(0.25 + 0.16 * i, 2.2); K.box("lookout wall", (c.x, c.y, 0.12), (0.5, 0.2, 0.24), wall, bev=0.02)
    sg = s.at(0.82, 2.0)
    _sign("street sign", "LOS ANGELES", sg, 0.055, 0, post_h=0.82)
    _label("street year", "2024", (sg.x, sg.y - 0.024, 0.62), 0.06, 0)
    # the flashlight in his hand, its beam sweeping the street as he turns
    fl = _E("flashlight")
    K.cyl("flashlight body", (0, 0.06, 0), 0.02, 0.14, _mat("flashlight black", "#1E2024", rough=0.4, metal=0.4), rot=(RAD(90), 0, 0), v=12, parent=fl)
    K.cyl("flashlight lens", (0, 0.13, 0), 0.026, 0.01, _mat("flashlight glass", "#FFF6D8", rough=0.1, emit=8.0), rot=(RAD(90), 0, 0), v=14, parent=fl)
    beam = _alpha(_mat("flashlight beam", "#FFF2C4", rough=0.2, emit=0.8), 0.05)
    cone = K.cone("flashlight beam", (0, 1.3, 0), 0.35, 0.02, 2.3, beam, rot=(RAD(-90), 0, 0), v=20, parent=fl) if hasattr(K, "cone") else K.cyl("flashlight beam", (0, 2.4, 0), 0.22, 4.6, beam, rot=(RAD(90), 0, 0), v=20, parent=fl)
    cone.visible_shadow = False
    yaw0 = math.radians(-12)
    _key(fl, "rotation_euler", [(0.0, (RAD(-12), 0, yaw0)), (0.1, (RAD(-12), 0, yaw0)), (0.75, (RAD(-12), 0, yaw0 - RAD(20))), (1.0, (RAD(-12), 0, yaw0 - RAD(20)))], s)
    s.act([(0.1, "turn", 58, 3.6)])                          # he turns down the street with it, slowly (before the hand)
    keys = [(round(0.03 * i, 3), "out") for i in range(34)]
    s.handle(fl, keys, side="R", back=None, both=False, lead=0.6, under=0.0)
    s.touch = ("flashlight:flashlight", "flashlight beam:", "bungalow:", "bungalow window red:", "street sign:", "street year:", "lookout wall:")
    s.act([(0.02, "look", lamps[0]), (0.05, "face", "determined"), (0.4, "look", lamps[6]), (0.5, "face", "worried"), (0.72, "look", lamps[-1]), (0.86, "look", "lens"), (0.88, "face", "alarmed")])
    s.happens("at a hilltop lookout over a Los Angeles neighbourhood at night he sweeps a flashlight over the bungalows below; as its beam reaches them fourteen of their lit windows turn red, one after another, by a LOS ANGELES 2024 sign",
              lamps + _meshes(fl), 0.12, 0.85, moves=_meshes(fl))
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
    swarm_ = []
    for k in range(18):                                             # they pour out of the tyres, up and out of the doors
        p0 = Vector(tyres[k % len(tyres)]) + Vector((0, 0, 0.2)); mq, belly, wings = mosquito(f"swarm mosquito {k}", rnd.uniform(0.075, 0.095), loc=tuple(p0), yaw=rnd.uniform(-0.6, 0.6) + (math.pi if k % 2 else 0))
        t0 = 0.3 + 0.025 * k
        out = M @ Vector((rnd.uniform(-0.4, 0.4), -1.8 - rnd.uniform(0, 0.8), 0.5 + rnd.uniform(0, 0.4)))
        far = out + Vector((rnd.uniform(-1.4, 0.4), rnd.uniform(-1.2, -0.2), rnd.uniform(0.1, 0.9)))
        s.appear(mq, t0)
        fly(mq, s, [(0.0, p0), (t0, p0), (t0 + 0.12, out), (min(1.0, t0 + 0.45), far), (1.0, far + Vector((0.1, 0, 0.1)))], seed=60 + k, wob=0.06)
        buzz(s, wings, t0, 1.0)
        swarm_.append(mq)
    s.touch = ("cargo container:cargo container", "container shutter:cargo container", "cargo container:container shutter", "container shutter slat:container shutter", "old_tyre:cargo container",
               "old_tyre:old_tyre", "swarm mosquito:swarm mosquito", "old_tyre:swarm mosquito", "swarm mosquito:old_tyre", "swarm mosquito:cargo container", "swarm mosquito:", "stack container:", "crane:", "button:button", "green button:button pad", "button pad:button post", "container door bar:container door")
    s.act([(0.02, "look", btn), (0.05, "face", "determined"), (0.36, "look", box), (0.4, "face", "surprised"), (0.5, "turn", 60, 0.8), (0.62, "face", "alarmed"),
           (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("at a container port at noon he presses a big green button on a post and the shutter of a red IMPORT shipping container rolls up; inside are old tyres holding rainwater, and a swarm of big black-and-white striped mosquitoes pours out of them into the air",
              _meshes(btn) + [x for pv, sx in doors for x in _meshes(pv)] + [x for m in swarm_ for x in _meshes(m)], 0.13, 0.9, moves=[x for pv, sx in doors for x in _meshes(pv)])
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """a picnic on dry golden hills on a hot afternoon: a traveller just back from the tropics, suitcase at his feet,
    flushed with dengue, and his friend beside him; the striped mosquito bites the traveller's arm and its belly fills
    red, flies to the friend and bites him, and the friend flushes red too, while Data follows it with a magnifier"""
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
    bl = s.at(0.6, 2.6)
    blanket = K.box("picnic blanket", (bl.x, bl.y, 0.006), (1.6, 1.1, 0.01), _mat("blanket red", "#B8322A", rough=0.9), bev=0.0)
    for j in range(5): K.box("blanket check", (bl.x - 0.64 + 0.32 * j, bl.y, 0.012), (0.08, 1.1, 0.004), _mat("blanket white", "#EEE8DA", rough=0.9), bev=0.0)
    s.model("wooden_picnic_table", u=0.88, depth=4.2, scale=0.9)
    # the traveller (flushed, sun hat, suitcase) and his friend, side by side on the blanket, facing us
    tp = s.at(0.5, 2.7); fp = s.at(0.74, 2.7)
    tr = wader("traveller", skin="#C99A7A", trunks="#3E6E8E", hair="#3A2A20"); fr = wader("friend", skin="#B07A58", trunks="#8E6A2E", hair="#1E1A16")
    K.cyl("traveller sun hat", (0, 0.02, 1.2), 0.17, 0.02, _mat("straw hat", "#E2C88A", rough=0.8), v=24, parent=tr)
    K.cyl("traveller sun hat crown", (0, 0.02, 1.25), 0.1, 0.1, _mat("straw hat", "#E2C88A", rough=0.8), v=20, parent=tr)
    for o, col in ((tr, "#E8D8A8"), (fr, "#4A7A4E")):                # dressed for a picnic, not a swim
        K.capsule(o.name + " shirt", (0, 0, 0.6), (0, 0.01, 0.88), 0.152, _mat(f"shirt {col}", col, rough=0.8), parent=o, seg=16)
        K.sph(o.name + " shirt belly", (0, -0.03, 0.66), 0.137, _mat(f"shirt {col}", col, rough=0.8), scale=(1.0, 0.9, 0.9), parent=o, seg=16, ring=10)
        for sx in (-1, 1): K.capsule(o.name + " sleeve", (sx * 0.17, 0.01, 0.86), (sx * 0.2, 0.0, 0.72), 0.046, _mat(f"shirt {col}", col, rough=0.8), parent=o, seg=10)
    for o, p in ((tr, tp), (fr, fp)):
        o.location = tuple(p); o.rotation_euler = (0, 0, facing(s, p))
    sc = fp + Vector((0.3, 0.05, 0))
    K.box("suitcase", (sc.x, sc.y, 0.2), (0.3, 0.14, 0.4), _mat("suitcase teal", "#2E7E8A", rough=0.5), bev=0.02)
    K.box("suitcase tag", (sc.x + 0.08, sc.y - 0.075, 0.3), (0.07, 0.006, 0.05), _mat("tag white", "#F2F0EA", rough=0.6), bev=0.0)
    flush("skin #C99A7A", s, 0.0, 0.02, strength=1.1)            # he is already burning with it
    flush("skin #B07A58", s, 0.64, 0.86, strength=1.3)
    bpy.context.view_layer.update()
    arm_t = tr.matrix_world @ Vector((0.205, -0.09, 0.56)); arm_f = fr.matrix_world @ Vector((-0.205, -0.09, 0.56))
    mq, belly, wings = mosquito("mosquito", 0.1, yaw=RAD(180))
    fly(mq, s, [(0.0, s.at(0.95, 2.0, 1.1)), (0.1, arm_t + Vector((-0.05, -0.15, 0.2))), (0.16, arm_t + Vector((0.0, -0.05, 0.04))), (0.32, arm_t + Vector((0.0, -0.05, 0.04))),
                (0.4, arm_t.lerp(arm_f, 0.5) + Vector((0, -0.2, 0.35))), (0.48, arm_f + Vector((0.02, -0.12, 0.12))), (0.52, arm_f + Vector((0.0, -0.05, 0.04))), (1.0, arm_f + Vector((0.0, -0.05, 0.04)))], seed=9, wob=0.03)
    buzz(s, wings, 0.0, 0.16); buzz(s, wings, 0.16, 0.32, amp=8.0); buzz(s, wings, 0.32, 0.52); buzz(s, wings, 0.52, 1.0, amp=8.0)
    feed(belly, s, 0.17, 0.3)
    s.glow(Vector((fp.x, fp.y - 0.3, 0.8)), power=6.0, col=(1.0, 0.25, 0.15), keys=[(0.0, 0.0), (0.64, 0.0), (0.86, 1.0), (1.0, 1.0)], r=0.2, name="fever glow")
    # the magnifier in his hand: he lifts it to follow the mosquito
    mg = _E("magnifier")
    K.cyl("magnifier handle", (0, 0, -0.07), 0.012, 0.14, _mat("magnifier handle", "#2A1E16", rough=0.5), v=10, parent=mg)
    K.cyl("magnifier rim", (0, 0, 0.06), 0.065, 0.012, _mat("magnifier brass", "#B08A3A", rough=0.3, metal=0.9), rot=(RAD(90), 0, 0), v=24, parent=mg)
    K.cyl("magnifier glass", (0, 0, 0.06), 0.058, 0.006, _alpha(_mat("magnifier glass", "#E8F4FA", rough=0.05), 0.3), rot=(RAD(90), 0, 0), v=24, parent=mg)
    s.act([(0.34, "turn", 52, 0.9)])                          # before the hand
    s.handle(mg, [(0.0, "out")] + [(round(0.04 * i, 3), (0.3 + 0.1 * min(1, i / 12), 0.82, 0.18)) for i in range(4, 26)],
             side="R", back=None, both=False, lead=0.6, under=0.0)
    s.touch = ("mosquito:traveller", "mosquito:friend", "traveller:traveller", "friend:friend", "traveller sun hat:traveller", "shirt:", "sleeve:", "traveller:picnic blanket", "friend:picnic blanket",
               "blanket check:picnic blanket", "suitcase:picnic blanket", "suitcase tag:suitcase", "golden hill:", "oak:oak", "magnifier:magnifier")
    s.act([(0.02, "look", mq), (0.05, "face", "determined"), (0.4, "face", "surprised"), (0.55, "look", fr), (0.66, "face", "alarmed"),
           (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("at a picnic on dry golden hills a traveller back from the tropics, flushed with dengue, suitcase at his feet, sits beside his friend; a big striped mosquito bites the traveller's arm and its belly fills red, flies to the friend and bites him, and the friend flushes red too, while Data follows it with a magnifier",
              _meshes(mq) + _meshes(mg), 0.1, 0.9, moves=_meshes(mg))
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
    hp = s.hand_point("R", (0.45, 0.7, -0.1), 0.0)       # ahead of him and out, where the arm hangs easy
    top = hp.z
    wood = _mat("bench wood", "#8E6A48", rough=0.85)
    tb = Vector((hp.x + 0.6, hp.y + 0.18, 0))
    K.box("potting bench top", (tb.x, tb.y + 0.05, top - 0.02), (1.05, 0.4, 0.04), wood, bev=0.006)
    for dx in (-0.46, 0.46):
        for dy in (-0.12, 0.22): K.box("potting bench leg", (tb.x + dx, tb.y + dy, (top - 0.04) / 2), (0.035, 0.035, top - 0.04), wood, bev=0.004)
    clay = _mat("clay pot", "#B8643A", rough=0.75); dish = _mat("saucer clay", "#A85A34", rough=0.7)
    water = _alpha(_mat("saucer water", "#4E9AA0", rough=0.05, emit=0.2), 0.8)
    rnd = random.Random(21); adults = []
    for k, dx in enumerate((0.45, 0.8)):                         # the far pots: the adults climb out of their saucers
        c = Vector((hp.x + dx, hp.y + 0.2, top))
        K.cyl("far saucer", (c.x, c.y, c.z + 0.008), 0.11, 0.016, dish, v=24)
        K.cyl("far saucer water", (c.x, c.y, c.z + 0.016), 0.098, 0.004, water, v=24)
        K.cyl("far pot", (c.x, c.y, c.z + 0.1), 0.075, 0.17, clay, v=20)
        K.sph("far pot plant", (c.x, c.y, c.z + 0.24), 0.11, _mat("pot leaves", "#4E7A34", rough=0.85), scale=(1.0, 1.0, 0.8), seg=14, ring=8)
        for j in range(3):
            a = rnd.uniform(0, 6.28); p0 = Vector((c.x + 0.085 * math.cos(a), c.y + 0.085 * math.sin(a), c.z + 0.03))
            m, belly, wings = mosquito(f"hatched mosquito {k}{j}", 0.08, loc=tuple(p0), yaw=rnd.uniform(0, 6.28))
            t0 = 0.08 + 0.09 * (2 * j + k) / 2
            up = p0 + Vector((rnd.uniform(-0.4, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0.5, 0.9)))
            fly(m, s, [(0.0, p0), (t0, p0), (t0 + 0.2, up), (1.0, up + Vector((rnd.uniform(-0.6, 0.6), 0.4, 0.3)))], seed=300 + 3 * k + j, wob=0.05)
            buzz(s, wings, 0.0, 1.0, amp=30.0); adults.append(m)
    # the near saucer at his hand, its water squirming with larvae
    sau = _E("near saucer")
    K.cyl("near saucer dish", (0.11, 0, 0.008), 0.12, 0.018, dish, v=24, parent=sau)
    K.cyl("near saucer water", (0.11, 0, 0.017), 0.107, 0.004, water, v=24, parent=sau)
    larvae = []; lm = _mat("larva dark", "#2A2620", rough=0.5)
    for j in range(7):
        a = 2 * math.pi * j / 7; p = (0.11 + 0.065 * math.cos(a), 0.065 * math.sin(a), 0.021)
        lv = _E(f"larva {j}", parent=sau, loc=p)
        K.capsule(f"larva {j} body", (-0.018, 0, 0), (0.018, 0, 0.004), 0.006, lm, parent=lv, seg=6)
        K.sph(f"larva {j} head", (0.022, 0, 0.004), 0.008, lm, parent=lv, seg=8, ring=6)
        lv.rotation_euler = (0, 0, a); larvae.append(lv)
    b0 = Vector((hp.x, hp.y, top))   # he holds it by the rim that hangs over the bench edge
    sau.location = tuple(b0)
    for j, lv in enumerate(larvae):                                  # they squirm in it
        r0 = lv.rotation_euler.z
        _key(lv, "rotation_euler", [(t, (0, 0, r0 + RAD(25) * (1 if (int(t * 40) + j) % 2 else -1))) for t in [0.025 * i for i in range(41)]], s)
    s.act([(0.74, "turn", 60, 0.8)])                          # before the hand
    s.handle(sau, [(0.0, b0), (0.36, b0), (0.5, (0.35, 0.9, 0.0)), (0.62, (0.38, 0.95, -0.02)), (1.0, (0.38, 0.95, -0.02))], side="R", back=None, both=False, lead=0.6, under=0.0)
    _key(sau, "rotation_euler", [(0.0, (0, 0, 0)), (0.6, (0, 0, 0)), (0.7, (0, RAD(80), 0)), (1.0, (0, RAD(80), 0))], s)
    _key(sau.children[1] if len(sau.children) > 1 else sau, "scale", [(0.0, (1, 1, 1)), (0.72, (1, 1, 1)), (0.8, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
    for lv in larvae:
        _key(lv, "scale", [(0.0, (1.6, 1.6, 1.6)), (0.68, (1.6, 1.6, 1.6)), (0.74, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
        s.appear(lv, 0.75, show=False)
    tip = s.hand_point("R", (0.45, 0.95, 0.15), 0.72)
    splash_ = s.debris(tip + Vector((0, -0.05, -0.04)), 24, 0.72, _mat("splash water", "#8AA6A0", rough=0.1), speed=0.8, size=(0.008, 0.02), seed=5, up=0.2, spread=0.5, ground_z=0.0, life=0.8)
    s.touch = ("hatched mosquito:far pot", "hatched mosquito:potting bench", "hatched mosquito:far saucer", "hatched mosquito:hatched mosquito", "hatched mosquito:", "far saucer:", "far pot:", "near saucer:near saucer", "larva:near saucer", "larva:larva", "potting bench:potting bench", "far pot plant:far pot",
               "garden fence board:", "shrub_02:", "splash water:")
    s.act([(0.02, "look", adults[0]), (0.05, "face", "worried"), (0.3, "look", sau), (0.36, "face", "determined"), (0.78, "face", "happy"),
           (0.86, "look", "lens"), (0.88, "face", "wry")])
    s.happens("on a garden patio in the morning sun big striped mosquitoes climb out of the water in flower pot saucers on a potting bench and fly up; Data lifts the near saucer, its water squirming with dark larvae, and tips it out: the water and the larvae pour out onto the gravel and are gone",
              _meshes(sau) + [x for m in adults for x in _meshes(m)], 0.08, 0.9, moves=_meshes(sau))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
