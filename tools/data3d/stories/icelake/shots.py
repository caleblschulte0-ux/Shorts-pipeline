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


def shot1():
    """FEELING: danger (the cold open). TECHNIQUE: WIDE (Data about 0.16 of the frame) on the flat ice sheet under a low
    Arctic sun; the lens cranes up as it goes, from his hands to what they seem to set off. Blocking: Data at his yellow
    survey station on its tripod, flat white ice to the horizon, the blast to frame right and behind him. Performance:
    he presses the station's button; a beat later the ice beside him splits and blows apart, blocks and water blasting
    up; he throws up his arms, his tripod topples over; he turns to us, alarmed. The cut: the hole in the ice to the
    crater in shot 2."""
    s = D.Shot(globals(), "ice_sheet_survey_camp_blast")
    s.sky("day", sun_az=-70, strength=1.0)
    s.hero(u=0.34, height=0.16, face_v=0.35, cam_h=0.3, yaw=-15)
    sheet(s, (-60, 60, -8, 50), zfn=lambda x, y: 0.06 * FX.fbm(x * 0.3, y * 0.3, 4))
    horizon(s, seed=1)
    hp = s.hand_point("R", (0.5, 0.85, -0.15), 0.0)
    od = s.hand_point("R", (0.5, 1.15, -0.15), 0.0) - hp; od.z = 0.0; od.normalize()     # out from him, past his hand
    bc = hp + od * 0.13                                    # the station stands just beyond his hand; only the button is under it
    tri = tripod("survey tripod", Vector((bc.x, bc.y, hp.z - 0.1)))
    box = K.box("survey station", (bc.x, bc.y, hp.z - 0.06), (0.14, 0.1, 0.08), _mat("station yellow", "#E2B521", rough=0.45), bev=0.01, parent=tri)
    K.box("station screen", (bc.x, bc.y - 0.051, hp.z - 0.055), (0.07, 0.004, 0.04), _mat("station screen", "#1E3440", rough=0.2, emit=0.4), bev=0.0, parent=tri)
    K.cyl("station antenna", (bc.x + 0.04, bc.y + 0.03, hp.z + 0.06), 0.006, 0.2, _mat("tripod black", "#1E2022"), v=8, parent=tri)
    K.box("station button plate", (hp.x + od.x * 0.035, hp.y + od.y * 0.035, hp.z - 0.03), (0.07, 0.06, 0.012), _mat("tripod black", "#1E2022"), bev=0.002, parent=tri)
    btn = K.cyl("station button", (hp.x, hp.y, hp.z - 0.017), 0.018, 0.012, _mat("button red", "#C8281E", rough=0.35), v=20)
    s.press(btn, [0.1], side="R", depth=0.006, lift=0.07, dur=0.06, back=0.5, lead=0.5)
    c = s.at(0.72, 7.0)                                   # the blast: frame right, behind him
    t_b = 0.3
    crack = []
    rnd = random.Random(5)
    for k in range(9):                                    # the crack runs across the ice toward the blast before it goes
        q = c + Vector((rnd.uniform(-1.6, 1.6), rnd.uniform(-1.2, 1.2), 0.01))
        o = K.box("ice crack", tuple(q), (rnd.uniform(0.5, 1.2), 0.06, 0.03), _mat("crack blue", "#174A6E", rough=0.3), bev=0.0)
        o.rotation_euler = (0, 0, rnd.uniform(0, 3.1)); s.appear(o, 0.18 + 0.012 * k); crack.append(o)
    hole = K.cyl("blast hole", (c.x, c.y, 0.005), 1.3, 0.02, _mat("hole dark", "#0E2B40", rough=0.1), v=40)
    s.appear(hole, t_b)
    blocks = []
    for k in range(14):
        away = math.atan2(c.y, c.x); a = away + rnd.uniform(-1.3, 1.3); r = rnd.uniform(0.2, 1.1)    # thrown away from him
        p0 = c + Vector((r * math.cos(a), r * math.sin(a), 0.2))
        b = block(f"blast block {k}", tuple(p0), rnd.uniform(0.25, 0.6), rnd)
        v = Vector((math.cos(a) * rnd.uniform(1.0, 3.0), math.sin(a) * rnd.uniform(0.6, 2.0), rnd.uniform(5.5, 9.0)))
        fly(s, b, p0, v, t_b, min(1.0, t_b + 0.62), spin=(rnd.uniform(-200, 200), rnd.uniform(-200, 200), rnd.uniform(-90, 90)), floor=0.2)
        blocks.append(b)
    spray = _mat("blast water", "#EAF5FA", rough=0.05)
    for k in range(6):
        s.debris(c + Vector((0, 0, 0.3)), 90, t_b + 0.03 * k, spray, speed=6.5, size=(0.06, 0.18), seed=10 + k, spread=0.7, up=2.6, ground_z=0.0)
    s.debris(c + Vector((0, 0, 0.3)), 50, t_b, ice_mat(), speed=4.0, size=(0.05, 0.14), seed=30, spread=1.4, up=1.6, ground_z=0.0)
    s.dust(c + Vector((0, 0, 0.2)), t_b + 0.02, w=3.0, h=3.2, dur=1.6, col=(0.93, 0.96, 0.98), dens=2.0)
    s.fall(tri, tuple(tri.location), tuple(tri.location), t_b + 0.12, t_b + 0.3, spin=(0, -80, 0))
    s.shake(t_b, amp=0.03, dur=0.7)
    s.act([(0.02, "look", btn), (0.04, "face", "determined"), (t_b + 0.02, "whoa", None, 0.6), (t_b + 0.06, "turn", 25, 0.5), (t_b + 0.03, "look", hole, 0.5),
           (t_b + 0.05, "face", "alarmed"), (0.78, "look", "lens", 0.6)])
    s.touch = ("blast block:ice rubble", "ice rubble:ice rubble", "blast block:sastrugi", "ice rubble:sastrugi", "blast block:blast hole", "ice rubble:blast hole",
               "blast block:far nunataks", "ice rubble:ice sheet", "sastrugi:ice sheet", "blast block:ice sheet", "blast block:blast block", "blast block:blast flood", "blast flood:ice sheet", "blast hole:ice sheet",
               "ice crack:ice sheet", "ice crack:blast flood", "blast hole:blast flood", "survey tripod:ice sheet", "blast water:ice sheet",
               "blast water:blast flood", "station button:survey station", "survey tripod:survey station", "station screen:survey station",
               "station antenna:survey station", "station button:survey tripod", "station button plate:survey station", "station button:station button plate", "station button plate:survey tripod", "survey station:ice sheet", "station button:ice sheet")
    s.happens("on the flat Greenland ice sheet he presses the button on his survey station and the ice beside him cracks and blows apart: blocks of ice and water blast up out of a hole and his tripod topples",
              [hole] + blocks + crack, t_b - 0.12, t_b + 0.5, moves=blocks)
    s.crane(0.08, 1.0, 0.55, look=Vector((c.x * 0.6, c.y * 0.7, 1.2)))
    return s.done()


