"""the Louvre crown jewel heist (19 October 2025): a daily-pipeline short staged with store/director.py. Five beats,
five BUILT places, one locked lens each. Data re-enacts it with his own hands: he works the furniture lift, cuts the
window, smashes the case and lifts the tiara, drops the crown, and opens the jewel box that is still empty."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent is not None: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _put(root, loc=(0, 0, 0), yaw=0.0, scale=1.0, parent=None):
    """K.* builds children at ABSOLUTE positions (scene_kit._link), so a thing is built at the origin and only then
    stood where it goes. parent: plain parenting, loc is then local to it."""
    if parent is not None: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw)); root.scale = (scale,) * 3
    bpy.context.view_layer.update(); return root


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _glass(name="clear glass", tint=(0.8, 0.9, 0.95), clear=0.82):
    """a pane you see through: mostly transparent, a little glossy (no refraction, so a case never renders black)"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); mx = nt.nodes.new("ShaderNodeMixShader"); mx.inputs[0].default_value = clear
    gl = nt.nodes.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.04; gl.inputs["Color"].default_value = (*tint, 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (0.97, 0.99, 1.0, 1)
    nt.links.new(gl.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


GOLD = lambda: _mat("gilt gold", "#D9A632", rough=0.28, metal=1.0)
STONE = lambda: FX.ph_mat("white_rough_plaster", scale=2.2, tint="#DCCBA4", name="palace stone", paint=True)
STONE_D = lambda: _mat("palace stone shadow", "#A8997A", rough=0.9)
PANE = lambda: _mat("palace window glass", "#1B2A3A", rough=0.08, spec=0.9) if False else K.mat("palace window glass", "#1B2A3A", rough=0.08)


def _window(root, x, z0, w, h, arch=True, frame="#EFE7D2", name="window"):
    """a tall palace window on the wall's face (local -Y): dark glass, pale frame, glazing bars, a round head"""
    fm = _mat(f"window frame {frame}", frame, rough=0.5); gl = PANE()
    K.box(name + " glass", (x, -0.02, z0 + h / 2), (w, 0.05, h), gl, bev=0.0, parent=root)
    if arch: K.cyl(name + " arch glass", (x, -0.02, z0 + h), w / 2, 0.05, gl, rot=(RAD(90), 0, 0), parent=root)
    for sx in (-1, 1): K.box(name + " jamb", (x + sx * w / 2, -0.05, z0 + h / 2), (0.07, 0.09, h), fm, bev=0.01, parent=root)
    K.box(name + " mullion", (x, -0.055, z0 + h / 2), (0.05, 0.07, h), fm, bev=0.008, parent=root)
    n = max(2, int(h / 0.55))
    for k in range(n + 1): K.box(name + " bar", (x, -0.055, z0 + h * k / n), (w, 0.07, 0.04 if 0 < k < n else 0.07), fm, bev=0.008, parent=root)
    K.box(name + " sill", (x, -0.1, z0 - 0.05), (w + 0.3, 0.22, 0.09), STONE(), bev=0.015, parent=root)
    if arch:
        for a in range(0, 181, 15):
            K.box(name + " arch stone", (x + (w / 2 + 0.06) * math.cos(RAD(a)), -0.06, z0 + h + (w / 2 + 0.06) * math.sin(RAD(a))), (0.16, 0.12, 0.1), STONE(), bev=0.01, parent=root).rotation_euler = (0, -RAD(a - 90), 0)


def facade(name, loc, yaw=0.0, scale=1.0, W=30.0, H=8.4, bays=2.5, balcony_x=None, sign_x=None, floor_z=3.0):
    """a pale stone palace front in local XZ, facing local -Y: a grooved ground floor with arched windows, a carved
    band, tall first-floor windows between pilasters, a cornice; a stone balcony at balcony_x; its name on the band"""
    root = _E(name); st = STONE(); sd = STONE_D()
    K.box(name + " wall", (0, 0.3, H / 2), (W, 0.6, H), st, bev=0.0, parent=root)
    z = 0.3
    while z < floor_z - 0.35: K.box(name + " groove", (0, -0.004, z), (W, 0.02, 0.035), sd, bev=0.0, parent=root); z += 0.34
    K.box(name + " plinth", (0, -0.06, 0.12), (W, 0.14, 0.24), st, bev=0.02, parent=root)
    K.box(name + " band", (0, -0.1, floor_z - 0.12), (W, 0.24, 0.42), _mat("palace band stone", "#EDE2C6", rough=0.8), bev=0.02, parent=root)
    K.box(name + " cornice", (0, -0.16, H - 0.12), (W, 0.4, 0.26), st, bev=0.03, parent=root)
    K.box(name + " cornice lip", (0, -0.1, H - 0.4), (W, 0.24, 0.12), st, bev=0.02, parent=root)
    n = int(W / 2 / bays)
    for k in range(-n, n + 1):
        x = k * bays
        K.box(name + " pilaster", (x + bays / 2, -0.06, (floor_z + H) / 2), (0.34, 0.14, H - floor_z - 0.5), st, bev=0.02, parent=root)
        K.box(name + " capital", (x + bays / 2, -0.09, H - 0.6), (0.46, 0.2, 0.16), st, bev=0.02, parent=root)
        _window(root, x, floor_z + 0.25, 1.15, 2.5, name=f"{name} upper window {k}")
        _window(root, x, 0.55, 1.0, 1.35, name=f"{name} lower window {k}")
    if balcony_x is not None:
        bx = balcony_x; bw = 2.1
        K.box(name + " balcony slab", (bx, -0.5, floor_z + 0.1), (bw, 1.0, 0.14), st, bev=0.02, parent=root)
        for sx in (-1, 1): K.box(name + " balcony bracket", (bx + sx * 0.8, -0.3, floor_z - 0.12), (0.16, 0.6, 0.3), st, bev=0.03, parent=root)
        K.box(name + " balcony rail", (bx, -0.95, floor_z + 0.62), (bw, 0.1, 0.07), st, bev=0.02, parent=root)
        for k in range(15): K.cyl(name + " baluster", (bx - bw / 2 + 0.08 + k * (bw - 0.16) / 14, -0.95, floor_z + 0.38), 0.035, 0.44, st, parent=root, v=12)
    if sign_x is not None:
        K.text(name + " name", "MUSEE DU LOUVRE", (sign_x, -0.23, floor_z - 0.12), 0.22, (RAD(90), 0, 0), _mat("carved letters", "#2A241A", rough=0.7), extrude=0.008, parent=root)
    return _put(root, loc, yaw, scale)


def _worker(name, pose="stand"):
    """a thief dressed as a workman: yellow vest with grey bands over dark clothes, a black balaclava. Origin at the
    feet (stand) or the seat (sit). He faces local -Y."""
    root = _E(name); dk = _mat("worker dark clothes", "#23262B", rough=0.8); ve = _mat("hi-vis yellow", "#E6E21A", rough=0.6); bd = _mat("hi-vis band", "#C9CDD2", rough=0.35)
    bl = _mat("balaclava", "#101114", rough=0.9); sk = _mat("worker skin", "#C99A7A", rough=0.6); gl = _mat("worker glove", "#D07A1E", rough=0.7)
    hz = 0.5 if pose == "stand" else 0.0
    if pose == "stand":
        for sx in (-1, 1): K.capsule(name + " leg", (sx * 0.08, 0, 0.04), (sx * 0.08, 0, hz), 0.06, dk, parent=root, seg=12)
    else:
        for sx in (-1, 1):
            K.capsule(name + " thigh", (sx * 0.08, 0, 0.0), (sx * 0.09, -0.26, 0.0), 0.06, dk, parent=root, seg=12)
            K.capsule(name + " shin", (sx * 0.09, -0.26, 0.0), (sx * 0.09, -0.26, -0.3), 0.05, dk, parent=root, seg=12)
    K.box(name + " body", (0, 0, hz + 0.22), (0.3, 0.17, 0.42), dk, bev=0.05, parent=root)
    K.box(name + " vest", (0, 0, hz + 0.24), (0.32, 0.19, 0.34), ve, bev=0.04, parent=root)
    for dz in (0.14, 0.26): K.box(name + " vest band", (0, 0, hz + dz), (0.325, 0.195, 0.04), bd, bev=0.004, parent=root)
    K.sph(name + " head", (0, 0, hz + 0.56), 0.115, bl, parent=root, seg=20, ring=12)
    K.box(name + " eyes", (0, -0.1, hz + 0.58), (0.13, 0.03, 0.035), sk, bev=0.01, parent=root)
    fw = -0.22 if pose == "sit" else -0.05
    for sx in (-1, 1):
        K.capsule(name + " arm", (sx * 0.18, 0, hz + 0.38), (sx * 0.2, fw, hz + 0.12), 0.045, ve, parent=root, seg=12)
        K.sph(name + " hand", (sx * 0.2, fw - 0.02, hz + 0.09), 0.05, gl, parent=root, seg=12, ring=8)
    return root


def lift_truck(name, loc, yaw, top, scale=0.66):
    """a small white truck with a furniture lift: twin rails from its bed up to `top` (a world point), and a basket
    that rides them. Nose along local +X. Returns dict(root, basket, at(u) -> world point on the rails)"""
    from mathutils import Matrix
    root = _E(name); M = Matrix.Translation(loc) @ Matrix.Rotation(RAD(yaw), 4, 'Z') @ Matrix.Scale(scale, 4)
    wh = _mat("truck white", "#EEF0F0", rough=0.35); dk = _mat("truck dark", "#17191C", rough=0.6); bl = _mat("truck blue", "#1F5FA8", rough=0.4)
    al = _mat("lift aluminium", "#BFC4C8", rough=0.3, metal=1.0); gl = PANE(); og = _mat("truck orange lamp", "#E8641A", rough=0.4)
    B = lambda n, l, s, m, bev=0.02: K.box(f"{name} {n}", l, s, m, bev=bev, parent=root)
    B("chassis", (0, 0, 0.36), (3.0, 0.9, 0.14), dk)
    for sx in (1.0, -0.95):
        for sy in (-1, 1):
            K.cyl(f"{name} tyre", (sx, sy * 0.5, 0.26), 0.26, 0.2, dk, rot=(RAD(90), 0, 0), parent=root); K.cyl(f"{name} hub", (sx, sy * 0.605, 0.26), 0.12, 0.02, al, rot=(RAD(90), 0, 0), parent=root)
    B("cab", (1.05, 0, 0.92), (0.9, 1.06, 0.98), wh, bev=0.07); B("windscreen", (1.49, 0, 1.08), (0.04, 0.9, 0.42), gl, bev=0.01)
    for sy in (-1, 1): B("door glass", (1.1, sy * 0.535, 1.1), (0.5, 0.02, 0.36), gl, bev=0.01); B("door stripe", (1.05, sy * 0.535, 0.72), (0.9, 0.012, 0.1), bl, bev=0.0)
    B("bumper", (1.52, 0, 0.42), (0.08, 1.06, 0.16), dk); B("beacon", (1.05, 0, 1.45), (0.2, 0.3, 0.08), og, bev=0.03)
    B("bed", (-0.5, 0, 0.56), (2.0, 1.06, 0.26), wh, bev=0.03); B("bed stripe", (-0.5, -0.535, 0.56), (2.0, 0.012, 0.1), bl, bev=0.0); B("bed stripe b", (-0.5, 0.535, 0.56), (2.0, 0.012, 0.1), bl, bev=0.0)
    for sx in (-1.3, 0.3):
        for sy in (-1, 1): B("outrigger", (sx, sy * 0.72, 0.22), (0.12, 0.4, 0.1), dk); K.cyl(f"{name} outrigger foot", (sx, sy * 0.9, 0.08), 0.1, 0.16, dk, parent=root)
    B("turntable", (-0.6, 0, 0.74), (0.7, 0.7, 0.12), dk)
    Mi = M.inverted(); base = Vector((-0.6, 0, 0.8)); tp = Mi @ Vector(top); d = tp - base; n = d.normalized()
    side = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0)); side = (side - n * side.dot(n)).normalized()
    for sg in (-1, 1): K.capsule(f"{name} lift rail", tuple(base + side * sg * 0.24), tuple(tp + side * sg * 0.24), 0.035, al, parent=root, seg=12)
    k = 0.3
    while k < d.length: p = base + n * k; K.capsule(f"{name} lift rung", tuple(p - side * 0.24), tuple(p + side * 0.24), 0.018, al, parent=root, seg=8); k += 0.3
    K.capsule(f"{name} lift ram", (-0.2, 0, 0.8), tuple(base + n * d.length * 0.45), 0.05, dk, parent=root, seg=12)
    basket = _E(f"{name} basket"); up = Vector((0, 0, 1))
    K.box(f"{name} basket floor", (0, 0, 0), (0.8, 0.62, 0.05), al, bev=0.01, parent=basket)
    for sx in (-1, 1):
        for sy in (-1, 1): K.capsule(f"{name} basket post", (sx * 0.38, sy * 0.29, 0), (sx * 0.38, sy * 0.29, 0.5), 0.02, al, parent=basket, seg=8)
        K.capsule(f"{name} basket rail", (sx * 0.38, -0.29, 0.5), (sx * 0.38, 0.29, 0.5), 0.02, al, parent=basket, seg=8)
        K.box(f"{name} basket panel", (sx * 0.38, 0, 0.22), (0.02, 0.58, 0.32), bl, bev=0.004, parent=basket)
    K.capsule(f"{name} basket rail f", (-0.38, -0.29, 0.5), (0.38, -0.29, 0.5), 0.02, al, parent=basket, seg=8)
    at_local = lambda u: base + n * (d.length * u) + Vector((0, 0, 0.12))
    basket.parent = root; _put(root, loc, yaw, scale)
    return dict(root=root, basket=basket, local=at_local, at=lambda u: root.matrix_world @ at_local(u))


