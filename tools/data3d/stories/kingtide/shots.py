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


def drops(s, p, t, n=40, speed=4.5, spread=1.0, up=3.0, ground_z=0.0, seed=0):
    """a few big heavy drops thrown off a hit (look 2: many small slow specks read as snow): fast, few, falling"""
    s.debris(Vector(p), n, t, _mat("sea spray", FOAM, rough=0.15), speed=speed, size=(0.018, 0.04), seed=seed, spread=spread, up=up, ground_z=ground_z)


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


def foam_sea():
    """the sea's own water, turning to white foam toward a wave's crest (by the wave's own height, so a scaled wave
    keeps its white top)"""
    m = bpy.data.materials.get("breaker water")
    if m: return m
    m = bpy.data.materials.new("breaker water"); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    N = nt.nodes.new; L = nt.links.new
    tc = N("ShaderNodeTexCoord"); sp = N("ShaderNodeSeparateXYZ"); L(tc.outputs["Object"], sp.inputs[0])
    nz = N("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 5.0; nz.inputs["Detail"].default_value = 8.0; nz.inputs["Roughness"].default_value = 0.65
    L(tc.outputs["Object"], nz.inputs["Vector"])
    mr = N("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.42; mr.inputs["From Max"].default_value = 0.82; L(sp.outputs[2], mr.inputs["Value"])
    ad = N("ShaderNodeMath"); ad.operation = 'MULTIPLY_ADD'; L(nz.outputs["Fac"], ad.inputs[0]); ad.inputs[1].default_value = 0.9; L(mr.outputs[0], ad.inputs[2])
    sb = N("ShaderNodeMath"); sb.operation = 'SUBTRACT'; sb.use_clamp = True; L(ad.outputs[0], sb.inputs[0]); sb.inputs[1].default_value = 0.45
    rp = N("ShaderNodeValToRGB"); L(sb.outputs[0], rp.inputs["Fac"]); el = rp.color_ramp.elements
    el[0].position = 0.05; el[0].color = (*K.lin(SEA), 1); el[1].position = 0.6; el[1].color = (*K.lin(FOAM), 1)
    L(rp.outputs["Color"], bs.inputs["Base Color"])
    rr = N("ShaderNodeMapRange"); L(sb.outputs[0], rr.inputs["Value"]); rr.inputs["To Min"].default_value = 0.08; rr.inputs["To Max"].default_value = 0.8
    L(rr.outputs[0], bs.inputs["Roughness"])
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = 0.05; L(nz.outputs["Fac"], bp.inputs["Height"]); L(bp.outputs["Normal"], bs.inputs["Normal"])
    bs.inputs["IOR"].default_value = 1.33
    return m


def breaker(s, name, length, z, a0, a1, t0, t1, h0=0.3, h1=1.0, axis="y", cross=0.0):
    """A WAVE YOU CAN SEE COMING (look 2: "no wave ever hits anything"): a long ridge of sea, steep in front, foam on
    its crest, rolling along -y (axis "y") or +x (axis "x") from a0 to a1 between t0 and t1, growing from h0 to h1
    metres as it comes, then slumping into the sea where it hits. Its crest runs across the other axis, `length` long,
    centred at `cross`."""
    def prof(x, y):
        f = math.exp(-(y / 0.6) ** 2) if y < 0 else math.exp(-(y / 1.7) ** 2)
        e = max(0.0, min(1.0, (x + length / 2) / 2.0, (length / 2 - x) / 2.0)); e = e * e * (3 - 2 * e)
        return f * e - 0.05
    o = FX.grid(name, -length / 2, length / 2, -2.5, 5.0, prof, foam_sea(), step=0.12)
    if axis == "y":
        at = lambda a: (cross, a, z); rot = (0, 0, 0)
    else:
        at = lambda a: (a, cross, z); rot = (0, 0, 90)
    s.move(o, [(0.0, at(a0), rot), (t0, at(a0), rot), (t1, at(a1), rot), (1.0, at(a1), rot)], by="water")
    for t, h in ((0.0, 0.01), (max(0.0, t0 - 0.01), 0.01), (t0 + 0.03, h0), (t1, h1), (min(1.0, t1 + 0.07), 0.01), (1.0, 0.01)):
        o.scale = (1.0, 1.0, h); o.keyframe_insert("scale", frame=D._F(s.T(t)))
    return o


def burst(s, p, t, w=2.0, h=2.6):
    """white water thrown up where a wave hits: a short puff (volumes are dear: two a shot at most)"""
    return s.dust(Vector(p), t, w=w, h=h, dur=1.5, col=(0.95, 0.97, 0.97), dens=3.0)


def shot1():
    """FEELING: danger. TECHNIQUE: WIDE (Data about 0.16 of the frame) low on the wet sand beside the pier,
    the tall concrete pier looming over the frame; the lens cranes up as the waves come. Blocking: Data at frame right
    in front, facing us; the pier striding out from frame left close beside him, the section that goes in the middle
    of the frame. Performance: a big foaming wave rolls in under the pier and explodes white up against the deck; he
    throws his arms up and turns to it; a second wave hits and the section tears loose and drops into the sea."""
    s = D.Shot(globals(), "pacifica_pier_breaking_waves")
    s.sky("day", sun_az=-60, strength=1.0)
    s.hero(u=0.68, height=0.16, face_v=0.3, cam_h=0.6, yaw=-12)
    beach = lambda x, y: -0.16 * max(0.0, y - 0.8) + 0.03 * math.sin(x * 0.6)
    s.ground("sand", area=(-30, 30, -6, 12), zfn=beach, relief=0.03, name="pacifica beach")
    w = sea((-60, 60, 1.6, 90), -0.32, name="pacific", wave=1.4)
    s.move(w, [(0.0, (0, 0, 0), None), (0.18, (0, 0, 0.12), None), (0.3, (0, 0, 0.0), None), (0.44, (0, 0, 0.18), None), (0.7, (0, 0, 0.06), None), (1.0, (0, 0, 0.08), None)], by="water")
    secs = pier("pier", -1.7, -4.0, 45.0, 2.6, w=2.6, skip=(3,), seabed=-1.4)
    drop = secs[3]                                         # y 3.2 to 5.6: the first bay over the water, mid-frame
    p0 = Vector(drop.location)
    s.move(drop, [(0.0, tuple(p0), (0, 0, 0)), (0.44, tuple(p0), (0, 0, 0)), (0.48, tuple(p0 + Vector((0.0, 0.0, 0.35))), (0, -9, 0)),
                  (0.6, tuple(p0 + Vector((0.5, 0.2, -1.6))), (24, -36, 6)), (0.7, tuple(p0 + Vector((0.8, 0.4, -2.9))), (30, -44, 8)),
                  (1.0, tuple(p0 + Vector((0.85, 0.45, -3.0))), (31, -45, 8))], by="water")
    breaker(s, "breaker one", 14.0, -0.32, 26.0, 4.4, 0.02, 0.2, h0=0.5, h1=1.9, cross=-1.0)
    breaker(s, "breaker two", 14.0, -0.32, 30.0, 4.4, 0.24, 0.46, h0=0.5, h1=2.3, cross=-1.0)
    burst(s, (-1.7, 4.4, 0.4), 0.2, w=3.0, h=3.2)
    burst(s, (-1.4, 4.4, 0.4), 0.46, w=3.4, h=3.6)
    drops(s, (-1.0, 4.4, 1.2), 0.47, n=60, speed=5.5, spread=1.6, up=3.0, ground_z=-0.3, seed=3)
    drops(s, (-0.9, 4.8, -0.2), 0.68, n=40, speed=4.5, spread=1.4, up=2.6, ground_z=-0.3, seed=4)
    fh = lambda x, y: -1.0 + min(1.0, max(0.0, (y - 70) / 30)) * (6.0 + 18.0 * FX.fbm(x * 0.012, y * 0.02, 5))
    s.ground("grass", area=(-160, 160, 68, 170), zfn=fh, step=2.0, relief=0.0, tint="#8A9472", name="far hills")
    rnd = random.Random(2)
    for k in range(10):
        FX.block(f"beach rock {k}", (rnd.uniform(1.0, 4.0), rnd.uniform(0.6, 2.4), -0.08), rnd.uniform(0.06, 0.2), _mat("wet rock", "#4D4A45", rough=0.6), rnd)
    s.shake(0.2, amp=0.02, dur=0.4); s.shake(0.47, amp=0.03, dur=0.5)
    s.act([(0.02, "look", "lens"), (0.04, "face", "worried"), (0.14, "look", Vector((-1.6, 4.4, 1.0)), 0.6), (0.19, "face", "alarmed"), (0.2, "whoa", None, 0.8),
           (0.32, "turn", -50, 1.6), (0.46, "face", "surprised", 1.2), (0.82, "turn", -15, 1.6), (0.88, "look", "lens", 1.0), (0.9, "face", "alarmed")])
    s.touch = ("beach rock:pacifica beach", "beach rock:pacific", "beach rock:beach rock", "far hills:pacific", "pier:pacific", "pier:pacifica beach", "pier:pier", "pacific:pacifica beach",
               "sea spray:pacific", "sea spray:pier", "sea spray:sea spray", "breaker:pacific", "breaker:pier", "breaker:pacifica beach", "breaker:breaker", "breaker:sea spray", "breaker:beach rock", "dust:pier", "dust:pacific", "dust:breaker")
    s.happens("a big foaming wave rolls in under the Pacifica Pier and explodes white against its deck; a second wave hits and one section of the deck, with its rail and lamp, tears loose and drops into the sea",
              [drop], 0.02, 0.72, moves=[drop])
    s.crane(0.1, 1.0, 0.5, look=Vector((-1.4, 4.4, 1.2)))
    return s.done()


def shot2():
    """FEELING: danger (the cold open). TECHNIQUE: CLOSE (about 0.36) from just off the deck's edge over the water;
    a slow push in. Blocking: Data on the plank deck, the deck's edge and its beam across the middle of the frame,
    the grey sea right below it in the bottom third, the PACIFICA PIER sign on the rail behind him. Performance: a wave
    surges in under the deck and blasts white water up between the planks beside him, the planks there bucking up;
    he throws his arms up; a second wave, worse; he looks to us."""
    s = D.Shot(globals(), "pier_deck_waves_from_below")
    s.sky("day", sun_az=40, strength=1.0)
    s.hero(u=0.36, height=0.36, face_v=0.5, cam_h=1.5, yaw=20)
    pl = FX.ph_mat("weathered_planks", scale=0.55, tint="#D9CDB8", name="deck planks", bump=2.0); c = concrete(); r = rail()
    wood = FX.ph_mat("weathered_planks", scale=0.9, tint="#B9AC98", name="deck timber", bump=1.6)
    boards = {}
    for k in range(-30, 31):                                 # deck planks running out to sea, a finger's gap apart
        boards[k] = K.box(f"deck plank {k}", (k * 0.2, -0.65, -0.03), (0.18, 3.0, 0.06), pl, bev=0.004)
    K.box("deck fascia", (0.0, 0.88, -0.12), (12.2, 0.06, 0.18), wood, bev=0.006)
    for y in (-2.0, -0.6, 0.78):
        K.box(f"deck stringer {y}", (0.0, y, -0.18), (12.2, 0.16, 0.24), wood, bev=0.01)
    for k in range(-2, 3):
        for y in (-2.0, 0.85):
            K.cyl(f"deck pile {k} {y}", (k * 2.4 + 0.3, y, -1.2), 0.16, 2.0, c, v=20)
    for k in range(-5, 6):
        K.box(f"deck rail {k}", (k * 1.2, 0.95, 0.46), (1.18, 0.04, 0.04), r, bev=0.005)
        K.box(f"deck rail low {k}", (k * 1.2, 0.95, 0.22), (1.18, 0.03, 0.03), r, bev=0.004)
        K.box(f"deck post {k}", (k * 1.2 - 0.58, 0.95, 0.24), (0.05, 0.05, 0.48), r, bev=0.005)
    for k in range(-4, 6, 3):
        K.cyl(f"deck lamp post {k}", (k * 1.2 - 0.58, 1.0, 0.95), 0.025, 1.9, r, v=12)
        K.box(f"deck lamp head {k}", (k * 1.2 - 0.58, 0.85, 1.9), (0.08, 0.34, 0.06), r, bev=0.01)
    K.board("pier sign", ["PACIFICA PIER"], (-0.75, 0.9, 0.72), 0.0, w=1.0, h=0.2, col="#1F4E79", ink="#FFFFFF")
    K.board("closed sign", ["PIER CLOSED", "NOV 25 2026"], (-0.75, 0.9, 0.34), 0.0, w=0.6, h=0.2, col="#F4F1E6", ink="#B3261E")
    for k in range(-6, 8):
        K.cyl(f"far pile {k}", (k * 2.4, 10.0, -2.0), 0.16, 4.0, c, v=20)
    s.real("house", at=(-14.0, 40.0, 3.0), yaw=160, height=6.0, name="far house")
    s.ground("grass", area=(-160, 160, 60, 170), zfn=lambda x, y: -1.0 + min(1.0, max(0.0, (y - 62) / 30)) * (6.0 + 18.0 * FX.fbm(x * 0.012, y * 0.02, 5)), step=2.0, relief=0.0, tint="#8A9472", name="far hills")
    w = sea((-60, 60, -40, 90), -0.95, name="pier sea", wave=1.6)
    s.move(w, [(0.0, (0, 0, 0), None), (0.22, (0, 0, 0.25), None), (0.36, (0, 0, 0.05), None), (0.6, (0, 0, 0.3), None), (1.0, (0, 0, 0.12), None)], by="water")
    breaker(s, "breaker one", 9.0, -0.95, 14.0, 1.9, 0.02, 0.22, h0=0.4, h1=1.15, cross=0.6)
    breaker(s, "breaker two", 9.0, -0.95, 16.0, 1.9, 0.38, 0.6, h0=0.4, h1=1.35, cross=0.6)
    heave = [boards[k] for k in (4, 5, 6)]                   # the planks at his right, x 0.8 to 1.2
    for j, o in enumerate(heave):
        p0 = Vector(o.location); a = 1.0 - 0.25 * abs(j - 1)
        s.move(o, [(0.0, tuple(p0), (0, 0, 0)), (0.2, tuple(p0), (0, 0, 0)), (0.24, tuple(p0 + Vector((0, 0, 0.22 * a))), (6 * a, 0, 0)),
                   (0.32, tuple(p0 + Vector((0, 0, 0.03))), (1, 0, 0)), (0.58, tuple(p0 + Vector((0, 0, 0.03))), (1, 0, 0)),
                   (0.62, tuple(p0 + Vector((0, 0, 0.4 * a))), (14 * a, 4 * (j - 1), 0)), (1.0, tuple(p0 + Vector((0, 0, 0.32 * a))), (12 * a, 4 * (j - 1), 0))], by="water")
    burst(s, (0.9, 1.1, -0.5), 0.22, w=1.6, h=2.4); burst(s, (0.9, 0.9, -0.5), 0.6, w=2.0, h=2.8)
    drops(s, (1.0, 0.5, 0.05), 0.23, n=30, speed=4.0, spread=0.5, up=3.0, ground_z=0.0, seed=10)
    drops(s, (1.0, 0.5, 0.05), 0.61, n=45, speed=4.6, spread=0.6, up=3.0, ground_z=0.0, seed=11)
    s.shake(0.23, amp=0.03, dur=0.4); s.shake(0.61, amp=0.04, dur=0.5)
    s.act([(0.02, "look", Vector((0.5, 6.0, -0.6))), (0.04, "face", "worried"), (0.21, "face", "alarmed", 0.6), (0.22, "whoa", None, 0.7), (0.26, "look", heave[1], 0.9),
           (0.34, "turn", -12, 1.8), (0.6, "face", "alarmed"), (0.7, "turn", 18, 1.8), (0.86, "look", "lens", 0.9)])
    s.touch = ("deck plank:deck plank", "deck plank:deck stringer", "deck plank:deck fascia", "deck stringer:deck pile", "deck fascia:deck stringer", "deck pile:pier sea", "deck rail:deck post", "deck rail low:deck post", "deck rail:deck rail", "deck rail low:deck rail low",
               "deck post:deck plank", "deck lamp post:deck plank", "deck lamp post:deck rail", "deck lamp post:deck rail low", "deck lamp head:deck lamp post", "far pile:pier sea", "far hills:pier sea",
               "pier sign:deck rail", "pier sign:deck post", "closed sign:deck rail", "closed sign:deck post", "closed sign:pier sign", "pier sign:pier sign", "closed sign:closed sign",
               "breaker:pier sea", "breaker:deck pile", "breaker:deck stringer", "breaker:deck fascia", "breaker:breaker", "breaker:far pile", "breaker:deck plank",
               "sea spray:deck plank", "sea spray:sea spray", "sea spray:pier sea", "sea spray:deck rail", "dust:deck plank", "dust:deck stringer", "dust:pier sea", "dust:breaker", "dust:deck fascia")
    s.happens("a wave surges in under the pier's deck and blasts white water up between the planks beside him, the planks bucking up; then a second, bigger wave",
              heave, 0.02, 0.66, moves=heave)
    s.push(0.1, 0.9, Vector((0.0, 0.0, 0.55)), k=0.15)
    return s.done()


def shot3():
    """FEELING: dread, then a laugh. TECHNIQUE: MEDIUM (about 0.26) from over the water, facing the seawall; the focus
    racks from him down to the water climbing the wall, then back. Blocking: Data at the edge of the promenade on top of
    the seawall, a gull beside him on the cap; on the wall's face below them a red painted line, and above it, high and
    dry, a sign NORMAL HIGH TIDE with an arrow down to the line. Performance: the tide climbs the face past the red line
    and on toward the sign; a wave slams the wall and white water bursts over the top onto his feet and the gull; he
    throws his arms up, the soaked gull flaps off."""
    s = D.Shot(globals(), "seawall_high_tide_line")
    s.sky("day", sun_az=-50, strength=1.0)
    s.hero(u=0.42, height=0.26, face_v=0.78, cam_h=0.6, yaw=-15)
    c = concrete()
    s.ground("gravel", area=(-30, 30, -0.42, 30), zfn=lambda x, y: 0.0, relief=0.0, name="promenade")
    K.box("seawall face", (0.0, -0.62, -0.9), (60.0, 0.4, 1.8), c, bev=0.03)
    K.box("seawall cap", (0.0, -0.56, -0.03), (60.0, 0.32, 0.08), _mat("cap concrete", "#BDB7AC", rough=0.7), bev=0.02)
    red = _mat("tide red", "#C8281E", rough=0.5)
    K.box("high tide line", (0.0, -0.825, -0.72), (60.0, 0.02, 0.08), red, bev=0.0)
    for k, x in enumerate((-0.05, 2.6)):
        K.board(f"tide sign {k}", ["NORMAL HIGH TIDE"], (x, -0.84, -0.2), 0.0, w=0.62, h=0.13, col="#F4F1E6", ink="#B3261E")
        K.box(f"tide arrow {k}", (x, -0.83, -0.47), (0.03, 0.02, 0.38), red, bev=0.0)
        hd = K.box(f"tide arrow head {k}", (x, -0.83, -0.66), (0.1, 0.02, 0.1), red, bev=0.0); hd.rotation_euler = (0, RAD(45), 0)
    joint = _mat("wall joint", "#7C776E", rough=0.9); streak = _mat("wall streak", "#6E6A60", rough=0.9); rnd3 = random.Random(5)
    for k in range(-18, 19):
        K.box(f"wall joint {k}", (k * 0.6 + 0.3, -0.826, -0.9), (0.025, 0.02, 1.8), joint, bev=0.0)
        for j in range(3):
            h = rnd3.uniform(0.2, 0.9); x = k * 0.6 + rnd3.uniform(-0.25, 0.25)
            K.box(f"wall streak {k} {j}", (x, -0.824, -0.08 - h / 2), (rnd3.uniform(0.03, 0.09), 0.02, h), streak, bev=0.0)
    for sx in (0.95, 1.3):
        K.box(f"wall ladder rail {sx}", (sx, -0.86, -0.75), (0.035, 0.035, 1.5), rail(), bev=0.004)
    for k in range(6):
        K.box(f"wall ladder rung {k}", (1.125, -0.86, -1.35 + 0.25 * k), (0.35, 0.025, 0.025), rail(), bev=0.003)
    K.box("barnacle band", (0.0, -0.825, -1.4), (60.0, 0.02, 0.5), _mat("barnacles", "#5C5A50", rough=0.95), bev=0.0)
    w = sea((-60, 60, -60, -0.82), -1.05, name="seawall sea", wave=1.6)
    s.move(w, [(0.0, (0, 0, 0), None), (0.06, (0, 0, 0), None), (0.5, (0, 0, 0.5), None), (0.62, (0, 0, 0.62), None), (0.7, (0, 0, 0.55), None), (0.8, (0, 0, 0.66), None), (1.0, (0, 0, 0.62), None)], by="water")
    burst(s, (0.5, -0.75, -0.6), 0.7, w=2.2, h=2.6)
    drops(s, (0.4, -0.7, 0.0), 0.71, n=50, speed=3.2, spread=0.8, up=2.4, ground_z=0.0, seed=31)
    over = FX.water(area=(-1.6, 2.2, -0.42, 0.9), z=0.012, col=SEA, wave=0.6, rough=0.08, drift=(0.0, 0.5), name="spill")["water"]
    s.appear(over, 0.73, show=True); s.appear(over, 0.0, show=False)
    for k, (x, y) in enumerate(((-3.0, 4.0), (2.5, 5.0), (-0.5, 9.0))):
        s.real("palm", at=(x, y, 0.0), height=7.0, name=f"promenade palm {k}")
    for k, (x, y) in enumerate(((-6.0, 8.0), (-1.5, 9.5), (3.5, 8.0), (8.0, 9.5))):
        s.real("house", at=(x, y, 0.0), yaw=180, height=6.0, pick=k, name=f"beach house {k}")
    gull = s.real(GULL, at=(0.7, -0.5, 0.0), yaw=-100, name="gull")
    s.move(gull, [(0.0, (0.7, -0.5, 0.0), (0, 0, -100)), (0.71, (0.7, -0.5, 0.0), (0, 0, -100)), (0.74, (0.8, -0.4, 0.25), (0, 0, -60)),
                  (0.84, (1.6, 0.4, 0.9), (0, 0, 40)), (1.0, (2.8, 1.6, 1.6), (0, 0, 50))], by="self")
    sea_pt = Vector((0.3, -0.9, -0.9))
    s.act([(0.02, "look", sea_pt), (0.04, "face", "worried"), (0.36, "look", gull, 0.6), (0.4, "face", "wry", 1.0), (0.5, "look", sea_pt, 0.8),
           (0.69, "face", "alarmed", 0.8), (0.7, "whoa", None, 0.8), (0.74, "look", gull, 0.6), (0.78, "turn", 15, 1.6), (0.9, "look", "lens", 0.8), (0.92, "face", "wry")])
    s.touch = ("seawall face:seawall sea", "seawall face:promenade", "wall joint:seawall face", "wall joint:seawall sea", "wall joint:high tide line", "wall joint:barnacle band", "wall joint:tide sign", "wall joint:tide arrow", "wall streak:seawall face", "wall streak:wall joint", "wall streak:tide sign", "wall streak:tide arrow", "wall streak:high tide line", "wall streak:wall streak", "wall ladder:seawall face", "wall ladder:seawall sea", "wall ladder:wall ladder", "wall ladder:high tide line", "wall ladder:barnacle band", "wall ladder:wall joint", "wall ladder:wall streak", "wall ladder:seawall cap", "tide sign:wall ladder", "dust:wall ladder", "seawall cap:seawall face", "seawall cap:promenade", "high tide line:seawall face", "high tide line:seawall sea", "barnacle band:seawall face", "barnacle band:seawall sea",
               "tide sign:seawall face", "tide sign:tide sign", "tide arrow:seawall face", "tide arrow:high tide line", "tide arrow:seawall sea", "tide arrow head:tide arrow", "tide arrow head:high tide line", "tide arrow head:seawall face", "tide arrow head:seawall sea", "tide arrow:tide sign",
               "promenade palm:promenade", "beach house:promenade", "beach house:beach house", "gull:promenade", "gull:seawall cap", "gull:spill", "spill:promenade", "spill:seawall cap", "spill:gull",
               "sea spray:seawall sea", "sea spray:seawall face", "sea spray:sea spray", "sea spray:seawall cap", "sea spray:promenade", "sea spray:spill", "dust:seawall face", "dust:seawall cap", "dust:seawall sea", "dust:promenade", "dust:gull", "seawall sea:promenade")
    s.happens("the tide climbs the seawall's face past the red NORMAL HIGH TIDE line toward the sign; a wave slams the wall and white water bursts over the top onto his feet and the gull, which flaps off",
              [w, gull], 0.06, 0.86, moves=[w, gull])
    s.rack(0.12, 0.3, sea_pt, back=(0.52, 0.62))
    return s.done()


def shot4():
    """FEELING: the proof. TECHNIQUE: CLOSE (about 0.45) on a piling under the pier in green shade; a crane up the
    tall tide gauge. Blocking: Data knee-deep in calm water at the pile's foot at frame left; the gauge on the pile at
    frame right with a black 1880 line and a red NOW line a hand-span above it, a +9 IN bracket between them, both well
    above the water, a yellow rule pinned across the gap. Performance: he turns to the gauge, takes it in, and shrugs to us."""
    s = D.Shot(globals(), "under_pier_piling_marks")
    s.sky("day", sun_az=-35, strength=1.0)
    s.hero(u=0.5, height=0.45, face_v=0.56, cam_h=0.4, yaw=15)
    c = FX.ph_mat("weathered_planks", scale=1.6, tint="#E2D3BC", name="timber pile", bump=2.5)
    s.ground("shore", area=(-12, 12, -6, 6), zfn=lambda x, y: 0.03 * FX.fbm(x * 0.8, y * 0.8, 6), relief=0.05, name="pile rocks")
    pile = K.cyl("big pile", (0.62, 0.5, 1.6), 0.22, 3.2, c, v=28)
    bd = Vector((-0.45, -0.89, 0.0)).normalized(); yaw = math.atan2(bd.x, -bd.y)    # the gauge faces the lens
    bc = Vector((0.62, 0.5, 0.0)) + bd * 0.235
    rt = Vector((math.cos(yaw), math.sin(yaw), 0.0))                                 # the board's own right, as we see it
    gb = K.box("tide board", (bc.x, bc.y, 0.9), (0.42, 0.02, 1.3), _mat("tide board white", "#F4F2EA", rough=0.55), bev=0.004); gb.rotation_euler = (0, 0, yaw)
    ink = _mat("tide ink", "#101010", rough=0.6); red = _mat("new line red", "#C3352B", rough=0.5)
    fr = bc + bd * 0.013
    for k in range(25):
        z = 0.3 + 0.05 * k; tw = 0.07 if k % 2 == 0 else 0.04
        q = fr + rt * (0.21 - tw * 0.3)
        o = K.box(f"tide tick {k}", (q.x, q.y, z), (tw * 0.6, 0.004, 0.007), ink, bev=0.0); o.rotation_euler = (0, 0, yaw)
        q2 = fr - rt * (0.21 - tw * 0.3)
        o = K.box(f"tide tick left {k}", (q2.x, q2.y, z), (tw * 0.6, 0.004, 0.007), ink, bev=0.0); o.rotation_euler = (0, 0, yaw)
    stain = _mat("board stain", "#8E8A7A", rough=0.8); grime = _mat("board grime", "#3E4A3A", rough=0.9)
    gq = fr + bd * 0.001
    o = K.box("board grime", (gq.x, gq.y, 0.3), (0.42, 0.004, 0.16), grime, bev=0.0); o.rotation_euler = (0, 0, yaw)
    rnd4 = random.Random(4)
    for k in range(7):
        h = rnd4.uniform(0.15, 0.45); q3 = gq + rt * rnd4.uniform(-0.17, 0.17)
        o = K.box(f"board stain {k}", (q3.x, q3.y, 1.5 - h / 2), (rnd4.uniform(0.01, 0.03), 0.004, h), stain, bev=0.0); o.rotation_euler = (0, 0, yaw)
    for nm, z, m in (("1880 line", 0.72, ink), ("now line", 1.0, red)):
        o = K.box(nm, (fr.x, fr.y, z), (0.42, 0.006, 0.025), m, bev=0.0); o.rotation_euler = (0, 0, yaw)
    br = fr + rt * 0.12
    o = K.box("gap bracket", (br.x, br.y, 0.86), (0.012, 0.006, 0.28), red, bev=0.0); o.rotation_euler = (0, 0, yaw)
    for word, z, m, sz, dx in (("1880", 0.76, ink, 0.07, -0.17), ("NOW", 1.04, red, 0.08, -0.17), ("+9 IN", 0.83, red, 0.06, -0.02), ("NOAA", 1.4, ink, 0.06, -0.12)):
        q = fr + bd * 0.002 + rt * dx
        K.text(f"tide word {word}", word, (q.x, q.y, z), sz, (RAD(90), 0, yaw), m, extrude=0.002)
    mus = _mat("mussels", "#1E2228", rough=0.35); rnd2 = random.Random(11)
    for k in range(60):                                     # mussels crusted on the pile at the water
        an = RAD(rnd2.uniform(-150, 40)); z = rnd2.uniform(0.1, 0.24)
        FX.block(f"mussel {k}", (0.62 + 0.225 * math.cos(an), 0.5 + 0.225 * math.sin(an), z), rnd2.uniform(0.018, 0.035), mus, rnd2)
    for j in range(2):
        for k in range(-4, 6):
            if (j, k) != (0, 0): K.cyl(f"under pile {j} {k}", (k * 2.2 + 0.62 + (j % 2) * 1.1, 0.5 + j * 2.6, 1.6), 0.2, 3.2, c, v=24)
    s.ground("grass", area=(-160, 160, 60, 170), zfn=lambda x, y: -1.0 + min(1.0, max(0.0, (y - 62) / 30)) * (6.0 + 18.0 * FX.fbm(x * 0.012, y * 0.02, 5)), step=2.0, relief=0.0, tint="#8A9472", name="far hills")
    K.box("deck overhead", (0.0, 2.4, 3.3), (30.0, 5.4, 0.3), deck_mat(), bev=0.02)
    ld = bpy.data.lights.new("water bounce", 'AREA'); ld.energy = 140.0; ld.size = 6.0; ld.color = (0.75, 0.9, 0.9)
    lo = bpy.data.objects.new("water bounce", ld); bpy.context.collection.objects.link(lo); lo.location = (0.0, -0.5, 0.3); lo.rotation_euler = (RAD(180), 0, 0); ld.energy = 400.0
    wood = FX.ph_mat("weathered_planks", scale=0.8, name="pier timber", bump=1.6)
    for k in range(-12, 13):
        K.box(f"deck joist {k}", (k * 1.1 + 0.5, 2.4, 3.07), (0.16, 5.4, 0.18), wood, bev=0.01)
    for j in range(3):
        K.box(f"pile cap {j}", (0.0, 0.5 + j * 2.6, 3.08), (30.0, 0.3, 0.2), concrete(), bev=0.02)
    w = sea((-40, 40, -8, 60), 0.15, name="pile sea", wave=0.5)
    rq = fr + bd * 0.006 + rt * 0.06                          # a yellow folding rule pinned across the gap, 1880 to NOW
    ruler = K.box("ruler", (rq.x, rq.y, 0.86), (0.035, 0.006, 0.3), _mat("ruler yellow", "#E8C21E", rough=0.4), bev=0.002); ruler.rotation_euler = (0, 0, yaw)
    s.act([(0.02, "turn", 40, 1.8)])                         # he turns square to the gauge
    s.act([(0.02, "look", Vector((0.5, 0.3, 0.86)), 0.6), (0.04, "face", "worried"), (0.55, "look", Vector((0.5, 0.3, 0.72)), 0.8), (0.7, "face", "sad", 0.9), (0.84, "look", "lens", 0.9), (0.88, "shrug", None, 0.8)])
    s.touch = ("big pile:pile rocks", "big pile:pile sea", "tide board:big pile", "tide tick:tide board", "board grime:tide board", "board stain:tide board", "board stain:tide tick", "board stain:tide word", "board stain:board stain", "board grime:pile sea", "board grime:tide tick", "board grime:mussel", "tide word:tide board", "1880 line:tide board", "now line:tide board", "gap bracket:tide board", "tide word:gap bracket", "tide word:1880 line", "tide word:now line", "gap bracket:1880 line", "gap bracket:now line", "tide tick:1880 line", "tide tick:now line", "tide tick:gap bracket",
               "tide board:mussel", "tide board:pile sea", "mussel:big pile", "mussel:mussel", "mussel:pile sea", "under pile:pile sea", "under pile:pile rocks", "far hills:pile sea", "under pile:far hills", "pile rocks:pile sea",
               "deck overhead:under pile", "deck joist:deck overhead", "deck joist:pile cap", "pile cap:deck joist", "pile cap:under pile", "pile cap:big pile", "pile cap:deck overhead", "deck joist:deck joist", "deck overhead:big pile", "ruler:tide board", "ruler:big pile", "ruler:pile sea")
    s.happens("under the pier, on a tall tide gauge on a pile, the red NOW line sits a hand-span above the black 1880 line, +9 IN and a yellow rule between them; he turns to it, takes it in, and shrugs to us",
              [ruler], 0.05, 0.6)
    s.crane(0.1, 1.0, 0.3, look=Vector((0.5, 0.3, 0.85)))
    return s.done()


def shot5():
    """FEELING: the choice. TECHNIQUE: MEDIUM (about 0.26) low on the beach beside a low wooden pier; a slow orbit.
    Blocking: Data on the sand at frame left between two signs he has planted, REBUILD with a hammer on it and a white
    LET IT GO flag; the pier running across the frame, its planks now right at the water. Performance: waves roll in and
    slam straight into the planks, white water bursting up through them, one plank kicked loose; he looks from one sign
    to the other, then to us."""
    s = D.Shot(globals(), "wooden_dock_golden_hour")
    s.sky("day", sun_az=-30, strength=1.0)
    s.hero(u=0.38, height=0.26, face_v=0.5, cam_h=0.55, yaw=30)
    beach = lambda x, y: 0.12 - 0.45 * max(0.0, x - 0.8) - 0.35 * max(0.0, y - 1.2) - 0.3 * max(0.0, -y - 0.35) + 0.02 * math.sin(y)
    s.ground("sand", area=(-30, 30, -6, 30), zfn=beach, relief=0.02, name="dock beach")
    w = sea((-60, 90, -60, 90), 0.0, name="dock sea", wave=1.6)
    s.move(w, [(0.0, (0, 0, 0), None), (0.28, (0, 0, 0.06), None), (0.4, (0, 0, -0.04), None), (0.68, (0, 0, 0.08), None), (1.0, (0, 0, 0.02), None)], by="water")
    wood = FX.ph_mat("weathered_planks", scale=0.9, name="dock timber", bump=1.6); pl = planks()
    DZ = 0.16; Y = 1.5
    for k in range(44):
        K.box(f"dock plank {k}", (0.6 + 0.2 * k, Y, DZ - 0.02), (0.17, 1.1, 0.04), pl, bev=0.004)
    for k in range(10):
        x = 0.6 + 1.0 * k
        for sy in (-1, 1):
            K.cyl(f"dock pile {k} {sy}", (x, Y + sy * 0.5, DZ - 0.9), 0.07, 1.8, wood, v=16)
        K.box(f"dock beam {k}", (x, Y, DZ - 0.1), (0.12, 1.2, 0.12), wood, bev=0.01)
    K.box("dock rail", (5.0, Y - 0.56, DZ + 0.42), (9.0, 0.05, 0.05), wood, bev=0.008)
    for k in range(10):
        K.box(f"dock rail post {k}", (0.6 + 1.0 * k, Y - 0.56, DZ + 0.2), (0.05, 0.05, 0.44), wood, bev=0.006)
    loose = bpy.data.objects["dock plank 12"]
    p0 = Vector(loose.location)
    s.move(loose, [(0.0, tuple(p0), (0, 0, 0)), (0.66, tuple(p0), (0, 0, 0)), (0.7, tuple(p0 + Vector((0.0, -0.1, 0.6))), (30, 10, 8)),
                   (0.82, tuple(p0 + Vector((0.2, -0.7, 0.2))), (70, 18, 20)), (1.0, tuple(p0 + Vector((0.3, -0.9, 0.02))), (88, 20, 24))], by="water")
    breaker(s, "breaker one", 10.0, 0.0, 16.0, Y + 0.4, 0.06, 0.28, h0=0.25, h1=0.55, cross=4.6)
    breaker(s, "breaker two", 10.0, 0.0, 18.0, Y + 0.4, 0.44, 0.67, h0=0.25, h1=0.65, cross=4.6)
    burst(s, (3.4, Y, 0.0), 0.28, w=2.4, h=1.8); burst(s, (p0.x, Y, 0.0), 0.67, w=2.6, h=2.2)
    drops(s, (p0.x, Y, DZ), 0.68, n=50, speed=4.0, spread=1.0, up=2.6, ground_z=0.0, seed=51)
    post = _mat("sign post", "#6B5640", rough=0.8)
    zl = beach(-0.3, 0.35); zr = beach(0.55, 0.45)
    K.box("rebuild post", (-0.3, 0.35, zl + 0.3), (0.04, 0.04, 0.6), post, bev=0.004)
    K.board("rebuild sign", ["REBUILD"], (-0.3, 0.33, zl + 0.62), RAD(-15), w=0.5, h=0.16, col="#C9A16A", ink="#1A1A1A")
    hm = _E("hammer", loc=(-0.3, 0.3, zl + 0.36))
    K.box("hammer handle", (-0.3, 0.3, zl + 0.36), (0.022, 0.022, 0.26), _mat("hammer wood", "#A97C50", rough=0.6), bev=0.004, parent=hm)
    K.box("hammer head", (-0.3, 0.3, zl + 0.5), (0.11, 0.035, 0.035), _mat("hammer steel", "#6F7477", rough=0.35, metal=0.9), bev=0.004, parent=hm)
    hm.rotation_euler = (0, RAD(12), RAD(-15))
    K.cyl("flag pole", (0.55, 0.45, zr + 0.42), 0.012, 0.84, post, v=10)
    K.board("let it go flag", ["LET IT GO"], (0.72, 0.45, zr + 0.72), RAD(10), w=0.36, h=0.22, col="#FAFAF6", ink="#1A1A1A", th=0.008)
    fh = lambda x, y: -1.0 + min(1.0, max(0.0, (y - 24) / 14)) * (5.0 + 14.0 * FX.fbm(x * 0.02, y * 0.03, 5))
    s.ground("grass", area=(-160, 160, 22, 170), zfn=fh, step=2.0, relief=0.0, tint="#8A9472", name="far hills")
    pier("pacifica pier", 2.4, 2.6, 60.0, 2.6, w=2.6, seabed=-1.4)
    for k, (x, y) in enumerate(((-0.9, 1.3), (-1.8, 2.6))):
        s.real("palm", at=(x, y, beach(x, y)), height=5.0, name=f"beach palm {k}")
    for k, (x, y, z) in enumerate(((-9.0, 30.0, 2.5), (-5.5, 29.0, 1.8), (-2.0, 31.0, 3.0), (-12.5, 32.0, 3.5))):
        s.real("house", at=(x, y, z), yaw=170, height=5.0, pick=k, name=f"hill house {k}")
    s.shake(0.68, amp=0.012, dur=0.4)
    s.act([(0.02, "look", Vector((3.4, Y, 0.2))), (0.04, "face", "worried"), (0.29, "face", "alarmed", 0.8), (0.66, "look", loose, 0.8), (0.69, "face", "surprised", 1.0),
           (0.76, "turn", -10, 1.8), (0.8, "look", Vector((-0.3, 0.33, 0.62)), 0.6), (0.88, "look", Vector((0.72, 0.45, 0.7)), 0.5), (0.94, "look", "lens", 1.0), (0.95, "face", "determined")])
    s.touch = ("dock plank:dock beam", "dock plank:dock plank", "dock beam:dock pile", "dock pile:dock sea", "dock pile:dock beach", "dock rail post:dock plank", "dock rail post:dock rail", "dock rail post:dock beam",
               "dock plank:dock beach", "dock beam:dock beach", "dock beach:dock sea", "far hills:dock sea", "dock sea:dock plank", "dock sea:dock beam", "dock sea:dock rail post", "dock sea:dock rail", "sea spray:dock sea", "sea spray:dock plank", "sea spray:sea spray", "sea spray:dock beam",
               "sea spray:dock rail", "sea spray:dock pile", "pacifica pier:dock sea", "pacifica pier:pacifica pier", "pacifica pier:dock beach", "breaker:dock pile", "breaker:dock sea", "breaker:dock beach", "breaker:dock beam", "breaker:dock plank", "breaker:breaker", "breaker:pacifica pier", "breaker:dock rail",
               "dust:dock plank", "dust:dock beam", "dust:dock sea", "dust:breaker", "dock plank 12:dock rail post", "dock plank 12:dock rail",
               "hill house:far hills", "beach palm:dock beach", "beach palm:beach palm", "dock sea:beach palm", "beach palm:dock sea", "hill house:hill house", "rebuild post:dock beach", "rebuild sign:rebuild post", "hammer:rebuild post", "hammer:rebuild sign", "hammer:dock beach", "flag pole:dock beach", "let it go flag:flag pole")
    s.happens("waves roll in and slam straight into the low pier's planks, white water bursting up through them and kicking one plank loose",
              [loose], 0.06, 0.84, moves=[loose])
    s.orbit(0.05, 1.0, 16)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
