"""why turbulence on planes is getting worse (Singapore Airlines SQ321, 21 May 2024: the jet dropped 178 ft in 4.6 s,
unbelted occupants became airborne, a 73-year-old passenger died and it diverted to Bangkok; the weather behind it
went undetected by the on-board radar; clear-air turbulence is invisible to aviation's remote sensing, and warmer air
from CO2 is increasing windshear in the jet streams; severe clear-air turbulence over the North Atlantic lasted 55%
longer a year in 2020 than in 1979, 27.4 hours against 17.7): a daily-pipeline GROUNDED explainer staged with
store/director.py. Five built places, one locked lens each, five different events: in a sunny airliner cabin he is
pouring coffee when the jet drops and everything loose flies to the ceiling, the bins burst and the masks fall; on the
runway at dusk he works the ambulance lift and the stretcher rises in under flashing lights beside the plain white jet;
in the cockpit he presses the radar button and the screen stays empty while a black storm grows out of the windscreen;
on a summit above the clouds he opens a burner under the sky and the fast wind tears the slow wind into rolling waves
that toss a small jet; at a night gate he pulls the board's lever and its bars grow from 17.7 hours to 27.4."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _P(o, parent):
    """parent o to `parent` keeping its coordinates LOCAL to it (scene_kit takes absolute positions)"""
    o.parent = parent; o.matrix_parent_inverse.identity(); return o


class _Local:
    """scene_kit's builders, but a part given parent= is placed in the parent's own coordinates"""
    def __getattr__(self, n):
        f = getattr(K, n)
        def g(*a, parent=None, **kw):
            o = f(*a, **kw)
            return _P(o, parent) if parent is not None else o
        return g


LK = _Local()


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _key(o, path, keys, s):
    for t, v in keys:
        setattr(o, path, v); o.keyframe_insert(path, frame=D._F(s.T(t)))


def _lin_keys(o, path, fn, s, step=1):
    """o.path = fn(t) keyed on every `step`th frame of the shot"""
    for f in range(1, s.NF + 1, step):
        setattr(o, path, fn((f - 1) / D.FPS)); o.keyframe_insert(path, frame=f)
    for fc in (o.animation_data.action.fcurves if o.animation_data and o.animation_data.action and hasattr(o.animation_data.action, "fcurves") else []):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'


def wall_pt(s, u, v, y):
    """the point on the wall plane at world y whose picture is at (u, v) of the frame"""
    d = s.fw + s.rt * ((u - 0.5) * 2 * D.TANH) + s.up * ((v - 0.5) * 2 * D.TANV)
    return s.C + d * ((y - s.C.y) / d.y)


def label(s, name, body, u, v, depth=30.0, frac=0.07, col="#FFFFFF", glow=2.0):
    """a big caption standing in the world at (u, v) of the frame, `depth` metres out, facing the lens: bright letters
    with a dark shadow just behind. Returns [letters, shadow]"""
    size = frac * 2 * D.TANV * depth; rot = s.cam.matrix_world.to_euler()
    p = s.air(u, v, depth)
    fg = K.text(name, body, tuple(p), size, rot, _mat(f"label {col}", col, rough=0.5, emit=glow), extrude=0.02 * size)
    sh = K.text(name + " shadow", body, tuple(p + s.fw * (0.06 * size) + s.rt * (0.05 * size) - s.up * (0.05 * size)), size, rot,
                _mat("label shadow", "#0B0C0E", rough=0.8), extrude=0.02 * size)
    for o in (fg, sh): o.visible_shadow = False
    return [fg, sh]


def cloud_mat(name="storm cloud", light="#D9DCDF", dark="#4A4F56", eye=0.1, spiral=3.2, emit=0.0, back="#1C2128"):
    """a hurricane seen as cloud: spiral arms of white and grey wound round a clear eye (Object coordinates, the disc's
    own centre is the eye). eye: radius of the hole, in the object's own units (the disc is radius 1)"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = K.mat(name, light, rough=0.9)
    nt = m.node_tree; N = nt.nodes; Ln = nt.links; b = N.get("Principled BSDF")
    out = [n for n in N if n.type == 'OUTPUT_MATERIAL'][0]
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); Ln.new(tc.outputs["Object"], sep.inputs[0])
    def M(op, a, b_=None, v=None):
        n = N.new("ShaderNodeMath"); n.operation = op
        (Ln.new(a, n.inputs[0]) if not isinstance(a, (int, float)) else n.inputs[0].__setattr__("default_value", a))
        if b_ is not None: (Ln.new(b_, n.inputs[1]) if not isinstance(b_, (int, float)) else n.inputs[1].__setattr__("default_value", b_))
        return n.outputs[0]
    x, y = sep.outputs[0], sep.outputs[1]
    r = M('SQRT', M('ADD', M('MULTIPLY', x, x), M('MULTIPLY', y, y)))
    a = M('ARCTAN2', y, x)
    sarm = M('ADD', a, M('MULTIPLY', M('LOGARITHM', M('ADD', r, 0.04), 2.718), spiral))       # the spiral coordinate
    comb = N.new("ShaderNodeCombineXYZ")
    Ln.new(M('MULTIPLY', M('COSINE', sarm), 1.6), comb.inputs[0]); Ln.new(M('MULTIPLY', M('SINE', sarm), 1.6), comb.inputs[1]); Ln.new(M('MULTIPLY', r, 4.0), comb.inputs[2])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.4; nz.inputs["Detail"].default_value = 9.0; nz.inputs["Roughness"].default_value = 0.62
    Ln.new(comb.outputs[0], nz.inputs["Vector"])
    fine = N.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 9.0; fine.inputs["Detail"].default_value = 6.0
    Ln.new(tc.outputs["Object"], fine.inputs["Vector"])
    mix = M('ADD', M('MULTIPLY', nz.outputs["Fac"], 0.8), M('MULTIPLY', fine.outputs["Fac"], 0.25))
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    E[0].position = 0.38; E[0].color = (*K.lin(dark), 1); E[1].position = 0.62; E[1].color = (*K.lin(light), 1)
    Ln.new(mix, ramp.inputs["Fac"]); Ln.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.8; bm.inputs["Distance"].default_value = 0.2
    Ln.new(mix, bm.inputs["Height"]); Ln.new(bm.outputs["Normal"], b.inputs["Normal"])
    # the eye: a clear hole; the outer edge frays into the sky
    hole = M('GREATER_THAN', r, eye)
    edge = M('LESS_THAN', M('ADD', r, M('MULTIPLY', nz.outputs["Fac"], 0.25)), 1.05)
    alpha = M('MULTIPLY', hole, edge)
    if emit:                                                       # seen through a window: it shines, the eye and the edge are the dark sky behind
        em = N.new("ShaderNodeEmission"); Ln.new(ramp.outputs["Color"], em.inputs["Color"]); em.inputs["Strength"].default_value = emit
        bk = N.new("ShaderNodeEmission"); bk.inputs["Color"].default_value = (*K.lin(back), 1); bk.inputs["Strength"].default_value = emit
        mx = N.new("ShaderNodeMixShader"); Ln.new(alpha, mx.inputs[0]); Ln.new(bk.outputs[0], mx.inputs[1]); Ln.new(em.outputs[0], mx.inputs[2])
        Ln.new(mx.outputs[0], out.inputs["Surface"]); return m
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    Ln.new(alpha, mx.inputs[0]); Ln.new(tr.outputs[0], mx.inputs[1]); Ln.new(b.outputs[0], mx.inputs[2])
    Ln.new(mx.outputs[0], out.inputs["Surface"])
    return m



