"""Canada's wildfires hid under the snow (CBC, the Globe and Mail, CTV, the BC Wildfire Service, 2024: after the record
2023 season, 106 fires were still listed as active in British Columbia on New Year's Day, where a normal winter has a
couple dozen; they smouldered deep in organic soil a record dry summer had baked; the Patry Creek fire, lit by
lightning in July 2023, came back out of the melting snow in May 2024 and grew toward Fort Nelson, which was evacuated;
crews now scan for them all winter with infrared cameras). Five built places, one locked lens each: a snowy spruce
forest where he digs at a curl of smoke and fire comes up out of the snow under his shovel; a frozen lake at dusk with
one smoke on the far shore, then four more; a spring forest edge where the melting snow slumps and flames burst up the
dry spruce beside him; a cutaway trench through snow and peat where his probe goes in and fire creeps along the roots
like veins; a floodlit crew camp at night where his heat camera finds the glow right under his boots."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX
import fx_vehicles as FXV

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _key(o, path, keys, s):
    for t, v in keys:
        setattr(o, path, v); o.keyframe_insert(path, frame=D._F(s.T(t)))


def caused(s, *objs):
    s._caused = getattr(s, "_caused", set()) | {o.name for o in objs}


def emissive(name, col, strength, rough=0.6):
    m = bpy.data.materials.get(name)
    if m: return m
    m = K.mat(name, col, rough=rough); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*K.lin(col), 1); b.inputs["Emission Strength"].default_value = strength
    return m


def dim(s, m, keys, full):
    """a lit material's glow, keyed: keys [(t, 0..1)] shares of the shot"""
    b = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for t, v in keys: b.default_value = full * v; b.keyframe_insert("default_value", frame=D._F(s.T(t)))


