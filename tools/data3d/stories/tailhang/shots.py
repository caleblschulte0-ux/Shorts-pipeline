"""the skydiver who hung from the plane's tail (Tully, Queensland, September 2025): a daily-pipeline short staged with
store/director.py. Five beats, five different PICTURES (operator, 2026-12-02: a gag is good once, maybe twice): he
hangs under the tail by an orange chute; at the jump door the handle catches and the tail slams in; seen wide the
plane tips up and thirteen jumpers pour out past him; close up he cuts eleven lines with a small hook knife; on the
grass strip his canopy settles, the plane lands, and he holds up the knife. Data is the skydiver."""
import math, random
import bpy
from mathutils import Vector, Euler, Matrix
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent is not None: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _put(root, loc=(0, 0, 0), yaw=0.0, scale=1.0, parent=None):
    if parent is not None: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw)); root.scale = (scale,) * 3 if not isinstance(scale, tuple) else scale
    bpy.context.view_layer.update(); return root


def _mesh(name, verts, faces, m, parent=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update(); me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if parent is not None: o.parent = parent
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return o


def _slab(name, root_pts, tip_pts, th0, th1, m, parent):
    """a wing or a fin: a tapered slab from a root outline (leading, trailing) to a tip outline"""
    (a, b), (c, d) = [Vector(p) for p in root_pts], [Vector(p) for p in tip_pts]
    n = (b - a).cross(c - a).normalized()
    vs = [a + n * th0 / 2, b + n * th0 / 2, d + n * th1 / 2, c + n * th1 / 2, a - n * th0 / 2, b - n * th0 / 2, d - n * th1 / 2, c - n * th1 / 2]
    o = _mesh(name, vs, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], m, parent)
    md = o.modifiers.new("bevel", "BEVEL"); md.width = min(th1 * 0.45, 0.03); md.segments = 3
    for p in o.data.polygons: p.use_smooth = True
    return o


def _board(name, lines, w=0.9, h=0.42, sizes=None, col="#F6F4EC", ink="#0C0C0C", th=0.02):
    root = _E(name)
    K.box(name + " card", (0, 0, 0), (w, th, h), _mat(f"card {col}", col, rough=0.6), bev=0.006, parent=root)
    im = _mat(f"board ink {ink}", ink, rough=0.6); n = len(lines)
    sizes = sizes or [h / n * 0.7] * n; z = sum(sizes) * 1.25 / 2
    for wd, sz in zip(lines, sizes):
        z -= sz * 1.25 / 2; K.text(f"{name} {wd}", wd, (0, -th / 2 - 0.004, z), sz, (RAD(90), 0, 0), im, extrude=0.003, parent=root); z -= sz * 1.25 / 2
    return root


ORANGE = lambda k=0: _mat(f"chute orange {k}", ("#F26A12", "#D9530A", "#FF8126")[k % 3], rough=0.75)
LINE = lambda: _mat("chute line", "#F3F1EA", rough=0.6)
STEEL = lambda: _mat("brushed steel", "#AEB4BA", rough=0.3, metal=1.0)
DARK = lambda: _mat("dark trim", "#15171B", rough=0.6)

L_, W_, H_ = 5.2, 0.4, 0.48                                  # the jump plane: length, half width, half height
ZT = 0.26                                                    # the tail's height over the centre line
STAB = Vector((L_ / 2 - 0.38, -0.62, ZT + 0.03))             # the middle of the LEFT tailplane (the side the lens sees)
DOOR = Vector((0.38, -W_ - 0.05, -0.43))                     # just outside the jump door's sill
FLAP = Vector((0.1, -0.62, H_ + 0.02))                       # the wing flap's edge over the door


def plane(name="jump plane", wrap_dent=False):
    """a single-engine high-wing jump plane, nose along -X, up +Z, its LEFT side (the jump door) at -Y. White with a
    yellow stripe: nobody's livery. Returns dict(root, prop)."""
    root = _E(name); white = _mat("plane white paint", "#ECEEF0", rough=0.33); yel = _mat("plane yellow", "#E8B21A", rough=0.4)
    glass = _mat("plane glass", "#0C1218", rough=0.12); grey = _mat("plane grey", "#9AA0A6", rough=0.4); dk = DARK(); st = STEEL()
    N, SEG = 36, 24; vs = []; faces = []
    def prof(u):
        if u < 0.12: k = u / 0.12; return 0.42 + 0.58 * math.sin(k * math.pi / 2), -0.06 * (1 - k)
        if u < 0.52: return 1.0, 0.0
        k = (u - 0.52) / 0.48; return 1 - 0.8 * k ** 1.15, 0.36 * H_ * k ** 1.3
    for i in range(N + 1):
        u = i / N; f, zc = prof(u); x = -L_ / 2 + u * L_
        for j in range(SEG):
            a = 2 * math.pi * j / SEG; vs.append((x, W_ * f * math.cos(a), zc + H_ * f * math.sin(a)))
    for i in range(N):
        for j in range(SEG):
            a, b = i * SEG + j, i * SEG + (j + 1) % SEG; faces.append((a, a + SEG, b + SEG, b))
    faces.append(tuple(range(SEG))); faces.append(tuple(N * SEG + j for j in range(SEG))[::-1])
    _mesh(name + " fuselage", vs, faces, white, root, smooth=True)
    K.box(name + " stripe", (-0.3, -W_ * 0.985, -0.1), (3.4, 0.03, 0.09), yel, bev=0.004, parent=root)
    x = -1.75
    while x < -0.15: K.box(name + " window", (x, -W_ * 0.975, 0.16), (0.3, 0.04, 0.24), glass, bev=0.03, parent=root); x += 0.42
    ws = K.box(name + " windscreen", (-L_ / 2 + 0.78, 0, 0.27), (0.4, 0.62, 0.3), glass, bev=0.05, parent=root); ws.rotation_euler = (0, RAD(-38), 0)
    K.box(name + " cowl vent", (-L_ / 2 + 0.3, -W_ * 0.62, -0.05), (0.3, 0.04, 0.1), dk, bev=0.01, parent=root)
    # the jump door: a tall dark opening aft of the wing, its roll-up door open, a step under it
    K.box(name + " doorway", (0.38, -W_ * 0.96, -0.0), (0.62, 0.06, 0.8), _mat("cabin dark", "#0E1013", rough=0.9), bev=0.02, parent=root)
    K.box(name + " door frame top", (0.38, -W_ * 0.99, 0.42), (0.7, 0.05, 0.05), grey, bev=0.01, parent=root)
    for sx in (-1, 1): K.box(name + " door frame side", (0.38 + sx * 0.33, -W_ * 0.99, 0.0), (0.05, 0.05, 0.86), grey, bev=0.01, parent=root)
    K.box(name + " door step", (0.38, -W_ - 0.07, -0.45), (0.6, 0.16, 0.03), st, bev=0.006, parent=root)
    K.capsule(name + " door rail", (0.08, -W_ - 0.03, 0.3), (0.68, -W_ - 0.03, 0.3), 0.014, st, parent=root, seg=8)
    # the high wing, its struts and the flap over the door
    for sg in (-1, 1):
        _slab(f"{name} wing {sg}", [(-0.95, sg * 0.05, H_ + 0.04), (-0.05, sg * 0.05, H_ + 0.04)], [(-0.8, sg * 3.3, H_ + 0.16), (-0.2, sg * 3.3, H_ + 0.16)], 0.13, 0.06, white, root)
        K.box(f"{name} wing tip {sg}", (-0.5, sg * 3.3, H_ + 0.16), (0.62, 0.06, 0.07), yel, bev=0.02, parent=root)
        K.capsule(f"{name} strut {sg}", (-0.5, sg * W_ * 0.9, -0.3), (-0.5, sg * 1.7, H_ + 0.05), 0.03, white, parent=root, seg=10)
        fl = K.box(f"{name} flap {sg}", (0.04, sg * 0.95, H_ + 0.02), (0.22, 1.3, 0.035), grey, bev=0.008, parent=root); fl.rotation_euler = (0, RAD(16), 0)
    # fixed gear and the cargo pod under the belly
    K.box(name + " pod", (-0.5, 0, -H_ - 0.06), (2.2, 0.5, 0.2), white, bev=0.08, parent=root)
    for sg in (-1, 1):
        K.capsule(f"{name} gear leg {sg}", (-0.3, sg * 0.3, -0.45), (-0.3, sg * 0.8, -0.82), 0.035, st, parent=root, seg=10)
        K.cyl(f"{name} wheel {sg}", (-0.3, sg * 0.82, -0.82), 0.16, 0.1, dk, rot=(RAD(90), 0, 0), parent=root, v=20)
    K.capsule(name + " nose leg", (-1.9, 0, -0.4), (-1.9, 0, -0.84), 0.03, st, parent=root, seg=10); K.cyl(name + " nose wheel", (-1.9, 0, -0.84), 0.13, 0.08, dk, rot=(RAD(90), 0, 0), parent=root, v=20)
    # the propeller: a spinner and three blades on a hub that turns
    hub = _E(name + " prop", root, (-L_ / 2 - 0.02, 0, -0.03)); K.sph(name + " spinner", (0, 0, 0), 0.13, st, scale=(1.5, 1, 1), parent=hub, seg=16, ring=10)
    for k in range(3):
        b = K.box(f"{name} blade {k}", (0, 0, 0.5), (0.03, 0.13, 0.9), dk, bev=0.01, parent=hub); pv = _E(f"{name} blade pivot {k}", hub); b.parent = pv; pv.rotation_euler = (RAD(120 * k), 0, 0)
    # the tail: a fin, a rudder stripe and the two tailplanes
    xt = L_ / 2
    _slab(name + " fin", [(xt - 1.05, 0, ZT - 0.05), (xt - 0.03, 0, ZT - 0.05)], [(xt - 0.4, 0, ZT + 1.05), (xt + 0.08, 0, ZT + 1.05)], 0.09, 0.05, white, root)
    fs = K.box(name + " fin stripe", (xt - 0.25, 0, ZT + 0.62), (0.5, 0.1, 0.1), yel, bev=0.01, parent=root); fs.rotation_euler = (0, RAD(-50), 0)
    for sg in (-1, 1):
        dent = wrap_dent and sg < 0
        _slab(f"{name} tailplane {sg}", [(xt - 0.78, 0, ZT + 0.02), (xt - 0.04, 0, ZT + 0.02)], [(xt - 0.58, sg * 1.2, ZT + (0.04 if not dent else -0.1)), (xt - 0.1, sg * 1.2, ZT + (0.04 if not dent else -0.14))], 0.075, 0.04, white, root)
    return dict(root=root, prop=hub)


