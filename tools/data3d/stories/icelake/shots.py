"""A hidden lake exploded up through the Greenland ice sheet (Lancaster University and ESA, 30 July 2025, Nature
Geoscience: over ten days in summer 2014 a lake under the ice in northern Greenland drained, and its flood forced its way
UP through the ice where models had the bed frozen; an 85 m crater, 25 m ice blocks torn from the surface). Five built
places, a planned size and move each, and Data does the work in every one: the flat ice sheet, where he presses the
button on his survey station and the ice beside him blows apart (wide, crane); the rim of the new crater, where he lowers
a weighted line into the hole and it runs out of line (medium, reveal); a meltwater stream on the ice, where he sets a
yellow rubber duck on the water and the stream carries it down a hole in the ice (medium-wide, rack); the dark under the
ice, where he swings a pick at the frozen ground and it bounces off, then the trapped lake swells and cracks the ice
ceiling straight up (close, push); the flood at the surface, where water bursts out among ice blocks taller than the
camp hut, and the duck shoots up out of the crack into his hands (medium, orbit)."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
HOUSE = "2b90d4b8ffa64ace97c293b770d00e48"        # a scanned wooden house (models.json house 0): the camp hut
DUCK = "f1de4fc390db4266a509b9739350512a"         # a rubber duck (Sketchfab, ikki_3d, CC-BY)


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def ice_mat():
    """ice-sheet ice: blue-white, streaked with grey dust, veined deeper blue, bumped"""
    m = bpy.data.materials.get("sheet ice")
    if m: return m
    m = K.mat("sheet ice", "#C9E0EC", rough=0.22)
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
    E[0].position = 0.0; E[0].color = (*K.lin("#4F8DB4"), 1)
    E[1].position = 0.55; E[1].color = (*K.lin("#CFE6F2"), 1)
    e2 = E.new(0.85); e2.color = (*K.lin("#F0F6F9"), 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    dr = N.new("ShaderNodeValToRGB"); D2 = dr.color_ramp.elements
    D2[0].position = 0.62; D2[0].color = (0, 0, 0, 1); D2[1].position = 0.72; D2[1].color = (0.6, 0.6, 0.6, 1)
    L.new(wv.outputs["Fac"], dr.inputs["Fac"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    L.new(dr.outputs["Color"], mix.inputs[0]); L.new(ramp.outputs["Color"], mix.inputs[6]); mix.inputs[7].default_value = (*K.lin("#7C7670"), 1)
    L.new(mix.outputs[2], b.inputs["Base Color"])
    bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.6; bm.inputs["Distance"].default_value = 0.08
    L.new(nz.outputs["Fac"], bm.inputs["Height"]); L.new(bm.outputs["Normal"], b.inputs["Normal"])
    return m


def block(name, loc, r, rnd, squash=0.8):
    """a torn-up block of the ice sheet: angular, flat-faced, dust-streaked"""
    return FX.block(name, loc, r, ice_mat(), rnd, squash=squash)


def sheet(s, area, zfn=None, name="ice sheet", step=0.35):
    """the surface of the ice sheet: wind-packed snow over ice, faintly blue"""
    return s.ground("snow", area=area, zfn=zfn, relief=0.05, step=step, tint="#E4EEF4", name=name)


def horizon(s, y0=28.0, seed=0, rubble=(-14, 14, 3, 30), n=40):
    """what makes the ice sheet a PLACE: dark rock peaks (nunataks) poking through the ice far off, and wind-cut
    ridges of snow and broken ice scattered nearer"""
    s.ground("mountain", area=(-90, 90, y0, y0 + 50), zfn=lambda x, y: max(0.0, 16.0 * FX.fbm(x * 0.05, y * 0.04, seed + 1) + 4.0 * math.sin(x * 0.07 + seed)) * min(1.0, (y - y0) / 8.0) - 0.5,
             step=0.9, tint="#5B534D", name="far nunataks")
    rnd = random.Random(seed + 7)
    for k in range(n):
        x, y = rnd.uniform(*rubble[:2]), rnd.uniform(*rubble[2:])
        if abs(x) < 1.2 and y < 3.0: continue
        b = block(f"ice rubble {k}", (x, y, 0.02), rnd.uniform(0.08, 0.35), rnd, squash=0.5)
    for k in range(18):
        x, y = rnd.uniform(-30, 30), rnd.uniform(4, 40)
        o = K.box("sastrugi", (x, y, 0.03), (rnd.uniform(1.0, 3.0), rnd.uniform(0.15, 0.35), 0.08), _mat("sastrugi", "#EEF3F7", rough=0.8), bev=0.04)
        o.rotation_euler = (0, 0, RAD(20 + rnd.uniform(-8, 8)))


def melt(area, z, name="meltwater", col="#2F86B8", wave=0.15):
    """summer meltwater on the ice: deep clear blue"""
    return FX.water(area=area, z=z, col=col, wave=wave, rough=0.04, name=name)["water"]


def fly(s, o, p0, v, t0, t1, g=9.8, spin=(0, 0, 0), floor=None):
    """o is thrown from p0 at t0 (shares) with velocity v (m/s) and falls under gravity until t1 or the floor"""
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


def tripod(name, top, legs=0.62):
    """a surveyor's tripod: three aluminium legs to a head plate under `top`"""
    root = _E(name, loc=tuple(top))
    al = _mat("tripod aluminium", "#B9BEC2", rough=0.3, metal=0.9)
    for k in range(3):
        a = RAD(90 + 120 * k); foot = Vector((top.x + 0.22 * math.cos(a), top.y + 0.22 * math.sin(a), 0.0))
        mid = (top + foot) / 2; d = top - foot
        o = K.cyl(f"{name} leg", tuple(mid), 0.012, d.length, al, v=10, parent=root)
        o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    K.cyl(f"{name} head", (top.x, top.y, top.z - 0.01), 0.05, 0.02, _mat("tripod black", "#1E2022", rough=0.5), v=20, parent=root)
    return root


def alpha(m, a):
    try:
        bs = m.node_tree.nodes.get("Principled BSDF"); bs.inputs["Alpha"].default_value = a; m.blend_method = 'BLEND'
    except Exception:
        pass
    return m


