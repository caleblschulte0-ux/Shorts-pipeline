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


def heap(c, w, depth, h, n, seed=0, r=(0.8, 1.15), toward=(0, -1), bias=1.0):
    """a drift of them against a wall: c is the foot of the wall's middle, w along it, `depth` out from it (toward),
    h high at the wall and sloping to nothing"""
    rnd = random.Random(seed); c = Vector(c); tw = Vector((toward[0], toward[1], 0)).normalized(); al = Vector((-tw.y, tw.x, 0)); out = []
    for k in range(n):
        d = rnd.uniform(0, 1) ** 1.4 * depth; top = h * (1 - d / depth) ** 0.8; rr = R0 * rnd.uniform(*r)
        z = rr * 0.9 + rnd.uniform(0, 1) ** bias * max(0.0, top - rr)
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


def _sign(p, lines, w=0.9, h=0.5, post=1.4, yaw=0.0, size=None, name="sign"):
    """a white board on a post, dark ink: lines is a list of words; returns (root, [text objects])"""
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root); root.location = p; root.rotation_euler = (0, 0, yaw)
    def slab(loc, sz, m, nm):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.active_object; o.scale = sz; o.data.materials.append(m); o.parent = root; o.name = nm; return o
    slab((0, 0.03, post / 2), (0.06, 0.06, post), _mat("sign post", (0.35, 0.25, 0.15), 0.8), name + " post")
    slab((0, 0, post + h / 2), (w, 0.03, h), _mat("sign white", (0.96, 0.96, 0.93), 0.6), name + " board")
    ink = _mat("sign ink", (0.02, 0.02, 0.02), 0.6); out = []
    n = len(lines); size = size or h / n * 0.72
    for i, wd in enumerate(lines):
        bpy.ops.object.text_add(location=(0, 0, 0)); tx = bpy.context.active_object; tx.data.body = wd; tx.data.align_x = 'CENTER'; tx.data.align_y = 'CENTER'; tx.data.size = size; tx.data.extrude = 0.004
        tx.data.materials.append(ink); tx.parent = root; tx.location = (0, -0.022, post + h - (i + 0.5) * h / n); tx.rotation_euler = (math.radians(90), 0, 0); tx.name = f"{name} {wd}"; out.append(tx)
    return root, out


