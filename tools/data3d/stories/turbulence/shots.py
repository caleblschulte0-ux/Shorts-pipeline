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
    s.hero(u=0.24, height=0.36, face_v=0.5, cam_h=0.85, yaw=26)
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
    # the cart beside him, his coffee pot on it; what is loose in the cabin
    hp = Vector(s.hand_point("R", (0.45, 0.95, -0.35), 0.0))
    cm = _mat("cart steel", "#B9BEC4", rough=0.3, metal=0.7)
    cart = LK.box("galley cart", (hp.x + 0.1, hp.y + 0.12, (hp.z - 0.03) / 2), (0.26, 0.4, hp.z - 0.03), cm, bev=0.015)
    LK.box("galley cart stripe", (hp.x + 0.1, hp.y + 0.12 - 0.205, (hp.z - 0.03) * 0.62), (0.22, 0.01, 0.04), _mat("cart red", "#B5302A", rough=0.5), bev=0.002)
    pot = _E("coffee pot", loc=(hp.x, hp.y, hp.z))
    LK.cyl("coffee pot body", (0, 0, 0.06), 0.045, 0.12, _mat("pot steel", "#C9CDD2", rough=0.2, metal=0.9), v=24, parent=pot)
    LK.cyl("coffee pot lid", (0, 0, 0.125), 0.03, 0.02, _mat("pot black", "#1E2022", rough=0.4), v=16, parent=pot)
    LK.box("coffee pot handle", (-0.055, 0, 0.07), (0.015, 0.02, 0.08), _mat("pot black", "#1E2022", rough=0.4), bev=0.004, parent=pot)
    s.handle(pot, [(0.0, Vector(pot.location)), (0.22, (0.75, 0.6, -0.2)), (0.49, (0.75, 0.6, -0.2))], side="R", back=1.3, both=False, lead=0.6)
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
    s.sc.frame_set(D._F(s.T(T0))); bpy.context.view_layer.update(); pp = Vector(pot.matrix_world.translation)
    for j, o in enumerate(loose):
        o0 = Vector(o.location); up = Vector((o0.x + rnd.uniform(-0.15, 0.15), o0.y - rnd.uniform(0.15, 0.3), 1.0 + rnd.uniform(-0.04, 0.1)))
        hang = up + Vector((rnd.uniform(-0.06, 0.06), -0.05, 0.04))
        end = Vector((o0.x + rnd.uniform(-0.2, 0.2), o0.y - rnd.uniform(0.35, 0.6), 0.02))
        r1 = (rnd.uniform(-120, 120), rnd.uniform(-120, 120), rnd.uniform(-60, 60))
        s.move(o, [(0.0, tuple(o0), None), (T0, tuple(o0), None), (T0 + 0.07, tuple(up), r1), (T0 + 0.24, tuple(hang), (r1[0] + 70, r1[1] - 50, r1[2] + 30))], ease=True, by="slide")
        s.fall(o, hang, end, T0 + 0.24, T0 + 0.34, spin=(rnd.uniform(-200, 200), rnd.uniform(-200, 200), 40), bounce=0.03)
    up = pp + Vector((0.15, -0.1, 0.4)); hang = up + Vector((0.05, -0.05, 0.03))
    for t, q, r in ((T0, pp, (0, 0, 0)), (T0 + 0.07, up, (70, -40, 20)), (T0 + 0.24, hang, (130, -80, 40))):
        pot.location = q; pot.keyframe_insert("location", frame=D._F(s.T(t)))
        pot.rotation_euler = Euler([RAD(v) for v in r]); pot.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    pot.rotation_euler = (0, 0, 0); pot.keyframe_insert("rotation_euler", frame=1)
    s.fall(pot, hang, Vector((pp.x + 0.25, pp.y - 0.4, 0.06)), T0 + 0.24, T0 + 0.34, spin=(160, 90, 30), bounce=0.03)
    loose.append(pot)
    for j, h in enumerate(lids):
        _key(h, "rotation_euler", [(0.0, Euler((0, 0, 0))), (T0 + 0.03, Euler((0, 0, 0))), (T0 + 0.08, Euler((RAD(-100), 0, 0))), (T0 + 0.12, Euler((RAD(-88), 0, 0))), (1.0, Euler((RAD(-92), 0, 0)))], s)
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
    nm = ["flying", "cabin seat", "overhead bins", "bin lid", "service panel", "galley cart", "room floor", "room wall", "window", "cloud deck", "oxygen mask", "coffee pot"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", pot), (0.04, "face", "pleased"), (0.3, "look", seats[1]), (T0 + 0.01, "face", "alarmed"), (T0 + 0.02, "look", loose[2]),
           (0.72, "step", (0.07, -0.16), 0.9), (0.85, "look", "lens"), (0.87, "face", "worried")])
    s.happens("in a bright airliner cabin in a clear blue sky he is holding the coffee pot when the jet drops: cups, a handbag, a pillow, a shoe and cans fly up to the ceiling and crash down, the overhead bins burst open and the yellow oxygen masks fall",
              [x for o in loose for x in _meshes(o)] + [x for m in masks for x in _meshes(m)], T0, 0.9, moves=loose + masks)
    return s.done()


SHOTS = {1: shot1}