def crater_fn(cx, cy, R, depth):
    """the crater: flat ice to its lip, a steep broken wall, a deep floor"""
    def z(x, y):
        r = math.hypot(x - cx, (y - cy) * 0.8)
        rough = 0.05 * FX.fbm(x * 0.3, y * 0.3, 9)
        if r < R: return -depth + 0.6 * FX.fbm(x * 0.4, y * 0.4, 3)
        if r < R + 1.2: return -depth * (1.0 - ((r - R) / 1.2) ** 0.4) + rough
        return rough + 0.15 * max(0.0, r - R - 6) * 0.05
    return z


def shot2():
    """FEELING: wonder. TECHNIQUE: MEDIUM (about 0.36), a reveal: it opens semi-close on him at the lip and pulls way
    back to show the crater he is standing on the edge of, its far wall lined with standing blocks. Blocking: Data at
    the near lip, the crater falling away in front of him, broken blocks along its rim. Performance: he holds a reel out
    over the edge and the weighted line pays out down into the dark; the line runs to its end and the reel jerks his arm;
    he looks to us, eyebrows up."""
    s = D.Shot(globals(), "crater_rim_uprooted_blocks")
    s.sky("day", sun_az=-110, strength=1.0)
    s.hero(u=0.3, height=0.36, face_v=0.5, cam_h=1.2, yaw=35)
    cx, cy, R, dep = 2.6, 8.5, 6.0, 9.0
    zf = crater_fn(cx, cy, R, dep)
    sheet(s, (-40, 40, -8, 50), zfn=zf, step=0.3, name="crater ice")
    floor = K.cyl("crater pool", (cx, cy, -dep + 0.75), R * 0.75, 0.1, _mat("crater pool", "#123F5C", rough=0.04), v=48)
    horizon(s, y0=30.0, seed=2, rubble=(-10, 10, 0.5, 3.0), n=14)
    rnd = random.Random(17); rim = []
    for k in range(16):                                   # torn-up blocks standing round the far rim
        a = RAD(20 + 140 * k / 15); r = R + rnd.uniform(0.6, 2.2)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a) / 0.8
        b = block(f"rim block {k}", (x, y, zf(x, y) + 0.5), rnd.uniform(0.7, 1.6), rnd, squash=1.3)
        b.rotation_euler = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 3)); rim.append(b)
    for k in range(10):                                   # and fallen ones down the walls
        a = RAD(rnd.uniform(0, 360)); r = R * rnd.uniform(0.3, 0.95)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a) / 0.8
        block(f"floor block {k}", (x, y, -dep + 0.6), rnd.uniform(0.5, 1.2), rnd)
    hp0 = s.hand_point("R", "out", 0.0)
    reel = _E("line reel")
    K.cyl("reel drum", (0, 0, 0), 0.045, 0.05, _mat("reel orange", "#E0651E", rough=0.45), rot=(0, RAD(90), 0), v=24, parent=reel)
    K.cyl("reel spool", (0, 0, 0), 0.03, 0.055, _mat("reel line", "#F2E9D0", rough=0.7), rot=(0, RAD(90), 0), v=24, parent=reel)
    out = s.hand_point("R", (0.6, 0.75, 0.05), 0.0)
    jerk = s.hand_point("R", (0.85, 0.6, -0.15), 0.0)
    s.handle(reel, [(0.0, out), (0.62, out), (0.66, jerk), (0.74, out), (1.0, out)], side="R", back=None, both=False, under=0.0, lead=0.5)
    wt = K.cyl("plumb weight", (0, 0, 0), 0.03, 0.08, _mat("weight brass", "#B08A3C", rough=0.3, metal=0.9), v=16)
    p_top = Vector((out.x + 0.25, out.y + 0.9, out.z - 0.3))
    s.move(wt, [(0.0, tuple(p_top), None), (0.08, tuple(p_top), None), (0.62, (p_top.x + 0.6, p_top.y + 1.6, -dep * 0.55), None),
                (0.66, (p_top.x + 0.6, p_top.y + 1.6, -dep * 0.52), None), (0.74, (p_top.x + 0.6, p_top.y + 1.6, -dep * 0.55), None),
                (1.0, (p_top.x + 0.6, p_top.y + 1.6, -dep * 0.55), None)], by="hand")
    s.tether("survey line", reel, wt, r=0.004, sag=0.0, b_at=(0, 0, 0.04), n=6)
    s.act([(0.02, "look", wt, 0.8), (0.04, "face", "determined"), (0.4, "look", wt, 0.8), (0.64, "face", "surprised", 0.8), (0.74, "turn", 62, 1.1),
           (0.8, "look", "lens", 0.7), (0.84, "face", "wry")])
    s.touch = ("rim block:crater ice", "rim block:rim block", "floor block:crater ice", "floor block:crater pool", "floor block:floor block",
               "crater pool:crater ice", "survey line:crater ice", "plumb weight:crater ice", "survey line:rim block", "reel spool:reel drum")
    s.happens("at the lip of a huge new crater in the ice he holds a reel out over the edge and the weighted line pays out down into it, until it runs out and jerks his arm; torn-up blocks of ice stand round the rim",
              [wt, reel] + rim, 0.08, 0.74, moves=[wt, reel])
    s.reveal(0.1, 0.55, tight=0.55)
    return s.done()