def shot1():
    """the street: houses buried to a ten-foot mark, over their front doors; he bursts up out of the drift in front of them, and more roll in"""
    s = D.Shot(globals(), "buried_street"); s.sky("day", sun_az=50); s.ground("lawn", area=(-16, 16, -6, 30), relief=0.03)
    s.hero(u=0.3, height=0.3, face_v=0.3, cam_h=0.42)
    walls = []
    for k, (x, wall_, roof_, door_, st) in enumerate(((-3.9, "#D9CDB4", "#6B4A3A", "#B5332E", 1), (0.7, "#B9C4C9", "#4C4F55", "#2E5E8C", 2), (5.3, "#C9B79A", "#5A3A30", "#B5332E", 1))):
        s.kit("house", loc=(x, 6.2, 0), yaw=0, seed=51 + k, storeys=st, base=0.3, w=4.0, d=3.0, wall=wall_, roof=roof_, door=door_, weather=0.25)
        walls += heap((x, 4.6, 0), 4.7, 2.6, 2.5, 230, seed=1 + k, r=(1.0, 1.45), bias=0.55)
    _sign((2.2, 3.2, 0), ["10 FT"], w=1.0, h=0.44, post=2.3, name="depth mark")
    rnd = random.Random(3); rolls = []
    for k in range(10):
        o = weed((0, 0, 0), R0 * rnd.uniform(0.8, 1.1)); t = 0.0 + 0.085 * k; y = rnd.uniform(1.6, 3.6)
        roll(s, o, (-8 - rnd.uniform(0, 2), y), (rnd.uniform(-4, 5), 3.4 + rnd.uniform(-0.3, 0.3)), t, t + 0.32, hops=rnd.uniform(3, 5)); rolls.append(o)
    burst = []                                              # he starts under them, and throws them off
    for k in range(14):
        a = k / 14 * 6.28; rr = R0 * rnd.uniform(0.7, 0.95); zz = rr * 0.9 + (k % 3) * 0.3
        p0 = Vector((math.cos(a) * 0.3, math.sin(a) * 0.3 - 0.05, zz)); o = weed(p0, rr, seed=900 + k, name=f"off him {k}")
        o.keyframe_insert("location", frame=1); t0 = 0.05 + 0.004 * k
        toss(s, o, p0, (math.cos(a) * rnd.uniform(1.3, 2.2) + (0.4 if math.cos(a) > 0 else -0.6), math.sin(a) * 1.2 + 0.9, rr * 0.9), t0, t0 + 0.14, up=0.7); burst.append(o)
    mine = weed((0, 0, 0), R0 * 0.85, seed=77, name="the one he throws back")   # and he heaves one back onto the drift
    hold = (0.5, 0.5, 0.1); hp = s.hand_point("R", hold, 0.0) + Vector((0, 0, R0 * 0.5)); mine.location = hp; mine.keyframe_insert("location", frame=1)
    s.handle(mine, [(0.0, hold), (0.3, hold), (0.42, (0.3, 0.5, 0.9)), (0.48, (0.7, 0.5, 0.8))], side="R", back=0.3, under=R0 * 0.5)
    s.sc.frame_set(D._F(s.T(0.48))); bpy.context.view_layer.update(); a_ = mine.matrix_world.translation.copy()
    toss(s, mine, a_, (0.9, 3.3, 2.3), 0.48, 0.64, up=1.0); rolls.append(mine)
    s.shake(0.06, amp=0.012, dur=0.3)
    s.act([(0.04, "whoa"), (0.2, "look", "lens"), (0.3, "alarmed"), (0.46, "look", walls[230]), (0.6, "look", rolls[6]), (0.7, "worried"), (0.86, "look", "lens")])
    s.happens("houses in a row are buried in tumbleweeds up to a ten foot mark, over their front doors; he bursts up out of the drift, throwing them off, and more roll in", walls[:6] + rolls + burst, 0.0, 0.9, moves=rolls + burst)
    return s.done()


