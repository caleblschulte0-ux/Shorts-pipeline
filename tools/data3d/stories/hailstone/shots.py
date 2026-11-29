"""the Texas record hailstone (Vigo Park, 2 June 2024; made the record 30 April 2026): a daily-pipeline short staged
with store/director.py. Five beats, five BUILT places, one locked lens each. In every beat Data has the stone in his
own hand (s.handle) or the hail is coming down on him."""
import math, random
import bpy
from mathutils import Vector
import director as D

BIG = 1.5
STONE = 2.3    # the stone was 18 cm across: drawn this many times its size so it reads on a phone


def _mat(name, col, rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        if k in b.inputs: b.inputs[k].default_value = v
    return m


def _ice(name="hail ice"):
    """cloudy white ice: milky inside, wet on the outside"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = _mat(name, (0.93, 0.96, 1.0), 0.16)
    b = m.node_tree.nodes["Principled BSDF"]
    for k, v in (("Subsurface Weight", 0.9), ("Subsurface Scale", 0.03), ("Coat Weight", 0.6), ("Coat Roughness", 0.05), ("IOR", 1.31)):
        if k in b.inputs: b.inputs[k].default_value = v
    if "Subsurface Radius" in b.inputs: b.inputs["Subsurface Radius"].default_value = (0.8, 0.9, 1.0)
    return m


def stone(p, r, seed=1, name="hailstone", lumps=0.34):
    """a hailstone: a knobbly lump of ice, wider than it is tall, covered in rounded knuckles"""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=r, location=p); o = bpy.context.active_object; o.name = name
    rnd = random.Random(seed); knobs = [(Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized(), rnd.uniform(0.5, 1.0)) for _ in range(16)]
    for v in o.data.vertices:
        d = v.co.normalized(); k = 0.0
        for kd, ka in knobs: k = max(k, ka * max(0.0, d.dot(kd) - 0.55) / 0.45)
        v.co = d * r * (1.0 - lumps * 0.5 + lumps * k); v.co.z *= 0.8
    bpy.ops.object.shade_smooth(); o.data.materials.append(_ice())
    return o


def can(p, scale=1.0):
    """an empty energy drink can: tall, black, a green band, a silver top"""
    h = 0.158 * D.U * scale; r = 0.033 * D.U * scale
    blk = _mat("can black", (0.015, 0.015, 0.017), 0.35, 0.7); grn = _mat("can green", (0.2, 0.75, 0.08), 0.4, 0.3); top = _mat("can top", (0.8, 0.8, 0.82), 0.25, 1.0)
    root = bpy.data.objects.new("energy can", None); bpy.context.collection.objects.link(root); root.location = p
    for z, rr, hh, m in ((h * 0.5, r, h * 0.92, blk), (h * 0.5, r * 1.012, h * 0.2, grn), (h * 0.975, r * 0.9, h * 0.05, top), (h * 0.02, r * 0.9, h * 0.04, top)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=rr, depth=hh, location=(0, 0, z)); o = bpy.context.active_object
        bpy.ops.object.shade_smooth(); o.data.materials.append(m); o.parent = root; o.name = "energy can part"
    return root


def hail(s, n, t0, t1, seed=0, near=(0.08, 0.95), depth=(1.2, 7.0), r=(0.03, 0.05), keep=()):
    """hail coming down: n stones fall one after another between t0 and t1, hit the ground, bounce and lie there.
    keep: spots (u, depth) where one has to land (beside him)"""
    rnd = random.Random(seed); out = []
    for k in range(n):
        u, dp = keep[k] if k < len(keep) else (rnd.uniform(*near), rnd.uniform(*depth))
        g = s.at(u, dp); rr = rnd.uniform(*r) * D.U * 2.2
        o = stone((g.x, g.y, 6.0), rr, seed=seed * 31 + k, name=f"hail {seed} {k}", lumps=0.12)
        t = t0 + (t1 - t0) * (k + rnd.uniform(0, 0.6)) / n
        s.fall(o, Vector((g.x + 0.5, g.y, 5.5)), Vector((g.x, g.y, rr * 0.7)), t, t + 0.035, spin=(200, 90, 0), bounce=0.25)
        s.appear(o, t); out.append(o)
    return out


def shot1():
    """the farm road under the storm: he lifts the stone up to the lens with hail coming down behind him"""
    s = D.Shot(globals(), "storm_road"); s.sky("evening", sun_az=40); s.ground("grass", area=(-14, 14, -6, 30), relief=0.05)
    s.kit("road", a=(-14, 4.2), b=(14, 5.6), width=2.6)
    s.hero(u=0.42, height=0.46, face_v=0.5, cam_h=0.55)
    s.kit("house", loc=(5.0, 11.0, 0), yaw=-8, seed=31, storeys=1, wall="#B8402E", roof="#5A5F66", weather=0.3)       # a red farm building across the road
    for k, (x, y) in enumerate(((-4.5, 7.5), (-2.8, 8.2), (1.2, 8.0), (8.0, 7.4))): s.model(("shrub_02", "shrub_03", "shrub_01")[k % 3], at=(x, y, 0), yaw=70 * k)
    st = stone((0, 0, 1.0), 0.09 * D.U * STONE, seed=3)
    s.handle(st, [(0.0, "low"), (0.12, "low"), (0.3, (0.85, 0.35, -0.35)), (0.62, (0.85, 0.35, -0.35)), (0.8, (0.65, 0.3, -0.4))], side="R", back=None)
    hs = hail(s, 16, 0.05, 0.9, seed=1, depth=(2.0, 7.5), keep=((0.78, 1.6), (0.12, 1.9)))
    s.act([(0.02, "look", st), (0.1, "surprised"), (0.3, "look", "lens"), (0.4, "look", st), (0.55, "look", "lens"), (0.68, "look", hs[0]), (0.72, "alarmed"), (0.86, "look", "lens")])
    s.happens("he lifts a hailstone the size of a pineapple up to the lens while hail comes down round him", [st], 0.1, 0.65, moves=[st])
    return s.done()


def shot2():
    """the ditch: softball hail lands round him as he walks up to the big one lying in the mud"""
    s = D.Shot(globals(), "hail_ditch"); s.sky("overcast", sun_az=-120); s.ground("grass", area=(-14, 14, -6, 30), relief=0.14, seed=4)
    s.kit("road", a=(-14, 7.5), b=(14, 6.2), width=2.4)
    s.hero(u=0.3, height=0.4, face_v=0.5, cam_h=0.5)
    s.model("concrete_road_barrier", at=(-2.6, 5.2, 0), yaw=12); s.model("old_tyre", at=(1.6, 2.6, 0), yaw=40)
    s.kit("house", loc=(-5.5, 12.5, 0), yaw=14, seed=37, storeys=2, wall="#E4E0D4", roof="#7A3B2E", weather=0.3)
    for k, (x, y) in enumerate(((3.5, 5.0), (5.0, 5.6), (-5.0, 4.6))): s.model(("shrub_01", "shrub_03", "shrub_02")[k], at=(x, y, 0), yaw=50 * k)
    g = s.spot(0.66, 0.14); big = stone((g.x, g.y, 0.09 * D.U * STONE * 0.6), 0.09 * D.U * STONE, seed=3, name="the big one")
    hs = hail(s, 14, 0.04, 0.7, seed=5, depth=(1.4, 6.0), r=(0.035, 0.05), keep=((0.5, 1.5), (0.14, 1.7), (0.85, 2.2)))
    s.shake(0.2, amp=0.01, dur=0.3)
    s.act([(0.02, "look", hs[0]), (0.08, "alarmed"), (0.2, "look", hs[1]), (0.24, "whoa"), (0.4, "look", big), (0.44, "step", (0.06, -0.04)), (0.6, "surprised"), (0.7, "look", "lens"), (0.76, "look", big), (0.9, "wry")])
    s.happens("hail the size of softballs lands round him and he finds one far bigger lying in the ditch", hs + [big], 0.04, 0.7, moves=hs)
    return s.done()


def shot3():
    """the gravel shoulder: the stone in one hand, the empty can in the other, held side by side"""
    s = D.Shot(globals(), "gravel_shoulder"); s.sky("sunset", sun_az=70); s.ground("gravel", area=(-14, 14, -6, 30), relief=0.03)
    s.kit("road", a=(-5.0, -6), b=(-9.0, 30), width=2.6)
    s.hero(u=0.5, height=0.56, face_v=0.56, cam_h=0.6)
    s.model("barrel_03", at=(1.9, 3.4, 0)); s.model("metal_toolbox", at=(-1.3, 2.4, 0), yaw=30)
    s.kit("house", loc=(4.5, 12.0, 0), yaw=-15, seed=41, storeys=1, wall="#C9B79A", roof="#4E5A4A", weather=0.35)
    s.model("fire_hydrant", at=(-1.9, 3.6, 0)); s.model("shrub_02", at=(3.6, 6.0, 0))
    st = stone((0, 0, 1.0), 0.09 * D.U * STONE, seed=3); cn = can((0, 0, 1.0), 1.25)
    s.handle(st, [(0.0, "chest"), (0.2, "chest"), (0.36, (0.8, 0.6, -0.42)), (1.0, (0.8, 0.6, -0.42))], side="R", back=None)
    s.handle(cn, [(0.0, "low"), (0.3, "low"), (0.48, (0.8, 0.75, -0.2)), (1.0, (0.8, 0.75, -0.2))], side="L", back=None, under=0.0)
    s.act([(0.02, "look", st), (0.2, "look", "lens"), (0.34, "look", cn), (0.5, "look", st), (0.56, "surprised"), (0.68, "look", cn), (0.78, "look", "lens"), (0.84, "face", "pleased")])
    s.happens("he holds the stone up in one hand and an empty can in the other, side by side", [st, cn], 0.2, 0.55, moves=[st, cn])
    return s.done()


def shot4():
    """the field as the sky clears: it drips and shrinks in his hand, and he throws it back"""
    s = D.Shot(globals(), "clearing_field"); s.sky("afternoon", sun_az=-150); s.ground("meadow", area=(-14, 14, -6, 30), relief=0.08)
    s.hero(u=0.36, height=0.46, face_v=0.52, cam_h=0.5)
    s.model("boulder_01", at=(3.4, 5.5, 0)); s.model("island_tree_01", at=(-3.0, 7.0, 0)); s.model("shrub_03", at=(1.5, 6.5, 0)); s.model("shrub_01", at=(5.5, 8.0, 0))
    st = stone((0, 0, 1.0), 0.09 * D.U * STONE, seed=3)
    s.handle(st, [(0.0, (0.85, 0.35, -0.35)), (0.44, (0.85, 0.35, -0.35)), (0.52, "chest"), (0.6, "up")], side="R", back=0.5)
    T = 0.6; s.sc.frame_set(D._F(s.T(T))); a = st.matrix_world.translation.copy(); land = s.at(0.8, 2.6)
    s.fall(st, a, Vector((land.x, land.y, 0.06)), T, T + 0.16, spin=(260, 140, 0), bounce=0.2)
    for f, k in ((1, 1.0), (D._F(s.T(0.5)), 0.6)):                    # it is melting: smaller by the time he lets go
        st.scale = (k, k, k); st.keyframe_insert("scale", frame=f)
    water = _mat("melt water", (0.8, 0.9, 1.0), 0.05, 0.0); drops = []
    for k in range(9):                                                 # it drips off his hand the whole time he holds it
        t = 0.03 + 0.05 * k; s.sc.frame_set(D._F(s.T(t))); p = st.matrix_world.translation.copy()
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.028, segments=10, ring_count=6, location=p); d = bpy.context.active_object; d.scale = (1, 1, 1.6)
        d.data.materials.append(water); d.name = f"drip {k}"; bpy.ops.object.shade_smooth()
        s.fall(d, p + Vector((0.01 * (k % 3 - 1), 0, -0.05)), Vector((p.x, p.y, 0.0)), t, t + 0.045); s.appear(d, t); s.appear(d, t + 0.047, show=False); drops.append(d)
    s.act([(0.02, "look", st), (0.08, "worried"), (0.26, "look", "lens"), (0.3, "sad"), (0.44, "look", st), (0.62, "look", land), (0.74, "sad"), (0.86, "look", "lens"), (0.9, "shrug")])
    s.happens("the stone drips and shrinks in his hand, and he throws it away into the field", [st], 0.0, 0.75, moves=[st])
    return s.done()


def photo(p, scale=1.0):
    """the one picture: a print of the stone lying on the road beside the can, a white border round it"""
    w, h = 0.2 * D.U * scale, 0.15 * D.U * scale
    root = bpy.data.objects.new("the photo", None); bpy.context.collection.objects.link(root); root.location = p
    def slab(loc, sz, m, nm="photo part"):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.active_object; o.scale = sz; o.data.materials.append(m); o.parent = root; o.name = nm; return o
    slab((0, 0, 0), (w, 0.004, h), _mat("photo paper", (0.95, 0.95, 0.93), 0.5))
    slab((0, -0.003, 0), (w * 0.9, 0.002, h * 0.86), _mat("photo road", (0.13, 0.13, 0.14), 0.8))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=h * 0.4, segments=20, ring_count=12, location=(-w * 0.16, -0.004, -h * 0.04)); o = bpy.context.active_object
    o.scale = (1.15, 0.06, 0.9); o.data.materials.append(_mat("photo ice", (0.95, 0.97, 1.0), 0.5)); o.parent = root; o.name = "photo part"
    slab((w * 0.26, -0.004, -h * 0.02), (h * 0.12, 0.002, h * 0.52), _mat("photo can", (0.02, 0.02, 0.02), 0.5))
    slab((w * 0.26, -0.0045, -h * 0.02), (h * 0.125, 0.002, h * 0.1), _mat("photo can band", (0.2, 0.75, 0.08), 0.5))
    return root


def ruler(p, scale=1.0):
    """a yellow ruler with black inch marks"""
    L = 0.22 * D.U * scale
    root = bpy.data.objects.new("ruler", None); bpy.context.collection.objects.link(root); root.location = p
    y = _mat("ruler yellow", (0.95, 0.72, 0.05), 0.5); k = _mat("ruler mark", (0.03, 0.03, 0.03), 0.6)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0)); o = bpy.context.active_object; o.scale = (L, 0.004, L * 0.14); o.data.materials.append(y); o.parent = root; o.name = "ruler part"
    for i in range(1, 8):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-L / 2 + L * i / 8, -0.003, L * 0.035)); m = bpy.context.active_object
        m.scale = (L * 0.008, 0.002, L * 0.07); m.data.materials.append(k); m.parent = root; m.name = "ruler part"
    return root


def shot5():
    """the records office, two years on: he holds the photo up and puts a ruler to it"""
    s = D.Shot(globals(), "records_office"); s.room(floor="wood_floor", tint="#DDE6D2", w=(-2.4, 2.4), window=(-1.9, -0.6), sun_az=-140, floor_tile=1.4)
    s.hero(u=0.44, height=0.56, face_v=0.56, cam_h=0.6)
    s.model("wooden_bookshelf_worn", at=(1.5, 2.2, 0), yaw=180); s.model("side_table_01", at=(-1.5, 1.9, 0)); s.model("potted_plant_02", at=(0.2, 2.1, 0))
    ph = photo((0, 0, 1.0), BIG * 1.9); ru = ruler((0, 0, 1.0), BIG * 1.5)
    s.handle(ph, [(0.0, "chest"), (0.16, "chest"), (0.3, (0.8, 0.5, -0.05)), (1.0, (0.8, 0.5, -0.05))], side="R", back=None, under=0.1 * D.U * BIG)
    s.handle(ru, [(0.0, "low"), (0.36, "low"), (0.52, (0.8, -0.5, -0.3)), (1.0, (0.8, -0.5, -0.3))], side="L", back=None, under=0.0)
    s.act([(0.02, "look", "lens"), (0.14, "look", ph), (0.3, "look", "lens"), (0.42, "look", ru), (0.54, "look", ph), (0.6, "surprised"), (0.72, "look", "lens"), (0.76, "face", "happy"), (0.9, "look", "lens")])
    s.happens("he holds up the one photo of the stone beside the can and puts a ruler to it", [ph, ru], 0.16, 0.55, moves=[ph, ru])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
