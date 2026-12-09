"""how a glacier buried a whole village in the Alps (Blatten, Switzerland: on 28 May 2025 several million cubic metres
of rock and ice broke from the Birch Glacier and the Kleines Nesthorn above it and buried about 90% of the village; its
300 people had been evacuated on 19 May after geologists saw the mountain moving; rock falling from the crumbling peak
had loaded the glacier until it gave way; the debris dammed the Lonza river into a lake; thawing permafrost in the
warming Alps loosens peaks like it): a daily-pipeline GROUNDED explainer staged with store/director.py. The glacier is
pale blue ice under a dark rock peak, the village wooden chalets. Five built places, one locked lens each, five
different events: on the village street at noon the glacier breaks high above and a river of ice and rock pours down
onto the far chalets; at dawn on the valley road he hits the alarm and the villagers file away with their suitcases;
on the glacier he drives a measuring stake as rocks rain onto the ice beside him, and the slab cracks off the edge and
falls toward the tiny village far below; in the buried valley he shovels at the rubble over a chalet while the dammed
river rises behind; on a ridge at sunset the ice holding a rock tower together melts, and his pole's push topples it."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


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


def ice_tongue(name, zf, xc, half, y0, y1, thick=1.2, seed=0, step=0.35):
    """the glacier itself: one continuous tongue of ice lying on the slope, thick in the middle, thin at its edges,
    split across by crevasses. Returns (object, its surface height function)"""
    def z(x, y):
        w = max(0.0, min(1.0, (half - abs(x - xc)) / (0.35 * half)))
        cv = abs(math.sin((y + 1.5 * FX.fbm(x * 0.15, y * 0.15, seed)) * 1.7)) ** 8
        return zf(x, y) + w * (thick - 0.55 * cv + 0.15 * FX.fbm(x * 0.4, y * 0.4, seed + 5)) - (1 - w) * 0.3
    return FX.grid(name, xc - half - 1.0, xc + half + 1.0, y0, y1, z, ice_mat(), step=step), z


def rock_mat(tint="#6E6A66"):
    return FX.ph_mat("rock_face", scale=1.2, tint=tint, name=f"peak rock {tint}", bump=1.5)


def chalet(name, p, yaw, seed, storeys=2, sink=0.0, w=2.6, d=2.4):
    """a Valais chalet: dark larch-brown walls under a grey slate-coloured roof (the kit's house, tinted)"""
    walls = ("#5E3F26", "#6B4A2E", "#553825", "#704C30")
    h = FX.house(name, loc=(p.x, p.y, p.z - sink), yaw=yaw, w=w, d=d, h=1.25, roof="#4C4C50", wall=walls[seed % 4], seed=seed,
                 storeys=storeys, weather=0.35)
    return h


def mountain_z(y0, lift=0.42, power=1.16, seed=0, base=0.0):
    """the valley floor at `base` until y0, then the mountain rising away from the lens"""
    def z(x, y):
        r = base + 0.05 * FX.fbm(x * 0.3, y * 0.3, seed)
        if y > y0: r += lift * (y - y0) ** power * (1 + 0.18 * FX.fbm(x * 0.06, y * 0.06, seed + 3)) + 1.2 * FX.fbm(x * 0.12, y * 0.12, seed + 7) * min(1.0, (y - y0) / 6)
        return r
    return z


def backdrop(s, y0=16.0, snow_from=30.0, seed=0, base=0.0, lift=0.42):
    """the valley and the mountain behind it, its top under snow; returns the mountain's height function"""
    zf = mountain_z(y0, lift=lift, seed=seed, base=base)
    s.ground("meadow", area=(-40, 40, -6, y0 + 1), zfn=zf, step=0.5)
    s.ground("mountain", area=(-70, 70, y0, 80), zfn=lambda x, y: zf(x, y) - 0.02, step=1.0, tint="#8C8782")
    s.ground("snow", area=(-70, 70, snow_from, 80), zfn=lambda x, y: zf(x, y) + 0.12 + 0.3 * FX.fbm(x * 0.2, y * 0.2, seed + 11), step=1.0)
    return zf


def glacier(s, zf, u0, u1, d0, d1, seed=0, n=14):
    """the Birch Glacier: a tongue of pale blue ice slabs lying on the slope. Returns the slabs"""
    rnd = random.Random(seed); out = []; m = ice_mat()
    for k in range(n):
        u = rnd.uniform(u0, u1); dep = rnd.uniform(d0, d1); p = s.at(u, dep)
        sz = (rnd.uniform(1.6, 3.2), rnd.uniform(1.2, 2.4), rnd.uniform(0.7, 1.3))
        o = K.box(f"glacier slab {k}", (p.x, p.y, zf(p.x, p.y) + sz[2] * 0.35), sz, m, bev=0.12)
        o.rotation_euler = (RAD(-25 + rnd.uniform(-6, 6)), rnd.uniform(-0.2, 0.2), rnd.uniform(-0.3, 0.3))
        out.append(o)
    return out


def person(name, shirt, pants="#3A4458", skin="#C99A7A", hair="#2A2018", h=1.2):
    """a standing person, every part a direct child of the root at the feet, front -Y"""
    root = _E(name); k = h / 1.2
    sk = _mat(f"skin {skin}", skin, rough=0.55); sh = _mat(f"shirt {shirt}", shirt, rough=0.8)
    tr = _mat(f"trousers {pants}", pants, rough=0.8); hr = _mat(f"hair {hair}", hair, rough=0.7)
    shoe = _mat("shoe dark", "#2A2624", rough=0.6)
    for sx in (-1, 1):
        K.box(name + " shoe", (sx * 0.06 * k, -0.03 * k, 0.03 * k), (0.08 * k, 0.15 * k, 0.06 * k), shoe, bev=0.02 * k, parent=root)
        K.capsule(name + " leg", (sx * 0.06 * k, 0, 0.08 * k), (sx * 0.06 * k, 0, 0.5 * k), 0.05 * k, tr, parent=root, seg=12)
    K.capsule(name + " torso", (0, 0, 0.56 * k), (0, 0, 0.84 * k), 0.13 * k, sh, parent=root, seg=16)
    K.cyl(name + " neck", (0, 0, 0.93 * k), 0.035 * k, 0.08 * k, sk, parent=root, v=12)
    K.sph(name + " head", (0, 0, 1.04 * k), 0.095 * k, sk, scale=(0.92, 1.0, 1.1), parent=root, seg=22, ring=12)
    K.sph(name + " hair", (0, 0.02 * k, 1.09 * k), 0.094 * k, hr, scale=(0.96, 1.0, 0.72), parent=root, seg=22, ring=12)
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        K.sph(name + " eye", (sx * 0.03 * k, -0.085 * k, 1.06 * k), 0.011 * k, eye, parent=root, seg=10, ring=8)
        K.capsule(name + " upper arm", (sx * 0.16 * k, 0, 0.82 * k), (sx * 0.18 * k, 0, 0.62 * k), 0.038 * k, sh, parent=root, seg=10)
        K.capsule(name + " forearm", (sx * 0.18 * k, 0, 0.62 * k), (sx * 0.18 * k, -0.02 * k, 0.44 * k), 0.032 * k, sk, parent=root, seg=10)
    case = _mat(f"suitcase {shirt}", "#3A2A22" if shirt != "#3A2A22" else "#22303A", rough=0.5)
    K.box(name + " suitcase", (0.27 * k, 0.0, 0.3 * k), (0.07 * k, 0.32 * k, 0.24 * k), case, bev=0.015 * k, parent=root)
    K.box(name + " suitcase handle", (0.27 * k, 0.0, 0.445 * k), (0.03 * k, 0.1 * k, 0.03 * k), shoe, bev=0.008 * k, parent=root)
    return root


def walk_away(s, o, a, b, t0, t1, yaw):
    """a person walks from a to b between t0 and t1: a bob with every step, never a glide"""
    o.rotation_euler = (0, 0, yaw); keys = []; n = max(2, int(s.T(t1 - t0) * 3.2))
    for j in range(n + 1):
        u = j / n; p = Vector(a).lerp(Vector(b), u); p.z += (0.025 if j % 2 else 0.0) if 0 < j < n else 0.0
        keys.append((t0 + (t1 - t0) * u, tuple(p), None))
    s.move(o, [(0.0, tuple(a), None)] + keys + [(1.0, tuple(b), None)], ease=False, by="self")


# ======================================================================================================= shot 1
def church(name, p, yaw, seed):
    """the village church: a white chapel with a tall square tower and a dark pointed spire"""
    h = FX.house(name, loc=(p.x, p.y, p.z), yaw=yaw, w=2.4, d=3.4, h=1.5, roof="#3E3E42", wall="#E8E4DA", seed=seed, storeys=2, weather=0.2)
    r = h["root"]; wm = _mat("church white", "#ECE8DE", rough=0.8); sm = _mat("spire slate", "#34363A", rough=0.6)
    c, sn = math.cos(yaw), math.sin(yaw); tx, ty = p.x + 1.6 * c, p.y + 1.6 * sn
    K.box(name + " tower", (tx, ty, p.z + 2.6), (1.0, 1.0, 5.2), wm, bev=0.03, parent=r)
    K.capsule(name + " spire", (tx, ty, p.z + 5.2), (tx, ty, p.z + 7.6), 0.6, sm, seg=4, ra=0.7, rb=0.03, parent=r)
    return h


def shot1():
    """Blatten at noon: a row of dark wooden chalets and a white church below a mountain whose top is snow and a long
    tongue of glacier ice. Data walks the meadow above the village; the glacier's front breaks off, a flood of ice
    chunks and rock pours down the slope and smashes into the chalets, they tip and go under, and the dust cloud rolls
    out across the meadow at him"""
    s = D.Shot(globals(), "blatten_village_street_noon")
    s.sky("noon", sun_az=-40)
    zf = backdrop(s, y0=12.5, snow_from=30.0, seed=1, lift=0.95)
    s.hero(u=0.18, height=0.3, face_v=0.5, cam_h=0.9, yaw=14)
    rnd = random.Random(9)
    # the glacier tongue lying in its trough on the mountain above the village
    gc = s.at(0.66, 22.0)
    tongue, tz = ice_tongue("glacier tongue", zf, gc.x, 6.0, gc.y - 7.0, gc.y + 22.0, thick=1.6, seed=3)
    FX.rocks(n=14, area=(gc.x - 7, gc.x + 7, gc.y - 6, gc.y + 10), zfn=tz, size=(0.4, 1.0), seed=4, avoid=lambda x, y: abs(x - gc.x) < 3.5, tint="#5E5A56", name="moraine rock")
    # the village: seven chalets and the church in a row along the valley floor
    homes = []
    for i, (u, dep, st) in enumerate(((0.36, 9.4, 2), (0.49, 10.4, 1), (0.6, 9.2, 2), (0.72, 10.6, 2), (0.84, 9.4, 1), (0.97, 10.4, 2), (1.1, 9.0, 2))):
        p = s.at(u, dep); p.z = zf(p.x, p.y) - 0.05; homes.append(chalet(f"village chalet {i}", p, RAD(8 - 6 * i), 11 + i, storeys=st, w=2.0, d=2.0))
    cp = s.at(0.66, 12.2); cp.z = zf(cp.x, cp.y) - 0.05; ch = church("village church", cp, RAD(-8), 31); homes.insert(3, ch)
    # a fence and stones along the meadow in front of him
    fm = _mat("fence larch", "#6A4A30", rough=0.85)
    for k in range(9):
        q = s.at(0.3 + 0.11 * k, 4.6 + 0.2 * k); q.z = zf(q.x, q.y)
        K.box(f"fence post {k}", (q.x, q.y, q.z + 0.45), (0.08, 0.08, 0.9), fm, bev=0.01)
    q0 = s.at(0.3, 4.6); q1 = s.at(0.3 + 0.11 * 8, 4.6 + 0.2 * 8)
    for zz in (0.35, 0.72):
        mid = (q0 + q1) / 2; mid.z = zf(mid.x, mid.y) + zz; L_ = (q1 - q0).length
        r_ = K.box(f"fence rail {zz}", tuple(mid), (L_, 0.05, 0.08), fm, bev=0.01); r_.rotation_euler = (0, 0, math.atan2((q1 - q0).y, (q1 - q0).x))
    FX.rocks(n=10, area=(-4, 6, 1.5, 4.2), zfn=zf, size=(0.12, 0.35), seed=12, avoid=lambda x, y: abs(x) < 1.1 and y < 2.6, tint="#7A7670")
    # the front of the glacier breaks: a flood of ice chunks and rock pours down onto the village
    rm = rock_mat("#5E5A56"); movers = []
    for k in range(30):
        u = rnd.uniform(0.5, 0.9); a = s.at(u, rnd.uniform(15.5, 19.0)); a.z = tz(a.x, a.y) + 0.6
        tgt = homes[1 + k % (len(homes) - 2)]["root"].location
        b = Vector((tgt.x + rnd.uniform(-1.6, 1.6), tgt.y + rnd.uniform(-1.4, 1.6), 0)); r = rnd.uniform(0.55, 1.15)
        b.z = zf(b.x, b.y) + r * 0.5 + 0.9 * (k // 10)
        o = ice_chunk(f"ice chunk {k}", tuple(a), r, rnd) if k % 3 else FX.block(f"falling rock {k}", tuple(a), r * 0.8, rm, rnd, squash=0.7)
        t0 = 0.12 + 0.006 * k; t1 = t0 + 0.2 + 0.04 * rnd.random()
        s.fall(o, a, b, t0, t1, spin=(rnd.uniform(-200, 200), rnd.uniform(-120, 120), rnd.uniform(-60, 60)), bounce=0.2); movers.append(o)
    hit = homes[1:-1]
    for i, h in enumerate(hit):                                     # the chalets it reaches tip over and go under
        r = h["root"]; a = Vector(r.location); tt = 0.33 + 0.015 * i
        s.fall(r, a, a + Vector((0.2 * (i % 2 * 2 - 1), 0.8, -1.6)), tt, tt + 0.16, spin=(-22 - 6 * (i % 3), 8 * (i % 2 * 2 - 1), 12 - 5 * i))
    for k, (u, dep, t) in enumerate(((0.66, 18, 0.12), (0.62, 14.5, 0.22), (0.5, 10.0, 0.33), (0.7, 10.2, 0.35), (0.9, 9.8, 0.37), (1.05, 9.5, 0.4))):
        p = s.at(u, dep); p.z = zf(p.x, p.y)
        s.dust(p, t, w=7.0, h=5.5, dur=2.6, col=(0.84, 0.86, 0.88), dens=1.3, seed=k)
    p = s.at(0.55, 6.5); s.dust(p, 0.5, w=8.0, h=3.0, dur=2.4, col=(0.86, 0.87, 0.88), dens=0.9, seed=21)
    p = s.at(0.4, 4.0); s.dust(p, 0.68, w=6.0, h=2.4, dur=2.0, col=(0.88, 0.88, 0.89), dens=0.7, seed=22)
    s.shake(0.34, amp=0.025, dur=0.9)
    pairs = ["ice chunk", "falling rock", "village chalet", "village church", "meadow ground", "glacier tongue", "moraine rock", "mountain ground", "snow ground"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs)
    s.act([(0.02, "look", homes[2]["root"]), (0.03, "face", "happy"), (0.04, "step", (0.04, -0.14), 0.9), (0.12, "look", s.at(0.66, 17.0, 1.0)), (0.14, "face", "surprised"),
           (0.22, "turn", 50, 1.2), (0.44, "look", homes[3]["root"]), (0.46, "face", "alarmed"), (0.82, "look", "lens"), (0.84, "face", "worried")])
    s.happens("in the Swiss village of Blatten at noon the front of the glacier on the mountain above breaks off and a flood of ice chunks and rock pours down the slope, smashes into the row of chalets and the church, they tip over and go under, and the dust cloud rolls across the meadow at Data",
              [x for o in movers for x in _meshes(o)] + [x for h in hit for x in _meshes(h["root"])], 0.12, 0.7, moves=movers + [h["root"] for h in hit])
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """the valley road at dawn: a yellow alarm post at his hand with a red button and, on a pole beside it, a red
    beacon; up on the mountain a dark crack opens across the slope and stones tumble. He presses the button, the beacon
    flashes red and the villagers come out of their chalets with their suitcases and walk away down the road"""
    s = D.Shot(globals(), "valley_alarm_post_dawn")
    s.sky("dawn", sun_az=-120)
    zf = backdrop(s, y0=12.0, snow_from=26.0, seed=2, lift=0.8)
    s.hero(u=0.2, height=0.34, face_v=0.55, cam_h=0.78, yaw=30)
    gc = s.at(0.55, 27.0)
    ice_tongue("glacier tongue", zf, gc.x, 6.0, gc.y - 5.0, gc.y + 18.0, thick=1.4, seed=6)
    s.ground("gravel", area=(-14, 14, 2.4, 6.2), zfn=lambda x, y: zf(x, y) + 0.03, step=0.3, name="village road")
    # the crack opening across the slope: the mountain is moving
    cp = s.at(0.5, 22.0); cp.z = zf(cp.x, cp.y) + 0.15
    crack = K.box("slope crack", tuple(cp), (16.0, 0.9, 0.7), _mat("crack dark", "#151312", rough=0.9), bev=0.05)
    crack.rotation_euler = (RAD(-24), 0, RAD(6))
    _key(crack, "scale", [(0.0, (0.02, 1, 1)), (0.04, (0.02, 1, 1)), (0.3, (1, 1, 1)), (1.0, (1, 1, 1))], s)
    rnd = random.Random(3); rm = rock_mat("#6A6560"); stones = []
    for k in range(12):
        a = s.at(rnd.uniform(0.35, 0.65), rnd.uniform(21.5, 23)); a.z = zf(a.x, a.y) + 0.4
        b = s.at(rnd.uniform(0.3, 0.7), rnd.uniform(16.5, 18.0)); b.z = zf(b.x, b.y) + 0.35
        o = FX.block(f"tumbling stone {k}", tuple(a), rnd.uniform(0.4, 0.7), rm, rnd); stones.append(o)
        s.fall(o, a, b, 0.06 + 0.025 * k, 0.26 + 0.025 * k, spin=(rnd.uniform(-300, 300), 0, rnd.uniform(-90, 90)), bounce=0.15)
    homes = []
    for i, (u, dep, st) in enumerate(((1.08, 9.0, 2), (0.78, 10.4, 1), (0.5, 10.8, 1), (1.3, 11.5, 2))):
        p = s.at(u, dep); homes.append((p, chalet(f"chalet {i}", p, RAD(-6 + 10 * i), 20 + i, storeys=st)))
    # the alarm post at his hand, and the beacon pole beside it
    hp = s.hand_point("R", (0.5, 0.95, -0.42), 0.0)
    pb = Vector((hp.x, hp.y, 0)); top = hp.z - 0.035
    K.box("alarm post", (pb.x, pb.y, top / 2), (0.1, 0.1, top), _mat("post yellow", "#E2B42A", rough=0.5), bev=0.01)
    K.box("alarm pad", (pb.x, pb.y, top + 0.012), (0.12, 0.12, 0.024), _mat("pad black", "#1C1D20", rough=0.4), bev=0.006)
    btn = K.cyl("alarm button", (pb.x, pb.y, top + 0.034), 0.035, 0.022, _mat("button red", "#D2302A", rough=0.35, emit=0.6), v=20)
    bp = s.at(0.5, 2.7)
    K.cyl("beacon pole", (bp.x, bp.y, 0.8), 0.025, 1.6, _mat("pole grey", "#8A8E92", rough=0.4, metal=0.7), v=12)
    K.cyl("siren horn", (bp.x, bp.y - 0.05, 1.5), 0.07, 0.16, _mat("horn white", "#E6E4DE", rough=0.4), rot=(RAD(90), 0, 0), v=16)
    lamp = K.sph("beacon lamp", (bp.x, bp.y, 1.66), 0.07, _mat("beacon red", "#8A2A24", rough=0.3), seg=16, ring=10)
    keys = [(0.0, 0.0), (0.44, 0.0)]
    for j in range(8): keys += [(0.46 + 0.065 * j, 1.0), (0.495 + 0.065 * j, 0.1)]
    s.glow((bp.x, bp.y - 0.12, 1.66), power=60.0, col=(1.0, 0.12, 0.08), keys=keys, r=0.1, name="beacon light")
    s.press(btn, [0.34], side="R", depth=0.01, hover=0.03, lift=0.06, lead=0.8)
    # the villagers come out and walk away down the road with their suitcases
    shirts = ("#2F5E9E", "#A8332A", "#3E7E5A", "#C8A232", "#5A4A7E", "#D2702A")
    folk = []
    for k in range(6):
        dep = 3.5 + 0.55 * k; a = s.at(1.02, dep); b = s.at(-0.4, dep - 0.3); a.z = b.z = 0.03
        o = person(f"villager {k}", shirts[k], h=1.2 + 0.08 * (k % 3)); o.location = a
        yaw = math.atan2(-(b - a).x, (b - a).y)
        walk_away(s, o, a, b, 0.44 + 0.03 * k, 0.44 + 0.03 * k + 0.5, yaw); folk.append(o)
    # the geologist at her survey instrument, watching the slope
    gp = s.at(0.82, 7.5); gp.z = zf(gp.x, gp.y)
    geo = person("geologist", "#E8641E", h=1.25); geo.location = gp; geo.rotation_euler = (0, 0, RAD(180 + 20))
    tm = _mat("tripod alu", "#B8BCC0", rough=0.35, metal=0.8)
    for j in range(3):
        ang = RAD(120 * j); tip = Vector((gp.x + 0.45 + 0.22 * math.cos(ang), gp.y + 0.35 + 0.22 * math.sin(ang), gp.z))
        K.capsule("tripod leg", tuple(tip), (gp.x + 0.45, gp.y + 0.35, gp.z + 1.05), 0.012, tm, seg=8)
    K.box("survey instrument", (gp.x + 0.45, gp.y + 0.35, gp.z + 1.15), (0.16, 0.22, 0.16), _mat("instrument yellow", "#E0B22A", rough=0.4), bev=0.02)
    s.touch = ("tumbling stone:tumbling stone", "tumbling stone:slope crack", "slope crack:tumbling stone", "alarm button:alarm pad", "alarm pad:alarm post", "siren horn:beacon pole", "beacon lamp:beacon pole", "tumbling stone:glacier tongue", "glacier tongue:tumbling stone", "tumbling stone:mountain ground", "village road:meadow ground", "meadow ground:village road", "tripod leg:survey instrument", "survey instrument:tripod leg", "tripod leg:tripod leg", "tripod leg:meadow ground", "geologist:meadow ground")
    s.act([(0.02, "look", crack), (0.05, "face", "worried"), (0.2, "look", btn), (0.22, "face", "determined"), (0.44, "look", folk[0]),
           (0.6, "face", "determined"), (0.72, "look", folk[3]), (0.74, "step", (0.07, -0.16), 1.1), (0.88, "look", "lens"), (0.9, "face", "worried")])
    s.happens("on the valley road at dawn a dark crack opens across the mountain slope above the village and stones tumble down it; Data presses the red button on a yellow alarm post, the red beacon on the pole beside him flashes, and the villagers come out of their wooden chalets with their suitcases and walk away down the road",
              _meshes(btn) + [lamp] + [x for o in folk for x in _meshes(o)], 0.42, 0.98, moves=folk)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """on the glacier itself in the afternoon, looking up it to the dark crumbling peak: he stands on the snow-covered
    ice beside a great slab of blue ice; rocks break off the cliff, tumble down the snow and pile onto the slab, it
    cracks and breaks loose and slides down the glacier right past him as he jumps back"""
    s = D.Shot(globals(), "birch_glacier_ice_field_afternoon")
    s.sky("afternoon", sun_az=-55)
    s.hero(u=0.2, height=0.34, face_v=0.55, cam_h=0.8, yaw=24)
    gz = lambda x, y: 0.1 * y + 0.04 * FX.fbm(x * 0.5, y * 0.5, 2) + (0.0 if y < 14 else 0.5 * (y - 14) ** 1.25)
    s.ground("snow", area=(-24, 24, -6, 22), zfn=gz, tint="#E4EEF4", step=0.25)
    mz = lambda x, y: gz(x, y) + 0.4 + 3.0 * FX.fbm(x * 0.3, y * 0.3, 9) * min(1.0, (y - 18) / 3.0)
    s.ground("mountain", area=(-40, 40, 18, 60), zfn=mz, step=0.4, tint="#77706A")
    for k in range(9):                                            # snow lying in the gullies of the peak
        p = s.at(-0.1 + 0.15 * k, 23 + 3 * (k % 3)); sz = (2.5 + k % 3, 1.5, 0.5)
        o = K.box(f"peak snow {k}", (p.x, p.y, mz(p.x, p.y) + 0.1), sz, _mat("snow cap", "#EEF3F6", rough=0.8), bev=0.3); o.rotation_euler = (RAD(-50), 0, RAD(-20 + 9 * k))
    im = ice_mat(); rnd = random.Random(12)
    gc = s.at(0.95, 13.0)                                          # the glacier's crevassed tongue up the slope behind the slab
    tongue, tz = ice_tongue("glacier tongue", gz, gc.x, 5.0, 5.5, 19.0, thick=0.9, seed=7, step=0.3)
    for k in range(8):                                            # the glacier's broken ice around, half under the snow
        p = s.at(rnd.choice((rnd.uniform(-0.2, 0.35), rnd.uniform(1.0, 1.3))), rnd.uniform(5.0, 12.0)); r = rnd.uniform(0.4, 0.8)
        ice_chunk(f"ice serac {k}", (p.x, p.y, tz(p.x, p.y) + r * 0.2), r, rnd)
    FX.rocks(n=10, area=(-8, 8, 6.0, 14.0), zfn=gz, size=(0.2, 0.5), seed=3, avoid=lambda x, y: abs(x - 1.5) < 2.2, tint="#4E4A47")
    # the slab beside him, which will go
    sp = s.at(0.7, 3.6); sp.z = gz(sp.x, sp.y); root = _E("hanging slab")
    slab = ice_chunk("hanging slab ice", (0, 0, 0.35), 0.95, rnd, squash=0.75); slab.parent = root
    for j, (x, y, r, h) in enumerate(((-0.6, -0.35, 0.5, 0.7), (0.5, 0.25, 0.55, 0.75), (0.1, -0.5, 0.42, 0.62), (-0.2, 0.45, 0.5, 0.7))):
        ice_chunk(f"hanging slab serac {j}", (x, y, h), r, rnd, squash=1.1).parent = root
    root.location = (sp.x, sp.y, sp.z)
    rm = rock_mat("#5A5550"); pile = []
    for k in range(10):                                      # the rocks come off the peak, one after another, and pile on it
        r = rnd.uniform(0.26, 0.4); x = rnd.uniform(-0.55, 0.55); y = rnd.uniform(-0.35, 0.45)
        end = Vector((x, y, 1.15 + r * 0.45 + 0.22 * (k // 4)))
        src = s.at(rnd.uniform(0.55, 0.85), rnd.uniform(19, 23)); src.z = mz(src.x, src.y) + 1.0
        mid = s.at(0.66 + rnd.uniform(-0.08, 0.08), 8.0); mid.z = tz(mid.x, mid.y) + 0.4
        o = FX.block(f"piled rock {k}", (0, 0, 0), r, rm, rnd, squash=0.75); o.parent = root; pile.append(o)
        P = lambda w: Vector(w) - Vector(root.location)                     # the root sits still until the slab goes
        t0 = 0.04 + 0.03 * k
        s.move(o, [(0.0, tuple(P(src)), None), (t0, tuple(P(src)), None), (t0 + 0.1, tuple(P(mid)), None), (t0 + 0.16, tuple(end), None), (1.0, tuple(end), None)], ease=False, by="slide")
        rr = (rnd.uniform(-6, 6), rnd.uniform(-6, 6), 0)
        _key(o, "rotation_euler", [(0.0, (0, 0, 0)), (t0, (0, 0, 0)), (t0 + 0.16, rr), (1.0, rr)], s)
        if k % 3 == 0: s.dust(Vector(root.location) + end, t0 + 0.16, w=0.7, h=0.5, dur=1.2, col=(0.62, 0.6, 0.58), dens=1.0, seed=k)
    # it cracks, breaks loose and slides down the glacier past him, out of the bottom right of the frame
    crack = K.box("ice crack", (sp.x, sp.y + 0.67, sp.z + 0.05), (1.7, 0.05, 0.1), _mat("crack blue", "#1E3A4A", rough=0.4), bev=0.01)
    _key(crack, "scale", [(0.0, (0.01, 1, 1)), (0.46, (0.01, 1, 1)), (0.54, (1, 1, 1)), (1.0, (1, 1, 1))], s); s.appear(crack, 0.62, show=False)
    a = Vector(root.location); dn = Vector((0.0, 0.0, 0.0))
    path = [(0.0, a), (0.54, a), (0.6, a + Vector((0.1, -0.35, -0.05))), (0.7, a + Vector((0.6, -1.8, -0.25))), (0.82, a + Vector((1.5, -4.2, -0.6))), (1.0, a + Vector((2.8, -7.5, -1.2)))]
    s.move(root, [(t, tuple(p), (0, 0, -12 * max(0.0, (t - 0.54) / 0.46))) for t, p in path], ease=False, by="slide")
    s.dust(a + Vector((0, 0.6, 0.1)), 0.55, w=2.6, h=1.8, dur=2.0, col=(0.9, 0.93, 0.95), dens=1.4, seed=31)
    s.dust(a + Vector((0.6, -1.6, 0.0)), 0.68, w=3.0, h=2.0, dur=1.8, col=(0.9, 0.93, 0.95), dens=1.3, seed=32)
    s.dust(a + Vector((1.4, -3.8, 0.0)), 0.8, w=3.4, h=2.2, dur=1.6, col=(0.9, 0.93, 0.95), dens=1.2, seed=33)
    s.shake(0.55, amp=0.02, dur=0.7)
    s.touch = ("piled rock:hanging slab", "hanging slab:piled rock", "piled rock:piled rock", "piled rock:snow ground", "snow ground:piled rock", "piled rock:ice serac", "piled rock:rock",
               "hanging slab:snow ground", "snow ground:hanging slab", "ice crack:hanging slab", "hanging slab:ice crack", "hanging slab:ice serac",
               "piled rock:glacier tongue", "glacier tongue:piled rock", "hanging slab:glacier tongue", "glacier tongue:hanging slab", "piled rock:mountain ground", "ice serac:glacier tongue", "glacier tongue:ice serac", "glacier tongue:snow ground", "snow ground:glacier tongue", "glacier tongue:rock", "rock:glacier tongue", "piled rock:peak snow")
    s.act([(0.02, "look", s.at(0.7, 17.0, 6.0)), (0.04, "face", "worried"), (0.05, "step", (0.06, -0.14), 0.9), (0.2, "look", slab), (0.22, "face", "surprised"), (0.5, "face", "alarmed"),
           (0.56, "face", "alarmed"), (0.6, "step", (-0.06, -0.24), 0.9), (0.76, "look", s.at(1.1, 1.0, 0.5)), (0.9, "look", "lens"), (0.92, "face", "worried")])
    s.happens("standing on the snow of the glacier below the dark crumbling peak, Data watches rocks break off the cliff, tumble down the snow and pile one after another onto the great slab of blue ice beside him; under their weight the slab cracks, breaks loose and slides down the glacier right past him as he jumps back",
              [x for o in pile for x in _meshes(o)] + _meshes(root), 0.08, 0.98, moves=[root] + pile)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """the valley under an overcast sky: a row of ten chalets along the river, the dark mountain behind. A grey flood
    of rock and ice pours in from the left and buries them one after another until only the last roof stands; behind
    the rubble the river, dammed, backs up into a lake that spreads over the meadow at Data, who backs away"""
    s = D.Shot(globals(), "buried_village_river_lake_overcast")
    s.sky("overcast", sun_az=-90)
    s.hero(u=0.18, height=0.28, face_v=0.46, cam_h=1.15, yaw=26)
    s.act([(0.02, "step", (0.06, -0.14), 1.0)])
    rz = lambda x, y: 0.04 * FX.fbm(x * 0.5, y * 0.5, 8)
    s.ground("meadow", area=(-40, 40, -6, 27), zfn=rz, step=0.3)
    zf = mountain_z(26.0, lift=0.55, seed=8, base=-0.6)
    s.ground("mountain", area=(-70, 70, 24, 80), zfn=zf, step=1.0, tint="#8C8782")
    s.ground("snow", area=(-70, 70, 40, 80), zfn=lambda x, y: zf(x, y) + 0.12, step=1.0)
    y0 = s.at(0.5, 2.6).y; y1 = s.at(0.5, 5.9).y                 # the river, dammed by the rubble, backs up over the meadow toward him
    river = FX.water(area=(-40, 40, s.at(0.5, 9.6).y, s.at(0.5, 10.4).y), z=0.05, col="#3E6A78", wave=0.4, name="river")
    lake = FX.water(area=(-40, 40, y0, y1), z=0.0, col="#3E5E6A", wave=0.3, name="dammed lake")
    lk = lake["water"]
    s.move(lk, [(0.0, (0, 0, -0.12), None), (0.25, (0, 0, -0.1), None), (0.95, (0, 0, 0.14), None), (1.0, (0, 0, 0.15), None)], by="water")
    rnd = random.Random(14); homes = []
    for i in range(10):
        u = 0.28 + 0.075 * i; dep = 6.6 + 0.7 * (i % 2) + 0.12 * i
        p = s.at(u, dep); p.z = rz(p.x, p.y) - 0.05
        homes.append(chalet(f"village chalet {i}", p, RAD(6 - 4 * i), 50 + i, storeys=1 + (i % 3 == 0), w=1.5, d=1.5))
    # the flood of rock and ice comes in from the left and buries nine of the ten
    rm = rock_mat("#6A6662"); gm = FX.ph_mat("gray_rocks", scale=1.4, tint="#8A8682", name="debris stone"); movers = []
    for k in range(54):
        i = k % 9; tgt = homes[i]["root"].location; r = rnd.uniform(0.5, 1.0)
        a = s.at(rnd.uniform(-0.35, 0.05), rnd.uniform(13.0, 17.0)); a.z = 5.0 + rnd.uniform(0, 3)
        b = Vector((tgt.x + rnd.uniform(-1.4, 1.4), tgt.y + rnd.uniform(-1.2, 1.2), 0)); b.z = rz(b.x, b.y) + r * 0.45 + 0.7 * (k // 18)
        o = ice_chunk(f"ice chunk {k}", tuple(a), r * 0.9, rnd) if k % 4 == 0 else FX.block(f"debris rock {k}", tuple(a), r, rm if k % 2 else gm, rnd, squash=0.7)
        t0 = 0.1 + 0.045 * i + 0.012 * (k // 9); t1 = t0 + 0.16 + 0.04 * rnd.random()
        s.fall(o, a, b, t0, t1, spin=(rnd.uniform(-200, 200), rnd.uniform(-120, 120), rnd.uniform(-60, 60)), bounce=0.15); movers.append(o)
    for i, h in enumerate(homes[:9]):
        r = h["root"]; a = Vector(r.location); tt = 0.2 + 0.045 * i
        s.fall(r, a, a + Vector((0.4, 0.3, -1.9)), tt, tt + 0.14, spin=(-14, 10, -8 + 3 * i))
        p = Vector(a); p.z = rz(p.x, p.y); s.dust(p, tt, w=4.5, h=3.5, dur=2.4, col=(0.66, 0.64, 0.62), dens=1.2, seed=i)
    s.dust(s.at(0.4, 5.0), 0.62, w=7.0, h=2.6, dur=2.2, col=(0.7, 0.68, 0.66), dens=0.8, seed=31)
    s.shake(0.25, amp=0.02, dur=0.9)
    pairs = ["ice chunk", "debris rock", "village chalet", "meadow ground", "dammed lake", "mountain ground", "river"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs)
    s.act([(0.06, "look", homes[2]["root"]), (0.08, "face", "alarmed"), (0.5, "look", homes[6]["root"]), (0.52, "face", "sad"),
           (0.58, "face", "alarmed"), (0.68, "look", homes[9]["root"]), (0.7, "face", "worried"), (0.74, "step", (-0.04, -0.2), 1.0), (0.9, "look", "lens")])
    s.happens("in the valley under a grey sky a flood of grey rock and ice pours in from the left and buries a row of ten chalets one after another until only the last one stands, while the river dammed by the rubble backs up into a lake that spreads across the meadow toward Data",
              [x for o in movers for x in _meshes(o)] + [lk], 0.1, 0.95, moves=movers + [lk] + [h["root"] for h in homes[:9]])
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a high rock ridge at sunset over the Alps: beside him a tower of four rock blocks held together by bands of blue
    ice in its joints; as the low sun lies on it the ice shrinks and drips and the blocks settle; he reaches with a
    long pole and gives the top a push, and the top of the tower topples off the ridge"""
    s = D.Shot(globals(), "ridge_rock_tower_sunset")
    s.sky("sunset", sun_az=-110)
    rz = lambda x, y: 0.06 * FX.fbm(x * 0.6, y * 0.6, 4) - (0.0 if y < 4.6 else 3.0 * (y - 4.6))
    s.ground("rock", area=(-16, 16, -6, 6.0), zfn=rz, step=0.2)
    vz = lambda x, y: -30.0 + 1.0 * FX.fbm(x * 0.04, y * 0.04, 6)
    s.ground("meadow", area=(-120, 120, 10, 130), zfn=vz, step=2.5, tint="#7E8E5A")
    for k, (ox, y0, lift) in enumerate(((-40, 70, 1.4), (50, 90, 1.2), (0, 120, 1.0))):
        fz = mountain_z(y0, lift=lift, power=1.0, seed=10 + k, base=-30.0)
        s.ground("mountain", area=(-180 + ox, 180 + ox, y0 - 2, y0 + 80), zfn=fz, step=3.0, name=f"far peak {k}")
        s.ground("snow", area=(-180 + ox, 180 + ox, y0 + 20, y0 + 80), zfn=lambda x, y, fz=fz: fz(x, y) + 0.4, step=3.0, name=f"far snow {k}")
    s.hero(u=0.2, height=0.34, face_v=0.55, cam_h=0.78, yaw=30)
    s.act([(0.0, "step", (0.07, -0.15), 0.8)])
    FX.rocks(n=16, area=(-6, 6, 0.8, 4.4), zfn=rz, size=(0.12, 0.4), seed=8, avoid=lambda x, y: (abs(x) < 1.0 and y < 2.4) or (x - s.at(0.64, 3.0).x) ** 2 + (y - s.at(0.64, 3.0).y) ** 2 < 1.4, tint="#8A827A")
    tp = s.at(0.64, 3.0); rm = FX.ph_mat("rock_face_01", scale=0.8, tint="#A39E98", name="tower rock", bump=2.0)
    rnd = random.Random(21); blocks = []; ice = []; z = 0.0
    BH = 0.42; IH = 0.12; K3 = 1.5                                  # an fx block stands about 1.5 x its z scale tall
    for k in range(4):
        w = 0.42 - 0.07 * k
        b = FX.block(f"tower block {k}", (tp.x + rnd.uniform(-0.03, 0.03), tp.y, z + 0.35 * BH / K3), w, rm, rnd)
        b.scale = (w, w * 0.85, BH / K3); blocks.append(b); z += BH
        if k < 3:
            i = FX.block(f"ice joint {k}", (tp.x, tp.y, z + 0.35 * IH / K3), w * 0.95, ice_mat(), rnd)
            i.scale = (w * 0.95, w * 0.82, IH / K3); i.rotation_euler = (0, 0, b.rotation_euler.z); ice.append(i); z += IH
    # the heat lamp in his hand, aimed at the ice in the joints: under it the ice melts and drips
    hp = s.hand_point("R", (0.55, 0.62, 0.0), 0.2)
    aim = Vector(ice[1].location); dv = (aim - hp).normalized()
    lamp = _E("heat lamp")
    K.cyl("heat lamp body", (0, 0, 0.07), 0.075, 0.16, _mat("lamp red", "#B8281E", rough=0.4), v=20, parent=lamp)
    K.cyl("heat lamp face", (0, 0, 0.155), 0.068, 0.012, _mat("lamp hot", "#FF6A1A", rough=0.3, emit=8.0), v=20, parent=lamp)
    K.box("heat lamp grip", (0, 0, -0.04), (0.035, 0.035, 0.09), _mat("grip black", "#151515", rough=0.6), bev=0.006, parent=lamp)
    lamp.rotation_euler = dv.to_track_quat('Z', 'Y').to_euler()
    s.handle(lamp, [(0.2, (0.55, 0.62, 0.0)), (1.0, (0.55, 0.62, 0.0))], side="R", back=None, both=False, under=0.0, lead=0.5)
    gp = hp + dv * 0.2
    s.glow(tuple(gp), power=140.0, col=(1.0, 0.45, 0.15), keys=[(0.0, 0.0), (0.21, 0.0), (0.24, 1.0), (1.0, 1.0)], r=0.06, name="lamp light")
    # the joints melt: each thins, and every block above it settles by what it lost
    t_melt = [(0.24, 0.52), (0.25, 0.5), (0.26, 0.54)]
    for k, i in enumerate(ice):
        a, b = t_melt[k]; i0 = Vector(i.location); sc = Vector(i.scale)
        _key(i, "scale", [(0.0, tuple(sc)), (a, tuple(sc)), (b, (sc.x * 0.6, sc.y * 0.6, sc.z * 0.3)), (1.0, (sc.x * 0.6, sc.y * 0.6, sc.z * 0.3))], s)
        s.move(i, [(0.0, tuple(i0), None), (a, tuple(i0), None), (b, tuple(i0 - Vector((0, 0, IH * 0.35 + IH * 0.7 * k))), None)], by="self")
    drops = []
    for k in range(16):
        j = ice[k % 3]; p = Vector(j.location) + Vector((rnd.uniform(-0.25, 0.25), -0.25, 0))
        d = K.sph(f"melt drop {k}", tuple(p), 0.022, _mat("melt water", "#9FC6D8", rough=0.05), seg=10, ring=6)
        t0 = 0.25 + 0.02 * k; s.appear(d, t0); s.fall(d, p, Vector((p.x, p.y, 0.02)), t0, t0 + 0.08); s.appear(d, t0 + 0.09, show=False); drops.append(d)
    pud = K.cyl("melt puddle", (tp.x, tp.y - 0.45, 0.012), 0.4, 0.008, _mat("puddle water", "#7FA4B8", rough=0.03), v=24)
    _key(pud, "scale", [(0.0, (0.05, 0.05, 1)), (0.26, (0.05, 0.05, 1)), (0.6, (1.3, 0.9, 1)), (1.0, (1.4, 1.0, 1))], s)
    for k, b in enumerate(blocks[1:], start=1):
        b0 = Vector(b.location); dz = IH * 0.7 * k
        s.move(b, [(0.0, tuple(b0), None), (0.24, tuple(b0), None), (0.52, tuple(b0 - Vector((0, 0, dz))), None), (0.56, tuple(b0 - Vector((0, 0, dz))), None)], by="self")
    # the top of the tower, its glue gone, crashes down onto the ridge beside him
    top = blocks[3]; tz = Vector(top.location) - Vector((0, 0, IH * 0.7 * 3))
    tow = (-Vector((s.fw.x, s.fw.y, 0))).normalized(); rt = Vector((s.rt.x, s.rt.y, 0)).normalized()
    jt = ice[2]; j0 = Vector(jt.location) - Vector((0, 0, IH * 0.35 + IH * 0.7 * 2))
    je = j0 + tow * 0.6 + rt * 0.5; je.z = 0.04
    s.fall(jt, j0, je, 0.58, 0.66, spin=(90, 40, 0), bounce=0.05)
    for k, b in enumerate(blocks[2:], start=2):
        b0 = Vector(b.location) - Vector((0, 0, IH * 0.7 * k))
        end = b0 + tow * (0.55 + 0.3 * (k - 2)) + rt * (0.55 + 0.35 * (k - 2)); end.z = 0.2
        s.fall(b, b0, end, 0.56 + 0.03 * (k - 2), 0.64 + 0.03 * (k - 2), spin=(85, 15 * k, 10), bounce=0.12)
    s.dust(tp + Vector((0, 0, 0.1)) - tow * -0.0 + rt * 0.5, 0.64, w=1.4, h=0.9, dur=1.6, col=(0.7, 0.66, 0.6), dens=1.2, seed=3)
    s.shake(0.64, amp=0.015, dur=0.5)
    pairs = ["tower block", "ice joint", "melt drop", "melt puddle", "rock ground", "rock", "heat lamp"]
    s.touch = tuple(f"{x}:{y}" for x in pairs for y in pairs)
    s.act([(0.14, "look", ice[1]), (0.16, "face", "determined"), (0.4, "face", "worried"), (0.58, "look", top), (0.6, "face", "surprised"),
           (0.72, "look", s.at(0.7, 40.0, 8.0)), (0.74, "face", "worried"), (0.9, "look", "lens")])
    s.happens("on a high rock ridge at sunset a tower of rock is held together by blue ice in its joints; Data aims a glowing heat lamp at it, the ice melts, drips into a spreading puddle and shrinks, the rock settles, and the top of the tower crashes down onto the ridge beside him",
              [x for b in blocks for x in _meshes(b)] + [x for i in ice for x in _meshes(i)] + _meshes(lamp), 0.1, 0.95, moves=blocks[1:] + ice)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
