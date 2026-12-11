"""how a storm floated an Alaska village's houses away (Alaska Public Media, 22 Oct 2025: on 12 October 2025 the
remnants of Typhoon Halong pushed seawater more than six and a half feet above the normal high tide line at Kipnuk,
lifted homes off their foundations and deposited some miles away; most residents evacuated on military helicopters.
Rick Thoman, UAF, in The Conversation via PBS: homes set afloat with people inside, permafrost thawing, land subsiding).
Five built places, one locked lens each, five different events: on a boardwalk in a flooded village a house lifts off
its posts and floats past him and a wave throws spray over him; in a village street at dusk the storm rips a tin roof
sheet off a house and it tumbles past him as he carries the fuel can; on a pier he hits the siren as the sea climbs
the tide staff past the red high-tide mark and over a shed's whole front door; on flat tundra he drives a stake that
sinks into the thawed mush and a sheet of sea races across the plain onto him; on the airstrip he loads a family's
suitcase onto the luggage cart and the military helicopter lifts off in a storm of grit."""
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



# ======================================================================================================= the village kit

def plank_mat(tint="#7A6450", name="boardwalk planks"):
    return FX.ph_mat("weathered_planks", scale=0.7, tint=tint, name=name, bump=1.2)


def flood_mat():
    return "#4A4232"


def boardwalk(s, a, b, z=0.0, w=0.8, post_to=-0.8, name="boardwalk"):
    """a plank boardwalk from a to b (ground points), its deck top at z, on posts down to post_to"""
    pm = plank_mat(); post = _mat("boardwalk post", "#4A3C30", rough=0.8)
    d = (b - a); L = d.length; u = d.normalized(); n = Vector((-u.y, u.x, 0)); yaw = math.atan2(u.y, u.x)
    k = 0; x = 0.0
    while x < L:
        c = a + u * (x + 0.07); c.z = z - 0.02
        o = K.box(f"{name} plank {k}", tuple(c), (0.13, w, 0.04), pm, bev=0.006); o.rotation_euler = (0, 0, yaw)
        x += 0.15; k += 1
    for j in range(int(L / 1.2) + 1):
        for sd in (-1, 1):
            c = a + u * (j * 1.2 + 0.1) + n * (sd * (w / 2 - 0.05))
            K.cyl(f"{name} post {j} {sd}", (c.x, c.y, (z - 0.04 + post_to) / 2), 0.04, z - 0.04 - post_to, post, v=10)
    for sd in (-1, 1):
        c = a + u * (L / 2) + n * (sd * (w / 2 - 0.05)); c.z = z - 0.07
        o = K.box(f"{name} stringer {sd}", tuple(c), (L, 0.06, 0.06), post, bev=0.004); o.rotation_euler = (0, 0, yaw)


def stilt_house(name, loc, yaw, seed, ground_z, w=2.6, d=2.2, lit=(), wall=None, roof=None):
    """a small one-storey village house up on wooden posts above the tundra, the way houses in Kipnuk stand. Returns
    the FX.house dict; its root sits on the posts' tops at loc.z"""
    hs = FX.house(name, loc=tuple(loc), yaw=yaw, w=w, d=d, h=1.05, storeys=1, base=0.12, seed=seed, lit=lit, wall=wall, roof=roof, pitch=30)
    post = _mat("house post", "#3E3228", rough=0.85)
    c, sn = math.cos(yaw), math.sin(yaw)
    for i in (-1, 0, 1):
        for j in (-1, 1):
            lx, ly = i * (w / 2 - 0.15), j * (d / 2 - 0.15)
            x = loc.x + lx * c - ly * sn; y = loc.y + lx * sn + ly * c
            K.cyl(f"{name} post {i} {j}", (x, y, (loc.z + ground_z) / 2), 0.06, loc.z - ground_z, post, v=10)
    return hs


