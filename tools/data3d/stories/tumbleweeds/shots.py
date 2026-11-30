"""the Utah tumbleweed burial (South Jordan and Eagle Mountain, 2-5 March 2024): a daily-pipeline short staged with
store/director.py. Five beats, five BUILT places, one locked lens each. In every beat a tumbleweed is in Data's hands
or they are rolling at him, and the last beat is an event: what they dropped comes up green round his feet."""
import math, random
import bpy
from mathutils import Vector, Quaternion
import director as D

R0 = 0.3 * D.U * 1.9          # a tumbleweed's radius: waist-high to him, as the big ones were


def _mat(name, col, rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        if k in b.inputs: b.inputs[k].default_value = v
    return m


def _straw(name="tumbleweed straw", a=(0.56, 0.42, 0.2), b_=(0.8, 0.68, 0.42)):
    """dry straw, each plant its own shade between two tans (never one flat colour over a heap of them)"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = _mat(name, a, 0.85); nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    oi = nt.nodes.new("ShaderNodeObjectInfo"); ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*a, 1); ramp.color_ramp.elements[1].color = (*b_, 1)
    nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


_MESH = {}
def _weed_mesh(seed=0, twigs=150):
    """one tumbleweed of radius 1: stiff twigs that leave a small heart, fork and curl round to a ball you can see through"""
    if seed in _MESH: return _MESH[seed]
    rnd = random.Random(1000 + seed)
    cu = bpy.data.curves.new(f"tumbleweed curve {seed}", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.016; cu.bevel_resolution = 0
    for k in range(twigs):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        ax = d.cross(Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))).normalized()
        n = 7; sp = cu.splines.new('POLY'); sp.points.add(n - 1); curl = rnd.uniform(0.5, 1.5) * rnd.choice((-1, 1)); L = rnd.uniform(0.82, 1.0)
        for i in range(n):
            u = i / (n - 1); q = Quaternion(ax, curl * u * u)
            p = (q @ d) * (0.08 + (L - 0.08) * u ** 0.75) + Vector((rnd.gauss(0, 0.02), rnd.gauss(0, 0.02), rnd.gauss(0, 0.02)))
            sp.points[i].co = (p.x, p.y, p.z * 0.9, 1.0); sp.points[i].radius = 1.0 - 0.6 * u
    o = bpy.data.objects.new("tumbleweed build", cu); bpy.context.collection.objects.link(o)
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.name = f"tumbleweed {seed}"
    bpy.data.objects.remove(o); bpy.data.curves.remove(cu)
    _MESH[seed] = me
    return me


_N = [0]
def weed(p, r=R0, seed=None, mat=None, name=None):
    """a tumbleweed at p (its centre)"""
    _N[0] += 1; seed = _N[0] if seed is None else seed; rnd = random.Random(seed)
    o = bpy.data.objects.new(name or f"tumbleweed {_N[0]}", _weed_mesh(seed % 4)); bpy.context.collection.objects.link(o)
    o.location = p; o.scale = (r, r, r); o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = Quaternion(Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized(), rnd.uniform(0, 6.28))
    o.material_slots and None
    if not o.data.materials: o.data.materials.append(_straw())
    if mat is not None:
        o.material_slots[0].link = 'OBJECT'; o.material_slots[0].material = mat
    return o


def roll(s, o, a, b, t0, t1, hops=3.0, hop=0.22, r=None):
    """the wind rolls it over the ground from a to b between t0 and t1: it turns as far as it travels, and bounces"""
    r = r or o.scale.x; a, b = Vector((a[0], a[1], 0.0)), Vector((b[0], b[1], 0.0))
    fa, fb = D._F(s.T(t0)), D._F(s.T(t1)); dv = b - a; dist = dv.length; dn = dv.normalized()
    ax = Vector((-dn.y, dn.x, 0)); q0 = o.rotation_quaternion.copy()
    for f in sorted({1} | set(range(fa, fb + 1))):
        u = max(0.0, min(1.0, (f - fa) / max(1, fb - fa)))
        o.location = a + dv * u + Vector((0, 0, r * 0.92 + hop * abs(math.sin(math.pi * hops * u)))); o.keyframe_insert("location", frame=f)
        o.rotation_quaternion = Quaternion(ax, dist * u / r) @ q0; o.keyframe_insert("rotation_quaternion", frame=f)
    return o


def toss(s, o, a, b, t0, t1, up=0.8):
    """it leaves his hand at a and lands at b on a thrown arc"""
    a, b = Vector(a), Vector(b); fa, fb = D._F(s.T(t0)), D._F(s.T(t1)); q0 = o.rotation_quaternion.copy()
    for f in range(fa, fb + 1):
        u = (f - fa) / max(1, fb - fa)
        o.location = a.lerp(b, u) + Vector((0, 0, up * 4 * u * (1 - u))); o.keyframe_insert("location", frame=f)
        o.rotation_quaternion = Quaternion(Vector((1, 0.3, 0)).normalized(), 3.0 * u) @ q0; o.keyframe_insert("rotation_quaternion", frame=f)


def heap(c, w, depth, h, n, seed=0, r=(0.8, 1.15), toward=(0, -1)):
    """a drift of them against a wall: c is the foot of the wall's middle, w along it, `depth` out from it (toward),
    h high at the wall and sloping to nothing"""
    rnd = random.Random(seed); c = Vector(c); tw = Vector((toward[0], toward[1], 0)).normalized(); al = Vector((-tw.y, tw.x, 0)); out = []
    for k in range(n):
        d = rnd.uniform(0, 1) ** 1.4 * depth; top = h * (1 - d / depth) ** 0.8; rr = R0 * rnd.uniform(*r)
        z = rr * 0.9 + rnd.uniform(0, 1) * max(0.0, top - rr)
        out.append(weed(c + al * rnd.uniform(-w / 2, w / 2) + tw * d + Vector((0, 0, z)), rr, seed=seed * 131 + k))
    return out


def _top(s, o):
    import compose as _c
    cs = [Vector(c) for c in _c.corners(s.parts(o))]
    return sum(cs, Vector()) / len(cs), max(c.z for c in cs)


def _dusty(s, n=10, seed=0, t=(0.0, 0.9), xs=(-6, 6), ys=(2, 9)):
    """the wind is seen: dust lifts off the ground all through the beat"""
    rnd = random.Random(seed)
    for k in range(n):
        s.dust(Vector((rnd.uniform(*xs), rnd.uniform(*ys), 0.15)), t[0] + (t[1] - t[0]) * k / n, w=rnd.uniform(1.2, 2.4), h=rnd.uniform(0.6, 1.2), dur=2.2, col=(0.78, 0.7, 0.56), dens=0.8, seed=seed * 9 + k)


def shot1():
    """the street: three houses in a row, each buried past its front door; the drift beside him is over his head, and more roll onto it"""
    s = D.Shot(globals(), "buried_street"); s.sky("day", sun_az=50); s.ground("lawn", area=(-16, 16, -6, 30), relief=0.03)
    s.hero(u=0.2, height=0.36, face_v=0.34, cam_h=0.5)
    walls = []
    for k, (x, wall_, roof_, door_) in enumerate(((-4.6, "#D9CDB4", "#6B4A3A", "#B5332E"), (0.4, "#B9C4C9", "#4C4F55", "#2E5E8C"), (5.4, "#C9B79A", "#5A3A30", "#B5332E"))):
        s.kit("house", loc=(x, 8.6, 0), yaw=0, seed=51 + k, storeys=1, base=0.3, w=4.2, d=3.0, wall=wall_, roof=roof_, door=door_, weather=0.25)
        walls += heap((x, 7.05, 0), 4.6, 2.6, 1.55, 85, seed=1 + k, r=(0.85, 1.2))
    near = heap((1.75, 1.6, 0), 2.6, 1.9, 1.45, 50, seed=8, r=(0.8, 1.1))                 # the drift he stands against: over his head
    rnd = random.Random(3); rolls = []
    for k in range(10):
        o = weed((0, 0, 0), R0 * rnd.uniform(0.8, 1.1)); t = 0.0 + 0.085 * k; y = rnd.uniform(3.0, 6.2)
        roll(s, o, (-9 - rnd.uniform(0, 2), y), (rnd.uniform(-5, 6), 6.6 + rnd.uniform(-0.3, 0.2)), t, t + 0.32, hops=rnd.uniform(3, 5)); rolls.append(o)
    mine = weed((0, 0, 0), R0 * 0.55, seed=77, name="the one he catches")
    hold = (0.9, 0.5, -0.75); hp = s.hand_point("R", hold, 0.3) + Vector((0, 0, R0 * 0.3))
    roll(s, mine, (-5.0, -0.4), (hp.x - 0.05, hp.y), 0.0, 0.3, hops=2.5, hop=0.25)
    s.handle(mine, [(0.3, hold), (1.0, hold)], side="R", back=None, under=R0 * 0.3)
    s.shake(0.3, amp=0.01, dur=0.3)
    s.act([(0.02, "look", near[0]), (0.08, "alarmed"), (0.2, "look", mine), (0.3, "surprised"), (0.44, "look", walls[100]), (0.56, "look", near[10]), (0.62, "whoa"), (0.78, "look", walls[10]), (0.88, "look", "lens")])
    s.happens("three houses in a row are buried in tumbleweeds past their front doors, the drift beside him is over his head, and more roll in and one lands in his hand", walls[:6] + near[:6] + rolls + [mine], 0.0, 0.9, moves=rolls + [mine])
    return s.done()


def shot2():
    """the open range under a dust storm: the plant under his hand snaps off its root, and dozens more bowl past him toward the roofs of town"""
    s = D.Shot(globals(), "open_range"); s.sky("evening", sun_az=-60); s.ground("sand", area=(-16, 16, -6, 34), relief=0.1, seed=7)
    s.hero(u=0.3, height=0.44, face_v=0.48, cam_h=0.5)
    s.model("modular_electricity_poles", at=(-3.5, 9.0, 0), yaw=20)
    for k, x in enumerate((3.2, 5.6, 8.0)): s.kit("house", loc=(x, 15.5 + 0.6 * k, 0), yaw=-8, seed=91 + k, storeys=1, weather=0.3)      # town, where they are all going
    _dusty(s, 14, seed=2)
    rnd = random.Random(11); goes = []
    stem_m = _mat("tumbleweed stem", (0.3, 0.22, 0.1), 0.9)
    def rooted(g, rr, t, k, far):
        o = weed((g.x, g.y, rr * 0.9), rr, seed=200 + k)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.02, depth=rr * 0.5, location=(g.x, g.y, rr * 0.2)); st = bpy.context.active_object; st.data.materials.append(stem_m); st.name = f"root {k}"
        roll(s, o, (g.x, g.y), (g.x + far, g.y + 6 + rnd.uniform(-1, 1)), t, t + rnd.uniform(0.34, 0.45), hops=rnd.uniform(5, 8), hop=rnd.uniform(0.15, 0.45))
        return o
    for k in range(34):
        g = s.at(rnd.uniform(0.0, 0.95), rnd.uniform(2.6, 8.0)); goes.append(rooted(g, R0 * rnd.uniform(0.8, 1.15), 0.3 + 0.017 * k + rnd.uniform(0, 0.03), k, 9 + rnd.uniform(0, 4)))
    hold = (0.85, 0.6, -0.8); hp = s.hand_point("R", hold, 0.0)
    mine = weed((hp.x, hp.y, 0), R0 * 0.75, seed=78, name="the one under his hand")
    top = Vector((hp.x, hp.y, R0 * 0.75 * 1.75))
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.025, depth=R0 * 0.5, location=(hp.x, hp.y, R0 * 0.2)); st = bpy.context.active_object; st.data.materials.append(stem_m); st.name = "its root"
    grip = bpy.data.objects.new("grip on it", None); bpy.context.collection.objects.link(grip); grip.location = top
    s.handle(grip, [(0.0, top), (0.24, top), (0.3, top + Vector((0.25, 0.1, 0.1)))], side="R", back=0.4, under=0.0)
    roll(s, mine, (hp.x, hp.y), (hp.x + 10, hp.y + 6), 0.24, 0.62, hops=7, hop=0.4)
    s.dust(Vector((hp.x, hp.y, 0.1)), 0.24, w=0.8, h=0.7, dur=1.2, col=(0.8, 0.72, 0.58), dens=1.4, seed=5)
    s.shake(0.24, amp=0.012, dur=0.3)
    s.act([(0.02, "look", mine), (0.1, "worried"), (0.24, "surprised"), (0.3, "look", mine), (0.44, "alarmed"), (0.5, "look", goes[5]), (0.66, "look", goes[20]), (0.74, "whoa"), (0.86, "look", "lens"), (0.92, "worried")])
    s.happens("in a dust storm the tumbleweed under his hand snaps off its root and rolls away, and dozens more snap and bowl past him toward the roofs of a town", goes + [mine], 0.24, 0.92, moves=goes + [mine])
    return s.done()


def shot3():
    """a bedroom before dawn, dark: the whole window is tumbleweeds; he lifts a lantern to the glass, and one more thuds against it"""
    s = D.Shot(globals(), "dark_bedroom"); s.room(floor="laminate_floor_02", tint="#8E9AA8", w=(-2.4, 2.4), d=(-3.6, 1.5), window=(-0.3, 2.2), sky="blue_hour", sun_az=160, lamp=3.0, floor_tile=1.3)
    s.hero(u=0.22, height=0.44, face_v=0.46, cam_h=0.56)
    s.model("GothicBed_01", at=(-1.5, 0.6, 0), yaw=90)
    packed = heap((0.95, 1.6, 0), 3.4, 0.5, 3.0, 150, seed=5, toward=(0, 1), r=(0.85, 1.2))
    for o in packed: o.location.y = 1.6 + o.scale.x * 0.8
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0.95, 1.6 + R0 * 2.4, 1.2), rotation=(math.radians(90), 0, 0)); bk = bpy.context.active_object; bk.scale = (9, 5.0, 1); bk.name = "the weeds behind the weeds"; bk.data.materials.append(_mat("deep straw", (0.05, 0.035, 0.02), 0.95))
    lan = s.model("Lantern_01", at=(0, 0, 1.0), scale=1.6)
    s.handle(lan, [(0.0, (0.6, 0.6, -0.6)), (0.14, (0.6, 0.6, -0.6)), (0.4, (0.75, 0.95, 0.0)), (1.0, (0.75, 0.95, 0.0))], side="R", back=None)
    gl = s.glow(Vector((0, 0, 1)), power=14.0, col=(1.0, 0.7, 0.38), keys=[(0.0, 0.6), (0.4, 1.0), (1.0, 1.0)], r=0.08, name="lantern light")
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); gl.location = lan.matrix_world.translation + Vector((0, -0.05, 0.12)); gl.keyframe_insert("location", frame=f)
    late = weed((0, 0, 0), R0 * 1.2, seed=79, name="one more against the glass")
    late.location = (0.9, 1.6 + R0 * 0.5, 3.2); late.keyframe_insert("location", frame=1); late.keyframe_insert("location", frame=D._F(s.T(0.56)))
    late.location = (0.9, 1.6 + R0 * 0.5, 1.1); late.keyframe_insert("location", frame=D._F(s.T(0.63)))
    s.shake(0.63, amp=0.014, dur=0.3)
    s.act([(0.02, "look", "lens"), (0.1, "worried"), (0.2, "look", packed[0]), (0.44, "look", packed[30]), (0.63, "alarmed"), (0.66, "look", late), (0.8, "look", "lens"), (0.9, "worried")])
    s.happens("a bedroom is dark because tumbleweeds are packed against the whole window; he lifts a lantern to the glass and one more thuds against it", packed[:10] + [lan, late], 0.1, 0.7, moves=[lan, late])
    return s.done()


def shot4():
    """the driveway: a car buried to its windows; he pulls armfuls off it and throws them aside, and a truck heaped with them pulls away"""
    s = D.Shot(globals(), "driveway_dig"); s.sky("noon", sun_az=-30); s.ground("gravel", area=(-14, 14, -6, 30), relief=0.02)
    s.hero(u=0.24, height=0.44, face_v=0.48, cam_h=0.56)
    s.kit("house", loc=(-4.5, 9.5, 0), yaw=6, seed=61, storeys=2, wall="#8FA7B8", roof="#3F4348", weather=0.2)
    cx, cy = 1.25, 1.9
    car = s.kit("car", loc=(cx, cy, 0), yaw=1.25, col="#B5332E", lights=False, seed=4, dirt=0.3); H = car["H"]
    rnd = random.Random(9); on = []
    for k in range(70):                                      # round it and over its bonnet and boot: only the roof and glass show
        a = rnd.uniform(0, 6.28); rad = rnd.uniform(0.75, 1.9); rr = R0 * rnd.uniform(0.6, 0.9)
        x = cx + math.cos(a) * rad * 1.25; y = cy + math.sin(a) * rad * 0.8
        z = rr * 0.9 + rnd.uniform(0, 1) * max(0.0, H * 0.7 - rr) * max(0.0, 1 - (rad - 0.75) / 1.3)
        if y < cy - 0.2 and abs(x - cx) < 0.9 and z > H * 0.55: continue
        on.append(weed((x, y, z), rr, seed=500 + k))
    pulled = []
    for i, ta in enumerate((0.06, 0.34, 0.62)):               # three armfuls, each off the car and thrown clear to the left
        o = weed((0, 0, 0), R0 * 0.6, seed=310 + i, name=f"armful {i}")
        at_car = (0.95, 0.85, -0.55); pk = s.hand_point("R", at_car, ta) + Vector((0, 0, R0 * 0.3))
        o.location = pk; o.keyframe_insert("location", frame=1)
        s.handle(o, [(ta, at_car), (ta + 0.1, (0.9, 0.5, -0.55)), (ta + 0.16, (0.6, -0.1, -0.5))], side="R", back=0.12, under=R0 * 0.3)
        s.sc.frame_set(D._F(s.T(ta + 0.16))); bpy.context.view_layer.update(); a = o.matrix_world.translation.copy()
        toss(s, o, a, (-2.2 - 0.5 * i, 0.6 + 0.5 * i, R0 * 0.55), ta + 0.16, ta + 0.27, up=0.35); pulled.append(o)
    tr = s.kit("truck", loc=(3.4, 7.0, 0), yaw=math.radians(-100), col="#E0B020", body_col="#4A5560", load=0.0, lights=False, seed=2)
    load = []
    for k in range(26):
        o = weed((0, 0, 0), R0 * rnd.uniform(0.6, 0.85), seed=600 + k); o.parent = tr["root"]
        o.location = (rnd.uniform(-0.45, 0.45), rnd.uniform(-0.2, 1.5), 1.25 + rnd.uniform(0, 0.75)); load.append(o)
    s.move(tr["root"], [(0.0, (3.4, 7.0, 0), None), (0.5, (3.4, 7.0, 0), None), (1.0, (-9.0, 9.2, 0), None)])
    s.act([(0.02, "look", on[0]), (0.06, "determined"), (0.22, "look", pulled[0]), (0.34, "look", on[5]), (0.5, "look", pulled[1]), (0.6, "look", tr["root"]), (0.74, "look", pulled[2]), (0.86, "look", "lens"), (0.92, "wry")])
    s.happens("a red car is buried to its windows in tumbleweeds; he pulls armfuls off it and throws them aside, and a truck heaped with tumbleweeds drives away", on[:8] + pulled + load[:6], 0.06, 0.95, moves=pulled + load[:6])
    return s.done()


def shot5():
    """a bare lot by the houses: one rolls right across in front of him trailing seeds, and green ones come up row on row to the red front door"""
    s = D.Shot(globals(), "seed_lot"); s.sky("sunset", sun_az=-140); s.ground("mud", area=(-14, 14, -6, 30), relief=0.04, seed=3)
    s.hero(u=0.24, height=0.42, face_v=0.46, cam_h=0.54)
    s.kit("house", loc=(1.8, 8.2, 0), yaw=-4, seed=71, storeys=1, base=0.3, wall="#E4DCCB", roof="#5B3F36", door="#B5332E", weather=0.3)
    a = s.spot(-0.3, 0.2); b = s.spot(1.35, 0.26); w = weed((0, 0, 0), R0, seed=80, name="the one that plants")
    t0, t1 = 0.0, 0.62; roll(s, w, (a.x, a.y), (b.x, b.y), t0, t1, hops=7, hop=0.3)
    seedm = _mat("seed", (0.9, 0.76, 0.4), 0.6); grn = _straw("tumbleweed green", (0.12, 0.4, 0.08), (0.3, 0.6, 0.15)); rnd = random.Random(5); ups = []; seeds = []
    sm = bpy.data.meshes.new("seed"); import bmesh; bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.017); bm.to_mesh(sm); bm.free(); sm.materials.append(seedm)
    for k in range(170):                                     # a dark trail of them behind it, the whole way across
        u = rnd.uniform(0, 1); p = Vector(a).lerp(Vector(b), u) + Vector((rnd.gauss(0, 0.08), rnd.gauss(0, 0.16), 0)); tk = t0 + (t1 - t0) * u + 0.01
        sd = bpy.data.objects.new(f"seed {k}", sm); bpy.context.collection.objects.link(sd); sd.location = (p.x, p.y, 0.012); sd.scale = (1.0, 1.6, 0.7); s.appear(sd, tk); seeds.append(sd)
    rows = [(Vector(a).lerp(Vector(b), (i + 0.5) / 9) + Vector((rnd.uniform(-0.1, 0.1), rnd.uniform(-0.2, 0.2), 0)), 0) for i in range(9)]
    for r_ in range(1, 6):
        for i in range(7): rows.append((Vector((-1.6 + 0.95 * i + rnd.uniform(-0.2, 0.2), a.y + 0.9 + 1.0 * r_ + rnd.uniform(-0.2, 0.2), 0)), r_))
    for k, (p, r_) in enumerate(rows):
        if abs(p.x) < 0.35 and abs(p.y) < 0.35: p.x += 0.6
        rr = R0 * rnd.uniform(0.55, 0.8); g = weed((p.x, p.y, 0.0), rr, seed=400 + k, mat=grn, name=f"green one {k}")
        tg = 0.56 + 0.045 * r_ + rnd.uniform(0, 0.03)
        for f, sc_ in ((1, 0.001), (D._F(s.T(tg)), 0.001), (D._F(s.T(tg + 0.05)), rr * 1.15), (D._F(s.T(tg + 0.08)), rr)):
            g.scale = (sc_, sc_, sc_); g.location.z = sc_ * 0.9; g.keyframe_insert("scale", frame=f); g.keyframe_insert("location", frame=f)
        ups.append(g)
    mg = s.model("magnifying_glass_01", at=(0, 0, 1.0), scale=2.4)
    s.handle(mg, [(0.0, (0.6, 0.5, -0.6)), (0.3, (0.6, 0.5, -0.6)), (0.44, (0.95, 0.35, -0.95)), (1.0, (0.95, 0.35, -0.95))], side="R", back=None)
    s.act([(0.02, "look", w), (0.1, "surprised"), (0.3, "look", w), (0.44, "look", seeds[20]), (0.6, "look", ups[4]), (0.66, "alarmed"), (0.74, "look", ups[30]), (0.8, "whoa"), (0.88, "look", "lens"), (0.94, "worried")])
    s.happens("a tumbleweed rolls right across in front of him leaving a trail of seeds, and green tumbleweeds come up where they fell and then row on row back to the house's red door", [w] + ups + seeds[:8], 0.0, 0.84, moves=[w] + ups)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
