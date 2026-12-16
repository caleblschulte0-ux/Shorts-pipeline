"""Beach houses in North Carolina keep falling into the ocean (AP via CBS News, August 2025: at least eleven Rodanthe
houses toppled into the surf in five years, per the National Park Service; NPS: parts of Rodanthe Beach retreated over
200 feet in two decades; barrier islands creep toward the mainland). Five built places on the Outer Banks, a planned
size and move each, and Data does the work in every one: under a stilt house in the surf, where he props it with a
plank and a wave takes it anyway, leaving him holding the plank (medium, push); the beach row, where he cranks a
storm siren as the next house in the row topples and its rooftop gull flaps off (wide, crane); build day on wide dry
sand, where he drives the last piling with a mallet (medium-wide, dolly); the beach today, where he pulls a tape from
the old dune stake to the water's edge as the sea eats the sand at his feet (close, rack); a storm swell under the
next house, where he stacks sandbags and the swell knocks them off and floats away its FOR SALE sign (medium, orbit)."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
GULL = "dd79fddb754f47caa3145e7d184e3e58"         # a standing western gull (Sketchfab, CC-BY)
TAPE = "39fc86a30e4745d080bbf69bcdc00cb2"         # a tape measure (Sketchfab, CC-BY)
SEA = "#4A6566"                                   # the grey-green Atlantic off the Outer Banks
FOAM = "#EEF3F2"
WALLS = ("#9FB7C4", "#D8CDB4", "#A9B89A", "#C9A98E", "#B9C2C8")
ROOFS = ("#4E5559", "#6B5D52", "#3E4A52")


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def timber(): return FX.ph_mat("weathered_planks", scale=0.9, tint="#B9AC98", name="piling timber", bump=1.6)


def sea(area, z, name="atlantic", wave=1.1):
    return FX.water(area=area, z=z, col=SEA, wave=wave, rough=0.12, drift=(0.0, -0.5), name=name)["water"]


def foam_sea():
    """the sea's own water, white foam toward a wave's crest"""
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
    """a wave you can see coming: a long foaming ridge rolling along -y (axis "y") or -x (axis "x") from a0 to a1,
    growing from h0 to h1 metres, slumping where it hits"""
    def prof(x, y):
        f = math.exp(-(y / 0.6) ** 2) if y < 0 else math.exp(-(y / 1.7) ** 2)
        e = max(0.0, min(1.0, (x + length / 2) / 2.0, (length / 2 - x) / 2.0)); e = e * e * (3 - 2 * e)
        return f * e - 0.05
    o = FX.grid(name, -length / 2, length / 2, -2.5, 5.0, prof, foam_sea(), step=0.12)
    if axis == "y":
        at = lambda a: (cross, a, z); rot = (0, 0, 0)
    else:
        at = lambda a: (a, cross, z); rot = (0, 0, -90)
    s.move(o, [(0.0, at(a0), rot), (t0, at(a0), rot), (t1, at(a1), rot), (1.0, at(a1), rot)], by="water")
    for t, h in ((0.0, 0.01), (max(0.0, t0 - 0.01), 0.01), (t0 + 0.03, h0), (t1, h1), (min(1.0, t1 + 0.07), 0.01), (1.0, 0.01)):
        o.scale = (1.0, 1.0, h); o.keyframe_insert("scale", frame=D._F(s.T(t)))
    return o


def burst(s, p, t, w=2.0, h=2.6):
    return s.dust(Vector(p), t, w=w, h=h, dur=1.5, col=(0.95, 0.97, 0.97), dens=3.0)


def drops(s, p, t, n=40, speed=4.5, spread=1.0, up=3.0, ground_z=0.0, seed=0):
    s.debris(Vector(p), n, t, _mat("sea spray", FOAM, rough=0.15), speed=speed, size=(0.018, 0.04), seed=seed, spread=spread, up=up, ground_z=ground_z)


def stilt_house(name, x, y, z0=1.5, w=3.6, d=3.0, seed=0, storeys=2, pivot=(0.0, 0.5), sand=-0.9, wall=None, roof=None, yaw=0.0):
    """an Outer Banks beach house: a painted, sided house on a grid of tall timber pilings, a deck on stilts round it.
    Its root (returned) sits on the ground at the PIVOT, a point on its footprint given as shares (-0.5..0.5) of w
    and d (default: the middle of its seaward, +y, edge), so a story can tip the whole house over that edge.
    Returns (root, pilings)."""
    rnd = random.Random(seed)
    px, py = x + pivot[0] * w, y + pivot[1] * d
    root = _E(name, loc=(px, py, 0.0))
    tm = timber(); dm = FX.ph_mat("weathered_planks", scale=0.6, tint="#CFC3AE", name="deck boards", bump=1.6)
    pil = []
    for i in range(4):
        for j in range(3):
            cx = x - w / 2 + 0.2 + i * (w - 0.4) / 3; cy = y - d / 2 + 0.2 + j * (d - 0.4) / 2
            o = K.cyl(f"{name} piling", (cx, cy, (z0 + sand) / 2), 0.11, z0 - sand, tm, v=14, parent=root); pil.append(o)
    K.box(f"{name} floor beam", (x, y - d / 2, z0 - 0.08), (w + 0.2, 0.22, 0.2), tm, bev=0.01, parent=root)
    K.box(f"{name} deck", (x, y - d / 2 - 0.55, z0 + 0.02), (w + 0.2, 1.1, 0.06), dm, bev=0.005, parent=root)
    for k in range(7):
        K.cyl(f"{name} rail post", (x - w / 2 - 0.05 + k * (w + 0.1) / 6, y - d / 2 - 1.08, z0 + 0.3), 0.025, 0.56, tm, v=8, parent=root)
    K.box(f"{name} deck rail", (x, y - d / 2 - 1.08, z0 + 0.58), (w + 0.2, 0.06, 0.05), tm, bev=0.005, parent=root)
    h = FX.house(name=f"{name} house", loc=(0, 0, 0), yaw=0.0, w=w, d=d, h=1.3, storeys=storeys, base=0.05,
                 wall=wall or WALLS[rnd.randrange(len(WALLS))], roof=roof or ROOFS[rnd.randrange(len(ROOFS))], seed=seed, weather=0.4)
    hr = h["root"]; hr.parent = root; hr.location = (x - px, y - py, z0)
    root.rotation_euler = (0, 0, RAD(yaw))
    return root, pil


def tip(s, root, t0, t1, ang=-78.0, drop=1.2, wob=0.06, axis=0, spin=8.0):
    """the house goes: it shudders at t0, leans out over its seaward edge, then falls into the surf by t1"""
    p0 = Vector(root.location); r0 = list(root.rotation_euler)
    def R(a, sp=0.0):
        r = [math.degrees(v) for v in r0]; r[axis] += a; r[2] += sp; return tuple(r)
    tm = t0 + 0.35 * (t1 - t0)
    s.move(root, [(0.0, tuple(p0), R(0)), (t0, tuple(p0), R(0)), (t0 + 0.03, tuple(p0), R(ang * 0.04)), (t0 + 0.06, tuple(p0), R(ang * 0.01)),
                  (tm, tuple(p0 - Vector((0, 0, drop * 0.2))), R(ang * 0.25, spin * 0.3)), (t1, tuple(p0 - Vector((0, 0, drop))), R(ang, spin)),
                  (min(1.0, t1 + 0.05), tuple(p0 - Vector((0, 0, drop * 1.04))), R(ang * 0.97, spin)), (1.0, tuple(p0 - Vector((0, 0, drop * 1.04))), R(ang * 0.97, spin))], by="water")


def beach(shore=2.0, slope=0.12):
    """dry sand flat to the shore line, then sloping under the sea"""
    return lambda x, y: (0.02 * math.sin(x * 0.7) * math.cos(y * 0.5)) - slope * max(0.0, y - shore)


def dunes(s, y0=-12.0, seed=0):
    """sea oats on low dunes behind, toward the island's sound side"""
    s.ground("sand", area=(-60, 60, y0 - 30, y0 + 1), zfn=lambda x, y: max(0.0, 1.4 * FX.fbm(x * 0.12, y * 0.12, seed) + 0.6) * min(1.0, (y0 + 1 - y) / 4.0), step=0.6, relief=0.0, tint="#E6D6B4", name="dunes")


