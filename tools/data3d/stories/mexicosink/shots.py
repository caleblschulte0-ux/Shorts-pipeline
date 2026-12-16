"""Mexico City is sinking (NASA JPL, NISAR, April 2026: parts of the city drop more than half an inch a month; the Angel
of Independence, built in 1910, has had fourteen steps added to its base; groundwater pumped out of the old lakebed clay
makes it compact). Five built places, a planned size and move each, and Data does the work in every one: the Angel's
column, where he tamps a new bottom step into place and the whole monument heaves up out of the street again, leaving
his step a step short (medium-wide, crane up to the angel); a subway line, where he throws the signal lever to stop a
train as the ground sags under the track and the rails bend (medium, push); a street, where he pulls a core out of the
pavement and it comes up dripping grey lake clay with a fish skeleton in it (close, push); a cutaway under the city,
where he presses the pump button and the water drains out of the clay, the clay shrinks and the block of houses on it
sinks while his pad on its deep pile stays (medium, crane); a rooftop over the city, where he turns the radar on and
block after block below drops a curb's height and glows red (wide, orbit)."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
STONE = "#DCD6CB"


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def _keyloc(s, o, keys):
    for t, v in keys:
        o.location = v; o.keyframe_insert("location", frame=D._F(s.T(t)))


def caused(s, *objs):
    flat = []
    for o in objs:
        if isinstance(o, dict): flat += [x for v in o.values() for x in (v if isinstance(v, (list, tuple)) else [v]) if hasattr(x, "name")]
        elif isinstance(o, (list, tuple)): flat += [x for x in o if hasattr(x, "name")]
        elif hasattr(o, "name"): flat.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in flat}


def hang(parent, parts):
    """hang parts built in world place on a parent, keeping where they are"""
    bpy.context.view_layer.update()
    for o in parts:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted(); o.matrix_world = mw


def hand_lever(s, name, keys, body_name, body_mat, knob_mat, out=0.06, drop=0.16, body_w=(0.16, 0.16)):
    """a handle his hand holds from the first frame (no reach from rest): a body standing under the grip, a rod from
    the body's top to the grip that rides with his hand. keys: [(t, Vector grip point)]"""
    g0 = keys[0][1]
    ob = Vector((g0.x, g0.y, 0)); ob.normalize()
    pc = Vector((g0.x, g0.y, 0)) + ob * out
    top = g0.z - drop
    body = K.box(body_name, (pc.x, pc.y, top / 2), (body_w[0], body_w[1], top), body_mat, bev=0.015)
    lev = _E(name, loc=tuple(g0))
    a = Vector((pc.x, pc.y, top)); d = g0 - a
    rod = K.cyl(f"{name} rod", tuple((g0 + a) / 2), 0.012, d.length, _mat("lever steel", "#8A9096", rough=0.3, metal=0.8), v=10)
    rod.rotation_mode = 'QUATERNION'; rod.rotation_quaternion = d.to_track_quat('Z', 'Y')
    knob = K.sph(f"{name} knob", tuple(g0 + Vector((0, 0, 0.03))), 0.03, knob_mat, seg=12, ring=8)
    hang(lev, [rod, knob])
    s.handle(lev, keys, side="R", back=None, both=False, under=0.0, lead=0.9)
    return lev, body, pc


def pave(name, area, aid="concrete_floor_02", tint=None, scale=1.2, z=0.0):
    m = FX.ph_mat(aid, scale=scale, tint=tint, name=f"{name} {aid}", bump=1.0)
    o = FX.grid(name, area[0], area[1], area[2], area[3], lambda x, y: 0.0, m, step=max(0.5, (area[1] - area[0]) / 60))
    o.location.z = z
    return o


def clay_mat():
    return FX.ph_mat("brown_mud", scale=0.8, tint="#B3A796", name="lake clay", bump=1.4)


def city(s, y0, y1, x0, x1, z=0.0, seed=0, gap=0.35, name="block"):
    """rows of houses in Mexico City's colours"""
    rnd = random.Random(seed); out = []; y = y0; k = 0
    walls = ["#E7C9A0", "#D98C6A", "#F1E3C8", "#B8C9D6", "#E3B04B", "#C96F5A", "#EDE6DA"]
    while y < y1:
        x = x0
        while x < x1:
            w = rnd.uniform(1.4, 2.4)
            hs = FX.house(name=f"{name} {k}", loc=(x + w / 2, y, z), yaw=0.0, w=w, d=rnd.uniform(1.6, 2.4), h=rnd.uniform(1.2, 2.8),
                          wall=walls[rnd.randrange(len(walls))], roof=None, seed=seed * 100 + k, storeys=rnd.choice([1, 2, 2, 3]), pitch=0.0)
            out.append(hs); x += w + gap; k += 1
        y += 3.0
    return out


