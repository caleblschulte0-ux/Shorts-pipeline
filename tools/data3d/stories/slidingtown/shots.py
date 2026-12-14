"""A whole California neighborhood is sliding into the sea (ABC7 / NASA JPL radar, fall 2024: the Portuguese Bend
landslide in Rancho Palos Verdes moving about four inches a week, up to a foot a week at its fastest; LAist: the
ancient slide rides a buried layer of bentonite clay that the record-wet winters of 2023 and 2024 soaked; the City of
Rancho Palos Verdes: deep dewatering wells pump the water out and the slide has slowed). Five built places, one locked
lens each: an ocean-view driveway where the concrete cracks at his feet and the far half, with a white house on it,
drops away toward the sea; a coast road where he stretches a tape over a crack in the yellow line and the far side
drops and slides away, yanking the tape out of his hand; a backyard by a pool where he pulls a long core out of a
drill and its bottom is wet grey clay; a storm-lit cutaway of the hill where the water he pours sinks to the clay and
the land above slides on it; a sunset bluff where he spins a well's valve open, water gushes out of the hill and the
crack beside him stops opening."""
import math, random
import bpy
from mathutils import Vector, Matrix
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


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


def adopt(parent, *objs):
    """parent things to a moving block of ground, keeping where they are in the world"""
    bpy.context.view_layer.update()
    for o in objs:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_world = mw


def emissive(name, col, strength, rough=0.6):
    m = bpy.data.materials.get(name)
    if m: return m
    m = K.mat(name, col, rough=rough); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*K.lin(col), 1); b.inputs["Emission Strength"].default_value = strength
    return m


def concrete(tint="#C9C4BA"):
    return FX.ph_mat("concrete_floor_02", scale=1.5, tint=tint, name=f"driveway concrete {tint}", bump=0.6)


def asphalt():
    return FX.ph_mat("asphalt_02", scale=1.4, tint="#5A5A5C", name="coast road asphalt", bump=0.8)


def dirt():
    return FX.ph_mat("brown_mud", scale=0.8, tint="#7A6450", name="broken earth", bump=1.4)


def slab(name, x0, x1, y0, y1, th, m, z=0.0):
    """a cast slab from x0..x1, y0..y1, its top at z"""
    return K.box(name, ((x0 + x1) / 2, (y0 + y1) / 2, z - th / 2), (x1 - x0, y1 - y0, th), m, bev=0.01)


def crack_line(name, pts, w, depth, m):
    """a jagged dark crack along world points, as thin dark boxes from point to point"""
    out = []
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        a = Vector(a); b = Vector(b); c = (a + b) / 2; d = b - a
        o = K.box(f"{name} {k}", (c.x, c.y, c.z - depth / 2 + 0.004), (d.length + w, w, depth), m, bev=0.0)
        o.rotation_euler = (0, 0, math.atan2(d.y, d.x)); out.append(o)
    return out


def jag(a, b, n, amp, seed):
    """n+1 points from a to b, each pushed sideways at random by up to amp"""
    rnd = random.Random(seed); a = Vector(a); b = Vector(b); d = b - a
    side = Vector((-d.y, d.x, 0)).normalized()
    return [a + d * (k / n) + side * (rnd.uniform(-amp, amp) if 0 < k < n else 0) for k in range(n + 1)]


def strip(o, *words):
    """take a model's flat cut-out cards (paper trees, png shrubs) off it: they read as cardboard on a real set"""
    for c in list(o.children_recursive):
        if c.type == 'MESH' and any(w in c.name for w in words): bpy.data.objects.remove(c, do_unlink=True)
    return o


def palm(s, name, p, h, seed=0):
    rnd = random.Random(seed)
    return s.real("palm", at=tuple(p), yaw=rnd.uniform(0, 360), height=h, name=name)


def sea(s, y0=30.0, z=-14.0):
    """the Pacific, far below the hill"""
    return FX.water(area=(-200, 200, y0, 420), z=z, col="#1C4A5E", wave=0.6, name="pacific")


