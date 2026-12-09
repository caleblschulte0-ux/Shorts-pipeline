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


# ------------------------------------------------------------------------------------------------------ the storm
def cloud_mat(name="storm cloud", light="#D9DCDF", dark="#4A4F56", eye=0.1, spiral=3.2):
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


def rain_mat(name="rain", dens=0.68, alpha=0.45):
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
    band = LK.box(name + " band", (0, -r * 0.42, 0.031), (r * 1.1, r * 0.3, 0.004), _mat("gauge band", "#FBF7E6", rough=0.5), bev=0.0, parent=root)
    txt = LK.text(name + " reading", "252 MPH", (0, -r * 0.42 - r * 0.09, 0.035), r * 0.22, (0, 0, 0), ink, parent=root)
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
    # three round windows full of storm, lightning in them at the lurch
    for k, x in enumerate((-0.75, 1.15, 2.1)):
        porthole(f"porthole {k}", (x, by - 0.02, 1.12), 0.16, yaw_w, s, flashes=(0.56 + 0.04 * k, 0.8))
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
    for k, x in enumerate((0.2, 2.3)):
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
    tp = s.at(0.5, 2.6)
    tube_m = _mat("tube steel", "#9AA0A6", rough=0.3, metal=0.9)
    LK.cyl("launch tube", (tp.x, tp.y, 0.55), 0.07, 1.1, tube_m, v=24)
    LK.cyl("launch tube collar", (tp.x, tp.y, 1.08), 0.09, 0.05, _mat("collar yellow", "#E0B22A", rough=0.4), v=24)
    sonde = _E("dropsonde", loc=(tp.x, tp.y, 1.22))
    LK.cyl("dropsonde body", (0, 0, 0), 0.05, 0.26, _mat("sonde white", "#F0EFEA", rough=0.4), v=20, parent=sonde)
    LK.cyl("dropsonde chute pack", (0, 0, 0.15), 0.052, 0.05, _mat("sonde orange", "#E2641E", rough=0.6), v=20, parent=sonde)
    s.move(sonde, [(0.0, tuple(sonde.location), None), (0.33, tuple(sonde.location), None), (0.42, (tp.x, tp.y, 0.3), None)], ease=False, by="machine")
    s.appear(sonde, 0.42, show=False)
    # the gauge on the back wall: it whips round into the red
    gc = Vector((0.95, by - 0.06, 1.0))
    g, needle, reading = dial(s, "wind gauge", gc, 0.33, yaw_w, 0.36, 0.56)
    s.appear(reading, 0.54)
    # the lurch: lamp flicker, the lens jolts, the cups and the clipboard leap off the console and crash down
    lamp = room["lamp"]; ld = lamp.data; e0 = ld.energy
    for f in range(1, s.NF + 1):
        x = (f - 1) / D.FPS; dt = x - s.T(0.56)
        ld.energy = e0 * (1.0 if dt < 0 or dt > 0.9 else (0.15 if int(dt * 14) % 2 else 1.0)); ld.keyframe_insert("energy", frame=f)
    s.shake(0.56, amp=0.045, dur=1.2); s.shake(0.8, amp=0.025, dur=0.6)
    rnd = random.Random(4)
    for j, (o, p) in enumerate(loose):
        up = Vector((p.x + rnd.uniform(-0.1, 0.1), p.y - 0.25, p.z + 0.45 + 0.1 * j))
        end = Vector((p.x + rnd.uniform(-0.25, 0.15), p.y - 0.75 - 0.15 * j, 0.05))
        o0 = Vector(o.location)
        s.move(o, [(0.0, tuple(o0), None), (0.56, tuple(o0), None), (0.63, tuple(up), (rnd.uniform(-80, 80), rnd.uniform(-90, 90), 30))], ease=True, by="hand" if False else "slide")
        s.fall(o, up, end, 0.63, 0.74, spin=(rnd.uniform(-200, 200), rnd.uniform(-200, 200), 40), bounce=0.04)
    s.press(btn, [0.32], side="R", depth=0.01, hover=0.03, lift=0.06, lead=0.9)
    pairs = ["loose cup", "loose clipboard", "radar console", "crew shelf", "room floor", "dropsonde", "launch tube", "launch tube collar"]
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
    s.hero(u=0.22, height=0.32, face_v=0.5, cam_h=0.85, yaw=26)
    rz = lambda x, y: 0.04 * FX.fbm(x * 0.5, y * 0.5, 3)
    s.ground("shore", area=(-40, 40, -6, 13), zfn=rz, step=0.3)
    s.ground("sand", area=(-60, 60, 12.5, 17), zfn=lambda x, y: -0.15 - 0.03 * (y - 12.5), step=0.4)
    FX.water(area=(-120, 120, 15.5, 160), z=-0.2, col="#2E3A3E", wave=1.0, drift=(0.6, -0.4), name="storm sea")
    # the storm overhead: its dark spiral fills the sky behind
    ld = bpy.data.lights.new("storm daylight", 'AREA'); ld.energy = 2600.0; ld.size = 14.0; ld.color = (0.82, 0.87, 0.95)
    lo = bpy.data.objects.new("storm daylight", ld); bpy.context.collection.objects.link(lo); lo.location = tuple(s.at(0.3, 0.5, 9.0))
    lo.rotation_euler = (Vector(s.at(0.6, 6.0, 0.0)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
    for k, dep in enumerate((4.0, 9.0)):
        rain_sheet(s, f"rain sheet {k}", dep, tilt=18.0)
    # the houses, their roofs
    walls = ("#E8C77A", "#7FB7A6", "#E59A7A", "#F1E2C0", "#9CC3E0", "#D9A3C0")
    houses = []
    for i, (u, dep) in enumerate(((0.5, 5.0), (0.72, 5.8), (0.93, 5.2), (0.33, 7.6), (1.12, 6.8), (0.62, 8.6))):
        p = s.at(u, dep); p.z = rz(p.x, p.y) - 0.02
        houses.append(shack(f"shore house {i}", p, RAD(-14 + 7 * i), wall=walls[i], seed=i))
    palms = []
    for k, (u, dep, h) in enumerate(((0.62, 4.2, 2.3), (0.9, 10.5, 2.8), (0.25, 12.0, 2.6), (1.1, 4.8, 2.4), (0.45, 13.5, 3.0))):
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
        t0 = 0.26 + 0.07 * [2, 0, 3, 4, 1, 5][i]
        far = 9.0 + 2.0 * i
        if i == 0:                                                # the nearest flies over him, toward the lens, left
            pts = [(t0, w0), (t0 + 0.06, w0 + Vector((0, 0, 0.6)) + lft * 0.6), (t0 + 0.14, Vector((0.4, 1.0, 2.0))), (t0 + 0.24, Vector((-1.6, -0.6, 2.5))), (t0 + 0.32, Vector((-4.5, -2.0, 2.2)))]
        else:
            pts = [(t0, w0), (t0 + 0.06, w0 + Vector((0, 0, 0.7)) + lft * 0.8), (t0 + 0.18, w0 + Vector((0, 0, 2.6)) + lft * (far * 0.45) - fwd * 0.8), (t0 + 0.32, w0 + Vector((0, 0, 3.4)) + lft * far - fwd * 1.5)]
        rot = Vector(e0)
        keys = [(0.0, tuple(w0), tuple(math.degrees(a) for a in rot))]
        for j, (t, p) in enumerate(pts):
            spin = Vector((rnd.uniform(160, 280), rnd.uniform(-120, 120), rnd.uniform(-90, 90))) * (j / (len(pts) - 1))
            keys.append((t, tuple(p), tuple(math.degrees(a) + b for a, b in zip(rot, spin))))
        s.move(sh, keys, ease=False, by="wind"); flying.append(sh)
        s.appear(sh, pts[-1][0] + 0.01, show=False)
    s.shake(0.3, amp=0.02, dur=1.4)
    for k, t in enumerate((0.05, 0.3, 0.62)):
        s.flash(s.at(0.55 + 0.2 * k, 40.0, 14.0), t, power=60000.0, col=(0.85, 0.9, 1.0), dur=0.3, r=6.0, name=f"lightning {k}")
    s.glow(s.at(0.1, 1.2, 1.2), power=25.0, col=(0.8, 0.85, 1.0), r=0.5, name="storm fill")
    for k, (u, dep, t) in enumerate(((0.55, 5.5, 0.28), (0.8, 7.0, 0.32), (1.0, 6.3, 0.42))):
        s.dust(s.at(u, dep, 0.9), t, w=1.8, h=1.0, dur=1.4, col=(0.78, 0.8, 0.82), dens=0.8, seed=k)
    pairs = ["zinc roof", "shore house", "palm", "shore ground", "sand ground", "rain sheet", "storm sea"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs)
    s.act([(0.02, "face", "worried"), (0.03, "look", houses[0][0]), (0.06, "step", (0.06, -0.14), 0.9), (0.24, "look", flying[0]), (0.27, "face", "alarmed"),
           (0.32, "turn", -10, 0.6), (0.5, "look", flying[2] if len(flying) > 2 else houses[2][0]), (0.6, "face", "alarmed"), (0.82, "look", "lens"), (0.84, "face", "sad")])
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
    s.act([(0.0, "step", (0.06, -0.14), 0.8)])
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
    # the hourglass stands on a post at the rail, his hand takes it up
    hg, tsand, bsand = hourglass("hourglass")
    post_m = _mat("pier post", "#5A4632", rough=0.85)
    hp0 = s.hand_point("R", (0.55, 0.75, -0.25), 0.18)
    stand = LK.box("hourglass stand", (hp0.x, hp0.y, (hp0.z - 0.11) / 2), (0.12, 0.12, hp0.z - 0.11), steel, bev=0.01)
    hg.location = (hp0.x, hp0.y, hp0.z - 0.11 + 0.093)
    s.handle(hg, [(0.2, Vector(hg.location)), (0.36, (0.75, 0.45, 0.1)), (1.0, (0.75, 0.45, 0.1))], side="R", back=None, both=False, under=0.093, lead=1.0)
    _key(tsand, "scale", [(0.0, (1, 1, 1)), (0.32, (1, 1, 1)), (0.9, (0.25, 0.25, 0.08)), (1.0, (0.2, 0.2, 0.05))], s)
    _key(bsand, "scale", [(0.0, (0.3, 0.3, 0.2)), (0.32, (0.3, 0.3, 0.2)), (0.9, (1.05, 1.05, 1.4)), (1.0, (1.05, 1.05, 1.45))], s)
    stream = LK.cyl("hourglass stream", (0, 0, -0.03), 0.0025, 0.06, _mat("hourglass sand", "#E2B65C"), v=8, parent=hg)
    s.appear(stream, 0.32); s.appear(stream, 0.95, show=False)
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
    s.touch = ("hourglass:hourglass stand", "hourglass stand:hourglass", "hourglass stand:tower deck", "tower deck:hourglass stand", "tower leg:tower deck", "tower deck:tower leg",
               "rail post:deck rail", "deck rail:rail post", "rail post:deck rail low", "deck rail low:rail post", "rail post:tower deck", "rail post:deck rail back", "deck rail back:rail post",
               "deck rail:deck rail back", "deck rail back:deck rail", "deck rail low:deck rail back", "tower brace:tower leg", "tower leg:tower brace", "tower leg:open sea", "open sea:tower leg",
               "weather mast:tower deck", "anemometer arm:weather mast", "anemometer cup:anemometer arm", "anemometer arm:anemometer cup", "anemometer arm:anemometer arm", "weather mast:anemometer arm",
               "hourglass stream:hourglass", "hourglass:hourglass stream")
    s.act([(0.05, "look", hg), (0.08, "face", "determined"), (0.36, "look", st), (0.4, "face", "neutral"), (0.58, "face", "surprised"),
           (0.74, "face", "worried"), (0.88, "look", "lens"), (0.9, "face", "worried")])
    s.happens("on the top deck of an offshore weather tower high over a calm sunny sea, Data holds up an hourglass and its sand runs; far below on the water a small loose swirl of cloud spins faster and faster and swells into a vast hurricane with a clear eye before the sand runs out",
              _meshes(hg) + _meshes(st), 0.18, 0.95, moves=[hg])
    return s.done()


# ======================================================================================================= shot 4
def thermometer(name, L=0.7):
    """a long sea thermometer on a grip: a glass tube with a red column and a bulb at the bottom, built hanging DOWN from
    its grip at the origin. Returns (root, red column pivot)"""
    root = _E(name)
    LK.box(name + " grip", (0, 0, -0.03), (0.03, 0.03, 0.08), _mat("grip black", "#151515", rough=0.6), bev=0.006, parent=root)
    LK.box(name + " scale back", (0.0, 0.012, -L * 0.5), (0.05, 0.008, L * 0.86), _mat("scale board", "#F3EFE2", rough=0.5), bev=0.003, parent=root)
    for k in range(9):
        LK.box(name + " tick", (0.0, 0.006, -0.12 - k * (L * 0.8) / 9), (0.026 if k % 2 == 0 else 0.014, 0.004, 0.004), _mat("tick ink", "#1A1A1A", rough=0.5), parent=root)
    LK.cyl(name + " tube", (0, 0, -L * 0.5), 0.011, L * 0.86, _mat("thermo glass", "#E4EEF2", rough=0.05), v=12, parent=root)
    LK.sph(name + " bulb", (0, 0, -L * 0.95), 0.026, _mat("thermo red", "#E1241A", rough=0.3, emit=0.6), parent=root, seg=14, ring=8)
    pv = _E(name + " column pivot", parent=root, loc=(0, 0, -L * 0.93))
    LK.cyl(name + " column", (0, 0, L * 0.4), 0.0075, L * 0.8, _mat("thermo red", "#E1241A", rough=0.3, emit=0.6), v=10, parent=pv)
    return root, pv


def shot4():
    """night on a wooden dock over a dark sea that glows orange-hot under its surface; above, the storm's spiral wall
    of cloud turns, lit by lightning. He lowers a long thermometer into the water; its red shoots up the tube; steam
    pours off the hot sea and is sucked up in a spinning column into the storm, which swells and turns faster"""
    s = D.Shot(globals(), "warm_sea_pump_dock_night")
    s.sky("night", sun_az=-120)
    s.hero(u=0.24, height=0.33, face_v=0.52, cam_h=0.95, yaw=24)
    s.act([(0.0, "step", (0.07, -0.16), 0.9)])
    dk = FX.ph_mat("wood_floor_deck", scale=0.8, tint="#8A7A68", name="dock deck"); pm = _mat("dock pile", "#3E3226", rough=0.85)
    hp = s.hand_point("R", (0.35, 0.95, -0.3), 0.2)
    edge_x = hp.x - 0.1                                                     # the deck stops just short of where the thermometer goes in
    LK.box("dock deck", ((edge_x - 4.0) / 2, -0.6, -0.04), (edge_x + 4.0, 6.0, 0.08), dk, bev=0.01)
    for y in (-3.0, -1.2, 0.6, 2.2): LK.cyl("dock pile", (edge_x - 0.12, y, -0.5), 0.09, 1.2, pm, v=14)
    # a dock lantern on its post behind him lights him; the hot sea lights him from below
    lp = Vector((edge_x - 0.9, 0.9, 0.0))
    LK.cyl("lantern post", (lp.x, lp.y, 0.6), 0.04, 1.2, pm, v=12)
    s.model("Lantern_01", at=(lp.x, lp.y - 0.06, 1.2), scale=1.2, name="dock lantern")
    s.glow((lp.x, lp.y - 0.25, 1.25), power=55.0, col=(1.0, 0.72, 0.42), r=0.15, name="lantern light")
    s.glow((hp.x + 0.3, hp.y - 0.6, -0.1), power=30.0, col=(1.0, 0.4, 0.12), keys=[(0.0, 0.2), (0.3, 0.3), (0.55, 1.0), (1.0, 1.0)], r=0.3, name="sea glow on him")
    # the sea, hot under its surface
    sea = FX.water(area=(-200, 200, -8, 260), z=-0.42, col="#1A2226", wave=0.5, drift=(0.25, 0.1), name="hot sea")
    m = sea["mat"]; bsdf = m.node_tree.nodes["Principled BSDF"]
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (1.0, 0.32, 0.06, 1)
        es = bsdf.inputs["Emission Strength"]
        for f in range(1, s.NF + 1):
            x = (f - 1) / D.FPS; es.default_value = 0.05 + 0.5 * max(0.0, min(1.0, (x - s.T(0.2)) / max(1e-6, s.T(0.55) - s.T(0.2)))); es.keyframe_insert("default_value", frame=f)
    for k, (u, dep) in enumerate(((0.6, 6.0), (0.85, 10.0), (0.4, 14.0))):
        s.glow(s.at(u, dep, -0.2), power=260.0, col=(1.0, 0.38, 0.1), keys=[(0.0, 0.15), (0.2, 0.2), (0.55, 1.0), (1.0, 1.0)], r=2.0, name=f"sea heat glow {k}")
    # the thermometer: lowered into the water, its red climbs
    th, col = thermometer("sea thermometer", L=0.72)
    th.location = s.hand_point("R", (0.35, 0.95, 0.05), 0.12)
    s.handle(th, [(0.12, Vector(th.location)), (0.26, (0.35, 0.95, -0.3)), (1.0, (0.35, 0.95, -0.3))], side="R", back=None, both=False, under=0.0, lead=0.6)
    _key(col, "scale", [(0.0, (1, 1, 0.12)), (0.28, (1, 1, 0.12)), (0.5, (1, 1, 1.0)), (1.0, (1, 1, 1.02))], s)
    # the storm above, and the steam it pulls off the sea
    st = storm("hurricane melissa", s.at(0.62, 60.0, 14.0), 70.0, 10.0, mat=cloud_mat("storm cloud night", light="#8E96A2", dark="#2A3038", eye=0.08))
    st.scale = (1.0, 1.0, 1.0)
    _lin_keys(st, "rotation_euler", lambda t: Euler((0, 0, -0.05 * t - 0.25 * max(0.0, t - s.T(0.4)) ** 2)), s, step=2)
    _key(st, "scale", [(0.0, (1, 1, 1)), (0.4, (1, 1, 1)), (0.95, (1.3, 1.3, 1.5)), (1.0, (1.3, 1.3, 1.5))], s)
    for k, (u, dep) in enumerate(((0.58, 9.0), (0.75, 13.0), (0.45, 17.0), (0.9, 20.0))):
        p = s.at(u, dep, -0.42)
        FX.steam(base=tuple(p), w=1.6 + 0.4 * k, h=7.0 + 2 * k, keys=[(0.0, 0.0), (s.T(0.3 + 0.04 * k), 0.0), (s.T(0.55 + 0.04 * k), 1.0), (s.T(1.0), 1.0)],
                 lean=(0.4, 0.6), dens=3.0, seed=k, name=f"sea steam {k}", col=(0.95, 0.85, 0.78))
    for k, t in enumerate((0.42, 0.66, 0.86)):
        s.flash(s.at(0.5 + 0.15 * k, 50.0, 12.0), t, power=90000.0, col=(0.8, 0.85, 1.0), dur=0.25, r=5.0, name=f"lightning {k}")
    s.touch = ("sea thermometer:hot sea", "hot sea:sea thermometer", "dock pile:hot sea", "hot sea:dock pile", "dock pile:dock deck", "dock deck:dock pile")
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
    """the morning after on the shore street: the little painted houses stand with no roofs, zinc sheets and planks lie
    torn in the sand, a palm is down; the sea is calm. On the flagpole at his side one storm flag hangs low; he hauls the
    halyard down hand over hand and two warning flags run up the pole, while out at sea, where one storm swirls, two
    more grow beside it"""
    s = D.Shot(globals(), "roofless_street_after_morning")
    s.sky("dawn", sun_az=-100)
    s.hero(u=0.22, height=0.33, face_v=0.5, cam_h=0.95, yaw=28)
    s.act([(0.0, "step", (0.06, -0.14), 0.8)])
    rz = lambda x, y: 0.04 * FX.fbm(x * 0.5, y * 0.5, 5)
    s.ground("shore", area=(-40, 40, -6, 14), zfn=rz, step=0.3)
    s.ground("sand", area=(-80, 80, 13.5, 20), zfn=lambda x, y: -0.15 - 0.03 * (y - 13.5), step=0.4)
    FX.water(area=(-200, 200, 18.5, 320), z=-0.25, col="#2D6E80", wave=0.35, drift=(0.15, 0.05), name="morning sea")
    walls = ("#E59A7A", "#7FB7A6", "#F1E2C0", "#E8C77A")
    for i, (u, dep) in enumerate(((0.55, 5.5), (0.82, 7.4), (1.05, 6.0), (0.35, 9.8))):
        p = s.at(u, dep); p.z = rz(p.x, p.y) - 0.02
        shack(f"roofless house {i}", p, RAD(-10 + 8 * i), wall=walls[i], seed=10 + i, roof=False)
    zm = FX.ph_mat("corrugated_iron_02", scale=0.5, tint="#9EA3A6", name="zinc roof", rough=0.45)
    rnd = random.Random(5)
    for k in range(6):                                                # the torn roofs and planks lying where they fell
        p = s.at(rnd.uniform(0.45, 1.1), rnd.uniform(3.6, 9.0)); p.z = rz(p.x, p.y) + 0.03
        o = LK.box(f"torn zinc {k}", tuple(p), (rnd.uniform(0.7, 1.3), rnd.uniform(0.5, 0.9), 0.02), zm, bev=0.004)
        o.rotation_euler = (RAD(rnd.uniform(-12, 12)), RAD(rnd.uniform(-14, 14)), RAD(rnd.uniform(0, 180)))
    pk = FX.ph_mat("weathered_planks", scale=0.4, name="broken plank")
    for k in range(7):
        p = s.at(rnd.uniform(0.4, 1.1), rnd.uniform(3.2, 8.0)); p.z = rz(p.x, p.y) + 0.04
        o = LK.box(f"broken plank {k}", tuple(p), (rnd.uniform(0.6, 1.1), 0.12, 0.04), pk, bev=0.004); o.rotation_euler = (0, RAD(rnd.uniform(-8, 8)), RAD(rnd.uniform(0, 180)))
    dp = s.at(0.7, 11.0); dp.z = rz(dp.x, dp.y)
    proot, _, _ = palm("fallen palm", dp, h=2.6, seed=3); proot.rotation_euler = (RAD(84), 0, RAD(70))
    for k, (u, dep) in enumerate(((0.95, 11.5), (0.2, 12.5))):
        p = s.at(u, dep); p.z = rz(p.x, p.y); palm(f"bare palm {k}", p, h=2.5, seed=7 + k)
    # the flagpole at his side: the halyard runs from its top pulley down to the toggle in his hand
    hp = s.hand_point("R", (0.35, 0.95, 0.55), 0.15)
    fp = Vector((hp.x + 0.12 * s.rt.x, hp.y + 0.12 * s.rt.y, 0)); H = 2.0
    pole_m = _mat("flagpole white", "#E8E8E4", rough=0.35, metal=0.3)
    LK.cyl("flagpole", (fp.x, fp.y, H / 2), 0.035, H, pole_m, v=16)
    LK.cyl("flagpole base", (fp.x, fp.y, 0.08), 0.1, 0.16, _mat("pole base", "#5E6064", rough=0.5), v=16)
    LK.sph("flagpole truck", (fp.x, fp.y, H + 0.03), 0.055, _mat("pole gold", "#C9A23A", rough=0.3, metal=0.9), seg=14, ring=8)
    face = math.atan2(-s.fw.y, -s.fw.x) + RAD(90)                              # the flags fly across the lens
    old = flag("storm flag old"); old.location = (fp.x + 0.036 * math.cos(face), fp.y + 0.036 * math.sin(face), 1.82); old.rotation_euler = (0, 0, face)
    new = []
    for j in range(2):
        f_ = flag(f"warning flag {j}"); f_.location = (fp.x + 0.036 * math.cos(face), fp.y + 0.036 * math.sin(face), 0.62 - 0.3 * j); f_.rotation_euler = (0, 0, face); new.append(f_)
    tog = LK.cyl("halyard toggle", (0, 0, 0), 0.014, 0.07, _mat("toggle wood", "#7A5A3A", rough=0.6), v=10)
    tog.location = hp
    s.handle(tog, [(0.15, Vector(hp)), (0.3, (0.35, 0.95, 0.55)), (0.62, (0.35, 0.95, -0.25)), (1.0, (0.35, 0.95, -0.25))], side="R", back=None, both=False, under=0.0, lead=0.6)
    bpy.context.view_layer.update()
    rope_m = _mat("halyard rope", "#E9E2CC", rough=0.8)
    rope = LK.cyl("halyard", (0, 0, 0), 0.006, 1.0, rope_m, v=8)
    top = Vector((fp.x + 0.04 * s.rt.x, fp.y + 0.04 * s.rt.y, H))
    sc = bpy.context.scene; d0 = None
    for f in range(1, s.NF + 1):
        sc.frame_set(f); bpy.context.view_layer.update(); b = tog.matrix_world.translation.copy(); v = top - b
        rope.location = (top + b) / 2; rope.rotation_euler = v.to_track_quat('Z', 'Y').to_euler(); rope.scale = (1, 1, v.length)
        for p in ("location", "rotation_euler", "scale"): rope.keyframe_insert(p, frame=f)
        if d0 is None: d0 = b.z
        pulled = max(0.0, d0 - b.z)
        for j, f_ in enumerate(new):
            f_.location.z = 0.62 - 0.3 * j + min(0.88, pulled * 2.6); f_.keyframe_insert("location", frame=f)
    s._caused = getattr(s, "_caused", set()) | {f_.name for f_ in new} | {rope.name}
    sc.frame_set(1)
    # out at sea: one storm, then two more spin up beside it
    storms = []
    for k, (u, dep, t0) in enumerate(((0.4, 170.0, -1.0), (0.14, 190.0, 0.45), (0.6, 200.0, 0.6))):
        st = storm(f"far storm {k}", s.at(u, dep, 16.0 if k < 2 else 40.0), 1.0, 1.0, mat=cloud_mat("storm cloud", light="#F2F3F4", dark="#6A717A", eye=0.07), seed=k)
        full = Vector((30.0, 30.0, 16.0))
        if t0 < 0: st.scale = full
        else: _key(st, "scale", [(0.0, (0.01, 0.01, 0.01)), (t0, (0.01, 0.01, 0.01)), (t0 + 0.25, tuple(full)), (1.0, tuple(full))], s)
        st.rotation_euler = (RAD(55), 0, 0)
        _lin_keys(st.children[0], "rotation_euler", lambda t, k=k: Euler((0, 0, -0.5 * t - k)), s, step=3)
        storms.append(st)
    pairs = ["roofless house", "torn zinc", "broken plank", "fallen palm", "bare palm", "shore ground", "sand ground", "morning sea", "far storm"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs) + ("warning flag 0:flagpole", "warning flag 1:flagpole", "storm flag old:flagpole", "flagpole:warning flag 0", "flagpole:warning flag 1",
                                                                  "flagpole:storm flag old", "halyard:flagpole", "flagpole:halyard", "halyard:halyard toggle", "halyard toggle:halyard",
                                                                  "flagpole base:flagpole", "flagpole:flagpole base", "flagpole truck:flagpole", "flagpole:flagpole truck", "halyard:warning flag 0", "halyard:warning flag 1", "halyard:storm flag old")
    s.act([(0.06, "look", tog), (0.08, "face", "determined"), (0.4, "look", new[0]), (0.5, "look", storms[1]), (0.52, "face", "worried"),
           (0.72, "look", storms[2]), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("on the shore street the morning after, among houses with no roofs and torn zinc in the sand, Data hauls the halyard down and two red hurricane warning flags run up the flagpole beside the first, while out at sea, where one storm swirls, two more spin up beside it",
              _meshes(tog) + [x for f_ in new for x in _meshes(f_)] + [x for st in storms[1:] for x in _meshes(st)], 0.15, 0.95, moves=[tog] + new)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