def _cone(name, loc, scale=0.6):
    r = _E(name); og = _mat("cone orange", "#E8571A", rough=0.5); wh = _mat("cone white", "#F1F1EC", rough=0.5)
    K.box(name + " foot", (0, 0, 0.012), (0.24, 0.24, 0.024), og, bev=0.006, parent=r); K.capsule(name + " body", (0, 0, 0.03), (0, 0, 0.36), 0.03, og, parent=r, seg=14, ra=0.09, rb=0.025)
    K.capsule(name + " band", (0, 0, 0.17), (0, 0, 0.24), 0.05, wh, parent=r, seg=14, ra=0.062, rb=0.05)
    return _put(r, loc, 0.0, scale)


def crown(name, s=1.0):
    """an empress's crown: a gold band set with emeralds and diamonds, eight gold arches up to an orb and cross.
    Origin at the middle of its base."""
    root = _E(name); g = GOLD(); em = _mat("emerald", "#0E8A4A", rough=0.08, metal=0.3); di = _mat("diamond", "#F2F8FF", rough=0.03, metal=0.9); rb = _mat("crown velvet", "#7A1420", rough=0.9)
    r = 0.1 * s; h = 0.06 * s
    K.cyl(name + " band", (0, 0, h / 2), r, h, g, parent=root, v=32); K.cyl(name + " band rim", (0, 0, h), r * 1.05, h * 0.2, g, parent=root, v=32); K.cyl(name + " band foot", (0, 0, 0.006 * s), r * 1.06, h * 0.2, g, parent=root, v=32)
    K.sph(name + " cap", (0, 0, h), r * 0.92, rb, scale=(1, 1, 0.9), parent=root, seg=24, ring=12)
    for k in range(8):
        a = 2 * math.pi * k / 8; c, sn = math.cos(a), math.sin(a)
        K.sph(name + " gem", (r * 1.02 * c, r * 1.02 * sn, h * 0.5), 0.018 * s, em if k % 2 else di, parent=root, seg=10, ring=6)
        pts = [Vector((r * c * q, r * sn * q, h + (0.15 * s) * math.sin(math.acos(max(-1, min(1, q)))) * 1.0)) for q in (1.0, 0.86, 0.6, 0.3, 0.06)]
        for p, q in zip(pts, pts[1:]): K.capsule(name + " arch", tuple(p), tuple(q), 0.011 * s, g, parent=root, seg=8)
        K.sph(name + " arch gem", tuple(pts[1]), 0.014 * s, di, parent=root, seg=8, ring=6)
        K.capsule(name + " leaf", (r * c, r * sn, h), (r * 1.12 * c, r * 1.12 * sn, h + 0.05 * s), 0.012 * s, g, parent=root, seg=8)
    K.sph(name + " orb", (0, 0, h + 0.165 * s), 0.024 * s, g, parent=root, seg=14, ring=8)
    K.box(name + " cross v", (0, 0, h + 0.215 * s), (0.012 * s, 0.012 * s, 0.07 * s), g, bev=0.002, parent=root); K.box(name + " cross h", (0, 0, h + 0.225 * s), (0.045 * s, 0.012 * s, 0.012 * s), g, bev=0.002, parent=root)
    return root


