"""why the ground in Siberia keeps exploding (AGU on Geophysical Research Letters, 2024: since a 70 m crater appeared on
Yamal in 2014 more have opened on the Yamal and Gydan peninsulas; meltwater is forced into salty cryopegs under the
permafrost, the pressure builds for decades, cracks travel up to the surface and methane is released explosively).
Five built places, one locked lens each, five different events: on the rim of a fresh crater at dusk the edge breaks
away beside him and he jumps back; on bright spring tundra he sets a snow block on a frozen ledge and it melts into the
crack; in a frozen cellar he opens the meltwater tap and the salt pocket in the ice wall swells like a balloon; on a
cut riverbank at night he pumps it and cracks race up through the frozen layers; on open grey tundra the mound in
front of him swells and blows, flinging frozen blocks past him."""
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


def tundra_ground(s, zfn, area=(-30, 30, -6, 50), tint="#9C9A78", step=0.25):
    return s.ground("meadow", area=area, zfn=zfn, step=step, tint=tint)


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


def crater_z(c, R, depth, lip=0.35, base=None):
    """a fresh blast crater at c: a lip of thrown soil, walls that drop almost sheer, a flat floor"""
    base = base or (lambda x, y: 0.05 * FX.fbm(x * 0.4, y * 0.4, 3))
    def z(x, y):
        r = math.hypot(x - c.x, y - c.y)
        g = base(x, y)
        if r > R * 1.6: return g
        if r > R: return g + lip * (1.0 - (r - R) / (0.6 * R))
        k = (r / R) ** 4
        return g - depth * (1.0 - k) + lip * k + 0.25 * FX.fbm(x * 0.7, y * 0.7, 9) * (1 - k)
    return z


def ice_band(name, a, b, z, th, m, parent=None):
    """a band of clear ground ice showing in a cut face, from a to b at height z"""
    c = (a + b) / 2; L = (b - a).length
    o = K.box(name, (c.x, c.y, z), (L, 0.04, th), m, bev=0.01)
    o.rotation_euler = (0, 0, math.atan2((b - a).y, (b - a).x))
    return o