def shot1():
    """FEELING: danger. TECHNIQUE: MEDIUM (Data about 0.3), a push in. Blocking: Data on the wet sand right under the
    land-side edge of a beach house on stilts; the surf already round its seaward pilings. Performance: he braces a long
    plank up under the house's floor beam to hold it up; a big wave rolls in and smashes the pilings; the house shudders,
    leans out to sea and topples into the surf away from him; he is left holding his plank up under nothing."""
    s = D.Shot(globals(), "rodanthe_stilt_house_surf")
    s.sky("overcast", sun_az=-40, strength=0.9)
    s.hero(u=0.34, height=0.3, face_v=0.45, cam_h=0.6, yaw=20)
    zf = beach(shore=1.4, slope=0.14)
    s.ground("sand", area=(-40, 40, -10, 40), zfn=zf, relief=0.02, tint="#D9C8A6", name="rodanthe beach")
    dunes(s, y0=-9.0, seed=2)
    w = sea((-80, 80, 1.2, 120), -0.25, wave=1.4)
    s.move(w, [(0.0, (0, 0, 0), None), (0.25, (0, 0, 0.12), None), (0.4, (0, 0, 0.02), None), (1.0, (0, 0, 0.1), None)], by="water")
    hx, hy = 1.6, 4.4
    root, pil = stilt_house("beach house", hx, hy, z0=1.45, w=3.4, d=2.8, seed=3, wall="#9FB7C4")
    t0, t1 = 0.4, 0.78
    tip(s, root, t0, t1, ang=-80.0, drop=1.3)
    for k, (x, y) in enumerate(((-7.0, 5.5), (8.5, 6.0))):              # the rest of the row, further along
        stilt_house(f"row house {k}", x, y, z0=1.5, w=3.4, d=3.0, seed=11 + k)
    breaker(s, "breaker one", 16.0, -0.25, 18.0, 3.4, 0.02, 0.26, h0=0.4, h1=1.3, cross=0.5)
    breaker(s, "breaker two", 16.0, -0.25, 20.0, 3.0, 0.2, t0, h0=0.5, h1=1.7, cross=0.5)
    burst(s, (hx, hy + 1.3, 0.3), 0.26, w=3.0, h=2.4)
    burst(s, (hx, hy + 1.0, 0.4), t0, w=3.6, h=3.0)
    drops(s, (hx, hy + 1.2, 0.8), t0 + 0.01, n=60, speed=5.0, spread=1.6, up=3.0, ground_z=-0.2, seed=3)
    drops(s, (hx, hy + 2.6, 0.2), t1 - 0.02, n=70, speed=5.0, spread=2.0, up=3.2, ground_z=-0.2, seed=4)
    s.shake(t0, amp=0.02, dur=0.4); s.shake(t1 - 0.02, amp=0.035, dur=0.6)
    # his rope: tied to the house's deck rail, its end in his right hand; he leans back on it to hold the house
    post = bpy.data.objects.get("beach house deck rail")
    knot = _E("rope knot", parent=None, loc=(hx - 0.6, hy - 1.4 - 1.08, 1.45 + 0.5))
    mw = knot.matrix_world.copy(); knot.parent = root; knot.matrix_parent_inverse = root.matrix_basis.inverted()
    grip = _E("rope end")
    s.act([(0.02, "turn", -8, 1.0)])                     # he turns to haul on the rope first; his hands are placed on the turned body
    a00 = s.hand_point("R", (0.45, 0.7, 0.05), 0.0)
    ay = s.hand_point("R", (0.45, 0.85, 0.2), 0.3); a0 = s.hand_point("R", (0.45, 0.7, 0.05), 0.3); a1 = s.hand_point("R", (0.15, 0.8, -0.05), 0.3)
    s.handle(grip, [(0.0, a00), (0.28, a0), (0.33, a1), (0.37, a0), (t0, a1), (t0 + 0.1, ay), (1.0, ay)],
             side="R", back=None, both=False, under=0.0, lead=0.3)
    s.tether("rope", grip, knot, r=0.016, sag=0.2, n=14, m=_mat("rope hemp", "#C9B48A", rough=0.9))
    head = Vector(knot.matrix_world.translation)
    s.act([(0.02, "look", head, 0.8), (0.04, "face", "determined"), (0.26, "face", "worried", 0.6), (t0 + 0.02, "look", root, 0.8), (t0 + 0.04, "face", "alarmed"),
           (0.84, "look", "lens", 0.9), (0.88, "face", "wry")])
    s.touch = ("rope:beach house", "rope:rodanthe beach", "rope:atlantic", "rope:breaker", "beach house piling:rodanthe beach", "beach house piling:atlantic", "row house:rodanthe beach", "row house:atlantic",
               "row house piling:row house piling", "beach house piling:beach house piling", "beach house house:beach house deck", "beach house deck:beach house piling",
               "beach house floor beam:beach house piling", "beach house rail post:beach house deck", "beach house deck rail:beach house rail post", "beach house house:beach house piling",
               "beach house house:beach house floor beam", "row house house:row house deck", "row house deck:row house piling", "row house floor beam:row house piling",
               "row house rail post:row house deck", "row house deck rail:row house rail post", "row house house:row house piling", "row house house:row house floor beam",
               "breaker:atlantic", "breaker:beach house", "breaker:rodanthe beach", "breaker:row house", "breaker:breaker", "beach house:atlantic", "beach house:rodanthe beach",
               "sea spray:atlantic", "sea spray:beach house", "sea spray:rodanthe beach", "sea spray:sea spray", "dust:beach house", "dust:atlantic", "dunes:rodanthe beach",
               "beach house:breaker", "beach house:sea spray", "beach house:dust", "atlantic:rodanthe beach")
    s.happens("he hauls on a rope tied to a beach house on stilts to hold it; a big wave smashes its pilings and the whole house leans out and topples into the surf, dragging his rope after it",
              [root, grip], 0.02, t1, moves=[root, grip])
    s.push(0.08, 0.95, Vector((hx * 0.6, hy * 0.7, 1.4)), k=0.06)
    return s.done()