def cone(name, loc, r, h, m, v=14, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=0.0, depth=h, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def snow_mat():
    return FX.ph_mat("snow_02", scale=1.5, tint="#F4F7FB", name="snow cover", bump=0.8)


def bark():
    return FX.ph_mat("bark_brown_02" if FX.have("bark_brown_02") else "brown_mud", scale=0.4, tint="#3A2A1E", name="spruce bark", bump=1.2)


def needles_mat(dry=False, snow=True):
    """spruce needles: deep green (rust brown when dry), and where snow=True the up-facing sides of the boughs carry
    snow, broken up by noise so it lies in clumps, not stripes"""
    name = "spruce needles" + (" dry" if dry else "") + (" snowy" if snow else "")
    m = bpy.data.materials.get(name)
    if m: return m
    base = "#3E4428" if dry else "#1F3A28"
    m = K.mat(name, base, rough=0.85); nt = m.node_tree; N = nt.nodes; L = nt.links
    bs = N["Principled BSDF"]
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 9.0; nz.inputs["Detail"].default_value = 4.0
    tone = N.new("ShaderNodeMixRGB"); tone.blend_type = 'MULTIPLY'; tone.inputs[0].default_value = 0.35
    tone.inputs[1].default_value = (*K.lin(base), 1); L.new(nz.outputs["Color"], tone.inputs[2])
    out = tone
    if dry:                                          # dead needles in rust patches among the living olive ones
        nz2 = N.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 4.0; nz2.inputs["Detail"].default_value = 3.0
        mr2 = N.new("ShaderNodeMapRange"); mr2.inputs["From Min"].default_value = 0.45; mr2.inputs["From Max"].default_value = 0.6
        L.new(nz2.outputs["Fac"], mr2.inputs["Value"])
        rust = N.new("ShaderNodeMixRGB"); L.new(mr2.outputs["Result"], rust.inputs[0]); L.new(tone.outputs[0], rust.inputs[1])
        rust.inputs[2].default_value = (*K.lin("#7A4A1E"), 1); out = rust
    if snow:
        geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
        add = N.new("ShaderNodeMath"); add.operation = 'ADD'; L.new(sep.outputs["Z"], add.inputs[0]); L.new(nz.outputs["Fac"], add.inputs[1])
        mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.95; mr.inputs["From Max"].default_value = 1.15
        L.new(add.outputs[0], mr.inputs["Value"])
        mix = N.new("ShaderNodeMixRGB"); L.new(mr.outputs["Result"], mix.inputs[0]); L.new(tone.outputs[0], mix.inputs[1])
        mix.inputs[2].default_value = (*K.lin("#F2F5FA"), 1); out = mix
    L.new(out.outputs[0], bs.inputs["Base Color"])
    return m


def spruce(name, p, h, seed=0, snow=True, dry=False):
    """a northern spruce, a REAL model (assets/models.json "spruce"; caaleb 2026-12-14: no more trees built from cones),
    h world units tall, turned at random; snow lies on whatever faces up (snow=True); dry=True: browned by a dry year"""
    import json, os
    es = json.load(open(os.path.join(os.path.dirname(D.__file__), "..", "assets", "models.json")))["spruce"]
    rnd = random.Random(seed)
    o = FX.ov_model(es[seed % len(es)]["uid"], loc=tuple(p), yaw=rnd.uniform(0, 2 * math.pi), height=h, name=name, snow=snow)
    if dry:
        for c in o.children_recursive:
            if c.type == 'MESH':
                for sl in c.material_slots:
                    if sl.material and "dry" not in sl.material.name:
                        m = sl.material.copy(); m.name = sl.material.name + " dry"
                        bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
                        if bs is not None:
                            hsv = m.node_tree.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Hue"].default_value = 0.42
                            hsv.inputs["Saturation"].default_value = 0.8; hsv.inputs["Value"].default_value = 0.9
                            src = bs.inputs["Base Color"]
                            if src.links: m.node_tree.links.new(src.links[0].from_socket, hsv.inputs["Color"])
                            else: hsv.inputs["Color"].default_value = src.default_value
                            m.node_tree.links.new(hsv.outputs[0], src)
                        sl.link = 'OBJECT'; sl.material = m
    return o


def forest(s, name, rows, seed=0, snow=True, dry=False):
    """spruce at (u, depth, height) frame positions"""
    rnd = random.Random(seed)
    for k, (u, d, h) in enumerate(rows):
        spruce(f"{name} {k}", s.at(u, d), h * rnd.uniform(0.9, 1.1), seed=seed + k, snow=snow, dry=dry)


def tree_line(s, name, y, x0, x1, n, h, seed=0, snow=True):
    """a far wall of spruce along a shore or a ridge, world x0..x1 across at depth y"""
    rnd = random.Random(seed)
    for k in range(n):
        u = x0 + (x1 - x0) * (k + rnd.uniform(-0.3, 0.3)) / n
        p = s.at(0.5, y + rnd.uniform(-2, 2)) + Vector((s.rt.x, s.rt.y, 0)).normalized() * u
        spruce(f"{name} {k}", p, h * rnd.uniform(0.7, 1.25), seed=seed + k, snow=snow)


def drift(name, p, r, sq=0.28, seed=0):
    """a wind-packed drift: a long low dome sunk into the ground, a few broken crust chunks on its back (no clean disc)"""
    rnd = random.Random(seed)
    o = K.sph(name, tuple(p - Vector((0, 0, r * sq * 0.45))), r, snow_mat(), scale=(1.0, rnd.uniform(0.45, 0.7), sq * 0.8), seg=24, ring=12)
    o.rotation_euler = (0, 0, rnd.uniform(0, 6.3))
    for j in range(3):
        a = rnd.uniform(0, 6.3); q = p + Vector((math.cos(a) * r * 0.4, math.sin(a) * r * 0.25, r * sq * 0.25))
        FX.block(name + " crust", tuple(q), r * rnd.uniform(0.12, 0.22), snow_mat(), rnd, squash=0.4)
    return o


def smoke_hole(s, name, p, r=0.22, t_on=0.0, glow_power=40.0, h=4.0, w=0.5, seed=0.0, lean=(0.2, 0.05), col=(0.42, 0.42, 0.44), dens=2.6, glow=12.0):
    """a hole melted in the snow, its throat glowing deep orange from the fire under it, a curl of smoke rising out
    of it from t_on (a share of the shot)"""
    sm = snow_mat(); rnd = random.Random(int(seed * 10) + 3)
    rim = None
    for k in range(9):                                    # the melted lip: lumps of wet snow round a ragged hole
        a_ = 2 * math.pi * k / 9 + rnd.uniform(-0.2, 0.2); rr = r * rnd.uniform(1.05, 1.35)
        o = K.sph(name + " rim", tuple(p + Vector((math.cos(a_) * rr, math.sin(a_) * rr, 0.0))), r * rnd.uniform(0.35, 0.55), sm,
                  scale=(1.0, rnd.uniform(0.7, 1.0), rnd.uniform(0.35, 0.55)), seg=14, ring=8)
        rim = rim or o
    pit = K.sph(name + " pit", tuple(p + Vector((0, 0, 0.005))), r * 1.05, _mat("melt pit char", "#16100C", rough=0.95), scale=(1.0, 0.9, 0.12), seg=20, ring=10)
    em = emissive(f"{name} embers", "#FF4A08", 0.0)
    coal = None
    for k in range(7):                                    # glowing coals at the bottom of the hole, between charred roots
        q = p + Vector((rnd.uniform(-0.55, 0.55) * r, rnd.uniform(-0.45, 0.45) * r, 0.02))
        o = K.sph(name + " embers", tuple(q), r * rnd.uniform(0.18, 0.32), em, scale=(1.0, rnd.uniform(0.6, 1.0), 0.45), seg=12, ring=8)
        coal = coal or o
    dim(s, em, [(0.0, 0.0 if t_on > 0 else 1.0), (max(0.0, t_on), 0.0 if t_on > 0 else 1.0), (min(1.0, t_on + 0.06), 1.0), (1.0, 1.0)], glow * 0.4)
    ks = [(0.0, 0.0), (s.T(t_on), 0.0), (s.T(min(1.0, t_on + 0.15)), 1.0), (s.T(1.0), 1.0)] if t_on > 0 else None
    FX.smoke_column(base=tuple(p + Vector((0, 0, 0.02))), w=w, h=h, lean=lean, col=col, dens=dens, seed=seed, keys=ks, rise=0.9, name=name + " smoke")
    s.glow(p + Vector((0, 0, 0.12)), power=glow_power, col=(1.0, 0.42, 0.12), r=0.2, name=name + " glow",
           keys=[(0.0, 0.0 if t_on > 0 else 1.0), (max(0.0, t_on), 0.0 if t_on > 0 else 1.0), (min(1.0, t_on + 0.08), 1.0), (1.0, 1.0)])
    return rim, pit, coal


def person(name, shirt, pants="#3A4458", skin="#C89A7A", hair="#3A2A1E", h=1.2):
    """a standing person, every part a direct child of the root at the feet, front -Y"""
    root = _E(name); k = h / 1.2
    def P(o): o.parent = root; o.matrix_parent_inverse.identity(); return o
    sk = _mat(f"skin {skin}", skin, rough=0.55); sh = _mat(f"shirt {shirt}", shirt, rough=0.8)
    tr = _mat(f"trousers {pants}", pants, rough=0.8); hr = _mat(f"hair {hair}", hair, rough=0.7)
    shoe = _mat("boot dark", "#2A2624", rough=0.6)
    for sx in (-1, 1):
        P(K.box(name + " boot", (sx * 0.06 * k, -0.03 * k, 0.04 * k), (0.09 * k, 0.16 * k, 0.08 * k), shoe, bev=0.02 * k))
        P(K.capsule(name + " leg", (sx * 0.06 * k, 0, 0.1 * k), (sx * 0.06 * k, 0, 0.5 * k), 0.055 * k, tr, seg=12))
    P(K.capsule(name + " torso", (0, 0, 0.56 * k), (0, 0, 0.84 * k), 0.15 * k, sh, seg=16))
    P(K.sph(name + " head", (0, 0, 1.04 * k), 0.095 * k, sk, scale=(0.92, 1.0, 1.1), seg=22, ring=12))
    P(K.sph(name + " toque", (0, 0.01 * k, 1.1 * k), 0.1 * k, _mat("toque red", "#A8281E", rough=0.9), scale=(1.0, 1.0, 0.75), seg=22, ring=12))
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        P(K.sph(name + " eye", (sx * 0.03 * k, -0.085 * k, 1.05 * k), 0.011 * k, eye, seg=10, ring=8))
        P(K.capsule(name + " upper arm", (sx * 0.18 * k, 0, 0.82 * k), (sx * 0.2 * k, 0, 0.62 * k), 0.045 * k, sh, seg=10))
        P(K.capsule(name + " forearm", (sx * 0.2 * k, 0, 0.62 * k), (sx * 0.2 * k, -0.08 * k, 0.48 * k), 0.04 * k, sh, seg=10))
    return root


def firefighter(name, loc, yaw, h=1.25):
    """a BC wildfire crew member: a yellow fire shirt with a reflective band, green trousers, a hard hat"""
    p = person(name, "#E2B21E", pants="#3E4A30", h=h); k = h / 1.2
    band = _mat("reflective band", "#DADCD6", rough=0.3, metal=0.3)
    c = K.cyl(name + " band", (0, 0, 0.66 * k), 0.152 * k, 0.03 * k, band, v=20); c.parent = p; c.matrix_parent_inverse.identity()
    hm = _mat("hard hat white", "#F0F0EC", rough=0.3)
    o = K.sph(name + " hard hat", (0, 0.0, 1.12 * k), 0.11 * k, hm, scale=(1.0, 1.05, 0.7), seg=20, ring=10); o.parent = p; o.matrix_parent_inverse.identity()
    o = K.cyl(name + " hard hat brim", (0, -0.02 * k, 1.08 * k), 0.125 * k, 0.012 * k, hm, v=20); o.parent = p; o.matrix_parent_inverse.identity()
    p.location = tuple(loc); p.rotation_euler = (0, 0, yaw)
    return p


def shovel():
    """a long steel snow-and-dirt shovel: an ash handle, a D grip, a pointed blade (built along +Z from the grip)"""
    o = _E("shovel")
    wood = _mat("shovel ash", "#A9814E", rough=0.55); steel = _mat("shovel steel", "#5E646A", rough=0.35, metal=0.85)
    K.cyl("shovel handle", (0, 0, -0.15), 0.012, 0.36, wood, v=10, parent=o)          # his hand is at the origin, near the top
    K.box("shovel grip", (0, 0, 0.035), (0.07, 0.016, 0.02), _mat("grip black", "#1C1C1C", rough=0.6), bev=0.006, parent=o)
    K.cyl("shovel socket", (0, 0, -0.35), 0.017, 0.06, steel, v=12, parent=o)
    K.box("shovel blade", (0, 0.0, -0.43), (0.13, 0.012, 0.15), steel, bev=0.008, parent=o)
    return o


# ======================================================================================================= shot 1
def shot1():
    """FEELING: mystery, then the jolt (score: mystery). TECHNIQUE: a low lens in the snow with the curl of smoke
    climbing over him, held still; the shot opens on the thing itself, smoke out of a perfect snowfield. Blocking:
    snow-laden spruce boughs soft at the frame edge, Data and the smoking hole in the middle, the white forest deep
    behind. Light: low cold winter sun from the side, blue shadows. Performance: he drives the shovel into the snow
    beside the smoke twice; the second time the snow under it caves in orange and a flame jumps up at him; his face
    turns once, from curious to alarmed. The cut: the orange glow in the white hands to the glowing shore of shot 2."""
    s = D.Shot(globals(), "bc_spruce_snowfield_smoking_hole")
    s.sky("day", sun_az=-70, strength=0.75)
    s.hero(u=0.3, height=0.3, face_v=0.42, cam_h=0.55, yaw=24)
    s.ground("snow", area=(-30, 30, -6, 60), relief=0.08, tint="#F2F5FA")
    forest(s, "spruce", [(-0.1, 3.0, 2.6), (1.05, 3.4, 2.9), (0.2, 6.0, 3.4), (0.85, 6.5, 3.6), (-0.3, 8.0, 3.8), (1.3, 9.0, 3.6),
                          (0.55, 11.0, 4.2), (0.05, 13.0, 4.4), (1.0, 14.0, 4.6), (0.4, 17.0, 5.0), (-0.4, 18.0, 4.8), (1.5, 20.0, 5.2)], seed=3)
    tree_line(s, "far spruce", 32.0, -26.0, 26.0, 26, 6.0, seed=40)
    for k, (u, d, r) in enumerate(((0.1, 4.5, 0.8), (0.95, 5.0, 0.7), (0.5, 8.0, 1.0))):
        drift(f"snow drift {k}", s.at(u, d), r, sq=0.18, seed=k)
    # his shovel: two strikes into the smooth snow at his side; the second breaks through into the fire under it
    sh = shovel()
    up = (0.45, 0.85, 0.12); down = (0.55, 0.95, -0.5); rest = (0.4, 0.8, -0.3)
    s.act([(0.74, "turn", 0, 1.0)])   # he turns from the burst to us: the whole body, keyed before the hand so it follows
    s.handle(sh, [(0.0, rest), (0.08, rest), (0.15, up), (0.24, down), (0.32, up), (0.42, down), (0.5, down), (0.6, up), (0.7, rest), (1.0, rest)],
             side="R", back=None, both=False, under=0.0, lead=0.3)
    # the blade leans OUT from his side (away from his feet), more when raised, and bites in on each strike
    sh0 = s.hand_point("R", (0.0, 0.0, 0.0), 0.0); sh1 = s.hand_point("R", (0.0, 1.0, 0.0), 0.0)
    out = Vector((sh1.x - sh0.x, sh1.y - sh0.y, 0.0)).normalized()
    sh.rotation_mode = 'QUATERNION'
    for t, a in ((0.0, 18), (0.15, 38), (0.24, 16), (0.32, 38), (0.42, 16), (0.5, 16), (0.6, 30), (0.7, 18), (1.0, 18)):
        tip = (out * math.sin(RAD(a)) - Vector((0, 0, math.cos(RAD(a))))).normalized()
        sh.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(tip); sh.keyframe_insert("rotation_quaternion", frame=D._F(s.T(t)))
    s.sc.frame_set(D._F(s.T(0.42))); bpy.context.view_layer.update()
    bl = bpy.data.objects["shovel blade"].matrix_world.translation
    hole = Vector((bl.x, bl.y, 0.0))
    # before: an unbroken mound of snow with one thin wisp of smoke curling out of it
    cap = K.sph("snow cap", tuple(hole + Vector((0, 0, -0.03))), 0.26, snow_mat(), scale=(1.0, 0.9, 0.42), seg=28, ring=12)
    _key(cap, "scale", [(0.0, Vector((1.0, 0.9, 0.42))), (0.24, Vector((1.0, 0.9, 0.42))), (0.27, Vector((0.97, 0.88, 0.36))), (0.41, Vector((0.97, 0.88, 0.36))), (0.44, Vector((0.3, 0.3, 0.06)))], s)
    s.appear(cap, 0.45, show=False)
    FX.smoke_column(base=tuple(hole + Vector((0.02, 0.0, 0.06))), w=0.14, h=2.2, lean=(0.1, 0.03), col=(0.6, 0.6, 0.62), dens=3.0, seed=1.5,
                    keys=[(0.0, 1.0), (s.T(0.42), 1.0), (s.T(0.48), 0.0), (s.T(1.0), 0.0)], rise=0.7, name="wisp smoke")
    # under it: a charred pit of glowing coals, and the flame and the smoke once it is open
    K.sph("melt pit", tuple(hole + Vector((0, 0, 0.004))), 0.22, _mat("melt pit char", "#16100C", rough=0.95), scale=(1.0, 0.9, 0.08), seg=24, ring=10)
    em = emissive("pit coals", "#FF2E00", 0.0); rnd = random.Random(5); coals = []
    char = _mat("pit char", "#141010", rough=0.9)
    for k in range(14):                                      # charred moss clods, black, a few glowing deep orange through
        q = hole + Vector((rnd.uniform(-0.14, 0.14), rnd.uniform(-0.11, 0.11), 0.0))
        coals.append(FX.block("pit coal", tuple(q), rnd.uniform(0.025, 0.05), em if k % 3 else char, rnd, squash=0.5))
    dim(s, em, [(0.0, 0.0), (0.43, 0.0), (0.46, 1.0), (1.0, 1.0)], 2.2)
    s.glow(hole + Vector((0, 0, 0.12)), power=40.0, col=(1.0, 0.42, 0.12), r=0.2, name="pit glow", keys=[(0.0, 0.0), (0.43, 0.0), (0.46, 1.0), (1.0, 1.0)])
    crk = emissive("crack glow", "#FF4A10", 3.0); rc = random.Random(9)
    for k in range(5):                                      # from the first frame: orange glowing through a few ragged cracks in the mound
        a_ = rc.uniform(0, math.tau); rr = rc.uniform(0.1, 0.22)
        q = hole + Vector((math.cos(a_) * rr, math.sin(a_) * rr * 0.9, 0.06 * (1 - rr / 0.26)))
        o = K.box(f"crack glow {k}", tuple(q), (rc.uniform(0.03, 0.07), 0.006, 0.012), crk, bev=0.0); o.rotation_euler = (0, rc.uniform(-0.5, 0.5), a_ + rc.uniform(0.6, 2.4))
        s.appear(o, 0.45, show=False)
    s.glow(hole + Vector((0, 0, 0.05)), power=8.0, col=(1.0, 0.4, 0.1), r=0.3, name="under snow glow", keys=[(0.0, 1.0), (0.44, 1.0), (0.46, 0.0), (1.0, 0.0)])
    FX.fire(base=tuple(hole), w=0.7, h=1.3, smoke=3.0, lean=(0.12, 0.04), seed=4.0, name="snow fire", brightness=3.0, power=150.0,
            keys=[(s.T(a), b) for a, b in ((0.0, 0.0), (0.44, 0.0), (0.5, 1.0), (0.75, 0.75), (1.0, 0.6))])
    s.flash(hole + Vector((0, 0, 0.3)), 0.44, power=250.0, col=(1.0, 0.5, 0.18), dur=0.4, r=0.2, name="break flash")
    s.debris(hole + Vector((0, 0, 0.05)), 18, 0.44, emissive("ember", "#FF7A1A", 8.0), speed=1.6, size=(0.006, 0.014), seed=5, spread=0.6, up=1.2, ground_z=0.0)
    s.debris(hole + Vector((0, 0, 0.08)), 10, 0.25, snow_mat(), speed=0.8, size=(0.015, 0.03), seed=6, spread=0.6, up=0.6, ground_z=0.0)
    s.debris(hole + Vector((0, 0, 0.05)), 22, 0.44, snow_mat(), speed=1.4, size=(0.02, 0.045), seed=7, spread=1.0, up=0.9, ground_z=0.0)
    s.shake(0.44, amp=0.02, dur=0.4)
    for k in range(16):                                    # the broken snow heaped round the hole's lip, so it is a hole, not a disc
        a_ = 2 * math.pi * k / 16 + rnd.uniform(-0.2, 0.2); r_ = rnd.uniform(0.21, 0.26)
        lump = FX.block("hole lip", tuple(hole + Vector((math.cos(a_) * r_, math.sin(a_) * r_ * 0.9, -0.015))), rnd.uniform(0.04, 0.07), snow_mat(),
                        rnd, squash=0.45)                    # broken crust: angular chunks, not eggs
        s.appear(lump, 0.44)
    caused(s, cap, *coals)
    s.touch = ("spruce:", "far spruce:", "snow drift:", "snow cap:", "hole lip:", "wisp smoke:", "melt pit:", "pit coal:", "snow fire:", "shovel:", "debris:",
               "shovel blade:snow cap", "shovel blade:melt pit", "shovel blade:pit coal")
    s.act([(0.02, "look", hole), (0.04, "face", "determined"), (0.46, "alarmed", None, 1.2),
           (0.8, "look", "lens"), (0.82, "face", "worried")])
    s.happens("in a white snowy spruce forest a thin wisp of smoke curls out of a smooth mound of snow; he drives a shovel into "
              "it twice and on the second strike the snow breaks open on a pit of glowing orange coals and a flame jumps up at him",
              _meshes(sh) + [cap] + coals, 0.1, 0.9, moves=_meshes(sh))
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """FEELING: dread (score: dread). TECHNIQUE: SCALE: semi-close on him with his binoculars, then the lens pulls
    way back to show the whole far shore, where one smoke stands alone and four more glow up out of the snow one by
    one. Blocking: a snowbank and a dead spruce soft at the frame edge, Data on the lake ice, the far shore deep. Light:
    the last of a cold pink dusk behind the far shore, the smoke lit orange from beneath. Performance: he lowers the
    binoculars as the fourth glow comes on; the face turns once, to dread. The cut: the row of orange glows hands to
    the flames of shot 3."""
    s = D.Shot(globals(), "frozen_lake_night_shore_many_smokes")
    s.sky("blue_hour", sun_az=170, strength=0.5)
    s.hero(u=0.28, height=0.15, face_v=0.34, cam_h=0.25, yaw=28)
    s.reveal(0.06, 0.4, tight=0.36, face=(0.4, 0.5))
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    ice = FX.ph_mat("snow_02", scale=3.0, tint="#C9D6E2", name="lake ice", rough=0.55, bump=0.3)
    K.box("lake ice", tuple(s.at(0.5, 30.0, -0.04)), (140.0, 70.0, 0.08), ice, bev=0.0).rotation_euler = (0, 0, math.atan2(rt.y, rt.x))
    s.ground("snow", area=(-12, 12, -6, 2.6), relief=0.05, tint="#EEF2F8")
    for k, (u, d, r) in enumerate(((-0.1, 1.8, 0.6), (1.1, 2.2, 0.6))):
        drift(f"bank {k}", s.at(u, d), r, sq=0.2, seed=k)
    spruce("near spruce", s.at(1.12, 2.6), 2.4, seed=7)
    s.model("dead_tree_trunk", at=tuple(s.at(-0.15, 3.2)), yaw=40, scale=0.8, name="shore deadfall")     # real deadfall and dry grass
    for k, (u, d) in enumerate(((0.05, 1.4), (0.85, 1.6), (1.05, 2.0), (-0.1, 2.4), (0.6, 1.2))):       # poking through the near snow
        s.model("grass_medium_01", at=tuple(s.at(u, d)), yaw=37 * k, scale=0.9, name=f"shore grass {k}")
    rnd = random.Random(12)
    for k in range(18):                                    # wind-packed drifts and heaved ice slabs out on the lake
        d_ = rnd.uniform(4.0, 20.0); q = s.at(rnd.uniform(-0.2, 1.2), d_)
        drift(f"lake drift {k}", q, rnd.uniform(0.9, 2.4) * (1 + d_ / 15), sq=0.18, seed=60 + k)
    for k in range(6):
        q = s.at(rnd.uniform(0.0, 1.0), rnd.uniform(7.0, 18.0), 0.0)
        o = FX.block(f"ice slab {k}", (q.x, q.y, 0.05), rnd.uniform(0.35, 0.7), _mat("heaved ice", "#9FB8CC", rough=0.15), rnd, squash=0.35)
        o.rotation_euler = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.3, 0.3), rnd.uniform(0, 3.1))
    tree_line(s, "shore spruce", 28.0, -40.0, 40.0, 60, 7.0, seed=60)
    shore = FX.ph_mat("snow_02", scale=2.0, tint="#E8EDF4", name="far shore snow")
    K.box("far shore", tuple(s.at(0.5, 30.0, 0.2)), (160.0, 10.0, 0.6), shore, bev=0.0).rotation_euler = (0, 0, math.atan2(rt.y, rt.x))
    def on_shore(u): return s.at(u, 24.0, 0.05)
    # one smoke: what a normal winter has
    smoke_hole(s, "lone smoke", on_shore(0.1), r=1.2, t_on=0.0, glow_power=7000.0, h=16.0, w=2.0, seed=1.0, lean=(0.05, 0.02), col=(0.3, 0.29, 0.28), dens=2.2, glow=20.0)
    # four more, one by one
    holes = []; US = ((0.3, 0.42), (0.5, 0.52), (0.7, 0.62), (0.9, 0.72))
    for k, (u, t) in enumerate(US):
        holes.append(smoke_hole(s, f"new smoke {k}", on_shore(u), r=1.2, t_on=t, glow_power=7000.0, h=16.0, w=2.0, seed=2.0 + k, lean=(0.05, 0.02), col=(0.3, 0.29, 0.28), dens=2.2, glow=20.0))
        s.flash(on_shore(u) + Vector((0, 0, 1.5)), t, power=15000.0, col=(1.0, 0.5, 0.2), dur=0.6, r=1.5, name=f"glow up {k}")
    bino = s.model("binoculars", at=tuple(s.hand_point("R", "low", 0.0)), scale=1.6, name="binoculars")
    s.act([(0.83, "turn", 4, 1.0)])   # binoculars down, he turns to us
    s.handle(bino, [(0.0, (0.5, 0.25, -0.35)), (0.12, (0.6, 0.3, -0.1)), (0.22, "show"), (0.7, "show"), (0.8, (0.6, 0.3, -0.15)), (1.0, (0.6, 0.3, -0.15))],
             side="R", back=None, both=False)
    s.touch = ("shore deadfall", "shore grass", "shore spruce:", "near spruce:", "bank:", "lake drift:", "ice slab:", "lone smoke:", "new smoke:", "far shore:", "lake ice:")
    s.act([(0.02, "look", on_shore(0.1)), (0.04, "face", "worried"), (0.42, "look", on_shore(0.38), 0.6), (0.55, "look", on_shore(0.55), 0.6),
           (0.66, "look", on_shore(0.72), 0.6), (0.72, "alarmed", None, 1.2), (0.82, "look", "lens", 1.0)])
    s.happens("at dusk on a frozen lake he holds binoculars; on the far snowy shore one column of smoke rises from an orange "
              "glow in the snow, then four more glowing smoke holes light up along the shore one after another",
              [h[2] for h in holes], 0.4, 0.95)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """FEELING: danger (score: danger; the cold open). TECHNIQUE: a low lens down the highway out of town, held, with
    the jolt on the burst: impact. Blocking: a dry spruce soft at the frame edge, Data at the roadside in the middle,
    the road running away past the town's houses to the ridge, where the melting snow bursts into flame. Light: a hazy
    spring afternoon, then the fire's own orange. Performance: he stands at the roadside when the ridge behind the houses
    bursts into flame out of the melting snow; the blast throws him back a step and the first cars race past toward
    the lens; the face turns once, to alarm. The cut: the glowing roots of the burning ridge hand down to the
    roots in the peat of shot 4."""
    s = D.Shot(globals(), "fort_nelson_spring_melt_highway")
    s.sky("day", sun_az=-55, strength=0.6)
    s.hero(u=0.34, height=0.3, face_v=0.4, cam_h=0.3, yaw=30)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); yc = math.atan2(rt.y, rt.x)
    def W(x, y, z=0.0): return rt * x + fh * y + Vector((0, 0, z))      # about him: x across the lens, y away from it
    s.ground("mud", area=(-40, 40, -6, 80), relief=0.05)
    # the highway out of town, running from the lens to the ridge
    rx = 1.7
    a_, b_ = W(rx, -4.0), W(rx, 70.0)
    FX.road(a=(a_.x, a_.y), b=(b_.x, b_.y), width=2.6, seed=3)
    rnd = random.Random(3)
    for k in range(22):                                      # the last of the snow, melting in grey-white patches
        d_ = rnd.uniform(3.0, 30.0) if k < 10 else rnd.uniform(16.0, 24.0); x_ = rnd.choice((-1, 1)) * rnd.uniform(2.0, 12.0) + rx
        drift(f"melt patch {k}", W(x_ - 1.5, d_), rnd.uniform(0.5, 0.9) * (1 + d_ / 10) * (1.0 if k < 10 else 1.8), sq=0.12, seed=k)   # the ridge still under its snow
    # the town: houses along both sides of the road
    for i, (x, y, yaw, sd) in enumerate(((-2.6, 7.0, 80, 1), (-2.8, 11.0, 80, 2), (5.6, 9.0, -100, 3), (5.8, 13.5, -100, 4), (-3.0, 15.5, 80, 5))):
        s.real("2b90d4b8ffa64ace97c293b770d00e48", at=tuple(W(x * 1.6, y * 1.3)), yaw=math.degrees(yc) + yaw, name=f"town house {i}")   # pinned by uid: the house list grew on 12-14 and pick=i would change the town
    # the ridge beyond the town: dry spruce on a rise, the snow melting off it, and then the fire coming out of it
    for k in range(34):
        x_ = rnd.uniform(-14.0, 18.0); y_ = rnd.uniform(19.0, 32.0)
        if abs(x_ - (rx + 0.55)) < 3.0: x_ += 6.0 if x_ >= rx + 0.55 else -6.0      # the road through the ridge stays clear
        spruce(f"ridge spruce {k}", W(x_, y_), rnd.uniform(3.5, 5.5), seed=100 + k, snow=False, dry=(k % 3 == 0))
    forest(s, "near spruce", [(-0.25, 2.4, 2.8), (0.08, 4.6, 3.2)], seed=11, snow=False, dry=True)
    for k, (x, t) in enumerate(((-1.0, 0.26), (3.5, 0.29), (8.0, 0.33), (-5.5, 0.36), (12.5, 0.4), (-10.0, 0.44), (17.0, 0.48))):
        q = W(x, 19.0 + 1.5 * (k % 2))                     # one wall of flame along the whole ridge, lighting up left and right
        FX.fire(base=(q.x, q.y, 0.2), w=5.5, h=7.5, smoke=3.0, lean=(0.25, 0.05), seed=6.0 + k, name=f"ridge fire {k}", brightness=2.2, power=3200.0,
                keys=[(s.T(a), b) for a, b in ((0.0, 0.0), (t, 0.0), (t + 0.12, 1.0), (1.0, 1.0))])
        FX.smoke_column(base=(q.x, q.y + 1.0, 6.0), w=6.0, h=30.0, lean=(0.3, 0.05), col=(0.55, 0.5, 0.46), dens=1.3, seed=30.0 + k, rise=1.4,
                        keys=[(s.T(a), b) for a, b in ((0.0, 0.0), (t + 0.04, 0.0), (t + 0.2, 1.0), (1.0, 1.0))], name=f"ridge smoke {k}")
        s.flash(q + Vector((0, 0, 1.5)), t, power=6000.0, col=(1.0, 0.5, 0.18), dur=0.5, r=1.5, name=f"ridge burst {k}")
    for k, (x, d) in enumerate(((-6.0, 60.0), (6.0, 75.0))):
        q = W(x, d)
        FX.smoke_column(base=(q.x, q.y, 3.0), w=8.0, h=40.0, lean=(0.25, 0.05), col=(0.66, 0.63, 0.6), dens=1.1, seed=20.0 + k, rise=1.2, name=f"hill smoke {k}")
    s.shake(0.27, amp=0.03, dur=0.6)
    # the town fleeing: cars with their lights on racing down the highway toward the lens
    fy = math.atan2(-fh.x, fh.y); cars = []
    for k, (t0, t1) in enumerate(((0.3, 0.62), (0.36, 0.68), (0.42, 0.74), (0.48, 0.8), (0.54, 0.86), (0.6, 0.92), (0.66, 0.98), (0.72, 1.04), (0.78, 1.1))):
        y0 = 40.0 + 7.0 * k                                       # queued one behind another down the road, never stacked
        r_ = s.real(("car", "pickup", "car", "pickup", "car", "car", "pickup", "car", "pickup")[k], at=tuple(W(rx + 0.55, y0)), yaw=math.degrees(fy), pick=k,
                    name=f"fleeing car {k}")                     # real cars, not code boxes (caaleb, 2026-12-14)
        for side in (-1, 1):                                     # their headlights on, as a town fleeing in daylight drives
            hl = bpy.data.lights.new(f"fleeing car {k} headlight {side}", 'SPOT'); hl.energy = 60.0; hl.spot_size = RAD(60)
            hl.color = (1.0, 0.95, 0.85); hl.shadow_soft_size = 0.05
            ho = bpy.data.objects.new(hl.name, hl); bpy.context.collection.objects.link(ho); ho.parent = r_
            ho.location = (side * 0.55 * D.U, -2.3 * D.U, 0.65 * D.U); ho.rotation_euler = (RAD(-90), 0, 0)
        keys = [(0.0, W(rx + 0.55, y0), None), (t0, W(rx + 0.55, y0), None), (min(1.0, t1), W(rx + 0.55, y0 - 44.0 * (min(1.0, t1) - t0) / (t1 - t0)), None)]
        s.move(r_, keys, by="self", ease=False)
        cars.append(r_)
    caused(s, *cars)
    s.touch = ("melt patch:", "town house", "ridge spruce", "near spruce", "ridge fire", "ridge smoke", "hill smoke", "fleeing car", "road") + tuple(
        f"fleeing car {k} :fleeing car {k} " for k in range(len(cars))) + ("fleeing car:road deck", "fleeing car:mud ground")   # tyres on the road   # one car's own parts (a door and its glass) are one car
    s.act([(0.02, "look", W(2.0, 20.0, 1.0)), (0.04, "face", "worried"), (0.28, "look", W(2.0, 20.0, 2.0), 1.0), (0.3, "face", "alarmed"), (0.36, "turn", 4, 1.6),
           (0.46, "face", "alarmed"), (0.5, "look", cars[0], 1.4), (0.7, "look", W(-3.0, 20.0, 2.0), 0.8), (0.86, "look", "lens")])
    s.happens("on the highway out of a small northern town in spring, the snow melting off the dry spruce ridge beyond the houses, "
              "the ridge bursts into a wall of flame out of the snow and the blast throws him back a step; cars with their lights on "
              "race down the highway toward the camera past him as the whole town flees",
              cars, 0.25, 0.95)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """FEELING: dread (score: dread). TECHNIQUE: DISCOVERY: the focus is on his probe, and as the fire creeps along
    the roots the focus pulls deep into the peat wall to the glowing veins; a slow push in on the wall. Blocking: the
    trench's near wall soft at the frame edge, Data and the probe in the middle, the cut face of snow over peat over
    roots filling the far side. Light: cold grey daylight from above on the snow, the deep orange glow from within the
    peat. Performance: he drives the probe into the peat at his side and holds it there; the veins spread out from its
    point; the face turns once, to dread. The cut: the orange veins under white hand to the orange blob on the heat
    camera's screen in shot 5."""
    s = D.Shot(globals(), "peat_trench_cutaway_glowing_roots")
    sk = s.sky("noon", sun_az=-35, strength=0.9)
    s.hero(u=0.26, height=0.44, face_v=0.46, cam_h=0.7, yaw=40)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); yc = math.atan2(rt.y, rt.x)
    s.ground("mud", area=(-10, 10, -6, 20), relief=0.03)
    ca, sa = math.cos(RAD(35)), math.sin(RAD(35))
    rw = (rt * ca + fh * sa).normalized(); nw = (fh * ca - rt * sa).normalized()   # the cut face turned 35 deg: it recedes to the right
    yc = math.atan2(rw.y, rw.x)
    peat = FX.ph_mat("brown_mud", scale=0.8, tint="#9A7458", name="peat", bump=1.4)
    dark = FX.ph_mat("brown_mud", scale=1.3, tint="#76563F", name="peat dark", bump=1.6)
    # the cut face: it stands beside him, its face to the lens, layer on layer: snow, moss, peat, mineral soil
    hp = s.hand_point("R", (0.55, 0.95, -0.25), 0.25)
    face_y = (hp - Vector((s.C.x, s.C.y, hp.z))).dot(nw) + 0.24                         # the face, just beyond his hand
    C0 = Vector((s.C.x, s.C.y, 0.0))
    def F(x, z, out=0.0): return C0 + nw * (face_y - out) + rw * x + Vector((0, 0, z))
    x0 = (hp - C0).dot(rw) - 0.25
    W = 5.0
    def slab(name, z0, z1, m):
        c = F(x0 + W / 2, (z0 + z1) / 2, -0.6)
        o = K.box(name, (c.x, c.y, c.z), (W, 1.2, z1 - z0), m, bev=0.02); o.rotation_euler = (0, 0, yc); return o
    slab("mineral soil", -0.2, 0.15, FX.ph_mat("rocky_trail", scale=1.0, tint="#6A5A48", name="mineral soil", bump=1.2))
    slab("peat deep", 0.15, 0.55, dark)
    slab("peat", 0.55, 0.95, FX.ph_mat("forrest_ground_01", scale=0.6, tint="#B08A60", name="rotten moss", bump=1.6))
    slab("moss mat", 0.95, 1.08, FX.ph_mat("forrest_ground_01", scale=0.4, tint="#A89A60", name="dry moss top", bump=1.6))
    fill = bpy.data.lights.new("wall fill", 'AREA'); fill.energy = 120.0; fill.size = 3.0; fill.color = (0.85, 0.9, 1.0)
    fo = bpy.data.objects.new("wall fill", fill); bpy.context.collection.objects.link(fo)   # soft sky bounce on the cut face, which faces away from the sun
    fo.location = tuple(F(x0 + 1.5, 1.2, 2.5)); fo.rotation_euler = (nw * -1.0).to_track_quat('-Z', 'Y').to_euler()
    snow = slab("snowpack", 1.08, 1.62, snow_mat())
    rs = random.Random(31)
    for k in range(14):                                        # the snow's top is drifted and lumpy, not a cut block
        q = F(x0 + 0.2 + k * 0.36 + rs.uniform(-0.1, 0.1), 1.6, -rs.uniform(0.05, 1.1))
        lm = K.sph(f"snowpack lump {k}", tuple(q), rs.uniform(0.18, 0.3), snow_mat(), scale=(1.6, 1.2, 0.45), seg=16, ring=8)
        s.appear(lm, 0.0, show=False); s.appear(lm, 0.5, show=True)
    # the summer, then the winter: a hard sun bakes the bare moss, then the sun goes low and the snow piles up on it
    z_mid = snow.location.z
    for t, k in ((0.0, 0.02), (0.22, 0.02), (0.5, 1.0), (1.0, 1.0)):
        snow.scale = (1.0, 1.0, k); snow.keyframe_insert("scale", frame=D._F(s.T(t)))
    lo = Vector(snow.location); lo.z = 1.08 + (z_mid - 1.08) * 0.02; hi = Vector(snow.location); hi.z = z_mid
    s.move(snow, [(0.0, lo, None), (0.22, lo, None), (0.5, hi, None), (1.0, hi, None)], by="wind", ease=True)   # the falling snow builds it up
    s.appear(snow, 0.0, show=False); s.appear(snow, 0.22, show=True)
    sun = sk["sun"].data; e0 = sun.energy
    for t, k in ((0.0, 1.6), (0.2, 1.6), (0.45, 0.35), (1.0, 0.35)):
        sun.energy = e0 * k; sun.keyframe_insert("energy", frame=D._F(s.T(t)))
    for k in range(40):                                         # the winter's snow coming down onto it
        q = F(x0 + random.Random(k).uniform(-0.5, 3.0), 2.6, random.Random(k + 99).uniform(-0.6, 0.4))
        fl = K.sph(f"snowflake {k}", tuple(q), 0.012, _mat("flake", "#FFFFFF", rough=0.5), seg=8, ring=4)
        t0 = 0.2 + 0.25 * random.Random(k + 7).random()
        s.move(fl, [(0.0, q, None), (t0, q, None), (min(1.0, t0 + 0.3), q - Vector((0, 0, 1.0 + random.Random(k).random())), None)], by="wind", ease=False)
        s.appear(fl, 0.0, show=False); s.appear(fl, t0, show=True); s.appear(fl, min(1.0, t0 + 0.3), show=False)
    # the trench floor where he stands, and the far wall behind him (left), so it is a dug trench, not a step
    c = F(x0 - 1.8, 0.8, -0.6); o = K.box("trench far wall", (c.x, c.y + 0.0, c.z), (0.6, 4.0, 1.6), peat, bev=0.02); o.rotation_euler = (0, 0, yc)
    spruce("trench spruce", F(x0 + 3.0, 1.62, -1.8), 3.2, seed=21)
    spruce("trench spruce 2", F(x0 + 1.2, 1.62, -2.6), 2.8, seed=22)
    # the roots, half buried in the face, and the fire that creeps along them
    rnd = random.Random(4); roots = []; veins = []
    rm = _mat("root dark", "#2A1A10", rough=0.8)
    src = F(x0 + 0.55, 0.36, 0.0)                                # where his probe goes in
    def grow(start, ang, n, rr, name, depth=0):
        """one root: a wandering line down and across the face, with side roots off it"""
        pts = [start]
        for j in range(n):
            step = rw * (0.1 * math.cos(ang)) + Vector((0, 0, 0.1 * math.sin(ang)))
            q = pts[-1] + step
            if not (-0.1 < q.z < 0.95) or not (x0 - 0.1 < (q - C0).dot(rw) < x0 + W - 0.1): break
            pts.append(q); ang += rnd.uniform(-0.45, 0.45)
            if depth < 2 and rnd.random() < 0.3:
                grow(q, ang + rnd.choice((-1, 1)) * rnd.uniform(0.6, 1.1), n // 2, rr * 0.65, name + "b", depth + 1)
        for j, (p_, q_) in enumerate(zip(pts, pts[1:])):
            roots.append(K.capsule(f"root {name} {j}", tuple(p_ - nw * 0.012), tuple(q_ - nw * 0.012), rr, rm, seg=8))
            vm = emissive(f"vein {name} {j}", "#FF3C00", 0.0); vm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*K.lin("#2A1A10"), 1)
            v = K.capsule(f"vein {name} {j}", tuple(p_ - nw * (0.012 + rr * 0.7)), tuple(q_ - nw * (0.012 + rr * 0.7)), rr * 0.55, vm, seg=8)
            dd = ((p_ + q_) / 2 - src).length
            ta = 0.56 + 0.32 * min(1.0, dd / 1.0) + rnd.uniform(0.0, 0.03)
            dim(s, vm, [(0.0, 0.0), (ta, 0.0), (ta + 0.07, 1.0), (1.0, 1.0)], 1.5)
            veins.append(v)
    # REAL scanned roots (Poly Haven) half buried in the cut face, catching fire one after another out from the probe
    for k, (aid, xs, zs, sc, rx) in enumerate((("root_cluster_01", 0.7, 0.42, 0.18, 80), ("pine_roots", 1.3, 0.55, 0.16, 85), ("root_cluster_02", 1.9, 0.35, 0.18, 75),
                                               ("root_cluster_01", 2.6, 0.6, 0.16, 95), ("pine_roots", 3.3, 0.4, 0.18, 80))):
        q = F(x0 + xs, zs, -0.04)
        r_ = FX.ph_model(aid, loc=tuple(q), rot=(RAD(rx), 0, yc + RAD(rnd.uniform(-30, 30))), scale=D.U * sc, name=f"root {k}")
        ta = 0.5 + 0.2 * min(1.0, (q - src).length / 3.0)
        for c in r_.children_recursive:
            if c.type != 'MESH': continue
            roots.append(c)
            for sl in c.material_slots:
                m0 = sl.material
                if not m0: continue
                m = m0.copy(); m.name = f"{m0.name} burning {k}"
                bs = next((n_ for n_ in m.node_tree.nodes if n_.type == 'BSDF_PRINCIPLED'), None)
                if bs is not None:
                    bs.inputs["Emission Color"].default_value = (1.0, 0.22, 0.02, 1.0)
                    src_c = bs.inputs["Base Color"].links[0].from_socket if bs.inputs["Base Color"].links else None
                    if src_c is not None:                       # the glow follows the bark's own grain: cracks stay dark
                        mul = m.node_tree.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
                        mul.inputs[0].default_value = 1.0; mul.inputs[7].default_value = (1.0, 0.3, 0.04, 1.0)
                        nz = m.node_tree.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 9.0; nz.inputs["Detail"].default_value = 6.0
                        cr_ = m.node_tree.nodes.new("ShaderNodeValToRGB"); cr_.color_ramp.elements[0].position = 0.56; cr_.color_ramp.elements[1].position = 0.64
                        m.node_tree.links.new(nz.outputs["Fac"], cr_.inputs["Fac"])
                        msk = m.node_tree.nodes.new("ShaderNodeMix"); msk.data_type = 'RGBA'; msk.blend_type = 'MULTIPLY'; msk.inputs[0].default_value = 1.0
                        m.node_tree.links.new(mul.outputs[2], msk.inputs[6]); m.node_tree.links.new(cr_.outputs["Color"], msk.inputs[7])
                        m.node_tree.links.new(msk.outputs[2], bs.inputs["Emission Color"])   # only veins of the root burn
                        drk = m.node_tree.nodes.new("ShaderNodeMix"); drk.data_type = 'RGBA'; drk.blend_type = 'MULTIPLY'; drk.inputs[0].default_value = 1.0
                        drk.inputs[7].default_value = (0.35, 0.3, 0.28, 1.0); m.node_tree.links.new(src_c, drk.inputs[6]); m.node_tree.links.new(drk.outputs[2], bs.inputs["Base Color"])
                    for t_, e_ in ((0.0, 0.0), (ta, 0.0), (ta + 0.08, 6.0), (1.0, 5.0)):
                        bs.inputs["Emission Strength"].default_value = e_
                        bs.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t_)))
                sl.link = 'OBJECT'; sl.material = m
        veins += [c for c in r_.children_recursive if c.type == 'MESH']
    s.glow(src - nw * 0.25, power=60.0, col=(1.0, 0.42, 0.12), r=0.4, name="peat glow", keys=[(0.0, 0.0), (0.55, 0.0), (0.75, 1.0), (1.0, 1.0)])
    s.glow(F(x0 + 1.4, 0.6, 0.3), power=50.0, col=(1.0, 0.42, 0.12), r=0.5, name="peat glow far", keys=[(0.0, 0.0), (0.7, 0.0), (0.92, 1.0), (1.0, 1.0)])
    FX.smoke_column(base=tuple(F(x0 + 1.0, 1.62, -0.3)), w=0.6, h=2.2, lean=(0.15, 0.05), col=(0.5, 0.5, 0.52), dens=2.0, seed=3.0,
                    keys=[(0.0, 0.0), (s.T(0.72), 0.0), (s.T(0.9), 1.0), (s.T(1.0), 1.0)], rise=0.8, name="snow seep smoke")
    # the probe: a long steel soil thermometer with a dial
    pr = _E("probe")
    st = _mat("probe steel", "#9AA0A6", rough=0.25, metal=0.9)
    K.cyl("probe rod", (0, 0, 0.28), 0.011, 0.5, st, v=12, parent=pr)
    K.cyl("probe dial", (0, 0, 0.02), 0.05, 0.03, _mat("dial face", "#F2F0E8", rough=0.4), v=24, parent=pr)
    K.cyl("probe dial rim", (0, 0, 0.005), 0.054, 0.014, st, v=24, parent=pr)
    K.capsule("probe handle", (-0.06, 0, -0.02), (0.06, 0, -0.02), 0.016, _mat("grip black", "#1C1C1C", rough=0.6), parent=pr)
    dirv = (nw + rw * 0.9).normalized()                            # into the turned face at a slant: the lens sees its length                    # it goes into the face at a slant, so the lens sees its length
    pr.rotation_mode = 'QUATERNION'; pr.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(dirv)
    tip_in = src + nw * 0.08
    into = tip_in - dirv * 0.5                                    # the probe's middle when its tip is in the peat
    s.act([(0.06, "turn", 14, 1.0)])   # he turns to the cut face before he takes up the probe
    s.handle(pr, [(0.0, (0.45, 0.6, -0.35)), (0.38, (0.45, 0.6, -0.35)), (0.46, (0.5, 0.8, -0.3)), (0.58, into - dirv * 0.08), (0.68, into), (1.0, into)],
             side="R", back=None, both=False, under=0.0, lead=0.3)
    s.rack(0.6, 0.8, F(x0 + 0.9, 0.6, 0.0))
    s.push(0.5, 1.0, F(x0 + 0.6, 0.5, 1.6), k=0.07)
    s.touch = ("root:", "vein:", "probe:", "peat", "mineral soil:", "moss mat:", "snowpack:", "snowpack lump", "trench far wall:", "snowflake", "trench spruce", "snow seep smoke:",
               "root:peat", "vein:peat", "probe:peat", "probe:root")   # the probe goes in among the roots
    s.act([(0.02, "look", F(x0 + 1.0, 1.0)), (0.04, "face", "wry"), (0.42, "look", src, 1.0), (0.45, "face", "determined"),
           (0.66, "look", F(x0 + 1.0, 0.6), 1.2), (0.7, "face", "worried"), (0.86, "look", "lens")])
    s.happens("in a cutaway of the forest floor a hot summer sun bakes the bare brown moss, then the sun drops and winter snow falls and piles up on top; he pushes a long steel probe into the cut face of the moss; "
              "from its point bright orange fire creeps out along the roots inside the peat like glowing veins, and smoke "
              "seeps up through the snow above",
              veins + _meshes(pr), 0.25, 0.95, moves=_meshes(pr))
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """FEELING: resolve (score: resolve). TECHNIQUE: CAUSE TO EFFECT: from the heat camera in his hands the lens
    rises to the clearing, where the snow at his feet and beyond starts to glow. Blocking: a floodlight stand soft at
    the frame edge, Data with the camera in the middle, the crew tent and a firefighter deep behind in the floodlit
    snow. Light: hard white floodlight from the side, the dark night behind, the orange from under the snow.
    Performance: he sweeps the heat camera across the snow; its screen blooms orange; he looks down at his boots; the
    face turns once, to resolve."""
    s = D.Shot(globals(), "winter_crew_camp_heat_camera_night")
    s.sky("night", sun_az=-30)
    s.hero(u=0.32, height=0.32, face_v=0.42, cam_h=0.9, yaw=22)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); yc = math.atan2(rt.y, rt.x)
    s.ground("snow", area=(-30, 30, -6, 50), relief=0.06, tint="#EEF2F8")
    tree_line(s, "night spruce", 18.0, -24.0, 24.0, 24, 6.0, seed=90)
    forest(s, "camp spruce", [(-0.2, 5.0, 3.6), (1.2, 6.0, 3.8), (0.1, 10.0, 4.2), (1.0, 11.0, 4.4)], seed=95)
    # the floodlights on their mast, lighting the clearing hard and white
    fl = s.model("flood_lights", at=tuple(s.at(1.0, 3.2)), yaw=-150, scale=1.2, name="flood lights")
    for k, (u, d) in enumerate(((1.0, 3.0), (-0.1, 4.0))):
        q = s.at(u, d, 1.8)
        ld = bpy.data.lights.new(f"floodlight {k}", 'SPOT'); ld.energy = 900.0; ld.spot_size = RAD(80); ld.color = (0.95, 0.97, 1.0); ld.shadow_soft_size = 0.2
        o = bpy.data.objects.new(f"floodlight {k}", ld); bpy.context.collection.objects.link(o); o.location = tuple(q)
        o.rotation_euler = (Vector((0, 0, 0.3)) - q).to_track_quat('-Z', 'Y').to_euler()
    # the crew tent and a crew member with a pole saw on his shoulder
    tc = s.at(0.72, 6.5)
    s.real("tent", at=tuple(tc), yaw=math.degrees(yc) + 8, height=2.2, name="crew tent")     # a real canvas wall tent
    ff = s.real("firefighter", at=tuple(s.at(0.62, 5.0)), yaw=math.degrees(math.atan2(-fh.x, fh.y)), name="crew member")
    s.move(ff, [(0.0, s.at(0.62, 5.0), None), (0.5, s.at(0.62, 5.0), None), (0.95, s.at(0.66, 3.2), None)], by="self", ease=True)
    ff2 = s.real("firefighter", at=tuple(s.at(1.0, 3.6)), yaw=math.degrees(math.atan2(-fh.x, fh.y)) + 60, name="crew member 2")   # a second firefighter heading for the hotspot
    s.move(ff2, [(0.0, s.at(1.0, 3.6), None), (0.55, s.at(1.0, 3.6), None), (0.9, s.at(0.84, 2.5), None)], by="self", ease=True)
    # under the snow: orange glows bloom where the camera sweeps, the nearest at his feet
    rnd = random.Random(6); glows = []
    for k, (u, d, t) in enumerate(((0.52, 1.1, 0.45), (0.75, 2.2, 0.58), (0.3, 3.4, 0.66), (0.9, 4.2, 0.74), (0.55, 7.0, 0.8), (0.15, 8.0, 0.86))):
        q = s.at(u, d, 0.0)
        s.glow(q + Vector((0, 0, 0.12)), power=120.0 + 60.0 * k, col=(1.0, 0.42, 0.12), r=0.5, name=f"under snow light {k}", keys=[(0.0, 0.0), (t, 0.0), (t + 0.12, 1.0), (1.0, 1.0)])
        if k < 3:
            glows += FX.steam(base=tuple(q), w=0.35, h=0.8, dens=0.9, seed=k * 1.3, keys=[(0.0, 0.0), (s.T(t), 0.0), (s.T(min(1.0, t + 0.15)), 1.0), (s.T(1.0), 1.0)], name=f"melt steam {k}")["objects"]
    for k, (aid, u, d, yaw, sc) in enumerate((("barrel_03", 0.95, 5.6, 20, 1.0), ("barrel_03", 1.05, 5.9, 70, 1.0), ("wooden_crate_01", 0.45, 6.2, 15, 1.0),
                                              ("metal_toolbox", 0.15, 3.0, 40, 1.4), ("ladder_sectioned_01", 0.35, 7.5, 80, 1.0))):
        s.model(aid, at=tuple(s.at(u, d)), yaw=yaw, scale=sc, name=f"camp gear {k}")
    # the heat camera: a real rugged field phone with a thermal camera, its screen blooming orange (no code-built box)
    cam = _E("heat camera")
    FX.ov_model("f714eba592754051a4fa4539e197cc12", loc=(0, 0, -0.045), height=0.09, name="heat camera phone", parent=cam)
    K.box("heat camera screen", (0, -0.0045, 0.0), (0.05, 0.001, 0.078), emissive("screen cold", "#3A2A9A", 2.5), bev=0.0, parent=cam)
    for j, (x, z, r) in enumerate(((-0.012, -0.02, 0.01), (0.014, 0.022, 0.008), (0.0, 0.03, 0.007))):     # the cold snow on screen: blue-violet mottle
        K.sph(f"heat camera cool {j}", (x, -0.0052, z), r, emissive("screen cool", "#6A4AD0", 2.5), scale=(1.0, 0.1, 0.8), seg=12, ring=6, parent=cam)
    blob_m = emissive("screen hot", "#FFB020", 5.0)
    K.sph("heat camera halo", (0, -0.0055, -0.008), 0.018, emissive("screen warm", "#E0401A", 3.0), scale=(1.0, 0.1, 0.8), seg=16, ring=8, parent=cam)
    blob = K.sph("heat camera blob", (0, -0.0085, -0.008), 0.013, blob_m, scale=(1.0, 0.1, 0.8), seg=16, ring=8, parent=cam)
    _key(blob, "scale", [(0.0, Vector((0.05, 0.1, 0.05))), (0.4, Vector((0.05, 0.1, 0.05))), (0.55, Vector((1.0, 0.1, 0.8))), (0.8, Vector((1.6, 0.1, 1.2))), (1.0, Vector((1.6, 0.1, 1.2)))], s)
    cam.rotation_euler = (0, 0, yc); cam.scale = (2.3, 2.3, 2.3)
    s.act([(0.5, "turn", -4, 1.0)])   # he swings round with the camera toward the hotspot
    s.handle(cam, [(0.0, (0.5, 0.3, -0.35)), (0.08, (0.75, 0.35, -0.2)), (0.15, (0.95, 0.25, -0.15)), (0.3, (0.95, 0.05, -0.15)), (0.45, (0.95, 0.4, -0.18)), (0.6, (0.95, 0.3, -0.2)), (1.0, (0.95, 0.3, -0.2))],
             side="R", back=None, both=False)
    s.crane(0.6, 1.0, 0.6, look=s.at(0.55, 3.0, 0.0), k=0.0)
    s.touch = ("night spruce:", "camp spruce:", "flood lights:", "crew tent", "crew member", "under snow glow:", "melt steam:", "heat camera:", "camp gear")
    s.act([(0.02, "look", s.at(0.4, 2.5)), (0.04, "face", "determined"), (0.3, "look", s.at(0.8, 3.0), 0.8), (0.45, "look", s.at(0.52, 1.1), 0.8),
           (0.5, "surprised", None, 1.2), (0.7, "look", s.at(0.6, 5.0), 0.8), (0.82, "face", "determined"), (0.86, "look", "lens")])
    s.happens("at a floodlit wildfire crew camp in the snow at night, he sweeps a field phone's heat camera over the white ground; its "
              "screen blooms orange and the snow at his feet starts to glow and steam, then more orange glows bloom under the "
              "snow across the clearing",
              glows + _meshes(cam), 0.3, 0.95, moves=_meshes(cam))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
