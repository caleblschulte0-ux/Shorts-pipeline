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


def swell(s, name, w, travel, a0, a1, cross, length, R, t0, t1, rise=0.0):
    """A SWELL YOU CAN SEE (look 1: "calm water and floating confetti"): a long hump of the sea's own water with a
    thin white lip, rolling along `travel` ("y" or "x") from a0 to a1 between shares t0 and t1, its crest across the
    other axis at `cross` (the middle of its run), `length` long. It surfaces at t0 and sinks back after t1. `rise`
    lifts it with a rising tide (the water plane's own rise by then). Returns the root."""
    root = _E(name)
    sea_m = w.active_material
    if travel == "y":
        body = K.cyl(f"{name} body", (cross, 0.0, 0.0), R, length, sea_m, rot=(0, RAD(90), 0), v=32, parent=root)
        body.scale = (0.32, 3.6, 1.0)
        at = lambda a, z: (0.0, a, z)
    else:
        body = K.cyl(f"{name} body", (0.0, cross, 0.0), R, length, sea_m, rot=(RAD(90), 0, 0), v=32, parent=root)
        body.scale = (3.6, 0.32, 1.0)
        at = lambda a, z: (a, 0.0, z)
    zs = float(w.location.z); lo = zs - 0.5 * R; hi = zs - 0.16 * R + rise
    s.move(root, [(0.0, at(a0, lo), None), (max(0.0, t0 - 0.04), at(a0, lo), None), (t0, at(a0, hi), None), (t1, at(a1, hi), None),
                  (min(1.0, t1 + 0.07), at(a1, lo), None), (1.0, at(a1, lo), None)], by="water")
    return root


def mist(s, p, t, w=1.0, h=1.4):
    """white water thrown up where a wave hits: a short, thin puff (volumes are dear: two a shot at most)"""
    return s.dust(Vector(p), t, w=w, h=h, dur=1.3, col=(0.93, 0.96, 0.96), dens=2.4)


def shot1():
    """FEELING: danger. TECHNIQUE: WIDE (Data about 0.14 of the frame) on the beach right beside the pier; the lens
    cranes up as a swell rolls in and a section of the deck tears off in front of him. Blocking: Data on the wet sand at
    frame right, the pier striding out from frame left close beside him, the section that goes in the foreground.
    Performance: a big swell rolls in under the pier and bursts white against it; the section with its rail and lamp
    tears loose, tilts and drops into the foam; he flinches back from it, then turns to us."""
    s = D.Shot(globals(), "pacifica_pier_breaking_waves")
    s.sky("day", sun_az=-60, strength=1.0)
    s.hero(u=0.66, height=0.14, face_v=0.3, cam_h=1.1, yaw=-30)
    beach = lambda x, y: -0.16 * max(0.0, y - 0.8) + 0.03 * math.sin(x * 0.6)
    s.ground("sand", area=(-30, 30, -6, 12), zfn=beach, relief=0.03, name="pacifica beach")
    w = sea((-60, 60, 1.6, 90), -0.32, name="pacific", wave=1.4)
    s.move(w, [(0.0, (0, 0, 0), None), (0.3, (0, 0, 0), None), (0.45, (0, 0, 0.25), None), (0.7, (0, 0, 0.1), None), (1.0, (0, 0, 0.12), None)], by="water")
    secs = pier("pier", -1.9, -3.0, 45.0, 1.5, skip=(2,), seabed=-1.4)
    drop = secs[2]                                         # y 1.8 to 4.2: in front of him, the nearest bay over the water
    p0 = Vector(drop.location)
    s.move(drop, [(0.0, tuple(p0), (0, 0, 0)), (0.4, tuple(p0), (0, 0, 0)), (0.46, tuple(p0 + Vector((0.0, 0.0, 0.3))), (0, -8, 0)),
                  (0.62, tuple(p0 + Vector((0.5, 0.2, -1.3))), (22, -34, 6)), (0.78, tuple(p0 + Vector((0.7, 0.4, -1.95))), (28, -42, 8)),
                  (1.0, tuple(p0 + Vector((0.75, 0.45, -2.0))), (29, -43, 8))], by="water")
    sw1 = swell(s, "swell one", w, "y", 26.0, 3.0, -2.0, 30.0, 0.5, 0.08, 0.44)
    sw2 = swell(s, "swell two", w, "y", 30.0, 6.0, 2.0, 30.0, 0.4, 0.5, 0.9, rise=0.2)
    mist(s, (-1.9, p0.y, -0.2), 0.43, w=2.6, h=2.4)
    spray(s, (-1.9, p0.y, 0.0), 0.44, n=140, speed=4.2, spread=2.4, up=3.0, ground_z=-0.3, seed=3)
    fh = lambda x, y: -1.0 + min(1.0, max(0.0, (y - 70) / 30)) * (8.0 + 26.0 * FX.fbm(x * 0.012, y * 0.02, 5))
    s.ground("grass", area=(-160, 160, 68, 170), zfn=fh, step=2.0, relief=0.0, tint="#6F7A5C", name="far hills")
    rnd = random.Random(2)
    for k in range(10):
        FX.block(f"beach rock {k}", (rnd.uniform(1.0, 4.0), rnd.uniform(0.6, 2.4), -0.08), rnd.uniform(0.06, 0.2), _mat("wet rock", "#4D4A45", rough=0.6), rnd)
    s.shake(0.46, amp=0.02, dur=0.5)
    s.act([(0.02, "look", sw1), (0.04, "face", "worried"), (0.3, "look", drop, 1.0), (0.32, "turn", -55, 1.6), (0.46, "face", "alarmed"),
           (0.5, "step", (0.04, -0.12)), (0.8, "turn", -25, 1.4), (0.86, "look", "lens", 1.0)])
    s.touch = ("beach rock:pacifica beach", "beach rock:pacific", "beach rock:beach rock", "far hills:pacific", "pier:pacific", "pier:pacifica beach", "pier:pier", "pacific:pacifica beach",
               "sea spray:pacific", "sea spray:pier", "sea spray:sea spray", "swell:pacific", "swell:pier", "swell:pacifica beach", "swell:swell", "swell:sea spray", "swell:beach rock", "dust:pier", "dust:pacific", "dust:swell")
    s.happens("a big swell rolls in under the Pacifica Pier and bursts white against it; one section of its deck, with its rail and lamp, tears loose, tilts and drops into the foam",
              [drop, sw1], 0.08, 0.8, moves=[drop, sw1])
    s.crane(0.12, 1.0, 0.7, look=Vector((-1.6, 4.0, 0.4)))
    return s.done()


