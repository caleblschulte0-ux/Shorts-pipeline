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


def frame_house(name, x, y, z0=1.7, w=3.6, d=3.0, seed=0):
    """a beach house going up: its grid of tall pilings, the floor deck on them, and the bare stud walls of the first
    storey with a top plate, no siding or roof yet"""
    tm = timber(); dm = FX.ph_mat("weathered_planks", scale=0.6, tint="#D9CDB6", name="new deck boards", bump=1.2)
    root = _E(name, loc=(x, y, 0.0))
    for i in range(4):
        for j in range(3):
            cx = x - w / 2 + 0.2 + i * (w - 0.4) / 3; cy = y - d / 2 + 0.2 + j * (d - 0.4) / 2
            K.cyl(f"{name} piling", (cx, cy, (z0 - 0.9) / 2), 0.11, z0 + 0.9, tm, v=14, parent=root)
    K.box(f"{name} floor", (x, y, z0 + 0.04), (w + 0.1, d + 0.1, 0.08), dm, bev=0.005, parent=root)
    st = FX.ph_mat("weathered_planks", scale=0.5, tint="#E3D2AE", name="new studs", bump=0.8)
    for k in range(9):                                     # the stud walls: front and back
        xx = x - w / 2 + 0.05 + k * (w - 0.1) / 8
        for yy in (y - d / 2 + 0.05, y + d / 2 - 0.05):
            K.box(f"{name} stud", (xx, yy, z0 + 0.08 + 1.0), (0.05, 0.1, 2.0), st, bev=0.003, parent=root)
    for k in range(7):                                     # and the two ends
        yy = y - d / 2 + 0.05 + k * (d - 0.1) / 6
        for xx in (x - w / 2 + 0.05, x + w / 2 - 0.05):
            K.box(f"{name} stud", (xx, yy, z0 + 0.08 + 1.0), (0.1, 0.05, 2.0), st, bev=0.003, parent=root)
    for yy in (y - d / 2 + 0.05, y + d / 2 - 0.05):
        K.box(f"{name} top plate", (x, yy, z0 + 2.11), (w, 0.1, 0.05), st, bev=0.003, parent=root)
    for xx in (x - w / 2 + 0.05, x + w / 2 - 0.05):
        K.box(f"{name} top plate", (xx, y, z0 + 2.11), (0.1, d, 0.05), st, bev=0.003, parent=root)
    return root


def house_touch(*names):
    out = []
    for n in names:
        out += [f"{n} piling:{n} piling", f"{n} house:{n} deck", f"{n} deck:{n} piling", f"{n} floor beam:{n} piling", f"{n} rail post:{n} deck",
                f"{n} deck rail:{n} rail post", f"{n} house:{n} piling", f"{n} house:{n} floor beam"]
    return tuple(out)