# ======================================================================================================= shot 1
def shot1():
    """FEELING: dread (score: dread). TECHNIQUE: a low, locked lens on an ocean-view driveway, the white house and the
    Pacific behind him; the frame opens on a hairline crack already in the concrete. Blocking: Data on the near half
    of the driveway, the house up the drive on the far half, palms either side, the hill falling away to the sea.
    Light: low golden sun from the side. Performance: the crack tears open across the drive at his feet; the far half
    with the house on it lurches down and leans toward the sea; he flinches back and looks from it to us. The cut:
    the torn concrete to the torn road of shot 2."""
    s = D.Shot(globals(), "ocean_view_driveway_house_splits")
    s.sky("afternoon", sun_az=-35, strength=1.0)
    s.hero(u=0.62, height=0.15, face_v=0.40, cam_h=1.3, yaw=-15)
    drop = lambda x, y: -max(0.0, y - 11.0) * 1.1 - 0.04 * math.sin(x * 0.3)        # the hill falls away to the sea behind
    Y0 = 1.25                                                                        # the line the ground tears along
    s.ground("lawn", area=(-40, 40, -6, Y0), zfn=drop, relief=0.05, tint="#B4CC86", name="near lawn")
    sea(s, y0=18.0, z=-9.0)
    blk = _E("far block", loc=(0.0, Y0, 0.0))
    farg = s.ground("lawn", area=(-40, 40, Y0, 60), zfn=drop, relief=0.05, tint="#B4CC86", name="far lawn")["ground"]
    near = slab("drive near", -0.2, 1.9, -1.2, Y0, 0.12, concrete("#E6E1D6"), z=-0.002)
    far = slab("drive far", -0.2, 1.9, Y0, 5.2, 0.12, concrete("#DED8CC"), z=-0.002)
    house = strip(s.real("3eeb7a404c58491dbf3193d059599fed", at=(1.9, 6.6, 0.0), yaw=205, name="white house"), "Trees", "shrub", "shrubs", "Mesh6__29")
    p1 = palm(s, "palm by the garage", (-1.3, 4.4, 0.0), 3.6, seed=1)
    p2 = palm(s, "palm by the street", (-2.6, 0.2, 0.0), 4.2, seed=2)
    # the torn earth: what the opening gap shows, a dark wet trench under the line, its walls broken clods
    K.box("torn soil", (0.0, Y0 + 0.9, -1.0), (40.0, 2.0, 1.6), dirt(), bev=0.0)
    rnd = random.Random(7)
    for k in range(28):
        x_ = rnd.uniform(-4.0, 5.0)
        FX.block("torn clod", (x_, Y0 + rnd.uniform(0.0, 0.5), -rnd.uniform(0.08, 0.3)), rnd.uniform(0.05, 0.12), dirt(), rnd, squash=0.6)
    adopt(blk, farg, far, house, p1)
    pts = jag((-6.0, Y0, 0.012), (6.0, Y0, 0.012), 16, 0.06, 3)
    hair = crack_line("hairline crack", pts, 0.014, 0.02, _mat("crack dark", "#1E1A16", rough=0.9))
    # the far side of the hill tears away from him: it slides toward the sea (+Y), drops, and leans out
    s.move(blk, [(0.0, (0.0, Y0, 0.0), (0, 0, 0)), (0.3, (0.0, Y0, 0.0), (0, 0, 0)), (0.36, (0.05, Y0 + 0.3, -0.25), (-2.5, 0.8, 0)),
                 (0.55, (0.1, Y0 + 1.3, -0.95), (-9.0, 3.6, 0)), (1.0, (0.12, Y0 + 1.5, -1.15), (-10.0, 4.0, 0))], by="slide")
    for o in hair: s.appear(o, 0.32, show=False)
    s.shake(0.31, amp=0.03, dur=0.6)
    s.dust(Vector((0.6, Y0 + 0.2, 0.05)), 0.31, w=3.0, h=0.7, dur=1.6, col=(0.62, 0.56, 0.48), dens=1.4, seed=1.0)
    s.debris(Vector((0.6, Y0 + 0.1, 0.04)), 24, 0.31, concrete("#E6E1D6"), speed=1.2, size=(0.015, 0.04), seed=4, spread=1.6, up=0.7, ground_z=0.0)
    s.act([(0.3, "turn", 30, 2.0), (0.62, "step", (0.0, -0.3))])   # he twists round toward the house as it goes, and backs away from the tear
    s.act([(0.02, "look", "lens"), (0.04, "face", "worried"), (0.32, "face", "alarmed")])
    s.touch = ("drive far:torn soil", "far lawn:torn soil", "far lawn:pacific", "near lawn:pacific", "torn clod:drive far", "torn clod:far lawn", "torn clod:torn soil",
               "torn clod:drive near", "torn clod:near lawn", "white house:torn soil", "white house:far lawn", "white house:drive far", "palm by the garage:far lawn",
               "drive near:torn soil", "drive near:near lawn", "drive far:far lawn", "near lawn:torn soil", "hairline crack:drive", "hairline crack:lawn", "palm by the street:near lawn",
               "white house:torn clod")
    s.happens("on an ocean-view driveway the concrete tears open across the drive at his feet and the far half, with the white house on "
              "it, lurches down and leans away toward the sea", [far, farg] + _meshes(house), 0.3, 0.6, moves=[far, farg])
    s.reveal(0.08, 0.3, tight=0.36, face=(0.5, 0.45))                                   # SCALE: semi-close on his face, then pull way back as the yard tears in two
    return s.done()


def guardrail(name, x0, x1, y, parent=None):
    """a galvanized W-beam guardrail on wooden posts along the sea side of the road"""
    steel = _mat("guardrail steel", "#A9AEB2", rough=0.35, metal=0.9); wood = _mat("guardrail post", "#6A5A48", rough=0.85)
    out = [K.box(name + " beam", ((x0 + x1) / 2, y, 0.42), (x1 - x0, 0.05, 0.16), steel, bev=0.01, parent=parent)]
    x = x0
    while x <= x1:
        out.append(K.box(name + " post", (x, y + 0.06, 0.25), (0.08, 0.08, 0.5), wood, bev=0.006, parent=parent)); x += 1.2
    return out


def stake(name, loc):
    """a surveyor's wooden stake with an orange flag, driven into the ground"""
    o = _E(name)                                         # built at the origin, then placed: K's parent= keeps world positions
    K.box(name + " wood", (0, 0, 0.16), (0.03, 0.03, 0.32), _mat("stake pine", "#C9A672", rough=0.8), bev=0.003, parent=o)
    K.box(name + " flag", (0.035, 0, 0.29), (0.06, 0.004, 0.04), _mat("survey flag", "#FF5A10", rough=0.6), bev=0.0, parent=o)
    o.location = loc
    return o


