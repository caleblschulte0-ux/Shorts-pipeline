"""why hurricanes now blow up overnight (Hurricane Melissa, October 2025: a dropsonde from a NOAA Hurricane Hunter plane
measured a 252 mph gust, the strongest ever caught that way, and the turbulence tossed the P-3 around like a toy; on 28
October it struck southwest Jamaica at 185 mph, the strongest storm ever to hit the island, and took the roof off almost
every house in Black River; days before it had been a weak storm, then it gained at least 58 mph in a single day; the
Caribbean was warm far below the surface, so the slow storm kept churning up warm water and feeding itself; a 2023
study found Atlantic storms blow up that fast nearly three times as often as in the 1970s): a daily-pipeline GROUNDED
explainer staged with store/director.py. The storm is a grey spiral of cloud with a clear eye. Five built places, one
locked lens each, five different events: in the grey cabin of the hurricane plane he presses the launch button, the
sensor drops down its tube, the big wind dial on the wall whips round to its record and the cabin lurches, throwing the
crew's things off the console; on the Jamaican shore under a black sky the palms bend flat in driving rain and the tin
roofs tear off the houses and fly at him; on a sunny sea he turns up an hourglass on the end of a pier and a small
swirl of cloud out on the water spins up into a towering storm before the sand runs out; at night on a dock he lowers a
long thermometer into the glowing sea, its red shoots up, and steam pours off the hot water into the storm above; on
the roofless street the next morning he hauls the warning flags up the pole while out at sea one storm becomes three."""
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


# ------------------------------------------------------------------------------------------------------ the storm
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


def storm(name, centre, r, h, mat=None, seed=0):
    """a hurricane: a domed disc of spiral cloud radius r, h tall at its eyewall, its eye a clear hole down the middle.
    Returns the root (scale it to grow it, turn it about Z to spin it)"""
    root = _E(name, loc=tuple(centre)); m = mat or cloud_mat()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=24, radius=1.0, location=(0, 0, 0))
    o = bpy.context.active_object; o.name = name + " cloud"
    for v in o.data.vertices:
        rr = math.hypot(v.co.x, v.co.y)
        z = max(0.0, v.co.z)
        bump = 0.18 * math.exp(-((rr - 0.22) / 0.12) ** 2)                 # the tall eyewall
        v.co.z = z * 0.35 + bump if v.co.z >= 0 else v.co.z * 0.06
    o.data.materials.append(m); bpy.ops.object.shade_smooth()
    o.parent = root; o.scale = (r, r, h / 0.53)
    o.visible_shadow = False
    return root


# ------------------------------------------------------------------------------------------------------ the shore
def palm(name, base, h=2.4, lean=8.0, seed=0):
    """a coconut palm: a ringed, gently curved trunk of five segments, each hinged on the one below (turn the hinges to
    bend it in the wind), and a crown of drooping fronds. Returns (root, hinges, fronds)"""
    rnd = random.Random(seed)
    bark = _mat("palm bark", "#7A6A58", rough=0.9); leaf = _mat("palm frond", "#3E6B2E", rough=0.7); nut = _mat("coconut", "#5A4630", rough=0.6)
    root = _E(name, loc=tuple(base)); seg = h / 5; hinges = []; parent = root
    for k in range(5):
        hg = _E(f"{name} hinge {k}", parent=parent, loc=(0, 0, 0 if k == 0 else seg)); hg.rotation_euler = (0, RAD(lean / 5), 0)
        r0 = 0.11 - 0.012 * k
        LK.capsule(f"{name} trunk {k}", (0, 0, 0), (0, 0, seg * 1.02), r0, bark, parent=hg, seg=12)
        for j in range(2): LK.cyl(f"{name} ring {k}{j}", (0, 0, seg * (0.3 + 0.4 * j)), r0 + 0.012, 0.025, bark, parent=hg, v=12)
        hinges.append(hg); parent = hg
    crown = _E(f"{name} crown", parent=parent, loc=(0, 0, seg)); fronds = []
    for j in range(8):
        a = 2 * math.pi * j / 8 + rnd.uniform(-0.2, 0.2)
        fp = _E(f"{name} frond pivot {j}", parent=crown); fp.rotation_euler = (0, 0, a)
        f = LK.sph(f"{name} frond {j}", (0.55, 0, -0.12), 0.6, leaf, scale=(1.0, 0.2, 0.04), parent=fp, seg=16, ring=8)
        f.rotation_euler = (RAD(rnd.uniform(-8, 8)), RAD(28 + rnd.uniform(-8, 8)), 0)
        fronds.append(fp)
    for j in range(3): LK.sph(f"{name} coconut {j}", (0.08 * math.cos(2.1 * j), 0.08 * math.sin(2.1 * j), -0.08), 0.06, nut, parent=crown, seg=12, ring=8)
    return root, hinges, fronds


def bend(s, hinges, fronds, t0, t1, deg=38.0, axis=1, sign=-1.0, gust=6.0, seed=0):
    """the wind bends the palm: its hinges lean over between t0 and t1 and it whips in the gusts"""
    rnd = random.Random(seed); ph = rnd.uniform(0, 6)
    for k, hg in enumerate(hinges):
        r0 = Vector(hg.rotation_euler)
        def fn(t, k=k, r0=r0):
            x = max(0.0, min(1.0, (t - s.T(t0)) / max(1e-6, s.T(t1) - s.T(t0))))
            w = (3 * x * x - 2 * x ** 3) * deg / 5 + (0.5 + x) * gust / 5 * math.sin(7.0 * t + ph + 0.4 * k) * (0.3 + 0.7 * x)
            e = Vector(r0); e[axis] += sign * RAD(w); return Euler(e)
        _lin_keys(hg, "rotation_euler", fn, s, step=2)
    for j, fp in enumerate(fronds):
        r0 = Vector(fp.rotation_euler)
        def fn(t, j=j, r0=r0):
            x = max(0.0, min(1.0, (t - s.T(t0)) / max(1e-6, s.T(t1) - s.T(t0))))
            e = Vector(r0); e[0] += RAD((4 + 14 * x) * math.sin(11.0 * t + j)); return Euler(e)
        _lin_keys(fp, "rotation_euler", fn, s, step=2)