def shot3():
    """FEELING: mystery. TECHNIQUE: MEDIUM-WIDE (about 0.22), a rack: focus on him, then pulled to the hole in the ice
    as the duck goes down it. Blocking: Data on the bank of a blue meltwater stream cut into the ice; the stream runs
    past him to a round black hole (a moulin) in frame right middle distance, roaring down into it. Performance: he sets
    a yellow rubber duck on the water; the stream carries it off, it circles the lip and vanishes down the hole; he
    looks to us, worried. The cut: down into the dark, to the dark under the ice in shot 4."""
    s = D.Shot(globals(), "meltwater_stream_moulin")
    s.sky("day", sun_az=-30, strength=1.05)
    s.hero(u=0.3, height=0.22, face_v=0.34, cam_h=0.3, yaw=20)
    _p = s.hand_point("R", (0.5, 0.95, -0.35), 0.0)
    mx, my = _p.x + 0.06, 3.2                            # the stream runs past his hand, up to the moulin
    def zf(x, y):
        z = 0.05 * FX.fbm(x * 0.4, y * 0.4, 6)
        dch = abs(x - mx) if -0.5 < y < my else 9.0
        if dch < 0.32: z -= 0.2 * (1 - (dch / 0.32) ** 2)
        r = math.hypot(x - mx, y - my)
        if r < 1.3: z -= 1.5 * (1 - r / 1.3) ** 0.5
        return z
    sheet(s, (-12, 12, -8, 14), zfn=zf, step=0.08, name="stream ice")
    sheet(s, (-60, 60, 14, 16), zfn=lambda x, y: 0.05 * FX.fbm(x * 0.4, y * 0.4, 6), step=0.6, name="far ice")
    horizon(s, y0=15.0, seed=3, rubble=(-8, 10, 1.0, 14), n=30)
    hole = K.cyl("moulin dark", (mx, my, -0.75), 0.95, 1.3, _mat("moulin dark", "#06131E", rough=0.2), v=32)
    ch = melt((mx - 0.2, mx + 0.2, -0.5, my - 0.9), -0.11, name="melt stream", col="#1F6E9C", wave=0.25)
    wm = _mat("falling melt", "#D6EEF8", rough=0.05)
    lip = Vector((mx, my - 0.9, -0.14))
    for k in range(10):
        s.debris(lip, 40, 0.02 + 0.095 * k, wm, speed=0.5, size=(0.03, 0.07), seed=40 + k, spread=0.25, up=0.05, ground_z=-1.2)
    for k, (x, y) in enumerate(((-6, 18), (7, 22), (-14, 30), (12, 34), (2, 40))):          # other melt lakes on the ice, far off
        melt((x - 2.5, x + 2.5, y - 1.5, y + 1.5), 0.0, name=f"far melt lake {k}", col="#3A9AD0")
    duck = s.real(DUCK, at=(0, 0, 0), height=0.2, name="rubber duck")
    show = s.hand_point("R", (0.6, 0.7, -0.1), 0.0)
    put = Vector(_p)
    t_rel = 0.32
    s.handle(duck, [(0.0, show), (0.1, show), (t_rel, put)], side="R", back=1.8, both=False, lead=0.6)
    s.appear(duck, t_rel, show=False)
    twin = s.real(DUCK, at=(0, 0, 0), height=0.2, name="floating duck")
    s.appear(twin, t_rel)
    p0 = Vector((put.x, put.y, -0.1)); keys = [(0.0, tuple(p0), (0, 0, 0)), (t_rel, tuple(p0), (0, 0, 0))]
    steps = 8
    for k in range(1, steps + 1):
        u = k / steps
        q = Vector((mx, 0.2, 0)).lerp(lip, u); q.z = -0.1
        keys.append((t_rel + (0.7 - t_rel) * u, (p0.lerp(q, min(1.0, u * 1.6)) if u < 0.6 else q).to_tuple(), (0, 0, 40 * k)))
    keys += [(0.78, (mx + 0.2, my - 0.3, -0.25), (20, 0, 420)), (0.86, (mx, my, -1.3), (60, 0, 560)), (1.0, (mx, my, -1.5), (60, 0, 600))]
    s.move(twin, keys, by="water")
    s.act([(0.02, "look", duck, 0.6), (0.04, "face", "happy"), (t_rel + 0.04, "look", twin, 0.9), (0.6, "turn", 50, 0.7), (0.72, "face", "worried"),
           (0.86, "look", "lens", 0.6)])
    s.touch = ("melt stream:stream ice", "moulin dark:stream ice", "falling melt:stream ice", "falling melt:moulin dark", "floating duck:melt stream",
               "floating duck:stream ice", "floating duck:moulin dark", "far melt lake:stream ice", "falling melt:melt stream", "melt stream:moulin dark")
    s.happens("on the ice sheet he sets a yellow rubber duck on a blue meltwater stream; the stream carries it off and it vanishes down a round black hole in the ice where the water pours in",
              [twin, ch], t_rel, 0.88, moves=[twin])
    s.rack(0.45, 0.62, Vector((mx, my, 0.0)))
    return s.done()