def _keyscale(s, o, keys):
    """o's scale over the shot: [(t share, (sx, sy, sz))]"""
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def geyser(s, name, base, t0, h=8.0, r=0.7, rise=0.12, seed=0):
    """a column of water, foam and spray blasting straight up out of the ice: a white mist of spray (one volume) round
    a ragged core of small churning lumps of white water, spray thrown off it all the way up, and jagged chips of ice
    in it. Nothing in it is one smooth ball: every lump is small, rough and foam-white."""
    root = _E(name, loc=tuple(base))
    wm = _mat("geyser foam", "#F2F7FA", rough=0.85)
    cm = _mat("geyser water", "#A9D2E8", rough=0.15)
    rnd = random.Random(seed); n = 150
    for k in range(n):                                    # many small torn lumps of white water, wide and dense low, ragged up top
        u = rnd.random() ** 0.9; z = h * u; spread = r * (0.5 + 0.35 * u)
        rr = r * rnd.uniform(0.08, 0.2) * (1.0 - 0.4 * u)
        K.sph(f"{name} lump", (base.x + rnd.gauss(0, 0.5) * spread, base.y + rnd.gauss(0, 0.5) * spread, base.z + z), rr,
              cm if rnd.random() < 0.3 else wm, scale=(rnd.uniform(0.6, 1.3), rnd.uniform(0.6, 1.3), rnd.uniform(1.0, 2.4)), seg=8, ring=6, parent=root)
    _keyscale(s, root, [(0.0, (0.05, 0.05, 0.01)), (t0, (0.05, 0.05, 0.01)), (t0 + rise * 0.4, (0.9, 0.9, 0.5)), (t0 + rise, (1.0, 1.0, 1.0)),
                        (min(1.0, t0 + rise + 0.2), (1.08, 1.08, 1.04)), (1.0, (1.0, 1.0, 0.97))])
    s.appear(root, t0)
    T0 = s.T(t0); T1 = s.T(min(1.0, t0 + rise)); TE = s.T(1.0) + 1.0
    st = FX.steam(base=tuple(base), w=r * 1.6, h=h * 1.15, keys=[(0.0, 0.0), (T0, 0.0), (T1, 1.0), (TE, 1.0)], dens=3.0, seed=seed + 0.5, name=f"{name} spray", col=(1.0, 1.0, 1.0))
    s._caused = getattr(s, "_caused", set()) | {o.name for o in st["objects"]}
    for k in range(5):
        s.debris(base + Vector((0, 0, h * (0.4 + 0.12 * k))), 60, t0 + rise * 0.6 + 0.12 * k, wm, speed=3.0, size=(0.015, 0.05), seed=seed + 3 + k, spread=1.2, up=0.6, ground_z=base.z)
    s.dust(base + Vector((0, 0, 0.3)), t0, w=r * 4.0, h=h * 0.4, dur=3.0, col=(0.95, 0.97, 0.99), dens=2.0, seed=seed)
    s._caused = getattr(s, "_caused", set()) | {root.name}
    return root


def shot1():
    """FEELING: danger (the cold open). TECHNIQUE: WIDE (Data about 0.16 of the frame) on the flat ice sheet under a low
    Arctic sun; the lens cranes up as it goes, from his hands to what they seem to set off. Blocking: Data at his yellow
    survey station on its tripod, the ice sheet to dark peaks on the horizon, the blast to frame right behind him.
    Performance: he presses the station's button; the ice beside him swells into a dome, then bursts: thick slabs of
    the ice sheet tip up and are thrown, and a column of water roars straight up out of it; he throws up his arms, his
    tripod topples; he turns to us, alarmed. The cut: the hole the water came out of, to the crater in shot 2."""
    s = D.Shot(globals(), "ice_sheet_survey_camp_blast")
    s.sky("day", sun_az=-70, strength=1.0)
    s.hero(u=0.32, height=0.3, face_v=0.3, cam_h=0.22, yaw=-15)
    sheet(s, (-60, 60, -8, 50), zfn=lambda x, y: 0.06 * FX.fbm(x * 0.3, y * 0.3, 4))
    horizon(s, seed=1)
    hp = s.hand_point("R", (0.5, 0.85, -0.15), 0.0)
    od = s.hand_point("R", (0.5, 1.15, -0.15), 0.0) - hp; od.z = 0.0; od.normalize()     # out from him, past his hand
    bc = hp + od * 0.13                                    # the station stands just beyond his hand; only the button is under it
    tri = tripod("survey tripod", Vector((bc.x, bc.y, hp.z - 0.1)))
    K.box("survey station", (bc.x, bc.y, hp.z - 0.06), (0.14, 0.1, 0.08), _mat("station yellow", "#E2B521", rough=0.45), bev=0.01, parent=tri)
    K.box("station screen", (bc.x, bc.y - 0.051, hp.z - 0.055), (0.07, 0.004, 0.04), _mat("station screen", "#1E3440", rough=0.2, emit=0.4), bev=0.0, parent=tri)
    K.cyl("station antenna", (bc.x + 0.04, bc.y + 0.03, hp.z + 0.06), 0.006, 0.2, _mat("tripod black", "#1E2022"), v=8, parent=tri)
    K.box("station button plate", (hp.x + od.x * 0.035, hp.y + od.y * 0.035, hp.z - 0.03), (0.07, 0.06, 0.012), _mat("tripod black", "#1E2022"), bev=0.002, parent=tri)
    btn = K.cyl("station button", (hp.x, hp.y, hp.z - 0.017), 0.018, 0.012, _mat("button red", "#C8281E", rough=0.35), v=20)
    s.press(btn, [0.08], side="R", depth=0.006, lift=0.07, dur=0.06, back=0.3, lead=0.5)
    c = s.at(0.66, 7.5)                                   # the blast: frame right, behind him
    t_b = 0.2
    dome = FX.grid("ice dome", -2.6, 2.6, -2.6, 2.6, lambda x, y: 1.4 * math.exp(-(x * x + y * y) / 2.2) + 0.08 * FX.fbm(x, y, 2), ice_mat(), step=0.2)
    dome.location = (c.x, c.y, -0.05)
    _keyscale(s, dome, [(0.0, (1, 1, 0.3)), (0.05, (1, 1, 0.3)), (t_b, (1, 1, 1.0))])
    s.appear(dome, t_b + 0.01, show=False)
    s._caused = getattr(s, "_caused", set()) | {dome.name}
    hole = K.cyl("blast hole", (c.x, c.y, 0.005), 1.6, 0.02, _mat("hole dark", "#0E2B40", rough=0.1), v=40)
    s.appear(hole, t_b)
    rnd = random.Random(5); slabs = []
    away = math.atan2(c.y, c.x)
    for k in range(7):                                    # thick slabs of the ice sheet, tipped up and thrown
        a = away + rnd.uniform(-1.6, 1.6); r = rnd.uniform(0.6, 1.4)
        p0 = c + Vector((r * math.cos(a), r * math.sin(a), 0.4))
        b = block(f"ice slab {k}", tuple(p0), rnd.uniform(0.7, 1.1), rnd, squash=0.55)
        v = Vector((math.cos(a) * rnd.uniform(1.5, 3.0), math.sin(a) * rnd.uniform(1.0, 2.5), rnd.uniform(4.5, 7.5)))
        fly(s, b, p0, v, t_b, min(1.0, t_b + 0.55), spin=(rnd.uniform(-160, 160), rnd.uniform(-160, 160), rnd.uniform(-60, 60)), floor=0.3)
        s.appear(b, t_b); slabs.append(b)
    for k in range(9):                                    # the broken ice round the hole: thick slabs tipped up on end, their blue cut faces to us
        a = RAD(40 * k + rnd.uniform(-12, 12)); r = 1.9 + rnd.uniform(-0.2, 0.3)
        b = block(f"upturned slab {k}", (c.x + r * math.cos(a), c.y + r * math.sin(a), 0.35), rnd.uniform(0.55, 0.85), rnd, squash=1.5)
        b.rotation_euler = (math.sin(a) * 0.6, -math.cos(a) * 0.6, rnd.uniform(0, 3))
        s.appear(b, t_b); slabs.append(b)
    gy = geyser(s, "water column", Vector((c.x, c.y, 0.0)), t_b + 0.01, h=7.0, r=1.1, rise=0.12, seed=7)
    s.dust(c + Vector((0, 0, 0.6)), t_b + 0.02, w=3.4, h=2.6, dur=1.4, col=(0.93, 0.96, 0.98), dens=1.6)
    s.fall(tri, tuple(tri.location), tuple(tri.location), t_b + 0.12, t_b + 0.3, spin=(0, -80, 0))
    s.shake(t_b, amp=0.03, dur=0.7)
    s.act([(0.01, "look", btn), (0.02, "face", "determined"), (0.12, "look", dome, 0.5), (t_b + 0.05, "whoa", None, 0.6), (0.42, "turn", 25, 0.7),
           (t_b + 0.05, "face", "alarmed"), (0.78, "look", "lens", 0.6)])
    s.touch = ("ice slab:ice rubble", "ice rubble:ice rubble", "ice slab:sastrugi", "ice rubble:sastrugi", "ice slab:blast hole", "ice rubble:blast hole",
               "ice slab:far nunataks", "ice rubble:ice sheet", "sastrugi:ice sheet", "ice slab:ice sheet", "ice slab:ice slab", "ice dome:ice sheet",
               "ice dome:ice rubble", "ice dome:sastrugi", "water column:ice sheet", "water column:blast hole", "water column:ice slab", "water column:ice rubble",
               "geyser water:ice sheet", "geyser water:ice slab", "water column lump:water column lump", "blast hole:ice sheet",
               "survey tripod:ice sheet", "station button:survey station", "survey tripod:survey station", "station screen:survey station",
               "station antenna:survey station", "station button:survey tripod", "station button plate:survey station", "station button:station button plate",
               "station button plate:survey tripod", "survey station:ice sheet", "station button:ice sheet", "ice slab:water column lump", "ice dome:blast hole", "ice slab:upturned slab", "upturned slab:ice slab", "upturned slab:upturned slab", "upturned slab:upturned slab", "upturned slab:ice sheet", "ice sheet:upturned slab", "upturned slab:ice rubble", "ice rubble:upturned slab", "upturned slab:blast hole", "blast hole:upturned slab", "upturned slab:water column lump", "water column lump:upturned slab", "upturned slab:ice dome", "ice dome:upturned slab", "upturned slab:sastrugi", "sastrugi:upturned slab", "water column spray:ice sheet", "ice sheet:water column spray", "water column spray:upturned slab", "upturned slab:water column spray", "water column spray:ice slab", "ice slab:water column spray")
    s.happens("on the flat Greenland ice sheet he presses the button on his survey station; the ice beside him swells into a dome and bursts: thick slabs of ice are thrown and a column of water roars straight up out of the ice; his tripod topples",
              [dome, hole, gy] + slabs, 0.14, t_b + 0.5, moves=slabs + [dome, gy])
    s.crane(0.08, 1.0, 0.6, look=Vector((c.x * 0.6, c.y * 0.7, 2.0)))
    return s.done()


