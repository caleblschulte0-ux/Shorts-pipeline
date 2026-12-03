"""the cargo ship in the garden (Byneset, Norway, May 2025): a daily-pipeline short staged with store/director.py.
Five beats, five BUILT places, one locked lens each, five different events. Data is the homeowner who walks out with
his coffee under a red bow as tall as a house, the officer whose head drops at the console while the collision alarm
fizzles and the shore lights rush in, the neighbour whose garden hose is flattened as the bow ploughs up the lawn,
the sleeper who pulls his curtains open on a wall of red steel, and the tug's crew who winch it back off."""
import math, random
import bpy
from mathutils import Vector, Matrix
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent is not None: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _put(root, loc=(0, 0, 0), yaw=0.0, scale=1.0, parent=None):
    if parent is not None: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw)); root.scale = (scale,) * 3 if not isinstance(scale, tuple) else scale
    bpy.context.view_layer.update(); return root


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _to_lens(s, p):
    d = s.C - Vector(p); return math.degrees(math.atan2(d.x, -d.y))


def _board(name, lines, w=0.9, h=0.42, sizes=None, col="#F6F4EC", ink="#0C0C0C", parent=None, th=0.02):
    root = _E(name, parent)
    K.box(name + " card", (0, 0, 0), (w, th, h), _mat(f"card {col}", col, rough=0.6), bev=0.006, parent=root)
    im = _mat(f"board ink {ink}", ink, rough=0.6); n = len(lines); out = []
    sizes = sizes or [h / n * 0.7] * n; z = sum(sizes) * 1.25 / 2
    for wd, sz in zip(lines, sizes):
        z -= sz * 1.25 / 2; out.append(K.text(f"{name} {wd}", wd, (0, -th / 2 - 0.004, z), sz, (RAD(90), 0, 0), im, extrude=0.003, parent=root)); z -= sz * 1.25 / 2
    return root, out


DARK = lambda: _mat("device black", "#15171B", rough=0.45)
STEEL = lambda: _mat("deck steel", "#8C949B", rough=0.4, metal=0.8)


# ------------------------------------------------------------------------------------------------------------ the ship
def _hull_paint():
    return FX.ph_mat("rusty_painted_metal", scale=0.35, tint="#A11E18", name="hull red paint", paint=True)