def shot4():
    """FEELING: dread. TECHNIQUE: CLOSE (about 0.45), a slow push. Blocking: Data on the frozen ground under the ice, a
    low ceiling of blue ice over him lit from above, the black lake beside him; a frost-white boulder of the frozen bed
    at his side. Performance: he swings a pick at the frozen ground and it bounces off with a spark and a clang (frozen
    solid, nowhere for the water to go); the lake swells up round his ledge and a crack rips up through the ice
    ceiling, water forcing into it; he looks up, then to us."""
    s = D.Shot(globals(), "under_ice_lake_cutaway")
    s.sky("overcast", sun_az=40, strength=0.15)
    s.hero(u=0.38, height=0.45, face_v=0.5, cam_h=0.45, yaw=22)
    s.ground("rock", area=(-20, 20, -6, 20), zfn=lambda x, y: 0.05 * FX.fbm(x * 0.8, y * 0.8, 2) - 0.6 * max(0.0, min(1.0, (x - 0.7) / 0.4)),
             relief=0.06, tint="#C9D3DA", name="frozen bed")
    lk = melt((0.5, 20, -6, 20), -0.45, name="under lake", col="#0A2233", wave=0.08)
    s.move(lk, [(0.0, (0, 0, 0), None), (0.45, (0, 0, 0), None), (0.85, (0, 0, 0.36), None), (1.0, (0, 0, 0.38), None)], by="water")
    ceil = FX.grid("ice ceiling", -12, 12, -1.5, 20, lambda x, y: -0.25 * FX.fbm(x * 0.4, y * 0.4, 12), ice_mat(), step=0.25)
    ceil.location = (0, 0, 1.4); ceil.rotation_euler = (RAD(180), 0, 0)
    for k, (x, y) in enumerate(((-2.0, 3.0), (1.5, 4.0), (3.5, 2.5), (-0.8, 6.0))):          # ice teeth hanging from the ceiling
        K.cyl("ice tooth", (x, y, 1.25), 0.12, 0.6, ice_mat(), v=8, rot=(0, 0, 0))
    s.glow(Vector((0.4, 1.8, 1.35)), power=60.0, col=(0.55, 0.8, 1.0), r=1.2, name="light through the ice")
    s.glow(Vector((-1.2, 0.6, 1.2)), power=25.0, col=(0.5, 0.75, 1.0), r=1.0, name="light through the ice 2")
    S = s.hand_point("R", (0.5, 0.85, -0.55), 0.0)
    bould = FX.rocks(n=1, area=(S.x + 0.14, S.x + 0.141, S.y + 0.02, S.y + 0.021), size=(0.42, 0.42), seed=5, stones=0, name="frozen boulder", tint="#DCE6EE")["boulders"][0]
    FX.rocks(n=12, area=(-3.0, 0.6, 0.4, 5.0), size=(0.2, 0.6), seed=9, avoid=lambda x, y: abs(x) < 0.7 and y < 1.2, name="bed rock", tint="#C3CED6")
    for k in range(26):                                   # ice teeth all over the ceiling
        rr = random.Random(100 + k); x, y = rr.uniform(-5, 5), rr.uniform(1.5, 9.0)
        if abs(x) < 0.8 and y < 2.4: continue
        K.cone("ice tooth", (x, y, 1.15 - rr.uniform(0, 0.1)), rr.uniform(0.05, 0.14), rr.uniform(0.3, 0.7), ice_mat(), down=True) if hasattr(K, "cone") else \
            K.cyl("ice tooth", (x, y, 1.2 - rr.uniform(0, 0.1)), rr.uniform(0.04, 0.1), rr.uniform(0.3, 0.6), ice_mat(), v=7)
    back = FX.grid("ice back wall", -12, 12, 0.0, 5.0, lambda x, v: 0.4 * FX.fbm(x * 0.5, v * 0.5, 4), ice_mat(), step=0.2)
    back.rotation_euler = (RAD(90), 0, 0); back.location = (0, 9.0, -0.5)
    s.glow(Vector((-0.9, -1.0, 1.2)), power=140.0, col=(0.75, 0.88, 1.0), r=1.5, name="key light blue")
    s.glow(Vector((2.0, 7.5, 1.0)), power=400.0, col=(0.35, 0.7, 1.0), r=2.0, name="glow behind the ice")
    pk = _E("pick")
    K.cyl("pick handle", (0, 0, 0.1), 0.011, 0.26, _mat("pick wood", "#8A5E36", rough=0.6), v=12, parent=pk)
    hd = K.box("pick head", (0, 0, 0.23), (0.2, 0.025, 0.03), _mat("pick steel", "#5A6066", rough=0.35, metal=0.9), bev=0.006, parent=pk)
    t_hit = 0.24
    rest = s.hand_point("R", (0.45, 0.9, -0.45), 0.0); up = s.hand_point("R", (0.3, 1.1, -0.2), 0.0)
    s.handle(pk, [(0.0, rest), (0.06, rest), (0.17, up), (t_hit, S), (0.3, S + Vector((0, 0, 0.07))), (0.42, rest), (1.0, rest)],
             side="R", back=None, both=False, under=0.0, lead=0.5)
    pk.rotation_mode = 'XYZ'
    for t, a in ((0.0, 30), (0.06, 30), (0.17, 45), (t_hit, 80), (0.3, 55), (0.42, 15), (1.0, 15)):
        pk.rotation_euler = (0, RAD(a), 0); pk.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s.flash(S + Vector((0.12, 0, 0.0)), t_hit, power=60.0, col=(1.0, 0.9, 0.7), dur=0.2, r=0.05, name="pick spark")
    s.debris(S + Vector((0.12, 0, 0.02)), 24, t_hit, _mat("frost chips", "#F4F8FB", rough=0.3), speed=1.0, size=(0.008, 0.02), seed=3, spread=1.0, up=0.6, ground_z=0.0)
    crack = []; rnd = random.Random(8); x, y, z = 1.4, 2.6, 0.5
    cm = _mat("ceiling crack", "#BDE7FF", rough=0.1, emit=3.0)
    for k in range(10):                                   # the crack climbs up through the ceiling from the lake
        nx, ny, nz = x + rnd.uniform(-0.18, 0.18), y + rnd.uniform(-0.1, 0.1), z + 0.12
        mid = Vector(((x + nx) / 2, (y + ny) / 2, (z + nz) / 2)); d = Vector((nx - x, ny - y, nz - z))
        o = K.box("ceiling crack", tuple(mid), (0.035, 0.035, d.length * 1.1), cm, bev=0.0)
        o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('Z', 'Y')
        s.appear(o, 0.55 + 0.025 * k); crack.append(o); x, y, z = nx, ny, nz
    jet = _mat("forced water", "#9FD3EE", rough=0.05)
    for k in range(8):
        s.debris(Vector((1.4, 2.6, 0.2)), 40, 0.62 + 0.04 * k, jet, speed=2.6, size=(0.03, 0.07), seed=60 + k, spread=0.25, up=3.0, ground_z=-0.4)
    s.shake(0.62, amp=0.015, dur=0.9)
    s.act([(0.02, "look", bould, 0.5), (0.04, "face", "determined"), (t_hit + 0.03, "face", "surprised", 0.8), (0.5, "look", lk, 0.7),
           (0.56, "turn", 52, 0.7), (0.6, "look", Vector((1.5, 2.6, 1.4)), 0.7), (0.64, "face", "alarmed"), (0.86, "look", "lens", 0.6)])
    s.touch = ("frozen boulder:frozen bed", "under lake:frozen bed", "ice ceiling:ice tooth", "ceiling crack:ice ceiling", "forced water:ice ceiling",
               "forced water:under lake", "ceiling crack:under lake", "pick head:pick handle", "frozen chips:frozen bed", "frost chips:frozen bed",
               "frost chips:frozen boulder", "ice tooth:under lake", "pick head:frozen boulder", "under lake:ice back wall", "ice back wall:frozen bed", "bed rock:frozen bed", "bed rock:under lake", "frozen boulder:under lake")
    s.happens("under the ice, in the dark, he swings a pick at the frozen ground and it bounces off with a spark; then the black lake beside him swells up and a glowing crack rips up through the ice ceiling as the water forces its way in",
              [lk, pk] + crack, 0.06, 0.9, moves=[lk, pk])
    s.crane(0.45, 1.0, 0.22, look=Vector((1.2, 2.6, 0.9)))
    return s.done()


