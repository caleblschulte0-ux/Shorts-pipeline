"""the pink sky over Florida was a warning (May 2024: the strongest geomagnetic storm in two decades pushed the
northern lights as far south as Florida; it came from sunspot region AR3664, wider than about fifteen Earths; storm
currents run through the ground and into long power lines; in March 1989 a storm like it blacked out all of Quebec in
about ninety seconds; Lloyd's has warned a bigger one could leave whole regions dark for weeks). Five built places:
a Florida street at night under a pink sky, the face of the sun at the sunspot, a power substation where the lines
start to buzz, a snowed-in Quebec street going dark in 1989, and a small home town whose lights go out under the
aurora."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX
import fx_vehicles as FXV
import fx_animals as FA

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


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def his_step(s, t, dist):
    """a step straight AHEAD along the way he faces: walk_to always turns him to face where he walks, so any other
    direction swings his whole body round first and back after (a root whip the motion check rightly fails)"""
    f = s.hand_point("R", (1.0, 0.0, 0.0), t) - s.hand_point("R", (0.0, 0.0, 0.0), t)
    f = Vector((f.x, f.y, 0)).normalized() * dist
    return (f.x, f.y)


def caused(s, *objs):
    s._caused = getattr(s, "_caused", set()) | {o.name for o in objs}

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


QUEBEC = [(-79.5, 45.0), (-74.5, 45.0), (-71.0, 45.0), (-69.5, 47.5), (-64.5, 48.5), (-61.0, 49.5), (-57.1, 51.4), (-64.0, 52.0),
          (-67.0, 53.0), (-64.5, 60.3), (-69.5, 61.0), (-74.0, 62.5), (-78.0, 62.3), (-77.5, 58.0), (-76.5, 56.0), (-79.0, 54.5),
          (-78.8, 51.5), (-79.5, 47.5)]
USA = [(-124.7, 48.4), (-123.0, 46.0), (-124.0, 42.0), (-120.5, 34.5), (-117.0, 32.5), (-111.0, 31.3), (-106.5, 31.8), (-103.0, 29.0),
       (-99.5, 27.5), (-97.2, 25.9), (-97.4, 28.0), (-94.0, 29.6), (-89.5, 29.2), (-85.0, 29.7), (-83.0, 29.0), (-81.0, 25.2),
       (-80.0, 26.8), (-81.3, 30.5), (-79.0, 33.6), (-75.5, 35.2), (-76.0, 38.5), (-74.0, 40.5), (-70.0, 41.7), (-70.7, 43.0),
       (-67.0, 44.8), (-69.0, 47.3), (-71.5, 45.0), (-75.0, 45.0), (-79.0, 43.3), (-83.0, 42.0), (-82.5, 45.0), (-87.0, 46.5),
       (-89.5, 48.0), (-95.0, 49.0)]


def _inside(pt, poly):
    x, y = pt; c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


def land_map(s, name, W, poly, c, k, top="#1A2A22", edge="#C8D8C0", z=0.0, thick=0.06, off=(0.0, 0.0), tilt=0.0):
    """a country or province as a slab of land, lon/lat poly mapped about lon/lat c, k metres a degree (x across the
    lens, north away from it), with a pale coast line round it. tilt (degrees): the map stands up toward the lens like
    a great wall map leaning back, its foot at the ground. Returns (to_world(lon, lat, out), slab), out = metres off
    its face toward the viewer"""
    import bmesh
    lat0 = math.radians(c[1]); a = math.radians(tilt); la_min = min(p[1] for p in poly)
    rt, fh, yc = basis(s)
    up = fh * math.cos(a) + Vector((0, 0, math.sin(a))); nrm = -fh * math.sin(a) + Vector((0, 0, math.cos(a)))
    base = W(off[0], off[1], z)
    def to_w(lon, lat, out=0.0):
        return base + rt * ((lon - c[0]) * k * math.cos(lat0)) + up * ((lat - (la_min if tilt else c[1])) * k) + nrm * out
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    fr = [bm.verts.new(to_w(lo, la, thick)) for lo, la in poly]; bk = [bm.verts.new(to_w(lo, la, 0.0)) for lo, la in poly]
    bm.faces.new(fr); bm.faces.new(list(reversed(bk)))
    for i in range(len(poly)):
        j = (i + 1) % len(poly); bm.faces.new((fr[i], bk[i], bk[j], fr[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(_mat(f"{name} land", top, rough=0.85))
    pts = [to_w(lo, la, thick + 0.006) for lo, la in poly]
    for i, (p_, q_) in enumerate(zip(pts, pts[1:] + pts[:1])):
        mid = (p_ + q_) / 2; d = q_ - p_
        e = K.cyl(f"{name} coast {i}", tuple(mid), 0.012, d.length + 0.02, _mat(f"{name} coast", edge, rough=0.5, emit=0.4), v=6)
        e.rotation_mode = 'QUATERNION'; e.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return to_w, o


def city_lights(s, name, to_w, poly, n, seed, out_of, bands=6, r=0.05, cities=(), thick=0.06):
    """n lit towns scattered inside poly (denser to the south), each a glowing dot; the dots go dark band by band:
    out_of(lon, lat) -> 0..1 says which band a town falls in, band b goes out at the share given by band_t(b)"""
    rnd = random.Random(seed); xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    mats = []
    for b in range(bands):
        m = bpy.data.materials.get(f"{name} band {b}") or K.mat(f"{name} band {b}", "#1E1A14", rough=0.6)
        bs = m.node_tree.nodes["Principled BSDF"]; bs.inputs["Emission Color"].default_value = (*K.lin("#FFC870"), 1); bs.inputs["Emission Strength"].default_value = 9.0
        mats.append(m)
    pts = list(cities)
    while len(pts) < n:
        lo = rnd.uniform(min(xs), max(xs)); la = min(ys) + (max(ys) - min(ys)) * rnd.random() ** 1.8
        if _inside((lo, la), poly): pts.append((lo, la))
    dots = []
    for i, (lo, la) in enumerate(pts):
        b = min(bands - 1, int(out_of(lo, la) * bands)); big = i < len(cities)
        dots.append(K.sph(f"{name} town {i}", tuple(to_w(lo, la, thick + 0.005)), r * (2.2 if big else rnd.uniform(0.6, 1.3)), mats[b], scale=(1, 1, 1), seg=8, ring=4))
    return mats, dots


# ======================================================================================================= shot 1


# ======================================================================================================= the jellyfish
def ease(u): u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


def frame(s, world=False):
    """local ground coordinates: x across the lens, y away from it, Data at the origin (world=True: the world's own
    axes, for a built room, whose walls stand on them)"""
    rt, fh, yc = basis(s)
    if world: rt, fh, yc = Vector((1, 0, 0)), Vector((0, 1, 0)), 0.0
    def W(x, y, z=0.0): return rt * x + fh * y + Vector((0, 0, z))
    def ob(name, x, y, z, sx, sy, sz, m, bev=0.01):
        o = K.box(name, tuple(W(x, y, z)), (sx, sy, sz), m, bev=bev); o.rotation_euler = (0, 0, yc); return o
    return W, ob, yc


def facing(fh_vec):
    """the yaw that turns a person() (front -Y) to look along fh_vec"""
    return math.atan2(fh_vec.x, -fh_vec.y)


def worker(name, loc, yaw, vest="#E8781E", helmet="#F2F2EE", h=1.2):
    """a plant engineer: a person() in a hi-vis vest with a reflective band and a hard hat"""
    p = person(name, "#2E3A4A", pants="#2A3038", skin="#C89A7A", hair="#3A2A1E", h=h); k = h / 1.2
    vm = _mat(f"vest {vest}", vest, rough=0.6); band = _mat("vest reflective band", "#DADCD6", rough=0.3, metal=0.3)
    LK.capsule(name + " vest", (0, 0, 0.6 * k), (0, 0, 0.8 * k), 0.14 * k, vm, parent=p, seg=16)
    LK.cyl(name + " vest band", (0, 0, 0.66 * k), 0.142 * k, 0.03 * k, band, v=20, parent=p)
    hm = _mat(f"hard hat {helmet}", helmet, rough=0.3)
    LK.sph(name + " hard hat", (0, 0.0, 1.1 * k), 0.105 * k, hm, scale=(1.0, 1.05, 0.7), parent=p, seg=20, ring=10)
    LK.cyl(name + " hard hat brim", (0, -0.02 * k, 1.07 * k), 0.12 * k, 0.012 * k, hm, v=20, parent=p)
    p.location = tuple(loc); p.rotation_euler = (0, 0, yaw)
    return p


def concrete(name="quay concrete", tint="#A8A49C", scale=2.0):
    return FX.ph_mat("concrete_floor_02", scale=scale, tint=tint, name=name, bump=1.0)


def wallcrete(name="wall concrete", tint="#9A968E"):
    return FX.ph_mat("concrete_wall_008", scale=2.5, tint=tint, name=name, bump=1.0)


def steel(name="grate steel", col="#59616A"):
    return _mat(name, col, rough=0.38, metal=0.85)


def emissive(name, col, strength):
    m = bpy.data.materials.get(name)
    if m: return m
    m = K.mat(name, col, rough=0.4); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*K.lin(col), 1); b.inputs["Emission Strength"].default_value = strength
    return m


def dim(s, m, keys, full):
    """a lit material's glow, keyed: keys [(t, 0..1)] shares of the shot"""
    b = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for t, v in keys: b.default_value = full * v; b.keyframe_insert("default_value", frame=D._F(s.T(t)))