def tiara(name, s=1.0):
    """a sapphire and diamond tiara: a gold half hoop, tall points, big blue stones. Origin at the middle of its base."""
    root = _E(name); g = GOLD(); sa = _mat("sapphire", "#1638C8", rough=0.06, metal=0.3); di = _mat("diamond", "#F2F8FF", rough=0.03, metal=0.9); r = 0.11 * s
    for k in range(13):
        a = math.pi * k / 12; b = math.pi * (k + 1) / 12
        if k < 12: K.capsule(name + " hoop", (r * math.cos(a), r * math.sin(a) * 0.6, 0.01 * s), (r * math.cos(b), r * math.sin(b) * 0.6, 0.01 * s), 0.012 * s, g, parent=root, seg=8)
        hh = (0.05 + 0.07 * math.sin(a)) * s * (1.0 if k % 2 == 0 else 0.55); p = Vector((r * math.cos(a), r * math.sin(a) * 0.6, 0.01 * s))
        K.capsule(name + " point", tuple(p), tuple(p + Vector((0, 0, hh))), 0.009 * s, g, parent=root, seg=8)
        K.sph(name + " stone", tuple(p + Vector((0, 0, hh))), (0.02 if k % 2 == 0 else 0.012) * s, sa if k % 2 == 0 else di, parent=root, seg=10, ring=6)
        if k < 12:                                          # the gold scrollwork between the points: a band, not pins
            hb = (0.05 + 0.07 * math.sin(b)) * s * (1.0 if (k + 1) % 2 == 0 else 0.55); q = Vector((r * math.cos(b), r * math.sin(b) * 0.6, 0.01 * s))
            K.capsule(name + " scroll", tuple(p + Vector((0, 0, hh))), tuple(q + Vector((0, 0, hb))), 0.008 * s, g, parent=root, seg=8)
            K.capsule(name + " band", tuple(p + Vector((0, 0, 0.022 * s))), tuple(q + Vector((0, 0, 0.022 * s))), 0.012 * s, g, parent=root, seg=8)
    return root


def necklace(name, s=1.0, stone="#0E8A4A"):
    root = _E(name); g = GOLD(); em = _mat(f"necklace stone {stone}", stone, rough=0.06, metal=0.3)
    for k in range(15):
        a = math.pi * (0.08 + 0.84 * k / 14); p = (0.1 * s * math.cos(a), -0.02 * s, -0.13 * s * math.sin(a))
        K.sph(name + " link", p, 0.012 * s, g, parent=root, seg=8, ring=6)
        if k % 2 == 0: K.sph(name + " drop", (p[0], p[1] - 0.008 * s, p[2] - 0.02 * s), 0.017 * s, em, parent=root, seg=10, ring=6)
    return root


def scooter(name, loc, yaw, col="#B3201E", scale=0.62):
    """a motor scooter, nose along local +X, origin on the ground under its middle. Returns (root, seat point local)"""
    root = _E(name); dk = _mat("scooter dark", "#15171A", rough=0.6); bd = _mat(f"scooter body {col}", col, rough=0.3); al = _mat("scooter chrome", "#C6CACE", rough=0.2, metal=1.0)
    for x in (0.46, -0.42):
        K.cyl(name + " tyre", (x, 0, 0.15), 0.15, 0.09, dk, rot=(RAD(90), 0, 0), parent=root); K.cyl(name + " hub", (x, 0, 0.15), 0.07, 0.1, al, rot=(RAD(90), 0, 0), parent=root)
    K.box(name + " deck", (0.05, 0, 0.2), (0.5, 0.24, 0.06), bd, bev=0.02, parent=root)
    K.box(name + " rear body", (-0.32, 0, 0.36), (0.56, 0.28, 0.26), bd, bev=0.08, parent=root); K.box(name + " seat", (-0.28, 0, 0.52), (0.5, 0.24, 0.07), dk, bev=0.03, parent=root)
    K.box(name + " leg shield", (0.36, 0, 0.42), (0.07, 0.3, 0.42), bd, bev=0.03, parent=root).rotation_euler = (0, RAD(-14), 0)
    K.box(name + " front mudguard", (0.46, 0, 0.3), (0.3, 0.12, 0.06), bd, bev=0.025, parent=root)
    K.capsule(name + " column", (0.44, 0, 0.3), (0.34, 0, 0.78), 0.025, al, parent=root, seg=10); K.capsule(name + " bars", (0.34, -0.22, 0.78), (0.34, 0.22, 0.78), 0.02, dk, parent=root, seg=10)
    K.sph(name + " lamp", (0.42, 0, 0.66), 0.06, _mat("scooter lamp", "#F4EFD8", rough=0.2), scale=(0.6, 1, 1), parent=root, seg=14, ring=8)
    K.box(name + " plate", (-0.62, 0, 0.3), (0.02, 0.16, 0.09), _mat("plate white", "#F1F1EC", rough=0.5), bev=0.004, parent=root)
    return _put(root, loc, yaw, scale)


