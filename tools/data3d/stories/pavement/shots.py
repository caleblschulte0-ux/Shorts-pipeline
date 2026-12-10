"""why Phoenix pavement is burning people (Arizona Burn Center via Scientific American, July 2024: Phoenix pavement can
easily reach 160 to 170 F, a fraction of a second on it is a significant burn, asphalt absorbs 95 percent of the sun,
the center admitted 136 severe-burn patients in June-August 2023, mostly older men who fell and could not get up; the
City of Phoenix's cool pavement study with ASU, 2021: the pale grey seal ran 10.5-12 F cooler at midday, but people's
heat exposure at noon was 5.5 F higher from its glare): a daily-pipeline GROUNDED explainer staged with
store/director.py. Five built places, one locked lens each, five different events: on a noon sidewalk he drops an egg
and it fries in a burst of steam; in a burn ward he hauls the curtain cord and the curtain runs back on a row of
bandaged patients; on a desert road he rakes black asphalt while beams of sunlight sink into it, it glows and the
thermometer needle swings to 170; at dawn he sprays pale grey seal across a black street; at noon at a bus stop the
glare bounces up off the pale road onto him and he hops from foot to foot."""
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





# ======================================================================================================= helpers
def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def caused(s, *objs):
    s._caused = getattr(s, "_caused", set()) | {o.name for o in objs}


def hop(s, keys):
    """his whole body leaves the ground: keys of (t, height)"""
    arm = s.data.arm
    for t, dz in keys:
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        arm.location.z = dz; arm.keyframe_insert("location", index=2, frame=D._F(s.T(t)))


def band_sign(s, name, lines, c, yaw, w=0.9, h=0.4, ink="#16181B", band="#F3F0E6", post=True):
    """a light board standing on a post, dark ink lettering: lines = [(text, size, dz)]"""
    root = _E(name, loc=tuple(c)); root.rotation_euler = (0, 0, yaw)
    LK.box(name + " board", (0, 0, 0), (w, 0.04, h), _mat(f"band {band}", band, rough=0.5), bev=0.015, parent=root)
    LK.box(name + " rim", (0, 0.004, 0), (w + 0.04, 0.035, h + 0.04), _mat("sign rim", "#3A3F46", rough=0.4, metal=0.5), bev=0.01, parent=root)
    if post:
        LK.cyl(name + " post", (0, 0.04, -c[2] / 2), 0.03, c[2], _mat("sign post", "#5C6168", rough=0.4, metal=0.6), v=12, parent=root)
    im = _mat(f"ink {ink}", ink, rough=0.5)
    for k, (tx, size, dz) in enumerate(lines):
        LK.text(f"{name} line {k}", tx, (0, -0.025, dz - size * 0.35), size, (RAD(90), 0, 0), im, extrude=0.002, parent=root)
    return root


def dial(s, name, c, yaw, r=0.22, t0=0.15, t1=0.6, a0=-120, a1=110):
    """a big round thermometer dial on a stake: its needle swings from a0 to a1 degrees between t0 and t1"""
    root = _E(name, loc=tuple(c)); root.rotation_euler = (0, 0, yaw)
    LK.cyl(name + " stake", (0, 0.03, -c[2] / 2), 0.025, c[2], _mat("stake steel", "#8C939A", rough=0.3, metal=0.8), v=12, parent=root)
    LK.cyl(name + " case", (0, 0.0, 0), r + 0.03, 0.05, _mat("dial case", "#B9BEC4", rough=0.25, metal=0.9), rot=(RAD(90), 0, 0), v=48, parent=root)
    LK.cyl(name + " face", (0, -0.027, 0), r, 0.004, _mat("dial face", "#F6F3EA", rough=0.4), rot=(RAD(90), 0, 0), v=48, parent=root)
    hot = _mat("dial red zone", "#D8432A", rough=0.4)
    for k in range(9):
        a = RAD(a0 + (a1 - a0) * k / 8)
        m = hot if k >= 6 else _mat("dial tick", "#22252A", rough=0.5)
        LK.box(f"{name} tick {k}", (0.85 * r * math.sin(a), -0.031, 0.85 * r * math.cos(a)), (0.012, 0.003, 0.05), m, bev=0.0, parent=root).rotation_euler = (0, -a, 0)
    nd = _E(name + " needle pivot", parent=root, loc=(0, -0.035, 0))
    LK.box(name + " needle", (0, 0, 0.4 * r), (0.014, 0.004, 0.8 * r), _mat("needle red", "#C0221A", rough=0.4), bev=0.0, parent=nd)
    LK.cyl(name + " hub", (0, -0.002, 0), 0.025, 0.01, _mat("hub dark", "#202326", rough=0.4), rot=(RAD(90), 0, 0), v=16, parent=root)
    _key(nd, "rotation_euler", [(0.0, Euler((0, -RAD(a0), 0))), (t0, Euler((0, -RAD(a0), 0))), (t1, Euler((0, -RAD(a1), 0))), (1.0, Euler((0, -RAD(a1 - 3), 0)))], s)
    caused(s, nd)
    return root


def cactus(name, p, h=1.4, seed=0):
    g = _mat("saguaro green", "#4E7A3C", rough=0.7); rnd = random.Random(seed)
    LK.capsule(name + " trunk", (p.x, p.y, 0.0), (p.x, p.y, h), 0.12, g, seg=14)
    for sx in (-1, 1):
        z = h * rnd.uniform(0.4, 0.6); x = p.x + sx * 0.28
        LK.capsule(name + " elbow", (p.x, p.y, z), (x, p.y, z), 0.08, g, seg=12)
        LK.capsule(name + " arm", (x, p.y, z), (x, p.y, z + h * 0.35), 0.08, g, seg=12)


def beam(name, mat, r=0.018, L=0.9):
    """a shaft of sunlight: a thin glowing rod, unit length along its own z, scaled to L"""
    o = LK.cyl(name, (0, 0, 0), r, 1.0, mat, v=8)
    o.scale = (1, 1, L); o.visible_shadow = False
    return o