# ======================================================================================================= shot 1
def shot1():
    """dusk on the flat tundra: Data stands on the very rim of a fresh crater, a hole so wide its far wall is a cliff
    across the frame, its walls striped with frozen soil and ice, steam drifting up out of it. The edge right beside him
    cracks and slabs of frozen ground break off and tumble down into the hole; he jumps back from the edge"""
    s = D.Shot(globals(), "tundra_crater_rim_dusk")
    s.sky("evening", sun_az=-70)
    s.hero(u=0.22, height=0.24, face_v=0.4, cam_h=1.9, yaw=26)
    rt, fh, yc = basis(s)
    R = 6.5; Cc = rt * (R * 0.72) + fh * (R * 0.72 + 0.9); Cc.z = 0.0
    z = crater_z(Cc, R, 8.0, lip=0.12)
    tundra_ground(s, z, area=(-12, 18, -4, 20), step=0.075, tint="#B9B28C")
    tundra_ground(s, lambda x, y: 0.05 * FX.fbm(x * 0.4, y * 0.4, 3) - (0.02 if (-12 < x < 18 and -4 < y < 20) else 0.0), area=(-60, 60, 19.9, 80), step=0.8, tint="#B9B28C")
    FX.rocks(n=40, area=(-10, 14, -1, 22), zfn=z, size=(0.08, 0.35), seed=3, avoid=lambda x, y: math.hypot(x, y) < 0.8 or math.hypot(x - Cc.x, y - Cc.y) < R * 1.05, tint="#6B6258")
    tussocks(2600, (-12, 16, -6, 20), z, avoid=lambda x, y: math.hypot(x, y) < 0.7 or math.hypot(x - Cc.x, y - Cc.y) < R * 1.12, seed=4)
    s.glow(Cc + Vector((0, 0, -3.0)), power=900.0, col=(0.75, 0.85, 1.0), r=2.5, name="crater fill light")
    ice = _mat("ground ice clear", "#BFD6E2", rough=0.15)
    # far off on the flat tundra: a herders' camp of hide tents, for scale and for who lives here
    hide = FX.ph_mat("brown_mud", scale=0.8, tint="#8A7A66", name="tent hide", bump=0.6)
    for k, (u, dd) in enumerate(((0.12, 34.0), (0.2, 37.0), (0.3, 33.0), (0.85, 40.0))):
        q = s.at(u, dd); q.z = z(q.x, q.y)
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=1.6, radius2=0.08, depth=3.0, location=(q.x, q.y, q.z + 1.5))
        tn = bpy.context.active_object; tn.name = f"herders tent {k}"; tn.data.materials.append(hide)
        for j in range(5):
            a = j * 1.25
            K.cyl(f"herders tent pole {k} {j}", (q.x + 0.05 * math.cos(a), q.y + 0.05 * math.sin(a), q.z + 3.2), 0.025, 0.6, _mat("pole wood", "#4A3A2A", rough=0.7), v=6)
    FX.steam(base=tuple(Cc + Vector((0, 0, -6.0))), w=6.0, h=11.0, dens=3.5, seed=2, name="crater steam")
    # the edge beside him: slabs of frozen soil break off one after another and tumble in
    rnd = random.Random(7); slabs = []
    sm = soil_mat("#8A7458")
    for k in range(7):
        a = math.atan2(-Cc.y, -Cc.x) + rnd.uniform(-0.55, 0.55)
        p = Cc + Vector((math.cos(a), math.sin(a), 0)) * (R - 0.15); p.z = z(p.x, p.y) + 0.05
        o = FX.block(f"rim slab {k}", tuple(p), rnd.uniform(0.18, 0.34), sm, rnd, squash=0.55)
        e = Cc + (p - Cc) * 0.35; e.z = -7.0
        t0 = 0.22 + 0.07 * k
        s.fall(o, p, e, t0, t0 + 0.32, spin=(rnd.uniform(-200, 200), rnd.uniform(-120, 120), 0))
        s.appear(o, t0 + 0.34, show=False); slabs.append(o)
    near = Vector((0.0, 0.0, 0.0)) + (Cc - Vector((0, 0, 0))).normalized() * 0.55
    big = FX.block("rim slab big", tuple(near + Vector((0, 0, 0.06))), 0.28, sm, rnd, squash=0.5)
    e = Cc + (near - Cc) * 0.4; e.z = -7.0
    s.fall(big, near + Vector((0, 0, 0.06)), e, 0.5, 0.86, spin=(160, -80, 40)); s.appear(big, 0.88, show=False); slabs.append(big)
    s.dust(near, 0.5, w=0.9, h=0.7, dur=1.2, col=(0.45, 0.4, 0.34), dens=2.0, seed=4)
    s.shake(0.5, amp=0.02, dur=0.5)
    hop(s, [(0.0, 0.0), (0.5, 0.0), (0.55, 0.13), (0.6, 0.14), (0.67, 0.0)])
    nm = ["rim slab", "meadow ground", "ground", "rock", "crater wall ice", "crater steam"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", Cc + Vector((0, 0, -3.0))), (0.04, "face", "surprised"), (0.3, "look", slabs[1]), (0.48, "look", big, 0.8),
           (0.5, "face", "alarmed"), (0.52, "whoa"), (0.72, "step", (0.06, -0.14), 1.0), (0.9, "look", Cc + Vector((0, 0, -4.0)), 1.4), (0.88, "face", "worried")])
    s.happens("on the flat tundra at dusk Data stands on the rim of a giant fresh crater, its walls striped with ice and steam rising out of it; slabs of frozen ground break off the edge beside him and tumble into the hole and he jumps back",
              [x for o in slabs for x in _meshes(o)], 0.2, 0.9, moves=slabs)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """bright spring sun on the tundra, snow melting off in patches: at his side a cut bank of frozen ground, waist
    high, its top split by a crack. He lifts a block of snow off the drift onto the bank top, and in the warm sun it
    slumps and melts; the meltwater runs into the crack and down the bank's cut face, a bright trickle seeping deep
    into the frozen layers, past a band of clear ground ice"""
    s = D.Shot(globals(), "survey_flags_second_crater")
    s.sky("day", sun_az=-35)
    s.hero(u=0.24, height=0.34, face_v=0.5, cam_h=0.85, yaw=30)
    rt, fh, yc = basis(s)
    zt = lambda x, y: 0.05 * FX.fbm(x * 0.5, y * 0.5, 11)
    tundra_ground(s, zt, area=(-20, 26, -5, 40), step=0.2, tint="#A9AE7E")
    snow = _mat("melting snow", "#F1F4F6", rough=0.55)
    rnd = random.Random(21)
    tussocks(2200, (-12, 14, -5, 22), zt, avoid=lambda x, y: math.hypot(x, y) < 0.6, seed=9)
    for k in range(7):                                    # snow lying in patches, going grey at the edges
        q = s.at(rnd.uniform(0.0, 1.0), rnd.uniform(9.0, 24.0)); q.z = zt(q.x, q.y) - 0.03
        r = rnd.uniform(0.3, 0.8)
        K.sph(f"snow patch {k}", (q.x, q.y, q.z), r, snow, scale=(1.0, rnd.uniform(0.5, 1.0), 0.05), seg=20, ring=10)
    FX.rocks(n=24, area=(-8, 12, 1.5, 20), zfn=zt, size=(0.06, 0.25), seed=8, avoid=lambda x, y: math.hypot(x, y) < 1.2, tint="#706A60")
    # survey stakes with orange flags marking the ground around another fresh hole, far off
    for k in range(6):
        q = s.at(0.55 + 0.07 * k, 14.0 + 1.5 * (k % 3)); q.z = zt(q.x, q.y)
        K.cyl(f"survey stake {k}", (q.x, q.y, q.z + 0.5), 0.02, 1.0, _mat("stake wood", "#8B6B45", rough=0.7), v=6)
        K.box(f"survey flag {k}", (q.x + 0.12, q.y, q.z + 0.92), (0.24, 0.01, 0.15), _mat("flag orange", "#F26A1B", rough=0.5), bev=0.0)
    # the cut bank of frozen ground at his side: its top at his hand, its face toward the lens
    hp = s.hand_point("R", (0.55, 0.9, -0.4), 0.0)
    job = s.hand_point("R", (0.5, 0.55, -0.35), 0.0)
    top = job.z - 0.12
    bc = Vector((job.x, job.y, 0)) + rt * 1.13 + fh * 0.06
    bank = _E("frozen bank", loc=(bc.x, bc.y, 0)); bank.rotation_euler = (0, 0, yc)
    sm = soil_mat("#6E5A46"); ice = ice_mat()
    LK.box("frozen bank peat", (0, 0, top - 0.06), (2.1, 0.5, 0.12), soil_mat("#4A3D30"), bev=0.02, parent=bank)
    LK.box("frozen bank soil", (0, 0, (top - 0.12) / 2), (2.1, 0.5, top - 0.12), sm, bev=0.02, parent=bank)
    LK.box("frozen bank ice band", (0.1, -0.215, top * 0.42), (1.9, 0.1, 0.035), ice, bev=0.01, parent=bank)
    LK.box("frozen bank ice band low", (0.3, -0.215, top * 0.16), (1.3, 0.1, 0.025), ice, bev=0.01, parent=bank)
    LK.box("frozen bank moss", (0, 0, top + 0.005), (2.12, 0.52, 0.02), moss_mat(), bev=0.01, parent=bank)
    crack = LK.box("frozen bank crack", (-1.06, 0.0, top + 0.017), (0.025, 0.4, 0.004), _mat("crack dark", "#1A1512", rough=0.9), bev=0.0, parent=bank)
    # the trickle: down the crack and down the face, deeper and deeper
    wm = _mat("meltwater wet", "#3F6E85", rough=0.02, metal=0.3)
    run = _E("meltwater run", parent=bank, loc=(-1.06, -0.255, top)); run.matrix_parent_inverse.identity()
    LK.box("meltwater trickle", (0, 0, -0.5), (0.022, 0.01, 1.0), wm, bev=0.004, parent=run)
    _key(run, "scale", [(0.0, Vector((1, 1, 0.001))), (0.5, Vector((1, 1, 0.001))), (0.82, Vector((1, 1, top * 0.95))), (1.0, Vector((1, 1, top * 0.95)))], s)
    caused(s, run)
    pool = LK.box("meltwater on top", (-1.06, -0.05, top + 0.017), (0.14, 0.3, 0.006), wm, bev=0.003, parent=bank)
    _key(pool, "scale", [(0.0, Vector((0.01, 0.01, 1))), (0.42, Vector((0.01, 0.01, 1))), (0.55, Vector((1, 1, 1))), (1.0, Vector((1, 1, 1)))], s)
    caused(s, pool)
    s.glow(Vector((bc.x, bc.y, top * 0.5)) - fh * 0.4 - rt * 0.95, power=2.0, col=(0.6, 0.85, 1.0), keys=[(0.0, 0.0), (0.55, 0.0), (0.85, 1.0)], r=0.2, name="meltwater glint")
    # the snow block: from the drift at his side, set on the bank top by the crack, then melting away
    dr = K.sph("snow drift", tuple(Vector((hp.x, hp.y, 0)) - rt * 0.55 + fh * 0.7), 0.3, snow, scale=(1.4, 1.0, 0.35), seg=24, ring=12)
    blk = K.sph("snow block", (0, 0, 0), 0.07, snow, scale=(1.0, 0.9, 1.6), seg=16, ring=10)
    set_at = Vector((job.x, job.y, top + 0.12)) + rt * 0.03
    s.handle(blk, [(0.0, "show"), (0.12, "show"), (0.36, set_at)], side="R", both=False, back=1.0)
    _key(blk, "scale", [(0.0, Vector((1, 0.9, 1.6))), (0.4, Vector((1, 0.9, 1.6))), (0.6, Vector((0.85, 0.75, 0.8))), (0.8, Vector((0.45, 0.4, 0.15))), (0.86, Vector((0.01, 0.01, 0.01)))], s)
    s.appear(blk, 0.86, show=False)
    nm = ["frozen bank", "meltwater", "snow block", "snow drift", "snow patch", "meadow ground", "ground", "rock", "survey"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", blk), (0.04, "face", "determined"), (0.36, "look", set_at, 1.0), (0.4, "face", "neutral"), (0.58, "look", Vector((bc.x, bc.y, top * 0.4)) - rt * 0.95, 1.2), (0.64, "turn", 5, 1.0),
           (0.62, "face", "surprised")])
    s.happens("on sunny spring tundra Data lifts a block of snow onto a waist-high bank of frozen ground; in the sun it melts, and the meltwater runs into a crack and down the bank's face, seeping deep into the frozen layers",
              [blk, pool] + _meshes(run), 0.1, 0.9, moves=[blk, run, pool])
    return s.done()