def _case(name, loc, w=0.4, d=0.3, top=0.34, gh=0.24, yaw=0.0):
    """a museum display case: a dark plinth, a red velvet cushion, a gilt frame and four glass panes plus a glass lid.
    Origin on the floor. Returns dict(root, glass=[panes], cushion z (local))"""
    root = _E(name); wd = _mat("case plinth", "#2B1D16", rough=0.45); g = GOLD(); vel = _mat("case velvet", "#7A1420", rough=0.95); gl = _glass()
    K.box(name + " plinth", (0, 0, top / 2), (w, d, top), wd, bev=0.015, parent=root); K.box(name + " plinth cap", (0, 0, top), (w + 0.05, d + 0.05, 0.035), g, bev=0.01, parent=root)
    K.box(name + " cushion", (0, 0, top + 0.04), (w - 0.06, d - 0.06, 0.05), vel, bev=0.02, parent=root)
    z0 = top + 0.018
    for sx in (-1, 1):
        for sy in (-1, 1): K.box(name + " post", (sx * w / 2, sy * d / 2, z0 + gh / 2), (0.018, 0.018, gh), g, bev=0.004, parent=root)
        K.box(name + " top bar x", (0, sx * d / 2, z0 + gh), (w, 0.018, 0.018), g, bev=0.004, parent=root); K.box(name + " top bar y", (sx * w / 2, 0, z0 + gh), (0.018, d, 0.018), g, bev=0.004, parent=root)
    panes = [K.box(name + " pane", (0, sy * d / 2, z0 + gh / 2), (w, 0.006, gh), gl, bev=0.0, parent=root) for sy in (-1, 1)]
    panes += [K.box(name + " pane", (sx * w / 2, 0, z0 + gh / 2), (0.006, d, gh), gl, bev=0.0, parent=root) for sx in (-1, 1)]
    panes.append(K.box(name + " lid pane", (0, 0, z0 + gh), (w, d, 0.006), gl, bev=0.0, parent=root))
    _put(root, loc, yaw)
    return dict(root=root, glass=panes, cushion=top + 0.065, top=z0 + gh, w=w, d=d, ptop=top)


def _board(name, lines, w=0.9, h=0.42, sizes=None, col="#F6F4EC", ink="#0C0C0C", parent=None, th=0.02):
    """a light board with dark words on its -Y face; its origin is its centre. Returns (root, texts)"""
    root = _E(name, parent)
    K.box(name + " card", (0, 0, 0), (w, th, h), _mat(f"{name} card", col, rough=0.6), bev=0.006, parent=root)
    im = _mat(f"board ink {ink}", ink, rough=0.6); n = len(lines); out = []
    sizes = sizes or [h / n * 0.7] * n; z = sum(sizes) * 1.25 / 2
    for wd, sz in zip(lines, sizes):
        z -= sz * 1.25 / 2; out.append(K.text(f"{name} {wd}", wd, (0, -th / 2 - 0.004, z), sz, (RAD(90), 0, 0), im, extrude=0.003, parent=root)); z -= sz * 1.25 / 2
    return root, out


def _paving(kind, area, name, tint=None, scale=1.6):
    x0, x1, y0, y1 = area
    return K.box(name, ((x0 + x1) / 2, (y0 + y1) / 2, -0.02), (x1 - x0, y1 - y0, 0.04), FX.ph_mat(kind, scale=scale, tint=tint, name=f"paving {kind} {tint}"), bev=0.0)


def _sparks(s, p, t, n=26, seed=0, speed=2.4):
    return s.debris(Vector(p), n, t, _mat("grinder spark", "#FFB23A", rough=0.4, emit=14.0), speed=speed, size=(0.006, 0.014), seed=seed, up=0.9, spread=1.0)


def grinder(name):
    """an angle grinder: body along local +X, the disc at its nose in the local XZ plane; origin at the grip"""
    root = _E(name); bd = _mat("grinder body", "#1E6B4E", rough=0.5); dk = _mat("grinder dark", "#17191C", rough=0.6); st = _mat("grinder disc", "#B9BDC2", rough=0.25, metal=1.0)
    K.capsule(name + " body", (-0.05, 0, 0), (0.2, 0, 0), 0.045, bd, parent=root, seg=14); K.box(name + " head", (0.25, 0, -0.01), (0.1, 0.09, 0.09), dk, bev=0.02, parent=root)
    K.cyl(name + " disc", (0.27, 0, -0.07), 0.13, 0.008, st, parent=root, bev=0.0); K.box(name + " guard", (0.2, 0, -0.06), (0.14, 0.2, 0.03), dk, bev=0.01, parent=root)
    K.capsule(name + " side handle", (0.2, 0.05, 0.0), (0.2, 0.2, 0.02), 0.022, dk, parent=root, seg=10)
    return root


def hammer(name):
    """a club hammer, head up along local +Z; origin at the grip"""
    root = _E(name); K.capsule(name + " handle", (0, 0, -0.06), (0, 0, 0.3), 0.022, _mat("hammer wood", "#B07A3C", rough=0.6), parent=root, seg=12)
    K.box(name + " head", (0, 0, 0.33), (0.2, 0.09, 0.09), _mat("hammer steel", "#6C7076", rough=0.3, metal=1.0), bev=0.015, parent=root)
    return root


# ------------------------------------------------------------------------------------------------------------ the beats
# He is about 0.75 tall and his arms are short (a hand is never more than about 0.11 from its shoulder), so what he
# works is in his hand or right beside him, and every built thing is sized to him. L is frame left, R is frame right.
WS = 0.62                    # a man in a vest, beside him


def shot1():
    """under the palace window: a small truck stands at the kerb, its furniture lift run up to a first-floor balcony;
    he holds the lift's remote and sends the basket, with two men in work vests, up to the window"""
    s = D.Shot(globals(), "palace_lift"); s.sky("day", sun_az=-120)
    _paving("worn_asphalt", (-30, 30, -8, 3.0), "street"); _paving("concrete_floor_worn_001", (-30, 30, 3.0, 6.0), "pavement", scale=1.2)
    K.box("kerb", (0, 3.0, 0.03), (60, 0.12, 0.07), _mat("kerb stone", "#B9B4A8", rough=0.8), bev=0.02)
    s.hero(u=0.24, height=0.3, face_v=0.3, cam_h=0.42)
    bx = 1.35                                                 # the balcony's place along the wall
    fc = facade("louvre", (bx, 4.0, 0), scale=0.8, balcony_x=0.0, sign_x=-2.3)
    top = Vector((bx, 3.15, 2.62))
    tr = lift_truck("lift truck", (bx + 0.4, 1.9, 0), 0.0, top); bk = tr["basket"]
    for k, (x, y, yw) in enumerate(((-0.17, 0.02, 180), (0.18, -0.04, 150))): _put(_worker(f"thief {k}"), (x, y, 0.03), yw, WS / 0.66, parent=bk)
    L = tr["local"]; t_go, t_top = 0.1, 0.6
    s.move(bk, [(0.0, L(0.12), None), (t_go, L(0.12), None), (t_top, L(0.95), None), (1.0, L(0.95), None)])
    for k, (x, y) in enumerate(((bx - 0.9, 1.1), (bx + 1.7, 1.2), (bx - 1.0, 2.7), (bx + 1.8, 2.7))): _cone(f"cone {k}", (x, y, 0))
    s.model("street_lamp_01", at=(-2.2, 3.5, 0))
    rc = _E("stopwatch"); dk = _mat("truck dark", "#17191C", rough=0.6)              # seven minutes: he starts the clock and they go up
    K.cyl("stopwatch case", (0, 0.012, 0.17), 0.14, 0.03, _mat("stopwatch steel", "#B9BDC2", rough=0.25, metal=1.0), rot=(RAD(90), 0, 0), parent=rc, v=40)
    K.cyl("stopwatch face", (0, -0.006, 0.17), 0.125, 0.012, _mat("stopwatch face", "#F8F7F2", rough=0.5), rot=(RAD(90), 0, 0), parent=rc, v=40, bev=0.0)
    K.text("stopwatch time", "7:00", (0, -0.016, 0.165), 0.1, (RAD(90), 0, 0), _mat("board ink #0C0C0C", "#0C0C0C", rough=0.6), extrude=0.003, parent=rc)
    K.cyl("stopwatch button", (0, 0.012, 0.325), 0.025, 0.04, _mat("lever red", "#C8261E", rough=0.4), parent=rc, v=14)
    K.capsule("stopwatch grip", (0, 0.012, -0.02), (0, 0.012, 0.05), 0.022, dk, parent=rc, seg=10)
    s.handle(rc, [(0.0, (0.45, 0.98, -0.75)), (t_go, (0.45, 0.98, -0.7)), (t_top, (0.45, 0.98, -0.6)), (1.0, (0.45, 0.98, -0.62))], side="R", back=None, under=0.0)
    s.act([(0.02, "look", "lens"), (0.07, "determined"), (0.18, "look", bk), (0.4, "happy"), (0.56, "look", "lens"), (0.66, "look", bk), (0.8, "wry"), (0.9, "look", "lens")])
    s.happens("outside a pale stone palace marked MUSEE DU LOUVRE a small white truck has its furniture lift run up to a first-floor balcony; he starts a stopwatch that reads 7:00 and the lift's basket carries two masked men in yellow work vests up to the window", _meshes(bk)[:10] + _meshes(rc) + _meshes(tr["root"])[:6], 0.0, 0.9, moves=_meshes(bk)[:10] + _meshes(rc))
    return s.done()


