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


# ======================================================================================================= shot 1
def shot1():
    """a Phoenix sidewalk at noon: pale concrete under a hard sun, the black road beyond with heat shimmering off it, a
    stucco house and saguaros across the street. He holds out an egg and lets it drop: it hits the sidewalk and fries
    flat at once in a burst of steam, and he jumps back"""
    s = D.Shot(globals(), "phoenix_sidewalk_noon")
    s.sky("noon", sun_az=-35)
    s.ground("sand", area=(-14, 14, -6, 40))
    s.hero(u=0.3, height=0.32, face_v=0.4, cam_h=0.62, yaw=24)
    rt, fh, yc = basis(s)
    con = FX.ph_mat("concrete_floor_02", scale=1.2, tint="#CFC6B8", name="sidewalk concrete")
    sc = s.at(0.5, 2.2)
    K.box("sidewalk", (sc.x, sc.y, -0.03), (12.0, 3.2, 0.06), con, bev=0.0).rotation_euler = (0, 0, yc)
    jm = _mat("sidewalk joint", "#8E877C", rough=0.8)
    for k in range(-6, 7):
        q = sc + rt * (1.0 * k)
        LK.box(f"sidewalk joint {k}", (q.x, q.y, 0.001), (0.015, 3.2, 0.003), jm, bev=0.0).rotation_euler = (0, 0, yc)
    rc = sc + fh * 3.4
    lane(s, "street", rc - Vector((0, 0, 0.06)), rt, 30.0, 3.2, line=True, shoulders=0.0, seed=1)
    cq = sc + fh * 1.6
    LK.box("curb", (cq.x, cq.y, -0.01), (30.0, 0.12, 0.08), con, bev=0.01).rotation_euler = (0, 0, yc)
    for k in range(6):
        q = rc + rt * (-6 + 2.6 * k)
        pass
    hq = s.at(0.72, 9.0)
    s.kit("house", u=0.72, depth=9.0, wall="#D8B48C", roof="#B5573A", yaw=yc, seed=3, storeys=1, pitch=12)
    s.kit("house", u=0.15, depth=10.5, wall="#E6CFA8", roof="#9C4B34", yaw=yc, seed=5, storeys=1, pitch=12)
    s.model("metal_trash_can", u=0.9, depth=3.0, scale=0.9, name="street trash can")
    s.model("street_lamp_01", u=0.82, depth=4.4, scale=0.75, name="street lamp")
    for k, u in enumerate((0.35, 0.58, 0.85)):
        s.model("shrub_03", u=u, depth=8.0, scale=0.7, name=f"yard shrub {k}")
    cactus("saguaro a", s.at(0.48, 7.0), h=1.6, seed=1); cactus("saguaro b", s.at(0.95, 6.0), h=1.3, seed=2)
    # the heat off the road: a low shimmer that thickens through the shot
    for k in range(3):
        q = rc + rt * (-3.0 + 3.0 * k)
        FX.steam(base=(q.x, q.y, 0.0), w=2.6, h=0.7, dens=1.2, col=(0.95, 0.93, 0.9), seed=3.0 + k, name=f"road steam shimmer {k}")
    # the egg in his hand; at the drop it hides and its twin falls
    HOLD = (0.4, 0.85, 0.05)
    em = _mat("egg shell", "#F2E6D2", rough=0.45)
    egg = _E("held egg", loc=tuple(s.hand_point("R", HOLD, 0.0)))
    LK.sph("held egg shell", (0, 0, 0.07), 0.07, em, scale=(0.82, 0.82, 1.05), parent=egg, seg=20, ring=12)
    TD = 0.34
    s.handle(egg, [(0.0, (0.3, 0.7, -0.15)), (0.18, HOLD), (TD, HOLD), (0.5, HOLD), (0.6, "low")], side="R", back=0.55, both=False, lead=0.6)
    s.sc.frame_set(D._F(s.T(TD))); bpy.context.view_layer.update()
    p0 = egg.matrix_world.translation.copy() + Vector((0, 0, 0.07))
    s.sc.frame_set(1)
    ground = Vector((p0.x, p0.y, 0.07))
    twin = LK.sph("falling egg", tuple(p0), 0.07, em, scale=(0.82, 0.82, 1.05), seg=20, ring=12)
    s.appear(twin, 0.0, show=False); s.appear(twin, TD)
    TL = TD + 0.07
    s.fall(twin, p0, ground, TD, TL)
    s.appear(twin, TL, show=False); s.appear(egg, TD, show=False)
    fr = _E("fried egg", loc=(p0.x, p0.y, 0.003))
    LK.sph("fried egg white", (0, 0, 0.0), 0.2, _mat("egg white cooked", "#F7F4EC", rough=0.35), scale=(1.0, 0.85, 0.06), parent=fr, seg=28, ring=10)
    LK.sph("fried egg white edge", (0.045, 0.03, 0.0), 0.17, _mat("egg white brown", "#E9D2A8", rough=0.5), scale=(1.1, 0.9, 0.04), parent=fr, seg=28, ring=10)
    LK.sph("fried egg yolk", (-0.015, -0.015, 0.018), 0.07, _mat("egg yolk", "#F2A31B", rough=0.25), scale=(1.0, 1.0, 0.55), parent=fr, seg=20, ring=12)
    s.appear(fr, TL)
    _key(fr, "scale", [(0.0, Vector((0.3, 0.3, 1))), (TL, Vector((0.3, 0.3, 1))), (TL + 0.05, Vector((1.0, 1.0, 1))), (1.0, Vector((1.05, 1.05, 1)))], s)
    caused(s, fr)
    FX.steam(base=(p0.x, p0.y, 0.0), w=0.7, h=1.6, dens=10.0, col=(0.96, 0.96, 0.97), seed=9.0, name="egg steam",
             keys=[(0.0, 0.0), (s.T(TL - 0.01), 0.0), (s.T(TL + 0.04), 1.0), (s.T(TL + 0.3), 0.6), (s.T(1.0), 0.35)])
    s.glow((p0.x, p0.y, 0.08), power=25.0, col=(1.0, 0.6, 0.25), keys=[(0.0, 0.0), (TL, 0.0), (TL + 0.04, 1.0), (1.0, 0.5)], r=0.1, name="egg sizzle glow")
    hop(s, [(0.0, 0.0), (TL, 0.0), (TL + 0.05, 0.16), (TL + 0.1, 0.18), (TL + 0.16, 0.0), (TL + 0.19, 0.02), (TL + 0.22, 0.0)])
    s.shake(TL, amp=0.02, dur=0.4)
    nm = ["sidewalk", "street", "curb", "house", "saguaro", "shimmer", "egg", "fried egg", "hydrant", "trash can", "street lamp", "yard shrub"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", egg), (0.04, "face", "pleased"), (TD + 0.02, "look", fr), (TL + 0.01, "face", "alarmed"), (0.82, "look", "lens", 0.9), (0.84, "face", "worried")])
    s.happens("on a Phoenix sidewalk at noon he drops an egg and it fries flat on the concrete at once in a burst of steam, and he jumps back off the hot ground",
              [twin] + _meshes(fr), TD, 0.8, moves=[twin])
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a white hospital burn ward: a blue curtain on a ceiling rail hides the beds. He hauls down on its cord and the
    curtain runs back along the rail: three beds, each with a patient in bandages, the nearest an old man with grey
    hair; on the wall a board, BURN PATIENTS SUMMER 2023: 136"""
    s = D.Shot(globals(), "burn_ward_curtain")
    room = s.room(floor="concrete_floor_02", wall="white_plaster_02", tint="#E4ECEE", w=(-1.6, 3.4), d=(-3.6, 2.4), h=1.85, window=(2.0, 3.1),
                  sky="day", sun_az=-150, lamp=170.0, trim="#B9C3C8", floor_tile=0.8)
    s.hero(u=0.2, height=0.3, face_v=0.4, cam_h=0.85, yaw=28)
    rt, fh, yc = basis(s)
    frame = _mat("bed frame", "#C9CED3", rough=0.3, metal=0.8); mat_ = _mat("mattress white", "#F2F3F1", rough=0.8)
    blanket = _mat("blanket blue", "#7FA3C6", rough=0.9); gauze = _mat("gauze white", "#FBFBF8", rough=0.95)
    beds = []
    for j, u in enumerate((0.52, 0.72, 0.92)):
        q = s.at(u, 2.9 + 0.2 * j)
        b = _E(f"ward bed {j}", loc=(q.x, q.y, 0)); b.rotation_euler = (0, 0, yc)
        LK.box(f"ward bed {j} frame", (0, 0, 0.22), (0.55, 1.05, 0.06), frame, bev=0.01, parent=b)
        for sx in (-1, 1):
            for sy in (-1, 1):
                LK.cyl(f"ward bed {j} leg", (sx * 0.24, sy * 0.48, 0.1), 0.015, 0.2, frame, v=8, parent=b)
        LK.box(f"ward bed {j} head", (0, 0.52, 0.38), (0.55, 0.03, 0.34), frame, bev=0.01, parent=b)
        LK.box(f"ward bed {j} mattress", (0, 0, 0.29), (0.5, 1.0, 0.09), mat_, bev=0.03, parent=b)
        LK.box(f"ward bed {j} pillow", (0, 0.38, 0.36), (0.36, 0.18, 0.07), mat_, bev=0.03, parent=b)
        LK.box(f"ward bed {j} blanket", (0, -0.12, 0.37), (0.52, 0.72, 0.06), blanket, bev=0.025, parent=b)
        # the patient lying in it, head on the pillow, a bandaged arm on the blanket, a bandage round the head
        hair = "#D9D9D6" if j == 0 else ("#3A2A1E" if j == 1 else "#8A8780")
        p = person(f"patient {j}", "#9DB7CF", pants="#9DB7CF", skin="#C69C7E" if j != 1 else "#8A5A3E", hair=hair, h=0.8)
        p.parent = b; p.location = (0, -0.4, 0.42); p.rotation_euler = (RAD(-90), 0, 0)
        LK.capsule(f"patient {j} bandaged arm", (0.14, -0.05, 0.42), (0.14, -0.4, 0.42), 0.035, gauze, parent=b, seg=10)
        LK.cyl(f"patient {j} head bandage", (0, 0.34, 0.45), 0.075, 0.05, gauze, rot=(RAD(90), 0, 0), v=20, parent=b)
        beds.append(b)
    # the board on the wall over the beds
    bq = s.at(0.7, 4.3); band_sign(s, "ward board", [("BURN PATIENTS", 0.075, 0.1), ("SUMMER 2023: 136", 0.11, -0.07)],
                                    Vector((bq.x, bq.y, 1.15)), yc, w=1.2, h=0.42, post=False)
    # the curtain: a ceiling rail across the room in front of the beds, pleats that gather to the right
    ry = s.at(0.5, 2.15); RZ = 1.78
    LK.box("curtain rail", (ry.x + rt.x * 1.0, ry.y + rt.y * 1.0, RZ), (4.2, 0.03, 0.03), frame, bev=0.005).rotation_euler = (0, 0, yc)
    cm = FX.ph_mat("denim_fabric", scale=0.5, tint="#4F86B8", name="curtain blue")
    hp0 = Vector(s.hand_point("R", (0.35, 0.8, 0.35), 0.0)); hp1 = Vector(s.hand_point("R", (0.35, 0.8, -0.45), 0.0))
    cord_x = hp0 - rt * 0.0
    x_l = (cord_x - ry).dot(rt) + 0.08                # the curtain's left edge, just past the cord
    x_r = (s.at(1.05, 2.15) - ry).dot(rt)
    NP = 12; pw = (x_r - x_l) / NP
    pleats = []
    for k in range(NP):
        q = ry + rt * (x_l + pw * (k + 0.5))
        o = LK.box(f"curtain pleat {k}", (q.x, q.y, (RZ + 0.12) / 2), (pw * 1.05, 0.03 + 0.02 * (k % 2), RZ - 0.12), cm, bev=0.01)
        o.rotation_euler = (0, 0, yc + RAD(8 if k % 2 else -8)); pleats.append(o)
    knob = _E("curtain cord pull", loc=tuple(hp0))
    LK.cyl("curtain cord knob", (0, 0, 0), 0.025, 0.06, _mat("cord knob", "#E6E3DA", rough=0.4), v=12, parent=knob)
    s.handle(knob, [(0.0, (0.35, 0.8, 0.35)), (0.1, (0.35, 0.8, 0.35)), (0.42, (0.35, 0.8, -0.45)), (0.55, (0.35, 0.8, -0.45))], side="R", back=0.62, both=False, lead=0.6)
    cord = LK.cyl("curtain cord", (0, 0, 0), 0.0035, 1.0, _mat("cord grey", "#6E7276", rough=0.6), v=6)
    top = Vector((hp0.x, hp0.y, RZ))
    def cord_loc(t):
        s.sc.frame_set(D._F(t)); bpy.context.view_layer.update(); k = knob.matrix_world.translation
        return (top + k) / 2
    def cord_sc(t):
        s.sc.frame_set(D._F(t)); bpy.context.view_layer.update(); k = knob.matrix_world.translation
        return Vector((1, 1, max(0.05, RZ - k.z)))
    _lin_keys(cord, "location", cord_loc, s, step=1); _lin_keys(cord, "scale", cord_sc, s, step=1)
    caused(s, cord)
    # how far the cord has come down drives the pleats: they bunch up at the right end
    def frac(t):
        s.sc.frame_set(D._F(t)); bpy.context.view_layer.update(); z = knob.matrix_world.translation.z
        return max(0.0, min(1.0, (hp0.z - z) / max(1e-3, hp0.z - hp1.z)))
    for k, o in enumerate(pleats):
        x_open = x_r - pw * 0.35 * (NP - k)
        x_shut = x_l + pw * (k + 0.5)
        def loc(t, x_open=x_open, x_shut=x_shut):
            f = frac(t); x = x_shut + (x_open - x_shut) * f
            q = ry + rt * x; return Vector((q.x, q.y, (RZ + 0.12) / 2))
        _lin_keys(o, "location", loc, s, step=2)
    caused(s, *pleats)
    hop(s, [(0.0, 0.0), (0.3, 0.0), (0.38, 0.05), (0.44, 0.0), (0.62, 0.0), (0.68, 0.1), (0.74, 0.0), (1.0, 0.0)])
    nm = ["ward bed", "patient", "ward board", "curtain", "room"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", knob), (0.04, "face", "determined"), (0.44, "look", beds[0], 0.8), (0.46, "face", "sad"), (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.happens("in a white hospital burn ward he hauls down on the curtain cord and the blue curtain runs back along its rail onto three beds of bandaged burn patients, the nearest an old grey-haired man, under a board that says 136 burn patients in summer 2023",
              _meshes(knob) + pleats + [cord], 0.1, 0.6, moves=[knob])
    s.grips = tuple(s.grips) + ("curtain cord knob",)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a desert road being paved under a hard afternoon sun: beside him a fresh strip of black asphalt, beyond it the
    old pale concrete lane. He rakes the black asphalt smooth; shafts of sunlight rain down: those that hit the black
    sink into it and it starts to glow and shimmer, those that hit the pale concrete bounce back up into the sky. The
    big thermometer stuck in the road swings its needle round to 170"""
    s = D.Shot(globals(), "desert_road_paving")
    s.sky("afternoon", sun_az=-60)
    s.ground("rock", area=(-14, 14, -6, 40))
    s.hero(u=0.22, height=0.3, face_v=0.4, cam_h=0.75, yaw=30)
    rt, fh, yc = basis(s)
    sun = Vector((-0.5, 0.35, 1.0)).normalized()
    # the strips: fresh black beside him, the pale old lane beyond, gravel under his feet
    hot = FX.ph_mat("asphalt_02", scale=1.0, tint="#3A3734", name="fresh asphalt hot", bump=1.4)
    bs = [n for n in hot.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]; bs.inputs["Emission Color"].default_value = (0.9, 0.12, 0.02, 1)
    for t, v in ((0.0, 0.0), (0.15, 0.0), (0.75, 0.12), (1.0, 0.15)):
        bs.inputs["Emission Strength"].default_value = v; bs.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    a0 = rt * 0.3 + fh * 0.05                       # the black strip runs out to frame right from just beside him
    bc = a0 + rt * 5.0 + fh * 0.25
    blk = lane(s, "fresh blacktop", bc - Vector((0, 0, 0.03)), rt, 10.0, 0.9, mat=hot, shoulders=0.25, seed=3)["deck"]
    con = FX.ph_mat("concrete_floor_worn_001", scale=1.4, tint="#E3DCCF", name="old pale lane")
    pc = bc + fh * 1.3
    pal = lane(s, "pale lane", pc - Vector((0, 0, 0.03)), rt, 12.0, 1.3, mat=con, seed=4)["deck"]
    for k in range(4):
        q = bc + rt * (-3.5 + 2.6 * k)
        FX.steam(base=(q.x, q.y, 0.0), w=2.2, h=0.9, dens=2.0, col=(0.95, 0.9, 0.85), seed=2.0 + k, name=f"blacktop steam {k}",
                 keys=[(0.0, 0.0), (s.T(0.25), 0.0), (s.T(0.8), 1.0), (s.T(1.0), 1.0)])
    s.glow(tuple(bc + Vector((0, 0, 0.3))), power=120.0, col=(1.0, 0.4, 0.12), keys=[(0.0, 0.0), (0.2, 0.0), (0.8, 1.0), (1.0, 1.0)], r=1.5, name="asphalt glow")
    cactus("roadside saguaro", s.at(0.9, 8.0), h=1.7, seed=4)
    for k, u in enumerate((0.3, 0.55, 0.75)):
        s.model("shrub_01", u=u, depth=6.0 + k, scale=0.6, name=f"desert shrub {k}")
    s.model("concrete_road_barrier", u=0.45, depth=4.6, scale=0.8, name="road barrier")
    # the sun's shafts
    bm = _mat("sunbeam", "#FFE38A", rough=0.3, emit=12.0)
    rnd = random.Random(11)
    for k in range(9):
        tgt = bc + rt * rnd.uniform(-4.2, 2.5) + fh * rnd.uniform(-0.3, 0.3); tgt.z = 0.016
        t0 = 0.12 + 0.07 * k
        b = beam(f"sunbeam black {k}", bm, r=0.03, L=1.1); fly(s, b, tgt + sun * 4.0, tgt - sun * 0.3, t0, t0 + 0.14)
    for k in range(3):
        tgt = pc + rt * (-2.5 + 2.2 * k); tgt.z = 0.012
        t0 = 0.18 + 0.15 * k; out = Vector((sun.x, sun.y, sun.z)); out.z = sun.z; out = Vector((-sun.x * 0.4 + 0.2, -sun.y, sun.z)).normalized()
        b = beam(f"sunbeam pale in {k}", bm, r=0.03, L=1.1); fly(s, b, tgt + sun * 4.0, tgt, t0, t0 + 0.12)
        b2 = beam(f"sunbeam pale out {k}", bm, r=0.03, L=1.1); fly(s, b2, tgt, tgt + out * 4.0, t0 + 0.12, t0 + 0.26)
    # the thermometer stuck in the road
    dq = s.at(0.74, 3.4); dc = Vector((dq.x, dq.y, 0.95))
    dial(s, "road thermometer", dc, yc, r=0.24, t0=0.2, t1=0.7)
    tag = band_sign(s, "road reading", [("170°F", 0.14, 0.0)], dc - Vector((0, 0, 0.42)) - fh * 0.05, yc, w=0.5, h=0.2, post=False)
    s.appear(tag, 0.0, show=False); s.appear(tag, 0.7)
    # his rake: the shaft from his hand down to the head on the black
    rk = _E("rake")
    SIDE = (0.25, 0.85, -0.35)
    s.sc.frame_set(1); hp = Vector(s.hand_point("R", SIDE, 0.0)); rk.location = hp
    wd = _mat("rake handle", "#B98A55", rough=0.6); st_ = _mat("rake steel", "#6A7075", rough=0.4, metal=0.8)
    foot = rt * 0.22 + fh * 0.18; foot.z = -(hp.z - 0.03)
    mid = foot / 2; L = foot.length
    sh = LK.cyl("rake shaft", tuple(mid), 0.012, L, wd, v=10, parent=rk)
    sh.rotation_mode = 'QUATERNION'; sh.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(foot.normalized())
    head = LK.box("rake head", tuple(foot + Vector((0, 0, 0.015))), (0.04, 0.26, 0.03), st_, bev=0.004, parent=rk)
    head.rotation_euler = (0, 0, yc)
    for j in range(7):
        q = foot + fh * (-0.11 + 0.037 * j) + Vector((0, 0, -0.005))
        LK.box(f"rake tine {j}", tuple(q), (0.008, 0.008, 0.02), st_, bev=0.0, parent=rk)
    P = lambda a: hp + rt * (0.06 * a)
    s.handle(rk, [(0.0, hp), (0.12, P(1)), (0.24, P(-0.4)), (0.36, P(1.2)), (0.48, P(-0.4)), (0.6, P(1.0)), (0.72, P(0)), (1.0, P(0))],
             side="R", back=None, under=0.0, both=False, lead=0.6)
    hop(s, [(0.0, 0.0), (0.74, 0.0), (0.8, 0.12), (0.86, 0.14), (0.92, 0.0), (1.0, 0.0)])
    nm = ["fresh blacktop", "pale lane", "blacktop steam", "road thermometer", "road reading", "sunbeam", "desert shrub", "road barrier", "roadside saguaro", "rake"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", blk), (0.04, "face", "determined"), (0.5, "look", tuple(dc), 0.6), (0.62, "face", "surprised"), (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.happens("on a desert road he rakes a strip of fresh black asphalt while shafts of sunlight rain down: those that hit the black sink into it and it glows orange and shimmers with heat, those that hit the pale concrete lane bounce back up, and the big road thermometer's needle swings round to 170",
              _meshes(rk), 0.05, 0.75, moves=[rk])
    s.grips = tuple(s.grips) + ("rake shaft",)
    return s.done()


# ======================================================================================================= shot 4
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
    x0 = 0.35; xs = (x0 + 0.05, 5.5)
    pv = _E("pale seal coat", loc=tuple(rt * x0 + r0)); pv.rotation_euler = (0, 0, yc)
    LK.box("pale seal coat slab", (0.5, 0, 0.012), (1.0, 0.9, 0.006), _mat("seal pale grey", "#B9B6AE", rough=0.75), bev=0.0, parent=pv)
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
    s.handle(wand, [(0.0, (0.35, 0.75, -0.3)), (T0 - 0.05, HOLD), (0.45, (0.45, 0.85, 0.05)), (T1, (0.45, 0.85, 0.2)), (0.85, HOLD), (1.0, (0.35, 0.75, -0.3))],
             side="R", back=None, both=False, lead=0.6)
    jet = LK.cyl("seal jet", (0, 0, 0), 0.008, 1.0, _mat("seal jet grey", "#9D9A92", rough=0.3), v=8); jet.visible_shadow = False
    jet.rotation_mode = 'QUATERNION'
    def tip_at(t):
        s.sc.frame_set(D._F(t)); bpy.context.view_layer.update(); return wand.matrix_world @ tip_l
    for f in range(1, s.NF + 1):
        t = (f - 1) / D.FPS; a = tip_at(t); b = rt * max(x0 + 0.1, front(t) - 0.05) + r0; b.z = 0.01
        d = b - a; jet.location = (a + b) / 2; jet.scale = (1, 1, max(0.01, d.length))
        jet.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
        for p in ("location", "scale", "rotation_quaternion"): jet.keyframe_insert(p, frame=f)
    s.appear(jet, 0.0, show=False); s.appear(jet, T0); s.appear(jet, T1 + 0.02, show=False)
    caused(s, jet)
    hose = LK.cyl("sealer hose", tuple((tq + Vector((0, 0, 0.3)) + Vector(s.hand_point("R", HOLD, 0.0))) / 2), 0.012, 0.6, _mat("hose black", "#202224", rough=0.7), v=8)
    hose.parent = wand; hose.matrix_parent_inverse = wand.matrix_world.inverted()
    hose.rotation_mode = 'QUATERNION'; hv = Vector(s.hand_point("R", HOLD, 0.0)) - (tq + Vector((0, 0, 0.3)))
    hose.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(hv.normalized()); hose.scale = (1, 1, hv.length / 0.6)
    bq = s.at(0.78, 3.4)
    board = band_sign(s, "cooler board", [("SEALED STREET", 0.07, 0.07), ("12°F COOLER", 0.11, -0.07)], Vector((bq.x, bq.y, 0.95)), yc, w=0.95, h=0.36)
    s.appear(board, 0.0, show=False); s.appear(board, 0.72)
    hop(s, [(0.0, 0.0), (0.8, 0.0), (0.86, 0.14), (0.9, 0.16), (0.96, 0.0), (1.0, 0.0)])
    nm = ["black street", "kerb", "house", "yard shrub", "pale seal", "street steam", "sealer", "spray wand", "seal jet", "cooler board"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", wand), (0.04, "face", "determined"), (0.3, "look", pv, 0.6), (0.74, "look", board, 0.6), (0.76, "face", "pleased"), (0.9, "look", "lens", 0.9)])
    s.happens("on a quiet street at dawn he sprays a jet of pale grey seal from a hose wand and the pale coat runs away from him along the black road; where it lands the heat shimmer dies, and a board says 12°F cooler",
              _meshes(wand) + [jet] + _meshes(pv), T0, T1, moves=[wand])
    s.grips = tuple(s.grips) + ("spray wand grip",)
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """noon at a bus stop on the pale sealed street: the road is bright in the glare. He holds up a sunshade umbrella,
    but the sunlight comes down onto the pale road and bounces straight back UP at him and at the old man waiting under
    the shelter; he hops from foot to foot. On the stop's pole a board: STREET 150°F"""
    s = D.Shot(globals(), "bus_stop_glare_noon")
    s.sky("noon", sun_az=-150)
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
    for nmx, c, r in (("road glare under him", Vector((0, 0, 0)) - fh * 0.1, 0.45), ("road glare under the man", mq, 0.4)):
        LK.cyl(nmx, (c.x, c.y, 0.004), r, 0.004, gl, v=40).visible_shadow = False
    for nmx, c in (("glare up light", Vector((0, 0, 0)) - fh * 0.25), ("glare up light man", mq - fh * 0.2)):
        s.glow((c.x, c.y, 0.06), power=90.0, col=(1.0, 0.95, 0.8), keys=[(0.0, 0.1), (0.15, 0.1), (0.35, 1.0), (1.0, 1.1)], r=0.3, name=nmx)
    for k, c in enumerate((Vector((0, 0, 0)) - fh * 0.2 + rt * 0.25, mq - fh * 0.1)):
        FX.steam(base=(c.x, c.y, 0.0), w=0.9, h=1.2, dens=1.6, col=(0.97, 0.95, 0.9), seed=12.0 + k, name=f"road steam shimmer {k}",
                 keys=[(0.0, 0.2), (s.T(0.2), 0.2), (s.T(0.5), 1.0), (s.T(1.0), 1.0)])
    # his sunshade, held high: it shades him from the sky, not from the road
    UPP = (0.2, 0.7, 0.55)
    um = _E("sunshade umbrella", loc=tuple(s.hand_point("R", UPP, 0.0)))
    LK.cyl("sunshade pole", (0, 0, 0.25), 0.008, 0.5, _mat("pole black", "#202326", rough=0.4), v=8, parent=um)
    LK.sph("sunshade canopy", (0, 0, 0.5), 0.2, _mat("canopy red", "#C8372D", rough=0.6), scale=(1.0, 1.0, 0.4), parent=um, seg=24, ring=12)
    LK.sph("sunshade tip", (0, 0, 0.585), 0.012, _mat("pole black", "#202326", rough=0.4), parent=um, seg=8, ring=6)
    s.handle(um, [(0.0, UPP), (0.5, UPP), (1.0, UPP)], side="R", back=None, both=False, lead=0.6)
    # the hot-foot hop: he cannot stand still on it
    ks = [(0.0, 0.0)]
    for k in range(5):
        t = 0.2 + 0.13 * k; ks += [(t, 0.0), (t + 0.04, 0.09), (t + 0.08, 0.0)]
    ks += [(1.0, 0.0)]
    hop(s, ks)
    nm = ["sealed street", "bus shelter", "old man", "street temperature", "glare", "sunshade", "house", "stop saguaro", "verge shrub"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.act([(0.02, "look", "lens", 0.5), (0.04, "face", "worried"), (0.2, "look", Vector((0.3, 0.6, 0.0)), 0.5), (0.22, "face", "alarmed"), (0.55, "look", man, 0.6),
           (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.happens("at a noon bus stop on the pale sealed street he holds up a red sunshade, but the pale road under him glares white and throws the sun straight back up into him and into the old man waiting in the shelter, and he hops from foot to foot on the hot ground",
              [o for o in bpy.data.objects if o.name.startswith("road glare")] + [man], 0.15, 0.9)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