def shot2():
    """FEELING: dread (the cold open). TECHNIQUE: WIDE (about 0.15), a crane up. Blocking: the Rodanthe beach row
    receding down the shore at frame right, the sea beyond; gaps in the row where only snapped pilings stand in the
    surf; Data on the sand at frame left with a storm siren on a post at his hand. Performance: he cranks the siren as
    a wave surges through the row; the next house leans and falls into the surf, the gull on its roof flapping off."""
    s = D.Shot(globals(), "outer_banks_beach_row")
    s.sky("overcast", sun_az=60, strength=0.85)
    s.hero(u=0.3, height=0.15, face_v=0.32, cam_h=1.4, yaw=15)
    zf = lambda x, y: (0.02 * math.sin(x * 0.7)) - 0.12 * max(0.0, x - 3.2)
    s.ground("sand", area=(-30, 60, -10, 90), zfn=zf, relief=0.02, tint="#D9C8A6", name="rodanthe beach")
    w = sea((3.0, 120, -40, 140), -0.22, wave=1.3)
    s.move(w, [(0.0, (0, 0, 0), None), (0.3, (0, 0, 0.12), None), (0.5, (0, 0, 0.03), None), (1.0, (0, 0, 0.1), None)], by="water")
    s.ground("sand", area=(-80, -6, -20, 120), zfn=lambda x, y: max(0.0, 1.6 * FX.fbm(x * 0.1, y * 0.1, 7) + 0.5) * min(1.0, (-6 - x) / 5.0), step=0.7, relief=0.0, tint="#E6D6B4", name="dunes")
    rnd = random.Random(21); houses = []; fall = None
    ys = [6.0, 11.0, 16.0, 21.0, 26.0, 31.0, 36.0, 41.0, 46.0, 51.0, 56.0]
    gone = {1, 3, 4, 7}
    for k, y in enumerate(ys):
        x = 4.0 + 0.15 * (k % 3)
        if k in gone:                                         # only snapped pilings left in the surf
            tm = timber()
            for i in range(4):
                for j in range(2):
                    hgt = rnd.uniform(0.3, 1.1)
                    o = K.cyl(f"snapped piling", (x - 1.4 + i * 0.95, y - 1.0 + j * 2.0, -0.6 + hgt / 2), 0.1, 0.6 + hgt, tm, v=12)
                    o.rotation_euler = (rnd.uniform(-0.2, 0.2), rnd.uniform(-0.25, 0.25), 0)
            continue
        r, _ = stilt_house(f"row house {k}", x, y, z0=1.5, w=3.4, d=3.0, seed=30 + k, pivot=(0.5, 0.0))
        houses.append(r)
        if k == 2: fall = r
    t0, t1 = 0.34, 0.72
    tip(s, fall, t0, t1, ang=-80.0, drop=1.3, axis=1)
    breaker(s, "breaker one", 30.0, -0.22, 26.0, 5.6, 0.1, t0, h0=0.5, h1=1.6, axis="x", cross=20.0)
    burst(s, (5.5, 16.0, 0.3), t0, w=3.6, h=3.0)
    drops(s, (6.0, 16.0, 0.6), t1 - 0.02, n=70, speed=5.0, spread=2.0, up=3.2, ground_z=-0.2, seed=5)
    gull = s.real(GULL, at=(4.0, 16.0, 1.5 + 2.6 + 0.9), yaw=-60, height=0.42, name="roof gull")
    gp = Vector(gull.location)
    s.move(gull, [(0.0, tuple(gp), (0, 0, -60)), (t0 + 0.02, tuple(gp), (0, 0, -60)), (t0 + 0.12, tuple(gp + Vector((-1.5, -1.0, 1.4))), (0, -20, -90)),
                  (t0 + 0.3, tuple(gp + Vector((-5.0, -2.0, 3.5))), (0, -15, -110)), (1.0, tuple(gp + Vector((-16.0, -4.0, 7.0))), (0, -10, -120))], ease=False, by="self")
    s.shake(t1 - 0.02, amp=0.025, dur=0.5)
    # the storm siren on its post, its crank at his right hand; he winds it round
    hub = s.hand_point("R", (0.55, 0.85, 0.0), 0.0) + Vector((0.0, 0.0, 0.0))
    post = K.cyl("siren post", (hub.x + 0.12, hub.y + 0.05, hub.z / 2), 0.03, hub.z + 0.25, _mat("siren steel", "#6E7478", rough=0.4, metal=0.8), v=12)
    sr = _E("storm siren", loc=(hub.x + 0.12, hub.y + 0.05, hub.z + 0.32))
    K.cyl("storm siren horn", (hub.x + 0.12, hub.y + 0.05, hub.z + 0.32), 0.09, 0.2, _mat("siren red", "#B8322A", rough=0.4), rot=(0, RAD(90), 0), v=24, parent=sr)
    K.cyl("storm siren bell", (hub.x + 0.25, hub.y + 0.05, hub.z + 0.32), 0.13, 0.08, _mat("siren steel", "#6E7478", rough=0.4, metal=0.8), rot=(0, RAD(90), 0), v=24, parent=sr)
    K.cyl("storm siren mouth", (hub.x + 0.29, hub.y + 0.05, hub.z + 0.32), 0.1, 0.01, _mat("siren mouth", "#151517", rough=0.6), rot=(0, RAD(90), 0), v=24, parent=sr)
    crank = _E("siren crank")
    K.cyl("siren crank knob", (0, 0, 0), 0.018, 0.05, _mat("crank black", "#1E1E20", rough=0.4), v=10, parent=crank)
    keys = []; n = 16
    for k in range(n + 1):
        t = 0.06 + 0.56 * k / n; a = 2 * math.pi * 2.0 * k / n
        keys.append((t, Vector((hub.x, hub.y + 0.07 * math.cos(a), hub.z + 0.07 * math.sin(a)))))
    s.handle(crank, [(0.0, keys[0][1])] + keys, side="R", back=0.5, both=False, under=0.0, lead=0.3)
    s.act([(0.02, "look", fall, 0.9), (0.04, "face", "worried"), (t0 + 0.04, "face", "alarmed"), (0.7, "turn", 45, 0.9), (0.8, "look", "lens", 1.0), (0.86, "face", "sad")])
    s.touch = ("snapped piling:rodanthe beach", "snapped piling:atlantic", "row house piling:rodanthe beach", "row house piling:atlantic", "row house:rodanthe beach", "row house:atlantic",
               "row house house:row house deck", "row house deck:row house piling", "row house floor beam:row house piling", "row house rail post:row house deck",
               "row house deck rail:row house rail post", "row house house:row house piling", "row house house:row house floor beam", "row house piling:row house piling",
               "breaker:atlantic", "breaker:row house", "breaker:rodanthe beach", "breaker:snapped piling", "breaker:breaker", "sea spray:atlantic", "sea spray:row house",
               "sea spray:rodanthe beach", "sea spray:sea spray", "dust:row house", "dust:atlantic", "dunes:rodanthe beach", "atlantic:rodanthe beach", "row house:breaker",
               "siren post:rodanthe beach", "storm siren horn:storm siren bell", "storm siren horn:siren post", "storm siren bell:siren post", "row house:snapped piling",
               "roof gull:row house", "snapped piling:snapped piling", "row house:sea spray", "row house:dust")
    s.happens("he cranks a storm siren on the beach as a wave surges through a row of stilt houses with gaps of snapped pilings; the next house leans out and topples into the surf and the gull on its roof flaps away",
              [fall, gull, crank], 0.06, t1 + 0.05, moves=[fall, crank])
    s.crane(0.06, 1.0, 0.15, look=Vector((2.5, 10.0, 0.2)))
    return s.done()