def _spin(s, hub, rps=9.0):
    hub.rotation_mode = 'XYZ'
    for f in (1, s.NF): hub.rotation_euler = (2 * math.pi * rps * (f - 1) / D.FPS, 0, 0); hub.keyframe_insert("rotation_euler", frame=f)
    for fc in D.FX._fcurves(hub.animation_data.action) if hasattr(D, "FX") else FX._fcurves(hub.animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'


def _stand(pl, anchor, P, yaw=0.0, pitch=0.0, scale=1.0):
    """put the plane so that its local point `anchor` is at the world point P"""
    r = pl["root"]; r.rotation_mode = 'XYZ'; r.rotation_euler = (0, RAD(pitch), RAD(yaw)); r.scale = (scale,) * 3; r.location = (0, 0, 0)
    bpy.context.view_layer.update(); r.location = Vector(P) - r.matrix_world @ Vector(anchor); bpy.context.view_layer.update(); return r


def _cloth_mats():
    return [ORANGE(0), ORANGE(1), ORANGE(2), _mat("chute seam", "#8A3206", rough=0.8)]


def wrap(name="reserve on the tail", rnd=None, tail=1.0):
    """the orange spare chute wrapped round the tailplane: ONE sheet of nylon in gores, folded over the leading edge,
    lying on top of and under the tailplane, its two loose ends streaming aft (+X) and rippling. Origin at the middle
    of the tailplane; it lies along Y. Returns (root, [])."""
    rnd = rnd or random.Random(4); root = _E(name)
    path = [(0.36 + 0.95 * tail, 0.16), (0.36 + 0.54 * tail, 0.1), (0.36, 0.075), (-0.2, 0.08), (-0.42, 0.06), (-0.47, 0.0), (-0.42, -0.06), (-0.2, -0.075), (0.36, -0.07), (0.36 + 0.44 * tail, -0.16), (0.36 + 0.8 * tail, -0.3)]
    seg = [0.0]
    for a, b in zip(path, path[1:]): seg.append(seg[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    def at(u):
        d = u * seg[-1]
        for i in range(len(path) - 1):
            if d <= seg[i + 1] or i == len(path) - 2:
                k = (d - seg[i]) / max(1e-6, seg[i + 1] - seg[i]); return path[i][0] + (path[i + 1][0] - path[i][0]) * k, path[i][1] + (path[i + 1][1] - path[i][1]) * k
    NU, NV = 56, 27; vs = []; wts = []
    for i in range(NU + 1):
        x, z = at(i / NU); w = max(0.0, (x - 0.36) / (0.95 * tail)) if x > 0.36 else 0.0
        for j in range(NV + 1):
            v = j / NV; y = (-0.56 + 1.12 * v) * (1 - 0.45 * w) + 0.02 * math.sin(i * 0.9 + j)
            sc = 0.02 * abs(math.sin(v * math.pi * 9)) * (1 + 2 * w)             # each gore billows a little between its seams
            vs.append((x, y, z + (sc if z >= 0 else -sc) + 0.012 * math.sin(i * 1.7) * math.cos(j * 1.3))); wts.append(w)
    faces = []; mi = []
    for i in range(NU):
        for j in range(NV):
            a = i * (NV + 1) + j; faces.append((a, a + 1, a + NV + 2, a + NV + 1)); mi.append(3 if j % 3 == 0 and j else (j // 3) % 3)
    me = bpy.data.meshes.new(name + " cloth"); me.from_pydata(vs, [], faces); me.update()
    for m in _cloth_mats(): me.materials.append(m)
    for pl_, k in zip(me.polygons, mi): pl_.material_index = k; pl_.use_smooth = True
    o = bpy.data.objects.new(name + " cloth", me); bpy.context.collection.objects.link(o); o.parent = root
    vg = o.vertex_groups.new(name="tail")
    for i, w in enumerate(wts):
        if w > 0: vg.add([i], min(1.0, w * 1.4), 'REPLACE')
    tx = bpy.data.textures.new(name + " wrinkle", 'CLOUDS'); tx.noise_scale = 0.09
    dm = o.modifiers.new("wrinkle", "DISPLACE"); dm.texture = tx; dm.strength = 0.05; dm.mid_level = 0.5
    for k, (h, wd, sp) in enumerate(((0.11, 0.55, 2.2), (0.05, 0.23, 3.4))):
        wm = o.modifiers.new(f"ripple {k}", "WAVE"); wm.use_x = True; wm.use_y = bool(k); wm.use_cyclic = True; wm.height = h; wm.width = wd; wm.narrowness = 2.2 / wd; wm.speed = sp / D.FPS; wm.vertex_group = "tail"; wm.time_offset = -40 * (k + 1)
    sd = o.modifiers.new("thick", "SOLIDIFY"); sd.thickness = 0.012
    return root, []


def dome(name="spare chute", r=0.46):
    """a round parachute canopy, open: a scalloped dome of orange gores with a vent at the top; origin at its mouth's
    centre, the crown at +Z"""
    root = _E(name); SEG, RNG = 28, 10; vs = []; faces = []; mi = []
    for i in range(RNG + 1):
        a = (i / RNG) * math.pi * 0.47 + 0.06
        for j in range(SEG):
            b = 2 * math.pi * j / SEG; rr = r * math.cos(a - 0.06) * (1 - 0.06 * (1 - i / RNG) * (j % 2)); vs.append((rr * math.cos(b), rr * math.sin(b), r * 0.8 * math.sin(a - 0.06)))
    for i in range(RNG):
        for j in range(SEG):
            a, b = i * SEG + j, i * SEG + (j + 1) % SEG; faces.append((a, b, b + SEG, a + SEG)); mi.append((j // 2) % 3)
    me = bpy.data.meshes.new(name + " canopy"); me.from_pydata(vs, [], faces); me.update()
    for m in _cloth_mats(): me.materials.append(m)
    for pl_, k in zip(me.polygons, mi): pl_.material_index = k; pl_.use_smooth = True
    o = bpy.data.objects.new(name + " canopy", me); bpy.context.collection.objects.link(o); o.parent = root
    sd = o.modifiers.new("thick", "SOLIDIFY"); sd.thickness = 0.012
    return root


def _flutter(s, pivots, amp=16.0, seed=0):
    for k, pv in enumerate(pivots):
        for f in range(1, s.NF + 1, 2):
            t = (f - 1) / D.FPS; pv.rotation_euler = (RAD(5 * math.sin(t * 9 + k)), RAD(amp * math.sin(t * 12 - k * 0.9 + seed) + 3), RAD(amp * 0.4 * math.sin(t * 8 - k * 1.3)))
            pv.keyframe_insert("rotation_euler", frame=f)


def line(name, top, bottom, parent=None, r=0.006, col=None):
    """one parachute line from `top` to `bottom` (world points): a pivot at the top, so a cut line swings away from it"""
    pv = _E(name + " pivot"); K.capsule(name, (0, 0, 0), tuple(Vector(bottom) - Vector(top)), r, LINE() if col is None else _mat(f"line {col}", col, rough=0.6), parent=pv, seg=6)
    pv.location = tuple(top); pv.rotation_mode = 'XYZ'
    if parent is not None: pv.parent = parent
    return pv


def _deck_mat():
    """a sea of cloud seen from above: white tops, blue-grey shadow between, and through the gaps the land three
    miles down, dark and blue with distance. One procedural surface, no grid anywhere (the full render read a
    patchwork of fields as a tiled FLOOR under his feet: judge, 2026-12-02)"""
    m = bpy.data.materials.get("cloud sea")
    if m: return m
    m = bpy.data.materials.new("cloud sea"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes.new; L = nt.links.new
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = N("ShaderNodeOutputMaterial"); tc = N("ShaderNodeTexCoord")
    nz = N("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.006; nz.inputs["Detail"].default_value = 9; nz.inputs["Roughness"].default_value = 0.62
    L(tc.outputs["Object"], nz.inputs["Vector"])
    cr = N("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.44; e[0].color = (0.16, 0.25, 0.33, 1); e[1].position = 0.6; e[1].color = (0.97, 0.98, 1.0, 1)
    mid = e.new(0.5); mid.color = (0.62, 0.7, 0.8, 1)
    L(nz.outputs["Fac"], cr.inputs["Fac"])
    bs = N("ShaderNodeBsdfDiffuse"); L(cr.outputs["Color"], bs.inputs["Color"])
    em = N("ShaderNodeEmission"); em.inputs["Strength"].default_value = 0.35; L(cr.outputs["Color"], em.inputs["Color"])
    ad = N("ShaderNodeAddShader"); L(bs.outputs[0], ad.inputs[0]); L(em.outputs[0], ad.inputs[1])
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; L(nz.outputs["Fac"], bp.inputs["Height"]); L(bp.outputs["Normal"], bs.inputs["Normal"])
    L(ad.outputs[0], out.inputs["Surface"])
    return m


def _clouds(s, seed=1, n=26, z=(-46.0, -30.0), drift=10.0, near=22.0, under=0):
    """the drop under him: a sea of cloud far below with the land showing dark and blue through its gaps, big
    cloud heads standing up out of it, all sliding past (+X: the plane flies toward frame left). Nothing within a
    hundred metres of him: he hangs in open air"""
    rnd = random.Random(seed); root = _E("far below"); m = _mat("cloud white", "#FBFCFD", rough=1.0, emit=0.22)
    Z0 = -160.0
    bpy.ops.mesh.primitive_plane_add(size=60000.0, location=(0, 25000, Z0)); dk = bpy.context.active_object; dk.name = "cloud sea"
    dk.data.materials.append(_deck_mat()); dk.parent = root
    for k in range(n):                                       # cloud heads standing up out of the deck, big and far
        cx, cy = rnd.uniform(-900, 900), rnd.uniform(250, 2400); sc = rnd.uniform(28, 70)
        for j in range(8):
            K.sph(f"cloud {k} {j}", (cx + rnd.uniform(-1.6, 1.6) * sc, cy + rnd.uniform(-1.0, 1.0) * sc, Z0 + rnd.uniform(0.0, 0.5) * sc), sc * rnd.uniform(0.45, 0.9), m, scale=(1.3, 1.1, 0.55), parent=root, seg=16, ring=10)
    for k in range(under):                                   # smaller heads right under him: a lens looking down sees texture, not a sheet
        cx, cy = rnd.uniform(-260, 260), rnd.uniform(40, 320); sc = rnd.uniform(9, 22)
        for j in range(6):
            K.sph(f"under cloud {k} {j}", (cx + rnd.uniform(-1.4, 1.4) * sc, cy + rnd.uniform(-1.0, 1.0) * sc, Z0 + rnd.uniform(0.0, 0.5) * sc), sc * rnd.uniform(0.45, 0.9), m, scale=(1.3, 1.1, 0.55), parent=root, seg=14, ring=8)
    for c in root.children: c.visible_shadow = False
    s.move(root, [(0.0, (0, 0, 0), None), (1.0, (drift * 4, 0, 0), None)], ease=False)
    _far(s)
    return root


def _far(s):
    """the lens sees all the way to the cloud sea's horizon (a short clip let the sky's own grey ground show through)"""
    for o in bpy.data.objects:
        if o.type == 'CAMERA': o.data.clip_end = 80000.0


def _wear(s, o, bone="chest"):
    """o rides one of his bones from where it now stands"""
    d = s.data; bpy.context.view_layer.update(); mw = o.matrix_world.copy()
    o.parent = d.arm; o.parent_type = 'BONE'; o.parent_bone = bone; bpy.context.view_layer.update(); o.matrix_world = mw; bpy.context.view_layer.update()
    return o


def rig(s, handle=True):
    """his skydiving rig: a navy container on his back, two shoulder straps and a chest strap, the red spare handle on
    his chest. Rides his chest. Returns dict(root, handle, shoulders=(L, R world points))"""
    d = s.data; s.sc.frame_set(1); bpy.context.view_layer.update(); M = d.arm.matrix_world
    c = d.pb["chest"]; a, b = M @ c.head, M @ c.tail; mid = (a + b) / 2
    fw = Vector(d.forward()); fw = Vector((fw[0], fw[1], 0)).normalized(); yaw = math.degrees(math.atan2(fw.x, -fw.y))
    shL, shR = M @ d.pb["arm.L"].head, M @ d.pb["arm.R"].head; half = (shL - shR).length / 2
    navy = _mat("rig navy", "#1B2B52", rough=0.7); strap = _mat("rig strap", "#101827", rough=0.8); red = _mat("handle red", "#E0201A", rough=0.4)
    root = _E("skydiving rig")
    K.box("rig container", (0, 0.105, 0.0), (half * 1.7, 0.09, 0.27), navy, bev=0.035, parent=root)
    K.box("rig flap", (0, 0.152, 0.05), (half * 1.2, 0.012, 0.1), _mat("rig flap", "#27407A", rough=0.6), bev=0.006, parent=root)
    for sx in (-1, 1): K.box("rig shoulder strap", (sx * half * 0.6, -0.085, 0.02), (0.028, 0.014, 0.24), strap, bev=0.005, parent=root)
    K.box("rig chest strap", (0, -0.09, 0.03), (half * 1.3, 0.014, 0.026), strap, bev=0.005, parent=root)
    hd = _E("reserve handle", root, (-half * 0.62, -0.105, -0.02))
    if handle:
        for k in range(8): a0, a1 = RAD(45 * k), RAD(45 * k + 45); K.capsule("handle ring", (0.042 * math.cos(a0), 0, 0.042 * math.sin(a0)), (0.042 * math.cos(a1), 0, 0.042 * math.sin(a1)), 0.012, red, parent=hd, seg=6)
    _put(root, tuple(mid), yaw); _wear(s, root)
    return dict(root=root, handle=hd, shL=shL.copy(), shR=shR.copy())


def harness(top_pts, shL, shR, parent=None, conf=None, cols=None, r=0.006):
    """the lines from the chute down to him: every line meets at a link over his shoulders, two risers go from it
    to his shoulders. Returns (pivots, confluence point)"""
    if conf is None:
        mid = (Vector(shL) + Vector(shR)) / 2; c = sum((Vector(p) for p in top_pts), Vector()) / len(top_pts); d = c - mid; d.z = 0; d = d.normalized() if d.length > 1e-6 else Vector((-1, 0, 0))
        conf = mid + d * 0.24 + Vector((0, -0.05, 0.16))
    conf = Vector(conf)
    out = [line(f"line {k}", p, conf, parent, r=r, col=cols[k % len(cols)] if cols else None) for k, p in enumerate(top_pts)]
    root = _E("risers", parent)
    for nm, sh in (("L", shL), ("R", shR)): K.capsule(f"riser {nm}", tuple(conf), tuple(Vector(sh) + Vector((0, 0, 0.02))), 0.012, _mat("riser webbing", "#E8D9A8", rough=0.7), parent=root, seg=8)
    K.sph("riser link", tuple(conf), 0.022, STEEL(), parent=root, seg=10, ring=6)
    return out, conf, root


def jumper(name, suit, helmet="#1A1C20"):
    """another skydiver in free fall, belly down, arms and legs spread: origin at the belly, head toward -X"""
    root = _E(name); su = _mat(f"suit {suit}", suit, rough=0.7); hm = _mat(f"helmet {helmet}", helmet, rough=0.3); pk = _mat("rig navy", "#1B2B52", rough=0.7)
    K.box(name + " body", (0, 0, 0), (0.3, 0.2, 0.11), su, bev=0.04, parent=root); K.box(name + " pack", (0.02, 0, 0.08), (0.22, 0.16, 0.07), pk, bev=0.03, parent=root)
    K.sph(name + " helmet", (-0.22, 0, 0.03), 0.085, hm, parent=root, seg=14, ring=8); K.box(name + " visor", (-0.28, 0, 0.0), (0.05, 0.11, 0.05), _mat("visor", "#8FD3F2", rough=0.15), bev=0.015, parent=root)
    for sy in (-1, 1):
        K.capsule(name + " arm", (-0.1, sy * 0.1, 0.0), (-0.24, sy * 0.3, 0.05), 0.035, su, parent=root, seg=8)
        K.capsule(name + " leg", (0.14, sy * 0.07, 0.0), (0.4, sy * 0.2, 0.08), 0.045, su, parent=root, seg=8)
        K.sph(name + " boot", (0.42, sy * 0.21, 0.09), 0.05, DARK(), parent=root, seg=10, ring=6)
    return root


def knife(name="hook knife", sc=1.0):
    """a hook knife: an orange handle with a finger hole, a steel hook with the blade inside its throat. Origin at the
    handle's middle; the hook is at +Z, its mouth toward -X."""
    root = _E(name); og = _mat("knife orange", "#FF6A00", rough=0.45); st = STEEL()
    K.box(name + " handle", (0, 0, 0), (0.03, 0.014, 0.085), og, bev=0.006, parent=root)
    for k in range(10): a0, a1 = RAD(36 * k), RAD(36 * k + 36); K.capsule(name + " finger ring", (0.022 * math.cos(a0), 0, -0.062 + 0.022 * math.sin(a0)), (0.022 * math.cos(a1), 0, -0.062 + 0.022 * math.sin(a1)), 0.007, og, parent=root, seg=6)
    vs = []; fs = []; n = 12; cx, cz = -0.036, 0.062                    # a hooked steel blade, wide at the handle, tapering to a point
    for i in range(n + 1):
        u = i / n; a = RAD(-28 + 236 * u); ro = 0.062; ri = ro - 0.034 * (1 - u) ** 0.8 - 0.002
        for y in (-0.004, 0.004): vs += [(cx + ro * math.cos(a), y, cz + ro * math.sin(a)), (cx + ri * math.cos(a), y, cz + ri * math.sin(a))]
    for i in range(n):
        k = i * 4; fs += [(k, k + 4, k + 5, k + 1), (k + 2, k + 3, k + 7, k + 6), (k, k + 2, k + 6, k + 4), (k + 1, k + 5, k + 7, k + 3)]
    fs += [(0, 1, 3, 2)]
    _mesh(name + " blade", vs, fs, _mat("blade edge", "#F4F7FA", rough=0.12, metal=1.0), root)
    K.box(name + " guard", (0.004, 0, 0.044), (0.05, 0.02, 0.014), DARK(), bev=0.004, parent=root)
    root.scale = (sc,) * 3
    return root


def _tops(P, R, n=11):
    """n points on the wrapped chute, spread along the tailplane, in the world (R: the plane's rotation)"""
    return [Vector(P) + R @ Vector((-0.16 + 0.05 * (k % 3), -0.5 + k * 0.1, -0.1)) for k in range(n)]


def _low(s, dz=0.6):
    """take the lens down below his feet and tilt it up at the same spot: his boots sit ABOVE the horizon, the cloud
    sea is under him, not at his feet (the full render read a level lens's horizon as a floor he stood on)"""
    cam = s.cam; C = cam.location.copy(); fw = s.fw.copy(); L = C + fw * (Vector((0, 0, 0.4)) - C).dot(fw)
    C2 = C - Vector((0, 0, dz)); cam.location = C2
    cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = (L - C2).to_track_quat('-Z', 'Y'); s._basis()


def _carry(s, at=(0, 0, 0)):
    """an empty that carries HIM (his armature rides it from where he stands): swing it, drop it, jerk it"""
    e = _E("carrier", None, tuple(at)); e.rotation_mode = 'XYZ'; bpy.context.view_layer.update()
    a = s.data.arm; a.parent = e; a.matrix_parent_inverse = e.matrix_world.inverted(); bpy.context.view_layer.update(); return e


def _fr(s, u, v, y=0.0):
    """the world point at (u across, v UP from the bottom) of the frame, at his depth (plus y metres further away)"""
    dep = (Vector((0, y, 0.5)) - s.C).dot(s.fw); a, b = s.air(u, v, dep), s.air(u, 1 - v, dep)
    return a if (a.z > b.z) == (v > 0.5) else b


def _dangle(s, amp=26.0, knee=42.0, rate=3.4, t0=0.0):
    """his legs hang and pedal slowly in the air: he is not standing on anything (from t0 seconds; standing before)"""
    d = s.data; n = int(s.DUR / 0.2) + 2
    if t0 > 0:
        for sd in ("L", "R"):
            try: d._k(f"leg.{sd}", max(0.0, t0 - 0.06), rot=(0, 0, 0)); d._k(f"shin.{sd}", max(0.0, t0 - 0.06), rot=(0, 0, 0))
            except Exception as ex: print("dangle", ex); return
    for k in range(n):
        tt = k * 0.2
        if tt < t0: continue
        for sg, sd in ((1, "L"), (-1, "R")):
            a = sg * amp * math.sin(tt * rate)
            try: d._k(f"leg.{sd}", tt, rot=(a - 6, 0, 0)); d._k(f"shin.{sd}", tt, rot=(knee + 10 * math.sin(tt * rate + sg), 0, 0))
            except Exception as ex: print("dangle", ex); return


def _hang(s, P, yaw=-18.0, pitch=0.0, sky="day", sun=-120, clouds=1, drift=9.0, rock=2.5, dent=False, swing=0.0, tail=1.0, conf=None, legs=True, cols=None, lr=0.006):
    """the plane's tail at P, the orange chute wrapped round its left tailplane, eleven lines down to the link over
    his shoulder. swing: degrees HE swings under it, lines and all, about the tail. Returns dict(...)"""
    s.sky(sky, sun_az=sun); cl = _clouds(s, seed=clouds, drift=drift)
    g = rig(s, handle=False)
    piv = _E("tail pivot", None, tuple(P)); piv.rotation_mode = 'XYZ'
    pl = plane(wrap_dent=dent); _stand(pl, STAB, P, yaw=yaw, pitch=pitch); _spin(s, pl["prop"])
    R = pl["root"].matrix_world.to_3x3().normalized()
    wr, st = wrap(tail=tail); wr.rotation_mode = 'XYZ'; wr.rotation_euler = (0, RAD(pitch), RAD(yaw)); wr.location = tuple(P)
    bpy.context.view_layer.update()
    for o in (pl["root"], wr): o.parent = piv; o.matrix_parent_inverse = piv.matrix_world.inverted()
    if rock:
        for f in range(1, s.NF + 1, 2): t = (f - 1) / D.FPS; piv.rotation_euler = (RAD(rock * 0.5 * math.sin(t * 2.3)), RAD(rock * math.sin(t * 1.7 + 0.6)), 0); piv.keyframe_insert("rotation_euler", frame=f)
    lines, conf, ris = harness(_tops(P, R), g["shL"], g["shR"], conf=conf, cols=cols, r=lr)
    sw = None
    if swing:
        sw = _carry(s, P); bpy.context.view_layer.update()
        for o in lines + [ris]: o.parent = sw; o.matrix_parent_inverse = sw.matrix_world.inverted()
        for f in range(1, s.NF + 1, 2): t = (f - 1) / D.FPS; sw.rotation_euler = (RAD(swing * 0.3 * math.sin(t * 1.9 + 1.0)), RAD(swing * math.sin(t * 2.6)), 0); sw.keyframe_insert("rotation_euler", frame=f)
    if legs: _dangle(s)
    return dict(plane=pl, wrap=wr, lines=lines, conf=conf, risers=ris, pivot=piv, rig=g, clouds=cl, R=R, swing=sw)


# ------------------------------------------------------------------------------------------------------------ the beats
# He is about 0.75 tall and his arms are short. Five DIFFERENT pictures (operator, 2026-12-02): from behind and above,
# the whole plane with him swinging under its tail over the fields; close at the door, the handle caught on the flap;
# from the side, far back, the nose tipping up and thirteen jumpers going past him; tight on the knife, eleven
# numbered lines and a stopwatch; and the touchdown on the grass.

def shot1():
    """nearly three miles up, seen from behind and above: the plane flies away from the lens, and he swings on eleven
    lines under its tail from an orange chute wrapped round the tailplane, fields far below his feet"""
    s = D.Shot(globals(), "tail_over_the_fields")
    s.hero(u=0.46, height=0.2, face_v=0.42, cam_h=0.12, yaw=8); _low(s, 0.7)
    P = Vector((-0.3, 0.3, 1.5))
    h = _hang(s, P, yaw=-72, pitch=3, sun=-120, clouds=1, drift=16.0, rock=1.5, swing=11.0, tail=0.15)
    s.act([(0.02, "look", h["wrap"]), (0.04, "alarmed"), (0.22, "look", "lens"), (0.3, "whoa"), (0.5, "look", h["wrap"]), (0.62, "worried"), (0.78, "look", "lens"), (0.9, "alarmed")])
    s.happens("seen from behind and above, a small white plane flies away over a patchwork of fields far below, and he swings in the air under its tail on white lines from an orange parachute that is wrapped round the tailplane, his legs dangling", _meshes(h["wrap"]) + _meshes(h["plane"]["root"])[:6] + sum((_meshes(l) for l in h["lines"]), []), 0.0, 0.95, moves=_meshes(h["wrap"]) + sum((_meshes(l) for l in h["lines"]), []))
    return s.done()


def shot2():
    """close at the open jump door: he steps out, the red handle on his chest hooks the corner of the wing flap and is
    pulled out on its cable, the orange spare bursts out of his back and blows aft, and the plane runs on until its
    tail slams in beside him and the chute whips round it and jerks him back"""
    s = D.Shot(globals(), "jump_door_side")
    s.sky("day", sun_az=-120); _clouds(s, seed=5, n=60, drift=22.0)
    s.hero(u=0.34, height=0.2, face_v=0.42, cam_h=0.35, yaw=14); _low(s, 0.45); _far(s)   # wide, from behind: door, wing and tail in one picture
    g = rig(s, handle=False)
    pl = plane(); r = pl["root"]; red = _mat("handle red", "#E0201A", rough=0.4)
    for k, (col, hx) in enumerate((("#C63A2E", 0.24), ("#2E8F5A", 0.5))):      # two more jumpers waiting in the doorway
        K.sph(f"waiting helmet {k}", (hx, -W_ * 0.9 + 0.16, 0.16), 0.09, _mat(f"helmet {col}", col, rough=0.3), parent=r, seg=14, ring=8)
        K.box(f"waiting body {k}", (hx, -W_ * 0.9 + 0.16, -0.1), (0.2, 0.14, 0.3), _mat(f"suit {col}", col, rough=0.7), bev=0.05, parent=r)
    # the flap over the door, lowered for the jump run: a big grey panel with a yellow edge, its corner at head height
    _stand(pl, DOOR, (0.0, 0.16, -0.02), yaw=-58.0); _spin(s, pl["prop"]); p0 = r.location.copy()   # seen from behind: the wing spans across, the tail is near
    t_snag, t_burst, t_run, t_hit = 0.12, 0.24, 0.34, 0.52
    fl = _E("lowered flap")
    K.box("flap panel", (-0.45, 0, 0), (0.9, 0.5, 0.05), _mat("plane grey", "#9AA0A6", rough=0.4), bev=0.01, parent=fl)
    K.box("flap edge", (-0.02, 0, 0), (0.05, 0.5, 0.06), _mat("plane yellow", "#E8B21A", rough=0.4), bev=0.01, parent=fl)
    bpy.context.view_layer.update(); hw0 = g["handle"].matrix_world.translation.copy()
    fl.rotation_euler = (0, RAD(28), RAD(-58)); fl.location = tuple(hw0 + Vector((-0.12, 0.08, 0.42))); bpy.context.view_layer.update()
    fl.parent = r; fl.matrix_parent_inverse = r.matrix_world.inverted()
    bpy.context.view_layer.update(); hw = g["handle"].matrix_world.translation.copy(); fp = fl.matrix_world @ Vector((0.0, -0.25, -0.03))
    # the red handle: on his chest, then hooked on the flap's corner with its cable pulled out of the rig
    ring = _E("spare handle")
    for k in range(8): a0, a1 = RAD(45 * k), RAD(45 * k + 45); K.capsule("handle ring", (0.05 * math.cos(a0), 0, 0.05 * math.sin(a0)), (0.05 * math.cos(a1), 0, 0.05 * math.sin(a1)), 0.014, red, parent=ring, seg=6)
    s.move(ring, [(0.0, tuple(hw), None), (t_snag - 0.04, tuple(hw), None), (t_snag, tuple(fp + Vector((-0.03, 0, -0.02))), None), (1.0, tuple(fp + Vector((-0.03, 0, -0.02))), None)], ease=False)
    ring.parent = r; ring.matrix_parent_inverse = r.matrix_world.inverted()
    cab = _E("snag"); K.capsule("snagged cable", tuple(hw), tuple(fp + Vector((0, 0, -0.1))), 0.009, red, parent=cab, seg=6)
    s.appear(cab, t_snag); s.appear(cab, t_run, show=False); s.flash(fp, t_snag, power=40.0, col=(1.0, 0.3, 0.2), dur=0.3, r=0.1, name="snag light"); s.shake(t_snag, amp=0.012, dur=0.25)
    # the spare bursts out of his back: an orange canopy that opens above and behind him and is blown aft
    dm = dome(r=0.42); dm.rotation_mode = 'XYZ'
    c0 = Vector((0.08, 0.2, 0.5)); c1 = Vector((0.34, 0.2, 0.98)); c2 = Vector((0.4, 0.1, 0.9))
    for f in range(1, s.NF + 1):
        tt = (f - 1) / D.FPS; u = D._ease((tt - s.T(t_burst)) / max(1e-6, s.T(0.1))); w = D._ease((tt - s.T(t_run)) / max(1e-6, s.T(t_hit - t_run)))
        dm.scale = (0.03 + 0.97 * u,) * 3; dm.keyframe_insert("scale", frame=f); dm.location = c0.lerp(c1, u).lerp(c2, w); dm.keyframe_insert("location", frame=f)
        dm.rotation_euler = (0, RAD(25 + 50 * w + 6 * math.sin(tt * 14)), 0); dm.keyframe_insert("rotation_euler", frame=f)
    s.appear(dm, t_burst); s.appear(dm, t_hit, show=False)
    dl = _E("spare lines"); [K.capsule(f"spare line {k}", tuple(c1 + Vector((0.3 * math.cos(RAD(51 * k)), 0.22 * math.sin(RAD(51 * k)), 0.0))), tuple((g["shL"] + g["shR"]) / 2 + Vector((0, 0.05, 0.08))), 0.006, LINE(), parent=dl, seg=6) for k in range(7)]
    s.appear(dl, t_burst + 0.08); s.appear(dl, t_run + 0.04, show=False)
    # the plane runs on: the tail arrives beside him and the chute whips round the tailplane
    end = Vector((0.42, 0.14, 1.22)); bpy.context.view_layer.update(); stab0 = r.matrix_world @ STAB; p1 = p0 + (end - stab0)
    s.move(r, [(0.0, tuple(p0), None), (t_run, tuple(p0), None), (t_hit, tuple(p1), None), (1.0, tuple(p1 + Vector((-0.03, 0, 0.03))), None)], ease=False)
    wr, st = wrap(tail=1.0); wr.parent = r; wr.location = tuple(STAB); s.appear(wr, t_hit)
    for f in range(D._F(s.T(t_hit)), D._F(s.T(t_hit + 0.09)) + 1):
        u = D._ease(((f - 1) / D.FPS - s.T(t_hit)) / max(1e-6, s.T(0.09))); wr.scale = (0.25 + 0.75 * u, 0.5 + 0.5 * u, 1.6 - 0.6 * u); wr.keyframe_insert("scale", frame=f)
    wl, conf, ris = harness([end + Vector((-0.16 + 0.05 * (k % 3), -0.5 + k * 0.1, -0.1)) for k in range(11)], g["shL"], g["shR"])
    # he is jerked back and up under it
    car = _carry(s); bpy.context.view_layer.update()
    for o in wl + [ris]: s.appear(o, t_hit)
    _dangle(s, t0=s.T(t_hit))                                 # off the step: his legs hang from here on
    s.move(car, [(0.0, (0, 0, 0), (0, 0, 0)), (t_hit - 0.01, (0, 0, 0), (0, 0, 0)), (t_hit + 0.05, (0.22, 0, 0.2), (0, -18, 0)), (t_hit + 0.14, (0.12, 0, 0.12), (0, 7, 0)), (t_hit + 0.24, (0.16, 0, 0.16), (0, -4, 0)), (1.0, (0.15, 0, 0.15), (0, 2, 0))])
    s.flash(end + Vector((-0.2, -0.4, 0)), t_hit, power=160.0, col=(1.0, 0.75, 0.5), dur=0.4, r=0.3, name="tail hit"); s.shake(t_hit, amp=0.035, dur=0.45)
    s.act([(0.02, "look", "lens"), (0.04, "determined"), (0.07, "thumbs_up"), (t_snag + 0.03, "look", ring), (t_snag + 0.06, "surprised"), (t_burst + 0.04, "look", dm), (t_burst + 0.08, "alarmed"), (t_hit + 0.04, "look", wr), (0.7, "whoa"), (0.86, "look", "lens")])
    s.happens("one wide picture of the whole back half of a small plane in flight, door, wing and tail together: on the step outside its open jump door he gives a thumbs up; the red ring handle on his chest hooks the corner of the wing flap over the door and is pulled out on a red cable, an orange parachute bursts out of the pack on his back and blows backward, and the plane runs on until its tail slams in beside him and the orange chute whips round the tailplane and jerks him back", _meshes(dm) + _meshes(wr) + _meshes(cab) + _meshes(ring) + _meshes(fl) + _meshes(r)[:6], 0.1, 0.95, moves=_meshes(dm) + _meshes(ring) + _meshes(r)[:3])
    return s.done()


def shot3():
    """from the side and far back: the whole plane with him on a string under its tail; its nose tips up and it slows,
    and thirteen other jumpers pour out of the door one after another and fall close past him"""
    s = D.Shot(globals(), "stalling_plane_wide_sky")
    s.hero(u=0.72, height=0.3, face_v=0.4, cam_h=0.3, yaw=-20); _low(s, 0.8)
    P = Vector((-0.45, 0.3, 1.7))
    fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); rh = Vector((s.rt.x, s.rt.y, 0)).normalized()
    nose = (-rh * math.cos(RAD(38)) + fh * math.sin(RAD(38))).normalized()   # the fuselage runs off to frame left: its tilt READS
    YAW = math.degrees(math.atan2(-nose.y, -nose.x)); print("tailhang shot3 YAW", YAW)
    h = _hang(s, P, yaw=YAW, pitch=0, sun=-120, clouds=9, drift=14.0, rock=0.0, tail=0.15)
    r = h["plane"]["root"]; piv = h["pivot"]; bpy.context.view_layer.update()
    ax = (h["R"] @ Vector((0, 1, 0))).normalized(); piv.rotation_mode = 'AXIS_ANGLE'
    def ang(tt): return RAD(-2 + 34 * D._ease((tt - s.T(0.06)) / max(1e-6, s.T(0.42))) + 1.5 * math.sin(tt * 3.1))
    hub = h["plane"]["prop"]; hub.animation_data_clear(); a_ = 0.0           # it slows: the propeller winds down until its blades show
    for f in range(1, s.NF + 1):
        tt = (f - 1) / D.FPS; rps = 9.0 - 7.6 * D._ease((tt - s.T(0.1)) / max(1e-6, s.T(0.5))); a_ += 2 * math.pi * rps / D.FPS
        hub.rotation_euler = (a_, 0, 0); hub.keyframe_insert("rotation_euler", frame=f)
    for f in range(1, s.NF + 1, 2): piv.rotation_axis_angle = (ang((f - 1) / D.FPS), ax.x, ax.y, ax.z); piv.keyframe_insert("rotation_axis_angle", frame=f)
    cl = h["clouds"]                                          # it slows: the ground under it stops sliding by
    for f in range(1, s.NF + 1, 2): u = (f - 1) / max(1, s.NF - 1); cl.location.x = 14.0 * (u - 0.45 * u * u); cl.keyframe_insert("location", index=0, frame=f)
    door0 = r.matrix_world @ (DOOR + Vector((0, -0.15, 0.4))) - P; out = (h["R"] @ Vector((0.0, -1, 0))).normalized()
    suits = ("#D9342B", "#2E8F5A", "#E8B21A", "#2F6FD0", "#8A3FB0", "#F26A12", "#1FA6A0", "#C2185B", "#5B7F1E", "#3A3F8F", "#B0413E", "#0F8F6A", "#D08A1E")
    js = []; rnd = random.Random(7)
    for k, col in enumerate(suits):                          # thirteen, one after another, each passing close by him
        j = jumper(f"jumper {k}", col); j.rotation_mode = 'XYZ'; t0 = 0.08 + k * 0.045; t1 = min(0.995, t0 + 0.5)
        door = P + Matrix.Rotation(ang(s.T(t0)), 3, ax) @ door0
        mid = door + out * 0.5 + Vector((0.5, 0, -0.1)); near = Vector((-0.5 + rnd.uniform(-0.15, 0.2), -0.35 + rnd.uniform(-0.2, 0.1), 0.9 + rnd.uniform(-0.2, 0.3))); end = Vector((0.5 + rnd.uniform(-0.3, 0.5), -0.9, -2.6))
        s.appear(j, t0); s.appear(j, t1, show=False)
        for f in range(D._F(s.T(t0)), D._F(s.T(t1)) + 1):
            u = ((f - 1) / D.FPS - s.T(t0)) / max(1e-6, s.T(t1) - s.T(t0))
            p = door.lerp(mid, u / 0.2) if u < 0.2 else (mid.lerp(near, ((u - 0.2) / 0.4) ** 1.2) if u < 0.6 else near.lerp(end, ((u - 0.6) / 0.4) ** 1.7))
            j.location = p; j.keyframe_insert("location", frame=f); j.rotation_euler = (RAD(30 * u * (1 if k % 2 else -1)), RAD(-20 + 50 * u), RAD(YAW + 70 * u + 25 * k)); j.keyframe_insert("rotation_euler", frame=f)
        js.append(j)
    s.act([(0.02, "look", h["wrap"]), (0.05, "alarmed"), (0.2, "look", js[1]), (0.3, "whoa"), (0.44, "look", js[6]), (0.55, "wave"), (0.7, "look", js[11]), (0.84, "worried"), (0.93, "look", "lens")])
    s.happens("seen from the side and far back, a small white plane with him dangling on lines under its tail tips its nose steeply up against the level cloud sea and slows, its propeller winding down, and thirteen other skydivers in bright suits leap out of its side door one after another and fall close past him", sum((_meshes(j)[:2] for j in js), []) + _meshes(r)[:6] + _meshes(h["wrap"]), 0.05, 0.98, moves=sum((_meshes(j) for j in js), []) + _meshes(r)[:3])
    return s.done()


def stopwatch(name="stopwatch", r=0.12):
    """a big stopwatch, its face toward -Y: numerals 10..60 round the dial and a red hand on a pivot. Returns
    (root, hand pivot): turn the pivot about Y, 6 degrees a second"""
    root = _E(name); st = STEEL(); ink = _mat("dial ink", "#0C0C0C", rough=0.6)
    K.cyl(name + " case", (0, 0, 0), r, 0.04, st, rot=(RAD(90), 0, 0), parent=root, v=40)
    K.cyl(name + " dial", (0, -0.021, 0), r * 0.9, 0.006, _mat("dial white", "#F7F6F0", rough=0.5), rot=(RAD(90), 0, 0), parent=root, v=40)
    K.cyl(name + " crown", (0, 0, r + 0.02), 0.022, 0.04, st, parent=root, v=14)
    for n in range(1, 7):
        a = RAD(60 * n); K.text(f"{name} {n * 10}", str(n * 10), (r * 0.66 * math.sin(a), -0.026, r * 0.66 * math.cos(a) - r * 0.1), r * 0.26, (RAD(90), 0, 0), ink, extrude=0.002, parent=root)
    hp = _E(name + " hand", root); hp.rotation_mode = 'XYZ'
    K.box(name + " hand bar", (0, 0, r * 0.38), (0.014, 0.006, r * 0.8), _mat("handle red", "#E0201A", rough=0.4), bev=0.002, parent=hp); hp.location = (0, -0.03, 0)
    K.cyl(name + " hub", (0, -0.03, 0), 0.016, 0.01, ink, rot=(RAD(90), 0, 0), parent=root, v=14)
    return root, hp


def shot4():
    """tight on him, the knife and the lines: eleven numbered lines fan down from the orange chute on the tailplane
    to the link at his shoulder; he hooks them with a small knife and they spring away one by one while the big
    stopwatch on his harness runs to fifty; the last goes and the tail shoots up out of the picture"""
    s = D.Shot(globals(), "knife_on_the_lines")
    s.hero(u=0.5, height=0.44, face_v=0.3, cam_h=0.7, yaw=-10)
    d = s.data; s.sc.frame_set(1); bpy.context.view_layer.update(); shL = d.arm.matrix_world @ d.pb["arm.L"].head
    conf = shL + Vector((-0.17, -0.1, 0.12))
    P = Vector((conf.x - 0.05, 0.12, 1.5))
    h = _hang(s, P, yaw=-80, sun=150, clouds=14, drift=12.0, rock=0.0, tail=0.08, conf=conf, lr=0.01, cols=("#F4F2EA", "#E0201A", "#2F6FD0", "#F2C21A", "#2E8F5A", "#8A3FB0", "#F4F2EA", "#1FA6A0", "#C2185B", "#3A3F8F", "#F2C21A"))
    piv = h["pivot"]; bpy.context.view_layer.update()
    for l in h["lines"]: l.parent = piv; l.matrix_parent_inverse = piv.matrix_world.inverted()
    tagm = _mat("line tag", "#FFE14A", rough=0.6); ink = _mat("dial ink", "#0C0C0C", rough=0.6)
    for k, l in enumerate(h["lines"]):                       # every line wears its number: eleven, counted at a glance
        v = (conf - l.matrix_world.translation) * (0.3 + 0.16 * (k % 2)); tg = _E(f"tag {k}")
        K.box(f"tag card {k}", (0, 0, 0), (0.058, 0.008, 0.058), tagm, bev=0.006, parent=tg); K.text(f"tag number {k}", str(k + 1), (0, -0.007, -0.016), 0.04, (RAD(90), 0, 0), ink, extrude=0.002, parent=tg)
        tg.parent = l; tg.location = tuple(v)
    kn = knife(sc=1.9); kn.rotation_mode = 'XYZ'; kn.rotation_euler = (0, RAD(-25), 0)
    cuts = [0.12 + k * 0.058 for k in range(11)]; t_free = cuts[-1] + 0.05
    a_ = conf + Vector((0.0, -0.05, 0.03)); b_ = conf + Vector((-0.05, -0.05, 0.1)); keys = [(0.0, "chest"), (0.07, a_)]
    for k, t in enumerate(cuts): keys += [(t - 0.02, b_ if k % 2 else a_), (t + 0.012, a_ if k % 2 else b_)]
    s.handle(kn, keys + [(t_free + 0.04, a_), (0.9, "out"), (1.0, "out")], side="L", back=None, under=0.0)
    order = [0, 10, 1, 9, 2, 8, 3, 7, 4, 6, 5]
    for t, k in zip(cuts, order):                            # a cut line springs away up toward the tail; its frayed end stays on the link
        l = h["lines"][k]; f0 = D._F(s.T(t)); sg = 1 if k < 5 else -1
        for f in range(f0, min(s.NF, f0 + 10) + 1):
            u = (f - f0) / 10.0; l.rotation_euler = (RAD(-40 * u), RAD(sg * 75 * u), 0); l.scale = (1, 1, 1 - 0.5 * u); l.keyframe_insert("rotation_euler", frame=f); l.keyframe_insert("scale", frame=f)
        l.rotation_euler = (0, 0, 0); l.scale = (1, 1, 1); l.keyframe_insert("rotation_euler", frame=max(1, f0 - 1)); l.keyframe_insert("scale", frame=max(1, f0 - 1))
        a = RAD(200 + 14 * k); stub = _E(f"cut end {k}"); K.capsule(f"frayed end {k}", tuple(conf), tuple(conf + Vector((0.09 * math.cos(a), -0.02, 0.09 * math.sin(a)))), 0.006, LINE(), parent=stub, seg=6)
        K.sph(f"fray {k}", tuple(conf + Vector((0.09 * math.cos(a), -0.02, 0.09 * math.sin(a)))), 0.012, LINE(), parent=stub, seg=8, ring=5); s.appear(stub, t)
        s.flash(a_, t, power=6.0, col=(1.0, 0.9, 0.7), dur=0.12, r=0.05, name=f"cut {k}")
    sw, hp = stopwatch(r=0.125); sw.location = tuple(_fr(s, 0.8, 0.2, -0.14)); bpy.context.view_layer.update()
    K.capsule("stopwatch strap", (0, 0, 0.14), (-0.16, 0.1, 0.2), 0.008, _mat("rig strap", "#101827", rough=0.8), parent=sw, seg=6); _wear(s, sw)
    for f in range(1, s.NF + 1):
        tt = (f - 1) / D.FPS; u = min(1.0, max(0.0, (tt - s.T(cuts[0])) / max(1e-6, s.T(cuts[-1]) - s.T(cuts[0])))); hp.rotation_euler = (0, RAD(300 * u), 0); hp.keyframe_insert("rotation_euler", frame=f)
    s.appear(h["risers"], t_free, show=False)
    s.move(piv, [(0.0, tuple(P), None), (t_free, tuple(P), None), (t_free + 0.12, tuple(P + Vector((-1.5, 0.5, 5.0))), None)], ease=False)
    cl = h["clouds"]; f0 = D._F(s.T(t_free))                  # he drops: the ground comes up at him
    for f in range(f0, s.NF + 1): u = (f - f0) / max(1, s.NF - f0); cl.location.z = 22.0 * u ** 1.4; cl.keyframe_insert("location", index=2, frame=f)
    s.shake(t_free, amp=0.02, dur=0.4)
    s.act([(0.02, "look", h["wrap"]), (0.05, "determined"), (0.3, "look", kn), (0.5, "angry"), (0.66, "look", h["wrap"]), (t_free + 0.02, "surprised"), (t_free + 0.1, "look", kn), (0.9, "look", "lens"), (0.93, "happy")])
    s.happens("close up, eleven numbered white lines fan down from an orange chute on the plane's tail to a link at his shoulder; he hooks them with a small orange knife with a bright steel blade and they spring away one after another, leaving frayed ends, while the hand of the big stopwatch on his harness sweeps round to fifty; then the last is cut and the tail shoots up out of the picture as he drops", sum((_meshes(l) for l in h["lines"]), []) + _meshes(kn) + _meshes(sw) + _meshes(h["wrap"]), 0.05, 0.95, moves=_meshes(kn) + _meshes(hp) + sum((_meshes(l) for l in h["lines"]), []))
    return s.done()


def shot5():
    """a grass airstrip: he comes down out of the sky under his own canopy and thumps onto the grass, the canopy
    folds down behind him, the plane lands on the strip with its tailplane bent, and he holds the little knife out
    beside a board that says it is not required"""
    s = D.Shot(globals(), "grass_airstrip")
    s.sky("day", sun_az=-120); s.ground("grass", area=(-30, 30, -8, 70), relief=0.04, seed=3)
    s.hero(u=0.42, height=0.2, face_v=0.36, cam_h=0.6)          # tall sky over him: the whole descent is in the picture
    g = rig(s, handle=False)
    K.box("airstrip", (0, 5.4, 0.06), (70, 3.2, 0.04), _mat("strip gravel", "#8D8778", rough=0.95), bev=0.0)
    for k in range(-7, 8): K.box(f"strip marker {k}", (k * 2.5, 3.65, 0.14), (0.5, 0.12, 0.22), _mat("marker white", "#F2F2EE", rough=0.7), bev=0.02)
    s.kit("house", loc=(-7.5, 18, 0), w=6.0, d=4.5, h=2.4, wall="#B9C1C7", roof="#6C7A86", seed=2)
    t_land = 0.48
    # his own canopy, orange and white like the spare that is still up there on the tail: seven cells over his head
    can = _E("main canopy"); cells = ("#F26A12", "#D9530A")
    for k in range(7):
        a = RAD(-36 + 12 * k); K.box(f"canopy cell {k}", (1.5 * math.sin(a), 0, 1.5 * math.cos(a) - 1.5), (0.33, 0.8, 0.1), _mat(f"canopy {cells[k % 2]}", cells[k % 2], rough=0.7), bev=0.04, parent=can).rotation_euler = (0, a, 0)
    can.rotation_mode = 'XYZ'; can.scale = (0.62,) * 3; top = Vector((0.0, 0.25, 1.2))
    cl = _E("main lines"); [K.capsule(f"main line {k}", tuple(top + 0.62 * Vector((1.5 * math.sin(RAD(-36 + 12 * k)), 0, 1.5 * math.cos(RAD(-36 + 12 * k)) - 1.5))), tuple((g["shL"] + g["shR"]) / 2 + Vector((0, 0.04, 0.06))), 0.009, LINE(), parent=cl, seg=6) for k in range(7)]
    hp = s.hand_point("R", "show", 0.0)
    car = _carry(s); cl.parent = car; drop = Vector((-0.1, 0.1, 1.45)); mid = Vector((-0.1, 0.06, 1.35))
    t_open = 0.13                                             # falling free, then the canopy BURSTS open over him and brakes him
    s.move(car, [(0.0, tuple(drop + Vector((0, 0, 0.35))), (0, -18, 0)), (t_open, tuple(drop), (0, -14, 0)), (t_open + 0.06, tuple(mid + Vector((0, 0, 0.3))), (0, 8, 0)), (t_land - 0.06, (-0.12, 0.02, 0.22), (0, -6, 0)), (t_land, (0, 0, 0), (0, 0, 0)), (1.0, (0, 0, 0), (0, 0, 0))], ease=False)
    s.move(can, [(0.0, tuple(top + drop + Vector((0, 0, 0.1))), (0, 0, 8)), (t_open, tuple(top + drop), (0, 0, 8)), (t_open + 0.06, tuple(top + mid + Vector((0, 0, 0.3))), (0, 0, 8)), (t_land - 0.06, tuple(top + Vector((-0.12, 0.02, 0.22))), (0, 0, 8)), (t_land, tuple(top), (4, 0, 8)), (t_land + 0.22, (-0.5, 1.4, 0.3), (64, 6, 20)), (1.0, (-0.52, 1.45, 0.28), (66, 6, 20))], ease=False)
    for f in range(1, s.NF + 1):                              # a bundle that blossoms: narrow and crumpled, then the full arc
        tt = (f - 1) / D.FPS; u = D._ease((tt - s.T(t_open)) / max(1e-6, s.T(0.06))); can.scale = (0.62 * (0.18 + 0.82 * u), 0.62 * (0.3 + 0.7 * u), 0.62 * (1.6 - 0.6 * u)); can.keyframe_insert("scale", frame=f)
    s.flash(top + drop, t_open, power=30.0, col=(1.0, 0.6, 0.3), dur=0.25, r=0.2, name="canopy open"); s.shake(t_open, amp=0.015, dur=0.3)
    s.appear(cl, t_land + 0.02, show=False); s.dust((0, 0, 0.05), t_land, w=0.9, h=0.4, dur=0.9, col=(0.55, 0.6, 0.4), dens=1.0); s.shake(t_land, amp=0.02, dur=0.35)
    # the plane comes down the strip behind him, its tailplane bent
    pl = plane("landing plane", wrap_dent=True); r = pl["root"]; r.rotation_mode = 'XYZ'; _spin(s, pl["prop"], rps=6.0)
    s.move(r, [(0.0, (16.0, 5.4, 2.6), (0, -5, 0)), (0.45, (8.0, 5.4, 1.2), (0, -3, 0)), (0.6, (5.0, 5.4, 0.98), (0, 0, 0)), (1.0, (1.4, 5.4, 0.98), (0, 0, 0))], ease=False)
    s.dust((5.0, 5.2, 0.1), 0.6, w=1.4, h=0.8, dur=1.2, col=(0.6, 0.56, 0.48), dens=1.0)
    # the knife, held out low and sideways, and the board beside him
    kn = knife(sc=2.4); kn.rotation_mode = 'XYZ'; kn.rotation_euler = (0, RAD(70), 0)
    held = Vector((hp.x + 0.03, hp.y, hp.z - 0.14))
    s.handle(kn, [(0.0, "low"), (t_land + 0.12, "low"), (0.6, held), (1.0, held)], side="R", back=None, under=0.0)
    sk = ("#2F6FD0", "#E8B21A", "#2E8F5A", "#C2185B", "#D9342B")   # the thirteen are coming down too, far off over the strip
    for k, col in enumerate(sk):
        oc = _E(f"far canopy {k}"); m = _mat(f"far canopy {col}", col, rough=0.7)
        for c in range(5): a = RAD(-30 + 15 * c); K.box(f"far cell {k} {c}", (0.9 * math.sin(a), 0, 0.9 * math.cos(a) - 0.9), (0.2, 0.5, 0.06), m, bev=0.02, parent=oc).rotation_euler = (0, a, 0)
        K.box(f"far jumper {k}", (0, 0, -0.85), (0.1, 0.1, 0.24), _mat(f"suit {col}", col, rough=0.7), bev=0.04, parent=oc)
        for c in (-1, 1): K.capsule(f"far line {k} {c}", (0.45 * c, 0, -0.1), (0, 0, -0.72), 0.008, LINE(), parent=oc, seg=5)
        uu, vv, yy = ((0.12, 0.86, 9.0), (0.34, 0.7, 14.0), (0.62, 0.9, 11.0), (0.86, 0.76, 16.0), (0.5, 0.62, 20.0))[k]
        a0 = _fr(s, uu, vv, yy); oc.rotation_mode = 'XYZ'
        s.move(oc, [(0.0, tuple(a0), (0, 4 * (k % 2 * 2 - 1), 0)), (1.0, tuple(a0 + Vector((0.4 * (k % 2 * 2 - 1), 0, -1.6 - 0.3 * k))), (0, -4 * (k % 2 * 2 - 1), 0))], ease=False)
    bd = _board("gear board", ["HOOK KNIFE", "NOT REQUIRED"], w=0.54, h=0.24, sizes=[0.06, 0.054], th=0.02)
    bp = _fr(s, 0.74, 0.36, 0.3); _put(bd, tuple(bp), math.degrees(math.atan2((s.C - bp).x, -(s.C - bp).y)))
    K.box("gear board post", (bp.x, bp.y + 0.02, (bp.z - 0.13) / 2), (0.05, 0.04, bp.z - 0.13), _mat("post wood", "#7A5A3A", rough=0.8), bev=0.006)
    s.act([(0.02, "look", "lens"), (0.03, "alarmed"), (t_open + 0.02, "look", can), (t_open + 0.05, "happy"), (t_open + 0.16, "look", (0.3, -1.0, 0.0)), (t_land + 0.03, "surprised"), (t_land + 0.1, "look", "lens"), (t_land + 0.14, "happy"), (0.56, "look", r), (0.64, "look", kn), (0.74, "look", bd), (0.82, "wry"), (0.9, "look", "lens")])
    s.happens("he drops free high in the sky, his orange and white parachute bursts open over him, he floats down under it and thumps onto a grass airstrip, the canopy folds down onto the grass behind him, the small white plane lands on the strip behind with its tailplane bent, and he holds a little orange hook knife out at his side beside a board that reads HOOK KNIFE NOT REQUIRED", _meshes(kn) + _meshes(can)[:7] + _meshes(r)[:6] + _meshes(bd), 0.0, 0.95, moves=_meshes(kn) + _meshes(can) + _meshes(r)[:3])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