def _alpha(m, a):
    m.blend_method = 'BLEND'
    b = m.node_tree.nodes.get("Principled BSDF")
    if b: b.inputs["Alpha"].default_value = a
    return m


PINK, GREEN = "#FF4FA8", "#46F2A0"       # the storm's two colours, in every shot


def curtain_mat(name, bright=1.0, cols=None):
    """an aurora curtain's light: a green hem at the bottom, pink rising out of it, fading to nothing at the top, and
    combed into vertical rays (a wave texture across it), see-through everywhere it is faint"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Lk = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Generated"], sep.inputs[0])
    col = N.new("ShaderNodeValToRGB"); cr = col.color_ramp
    c0, c1, c2 = cols or (GREEN, PINK, "#B44AFF")
    cr.elements[0].position = 0.0; cr.elements[0].color = (*K.lin(c0), 1)
    cr.elements[1].position = 0.45; cr.elements[1].color = (*K.lin(c1), 1)
    e = cr.elements.new(1.0); e.color = (*K.lin(c2), 1)
    Lk.new(sep.outputs["Z"], col.inputs[0])
    fade = N.new("ShaderNodeValToRGB"); fr = fade.color_ramp
    fr.elements[0].position = 0.0; fr.elements[0].color = (0, 0, 0, 1)
    fr.elements[1].position = 0.06; fr.elements[1].color = (1, 1, 1, 1)
    e2 = fr.elements.new(0.3); e2.color = (0.6, 0.6, 0.6, 1)
    e3 = fr.elements.new(1.0); e3.color = (0, 0, 0, 1)
    Lk.new(sep.outputs["Z"], fade.inputs[0])
    wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
    wv.inputs["Scale"].default_value = 9.0; wv.inputs["Distortion"].default_value = 6.0; wv.inputs["Detail"].default_value = 3.0
    Lk.new(tc.outputs["Generated"], wv.inputs["Vector"])
    rays = N.new("ShaderNodeMapRange"); rays.inputs["To Min"].default_value = 0.1; rays.inputs["To Max"].default_value = 0.85
    Lk.new(wv.outputs["Fac"], rays.inputs["Value"])
    mul = N.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'
    Lk.new(fade.outputs["Color"], mul.inputs[0]); Lk.new(rays.outputs["Result"], mul.inputs[1])
    em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 8.0 * bright
    Lk.new(col.outputs["Color"], em.inputs["Color"])
    tr = N.new("ShaderNodeBsdfTransparent"); mix = N.new("ShaderNodeMixShader")
    Lk.new(mul.outputs[0], mix.inputs["Fac"]); Lk.new(tr.outputs[0], mix.inputs[1]); Lk.new(em.outputs[0], mix.inputs[2])
    Lk.new(mix.outputs[0], out.inputs["Surface"])
    m.blend_method = 'BLEND'
    return m


def curtains(s, name, W, y, x0, x1, n=3, z0=8.0, h=30.0, seed=0, t0=0.0, bright=1.0, cols=None):
    """the aurora: n folded ribbons of light hanging far off in the sky (x0..x1 across, y away), a green hem low and
    pink above, rays combed up them, each fold swaying slowly. t0 > 0: they fade up from nothing at that share"""
    import bmesh
    rnd = random.Random(seed); objs = []; m = curtain_mat(f"{name} light", bright, cols)
    rt, fh, yc = basis(s)
    for k in range(n):
        me = bpy.data.meshes.new(f"{name} {k}"); bm = bmesh.new(); NX = 80
        yy = y + 20.0 * k; ph = rnd.uniform(0, 6.3); hh = h * rnd.uniform(0.75, 1.1)
        rows = []
        for i in range(NX + 1):
            u = i / NX; x = x0 + (x1 - x0) * u
            dy = 6.0 * math.sin(u * 7.0 + ph) + 2.5 * math.sin(u * 19.0 + 2 * ph)
            zb = z0 + 3.0 * math.sin(u * 5.0 + ph)
            rows.append((bm.verts.new(W(x, yy + dy, zb)), bm.verts.new(W(x, yy + dy + 2.0, zb + hh))))
        for (a, b), (c, d) in zip(rows, rows[1:]): bm.faces.new((a, c, d, b))
        bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(f"{name} {k}", me); bpy.context.collection.objects.link(o); me.materials.append(m)
        base = Vector(o.location)
        _lin_keys(o, "location", lambda t, b=base, ph=ph: b + rt * 3.0 * math.sin(0.35 * t + ph), s, step=3)
        objs.append(o)
    em = [n_ for n_ in m.node_tree.nodes if n_.type == 'EMISSION'][0].inputs["Strength"]
    if t0 > 0:
        for t, v in ((0.0, 0.0), (t0, 0.0), (t0 + 0.15, 1.0)):
            em.default_value = 8.0 * bright * v; em.keyframe_insert("default_value", frame=D._F(s.T(t)))
    caused(s, *objs)
    return objs, m


def dark_sky(k=0.15):
    """turn the night sky's haze down so the only light is what glows in the scene"""
    w_ = bpy.context.scene.world
    for n_ in (w_.node_tree.nodes if w_ and w_.use_nodes else []):
        if n_.type == 'BACKGROUND': n_.inputs["Strength"].default_value *= k