def shot2():
    """the range under the wind: he lets go of the one he holds, and it and dozens more bowl past him and pile up against the houses of town"""
    s = D.Shot(globals(), "open_range"); s.sky("evening", sun_az=-60); s.ground("sand", area=(-16, 16, -6, 34), relief=0.1, seed=7)
    s.hero(u=0.24, height=0.32, face_v=0.34, cam_h=0.45)
    hs = [(1.6, 8.0), (5.2, 8.6)]
    for k, (x, y) in enumerate(hs): s.kit("house", loc=(x, y, 0), yaw=-6, seed=91 + k, storeys=1, base=0.3, w=3.6, weather=0.3)
    _dusty(s, 3, seed=2, t=(0.0, 0.6), xs=(-2, 5), ys=(2, 7))
    rnd = random.Random(11); goes = []; stem_m = _mat("tumbleweed stem", (0.3, 0.22, 0.1), 0.9)
    for k in range(86):                                      # they come from behind the lens and from the left, and STOP against the walls: the pile grows
        hx, hy = hs[k % 2]; lvl = k // 14
        end = (hx + rnd.uniform(-1.9, 1.9), hy - 1.6 - rnd.uniform(0, 0.9) + 0.12 * lvl)
        st = (rnd.uniform(-7, 3.5), rnd.uniform(-3.0, 1.2)) if k % 3 else (-8 - rnd.uniform(0, 3), rnd.uniform(1.5, 5))
        if abs(st[0]) < 0.6 and abs(st[1]) < 0.6: st = (st[0] + 1.4, st[1])
        rr = R0 * rnd.uniform(0.8, 1.15); o = weed((0, 0, 0), rr, seed=200 + k); t = 0.02 + 0.0068 * k + rnd.uniform(0, 0.03)
        roll(s, o, st, end, t, t + rnd.uniform(0.3, 0.4), hops=rnd.uniform(5, 8), hop=rnd.uniform(0.15, 0.45))
        if lvl:                                              # the later ones land on top of the earlier
            f1 = D._F(s.T(t + 0.42)); o.location.z = rr * 0.9 + 0.33 * lvl; o.keyframe_insert("location", frame=f1)
        goes.append(o)
    mine = weed((0, 0, 0), R0 * 0.8, seed=78, name="the one he lets go")
    hold = (0.5, 0.45, 0.55); hp = s.hand_point("R", hold, 0.0) + Vector((0, 0, R0 * 0.5))
    mine.location = hp; mine.keyframe_insert("location", frame=1)
    s.handle(mine, [(0.0, hold), (0.2, hold), (0.26, (0.7, 0.6, 0.5))], side="R", back=0.3, under=R0 * 0.5)
    s.sc.frame_set(D._F(s.T(0.26))); bpy.context.view_layer.update(); a = mine.matrix_world.translation.copy()
    toss(s, mine, a, (a.x + 1.0, a.y + 0.8, R0 * 0.75), 0.26, 0.34, up=0.1)
    roll(s, mine, (a.x + 1.0, a.y + 0.8), (hs[0][0] - 0.4, hs[0][1] - 2.3), 0.34, 0.7, hops=6, hop=0.35)
    s.shake(0.26, amp=0.012, dur=0.3)
    s.act([(0.02, "look", mine), (0.08, "worried"), (0.26, "surprised"), (0.34, "look", mine), (0.5, "alarmed"), (0.62, "look", goes[20]), (0.8, "look", "lens"), (0.9, "worried")])
    s.happens("the wind tears the tumbleweed out of his raised hand, and it and dozens more bowl past him and pile up against the houses of a town", goes + [mine], 0.0, 0.92, moves=goes + [mine])
    return s.done()