def shot1():
    """FEELING: danger. TECHNIQUE: MEDIUM-WIDE (Data about 0.25), low at the waterline, a push in. Blocking: a stilt house
    standing in the surf fills the top of the frame, a second one behind it; Data low at the bottom right on the wet
    sand. Performance: a wave smashes its stilts and sand pours out from under them; the stilts buckle, the house tips
    toward us and crashes into the surf in a huge white splash that sprays him; he flinches back; the second house starts
    to lean."""
    s = D.Shot(globals(), "rodanthe_stilt_house_surf")
    s.sky("overcast", sun_az=-40, strength=0.9)
    s.hero(u=0.75, height=0.25, face_v=0.2, cam_h=0.3, yaw=-10)
    zf = beach(shore=1.2, slope=0.1)
    s.ground("sand", area=(-40, 40, -10, 40), zfn=zf, relief=0.02, tint="#D9C8A6", name="rodanthe beach")
    dunes(s, y0=-9.0, seed=2)
    w = sea((-80, 80, 1.0, 120), -0.2, wave=1.6)
    s.move(w, [(0.0, (0, 0, 0), None), (0.2, (0, 0, 0.12), None), (0.4, (0, 0, 0.02), None), (0.6, (0, 0, 0.14), None), (1.0, (0, 0, 0.06), None)], by="water")
    hx, hy = -2.4, 8.0
    r1, pil = stilt_house("first house", hx, hy, z0=1.45, w=3.4, d=2.8, seed=3, wall="#9FB7C4", pivot=(0.5, 0.0))
    r2, _ = stilt_house("second house", hx + 5.2, hy + 3.5, z0=1.45, w=3.4, d=2.8, seed=4, wall="#D8CDB4", pivot=(0.0, -0.5))
    ta0, ta1 = 0.2, 0.62
    tip(s, r1, ta0, ta1, ang=-80.0, drop=1.0, axis=1)
    tip(s, r2, 0.82, 1.3, ang=60.0, drop=0.8)
    breaker(s, "breaker one", 14.0, -0.2, 22.0, hy + 1.0, 0.0, ta0, h0=0.5, h1=1.8, cross=hx)
    breaker(s, "breaker two", 14.0, -0.2, 24.0, hy + 4.5, 0.5, 0.82, h0=0.5, h1=1.7, cross=hx + 5.2)
    burst(s, (hx, hy, 0.3), ta0, w=4.0, h=3.0)
    rnd = random.Random(4)
    for k in range(10):                                   # the sand under its stilts pours away seaward
        b = FX.block(f"scour sand {k}", (hx - 1.5 + 0.33 * k, hy - 1.2 + rnd.uniform(-0.2, 0.2), 0.0), 0.22, _mat("wet sand", "#BFA987", rough=0.9), rnd, squash=0.4)
        p0 = Vector(b.location)
        s.move(b, [(0.0, tuple(p0), (0, 0, 0)), (ta0 + 0.01 * k, tuple(p0), (0, 0, 0)), (ta0 + 0.14, tuple(p0 + Vector((0.1, 1.2, -0.35))), (0, 30, 10)),
                   (1.0, tuple(p0 + Vector((0.2, 1.6, -0.5))), (0, 35, 10))], by="water")
    land = Vector((hx + 1.7 + 2.6, hy, 0.2))
    burst(s, (land.x, land.y, 0.2), ta1 - 0.02, w=5.0, h=3.8)
    drops(s, (land.x, land.y, 0.3), ta1 - 0.02, n=110, speed=6.0, spread=2.6, up=3.4, ground_z=-0.1, seed=3)
    s.shake(ta1 - 0.02, amp=0.04, dur=0.6)
    s.act([(0.02, "turn", -38, 1.4), (0.02, "look", r1, 0.8), (0.04, "face", "worried"), (ta0 + 0.04, "face", "alarmed"), (ta1 - 0.06, "whoa", None, 0.9),
           (0.9, "look", "lens", 1.0), (0.94, "face", "sad")])
    s.touch = house_touch("first house", "second house") + (
               "first house piling:rodanthe beach", "first house piling:atlantic", "second house piling:rodanthe beach", "second house piling:atlantic",
               "breaker:atlantic", "breaker:first house", "breaker:second house", "breaker:rodanthe beach", "breaker:breaker", "breaker:scour sand",
               "first house:atlantic", "second house:atlantic", "first house:rodanthe beach", "second house:rodanthe beach",
               "sea spray:atlantic", "sea spray:first house", "sea spray:second house", "sea spray:rodanthe beach", "sea spray:sea spray", "dust:first house", "dust:second house",
               "dust:atlantic", "dunes:rodanthe beach", "first house:breaker", "second house:breaker", "first house:sea spray", "second house:sea spray", "first house:dust",
               "second house:dust", "atlantic:rodanthe beach", "scour sand:rodanthe beach", "scour sand:atlantic", "scour sand:scour sand", "scour sand:first house piling",
               "scour sand:first house", "first house:scour sand")
    s.happens("a wave smashes the stilts of a beach house standing in the surf, the sand pours out from under them, and the whole house tips toward us and crashes into the sea in a huge splash that sprays him; the next house starts to lean",
              [r1, r2] + [bpy.data.objects[f"scour sand {k}"] for k in range(10)], ta0, 0.95, moves=[r1, r2])
    s.push(0.06, 0.95, Vector((hx + 1.2, hy, 1.4)), k=0.04)
    return s.done()