# ======================================================================================================= shot 1
def shot1():
    """storm light over a flooded Yup'ik village on the tundra: small houses up on posts, brown floodwater all round,
    Data on a plank boardwalk. The house beside the boardwalk lifts off its posts and floats away, turning; a swell
    runs under the boardwalk and throws spray over him"""
    s = D.Shot(globals(), "kipnuk_flooded_boardwalk_house_afloat")
    s.sky("overcast", sun_az=-50)
    s.hero(u=0.7, height=0.3, face_v=0.5, cam_h=1.35, yaw=-30)
    rt, fh, yc = basis(s)
    GZ = -0.75
    s.ground("mud", area=(-40, 40, -6, 80), zfn=lambda x, y: GZ + 0.06 * FX.fbm(x * 0.3, y * 0.3, 4), step=0.5, tint="#6A5A44")
    w = FX.water(area=(-60, 60, -6, 120), z=GZ, col="#4A4232", wave=0.7, rough=0.08, drift=(0.6, 0.2), name="floodwater")
    _key(w["water"], "location", [(0.0, Vector((0, 0, 0.12))), (0.45, Vector((0, 0, 0.5))), (1.0, Vector((0, 0, 0.6)))], s)
    caused(s, w["water"])
    boardwalk(s, -fh * 1.4 + rt * 0.1, fh * 3.0 + rt * 0.3, z=0.0, post_to=GZ)
    boardwalk(s, fh * 3.0 + rt * 0.3, fh * 9.0 + rt * 1.6, z=0.0, post_to=GZ, name="far boardwalk")
    # the village: houses on posts, standing in the flood
    for k, (u, dp) in enumerate(((0.15, 13.0), (0.42, 15.0), (0.68, 12.5), (0.92, 14.0), (0.3, 20.0), (0.8, 21.0))):
        q = s.at(u, dp); q.z = 0.35
        stilt_house(f"village house {k}", q, yc + math.radians(180 + 12 * (k - 2)), 70 + k, GZ, lit=(0,) if k % 2 else ())
    # THE house: beside the boardwalk, it lifts off its posts and floats off to the left, turning
    q = s.at(0.3, 8.2); q.z = 0.3
    hs = stilt_house("floating house", q, yc + math.radians(200), 81, GZ, wall="#5E7FA0", roof="#7A2E26")
    r = hs["root"]; p0 = Vector(r.location)
    pts = [(0.0, p0), (0.18, p0), (0.38, p0 + Vector((0, 0, 0.24))), (0.62, p0 + Vector((0, 0, 0.3)) - rt * 0.4 - fh * 1.0),
           (1.0, p0 + Vector((0, 0, 0.32)) - rt * 0.9 - fh * 2.2)]
    for k in range(0, s.NF + 1, 2):
        t = k / max(1, s.NF)
        for (ta, pa), (tb, pb) in zip(pts, pts[1:]):
            if ta <= t <= tb:
                u_ = (t - ta) / max(1e-6, tb - ta); u_ = u_ * u_ * (3 - 2 * u_)
                p = pa.lerp(pb, u_); break
        bob = 0.03 * math.sin(t * 13.0) if t > 0.3 else 0.0
        r.location = p + Vector((0, 0, bob)); r.keyframe_insert("location", frame=max(1, k))
        r.rotation_euler = (0.03 * math.sin(t * 9.0) if t > 0.3 else 0.0, 0.0, yc + math.radians(200 + 28 * max(0.0, t - 0.3)))
        r.keyframe_insert("rotation_euler", frame=max(1, k))
    caused(s, r)
    # a fuel drum drifting past on the flood
    drum = _E("drifting fuel drum")
    LK.cyl("drifting fuel drum body", (0, 0, 0), 0.2, 0.55, _mat("drum blue", "#2C4E7A", rough=0.5, metal=0.4), v=24, parent=drum)
    for zz in (-0.15, 0.15): LK.cyl(f"drifting fuel drum rib {zz}", (0, 0, zz), 0.205, 0.025, _mat("drum rib", "#22405F", rough=0.45, metal=0.5), v=24, parent=drum)
    a = s.at(0.95, 4.4); a.z = GZ + 0.45; b = s.at(0.82, 5.2); b.z = GZ + 0.55
    _key(drum, "location", [(0.0, a), (1.0, b)], s); _key(drum, "rotation_euler", [(0.0, Euler((0.15, 0, 0.3))), (1.0, Euler((-0.12, 0.1, 1.4)))], s)
    caused(s, drum)
    # the flood carries the village's wreckage: planks, a door, a cooler, all drifting the same way
    rw = random.Random(23); pm = plank_mat("#8A7058", "drift wood")
    for k in range(16):
        o = _E(f"drifting wreck {k}")
        kind = k % 4
        if kind == 3: LK.box(f"drifting wreck cooler {k}", (0, 0, 0), (0.35, 0.22, 0.2), _mat("cooler white", "#D8D4CA", rough=0.5), bev=0.02, parent=o)
        elif kind == 2: LK.box(f"drifting wreck door {k}", (0, 0, 0), (0.45, 0.9, 0.04), _mat("door green", "#3E5A44", rough=0.6), bev=0.01, parent=o)
        else: LK.box(f"drifting wreck plank {k}", (0, 0, 0), (rw.uniform(0.6, 1.4), 0.12, 0.03), pm, bev=0.005, parent=o)
        u = rw.uniform(0.0, 1.0); dp = rw.uniform(2.6, 11.0)
        if 0.45 < u < 0.95 and dp < 4.5: u = rw.choice((0.1, 0.25))
        a = s.at(u, dp); a.z = GZ + 0.58; b = a - rt * rw.uniform(0.4, 0.9) - fh * rw.uniform(0.2, 0.6)
        if math.hypot(a.x, a.y) < 1.0: continue
        _key(o, "location", [(0.0, a), (1.0, b)], s); _key(o, "rotation_euler", [(0.0, Euler((0, 0, rw.uniform(0, 6)))), (1.0, Euler((0.05, -0.04, rw.uniform(0, 6))))], s)
        caused(s, o)
    # the swell under the boardwalk throws spray over him
    sp = s.debris(Vector((0, 0, -0.15)) + fh * 0.4 - rt * 0.45, 60, 0.62, _mat("muddy spray", "#B8AE98", rough=0.3), speed=2.0, size=(0.008, 0.022), seed=11, up=1.8, spread=0.7, ground_z=-0.2)
    tussocks(600, (-30, 30, 8, 40), lambda x, y: GZ + 0.55, seed=5, tint="#8C8052", size=(0.1, 0.3))
    nm = ["floodwater", "mud", "ground", "boardwalk", "far boardwalk", "village house", "floating house", "house post", "debris", "sedge", "drifting fuel drum", "fx ", "drifting wreck"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", r), (0.04, "face", "surprised"), (0.4, "look", p0 - rt * 1.0 + Vector((0, 0, 0.6)), 1.0), (0.5, "face", "alarmed"),
           (0.64, "whoa"), (0.8, "step", (-0.1, -0.14), 1.0)])
    s.happens("storm light over a flooded village of small houses on posts; brown floodwater rises round them; the blue house beside Data's plank boardwalk lifts off its posts and floats away, turning; a swell throws spray over him",
              [r, w["water"]] + sp, 0.05, 0.9, moves=[r] + sp)
    return s.done()