def shot3():
    """a dark hallway at dawn: he pulls the front door open with a lantern in his other hand, on a solid wall of tumbleweeds, and they spill in round his feet"""
    a_, b_, y1 = 0.3, 1.1, 0.5
    s = D.Shot(globals(), "dark_bedroom"); rm = s.room(floor="laminate_floor_02", tint="#8E9AA8", w=(-2.2, 2.4), d=(-3.6, y1), window=(a_, b_), sky="blue_hour", sun_az=160, lamp=14.0, floor_tile=1.3)
    for o in list(rm["objects"]):
        if any(o.name.endswith(x) for x in ("wall back sill", "frame b", "frame mid", "frame bar")): bpy.data.objects.remove(o)
    s.hero(u=0.26, height=0.36, face_v=0.42, cam_h=0.5, yaw=30)
    hd = 0.86 * 1.75
    hinge = bpy.data.objects.new("door hinge", None); bpy.context.collection.objects.link(hinge); hinge.location = (b_, y1 - 0.02, 0)
    dm = _mat("front door red", (0.55, 0.1, 0.08), 0.45)
    bpy.ops.mesh.primitive_cube_add(size=1); leaf = bpy.context.active_object; leaf.name = "front door"; leaf.scale = (b_ - a_, 0.045, hd); leaf.parent = hinge; leaf.location = (-(b_ - a_) / 2, 0, hd / 2); leaf.data.materials.append(dm)
    for zz in (0.28, 0.68):
        bpy.ops.mesh.primitive_cube_add(size=1); pn = bpy.context.active_object; pn.name = "door panel"; pn.scale = ((b_ - a_) * 0.7, 0.01, hd * 0.3); pn.parent = hinge; pn.location = (-(b_ - a_) / 2, -0.026, hd * zz); pn.data.materials.append(_mat("front door panel", (0.42, 0.07, 0.06), 0.5))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.035); kn = bpy.context.active_object; kn.name = "door knob"; kn.parent = hinge; kn.location = (-(b_ - a_) + 0.09, -0.06, 0.62); kn.data.materials.append(_mat("brass", (0.8, 0.6, 0.2), 0.3, 1.0))
    t_open = 0.14
    for f in range(1, s.NF + 1):
        x = (f - 1) / D.FPS; u = max(0.0, min(1.0, (x - s.T(t_open)) / max(1e-6, s.T(0.42) - s.T(t_open)))); e = 1 - (1 - u) ** 2
        hinge.rotation_euler = (0, 0, math.radians(112) * e); hinge.keyframe_insert("rotation_euler", frame=f)
    def knob(t):
        s.sc.frame_set(D._F(t)); bpy.context.view_layer.update(); return kn.matrix_world.translation.copy()
    s.data.reach("R", knob, s.T(0.02), s.T(0.24), back=0.3)
    s._held = getattr(s, "_held", []) + [("R", s.T(0.02) - 0.5, s.T(0.24) + 0.3)]; s.grips = tuple(s.grips) + ("door knob", "front door")
    packed = heap(((a_ + b_) / 2, y1 + 0.42, 0), 0.7, 0.6, 1.7, 70, seed=5, toward=(0, 1), r=(0.75, 1.05))
    bpy.ops.mesh.primitive_plane_add(size=1, location=((a_ + b_) / 2, y1 + 1.0, 1.0), rotation=(math.radians(90), 0, 0)); bk = bpy.context.active_object; bk.scale = (5, 4.0, 1); bk.name = "the weeds behind the weeds"; bk.data.materials.append(_mat("deep straw", (0.12, 0.09, 0.05), 0.95))
    rnd = random.Random(4); spill = []
    for k in range(12):                                      # they were leaning on the door: they come in with it
        rr = R0 * rnd.uniform(0.7, 1.0); o = weed((0, 0, 0), rr, seed=700 + k, name=f"spills in {k}"); t = 0.2 + 0.03 * k
        st = (rnd.uniform(a_ + 0.2, b_ - 0.2), y1 + 0.5); en = (rnd.uniform(-0.1, 1.5), rnd.uniform(-1.5, 0.1))
        if abs(en[0]) < 0.35 and abs(en[1]) < 0.3: en = (0.55, en[1])
        o.location = (st[0], st[1], rr * 0.9 + rnd.uniform(0, 1.0)); o.keyframe_insert("location", frame=1); o.keyframe_insert("location", frame=max(1, D._F(s.T(t)) - 1))
        roll(s, o, st, en, t, t + 0.28, hops=3, hop=0.2); 
        spill.append(o)
    lan = s.model("Lantern_01", at=(0, 0, 1.0), scale=1.5)
    s.handle(lan, [(0.0, (0.5, 0.5, -0.3)), (0.3, (0.5, 0.5, -0.3)), (0.5, (0.7, 0.4, 0.1)), (1.0, (0.7, 0.4, 0.1))], side="L", back=None)
    gl = s.glow(Vector((0, 0, 1)), power=9.0, col=(1.0, 0.7, 0.38), keys=[(0.0, 0.8), (0.5, 1.0), (1.0, 1.0)], r=0.08, name="lantern light")
    for f in range(1, s.NF + 1):
        s.sc.frame_set(f); gl.location = lan.matrix_world.translation + Vector((0, -0.05, 0.12)); gl.keyframe_insert("location", frame=f)
    s.glow(Vector((0.7, y1 - 0.9, 1.3)), power=16.0, col=(1.0, 0.8, 0.55), r=0.5, name="on the weeds")
    s.shake(0.3, amp=0.012, dur=0.3)
    s.act([(0.02, "look", kn), (0.14, "determined"), (0.3, "look", packed[5]), (0.36, "alarmed"), (0.56, "look", spill[4]), (0.7, "whoa"), (0.86, "look", "lens"), (0.92, "worried")])
    s.happens("in a dark house he pulls the red front door open, lantern in hand, on a solid wall of tumbleweeds, and they spill in round his feet", packed[:10] + spill + [leaf, lan], 0.14, 0.8, moves=spill + [leaf])
    return s.done()