def skyline(W, y=140.0, seed=0, col="#0E1014"):
    """a dark line of far hills and trees along the horizon, so the sky meets land, not a band of haze"""
    rnd = random.Random(seed); m = _mat("far hills", col, rough=0.95)
    for k in range(14):
        x = -130 + 20 * k + rnd.uniform(-6, 6); h = rnd.uniform(3.0, 9.0)
        K.sph(f"far hill {k}", tuple(W(x, y + rnd.uniform(-10, 10), 0.0)), 1.0, m, scale=(rnd.uniform(14, 24), 8.0, h), seg=24, ring=12)


def palm(name, p, h=3.2, lean=0.25, yaw=0.0, seed=0):
    """a Florida palm: a ringed trunk that leans and curves, a crown of long drooping fronds, a few coconuts"""
    rnd = random.Random(seed); tm = _mat("palm trunk", "#7A6650", rough=0.9); fm = _mat("palm frond", "#3E6A2E", rough=0.7)
    d = Vector((math.cos(yaw), math.sin(yaw), 0)); pts = []
    for i in range(7):
        u = i / 6; pts.append(p + d * (lean * h * u * u) + Vector((0, 0, h * u)))
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        K.capsule(f"{name} trunk {i}", tuple(a), tuple(b), 0.09 - 0.008 * i, tm, seg=10)
    top = pts[-1]
    for k in range(9):
        ang = 2 * math.pi * k / 9 + rnd.uniform(-0.2, 0.2); L = rnd.uniform(1.0, 1.4)
        dirv = Vector((math.cos(ang), math.sin(ang), 0))
        mid = top + dirv * L * 0.5 + Vector((0, 0, 0.15)); tip = top + dirv * L + Vector((0, 0, -0.45))
        K.capsule(f"{name} frond {k} a", tuple(top), tuple(mid), 0.05, fm, seg=8, ra=0.03, rb=0.07)
        K.capsule(f"{name} frond {k} b", tuple(mid), tuple(tip), 0.07, fm, seg=8, ra=0.07, rb=0.01)
    for k in range(3):
        K.sph(f"{name} coconut {k}", tuple(top + Vector((0.08 * math.cos(2.1 * k), 0.08 * math.sin(2.1 * k), -0.08))), 0.06, _mat("coconut", "#5A4228", rough=0.6), seg=10, ring=6)


def phone(name, screen=PINK):
    """a phone held up to film the sky: a dark slab, its screen glowing with what it sees"""
    r = _E(name)
    LK.box(name + " body", (0, 0, 0), (0.05, 0.012, 0.1), _mat("phone black", "#121316", rough=0.3, metal=0.4), bev=0.004, parent=r)
    LK.box(name + " screen", (0, -0.0065, 0.0), (0.044, 0.002, 0.09), emissive(f"phone screen {screen}", screen, 3.0), bev=0.0, parent=r)
    return r


def lamp_post(s, name, p, h=2.6, on=None, col=(1.0, 0.82, 0.55)):
    """a street lamp: a pole, an arm and a head whose light is keyed by on [(t, 0..1)]"""
    pm = _mat("lamp pole", "#3A3E42", rough=0.45, metal=0.7)
    K.cyl(name + " pole", (p.x, p.y, h / 2), 0.035, h, pm, v=12)
    hm = emissive(f"{name} head", "#FFE2B0", 6.0)
    K.box(name + " head", (p.x, p.y, h + 0.03), (0.22, 0.12, 0.06), hm, bev=0.01)
    s.glow((p.x, p.y, h - 0.15), power=90.0, col=col, keys=on, r=0.15, name=name + " light")
    if on: dim(s, hm, on, 6.0)
    return hm


def held(s, obj, side, pick, lift, t0, t1, under=0.0, carry=False):
    """he takes a small thing that waits at his hand and brings it up: keys in his own arm's shares. carry: it is in
    his hand from the first frame (keyed on every frame, so it rides his walk), and he raises it at t0"""
    p0 = s.hand_point(side, pick, t0) + Vector((0, 0, under)); obj.location = p0
    keys = [(i / s.NF, pick) for i in range(int(t0 * s.NF) + 1)] if carry else [(t0, pick), (t0 + 0.05, pick)]
    s.handle(obj, keys + [(t1, lift)], side=side, back=None, both=False, under=under, lead=0.5)
    return p0


