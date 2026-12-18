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


def river(name, z=-0.06, col=RUST, other=None, split=None, area=(-70, 70, -8, 64), wave=0.25, drift=(0.05, -0.3), d=(1.0, 0.0), keys=None, s=None, flip=False):
    """the river: one sheet of moving water. With `other`, the water is `other` (the clear river) on one side of a line
    and `col` (the rust) on the other, the edge wandering like two currents: rust where the point's distance along `d`
    is more than the line's (less, with flip). `split` is where the line stands; `keys` [(t, where)] MOVES it, so the
    rust is seen spreading through the clear water."""
    w = FX.water(area=area, z=z, col=col, wave=wave, rough=0.16, drift=drift, name=name)
    nt = w["mat"].node_tree; bs = nt.nodes["Principled BSDF"]; N = nt.nodes.new; L = nt.links.new
    bs.inputs["Specular IOR Level"].default_value = 0.35
    if other:
        geo = N('ShaderNodeNewGeometry'); sep = N('ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], sep.inputs[0])
        nz = N('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.55; nz.inputs['Detail'].default_value = 3.0
        mp = nt.nodes.get("water drift")
        if mp: L(mp.outputs['Vector'], nz.inputs['Vector'])
        m1 = N('ShaderNodeMath'); m1.operation = 'MULTIPLY'; L(sep.outputs['X'], m1.inputs[0]); m1.inputs[1].default_value = d[0]
        a = N('ShaderNodeMath'); a.operation = 'MULTIPLY_ADD'; L(sep.outputs['Y'], a.inputs[0]); a.inputs[1].default_value = d[1]; L(m1.outputs[0], a.inputs[2])
        b = N('ShaderNodeMath'); b.operation = 'MULTIPLY_ADD'; L(nz.outputs['Fac'], b.inputs[0]); b.inputs[1].default_value = 1.1; L(a.outputs[0], b.inputs[2])
        x0 = N('ShaderNodeValue'); x0.outputs[0].default_value = (split if split is not None else 0.0) + 0.55
        sub = N('ShaderNodeMath'); sub.operation = 'SUBTRACT'; L(b.outputs[0], sub.inputs[0]); L(x0.outputs[0], sub.inputs[1])
        mr = N('ShaderNodeMapRange'); mr.clamp = True; mr.inputs[1].default_value = -0.1; mr.inputs[2].default_value = 0.1
        if flip: mr.inputs[3].default_value = 1.0; mr.inputs[4].default_value = 0.0
        L(sub.outputs[0], mr.inputs[0])
        mix = N('ShaderNodeMixRGB'); mix.inputs[1].default_value = (*K.lin(other), 1); mix.inputs[2].default_value = (*K.lin(col), 1); L(mr.outputs[0], mix.inputs[0])
        L(mix.outputs[0], bs.inputs['Base Color'])
        rg = N('ShaderNodeMapRange'); rg.inputs[3].default_value = 0.05; rg.inputs[4].default_value = 0.28; L(mr.outputs[0], rg.inputs[0]); L(rg.outputs[0], bs.inputs['Roughness'])
        if keys:
            for t, v in keys:
                x0.outputs[0].default_value = v + 0.55; x0.outputs[0].keyframe_insert("default_value", frame=D._F(s.T(t)))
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


def water_jar(s, name, fill_hex, height=0.3, wire=0.0, emit=0.5):
    """a glass jar (the scan) with water in it, on an empty at its rim (or at the top of its wire)"""
    JH = height * D.U; e = _E(name)
    if wire: K.cyl(f"{name} wire", (0, 0, -wire / 2), 0.004, wire, _mat("jar wire steel", "#3A3D42", rough=0.4, metal=0.9), v=8, parent=e)
    jm = s.real("glass_jar", at=(0, 0, -wire - JH), yaw=0, height=height, name=f"{name} glass"); jm.parent = e
    fill = K.cyl(f"{name} water", (0, 0, -wire - JH * 0.63), JH * 0.40, JH * 0.66, _mat(f"jar water {fill_hex}", fill_hex, rough=0.2, emit=emit), v=24, parent=e)
    return e, jm, fill, JH


def leap(s, k, a, b, t0, dur=0.1, h=0.45, length=0.5):
    """a fish jumps out of the water at a and back in at b"""
    a = Vector(a); b = Vector(b); yw = yaw_to(a, b) + 90
    f = s.real("fish", at=tuple(a), yaw=yw, height=0.3, name=f"leaping fish {k}")
    keys = []
    for q in range(11):
        u = q / 10.0; p = a.lerp(b, u) + Vector((0, 0, h * 4 * u * (1 - u) - 0.12))
        keys.append((t0 + dur * u, p, (0, 50 - 100 * u, yw)))
    s.move(f, keys, by="self", ease=False)
    s.appear(f, 0.0, show=False); s.appear(f, t0); s.appear(f, t0 + dur, show=False)
    splash(s, (a.x, a.y, a.z + 0.04), t0, n=8, seed=40 + k); splash(s, (b.x, b.y, b.z + 0.04), t0 + dur, n=10, seed=60 + k)
    return f


# ============================================================ 1: the two rivers, and the duck
def shot1():
    """FEELING: curiosity. TECHNIQUE: WIDE (about 0.16), a slow push toward the duck. Blocking: Data small at frame
    left on a gravel bar in the middle of a clear blue river in a spruce valley; the right of the river is already
    rust orange. Performance: he throws a yellow rubber duck onto the blue water; the orange spreads across the river
    toward him, swallows the duck and turns it rust, and closes round his gravel bar; he looks at us."""
    s = D.Shot(globals(), "brooks_confluence_gravel_bar")
    s.sky("day", sun_az=-55, strength=1.0)
    s.hero(u=0.3, height=0.16, face_v=0.42, cam_h=1.25, yaw=30)
    rt, fh, yc = basis(s)
    def rf(x, y): return x * rt.x + y * rt.y, x * fh.x + y * fh.y
    def zf(x, y):
        r, f = rf(x, y)
        n = 0.04 * FX.fbm(x * 0.6, y * 0.6, seed=2)
        if f > 15 or r < -13 or r > 15: return n + 0.1
        if abs(f + 0.05) < 0.62 + 0.1 * math.sin(r * 1.3) and r < 1.15: return n + 0.02      # the gravel bar he stands on
        return -0.4
    terrain("gravel bar", zf, aid="gravel_floor_02", tint="#9A968C", scale=1.3, step=0.4)
    terrain("gravel bar near", lambda x, y: zf(x, y) + 0.012, aid="gravel_floor_02", tint="#9A968C", scale=1.3, step=0.07, area=(-7, 4, -2.2, 2.2))
    t0 = 0.1; t1 = 0.2; tx = 0.42
    river("two rivers", z=-0.06, col=RUST, other=CLEAR, d=(rt.x, rt.y), keys=[(0.0, 2.6), (t1, 2.3), (tx, 0.9), (0.8, -1.6), (1.0, -2.6)], s=s)
    mountains(seed=4)
    forest(s, rt, fh, 34, r=(-34, 34), f=(15.5, 40), seed=3)
    boulders(s, rt, fh, 9, r=(-6, 9), f=(2.6, 13), seed=2, size=(0.5, 1.2))
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    hp = s.hand_point("R", (0.6, 0.8, 0.3), t0)
    land_ = rt * 1.25 + fh * 1.5; land_ = Vector((land_.x, land_.y, -0.05))
    end_ = rt * 1.0 + fh * 1.3; end_ = Vector((end_.x, end_.y, -0.05))
    dk, dm = held(s, "rubber_duck", [(0.0, (0.5, 0.7, -0.1)), (t0 - 0.06, (0.4, 0.7, 0.1)), (t0, (0.6, 0.8, 0.3)), (t0 + 0.1, (0.5, 0.6, -0.1)), (1.0, (0.5, 0.6, -0.1))], height=0.8, name="duck in hand")
    yd = math.degrees(yc) + 90
    fly = s.real("rubber_duck", at=tuple(hp), yaw=yd, height=0.8, name="rubber duck")
    s.appear(dm, t0, show=False); s.appear(fly, 0.0, show=False); s.appear(fly, t0)
    s.fall(fly, hp, land_, t0, t1, spin=(0, 300, 0), bounce=0.0)
    s.move(fly, [(t1, land_, (0, 0, yd)), (t1 + 0.05, land_ + Vector((0, 0, -0.03)), (6, 0, yd)), (tx, land_.lerp(end_, 0.5), (-5, 0, yd + 15)), (1.0, end_, (4, 0, yd + 30))], by="water", ease=False)
    splash(s, tuple(land_ + Vector((0, 0, 0.05))), t1, seed=3)
    stain(s, fly, [(0.0, 0.0), (tx - 0.06, 0.0), (tx + 0.08, 1.0), (1.0, 1.0)], col=(1.0, 0.22, 0.0), emit=0.35)
    caused(s, dk, dm, fly)
    s.act([(0.04, "look", land_, 0.6), (0.05, "face", "pleased"), (tx, "face", "surprised", 1.0), (0.3, "look", fly, 0.8), (0.72, "face", "alarmed", 1.0), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["gravel bar", "gravel bar near", "two rivers", "brooks range", "spruce", "bank boulder", "rubber duck", "duck in hand", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a gravel bar in a clear blue river in a spruce valley Data throws a yellow rubber duck onto the water; bright rust orange water spreads across the river from the right, swallows the duck and turns it orange, and closes round the gravel bar he stands on",
              [fly, dk], 0.08, 0.92, moves=[dk])
    s.push(0.1, 0.8, to=Vector((land_.x, land_.y, 0.3)) - rt * 0.5, k=0.16)
    return s.done()


# ============================================================ 2: a jar of it
def shot2():
    """FEELING: curiosity. TECHNIQUE: CLOSE (about 0.42), a slow push to the two jars. Blocking: Data at frame left on
    a cut bank; a flat rock in the river edge in front of him holds a jar of clear water tagged 2017. Performance: the
    clear river behind turns rust orange from the far bank to his feet; he lowers an empty jar on a wire into it,
    lifts it out full of orange water and sets it on the rock beside the clear one, over the tag 2018."""
    s = D.Shot(globals(), "clear_creek_cutbank_jar")
    s.sky("afternoon", sun_az=-40, strength=1.0)
    s.hero(u=0.22, height=0.42, face_v=0.6, yaw=34)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    lo = (0.25, 1.0, -0.7); up = (0.5, 0.9, 0.35); over = (0.85, 1.0, 0.3)
    tw = 0.26; t0 = 0.34; t1 = 0.44; t2 = 0.56; t3 = 0.68
    hl = s.hand_point("R", lo, t0); ho = s.hand_point("R", over, t3)
    edge = hl.x * rt.x + hl.y * rt.y - 0.12
    def zf(x, y):
        r = x * rt.x + y * rt.y; f = x * fh.x + y * fh.y
        n = 0.03 * FX.fbm(x * 0.8, y * 0.8, seed=6)
        if r > edge + 0.06 * math.sin(f * 1.3) and r < edge + 6.5: return -0.5
        return n + (0.25 if r > edge + 6.5 else 0.0)
    terrain("cut bank", zf, aid="forrest_ground_01", tint="#6E6A4E", scale=1.2, step=0.25, area=(-40, 40, -8, 50))
    river("orange river", z=-0.07, col=RUST, other=CLEAR, d=(rt.x, rt.y), keys=[(0.0, edge - 2.5), (1.0, edge - 2.5)], s=s)
    mountains(seed=9)
    forest(s, rt, fh, 22, r=(-20, 30), f=(3, 38), keep=lambda a, b: a < edge - 2.5 or a > edge + 7, seed=5)
    boulders(s, rt, fh, 8, r=(-6, 14), f=(0.5, 10), keep=lambda a, b: a < edge - 0.8 or a > edge + 6.7, seed=6)
    WL = 0.12
    jar, jm, fill, JH = water_jar(s, "sample jar", RUST, wire=WL, emit=0.7)
    s.appear(fill, 0.0, show=False); s.appear(fill, t1 - 0.03)
    stain(s, jm, [(0.0, 0.0), (t0 + 0.02, 0.0), (t0 + 0.08, 1.0), (1.0, 1.0)], emit=0.5)
    top = ho.z - WL - JH - 0.004
    rc = Vector((ho.x, ho.y, 0)) + rt * 0.02
    rk = FX.ph_mat("rock_face", scale=0.5, tint="#8A8C8E", name="sample rock", bump=1.6)
    rock = K.box("sample rock", (rc.x, rc.y, (top - 0.5) / 2), (0.24, 0.30, top + 0.5), rk, bev=0.04); rock.rotation_euler.z = yc
    oc = Vector((ho.x, ho.y, 0)) - rt * 0.23 - fh * 0.35
    rock2 = K.box("sample rock old", (oc.x, oc.y, (top - 0.5) / 2), (0.24, 0.22, top + 0.5), rk, bev=0.04); rock2.rotation_euler.z = yc
    old, om, of_, _ = water_jar(s, "clear jar", "#7FD4EE", emit=0.35)
    old.location = (oc.x, oc.y, top + JH)
    seat, sm, sf, _ = water_jar(s, "rust jar", RUST, emit=0.7)
    seat.location = (ho.x, ho.y, top + JH)
    stain(s, sm, [(0.0, 1.0), (1.0, 1.0)], emit=0.5)
    s.appear(seat, 0.0, show=False); s.appear(seat, t3); s.appear(jar, t3, show=False)
    white = _mat("tag white", "#F5F5F0", rough=0.6); ink = _mat("tag ink", "#111111", rough=0.6)
    for body, base, df in (("2017", oc, 0.114), ("2018", Vector((ho.x, ho.y, 0)), 0.154)):
        q = base - fh * df
        tg = K.box(f"tag {body}", (q.x, q.y, top - 0.075), (0.145, 0.006, 0.09), white, bev=0.002); tg.rotation_euler.z = yc
        K.text(f"tag {body} text", body, (q.x - fh.x * 0.005, q.y - fh.y * 0.005, top - 0.075), 0.05, (RAD(90), 0, yc), ink, extrude=0.002)
    print("JAR rock top", round(top, 2), "dip", round(hl.z - WL - JH, 2), "ho r,f", round(ho.x*rt.x+ho.y*rt.y,2), round(ho.x*fh.x+ho.y*fh.y,2), "hl r,f", round(hl.x*rt.x+hl.y*rt.y,2), round(hl.x*fh.x+hl.y*fh.y,2))
    s.handle(jar, rel([(0.0, (0.5, 0.8, 0.0)), (t0 - 0.08, (0.5, 0.8, 0.0)), (t0, lo), (t1, lo), (t2, up), (t3, over), (t3 + 0.1, (0.5, 0.8, 0.0)), (1.0, (0.5, 0.8, 0.0))], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    splash(s, (hl.x, hl.y, -0.02), t0 + 0.02, n=14, seed=5, col="#F2A15A", name="rust splash")
    caused(s, jar, jm, fill, seat, sm, sf)
    s.act([(0.04, "look", Vector((hl.x, hl.y, 0)) + rt * 3.0, 0.6), (0.05, "face", "pleased"), (tw - 0.06, "face", "alarmed", 1.2), (t0, "look", Vector((hl.x, hl.y, 0)), 0.6), (t3, "look", seat, 0.8), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["cut bank", "orange river", "brooks range", "spruce", "bank boulder", "sample jar", "clear jar", "rust jar", "sample rock", "tag", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a cut bank a clear blue river turns bright rust orange from the far bank to Data's feet; he lowers an empty glass jar on a wire into it, lifts it out full of orange water and sets it on a flat rock beside a jar of clear water, over tags that read 2017 and 2018",
              [jar, seat], 0.06, 0.9, moves=[jar])
    s.push(0.3, 1.0, to=Vector((ho.x, ho.y, top + 0.2)) - rt * 0.14, k=0.05)
    return s.done()


# ============================================================ 3: the frozen bank breaks open
def shot3():
    """FEELING: dread. TECHNIQUE: MEDIUM (about 0.28), a slow orbit. Blocking: Data at frame RIGHT, a tall bluff of
    dark frozen ground with white ice in it filling the left. Performance: he swings a pickaxe into the bluff; a slab
    of frozen ground breaks off and drops; dark rock shows behind it and bright orange water bleeds out of the rock,
    down the bluff and along the ground toward the lens; he looks at us."""
    s = D.Shot(globals(), "frozen_bluff_pickaxe")
    s.sky("day", sun_az=-120, strength=1.1)
    s.hero(u=0.7, height=0.28, face_v=0.5, cam_h=0.8, yaw=-38)
    rt, fh, yc = basis(s)
    def zf(x, y): return 0.03 * FX.fbm(x * 0.7, y * 0.7, seed=8)
    terrain("thaw ground", zf, aid="brown_mud", tint="#8A7E6A", scale=1.2, step=0.25, area=(-40, 40, -8, 50))
    mountains(seed=12)
    s.act([(0.02, "step", (-0.06, -0.14), 0.9)])
    t0 = 0.34; strike = (0.55, 0.9, 0.35); PH = 0.75 * D.U
    hs = s.hand_point("L", strike, t0)
    A = RAD(42); crt, cfh = rt, fh
    n_ = (crt * math.cos(A) - cfh * math.sin(A)).normalized(); tg_ = (cfh * math.cos(A) + crt * math.sin(A)).normalized()
    tipv = hs - crt * (PH * 0.86)
    rt, fh, yc = n_, tg_, math.atan2(n_.y, n_.x)             # from here the bluff is built in its own frame
    face = tipv
    fr = face.x * rt.x + face.y * rt.y
    ff = face.x * fh.x + face.y * fh.y
    fm = FX.ph_mat("brown_mud", scale=0.8, tint="#A08A6C", name="frozen ground", bump=2.4)
    ice = _mat("ground ice", "#BFE3F2", rough=0.08, emit=0.12)
    W = 9.0; DP = 9.0; H = 1.7
    c = rt * (fr - W / 2) + fh * (ff + DP / 2 - 2.2)
    bl = K.box("frozen bluff", (c.x, c.y, H / 2), (W, DP, H), fm, bev=0.03); bl.rotation_euler.z = yc
    tp = FX.ph_mat("forrest_ground_01", scale=1.2, tint="#8A8A5A", name="bluff turf", bump=1.5)
    tb = K.box("bluff turf", (c.x, c.y, H + 0.04), (W + 0.12, DP + 0.12, 0.1), tp, bev=0.03); tb.rotation_euler.z = yc
    rnd = random.Random(3)
    icem = FX.ph_mat("snow_02", scale=0.5, tint="#A9DDF2", name="wedge ice", bump=1.8, rough=0.12)
    for k in range(11):                                         # ice wedges: pale blue ice standing in the frozen ground
        off = -2.1 + k * 0.74 + rnd.uniform(-0.15, 0.15)
        if abs(off) < 0.5: continue
        wd = rnd.uniform(0.16, 0.34); hh_ = rnd.uniform(0.7, 1.3)
        q = rt * (fr + 0.0) + fh * (ff + off)
        bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=wd, radius2=0.015, depth=hh_)
        ib = bpy.context.object; ib.name = f"ice lens {k}"; ib.data.materials.append(icem)
        ib.location = (q.x, q.y, H - hh_ / 2 - 0.01); ib.rotation_euler = (RAD(180), 0, yc + rnd.uniform(-0.3, 0.3)); ib.scale = (0.22, 1.0, 1.0)
    for k in range(26):                                         # icicles under the turf lip
        off = -2.3 + k * 0.34 + rnd.uniform(-0.1, 0.1); hh_ = rnd.uniform(0.08, 0.22)
        if abs(off) < 0.36: continue
        q = rt * (fr + 0.03) + fh * (ff + off)
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.022, radius2=0.002, depth=hh_)
        ic = bpy.context.object; ic.name = f"ice lens icicle {k}"; ic.data.materials.append(ice); ic.location = (q.x, q.y, H - hh_ / 2); ic.rotation_euler = (RAD(180), 0, 0)
    fr_m = FX.ph_mat("snow_02", scale=0.8, tint="#EAF4F8", name="bluff frost", bump=1.2)
    q = rt * (fr + 0.003) + fh * (ff + DP / 2 - 2.2)
    fb = K.box("ice lens frost", (q.x, q.y, 0.16), (0.012, DP, 0.3), fr_m, bev=0.004); fb.rotation_euler.z = yc
    # the hole the slab leaves: dark rusty rock, flush with the face
    rk = FX.ph_mat("rock_face", scale=0.5, tint="#5A3420", name="iron rock", bump=2.0)
    SW = 0.62; SH = 0.66; sz = face.z + 0.02
    q = rt * (fr + 0.006) + fh * ff
    hole = K.box("iron rock", (q.x, q.y, sz), (0.02, SW, SH), rk, bev=0.004); hole.rotation_euler.z = yc
    q = rt * (fr + 0.11) + fh * ff
    slab = K.box("frozen slab", (q.x, q.y, sz), (0.2, SW + 0.04, SH + 0.04), fm, bev=0.05); slab.rotation_euler.z = yc
    q2 = rt * (fr + 0.11) + fh * (ff + 0.0)
    cap = K.box("slab ice", (q2.x, q2.y, sz + 0.1), (0.21, SW + 0.05, 0.05), ice, bev=0.004, parent=slab)
    down = rt * (fr + 0.13) + fh * (ff - 0.8)
    yd = math.degrees(yc)
    s.move(slab, [(0.0, Vector(slab.location), (0, 0, yd)), (t0 + 0.07, Vector(slab.location), (0, 0, yd)), (t0 + 0.11, Vector(slab.location) + Vector((0, 0, -0.12)) - fh * 0.1, (14, 0, yd)),
                  (t0 + 0.2, Vector((down.x, down.y, 0.34)), (86, 0, yd)), (1.0, Vector((down.x, down.y, 0.34)), (86, 0, yd))], by="slide", ease=False)
    s.debris(Vector((face.x, face.y, sz)) + rt * 0.12, 26, t0 + 0.01, fm, speed=1.4, size=(0.03, 0.07), seed=4, spread=0.9, up=0.8)
    s.debris(Vector((face.x, face.y, sz)) + rt * 0.12, 12, t0 + 0.01, ice, speed=1.2, size=(0.02, 0.05), seed=6, spread=0.9, up=0.9)
    s.dust(Vector((down.x, down.y, 0.1)), t0 + 0.18, w=0.9, h=0.5, dur=1.2, col=(0.5, 0.45, 0.4), dens=0.9, seed=3.0)
    rust = _mat("seep rust water", RUST, rough=0.12, emit=0.8)
    ts = t0 + 0.2
    # down the face from the rock
    q = rt * (fr + 0.016) + fh * ff
    pv = _E("seep pivot", loc=(q.x, q.y, sz + 0.08))
    sp = K.box("rust seep", (q.x, q.y, (sz + 0.08) / 2), (0.012, 0.16, sz + 0.08), rust, bev=0.002); sp.rotation_euler.z = yc
    bpy.context.view_layer.update(); sp.parent = pv; sp.matrix_parent_inverse = pv.matrix_world.inverted()
    _keyscale(s, pv, [(0.0, (1, 1, 0.001)), (ts, (1, 1, 0.001)), (ts + 0.14, (1, 1, 1)), (1.0, (1, 1, 1))])
    s.appear(sp, 0.0, show=False); s.appear(sp, ts)
    for k, (off, wd, dl) in enumerate(((-0.24, 0.07, 0.03), (-0.12, 0.05, 0.09), (0.14, 0.1, 0.06), (0.25, 0.05, 0.12))):
        q3 = rt * (fr + 0.016) + fh * (ff + off)
        pv2 = _E(f"weep pivot {k}", loc=(q3.x, q3.y, sz + 0.08))
        d2 = K.box(f"rust weep {k}", (q3.x, q3.y, (sz + 0.08) / 2), (0.012, wd, sz + 0.08), rust, bev=0.002); d2.rotation_euler.z = yc
        bpy.context.view_layer.update(); d2.parent = pv2; d2.matrix_parent_inverse = pv2.matrix_world.inverted()
        _keyscale(s, pv2, [(0.0, (1, 1, 0.001)), (ts + dl, (1, 1, 0.001)), (ts + dl + 0.16, (1, 1, 1)), (1.0, (1, 1, 1))])
        s.appear(d2, 0.0, show=False); s.appear(d2, ts + dl)
    # and along the ground toward the lens
    foot = rt * (fr + 0.02) + fh * ff
    fq = foot.x * cfh.x + foot.y * cfh.y; LN = fq + 2.4
    a0 = Vector((foot.x, foot.y, 0)) - cfh * (LN / 2) - crt * 0.12
    pg = _E("run pivot", loc=(foot.x - crt.x * 0.12, foot.y - crt.y * 0.12, 0.03)); pg.rotation_euler.z = math.atan2(crt.y, crt.x)
    rn = K.box("rust run", (a0.x, a0.y, 0.05), (0.46, LN, 0.014), rust, bev=0.005); rn.rotation_euler.z = math.atan2(crt.y, crt.x)
    bpy.context.view_layer.update(); rn.parent = pg; rn.matrix_parent_inverse = pg.matrix_world.inverted()
    _keyscale(s, pg, [(0.0, (1, 0.001, 1)), (ts + 0.1, (1, 0.001, 1)), (ts + 0.24, (1, 1, 1)), (1.0, (1, 1, 1))])
    s.appear(rn, 0.0, show=False); s.appear(rn, ts + 0.1)
    s.glow(Vector((q.x, q.y, sz)) + rt * 0.3, power=6.0, col=(1.0, 0.45, 0.1), keys=[(0.0, 0.0), (ts, 0.0), (ts + 0.15, 1.0), (1.0, 1.0)], r=0.2, name="rust glow")
    rt, fh, yc = crt, cfh, math.atan2(crt.y, crt.x)
    pk, pm = held(s, "pickaxe", [(0.0, (0.6, 0.35, 0.05)), (t0 - 0.18, (0.6, 0.35, 0.05)), (t0 - 0.07, (0.5, 0.85, 0.5)), (t0, strike), (t0 + 0.07, strike), (t0 + 0.2, (0.6, 0.35, 0.05)), (1.0, (0.6, 0.35, 0.05))],
                  height=0.75, yaw=90, name="pickaxe", side="L", lead=1.1)
    _keyrot(s, pm, [(0.0, (-10, 0, 90)), (t0 - 0.18, (-10, 0, 90)), (t0 - 0.07, (30, 0, 90)), (t0, (-84, 0, 90)), (t0 + 0.07, (-84, 0, 90)), (t0 + 0.2, (-10, 0, 90)), (1.0, (-10, 0, 90))])
    caused(s, pk, pm, slab, cap, sp, rn)
    s.act([(0.14, "look", Vector(face), 1.0), (0.05, "face", "determined"), (ts, "face", "alarmed", 1.2), (ts + 0.1, "look", Vector((a0.x, a0.y, 0)), 0.8), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["thaw ground", "brooks range", "frozen bluff", "bluff turf", "ice lens", "iron rock", "frozen slab", "slab ice", "rust seep", "rust weep", "rust run", "pickaxe", "dust", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at a tall bluff of frozen ground with pale blue ice wedges in it Data swings a pickaxe into the bank; a slab of frozen ground breaks off and drops, dark rock shows behind it, and bright orange water bleeds out of the rock, down the bluff and along the ground toward the lens",
              [pk, slab, sp, rn], 0.1, 0.92, moves=[pk])
    s.orbit(0.0, 1.0, -6)
    return s.done()


# ============================================================ 4: the net, and the bear
def shot4():
    """FEELING: unease. TECHNIQUE: MEDIUM-WIDE (about 0.2), the lens cranes up a little. Blocking: Data at frame left
    on the bank of a clear blue river with fish jumping in it; a grizzly waits in the shallows far right.
    Performance: rust orange water comes down the river and the fish stop jumping; he dips his net into the orange and
    lifts out only a fish skeleton; the bear turns and leaves; he looks at us."""
    s = D.Shot(globals(), "orange_riffle_bear_net")
    s.sky("afternoon", sun_az=-70, strength=1.0)
    s.hero(u=0.26, height=0.2, face_v=0.44, cam_h=0.95, yaw=36)
    rt, fh, yc = basis(s)
    s.act([(0.03, "step", (0.06, -0.14), 0.9)])
    lo = (0.55, 0.9, -0.5); hi = (0.55, 0.85, 0.3); rest = (0.5, 0.8, 0.2)
    tw0 = 0.16; tw1 = 0.42; td = 0.48; t0 = 0.54; t1 = 0.66
    hl = s.hand_point("R", lo, t0)
    edge = hl.x * rt.x + hl.y * rt.y + 0.05
    def zf(x, y):
        r = x * rt.x + y * rt.y; f = x * fh.x + y * fh.y
        n = 0.03 * FX.fbm(x * 0.8, y * 0.8, seed=16)
        if r > edge + 0.1 * math.sin(f * 1.1) and r < edge + 7.5: return -0.5
        return n + (0.2 if r > edge + 7.5 else 0.0)
    terrain("river bank", zf, aid="gravel_floor_02", tint="#8E8A7E", scale=1.3, step=0.25, area=(-40, 40, -8, 50))
    river("orange river", z=-0.05, col=RUST, other=CLEAR, d=(fh.x, fh.y), keys=[(0.0, 3.7), (1.0, 3.7)], s=s, flip=True)
    mountains(seed=15)
    forest(s, rt, fh, 26, r=(-24, 34), f=(4, 40), keep=lambda a, b: a < edge - 2.5 or a > edge + 8, seed=7)
    boulders(s, rt, fh, 9, r=(-6, 16), f=(0.5, 10), keep=lambda a, b: a < edge - 0.8 or a > edge + 7.7, seed=9)
    rnd = random.Random(5)
    for k in range(11):
        r_ = edge + rnd.uniform(0.8, 2.6); f_ = rnd.uniform(4.3, 6.6); tk = 0.01 + k * 0.085
        a = rt * r_ + fh * f_; b = rt * (r_ + rnd.choice((-1, 1)) * rnd.uniform(0.45, 0.7)) + fh * (f_ - 0.15)
        leap(s, k, (a.x, a.y, -0.05), (b.x, b.y, -0.05), tk, dur=0.1, h=rnd.uniform(0.45, 0.7))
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
    _keyrot(s, pv, [(0.0, (0, -50, yd)), (td - 0.08, (0, -50, yd)), (td, (0, 42, yd)), (t0, (0, 42, yd)), (t1, (0, -28, yd)), (1.0, (0, -28, yd))])
    s.handle(net, rel([(0.0, rest), (td - 0.08, rest), (td, lo), (t0, lo), (t1, hi), (1.0, hi)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    tip = Vector((hl.x, hl.y, 0)) + rt * (HL + HR) * 0.75
    splash(s, (tip.x, tip.y, 0.0), td, n=18, seed=8, col="#F2A15A", name="rust splash")
    splash(s, (tip.x, tip.y, 0.0), t0 + 0.05, n=22, seed=9, col="#F2A15A", name="rust splash")
    b0 = rt * (edge + 2.7) + fh * 5.6; b0 = Vector((b0.x, b0.y, -0.22)); b1 = rt * (edge + 8.5) + fh * 9.0; b1 = Vector((b1.x, b1.y, 0.2))
    yb = yaw_to(b0, Vector((tip.x, tip.y, 0)) + fh * 2.0); ya = yaw_to(b0, b1)
    bear = s.real("bear", at=tuple(b0), yaw=yb, height=2.3, name="grizzly")
    tb = 0.74
    s.move(bear, [(0.0, b0, (0, 0, yb)), (tw1, b0, (0, 0, yb)), (tw1 + 0.06, b0, (-6, 0, yb)), (tb, b0, (0, 0, yb)), (tb + 0.1, b0, (0, 0, ya)), (1.0, b0.lerp(b1, 0.6), (0, 0, ya))], by="self", ease=True)
    caused(s, net, pv, hoop, bag, sk, bear)
    s.act([(0.04, "look", Vector((tip.x, tip.y, 0)) + rt * 1.5 + fh * 2, 0.6), (0.05, "face", "pleased"), (tw1 - 0.12, "face", "alarmed", 1.0), (td - 0.04, "look", Vector((tip.x, tip.y, 0)), 0.6), (td, "face", "determined"), (t1 + 0.02, "face", "sad", 1.2), (0.9, "look", "lens", 1.0)])
    nm = ["river bank", "orange river", "brooks range", "spruce", "bank boulder", "dip net", "net pole", "net hoop", "net bag", "fish skeleton", "grizzly", "leaping fish", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on the bank of a clear blue river fish are jumping and a grizzly waits in the shallows; bright rust orange water comes down the river and the fish stop jumping; Data dips his net into the orange water and lifts out only a fish skeleton, and the bear turns and walks away",
              [net, sk, bear], 0.04, 0.94, moves=[net])
    s.crane(0.0, 1.0, 0.25)
    return s.done()


# ============================================================ 5: the empty rack
def shot5():
    """FEELING: unease (the question). TECHNIQUE: MEDIUM (about 0.3), a slow push. Blocking: Data at frame RIGHT on
    the bank at a river village: log cabins and a fish drying rack at frame left, the clear blue river behind them.
    Performance: he lifts a jar of clear river water to drink; rust orange water comes down the river behind him and
    runs past the cabins; he stops, lowers the jar and looks at us."""
    s = D.Shot(globals(), "village_fish_rack_cabin")
    s.sky("dawn", sun_az=-130, strength=1.1)
    s.hero(u=0.66, height=0.3, face_v=0.46, cam_h=0.9, yaw=-34)
    rt, fh, yc = basis(s)
    def zf(x, y):
        f = x * fh.x + y * fh.y
        n = 0.03 * FX.fbm(x * 0.8, y * 0.8, seed=26)
        return -0.5 if 2.2 < f < 7.2 else n + 0.03
    terrain("village ground", zf, aid="forrest_ground_01", tint="#76704E", scale=1.3, step=0.3, area=(-40, 40, -8, 50))
    tw0 = 0.16; tw1 = 0.7
    river("orange river", z=-0.06, col=RUST, other=CLEAR, d=(rt.x, rt.y), keys=[(0.0, 2.6), (1.0, -1.0)], s=s)
    mountains(seed=21)
    forest(s, rt, fh, 26, r=(-30, 30), f=(11, 38), seed=9)
    boulders(s, rt, fh, 6, r=(-8, 8), f=(0.9, 2.0), keep=lambda a, b: abs(a) > 1.0 and not (-2.2 < a < -0.2), seed=11)
    s.act([(0.02, "step", (-0.06, -0.14), 0.9)])
    yd = math.degrees(yc)
    for k, (r_, f_, yw, hgt) in enumerate(((-2.6, 8.6, 190, 3.6), (0.4, 9.4, 170, 3.4), (-5.6, 9.0, 200, 3.8))):
        q = rt * r_ + fh * f_
        s.real("house", at=(q.x, q.y, 0.0), yaw=yd + yw, height=hgt, pick=0, name=f"log cabin {k}")
    wood = FX.ph_mat("weathered_planks", scale=0.6, tint="#8B7A62", name="rack wood", bump=1.6)
    rc = rt * -1.2 + fh * 1.25; BW = 1.4
    for sgn in (-1, 1):
        p = rc + rt * (sgn * BW / 2)
        K.cyl(f"rack post {sgn}", (p.x, p.y, 0.6), 0.035, 1.2, wood, v=10)
    for k, bz in enumerate((0.5, 0.8, 1.1)):
        K.cyl(f"rack pole {k}", (rc.x, rc.y, bz), 0.022, BW + 0.24, wood, rot=(0, RAD(90), yc), v=10)
    t0 = 0.3; t1 = 0.62
    rest = (0.6, 0.5, -0.1); sip = (0.95, 0.95, 0.22)
    jar, jm, fill, JH = water_jar(s, "drinking jar", "#7FD4EE", height=0.26, emit=0.35)
    for x in (jm, fill): x.location.z += JH * 0.5
    s.handle(jar, rel([(0.0, rest), (t0 - 0.14, rest), (t0, sip), (t1, sip), (t1 + 0.14, rest), (1.0, rest)], n=40), side="L", back=None, both=False, under=0.0, lead=0.9)
    far = rt * 6.0 + fh * 6.0; near = rt * -1.0 + fh * 4.0
    caused(s, jar, jm, fill)
    s.act([(0.14, "look", jar, 1.0), (0.05, "face", "pleased"), (t0 + 0.12, "look", Vector((far.x, far.y, 0)), 1.2), (t0 + 0.2, "face", "alarmed", 1.2), (tw1 - 0.06, "look", Vector((near.x, near.y, 0)), 1.4), (0.9, "look", "lens", 1.0), (0.92, "face", "worried")])
    nm = ["village ground", "orange river", "brooks range", "spruce", "bank boulder", "rack post", "rack pole", "log cabin", "drinking jar"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on the bank of a clear blue river, across from a village of log cabins and beside a bare fish drying rack, Data lifts a jar of clear river water to drink; bright rust orange water comes down the clear blue river behind him and runs past the cabins; he stops and lowers the jar",
              [jar], 0.06, 0.94, moves=[jar])
    s.push(0.0, 1.0, to=Vector((near.x, near.y, 0.5)), k=0.07)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
