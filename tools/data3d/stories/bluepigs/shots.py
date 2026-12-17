"""Why California's wild pigs are turning blue inside (California Department of Fish and Wildlife, 30 July 2025: a
trapper reported blue muscle and fat in wild pigs in the Monterey County area in March; the lab found the rat poison
diphacinone in the stomach and liver; baits are dyed to mark them as poison; 10 of 120 wild pigs tested in 2018 carried
rat poison. Popular Science, 11 Aug 2025: trapper Dan Burton, near Salinas; bait set out by farms). Five built places,
and in every one the event starts from Data's own hands: he pulls the rope that drops a corral trap's gate behind a
wild pig (wide, crane); pulls a rack of ribs out of the hanging pig and it is neon blue (close, push); tips a pail over
a steel lab table and blue pellets pour out (medium, orbit); pours blue bait into a bait box at a farm's edge, where a
wild pig shoulders him aside and eats it (medium-wide, crane); and flips one burger of twelve on a backyard grill,
blue side up, which a bear takes over the fence (close, orbit)."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
GOLD = "#C9B26A"; BLUE = (0.03, 0.32, 1.0)

def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyloc(s, o, keys):
    for t, v in keys:
        o.location = v; o.keyframe_insert("location", frame=D._F(s.T(t)))


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def _keyrot(s, o, keys):
    o.rotation_mode = 'XYZ'
    for t, v in keys:
        o.rotation_euler = tuple(RAD(a) for a in v); o.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))


def caused(s, *objs):
    flat = []
    for o in objs:
        if isinstance(o, (list, tuple)): flat += [x for x in o if hasattr(x, "name")]
        elif hasattr(o, "name"): flat.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in flat}


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def rel(pts, n=20):
    """dense body-relative hand keys through [(t, (fwd, out, up))], so the hand rides his body as it turns"""
    out = []
    for k in range(n + 1):
        t = k / n
        for (t0, a), (t1, b) in zip(pts, pts[1:]):
            if t0 <= t <= t1:
                u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u)
                out.append((t, tuple(a[i] + (b[i] - a[i]) * u for i in range(3)))); break
    return out


def rod(s, name, keys, length=0.5, r=0.012, mat=None, top=None, side="R"):
    """a rod held by its top, its foot down at the ground (a soil probe, a stake, a flag pole)"""
    tm = _E(name)
    K.cyl(f"{name} shaft", (0, 0, -length / 2), r, length, mat or _mat("probe steel", "#8A9096", rough=0.3, metal=0.9), v=10, parent=tm)
    if top: top(tm)
    s.handle(tm, keys, side=side, back=None, both=False, under=0.0, lead=0.9)
    return tm


# ============================================================ 1: the field drops out beside the tractor


def hills(name="salinas hills", y0=60.0, y1=130.0, h=11.0, seed=3, tint="#B9A868"):
    m = FX.ph_mat("leafy_grass", scale=9.0, tint=tint, name=f"{name} grass", bump=1.0)
    def zf(x, y):
        u = (y - y0) / (y1 - y0)
        return h * max(0.0, min(1.0, u * 1.6)) * (0.45 + 0.75 * max(0.0, min(1.0, FX.fbm(x * 0.012, y * 0.02, seed=seed))))
    return FX.grid(name, -220, 220, y0, y1, zf, m, step=3.0)


def land(s, aid="leafy_grass", tint=GOLD, name="golden grass", scale=1.6, far=62.0, relief=0.05, seed=1):
    m = FX.ph_mat(aid, scale=scale, tint=tint, name=f"{name} mat", bump=1.3)
    return FX.grid(name, -60, 60, -8, far, lambda x, y: relief * (FX.fbm(x * 0.3, y * 0.3, seed=seed) - 0.5), m, step=0.5)


def blue(o, emit=0.9, col=BLUE):
    """the meat is NEON BLUE: the scan keeps its own light and dark, its colour becomes the dye's"""
    for x in [o] + list(o.children_recursive):
        if x.type != 'MESH': continue
        for sl in x.material_slots:
            m = sl.material
            if not m or not m.use_nodes: continue
            m = m.copy(); m.name = "neon blue " + m.name; sl.link = 'OBJECT'; sl.material = m
            nt = m.node_tree; b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if not b: continue
            src = b.inputs['Base Color']
            bw = nt.nodes.new('ShaderNodeRGBToBW'); add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'; add.inputs[1].default_value = 0.35
            mix = nt.nodes.new('ShaderNodeMixRGB'); mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1.0; mix.inputs[1].default_value = (*col, 1)
            if src.links: nt.links.new(src.links[0].from_socket, bw.inputs[0])
            else: bw.inputs[0].default_value = src.default_value
            nt.links.new(bw.outputs[0], add.inputs[0]); nt.links.new(add.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], src)
            if 'Emission Color' in b.inputs:
                nt.links.new(mix.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = emit
    return o


def pellets(s, p, n, t, seed=0, speed=0.5, spread=0.5, up=0.2, size=(0.012, 0.02), ground_z=0.0):
    m = _mat("bait pellet blue", "#1466F0", rough=0.5, emit=0.6)
    return s.debris(Vector(p), n, t, m, speed=speed, size=size, seed=seed, spread=spread, up=up, ground_z=ground_z)


def oaks(s, spots, seed=0):
    rnd = random.Random(seed); out = []
    for k, (u, d) in enumerate(spots):
        p = s.at(u, d); out.append(s.real("oak", at=(p.x, p.y, 0.0), yaw=rnd.uniform(0, 360), height=rnd.uniform(6.5, 9.5), pick=k, name=f"valley oak {k}"))
    return out


def yaw_to(a, b):
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x)) + 90