# ======================================================================================================= shot 2
def shot2():
    """blue hour in the village street as the storm comes in: houses on posts with lit windows, puddles on the mud.
    Data lifts a lit storm lantern and sets it on a fuel drum; the wind rips a tin sheet off the roof of the house
    beside him and it cartwheels through the air past him and slams into the mud"""
    s = D.Shot(globals(), "storm_porch_boarding_window")
    s.sky("dusk", sun_az=120)
    s.hero(u=0.3, height=0.3, face_v=0.5, cam_h=1.2, yaw=26)
    rt, fh, yc = basis(s)
    gz = lambda x, y: 0.04 * FX.fbm(x * 0.4, y * 0.4, 8)
    s.ground("mud", area=(-30, 30, -6, 60), zfn=gz, step=0.3, tint="#9A8A70")
    L0 = s.at(0.6, 2.5); clear = lambda x, y: math.hypot(x, y) < 1.0 or math.hypot(x - L0.x, y - L0.y) < 1.3
    tussocks(2500, (-14, 14, -3, 14), gz, avoid=clear, seed=31, tint="#9A8C56", size=(0.08, 0.24))
    FX.rocks(n=40, area=(-8, 8, -2, 10), zfn=gz, size=(0.08, 0.25), seed=33, avoid=clear, tint="#6E6A62")
    FX.water(area=(-30, 30, 9, 60), z=0.02, col="#2A3036", wave=0.3, rough=0.1, name="puddled street")
    boardwalk(s, -rt * 2.0 + fh * 2.2, rt * 3.5 + fh * 2.2, z=0.25, post_to=0.0, name="street boardwalk")
    for k, (u, dp) in enumerate(((0.05, 9.0), (0.35, 12.0), (0.95, 11.0), (0.6, 16.0), (0.2, 17.0))):
        q = s.at(u, dp); q.z = 0.7
        stilt_house(f"village house {k}", q, yc + math.radians(180 + 10 * (k - 2)), 90 + k, 0.0, lit=(0, 1))
    q = s.at(0.78, 5.6); q.z = 0.6
    hs = stilt_house("windward house", q, yc + math.radians(160), 97, 0.0, lit=(0, 1), wall="#8A5A3A", roof="#5E6A70")
    rp = q + Vector((0, 0, hs["top"] + 0.35))
    zinc = FX.ph_mat("corrugated_iron_03", scale=0.5, tint="#9AA2A8", name="torn roof tin", bump=0.6)
    sheet = _E("torn tin roof sheet", loc=tuple(rp))
    LK.box("torn tin roof sheet panel", (0, 0, 0), (1.5, 0.8, 0.012), zinc, bev=0.002, parent=sheet)
    land = L0.copy(); land.z = 0.05
    m1 = s.at(0.9, 4.2); m1.z = 2.0; m2 = s.at(0.66, 3.1); m2.z = 1.2
    path = [(0.0, rp, (0.0, math.radians(30), yc)), (0.3, rp, (0.0, math.radians(30), yc)),
            (0.42, m1, (math.radians(70), math.radians(140), yc + 0.6)),
            (0.56, m2, (math.radians(200), math.radians(260), yc + 1.4)),
            (0.68, land.lerp(m2, 0.4), (math.radians(300), math.radians(330), yc + 2.0)),
            (0.76, land, (math.radians(360), math.radians(360), yc + 2.2)), (1.0, land, (math.radians(360), math.radians(360), yc + 2.2))]
    for tt, pp, rr in path:
        sheet.location = pp; sheet.keyframe_insert("location", frame=D._F(s.T(tt)))
        sheet.rotation_euler = rr; sheet.keyframe_insert("rotation_euler", frame=D._F(s.T(tt)))
    caused(s, sheet)
    sp = s.debris(land + Vector((0, 0, 0.05)), 30, 0.76, _mat("street mud spray", "#4A3E30", rough=0.4), speed=1.6, size=(0.01, 0.03), seed=21, up=1.2, spread=0.6, ground_z=0.02)
    s.shake(0.76, amp=0.015, dur=0.4)
    # the fuel drum at his side and the lantern he lifts onto it
    hp = s.hand_point("R", (0.4, 0.8, -0.45), 0.0)
    ob = Vector((hp.x, hp.y, 0)).normalized(); dc = Vector((hp.x, hp.y, 0)) + ob * 0.16
    K.cyl("fuel drum", (dc.x, dc.y, (hp.z - 0.06) / 2), 0.13, hp.z - 0.06, _mat("drum red", "#8E2A1E", rough=0.5, metal=0.4), v=24)
    K.cyl("fuel drum lid", (dc.x, dc.y, hp.z - 0.06), 0.125, 0.012, _mat("drum lid", "#5E1C14", rough=0.4, metal=0.5), v=24)
    lan = _E("storm lantern")
    brass = _mat("lantern brass", "#8A6A2E", rough=0.35, metal=0.8)
    HB = 0.17      # the lantern hangs from his hand by its bail: its origin is the bail's top
    LK.cyl("storm lantern base", (0, 0, 0.015 - HB), 0.045, 0.03, brass, v=16, parent=lan)
    LK.cyl("storm lantern glass", (0, 0, 0.075 - HB), 0.035, 0.09, _mat("lantern glass glow", "#FFD08A", rough=0.1, emit=6.0), v=16, parent=lan)
    LK.cyl("storm lantern cap", (0, 0, 0.13 - HB), 0.04, 0.02, brass, v=16, parent=lan)
    LK.capsule("storm lantern bail", (0, 0, 0.14 - HB), (0, 0, -0.005), 0.006, brass, parent=lan, seg=8)
    for a in (0, 1, 2, 3):
        LK.cyl(f"storm lantern guard {a}", (0.04 * math.cos(a * 1.57), 0.04 * math.sin(a * 1.57), 0.075 - HB), 0.004, 0.1, brass, v=6, parent=lan)
    lamp = s.glow(Vector((0, 0, 0)), power=40.0, col=(1.0, 0.72, 0.4), r=0.05, name="storm lantern light"); _P(lamp, lan); lamp.location = (0, 0, 0.075 - HB)
    top = Vector((hp.x, hp.y, hp.z - 0.054 + HB)) + ob * 0.06
    lan.location = s.hand_point("R", (0.35, 0.65, -0.4), 0.0)
    s.handle(lan, [(0.0, (0.35, 0.65, -0.4)), (0.14, (0.45, 0.7, -0.15)), (0.3, top)], side="R", both=False, under=0.0, back=1.6, lead=0.5)
    nm = ["mud", "ground", "puddled street", "street boardwalk", "village house", "windward house", "house post", "debris", "fx ", "fuel drum", "torn tin", "storm lantern"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", lan), (0.04, "face", "determined"), (0.34, "look", rp, 1.0), (0.4, "face", "alarmed"),
           (0.58, "look", land, 1.3), (0.86, "step", (0.1, -0.14), 1.0)])
    s.happens("blue hour in a village street of small houses on posts with lit windows as a storm comes in; Data lifts a lit storm lantern onto a fuel drum; the wind rips a tin sheet off the roof of the house beside him and it cartwheels through the air past him and slams into the mud",
              [sheet, lan] + sp, 0.05, 0.9, moves=[sheet, lan] + sp)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a grey evening on the Bering Sea shore: a plank pier on tall posts, a tide staff painted in bands with a red
    high-tide mark, and below it on the beach a fish shed with its front door. Data hits the storm siren on its post
    and the red lamp starts to flash, while the sea climbs the staff past the red mark and up the shed's whole door"""
    s = D.Shot(globals(), "bering_sea_steaming_tide_staff")
    s.sky("evening", sun_az=-120)
    s.hero(u=0.72, height=0.3, face_v=0.52, cam_h=1.25, yaw=-28)
    rt, fh, yc = basis(s)
    BZ = -1.2
    s.ground("shore", area=(-40, 40, -6, 80), zfn=lambda x, y: BZ - 0.22 + 0.06 * FX.fbm(x * 0.3, y * 0.3, 6) - 0.05 * max(0.0, y - 9.0), step=0.4, tint="#8A8270")
    w = FX.water(area=(-80, 80, -6, 200), z=0.0, col="#3A4A48", wave=0.9, rough=0.06, drift=(0.8, 0.4), name="rising sea")
    w["water"].location.z = BZ - 0.35
    _key(w["water"], "location", [(0.0, Vector((0, 0, BZ - 0.35))), (0.12, Vector((0, 0, BZ - 0.3))), (0.9, Vector((0, 0, -0.08))), (1.0, Vector((0, 0, -0.06)))], s)
    caused(s, w["water"])
    boardwalk(s, -fh * 1.4 + rt * 0.05, fh * 8.0 + rt * 0.4, z=0.0, w=1.1, post_to=BZ - 0.6, name="pier")
    # the tide staff on its own pile, out from the pier
    st = s.at(0.4, 3.0); st.z = 0
    white = _mat("tide staff white", "#E8E6DE", rough=0.5); ink = _mat("tide staff ink", "#1C1C1C", rough=0.5)
    K.cyl("tide staff pile", (st.x, st.y, (BZ - 0.6 + 0.7) / 2), 0.07, 0.7 - (BZ - 0.6), _mat("pile wood", "#4A3C30", rough=0.85), v=12)
    board = K.box("tide staff board", (st.x, st.y, (BZ - 0.5 + 0.6) / 2) , (0.2, 0.03, 0.6 - (BZ - 0.5)), white, bev=0.004)
    board.rotation_euler = (0, 0, yc); board.location += -fh * 0.08
    z = BZ - 0.4; k = 0
    while z < 0.55:
        o = K.box(f"tide staff tick {k}", (st.x, st.y, z), (0.1 if k % 2 else 0.18, 0.035, 0.03), ink, bev=0.0)
        o.rotation_euler = (0, 0, yc); o.location += -fh * 0.1 - rt * (0.05 if k % 2 else 0.01); z += 0.1; k += 1
    hi = K.box("tide staff high tide band", (st.x, st.y, BZ + 0.1), (0.24, 0.04, 0.07), _mat("high tide red", "#C2261C", rough=0.4), bev=0.0)
    hi.rotation_euler = (0, 0, yc); hi.location += -fh * 0.105
    # the fish shed on the beach below: its door the yardstick
    sh = s.at(0.3, 6.0); sh.z = BZ - 0.2
    shed = FX.house("fish shed", loc=(sh.x, sh.y, sh.z), yaw=yc + math.radians(195), w=2.2, d=1.8, h=1.0, storeys=1, base=0.1, seed=111, wall="#6E8A9A", roof="#4E5458", pitch=24)
    FX.rocks(n=60, area=(-10, 6, 2, 14), zfn=lambda x, y: BZ - 0.3, size=(0.1, 0.4), seed=41, tint="#5E5A54")
    for k in range(10):
        q = s.at(0.05 + 0.09 * k, 12.0 + 1.5 * (k % 3)); q.z = BZ - 0.2
        K.cyl(f"old pier pile {k}", (q.x, q.y, q.z + 0.6), 0.06, 1.6 + 0.3 * (k % 2), _mat("pile wood", "#4A3C30", rough=0.85), v=10)
    # the siren: a post at his side with a button box at his hand and a red lamp on top
    hp = s.hand_point("R", (0.4, 0.8, -0.3), 0.0)
    post = Vector((hp.x, hp.y, 0)) + Vector((hp.x, hp.y, 0)).normalized() * 0.2
    steel = _mat("siren post steel", "#6A7074", rough=0.4, metal=0.7)
    K.cyl("siren post", (post.x, post.y, 0.62), 0.035, 1.24, steel, v=12)
    K.box("siren button box", (hp.x, hp.y, hp.z - 0.09), (0.12, 0.1, 0.12), _mat("siren box yellow", "#D9A21E", rough=0.45), bev=0.01)
    arm_ = K.box("siren box arm", tuple((Vector((hp.x, hp.y, hp.z - 0.09)) + Vector((post.x, post.y, hp.z - 0.09))) / 2), ((Vector((hp.x, hp.y, 0)) - post).length + 0.04, 0.03, 0.03), steel, bev=0.003); arm_.rotation_euler = (0, 0, math.atan2((post - Vector((hp.x, hp.y, 0))).y, (post - Vector((hp.x, hp.y, 0))).x))
    btn = K.cyl("siren button", (hp.x, hp.y, hp.z - 0.02), 0.03, 0.025, _mat("siren button red", "#B01A12", rough=0.35), v=16)
    lampm = _mat("siren lamp red", "#FF2A1A", rough=0.2, emit=0.0)
    lamp = K.sph("siren lamp", (post.x, post.y, 1.28), 0.07, lampm)
    bs = [n for n in lampm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    keys = [(0.0, 0.0), (0.3, 0.0)]
    tt = 0.32
    while tt < 1.0: keys += [(tt, 1.0), (tt + 0.04, 1.0), (tt + 0.05, 0.0), (tt + 0.09, 0.0)]; tt += 0.1
    for a, v in keys:
        bs.inputs["Emission Strength"].default_value = 8.0 * v; bs.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(a)))
    s.glow(Vector((post.x, post.y, 1.28)) - fh * 0.1, power=60.0, col=(1.0, 0.15, 0.1), keys=keys, r=0.1, name="siren lamp light")
    if "Emission Color" in bs.inputs: bs.inputs["Emission Color"].default_value = (1.0, 0.1, 0.05, 1)
    s.press(btn, [0.3], side="R", depth=0.012, back=1.0, lead=0.8)
    nm = ["rising sea", "shore", "ground", "pier", "tide staff", "fish shed", "rock", "old pier pile", "siren", "fx ", "pile wood"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", hi), (0.04, "face", "worried"), (0.2, "look", btn, 0.8), (0.24, "face", "determined"), (0.44, "look", Vector((st.x, st.y, -0.3)), 1.0),
           (0.56, "face", "alarmed"), (0.66, "look", Vector((sh.x, sh.y, BZ + 0.6)), 1.0), (0.84, "step", (-0.1, -0.12), 1.0)])
    s.happens("a grey evening on the Bering Sea shore: Data on a plank pier hits the storm siren and its red lamp flashes, while the sea climbs the banded tide staff past the red high-tide mark and rises up the whole front door of the fish shed on the beach below",
              [w["water"], lamp], 0.05, 0.9, moves=[w["water"]])
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """sunset on the flat tundra outside the village, dead flat to the horizon, pocked with thaw ponds. The survey
    stake beside Data sinks into the thawed mush, the ground swallowing it; then a sheet of sea races
    across the plain from the horizon, foaming at its edge, and runs over his feet in a burst of spray"""
    s = D.Shot(globals(), "flat_tundra_surge_sinking_ground")
    s.sky("sunset", sun_az=-150)
    s.hero(u=0.68, height=0.3, face_v=0.55, cam_h=0.75, yaw=-30)
    rt, fh, yc = basis(s)
    gz = lambda x, y: 0.03 * FX.fbm(x * 0.25, y * 0.25, 12)
    s.ground("meadow", area=(-60, 60, -6, 160), zfn=gz, step=0.5, tint="#8E7E58")
    tussocks(5000, (-20, 20, -4, 30), gz, avoid=lambda x, y: math.hypot(x, y) < 0.7, seed=43, tint="#A08A50", size=(0.08, 0.26))
    rp = random.Random(44)
    for k in range(9):
        q = s.at(rp.uniform(0.0, 1.0), rp.uniform(6.0, 30.0)); r_ = rp.uniform(0.6, 1.8)
        o = K.cyl(f"thaw pond {k}", (q.x, q.y, 0.012), r_, 0.01, _mat("thaw pond", "#3E4E52", rough=0.05), v=28); o.scale = (1.0, rp.uniform(0.4, 0.7), 1.0)
    # THE SEA: a sheet in the lens's own frame (its x along the frame, y away from the lens), its near edge racing in
    sea = FX.water(area=(-60, 60, 0, 160), z=0.0, col="#4E5A52", wave=0.8, rough=0.06, drift=(0.0, -1.2), name="surging sea")
    so = sea["water"]; so.rotation_euler = (0, 0, yc)
    froth = _mat("surge froth", "#E6E8E2", rough=0.55); rf = random.Random(45)
    for k in range(70):
        b = FX.block(f"surge froth {k}", (0, 0, 0), rf.uniform(0.05, 0.14), froth, rf, squash=0.4); _P(b, so)
        x_ = rf.uniform(-14, 14) * (1 if k < 50 else 0.3)
        if abs(x_) < 0.6: x_ = 0.6 * (1 if x_ >= 0 else -1) + x_
        b.location = (x_, rf.uniform(-0.15, 0.5), rf.uniform(-0.02, 0.04))
    ks = [(0.0, 34.0), (0.45, 30.0), (0.7, 6.0), (0.82, -0.4), (1.0, -3.0)]
    for tt, d in ks:
        p = fh * d; p.z = 0.06
        so.location = p; so.keyframe_insert("location", frame=D._F(s.T(tt)))
    caused(s, so)
    # the stake he drives, and the thawed mush that swallows it
    hp = s.hand_point("R", (0.55, 0.85, -0.3), 0.0); H = hp.z - 0.03
    stake = _E("survey stake", loc=(hp.x, hp.y, 0.0))
    LK.cyl("survey stake shaft", (0, 0, (H - 0.3) / 2), 0.02, H + 0.3, FX.ph_mat("wood_floor", scale=0.2, tint="#A88A5E", name="stake wood"), v=10, parent=stake)
    LK.box("survey stake flag", (0.07, 0, H - 0.1), (0.13, 0.005, 0.08), _mat("stake flag orange", "#E0601A", rough=0.5), bev=0.0, parent=stake)
    cap = _E("survey stake cap", parent=stake, loc=(0, 0, H))
    LK.cyl("survey stake cap plate", (0, 0, 0.0), 0.035, 0.02, _mat("stake cap steel", "#6A6E72", rough=0.4, metal=0.7), v=14, parent=cap)
    _key(stake, "location", [(0.0, Vector((hp.x, hp.y, 0.0))), (0.3, Vector((hp.x, hp.y, 0.0))), (0.62, Vector((hp.x, hp.y, -0.3)))], s)
    caused(s, stake, cap)
    mush = K.cyl("thawed mush", (hp.x, hp.y, 0.004), 0.2, 0.004, FX.ph_mat("brown_mud", scale=0.8, tint="#4A3A2A", name="wet thawed mush", bump=1.2), v=28)
    _key(mush, "scale", [(0.0, Vector((0.01, 0.01, 1))), (0.3, Vector((0.01, 0.01, 1))), (0.5, Vector((1, 1, 1)))], s)
    caused(s, mush)
    p32 = Vector((hp.x, hp.y, 0.1))
    sp = s.debris(Vector((0, 0, 0.05)) + fh * 0.6 - rt * 0.4, 70, 0.8, froth, speed=2.4, size=(0.012, 0.035), seed=46, up=1.9, spread=1.0, ground_z=0.05)
    sp += s.debris(Vector((0, 0, 0.05)) + fh * 1.2 + rt * 1.2, 40, 0.76, froth, speed=2.0, size=(0.012, 0.035), seed=47, up=1.6, spread=1.0, ground_z=0.05)
    hop(s, [(0.0, 0.0), (0.8, 0.0), (0.84, 0.1), (0.88, 0.11), (0.94, 0.0)])
    nm = ["surging sea", "surge froth", "meadow", "ground", "sedge", "thaw pond", "debris", "survey stake", "thawed mush", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.0, "step", (-0.12, -0.12), 0.9), (0.3, "look", cap, 1.0), (0.32, "face", "worried"),
           (0.72, "look", fh * 6, 1.0), (0.76, "face", "alarmed")])
    s.happens("sunset on dead-flat tundra pocked with thaw ponds: beside Data a survey stake sinks into the thawed mush, swallowed by the soft ground; then a sheet of sea races across the plain from the horizon, foaming at its edge, and runs over his feet in a burst of spray",
              [so, stake, mush] + sp, 0.05, 0.9, moves=[so, stake] + sp)
    return s.done()