def person(name, shirt, pants="#3A4458", skin="#8A5A3E", hair="#1A1410", h=1.2):
    """a standing person, every part a direct child of the root at the feet, front -Y"""
    root = _E(name); k = h / 1.2
    sk = _mat(f"skin {skin}", skin, rough=0.55); sh = _mat(f"shirt {shirt}", shirt, rough=0.8)
    tr = _mat(f"trousers {pants}", pants, rough=0.8); hr = _mat(f"hair {hair}", hair, rough=0.7)
    shoe = _mat("shoe dark", "#2A2624", rough=0.6)
    for sx in (-1, 1):
        LK.box(name + " shoe", (sx * 0.06 * k, -0.03 * k, 0.03 * k), (0.08 * k, 0.15 * k, 0.06 * k), shoe, bev=0.02 * k, parent=root)
        LK.capsule(name + " leg", (sx * 0.06 * k, 0, 0.08 * k), (sx * 0.06 * k, 0, 0.5 * k), 0.05 * k, tr, parent=root, seg=12)
    LK.capsule(name + " torso", (0, 0, 0.56 * k), (0, 0, 0.84 * k), 0.13 * k, sh, parent=root, seg=16)
    LK.cyl(name + " neck", (0, 0, 0.93 * k), 0.035 * k, 0.08 * k, sk, parent=root, v=12)
    LK.sph(name + " head", (0, 0, 1.04 * k), 0.095 * k, sk, scale=(0.92, 1.0, 1.1), parent=root, seg=22, ring=12)
    LK.sph(name + " hair", (0, 0.02 * k, 1.09 * k), 0.094 * k, hr, scale=(0.96, 1.0, 0.72), parent=root, seg=22, ring=12)
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        LK.sph(name + " eye", (sx * 0.03 * k, -0.085 * k, 1.06 * k), 0.011 * k, eye, parent=root, seg=10, ring=8)
        LK.capsule(name + " upper arm", (sx * 0.16 * k, 0, 0.82 * k), (sx * 0.18 * k, 0, 0.62 * k), 0.038 * k, sh, parent=root, seg=10)
        LK.capsule(name + " forearm", (sx * 0.18 * k, 0, 0.62 * k), (sx * 0.18 * k, -0.08 * k, 0.48 * k), 0.032 * k, sk, parent=root, seg=10)
    return root



def puff_mat(name, light, dark, scale=1.2, bump=0.6):
    """cloud puff: a noisy two-tone surface with soft bumps (World coordinates, so neighbouring puffs agree)"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = K.mat(name, light, rough=0.95); nt = m.node_tree; N = nt.nodes; Ln = nt.links; b = N.get("Principled BSDF")
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 10.0; nz.inputs["Roughness"].default_value = 0.6
    Ln.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    E[0].position = 0.35; E[0].color = (*K.lin(dark), 1); E[1].position = 0.7; E[1].color = (*K.lin(light), 1)
    Ln.new(nz.outputs["Fac"], ramp.inputs["Fac"]); Ln.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = bump; Ln.new(nz.outputs["Fac"], bm.inputs["Height"]); Ln.new(bm.outputs["Normal"], b.inputs["Normal"])
    return m


def back_wall(s, by, openings, z0, z1, H, x0, x1, mat, name="room wall back"):
    """the far wall at y=by with rectangular openings [(x_a, x_b)] between z0 and z1; returns the frame pieces' list"""
    th = 0.08; yb = by + th / 2; xs = [x0]
    for a, b in sorted(openings): xs += [a, b]
    xs.append(x1)
    for k in range(0, len(xs), 2):
        a, b = xs[k], xs[k + 1]
        if b - a > 0.005: K.box(f"{name} pier {k}", ((a + b) / 2, yb, H / 2), (b - a, th, H), mat)
    for j, (a, b) in enumerate(openings):
        K.box(f"{name} sill {j}", ((a + b) / 2, yb, z0 / 2), (b - a, th, z0), mat)
        K.box(f"{name} head {j}", ((a + b) / 2, yb, (z1 + H) / 2), (b - a, th, H - z1), mat)


def airliner(name, L=14.0, R=0.9):
    """a plain white airliner (no airline's livery): fuselage along +X, nose at +X, wings, two engines, a tail with a
    blue fin. Returns its root (at the fuselage's centre, on its axis)"""
    root = _E(name); wh = _mat("jet white", "#EEF0F2", rough=0.35); bl = _mat("jet blue", "#2D5B9A", rough=0.4)
    gl = _mat("jet window", "#1C2530", rough=0.15); gr = _mat("jet grey", "#9AA1A8", rough=0.35, metal=0.5)
    LK.cyl(name + " fuselage", (0, 0, 0), R, L, wh, rot=(0, RAD(90), 0), v=40, parent=root)
    LK.sph(name + " nose", (L / 2, 0, 0), R, wh, scale=(1.6, 1.0, 1.0), parent=root, seg=32, ring=16)
    LK.sph(name + " tailcone", (-L / 2, 0, 0.1 * R), R, wh, scale=(2.2, 0.8, 0.8), parent=root, seg=32, ring=16)
    LK.box(name + " cheat line", (0, 0, 0.05 * R), (L * 0.98, 2 * R + 0.02, 0.09 * R), bl, bev=0.0, parent=root)
    for k in range(int(L / 0.55)):
        x = -L / 2 + 0.8 + k * 0.55
        if x > L / 2 - 1.0: break
        LK.box(name + " window", (x, -R - 0.005, 0.32 * R), (0.16, 0.02, 0.2), gl, bev=0.01, parent=root)
    LK.box(name + " cockpit glass", (L / 2 + 0.6 * R, -0.55 * R, 0.42 * R), (0.5, 0.3, 0.22), gl, bev=0.03, parent=root)
    for sy in (-1, 1):
        w = LK.box(name + " wing", (-0.2, sy * (R + 3.2), -0.45 * R), (2.0, 6.4, 0.12), wh, bev=0.03, parent=root)
        w.rotation_euler = (sy * RAD(-5), 0, sy * RAD(-22))
        LK.cyl(name + " engine", (0.9, sy * (R + 1.8), -0.95 * R), 0.42, 1.5, gr, rot=(0, RAD(90), 0), v=28, parent=root)
        LK.cyl(name + " intake", (1.66, sy * (R + 1.8), -0.95 * R), 0.36, 0.04, _mat("intake dark", "#1A1C1F", rough=0.5), rot=(0, RAD(90), 0), v=28, parent=root)
        hz = LK.box(name + " stabiliser", (-L / 2 + 0.2, sy * (0.9 + 0.2 * R), 0.4 * R), (1.2, 2.2, 0.08), wh, bev=0.02, parent=root)
        hz.rotation_euler = (0, 0, sy * RAD(-25))
    fin = LK.box(name + " fin", (-L / 2 + 0.5, 0, R + 1.1), (1.8, 0.1, 2.4), bl, bev=0.03, parent=root)
    fin.rotation_euler = (0, RAD(-28), 0)
    return root


# ======================================================================================================= shot 1
def seat(name, p, fabric, yaw=0.0):
    """an economy seat built to his size: cushion, back, headrest cover, arms, a metal frame; front -Y"""
    root = _E(name, loc=tuple(p)); root.rotation_euler = (0, 0, yaw)
    fr = _mat("seat frame", "#5D6268", rough=0.35, metal=0.6); fb = fabric; cov = _mat("headrest cover", "#EDEDE8", rough=0.8)
    LK.box(name + " cushion", (0, -0.02, 0.27), (0.4, 0.38, 0.09), fb, bev=0.03, parent=root)
    LK.box(name + " back", (0, 0.17, 0.55), (0.4, 0.09, 0.56), fb, bev=0.035, parent=root)
    LK.box(name + " headrest", (0, 0.13, 0.76), (0.3, 0.02, 0.12), cov, bev=0.01, parent=root)
    for sx in (-1, 1):
        LK.box(name + " arm", (sx * 0.21, -0.02, 0.38), (0.04, 0.32, 0.03), fr, bev=0.008, parent=root)
        LK.box(name + " leg", (sx * 0.15, 0.0, 0.11), (0.03, 0.3, 0.22), fr, bev=0.006, parent=root)
    return root


