"""How an Amazon lake got hot enough to cook its dolphins (UC Santa Barbara, 6 Nov 2025, on the Science paper led by Ayan
Fleischmann: Lake Tefe's water passed 40 C in Sept-Oct 2023, its area fell about 75%, most of what was left was under
half a metre deep, more than 200 river dolphins died; sun like a heat lamp, muddy water, and above all no wind: "wind
can cool bodies of water like a child blowing on a bowl of soup"; again in 2024). Five built places, a planned size and
move each, and Data does the work in every one: the steaming brown shore where pink dolphins circle and he pulls his
thermometer out of the water (medium, push); the shrunken lake, sliding away from the canoe he hauls over the mud past
a stranded dolphin (wide, crane); knee-deep shallows under a noon sun where he sounds the depth beside a capybara
soaking like it is a hot tub (close, push); a shore where he switches off the fan, the flag drops and the steam closes
over the lake (medium, orbit); the shore at dusk where he tips ice into the lake and a dolphin spits it back (medium-wide,
crane)."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
BROWN = "#7C5B3A"                        # the one colour of the lake in every shot
MUDC = "#9A7E5E"                         # the shore mud


def _P(o, parent):
    o.parent = parent; o.matrix_parent_inverse.identity(); return o


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyloc(s, o, keys):
    for t, v in keys:
        o.location = v; o.keyframe_insert("location", frame=D._F(s.T(t)))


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


def pave(name, area, aid, tint=None, scale=1.2, z=0.0, bump=1.0, zfn=None, step=None):
    m = FX.ph_mat(aid, scale=scale, tint=tint, name=f"{name} {aid}", bump=bump)
    o = FX.grid(name, area[0], area[1], area[2], area[3], zfn or (lambda x, y: 0.0), m, step=step or max(0.5, (area[1] - area[0]) / 60))
    o.location.z = z
    return o


def key_color(s, m, keys):
    """a material's colour keyed over the shot: [(t, hex)]"""
    b = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    for t, hx in keys:
        b.default_value = (*K.lin(hx), 1); b.keyframe_insert("default_value", frame=D._F(s.T(t)))


def jet(s, name, a, b, t_on, t_off, w=0.05):
    """a stream of water from a to b: the kit's gas, white, turned along the stream (firestorm's hose spray)"""
    a = Vector(a); dv = Vector(b) - a; L = max(dv.length, 0.05)
    o = FX.gas(name, (0, 0, 0), w=w, h_fire=0.02, h_smoke=L, lean=(0.0, 0.0), fire=0.0, flame_d=0.0, smoke_d=9.0,
               smoke=(0.85, 0.92, 0.97), rise=4.0, keys=[(0.0, 0.0), (s.T(t_on), 0.0), (s.T(t_on + 0.04), 1.0), (s.T(t_off), 1.0), (s.T(min(1.0, t_off + 0.04)), 0.0), (s.T(1.0), 0.0)],
               spread=0.06, foot=0.02)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = dv.to_track_quat('Z', 'Y'); o.location = a + dv * 0.5
    s._caused = getattr(s, "_caused", set()) | {o.name}
    return o


def spit(dip=0.3, r=0.36):
    """he stands on the tip of a mud spit that runs in from frame left: brown water in front of him and all round"""
    def zf(x, y):
        ax, ay = -40.0, -3.0; t = max(0.0, min(1.0, (x * ax + y * ay) / (ax * ax + ay * ay)))
        d = math.hypot(x - ax * t, y - ay * t) - r * (1.0 + 6.0 * t) + 0.08 * (FX.fbm(x * 1.3, y * 1.3, seed=5) - 0.5)
        return 0.03 * FX.fbm(x * 0.7, y * 0.7, seed=3) if d < 0 else -min(dip, d * 0.9) - 0.02
    return zf