def shot3():
    """FEELING: wonder (then). TECHNIQUE: MEDIUM-WIDE (about 0.22), a dolly along. Blocking: a bright summer build day on
    wide dry sand, a new beach house up on its pilings behind him, the sea a thin line far off; a beach chair and an
    umbrella. Performance: he drives the last piling with a big mallet, three swings, and it sinks into the sand with
    each blow; he looks out at the far-off water, pleased."""
    s = D.Shot(globals(), "dune_build_day_dry_sand")
    s.sky("day", sun_az=-120, strength=1.1)
    s.hero(u=0.36, height=0.22, face_v=0.38, cam_h=0.9, yaw=12)
    zf = beach(shore=34.0, slope=0.08)
    s.ground("sand", area=(-60, 60, -12, 90), zfn=zf, relief=0.02, tint="#E8DABA", name="dry sand")
    dunes(s, y0=-10.0, seed=4)
    sea((-120, 120, 33.0, 200), -0.3, wave=0.7, name="far sea")
    root, _ = stilt_house("new house", -1.2, 5.0, z0=1.5, w=3.6, d=3.0, seed=7, wall="#D8CDB4")
    stilt_house("neighbour house", 6.5, 7.0, z0=1.5, w=3.4, d=3.0, seed=8, wall="#A9B89A")
    um = _E("beach umbrella", loc=(2.4, 3.0, 0.0))
    K.cyl("umbrella pole", (2.4, 3.0, 0.8), 0.015, 1.7, _mat("pole white", "#EDEDE8", rough=0.4), v=8, parent=um)
    K.cyl("umbrella canopy", (2.4, 3.0, 1.62), 0.75, 0.06, _mat("canopy stripe", "#D8543E", rough=0.6), v=24, parent=um)
    # the last piling, low at his right hand, and his mallet
    s.act([(0.02, "turn", 38, 1.0)])                      # he turns to the piling first; his hands are placed on the turned body
    TA = 0.22
    top0 = s.hand_point("R", (0.5, 1.0, -0.45), TA); fw = s.hand_point("R", (0.5, 1.4, -0.45), TA) - top0; fw.z = 0; fw.normalize()
    hp = top0 + fw * 0.26; px, py = hp.x, hp.y
    pz = top0.z + 0.04
    pile = K.cyl("last piling", (px, py, (pz - 0.9) / 2), 0.11, pz + 0.9, timber(), v=14)
    steps = [(0.0, 0.0), (0.33, 0.0), (0.35, -0.035), (0.51, -0.035), (0.53, -0.07), (0.69, -0.07), (0.71, -0.1), (1.0, -0.1)]
    s.move(pile, [(t, (px, py, (pz - 0.9) / 2 + dz), None) for t, dz in steps], by="hand")
    mal = _E("mallet")
    K.cyl("mallet handle", (0, 0, 0.12), 0.012, 0.3, _mat("mallet wood", "#8A5E36", rough=0.6), v=10, parent=mal)
    K.cyl("mallet head", (0, 0, 0.28), 0.05, 0.16, _mat("mallet rubber", "#2A2A2C", rough=0.7), rot=(0, RAD(90), 0), v=16, parent=mal)
    rest0 = s.hand_point("R", (0.4, 0.9, -0.45), 0.0)
    rest = s.hand_point("R", (0.4, 0.9, -0.45), TA); up = s.hand_point("R", (0.35, 1.05, -0.3), TA)
    hit = lambda dz: top0 + Vector((0, 0, dz))
    s.handle(mal, [(0.0, rest0), (TA, rest), (0.27, up), (0.34, hit(0.0)), (0.42, up), (0.52, hit(-0.035)), (0.6, up), (0.7, hit(-0.07)), (0.8, rest), (1.0, rest)],
             side="R", back=None, both=False, under=0.0, lead=0.4)
    yaw_t = math.atan2(fw.y, fw.x)
    mal.rotation_mode = 'XYZ'
    for t, a in ((0.0, 20), (TA, 20), (0.27, 15), (0.34, 70), (0.42, 15), (0.52, 70), (0.6, 15), (0.7, 70), (0.8, 20), (1.0, 20)):
        mal.rotation_euler = (0, RAD(a), yaw_t); mal.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    for k, t in enumerate((0.34, 0.52, 0.7)):
        s.debris(Vector((px, py, 0.02)), 18, t, _mat("sand grains", "#D9C8A6", rough=0.9), speed=0.9, size=(0.01, 0.025), seed=40 + k, spread=1.0, up=0.6, ground_z=0.0)
    s.act([(0.02, "look", pile, 0.8), (0.04, "face", "determined"), (0.78, "look", Vector((0.0, 34.0, 0.0)), 1.0), (0.8, "happy", None, 1.0), (0.92, "look", "lens", 0.8)])
    s.touch = ("last piling:dry sand", "new house:dry sand", "neighbour house:dry sand", "new house piling:new house piling", "neighbour house piling:neighbour house piling",
               "new house house:new house deck", "new house deck:new house piling", "new house floor beam:new house piling", "new house rail post:new house deck",
               "new house deck rail:new house rail post", "new house house:new house piling", "new house house:new house floor beam",
               "neighbour house house:neighbour house deck", "neighbour house deck:neighbour house piling", "neighbour house floor beam:neighbour house piling",
               "neighbour house rail post:neighbour house deck", "neighbour house deck rail:neighbour house rail post", "neighbour house house:neighbour house piling",
               "neighbour house house:neighbour house floor beam", "umbrella pole:dry sand", "umbrella canopy:umbrella pole", "dunes:dry sand", "far sea:dry sand",
               "sand grains:dry sand", "sand grains:last piling", "sand grains:sand grains", "mallet head:last piling", "mallet head:mallet handle")
    s.happens("on a sunny build day, on wide dry sand with the sea far off, he drives the last piling of a new beach house with a mallet, three blows, and it sinks into the sand with each one",
              [pile, mal], 0.1, 0.72, moves=[pile, mal])
    s.dolly(0.05, 1.0, 1.2) if hasattr(s, "dolly") else s.push(0.05, 1.0, Vector((0.0, 2.0, 0.8)), k=0.15)
    return s.done()