def helicopter(name, loc, yaw, s, lift=(0.55, 1.0), up=3.2, drift=None):
    """a grey-green military helicopter on its skids: cabin with an open side door, glass nose, tail boom and fin,
    a four-blade main rotor and a tail rotor spinning the whole shot. It lifts off between lift[0] and lift[1]"""
    root = _E(name, loc=tuple(loc)); root.rotation_euler = (0, 0, yaw); root.scale = (1.35, 1.35, 1.35)
    olive = _mat("heli olive drab", "#4E5844", rough=0.5, metal=0.3); dark = _mat("heli dark", "#22261F", rough=0.5, metal=0.4)
    glass = _mat("heli glass", "#1E2A30", rough=0.05, metal=0.2)
    LK.sph(f"{name} cabin", (0, 0, 0.75), 0.6, olive, scale=(1.55, 0.95, 0.85), parent=root, seg=32, ring=16)
    LK.sph(f"{name} nose glass", (0.62, 0, 0.82), 0.42, glass, scale=(0.9, 0.85, 0.75), parent=root, seg=24, ring=12)
    LK.box(f"{name} door opening", (-0.05, -0.55, 0.72), (0.6, 0.06, 0.5), _mat("heli cabin dark", "#0E100E", rough=0.9), bev=0.02, parent=root)
    LK.capsule(f"{name} tail boom", (-0.7, 0, 0.95), (-2.6, 0, 1.15), 0.14, olive, parent=root, seg=16, rb=0.07)
    LK.box(f"{name} tail fin", (-2.6, 0, 1.45), (0.35, 0.05, 0.65), olive, bev=0.02, parent=root)
    for sd in (-1, 1):
        LK.capsule(f"{name} skid {sd}", (0.9, sd * 0.55, 0.05), (-0.8, sd * 0.55, 0.05), 0.035, dark, parent=root, seg=10)
        for x in (0.45, -0.45): LK.capsule(f"{name} strut {sd} {x}", (x, sd * 0.55, 0.05), (x, sd * 0.35, 0.4), 0.03, dark, parent=root, seg=8)
    LK.cyl(f"{name} mast", (0, 0, 1.45), 0.06, 0.25, dark, v=12, parent=root)
    rot = _E(f"{name} main rotor", parent=root, loc=(0, 0, 1.58))
    for k in range(4):
        b = LK.box(f"{name} main rotor blade {k}", (1.7 * math.cos(k * math.pi / 2), 1.7 * math.sin(k * math.pi / 2), 0), (3.3, 0.14, 0.025), dark, bev=0.005, parent=rot)
        b.rotation_euler = (0, 0, k * math.pi / 2)
    tr = _E(f"{name} tail rotor", parent=root, loc=(-2.62, 0.1, 1.5))
    for k in range(2):
        b = LK.box(f"{name} tail rotor blade {k}", (0, 0, 0), (0.06, 0.02, 0.6), dark, bev=0.003, parent=tr); b.rotation_euler = (0, k * math.pi / 2, 0)
    _lin_keys(rot, "rotation_euler", lambda x: Euler((0, 0, x * 26.0)), s)
    _lin_keys(tr, "rotation_euler", lambda x: Euler((0, x * 40.0, 0)), s)
    p0 = Vector(loc); drift = drift or Vector((0, 0, 0))
    for f in range(1, s.NF + 1, 2):
        x = (f - 1) / D.FPS / s.DUR; u = max(0.0, min(1.0, (x - lift[0]) / (lift[1] - lift[0])))
        root.location = p0 + Vector((0, 0, up * u * u)) + drift * (u ** 3); root.keyframe_insert("location", frame=f)
        root.rotation_euler = (0, -0.12 * u, yaw); root.keyframe_insert("rotation_euler", frame=f)
    return root, rot, tr