def shore(s, lake_y=1.3, far=40.0, dip=0.0, name="tefe lake", zfn=None, z=0.015, snags=True, seed=11):
    if zfn is not None and z == 0.015: z = -0.035
    """the brown floodplain lake from lake_y out to a far bank of rainforest; mud shore under and in front of it"""
    pave("shore mud", (-70, 70, -8, far + 2), "brown_mud", tint=MUDC, scale=1.1, bump=1.6,
         zfn=zfn or (lambda x, y: (0.03 * FX.fbm(x * 0.5, y * 0.5, seed=3) if y < lake_y else -dip - 0.02)))
    if zfn is not None:
        pave("shore mud near", (-9, 9, -7, 9), "brown_mud", tint=MUDC, scale=1.1, bump=1.6, zfn=lambda x, y: zfn(x, y) + 0.012, step=0.12)
    w = FX.water(area=(-90, 90, lake_y, far + 1), z=z, col=BROWN, wave=0.12, rough=0.12, drift=(0.03, 0.01), name=name)
    gm = FX.ph_mat("leafy_grass", scale=3.0, tint="#2E5A2C", name="far bank canopy", bump=1.5)
    FX.grid("far bank", -110, 110, far, far + 30, lambda x, y: min(1.0, (y - far) / 4.0) * (3.2 + 2.6 * FX.fbm(x * 0.09, y * 0.2, seed=seed)), gm, step=1.5)
    s.grove(["island_tree_01", "island_tree_02", "shrub_04"], 30, u=(-1.2, 2.2), depth=(far - 1.0, far + 5.0), scale=(3.0, 5.0), clear=1.2, seed=seed, name="far forest")
    if snags: s.grove(["dead_tree_trunk", "dead_tree_trunk_02"], 6, u=(-0.6, 1.6), depth=(4.0, far * 0.7), scale=(0.7, 1.2), clear=2.0, seed=seed + 2, name="drowned snag")
    return w["water"]


def cheap(v, rate=12.0):
    """soft, featureless steam marches in long steps: it looks the same and renders several times faster"""
    for sl in getattr(v, "material_slots", []):
        try: sl.material.cycles.volume_step_rate = rate
        except Exception: pass
    return v


def steam(s, pts, dens=0.9, keys=None, name="lake steam"):
    """wisps of steam standing on the water: each (x, y, w, h) is a cluster of thin columns"""
    out = []; rnd = random.Random(7)
    for k, (x, y, w, h) in enumerate(pts):
        for j in range(1):   # one column a cluster: three made a frame take minutes on the card
            v = FX.steam(base=(x + rnd.uniform(-w, w) * 0.4, y + rnd.uniform(-w, w) * 0.3, 0.03), w=w * rnd.uniform(0.4, 0.5), h=h * rnd.uniform(0.6, 1.0), dens=dens,
                         seed=3.0 + 1.7 * k + 0.6 * j, keys=keys, name=name, lean=(0.05, 0.0))
            out.append(cheap(v["volume"]))
    caused(s, out)
    return out


def roll(s, pts, dens=2.2, keys=None, name="lake steam roll"):
    """thick white steam rolling off the water close to the lens: wide low columns"""
    out = []
    for k, (x, y, w, h) in enumerate(pts[:1]):   # ONE near column: every near column doubled the frame time on the card
        v = FX.steam(base=(x, y, 0.02), w=w * 0.8, h=min(h, 1.4), dens=dens, seed=11.0 + 2.3 * k, keys=keys, name=name, lean=(0.12, 0.0))
        out.append(cheap(v["volume"]))
    caused(s, out)
    return out


def bob(s, o, p, yaw, roll_deg=0.0, n=13, amp=0.03, sway=5.0, ph=0.0):
    """a body floating at the surface: it rides the water, rolling a little"""
    keys = []
    for i in range(n):
        t = i / (n - 1)
        keys.append((t, Vector((p[0], p[1], p[2] + amp * math.sin(i * 1.3 + ph))), (0, roll_deg + sway * math.sin(i * 0.9 + ph), yaw + 3 * math.sin(i * 0.7 + ph))))
    s.move(o, keys, by="water", ease=False)


def boil(s, c, n=16, spread=0.8, r=0.05, seed=3, z=-0.02, name="boil bubble"):
    """the water BOILS: pale bubbles swell and burst on the surface, one after another, the whole shot"""
    rnd = random.Random(seed); m = _mat("boil bubble pale", "#E9DCC6", rough=0.08); out = []
    for k in range(n):
        a = rnd.uniform(0, 6.283); d = spread * math.sqrt(rnd.random()); rr = r * rnd.uniform(0.6, 1.5)
        o = K.sph(name, (c[0] + d * math.cos(a), c[1] + d * math.sin(a), z), rr, m, seg=16, ring=8)
        t = rnd.uniform(0.0, 0.3); keys = []
        while t < 1.0:
            keys += [(t, (0.05, 0.05, 0.05)), (min(1.0, t + 0.09), (1, 1, 0.7)), (min(1.0, t + 0.11), (0.05, 0.05, 0.05))]; t += rnd.uniform(0.16, 0.3)
        _keyscale(s, o, keys); out.append(o)
    caused(s, out)
    return out