def shot5():
    """FEELING: epic. TECHNIQUE: MEDIUM (about 0.26), a slow orbit. Blocking: Data on a hump of ice beside the camp hut;
    behind them the flood bursts up out of a crack in a white fountain and spreads across the ice; torn-up blocks of ice
    stand over the hut, taller than it. Performance: the yellow duck shoots up out of the fountain, arcs over, and he
    catches it; he holds it up to us, wry."""
    s = D.Shot(globals(), "flood_channel_scoured_ice")
    s.sky("day", sun_az=150, strength=1.0)
    s.hero(u=0.4, height=0.26, face_v=0.36, cam_h=0.3, yaw=-20)
    zf = lambda x, y: 0.06 * FX.fbm(x * 0.3, y * 0.3, 21) + 0.05 * max(0.0, 0.6 - math.hypot(x, y))
    sheet(s, (-50, 50, -8, 50), zfn=zf, name="flood ice")
    horizon(s, seed=5, rubble=(-10, 10, 1.5, 12), n=20)
    fx, fy = 2.2, 6.5                                    # the fountain
    fl = melt((-50, 50, 1.5, 70), -0.12, name="surface flood", col="#3D8FB8", wave=0.35)
    s.move(fl, [(0.0, (0, 0, 0), None), (1.0, (0, 0, 0.1), None)], by="water")
    hut = s.real(HOUSE, at=(-2.6, 5.0, 0.0), yaw=160, height=3.0, name="camp hut")
    rnd = random.Random(29); tall = []
    for k, (x, y, r) in enumerate(((-4.6, 7.8, 2.6), (0.2, 10.5, 3.0), (5.6, 9.0, 2.4), (-8.0, 12.0, 2.8), (9.0, 13.0, 2.2))):
        b = block(f"torn block {k}", (x, y, r * 0.9), r, rnd, squash=1.6)       # each one taller than the hut
        b.rotation_euler = (rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), rnd.uniform(0, 3)); tall.append(b)
    for k in range(12):
        x, y = rnd.uniform(-12, 12), rnd.uniform(4, 22)
        block(f"broken block {k}", (x, y, 0.1), rnd.uniform(0.3, 0.8), rnd)
    jet = _mat("fountain water", "#E8F4FA", rough=0.05)
    for k in range(16):
        s.debris(Vector((fx, fy, 0.1)), 70, 0.0 + 0.06 * k, jet, speed=5.5, size=(0.06, 0.16), seed=80 + k, spread=0.4, up=3.2, ground_z=-0.1)
    s.dust(Vector((fx, fy, 1.5)), 0.0, w=2.0, h=4.0, dur=4.0, col=(0.94, 0.97, 0.99), dens=1.2)
    duck = s.real(DUCK, at=(0, 0, 0), height=0.2, name="rubber duck")
    s.act([(0.12, "turn", 12, 1.0)])                      # he turns to the fountain first; his hands are placed on the turned body
    catch = s.hand_point("R", (0.5, 0.75, 0.35), 0.55)
    hold = catch + Vector((0, 0, -0.1))
    t_c = 0.55
    top = Vector(((fx + catch.x) / 2, (fy + catch.y) / 2, 3.2))
    s.move(duck, [(0.0, (fx, fy, -0.4), (0, 0, 0)), (0.3, (fx, fy, -0.4), (0, 0, 0)), (0.36, (fx, fy, 1.5), (90, 0, 40)),
                  (0.45, tuple(top), (220, 0, 90)), (t_c, tuple(catch), (360, 0, 120))], ease=False, by="water")
    s.handle(duck, [(t_c, catch), (0.82, hold), (1.0, hold)], side="R", back=None, both=False, lead=1.1)
    s.act([(0.02, "look", Vector((fx, fy, 1.5)), 0.8), (0.04, "face", "worried"), (0.34, "look", duck, 0.4), (0.38, "face", "surprised"),
           (0.62, "look", "lens", 1.3), (0.76, "face", "wry")])
    s.touch = ("surface flood:far nunataks", "surface flood:ice rubble", "surface flood:sastrugi", "ice rubble:flood ice", "ice rubble:ice rubble",
               "sastrugi:flood ice", "torn block:ice rubble", "broken block:ice rubble", "torn block:sastrugi", "broken block:sastrugi", "camp hut:ice rubble", "camp hut:sastrugi",
               "torn block:flood ice", "torn block:surface flood", "broken block:flood ice", "broken block:surface flood", "broken block:broken block",
               "camp hut:flood ice", "camp hut:surface flood", "fountain water:flood ice", "fountain water:surface flood", "rubber duck:surface flood",
               "rubber duck:flood ice", "torn block:torn block", "surface flood:flood ice", "broken block:torn block")
    s.happens("the flood bursts up out of a crack in the ice in a white fountain and spreads across the ice among torn-up blocks taller than the camp hut; the yellow rubber duck shoots up out of the fountain and he catches it",
              [duck, fl] + tall, 0.0, 0.75, moves=[duck, fl])
    s.orbit(0.0, 1.0, 24)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