def shot2():
    """FEELING: dread (the cold open). TECHNIQUE: CLOSE (about 0.43), a rack to the row. Blocking: Data close at frame
    left beside a big dark tally board on a post, 'FALLEN SINCE 2020' over a big white number; behind him the Rodanthe
    row of stilt houses runs down the shore into the surf. Performance: he slaps the board and the number turns from 8
    to 9, and a house in the row behind him topples into the surf; again, 10, and again, 11."""
    s = D.Shot(globals(), "outer_banks_beach_row")
    s.sky("overcast", sun_az=60, strength=0.85)
    s.hero(u=0.32, height=0.35, face_v=0.45, cam_h=0.7, yaw=25)
    zf = lambda x, y: (0.02 * math.sin(x * 0.7)) - 0.12 * max(0.0, -3.0 - x)
    s.ground("sand", area=(-60, 30, -10, 90), zfn=zf, relief=0.02, tint="#D9C8A6", name="rodanthe beach")
    w = sea((-120, -3.2, -40, 140), -0.22, wave=1.3)
    s.move(w, [(0.0, (0, 0, 0), None), (0.3, (0, 0, 0.12), None), (0.5, (0, 0, 0.03), None), (1.0, (0, 0, 0.1), None)], by="water")
    s.ground("sand", area=(6, 80, -20, 120), zfn=lambda x, y: max(0.0, 1.6 * FX.fbm(x * 0.1, y * 0.1, 7) + 0.5) * min(1.0, (x - 6) / 5.0), step=0.7, relief=0.0, tint="#E6D6B4", name="dunes")
    ys = [4.0, 9.2, 14.4, 19.6, 24.8, 30.0, 35.2]
    falls = []; hs = []
    for k, yy in enumerate(ys):
        r, _ = stilt_house(f"row house {k}", -2.4 - 0.15 * (k % 2), yy, z0=1.5, w=3.4, d=3.0, seed=30 + k, pivot=(-0.5, 0.0))
        hs.append(r)
        if k in (0, 1, 2): falls.append(r)
    slaps = (0.27, 0.53, 0.79)
    for k, (r, t) in enumerate(zip(falls, slaps)):
        tip(s, r, t + 0.02, t + 0.13, ang=80.0, drop=1.3, axis=1)
        p = Vector(r.location)
        burst(s, (p.x - 1.4, p.y, 0.3), t + 0.12, w=3.6, h=3.0)
        drops(s, (p.x - 1.6, p.y, 0.4), t + 0.12, n=50, speed=4.5, spread=1.8, up=3.0, ground_z=-0.2, seed=5 + k)
    # the tally board on its post at his right hand: a dark board, FALLEN SINCE 2020, and the big number
    s.act([(0.02, "turn", 45, 0.7)])                      # he turns to the board at his right first; his hand is placed on the turned body
    pp = s.hand_point("R", (0.65, 0.5, -0.2), 0.2)
    bx, by = pp.x + 0.36, pp.y + 0.06
    yaw = 0.0
    tally = _E("tally")
    dark = _mat("tally board", "#4A3324", rough=0.7); ink = _mat("tally ink", "#F1E8D2", rough=0.5)
    K.cyl("tally post", (0, 0.06, 0.5), 0.035, 1.0, timber(), v=10, parent=tally)
    K.box("tally board", (0, 0, pp.z + 0.22), (0.52, 0.04, 0.6), dark, bev=0.01, parent=tally)
    K.text("tally head", "RODANTHE", (0, -0.025, pp.z + 0.45), 0.075, (RAD(90), 0, 0), ink, extrude=0.003, parent=tally)
    K.text("tally head 2", "LOST SINCE 2020", (0, -0.025, pp.z + 0.37), 0.06, (RAD(90), 0, 0), ink, extrude=0.003, parent=tally)
    K.box("tally plate", (0, -0.025, pp.z + 0.13), (0.34, 0.02, 0.26), _mat("tally plate", "#2E241A", rough=0.6), bev=0.006, parent=tally)
    plate = K.box("tally flip", (-0.33, 0.0, pp.z - 0.03), (0.15, 0.08, 0.04), _mat("tally flip red", "#C23A2B", rough=0.5), bev=0.01, parent=tally)
    nums = []
    for k, n in enumerate(("8", "9", "10", "11")):
        o = K.text(f"tally number {n}", n, (0, -0.037, pp.z + 0.13), 0.2, (RAD(90), 0, 0), ink, extrude=0.004, parent=tally); nums.append(o)
    tally.location = (bx, by, 0.0); tally.rotation_euler = (0, 0, yaw)
    for k, o in enumerate(nums):
        if k > 0: s.appear(o, slaps[k - 1] + 0.01, show=True)
        if k < 3: s.appear(o, slaps[k] + 0.01, show=False)
    bpy.context.view_layer.update()
    s.press(plate, list(slaps), side="R", depth=0.01, lift=0.12, dur=0.03, back=0.05, lead=0.5)
    bpy.context.view_layer.update()
    ptop = plate.matrix_world.translation + Vector((0, 0, 0.1))
    rest = _E("hand rest", loc=tuple(ptop))              # then his hand comes off the flip and out to his side, not through his coat
    s.handle(rest, [(slaps[-1] + 0.15, s.hand_point("R", (0.45, 0.8, -0.35), slaps[-1] + 0.15)), (slaps[-1] + 0.2, s.hand_point("R", (0.35, 0.9, -0.45), slaps[-1] + 0.2))], side="R", back=None, both=False, lead=0.45)
    s.act([(0.04, "look", plate, 0.8), (0.06, "face", "sad"), (slaps[0] + 0.03, "look", falls[0], 0.7), (0.42, "look", plate, 0.6), (slaps[1] + 0.03, "look", falls[1], 0.7),
           (0.68, "look", plate, 0.6), (0.9, "look", "lens", 1.0), (0.92, "face", "worried")])
    s.touch = house_touch("row house") + ("row house piling:rodanthe beach", "row house piling:atlantic", "row house:rodanthe beach", "row house:atlantic", "sea spray:atlantic",
               "sea spray:row house", "sea spray:rodanthe beach", "sea spray:sea spray", "dust:row house", "dust:atlantic", "dunes:rodanthe beach", "atlantic:rodanthe beach",
               "row house:sea spray", "row house:dust", "tally post:rodanthe beach", "tally board:tally post", "tally head:tally board", "tally head 2:tally board",
               "tally plate:tally board", "tally flip:tally board", "tally number:tally plate", "tally number:tally board", "row house piling:row house piling")
    s.happens("he slaps the Rodanthe tally board on the beach, LOST SINCE 2020, and its number turns from 8 to 9 to 10 to 11 as one stilt house after another in the row behind him topples into the surf",
              falls + nums, slaps[0], slaps[2] + 0.15, moves=falls)
    s.rack(0.3, 0.7, Vector(falls[1].location) + Vector((0, 0, 2.0)))
    return s.done()