def pink(o, hexc="#C77F8D", k=0.5):
    """the Amazon river dolphin is pink: its scanned skin, tinted"""
    seen = set()
    for x in [o] + list(o.children_recursive):
        if x.type != 'MESH': continue
        for md in list(x.modifiers):
            if md.type == 'ARMATURE': x.modifiers.remove(md)      # a rigged game model: its rest pose, where it is placed
        for sl in x.material_slots:
            m = sl.material
            if not m or m.name in seen or not m.use_nodes: continue
            seen.add(m.name); nt = m.node_tree; bs = nt.nodes.get("Principled BSDF")
            if not bs: continue
            inp = bs.inputs["Base Color"]; mix = nt.nodes.new("ShaderNodeMixRGB"); mix.blend_type = 'MIX'; mix.inputs[0].default_value = k
            mix.inputs[2].default_value = (*K.lin(hexc), 1)
            if inp.is_linked:
                nt.links.new(inp.links[0].from_socket, mix.inputs[1])
            else:
                mix.inputs[1].default_value = inp.default_value
            nt.links.new(mix.outputs[0], inp)
    return o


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


def dolphin(s, name, p, yaw=0.0, height=None):
    return pink(s.real("dolphin", at=tuple(p), yaw=yaw, name=name, height=height))


# ============================================================ 1: the thermometer and the floating dolphin
def shot1():
    """FEELING: danger. TECHNIQUE: MEDIUM (about 0.3), a slow orbit. Blocking: Data at frame left on the tip of a mud
    spit; right beside it, big in the lower right of the frame, a pink river dolphin floats on its side in the
    steaming brown water, a second one beyond it. Performance: he pulls a big thermometer up out of the water beside
    the dolphin, steam pouring off it, reads it in alarm, looks down at the dolphin, then at us."""
    s = D.Shot(globals(), "tefe_shore_thermometer_dolphins")
    s.sky("dawn", sun_az=-40, strength=1.1)
    s.hero(u=0.28, height=0.3, face_v=0.52, cam_h=0.5, yaw=18)
    rt, fh, yc = basis(s)
    lake = shore(s, lake_y=-7.0, zfn=spit(), seed=11)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    a0 = s.at(0.76, D0 - 0.4); a1 = s.at(0.62, D0 + 2.6)
    d0 = dolphin(s, "pink dolphin 0", (a0.x, a0.y, -0.2), height=0.6)
    bob(s, d0, (a0.x, a0.y, -0.13), yaw=70, roll_deg=28)
    d1 = dolphin(s, "pink dolphin 1", (a1.x, a1.y, -0.2), height=0.7)
    bob(s, d1, (a1.x, a1.y, -0.14), yaw=-40, roll_deg=-22, ph=1.7)
    fins = [d0, d1]; caused(s, fins)
    st = roll(s, [(1.2, 1.0, 1.6, 1.5), (-1.2, 2.2, 1.8, 1.8), (2.6, 3.4, 2.2, 2.2)]) + steam(s, [(0.5, 7.0, 3.0, 3.0), (-4.0, 10.0, 3.5, 3.5)])
    th = _E("lake thermometer"); wm = _mat("thermo white", "#F4F1E8", rough=0.35); rm = _mat("thermo red", "#D8201A", rough=0.3); km = _mat("thermo black", "#161616", rough=0.5)
    b = K.box("lake thermometer body", (0, 0, -0.2), (0.11, 0.035, 0.95), wm, bev=0.015, parent=th)
    K.sph("lake thermometer bulb", (0, 0, -0.68), 0.075, rm, parent=th)
    for k in range(7): K.box("lake thermometer tick", (0.03, -0.019, -0.5 + 0.1 * k), (0.035, 0.004, 0.012), km, parent=th)
    colE = _E("lake thermometer column root"); colE.parent = th; colE.location = (0, 0, -0.62)
    col = K.box("lake thermometer column", (-0.012, -0.02, 0.4), (0.03, 0.006, 0.8), rm, parent=None); col.parent = colE; col.location = (-0.012, -0.02, 0.4)
    _keyscale(s, colE, [(0.0, (1, 1, 0.12)), (0.34, (1, 1, 0.12)), (0.62, (1, 1, 1.0)), (1.0, (1, 1, 1.0))])
    bub = boil(s, (a0.x - 0.5, a0.y + 0.1), n=40, spread=1.0, r=0.03, seed=3) + boil(s, (a1.x, a1.y - 1.0), n=24, spread=1.3, r=0.045, seed=5)
    s.act([(0.04, "step", (0.07, -0.16), 1.0)])
    lo = (0.66, 0.9, -0.2); hi_t = (0.9, 0.8, -0.02)
    s.handle(th, rel([(0.0, hi_t), (0.12, hi_t), (0.3, lo), (1.0, lo)]), side="R", back=None, both=False, under=0.0, lead=0.9)
    s.sc.frame_set(D._F(s.T(0.38))); bpy.context.view_layer.update(); hi = th.matrix_world.translation.copy(); s.sc.frame_set(1)
    puff = FX.steam(base=(hi.x, hi.y, 0.03), w=0.5, h=1.2, dens=3.0, seed=9.0, name="thermometer steam",
                    keys=[(0.0, 0.0), (s.T(0.28), 0.0), (s.T(0.38), 1.0), (s.T(0.85), 0.6), (s.T(1.0), 0.4)])["volume"]
    caused(s, th, puff)
    s.act([(0.03, "look", th, 0.6), (0.05, "face", "determined"), (0.36, "look", th, 0.9), (0.4, "face", "alarmed", 0.9),
           (0.6, "look", d0, 0.8), (0.64, "face", "sad", 0.7), (0.87, "look", "lens", 1.0), (0.89, "face", "worried")])
    nm = ["shore mud", "tefe lake", "far forest", "pink dolphin", "lake steam", "lake thermometer", "thermometer steam", "boil bubble"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a mud spit in a boiling, steaming brown Amazon lake Data plunges a giant thermometer into the bubbling water and its red column shoots to the top, while a pink river dolphin floats on its side in the water right beside him and another beyond it",
              [th, col, puff] + fins + bub[:6] + st[:2], 0.0, 0.9, moves=[th])
    s.orbit(0.0, 1.0, -9)
    return s.done()