def shot2():
    """FEELING: wonder. TECHNIQUE: MEDIUM (about 0.36), a reveal: it opens semi-close on him at the lip and pulls way
    back to show the crater he stands on the edge of. Blocking: Data at the near lip, high, the crater falling away in
    front of him and across, torn blocks along its far rim, a satellite crossing the sky above. Performance (the gag):
    he works his reel, and on its line a ghost of a twenty-five storey tower lowers into the crater until its roof sits
    level with the rim; he looks to us, eyebrows up."""
    s = D.Shot(globals(), "crater_rim_uprooted_blocks")
    s.sky("day", sun_az=-110, strength=1.0)
    s.hero(u=0.3, height=0.16, face_v=0.36, cam_h=0.9, yaw=0)
    R, dep = 26.0, 85.0
    cx, cy = 6.0, R + 2.2
    def zf(x, y):
        r = math.hypot(x - cx, y - cy)
        if r < R - 6: return -dep + 3.0 * FX.fbm(x * 0.1, y * 0.1, 3)
        if r < R: return -dep * (1.0 - ((r - R + 6) / 6.0) ** 3) + 1.5 * FX.fbm(x * 0.2, y * 0.2, 5)
        return 0.06 * FX.fbm(x * 0.3, y * 0.3, 9)
    sheet(s, (-70, 80, -8, 75), zfn=zf, step=0.7, name="crater ice")
    s.ground("mountain", area=(-120, 120, 75, 140), zfn=lambda x, y: max(0.0, 22.0 * FX.fbm(x * 0.03, y * 0.03, 4)) * min(1.0, (y - 75) / 10.0), step=2.0,
             tint="#5B534D", name="far nunataks")
    pool = K.cyl("crater pool", (cx, cy, -dep + 2.0), R * 0.55, 0.4, _mat("crater pool", "#123F5C", rough=0.04), v=48)
    rnd = random.Random(17); rim = []
    for k in range(18):                                   # torn-up blocks standing round the far rim, big as buildings
        a = RAD(15 + 150 * k / 17); r = R + rnd.uniform(1.0, 5.0)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        b = block(f"rim block {k}", (x, y, 2.0), rnd.uniform(2.5, 5.0), rnd, squash=1.2)
        b.rotation_euler = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 3)); rim.append(b)
    for k in range(14):
        a = RAD(rnd.uniform(0, 360)); r = R * rnd.uniform(0.2, 0.7)
        block(f"floor block {k}", (cx + r * math.cos(a), cy + r * math.sin(a), -dep + 2.5), rnd.uniform(2.0, 4.0), rnd)
    # the tower: a plain grey twenty-five storey office block, a row of dark windows on every floor, lowered on his line
    tw = _E("ghost tower")
    gm = _mat("ghost tower concrete", "#A7ACB0", rough=0.7)
    fm = _mat("ghost tower windows", "#22313D", rough=0.08, metal=0.3)
    H, W = dep, 12.0
    K.box("ghost tower body", (0, 0, -H / 2), (W, W, H), gm, bev=0.15, parent=tw)
    for k in range(25):
        z = -H + (k + 0.55) * H / 25
        K.box("ghost tower floor", (0, 0, z), (W + 0.12, W + 0.12, H / 25 * 0.5), fm, bev=0.0, parent=tw)
    K.box("ghost tower roof", (0, 0, 0.3), (W * 0.5, W * 0.5, 0.6), gm, bev=0.05, parent=tw)
    s.move(tw, [(0.0, (cx, cy, H + 12), None), (0.12, (cx, cy, H + 12), None), (0.75, (cx, cy, 0.0), None), (1.0, (cx, cy, 0.0), None)], by="hand")
    s.act([(0.02, "turn", 30, 1.0)])                      # he turns to the crater first; his hands are placed on the turned body
    out = s.hand_point("R", (0.6, 0.75, 0.05), 0.2)
    reel = _E("line reel")
    K.cyl("reel drum", (0, 0, 0), 0.045, 0.05, _mat("reel orange", "#E0651E", rough=0.45), rot=(0, RAD(90), 0), v=24, parent=reel)
    K.cyl("reel spool", (0, 0, 0), 0.03, 0.055, _mat("reel line", "#F2E9D0", rough=0.7), rot=(0, RAD(90), 0), v=24, parent=reel)
    wind = s.hand_point("R", (0.65, 0.8, -0.05), 0.2)
    out0 = s.hand_point("R", (0.6, 0.75, 0.05), 0.0)
    s.handle(reel, [(0.0, out0), (0.2, out), (0.3, wind), (0.5, out), (0.75, wind), (0.85, out), (1.0, out)], side="R", back=None, both=False, under=0.0, lead=0.5)
    hook = _E("tower hook", parent=tw, loc=(0, 0, 0.2))
    s.tether("tower line", reel, hook, r=0.008, sag=0.0, n=4)
    sat = s.real("satellite", at=(-20.0, 60.0, 30.0), yaw=30, height=12.0, name="satellite")
    s.move(sat, [(0.0, (-20.0, 60.0, 30.0), (0, 0, 0)), (1.0, (14.0, 60.0, 33.0), (0, 0, 14))], ease=False, by="self")
    bm = _mat("scan beam", "#7FE0FF", rough=0.2, emit=3.0); alpha(bm, 0.25)
    try: bm.surface_render_method = 'BLENDED'
    except Exception: pass
    beam = bpy.data.objects.new("scan beam", bpy.data.meshes.new("scan beam"))
    bpy.context.collection.objects.link(beam)
    import bmesh
    bmm = bmesh.new(); bmesh.ops.create_cone(bmm, cap_ends=False, segments=24, radius1=0.4, radius2=R * 0.9, depth=1.0); bmm.to_mesh(beam.data); bmm.free()
    beam.data.materials.append(bm)
    sat_mid = Vector((-3.0, 60.0, 31.5)); hole_c = Vector((cx, cy, 0.0)); dv = hole_c - sat_mid
    beam.location = (sat_mid + hole_c) / 2; beam.scale = (1, 1, dv.length)
    beam.rotation_mode = 'QUATERNION'; beam.rotation_quaternion = dv.to_track_quat('Z', 'Y')
    s.appear(beam, 0.04)
    s.act([(0.02, "look", tw, 0.8), (0.04, "face", "determined"), (0.45, "look", tw, 0.8), (0.74, "face", "surprised", 0.8),
           (0.84, "look", "lens", 0.7), (0.9, "face", "wry")])
    s.touch = ("rim block:crater ice", "rim block:rim block", "floor block:crater ice", "floor block:crater pool", "floor block:floor block",
               "crater pool:crater ice", "tower line:crater ice", "tower line:rim block", "reel spool:reel drum", "ghost tower:crater ice",
               "ghost tower body:crater ice", "ghost tower floor:crater ice", "ghost tower body:ghost tower floor", "ghost tower floor:ghost tower floor",
               "ghost tower roof sign:ghost tower body", "ghost tower roof sign:ghost tower floor", "ghost tower body:crater pool", "ghost tower floor:crater pool",
               "ghost tower body:floor block", "ghost tower floor:floor block", "ghost tower body:rim block", "ghost tower floor:rim block", "tower line:ghost tower body",
               "tower line:ghost tower floor", "far nunataks:crater ice", "rim block:far nunataks", "satellite:satellite", "scan beam:", "ghost tower roof:", "ghost tower windows:")
    s.happens("at the lip of a huge crater in the ice he works a reel, and on its line a grey twenty-five storey office tower lowers into the crater until its roof is level with the rim; a satellite overhead scans the crater with a beam",
              [tw, reel, sat] + rim, 0.12, 0.78, moves=[tw, reel])
    s.reveal(0.08, 0.5, tight=0.3)
    return s.done()


