"""how a falling mountain made the whole Earth hum (USGS record of Svennevig et al., Science 2024: in September 2023 a
glacial thinning-induced rock-ice avalanche of 25 million cubic metres plunged into Dickson Fjord, East Greenland,
raised a 200 m tsunami, and the seiche it left made a 92-second seismic signal felt around the globe for nine days): a
daily-pipeline GROUNDED explainer staged with store/director.py. Five built places, one locked lens each, five
different events: on the near shore of a grey Arctic fjord the far mountainside comes down into the water and the
blast of spray throws him off his feet; in a seismograph vault he starts the drum and every beat jolts the room and
kicks the pen; at the glacier's foot he catches its meltwater in a pail while the ice sinks and the cliff it held
slides into the fjord; on the far shore the wave climbs the cliff past a red hut and the surge knocks him back; in a
tiled bathroom he drops a stone into the tub, the bathwater sloshes end to end and the globe on the shelf rocks with
every slosh."""
import math, random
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
        arm.location.z = dz; arm.keyframe_insert("location", index=2, frame=D._F(s.T(t)))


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




def rock_mat(tint="#7A766F"):
    return FX.ph_mat("rock_face", scale=1.2, tint=tint, name=f"fjord rock {tint}", bump=1.5)


def fjord(s, near_y, far_y, wall_h=26.0, seed=0, shore="shore", water_col="#14302F", wave=0.35, snow=True):
    """a Greenland fjord seen from a rocky near shore: the shore he stands on shelves into dark green water at
    near_y; the far side is a mountain wall rising almost sheer out of the water at far_y, snow along its top.
    Returns (water dict, cliff height function)"""
    def zs(x, y):
        return 0.04 * FX.fbm(x * 0.8, y * 0.8, seed) - (0.0 if y < near_y else min(0.7, 0.55 * (y - near_y)))
    s.ground(shore, area=(-16, 16, -6, near_y + 1.4), zfn=zs, step=0.2)
    def cap(x):                                            # a jagged skyline: peaks and saddles along the wall
        return wall_h * (0.45 + 0.55 * abs(math.cos(x * 0.075 + seed)) ** 1.5) * (0.85 + 0.3 * FX.fbm(x * 0.05, 0.3, seed + 2))
    def zc(x, y):
        if y < far_y: return -0.8
        rise = min(cap(x), 1.5 * (y - far_y))
        return -0.8 + rise + 1.8 * FX.fbm(x * 0.12, y * 0.12, seed + 7) * min(1.0, (y - far_y) / 3)
    s.ground("scree", area=(-90, 90, far_y - 1.0, far_y + 45), zfn=zc, step=0.5, tint="#9A968F")
    if snow:
        s.ground("snow", area=(-90, 90, far_y + 6.0, far_y + 45),
                 zfn=lambda x, y: zc(x, y) + 0.3 if zc(x, y) > 0.55 * cap(x) else zc(x, y) - 3.0, step=0.6)
    w = FX.water(area=(-60, 60, near_y - 0.6, far_y + 2.0), z=-0.22, col=water_col, wave=wave, name="fjord water")
    return w, zc


def foam_mat():
    return _mat("white foam spray", "#EEF3F4", rough=0.6)


