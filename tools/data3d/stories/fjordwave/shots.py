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


def key_emit(s, b, keys):
    for t, v in keys:
        b.inputs["Emission Strength"].default_value = v; b.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))


def _swell(length):
    """a travelling swell: a long rounded hump of green water with a ragged white crest"""
    root = _E("fjord swell")
    LK.sph("fjord swell water", (0, 0, 0), 1.0, _mat("swell green water", "#2E5E58", rough=0.15), scale=(length / 2, 1.1, 0.42), parent=root, seg=48, ring=16)
    rnd = random.Random(3)
    for k in range(int(length * 1.5)):
        LK.sph("fjord swell foam", (rnd.uniform(-length / 2.3, length / 2.3), rnd.uniform(-0.3, 0.2), 0.34 + rnd.uniform(0, 0.08)), rnd.uniform(0.25, 0.45), foam_mat(),
               scale=(1.6, 0.8, 0.5), parent=root, seg=12, ring=8)
    return root


def foam_mat():
    return _mat("white foam spray", "#EEF3F4", rough=0.6)


# ======================================================================================================= shot 1
def shot1():
    """the near shore of Dickson Fjord on a grey day: across the dark water the mountain wall goes up into snow. A whole
    face of the mountain, snow on its top, tips outward off the wall and topples into the fjord; the water bursts up
    where it lands, the swell races across the fjord and the spray hits him and throws him off his feet"""
    s = D.Shot(globals(), "dickson_fjord_cliff_fall")
    s.sky("overcast", sun_az=-30)
    s.hero(u=0.26, height=0.3, face_v=0.42, cam_h=0.6, yaw=22)
    rt, fh, yc = basis(s)
    w, zc = fjord(s, 1.3, 34.0, wall_h=30.0, seed=1)
    FX.rocks(n=12, area=(-5, 6, -1.0, 1.3), size=(0.12, 0.4), seed=5, avoid=lambda x, y: abs(x) < 0.9 and abs(y) < 0.9, tint="#5E5B57")
    # the face that breaks off: one huge slab of the mountain, snow on its top, hinged at the waterline; it tips out
    H = s.at(0.64, 34.8); H.z = -0.8
    hg = _E("mountain face hinge", loc=tuple(H)); hg.rotation_euler = (0, 0, yc)
    rm = FX.ph_mat("gray_rocks", scale=0.6, tint="#9A968F", name="mountain face rock", bump=1.6)
    sn = _mat("slab snow", "#EEF2F4", rough=0.6)
    rnd = random.Random(4)
    # built of broken rock: columns of angular boulders, a ragged top, snow on the top blocks (never a box with a lid)
    for ci, x in enumerate([-7.0 + 1.75 * i for i in range(9)]):
        top_z = rnd.uniform(7.5, 11.5) - 0.12 * abs(x)
        z = 0.6
        while z < top_z:
            r = rnd.uniform(1.0, 1.6)
            for y in (0.9, 2.4):
                o = FX.block(f"mountain face rock {ci}", (0, 0, 0), r, rm, rnd, squash=0.85)
                o.parent = hg; o.location = (x + rnd.uniform(-0.5, 0.5), y + rnd.uniform(-0.3, 0.3), z)
            z += r * 1.25
        for k in range(2):
            o = FX.block(f"mountain face snow {ci}", (0, 0, 0), rnd.uniform(0.9, 1.3), sn, rnd, squash=0.45)
            o.parent = hg; o.location = (x + rnd.uniform(-0.6, 0.6), 1.2 + 1.1 * k, z + 0.1)
    _key(hg, "rotation_euler", [(0.0, Euler((0, 0, yc))), (0.1, Euler((0, 0, yc))), (0.22, Euler((RAD(-6), 0, yc))), (0.38, Euler((RAD(-32), 0, yc))),
                                (0.5, Euler((RAD(-88), 0, yc))), (1.0, Euler((RAD(-92), 0, yc)))], s)
    _key(hg, "location", [(0.0, H), (0.44, H), (0.56, H + Vector((0, 0, -3.5))), (1.0, H + Vector((0, 0, -4.0)))], s)
    caused(s, hg)
    # boulders peeling off its face as it goes
    movers = []
    for k in range(10):
        u = rnd.uniform(0.52, 0.78); a = s.at(u, 35.5); a.z = rnd.uniform(5, 11)
        b = s.at(u + rnd.uniform(-0.04, 0.04), rnd.uniform(28.0, 31.0)); b.z = -1.5
        o = FX.block(f"falling cliff rock {k}", tuple(a), rnd.uniform(1.0, 2.0), rm, rnd, squash=0.7)
        t0 = 0.28 + 0.012 * k; t1 = t0 + 0.18
        s.appear(o, 0.0, show=False); s.appear(o, t0)
        s.fall(o, a, b, t0, t1, spin=(rnd.uniform(-160, 160), rnd.uniform(-90, 90), 0)); movers.append(o)
        s.appear(o, t1 + 0.02, show=False)
    # where it lands the water bursts up; then the swell runs across the fjord at him
    for k, (u, h, t) in enumerate(((0.64, 14.0, 0.5), (0.5, 9.0, 0.52), (0.78, 9.0, 0.53))):
        p = s.at(u, 26.0); p.z = -0.2
        s.dust(p, t, w=9.0, h=h, dur=1.8, col=(0.93, 0.95, 0.97), dens=0.9, seed=k)
    swell = _swell(40.0); swell.rotation_euler = (0, 0, yc)
    a = fh * 26.0 + Vector((0, 0, -0.5)); b = fh * 2.2 + Vector((0, 0, -0.25))
    s.move(swell, [(0.0, a, None), (0.44, a, None), (0.66, b, None), (0.72, b - Vector((0, 0, 0.5)), None)], by="water")
    s.appear(swell, 0.0, show=False); s.appear(swell, 0.44); s.appear(swell, 0.72, show=False)
    p = fh * 1.2; p.z = 0.0
    s.dust(p, 0.66, w=2.6, h=2.2, dur=1.2, col=(0.9, 0.94, 0.96), dens=2.0, seed=9)
    s.shake(0.42, amp=0.035, dur=1.0); s.shake(0.66, amp=0.02, dur=0.4)
    hop(s, [(0.0, 0.0), (0.66, 0.0), (0.7, 0.17), (0.75, 0.19), (0.82, 0.0), (0.86, 0.02), (0.89, 0.0)])
    nm = ["falling cliff rock", "mountain face", "mountain", "scree", "ground", "snow", "fjord water", "shore", "fjord swell", "rock"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", s.at(0.64, 34.0, 7.0)), (0.04, "face", "neutral"), (0.14, "face", "surprised"), (0.44, "look", swell),
           (0.46, "face", "alarmed"), (0.72, "whoa"), (0.9, "look", "lens", 0.9), (0.92, "face", "worried")])
    s.happens("across a grey Arctic fjord a whole face of the mountain, snow on its top, tips off the wall and topples into the water, the water bursts up, the swell races across the fjord and the spray at the shore throws Data off his feet",
              _meshes(hg) + [x for o in movers for x in _meshes(o)] + [swell], 0.1, 0.85, moves=[hg, swell] + movers)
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
    # the strip-chart recorder: paper facing us, scrolling left, a pen on a rail at its right edge
    LEN = 0.36; H = 0.26; X0 = LEN / 2 - 0.03; V = 0.13      # paper width, height, pen x, metres a second
    dc = Vector((hp.x, hp.y, 0)) + rt * 0.36 + fh * 0.04 + Vector((0, 0, top + 0.02 + H / 2))
    paper = _mat("chart paper", "#F3F1E8", rough=0.6); ink = _mat("trace ink", "#1B2230", rough=0.4)
    K.box("recorder case", (dc.x + fh.x * 0.03, dc.y + fh.y * 0.03, top + 0.012 + H / 2), (LEN + 0.06, 0.05, H + 0.03), steel, bev=0.006).rotation_euler = (0, 0, yc)
    K.box("chart paper", (dc.x, dc.y, dc.z), (LEN, 0.006, H), paper, bev=0.0).rotation_euler = (0, 0, yc)
    grid = _mat("chart grid", "#B9C4CF", rough=0.6)
    for k in range(-2, 3):
        q = dc - fh * 0.004 + Vector((0, 0, k * H / 5))
        K.box("chart line", (q.x, q.y, q.z), (LEN, 0.002, 0.002), grid, bev=0.0).rotation_euler = (0, 0, yc)
    T0 = 0.14
    beats = (0.3, 0.5, 0.7, 0.9)
    def pen_z(sec):
        z = 0.004 * math.sin(sec * 23.0)
        for b in beats:
            u = sec - s.T(b)
            if u > 0: z += 0.105 * math.exp(-u * 4.0) * math.sin(u * 2 * math.pi * 5.0)
        return z
    rail = dc + rt * X0 - fh * 0.012
    K.box("pen rail", (rail.x, rail.y, rail.z), (0.008, 0.008, H + 0.02), steel, bev=0.0).rotation_euler = (0, 0, yc)
    head = _E("pen head", loc=tuple(rail))
    LK.box("pen block", (0.035, -0.006, 0), (0.05, 0.016, 0.02), _mat("pen arm red", "#B8322A", rough=0.4), bev=0.0, parent=head)
    LK.sph("pen tip", (0, 0, 0), 0.007, ink, parent=head, seg=10, ring=6)
    _lin_keys(head, "location", lambda sec: Vector((rail.x, rail.y, rail.z + pen_z(sec))), s)
    caused(s, head)
    scroll = _E("paper scroll", loc=tuple(dc - fh * 0.008)); scroll.rotation_euler = (0, 0, yc)
    base = Vector(tuple(dc - fh * 0.008))
    _lin_keys(scroll, "location", lambda sec: base - rt * (V * max(0.0, sec - s.T(T0))), s)
    caused(s, scroll)
    dots = []
    t0s = s.T(T0)
    for f2 in range(int(t0s * D.FPS * 2) + 1, s.NF * 2 + 1):
        sec = f2 / (2.0 * D.FPS)
        if sec >= s.DUR: break
        o = LK.sph("trace dot", (X0 + V * (sec - t0s), 0, pen_z(sec)), 0.0045, ink, parent=scroll, seg=8, ring=5)
        s.appear(o, 0.0, show=False); s.appear(o, sec / s.DUR)
        gone = sec + (LEN - 0.03) / V
        if gone < s.DUR: s.appear(o, gone / s.DUR, show=False)
        dots.append(o)
    s.model("wooden_bookshelf_worn", at=(-0.9, 1.4, 0.0), yaw=0, scale=1.0, name="vault shelf")
    # a world map on the back wall: a light at every station that hears it, flashing on every beat
    mm = K.mat("wall map earth", "#3C6E9E", rough=0.5)
    nt = mm.node_tree; N = nt.nodes; Ln = nt.links; bs = N.get("Principled BSDF")
    tcn = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.6; nz.inputs["Detail"].default_value = 5.0
    Ln.new(tcn.outputs["Object"], nz.inputs["Vector"])
    rp = N.new("ShaderNodeValToRGB"); E_ = rp.color_ramp.elements
    E_[0].position = 0.5; E_[0].color = (*K.lin("#3C6E9E"), 1); E_[1].position = 0.53; E_[1].color = (*K.lin("#C9B98A"), 1)
    Ln.new(nz.outputs["Fac"], rp.inputs["Fac"]); Ln.new(rp.outputs["Color"], bs.inputs["Base Color"])
    K.box("wall map frame", (0.75, 1.585, 1.05), (1.5, 0.02, 0.84), _mat("map frame dark", "#2A2C30", rough=0.5), bev=0.01)
    K.box("wall map", (0.75, 1.57, 1.05), (1.42, 0.02, 0.76), mm, bev=0.0)
    pin = K.mat("station light", "#FF3B2E", rough=0.4, emit=0.0)
    pb_ = [n for n in pin.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]
    pb_.inputs["Emission Color"].default_value = (1.0, 0.2, 0.12, 1)
    ek = [(0.0, 0.0)]
    for b in beats: ek += [(b - 0.01, 0.0), (b, 16.0), (b + 0.07, 16.0), (b + 0.13, 0.0)]
    key_emit(s, pb_, ek)
    rp_ = random.Random(5)
    for k in range(14):
        K.sph(f"station light {k}", (0.75 + rp_.uniform(-0.62, 0.62), 1.555, 1.05 + rp_.uniform(-0.3, 0.3)), 0.022, pin, seg=12, ring=8)
    s.model("desk_lamp_arm_01", at=tuple(bc + rt * 0.28 + fh * 0.16 + Vector((0, 0, top))), yaw=math.degrees(yc) + 200, scale=0.5, name="desk lamp")
    s.glow(tuple(bc + rt * 0.15 + Vector((0, 0, top + 0.35))), power=25.0, col=(1.0, 0.82, 0.55), r=0.15, name="lamp pool")
    s.press(btn, [0.1], side="R", depth=0.01, hover=0.03, lift=0.06, lead=0.6)
    for b in beats: s.shake(b, amp=0.022, dur=0.35)
    hk = [(0.0, 0.0)]
    for b in beats: hk += [(b, 0.0), (b + 0.03, 0.07), (b + 0.07, 0.0)]
    hop(s, hk)
    nm = ["wall map", "station light", "instrument bench", "start post", "start pad", "start button", "recorder case", "chart paper", "chart line", "pen", "trace dot", "desk lamp", "room"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", btn), (0.04, "face", "determined"), (0.2, "look", Vector(dc)), (0.36, "face", "surprised"), (0.6, "face", "alarmed"),
           (0.66, "turn", 0, 1.0), (0.72, "look", "lens", 0.8), (0.86, "face", "worried")])
    s.happens("in a dark seismograph vault Data presses the start button, the chart paper scrolls and every jolt of the room makes the pen kick the same big zigzag again and again",
              _meshes(head) + dots[::6], 0.14, 0.95, moves=[head, scroll])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """the foot of the glacier where it meets the fjord, in sun: a front of dirty blue ice standing in the water, and a
    great overhang of dark rock from the mountain resting on top of it. Data on the shore holds a block of the
    glacier's ice low in his hand and it melts away dripping; behind him the ice front sinks lower and lower, the
    overhang sags down with it, then breaks off and plunges into the fjord in a burst of water"""
    s = D.Shot(globals(), "glacier_toe_ice_cave")
    s.sky("afternoon", sun_az=-40)
    s.hero(u=0.25, height=0.21, face_v=0.4, cam_h=1.5, yaw=26)
    rt, fh, yc = basis(s)
    def zs(x, y): return 0.04 * FX.fbm(x * 0.8, y * 0.8, 3) - (0.0 if y < 2.2 else min(0.6, 0.5 * (y - 2.2)))
    s.ground("shore", area=(-14, 14, -6, 3.6), zfn=zs, step=0.2)
    FX.water(area=(-60, 60, 1.8, 60), z=-0.18, col="#1B3E44", wave=0.25, name="fjord water")
    def zm(x, y): return -0.6 + min(22.0 * (0.55 + 0.45 * abs(math.cos(x * 0.08))), 1.5 * (y - 14.0)) + 2 * FX.fbm(x * 0.1, y * 0.1, 21)
    s.ground("scree", area=(-80, 80, 14.0, 60), zfn=zm, step=0.6, tint="#B8B3AA")
    # the glacier's front: a jumble of big angular ice blocks standing in the water, on a root that sinks as it melts
    gl = _E("glacier root", loc=tuple(s.at(0.62, 11.0) + Vector((0, 0, -0.2)))); gl.rotation_euler = (0, 0, yc)
    rnd = random.Random(7); ice = []
    im = ice_mat()
    for k, x in enumerate([-6.0 + 1.9 * i for i in range(7)]):          # tall blue seracs: a wall of ice, not a rock pile
        ht = rnd.uniform(3.4, 4.6)
        o = LK.box(f"glacier ice front serac {k}", (x + rnd.uniform(-0.3, 0.3), rnd.uniform(0.0, 1.0), ht / 2 - 0.3), (rnd.uniform(1.7, 2.3), 2.2, ht), im, bev=0.35, parent=gl)
        o.rotation_euler = (RAD(rnd.uniform(-4, 4)), RAD(rnd.uniform(-6, 6)), RAD(rnd.uniform(-8, 8))); ice.append(o)
    for k in range(10):
        x = rnd.uniform(-6.0, 6.5); y = rnd.uniform(-1.6, -0.8); z = rnd.uniform(0.0, 0.5)
        o = FX.block(f"glacier ice front {k}", (0, 0, 0), rnd.uniform(0.5, 0.9), im, rnd, squash=0.85)
        _P(o, gl); o.location = (x, y, z); ice.append(o)
    _key(gl, "scale", [(0.0, Vector((1, 1, 1))), (0.08, Vector((1, 1, 1))), (0.6, Vector((1, 1, 0.5))), (1.0, Vector((1, 1, 0.48)))], s)
    caused(s, gl)
    # the overhang: a great slab of the mountain's rock reaching out over the ice, resting on it, hinged at the mountain
    rm = FX.ph_mat("gray_rocks", scale=0.6, tint="#B8B3AA", name="overhang rock", bump=1.6)
    Hp = s.at(0.62, 14.0); Hp.z = 3.6
    hg = _E("overhang hinge", loc=tuple(Hp)); hg.rotation_euler = (0, 0, yc)
    for k in range(26):                                   # a shelf of broken boulders, lit on top, not one dark lid
        o = FX.block(f"rock overhang {k}", (0, 0, 0), rnd.uniform(0.8, 1.3), rm, rnd, squash=0.6)
        o.parent = hg; o.location = (rnd.uniform(-3.4, 3.4), rnd.uniform(-5.0, -0.3), rnd.uniform(0.0, 0.9))
    _key(hg, "rotation_euler", [(0.0, Euler((0, 0, yc))), (0.08, Euler((0, 0, yc))), (0.6, Euler((RAD(-17), 0, yc))), (0.66, Euler((RAD(-24), 0, yc))),
                                (0.78, Euler((RAD(-70), 0, yc))), (1.0, Euler((RAD(-75), 0, yc)))], s)
    _key(hg, "location", [(0.0, Hp), (0.62, Hp), (0.8, Hp + fh * (-1.0) + Vector((0, 0, -4.5))), (1.0, Hp + fh * (-1.0) + Vector((0, 0, -5.0)))], s)
    caused(s, hg)
    s.dust(Hp - fh * 4.5 + Vector((0, 0, -3.0)), 0.78, w=7.0, h=6.0, dur=1.8, col=(0.93, 0.95, 0.97), dens=1.2, seed=4)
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
    s.shake(0.78, amp=0.025, dur=0.5)
    hop(s, [(0.0, 0.0), (0.78, 0.0), (0.86, 0.17), (0.9, 0.18), (0.98, 0.0)])
    nm = ["glacier ice front", "rock overhang", "shore", "scree", "ground", "fjord water", "melt drip", "puddle"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", blk), (0.04, "face", "worried"), (0.3, "look", Vector(Hp) - fh * 3.0, 1.3), (0.34, "face", "surprised"), (0.66, "face", "alarmed"),
           (0.9, "look", "lens", 1.1)])
    s.happens("at the foot of the glacier the ice block in Data's hand melts away dripping while the ice front behind him sinks into the fjord, the rock overhang resting on it sags down with it, then breaks off and plunges into the water in a burst of spray",
              _meshes(blk) + ice + _meshes(hg) + drips, 0.08, 0.85, moves=[blk, gl, hg])
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """down the narrow fjord between two sheer walls, evening: at its far end white water races UP the cliff face, past
    a glass tower standing at the cliff's foot for scale, higher than its roof, then pours back down; the surge runs
    back up the narrow channel and slams the ledge he stands on, drenching him in spray"""
    s = D.Shot(globals(), "fjord_far_shore_wave")
    s.sky("evening", sun_az=15)
    s.hero(u=0.7, height=0.3, face_v=0.4, cam_h=0.55, yaw=-24)
    rt, fh, yc = basis(s)
    C0 = s.at(0.45, 1.0); FAR = 26.0
    def zc(x, y):
        side = max(0.0, abs(x - C0.x) - 5.5)
        r = 2.0 * side + (1.6 * max(0.0, y - FAR))
        return -0.8 + min(30.0 * (0.8 + 0.2 * FX.fbm(x * 0.05, y * 0.05, 4)), r) + 1.5 * FX.fbm(x * 0.15, y * 0.15, 6) * min(1.0, r / 3)
    def zs(x, y): return 0.04 * FX.fbm(x * 0.8, y * 0.8, 4) - (0.0 if y < 1.2 else min(0.7, 0.55 * (y - 1.2)))
    s.ground("rock", area=(-16, 16, -6, 2.6), zfn=zs, step=0.2)
    s.ground("scree", area=(-60, 60, 1.0, FAR + 40), zfn=lambda x, y: zc(x, y) if y > 2.0 else -2.0, step=0.5, tint="#8E8A84")
    s.ground("snow", area=(-60, 60, 1.0, FAR + 40), zfn=lambda x, y: zc(x, y) + 0.3 if zc(x, y) > 18.0 else zc(x, y) - 3.0, step=0.6)
    w = FX.water(area=(-60, 60, 0.6, FAR + 2.0), z=-0.22, col="#1A3533", wave=0.6, name="fjord water")
    # a glass tower standing at the far cliff's foot, for scale
    tq = s.at(0.3, FAR - 3.0); tq.z = -0.5
    tw = _E("skyscraper for scale", loc=tuple(tq)); tw.rotation_euler = (0, 0, yc + RAD(20))
    glass = _mat("tower glass", "#8FB3C7", rough=0.12, metal=0.3); band = _mat("tower band", "#3B4652", rough=0.5)
    LK.box("skyscraper tower", (0, 0, 4.5), (2.0, 2.0, 9.0), glass, bev=0.05, parent=tw)
    for k in range(8): LK.box(f"skyscraper floor line {k}", (0, 0, 1.0 + k * 1.0), (2.06, 2.06, 0.08), band, bev=0.0, parent=tw)
    LK.box("skyscraper roof", (0, 0, 9.1), (2.1, 2.1, 0.3), band, bev=0.02, parent=tw)
    # the run-up: white water climbing the far cliff face, higher than the tower, then pouring back down
    rnd = random.Random(12); white = []
    ru = _E("run-up root", loc=(C0.x, FAR - 0.6, -0.4)); ru.rotation_euler = (RAD(-18), 0, yc)
    L = 26.0; green = _mat("wave green water", "#2C6A62", rough=0.2)
    sheet = LK.box("run-up white water sheet", (0, -0.25, L / 2), (10.0, 0.5, L), foam_mat(), bev=0.2, parent=ru)
    LK.box("run-up green water sheet", (0, 0.1, L / 2 - 0.5), (11.0, 0.5, L - 1.0), green, bev=0.2, parent=ru)
    for k in range(110):                                   # churned foam: many small torn lumps, never a stack of pillows
        sc = (rnd.uniform(0.8, 2.2), rnd.uniform(0.3, 0.6), rnd.uniform(0.5, 1.4))
        o = LK.sph("run-up white water lump", (rnd.uniform(-5.4, 5.4), -0.4 - rnd.uniform(0, 0.5), rnd.uniform(0.5, L + 0.8)), rnd.uniform(0.25, 0.6), foam_mat(), scale=sc, parent=ru, seg=10, ring=7)
        o.rotation_euler = (0, RAD(rnd.uniform(-50, 50)), 0)
    _key(ru, "scale", [(0.0, Vector((1, 1, 0.01))), (0.08, Vector((1, 1, 0.01))), (0.34, Vector((1, 1, 1.0))), (0.42, Vector((1, 1, 1.0))), (0.6, Vector((1, 1, 0.01))), (1.0, Vector((1, 1, 0.01)))], s)
    s.appear(sheet, 0.0); caused(s, ru); white = [ru]
    for k in range(5):
        p = Vector((C0.x + rnd.uniform(-3, 3), FAR + 1.0 + 1.6 * k, 2.0 + 3.2 * k))
        s.dust(p, 0.16 + 0.04 * k, w=6.0, h=5.0, dur=1.6, col=(0.94, 0.96, 0.97), dens=1.0, seed=30 + k)
    for k, (u, t) in enumerate(((0.38, 0.22), (0.55, 0.26), (0.48, 0.44))):
        p = s.at(u, FAR - 0.5); p.z = 10.0 if k < 2 else 2.0
        s.dust(p, t, w=6.0, h=6.0, dur=1.6, col=(0.92, 0.94, 0.95), dens=0.8, seed=10 + k)
    swell = _swell(12.0); swell.rotation_euler = (0, 0, yc)
    a = Vector((C0.x, FAR - 2.0, -0.5)); b = Vector((C0.x * 0.5, 2.2, -0.25))
    s.move(swell, [(0.0, a, None), (0.42, a, None), (0.64, b, None), (0.7, b - Vector((0, 0, 0.6)), None)], by="water")
    s.appear(swell, 0.0, show=False); s.appear(swell, 0.42); s.appear(swell, 0.7, show=False)
    for k, t in enumerate((0.64, 0.68)):
        p = fh * 0.9 + rt * (0.1 * k); p.z = 0.0
        s.dust(p, t, w=2.6, h=2.4, dur=1.4, col=(0.9, 0.94, 0.96), dens=2.6, seed=19 + k)
    s.shake(0.2, amp=0.025, dur=0.8); s.shake(0.64, amp=0.03, dur=0.5)
    hop(s, [(0.0, 0.0), (0.64, 0.0), (0.68, 0.18), (0.73, 0.2), (0.8, 0.0), (0.84, 0.02), (0.87, 0.0)])
    nm = ["scree", "ground", "snow", "fjord water", "rock", "skyscraper", "run-up", "fjord swell"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", Vector((C0.x, FAR, 8.0))), (0.04, "face", "surprised"), (0.3, "face", "alarmed"), (0.42, "look", swell, 1.2),
           (0.7, "whoa"), (0.88, "look", "lens", 0.9), (0.9, "face", "worried")])
    s.happens("at the far end of the narrow fjord white water races up the cliff face, higher than the roof of a glass tower standing at its foot, and pours back down; the surge runs back up the channel and slams the ledge Data stands on, drenching him in spray",
              _meshes(ru) + _meshes(swell), 0.08, 0.8, moves=[ru, swell])
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """a warm tiled bathroom, a deep white bathtub full of water at his side and a globe on the cabinet at its far
    end. He drops a stone into the near end of the tub: the water sloshes up one end, then the other, end to end, and
    with every slosh the globe on the cabinet rocks"""
    s = D.Shot(globals(), "bathroom_tub_globe_shelf")
    s.room(floor="herringbone_parquet", wall="white_plaster_02", tint="#CFE3E0", sky="day", sun_az=-150, lamp=150.0,
           w=(-1.5, 2.8), d=(-3.4, 1.8), window=(1.2, 2.2), trim="#F4F2EC")
    s.hero(u=0.22, height=0.34, face_v=0.5, cam_h=1.35, yaw=32)
    rt, fh, yc = basis(s)
    # the tub: its near end just off his coat, along the frame
    TL, TW, TH = 0.8, 0.46, 0.34
    tc = rt * (0.2 + TL / 2) + fh * 0.04
    tub = _E("bathtub", loc=(tc.x, tc.y, 0)); tub.rotation_euler = (0, 0, yc)
    enamel = _mat("tub enamel white", "#F4F3EF", rough=0.18)
    LK.box("bathtub base", (0, 0, 0.02), (TL, TW, 0.04), enamel, bev=0.01, parent=tub)
    for sy in (-1, 1): LK.box("bathtub side", (0, sy * (TW / 2 - 0.02), TH / 2), (TL, 0.04, TH), enamel, bev=0.012, parent=tub)
    for sx in (-1, 1): LK.box("bathtub end", (sx * (TL / 2 - 0.02), 0, TH / 2), (0.04, TW, TH), enamel, bev=0.012, parent=tub)
    LK.box("bathtub inside", (0, 0, 0.045), (TL - 0.08, TW - 0.08, 0.01), _mat("tub inside", "#DCE6E8", rough=0.25), bev=0.0, parent=tub)
    tilt = _E("bathwater tilt", parent=tub, loc=(0, 0, 0.25))
    wm = _mat("bathwater", "#3F93A8", rough=0.04)
    wb = LK.box("bathwater", (0, 0, 0), (TL - 0.1, TW - 0.1, 0.012), wm, bev=0.0, parent=tilt)
    for sx in (-1, 1): LK.box("bathwater foam", (sx * (TL / 2 - 0.08), 0, 0.008), (0.06, TW - 0.12, 0.01), foam_mat(), bev=0.003, parent=tilt)
    t0 = 0.36
    def slosh(sec):
        u = sec - s.T(t0)
        return 0.0 if u <= 0 else RAD(17.0) * math.exp(-u * 0.35) * math.sin(u * 2 * math.pi * 0.75)
    _lin_keys(tilt, "rotation_euler", lambda sec: Euler((0, slosh(sec), 0)), s)
    caused(s, tilt)
    # the globe on a cabinet past the far end of the tub, rocking with the slosh
    gq = rt * (0.2 + 0.6) + fh * 0.58
    cab = K.box("bath cabinet", (gq.x, gq.y, 0.3), (0.4, 0.32, 0.6), _mat("cabinet sage", "#8FA595", rough=0.6), bev=0.012)
    cab.rotation_euler = (0, 0, yc)
    gp = _E("globe pivot", loc=(gq.x, gq.y, 0.6)); gp.rotation_euler = (0, 0, yc)
    LK.cyl("globe stand", (0, 0, 0.02), 0.06, 0.04, _mat("globe brass", "#A8873E", rough=0.3, metal=0.9), v=24, parent=gp)
    LK.cyl("globe post", (0, 0, 0.07), 0.01, 0.1, _mat("globe brass", "#A8873E", rough=0.3, metal=0.9), v=10, parent=gp)
    gm = K.mat("globe earth", "#2E6FA8", rough=0.35)
    nt = gm.node_tree; N = nt.nodes; Ln = nt.links; bs = N.get("Principled BSDF")
    tcn = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.2; nz.inputs["Detail"].default_value = 4.0
    Ln.new(tcn.outputs["Object"], nz.inputs["Vector"])
    rp = N.new("ShaderNodeValToRGB"); E = rp.color_ramp.elements
    E[0].position = 0.5; E[0].color = (*K.lin("#2E6FA8"), 1); E[1].position = 0.53; E[1].color = (*K.lin("#5E9A4A"), 1)
    Ln.new(nz.outputs["Fac"], rp.inputs["Fac"]); Ln.new(rp.outputs["Color"], bs.inputs["Base Color"])
    globe = LK.sph("globe earth", (0, 0, 0.3), 0.17, gm, parent=gp, seg=40, ring=24)
    rm_ = K.mat("hum ring", "#7FE3FF", rough=0.3, emit=0.0)
    rb_ = [n for n in rm_.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]; rb_.inputs["Emission Color"].default_value = (0.5, 0.9, 1.0, 1)
    rb_.inputs["Emission Strength"].default_value = 6.0
    rings = []
    for k in range(3):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.2, minor_radius=0.008, major_segments=48, minor_segments=8)
        rg = bpy.context.active_object; rg.name = f"hum ring {k}"; rg.data.materials.append(rm_)
        rg.location = (gq.x, gq.y, 0.9); rg.rotation_euler = (RAD(90), 0, yc)
        tk = t0 + 0.08 + 0.11 * k
        _key(rg, "scale", [(0.0, Vector((0.9, 0.9, 0.9))), (tk, Vector((0.9, 0.9, 0.9))), (tk + 0.09, Vector((2.2, 2.2, 2.2)))], s)
        s.appear(rg, 0.0, show=False); s.appear(rg, tk); s.appear(rg, tk + 0.09, show=False); caused(s, rg); rings.append(rg)
    _lin_keys(gp, "rotation_euler", lambda sec: Euler((slosh(sec - 0.15) * 2.2, 0, yc)), s)
    caused(s, gp)
    # the stone: in his hand, dropped at the near end; its twin falls into the water
    dp = s.hand_point("R", (0.45, 0.85, -0.2), 0.3)
    stone = FX.block("dropped stone", (0, 0, 0), 0.055, rock_mat("#5C5955"), random.Random(2), squash=0.8)
    s.handle(stone, [(0.0, "low"), (0.14, (0.55, 0.7, -0.45)), (0.3, dp)], side="R", both=False, back=0.45)
    s.appear(stone, 0.33, show=False)
    twin = FX.block("falling stone", tuple(dp), 0.055, rock_mat("#5C5955"), random.Random(2), squash=0.8)
    s.appear(twin, 0.0, show=False); s.appear(twin, 0.33)
    s.fall(twin, dp, Vector((dp.x, dp.y, 0.08)), 0.33, 0.37, spin=(40, 25, 0))
    sp = Vector((dp.x, dp.y, 0.17))
    s.dust(sp, 0.36, w=0.25, h=0.35, dur=0.9, col=(0.88, 0.94, 0.97), dens=3.0, seed=2)
    spl = s.debris(sp, 8, 0.36, _mat("splash drop", "#CFE6EE", rough=0.05), speed=0.9, size=(0.008, 0.016), seed=6, up=1.5, ground_z=0.0)
    nm = ["bathtub", "bathwater", "falling stone", "bath cabinet", "globe", "hum ring", "room", "debris"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", stone), (0.04, "face", "determined"), (0.34, "look", wb), (0.42, "face", "surprised"), (0.5, "turn", 58, 1.1), (0.58, "look", globe),
           (0.6, "face", "surprised"), (0.84, "look", "lens", 0.9), (0.86, "face", "wry")])
    s.happens("in a tiled bathroom Data drops a stone into the near end of the full bathtub: the water sloshes up one end, then the other, end to end, and with every slosh the globe on the cabinet rocks",
              [wb, globe, twin] + spl, 0.3, 0.95, moves=[stone, tilt, gp])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