def shot3():
    """FEELING: mystery. TECHNIQUE: MEDIUM-WIDE (about 0.22), a rack from him down to the dark lake. Blocking: a
    CUTAWAY: the camera looks at the cut face of the ice sheet; Data stands on its top edge, the thick blue ice below
    him with a crack running down through it to a black lake under the ice, rock under that. Performance: meltwater
    from a stream on the surface trickles down the crack; he drops a yellow rubber duck into it and we watch the duck
    ride the water down the crack into the dark lake (its one job: it shows where the water goes); he looks down, then
    to us."""
    s = D.Shot(globals(), "meltwater_stream_moulin")
    s.sky("day", sun_az=-30, strength=1.05)
    s.hero(u=0.36, height=0.22, face_v=0.8, cam_h=0.12, yaw=-8)
    FY = -0.36                                            # the cut face of the ice, toward the lens
    sheet(s, (-30, 30, FY, 50), zfn=lambda x, y: 0.03 * FX.fbm(x * 0.4, y * 0.4, 6) if y > 0.5 else 0.0, step=0.25, name="stream ice")
    horizon(s, y0=22.0, seed=3, rubble=(-8, 10, 2.0, 18), n=24)
    ZI, ZL, ZR = -0.8, -1.15, -1.8                         # under the ice: the lake, then the rock
    K.box("ice cut", (0, 10.0 + FY, ZI / 2 - 0.02), (40.0, 20.0, -ZI), ice_mat(), bev=0.0)
    K.box("lake under the ice", (0.4, 10.0 + FY, (ZI + ZL) / 2), (9.0, 20.0, ZI - ZL), _mat("dark lake", "#0B2A3E", rough=0.05), bev=0.0)
    for x0, x1 in ((-20.0, -4.1), (4.9, 20.0)):
        K.box("ice to the bed", ((x0 + x1) / 2, 10.0 + FY, (ZI + ZL) / 2), (x1 - x0, 20.0, ZI - ZL), ice_mat(), bev=0.0)
    lm = _mat("ice layer", "#B9D6E8", rough=0.3); bm_ = _mat("ice bubble", "#E9F4FA", rough=0.1)
    rl = random.Random(4)
    for k in range(0):                                    # (no layer strips: they read as siding)
        zl = -0.15 - k * 0.19 + rl.uniform(-0.03, 0.03)
        o = K.box("ice layer", (0, FY - 0.005, zl), (40.0, 0.01, rl.uniform(0.01, 0.03)), lm, bev=0.0)
        o.rotation_euler = (0, rl.uniform(-0.02, 0.02), 0)
    for k in range(18):
        K.sph("ice bubble", (rl.uniform(-4, 4), FY - 0.006, rl.uniform(ZI + 0.05, -0.05)), rl.uniform(0.008, 0.025), bm_, seg=8, ring=6)
    K.box("bedrock", (0, 10.0 + FY, (ZL + ZR) / 2), (40.0, 20.0, ZL - ZR), FX.ph_mat("gray_rocks", scale=0.6, tint="#5E5852", name="bed rock face", bump=1.6), bev=0.0)
    s.act([(0.02, "turn", 20, 0.9)])                      # he turns to the crack first; his hands are placed on the turned body
    put = s.hand_point("R", (0.5, 0.95, -0.35), 0.3)
    cx0 = put.x
    rnd = random.Random(8); path = [Vector((cx0, FY - 0.03, 0.0))]
    cm = _mat("crack dark", "#0E3550", rough=0.2)
    z = 0.0; x = cx0
    while z > ZI + 0.05:                                  # the crack zig-zags down through the ice to the lake
        z = max(ZI, z - rnd.uniform(0.25, 0.4)); x = x + rnd.uniform(-0.18, 0.18)
        path.append(Vector((x, FY - 0.03, z)))
    for a, b in zip(path, path[1:]):
        mid = (a + b) / 2; d = b - a
        o = K.box("ice crack", tuple(mid), (0.05, 0.02, d.length + 0.04), cm, bev=0.0)
        o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    wm = _mat("trickle water", "#4FB8F0", rough=0.03, emit=1.2)
    sm = _mat("melt stream", "#3FA6E0", rough=0.02, emit=0.5)
    streams = []
    for j, (dx, ang) in enumerate(((0.0, 0.0), (-1.2, -28.0), (1.3, 24.0))):   # bright melt streams on the surface, all running into the crack
        L_ = 4.2; mid = Vector((cx0 + dx * 0.5 + math.sin(RAD(ang)) * L_ * 0.5, FY + 0.15 + L_ * 0.5, 0.012))
        o = K.box("surface melt stream", tuple(mid), (0.16, L_, 0.02), sm, bev=0.008)
        o.rotation_euler = (0, 0, RAD(-ang)); streams.append((o, Vector((mid.x + math.sin(RAD(ang)) * L_ * 0.5, mid.y + L_ * 0.5, 0.03))))
    drops = []; n = len(path) - 1; rd = random.Random(12)
    for k in range(60):                                   # the water runs along the streams, over the lip and down the crack, one gulp after another
        far = streams[k % 3][1]
        dp = K.sph("trickle", tuple(far), rd.uniform(0.045, 0.06), wm, seg=10, ring=6, scale=(1.0, 1.0, 2.6))
        t0 = 0.02 + 0.0145 * k
        keys = [(0.0, tuple(far), None), (t0, tuple(far), None), (t0 + 0.12, tuple(path[0] + Vector((0, 0.25, 0.04))), None), (t0 + 0.14, tuple(path[0]), None)]
        for j, p in enumerate(path[1:], 1):
            keys.append((min(1.0, t0 + 0.14 + 0.16 * j / n), tuple(p - Vector((0, 0.01, 0))), None))
        keys = [kk for kk in keys if kk[0] <= 1.0]
        if keys[-1][0] < 1.0: keys.append((1.0, tuple(path[-1] - Vector((0, 0.01, 0.15))), None))
        s.move(dp, keys, ease=False, by="water")
        drops.append(dp)
    lw = _E("lake filling", loc=(0.4, FY - 0.02, ZL))      # the lake under the ice fills: a glowing blue lens that widens and deepens
    K.box("filling lake", (0.4, 10.0 + FY - 0.02, (ZI + ZL) / 2), (8.8, 20.0, ZI - ZL), _mat("filling lake", "#1F86C8", rough=0.04, emit=0.8), bev=0.0, parent=lw)
    _keyscale(s, lw, [(0.0, (0.12, 1.0, 0.12)), (0.15, (0.12, 1.0, 0.12)), (0.85, (1.0, 1.0, 0.95)), (1.0, (1.0, 1.0, 1.0))])
    s._caused = getattr(s, "_caused", set()) | {"filling lake", lw.name}
    s.glow(Vector((0.4, FY - 0.4, (ZI + ZL) / 2)), power=60.0, col=(0.3, 0.7, 1.0), keys=[(0.0, 0.1), (0.15, 0.1), (0.85, 1.0), (1.0, 1.0)], r=0.8, name="lake glow")
    fl = _E("flashlight")                                 # his torch, pointed down the crack
    K.cyl("flashlight body", (0, 0, 0.05), 0.018, 0.13, _mat("torch yellow", "#E2B521", rough=0.4), v=14, parent=fl)
    K.cyl("flashlight lens", (0, 0, -0.018), 0.024, 0.012, _mat("torch lens", "#FFF4D0", rough=0.1, emit=6.0), v=14, parent=fl)
    ld = bpy.data.lights.new("flashlight beam", 'SPOT'); ld.energy = 25.0; ld.spot_size = RAD(35); ld.color = (1.0, 0.95, 0.85)
    lo = bpy.data.objects.new("flashlight beam", ld); bpy.context.collection.objects.link(lo); lo.parent = fl; lo.location = (0, 0, -0.03)
    show = s.hand_point("R", (0.55, 0.75, -0.1), 0.1)
    s.handle(fl, [(0.0, show), (0.1, show), (0.3, put), (1.0, put)], side="R", back=None, both=False, lead=0.6)
    s.act([(0.02, "look", Vector((cx0, 2.5, 0.0)), 0.6), (0.04, "face", "happy"), (0.3, "look", Vector((path[-1].x, FY, ZI)), 0.9), (0.6, "face", "worried"),
           (0.86, "look", "lens", 0.6)])
    s.touch = ("ice cut:stream ice", "lake under the ice:ice cut", "ice to the bed:ice cut", "ice to the bed:lake under the ice", "bedrock:ice cut",
               "bedrock:lake under the ice", "bedrock:ice to the bed", "ice crack:ice cut", "ice crack:ice crack", "filling lake:ice crack", "ice crack:filling lake", "filling lake:ice cut", "ice cut:filling lake", "filling lake:lake under the ice", "lake under the ice:filling lake", "filling lake:trickle", "trickle:filling lake", "trickle:ice crack", "ice crack:trickle", "trickle:ice cut", "ice cut:trickle", "trickle:lake under the ice", "lake under the ice:trickle", "trickle:stream ice", "stream ice:trickle", "trickle:surface melt stream", "surface melt stream:trickle", "trickle:trickle", "trickle:trickle", "surface melt stream:stream ice", "stream ice:surface melt stream", "surface melt stream:ice crack", "ice crack:surface melt stream", "surface melt stream:surface melt stream", "surface melt stream:surface melt stream", "surface melt stream:ice cut", "ice cut:surface melt stream", "trickle:bedrock", "bedrock:trickle", "filling lake:bedrock", "bedrock:filling lake", "filling lake:ice to the bed", "ice to the bed:filling lake", "ice bubble:ice cut", "ice cut:ice bubble", "ice bubble:filling lake", "filling lake:ice bubble", "ice bubble:ice crack", "ice crack:ice bubble", "trickle:ice bubble", "ice bubble:trickle", "ice rubble:stream ice", "ice rubble:ice rubble", "sastrugi:stream ice", "far nunataks:stream ice", "ice crack:stream ice",
               "ice rubble:sastrugi", "ice crack:lake under the ice", "flashlight lens:flashlight body")
    s.happens("a cutaway of the ice sheet in summer: bright melt streams run across the surface into a crack and the water pours down through the thick ice; at the bottom a glowing blue lake fills the dark under the ice; he shines his torch down the crack",
              drops + [lw], 0.04, 0.85, moves=drops + [lw])
    s.rack(0.45, 0.7, Vector((path[-1].x, FY, ZI - 0.3)))
    return s.done()