# ======================================================================================================= shot 1
def shot1():
    """the near shore of Dickson Fjord on a grey day: across the dark water the mountain wall goes up into snow. A whole
    face of it breaks off and comes down into the fjord, a tower of white spray goes up, the ground shudders, the swell
    races across the water and the spray blast throws him off his feet"""
    s = D.Shot(globals(), "dickson_fjord_cliff_fall")
    s.sky("overcast", sun_az=-30)
    s.hero(u=0.28, height=0.3, face_v=0.42, cam_h=0.6, yaw=22)
    rt, fh, yc = basis(s)
    w, zc = fjord(s, 1.3, 34.0, wall_h=30.0, seed=1)
    FX.rocks(n=12, area=(-5, 6, -1.0, 1.3), size=(0.12, 0.4), seed=5, avoid=lambda x, y: abs(x) < 0.9 and abs(y) < 0.9, tint="#5E5B57")
    rnd = random.Random(4); rm = rock_mat("#86827C"); movers = []
    # the face that breaks off: a slab and a cascade of blocks high on the wall, falling into the water
    for k in range(26):
        u = rnd.uniform(0.5, 0.82); a = s.at(u, rnd.uniform(37.0, 40.5)); a.z = zc(a.x, a.y) + rnd.uniform(0.5, 2.0)
        b = s.at(u + rnd.uniform(-0.05, 0.05), rnd.uniform(31.5, 34.0)); b.z = -1.2 - rnd.uniform(0, 1.5)
        r = rnd.uniform(1.4, 3.2) if k > 3 else rnd.uniform(3.6, 5.0)
        o = FX.block(f"falling cliff rock {k}", tuple(a), r, rm, rnd, squash=0.7)
        t0 = 0.1 + 0.008 * k; t1 = t0 + 0.2 + 0.05 * rnd.random()
        s.fall(o, a, b, t0, t1, spin=(rnd.uniform(-160, 160), rnd.uniform(-90, 90), rnd.uniform(-40, 40))); movers.append(o)
        s.appear(o, t1 + 0.02, show=False)
    # the splash: a tower of white water where it hits, then the swell running across the fjord at him
    for k, (u, h, t) in enumerate(((0.64, 22.0, 0.3), (0.56, 16.0, 0.34), (0.74, 15.0, 0.36))):
        p = s.at(u, 32.5); p.z = -0.2
        s.dust(p, t, w=13.0, h=h * 1.3, dur=2.6, col=(0.93, 0.95, 0.97), dens=1.4, seed=k)
    swell = K.box("fjord swell", (0, 0, 0), (40.0, 0.9, 0.5), foam_mat(), bev=0.2); swell.rotation_euler = (0, 0, yc)
    a = fh * 30.0 + Vector((0, 0, -0.5)); b = fh * 1.6 + Vector((0, 0, -0.05))
    s.move(swell, [(0.0, a, None), (0.34, a, None), (0.6, b, None), (0.68, b - Vector((0, 0, 0.5)), None)], by="water")
    s.appear(swell, 0.0, show=False); s.appear(swell, 0.34); s.appear(swell, 0.68, show=False)
    p = fh * 1.25; p.z = 0.0
    s.dust(p, 0.6, w=3.0, h=2.4, dur=1.6, col=(0.9, 0.94, 0.96), dens=2.2, seed=9)
    spray = s.debris(fh * 1.3 + Vector((0, 0, 0.1)), 14, 0.6, foam_mat(), speed=1.6, size=(0.015, 0.04), seed=3, up=1.4)
    s.shake(0.3, amp=0.035, dur=1.0); s.shake(0.6, amp=0.02, dur=0.4)
    hop(s, [(0.0, 0.0), (0.6, 0.0), (0.64, 0.17), (0.69, 0.19), (0.76, 0.0), (0.8, 0.02), (0.83, 0.0)])
    nm = ["falling cliff rock", "mountain", "scree", "ground", "snow", "fjord water", "shore", "fjord swell", "rock"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", s.at(0.64, 38.0, 14.0)), (0.04, "face", "neutral"), (0.12, "face", "surprised"), (0.36, "look", swell),
           (0.4, "face", "alarmed"), (0.66, "whoa"), (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.happens("across a grey Arctic fjord a whole face of the mountain wall breaks off and crashes into the water, a tower of white spray goes up, the swell races across the fjord and the spray blast at the shore throws Data off his feet",
              [x for o in movers for x in _meshes(o)] + [swell] + spray, 0.1, 0.8, moves=movers + [swell])
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a dark concrete seismograph vault at night under one lamp: a drum recorder on the bench at his side. He presses
    its start button, the paper drum turns and the pen draws a flat line; then the room jolts, the pen kicks a big
    zigzag, and again, and again, the same beat each time, and each jolt bounces him"""
    s = D.Shot(globals(), "seismograph_vault_night")
    s.room(floor="concrete_floor_worn_001", wall="concrete_wall_008", tint="#AEB4B8", sky="night", sun_az=-150, lamp=110.0,
           w=(-1.4, 2.6), d=(-3.4, 1.6), window=(1.7, 2.3), trim="#6E7276")
    s.hero(u=0.22, height=0.33, face_v=0.52, cam_h=0.95, yaw=34)
    rt, fh, yc = basis(s)
    hp = s.hand_point("R", (0.5, 0.95, -0.42), 0.0)
    out = Vector((hp.x, hp.y, 0)).normalized() if Vector((hp.x, hp.y, 0)).length > 1e-6 else rt
    top = hp.z - 0.035
    bc = Vector((hp.x, hp.y, 0)) + rt * 0.5 + fh * 0.04
    steel = _mat("bench steel grey", "#5B6166", rough=0.45, metal=0.6)
    bench = K.box("instrument bench top", (bc.x, bc.y, top - 0.015), (0.74, 0.42, 0.03), _mat("bench oak", "#7A5A3C", rough=0.6), bev=0.006)
    bench.rotation_euler = (0, 0, yc)
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = bc + rt * (sx * 0.33) + fh * (sy * 0.17)
            K.box("instrument bench leg", (q.x, q.y, (top - 0.03) / 2), (0.03, 0.03, top - 0.03), steel, bev=0.004)
    K.box("start post", (hp.x, hp.y, (top - 0.005) / 2), (0.06, 0.06, top - 0.005), steel, bev=0.004)
    K.box("start pad", (hp.x, hp.y, top + 0.006), (0.09, 0.09, 0.012), _mat("pad black", "#1C1D20", rough=0.4), bev=0.004)
    btn = K.cyl("start button", (hp.x, hp.y, top + 0.022), 0.028, 0.02, _mat("button green", "#2E9A4A", rough=0.35, emit=0.4), v=20)
    # the drum recorder: a paper drum turning on its axle, a pen arm resting on it from behind
    R = 0.09; LEN = 0.34
    dc = Vector((hp.x, hp.y, 0)) + rt * 0.42 + fh * 0.04 + Vector((0, 0, top + 0.12))
    for sx in (-1, 1):
        q = dc + rt * (sx * (LEN / 2 + 0.025))
        K.box("drum stand", (q.x, q.y, top + 0.06), (0.02, 0.06, 0.12), steel, bev=0.004).rotation_euler = (0, 0, yc)
    spin = _E("drum spin", loc=tuple(dc)); spin.rotation_euler = (0, 0, yc)
    paper = _mat("chart paper", "#F3F1E8", rough=0.6); ink = _mat("trace ink", "#1B2230", rough=0.4)
    LK.cyl("paper drum", (0, 0, 0), R, LEN, paper, rot=(0, RAD(90), 0), v=40, parent=spin)
    LK.box("drum seam", (0, 0, R), (LEN, 0.004, 0.003), _mat("drum seam blue", "#3F6FA8", rough=0.5), bev=0.0, parent=spin)
    for sx in (-1, 1):
        LK.cyl("drum cap", (sx * (LEN / 2 + 0.004), 0, 0), R + 0.006, 0.008, steel, rot=(0, RAD(90), 0), v=40, parent=spin)
    T0 = 0.14; W = 1.6                                      # the drum starts as he presses; radians a second
    beats = (0.36, 0.6, 0.84)
    def theta(sec): return max(0.0, sec - s.T(T0)) * W
    def pen_x(sec):
        x = 0.004 * math.sin(sec * 23.0)
        for b in beats:
            u = sec - s.T(b)
            if u > 0: x += 0.11 * math.exp(-u * 3.2) * math.sin(u * 2 * math.pi * 5.0)
        return x
    _lin_keys(spin, "rotation_euler", lambda sec: Euler((theta(sec), 0, yc)), s)
    piv = _E("pen pivot", loc=tuple(dc + fh * 0.2 + Vector((0, 0, R + 0.01))))
    K.cyl("pen post", tuple(dc + fh * 0.2 + Vector((0, 0, (R + 0.01 - 0.1) / 2))), 0.008, R + 0.11, steel, v=12)
    arm = LK.box("pen arm", (0, -0.1, 0), (0.008, 0.2, 0.006), steel, bev=0.0, parent=piv)
    LK.sph("pen tip", (0, -0.2, -0.004), 0.007, ink, parent=piv, seg=10, ring=6)
    _lin_keys(piv, "rotation_euler", lambda sec: Euler((0, 0, yc - math.asin(max(-0.9, min(0.9, pen_x(sec) / 0.2))))), s)
    # the trace: ink dots laid on the paper where the pen was, carried round with the drum
    dots = []
    for f in range(D._F(s.T(T0)) + 1, s.NF + 1, 1):
        sec = (f - 1) / D.FPS; ph = -theta(sec)
        o = LK.sph("trace dot", (pen_x(sec), -R * math.sin(ph) * 1.01, R * math.cos(ph) * 1.01), 0.006, ink, parent=spin, seg=8, ring=5)
        s.appear(o, 0.0, show=False); s.appear(o, sec / s.DUR); dots.append(o)
    s.model("wooden_bookshelf_worn", at=(-0.9, 1.4, 0.0), yaw=0, scale=1.0, name="vault shelf")
    s.model("wall_clock", at=(0.6, 1.56, 1.15), yaw=0, scale=1.0, name="vault clock")
    s.model("desk_lamp_arm_01", at=tuple(bc + rt * 0.28 + fh * 0.16 + Vector((0, 0, top))), yaw=math.degrees(yc) + 200, scale=0.5, name="desk lamp")
    s.glow(tuple(bc + rt * 0.15 + Vector((0, 0, top + 0.35))), power=25.0, col=(1.0, 0.82, 0.55), r=0.15, name="lamp pool")
    s.press(btn, [0.1], side="R", depth=0.01, hover=0.03, lift=0.06, lead=0.6)
    for b in beats: s.shake(b, amp=0.022, dur=0.35)
    hk = [(0.0, 0.0)]
    for b in beats: hk += [(b, 0.0), (b + 0.03, 0.07), (b + 0.07, 0.0)]
    hop(s, hk)
    nm = ["instrument bench", "start post", "start pad", "start button", "drum stand", "paper drum", "drum seam", "drum cap", "pen", "trace dot", "desk lamp", "room"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", btn), (0.04, "face", "determined"), (0.2, "look", Vector(dc)), (0.36, "face", "surprised"), (0.6, "face", "alarmed"),
           (0.66, "turn", 0, 1.0), (0.72, "look", "lens", 0.8), (0.86, "face", "worried")])
    s.happens("in a dark seismograph vault Data presses the start button, the paper drum turns and every jolt of the room makes the pen kick the same big zigzag again and again",
              _meshes(spin) + [arm] + dots[::6], 0.14, 0.95, moves=[spin, piv])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """the foot of the glacier in sun: a wall of dirty blue ice with a dark rock cliff resting on top of it. Data holds
    a block of the glacier's ice in his hand and it melts away, dripping, while behind him the ice wall sinks lower and
    lower under the cliff, until the cliff tips off it and slides into the fjord with a crash of spray"""
    s = D.Shot(globals(), "glacier_toe_ice_cave")
    s.sky("afternoon", sun_az=50)
    s.hero(u=0.25, height=0.32, face_v=0.44, cam_h=0.75, yaw=26)
    rt, fh, yc = basis(s)
    s.ground("scree", area=(-14, 14, -6, 9.0))
    FX.water(area=(-60, 60, 9.0, 60), z=-0.15, col="#16343A", wave=0.3, name="fjord water")
    s.ground("scree", area=(-80, 80, 26, 70), zfn=lambda x, y: -0.5 + min(18.0 * (0.5 + 0.5 * abs(math.cos(x * 0.08))), 1.4 * (y - 26)) + 2 * FX.fbm(x * 0.1, y * 0.1, 21), step=0.8, tint="#9A968F")
    # the glacier's front: a long wall of ice blocks, on a root that sinks as it melts
    gl = _E("glacier root", loc=tuple(s.at(0.6, 7.5))); gl.rotation_euler = (0, 0, yc)
    rnd = random.Random(7); im = ice_mat(); ice = []
    for k in range(9):
        x = -3.6 + 0.9 * k; h = rnd.uniform(2.9, 3.4)
        o = LK.box(f"glacier ice wall {k}", (x, rnd.uniform(-0.2, 0.2), h / 2), (1.1, 1.8, h), im, bev=0.12, parent=gl)
        o.rotation_euler = (rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), rnd.uniform(-0.15, 0.15)); ice.append(o)
    _key(gl, "scale", [(0.0, Vector((1, 1, 1))), (0.08, Vector((1, 1, 1))), (0.62, Vector((1, 1, 0.5))), (1.0, Vector((1, 1, 0.48)))], s)
    caused(s, gl)
    # the cliff that rests on it: a slab of dark rock on the ice top, riding down as the ice sinks, then tipping off
    rm = rock_mat("#3E3B39")
    cl = FX.block("cliff slab", (0, 0, 0), 2.4, rm, random.Random(3), squash=0.55)
    c0 = Vector(gl.location) + Vector((0, 0, 3.0 + 1.1)); c1 = Vector(gl.location) + Vector((0, 0, 1.5 + 1.1))
    s.move(cl, [(0.0, c0, (0, 0, 0)), (0.08, c0, (0, 0, 0)), (0.62, c1, (0, 0, 0))], by="slide")
    end = Vector(gl.location) + fh * 4.2 + rt * 1.0; end.z = -1.4
    s.fall(cl, c1, end, 0.64, 0.8, spin=(-55, 18, 10))
    p = Vector(end); p.z = -0.1
    s.dust(p, 0.8, w=6.0, h=7.0, dur=2.0, col=(0.93, 0.95, 0.97), dens=1.6, seed=4)
    s.dust(Vector(gl.location) + Vector((0, 0, 1.0)), 0.64, w=3.5, h=2.2, dur=1.6, col=(0.82, 0.84, 0.86), dens=1.0, seed=6)
    # meltwater: streams off the ice front
    blue = _mat("meltwater", "#9CC6D6", rough=0.05)
    for k in range(5):
        q = Vector(gl.location) - fh * 0.85 + rt * (-2.4 + 1.2 * k)
        st = K.cyl(f"meltwater stream {k}", (q.x, q.y, 0.5), 0.02, 1.0, blue, v=8)
    # the ice in his hand melts away
    blk = ice_chunk("melting ice block", (0, 0, 0), 0.065, random.Random(11), squash=0.8)
    HOLD = (0.75, 0.25, -0.32)
    s.handle(blk, [(0.0, HOLD), (0.6, HOLD)], side="R", both=False, back=1.0)
    b0 = Vector(blk.scale)
    _key(blk, "scale", [(0.0, b0), (0.08, b0), (0.55, b0 * 0.35), (0.58, b0 * 0.05)], s)
    s.appear(blk, 0.59, show=False)
    dm = _mat("drip water", "#BFE0EA", rough=0.05); drips = []
    for k in range(9):
        t = 0.12 + 0.05 * k; p = s.hand_point("R", HOLD, t) - Vector((0, 0, 0.05))
        d = K.sph(f"melt drip {k}", tuple(p), 0.008, dm, seg=8, ring=6)
        s.fall(d, p, Vector((p.x, p.y, 0.0)), t, t + 0.05); s.appear(d, 0.0, show=False); s.appear(d, t); s.appear(d, t + 0.052, show=False); drips.append(d)
    pq = s.hand_point("R", HOLD, 0.3)
    pud = K.cyl("meltwater puddle", (pq.x, pq.y, 0.003), 0.05, 0.004, dm, v=20)
    _key(pud, "scale", [(0.0, Vector((0.1, 0.1, 1))), (0.12, Vector((0.2, 0.2, 1))), (0.6, Vector((1.6, 1.6, 1))), (1.0, Vector((1.6, 1.6, 1)))], s)
    caused(s, pud)
    s.shake(0.8, amp=0.025, dur=0.5)
    hop(s, [(0.0, 0.0), (0.78, 0.0), (0.86, 0.17), (0.9, 0.18), (0.98, 0.0)])
    nm = ["glacier ice wall", "cliff slab", "scree", "mountain", "fjord water", "meltwater", "melt drip", "puddle"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", blk), (0.04, "face", "worried"), (0.3, "look", cl), (0.34, "face", "surprised"), (0.66, "face", "alarmed"),
           (0.92, "look", "lens", 0.8)])
    s.happens("at the foot of the glacier the ice block in Data's hand melts away dripping while the ice wall behind him sinks under the dark rock cliff resting on it, until the cliff tips off and slides into the fjord with a crash of spray",
              _meshes(blk) + ice + _meshes(cl) + drips, 0.08, 0.85, moves=[blk, gl, cl])
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """the far shore of the fjord under a low grey evening sky, a red research hut on the rocks at the foot of the
    cliff. The wave comes: a wall of green water and white spray climbs the cliff face far above the hut and sweeps the
    hut off its rocks, the surge runs across the fjord and slams the shore at his feet, and he is thrown back"""
    s = D.Shot(globals(), "fjord_far_shore_wave")
    s.sky("evening", sun_az=15)
    s.hero(u=0.72, height=0.3, face_v=0.4, cam_h=0.5, yaw=-26)
    rt, fh, yc = basis(s)
    w, zc = fjord(s, 1.2, 21.0, wall_h=24.0, seed=4, shore="rock", water_col="#1A3533", wave=0.6)
    # the red hut and its radio mast on a ledge at the foot of the cliff, for scale
    hq = s.at(0.34, 20.0); hq.z = 0.3
    K.box("cliff ledge rock", (hq.x, hq.y, -0.3), (5.0, 2.6, 1.2), rock_mat("#5A5754"), bev=0.3).rotation_euler = (0, 0, yc)
    hut = _E("research hut", loc=(hq.x, hq.y, 0.3)); hut.rotation_euler = (0, 0, yc + RAD(15))
    red = _mat("hut red", "#B23A2E", rough=0.7); wh = _mat("hut trim white", "#EDEBE6", rough=0.6)
    LK.box("research hut body", (0, 0, 0.9), (2.6, 1.8, 1.8), red, bev=0.04, parent=hut)
    LK.box("research hut roof", (0, 0, 1.9), (2.8, 2.0, 0.2), _mat("hut roof dark", "#2E2B2A", rough=0.7), bev=0.03, parent=hut)
    for x in (-0.7, 0.7): LK.box("research hut window", (x, -0.91, 1.1), (0.45, 0.03, 0.45), wh, bev=0.01, parent=hut)
    LK.cyl("research hut mast", (1.6, 0.4, 3.0), 0.05, 6.0, _mat("mast grey", "#8C9096", rough=0.4, metal=0.7), v=10, parent=hut)
    a = Vector(hut.location); s.fall(hut, a, a + fh * 3.0 + rt * 1.5 + Vector((0, 0, -2.6)), 0.24, 0.4, spin=(-70, 20, 35))
    # the wave: a wall of water rising up the cliff face, white spray along its crest, then falling back
    wv = _E("wave root", loc=tuple(s.at(0.5, 21.2) + Vector((0, 0, -0.6)))); wv.rotation_euler = (0, 0, yc)
    wm = w["mat"]
    LK.sph("wave wall", (0, 0, 0), 1.0, _mat("wave green water", "#2C6A62", rough=0.2), scale=(11.0, 2.0, 14.0), parent=wv, seg=48, ring=24)
    LK.sph("wave crest spray", (0, -0.6, 13.2), 1.0, foam_mat(), scale=(10.5, 1.6, 1.8), parent=wv, seg=40, ring=16)
    _key(wv, "scale", [(0.0, Vector((1, 1, 0.01))), (0.06, Vector((1, 1, 0.02))), (0.3, Vector((1, 1, 0.62))), (0.42, Vector((1, 1, 0.65))), (0.62, Vector((1, 1, 0.1))), (0.72, Vector((1, 1, 0.01)))], s)
    caused(s, wv)
    for k, (u, t) in enumerate(((0.3, 0.2), (0.55, 0.26), (0.75, 0.3))):
        p = s.at(u, 20.8); p.z = 3.0 + 2 * k
        s.dust(p, t, w=8.0, h=8.0, dur=2.4, col=(0.92, 0.94, 0.95), dens=1.3, seed=10 + k)
    swell = K.box("fjord swell", (0, 0, 0), (40.0, 1.0, 0.7), foam_mat(), bev=0.25); swell.rotation_euler = (0, 0, yc)
    a = fh * 19.5 + Vector((0, 0, -0.5)); b = fh * 1.5 + Vector((0, 0, 0.0))
    s.move(swell, [(0.0, a, None), (0.36, a, None), (0.6, b, None), (0.68, b - Vector((0, 0, 0.6)), None)], by="water")
    s.appear(swell, 0.0, show=False); s.appear(swell, 0.36); s.appear(swell, 0.68, show=False)
    p = fh * 1.2; p.z = 0.0
    s.dust(p, 0.6, w=3.2, h=2.6, dur=1.6, col=(0.9, 0.94, 0.96), dens=2.4, seed=19)
    spray = s.debris(fh * 1.2 + Vector((0, 0, 0.1)), 14, 0.6, foam_mat(), speed=1.7, size=(0.015, 0.04), seed=8, up=1.4)
    s.shake(0.22, amp=0.03, dur=0.9); s.shake(0.6, amp=0.025, dur=0.4)
    hop(s, [(0.0, 0.0), (0.6, 0.0), (0.64, 0.18), (0.69, 0.2), (0.76, 0.0), (0.8, 0.02), (0.83, 0.0)])
    nm = ["mountain", "scree", "ground", "snow", "fjord water", "rock", "cliff ledge rock", "research hut", "wave", "fjord swell"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", s.at(0.5, 21.0, 6.0)), (0.04, "face", "surprised"), (0.3, "face", "alarmed"), (0.4, "look", swell),
           (0.66, "whoa"), (0.86, "look", "lens", 0.9), (0.88, "face", "worried")])
    s.happens("on the far shore of the fjord a wall of green water and white spray climbs the cliff face far above a red research hut and sweeps the hut off its rocks, then the surge races across the fjord and slams the shore at Data's feet, throwing him back",
              _meshes(wv) + _meshes(hut) + [swell] + spray, 0.06, 0.8, moves=[wv, hut, swell])
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a warm tiled bathroom, a deep white bathtub full of water at his side and a globe on the cabinet at its far
    end. He drops a stone into the near end of the tub: the water sloshes up one end, then the other, end to end, and
    with every slosh the globe on the cabinet rocks"""
    s = D.Shot(globals(), "bathroom_tub_globe_shelf")
    s.room(floor="herringbone_parquet", wall="white_plaster_02", tint="#CFE3E0", sky="day", sun_az=-150, lamp=150.0,
           w=(-1.5, 2.8), d=(-3.4, 1.8), window=(1.2, 2.2), trim="#F4F2EC")
    s.hero(u=0.22, height=0.34, face_v=0.5, cam_h=1.15, yaw=32)
    rt, fh, yc = basis(s)
    # the tub: its near end just off his coat, along the frame
    TL, TW, TH = 0.8, 0.46, 0.3
    tc = rt * (0.2 + TL / 2) + fh * 0.04
    tub = _E("bathtub", loc=(tc.x, tc.y, 0)); tub.rotation_euler = (0, 0, yc)
    enamel = _mat("tub enamel white", "#F4F3EF", rough=0.18)
    LK.box("bathtub base", (0, 0, 0.02), (TL, TW, 0.04), enamel, bev=0.01, parent=tub)
    for sy in (-1, 1): LK.box("bathtub side", (0, sy * (TW / 2 - 0.02), TH / 2), (TL, 0.04, TH), enamel, bev=0.012, parent=tub)
    for sx in (-1, 1): LK.box("bathtub end", (sx * (TL / 2 - 0.02), 0, TH / 2), (0.04, TW, TH), enamel, bev=0.012, parent=tub)
    LK.box("bathtub inside", (0, 0, 0.045), (TL - 0.08, TW - 0.08, 0.01), _mat("tub inside", "#DCE6E8", rough=0.25), bev=0.0, parent=tub)
    tilt = _E("bathwater tilt", parent=tub, loc=(0, 0, 0.21))
    wm = _mat("bathwater", "#7FB7C4", rough=0.04)
    wb = LK.box("bathwater", (0, 0, 0), (TL - 0.1, TW - 0.1, 0.012), wm, bev=0.0, parent=tilt)
    t0 = 0.36
    def slosh(sec):
        u = sec - s.T(t0)
        return 0.0 if u <= 0 else RAD(10.0) * math.exp(-u * 0.35) * math.sin(u * 2 * math.pi * 0.75)
    _lin_keys(tilt, "rotation_euler", lambda sec: Euler((0, slosh(sec), 0)), s)
    caused(s, tilt)
    # the globe on a cabinet past the far end of the tub, rocking with the slosh
    gq = rt * (0.2 + 0.6) + fh * 0.58
    cab = K.box("bath cabinet", (gq.x, gq.y, 0.3), (0.4, 0.32, 0.6), _mat("cabinet sage", "#8FA595", rough=0.6), bev=0.012)
    cab.rotation_euler = (0, 0, yc)
    gp = _E("globe pivot", loc=(gq.x, gq.y, 0.6)); gp.rotation_euler = (0, 0, yc)
    LK.cyl("globe stand", (0, 0, 0.02), 0.06, 0.04, _mat("globe brass", "#A8873E", rough=0.3, metal=0.9), v=24, parent=gp)
    LK.cyl("globe post", (0, 0, 0.08), 0.008, 0.1, _mat("globe brass", "#A8873E", rough=0.3, metal=0.9), v=10, parent=gp)
    gm = K.mat("globe earth", "#2E6FA8", rough=0.35)
    nt = gm.node_tree; N = nt.nodes; Ln = nt.links; bs = N.get("Principled BSDF")
    tcn = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.2; nz.inputs["Detail"].default_value = 4.0
    Ln.new(tcn.outputs["Object"], nz.inputs["Vector"])
    rp = N.new("ShaderNodeValToRGB"); E = rp.color_ramp.elements
    E[0].position = 0.5; E[0].color = (*K.lin("#2E6FA8"), 1); E[1].position = 0.53; E[1].color = (*K.lin("#5E9A4A"), 1)
    Ln.new(nz.outputs["Fac"], rp.inputs["Fac"]); Ln.new(rp.outputs["Color"], bs.inputs["Base Color"])
    globe = LK.sph("globe earth", (0, 0, 0.25), 0.12, gm, parent=gp, seg=40, ring=24)
    _lin_keys(gp, "rotation_euler", lambda sec: Euler((slosh(sec - 0.15) * 2.2, 0, yc)), s)
    caused(s, gp)
    # the stone: in his hand, dropped at the near end; its twin falls into the water
    dp = s.hand_point("R", (0.45, 0.85, -0.2), 0.3)
    stone = FX.block("dropped stone", (0, 0, 0), 0.055, rock_mat("#5C5955"), random.Random(2), squash=0.8)
    s.handle(stone, [(0.0, "low"), (0.14, "show"), (0.3, dp)], side="R", both=False, back=0.45)
    s.appear(stone, 0.33, show=False)
    twin = FX.block("falling stone", tuple(dp), 0.055, rock_mat("#5C5955"), random.Random(2), squash=0.8)
    s.appear(twin, 0.0, show=False); s.appear(twin, 0.33)
    s.fall(twin, dp, Vector((dp.x, dp.y, 0.08)), 0.33, 0.37, spin=(40, 25, 0))
    sp = Vector((dp.x, dp.y, 0.22))
    s.dust(sp, 0.36, w=0.25, h=0.35, dur=0.9, col=(0.88, 0.94, 0.97), dens=3.0, seed=2)
    spl = s.debris(sp, 8, 0.36, _mat("splash drop", "#CFE6EE", rough=0.05), speed=0.9, size=(0.008, 0.016), seed=6, up=1.5, ground_z=0.0)
    nm = ["bathtub", "bathwater", "falling stone", "bath cabinet", "globe", "room", "debris"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", stone), (0.04, "face", "determined"), (0.34, "look", wb), (0.42, "face", "surprised"), (0.5, "turn", 58, 1.1), (0.58, "look", globe),
           (0.6, "face", "surprised"), (0.84, "look", "lens", 0.9), (0.86, "face", "wry")])
    s.happens("in a tiled bathroom Data drops a stone into the near end of the full bathtub: the water sloshes up one end, then the other, end to end, and with every slosh the globe on the cabinet rocks",
              [wb, globe, twin] + spl, 0.3, 0.95, moves=[stone, tilt, gp])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