# ======================================================================================================= shot 2
def shot2():
    """FEELING: danger (score: danger). TECHNIQUE: a high locked lens over a coast road, the Pacific behind it; the
    yellow centre line is the ruler. Blocking: Data on the near half of the road, a survey stake on the far half
    across a fresh crack, the tape stretched between them, the guardrail and the sea behind. Light: hard noon sun.
    Performance: he holds the tape over the crack; the far half of the road lurches away toward the sea and drops,
    the yellow line breaks and steps apart, the tape whips out of its case after it; he jolts and stares at the gap.
    The cut: the torn road to the hole in the ground of shot 3."""
    s = D.Shot(globals(), "coast_road_crack_tape_measure")
    s.sky("noon", sun_az=-30, strength=1.0)
    s.hero(u=0.3, height=0.3, face_v=0.40, cam_h=1.5, yaw=30)
    drop = lambda x, y: -max(0.0, y - 6.5) * 1.3 + 0.03 * math.sin(x * 0.7)
    X0 = 0.75                                                                        # the crack: the road tears along x = X0
    s.ground("shore", area=(-40, X0, -6, 60), zfn=drop, name="near verge")
    sea(s, y0=14.0, z=-11.0)
    blk = _E("far road", loc=(X0, 2.0, 0.0))
    farg = s.ground("shore", area=(X0, 40, -6, 60), zfn=drop, name="far verge")["ground"]
    rA = FX.road(a=(-16.0, 2.0), b=(X0, 2.0), width=2.2, shoulders=0.5, seed=1, name="road near")
    rB = FX.road(a=(X0, 2.0), b=(16.0, 2.0), width=2.2, shoulders=0.5, seed=2, name="road far")
    gA = guardrail("rail near", -10.0, X0 - 0.1, 3.75)
    gB = guardrail("rail far", X0 + 0.1, 12.0, 3.75)
    st = stake("survey stake", (X0 + 0.55, 1.05, 0.0))
    K.box("road gap", (X0 + 0.3, 1.6, -0.75), (0.8, 9.2, 0.9), dirt(), bev=0.0)                  # the earth the gap opens on
    yel = _mat("road yellow", "#E8B820", rough=0.5)
    for nm, xa, xb, par in (("near line", -16.0, X0, None), ("far line", X0, 16.0, None)):
        for dy in (-0.05, 0.05):                                                     # a double yellow centre line
            o = K.box(nm, ((xa + xb) / 2, 2.0 + dy, 0.05), (xb - xa - 0.02, 0.04, 0.01), yel, bev=0.0)
            if nm == "far line": yl_far = o; adopt(blk, o)
    adopt(blk, farg, rB["root"], st, *gB)
    pts = jag((X0, 0.85, 0.05), (X0, 3.15, 0.05), 6, 0.04, 5)
    hair = crack_line("road crack", pts, 0.012, 0.03, _mat("crack dark", "#1E1A16", rough=0.9))
    # his tape: the case in his hand, the blade hooked on the stake across the crack
    case = s.real("tape_measure", at=(0, 0, 0), height=0.09, name="tape case")
    s.act([(0.44, "turn", 58, 1.2)])   # the far side lurches: he twists after it, the whole body
    s.handle(case, [(0.0, (0.55, 0.55, -0.25)), (0.2, (0.62, 0.6, -0.25)), (0.42, (0.62, 0.6, -0.25)), (0.5, (0.7, 0.75, -0.2)), (1.0, (0.62, 0.65, -0.25))],
             side="R", back=None, both=False)
    s.tether("tape blade", case, st, r=0.006, m=_mat("tape yellow", "#F2C21A", rough=0.4, metal=0.2), sag=0.02, b_at=(0, 0, 0.12), n=10)
    s.move(blk, [(0.0, (X0, 2.0, 0.0), (0, 0, 0)), (0.4, (X0, 2.0, 0.0), (0, 0, 0)), (0.47, (X0 + 0.25, 2.35, -0.25), (0, 2.0, 0)),
                 (0.65, (X0 + 0.45, 2.7, -0.42), (0, 3.2, 0)), (1.0, (X0 + 0.5, 2.8, -0.45), (0, 3.5, 0))], by="slide")
    for o in hair: s.appear(o, 0.42, show=False)
    s.shake(0.41, amp=0.035, dur=0.6)
    s.dust(Vector((X0 + 0.2, 2.0, 0.05)), 0.41, w=3.0, h=0.8, dur=1.6, col=(0.66, 0.6, 0.52), dens=1.4, seed=2.0)
    s.debris(Vector((X0 + 0.2, 2.0, 0.05)), 26, 0.41, asphalt(), speed=1.4, size=(0.015, 0.045), seed=8, spread=1.6, up=0.8, ground_z=0.0)
    s.act([(0.02, "look", "lens"), (0.04, "face", "determined"), (0.12, "look", st, 0.8), (0.3, "look", "lens", 0.8), (0.42, "face", "alarmed"), (0.55, "look", st, 0.8),
           (0.85, "look", "lens")])
    s.touch = ("rail far:road gap", "road far stone:road far stone", "far verge:pacific", "near verge:pacific", "road far:road gap", "road near:road gap", "road far:far verge", "road near:near verge", "road far:near verge", "road near:far verge", "survey stake:verge", "survey stake:road", "far line:road", "near line:road", "road crack:road", "road gap:verge", "rail near:near verge", "rail far:far verge", "rail far:near verge", "far verge:near verge", "tape blade:tape case", "tape blade:survey stake")
    s.happens("on a coast road over the Pacific he stretches a tape across a crack in the yellow line; the far half of the road lurches "
              "toward the sea and drops, the yellow line steps apart and the tape runs out after it", [rB["deck"], farg] + _meshes(st), 0.4, 0.65,
              moves=[rB["deck"], farg])
    s.orbit(0.1, 1.0, 22)                                              # a slow arc round him as the far road slides away
    return s.done()