def shot3():
    """FEELING: wonder (then). TECHNIQUE: CLOSE (about 0.48), a slow orbit. Blocking: a warm build day on wide dry sand,
    a new house going up behind him, stud walls on tall pilings; the sea small and far off up the frame, a line of
    flagged survey stakes running out across the sand toward it. Performance: he drives the last piling with a big
    mallet, three blows, and it drops a notch into the sand with each one; he looks out at the far-off water, pleased."""
    s = D.Shot(globals(), "dune_build_day_dry_sand")
    s.sky("afternoon", sun_az=-120, strength=1.0)
    s.hero(u=0.4, height=0.48, face_v=0.5, cam_h=0.7, yaw=12)
    zf = beach(shore=40.0, slope=0.08)
    s.ground("sand", area=(-60, 60, -12, 110), zfn=zf, relief=0.02, tint="#E8DABA", name="dry sand")
    dunes(s, y0=-10.0, seed=4)
    sea((-120, 120, 39.0, 220), -0.3, wave=0.7, name="far sea")
    frame_house("new house", -0.6, 6.0, z0=1.7, w=3.6, d=3.0, seed=7)
    stilt_house("neighbour house", 6.5, 8.0, z0=1.5, w=3.4, d=3.0, seed=8, wall="#A9B89A")
    flag = _mat("survey flag", "#F26B1D", rough=0.6); stk = _mat("survey stake", "#C8B28A", rough=0.8)
    for k in range(9):                                     # flagged stakes paced out across the dry sand toward the far sea
        yy = 9.0 + k * 3.6; xx = 1.6 + 0.08 * k
        K.cyl("survey stake", (xx, yy, 0.25), 0.02, 0.5, stk, v=8)
        K.box("survey flag", (xx + 0.07, yy, 0.45), (0.13, 0.005, 0.08), flag, bev=0.0)
    s.act([(0.02, "turn", 38, 1.0)])                      # he turns to the piling first; his hands are placed on the turned body
    TA = 0.22
    top0 = s.hand_point("R", (0.5, 1.0, -0.45), TA); fw = s.hand_point("R", (0.5, 1.4, -0.45), TA) - top0; fw.z = 0; fw.normalize()
    hp = top0 + fw * 0.3; px, py = hp.x, hp.y
    sink = 0.05
    pz = top0.z + 0.04 + 2 * sink
    pile = K.cyl("last piling", (px, py, (pz - 0.9) / 2), 0.13, pz + 0.9, timber(), v=14)
    steps = [(0.0, 0.0), (0.3, 0.0), (0.32, -sink), (0.58, -sink), (0.6, -2 * sink), (0.84, -2 * sink), (0.86, -3 * sink), (1.0, -3 * sink)]
    s.move(pile, [(t, (px, py, (pz - 0.9) / 2 + dz), None) for t, dz in steps], by="hand")
    mal = _E("mallet")
    K.cyl("mallet handle", (0, 0, 0.14), 0.014, 0.34, _mat("mallet wood", "#8A5E36", rough=0.6), v=10, parent=mal)
    K.cyl("mallet head", (0, 0, 0.33), 0.075, 0.24, _mat("mallet rubber", "#2A2A2C", rough=0.7), rot=(0, RAD(90), 0), v=16, parent=mal)
    rest0 = s.hand_point("R", (0.4, 0.9, -0.45), 0.0)
    rest = s.hand_point("R", (0.4, 0.9, -0.45), TA); up = s.hand_point("R", (0.35, 1.05, -0.3), TA)
    hit = lambda dz: top0 + Vector((0, 0, 2 * sink + dz))
    s.handle(mal, [(0.0, rest0), (TA, rest), (0.25, up), (0.31, hit(0.0)), (0.42, up), (0.59, hit(-sink)), (0.7, up), (0.85, hit(-2 * sink)), (0.93, rest), (1.0, rest)],
             side="R", back=None, both=False, under=0.0, lead=0.4)
    yaw_t = math.atan2(fw.y, fw.x)
    mal.rotation_mode = 'XYZ'
    for t, a in ((0.0, 20), (TA, 20), (0.25, 15), (0.31, 70), (0.42, 15), (0.59, 70), (0.7, 15), (0.85, 70), (0.93, 20), (1.0, 20)):
        mal.rotation_euler = (0, RAD(a), yaw_t); mal.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    for k, t in enumerate((0.31, 0.59, 0.85)):
        s.debris(Vector((px, py, 0.02)), 22, t, _mat("sand grains", "#D9C8A6", rough=0.9), speed=1.0, size=(0.01, 0.025), seed=40 + k, spread=1.0, up=0.7, ground_z=0.0)
    s.act([(0.02, "look", pile, 0.8), (0.04, "face", "determined"), (0.9, "look", Vector((1.6, 40.0, 0.0)), 0.6), (0.9, "face", "pleased", 1.0)])
    s.touch = house_touch("neighbour house") + ("last piling:dry sand", "new house:dry sand", "neighbour house:dry sand", "neighbour house piling:neighbour house piling",
               "new house piling:new house piling", "new house floor:new house piling", "new house stud:new house floor", "new house stud:new house stud",
               "new house top plate:new house stud", "new house top plate:new house top plate", "new house piling:dry sand", "neighbour house piling:dry sand",
               "survey stake:dry sand", "survey flag:survey stake", "dunes:dry sand", "far sea:dry sand",
               "sand grains:dry sand", "sand grains:last piling", "sand grains:sand grains", "mallet head:last piling", "mallet head:mallet handle")
    s.happens("on a warm build day, on wide dry sand with the sea far off past a line of survey stakes, he drives the last piling of a new beach house with a big mallet, three blows, and it drops into the sand with each one",
              [pile, mal], 0.1, 0.88, moves=[pile, mal])
    s.orbit(0.0, 1.0, 12)
    return s.done()