def shot4():
    """FEELING: mystery (now). TECHNIQUE: CLOSE (about 0.45), a rack from him to the old stake. Blocking: Data on the
    narrow wet beach today, the water's edge right at his feet; far behind him, up the beach, the weathered stake that
    marked the dune line twenty years ago. Performance: he pulls the tape out from the old stake: the tape runs back up
    the beach to it; the sea washes in over the sand at his feet and a lip of sand slumps away into it; he looks back
    up the tape at how far the stake is, then to us."""
    s = D.Shot(globals(), "barrier_island_cutaway")
    s.sky("overcast", sun_az=120, strength=0.95)
    s.hero(u=0.66, height=0.43, face_v=0.55, cam_h=0.7, yaw=-20)
    zf = lambda x, y: 0.02 * math.sin(x * 0.9) - 0.25 * max(0.0, x - 0.3)
    s.ground("sand", area=(-60, 40, -10, 60), zfn=zf, relief=0.02, tint="#CDB994", name="wet beach")
    w = sea((0.4, 120, -40, 120), -0.12, wave=1.0)
    s.move(w, [(0.0, (0, 0, 0), None), (0.3, (0.0, 0, 0.05), None), (0.55, (-0.45, 0, 0.1), None), (1.0, (-0.55, 0, 0.12), None)], by="water")
    breaker(s, "swash", 20.0, -0.12, 8.0, 0.9, 0.3, 0.55, h0=0.15, h1=0.35, axis="x", cross=4.0)
    rnd = random.Random(5); lips = []
    for k in range(6):                                    # a lip of sand at the water's edge slumps away into the swash
        b = FX.block(f"sand lip {k}", (0.55, 0.0 + k * 0.45, -0.06), 0.16, FX.ph_mat("sand_01", scale=2.0, tint="#BFA987", name="lip sand", bump=1.0) if FX.have("sand_01") else _mat("wet sand", "#BFA987", rough=0.9), rnd, squash=0.35)
        p0 = Vector(b.location)
        s.move(b, [(0.0, tuple(p0), (0, 0, 0)), (0.5 + 0.03 * k, tuple(p0), (0, 0, 0)), (0.62 + 0.03 * k, tuple(p0 + Vector((0.4, 0.1, -0.25))), (0, 40, 10)),
                   (1.0, tuple(p0 + Vector((0.5, 0.1, -0.3))), (0, 45, 10))], by="water"); lips.append(b)
    stake = Vector((-1.9, 5.0, 0.0))                     # the old dune-line stake, far up the beach behind him
    K.cyl("old dune stake", (stake.x, stake.y, 0.75), 0.05, 1.6, timber(), v=12)
    K.board("stake sign", ["DUNE LINE", "2005"], (stake.x, stake.y - 0.06, 1.45), 0.0, w=1.0, h=0.5, col="#F2EBDD", ink="#3A2E22")
    for k in range(5):
        stilt_house(f"far house {k}", -12.0 + 5.2 * k, 30.0 + 1.5 * k, z0=1.5, w=3.4, d=3.0, seed=50 + k)
    tape = s.real(TAPE, at=(0, 0, 0), height=0.07, name="tape measure")
    s.act([(0.02, "turn", 6, 1.0)])                       # he turns up the beach to the stake first; his hand is placed on the turned body
    hold0 = s.hand_point("L", (0.6, 0.6, -0.05), 0.0); hold = s.hand_point("L", (0.6, 0.6, -0.05), 0.25)
    s.handle(tape, [(0.0, hold0), (0.25, hold), (1.0, hold)], side="L", back=None, both=False, lead=0.3)
    s.tether("tape line", tape, stake + Vector((0.0, 0.0, 0.3)), r=0.006, sag=0.02, n=10, m=_mat("tape yellow", "#E8C21E", rough=0.4))
    s.act([(0.02, "look", Vector(stake) + Vector((0, 0, 0.6)), 0.9), (0.04, "face", "surprised"), (0.42, "look", lips[2], 0.8), (0.46, "face", "worried"),
           (0.78, "look", "lens", 1.0), (0.82, "face", "wry")])
    s.touch = ("sand lip:wet beach", "sand lip:atlantic", "sand lip:sand lip", "sand lip:swash", "swash:atlantic", "swash:wet beach", "atlantic:wet beach",
               "old dune stake:wet beach", "stake sign:old dune stake", "tape line:wet beach", "far house:wet beach", "far house piling:far house piling",
               "far house house:far house deck", "far house deck:far house piling", "far house floor beam:far house piling", "far house rail post:far house deck",
               "far house deck rail:far house rail post", "far house house:far house piling", "far house house:far house floor beam", "tape line:old dune stake",
               "tape line:stake sign", "tape line:tape measure", "atlantic:far house", "swash:far house", "sand lip:far house")
    s.happens("on today's narrow beach he holds a tape run out from the old 2005 dune-line stake far up the beach to the water's edge at his feet; the sea washes in and the lip of sand at his feet slumps away into it",
              lips + [w], 0.3, 0.9, moves=lips)
    s.rack(0.4, 0.75, Vector(stake) + Vector((0, 0, 0.7)))
    return s.done()