# ======================================================================================================= shot 1
def shot1():
    """FEELING: wonder with a chill under it (score: wonder). TECHNIQUE: WIDE and low, held still: the street and its
    palms small under a sky that has gone pink, so the scale reads in a second. A Florida street of low houses and
    palms at night, neighbours out on the road with their phones up; the pink and green curtains swell over the
    rooftops; Data walks out into the road, lifts his phone to the sky, and his face turns from wonder to worry"""
    s = D.Shot(globals(), "florida_street_phones_pink_sky")
    s.sky("night", sun_az=-30)
    s.hero(u=0.6, height=0.3, face_v=0.4, cam_h=0.55, yaw=20)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("grass", area=(-120, 120, -6, 220), tint="#2E4A2A", step=0.5)
    rd = ob("florida road", 0.0, 20.0, 0.005, 3.4, 60.0, 0.01, FX.ph_mat("asphalt_02", scale=3.0, tint="#4A4A4E", name="road asphalt"), bev=0.0)
    for k in range(10):
        ob(f"road dash {k}", 0.0, 1.5 + 2.4 * k, 0.012, 0.08, 1.0, 0.004, _mat("road paint", "#D8D2B0", rough=0.6), bev=0.0)
    for i, (x, y, yaw, sd) in enumerate(((-4.2, 6.0, 90, 1), (-4.6, 11.5, 90, 2), (4.4, 7.5, -90, 3), (4.8, 13.5, -90, 4), (-4.4, 17.5, 90, 5))):
        FX.house(f"florida house {i}", loc=tuple(W(x, y)), yaw=yc + RAD(yaw), h=1.25, storeys=1, lit=(0, 1, 2), seed=40 + sd, wall=("#E8D8B8", "#C8DCE0", "#F0C8B0", "#E4E0D0", "#D0E4C8")[i], roof="#7A6A5A")
    for k, (x, y, hh, ln, yw) in enumerate(((-1.6, 2.6, 3.4, 0.3, 200), (2.6, 4.5, 3.8, 0.2, -20), (-2.8, 8.5, 3.6, 0.25, 160), (3.0, 10.5, 3.2, 0.3, 10), (-2.6, 14.0, 4.0, 0.2, 180), (2.8, 16.0, 3.6, 0.25, 0))):
        palm(f"street palm {k}", W(x, y), h=hh, lean=ln, yaw=yc + RAD(yw), seed=k)
    # the motel sign: FLORIDA in lit letters on a tall post at the roadside
    sp_ = W(-1.3, 4.2)
    K.cyl("motel sign post", (sp_.x, sp_.y, 0.7), 0.05, 1.4, _mat("sign post", "#3A3E42", rough=0.5, metal=0.6), v=12)
    K.board("motel sign", ["FLORIDA", "MOTEL"], tuple(sp_ + Vector((0, 0, 1.75))), yc + RAD(20), w=1.5, h=0.7, col="#14304A", ink="#FFE6F2")
    s.glow(tuple(sp_ + fh * -0.5 + Vector((0, 0, 1.75))), power=40.0, col=(1.0, 0.6, 0.85), r=0.3, name="motel sign light")
    for k, y in enumerate((3.0, 9.0, 15.0)):
        lamp_post(s, f"street lamp {k}", W(1.9 * (1 if k % 2 else -1), y))
    folk = []
    for k, (x, y, sh) in enumerate(((-1.1, 2.6, "#2F5E9E"), (1.2, 3.6, "#C8A232"), (-0.6, 5.2, "#A8332A"), (0.9, 6.8, "#3E7E5A"))):
        o = person(f"neighbour {k}", sh, h=1.25 + 0.06 * (k % 2)); o.location = W(x, y); o.rotation_euler = (0, 0, yc + RAD(180 + 15 * (k - 1.5)))
        folk.append(o)
    skyline(W, seed=16)
    cs, _m = curtains(s, "aurora florida", W, 55.0, -60.0, 60.0, n=3, z0=6.0, h=48.0, seed=1, bright=1.3)
    s.glow(tuple(W(0.4, -0.8, 1.4)), power=25.0, col=(1.0, 0.55, 0.8), r=0.4, name="pink sky fill on him")
    ph = phone("his phone")
    s.act([(0.0, "step", his_step(s, 0.0, 0.2), 1.0), (0.02, "look", W(0, 40, 25)), (0.05, "face", "surprised")])
    held(s, ph, "R", (0.55, 0.55, -0.3), (0.85, 0.5, 0.1), 0.26, 0.56, carry=True)
    s.act([(0.55, "look", W(3, 40, 30), 1.0), (0.7, "face", "worried"), (0.86, "look", "lens", 1.0)])
    s.touch = ("neighbour:grass ground", "street palm:grass ground", "street palm:street palm", "motel sign post:grass ground", "motel sign:motel sign post")
    s.happens("on a Florida street at night the sky over the palms and roofs fills with glowing pink and green curtains of the northern lights, the neighbours stand in the road filming it, and Data walks out and lifts his phone to it",
              cs + _meshes(ph), 0.08, 1.0, moves=cs)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """FEELING: awe turning to threat (score: danger). TECHNIQUE: a scale reveal held on one lens: Data stands at
    the rim of a black sunspot on the burning face of the sun, ten Earths laid side by side across it to measure it,
    and the loop of fire behind them snaps and a blast of light rolls straight out at the lens, knocking him a step.
    The face of the sun: a seething orange floor of cells, the dark spot beside him, a great arc of fire rising"""
    s = D.Shot(globals(), "sunspot_surface_eruption")
    s.sky("night", sun_az=-30)
    s.hero(u=0.25, height=0.16, face_v=0.3, cam_h=1.3, yaw=22)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    sun = FX.lava_mat("sun surface", heat=2.6, scale=2.2, glow="#FF9A1E", fresh=0.6)
    ob("sun face", 0.0, 20.0, -0.05, 80.0, 60.0, 0.1, sun, bev=0.0)
    spot = W(0.2, 3.8, 0.0)
    K.cyl("sunspot penumbra", (spot.x, spot.y, 0.0), 3.0, 0.02, _mat("penumbra", "#5A2408", rough=0.9, emit=0.3), v=64)
    K.cyl("sunspot umbra", (spot.x, spot.y, 0.012), 2.2, 0.02, _mat("umbra", "#0A0302", rough=0.95), v=64)
    earth = _mat("earth blue", "#1E6AD0", rough=0.35, emit=0.15); land = _mat("earth land", "#3E9A3A", rough=0.7)
    earths = []
    for k in range(10):                                       # ten Earths, side by side across the spot
        q = spot + rt * (-1.53 + 0.34 * k) + Vector((0, 0, 0.18))
        e = K.sph(f"measuring earth {k}", tuple(q), 0.16, earth, seg=24, ring=12)
        for j in range(3):                                    # continents on the side the lens sees
            ang = 2.2 * j + k
            K.sph(f"measuring earth {k} land {j}", tuple(q + (-fh * 0.06 + rt * 0.07 * math.cos(ang)) + Vector((0, 0, 0.1 + 0.03 * math.sin(ang)))), 0.07, land, scale=(1.0, 0.8, 0.5), seg=12, ring=6)
        K.sph(f"measuring earth {k} cloud", tuple(q + (-fh * 0.05) + Vector((0, 0, 0.14))), 0.05, _mat("earth cloud", "#F4F6F8", rough=0.6), scale=(1.6, 0.8, 0.4), seg=10, ring=6)
        earths.append(e)
    # the loop of fire: a half ring standing on the far side of the spot, rising, then torn loose
    bpy.ops.mesh.primitive_torus_add(major_radius=2.2, minor_radius=0.28, major_segments=48, minor_segments=12, location=tuple(spot + fh * 3.6), rotation=(RAD(90), 0, yc))
    arc = bpy.context.object; arc.name = "flare loop"; arc.data.materials.append(emissive("flare fire", "#FFD27A", 14.0))
    a0 = Vector(arc.location)
    _key(arc, "scale", [(0.0, Vector((0.6, 0.6, 0.6))), (0.3, Vector((1.0, 1.0, 1.0))), (0.5, Vector((1.1, 1.1, 1.1))), (0.62, Vector((1.6, 1.6, 1.6)))], s)
    _key(arc, "location", [(0.0, a0 - Vector((0, 0, 1.3))), (0.3, a0 - Vector((0, 0, 0.6))), (0.5, a0), (0.62, a0 + Vector((0, 0, 2.5))), (1.0, a0 + Vector((0, 0, 9.0)))], s)
    w_ = bpy.context.scene.world
    for n_ in (w_.node_tree.nodes if w_ and w_.use_nodes else []):
        if n_.type == 'BACKGROUND': n_.inputs["Strength"].default_value *= 0.05          # space is black; the sun is the light
    curtains(s, "corona", W, 95.0, -70.0, 70.0, n=3, z0=-2.0, h=40.0, seed=9, bright=0.6, cols=("#FFB040", "#FF7A20", "#7A1A08"))
    rnd = random.Random(2)
    for k in range(60):                                       # spicules: a grass of thin jets of fire along the far surface
        q = W(rnd.uniform(-40, 40), rnd.uniform(14, 40), 0.0); hh = rnd.uniform(0.6, 2.2)
        sp_ = K.cyl(f"spicule {k}", (q.x, q.y, hh / 2), 0.05, hh, emissive("spicule fire", "#FFC060", 7.0), v=6)
        sp_.rotation_euler = (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), 0)
    for k, (x, y, r_) in enumerate(((-9.0, 30.0, 4.0), (6.0, 38.0, 6.0), (16.0, 26.0, 3.0), (-20.0, 42.0, 7.0), (25.0, 50.0, 9.0), (-3.0, 60.0, 12.0))):   # other loops of fire along the far limb
        bpy.ops.mesh.primitive_torus_add(major_radius=r_, minor_radius=r_ * 0.1, major_segments=40, minor_segments=10, location=tuple(W(x, y, -r_ * 0.3)), rotation=(RAD(90), 0, yc + RAD(20 * k)))
        lp = bpy.context.object; lp.name = f"far flare loop {k}"; lp.data.materials.append(emissive("far flare fire", "#FFB44A", 9.0))
    # the blast: a wall of light that rolls out of the spot straight at the lens
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.08, major_segments=64, minor_segments=8, location=tuple(spot + Vector((0, 0, 0.2))))
    bl = bpy.context.object; bl.name = "storm blast ring"; bl.data.materials.append(emissive("blast light", "#FFE6B0", 10.0))
    _key(bl, "scale", [(0.0, Vector((0.01, 0.01, 0.01))), (0.57, Vector((0.01, 0.01, 0.01))), (0.6, Vector((1.0, 1.0, 1.0))), (0.75, Vector((3.2, 3.2, 1.0)))], s)
    s.appear(bl, 0.75, show=False)
    home = W(1.25, 0.8, 0.55)                                 # us: one lone Earth near the lens, in the storm's path
    he = K.sph("our earth", tuple(home), 0.22, earth, seg=28, ring=14)
    for j in range(3):
        K.sph(f"our earth land {j}", tuple(home + (-fh * 0.09 + rt * 0.09 * math.cos(2.2 * j)) + Vector((0, 0, 0.12 * math.sin(2.2 * j)))), 0.09, land, scale=(1.0, 0.8, 0.6), seg=12, ring=6)
    K.cyl("our earth stand", (home.x, home.y, 0.15), 0.03, 0.3, _mat("stand dark", "#2A2422", rough=0.5, metal=0.6), v=10)
    blob = K.sph("storm plasma", tuple(spot + Vector((0, 0, 0.4))), 0.3, emissive("plasma", "#FFB040", 14.0), seg=20, ring=10)
    _key(blob, "location", [(0.0, spot + Vector((0, 0, -0.5))), (0.56, spot + Vector((0, 0, -0.5))), (0.6, spot + Vector((0, 0, 0.8))), (0.78, home + Vector((0, 0, 0.05)))], s)
    _key(blob, "scale", [(0.0, Vector((0.2, 0.2, 0.2))), (0.56, Vector((0.2, 0.2, 0.2))), (0.6, Vector((1.4, 1.4, 1.4))), (0.76, Vector((0.8, 0.8, 0.8))), (0.8, Vector((0.01, 0.01, 0.01)))], s)
    s.flash(home, 0.78, power=900.0, col=(1.0, 0.7, 0.3), dur=0.3, r=0.3, name="earth hit")
    caused(s, blob)
    s.flash(spot + Vector((0, 0, 1.5)), 0.58, power=3000.0, col=(1.0, 0.85, 0.55), dur=0.4, r=0.6, name="flare flash")
    s.shake(0.6, amp=0.04, dur=0.5)
    s.glow(tuple(spot + Vector((0, 0, 1.2))), power=400.0, col=(1.0, 0.6, 0.25), r=0.8, name="flare light")
    caused(s, arc, bl)
    s.act([(0.02, "look", earths[3]), (0.05, "face", "surprised"), (0.1, "step", his_step(s, 0.1, 0.17), 1.0), (0.3, "look", earths[9], 1.0),
           (0.45, "look", arc, 1.0), (0.5, "face", "worried"), (0.6, "face", "alarmed"), (0.64, "look", home, 1.0), (0.84, "look", "lens", 1.0)])
    s.touch = ("measuring earth:sunspot umbra", "measuring earth:sunspot penumbra", "sunspot umbra:sunspot penumbra", "flare loop:sun face", "far flare loop:sun face", "flare loop:sunspot penumbra", "flare loop:sunspot umbra", "storm blast ring:sun face", "storm blast ring:sunspot umbra", "storm blast ring:sunspot penumbra", "storm blast ring:measuring earth", "storm blast ring:Data feet shadow", "spicule:sun face", "our earth:our earth stand", "our earth stand:sun face", "storm plasma:sun face", "storm plasma:sunspot umbra", "storm plasma:sunspot penumbra", "storm plasma:our earth")
    s.happens("on the burning orange face of the sun ten blue Earths sit side by side across a black sunspot, the arc of fire behind it swells and tears loose, and a blinding blast of light rolls out of the spot toward the camera",
              [arc, bl], 0.3, 0.85, moves=[arc, bl])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """FEELING: dread, the cause (score: danger). TECHNIQUE: WIDE and still: the whole substation in frame so the
    current can be seen running from the ground up into the lines. A power substation at night under the pink sky:
    glowing blue current creeps out of the ground along the cables into the big transformers, the lines start to hum
    and spark from tower to tower; Data steps in to look and a vein cracks a spark right at his feet"""
    s = D.Shot(globals(), "substation_control_room_lines_hum")
    s.sky("night", sun_az=-30)
    s.hero(u=0.3, height=0.3, face_v=0.36, cam_h=0.6, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("gravel", area=(-120, 120, -6, 220), tint="#5A5A58", step=0.5)
    skyline(W, seed=19)
    tm = _mat("transformer grey", "#6A7078", rough=0.5, metal=0.6); fin = _mat("transformer fins", "#545A62", rough=0.5, metal=0.6)
    porc = _mat("porcelain brown", "#7A4A32", rough=0.25)
    xf = []
    for k, x in enumerate((-1.6, 1.4, 4.2)):                  # three big transformers in a row
        c = W(x, 5.0, 0.0)
        b = K.box(f"transformer {k}", (c.x, c.y, 0.7), (1.6, 1.1, 1.4), tm, bev=0.03); b.rotation_euler = (0, 0, yc)
        for j in range(7): K.box(f"transformer {k} fin {j}", tuple(W(x - 0.6 + 0.2 * j, 4.4, 0.7)), (0.04, 0.12, 1.2), fin, bev=0.0)
        for j in (-0.45, 0.0, 0.45): K.cyl(f"transformer {k} bushing {j}", tuple(W(x + j, 5.0, 1.65)), 0.06, 0.5, porc, v=12)
        xf.append(b)
    # the towers and their lines, running away into the night
    stm = steel("tower steel", "#7A8088"); towers = []
    for k, y in enumerate((9.0, 18.0, 27.0)):
        for sx in (-1, 1):
            K.box(f"tower {k} leg {sx}", tuple(W(1.4 + 1.2 * sx, y, 3.0)), (0.12, 0.12, 6.0), stm, bev=0.0)
        K.box(f"tower {k} arm", tuple(W(1.4, y, 5.8)), (4.0, 0.12, 0.12), stm, bev=0.0)
        towers.append(W(1.4, y, 5.8))
    K.board("high voltage sign", ["DANGER", "HIGH VOLTAGE"], tuple(W(4.2, 4.43, 0.85)), yc, w=1.3, h=0.7, col="#F2C81E", ink="#111111")
    bm_ = emissive("arc bolt", "#CDEBFF", 25.0); bolts = []
    for k in range(6):                                        # the lines arc to the ground: jagged bolts that crack on and off
        q = towers[k % 3] + rt * (-1.6 + 1.6 * ((k + 1) % 3)); rnd_ = random.Random(30 + k); a_ = Vector(q); segs = []
        for j in range(6):
            b_ = a_ + Vector((rnd_.uniform(-0.4, 0.4), rnd_.uniform(-0.3, 0.3), -q.z / 6))
            segs.append(K.capsule(f"arc bolt {k} {j}", tuple(a_), tuple(b_), 0.025, bm_, seg=6)); a_ = b_
        t_on = (0.04 if k == 0 else 0.3 + 0.1 * k)
        for o in segs:
            s.appear(o, 0.0, show=False); s.appear(o, t_on, show=True); s.appear(o, t_on + 0.04, show=False)
        bolts += segs
    wires = []
    for j in (-1.6, 0.0, 1.6):
        pts = [W(1.4 + j, 5.0, 1.9)] + [t + rt * j for t in towers]
        for a, b in zip(pts, pts[1:]):
            wires.append(s.tether(f"line {j} {a.y:.0f}", tuple(a), tuple(b), r=0.015, m=_mat("line cable", "#2A2C30", rough=0.4, metal=0.6), sag=0.3))
    # the ground current: blue veins of light that creep out of the gravel toward the transformers
    vein = emissive("ground current", "#5AC8FF", 8.0)
    veins = []
    for k in range(6):
        a = W(-6.0 + 2.6 * k, 1.5 + (k % 3) * 0.8, 0.01); b = W(-1.6 + 2.9 * (k % 3), 4.4, 0.01)
        v = K.box(f"ground current vein {k}", tuple((a + b) / 2), ((b - a).length, 0.05, 0.01), vein, bev=0.0)
        v.rotation_euler = (0, 0, math.atan2((b - a).y, (b - a).x)); veins.append(v)
    dim(s, vein, [(0.0, 0.2), (0.08, 1.4)] + [(0.12 + 0.06 * i, (0.5 if i % 2 else 1.6)) for i in range(15)], 8.0)
    s.glow(tuple(W(0.5, -0.8, 1.3)), power=25.0, col=(0.6, 0.8, 1.0), r=0.4, name="current fill on him")
    # one vein runs right under his feet, and it sparks there
    fv = K.box("ground current vein at his feet", tuple(W(0.9, 1.0, 0.01)), (2.6, 0.05, 0.01), vein, bev=0.0); fv.rotation_euler = (0, 0, yc + RAD(-25)); veins.append(fv)
    for k, t in enumerate((0.38, 0.47, 0.56, 0.63, 0.72, 0.8, 0.88)):      # the lines buzz and arc, tower to tower
        q = towers[k % 3] + rt * (-1.6 + 1.6 * (k % 3))
        s.flash(q, t, power=900.0, col=(0.55, 0.8, 1.0), dur=0.12, r=0.2, name=f"line arc {k}")
    s.flash(W(0.15, 0.15, 0.05), 0.5, power=250.0, col=(0.55, 0.8, 1.0), dur=0.15, r=0.08, name="spark at his feet")
    for k, b in enumerate(xf):
        s.glow(tuple(W((-1.6, 1.4, 4.2)[k], 4.3, 1.0)), power=120.0, col=(0.4, 0.75, 1.0), keys=[(0.0, 0.0), (0.3, 0.0), (0.45, 1.0), (1.0, 1.0)], r=0.3, name=f"transformer glow {k}")
    s.act([(0.0, "step", his_step(s, 0.0, 0.17), 0.9), (0.02, "look", veins[2]), (0.05, "face", "worried"), (0.3, "look", fv), (0.5, "face", "alarmed"), (0.56, "look", towers[1], 1.0), (0.88, "look", "lens"), (0.9, "face", "worried")])
    s.touch = ("transformer:gravel ground", "transformer:transformer", "tower:gravel ground", "tower:tower", "line:tower", "line:transformer", "ground current vein:gravel ground", "arc bolt:arc bolt", "arc bolt:gravel ground", "arc bolt:tower", "arc bolt:line", "high voltage sign:transformer", "transformer:high voltage sign")
    s.happens("at a power substation at night under a pink sky, glowing blue current creeps out of the ground into the transformers, a spark cracks at Data's feet as it runs under him, and the power lines arc and spark from tower to tower",
              veins, 0.12, 0.95)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """FEELING: shock (score: dread). TECHNIQUE: WIDE and high on a whole province laid at his feet, so "all of
    Quebec" is one picture: a great relief map of Quebec on the floor of a dark hall, its towns glowing gold, a
    QUEBEC 1989 board standing at its edge; the lights go out in a wave from the south shore to the far north until
    the whole province is black, and Data, standing on the Saint Lawrence, clicks on his flashlight"""
    s = D.Shot(globals(), "quebec_winter_street_1989_blackout")
    s.sky("night", sun_az=-30)
    s.hero(u=0.68, height=0.42, face_v=0.45, cam_h=1.4, yaw=-10)
    dark_sky(0.6)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("snow", area=(-120, 120, -6, 220), tint="#1A2230", step=0.5)
    to_w, slab = land_map(s, "quebec map", W, QUEBEC, (-72.0, 45.6), 0.75, top="#22322A", off=(0.0, 0.9))
    T0, T1 = 0.3, 0.72
    mats, dots = city_lights(s, "quebec", to_w, QUEBEC, 160, 11, lambda lo, la: (la - 45.0) / 17.5, bands=6, r=0.03,
                             cities=[(-73.6, 45.5), (-71.2, 46.8), (-72.5, 46.35), (-71.9, 45.4), (-71.1, 48.4)])
    for bnd, m in enumerate(mats):
        t = T0 + (T1 - T0) * bnd / len(mats)
        dim(s, m, [(0.0, 1.0), (t, 1.0), (t + 0.015, 0.25), (t + 0.03, 1.0), (t + 0.045, 0.0), (1.0, 0.0)], 9.0)
        s.glow(tuple(to_w(-73.0, 45.0 + 17.5 * (bnd + 0.5) / len(mats), 1.2)), power=60.0, col=(1.0, 0.78, 0.45), keys=[(0.0, 1.0), (t, 1.0), (t + 0.045, 0.0), (1.0, 0.0)], r=0.8, name=f"quebec glow {bnd}")
    K.board("quebec 1989 sign", ["QUEBEC", "MARCH 1989"], tuple(W(-0.75, 3.2, 1.1)), yc + RAD(15), w=1.3, h=0.6, col="#1E3A7A", ink="#F4F4F4")
    for sx in (-0.5, 0.5): K.cyl(f"quebec sign leg {sx}", tuple(W(-0.75 + sx * math.cos(RAD(15)), 3.2 + sx * math.sin(RAD(15)), 0.4)), 0.03, 0.8, _mat("sign leg", "#2A2C30", rough=0.5, metal=0.6), v=10)
    curtains(s, "aurora quebec", W, 70.0, -60.0, 60.0, n=1, z0=14.0, h=22.0, seed=4, bright=0.35, cols=("#3AD89A", "#2A8A9A", "#1A2A5A"))
    fl = _E("his flashlight")
    LK.cyl("his flashlight body", (0, -0.03, 0), 0.026, 0.14, _mat("flashlight yellow", "#E2B42A", rough=0.4), rot=(RAD(90), 0, 0), v=16, parent=fl)
    lens = LK.cyl("his flashlight lens", (0, -0.101, 0), 0.03, 0.006, emissive("flashlight lens", "#FFF4D8", 6.0), rot=(RAD(90), 0, 0), v=16, parent=fl)
    fl.rotation_euler = (0, 0, yc)
    dim(s, bpy.data.materials["flashlight lens"], [(0.0, 0.0), (0.78, 0.0), (0.79, 1.0), (1.0, 1.0)], 6.0)
    s.act([(0.0, "step", his_step(s, 0.0, 0.16), 0.9)])
    held(s, fl, "R", (0.55, 0.55, -0.3), (0.9, 0.3, -0.1), 0.72, 0.8, carry=True)
    bpy.ops.object.light_add(type='SPOT', location=(0, 0, 0)); sp = bpy.context.object; sp.name = "flashlight beam"
    sp.data.spot_size = RAD(28); sp.data.color = (1.0, 0.95, 0.82); sp.parent = fl; sp.location = (0, -0.11, 0); sp.rotation_euler = (RAD(90), 0, 0)
    for t, e in ((0.0, 0.0), (0.78, 0.0), (0.79, 80.0), (1.0, 80.0)):
        sp.data.energy = e; sp.data.keyframe_insert("energy", frame=D._F(s.T(t)))
    s.glow(tuple(W(0.3, -0.9, 1.3)), power=10.0, col=(0.9, 0.8, 0.6), r=0.4, name="map glow on him")
    s.act([(0.02, "look", to_w(-71.2, 46.8, 0.1)), (0.04, "face", "worried"), (0.34, "look", to_w(-72.0, 52.0, 0.1), 1.0), (0.55, "look", to_w(-73.0, 58.0, 0.1), 1.0),
           (0.6, "face", "alarmed"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.touch = ("quebec town:quebec map", "quebec map coast:quebec map", "quebec map:snow ground", "quebec sign leg:snow ground", "quebec sign leg:quebec 1989 sign", "quebec 1989 sign:snow ground")
    s.happens("on a great glowing map of Quebec laid on the ground, under a QUEBEC MARCH 1989 sign, the gold lights of its towns go out in a wave from the south shore to the far north until the whole province is black, and Data clicks on his flashlight",
              dots + [lens], T0, 0.85)
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """FEELING: the question turned on the viewer (score: unease). TECHNIQUE: CLOSE and still on Data holding a candle,
    the whole night-time United States glowing gold on the ground behind him, the pink aurora a thin crown on the
    sky; the states go dark in a wave from the east coast to the west until only his candle is lit; he looks at the
    lens"""
    s = D.Shot(globals(), "home_town_night_grid_dark")
    s.sky("night", sun_az=-30)
    s.hero(u=0.28, height=0.18, face_v=0.33, cam_h=1.7, yaw=10)
    dark_sky(0.5)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("grass", area=(-120, 120, -6, 220), tint="#141A22", step=0.5)
    to_w, slab = land_map(s, "usa map", W, USA, (-97.0, 37.0), 0.13, top="#1E2A24", off=(0.7, 2.6))
    sl = slab.data.materials[0].node_tree.nodes["Principled BSDF"]; sl.inputs["Emission Color"].default_value = (*K.lin("#22385A"), 1); sl.inputs["Emission Strength"].default_value = 0.5
    qw, qs = land_map(s, "small quebec map", W, QUEBEC, (-72.0, 52.0), 0.09, top="#14181C", off=(2.6, 5.2))
    ink = _mat("map label ink", "#F4F4F4", rough=0.5, emit=0.8)
    for nm, lo, la in (("TEXAS", -99.5, 31.0), ("NEW YORK", -75.5, 42.8), ("CALIFORNIA", -119.5, 37.0), ("FLORIDA", -81.7, 28.3), ("QUEBEC 1989", -72.0, 52.5)):
        q = (qw if nm.startswith("QUEBEC") else to_w)(lo, la, 0.1)
        K.text(f"map label {nm}", nm, tuple(q), 0.28 if nm.startswith("QUEBEC") else 0.22, (0, 0, yc), ink, extrude=0.003)
    T0, T1 = 0.28, 0.7
    mats, dots = city_lights(s, "usa", to_w, USA, 260, 21, lambda lo, la: (-67.0 - lo) / 58.0, bands=8, r=0.03,
                             cities=[(-74.0, 40.7), (-87.6, 41.9), (-118.2, 34.0), (-95.4, 29.8), (-80.2, 25.8), (-84.4, 33.7), (-122.4, 37.8), (-77.0, 38.9)])
    for bnd, m in enumerate(mats):
        t = T0 + (T1 - T0) * bnd / len(mats)
        dim(s, m, [(0.0, 1.0), (t, 1.0), (t + 0.02, 0.0), (1.0, 0.0)], 9.0)
    _cs, cm = curtains(s, "aurora home", W, 45.0, -80.0, 80.0, n=2, z0=4.5, h=30.0, seed=5, cols=("#FF6FB8", PINK, "#B44AFF"))
    em_ = [n_ for n_ in cm.node_tree.nodes if n_.type == "EMISSION"][0].inputs["Strength"]
    for t, v in ((0.0, 8.0), (0.6, 8.0), (0.75, 16.0), (1.0, 16.0)): em_.default_value = v; em_.keyframe_insert("default_value", frame=D._F(s.T(t)))
    cd = _E("his candle")
    LK.cyl("his candle stick", (0, 0, 0.0), 0.02, 0.12, _mat("candle wax", "#F2EAD8", rough=0.6), v=14, parent=cd)
    fm = LK.sph("his candle flame", (0, 0, 0.08), 0.014, emissive("candle flame", "#FFC060", 12.0), scale=(1, 1, 1.8), seg=10, ring=6, parent=cd)
    s.act([(0.0, "step", his_step(s, 0.0, 0.16), 0.9)])
    held(s, cd, "R", (0.55, 0.55, -0.3), (0.85, 0.4, -0.05), 0.3, 0.55, under=0.0, carry=True)
    bpy.ops.object.light_add(type='POINT', location=(0, 0, 0)); cl = bpy.context.object; cl.name = "candle light"
    cl.data.color = (1.0, 0.7, 0.4); cl.data.energy = 6.0; cl.data.shadow_soft_size = 0.02; cl.parent = cd; cl.location = (0, 0, 0.1)
    s.glow(tuple(W(0.6, -0.7, 1.2)), power=18.0, col=(1.0, 0.6, 0.85), r=0.4, name="pink sky key on him")
    s.act([(0.02, "look", to_w(-75.0, 40.0, 0.1)), (0.04, "face", "worried"), (0.35, "look", to_w(-90.0, 38.0, 0.1), 1.0), (0.55, "look", to_w(-110.0, 40.0, 0.1), 1.0),
           (0.6, "face", "alarmed"), (0.78, "look", "lens", 1.0), (0.8, "face", "sad")])
    s.touch = ("usa town:usa map", "usa map coast:usa map", "usa map:grass ground", "small quebec map:grass ground", "small quebec map coast:small quebec map", "map label:usa map", "map label:small quebec map", "map label:usa town", "map label:usa map coast")
    s.happens("on a great glowing night map of the United States laid on the ground behind Data, under a thin pink aurora, the gold city lights go dark state by state in a wave from the east coast to the west until only the candle in Data's hand is lit",
              dots, T0, 0.75)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