def ship(name, length=26.0, beam=11.0, depth=6.2, draft_line=1.1, containers=True, seed=0):
    """the forward part of a small container ship at the shorts' scale (the real one is 135 m; Data is a child beside
    it). Built along local +X from the stem (x=0) aft, keel at z=0, deck at z=depth. A raked stem, flared bow, red
    hull, dark bottom paint under the waterline, white name letters, an anchor in its pocket, a deck rail, and rows
    of containers. Returns dict(root, hull, stem=local point at deck level of the stem, side=local -Y point mid)."""
    root = _E(name); rnd = random.Random(seed)
    NS, NZ = 26, 10; rake = 3.2; flat = 9.0
    verts = []; faces = []
    def half(x, z):                                           # half breadth at station x (from stem) and height z
        u = min(1.0, max(0.0, x / flat)); fx = 1 - (1 - u) ** 2.2
        g = 0.35 + 0.65 * min(1.0, (z / depth) ** 0.5) if z < depth * 0.5 else 1.0
        flare = 1.0 + 0.12 * (1 - u) * (z / depth)
        return beam / 2 * fx * g * flare
    xs = [length * (i / (NS - 1)) ** 1.6 for i in range(NS)]
    zs = [depth * j / (NZ - 1) for j in range(NZ)]
    for i, x in enumerate(xs):
        for j, z in enumerate(zs):
            xo = x - rake * (z / depth) * (1 - min(1.0, x / flat))   # the stem leans forward toward the deck
            for sy in (-1, 1): verts.append((xo, sy * max(0.02, half(x, z)), z))
    idx = lambda i, j, sd: (i * NZ + j) * 2 + sd
    for i in range(NS - 1):
        for j in range(NZ - 1):
            for sd in (0, 1):
                a, b, c, d = idx(i, j, sd), idx(i + 1, j, sd), idx(i + 1, j + 1, sd), idx(i, j + 1, sd)
                faces.append((a, b, c, d) if sd else (a, d, c, b))
    for i in range(NS - 1):                                   # the keel and the deck close it
        faces.append((idx(i, 0, 0), idx(i, 0, 1), idx(i + 1, 0, 1), idx(i + 1, 0, 0)))
        faces.append((idx(i, NZ - 1, 0), idx(i + 1, NZ - 1, 0), idx(i + 1, NZ - 1, 1), idx(i, NZ - 1, 1)))
    me = bpy.data.meshes.new(name + " hull"); me.from_pydata(verts, [], faces); me.update()
    for p in me.polygons: p.use_smooth = True
    hull = bpy.data.objects.new(name + " hull", me); bpy.context.collection.objects.link(hull); hull.parent = root
    hull.data.materials.append(_hull_paint())
    # bottom paint: a second, slightly fatter shell cut at the waterline would be heavy; a dark band box does it at range
    bot = _mat("hull bottom paint", "#2A1A16", rough=0.6)
    hb = bpy.data.objects.new(name + " bottom", me.copy()); bpy.context.collection.objects.link(hb); hb.parent = root
    hb.scale = (1.0, 1.004, draft_line / depth); hb.data.materials.clear(); hb.data.materials.append(bot)
    wh = _mat("ship letters white", "#F2F2EE", rough=0.4)
    for sy in (-1, 1):
        x = 5.0; z = depth * 0.72; y = sy * (half(x, z) + 0.03)
        K.text(f"{name} name {sy}", "NCL SALTEN", (x, y, z), 0.75, (RAD(90), 0, RAD(0 if sy < 0 else 180)), wh, extrude=0.02, parent=root)
        ax = 2.3; az = depth * 0.62; ay = sy * (half(ax, az) + 0.02)
        K.cyl(f"{name} anchor pocket {sy}", (ax, ay, az), 0.45, 0.06, _mat("anchor pocket dark", "#16100E", rough=0.8), rot=(RAD(90), 0, 0), parent=root, v=24, bev=0.0)
        K.capsule(f"{name} anchor shank {sy}", (ax, ay - sy * 0.06, az + 0.2), (ax, ay - sy * 0.06, az - 0.45), 0.08, STEEL(), parent=root, seg=10)
    st = STEEL()
    for k in range(18):                                       # the deck rail along both sides of the bow
        x = 1.0 + k * 1.3
        for sy in (-1, 1):
            K.capsule(f"{name} rail post", (x - rake * (1 - min(1, x / flat)), sy * (half(x, depth) - 0.1), depth), (x - rake * (1 - min(1, x / flat)), sy * (half(x, depth) - 0.1), depth + 0.6), 0.03, st, parent=root, seg=6)
    K.box(f"{name} forecastle", (5.5, 0, depth + 0.45), (4.0, beam * 0.6, 0.9), _hull_paint(), bev=0.08, parent=root)
    K.box(f"{name} mast", (6.0, 0, depth + 2.1), (0.25, 0.25, 2.4), _mat("mast yellow", "#E1B12C", rough=0.5), bev=0.04, parent=root)
    if containers:
        cols = ("#2E5E8C", "#B5402E", "#3E7D4A", "#C9A227", "#6E6E6E", "#8A3A6A", "#D0D3D6")
        for bay in range(4):
            x = 10.5 + bay * 3.4
            for row in range(-2, 3):
                for tier in range(2 + (bay > 0)):
                    c = cols[rnd.randrange(len(cols))]
                    K.box(f"{name} container", (x, row * 2.05, depth + 0.65 + tier * 1.3), (3.2, 1.95, 1.25), FX.ph_mat("container_side", scale=0.5, tint=c, name=f"container {c}", paint=True), bev=0.03, parent=root)
    return dict(root=root, hull=hull, half=half, depth=depth, stem=Vector((-rake, 0, depth)), length=length, beam=beam)


def house(s, loc, yaw, seed=5, wall="#E3D9C2"):
    return s.kit("house", loc=loc, yaw=yaw, seed=seed, storeys=2, wall=wall, roof="#3A3E44", weather=0.2)


