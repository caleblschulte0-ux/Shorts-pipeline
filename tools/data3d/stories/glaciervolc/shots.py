"""Melting glaciers could wake up the volcanoes under them (University of Wisconsin-Madison, Goldschmidt 2025: eruptions
of six volcanoes in southern Chile, dated layer by layer, nearly stopped while thick ice age ice sat on them, and came
back harder once it melted; dozens more volcanoes sit under Antarctica's thinning ice). Five built places, a planned
size and move each, and Data does the work in every one: a field camp on a Chilean glacier, where he pushes a heat
probe into a crack and steam blasts out of it while the snowy volcano behind puffs ash (medium, push); an outcrop of
old lava layers, where he chips three layers with a rock hammer and the third is pale glacier rubble with no lava in
it (close, orbit); the ice age lid in a cutaway, where he stands on the ice and pumps a plunger that presses the lid
down onto the glowing magma until it stops boiling (medium-wide, crane); a crater under a melting ice cap, where he
pries the last slab of the lid off with a crowbar and the magma heaves up and fountains (medium, rack); an Antarctic
station, where he hits the alarm as a volcano blasts up through the ice and the penguins run with him (wide, orbit)."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
HOUSE = "2b90d4b8ffa64ace97c293b770d00e48"        # a scanned wooden house (models.json house 0): the station hut
MAGMA = "#FF7A1A"


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def caused(s, *objs):
    flat = []
    for o in objs:
        if isinstance(o, dict): flat += [x for v in o.values() for x in (v if isinstance(v, (list, tuple)) else [v]) if hasattr(x, "name")]
        elif isinstance(o, (list, tuple)): flat += [x for x in o if hasattr(x, "name")]
        elif hasattr(o, "name"): flat.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in flat}


def ice_mat(name="glacier ice", scale=1.6, deep="#4F8DB4", mid=0.55):
    """glacier ice: blue-white, veined deeper blue, streaked with grey grit, bumped"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = K.mat(name, "#C9E0EC", rough=0.22)
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = N.get("Principled BSDF")
    if b and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = 0.25
        if "Subsurface Radius" in b.inputs: b.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 1.0)
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 8.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    E[0].position = 0.0; E[0].color = (*K.lin(deep), 1)
    E[1].position = mid; E[1].color = (*K.lin("#CFE6F2"), 1)
    e2 = E.new(0.85); e2.color = (*K.lin("#F0F6F9"), 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.6; bm.inputs["Distance"].default_value = 0.08
    L.new(nz.outputs["Fac"], bm.inputs["Height"]); L.new(bm.outputs["Normal"], b.inputs["Normal"])
    return m


def blue_ice():
    """the deep blue of old glacier ice, crevassed: for the ice that is the subject of a shot"""
    return ice_mat("blue glacier ice", scale=3.2, deep="#2F6E9E", mid=0.7)


def rock(tint="#4C4642", name=None):
    return FX.ph_mat("gray_rocks", scale=0.8, tint=tint, name=name or f"rock {tint}", bump=1.8)


def magma_mat():
    return FX.lava_mat("magma", heat=2.0, fresh=1.0)


def block(name, loc, r, rnd, squash=0.8, mat=None):
    return FX.block(name, loc, r, mat or ice_mat(), rnd, squash=squash)


def glacier(s, area, zfn=None, name="glacier", step=0.35):
    return s.ground("snow", area=area, zfn=zfn, relief=0.05, step=step, tint="#E8EFF4", name=name)


def cone(name, x, y, h, r, snow_from=0.45, seed=0):
    """a stratovolcano: a steep rock cone with a snow cap and a small summit crater"""
    def prof(u, v):
        d = math.hypot(u, v) / r
        z = h * max(0.0, 1.0 - d) ** 1.25 + 0.6 * FX.fbm(u * 0.25, v * 0.25, seed)
        return z if d > 0.06 else h * 0.9
    o = FX.grid(name, -r, r, -r, r, prof, rock("#5A524C", "cone rock"), step=max(0.6, r / 40))
    o.location = (x, y, -0.5)
    cap = FX.grid(name + " snow", -r * 0.62, r * 0.62, -r * 0.62, r * 0.62,
                  lambda u, v: (prof(u, v) + 0.12) if prof(u, v) > h * snow_from else -2.0, _mat("cone snow", "#F1F5F8", rough=0.6), step=max(0.5, r / 50))
    cap.location = (x, y, -0.5)
    return o


def peaks(s, y0=40.0, seed=0, tint="#5B534D"):
    """the Andes: dark ridges far off, snow on their tops"""
    s.ground("mountain", area=(-120, 120, y0, y0 + 60), zfn=lambda x, y: max(0.0, 22.0 * FX.fbm(x * 0.04, y * 0.04, seed + 1) + 6.0 * math.sin(x * 0.05 + seed)) * min(1.0, (y - y0) / 10.0) - 0.5,
             step=1.0, tint=tint, name="far ridges")


def fly(s, o, p0, v, t0, t1, g=9.8, spin=(0, 0, 0), floor=None):
    T0, T1 = s.T(t0), s.T(t1); keys = [(0.0, tuple(p0), (0, 0, 0)), (t0, tuple(p0), (0, 0, 0))]
    n = 14; last = Vector(p0)
    for k in range(1, n + 1):
        dt = (T1 - T0) * k / n
        p = Vector(p0) + Vector(v) * dt - Vector((0, 0, 0.5 * g * dt * dt))
        if floor is not None and p.z < floor: p.z = floor
        keys.append((t0 + (t1 - t0) * k / n, tuple(p), tuple(a * k / n for a in spin)))
        last = p
    if t1 < 1.0: keys.append((1.0, tuple(last), tuple(spin)))
    s.move(o, keys, ease=False, by="water")
    return o


def ash(s, base, t0, w=3.0, h=14.0, seed=0.0, name="ash column"):
    """dark ash and gas boiling up from t0 (share)"""
    sm = FX.smoke_column(base=tuple(base), w=w, h=h, col=(0.16, 0.15, 0.15), dens=3.0, seed=seed,
                         keys=[(0.0, 0.0), (s.T(t0), 0.0), (s.T(min(1.0, t0 + 0.15)), 1.0), (s.T(1.0) + 1.0, 1.0)], name=name)
    caused(s, *sm["objects"])
    return sm


def steam(s, base, keys, w=1.0, h=3.0, seed=0.0, name="steam"):
    st = FX.steam(base=tuple(base), w=w, h=h, keys=[(s.T(t) if t <= 1.0 else t, v) for t, v in keys], dens=4.0, seed=seed, name=name, col=(0.97, 0.97, 0.98))
    caused(s, *st["objects"])
    return st


# ============================================================ 1: the field camp on the glacier
def shot1():
    """FEELING: mystery. TECHNIQUE: MEDIUM (Data about 0.28), a crane up. Blocking: Data at frame left on a Chilean
    glacier by the camp tents, a crack in the ice at his feet; frame right a big hump of glacier ice. Performance: he
    pushes a heat probe down into the crack and steam roars up; the hump of ice beside him melts and slumps away into
    meltwater, slabs sliding off it, and a dark volcano that was buried inside it appears, its crater glowing; no
    eruption yet. He looks from it to us."""
    s = D.Shot(globals(), "andes_volcano_field_camp")
    s.sky("day", sun_az=-60, strength=1.0)
    s.hero(u=0.32, height=0.28, face_v=0.28, cam_h=0.35, yaw=-12)
    glacier(s, (-70, 70, -8, 60), zfn=lambda x, y: 0.08 * FX.fbm(x * 0.3, y * 0.3, 3))
    peaks(s, y0=55.0, seed=2)
    s.real("tent", at=(-3.2, 5.0, 0.0), yaw=25, name="camp tent")
    s.act([(0.02, "turn", 30, 1.3)])                      # he turns to the crack first; his hand is placed on the turned body
    g0 = s.hand_point("R", (0.6, 0.75, -0.3), 0.2)
    L_ = g0.z + 0.04                                      # the probe's tip just on the ice when he first holds it
    pr = _E("probe")
    K.cyl("probe rod", (0, 0, -L_ / 2), 0.009, L_, _mat("probe steel", "#B8BDC2", rough=0.3, metal=0.9), v=10, parent=pr)
    K.cyl("probe grip", (0, 0, 0.05), 0.022, 0.12, _mat("probe yellow", "#E2B521", rough=0.45), v=14, parent=pr)
    K.box("probe dial", (0, -0.03, 0.12), (0.06, 0.02, 0.06), _mat("probe black", "#1E2022", rough=0.5), bev=0.006, parent=pr)
    crack = K.box("ice crack", (g0.x, g0.y, 0.004), (0.12, 0.9, 0.01), _mat("crack dark", "#16303F", rough=0.1), bev=0.0)
    crack.rotation_euler = (0, 0, RAD(30))
    TP = 0.3
    down = g0 - Vector((0, 0, 0.07))
    s.handle(pr, [(0.2, g0), (0.25, g0), (TP, down), (0.42, down)], side="R", back=None, both=False, under=0.0, lead=0.9)
    rest = _E("hand rest", loc=tuple(down))
    s.handle(rest, [(0.44, down + Vector((0, 0, 0.05))), (0.5, s.hand_point("R", (0.4, 0.85, -0.45), 0.5))], side="R", back=None, both=False, lead=0.3)
    steam(s, (g0.x, g0.y, 0.0), [(0.0, 0.0), (TP, 0.0), (TP + 0.06, 1.0), (1.0, 0.9)], w=0.5, h=1.8, seed=2.2, name="crack steam")
    m = s.at(0.7, 9.0); m.z = 0.0                          # a hump of glacier ice with a volcano buried in it, melting away
    def bury(u, v):
        d = math.hypot(u, v) / 3.0
        return 2.2 * max(0.0, 1.0 - d) ** 1.25 if d > 0.1 else 1.9
    bc = FX.grid("buried cone", -3.0, 3.0, -3.0, 3.0, bury, rock("#3A3431", "cone rock"), step=0.12); bc.location = (m.x, m.y, 0.0)
    crm = FX.lava_pool(centre=(m.x, m.y), r=0.32, z=1.9, seed=5, rim=False, name="crater magma")["lava"]
    mound = FX.grid("ice mound", -4.2, 4.2, -4.2, 4.2, lambda u, v: 3.4 * math.exp(-(u * u + v * v) / 6.0) + 0.12 * FX.fbm(u * 1.5, v * 1.5, 4), blue_ice(), step=0.14)
    mound.location = (m.x, m.y, 0.0)
    _keyscale(s, mound, [(0.0, (1, 1, 1)), (0.3, (1, 1, 1)), (0.6, (0.97, 0.97, 0.55)), (0.85, (0.94, 0.94, 0.22)), (1.0, (0.93, 0.93, 0.2))])
    pool = K.cyl("melt pool", (m.x, m.y, 0.012), 4.6, 0.012, _mat("melt water", "#2F6E96", rough=0.05), v=48)
    _keyscale(s, pool, [(0.0, (0.6, 0.6, 1)), (0.3, (0.6, 0.6, 1)), (0.9, (1.0, 1.0, 1)), (1.0, (1.0, 1.0, 1))])
    caused(s, mound, pool)
    s.glow(Vector((m.x, m.y, 2.6)), power=500.0, col=(1.0, 0.45, 0.12), r=0.6, keys=[(0.0, 0.0), (0.55, 0.0), (0.8, 0.8), (1.0, 1.0)], name="crater glow")
    steam(s, (m.x, m.y, 0.6), [(0.0, 0.0), (0.3, 0.0), (0.45, 0.8), (1.0, 1.0)], w=3.0, h=3.0, seed=4.4, name="mound steam")
    wake = FX.embers(origin=(m.x, m.y, 2.0), n=50, speed=4.0, cone=0.3, size=(0.03, 0.07), t0=s.T(0.8), t1=s.T(1.0), period=1.0, seed=6, ground_z=0.0, splats=2, name="crater clots")
    caused(s, wake)
    ash(s, (m.x, m.y, 2.3), 0.8, w=1.4, h=8.0, seed=0.7, name="crater ash")
    rs = random.Random(11)
    for k in range(7):                                    # slabs of ice slump off the melting hump
        a_ = rs.uniform(-2.2, 0.6); p0 = m + Vector((2.0 * math.cos(a_), 2.0 * math.sin(a_), 1.4))
        sl = block(f"slumped ice {k}", tuple(p0), rs.uniform(0.25, 0.5), rs, squash=0.5)
        t0 = 0.38 + 0.06 * k
        fly(s, sl, p0, (math.cos(a_) * 1.6, math.sin(a_) * 1.6, 1.0), t0, min(1.0, t0 + 0.12), spin=(rs.uniform(-90, 90), 0, 0), floor=0.15)
    rnd = random.Random(3)
    for k in range(26):                                   # broken ice and dark crevasses all over the glacier
        x, y = rnd.uniform(-12, 12), rnd.uniform(2.5, 22)
        if math.hypot(x - m.x, y - m.y) < 5.0: continue
        block(f"ice rubble {k}", (x, y, 0.05), rnd.uniform(0.12, 0.5), rnd, squash=0.5)
    for k in range(30):                                   # wind-cut ridges of snow
        o = K.box("sastrugi", (rnd.uniform(-16, 16), rnd.uniform(1.5, 30), 0.03), (rnd.uniform(0.8, 2.6), rnd.uniform(0.12, 0.3), 0.07), _mat("sastrugi", "#F3F7FA", rough=0.8), bev=0.03)
        o.rotation_euler = (0, 0, RAD(15 + rnd.uniform(-10, 10)))
    for k in range(14):
        x, y = rnd.uniform(-14, 14), rnd.uniform(3, 30)
        o = K.box("crevasse", (x, y, 0.004), (rnd.uniform(2.0, 5.0), rnd.uniform(0.12, 0.3), 0.01), _mat("crack dark", "#16303F", rough=0.1), bev=0.0)
        o.rotation_euler = (0, 0, RAD(rnd.uniform(-25, 25)))
    flagm = _mat("camp flag", "#E4572E", rough=0.6)
    for k in range(5):                                    # the camp's route flags across the ice
        x, y = -1.6 + 1.1 * k, 3.5 + 2.4 * k
        K.cyl("flag pole", (x, y, 0.45), 0.012, 0.9, _mat("pole black", "#1E2022"), v=8)
        K.box("route flag", (x + 0.09, y, 0.8), (0.17, 0.005, 0.11), flagm, bev=0.0)
    s.real("tent", at=(-5.4, 9.0, 0.0), yaw=-20, name="second tent")
    s.act([(0.04, "look", pr, 0.8), (0.06, "face", "determined"), (TP + 0.04, "face", "surprised", 0.6), (0.5, "look", Vector((m.x, m.y, 1.6)), 0.7),
           (0.6, "face", "alarmed"), (0.72, "look", crm, 0.8), (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.touch = ("probe rod:glacier", "probe rod:ice crack", "ice crack:glacier", "probe grip:probe rod", "probe dial:probe grip", "buried cone:glacier", "ice mound:glacier", "ice mound:buried cone", "crater magma:buried cone", "crater magma:ice mound",
               "melt pool:glacier", "melt pool:ice mound", "ice mound:camp tent", "ice mound:second tent", "ice mound:sastrugi", "ice mound:route flag", "ice mound:flag pole", "ice mound:ice rubble", "ice mound:crevasse", "melt pool:camp tent", "melt pool:second tent", "melt pool:route flag", "melt pool:flag pole", "melt pool:buried cone", "mound steam:ice mound", "mound steam:buried cone", "slumped ice:ice mound", "slumped ice:melt pool", "slumped ice:glacier", "slumped ice:buried cone", "slumped ice:slumped ice", "crater clots:buried cone", "crater clots:crater clots", "crater clots:crater magma", "crater clots:ice mound", "crater clots:glacier", "fx lava clot:buried cone", "fx lava clot:glacier", "fx lava clot:fx lava clot", "fx lava clot:ice mound", "crater ash:buried cone", "crater ash:crater magma", "crater ash:crater clots", "crater clots:melt pool", "melt pool:crater clots", "crater clots:crater ash", "ice mound:crater ash", "crater ash:ice mound", "fx lava clot:crater ash", "melt pool:ice rubble", "melt pool:crevasse", "melt pool:sastrugi",
               "crack steam:glacier", "glacier ice:glacier", "ice rubble:glacier", "camp tent:glacier", "second tent:glacier", "crevasse:glacier", "flag pole:glacier", "route flag:flag pole", "ice rubble:crevasse", "sastrugi:glacier", "sastrugi:crevasse", "sastrugi:ice rubble", "sastrugi:sastrugi", "sastrugi:flag pole", "glacier:far ridges", "ice rubble:ice rubble")
    s.happens("on a Chilean glacier he pushes a heat probe down into a crack and steam roars up; the big hump of glacier ice beside him melts and slumps away into meltwater, and a dark volcano that was buried inside it appears, its crater glowing",
              [pr, mound], 0.1, 0.85, moves=[pr])
    s.crane(0.3, 1.0, 0.3, look=Vector((6.0, 30.0, 3.5)))
    return s.done()


# ============================================================ 2: the layers of old lava
def shot2():
    """FEELING: wonder. TECHNIQUE: CLOSE (about 0.48), a slow orbit. Blocking: Data close at frame left, an outcrop of
    stacked rock layers filling the right of the frame: thin black lava bands, tan ash between them, and one thick pale
    band of grey glacier rubble with no lava in it. Performance: he chips the black layers with a rock hammer, a spark
    and a spray of black chips each time; the third blow, on the pale band, only puffs grey dust; he leans in, then looks
    up the pale band, surprised."""
    s = D.Shot(globals(), "lava_layer_outcrop_sampling")
    s.sky("afternoon", sun_az=60, strength=1.4)
    s.hero(u=0.22, height=0.42, face_v=0.4, cam_h=0.6, yaw=14)
    s.ground("scree", area=(-40, 40, -10, 60), relief=0.08, tint="#7A716A", name="scree")
    peaks(s, y0=45.0, seed=6)
    s.act([(0.02, "turn", 48, 1.0)])
    TA = 0.18
    h0 = s.hand_point("R", (0.6, 1.0, -0.15), TA); fw = s.hand_point("R", (0.6, 1.3, -0.15), TA) - h0; fw.z = 0; fw.normalize()
    face = h0 + fw * 0.33                                 # the rock face, a hammer's length past his hand
    wall = _E("outcrop")
    dark = FX.ph_mat("gray_rocks", scale=0.5, tint="#24160F", name="lava band", bump=2.2); tan = FX.ph_mat("gray_rocks", scale=0.4, tint="#B98A5E", name="ash band", bump=1.6)
    pale = FX.ph_mat("gray_rocks", scale=0.35, tint="#CBD5DC", name="till band", bump=1.8)
    z = -0.4; bands = []; k = 0
    plan = [(dark, 0.14), (tan, 0.07), (dark, 0.12), (tan, 0.05), (dark, 0.1), (tan, 0.06), (dark, 0.12),
            (pale, 0.7), (dark, 0.1), (tan, 0.06), (dark, 0.14), (tan, 0.08), (dark, 0.12), (tan, 0.06), (dark, 0.18)]
    zs = []
    for m, t in plan:
        hgt = t if m is not pale else 0.0
        zz = z
        if m is pale:
            pale_lo = z - (h0.z + 0.0)
        o = K.box(f"outcrop band {k}", (0.0, 0.6, z + t / 2), (7.0, 1.2, t + 0.002), m, bev=0.01, parent=wall)
        bands.append(o); zs.append((m, z, z + t)); z += t; k += 1
    K.box("outcrop top", (0.0, 0.6, z + 1.3), (7.0, 1.2, 2.6), rock("#5E5650", "outcrop top"), bev=0.05, parent=wall)
    rnd = random.Random(5)
    p_lo = [a for m, a, b in zs if m is pale][0]; p_hi = [b for m, a, b in zs if m is pale][0]
    for j in range(22):                                   # glacier boulders stuck in the pale band
        FX.block(f"till boulder {j}", (rnd.uniform(-3.0, 3.0), -0.02, rnd.uniform(p_lo + 0.1, p_hi - 0.1)), rnd.uniform(0.05, 0.11), rock("#7E7A74", "till stone"), rnd, squash=0.8).parent = wall
    # shift the whole outcrop so the pale band starts just above his hand, its face at `face`
    lift = h0.z - 0.02 - [b for m, a, b in zs if m is dark and b <= p_lo][-1] - 0.1
    yaw = math.atan2(fw.y, fw.x) - math.pi / 2
    wall.rotation_euler = (0, 0, yaw)
    off = Vector((0.0, 0.0, lift)); wall.location = face + Vector((0, 0, 0)) - Vector((0, 0, face.z)) + off
    bpy.context.view_layer.update()
    hits = [s.hand_point("R", (0.65, 1.0, -0.3), 0.3), s.hand_point("R", (0.65, 1.0, -0.17), 0.52), s.hand_point("R", (0.62, 1.0, -0.02), 0.76)]
    marks = [Vector((p.x, p.y, p.z)) + fw * 0.24 for p in hits]          # where the head lands on the face
    hm = _E("rock hammer")
    K.cyl("hammer handle", (0, 0, 0.13), 0.012, 0.3, _mat("hammer grip", "#E8B21E", rough=0.5), v=10, parent=hm)
    K.box("hammer head", (0, 0, 0.28), (0.15, 0.03, 0.03), _mat("hammer orange", "#E8641E", rough=0.4), bev=0.006, parent=hm)
    rest = s.hand_point("R", (0.45, 0.9, -0.4), TA); up = s.hand_point("R", (0.35, 1.0, 0.0), TA)
    th = (0.3, 0.52, 0.76)
    s.handle(hm, [(0.0, s.hand_point("R", (0.45, 0.9, -0.4), 0.0)), (TA, rest), (th[0] - 0.06, up), (th[0], hits[0]), (th[0] + 0.07, up), (th[1], hits[1]),
                  (th[1] + 0.07, up + Vector((0, 0, 0.1))), (th[2], hits[2]), (0.88, rest), (1.0, rest)], side="R", back=None, both=False, under=0.0, lead=0.5)
    hm.rotation_mode = 'XYZ'; ya = math.atan2(fw.y, fw.x)
    for t, a in ((0.0, 20), (TA, 20), (th[0] - 0.06, 10), (th[0], 75), (th[0] + 0.07, 10), (th[1], 75), (th[1] + 0.07, 5), (th[2], 70), (0.86, 20), (1.0, 20)):
        hm.rotation_euler = (0, RAD(a), ya); hm.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    blk = _mat("lava chips", "#1E1B19", rough=0.7)
    tg = Vector((-fw.y, fw.x, 0.0))
    if tg.x < 0: tg = -tg
    sp = marks[2] + tg * 0.5 - fw * 0.03; sp.z = marks[2].z + 0.12
    K.board("ice age sign", ["ICE AGE"], tuple(sp), math.atan2(fw.y, fw.x) - math.pi / 2, w=0.34, h=0.11, col="#1E2022", ink="#F6F4EC", th=0.015)
    for k2, t in enumerate(th[:2]):
        s.flash(marks[k2] - fw * 0.04, t, power=260.0, col=(1.0, 0.8, 0.5), dur=0.3, r=0.07, name=f"hammer spark {k2}")
        s.debris(marks[k2] - fw * 0.03, 50, t, blk, speed=1.8, size=(0.008, 0.022), seed=20 + k2, spread=1.0, up=0.6, ground_z=0.0)
    s.dust(marks[2] - fw * 0.05, th[2], w=0.7, h=0.7, dur=1.8, col=(0.75, 0.74, 0.72), dens=2.0, seed=3.0)
    s.debris(marks[2] - fw * 0.03, 16, th[2], _mat("till grit", "#B3B0AA", rough=0.9), speed=0.8, size=(0.006, 0.016), seed=31, spread=1.0, up=0.4, ground_z=0.0)
    s.act([(0.04, "look", marks[0], 0.8), (0.05, "face", "determined"), (th[1] + 0.04, "look", marks[2], 0.6), (th[2] + 0.04, "face", "surprised", 0.7),
           (0.84, "look", marks[2] + Vector((0, 0, 0.35)), 0.6), (0.9, "face", "wry")])
    s.touch = ("outcrop band:outcrop band", "outcrop top:outcrop band", "till boulder:outcrop band", "outcrop band:scree", "outcrop top:scree", "till boulder:scree",
               "hammer head:hammer handle", "hammer head:outcrop band", "lava chips:scree", "lava chips:outcrop band", "lava chips:lava chips", "till grit:scree",
               "till grit:outcrop band", "till grit:till grit", "dust:outcrop band", "till boulder:till boulder", "far ridges:scree", "ice age sign:outcrop band", "ice age sign:till boulder", "dust:ice age sign", "till grit:ice age sign", "lava chips:ice age sign")
    s.happens("at an outcrop of stacked old lava layers he chips the black lava bands with a rock hammer, sparks and black chips flying; the third blow lands on a thick pale band of glacier rubble with no lava in it and only puffs grey dust",
              [hm], 0.2, 0.86, moves=[hm])
    s.orbit(0.0, 1.0, 14)
    return s.done()


# ============================================================ 3: the ice age lid, cut away
def shot3():
    """FEELING: dread. TECHNIQUE: MEDIUM-WIDE (about 0.24), high, a push in. Blocking: Data stands on a thick ice cap;
    the near side of the world is cut away under him: a wall of blue ice, then dark rock, and in the rock a glowing
    chamber of magma with a pipe running up into the ice. Performance: he leans down hard on a big block of ice set on
    the cap, three times, a thud and a puff of frost each time; each push squeezes the glowing chamber flatter and the
    bubbles boiling up the pipe stop; he looks to us, pleased."""
    s = D.Shot(globals(), "ice_age_lid_cutaway")
    s.sky("overcast", sun_az=40, strength=0.8)
    s.hero(u=0.42, height=0.24, face_v=0.74, cam_h=1.3, yaw=-6)
    Y0 = -0.7                                             # the cut: the world ends here, the near face shows inside
    glacier(s, (-40, 40, Y0, 60), name="ice cap")
    peaks(s, y0=40.0, seed=9, tint="#6B6660")
    ICE = 0.45; ROCK = 1.8
    K.box("ice wall", (0.0, Y0 + 4.0, -ICE / 2), (16.0, 8.0, ICE), ice_mat(), bev=0.02)
    K.box("rock wall", (0.0, Y0 + 4.0, -ICE - ROCK / 2), (16.0, 8.0, ROCK), rock("#3E3834", "deep rock"), bev=0.02)
    K.box("cut floor", (0.0, Y0 - 6.0, -ICE - ROCK - 0.05), (40.0, 12.0, 0.1), rock("#2C2825", "cut floor"), bev=0.0)
    s.act([(0.02, "turn", 20, 0.9)])
    hp = s.hand_point("R", (0.75, 0.55, -0.45), 0.3)
    ob = Vector((hp.x, hp.y, 0)); ob.normalize()
    th = _E("ice weight", loc=(hp.x, hp.y, 0.0))           # a big cracked block of ice set on the cap: he leans his weight on it
    wc = ob * 0.17
    wb = K.box("ice weight block", (wc.x, wc.y, (hp.z - 0.01) / 2), (0.36, 0.36, hp.z - 0.01), blue_ice(), bev=0.07)
    wb.parent = th
    cx = hp.x + wc.x; cz = -ICE - 0.6
    vs = [(cx - 1.5, Y0 - 0.012, -ICE - ROCK + 0.05), (cx + 1.5, Y0 - 0.012, -ICE - ROCK + 0.05), (cx + 0.18, Y0 - 0.012, -ICE), (cx - 0.18, Y0 - 0.012, -ICE)]
    vs += [(x, y + 0.01, z) for x, y, z in vs]
    me = bpy.data.meshes.new("volcano section"); me.from_pydata(vs, [], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]); me.update()
    vo = bpy.data.objects.new("volcano section", me); bpy.context.collection.objects.link(vo); vo.data.materials.append(rock("#7A6458", "cone section"))
    ch = K.sph("magma chamber", (cx, Y0 + 0.22, cz), 0.42, magma_mat(), scale=(1.9, 1.0, 0.9), seg=32, ring=16)
    pipe = K.cyl("magma pipe", (cx, Y0 + 0.04, -ICE - 0.05), 0.07, 0.46, magma_mat(), v=16)
    sq = [(0.0, (1, 1, 1)), (0.2, (1, 1, 1)), (0.24, (1.06, 1, 0.82)), (0.45, (1.06, 1, 0.82)), (0.49, (1.12, 1, 0.66)), (0.7, (1.12, 1, 0.66)), (0.74, (1.18, 1, 0.52)), (1.0, (1.18, 1, 0.52))]
    _keyscale(s, ch, sq)
    _keyscale(s, pipe, [(0.0, (1, 1, 1)), (0.7, (1, 1, 1)), (0.76, (0.4, 0.4, 1)), (1.0, (0.4, 0.4, 1))])
    caused(s, ch, pipe)
    s.glow(Vector((cx, Y0 - 0.5, cz)), power=300.0, col=(1.0, 0.45, 0.12), r=1.5, keys=[(0.0, 1.0), (0.2, 1.0), (0.24, 0.7), (0.49, 0.45), (0.74, 0.22), (1.0, 0.2)], name="magma glow")
    bb = _mat("magma bubble", "#FFB347", rough=0.3, emit=10.0); rb = random.Random(7); bubbles = []
    for k in range(10):                                   # bubbles boil up the pipe until the lid is pressed down
        t0 = rb.uniform(0.0, 0.6)
        o = K.sph("magma bubble", (cx + rb.uniform(-0.03, 0.03), Y0 - 0.02, -ICE - 0.3), rb.uniform(0.025, 0.045), bb, seg=10, ring=6)
        s.move(o, [(0.0, tuple(o.location), None), (t0, tuple(o.location), None), (min(1.0, t0 + 0.12), (o.location.x, o.location.y, -ICE + 0.02), None),
                   (1.0, (o.location.x, o.location.y, -ICE + 0.02), None)], ease=False, by="water")
        s.appear(o, t0); s.appear(o, min(1.0, t0 + 0.12), show=False); bubbles.append(o)
    s.press(th, [0.3, 0.52, 0.74], side="R", depth=0.04, lift=0.07, dur=0.03, back=1.1, lead=1.0)
    for k, t in enumerate((0.3, 0.52, 0.74)):
        s.dust(Vector((hp.x + wc.x, hp.y + wc.y, 0.03)), t, w=0.5, h=0.25, dur=0.8, col=(0.92, 0.95, 0.97), dens=2.0, seed=1.0 + k)
        s.shake(t, amp=0.008, dur=0.25)
    s.act([(0.04, "look", th, 0.7), (0.05, "face", "determined"), (0.3, "look", ch, 0.8), (0.5, "look", th, 0.5), (0.8, "look", ch, 0.7),
           (0.9, "look", "lens", 0.9), (0.9, "face", "pleased", 1.0)])
    s.touch = ("ice wall:rock wall", "ice wall:ice cap", "rock wall:cut floor", "magma chamber:rock wall", "magma pipe:rock wall", "magma pipe:magma chamber",
               "magma pipe:ice wall", "magma bubble:magma pipe", "magma bubble:rock wall", "magma bubble:magma bubble", "magma bubble:ice wall", "ice weight block:ice cap", "dust:ice cap", "dust:ice weight block", "far ridges:ice cap", "ice cap:ice wall", "volcano section:rock wall", "volcano section:magma chamber", "volcano section:magma pipe", "volcano section:ice wall", "magma bubble:volcano section", "volcano section:cut floor")
    s.happens("he stands on a thick ice cap cut away beneath him and leans down hard on a big cracked block of ice, three times; each push squeezes the glowing magma chamber in the rock below flatter and darker, and the bubbles boiling up its pipe stop",
              [ch, pipe] + bubbles, 0.2, 0.8, moves=[ch])
    s.push(0.1, 0.9, Vector((cx * 0.5, Y0, -0.6)), k=0.12)
    return s.done()


# ============================================================ 4: the lid comes off
def shot4():
    """FEELING: danger. TECHNIQUE: MEDIUM (about 0.3), a rack to the vent. Blocking: Data at frame left on the dark rock
    of a crater rim, the glacier above melted back to a dripping ice edge; in front of him the last slab of ice lies
    over the vent, an orange glow round its edges. Performance: he jams a long crowbar under the slab's edge and heaves
    down on it with both hands; the slab tips up and slides off; the magma under it heaves up into a glowing dome and
    then fountains, flinging glowing clots; he lets go and leans back, arm up against the heat."""
    s = D.Shot(globals(), "melting_lid_magma_rising")
    s.sky("day", sun_az=-60, strength=1.0)
    s.hero(u=0.2, height=0.34, face_v=0.3, cam_h=0.5, yaw=10)
    s.ground("rock", area=(-40, 40, -10, 60), relief=0.1, tint="#5A524C", name="crater rock")
    glacier(s, (-60, 60, 18, 70), zfn=lambda x, y: min(4.0, 0.6 * (y - 18)) + 0.2 * FX.fbm(x * 0.2, y * 0.2, 5), name="melting ice cap")
    FX.rocks(n=18, area=(-8, 10, 1.0, 16), size=(0.3, 1.2), seed=4, avoid=lambda x, y: math.hypot(x - 1.6, y - 1.0) < 2.2 or (abs(x) < 1.0 and y < 2.0), name="crater boulder", tint="#3E3936")
    rnd4 = random.Random(8)
    for k in range(16):                                   # ice chunks fallen off the melting edge
        block(f"fallen ice {k}", (rnd4.uniform(-12, 14), rnd4.uniform(13, 18), 0.1), rnd4.uniform(0.3, 0.9), rnd4, squash=0.6)
    FX.water(area=(-14, 16, 15.5, 18.2), z=0.03, col="#3F7FA8", wave=0.2, rough=0.05, name="meltwater")
    for k in range(6):                                    # meltwater pouring off the ice edge
        x = -10 + 4.2 * k
        steam(s, (x, 18.5, 0.0), [(0.0, 0.4), (1.0, 0.5)], w=0.6, h=1.2, seed=1.0 + k, name="melt mist")
    s.act([(0.02, "turn", 66, 1.0)])
    TA = 0.2
    gm = s.hand_point("R", (0.7, 0.55, 0.0), TA)
    dist = (Vector((0, 0, 0)) - s.C).length
    vc = s.at(0.7, dist + 0.8); vc.z = 0.0                # the vent's middle: frame right, a little behind him
    fw = vc - gm; fw.z = 0; fw.normalize()
    tipp = vc - fw * 0.7; tipp.z = 0.1                    # the bar's tip, under the slab's edge
    pool = FX.lava_pool(centre=(vc.x, vc.y), r=0.65, z=0.02, seed=3, name="vent magma")
    dome = FX.grid("magma dome", -0.7, 0.7, -0.7, 0.7, lambda u, v: 0.5 * math.exp(-(u * u + v * v) / 0.18), magma_mat(), step=0.08)
    dome.location = (vc.x, vc.y, 0.0)
    _keyscale(s, dome, [(0.0, (1, 1, 0.02)), (0.42, (1, 1, 0.02)), (0.55, (1, 1, 1.0)), (0.62, (1.1, 1.1, 1.3)), (1.0, (1.1, 1.1, 1.2))])
    caused(s, dome)
    slab = block("ice slab", (0, 0, 0), 0.8, random.Random(4), squash=0.32, mat=blue_ice())
    slab.location = (vc.x, vc.y, 0.2)
    yaw = math.degrees(math.atan2(fw.y, fw.x))
    s.move(slab, [(0.0, (vc.x, vc.y, 0.2), (0, 0, yaw)), (0.3, (vc.x, vc.y, 0.2), (0, 0, yaw)),
                  (0.42, tuple(vc + fw * 0.4 + Vector((0, 0, 0.5))), (0, -40, yaw)), (0.52, tuple(vc + fw * 1.4 + Vector((0, 0, 0.2))), (0, -95, yaw)),
                  (1.0, tuple(vc + fw * 1.5 + Vector((0, 0, 0.2))), (0, -98, yaw))], by="hand")
    bar = _E("crowbar", loc=tuple(gm))
    d = tipp - gm
    rod = K.cyl("crowbar rod", tuple((gm + tipp) / 2), 0.016, d.length + 0.1, _mat("crowbar steel", "#3E4448", rough=0.4, metal=0.85), v=10, parent=bar)
    rod.rotation_mode = 'QUATERNION'; rod.rotation_quaternion = d.to_track_quat('Z', 'Y')
    s.handle(bar, [(TA, gm), (0.28, gm), (0.4, gm - Vector((0, 0, 0.16))), (1.0, gm - Vector((0, 0, 0.16)))], side="R", back=None, both=False, under=0.0, lead=1.2)
    fn = FX.embers(origin=(vc.x, vc.y, 0.4), n=240, speed=6.2, cone=0.25, size=(0.025, 0.06), wind=(fw.x * 1.2, fw.y * 1.2), t0=s.T(0.56), t1=s.T(1.0), period=1.0, seed=2, ground_z=0.0, splats=4, name="vent clots")
    steam(s, (vc.x, vc.y, 0.2), [(0.0, 0.0), (0.42, 0.0), (0.5, 1.0), (1.0, 1.0)], w=0.9, h=3.5, seed=3.3, name="vent steam")
    caused(s, fn)
    s.glow(Vector((vc.x, vc.y, 1.0)), power=600.0, col=(1.0, 0.5, 0.15), r=1.0, keys=[(0.0, 0.15), (0.42, 0.3), (0.6, 1.0), (1.0, 1.0)], name="vent glow")
    s.shake(0.56, amp=0.03, dur=0.6)
    s.act([(0.04, "look", slab, 0.7), (0.05, "face", "determined"), (0.44, "face", "surprised", 0.6), (0.48, "look", Vector((vc.x, vc.y, 1.2)), 1.0),
           (0.6, "face", "alarmed"), (0.84, "look", "lens", 1.2)])
    s.touch = ("ice slab:crater rock", "ice slab:vent magma", "crowbar rod:ice slab", "crowbar rod:crater rock", "vent magma:crater rock", "magma dome:vent magma",
               "magma dome:crater rock", "magma dome:ice slab", "melting ice cap:crater rock", "melt mist:melting ice cap", "melt mist:crater rock",
               "vent clots:crater rock", "vent clots:ice slab", "ice slab:vent clots", "crowbar rod:magma dome", "crowbar rod:vent magma", "vent clots:vent magma", "vent clots:magma dome", "vent clots:vent clots", "vent steam:vent magma", "vent steam:crater rock", "vent steam:ice slab", "vent steam:magma dome", "crater boulder:crater rock", "fx stone:crater rock", "crater boulder:crater boulder", "fallen ice:crater rock", "fallen ice:fallen ice", "fallen ice:meltwater", "meltwater:crater rock", "meltwater:melting ice cap", "fallen ice:melting ice cap", "vent fountain:crater rock", "vent fountain:magma dome", "fx lava clot:crater rock", "fx lava clot:fx lava clot")
    s.happens("he jams a crowbar under the last slab of ice over the vent and heaves down on it; the slab tips up and slides off, and the magma under it heaves up into a glowing dome and then fountains",
              [slab, dome, bar], 0.12, 0.66, moves=[slab, bar])
    s.rack(0.4, 0.62, Vector((vc.x, vc.y, 1.2)))
    return s.done()


# ============================================================ 5: the station in Antarctica (the cold open)
def shot5():
    """FEELING: unease (the question). TECHNIQUE: WIDE (about 0.14), a slow orbit. Blocking: Data small at frame left by an
    alarm post on the Antarctic ice, penguins round him; behind them a research station stands on stilts on the ice.
    Performance: he slams the alarm; glowing lava cracks split the ice out from under the station and
    steam hisses out; the station sinks and tilts; the penguins waddle away fast; he turns to us. No eruption."""
    s = D.Shot(globals(), "glacier_blowout_penguin_station")
    s.sky("day", sun_az=-100, strength=1.0)
    s.hero(u=0.3, height=0.14, face_v=0.22, cam_h=0.25, yaw=-10)
    glacier(s, (-80, 80, -10, 80), zfn=lambda x, y: 0.08 * FX.fbm(x * 0.3, y * 0.3, 11), name="antarctic ice")
    peaks(s, y0=60.0, seed=12, tint="#4E4844")
    c = s.at(0.62, 15.0); c.z = 0.0
    t_b = 0.3
    stn = _E("station", loc=(c.x, c.y, 0.0))
    O = lambda x, y, z: (c.x + x, c.y + y, z)              # the station's parts are built in place, then hung on it
    om = _mat("station orange", "#E5531A", rough=0.45); gm_ = _mat("station grey", "#2A2E33", rough=0.5); parts = []
    parts.append(K.box("station module", O(0, 0, 2.2), (4.6, 2.2, 1.7), om, bev=0.08))
    parts.append(K.box("station windows", O(0, -1.11, 2.35), (3.8, 0.02, 0.4), _mat("station glass", "#1B2A36", rough=0.08, metal=0.3), bev=0.0))
    parts.append(K.box("station module", O(2.9, 0.4, 1.9), (1.4, 1.4, 1.1), om, bev=0.06))
    for sx in (-1.9, 0.0, 1.9, 3.3):
        for sy in (-0.85, 0.85):
            parts.append(K.cyl("station stilt", O(sx, sy, 0.55), 0.09, 1.9, gm_, v=12))
    parts.append(K.cyl("station mast", O(-1.6, 0.4, 3.75), 0.04, 1.4, gm_, v=8))
    parts.append(K.sph("station dish", O(1.2, 0.3, 3.25), 0.38, _mat("dish white", "#EEF0F2", rough=0.4), scale=(1, 1, 0.45), seg=20, ring=10))
    parts.append(K.box("station flag", O(-1.36, 0.4, 4.25), (0.45, 0.01, 0.28), _mat("flag red", "#C8281E", rough=0.6), bev=0.0))
    bpy.context.view_layer.update()
    for o in parts:
        mw = o.matrix_world.copy(); o.parent = stn; o.matrix_parent_inverse = stn.matrix_world.inverted(); o.matrix_world = mw
    s.move(stn, [(0.0, (c.x, c.y, 0.0), (0, 0, -15)), (t_b, (c.x, c.y, 0.0), (0, 0, -15)), (0.65, (c.x, c.y, -0.3), (3, -2, -15)), (0.95, (c.x, c.y, -0.55), (7, -4, -15)),
                 (1.0, (c.x, c.y, -0.57), (7, -4, -15))], by="water")
    sag = K.cyl("ice sag", (c.x, c.y, 0.008), 3.4, 0.012, _mat("sag water", "#2F6E96", rough=0.05), v=40)
    _keyscale(s, sag, [(0.0, (0.05, 0.05, 1)), (t_b, (0.05, 0.05, 1)), (0.8, (1, 1, 1)), (1.0, (1, 1, 1))])
    caused(s, stn, sag)
    rnd = random.Random(9); cracks = []
    for k in range(12):                                   # glowing cracks split the ice out from under the station
        a = 2 * math.pi * k / 12 + rnd.uniform(-0.2, 0.2); r = rnd.uniform(0.4, 1.2); ln = rnd.uniform(3.0, 5.5)
        p = c + Vector((math.cos(a) * (r + ln / 2), math.sin(a) * (r + ln / 2), 0.012))
        ux, uy = math.cos(a), math.sin(a); w = rnd.uniform(0.12, 0.25); r0 = c + Vector((ux * r, uy * r, 0)); r1 = c + Vector((ux * (r + ln), uy * (r + ln), 0))
        ol = [(r0.x + uy * w, r0.y - ux * w), (r1.x, r1.y), (r0.x - uy * w, r0.y + ux * w)]
        lf = FX.lava_flow(ol if (ol[1][0] - ol[0][0]) * (ol[2][1] - ol[0][1]) - (ol[1][1] - ol[0][1]) * (ol[2][0] - ol[0][0]) > 0 else ol[::-1],
                          z=0.0, thick=0.05, fresh=1.0, glow=20.0, seed=k, name="lava crack")
        t0 = t_b + 0.02 * k
        for o in list(lf["objects"]) + list(lf.get("rim") or []):
            s.appear(o, t0)
        cracks.append(lf["lava"])
        if k % 3 == 0: steam(s, tuple(p), [(0.0, 0.0), (t0 + 0.05, 0.0), (t0 + 0.15, 0.9), (1.0, 1.0)], w=1.2, h=4.0, seed=k * 1.7, name="crack steam")
    caused(s, *cracks)
    s.glow(Vector((c.x, c.y, 0.3)), power=4000.0, col=(1.0, 0.45, 0.12), r=4.0, keys=[(0.0, 0.0), (t_b, 0.0), (0.7, 0.8), (1.0, 1.0)], name="under glow")
    s.shake(t_b, amp=0.02, dur=0.6)
    s.act([(0.02, "turn", 20, 0.9)])
    hp = s.hand_point("R", (0.75, 0.55, -0.45), 0.3)
    ob = Vector((hp.x, hp.y, 0)); ob.normalize()
    pc = Vector((hp.x, hp.y, 0)) + ob * 0.03
    post = K.cyl("alarm post", (pc.x, pc.y, (hp.z - 0.13) / 2), 0.03, hp.z - 0.13, _mat("post yellow", "#E2B521", rough=0.45), v=12)
    K.cyl("alarm stalk", (hp.x - ob.x * 0.01, hp.y - ob.y * 0.01, hp.z - 0.04), 0.012, 0.05, _mat("tripod black", "#1E2022", rough=0.5), v=10)
    K.box("alarm box", (pc.x, pc.y, hp.z - 0.1), (0.09, 0.09, 0.07), _mat("alarm grey", "#8A9096", rough=0.4, metal=0.5), bev=0.01)
    btn = K.cyl("alarm button", (hp.x - ob.x * 0.01, hp.y - ob.y * 0.01, hp.z - 0.005), 0.03, 0.02, _mat("button red", "#C8281E", rough=0.35), v=20)
    lamp = K.sph("alarm lamp", (pc.x + ob.x * 0.05, pc.y + ob.y * 0.05, hp.z - 0.1), 0.035, _mat("alarm lamp", "#FF3B1F", rough=0.2, emit=8.0), seg=12, ring=8)
    s.appear(lamp, 0.33)
    sb = Vector((-0.7, 1.0, 0.0))                          # the station siren on its pole, just behind him
    K.cyl("siren pole", (sb.x, sb.y, 0.7), 0.035, 1.4, _mat("post yellow", "#E2B521", rough=0.45), v=12)
    sir = K.sph("siren lamp", (sb.x, sb.y, 1.48), 0.11, _mat("siren red", "#FF2A12", rough=0.2, emit=6.0), seg=16, ring=10)
    s.appear(sir, 0.33)
    s.glow(Vector((sb.x, sb.y, 1.65)), power=60.0, col=(1.0, 0.15, 0.08), r=0.15, keys=[(0.0, 0.0), (0.32, 0.0), (0.34, 1.0), (0.42, 0.2), (0.5, 1.0), (0.58, 0.2), (0.66, 1.0), (0.74, 0.2), (0.82, 1.0), (0.9, 0.2), (1.0, 1.0)], name="siren glow")
    hs = _E("hand start")                                 # his hand comes up out to his side first, clear of his coat
    s.handle(hs, [(0.08, s.hand_point("R", (0.4, 0.7, -0.4), 0.08)), (0.16, s.hand_point("R", (0.6, 0.5, -0.32), 0.16))], side="R", back=None, both=False, under=0.0, lead=0.8)
    s.press(btn, [0.32], side="R", depth=0.01, lift=0.07, dur=0.03, back=None, lead=0.3)
    he = _E("hand end")                                   # and after, out to his side again before it drops
    s.handle(he, [(0.4, s.hand_point("R", (0.6, 0.5, -0.32), 0.4)), (0.52, s.hand_point("R", (0.35, 0.95, -0.5), 0.52))], side="R", back=None, both=False, under=0.0, lead=0.4)
    pens = []
    for k, (dx, dy) in enumerate(((1.4, 1.2), (2.0, 2.4), (0.6, 2.6), (2.8, 1.4), (-1.6, 2.0), (3.4, 3.0))):
        p = s.real("penguin", at=(dx, dy, 0.0), yaw=rnd.uniform(-30, 30), name=f"penguin {k}")
        p0 = Vector(p.location); goal = p0 + Vector((-4.5 - 0.3 * k, -3.0, 0.0))
        ks = [(0.0, tuple(p0), (0, 0, 0)), (t_b + 0.04 + 0.02 * k, tuple(p0), (0, 0, 0))]
        n = 10; t0 = t_b + 0.04 + 0.02 * k
        for j in range(1, n + 1):                         # they waddle: rocking side to side as they go
            q = p0.lerp(goal, j / n); ks.append((t0 + (0.95 - t0) * j / n, tuple(q), (10 if j % 2 else -10, 0, 210)))
        s.move(p, ks, by="self"); pens.append(p)
    s.act([(0.04, "look", btn, 0.6), (0.06, "face", "worried"), (t_b + 0.02, "look", Vector((c.x, c.y, 8.0)), 0.8), (t_b + 0.04, "face", "alarmed"),
           (0.6, "look", pens[0], 0.7), (0.72, "look", "lens", 0.9), (0.74, "face", "wry")])
    s.touch = ("alarm post:antarctic ice", "alarm box:alarm post", "alarm button:alarm box", "alarm stalk:alarm box", "alarm button:alarm stalk", "alarm stalk:alarm button", "alarm lamp:alarm box",
               "station module:station module", "station windows:station module", "station stilt:station module", "station stilt:antarctic ice", "station stilt:lava crack", "station mast:station module", "station dish:station module", "station flag:station mast",
               "ice sag:antarctic ice", "ice sag:station stilt", "ice sag:lava crack", "lava crack:antarctic ice", "lava crack:lava crack", "siren pole:antarctic ice", "siren lamp:siren pole", "crack steam:station module", "crack steam:station stilt", "crack steam:ice sag", "crack steam:lava crack",
               "crack steam:antarctic ice", "penguin:antarctic ice", "penguin:penguin", "penguin:lava crack", "far ridges:antarctic ice")
    s.happens("on the Antarctic ice he slams the alarm and a siren flashes as glowing lava cracks split the ice out from under the orange research station on stilts behind him, steam hissing up; the ice sags into meltwater and the station sinks and tilts, the penguins round him waddle away fast, and he turns to us",
              [btn, stn, sag] + pens, 0.12, 0.9, moves=pens)
    s.orbit(0.0, 1.0, 12)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