def shot4():
    """FEELING: dread. TECHNIQUE: CLOSE (about 0.45), a crane up from his pick to the crack. Blocking: Data on the
    frozen bed under the ice, a low ceiling of blue ice over him lit from above, the black lake rising beside him, a
    frost-white boulder of the frozen bed at his side. Performance: he brings a pick down on the frozen ground and it
    bounces off with a spark (frozen solid: the water cannot leak out); the trapped lake swells up round his ledge and
    one crack races straight up from the water through the ice ceiling; he looks up, then to us."""
    s = D.Shot(globals(), "under_ice_lake_cutaway")
    s.sky("overcast", sun_az=40, strength=0.15)
    s.hero(u=0.34, height=0.45, face_v=0.5, cam_h=0.45, yaw=22)
    s.ground("rock", area=(-20, 20, -6, 20), zfn=lambda x, y: 0.05 * FX.fbm(x * 0.8, y * 0.8, 2) - 0.6 * max(0.0, min(1.0, (x - 0.7) / 0.4)),
             relief=0.06, tint="#C9D3DA", name="frozen bed")
    lk = melt((0.5, 20, -6, 20), -0.45, name="under lake", col="#0A2233", wave=0.08)
    s.move(lk, [(0.0, (0, 0, 0), None), (0.4, (0, 0, 0), None), (0.85, (0, 0, 0.52), None), (1.0, (0, 0, 0.54), None)], by="water")
    ceil = FX.grid("ice ceiling", -12, 12, -1.5, 20, lambda x, y: -0.25 * FX.fbm(x * 0.4, y * 0.4, 12), ice_mat(), step=0.25)
    ceil.location = (0, 0, 1.4); ceil.rotation_euler = (RAD(180), 0, 0)
    for k in range(26):                                   # ice teeth all over the ceiling
        rr = random.Random(100 + k); x, y = rr.uniform(-5, 5), rr.uniform(1.5, 9.0)
        if abs(x) < 0.8 and y < 2.4: continue
        K.cyl("ice tooth", (x, y, 1.2 - rr.uniform(0, 0.1)), rr.uniform(0.04, 0.1), rr.uniform(0.3, 0.6), ice_mat(), v=7)
    back = FX.grid("ice back wall", -12, 12, 0.0, 5.0, lambda x, v: 0.4 * FX.fbm(x * 0.5, v * 0.5, 4), ice_mat(), step=0.2)
    back.rotation_euler = (RAD(90), 0, 0); back.location = (0, 9.0, -0.5)
    s.glow(Vector((-0.9, -1.0, 1.2)), power=140.0, col=(0.75, 0.88, 1.0), r=1.5, name="key light blue")
    s.glow(Vector((2.0, 7.5, 1.0)), power=400.0, col=(0.35, 0.7, 1.0), r=2.0, name="glow behind the ice")
    s.glow(Vector((0.4, 1.8, 1.25)), power=60.0, col=(0.55, 0.8, 1.0), r=1.2, name="light through the ice")
    S = s.hand_point("R", (0.5, 0.85, -0.55), 0.0)
    bould = FX.rocks(n=1, area=(S.x + 0.14, S.x + 0.141, S.y + 0.02, S.y + 0.021), size=(0.42, 0.42), seed=5, stones=0, name="frozen boulder", tint="#DCE6EE")["boulders"][0]
    FX.rocks(n=12, area=(-3.0, 0.6, 0.4, 5.0), size=(0.2, 0.6), seed=9, avoid=lambda x, y: abs(x) < 0.7 and y < 1.2, name="bed rock", tint="#C3CED6")
    pk = _E("pick")
    K.cyl("pick handle", (0, 0, 0.1), 0.011, 0.26, _mat("pick wood", "#8A5E36", rough=0.6), v=12, parent=pk)
    K.box("pick head", (0, 0, 0.23), (0.2, 0.025, 0.03), _mat("pick steel", "#5A6066", rough=0.35, metal=0.9), bev=0.006, parent=pk)
    t_hit = 0.3
    rest = s.hand_point("R", (0.45, 0.9, -0.45), 0.0); up = s.hand_point("R", (0.3, 1.1, -0.2), 0.0)
    bnc = S + Vector((0, 0, 0.12))                         # it CLANGS off the frozen bed and bounces back up, twice
    s.handle(pk, [(0.0, rest), (0.06, rest), (0.16, up), (0.22, S), (0.27, bnc), (t_hit, up), (0.36, S), (0.41, bnc), (0.5, rest), (1.0, rest)],
             side="R", back=None, both=False, under=0.0, lead=0.5)
    pk.rotation_mode = 'XYZ'
    for t, a in ((0.0, 30), (0.06, 30), (0.16, 45), (0.22, 80), (0.27, 60), (t_hit, 45), (0.36, 80), (0.41, 60), (0.5, 15), (1.0, 15)):
        pk.rotation_euler = (0, RAD(a), 0); pk.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s.flash(S + Vector((0.12, 0, 0.0)), 0.22, power=80.0, col=(1.0, 0.9, 0.7), dur=0.2, r=0.05, name="pick spark 1")
    s.flash(S + Vector((0.12, 0, 0.0)), 0.36, power=80.0, col=(1.0, 0.9, 0.7), dur=0.25, r=0.05, name="pick spark")
    s.debris(S + Vector((0.12, 0, 0.02)), 24, 0.36, _mat("frost chips", "#F4F8FB", rough=0.3), speed=1.0, size=(0.008, 0.02), seed=3, spread=1.0, up=0.6, ground_z=0.0)
    X0 = 1.45; crack = []; rnd = random.Random(8); x, z = X0, -0.2
    cm = _mat("ceiling crack", "#BDE7FF", rough=0.1, emit=6.0)
    while z < 1.45:                                       # one big jagged crack rips STRAIGHT up from the water through the ice, mid-frame
        nz = z + 0.16; nx = X0 + rnd.uniform(-0.14, 0.14)
        L_ = math.hypot(nx - x, 0.16)
        o = K.box("ceiling crack", ((x + nx) / 2, 2.2, (z + nz) / 2), (0.09, 0.06, L_ + 0.03), cm, bev=0.0)
        o.rotation_euler = (0, math.atan2(nx - x, 0.16), 0)
        s.appear(o, 0.6 + 0.2 * (z + 0.2) / 1.65); crack.append(o); x, z = nx, nz
    s.glow(Vector((X0, 2.0, 0.6)), power=120.0, col=(0.6, 0.85, 1.0), keys=[(0.0, 0.0), (0.6, 0.0), (0.8, 1.0), (1.0, 1.0)], r=0.4, name="crack light")
    bulge = FX.grid("lake bulge", -1.2, 1.2, -1.2, 1.2, lambda u, v: 0.5 * math.exp(-(u * u + v * v) / 0.5), _mat("bulge water", "#0C2A3E", rough=0.04), step=0.12)
    bulge.location = (X0, 2.2, -0.46)                      # the trapped water heaves up into a dome under the crack
    _keyscale(s, bulge, [(0.0, (1, 1, 0.02)), (0.42, (1, 1, 0.02)), (0.62, (1, 1, 1.0)), (0.7, (1.1, 1.1, 1.2)), (1.0, (1.1, 1.1, 1.1))])
    s._caused = getattr(s, "_caused", set()) | {bulge.name}
    bb = _mat("lake bubble", "#CFEFFF", rough=0.05, emit=1.0); rb = random.Random(31); bubbles = []
    for k in range(22):                                   # bubbles boil up through the swelling water
        bx, by = X0 + rb.uniform(-0.9, 0.9), 2.2 + rb.uniform(-0.8, 0.6)
        o = K.sph("lake bubble", (bx, by, -0.6), rb.uniform(0.02, 0.05), bb, seg=10, ring=6)
        t0 = 0.4 + rb.uniform(0, 0.45)
        s.move(o, [(0.0, (bx, by, -0.6), None), (t0, (bx, by, -0.6), None), (min(1.0, t0 + 0.12), (bx, by, 0.15), None), (1.0, (bx, by, 0.15), None)], ease=False, by="water")
        s.appear(o, t0); s.appear(o, min(1.0, t0 + 0.12), show=False); bubbles.append(o)
    s.shake(0.62, amp=0.015, dur=0.9)
    s.act([(0.02, "look", bould, 0.5), (0.04, "face", "determined"), (t_hit + 0.03, "face", "surprised", 0.8), (0.48, "look", lk, 0.7),
           (0.56, "turn", 52, 0.7), (0.6, "look", Vector((1.5, 2.6, 1.2)), 0.7), (0.64, "face", "alarmed"), (0.86, "look", "lens", 0.6)])
    s.touch = ("frozen boulder:frozen bed", "under lake:frozen bed", "ice ceiling:ice tooth", "ceiling crack:ice ceiling", "ceiling crack:under lake",
               "pick head:pick handle", "frost chips:frozen bed", "frost chips:frozen boulder", "ice tooth:under lake", "pick head:frozen boulder",
               "under lake:ice back wall", "ice back wall:frozen bed", "bed rock:frozen bed", "bed rock:under lake", "frozen boulder:under lake",
               "ceiling crack:ceiling crack", "ice tooth:ice ceiling", "ice tooth:ice back wall", "ceiling crack:ice back wall", "lake bulge:ceiling crack", "ceiling crack:lake bulge", "lake bulge:frozen bed", "frozen bed:lake bulge", "lake bulge:under lake", "under lake:lake bulge", "lake bubble:under lake", "under lake:lake bubble", "lake bubble:lake bulge", "lake bulge:lake bubble", "lake bubble:ceiling crack", "ceiling crack:lake bubble", "lake bubble:lake bubble", "lake bubble:lake bubble", "lake bulge:bed rock", "bed rock:lake bulge", "lake bubble:frozen bed", "frozen bed:lake bubble")
    s.happens("under the ice, in the dark, he brings a pick down on the frozen ground and it clangs off with a spark, twice: frozen solid; then the trapped lake heaves up into a dome, boiling with bubbles, and one big glowing crack rips straight up from the water through the ice ceiling",
              [lk, pk, bulge] + crack + bubbles, 0.08, 0.85, moves=[lk, pk, bulge] + bubbles)
    s.crane(0.45, 1.0, 0.22, look=Vector((1.05, 2.2, 0.7)))
    return s.done()