# ============================================================ 2: the lake walks away from the canoe
def shot2():
    """FEELING: dread (the cold open). TECHNIQUE: WIDE (about 0.15), a crane up. Blocking: Data small at frame left on
    cracked mud, the rope of his canoe in his hand, the canoe aground beside him; a pink dolphin lies stranded in the
    last film of water at frame right. Performance: the brown lake slides away into the distance; he hauls the canoe
    a step toward us; the dolphin's tail beats on the mud; he looks back at it, then at us."""
    s = D.Shot(globals(), "shrunken_lake_stranded_canoe")
    s.sky("day", sun_az=35, strength=1.15)
    s.hero(u=0.26, height=0.15, face_v=0.3, cam_h=0.8, yaw=-12)
    rt, fh, yc = basis(s)
    dp = s.at(0.72, 6.5)
    def bed(x, y):
        z = -0.0075 * max(0.0, y - 1.5) + 0.035 * FX.fbm(x * 0.45, y * 0.45, seed=3) * min(1.0, max(0.0, y) / 3.0 + 0.3)
        r = math.hypot((x - dp.x) / 1.7, (y - dp.y) / 1.2)
        return z - 0.13 * max(0.0, 1.0 - r * r)
    lake = shore(s, lake_y=-6.0, far=46.0, zfn=bed, z=0.0, seed=17)
    _keyloc(s, lake, [(0.0, (0, 0, -0.012)), (0.08, (0, 0, -0.012)), (0.85, (0, 0, -0.2)), (1.0, (0, 0, -0.205))])
    caused(s, lake)
    s.grove(["fern_02", "grass_medium_02", "shrub_04"], 10, u=(-0.5, 0.15), depth=(0.5, 9.0), scale=(0.7, 1.3), clear=1.2, seed=4, name="bank brush")
    pz = bed(dp.x, dp.y)
    pool = FX.water(area=(dp.x - 2.2, dp.x + 2.2, dp.y - 1.6, dp.y + 1.6), z=pz + 0.075, col=BROWN, wave=0.1, rough=0.1, name="last pool")["water"]
    d = dolphin(s, "stranded dolphin", (dp.x, dp.y, pz - 0.02), yaw=70)
    keys = []
    for i in range(17):
        t = i / 16; keys.append((t, Vector((dp.x, dp.y, pz - 0.02)), (6 * math.sin(i * 1.9), 0, 70 + 7 * math.sin(i * 2.4))))
    s.move(d, keys, by="self", ease=False); caused(s, d, pool)
    canoe = s.real("canoe", at=(-1.4, 4.2, bed(-1.4, 4.2)), yaw=40, name="dugout canoe")
    more = []
    D0 = Vector((s.C.x, s.C.y, 0)).length
    for k, (u, dd, yw, rl) in enumerate(((0.6, 0.2, 60, 20), (0.8, 2.2, 110, -18), (0.3, 3.4, 30, 16), (0.62, 5.5, 80, -20), (0.42, 8.0, 120, 14), (0.75, 11.0, 20, 18))):
        q = s.at(u, D0 + dd)
        o = dolphin(s, f"shore dolphin {k}", (q.x, q.y, bed(q.x, q.y) + 0.0), yaw=yw, height=0.6); o.rotation_euler = (0, RAD(rl), RAD(yw)); more.append(o)
    # the old water line: a tall gauge post in the lake bed, its top band where the water stood
    gp = s.at(0.5, 9.0); gz = bed(gp.x, gp.y); GH = 2.4
    K.cyl("water gauge post", (gp.x, gp.y, gz + GH / 2), 0.07, GH, _mat("gauge white", "#EEEAE0", rough=0.6), v=16)
    for k in range(8):
        K.cyl("water gauge band", (gp.x, gp.y, gz + 0.15 + 0.3 * k), 0.073, 0.05, _mat("gauge black", "#1C1C1C", rough=0.6), v=16)
    K.cyl("water gauge old line", (gp.x, gp.y, gz + GH - 0.12), 0.085, 0.14, _mat("gauge red", "#C2261C", rough=0.5), v=16)
    # he walks to the nearest dolphin and lays a hand on it
    s.act([(0.04, "step", (0.08, -0.16), 1.0)])
    pat = _E("dolphin flank point")
    s.handle(pat, rel([(0.0, (0.3, 0.8, -0.45)), (0.4, (0.3, 0.8, -0.45)), (0.62, (0.6, 0.85, -0.4)), (1.0, (0.6, 0.85, -0.4))]), side="R", back=None, both=False, under=0.0, lead=0.9)
    c1 = Vector((0.9, 0.2, 0.0))
    s.dust(Vector((c1.x, c1.y - 1.0, 0.03)), 0.34, w=0.8, h=0.3, dur=1.0, col=(0.5, 0.42, 0.34), dens=1.2, seed=5)
    s.act([(0.02, "look", more[1], 0.6), (0.04, "face", "worried"), (0.42, "look", more[0], 1.2), (0.6, "face", "sad", 0.8),
           (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    nm = ["shore mud", "tefe lake", "far forest", "bank brush", "last pool", "stranded dolphin", "shore dolphin", "dugout canoe", "water gauge", "dust"]
    nm += ["drowned snag", "far bank", "shore mud near"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("the brown lake drains away down a tall gauge post and off into the distance, leaving cracked mud, a stranded canoe and pink river dolphins lying dead all along the shore; Data walks to the nearest one and lays a hand on it",
              [lake, d] + more[:3], 0.05, 0.9, whole=True)
    s.crane(0.15, 1.0, 0.4)
    return s.done()


# ============================================================ 3: knee deep, and the capybara's hot tub
def shot3():
    """FEELING: curiosity (and the gag). TECHNIQUE: CLOSE (about 0.44), a slow push past him. Blocking: Data close at
    frame left standing IN the brown water, which comes to his knees; right beside him at frame right a capybara sits
    up to its chin in the steam like it is a hot spring, a rubber duck riding on its head. Performance: he wades a step
    toward us, the water round his knees; it is too hot and he jerks in alarm; the capybara just sinks a little
    lower, the duck still on its head; he looks at it, then at us."""
    s = D.Shot(globals(), "knee_deep_shallows_capybara_soak")
    s.sky("noon", sun_az=20, strength=1.4)
    s.hero(u=0.3, height=0.44, face_v=0.42, cam_h=0.6, yaw=16)
    rt, fh, yc = basis(s)
    lake = shore(s, lake_y=-7.0, zfn=lambda x, y: -0.01 + 0.012 * FX.fbm(x, y, seed=2), z=0.2, snags=False, seed=23)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    cp = s.at(0.72, D0 + 0.25)
    capy = s.real("capybara", at=(cp.x, cp.y, -0.12), yaw=30, height=0.95, name="soaking capybara")
    duck = s.real("rubber_duck", at=(0, 0, 0), yaw=30, height=0.11, name="rubber duck")
    bpy.context.view_layer.update()
    pts = [m.matrix_world @ Vector(c) for m in s.parts(capy) if getattr(m, "type", "") == "MESH" for c in m.bound_box]
    top = max(pts, key=lambda v: v.z); print("CAPY top", tuple(round(c, 2) for c in top), "size", max(p.x for p in pts) - min(p.x for p in pts), max(p.y for p in pts) - min(p.y for p in pts), max(p.z for p in pts))
    hang_at = Vector((top.x, top.y, top.z + 0.0))
    kc = [(0.0, 0.0), (0.56, 0.0), (0.7, -0.08), (1.0, -0.08)]
    s.move(capy, [(t, Vector((cp.x, cp.y, -0.12 + dz)), (0, 0, 30)) for t, dz in kc], by="self")
    s.move(duck, [(t, hang_at + Vector((0, 0, dz)), (0, 0, 30)) for t, dz in kc], by="self")
    caused(s, capy, duck)
    st = roll(s, [(cp.x + 0.5, cp.y + 0.9, 1.1, 1.3), (-1.0, 1.8, 1.5, 1.6)], dens=1.8) + steam(s, [(2.0, 5.0, 2.5, 2.5), (-3.0, 7.0, 3.0, 3.0)])
    bub = boil(s, (cp.x - 0.3, cp.y - 0.5), n=34, spread=0.8, r=0.03, z=0.19, seed=7)
    s.act([(0.04, "step", (0.05, -0.17), 1.0), (0.05, "look", Vector((0.1, -0.4, 0.1)), 0.7), (0.06, "face", "determined"), (0.34, "face", "alarmed", 0.9),
           (0.62, "look", capy, 0.8), (0.68, "face", "wry", 0.8), (0.87, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["shore mud", "tefe lake", "far forest", "soaking capybara", "rubber duck", "lake steam", "boil bubble"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("Data wades into a brown lake under a hard noon sun and the water only comes to his knees; it is so hot he jerks in alarm, while right beside him a capybara sits up to its chin in the steaming water like a hot tub with a rubber duck on its head, and sinks a little lower",
              [capy, duck] + bub[:6] + st[:2], 0.05, 0.9, whole=True)
    s.orbit(0.0, 1.0, 10)
    return s.done()


# ============================================================ 4: he switches off the wind
def shot4():
    """FEELING: unease (the turn). TECHNIQUE: MEDIUM (about 0.28), a slow orbit. Blocking: Data at frame left beside a
    pedestal fan that blows out over the lake; a flag on a pole flies in its wind at frame right, the water clear of
    steam. Performance: he presses the fan's red switch; the wind streaks stop, the flag drops down the pole, and the
    steam rises and closes over the lake; he looks at the flag, at the steam, at us."""
    s = D.Shot(globals(), "still_shore_fan_and_flag")
    s.sky("afternoon", sun_az=50, strength=1.15)
    s.hero(u=0.25, height=0.28, face_v=0.4, cam_h=0.85, yaw=14)
    rt, fh, yc = basis(s)
    lake = shore(s, lake_y=1.3, seed=29)
    T = 0.5
    fx, fy = 0.62, 0.42
    fan = s.real("pedestal_fan", at=(fx, fy, 0.0), yaw=180, height=1.5, name="shore fan")
    # THE REMOTE: in his hand from the first frame; he steps up, points it at the fan and thumbs it off
    s.act([(0.03, "step", (0.06, -0.16), 1.0)])
    btn = _E("fan remote")
    K.box("fan remote body", (0, 0, 0), (0.04, 0.12, 0.02), _mat("remote black", "#1E2022", rough=0.45), bev=0.006, parent=btn)
    K.cyl("fan remote red key", (0, 0.035, 0.012), 0.011, 0.006, _mat("switch red", "#C2261C", rough=0.4), v=12, parent=btn)
    low = (0.55, 0.85, -0.28); aim = (0.8, 0.7, -0.02)
    s.handle(btn, rel([(0.0, low), (T - 0.16, low), (T - 0.04, aim), (T + 0.14, aim), (T + 0.3, low), (1.0, low)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    caused(s, btn, fan)
    # the wind while it runs: streaks from the fan out over the water, the flag flying in them
    wind = []
    for k in range(4):
        a = Vector((fx + 0.1 * (k - 1.5), fy + 0.3, 0.95 - 0.08 * k)); b = a + Vector((0.4 * (k - 1.5), 5.5, 0.3))
        wind.append(jet(s, "fan wind streak", a, b, 0.0, T, w=0.05))
    fp = s.at(0.7, 2.0); H = 1.5
    K.cyl("flag pole", (fp.x, fp.y, H / 2), 0.022, H, _mat("pole alloy", "#C9CDD1", rough=0.3, metal=0.8), v=12)
    piv = _E("flag pivot", loc=(fp.x, fp.y, H - 0.2))
    flag = K.box("green flag cloth", (fp.x + 0.33, fp.y, H - 0.2), (0.62, 0.012, 0.36), _mat("flag green", "#1F8A4C", rough=0.8), bev=0.0, parent=piv)
    K.box("green flag diamond", (fp.x + 0.33, fp.y - 0.008, H - 0.2), (0.3, 0.006, 0.2), _mat("flag yellow", "#F2C81E", rough=0.8), bev=0.0, parent=piv)
    piv.rotation_mode = 'XYZ'
    for i in range(11):
        t = T * i / 10; piv.rotation_euler = (0, RAD(5 * math.sin(i * 2.2)), RAD(8 * math.sin(i * 1.7))); piv.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    for t, a in ((T + 0.06, 40), (T + 0.14, 84), (T + 0.2, 78), (1.0, 82)):
        piv.rotation_euler = (0, RAD(a), 0); piv.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    caused(s, piv, flag)
    kk = [(0.0, 0.0), (s.T(T + 0.04), 0.0), (s.T(T + 0.3), 1.0), (s.T(1.0), 1.0)]
    st = roll(s, [(fp.x - 0.9, fp.y + 0.6, 1.5, 2.2), (fp.x - 2.6, fp.y + 1.6, 1.8, 2.4), (fp.x + 1.2, fp.y + 2.0, 1.8, 2.6)], dens=2.4, keys=kk) + steam(s, [(fp.x - 4.0, fp.y + 6.0, 3.5, 3.5)], dens=1.6, keys=kk)
    s.act([(0.03, "look", flag, 0.7), (0.05, "face", "happy"), (T + 0.08, "look", flag, 0.6), (T + 0.1, "face", "surprised", 0.8), (0.78, "face", "worried", 0.8),
           (0.74, "look", st[0], 0.6), (0.88, "look", "lens", 1.0)])
    nm = ["shore mud", "tefe lake", "far forest", "shore ferns", "shore fan", "fan remote", "fan wind streak", "flag pole", "green flag", "flag pivot", "lake steam"]
    nm += ["drowned snag", "far bank", "shore mud near"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on the shore of a brown lake a pedestal fan blows out over the water and a flag flies in its wind; Data points a remote at the fan and thumbs it off, the wind stops, the flag drops down its pole, and steam rises and closes over the lake",
              [btn, piv, flag] + st + wind[:2], 0.3, 0.95, moves=[btn])
    s.push(0.45, 1.0, Vector((fp.x - 0.9, fp.y + 0.6, 0.9)), k=0.1)
    return s.done()


# ============================================================ 5: ice for the dolphin
def shot5():
    """FEELING: wonder (the payoff, and the question). TECHNIQUE: MEDIUM-WIDE (about 0.2), a crane up. Blocking: Data at
    frame left on a mud spit at dusk, a steel bucket of ice in his hand; a live pink dolphin, big in the lower right,
    rides at the surface of the steaming water beside him the whole shot. Performance: he tips the bucket and fat ice
    cubes drop into the water round the dolphin and hiss away to steam; the dolphin lifts its head and spits a jet of
    lake water over him; he flinches, then shrugs at us with the empty bucket."""
    s = D.Shot(globals(), "dusk_shore_ice_bucket_dolphin")
    s.sky("sunset", sun_az=-105, strength=1.05)
    s.hero(u=0.27, height=0.2, face_v=0.42, cam_h=0.9, yaw=-8)
    rt, fh, yc = basis(s)
    lake = shore(s, lake_y=-7.0, zfn=spit(dip=1.0), seed=37)
    st = roll(s, [(2.2, 1.6, 1.8, 1.8), (-1.6, 2.4, 2.0, 2.0)], dens=1.6) + steam(s, [(4.0, 7.0, 3.0, 3.5), (-3.0, 9.0, 3.5, 3.5)])
    bk = _E("ice bucket"); steel = _mat("bucket galvanised", "#A9AEB3", rough=0.32, metal=0.9)
    K.cyl("ice bucket wall", (0, 0, -0.11), 0.095, 0.2, steel, v=24, parent=bk)
    K.cyl("ice bucket rim", (0, 0, -0.008), 0.102, 0.016, steel, v=24, parent=bk)
    K.cyl("ice bucket heap", (0, 0, -0.012), 0.086, 0.03, _mat("ice heap pale", "#DDF0F7", rough=0.1), v=20, parent=bk)
    s.act([(0.02, "step", (0.06, -0.16), 0.9)])
    s.handle(bk, rel([(0.0, (0.8, 0.9, -0.24)), (1.0, (0.8, 0.9, -0.24))]), side="R", back=None, both=False, under=0.0, lead=0.9)
    _keyrot(s, bk, [(0.0, (0, 0, 0)), (0.16, (0, 0, 0)), (0.26, (0, -95, 0)), (0.52, (0, -95, 0)), (0.6, (0, 0, 0)), (1.0, (0, 0, 0))])
    s.sc.frame_set(D._F(s.T(0.3))); bpy.context.view_layer.update()
    m0 = bk.matrix_world.translation.copy() + Vector((-0.11, 0.0, -0.03))
    s.sc.frame_set(1)
    D0 = Vector((s.C.x, s.C.y, 0)).length; q = s.at(0.74, D0 - 0.05); dp = Vector((q.x, q.y, 0.0)); t_up = 0.6
    d = dolphin(s, "pink dolphin", (dp.x, dp.y, -0.3), yaw=-70, height=0.65)
    keys = []
    for i in range(21):
        t = i / 20; up = 1.0 if t_up <= t <= 0.86 else 0.0
        keys.append((t, Vector((dp.x, dp.y, -0.22 + 0.02 * math.sin(i * 1.1) + 0.12 * up)), (4 * math.sin(i * 0.8), 0, -70 + 3 * math.sin(i * 0.6))))
    s.move(d, keys, by="self", ease=False)
    ice = []; im = _mat("ice cube pale", "#D5ECF5", rough=0.08); rnd = random.Random(4)
    for k in range(10):
        t0 = 0.27 + 0.024 * k
        o = K.box("ice cube", tuple(m0), (0.065, 0.065, 0.065), im, bev=0.01)
        s.fall(o, m0, Vector((m0.x + rnd.uniform(-0.1, 0.4), m0.y + rnd.uniform(-0.25, 0.0), -0.04)), t0, t0 + 0.07, spin=(rnd.uniform(-200, 200), rnd.uniform(-200, 200), 0))
        s.appear(o, t0); ice.append(o)
    caused(s, bk, ice)
    hiss = FX.steam(base=(m0.x + 0.3, m0.y - 0.12, 0.0), w=0.5, h=1.3, dens=2.6, seed=5.0, name="ice hiss steam",
                    keys=[(0.0, 0.0), (s.T(0.32), 0.0), (s.T(0.44), 1.0), (s.T(0.8), 0.6), (s.T(1.0), 0.3)])["volume"]
    caused(s, hiss)
    head = Vector((dp.x - 0.45, dp.y + 0.1, 0.12)); to = Vector((0.08, -0.2, 0.72)); dv = (to - head)
    squirt = jet(s, "dolphin spit", head, to - dv.normalized() * 0.5, t_up + 0.04, 0.84, w=0.06)
    caused(s, d, squirt)
    s.act([(0.03, "look", bk, 0.6), (0.05, "face", "determined"), (0.34, "look", d, 0.8), (0.44, "face", "happy", 0.6),
           (t_up + 0.08, "face", "surprised", 1.0), (0.89, "look", "lens", 1.0), (0.91, "face", "wry")])
    nm = ["shore mud", "tefe lake", "far forest", "lake steam", "ice bucket", "ice cube", "ice hiss steam", "pink dolphin", "dolphin spit"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a mud spit in a steaming brown lake at dusk Data tips a steel bucket of fat ice cubes into the water round a live pink river dolphin and they hiss away to steam; the dolphin lifts its head and spits a jet of lake water over him",
              [bk, d, squirt, hiss] + ice[:4], 0.15, 0.9, moves=[bk])
    s.crane(0.2, 1.0, 0.3)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