def core_sample(name):
    """a drill core, gripped at its top: dark topsoil, tan broken rock, and at the bottom wet grey clay that shines"""
    o = _E(name); r = 0.042
    soil = FX.ph_mat("brown_mud", scale=0.3, tint="#5A4636", name="core topsoil", bump=1.2)
    rock = FX.ph_mat("gray_rocks", scale=0.25, tint="#B49A74", name="core rock", bump=1.2)
    clay = _mat("core wet clay", "#8FA0A4", rough=0.08)
    K.cyl(name + " soil", (0, 0, -0.05), r, 0.08, soil, v=24, parent=o)
    K.cyl(name + " rock", (0, 0, -0.13), r, 0.08, rock, v=24, parent=o)
    K.cyl(name + " clay", (0, 0, -0.245), r * 1.03, 0.15, clay, v=24, parent=o)
    K.cyl(name + " cap", (0, 0, 0.0), r * 1.15, 0.02, _mat("core cap steel", "#8A8F94", rough=0.3, metal=0.9), v=24, parent=o)
    return o


# ======================================================================================================= shot 3
def shot3():
    """FEELING: mystery (score: mystery). TECHNIQUE: a locked three-quarter lens in a backyard by a pool, an orange
    drill rig behind him; the frame holds on the steel casing in the lawn at his side. Blocking: Data by the casing,
    the rig beyond it, the pool and the white house behind. Light: warm late afternoon. Performance: the rig's cable
    hauls a long core up out of the casing; he takes it and lifts it to us: topsoil, rock, and at its bottom wet grey
    clay that shines and drips. His face goes from curious to knowing. The cut: the clay in his hand to the clay
    layer under the whole hill in shot 4."""
    s = D.Shot(globals(), "backyard_core_drill_clay")
    s.sky("afternoon", sun_az=-55, strength=1.0)
    s.hero(u=0.5, height=0.46, face_v=0.42, cam_h=0.8, yaw=26)
    s.ground("lawn", area=(-30, 30, -6, 40), relief=0.03, tint="#9FC070", name="backyard lawn")
    patio = slab("pool patio", -6.5, -1.2, 2.0, 7.0, 0.06, concrete("#E2DCCE"), z=0.03)
    FX.water(area=(-5.6, -2.0, 3.1, 5.9), z=0.0, col="#3FB6D0", wave=0.15, name="pool water")
    for (cx, cy, sx, sy) in ((-3.8, 2.95, 3.9, 0.15), (-3.8, 6.05, 3.9, 0.15), (-5.75, 4.5, 0.15, 3.2), (-1.85, 4.5, 0.15, 3.2)):
        K.box("pool coping", (cx, cy, 0.05), (sx, sy, 0.05), _mat("pool coping", "#EDE7DA", rough=0.6), bev=0.01)
    house = strip(s.real("ccb33c49da2f47c78dbcb9ce02647f9c", at=(-1.5, 11.5, 0.0), yaw=190, name="villa"), "Tree", "tree", "Plant", "plant")
    p1 = palm(s, "yard palm", (3.6, 8.0, 0.0), 4.4, seed=4)
    rig = s.real("drill_rig", u=0.78, depth=3.6, yaw=-30, name="drill rig")
    s.act([(0.16, "turn", 54, 1.6)])                                  # he steps round to the core on its stand
    c = s.hand_point("L", (0.82, 0.72, -0.46), 0.45)                    # the clay end, by his left hand, where it comes down on it
    dirv = c - s.hand_point("L", (0.82, 0.42, -0.46), 0.45); dirv.z = 0; dirv.normalize()   # the core lies ACROSS the lens: clay end
    fwv = c - s.hand_point("L", (1.12, 0.72, -0.46), 0.45); fwv.z = 0; fwv.normalize()        # nearest him, rock and soil out beyond it; fwv: back, away from us
    yaw = math.atan2(dirv.y, dirv.x); r = 0.042; rot = (0, math.pi / 2, yaw)
    soil = FX.ph_mat("brown_mud", scale=0.3, tint="#5A4636", name="core topsoil", bump=1.2)
    rock = FX.ph_mat("gray_rocks", scale=0.25, tint="#B49A74", name="core rock", bump=1.2)
    clay = K.cyl("core clay", c, r * 1.03, 0.15, FX.ph_mat("brown_mud", scale=0.2, tint="#6F7E84", name="core wet clay", bump=0.6, rough=0.12), rot=rot, v=24)
    K.cyl("core rock", c - dirv * 0.115, r, 0.08, rock, rot=rot, v=24)
    K.cyl("core soil", c - dirv * 0.195, r, 0.08, soil, rot=rot, v=24)
    K.cyl("core cap", c - dirv * 0.245, r * 1.15, 0.02, _mat("core cap steel", "#8A8F94", rough=0.3, metal=0.9), rot=rot, v=24)
    tz = c.z - r * 1.15 - 0.012; mid = c - dirv * 0.06
    wood = _mat("tray wood", "#9A7A55", rough=0.7)
    top = K.box("core tray", (mid.x, mid.y, tz), (0.42, 0.13, 0.024), wood, bev=0.003); top.rotation_euler = (0, 0, yaw)
    for sd in (-1, 1):
        q = mid + Vector((-dirv.y, dirv.x, 0)) * 0.058 * sd
        rl = K.box("core tray rail", (q.x, q.y, tz + 0.03), (0.42, 0.014, 0.04), wood, bev=0.002); rl.rotation_euler = (0, 0, yaw)
        for e in (-1, 1):
            g = mid + dirv * 0.18 * e + Vector((-dirv.y, dirv.x, 0)) * 0.05 * sd
            K.cyl("tray leg", (g.x, g.y, (tz - 0.012) / 2), 0.012, tz - 0.012, _mat("tray steel", "#55595E", rough=0.4, metal=0.8), v=12)
    s.press(clay, [0.5, 0.78], side="L", depth=0.006, lift=0.09, dur=0.07, back=0.6, lead=1.2)
    # the hole it came out of, beyond the stand, with the rig's cable still down it
    base = c - dirv * 0.9 + fwv * 0.3; base.z = 0.0
    K.cyl("casing pipe", (base.x, base.y, 0.13), 0.05, 0.26, _mat("casing steel", "#5E6368", rough=0.4, metal=0.85), v=24)
    K.cyl("casing collar", (base.x, base.y, 0.255), 0.062, 0.02, _mat("casing steel", "#5E6368", rough=0.4, metal=0.85), v=24)
    bpy.context.view_layer.update()
    pts_ = [m.matrix_world @ Vector(cc) for m in _meshes(rig) for cc in m.bound_box]
    zt = max(p.z for p in pts_); topp = [p for p in pts_ if p.z > zt - 0.05]
    cable_top = sum(topp, Vector()) / len(topp)                                         # the sheave at the top of its mast
    s.tether("rig cable", cable_top, Vector((base.x, base.y, 0.27)), r=0.004, m=_mat("cable black", "#1A1A1A", rough=0.5), sag=0.01, n=8)
    for k in range(3):
        s.debris(c + Vector((0, 0, -r)), 3, 0.56 + 0.1 * k, _mat("clay drip", "#6E7C80", rough=0.1), speed=0.05, size=(0.005, 0.008), seed=20 + k, spread=0.04, up=0.0, ground_z=0.0)
    s.act([(0.02, "look", "lens"), (0.04, "face", "wry"), (0.36, "face", "determined"), (0.58, "face", "alarmed"), (0.68, "look", "lens", 0.9),
           (0.88, "face", "wry")])
    s.touch = ("pool patio:backyard lawn", "pool water:pool patio", "pool water:backyard lawn", "pool coping:pool patio", "pool coping:pool water", "villa:backyard lawn", "yard palm:backyard lawn", "drill rig:backyard lawn", "casing pipe:backyard lawn", "casing collar:casing pipe", "rig cable:casing", "rig cable:drill rig", "pool coping:backyard lawn",
               "core clay:core rock", "core rock:core soil", "core soil:core cap", "core:core tray", "tray leg:core tray", "tray leg:backyard lawn", "core tray rail:core tray")
    s.happens("in a backyard by a pool a drilled core lies on its stand by the rig; he presses his thumb into its bottom end and it is "
              "wet grey clay that squishes, shines and drips", [clay], 0.36, 0.66)
    s.rack(0.34, 0.5, clay)                                            # DISCOVERY: focus pulls from his face to the clay
    s.push(0.42, 1.0, c, k=0.14, look=c + Vector((0, 0, 0.22)))                               # and the lens creeps in on it
    return s.done()


