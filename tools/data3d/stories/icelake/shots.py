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
    """a column of water and slush blasting straight up out of the ice: lumps of white water stacked into a column that
    shoots up to `h` in `rise` of the shot, then roars on, with a little spray off its top"""
    root = _E(name, loc=tuple(base))
    wm = _mat("geyser water", "#E9F3F8", rough=0.3)
    cm = _mat("geyser core", "#9CC9E2", rough=0.1)
    rnd = random.Random(seed); n = 46
    for k in range(n):                                    # many ragged lumps of white water, wider and denser low, thinning to the top
        u = rnd.random() ** 0.8; z = h * u; spread = r * (0.55 - 0.25 * u)
        rr = r * rnd.uniform(0.22, 0.5) * (1.0 - 0.45 * u)
        K.sph(f"{name} lump", (base.x + rnd.uniform(-1, 1) * spread, base.y + rnd.uniform(-1, 1) * spread, base.z + z), rr,
              cm if rnd.random() < 0.25 else wm, scale=(rnd.uniform(0.8, 1.2), rnd.uniform(0.8, 1.2), rnd.uniform(1.2, 2.0)), seg=12, ring=8, parent=root)
    _keyscale(s, root, [(0.0, (0.05, 0.05, 0.01)), (t0, (0.05, 0.05, 0.01)), (t0 + rise * 0.4, (0.9, 0.9, 0.5)), (t0 + rise, (1.0, 1.0, 1.0)),
                        (min(1.0, t0 + rise + 0.2), (1.08, 1.08, 1.04)), (1.0, (1.0, 1.0, 0.97))])
    s.appear(root, t0)
    for k in range(3):
        s.debris(base + Vector((0, 0, h * 0.9)), 40, t0 + rise * 0.8 + 0.18 * k, wm, speed=2.5, size=(0.04, 0.12), seed=seed + 3 + k, spread=0.9, up=0.8, ground_z=base.z)
    s.dust(base + Vector((0, 0, 0.3)), t0, w=r * 3.5, h=h * 0.35, dur=3.0, col=(0.95, 0.97, 0.99), dens=1.2, seed=seed)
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
    s.hero(u=0.34, height=0.16, face_v=0.35, cam_h=0.3, yaw=-15)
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
    s.press(btn, [0.1], side="R", depth=0.006, lift=0.07, dur=0.06, back=0.5, lead=0.5)
    c = s.at(0.7, 9.0)                                    # the blast: frame right, behind him
    t_b = 0.34
    dome = FX.grid("ice dome", -2.6, 2.6, -2.6, 2.6, lambda x, y: 1.4 * math.exp(-(x * x + y * y) / 2.2) + 0.08 * FX.fbm(x, y, 2), ice_mat(), step=0.2)
    dome.location = (c.x, c.y, -0.05)
    _keyscale(s, dome, [(0.0, (1, 1, 0.02)), (0.14, (1, 1, 0.02)), (t_b, (1, 1, 1.0))])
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
    gy = geyser(s, "water column", Vector((c.x, c.y, 0.0)), t_b + 0.02, h=9.0, r=0.9, rise=0.14, seed=7)
    s.dust(c + Vector((0, 0, 0.6)), t_b + 0.02, w=3.4, h=2.6, dur=1.4, col=(0.93, 0.96, 0.98), dens=1.6)
    s.fall(tri, tuple(tri.location), tuple(tri.location), t_b + 0.12, t_b + 0.3, spin=(0, -80, 0))
    s.shake(t_b, amp=0.03, dur=0.7)
    s.act([(0.02, "look", btn), (0.04, "face", "determined"), (0.2, "look", dome, 0.5), (t_b + 0.02, "whoa", None, 0.6), (t_b + 0.06, "turn", 25, 0.5),
           (t_b + 0.05, "face", "alarmed"), (0.78, "look", "lens", 0.6)])
    s.touch = ("ice slab:ice rubble", "ice rubble:ice rubble", "ice slab:sastrugi", "ice rubble:sastrugi", "ice slab:blast hole", "ice rubble:blast hole",
               "ice slab:far nunataks", "ice rubble:ice sheet", "sastrugi:ice sheet", "ice slab:ice sheet", "ice slab:ice slab", "ice dome:ice sheet",
               "ice dome:ice rubble", "ice dome:sastrugi", "water column:ice sheet", "water column:blast hole", "water column:ice slab", "water column:ice rubble",
               "geyser water:ice sheet", "geyser water:ice slab", "water column lump:water column lump", "blast hole:ice sheet",
               "survey tripod:ice sheet", "station button:survey station", "survey tripod:survey station", "station screen:survey station",
               "station antenna:survey station", "station button:survey tripod", "station button plate:survey station", "station button:station button plate",
               "station button plate:survey tripod", "survey station:ice sheet", "station button:ice sheet", "ice slab:water column lump", "ice dome:blast hole")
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
    s.hero(u=0.3, height=0.36, face_v=0.34, cam_h=0.9, yaw=0)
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
    # the ghost tower: twenty-five storeys, glass-pale, lowered on his line
    tw = _E("ghost tower")
    gm = alpha(_mat("ghost tower glass", "#BFD8EA", rough=0.1), 0.22)
    try: gm.surface_render_method = 'BLENDED'
    except Exception: pass
    fm = _mat("ghost tower floor", "#2F5E7E", rough=0.4)
    H, W = dep, 12.0
    K.box("ghost tower body", (0, 0, -H / 2), (W, W, H), gm, bev=0.0, parent=tw)
    for k in range(26):
        K.box("ghost tower floor", (0, 0, -k * H / 25), (W + 0.3, W + 0.3, 0.35), fm, bev=0.0, parent=tw)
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
    sat = s.real("satellite", at=(-40.0, 120.0, 60.0), yaw=30, height=6.0, name="satellite")
    s.move(sat, [(0.0, (-40.0, 120.0, 60.0), (0, 0, 0)), (1.0, (30.0, 120.0, 66.0), (0, 0, 20))], ease=False, by="self")
    s.act([(0.02, "look", tw, 0.8), (0.04, "face", "determined"), (0.45, "look", tw, 0.8), (0.74, "face", "surprised", 0.8),
           (0.84, "look", "lens", 0.7), (0.9, "face", "wry")])
    s.touch = ("rim block:crater ice", "rim block:rim block", "floor block:crater ice", "floor block:crater pool", "floor block:floor block",
               "crater pool:crater ice", "tower line:crater ice", "tower line:rim block", "reel spool:reel drum", "ghost tower:crater ice",
               "ghost tower body:crater ice", "ghost tower floor:crater ice", "ghost tower body:ghost tower floor", "ghost tower floor:ghost tower floor",
               "ghost tower roof sign:ghost tower body", "ghost tower roof sign:ghost tower floor", "ghost tower body:crater pool", "ghost tower floor:crater pool",
               "ghost tower body:floor block", "ghost tower floor:floor block", "ghost tower body:rim block", "ghost tower floor:rim block", "tower line:ghost tower body",
               "tower line:ghost tower floor", "far nunataks:crater ice", "rim block:far nunataks", "satellite:satellite")
    s.happens("at the lip of a huge crater in the ice he works a reel, and on its line a ghost of a twenty-five storey tower lowers into the crater until its roof is level with the rim; a satellite crosses the sky",
              [tw, reel, sat] + rim, 0.12, 0.78, moves=[tw, reel])
    s.reveal(0.08, 0.5, tight=0.55)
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
    wm = _mat("trickle water", "#7FC6EA", rough=0.05, emit=0.3)
    drops = []
    for k in range(14):                                   # meltwater trickling down the crack, one drop after another
        dp = K.sph("trickle", tuple(path[0]), 0.03, wm, seg=10, ring=6)
        t0 = 0.02 + 0.065 * k; n = len(path) - 1
        keys = [(0.0, tuple(path[0]), None), (t0, tuple(path[0]), None)]
        for j, p in enumerate(path[1:], 1):
            keys.append((min(1.0, t0 + 0.22 * j / n), tuple(p - Vector((0, 0.01, 0))), None))
        if keys[-1][0] < 1.0: keys.append((1.0, tuple(path[-1] - Vector((0, 0.01, 0.15))), None))
        s.move(dp, keys, ease=False, by="water")
        drops.append(dp)
    strm = K.box("surface melt stream", (cx0, 2.0, 0.01), (0.22, 4.6, 0.03), _mat("melt stream", "#3A9AD0", rough=0.03), bev=0.01)
    duck = s.real(DUCK, at=(0, 0, 0), height=0.2, name="rubber duck")
    show = s.hand_point("R", (0.6, 0.7, -0.1), 0.1)
    t_rel = 0.3
    side_ = s.hand_point("R", (0.3, 0.75, -0.45), 0.5)
    s.handle(duck, [(0.0, show), (0.1, show), (t_rel, put), (0.5, side_), (1.0, side_)], side="R", back=None, both=False, lead=0.6)
    s.appear(duck, t_rel, show=False)
    twin = s.real(DUCK, at=(0, 0, 0), height=0.2, name="falling duck")
    s.appear(twin, t_rel)
    n = len(path) - 1
    keys = [(0.0, tuple(put), (0, 0, 0)), (t_rel, tuple(put), (0, 0, 0)), (t_rel + 0.05, tuple(path[0] + Vector((0, -0.08, 0.02))), (0, 0, 20))]
    for j, p in enumerate(path[1:], 1):
        keys.append((t_rel + 0.05 + 0.45 * j / n, tuple(p + Vector((0, -0.08, 0.0))), (0, 0, 20 + 40 * j)))
    keys.append((1.0, tuple(path[-1] + Vector((0.3, -0.08, -0.35))), (10, 0, 40 * n + 60)))
    s.move(twin, keys, ease=False, by="water")
    s.act([(0.02, "look", duck, 0.6), (0.04, "face", "happy"), (t_rel + 0.04, "look", twin, 0.9), (0.72, "face", "worried"),
           (0.86, "look", "lens", 0.6)])
    s.touch = ("ice cut:stream ice", "lake under the ice:ice cut", "ice to the bed:ice cut", "ice to the bed:lake under the ice", "bedrock:ice cut",
               "bedrock:lake under the ice", "bedrock:ice to the bed", "ice crack:ice cut", "ice crack:ice crack", "trickle:ice crack", "trickle:ice cut",
               "trickle:lake under the ice", "trickle:trickle", "surface melt stream:stream ice", "falling duck:ice crack", "falling duck:ice cut",
               "falling duck:lake under the ice", "falling duck:trickle", "ice rubble:stream ice", "ice rubble:ice rubble", "sastrugi:stream ice",
               "far nunataks:stream ice", "ice crack:stream ice", "trickle:stream ice", "falling duck:stream ice", "ice rubble:sastrugi",
               "surface melt stream:ice crack", "surface melt stream:trickle", "ice crack:lake under the ice", "trickle:bedrock", "ice layer:ice cut",
               "ice layer:ice crack", "ice layer:ice to the bed", "ice layer:lake under the ice", "ice bubble:ice cut", "ice bubble:ice crack", "ice bubble:ice layer",
               "trickle:ice layer", "trickle:ice bubble", "falling duck:ice layer", "falling duck:ice bubble", "ice layer:ice layer", "ice layer:bedrock",
               "ice bubble:lake under the ice", "ice bubble:ice to the bed")
    s.happens("a cutaway of the ice sheet: meltwater from the surface trickles down a crack through the thick ice into a dark lake under it; he drops a yellow rubber duck in and it rides the water down the crack into the lake",
              [twin] + drops, t_rel, 0.85, moves=[twin] + drops)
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
    s.hero(u=0.3, height=0.45, face_v=0.5, cam_h=0.45, yaw=22)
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
    s.handle(pk, [(0.0, rest), (0.08, rest), (0.22, up), (t_hit, S), (0.4, S), (0.46, S + Vector((0, 0, 0.07))), (0.56, rest), (1.0, rest)],
             side="R", back=None, both=False, under=0.0, lead=0.5)
    pk.rotation_mode = 'XYZ'
    for t, a in ((0.0, 30), (0.08, 30), (0.22, 45), (t_hit, 80), (0.4, 80), (0.46, 55), (0.56, 15), (1.0, 15)):
        pk.rotation_euler = (0, RAD(a), 0); pk.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s.flash(S + Vector((0.12, 0, 0.0)), t_hit, power=80.0, col=(1.0, 0.9, 0.7), dur=0.25, r=0.05, name="pick spark")
    s.debris(S + Vector((0.12, 0, 0.02)), 24, t_hit, _mat("frost chips", "#F4F8FB", rough=0.3), speed=1.0, size=(0.008, 0.02), seed=3, spread=1.0, up=0.6, ground_z=0.0)
    crack = []; rnd = random.Random(8); x, z = 1.5, 0.0
    cm = _mat("ceiling crack", "#BDE7FF", rough=0.1, emit=4.0)
    while z < 1.45:                                       # one crack races STRAIGHT up from the water through the ice
        nz = z + 0.12; nx = 1.5 + rnd.uniform(-0.05, 0.05)
        o = K.box("ceiling crack", ((x + nx) / 2, 2.6, (z + nz) / 2), (0.04, 0.04, 0.13), cm, bev=0.0)
        o.rotation_euler = (0, math.atan2(nx - x, 0.12), 0)
        s.appear(o, 0.6 + 0.2 * z / 1.45); crack.append(o); x, z = nx, nz
    s.shake(0.62, amp=0.015, dur=0.9)
    s.act([(0.02, "look", bould, 0.5), (0.04, "face", "determined"), (t_hit + 0.03, "face", "surprised", 0.8), (0.48, "look", lk, 0.7),
           (0.56, "turn", 52, 0.7), (0.6, "look", Vector((1.5, 2.6, 1.2)), 0.7), (0.64, "face", "alarmed"), (0.86, "look", "lens", 0.6)])
    s.touch = ("frozen boulder:frozen bed", "under lake:frozen bed", "ice ceiling:ice tooth", "ceiling crack:ice ceiling", "ceiling crack:under lake",
               "pick head:pick handle", "frost chips:frozen bed", "frost chips:frozen boulder", "ice tooth:under lake", "pick head:frozen boulder",
               "under lake:ice back wall", "ice back wall:frozen bed", "bed rock:frozen bed", "bed rock:under lake", "frozen boulder:under lake",
               "ceiling crack:ceiling crack", "ice tooth:ice ceiling", "ice tooth:ice back wall", "ceiling crack:ice back wall")
    s.happens("under the ice, in the dark, he brings a pick down on the frozen ground and it bounces off with a spark; then the black lake beside him swells up and one glowing crack races straight up from the water through the ice ceiling",
              [lk, pk] + crack, 0.08, 0.85, moves=[lk, pk])
    s.crane(0.45, 1.0, 0.22, look=Vector((1.3, 2.6, 0.9)))
    return s.done()