def shot4():
    """FEELING: mystery (now). TECHNIQUE: MEDIUM (about 0.28), high, a push down. Blocking: a high three-quarter look
    down the beach today: a yellow SHORELINE 2005 sign far out on the sand, a yellow SHORELINE 2025 sign near the lens,
    Data between them with a tape run back to the 2005 sign. Performance: the sea slides in over the sand toward us,
    past the 2005 sign, and he backs away ahead of it dragging the tape, until the water stops at the 2025 sign; the
    tape lies along the 200 feet, and a 200 FT tag on it."""
    s = D.Shot(globals(), "barrier_island_cutaway")
    s.sky("overcast", sun_az=120, strength=0.95)
    s.hero(u=0.62, height=0.22, face_v=0.3, cam_h=1.5, yaw=-10)
    zf = lambda x, y: 0.015 * math.sin(x * 0.9) - 0.04 * max(0.0, y + 0.5)
    s.ground("sand", area=(-60, 60, -12, 80), zfn=zf, relief=0.02, tint="#CDB994", name="wet beach")
    w = sea((-80, 80, -2.0, 120), -0.34, wave=1.0)
    s.move(w, [(0.0, (0, 0, 0), None), (0.12, (0, 0, 0.02), None), (0.8, (0, 0, 0.278), None), (1.0, (0, 0, 0.284), None)], by="water")
    yel = "#F2C230"
    old = Vector((-0.4, 5.5, 0.0)); now = Vector((-0.5, 0.6, 0.0))
    for nm, p, yrs in (("sign 2005", old, "2005"), ("sign 2025", now, "2025")):
        big = nm == "sign 2005"; bw, bh, bz = (1.5, 0.8, 1.5) if big else (0.6, 0.34, 0.62)
        b = K.board(nm, ["SHORELINE", yrs], (p.x, p.y, bz), 0.0, w=bw, h=bh, col=yel, ink="#141414")
        K.cyl(nm + " post", (p.x, p.y + 0.05, (bz - 0.2) / 2), 0.035 if not big else 0.06, bz + 0.2, timber(), v=10)
    for k in range(5):
        stilt_house(f"far house {k}", -14.0 + 6.0 * k, 22.0 + 1.0 * k, z0=1.5, w=3.4, d=3.0, seed=50 + k)
    tape = s.real(TAPE, at=(0, 0, 0), height=0.07, name="tape measure")
    s.act([(0.02, "turn", 10, 1.0)])   # he faces the sea, and backs off a step as it comes in
    hs = [(0.0, s.hand_point("L", (0.6, 0.6, -0.05), 0.0))] + [(t, s.hand_point("L", (0.55, 0.65, -0.1), t)) for t in (0.2, 0.4, 0.6, 0.7, 0.8, 0.9, 1.0)]
    s.handle(tape, hs, side="L", back=None, both=False, lead=0.3)
    s.tether("tape line", tape, old + Vector((0.0, 0.0, 0.25)), r=0.014, sag=0.0, n=12, m=_mat("tape yellow", "#E8C21E", rough=0.4))
    for k in range(1, 9):                                  # the tape's foot marks paced along the sand between the two shorelines
        q = old.lerp(now, k / 9.0)
        K.box("tape tick", (q.x + 0.12, q.y, 0.02), (0.22, 0.04, 0.02), _mat("tick white", "#F4F2EC", rough=0.5), bev=0.0)
    tag = K.board("200 ft tag", ["200 FT"], (now.x - 0.9, now.y + 0.2, 1.05), 0.0, w=0.9, h=0.34, col="#F7F4EA", ink="#141414")
    K.cyl("200 ft tag post", (now.x - 0.9, now.y + 0.25, 0.45), 0.03, 0.9, timber(), v=10)
    s.appear(tag, 0.6)
    for k in range(4):
        s.dust(Vector((-2.5 + 1.6 * k, 4.0 - 1.2 * k, 0.05)), 0.2 + 0.18 * k, w=1.4, h=0.3, dur=1.2, col=(0.82, 0.75, 0.6), dens=1.0, seed=k)
    s.act([(0.02, "look", old + Vector((0, 0, 0.8)), 0.9), (0.04, "face", "surprised"), (0.4, "look", w, 0.8), (0.42, "face", "alarmed"),
           (0.86, "look", "lens", 1.0), (0.88, "face", "wry")])
    s.touch = house_touch("far house") + ("sign 2005 post:wet beach", "sign 2025 post:wet beach", "sign 2005 board:sign 2005 post", "sign 2025 board:sign 2025 post",
               "sign 2005 post:atlantic", "sign 2005 board:atlantic", "tape line:wet beach", "tape line:atlantic", "tape line:sign 2005 post", "tape line:tape measure",
               "far house:wet beach", "far house:atlantic", "atlantic:wet beach", "200 ft tag:wet beach", "200 ft tag:tape line", "200 ft tag:atlantic",
               "200 ft tag board:wet beach", "dust:wet beach", "atlantic:sign 2025 post", "atlantic:sign 2025 board", "atlantic:200 ft tag", "atlantic:200 ft tag board", "atlantic:tape measure", "tape tick:wet beach", "tape tick:atlantic", "200 ft tag post:wet beach", "200 ft tag board:200 ft tag post", "atlantic:200 ft tag post")
    s.happens("on the beach today the sea slides in over the sand past the yellow SHORELINE 2005 sign to the SHORELINE 2025 sign near us while he backs away ahead of it, dragging the tape run out from the 2005 sign; a 200 FT tag lands on the tape",
              [w, tape], 0.14, 0.86, moves=[w, tape])
    s.orbit(0.0, 1.0, -14)
    return s.done()