def cutaway(s, c, W, H, D_, rnd, layers=(("#4A3D30", 0.12), ("#6E5A46", 0.3), ("ice", 0.1), ("#5E4E3E", 0.28), ("ice", 0.08), ("#54473A", 0.4))):
    """a block of frozen ground cut open like a cake, its face to the lens: peat, soil, bands of clear ground ice,
    from the surface at H down to 0. Returns (root, list of (z0, z1) of each layer)"""
    root = _E("frozen ground cutaway", loc=(c.x, c.y, 0)); root.rotation_euler = (0, 0, s._yc)
    z = H; spans = []
    for k, (m, th) in enumerate(layers):
        th = th * H / sum(t for _, t in layers)
        mat = ice_mat() if m == "ice" else soil_mat(m)
        LK.box(f"cutaway layer {k}", (0, 0, z - th / 2), (W, D_, th), mat, bev=0.006, parent=root)
        spans.append((z - th, z)); z -= th
    LK.box("cutaway moss top", (0, 0, H + 0.01), (W + 0.02, D_ + 0.02, 0.02), moss_mat(), bev=0.01, parent=root)
    for k in range(int(W * 30)):                                     # stones and roots in the cut face
        LK.sph(f"cutaway stone {k}", (rnd.uniform(-W / 2 + 0.03, W / 2 - 0.03), -D_ / 2 - 0.004, rnd.uniform(0.04, H - 0.06)), rnd.uniform(0.008, 0.022),
               _mat("cut stone grey", "#7D776F", rough=0.8), scale=(1.0, 0.4, 0.8), parent=root, seg=8, ring=6)
    return root, spans