def shot2():
    """FEELING: danger (the cold open). TECHNIQUE: CLOSE (about 0.45) on the deck; a slow push in, a shake on each
    hit. Blocking: Data on the deck by the rail, the deck running across the frame, the grey sea
    and the next piles beyond the rail. Performance: a wave slams up under the deck and the slab beside him heaves and
    cracks up, white water bursting up through the gap; another hit; he flinches, alarmed, and looks to us."""
    s = D.Shot(globals(), "pier_deck_waves_from_below")
    s.sky("day", sun_az=40, strength=1.0)
    s.hero(u=0.3, height=0.36, face_v=0.5, cam_h=1.5, yaw=25)
    dm = FX.ph_mat("weathered_planks", scale=0.55, tint="#D9CDB8", name="deck close", bump=2.0); c = concrete(); r = rail()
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
    K.board("pier sign", ["PACIFICA PIER"], (2.3, 1.6, 0.78), 0.0, w=1.0, h=0.2, col="#1F4E79", ink="#FFFFFF")
    for sx in (1.85, 2.75):
        K.box(f"pier sign leg {sx}", (sx, 1.6, 0.6), (0.04, 0.04, 0.2), r, bev=0.004)
    heave = slabs[5]                                        # the slab behind his right side, by the rail: x 1.2, y 1.0
    p0 = Vector(heave.location)
    s.move(heave, [(0.0, tuple(p0), (0, 0, 0)), (0.2, tuple(p0), (0, 0, 0)), (0.26, tuple(p0 + Vector((0, 0, 0.3))), (10, -7, 0)),
                   (0.34, tuple(p0 + Vector((0, 0, 0.05))), (2, -1, 0)), (0.58, tuple(p0 + Vector((0, 0, 0.05))), (2, -1, 0)),
                   (0.64, tuple(p0 + Vector((0.05, 0, 0.5))), (18, -12, 4)), (1.0, tuple(p0 + Vector((0.05, 0, 0.45))), (17, -11, 4))], by="water")
    mist(s, (1.2, 1.0, -0.3), 0.22, w=1.0, h=1.6); mist(s, (1.2, 1.0, -0.3), 0.6, w=1.3, h=2.0)
    for k, (t, n) in enumerate(((0.22, 70), (0.6, 110))):
        spray(s, (1.8, 0.4, -0.3), t, n=n, speed=3.6, spread=0.6, up=3.0, ground_z=-0.24, seed=10 + k)
        spray(s, (0.9, 1.6, -0.3), t + 0.02, n=40, speed=3.0, spread=0.5, up=2.6, ground_z=-0.24, seed=20 + k)
    s.shake(0.24, amp=0.03, dur=0.4); s.shake(0.62, amp=0.04, dur=0.5)
    s.act([(0.02, "look", Vector((0.6, 4.0, -0.6))), (0.04, "face", "neutral"), (0.24, "face", "alarmed", 0.6), (0.27, "look", heave, 0.9),
           (0.3, "turn", -12, 1.8),
           (0.7, "face", "worried"), (0.84, "look", "lens", 0.9)])
    s.touch = ("deck slab:deck slab", "deck rail:deck post", "deck rail low:deck post", "deck rail:deck rail", "deck rail low:deck rail low", "far pile:pier sea", "far hills:pier sea", "deck lamp post:deck rail", "deck lamp post:deck rail low", "deck lamp post:deck slab", "deck lamp head:deck lamp post",
               "sea spray:deck slab", "sea spray:sea spray", "sea spray:pier sea", "sea spray:deck rail",
               "deck post:deck slab", "deck slab:deck post", "pier sign:deck rail", "pier sign leg:deck rail", "pier sign leg:pier sign", "pier sign:pier sign", "swell:pier sea", "swell:far pile", "swell:swell", "swell:deck slab", "dust:deck slab", "dust:deck rail", "dust:pier sea", "dust:swell", "deck slab:deck rail", "deck slab:deck rail low", "deck lamp post:deck slab")
    s.happens("waves slam up under the pier's deck: the slab beside him heaves up and cracks, white water bursting up through the gap, twice",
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
    s.sky("day", sun_az=-50, strength=1.0)
    s.hero(u=0.42, height=0.26, face_v=0.74, cam_h=1.3, yaw=-15)
    c = concrete()
    s.ground("gravel", area=(-30, 30, -0.42, 30), zfn=lambda x, y: 0.0, relief=0.0, name="promenade")
    K.box("seawall face", (0.0, -0.62, -0.7), (60.0, 0.4, 1.4), c, bev=0.03)
    K.box("seawall cap", (0.0, -0.56, -0.03), (60.0, 0.32, 0.08), _mat("cap concrete", "#BDB7AC", rough=0.7), bev=0.02)
    K.box("old high tide line", (0.0, -0.825, -0.4), (60.0, 0.02, 0.1), _mat("tide paint", "#F2F0E8", rough=0.6), bev=0.0)
    ink = _mat("tide ink", "#101010", rough=0.6)
    for k, x in enumerate((-2.6, 0.0, 2.6)):
        K.text(f"tide label {k}", "NORMAL HIGH TIDE", (x, -0.84, -0.4), 0.07, (RAD(90), 0, 0), ink, extrude=0.002)
    K.box("barnacle band", (0.0, -0.825, -0.62), (60.0, 0.02, 0.26), _mat("barnacles", "#5C5A50", rough=0.95), bev=0.0)
    w = sea((-60, 60, -60, -0.82), -0.66, name="seawall sea", wave=1.6)
    s.move(w, [(0.0, (0, 0, 0), None), (0.06, (0, 0, 0), None), (0.7, (0, 0, 0.6), None), (1.0, (0, 0, 0.64), None)], by="water")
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
           (0.52, "look", gull, 0.5), (0.58, "face", "surprised", 1.2), (0.7, "turn", 22, 1.0), (0.86, "look", "lens", 0.8), (0.88, "face", "wry")])
    s.touch = ("seawall face:seawall sea", "seawall face:promenade", "seawall cap:seawall face", "seawall cap:promenade", "old high tide line:seawall face", "tide label:old high tide line", "tide label:seawall face", "tide label:seawall sea", "barnacle band:seawall face",
               "old high tide line:seawall sea", "barnacle band:seawall sea", "promenade palm:promenade", "beach house:promenade", "beach house:beach house", "gull:promenade",
               "sea spray:seawall sea", "sea spray:seawall face", "sea spray:sea spray", "stolen sandwich:gull", "sandwich:gull", "seawall sea:promenade")
    s.happens("the tide climbs the seawall's face, past its dark band at the usual high-tide line, up toward his feet; a gull hops over and steals the sandwich from his hand",
              [w, gull], 0.06, 0.78, moves=[w, gull])
    s.rack(0.12, 0.28, sea_pt, back=(0.5, 0.58))
    return s.done()


