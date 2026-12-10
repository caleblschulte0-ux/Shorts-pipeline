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

ORANGE = "#A9521F"          # iron-stained stream: the rust the story is about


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


def stream_mat(w, s, keys, axis=None, point=None, soft=1.2, clear="#3E5A4E"):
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
    cv = N.new("ShaderNodeTexNoise"); cv.inputs["Scale"].default_value = 2.2; cv.inputs["Detail"].default_value = 6.0
    L.new(geo.outputs["Position"], cv.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); CE = cr.color_ramp.elements
    CE[0].position = 0.35; CE[0].color = (*K.lin("#7E3A16"), 1); CE[1].position = 0.7; CE[1].color = (*K.lin("#C8702E"), 1)
    L.new(cv.outputs["Fac"], cr.inputs["Fac"]); L.new(cr.outputs["Color"], mix.inputs[7])
    L.new(mix.outputs[2], bs.inputs["Base Color"])
    if "Transmission Weight" in bs.inputs:
        L.new(_math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', 1.0, fac), 0.75), bs.inputs["Transmission Weight"])
    L.new(_math(nt, 'ADD', _math(nt, 'MULTIPLY', fac, 0.32), 0.04), bs.inputs["Roughness"])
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
    return _mat("rust stained run", ORANGE, rough=0.15)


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


def build_stream(s, O, u, W, area, tint="#9A9A5A", kind="meadow", bed_kind="gravel", wz=-0.12, seed=1, wave=0.3, wiggle=0.25):
    bank, bed, inside = channel(O, u, W, wiggle=wiggle, seed=seed)
    tundra_ground(s, bank, area=area, step=0.12, tint=tint, kind=kind)
    FX.ground(bed_kind, area=area, zfn=bed, step=0.12, tint="#8A8070", name="stream gravel bed")
    w = FX.water(area=area, z=wz, col="#33503F", wave=wave, rough=0.04, drift=(0.0, 0.0), name="stream water")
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


def mountains(area=(-120, 120, 40, 160), tint="#7C7A6A", seed=2, h=22.0):
    """the Brooks Range behind: bare grey-green ridges"""
    z = lambda x, y: h * max(0.0, min(1.0, (y - area[2]) / 25.0)) * (0.55 + 0.45 * FX.fbm(x * 0.03, y * 0.03, seed)) + 3.0 * FX.fbm(x * 0.15, y * 0.15, seed + 1)
    return FX.ground("mountain", area=area, zfn=z, step=1.5, tint=tint, name="range ground")


# ======================================================================================================= shot 1
def shot1():
    """a clear mountain stream in a green-gold Brooks Range valley, the gravel showing through the water beside him.
    An orange tide comes down the stream from the far mountains, a rust-coloured front swallowing the clear water;
    it reaches him, splashes up the bank at his feet and he jumps back"""
    s = D.Shot(globals(), "brooks_range_stream_orange_front")
    s.sky("day", sun_az=-40)
    s.hero(u=0.22, height=0.32, face_v=0.48, cam_h=1.15, yaw=26)
    rt, fh, yc = basis(s)
    O = rt * 1.25; O.z = 0
    w, bank, inside = build_stream(s, O, fh, 1.5, (-24, 30, -5, 60), seed=3)
    mountains(area=(-160, 160, 52, 190))
    willows(s, 30, (-10, 14, 2.5, 16), bank, lambda x, y: math.hypot(x, y) < 1.6 or inside(x, y) or not (abs(Vector((x - O.x, y - O.y, 0)).dot(rt)) < 4.5), seed=3)
    FX.rocks(n=150, area=(-10, 16, -2, 30), zfn=bank, size=(0.12, 0.7), seed=5, avoid=lambda x, y: math.hypot(x, y) < 0.8 or inside(x, y), tint="#77736A")
    tussocks(5000, (-14, 20, -5, 40), bank, avoid=lambda x, y: math.hypot(x, y) < 0.6 or inside(x, y), seed=7, tint="#A39A55", size=(0.1, 0.32))
    fk = [(0.0, 26.0), (0.2, 12.0), (0.42, 0.8), (0.65, -4.0), (1.0, -10.0)]
    stream_mat(w, s, fk, axis=fh, soft=2.2)
    # the front: clots of rusty froth riding the stream down at its leading edge
    ridge = _E("rust front ridge", loc=tuple(O + fh * fk[0][1]))
    ridge.rotation_euler = (0, 0, yc)
    rf = random.Random(17); froth = _mat("rust froth", "#C98A55", rough=0.8)
    for k in range(14):
        b = FX.block(f"rust front froth {k}", (0, 0, 0), rf.uniform(0.04, 0.09), froth, rf, squash=0.35); _P(b, ridge)
        b.location = (rf.uniform(-0.7, 0.7), rf.uniform(-0.5, 0.5), -0.11)
    for t, a in fk:
        q = O + fh * a; q.z = 0.0
        ridge.location = q; ridge.keyframe_insert("location", frame=D._F(s.T(t)))
    caused(s, ridge)
    sp = s.debris(Vector((O.x, O.y, -0.08)) - rt * 0.55, 34, 0.42, orange_mat(), speed=2.2, size=(0.015, 0.04), seed=9, up=1.6, spread=0.6, ground_z=-0.1)
    hop(s, [(0.0, 0.0), (0.42, 0.0), (0.46, 0.1), (0.5, 0.11), (0.56, 0.0)])
    nm = ["stream", "meadow ground", "ground", "rock", "sedge", "range ground", "rust front", "debris"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", O + fh * 10), (0.04, "face", "surprised"), (0.2, "look", O + fh * 2.0, 1.0), (0.4, "face", "alarmed"), (0.43, "whoa"),
           (0.62, "step", (0.06, -0.14), 1.0), (0.84, "face", "worried")])
    s.happens("in a clear mountain stream in an Alaskan valley a front of bright orange water rolls down from the mountains, swallowing the clear water, reaches Data and splashes at his feet; he jumps back",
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


def shot2():
    """grey morning on a narrow creek gone orange, spruce-dark banks: Data stands on a plank dock. Beside him a winch
    post with a red button; he presses it and the rope hauls his fish trap up out of the orange water, dripping rust:
    it comes up empty"""
    s = D.Shot(globals(), "orange_creek_fish_trap")
    s.sky("overcast", sun_az=-60)
    s.hero(u=0.24, height=0.34, face_v=0.5, cam_h=1.35, yaw=32)
    rt, fh, yc = basis(s)
    O = rt * 1.7; O.z = 0
    w, bank, inside = build_stream(s, O, fh, 2.4, (-20, 24, -6, 50), tint="#6E7052", kind="meadow", bed_kind="mud", wz=-0.17, seed=5, wave=0.55, wiggle=0.15)
    willows(s, 30, (-12, 18, 2.0, 30), bank, lambda x, y: math.hypot(x, y) < 2.0 or inside(x, y), seed=8)
    stream_mat(w, s, [(0.0, -40.0), (1.0, -40.0)], axis=fh, soft=0.5)
    FX.rocks(n=30, area=(-12, 14, -4, 22), zfn=bank, size=(0.08, 0.3), seed=11, avoid=lambda x, y: math.hypot(x, y) < 1.5 or inside(x, y), tint="#5E5A52")
    tussocks(2000, (-14, 16, -6, 24), bank, avoid=lambda x, y: inside(x, y) or math.hypot(x, y) < 1.4, seed=12, tint="#8A8A4E", size=(0.1, 0.28))
    mountains(area=(-160, 160, 48, 190), tint="#6B6C60", seed=4, h=16.0)
    wood = FX.ph_mat("weathered_planks", scale=0.8, tint="#9A7A5A", name="dock planks", bump=1.2)
    dock = _E("plank dock", loc=(0, 0, 0)); dock.rotation_euler = (0, 0, yc)
    for k in range(9):                                   # planks across, from behind him out over the creek
        LK.box(f"plank dock board {k}", (-0.6 + 0.22 * k, 0.1, -0.025), (0.2, 1.6, 0.05), wood, bev=0.01, parent=dock)
    for y in (-0.55, 0.75):
        LK.box(f"plank dock stringer {y}", (0.3, y, -0.08), (2.0, 0.08, 0.08), _mat("dock stringer", "#4F3A26", rough=0.85), bev=0.01, parent=dock)
        for x in (-0.6, 1.2):
            LK.cyl(f"plank dock pile {x} {y}", (x, y, -0.45), 0.05, 0.8, _mat("dock pile", "#3F2E20", rough=0.9), v=10, parent=dock)
    steel = _mat("winch steel", "#5E666C", rough=0.35, metal=0.8)
    tp = s.hand_point("R", (0.8, 0.45, -0.35), 0.0)
    K.box("winch post", (tp.x, tp.y, (tp.z - 0.08) / 2), (0.022, 0.022, tp.z - 0.08), steel, bev=0.003)
    K.cyl("winch switch body", (tp.x, tp.y, tp.z - 0.065), 0.026, 0.035, steel, v=20)
    btn = K.cyl("winch button", (tp.x, tp.y, tp.z - 0.005), 0.04, 0.025, _mat("winch button red", "#C8372D", rough=0.35), v=20)
    s.press(btn, [0.3], side="R", back=1.0, lead=0.9)
    # the derrick at the dock's end: a tall pole leaning out over the creek with a pulley at its top
    hang = Vector((tp.x, tp.y, 0)) + rt * 0.55 + fh * 1.05; top = 1.6
    base = Vector((tp.x, tp.y, 0)) + rt * 0.1 + fh * 1.6
    pole_mid = (base + Vector((hang.x, hang.y, top))) / 2
    pl = K.cyl("derrick pole", tuple(pole_mid), 0.035, (Vector((hang.x, hang.y, top)) - base).length, _mat("derrick pole wood", "#6A4E34", rough=0.8), v=10)
    pl.rotation_euler = (Vector((hang.x, hang.y, top)) - base).normalized().to_track_quat('Z', 'Y').to_euler()
    K.cyl("derrick pulley", (hang.x, hang.y, top - 0.02), 0.06, 0.03, steel, v=16).rotation_euler = (math.radians(90), 0, yc)
    trap = wire_trap("fish trap", r=0.15, L_=0.52); trap.rotation_euler = (0, 0, yc + math.radians(15))
    rope = K.cyl("trap rope", (0, 0, 0), 0.006, 1.0, _mat("rope tan", "#B89C6A", rough=0.9), v=8)
    z0, z1, ta, tb = -0.75, 0.5, 0.32, 0.64
    def zt(t):
        x = min(1.0, max(0.0, (t / s.DUR - ta) / (tb - ta))); return z0 + (z1 - z0) * (x * x * (3 - 2 * x))
    for f in range(1, s.NF + 1):
        zz = zt((f - 1) / D.FPS)
        trap.location = (hang.x, hang.y, zz); trap.keyframe_insert("location", frame=f)
        tz = zz + 0.14; ln = max(0.01, top - 0.05 - tz)
        rope.location = (hang.x, hang.y, tz + ln / 2); rope.scale = (1, 1, ln)
        rope.keyframe_insert("location", frame=f); rope.keyframe_insert("scale", frame=f)
    caused(s, trap, rope)
    sp = s.debris(Vector((hang.x, hang.y, z1 - 0.12)), 26, 0.6, orange_mat(), speed=0.25, size=(0.008, 0.02), seed=4, up=0.05, spread=0.12, ground_z=-0.17)
    nm = ["stream", "meadow ground", "mud ground", "ground", "rock", "sedge", "range ground", "plank dock", "derrick", "fish trap", "trap rope", "debris", "winch"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", btn), (0.04, "face", "determined"), (0.3, "look", Vector((hang.x, hang.y, 0.2)), 1.0), (0.52, "look", Vector((hang.x, hang.y, z1)), 1.0),
           (0.6, "face", "sad"), (0.78, "turn", 62, 1.0), (0.84, "face", "worried")])
    s.happens("on a plank dock over a creek gone orange, Data presses the winch button and his wire fish trap is hauled up out of the orange water, dripping rust: it comes up empty, not one fish",
              [trap, rope] + sp, 0.25, 0.9, moves=[trap, rope] + sp)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """hot low sun on a gravel bar: across a narrow river from Data stands a tall bank of frozen ground, brown mud
    split by pale wedges of ice, a mat of tundra hanging over its top. The face across from him gives way: huge
    blocks of thawed mud and ice slump and topple into the river with a splash of brown, and the clear water goes
    orange from where they hit; he jumps back"""
    s = D.Shot(globals(), "thawing_riverbank_slump")
    s.sky("afternoon", sun_az=155)
    s.hero(u=0.22, height=0.26, face_v=0.6, cam_h=1.0, yaw=24)
    rt, fh, yc = basis(s)
    O = fh * 3.2; O.z = 0
    w, bank, inside = build_stream(s, O, rt, 3.0, (-16, 20, -5, 30), tint="#8E8A78", kind="gravel", bed_kind="gravel", seed=9, wave=0.35, wiggle=0.1)
    mountains(area=(-160, 160, 45, 190), tint="#857F70", seed=6, h=26.0)
    FX.rocks(n=160, area=(-8, 12, -3, 3), zfn=bank, size=(0.08, 0.4), seed=13, avoid=lambda x, y: math.hypot(x, y) < 0.7 or inside(x, y) or Vector((x, y, 0)).dot(fh) > 1.5, tint="#8A847A")
    # the frozen bank across the river: local x along the river, local y away from the lens
    cl = _E("frozen bank cliff", loc=(0, 0, 0)); cl.rotation_euler = (0, 0, yc)
    H = 2.0; Y0 = 4.9
    sm = soil_mat("#A08260"); ice = ice_mat(); peat = soil_mat("#3A3026")
    def cliff(x, y):                                              # a steep, ragged bank of thawing mud, its foot in the river
        p = Vector((x, y, 0)); al = p.dot(rt); d = p.dot(fh) - (Y0 + 0.22 * FX.fbm(al * 0.7, 0.0, 5) - (0.35 if 0.3 < al < 3.0 else 0.0))
        k = min(1.0, max(0.0, (d + 0.25) / 0.6)); k = k * k * (3 - 2 * k)
        return -0.5 + (H + 0.5) * k + 0.08 * FX.fbm(x * 1.5, y * 1.5, 6) * (1 - abs(2 * k - 1)) + 0.05 * k * FX.fbm(x * 0.8, y * 0.8, 7)
    FX.ground("mud", area=(-16, 20, Y0 - 1.6, Y0 + 1.6), zfn=cliff, step=0.07, tint="#9A7A58", name="frozen bank cliff face ground")
    FX.ground("meadow", area=(-60, 60, Y0 + 1.4, Y0 + 45), zfn=lambda x, y: H + 0.08 * FX.fbm(x * 0.4, y * 0.4, 8), step=0.6, tint="#8E8A50", name="frozen bank cliff top ground")
    rw = random.Random(4)
    for k in range(14):                                          # wedges of ground ice in the face, wide at the top, tapering down
        x = -6.0 + 1.0 * k + rw.uniform(-0.3, 0.3)
        if 0.2 < x < 3.1: continue
        hh = H * rw.uniform(0.5, 0.75); ww = rw.uniform(0.4, 0.7)
        bpy.ops.mesh.primitive_cone_add(vertices=7, radius1=0.09, radius2=ww / 2, depth=hh, location=(0, 0, 0))
        wd = bpy.context.active_object; wd.name = f"frozen bank cliff ice wedge {k}"; wd.data.materials.append(FX.ph_mat("snow_02", scale=0.8, tint="#A7B3B8", name="dirty ground ice", bump=1.5))
        q = rt * x + fh * Y0; zf = cliff(q.x, q.y)
        for _ in range(12):                                        # find the face at that height
            q = q + fh * 0.05
            if cliff(q.x, q.y) > H - hh / 2: break
        wd.location = (q.x, q.y, H - 0.08 - hh / 2) ; wd.location = Vector(wd.location) - fh * 0.06
        wd.scale = (1, 0.35, 1); wd.rotation_euler = (math.radians(-18), 0, yc)
    topz = lambda x, y: H + 0.02
    tussocks(3000, (-20, 30, -5, 40), topz, avoid=lambda x, y: not (Y0 + 0.5 < Vector((x, y, 0)).dot(fh) < Y0 + 6.0), seed=14, tint="#9A9552", size=(0.1, 0.3), name="bank top sedge")
    willows(s, 16, (-20, 30, -2, 20), topz, lambda x, y: not (Y0 + 0.6 < Vector((x, y, 0)).dot(fh) < Y0 + 3.6), seed=15)
    # the section across from him: blocks of thawed mud and ice that give way one after another
    rnd = random.Random(23); blocks = []
    P = lambda lx, ly, z: rt * lx + fh * ly + Vector((0, 0, z))
    for k in range(11):
        lx = 0.45 + 0.23 * k + rnd.uniform(-0.08, 0.08); z = rnd.uniform(0.35, H - 0.25)
        o = FX.block(f"slump block {k}", tuple(P(lx, Y0 - 0.1 + 0.15 * z / H, z)), rnd.uniform(0.26, 0.42), ice if k % 4 == 1 else sm, rnd, squash=0.8)
        e = P(lx + rnd.uniform(-0.3, 0.3), rnd.uniform(3.6, 4.5), -0.08)
        t0 = 0.1 + 0.03 * k
        s.fall(o, o.location.copy(), e, t0, t0 + 0.26, spin=(rnd.uniform(60, 160), rnd.uniform(-60, 60), 0))
        blocks.append(o)
    hit = P(1.6, 4.0, -0.1)
    sp = s.debris(hit + Vector((0, 0, 0.05)), 60, 0.24, _mat("muddy splash", "#9A5A2C", rough=0.3), speed=3.4, size=(0.02, 0.06), seed=31, up=2.4, spread=0.6, ground_z=-0.12)
    s.dust(hit + Vector((0, 0, 0.4)), 0.26, w=3.0, h=2.8, dur=2.2, col=(0.55, 0.42, 0.3), dens=2.0, seed=32)
    stream_mat(w, s, [(0.0, 0.0), (0.24, 0.0), (0.42, 2.5), (0.7, 6.0), (1.0, 11.0)], point=hit, soft=1.2)
    s.shake(0.25, amp=0.025, dur=0.6)
    hop(s, [(0.0, 0.0), (0.25, 0.0), (0.29, 0.12), (0.34, 0.13), (0.4, 0.0)])
    nm = ["stream", "gravel ground", "ground", "rock", "sedge", "range ground", "frozen bank", "slump", "debris", "bank willow", "dust", "far valley"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", P(1.6, Y0, 1.4)), (0.04, "face", "surprised"), (0.24, "face", "alarmed"), (0.26, "whoa"),
           (0.42, "look", hit, 1.0), (0.62, "step", (0.06, -0.14), 1.0), (0.82, "face", "worried")])
    s.happens("across a narrow river from Data a tall bank of thawing frozen ground, brown mud split by pale ice wedges, gives way: huge blocks of mud and ice slump and topple into the river with a brown splash, and the clear water turns orange from where they hit; he jumps back",
              blocks + sp, 0.1, 0.9, moves=blocks + sp)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """bright noon on a grey scree slope: beside Data a shelf of grey bedrock, a slab of peat lying on it. He lifts the
    slab off and sets it aside, and the rock under it, grey and flecked with gold-coloured pyrite, rusts bright orange
    in front of him, orange seeping down its face; beside it a big iron nail stuck in the ground rusts the same way"""
    s = D.Shot(globals(), "rusting_iron_rock_shelf")
    s.sky("noon", sun_az=-30)
    s.hero(u=0.24, height=0.36, face_v=0.5, cam_h=0.95, yaw=30)
    rt, fh, yc = basis(s)
    zt = lambda x, y: 0.06 * FX.fbm(x * 0.6, y * 0.6, 21) + max(0.0, y - 4.0) * 0.18
    s.ground("scree", area=(-16, 18, -5, 30), zfn=zt, step=0.12)
    FX.ground("scree", area=(-220, 220, -8, 220), zfn=lambda x, y: (-3.0 if (-15 < x < 17 and -4 < y < 29) else zt(x, y) - 0.1), step=2.0, name="far scree ground")
    mountains(area=(-160, 160, 40, 190), tint="#7E7C74", seed=8, h=30.0)
    FX.rocks(n=220, area=(-9, 12, -3, 22), zfn=zt, size=(0.1, 0.7), seed=41, avoid=lambda x, y: math.hypot(x, y) < 0.7 or (Vector((x, y, 0)).dot(rt) > 0.15 and Vector((x, y, 0)).dot(fh) < 1.4), tint="#8C8A84")
    tussocks(1500, (-12, 14, -5, 26), zt, avoid=lambda x, y: math.hypot(x, y) < 0.6 or (Vector((x, y, 0)).dot(rt) > 0.15 and Vector((x, y, 0)).dot(fh) < 1.4), seed=42, tint="#8E8A50")
    job = s.hand_point("R", (0.5, 0.95, -0.4), 0.0)
    top = job.z - 0.12
    jr = Vector((job.x, job.y, 0)).dot(rt); jf = Vector((job.x, job.y, 0)).dot(fh)
    inner = max(0.24, jr - 0.08)
    rc = rt * (inner + 0.27) + fh * (jf + 0.12)
    print(f"SHELF hand at rt {jr:.2f} fh {jf:.2f}, inner edge {inner:.2f}", flush=True)
    rk = _E("bedrock shelf", loc=(rc.x, rc.y, 0)); rk.rotation_euler = (0, 0, yc)
    keys = [(0.0, 0.0), (0.4, 0.0), (0.55, 0.35), (0.75, 0.75), (0.9, 0.95)]
    LK.box("bedrock shelf body", (0, 0, top / 2), (0.54, 0.6, top), rust_mat("grey bedrock", "#B4B2AC", s, [(t, x * 0.3) for t, x in keys], scale=2.0, tex="gray_rocks"), bev=0.04, parent=rk)
    seam = rust_mat("pyrite seam", "#6F6E6A", s, keys, scale=5.0, tex="gray_rocks")
    sc = Vector((job.x, job.y, top)) + rt * 0.07
    seam_o = K.box("pyrite seam", (sc.x, sc.y, top + 0.004), (0.36, 0.3, 0.012), seam, bev=0.003); seam_o.rotation_euler = (0, 0, yc)
    pyr = rust_mat("pyrite crystals", "#D4B455", s, keys, scale=6.0, metal=0.9)
    rp = random.Random(43)
    for k in range(16):
        q = sc + rt * rp.uniform(-0.14, 0.14) + fh * rp.uniform(-0.11, 0.11)
        c = K.box(f"pyrite cube {k}", (q.x, q.y, top + 0.014), (0.022, 0.022, 0.022), pyr, bev=0.002); c.rotation_euler = (rp.uniform(0, 0.4), rp.uniform(0, 0.4), rp.uniform(0, 6.3))
    # the rust seeping off the shelf and down its face
    front = Vector((rc.x, rc.y, 0)) - fh * 0.305 + rt * 0.0
    run = _E("rust seep run", loc=(front.x, front.y, top)); run.rotation_euler = (0, 0, yc)
    LK.box("rust seep trickle", (0, 0, -0.5), (0.08, 0.012, 1.0), orange_mat(), bev=0.004, parent=run)
    _key(run, "scale", [(0.0, Vector((1, 1, 0.001))), (0.55, Vector((1, 1, 0.001))), (0.8, Vector((1, 1, top * 0.98))), (1.0, Vector((1, 1, top * 0.98)))], s)
    pud = K.sph("rust seep puddle", (0, 0, 0), 0.16, orange_mat(), scale=(1.0, 0.6, 0.03), seg=24, ring=8)
    pud.location = tuple(front - fh * 0.1 + Vector((0, 0, zt(front.x, front.y) + 0.004)))
    _key(pud, "scale", [(0.0, Vector((0.01, 0.01, 0.03))), (0.75, Vector((0.01, 0.01, 0.03))), (0.95, Vector((1.0, 0.6, 0.03)))], s)
    caused(s, run, pud)
    # the nail: a big iron nail driven into the scree beside the shelf, rusting the same way
    nl = Vector((job.x, job.y, 0)) + rt * 0.6 + fh * 0.75; nz = zt(nl.x, nl.y)
    steel = rust_mat("iron nail", "#9AA0A6", s, keys, scale=4.0, metal=0.85)
    K.cyl("iron nail shaft", (nl.x, nl.y, nz + 0.3), 0.032, 0.6, steel, v=16)
    K.cyl("iron nail head", (nl.x, nl.y, nz + 0.61), 0.08, 0.025, steel, v=24)
    # the slab: peat with its moss on top, lifted off the seam and set down further back on the shelf
    slab = _E("peat slab", loc=(0, 0, 0))
    LK.box("peat slab body", (0, 0, 0), (0.17, 0.2, 0.05), soil_mat("#3E3228"), bev=0.012, parent=slab)
    LK.box("peat slab moss", (0, 0, 0.03), (0.18, 0.21, 0.014), moss_mat(), bev=0.005, parent=slab)
    slab.rotation_euler = (0, 0, yc)
    rest = Vector((job.x, job.y, top + 0.055)); lift = s.hand_point("R", (0.45, 0.85, -0.22), 0.0); put = rest + fh * 0.13 + rt * 0.03
    s.handle(slab, [(0.0, rest), (0.12, rest), (0.32, (0.75, 0.6, -0.12))], side="R", both=False, back=1.4)
    s.sc.frame_set(D._F(s.T(0.32))); bpy.context.view_layer.update()
    p0 = slab.matrix_world.translation.copy(); pr = Vector((p0.x, p0.y, 0)).dot(rt)
    land = p0 + rt * (min(inner + 0.44, max(inner + 0.3, pr)) - pr) + fh * 0.12; land.z = top + 0.025
    s.fall(slab, p0, land, 0.34, 0.42, spin=(0, 0, 25))
    caused(s, slab)
    nm = ["scree ground", "ground", "rock", "sedge", "range ground", "bedrock", "pyrite", "rust seep", "iron nail", "peat slab", "far scree"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", slab), (0.04, "face", "determined"), (0.42, "look", sc, 1.0), (0.5, "face", "surprised"),
           (0.66, "look", Vector((nl.x, nl.y, nz + 0.5)), 1.0), (0.8, "turn", 55, 1.0), (0.86, "face", "worried")])
    s.happens("on a grey scree slope Data lifts a slab of peat off a shelf of grey bedrock flecked with gold pyrite; the rock under it rusts bright orange in front of him and orange seeps down its face, while a big iron nail stuck in the ground beside it rusts the same way",
              [slab, seam_o, run, pud], 0.1, 0.95, moves=[slab, run, pud])
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """dusk at a village on a wide river gone orange: small wooden houses with lit windows along the far bank. At
    Data's side a cast-iron hand pump over a bucket on a crate; he works the pump handle and orange water gushes out
    of the spout into the bucket, and he steps back from it"""
    s = D.Shot(globals(), "village_river_hand_pump")
    s.sky("dusk", sun_az=-110)
    s.hero(u=0.24, height=0.34, face_v=0.5, cam_h=1.05, yaw=30)
    rt, fh, yc = basis(s)
    O = fh * 7.5; O.z = 0
    w, bank, inside = build_stream(s, O, rt, 10.0, (-24, 26, -5, 40), tint="#8E8A70", kind="shore", bed_kind="mud", wz=-0.15, seed=12, wave=0.5, wiggle=0.4)
    stream_mat(w, s, [(0.0, -60.0), (1.0, -60.0)], axis=fh, soft=0.5)
    mountains(area=(-160, 160, 50, 190), tint="#6A6660", seed=9, h=24.0)
    FX.rocks(n=80, area=(-10, 12, -3, 20), zfn=bank, size=(0.06, 0.3), seed=51, avoid=lambda x, y: math.hypot(x, y) < 0.9 or inside(x, y), tint="#6E6A62")
    tussocks(2500, (-14, 16, -5, 30), bank, avoid=lambda x, y: math.hypot(x, y) < 0.9 or inside(x, y), seed=52, tint="#8E8A50")
    for k, (u, dpt) in enumerate(((0.36, 17.0), (0.5, 15.5), (0.64, 17.5), (0.8, 16.0), (0.95, 18.0), (0.18, 18.5))):
        q = s.at(u, dpt); q.z = bank(q.x, q.y)
        FX.house(f"village house {k}", loc=(q.x, q.y, q.z), yaw=yc + math.radians(180 + 8 * (k - 2)), lit=(0, 1), seed=60 + k, h=1.2)
    willows(s, 14, (-14, 18, 13.5, 22), bank, lambda x, y: inside(x, y), seed=53)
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
    K.box("bucket crate", (bk.x, bk.y, crt / 2), (0.3, 0.3, crt), FX.ph_mat("weathered_planks", scale=0.6, tint="#8A6A4A", name="crate planks", bump=1.0), bev=0.01)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.12, depth=0.2, end_fill_type='NGON', location=(bk.x, bk.y, crt + 0.1))
    bu = bpy.context.active_object; bu.name = "pump bucket"
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='DESELECT'); bpy.ops.object.mode_set(mode='OBJECT')
    import bmesh
    bm = bmesh.new(); bm.from_mesh(bu.data)
    topf = [f for f in bm.faces if f.normal.z > 0.9]; bmesh.ops.delete(bm, geom=topf, context='FACES'); bm.to_mesh(bu.data); bm.free()
    sol = bu.modifiers.new("wall", 'SOLIDIFY'); sol.thickness = 0.008
    bu.data.materials.append(_mat("bucket galvanized", "#A6ADB2", rough=0.3, metal=0.9))
    fill = K.cyl("pump bucket fill", (bk.x, bk.y, crt + 0.02), 0.11, 0.01, orange_mat(), v=32)
    _key(fill, "location", [(0.0, Vector((bk.x, bk.y, crt + 0.02))), (0.3, Vector((bk.x, bk.y, crt + 0.02))), (0.85, Vector((bk.x, bk.y, crt + 0.17)))], s)
    caused(s, fill)
    jet = _E("pump gush", loc=tuple(sp_b + Vector((0, 0, -0.02))))
    gh = sp_b.z - 0.02 - (crt + 0.03)
    LK.box("pump gush stream", (0, 0, -gh / 2), (0.04, 0.04, gh), orange_mat(), bev=0.01, parent=jet)
    _key(jet, "scale", [(0.0, Vector((1, 1, 0.001))), (0.31, Vector((1, 1, 0.001))), (0.34, Vector((1, 1, 1))), (0.82, Vector((1, 1, 1))), (0.86, Vector((1, 1, 0.001)))], s)
    caused(s, jet)
    s.press(knob, [0.3], side="R", back=1.0, lead=0.9)
    nm = ["stream", "shore ground", "ground", "rock", "sedge", "range ground", "village house", "bank willow", "pump", "bucket", "far valley"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", knob), (0.04, "face", "determined"), (0.32, "look", Vector((bk.x, bk.y, crt + 0.15)), 1.0), (0.5, "face", "worried"),
           (0.66, "step", (0.06, -0.14), 1.0), (0.86, "face", "sad")])
    s.happens("at dusk in a village of small wooden houses on a wide orange river, Data works a cast-iron hand pump and orange water gushes out of its spout into the bucket below; he steps back from it",
              [jet, fill], 0.25, 0.9, moves=[jet, fill])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
