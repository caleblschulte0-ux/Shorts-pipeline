"""why Alaska's rivers are turning orange (National Park Service on O'Donnell et al., Communications Earth & Environment
2024: more than 75 Brooks Range streams turned orange in the last decade as permafrost thawed and exposed sulfide
minerals; the iron rusts, the water turns acidic and the fish left; nearby villages drink from these rivers).
Five built places, one locked lens each, five different events: in a clear mountain stream an orange tide rolls down
past him and he jumps back; on a creek dock he winches up his fish trap and it comes up orange and empty; a tall
thawing riverbank slumps into the river beside him; he lifts a slab of peat off grey rock and the rock rusts orange
like the big nail beside it; at a village on the river he works the hand pump and orange water gushes into the
bucket."""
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
def ice_mat():
    """glacier ice: blue-white, its surface streaked with grey rock dirt and veined with deeper blue, bumped (a smooth
    single-colour ice read as foam blocks to the stranger, 2026-12-08)"""
    m = bpy.data.materials.get("glacier ice")
    if m: return m
    m = K.mat("glacier ice", "#C9E0EC", rough=0.22)
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = N.get("Principled BSDF")
    if b and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = 0.25
        if "Subsurface Radius" in b.inputs: b.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 1.0)
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.6; nz.inputs["Detail"].default_value = 8.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    wv = N.new("ShaderNodeTexNoise"); wv.inputs["Scale"].default_value = 0.35; wv.inputs["Detail"].default_value = 6.0
    L.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    E[0].position = 0.0; E[0].color = (*K.lin("#7FA7BF"), 1)
    E[1].position = 0.55; E[1].color = (*K.lin("#D6E8F1"), 1)
    e2 = E.new(0.85); e2.color = (*K.lin("#EEF5F8"), 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    dr = N.new("ShaderNodeValToRGB"); D2 = dr.color_ramp.elements
    D2[0].position = 0.6; D2[0].color = (0, 0, 0, 1); D2[1].position = 0.7; D2[1].color = (0.8, 0.8, 0.8, 1)
    L.new(wv.outputs["Fac"], dr.inputs["Fac"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    L.new(dr.outputs["Color"], mix.inputs[0]); L.new(ramp.outputs["Color"], mix.inputs[6]); mix.inputs[7].default_value = (*K.lin("#7C7670"), 1)
    L.new(mix.outputs[2], b.inputs["Base Color"])
    bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.6; bm.inputs["Distance"].default_value = 0.08
    L.new(nz.outputs["Fac"], bm.inputs["Height"]); L.new(bm.outputs["Normal"], b.inputs["Normal"])
    return m


def ice_chunk(name, loc, r, rnd, squash=0.75):
    """one broken chunk of glacier ice: angular, flat-faced, dirt-streaked"""
    return FX.block(name, loc, r, ice_mat(), rnd, squash=squash)



def foam_mat():
    return _mat("white foam spray", "#EEF3F4", rough=0.6)


def soil_mat(tint="#5A4A3C"):
    """frozen tundra soil: peaty brown, stony, bumped"""
    return FX.ph_mat("brown_mud", scale=1.4, tint=tint, name=f"frozen soil {tint}", bump=1.6)


def moss_mat():
    return FX.ph_mat("rocky_terrain_02", scale=2.5, tint="#8C8E6A", name="tundra moss", bump=1.2)


def tundra_ground(s, zfn, area=(-30, 30, -6, 50), tint="#9C9A78", step=0.25, kind="meadow"):
    return s.ground(kind, area=area, zfn=zfn, step=step, tint=tint)


def snow_mat():
    return FX.ph_mat("snow_02", scale=1.5, tint="#EEF2F5", name="crusted snow", bump=0.8)


def tussocks(n, area, zfn, avoid=lambda x, y: False, seed=0, tint="#8C8052", size=(0.07, 0.2), name="sedge tussocks"):
    """the tundra's own cover: clumps of dry sedge, each a fan of thin blades bent outward from a mossy hump, all built
    into ONE mesh so a field of hundreds costs one object"""
    import bmesh
    rnd = random.Random(seed); bm = bmesh.new()
    x0, x1, y0, y1 = area; made = 0; tries = 0
    while made < n and tries < n * 6:
        tries += 1
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        if avoid(x, y): continue
        made += 1; z0 = zfn(x, y) - 0.01; h = rnd.uniform(*size)
        for b in range(9):
            a = rnd.uniform(0, 2 * math.pi); lean = rnd.uniform(0.25, 0.9); w = h * 0.07
            bx, by = x + math.cos(a) * h * 0.08, y + math.sin(a) * h * 0.08
            px, py = -math.sin(a) * w, math.cos(a) * w
            mid = (bx + math.cos(a) * h * lean * 0.4, by + math.sin(a) * h * lean * 0.4, z0 + h * 0.6)
            tip = (bx + math.cos(a) * h * lean, by + math.sin(a) * h * lean, z0 + h * (1.0 - 0.3 * lean))
            v = [bm.verts.new((bx - px, by - py, z0)), bm.verts.new((bx + px, by + py, z0)),
                 bm.verts.new((mid[0] + px * 0.6, mid[1] + py * 0.6, mid[2])), bm.verts.new((mid[0] - px * 0.6, mid[1] - py * 0.6, mid[2])),
                 bm.verts.new(tip)]
            bm.faces.new((v[0], v[1], v[2], v[3])); bm.faces.new((v[3], v[2], v[4]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    m = bpy.data.materials.get(name) or K.mat(name, tint, rough=0.8)
    m.use_backface_culling = False; me.materials.append(m)
    for f in me.polygons: f.use_smooth = True
    return o


def crater_z(c, R, depth, lip=0.35, base=None, sheer=4):
    """a fresh blast crater at c: a lip of thrown soil, walls that drop almost sheer, a flat floor"""
    base = base or (lambda x, y: 0.05 * FX.fbm(x * 0.4, y * 0.4, 3))
    def z(x, y):
        r = math.hypot(x - c.x, y - c.y)
        g = base(x, y)
        if r > R * 1.6: return g
        if r > R: return g + lip * (1.0 - (r - R) / (0.6 * R))
        k = (r / R) ** sheer
        return g - depth * (1.0 - k) + lip * k + 0.25 * FX.fbm(x * 0.7, y * 0.7, 9) * (1 - k)
    return z


def ice_band(name, a, b, z, th, m, parent=None):
    """a band of clear ground ice showing in a cut face, from a to b at height z"""
    c = (a + b) / 2; L = (b - a).length
    o = K.box(name, (c.x, c.y, z), (L, 0.04, th), m, bev=0.01)
    o.rotation_euler = (0, 0, math.atan2((b - a).y, (b - a).x))
    return o


# ======================================================================================================= shot 1

ORANGE = "#8E4A22"          # iron-stained stream: the rust the story is about


def _val(nt, s, keys, name):
    """a Value node keyed over the shot: keys [(t share, value)]"""
    v = nt.nodes.new("ShaderNodeValue"); v.name = name
    for t, x in keys:
        v.outputs[0].default_value = x; v.outputs[0].keyframe_insert("default_value", frame=D._F(s.T(t)))
    return v


def _math(nt, op, a, b, clamp=False):
    m = nt.nodes.new("ShaderNodeMath"); m.operation = op; m.use_clamp = clamp
    for i, x in enumerate((a, b)):
        if isinstance(x, (int, float)): m.inputs[i].default_value = x
        else: nt.links.new(x, m.inputs[i])
    return m.outputs[0]


def stream_mat(w, s, keys, axis=None, point=None, soft=1.2, clear="#3E5A4E", tone=("#5E3016", "#9A5A2E"), clear_tr=0.75):
    """the stream's own colour: clear (you see the gravel bed through it) where the rust has not reached, opaque rust
    orange where it has. axis: the front runs along this direction (orange where pos.axis > F); point: it spreads out
    from here (orange within R). keys: [(t, F or R)]"""
    m = w["mat"]; nt = m.node_tree; N = nt.nodes; L = nt.links; bs = N["Principled BSDF"]
    geo = N.new("ShaderNodeNewGeometry")
    vm = N.new("ShaderNodeVectorMath")
    F = _val(nt, s, keys, "rust front")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6; nz.inputs["Detail"].default_value = 4.0
    L.new(geo.outputs["Position"], nz.inputs["Vector"])
    if axis is not None:
        vm.operation = 'DOT_PRODUCT'; vm.inputs[1].default_value = tuple(axis)
        L.new(geo.outputs["Position"], vm.inputs[0])
        d = _math(nt, 'SUBTRACT', vm.outputs["Value"], F.outputs[0])
    else:
        vm.operation = 'DISTANCE'; vm.inputs[1].default_value = tuple(point)
        L.new(geo.outputs["Position"], vm.inputs[0])
        d = _math(nt, 'SUBTRACT', F.outputs[0], vm.outputs["Value"])
    jit = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', nz.outputs["Fac"], 0.5), soft * 1.6)
    fac = _math(nt, 'ADD', _math(nt, 'DIVIDE', _math(nt, 'ADD', d, jit), soft), 0.5, clamp=True)
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    L.new(fac, mix.inputs[0]); mix.inputs[6].default_value = (*K.lin(clear), 1); mix.inputs[7].default_value = (*K.lin(ORANGE), 1)
    rip = N.new("ShaderNodeTexNoise"); rip.inputs["Scale"].default_value = 7.0; rip.inputs["Detail"].default_value = 8.0   # riffles: clear water is never one flat tint
    L.new(geo.outputs["Position"], rip.inputs["Vector"])
    rr = N.new("ShaderNodeValToRGB"); RE = rr.color_ramp.elements
    c0 = K.lin(clear); RE[0].position = 0.38; RE[0].color = (*[x * 0.55 for x in c0], 1); RE[1].position = 0.62; RE[1].color = (*[min(1.0, x * 1.6 + 0.03) for x in c0], 1)
    L.new(rip.outputs["Fac"], rr.inputs["Fac"]); L.new(rr.outputs["Color"], mix.inputs[6])
    cv = N.new("ShaderNodeTexNoise"); cv.inputs["Scale"].default_value = 4.0; cv.inputs["Detail"].default_value = 10.0
    L.new(geo.outputs["Position"], cv.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); CE = cr.color_ramp.elements
    CE[0].position = 0.35; CE[0].color = (*K.lin(tone[0]), 1); CE[1].position = 0.7; CE[1].color = (*K.lin(tone[1]), 1)
    L.new(cv.outputs["Fac"], cr.inputs["Fac"]); L.new(cr.outputs["Color"], mix.inputs[7])
    L.new(mix.outputs[2], bs.inputs["Base Color"])
    if "Transmission Weight" in bs.inputs:
        L.new(_math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', 1.0, fac), clear_tr), bs.inputs["Transmission Weight"])
    L.new(_math(nt, 'ADD', _math(nt, 'MULTIPLY', fac, 0.5), 0.04), bs.inputs["Roughness"])
    return m


def rust_mat(name, base_hex, s, keys, scale=3.0, tex=None, metal=0.0):
    """a surface that RUSTS during the shot: grey (or tex) until the keyed threshold falls, then patches of bright
    orange rust creep over it. keys: [(t, 0 none .. 1 all)]"""
    m = (FX.ph_mat(tex, scale=1.2, tint=base_hex, name=name, bump=1.4) if tex else K.mat(name, base_hex, rough=0.55))
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = [n for n in N if n.type == 'BSDF_PRINCIPLED'][0]
    base = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].links else None
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 8.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    thr = _val(nt, s, [(t, 1.15 - 1.3 * x) for t, x in keys], "rust threshold")
    fac = _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', nz.outputs["Fac"], thr.outputs[0]), 7.0), 0.5, clamp=True)
    rr = N.new("ShaderNodeValToRGB"); E = rr.color_ramp.elements
    E[0].position = 0.3; E[0].color = (*K.lin("#8A3A12"), 1); E[1].position = 0.7; E[1].color = (*K.lin("#D9772A"), 1)
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = scale * 4; L.new(tc.outputs["Object"], n2.inputs["Vector"]); L.new(n2.outputs["Fac"], rr.inputs["Fac"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'; L.new(fac, mix.inputs[0])
    if base: L.new(base, mix.inputs[6])
    else: mix.inputs[6].default_value = tuple(b.inputs["Base Color"].default_value)
    L.new(rr.outputs["Color"], mix.inputs[7]); L.new(mix.outputs[2], b.inputs["Base Color"])
    L.new(_math(nt, 'ADD', _math(nt, 'MULTIPLY', fac, 0.35), 0.55), b.inputs["Roughness"])
    if "Metallic" in b.inputs: L.new(_math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', 1.0, fac), metal), b.inputs["Metallic"])
    return m


def orange_mat():
    return _mat("rust stained run", ORANGE, rough=0.45)


def channel(O, u, W, wiggle=0.25, depth=0.34, relief=0.05, seed=1):
    """a stream bed: O a point on its centre line, u its direction. Returns (bank zfn, bed zfn, inside(x, y))"""
    u = Vector((u.x, u.y, 0)).normalized(); v = Vector((-u.y, u.x, 0))
    def ab(x, y):
        p = Vector((x - O.x, y - O.y, 0)); a = p.dot(u)
        return a, p.dot(v) - wiggle * math.sin(a * 0.35 + seed)
    def bank(x, y):
        a, b = ab(x, y); e = abs(b) - W / 2
        z = relief * FX.fbm(x * 0.5, y * 0.5, seed + 3)
        if e < 0.45: z -= depth * min(1.0, (0.45 - e) / 0.45) ** 1.4
        return z
    def bed(x, y):
        a, b = ab(x, y)
        return (-depth + 0.06 + 0.03 * FX.fbm(x * 2, y * 2, seed)) if abs(b) < W / 2 + 0.3 else -1.5
    return bank, bed, (lambda x, y: abs(ab(x, y)[1]) < W / 2 + 0.5)


def build_stream(s, O, u, W, area, tint="#9A9A5A", kind="meadow", bed_kind="gravel", wz=-0.12, seed=1, wave=0.3, wiggle=0.25, bed_tint="#8A8070", col="#33503F", drift=(0.0, 0.0)):
    bank, bed, inside = channel(O, u, W, wiggle=wiggle, seed=seed)
    tundra_ground(s, bank, area=area, step=0.12, tint=tint, kind=kind)
    FX.ground(bed_kind, area=area, zfn=bed, step=0.12, tint=bed_tint, name="stream gravel bed")
    w = FX.water(area=area, z=wz, col="#33503F", wave=wave, rough=0.04, drift=drift, name="stream water")
    FX.ground(kind, area=(-220, 220, -8, 220), zfn=lambda x, y: (-3.0 if (area[0] + 1 < x < area[1] - 1 and area[2] + 1 < y < area[3] - 1) else -0.08 + 0.25 * FX.fbm(x * 0.05, y * 0.05, seed)), step=2.0, tint=tint, name="far valley ground")
    return w, bank, inside


def willows(s, n, area, zfn, avoid, seed=0, size=(0.22, 0.42)):
    """willow and alder scrub along the banks (scanned shrubs)"""
    rnd = random.Random(seed); out = []
    for k in range(n * 6):
        if len(out) >= n: break
        x, y = rnd.uniform(area[0], area[1]), rnd.uniform(area[2], area[3])
        if avoid(x, y): continue
        out.append(FX.ph_model("shrub_02", loc=(x, y, zfn(x, y) - 0.03), rot=(0, 0, rnd.uniform(0, 6.3)),
                               scale=rnd.uniform(*size), name=f"bank willow {len(out)}"))
    print(f"WILLOWS {len(out)}", flush=True)
    return out


def mountains(area=(-120, 120, 40, 160), tint="#7C7A6A", seed=2, h=22.0, gullies=0.0):
    """the Brooks Range behind: bare grey-green ridges. gullies: metres of fine ravine relief, so a near ridge reads
    as rock and scree, not as one smooth brown blanket"""
    z = lambda x, y: (h * max(0.0, min(1.0, (y - area[2]) / 25.0)) * (0.55 + 0.45 * FX.fbm(x * 0.03, y * 0.03, seed)) + 3.0 * FX.fbm(x * 0.15, y * 0.15, seed + 1)
                      + gullies * max(0.0, min(1.0, (y - area[2]) / 8.0)) * abs(FX.fbm(x * 0.7, y * 0.35, seed + 2)))
    return FX.ground("mountain", area=area, zfn=z, step=(0.6 if gullies else 1.5), tint=tint, name="range ground")


# ======================================================================================================= shot 1
def boulders_in(s, O, u, W, n, wz, seed, size=(0.14, 0.38)):
    """boulders standing in the stream, each with a collar of white water round its foot"""
    u = Vector((u.x, u.y, 0)).normalized(); v = Vector((-u.y, u.x, 0)); rnd = random.Random(seed); out = []
    rk = FX.ph_mat("gray_rocks", scale=0.8, tint="#8A8680", name="stream boulder rock", bump=1.6)
    foam = _mat("white water collar", "#EEF2F2", rough=0.5)
    for k in range(n):
        a = rnd.uniform(-2.0, 30.0); b = rnd.uniform(-W / 2 + 0.2, W / 2 - 0.2)
        q = O + u * a + v * (b + 0.25 * math.sin(a * 0.35 + 3)); r = rnd.uniform(*size)
        o = FX.block(f"stream boulder {k}", (q.x, q.y, wz - r * 0.25), r, rk, rnd, squash=0.75); out.append(o)
    return out


def shot1():
    """low and close on a rocky Brooks Range mountain stream: clear water over pale pebbles, boulders with white water
    round them, Data on the right bank. A front of rust-orange water rolls down the stream at the lens, swallowing the
    clear water round the boulders; it surges up at his feet and he jumps back"""
    s = D.Shot(globals(), "brooks_range_stream_orange_front")
    s.sky("day", sun_az=-40)
    s.hero(u=0.74, height=0.3, face_v=0.74, cam_h=0.6, yaw=-26)
    rt, fh, yc = basis(s)
    O = -rt * 1.55; O.z = 0
    w, bank, inside = build_stream(s, O, fh, 2.8, (-26, 22, -5, 60), seed=3, bed_tint="#B8B09C", col="#6E8C80", wave=1.1, drift=(0.0, 0.6))
    mountains(area=(-80, 80, 16, 110), h=30.0, gullies=4.0)
    boulders_in(s, O, fh, 2.8, 60, -0.12, 5, size=(0.1, 0.32))
    boulders_in(s, O - fh * 3.0, fh, 2.8, 40, -0.12, 6, size=(0.05, 0.14))
    boulders_in(s, O - fh * 6.0, fh, 2.8, 90, -0.12, 7, size=(0.06, 0.16))
    FX.rocks(n=150, area=(-14, 12, -2, 30), zfn=bank, size=(0.12, 0.6), seed=5, avoid=lambda x, y: math.hypot(x, y) < 0.8 or inside(x, y), tint="#77736A")
    tussocks(5000, (-20, 16, -5, 40), bank, avoid=lambda x, y: math.hypot(x, y) < 0.6 or inside(x, y), seed=7, tint="#A39A55", size=(0.1, 0.32))
    willows(s, 30, (-14, 12, 2.5, 16), bank, lambda x, y: math.hypot(x, y) < 1.6 or inside(x, y), seed=3)
    fk = [(0.0, 13.0), (0.12, 11.0), (0.4, 6.0), (0.7, 1.0), (1.0, -6.0)]
    stream_mat(w, s, fk, axis=fh, soft=0.7, clear="#8FB2A6", clear_tr=0.85)
    ridge = _E("rust front ridge", loc=tuple(O + fh * fk[0][1]))
    ridge.rotation_euler = (0, 0, yc)
    rf = random.Random(17); froth = _mat("rust froth", "#C98A55", rough=0.8)
    for k in range(18):
        b = FX.block(f"rust front froth {k}", (0, 0, 0), rf.uniform(0.04, 0.09), froth, rf, squash=0.35); _P(b, ridge)
        b.location = (rf.uniform(-1.1, 1.1), rf.uniform(-0.4, 0.4), -0.11)
    for t, a in fk:
        q = O + fh * a; q.z = 0.0
        ridge.location = q; ridge.keyframe_insert("location", frame=D._F(s.T(t)))
    caused(s, ridge)
    sp = s.debris(Vector((O.x, O.y, -0.08)) + rt * 1.0, 34, 0.7, orange_mat(), speed=2.0, size=(0.015, 0.04), seed=9, up=1.6, spread=0.6, ground_z=-0.1)
    hop(s, [(0.0, 0.0), (0.7, 0.0), (0.74, 0.1), (0.78, 0.11), (0.84, 0.0)])
    nm = ["stream", "meadow ground", "ground", "rock", "sedge", "range ground", "rust front", "debris", "bank willow", "far valley"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", O + fh * 8), (0.04, "face", "surprised"), (0.3, "look", O + fh * 3.0, 1.0), (0.55, "look", O + fh * 0.8, 1.0), (0.66, "face", "alarmed"), (0.71, "whoa"),
           (0.86, "step", (-0.1, -0.22), 1.0), (0.92, "face", "worried")])
    s.happens("low and close on a rocky mountain stream in Alaska, clear water over pale pebbles; a front of rust-orange water rolls down at the lens, swallowing the clear water round the boulders, and surges at Data's feet; he jumps back",
              [ridge] + sp, 0.05, 0.9, moves=[ridge] + sp)
    return s.done()


# ======================================================================================================= shot 2
def wire_trap(name, r=0.13, L_=0.46):
    """a minnow trap: a wire-mesh cylinder lying on its side, cone mouths at both ends, stained rust orange"""
    import bmesh
    root = _E(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=18, radius1=r, radius2=r, depth=L_)
    vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 1e-4]
    bmesh.ops.subdivide_edges(bm, edges=vert_edges, cuts=9, use_grid_fill=False)
    me = bpy.data.meshes.new(name + " mesh"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name + " wire mesh", me); bpy.context.collection.objects.link(o); _P(o, root)
    o.rotation_euler = (math.radians(90), 0, 0)
    wf = o.modifiers.new("wire", 'WIREFRAME'); wf.thickness = 0.005; wf.use_replace = True
    m = _mat("trap wire rusty", "#8E5A34", rough=0.55, metal=0.6); me.materials.append(m)
    for sgn in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_segments=32, minor_segments=8, major_radius=r, minor_radius=0.008, location=(0, 0, 0))
        c = bpy.context.active_object; c.name = f"{name} end ring {sgn}"; c.data.materials.append(m); _P(c, root)
        c.location = (0, sgn * L_ / 2, 0); c.rotation_euler = (math.radians(90), 0, 0)
    LK.box(f"{name} clip", (0, 0, r + 0.01), (0.03, 0.06, 0.02), m, bev=0.004, parent=root)
    return root


def _span(o, a, b):
    """key a unit-length cylinder (built along Z, height 1) to run from a to b on the current frame"""
    d = b - a; ln = max(0.005, d.length)
    o.location = (a + b) / 2; o.rotation_euler = d.normalized().to_track_quat('Z', 'Y').to_euler(); o.scale = (1, 1, ln)


def shot2():
    """grey morning on a creek gone orange: Data at the end of a plank dock. A rope runs from his hand up over a
    pulley on a wooden A-frame leaning out over the water and down into it; he hauls on the rope, stroke after stroke,
    and his wire fish trap rises out of the orange water, dripping rust, and swings up beside him: empty"""
    s = D.Shot(globals(), "orange_creek_fish_trap")
    s.sky("overcast", sun_az=-60)
    s.hero(u=0.26, height=0.36, face_v=0.55, cam_h=1.3, yaw=32)
    rt, fh, yc = basis(s)
    O = rt * 1.7; O.z = 0
    w, bank, inside = build_stream(s, O, fh, 2.4, (-20, 24, -6, 50), tint="#6E7052", kind="meadow", bed_kind="mud", wz=-0.17, seed=5, wave=0.55, wiggle=0.15)
    willows(s, 30, (-12, 18, 2.0, 30), bank, lambda x, y: math.hypot(x, y) < 2.0 or inside(x, y), seed=8)
    stream_mat(w, s, [(0.0, -40.0), (1.0, -40.0)], axis=fh, soft=0.5)
    FX.rocks(n=140, area=(-12, 14, -4, 22), zfn=bank, size=(0.08, 0.3), seed=11, avoid=lambda x, y: math.hypot(x, y) < 1.5 or inside(x, y), tint="#5E5A52")
    tussocks(6000, (-14, 16, -6, 24), bank, avoid=lambda x, y: inside(x, y) or math.hypot(x, y) < 1.4, seed=12, tint="#8A8A4E", size=(0.1, 0.28))
    mountains(area=(-160, 160, 48, 190), tint="#6B6C60", seed=4, h=30.0)
    wood = FX.ph_mat("weathered_planks", scale=1.6, tint="#B8946A", name="dock planks", bump=2.0)
    dock = _E("plank dock", loc=(0, 0, 0)); dock.rotation_euler = (0, 0, yc)
    for k in range(9):
        LK.box(f"plank dock board {k}", (-0.6 + 0.22 * k, 0.1, -0.025), (0.18, 1.6, 0.05), wood, bev=0.01, parent=dock)
    for y in (-0.55, 0.75):
        LK.box(f"plank dock stringer {y}", (0.3, y, -0.08), (2.0, 0.08, 0.08), _mat("dock stringer", "#4F3A26", rough=0.85), bev=0.01, parent=dock)
        for x in (-0.6, 1.2):
            LK.cyl(f"plank dock pile {x} {y}", (x, y, -0.45), 0.05, 0.8, _mat("dock pile", "#3F2E20", rough=0.9), v=10, parent=dock)
    # the A-frame hoist at the dock's end, leaning out over the water, its pulley above the trap
    hang = rt * 0.62 + fh * 1.0; apex = Vector((hang.x, hang.y, 1.45))
    pw = _mat("hoist pole wood", "#6A4E34", rough=0.8)
    for k, foot in enumerate((rt * 0.4 + fh * 0.55, rt * 0.4 + fh * 1.5)):
        pl = K.cyl(f"hoist pole {k}", (0, 0, 0), 0.03, 1.0, pw, v=10); _span(pl, Vector((foot.x, foot.y, 0.0)), apex + Vector((0, 0, 0.05)))
    pul = K.cyl("hoist pulley", tuple(apex), 0.06, 0.03, _mat("hoist pulley steel", "#5E666C", rough=0.35, metal=0.8), v=18); pul.rotation_euler = (math.radians(90), 0, yc)
    trap = wire_trap("fish trap", r=0.22, L_=0.7); trap.rotation_euler = (0, 0, yc + math.radians(15))
    rope_m = _mat("rope tan", "#B89C6A", rough=0.9)
    rope_t = K.cyl("trap rope down", (0, 0, 0), 0.009, 1.0, rope_m, v=8)
    rope_h = K.cyl("trap rope to hand", (0, 0, 0), 0.009, 1.0, rope_m, v=8)
    grip = K.cyl("rope toggle", (0, 0, 0), 0.016, 0.09, _mat("toggle wood", "#7A5A3C", rough=0.7), v=10)
    grip.rotation_euler = (0, math.radians(90), yc)
    A = (0.6, 0.55, 0.02); B = (0.45, 0.5, -0.45)
    s.handle(grip, [(0.0, A), (0.12, A), (0.27, B), (0.34, A), (0.48, B), (0.56, B)], side="R", both=False, back=1.0)
    z0, z1 = -0.75, 0.42
    prev = None; pulled = 0.0; zs = []
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); gz = grip.matrix_world.translation.z
        if prev is not None and gz < prev: pulled += prev - gz
        prev = gz; zs.append(pulled)
    tot = max(zs) or 1.0
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); g = grip.matrix_world.translation.copy()
        zz = z0 + (z1 - z0) * zs[f - 1] / tot
        trap.location = (hang.x, hang.y, zz); trap.keyframe_insert("location", frame=f)
        _span(rope_t, Vector((hang.x, hang.y, zz + 0.22)), apex - Vector((0, 0, 0.05)))
        _span(rope_h, apex - Vector((0, 0, 0.05)), g)
        for o in (rope_t, rope_h):
            for pth in ("location", "rotation_euler", "scale"): o.keyframe_insert(pth, frame=f)
    for f in range(1, s.NF + 1):
        t = (f - 1) / D.FPS / s.DUR; k = max(0.0, min(1.0, (t - 0.6) / 0.25)); k = k * k * (3 - 2 * k)
        trap.rotation_euler = (0, 0, yc + math.radians(15 + 75 * k)); trap.keyframe_insert("rotation_euler", frame=f)
    caused(s, trap, rope_t, rope_h)
    fb = next((f for f in range(1, s.NF + 1) if z0 + (z1 - z0) * zs[f - 1] / tot + 0.22 > -0.17), s.NF)
    tb = min(0.9, (fb - 1) / D.FPS / s.DUR)
    sp = s.debris(Vector((hang.x, hang.y, -0.15)), 30, tb, orange_mat(), speed=1.4, size=(0.015, 0.04), seed=3, up=1.4, spread=0.5, ground_z=-0.17)
    for j, td in enumerate((tb + 0.08, tb + 0.18, 0.6)):
        sp += s.debris(Vector((hang.x, hang.y, -0.17 + 0.05 + 0.35 * j)), 14, min(0.95, td), orange_mat(), speed=0.15, size=(0.01, 0.025), seed=5 + j, up=0.05, spread=0.15, ground_z=-0.17)
    sp += s.debris(Vector((hang.x, hang.y, z1 - 0.2)), 22, 0.66, _mat("rust sludge", "#7A3A14", rough=0.35), speed=0.2, size=(0.02, 0.05), seed=9, up=0.0, spread=0.18, ground_z=-0.17)
    nm = ["stream", "meadow ground", "mud ground", "ground", "rock", "sedge", "range ground", "plank dock", "hoist", "fish trap", "trap rope", "debris", "bank willow", "far valley", "rope toggle"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", Vector((hang.x, hang.y, -0.1))), (0.04, "face", "determined"), (0.4, "look", Vector((hang.x, hang.y, 0.1)), 1.0),
           (0.6, "face", "sad"), (0.78, "turn", 62, 1.0), (0.84, "face", "worried")])
    s.happens("on a plank dock over a creek gone orange, Data hauls on a rope that runs up over a pulley and down into the water; stroke after stroke his wire fish trap rises out of the orange water, dripping rust, and comes up empty, not one fish, only orange sludge draining out of it",
              [trap, rope_t, rope_h] + sp, 0.1, 0.9, moves=[trap, rope_t, rope_h] + sp)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """hot low sun on a gravel bar: across a narrow river from Data a steep bank of frozen ground, brown mud split by
    pale wedges of ice, tundra on its top. In the sun the ice weeps: meltwater runs down the face; then a whole slab of
    the bank leans out and slides down into the river, and the water at its foot goes muddy; he jumps back"""
    s = D.Shot(globals(), "thawing_riverbank_slump")
    s.sky("afternoon", sun_az=155)
    s.hero(u=0.2, height=0.28, face_v=0.66, cam_h=1.15, yaw=24)
    rt, fh, yc = basis(s)
    O = fh * 1.3; O.z = 0
    w, bank, inside = build_stream(s, O, rt, 1.2, (-16, 20, -5, 30), tint="#8E8A78", kind="gravel", bed_kind="gravel", seed=9, wave=0.35, wiggle=0.1, col="#3E5446")
    mountains(area=(-160, 160, 45, 190), tint="#857F70", seed=6, h=26.0)
    FX.rocks(n=160, area=(-8, 12, -3, 3), zfn=bank, size=(0.08, 0.4), seed=13, avoid=lambda x, y: math.hypot(x, y) < 0.7 or inside(x, y) or Vector((x, y, 0)).dot(fh) > 1.2, tint="#8A847A")
    H = 1.9; Y0 = 2.5
    ice = ice_mat()
    def cliff(x, y):
        p = Vector((x, y, 0)); al = p.dot(rt); d = p.dot(fh) - (Y0 + 0.7 * FX.fbm(al * 0.45, 0.0, 5) - (0.3 if 0.3 < al < 3.0 else 0.0))
        k = min(1.0, max(0.0, (d + 0.25) / 0.6)); k = k * k * (3 - 2 * k)
        return -0.5 + (H + 0.5) * k + 0.3 * FX.fbm(x * 1.2, y * 1.2, 6) * (1 - abs(2 * k - 1)) + 0.05 * k * FX.fbm(x * 0.8, y * 0.8, 7)
    FX.ground("mud", area=(-16, 20, Y0 - 1.6, Y0 + 1.6), zfn=cliff, step=0.07, tint="#9A7A58", name="frozen bank cliff face ground")
    FX.ground("meadow", area=(-60, 60, Y0 + 1.4, Y0 + 45), zfn=lambda x, y: H + 0.08 * FX.fbm(x * 0.4, y * 0.4, 8), step=0.6, tint="#8E8A50", name="frozen bank cliff top ground")
    def face_at(al, z):
        q = rt * al + fh * (Y0 - 0.6)
        for _ in range(40):
            if cliff(q.x, q.y) >= z: break
            q = q + fh * 0.03
        return Vector((q.x, q.y, z))
    rw = random.Random(4); runs = []
    melt = _mat("meltwater sheen", "#9FCBE0", rough=0.03, emit=0.3)
    for k in range(20):                                          # wedges of ground ice in the face, wide at the top
        al = -5.0 + 0.75 * k + rw.uniform(-0.2, 0.2)
        if -1.8 < al < 3.2 and not al > 2.9: continue
        hh = H * rw.uniform(0.45, 0.65); ww = rw.uniform(0.4, 0.7)
        for j in range(7):                                       # a vein of ice lumps in the mud, wide at the top
            fz = H - 0.25 - hh * j / 7; rr = (ww / 2) * (1 - j / 8) * 0.55
            q = face_at(al + rw.uniform(-0.04, 0.04), fz) - fh * 0.02
            ice_chunk(f"frozen bank cliff ice vein {k} {j}", (q.x, q.y, q.z), rr, rw, squash=0.8)
        r = _E(f"ice melt run {k}", loc=tuple(face_at(al, H - 0.35 - hh) - fh * 0.03)); r.rotation_euler = (math.radians(-16), 0, yc)
        LK.box(f"ice melt run strip {k}", (0, 0, -0.5), (0.05, 0.01, 1.0), melt, bev=0.003, parent=r)
        t0 = 0.04 + 0.03 * (k % 4)
        _key(r, "scale", [(0.0, Vector((1, 1, 0.001))), (t0, Vector((1, 1, 0.001))), (t0 + 0.3, Vector((1, 1, max(0.05, H - 0.35 - hh)))), (1.0, Vector((1, 1, max(0.05, H - 0.35 - hh))))], s)
        caused(s, r); runs.append(r)
    tussocks(3000, (-20, 30, -5, 40), lambda x, y: H + 0.02, avoid=lambda x, y: not (Y0 + 0.5 < Vector((x, y, 0)).dot(fh) < Y0 + 6.0), seed=14, tint="#9A9552", size=(0.1, 0.3), name="bank top sedge")
    willows(s, 16, (-20, 30, -2, 20), lambda x, y: H + 0.02, lambda x, y: not (Y0 + 0.8 < Vector((x, y, 0)).dot(fh) < Y0 + 3.6), seed=15)
    # the slab: one great block of the face, mud with an ice wedge in it and tundra on its top, that leans out and slides down
    sm = soil_mat("#A88560"); peat = soil_mat("#3A3026")
    slab = _E("slump slab", loc=tuple(face_at(1.65, 0.0) - fh * 0.05)); slab.rotation_euler = (0, 0, yc)
    LK.box("slump slab mud", (0, 0.35, H / 2 + 0.05), (2.6, 0.7, H - 0.1), sm, bev=0.06, parent=slab)
    LK.box("slump slab turf", (0, 0.4, H + 0.02), (2.66, 0.78, 0.16), peat, bev=0.04, parent=slab)
    rv = random.Random(19)
    for v_ in (-0.9, -0.15, 0.7):                                # the frozen ground in it: ice lenses set into its face
        for j in range(9):
            ch = ice_chunk(f"slump slab ice lens {v_} {j}", (0, 0, 0), rv.uniform(0.07, 0.11) * (1 - j / 14), rv, squash=0.5); _P(ch, slab)
            ch.location = (v_ + 0.05 * math.sin(j * 1.7) + (0.3 - j * 0.03) * rv.uniform(-0.5, 0.5), 0.04, H - 0.18 - j * (H - 0.4) / 9)
    tussocks(300, (-30, 30, -30, 30), lambda x, y: 0.0, avoid=lambda x, y: not (abs(x) < 1.25 and 0.1 < y < 0.75), seed=16, tint="#9A9552", size=(0.1, 0.26), name="slump slab sedge")
    sg = bpy.data.objects.get("slump slab sedge")
    if sg: _P(sg, slab); sg.location = (0, 0, H + 0.1)
    crack = _E("slump crack", loc=tuple(face_at(1.65, H - 0.02) + fh * 0.75)); crack.rotation_euler = (0, 0, yc)
    LK.box("slump crack gap", (0, 0, 0), (2.7, 0.05, 0.05), _mat("crack shadow", "#120E0A", rough=0.9), bev=0.01, parent=crack)
    _key(crack, "scale", [(0.0, Vector((0.05, 1, 1))), (0.12, Vector((0.05, 1, 1))), (0.36, Vector((1, 2.2, 1))), (1.0, Vector((1, 2.2, 1)))], s)
    caused(s, crack)
    base = slab.location.copy()
    keys = [(0.0, 0.0), (0.36, 0.0), (0.46, 0.25), (0.56, 0.7), (0.64, 1.0), (1.0, 1.0)]
    for f in range(1, s.NF + 1):
        t = (f - 1) / D.FPS / s.DUR; x = 0.0
        for (ta, xa), (tb, xb) in zip(keys, keys[1:]):
            if ta <= t <= tb: x = xa + (xb - xa) * ((t - ta) / max(1e-6, tb - ta)); break
        else: x = 1.0
        slab.location = base - fh * (1.0 * x) + Vector((0, 0, -(H * 0.75) * x * x))
        slab.rotation_euler = (math.radians(-72 * x), 0, yc)
        slab.keyframe_insert("location", frame=f); slab.keyframe_insert("rotation_euler", frame=f)
    caused(s, slab)
    hit = face_at(1.65, 0.0) - fh * 0.9; hit.z = -0.12
    sp = s.debris(hit + Vector((0, 0, 0.05)), 90, 0.62, _mat("muddy splash", "#6E5034", rough=0.15), speed=2.8, size=(0.025, 0.07), seed=31, up=2.0, spread=1.3, ground_z=-0.12)
    stream_mat(w, s, [(0.0, 0.0), (0.55, 0.0), (0.7, 1.6), (1.0, 4.0)], point=hit, soft=1.0, clear="#3E5446", tone=("#4A3A2A", "#6E5640"), clear_tr=0.4)
    s.shake(0.62, amp=0.035, dur=0.6)
    hop(s, [(0.0, 0.0), (0.56, 0.0), (0.6, 0.11), (0.64, 0.12), (0.7, 0.0)])
    nm = ["stream", "gravel ground", "ground", "rock", "sedge", "range ground", "frozen bank", "slump", "ice vein", "debris", "bank willow", "crack", "far valley", "ice melt"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", face_at(1.65, H * 0.6)), (0.04, "face", "worried"), (0.42, "face", "surprised"), (0.55, "face", "alarmed"), (0.57, "whoa"),
           (0.7, "look", hit, 1.0), (0.78, "step", (0.06, -0.14), 1.0)])
    s.happens("across a narrow river from Data a steep bank of frozen ground weeps meltwater down its ice wedges in the sun, then a whole slab of it leans out and slides down into the river, the water at its foot turning muddy; he jumps back",
              [slab] + runs + sp, 0.05, 0.9, moves=[slab] + runs + sp)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """bright noon on a grey riverside rock shelf: beside Data a shelf of grey bedrock, a frozen clod of mud and moss
    lying on it. He lifts the clod off and tosses it aside, and the dark rock under it, glittering with metal specks,
    rusts orange in front of him, the rust creeping across it as it creeps over a steel nail lying beside it in a
    puddle; orange seeps down the rock's face"""
    s = D.Shot(globals(), "rusting_iron_rock_shelf")
    s.sky("noon", sun_az=-30)
    s.hero(u=0.24, height=0.36, face_v=0.5, cam_h=0.95, yaw=30)
    rt, fh, yc = basis(s)
    Os = fh * 2.6; Os.z = 0
    w, zt, inside = build_stream(s, Os, rt, 2.2, (-16, 18, -5, 30), tint="#7E7A66", kind="gravel", bed_kind="mud", seed=21, wave=0.5, wiggle=0.3, drift=(0.3, 0.0))
    stream_mat(w, s, [(0.0, -40.0), (1.0, -40.0)], axis=fh, soft=0.5)
    mountains(area=(-160, 160, 40, 190), tint="#7E7C74", seed=8, h=42.0)
    job = s.hand_point("R", (0.5, 0.95, -0.4), 0.0)
    top = job.z - 0.12
    jr = Vector((job.x, job.y, 0)).dot(rt); jf = Vector((job.x, job.y, 0)).dot(fh)
    inner = max(0.24, jr - 0.08)
    rc = rt * (inner + 0.27) + fh * (jf + 0.12)
    shelf = lambda x, y: (inner - 0.3 < Vector((x, y, 0)).dot(rt) < inner + 0.9 and jf - 0.6 < Vector((x, y, 0)).dot(fh) < jf + 0.8)
    FX.rocks(n=400, area=(-9, 12, -3, 22), zfn=zt, size=(0.1, 0.5), seed=41, avoid=lambda x, y: math.hypot(x, y) < 0.7 or shelf(x, y) or inside(x, y), tint="#8C8A84")
    tussocks(5000, (-12, 14, -5, 26), zt, avoid=lambda x, y: math.hypot(x, y) < 0.6 or shelf(x, y) or inside(x, y), seed=42, tint="#8E8A50")
    keys = [(0.0, 0.0), (0.38, 0.0), (0.5, 0.2), (0.68, 0.55), (0.85, 0.85), (0.97, 1.0)]
    rk = _E("bedrock shelf", loc=(rc.x, rc.y, 0)); rk.rotation_euler = (0, 0, yc)
    LK.box("bedrock shelf body", (0, 0, top / 2), (0.54, 0.6, top), rust_mat("grey bedrock", "#B4B2AC", s, [(0.0, 0.0), (0.55, 0.0), (0.8, 0.12), (1.0, 0.25)], scale=2.0, tex="gray_rocks"), bev=0.04, parent=rk)
    sc = Vector((job.x, job.y, top)) + rt * 0.07
    seam = rust_mat("iron ore rock", "#4A4C50", s, keys, scale=7.0, tex="gray_rocks")
    seam_o = K.box("iron ore seam", (sc.x, sc.y, top + 0.006), (0.3, 0.26, 0.014), seam, bev=0.004); seam_o.rotation_euler = (0, 0, yc)
    spk = rust_mat("ore specks", "#A9B0B8", s, keys, scale=9.0, metal=0.95)
    rp = random.Random(43)
    for k in range(40):
        q = sc + rt * rp.uniform(-0.13, 0.13) + fh * rp.uniform(-0.11, 0.11)
        c = K.box(f"ore speck {k}", (q.x, q.y, top + 0.0135), (0.012, 0.012, 0.006), spk, bev=0.001); c.rotation_euler = (0, 0, rp.uniform(0, 6.3))
    # the nail: a big steel nail lying in a puddle on the shelf behind the seam, rusting the same way
    nl = sc + rt * 0.27 + fh * 0.02
    K.sph("nail puddle", (nl.x, nl.y, top + 0.004), 0.17, _mat("rain puddle", "#5C6E78", rough=0.02), scale=(0.55, 1.0, 0.02), seg=24, ring=8)
    steel = rust_mat("steel nail", "#B9BFC5", s, keys, scale=6.0, metal=0.9)
    nail = _E("steel nail", loc=(nl.x, nl.y, top + 0.03)); nail.rotation_euler = (0, 0, yc + math.radians(90))
    LK.cyl("steel nail shaft", (0, 0, 0), 0.03, 0.3, steel, v=12, parent=nail).rotation_euler = (0, math.radians(90), 0)
    LK.cyl("steel nail head", (-0.155, 0, 0), 0.06, 0.016, steel, v=20, parent=nail).rotation_euler = (0, math.radians(90), 0)
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=0.022, radius2=0.0, depth=0.07, location=(0, 0, 0))
    tip = bpy.context.active_object; tip.name = "steel nail tip"; tip.data.materials.append(steel); _P(tip, nail); tip.location = (0.185, 0, 0); tip.rotation_euler = (0, math.radians(90), 0)
    # rain on the nail: drops falling onto it all shot long
    drop_m = _mat("rain drop", "#DCE8EE", rough=0.05)
    rr = random.Random(45); drops = []
    for k in range(16):
        dq = nl + rt * rr.uniform(-0.05, 0.05) + fh * rr.uniform(-0.15, 0.15)
        dr = K.cyl(f"rain drop {k}", (dq.x, dq.y, top + 0.9), 0.006, 0.09, drop_m, v=6); ph = rr.uniform(0.0, 0.2)
        ks = []
        for c in range(5):
            a = ph + 0.2 * c
            if a + 0.06 > 1.0: break
            ks += [(a, Vector((dq.x, dq.y, top + 0.9))), (a + 0.06, Vector((dq.x, dq.y, top + 0.03)))]
        _key(dr, "location", ks, s); drops.append(dr)
    caused(s, *drops)
    # the clod: frozen mud with moss, lifted off the seam and tossed off the far side of the shelf
    slab = _E("mud clod", loc=(0, 0, 0))
    LK.box("mud clod body", (0, 0, 0), (0.17, 0.2, 0.05), soil_mat("#6A5440"), bev=0.014, parent=slab)
    LK.box("mud clod moss", (0, 0, 0.03), (0.18, 0.21, 0.014), FX.ph_mat("rocky_terrain_02", scale=2.5, tint="#9C9A62", name="clod moss", bump=1.2), bev=0.005, parent=slab)
    slab.rotation_euler = (0, 0, yc)
    rest = Vector((job.x, job.y, top + 0.055))
    s.handle(slab, [(0.0, rest), (0.12, rest), (0.32, (0.75, 0.6, -0.12))], side="R", both=False, back=1.4)
    s.sc.frame_set(D._F(s.T(0.32))); bpy.context.view_layer.update()
    p0 = slab.matrix_world.translation.copy()
    over = rc + rt * 0.42 + fh * 0.1; over.z = top + 0.16
    land = rc + rt * 0.62 + fh * 0.15; land.z = zt(land.x, land.y) + 0.03
    s.fall(slab, p0, over, 0.34, 0.39, spin=(0, 0, 20))
    s.fall(slab, over, land, 0.39, 0.44, spin=(40, 0, 20))
    caused(s, slab)
    nm = ["scree ground", "ground", "rock", "sedge", "range ground", "bedrock", "iron ore", "ore speck", "steel nail", "nail puddle", "mud clod", "rain drop", "stream", "gravel ground", "mud ground", "bank willow", "far valley"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", slab), (0.04, "face", "determined"), (0.42, "look", sc, 1.0), (0.5, "face", "surprised"),
           (0.66, "look", nl, 1.0), (0.8, "turn", 55, 1.0), (0.86, "face", "worried")])
    s.happens("on a grey rock shelf Data lifts a frozen clod of mud off the dark rock and tosses it aside; the rock under it, glittering with metal specks, rusts orange in front of him as a steel nail beside it rusts the same way, and the orange creeps on down the rock's face",
              [slab, seam_o, rk, nail] + drops, 0.1, 0.97, moves=[slab] + drops)
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """dusk at a village on a wide river: small wooden houses with lit windows along the far bank. Big silver fish leap
    out of the orange river and away downstream toward the village; at Data's side a cast-iron
    hand pump; he works the handle and cloudy orange water, flecked with rust, gushes into a big clear glass jar"""
    s = D.Shot(globals(), "village_river_hand_pump")
    s.sky("dusk", sun_az=-110)
    s.hero(u=0.24, height=0.34, face_v=0.5, cam_h=1.05, yaw=30)
    rt, fh, yc = basis(s)
    O = fh * 5.0; O.z = 0
    w, bank, inside = build_stream(s, O, rt, 5.0, (-24, 26, -5, 40), tint="#8E8A70", kind="shore", bed_kind="mud", wz=-0.15, seed=12, wave=0.5, wiggle=0.4, col="#3E5446", drift=(0.4, 0.0))
    stream_mat(w, s, [(0.0, -40.0), (1.0, -40.0)], axis=-rt, soft=1.5)
    mountains(area=(-160, 160, 50, 190), tint="#6A6660", seed=9, h=48.0)
    FX.rocks(n=200, area=(-10, 12, -3, 20), zfn=bank, size=(0.06, 0.3), seed=51, avoid=lambda x, y: math.hypot(x, y) < 0.9 or inside(x, y), tint="#6E6A62")
    tussocks(6000, (-14, 16, -5, 30), bank, avoid=lambda x, y: math.hypot(x, y) < 0.9 or inside(x, y), seed=52, tint="#8E8A50")
    for k, (u, dpt) in enumerate(((0.36, 14.0), (0.5, 12.5), (0.64, 14.5), (0.8, 13.0), (0.95, 15.0), (0.18, 15.5))):
        q = s.at(u, dpt); q.z = bank(q.x, q.y)
        FX.house(f"village house {k}", loc=(q.x, q.y, q.z), yaw=yc + math.radians(180 + 8 * (k - 2)), lit=(0, 1), seed=60 + k, h=1.2)
    willows(s, 14, (-14, 18, 10.0, 20), bank, lambda x, y: inside(x, y), seed=53)
    # fish fleeing downstream ahead of the orange: silver backs leaping out and back in
    fm = _mat("fish silver", "#C9D2D6", rough=0.25, metal=0.6); fd = _mat("fish back dark", "#4E5A5E", rough=0.4)
    fr = random.Random(57); fish = []
    for k in range(4):
        fo = _E(f"fleeing fish {k}")
        LK.sph(f"fleeing fish body {k}", (0, 0, 0), 0.26, fm, scale=(1.0, 0.32, 0.4), parent=fo, seg=16, ring=10)
        LK.sph(f"fleeing fish back {k}", (0, 0, 0.04), 0.23, fd, scale=(0.9, 0.2, 0.25), parent=fo, seg=12, ring=8)
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.13, radius2=0.0, depth=0.15, location=(0, 0, 0))
        tl = bpy.context.active_object; tl.name = f"fleeing fish tail {k}"; tl.data.materials.append(fm); _P(tl, fo); tl.location = (-0.3, 0, 0); tl.rotation_euler = (0, math.radians(-90), 0); tl.scale = (0.3, 1, 1)
        d0 = fr.uniform(2.8, 3.3); a0 = fr.uniform(-0.9, 0.2); t0 = 0.02 + 0.08 * k
        p0 = rt * a0 + fh * d0 + Vector((0, 0, -0.15)); p1 = p0 + rt * fr.uniform(1.0, 1.6)
        fo.rotation_euler = (0, 0, yc)
        s.appear(fo, 0.0, show=False); s.appear(fo, t0)
        for j in range(9):
            x = j / 8; t = t0 + 0.26 * x
            q = p0.lerp(p1, x) + Vector((0, 0, 0.85 * math.sin(math.pi * x)))
            fo.location = q; fo.keyframe_insert("location", frame=D._F(s.T(t)))
            fo.rotation_euler = (0, math.radians(-50 * math.cos(math.pi * x)), yc); fo.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
        s.appear(fo, t0 + 0.265, show=False); fish.append(fo)
    caused(s, *fish)
    iron = _mat("pump cast iron", "#2C3A34", rough=0.45, metal=0.7)
    tp = s.hand_point("R", (0.75, 0.45, -0.35), 0.0)
    body = Vector((tp.x, tp.y, 0)) + fh * 0.16 + rt * 0.02
    bh = tp.z - 0.02
    K.cyl("pump stand post", (body.x, body.y, bh / 2), 0.06, bh, iron, v=20)
    K.cyl("pump stand foot", (body.x, body.y, 0.03), 0.1, 0.06, iron, v=20)
    K.cyl("pump cap", (body.x, body.y, bh + 0.02), 0.065, 0.04, iron, v=20)
    knob = K.cyl("pump handle knob", (tp.x, tp.y, tp.z - 0.005), 0.03, 0.03, _mat("pump knob brass", "#B08A3A", rough=0.35, metal=0.8), v=16)
    lv = Vector((body.x, body.y, bh + 0.03)); kv = Vector((tp.x, tp.y, tp.z - 0.005)); ln = (kv - lv).length
    lever = K.box("pump handle lever", tuple((lv + kv) / 2), (0.022, 0.022, ln * 0.85), iron, bev=0.004)
    lever.rotation_euler = (kv - lv).normalized().to_track_quat('Z', 'Y').to_euler()
    sp_a = Vector((body.x, body.y, bh - 0.05)); sp_b = sp_a + rt * 0.2 - fh * 0.08
    spo = K.cyl("pump spout", tuple((sp_a + sp_b) / 2), 0.022, (sp_b - sp_a).length, iron, v=12)
    spo.rotation_euler = (sp_b - sp_a).normalized().to_track_quat('Z', 'Y').to_euler()
    bk = Vector((sp_b.x, sp_b.y, 0)) + rt * 0.03
    crt = 0.1
    K.box("jar crate", (bk.x, bk.y, crt / 2), (0.3, 0.3, crt), FX.ph_mat("weathered_planks", scale=0.6, tint="#8A6A4A", name="crate planks", bump=1.0), bev=0.01)
    import bmesh
    JR, JH = 0.1, 0.26
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=JR, depth=JH, end_fill_type='NGON', location=(bk.x, bk.y, crt + JH / 2))
    jar = bpy.context.active_object; jar.name = "clear glass jar"
    bm = bmesh.new(); bm.from_mesh(jar.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.9], context='FACES'); bm.to_mesh(jar.data); bm.free()
    jar.modifiers.new("wall", 'SOLIDIFY').thickness = 0.006
    gm = K.mat("jar glass", "#F2F6F8", rough=0.02); gb = [n for n in gm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    if "Transmission Weight" in gb.inputs: gb.inputs["Transmission Weight"].default_value = 1.0
    gb.inputs["IOR"].default_value = 1.45
    jar.data.materials.append(gm)
    cloudy = _mat("rusty cloudy fill", "#B8622A", rough=0.3, emit=0.15)
    fill = _E("jar fill level", loc=(bk.x, bk.y, crt + 0.008))
    LK.cyl("jar fill body", (0, 0, 0.5), JR - 0.008, 1.0, cloudy, v=32, parent=fill)
    fl = random.Random(58)
    for k in range(18):
        LK.box(f"jar fill rust flake {k}", (fl.uniform(-0.06, 0.06), fl.uniform(-0.06, 0.06), fl.uniform(0.1, 0.95)), (0.012, 0.012, 0.004), _mat("rust flake", "#6E2E10", rough=0.8), bev=0.0, parent=fill).rotation_euler = (fl.random(), fl.random(), fl.random())
    _key(fill, "scale", [(0.0, Vector((1, 1, 0.01))), (0.33, Vector((1, 1, 0.01))), (0.85, Vector((1, 1, JH - 0.04)))], s)
    caused(s, fill)
    jet = _E("pump gush", loc=tuple(sp_b + Vector((0, 0, -0.02))))
    gh = sp_b.z - 0.02 - (crt + 0.03)
    LK.box("pump gush stream", (0, 0, -gh / 2), (0.04, 0.04, gh), orange_mat(), bev=0.01, parent=jet)
    _key(jet, "scale", [(0.0, Vector((1, 1, 0.001))), (0.31, Vector((1, 1, 0.001))), (0.34, Vector((1, 1, 1))), (0.82, Vector((1, 1, 1))), (0.86, Vector((1, 1, 0.001)))], s)
    caused(s, jet)
    s.press(knob, [0.3], side="R", back=1.0, lead=0.9)
    nm = ["stream", "shore ground", "ground", "rock", "sedge", "range ground", "village house", "bank willow", "pump", "jar", "far valley", "fleeing fish"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", fish[1]), (0.05, "face", "surprised"), (0.22, "look", knob, 1.0), (0.26, "face", "determined"), (0.36, "look", Vector((bk.x, bk.y, crt + 0.15)), 1.0), (0.52, "face", "worried"),
           (0.66, "step", (0.06, -0.14), 1.0), (0.8, "turn", 0, 1.0), (0.84, "face", "worried")])
    s.happens("at dusk in a village on a wide river, big silver fish leap out of the orange river and away downstream toward the houses; Data works a cast-iron hand pump and cloudy orange water flecked with rust gushes into a big clear glass jar",
              fish + [jet, fill], 0.05, 0.9, moves=fish + [jet, fill])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
