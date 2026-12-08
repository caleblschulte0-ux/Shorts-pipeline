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
    m = bpy.data.materials.get("glacier ice")
    if m: return m
    m = K.mat("glacier ice", "#BFDCEA", rough=0.18)
    b = m.node_tree.nodes.get("Principled BSDF")
    if b and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = 0.35
        if "Subsurface Radius" in b.inputs: b.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 1.0)
    return m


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
def shot1():
    """Blatten at noon: a gravel street of dark wooden chalets in a green valley under a mountain whose top is snow and
    a tongue of pale blue glacier ice. He walks up the empty street; high above, the glacier breaks and a river of ice
    and rock pours down the mountain, ploughs into the far chalets and a grey cloud rolls through the village"""
    s = D.Shot(globals(), "blatten_village_street_noon")
    s.sky("noon", sun_az=-40)
    zf = backdrop(s, y0=16.5, snow_from=31.0, seed=1, lift=0.8)
    s.hero(u=0.2, height=0.34, face_v=0.55, cam_h=0.75, yaw=12)
    near = [(0.66, 8.0, 1, 0), (0.98, 9.0, 2, 1), (0.47, 10.6, 1, 2), (1.12, 6.4, 2, 3)]
    for i, (u, dep, st, sd) in enumerate(near):
        p = s.at(u, dep); chalet(f"chalet {i}", p, RAD(8 - 14 * i), sd + 3, storeys=st)
    far = []
    for i, (u, dep) in enumerate(((0.5, 15.0), (0.66, 16.2), (0.82, 15.2))):
        p = s.at(u, dep); p.z = zf(p.x, p.y) - 0.05; far.append(chalet(f"far chalet {i}", p, RAD(-10 + 9 * i), 11 + i, storeys=2))
    slabs = glacier(s, zf, 0.45, 0.8, 25.0, 32.0, seed=4, n=12)
    rm = rock_mat("#5E5A56"); rnd = random.Random(9)
    rocks = []
    for k in range(10):
        p = s.at(rnd.uniform(0.48, 0.8), rnd.uniform(22, 27)); r = rnd.uniform(0.5, 1.0)
        rocks.append(FX.block(f"falling rock {k}", (p.x, p.y, zf(p.x, p.y) + r * 0.6), r, rm, rnd, squash=0.7))
    # the collapse: every slab and rock falls down the mountain to the far chalets, one after another
    movers = slabs + rocks
    for k, o in enumerate(movers):
        a = Vector(o.location); u = 0.48 + 0.36 * rnd.random(); b = s.at(u, rnd.uniform(13.5, 17.0)); b.z = zf(b.x, b.y) + (0.75 if o.name.startswith('glacier') else 0.5)
        t0 = 0.2 + 0.012 * k; t1 = t0 + 0.24 + 0.05 * rnd.random()
        s.fall(o, a, b, t0, t1, spin=(rnd.uniform(-160, 160), rnd.uniform(-90, 90), rnd.uniform(-60, 60)), bounce=0.25)
    for k, (u, dep, t) in enumerate(((0.62, 29, 0.2), (0.6, 23, 0.27), (0.58, 17.5, 0.34), (0.64, 15.5, 0.42), (0.5, 15, 0.46), (0.8, 15.5, 0.47))):
        p = s.at(u, dep); p.z = zf(p.x, p.y)
        s.dust(p, t, w=6.0, h=5.0, dur=2.6, col=(0.82, 0.84, 0.86), dens=1.2, seed=k)
    for i, h in enumerate(far):                                     # the far chalets go over and under
        r = h["root"]; a = Vector(r.location)
        s.fall(r, a, a + Vector((0.4, 1.2, -1.3)), 0.43 + 0.02 * i, 0.58 + 0.02 * i, spin=(-35, 0, 20 - 10 * i))
    p = s.at(0.6, 9.5); s.dust(p, 0.55, w=5.0, h=2.6, dur=2.2, col=(0.84, 0.85, 0.86), dens=0.8, seed=21)
    s.shake(0.44, amp=0.02, dur=0.8)
    s.touch = ("glacier slab:glacier slab", "glacier slab:falling rock", "falling rock:glacier slab", "falling rock:falling rock", "glacier slab:far chalet", "far chalet:glacier slab",
               "falling rock:far chalet", "far chalet:falling rock", "far chalet:far chalet",
               "meadow ground:far chalet", "meadow ground:glacier slab", "meadow ground:falling rock", "far chalet:meadow ground", "glacier slab:meadow ground", "falling rock:meadow ground")
    top = slabs[0]
    s.act([(0.02, "look", s.at(0.45, 3.0, 0.7)), (0.03, "face", "happy"), (0.04, "step", (0.04, -0.14), 0.9), (0.2, "look", top), (0.22, "face", "surprised"),
           (0.3, "face", "alarmed"), (0.48, "look", s.at(0.66, 15.5, 1.0)), (0.52, "step", (0.05, -0.14), 1.0),
           (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("in the Swiss village of Blatten at noon, high on the mountain above the chalets, the pale blue glacier breaks and a river of ice slabs and rocks pours down the slope, ploughs into the far chalets, knocks them over and buries them, and a grey cloud rolls through the village toward Data",
              [x for o in movers for x in _meshes(o)], 0.2, 0.7, moves=movers)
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
    glacier(s, zf, 0.4, 0.66, 22.0, 28.0, seed=6, n=10)
    # the crack opening across the slope: the mountain is moving
    cp = s.at(0.55, 18.0); cp.z = zf(cp.x, cp.y) + 0.1
    crack = K.box("slope crack", tuple(cp), (12.0, 0.35, 0.5), _mat("crack dark", "#151312", rough=0.9), bev=0.05)
    crack.rotation_euler = (RAD(-24), 0, RAD(6))
    _key(crack, "scale", [(0.0, (0.02, 1, 1)), (0.04, (0.02, 1, 1)), (0.3, (1, 1, 1)), (1.0, (1, 1, 1))], s)
    rnd = random.Random(3); rm = rock_mat("#6A6560"); stones = []
    for k in range(8):
        a = s.at(rnd.uniform(0.4, 0.7), rnd.uniform(17.5, 19)); a.z = zf(a.x, a.y) + 0.3
        b = s.at(rnd.uniform(0.4, 0.75), rnd.uniform(13.4, 14.6)); b.z = zf(b.x, b.y) + 0.3
        o = FX.block(f"tumbling stone {k}", tuple(a), rnd.uniform(0.25, 0.45), rm, rnd); stones.append(o)
        s.fall(o, a, b, 0.12 + 0.03 * k, 0.32 + 0.03 * k, spin=(rnd.uniform(-300, 300), 0, rnd.uniform(-90, 90)), bounce=0.15)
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
    lamp = K.sph("beacon lamp", (bp.x, bp.y, 1.66), 0.07, _mat("beacon red", "#E0201A", rough=0.3, emit=0.4), seg=16, ring=10)
    keys = [(0.0, 0.0), (0.3, 0.0)]
    for j in range(10): keys += [(0.32 + 0.065 * j, 1.0), (0.355 + 0.065 * j, 0.1)]
    s.glow((bp.x, bp.y - 0.12, 1.66), power=60.0, col=(1.0, 0.12, 0.08), keys=keys, r=0.1, name="beacon light")
    s.press(btn, [0.28], side="R", depth=0.01, hover=0.03, lift=0.06, lead=0.8)
    # the villagers come out and walk away down the road with their suitcases
    shirts = ("#2F5E9E", "#A8332A", "#3E7E5A", "#C8A232", "#5A4A7E", "#D2702A")
    folk = []
    for k in range(6):
        a = s.at(1.3, 4.6 + 0.45 * k); b = s.at(-0.45, 4.2 + 0.45 * k)
        o = person(f"villager {k}", shirts[k], h=1.05 + 0.08 * (k % 3)); o.location = a
        yaw = math.atan2(-(b - a).x, (b - a).y)
        walk_away(s, o, a, b, 0.34 + 0.07 * k, 0.34 + 0.07 * k + 0.5, yaw); folk.append(o)
    s.touch = ("tumbling stone:tumbling stone", "tumbling stone:slope crack", "slope crack:tumbling stone", "alarm button:alarm pad", "alarm pad:alarm post", "siren horn:beacon pole", "beacon lamp:beacon pole", "glacier slab:glacier slab")
    s.act([(0.02, "look", crack), (0.05, "face", "worried"), (0.2, "look", btn), (0.22, "face", "determined"), (0.44, "look", folk[0]),
           (0.6, "face", "happy"), (0.72, "look", folk[3]), (0.74, "step", (0.07, -0.16), 1.1), (0.88, "look", "lens"), (0.9, "face", "worried")])
    s.happens("on the valley road at dawn a dark crack opens across the mountain slope above the village and stones tumble down it; Data presses the red button on a yellow alarm post, the red beacon on the pole beside him flashes, and the villagers come out of their wooden chalets with their suitcases and walk away down the road",
              _meshes(btn) + [lamp] + [x for o in folk for x in _meshes(o)], 0.28, 0.98, moves=folk)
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
    for k in range(8):                                            # the glacier's broken ice around, half under the snow
        p = s.at(rnd.choice((rnd.uniform(-0.2, 0.35), rnd.uniform(0.9, 1.3))), rnd.uniform(5.0, 12.0)); sz = (rnd.uniform(0.8, 1.8), rnd.uniform(0.6, 1.2), rnd.uniform(0.4, 0.8))
        o = K.box(f"ice serac {k}", (p.x, p.y, gz(p.x, p.y) + sz[2] * 0.2), sz, im, bev=0.08); o.rotation_euler = (rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.2), rnd.uniform(0, 3))
    FX.rocks(n=10, area=(-8, 8, 6.0, 14.0), zfn=gz, size=(0.2, 0.5), seed=3, avoid=lambda x, y: abs(x - 1.5) < 2.2, tint="#4E4A47")
    # the slab beside him, which will go
    sp = s.at(0.7, 3.6); sp.z = gz(sp.x, sp.y); root = _E("hanging slab")
    slab = K.box("hanging slab ice", (0, 0, 0.5), (1.7, 1.4, 1.05), im, bev=0.12, parent=root)
    for j, (x, y, w, d, h) in enumerate(((-0.55, -0.3, 0.6, 0.6, 1.35), (0.45, 0.2, 0.7, 0.7, 1.25), (0.1, -0.45, 0.5, 0.45, 1.18))):
        K.box(f"hanging slab serac {j}", (x, y, h / 2), (w, d, h), im, bev=0.1, parent=root).rotation_euler = (0.05 * j, -0.06, 0.3 * j)
    K.box("hanging slab snow", (0, 0.1, 1.06), (1.5, 1.1, 0.07), _mat("snow cap", "#EEF3F6", rough=0.8), bev=0.03, parent=root)
    root.location = (sp.x, sp.y, sp.z)
    rm = rock_mat("#5A5550"); pile = []
    for k in range(10):                                      # the rocks come off the peak, one after another, and pile on it
        r = rnd.uniform(0.2, 0.32); x = rnd.uniform(-0.55, 0.55); y = rnd.uniform(-0.35, 0.45)
        end = Vector((x, y, 1.12 + r * 0.4 + 0.12 * (k // 4)))
        src = s.at(rnd.uniform(0.55, 0.85), rnd.uniform(16, 19)); src.z = gz(src.x, src.y) + 1.0
        mid = s.at(0.66 + rnd.uniform(-0.08, 0.08), 8.0); mid.z = gz(mid.x, mid.y) + 0.25
        o = FX.block(f"piled rock {k}", (0, 0, 0), r, rm, rnd, squash=0.75); o.parent = root; pile.append(o)
        P = lambda w: Vector(w) - Vector(root.location)                     # the root sits still until the slab goes
        t0 = 0.08 + 0.035 * k
        s.move(o, [(0.0, tuple(P(src)), None), (t0, tuple(P(src)), None), (t0 + 0.1, tuple(P(mid)), None), (t0 + 0.16, tuple(end), None), (1.0, tuple(end), None)], ease=False, by="self")
        rr = (rnd.uniform(-6, 6), rnd.uniform(-6, 6), 0)
        _key(o, "rotation_euler", [(0.0, (0, 0, 0)), (t0, (0, 0, 0)), (t0 + 0.16, rr), (1.0, rr)], s)
        if k % 3 == 0: s.dust(Vector(root.location) + end, t0 + 0.16, w=0.7, h=0.5, dur=1.2, col=(0.62, 0.6, 0.58), dens=1.0, seed=k)
    # it cracks, breaks loose and slides down the glacier past him, out of the bottom right of the frame
    crack = K.box("ice crack", (sp.x, sp.y + 0.67, sp.z + 0.05), (1.7, 0.05, 0.1), _mat("crack blue", "#1E3A4A", rough=0.4), bev=0.01)
    _key(crack, "scale", [(0.0, (0.01, 1, 1)), (0.46, (0.01, 1, 1)), (0.54, (1, 1, 1)), (1.0, (1, 1, 1))], s)
    a = Vector(root.location); dn = Vector((0.0, 0.0, 0.0))
    path = [(0.0, a), (0.54, a), (0.6, a + Vector((0.08, -0.25, -0.03))), (0.72, a + Vector((0.5, -1.4, -0.14))), (0.86, a + Vector((1.3, -3.4, -0.34))), (1.0, a + Vector((2.2, -5.6, -0.56)))]
    s.move(root, [(t, tuple(p), (0, 0, -12 * max(0.0, (t - 0.54) / 0.46))) for t, p in path], ease=False, by="slide")
    s.dust(a + Vector((0, 0.6, 0.1)), 0.55, w=1.8, h=1.2, dur=2.0, col=(0.9, 0.93, 0.95), dens=1.2, seed=31)
    s.dust(a + Vector((0.6, -1.6, 0.0)), 0.72, w=1.6, h=1.0, dur=1.6, col=(0.9, 0.93, 0.95), dens=1.0, seed=32)
    s.shake(0.55, amp=0.02, dur=0.7)
    s.touch = ("piled rock:hanging slab", "hanging slab:piled rock", "piled rock:piled rock", "piled rock:snow ground", "snow ground:piled rock", "piled rock:ice serac", "piled rock:rock",
               "hanging slab:snow ground", "snow ground:hanging slab", "ice crack:hanging slab", "hanging slab:ice crack", "hanging slab:ice serac")
    s.act([(0.02, "look", s.at(0.7, 17.0, 6.0)), (0.04, "face", "worried"), (0.2, "look", slab), (0.22, "face", "surprised"), (0.5, "face", "alarmed"),
           (0.56, "step", (0.0, -0.16), 0.9), (0.72, "look", s.at(1.1, 1.0, 0.5)), (0.88, "look", "lens"), (0.9, "face", "worried")])
    s.happens("standing on the snow of the glacier below the dark crumbling peak, Data watches rocks break off the cliff, tumble down the snow and pile one after another onto the great slab of blue ice beside him; under their weight the slab cracks, breaks loose and slides down the glacier right past him as he jumps back",
              [x for o in pile for x in _meshes(o)] + _meshes(root), 0.08, 0.98, moves=[root] + pile)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """the buried valley under an overcast sky: grey rubble and blocks of ice over the village, the roofs of chalets
    sticking out of it, and behind, the dammed river rising into a brown lake around a half-sunk chalet; he shovels at
    the rubble heaped against a roof beside him, rock flying off his shovel, as the lake climbs"""
    s = D.Shot(globals(), "buried_village_river_lake_overcast")
    s.sky("overcast", sun_az=-90)
    s.hero(u=0.2, height=0.34, face_v=0.55, cam_h=0.8, yaw=28)
    s.act([(0.02, "step", (0.06, -0.14), 1.0)])
    rz = lambda x, y: 0.04 * FX.fbm(x * 0.5, y * 0.5, 8) + 0.35 * max(0.0, min(1.0, (y - 2.5) / 2.0)) * (0.6 + 0.4 * FX.fbm(x * 0.4, y * 0.4, 9)) - (0.0 if y < 9 else 0.15 * (y - 9))
    s.ground("scree", area=(-30, 30, -6, 13), zfn=rz, tint="#8C8A86", step=0.25)
    zf = mountain_z(22.0, lift=0.5, seed=8, base=-0.6)
    s.ground("mountain", area=(-70, 70, 20, 80), zfn=zf, step=1.0, tint="#8C8782")
    s.ground("snow", area=(-70, 70, 36, 80), zfn=lambda x, y: zf(x, y) + 0.12, step=1.0)
    s.ground("mud", area=(-40, 40, 11, 24), zfn=lambda x, y: -0.6 + 0.1 * FX.fbm(x * 0.3, y * 0.3, 2), step=0.5)
    lake = FX.water(area=(-40, 40, 10.5, 26), z=0.0, col="#4A4234", wave=0.25, name="dammed lake")
    lk = lake["water"]
    s.move(lk, [(0.0, (0, 0, -0.55), None), (0.12, (0, 0, -0.55), None), (0.9, (0, 0, 0.12), None), (1.0, (0, 0, 0.14), None)], by="water")
    sunk = chalet("drowning chalet", s.at(0.62, 15.0, -0.6), RAD(-12), 41, storeys=2)
    rnd = random.Random(14)
    for i, (u, dep, sk, tilt) in enumerate(((0.86, 5.4, 2.35, 9), (0.4, 7.6, 2.2, -7), (1.1, 8.6, 2.0, 12))):
        p = s.at(u, dep); h = chalet(f"buried chalet {i}", p, RAD(10 - 20 * i), 50 + i, storeys=2, sink=sk)
        h["root"].rotation_euler = (RAD(tilt), RAD(tilt * 0.5), h["root"].rotation_euler.z)
    im = ice_mat()
    for k in range(14):
        p = s.at(rnd.uniform(0.3, 1.1), rnd.uniform(3.2, 10)); sz = rnd.uniform(0.3, 0.8)
        o = K.box(f"ice block {k}", (p.x, p.y, rz(p.x, p.y) + sz * 0.25), (sz, sz * 0.8, sz * 0.6), im, bev=0.06)
        o.rotation_euler = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 3))
    FX.rocks(n=22, area=(-6, 8, 3.0, 10.5), zfn=rz, size=(0.2, 0.6), seed=5, avoid=lambda x, y: (abs(x) < 1.2 and y < 3.2) or y < 1.0, tint="#6E6A66")
    # the heap he shovels at, beside him at hand height, and his shovel
    hp = s.hand_point("R", (0.55, 1.0, -0.45), 0.25)
    hc = Vector((hp.x, hp.y, 0)) + Vector((s.fw.x, s.fw.y, 0)).normalized() * 0.04
    heap = FX.block("rubble heap", (hc.x, hc.y, max(0.02, hp.z - 0.3 - 0.13)), 0.2, FX.ph_mat("gray_rocks", scale=0.7, tint="#7A7672", name="heap stone"), rnd, squash=0.8)
    K.box("heap timber", (hc.x - 0.05, hc.y + 0.12, 0.08), (0.5, 0.05, 0.05), _mat("broken larch", "#4E3722", rough=0.8), bev=0.01).rotation_euler = (0, RAD(25), RAD(30))
    sv = _E("shovel")
    wood = _mat("shovel ash", "#A88458", rough=0.6); steel = _mat("shovel steel", "#5A5E62", rough=0.35, metal=0.8)
    K.cyl("shovel shaft", (0, 0, -0.12), 0.011, 0.26, wood, v=10, parent=sv)
    K.box("shovel blade", (0, 0.02, -0.29), (0.09, 0.012, 0.11), steel, bev=0.008, parent=sv)
    K.box("shovel grip", (0, 0, 0.01), (0.06, 0.018, 0.018), _mat("grip black", "#151515", rough=0.6), bev=0.005, parent=sv)
    lo = (0.55, 1.0, -0.45); hi = (0.4, 0.75, -0.15); out = (0.3, 1.0, -0.05)
    ks = [(0.12, hi)]
    for tt in (0.16, 0.34, 0.52):
        ks += [(tt, lo), (tt + 0.06, hi), (tt + 0.1, out)]
    ks += [(0.7, hi), (1.0, hi)]
    s.handle(sv, ks, side="R", back=None, both=False, under=0.0, lead=0.5)
    for k, tt in enumerate((0.26, 0.44, 0.62)):
        p = s.hand_point("R", out, tt) + Vector((0, 0, -0.25))
        s.debris(p, 7, tt, FX.ph_mat("gray_rocks", scale=0.7, tint="#7A7672", name="heap stone"), speed=1.4, size=(0.02, 0.05), seed=k, spread=0.6, up=0.8, ground_z=0.25)
    hs = Vector(heap.scale); hs2 = Vector((hs.x * 0.85, hs.y * 0.85, hs.z * 0.7))
    _key(heap, "scale", [(0.0, tuple(hs)), (0.16, tuple(hs)), (0.6, tuple(hs2)), (1.0, tuple(hs2))], s)
    s.touch = ("shovel:rubble heap", "rubble heap:shovel", "shovel blade:rubble heap", "rubble heap:heap timber", "heap timber:rubble heap", "rubble heap:scree ground", "scree ground:rubble heap",
               "dammed lake:scree ground", "scree ground:dammed lake", "dammed lake:mud ground", "mud ground:dammed lake", "dammed lake:drowning chalet", "drowning chalet:dammed lake",
               "dammed lake:buried chalet", "buried chalet:dammed lake", "dammed lake:ice block", "dammed lake:rock", "debris:debris", "debris:rubble heap", "debris:rock", "debris:ice block", "debris:heap timber",
               "debris:buried chalet", "debris:scree ground", "debris:shovel", "shovel:debris")
    s.act([(0.04, "look", heap), (0.06, "face", "determined"), (0.66, "look", sunk["root"]), (0.68, "face", "sad"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("in the buried valley under a grey sky Data shovels at the rubble heaped against a buried chalet, rock flying off his shovel, while behind him the river dammed by the rubble rises into a brown lake and climbs up a half-sunk chalet",
              _meshes(sv) + [lk], 0.12, 0.95, moves=[sv, lk])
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
    s.act([(0.02, "step", (0.07, -0.15), 1.0)])
    FX.rocks(n=16, area=(-6, 6, 0.8, 4.4), zfn=rz, size=(0.12, 0.4), seed=8, avoid=lambda x, y: (abs(x) < 1.0 and y < 2.4) or (x - s.at(0.64, 3.0).x) ** 2 + (y - s.at(0.64, 3.0).y) ** 2 < 1.4, tint="#8A827A")
    tp = s.at(0.64, 3.0); rm = FX.ph_mat("rock_face_01", scale=1.0, tint="#B8B0A6", name="tower rock", bump=1.5); im = ice_mat()
    rnd = random.Random(21); blocks = []; ice = []; z = 0.0
    BH = 0.4; IH = 0.11
    for k in range(4):
        sz = (0.72 - 0.06 * k, 0.62 - 0.05 * k, BH)
        b = K.box(f"tower block {k}", (tp.x + rnd.uniform(-0.03, 0.03), tp.y, z + BH / 2), sz, rm, bev=0.05)
        b.rotation_euler = (0, 0, rnd.uniform(-0.15, 0.15)); blocks.append(b); z += BH
        if k < 3:
            i = K.box(f"ice joint {k}", (tp.x, tp.y, z + IH / 2), (sz[0] * 0.98, sz[1] * 0.98, IH), im, bev=0.02); ice.append(i); z += IH
    # the joints melt: each thins, and every block above it settles by what it lost
    t_melt = [(0.06, 0.5), (0.1, 0.5), (0.14, 0.52)]
    for k, i in enumerate(ice):
        a, b = t_melt[k]; i0 = Vector(i.location)
        _key(i, "scale", [(0.0, (1, 1, 1)), (a, (1, 1, 1)), (b, (0.55, 0.55, 0.3)), (1.0, (0.55, 0.55, 0.3))], s)
        s.move(i, [(0.0, tuple(i0), None), (a, tuple(i0), None), (b, tuple(i0 - Vector((0, 0, IH * 0.35 + IH * 0.7 * k))), None)], by="self")
    drops = []
    for k in range(10):
        j = ice[k % 3]; p = Vector(j.location) + Vector((rnd.uniform(-0.3, 0.3), -0.3, 0))
        d = K.sph(f"melt drop {k}", tuple(p), 0.018, _mat("melt water", "#9FC6D8", rough=0.05), seg=10, ring=6)
        t0 = 0.1 + 0.04 * k; s.appear(d, t0); s.fall(d, p, Vector((p.x, p.y, 0.02)), t0, t0 + 0.08); s.appear(d, t0 + 0.09, show=False); drops.append(d)
    for k, b in enumerate(blocks[1:], start=1):
        b0 = Vector(b.location); dz = IH * 0.7 * k
        s.move(b, [(0.0, tuple(b0), None), (0.08, tuple(b0), None), (0.52, tuple(b0 - Vector((0, 0, dz))), None), (0.6, tuple(b0 - Vector((0, 0, dz))), None)], by="self")
    # he pushes the top with a long pole and the top two blocks topple off the ridge
    top = blocks[3]; tz = Vector(top.location) - Vector((0, 0, IH * 0.7 * 3))
    hp = s.hand_point("R", (0.6, 0.6, 0.05), 0.5)
    tgt = tz + (hp - tz).normalized() * 0.36
    dv = (tgt - hp); L = dv.length
    pole = _E("push pole")
    K.cyl("push pole shaft", (0, 0, L / 2), 0.014, L, _mat("pole ash", "#A88458", rough=0.6), v=10, parent=pole)
    K.cyl("push pole tip", (0, 0, L - 0.02), 0.02, 0.04, _mat("pole rubber", "#1C1C1C", rough=0.7), v=10, parent=pole)
    pole.rotation_euler = dv.to_track_quat('Z', 'Y').to_euler()
    back = (0.5, 0.55, 0.0); push = (0.72, 0.62, 0.08)
    s.handle(pole, [(0.3, back), (0.52, back), (0.58, push), (0.66, back), (1.0, back)], side="R", back=None, both=False, under=0.0, lead=0.6)
    jt = ice[2]; j0 = Vector(jt.location) - Vector((0, 0, IH * 0.35 + IH * 0.7 * 2)); away = Vector((s.fw.x, s.fw.y, 0)).normalized()
    je = j0 + away * 1.2 + Vector((-0.3, 0, 0)); je.z = 0.05
    s.fall(jt, j0, je, 0.61, 0.71, spin=(90, 40, 0), bounce=0.05)
    for k, b in enumerate(blocks[2:], start=2):
        b0 = Vector(b.location) - Vector((0, 0, IH * 0.7 * k)); away = Vector((s.fw.x, s.fw.y, 0)).normalized()
        end = b0 + away * (0.75 + 0.45 * (k - 2)) + Vector((0.25 * (k - 2), 0, 0)); end.z = 0.22
        s.fall(b, b0, end, 0.6 + 0.04 * (k - 2), 0.7 + 0.04 * (k - 2), spin=(85, 15 * k, 10), bounce=0.08)
    s.dust(tz + Vector((0, 0.3, -0.3)), 0.6, w=1.0, h=0.7, dur=1.5, col=(0.7, 0.66, 0.6), dens=1.0, seed=3)
    s.touch = ("tower block:ice joint", "ice joint:tower block", "tower block:tower block", "ice joint:ice joint", "push pole:tower block", "tower block:push pole", "push pole tip:push pole shaft",
               "melt drop:rock ground", "melt drop:ice joint", "ice joint:melt drop", "push pole:rock ground", "push pole:rock", "tower block:rock ground", "rock ground:tower block", "ice joint:rock ground", "tower block:rock", "ice joint:rock")
    s.act([(0.04, "look", ice[1]), (0.06, "face", "worried"), (0.3, "look", top), (0.32, "face", "determined"), (0.62, "face", "surprised"),
           (0.7, "look", s.at(0.7, 9.0, -6.0)), (0.76, "face", "alarmed"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.happens("on a high rock ridge at sunset a tower of rock blocks is held together by bands of blue ice in its joints; the ice shrinks and drips in the low sun and the blocks settle down onto each other; Data reaches out with a long pole and pushes the top, and the top two blocks topple off the ridge and fall away",
              [x for b in blocks for x in _meshes(b)] + [x for i in ice for x in _meshes(i)] + _meshes(pole), 0.06, 0.95, moves=[pole] + blocks[1:] + ice)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
