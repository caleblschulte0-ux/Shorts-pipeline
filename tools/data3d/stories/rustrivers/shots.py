"""Why Alaska's rivers are turning orange (NASA Earth Observatory, 13 Jul 2026: streams clear to orange in more than
200 watersheds across 600 miles of the Brooks Range as thawing permafrost lets water weather iron and sulfide minerals;
UC Davis, 20 May 2024: Jon O'Donnell saw a river rusty in 2018 that was clear the year before, no mines near, fewer
fish and invertebrates). Five built places in one spruce valley, a planned size and move each, and Data's hands start
every event: the gravel bar where the clear river meets the orange one and he throws a duck that floats across the line
and comes out rust (wide, push); a cut bank where he dips a jar and lifts it full of orange water (close, push); a
frozen bluff his pickaxe breaks open so orange water bleeds from the rock (medium, orbit); an orange riffle where his
net brings up only a fish skeleton in front of a grizzly (medium-wide, crane); a village fish rack where he hangs the
one skeleton (medium, push)."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
RUST = "#E0660C"                         # the one orange of the water in every shot
CLEAR = "#1E8FB0"                        # the clear river
RUSTC = (0.95, 0.32, 0.03)


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def _keyrot(s, o, keys):
    o.rotation_mode = 'XYZ'
    for t, v in keys:
        o.rotation_euler = tuple(RAD(a) for a in v); o.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))


def caused(s, *objs):
    flat = []
    for o in objs:
        if isinstance(o, (list, tuple)): flat += [x for x in o if hasattr(x, "name")]
        elif hasattr(o, "name"): flat.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in flat}


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def rel(pts, n=20):
    """dense body-relative hand keys through [(t, (fwd, out, up))], so the hand rides his body as it turns"""
    out = []
    for k in range(n + 1):
        t = k / n
        for (t0, a), (t1, b) in zip(pts, pts[1:]):
            if t0 <= t <= t1:
                u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u)
                out.append((t, tuple(a[i] + (b[i] - a[i]) * u for i in range(3)))); break
    return out


def yaw_to(a, b):
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x)) + 90


def held(s, what, keys, height, at=(0, 0, 0), yaw=0, name=None, side="R", tilt=None, lead=0.9):
    """a real scanned tool in his hand, riding body-relative keys"""
    e = _E(name or what)
    m = s.real(what, at=at, yaw=yaw, height=height, name=f"{name or what} model"); m.parent = e
    if tilt: m.rotation_mode = 'XYZ'; m.rotation_euler = tuple(RAD(a) for a in tilt)
    s.handle(e, rel(keys, n=40), side=side, back=None, both=False, under=0.0, lead=lead)
    return e, m


def stain(s, o, keys, col=RUSTC, emit=0.25):
    """THE RUST IS ON THE THING: the scan keeps its own light and dark and its colour goes to rust by the keyed value"""
    vals = []
    for x in [o] + list(o.children_recursive):
        if x.type != 'MESH': continue
        for sl in x.material_slots:
            m = sl.material
            if not m or not m.use_nodes: continue
            m = m.copy(); m.name = "rusted " + m.name; sl.link = 'OBJECT'; sl.material = m
            nt = m.node_tree; b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if not b: continue
            N = nt.nodes.new; L = nt.links.new
            val = N('ShaderNodeValue'); vals.append(val)
            src = b.inputs['Base Color']
            if src.links: orig = src.links[0].from_socket
            else:
                rgb = N('ShaderNodeRGB'); rgb.outputs[0].default_value = src.default_value; orig = rgb.outputs[0]
            bw = N('ShaderNodeRGBToBW'); add = N('ShaderNodeMath'); add.operation = 'ADD'; add.inputs[1].default_value = 0.25
            tint = N('ShaderNodeMixRGB'); tint.blend_type = 'MULTIPLY'; tint.inputs[0].default_value = 1.0; tint.inputs[1].default_value = (*col, 1)
            L(orig, bw.inputs[0]); L(bw.outputs[0], add.inputs[0]); L(add.outputs[0], tint.inputs[2])
            mix = N('ShaderNodeMixRGB'); mix.blend_type = 'MIX'; L(val.outputs[0], mix.inputs[0]); L(orig, mix.inputs[1]); L(tint.outputs[0], mix.inputs[2]); L(mix.outputs[0], src)
            if 'Emission Color' in b.inputs:
                em = N('ShaderNodeMath'); em.operation = 'MULTIPLY'; em.inputs[1].default_value = emit; L(val.outputs[0], em.inputs[0])
                L(tint.outputs[0], b.inputs['Emission Color']); L(em.outputs[0], b.inputs['Emission Strength'])
    for val in vals:
        for t, v in keys:
            val.outputs[0].default_value = v; val.outputs[0].keyframe_insert("default_value", frame=D._F(s.T(t)))
    return o


def terrain(name, zfn, aid="gravel_floor_02", tint=None, scale=1.4, area=(-60, 60, -8, 62), step=0.5, bump=1.5):
    m = FX.ph_mat(aid, scale=scale, tint=tint, name=f"{name} {aid}", bump=bump)
    return FX.grid(name, area[0], area[1], area[2], area[3], zfn, m, step=step)


def river(name, z=-0.06, col=RUST, other=None, split=None, area=(-70, 70, -8, 64), wave=0.25, drift=(0.05, -0.3)):
    """the river: one sheet of moving water. With `other` and `split` (x0, slope) the water left of the line x = x0 +
    slope * y is `other` (the clear river) and right of it `col` (the rust), the edge wandering like two currents."""
    w = FX.water(area=area, z=z, col=col, wave=wave, rough=0.16, drift=drift, name=name)
    nt = w["mat"].node_tree; bs = nt.nodes["Principled BSDF"]; N = nt.nodes.new; L = nt.links.new
    bs.inputs["Specular IOR Level"].default_value = 0.35
    if other:
        geo = N('ShaderNodeNewGeometry'); sep = N('ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], sep.inputs[0])
        nz = N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.55; nz.inputs['Detail'].default_value = 3.0
        mp = nt.nodes.get("water drift")
        if mp: L(mp.outputs['Vector'], nz.inputs['Vector'])
        a = N('ShaderNodeMath'); a.operation = 'MULTIPLY_ADD'; L(sep.outputs['Y'], a.inputs[0]); a.inputs[1].default_value = -split[1]; L(sep.outputs['X'], a.inputs[2])
        b = N('ShaderNodeMath'); b.operation = 'MULTIPLY_ADD'; L(nz.outputs['Fac'], b.inputs[0]); b.inputs[1].default_value = 1.1; L(a.outputs[0], b.inputs[2])
        mr = N('ShaderNodeMapRange'); mr.clamp = True; mr.inputs[1].default_value = split[0] + 0.45; mr.inputs[2].default_value = split[0] + 0.65
        L(b.outputs[0], mr.inputs[0])
        mix = N('ShaderNodeMixRGB'); mix.inputs[1].default_value = (*K.lin(other), 1); mix.inputs[2].default_value = (*K.lin(col), 1); L(mr.outputs[0], mix.inputs[0])
        L(mix.outputs[0], bs.inputs['Base Color'])
        rg = N('ShaderNodeMapRange'); rg.inputs[3].default_value = 0.05; rg.inputs[4].default_value = 0.28; L(mr.outputs[0], rg.inputs[0]); L(rg.outputs[0], bs.inputs['Roughness'])
    return w


def mountains(name="brooks range", y0=40.0, y1=130.0, h=62.0, seed=3, tint="#8A8F94"):
    m = FX.ph_mat("rock_face", scale=14.0, tint=tint, name=f"{name} rock", bump=1.4)
    def zf(x, y):
        u = (y - y0) / (y1 - y0)
        return h * max(0.0, min(1.0, u * 1.6)) * (0.25 + 1.0 * max(0.0, min(1.0, FX.fbm(x * 0.02, y * 0.03, seed=seed) * 1.3 - 0.15)))
    return FX.grid(name, -240, 240, y0, y1, zf, m, step=3.0)


def spruces(s, pts, seed=0, name="spruce"):
    rnd = random.Random(seed); out = []
    for k, (x, y) in enumerate(pts):
        out.append(s.real("spruce", at=(x, y, 0.0), yaw=rnd.uniform(0, 360), height=rnd.uniform(6.0, 10.0), pick=0, name=f"{name} {k}"))
    return out


def forest(s, rt, fh, n, r=(-30, 30), f=(14, 44), keep=None, seed=0, name="spruce"):
    rnd = random.Random(seed); pts = []
    tries = 0
    while len(pts) < n and tries < n * 40:
        tries += 1
        a = rnd.uniform(*r); b = rnd.uniform(*f)
        if keep and not keep(a, b): continue
        p = rt * a + fh * b; pts.append((p.x, p.y))
    return spruces(s, pts, seed=seed, name=name)


def boulders(s, rt, fh, n, r, f, keep=None, seed=0, size=(0.25, 0.8)):
    rnd = random.Random(seed); k = 0; tries = 0
    while k < n and tries < n * 40:
        tries += 1
        a = rnd.uniform(*r); b = rnd.uniform(*f)
        if keep and not keep(a, b): continue
        p = rt * a + fh * b
        s.model("boulder_01", at=(p.x, p.y, -0.05), yaw=rnd.uniform(0, 360), scale=rnd.uniform(*size), name=f"bank boulder {k}"); k += 1


def splash(s, p, t, n=26, seed=0, col="#EAF6FA", name="splash"):
    m = _mat(f"{name} drop", col, rough=0.15)
    return s.debris(Vector(p), n, t, m, speed=1.3, size=(0.012, 0.028), seed=seed, spread=0.9, up=1.3, ground_z=p[2] - 0.05, life=0.5)


def skeleton(s, at, yaw, height=0.5, name="fish skeleton"):
    o = s.real("fish_skeleton", at=at, yaw=yaw, height=height, name=name)
    return stain(s, o, [(0.0, 0.75), (1.0, 0.75)], emit=0.15)


# ============================================================ 1: the two rivers, and the duck
def shot1():
    """FEELING: curiosity. TECHNIQUE: WIDE (about 0.16), then the lens pushes in on the line between the two waters.
    Blocking: Data small at frame left on a gravel bar; in front of him a clear blue river and a rust orange river run
    side by side down a spruce valley under grey mountains. Performance: he throws a yellow rubber duck onto the blue
    water; it floats across the line into the orange and turns rust; he looks at us."""
    s = D.Shot(globals(), "brooks_confluence_gravel_bar")
    s.sky("day", sun_az=-55, strength=1.0)
    s.hero(u=0.3, height=0.16, face_v=0.36, cam_h=0.5, yaw=30)
    rt, fh, yc = basis(s)
    print("BASIS", [round(v, 2) for v in rt], [round(v, 2) for v in fh], "C", [round(v, 2) for v in s.C])
    X0 = 1.0
    def rf(x, y): return x * rt.x + y * rt.y, x * fh.x + y * fh.y
    def zf(x, y):
        r, f = rf(x, y)
        n = 0.04 * (FX.fbm(x * 0.6, y * 0.6, seed=2) - 0.5)
        if f > 0.8 + 0.12 * math.sin(r * 0.9) and -9 < r < 12:
            if f > 13 and abs(r - X0) < (f - 13) * 0.16: return 0.1 + n       # the spit between the two rivers
            return -0.4
        return n
    terrain("gravel bar", zf, aid="gravel_floor_02", tint="#9A968C", scale=1.3, step=0.4)
    river("two rivers", z=-0.06, col=RUST, other=CLEAR, split=(X0, 0.0))
    mountains(seed=4)
    forest(s, rt, fh, 34, r=(-34, 34), f=(8, 40), keep=lambda a, b: a < -9.5 or a > 12.5 or (b > 17 and abs(a - X0) < (b - 15) * 0.14), seed=3)
    boulders(s, rt, fh, 10, r=(-8, 11), f=(0.2, 12), keep=lambda a, b: (b < 0.7 and abs(a) > 0.6) or (b > 1.2 and (a < -6 or a > 9.5)), seed=2)
    t0 = 0.12; t1 = 0.24; tx = 0.58
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    hp = s.hand_point("R", (0.6, 0.8, 0.5), t0)
    land_ = rt * -0.2 + fh * 2.0; land_ = Vector((land_.x, land_.y, -0.05))
    out_ = rt * 1.3 + fh * 1.9; out_ = Vector((out_.x, out_.y, -0.05))
    end_ = rt * 1.75 + fh * 1.8; end_ = Vector((end_.x, end_.y, -0.05))
    dk, dm = held(s, "rubber_duck", [(0.0, (0.5, 0.6, 0.1)), (t0 - 0.06, (0.4, 0.6, 0.3)), (t0, (0.6, 0.8, 0.5)), (t0 + 0.1, (0.5, 0.6, 0.0)), (1.0, (0.5, 0.6, 0.0))], height=0.75, name="duck in hand")
    yd = math.degrees(yc) + 90
    fly = s.real("rubber_duck", at=tuple(hp), yaw=yd, height=0.75, name="rubber duck")
    s.appear(dm, t0, show=False); s.appear(fly, 0.0, show=False); s.appear(fly, t0)
    s.fall(fly, hp, land_, t0, t1, spin=(0, 300, 0), bounce=0.0)
    s.move(fly, [(t1, land_, (0, 0, yd)), (t1 + 0.05, land_ + Vector((0, 0, -0.03)), (6, 0, yd)), (tx, out_, (-5, 0, yd + 25)), (1.0, end_, (4, 0, yd + 40))], by="water", ease=False)
    splash(s, tuple(land_ + Vector((0, 0, 0.05))), t1, seed=3)
    stain(s, fly, [(0.0, 0.0), (tx - 0.2, 0.0), (tx + 0.08, 1.0), (1.0, 1.0)], emit=0.2)
    caused(s, dk, dm, fly)
    s.act([(0.04, "look", land_, 0.6), (0.05, "face", "pleased"), (tx - 0.02, "face", "surprised", 1.0), (0.4, "look", fly, 0.8), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["gravel bar", "two rivers", "brooks range", "spruce", "rubber duck", "duck in hand", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a gravel bar in a spruce valley a clear blue river and a bright rust orange river run side by side; Data throws a yellow rubber duck onto the blue water and it floats across the line into the orange and turns rust orange",
              [fly, dk], 0.08, 0.92, moves=[dk])
    s.push(0.1, 0.7, to=Vector((out_.x, out_.y, 0.3)) - rt * 0.5, k=0.2)
    return s.done()


# ============================================================ 2: a jar of it
def shot2():
    """FEELING: curiosity. TECHNIQUE: CLOSE (about 0.42), a slow push. Blocking: Data at frame left on a cut bank, the
    orange river filling the right of the frame. Performance: he lowers a glass jar on a wire into the river, lifts it
    full of bright orange water up beside his face, and looks at it, then at us."""
    s = D.Shot(globals(), "clear_creek_cutbank_jar")
    s.sky("afternoon", sun_az=-40, strength=1.0)
    s.hero(u=0.3, height=0.42, face_v=0.5, yaw=34)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    lo = (0.55, 0.95, -0.7); hi = (0.6, 0.8, 0.5)
    t0 = 0.2; t1 = 0.36; t2 = 0.58
    hl = s.hand_point("R", lo, t0); hh = s.hand_point("R", hi, t2)
    edge = hl.x * rt.x + hl.y * rt.y - 0.1
    def zf(x, y):
        r = x * rt.x + y * rt.y; f = x * fh.x + y * fh.y
        n = 0.03 * (FX.fbm(x * 0.8, y * 0.8, seed=6) - 0.5)
        if r > edge + 0.1 * math.sin(f * 1.3) and r < edge + 6.5: return -0.5
        return n + (0.25 if r > edge + 6.5 else 0.0)
    terrain("cut bank", zf, aid="forrest_ground_01", tint="#6E6A4E", scale=1.2, step=0.25, area=(-40, 40, -8, 50))
    river("orange river", z=-0.07, col=RUST)
    mountains(seed=9)
    forest(s, rt, fh, 22, r=(-20, 30), f=(3, 38), keep=lambda a, b: a < edge - 2.5 or a > edge + 7, seed=5)
    boulders(s, rt, fh, 8, r=(-6, 14), f=(0.5, 10), keep=lambda a, b: a < edge - 0.8 or a > edge + 6.7, seed=6)
    WL = 0.26; JH = 0.3 * D.U
    jar = _E("sample jar")
    K.cyl("jar wire", (0, 0, -WL / 2), 0.004, WL, _mat("jar wire steel", "#3A3D42", rough=0.4, metal=0.9), v=8, parent=jar)
    jm = s.real("glass_jar", at=(0, 0, -WL - JH), yaw=0, height=0.3, name="glass jar"); jm.parent = jar
    fill = K.cyl("jar water", (0, 0, -WL - JH * 0.5), JH * 0.44, JH * 0.92, _mat("jar rust water", RUST, rough=0.2, emit=0.7), v=24, parent=jar)
    s.appear(fill, 0.0, show=False); s.appear(fill, t1 - 0.04)
    stain(s, jm, [(0.0, 0.0), (t0 + 0.02, 0.0), (t0 + 0.08, 1.0), (1.0, 1.0)], emit=0.5)
    print("JAR low", round(hl.z - WL - JH, 2), "high", round(hh.z - WL - JH, 2))
    s.handle(jar, rel([(0.0, (0.55, 0.8, -0.1)), (t0 - 0.1, (0.55, 0.8, -0.1)), (t0, lo), (t1, lo), (t2, hi), (1.0, hi)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    splash(s, (hl.x, hl.y, -0.02), t0 + 0.02, n=14, seed=5, col="#F2A15A", name="rust splash")
    caused(s, jar, jm, fill)
    s.act([(0.04, "look", Vector((hl.x, hl.y, 0)), 0.6), (0.05, "face", "determined"), (t2 - 0.08, "look", jar, 0.8), (t2 + 0.02, "face", "alarmed", 1.2), (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    nm = ["cut bank", "orange river", "brooks range", "spruce", "sample jar", "glass jar", "jar water", "jar wire", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a cut bank Data lowers a glass jar on a wire into a bright orange river and lifts it up beside his face full of orange water",
              [jar], 0.1, 0.9, moves=[jar])
    s.push(0.0, 1.0, to=Vector((hh.x, hh.y, hh.z - WL)), k=0.08)
    return s.done()


# ============================================================ 3: the frozen bank breaks open
def shot3():
    """FEELING: dread. TECHNIQUE: MEDIUM (about 0.28), a slow orbit. Blocking: Data at frame RIGHT, a tall bluff of
    dark frozen ground with white ice in it filling the left. Performance: he swings a pickaxe into the bluff; a slab
    of frozen ground breaks off and drops; dark rock shows behind it and bright orange water bleeds out of the rock,
    down the bluff and along the ground toward the lens; he steps back in his face only and looks at us."""
    s = D.Shot(globals(), "frozen_bluff_pickaxe")
    s.sky("day", sun_az=-120, strength=1.1)
    s.hero(u=0.7, height=0.28, face_v=0.5, cam_h=0.8, yaw=-38)
    rt, fh, yc = basis(s)
    terrain("thaw ground", lambda x, y: 0.03 * (FX.fbm(x * 0.7, y * 0.7, seed=8) - 0.5), aid="brown_mud", tint="#8A7E6A", scale=1.2, step=0.4, area=(-40, 40, -8, 50))
    mountains(seed=12)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    t0 = 0.3; strike = (0.55, 0.9, 0.35); PH = 0.75 * D.U
    hs = s.hand_point("L", strike, t0)
    A = RAD(42); crt, cfh = rt, fh
    n_ = (crt * math.cos(A) - cfh * math.sin(A)).normalized(); tg_ = (cfh * math.cos(A) + crt * math.sin(A)).normalized()
    tipv = hs - crt * (PH * 0.86)
    rt, fh, yc = n_, tg_, math.atan2(n_.y, n_.x)             # from here the bluff is built in its own frame
    face = tipv
    fr = face.x * rt.x + face.y * rt.y
    ff = face.x * fh.x + face.y * fh.y
    fm = FX.ph_mat("cliff_side", scale=1.1, tint="#B09A80", name="frozen ground", bump=2.0)
    ice = _mat("ground ice", "#DCE9EE", rough=0.15)
    W = 9.0; DP = 9.0; H = 1.7
    c = rt * (fr - W / 2) + fh * (ff + DP / 2 - 2.2)
    bl = K.box("frozen bluff", (c.x, c.y, H / 2), (W, DP, H), fm, bev=0.03); bl.rotation_euler.z = yc
    tp = FX.ph_mat("forrest_ground_01", scale=1.2, tint="#8A8A5A", name="bluff turf", bump=1.5)
    tb = K.box("bluff turf", (c.x, c.y, H + 0.04), (W + 0.12, DP + 0.12, 0.1), tp, bev=0.03); tb.rotation_euler.z = yc
    for k, (dz, th) in enumerate(((0.5, 0.05), (0.95, 0.035), (1.3, 0.06))):
        q = rt * (fr + 0.004) + fh * (ff + DP / 2 - 2.2)
        ib = K.box(f"ice lens {k}", (q.x, q.y, dz), (0.012, DP, th), ice, bev=0.002); ib.rotation_euler.z = yc
    # the hole the slab leaves: dark rusty rock, flush with the face
    rk = FX.ph_mat("rock_face", scale=0.5, tint="#5A3420", name="iron rock", bump=2.0)
    SW = 0.62; SH = 0.66; sz = face.z + 0.02
    q = rt * (fr + 0.006) + fh * ff
    hole = K.box("iron rock", (q.x, q.y, sz), (0.02, SW, SH), rk, bev=0.004); hole.rotation_euler.z = yc
    q = rt * (fr + 0.11) + fh * ff
    slab = K.box("frozen slab", (q.x, q.y, sz), (0.2, SW + 0.04, SH + 0.04), fm, bev=0.05); slab.rotation_euler.z = yc
    q2 = rt * (fr + 0.11) + fh * (ff + 0.0)
    cap = K.box("slab ice", (q2.x, q2.y, sz + 0.1), (0.21, SW + 0.05, 0.05), ice, bev=0.004, parent=slab)
    down = rt * (fr + 0.34) + fh * (ff + 0.75)
    yd = math.degrees(yc)
    s.move(slab, [(0.0, Vector(slab.location), (0, 0, yd)), (t0 + 0.02, Vector(slab.location), (0, 0, yd)), (t0 + 0.07, Vector(slab.location) + rt * 0.08, (0, 12, yd)),
                  (t0 + 0.16, Vector((down.x, down.y, 0.12)), (0, 86, yd)), (1.0, Vector((down.x, down.y, 0.12)), (0, 86, yd))], by="slide", ease=False)
    s.dust(Vector((down.x, down.y, 0.1)), t0 + 0.14, w=0.9, h=0.5, dur=1.2, col=(0.5, 0.45, 0.4), dens=0.9, seed=3.0)
    rust = _mat("seep rust water", RUST, rough=0.12, emit=0.8)
    ts = t0 + 0.2
    # down the face from the rock
    q = rt * (fr + 0.016) + fh * ff
    pv = _E("seep pivot", loc=(q.x, q.y, sz - SH / 2 + 0.05))
    sp = K.box("rust seep", (q.x, q.y, (sz - SH / 2 + 0.05) / 2), (0.012, 0.16, sz - SH / 2 + 0.05), rust, bev=0.002); sp.rotation_euler.z = yc
    sp.parent = pv; sp.matrix_parent_inverse = pv.matrix_world.inverted()
    _keyscale(s, pv, [(0.0, (1, 1, 0.001)), (ts, (1, 1, 0.001)), (ts + 0.14, (1, 1, 1)), (1.0, (1, 1, 1))])
    s.appear(sp, 0.0, show=False); s.appear(sp, ts)
    for k, (off, wd, dl) in enumerate(((-0.24, 0.07, 0.03), (-0.12, 0.05, 0.09), (0.14, 0.1, 0.06), (0.25, 0.05, 0.12))):
        q3 = rt * (fr + 0.016) + fh * (ff + off)
        pv2 = _E(f"weep pivot {k}", loc=(q3.x, q3.y, sz - SH / 2 + 0.05))
        d2 = K.box(f"rust weep {k}", (q3.x, q3.y, (sz - SH / 2 + 0.05) / 2), (0.012, wd, sz - SH / 2 + 0.05), rust, bev=0.002); d2.rotation_euler.z = yc
        d2.parent = pv2; d2.matrix_parent_inverse = pv2.matrix_world.inverted()
        _keyscale(s, pv2, [(0.0, (1, 1, 0.001)), (ts + dl, (1, 1, 0.001)), (ts + dl + 0.16, (1, 1, 1)), (1.0, (1, 1, 1))])
        s.appear(d2, 0.0, show=False); s.appear(d2, ts + dl)
    # and along the ground toward the lens
    a0 = rt * (fr + 0.02) + fh * (ff + 0.1)
    pg = _E("run pivot", loc=(a0.x, a0.y, 0.02)); pg.rotation_euler.z = yc
    LN = 5.0
    rn = K.box("rust run", (a0.x - fh.x * LN / 2 + rt.x * 0.3, a0.y - fh.y * LN / 2 + rt.y * 0.3, 0.035), (0.9, LN, 0.012), rust, bev=0.004); rn.rotation_euler.z = yc
    rn.parent = pg; rn.matrix_parent_inverse = pg.matrix_world.inverted()
    _keyscale(s, pg, [(0.0, (1, 0.001, 1)), (ts + 0.12, (1, 0.001, 1)), (0.95, (1, 1, 1)), (1.0, (1, 1, 1))])
    s.appear(rn, 0.0, show=False); s.appear(rn, ts + 0.12)
    s.glow(Vector((q.x, q.y, sz)) + rt * 0.3, power=6.0, col=(1.0, 0.45, 0.1), keys=[(0.0, 0.0), (ts, 0.0), (ts + 0.15, 1.0), (1.0, 1.0)], r=0.2, name="rust glow")
    rt, fh, yc = crt, cfh, math.atan2(crt.y, crt.x)
    pk, pm = held(s, "pickaxe", [(0.0, (0.45, 0.6, 0.1)), (t0 - 0.16, (0.45, 0.6, 0.1)), (t0 - 0.06, (0.4, 0.7, 0.6)), (t0, strike), (t0 + 0.14, strike), (t0 + 0.26, (0.45, 0.6, 0.1)), (1.0, (0.45, 0.6, 0.1))],
                  height=0.75, name="pickaxe", side="L", lead=1.1)
    _keyrot(s, pm, [(0.0, (0, -10, 0)), (t0 - 0.16, (0, -10, 0)), (t0 - 0.06, (0, 30, 0)), (t0, (0, -84, 0)), (t0 + 0.14, (0, -84, 0)), (t0 + 0.26, (0, -10, 0)), (1.0, (0, -10, 0))])
    caused(s, pk, pm, slab, cap, sp, rn)
    s.act([(0.04, "look", Vector(face), 0.6), (0.05, "face", "determined"), (ts, "face", "alarmed", 1.2), (ts + 0.1, "look", Vector((a0.x, a0.y, 0)), 0.8), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["thaw ground", "brooks range", "frozen bluff", "bluff turf", "ice lens", "iron rock", "frozen slab", "slab ice", "rust seep", "rust weep", "rust wet rock", "rust run", "pickaxe", "dust"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at a tall bluff of dark frozen ground with white ice in it Data swings a pickaxe into the bank; a slab of frozen ground breaks off and drops, dark rock shows behind it, and bright orange water bleeds out of the rock, down the bluff and along the ground",
              [pk, slab, sp, rn], 0.1, 0.92, moves=[pk])
    s.orbit(0.0, 1.0, -6)
    return s.done()


# ============================================================ 4: the net, and the bear
def shot4():
    """FEELING: unease. TECHNIQUE: MEDIUM-WIDE (about 0.2), the lens cranes up a little. Blocking: Data at frame left
    on the bank of the orange river; a grizzly stands in the river at frame right, watching. Performance: he lifts a
    dip net out of the water and the only thing in it is a fish skeleton; the bear looks at it and turns away up the
    river; he looks at us."""
    s = D.Shot(globals(), "orange_riffle_bear_net")
    s.sky("afternoon", sun_az=-70, strength=1.0)
    s.hero(u=0.26, height=0.2, face_v=0.46, cam_h=0.6, yaw=36)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    lo = (0.55, 0.9, -0.5); hi = (0.55, 0.85, 0.3)
    t0 = 0.3; t1 = 0.46
    hl = s.hand_point("R", lo, 0.0)
    edge = hl.x * rt.x + hl.y * rt.y + 0.05
    def zf(x, y):
        r = x * rt.x + y * rt.y; f = x * fh.x + y * fh.y
        n = 0.03 * FX.fbm(x * 0.8, y * 0.8, seed=16)
        if r > edge + 0.1 * math.sin(f * 1.1) and r < edge + 7.5: return -0.5
        return n + (0.2 if r > edge + 7.5 else 0.0)
    terrain("river bank", zf, aid="gravel_floor_02", tint="#8E8A7E", scale=1.3, step=0.25, area=(-40, 40, -8, 50))
    river("orange river", z=-0.05, col=RUST)
    mountains(seed=15)
    forest(s, rt, fh, 26, r=(-24, 34), f=(4, 40), keep=lambda a, b: a < edge - 2.5 or a > edge + 8, seed=7)
    boulders(s, rt, fh, 9, r=(-6, 16), f=(0.5, 10), keep=lambda a, b: a < edge - 0.8 or a > edge + 7.7, seed=9)
    HL = 0.5; HR = 0.17
    net = _E("dip net"); pv = _E("net pivot", parent=net)
    st = _mat("net pole wood", "#8A6A42", rough=0.6); rim = _mat("net rim steel", "#5A5E64", rough=0.4, metal=0.9); cord = _mat("net cord", "#D9D4C4", rough=0.8)
    K.cyl("net pole", (HL / 2, 0, 0), 0.012, HL, st, rot=(0, RAD(90), 0), v=10, parent=pv)
    bpy.ops.mesh.primitive_torus_add(major_radius=HR, minor_radius=0.01, major_segments=40, minor_segments=8)
    hoop = bpy.context.object; hoop.name = "net hoop"; hoop.data.materials.append(rim); hoop.parent = pv; hoop.location = (HL + HR, 0, 0)
    bpy.ops.mesh.primitive_cone_add(vertices=18, radius1=HR, radius2=0.03, depth=0.22)
    bag = bpy.context.object; bag.name = "net bag"; bag.data.materials.append(cord); bag.parent = pv; bag.location = (HL + HR, 0, -0.11); bag.rotation_euler = (RAD(180), 0, 0)
    bpy.ops.object.select_all(action='DESELECT'); bag.select_set(True); bpy.context.view_layer.objects.active = bag
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.subdivide(number_cuts=3); bpy.ops.mesh.delete(type='ONLY_FACE'); bpy.ops.object.mode_set(mode='OBJECT')
    wf = bag.modifiers.new("mesh", 'WIREFRAME'); wf.thickness = 0.006
    sk = skeleton(s, (0, 0, 0), 0, height=0.62, name="fish skeleton")
    s.appear(sk, 0.0, show=False); s.appear(sk, t0 + 0.07)
    sk.parent = pv; sk.location = (HL + HR, 0, -0.07); sk.rotation_mode = 'XYZ'; sk.rotation_euler = (0, 0, RAD(90))
    yd = math.degrees(yc)
    _keyrot(s, pv, [(0.0, (0, 42, yd)), (t0, (0, 42, yd)), (t1, (0, -28, yd)), (1.0, (0, -28, yd))])
    s.handle(net, rel([(0.0, lo), (t0, lo), (t1, hi), (1.0, hi)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    tip = Vector((hl.x, hl.y, 0)) + rt * (HL + HR) * 0.75
    splash(s, (tip.x, tip.y, 0.0), t0 + 0.04, n=22, seed=8, col="#F2A15A", name="rust splash")
    b0 = rt * (edge + 1.45) + fh * 1.7; b0 = Vector((b0.x, b0.y, -0.22)); b1 = rt * (edge + 5.5) + fh * 9.0; b1 = Vector((b1.x, b1.y, -0.3))
    yb = yaw_to(b0, Vector((tip.x, tip.y, 0))); ya = yaw_to(b0, b1)
    bear = s.real("bear", at=tuple(b0), yaw=yb, height=2.0, name="grizzly")
    tb = 0.62
    s.move(bear, [(0.0, b0, (0, 0, yb)), (t1 + 0.04, b0, (0, 0, yb)), (t1 + 0.1, b0, (-6, 0, yb)), (tb, b0, (0, 0, yb)), (tb + 0.12, b0, (0, 0, ya)), (1.0, b1, (0, 0, ya))], by="self", ease=True)
    caused(s, net, pv, hoop, bag, sk, bear)
    s.act([(0.04, "look", Vector((tip.x, tip.y, 0)), 0.6), (0.05, "face", "pleased"), (t1 + 0.03, "face", "alarmed", 1.2), (tb, "look", bear, 0.8), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["river bank", "orange river", "brooks range", "spruce", "dip net", "net pole", "net hoop", "net bag", "fish skeleton", "grizzly", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on the bank of a bright orange river Data lifts a dip net out of the water and the only thing in it is a fish skeleton; a grizzly bear standing in the river looks at it, then turns and walks away",
              [net, sk, bear], 0.1, 0.92, moves=[net])
    s.crane(0.0, 1.0, 0.25)
    return s.done()


# ============================================================ 5: the empty rack
def shot5():
    """FEELING: unease (the question). TECHNIQUE: MEDIUM (about 0.3), a slow push. Blocking: Data at frame RIGHT in a
    river village; a wooden fish drying rack with bare poles fills the left, a log cabin behind it and the orange river
    beyond. Performance: he hangs the one fish skeleton on the bare rack; a gull lands on the rack, looks at it and
    flies off; he looks at us."""
    s = D.Shot(globals(), "village_fish_rack_cabin")
    s.sky("dawn", sun_az=-130, strength=1.1)
    s.hero(u=0.66, height=0.3, face_v=0.46, cam_h=0.7, yaw=-34)
    rt, fh, yc = basis(s)
    def zf(x, y):
        f = x * fh.x + y * fh.y
        n = 0.03 * (FX.fbm(x * 0.8, y * 0.8, seed=26) - 0.5)
        return -0.5 if 4.5 < f < 20 else n + 0.03
    terrain("village ground", zf, aid="forrest_ground_01", tint="#76704E", scale=1.3, step=0.4, area=(-40, 40, -8, 50))
    river("orange river", z=-0.06, col=RUST)
    mountains(seed=21)
    forest(s, rt, fh, 24, r=(-30, 30), f=(21, 40), seed=9)
    boulders(s, rt, fh, 8, r=(-8, 8), f=(1.5, 4.3), seed=11)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    t0 = 0.34; hang = (0.6, 0.9, 0.3)
    hh = s.hand_point("L", hang, t0)
    BW = 1.9
    wood = FX.ph_mat("weathered_planks", scale=0.6, tint="#8B7A62", name="rack wood", bump=1.6)
    rc = Vector((hh.x, hh.y, 0)) - rt * (BW / 2 - 0.12) + fh * 0.3
    yd = math.degrees(yc)
    bars = [hh.z + 0.02, hh.z + 0.36, hh.z - 0.3]
    for sgn in (-1, 1):
        for dz in (-0.3, 0.3):
            p = rc + rt * (sgn * BW / 2) + fh * dz
            K.cyl(f"rack post {sgn} {dz}", (p.x, p.y, 0.75), 0.03, 1.5, wood, v=10)
    for k, bz in enumerate(bars):
        for dz in (-0.3, 0.3):
            p = rc + fh * dz
            K.cyl(f"rack pole {k} {dz}", (p.x, p.y, bz), 0.018, BW + 0.3, wood, rot=(0, RAD(90), yc), v=10)
    pole = rc - fh * 0.3
    hx = hh.x * rt.x + hh.y * rt.y
    spot = rt * (hx - 0.16) + fh * (pole.x * fh.x + pole.y * fh.y - 0.03); spot = Vector((spot.x, spot.y, bars[0] - 0.02))
    SKH = 0.42
    hk, hm = held(s, "fish_skeleton", [(0.0, (0.5, 0.6, 0.0)), (t0 - 0.14, (0.5, 0.6, 0.0)), (t0, hang), (t0 + 0.12, (0.5, 0.6, 0.0)), (1.0, (0.5, 0.6, 0.0))], height=SKH, name="skeleton in hand", side="L", tilt=(0, 90, 0))
    stain(s, hm, [(0.0, 0.75), (1.0, 0.75)], emit=0.15)
    hung = skeleton(s, tuple(spot), yd, height=SKH, name="fish skeleton")
    hung.rotation_mode = 'XYZ'; hung.rotation_euler = (0, RAD(90), RAD(yd)); hung.location = (spot.x, spot.y, spot.z - 0.02)
    s.appear(hm, t0, show=False); s.appear(hung, 0.0, show=False); s.appear(hung, t0)
    _keyrot(s, hung, [(0.0, (0, 90, yd)), (t0, (0, 90, yd)), (t0 + 0.05, (0, 100, yd)), (t0 + 0.1, (0, 84, yd)), (t0 + 0.16, (0, 90, yd)), (1.0, (0, 90, yd))])
    cb = rc - rt * 0.2 + fh * 3.4
    s.real("house", at=(cb.x, cb.y, 0.0), yaw=yd + 200, height=3.4, pick=0, name="log cabin")
    g0 = rc - rt * 6 + fh * 3; g0 = Vector((g0.x, g0.y, 3.0)); g1 = rc - rt * 0.15 - fh * 0.3; g1 = Vector((g1.x, g1.y, bars[1] + 0.02)); g2 = rc - rt * 7 - fh * 1; g2 = Vector((g2.x, g2.y, 3.4))
    yg = yaw_to(g0, g1)
    gull = s.real("seagull", at=tuple(g0), yaw=yg, height=0.8, name="gull")
    tg = 0.56
    s.move(gull, [(0.0, g0, (0, 0, yg)), (tg - 0.12, g0, (0, 0, yg)), (tg, g1, (0, 0, yg)), (tg + 0.08, g1, (14, 0, yg + 30)), (tg + 0.2, g1, (0, 0, yg + 30)), (tg + 0.3, g2, (0, 0, yg + 180)), (1.0, g2, (0, 0, yg + 180))], by="self", ease=True)
    caused(s, hk, hm, hung, gull)
    s.act([(0.04, "look", spot, 0.6), (0.05, "face", "sad"), (tg, "look", gull, 0.8), (tg + 0.24, "face", "worried"), (0.88, "look", "lens", 1.0)])
    nm = ["village ground", "orange river", "brooks range", "spruce", "rack post", "rack pole", "fish skeleton", "skeleton in hand", "log cabin", "gull"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a river village by a log cabin a wooden fish drying rack stands bare; Data hangs one rust-stained fish skeleton on it; a gull lands on the rack, looks at the skeleton and flies off",
              [hk, hung, gull], 0.1, 0.92, moves=[hk])
    s.push(0.0, 1.0, to=Vector((spot.x, spot.y, spot.z)), k=0.08)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