def shot1():
    """a bright airliner cabin in a clear blue sky: the window row behind a row of blue seats, white bins over them. He is
    pouring coffee from the cart beside him; the jet drops: cups, a handbag, a shoe, pillows and the cart's cans leap off
    the seats and the cart up to the ceiling and crash down, the bins burst open and the yellow masks fall, the lights
    flicker, and he is thrown back a step"""
    s = D.Shot(globals(), "airliner_cabin_bluesky")
    room = s.room(floor="dirty_carpet", wall="white_plaster_02", tint="#E8EAEC", w=(-1.6, 2.6), d=(-3.6, 1.6), h=1.75, window=None,
                  sky="day", sun_az=-150, lamp=150.0, trim="#C4C9CE", floor_tile=0.9)
    s.hero(u=0.24, height=0.33, face_v=0.42, cam_h=0.85, yaw=26)
    by = 1.6
    for o in list(bpy.data.objects):
        if o.name.startswith("room wall back"): bpy.data.objects.remove(o, do_unlink=True)
    wm = FX.ph_mat("white_plaster_02", scale=1.4, tint="#E8EAEC", name="cabin wall white", paint=True)
    xs = [wall_pt(s, u, 0.55, by).x for u in (0.38, 0.62, 0.86)]
    ops = [(x - 0.13, x + 0.13) for x in xs]
    back_wall(s, by, ops, 0.62, 1.0, 1.75, -1.6, 2.6, wm)
    rim = _mat("window surround", "#D7DADD", rough=0.4)
    for j, (a, b) in enumerate(ops):
        for n, loc, size in (("l", (a, by - 0.03, 0.81), (0.04, 0.06, 0.42)), ("r", (b, by - 0.03, 0.81), (0.04, 0.06, 0.42)),
                             ("t", ((a + b) / 2, by - 0.03, 1.0), (b - a + 0.04, 0.06, 0.05)), ("b", ((a + b) / 2, by - 0.03, 0.62), (b - a + 0.04, 0.06, 0.05))):
            LK.box(f"window surround {j} {n}", loc, size, rim, bev=0.015)
        shade = LK.box(f"window shade {j}", ((a + b) / 2, by - 0.02, 0.97), (b - a - 0.02, 0.01, 0.05), _mat("shade", "#F4F4F0", rough=0.6), bev=0.003)
    # the sky outside: real low cloud below the jet
    cw = _mat("cloud deck", "#FFFFFF", rough=0.95)
    for k in range(9):
        LK.sph(f"cloud deck {k}", (-6 + 2.2 * k, by + 25.0, -4.0 + 0.6 * math.sin(k)), 1.0, cw, scale=(3.5, 2.5, 1.2), seg=24, ring=12).visible_shadow = False
    # the seat row along the windows, the bins and the panel over it
    blue = FX.ph_mat("denim_fabric", scale=0.6, tint="#3E64A8", name="seat fabric blue")
    seats = []
    for j, x in enumerate(xs):
        seats.append(seat(f"cabin seat {j}", (x, by - 0.62, 0.0), blue))
    bins = _mat("overhead bin", "#F2F2EF", rough=0.45)
    LK.box("overhead bins", (0.5, by - 0.3, 1.58), (4.2, 0.5, 0.3), bins, bev=0.02)
    lids = []
    for j, x in enumerate(xs):
        hinge = _E(f"bin lid hinge {j}", loc=(x, by - 0.56, 1.73))
        LK.box(f"bin lid {j}", (0, 0, -0.14), (0.62, 0.025, 0.27), bins, bev=0.012, parent=hinge)
        LK.box(f"bin lid latch {j}", (0, -0.016, -0.25), (0.1, 0.01, 0.03), _mat("latch grey", "#8A9096", rough=0.4, metal=0.5), bev=0.003, parent=hinge)
        lids.append(hinge)
    psu = _mat("service panel", "#DADDE0", rough=0.5)
    LK.box("service panel", (0.5, by - 0.82, 1.42), (4.2, 0.3, 0.03), psu, bev=0.006)
    # the passenger in the aisle by the far seats, not belted in
    pax = person("unbelted passenger", "#7A3C5A", pants="#2E3440", skin="#C79A78", hair="#3A2A1E", h=1.15)
    pq = Vector((xs[1] - 0.05, by - 1.0, 0.0)); pax.location = pq; pax.rotation_euler = (0, 0, RAD(-15))
    loose = []; rnd = random.Random(7)
    cup = _mat("cup white", "#F0EEE8", rough=0.4); bag = _mat("handbag red", "#9B2A2E", rough=0.5)
    pil = _mat("pillow", "#9FB6D8", rough=0.9); can = _mat("can silver", "#C9CDD2", rough=0.25, metal=0.9)
    things = [("cup", seats[0], -0.1), ("handbag", seats[0], 0.1), ("pillow", seats[1], -0.08), ("laptop", seats[1], 0.1), ("cup", seats[2], -0.12), ("shoe", seats[2], 0.0), ("pillow", seats[2], 0.12)]
    for j, (kind, st, dx) in enumerate(things):
        p = Vector((st.location.x + dx, st.location.y - 0.06, 0.315))
        if kind == "cup": o = LK.cyl(f"flying cup {j}", (p.x, p.y, p.z + 0.05), 0.04, 0.1, cup, v=16)
        elif kind == "handbag": o = LK.box(f"flying handbag {j}", (p.x, p.y, p.z + 0.07), (0.17, 0.07, 0.13), bag, bev=0.025)
        elif kind == "pillow": o = LK.box(f"flying pillow {j}", (p.x, p.y, p.z + 0.05), (0.22, 0.15, 0.08), pil, bev=0.04)
        elif kind == "laptop": o = LK.box(f"flying laptop {j}", (p.x, p.y, p.z + 0.012), (0.2, 0.14, 0.02), _mat("laptop grey", "#55595F", rough=0.3, metal=0.6), bev=0.006)
        else: o = LK.box(f"flying shoe {j}", (p.x, p.y, p.z + 0.03), (0.12, 0.05, 0.05), _mat("shoe dark", "#2A2624", rough=0.6), bev=0.02)
        loose.append(o)
    for k in range(0):
        o = LK.cyl(f"flying can {k}", (hp.x + 0.02 + 0.08 * k, hp.y + 0.2, hp.z + 0.04), 0.022, 0.07, can, v=16); loose.append(o)
    T0 = 0.5
    rt1 = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh1 = Vector((s.fw.x, s.fw.y, 0)).normalized(); yc1 = math.atan2(rt1.y, rt1.x)
    ap = s.at(0.66, by - 0.2); ap.z = 1.18
    LK.box("altitude panel", (ap.x, ap.y, ap.z), (0.62, 0.03, 0.26), _mat("altitude panel black", "#101215", rough=0.4), bev=0.01).rotation_euler = (0, 0, yc1)
    tp = ap - fh1 * 0.02
    a1_ = LK.text("altitude reading", "37,000 FT", (tp.x, tp.y, ap.z - 0.04), 0.09, (RAD(90), 0, yc1), _mat("altitude green", "#7CFFA6", rough=0.3, emit=5.0), extrude=0.001)
    a2_ = LK.text("altitude drop", "-178 FT", (tp.x, tp.y, ap.z - 0.05), 0.12, (RAD(90), 0, yc1), _mat("altitude red", "#FF3B30", rough=0.3, emit=6.0), extrude=0.001)
    s.appear(a2_, 0.0, show=False); s.appear(a1_, T0 + 0.02, show=False); s.appear(a2_, T0 + 0.02)
    for j, o in enumerate(loose):
        o0 = Vector(o.location); up = Vector((o0.x + rnd.uniform(-0.15, 0.15), o0.y - rnd.uniform(0.15, 0.3), 1.0 + rnd.uniform(-0.04, 0.1)))
        hang = up + Vector((rnd.uniform(-0.06, 0.06), -0.05, 0.04))
        end = Vector((o0.x + rnd.uniform(-0.2, 0.2), o0.y - rnd.uniform(0.35, 0.6), 0.02))
        r1 = (rnd.uniform(-120, 120), rnd.uniform(-120, 120), rnd.uniform(-60, 60))
        s.move(o, [(0.0, tuple(o0), None), (T0, tuple(o0), None), (T0 + 0.07, tuple(up), r1), (T0 + 0.24, tuple(hang), (r1[0] + 70, r1[1] - 50, r1[2] + 30))], ease=True, by="slide")
        s.fall(o, hang, end, T0 + 0.24, T0 + 0.34, spin=(rnd.uniform(-200, 200), rnd.uniform(-200, 200), 40), bounce=0.03)
    pa = Vector(pq); pu = pa + Vector((0.05, 0.05, 0.42)); ph = pu + Vector((0.02, 0.0, 0.02))
    s.move(pax, [(0.0, tuple(pa), None), (T0, tuple(pa), None), (T0 + 0.07, tuple(pu), (RAD(-25), RAD(10), RAD(-15))), (T0 + 0.22, tuple(ph), (RAD(-35), RAD(14), RAD(-10))), (T0 + 0.3, tuple(pa), (0, 0, RAD(-15))), (1.0, tuple(pa), (0, 0, RAD(-15)))], ease=True, by="slide")
    loose.append(pax)
    # out of the windows the clouds leap UP: the jet is falling
    for o in [o for o in bpy.data.objects if o.name.startswith("cloud deck")]:
        z0 = o.location.z
        _key(o, "location", [(0.0, Vector(o.location)), (T0, Vector(o.location)), (T0 + 0.08, Vector((o.location.x, o.location.y, z0 + 9.0))), (1.0, Vector((o.location.x, o.location.y, z0 + 10.0)))], s)
        s._caused = getattr(s, "_caused", set()) | {o.name}
    for j, h in enumerate(lids):
        _key(h, "rotation_euler", [(0.0, Euler((0, 0, 0))), (T0 + 0.03, Euler((0, 0, 0))), (T0 + 0.08, Euler((RAD(-80), 0, 0))), (T0 + 0.12, Euler((RAD(-72), 0, 0))), (1.0, Euler((RAD(-75), 0, 0)))], s)
        s._caused = getattr(s, "_caused", set()) | {h.name}
    masks = []; ym = _mat("mask yellow", "#F2C630", rough=0.6); tube = _mat("mask tube", "#E9E6DA", rough=0.5)
    for j, x in enumerate(xs):
        for sx in (-0.1, 0.1):
            m = _E(f"oxygen mask {j} {sx}", loc=(x + sx, by - 0.86, 1.4))
            LK.cyl(f"oxygen mask cup {j}", (0, 0, -0.04), 0.05, 0.07, ym, v=16, parent=m)
            LK.cyl(f"oxygen mask tube {j}", (0, 0, 0.25), 0.006, 0.5, tube, v=8, parent=m)
            s.appear(m, T0 + 0.05)
            s.move(m, [(0.0, (x + sx, by - 0.86, 1.4), None), (T0 + 0.05, (x + sx, by - 0.86, 1.4), None), (T0 + 0.11, (x + sx, by - 0.86, 0.92), None), (T0 + 0.16, (x + sx, by - 0.86, 0.98), None), (1.0, (x + sx, by - 0.86, 0.96), None)], ease=True, by="slide")
            masks.append(m)
    lamp = room["lamp"]; ld = lamp.data; e0 = ld.energy
    for f in range(1, s.NF + 1):
        x = (f - 1) / D.FPS; dt = x - s.T(T0)
        ld.energy = e0 * (1.0 if dt < 0 or dt > 0.8 else (0.5 if int(dt * 14) % 2 else 1.0)); ld.keyframe_insert("energy", frame=f)
    s.shake(T0, amp=0.06, dur=1.0); s.shake(T0 + 0.25, amp=0.025, dur=0.5)
    nm = ["flying", "cabin seat", "overhead bins", "bin lid", "service panel", "altitude", "room floor", "room wall", "window", "cloud deck", "oxygen mask", "unbelted passenger"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", pax), (0.04, "face", "pleased"), (0.3, "look", seats[1]), (T0 + 0.01, "face", "alarmed"), (T0 + 0.02, "look", pax),
           (0.72, "step", (0.07, -0.16), 0.9), (0.85, "look", "lens"), (0.87, "face", "worried")])
    # and HE is thrown up off the floor with it
    arm = s.data.arm
    for t, dz in ((0.0, 0.0), (T0, 0.0), (T0 + 0.06, 0.26), (T0 + 0.18, 0.3), (T0 + 0.27, 0.0), (T0 + 0.31, 0.03), (T0 + 0.35, 0.0)):
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        arm.location.z = dz; arm.keyframe_insert("location", index=2, frame=D._F(s.T(t)))
    s.happens("in a bright airliner cabin in a clear blue sky the jet drops: he and an unbelted passenger are thrown up off the floor, cups, a handbag, a pillow and a shoe fly up and crash down, the overhead bins burst open and the yellow oxygen masks fall",
              [x for o in loose for x in _meshes(o)] + [x for m in masks for x in _meshes(m)], T0, 0.9, moves=loose + masks)
    return s.done()