def layer(name, x0, x1, y0, y1, z0, z1, m, tilt, parent=None):
    """one stratum of the hill slice, x0..x1 along it, z0..z1 thick, tilted `tilt` degrees down toward +x"""
    o = K.box(name, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), m, bev=0.004)
    if parent: adopt(parent, o)
    return o


# ======================================================================================================= shot 4
def shot4():
    """FEELING: mystery to dread (score: mystery). TECHNIQUE: a locked lens on a slice of the hill cut open beside
    him on a stormy night, its strata facing us like a cake; lightning lights it. Blocking: Data at the slice's high
    end, the slice running away down to the right toward the sea, a little house and a palm on its top. Light: dark
    storm sky, cold rim light, white lightning. Performance: he tips a watering can into a crack on top; the water
    sinks down through the layers to a grey clay band, which turns dark and glossy; then the whole top of the slice,
    house and all, slides off down the clay toward the sea, and he leans back from it. The cut: the slide to the
    pump that stops it in shot 5."""
    s = D.Shot(globals(), "storm_hillside_cutaway_clay")
    s.sky("heavy", sun_az=40, strength=0.7)
    s.hero(u=0.2, height=0.3, face_v=0.44, cam_h=0.9, yaw=24)
    lamp = bpy.data.lights.new("storm key", "AREA"); lamp.energy = 160.0; lamp.size = 2.0; lamp.color = (0.8, 0.86, 1.0)
    lo = bpy.data.objects.new("storm key", lamp); bpy.context.collection.objects.link(lo); lo.location = (0.4, -2.6, 2.2)
    lo.rotation_euler = (Vector((1.2, 0.5, 0.2)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    s.ground("mud", area=(-30, 30, -6, 40), relief=0.04, tint="#8A7A6A", name="storm bluff")
    sea(s, y0=16.0, z=-2.0)
    TILT = 7.0
    x0, x1, y0, y1 = 0.28, 1.65, 0.1, 0.7
    soil = FX.ph_mat("brown_mud", scale=0.5, tint="#6A5240", name="slice soil", bump=1.3)
    rock = FX.ph_mat("gray_rocks", scale=0.4, tint="#B59A70", name="slice rock", bump=1.3)
    bed = FX.ph_mat("rock_face", scale=0.6, tint="#5A5650", name="slice bedrock", bump=1.3)
    turf = FX.ph_mat("leafy_grass", scale=0.5, tint="#7E9A58", name="slice turf", bump=1.0)
    clay = _mat("slice clay", "#8E9696", rough=0.85)
    slab_ = _E("hill slice", loc=(x0, 0.0, 0.0)); slab_.rotation_euler = (0, RAD(TILT), 0)
    top = _E("slice top", parent=slab_)
    # strata, in the slice's own frame (it is tilted down toward the sea): bedrock, the clay band, rock, soil, turf
    def L(nm, za, zb, m, par):
        o = K.box(nm, ((x1 - x0) / 2, (y0 + y1) / 2, (za + zb) / 2), (x1 - x0, y1 - y0, zb - za), m, bev=0.004)
        o.parent = par; return o
    L("slice bedrock", -0.3, 0.12, bed, slab_)
    cl = L("slice clay band", 0.12, 0.19, clay, slab_)
    L("slice rock", 0.19, 0.32, rock, top); L("slice soil", 0.32, 0.44, soil, top); L("slice turf", 0.44, 0.47, turf, top)
    hs = strip(s.real("3eeb7a404c58491dbf3193d059599fed", at=(0, 0, 0), height=0.42, name="little house"), "Trees", "shrub", "shrubs", "Mesh6__29")
    hs.parent = top; hs.location = (0.75, (y0 + y1) / 2 + 0.05, 0.47); hs.rotation_euler = (0, 0, RAD(200))
    pm = palm(s, "little palm", (0, 0, 0), 0.5, seed=6); pm.parent = top; pm.location = (1.2, y0 + 0.15, 0.47)
    bpy.context.view_layer.update()
    # rain water: blue streaks that sink from the crack at the high end down to the clay band, then spread along it
    wat = emissive("seeping water", "#2E2822", 0.0, rough=0.08)
    streaks = []
    for k in range(5):
        o = K.box(f"seep {k}", (0.06 + 0.035 * k + 0.01 * (k % 2), y0 - 0.002, 0.33), (0.014, 0.003, 0.28), wat, bev=0.0); o.parent = slab_
        streaks.append(o)
    film = K.box("clay film", ((x1 - x0) / 2, y0 - 0.003, 0.19), (x1 - x0, 0.003, 0.008), wat, bev=0.0); film.parent = slab_
    from mathutils import Vector as V
    for k, o in enumerate(streaks):
        _key(o, "scale", [(0.0, V((1, 1, 0.0))), (0.3 + 0.02 * k, V((1, 1, 0.0))), (0.42 + 0.02 * k, V((1, 1, 1.0))), (1.0, V((1, 1, 1.0)))], s)
    _key(film, "scale", [(0.0, V((0.0, 1, 1))), (0.42, V((0.0, 1, 1))), (0.55, V((1.0, 1, 1))), (1.0, V((1.0, 1, 1)))], s)
    bw = wat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for t, v in ((0.0, 0.0), (1.0, 0.0)):
        bw.default_value = v; bw.keyframe_insert("default_value", frame=D._F(s.T(t)))
    cr = clay.node_tree.nodes["Principled BSDF"]
    for t, (r_, c_) in ((0.0, (0.85, "#8E9696")), (0.44, (0.85, "#8E9696")), (0.56, (0.06, "#4E5A5E")), (1.0, (0.06, "#4E5A5E"))):
        cr.inputs["Roughness"].default_value = r_; cr.inputs["Roughness"].keyframe_insert("default_value", frame=D._F(s.T(t)))
        cr.inputs["Base Color"].default_value = (*K.lin(c_), 1); cr.inputs["Base Color"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    # the top of the slice slides off down the slick clay toward the sea
    s.move(top, [(0.0, (0, 0, 0), None), (0.58, (0, 0, 0), None), (0.75, (0.25, 0, 0.0), None), (1.0, (0.45, 0, 0.0), None)], by="slide")
    # his watering can, tipped over the crack at the high end
    can = s.real("watering_can", at=(0, 0, 0), height=0.2, name="watering can")
    s.act([(0.56, "turn", 50, 1.4)])                                  # the hill moves and he turns to watch it go
    s.handle(can, [(0.0, (0.5, 0.7, 0.2)), (0.15, (0.72, 0.9, 0.32)), (0.42, (0.72, 0.9, 0.32)), (0.55, (0.5, 0.7, 0.2)), (1.0, (0.5, 0.7, 0.2))],
             side="R", back=None, both=False)
    can.rotation_mode = 'XYZ'
    _key(can, "rotation_euler", [(0.0, V((0, 0, RAD(-70)))), (0.15, V((0, RAD(35), RAD(-70)))), (0.42, V((0, RAD(35), RAD(-70)))), (0.55, V((0, 0, RAD(-70)))), (1.0, V((0, 0, RAD(-70))))], s)
    for k in range(4):
        s.debris(s.hand_point("R", (0.85, 1.0, 0.5), 0.2) + Vector((0.05, 0, 0)), 6, 0.18 + 0.05 * k, wat, speed=0.3, size=(0.006, 0.01), seed=30 + k, spread=0.1, up=0.0, ground_z=0.47)
    for k, t in enumerate((0.08, 0.5, 0.7)):
        s.flash(s.at(0.8, 8.0, 4.0), t, power=1500.0, col=(0.85, 0.9, 1.0), dur=0.12, r=1.0, name=f"lightning {k}")
    s.act([(0.02, "look", top), (0.04, "face", "determined"), (0.45, "look", cl, 0.8), (0.58, "alarmed", None, 1.2), (0.68, "look", hs, 0.8),
           (0.85, "look", "lens")])
    s.touch = ("storm bluff:pacific", "slice bedrock:storm bluff", "slice clay band:slice bedrock", "slice rock:slice clay band", "slice soil:slice rock", "slice turf:slice soil", "little house:slice turf", "little palm:slice turf", "seep:slice", "clay film:slice", "slice rock:storm bluff", "slice soil:storm bluff", "slice turf:storm bluff", "slice clay band:storm bluff", "little house:storm bluff", "slice rock:slice bedrock")
    s.happens("beside a slice of the hill cut open in a storm he tips a watering can into its top; the water sinks down through the "
              "layers to a grey clay band that turns dark and glossy, and the whole top of the slice, house and all, slides off down the clay "
              "toward the sea", [top] + _meshes(top), 0.3, 0.8, moves=[top])
    s.push(0.3, 1.0, s.at(0.5, 2.0, 0.3), k=0.18, look=s.at(0.48, 2.0, 0.3))   # the lens creeps in on the slice as the hill lets go
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """FEELING: resolve (score: resolve). TECHNIQUE: a low locked lens on a bluff top at sunset, the houses on the
    hill behind him and the Pacific below; it ends on him, to us. Blocking: Data at a well head, its control box at his
    hand, the discharge pipe running off to the cliff edge, a fresh crack in the ground at his feet. Light: low
    orange sun behind, warm rim. Performance: he slaps the big green button; the pump shudders, water gushes out of
    the pipe over the cliff, the needle on the dial swings out of the red into the green, the crack at his feet stops
    widening; he turns to us, wry: would you live here? The end holds on him."""
    s = D.Shot(globals(), "bluff_top_well_pump_sunset")
    s.sky("sunset", sun_az=150, strength=1.0)
    s.hero(u=0.45, height=0.42, face_v=0.42, cam_h=0.6, yaw=24)
    drop = lambda x, y: -max(0.0, y - 7.0) * 1.4 + 0.05 * math.sin(x * 0.4)
    s.ground("meadow", area=(-40, 40, -6, 60), zfn=drop, name="bluff top")
    sea(s, y0=14.0, z=-11.0)
    for k, (x, y, yaw) in enumerate(((-4.2, 5.6, 160), (-8.5, 6.2, 190))):
        strip(s.real("3eeb7a404c58491dbf3193d059599fed", at=(x, y, drop(x, y)), yaw=yaw, name=f"hill house {k}"), "Trees", "shrub", "shrubs", "Mesh6__29")
    palm(s, "bluff palm", (-3.2, 5.0, 0.0), 4.6, seed=8); palm(s, "bluff palm 2", (3.8, 6.2, 0.0), 3.8, seed=9)
    steel = _mat("well steel", "#7C8288", rough=0.35, metal=0.85); green = _mat("pump green", "#3C6E4A", rough=0.45, metal=0.3)
    # the control box on its post at his right hand: a big green button and a dial
    s.act([(0.04, "turn", 52, 1.5)])      # he walks up to the well and squares up to it
    hp = s.hand_point("R", (0.5, 0.72, -0.2), 0.5)
    rtv = s.hand_point("R", (0.5, 1.0, -0.2), 0.5) - hp; rtv.z = 0; rtv.normalize()   # out, away from his side
    box_c = hp + rtv * 0.24 + Vector((0, 0, -0.14))   # the dial box, out beyond the button
    K.box("control post", (box_c.x, box_c.y + 0.02, box_c.z / 2), (0.04, 0.04, box_c.z), steel, bev=0.004)
    K.box("control box", tuple(box_c), (0.24, 0.12, 0.18), _mat("control grey", "#B9BDBF", rough=0.5, metal=0.4), bev=0.01)
    hq = hp + rtv * 0.012
    K.box("button housing", (hq.x, hq.y, hp.z - 0.055), (0.05, 0.05, 0.05), _mat("control grey", "#B9BDBF", rough=0.5, metal=0.4), bev=0.006)
    K.cyl("button stem", (hq.x, hq.y, (hp.z - 0.09) / 2), 0.012, hp.z - 0.09, steel, v=12)
    K.cyl("button stalk", (hp.x, hp.y, hp.z - 0.02), 0.01, 0.03, steel, v=12)
    btn = K.cyl("start button", (hp.x, hp.y, hp.z), 0.028, 0.022, _mat("button green", "#2BB24C", rough=0.35), v=24)
    face = K.cyl("pump dial", (box_c.x + 0.05, box_c.y - 0.062, box_c.z + 0.02), 0.052, 0.006, _mat("dial face", "#F2F0E8", rough=0.4), rot=(RAD(90), 0, 0), v=32)
    red = K.box("dial red", (box_c.x + 0.025, box_c.y - 0.066, box_c.z + 0.035), (0.03, 0.002, 0.012), _mat("dial red", "#D23A2A", rough=0.4), bev=0.0)
    gre = K.box("dial green", (box_c.x + 0.075, box_c.y - 0.066, box_c.z + 0.035), (0.03, 0.002, 0.012), _mat("dial green", "#36A852", rough=0.4), bev=0.0)
    needle = _E("dial needle")
    K.box("dial needle bar", (0, 0, 0.017), (0.004, 0.002, 0.034), _mat("needle black", "#141414", rough=0.4), bev=0.0, parent=needle)
    needle.location = (box_c.x + 0.05, box_c.y - 0.068, box_c.z + 0.02)
    _key(needle, "rotation_euler", [(0.0, Vector((0, RAD(-60), 0))), (0.4, Vector((0, RAD(-55), 0))), (0.55, Vector((0, RAD(-50), 0))), (0.78, Vector((0, RAD(55), 0))), (1.0, Vector((0, RAD(58), 0)))], s)
    # the well head behind the box, the pipe off to the cliff
    wx, wy = box_c.x + 0.3, box_c.y + 0.7
    K.cyl("well casing", (wx, wy, 0.2), 0.09, 0.4, steel, v=28)
    motor = K.cyl("pump motor", (wx, wy, 0.5), 0.11, 0.22, green, v=28)
    K.cyl("pump cap", (wx, wy, 0.62), 0.07, 0.03, steel, v=24)
    A = Vector((wx + 0.1, wy, 0.3)); B = s.at(0.7, 3.0, 0.45)
    dv = B - A
    pipe = K.cyl("discharge pipe", tuple((A + B) / 2), 0.045, dv.length, steel, v=20)
    pipe.rotation_mode = 'QUATERNION'; pipe.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    for k in range(2):
        q = A + dv * ((k + 1) / 3)
        K.cyl("pipe saddle", (q.x, q.y, (q.z - 0.04) / 2), 0.015, q.z - 0.04, steel, v=12)
    # the water: a solid arc out of the pipe's mouth and over the edge, with spray
    wm = _mat("gush water", "#8C7A5C", rough=0.04)
    fw = dv.normalized()
    mouth = B
    for k in range(12):                                                 # the gush: a dense run of drops out of the pipe's mouth, not a tube
        s.debris(B + fw * 0.08, 70, 0.53 + 0.035 * k, wm, speed=1.1, size=(0.025, 0.06), seed=40 + k, spread=0.12, up=0.15, ground_z=-6.0)
    FX.steam(base=tuple(B + fw * 0.8 + Vector((0, 0, -0.6))), w=0.5, h=0.8, keys=[(0.0, 0.0), (s.T(0.52), 0.0), (s.T(0.6), 1.0), (s.T(1.0), 1.0)], lean=(0.1, 0.2), dens=1.2, seed=3.0, name="gush steam", col=(0.9, 0.93, 0.96))
    s.shake(0.52, amp=0.012, dur=0.5)
    _key(motor, "location", [(t, Vector((wx + (0.004 if k % 2 else -0.004) * (t > 0.52), wy, 0.5))) for k, t in enumerate([0.0, 0.52] + [0.54 + 0.018 * j for j in range(25)])], s)
    # the crack at his feet: it widens, then stops when the water comes out
    s.press(btn, [0.5, 0.9], side="R", depth=0.008, lift=0.1, lead=1.25, back=1.1)   # and a second slap to be sure
    s.act([(0.02, "look", "lens"), (0.04, "face", "determined"), (0.3, "look", btn, 0.9), (0.56, "look", mouth, 0.9), (0.6, "face", "happy"), (0.72, "look", needle, 0.8),
           (0.8, "look", "lens"), (0.84, "face", "wry")])
    s.touch = ("bluff top:pacific", "hill house:bluff top", "bluff palm:bluff top", "control post:bluff top", "control post:control box", "start button:button stalk", "button stalk:button housing", "button housing:button stem", "button stem:bluff top", "pump dial:control box", "dial red:control box", "dial green:control box", "dial red:pump dial", "dial green:pump dial", "dial needle:pump dial", "well casing:bluff top", "pump motor:well casing", "pump cap:pump motor", "discharge pipe:well casing", "discharge pipe:pump motor", "pipe saddle:bluff top", "pipe saddle:discharge pipe", "gush water:gush water", "gush water:discharge pipe", "gush water:bluff top", "gush water:pacific")
    s.happens("on a bluff top at sunset he slaps the green button on a well's control box; the pump shudders, water gushes out of the "
              "pipe over the cliff, the dial's needle swings from red to green, and the water drains out of the hill",
              [motor, needle] + _meshes(needle), 0.5, 0.8, moves=[motor] + _meshes(needle))
    s.crane(0.58, 1.0, 0.5, look=s.at(0.62, 4.0, 0.4))                  # CAUSE TO EFFECT: up from the button to the water going over the bluff
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
