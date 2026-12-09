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
    if roof:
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


def shot1():
    """inside the hurricane plane: a grey metal cabin with round windows full of storm cloud, a crew member in a flight
    suit at the radar console, and on the wall the big wind gauge. He presses the launch button; the sensor drops down
    its tube; the gauge needle whips round into the red as lightning flashes in the windows, and the cabin lurches,
    throwing the crew's cups and clipboard off the console"""
    s = D.Shot(globals(), "hurricane_plane_cabin_storm")
    room = s.room(floor="metal_plate_02", wall="painted_plaster_wall", tint="#A9AEB3", w=(-1.6, 2.6), d=(-3.6, 1.9), h=1.75, window=None,
                  sky="heavy", sun_az=-150, lamp=110.0, trim="#6E7378", floor_tile=0.8)
    s.hero(u=0.24, height=0.36, face_v=0.5, cam_h=0.9, yaw=22)
    by = 1.9                                                       # the back wall
    yaw_w = 0.0
    # the ribbed cabin: frames arching up the walls and over, and a cable tray
    rib = _mat("cabin rib", "#7E848A", rough=0.45, metal=0.6)
    for k in range(5):
        x = -1.2 + 0.95 * k
        LK.box(f"cabin rib {k}", (x, by - 0.05, 0.875), (0.06, 0.1, 1.75), rib, bev=0.01)
    LK.box("cable tray", (0.5, by - 0.12, 1.62), (4.2, 0.12, 0.06), _mat("cable tray", "#3A3E44", rough=0.6), bev=0.01)
    # the big window: the hurricane's wall and the plane's wing, rolling over in the lurch
    wp = wall_pt(s, 0.5, 0.62, by - 0.03)
    win, view = plane_window(s, "plane window", wp, 0.36, flashes=(0.1, 0.56, 0.8), roll=(0.55, 0.95))
    # overhead: stowage bins and ducting fill the cabin's ceiling, grab straps hang and swing in the lurch
    bin_m = _mat("stowage bin", "#C9CCCF", rough=0.5); duct = _mat("duct silver", "#A4A9AE", rough=0.35, metal=0.7)
    LK.box("stowage bins", (0.5, by - 0.26, 1.6), (4.2, 0.46, 0.3), bin_m, bev=0.02)
    for k in range(6): LK.box(f"bin seam {k}", (-1.3 + 0.75 * k, by - 0.495, 1.6), (0.015, 0.01, 0.28), _mat("bin seam", "#7A7F85", rough=0.5), bev=0.0)
    for k in range(5): LK.box(f"bin latch {k}", (-0.95 + 0.75 * k, by - 0.5, 1.5), (0.08, 0.012, 0.03), _mat("bin latch", "#2B2E33", rough=0.4), bev=0.004)
    LK.cyl("ceiling duct", (0.5, by - 0.9, 1.68), 0.07, 4.2, duct, rot=(0, RAD(90), 0), v=16)
    for k, x in enumerate((0.35, 1.25)):
        sw = _E(f"grab strap pivot {k}", loc=(x, by - 0.9, 1.62))
        LK.box(f"grab strap {k}", (0, 0, -0.14), (0.035, 0.012, 0.28), _mat("strap yellow", "#D8A42A", rough=0.7), bev=0.003, parent=sw)
        LK.cyl(f"grab handle {k}", (0, 0, -0.3), 0.012, 0.11, _mat("strap handle", "#22252A", rough=0.5), rot=(0, RAD(90), 0), v=8, parent=sw)
        _lin_keys(sw, "rotation_euler", lambda t, k=k: Euler((0, RAD(30) * math.exp(-1.6 * max(0.0, t - s.T(0.56))) * math.sin(7 * max(0.0, t - s.T(0.56)) + k) * (t > s.T(0.56)), 0)), s, step=1)
        s._caused = getattr(s, "_caused", set()) | {sw.name}
    # the radar console along the back wall, the crew member at it, the loose things on it
    cm = FX.ph_mat("metal_plate_02", scale=0.5, tint="#5C6168", name="console metal")
    cx0 = -1.3
    LK.box("radar console", (cx0 + 0.6, by - 0.32, 0.38), (1.3, 0.5, 0.76), cm, bev=0.015)
    scr = _mat("radar screen", "#0F3A22", rough=0.2, emit=2.5)
    for j in range(2):
        LK.box(f"radar screen {j}", (cx0 + 0.3 + 0.6 * j, by - 0.1, 1.0), (0.46, 0.04, 0.34), scr, bev=0.01)
        LK.box(f"screen bezel {j}", (cx0 + 0.3 + 0.6 * j, by - 0.08, 1.0), (0.52, 0.03, 0.4), _mat("bezel", "#1E2125", rough=0.4), bev=0.01)
    crew = person("flight crew", "#5E6A4A", pants="#5E6A4A", h=1.22); crew.location = (cx0 + 0.95, by - 0.82, 0.0); crew.rotation_euler = (0, 0, RAD(160))
    loose = []
    cup_m = _mat("cup white", "#ECEAE4", rough=0.4)
    shelf_m = _mat("shelf grey", "#4A4F56", rough=0.5, metal=0.4)
    sh0 = Vector((1.65, by - 0.28, 0.0))
    LK.box("crew shelf", (sh0.x, sh0.y, 0.36), (0.75, 0.42, 0.72), cm, bev=0.012)
    for j, (dx, kind) in enumerate(((-0.3, "cup"), (-0.05, "cup"), (0.22, "clip"))):
        p = Vector((sh0.x + dx, sh0.y - 0.05, 0.72))
        if kind == "cup": o = LK.cyl(f"loose cup {j}", (p.x, p.y, p.z + 0.06), 0.045, 0.12, cup_m, v=20)
        else: o = s.model("clipboard", at=(p.x, p.y, p.z + 0.005), yaw=20, scale=1.3, name="loose clipboard")
        loose.append((o, p))
    # the cabin's kit: equipment racks with dials and lamps, an oxygen bottle, cables
    rack_m = _mat("rack black", "#22252A", rough=0.5); led = _mat("rack led", "#3CFF7A", rough=0.3, emit=4.0); amber = _mat("rack amber", "#FFB02A", rough=0.3, emit=4.0)
    rnd0 = random.Random(2)
    for k, x in enumerate((2.3,)):
        LK.box(f"equipment rack {k}", (x, by - 0.2, 0.75), (0.5, 0.36, 1.5), rack_m, bev=0.01)
        for j in range(6):
            LK.box(f"rack unit {k}{j}", (x, by - 0.39, 0.2 + 0.22 * j), (0.44, 0.02, 0.16), _mat("rack face", "#3A3E45", rough=0.4), bev=0.004)
            for q in range(3):
                LK.sph(f"rack lamp {k}{j}{q}", (x - 0.15 + 0.1 * q, by - 0.405, 0.24 + 0.22 * j), 0.012, led if rnd0.random() < 0.6 else amber, seg=8, ring=6)
    LK.cyl("oxygen bottle", (2.45, by - 0.65, 0.4), 0.09, 0.8, _mat("oxygen green", "#2F6B3E", rough=0.4), v=20)
    for k in range(4):
        LK.cyl(f"cable run {k}", (0.5, by - 0.06, 1.45 - 0.05 * k), 0.012, 4.0, _mat("cable", "#1A1A1A", rough=0.6), rot=(0, RAD(90), 0), v=8)
    # the launch panel at his hand and the sensor tube beside it
    hp = s.hand_point("R", (0.5, 0.9, -0.42), 0.0)
    pb = Vector((hp.x, hp.y, 0)); top = hp.z - 0.035
    LK.box("launch panel", (pb.x, pb.y, top / 2), (0.12, 0.12, top), cm, bev=0.01)
    LK.box("launch pad", (pb.x, pb.y, top + 0.012), (0.14, 0.14, 0.024), _mat("pad black", "#1C1D20", rough=0.4), bev=0.006)
    btn = LK.cyl("launch button", (pb.x, pb.y, top + 0.034), 0.035, 0.022, _mat("button red", "#D2302A", rough=0.35, emit=0.8), v=20)
    tp = s.at(0.05, 2.3)
    tube_m = _mat("tube steel", "#9AA0A6", rough=0.3, metal=0.9)
    LK.cyl("launch tube", (tp.x, tp.y, 0.55), 0.07, 1.1, tube_m, v=24)
    LK.cyl("launch tube collar", (tp.x, tp.y, 1.08), 0.09, 0.05, _mat("collar yellow", "#E0B22A", rough=0.4), v=24)
    sonde = _E("dropsonde", loc=(tp.x, tp.y, 1.22))
    LK.cyl("dropsonde body", (0, 0, 0), 0.05, 0.26, _mat("sonde white", "#F0EFEA", rough=0.4), v=20, parent=sonde)
    LK.cyl("dropsonde chute pack", (0, 0, 0.15), 0.052, 0.05, _mat("sonde orange", "#E2641E", rough=0.6), v=20, parent=sonde)
    s.move(sonde, [(0.0, tuple(sonde.location), None), (0.33, tuple(sonde.location), None), (0.42, (tp.x, tp.y, 0.3), None)], ease=False, by="machine")
    s.appear(sonde, 0.42, show=False)
    # the gauge on the back wall: it whips round into the red
    gc = wall_pt(s, 0.84, 0.6, by - 0.06)
    g, needle, reading = dial(s, "wind gauge", gc, 0.3, yaw_w, 0.36, 0.56)
    # the wall is riveted panels with placards and an extinguisher
    pan = _mat("wall panel", "#9DA2A7", rough=0.5, metal=0.3); riv = _mat("rivet", "#6A6F74", rough=0.4, metal=0.7)
    for k, (u, v, w_, h_) in enumerate(((0.3, 0.42, 0.5, 0.4), (0.7, 0.78, 0.4, 0.25), (0.98, 0.7, 0.4, 0.5))):
        q = wall_pt(s, u, v, by - 0.03); LK.box(f"wall panel {k}", tuple(q), (w_, 0.02, h_), pan, bev=0.006)
        for j in range(4): LK.sph(f"wall rivet {k}{j}", (q.x + (w_ / 2 - 0.03) * (1 if j % 2 else -1), q.y - 0.012, q.z + (h_ / 2 - 0.03) * (1 if j < 2 else -1)), 0.008, riv, seg=8, ring=6)
    q = wall_pt(s, 0.3, 0.42, by - 0.05); LK.text("wall placard", "DROP ZONE", (q.x, q.y - 0.01, q.z), 0.06, (RAD(90), 0, 0), _mat("placard ink", "#C8281E", rough=0.5))
    q = wall_pt(s, 0.98, 0.42, by - 0.05); LK.cyl("fire extinguisher", (q.x, q.y - 0.08, q.z), 0.06, 0.36, _mat("extinguisher red", "#C02A20", rough=0.35), v=16)
    s.appear(reading, 0.54)
    # the lurch: lamp flicker, the lens jolts, the cups and the clipboard leap off the console and crash down
    lamp = room["lamp"]; ld = lamp.data; e0 = ld.energy
    for f in range(1, s.NF + 1):
        x = (f - 1) / D.FPS; dt = x - s.T(0.56)
        ld.energy = e0 * (1.0 if dt < 0 or dt > 0.9 else (0.6 if int(dt * 14) % 2 else 1.0)); ld.keyframe_insert("energy", frame=f)
    s.shake(0.56, amp=0.045, dur=1.2); s.shake(0.8, amp=0.025, dur=0.6)
    rnd = random.Random(4)
    for j, (o, p) in enumerate(loose):
        up = Vector((p.x + rnd.uniform(-0.1, 0.1), p.y - 0.3, p.z + 0.62 + 0.1 * j))
        hang = up + Vector((rnd.uniform(-0.08, 0.08), -0.08, 0.06))
        end = Vector((p.x + rnd.uniform(-0.25, 0.15), p.y - 0.75 - 0.15 * j, 0.05))
        o0 = Vector(o.location); r1 = (rnd.uniform(-80, 80), rnd.uniform(-90, 90), 30)
        s.move(o, [(0.0, tuple(o0), None), (0.56, tuple(o0), None), (0.63, tuple(up), r1), (0.71, tuple(hang), (r1[0] + 60, r1[1] - 40, 50))], ease=True, by="slide")
        s.fall(o, hang, end, 0.71, 0.8, spin=(rnd.uniform(-200, 200), rnd.uniform(-200, 200), 40), bounce=0.04)
    s.press(btn, [0.32], side="R", depth=0.01, hover=0.03, lift=0.06, lead=0.9)
    pairs = ["loose cup", "loose clipboard", "radar console", "crew shelf", "room floor", "dropsonde", "launch tube", "launch tube collar", "plane window", "porthole",
             "stowage bins", "bin seam", "bin latch", "ceiling duct", "grab strap", "grab handle", "cabin rib", "cable tray", "equipment rack", "rack unit", "rack lamp", "wind gauge", "wall panel", "wall rivet", "wall placard", "fire extinguisher"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs) + ("launch button:launch pad", "launch pad:launch panel", "wind gauge:cabin rib", "cabin rib:wind gauge",
                                                                  "porthole:cabin rib", "cabin rib:porthole", "flight crew:room floor", "flight crew:radar console")
    s.act([(0.02, "look", btn), (0.04, "face", "determined"), (0.42, "look", g, 0.5), (0.44, "face", "surprised"), (0.57, "face", "alarmed"),
           (0.64, "step", (0.02, -0.17), 1.0), (0.86, "look", "lens", 0.5), (0.88, "face", "worried")])
    s.happens("inside a hurricane hunter plane in the storm, Data presses the red launch button, the white sensor drops down its tube, the big wind gauge on the wall whips round into the red to the record 252, lightning flashes in the round windows and the cabin lurches, throwing the cups and the clipboard off the console",
              _meshes(btn) + _meshes(sonde) + _meshes(g) + [o for o, _ in loose], 0.2, 0.9, moves=[sonde] + [o for o, _ in loose])
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """the Jamaican shore at landfall under a black sky: a row of bright little houses with zinc roofs along a sandy
    road, palms, the sea behind running in white waves, driving rain. The wind comes: the palms bend flat, and the roofs
    tear off one after another and tumble through the air, the nearest one over his head as he ducks away"""
    s = D.Shot(globals(), "jamaica_black_river_landfall")
    s.sky("heavy", sun_az=-80, strength=0.9)
    s.hero(u=0.2, height=0.34, face_v=0.46, cam_h=0.5, yaw=26)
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
    walls = ("#E8C77A", "#7FB7A6", "#E59A7A", "#F1E2C0", "#9CC3E0", "#D9A3C0")
    houses = []
    for i, (u, dep) in enumerate(((0.47, 4.4), (0.83, 4.7), (0.28, 6.8), (0.64, 6.6), (0.98, 7.0), (0.47, 9.2))):
        p = s.at(u, dep); p.z = rz(p.x, p.y) - 0.02
        houses.append(shack(f"shore house {i}", p, RAD(-14 + 7 * i), w=1.25, wall=walls[i], seed=i))
    palms = []
    for k, (u, dep, h) in enumerate(((1.02, 3.6, 2.4), (0.9, 10.5, 2.8), (0.16, 11.0, 2.6), (0.55, 12.5, 3.0))):
        p = s.at(u, dep); p.z = rz(p.x, p.y)
        root, hg, fr = palm(f"palm {k}", p, h=h, seed=k); root.rotation_euler = (0, 0, math.atan2(s.rt.y, s.rt.x) + RAD(180))
        bend(s, hg, fr, 0.08, 0.4, deg=46.0 + 6 * (k % 2), seed=k); palms.append(root)
    # the roofs go: each lifts at its windward edge, flips and flies off to the left, the nearest over his head
    rnd = random.Random(7); flying = []
    lft = Vector((-s.rt.x, -s.rt.y, 0)).normalized(); fwd = Vector((s.fw.x, s.fw.y, 0)).normalized()
    for i, (hr, sh) in enumerate(houses):
        if sh is None: continue
        bpy.context.view_layer.update()
        w0 = sh.matrix_world.translation.copy(); e0 = sh.matrix_world.to_euler()
        sh.parent = None; sh.location = w0; sh.rotation_euler = e0
        t0 = 0.1 + 0.06 * [1, 3, 0, 2, 4, 5][i]
        far = 9.0 + 2.0 * i
        peel = [(t0 + 0.05, w0 + Vector((0, 0, 0.14)), (-38, 4, 0)), (t0 + 0.1, w0 + Vector((0, 0, 0.55)) + lft * 0.3, (-95, 14, 10))]   # it PEELS: the far edge lifts on the near one, stands up, then goes
        if i == 0:                                                # the nearest flies over him, toward the lens, left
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
    sp = s.at(0.72, 2.0); sp.z = rz(sp.x, sp.y)
    sign_m = _mat("sign green", "#1F4A32", rough=0.7); post_m = _mat("sign post", "#5A4632", rough=0.85)
    for k, du in enumerate((-0.42, 0.42)):
        q = sp + s.rt * du; LK.box(f"town sign post {k}", (q.x, q.y, 0.25), (0.07, 0.07, 0.5), post_m, bev=0.008)
    hinge = _E("town sign hinge", loc=tuple(sp + s.rt * 0.42 + Vector((0, 0, 0.42))))
    hinge.rotation_euler = (0, 0, math.atan2(s.rt.y, s.rt.x))
    LK.box("town sign board", (-0.42, -0.05, 0.0), (0.86, 0.03, 0.3), sign_m, bev=0.01, parent=hinge)
    LK.text("town sign words", "BLACK RIVER", (-0.42, -0.068, 0.0), 0.12, (RAD(90), 0, 0), _mat("sign white", "#F2F2EC", rough=0.5, emit=0.3), parent=hinge)
    _lin_keys(hinge, "rotation_euler", lambda t: Euler((RAD(4) * math.sin(5 * t), RAD(-9 - 7 * min(1.0, t / max(1e-6, s.T(0.3)))) + RAD(5) * math.sin(13 * t + 1), math.atan2(s.rt.y, s.rt.x))), s, step=1)
    s._caused = getattr(s, "_caused", set()) | {hinge.name}
    s.shake(0.3, amp=0.02, dur=1.4)
    for k, t in enumerate((0.05, 0.3, 0.62)):
        s.flash(s.at(0.55 + 0.2 * k, 40.0, 14.0), t, power=60000.0, col=(0.85, 0.9, 1.0), dur=0.3, r=6.0, name=f"lightning {k}")
    s.glow(s.at(0.1, 1.2, 1.2), power=25.0, col=(0.8, 0.85, 1.0), r=0.5, name="storm fill")
    for k, (u, dep, t) in enumerate(((0.55, 5.5, 0.28), (0.8, 7.0, 0.32), (1.0, 6.3, 0.42))):
        s.dust(s.at(u, dep, 0.9), t, w=1.8, h=1.0, dur=1.4, col=(0.78, 0.8, 0.82), dens=0.8, seed=k)
    pairs = ["zinc roof", "shore house", "palm", "shore ground", "sand ground", "rain sheet", "storm sea", "town sign"]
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
    # the day board beside him: a big flip sign on its post reading DAY 1; he presses its button and a day later
    # the flap drops over it: DAY 2
    hp0 = s.hand_point("R", (0.62, 0.8, -0.4), 0.2)
    fh3 = Vector((s.fw.x, s.fw.y, 0)).normalized(); q = s.at(0.66, (Vector(hp0) - s.C).dot(fh3) + 0.7)
    yaw_b = math.atan2(s.rt.y, s.rt.x)
    board_m = _mat("day board white", "#F4F2EA", rough=0.5); frame_m = _mat("day board frame", "#26292E", rough=0.4, metal=0.5)
    ink = _mat("day ink", "#16181B", rough=0.5); red = _mat("day red", "#C8281E", rough=0.5)
    LK.box("day board post", (q.x, q.y, 0.53), (0.07, 0.07, 1.06), steel, bev=0.008)
    LK.box("day board foot", (q.x, q.y, 0.02), (0.3, 0.3, 0.04), steel, bev=0.008)
    brd = _E("day board", loc=(q.x, q.y, 1.24)); brd.rotation_euler = (0, 0, yaw_b)
    BW, BH = 0.5, 0.36
    LK.box("day board frame", (0, 0.0, 0), (BW + 0.06, 0.05, BH + 0.06), frame_m, bev=0.01, parent=brd)
    LK.box("day board face", (0, -0.027, 0), (BW, 0.006, BH), board_m, bev=0.0, parent=brd)
    LK.text("day board day 1", "DAY 1", (0, -0.032, -0.02), 0.13, (RAD(90), 0, 0), ink, extrude=0.004, parent=brd)
    LK.box("day board top", (0, -0.031, BH / 2 - 0.05), (BW, 0.004, 0.07), red, bev=0.0, parent=brd)
    fl = _E("day board flap hinge", parent=brd, loc=(0, -0.05, BH / 2 + 0.005)); fl.rotation_euler = (RAD(92), 0, 0)
    LK.box("day board flap", (0, 0, -BH / 2), (BW, 0.008, BH), board_m, bev=0.0, parent=fl)
    LK.box("day board flap top", (0, -0.005, -0.05), (BW, 0.004, 0.07), red, bev=0.0, parent=fl)
    LK.text("day board day 2", "DAY 2", (0, -0.006, -BH / 2 - 0.02), 0.13, (RAD(90), 0, 0), red, extrude=0.004, parent=fl)
    fl0 = tuple(fl.location)
    s.move(fl, [(0.0, fl0, (92, 0, 0)), (0.78, fl0, (92, 0, 0)), (0.86, fl0, (-4, 0, 0)), (0.9, fl0, (2, 0, 0)), (1.0, fl0, (0, 0, 0))], ease=True, by="machine")
    # the button box on the post at his hand: he presses it and the clock runs
    LK.box("day board button box", (hp0.x, hp0.y, hp0.z - 0.08), (0.12, 0.12, 0.12), frame_m, bev=0.01)
    btn = LK.cyl("day board button", (hp0.x, hp0.y, hp0.z - 0.08 + 0.06 + 0.011), 0.035, 0.022, _mat("button green", "#2AA84A", rough=0.35, emit=0.8), v=20)
    arm = Vector(q) - Vector((hp0.x, hp0.y, 0))
    LK.box("day board button arm", ((q.x + hp0.x) / 2, (q.y + hp0.y) / 2, hp0.z - 0.08), (arm.length, 0.04, 0.04), steel, bev=0.004,
           ).rotation_euler = (0, 0, math.atan2(arm.y, arm.x))
    s.press(btn, [0.3], side="R", depth=0.01, hover=0.03, lift=0.06, lead=0.9)
    # the storm on the sea far below: a loose swirl that spins up into a monster
    c = s.at(0.62, 140.0, SEA + 1.0)
    st = storm("hurricane melissa", c, 1.0, 1.0, mat=cloud_mat("storm cloud", light="#F2F3F4", dark="#6A717A", eye=0.07))
    def grow(t):
        x = max(0.0, min(1.0, (t - s.T(0.3)) / (s.T(0.86) - s.T(0.3)))); e = x * x * (3 - 2 * x)
        return Vector((12 + 58 * e, 12 + 58 * e, 3 + 22 * e))
    _lin_keys(st, "scale", grow, s, step=2)
    _lin_keys(st, "location", lambda t: Vector(c) + Vector((0, 0, 0.62 * grow(t).x)), s, step=2)     # the eye stays above the sea as it grows
    s._caused = getattr(s, "_caused", set()) | {st.name}
    def spin(t):
        x = max(0.0, min(1.0, (t - s.T(0.3)) / (s.T(0.86) - s.T(0.3))))
        return Euler((0, 0, -(0.1 * t + 2.2 * (x ** 2) * s.T(0.86))))
    st.rotation_euler = (RAD(55), 0, 0)                                  # its face tipped up toward the lens, so the spiral and the eye read
    _lin_keys(st.children[0], "rotation_euler", spin, s, step=2)
    weak = label(s, "storm tag weak", "WEAK", 0.66, 0.53, depth=40.0, frac=0.05)
    cat5 = label(s, "storm tag cat 5", "CAT 5", 0.3, 0.92, depth=40.0, frac=0.075, col="#FFD23A")
    for o in weak: s.appear(o, 0.55, show=False)
    for o in cat5: s.appear(o, 0.84)
    s.touch = ("tower leg:tower deck", "tower deck:tower leg",
               "rail post:deck rail", "deck rail:rail post", "rail post:deck rail low", "deck rail low:rail post", "rail post:tower deck", "rail post:deck rail back", "deck rail back:rail post",
               "deck rail:deck rail back", "deck rail back:deck rail", "deck rail low:deck rail back", "tower brace:tower leg", "tower leg:tower brace", "tower leg:open sea", "open sea:tower leg",
               "weather mast:tower deck", "anemometer arm:weather mast", "anemometer cup:anemometer arm", "anemometer arm:anemometer cup", "anemometer arm:anemometer arm", "weather mast:anemometer arm",
               ) + tuple(f"{x}:{y}" for x in ("day board", "tower deck", "deck rail", "rail post") for y in ("day board", "tower deck", "deck rail", "rail post"))
    s.act([(0.05, "look", btn), (0.08, "face", "determined"), (0.42, "look", st), (0.44, "face", "surprised"), (0.6, "face", "alarmed"),
           (0.64, "step", (0.04, -0.16), 0.9), (0.8, "look", brd), (0.9, "look", "lens"), (0.92, "face", "worried")])
    s.happens("on the top deck of an offshore weather tower high over a calm sunny sea, Data presses the button on a big DAY 1 board; far below a small loose swirl of cloud tagged WEAK spins faster and faster and swells into a vast hurricane with a clear eye, tagged CAT 5, and he stumbles back as the board flips to DAY 2",
              _meshes(btn) + _meshes(st) + _meshes(fl), 0.25, 0.95, moves=[fl])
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
    """night on a wooden dock over a dark sea that glows orange-hot under its surface; above, the storm's spiral wall
    of cloud turns, lit by lightning. He lowers a long thermometer into the water; its red shoots up the tube; steam
    pours off the hot sea and is sucked up in a spinning column into the storm, which swells and turns faster"""
    s = D.Shot(globals(), "warm_sea_pump_dock_night")
    s.sky("night", sun_az=-120)
    s.hero(u=0.26, height=0.25, face_v=0.74, cam_h=0.45, yaw=24)
    s.act([(0.0, "step", (0.07, -0.16), 0.9)])
    dk = FX.ph_mat("wood_floor_deck", scale=0.8, tint="#8A7A68", name="dock deck"); pm = _mat("dock pile", "#3E3226", rough=0.85)
    hp = s.hand_point("R", (0.4, 0.95, -0.45), 0.2)
    edge_x = hp.x - 0.1                                                     # the deck stops just short of where the thermometer goes in
    LK.box("dock deck", ((edge_x - 4.0) / 2, -0.6, -0.04), (edge_x + 4.0, 6.0, 0.08), dk, bev=0.01)
    for y in (0.6, 2.2): LK.cyl("dock pile", (edge_x - 0.12, y, -0.5), 0.09, 1.2, pm, v=14)
    # a dock lantern on its post behind him lights him; the hot sea lights him from below
    lp = Vector((edge_x - 0.9, 0.9, 0.0))
    LK.cyl("lantern post", (lp.x, lp.y, 0.6), 0.04, 1.2, pm, v=12)
    s.model("Lantern_01", at=(lp.x, lp.y - 0.06, 1.2), scale=1.2, name="dock lantern")
    s.glow((lp.x, lp.y - 0.25, 1.25), power=90.0, col=(1.0, 0.76, 0.5), r=0.15, name="lantern light")
    s.glow(tuple(s.C + s.fw * 0.7 + s.up * 0.35 - s.rt * 0.3), power=45.0, col=(0.9, 0.93, 1.0), r=0.6, name="key on him")
    s.glow((hp.x + 0.3, hp.y - 0.6, -0.1), power=30.0, col=(1.0, 0.4, 0.12), keys=[(0.0, 0.2), (0.3, 0.3), (0.55, 1.0), (1.0, 1.0)], r=0.3, name="sea glow on him")
    # the sea, hot under its surface
    fh0 = Vector((s.fw.x, s.fw.y, 0)).normalized(); dth0 = (Vector(hp) - s.C).dot(fh0); y_cut = (s.C + fh0 * (dth0 + 0.16)).y
    sea = FX.water(area=(-200, 200, y_cut + 0.05, 260), z=-0.42, col="#1A2226", wave=0.5, drift=(0.25, 0.1), name="hot sea")
    m = sea["mat"]; bsdf = m.node_tree.nodes["Principled BSDF"]
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.32, 0.06, 1)
        es = bsdf.inputs["Emission Strength"]
        for f in range(1, s.NF + 1):
            x = (f - 1) / D.FPS; es.default_value = 0.05 + 0.5 * max(0.0, min(1.0, (x - s.T(0.2)) / max(1e-6, s.T(0.55) - s.T(0.2)))); es.keyframe_insert("default_value", frame=f)
    for k, (u, dep) in enumerate(((0.6, 6.0), (0.85, 10.0), (0.4, 14.0))):
        s.glow(s.at(u, dep, -0.2), power=260.0, col=(1.0, 0.38, 0.1), keys=[(0.0, 0.15), (0.2, 0.2), (0.55, 1.0), (1.0, 1.0)], r=2.0, name=f"sea heat glow {k}")
    # the thermometer: lowered into the water, its red climbs
    th, col = thermometer("sea thermometer", L=1.15)
    th.location = s.hand_point("R", (0.35, 0.95, 0.05), 0.12)
    s.handle(th, [(0.12, Vector(th.location)), (0.28, (0.4, 0.95, -0.45)), (1.0, (0.4, 0.95, -0.45))], side="R", back=None, both=False, under=0.0, lead=0.6)
    # the sea cut open in front of him: below the surface it glows orange, then red, layer under layer, far down
    fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); dth = (Vector(hp) - s.C).dot(fh)
    cut = s.C + fh * (dth + 0.16); cut.z = 0
    slab = LK.box("hot sea cutaway", (cut.x + fh.x * 3.0, cut.y + fh.y * 3.0, -0.43 - 0.9), (40.0, 6.0, 1.8), deep_mat(), bev=0.0)
    slab.rotation_euler = (0, 0, math.atan2(s.rt.y, s.rt.x)); slab.visible_shadow = False
    sl = LK.box("hot sea surface line", (cut.x, cut.y, -0.43), (40.0, 0.04, 0.025), _mat("surface line", "#FFE2A8", rough=0.3, emit=3.0), bev=0.0)
    sl.rotation_euler = slab.rotation_euler
    hot = label(s, "deep tag", "HOT, FAR DOWN", 0.74, 0.22, depth=dth + 0.12, frac=0.04, col="#FFF4E0")
    for k, (u, dep) in enumerate(((0.55, 7.0), (0.92, 11.0))):
        s.model("ocean_buoy", at=tuple(s.at(u, dep, -0.5)), scale=0.9, name=f"sea buoy {k}")
    _key(col, "scale", [(0.0, (1, 1, 0.12)), (0.28, (1, 1, 0.12)), (0.5, (1, 1, 1.0)), (1.0, (1, 1, 1.02))], s)
    # the storm above, and the steam it pulls off the sea
    st = storm("hurricane melissa", s.at(0.62, 60.0, 14.0), 70.0, 10.0, mat=cloud_mat("storm cloud night", light="#8A6A5E", dark="#1E1A1C", eye=0.0, spiral=1.2))
    st.scale = (1.0, 1.0, 1.0)
    _lin_keys(st, "rotation_euler", lambda t: Euler((0, 0, -0.05 * t - 0.25 * max(0.0, t - s.T(0.4)) ** 2)), s, step=2)
    _key(st, "scale", [(0.0, (0.8, 0.8, 0.8)), (0.35, (0.8, 0.8, 0.8)), (0.95, (1.5, 1.5, 2.0)), (1.0, (1.5, 1.5, 2.0))], s)
    s._caused = getattr(s, "_caused", set()) | {st.name}
    for k, (u, dep, w, h) in enumerate(((0.64, 8.0, 3.2, 14.0), (0.82, 12.0, 1.8, 9.0), (0.48, 14.0, 1.8, 9.0))):
        p = s.at(u, dep, -0.42)
        FX.steam(base=tuple(p), w=w, h=h, keys=[(0.0, 0.0), (s.T(0.3 + 0.04 * k), 0.0), (s.T(0.5 + 0.04 * k), 1.0), (s.T(1.0), 1.0)],
                 lean=(0.2, 0.4), dens=7.0 if k == 0 else 4.0, seed=k, name=f"sea steam {k}", col=(1.0, 0.62, 0.42))
    for k, t in enumerate((0.42, 0.66, 0.86)):
        s.flash(s.at(0.5 + 0.15 * k, 50.0, 12.0), t, power=90000.0, col=(0.8, 0.85, 1.0), dur=0.25, r=5.0, name=f"lightning {k}")
    s.touch = ("sea thermometer:hot sea", "hot sea:sea thermometer", "dock pile:hot sea", "hot sea:dock pile", "dock pile:dock deck", "dock deck:dock pile") + tuple(
        f"{x}:{y}" for x in ("hot sea cutaway", "hot sea surface line", "sea thermometer", "dock pile", "dock deck", "hot sea", "sea buoy") for y in ("hot sea cutaway", "hot sea surface line", "sea thermometer", "dock pile", "dock deck", "hot sea"))
    s.act([(0.08, "look", Vector((hp.x, hp.y, -0.4))), (0.1, "face", "determined"), (0.44, "look", th), (0.46, "face", "surprised"),
           (0.6, "look", s.at(0.62, 40.0, 10.0)), (0.62, "face", "worried"), (0.88, "look", "lens"), (0.9, "face", "worried")])
    s.happens("at night on a wooden dock Data lowers a long thermometer into the dark sea, which glows orange-hot under its surface; the red in the thermometer shoots up the tube, steam pours off the hot water and is sucked up into the spinning storm overhead, which swells and turns faster",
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


def shot5():
    """the morning after, on the broken concrete sea wall at the end of the wrecked street (two roofless houses behind,
    torn zinc on the wall); the open sea fills the view, and the sky over it is split in two. Left, faded: 1970s, one
    storm. Right, hot: NOW, and over a glowing orange sea the storms pop up one, two, three. He presses the button on the
    storm siren at his side, its red lamp spins, and he turns to the lens: is your coast next?"""
    s = D.Shot(globals(), "roofless_street_after_morning")
    s.sky("sunset", sun_az=-60)
    s.hero(u=0.42, height=0.3, face_v=0.36, cam_h=1.0, yaw=20)
    rz = lambda x, y: 0.03 * FX.fbm(x * 0.5, y * 0.5, 5)
    s.ground("mud", area=(-40, 40, -6, 4.0), zfn=rz, step=0.3)
    fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    wall_c = s.at(0.5, 4.6); conc = FX.ph_mat("painted_plaster_wall", scale=1.2, tint="#9A9A94", name="sea wall concrete")
    sw = LK.box("sea wall", (wall_c.x, wall_c.y, -0.3), (40.0, 1.2, 0.9), conc, bev=0.03); sw.rotation_euler = (0, 0, math.atan2(s.rt.y, s.rt.x))
    cap = LK.box("sea wall cap", (wall_c.x, wall_c.y, 0.2), (40.0, 1.3, 0.1), _mat("wall cap", "#B8B6AE", rough=0.7), bev=0.02); cap.rotation_euler = sw.rotation_euler
    for k, u in enumerate((0.1, 0.62, 0.95)):                               # the broken railing: some posts bent, a gap
        q = s.at(u, 4.6); rp = LK.box(f"rail post {k}", (q.x, q.y, 0.65), (0.05, 0.05, 0.8), _mat("rail rust", "#7A4A32", rough=0.7, metal=0.5), bev=0.006)
        rp.rotation_euler = (RAD([0, 18, -8][k]), RAD([0, 6, 12][k]), 0)
    FX.water(area=(-400, 400, wall_c.y + 0.6, 600), z=-0.6, col="#2B5466", wave=0.45, drift=(0.15, 0.05), name="morning sea")
    walls = ("#E59A7A", "#7FB7A6")
    for i, (u, dep) in enumerate(((-0.05, 2.6), (0.1, 3.6))):
        p = s.at(u, dep); p.z = rz(p.x, p.y) - 0.02
        shack(f"roofless house {i}", p, RAD(-30 + 20 * i), wall=walls[i], seed=10 + i, roof=False)
    zm = FX.ph_mat("corrugated_iron_02", scale=0.5, tint="#9EA3A6", name="zinc roof", rough=0.45)
    rnd = random.Random(5)
    for k, (u, dep) in enumerate(((0.75, 2.4), (0.95, 3.4), (0.25, 1.9))):    # torn roofing lying in the mud
        p = s.at(u, dep); p.z = rz(p.x, p.y) + 0.03
        o = LK.box(f"torn zinc {k}", tuple(p), (rnd.uniform(0.7, 1.0), rnd.uniform(0.5, 0.7), 0.02), zm, bev=0.004)
        o.rotation_euler = (RAD(rnd.uniform(-8, 8)), RAD(rnd.uniform(-10, 10)), RAD(rnd.uniform(0, 180)))
    # the storm siren at his side: a squat yellow box, a red button on top, a red lamp that spins once he presses it
    hp = s.hand_point("R", (0.55, 0.85, -0.42), 0.15)
    box_h = hp.z - 0.03
    out = Vector((hp.x, hp.y, 0)).normalized(); bc = Vector((hp.x, hp.y, 0)) + out * 0.1
    LK.box("siren box", (bc.x, bc.y, box_h / 2), (0.16, 0.2, box_h), _mat("siren yellow", "#E2B42A", rough=0.45), bev=0.012).rotation_euler = (0, 0, math.atan2(out.y, out.x))
    LK.box("siren stripe", (bc.x, bc.y, box_h * 0.35), (0.165, 0.205, 0.05), _mat("siren black", "#1A1A1A", rough=0.5), bev=0.004).rotation_euler = (0, 0, math.atan2(out.y, out.x))
    btn = LK.cyl("siren button", (hp.x, hp.y, box_h + 0.011), 0.035, 0.022, _mat("button red", "#D2302A", rough=0.35, emit=0.8), v=20)
    lamp_m = _mat("siren lamp", "#E0281E", rough=0.3, emit=0.5)
    lp_ = bc + out * 0.06
    lamp = LK.sph("siren lamp", (lp_.x, lp_.y, box_h + 0.06), 0.05, lamp_m, scale=(1, 1, 0.9), seg=16, ring=10)
    es = lamp_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f in range(1, s.NF + 1):
        x = (f - 1) / D.FPS; on = x >= s.T(0.36)
        es.default_value = (2.0 + 6.0 * (0.5 + 0.5 * math.sin(14 * (x - s.T(0.36))))) if on else 0.4; es.keyframe_insert("default_value", frame=f)
    s.glow((lp_.x, lp_.y, box_h + 0.25), power=30.0, col=(1.0, 0.15, 0.1), keys=[(0.0, 0.0), (0.35, 0.0), (0.37, 1.0), (1.0, 1.0)], r=0.1, name="siren glow")
    s.press(btn, [0.3], side="R", depth=0.01, hover=0.03, lift=0.06, lead=0.9)
    # the split sky: THEN on the left, faded; NOW on the right, hot
    D_ = 160.0
    then = storm("storm then", s.air(0.2, 0.76, D_), 1.0, 1.0, mat=cloud_mat("storm cloud sepia", light="#D8C9A8", dark="#7A6A50", eye=0.08))
    then.scale = (13.0, 13.0, 7.0); then.rotation_euler = (RAD(62), 0, math.atan2(s.rt.y, s.rt.x))
    _lin_keys(then.children[0], "rotation_euler", lambda t: Euler((0, 0, -0.3 * t)), s, step=3)
    nows = []
    for k, (u, v, t0) in enumerate(((0.6, 0.82, 0.14), (0.86, 0.8, 0.24), (0.73, 0.7, 0.34))):
        st = storm(f"storm now {k}", s.air(u, v, D_), 1.0, 1.0, mat=cloud_mat("storm cloud hot", light="#FFF4E6", dark="#8A4A3A", eye=0.08), seed=k)
        st.rotation_euler = (RAD(62), 0, math.atan2(s.rt.y, s.rt.x))
        _key(st, "scale", [(0.0, (0.01, 0.01, 0.01)), (t0, (0.01, 0.01, 0.01)), (t0 + 0.08, (14.0, 14.0, 7.5)), (t0 + 0.11, (12.5, 12.5, 7.0)), (1.0, (12.5, 12.5, 7.0))], s)
        _lin_keys(st.children[0], "rotation_euler", lambda t, k=k: Euler((0, 0, -0.6 * t - k)), s, step=3)
        nows.append(st)
    s._caused = getattr(s, "_caused", set()) | {x.name for x in nows}
    divider = LK.box("sky divider", tuple(s.air(0.41, 0.72, D_ * 0.9)), (1.2, 1.2, 70.0), _mat("divider white", "#FFFFFF", rough=0.5, emit=1.5), bev=0.0)
    divider.rotation_euler = (0, 0, math.atan2(s.rt.y, s.rt.x)); divider.visible_shadow = False
    tags = label(s, "then tag", "1970s", 0.2, 0.92, depth=40.0, frac=0.065, col="#E6D9BC", glow=1.0) + label(s, "then count", "1", 0.2, 0.64, depth=40.0, frac=0.12, col="#E6D9BC", glow=1.0)
    tags += label(s, "now tag", "NOW", 0.73, 0.92, depth=40.0, frac=0.075, col="#FFD23A")
    cnt = label(s, "now count", "3", 0.9, 0.66, depth=40.0, frac=0.12, col="#FFFFFF")
    hill = _mat("far headland", "#3E4A44", rough=0.9)
    for k, (u, sc_) in enumerate(((-0.05, (70, 30, 14)), (1.08, (60, 30, 11)))):
        q = s.at(u, 320.0, -6.0); LK.sph(f"far headland {k}", tuple(q), 1.0, hill, scale=sc_, seg=24, ring=12)
    for k, (u, dep) in enumerate(((0.3, 14.0), (0.55, 22.0), (0.8, 11.0))):           # wreckage afloat off the wall
        q = s.at(u, dep, -0.58); o = LK.box(f"floating debris {k}", tuple(q), (1.2 - 0.3 * k, 0.4, 0.08), FX.ph_mat("weathered_planks", scale=0.4, name="broken plank"), bev=0.01)
        o.rotation_euler = (0, RAD(4), RAD(30 + 50 * k))
    for o in cnt: s.appear(o, 0.46)
    for k in range(3):                                                    # the sea glows hot under the NOW storms
        s.glow(s.at(0.62 + 0.14 * k, 40.0 + 20 * k, -0.4), power=900.0, col=(1.0, 0.42, 0.12), keys=[(0.0, 0.2), (0.14, 0.4), (0.4, 1.0), (1.0, 1.0)], r=4.0, name=f"hot sea glow {k}")
    pairs = ["roofless house", "torn zinc", "mud ground", "morning sea", "sea wall", "sea wall cap", "rail post", "siren box", "siren stripe", "siren lamp", "far headland", "floating debris"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs) + ("siren button:siren box", "siren box:siren button")
    s.act([(0.06, "look", btn), (0.08, "face", "determined"), (0.42, "look", then), (0.46, "face", "worried"), (0.56, "look", nows[1]),
           (0.62, "face", "alarmed"), (0.66, "step", (0.04, -0.15), 0.9), (0.84, "look", "lens"), (0.86, "face", "worried")])
    s.happens("on the broken sea wall the morning after, Data presses the button on the storm siren and its red lamp spins; over the sea the sky is split: on the left, faded, 1970s and one storm; on the right, NOW, over a glowing orange sea, three storms pop up one after another, and he turns to the lens",
              _meshes(btn) + _meshes(lamp) + [x for st in nows for x in _meshes(st)], 0.12, 0.95, moves=nows)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