# ======================================================================================================= shot 2
def shot2():
    """Bangkok at dusk: the plain white jet parked on the apron with the stairs at its door, an ambulance with its rear
    doors open beside him under flashing red and blue light, a stretcher with a hurt passenger on its lift. He presses
    the lift button: the platform rises and the stretcher rolls into the ambulance; a second ambulance waits by the
    stairs and a crew member helps a passenger down"""
    s = D.Shot(globals(), "bangkok_runway_dusk")
    s.sky("dusk", sun_az=-120)
    s.hero(u=0.18, height=0.22, face_v=0.36, cam_h=0.7, yaw=26)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); yaw_c = math.atan2(rt.y, rt.x)
    ap = FX.ph_mat("asphalt_02", scale=2.5, tint="#8C8C88", name="apron asphalt")
    c0 = s.at(0.5, 20.0)
    K.box("apron", (c0.x, c0.y, -0.05), (120.0, 120.0, 0.1), ap, bev=0.0).rotation_euler = (0, 0, yaw_c)
    yl = _mat("taxi line", "#E2B536", rough=0.6, emit=0.2)
    for k in range(14):
        q = s.at(0.5, 3.0 + 1.6 * k) + rt * 1.6
        LK.box(f"taxi line {k}", (q.x, q.y, 0.002), (0.08, 1.0, 0.004), yl, bev=0.0).rotation_euler = (0, 0, yaw_c)
    for k in range(8):
        q = s.at(-0.3 + 0.25 * k, 40.0); g = s.glow((q.x, q.y, 0.15), power=40.0, col=(0.3, 0.5, 1.0), r=0.08, name=f"edge light {k}")
    # the terminal far behind, its name on the roof
    term = s.at(0.55, 60.0)
    K.box("terminal building", (term.x, term.y, 4.0), (60.0, 10.0, 8.0), _mat("terminal glass", "#2E3A48", rough=0.2, metal=0.4), bev=0.1).rotation_euler = (0, 0, yaw_c)
    sg = s.at(0.22, 54.5)
    LK.box("terminal sign board", (sg.x, sg.y, 13.5), (14.0, 0.3, 3.2), _mat("sign board", "#F2F0EA", rough=0.5), bev=0.05).rotation_euler = (0, 0, yaw_c)
    LK.text("terminal sign word", "BANGKOK", (sg.x - fh.x * 0.2, sg.y - fh.y * 0.2, 12.5), 2.4, (RAD(90), 0, yaw_c), _mat("sign ink", "#1B2A4A", rough=0.5), extrude=0.05)
    # the jet comes down out of the dusk and lands across the frame behind him
    R = 1.0
    jet = airliner("landing jet", L=16.0, R=R)
    jd = 12.5; jA = s.at(-0.9, jd); jB = s.at(0.45, jd); jC = s.at(0.75, jd)
    TD = 0.42
    _key(jet, "location", [(0.0, Vector((jA.x, jA.y, 7.0))), (TD, Vector((jB.x, jB.y, R + 1.0))), (0.8, Vector((jC.x, jC.y, R + 1.0))), (1.0, Vector((jC.x, jC.y, R + 1.0)))], s)
    _key(jet, "rotation_euler", [(0.0, Euler((0, RAD(-6), yaw_c))), (TD - 0.04, Euler((0, RAD(-8), yaw_c))), (TD + 0.04, Euler((0, 0, yaw_c))), (1.0, Euler((0, 0, yaw_c)))], s)
    s._caused = getattr(s, "_caused", set()) | {jet.name}
    gm = _mat("gear grey", "#5E6368", rough=0.4, metal=0.6); tyre = _mat("tyre black", "#151516", rough=0.8)
    for k, (x, y) in enumerate(((5.5, 0), (-0.4, -1.2), (-0.4, 1.2))):
        LK.cyl(f"jet gear leg {k}", (x, y, -R - 0.5), 0.07, 1.0, gm, v=12, parent=jet)
        LK.cyl(f"jet wheel {k}", (x, y, -R - 0.75), 0.25, 0.22, tyre, rot=(RAD(90), 0, 0), v=24, parent=jet)
    for k in range(3):
        q = jB - rt * (0.6 + 1.6 * k) - fh * 1.2
        FX.steam(base=(q.x, q.y, 0.0), w=1.8, h=2.0, dens=14.0, col=(0.85, 0.85, 0.87), seed=1.0 + k, name=f"tyre smoke {k}",
                 keys=[(0.0, 0.0), (s.T(TD - 0.01), 0.0), (s.T(TD + 0.04), 1.0), (s.T(TD + 0.35), 0.5), (s.T(1.0), 0.15)])
    # the ambulance waiting beside him, lights going, a stretcher at its open back
    tyre = _mat("tyre black", "#151516", rough=0.8)
    W, L, H = 1.2, 2.6, 1.45
    ar = s.at(0.8, 6.0)
    ac = ar + rt * (L / 2)
    body = _mat("ambulance white", "#F2F2EE", rough=0.35); cr = _mat("cross red", "#C8281E", rough=0.5)
    amb = LK.box("ambulance body", (ac.x, ac.y, 0.3 + H / 2), (L, W, H), body, bev=0.05); amb.rotation_euler = (0, 0, yaw_c)
    sidep = ac - fh * (W / 2 + 0.006)
    LK.box("ambulance stripe", (sidep.x, sidep.y, 0.75), (L, 0.01, 0.14), cr, bev=0.0).rotation_euler = (0, 0, yaw_c)
    for sz in ((0.5, 0.012, 0.16), (0.16, 0.012, 0.5)):
        LK.box("ambulance cross", (sidep.x, sidep.y, 1.25), sz, cr, bev=0.0).rotation_euler = (0, 0, yaw_c)
    for k, dx in enumerate((-0.85, 0.85)):
        w = ac + rt * dx - fh * (W / 2 - 0.1)
        LK.cyl(f"ambulance wheel {k}", (w.x, w.y, 0.24), 0.24, 0.18, tyre, rot=(RAD(90), 0, yaw_c), v=24)
    for k, (col, sd) in enumerate((((1.0, 0.1, 0.1), -1), ((0.15, 0.3, 1.0), 1))):
        q = ar + rt * 0.2 + fh * sd * (W / 2 - 0.2)
        LK.box(f"ambulance beacon {k}", (q.x, q.y, 0.3 + H + 0.06), (0.12, 0.22, 0.1), _mat(f"beacon {k}", "#FF2020" if k == 0 else "#2850FF", rough=0.3, emit=4.0), bev=0.02).rotation_euler = (0, 0, yaw_c)
        s.glow((q.x, q.y, 0.3 + H + 0.3), power=80.0, col=col, keys=[(i / (25 - 1), (1.0 if (i + k) % 2 else 0.05)) for i in range(25)], r=0.12, name=f"beacon glow {k}")
    st = _E("stretcher", loc=tuple(ar - rt * 0.55)); st.rotation_euler = (0, 0, yaw_c + RAD(90))
    sm = _mat("stretcher frame", "#B8BDC2", rough=0.3, metal=0.8)
    LK.box("stretcher bed", (0, 0, 0.32), (0.45, 0.75, 0.06), _mat("stretcher mattress", "#2E5FA8", rough=0.7), bev=0.02, parent=st)
    for sx in (-1, 1):
        for sy in (-1, 1):
            LK.cyl("stretcher leg", (sx * 0.18, sy * 0.3, 0.15), 0.015, 0.3, sm, v=8, parent=st)
            LK.cyl("stretcher wheel", (sx * 0.18, sy * 0.3, 0.03), 0.03, 0.02, tyre, rot=(0, RAD(90), 0), v=12, parent=st)
    LK.box("stretcher sheet", (0, 0.0, 0.39), (0.42, 0.7, 0.08), _mat("sheet white", "#EDEDE8", rough=0.9), bev=0.03, parent=st)
    # his marshalling wands: he waves the jet in
    wm_ = _mat("wand orange", "#FF7A1A", rough=0.4, emit=3.0)
    arm = s.data.arm          # the jet slams down and he jumps
    for t, dz in ((0.0, 0.0), (TD, 0.0), (TD + 0.06, 0.18), (TD + 0.11, 0.2), (TD + 0.18, 0.0), (TD + 0.21, 0.02), (TD + 0.24, 0.0)):
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        arm.location.z = dz; arm.keyframe_insert("location", index=2, frame=D._F(s.T(t)))
    wands = []
    UP = {"R": (0.25, 0.82, 0.5), "L": (0.25, 0.82, 0.5)}; OUT = (0.25, 0.8, 0.0)
    for sd in ("R", "L"):
        w = _E(f"marshal wand {sd}", loc=tuple(s.hand_point(sd, OUT, 0.0)))
        LK.cyl(f"marshal wand {sd} light", (0, 0, 0.1), 0.018, 0.2, wm_, v=12, parent=w)
        LK.cyl(f"marshal wand {sd} grip", (0, 0, -0.01), 0.02, 0.04, _mat("wand grip", "#1A1C1F", rough=0.5), v=12, parent=w)
        ks = [(0.0, OUT)] + [(0.08 + 0.09 * k, (UP[sd] if (k + (sd == "L")) % 2 == 0 else OUT)) for k in range(4)] + [(0.4, OUT), (TD + 0.05, "out"), (TD + 0.1, "out"), (TD + 0.16, OUT), (TD + 0.22, OUT), (0.75, (0.35, 0.55, -0.5)), (0.86, (0.35, 0.55, -0.5))]
        s.handle(w, ks, side=sd, back=None, both=False, lead=0.6)
        wands.append(w)
    nm = ["landing jet", "jet gear", "jet wheel", "tyre smoke", "terminal", "apron", "taxi line", "ambulance", "stretcher", "beacon", "marshal wand"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", jet), (0.04, "face", "determined"), (0.64, "look", st, 0.8), (0.62, "face", "sad"), (0.88, "look", "lens", 0.9)])
    s.happens("at dusk in Bangkok he waves two glowing marshalling wands and the white jet comes down out of the sky and lands hard behind him in a burst of tyre smoke, while an ambulance waits beside him with its lights flashing and a stretcher at its back",
              _meshes(jet) + [x for w in wands for x in _meshes(w)], 0.05, 0.85, moves=[jet] + wands)
    return s.done()



# ======================================================================================================= shot 3
def shot3():
    """the cockpit, facing a wide windscreen of bright blue sky with a black storm tower dead ahead. Beside him on the
    centre pedestal the round radar screen: he presses its button, the green sweep goes round and round and paints
    NOTHING, while out of the windscreen the storm swells to fill the glass, lightning flickering in it, and the
    cockpit jolts"""
    s = D.Shot(globals(), "cockpit_radar_clear_sky")
    room = s.room(floor="metal_plate_02", wall="painted_plaster_wall", tint="#30353D", w=(-1.6, 2.6), d=(-3.6, 1.4), h=1.55, window=None,
                  sky="day", sun_az=-160, lamp=60.0, trim="#1E2228", floor_tile=0.7)
    s.hero(u=0.22, height=0.34, face_v=0.4, cam_h=1.25, yaw=28)
    by = 1.4
    for o in list(bpy.data.objects):
        if o.name.startswith("room wall back"): bpy.data.objects.remove(o, do_unlink=True)
    wm = FX.ph_mat("painted_plaster_wall", scale=1.2, tint="#30353D", name="cockpit wall", paint=True)
    a1, b1 = wall_pt(s, 0.3, 0.6, by).x, wall_pt(s, 0.62, 0.6, by).x; a2, b2 = wall_pt(s, 0.66, 0.6, by).x, wall_pt(s, 0.97, 0.6, by).x
    back_wall(s, by, [(a1, b1), (a2, b2)], 0.72, 1.32, 1.55, -1.6, 2.6, wm)
    fr = _mat("windscreen frame", "#15181C", rough=0.4, metal=0.4)
    for j, (a, b) in enumerate(((a1, b1), (a2, b2))):
        for n, loc, size in (("l", (a, by - 0.03, 1.02), (0.05, 0.08, 0.6)), ("r", (b, by - 0.03, 1.02), (0.05, 0.08, 0.6)),
                             ("t", ((a + b) / 2, by - 0.03, 1.32), (b - a + 0.05, 0.08, 0.05)), ("b", ((a + b) / 2, by - 0.03, 0.72), (b - a + 0.05, 0.08, 0.05))):
            LK.box(f"windscreen frame {j} {n}", loc, size, fr, bev=0.01)
    # the glareshield and the panel of dials under the glass
    pm = _mat("panel grey", "#2A2E34", rough=0.5)
    LK.box("glareshield", (0.5, by - 0.25, 0.68), (4.2, 0.5, 0.06), _mat("glareshield black", "#111316", rough=0.7), bev=0.02)
    LK.box("main panel", (0.5, by - 0.12, 0.34), (4.2, 0.25, 0.66), pm, bev=0.02)
    for k in range(9):
        x = a1 + 0.05 + (b2 - a1 - 0.1) * k / 8
        LK.box(f"panel display {k}", (x, by - 0.25, 0.48), (0.2, 0.01, 0.16), _mat("display glow", "#1E5A8A", rough=0.3, emit=1.2), bev=0.005)
    # out of the glass: a clear blue sky, and ahead the black storm tower that grows to fill it
    tc = Vector(((a1 + b2) / 2 + 1.0, by + 38.0, -4.0))
    FX.smoke_column(base=tuple(tc), w=16.0, h=22.0, lean=(0.0, 0.0), col=(0.16, 0.17, 0.2), dens=2.5, seed=4.0, rise=0.6, name="storm tower",
                    keys=[(0.0, 0.35), (s.T(0.2), 0.35), (s.T(0.9), 1.0), (s.T(1.0), 1.0)])
    tower = _E("storm tower centre", loc=tuple(tc + Vector((0, 0, 9.0))))
    for k, t in enumerate((0.45, 0.62, 0.78)):
        s.flash(((a1 + b2) / 2 + 2.0 * k - 1.5, by + 20.0, 4.0), t, power=30000.0, col=(0.85, 0.9, 1.0), dur=0.25, r=3.0, name=f"lightning {k}")
    # the pedestal beside him: the radar screen, close at his right hand
    hp = Vector(s.hand_point("R", (0.45, 0.85, -0.3), 0.0))
    ped = Vector((hp.x + 0.12, hp.y + 0.2, 0))
    LK.box("centre pedestal", (ped.x, ped.y, (hp.z - 0.06) / 2), (0.36, 0.36, hp.z - 0.06), pm, bev=0.02)
    scr = _E("radar screen", loc=(hp.x + 0.05, hp.y + 0.09, hp.z + 0.08)); scr.rotation_euler = (RAD(70), 0, math.atan2(s.rt.y, s.rt.x) + RAD(-12))
    LK.box("radar screen housing", (0, 0, -0.02), (0.36, 0.36, 0.05), _mat("radar housing", "#16181C", rough=0.4), bev=0.02, parent=scr)
    LK.cyl("radar screen face", (0, 0, 0.007), 0.15, 0.004, _mat("radar black", "#04140A", rough=0.3, emit=0.6), v=48, parent=scr)
    gr = _mat("radar ring", "#2BD66A", rough=0.3, emit=3.0)
    for k, r in enumerate((0.05, 0.1, 0.145)):
        for j in range(24):
            a = math.radians(15 * j)          # 24 steps round the circle
            LK.box(f"radar ring {k} {j}", (r * math.cos(a), r * math.sin(a), 0.011), (0.006, 0.006, 0.002), gr, bev=0.0, parent=scr)
    sw = _E("radar sweep", parent=scr, loc=(0, 0, 0.012))
    LK.box("radar sweep line", (0.072, 0, 0), (0.145, 0.008, 0.002), _mat("sweep green", "#5CFF8E", rough=0.3, emit=6.0), bev=0.0, parent=sw)
    LK.box("radar sweep trail", (0.072, -0.02, -0.0005), (0.14, 0.035, 0.001), _mat("sweep trail", "#1E8A44", rough=0.3, emit=2.0), bev=0.0, parent=sw)
    _lin_keys(sw, "rotation_euler", lambda t: Euler((0, 0, -2.4 * max(0.0, t - s.T(0.16)))), s, step=1)
    s._caused = getattr(s, "_caused", set()) | {sw.name}
    t_ = LK.text("radar no weather", "NO WEATHER", (0, -0.06, 0.02), 0.05, (0, 0, 0), _mat("radar word", "#FFFFFF", rough=0.3, emit=6.0), extrude=0.0005, parent=scr)
    s.appear(t_, 0.0, show=False); s.appear(t_, 0.42)
    smg = LK.cyl("radar smudge", (0, 0, 0.016), 0.15, 0.002, _mat("smudge grey", "#6F7378", rough=0.9), v=48, parent=scr)
    _key(smg, "scale", [(0.0, Vector((1, 1, 1))), (0.12, Vector((1, 1, 1))), (0.24, Vector((0.7, 0.7, 1))), (0.34, Vector((0.35, 0.35, 1))), (0.4, Vector((0.01, 0.01, 1))), (1.0, Vector((0.01, 0.01, 1)))], s)
    s._caused = getattr(s, "_caused", set()) | {smg.name, t_.name}
    s.sc.frame_set(1); bpy.context.view_layer.update()
    MW = scr.matrix_world.copy()
    P = lambda x, y: MW @ Vector((x * 0.055, y * 0.045, 0.05))
    c0 = Vector((ped.x + 0.12, ped.y + 0.1, hp.z - 0.06))
    mug = _E("coffee cup", loc=tuple(c0))
    LK.cyl("coffee cup body", (0, 0, 0.045), 0.035, 0.09, _mat("cup white", "#F0EEE8", rough=0.4), v=16, parent=mug)
    LK.cyl("coffee in cup", (0, 0, 0.087), 0.031, 0.004, _mat("coffee brown", "#3B2414", rough=0.2), v=16, parent=mug)
    _key(mug, "location", [(0.0, c0), (0.8, c0), (0.86, c0 + Vector((0.02, 0.0, 0.3))), (0.92, c0 + Vector((0.05, 0.02, 0.34))), (0.98, c0 + Vector((0.07, 0.03, 0.0))), (1.0, c0 + Vector((0.07, 0.03, 0.0)))], s)
    _key(mug, "rotation_euler", [(0.0, Euler((0, 0, 0))), (0.8, Euler((0, 0, 0))), (0.92, Euler((RAD(70), RAD(30), 0))), (0.98, Euler((RAD(90), 0, RAD(20)))), (1.0, Euler((RAD(90), 0, RAD(20))))], s)
    s._caused = getattr(s, "_caused", set()) | {mug.name}
    SIDE = (0.35, 0.55, -0.5)
    cloth = _E("wiping cloth", loc=tuple(s.hand_point("R", SIDE, 0.0)))
    LK.box("wiping cloth pad", (0, 0, 0.012), (0.1, 0.08, 0.024), _mat("cloth yellow", "#E8C23A", rough=0.95), bev=0.008, parent=cloth)
    arm = s.data.arm          # the jet jolts and throws him up
    for t, dz in ((0.0, 0.0), (0.8, 0.0), (0.86, 0.16), (0.91, 0.18), (0.97, 0.0), (1.0, 0.0)):
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        arm.location.z = dz; arm.keyframe_insert("location", index=2, frame=D._F(s.T(t)))
    s.handle(cloth, [(0.0, SIDE), (0.08, SIDE), (0.18, P(-0.6, 0.2)), (0.26, P(0.45, 0.1)), (0.34, P(-0.8, -0.4)), (0.42, P(0.5, -0.5)),
                     (0.56, SIDE), (0.8, SIDE), (0.86, SIDE), (0.91, SIDE), (0.97, SIDE), (1.0, SIDE)], side="R", back=None, under=0.0, both=False, lead=0.8)
    s.shake(0.82, amp=0.04, dur=0.7)
    nm = ["room", "windscreen", "glareshield", "main panel", "panel display", "storm tower", "centre pedestal", "radar", "lightning", "wiping cloth", "coffee"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", scr), (0.04, "face", "determined"), (0.3, "look", tower), (0.32, "face", "worried"), (0.55, "look", scr), (0.62, "look", tower),
           (0.64, "face", "alarmed"), (0.9, "look", "lens"), (0.91, "face", "worried")])
    s.happens("in the cockpit he wipes the fogged radar screen clean with a yellow cloth and it reads NO WEATHER, the green sweep going round an empty screen, while out of the windscreen a black storm tower swells to fill the glass with lightning in it",
              _meshes(cloth) + [smg], 0.08, 0.5, moves=[cloth])
    return s.done()