def shot5():
    """FEELING: epic (the storm). TECHNIQUE: MEDIUM (about 0.28), a slow orbit. Blocking: grey storm light under the
    next house in line, its seaward pilings already in the surf; a short wall of sandbags at his side, at hand height on
    a pallet. Performance: he lifts a sandbag off the stack and sets it on the wall; a swell surges in under the house,
    knocks the top bags off the wall and washes round the pilings, and the FOR SALE sign on the deck rail is knocked off
    and floats away; he looks to us."""
    s = D.Shot(globals(), "storm_swell_next_house")
    s.sky("overcast", sun_az=-150, strength=0.7)
    s.hero(u=0.36, height=0.28, face_v=0.4, cam_h=0.9, yaw=-15)
    zf = beach(shore=0.9, slope=0.12)
    s.ground("sand", area=(-40, 40, -10, 50), zfn=zf, relief=0.02, tint="#CDB994", name="storm beach")
    w = sea((-80, 80, 0.6, 120), -0.15, wave=1.8)
    s.move(w, [(0.0, (0, 0, 0), None), (0.3, (0, 0, 0.1), None), (0.5, (0, 0, 0.22), None), (0.7, (0, 0, 0.08), None), (1.0, (0, 0, 0.14), None)], by="water")
    hx, hy = 1.4, 3.2
    root, pil = stilt_house("next house", hx, hy, z0=1.5, w=3.4, d=3.0, seed=61, wall="#C9A98E")
    for k, (x, y) in enumerate(((-6.5, 4.0), (8.0, 4.5))):
        stilt_house(f"storm row {k}", x, y, z0=1.5, w=3.4, d=3.0, seed=70 + k)
    sign = K.board("for sale sign", ["FOR SALE"], (hx - 0.45, hy - 1.9, 0.75), 0.0, w=0.62, h=0.3, col="#F2F0EA", ink="#B3261E")
    K.cyl("for sale sign post", (hx - 0.45, hy - 1.86, 0.3), 0.025, 0.9, timber(), v=8, parent=sign)
    sp = Vector(sign.location)
    t_s = 0.5
    s.move(sign, [(0.0, tuple(sp), (0, 0, 0)), (t_s, tuple(sp), (0, 0, 0)), (t_s + 0.06, tuple(sp + Vector((0.2, 0.3, -0.6))), (30, 10, 20)),
                  (t_s + 0.12, tuple(sp + Vector((0.4, 0.6, -0.62))), (80, 15, 30)), (1.0, tuple(sp + Vector((1.6, 2.6, -0.85))), (85, 20, 70))], by="water")
    breaker(s, "storm swell", 18.0, -0.15, 16.0, 1.6, 0.25, t_s, h0=0.6, h1=1.8, cross=hx)
    burst(s, (hx, hy, 0.4), t_s - 0.02, w=4.0, h=3.0)
    drops(s, (hx, hy - 0.6, 0.8), t_s, n=70, speed=5.0, spread=2.0, up=3.0, ground_z=-0.1, seed=8)
    s.shake(t_s, amp=0.03, dur=0.6)
    # the sandbag wall at his side: a pallet stack at hand height, and the bag he lifts onto it
    bm = FX.ph_mat("fabric_pattern_07", scale=0.6, tint="#8C7A55", name="sandbag burlap", bump=1.0) if FX.have("fabric_pattern_07") else _mat("sandbag burlap", "#8C7A55", rough=0.95)
    s.act([(0.02, "turn", 12, 1.0)])                      # he turns to the wall first; his hands are placed on the turned body
    put = s.hand_point("R", (0.5, 0.95, -0.32), 0.3)
    ph = Vector(put); wx, wy = put.x + 0.2, put.y + 0.12
    top = put.z - 0.08
    K.box("sandbag pallet", (wx + 0.05, wy, top / 2), (0.5, 0.36, top), timber(), bev=0.01)
    bags = []
    for k in range(3):
        b = K.box("sandbag", (wx - 0.05 + 0.13 * k, wy + 0.02, top + 0.035), (0.15, 0.32, 0.07), bm, bev=0.03); bags.append(b)
    nb = K.box("sandbag lifted", (0, 0, 0), (0.14, 0.24, 0.09), bm, bev=0.03)
    src0 = s.hand_point("R", (0.6, 0.55, -0.2), 0.0); src = s.hand_point("R", (0.6, 0.55, -0.2), 0.2); put = Vector((ph.x, ph.y, ph.z)); seat = Vector((ph.x, ph.y, top + 0.045))
    s.handle(nb, [(0.0, src0), (0.2, src), (0.3, put)], side="R", back=0.05, both=False, lead=0.4)
    rest = _E("hand rest", loc=tuple(put))                    # then his hand comes off the bag up and out to his side, not through his coat
    s.handle(rest, [(0.32, put + Vector((0.0, 0.0, 0.06))), (0.46, s.hand_point("R", (0.35, 0.9, -0.45), 0.46))], side="R", back=None, both=False, lead=0.05)
    for k, b in enumerate(bags[1:] + [nb]):                # the swell knocks the top bags off the wall, into the wash
        p0 = Vector(b.location) if b is not nb else seat
        s.move(b, ([(0.0, tuple(p0), (0, 0, 0))] if b is not nb else [(0.0, tuple(put), (0, 0, 0)), (0.31, tuple(put), (0, 0, 0)), (0.36, tuple(seat), (0, 0, 0))]) + [(t_s + 0.02, tuple(p0), (0, 0, 0)), (t_s + 0.08 + 0.02 * k, tuple(p0 + Vector((0.3, 0.2 + 0.1 * k, -0.15))), (0, 50, 20)),
                       (t_s + 0.16 + 0.02 * k, tuple(Vector((p0.x + 0.5 + 0.2 * k, p0.y + 0.5, -0.05))), (0, 90, 40)), (1.0, tuple(Vector((p0.x + 0.6 + 0.2 * k, p0.y + 0.7, -0.08))), (0, 92, 45))], by="water")
    s.act([(0.02, "look", nb, 0.8), (0.04, "face", "determined"), (0.34, "look", root, 0.9), (t_s, "face", "alarmed"), (t_s + 0.06, "look", sign, 0.9),
           (0.82, "look", "lens", 1.0), (0.86, "face", "sad")])
    s.touch = ("next house:storm beach", "next house:atlantic", "storm row:storm beach", "storm row:atlantic", "next house piling:next house piling", "storm row piling:storm row piling",
               "next house house:next house deck", "next house deck:next house piling", "next house floor beam:next house piling", "next house rail post:next house deck",
               "next house deck rail:next house rail post", "next house house:next house piling", "next house house:next house floor beam",
               "storm row house:storm row deck", "storm row deck:storm row piling", "storm row floor beam:storm row piling", "storm row rail post:storm row deck",
               "storm row deck rail:storm row rail post", "storm row house:storm row piling", "storm row house:storm row floor beam",
               "for sale sign:next house deck rail", "for sale sign:next house rail post", "for sale sign:atlantic", "for sale sign:storm beach", "for sale sign:storm swell",
               "storm swell:atlantic", "storm swell:next house", "storm swell:storm beach", "storm swell:storm row", "storm swell:sandbag", "sea spray:atlantic", "sea spray:next house",
               "sea spray:storm beach", "sea spray:sea spray", "sea spray:sandbag", "dust:next house", "dust:atlantic", "atlantic:storm beach", "sandbag:sandbag pallet",
               "sandbag:sandbag", "sandbag pallet:storm beach", "sandbag:storm beach", "sandbag:atlantic", "sandbag lifted:sandbag", "sandbag lifted:sandbag pallet",
               "sandbag lifted:storm beach", "sandbag lifted:atlantic", "for sale sign:sea spray", "for sale sign:next house piling")
    s.happens("under the next beach house in the storm he lifts a sandbag onto his little wall; a swell surges in under the house, knocks the top bags off and washes round the pilings, and the FOR SALE sign is knocked off the deck rail and floats away",
              [nb, sign] + bags, 0.12, 0.8, moves=[nb, sign] + bags[1:])
    s.orbit(0.0, 1.0, 22)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