def rain_mat(name="rain", dens=0.6, alpha=0.75):
    """driving rain: thin bright streaks on a clear sheet (a stretched noise, thresholded)"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Ln = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.name = "rain fall"
    mp.inputs["Scale"].default_value = (60.0, 1.0, 1.2)
    Ln.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 1.0
    Ln.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    E[0].position = dens; E[0].color = (0, 0, 0, 1); E[1].position = dens + 0.06; E[1].color = (alpha, alpha, alpha, 1)
    Ln.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.75, 0.8, 0.85, 1); em.inputs["Strength"].default_value = 0.9
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    Ln.new(ramp.outputs["Color"], mx.inputs[0]); Ln.new(tr.outputs[0], mx.inputs[1]); Ln.new(em.outputs[0], mx.inputs[2])
    Ln.new(mx.outputs[0], out.inputs["Surface"])
    for f in (1, FX._nf() + 1):
        t = (f - 1) / D.FPS
        mp.inputs["Location"].default_value = (0.9 * t, 0.0, 9.0 * t); mp.inputs["Location"].keyframe_insert("default_value", frame=f)
    FX._linear(nt, "nodes")
    return m


def rain_sheet(s, name, depth, w=30.0, h=8.0, tilt=14.0):
    """a sheet of rain standing across the view `depth` metres out, leaning with the wind"""
    p = s.at(0.5, depth); o = LK.box(name, (p.x, p.y, h / 2 - 0.3), (w, 0.01, h), rain_mat(), bev=0.0)
    o.rotation_euler = (0, RAD(tilt), math.atan2(s.rt.y, s.rt.x)); o.visible_shadow = False
    return o


def shack(name, p, yaw, w=1.4, d=1.2, h=0.9, wall="#E8C77A", seed=0, roof=True):
    """a Jamaican seaside house: plastered block walls in a bright paint, a door and shuttered windows, under a sheet of
    zinc roofing on a low pitch. Returns (root, roof sheet or None)"""
    root = _E(name, loc=tuple(p)); root.rotation_euler = (0, 0, yaw)
    wm = FX.ph_mat("painted_plaster_wall", scale=0.8, tint=wall, name=f"shack wall {wall}", paint=True)
    dark = _mat("shack opening", "#2A2420", rough=0.8); shut = _mat("shutter teal", "#2E6E6A", rough=0.7)
    t = 0.07
    for n, loc, size in (("front", (0, -d / 2, h / 2), (w, t, h)), ("back", (0, d / 2, h / 2), (w, t, h)),
                         ("left", (-w / 2, 0, h / 2), (t, d, h)), ("right", (w / 2, 0, h / 2), (t, d, h))):
        LK.box(f"{name} wall {n}", loc, size, wm, bev=0.01, parent=root)
    LK.box(f"{name} door", (-0.3 * w, -d / 2 - 0.04, 0.34), (0.26, 0.03, 0.66), dark, bev=0.005, parent=root)
    for x in (0.12 * w, 0.34 * w):
        LK.box(f"{name} shutter", (x, -d / 2 - 0.042, 0.6), (0.2, 0.03, 0.26), shut, bev=0.005, parent=root)
    sheet = None
    if roof == "pitched":                                         # a red tin roof on a ridge: two corrugated slopes, gable ends, one piece
        zm = FX.ph_mat("corrugated_iron_02", scale=0.5, tint="#B8402E", name="red tin roof", rough=0.45)
        sheet = _E(f"{name} zinc roof", parent=root, loc=(0, 0, h)); sheet.matrix_parent_inverse.identity()
        rise = 0.34; half = d / 2 + 0.14; slope = math.hypot(half, rise); ang = math.atan2(rise, half)
        for sg in (-1, 1):
            o = LK.box(f"{name} zinc roof slope", (0, sg * half / 2, rise / 2 + 0.02), (w + 0.24, slope, 0.025), zm, bev=0.004, parent=sheet)
            o.rotation_euler = (-sg * ang, 0, 0)
        gm = _mat(f"gable {wall}", wall, rough=0.8)
        for sx in (-1, 1):
            g = LK.box(f"{name} zinc roof gable", (sx * (w / 2 - 0.02), 0, rise * 0.34), (0.05, d * 0.7, rise * 0.66), gm, bev=0.003, parent=sheet)
        LK.box(f"{name} zinc roof ridge", (0, 0, rise + 0.03), (w + 0.26, 0.07, 0.03), _mat("ridge cap", "#8A2E22", rough=0.5), bev=0.006, parent=sheet)
    elif roof:
        zm = FX.ph_mat("corrugated_iron_02", scale=0.5, tint="#C2C6C8", name="zinc roof", rough=0.4)
        sheet = LK.box(f"{name} zinc roof", (0, 0, h + 0.09), (w + 0.26, d + 0.3, 0.03), zm, bev=0.004, parent=root)
        sheet.rotation_euler = (RAD(-12), 0, 0)
    return root, sheet


# ------------------------------------------------------------------------------------------------------ people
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


# ======================================================================================================= shot 1
def dial(s, name, c, r, yaw, t_up, t_top, mx=232.0):
    """the cabin's big wind gauge on the wall: a white face with ticks and a red zone, a black needle that whips round
    from rest to the red at t_top and trembles there, and a dark-on-light band reading the record"""
    root = _E(name, loc=tuple(c)); root.rotation_euler = (RAD(90), 0, yaw)       # its face looks along -Y of the wall
    rim = _mat("gauge rim", "#2B2E33", rough=0.35, metal=0.8); face = _mat("gauge face", "#F2F0EA", rough=0.5)
    ink = _mat("gauge ink", "#16181B", rough=0.5); red = _mat("gauge red", "#C8281E", rough=0.5)
    LK.cyl(name + " rim", (0, 0, 0.0), r * 1.08, 0.05, rim, v=48, parent=root)
    LK.cyl(name + " face", (0, 0, 0.026), r, 0.006, face, v=48, parent=root)
    a0, a1 = 225.0, -45.0                                         # the scale runs clockwise from lower left to lower right
    for k in range(13):
        a = RAD(a0 + (a1 - a0) * k / 12); L_ = r * (0.16 if k % 3 == 0 else 0.09)
        tk = LK.box(name + " tick", (math.cos(a) * (r - L_ / 2 - 0.02), math.sin(a) * (r - L_ / 2 - 0.02), 0.031), (L_, 0.012 if k % 3 == 0 else 0.008, 0.004), red if k >= 10 else ink, bev=0.0, parent=root)
        tk.rotation_euler = (0, 0, a)
    for k in range(10):                                           # the red zone: an arc of short bars
        a = RAD(a0 + (a1 - a0) * (0.78 + 0.22 * k / 9))
        z_ = LK.box(name + " red zone", (math.cos(a) * (r - 0.05), math.sin(a) * (r - 0.05), 0.03), (0.05, r * 0.15, 0.003), red, bev=0.0, parent=root)
        z_.rotation_euler = (0, 0, a)
    band = LK.box(name + " band", (0, -r * 0.5, 0.031), (r * 1.5, r * 0.44, 0.004), _mat("gauge band", "#FBF7E6", rough=0.5), bev=0.0, parent=root)
    txt = LK.text(name + " reading", "252 MPH", (0, -r * 0.5, 0.036), r * 0.34, (0, 0, 0), red, extrude=0.004, parent=root)
    piv = _E(name + " needle pivot", parent=root, loc=(0, 0, 0.04))
    nd = LK.box(name + " needle", (r * 0.4, 0, 0.0), (r * 0.82, 0.022, 0.008), ink, bev=0.002, parent=piv)
    LK.cyl(name + " hub", (0, 0, 0.045), 0.035, 0.02, rim, v=20, parent=root)
    rest = RAD(a0); top = RAD(a0 - mx)
    def fn(t):
        if t < s.T(t_up): return Euler((0, 0, rest))
        x = (t - s.T(t_up)) / max(1e-6, s.T(t_top) - s.T(t_up))
        if x < 1: e = 1 - (1 - x) ** 3; return Euler((0, 0, rest + (top - rest) * e))
        y = t - s.T(t_top); return Euler((0, 0, top + RAD(9) * math.exp(-3.0 * y) * math.sin(22 * y) + RAD(1.5) * math.sin(31 * y)))
    _lin_keys(piv, "rotation_euler", fn, s)
    return root, nd, txt


def porthole(name, c, r, yaw, s, flashes=()):
    """a round cabin window: a thick grey frame and, through it, storm cloud lit by lightning"""
    root = _E(name, loc=tuple(c)); root.rotation_euler = (RAD(90), 0, yaw)
    LK.cyl(name + " frame", (0, 0, 0), r * 1.25, 0.06, _mat("porthole frame", "#7C8288", rough=0.4, metal=0.5), v=40, parent=root)
    gm = bpy.data.materials.new(name + " storm"); gm.use_nodes = True; nt = gm.node_tree; N = nt.nodes; Ln = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); em = N.new("ShaderNodeEmission"); nz = N.new("ShaderNodeTexNoise"); tc = N.new("ShaderNodeTexCoord")
    nz.inputs["Scale"].default_value = 4.0; nz.inputs["Detail"].default_value = 8.0; Ln.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements; E[0].color = (*K.lin("#2E3540"), 1); E[1].color = (*K.lin("#8A95A3"), 1)
    Ln.new(nz.outputs["Fac"], ramp.inputs["Fac"]); Ln.new(ramp.outputs["Color"], em.inputs["Color"]); Ln.new(em.outputs[0], out.inputs["Surface"])
    st = em.inputs["Strength"]
    for f in range(1, s.NF + 1):
        x = (f - 1) / D.FPS; v = 0.9
        for tf in flashes:
            dt = x - s.T(tf)
            if dt >= 0: v += 9.0 * math.exp(-dt / 0.06) + 3.0 * math.exp(-max(0.0, dt - 0.12) / 0.05) * (dt > 0.12)
        st.default_value = v; st.keyframe_insert("default_value", frame=f)
    LK.cyl(name + " glass", (0, 0, 0.032), r, 0.004, gm, v=40, parent=root)
    return root


def plane_window(s, name, c, r, flashes=(), roll=(0.56, 0.9)):
    """the big cabin window: through it the hurricane's white spiral wall under lightning, and the plane's own wing with
    its engine and spinning propeller across it. In the lurch the whole view behind the glass rolls over, wing and storm
    together: the plane being tossed"""
    root = _E(name, loc=tuple(c)); root.rotation_euler = (RAD(90), 0, 0)
    LK.cyl(name + " frame", (0, 0, 0), r * 1.18, 0.07, _mat("porthole frame", "#7C8288", rough=0.4, metal=0.5), v=48, parent=root)
    view = _E(name + " view", parent=root, loc=(0, 0, 0.1))
    sky = cloud_mat(name + " storm", light="#F4F5F6", dark="#59606A", eye=0.09, spiral=3.0, emit=1.4, back="#2A313B")
    st = LK.cyl(name + " storm", (0, 0, 0.0), r * 0.99, 0.002, sky, v=64, parent=view)
    wing_m = _mat("wing dark", "#2E3238", rough=0.45, metal=0.5); dark = _mat("engine dark", "#121417", rough=0.4, metal=0.6)
    LK.box(name + " wing", (-r * 0.375, -r * 0.42, 0.02), (r * 0.95, r * 0.17, 0.004), wing_m, bev=0.0, parent=view)
    LK.box(name + " wing edge", (-r * 0.375, -r * 0.33, 0.024), (r * 0.95, r * 0.025, 0.003), dark, bev=0.0, parent=view)
    LK.box(name + " engine", (-r * 0.3, -r * 0.4, 0.028), (r * 0.2, r * 0.3, 0.004), dark, bev=0.0, parent=view)
    prop = _E(name + " prop", parent=view, loc=(-r * 0.3, -r * 0.24, 0.034))
    for j in range(4):
        b_ = LK.box(name + " blade", (0, r * 0.09, 0), (r * 0.035, r * 0.18, 0.002), _mat("blade black", "#15171A", rough=0.5), bev=0.0, parent=prop)
        pv = _E(name + " blade pivot", parent=prop); pv.rotation_euler = (0, 0, RAD(90 * j)); b_.parent = pv
    _lin_keys(prop, "rotation_euler", lambda t: Euler((0, 0, 9.0 * t)), s, step=1)
    st_ = st
    _lin_keys(st_, "rotation_euler", lambda t: Euler((0, 0, -0.25 * t)), s, step=2)
    t0, t1 = roll
    def rl(t):
        x = max(0.0, min(1.0, (t - s.T(t0)) / max(1e-6, s.T(t1) - s.T(t0))))
        return Euler((0, 0, RAD(-34) * math.sin(math.pi * x) * (1 - 0.3 * x) + RAD(6) * math.sin(9 * t) * (x > 0) * (1 - x)))
    _lin_keys(view, "rotation_euler", rl, s, step=1)
    em = sky.node_tree.nodes  # lightning: the storm brightens in flashes
    for n in em:
        if n.type == 'EMISSION':
            for f in range(1, s.NF + 1):
                x = (f - 1) / D.FPS; v = 1.4
                for tf in flashes:
                    dt = x - s.T(tf)
                    if dt >= 0: v += 5.0 * math.exp(-dt / 0.07)
                n.inputs["Strength"].default_value = v; n.inputs["Strength"].keyframe_insert("default_value", frame=f)
    return root, view


def p3_plane(name, L=5.0):
    """a four-engine hurricane hunter turboprop: a white-over-grey fuselage with a dark nose radome and cockpit
    windows, straight high wings with four engines and spinning propellers, a tall tail with the red stripe. Built
    about its middle, nose along +X, wings along Y. Returns (root, props)"""
    root = _E(name); r = L * 0.075
    wt = _mat("p3 white", "#ECEDEF", rough=0.4, metal=0.2); gr = _mat("p3 grey", "#8C939B", rough=0.45, metal=0.3)
    dk = _mat("p3 dark", "#1E2226", rough=0.4); rd = _mat("p3 red", "#C8281E", rough=0.45); gl = _mat("p3 glass", "#26323C", rough=0.1, metal=0.3)
    LK.capsule(name + " fuselage", (-L * 0.42, 0, 0), (L * 0.42, 0, 0), r, wt, parent=root, seg=24)
    LK.capsule(name + " belly", (-L * 0.38, 0, -r * 0.35), (L * 0.36, 0, -r * 0.35), r * 0.78, gr, parent=root, seg=20)
    LK.sph(name + " radome", (L * 0.47, 0, -r * 0.1), r * 0.62, dk, scale=(1.4, 1, 0.95), parent=root, seg=20, ring=12)
    for sy in (-1, 1): LK.box(name + " cockpit window", (L * 0.4, sy * r * 0.55, r * 0.45), (r * 0.5, 0.02, r * 0.28), gl, bev=0.01, parent=root)
    for k in range(7):
        for sy in (-1, 1): LK.sph(name + " window", (L * (0.25 - 0.08 * k), sy * r * 0.97, r * 0.25), r * 0.1, gl, parent=root, seg=10, ring=6)
    LK.box(name + " wing", (L * 0.02, 0, r * 0.85), (L * 0.13, L * 1.2, r * 0.18), wt, bev=0.02, parent=root)
    props = []
    for sy in (-0.42, -0.22, 0.22, 0.42):
        LK.capsule(name + " engine", (L * 0.0, sy * L, r * 0.75), (L * 0.16, sy * L, r * 0.75), r * 0.28, gr, parent=root, seg=14)
        pv = _E(name + " prop hub", parent=root, loc=(L * 0.17, sy * L, r * 0.75))
        LK.sph(name + " spinner", (0, 0, 0), r * 0.14, dk, parent=pv, seg=10, ring=6)
        for j in range(4):
            bp = _E(name + " blade pivot", parent=pv); bp.rotation_euler = (RAD(90 * j), 0, 0)
            LK.box(name + " blade", (0, 0, r * 0.45), (0.03, r * 0.12, r * 0.9), dk, bev=0.0, parent=bp)
        props.append(pv)
    LK.box(name + " tail fin", (-L * 0.4, 0, r * 1.5), (L * 0.15, 0.06, r * 2.2), wt, bev=0.02, parent=root)
    LK.box(name + " tail stripe", (-L * 0.4, 0, r * 1.9), (L * 0.152, 0.065, r * 0.35), rd, bev=0.0, parent=root)
    LK.box(name + " tailplane", (-L * 0.42, 0, r * 0.4), (L * 0.1, L * 0.42, r * 0.12), wt, bev=0.01, parent=root)
    LK.box(name + " cheatline", (0, 0, r * 0.05), (L * 0.8, r * 2.02, r * 0.1), rd, bev=0.0, parent=root)
    return root, props


def shot1():
    """inside the hurricane plane: a grey metal cabin with a crew member at the radar console and a wide window. Out of
    the window, in the storm's dark eyewall with rain streaming past, the other hurricane hunter flies alongside. Lightning;
    the wall dial whips round to 252; then the gust hits: out of the window the other plane is flung over on its back and
    thrown down and away like a toy, the cabin lurches, the cups and the clipboard leap off the sill and he is thrown
    off his feet"""
    s = D.Shot(globals(), "hurricane_plane_cabin_storm")
    room = s.room(floor="metal_plate_02", wall="painted_plaster_wall", tint="#A9AEB3", w=(-1.6, 2.6), d=(-3.6, 1.9), h=1.75, window=None,
                  sky="heavy", sun_az=-150, lamp=110.0, trim="#6E7378", floor_tile=0.8)
    s.hero(u=0.22, height=0.34, face_v=0.5, cam_h=0.9, yaw=24)
    by = 1.9; wm = FX.ph_mat("painted_plaster_wall", scale=1.4, tint="#A9AEB3", name="room wall painted_plaster_wall #A9AEB3", paint=True)
    for o in list(bpy.data.objects):
        if o.name.startswith("room wall back"): bpy.data.objects.remove(o, do_unlink=True)
    a_, b_ = wall_pt(s, 0.36, 0.6, by).x, wall_pt(s, 0.96, 0.6, by).x; z0, z1 = 0.5, 1.45; x0, x1 = -1.6, 2.6; th = 0.08; yb = by + th / 2
    for n, loc, size in (("l", ((x0 + a_) / 2, yb, 0.875), (a_ - x0, th, 1.75)), ("r", ((b_ + x1) / 2, yb, 0.875), (x1 - b_, th, 1.75)),
                         ("sill", ((a_ + b_) / 2, yb, z0 / 2), (b_ - a_, th, z0)), ("head", ((a_ + b_) / 2, yb, (z1 + 1.75) / 2), (b_ - a_, th, 1.75 - z1))):
        K.box("room wall back " + n, loc, size, wm)
    fr = _mat("window frame", "#5E6368", rough=0.4, metal=0.5)
    for n, loc, size in (("l", (a_, by - 0.02, (z0 + z1) / 2), (0.06, 0.12, z1 - z0)), ("r", (b_, by - 0.02, (z0 + z1) / 2), (0.06, 0.12, z1 - z0)),
                         ("t", ((a_ + b_) / 2, by - 0.02, z1), (b_ - a_ + 0.06, 0.12, 0.06)), ("m", ((a_ + b_) / 2, by - 0.02, (z0 + z1) / 2), (0.05, 0.1, z1 - z0))):
        LK.box("cabin window frame " + n, loc, size, fr, bev=0.008)
    sill = LK.box("window sill ledge", ((a_ + b_) / 2, by - 0.16, z0 - 0.02), (b_ - a_ + 0.1, 0.3, 0.04), fr, bev=0.008)
    # outside: the eyewall, rain, and the other plane
    cw = cloud_mat("eyewall cloud", light="#5A626C", dark="#1A1E24", eye=0.0, spiral=0.8)
    for k, (dx, dz, sc_) in enumerate(((-6.0, 2.0, (14, 6, 9)), (9.0, -1.0, (16, 6, 8)), (2.0, 9.0, (30, 8, 6)), (0.0, -7.0, (30, 8, 5)))):
        LK.sph(f"eyewall cloud {k}", ((a_ + b_) / 2 + dx, by + 30.0, 1.0 + dz), 1.0, cw, scale=sc_, seg=32, ring=16).visible_shadow = False
    pl, props = p3_plane("hunter plane", L=5.0)
    P0 = Vector(((a_ + b_) / 2 + 0.3, by + 10.0, 1.3))
    for pv in props: _lin_keys(pv, "rotation_euler", lambda t: Euler((40.0 * t, 0, 0)), s, step=1)
    def fly(t):
        x = max(0.0, (t - s.T(0.56)) / max(1e-6, s.T(0.95) - s.T(0.56))); e = min(1.0, x)
        bob = Vector((0, 0, 0.15 * math.sin(2.2 * t)))
        return P0 + bob + Vector((-4.0 * e * e, 2.0 * e, -3.0 * e + 1.0 * math.sin(math.pi * e)))
    def tumble(t):
        x = max(0.0, min(1.0, (t - s.T(0.56)) / max(1e-6, s.T(0.95) - s.T(0.56))))
        return Euler((RAD(4 * math.sin(1.7 * t)) + RAD(230) * (x ** 1.4), RAD(-35) * x, RAD(200) + RAD(70) * x * x))
    _lin_keys(pl, "location", fly, s, step=1); _lin_keys(pl, "rotation_euler", tumble, s, step=1)
    s._caused = getattr(s, "_caused", set()) | {pl.name}
    for k, t in enumerate((0.18, 0.55, 0.78)):
        s.flash(((a_ + b_) / 2 + 2.0 * k - 2.0, by + 22.0, 5.0), t, power=40000.0, col=(0.85, 0.9, 1.0), dur=0.3, r=4.0, name=f"lightning {k}")
    # the ribbed cabin, its ceiling
    rib = _mat("cabin rib", "#7E848A", rough=0.45, metal=0.6)
    for k, x in enumerate((-1.2, -0.3, a_ - 0.08, b_ + 0.08)):
        LK.box(f"cabin rib {k}", (x, by - 0.05, 0.875), (0.06, 0.1, 1.75), rib, bev=0.01)
    bin_m = _mat("stowage bin", "#C9CCCF", rough=0.5); duct = _mat("duct silver", "#A4A9AE", rough=0.35, metal=0.7)
    LK.box("stowage bins", (0.5, by - 0.26, 1.62), (4.2, 0.46, 0.26), bin_m, bev=0.02)
    for k in range(5): LK.box(f"bin latch {k}", (-0.95 + 0.75 * k, by - 0.5, 1.53), (0.08, 0.012, 0.03), _mat("bin latch", "#2B2E33", rough=0.4), bev=0.004)
    LK.cyl("ceiling duct", (0.5, by - 0.9, 1.68), 0.07, 4.2, duct, rot=(0, RAD(90), 0), v=16)
    for k, x in enumerate((0.45, 1.3)):
        sw = _E(f"grab strap pivot {k}", loc=(x, by - 0.9, 1.62))
        LK.box(f"grab strap {k}", (0, 0, -0.14), (0.035, 0.012, 0.28), _mat("strap yellow", "#D8A42A", rough=0.7), bev=0.003, parent=sw)
        LK.cyl(f"grab handle {k}", (0, 0, -0.3), 0.012, 0.11, _mat("strap handle", "#22252A", rough=0.5), rot=(0, RAD(90), 0), v=8, parent=sw)
        _lin_keys(sw, "rotation_euler", lambda t, k=k: Euler((0, RAD(30) * math.exp(-1.6 * max(0.0, t - s.T(0.56))) * math.sin(7 * max(0.0, t - s.T(0.56)) + k) * (t > s.T(0.56)), 0)), s, step=1)
        s._caused = getattr(s, "_caused", set()) | {sw.name}
    # the radar console and the crew member at it, left
    cm = FX.ph_mat("metal_plate_02", scale=0.5, tint="#5C6168", name="console metal")
    cx0 = -1.3
    LK.box("radar console", (cx0 + 0.6, by - 0.32, 0.38), (1.3, 0.5, 0.76), cm, bev=0.015)
    scr = _mat("radar screen", "#0F3A22", rough=0.2, emit=2.5)
    for j in range(2):
        LK.box(f"radar screen {j}", (cx0 + 0.3 + 0.6 * j, by - 0.1, 1.0), (0.46, 0.04, 0.34), scr, bev=0.01)
        LK.box(f"screen bezel {j}", (cx0 + 0.3 + 0.6 * j, by - 0.08, 1.0), (0.52, 0.03, 0.4), _mat("bezel", "#1E2125", rough=0.4), bev=0.01)
    crew = person("flight crew", "#5E6A4A", pants="#5E6A4A", h=1.22); crew.location = (cx0 + 0.95, by - 0.82, 0.0); crew.rotation_euler = (0, 0, RAD(160))
    # the wind dial under the window: it whips round to the record
    gc = Vector(((a_ + b_) / 2 + 0.45, by - 0.06, 0.27))
    g, needle, reading = dial(s, "wind gauge", gc, 0.24, 0.0, 0.3, 0.52)
    s.appear(reading, 0.5)
    # the loose things on the sill: they leap off in the lurch
    loose = []; cup_m = _mat("cup white", "#ECEAE4", rough=0.4)
    for j, (dx, kind) in enumerate(((-0.55, "cup"), (-0.3, "cup"), (0.2, "clip"))):
        p = Vector(((a_ + b_) / 2 + dx, by - 0.18, z0))
        if kind == "cup": o = LK.cyl(f"loose cup {j}", (p.x, p.y, p.z + 0.06), 0.045, 0.12, cup_m, v=20)
        else: o = s.model("clipboard", at=(p.x, p.y, p.z + 0.005), yaw=20, scale=1.3, name="loose clipboard")
        loose.append((o, p))
    lamp = room["lamp"]; ld = lamp.data; e0 = ld.energy
    for f in range(1, s.NF + 1):
        x = (f - 1) / D.FPS; dt = x - s.T(0.56)
        ld.energy = e0 * (1.0 if dt < 0 or dt > 0.9 else (0.6 if int(dt * 14) % 2 else 1.0)); ld.keyframe_insert("energy", frame=f)
    s.shake(0.56, amp=0.05, dur=1.2); s.shake(0.8, amp=0.03, dur=0.6)
    rnd = random.Random(4)
    for j, (o, p) in enumerate(loose):
        up = Vector((p.x + rnd.uniform(-0.1, 0.1), p.y - 0.35, p.z + 0.55 + 0.1 * j))
        hang = up + Vector((rnd.uniform(-0.08, 0.08), -0.1, 0.06))
        end = Vector((p.x + rnd.uniform(-0.25, 0.15), p.y - 0.8 - 0.15 * j, 0.05))
        o0 = Vector(o.location); r1 = (rnd.uniform(-80, 80), rnd.uniform(-90, 90), 30)
        s.move(o, [(0.0, tuple(o0), None), (0.56, tuple(o0), None), (0.63, tuple(up), r1), (0.71, tuple(hang), (r1[0] + 60, r1[1] - 40, 50))], ease=True, by="slide")
        s.fall(o, hang, end, 0.71, 0.8, spin=(rnd.uniform(-200, 200), rnd.uniform(-200, 200), 40), bounce=0.04)
    pairs = ["loose cup", "loose clipboard", "radar console", "window sill ledge", "room floor", "cabin window frame", "room wall back", "stowage bins", "bin latch", "ceiling duct",
             "grab strap", "grab handle", "cabin rib", "wind gauge", "eyewall cloud", "hunter plane"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs) + ("flight crew:room floor", "flight crew:radar console")
    s.act([(0.02, "look", pl), (0.04, "face", "worried"), (0.3, "look", g, 0.5), (0.32, "face", "surprised"), (0.5, "look", pl), (0.57, "face", "alarmed"),
           (0.6, "step", (0.06, -0.19), 0.9), (0.88, "look", "lens"), (0.9, "face", "worried")])
    s.happens("inside a hurricane hunter plane in the storm's eyewall: out of the wide cabin window the other hurricane hunter plane flies alongside in rain and lightning, the wind dial whips round to 252, then the gust hits and the plane out of the window is flung over on its back and thrown down and away like a toy, the cabin lurches, cups and a clipboard leap off the sill and Data is thrown off his feet",
              _meshes(pl) + _meshes(g) + [o for o, _ in loose], 0.2, 0.95, moves=[pl] + [o for o, _ in loose])
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """the Jamaican shore at landfall under a black sky: a row of bright little houses with zinc roofs along a sandy
    road, palms, the sea behind running in white waves, driving rain. The wind comes: the palms bend flat, and the roofs
    tear off one after another and tumble through the air, the nearest one over his head as he ducks away"""
    s = D.Shot(globals(), "jamaica_black_river_landfall")
    s.sky("heavy", sun_az=-80, strength=0.9)
    s.hero(u=0.2, height=0.28, face_v=0.4, cam_h=1.7, yaw=26)
    rz = lambda x, y: 0.04 * FX.fbm(x * 0.5, y * 0.5, 3)
    s.ground("shore", area=(-40, 40, -6, 13), zfn=rz, step=0.3)
    s.ground("sand", area=(-60, 60, 12.5, 17), zfn=lambda x, y: -0.15 - 0.03 * (y - 12.5), step=0.4)
    FX.water(area=(-120, 120, 15.5, 160), z=-0.2, col="#2E3A3E", wave=1.0, drift=(0.6, -0.4), name="storm sea")
    # the storm overhead: its dark spiral fills the sky behind
    ld = bpy.data.lights.new("storm daylight", 'AREA'); ld.energy = 2600.0; ld.size = 14.0; ld.color = (0.82, 0.87, 0.95)
    lo = bpy.data.objects.new("storm daylight", ld); bpy.context.collection.objects.link(lo); lo.location = tuple(s.at(0.3, 0.5, 9.0))
    lo.rotation_euler = (Vector(s.at(0.6, 6.0, 0.0)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
    for k, dep in enumerate((2.4, 5.2, 9.0)):
        rain_sheet(s, f"rain sheet {k}", dep, tilt=26.0)
    # the houses, their roofs
    walls = ("#E8C77A", "#7FB7A6", "#E59A7A", "#F1E2C0", "#9CC3E0", "#D9A3C0", "#B9D98A", "#F0B07A")
    houses = []
    spots = ((0.42, 4.6), (0.75, 4.8), (1.05, 5.0), (0.24, 7.0), (0.56, 7.0), (0.88, 7.2), (0.4, 9.6), (0.7, 9.8))
    for i, (u, dep) in enumerate(spots):
        p = s.at(u, dep); p.z = rz(p.x, p.y) - 0.02
        houses.append(shack(f"shore house {i}", p, RAD(-14 + 5 * i), w=1.2, wall=walls[i], seed=i, roof="pitched"))
    SURVIVOR = 7
    rank = {i: r for r, i in enumerate(sorted((i for i in range(len(spots)) if i != SURVIVOR), key=lambda i: spots[i][0]))}
    palms = []
    for k, (u, dep, h) in enumerate(((1.02, 3.6, 2.4), (0.9, 10.5, 2.8), (0.16, 11.0, 2.6), (0.55, 12.5, 3.0))):
        p = s.at(u, dep); p.z = rz(p.x, p.y)
        root, hg, fr = palm(f"palm {k}", p, h=h, seed=k); root.rotation_euler = (0, 0, math.atan2(s.rt.y, s.rt.x) + RAD(180))
        bend(s, hg, fr, 0.08, 0.4, deg=46.0 + 6 * (k % 2), seed=k); palms.append(root)
    # the roofs go: each lifts at its windward edge, flips and flies off to the left, the nearest over his head
    rnd = random.Random(7); flying = []
    lft = Vector((-s.rt.x, -s.rt.y, 0)).normalized(); fwd = Vector((s.fw.x, s.fw.y, 0)).normalized()
    for i, (hr, sh) in enumerate(houses):
        if sh is None or i == SURVIVOR: continue
        bpy.context.view_layer.update()
        w0 = sh.matrix_world.translation.copy(); e0 = sh.matrix_world.to_euler()
        sh.parent = None; sh.location = w0; sh.rotation_euler = e0
        t0 = 0.06 + 0.07 * rank[i]
        far = 9.0 + 2.0 * i
        peel = [(t0 + 0.05, w0 + Vector((0, 0, 0.14)), (-38, 4, 0)), (t0 + 0.1, w0 + Vector((0, 0, 0.55)) + lft * 0.3, (-95, 14, 10))]   # it PEELS: the far edge lifts on the near one, stands up, then goes
        if i == 0:                                                # the nearest flies right over his head, toward the lens, left
            pts = [(t0 + 0.18, Vector(s.at(0.3, 2.2, 2.0)), None), (t0 + 0.26, Vector(s.at(-0.1, 1.6, 2.4)), None), (t0 + 0.34, Vector(s.at(-0.8, 1.6, 2.2)), None)]
        else:
            pts = [(t0 + 0.2, w0 + Vector((0, 0, 2.6)) + lft * (far * 0.45) - fwd * 0.8, None), (t0 + 0.34, w0 + Vector((0, 0, 3.4)) + lft * far - fwd * 1.5, None)]
        rot = Vector(e0)
        keys = [(0.0, tuple(w0), tuple(math.degrees(a) for a in rot)), (t0, tuple(w0), tuple(math.degrees(a) for a in rot))]
        for t, p, r_ in peel: keys.append((t, tuple(p), tuple(math.degrees(a) + b for a, b in zip(rot, r_))))
        for j, (t, p, _) in enumerate(pts):
            spin = Vector((-95 - rnd.uniform(160, 280) * (j + 1) / len(pts), rnd.uniform(-120, 120), rnd.uniform(-90, 90)))
            keys.append((t, tuple(p), tuple(math.degrees(a) + b for a, b in zip(rot, spin))))
        pts = [(t, p) for t, p, _ in pts]
        s.move(sh, keys, ease=False, by="wind"); flying.append(sh)
        s.appear(sh, pts[-1][0] + 0.01, show=False)
    # the town's sign, bottom right by the lens: BLACK RIVER on a green board that flaps on one bolt in the wind
    sp = s.at(0.76, 1.9); sp.z = rz(sp.x, sp.y)
    sign_m = _mat("sign green", "#1F4A32", rough=0.7); post_m = _mat("sign post", "#5A4632", rough=0.85)
    for k, du in enumerate((-0.42, 0.42)):
        q = sp + s.rt * du; LK.box(f"town sign post {k}", (q.x, q.y, 0.25), (0.07, 0.07, 0.5), post_m, bev=0.008)
    hinge = _E("town sign hinge", loc=tuple(sp + s.rt * 0.42 + Vector((0, 0, 0.42))))
    hinge.rotation_euler = (0, 0, math.atan2(s.rt.y, s.rt.x))
    LK.box("town sign board", (-0.42, -0.05, 0.0), (0.86, 0.03, 0.3), sign_m, bev=0.01, parent=hinge)
    LK.text("town sign words", "BLACK RIVER", (-0.42, -0.068, 0.0), 0.12, (RAD(90), 0, 0), _mat("sign white", "#F2F2EC", rough=0.5, emit=0.3), parent=hinge)
    _lin_keys(hinge, "rotation_euler", lambda t: Euler((RAD(4) * math.sin(5 * t), RAD(-9 - 7 * min(1.0, t / max(1e-6, s.T(0.3)))) + RAD(5) * math.sin(13 * t + 1), math.atan2(s.rt.y, s.rt.x))), s, step=1)
    s._caused = getattr(s, "_caused", set()) | {hinge.name}
    # Jamaica's flag on a short pole by the lens, whipping in the gale: green, black, a gold cross
    fpp = s.at(0.97, 3.2); fpp.z = rz(fpp.x, fpp.y)
    LK.cyl("flag pole", (fpp.x, fpp.y, 0.7), 0.02, 1.4, _mat("flag pole", "#D8D8D2", rough=0.4, metal=0.5), v=10)
    fl = _E("jamaica flag", loc=(fpp.x, fpp.y, 1.25))
    FW, FH = 0.5, 0.25
    def tri(name, pts, m):
        me = bpy.data.meshes.new(name); me.from_pydata([(x, 0.0, z) for x, z in pts], [], [list(range(len(pts)))]); me.update()
        o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(m); _P(o, fl); return o
    gm = _mat("jam green", "#009B3A", rough=0.8); bm = _mat("jam black", "#111111", rough=0.8); ym = _mat("jam gold", "#FED100", rough=0.7)
    tri("jamaica flag green top", [(0.02, FH / 2), (FW, FH / 2), (FW / 2 + 0.01, 0.0)], gm)
    tri("jamaica flag green bottom", [(0.02, -FH / 2), (FW / 2 + 0.01, 0.0), (FW, -FH / 2)], gm)
    tri("jamaica flag black left", [(0.02, FH / 2), (FW / 2 + 0.01, 0.0), (0.02, -FH / 2)], bm)
    tri("jamaica flag black right", [(FW, FH / 2), (FW, -FH / 2), (FW / 2 + 0.01, 0.0)], bm)
    for sg in (-1, 1):
        x_ = LK.box("jamaica flag cross", (FW / 2 + 0.01, -0.002, 0.0), (math.hypot(FW, FH), 0.003, 0.04), ym, bev=0.0, parent=fl)
        x_.rotation_euler = (0, sg * math.atan2(FH, FW), 0)
    _lin_keys(fl, "rotation_euler", lambda t: Euler((RAD(6) * math.sin(9 * t), 0, math.atan2(-s.rt.y, -s.rt.x) + RAD(25) * math.sin(6.5 * t) + RAD(10) * math.sin(15 * t + 1))), s, step=1)
    s._caused = getattr(s, "_caused", set()) | {fl.name}
    # wreckage blowing through the sky: planks and fronds tumbling across
    pk = FX.ph_mat("weathered_planks", scale=0.4, name="blown plank")
    for k, (t0, v0, v1, dep) in enumerate(((0.12, 0.84, 0.74, 6.0), (0.34, 0.9, 0.78, 8.0), (0.5, 0.8, 0.86, 5.0), (0.66, 0.88, 0.7, 7.0))):
        o = LK.box(f"blown plank {k}", (0, 0, 0), (0.7, 0.1, 0.03), pk, bev=0.004)
        a_ = s.air(1.15, v0, dep); b_ = s.air(-0.2, v1, dep)
        s.move(o, [(0.0, tuple(a_), (0, 0, 0)), (t0, tuple(a_), (0, 0, 0)), (t0 + 0.3, tuple(b_), (rnd.uniform(300, 600), rnd.uniform(-200, 200), rnd.uniform(100, 300)))], ease=False, by="wind")
        s.appear(o, t0); s.appear(o, t0 + 0.3, show=False)
    s.shake(0.3, amp=0.02, dur=1.4)
    for k, t in enumerate((0.05, 0.3, 0.62)):
        s.flash(s.at(0.55 + 0.2 * k, 40.0, 14.0), t, power=60000.0, col=(0.85, 0.9, 1.0), dur=0.3, r=6.0, name=f"lightning {k}")
    s.glow(s.at(0.1, 1.2, 1.2), power=25.0, col=(0.8, 0.85, 1.0), r=0.5, name="storm fill")
    for k, (u, dep, t) in enumerate(((0.55, 5.5, 0.28), (0.8, 7.0, 0.32), (1.0, 6.3, 0.42))):
        s.dust(s.at(u, dep, 0.9), t, w=1.8, h=1.0, dur=1.4, col=(0.78, 0.8, 0.82), dens=0.8, seed=k)
    pairs = ["zinc roof", "shore house", "palm", "shore ground", "sand ground", "rain sheet", "storm sea", "town sign", "flag pole", "jamaica flag", "blown plank"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs)
    s.act([(0.0, "face", "worried"), (0.02, "look", houses[0][0]), (0.04, "step", (0.06, -0.14), 0.9), (0.2, "look", flying[0]), (0.22, "face", "alarmed"),
           (0.42, "turn", -10, 0.6), (0.52, "look", flying[3] if len(flying) > 3 else houses[2][0]), (0.58, "face", "alarmed"), (0.82, "look", "lens"), (0.84, "face", "sad")])
    s.happens("on the Jamaican shore under the black hurricane sky, in driving rain, the wind bends the palms flat and tears the zinc roofs off the little painted houses one after another; they flip and fly through the air, the nearest right over Data's head as he ducks away",
              [x for sh in flying for x in _meshes(sh)] + [x for p in palms for x in _meshes(p)], 0.08, 0.95, moves=flying)
    return s.done()


# ======================================================================================================= shot 3
def hourglass(name):
    """a sand glass: two glass bulbs in a dark wooden frame; the top sand drains into the bottom (scale the two sand
    piles). Built about its middle; returns (root, top sand, bottom sand)"""
    root = _E(name); wood = _mat("hourglass wood", "#4A2E1C", rough=0.5)
    glass = _mat("hourglass glass", "#DDE8EE", rough=0.05); glass.diffuse_color = (0.9, 0.95, 1.0, 0.3)
    b = glass.node_tree.nodes.get("Principled BSDF")
    if b: b.inputs["Transmission Weight"].default_value = 0.9 if "Transmission Weight" in b.inputs else 0.0
    sand = _mat("hourglass sand", "#E2B65C", rough=0.9)
    for z in (-0.085, 0.085): LK.cyl(name + " cap", (0, 0, z), 0.05, 0.016, wood, v=24, parent=root)
    for a in range(3):
        x, y = 0.042 * math.cos(2.1 * a), 0.042 * math.sin(2.1 * a)
        LK.cyl(name + " post", (x, y, 0), 0.006, 0.17, wood, v=8, parent=root)
    LK.capsule(name + " bulb top", (0, 0, 0.012), (0, 0, 0.06), 0.032, glass, parent=root, seg=16, ra=0.006, rb=0.034)
    LK.capsule(name + " bulb bottom", (0, 0, -0.06), (0, 0, -0.012), 0.032, glass, parent=root, seg=16, ra=0.034, rb=0.006)
    tsp = _E(name + " top sand pivot", parent=root, loc=(0, 0, 0.012))
    ts = LK.capsule(name + " top sand", (0, 0, 0.0), (0, 0, 0.04), 0.028, sand, parent=tsp, seg=14, ra=0.006, rb=0.028)
    bsp = _E(name + " bottom sand pivot", parent=root, loc=(0, 0, -0.074))
    bs = LK.sph(name + " bottom sand", (0, 0, 0.0), 0.028, sand, scale=(1, 1, 0.7), parent=bsp, seg=16, ring=8)
    return root, tsp, bsp


def shot3():
    """the top deck of an offshore weather tower high over a calm, sunny sea, a wind vane and anemometer spinning on its
    mast; far below on the sea a small, loose swirl of cloud. He takes up an hourglass from the rail post and holds it
    out; while its sand runs the swirl spins faster and faster and swells into a vast hurricane with a clear eye"""
    s = D.Shot(globals(), "open_sea_buoy_spinup")
    s.sky("day", sun_az=-60)
    s.hero(u=0.2, height=0.33, face_v=0.5, cam_h=1.25, yaw=24)
    SEA = -28.0
    FX.water(area=(-400, 400, -40, 500), z=SEA, col="#1E5E78", wave=0.55, drift=(0.2, 0.1), name="open sea")
    gr = FX.ph_mat("metal_plate_02", scale=0.6, tint="#B4B9BE", name="deck plate"); steel = _mat("tower steel", "#C9CDD1", rough=0.35, metal=0.8)
    yel = _mat("rail yellow", "#E2B42A", rough=0.45)
    LK.box("tower deck", (0.6, -0.6, -0.05), (3.6, 4.4, 0.1), gr, bev=0.01)
    for x in (-1.1, 2.3):
        for y in (-2.6, 1.4):
            LK.cyl("tower leg", (x, y, SEA / 2), 0.14, -SEA, steel, v=16)
    for k in range(4):
        LK.cyl(f"tower brace {k}", (0.6, 1.4, -3.0 - 6.0 * k), 0.05, 3.4, steel, rot=(0, RAD(90), 0), v=10)
    for y in (-2.4, -1.2, 0.0, 1.2): LK.box("rail post", (2.25, y, 0.3), (0.05, 0.05, 0.6), yel, bev=0.008)
    LK.box("deck rail", (2.25, -0.6, 0.6), (0.06, 4.0, 0.05), yel, bev=0.01)
    LK.box("deck rail low", (2.25, -0.6, 0.3), (0.05, 4.0, 0.04), yel, bev=0.01)
    LK.box("deck rail back", (0.6, 1.35, 0.6), (3.4, 0.06, 0.05), yel, bev=0.01)
    for x in (-0.9, 0.2, 1.3): LK.box("rail post", (x, 1.35, 0.3), (0.05, 0.05, 0.6), yel, bev=0.008)
    # the weather mast: a wind vane and cups that spin
    mp = Vector((-0.7, 1.0, 0.0))
    LK.cyl("weather mast", (mp.x, mp.y, 0.9), 0.03, 1.8, steel, v=12)
    cups = _E("anemometer", loc=(mp.x, mp.y, 1.82))
    for j in range(3):
        a = 2.094 * j
        LK.cyl("anemometer arm", (0.08 * math.cos(a), 0.08 * math.sin(a), 0), 0.006, 0.16, steel, rot=(0, RAD(90), a), v=6, parent=cups)
        LK.sph("anemometer cup", (0.16 * math.cos(a), 0.16 * math.sin(a), 0), 0.035, _mat("cup grey", "#E8E8E8", rough=0.4), parent=cups, seg=10, ring=6)
    _lin_keys(cups, "rotation_euler", lambda t: Euler((0, 0, 3.0 * t + 6.0 * max(0.0, t - s.T(0.3)) ** 2)), s, step=2)
    # the weather radar on its stand at his side: on its screen the storm swells from a loose green blob to a tight
    # red-and-purple spiral with a clear eye while the clock in its corner runs from 0h to 24h
    yaw_c = math.atan2(s.rt.y, s.rt.x); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    hp0 = s.hand_point("R", "out", 0.0); dD = (Vector(hp0) - s.C).dot(fh)
    q = s.at(0.64, dD + 1.0)
    SW, SH = 1.0, 0.76; zc = 1.2
    LK.box("radar stand", (q.x, q.y, (zc - SH / 2) / 2), (0.08, 0.08, zc - SH / 2), steel, bev=0.008)
    LK.box("radar foot", (q.x, q.y, 0.02), (0.5, 0.36, 0.04), steel, bev=0.008)
    scr = _E("radar screen", loc=(q.x, q.y, zc)); scr.rotation_euler = (RAD(90), 0, yaw_c)
    LK.box("radar case", (0, 0, -0.04), (SW + 0.1, SH + 0.1, 0.08), _mat("radar case", "#2A2D32", rough=0.4, metal=0.5), bev=0.015, parent=scr)
    LK.box("radar glass", (0, 0, 0.002), (SW, SH, 0.004), _mat("radar black", "#04140C", rough=0.3, emit=0.6), bev=0.0, parent=scr)
    grid = _mat("radar grid", "#1E7A44", rough=0.4, emit=1.2)
    for k, rr in enumerate((0.12, 0.24, 0.36)):
        for j in range(36):
            a = 2 * math.pi * j / 36
            LK.box(f"radar ring {k}", (0.02 + rr * math.cos(a), -0.04 + rr * math.sin(a), 0.006), (0.012, 0.004, 0.002), grid, bev=0.0, parent=scr).rotation_euler = (0, 0, a)
    LK.box("radar cross h", (0.02, -0.04, 0.0055), (0.8, 0.004, 0.002), grid, bev=0.0, parent=scr)
    LK.box("radar cross v", (0.02, -0.04, 0.0055), (0.004, 0.76, 0.002), grid, bev=0.0, parent=scr)
    sm = cloud_mat("radar storm", light="#4CD964", dark="#0E3A1C", eye=0.12, spiral=3.0, emit=2.2, back="#04140C")
    ramp = [n for n in sm.node_tree.nodes if n.type == 'VALTORGB'][0]
    for t, lc, dc in ((0.0, "#4CD964", "#0E3A1C"), (0.3, "#4CD964", "#0E3A1C"), (0.6, "#FFB020", "#7A2A10"), (0.85, "#FF3B30", "#5A1E8C"), (1.0, "#FF3B30", "#5A1E8C")):
        f = D._F(s.T(t)); E = ramp.color_ramp.elements
        E[0].color = (*K.lin(dc), 1); E[1].color = (*K.lin(lc), 1)
        for e in (E[0], E[1]): e.keyframe_insert("color", frame=f)
    piv = _E("radar storm pivot", parent=scr, loc=(0.02, -0.04, 0.009))
    disc = LK.cyl("radar storm", (0, 0, 0), 1.0, 0.002, sm, v=48, parent=piv)
    _key(piv, "scale", [(0.0, (0.1, 0.1, 1)), (0.28, (0.1, 0.1, 1)), (0.5, (0.2, 0.2, 1)), (0.7, (0.3, 0.3, 1)), (0.86, (0.37, 0.37, 1)), (1.0, (0.37, 0.37, 1))], s)
    _lin_keys(disc, "rotation_euler", lambda t: Euler((0, 0, -0.4 * t - 3.0 * max(0.0, t - s.T(0.28)) ** 1.5)), s, step=2)
    s._caused = getattr(s, "_caused", set()) | {piv.name, disc.name}
    for j in range(24):                                                     # where it started: a faint ring at its first size
        a = math.radians(15 * j)          # 24 steps round the circle
        LK.box("radar start ring", (0.02 + 0.1 * math.cos(a), -0.04 + 0.1 * math.sin(a), 0.012), (0.018, 0.005, 0.002), _mat("start ring", "#CFEFD8", rough=0.4, emit=1.5), bev=0.0, parent=scr).rotation_euler = (0, 0, a)
    ink = _mat("tag ink", "#111111", rough=0.5)
    def tag(name, word, x, y, w, bg, t0, t1):
        root = _E(name, parent=scr, loc=(x, y, 0.016))
        LK.box(name + " card", (0, 0, 0), (w, 0.085, 0.004), _mat(name + " bg", bg, rough=0.5, emit=0.8), bev=0.0, parent=root)
        LK.text(name + " word", word, (0, 0, 0.004), 0.06, (0, 0, 0), ink, extrude=0.001, parent=root)
        if t0 > 0: s.appear(root, t0)
        if t1 < 1: s.appear(root, t1, show=False)
    tag("radar tag weak", "TROPICAL STORM", 0.02, -0.2, 0.52, "#F4F4F0", 0.0, 0.6)
    tag("radar tag cat5", "CAT 5", 0.02, -0.33, 0.22, "#F2C230", 0.62, 1.0)
    for k, (word, t0, t1) in enumerate((("0h", 0.0, 0.36), ("6h", 0.36, 0.52), ("12h", 0.52, 0.7), ("24h", 0.7, 1.0))):
        root = _E(f"radar clock {k}", parent=scr, loc=(SW / 2 - 0.16, SH / 2 - 0.09, 0.016))
        LK.text(f"radar clock {k} word", word, (0, 0, 0), 0.085, (0, 0, 0), _mat("clock amber", "#FFC34A", rough=0.5, emit=2.0), extrude=0.001, parent=root)
        if t0 > 0: s.appear(root, t0)
        if t1 < 1: s.appear(root, t1, show=False)
    s.glow(tuple(Vector((q.x, q.y, zc)) - fh * 0.6), power=12.0, col=(0.4, 1.0, 0.6), r=0.3, keys=[(0.0, 1.0), (0.6, 1.0), (0.86, 0.0), (1.0, 0.0)], name="screen light green")
    s.glow(tuple(Vector((q.x, q.y, zc)) - fh * 0.6), power=12.0, col=(1.0, 0.3, 0.3), r=0.3, keys=[(0.0, 0.0), (0.6, 0.0), (0.86, 1.0), (1.0, 1.0)], name="screen light red")
    s.touch = tuple(f"{x}:{y}" for x in ("tower", "rail", "deck rail", "weather mast", "anemometer", "radar") for y in ("tower", "rail", "deck rail", "weather mast", "anemometer", "radar"))
    s.act([(0.02, "look", scr), (0.04, "step", (0.08, -0.06), 0.9), (0.06, "face", "determined"), (0.4, "face", "surprised"), (0.56, "face", "alarmed"),
           (0.62, "step", (-0.02, -0.16), 0.9), (0.84, "look", "lens"), (0.86, "face", "worried")])
    s.happens("on the deck of an offshore weather tower, Data watches the weather radar on its stand: the storm on its screen swells from a loose green TROPICAL STORM to a tight red-and-purple spiral with a clear eye, CAT 5, while its clock runs from 0h to 24h, and he backs away",
              _meshes(scr), 0.25, 0.95, moves=[piv])
    return s.done()


# ======================================================================================================= shot 4
def thermometer(name, L=0.7):
    """a long sea thermometer on a grip: a glass tube with a red column and a bulb at the bottom, built hanging DOWN from
    its grip at the origin. Returns (root, red column pivot)"""
    root = _E(name)
    LK.box(name + " grip", (0, 0, -0.03), (0.03, 0.03, 0.08), _mat("grip black", "#151515", rough=0.6), bev=0.006, parent=root)
    LK.cyl(name + " tube", (0, 0, -L * 0.5), 0.014, L * 0.86, _mat("thermo glass", "#E4EEF2", rough=0.2), v=16, parent=root)
    for k in range(9):
        LK.cyl(name + " tick", (0.0, 0.0, -0.12 - k * (L * 0.8) / 9), 0.0185, 0.006, _mat("tick ink", "#1A1A1A", rough=0.5), v=16, parent=root)
    LK.sph(name + " bulb", (0, 0, -L * 0.95), 0.045, _mat("thermo red", "#E1241A", rough=0.3, emit=1.5), parent=root, seg=16, ring=10)
    pv = _E(name + " column pivot", parent=root, loc=(0, 0, -L * 0.93))
    LK.cyl(name + " column", (0, 0, L * 0.4), 0.019, L * 0.8, _mat("thermo red", "#E1241A", rough=0.3, emit=1.5), v=16, parent=pv)
    return root, pv


def deep_mat(name="hot deep water"):
    """the sea cut open: water that glows orange near the top and runs down in ever darker red layers"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Ln = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ")
    Ln.new(tc.outputs["Generated"], sep.inputs[0])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 4.0
    Ln.new(tc.outputs["Object"], nz.inputs["Vector"])
    wv = N.new("ShaderNodeMath"); wv.operation = 'ADD'; Ln.new(sep.outputs[2], wv.inputs[0])
    sc = N.new("ShaderNodeMath"); sc.operation = 'MULTIPLY'; Ln.new(nz.outputs["Fac"], sc.inputs[0]); sc.inputs[1].default_value = 0.05
    Ln.new(sc.outputs[0], wv.inputs[1])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    E[0].position = 0.0; E[0].color = (*K.lin("#3A0604"), 1); E[1].position = 1.0; E[1].color = (*K.lin("#FFC04A"), 1)
    for pos, c in ((0.55, "#8E1608"), (0.75, "#C8320E"), (0.9, "#F2701E"), (0.97, "#FFA236")):
        e = E.new(pos); e.color = (*K.lin(c), 1)
    Ln.new(wv.outputs[0], ramp.inputs["Fac"])
    em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.6; Ln.new(ramp.outputs["Color"], em.inputs["Color"])
    Ln.new(em.outputs[0], out.inputs["Surface"])
    return m