# ======================================================================================================= shot 4
def billow(name, r=1.0, n=26):
    """one rolling wave of cloud: puffs along a curl in the root's X-Z plane (it rolls about its Y)"""
    root = _E(name); m = puff_mat("billow cloud", "#FFFFFF", "#B9C3CE", scale=2.5, bump=0.5); rnd = random.Random(len(name) * 7 + n)
    for k in range(n):
        u = k / (n - 1); a = 1.5 * math.pi * u; rr = r * (0.25 + 0.75 * u)
        for j in range(2):
            o = Vector((rnd.uniform(-0.06, 0.06), rnd.uniform(-0.12, 0.12), rnd.uniform(-0.06, 0.06))) * r
            LK.sph(f"{name} puff {k} {j}", (rr * math.cos(a) + o.x, o.y, rr * math.sin(a) + o.z), r * (0.14 + 0.18 * u) * rnd.uniform(0.75, 1.15), m, seg=18, ring=10, parent=root).visible_shadow = False
    return root


def shot4():
    """on a snowy summit above a sea of clouds, under a dark blue sky: two rivers of wind stream past overhead, a fast
    one high and a slow one under it. He opens the red burner valve beside him: the air shimmers orange, the fast river
    races, and where it rubs on the slow one the sky tears into giant rolling waves of cloud that curl over and over;
    a small white jet flying through them is thrown about"""
    s = D.Shot(globals(), "jet_stream_summit_above_clouds")
    s.sky("noon", sun_az=-40)
    s.hero(u=0.24, height=0.27, face_v=0.32, cam_h=0.6, yaw=24)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); yaw_c = math.atan2(rt.y, rt.x)
    rz = lambda x, y: 0.05 * FX.fbm(x * 0.6, y * 0.6, 4) - 0.02 * max(0.0, (Vector((x, y, 0)) - Vector((0, 0, 0))).length - 2.0) ** 2
    s.ground("snow", area=(-6, 6, -4, 6), zfn=rz, step=0.15)
    cw = _mat("cloud sea", "#FFFFFF", rough=0.95)
    rnd = random.Random(5)
    for k in range(40):
        q = s.at(rnd.uniform(-0.6, 1.6), rnd.uniform(8.0, 70.0)); LK.sph(f"cloud sea {k}", (q.x, q.y, -2.5 - rnd.uniform(0, 1.0)), 1.0, cw, scale=(rnd.uniform(4, 8), rnd.uniform(3, 6), rnd.uniform(1.0, 1.8)), seg=20, ring=10).visible_shadow = False
    # the two rivers of wind: streaks
    fast = _mat("fast wind", "#FF5A1F", rough=0.5, emit=4.0); slow = _mat("slow wind", "#BFDDF5", rough=0.5, emit=0.8)
    D0 = 9.0; zf, zs = 4.2, 2.2
    streaks = []
    for k in range(26):
        hi = k < 14; dep = D0 + rnd.uniform(-2.5, 3.0); z = (zf if hi else zs) + rnd.uniform(-0.45, 0.45)
        o = _E(f"wind streak {k}"); L_ = rnd.uniform(2.5, 4.5) if hi else rnd.uniform(0.6, 1.2)
        LK.cyl(f"wind streak bar {k}", (0, 0, 0), 0.07 if hi else 0.03, L_, fast if hi else slow, rot=(0, RAD(90), 0), v=10, parent=o)
        o.rotation_euler = (0, 0, yaw_c)
        span = 40.0; x0 = rnd.uniform(-span / 2, span / 2)
        base = s.at(0.5, dep) ; base.z = z
        def fn(t, x0=x0, hi=hi, base=base):
            v = (2.0 + 9.0 * min(1.0, max(0.0, (t - s.T(0.25)) / 1.0))) if hi else 1.2
            x = (x0 + v * t + span / 2) % span - span / 2
            return base + rt * x
        _lin_keys(o, "location", fn, s, step=1); streaks.append(o); s._caused = getattr(s, "_caused", set()) | {o.name}
    # the heat gun in his hand: he aims it at the sky and the high wind heats and races
    AIM = (0.35, 0.8, 0.3); LOW = (0.3, 0.75, -0.45)
    arm = s.data.arm          # the billow's gust knocks him off his feet for a beat
    for t, dz in ((0.0, 0.0), (0.55, 0.0), (0.6, 0.15), (0.65, 0.17), (0.71, 0.0), (0.74, 0.02), (0.77, 0.0), (1.0, 0.0)):
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        arm.location.z = dz; arm.keyframe_insert("location", index=2, frame=D._F(s.T(t)))
    gun = _E("heat gun", loc=tuple(s.hand_point("R", LOW, 0.0)))
    gm = _mat("heat gun body", "#D9531E", rough=0.4)
    LK.box("heat gun grip", (0, 0, 0.0), (0.045, 0.06, 0.12), _mat("heat gun grip", "#26282C", rough=0.6), bev=0.01, parent=gun)
    LK.box("heat gun body", (0, 0.02, 0.1), (0.08, 0.1, 0.12), gm, bev=0.015, parent=gun)
    LK.cyl("heat gun nozzle", (0, 0.03, 0.22), 0.03, 0.14, _mat("nozzle steel", "#8E949A", rough=0.3, metal=0.8), v=20, parent=gun)
    hot = LK.cyl("heat gun glow", (0, 0.03, 0.29), 0.022, 0.01, _mat("nozzle hot", "#FF7A1A", rough=0.4, emit=12.0), v=16, parent=gun)
    blast = LK.sph("heat gun blast", (0, 0.03, 0.5), 0.045, _mat("heat blast", "#FF6A1A", rough=0.5, emit=8.0), scale=(1, 1, 3.5), seg=16, ring=8, parent=gun)
    _key(blast, "scale", [(0.0, Vector((0.01, 0.01, 0.01))), (0.16, Vector((0.01, 0.01, 0.01))), (0.22, Vector((1, 1, 3.5))), (0.5, Vector((1.1, 1.1, 3.8))), (0.54, Vector((0.01, 0.01, 0.01))), (1.0, Vector((0.01, 0.01, 0.01)))], s)
    s._caused = getattr(s, "_caused", set()) | {blast.name}
    hk = [(0.0, LOW), (0.06, LOW), (0.16, AIM), (0.5, AIM)] + [(t, LOW) for t in (0.56, 0.6, 0.65, 0.71, 0.74, 0.77, 1.0)]
    s.handle(gun, hk, side="R", back=None, under=0.0, both=False, lead=0.8)
    # the billows: where the fast river rubs on the slow one the sky rolls into waves
    bills = []
    for k in range(5):
        b = billow(f"sky billow {k}", r=1.5)
        q = s.at(0.32 + 0.2 * k, D0 + 1.0); q.z = (zf + zs) / 2
        b.location = q; bills.append(b)
        t0 = 0.3 + 0.05 * k
        def rot(t, k=k, t0=t0):
            x = max(0.0, t - s.T(t0)); return Euler((0, 2.6 * x + 0.4 * k, yaw_c + math.pi / 2 - math.pi / 2), 'XYZ')
        b.rotation_mode = 'ZYX'
        _lin_keys(b, "rotation_euler", lambda t, k=k, t0=t0: Euler((0, -2.6 * max(0.0, t - s.T(t0)) - 0.4 * k, yaw_c), 'ZYX'), s, step=1)
        _key(b, "scale", [(0.0, Vector((0.01, 0.01, 0.01))), (t0, Vector((0.01, 0.01, 0.01))), (t0 + 0.22, Vector((1.3, 1.3, 1.3))), (1.0, Vector((1.5, 1.5, 1.5)))], s)
        s._caused = getattr(s, "_caused", set()) | {b.name}
    bm_ = bpy.data.materials.get("billow cloud")
    if bm_:
        pb_ = bm_.node_tree.nodes.get("Principled BSDF")
        for k_, v_ in (("Alpha", 0.55),):
            if k_ in pb_.inputs: pb_.inputs[k_].default_value = v_
    # the small jet thrown about in them
    jet = airliner("small jet", L=16.0, R=1.0); jet.scale = (0.12, 0.12, 0.12)
    j0 = s.at(-0.1, D0 - 2.0); j0.z = (zf + zs) / 2 + 0.2
    def jfly(t):
        x = t / max(1e-6, s.DUR); return j0 + rt * (8.0 * x) + Vector((0, 0, 0.5 * math.sin(9 * t) * max(0.0, x - 0.45) * 2))
    def jrot(t):
        x = t / max(1e-6, s.DUR); a = max(0.0, x - 0.45) * 2
        return Euler((RAD(40) * a * math.sin(7 * t), RAD(25) * a * math.sin(5 * t + 1), yaw_c + RAD(10) * a * math.sin(3 * t)))
    _lin_keys(jet, "location", jfly, s); _lin_keys(jet, "rotation_euler", jrot, s)
    s._caused = getattr(s, "_caused", set()) | {jet.name}
    s.shake(0.55, amp=0.02, dur=0.6)
    nm = ["wind streak", "cloud sea", "sky billow", "small jet", "ground", "snow"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", streaks[0]), (0.04, "face", "determined"), (0.42, "look", bills[2]), (0.44, "face", "surprised"),
           (0.6, "face", "alarmed"), (0.62, "look", jet, 0.8), (0.88, "look", "lens", 0.9), (0.91, "face", "worried")])
    s.happens("on a snowy summit above the clouds he aims a glowing heat gun at the sky: the hot red high wind races over the slow pale blue wind below and the sky tears into giant rolling waves of cloud that toss a white jet about and knock him off his feet",
              _meshes(gun) + [x for b in bills for x in _meshes(b)] + _meshes(jet), 0.16, 0.95, moves=[gun] + bills + [jet])
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a night airport gate: a big window on the lit jet outside, a row of gate seats, and beside him a tall white board
    headed SEVERE CLEAR-AIR TURBULENCE, NORTH ATLANTIC, HOURS A YEAR. He pulls its lever: the 1979 bar slides out to
    17.7; he pulls again and the 2020 bar runs on far past it to 27.4, and +55% lights up"""
    s = D.Shot(globals(), "airport_gate_night_board")
    room = s.room(floor="laminate_floor_02", wall="concrete_wall_008", tint="#7C828A", w=(-1.8, 3.0), d=(-3.6, 2.2), h=1.9, window=(-1.2, 1.2),
                  sky="night", sun_az=-60, lamp=90.0, trim="#3A3F46", floor_tile=0.8)
    s.hero(u=0.14, height=0.27, face_v=0.42, cam_h=0.85, yaw=30)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); yaw_c = math.atan2(rt.y, rt.x)
    # outside: the lit jet at the stand
    jet = airliner("gate jet", L=16.0, R=1.0); jc = s.at(0.3, 14.0); jet.location = (jc.x, jc.y, 2.0); jet.rotation_euler = (0, 0, yaw_c + math.pi)
    for k in range(12):
        q = Vector((jc.x, jc.y, 0)) - rt * (-5.5 + 0.9 * k) - fh * 1.02
        LK.box(f"gate jet lit window {k}", (q.x, q.y, 2.32), (0.18, 0.02, 0.2), _mat("lit window", "#FFE3A0", rough=0.3, emit=5.0), bev=0.01).rotation_euler = (0, 0, yaw_c)
    for k in range(3):
        q = s.at(0.1 + 0.3 * k, 22.0); s.glow((q.x, q.y, 4.0), power=900.0, col=(1.0, 0.8, 0.5), r=0.6, name=f"apron flood {k}")
    # gate seats along the window
    seatm = _mat("gate seat blue", "#2F4E86", rough=0.5)
    for k in range(4):
        q = s.at(-0.05 + 0.13 * k, 3.4)
        st = seat(f"gate seat {k}", q, seatm, yaw=yaw_c - math.atan2(1, 0) + math.pi / 2 - math.pi / 2)
    # two tall bars standing on the floor beside him: 1979 already up; he hauls the 2020 bar's cap up by hand
    UPP = (0.35, 0.85, 0.5)
    top = Vector(s.hand_point("R", UPP, 0.0)); H1 = top.z; H0 = H1 * 17.7 / 27.4
    low = Vector((top.x, top.y, H0))
    amber = _mat("bar amber", "#E8A21C", rough=0.4, emit=0.3); red = _mat("bar red", "#D2452E", rough=0.4, emit=0.3)
    ink = _mat("board ink", "#16181B", rough=0.5); W = 0.16
    col = Vector((top.x, top.y, 0)) + rt * (W / 2 + 0.05)
    b79 = col + rt * 0.3 + fh * 0.05
    LK.box("bar 1979", (b79.x, b79.y, H0 / 2), (W, W, H0), amber, bev=0.01).rotation_euler = (0, 0, yaw_c)
    piv = _E("bar 2020 pivot", loc=(col.x, col.y, 0)); piv.rotation_euler = (0, 0, yaw_c)
    LK.box("bar 2020", (0, 0, 0.5), (W, W, 1.0), red, bev=0.005, parent=piv)
    lab = _mat("bar label white", "#FFFFFF", rough=0.5, emit=0.6)
    for yr, q in (("1979", b79), ("2020", col)):
        f_ = q - fh * (W / 2 + 0.004)
        LK.text(f"bar year {yr}", yr, (f_.x, f_.y, 0.05), 0.05, (RAD(90), 0, yaw_c), lab, extrude=0.001)
    f_ = b79 - fh * (W / 2 + 0.004)
    LK.text("bar value 1979", "17.7", (f_.x, f_.y, H0 - 0.08), 0.05, (RAD(90), 0, yaw_c), lab, extrude=0.001)
    f2 = col - fh * (W / 2 + 0.004)
    v20 = LK.text("bar value 2020", "27.4", (f2.x, f2.y, H1 - 0.08), 0.05, (RAD(90), 0, yaw_c), lab, extrude=0.001)
    s.appear(v20, 0.0, show=False); s.appear(v20, 0.6)
    cap = _E("bar 2020 cap", loc=tuple(low))
    LK.box("bar 2020 cap plate", (W / 2 + 0.05, 0, 0.015), (W + 0.03, W + 0.03, 0.03), _mat("cap steel", "#9AA1A8", rough=0.3, metal=0.8), bev=0.008, parent=cap)
    LK.box("bar 2020 cap handle", (0.0, 0, 0.03), (0.07, 0.04, 0.03), _mat("cap grip", "#1A1C1F", rough=0.5), bev=0.008, parent=cap)
    cap.rotation_euler = (0, 0, yaw_c)
    s.handle(cap, [(0.1, low), (0.2, low), (0.36, low + Vector((0, 0, (H1 - H0) * 0.45))), (0.42, low + Vector((0, 0, (H1 - H0) * 0.5))),
                   (0.6, Vector((top.x, top.y, H1))), (0.7, Vector((top.x, top.y, H1)))], side="R", back=0.7, under=-0.03, both=False, lead=0.9)
    def bar_h(t):
        s.sc.frame_set(D._F(t)); bpy.context.view_layer.update()
        return Vector((1.0, 1.0, max(0.01, cap.matrix_world.translation.z)))
    _lin_keys(piv, "scale", bar_h, s, step=1)
    s._caused = getattr(s, "_caused", set()) | {piv.name}
    # the sign behind the bars, and +55% when the bar is up
    bc = Vector((top.x, top.y, 0)) + rt * 0.2 + fh * 1.1
    board = _E("turbulence board", loc=(bc.x, bc.y, 1.25)); board.rotation_euler = (0, 0, yaw_c)
    LK.box("turbulence board panel", (0, 0, 0), (1.2, 0.05, 0.5), _mat("board white", "#F1EFE8", rough=0.5), bev=0.02, parent=board)
    def T(nm, body, x, z, size, m=ink, align='CENTER'):
        return LK.text(nm, body, (x, -0.03, z), size, (RAD(90), 0, 0), m, extrude=0.002, parent=board, align=align)
    T("board title", "SEVERE CLEAR-AIR BUMPS", 0.0, 0.1, 0.08)
    T("board sub", "NORTH ATLANTIC, HOURS A YEAR", 0.0, -0.02, 0.055, _mat("board grey ink", "#5A5F66", rough=0.5))
    tg = col - fh * (W / 2 + 0.03)
    up = K.text("bar up 55", "+55%", (tg.x, tg.y, H0 + 0.06), 0.09, (RAD(90), 0, yaw_c), _mat("up red", "#E0281E", rough=0.4, emit=2.5), extrude=0.003)
    s.sc.frame_set(1); bpy.context.view_layer.update()
    up.parent = cap; up.matrix_parent_inverse = cap.matrix_world.inverted()
    s.appear(up, 0.0, show=False); s.appear(up, 0.24)
    arm = s.data.arm          # he heaves: up on his toes as the bar goes up
    for t, dz in ((0.0, 0.0), (0.42, 0.0), (0.52, 0.1), (0.6, 0.16), (0.68, 0.0), (1.0, 0.0)):
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        arm.location.z = dz; arm.keyframe_insert("location", index=2, frame=D._F(s.T(t)))
    nm = ["turbulence board", "board", "bar ", "gate seat", "gate jet", "room", "cabin seat"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", cap), (0.04, "face", "determined"), (0.62, "look", up, 0.8), (0.64, "face", "surprised"), (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.happens("at a night airport gate he hauls the cap of the red 2020 bar up with his own hand until it towers over the amber 1979 bar, and +55% lights up on the sign behind",
              _meshes(cap) + _meshes(piv) + [up], 0.2, 0.7, moves=[cap])
    s.grips = tuple(s.grips) + ("bar 2020 cap plate",)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
