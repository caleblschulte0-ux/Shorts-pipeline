"""A king tide ripped part of the Pacifica Pier into the sea (KTVU, 25 November 2026: part of the pier washed away
during record high tides, the day before Thanksgiving; king tides are the year's highest tides, when sun, moon and
Earth line up; NOAA: the sea is about nine inches higher than in 1880). Five built places, a planned size and move
each: the beach at the pier's foot, where a section of the deck drops into the surf (wide, crane); the deck itself,
where waves slam up through it beside him as he fishes (close, push); the seawall, where the tide climbs past the old
high-tide line and a gull steals his sandwich (medium, rack); a piling under the pier, where the water climbs from the
1880 line to today's as he measures it (close, crane); a wooden fishing dock at golden hour, where waves that once
passed under the planks now hit them while he carries a new plank to it (wide, orbit)."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
GULL = "dd79fddb754f47caa3145e7d184e3e58"         # a standing western gull (Sketchfab, CC-BY)
SEA = "#3F5E5E"                                   # the same grey-green Pacific in every shot
FOAM = "#EEF3F2"


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def concrete(): return FX.ph_mat("concrete_wall_008", scale=1.4, tint="#B9B4AA", name="pier concrete", bump=1.4)
def deck_mat(): return FX.ph_mat("concrete_floor_worn_001", scale=1.2, tint="#C9C3B6", name="pier deck", bump=1.2)
def planks(): return FX.ph_mat("weathered_planks", scale=1.2, name="dock planks", bump=1.4)
def rail(): return _mat("pier rail", "#6E7B80", rough=0.35, metal=0.85)


def sea(area, z, name="pacific", wave=0.85):
    return FX.water(area=area, z=z, col=SEA, wave=wave, rough=0.12, drift=(0.0, -0.6), name=name)["water"]


def spray(s, p, t, n=60, speed=3.0, spread=1.2, up=2.0, ground_z=0.0, seed=0):
    s.debris(Vector(p), int(n * 1.6), t, _mat("sea spray", FOAM, rough=0.15), speed=speed, size=(0.015, 0.05), seed=seed, spread=spread, up=up, ground_z=ground_z)


def pier(name, x, y0, y1, z, w=2.0, bay=2.4, seabed=-3.0, skip=(), lamps=True):
    """the Pacifica Pier: a concrete deck on round concrete piles, a steel rail each side, lamp posts; returns the
    deck sections by bay (a dict) so a shot can drop or heave one"""
    secs = {}; c = concrete(); dm = deck_mat(); r = rail()
    n = int((y1 - y0) / bay)
    for k in range(n):
        ya = y0 + k * bay; yc = ya + bay / 2
        root = _E(f"{name} section {k}", loc=(x, yc, z))
        K.box(f"{name} slab {k}", (x, yc, z - 0.12), (w, bay - 0.03, 0.24), dm, bev=0.02, parent=root)
        K.box(f"{name} beam {k}", (x, yc, z - 0.34), (w + 0.1, 0.22, 0.22), c, bev=0.01, parent=root)
        for sx in (-1, 1):
            K.box(f"{name} rail {k} {sx}", (x + sx * (w / 2 - 0.04), yc, z + 0.46), (0.04, bay - 0.02, 0.04), r, bev=0.005, parent=root)
            K.box(f"{name} rail low {k} {sx}", (x + sx * (w / 2 - 0.04), yc, z + 0.22), (0.03, bay - 0.02, 0.03), r, bev=0.004, parent=root)
            K.box(f"{name} post {k} {sx}", (x + sx * (w / 2 - 0.04), ya + 0.05, z + 0.24), (0.05, 0.05, 0.48), r, bev=0.005, parent=root)
        if lamps and k % 3 == 1:
            K.cyl(f"{name} lamp post {k}", (x + w / 2 - 0.04, yc, z + 0.9), 0.025, 1.8, r, v=12, parent=root)
            K.box(f"{name} lamp head {k}", (x + w / 2 - 0.2, yc, z + 1.78), (0.34, 0.1, 0.06), r, bev=0.01, parent=root)
        secs[k] = root
        if k in skip: continue
        for sx in (-1, 1):
            h = z - 0.45 - seabed
            K.cyl(f"{name} pile {k} {sx}", (x + sx * (w / 2 - 0.25), ya, seabed + h / 2), 0.14, h, c, v=20)
    return secs


def breaker(s, name, x0, x1, y0, y1, z, t0, t1, seed=0):
    """a breaking wave: a white curling crest with a green face under it, rolling in from y0 to y1 and sinking into
    foam as it lands; returns the crest"""
    root = _E(name, loc=((x0 + x1) / 2, y0, z))
    L = x1 - x0
    K.cyl(f"{name} crest", ((x0 + x1) / 2, y0, z + 0.22), 0.2, L, _mat("wave foam", FOAM, rough=0.35), rot=(0, RAD(90), 0), v=16, parent=root)
    K.box(f"{name} face", ((x0 + x1) / 2, y0 + 0.25, z - 0.05), (L, 0.5, 0.5), _mat("wave face", "#4E7A72", rough=0.08), bev=0.2, parent=root)
    p0 = Vector(root.location)
    s.move(root, [(0.0, tuple(p0 - Vector((0, 0, 0.9))), None), (t0, tuple(p0 - Vector((0, 0, 0.9))), None), (t0 + 0.06, tuple(p0), None),
                  (t1, tuple(Vector((p0.x, y1, z))), None), (min(1.0, t1 + 0.12), tuple(Vector((p0.x, y1 - 0.3, z - 0.9))), None),
                  (1.0, tuple(Vector((p0.x, y1 - 0.3, z - 0.9))), None)], by="water")
    return root


def shot1():
    """FEELING: danger. TECHNIQUE: WIDE (Data about 0.14 of the frame) on the beach at the pier's foot under a grey
    sky; the lens cranes up to show the whole pier running out to sea and the gap the tide tears in it. Blocking: Data
    on the wet sand at frame right, the pier striding out from frame left into the surf, the town's houses on the
    bluff behind. Performance: a big swell lifts and a section of the deck tears loose, tilts and drops into the surf
    with its rail; spray goes up; he flinches round to it, then to us. The cut: the broken deck to the deck in shot 2."""
    s = D.Shot(globals(), "pacifica_pier_breaking_waves")
    s.sky("day", sun_az=-60, strength=1.0)
    s.hero(u=0.62, height=0.14, face_v=0.3, cam_h=0.8, yaw=-30)
    beach = lambda x, y: -0.12 * max(0.0, y - 1.0) + 0.03 * math.sin(x * 0.6)
    s.ground("sand", area=(-30, 30, -6, 12), zfn=beach, relief=0.03, name="pacifica beach")
    s.ground("mountain", area=(-60, 60, -40, -12), zfn=lambda x, y: 4.0 + 2.0 * FX.fbm(x * 0.05, y * 0.1, 4), step=1.0, name="bluff")
    w = sea((-60, 60, 2.0, 90), -0.32, name="pacific")
    s.move(w, [(0.0, (0, 0, 0), None), (0.25, (0, 0, 0), None), (0.45, (0, 0, 0.22), None), (0.7, (0, 0, 0.05), None), (1.0, (0, 0, 0.08), None)], by="water")
    secs = pier("pier", -3.4, -2.0, 42.0, 1.7, skip=(2,), seabed=-1.2)
    drop = secs[2]
    p0 = Vector(drop.location)
    s.move(drop, [(0.0, tuple(p0), (0, 0, 0)), (0.36, tuple(p0), (0, 0, 0)), (0.44, tuple(p0 + Vector((0.0, 0.0, 0.25))), (0, -6, 0)),
                  (0.62, tuple(p0 + Vector((0.4, 0.3, -1.4))), (18, -30, 6)), (0.8, tuple(p0 + Vector((0.6, 0.5, -2.1))), (24, -38, 8)),
                  (1.0, tuple(p0 + Vector((0.65, 0.55, -2.15))), (25, -39, 8))], by="water")
    spray(s, (-3.4, p0.y, 0.0), 0.62, n=90, speed=4.0, spread=2.4, up=2.6, ground_z=-0.3, seed=3)
    spray(s, (-3.4, p0.y + 3.0, 0.2), 0.42, n=50, speed=3.0, spread=2.0, up=2.2, ground_z=-0.3, seed=4)
    fh = lambda x, y: -1.0 + min(1.0, max(0.0, (y - 70) / 30)) * (8.0 + 26.0 * FX.fbm(x * 0.012, y * 0.02, 5))
    s.ground("grass", area=(-160, 160, 68, 170), zfn=fh, step=2.0, relief=0.0, tint="#6F7A5C", name="far hills")
    rnd = random.Random(2)
    for k in range(18):
        FX.block(f"beach rock {k}", (rnd.uniform(-1.8, 3.0), rnd.uniform(0.8, 3.2), -0.05), rnd.uniform(0.08, 0.32), _mat("wet rock", "#4D4A45", rough=0.6), rnd)
    for k, (y, t) in enumerate(((9.0, 0.1), (16.0, 0.2), (12.0, 0.32), (21.0, 0.45), (7.0, 0.7), (14.0, 0.85))):
        spray(s, (-3.4, y, -0.2), t, n=45, speed=3.0, spread=1.6, up=2.2, ground_z=-0.3, seed=60 + k)
    s.shake(0.6, amp=0.015, dur=0.5)
    s.act([(0.02, "look", "lens"), (0.04, "face", "worried"), (0.3, "look", drop, 0.8), (0.34, "turn", -60, 1.1), (0.5, "face", "alarmed"),
           (0.82, "turn", -30, 1.0), (0.86, "look", "lens", 0.8)])
    s.touch = ("beach rock:pacifica beach", "beach rock:pacific", "beach rock:beach rock", "far hills:pacific", "pier:pacific", "pier:pacifica beach", "pier:pier", "pacific:pacifica beach", "bluff:pacific", "bluff house:bluff", "sea spray:pacific", "sea spray:pier", "sea spray:sea spray")
    s.happens("a big swell lifts the Pacifica Pier and one section of its concrete deck tears loose, tilts and drops into the surf with its rail, throwing spray",
              [drop], 0.36, 0.8, moves=[drop])
    s.crane(0.15, 1.0, 0.9, look=Vector((-2.4, 8.0, 0.8)))
    return s.done()


def shot2():
    """FEELING: danger (the cold open). TECHNIQUE: CLOSE (about 0.45) on the deck; a slow push in, a shake on each
    hit. Blocking: Data on the deck by the rail, the deck running across the frame, the grey sea
    and the next piles beyond the rail. Performance: a wave slams up under the deck and the slab beside him heaves and
    cracks up, white water bursting up through the gap; another hit; he flinches, alarmed, and looks to us."""
    s = D.Shot(globals(), "pier_deck_waves_from_below")
    s.sky("day", sun_az=40, strength=1.0)
    s.hero(u=0.38, height=0.42, face_v=0.5, cam_h=1.5, yaw=20)
    dm = FX.ph_mat("concrete_floor_worn_001", scale=0.7, tint="#D8D2C6", name="deck close", bump=2.0); c = concrete(); r = rail()
    slabs = []
    for k in range(-4, 6):
        for i in range(2):
            for j in range(2):
                K.box(f"deck slab near {k} {i} {j}", (k * 1.2 - 0.3 + 0.6 * i, -0.5 + 0.6 * j, -0.12), (0.585, 0.585, 0.24), dm, bev=0.015)
        o = K.box(f"deck slab {k}", (k * 1.2, 1.0, -0.12), (1.18, 1.18, 0.24), dm, bev=0.02); slabs.append(o)
    for k in range(-4, 6):
        K.box(f"deck rail {k}", (k * 1.2, 1.55, 0.46), (1.18, 0.04, 0.04), r, bev=0.005)
        K.box(f"deck rail low {k}", (k * 1.2, 1.55, 0.22), (1.18, 0.03, 0.03), r, bev=0.004)
        K.box(f"deck post {k}", (k * 1.2 - 0.58, 1.55, 0.24), (0.05, 0.05, 0.48), r, bev=0.005)
    for k in range(-6, 8):
        K.cyl(f"far pile {k}", (k * 2.4, 9.0, -2.0), 0.16, 4.0, c, v=20)
    s.real("house", at=(-14.0, 40.0, 3.0), yaw=160, height=6.0, name="far house")
    s.ground("grass", area=(-160, 160, 60, 170), zfn=lambda x, y: -1.0 + min(1.0, max(0.0, (y - 62) / 30)) * (8.0 + 26.0 * FX.fbm(x * 0.012, y * 0.02, 5)), step=2.0, relief=0.0, tint="#6F7A5C", name="far hills")
    for k in range(-4, 6, 2):
        K.cyl(f"deck lamp post {k}", (k * 1.2 - 0.58, 1.55, 0.95), 0.025, 1.9, r, v=12)
        K.box(f"deck lamp head {k}", (k * 1.2 - 0.58, 1.4, 1.9), (0.08, 0.34, 0.06), r, bev=0.01)
    w = sea((-60, 60, 1.6, 90), -1.1, name="pier sea", wave=1.6)
    s.move(w, [(0.0, (0, 0, 0), None), (0.2, (0, 0, 0.5), None), (0.35, (0, 0, 0.1), None), (0.6, (0, 0, 0.65), None), (1.0, (0, 0, 0.3), None)], by="water")
    heave = slabs[5]                                        # the slab behind his right side, by the rail: x 1.2, y 1.0
    p0 = Vector(heave.location)
    s.move(heave, [(0.0, tuple(p0), (0, 0, 0)), (0.2, tuple(p0), (0, 0, 0)), (0.26, tuple(p0 + Vector((0, 0, 0.3))), (10, -7, 0)),
                   (0.34, tuple(p0 + Vector((0, 0, 0.05))), (2, -1, 0)), (0.58, tuple(p0 + Vector((0, 0, 0.05))), (2, -1, 0)),
                   (0.64, tuple(p0 + Vector((0.05, 0, 0.5))), (18, -12, 4)), (1.0, tuple(p0 + Vector((0.05, 0, 0.45))), (17, -11, 4))], by="water")
    for k, (t, n) in enumerate(((0.22, 70), (0.6, 110))):
        spray(s, (1.8, 0.4, -0.3), t, n=n, speed=3.6, spread=0.6, up=3.0, ground_z=-0.24, seed=10 + k)
        spray(s, (0.9, 1.6, -0.3), t + 0.02, n=40, speed=3.0, spread=0.5, up=2.6, ground_z=-0.24, seed=20 + k)
    s.shake(0.24, amp=0.03, dur=0.4); s.shake(0.62, amp=0.04, dur=0.5)
    s.act([(0.02, "look", Vector((0.6, 4.0, -0.6))), (0.04, "face", "neutral"), (0.24, "face", "alarmed", 0.6), (0.27, "look", heave, 0.5),
           (0.7, "face", "worried"), (0.84, "look", "lens", 0.9)])
    s.touch = ("deck slab:deck slab", "deck rail:deck post", "deck rail low:deck post", "deck rail:deck rail", "deck rail low:deck rail low", "far pile:pier sea", "far hills:pier sea", "deck lamp post:deck rail", "deck lamp post:deck rail low", "deck lamp post:deck slab", "deck lamp head:deck lamp post",
               "sea spray:deck slab", "sea spray:sea spray", "sea spray:pier sea", "sea spray:deck rail")
    s.happens("waves slam up under the pier's concrete deck: the slab beside him heaves up and cracks, white water bursting up through the gap, twice",
              [heave], 0.2, 0.7, moves=[heave])
    s.push(0.1, 0.9, Vector((0.0, 0.0, 0.55)), k=0.15)
    return s.done()


def shot3():
    """FEELING: dread, then a laugh. TECHNIQUE: MEDIUM (about 0.28) on the seawall at noon; the focus racks from him
    to the water climbing the wall beside him, then back for the gull. Blocking: Data at the edge of the promenade on
    top of the concrete seawall, sandwich in hand, the sea in front below the wall's face with its dark band at
    the usual high-tide line, a gull on the promenade at his right, the beach houses behind. Performance: the tide climbs
    up the face, past the dark line, toward his feet; he stares down at it; the gull hops over and takes his sandwich;
    he turns to it, then to us."""
    s = D.Shot(globals(), "seawall_high_tide_line")
    s.sky("noon", sun_az=-50, strength=1.0)
    s.hero(u=0.42, height=0.26, face_v=0.74, cam_h=1.3, yaw=-15)
    c = concrete()
    s.ground("gravel", area=(-30, 30, -0.42, 30), zfn=lambda x, y: 0.0, relief=0.0, name="promenade")
    K.box("seawall face", (0.0, -0.62, -0.7), (60.0, 0.4, 1.4), c, bev=0.03)
    K.box("seawall cap", (0.0, -0.56, -0.03), (60.0, 0.32, 0.08), _mat("cap concrete", "#BDB7AC", rough=0.7), bev=0.02)
    K.box("old high tide line", (0.0, -0.825, -0.4), (60.0, 0.02, 0.16), _mat("algae band", "#2E3A2C", rough=0.9), bev=0.0)
    K.box("barnacle band", (0.0, -0.825, -0.62), (60.0, 0.02, 0.26), _mat("barnacles", "#5C5A50", rough=0.95), bev=0.0)
    w = sea((-60, 60, -60, -0.82), -0.66, name="seawall sea", wave=0.6)
    s.move(w, [(0.0, (0, 0, 0), None), (0.06, (0, 0, 0), None), (0.7, (0, 0, 0.5), None), (1.0, (0, 0, 0.54), None)], by="water")
    for k in range(6):
        spray(s, (-2.0 + 0.8 * k, -0.9, -0.7 + 0.1 * k), 0.15 + 0.11 * k, n=30, speed=1.8, spread=0.4, up=1.4, ground_z=-0.72, seed=30 + k)
    for k, (x, y) in enumerate(((-3.0, 4.0), (2.5, 5.0), (-0.5, 9.0))):
        s.real("palm", at=(x, y, 0.0), height=7.0, name=f"promenade palm {k}")
    for k, (x, y) in enumerate(((-6.0, 8.0), (-1.5, 9.5), (3.5, 8.0), (8.0, 9.5))):
        s.real("house", at=(x, y, 0.0), yaw=180, height=6.0, pick=k, name=f"beach house {k}")
    sand = _E("sandwich")
    K.box("sandwich bread", (0, 0, 0.0), (0.09, 0.07, 0.016), _mat("bread", "#D9B37A", rough=0.8), bev=0.006, parent=sand)
    K.box("sandwich bread top", (0, 0, 0.03), (0.09, 0.07, 0.016), _mat("bread", "#D9B37A", rough=0.8), bev=0.006, parent=sand)
    K.box("sandwich filling", (0, 0, 0.015), (0.095, 0.072, 0.014), _mat("lettuce", "#6E9E3A", rough=0.7), bev=0.003, parent=sand)
    s.handle(sand, [(0.0, "show"), (0.58, "show")], side="R", back=0.6, both=False)
    gull = s.real(GULL, at=(0.75, 0.1, 0.0), yaw=-80, name="gull")
    s.move(gull, [(0.0, (0.75, 0.1, 0.0), (0, 0, -80)), (0.5, (0.75, 0.1, 0.0), (0, 0, -80)), (0.54, (0.5, 0.05, 0.08), (0, 0, -70)),
                  (0.58, (0.32, 0.0, 0.02), (0, 0, -70)), (0.66, (0.9, 0.4, 0.1), (0, 0, 100)), (0.78, (1.6, 1.0, 0.0), (0, 0, 110)), (1.0, (2.1, 1.5, 0.0), (0, 0, 115))], by="self")
    loot = K.box("stolen sandwich", (0.32, -0.08, 0.2), (0.08, 0.06, 0.035), _mat("bread", "#D9B37A", rough=0.8), bev=0.006)
    s.move(loot, [(0.58, (0.32 - 0.1, 0.0, 0.2), None), (0.66, (0.9 + 0.1, 0.4, 0.3), None), (0.78, (1.6 + 0.1, 1.0, 0.2), None), (1.0, (2.1 + 0.1, 1.5, 0.2), None)], by="self")
    s.appear(sand, 0.58, show=False); s.appear(loot, 0.58)
    sea_pt = Vector((0.3, -1.0, -0.8))
    s.act([(0.02, "look", "lens"), (0.04, "face", "neutral"), (0.1, "look", sea_pt, 1.0), (0.3, "face", "worried"),
           (0.52, "look", gull, 0.5), (0.58, "face", "surprised", 1.2), (0.84, "look", "lens", 0.8), (0.86, "face", "wry")])
    s.touch = ("seawall face:seawall sea", "seawall face:promenade", "seawall cap:seawall face", "seawall cap:promenade", "old high tide line:seawall face", "barnacle band:seawall face",
               "old high tide line:seawall sea", "barnacle band:seawall sea", "promenade palm:promenade", "beach house:promenade", "beach house:beach house", "gull:promenade",
               "sea spray:seawall sea", "sea spray:seawall face", "sea spray:sea spray", "stolen sandwich:gull", "sandwich:gull", "seawall sea:promenade")
    s.happens("the tide climbs the seawall's face, past its dark band at the usual high-tide line, up toward his feet; a gull hops over and steals the sandwich from his hand",
              [w, gull], 0.06, 0.78, moves=[w, gull])
    s.rack(0.12, 0.28, sea_pt, back=(0.5, 0.58))
    return s.done()


def shot4():
    """FEELING: dread. TECHNIQUE: CLOSE (about 0.45) on a piling under the pier in green shade; a crane up the pile
    from the water to the deck overhead. Blocking: Data on the rocks at the pile's foot, his tape measure held to it;
    the pile with its low pale 1880 line and a red line nine inches above; the deck dark above. Performance: the water
    climbs from the old line to the new one and on; he holds the tape at the new line, looks from it to us."""
    s = D.Shot(globals(), "under_pier_piling_marks")
    s.sky("day", sun_az=-35, strength=1.0)
    s.hero(u=0.32, height=0.45, face_v=0.5, cam_h=0.45, yaw=28)
    c = FX.ph_mat("weathered_planks", scale=1.6, tint="#E2D3BC", name="timber pile", bump=2.5)
    s.ground("shore", area=(-12, 12, -6, 0.9), zfn=lambda x, y: 0.04 * FX.fbm(x * 0.8, y * 0.8, 6) - max(0.0, y - 0.3) * 0.5, relief=0.05, name="pile rocks")
    rnd = random.Random(7)
    for k in range(8):
        FX.block(f"shore rock {k}", (rnd.uniform(-3, 3), rnd.uniform(0.0, 1.0), -0.05), rnd.uniform(0.12, 0.3), _mat("wet rock", "#4D4A45", rough=0.6), rnd)
    pile = K.cyl("big pile", (0.5, 0.42, 1.1), 0.2, 4.2, c, v=28)
    old = K.cyl("1880 waterline", (0.5, 0.42, -0.02), 0.205, 0.04, _mat("old line white", "#E8E4D6", rough=0.6), v=28)
    new = K.cyl("today waterline", (0.5, 0.42, 0.26), 0.205, 0.04, _mat("new line red", "#C3352B", rough=0.5), v=28)
    K.box("barnacle crust", (0.5, 0.22, -0.3), (0.42, 0.04, 0.5), _mat("barnacles", "#5C5A50", rough=0.95), bev=0.0)
    mus = _mat("mussels", "#1E2228", rough=0.35); rnd2 = random.Random(11)
    for k in range(70):                                     # mussels crusted on the pile below the old line
        an = RAD(rnd2.uniform(-170, -10)); z = rnd2.uniform(-0.42, -0.06)
        FX.block(f"mussel {k}", (0.5 + 0.205 * math.cos(an), 0.42 + 0.205 * math.sin(an), z), rnd2.uniform(0.018, 0.035), mus, rnd2)
    stain = _mat("pile stain", "#4A4238", rough=0.9)
    for k in range(9):                                      # rust and salt streaks running down the pile
        an = RAD(-150 + 15 * k + rnd2.uniform(-5, 5)); h = rnd2.uniform(0.4, 1.3)
        o = K.box(f"pile streak {k}", (0.5 + 0.201 * math.cos(an), 0.42 + 0.201 * math.sin(an), 3.0 - h / 2), (0.012, 0.03, h), stain, bev=0.0)
        o.rotation_euler = (0, 0, an)
    for j in range(2):
        for k in range(-4, 6):
            if (j, k) != (0, 0): K.cyl(f"under pile {j} {k}", (k * 2.2 + 0.5 + (j % 2) * 1.1, 0.42 + j * 2.6, 1.1), 0.2, 4.2, c, v=24)
    s.ground("grass", area=(-160, 160, 60, 170), zfn=lambda x, y: -1.0 + min(1.0, max(0.0, (y - 62) / 30)) * (8.0 + 26.0 * FX.fbm(x * 0.012, y * 0.02, 5)), step=2.0, relief=0.0, tint="#6F7A5C", name="far hills")
    K.box("deck overhead", (0.0, 2.4, 3.3), (30.0, 5.4, 0.3), deck_mat(), bev=0.02)
    ld = bpy.data.lights.new("water bounce", 'AREA'); ld.energy = 120.0; ld.size = 6.0; ld.color = (0.75, 0.9, 0.9)
    lo = bpy.data.objects.new("water bounce", ld); bpy.context.collection.objects.link(lo); lo.location = (0.0, 1.5, 0.1); lo.rotation_euler = (0, 0, 0)
    wood = FX.ph_mat("weathered_planks", scale=0.8, name="pier timber", bump=1.6)
    for k in range(-12, 13):
        K.box(f"deck joist {k}", (k * 1.1 + 0.5, 2.4, 3.07), (0.16, 5.4, 0.18), wood, bev=0.01)
    for j in range(3):
        K.box(f"pile cap {j}", (0.0, 0.42 + j * 2.6, 2.92), (30.0, 0.3, 0.2), concrete(), bev=0.02)
    w = sea((-40, 40, 0.3, 60), -0.42, name="pile sea", wave=1.1)
    s.move(w, [(0.0, (0, 0, 0), None), (0.1, (0, 0, 0), None), (0.45, (0, 0, 0.4), None), (0.8, (0, 0, 0.7), None), (1.0, (0, 0, 0.72), None)], by="water")
    tape = s.real("tape_measure", at=(0.32, 0.3, 0.1), yaw=90, height=0.14, name="tape measure")
    strip = K.box("tape blade", (0, 0, 0), (0.03, 0.004, 0.28), _mat("tape yellow", "#E8C21E", rough=0.4), bev=0.0, parent=None)
    strip.parent = tape; strip.location = (0.0, 0.0, -0.14)
    s.handle(tape, [(0.0, "show"), (0.3, Vector((0.3, 0.3, 0.3))), (1.0, Vector((0.3, 0.3, 0.3)))], side="R", back=None, both=False)
    s.act([(0.02, "look", new, 0.6), (0.04, "face", "worried"), (0.4, "look", w, 1.0), (0.72, "face", "alarmed", 0.9), (0.84, "look", "lens", 0.9)])
    s.touch = ("big pile:pile rocks", "big pile:pile sea", "1880 waterline:big pile", "mussel:big pile", "mussel:mussel", "mussel:pile sea", "mussel:barnacle crust", "mussel:1880 waterline", "pile streak:big pile", "pile streak:today waterline", "pile streak:pile cap", "today waterline:big pile", "barnacle crust:big pile", "under pile:pile sea", "under pile:pile rocks", "far hills:pile sea", "under pile:far hills",
               "shore rock:pile rocks", "shore rock:pile sea", "pile rocks:pile sea", "1880 waterline:pile sea", "today waterline:pile sea", "barnacle crust:pile sea",
               "deck overhead:under pile", "deck joist:deck overhead", "deck joist:pile cap", "pile cap:deck joist", "pile cap:under pile", "pile cap:big pile", "pile cap:deck overhead", "deck joist:deck joist", "deck overhead:big pile", "tape measure:big pile", "tape blade:big pile", "tape blade:tape measure")
    s.happens("under the pier the sea climbs a concrete pile from its pale 1880 waterline to the red line nine inches higher, while he holds his tape measure at the red line",
              [w], 0.1, 0.8, moves=[w])
    s.crane(0.1, 1.0, 0.3, look=Vector((0.5, 1.5, 0.2)))
    return s.done()


def shot5():
    """FEELING: resolve. TECHNIQUE: WIDE-ish (about 0.2) at a wooden fishing dock in the afternoon; a slow orbit. Blocking:
    Data on the sand at the dock's foot carrying a new plank in both hands, the dock running out to sea behind him.
    Performance: the first swell rolls under the planks; the sea comes up and the next ones hit the planks, throwing
    spray through them and kicking one plank up loose; he looks from the dock to us with the new plank."""
    s = D.Shot(globals(), "wooden_dock_golden_hour")
    s.sky("day", sun_az=-40, strength=1.0)
    s.hero(u=0.58, height=0.2, face_v=0.42, cam_h=1.0, yaw=-25)
    beach = lambda x, y: -0.5 * max(0.0, y - 0.3) + 0.02 * math.sin(x)
    s.ground("sand", area=(-30, 30, -6, 10), zfn=beach, relief=0.02, name="dock beach")
    dock = s.model("modular_wooden_pier", at=(-1.4, 2.2, -0.6), yaw=0, scale=1.0, name="fishing dock")
    s.ground("grass", area=(-160, 160, 60, 170), zfn=lambda x, y: -1.0 + min(1.0, max(0.0, (y - 62) / 30)) * (8.0 + 26.0 * FX.fbm(x * 0.012, y * 0.02, 5)), step=2.0, relief=0.0, tint="#6F7A5C", name="far hills")
    w = sea((-60, 60, 1.0, 90), -0.55, name="dock sea", wave=1.5)
    s.move(w, [(0.0, (0, 0, 0), None), (0.3, (0, 0, 0.05), None), (0.55, (0, 0, 0.6), None), (1.0, (0, 0, 0.66), None)], by="water")
    loose = K.box("loose plank", (-1.4, 3.4, 0.3), (1.4, 0.22, 0.04), planks(), bev=0.006)
    p0 = Vector(loose.location)
    s.move(loose, [(0.0, tuple(p0), (0, 0, 0)), (0.66, tuple(p0), (0, 0, 0)), (0.72, tuple(p0 + Vector((0.1, -0.2, 0.45))), (20, 8, 10)),
                   (0.82, tuple(p0 + Vector((0.4, -0.9, -0.3))), (40, 14, 20)), (1.0, tuple(p0 + Vector((0.5, -1.1, -0.42))), (44, 15, 22))], by="water")
    for k, tt in enumerate((0.58, 0.64, 0.7, 0.78, 0.86, 0.94)):
        spray(s, (-1.4, 2.4 + 1.3 * k, 0.0), tt, n=70, speed=3.4, spread=1.2, up=2.8, ground_z=-0.2, seed=50 + k)
    s.real("house", at=(7.0, -6.0, 0.0), yaw=200, height=5.0, name="dock house")
    newp = K.box("new plank", (0, 0, 0), (0.7, 0.12, 0.03), planks(), bev=0.005)
    newp.location = tuple(s.hand_point("R", "low", 0.0) + Vector((-0.1, 0, 0)))
    s.handle(newp, [(0.0, "low"), (1.0, "low")], back=None, both=True)
    s.act([(0.02, "look", dock, 0.6), (0.04, "face", "determined"), (0.66, "look", loose, 0.5), (0.7, "face", "surprised"), (0.84, "look", "lens", 0.9), (0.86, "face", "wry")])
    s.touch = ("fishing dock:dock sea", "fishing dock:dock beach", "loose plank:fishing dock", "loose plank:dock sea", "loose plank:dock beach", "dock beach:dock sea", "far hills:dock sea", "sea spray:dock sea",
               "sea spray:fishing dock", "sea spray:sea spray", "sea spray:loose plank", "dock house:dock beach")
    s.happens("at a wooden fishing dock the sea comes up, and swells that first rolled under the planks now hit them, throwing spray up through them and kicking a plank loose",
              [w, loose], 0.3, 0.85, moves=[w, loose])
    s.orbit(0.05, 1.0, -24)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