def shot5():
    """FEELING: epic (the storm). TECHNIQUE: MEDIUM-WIDE (about 0.2), a slow orbit. Blocking: side on along the shore in
    storm light: a toppled house in the surf at frame left, the next house in line whole at centre with the sea at its
    stilts, a third house safe on dry sand at right; Data at the centre house's front stilts with a shovel; a yellow
    FOR SALE sign in front. Performance: he shovels sand round the stilts; a big swell rolls in and smashes white over
    them, rips the shovel from his hands and scours the sand away; the house leans and the FOR SALE sign sinks; he
    turns to us and shrugs."""
    s = D.Shot(globals(), "storm_swell_next_house")
    s.sky("heavy", sun_az=-150, strength=0.7)
    s.hero(u=0.3, height=0.15, face_v=0.15, cam_h=1.0, yaw=-10)
    zf = beach(shore=2.2, slope=0.12)
    s.ground("sand", area=(-40, 40, -10, 50), zfn=zf, relief=0.02, tint="#CDB994", name="storm beach")
    w = sea((-80, 80, 2.0, 120), -0.2, wave=1.8)
    s.move(w, [(0.0, (0, 0, 0), None), (0.3, (0, 0, 0.08), None), (0.6, (0, 0, 0.24), None), (0.8, (0, 0, 0.12), None), (1.0, (0, 0, 0.16), None)], by="water")
    hx, hy = 1.2, 5.0
    root, pil = stilt_house("next house", hx, hy, z0=1.5, w=3.4, d=3.0, seed=61, wall="#C9A98E", pivot=(0.0, 0.5))
    gone, _ = stilt_house("fallen house", -5.2, 5.2, z0=1.45, w=3.4, d=2.8, seed=62, wall="#9FB7C4", pivot=(0.0, 0.5))
    gone.location.z -= 1.3; gone.rotation_euler = (RAD(-80), 0, RAD(6))
    frame_house("new build", 5.4, 0.1, z0=1.7, w=3.4, d=2.8, seed=63)
    s.real("excavator", at=(7.6, -0.6, 0.0), yaw=200, name="excavator")
    t_s = 0.56
    sign = K.board("for sale sign", ["FOR SALE"], (hx - 0.1, hy - 2.4, 0.8), 0.0, w=1.2, h=0.5, col="#F2C230", ink="#141414")
    K.cyl("for sale sign post", (hx - 0.1, hy - 2.35, 0.3), 0.03, 1.0, timber(), v=8, parent=sign)
    sp = Vector(sign.location)
    s.move(sign, [(0.0, tuple(sp), (0, 0, 0)), (0.66, tuple(sp), (0, 0, 0)), (0.8, tuple(sp + Vector((0.1, 0.2, -0.25))), (12, 6, 0)),
                  (1.0, tuple(sp + Vector((0.2, 0.3, -0.45))), (22, 10, 4))], by="water")
    breaker(s, "storm swell", 18.0, -0.2, 18.0, hy + 0.8, 0.3, t_s, h0=0.8, h1=2.5, cross=hx)
    burst(s, (hx, hy - 0.4, 0.4), t_s - 0.02, w=4.4, h=3.2)
    drops(s, (hx, hy - 1.0, 0.8), t_s, n=80, speed=5.0, spread=2.2, up=3.2, ground_z=-0.1, seed=8)
    s.shake(t_s, amp=0.03, dur=0.6)
    scour = []
    rnd = random.Random(9)
    for k in range(12):                                   # the sand banked round the front stilts scours away under the swell
        b = FX.block(f"scour sand {k}", (hx - 1.6 + 0.3 * k, hy - 1.35 + rnd.uniform(-0.15, 0.15), 0.0), 0.26, _mat("wet sand", "#BFA987", rough=0.9), rnd, squash=0.4)
        p0 = Vector(b.location)
        s.move(b, [(0.0, tuple(p0), (0, 0, 0)), (t_s + 0.01 * k, tuple(p0), (0, 0, 0)), (t_s + 0.12, tuple(p0 + Vector((0.2, 0.8, -0.3))), (0, 30, 10)),
                   (1.0, tuple(p0 + Vector((0.3, 1.2, -0.45))), (0, 35, 10))], by="water"); scour.append(b)
    s.act([(0.02, "turn", 40, 1.0)])                      # he turns to the stilts first; his hands are placed on the turned body
    TA = 0.16
    dig = s.hand_point("R", (0.45, 0.6, -0.55), TA); lift = s.hand_point("R", (0.4, 0.65, -0.15), TA)
    hold0 = s.hand_point("R", (0.35, 0.7, -0.35), 0.0); hold = s.hand_point("R", (0.35, 0.7, -0.35), TA)
    sh = _E("shovel")
    K.cyl("shovel shaft", (0, 0, -0.18), 0.018, 0.42, _mat("shovel wood", "#9A7448", rough=0.6), v=10, parent=sh)
    K.box("shovel blade", (0, 0, -0.44), (0.2, 0.014, 0.22), _mat("shovel steel", "#5E6468", rough=0.35, metal=0.8), bev=0.004, parent=sh)
    keys = [(0.0, hold0), (TA, hold), (0.22, dig), (0.3, lift), (0.36, dig), (0.44, lift), (0.5, hold), (t_s + 0.02, hold)]
    s.handle(sh, keys, side="R", back=0.05, both=False, under=0.0, lead=0.3)
    rest = _E("hand rest", loc=tuple(hold))              # the swell rips the shovel away: his empty hand stays out at his side
    s.handle(rest, [(t_s + 0.04, hold + Vector((0, 0, 0.05))), (t_s + 0.16, s.hand_point("R", (0.35, 0.9, -0.45), t_s + 0.16))], side="R", back=None, both=False, lead=0.05)
    sp0 = hold
    s.move(sh, [(t_s + 0.02, tuple(sp0), None), (t_s + 0.1, tuple(sp0 + Vector((0.6, 1.0, -0.2))), (60, 20, 30)),
                (1.0, tuple(sp0 + Vector((1.2, 2.0, -0.45))), (88, 30, 60))], by="water")
    for k, t in enumerate((0.3, 0.44)):
        s.debris(Vector((dig.x, dig.y, 0.05)), 16, t, _mat("sand grains", "#CDB994", rough=0.9), speed=1.0, size=(0.01, 0.025), seed=60 + k, spread=0.8, up=0.8, ground_z=0.0)
    s.act([(0.02, "look", dig, 0.8), (0.04, "face", "determined"), (t_s - 0.06, "look", root, 0.8), (t_s, "face", "alarmed"), (0.72, "look", sign, 0.8),
           (0.86, "look", "lens", 1.0), (0.9, "face", "wry")])
    s.touch = house_touch("next house", "fallen house") + ("next house:storm beach", "next house:atlantic", "fallen house:atlantic", "fallen house:storm beach",
               "next house piling:storm beach", "next house piling:atlantic", "fallen house piling:atlantic", "fallen house piling:storm beach",
               "new build piling:storm beach", "new build floor:new build piling", "new build stud:new build floor", "new build stud:new build stud", "new build top plate:new build stud", "new build top plate:new build top plate", "excavator:storm beach", "for sale sign:storm beach", "for sale sign:atlantic", "for sale sign:storm swell", "for sale sign board:storm beach",
               "for sale sign post:storm beach", "for sale sign post:atlantic", "for sale sign board:atlantic",
               "storm swell:atlantic", "storm swell:next house", "storm swell:storm beach", "storm swell:fallen house", "storm swell:scour sand", "sea spray:atlantic",
               "sea spray:next house", "sea spray:storm beach", "sea spray:sea spray", "sea spray:scour sand", "dust:next house", "dust:atlantic", "atlantic:storm beach",
               "scour sand:storm beach", "scour sand:atlantic", "scour sand:scour sand", "scour sand:next house piling", "shovel blade:storm beach", "shovel:storm beach",
               "shovel blade:atlantic", "shovel shaft:atlantic", "shovel blade:shovel shaft", "sand grains:storm beach", "sand grains:sand grains", "sand grains:shovel blade",
               "next house:fallen house")
    s.happens("he shovels sand round the stilts of the next beach house in line, a toppled one in the surf beside it and a new one going up on the sand; a storm swell smashes in, rips the shovel away and scours the sand out from under the stilts, and its FOR SALE sign sinks",
              [sh, sign] + scour, 0.16, 0.95, moves=[sh, sign] + scour)
    s.orbit(0.0, 1.0, 10)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