def shot2():
    """on the balcony: he holds an angle grinder to the tall window, sparks fly, and the cut pane drops in"""
    s = D.Shot(globals(), "balcony_window"); s.sky("noon", sun_az=-60)
    s.hero(u=0.3, height=0.42, face_v=0.52, cam_h=0.6)
    yaw = -28.0; nrm = Vector((math.sin(RAD(yaw)), -math.cos(RAD(yaw)), 0))                # the wall's face looks this way
    hp = s.hand_point("R", (0.15, 0.95, 0.0), 0.0); org = Vector((hp.x, hp.y, 0)) - nrm * 0.07
    root = _E("balcony wall"); st = STONE()
    wx0, wx1, wz0, wz1 = -0.12, 0.84, 0.05, 1.6                               # the window opening (local): its near edge is at his hand
    cx = (wx0 + wx1) / 2; ww = wx1 - wx0
    for n_, loc, size in (("l", (wx0 - 3.0, 0.3, 1.6), (6.0, 0.6, 5.2)), ("r", (wx1 + 3.0, 0.3, 1.6), (6.0, 0.6, 5.2)), ("head", (cx, 0.3, wz1 + 1.3), (ww, 0.6, 2.6)), ("sill", (cx, 0.3, wz0 - 0.6), (ww, 0.6, 1.2))):
        K.box("balcony wall " + n_, loc, size, st, bev=0.0, parent=root)
    for x in (wx0 - 0.4, wx1 + 0.4): K.box("balcony pilaster", (x, -0.05, 1.6), (0.26, 0.12, 5.0), st, bev=0.02, parent=root)
    K.box("window lintel", (cx, -0.07, wz1 + 0.1), (ww + 0.5, 0.18, 0.18), _mat("palace band stone", "#EDE2C6", rough=0.8), bev=0.02, parent=root)
    fm = _mat("window frame #EFE7D2", "#EFE7D2", rough=0.5); gl = PANE()
    for x in (wx0, cx, wx1): K.box("french window stile", (x, -0.02, (wz0 + wz1) / 2), (0.05, 0.06, wz1 - wz0), fm, bev=0.008, parent=root)
    rows = [wz0, 0.42, 0.8, 1.2, wz1]
    for z in rows: K.box("french window rail", (cx, -0.02, z), (ww, 0.06, 0.05), fm, bev=0.008, parent=root)
    panes = {}
    for i, (xa, xb) in enumerate(((wx0, cx), (cx, wx1))):
        for j, (za, zb) in enumerate(zip(rows, rows[1:])):
            panes[(i, j)] = K.box(f"french window pane {i}{j}", ((xa + xb) / 2, -0.015, (za + zb) / 2), (xb - xa - 0.05, 0.016, zb - za - 0.05), gl, bev=0.0, parent=root)
    # the gilded gallery behind the glass: what he is cutting his way into
    K.box("gallery wall behind", (cx, 1.7, 1.2), (4.0, 0.1, 3.4), _mat("gallery red", "#7A1E22", rough=0.8), bev=0.0, parent=root)
    K.box("gallery floor behind", (cx, 0.95, 0.02), (4.0, 1.7, 0.05), FX.ph_mat("herringbone_parquet", scale=1.0, name="gallery parquet"), bev=0.0, parent=root)
    for x in (cx - 0.5, cx + 0.5): K.box("gilt frame behind", (x, 1.62, 1.05), (0.5, 0.06, 0.62), GOLD(), bev=0.03, parent=root); K.box("painting behind", (x, 1.59, 1.05), (0.38, 0.04, 0.5), _mat("old painting", "#3C4A3A", rough=0.7), bev=0.0, parent=root)
    # the balcony he stands on
    K.box("balcony slab", (0.2, -0.6, -0.06), (2.8, 1.4, 0.12), st, bev=0.02, parent=root)
    for k in range(12): K.cyl("balcony baluster", (-1.1 + k * 0.24, -1.24, 0.15), 0.028, 0.32, st, parent=root, v=12)
    K.box("balcony rail", (0.2, -1.24, 0.33), (2.8, 0.08, 0.06), st, bev=0.02, parent=root)
    seam = K.box("cut seam", (wx0 + 0.075, -0.026, (rows[1] + rows[3]) / 2), (0.01, 0.01, rows[3] - rows[1] - 0.05), _mat("cut seam bright", "#F4F0E6", rough=0.4), bev=0.0, parent=root)
    _put(root, tuple(org), yaw)
    _put(_worker("thief on the balcony"), (-0.75, -0.75, 0.0), 200, WS, parent=root)
    W = lambda x, y, z: root.matrix_world @ Vector((x, y, z))
    cs = _case("case behind", (0, 0, 0)); _put(cs["root"], (cx - 0.05, 0.75, 0.045), 0.0, 1.0, parent=root); cr = crown("crown behind", 1.5); _put(cr, (0, 0, cs["cushion"]), 0, 1.0, parent=cs["root"])
    s.glow(W(cx, 0.7, 1.2), power=45.0, col=(1.0, 0.82, 0.55), r=0.5, name="gallery light")
    # the cut: the grinder comes down the glass by his hand, sparks fly, the two panes drop in
    gr = grinder("angle grinder"); gr.scale = (0.9,) * 3; gr.rotation_euler = (RAD(90), 0, RAD(yaw))
    t0, t1, t_drop = 0.14, 0.5, 0.56
    hi, lo, rest = (0.1, 0.75, 0.95), (0.2, 0.98, 0.0), (0.6, 0.6, -0.2)
    s.handle(gr, [(0.0, rest), (t0, hi), (t1, lo), (t_drop + 0.1, rest), (1.0, rest)], side="R", back=None, under=0.0)
    a, b = s.hand_point("R", hi, 0.0), s.hand_point("R", lo, 0.0); sp = []
    for k in range(7):
        u = k / 6; t = t0 + (t1 - t0) * u; p = a.lerp(b, u) + nrm * 0.05 + Vector((0.08, 0, 0)); sp += _sparks(s, p, t, n=16, seed=20 + k, speed=1.6)
        s.flash(p, t, power=25.0, col=(1.0, 0.75, 0.35), dur=0.25, r=0.1, name=f"spark light {k}")
    s.appear(seam, t0 + 0.05)
    for j in (1, 2):
        pane = panes[(0, j)]; pane.rotation_mode = 'XYZ'; p0 = tuple(pane.location); td = t_drop + 0.03 * (j - 1)
        s.move(pane, [(0.0, p0, (0, 0, 0)), (td, p0, (0, 0, 0)), (td + 0.1, (p0[0], 0.2, p0[2] - 0.15), (-50, 0, 0)), (td + 0.18, (p0[0], 0.4 + 0.1 * j, 0.06), (-90, 0, 8 * j)), (1.0, (p0[0], 0.4 + 0.1 * j, 0.06), (-90, 0, 8 * j))], ease=False)
    s.appear(seam, t_drop, show=False)
    mid = K.box("french window rail cut", (wx0 + (cx - wx0) / 2, -0.02, rows[2]), (cx - wx0, 0.06, 0.05), fm, bev=0.008, parent=None); mid.parent = root; mid.location = (wx0 + (cx - wx0) / 2, -0.02, rows[2]); s.appear(mid, t_drop, show=False)
    sh = s.debris(W(wx0 + 0.25, 0.4, 0.2), 22, t_drop + 0.18, _mat("broken glass", "#BFD3DC", rough=0.1), speed=1.2, size=(0.015, 0.04), seed=4, up=0.8, ground_z=0.05)
    s.shake(t_drop + 0.18, amp=0.012, dur=0.3)
    cut = [panes[(0, 1)], panes[(0, 2)]]
    s.act([(0.02, "look", "lens"), (0.08, "determined"), (0.16, "look", cut[1]), (0.5, "look", cut[0]), (t_drop + 0.12, "surprised"), (0.78, "look", "lens"), (0.84, "happy"), (0.93, "look", "lens")])
    s.happens("on a stone balcony he holds an angle grinder against a tall palace window and draws it down the glass in a shower of sparks; the cut panes drop inward and a red and gold gallery with a crown in a glass case shows through the gap", _meshes(gr) + cut + sp[:10] + _meshes(cr)[:3], 0.1, 0.9, moves=_meshes(gr) + cut + sp)
    return s.done()