def shot4():
    """the driveway: a car buried to its roof; he throws armful after armful off it up into a tipper truck, the tally ticks to 25, and the truck drives off"""
    s = D.Shot(globals(), "driveway_dig"); s.sky("noon", sun_az=-30); s.ground("gravel", area=(-14, 14, -6, 30), relief=0.02)
    s.hero(u=0.2, height=0.32, face_v=0.34, cam_h=0.48)
    s.kit("house", loc=(-4.5, 9.5, 0), yaw=6, seed=61, storeys=2, wall="#8FA7B8", roof="#3F4348", weather=0.2)
    cx, cy = 1.15, 1.5
    car = s.kit("car", loc=(cx, cy, 0), yaw=1.25, col="#B5332E", lights=False, seed=4, dirt=0.3); H = car["H"]
    tp = (2.3, 4.3, 0); tr = s.kit("truck", loc=tp, yaw=math.radians(-100), col="#E0B020", body_col="#4A5560", load=0.0, lights=False, seed=2)
    bpy.context.view_layer.update(); TM = tr["root"].matrix_world.copy()
    rnd = random.Random(9); on = []; groups = [[], [], []]
    for k in range(78):
        a = rnd.uniform(0, 6.28); rad = rnd.uniform(0.0, 1.7); rr = R0 * rnd.uniform(0.6, 0.9)
        x = cx + math.cos(a) * rad * 1.25; y = cy + math.sin(a) * rad * 0.75
        top = rad < 0.85
        z = (H * rnd.uniform(0.75, 1.15)) if top else rr * 0.9 + rnd.uniform(0, 1) * max(0.0, H * 0.6 - rr)
        o = weed((x, y, z), rr, seed=500 + k); on.append(o)
        if top or z > H * 0.4: groups[k % 3].append(o)
    board, _ = _sign((0.75, 3.3, 0), ["LOADS"], w=0.8, h=0.62, post=1.75, name="tally"); nums = []
    for i, n_ in enumerate(("22", "23", "24", "25")):
        bpy.ops.object.text_add(location=(0, 0, 0)); tx = bpy.context.active_object; tx.data.body = n_; tx.data.align_x = 'CENTER'; tx.data.align_y = 'CENTER'; tx.data.size = 0.34; tx.data.extrude = 0.004
        tx.data.materials.append(_mat("sign ink", (0.02, 0.02, 0.02), 0.6)); tx.parent = board; tx.location = (0, -0.022, 1.75 + 0.2); tx.rotation_euler = (math.radians(90), 0, 0); tx.name = f"tally {n_}"; nums.append(tx)
    for o in board.children:
        if o.name.startswith("tally LOADS"): o.location.z = 1.75 + 0.5; o.data.size = 0.13
    pulled = []; flown = []; load = []; lands = []
    # the pitchfork: its origin is his grip, the shaft leans up and toward the car, three tines at the top
    fork = bpy.data.objects.new("pitchfork", None); bpy.context.collection.objects.link(fork)
    dirv = Vector((0.45, 0.25, 0.86)).normalized(); wood = _mat("fork wood", (0.5, 0.33, 0.16), 0.7); steel = _mat("fork steel", (0.6, 0.62, 0.65), 0.3, 1.0)
    def rod(pa, pb, rad, m, nm):
        pa, pb = Vector(pa), Vector(pb); v = pb - pa
        bpy.ops.mesh.primitive_cylinder_add(radius=rad, depth=v.length, vertices=10, location=(pa + pb) / 2); o = bpy.context.active_object
        o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(v.normalized()); o.data.materials.append(m); o.parent = fork; o.name = nm; return o
    tipb = dirv * 0.62; side_ = dirv.cross(Vector((0, 1, 0))).normalized()
    rod(dirv * -0.3, tipb, 0.022, wood, "pitchfork shaft"); rod(tipb - side_ * 0.13, tipb + side_ * 0.13, 0.014, steel, "pitchfork bar")
    for q in (-0.13, 0.0, 0.13): rod(tipb + side_ * q, tipb + side_ * q + dirv * 0.3, 0.012, steel, "pitchfork tine")
    tas = (0.03, 0.22, 0.41); at_car = (0.95, 0.75, -0.45); keys = []
    for ta in tas: keys += [(ta, at_car), (ta + 0.05, (0.9, 0.6, -0.5)), (ta + 0.12, (0.5, 0.6, 0.55)), (ta + 0.16, (0.6, 0.6, 0.2))]
    fork.location = s.hand_point("R", at_car, 0.0); fork.keyframe_insert("location", frame=1)
    s.handle(fork, [(0.0, at_car)] + keys + [(0.7, (0.5, 0.6, -0.2)), (1.0, (0.5, 0.6, -0.2))], side="R", back=None, under=0.0)
    for i, ta in enumerate(tas):
        o = weed((0, 0, 0), 1.0, seed=310 + i, name=f"forkful {i}"); o.parent = fork; rf = R0 * 0.62; o.scale = (rf, rf, rf); o.location = tipb + dirv * 0.3
        s.appear(o, ta + 0.03); s.appear(o, ta + 0.12, show=False)
        s.sc.frame_set(D._F(s.T(ta + 0.12))); bpy.context.view_layer.update(); a = o.matrix_world.translation.copy()
        fly = weed(a, rf, seed=310 + i, name=f"forkful flies {i}"); s.appear(fly, ta + 0.12)
        tl = ta + 0.26; lands.append(tl)
        for j, w_ in enumerate([fly] + groups[i]):
            loc = Vector((rnd.uniform(-0.45, 0.45), rnd.uniform(-0.1, 1.5), 1.15 + rnd.uniform(0, 0.25) + 0.3 * i)); end = TM @ loc
            st = a if j == 0 else w_.location.copy(); td = ta + 0.12 + 0.004 * j
            if j: w_.keyframe_insert("location", frame=1)
            toss(s, w_, st, end, td, tl + 0.004 * j, up=0.9 + rnd.uniform(0, 0.5)); s.appear(w_, tl + 0.004 * j + 0.005, show=False)
            tw = weed((0, 0, 0), w_.scale.x, seed=600 + i * 40 + j); tw.parent = tr["root"]; tw.location = loc; s.appear(tw, tl + 0.004 * j + 0.005); load.append(tw); flown.append(w_)
        pulled.append(o)
    pulled.append(fork)
    for k in range(14):                                      # what it already carried
        tw = weed((0, 0, 0), R0 * rnd.uniform(0.6, 0.85), seed=680 + k); tw.parent = tr["root"]; tw.location = (rnd.uniform(-0.45, 0.45), rnd.uniform(-0.1, 1.5), 1.0 + rnd.uniform(0, 0.2)); load.append(tw)
    ts = [0.0] + lands
    for i, tx in enumerate(nums):
        if i > 0: s.appear(tx, ts[i])
        if i < 3: s.appear(tx, ts[i + 1], show=False)
    s.move(tr["root"], [(0.0, tp, None), (0.7, tp, None), (0.96, (-7.0, 6.2, 0), None)])
    s.act([(0.02, "look", on[0]), (0.04, "determined"), (0.2, "look", tr["root"]), (0.26, "look", on[5]), (0.42, "look", nums[2]), (0.5, "look", on[9]), (0.66, "look", nums[3]), (0.74, "happy"), (0.8, "look", tr["root"]), (0.92, "look", "lens")])
    s.happens("a red car is buried to its roof in tumbleweeds; with a pitchfork he digs forkful after forkful off it and pitches them up into a tipper truck, a tally board ticks up to 25 loads, and the full truck drives away", on[:8] + pulled + load[:6] + nums, 0.04, 0.98, moves=flown + load[:6])
    return s.done()