def shot5():
    """FEELING: epic. TECHNIQUE: MEDIUM (about 0.26), a slow orbit. Blocking: Data on the ice beside the camp hut;
    behind them the flood bursts up out of a crack in a column of water; a slab of the ice sheet taller than the hut
    heaves up out of the ice beside it and topples. Performance: the yellow duck from shot 3 shoots up out of the
    column, arcs over, and he catches it; he holds it up to us, wry."""
    s = D.Shot(globals(), "flood_channel_scoured_ice")
    s.sky("day", sun_az=150, strength=1.0)
    s.hero(u=0.4, height=0.26, face_v=0.36, cam_h=0.3, yaw=-20)
    zf = lambda x, y: 0.06 * FX.fbm(x * 0.3, y * 0.3, 21) + 0.05 * max(0.0, 0.6 - math.hypot(x, y))
    sheet(s, (-50, 50, -8, 50), zfn=zf, name="flood ice")
    horizon(s, seed=5, rubble=(-10, 10, 1.5, 12), n=20)
    fx, fy = 2.2, 6.5                                    # the column
    hut = s.real(HOUSE, at=(-2.6, 5.0, 0.0), yaw=160, height=3.0, name="camp hut")
    rnd = random.Random(29); tall = []
    for k, (x, y, r) in enumerate(((-8.0, 12.0, 2.8), (9.0, 13.0, 2.2), (-14.0, 16.0, 3.0))):
        b = block(f"torn block {k}", (x, y, r * 0.9), r, rnd, squash=1.6)
        b.rotation_euler = (rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), rnd.uniform(0, 3)); tall.append(b)
    hv = _E("heave pivot", loc=(0.6, 10.5, 0.0))           # one slab of the ice sheet, taller than the hut, heaves up and topples
    slab = block("heaved slab", (0.6, 10.5, 2.4), 2.6, rnd, squash=1.7)
    mw = slab.matrix_world.copy(); slab.parent = hv; slab.matrix_world = mw
    s.move(hv, [(0.0, (0.6, 10.5, -4.6), (0, 0, 0)), (0.12, (0.6, 10.5, -4.6), (0, 0, 0)), (0.4, (0.6, 10.5, 0.0), (0, 8, 0)),
                (0.55, (0.6, 10.5, 0.2), (0, 12, 0)), (0.85, (-0.2, 10.5, 0.0), (0, -78, 0)), (1.0, (-0.3, 10.5, -0.1), (0, -84, 0))], by="water")
    for k in range(12):
        x, y = rnd.uniform(-12, 12), rnd.uniform(4, 22)
        block(f"broken block {k}", (x, y, 0.1), rnd.uniform(0.3, 0.8), rnd)
    gy = geyser(s, "flood column", Vector((fx, fy, 0.0)), 0.0, h=8.0, r=0.8, rise=0.08, seed=11)
    fl = K.cyl("surface flood", (fx, fy, 0.0), 3.0, 0.04, _mat("flood slush", "#7FB8D6", rough=0.08), v=40)
    _keyscale(s, fl, [(0.0, (0.3, 0.3, 1.0)), (1.0, (2.2, 2.2, 1.0))])
    s._caused = getattr(s, "_caused", set()) | {fl.name}
    s.dust(Vector((fx, fy, 1.0)), 0.0, w=2.4, h=3.0, dur=4.0, col=(0.94, 0.97, 0.99), dens=1.0)
    duck = s.real(DUCK, at=(0, 0, 0), height=0.2, name="rubber duck")
    s.act([(0.12, "turn", 12, 1.0)])                      # he turns to the column first; his hands are placed on the turned body
    catch = s.hand_point("R", (0.5, 0.75, 0.35), 0.55)
    hold = catch + Vector((0, 0, -0.1))
    t_c = 0.55
    top = Vector(((fx + catch.x) / 2, (fy + catch.y) / 2, 9.5))
    s.move(duck, [(0.0, (fx, fy, -0.4), (0, 0, 0)), (0.25, (fx, fy, -0.4), (0, 0, 0)), (0.33, (fx, fy, 8.0), (90, 0, 40)),
                  (0.44, tuple(top), (220, 0, 90)), (t_c, tuple(catch), (360, 0, 120))], ease=False, by="water")
    s.handle(duck, [(t_c, catch), (0.82, hold), (1.0, hold)], side="R", back=None, both=False, lead=1.1)
    s.act([(0.02, "look", Vector((fx, fy, 3.0)), 0.8), (0.04, "face", "worried"), (0.3, "look", duck, 0.4), (0.36, "face", "surprised"),
           (0.62, "look", "lens", 1.3), (0.76, "face", "wry")])
    s.touch = ("surface flood:far nunataks", "surface flood:ice rubble", "surface flood:sastrugi", "ice rubble:flood ice", "ice rubble:ice rubble",
               "sastrugi:flood ice", "torn block:ice rubble", "broken block:ice rubble", "torn block:sastrugi", "broken block:sastrugi", "camp hut:ice rubble", "camp hut:sastrugi",
               "torn block:flood ice", "torn block:surface flood", "broken block:flood ice", "broken block:surface flood", "broken block:broken block",
               "camp hut:flood ice", "camp hut:surface flood", "rubber duck:surface flood", "rubber duck:flood ice", "torn block:torn block", "surface flood:flood ice",
               "broken block:torn block", "heaved slab:flood ice", "heaved slab:surface flood", "heaved slab:ice rubble", "heaved slab:sastrugi", "heaved slab:broken block",
               "flood column:flood ice", "flood column:surface flood", "flood column lump:flood column lump", "rubber duck:flood column lump", "flood column lump:flood ice",
               "flood column lump:surface flood", "flood column lump:ice rubble", "geyser water:flood ice", "geyser water:surface flood", "heaved slab:camp hut",
               "flood column lump:heaved slab", "flood column lump:broken block")
    s.happens("the flood bursts up out of the ice in a roaring column and spreads; a slab of the ice sheet taller than the camp hut heaves up beside it and topples; the yellow rubber duck shoots up out of the column and he catches it",
              [duck, fl, gy, slab], 0.0, 0.85, moves=[duck, fl, hv])
    s.orbit(0.0, 1.0, 24)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
