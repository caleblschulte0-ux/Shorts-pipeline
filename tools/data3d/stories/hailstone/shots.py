"""the Texas record hailstone (Vigo Park, 2 June 2024; made the record 30 April 2026): a daily-pipeline short staged
with store/director.py. Five beats, five BUILT places, one locked lens each. In every beat Data has the stone in his
own hand (s.handle) or the hail is coming down on him."""
import math, random
import bpy
from mathutils import Vector
import director as D

BIG = 1.5
PROP = 2.0     # the stone, the can and the jug are all drawn this many times their size, so they stay TRUE TO EACH OTHER
STONE = PROP   # (the stone was 18 cm across, the can is 16 cm tall): he is a cartoon, and at 1x a pineapple reads as an egg


def _mat(name, col, rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        if k in b.inputs: b.inputs[k].default_value = v
    return m


def _ice(name="hail ice"):
    """wet white ice (the showrunner, three times on 2026-11-29: "a cloud puff", "cotton", "cauliflower"): a hard gloss
    you see highlights in, blue where it is clear, white where it is cloudy, pitted. One surface: a clear shell round
    a white heart renders the heart black (no light reaches it through glass at these bounces)."""
    m = bpy.data.materials.get(name)
    if m: return m
    m = _mat(name, (0.93, 0.96, 1.0), 0.05); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links
    for k, v in (("Transmission Weight", 0.6), ("IOR", 1.31), ("Coat Weight", 1.0), ("Coat Roughness", 0.015)):
        if k in b.inputs: b.inputs[k].default_value = v
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 9.0; n1.inputs["Detail"].default_value = 6.0; L.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.36; ramp.color_ramp.elements[0].color = (0.45, 0.75, 1.0, 1)
    ramp.color_ramp.elements[1].position = 0.56; ramp.color_ramp.elements[1].color = (0.8, 0.93, 1.0, 1)
    L.new(n1.outputs["Fac"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], b.inputs["Base Color"])
    vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 26.0; L.new(tc.outputs["Object"], vo.inputs["Vector"])
    b1 = nt.nodes.new("ShaderNodeBump"); b1.inputs["Strength"].default_value = 0.3; b1.inputs["Distance"].default_value = 0.012; L.new(vo.outputs["Distance"], b1.inputs["Height"])
    L.new(b1.outputs["Normal"], b.inputs["Normal"])
    return m


def _frost(name="hail frost"):
    """opaque white ice: the cloudy heart of a hailstone, and the small stones on the ground"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = _mat(name, (0.96, 0.98, 1.0), 0.3); b = m.node_tree.nodes["Principled BSDF"]
    for k, v in (("Subsurface Weight", 0.6), ("Subsurface Scale", 0.02), ("Coat Weight", 0.6), ("Coat Roughness", 0.05)):
        if k in b.inputs: b.inputs[k].default_value = v
    return m


def stone(p, r, seed=1, name="hailstone", lumps=0.3, sub=5, clear=True):
    """a giant hailstone: knuckles of clear ice grown round a milky white heart, wider than it is tall"""
    from mathutils import noise
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=p); o = bpy.context.active_object; o.name = name
    rnd = random.Random(seed); n = 46 if sub >= 5 else 12
    knobs = [(Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.8))).normalized(), rnd.uniform(0.5, 1.0), rnd.uniform(0.28, 0.42)) for _ in range(n)]
    for v in o.data.vertices:                                           # a BALL studded with hard knuckles of ice, never soft lobes (those read as a cloud)
        d = v.co.normalized(); k = 0.0
        for kd, ka, kw in knobs: k = max(k, ka * max(0.0, 1.0 - math.acos(max(-1.0, min(1.0, d.dot(kd)))) / kw))   # a straight-sided SPIKE of ice to a point: four tries at round knuckles all read as a cloud
        cr = noise.noise(d * 3.0 + Vector((seed, 0, 0))) * 0.05
        v.co = d * r * ((0.8 + 0.42 * k + cr) if clear else (1.0 - lumps * 0.4 + lumps * k + cr)); v.co.z *= 0.82
    (bpy.ops.object.shade_flat if clear else bpy.ops.object.shade_smooth)(); o.data.materials.append(_ice() if clear else _frost())
    return o


def can(p, scale=1.0):
    """an empty energy drink can: tall, black, a green band, a silver top"""
    h = 0.158 * D.U * scale; r = 0.033 * D.U * scale
    blk = _mat("can black", (0.015, 0.015, 0.017), 0.35, 0.7); grn = _mat("can green", (0.2, 0.75, 0.08), 0.4, 0.3); top = _mat("can top", (0.8, 0.8, 0.82), 0.25, 1.0)
    root = bpy.data.objects.new("energy can", None); bpy.context.collection.objects.link(root); root.location = p
    for z, rr, hh, m in ((h * 0.5, r, h * 0.92, blk), (h * 0.5, r * 1.012, h * 0.2, grn), (h * 0.3, r * 1.012, h * 0.03, grn), (h * 0.975, r * 0.9, h * 0.05, top), (h * 0.02, r * 0.9, h * 0.04, top)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=rr, depth=hh, location=(0, 0, z)); o = bpy.context.active_object
        bpy.ops.object.shade_smooth(); o.data.materials.append(m); o.parent = root; o.name = "energy can part"
    return root


def jug(p, scale=1.0, yaw=0.0):
    """a gallon jug of milk: a square white plastic body with rounded shoulders, a neck, a blue cap, a handle, a label"""
    w = 0.15 * D.U * scale; h = 0.25 * D.U * scale
    pl = _mat("jug plastic", (0.93, 0.93, 0.9), 0.35); pl.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value = 0.4
    blue = _mat("jug cap", (0.05, 0.2, 0.75), 0.4); lab = _mat("jug label", (0.1, 0.35, 0.8), 0.6)
    root = bpy.data.objects.new("milk jug", None); bpy.context.collection.objects.link(root); root.location = p; root.rotation_euler = (0, 0, math.radians(yaw))
    def part(o, m, nm="milk jug part"):
        bpy.ops.object.shade_smooth(); o.data.materials.append(m); o.parent = root; o.name = nm; return o
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, h * 0.36)); o = bpy.context.active_object; o.scale = (w, w, h * 0.72)
    bv = o.modifiers.new("b", "BEVEL"); bv.width = w * 0.2; bv.segments = 6; part(o, pl)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=w * 0.5, radius2=w * 0.17, depth=h * 0.2, location=(0, 0, h * 0.8)); part(bpy.context.active_object, pl)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=w * 0.17, depth=h * 0.08, location=(0, 0, h * 0.93)); part(bpy.context.active_object, pl)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=w * 0.19, depth=h * 0.06, location=(0, 0, h * 0.985)); part(bpy.context.active_object, blue)
    bpy.ops.mesh.primitive_torus_add(major_radius=w * 0.26, minor_radius=w * 0.07, location=(w * 0.36, 0, h * 0.68), rotation=(math.radians(90), 0, 0)); part(bpy.context.active_object, pl)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -w * 0.5, h * 0.36)); o = bpy.context.active_object; o.scale = (w * 0.7, 0.004, h * 0.3); part(o, lab)
    return root


def hail(s, n, t0, t1, seed=0, near=(0.08, 0.95), depth=(1.2, 7.0), r=(0.03, 0.05), keep=()):
    """hail coming down: n stones fall one after another between t0 and t1, hit the ground, bounce and lie there.
    keep: spots (u, depth) where one has to land (beside him)"""
    rnd = random.Random(seed); out = []
    for k in range(n):
        u, dp = keep[k] if k < len(keep) else (rnd.uniform(*near), rnd.uniform(*depth))
        g = s.at(u, dp); rr = rnd.uniform(*r) * D.U * 2.2
        o = stone((g.x, g.y, 6.0), rr, seed=seed * 31 + k, name=f"hail {seed} {k}", lumps=0.12, sub=3, clear=False)
        t = t0 + (t1 - t0) * (k + rnd.uniform(0, 0.6)) / n
        s.fall(o, Vector((g.x + 0.5, g.y, 5.5)), Vector((g.x, g.y, rr * 0.7)), t, t + 0.035, spin=(200, 90, 0), bounce=0.25)
        s.appear(o, t); out.append(o)
    return out


def pineapple(p, scale=1.0):
    """a pineapple: a golden body cut into diamonds, a crown of stiff green leaves"""
    h = 0.2 * D.U * scale; r = 0.065 * D.U * scale
    m = _mat("pineapple skin", (0.78, 0.5, 0.08), 0.6); nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 4.5 / r
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (0.9, 0.62, 0.1, 1); ramp.color_ramp.elements[1].position = 0.5; ramp.color_ramp.elements[1].color = (0.3, 0.17, 0.03, 1)
    nt.links.new(vo.outputs["Distance"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 1.0; bp.inputs["Distance"].default_value = r * 0.25; bp.invert = True
    nt.links.new(vo.outputs["Distance"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    leaf = _mat("pineapple leaf", (0.07, 0.3, 0.08), 0.5)
    root = bpy.data.objects.new("pineapple", None); bpy.context.collection.objects.link(root); root.location = p
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=32, ring_count=20, location=(0, 0, h * 0.5)); o = bpy.context.active_object; o.scale = (1, 1, h * 0.5 / r)
    bpy.ops.object.shade_smooth(); o.data.materials.append(m); o.parent = root; o.name = "pineapple body"
    rnd = random.Random(7)
    for k in range(16):
        a = k * 2.4; tilt = 0.12 + 0.045 * (k % 6); L = h * (0.75 - 0.03 * (k % 6))
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=r * 0.42, radius2=0.0, depth=L, location=(math.sin(tilt) * math.cos(a) * L * 0.5, math.sin(tilt) * math.sin(a) * L * 0.5, h * 0.95 + math.cos(tilt) * L * 0.5),
                                        rotation=(0, tilt, a)); c = bpy.context.active_object; c.scale = (1, 0.5, 1)
        c.data.materials.append(leaf); c.parent = root; c.name = "pineapple leaf"
    return root


def _top(s, o):
    """the top face of a thing standing on the ground: (its centre, the height of its top)"""
    import compose as _c
    cs = [Vector(c) for c in _c.corners(s.parts(o))]
    return sum(cs, Vector()) / len(cs), max(c.z for c in cs)


def shot1():
    """the farm road under the storm: from the first frame he has the stone up at the lens, hail hammering down round him"""
    s = D.Shot(globals(), "storm_road"); s.sky("evening", sun_az=40); s.ground("grass", area=(-14, 14, -6, 30), relief=0.05)
    s.kit("road", a=(-14, 4.2), b=(14, 5.6), width=2.6)
    s.hero(u=0.46, height=0.52, face_v=0.46, cam_h=0.58)
    s.kit("house", loc=(5.0, 11.0, 0), yaw=-8, seed=31, storeys=1, wall="#B8402E", roof="#5A5F66", weather=0.3)       # a red farm building across the road
    for k, (x, y) in enumerate(((-4.5, 7.5), (-2.8, 8.2), (1.2, 8.0), (8.0, 7.4))): s.model(("shrub_02", "shrub_03", "shrub_01")[k % 3], at=(x, y, 0), yaw=70 * k)
    st = stone((0, 0, 1.0), 0.09 * D.U * STONE, seed=3)
    s.handle(st, [(0.0, (0.95, 0.1, -0.5)), (0.5, (0.95, 0.1, -0.5)), (0.66, (0.8, 0.1, -0.58)), (0.82, (0.95, 0.1, -0.5))], side="R", back=None)
    pa = pineapple((0, 0, 1.0), PROP)
    s.handle(pa, [(0.0, (0.5, 0.7, -0.9)), (0.2, (0.5, 0.7, -0.9)), (0.36, (0.9, 0.5, -0.98)), (1.0, (0.9, 0.5, -0.98))], side="L", back=None, under=0.0)
    hs = hail(s, 40, 0.0, 0.92, seed=1, depth=(1.6, 7.5), r=(0.035, 0.055), keep=((0.78, 1.6), (0.12, 1.9), (0.86, 2.4), (0.2, 2.8)))
    s.shake(0.3, amp=0.008, dur=0.3)
    s.act([(0.02, "look", "lens"), (0.06, "surprised"), (0.22, "look", st), (0.34, "look", "lens"), (0.44, "look", pa), (0.56, "look", st), (0.6, "alarmed"), (0.74, "look", hs[0]), (0.86, "look", "lens")])
    s.happens("he holds the hailstone up in one hand and a pineapple of the same size in the other while hail hammers down round him", [st, pa] + hs[:6], 0.0, 0.9, moves=[st, pa] + hs[:6])
    return s.done()


def shot2():
    """the ditch: hail lands round him as he walks up to the big one, lying beside a real jug of milk that is no bigger"""
    s = D.Shot(globals(), "hail_ditch"); s.sky("overcast", sun_az=-120); s.ground("grass", area=(-14, 14, -6, 30), relief=0.14, seed=4)
    s.kit("road", a=(-14, 7.5), b=(14, 6.2), width=2.4)
    s.hero(u=0.32, height=0.5, face_v=0.54, cam_h=0.52)
    s.model("concrete_road_barrier", at=(-2.6, 5.2, 0), yaw=12); s.model("old_tyre", at=(1.6, 2.6, 0), yaw=40)
    s.kit("house", loc=(-5.5, 12.5, 0), yaw=14, seed=37, storeys=2, wall="#E4E0D4", roof="#7A3B2E", weather=0.3)
    for k, (x, y) in enumerate(((3.5, 5.0), (5.0, 5.6), (-5.0, 4.6))): s.model(("shrub_01", "shrub_03", "shrub_02")[k], at=(x, y, 0), yaw=50 * k)
    g = s.spot(0.62, 0.12); big = stone((g.x, g.y, 0.09 * D.U * STONE * 0.6), 0.09 * D.U * STONE, seed=3, name="the big one")
    j = s.spot(0.86, 0.12); jg = jug((j.x, j.y, 0.0), PROP * 0.82, yaw=-25)   # the two side by side, the whole beat: you cannot tell which is bigger
    hs = hail(s, 40, 0.0, 0.85, seed=5, depth=(1.4, 6.0), r=(0.035, 0.05), keep=((0.42, 1.5), (0.14, 1.7), (0.92, 2.4)))
    s.shake(0.2, amp=0.01, dur=0.3)
    s.act([(0.02, "look", hs[0]), (0.08, "alarmed"), (0.2, "look", hs[1]), (0.24, "whoa"), (0.3, "look", jg), (0.52, "surprised"), (0.56, "look", big), (0.62, "whoa"), (0.7, "look", jg), (0.76, "look", big), (0.82, "look", "lens"), (0.9, "wry")])
    s.happens("hail lands round him; the big hailstone lies in the grass beside a jug of milk and is just as big, and he steps up and looks from one to the other", hs + [big, jg], 0.02, 0.75, moves=hs)
    return s.done()


def phone(p, scale=1.0):
    """his phone: a dark slab with a lit screen on the side that faces him"""
    w, h = 0.075 * D.U * scale, 0.155 * D.U * scale
    root = bpy.data.objects.new("phone", None); bpy.context.collection.objects.link(root); root.location = p
    for loc, sz, m in (((0, 0, 0), (w, 0.012, h), _mat("phone body", (0.02, 0.02, 0.025), 0.3, 0.6)),
                       ((w * 0.28, -0.007, h * 0.36), (w * 0.22, 0.004, w * 0.22), _mat("phone lens", (0.0, 0.0, 0.0), 0.05, 0.9))):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.active_object; o.scale = sz; o.data.materials.append(m); o.parent = root; o.name = "phone part"
    return root


def shot3():
    """the gravel shoulder: the stone on a crate, he stands the empty can beside it, lifts his phone, and the flash goes"""
    s = D.Shot(globals(), "gravel_shoulder"); s.sky("sunset", sun_az=70); s.ground("gravel", area=(-14, 14, -6, 30), relief=0.03)
    s.kit("road", a=(-5.0, -6), b=(-9.0, 30), width=2.6)
    s.hero(u=0.3, height=0.5, face_v=0.56, cam_h=0.52)
    s.kit("house", loc=(4.5, 12.0, 0), yaw=-15, seed=41, storeys=1, wall="#C9B79A", roof="#4E5A4A", weather=0.35)
    s.model("fire_hydrant", at=(-1.9, 3.6, 0)); s.model("shrub_02", at=(3.6, 6.0, 0)); s.model("barrel_03", at=(2.6, 4.4, 0))
    g = s.spot(0.62, 0.1); cr = s.model("wooden_crate_01", at=(g.x, g.y, 0), yaw=18, scale=1.0)
    bpy.context.view_layer.update(); c, top = _top(s, cr)
    R = 0.09 * D.U * STONE; st = stone((c.x + 0.04, c.y, top + R * 0.5), R, seed=3)
    rest = Vector((c.x + 0.04 - R * 0.8 - 0.033 * D.U * PROP, c.y, top)); cn = can((0, 0, 1.0), PROP)
    s.handle(cn, [(0.0, (0.6, 0.6, -0.6)), (0.12, (0.6, 0.6, -0.6)), (0.36, rest), (0.44, rest)], side="R", back=0.4, under=0.0)
    ph = phone((0, 0, 1.0), 1.7)
    s.handle(ph, [(0.0, "low"), (0.46, "low"), (0.6, (0.85, 0.1, -0.5)), (1.0, (0.85, 0.1, -0.5))], side="L", back=None)
    s.appear(ph, 0.4)
    s.flash(Vector((c.x - 0.3, c.y - 0.5, top + 0.5)), 0.7, power=900.0, col=(1.0, 0.98, 0.95), dur=0.3)
    s.act([(0.02, "look", st), (0.14, "look", cn), (0.36, "look", st), (0.46, "look", ph), (0.6, "look", st), (0.72, "surprised"), (0.8, "look", "lens"), (0.86, "face", "pleased")])
    s.happens("he stands an empty can beside the stone, which is wider than the can is tall, and takes its picture", [st, cn, ph], 0.14, 0.72, moves=[cn, ph])
    return s.done()


def shot4():
    """the field as the sky clears: it drips into a puddle and shrinks in his hand, and he throws it back"""
    s = D.Shot(globals(), "clearing_field"); s.sky("dawn", sun_az=-150); s.ground("meadow", area=(-14, 14, -6, 30), relief=0.08)
    s.hero(u=0.36, height=0.46, face_v=0.52, cam_h=0.5)
    s.model("boulder_01", at=(3.4, 5.5, 0)); s.model("island_tree_01", at=(-3.0, 7.0, 0)); s.model("shrub_03", at=(1.5, 6.5, 0)); s.model("shrub_01", at=(5.5, 8.0, 0))
    st = stone((0, 0, 1.0), 0.09 * D.U * STONE, seed=3)
    hold = (0.85, 0.5, -0.4)
    s.handle(st, [(0.0, hold), (0.5, hold), (0.58, "chest"), (0.66, "up")], side="R", back=0.5)
    T = 0.66; s.sc.frame_set(D._F(s.T(T))); a = st.matrix_world.translation.copy(); land = s.at(0.8, 2.6)
    b_ = Vector((land.x, land.y, 0.05)); fa, fb = D._F(s.T(T)), D._F(s.T(T + 0.2))   # a thrown arc you can follow, not a vanish
    for f in range(fa, fb + 1):
        u = (f - fa) / max(1, fb - fa); st.location = a.lerp(b_, u) + Vector((0, 0, 0.9 * 4 * u * (1 - u) * 0.5)); st.keyframe_insert("location", frame=f)
        st.rotation_euler = (4.0 * u, 2.4 * u, 0); st.keyframe_insert("rotation_euler", frame=f)
    for f, k in ((1, 1.0), (D._F(s.T(0.56)), 0.5)):                    # it is melting: half the size by the time he lets go
        st.scale = (k, k, k); st.keyframe_insert("scale", frame=f)
    water = _mat("melt water", (0.75, 0.88, 1.0), 0.03, 0.0, **{"Transmission Weight": 0.8, "IOR": 1.33}); drops = []
    s.sc.frame_set(D._F(s.T(0.2))); hp = st.matrix_world.translation.copy()
    wet = _mat("puddle", (0.02, 0.03, 0.025), 0.12, 0.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.15, depth=0.004, location=(hp.x, hp.y, 0.012)); pud = bpy.context.active_object; pud.name = "puddle"
    for v in pud.data.vertices:                                        # a puddle's edge wanders: it is not a plate
        an = math.atan2(v.co.y, v.co.x); k = 1.0 + 0.22 * math.sin(3 * an + 0.6) + 0.12 * math.sin(7 * an); v.co.x *= k; v.co.y *= k
    pud.data.materials.append(wet)
    for f, sc_ in ((1, 0.05), (D._F(s.T(0.56)), 1.0)):
        pud.scale = (sc_ * 1.3, sc_ * 0.8, 1); pud.keyframe_insert("scale", frame=f)
    for k in range(16):                                                # it runs off his hand the whole time he holds it
        t = 0.02 + 0.032 * k; s.sc.frame_set(D._F(s.T(t))); p = st.matrix_world.translation.copy()
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03, segments=12, ring_count=8, location=p); d = bpy.context.active_object; d.scale = (1, 1, 1.7)
        d.data.materials.append(water); d.name = f"drip {k}"; bpy.ops.object.shade_smooth()
        s.fall(d, p + Vector((0.03 * (k % 3 - 1), 0, -0.06)), Vector((p.x + 0.03 * (k % 3 - 1), p.y, 0.0)), t, t + 0.05); s.appear(d, t); s.appear(d, t + 0.052, show=False); drops.append(d)
    s.act([(0.02, "look", st), (0.08, "worried"), (0.26, "look", pud), (0.3, "sad"), (0.44, "look", st), (0.68, "look", land), (0.78, "sad"), (0.88, "look", "lens"), (0.92, "shrug")])
    s.happens("the stone drips into a puddle and shrinks to half its size in his hand, and he throws it away into the field", [st, pud] + drops[:4], 0.0, 0.8, moves=[st])
    return s.done()


def photo(p, scale=1.0, ruler=True):
    """the one picture, as the experts marked it: the stone on the road beside the can, a ruler laid under it, a red
    line across it and the number. Returns (root, [the parts that are the measurement])"""
    w, h = 0.2 * D.U * scale, 0.15 * D.U * scale
    root = bpy.data.objects.new("the photo", None); bpy.context.collection.objects.link(root); root.location = p
    def slab(loc, sz, m, nm="photo part"):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.active_object; o.scale = sz; o.data.materials.append(m); o.parent = root; o.name = nm; return o
    slab((0, 0, 0), (w, 0.006, h), _mat("photo paper", (0.96, 0.96, 0.94), 0.5))
    slab((0, -0.004, 0), (w * 0.93, 0.002, h * 0.9), _mat("photo road", (0.07, 0.07, 0.08), 0.9))
    sw = w * 0.40                                                       # the stone is this wide in the print
    so = stone((0, 0, 0), sw / 2 / 0.95, seed=3, name="photo stone"); so.parent = root; so.location = (-w * 0.13, -0.012, -h * 0.06); so.scale = (1, 0.05, 1.0)
    ch = sw * 15.8 / 18.0; cs = ch / (0.158 * D.U)                       # the can beside it, true to the stone
    cn = can((0, 0, 0), cs); cn.parent = root; cn.location = (w * 0.3, -0.012, -h * 0.06 - ch * 0.5); cn.scale = (1, 0.08, 1)
    red = _mat("measure red", (0.9, 0.05, 0.03), 0.5); red.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (0.9, 0.05, 0.03, 1)
    red.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.6
    x0 = -w * 0.13 - sw / 2; z0 = -h * 0.06 - sw * 0.39 - h * 0.05; mark = []
    mark.append(slab((x0 + sw / 2, -0.018, z0), (sw, 0.002, h * 0.018), red, "measure line"))
    for x in (x0, x0 + sw): mark.append(slab((x, -0.018, z0), (h * 0.018, 0.002, h * 0.12), red, "measure end"))
    yl = _mat("ruler yellow", (0.95, 0.72, 0.05), 0.5); blk = _mat("ruler mark", (0.03, 0.03, 0.03), 0.6)
    ru = slab((x0 + sw / 2, -0.014, z0 - h * 0.11), (sw * 8 / 7.1, 0.004, h * 0.12), yl, "ruler")
    inch = sw / 7.1
    for i in range(0, 8):
        mark.append(slab((x0 + inch * i, -0.017, z0 - h * 0.08), (h * 0.008, 0.002, h * 0.05), blk, "ruler tick"))
    bpy.ops.object.text_add(location=(0, 0, 0)); tx = bpy.context.active_object; tx.data.body = "7 INCHES"; tx.data.align_x = 'CENTER'; tx.data.size = h * 0.22
    slab((0, -0.008, h * 0.31), (w * 0.93, 0.002, h * 0.3), _mat("photo header", (0.97, 0.97, 0.95), 0.5), "photo header")
    ink = _mat("record ink", (0.02, 0.02, 0.03), 0.5); tx.data.extrude = 0.001; tx.data.materials.append(ink); tx.parent = root; tx.location = (0, -0.02, h * 0.3); tx.data.size = h * 0.19; tx.rotation_euler = (math.radians(90), 0, 0); tx.name = "seven inches"
    gold = _mat("record gold", (0.95, 0.7, 0.1), 0.3, 0.8)
    bpy.ops.object.text_add(location=(0, 0, 0)); rc = bpy.context.active_object; rc.data.body = "TEXAS RECORD"; rc.data.align_x = 'CENTER'; rc.data.size = h * 0.1
    rc.data.extrude = 0.001; rc.data.materials.append(_mat("stamp red", (0.55, 0.0, 0.0), 0.5)); rc.parent = root; rc.location = (0, -0.02, h * 0.185); rc.data.size = h * 0.1; rc.data.offset = h * 0.004; rc.data.extrude = 0.002; rc.rotation_euler = (math.radians(90), 0, 0); rc.name = "texas record"
    mark += [tx]; root["stamp"] = rc.name; root["ruler"] = ru.name
    for i in range(0, 8):
        t_ = slab((0, 0, 0), (1, 1, 1), blk, "ruler tick"); t_.parent = ru; t_.location = ((i - 3.55) / 8.0, -0.6, 0.2); t_.scale = (0.012, 0.3, 0.5)
    return root, mark


def shot5():
    """the records office, two years on: the one photo blown up on the wall beside him; he lays the ruler under the
    stone, the red line snaps across it, and SEVEN INCHES and the record land in ink"""
    s = D.Shot(globals(), "records_office"); s.room(floor="wood_floor", tint="#DDE6D2", w=(-2.4, 2.4), window=(-1.9, -0.6), sun_az=-140, floor_tile=1.4)
    s.hero(u=0.24, height=0.5, face_v=0.5, cam_h=0.58)
    s.model("wooden_bookshelf_worn", at=(1.9, 2.4, 0), yaw=180); s.model("side_table_01", at=(-1.5, 1.9, 0))
    fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); d0 = (-s.C).dot(fh); SC = 5.4
    B = s.at(0.65, d0 + 0.3); B.z = 0.62 * D.U
    ph, mark = photo(B, SC); to = s.C - B; ph.rotation_euler = (0, 0, math.atan2(to.y, to.x) + math.pi / 2)   # its face to the lens
    bpy.context.view_layer.update()
    ru = bpy.data.objects[ph["ruler"]]; home = ru.matrix_world.translation.copy(); mw = ru.matrix_world.copy()
    ru.parent = None; ru.matrix_world = mw; bpy.context.view_layer.update()
    s.handle(ru, [(0.0, (0.6, 0.6, -0.6)), (0.2, (0.6, 0.6, -0.6)), (0.46, home), (1.0, home)], side="R", back=None)
    for m in mark: s.appear(m, 0.5)
    s.appear(bpy.data.objects[ph["stamp"]], 0.66)
    s.act([(0.02, "look", ph), (0.12, "look", "lens"), (0.22, "look", ph), (0.5, "surprised"), (0.56, "whoa"), (0.7, "look", "lens"), (0.78, "face", "happy"), (0.9, "look", "lens")])
    s.happens("the photo of the stone beside the can hangs blown up beside him; he lays a ruler under the stone and a red line marks it seven inches wide, a Texas record", [ph, ru], 0.1, 0.66, moves=[ru])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