# ============================================================ 1: the Angel's new step
def shot1():
    """FEELING: wonder. TECHNIQUE: MEDIUM-WIDE (Data about 0.2), a crane up to the angel. Blocking: Data at frame left on
    the paved roundabout at the foot of the Angel of Independence: its stone stairs climb to a tall column, the golden
    angel on top. Performance: he tamps a new stone step into place under the stairs with a long tamper, three blows,
    dust each time; then the whole monument heaves up out of the street again, leaving a gap under his new step; he looks
    at it, then up the column to the angel as the lens rises."""
    s = D.Shot(globals(), "angel_monument_new_steps")
    s.sky("day", sun_az=-40, strength=1.1)
    s.hero(u=0.26, height=0.16, face_v=0.3, cam_h=0.4, yaw=12)
    pave("plaza", (-40, 40, -8, 60), aid="concrete_floor_02", tint="#C9C2B6", scale=1.6)
    m = s.at(0.62, 19.0); m.z = 0.0
    mon = _E("monument", loc=(m.x, m.y, 0.0)); parts = []
    sm = FX.ph_mat("concrete_wall_008", scale=1.0, tint=STONE, name="monument stone", bump=0.8)
    W = 7.0; H = 0.16
    for k in range(14):                                  # the fourteen steps the street has fallen away from
        w = W - 0.3 * k
        parts.append(K.box("angel step", (m.x, m.y, H * k + H / 2), (w, w, H), sm, bev=0.01))
    top = H * 14
    parts.append(K.box("angel pedestal", (m.x, m.y, top + 0.8), (2.2, 2.2, 1.6), sm, bev=0.04))
    parts.append(K.cyl("angel column", (m.x, m.y, top + 1.6 + 1.6), 0.5, 3.2, sm, v=40))
    gold = _mat("angel gold", "#D4A93A", rough=0.3, metal=1.0)
    parts.append(K.cyl("column gold ring", (m.x, m.y, top + 1.6 + 2.0), 0.56, 0.3, gold, v=40))
    parts.append(K.cyl("column capital", (m.x, m.y, top + 1.6 + 3.3), 0.72, 0.45, sm, v=40))
    ang = s.real("angel", at=(m.x, m.y, top + 1.6 + 3.52), yaw=180, height=2.4, name="golden angel")
    for a in [ang] + list(ang.children_recursive):      # the Angel is gilded: the scan's own paint reads as a grey statue
        if a.type == "MESH":
            a.data.materials.clear(); a.data.materials.append(gold)
    hang(mon, parts + [ang])
    lift = 0.48                                          # the street drops one more step's height: the monument rises out of it
    _keyloc(s, mon, [(0.0, (m.x, m.y, 0.0)), (0.5, (m.x, m.y, 0.0)), (0.62, (m.x, m.y, lift)), (1.0, (m.x, m.y, lift))])
    caused(s, mon)
    s.act([(0.02, "turn", 40, 1.0)])
    TA = 0.18
    hits = [s.hand_point("R", (0.65, 0.9, -0.45), 0.24), s.hand_point("R", (0.65, 0.9, -0.42), 0.34), s.hand_point("R", (0.65, 0.9, -0.45), 0.44)]
    L = 0.3                                              # the tamper's shaft: his hand on top, the iron foot on the step
    foot = hits[0] - Vector((0, 0, L))
    od = Vector((foot.x, foot.y, 0)).normalized(); nc = foot + od * 0.22
    HN = 0.1                                             # the new bottom step, thinner than the old ones
    ns = K.box("new step", (nc.x, nc.y, HN / 2 - 0.004), (0.55, 0.34, HN), sm, bev=0.01)
    ns.rotation_euler = (0, 0, math.atan2(nc.y - m.y, nc.x - m.x) + math.pi / 2)
    _keyloc(s, ns, [(0.0, (nc.x, nc.y, HN / 2 + 0.02)), (0.24, (nc.x, nc.y, HN / 2 + 0.013)), (0.34, (nc.x, nc.y, HN / 2 + 0.006)), (0.44, (nc.x, nc.y, HN / 2 - 0.004)), (1.0, (nc.x, nc.y, HN / 2 - 0.004))])
    caused(s, ns)
    tm = _E("tamper")
    K.cyl("tamper shaft", (0, 0, -L / 2), 0.02, L, _mat("tamper wood", "#9A6B3E", rough=0.6), v=10, parent=tm)
    K.box("tamper foot", (0, 0, -L), (0.16, 0.16, 0.04), _mat("tamper iron", "#3A3D40", rough=0.4, metal=0.8), bev=0.004, parent=tm)
    up = [h + Vector((0, 0, 0.14)) for h in hits]
    s.handle(tm, [(0.0, s.hand_point("R", (0.5, 0.9, -0.45), 0.0)), (TA, up[0]), (0.24, hits[0]), (0.29, up[1]), (0.34, hits[1]), (0.39, up[2]), (0.44, hits[2]),
                  (0.5, up[2]), (1.0, up[2])], side="R", back=None, both=False, under=0.0, lead=0.6)
    for k, t in enumerate((0.24, 0.34, 0.44)):
        s.dust(foot + Vector((0, 0, 0.02)), t, w=0.4, h=0.25, dur=0.9, col=(0.82, 0.8, 0.76), dens=1.6, seed=1.0 + k)
    s.dust(Vector((m.x, m.y, 0.05)), 0.52, w=W + 0.6, h=0.5, dur=1.4, col=(0.8, 0.78, 0.74), dens=1.4, seed=7.0)
    s.shake(0.52, amp=0.02, dur=0.5)
    rnd = random.Random(2)
    for k in range(6):                                   # the roundabout's palms and lamps
        a = 2 * math.pi * k / 6 + 0.4; r = 9.5
        if m.y + r * math.sin(a) < m.y - 4.0: continue        # never a palm between the lens and the Angel
        s.real("palm", at=(m.x + r * math.cos(a), m.y + r * math.sin(a), 0.0), yaw=rnd.uniform(0, 360), name=f"plaza palm {k}")
    for k, (u, d, yw) in enumerate(((0.12, 16.0, 75), (0.9, 14.0, 250), (0.2, 13.0, 100), (0.95, 8.5, 260), (0.35, 9.5, 80))):   # the roundabout's traffic
        c = s.at(u, d); s.real("car", at=(c.x, c.y, 0.0), yaw=yw, name=f"roundabout car {k}")
    for k in range(4):
        s.model("street_lamp_01", at=(m.x - 6.0 + 4.0 * k, m.y + 5.5, 0.0), yaw=180, name=f"plaza lamp {k}")
    s.act([(0.04, "look", ns, 0.7), (0.05, "face", "determined"), (0.52, "face", "surprised", 0.6), (0.56, "look", Vector((m.x, m.y, 0.3)), 0.7),
           (0.7, "look", Vector((m.x, m.y, 6.0)), 0.9), (0.86, "look", "lens", 1.0), (0.88, "face", "wry")])
    s.touch = ("angel step:angel step", "angel step:plaza", "angel pedestal:angel step", "angel column:angel pedestal", "column gold ring:angel column",
               "column capital:angel column", "golden angel:column capital", "new step:plaza", "new step:angel step", "tamper foot:new step", "tamper shaft:tamper foot",
               "dust:plaza", "dust:angel step", "dust:new step", "plaza palm:plaza", "plaza lamp:plaza", "roundabout car:plaza")
    s.happens("at the foot of the Angel of Independence he tamps a new stone step into place under its stairs, three blows; then the whole monument heaves up out of the street again and leaves a gap under his new step",
              [tm, ns, mon], 0.15, 0.7, moves=[tm])
    s.orbit(0.5, 1.0, -10)
    return s.done()