def shot3():
    """the gilded gallery: he brings a hammer down on a glass case, the glass bursts, and he lifts the sapphire tiara
    out; a second case is smashed behind him by a man in a work vest"""
    s = D.Shot(globals(), "jewel_gallery")
    s.room(floor="herringbone_parquet", tint="#7C1F24", w=(-2.0, 2.4), d=(-3.6, 2.6), h=1.9, window=None, sky="day", sun_az=-150, lamp=230.0, trim="#D9A632", floor_tile=0.8)
    s.hero(u=0.28, height=0.42, face_v=0.56, cam_h=0.6)
    g = GOLD()
    for x in (-1.8, -0.6, 0.6, 1.8): K.box("gallery pilaster", (x, 2.56, 0.95), (0.16, 0.08, 1.9), g, bev=0.02)
    for k, x in enumerate((-1.2, 0.0, 1.2)):
        K.box("gallery gilt frame", (x, 2.54, 1.05), (0.74, 0.07, 0.95), g, bev=0.04); K.box("gallery painting", (x, 2.5, 1.05), (0.6, 0.04, 0.8), _mat(f"gallery painting {k}", ("#39483A", "#4A3A2C", "#2C3A4A")[k], rough=0.7), bev=0.0)
    for y in (-2.0, -0.6, 0.8, 2.2): K.box("ceiling gilt beam", (0.2, y, 1.87), (4.4, 0.13, 0.07), g, bev=0.02)
    for x in (-1.3, 0.2, 1.7): K.box("ceiling gilt beam x", (x, -0.5, 1.875), (0.13, 6.2, 0.06), g, bev=0.02)
    # the case stands at his right hand; its glass is what the hammer meets
    rest = s.hand_point("R", (0.25, 0.95, -0.85), 0.0); top = rest.z - 0.07
    c1 = _case("jewel case", (rest.x + 0.13, rest.y - 0.03, 0), top=top)
    ti = tiara("sapphire tiara", 2.3); ti.location = tuple(rest)
    nk = necklace("sapphire necklace", 1.5, "#1638C8"); nk.location = (rest.x + 0.2, rest.y - 0.03, c1["cushion"] + 0.005); nk.rotation_euler = (RAD(-90), 0, RAD(15))
    tag, _ = _board("price card", ["$100,000,000"], w=0.26, h=0.065, sizes=[0.034]); tag.location = (rest.x + 0.13, rest.y - 0.03 - c1["d"] / 2 - 0.012, top * 0.55)
    t_hit, t_lift = 0.24, 0.52
    hm = hammer("club hammer"); hm.scale = (0.62,) * 3; hm.rotation_mode = 'XYZ'; hh = _E("hammer in his hand")
    s.move(hm, [(0.0, (0, 0, 0), (0, 10, 0)), (t_hit - 0.09, (0, 0, 0), (0, -30, 0)), (t_hit, (0, 0, 0), (0, 80, 0)), (1.0, (0, 0, 0), (0, 80, 0))], ease=False)
    hm.parent = hh
    up_, dn_ = (0.2, 0.6, 0.85), (0.25, 0.9, 0.1)
    s.handle(hh, [(0.0, (0.5, 0.6, 0.1)), (t_hit - 0.09, up_), (t_hit, dn_), (t_hit + 0.07, dn_)], side="R", back=0.2, under=0.0)
    hitp = s.hand_point("R", dn_, 0.0); floor_p = (hitp.x - 0.12, hitp.y - 0.28, 0.03)
    s.move(hh, [(t_hit + 0.08, tuple(hitp), None), (t_hit + 0.2, floor_p, None), (1.0, floor_p, None)], ease=False)
    for p in c1["glass"]: s.appear(p, t_hit, show=False)
    gm = _mat("broken glass", "#BFD3DC", rough=0.1); cc = Vector((rest.x + 0.13, rest.y - 0.03, c1["top"] - 0.08))
    sh = s.debris(cc, 46, t_hit, gm, speed=1.7, size=(0.012, 0.04), seed=3, up=0.9)
    s.flash(cc + Vector((0, -0.2, 0.1)), t_hit, power=60.0, col=(1.0, 0.95, 0.85), dur=0.25, r=0.2); s.shake(t_hit, amp=0.02, dur=0.4)
    sack = _E("loot sack"); cloth = FX.ph_mat("denim_fabric", scale=0.4, tint="#3A3F47", name="sack cloth"); body = _E("sack body"); body.parent = sack
    K.sph("sack belly", (0, 0, -0.13), 0.15, cloth, scale=(1.0, 0.85, 1.05), parent=body, seg=24, ring=14); K.cyl("sack mouth", (0, 0, 0.0), 0.11, 0.05, cloth, parent=body, v=24)
    loot = _E("sack loot"); loot.parent = sack; di = _mat("diamond", "#F2F8FF", rough=0.03, metal=0.9); rnd = random.Random(4)
    cw = crown("sack crown", 1.0); cw.parent = loot; cw.location = (-0.03, 0.01, 0.0); cw.rotation_euler = (RAD(18), RAD(-12), 0)
    for k in range(16):
        a = rnd.uniform(0, 6.28); rr = rnd.uniform(0.02, 0.1); K.sph("sack gem", (rr * math.cos(a), rr * math.sin(a), rnd.uniform(0.0, 0.05)), rnd.uniform(0.014, 0.026), (di, _mat("emerald", "#0E8A4A", rough=0.08, metal=0.3), _mat("sapphire", "#1638C8", rough=0.06, metal=0.3), GOLD())[k % 4], parent=loot, seg=10, ring=6)
    n3 = necklace("sack necklace", 1.3, "#C8102E"); n3.parent = loot; n3.location = (0.02, -0.11, 0.04); n3.rotation_euler = (RAD(-20), 0, 0)
    t_in = t_lift + 0.26
    for f in range(1, s.NF + 1):                              # it fills: the loot rises in the mouth and the sack swells
        x = (f - 1) / D.FPS; u1 = D._ease((x - s.T(t_hit + 0.05)) / max(1e-6, s.T(0.18))); u2 = D._ease((x - s.T(t_in)) / max(1e-6, s.T(0.08)))
        loot.location = (0, 0, -0.16 + 0.1 * u1 + 0.07 * u2); loot.keyframe_insert("location", frame=f)
        k_ = 0.82 + 0.12 * u1 + 0.14 * u2; body.scale = (k_, k_, 0.9 + 0.1 * u1 + 0.08 * u2); body.keyframe_insert("scale", frame=f)
    sack.scale = (0.66,) * 3
    s.handle(sack, [(0.0, (0.7, 0.45, -0.75)), (t_hit, (0.7, 0.45, -0.75)), (t_in, (0.9, 0.1, -0.6)), (1.0, (0.9, 0.15, -0.55))], side="L", back=None, under=0.0)
    bagp = s.hand_point("L", (0.9, 0.1, -0.6), 0.0) + Vector((0.02, -0.02, 0.07))
    s.handle(ti, [(t_lift - 0.1, tuple(rest)), (t_lift + 0.08, (0.6, 0.75, 0.2)), (t_in - 0.03, (0.9, -0.2, -0.2)), (t_in + 0.02, (0.9, -0.2, -0.25))], side="R", back=0.3, under=0.0)
    s.move(ti, [(t_in + 0.03, tuple(s.hand_point("R", (0.9, -0.2, -0.25), 0.0)), None), (t_in + 0.1, tuple(bagp), None), (1.0, tuple(bagp), None)])
    for k, (x, y, col) in enumerate(((0.08, 0.06, "#0E8A4A"), (0.22, 0.05, "#F2F8FF"))):                      # more of it in the case, gone into the sack with the rest
        e = necklace(f"case necklace {k}", 1.2, col); e.location = (rest.x + x, rest.y + y - 0.03, c1["cushion"] + 0.008); e.rotation_euler = (RAD(-90), 0, RAD(-10 + 25 * k)); s.appear(e, t_hit + 0.1 + 0.06 * k, show=False)
    s.appear(nk, t_hit + 0.22, show=False)
    # the second case, further in, and the man in the vest who breaks it
    c2 = _case("second case", (0.95, 0.95, 0), top=top); n2 = necklace("emerald necklace", 1.2); n2.location = (0.95, 0.92, c2["cushion"] + 0.01); n2.rotation_euler = (RAD(-90), 0, 0)
    w = _put(_worker("thief in the gallery"), (0.95, 1.37, 0), 0, WS)
    for p in c2["glass"]: s.appear(p, t_hit + 0.16, show=False)
    sh2 = s.debris(Vector((0.95, 0.95, c2["top"] - 0.08)), 30, t_hit + 0.16, gm, speed=1.6, size=(0.012, 0.04), seed=9, up=0.9)
    s.act([(0.02, "look", c1["root"]), (0.08, "determined"), (t_hit + 0.04, "surprised"), (0.42, "look", ti), (t_lift + 0.12, "happy"), (0.74, "look", sack), (0.86, "look", "lens"), (0.92, "happy")])
    s.happens("in a red and gold museum gallery he smashes a glass display case with a hammer, the glass bursts, and he sweeps the necklaces and a sapphire tiara out of it into a sack that bulges with gold and jewels; the card on the case reads $100,000,000 and a man in a yellow vest breaks a second case behind him", _meshes(hm) + _meshes(ti)[:8] + sh[:10] + _meshes(sack)[:6] + _meshes(w)[:3], 0.1, 0.9, moves=_meshes(hm) + _meshes(ti) + sh + _meshes(sack))
    return s.done()


