"""A hidden glacier lake floods Juneau every summer (Eos/AGU: the Mendenhall River crested at a record 16.65 feet on
13 August 2025, beating 2024's 15.99; Suicide Basin, a bowl left by a retreating side glacier, fills with meltwater
behind the Mendenhall Glacier's ice and drains out beneath it once the water lifts the ice; Alaska Beacon: the city's
HESCO barrier levee held). Five built places, a planned size and move each: the glacier rim, where a slab of the ice
wall calves into the turquoise lake below him (wide, crane up); a Juneau backyard where the river climbs a tall gauge
past the 2023 and 2024 marks (medium, push); the bare rock bowl where meltwater pours off the ice and the lake rises
round the rock he stands on (close, rack); the ice dam, where the water lifts the ice and bursts out under it at him
(wide, dolly zoom); the riverbank, where he lowers a scanned barrier cube into the wall with an excavator as icebergs
rush past the houses (medium, orbit)."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
HOUSE = "2b90d4b8ffa64ace97c293b770d00e48"        # a scanned wooden house (models.json house 0)
HESCO = "ab21217481094e9a84f989e71fd56a59"        # a scanned HESCO barrier cube
DIGGER = "a805e66f565a412682ac8ce45ab9ac3e"       # a scanned excavator
GLACIER = "5e85cea18e0d453d878ce089da4b0a92"      # a photogrammetry scan of a real glacier wall (Svalbard)
YETI = "dc7ae2194c504a79bbe20fa450be6ad6"       # a white yeti (Sketchfab, CC-BY)
SERACS = "933b3c2ee51c48bb958d06655d1ff8bd"       # a cluster of ice seracs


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


def ice_mat():
    """glacier ice: blue-white, streaked with grey rock dirt, veined deeper blue, bumped"""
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
    E[0].position = 0.0; E[0].color = (*K.lin("#5F95B8"), 1)
    E[1].position = 0.55; E[1].color = (*K.lin("#CFE6F2"), 1)
    e2 = E.new(0.85); e2.color = (*K.lin("#F0F6F9"), 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    dr = N.new("ShaderNodeValToRGB"); D2 = dr.color_ramp.elements
    D2[0].position = 0.62; D2[0].color = (0, 0, 0, 1); D2[1].position = 0.72; D2[1].color = (0.7, 0.7, 0.7, 1)
    L.new(wv.outputs["Fac"], dr.inputs["Fac"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    L.new(dr.outputs["Color"], mix.inputs[0]); L.new(ramp.outputs["Color"], mix.inputs[6]); mix.inputs[7].default_value = (*K.lin("#7C7670"), 1)
    L.new(mix.outputs[2], b.inputs["Base Color"])
    bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.6; bm.inputs["Distance"].default_value = 0.08
    L.new(nz.outputs["Fac"], bm.inputs["Height"]); L.new(bm.outputs["Normal"], b.inputs["Normal"])
    return m


def berg(name, loc, r, rnd, squash=0.7):
    """a floating chunk of glacier ice: angular, flat-faced, dirt-streaked"""
    return FX.block(name, loc, r, ice_mat(), rnd, squash=squash)


def ice_wall(name, x0, x1, y, h, seed=0, depth=6.0):
    """the face of the Mendenhall Glacier: a ragged cliff of ice, seracs standing out of it"""
    rnd = random.Random(seed); out = []
    x = x0
    while x < x1:
        w = rnd.uniform(1.2, 2.6); hh = h * rnd.uniform(0.75, 1.1)
        o = K.box(name, (x + w / 2, y + rnd.uniform(-0.4, 0.5) + depth / 2, hh / 2 - 0.4), (w, depth, hh), ice_mat(), bev=0.25)
        o.rotation_euler = (rnd.uniform(-0.05, 0.05), rnd.uniform(-0.06, 0.06), rnd.uniform(-0.08, 0.08)); out.append(o)
        x += w * 0.85
    return out


def ice_cliff(name, x0, x1, y, h, seed=0, z0=-1.0, step=0.18):
    """the face of the Mendenhall Glacier: one continuous cliff of ice, its face carved into tall seracs and grooves,
    its top edge ragged, standing at y and facing the lens (a heightfield turned upright)"""
    def d(x, v):
        col = abs(math.sin(x * 1.1 + 1.4 * FX.fbm(x * 0.2, v * 0.05, seed))) ** 0.6
        return 0.9 * col + 0.7 * FX.fbm(x * 0.5, v * 0.5, seed + 3) + 0.25 * FX.fbm(x * 2.0, v * 1.6, seed + 7)
    top = lambda x: h * (0.86 + 0.14 * FX.fbm(x * 0.35, 0.0, seed + 11))
    o = FX.grid(name, x0, x1, 0.0, h, lambda x, v: d(x, v) if v < top(x) else d(x, v) + (v - top(x)) * 3.0, ice_mat(), step=step)
    o.rotation_euler = (RAD(90), 0, 0); o.location = (0, y, z0)
    return o


def lake(area, z, name="glacier lake", col="#3E9DA8"):
    """milky turquoise glacier meltwater"""
    return FX.water(area=area, z=z, col=col, wave=0.12, rough=0.05, name=name)["water"]


def gauge(name, p, top=2.2):
    """a river staff gauge: a white board on a steel post, black foot marks, red high-water tags"""
    root = _E(name, loc=tuple(p))
    steel = _mat("gauge steel", "#8A9096", rough=0.4, metal=0.8)
    K.box(name + " post", (p.x, p.y + 0.08, p.z + top / 2 - 0.3), (0.04, 0.04, top + 0.6), steel, bev=0.004, parent=root)
    K.box(name + " board", (p.x, p.y, p.z + top / 2), (0.16, 0.02, top), _mat("gauge white", "#F2F2EC", rough=0.5), bev=0.002, parent=root)
    blk = _mat("gauge black", "#151515", rough=0.5)
    for k in range(int(top / 0.1) + 1):
        z = p.z + k * 0.1; wide = k % 5 == 0
        K.box(name + " mark", (p.x - (0.0 if wide else 0.03), p.y - 0.012, z), (0.1 if wide else 0.05, 0.004, 0.012), blk, bev=0.0, parent=root)
    return root


def shot1():
    """FEELING: dread. TECHNIQUE: WIDE (Data about 0.14 of the frame) on the glacier rim at noon, the turquoise lake
    full of icebergs under the ice wall; the lens cranes up and over him to show how much water the ice is holding.
    Blocking: Data on a rock ledge, the lake below and beyond him, the ragged blue ice cliff across it. Performance: a
    tower of the ice wall breaks off and crashes into the lake; the wave rolls the icebergs; he turns to it, alarmed,
    then to us. The cut: the lake's water to the river's water in shot 2."""
    s = D.Shot(globals(), "glacier_rim_ice_lake_icebergs")
    s.sky("noon", sun_az=-40, strength=1.0)
    s.hero(u=0.32, height=0.14, face_v=0.3, cam_h=0.9, yaw=-20)
    drop = lambda x, y: -max(0.0, y - 0.9) * 1.2 + 0.08 * math.sin(x * 0.7)
    s.ground("rock", area=(-30, 30, -6, 2.2), zfn=drop, relief=0.12, name="rim rock")
    lk = lake((-40, 40, 2.0, 40), -1.2)
    wall = [ice_cliff("ice wall", -40, 40, 15.0, 8.0, seed=3, z0=-1.6)]
    s.real(SERACS, at=(-6.0, 12.0, -1.3), yaw=30, height=1.6, name="berg field")
    s.ground("snow", area=(-60, 60, 19.0, 70), zfn=lambda x, y: 6.0 + (y - 19) * 0.25 + 0.8 * FX.fbm(x * 0.1, y * 0.1, 2), step=1.0, name="glacier top")
    s.ground("mountain", area=(-70, -18, 4, 70), zfn=lambda x, y: (-18 - x) * 0.6 + 1.5 * FX.fbm(x * 0.08, y * 0.08, 5), step=1.0, name="valley wall")
    rnd = random.Random(11); bergs = []
    for k in range(16):
        q = Vector((rnd.uniform(-12, 12), rnd.uniform(4.5, 12.0), -1.2))
        bergs.append(berg(f"berg {k}", (q.x, q.y, q.z + 0.05), rnd.uniform(0.25, 0.8), rnd))
    tower = K.box("calving tower", (2.6, 13.4, 3.2), (2.4, 2.0, 8.4), ice_mat(), bev=0.3)
    s.move(tower, [(0.0, (2.6, 13.4, 3.2), (0, 0, 0)), (0.3, (2.6, 13.4, 3.2), (0, 0, 0)), (0.42, (2.6, 12.6, 2.2), (-18, 0, 4)),
                   (0.62, (2.6, 10.6, -2.4), (-70, 0, 10)), (1.0, (2.6, 10.3, -3.4), (-84, 0, 12))], by="slide")
    for k, b in enumerate(bergs[:8]):                           # the wave rolls the near bergs toward him
        p0 = Vector(b.location)
        s.move(b, [(0.0, tuple(p0), (0, 0, 0)), (0.5, tuple(p0), (0, 0, 0)), (0.75, tuple(p0 + Vector((0, -0.6, 0.15))), (6, 4, k * 7)),
                   (1.0, tuple(p0 + Vector((0, -0.9, 0.0))), (2, 1, k * 9))], by="water")
    s.debris(Vector((2.6, 11.0, -1.0)), 60, 0.58, _mat("spray white", "#F4F8FA", rough=0.2), speed=3.5, size=(0.05, 0.14), seed=3, spread=2.6, up=2.2, ground_z=-1.2)
    s.debris(Vector((2.6, 12.4, 3.0)), 30, 0.42, ice_mat(), speed=1.0, size=(0.08, 0.25), seed=4, spread=1.2, up=0.4, ground_z=-1.2)
    s.shake(0.58, amp=0.02, dur=0.6)
    s.act([(0.36, "turn", 40, 1.3)])
    s.act([(0.02, "look", "lens"), (0.04, "face", "worried"), (0.34, "look", tower, 0.8), (0.42, "face", "alarmed"), (0.85, "look", "lens", 0.8)])
    s.touch = ("berg:glacier lake", "berg:berg", "ice wall:glacier lake", "ice wall:ice wall", "ice wall:glacier top", "calving tower:ice wall",
               "calving tower:glacier lake", "rim rock:glacier lake", "valley wall:glacier lake", "valley wall:ice wall", "valley wall:glacier top", "calving tower:berg")
    s.happens("on the glacier rim a tower of the blue ice wall breaks off and crashes into the turquoise lake below him; the wave rolls the icebergs",
              [tower] + bergs[:8], 0.3, 0.75, moves=[tower] + bergs[:8])
    s.crane(0.2, 1.0, 0.7, look=Vector((0.8, 7.0, 0.6)), k=0.0)
    return s.done()


def shot2():
    """FEELING: danger. TECHNIQUE: CLOSE (about 0.42) in a Juneau backyard at dusk; it opens tight on him and pulls back
    to show the yard going under. Blocking: Data on the back lawn, the wooden house behind him, spruces, the lawn running
    down to the river. Performance: the brown river with ice in it spreads up the lawn toward him and the houses; it
    runs over his feet and on across the yard; he turns from it to us."""
    s = D.Shot(globals(), "riverside_backyard_flood_gauge")
    s.sky("dusk", sun_az=160, strength=0.8)
    s.hero(u=0.42, height=0.42, face_v=0.5, cam_h=0.4, yaw=30)
    zf = lambda x, y: -0.05 * max(0.0, x - 0.2) + 0.015 * math.sin(y * 0.7)   # flat yard, the lawn running down to the river at frame right
    s.ground("lawn", area=(-30, 40, -6, 30), zfn=zf, relief=0.04, name="back lawn")
    lv0, lv1 = -0.42, 0.05
    riv = FX.water(area=(-10, 40, -10, 40), z=lv0, col="#4F4632", wave=0.55, rough=0.22, drift=(-0.5, 0.25), name="mendenhall river")["water"]   # brown, choppy, moving
    s.move(riv, [(0.0, (0, 0, 0), None), (0.08, (0, 0, 0), None), (0.85, (0, 0, lv1 - lv0), None), (1.0, (0, 0, lv1 - lv0 + 0.003), None)], by="water")
    s.real(HOUSE, at=(-1.4, 5.2, 0.0), yaw=195, height=4.0, name="river house")
    s.real(HOUSE, at=(-7.5, 7.5, 0.0), yaw=170, height=4.2, name="river house 2")
    ice_cliff("far glacier", -10, 50, 42.0, 9.0, seed=5, z0=-1.0, step=0.5)
    for k, x in enumerate((-12, -9, -15, -6, -18)):
        s.real("spruce", at=(x, 20.0 + 3 * (k % 2), 0.0), height=8.0 + k % 3, name=f"far spruce {k}", pick=k % 2)
    for k, (x, y) in enumerate(((-5.0, 7.5), (4.2, 8.0), (7.0, 6.5), (-6.5, 3.5))):
        s.real("spruce", at=(x, y, zf(x, y)), height=6.0 + k, name=f"yard spruce {k}", pick=k % 2)
    lvl = lambda u: lv0 + (lv1 - lv0) * min(1.0, max(0.0, (u - 0.08) / 0.77))
    rnd = random.Random(21); bergs = []
    for k in range(7):
        x0 = rnd.uniform(5.0, 9.0); y0 = rnd.uniform(-1.0, 4.0); dx = rnd.uniform(2.0, 3.5)
        b = berg(f"river ice {k}", (x0, y0, lvl(0.0) - 0.04), rnd.uniform(0.1, 0.22), rnd)
        s.move(b, [(u, (x0 - dx * u, y0 + 1.5 * u, lvl(u) - 0.04), (0, 0, 80 * u)) for u in (0.0, 0.25, 0.5, 0.75, 1.0)], by="water")
        bergs.append(b)
    s.act([(0.02, "look", "lens"), (0.04, "face", "worried"), (0.22, "look", Vector((4.0, 2.0, 0.0)), 0.9), (0.55, "look", Vector((0.6, -0.2, 0.0)), 1.0),
           (0.62, "face", "alarmed"), (0.66, "turn", -12, 1.8), (0.9, "look", "lens", 1.0)])
    s.touch = ("back lawn:mendenhall river", "river ice:mendenhall river", "river ice:river ice", "river ice:back lawn", "river house:back lawn", "river house:mendenhall river",
               "yard spruce:back lawn", "yard spruce:mendenhall river", "far spruce:mendenhall river", "far spruce:back lawn")
    s.happens("in a Juneau backyard at dusk the brown river with ice in it spreads up the lawn, runs over his feet and on across the whole yard to the houses",
              [riv] + bergs, 0.08, 0.85, moves=[riv] + bergs)
    s.reveal(0.0, 0.45, tight=0.62)
    return s.done()


def shot3():
    """FEELING: mystery, then a laugh. TECHNIQUE: MEDIUM (about 0.3) in the bare grey rock bowl under the ice; a rack
    from him to what the ice gives up. Blocking: Data on a boulder in the bowl, the ice wall standing over it.
    Performance: the ice melts back off the bowl and leaves a yeti standing where it was frozen; meltwater pours in
    and the bowl fills round his boulder; the yeti lurches forward at him and he jumps, then looks to us."""
    s = D.Shot(globals(), "bare_rock_basin_meltwater")
    s.sky("day", sun_az=60, strength=1.1)
    s.hero(u=0.42, height=0.3, face_v=0.45, cam_h=0.9, yaw=-28)
    bowl = lambda x, y: 0.0 if (x * x + (y - 1.0) ** 2) < 2.0 else 0.25 * ((x * x + (y - 1.0) ** 2) ** 0.5 - 1.41) ** 1.3
    s.ground("scree", area=(-30, 30, -6, 40), zfn=lambda x, y: -0.6 + bowl(x, y) * 2.0 + 0.1 * FX.fbm(x * 0.5, y * 0.5, 7), relief=0.1, name="basin rock")
    FX.block("standing boulder", (0, 0, -0.3), 0.45, _mat("boulder grey", "#77736E", rough=0.85), random.Random(3), squash=0.7)
    pool = lake((-12, 12, -4, 14), -0.58, name="basin meltwater", col="#2C7B86")
    s.move(pool, [(0.0, (0, 0, 0), None), (0.4, (0, 0, 0), None), (0.9, (0, 0, 0.5), None), (1.0, (0, 0, 0.52), None)], by="water")
    wall = [ice_cliff("basin ice", -8, 10, 2.6, 4.6, seed=8, z0=-0.7)]
    s.move(wall[0], [(0.0, (0, 2.6, -0.7), None), (0.08, (0, 2.6, -0.7), None), (0.4, (0, 5.2, -0.9), None), (1.0, (0, 5.4, -0.9), None)], by="slide")
    yeti = s.real(YETI, at=(1.5, 3.4, 0.0), yaw=0, height=2.4, name="thawed yeti")    # frozen in the ice until it melts off him
    s.move(yeti, [(0.0, (1.5, 3.4, 0.0), (0, 0, 0)), (0.52, (1.5, 3.4, 0.0), (0, 0, 0)), (0.6, (1.42, 2.95, 0.0), (6, 0, -6)),
                  (0.66, (1.38, 2.8, 0.0), (2, 0, -8)), (1.0, (1.38, 2.8, 0.0), (0, 0, -8))], by="self")
    lip = Vector((0.9, 4.6, 1.3))
    wm = _mat("meltwater stream", "#D8EEF2", rough=0.05)
    for k in range(14):
        s.debris(lip, 70 + 6 * k, 0.05 + 0.065 * k, wm, speed=0.6, size=(0.04, 0.09), seed=60 + k, spread=0.18, up=0.05, ground_z=-0.6)
    s.act([(0.02, "look", "lens"), (0.04, "face", "worried"), (0.2, "look", pool, 0.9), (0.4, "look", yeti, 1.2), (0.45, "turn", 5, 0.6),
           (0.58, "face", "surprised", 1.4), (0.8, "turn", -28, 0.6), (0.86, "look", "lens", 0.8), (0.88, "face", "wry")])
    s.touch = ("basin rock:basin meltwater", "standing boulder:basin meltwater", "standing boulder:basin rock", "basin ice:basin rock", "basin ice:basin meltwater", "basin ice:basin ice",
               "meltwater stream:basin ice", "meltwater stream:basin meltwater", "meltwater stream:basin rock", "thawed yeti:basin ice", "thawed yeti:basin rock", "thawed yeti:basin meltwater")
    s.happens("the side glacier melts back off a bare rock bowl, then meltwater pours off it and the bowl fills round the boulder he stands on; a yeti that was frozen in the ice is left standing and lurches at him", [pool, yeti] + wall, 0.08, 0.9, moves=[pool, yeti] + wall)
    s.rack(0.42, 0.56, Vector((1.4, 3.0, 1.4)))
    return s.done()


def shot4():
    """FEELING: danger (the cold open). TECHNIQUE: WIDE (about 0.2) at the foot of the ice dam; a dolly zoom as it
    goes. Blocking: Data on the shore rocks at the dam's foot, the lake behind the ice above him. Performance: the ice
    dam lifts, tips, and a torrent bursts out from under it straight at him; spray hits him; he throws up his arms,
    then looks to us."""
    s = D.Shot(globals(), "ice_dam_lifting_burst")
    s.sky("day", sun_az=-120, strength=1.1)
    s.hero(u=0.5, height=0.2, face_v=0.36, cam_h=1.0, yaw=5)
    s.ground("shore", area=(-30, 30, -6, 5.2), zfn=lambda x, y: 0.04 * FX.fbm(x * 0.6, y * 0.6, 3) - max(0.0, y - 3.0) * 0.1, relief=0.08, name="dam shore")
    dam = _E("ice dam", loc=(0.0, 4.0, 0.0))
    parts = [ice_cliff("dam ice", -30, 30, 5.0, 4.5, seed=13, z0=-0.6)]
    for o in parts:
        mw = o.matrix_world.copy(); o.parent = dam; o.matrix_world = mw
    s.move(dam, [(0.0, (0.0, 4.0, 0.0), (0, 0, 0)), (0.28, (0.0, 4.0, 0.0), (0, 0, 0)), (0.45, (0.0, 4.1, 0.7), (-4, 1, 0)), (1.0, (0.0, 4.2, 1.1), (-6, 1.5, 0))], by="water")
    gush = _mat("burst water", "#E6F3F5", rough=0.05)
    for k in range(22):
        s.debris(Vector((rnd_x(k), 4.6, 0.3)), 110, 0.34 + 0.028 * k, gush, speed=5.0, size=(0.07, 0.2), seed=80 + k, spread=0.7, up=0.45, ground_z=0.0)
    flood = lake((-30, 30, -6, 6.5), -0.2, name="burst flood", col="#4A8E96")
    s.move(flood, [(0.0, (0, 0, 0), None), (0.45, (0, 0, 0), None), (1.0, (0, 0, 0.3), None)], by="water")
    rnd = random.Random(31); bergs = []
    for k in range(6):
        x0 = rnd.uniform(-4, 4)
        b = berg(f"burst ice {k}", (x0, 4.6, 0.25), rnd.uniform(0.2, 0.45), rnd)
        s.move(b, [(0.0, (x0, 4.6, 0.25), (0, 0, 0)), (0.4 + 0.03 * k, (x0, 4.6, 0.25), (0, 0, 0)), (0.75 + 0.03 * k, (x0 * 1.4, 2.2, 0.2), (40, 20, 60)),
                   (1.0, (x0 * 1.6, 1.8, 0.0), (60, 30, 80))], by="water")
        bergs.append(b)
    s.shake(0.36, amp=0.03, dur=0.8)
    s.act([(0.02, "look", "lens"), (0.04, "face", "worried"), (0.3, "look", dam, 0.6), (0.35, "turn", -30, 0.5), (0.4, "face", "alarmed"), (0.78, "turn", 5, 0.5), (0.82, "look", "lens", 0.8)])
    s.touch = ("dam ice:dam ice", "dam ice:dam shore", "dam ice:dam top", "dam ice:burst flood", "burst ice:dam shore", "burst ice:burst flood", "burst ice:burst ice",
               "burst water:burst water", "burst water:dam shore", "burst water:dam ice", "dam shore:burst flood", "dam top:burst flood", "burst ice:dam ice")
    s.happens("the ice dam lifts and tips, and a torrent of water and ice bursts out from under it straight at him", [dam] + parts + bergs, 0.28, 0.8, moves=parts + bergs)
    s.dolly_zoom(0.3, 0.9, k=0.4)
    return s.done()


def rnd_x(k):
    return ((k * 7) % 11 - 5) * 0.7


def shot5():
    """FEELING: resolve. TECHNIQUE: MEDIUM (about 0.36) on the riverbank under an overcast sky; a slow orbit round him.
    Blocking: Data at the excavator's control box beside the line of grey barrier cubes, one gap in it, wooden houses
    behind the wall, the river with ice rushing past on the other side. Performance: he pulls the lever down; the
    barrier cube hanging from the excavator's bucket lowers into the gap; ice rushes past the wall; he turns to us."""
    s = D.Shot(globals(), "riverbank_sandbag_wall_houses")
    s.sky("overcast", sun_az=-80, strength=1.0)
    s.hero(u=0.45, height=0.14, face_v=0.36, cam_h=1.4, yaw=15)
    s.ground("shore", area=(-30, 30, -6, 40), zfn=lambda x, y: 0.02 * math.sin(x * 0.5 + y) - 1.0 * max(0.0, min(1.0, (y - 2.7) / 0.5)), relief=0.05, name="bank gravel")
    ice_cliff("far glacier", -40, 40, 34.0, 8.0, seed=21, z0=-1.0, step=0.5)
    for k, x in enumerate((-9, -4, 3, 8, 13)):
        s.real("spruce", at=(x, 16.0 + (k % 2) * 3, 0.0), height=7.0 + k % 3, name=f"far spruce {k}", pick=k % 2)
    riv = lake((-40, 40, 2.4, 40), -0.25, name="flood river", col="#6A7766")
    s.move(riv, [(0.0, (0, 0, 0), None), (0.75, (0, 0, 0.3), None), (0.95, (0, 0, 1.1), None), (1.0, (0, 0, 1.15), None)], by="water")   # the surge comes up the wall and stops a hand under the top
    cubes = []
    for k in range(-10, 11):
        if k == 1: continue
        cubes.append(s.real(HESCO, at=(k * 0.95, 1.9, 0.0), yaw=0, name=f"barrier {k}"))
    hang = s.real(HESCO, at=(0.95, 1.9, 1.6), yaw=8, name="hanging barrier")
    s.move(hang, [(0.0, (0.95, 1.9, 1.6), (0, 0, 8)), (0.47, (0.95, 1.9, 1.6), (0, 0, 8)), (0.72, (0.95, 1.9, 0.02), (0, 0, 0)), (1.0, (0.95, 1.9, 0.0), (0, 0, 0))], by="machine")
    dig = s.real(DIGGER, at=(3.4, 0.0, 0.0), yaw=200, name="excavator")
    for k, (x, y, yaw) in enumerate(((-3.8, -0.6, 100), (-8.0, -1.5, 95), (-6.4, -4.5, 80))):
        s.real(HOUSE, at=(x, y, 0.0), yaw=yaw, height=4.0, name=f"wall house {k}")
    s.tether("lift chain", _E("chain top", loc=(0.95, 1.9, 3.6)), hang, r=0.02, sag=0.0, b_at=(0, 0, 0.75))
    rnd = random.Random(41); bergs = []
    for k in range(8):
        x0 = rnd.uniform(-14, 0); y0 = rnd.uniform(4.0, 8.0)
        b = berg(f"flood ice {k}", (x0, y0, -0.2), rnd.uniform(0.2, 0.5), rnd)
        s.move(b, [(0.0, (x0, y0, -0.2), (0, 0, 0)), (0.75, (x0 + 6.0, y0 + 0.3, 0.07), (0, 0, 50)), (0.95, (x0 + 8.4, y0 - 0.6, 0.85), (8, 4, 66)), (1.0, (x0 + 9.0, y0 - 0.7, 0.88), (10, 5, 70))], by="water")
        bergs.append(b)
    s.act([(0.04, "turn", -30, 1.5)])     # he turns from the wall to the control post
    lv = s.hand_point("R", (0.5, 0.75, -0.15), 0.4)
    K.box("control post", (lv.x, lv.y + 0.005, (lv.z - 0.04) / 2), (0.04, 0.04, lv.z - 0.04), _mat("post yellow", "#D9A421", rough=0.5), bev=0.004)
    btn = K.cyl("lower button", (lv.x, lv.y, lv.z - 0.02), 0.026, 0.06, _mat("button red", "#C8281E", rough=0.35), v=24)
    s.press(btn, [0.45], side="R", depth=0.008, lift=0.09, dur=0.07, back=1.0, lead=1.2)
    s.act([(0.02, "look", "lens"), (0.04, "face", "determined"), (0.3, "look", btn, 0.8), (0.52, "look", hang, 0.9), (0.7, "face", "happy"), (0.86, "look", "lens", 0.8), (0.88, "face", "wry")])
    s.touch = ("barrier:bank gravel", "barrier:barrier", "hanging barrier:barrier", "hanging barrier:bank gravel", "barrier:flood river", "flood ice:flood river", "flood ice:flood ice",
               "excavator:bank gravel", "wall house:bank gravel", "lift chain:hanging barrier", "control post:bank gravel", "control head:control post", "lower button:control post", "bank gravel:flood river", "flood ice:bank gravel", "flood river:far glacier", "far spruce:flood river")
    s.happens("on the riverbank he presses the red button and a giant grey barrier cube lowers into the last gap in the wall, then the brown flood surges up the wall with ice in it and the wall holds",
              [hang, riv] + bergs, 0.47, 0.95, moves=[hang, riv] + bergs)
    s.orbit(0.1, 1.0, 26)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