def crack_mat():
    """a crack the salty water is forcing open: a dark seam with the pocket's light showing through it"""
    m = bpy.data.materials.get("lit crack")
    if m: return m
    m = K.mat("lit crack", "#10202A", rough=0.6)
    b = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    b.inputs["Emission Color"].default_value = (0.35, 0.8, 1.0, 1); b.inputs["Emission Strength"].default_value = 1.2
    return m


def brine_mat():
    """the salty pocket: a clear blue liquid held in the ice, lit from inside by the glow lamp behind it"""
    m = bpy.data.materials.get("salt pocket brine")
    if m: return m
    m = K.mat("salt pocket brine", "#5FB8D6", rough=0.04)
    b = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.85
    b.inputs["IOR"].default_value = 1.34
    b.inputs["Emission Color"].default_value = (0.3, 0.75, 1.0, 1); b.inputs["Emission Strength"].default_value = 0.35
    return m


# ======================================================================================================= shot 3
def shot3():
    """a frozen research cellar dug into the permafrost, lit by a lamp: beside him a block of the frozen ground cut open
    like a cake, its layers of peat, soil and clear ice, and deep in it a glowing pocket of salt water. A pipe of
    meltwater comes down into its top with a tap at his hand; he opens the tap and the water drips down a crack through
    the layers into the pocket, and the pocket swells and swells like a balloon"""
    s = D.Shot(globals(), "permafrost_cutaway_meltwater")
    s.room(floor="concrete_floor_worn_001", wall="concrete_wall_008", tint="#A9BCC6", sky="night", sun_az=-150, lamp=90.0,
           w=(-1.5, 2.6), d=(-3.4, 1.7), window=None, trim="#5E666C")
    s.hero(u=0.22, height=0.34, face_v=0.5, cam_h=0.95, yaw=32)
    rt, fh, yc = basis(s); s._yc = yc
    rnd = random.Random(31)
    hp = s.hand_point("R", (0.45, 0.95, -0.3), 0.0)
    H = 0.78; W = 0.7; Dd = 0.4
    c = Vector((hp.x, hp.y, 0)) + rt * (W / 2 + 0.05) + fh * 0.18
    root, spans = cutaway(s, c, W, H, Dd, rnd)
    # the pocket, deep down, against the cut face
    pk = _E("salt pocket", parent=root, loc=(0.06, -Dd / 2 + 0.06, H * 0.2)); pk.matrix_parent_inverse.identity()
    LK.sph("salt pocket bulge", (0, 0, 0), 0.09, brine_mat(), scale=(1.4, 0.7, 0.8), parent=pk, seg=32, ring=18)
    _key(pk, "scale", [(0.0, Vector((1, 1, 1))), (0.42, Vector((1, 1, 1))), (0.62, Vector((1.35, 1.2, 1.3))), (0.8, Vector((1.7, 1.35, 1.6))), (1.0, Vector((1.8, 1.4, 1.7)))], s)
    caused(s, pk)
    s.glow(Vector((c.x, c.y, H * 0.2)) - fh * 0.35, power=10.0, col=(0.3, 0.75, 1.0), keys=[(0.0, 0.4), (0.45, 0.4), (0.85, 1.0)], r=0.2, name="pocket glow")
    # the crack the water runs down, and the meltwater pipe with its tap at his hand
    LK.box("cutaway crack", (0.02, -Dd / 2 - 0.003, H * 0.62), (0.014, 0.008, H * 0.72), crack_mat(), bev=0.0, parent=root)
    steel = _mat("pipe steel", "#7D858C", rough=0.35, metal=0.8)
    K.cyl("meltwater pipe", (c.x - rt.x * 0.02, c.y - rt.y * 0.02, H + 0.35), 0.018, 0.7, steel, v=16)
    tp = s.hand_point("R", (0.75, 0.45, -0.35), 0.0)
    K.box("tap post", (tp.x, tp.y, (tp.z - 0.08) / 2), (0.026, 0.026, tp.z - 0.08), steel, bev=0.003)
    K.cyl("tap valve body", (tp.x, tp.y, tp.z - 0.06), 0.035, 0.04, steel, v=20)
    tap = K.cyl("tap button", (tp.x, tp.y, tp.z - 0.005), 0.04, 0.025, _mat("tap red", "#C8372D", rough=0.35), v=20)
    s.press(tap, [0.24], side="R", back=1.0, lead=1.0)
    dm = _mat("meltwater bright", "#9FD3EA", rough=0.03)
    drips = []
    for k in range(9):                                      # drops falling down the crack into the pocket
        t = 0.26 + 0.05 * k
        a = Vector((c.x, c.y, H)) + rt * 0.02 - fh * (Dd / 2 + 0.006); b = Vector((c.x, c.y, H * 0.26)) + rt * 0.02 - fh * (Dd / 2 + 0.006)
        d = K.sph(f"melt drip {k}", tuple(a), 0.012, dm, seg=8, ring=6)
        s.appear(d, 0.0, show=False); s.appear(d, t); s.fall(d, a, b, t, t + 0.08); s.appear(d, t + 0.085, show=False); drips.append(d)
    nm = ["cutaway", "frozen ground", "salt", "melt drip", "meltwater pipe", "tap", "room"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", tap), (0.04, "face", "determined"), (0.3, "look", Vector((c.x, c.y, H * 0.5)), 1.0), (0.46, "look", Vector((c.x, c.y, H * 0.2)), 1.0),
           (0.5, "face", "surprised"), (0.62, "step", (0.06, -0.14), 1.0), (0.74, "face", "worried")])
    s.happens("in a frozen cellar Data opens a tap of meltwater over a block of frozen ground cut open like a cake; the water drips down a crack through the ice layers into a glowing pocket of salt water deep inside, and the pocket swells like a balloon",
              drips + _meshes(pk), 0.22, 0.95, moves=[pk] + drips)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """night on a river bank where the frozen ground has been cut away into a tall face, lit red by a work lamp: deep
    in the face the pocket of salt water glows and swells; he works a hand pump on the bank beside him, and with each
    stroke the pocket grows, then cracks shoot up from it through the frozen layers to the surface and chunks pop off"""
    s = D.Shot(globals(), "cutaway_pressure_cracks")
    s.sky("blue_hour", sun_az=150)
    s.hero(u=0.22, height=0.3, face_v=0.46, cam_h=0.8, yaw=30)
    rt, fh, yc = basis(s); s._yc = yc
    rnd = random.Random(41)
    zt = lambda x, y: 0.05 * FX.fbm(x * 0.5, y * 0.5, 13)
    tundra_ground(s, zt, area=(-14, 14, -5, 30), step=0.2, tint="#A8A47E")
    tussocks(1600, (-12, 12, -5, 9), zt, avoid=lambda x, y: math.hypot(x, y) < 0.6, seed=12)
    FX.water(area=(-30, 30, 9.0, 30), z=-0.05, col="#17262B", wave=0.2, name="river water")
    hp = s.hand_point("R", (0.5, 0.95, -0.35), 0.0)
    H = 1.5; W = 1.3; Dd = 0.8
    c = Vector((hp.x, hp.y, 0)) + rt * (W / 2 + 0.2) + fh * 0.9
    root, spans = cutaway(s, c, W, H, Dd, rnd, layers=(("#3E342A", 0.1), ("#5E4E3E", 0.28), ("ice", 0.05), ("#4F4235", 0.3), ("ice", 0.04), ("#47392D", 0.32), ("ice", 0.03), ("#3F3328", 0.3)))
    pk = _E("salt pocket", parent=root, loc=(-0.28, -Dd / 2 + 0.05, H * 0.24)); pk.matrix_parent_inverse.identity()
    LK.sph("salt pocket bulge", (0, 0, 0), 0.14, brine_mat(), scale=(1.5, 0.5, 0.75), parent=pk, seg=32, ring=18)
    strokes = [0.14, 0.26, 0.38, 0.5]
    keys = [(0.0, Vector((1, 1, 1)))]
    for k, t in enumerate(strokes): keys += [(t, Vector((1 + 0.18 * k, 1 + 0.1 * k, 1 + 0.15 * k))), (t + 0.04, Vector((1 + 0.18 * (k + 1), 1 + 0.1 * (k + 1), 1 + 0.15 * (k + 1))))]
    keys += [(1.0, keys[-1][1])]
    _key(pk, "scale", keys, s); caused(s, pk)
    s.glow(Vector((c.x, c.y, H * 0.24)) - fh * 0.7 - rt * 0.28, power=40.0, col=(0.3, 0.75, 1.0), keys=[(0.0, 0.4), (0.5, 1.0), (1.0, 1.0)], r=0.3, name="pocket glow")
    s.glow(Vector((c.x, c.y, H + 0.6)) - fh * 1.6 - rt * 0.6, power=500.0, col=(1.0, 0.35, 0.2), r=0.3, name="work lamp red")
    # cracks: dark seams that grow up from the pocket to the surface
    cm = crack_mat()
    cracks = []
    for k, (x0, lean) in enumerate(((-0.3, 0.08), (-0.18, -0.12), (-0.42, 0.18), (-0.08, -0.2))):
        cr = _E(f"pressure crack {k}", parent=root, loc=(x0, -Dd / 2 - 0.004, H * 0.24)); cr.matrix_parent_inverse.identity(); cr.rotation_euler = (0, lean, 0)
        L = H * 0.78
        for j in range(6):                                          # a jagged seam: short segments, each kinked
            LK.box(f"pressure crack seg {k} {j}", (0.02 * ((-1) ** j), 0, L * (j + 0.5) / 6), (0.02, 0.01, L / 6 + 0.01), cm, bev=0.0, parent=cr)
        t0 = 0.56 + 0.04 * k
        _key(cr, "scale", [(0.0, Vector((1, 1, 0.001))), (t0, Vector((1, 1, 0.001))), (t0 + 0.14, Vector((1, 1, 1))), (1.0, Vector((1, 1, 1)))], s)
        caused(s, cr); cracks.append(cr)
    # the surface pops where the cracks reach it
    top = Vector((c.x, c.y, H + 0.04)) - fh * (Dd / 2 - 0.1)
    for k, t in enumerate((0.72, 0.76, 0.8)):
        p = top + rt * (-0.45 + 0.15 * k)
        s.debris(p, 5, t, soil_mat("#4A3D30"), speed=1.2, size=(0.03, 0.07), seed=50 + k, up=1.4, ground_z=0.0)
        s.dust(p, t, w=0.5, h=0.6, dur=1.0, col=(0.4, 0.35, 0.3), dens=2.0, seed=60 + k)
    s.shake(0.72, amp=0.015, dur=0.5)
    # the hand pump on the bank, its hose into the cut face
    steel = _mat("pump steel", "#9BA3A8", rough=0.35, metal=0.8)
    hp = s.hand_point("R", (0.75, 0.45, -0.4), 0.0)
    K.box("pump base", (hp.x, hp.y, 0.03), (0.16, 0.12, 0.06), _mat("pump green", "#2F6B3E", rough=0.5), bev=0.01)
    K.cyl("pump barrel", (hp.x, hp.y, (hp.z - 0.14) / 2 + 0.06), 0.028, hp.z - 0.2, steel, v=16)
    handle = K.cyl("pump handle grip", (hp.x, hp.y, hp.z - 0.005), 0.045, 0.03, _mat("grip black", "#1E1E1E", rough=0.5), v=16)
    rod = K.cyl("pump handle rod", (hp.x, hp.y, hp.z - 0.09), 0.008, 0.16, steel, v=10); _P(rod, handle); rod.location = (0, 0, -0.085)
    s.press(handle, strokes, side="R", depth=0.06, lift=0.09, back=1.0)
    hose = Vector((hp.x, hp.y, 0.05)); ht = Vector((c.x, c.y, H * 0.2)) - fh * (Dd / 2) - rt * 0.4
    hc = (hose + ht) / 2; hl = (ht - hose).length
    ho = K.cyl("pump hose", tuple(hc), 0.012, hl, _mat("hose black", "#202020", rough=0.6), v=10)
    dv = (ht - hose).normalized(); ho.rotation_euler = dv.to_track_quat('Z', 'Y').to_euler()
    nm = ["cutaway", "frozen ground", "salt", "pressure crack", "pump", "meadow ground", "ground", "river water", "debris", "hose"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", Vector((c.x, c.y, H * 0.2))), (0.04, "face", "determined"), (0.56, "look", Vector((c.x, c.y, H * 0.7)), 1.0), (0.6, "face", "surprised"),
           (0.74, "face", "alarmed"), (0.78, "turn", 52, 1.0)])
    s.happens("on a river bank at night, beside a tall face of frozen ground cut open in layers, Data works a hand pump; with each stroke the glowing pocket of salt water deep in the face swells, then cracks shoot up from it through the frozen layers and chunks pop off the surface",
              _meshes(pk) + [x for cr in cracks for x in _meshes(cr)], 0.12, 0.9, moves=[pk] + cracks)
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """open tundra under a low grey sky: a grassy hill of tundra stands close in front of him, already swollen, steam
    leaking from its top. It heaves, and blows apart: a white flash, frozen blocks of soil and ice thrown high past
    him, a column of dirt and steam towering over the frame; when it thins there is a deep raw crater where the hill
    was, and the blast has thrown him off his feet"""
    s = D.Shot(globals(), "tundra_mound_blast")
    s.sky("overcast", sun_az=-120)
    s.hero(u=0.22, height=0.25, face_v=0.42, cam_h=1.0, yaw=28)
    rt, fh, yc = basis(s)
    R = 3.2; Cc = rt * 2.2 + fh * 7.5; Cc.z = 0.0
    z = crater_z(Cc, R, 4.0, lip=0.45)
    tundra_ground(s, z, area=(-10, 18, -4, 22), step=0.08, tint="#B4AE88")
    tundra_ground(s, lambda x, y: 0.05 * FX.fbm(x * 0.4, y * 0.4, 3) - 0.02, area=(-60, 60, 21.9, 90), step=0.8, tint="#B4AE88")
    avoid = lambda x, y: math.hypot(x, y) < 0.8 or math.hypot(x - Cc.x, y - Cc.y) < R * 1.15
    FX.rocks(n=30, area=(-8, 14, -1, 20), zfn=z, size=(0.06, 0.28), seed=17, avoid=avoid, tint="#6D665C")
    tussocks(3000, (-12, 16, -6, 22), z, avoid=avoid, seed=6)
    hide = FX.ph_mat("brown_mud", scale=0.8, tint="#8A7A66", name="tent hide", bump=0.6)
    for k, (u, dd) in enumerate(((0.06, 34.0), (0.13, 36.0))):
        q = s.at(u, dd); q.z = 0.0
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=1.6, radius2=0.08, depth=3.0, location=(q.x, q.y, 1.5))
        tn = bpy.context.active_object; tn.name = f"herders tent {k}"; tn.data.materials.append(hide)
    # the hill over the gas: a dome of tundra, sedge on top, that heaves and is gone
    mound = _E("tundra mound", loc=(Cc.x, Cc.y, 0.0))
    LK.sph("tundra mound body", (0, 0, 0), R * 1.1, moss_mat(), scale=(1.0, 1.0, 0.5), parent=mound, seg=64, ring=32)
    tz = lambda x, y: math.sqrt(max(0.0, 1.0 - (x * x + y * y) / (R * 1.1) ** 2)) * R * 0.55 - 0.03
    top = tussocks(140, (-R, R, -R, R), tz, avoid=lambda x, y: math.hypot(x, y) > R * 0.95, seed=7, name="mound sedge")
    _P(top, mound)
    _key(mound, "scale", [(0.0, Vector((0.95, 0.95, 0.9))), (0.08, Vector((0.95, 0.95, 0.9))), (0.3, Vector((1.0, 1.0, 1.05))),
                          (0.44, Vector((1.02, 1.02, 1.12))), (0.5, Vector((1.06, 1.06, 1.3)))], s)
    caused(s, mound)
    FX.steam(base=tuple(Cc + Vector((0, 0, R * 0.5))), w=1.2, h=4.0, dens=4.0, seed=3, name="mound vent steam",
             keys=[(s.T(0.0), 0.2), (s.T(0.3), 0.7), (s.T(0.5), 1.0)])
    TB = 0.52
    s.appear(mound, TB, show=False); s.appear(top, TB, show=False)
    core = Vector((Cc.x, Cc.y, 1.0))
    s.flash(core, TB, power=6000.0, col=(1.0, 0.85, 0.6), dur=0.45, r=1.4)
    blocks = s.debris(core, 34, TB, soil_mat("#7A6650"), speed=11.0, size=(0.18, 0.6), seed=71, up=2.2, spread=0.9, ground_z=0.0)
    blocks += s.debris(core, 16, TB + 0.005, ice_mat(), speed=9.0, size=(0.15, 0.4), seed=72, up=2.4, spread=0.8, ground_z=0.0)
    blocks += s.debris(core, 40, TB + 0.01, soil_mat("#5E4E3E"), speed=6.0, size=(0.05, 0.14), seed=73, up=1.8, spread=1.2, ground_z=0.0)
    for k, (dz, w, h) in enumerate(((0.0, 6.0, 14.0), (3.0, 5.0, 18.0), (0.0, 9.0, 4.0))):
        s.dust(core + Vector((0, 0, dz)), TB + 0.01 * k, w=w, h=h, dur=3.0, col=(0.55, 0.5, 0.44), dens=1.8, seed=80 + k)
    FX.steam(base=tuple(Cc + Vector((0, 0, -3.0))), w=4.0, h=12.0, dens=3.0, seed=5, name="crater steam",
             keys=[(s.T(0.0), 0.0), (s.T(TB + 0.1), 0.0), (s.T(TB + 0.3), 1.0)])
    s.shake(TB, amp=0.06, dur=1.1)
    hop(s, [(0.0, 0.0), (TB + 0.02, 0.0), (TB + 0.07, 0.22), (TB + 0.12, 0.25), (TB + 0.19, 0.0), (TB + 0.23, 0.03), (TB + 0.26, 0.0)])
    nm = ["debris", "meadow ground", "ground", "rock", "tundra mound", "mound sedge", "sedge tussocks", "crater steam", "mound vent steam", "herders tent"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", mound), (0.04, "face", "worried"), (0.3, "face", "surprised"), (TB + 0.01, "whoa"), (TB + 0.02, "face", "alarmed"),
           (TB + 0.3, "look", Cc + Vector((0, 0, -1.0)), 1.0), (TB + 0.34, "face", "worried")])
    s.happens("on open tundra a grassy hill in front of Data, swollen and leaking steam, blows apart in a white flash: frozen blocks fly high past him, a column of dirt and steam towers over him and leaves a deep raw crater where the hill was; the blast throws him off his feet",
              _meshes(mound) + [x for o in blocks for x in _meshes(o)], 0.05, 0.9, moves=[mound] + blocks)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