def turf(s, p, t, n=30, seed=0):
    soil = _mat("thrown soil", "#4A3524", rough=0.95); grass = _mat("thrown turf", "#4F7A36", rough=0.9)
    return s.debris(Vector(p), n, t, soil, speed=2.0, size=(0.05, 0.14), seed=seed, up=1.2) + s.debris(Vector(p), n // 2, t, grass, speed=1.7, size=(0.06, 0.16), seed=seed + 3, up=1.1)


# ------------------------------------------------------------------------------------------------------------ the beats
# He is about 0.75 tall and his arms are short (a hand is never more than about 0.11 from its shoulder), so what he
# works is in his hand or right beside him, and every built thing is sized to him. L is frame left, R is frame right.

def shot1():
    """a Norwegian lawn on a bright morning: he steps out of his wooden house with a mug of coffee, and a red ship's
    bow as tall as the house stands over the garden a few strides away, its name NCL SALTEN high on the steel; he
    looks up, and the mug slips from his hand into the grass"""
    s = D.Shot(globals(), "morning_lawn_bow"); s.sky("day", sun_az=-120); s.ground("lawn", area=(-30, 30, -8, 60), relief=0.03)
    FX.water(area=(-80, 80, 14, 200), z=-0.15, col="#203C44", wave=0.25)
    s.hero(u=0.28, height=0.3, face_v=0.32, cam_h=0.3)
    house(s, (-3.4, 1.6, 0), 18, seed=5, wall="#E3D9C2")
    sh = ship("ship", seed=1); r = sh["root"]
    _put(r, (2.6, 2.2, -0.6), 64.0); r.rotation_euler = (0, RAD(-4), RAD(64.0))
    for k, p in enumerate(((1.6, 1.4, 0), (3.6, 1.0, 0), (2.4, 0.6, 0))):
        K.sph(f"torn turf {k}", p, 0.35, _mat("torn soil", "#4A3524", rough=0.95), scale=(1.6, 1.0, 0.35), seg=14, ring=8)
    s.model("garden_gnome", at=(0.9, 0.7, 0), yaw=-30, scale=1.2)
    mug = _E("coffee mug"); K.cyl("mug body", (0, 0, 0.05), 0.045, 0.1, _mat("mug white", "#F2F0EA", rough=0.35), parent=mug, v=24)
    K.cyl("mug coffee", (0, 0, 0.097), 0.04, 0.006, _mat("coffee", "#3A2414", rough=0.2), parent=mug, v=20, bev=0.0)
    K.capsule("mug handle", (0.045, 0, 0.075), (0.065, 0, 0.03), 0.012, _mat("mug white", "#F2F0EA", rough=0.35), parent=mug, seg=8)
    mug.rotation_mode = 'XYZ'
    t_up, t_slip = 0.18, 0.42
    s.handle(mug, [(0.0, (0.5, 0.6, -0.1)), (0.12, (0.6, 0.6, 0.15)), (t_slip, (0.6, 0.65, 0.12))], side="R", back=0.3, under=0.0)
    hp = s.hand_point("R", (0.6, 0.65, 0.12), t_slip)
    s.fall(mug, tuple(hp), (hp.x + 0.08, hp.y - 0.12, 0.03), t_slip + 0.01, t_slip + 0.1, spin=(80, 20, 10), bounce=0.04)
    s.dust(Vector((hp.x + 0.08, hp.y - 0.12, 0.02)), t_slip + 0.1, w=0.25, h=0.15, dur=0.8, col=(0.35, 0.22, 0.12), dens=1.5)
    s.act([(0.02, "look", "lens"), (0.06, "happy"), (t_up, "look", sh["hull"]), (t_up + 0.05, "surprised"), (t_slip + 0.04, "whoa"), (0.62, "look", "lens"), (0.7, "alarmed"), (0.86, "look", sh["hull"])])
    s.happens("on a lawn beside a wooden house he steps out with a mug of coffee and looks up at a huge red cargo ship's bow, as tall as the house and marked NCL SALTEN, standing over his garden a few strides away with containers stacked behind it; the mug slips out of his hand into the grass", _meshes(mug) + [sh["hull"]] + _meshes(r)[:8], 0.0, 0.95, moves=_meshes(mug))
    return s.done()


def shot2():
    """the ship's dark bridge at night: he stands at the console, his hand on the throttle, and his head drops lower
    and lower; the red COLLISION ALARM lamp on the console fizzles with sparks and goes dark, and the lights of the
    shore swell in the windows"""
    s = D.Shot(globals(), "night_bridge")
    s.room(floor="rubberized_track", wall="box_profile_metal_sheet", tint="#2E3A42", w=(-2.2, 2.6), d=(-3.6, 2.0), h=1.7, window=(-1.9, 2.3), sky="blue_hour", sun_az=-150, lamp=12.0, trim="#11161A", floor_tile=1.2)
    s.hero(u=0.3, height=0.42, face_v=0.54, cam_h=0.6)
    hp = s.hand_point("R", (0.5, 0.85, -0.45), 0.0); tz = hp.z - 0.04; cx, cy = hp.x + 0.35, hp.y + 0.22
    yaw_c = _to_lens(s, (cx, cy, tz)) * 0.3
    con = _E("console"); dk = DARK()
    K.box("console body", (0, 0, tz / 2), (1.3, 0.45, tz), _mat("console grey", "#3B444C", rough=0.5, metal=0.3), bev=0.02, parent=con)
    K.box("console top", (0, 0.05, tz + 0.02), (1.32, 0.5, 0.04), dk, bev=0.01, parent=con)
    for k, x in enumerate((-0.25, 0.25)):
        K.box(f"radar bezel {k}", (x, 0.15, tz + 0.2), (0.4, 0.04, 0.32), dk, bev=0.01, parent=con).rotation_euler = (RAD(-15), 0, 0)
        K.cyl(f"radar screen {k}", (x, 0.125, tz + 0.205), 0.12, 0.01, _mat("radar green", "#1FD06A", rough=0.3, emit=2.0), rot=(RAD(75), 0, 0), parent=con, v=32, bev=0.0)
    K.box("alarm plate", (0.45, -0.1, tz + 0.045), (0.26, 0.12, 0.01), _mat("alarm plate", "#E8E4D6", rough=0.5), bev=0.002, parent=con)
    K.text("alarm words", "COLLISION ALARM", (0.45, -0.158, tz + 0.05), 0.024, (RAD(70), 0, 0), _mat("board ink #0C0C0C", "#0C0C0C", rough=0.6), extrude=0.002, parent=con)
    lamp_on = _mat("alarm lamp red", "#FF2A1A", rough=0.2, emit=8.0); lamp_off = _mat("alarm lamp dead", "#4A1210", rough=0.3)
    lon = K.sph("alarm lamp lit", (0.45, -0.02, tz + 0.08), 0.045, lamp_on, parent=con, seg=16, ring=10)
    loff = K.sph("alarm lamp dead", (0.45, -0.02, tz + 0.08), 0.044, lamp_off, parent=con, seg=16, ring=10)
    _put(con, (cx, cy, 0), yaw_c)
    thr = _E("throttle lever"); K.capsule("throttle stem", (0, 0, 0), (0, 0, 0.14), 0.012, STEEL(), parent=thr, seg=8); K.sph("throttle knob", (0, 0, 0.15), 0.03, _mat("knob red", "#B81E18", rough=0.4), parent=thr, seg=12, ring=8)
    tp = con.matrix_world @ Vector((-0.5, -0.12, tz + 0.04)); thr.location = tp
    t_fizz = 0.36
    s.appear(lon, t_fizz, show=False); s.appear(loff, t_fizz)
    lp = con.matrix_world @ Vector((0.45, -0.02, tz + 0.1))
    s.flash(lp, 0.12, power=20.0, col=(1.0, 0.2, 0.15), dur=0.15, r=0.06, name="alarm blink 1"); s.flash(lp, 0.24, power=20.0, col=(1.0, 0.2, 0.15), dur=0.15, r=0.06, name="alarm blink 2")
    s.debris(lp, 16, t_fizz, _mat("spark", "#FFB23A", rough=0.4, emit=14.0), speed=1.6, size=(0.004, 0.01), seed=2, up=1.0)
    s.flash(lp, t_fizz, power=40.0, col=(1.0, 0.7, 0.3), dur=0.12, r=0.05, name="fizz")
    # the shore outside: house lights that grow as the ship closes on them
    rnd = random.Random(4); lights = []
    for k in range(14):
        p = Vector((rnd.uniform(-1.6, 2.2), 2.3, rnd.uniform(0.75, 1.15)))
        o = K.sph(f"shore light {k}", tuple(p), 0.02, _mat("shore light", "#FFD08A", rough=0.3, emit=12.0), seg=10, ring=6); lights.append(o)
        for f in range(1, s.NF + 1):
            u = (f - 1) / max(1, s.NF - 1); sc = 0.6 + 3.4 * u ** 2.2
            o.scale = (sc,) * 3; o.location = (p.x * (1 + 0.5 * u ** 2), p.y, 0.95 + (p.z - 0.95) * (1 + 1.2 * u ** 2)); o.keyframe_insert("scale", frame=f); o.keyframe_insert("location", frame=f)
    s.glow(Vector((0.2, 1.6, 1.0)), power=30.0, col=(1.0, 0.8, 0.5), keys=[(0.0, 0.1), (s.DUR, 1.0)], r=1.0, name="shore glow")
    s.glow(Vector((cx, cy - 0.3, tz + 0.4)), power=12.0, col=(0.3, 1.0, 0.5), r=0.3, name="radar glow")
    s.press(thr, [0.08], side="R", depth=0.01)
    s.act([(0.02, "look", con), (0.06, "face", "neutral"), (0.18, "look", (hp.x + 0.2, hp.y + 0.1, 0.15)), (0.22, "face", "sad"), (0.3, "look", (hp.x + 0.15, hp.y, 0.02)), (t_fizz + 0.02, "look", (hp.x + 0.1, hp.y - 0.05, 0.0)), (0.6, "look", (hp.x, hp.y - 0.1, 0.0)), (0.8, "face", "sad"), (0.9, "look", (hp.x, hp.y - 0.1, 0.0))])
    s.happens("on a cargo ship's dark bridge at night he stands at the console and his head drops lower and lower until he is asleep on his feet; the red lamp marked COLLISION ALARM blinks, fizzles with sparks and goes dark, and the lights of the shore swell bigger and bigger in the windows", _meshes(con)[:8] + [loff, lon] + lights[:6], 0.0, 0.95, moves=lights + [lon, loff])
    return s.done()


def shot3():
    """the fjord shore at dawn: he is watering his flower bed with a garden hose when the red bow comes up out of the
    water, ploughs up the lawn throwing turf, and stops beside him; he drops the hose and staggers back"""
    s = D.Shot(globals(), "dawn_fjord_shore"); s.sky("dawn", sun_az=-150); s.ground("lawn", area=(-30, 30, -8, 7.5), relief=0.02)
    FX.water(area=(-80, 80, 7.5, 200), z=-0.12, col="#2B3E48", wave=0.3)
    K.box("shore bank", (0, 7.6, -0.08), (60, 0.5, 0.2), FX.ph_mat("coast_sand_rocks_02", scale=1.0, name="shore stones"), bev=0.0)
    s.hero(u=0.26, height=0.34, face_v=0.4, cam_h=0.42)
    house(s, (-4.2, 3.4, 0), 10, seed=9, wall="#C9A24E")
    for k, x in enumerate((-1.6, -0.9, -0.2)):
        K.sph(f"flower bed {k}", (x, 0.7, 0.05), 0.25, _mat("flower bed green", "#3E6A2E", rough=0.9), scale=(1.4, 0.8, 0.4), seg=14, ring=8)
        for j in range(5): K.sph(f"flower {k}{j}", (x - 0.2 + 0.1 * j, 0.62, 0.15), 0.035, _mat(f"flower {('#E04A6A', '#F2C230', '#F2F2F0')[j % 3]}", ("#E04A6A", "#F2C230", "#F2F2F0")[j % 3], rough=0.6), seg=8, ring=6)
    sh = ship("ship", seed=3, containers=True); r = sh["root"]; r.rotation_mode = 'XYZ'
    yaw = 100.0; d = Vector((math.cos(RAD(yaw)), math.sin(RAD(yaw)), 0))
    stop = Vector((2.3, 1.6, -0.7)); start = stop - d * (-9.0)
    t_in, t_stop = 0.12, 0.5
    keys = [(0.0, start, 0), (t_in, start, 0)]
    for k in range(1, 9):
        u = k / 8; tt = t_in + (t_stop - t_in) * u; ue = 1 - (1 - u) ** 2.4
        p = start.lerp(stop, ue); p.z = -1.3 + (stop.z + 1.3) * ue; keys.append((tt, p, -4.0 * ue))
    s.move(r, [(t, tuple(p), (0, pt, yaw)) for t, p, pt in keys] + [(1.0, tuple(stop), (0, -4, yaw))], ease=False)
    for k in range(4):
        tt = t_in + (t_stop - t_in) * (0.45 + 0.15 * k); u = 1 - (1 - (0.45 + 0.15 * k)) ** 2.4; p = start.lerp(stop, u) + Vector((0, 0, 0.5))
        turf(s, (p.x - 0.6, p.y - 1.0, 0.2), tt, n=22, seed=k)
    s.dust(Vector((stop.x - 0.6, stop.y - 0.8, 0.2)), t_stop - 0.12, w=2.4, h=1.8, dur=2.0, col=(0.45, 0.36, 0.26), dens=1.8)
    FX.dust_puff(base=(start.x * 0.4 + stop.x * 0.6, 7.4, 0.0), w=2.4, h=1.4, t0=s.T(t_in) + 0.3, dur=2.0, col=(0.85, 0.9, 0.95), dens=3.0, seed=4.0, name="spray")
    s.shake(t_stop - 0.1, amp=0.02, dur=0.5)
    nz = _E("hose nozzle"); K.capsule("nozzle body", (0, -0.05, 0), (0, 0.05, 0), 0.02, _mat("nozzle green", "#2E8B3A", rough=0.4), parent=nz, seg=10)
    K.capsule("nozzle trigger", (0, 0.0, -0.02), (0, 0.03, -0.06), 0.01, STEEL(), parent=nz, seg=6); nz.rotation_mode = 'XYZ'; nz.rotation_euler = (RAD(-30), 0, RAD(-60))
    hold = (0.55, 0.75, -0.25); t_drop = t_stop - 0.06
    s.handle(nz, [(0.0, hold), (t_drop, hold)], side="R", back=0.4, under=0.0)
    hp = s.hand_point("R", hold, t_drop)
    s.fall(nz, tuple(hp), (hp.x + 0.05, hp.y - 0.08, 0.02), t_drop + 0.01, t_drop + 0.1, spin=(60, 0, 30), bounce=0.04)
    hose = _mat("hose green", "#2E8B3A", rough=0.5)
    for k in range(6): K.capsule(f"hose {k}", (-0.3 - 0.4 * k, 0.4 + 0.12 * math.sin(k), 0.015), (-0.7 - 0.4 * k, 0.4 + 0.12 * math.sin(k + 1), 0.015), 0.015, hose, seg=8)
    spray = s.debris(hp + Vector((0.1, 0.2, 0.0)), 18, 0.02, _mat("hose water", "#CFE8F2", rough=0.1, emit=0.3), speed=1.2, size=(0.006, 0.012), seed=9, up=0.6, spread=0.3)
    s.act([(0.02, "look", (0.0, 0.7, 0.0)), (0.05, "happy"), (t_in + 0.05, "look", sh["hull"]), (t_in + 0.12, "surprised"), (t_stop - 0.08, "alarmed"), (t_stop, "step", (-0.25, -0.15)), (0.68, "whoa"), (0.84, "look", "lens"), (0.9, "face", "alarmed")])
    s.happens("on a lawn by the fjord at dawn he is watering a flower bed with a garden hose when a huge red cargo ship's bow comes up out of the water and ploughs up the lawn, throwing turf and soil, and stops right beside him; he drops the hose and staggers back", [sh["hull"]] + _meshes(r)[:6] + _meshes(nz), 0.05, 0.95, moves=[sh["hull"]] + _meshes(r) + _meshes(nz))
    return s.done()


def shot4():
    """his bedroom, early morning: the curtains are drawn; the doorbell on the wall rattles and rings; he pulls the
    curtains open and the whole window is red steel, rivets and the white letters of the ship's name"""
    s = D.Shot(globals(), "bedroom_red_window")
    s.room(floor="wood_floor_deck", wall="white_plaster_02", tint="#C8D6E2", w=(-2.0, 2.4), d=(-3.6, 1.9), h=1.75, window=None, sky="dawn", sun_az=-150, lamp=90.0, trim="#F2F0EA", floor_tile=1.2)
    s.hero(u=0.3, height=0.42, face_v=0.54, cam_h=0.6)
    hp = s.hand_point("R", (0.35, 0.95, 0.15), 0.0)
    wx0, wx1 = hp.x - 0.05, hp.x + 1.15; wz0, wz1 = 0.35, 1.45; wy = 1.9
    wcx = (wx0 + wx1) / 2
    wall_m = FX.ph_mat("white_plaster_02", scale=1.4, tint="#C8D6E2", name="bed wall", paint=True)
    # the window: a hole in the back wall's own plane, framed; behind it the ship's side, close enough to touch
    K.box("window frame top", (wcx, wy - 0.02, wz1 + 0.03), (wx1 - wx0 + 0.12, 0.08, 0.06), _mat("window frame white", "#F4F2EC", rough=0.35), bev=0.01)
    K.box("window frame sill", (wcx, wy - 0.05, wz0 - 0.03), (wx1 - wx0 + 0.16, 0.14, 0.05), _mat("window frame white", "#F4F2EC", rough=0.35), bev=0.01)
    for x in (wx0, wcx, wx1): K.box("window mullion", (x, wy - 0.02, (wz0 + wz1) / 2), (0.05, 0.06, wz1 - wz0), _mat("window frame white", "#F4F2EC", rough=0.35), bev=0.008)
    steel = FX.ph_mat("rusty_painted_metal", scale=0.35, tint="#A11E18", name="hull red paint", paint=True)
    K.box("ship side", (wcx, wy + 0.5, 1.0), (6.0, 0.1, 4.0), steel, bev=0.0)
    rv = _mat("rivet", "#7A1612", rough=0.4, metal=0.4)
    for k in range(7):
        for j in range(4): K.sph("rivet", (wx0 - 0.3 + 0.28 * k, wy + 0.44, 0.45 + 0.3 * j), 0.018, rv, seg=8, ring=6)
    K.box("plate seam", (wcx, wy + 0.44, 0.95), (3.0, 0.01, 0.02), rv, bev=0.0)
    K.text("ship letters", "SALTEN", (wcx + 0.15, wy + 0.43, 0.62), 0.42, (RAD(90), 0, 0), _mat("ship letters white", "#F2F2EE", rough=0.4), extrude=0.02)
    s.glow(Vector((wcx, wy - 0.4, 1.0)), power=25.0, col=(1.0, 0.45, 0.35), r=0.6, name="red window light")
    # the curtains: two panels on a rail; the near one rides his hand to the side
    cm = _mat("curtain blue", "#2F4F7A", rough=0.9); cw = (wx1 - wx0) / 2 + 0.05
    K.capsule("curtain rail", (wx0 - 0.4, wy - 0.12, wz1 + 0.12), (wx1 + 0.4, wy - 0.12, wz1 + 0.12), 0.012, STEEL(), seg=8)
    def panel(name):
        r = _E(name)
        for k in range(6): K.box(f"{name} fold {k}", (-cw / 2 + cw * (k + 0.5) / 6, 0.015 * (k % 2), -(wz1 - wz0 + 0.3) / 2), (cw / 6 + 0.01, 0.03, wz1 - wz0 + 0.3), cm, bev=0.01, parent=r)
        return r
    near = panel("curtain near"); far = panel("curtain far")
    near.location = (wx0 + cw / 2 - 0.02, wy - 0.15, wz1 + 0.12); far.location = (wx1 - cw / 2 + 0.02, wy - 0.15, wz1 + 0.12)
    grip = Vector((wx0 + cw - 0.06, wy - 0.17, hp.z))
    t_bell, t_pull = 0.1, 0.38
    # near curtain: his hand takes its edge and draws it across to the left; it squashes as it bunches
    p0 = Vector(near.location); p1 = p0 + Vector((-cw * 0.85, 0, 0))
    s.move(near, [(0.0, tuple(p0), None), (t_pull, tuple(p0), None), (t_pull + 0.16, tuple(p1), None), (1.0, tuple(p1), None)])
    for f in range(1, s.NF + 1):
        u = D._ease(((f - 1) / D.FPS - s.T(t_pull)) / max(1e-6, s.T(0.16))); near.scale = (1 - 0.7 * u, 1, 1); near.keyframe_insert("scale", frame=f)
    s.move(far, [(0.0, tuple(far.location), None), (t_pull + 0.04, tuple(far.location), None), (t_pull + 0.22, tuple(Vector(far.location) + Vector((cw * 0.8, 0, 0))), None)])
    for f in range(1, s.NF + 1):
        u = D._ease(((f - 1) / D.FPS - s.T(t_pull + 0.04)) / max(1e-6, s.T(0.18))); far.scale = (1 - 0.7 * u, 1, 1); far.keyframe_insert("scale", frame=f)
    hand = _E("curtain grip point"); hand.location = grip
    s.move(hand, [(0.0, tuple(grip), None), (t_pull, tuple(grip), None), (t_pull + 0.16, tuple(grip + Vector((-cw * 0.6, 0, 0))), None)])
    s.handle(hand, [(t_pull - 0.06, "show"), (t_pull, grip), (t_pull + 0.16, grip + Vector((-cw * 0.6, 0, 0)))], side="R", back=0.4, under=0.0)
    # the doorbell box on the wall: it rattles and rings
    bell = _E("door bell"); K.cyl("bell dome", (0, -0.02, 0), 0.07, 0.04, _mat("bell brass", "#C9A24A", rough=0.3, metal=1.0), rot=(RAD(90), 0, 0), parent=bell, v=24)
    K.box("bell box", (0, 0.0, -0.12), (0.12, 0.04, 0.12), _mat("bell box cream", "#E9DFC6", rough=0.5), bev=0.01, parent=bell)
    bpos = Vector((-0.9, 1.86, 1.05)); bell.location = bpos
    for f in range(1, s.NF + 1):
        tt = (f - 1) / D.FPS; ring = s.T(t_bell) <= tt <= s.T(t_bell + 0.22)
        bell.location = bpos + Vector((0.008 * math.sin(tt * 110) if ring else 0.0, 0, 0)); bell.keyframe_insert("location", frame=f)
    for k in range(3): s.flash(bpos + Vector((0, -0.1, 0)), t_bell + 0.07 * k, power=6.0, col=(1.0, 0.95, 0.8), dur=0.1, r=0.06, name=f"bell ring {k}")
    s.model("painted_wooden_nightstand", at=(-1.3, 1.5, 0), yaw=0)
    s.act([(0.02, "look", bell), (t_bell + 0.02, "surprised"), (0.26, "look", near), (t_pull + 0.18, "look", (wcx, wy, 1.0)), (t_pull + 0.22, "alarmed"), (0.7, "whoa"), (0.84, "look", "lens"), (0.9, "face", "surprised")])
    s.happens("in a pale blue bedroom at dawn the doorbell on the wall rattles and rings; he pulls the blue curtains open and the whole window is filled by a wall of red ship's steel with rivets and the big white letters SALTEN, close enough to touch", _meshes(near) + _meshes(far) + [o for o in bpy.data.objects if o.name.startswith("ship letters")] + _meshes(bell), 0.05, 0.95, moves=_meshes(near) + _meshes(far) + _meshes(bell))
    return s.done()


def shot5():
    """on a tug's deck out on the fjord: a towing cable runs from the tug's winch to the grounded ship's stern-side;
    he hauls on the winch's crank, the cable snaps taut, and the red ship slides back off the lawn into the water with
    a white spray, the wooden house left standing beside the furrow"""
    s = D.Shot(globals(), "tug_deck_fjord"); s.sky("afternoon", sun_az=-60)
    FX.water(area=(-120, 120, -10, 200), z=-0.3, col="#26444E", wave=0.4)
    K.box("far shore", (0, 46, -0.4), (200, 30, 1.2), FX.ph_mat("grass_medium_01", scale=4.0, name="far shore grass"), bev=0.0)
    s.hero(u=0.3, height=0.4, face_v=0.5, cam_h=0.55)
    deck = FX.ph_mat("metal_plate_02", scale=0.8, name="tug deck plate")
    K.box("tug deck", (0.6, 0.4, -0.06), (3.6, 3.2, 0.12), deck, bev=0.02)
    K.box("tug bulwark", (0.6, -1.25, 0.12), (3.6, 0.1, 0.36), _mat("tug orange", "#D9601C", rough=0.5), bev=0.02)
    K.box("tug bulwark side", (2.35, 0.4, 0.12), (0.1, 3.2, 0.36), _mat("tug orange", "#D9601C", rough=0.5), bev=0.02)
    hp = s.hand_point("R", (0.45, 0.9, -0.4), 0.0)
    wx, wy = hp.x + 0.32, hp.y + 0.28
    K.box("winch frame", (wx, wy, 0.2), (0.5, 0.3, 0.4), _mat("winch blue", "#1F4E8C", rough=0.5, metal=0.3), bev=0.02)
    drum = K.cyl("winch drum", (wx, wy, 0.42), 0.14, 0.42, _mat("cable drum", "#3A3D42", rough=0.5, metal=0.6), rot=(0, RAD(90), 0), v=28); drum.rotation_mode = 'XYZ'
    for f in range(1, s.NF + 1): drum.rotation_euler = (-(f - 1) / D.FPS * 2.5, RAD(90), 0); drum.keyframe_insert("rotation_euler", frame=f)
    K.cyl("bollard", (wx + 0.7, wy + 0.9, 0.12), 0.08, 0.24, STEEL(), v=16)
    # the ship aground beyond, broadside: it slides back into the water as the cable pulls
    sh = ship("ship", seed=7); r = sh["root"]; r.rotation_mode = 'XYZ'
    p_aground = Vector((-6.0, 30.0, -0.6)); yaw = 160.0; back = Vector((math.cos(RAD(yaw)), math.sin(RAD(yaw)), 0)) * -7.0
    house(s, (-15.0, 36.0, 0.2), -10, seed=11, wall="#E3D9C2")
    K.box("near shore lawn", (-12.0, 37.0, -0.1), (40, 10, 0.5), FX.ph_mat("grass_medium_01", scale=2.0, name="lawn grass"), bev=0.0)
    t_haul, t_free = 0.18, 0.5
    keys = [(0.0, p_aground, -4.0), (t_haul, p_aground, -4.0)]
    for k in range(1, 9):
        u = k / 8; tt = t_haul + (0.95 - t_haul) * u; ue = u * u * (3 - 2 * u)
        p = p_aground + back * ue; p.z = -0.6 - 1.0 * ue; keys.append((tt, p, -4.0 * (1 - ue)))
    s.move(r, [(t, tuple(p), (0, pt, yaw)) for t, p, pt in keys], ease=False)
    for k in range(3): FX.dust_puff(base=(p_aground.x + 2.0 * k - 2.0, p_aground.y - 4.0, -0.2), w=3.0, h=1.6, t0=s.T(t_free) + 0.2 * k, dur=2.2, col=(0.9, 0.93, 0.96), dens=3.0, seed=float(k), name=f"spray {k}")
    # the cable: from the drum to the ship, a sagging line that pulls straight
    cab = _mat("tow cable", "#2A2B2E", rough=0.5, metal=0.4); segs = []
    for k in range(12): segs.append(K.capsule(f"tow cable {k}", (0, 0, 0), (0, 0, 1), 0.02, cab, seg=6))
    a = Vector((wx, wy + 0.1, 0.42))
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); bpy.context.view_layer.update(); tt = (f - 1) / D.FPS
        b = r.matrix_world @ Vector((sh["length"] * 0.95, 0, sh["depth"] * 0.7))
        sag = 1.4 * (1 - D._ease((tt - s.T(0.08)) / max(1e-6, s.T(t_haul) - s.T(0.08))))
        pts = [a.lerp(b, k / 12) - Vector((0, 0, sag * math.sin(math.pi * k / 12))) for k in range(13)]
        for k, sg in enumerate(segs):
            p, q = pts[k], pts[k + 1]; d = q - p
            sg.location = p; sg.rotation_mode = 'QUATERNION'; sg.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized()); sg.scale = (1, 1, d.length)
            sg.keyframe_insert("location", frame=f); sg.keyframe_insert("rotation_quaternion", frame=f); sg.keyframe_insert("scale", frame=f)
    crank = _E("winch crank"); K.capsule("crank arm", (0, 0, 0), (0, 0, 0.12), 0.012, STEEL(), parent=crank, seg=8); K.capsule("crank grip", (0, 0, 0.12), (0, -0.06, 0.12), 0.018, _mat("grip red", "#B81E18", rough=0.4), parent=crank, seg=8)
    c0 = Vector((wx - 0.27, wy - 0.05, 0.42)); keys_h = []
    for k in range(9):
        t = 0.06 + 0.1 * k; ang = RAD(-120 * k)
        keys_h.append((t, c0 + Vector((0, 0.1 * math.sin(ang), 0.1 * math.cos(ang)))))
    crank.location = keys_h[0][1]
    s.handle(crank, keys_h, side="R", back=0.4, under=0.0)
    s.act([(0.02, "look", r), (0.06, "determined"), (0.2, "look", crank), (0.34, "look", r), (t_free + 0.04, "surprised"), (0.64, "happy"), (0.8, "thumbs_up"), (0.92, "look", "lens")])
    s.happens("on an orange tug's deck out on the fjord he cranks the winch; the towing cable to the big red cargo ship aground on the far lawn snaps taut, and the ship slides back off the lawn into the water with a white spray, leaving the wooden house standing", [sh["hull"]] + _meshes(r)[:6] + segs[:6] + _meshes(crank), 0.05, 0.95, moves=[sh["hull"]] + _meshes(r) + _meshes(crank) + segs)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
