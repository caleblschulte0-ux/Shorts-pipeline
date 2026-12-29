"""a plastic spoon's worth in the brain (Nihart, Campen et al., University of New Mexico, Nature Medicine, February 3,
2025: human brain samples from 2024 held a median 4,917 micrograms of plastic a gram, about half a percent by weight,
about 50% more than in 2016 and about ten times more than liver and kidney): a daily-pipeline GROUNDED explainer staged
with store/director.py. Five beats, five built places, one locked lens each: in a dark gallery he shines a torch through a
glass head and inside its pink brain a white plastic spoon grows out of drifting flakes; on a sunny shore of litter he
brings a hammer down on a plastic bottle on a rock and it bursts into white flakes that blow away; in a red-lit tunnel
of a blood vessel he hauls the chain of an iron gate down across it, and the red cells stop at the bars while the white
flakes slip through; in a desert lab at night he opens the valve over two tall glass columns, one under a brain and one
under a liver, and white flakes fill the brain's ten times higher; in a bright white hall he tips a jar of flakes into
the newer of two glass brains and the spoon inside it grows past the older one's."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent is not None: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _meshes(o): return [x for x in _tree(o) if x.type == 'MESH']


def alpha(m, a):
    try:
        bs = m.node_tree.nodes.get("Principled BSDF"); bs.inputs["Alpha"].default_value = a; m.blend_method = 'BLEND'
    except Exception:
        pass
    return m


def glass(name="clear glass", a=0.18):
    return alpha(_mat(name, "#E4F0F4", rough=0.04), a)


def brain_mat():
    return FX.ph_mat("brown_mud", scale=0.08, tint="#F0A8B0", name="brain pink", bump=2.5, rough=0.4, paint=True)


def plastic_mat():
    return _mat("plastic white", "#F4F4F0", rough=0.3)


def brain(name, r=0.12, see=None):
    """a brain at the shorts' scale: two wrinkled pink halves either side of a groove, a cerebellum tucked under the
    back; built round the origin, then placed by its root"""
    root = _E(name); m = brain_mat()
    if see is not None: m = alpha(m, see)
    for sd in (-1, 1):
        K.sph(name + " half", (sd * r * 0.47, 0, 0), r, m, scale=(0.5, 0.82, 0.62), parent=root, seg=40, ring=24)
    K.sph(name + " cerebellum", (0, r * 0.55, -r * 0.42), r * 0.42, m, scale=(1.0, 0.7, 0.5), parent=root, seg=24, ring=14)
    K.cyl(name + " stem", (0, r * 0.35, -r * 0.7), r * 0.13, r * 0.5, m, v=16, parent=root)
    return root


def spoon(name, s=1.0, bright=False):
    """a white plastic spoon lying along +X: an oval bowl and a flat handle; origin at its middle. bright: a faint
    self-light so it stays solid white seen through the glass and the brain"""
    root = _E(name); m = _mat("plastic white bright", "#FFFFFF", rough=0.3, emit=0.6) if bright else plastic_mat()
    K.sph(name + " bowl", (-0.05 * s, 0, 0), 0.03 * s, m, scale=(1.3, 0.85, 0.3), parent=root, seg=24, ring=12)
    K.box(name + " handle", (0.045 * s, 0, 0.004 * s), (0.11 * s, 0.014 * s, 0.004 * s), m, bev=0.002, parent=root)
    return root


def flakes(s, centre, n, spread, t_in, t_out, seed=0, size=0.012, gather=None, name="plastic flake"):
    """white flakes of plastic drifting round centre from t_in; with gather they shrink away into that point by t_out
    (the spoon they become)"""
    rnd = random.Random(seed); m = plastic_mat(); out = []
    for k in range(n):
        p = Vector(centre) + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * spread
        o = K.box(name, tuple(p), (size, size * 0.7, size * 0.15), m, bev=0.0); o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3))
        end = Vector(gather) if gather is not None else p + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.5, 1))) * spread * 0.6
        o.scale = (0, 0, 0); o.keyframe_insert("scale", frame=1)
        for t, sc, loc in ((t_in, 0.0, p), (t_in + 0.05, 1.0, p), (t_out - 0.03, 1.0 if gather is None else 0.6, p.lerp(end, 0.85)), (t_out, 1.0 if gather is None else 0.0, end)):
            f = D._F(s.T(t)); o.scale = (sc, sc, sc); o.location = loc; o.keyframe_insert("scale", frame=f); o.keyframe_insert("location", frame=f)
        out.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in out}
    return out


def grow(s, o, keys):
    """o scales through keys [(t, scale)]"""
    for t, k in keys:
        o.scale = (k, k, k); o.keyframe_insert("scale", frame=D._F(s.T(t)))
    s._caused = getattr(s, "_caused", set()) | {o.name}


def ceiling(s, w, d, h, wood="#3A2E26", lamps=((0.3, 0.4), (1.4, 0.9)), shade="#2B2B2B"):
    """the room's ceiling is a built thing, not a blank plane: the ceiling texture, beams across it both ways, and
    pendant lamps hanging on cords"""
    try:
        cm = FX.ph_mat("ceiling_interior", scale=0.6, name="ceiling tiles", bump=0.6)
        for o in bpy.context.scene.objects:
            if "ceiling" in o.name.lower() and o.type == 'MESH': o.data.materials.clear(); o.data.materials.append(cm)
    except Exception:
        pass
    bm = _mat("ceiling beam", wood, rough=0.55)
    x = w[0]
    while x < w[1]:
        K.box("ceiling beam", (x, (d[0] + d[1]) / 2, h - 0.04), (0.06, d[1] - d[0], 0.08), bm, bev=0.004); x += 0.45
    y = d[0]
    while y < d[1]:
        K.box("ceiling beam", ((w[0] + w[1]) / 2, y, h - 0.04), (w[1] - w[0], 0.06, 0.08), bm, bev=0.004); y += 0.45
    sm = _mat("lamp shade", shade, rough=0.35, metal=0.6); lm = _mat("lamp bulb", "#FFE9B8", emit=6.0)
    for lx, ly in lamps:
        K.cyl("lamp cord", (lx, ly, h - 0.2), 0.004, 0.4, _mat("lamp cord", "#111111"), v=8)
        K.cyl("lamp shade", (lx, ly, h - 0.42), 0.08, 0.08, sm, v=24)
        K.sph("lamp bulb", (lx, ly, h - 0.47), 0.03, lm)


# ---------------------------------------------------------------------------------------------------------- the shots
def shot1():
    """a dark gallery: a glass head on a plinth at his side, a white plastic spoon lying inside its see-through pink
    brain from the first frame; he raises a torch and shines it through the glass while white flakes drift in and the
    spoon grows"""
    s = D.Shot(globals(), "moonlit_glass_head_gallery")
    s.room(floor="black_painted_planks", wall="painted_plaster_wall", tint="#2E3440", w=(-1.9, 2.4), d=(-3.6, 1.6), h=1.45,
           window=(-1.4, -0.4), sky="night", sun_az=-120, lamp=12.0, trim="#1E222A", floor_tile=1.0)
    ceiling(s, (-1.9, 2.4), (-3.6, 1.6), 1.45, wood="#1C1F26", lamps=((0.2, 0.6), (1.2, 1.0), (-0.8, 0.9)))
    s.hero(u=0.26, height=0.4, face_v=0.5, cam_h=0.85, yaw=25)
    hp = s.hand_point("R", (0.6, 0.9, -0.05), 0.0)
    R = 0.22
    px, py = hp.x + R * 0.9, hp.y + 0.05
    ztop = hp.z - 0.3 - 0.06
    stone = FX.ph_mat("white_plaster_02", scale=0.4, tint="#D9D4CA", name="plinth stone", bump=0.4)
    K.box("plinth", (px, py, ztop / 2), (0.36, 0.36, ztop), stone, bev=0.01)
    K.cyl("glass head neck", (px, py, ztop + 0.05), 0.08, 0.1, glass("head glass"), v=32)
    hz = ztop + 0.1 + R
    head = K.sph("glass head", (px, py, hz), R, glass("head glass", 0.12), scale=(0.85, 0.95, 1.0), seg=48, ring=24)
    br = brain("glass head brain", r=0.12, see=0.4); br.location = (px, py + 0.02, hz + 0.03)
    spc = (px, py + 0.02, hz + 0.03)
    sp = spoon("brain spoon", s=1.0, bright=True); sp.location = spc; sp.rotation_euler = (RAD(15), RAD(-35), RAD(-10))
    grow(s, sp, [(0.0, 1.25), (0.3, 1.25), (0.8, 1.5), (1.0, 1.5)])
    s.glow(Vector((spc[0] - 0.12, spc[1] - 0.25, spc[2] + 0.12)), power=18, col=(1.0, 0.98, 0.95), r=0.05, name="spoon light")
    flakes(s, (px, py - 0.05, hz + 0.05), 26, 0.1, 0.25, 0.78, seed=3, size=0.012, gather=spc)
    s.glow(Vector((px - 0.1, py - 0.6, hz + 0.5)), power=70, col=(0.85, 0.9, 1.0), r=0.2, name="gallery spot")
    s.glow(Vector((hp.x - 0.3, hp.y - 0.7, hp.z + 0.3)), power=25, col=(1.0, 0.95, 0.9), r=0.3, name="fill on him")
    # his torch: he raises it and shines it through the glass head, and the beam lights the spoon inside the brain
    lo = s.hand_point("R", (0.4, 0.8, -0.5), 0.0); up = s.hand_point("R", (0.35, 0.7, -0.22), 0.0)
    torch = _E("torch", loc=tuple(lo))
    K.cyl("torch body", tuple(lo), 0.026, 0.17, _mat("torch black", "#1A1B1E", rough=0.4, metal=0.5), rot=(0, RAD(90), 0), v=16, parent=torch)
    K.cyl("torch lens", (lo.x + 0.088, lo.y, lo.z), 0.031, 0.012, _mat("torch lens", "#FFF4D6", emit=8.0), rot=(0, RAD(90), 0), v=16, parent=torch)
    s.handle(torch, [(0.0, lo), (0.08, lo), (0.26, up), (1.0, up)], side="R", back=None, both=False, under=0.0, lead=0.6)
    s.glow(Vector((px - R * 0.6, py - 0.05, hz)), power=35, col=(1.0, 0.95, 0.8), keys=[(0.0, 0.0), (0.24, 0.0), (0.3, 1.0), (1.0, 1.0)], r=0.08, name="torch beam")
    top = Vector((px, py, hz))
    bm = FX.ph_mat("white_plaster_02", scale=0.4, tint="#BFB8AC", name="bust plaster", bump=0.4)
    for x, y in ((-1.2, 1.1), (1.6, 1.2), (0.6, 1.35)):
        K.box("gallery plinth", (x, y, 0.3), (0.3, 0.3, 0.6), stone, bev=0.01)
        K.sph("gallery bust", (x, y, 0.75), 0.13, bm, scale=(0.8, 0.9, 1.1))
        K.cyl("gallery bust neck", (x, y, 0.63), 0.05, 0.08, bm, v=16)
    for x in (-0.6, 1.1, 2.0): s.model("hanging_picture_frame_01", at=(x, 1.56, 0.9), yaw=0)
    s.touch = ("glass head:glass head brain", "glass head:brain spoon", "glass head:plastic flake", "glass head brain:brain spoon", "glass head brain:plastic flake",
               "brain spoon:plastic flake", "plastic flake:plastic flake", "glass head neck:plinth", "glass head neck:glass head", "gallery bust:gallery plinth",
               "gallery bust neck:gallery", "glass head neck:glass head brain", "torch:")
    s.act([(0.02, "look", top), (0.04, "face", "determined"), (0.3, "look", sp), (0.44, "face", "surprised"), (0.66, "face", "alarmed"), (0.84, "look", "lens"), (0.88, "face", "worried")])
    s.happens("in a dark gallery a clear glass head stands on a plinth beside him with a white plastic spoon lying inside its see-through pink brain; he raises a torch and shines it through the glass, and white flakes of plastic drift into the brain and the spoon grows",
              [head] + _meshes(br) + _meshes(sp) + _meshes(torch), 0.08, 0.8, moves=_meshes(sp) + _meshes(torch))
    return s.done()


def shot2():
    """a sunny shore of litter: he brings a hammer down on a plastic bottle standing on a rock, and the bottle bursts
    into white flakes that blow away on the wind"""
    s = D.Shot(globals(), "sunny_shore_bottle_crumble"); s.sky("day", sun_az=-100)
    s.hero(u=0.26, height=0.36, face_v=0.46, cam_h=0.85, yaw=25)
    FX.ground("sand", area=(-14, 14, -6, 30), relief=0.03)
    K.box("sea", (0.0, 16.0, -0.02), (60.0, 16.0, 0.02), _mat("sea blue", "#2F7FA0", rough=0.08), bev=0.0)
    hp = s.hand_point("R", (0.65, 0.9, -0.2), 0.0)
    S = s.hand_point("R", (0.55, 0.85, -0.3), 0.0)              # his hand when the hammer lands, tipped flat toward the rock
    rx, ry = S.x + 0.17, S.y
    rtop = S.z - 0.19 + 0.12
    rock = K.sph("flat rock", (rx + 0.03, ry + 0.03, (rtop - 0.02) / 2), 0.15, FX.ph_mat("gray_rocks", scale=0.3, tint="#C9C2B6", name="shore rock", bump=1.2), scale=(1.0, 0.9, (rtop - 0.02) / 0.3 + 0.05), seg=24, ring=12)
    bt = _E("plastic bottle", loc=(rx, ry, rtop))
    bm = alpha(_mat("bottle plastic", "#B8DDEB", rough=0.15), 0.55)
    K.cyl("plastic bottle body", (rx, ry, rtop + 0.07), 0.035, 0.14, bm, v=24, parent=bt)
    K.cyl("plastic bottle neck", (rx, ry, rtop + 0.16), 0.014, 0.04, bm, v=16, parent=bt)
    K.cyl("plastic bottle cap", (rx, ry, rtop + 0.185), 0.016, 0.014, _mat("cap blue", "#1E5FB0", rough=0.4), v=16, parent=bt)
    K.cyl("plastic bottle label", (rx, ry, rtop + 0.07), 0.036, 0.05, _mat("label red", "#C8302A", rough=0.5), v=24, parent=bt)
    hm = _E("hammer")
    K.cyl("hammer handle", (0, 0, 0.08), 0.012, 0.22, _mat("hammer wood", "#9A6B3E", rough=0.6), v=12, parent=hm)
    K.box("hammer head", (0, 0, 0.2), (0.11, 0.035, 0.035), _mat("hammer steel", "#5E6368", rough=0.35, metal=0.9), bev=0.005, parent=hm)
    t_hit = 0.42
    up = s.hand_point("R", (0.45, 0.95, 0.05), 0.0); strike = Vector(S)
    rest = s.hand_point("R", (0.45, 0.9, -0.45), 0.0)
    s.handle(hm, [(0.0, rest), (0.16, rest), (0.3, up), (t_hit, strike), (0.6, strike + Vector((-0.02, 0, 0.04)))], side="R", back=None, both=False, under=0.0, lead=0.5)
    hm.rotation_mode = 'XYZ'
    for t, a in ((0.0, 0), (0.16, 0), (0.3, 20), (t_hit, 85), (0.6, 70), (1.0, 70)):
        hm.rotation_euler = (0, RAD(a), 0); hm.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s.appear(bt, t_hit, show=False)
    s.flash(Vector((rx, ry - 0.1, rtop + 0.1)), t_hit, power=40.0, col=(1.0, 1.0, 1.0), dur=0.3, r=0.1, name="burst flash")
    s.debris(Vector((rx, ry, rtop + 0.06)), 80, t_hit, plastic_mat(), speed=1.2, size=(0.015, 0.035), seed=7, spread=1.2, up=0.9, ground_z=0.0)
    s.debris(Vector((rx, ry, rtop + 0.06)), 20, t_hit, bm, speed=1.1, size=(0.01, 0.025), seed=11, spread=1.0, up=0.8, ground_z=0.0)
    s.shake(t_hit + 0.01, amp=0.015, dur=0.3)
    rnd = random.Random(5)
    for k in range(14):
        p = s.at(rnd.uniform(0.45, 1.0), rnd.uniform(1.6, 4.5))
        b = K.cyl("litter bottle", (p.x, p.y, 0.03), 0.03, 0.12, alpha(_mat(f"litter plastic {k % 3}", ("#B8DDEB", "#D9E8C8", "#F0F0EA")[k % 3], rough=0.2), 0.7), rot=(RAD(90), 0, rnd.uniform(0, 3)), v=16)
    for k in range(6):
        p = s.at(rnd.uniform(0.0, 1.0), rnd.uniform(2.0, 5.0))
        K.sph("litter bag", (p.x, p.y, 0.03), 0.08, _mat("bag plastic", ("#EDEDE8", "#3C3C40")[k % 2], rough=0.6), scale=(1.2, 0.9, 0.35))
    for u, d in ((0.05, 3.0), (0.9, 5.5)): s.model("boulder_01", at=tuple(s.at(u, d)), yaw=40, scale=0.6)
    s.model("lifebuoy", at=tuple(s.at(0.75, 6.0)), yaw=30)
    cliff = FX.ph_mat("cliff_side", scale=2.0, name="shore cliff", bump=1.5)
    for u, d, r in ((-0.3, 9.0, 2.6), (1.3, 11.0, 3.2), (0.55, 14.0, 2.2)):
        p = s.at(u, d); K.sph("shore cliff", (p.x, p.y, 0.0), r, cliff, scale=(1.4, 0.8, 0.9), seg=24, ring=12)
    s.model("modular_wooden_pier", at=tuple(s.at(0.9, 7.5)), yaw=80)
    for u, d in ((0.1, 5.0), (0.98, 4.2)): s.model("island_tree_01", at=tuple(s.at(u, d)), yaw=20, scale=0.5)
    s.touch = ("plastic bottle:flat rock", "hammer:plastic bottle", "litter bottle:", "litter bag:", "debris:", "flat rock:")
    s.act([(0.02, "look", bt), (0.04, "face", "determined"), (t_hit, "face", "surprised"), (0.6, "look", "lens"), (0.66, "face", "alarmed"), (0.86, "face", "worried")])
    s.happens("on a sunny shore covered in plastic litter he brings a hammer down on a plastic bottle standing on a rock, and it bursts into a spray of tiny white flakes that blow away",
              _meshes(bt) + _meshes(hm), 0.16, 0.7, moves=_meshes(hm))
    return s.done()


def shot3():
    """a red-lit tunnel, the inside of a blood vessel: red cells and white flakes flow toward the lens; he hauls down
    the chain of an iron gate that drops across the tunnel, and the red cells stop at its bars while the flakes slip
    straight through"""
    s = D.Shot(globals(), "red_vessel_gate_tunnel"); s.sky("night", sun_az=0)
    s.hero(u=0.24, height=0.36, face_v=0.46, cam_h=0.85, yaw=22)
    wall = FX.ph_mat("brown_mud", scale=0.5, tint="#8E2A2E", name="vessel wall", bump=1.6, rough=0.3)
    R = 1.9
    for k in range(32):
        a = 2 * math.pi * k / 32
        pnl = K.box("vessel wall", (0.6 + R * math.cos(a), 3.0, R - 0.4 + R * math.sin(a)), (2 * math.pi * R / 32 + 0.02, 9.0, 0.06), wall, bev=0.0)
        pnl.rotation_euler = (0, -(a + math.pi / 2), 0)
    K.cyl("vessel end", (0.6, 7.45, R - 0.4), R + 0.05, 0.05, wall, rot=(RAD(90), 0, 0), v=48)
    K.box("vessel floor", (0.6, 3.0, -0.02), (2.4, 9.0, 0.04), wall, bev=0.0)
    s.glow(Vector((0.6, 1.0, 1.6)), power=420, col=(1.0, 0.45, 0.42), r=0.6, name="vessel light")
    s.glow(Vector((0.9, 3.5, 2.4)), power=300, col=(1.0, 0.4, 0.38), r=0.6, name="vessel light high")
    s.glow(Vector((-0.4, -0.8, 1.0)), power=120, col=(1.0, 0.85, 0.8), r=0.5, name="fill on him")
    gx, gy = 0.95, 1.7
    iron = _mat("gate iron", "#2E2F33", rough=0.4, metal=0.85)
    gate = _E("iron gate", loc=(0, 0, 0))
    for k in range(7): K.cyl("gate bar", (gx - 0.6 + 0.2 * k, gy, 1.3), 0.02, 2.6, iron, v=12, parent=gate)
    for z in (0.15, 0.8, 1.5, 2.2): K.box("gate rail", (gx, gy, z), (1.3, 0.04, 0.04), iron, bev=0.004, parent=gate)
    K.box("gate post", (gx - 0.75, gy, 1.4), (0.08, 0.08, 2.8), iron, bev=0.006); K.box("gate post", (gx + 0.75, gy, 1.4), (0.08, 0.08, 2.8), iron, bev=0.006)
    hp = s.hand_point("R", (0.5, 0.9, 0.3), 0.0); lo = s.hand_point("R", (0.55, 0.9, -0.3), 0.0)   # a full overhead haul down
    grip = _E("gate chain grip", loc=tuple(hp))
    K.cyl("gate chain handle", tuple(hp), 0.02, 0.1, _mat("chain grip red", "#B02A1E", rough=0.4), rot=(0, RAD(90), 0), v=12, parent=grip)
    t0, t1 = 0.18, 0.4
    s.handle(grip, [(0.0, Vector(hp)), (t0, Vector(hp)), (t1, Vector(lo)), (1.0, Vector(lo))], side="R", back=None, both=False, under=0.0, lead=0.6)
    chain = K.cyl("gate chain", (0, 0, 0), 0.016, 1.0, FX.ph_mat("brown_mud", scale=0.02, tint="#C8A870", name="gate rope", bump=2.0, rough=0.8), v=8)
    top = Vector((gx - 0.75, gy, 2.6))
    wheel = _E("gate pulley", loc=tuple(top))     # the rope runs over a pulley on the post: he hauls, the wheel turns, the gate drops
    K.cyl("gate pulley wheel", tuple(top), 0.14, 0.05, iron, rot=(0, RAD(90), 0), v=24, parent=wheel)
    for k in range(4): K.box("gate pulley spoke", tuple(top), (0.012, 0.26, 0.02), _mat("pulley brass", "#B08A3A", rough=0.3, metal=0.9), bev=0.002, parent=wheel).rotation_euler = (RAD(45 * k), 0, 0)
    wheel.rotation_mode = 'XYZ'
    for t, a in ((0.0, 0), (t0, 0), (t1, 260), (1.0, 260)):
        wheel.rotation_euler = (RAD(a), 0, 0); wheel.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s._caused = getattr(s, "_caused", set()) | {wheel.name}
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); bpy.context.view_layer.update(); g = grip.matrix_world.translation; v = top - g
        chain.location = (top + g) / 2; chain.scale = (1, 1, v.length); chain.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
        chain.keyframe_insert("location", frame=f); chain.keyframe_insert("scale", frame=f); chain.keyframe_insert("rotation_euler", frame=f)
    s.sc.frame_set(1)
    s.move(gate, [(0.0, (0, 0, 2.6), None), (t0, (0, 0, 2.6), None), (t1, (0, 0, 0.0), None), (1.0, (0, 0, 0.0), None)], ease=True, by="machine")
    s._caused = getattr(s, "_caused", set()) | {chain.name}
    rnd = random.Random(2); cell_m = _mat("blood cell red", "#C2232C", rough=0.35); cells = []
    for k in range(22):
        x = gx + rnd.uniform(-0.55, 0.55); z = rnd.uniform(0.25, 2.4); y0 = rnd.uniform(5.0, 8.0)
        c = K.cyl("red blood cell", (x, y0, z), 0.09, 0.035, cell_m, rot=(RAD(90), 0, rnd.uniform(0, 3)), v=24)
        stop = gy + 0.12 + 0.1 * (k % 3)
        s.move(c, [(0.0, (x, y0, z), None), (0.5, (x, max(stop, y0 - 4.5 * 0.5), z), None), (1.0, (x, max(stop, y0 - 4.5), z), None)], ease=False, by="water")
        cells.append(c)
    fl = []
    for k in range(24):
        x = gx + rnd.uniform(-0.55, 0.55); z = rnd.uniform(0.25, 1.6); y0 = rnd.uniform(3.0, 7.0)
        o = K.box("plastic flake", (x, y0, z), (0.11, 0.07, 0.008), _mat("plastic shard bright", "#FFFFFF", rough=0.25, emit=1.2), bev=0.0); o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), 0)
        s.move(o, [(0.0, (x, y0, z), None), (1.0, (x, y0 - 5.5, z - 0.1), None)], ease=False, by="water")
        fl.append(o)
    s.touch = ("red blood cell:red blood cell", "plastic flake:", "red blood cell:vessel", "gate:vessel", "gate post:vessel", "gate chain:", "gate pulley:", "gate bar:vessel", "gate rail:vessel", "red blood cell:gate")
    s.act([(0.02, "look", grip), (0.04, "face", "determined"), (t1, "look", gate), (0.5, "face", "surprised"), (0.62, "face", "alarmed"), (0.84, "look", "lens"), (0.88, "face", "worried")])
    s.happens("in a red-lit tunnel inside a blood vessel he hauls down the chain of an iron gate that drops across it; the red blood cells pile up against its bars while the white plastic flakes slip straight through toward him",
              _meshes(gate) + cells + fl, t0, 0.95, moves=_meshes(gate) + fl)
    return s.done()


def shot4():
    """a desert lab at night: two tall glass columns stand under one pipe, a pink brain on top of one and a dark red
    liver on the other; he turns the valve wheel and white flakes pour in, the brain's column filling ten times higher"""
    s = D.Shot(globals(), "night_desert_lab_two_columns")
    s.room(floor="concrete_floor_02", wall="white_rough_plaster", tint="#C9D3D6", w=(-1.9, 2.6), d=(-3.6, 1.9), h=1.9,
           window=(-1.5, -0.3), sky="night", sun_az=-100, lamp=140.0, trim="#9AA6AA", floor_tile=1.0)
    ceiling(s, (-1.9, 2.6), (-3.6, 1.9), 1.9, wood="#5E676B", lamps=((0.0, 0.8), (1.6, 1.2)), shade="#DADDE0")
    s.hero(u=0.24, height=0.36, face_v=0.46, cam_h=0.85, yaw=25)
    hp = s.hand_point("R", (0.45, 0.75, -0.05), 0.0)
    steel = _mat("lab steel", "#9EA4A8", rough=0.3, metal=0.85)
    H = 0.95; cols = []
    for k, (dx, name) in enumerate(((0.24, "brain"), (0.56, "liver"))):
        x, y = hp.x + dx, hp.y + 0.35
        K.cyl(f"{name} column glass", (x, y, H / 2 + 0.05), 0.13, H, glass(f"{name} column glass", 0.15), v=40)
        K.cyl(f"{name} column foot", (x, y, 0.025), 0.155, 0.05, steel, v=40)
        fill = K.cyl(f"{name} column flakes", (x, y, 0.06), 0.12, 0.02, FX.ph_mat("white_rough_plaster", scale=0.2, tint="#F2F2EE", name="flake pile", bump=1.4), v=40)
        K.box(f"{name} plate", (x, y - 0.158, 0.1), (0.2, 0.004, 0.07), _mat("plate band", "#F4F2EC", rough=0.5), bev=0.0)
        K.text(f"{name} plate text", name.upper(), (x, y - 0.162, 0.08), 0.05, (RAD(90), 0, 0), _mat("plate ink", "#14161A", rough=0.5))
        cols.append((x, y, fill, name))
    bx, by, bfill, _ = cols[0]; lx, ly, lfill, _ = cols[1]
    br = brain("column brain", r=0.14); br.location = (bx, by, H + 0.2)
    K.sph("column liver", (lx, ly, H + 0.12), 0.13, FX.ph_mat("brown_mud", scale=0.2, tint="#6E1F22", name="liver red", bump=1.0, rough=0.3), scale=(1.4, 0.9, 0.55))
    K.cyl("feed pipe", ((bx + lx) / 2, by, H + 0.45), 0.03, (lx - bx) + 0.3, steel, rot=(0, RAD(90), 0), v=16)
    for x in (bx, lx): K.cyl("feed drop", (x + 0.12, by - 0.12, H * 0.6 + 0.3), 0.012, H * 0.9, steel, v=12)
    # the valve: a red wheel at his hand on a pipe up from the floor
    vx, vy, vz = hp.x, hp.y, hp.z
    K.cyl("valve pipe", (vx, vy + 0.1, vz / 2), 0.025, vz, steel, v=16)
    wheel = _E("valve wheel", loc=(vx, vy, vz))
    red = _mat("valve red", "#B8261C", rough=0.4)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.07, minor_radius=0.012, location=(vx, vy, vz), rotation=(RAD(90), 0, 0))
    w = bpy.context.active_object; w.name = "valve wheel rim"; w.data.materials.append(red); w.parent = wheel; w.matrix_parent_inverse = wheel.matrix_world.inverted()
    for a in (0, 60, 120): K.box("valve wheel spoke", (vx, vy, vz), (0.14, 0.012, 0.012), red, bev=0.0, parent=wheel).rotation_euler = (0, RAD(a), 0)
    grip_p = Vector((vx + 0.07, vy - 0.01, vz))
    gp = _E("valve grip", loc=tuple(grip_p)); gp.parent = wheel; gp.matrix_parent_inverse = wheel.matrix_world.inverted()
    t0, t1 = 0.14, 0.42
    wheel.rotation_mode = 'XYZ'
    for t, a in ((0.0, 0), (t0, 0), (t1, -200), (1.0, -200)):
        wheel.rotation_euler = (0, RAD(a), 0); wheel.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s._caused = getattr(s, "_caused", set()) | {wheel.name, w.name}
    keys = []
    for i in range(9):
        t = t0 + (t1 - t0) * i / 8; a = RAD(-200 * i / 8)
        keys.append((t, Vector((vx + 0.07 * math.cos(a), vy - 0.01, vz - 0.07 * math.sin(a)))))
    s.handle(_E("valve hand point"), [(0.0, keys[0][1])] + keys + [(1.0, keys[-1][1])], side="R", back=0.4, both=False, under=0.0, lead=0.6)
    for fill, x, y, top_h in ((bfill, bx, by, H * 0.95), (lfill, lx, ly, H * 0.095)):
        for t, h in ((0.0, 0.02), (t1 - 0.05, 0.02), (0.82, top_h), (1.0, top_h)):
            fill.scale = (1, 1, h / 0.02); fill.location = (x, y, 0.05 + h / 2); f = D._F(s.T(t))
            fill.keyframe_insert("scale", frame=f); fill.keyframe_insert("location", frame=f)
        s._caused = getattr(s, "_caused", set()) | {fill.name}
    flakes(s, (bx, by, H * 0.7), 22, 0.12, t1 - 0.05, 0.85, seed=8, size=0.014)
    s.glow(Vector((bx, by - 0.5, 1.4)), power=60, col=(1.0, 0.95, 0.9), r=0.3, name="column light")
    s.model("metal_toolbox", at=(-1.2, 1.2, 0), yaw=20); s.model("desk_lamp_arm_01", at=(-0.9, 1.6, 0), yaw=0)
    s.model("clipboard", at=(lx + 0.5, ly + 0.2, 0), yaw=30)
    s.touch = ("column glass:column flakes", "column glass:column foot", "column flakes:column foot", "column brain:feed", "column liver:feed", "feed pipe:feed drop", "feed drop:column",
               "valve:valve", "valve pipe:valve wheel", "plastic flake:", "column brain:column glass", "column liver:column glass", "valve hand point:", "plate:column foot", "plate text:plate")
    s.act([(0.02, "look", wheel), (0.04, "face", "determined"), (t1, "look", bfill), (0.5, "face", "surprised"), (0.7, "face", "alarmed"), (0.86, "look", "lens"), (0.9, "face", "worried")])
    s.happens("in a lab at night he spins a red valve wheel and white plastic flakes pour into two tall glass columns, one under a pink brain and one under a dark red liver; the brain's column fills almost to the top, ten times higher than the liver's",
              _meshes(wheel) + [bfill, lfill] + _meshes(br), t0, 0.9, moves=_meshes(wheel) + [bfill, lfill])
    return s.done()