def lane(s, name, centre, rt, length, width, mat=None, line=False, shoulders=0.0, seed=0):
    """a real crowned road deck (FX.road) running along rt through centre; mat: the deck's own surface"""
    a = centre - rt * (length / 2); b = centre + rt * (length / 2)
    r = FX.road(a=(a.x, a.y), b=(b.x, b.y), width=width, line=line, shoulders=shoulders, seed=seed, z=centre.z, name=name)
    if mat is not None:
        r["deck"].data.materials.clear(); r["deck"].data.materials.append(mat)
    return r


def fly(s, o, a, b, t0, t1, hide_after=True):
    """a rod travelling from a to b (its axis along the travel) between t0 and t1, hidden outside it"""
    d = (b - a).normalized(); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    _key(o, "location", [(0.0, a), (t0, a), (t1, b), (1.0, b)], s)
    s.appear(o, t0)
    if hide_after: s.appear(o, t1, show=False)
    caused(s, o)



def readout(s, name, root, r, text, t, size=None):
    """the reading printed big on the dial's own face, lit when the needle gets there"""
    size = size or 0.32 * r
    o = LK.text(name, text, (0, -0.033, -0.45 * r), size, (RAD(90), 0, 0), _mat("readout ink", "#B3150E", rough=0.4), extrude=0.002, parent=root)
    s.appear(o, 0.0, show=False); s.appear(o, t)
    return o


def hot_asphalt_mat(name, t_on=0.1, peak=0.35):
    """black asphalt that heats: its cracks and pores start to glow a dull orange"""
    m = FX.ph_mat("asphalt_02", scale=0.8, tint="#2E2C2A", name=name, bump=1.6)
    b = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    b.inputs["Emission Color"].default_value = (1.0, 0.22, 0.03, 1)
    return m, b


def key_emit(s, b, keys):
    for t, v in keys:
        b.inputs["Emission Strength"].default_value = v; b.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))