def shot4():
    """night, the sea cut open like a tank: he stands on the stone ledge at the waterline; below him the whole lower
    frame is the sea's cross-section, glowing orange under the surface and red layer under layer far down. He pushes a
    big thermometer down through the layers; its red shoots up; beyond him the hot water pours up off the sea in
    orange columns into the dark storm overhead, which swells as it drinks"""
    s = D.Shot(globals(), "warm_sea_pump_dock_night")
    s.sky("night", sun_az=-120)
    s.hero(u=0.3, height=0.24, face_v=0.76, cam_h=-0.25, yaw=22)
    s.act([(0.0, "step", (0.1, -0.14), 0.8)])
    WL = -0.08                                                              # the waterline, just under his ledge
    fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); yaw_c = math.atan2(s.rt.y, s.rt.x)
    hp = s.hand_point("R", (0.75, 0.6, -0.55), 0.3)
    dth = (Vector(hp) - s.C).dot(fh); cut = s.C + fh * (dth + 0.07); cut.z = 0
    led = LK.box("stone ledge", (cut.x + fh.x * 1.6, cut.y + fh.y * 1.6, -0.06), (6.0, 3.0, 0.12), _mat("ledge stone", "#77726A", rough=0.9), bev=0.01)
    led.rotation_euler = (0, 0, yaw_c)
    # the sea's cross-section: the whole lower frame
    slab = LK.box("hot sea cutaway", (cut.x + fh.x * 4.0, cut.y + fh.y * 4.0, WL - 1.6), (40.0, 8.0, 3.2), deep_mat(), bev=0.0)
    slab.rotation_euler = (0, 0, yaw_c); slab.visible_shadow = False
    sl = LK.box("hot sea surface line", (cut.x - fh.x * 0.01, cut.y - fh.y * 0.01, WL), (40.0, 0.02, 0.03), _mat("surface line", "#FFE2A8", rough=0.3, emit=3.0), bev=0.0)
    sl.rotation_euler = slab.rotation_euler
    rnd = random.Random(3)
    for k in range(14):                                                     # rising bubbles of hot water in the cut
        q = cut - fh * 0.02 + Vector((s.rt.x, s.rt.y, 0)).normalized() * rnd.uniform(-1.6, 2.4); z0 = WL - rnd.uniform(0.6, 2.6)
        b = LK.sph(f"hot bubble {k}", (q.x, q.y, z0), rnd.uniform(0.015, 0.035), _mat("bubble", "#FFD9A0", rough=0.2, emit=1.5), seg=10, ring=6)
        s.move(b, [(0.0, (q.x, q.y, z0), None), (1.0, (q.x, q.y, min(WL - 0.03, z0 + rnd.uniform(0.8, 1.6))), None)], ease=False, by="water")
    hot = label(s, "deep tag", "HOT ALL THE WAY DOWN", 0.79, 0.2, depth=dth + 0.02, frac=0.015, col="#FFF4E0")
    # the sea beyond, glowing, and the storm drinking it
    sea = FX.water(area=(-200, 200, (cut + fh * 8.0).y, 260), z=WL, col="#1A2226", wave=0.5, drift=(0.25, 0.1), name="hot sea")
    m = sea["mat"]; bsdf = m.node_tree.nodes["Principled BSDF"]
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.32, 0.06, 1); bsdf.inputs["Emission Strength"].default_value = 0.4
    s.glow(tuple(s.C + s.fw * 0.7 + s.up * 0.5 - s.rt * 0.3), power=45.0, col=(0.9, 0.93, 1.0), r=0.6, name="key on him")
    s.glow((hp.x, hp.y, WL + 0.3), power=25.0, col=(1.0, 0.45, 0.15), keys=[(0.0, 0.3), (0.3, 0.4), (0.5, 1.0), (1.0, 1.0)], r=0.3, name="sea glow on him")
    th, col = thermometer("sea thermometer", L=1.15)
    th.location = s.hand_point("R", (0.6, 0.6, 0.1), 0.1)
    s.handle(th, [(0.0, Vector(th.location)), (0.16, Vector(th.location)), (0.38, (0.75, 0.6, -0.55)), (1.0, (0.75, 0.6, -0.55))], side="R", back=None, both=False, under=0.0, lead=1.0)
    _key(col, "scale", [(0.0, (1, 1, 0.12)), (0.32, (1, 1, 0.12)), (0.52, (1, 1, 1.0)), (1.0, (1, 1, 1.02))], s)
    st = storm("hurricane melissa", s.at(0.62, 60.0, 16.0), 70.0, 10.0, mat=cloud_mat("storm cloud night", light="#6E5A54", dark="#151214", eye=0.0, spiral=1.2))
    _lin_keys(st, "rotation_euler", lambda t: Euler((0, 0, -0.05 * t - 0.25 * max(0.0, t - s.T(0.4)) ** 2)), s, step=2)
    _key(st, "scale", [(0.0, (0.7, 0.7, 0.7)), (0.35, (0.7, 0.7, 0.7)), (0.95, (1.5, 1.5, 2.0)), (1.0, (1.5, 1.5, 2.0))], s)
    s._caused = getattr(s, "_caused", set()) | {st.name}
    for k, (u, dep, w, h) in enumerate(((0.7, 14.0, 3.6, 20.0), (0.9, 18.0, 2.2, 14.0), (0.5, 20.0, 2.2, 14.0))):
        p = s.at(u, dep, WL)
        FX.steam(base=tuple(p), w=w, h=h, keys=[(0.0, 0.0), (s.T(0.3 + 0.04 * k), 0.0), (s.T(0.5 + 0.04 * k), 1.0), (s.T(1.0), 1.0)],
                 lean=(0.2, 0.4), dens=8.0 if k == 0 else 5.0, seed=k, name=f"sea steam {k}", col=(1.0, 0.55, 0.3))
        s.glow(s.at(u, dep, WL + 0.5), power=600.0, col=(1.0, 0.4, 0.12), keys=[(0.0, 0.2), (0.3, 0.3), (0.55, 1.0), (1.0, 1.0)], r=2.0, name=f"sea heat glow {k}")
    for k, t in enumerate((0.42, 0.66, 0.86)):
        s.flash(s.at(0.5 + 0.15 * k, 50.0, 12.0), t, power=90000.0, col=(0.8, 0.85, 1.0), dur=0.25, r=5.0, name=f"lightning {k}")
    nm = ("hot sea cutaway", "hot sea surface line", "sea thermometer", "stone ledge", "hot sea", "hot bubble")
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.04, "look", Vector((hp.x, hp.y, WL - 0.3))), (0.06, "face", "determined"), (0.4, "look", Vector((hp.x, hp.y, WL - 0.6))), (0.42, "face", "surprised"),
           (0.58, "look", s.at(0.7, 30.0, 8.0)), (0.6, "face", "worried"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("at night the sea is cut open like a tank: Data, on the ledge at the waterline, pushes a big thermometer down into the water, which glows orange under the surface and red far down; the red shoots up the thermometer, and beyond him hot water pours up off the sea in orange columns into the dark storm overhead, which swells",
              _meshes(th) + _meshes(st), 0.12, 0.95, moves=[th])
    return s.done()


# ======================================================================================================= shot 5
def flag(name, w=0.26, h=0.26):
    """a hurricane warning flag: red, with a black square in its middle, on a pole clip at its left edge"""
    root = _E(name)
    LK.box(name + " cloth", (w / 2, 0, 0), (w, 0.01, h), _mat("flag red", "#C8221A", rough=0.85), bev=0.0, parent=root)
    LK.box(name + " square", (w / 2, -0.007, 0), (w * 0.38, 0.006, h * 0.38), _mat("flag black", "#121212", rough=0.85), bev=0.0, parent=root)
    LK.box(name + " square back", (w / 2, 0.007, 0), (w * 0.38, 0.006, h * 0.38), _mat("flag black", "#121212", rough=0.85), bev=0.0, parent=root)
    return root


def storm_icon(name, r=0.1):
    """a hurricane as a token: a thick disc of white-and-grey spiral cloud round a dark eye, faced to the lens"""
    root = _E(name)
    LK.cyl(name + " body", (0, 0, 0), r, 0.05, cloud_mat("icon cloud", light="#FFFFFF", dark="#5E6E80", eye=0.0, spiral=3.0), v=32, parent=root)
    LK.cyl(name + " eye", (0, 0, 0.026), r * 0.16, 0.004, _mat("icon eye", "#1B2633", rough=0.6), v=20, parent=root)
    return root


def shot5():
    """the morning after, on the broken sea wall with the town's intact houses down the shore behind: two tall glass
    columns stand side by side, each over a basin of sea. The left, 1970S, over cool blue water, holds one storm. The
    right, NOW, over red-hot water: two storms drop into it, then he lifts a third out of the hot basin at his side and
    drops it in; the stack climbs to three times the other, and he turns to the lens: is your coast next?"""
    s = D.Shot(globals(), "roofless_street_after_morning")
    s.sky("sunset", sun_az=-60)
    s.hero(u=0.8, height=0.3, face_v=0.42, cam_h=1.0, yaw=-26)
    rz = lambda x, y: 0.03 * FX.fbm(x * 0.5, y * 0.5, 5)
    s.ground("mud", area=(-40, 40, -6, 4.0), zfn=rz, step=0.3)
    yaw_c = math.atan2(s.rt.y, s.rt.x); rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    wall_c = s.at(0.5, 4.8); conc = FX.ph_mat("painted_plaster_wall", scale=1.2, tint="#9A9A94", name="sea wall concrete")
    sw = LK.box("sea wall", (wall_c.x, wall_c.y, -0.3), (40.0, 1.2, 0.9), conc, bev=0.03); sw.rotation_euler = (0, 0, yaw_c)
    cap = LK.box("sea wall cap", (wall_c.x, wall_c.y, 0.2), (40.0, 1.3, 0.1), _mat("wall cap", "#B8B6AE", rough=0.7), bev=0.02); cap.rotation_euler = sw.rotation_euler
    FX.water(area=(-400, 400, wall_c.y + 0.6, 600), z=-0.6, col="#2B5466", wave=0.45, drift=(0.15, 0.05), name="morning sea")
    walls = ("#E59A7A", "#7FB7A6", "#F1E2C0", "#E8C77A", "#9CC3E0")
    for i, (u, dep) in enumerate(((0.02, 9.0), (0.14, 11.5), (0.27, 14.0), (0.38, 17.0), (-0.1, 7.0))):   # the coast: houses still standing
        p = s.at(u, dep); p.z = rz(p.x, p.y) - 0.02
        shack(f"coast house {i}", p, RAD(-30 + 9 * i), wall=walls[i], seed=20 + i, roof=True)
    for k, (u, dep) in enumerate(((0.08, 13.0), (0.32, 19.0))):
        q = s.at(u, dep); q.z = rz(q.x, q.y); palm(f"coast palm {k}", q, h=2.6, seed=11 + k)
    # the two columns behind him, side by side: tall glass over a basin of sea each
    dD = (Vector(s.hand_point("L", "out", 0.0)) - s.C).dot(fh)
    glass = _mat("column glass", "#D8ECF4", rough=0.05)
    bsd = glass.node_tree.nodes.get("Principled BSDF")
    if bsd:
        bsd.inputs["Alpha"].default_value = 0.16
        try: glass.blend_method = 'BLEND'
        except Exception: pass
    rod = _mat("column rod", "#E8EEF2", rough=0.3, metal=0.6)
    R_ = 0.2; BASE = 0.34; TOP = 1.75
    def column(name, c, water_col, emit, plate_col, word):
        LK.box(name + " basin", (c.x, c.y, BASE / 2), (0.56, 0.56, BASE), _mat("basin steel", "#4A4F56", rough=0.4, metal=0.6), bev=0.015).rotation_euler = (0, 0, yaw_c)
        LK.box(name + " water", (c.x, c.y, BASE + 0.005), (0.44, 0.44, 0.02), _mat(name + " water", water_col, rough=0.1, emit=emit), bev=0.0).rotation_euler = (0, 0, yaw_c)
        LK.cyl(name + " glass", (c.x, c.y, (BASE + TOP) / 2), R_, TOP - BASE, glass, v=32)
        for j in range(4):
            a = math.pi / 4 + j * math.pi / 2; LK.cyl(name + " rod", (c.x + R_ * math.cos(a), c.y + R_ * math.sin(a), (BASE + TOP) / 2), 0.01, TOP - BASE, rod, v=8)
        for z in (BASE + 0.02, TOP):
            LK.cyl(name + " ring", (c.x, c.y, z), R_ + 0.015, 0.03, rod, v=32)
        pl = c - fh * 0.285
        LK.box(name + " plate", (pl.x, pl.y, BASE * 0.5), (0.5, 0.012, 0.2), _mat(name + " plate", plate_col, rough=0.5), bev=0.005).rotation_euler = (0, 0, yaw_c)
        LK.text(name + " word", word, (pl.x - fh.x * 0.008, pl.y - fh.y * 0.008, BASE * 0.5), 0.12, (RAD(90), 0, yaw_c), _mat("plate ink", "#111111", rough=0.5), extrude=0.002)
    ct = s.at(0.19, dD + 1.3); cn = s.at(0.46, dD + 1.3)
    column("then column", ct, "#2E7FC0", 0.8, "#F4F2EA", "1970s")
    column("now column", cn, "#FF5A1E", 3.0, "#F2C230", "NOW")
    s.glow((cn.x, cn.y, BASE + 0.3), power=20.0, col=(1.0, 0.35, 0.1), r=0.12, name="now glow")
    # the storms: the 1970s column holds one; in NOW three bubble up out of the red-hot water, one after another
    slot = lambda c, k: Vector((c.x, c.y, TOP - 0.2 - 0.36 * k))
    face = (RAD(90), 0, yaw_c)
    i0 = storm_icon("storm then 0", r=0.16); i0.location = slot(ct, 0); i0.rotation_euler = face
    nows = []
    for k, t0 in enumerate((0.12, 0.3, 0.48)):
        ic = storm_icon(f"storm now {k}", r=0.16); ic.rotation_euler = face
        b0 = Vector((cn.x, cn.y, BASE + 0.05))
        s.move(ic, [(0.0, tuple(b0), (90, 0, math.degrees(yaw_c))), (t0, tuple(b0), (90, 0, math.degrees(yaw_c))), (t0 + 0.12, tuple(slot(cn, k)), (90, 0, math.degrees(yaw_c) + 0)),
                    (t0 + 0.15, tuple(slot(cn, k) + Vector((0, 0, 0.03))), None), (t0 + 0.18, tuple(slot(cn, k)), None)], ease=True, by="water")
        s.appear(ic, t0); nows.append(ic)
        s.flash((cn.x, cn.y, BASE + 0.1), t0, power=60.0, col=(1.0, 0.5, 0.2), dur=0.3, r=0.1, name=f"bubble flash {k}")
    tagp = cn + rt * 0.33 - fh * 0.1
    tag = LK.box("times three tag", (tagp.x, tagp.y, TOP - 0.55), (0.4, 0.012, 0.24), _mat("tag yellow", "#F2C230", rough=0.5), bev=0.005)
    tag.rotation_euler = (0, 0, yaw_c)
    tw = LK.text("times three word", "x3", (tagp.x - fh.x * 0.008, tagp.y - fh.y * 0.008, TOP - 0.55), 0.18, (RAD(90), 0, yaw_c), _mat("plate ink", "#111111"), extrude=0.002)
    for o in (tag, tw): s.appear(o, 0.62)
    # the storm coming at the coast: a dark wall of cloud over the sea, right
    ic = nows[-1]; cn_ = cn
    nm = ["coast house", "coast palm", "mud ground", "morning sea", "sea wall", "sea wall cap", "then column", "now column", "storm then", "storm now", "times three"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", i0), (0.04, "face", "worried"), (0.14, "look", nows[0]), (0.32, "look", nows[1]), (0.34, "face", "surprised"),
           (0.5, "look", nows[2]), (0.52, "face", "alarmed"), (0.56, "step", (-0.06, -0.15), 0.9), (0.9, "look", "lens"), (0.91, "face", "worried")])
    s.happens("on the sea wall in front of the coast's houses, two tall glass columns stand side by side: 1970s over cool blue water holds one storm; NOW over red-hot water, and three storms bubble up out of the hot water one after another and stack in it, x3, while a dark storm wall rolls in over the sea",
              [x for o in nows for x in _meshes(o)], 0.1, 0.95, moves=nows)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