# ======================================================================================================= shot 5
def shot5():
    """a grey dawn on the village airstrip: gravel pad, the houses on posts far behind, a military helicopter turning
    its rotors. Beside Data a luggage cart already piled with the families' bags; he lifts one more suitcase onto it,
    then the helicopter lifts off in a blast of grit and climbs away over the empty village"""
    s = D.Shot(globals(), "evacuation_helicopter_pad")
    s.sky("dawn", sun_az=60)
    s.hero(u=0.7, height=0.3, face_v=0.55, cam_h=1.1, yaw=-26)
    rt, fh, yc = basis(s)
    gz = lambda x, y: 0.03 * FX.fbm(x * 0.4, y * 0.4, 14)
    s.ground("gravel", area=(-40, 40, -6, 120), zfn=gz, step=0.4, tint="#9A948A")
    tussocks(1500, (-24, 24, 10, 40), gz, seed=51, tint="#9A8C56", size=(0.08, 0.24))
    for k, (u, dp) in enumerate(((0.1, 22.0), (0.3, 25.0), (0.55, 21.0), (0.8, 24.0), (0.95, 20.0))):
        q = s.at(u, dp); q.z = 0.7
        stilt_house(f"village house {k}", q, yc + math.radians(180 + 9 * (k - 2)), 120 + k, 0.0)
    for k in range(6):
        q = s.at(0.05 + 0.18 * k, 9.0); q.z = 0
        K.box(f"pad edge light {k}", (q.x, q.y, 0.06), (0.1, 0.1, 0.12), _mat("pad light amber", "#D9921E", rough=0.4, emit=2.0), bev=0.01)
    s.glow(s.at(0.5, 9.0) + Vector((0, 0, 0.3)), power=20.0, col=(1.0, 0.6, 0.2), r=0.5, name="pad edge glow")
    hq = s.at(0.3, 5.4); hq.z = 0.0
    heli, rot, tr = helicopter("military helicopter", hq, yc + math.radians(165), s, lift=(0.55, 1.0), up=3.0, drift=-fh * 0.0 + rt * 0.0)
    caused(s, heli, rot, tr)
    dust = s.dust(hq + Vector((0, 0, 0.05)), 0.5, w=4.0, h=1.4, dur=2.5, col=(0.7, 0.66, 0.6), dens=1.4, seed=5)
    grit = s.debris(hq + Vector((0, 0, 0.05)) + fh * 0.0, 50, 0.52, FX.ph_mat("gravel_floor_02", scale=0.2, name="flying grit"), speed=2.6, size=(0.01, 0.03), seed=52, up=0.8, spread=1.6, ground_z=0.02)
    # the luggage cart at his side, piled with the families' bags, and the suitcase he lifts onto it
    land = s.hand_point("R", (0.2, 0.88, -0.4), 0.0); top = land.z - 0.185
    ob = Vector((land.x, land.y, 0)).normalized()
    cc = Vector((land.x, land.y, 0)) + ob * 0.19
    cart = _mat("cart steel", "#5A6064", rough=0.4, metal=0.7)
    deck = K.box("luggage cart deck", (cc.x, cc.y, top - 0.02), (0.42, 0.34, 0.03), FX.ph_mat("weathered_planks", scale=0.5, tint="#7A6450", name="cart planks"), bev=0.005); deck.rotation_euler = (0, 0, math.atan2(ob.y, ob.x))
    for sx in (-1, 1):
        for sy in (-1, 1):
            lp = cc + ob * (sx * 0.18) + Vector((-ob.y, ob.x, 0)) * (sy * 0.14)
            K.cyl(f"luggage cart leg {sx} {sy}", (lp.x, lp.y, (top - 0.035) / 2), 0.015, top - 0.035, cart, v=8)
    bags = [("#2E4A6E", (0.24, 0.16, 0.14)), ("#7A2E26", (0.2, 0.14, 0.12)), ("#3E5A3A", (0.18, 0.13, 0.1))]
    for k, (c_, sz) in enumerate(bags):
        q = cc + ob * 0.1 + Vector((-ob.y, ob.x, 0)) * (0.1 - 0.1 * k)
        K.box(f"family bag {k}", (q.x, q.y, top + sz[2] / 2 + (0.0 if k != 1 else 0.0)), sz, _mat(f"bag {c_}", c_, rough=0.7), bev=0.02)
    case = _E("suitcase")
    LK.box("suitcase body", (0, 0, -0.1), (0.22, 0.08, 0.16), _mat("suitcase yellow", "#C9A030", rough=0.55), bev=0.015, parent=case)
    LK.box("suitcase handle", (0, 0, -0.008), (0.07, 0.015, 0.025), _mat("suitcase handle", "#2A2420", rough=0.6), bev=0.004, parent=case)
    s.handle(case, [(0.0, (0.25, 0.8, -0.42)), (0.14, (0.25, 0.8, -0.3)), (0.34, land)], side="R", both=False, under=0.0, back=None, lead=0.5)
    nm = ["gravel", "ground", "sedge", "village house", "house post", "pad edge", "military helicopter", "dust", "debris", "flying grit", "luggage cart", "family bag", "suitcase", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", case), (0.04, "face", "sad"), (0.42, "look", heli, 1.0), (0.5, "face", "worried"), (0.62, "look", hq + Vector((0, 0, 2.2)), 1.2), (0.7, "sad", None, 1.4)])
    s.happens("a grey dawn on the village airstrip: beside Data a luggage cart piled with the families' bags; he lifts one more suitcase onto it, then the military helicopter on the gravel pad lifts off in a blast of grit and climbs away over the empty village",
              [heli, case] + grit, 0.05, 0.9, moves=[heli, case] + grit)
    return s.done()

SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