# ======================================================================================================= shot 1
def shot1():
    """low on a black Phoenix street at noon, the asphalt filling the bottom of the frame and glowing, heat shimmering
    off it, an egg already frying on it beside him. He is standing on it: his feet start to smoke, he yelps and
    leaps clear off the ground, lands and leaps again"""
    s = D.Shot(globals(), "phoenix_blacktop_noon")
    s.sky("noon", sun_az=-35)
    s.ground("sand", area=(-14, 14, -6, 40))
    s.hero(u=0.32, height=0.44, face_v=0.36, cam_h=0.35, yaw=24)
    rt, fh, yc = basis(s)
    hm, hb = hot_asphalt_mat("street blacktop hot")
    key_emit(s, hb, [(0.0, 0.0), (0.2, 0.0), (0.45, 0.025), (1.0, 0.03)])
    lane(s, "black street", fh * 1.2 - Vector((0, 0, 0.045)), rt, 30.0, 5.0, mat=hm, line=True, shoulders=0.0, seed=1)
    for k, (u, wl, rf) in enumerate(((0.75, "#D8B48C", "#B5573A"), (0.18, "#E6CFA8", "#9C4B34"))):
        s.kit("house", u=u, depth=9.0 + 1.5 * k, wall=wl, roof=rf, yaw=yc, seed=3 + 2 * k, storeys=1, pitch=12)
    cactus("saguaro a", s.at(0.5, 7.0), h=1.6, seed=1); cactus("saguaro b", s.at(0.95, 6.0), h=1.3, seed=2)
    s.model("street_lamp_01", u=0.85, depth=4.4, scale=0.75, name="street lamp")
    for k in range(3):
        q = fh * 1.5 + rt * (-2.0 + 2.2 * k)
        FX.steam(base=(q.x, q.y, 0.0), w=2.2, h=0.6, dens=1.4, col=(0.95, 0.93, 0.9), seed=3.0 + k, name=f"road steam shimmer {k}")
    # the egg frying on the road beside him, white bubbling
    eq = s.at(0.66, 1.9)
    fr = _E("fried egg", loc=(eq.x, eq.y, 0.012))
    ew = _mat("egg white cooking", "#F7F4EC", rough=0.35)
    eb = [n for n in ew.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    for t, c in ((0.0, (0.16, 0.16, 0.15, 1)), (0.12, (0.16, 0.16, 0.15, 1)), (0.6, (0.93, 0.91, 0.86, 1)), (1.0, (0.93, 0.91, 0.86, 1))):
        eb.inputs["Base Color"].default_value = c; eb.inputs["Base Color"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    for k, (ox, oy, r_, sx, sy) in enumerate(((0, 0, 0.11, 1.0, 0.8), (0.07, 0.04, 0.08, 1.2, 0.7), (-0.06, 0.05, 0.07, 0.9, 1.1), (0.02, -0.07, 0.06, 1.3, 0.8))):
        LK.sph(f"fried egg white {k}", (ox, oy, 0.0), r_, ew, scale=(sx, sy, 0.08), parent=fr, seg=24, ring=8)
    yolk = LK.sph("fried egg yolk", (-0.015, -0.015, 0.02), 0.07, _mat("egg yolk", "#F2A31B", rough=0.25), scale=(1.0, 1.0, 0.55), parent=fr, seg=20, ring=12)
    FX.steam(base=(eq.x, eq.y, 0.0), w=0.6, h=1.1, dens=7.0, col=(0.96, 0.96, 0.97), seed=9.0, name="egg steam")
    # his feet: smoke bursts from under them, a hot glow, and he leaps
    TS = 0.2
    for k, dx in enumerate((-0.07, 0.07)):
        q = rt * dx
        FX.steam(base=(q.x, q.y, 0.0), w=0.35, h=0.9, dens=12.0, col=(0.82, 0.8, 0.78), seed=20.0 + k, name=f"foot smoke {k}",
                 keys=[(0.0, 0.0), (s.T(TS), 0.0), (s.T(TS + 0.05), 1.0), (s.T(0.6), 0.7), (s.T(1.0), 0.3)])
    s.glow((0, 0, 0.04), power=40.0, col=(1.0, 0.4, 0.1), keys=[(0.0, 0.0), (TS, 0.0), (TS + 0.05, 1.0), (1.0, 0.6)], r=0.12, name="foot sizzle glow")
    hop(s, [(0.0, 0.0), (TS + 0.04, 0.0), (TS + 0.1, 0.3), (TS + 0.16, 0.32), (TS + 0.24, 0.0), (0.5, 0.0), (0.56, 0.22), (0.6, 0.23), (0.66, 0.0),
            (0.7, 0.03), (0.74, 0.0)])
    s.shake(TS + 0.05, amp=0.02, dur=0.4)
    nm = ["black street", "house", "saguaro", "street lamp", "shimmer", "fried egg", "egg steam", "foot smoke"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", fr), (0.04, "face", "worried"), (TS + 0.02, "face", "alarmed"), (TS + 0.03, "look", Vector((0, -0.2, 0.0)), 0.4), (0.45, "whoa"),
           (0.8, "look", "lens", 0.9), (0.82, "face", "worried")])
    s.happens("on a black Phoenix street at noon, the asphalt glowing and shimmering and an egg frying on it beside him, smoke bursts from under his feet and he leaps clear off the burning road, lands and leaps again",
              [o for o in bpy.data.objects if o.name.startswith("foot smoke")] + _meshes(fr), TS, 0.8)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """the parking lot outside the burn center at noon: a big lit counter on its wall clicks up to 136. An old man with
    white hair and a cane trips and falls flat on the black asphalt beside him; smoke comes off where he lies. He grabs
    the old man's raised hand and hauls him up to sitting"""
    s = D.Shot(globals(), "burn_center_parking_lot")
    s.sky("noon", sun_az=-120)
    s.ground("gravel", area=(-14, 14, -6, 40))
    s.hero(u=0.22, height=0.32, face_v=0.4, cam_h=0.75, yaw=36)
    rt, fh, yc = basis(s)
    hm, hb = hot_asphalt_mat("lot blacktop hot")
    key_emit(s, hb, [(0.0, 0.0), (1.0, 0.015)])
    lane(s, "parking lot", fh * 1.5 - Vector((0, 0, 0.045)), rt, 30.0, 6.0, mat=hm, line=False, seed=2)
    pm = _mat("bay paint", "#ECE6D2", rough=0.6)
    for k in range(7):
        q = fh * 2.6 + rt * (-1.5 + 1.1 * k)
        LK.box(f"parking lot bay line {k}", (q.x, q.y, 0.004), (0.06, 1.6, 0.004), pm, bev=0.0).rotation_euler = (0, 0, yc)
    # the burn center behind: a long pale block with its name and the counter
    bq = s.at(0.62, 7.5)
    bld = _E("burn center", loc=(bq.x, bq.y, 0)); bld.rotation_euler = (0, 0, yc)
    LK.box("burn center block", (0, 0, 1.6), (9.0, 2.0, 3.2), FX.ph_mat("white_plaster_02", scale=1.6, tint="#E9E3D6", name="clinic plaster", paint=True), bev=0.03, parent=bld)
    gl = _mat("clinic glass", "#2E4658", rough=0.1, metal=0.3)
    for k in range(6):
        LK.box(f"burn center window {k}", (-3.6 + 1.45 * k, -1.01, 2.3), (0.9, 0.02, 0.7), gl, bev=0.01, parent=bld)
    LK.box("burn center doors", (-1.2, -1.01, 0.6), (1.3, 0.02, 1.2), gl, bev=0.01, parent=bld)
    LK.text("burn center name", "BURN CENTER", (-1.2, -1.04, 1.45), 0.34, (RAD(90), 0, 0), _mat("clinic sign red", "#B42318", rough=0.4), extrude=0.02, parent=bld)
    LK.box("burn center counter board", (0.72, -1.03, 1.1), (1.12, 0.04, 1.1), _mat("counter black", "#101214", rough=0.4), bev=0.02, parent=bld)
    LK.text("burn center counter title", "BURNS", (0.72, -1.06, 1.38), 0.22, (RAD(90), 0, 0), _mat("counter white", "#F2F2EE", rough=0.4, emit=1.5), extrude=0.002, parent=bld)
    amber = _mat("counter amber", "#FFB01F", rough=0.3, emit=6.0)
    for k, (n, t0, t1) in enumerate((("85", 0.0, 0.2), ("110", 0.2, 0.4), ("136", 0.4, 1.01))):
        o = LK.text(f"burn center count {n}", n, (0.72, -1.06, 0.8), 0.45, (RAD(90), 0, 0), amber, extrude=0.002, parent=bld)
        if t0 > 0: s.appear(o, 0.0, show=False); s.appear(o, t0)
        if t1 <= 1.0: s.appear(o, t1, show=False)
    for k, u in enumerate((0.88, 0.95)):
        s.model("street_lamp_01", u=u, depth=5.0 + k, scale=0.75, name=f"lot lamp {k}")
    # the old man: he falls flat on his back toward Data and the lens, his shoulder by Data's hand, and lies with one hand up
    man = person("old man", "#C9B79C", pants="#5D584E", skin="#D2A988", hair="#ECECEA", h=1.0)
    LK.cyl("old man cane", (0.2, -0.05, 0.25), 0.012, 0.5, _mat("cane brown", "#6B4A2E", rough=0.6), v=8, parent=man)
    skin = _mat("skin #D2A988", "#D2A988", rough=0.55); shirt = _mat("shirt #C9B79C", "#C9B79C", rough=0.8)
    piv = _E("old man pivot"); piv.rotation_mode = 'QUATERNION'
    man.parent = piv; man.location = (0, 0, 0); man.rotation_euler = (0, 0, yc + RAD(90))
    fall = (-rt - fh * 0.8).normalized(); axis = Vector((0, 0, 1)).cross(fall).normalized()
    from mathutils import Quaternion
    def tilt(deg): return Quaternion(axis, RAD(deg))
    TF = 0.14; TG = 0.42; TU = 0.7
    sh_local = Vector((0, 0, 0.7))
    def man_hand(t):
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        return (man.matrix_world @ sh_local) + Vector((0, 0, 0.2)) + fall * 0.22
    REST = (0.35, 0.45, -0.45); GRAB = (0.5, 0.85, -0.35)
    hop(s, [(0.0, 0.0), (TF + 0.04, 0.0), (TF + 0.09, 0.16), (TF + 0.13, 0.17), (TF + 0.19, 0.0), (1.0, 0.0)])
    s.sc.frame_set(1); g0 = Vector(s.hand_point("R", GRAB, 0.0))
    piv.location = (0, 0, 0)
    for t, dg, z in ((0.0, 0, 0.0), (TF, 0, 0.0), (TF + 0.08, 90, 0.1), (TG, 90, 0.1), (TU, 72, 0.08), (1.0, 72, 0.08)):
        piv.rotation_quaternion = tilt(dg); piv.keyframe_insert("rotation_quaternion", frame=D._F(s.T(t)))
        piv.location.z = z; piv.keyframe_insert("location", index=2, frame=D._F(s.T(t)))
    h = man_hand(TG); d = g0 - h; d.z = 0.0
    base = Vector((d.x, d.y, 0.0))
    piv_parent = _E("old man base", loc=tuple(base)); piv.parent = piv_parent
    caused(s, piv)
    from mathutils import Vector as _V
    arm_q = _V((0, 0, -1)).rotation_difference((-(_V((0, 0, 0.2)) + fall * 0.22)).normalized())
    hand = _E("old man hand lying"); hand.rotation_mode = 'QUATERNION'; hand.rotation_quaternion = arm_q
    LK.sph("old man hand", (0, 0, 0), 0.035, skin, parent=hand, seg=12, ring=8)
    LK.capsule("old man raised arm", (0, 0, -0.3), (0, 0, -0.02), 0.032, shirt, parent=hand, seg=10)
    for t in (0.0, TF, TF + 0.02, TF + 0.04, TF + 0.06, TF + 0.08, TG):
        hand.location = man_hand(t); hand.keyframe_insert("location", frame=D._F(s.T(t)))
    s.appear(hand, 0.0, show=False); s.appear(hand, TF + 0.08); s.appear(hand, TG - 0.08, show=False)
    caused(s, hand)
    feet = Vector(piv_parent.location)
    for k in range(2):
        q = feet + fall * (0.25 + 0.4 * k)
        FX.steam(base=(q.x, q.y, 0.0), w=0.45, h=0.8, dens=8.0, col=(0.82, 0.8, 0.78), seed=30.0 + k, name=f"old man smoke {k}",
                 keys=[(0.0, 0.0), (s.T(TF + 0.08), 0.0), (s.T(TF + 0.12), 1.0), (s.T(TU), 0.5), (s.T(1.0), 0.2)])
    grip = _E("old man grip", loc=tuple(man_hand(TG))); grip.rotation_mode = 'QUATERNION'; grip.rotation_quaternion = arm_q
    LK.sph("old man grip hand", (0, 0, 0), 0.035, skin, parent=grip, seg=12, ring=8)
    LK.capsule("old man grip arm", (0, 0, -0.3), (0, 0, -0.02), 0.032, shirt, parent=grip, seg=10)
    s.appear(grip, 0.0, show=False); s.appear(grip, TG - 0.08)
    keys = [(0.0, REST), (TF, REST), (TF + 0.04, REST), (TF + 0.09, REST), (TF + 0.13, REST), (TF + 0.19, REST), (TG - 0.06, man_hand(TG)), (TG, man_hand(TG))]
    keys += [(TG + (TU - TG) * k / 6, man_hand(TG + (TU - TG) * k / 6)) for k in range(1, 7)] + [(0.8, man_hand(TU))]
    s.handle(grip, keys, side="R", back=None, both=False, lead=0.6)
    nm = ["parking lot", "burn center", "lot lamp", "old man", "bay line"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", man), (0.04, "face", "worried"), (TF + 0.04, "face", "alarmed"), (TG - 0.05, "look", grip, 0.4), (TG + 0.02, "face", "determined"),
           (0.74, "look", bld, 0.5), (0.88, "look", "lens", 0.9), (0.9, "face", "sad")])
    s.happens("outside the burn center at noon an old man with white hair and a cane falls flat on the black parking lot beside him and smoke rises where he lies; he grabs the old man's raised hand and hauls him up, while the counter on the clinic wall clicks up to 136 burn patients",
              _meshes(man), TF, TU, moves=[grip])
    s.grips = tuple(s.grips) + ("old man grip hand",)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a test bench in the desert sun: a slab of black asphalt and a slab of white concrete side by side on it at his
    hand. Thick shafts of sunlight rain down on both: on the white they bounce straight back up, on the black they
    sink in and it starts to glow orange and shimmer. He pushes the big thermometer's probe into the black slab and
    its needle swings round to 170"""
    s = D.Shot(globals(), "desert_test_bench")
    s.sky("afternoon", sun_az=-60)
    s.ground("rock", area=(-14, 14, -6, 40))
    s.hero(u=0.2, height=0.36, face_v=0.42, cam_h=0.8, yaw=36)
    rt, fh, yc = basis(s)
    sun = Vector((-0.45, 0.3, 1.0)).normalized()
    UPP = (0.45, 0.8, 0.45); DNP = (0.45, 0.8, 0.2); PL = 0.22
    s.sc.frame_set(1)
    gu = Vector(s.hand_point("R", UPP, 0.0)); gd = Vector(s.hand_point("R", DNP, 0.0))
    tip = gd + rt * 0.15 - Vector((0, 0, 0.12 + 0.22))   # the probe's tip when it is pushed down
    TZ = tip.z - 0.03                                    # the slab's bottom: the tip ends 3 cm into it
    tc = tip - rt * 0.0; tc.z = 0.0
    wood = _mat("bench steel", "#7E858C", rough=0.4, metal=0.7)
    bench = _E("test bench", loc=tuple(tc)); bench.rotation_euler = (0, 0, yc)
    LK.box("test bench top", (0.36, 0, TZ - 0.02), (1.16, 0.46, 0.04), wood, bev=0.01, parent=bench)
    for sx in (-1, 1):
        for sy in (-1, 1):
            LK.box("test bench leg", (0.36 + sx * 0.54, sy * 0.19, (TZ - 0.04) / 2), (0.04, 0.04, TZ - 0.04), wood, bev=0.005, parent=bench)
    hm, hb = hot_asphalt_mat("slab blacktop hot")
    key_emit(s, hb, [(0.0, 0.0), (0.15, 0.0), (0.7, 0.03), (1.0, 0.04)])
    blk = LK.box("black test slab", (0.0, 0, TZ + 0.03), (0.4, 0.4, 0.06), hm, bev=0.01, parent=bench)
    wht = LK.box("white concrete slab", (0.5, 0, TZ + 0.03), (0.4, 0.4, 0.06), FX.ph_mat("concrete_floor_02", scale=0.6, tint="#F1EEE6", name="white slab concrete"), bev=0.01, parent=bench)
    s.sc.frame_set(1); bpy.context.view_layer.update()
    bw = blk.matrix_world.translation.copy(); ww = wht.matrix_world.translation.copy()
    FX.steam(base=(bw.x, bw.y, TZ + 0.06), w=0.55, h=0.9, dens=4.0, col=(0.95, 0.9, 0.85), seed=2.0, name="black slab steam",
             keys=[(0.0, 0.0), (s.T(0.3), 0.0), (s.T(0.8), 1.0), (s.T(1.0), 1.0)])
    s.glow(tuple(bw + Vector((0, 0, 0.15))), power=8.0, col=(1.0, 0.35, 0.1), keys=[(0.0, 0.0), (0.2, 0.0), (0.8, 1.0), (1.0, 1.0)], r=0.3, name="black slab glow")
    LK.text("label black", "ASPHALT", tuple(bw - fh * 0.235 + Vector((0, 0, -0.01))), 0.075, (RAD(90), 0, yc), _mat("label chalk", "#F4F2EC", rough=0.5), extrude=0.002)
    LK.text("label white", "CONCRETE", tuple(ww - fh * 0.235 + Vector((0, 0, -0.01))), 0.075, (RAD(90), 0, yc), _mat("label chalk", "#F4F2EC", rough=0.5), extrude=0.002)
    cactus("bench saguaro", s.at(0.9, 6.0), h=1.7, seed=4)
    for k, u in enumerate((0.35, 0.6, 0.8)):
        s.model("shrub_01", u=u, depth=5.0 + k, scale=0.6, name=f"desert shrub {k}")
    # the sun's shafts, thick
    bm = _mat("sunbeam", "#FFE9A0", rough=0.3, emit=9.0)
    rnd = random.Random(11)
    for k in range(8):
        tgt = bw + rt * rnd.uniform(-0.18, 0.18) + fh * rnd.uniform(-0.15, 0.15); tgt.z = TZ + 0.065
        t0 = 0.08 + 0.08 * k
        fly(s, beam(f"sunbeam black {k}", bm, r=0.035, L=0.7), tgt + sun * 3.0, tgt - sun * 0.05, t0, t0 + 0.1)
    for k in range(6):
        tgt = ww + rt * rnd.uniform(-0.18, 0.18) + fh * rnd.uniform(-0.15, 0.15); tgt.z = TZ + 0.065
        t0 = 0.1 + 0.1 * k; out = Vector((-sun.x, -sun.y, sun.z)).normalized()
        fly(s, beam(f"sunbeam white in {k}", bm, r=0.035, L=0.7), tgt + sun * 3.0, tgt, t0, t0 + 0.09)
        fly(s, beam(f"sunbeam white out {k}", bm, r=0.035, L=0.7), tgt, tgt + out * 3.0, t0 + 0.09, t0 + 0.2)
    # the thermometer: a dial with a grip on its near side and a probe under it; he pushes it down into the black slab
    gr = _E("probe thermometer handle", loc=tuple(gu))
    r = 0.12
    dc = rt * 0.15                                   # the dial's centre, out from his grip
    face = _E("probe thermometer face", parent=gr, loc=tuple(dc)); face.rotation_euler = (0, 0, yc)
    LK.cyl("probe thermometer case", (0, 0.0, 0), r + 0.02, 0.04, _mat("dial case", "#B9BEC4", rough=0.25, metal=0.9), rot=(RAD(90), 0, 0), v=48, parent=face)
    LK.cyl("probe thermometer dial", (0, -0.022, 0), r, 0.004, _mat("dial face", "#F6F3EA", rough=0.4), rot=(RAD(90), 0, 0), v=48, parent=face)
    for k in range(9):
        a_ = RAD(-120 + 230 * k / 8)
        LK.box(f"probe thermometer tick {k}", (0.85 * r * math.sin(a_), -0.026, 0.85 * r * math.cos(a_)), (0.01, 0.003, 0.03),
               _mat("dial red zone", "#D8432A", rough=0.4) if k >= 6 else _mat("dial tick", "#22252A", rough=0.5), bev=0.0, parent=face).rotation_euler = (0, -a_, 0)
    nd = _E("probe thermometer needle pivot", parent=face, loc=(0, -0.03, 0))
    LK.box("probe thermometer needle", (0, 0, 0.4 * r), (0.01, 0.004, 0.8 * r), _mat("needle red", "#C0221A", rough=0.4), bev=0.0, parent=nd)
    _key(nd, "rotation_euler", [(0.0, Euler((0, RAD(120), 0))), (0.3, Euler((0, RAD(120), 0))), (0.72, Euler((0, RAD(-110), 0))), (1.0, Euler((0, RAD(-106), 0)))], s)
    caused(s, nd)
    readout(s, "probe thermometer reading", face, r, "170°F", 0.72, size=0.055)
    LK.box("probe thermometer grip", (0.0, 0, 0), (0.04, 0.04, 0.06), _mat("grip black", "#1A1C1F", rough=0.6), bev=0.01, parent=gr)
    LK.box("probe thermometer arm", tuple(dc * 0.5), (dc.length, 0.02, 0.02), _mat("dial case", "#B9BEC4", rough=0.25, metal=0.9), bev=0.004, parent=gr).rotation_euler = (0, 0, yc)
    LK.cyl("probe thermometer probe", tuple(dc + Vector((0, 0, -r - PL / 2))), 0.008, PL, _mat("probe steel", "#9AA1A8", rough=0.3, metal=0.9), v=8, parent=gr)
    hop(s, [(0.0, 0.0), (0.8, 0.0), (0.85, 0.19), (0.9, 0.2), (0.95, 0.0), (1.0, 0.0)])
    s.handle(gr, [(0.0, UPP), (0.15, UPP), (0.3, DNP), (0.8, DNP), (0.85, UPP), (0.9, UPP), (0.95, UPP), (1.0, UPP)], side="R", back=None, under=-0.02, both=False, lead=0.5)
    nm = ["test bench", "black test slab", "white concrete slab", "label", "black slab", "sunbeam", "desert shrub", "bench saguaro", "probe thermometer"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", blk), (0.04, "face", "determined"), (0.5, "look", face, 0.6), (0.7, "face", "surprised"), (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.happens("on a test bench in the desert sun he pushes a big dial thermometer's probe into a slab of black asphalt beside a slab of white concrete: thick shafts of sunlight bounce straight off the white but sink into the black, which glows orange and shimmers, and the needle swings round to 170°F",
              _meshes(gr) + [blk], 0.15, 0.75, moves=[gr])
    s.grips = tuple(s.grips) + ("probe thermometer grip",)
    return s.done()


def shot4():
    """a quiet suburban street at dawn, the road black and shimmering already. He works a spray wand on a hose from the
    sealer tank beside him: a jet of pale grey seal arcs out onto the road and the pale coat runs away from him along
    the street; where it lands, the shimmer dies. A roadside board comes up: 12°F COOLER"""
    s = D.Shot(globals(), "dawn_street_coating")
    s.sky("dawn", sun_az=-110)
    s.ground("lawn", area=(-14, 14, -6, 40))
    s.hero(u=0.18, height=0.3, face_v=0.4, cam_h=0.7, yaw=34)
    rt, fh, yc = basis(s)
    r0 = fh * 1.1
    lane(s, "black street", r0 - Vector((0, 0, 0.045)), rt, 30.0, 1.6, line=False, shoulders=0.0, seed=6)
    con = FX.ph_mat("concrete_floor_02", scale=1.2, tint="#CFC9BE", name="kerb concrete")
    cq = fh * 0.3; LK.box("kerb stone", (cq.x, cq.y, -0.01), (30.0, 0.1, 0.06), con, bev=0.01).rotation_euler = (0, 0, yc)
    s.model("street_lamp_01", u=0.35, depth=4.6, scale=0.75, name="kerb lamp")
    for k, (u, d, w_, rf) in enumerate(((0.45, 7.5, "#E8E1D2", "#6B7A88"), (0.75, 8.5, "#C9D6C4", "#7A4A3A"), (0.08, 9.0, "#E2C9A0", "#5A5F66"))):
        s.kit("house", u=u, depth=d, wall=w_, roof=rf, yaw=yc, seed=10 + k)
    for k, u in enumerate((0.3, 0.62, 0.95)):
        s.model("shrub_02", u=u, depth=5.5, scale=0.8, name=f"yard shrub {k}")
    # the pale coat: an empty at its start edge, its length driven by the front of the jet
    x0 = 0.35; xs = (x0 + 0.05, 1.05)
    pv = _E("pale seal coat", loc=tuple(rt * x0 + r0)); pv.rotation_euler = (0, 0, yc)
    LK.box("pale seal coat slab", (0.5, 0, 0.012), (1.0, 0.9, 0.006), _mat("seal pale grey", "#C9C6BE", rough=0.8), bev=0.0, parent=pv)
    T0, T1 = 0.15, 0.78
    def front(t):
        u = max(0.0, min(1.0, (t - s.T(T0)) / (s.T(T1) - s.T(T0))))
        u = u * u * (3 - 2 * u); return xs[0] + (xs[1] - xs[0]) * u
    _lin_keys(pv, "scale", lambda t: Vector((max(0.01, front(t) - x0), 1, 1)), s, step=1)
    caused(s, pv)
    # the shimmer over the black: each patch dies as the coat reaches it
    for k in range(4):
        xk = 1.0 + 1.3 * k; q = rt * xk + r0
        tk = T0 + (T1 - T0) * ((xk - xs[0]) / (xs[1] - xs[0])) ** 0.7
        FX.steam(base=(q.x, q.y, 0.0), w=1.3, h=0.7, dens=2.2, col=(0.95, 0.9, 0.85), seed=5.0 + k, name=f"street steam {k}",
                 keys=[(0.0, 1.0), (s.T(max(0.0, tk - 0.02)), 1.0), (s.T(min(1.0, tk + 0.12)), 0.0), (s.T(1.0), 0.0)])
    # the sealer tank on its cart beside him, the hose to his wand
    tq = -rt * 0.55 + fh * 0.2
    LK.cyl("sealer tank", (tq.x, tq.y, 0.2), 0.16, 0.34, _mat("tank yellow", "#E2B32A", rough=0.4, metal=0.3), v=24)
    LK.box("sealer tank base", (tq.x, tq.y, 0.03), (0.4, 0.3, 0.04), _mat("tank base", "#2E3236", rough=0.5), bev=0.01)
    HOLD = (0.45, 0.85, -0.1)
    wand = _E("spray wand", loc=tuple(s.hand_point("R", HOLD, 0.0)))
    wm_ = _mat("wand steel", "#8C939A", rough=0.3, metal=0.8)
    tip_l = rt * 0.3 + fh * 0.05 + Vector((0, 0, 0.02))
    sh = LK.cyl("spray wand pipe", tuple(tip_l / 2), 0.012, tip_l.length, wm_, v=10, parent=wand)
    sh.rotation_mode = 'QUATERNION'; sh.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(tip_l.normalized())
    LK.sph("spray wand nozzle", tuple(tip_l), 0.02, _mat("nozzle black", "#1A1C1F", rough=0.4), parent=wand, seg=12, ring=8)
    LK.box("spray wand grip", (0, 0, 0), (0.05, 0.04, 0.06), _mat("grip black", "#1A1C1F", rough=0.6), bev=0.01, parent=wand)
    hop(s, [(0.0, 0.0), (0.8, 0.0), (0.86, 0.16), (0.9, 0.17), (0.96, 0.0), (1.0, 0.0)])
    s.handle(wand, [(0.0, (0.35, 0.75, -0.3)), (T0 - 0.05, HOLD), (0.45, (0.45, 0.85, 0.05)), (T1, (0.45, 0.85, 0.2))] + [(t, (0.45, 0.85, 0.2)) for t in (0.8, 0.83, 0.86, 0.88, 0.9, 0.93, 0.96, 1.0)],
             side="R", back=None, both=False, lead=0.6)
    jm = _mat("seal jet grey", "#BDB9B0", rough=0.25)
    jet = LK.cyl("seal jet", (0, 0, 0), 0.022, 1.0, jm, v=10); jet.visible_shadow = False
    jet.rotation_mode = 'QUATERNION'
    fan = []
    for k, sp in enumerate((-0.18, 0.18)):
        f_ = LK.cyl(f"seal jet spray {k}", (0, 0, 0), 0.01, 1.0, jm, v=8); f_.visible_shadow = False; f_.rotation_mode = 'QUATERNION'; fan.append((f_, sp))
    def tip_at(t):
        s.sc.frame_set(D._F(t)); bpy.context.view_layer.update(); return wand.matrix_world @ tip_l
    for f in range(1, s.NF + 1):
        t = (f - 1) / D.FPS; a = tip_at(t); b = rt * max(x0 + 0.1, front(t) - 0.05) + r0; b.z = 0.01
        d = b - a; jet.location = (a + b) / 2; jet.scale = (1, 1, max(0.01, d.length))
        jet.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
        for p in ("location", "scale", "rotation_quaternion"): jet.keyframe_insert(p, frame=f)
        for f_, sp in fan:
            b2 = b + fh * sp; d2 = b2 - a
            f_.location = (a + b2) / 2; f_.scale = (1, 1, max(0.01, d2.length)); f_.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d2.normalized())
            for p in ("location", "scale", "rotation_quaternion"): f_.keyframe_insert(p, frame=f)
    for o in [jet] + [f_ for f_, _ in fan]:
        s.appear(o, 0.0, show=False); s.appear(o, T0); s.appear(o, T1 + 0.02, show=False)
    caused(s, jet, *[f_ for f_, _ in fan])
    hose = LK.cyl("sealer hose", tuple((tq + Vector((0, 0, 0.3)) + Vector(s.hand_point("R", HOLD, 0.0))) / 2), 0.012, 0.6, _mat("hose black", "#202224", rough=0.7), v=8)
    hose.parent = wand; hose.matrix_parent_inverse = wand.matrix_world.inverted()
    hose.rotation_mode = 'QUATERNION'; hv = Vector(s.hand_point("R", HOLD, 0.0)) - (tq + Vector((0, 0, 0.3)))
    hose.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(hv.normalized()); hose.scale = (1, 1, hv.length / 0.6)
    # two road thermometers: over the black, and over the stretch he seals, whose needle drops as the coat goes under it
    for nmx, xk, a1, txt, ta in (("black road thermometer", 1.3, 110, "170°F", 0.0), ("sealed road thermometer", 0.72, 78, "158°F", 0.62)):
        q = rt * xk + fh * 2.4; c = Vector((q.x, q.y, 0.78))
        dr = dial(s, nmx, c, yc, r=0.2, t0=0.0 if ta == 0.0 else 0.45, t1=0.01 if ta == 0.0 else 0.62, a0=110, a1=a1)
        readout(s, nmx + " reading", dr, 0.2, txt, ta, size=0.06)
    nm = ["black street", "kerb", "house", "yard shrub", "pale seal", "street steam", "sealer", "spray wand", "seal jet", "road thermometer"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", wand), (0.04, "face", "determined"), (0.3, "look", pv, 0.6), (0.64, "look", Vector((rt * 0.72 + fh * 2.4).to_tuple())), (0.66, "face", "pleased"), (0.9, "look", "lens", 0.9)])
    s.happens("on a quiet street at dawn he sprays a thick jet of pale grey seal from a hose wand and the pale coat runs away from him along the black road; where it lands the heat shimmer dies, and the road thermometer over it drops from 170 to 158 while the one over the black road stays at 170",
              _meshes(wand) + [jet] + _meshes(pv), T0, T1, moves=[wand])
    s.grips = tuple(s.grips) + ("spray wand grip",)
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """noon at a bus stop on the pale sealed street: the road is bright in the glare. He holds up a sunshade umbrella,
    but the sunlight comes down onto the pale road and bounces straight back UP at him and at the old man waiting under
    the shelter; the ice cream in his hand melts and drips sizzling onto the road; he hops from foot to foot. On the stop's pole a board: STREET 150°F"""
    s = D.Shot(globals(), "bus_stop_glare_noon")
    s.sky("noon", sun_az=-20)
    s.ground("gravel", area=(-14, 14, -6, 40))
    s.hero(u=0.26, height=0.3, face_v=0.38, cam_h=0.72, yaw=28)
    rt, fh, yc = basis(s)
    pale = FX.ph_mat("concrete_floor_worn_001", scale=1.6, tint="#D9D5CC", name="sealed street pale")
    lane(s, "sealed street", fh * 1.6 - Vector((0, 0, 0.045)), rt, 30.0, 4.4, mat=pale, line=True, seed=8)
    for k, (u, wl, rf) in enumerate(((0.12, "#E0C9A2", "#9C4B34"), (0.5, "#D6B38E", "#7A4A3A"), (0.92, "#EAD9B8", "#B5573A"))):
        s.kit("house", u=u, depth=11.0 + k, wall=wl, roof=rf, yaw=yc, seed=20 + k, storeys=1, pitch=12)
    cactus("stop saguaro", s.at(0.98, 6.0), h=1.5, seed=7)
    for k, u in enumerate((0.25, 0.42, 0.62)):
        s.model("shrub_03", u=u, depth=7.5, scale=0.7, name=f"verge shrub {k}")
    # the shelter and the old man waiting in it
    sq = s.at(0.72, 3.6)
    root = _E("bus shelter", loc=(sq.x, sq.y, 0)); root.rotation_euler = (0, 0, yc)
    stl = _mat("shelter steel", "#5D646B", rough=0.4, metal=0.7)
    for sx in (-1, 1):
        LK.box("bus shelter post", (sx * 0.8, 0.25, 0.75), (0.05, 0.05, 1.5), stl, bev=0.005, parent=root)
    LK.box("bus shelter roof", (0, 0.1, 1.52), (1.8, 0.7, 0.05), stl, bev=0.01, parent=root)
    LK.box("bus shelter back", (0, 0.42, 0.8), (1.6, 0.02, 1.1), _mat("shelter glass", "#A9C4D4", rough=0.1, metal=0.1), bev=0.003, parent=root)
    LK.box("bus shelter bench", (0, 0.3, 0.3), (1.4, 0.22, 0.04), _mat("bench wood", "#8A5E3A", rough=0.7), bev=0.01, parent=root)
    man = person("old man waiting", "#E3E0D6", pants="#6B6458", skin="#D2A988", hair="#D9D9D6", h=1.05)
    mq = Vector((sq.x, sq.y, 0)) - rt * 0.35 - fh * 0.15; man.location = mq; man.rotation_euler = (0, 0, yc - RAD(70))
    bq = Vector((sq.x, sq.y, 0)) + rt * 1.15 - fh * 0.1
    band_sign(s, "street temperature board", [("STREET", 0.07, 0.07), ("150°F", 0.13, -0.07)], Vector((bq.x, bq.y, 1.0)), yc, w=0.62, h=0.36)
    # the glare: the pale road under him and the old man goes white hot and throws light UP into them, shimmering
    gl = _mat("road glare white", "#FFF6DA", rough=0.3, emit=0.0)
    gb = [n for n in gl.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    gb.inputs["Emission Color"].default_value = (1.0, 0.96, 0.85, 1)
    for t, v in ((0.0, 0.2), (0.15, 0.2), (0.35, 2.5), (1.0, 3.0)):
        gb.inputs["Emission Strength"].default_value = v; gb.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    pass
    for k, c in enumerate((Vector((0, 0, 0)) - fh * 0.2 + rt * 0.25, mq - fh * 0.1)):
        FX.steam(base=(c.x, c.y, 0.0), w=0.9, h=1.0, dens=0.7, col=(0.97, 0.95, 0.9), seed=12.0 + k, name=f"road steam shimmer {k}",
                 keys=[(0.0, 0.2), (s.T(0.2), 0.2), (s.T(0.5), 1.0), (s.T(1.0), 1.0)])
    # an ice-cream cone in his hand: in the glare it melts and drips, and each drip sizzles on the road
    OUTP = (0.5, 0.85, 0.0)
    cone = _E("ice cream cone", loc=tuple(s.hand_point("R", OUTP, 0.0)))
    LK.sph("ice cream cone wafer", (0, 0, 0.04), 0.04, _mat("wafer tan", "#C98B47", rough=0.7), scale=(1.0, 1.0, 2.0), parent=cone, seg=16, ring=10)
    scoop = LK.sph("ice cream scoop", (0, 0, 0.13), 0.055, _mat("ice cream pink", "#F3A6B8", rough=0.5), parent=cone, seg=20, ring=12)
    _key(scoop, "scale", [(0.0, Vector((1, 1, 1))), (0.2, Vector((1, 1, 1))), (0.8, Vector((0.6, 0.6, 0.35))), (1.0, Vector((0.55, 0.55, 0.3)))], s)
    caused(s, scoop)
    # the hot-foot hop: he cannot stand still on it
    ks = [(0.0, 0.0)]
    for k in range(3):
        t = 0.2 + 0.2 * k; ks += [(t, 0.0), (t + 0.05, 0.16), (t + 0.08, 0.17), (t + 0.13, 0.0)]
    ks += [(1.0, 0.0)]
    hop(s, ks)
    s.handle(cone, [(0.0, OUTP)] + [(t, OUTP) for t, _ in ks[1:]], side="R", back=None, both=False, lead=0.6)
    pink = _mat("ice cream pink", "#F3A6B8", rough=0.5)
    for k, t0 in enumerate((0.3, 0.46, 0.62, 0.76)):
        s.sc.frame_set(D._F(s.T(t0))); bpy.context.view_layer.update()
        p = scoop.matrix_world.translation + rt * 0.05 - Vector((0, 0, 0.05))
        g = Vector((p.x, p.y, 0.005))
        dr = LK.sph(f"ice cream drip {k}", tuple(p), 0.015, pink, scale=(1, 1, 1.4), seg=10, ring=8)
        s.appear(dr, 0.0, show=False); s.appear(dr, t0); t1 = t0 + 0.05
        s.fall(dr, p, g, t0, t1); s.appear(dr, t1, show=False)
        pu = LK.sph(f"ice cream puddle {k}", (g.x + 0.02 * k, g.y, 0.002), 0.045 + 0.01 * k, pink, scale=(1.0, 1.0, 0.12), seg=20, ring=8)
        s.appear(pu, 0.0, show=False); s.appear(pu, t1)
        FX.steam(base=(g.x, g.y, 0.0), w=0.25, h=0.5, dens=6.0, col=(0.95, 0.94, 0.93), seed=40.0 + k, name=f"drip sizzle steam {k}",
                 keys=[(0.0, 0.0), (s.T(t1 - 0.01), 0.0), (s.T(t1 + 0.03), 1.0), (s.T(min(1.0, t1 + 0.2)), 0.2), (s.T(1.0), 0.1)])
    nm = ["sealed street", "bus shelter", "old man", "street temperature", "glare", "ice cream", "house", "stop saguaro", "verge shrub", "drip sizzle", "road steam"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", "lens", 0.5), (0.04, "face", "worried"), (0.2, "look", Vector((0.3, 0.6, 0.0)), 0.5), (0.22, "face", "alarmed"), (0.55, "look", man, 0.6),
           (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.happens("at a noon bus stop on the pale sealed street the road glares up into him and the old man waiting in the shelter: the ice-cream cone in his hand melts and drips, each drip sizzling on the road, and he hops from foot to foot on the hot ground",
              [scoop], 0.2, 0.9, moves=[cone])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