def shot4():
    """FEELING: dread. TECHNIQUE: CLOSE (about 0.45) on a piling under the pier in green shade; a crane up the pile
    from the water to the deck overhead. Blocking: Data wading in the shallows at the pile's foot, his tape measure held to it;
    the pile with its low pale 1880 line and a red line nine inches above; the deck dark above. Performance: the water
    climbs from the old line to the new one and on; he holds the tape at the new line, looks from it to us."""
    s = D.Shot(globals(), "under_pier_piling_marks")
    s.sky("day", sun_az=-35, strength=1.0)
    s.hero(u=0.3, height=0.45, face_v=0.6, cam_h=0.5, yaw=28)
    c = FX.ph_mat("weathered_planks", scale=1.6, tint="#E2D3BC", name="timber pile", bump=2.5)
    s.ground("shore", area=(-12, 12, -6, 0.9), zfn=lambda x, y: 0.03 * FX.fbm(x * 0.8, y * 0.8, 6) - 0.02 * max(0.0, y - 1.0), relief=0.05, name="pile rocks")
    rnd = random.Random(7)
    for k in range(8):
        FX.block(f"shore rock {k}", (rnd.uniform(-3, 3), rnd.uniform(1.2, 3.0), -0.05), rnd.uniform(0.12, 0.3), _mat("wet rock", "#4D4A45", rough=0.6), rnd)
    pile = K.cyl("big pile", (0.5, 0.42, 1.1), 0.2, 4.2, c, v=28)
    old = K.cyl("1880 waterline", (0.5, 0.42, 0.12), 0.205, 0.04, _mat("old line white", "#E8E4D6", rough=0.6), v=28)
    new = K.cyl("today waterline", (0.5, 0.42, 0.36), 0.205, 0.04, _mat("new line red", "#C3352B", rough=0.5), v=28)
    bd = Vector((-0.31, -0.95, 0.0)); yaw = math.atan2(bd.x, -bd.y)    # the tide board faces the lens
    bc = Vector((0.5, 0.42, 0.0)) + bd * 0.215
    gb = K.box("tide board", (bc.x, bc.y, 0.32), (0.3, 0.02, 0.6), _mat("tide board white", "#F4F2EA", rough=0.55), bev=0.004); gb.rotation_euler = (0, 0, yaw)
    ink = _mat("tide ink", "#101010", rough=0.6); red = _mat("new line red", "#C3352B", rough=0.5)
    for k in range(13):
        z = 0.04 + 0.05 * k; tw = 0.08 if k % 2 == 0 else 0.045
        o = K.box(f"tide tick {k}", (bc.x + bd.x * 0.012 - 0.115 * math.cos(yaw), bc.y + bd.y * 0.012 - 0.115 * math.sin(yaw), z), (tw * 0.6, 0.004, 0.008), ink, bev=0.0)
        o.rotation_euler = (0, 0, yaw)
    for word, z, m, sz in (("1880", 0.12, ink, 0.085), ("NOW", 0.36, red, 0.1), ("NOAA", 0.55, ink, 0.06)):
        q = bc + bd * 0.014 + Vector((0.03 * math.cos(yaw), 0.03 * math.sin(yaw), z))
        K.text(f"tide word {word}", word, tuple(q), sz, (RAD(90), 0, yaw), m, extrude=0.002)
    mus = _mat("mussels", "#1E2228", rough=0.35); rnd2 = random.Random(11)
    for k in range(70):                                     # mussels crusted on the pile below the old line
        an = RAD(rnd2.uniform(-40, 60)); z = rnd2.uniform(0.0, 0.08)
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
    w = sea((-40, 40, -8, 60), 0.05, name="pile sea", wave=0.9)
    s.move(w, [(0.0, (0, 0, 0), None), (0.08, (0, 0, 0), None), (0.3, (0, 0, 0.07), None), (0.72, (0, 0, 0.31), None), (1.0, (0, 0, 0.32), None)], by="water")
    tape = s.real("tape_measure", at=(0.32, 0.3, 0.1), yaw=90, height=0.14, name="tape measure")
    strip = K.box("tape blade", (0, 0, 0), (0.05, 0.004, 0.3), _mat("tape yellow", "#E8C21E", rough=0.4), bev=0.0, parent=None)
    strip.parent = tape; strip.location = (0.0, 0.0, -0.14)
    s.act([(0.04, "turn", 50, 1.6)])                            # he turns square to the pile before he raises the tape
    s.handle(tape, [(0.3 + k * 0.7 / 20.0, "low") for k in range(21)], side="R", back=None, both=False, lead=1.4)
    s.act([(0.02, "look", new, 0.6), (0.04, "face", "worried"), (0.4, "look", w, 1.0), (0.72, "face", "alarmed", 0.9), (0.84, "look", "lens", 0.9)])
    s.touch = ("big pile:pile rocks", "big pile:pile sea", "1880 waterline:big pile", "tide board:big pile", "tide tick:tide board", "tide word:tide board", "tide tick:pile sea", "tide word:pile sea", "tide board:pile sea", "tide board:1880 waterline", "tide board:today waterline", "tide tick:1880 waterline", "tide tick:today waterline", "tide word:1880 waterline", "tide word:today waterline", "tide board:mussel", "tide tick:big pile", "mussel:big pile", "mussel:mussel", "mussel:pile sea", "mussel:barnacle crust", "mussel:1880 waterline", "pile streak:big pile", "pile streak:today waterline", "pile streak:pile cap", "today waterline:big pile", "barnacle crust:big pile", "under pile:pile sea", "under pile:pile rocks", "far hills:pile sea", "under pile:far hills",
               "shore rock:pile rocks", "shore rock:pile sea", "pile rocks:pile sea", "1880 waterline:pile sea", "today waterline:pile sea", "barnacle crust:pile sea",
               "deck overhead:under pile", "deck joist:deck overhead", "deck joist:pile cap", "pile cap:deck joist", "pile cap:under pile", "pile cap:big pile", "pile cap:deck overhead", "deck joist:deck joist", "deck overhead:big pile", "tape measure:big pile", "tape blade:big pile", "tape blade:tape measure")
    s.happens("under the pier the sea climbs a concrete pile on its tide board from the 1880 mark to the red NOW mark nine inches higher, while he holds his tape measure at the red line",
              [w], 0.1, 0.8, moves=[w])
    s.crane(0.1, 1.0, 0.25, look=Vector((0.4, 0.2, 0.3)))
    return s.done()