def shot5():
    """FEELING: epic. TECHNIQUE: MEDIUM (about 0.26), a slow orbit. Blocking: Data on the ice beside the camp hut, his
    alarm clock in his hand; behind them the flood bursts up out of a crack in a low roar of spray and spreads over the
    ice. Performance: a jagged block of the ice sheet TALLER THAN THE HUT is flung up out of the crack, turns over in
    the air and slams down right beside the hut, the two side by side for size; his alarm clock goes off in his hand,
    ringing harder; he holds it up to us: who is watching the next one?"""
    s = D.Shot(globals(), "flood_channel_scoured_ice")
    s.sky("day", sun_az=150, strength=1.0)
    s.hero(u=0.4, height=0.26, face_v=0.36, cam_h=0.3, yaw=-20)
    zf = lambda x, y: 0.06 * FX.fbm(x * 0.3, y * 0.3, 21) + 0.05 * max(0.0, 0.6 - math.hypot(x, y))
    sheet(s, (-50, 50, -8, 50), zfn=zf, name="flood ice")
    horizon(s, seed=5, rubble=(-10, 10, 1.5, 12), n=20)
    fx, fy = 4.5, 15.0                                   # the crack the flood bursts out of, well behind
    hut = s.real(HOUSE, at=(-2.8, 7.0, 0.0), yaw=160, height=3.0, name="camp hut")
    rnd = random.Random(29)
    for k in range(10):
        x, y = rnd.uniform(-12, 14), rnd.uniform(9, 24)
        block(f"broken block {k}", (x, y, 0.1), rnd.uniform(0.3, 0.8), rnd)
    sp = FX.steam(base=(fx, fy, 0.0), w=2.4, h=5.0, keys=[(0.0, 0.6), (s.T(0.08), 1.0), (s.T(1.0) + 1.0, 1.0)], dens=3.0, seed=3.5, name="flood spray", col=(1.0, 1.0, 1.0))
    s._caused = getattr(s, "_caused", set()) | {o.name for o in sp["objects"]}
    for k in range(4):
        s.debris(Vector((fx, fy, 1.5)), 50, 0.02 + 0.2 * k, _mat("geyser foam", "#F2F7FA", rough=0.85), speed=3.5, size=(0.02, 0.07), seed=40 + k, spread=1.2, up=0.9, ground_z=0.0)
    fl = K.cyl("surface flood", (fx, fy, 0.0), 3.0, 0.04, _mat("flood slush", "#7FB8D6", rough=0.08), v=40)
    _keyscale(s, fl, [(0.0, (0.5, 0.5, 1.0)), (1.0, (3.2, 3.2, 1.0))])
    s._caused = getattr(s, "_caused", set()) | {fl.name}
    # THE BLOCK: taller than the hut, flung out of the crack, over and down beside the hut
    big = block("flung block", (0, 0, 0), 2.4, rnd, squash=1.6)
    t0, t1 = 0.1, 0.42; land = Vector((0.9, 8.0, 2.2))
    p0 = Vector((fx, fy, 0.5)); dt = s.T(t1) - s.T(t0)
    v = (land - p0) / dt + Vector((0, 0, 0.5 * 9.8 * dt))
    fly(s, big, p0, v, t0, t1, spin=(0, 160, 30), floor=land.z)
    s.appear(big, t0)
    s.dust(land - Vector((0, 0, 1.6)), t1, w=4.0, h=2.2, dur=2.0, col=(0.95, 0.97, 0.99), dens=2.0, seed=8)
    s.debris(land - Vector((0, 0, 1.8)), 60, t1, ice_mat(), speed=3.0, size=(0.05, 0.2), seed=9, spread=1.4, up=0.7, ground_z=0.0)
    s.shake(t1, amp=0.035, dur=0.6)
    # his alarm clock, ringing in his hand
    from prop_kit import alarm_clock, ring
    ch = _E("clock holder")
    ac = alarm_clock("alarm clock", loc=(0, 0, 0.06), r=0.075, yaw=0.0, parent=ch)
    s.act([(0.02, "turn", 8, 1.0)])                      # he turns to the crack first; his hands are placed on the turned body
    low0 = s.hand_point("R", (0.5, 0.85, -0.4), 0.0)
    low = s.hand_point("R", (0.5, 0.85, -0.4), 0.3)
    show = s.hand_point("R", (0.8, 0.75, -0.05), 0.62)
    s.handle(ch, [(0.0, low0), (0.2, low), (0.55, low), (0.66, show), (1.0, show)], side="R", back=None, both=False, lead=0.8)
    root = ac["root"]; root.rotation_mode = 'XYZ'
    for f in range(1, s.NF + 1):
        t = (f - 1) / D.FPS
        a = ring(t, t0=s.T(0.2), amp_deg=6.0, hz=9.0) + ring(t, t0=s.T(t1), amp_deg=8.0, hz=13.0)
        root.rotation_euler = (0, a, 0); root.keyframe_insert("rotation_euler", frame=f)
    s.act([(0.06, "look", Vector((fx, fy, 3.0)), 0.9), (0.04, "face", "worried"), (0.2, "look", land, 0.9), (t1 + 0.02, "face", "alarmed"),
           (0.58, "look", show, 0.9), (0.76, "look", "lens", 1.2), (0.8, "face", "wry")])
    s.touch = ("broken block:flung block", "flung block:broken block", "flood ice:flung block", "flung block:flood ice", "flood ice:surface flood", "surface flood:flood ice", "flung block:ice rubble", "ice rubble:flung block", "flung block:surface flood", "surface flood:flung block", "ice rubble:surface flood", "surface flood:ice rubble", "sastrugi:flung block", "flung block:sastrugi", "surface flood:broken block", "broken block:surface flood", "surface flood:sastrugi", "sastrugi:surface flood", "broken block:flood ice", "flood ice:broken block", "broken block:ice rubble", "ice rubble:broken block", "broken block:broken block", "broken block:broken block", "broken block:sastrugi", "sastrugi:broken block", "camp hut:flood ice", "flood ice:camp hut", "camp hut:ice rubble", "ice rubble:camp hut", "camp hut:sastrugi", "sastrugi:camp hut", "flood spray:flood ice", "flood ice:flood spray", "flood spray:surface flood", "surface flood:flood spray", "flood spray:broken block", "broken block:flood spray", "flung block:camp hut", "camp hut:flung block", "ice rubble:flood ice", "flood ice:ice rubble", "ice rubble:ice rubble", "ice rubble:ice rubble", "sastrugi:flood ice", "flood ice:sastrugi", "ice rubble:sastrugi", "sastrugi:ice rubble", "far nunataks:surface flood", "surface flood:far nunataks", "surface flood:camp hut", "camp hut:surface flood", "alarm clock:clock holder")
    s.happens("the flood bursts up out of a crack in the ice and spreads; a jagged block of ice taller than the camp hut is flung out of the crack, turns over in the air and slams down right beside the hut; his alarm clock rings in his hand",
              [big, fl, root], 0.04, 0.85, moves=[big, fl, ch])
    s.orbit(0.0, 1.0, 24)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