def shot5():
    """a bare lot by a house: he catches one and shakes it, seeds rain out of it, and where they land new ones come up and stack into a wall over the red front door"""
    s = D.Shot(globals(), "seed_lot"); s.sky("sunset", sun_az=-140); s.ground("mud", area=(-14, 14, -6, 30), relief=0.04, seed=3)
    s.hero(u=0.22, height=0.32, face_v=0.34, cam_h=0.46)
    hx, hy = 1.9, 5.6
    s.kit("house", loc=(hx, hy, 0), yaw=-4, seed=91, storeys=1, base=0.3, w=3.6, wall="#E4DCCB", roof="#5B3F36", door="#B5332E", weather=0.3)
    w = weed((0, 0, 0), R0 * 0.85, seed=80, name="the one that plants")
    hold = (0.75, 0.95, -0.15); hp = s.hand_point("R", hold, 0.12) + Vector((0, 0, R0 * 0.5))
    roll(s, w, (5.0, 0.8), (hp.x + 0.15, hp.y), 0.0, 0.12, hops=2.5, hop=0.3)
    ks = [(0.12, hold)]
    for i in range(6): ks.append((0.16 + 0.04 * i, (0.75, 0.95, 0.15 if i % 2 == 0 else -0.3)))
    ks += [(0.42, (0.7, 0.95, -0.2)), (1.0, (0.7, 0.95, -0.2))]
    s.handle(w, ks, side="R", back=None, under=R0 * 0.5)
    seedm = _mat("seed", (0.95, 0.8, 0.35), 0.6); seeds = []
    for i in range(6):
        s.sc.frame_set(D._F(s.T(0.16 + 0.04 * i))); bpy.context.view_layer.update()
        seeds += s.debris(w.matrix_world.translation.copy(), 26, 0.16 + 0.04 * i, seedm, speed=1.3, size=(0.011, 0.019), seed=40 + i, spread=1.0, up=0.6)
    grn = _straw("tumbleweed green", (0.16, 0.42, 0.08), (0.36, 0.6, 0.16)); rnd = random.Random(5); ups = []
    spots = []
    for r_ in range(6):                                      # row on row from his feet to the door, then stacked up the wall
        y = 0.9 + 0.62 * r_
        for i in range(6): spots.append((Vector((hx - 1.9 + 0.75 * i + rnd.uniform(-0.15, 0.15) - (5 - r_) * 0.12, y + rnd.uniform(-0.15, 0.15), 0)), r_, 0))
    for lvl in (1, 2, 3, 4):
        for i in range(8): spots.append((Vector((hx - 2.1 + 0.58 * i + rnd.uniform(-0.1, 0.1), 4.0 + 0.05 * lvl, 0.5 * lvl)), 6 + lvl, lvl))
    for k, (p, r_, lvl) in enumerate(spots):
        if abs(p.x) < 0.4 and abs(p.y) < 0.4: p.x += 0.7
        rr = R0 * (1.2 if lvl else rnd.uniform(0.8, 1.05)); g = weed((p.x, p.y, 0.0), rr, seed=400 + k, mat=grn, name=f"new one {k}")
        tg = 0.36 + 0.038 * r_ + rnd.uniform(0, 0.03)
        for f, sc_ in ((1, 0.001), (D._F(s.T(tg)), 0.001), (D._F(s.T(tg + 0.05)), rr * 1.15), (D._F(s.T(tg + 0.08)), rr)):
            g.scale = (sc_, sc_, sc_); g.location.z = p.z + sc_ * 0.9; g.keyframe_insert("scale", frame=f); g.keyframe_insert("location", frame=f)
        ups.append(g)
    s.shake(0.12, amp=0.01, dur=0.25)
    s.act([(0.02, "look", w), (0.12, "surprised"), (0.2, "look", w), (0.42, "look", ups[2]), (0.5, "alarmed"), (0.62, "look", ups[20]), (0.78, "look", ups[-1]), (0.82, "whoa"), (0.9, "look", "lens"), (0.95, "worried")])
    s.happens("he catches a tumbleweed and shakes it, seeds rain out of it, and where they land new tumbleweeds come up row on row and stack into a wall over the house's red front door", [w] + ups + seeds[:10], 0.12, 0.92, moves=[w] + ups + seeds[:10])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