# ============================================================ 1: the gate drops behind the pig
def shot1():
    """FEELING: curiosity. TECHNIQUE: WIDE (about 0.15), a slow crane up. Blocking: Data small at frame left holding a
    rope; a round corral trap of wooden rails at frame centre-right with a steel gate held up over its gap, corn on the
    ground inside; golden hills and valley oaks behind. Performance: a wild pig trots in after the corn, Data hauls the
    rope down and the gate drops shut behind it in a puff of dust; the pig spins round; he looks at us."""
    s = D.Shot(globals(), "oak_hills_corral_trap_dawn")
    s.sky("dawn", sun_az=60, strength=1.0)
    s.hero(u=0.24, height=0.16, face_v=0.5, cam_h=0.6, yaw=30)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    land(s); hills(seed=4)
    oaks(s, [(0.05, D0 + 15), (0.95, D0 + 17), (0.5, D0 + 24), (1.25, D0 + 11), (-0.2, D0 + 22), (0.72, D0 + 34)], seed=2)
    g = s.at(0.64, D0 + 2.6); g = Vector((g.x, g.y, 0)); t0 = 0.5
    pen = s.at(0.64, D0 + 6.5)
    s.real("corral", at=(pen.x, pen.y, 0.0), yaw=math.degrees(yc), height=1.5, name="corral rails")
    gate = s.real("trap_gate", at=(g.x, g.y, 1.0), yaw=math.degrees(yc), height=1.6, name="trap gate")
    yg = math.degrees(gate.rotation_euler.z)
    s.move(gate, [(0.0, Vector((g.x, g.y, 1.0)), (0, 0, yg)), (t0, Vector((g.x, g.y, 1.0)), (0, 0, yg)), (t0 + 0.06, Vector((g.x, g.y, 0.0)), (0, 0, yg)), (1.0, Vector((g.x, g.y, 0.0)), (0, 0, yg))], by="hand", ease=False)
    stl = _mat("trap post steel", "#5B6066", rough=0.45, metal=0.8)
    for sgn in (-1, 1):
        tp = g + rt * (1.0 * sgn)
        K.cyl("trap gate post", (tp.x, tp.y, 1.0), 0.045, 2.0, stl, v=12)
    K.cyl("trap gate beam", (g.x, g.y, 2.0), 0.045, 2.1, stl, rot=(0, RAD(90), yc), v=12)
    c = g - fh * 1.55 + rt * 0.15
    for k in range(5):
        s.real("corn_cob", at=(c.x + 0.22 * math.cos(k * 1.3), c.y + 0.22 * math.sin(k * 1.3), 0.02), yaw=k * 70, height=0.25, name=f"corn cob {k}")
    out_p = g + fh * 3.2 + rt * 1.0; mid = g + fh * 0.4; inn = g - fh * 1.3 + rt * 0.1
    pig = s.real("boar", at=(out_p.x, out_p.y, 0.0), yaw=yaw_to(out_p, mid), height=1.0, name="wild pig")
    y1 = yaw_to(out_p, mid); y_in = yaw_to(mid, inn)
    s.move(pig, [(0.0, Vector((out_p.x, out_p.y, 0)), (0, 0, y1)), (0.26, Vector((mid.x, mid.y, 0)), (0, 0, y_in)), (0.44, Vector((inn.x, inn.y, 0)), (0, 0, y_in)),
                 (t0 + 0.05, Vector((inn.x, inn.y, 0)), (0, 0, y_in)), (t0 + 0.14, Vector((inn.x, inn.y, 0.12)), (0, 0, y_in + 110)), (t0 + 0.22, Vector((inn.x, inn.y, 0)), (0, 0, y_in + 100)), (1.0, Vector((inn.x, inn.y, 0)), (0, 0, y_in + 95))], by="self", ease=False)
    s.dust(Vector((g.x, g.y, 0.05)), t0 + 0.05, w=1.6, h=0.8, dur=1.6, col=(0.8, 0.72, 0.55), dens=1.2, seed=2.0); s.shake(t0 + 0.06, amp=0.02, dur=0.4)
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    grip = _E("rope grip")
    K.cyl("rope grip toggle", (0, 0, 0), 0.016, 0.12, _mat("rope toggle wood", "#8A6A3E", rough=0.6), rot=(RAD(90), 0, 0), v=10, parent=grip)
    s.handle(grip, rel([(0.0, (0.5, 0.7, 0.75)), (t0 - 0.08, (0.5, 0.7, 0.75)), (t0, (0.45, 0.75, -0.1)), (1.0, (0.45, 0.75, -0.1))], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    s.tether("trap rope", grip, Vector((g.x, g.y, 2.0)), r=0.012, m=_mat("hemp rope", "#B79A62", rough=0.8), sag=0.5)
    caused(s, gate, pig, grip)
    s.act([(0.03, "look", pig, 0.6), (0.05, "face", "determined"), (t0 + 0.1, "face", "pleased"), (0.86, "look", "lens", 1.0)])
    nm = ["golden grass", "salinas hills", "valley oak", "corral rails", "trap gate", "corn cob", "wild pig", "rope grip", "trap rope", "dust"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at dawn in golden oak hills Data hauls down a rope and the steel gate of a round corral trap drops shut behind a wild pig that has trotted in after the corn; the pig spins round inside",
              [grip, gate, pig], 0.1, 0.9, moves=[grip])
    s.crane(0.0, 1.0, 0.5)
    return s.done()


# ============================================================ 2: the ribs come out blue
def shot2():
    """FEELING: dread. TECHNIQUE: CLOSE (about 0.44), a slow push. Blocking: Data at frame left in a plank butcher shed;
    a pig carcass hangs from a steel rail at frame right, within his reach. Performance: he reaches into the carcass and
    pulls a rack of ribs out toward the lens: it is neon blue and lights his face; the carcass swings; he looks at us."""
    s = D.Shot(globals(), "ranch_butcher_shed_hanging_pig")
    s.room(floor="concrete_floor_worn_001", wall="weathered_planks", tint="", w=(-1.9, 2.6), d=(-3.6, 1.7), h=1.9, window=(-1.5, -0.7), sky="day", sun_az=-140, lamp=120.0, trim="#6B5A45")
    s.hero(u=0.3, height=0.44, face_v=0.52, yaw=26)
    rt, fh, yc = basis(s)
    t0 = 0.3
    hp = s.hand_point("R", (0.72, 0.8, 0.12), 0.0)
    cp = Vector((hp.x, hp.y, 0)) + fh * 0.1 + rt * 0.06
    car = s.real("hanging_carcass", at=(cp.x, cp.y, 0.3), yaw=math.degrees(yc) + 20, height=2.3, name="hanging pig")
    yk = math.degrees(car.rotation_euler.z)
    s.move(car, [(0.0, Vector((cp.x, cp.y, 0.3)), (0, 0, yk)), (t0, Vector((cp.x, cp.y, 0.3)), (0, 0, yk)), (t0 + 0.05, Vector((cp.x, cp.y, 0.3)), (5, 0, yk + 9)), (t0 + 0.13, Vector((cp.x, cp.y, 0.3)), (-3, 0, yk - 5)),
                 (t0 + 0.22, Vector((cp.x, cp.y, 0.3)), (2, 0, yk + 3)), (t0 + 0.32, Vector((cp.x, cp.y, 0.3)), (0, 0, yk)), (1.0, Vector((cp.x, cp.y, 0.3)), (0, 0, yk))], by="hand", ease=True)
    st = _mat("shed rail steel", "#70757B", rough=0.4, metal=0.9)
    K.cyl("meat rail", (cp.x, cp.y, 1.72), 0.025, 3.0, st, rot=(0, RAD(90), yc), v=12)
    K.cyl("meat hook", (cp.x, cp.y, 1.62), 0.01, 0.2, st, v=8)
    ribs = _E("blue ribs")
    rb = s.real("pork_slab", at=(0, 0, -0.08), yaw=90, height=0.3, name="blue rib rack"); rb.parent = ribs
    blue(rb, emit=1.2)
    s.appear(rb, t0 - 0.04)
    s.handle(ribs, rel([(0.0, (0.72, 0.8, 0.12)), (t0, (0.72, 0.8, 0.12)), (t0 + 0.16, (0.66, 0.3, 0.3)), (1.0, (0.66, 0.3, 0.3))], n=40), side="R", back=None, both=False, under=0.0, lead=1.1)
    s.glow(s.hand_point("R", (0.6, 0.3, 0.35), 0.0), power=14.0, col=(0.15, 0.4, 1.0), keys=[(0.0, 0.0), (t0, 0.0), (t0 + 0.16, 1.0), (1.0, 1.0)], r=0.2, name="blue meat glow")
    caused(s, car, ribs, rb)
    s.act([(0.03, "turn", 44), (0.04, "look", car, 0.6), (0.06, "face", "determined"), (t0 + 0.14, "look", ribs, 0.9), (t0 + 0.18, "face", "alarmed", 1.2), (0.84, "look", "lens", 1.0), (0.86, "face", "worried")])
    nm = ["hanging pig", "meat rail", "meat hook", "blue ribs", "blue rib rack", "room"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a plank butcher shed Data reaches into a hanging pig carcass and pulls out a rack of ribs: it is neon blue, and its glow lights his face while the carcass swings",
              [ribs, car], 0.12, 0.9, moves=[ribs])
    s.push(0.0, 1.0, to=s.hand_point("R", (0.66, 0.3, 0.3), 0.0), k=0.14)
    return s.done()


# ============================================================ 3: the lab pours out the answer
def shot3():
    """FEELING: curiosity. TECHNIQUE: MEDIUM (about 0.28), a slow orbit. Blocking: Data at frame left in a white lab; a
    steel table at frame centre-right with a white tray on it. Performance: he tips a steel pail over the tray and bright
    blue pellets pour out and pile up; he leans to look, then to us."""
    s = D.Shot(globals(), "wildlife_lab_steel_bench")
    s.room(floor="concrete_floor_02", wall="white_plaster_02", tint="#EEF2F3", w=(-2.0, 3.0), d=(-3.6, 2.2), h=1.8, window=(1.2, 2.6), sky="overcast", sun_az=-150, lamp=220.0, trim="#D5DBDD")
    s.hero(u=0.27, height=0.31, face_v=0.5, cam_h=0.8, yaw=24)
    rt, fh, yc = basis(s)
    hp = s.hand_point("R", (0.7, 0.75, 0.05), 0.0)
    tp = Vector((hp.x, hp.y, 0)) + rt * 0.25 + fh * 0.1
    top = hp.z - 0.03
    tb = s.real("steel_table", at=(tp.x, tp.y, 0.0), yaw=math.degrees(yc), height=top / D.U, name="lab table")
    tray = K.box("lab tray", (tp.x, tp.y, top + 0.012), (0.46, 0.32, 0.024), _mat("lab tray enamel", "#F4F6F6", rough=0.25), bev=0.008); tray.rotation_euler.z = yc
    t0 = 0.26
    pour = Vector((tp.x, tp.y, top + 0.3)) - rt * 0.08
    for k in range(6):
        pellets(s, pour, 22, t0 + 0.02 + k * 0.07, seed=30 + k, speed=0.35, spread=0.35, up=0.05, ground_z=top + 0.03)
    pile = K.sph("blue pellet pile", (tp.x, tp.y, top + 0.02), 0.09, _mat("bait pellet blue", "#1466F0", rough=0.5, emit=0.6), scale=(1.3, 1.0, 0.45))
    _keyscale(s, pile, [(0.0, (0.01, 0.01, 0.01)), (t0 + 0.04, (0.01, 0.01, 0.01)), (t0 + 0.5, (1.3, 1.0, 0.45)), (1.0, (1.3, 1.0, 0.45))])
    pe = _E("specimen pail")
    pl = s.real("pail", at=(0, 0, -0.14), yaw=0, height=0.26, name="steel pail"); pl.parent = pe
    s.handle(pe, rel([(0.0, (0.55, 0.6, 0.25)), (t0 - 0.1, (0.55, 0.6, 0.25)), (t0, (0.7, 0.72, 0.42)), (t0 + 0.5, (0.7, 0.72, 0.42)), (t0 + 0.62, (0.55, 0.6, 0.2)), (1.0, (0.55, 0.6, 0.2))], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    _keyrot(s, pl, [(0.0, (0, 0, 0)), (t0 - 0.08, (0, 0, 0)), (t0 + 0.02, (0, 115, 0)), (t0 + 0.5, (0, 125, 0)), (t0 + 0.62, (0, 0, 0)), (1.0, (0, 0, 0))])
    s.glow(Vector((tp.x, tp.y, top + 0.3)), power=6.0, col=(0.15, 0.4, 1.0), keys=[(0.0, 0.0), (t0, 0.0), (t0 + 0.4, 1.0), (1.0, 1.0)], r=0.2, name="blue pellet glow")
    caused(s, pe, pl, pile)
    s.act([(0.03, "turn", 40), (0.04, "look", tray, 0.6), (0.06, "face", "determined"), (t0 + 0.2, "face", "surprised", 1.0), (0.84, "look", "lens", 1.0), (0.86, "face", "worried")])
    for aid, u_, d_, sc_ in (("wooden_bookshelf_worn", 0.55, 2.05, 1.0), ("metal_toolbox", 0.95, 1.6, 1.0), ("cardboard_box_01", 0.1, 1.9, 1.0)):
        q = s.at(u_, Vector((s.C.x, s.C.y, 0)).length + d_); s.model(aid, at=(q.x, min(q.y, 1.95), 0.0), yaw=math.degrees(yc) + 180, scale=sc_, name=f"lab {aid}")
    nm = ["lab wooden", "lab metal", "lab cardboard", "lab table", "lab tray", "blue pellet pile", "specimen pail", "steel pail", "debris", "room"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a white lab Data tips a steel pail over a white tray on a steel table and bright blue pellets pour out of it and pile up",
              [pe, pile], 0.12, 0.9, moves=[pe])
    s.orbit(0.0, 1.0, 6)
    return s.done()


# ============================================================ 4: the bait, and who eats it
def shot4():
    """FEELING: unease. TECHNIQUE: MEDIUM-WIDE (about 0.19), a slow crane. Blocking: Data at frame left at the edge of
    a crop field, a black bait box on the ground in front of him; crop rows and golden hills behind. Performance: he
    pours blue bait from a bucket into the box; a wild pig trots up, shoulders him aside, tips the box and eats."""
    s = D.Shot(globals(), "lettuce_farm_edge_bait_station")
    s.sky("afternoon", sun_az=-50, strength=1.0)
    s.hero(u=0.3, height=0.19, face_v=0.5, cam_h=0.7, yaw=28)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    land(s, aid="brown_mud", tint="#7A6248", name="farm soil", scale=1.2); hills(seed=7)
    oaks(s, [(1.2, D0 + 16), (-0.1, D0 + 20), (0.6, D0 + 30)], seed=5)
    rnd = random.Random(4)
    for r in range(9):
        for k in range(16):
            p = s.at(-0.6 + k * 0.15, D0 + 1.6 + r * 0.9)
            s.model("calathea_orbifolia_01", at=(p.x + rnd.uniform(-0.05, 0.05), p.y, 0.0), yaw=rnd.uniform(0, 360), scale=rnd.uniform(0.8, 1.05), name=f"lettuce {r} {k}")
    hp = s.hand_point("R", (0.6, 0.8, -0.2), 0.0)
    bp = Vector((hp.x, hp.y, 0)) + rt * 0.2 + fh * 0.05
    box = _E("bait box", loc=(bp.x, bp.y, 0.0))
    bk = _mat("bait station black", "#1C1D1F", rough=0.5)
    K.box("bait box tray", (bp.x, bp.y, 0.05), (0.42, 0.3, 0.1), bk, bev=0.02, parent=box)
    K.box("bait box lid", (bp.x, bp.y + 0.14, 0.2), (0.42, 0.03, 0.26), bk, bev=0.01, parent=box)
    t0 = 0.14; t_pig = 0.5
    for k in range(4):
        pellets(s, Vector((bp.x, bp.y, 0.45)), 16, t0 + 0.03 + k * 0.06, seed=60 + k, speed=0.3, spread=0.3, up=0.05, ground_z=0.11)
    heap = K.sph("bait heap", (bp.x, bp.y, 0.1), 0.1, _mat("bait pellet blue", "#1466F0", rough=0.5, emit=0.6), scale=(1.5, 1.0, 0.5), parent=box)
    _keyscale(s, heap, [(0.0, (0.01, 0.01, 0.01)), (t0 + 0.05, (0.01, 0.01, 0.01)), (t0 + 0.32, (1.5, 1.0, 0.5)), (1.0, (1.5, 1.0, 0.5))])
    be = _E("bait bucket")
    bu = s.real("bucket", at=(0, 0, -0.16), yaw=0, height=0.3, name="steel bucket"); bu.parent = be
    s.handle(be, rel([(0.0, (0.5, 0.7, 0.0)), (t0 - 0.06, (0.5, 0.7, 0.0)), (t0, (0.62, 0.8, 0.12)), (t0 + 0.3, (0.62, 0.8, 0.12)), (t0 + 0.38, (0.45, 0.6, -0.05)), (1.0, (0.45, 0.6, -0.05))], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    _keyrot(s, bu, [(0.0, (0, 0, 0)), (t0 - 0.04, (0, 0, 0)), (t0 + 0.03, (0, 110, 0)), (t0 + 0.3, (0, 120, 0)), (t0 + 0.38, (0, 0, 0)), (1.0, (0, 0, 0))])
    far = s.at(1.25, D0 + 7.0); near = Vector((bp.x, bp.y, 0)) + rt * 0.75 + fh * 0.1
    yp = yaw_to(far, near)
    pig = s.real("boar", at=(far.x, far.y, 0.0), yaw=yp, name="wild pig")
    s.move(pig, [(0.0, Vector((far.x, far.y, 0)), (0, 0, yp)), (0.24, Vector((far.x, far.y, 0)), (0, 0, yp)), (t_pig, Vector((near.x, near.y, 0)), (0, 0, yp)), (t_pig + 0.08, Vector((near.x, near.y, 0)) - rt * 0.3, (6, 0, yp)),
                 (t_pig + 0.2, Vector((near.x, near.y, 0)) - rt * 0.28, (14, 0, yp)), (t_pig + 0.3, Vector((near.x, near.y, 0)) - rt * 0.28, (8, 0, yp)), (t_pig + 0.4, Vector((near.x, near.y, 0)) - rt * 0.28, (14, 0, yp)), (1.0, Vector((near.x, near.y, 0)) - rt * 0.28, (10, 0, yp))], by="self", ease=True)
    s.move(box, [(0.0, Vector((bp.x, bp.y, 0)), (0, 0, 0)), (t_pig + 0.06, Vector((bp.x, bp.y, 0)), (0, 0, 0)), (t_pig + 0.14, Vector((bp.x, bp.y, 0.03)) - rt * 0.1, (0, -55, 12)), (1.0, Vector((bp.x, bp.y, 0.03)) - rt * 0.1, (0, -55, 12))], by="self", ease=True)
    pellets(s, Vector((bp.x, bp.y, 0.15)) - rt * 0.15, 30, t_pig + 0.1, seed=77, speed=0.9, spread=0.8, up=0.5, size=(0.014, 0.022))
    caused(s, be, bu, heap, box, pig)
    s.act([(0.03, "look", box, 0.6), (0.05, "face", "determined"), (0.32, "look", pig, 0.8), (t_pig - 0.02, "face", "alarmed", 1.0), (t_pig, "step", (-0.22, -0.06), 0.6), (0.72, "look", pig, 0.8), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["farm soil", "salinas hills", "valley oak", "lettuce", "bait box", "bait heap", "bait bucket", "steel bucket", "wild pig", "debris"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at the edge of a crop field Data pours bright blue pellets from a bucket into a black bait box; a wild pig trots up, shoulders him aside, tips the box over and eats the spilled blue pellets",
              [be, heap, pig, box], 0.1, 0.92, moves=[be])
    s.crane(0.0, 1.0, 0.3)
    return s.done()


# ============================================================ 5: one burger in twelve
def shot5():
    """FEELING: unease (the question). TECHNIQUE: CLOSE (about 0.4), a slow orbit. Blocking: Data at frame left at a
    backyard grill at dusk, twelve burgers on it in rows; a picket fence and golden hills behind. Performance: he flips
    one burger with a spatula and it lands neon blue side up; a bear's head comes over the fence and takes it."""
    s = D.Shot(globals(), "backyard_grill_evening_bear")
    s.sky("dusk", sun_az=-120, strength=1.0)
    s.hero(u=0.27, height=0.4, face_v=0.5, cam_h=1.05, yaw=24)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    land(s, aid="leafy_grass", tint="#9DBB6C", name="back lawn", scale=1.4); hills(seed=11, tint="#A89A62")
    hp = s.hand_point("R", (0.7, 0.75, 0.1), 0.0)
    gp = Vector((hp.x, hp.y, 0)) + rt * 0.3 + fh * 0.12
    top = hp.z - 0.03
    gr = s.real("grill_open", at=(gp.x, gp.y, 0.0), yaw=math.degrees(yc), height=top / D.U / 0.62, name="backyard grill")
    burg = []
    for r in range(2):
        for k in range(6):
            p = Vector((gp.x, gp.y, top)) + rt * (-0.25 + k * 0.1) + fh * (-0.06 + r * 0.12)
            burg.append(s.real("burger", at=(p.x, p.y, top), yaw=k * 40, height=0.13, name=f"burger {r} {k}"))
    one = burg[1]; p1 = Vector(one.location)
    bl = s.real("burger", at=(p1.x, p1.y, top), yaw=30, height=0.13, name="blue burger"); blue(bl, emit=1.4)
    t0 = 0.3
    s.move(one, [(0.0, p1, (0, 0, 0)), (t0, p1, (0, 0, 0)), (t0 + 0.05, p1 + Vector((0, 0, 0.16)), (90, 0, 0))], by="hand", ease=False)
    s.appear(one, t0 + 0.05, show=False); s.appear(bl, t0 + 0.05)
    s.move(bl, [(0.0, p1 + Vector((0, 0, 0.16)), (90, 0, 0)), (t0 + 0.05, p1 + Vector((0, 0, 0.16)), (90, 0, 0)), (t0 + 0.1, p1, (180, 0, 0)), (0.74, p1, (180, 0, 0))], by="hand", ease=False)
    s.glow(p1 + Vector((0, 0, 0.12)), power=5.0, col=(0.15, 0.4, 1.0), keys=[(0.0, 0.0), (t0 + 0.05, 0.0), (t0 + 0.12, 1.0), (0.8, 1.0), (0.86, 0.0)], r=0.1, name="blue burger glow")
    s.glow(Vector((gp.x, gp.y, top - 0.1)), power=10.0, col=(1.0, 0.45, 0.12), r=0.2, name="coals glow")
    fx = gp + fh * 0.95 - rt * 2.6; fy = gp + fh * 0.95 + rt * 2.6; n = 11
    for k in range(n):
        p = Vector(fx).lerp(Vector(fy), k / (n - 1)); s.real("picket", at=(p.x, p.y, 0.0), yaw=math.degrees(yc), height=1.1, name=f"picket fence {k}")
    oaks(s, [(1.15, D0 + 12), (0.1, D0 + 16)], seed=8)
    bb = gp + fh * 1.45 + rt * 0.1; t_b = 0.6
    bear = s.real("bear", at=(bb.x, bb.y, -1.3), yaw=yaw_to(Vector(bb), p1), height=1.5, name="black bear")
    ybr = math.degrees(bear.rotation_euler.z); bf = (p1 - Vector(bb)); bf.z = 0; bf.normalize()
    s.move(bear, [(0.0, Vector((bb.x, bb.y, -1.3)), (0, 0, ybr)), (t_b, Vector((bb.x, bb.y, -1.3)), (0, 0, ybr)), (t_b + 0.12, Vector((bb.x, bb.y, 0.15)), (-40, 0, ybr)), (t_b + 0.22, Vector((bb.x, bb.y, 0.15)) + bf * 0.45, (-48, 0, ybr)), (t_b + 0.3, Vector((bb.x, bb.y, 0.15)) + bf * 0.2, (-40, 0, ybr)), (1.0, Vector((bb.x, bb.y, 0.15)) + bf * 0.15, (-38, 0, ybr))], by="self", ease=True)
    bl2 = s.real("burger", at=(p1.x, p1.y, top), yaw=30, height=0.13, name="blue burger taken"); blue(bl2, emit=1.4)
    s.appear(bl, 0.74, show=False); s.appear(bl2, 0.74)
    mouth = Vector((bb.x, bb.y, 0.0)) + bf * 1.15 + Vector((0, 0, 0.75))
    s.move(bl2, [(0.0, p1, (180, 0, 0)), (0.74, p1, (180, 0, 0)), (t_b + 0.22, mouth, (180, 0, 0)), (t_b + 0.3, mouth - bf * 0.3, (180, 0, 0)), (1.0, mouth - bf * 0.4, (180, 0, 0))], by="self", ease=True)
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    sp = _E("spatula")
    sx = s.real("spatula", at=(0, 0, -0.02), yaw=90, height=0.045, name="steel spatula"); sx.parent = sp
    s.handle(sp, rel([(0.0, (0.55, 0.6, 0.2)), (t0 - 0.1, (0.55, 0.6, 0.2)), (t0, (0.7, 0.72, 0.1)), (t0 + 0.05, (0.7, 0.72, 0.28)), (t0 + 0.14, (0.6, 0.6, 0.2)), (1.0, (0.6, 0.6, 0.2))], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    caused(s, sp, sx, one, bl, bl2, bear)
    s.act([(0.03, "look", one, 0.6), (0.05, "face", "pleased"), (t0 + 0.12, "face", "alarmed", 1.0), (t_b + 0.14, "look", bear, 0.9), (t_b + 0.16, "face", "alarmed", 1.0), (0.92, "look", "lens", 1.0), (0.94, "face", "worried")])
    nm = ["back lawn", "salinas hills", "valley oak", "backyard grill", "grill grate", "burger", "blue burger", "picket fence", "black bear", "spatula", "steel spatula"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at dusk at a backyard grill with twelve burgers Data flips one with a spatula and it lands neon blue side up among the brown ones; a bear's head comes over the picket fence and takes the blue burger",
              [sp, bl, bear, bl2], 0.12, 0.94, moves=[sp])
    s.orbit(0.0, 1.0, 6)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
