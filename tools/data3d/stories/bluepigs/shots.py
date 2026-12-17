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
GOLD = "#C9B26A"; BLUE = (0.03, 0.32, 1.0); NEON = (0.0, 0.42, 1.0)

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
    m = _mat("bait pellet blue", "#1466F0", rough=0.6, emit=0.25)
    return s.debris(Vector(p), n, t, m, speed=speed, size=size, seed=seed, spread=spread, up=up, ground_z=ground_z)


def oaks(s, spots, seed=0):
    rnd = random.Random(seed); out = []
    for k, (u, d) in enumerate(spots):
        p = s.at(u, d); out.append(s.real("oak", at=(p.x, p.y, 0.0), yaw=rnd.uniform(0, 360), height=rnd.uniform(6.5, 9.5), pick=k, name=f"valley oak {k}"))
    return out


def yaw_to(a, b):
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x)) + 90


def blue_inside(s, o, mode, keys, centre=(0, 0, 0), r=0.3, emit=1.3, col=BLUE, axis=(0, 0, 1), eye=(0, 0, 0), cap=9.0, neon=False):
    """THE BLUE IS IN THE MEAT (look 1: "a shapeless blue blob ... never where the line says it is"). The scan keeps
    its own texture; where the mask is, its colour is the dye's and it glows a little. mode "ball": inside r of
    `centre`, times the keyed value (0..1). mode "above": everything above the keyed height (world z)."""
    vals = []
    for x in [o] + list(o.children_recursive):
        if x.type != 'MESH': continue
        for sl in x.material_slots:
            m = sl.material
            if not m or not m.use_nodes: continue
            m = m.copy(); m.name = "blue inside " + m.name; sl.link = 'OBJECT'; sl.material = m
            nt = m.node_tree; b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if not b: continue
            N = nt.nodes.new; L = nt.links.new
            geo = N('ShaderNodeNewGeometry'); val = N('ShaderNodeValue'); vals.append(val)
            mr = N('ShaderNodeMapRange'); mr.clamp = True
            if mode == "ball":
                dist = N('ShaderNodeVectorMath'); dist.operation = 'DISTANCE'; dist.inputs[1].default_value = tuple(centre)
                L(geo.outputs['Position'], dist.inputs[0])
                mr.inputs[1].default_value = r * 0.5; mr.inputs[2].default_value = r; mr.inputs[3].default_value = 1.0; mr.inputs[4].default_value = 0.0
                L(dist.outputs['Value'], mr.inputs[0])
                mul = N('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L(mr.outputs[0], mul.inputs[0]); L(val.outputs[0], mul.inputs[1]); mask = mul.outputs[0]
            elif mode == "cone":
                # what the lens sees THROUGH a ring: inside the cone from the eye along `axis`, r = cos of its half angle
                sb = N('ShaderNodeVectorMath'); sb.operation = 'SUBTRACT'; sb.inputs[1].default_value = tuple(eye); L(geo.outputs['Position'], sb.inputs[0])
                nr = N('ShaderNodeVectorMath'); nr.operation = 'NORMALIZE'; L(sb.outputs[0], nr.inputs[0])
                dt = N('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; dt.inputs[1].default_value = tuple(axis); L(nr.outputs[0], dt.inputs[0])
                mr.inputs[1].default_value = r - 0.0015; mr.inputs[2].default_value = r + 0.0015; mr.inputs[3].default_value = 0.0; mr.inputs[4].default_value = 1.0
                L(dt.outputs['Value'], mr.inputs[0])
                mul = N('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L(mr.outputs[0], mul.inputs[0]); L(val.outputs[0], mul.inputs[1]); mask = mul.outputs[0]
            elif mode == "slit":
                # a CUT: a band r wide either side of the plane through `centre` with normal `axis`, from `cap` down to the keyed height
                sep = N('ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], sep.inputs[0])
                sub = N('ShaderNodeMath'); sub.operation = 'SUBTRACT'; L(sep.outputs['Z'], sub.inputs[0]); L(val.outputs[0], sub.inputs[1])
                mr.inputs[1].default_value = -0.02; mr.inputs[2].default_value = 0.02; mr.inputs[3].default_value = 0.0; mr.inputs[4].default_value = 1.0
                L(sub.outputs[0], mr.inputs[0])
                m2 = N('ShaderNodeMapRange'); m2.clamp = True; m2.inputs[1].default_value = cap - 0.03; m2.inputs[2].default_value = cap; m2.inputs[3].default_value = 1.0; m2.inputs[4].default_value = 0.0
                L(sep.outputs['Z'], m2.inputs[0])
                sb = N('ShaderNodeVectorMath'); sb.operation = 'SUBTRACT'; sb.inputs[1].default_value = tuple(centre); L(geo.outputs['Position'], sb.inputs[0])
                dt = N('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; dt.inputs[1].default_value = tuple(axis); L(sb.outputs[0], dt.inputs[0])
                ab = N('ShaderNodeMath'); ab.operation = 'ABSOLUTE'; L(dt.outputs['Value'], ab.inputs[0])
                m3 = N('ShaderNodeMapRange'); m3.clamp = True; m3.inputs[1].default_value = r * 0.75; m3.inputs[2].default_value = r; m3.inputs[3].default_value = 1.0; m3.inputs[4].default_value = 0.0
                L(ab.outputs[0], m3.inputs[0])
                a1 = N('ShaderNodeMath'); a1.operation = 'MULTIPLY'; L(mr.outputs[0], a1.inputs[0]); L(m2.outputs[0], a1.inputs[1])
                a2 = N('ShaderNodeMath'); a2.operation = 'MULTIPLY'; L(a1.outputs[0], a2.inputs[0]); L(m3.outputs[0], a2.inputs[1]); mask = a2.outputs[0]
            else:
                sep = N('ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], sep.inputs[0])
                sub = N('ShaderNodeMath'); sub.operation = 'SUBTRACT'; L(sep.outputs['Z'], sub.inputs[0]); L(val.outputs[0], sub.inputs[1])
                mr.inputs[1].default_value = -0.02; mr.inputs[2].default_value = 0.02; mr.inputs[3].default_value = 0.0; mr.inputs[4].default_value = 1.0
                L(sub.outputs[0], mr.inputs[0]); mask = mr.outputs[0]
            src = b.inputs['Base Color']
            if src.links: orig = src.links[0].from_socket
            else:
                rgb = N('ShaderNodeRGB'); rgb.outputs[0].default_value = src.default_value; orig = rgb.outputs[0]
            bw = N('ShaderNodeRGBToBW'); add = N('ShaderNodeMath'); add.operation = 'ADD'; add.inputs[1].default_value = 0.3
            tint = N('ShaderNodeMixRGB'); tint.blend_type = 'MULTIPLY'; tint.inputs[0].default_value = 1.0; tint.inputs[1].default_value = (*col, 1)
            add.inputs[1].default_value = 0.12
            L(orig, bw.inputs[0]); L(bw.outputs[0], add.inputs[0]); L(add.outputs[0], tint.inputs[2])
            mix = N('ShaderNodeMixRGB'); mix.blend_type = 'MIX'; L(mask, mix.inputs[0]); L(orig, mix.inputs[1]); L(tint.outputs[0], mix.inputs[2]); L(mix.outputs[0], src)
            if 'Emission Color' in b.inputs:
                em = N('ShaderNodeMath'); em.operation = 'MULTIPLY'; em.inputs[1].default_value = emit; L(mask, em.inputs[0])
                if neon:
                    nc = N('ShaderNodeRGB'); nc.outputs[0].default_value = (*col, 1); L(nc.outputs[0], b.inputs['Emission Color'])
                else: L(tint.outputs[0], b.inputs['Emission Color'])
                L(em.outputs[0], b.inputs['Emission Strength'])
    for val in vals:
        for t, v in keys:
            val.outputs[0].default_value = v; val.outputs[0].keyframe_insert("default_value", frame=D._F(s.T(t)))
    return o


def held(s, what, keys, height, at=(0, 0, 0), yaw=0, name=None, side="R", tilt=None, lead=0.9):
    """a real scanned tool in his hand, riding body-relative keys"""
    e = _E(name or what)
    m = s.real(what, at=at, yaw=yaw, height=height, name=f"{name or what} model"); m.parent = e
    if tilt: m.rotation_mode = 'XYZ'; m.rotation_euler = tuple(RAD(a) for a in tilt)
    s.handle(e, rel(keys, n=40), side=side, back=None, both=False, under=0.0, lead=lead)
    return e, m


# ============================================================ 1: the ring shows the blue inside
def shot1():
    """FEELING: curiosity. TECHNIQUE: MEDIUM (about 0.26), a slow push. Blocking: Data at frame left in golden oak
    hills at dawn; a wild pig side on at frame right. Performance: the pig trots up and stops; he lifts a scanner ring
    in front of its side and through the ring the pig's inside glows neon blue while the hide around it stays brown;
    he looks at us."""
    s = D.Shot(globals(), "oak_hills_corral_trap_dawn")
    s.sky("dawn", sun_az=60, strength=1.0)
    s.hero(u=0.26, height=0.26, face_v=0.44, cam_h=0.55, yaw=50)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    land(s); hills(seed=4, y0=40.0, y1=110.0, h=14.0)
    oaks(s, [(0.02, D0 + 9), (0.9, D0 + 11), (0.5, D0 + 16), (1.3, D0 + 8), (-0.25, D0 + 14), (0.7, D0 + 24)], seed=2)
    t0 = 0.34; t1 = 0.48; RR = 0.11
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    hold = (0.6, 0.95, -0.5)
    hp = s.hand_point("R", hold, t0)
    Pc = hp + Vector((0, 0, RR + 0.03))
    C = Vector(s.C); d = (Pc - C).normalized(); dh = Vector((d.x, d.y, 0)).normalized()
    ring = _E("scan ring")
    st = _mat("scan ring steel", "#2A2D33", rough=0.35, metal=0.9); cy = _mat("scan ring light", "#19B4FF", rough=0.4, emit=4.0)
    yawr = math.atan2(-dh.x, dh.y)
    for nm_, R_, r_, m_ in (("scan ring hoop", RR, 0.014, st), ("scan ring rim", RR - 0.016, 0.005, cy)):
        bpy.ops.mesh.primitive_torus_add(major_radius=R_, minor_radius=r_, major_segments=56, minor_segments=10)
        tr = bpy.context.object; tr.name = nm_; tr.data.materials.append(m_); tr.parent = ring; tr.location = (0, 0, RR + 0.03); tr.rotation_euler = (RAD(90), 0, yawr)
        for pl in tr.data.polygons: pl.use_smooth = True
    K.cyl("scan ring grip", (0, 0, -0.02), 0.014, 0.12, st, parent=ring, v=12)
    tall = min(0.74, max(0.5, Pc.z / 0.58))
    stand = Vector((Pc.x, Pc.y, 0)) + dh * 0.42 + rt * 0.52
    start = stand + rt * 1.5
    yp = yaw_to(start, stand)
    pig = s.real("boar", at=(start.x, start.y, 0.0), yaw=yp, height=tall / D.U, name="wild pig")
    print("RING", [round(v, 2) for v in Pc], "pig tall", round(tall, 2))
    s.move(pig, [(0.0, Vector((start.x, start.y, 0)), (0, 0, yp)), (0.22, Vector((stand.x, stand.y, 0)), (0, 0, yp)), (0.7, Vector((stand.x, stand.y, 0)), (0, 0, yp)), (0.78, Vector((stand.x, stand.y, 0)), (-5, 0, yp)), (1.0, Vector((stand.x, stand.y, 0)), (0, 0, yp))], by="self", ease=True)
    cosr = math.cos(math.atan((RR - 0.02) / (Pc - C).length))
    blue_inside(s, pig, "cone", [(0.0, 0.0), (t0, 0.0), (t1, 1.0), (1.0, 1.0)], eye=tuple(C), axis=tuple(d), r=cosr, emit=0.55, col=NEON)
    s.glow(Pc + dh * 0.2, power=8.0, col=(0.1, 0.5, 1.0), keys=[(0.0, 0.0), (t0, 0.0), (t1, 1.0), (1.0, 1.0)], r=0.15, name="blue pig glow")
    s.handle(ring, rel([(0.0, (0.74, 0.95, -0.7)), (t0 - 0.14, (0.74, 0.95, -0.7)), (t0, hold), (1.0, hold)], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    caused(s, pig, ring)
    s.act([(0.04, "look", pig, 0.6), (0.06, "face", "determined"), (t1 + 0.04, "face", "surprised", 1.2), (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    nm = ["golden grass", "salinas hills", "valley oak", "wild pig", "scan ring"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at dawn in golden oak hills a wild pig trots up and stops; Data lifts a scanner ring in front of its side and through the ring the pig's inside glows neon blue while the hide around it stays brown",
              [ring, pig], 0.1, 0.9, moves=[ring])
    s.push(0.0, 1.0, to=Pc, k=0.14)
    return s.done()


# ============================================================ 2: the knife opens it blue
def shot2():
    """FEELING: dread. TECHNIQUE: CLOSE (about 0.44), a slow push. Blocking: Data at frame left in a plank butcher shed;
    a split pig carcass hangs from a steel rail and fills the right of the frame. Performance: he draws a knife down the
    carcass and behind the blade the meat and fat are neon blue; he steps back; he looks at us."""
    s = D.Shot(globals(), "ranch_butcher_shed_hanging_pig")
    s.room(floor="concrete_floor_worn_001", wall="weathered_planks", tint="", w=(-1.9, 2.6), d=(-3.6, 1.7), h=1.9, window=(-1.5, -0.7), sky="day", sun_az=-140, lamp=120.0, trim="#6B5A45")
    s.hero(u=0.15, height=0.42, face_v=0.48, yaw=46)
    rt, fh, yc = basis(s)
    t0 = 0.28; t1 = 0.74
    hp = s.hand_point("R", (0.72, 0.8, 0.12), 0.0)
    cp = Vector((hp.x, hp.y, 0)) + fh * 0.14 + rt * 0.1
    car = s.real("hanging_carcass", at=(cp.x, cp.y, 0.3), yaw=math.degrees(yc) + 20, height=2.3, name="hanging pig")
    z_top = s.hand_point("R", (0.6, 0.8, 0.6), 0.0).z; z_bot = s.hand_point("R", (0.6, 0.8, -0.25), 0.0).z
    st = _mat("shed rail steel", "#70757B", rough=0.4, metal=0.9)
    K.cyl("meat rail", (cp.x, cp.y, 1.74), 0.025, 3.4, st, rot=(0, RAD(90), yc), v=12)
    s.glow(Vector((cp.x, cp.y, 0.9)) - fh * 0.5 - rt * 0.1, power=12.0, col=(0.15, 0.4, 1.0), keys=[(0.0, 0.0), (t0, 0.0), (t1, 1.0), (1.0, 1.0)], r=0.25, name="blue meat glow")
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    ka = s.hand_point("R", (0.66, 0.8, 0.6), t0); kb = s.hand_point("R", (0.66, 0.8, -0.25), t1); kc = (ka + kb) / 2
    vd = Vector((kc.x - s.C.x, kc.y - s.C.y, 0)).normalized()
    blue_inside(s, car, "slit", [(0.0, ka.z + 0.5), (t0, ka.z + 0.5), (t1, kb.z - 0.1), (1.0, kb.z - 0.1)], centre=tuple(kc + rt * 0.26), axis=(-vd.y, vd.x, 0),
                r=0.2, cap=ka.z + 0.5, emit=0.45, col=NEON)
    kn, km = held(s, "knife", [(0.0, (0.5, 0.5, 0.0)), (t0 - 0.12, (0.5, 0.5, 0.0)), (t0, (0.66, 0.8, 0.6)), (t1, (0.66, 0.8, -0.25)), (t1 + 0.12, (0.5, 0.55, -0.2)), (1.0, (0.5, 0.55, -0.2))], height=0.36, name="butcher knife", lead=1.1)
    caused(s, car, kn, km)
    s.act([(0.04, "look", car, 0.6), (0.06, "face", "determined"), (t0 + 0.2, "face", "alarmed", 1.2), (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    nm = ["hanging pig", "meat rail", "butcher knife", "room"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a plank butcher shed Data draws a knife down a hanging pig carcass and the cut it leaves opens neon blue from top to bottom while the skin either side stays pink",
              [kn, car], 0.12, 0.9, moves=[kn])
    s.push(0.0, 1.0, to=Vector((cp.x, cp.y, 0.9)) + rt * 0.5, k=0.07)
    return s.done()


# ============================================================ 3: the stomach spills the answer
PIG_ROLL = 90; PIG_YAW = 90; PIG_Z = 0.14


def shot3():
    """FEELING: curiosity. TECHNIQUE: MEDIUM (about 0.3), a slow orbit. Blocking: Data at frame left in a white lab; a
    wild pig lies on a steel table at frame centre-right, a white tray in front of it. Performance: he draws a knife
    along its belly, the cut shows neon blue and a heap of blue pellets pours out onto the tray; he looks at us."""
    s = D.Shot(globals(), "wildlife_lab_steel_bench")
    s.room(floor="concrete_floor_02", wall="white_plaster_02", tint="#EEF2F3", w=(-2.0, 3.0), d=(-3.6, 2.2), h=1.8, window=(1.2, 2.6), sky="overcast", sun_az=-150, lamp=220.0, trim="#D5DBDD")
    s.hero(u=0.24, height=0.3, face_v=0.5, cam_h=0.9, yaw=40)
    rt, fh, yc = basis(s)
    hp = s.hand_point("R", (0.7, 0.75, 0.05), 0.0)
    tp = Vector((hp.x, hp.y, 0)) + rt * 0.22 + fh * 0.06
    top = hp.z - 0.04
    tb = s.real("steel_table", at=(tp.x, tp.y, 0.0), yaw=math.degrees(yc), height=top / D.U, name="lab table")
    tray = K.box("lab tray", (tp.x, tp.y, top + 0.012), (0.5, 0.36, 0.024), _mat("lab tray enamel", "#F4F6F6", rough=0.25), bev=0.008); tray.rotation_euler.z = yc
    t0 = 0.26
    for aid, u_, d_ in (("wooden_bookshelf_worn", 0.6, 2.05), ("metal_toolbox", 0.95, 1.6), ("cardboard_box_01", 0.1, 1.9)):
        q = s.at(u_, Vector((s.C.x, s.C.y, 0)).length + d_); s.model(aid, at=(q.x, min(q.y, 1.95), 0.0), yaw=math.degrees(yc) + 180, scale=1.0, name=f"lab {aid}")
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    cut0 = (0.62, 0.72, 0.16); cut1 = (0.62, 0.9, 0.16)
    hk = s.hand_point("R", cut1, t0)
    pp = Vector((hk.x, hk.y, 0)) + rt * 0.3 + fh * 0.16
    pg = s.real("boar", at=(pp.x, pp.y, top + PIG_Z), yaw=math.degrees(yc) + PIG_YAW, height=0.5 / D.U, name="lab pig")
    pg.rotation_mode = 'XYZ'; pg.rotation_euler = (0, RAD(PIG_ROLL), pg.rotation_euler.z)
    belly = Vector((hk.x, hk.y, hk.z - 0.04)) + rt * 0.12 + fh * 0.08
    blue_inside(s, pg, "ball", [(0.0, 0.0), (t0, 0.0), (t0 + 0.1, 1.0), (1.0, 1.0)], centre=tuple(belly), r=0.15, emit=0.7, col=NEON, neon=True)
    tc = Vector((hk.x, hk.y, 0)) + rt * 0.14 - fh * 0.16
    tray.location = (tc.x, tc.y, top + 0.012)
    kn, km = held(s, "knife", [(0.0, (0.5, 0.55, 0.3)), (t0 - 0.14, (0.5, 0.55, 0.3)), (t0 - 0.06, cut0), (t0 + 0.04, cut1), (t0 + 0.16, (0.5, 0.6, 0.3)), (1.0, (0.5, 0.6, 0.3))], height=0.3, name="lab knife", lead=1.1)
    for k in range(10):
        pellets(s, Vector((tc.x, tc.y, belly.z + 0.02)) + rt * ((k % 5 - 2) * 0.08) + fh * ((k // 5 - 0.5) * 0.14), 14, t0 + 0.06 + k * 0.05, seed=30 + k, speed=0.25, spread=0.5, up=0.02, size=(0.04, 0.058), ground_z=top + 0.045)
    s.glow(Vector((tc.x, tc.y, top + 0.3)), power=5.0, col=(0.15, 0.4, 1.0), keys=[(0.0, 0.0), (t0, 0.0), (t0 + 0.4, 1.0), (1.0, 1.0)], r=0.2, name="blue pellet glow")
    caused(s, kn, km, pg)
    s.act([(0.04, "look", pg, 0.6), (0.06, "face", "determined"), (t0 + 0.2, "face", "surprised", 1.0), (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    nm = ["lab wooden", "lab metal", "lab cardboard", "lab table", "lab tray", "lab pig", "lab knife", "debris", "room"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a white lab a wild pig lies on a steel table; Data draws a knife along its belly, the cut shows neon blue, and a heap of chunky bright blue pellets pours out of it onto a white tray",
              [kn, pg], 0.12, 0.9, moves=[kn])
    s.orbit(0.0, 1.0, 6)
    return s.done()


# ============================================================ 4: the bait, and who eats it
def shot4():
    """FEELING: unease. TECHNIQUE: WIDE (about 0.16), then the lens pushes in on the bait. Blocking: Data at frame left
    at the edge of a crop field, a black bait box with a yellow RAT POISON label in front of him. Performance: he pours
    blue bait from a bucket into the box; a rat sniffs it and runs; a wild pig charges up, knocks the box over with its
    snout and eats the spilled pellets."""
    s = D.Shot(globals(), "lettuce_farm_edge_bait_station")
    s.sky("afternoon", sun_az=-50, strength=1.0)
    s.hero(u=0.3, height=0.16, face_v=0.52, cam_h=0.75, yaw=28)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    land(s, aid="brown_mud", tint="#7A6248", name="farm soil", scale=1.2); hills(seed=7, y0=40.0, y1=110.0, h=14.0)
    oaks(s, [(1.2, D0 + 12), (-0.1, D0 + 15), (0.6, D0 + 22), (0.35, D0 + 30)], seed=5)
    rnd = random.Random(4)
    for r in range(10):
        for k in range(18):
            p = s.at(-0.7 + k * 0.14, D0 + 1.3 + r * 0.8)
            s.model("calathea_orbifolia_01", at=(p.x + rnd.uniform(-0.05, 0.05), p.y, 0.0), yaw=rnd.uniform(0, 360), scale=rnd.uniform(1.0, 1.3), name=f"lettuce {r} {k}")
    hp = s.hand_point("R", (0.6, 0.8, -0.2), 0.0)
    bp = Vector((hp.x, hp.y, 0)) + rt * 0.22 - fh * 0.05
    box = _E("bait box", loc=(bp.x, bp.y, 0.0))
    bk = _mat("bait station black", "#1C1D1F", rough=0.5); yl = _mat("warning label yellow", "#F2C81E", rough=0.5); ink = _mat("warning label ink", "#111111", rough=0.6)
    K.box("bait box tray", (bp.x, bp.y, 0.06), (0.5, 0.34, 0.12), bk, bev=0.02, parent=box)
    K.box("bait box lid", (bp.x + fh.x * 0.17, bp.y + fh.y * 0.17, 0.26), (0.5, 0.03, 0.3), bk, bev=0.01, parent=box).rotation_euler.z = yc
    lb = K.box("bait box label", (bp.x + fh.x * 0.15, bp.y + fh.y * 0.15, 0.27), (0.42, 0.006, 0.2), yl, bev=0.002, parent=box); lb.rotation_euler.z = yc
    for body, dz, sz in (("RAT", 0.045, 0.085), ("POISON", -0.045, 0.085)):
        K.text("bait box label text", body, (bp.x + fh.x * 0.144, bp.y + fh.y * 0.144, 0.27 + dz - 0.03), sz, (RAD(90), 0, yc), ink, extrude=0.002, parent=box)
    t0 = 0.1; t_rat = 0.3; t_pig = 0.52
    for k in range(4):
        pellets(s, Vector((bp.x, bp.y, 0.42)), 16, t0 + 0.03 + k * 0.05, seed=60 + k, speed=0.25, spread=0.25, up=0.02, size=(0.024, 0.036), ground_z=0.13)
    s.act([(0.02, "step", (0.06, -0.14), 0.9)])
    be = _E("bait bucket")
    bu = s.real("bucket", at=(0, 0, -0.16), yaw=0, height=0.3, name="steel bucket"); bu.parent = be
    s.handle(be, rel([(0.0, (0.5, 0.7, 0.0)), (t0 - 0.06, (0.5, 0.7, 0.0)), (t0, (0.62, 0.8, 0.12)), (t0 + 0.24, (0.62, 0.8, 0.12)), (t0 + 0.32, (0.45, 0.6, -0.05)), (1.0, (0.45, 0.6, -0.05))], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    _keyrot(s, bu, [(0.0, (0, 0, 0)), (t0 - 0.04, (0, 0, 0)), (t0 + 0.03, (0, 110, 0)), (t0 + 0.24, (0, 120, 0)), (t0 + 0.32, (0, 0, 0)), (1.0, (0, 0, 0))])
    r0 = Vector((bp.x, bp.y, 0)) + rt * 1.6 - fh * 0.3; r1 = Vector((bp.x, bp.y, 0)) + rt * 0.42 - fh * 0.12
    yr = yaw_to(r0, r1)
    rat = s.real("rat", at=(r0.x, r0.y, 0.0), yaw=yr, height=0.1, name="field rat")
    s.move(rat, [(0.0, r0, (0, 0, yr)), (0.14, r0, (0, 0, yr)), (t_rat, r1, (0, 0, yr)), (t_rat + 0.08, r1, (0, 0, yr)), (t_rat + 0.12, r1, (0, 0, yr + 170)), (t_rat + 0.24, r0 + rt * 2.5, (0, 0, yr + 180)), (1.0, r0 + rt * 2.5, (0, 0, yr + 180))], by="self", ease=False)
    far = s.at(1.3, D0 + 5.0); far = Vector((far.x, far.y, 0)); near = Vector((bp.x, bp.y, 0)) + rt * 0.78 - fh * 0.05
    yp = yaw_to(far, near)
    pig = s.real("boar", at=(far.x, far.y, 0.0), yaw=yp, height=1.05, name="wild pig")
    eat = near - rt * 0.34 - fh * 0.06
    s.move(pig, [(0.0, far, (0, 0, yp)), (0.36, far, (0, 0, yp)), (t_pig, near, (0, 0, yp)), (t_pig + 0.06, eat, (10, 0, yp)),
                 (t_pig + 0.16, eat, (24, 0, yp)), (t_pig + 0.24, eat, (14, 0, yp)), (t_pig + 0.32, eat, (24, 0, yp)), (t_pig + 0.4, eat, (15, 0, yp)), (1.0, eat, (24, 0, yp))], by="self", ease=True)
    s.move(box, [(0.0, Vector((bp.x, bp.y, 0)), (0, 0, 0)), (t_pig + 0.04, Vector((bp.x, bp.y, 0)), (0, 0, 0)), (t_pig + 0.12, Vector((bp.x, bp.y, 0.04)) + rt * 0.04 + fh * 0.1, (0, -55, 10)), (1.0, Vector((bp.x, bp.y, 0.04)) + rt * 0.04 + fh * 0.1, (0, -55, 10))], by="self", ease=True)
    pellets(s, Vector((bp.x, bp.y, 0.14)) + rt * 0.1 - fh * 0.1, 260, t_pig + 0.08, seed=77, speed=0.8, spread=0.8, up=0.3, size=(0.04, 0.06))
    s.dust(Vector((near.x, near.y, 0.05)), t_pig, w=0.8, h=0.4, dur=1.2, col=(0.6, 0.5, 0.4), dens=0.9, seed=4.0)
    caused(s, be, bu, box, pig, rat)
    s.act([(0.03, "look", box, 0.6), (0.05, "face", "determined"), (t_rat, "look", rat, 0.7), (t_pig - 0.03, "face", "alarmed", 1.0), (t_pig + 0.04, "look", box, 0.5), (0.9, "look", "lens", 1.0), (0.92, "face", "worried")])
    nm = ["farm soil", "salinas hills", "valley oak", "lettuce", "bait box", "bait bucket", "steel bucket", "wild pig", "field rat", "debris", "dust"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at the edge of a crop field Data pours bright blue pellets from a bucket into a black bait box labelled RAT POISON; a rat sniffs it and runs off; a wild pig charges up, knocks the box over with its snout and eats the spilled blue pellets",
              [be, rat, pig, box], 0.08, 0.92, moves=[be])
    s.push(0.1, 0.52, to=Vector((bp.x, bp.y, 0.3)) + rt * 0.15, k=0.5)
    return s.done()


# ============================================================ 5: one chop in a dozen
def shot5():
    """FEELING: unease (the question). TECHNIQUE: MEDIUM-CLOSE (about 0.36), a slow push to the grill. Blocking: Data
    at frame left at a backyard grill at dusk, a dozen identical pork chops on it in a grid, a white card on the open
    lid reading 1 IN 12. Performance: he flips one chop with a spatula and the side that lands up is neon blue among eleven normal ones;
    he looks at it, then at us."""
    s = D.Shot(globals(), "backyard_grill_evening_bear")
    s.sky("dusk", sun_az=-120, strength=1.0)
    s.hero(u=0.14, height=0.3, face_v=0.46, cam_h=1.3, yaw=26)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    land(s, aid="leafy_grass", tint="#9DBB6C", name="back lawn", scale=1.4); hills(seed=11, tint="#A89A62")
    hp = s.hand_point("R", (0.7, 0.75, 0.1), 0.0)
    gp = Vector((hp.x, hp.y, 0)) + rt * 0.3 + fh * 0.12
    top = hp.z - 0.03
    gr = s.real("grill_open", at=(gp.x, gp.y, 0.0), yaw=math.degrees(yc), height=top / D.U / 0.62, name="backyard grill")
    chops = []
    for r in range(3):
        for k in range(4):
            p = Vector((gp.x, gp.y, top)) + rt * (-0.25 + k * 0.165) + fh * (-0.1 + r * 0.1)
            chops.append(s.real("pork_slab", at=(p.x, p.y, top), yaw=math.degrees(yc), height=0.085, name=f"pork chop {r} {k}"))
    one = chops[5]; p1 = Vector(one.location); y1 = math.degrees(one.rotation_euler.z)
    t0 = 0.34; up1 = p1 + Vector((0, 0, 0.17))
    bl = s.real("pork_slab", at=(p1.x, p1.y, top), yaw=math.degrees(yc), height=0.085, name="blue pork chop"); blue(bl, emit=0.6, col=NEON)
    s.move(one, [(0.0, p1, (0, 0, y1)), (t0, p1, (0, 0, y1)), (t0 + 0.06, up1, (90, 0, y1))], by="hand", ease=False)
    s.appear(one, t0 + 0.06, show=False); s.appear(bl, t0 + 0.06)
    s.move(bl, [(0.0, up1, (90, 0, y1)), (t0 + 0.06, up1, (90, 0, y1)), (t0 + 0.12, p1 + Vector((0, 0, 0.03)), (180, 0, y1)), (1.0, p1 + Vector((0, 0, 0.03)), (180, 0, y1))], by="hand", ease=False)
    s.glow(p1 + Vector((0, 0, 0.14)), power=4.0, col=(0.1, 0.45, 1.0), keys=[(0.0, 0.0), (t0 + 0.06, 0.0), (t0 + 0.14, 1.0), (1.0, 1.0)], r=0.1, name="blue chop glow")
    s.glow(Vector((gp.x, gp.y, top - 0.1)), power=10.0, col=(1.0, 0.45, 0.12), r=0.2, name="coals glow")
    card = Vector((gp.x, gp.y, top + 0.17)) + fh * 0.19 + rt * 0.02
    cb = K.box("grill card", tuple(card), (0.34, 0.006, 0.13), _mat("grill card white", "#F5F5F0", rough=0.6), bev=0.002); cb.rotation_euler.z = yc
    K.text("grill card text", "1 IN 12", tuple(card - fh * 0.006 + Vector((0, 0, -0.035))), 0.085, (RAD(90), 0, yc), _mat("warning label ink", "#111111", rough=0.6), extrude=0.002)
    fx = gp + fh * 1.6 - rt * 3.0; fy = gp + fh * 1.6 + rt * 3.0; n = 12
    for k in range(n):
        p = Vector(fx).lerp(Vector(fy), k / (n - 1)); s.real("picket", at=(p.x, p.y, 0.0), yaw=math.degrees(yc), height=1.1, name=f"picket fence {k}")
    oaks(s, [(1.15, D0 + 9), (0.1, D0 + 12), (0.62, D0 + 15)], seed=8)
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    sp, sx = held(s, "spatula", [(0.0, (0.55, 0.6, 0.2)), (t0 - 0.1, (0.55, 0.6, 0.2)), (t0, (0.7, 0.72, 0.1)), (t0 + 0.06, (0.7, 0.72, 0.3)), (t0 + 0.16, (0.6, 0.6, 0.2)), (1.0, (0.6, 0.6, 0.2))], height=0.045, at=(0, 0, -0.02), yaw=90, name="spatula")
    caused(s, sp, sx, one, bl)
    s.act([(0.03, "look", one, 0.6), (0.05, "face", "pleased"), (t0 + 0.14, "face", "alarmed", 1.2), (0.6, "look", bl, 0.8), (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    nm = ["back lawn", "salinas hills", "valley oak", "backyard grill", "grill card", "pork chop", "blue pork chop", "picket fence", "spatula"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at dusk at a backyard grill with a dozen identical pork chops in a grid, under a card on the lid that reads 1 IN 12, Data flips one chop with a spatula and the side that lands up is neon blue among eleven that look normal",
              [sp, bl], 0.12, 0.92, moves=[sp])
    s.push(0.0, 1.0, to=Vector((gp.x, gp.y, top)) + rt * 0.4, k=0.07)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