def shot5():
    """a bright white museum room: two glass specimen jars on plinths marked 2016 and 2024, a see-through pink brain in
    each with a white plastic spoon inside it, the 2024 spoon bigger; the 2024 jar stands at his side, and he tips a jar of
    flakes into its open top and its spoon grows bigger still"""
    s = D.Shot(globals(), "white_museum_two_brains")
    s.room(floor="herringbone_parquet", wall="white_rough_plaster", tint="#F2EFE8", w=(-1.9, 2.6), d=(-3.6, 1.6), h=1.6,
           window=(-1.5, -0.5), sky="day", sun_az=-150, lamp=120.0, trim="#D8D2C6", floor_tile=0.8)
    ceiling(s, (-1.9, 2.6), (-3.6, 1.6), 1.6, wood="#8C7A64", lamps=((0.1, 0.7), (1.3, 1.1)), shade="#F2EEE6")
    s.hero(u=0.24, height=0.4, face_v=0.5, cam_h=0.85, yaw=25)
    hp = s.hand_point("R", (0.6, 0.9, 0.05), 0.0)
    stone = FX.ph_mat("white_plaster_02", scale=0.4, tint="#E2DDD3", name="plinth stone", bump=0.3)
    ink = _mat("plaque ink", "#14161A", rough=0.5); band = _mat("plaque band", "#F4F2EC", rough=0.5)
    JR, JH = 0.13, 0.28
    ztop = hp.z - 0.08 - JH
    spoons = []
    piles = []
    pile_m = FX.ph_mat("white_rough_plaster", scale=0.06, tint="#FAFAF6", name="plastic pile", bump=2.5)
    for k, (dx, dy, year, s0) in enumerate(((-0.06 + JR, 0.0, "2024", 1.0), (-0.06 + 3.4 * JR, 0.2, "2016", 1.0))):
        x, y = hp.x + dx, hp.y + dy
        K.box(f"plinth {year}", (x, y, ztop / 2), (0.34, 0.34, ztop), stone, bev=0.01)
        K.box(f"plaque {year}", (x, y - 0.172, ztop - 0.07), (0.22, 0.004, 0.08), band, bev=0.0)
        K.text(f"plaque {year} text", year, (x, y - 0.176, ztop - 0.09), 0.06, (RAD(90), 0, 0), ink)
        K.cyl(f"specimen jar {year}", (x, y, ztop + JH / 2), JR, JH, glass(f"jar {year}", 0.14), v=48)
        K.cyl(f"specimen jar {year} rim", (x, y, ztop + JH), JR + 0.006, 0.012, _mat("jar rim", "#C9CED2", rough=0.3, metal=0.8), v=48)
        b = brain(f"jar brain {year}", r=0.09, see=0.3); b.location = (x, y, ztop + 0.2)
        sp = spoon(f"spoon {year}", s=0.8, bright=True); sp.location = (x, y, ztop + 0.21); sp.rotation_euler = (RAD(15), RAD(-35), RAD(-10)); sp.scale = (s0, s0, s0)
        spoons.append(sp)
        # the plastic taken out of that year's brains, heaped on the jar floor: the 2024 heap ends half again as tall
        pl = _E(f"plastic pile {year}", loc=(x, y, ztop + 0.004))
        K.cyl(f"plastic pile {year} body", (x, y, ztop + 0.004 + 0.035), JR - 0.012, 0.07, pile_m, v=40, parent=pl)
        K.sph(f"plastic pile {year} mound", (x, y, ztop + 0.004 + 0.07), JR - 0.014, pile_m, scale=(1, 1, 0.25), parent=pl, seg=32, ring=12)
        piles.append(pl)
    pl24 = piles[0]
    for t, k in ((0.0, 1.0), (0.5, 1.0), (0.8, 1.5), (1.0, 1.5)):
        pl24.scale = (1, 1, k); pl24.keyframe_insert("scale", frame=D._F(s.T(t)))
    s._caused = getattr(s, "_caused", set()) | {pl24.name}
    # the then-mark: a red band round the 2024 jar at the height the 2016 heap reached
    bpy.ops.mesh.primitive_torus_add(major_radius=JR + 0.004, minor_radius=0.004, location=(hp.x - 0.06 + JR, hp.y, ztop + 0.004 + 0.07 + (JR - 0.014) * 0.25))
    tm = bpy.context.active_object; tm.name = "then mark 2016"; tm.data.materials.append(_mat("then mark red", "#D0302A", rough=0.4, emit=0.4))
    sp24 = spoons[0]; x24, y24 = hp.x - 0.06 + JR, hp.y
    grow(s, sp24, [(0.0, 1.0), (0.5, 1.0), (0.8, 1.2), (1.0, 1.2)])
    jar = _E("flake cup")
    K.cyl("flake cup glass", (0, 0, 0.06), 0.055, 0.12, glass("cup glass", 0.3), v=24, parent=jar)
    K.cyl("flake cup flakes", (0, 0, 0.04), 0.05, 0.07, FX.ph_mat("white_rough_plaster", scale=0.1, tint="#F4F4F0", name="cup flakes", bump=1.2), v=24, parent=jar)
    over = Vector(hp) + Vector((0.0, 0.0, 0.02))
    s.handle(jar, [(0.0, "out"), (0.14, "out"), (0.36, over), (0.8, over)], side="R", back=None, both=False, lead=0.5)
    jar.rotation_mode = 'XYZ'
    for t, a in ((0.0, 0), (0.4, 0), (0.5, 100), (0.72, 100), (0.8, 0), (1.0, 0)):
        jar.rotation_euler = (0, RAD(a), 0); jar.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    flakes(s, (x24, y24 - 0.05, ztop + JH * 0.6), 18, 0.06, 0.5, 0.8, seed=12, size=0.012, gather=(x24, y24, ztop + 0.1))   # they settle onto the 2024 heap as it rises
    s.glow(Vector((hp.x - 0.3, hp.y - 0.7, hp.z + 0.3)), power=25, col=(1.0, 0.95, 0.9), r=0.3, name="fill on him")
    for x in (-1.2, 2.2): K.cyl("hall column", (x, 1.45, 0.8), 0.1, 1.6, stone, v=32)
    for x in (-0.5, 1.4): s.model("hanging_picture_frame_01", at=(x, 1.56, 0.95), yaw=0)
    s.model("potted_plant_01", at=(-1.1, 1.0, 0), yaw=0, scale=0.8)
    s.touch = ("specimen jar:spoon", "specimen jar:jar brain", "specimen jar:plastic flake", "jar brain:spoon", "jar brain:plastic flake", "spoon:plastic flake", "plastic flake:plastic flake",
               "plinth:specimen jar", "plaque:plinth", "hall column:room", "flake cup:", "cup flakes:cup glass", "specimen jar:specimen jar", "jar brain:jar brain", "plastic pile:", "then mark:")
    s.act([(0.02, "look", jar), (0.04, "face", "determined"), (0.48, "look", sp24), (0.6, "face", "surprised"), (0.82, "look", spoons[1]), (0.88, "look", "lens"), (0.92, "face", "worried")])
    s.happens("in a bright white museum room two glass jars stand on plinths marked 2016 and 2024, each with a see-through pink brain holding a white plastic spoon over a white heap of plastic on its floor; he tips a cup of white flakes into the 2024 jar and its heap rises half again as tall, well above a red mark at the 2016 heap's height",
              _meshes(jar) + _meshes(pl24) + _meshes(piles[1]), 0.14, 0.85, moves=_meshes(jar) + _meshes(pl24))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