def shot4():
    """the street by the river: the scooters wait, he holds the crown up, it slips from his hand and hits the cobbles,
    jewels scatter, and the scooters go without it"""
    s = D.Shot(globals(), "river_quay"); s.sky("afternoon", sun_az=-140)
    _paving("brick_floor", (-30, 30, -8, 3.4), "quay cobbles", scale=1.0, tint="#9A9288")
    s.hero(u=0.42, height=0.36, face_v=0.56, cam_h=0.5)
    st = FX.ph_mat("white_rough_plaster", scale=1.2, tint="#B9B09A", name="quay stone", paint=True)
    K.box("quay wall", (0, 3.6, 0.15), (60, 0.3, 0.3), st, bev=0.02); K.box("quay wall cap", (0, 3.6, 0.32), (60, 0.38, 0.06), st, bev=0.02)
    FX.water(area=(-60, 60, 3.8, 30), z=-0.8, col="#2C4A44", wave=0.25)
    far = facade("far bank", (0, 17, -0.8), scale=1.0, W=70, H=8.4, bays=2.8)
    for k, (x, y) in enumerate(((-2.4, 3.0), (2.9, 3.1), (5.6, 3.0))): s.model("island_tree_01", at=(x, y, 0), scale=0.45, yaw=70 * k)
    for x in (-3.0, 3.4): s.model("street_lamp_01", at=(x, 3.2, 0))
    cr = crown("the empress's crown", 1.7); cr.rotation_mode = 'XYZ'
    hold = (0.35, 0.95, -0.15); t_slip, t_land = 0.3, 0.42
    hp = s.hand_point("L", hold, 0.0); land = Vector((hp.x + 0.1, hp.y - 0.14, 0.02))
    s.handle(cr, [(0.0, hold), (t_slip, hold)], side="L", back=0.35, under=0.0)
    s.fall(cr, tuple(hp), tuple(land), t_slip, t_land, spin=(100, 15, 30), bounce=0.08)
    gems = s.debris(land + Vector((0, 0, 0.1)), 14, t_land, _mat("emerald", "#0E8A4A", rough=0.08, metal=0.3), speed=1.0, size=(0.014, 0.026), seed=2, up=0.9)
    gems += s.debris(land + Vector((0, 0, 0.1)), 14, t_land, _mat("diamond", "#F2F8FF", rough=0.03, metal=0.9), speed=1.2, size=(0.012, 0.022), seed=6, up=0.9)
    s.shake(t_land, amp=0.012, dur=0.3)
    riders = []
    for k, (x, y, col) in enumerate(((0.95, 1.0, "#B3201E"), (1.7, 1.9, "#1D1F22"))):
        sc = scooter(f"scooter {k}", (x, y, 0), 8.0, col); _put(_worker(f"rider {k}", pose="sit"), (-0.22, 0, 0.56), 90, 1.0, parent=sc); sc.rotation_mode = 'XYZ'
        t_go = 0.52 + 0.06 * k
        s.move(sc, [(0.0, (x, y, 0), (0, 0, 8)), (t_go, (x, y, 0), (0, 0, 8)), (t_go + 0.16, (x + 1.6, y + 0.2, 0), (0, 0, 6)), (0.95, (x + 12, y + 0.8, 0), (0, 0, 3)), (1.0, (x + 14, y + 0.8, 0), (0, 0, 3))], ease=False); riders.append(sc)
    s.act([(0.02, "look", riders[0]), (0.08, "happy"), (0.2, "look", cr), (t_slip + 0.03, "alarmed"), (t_land + 0.03, "look", cr), (0.56, "look", riders[0]), (0.64, "whoa"), (0.8, "look", cr), (0.88, "sad"), (0.95, "look", "lens")])
    s.happens("on a cobbled street beside a river he holds a jewelled gold crown up high; it slips out of his hand, hits the cobbles and jewels scatter, while two men in yellow vests ride away on scooters without it", _meshes(cr)[:10] + gems[:8] + _meshes(riders[0])[:6] + _meshes(riders[1])[:4], 0.1, 0.95, moves=_meshes(cr) + gems + _meshes(riders[0]) + _meshes(riders[1]))
    return s.done()