# ============================================================ 2: the subway track bends
def shot2():
    """FEELING: danger (the cold open). TECHNIQUE: MEDIUM (about 0.3), a push to the train. Blocking: Data at frame left
    by a signal lever beside a surface subway line that runs across the frame behind him, an orange-and-white train on
    it. Performance: as the train rolls in, the ground under the middle of the track sags: the rails bend down into a
    dip and the train's nose drops into it; he hauls the signal lever down to stop it, then looks under the track: nothing
    is pushing on it."""
    s = D.Shot(globals(), "subway_track_bending")
    s.sky("afternoon", sun_az=-70, strength=1.1)
    s.hero(u=0.2, height=0.22, face_v=0.3, cam_h=1.4, yaw=10)
    pave("street", (-30, 30, -8, 40), aid="worn_asphalt", tint="#8D8A86", scale=1.4)
    Y = 3.2                                              # the track, across the frame behind him
    sag = lambda x, k: -k * math.exp(-((x - 0.7) ** 2) / 2.0)
    bed = FX.ph_mat("concrete_floor_02", scale=0.6, tint="#6F6A64", name="track ballast", bump=0.3)
    ballast = FX.grid("track ballast", -14, 14, Y - 1.45, Y + 1.45, lambda x, y: (0.6 + sag(x, 0.6)) * min(1.0, max(0.0, 1.6 - abs(y - Y) / 0.9)), bed, step=0.12)
    rail = _mat("rail steel", "#E4E2DC", rough=0.2, metal=1.0)
    ties = []; rails = []
    N = 56
    for i in range(N):                                   # rails in short pieces, each keyed down the sag
        x = -14 + 28 * (i + 0.5) / N
        for side in (-0.28, 0.28):
            o = K.box("rail", (x, Y + side, 0.78), (28 / N + 0.01, 0.09, 0.12), rail, bev=0.0); rails.append((o, x))
        if i % 2 == 0:
            t = K.box("track tie", (x, Y, 0.65), (0.18, 1.0, 0.12), _mat("tie wood", "#4A3A2C", rough=0.8), bev=0.008); ties.append((t, x))
    T0, T1 = 0.3, 0.62
    for o, x in rails + ties:
        z0 = o.location.z
        _keyloc(s, o, [(0.0, (x, o.location.y, z0)), (T0, (x, o.location.y, z0)), (T1, (x, o.location.y, z0 + sag(x, 0.55))), (1.0, (x, o.location.y, z0 + sag(x, 0.58)))])
    caused(s, [o for o, _ in rails + ties])
    tr = s.real("subway", at=(11.0, Y, 0.83), yaw=0, height=1.95, name="subway train")
    xs = [(0.0, 11.0), (0.25, 6.0), (0.5, 3.4), (0.62, 2.8)]
    keys = []
    for t, x in xs:
        dz = sag(x - 3.0, 0.55) if t >= T0 else 0.0
        keys.append((t, (x, Y, 0.83 + dz * 0.5), (0, (-6 if t >= 0.55 else 0), 0)))
    keys.append((1.0, (2.8, Y, 0.66), (0, -6, 0)))
    s.move(tr, keys, by="water")
    caused(s, tr)
    s.act([(0.02, "turn", 30, 1.0)])
    f0 = s.hand_point("R", (0.7, 0.95, 0.2), 0.3); fa = s.hand_point("R", (0.6, 1.0, 0.35), 0.3); fb = s.hand_point("R", (0.75, 0.85, 0.3), 0.3)
    lev = _E("signal flag")                               # a railwayman's red flag, waved at the train to stop it (built at the origin: the kit places parts in world terms)
    K.cyl("flag stick", (0, 0, 0.16), 0.012, 0.3, _mat("flag stick wood", "#8A6A44", rough=0.6), v=8, parent=lev)
    K.box("flag cloth", (0.11, 0, 0.24), (0.2, 0.012, 0.14), _mat("flag red", "#D62A1E", rough=0.7), bev=0.0, parent=lev)
    s.handle(lev, [(0.0, f0), (0.3, f0), (0.38, fa), (0.46, fb), (0.54, fa), (0.62, fb), (0.7, fa), (1.0, fa)], side="R", back=None, both=False, under=0.0, lead=0.9)
    s.dust(Vector((0.7, Y, 0.05)), T0 + 0.05, w=2.4, h=0.5, dur=1.6, col=(0.6, 0.58, 0.55), dens=1.4, seed=2.0)
    s.shake(0.6, amp=0.02, dur=0.5)
    for k in range(5):
        s.model("street_lamp_01", at=(-8.0 + 4.5 * k, Y + 2.0, 0.0), yaw=180, name=f"track lamp {k}")
    city(s, Y + 4.0, Y + 11.0, -16, 16, seed=3, name="track house")
    s.act([(0.04, "look", tr, 0.8), (0.05, "face", "worried"), (0.4, "look", Vector((0.7, Y, 0.0)), 0.6), (0.42, "face", "alarmed", 0.6),
           (0.68, "look", Vector((0.7, Y, -0.2)), 0.7), (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    s.touch = ("rail:track tie", "rail:rail", "track tie:track ballast", "track tie:track tie", "rail:track ballast", "track dip:track ballast", "track dip:street",
               "track tie:track dip", "rail:track dip", "subway train:rail", "subway train:track tie", "subway train:track ballast", "subway train:track dip", "track ballast:street",
               "flag cloth:flag stick", "dust:track ballast", "dust:street", "dust:rail", "dust:track tie",
               "track lamp:street", "track house:street", "track house:track house")
    s.happens("as a subway train rolls in behind him the ground under the middle of the track sags: the rails bend down into a dip and the train's nose drops into it; he waves a red flag at it to stop it",
              [lev, tr] + [o for o, _ in rails[:4]], 0.12, 0.7, moves=[lev, tr])
    s.orbit(0.35, 1.0, 9)
    _r = s.done()
    return _r


# ============================================================ 3: the core of lake clay
def shot3():
    """FEELING: curiosity. TECHNIQUE: CLOSE (about 0.48), a push in. Blocking: Data close at frame left in a cracked street,
    a round hole cut in the asphalt by his feet with a core drill beside it. Performance: he pulls a core of clay up out
    of the hole: it is packed with wet grey clay, dripping, and a little fish skeleton lies in the clay; he holds it up,
    stares at the fish, then at us."""
    s = D.Shot(globals(), "street_core_sample_lake_clay")
    s.sky("day", sun_az=30, strength=1.1)
    s.hero(u=0.3, height=0.48, face_v=0.4, cam_h=0.6, yaw=16)
    pave("cracked street", (-20, 20, -6, 30), aid="road_damaged", tint="#B5AFA6", scale=1.2)
    city(s, 4.5, 10.0, -9, 9, seed=5, name="street house")
    s.act([(0.02, "turn", 40, 1.0)])
    TA = 0.16
    lo = s.hand_point("R", (0.7, 0.75, -0.48), TA); hi = s.hand_point("R", (0.65, 1.0, 0.24), 0.6)
    hole = K.cyl("core hole", (lo.x, lo.y, 0.004), 0.12, 0.01, _mat("hole dark", "#141210", rough=0.9), v=24)
    tube = _E("core tube")
    LT = 0.34; RT = 0.09
    cm = clay_mat()
    K.cyl("core clay", (0, 0, -LT / 2), RT, LT, cm, v=28, parent=tube)
    band = _mat("clay band dark", "#4F4A43", rough=0.3)
    for j, z in enumerate((-0.08, -0.19, -0.29)):          # darker wet layers of the old lakebed
        K.cyl("clay band", (0, 0, z), RT + 0.002, 0.025 + 0.01 * j, band, v=28, parent=tube)
    K.cyl("core cap", (0, 0, 0.0), RT + 0.004, 0.03, _mat("core cap", "#C0392B", rough=0.4), v=28, parent=tube)
    bone = _mat("fish bone", "#F4EEDC", rough=0.45)
    FY = -RT - 0.002
    K.cyl("fish spine", (0, FY, -0.17), 0.006, 0.2, bone, v=6, parent=tube)
    for j in range(7):
        K.cyl("fish rib", (0.0, FY, -0.1 - 0.022 * j), 0.0035, 0.11 - 0.008 * j, bone, rot=(0, RAD(90), 0), v=6, parent=tube)
    K.sph("fish skull", (0, FY, -0.06), 0.028, bone, scale=(1.0, 0.45, 1.4), seg=10, ring=6, parent=tube)
    K.cyl("fish tail", (0, FY, -0.28), 0.03, 0.004, bone, rot=(RAD(90), 0, 0), v=3, parent=tube)
    start = lo + Vector((0, 0, -0.06))
    s.handle(tube, [(0.0, start), (TA, start), (0.36, lo + Vector((0, 0, 0.1))), (0.6, hi), (1.0, hi)], side="R", back=None, both=False, under=0.0, lead=0.8)
    drips = []
    rd = random.Random(4); dm = _mat("clay water drip", "#8C8578", rough=0.1)
    for k in range(10):                                  # wet clay drips off the bottom of the tube as it comes up
        t0 = 0.45 + 0.05 * k
        o = K.sph("clay drip", (0, 0, 0), 0.012, dm, seg=8, ring=6)
        s.sc.frame_set(D._F(s.T(t0))); bpy.context.view_layer.update()
        p0 = tube.matrix_world.translation + Vector((rd.uniform(-0.03, 0.03), rd.uniform(-0.03, 0.03), -LT))
        _keyloc(s, o, [(0.0, tuple(p0)), (t0, tuple(p0)), (min(1.0, t0 + 0.06), (p0.x, p0.y, 0.01)), (1.0, (p0.x, p0.y, 0.01))])
        s.appear(o, t0); drips.append(o)
    caused(s, drips)
    s.real("drill_rig", at=(lo.x + 1.1, lo.y + 1.6, 0.0), yaw=200, height=1.5, name="core drill rig")
    rc = random.Random(9)
    for k in range(5):                                   # the cores already pulled, lying on the road
        K.cyl("old core", (lo.x - 0.5 + 0.12 * k, lo.y + 0.55 + rc.uniform(-0.05, 0.05), 0.036), 0.034, 0.3, cm, rot=(0, RAD(90), RAD(rc.uniform(-20, 20))), v=16)
    K.box("cone base", (lo.x + 0.9, lo.y - 0.2, 0.01), (0.2, 0.2, 0.02), _mat("cone orange", "#E8641E", rough=0.5), bev=0.0)
    K.cyl("traffic cone", (lo.x + 0.9, lo.y - 0.2, 0.15), 0.06, 0.26, _mat("cone orange", "#E8641E"), v=16)
    s.act([(0.04, "look", hole, 0.7), (0.05, "face", "determined"), (0.55, "look", tube, 0.6), (0.62, "face", "surprised", 0.7),
           (0.84, "look", "lens", 1.0), (0.86, "face", "wry")])
    s.touch = ("core hole:cracked street", "clay band:core clay", "core cap:clay band", "fish tail:core clay", "fish tail:fish spine", "fish tail:clay band", "fish spine:clay band", "fish rib:clay band", "fish skull:clay band", "clay band:core hole", "clay band:cracked street", "clay drip:clay band", "core cap:core clay", "fish spine:core clay", "fish rib:core clay",
               "fish skull:core clay", "fish rib:fish spine", "fish skull:fish spine", "fish rib:fish rib",
               "core clay:core hole", "core clay:cracked street", "clay drip:cracked street", "clay drip:core clay",
               "core drill rig:cracked street", "street house:cracked street", "street house:street house", "old core:cracked street", "old core:old core",
               "cone base:cracked street", "traffic cone:cone base")
    s.happens("in a cracked street he pulls a core of clay up out of a hole in the pavement: it comes up packed with wet grey lake clay, dripping, with a little fish skeleton lying in it",
              [tube] + drips, 0.15, 0.7, moves=[tube])
    s.push(0.3, 1.0, Vector((hi.x, hi.y, hi.z - 0.15)), k=0.15)
    return s.done()


# ============================================================ 4: the clay squeezed out, cut away
def shot4():
    """FEELING: dread. TECHNIQUE: MEDIUM (about 0.3), a crane down into the cut. Blocking: Data on a concrete pad at frame
    left that stands on a deep pile; frame right a block of houses on the street; the near side of the world is cut away:
    under the street a thick layer of wet grey clay full of water, a well pipe down through it to a pump at his pad.
    Performance: he hits the pump's big button; water drains out of the clay down the pipe, the clay layer shrinks, and
    the street and its houses sink a whole storey's height past his pad; he looks down the gap, then at us."""
    s = D.Shot(globals(), "lakebed_well_cutaway_squeeze")
    s.sky("overcast", sun_az=40, strength=0.9)
    s.hero(u=0.2, height=0.3, face_v=0.72, cam_h=0.3, yaw=-8)
    Y0 = -0.5; CL = 1.3; DROP = 0.45
    pad = K.box("pile pad", (-1.2, Y0 + 4.0, -0.03), (4.0, 8.0, 0.06), FX.ph_mat("concrete_floor_02", scale=1.2, tint="#B8B4AC", name="pad concrete", bump=0.8), bev=0.02)
    K.cyl("deep pile", (-0.6, Y0 + 0.35, -0.06 - (CL + 1.0) / 2), 0.16, CL + 1.0, _mat("pile concrete", "#9E9A92", rough=0.7), v=20)
    blk = _E("sinking block")
    st = []
    st.append(K.box("street slab", (11.0, Y0 + 4.0, -0.03), (20.0, 8.0, 0.06), FX.ph_mat("worn_asphalt", scale=1.2, tint="#8D8A86", name="street asphalt", bump=0.8), bev=0.02))
    hs = city(s, Y0 + 1.6, Y0 + 7.0, 1.6, 16.0, seed=7, gap=0.2, name="block house")
    hang(blk, st + [h["root"] for h in hs])
    clay = K.box("lake clay layer", (8.0, Y0 + 4.0, -0.06 - CL / 2), (22.0, 8.0, CL), _mat("lake clay cut", "#8C7B66", rough=0.9), bev=0.0)
    s.glow(Vector((3.0, Y0 - 2.8, -0.6)), power=600.0, col=(1.0, 0.97, 0.92), r=1.5, keys=[(0.0, 1.0), (1.0, 1.0)], name="cut fill")
    K.box("deep sand", (8.0, Y0 + 4.0, -0.06 - CL - 0.6), (22.0, 8.0, 1.2), FX.ph_mat("sand_01", scale=0.8, tint="#A08C6A", name="deep sand", bump=1.0), bev=0.0)
    T0, T1 = 0.32, 0.8
    # the clay under the block shrinks from the top; under his pad the pile holds him where he is
    clay.location.z = -0.06 - CL / 2
    top0 = -0.06
    sq = (CL - DROP) / CL
    _keyscale(s, clay, [(0.0, (1, 1, 1)), (T0, (1, 1, 1)), (T1, (1, 1, sq)), (1.0, (1, 1, sq))])
    _keyloc(s, clay, [(0.0, (8.0, Y0 + 4.0, -0.06 - CL / 2)), (T0, (8.0, Y0 + 4.0, -0.06 - CL / 2)), (T1, (8.0, Y0 + 4.0, -0.06 - CL + CL * sq / 2)), (1.0, (8.0, Y0 + 4.0, -0.06 - CL + CL * sq / 2))])
    _keyloc(s, blk, [(0.0, (0, 0, 0)), (T0, (0, 0, 0)), (T1, (0, 0, -DROP)), (1.0, (0, 0, -DROP))])
    caused(s, clay, blk)
    wm = _mat("clay water", "#3FA6E8", rough=0.05, emit=1.5)
    rw = random.Random(5); pockets = []
    for k in range(26):                                  # water held in the clay, on the cut face
        p = (rw.uniform(-0.8, 3.0), Y0 - 0.005, rw.uniform(-0.06 - CL + 0.15, -0.45))
        o = K.sph("clay water", p, rw.uniform(0.08, 0.16), wm, scale=(1.6, 0.2, 0.8), seg=12, ring=8)
        t0 = T0 + (T1 - T0) * rw.uniform(0.0, 0.6)
        z1 = p[2] - DROP * (p[2] - (-0.06 - CL)) / CL * -1.0
        _keyscale(s, o, [(0.0, (1.6, 0.2, 0.8)), (t0, (1.6, 0.2, 0.8)), (t0 + 0.15, (0.08, 0.01, 0.04)), (1.0, (0.08, 0.01, 0.04))])
        pockets.append(o)
    caused(s, pockets)
    pipe_x = 0.9
    K.cyl("well pipe", (pipe_x, Y0 + 0.12, -0.06 - (CL + 1.2) / 2), 0.05, CL + 1.2, _mat("pipe steel", "#7A8088", rough=0.35, metal=0.8), v=16)
    s.act([(0.02, "turn", 18, 0.9)])
    g0 = s.hand_point("R", (0.6, 0.7, -0.22), 0.3); dn = g0 - Vector((0, 0, 0.09))
    pk = [(0.0, g0), (0.3, g0)]
    for k in range(4): pk += [(0.36 + 0.12 * k, dn), (0.42 + 0.12 * k, g0)]
    pk += [(1.0, g0)]
    btn, _pb, pc = hand_lever(s, "pump handle", pk, "pump body", _mat("pump blue", "#2C5D8A", rough=0.45, metal=0.3), _mat("button red", "#C8281E", rough=0.35), drop=0.3)
    K.cyl("pump outlet", (pc.x, pc.y + 0.12, 0.25), 0.03, 0.18, _mat("pipe steel", "#7A8088", rough=0.35, metal=0.8), rot=(RAD(90), 0, 0), v=12)
    flow = []
    fm = _mat("pumped water", "#5FA3C8", rough=0.05)
    for k in range(14):                                  # the clay's water pouring out of the pump's spout
        t0 = 0.33 + 0.035 * k; o = K.sph("pumped water", (pc.x, pc.y + 0.22, 0.25), 0.025, fm, seg=8, ring=6)
        _keyloc(s, o, [(0.0, (pc.x, pc.y + 0.22, 0.25)), (t0, (pc.x, pc.y + 0.22, 0.25)), (min(1.0, t0 + 0.06), (pc.x, pc.y + 0.4, 0.02)), (1.0, (pc.x, pc.y + 0.4, 0.02))])
        s.appear(o, t0); flow.append(o)
    caused(s, flow)
    pool = K.cyl("pump puddle", (pc.x, pc.y + 0.42, 0.003), 0.22, 0.006, fm, v=24)
    _keyscale(s, pool, [(0.0, (0.02, 0.02, 1)), (0.35, (0.02, 0.02, 1)), (0.9, (1, 1, 1)), (1.0, (1, 1, 1))])
    caused(s, pool)
    s.dust(Vector((1.4, Y0 + 2.0, 0.0)), 0.55, w=1.5, h=0.6, dur=1.6, col=(0.7, 0.68, 0.64), dens=1.3, seed=4.0)
    s.shake(0.5, amp=0.015, dur=0.6)
    s.act([(0.04, "look", btn, 0.7), (0.05, "face", "determined"), (0.38, "look", Vector((4.0, Y0 + 2.5, 0.6)), 0.8), (0.46, "face", "surprised", 0.6),
           (0.62, "look", Vector((1.4, Y0 + 1.0, -0.4)), 0.8), (0.84, "look", "lens", 1.0), (0.86, "face", "worried")])
    s.touch = ("pile pad:deep pile", "deep pile:lake clay layer", "deep pile:deep sand", "pile pad:lake clay layer", "street slab:lake clay layer", "lake clay layer:deep sand",
               "block house:street slab", "block house:block house", "clay water:lake clay layer", "clay water:clay water", "well pipe:lake clay layer", "well pipe:deep sand", "well pipe:pile pad",
               "well pipe:street slab", "pump body:pile pad", "pump handle rod:pump body", "pump handle knob:pump handle rod", "pump outlet:pump body", "pumped water:pump outlet", "pumped water:pile pad", "pumped water:pumped water",
               "pump puddle:pile pad", "pumped water:pump puddle", "dust:street slab", "dust:pile pad", "street slab:pile pad", "block house:pile pad", "clay water:deep sand", "clay water:well pipe")
    s.happens("on a concrete pad on a deep pile he hits the pump's button; the water drains out of the wet clay under the street and gushes from the pump, the clay shrinks, and the street and its houses sink a storey past his pad",
              [btn, blk, clay] + pockets[:6], 0.15, 0.85, moves=[blk])
    s.orbit(0.1, 1.0, -6)
    return s.done()


# ============================================================ 5: the radar on the roof
def shot5():
    """FEELING: unease (the question). TECHNIQUE: WIDE (about 0.14), a slow orbit. Blocking: Data small at frame left on a
    flat rooftop by a radar dish, the city spread out below to the mountains. Performance: he hits the radar's switch; its
    dish swings round, and block after block of the city below drops a curb's height and is painted red as it goes; the
    satellite slides across the sky overhead; he turns to us."""
    s = D.Shot(globals(), "rooftop_radar_over_sinking_blocks")
    s.sky("dusk", sun_az=-110, strength=0.9)
    s.hero(u=0.3, height=0.14, face_v=0.3, cam_h=1.1, yaw=-8)
    pave("rooftop", (-6, 6, -6, 1.9), aid="concrete_floor_worn_001", tint="#C0634A", scale=1.0)
    K.box("roof parapet", (0.0, 1.95, 0.12), (12.0, 0.15, 0.24), _mat("parapet plaster", "#E3D3B8", rough=0.8), bev=0.01)
    ZC = -3.5
    tk = _mat("water tank black", "#1E1F21", rough=0.55)
    for k, (x, y) in enumerate(((1.9, 1.4), (2.9, 1.5))):   # the black water tanks on every Mexico City roof
        K.cyl("roof tank", (x, y, 0.45), 0.42, 0.9, tk, v=28); K.cyl("roof tank lid", (x, y, 0.93), 0.2, 0.06, tk, v=20)
    pave("city floor", (-80, 80, 2.1, 120), aid="worn_asphalt", tint="#7E7A74", scale=3.0, z=ZC)
    blocks = city(s, 4.5, 40.0, -30, 30, z=ZC, seed=11, gap=0.6, name="city house")
    red = _mat("radar red", "#E0402A", rough=0.6, emit=3.0)
    rr = random.Random(12); sunk = []
    s.sc.frame_set(D._F(s.T(0.0))); bpy.context.view_layer.update()
    for hsd in blocks:
        r = hsd["root"]; x, y = r.location.x, r.location.y
        if abs(x - 4.0) < 14 and rr.random() < 0.55:
            t0 = 0.3 + 0.5 * (math.hypot(x - 4.0, y - 20.0) / 26.0)
            _keyloc(s, r, [(0.0, tuple(r.location)), (t0, tuple(r.location)), (t0 + 0.08, (x, y, ZC - 0.5)), (1.0, (x, y, ZC - 0.5))])
            mk = K.box("radar paint", (x, y - 1.3, ZC + 0.01), (2.6, 0.9, 0.01), red, bev=0.0)
            bpy.context.view_layer.update()
            tops = [(c.matrix_world @ Vector(v)).z for c in r.children_recursive if c.type == "MESH" for v in c.bound_box]
            if tops:                                     # the radar paints the roof of every block it caught dropping
                rf = K.box("radar roof", (x, y, max(tops) + 0.03), (1.4, 1.6, 0.04), red, bev=0.0); hang(r, [rf])
                _keyscale(s, rf, [(0.0, (0.02, 0.02, 1)), (t0, (0.02, 0.02, 1)), (t0 + 0.06, (1, 1, 1)), (1.0, (1, 1, 1))]); sunk.append(rf)
            _keyscale(s, mk, [(0.0, (0.02, 1, 1)), (t0, (0.02, 1, 1)), (t0 + 0.06, (1, 1, 1)), (1.0, (1, 1, 1))])
            sunk.append(r); sunk.append(mk)
    caused(s, sunk)
    sat = s.real("satellite", at=(-10.0, 22.0, 9.0), yaw=90, height=5.0, name="radar satellite")
    s.move(sat, [(0.0, (-10.0, 22.0, 9.0), (0, 0, 90)), (1.0, (10.0, 22.0, 10.0), (0, 0, 90))], ease=False, by="water")
    caused(s, sat)
    s.act([(0.02, "turn", 20, 0.9)])
    g0 = s.hand_point("R", (0.6, 0.7, -0.22), 0.3); sx = Vector((0.045, 0, 0))
    btn, _rc, pc = hand_lever(s, "radar stick", [(0.0, g0), (0.3, g0), (0.45, g0 + sx), (0.7, g0 - sx), (0.9, g0 + sx * 0.6), (1.0, g0 + sx * 0.6)],
                              "radar console", _mat("console steel", "#3A3F45", rough=0.4, metal=0.5), _mat("button green", "#2EA043", rough=0.35), drop=0.22, body_w=(0.2, 0.16))
    dc = Vector((-0.7, 1.2, 0.0))
    dish = _E("radar dish", loc=(dc.x, dc.y, 0.0))
    rd = s.real("radar_dish", at=(dc.x, dc.y, 0.0), yaw=200, height=1.5, name="radar dish model")
    hang(dish, [rd])
    dish.rotation_mode = 'XYZ'
    for t, a in ((0.0, 0), (0.3, 0), (0.45, 50), (0.7, -10), (0.9, 30), (1.0, 30)):
        dish.rotation_euler = (0, 0, RAD(a)); dish.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    caused(s, dish)
    s.glow(Vector((4.0, 20.0, ZC + 2.0)), power=3000.0, col=(1.0, 0.3, 0.2), r=6.0, keys=[(0.0, 0.0), (0.3, 0.0), (0.8, 1.0), (1.0, 1.0)], name="radar city glow")
    s.act([(0.04, "look", btn, 0.6), (0.06, "face", "determined"), (0.34, "look", Vector((4.0, 18.0, ZC)), 0.9), (0.4, "face", "worried"),
           (0.72, "look", "lens", 1.0), (0.74, "face", "wry")])
    s.touch = ("roof parapet:rooftop", "radar paint:radar paint", "radar roof:city house", "radar roof:radar roof", "radar dish model:radar dish model", "radar satellite:radar satellite", "city house:city floor", "city house:city house", "radar paint:city floor", "radar paint:city house", "radar console:rooftop", "radar stick rod:radar console", "radar stick knob:radar stick rod",
               "radar dish model:rooftop", "roof tank:rooftop", "roof tank lid:roof tank")
    s.happens("on a rooftop over Mexico City he hits the radar's switch; its dish swings round, and block after block of the city below drops a curb's height and is painted red as it goes, while the satellite slides across the sky",
              [btn, dish] + sunk[:6], 0.12, 0.9, moves=[dish])
    s.orbit(0.0, 1.0, 10)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