def shot5():
    """FEELING: resolve. TECHNIQUE: WIDE (about 0.2) side-on to a low wooden pier off the beach; a slow orbit. Blocking:
    Data on the sand at the pier's foot at frame left, the pier running across the frame out to sea at frame right, its
    plank deck low over the water, so the gap between the swells and the planks is plain to see. Performance: the first
    swells roll in UNDER the planks with daylight between; the sea comes up, and the next swell slams into the planks,
    white water bursting up through them and kicking a plank loose; he turns from it to us with the question."""
    s = D.Shot(globals(), "wooden_dock_golden_hour")
    s.sky("day", sun_az=-30, strength=1.0)
    s.hero(u=0.2, height=0.2, face_v=0.45, cam_h=0.8, yaw=40)
    beach = lambda x, y: -0.45 * max(0.0, x - 0.3) - 0.35 * max(0.0, y - 1.0) + 0.02 * math.sin(y)
    s.ground("sand", area=(-30, 30, -6, 30), zfn=beach, relief=0.02, name="dock beach")
    w = sea((-60, 90, -60, 90), -0.62, name="dock sea", wave=1.6)
    s.move(w, [(0.0, (0, 0, 0), None), (0.3, (0, 0, 0.1), None), (0.4, (0, 0, 0.0), None), (0.7, (0, 0, 0.72), None), (0.8, (0, 0, 0.62), None), (1.0, (0, 0, 0.66), None)], by="water")
    wood = FX.ph_mat("weathered_planks", scale=0.9, name="dock timber", bump=1.6); pl = planks()
    DZ = 0.12; Y = 1.7                                       # the deck top and the pier's line, across the frame
    for k in range(40):                                      # planks laid across the pier, a hand's gap apart
        K.box(f"dock plank {k}", (0.6 + 0.2 * k, Y, DZ - 0.02), (0.17, 1.1, 0.04), pl, bev=0.004)
    for k in range(9):
        x = 0.6 + 1.0 * k
        for sy in (-1, 1):
            K.cyl(f"dock pile {k} {sy}", (x, Y + sy * 0.5, DZ - 0.9), 0.07, 1.8, wood, v=16)
        K.box(f"dock beam {k}", (x, Y, DZ - 0.1), (0.12, 1.2, 0.12), wood, bev=0.01)
    K.box("dock rail", (4.6, Y - 0.56, DZ + 0.42), (8.2, 0.05, 0.05), wood, bev=0.008)
    for k in range(9):
        K.box(f"dock rail post {k}", (0.6 + 1.0 * k, Y - 0.56, DZ + 0.2), (0.05, 0.05, 0.44), wood, bev=0.006)
    loose = bpy.data.objects["dock plank 14"]               # the plank the swell kicks up
    p0 = Vector(loose.location)
    s.move(loose, [(0.0, tuple(p0), (0, 0, 0)), (0.7, tuple(p0), (0, 0, 0)), (0.75, tuple(p0 + Vector((0.0, -0.1, 0.5))), (30, 10, 8)),
                   (0.86, tuple(p0 + Vector((0.2, -0.6, 0.1))), (70, 18, 20)), (1.0, tuple(p0 + Vector((0.3, -0.8, -0.28))), (88, 20, 24))], by="water")
    mist(s, (p0.x, Y, DZ - 0.2), 0.72, w=1.6, h=1.8)
    spray(s, (p0.x, Y, DZ), 0.72, n=120, speed=3.6, spread=1.0, up=3.0, ground_z=-0.3, seed=51)
    fh = lambda x, y: -1.0 + min(1.0, max(0.0, (y - 42) / 20)) * (14.0 + 40.0 * FX.fbm(x * 0.014, y * 0.02, 5))
    s.ground("grass", area=(-160, 160, 40, 170), zfn=fh, step=2.0, relief=0.0, tint="#6F7A5C", name="far hills")
    s.real("house", at=(-7.0, 12.0, 0.0), yaw=180, height=6.0, pick=1, name="dock house 0")
    pier("pacifica pier", 7.0, 4.0, 60.0, 1.6, seabed=-1.4)                  # the big pier from the first shot, beyond
    s.shake(0.73, amp=0.012, dur=0.4)
    s.act([(0.02, "look", Vector((4.0, Y, 0.0))), (0.04, "face", "worried"), (0.68, "look", loose, 0.8), (0.72, "face", "surprised", 1.2),
           (0.8, "turn", 0, 1.6), (0.88, "look", "lens", 1.0), (0.9, "face", "determined")])
    s.touch = ("dock plank:dock beam", "dock plank:dock plank", "dock beam:dock pile", "dock pile:dock sea", "dock pile:dock beach", "dock rail post:dock plank", "dock rail post:dock rail", "dock rail post:dock beam",
               "dock plank:dock beach", "dock beam:dock beach", "dock beach:dock sea", "far hills:dock sea", "dock sea:dock plank", "dock sea:dock beam", "dock sea:dock rail post", "dock sea:dock rail", "sea spray:dock sea", "sea spray:dock plank", "sea spray:sea spray", "sea spray:dock beam",
               "sea spray:dock rail", "sea spray:dock pile", "dock house:dock beach", "pacifica pier:dock sea", "pacifica pier:pacifica pier", "pacifica pier:dock beach", "swell:dock pile", "swell:dock sea", "swell:dock beach", "swell:dock beam", "swell:dock plank", "swell:swell",
               "dust:dock plank", "dust:dock beam", "dust:dock sea", "dust:swell", "dock plank 14:dock rail post")
    s.happens("swells that first roll under the low pier's planks with daylight between; the sea comes up and the next swell slams into the planks, bursting white through them and kicking one loose",
              [w, loose], 0.05, 0.86, moves=[w, loose])
    s.orbit(0.05, 1.0, 16)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