def shot5():
    """the evidence room a year on: four men in vests stand behind bars; on the table are the grinder, a vest and the
    jewel box; he lifts its lid and the eight hollows are empty"""
    s = D.Shot(globals(), "evidence_room")
    s.room(floor="concrete_floor_worn_001", wall="concrete_wall_008", tint="#C4CBD1", w=(-1.9, 2.3), d=(-3.6, 2.2), h=1.55, window=None, sky="overcast", sun_az=-150, lamp=150.0, trim="#8A9096", floor_tile=1.2)
    s.hero(u=0.27, height=0.42, face_v=0.56, cam_h=0.6)
    stl = _mat("evidence table steel", "#A9AEB3", rough=0.35, metal=1.0)
    grip = s.hand_point("R", (0.3, 0.95, -0.8), 0.0); tz = grip.z - 0.085; cx_, cy_ = grip.x + 0.45, grip.y + 0.0
    K.box("evidence table top", (cx_, cy_, tz - 0.015), (1.1, 0.46, 0.03), stl, bev=0.006)
    for sx in (-1, 1):
        for sy in (-1, 1): K.box("evidence table leg", (cx_ + sx * 0.5, cy_ + sy * 0.19, (tz - 0.03) / 2), (0.03, 0.03, tz - 0.03), stl, bev=0.004)
    vel = _mat("jewel box velvet", "#2A3A9A", rough=0.95); hol = _mat("jewel box hollow", "#0B0E22", rough=0.95); lth = _mat("jewel box leather", "#5A1D1A", rough=0.5)
    bw, bd = 0.34, 0.25; bc = Vector((grip.x + bw / 2 + 0.01, grip.y, tz + 0.1))
    bx = _E("jewel box"); K.box("jewel box base", (0, 0, 0.025), (bw, bd, 0.05), lth, bev=0.01, parent=bx); K.box("jewel box bed", (0, 0, 0.052), (bw - 0.03, bd - 0.03, 0.01), vel, bev=0.003, parent=bx)
    for k in range(8):                                        # eight hollows, the shape of what is gone
        K.cyl("jewel box hollow", (-0.115 + 0.077 * (k % 4), 0.05 - 0.1 * (k // 4), 0.058), 0.03 if k % 2 == 0 else 0.022, 0.003, hol, parent=bx, v=20, bev=0.0)
    K.box("jewel box stand", (bc.x, bc.y + 0.08, tz + 0.05), (bw - 0.04, 0.1, 0.08), stl, bev=0.006)
    bx.location = tuple(bc); bx.rotation_euler = (RAD(50), 0, 0)                 # tipped a little toward the lens
    lid = _E("jewel box lid"); K.box("jewel box lid shell", (bw / 2 + 0.01, 0, 0.0), (bw, bd, 0.04), lth, bev=0.01, parent=lid); K.box("jewel box lid clasp", (bw / 2, -bd / 2, -0.008), (0.05, 0.01, 0.025), GOLD(), bev=0.003, parent=lid)
    K.box("jewel box lid lining", (bw / 2 + 0.01, 0, -0.021), (bw - 0.03, bd - 0.03, 0.004), vel, bev=0.0, parent=lid); lid.rotation_mode = 'XYZ'
    lh = _E("lid in his hand"); t_open = 0.3
    s.move(lid, [(0.0, (0, 0, 0), (50, 0, 0)), (t_open, (0, 0, 0), (50, 0, 0)), (t_open + 0.14, (0, 0, 0), (50, -75, 0)), (1.0, (0, 0, 0), (50, -75, 0))])
    lid.parent = lh
    lp = Vector((grip.x, grip.y - 0.03, tz + 0.14))
    s.handle(lh, [(0.0, lp), (t_open, lp), (t_open + 0.14, (0.05, 0.98, 0.05)), (1.0, (0.05, 0.98, 0.1))], side="R", back=None, under=0.0)
    # what the police do have, each with its evidence tent
    gr = grinder("evidence grinder"); gr.scale = (0.6,) * 3; gr.location = (cx_ + 0.12, cy_ - 0.04, tz + 0.03); gr.rotation_euler = (RAD(90), 0, RAD(25))
    K.box("evidence vest", (cx_ + 0.36, cy_ + 0.03, tz + 0.025), (0.22, 0.18, 0.05), _mat("hi-vis yellow", "#E6E21A", rough=0.6), bev=0.015); K.box("evidence vest band", (cx_ + 0.36, cy_ + 0.03, tz + 0.052), (0.22, 0.04, 0.004), _mat("hi-vis band", "#C9CDD2", rough=0.35), bev=0.0)
    for k, (x, ch) in enumerate(((cx_ + 0.12, "A"), (cx_ + 0.36, "B"))):
        t_, _ = _board(f"evidence tent {ch}", [ch], w=0.06, h=0.07, sizes=[0.045], col="#F2C81E"); t_.location = (x, cy_ - 0.19, tz + 0.035); t_.rotation_euler = (RAD(-12), 0, 0)
    # the cell: four men in vests behind bars
    bars = _mat("cell bar steel", "#3A3E44", rough=0.4, metal=1.0)
    K.box("cell back", (1.1, 2.17, 0.75), (1.8, 0.05, 1.5), _mat("cell dark wall", "#5C6168", rough=0.9), bev=0.0)
    men = [_put(_worker(f"suspect {k}"), (0.52 + 0.38 * k, 1.85, 0), -10 + 6 * k, WS) for k in range(4)]
    for k in range(15): K.cyl("cell bar", (0.28 + k * 0.115, 1.5, 0.6), 0.012, 1.2, bars, v=10)
    for z in (0.05, 0.62, 1.2): K.box("cell cross bar", (1.09, 1.5, z), (1.68, 0.03, 0.04), bars, bev=0.004)
    sign, _ = _board("missing board", ["ONE YEAR LATER", "STILL MISSING"], w=1.05, h=0.3, sizes=[0.075, 0.1], col="#F6F4EC"); sign.location = (0.98, 1.49, 1.36)
    s.model("wooden_bookshelf_worn", at=(-1.2, 1.95, 0), yaw=0); s.model("wall_clock", at=(-0.35, 2.17, 1.15))
    for k, (x, y, z) in enumerate(((-0.45, 1.7, 0), (-0.2, 1.75, 0), (-0.38, 1.72, 0.3), (1.95, 0.9, 0))): s.model("cardboard_box_01", at=(x, y, z), yaw=20 * k, scale=1.0)
    mg = s.model("magnifying_glass_01", at=(0, 0, 0), scale=1.4, name="his magnifying glass"); mg.rotation_euler = (RAD(60), 0, RAD(20))
    s.handle(mg, [(0.0, (0.5, 0.5, -0.3)), (t_open + 0.2, (0.5, 0.5, -0.3)), (t_open + 0.34, (0.8, 0.4, -0.3)), (1.0, (0.8, 0.35, -0.25))], side="L", back=None, under=0.0)
    s.act([(0.02, "look", bx), (0.1, "happy"), (t_open + 0.16, "surprised"), (0.56, "look", bx), (0.66, "sad"), (0.76, "look", men[1]), (0.84, "look", "lens"), (0.9, "worried")])
    s.happens("in a grey police evidence room four men in yellow vests stand behind cell bars; he lifts the lid of a jewel box on the table and its eight hollows are empty, then he searches it with a magnifying glass under a sign that reads ONE YEAR LATER, STILL MISSING", _meshes(lid) + _meshes(bx)[:6] + _meshes(mg)[:2] + _meshes(sign) + _meshes(men[0])[:3], 0.1, 0.9, moves=_meshes(lid) + _meshes(mg))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
