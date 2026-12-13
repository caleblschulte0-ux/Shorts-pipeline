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
    """a northern spruce: a straight trunk and seven tiers of drooping needles, narrow and tall, snow lying in clumps
    on the upper side of the boughs (snow=True); dry=True: the rust-brown needles of a spruce a dry year has killed"""
    rnd = random.Random(seed)
    nd = needles_mat(dry, snow)
    K.cyl(name + " trunk", (p.x, p.y, h * 0.45), h * 0.022, h * 0.9, bark(), v=10)
    for k in range(7):
        u = k / 6; z = h * (0.2 + 0.7 * u); r = h * (0.23 - 0.16 * u) * rnd.uniform(0.85, 1.12)
        o = cone(f"{name} needles", (p.x + rnd.uniform(-0.02, 0.02) * h, p.y + rnd.uniform(-0.02, 0.02) * h, z), r, h * 0.24, nd, v=9, rot=(rnd.uniform(-0.06, 0.06), rnd.uniform(-0.06, 0.06), rnd.uniform(0, 6.3)))
        o.scale = (1.0, rnd.uniform(0.85, 1.0), 1.0)
    cone(f"{name} tip", (p.x, p.y, h * 1.0), h * 0.05, h * 0.16, nd, v=8)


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
    """a mound of snow: a squashed lumpy dome"""
    o = K.sph(name, tuple(p), r, snow_mat(), scale=(1.0, random.Random(seed).uniform(0.8, 1.2), sq), seg=24, ring=12)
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
    K.cyl("shovel handle", (0, 0, 0.0), 0.012, 0.56, wood, v=10, parent=o)
    K.box("shovel grip", (0, 0, 0.29), (0.07, 0.016, 0.02), _mat("grip black", "#1C1C1C", rough=0.6), bev=0.006, parent=o)
    K.cyl("shovel socket", (0, 0, -0.3), 0.017, 0.06, steel, v=12, parent=o)
    K.box("shovel blade", (0, 0.0, -0.39), (0.13, 0.012, 0.15), steel, bev=0.008, parent=o)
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
    # the smoking hole at his right hand, low, out at his side where the shovel's blade comes down
    lp = s.hand_point("R", (0.55, 0.95, -0.5), 0.2)
    hole = Vector((lp.x + 0.12, lp.y + 0.1, 0.0))
    rim, pit, coal = smoke_hole(s, "smoke hole", hole, r=0.16, t_on=0.0, glow_power=25.0, h=5.0, w=0.6, seed=2.0, lean=(0.12, 0.04), col=(0.2, 0.2, 0.21), dens=5.0)
    # the cave-in: a second, bigger glowing throat opens under the snow crust at the second strike, a flame jumps up
    crust = K.sph("snow crust", tuple(hole + Vector((0.12, 0.08, 0.02))), 0.14, snow_mat(), scale=(1.0, 1.0, 0.3), seg=20, ring=10)
    _key(crust, "scale", [(0.0, Vector((1.0, 1.0, 0.3))), (0.45, Vector((1.0, 1.0, 0.3))), (0.5, Vector((0.25, 0.25, 0.05)))], s)
    s.appear(crust, 0.5, show=False)
    FX.fire(base=tuple(hole), w=0.6, h=1.0, smoke=2.0, lean=(0.15, 0.05), seed=4.0, name="snow fire", brightness=9.0,
            keys=[(s.T(a), b) for a, b in ((0.0, 0.0), (0.46, 0.0), (0.52, 1.0), (0.75, 0.7), (1.0, 0.55))])
    s.flash(hole + Vector((0, 0, 0.3)), 0.48, power=250.0, col=(1.0, 0.5, 0.18), dur=0.4, r=0.2, name="cave in flash")
    s.debris(hole + Vector((0, 0, 0.05)), 18, 0.48, emissive("ember", "#FF7A1A", 8.0), speed=1.6, size=(0.006, 0.014), seed=5, spread=0.6, up=1.2, ground_z=0.0)
    s.debris(hole + Vector((0, 0, 0.05)), 14, 0.24, snow_mat(), speed=1.0, size=(0.015, 0.035), seed=6, spread=0.8, up=0.7, ground_z=0.0)
    s.debris(hole + Vector((0, 0, 0.05)), 14, 0.48, snow_mat(), speed=1.3, size=(0.015, 0.035), seed=7, spread=0.9, up=0.9, ground_z=0.0)
    s.shake(0.48, amp=0.02, dur=0.4)
    caused(s, crust, coal)
    sh = shovel()
    up = (0.45, 0.85, 0.1); down = (0.5, 0.92, -0.42); rest = (0.4, 0.8, -0.3)
    s.handle(sh, [(0.0, rest), (0.08, rest), (0.15, up), (0.24, down), (0.33, up), (0.48, down), (0.58, rest), (0.7, rest), (1.0, rest)],
             side="R", back=None, both=False, under=0.0, lead=0.3)
    sh.rotation_mode = 'XYZ'
    for t, a in ((0.0, 20), (0.15, -10), (0.24, 25), (0.33, -10), (0.48, 25), (0.58, 15), (1.0, 15)):
        sh.rotation_euler = (0, RAD(a), 0); sh.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s.touch = ("spruce:", "far spruce:", "snow drift:", "smoke hole:", "snow crust:", "snow fire:", "shovel:", "debris:")
    s.act([(0.02, "look", hole), (0.04, "face", "determined"), (0.5, "face", "alarmed"), (0.55, "step", (-0.08, -0.1), 0.8),
           (0.8, "look", "lens"), (0.82, "face", "worried")])
    s.happens("in a white snowy spruce forest a curl of grey smoke rises out of a hole in the snow; he drives a shovel into the "
              "snow beside it twice and on the second strike the snow caves in, glowing orange, and a flame jumps up at him",
              _meshes(sh) + [crust], 0.1, 0.9, moves=_meshes(sh))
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
    s.hero(u=0.28, height=0.15, face_v=0.34, cam_h=0.4, yaw=28)
    s.reveal(0.06, 0.4, tight=0.36, face=(0.4, 0.5))
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    ice = FX.ph_mat("snow_02", scale=3.0, tint="#C9D6E2", name="lake ice", rough=0.55, bump=0.3)
    K.box("lake ice", tuple(s.at(0.5, 30.0, -0.04)), (140.0, 70.0, 0.08), ice, bev=0.0).rotation_euler = (0, 0, math.atan2(rt.y, rt.x))
    s.ground("snow", area=(-12, 12, -6, 2.6), relief=0.05, tint="#EEF2F8")
    for k, (u, d, r) in enumerate(((-0.1, 1.8, 0.6), (1.1, 2.2, 0.6))):
        drift(f"bank {k}", s.at(u, d), r, sq=0.2, seed=k)
    spruce("near spruce", s.at(1.12, 2.6), 2.4, seed=7)
    tree_line(s, "shore spruce", 44.0, -60.0, 60.0, 60, 7.0, seed=60)
    shore = FX.ph_mat("snow_02", scale=2.0, tint="#E8EDF4", name="far shore snow")
    K.box("far shore", tuple(s.at(0.5, 46.0, 0.2)), (160.0, 10.0, 0.6), shore, bev=0.0).rotation_euler = (0, 0, math.atan2(rt.y, rt.x))
    def on_shore(u): return s.at(u, 41.5, 0.4)
    # one smoke: what a normal winter has
    smoke_hole(s, "lone smoke", on_shore(0.1), r=1.4, t_on=0.0, glow_power=22000.0, h=18.0, w=2.6, seed=1.0, lean=(0.05, 0.02), col=(0.22, 0.21, 0.22), dens=4.0, glow=30.0)
    # four more, one by one
    holes = []; US = ((0.38, 0.42), (0.55, 0.52), (0.72, 0.62), (0.9, 0.72))
    for k, (u, t) in enumerate(US):
        holes.append(smoke_hole(s, f"new smoke {k}", on_shore(u), r=1.4, t_on=t, glow_power=22000.0, h=18.0, w=2.6, seed=2.0 + k, lean=(0.05, 0.02), col=(0.22, 0.21, 0.22), dens=4.0, glow=30.0))
        s.flash(on_shore(u) + Vector((0, 0, 1.5)), t, power=30000.0, col=(1.0, 0.5, 0.2), dur=0.6, r=1.5, name=f"glow up {k}")
    bino = s.model("binoculars", at=tuple(s.hand_point("R", "low", 0.0)), scale=1.6, name="binoculars")
    s.handle(bino, [(0.0, (0.5, 0.25, -0.35)), (0.06, (0.6, 0.3, -0.1)), (0.12, "show"), (0.7, "show"), (0.8, (0.6, 0.3, -0.15)), (1.0, (0.6, 0.3, -0.15))],
             side="R", back=None, both=False)
    s.touch = ("shore spruce:", "near spruce:", "bank:", "lone smoke:", "new smoke:", "far shore:", "lake ice:")
    s.act([(0.02, "look", on_shore(0.1)), (0.04, "face", "worried"), (0.42, "look", on_shore(0.38), 0.6), (0.55, "look", on_shore(0.55), 0.6),
           (0.66, "look", on_shore(0.72), 0.6), (0.74, "face", "alarmed"), (0.82, "look", "lens", 1.0)])
    s.happens("at dusk on a frozen lake he holds binoculars; on the far snowy shore one column of smoke rises from an orange "
              "glow in the snow, then four more glowing smoke holes light up along the shore one after another",
              [h[2] for h in holes], 0.4, 0.95)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """FEELING: danger (score: danger; the cold open). TECHNIQUE: a low lens with the burning spruce towering over
    him, held, and the jolt on the burst: impact. Blocking: a dry spruce bough soft at the frame edge, Data and the
    slumping snow in the middle, the forest edge and the road sign to Fort Nelson behind. Light: a hazy spring
    afternoon sun, then the fire's own orange from below. Performance: he is pushing the slumping snow off the smoking
    ground with his boot-high scraper when the ground bursts into flame beside him; he is thrown back a step, arm up;
    the face turns once, to alarm. The cut: the roots of the burning tree hand down to the roots in the peat of shot 4."""
    s = D.Shot(globals(), "fort_nelson_spring_melt_forest_edge")
    s.sky("day", sun_az=-55, strength=0.6)
    s.hero(u=0.3, height=0.3, face_v=0.4, cam_h=0.45, yaw=26)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized()
    s.ground("mud", area=(-30, 30, -6, 60), relief=0.07)
    rnd = random.Random(3)
    for k in range(26):                                      # the last of the snow, melting in patches
        d_ = rnd.uniform(2.6, 18.0); p = s.at(rnd.uniform(-0.4, 1.4), d_)
        drift(f"melt patch {k}", p, rnd.uniform(0.45, 0.8) * (1 + d_ / 8), sq=0.07, seed=k)
    forest(s, "dry spruce", [(0.68, 2.6, 2.8), (0.95, 3.4, 3.2), (1.2, 4.6, 3.4), (0.45, 6.0, 3.6), (0.8, 7.2, 3.8), (1.05, 8.5, 4.0),
                              (0.2, 9.5, 4.0), (0.6, 12.0, 4.4), (1.3, 13.0, 4.4), (0.0, 15.0, 4.6)], seed=11, snow=False, dry=True)
    tree_line(s, "far forest", 30.0, -30.0, 30.0, 26, 6.0, seed=70, snow=False)
    for k, (u, d) in enumerate(((0.15, 60.0), (0.6, 75.0), (1.0, 55.0))):     # the wildfire already running in the hills: smoke over the treeline
        q = s.at(u, d)
        FX.smoke_column(base=(q.x, q.y, 3.0), w=8.0, h=40.0, lean=(0.25, 0.05), col=(0.32, 0.3, 0.3), dens=1.6, seed=20.0 + k, rise=1.2, name=f"hill smoke {k}")
    # the road to town at the forest edge, and its sign
    sign_at = s.at(0.14, 5.0)
    K.cyl("sign post", (sign_at.x - 0.35, sign_at.y, 0.55), 0.03, 1.1, _mat("post grey", "#7A7A76", rough=0.5, metal=0.6), v=10)
    K.cyl("sign post 2", (sign_at.x + 0.35, sign_at.y, 0.55), 0.03, 1.1, _mat("post grey", "#7A7A76", rough=0.5, metal=0.6), v=10)
    K.board("road sign", ["FORT NELSON", "8 km"], (sign_at.x, sign_at.y - 0.04, 1.0), math.atan2(rt.y, rt.x), w=1.0, h=0.5, col="#1F6B3A", ink="#F4F4F0")
    # the burst: the snow patch at his side slumps, the ground smokes, then flames burst up and run up the spruce
    lp = s.hand_point("R", (0.6, 0.95, -0.5), 0.2)
    spot = Vector((lp.x + 0.35, lp.y + 0.3, 0.0))
    patch = drift("slumping snow", spot + Vector((0.1, 0.1, 0)), 0.32, sq=0.3, seed=9)
    _key(patch, "scale", [(0.0, Vector((1.0, 1.0, 0.3))), (0.12, Vector((1.0, 1.0, 0.3))), (0.28, Vector((1.05, 1.05, 0.06))), (0.32, Vector((0.6, 0.6, 0.02)))], s)
    s.appear(patch, 0.33, show=False)
    FX.smoke_column(base=tuple(spot), w=0.7, h=3.0, lean=(0.2, 0.05), col=(0.45, 0.44, 0.44), dens=2.4, seed=3.0,
                    keys=[(0.0, 0.0), (s.T(0.1), 0.0), (s.T(0.25), 1.0), (s.T(1.0), 1.0)], rise=1.0, name="melt smoke")
    FX.fire(base=tuple(spot), w=0.9, h=1.4, smoke=3.0, lean=(0.15, 0.05), seed=5.0, name="burst fire", brightness=2.0, power=250.0,
            keys=[(s.T(a), b) for a, b in ((0.0, 0.0), (0.3, 0.0), (0.36, 1.0), (1.0, 1.0))])
    tree = s.at(0.68, 2.6)
    FX.fire(base=(tree.x, tree.y, 0.8), w=1.0, h=2.2, smoke=6.0, lean=(0.2, 0.05), seed=6.0, name="spruce torch", brightness=2.0, power=300.0,
            keys=[(s.T(a), b) for a, b in ((0.0, 0.0), (0.42, 0.0), (0.55, 1.0), (1.0, 1.0))])
    for k, (u, d, t) in enumerate(((0.95, 3.4, 0.62), (0.45, 6.0, 0.72), (1.2, 4.6, 0.8))):
        q = s.at(u, d)
        FX.fire(base=(q.x, q.y, 0.6), w=1.1, h=2.6, smoke=7.0, lean=(0.2, 0.05), seed=7.0 + k, name=f"crown fire {k}", brightness=2.2, power=350.0,
                keys=[(s.T(a), b) for a, b in ((0.0, 0.0), (t, 0.0), (t + 0.1, 1.0), (1.0, 1.0))])
    s.flash(spot + Vector((0, 0, 0.5)), 0.34, power=900.0, col=(1.0, 0.5, 0.18), dur=0.5, r=0.4, name="burst flash")
    s.debris(spot + Vector((0, 0, 0.1)), 30, 0.34, emissive("ember", "#FF7A1A", 8.0), speed=2.4, size=(0.006, 0.016), seed=8, spread=0.8, up=1.3, ground_z=0.0)
    s.debris(spot + Vector((0, 0, 0.05)), 16, 0.34, _mat("wet soil", "#3A2C22", rough=0.9), speed=1.6, size=(0.015, 0.04), seed=9, spread=0.9, up=0.9, ground_z=0.0)
    s.shake(0.34, amp=0.04, dur=0.6)
    caused(s, patch)
    # his scraper: a long-handled steel rake he is pulling the slumping snow off the smoking ground with
    rk = _E("rake")
    K.cyl("rake handle", (0, 0, 0.0), 0.012, 0.56, _mat("rake ash", "#A9814E", rough=0.55), v=10, parent=rk)
    K.box("rake head", (0, 0, -0.3), (0.2, 0.025, 0.03), _mat("rake steel", "#5E646A", rough=0.35, metal=0.85), bev=0.006, parent=rk)
    for j in range(6):
        K.box("rake tine", (-0.085 + 0.034 * j, 0, -0.34), (0.008, 0.008, 0.06), _mat("rake steel", "#5E646A", rough=0.35, metal=0.85), bev=0.002, parent=rk)
    out = (0.55, 0.95, -0.4); back_ = (0.35, 0.8, -0.35); flung = (0.2, 0.7, 0.2)
    s.handle(rk, [(0.0, out), (0.1, back_), (0.18, out), (0.27, back_), (0.34, flung), (0.5, (0.25, 0.7, 0.1)), (1.0, (0.25, 0.7, 0.1))],
             side="R", back=None, both=False, under=0.0, lead=0.3)
    rk.rotation_mode = 'XYZ'
    for t, a in ((0.0, 30), (0.1, 10), (0.18, 30), (0.27, 10), (0.34, -20), (1.0, -15)):
        rk.rotation_euler = (0, RAD(a), 0); rk.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    s.touch = ("dry spruce:", "far forest:", "melt patch:", "slumping snow:", "melt smoke:", "burst fire:", "spruce torch:", "crown fire:",
               "sign post:", "road sign:", "rake:", "debris:", "hill smoke:")
    s.act([(0.02, "look", spot), (0.04, "face", "determined"), (0.34, "alarmed", None, 0.8), (0.36, "step", (-0.12, -0.14), 0.7),
           (0.5, "look", tree, 0.8), (0.7, "look", s.at(0.45, 6.0, 1.5), 0.8), (0.86, "look", "lens")])
    s.happens("at a forest edge in spring, among the last melting patches of snow and dry brown spruce, he rakes the slumping "
              "snow off a smoking patch of ground when it bursts into flames beside him; the fire runs up the spruce next to "
              "him and into the trees beyond while he is thrown back; a road sign says FORT NELSON 8 km",
              [patch] + _meshes(rk), 0.1, 0.9, moves=_meshes(rk))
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
    s.sky("overcast", sun_az=-30, strength=0.8)
    s.hero(u=0.26, height=0.44, face_v=0.46, cam_h=0.7, yaw=40)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized(); yc = math.atan2(rt.y, rt.x)
    s.ground("mud", area=(-10, 10, -6, 20), relief=0.03)
    peat = FX.ph_mat("brown_mud", scale=0.8, tint="#3A2A1C", name="peat", bump=1.4)
    dark = FX.ph_mat("forrest_ground_01" if FX.have("forrest_ground_01") else "brown_mud", scale=0.8, tint="#2A2016", name="peat dark", bump=1.4)
    # the cut face: it stands beside him, its face to the lens, layer on layer: snow, moss, peat, mineral soil
    hp = s.hand_point("R", (0.55, 0.95, -0.25), 0.25)
    face_y = (hp - Vector((s.C.x, s.C.y, hp.z))).dot(fh) + 0.06                         # the face, just beyond his hand
    C0 = Vector((s.C.x, s.C.y, 0.0))
    def F(x, z, out=0.0): return C0 + fh * (face_y - out) + rt * x + Vector((0, 0, z))
    x0 = (hp - C0).dot(rt) - 0.25
    W = 5.0
    def slab(name, z0, z1, m):
        c = F(x0 + W / 2, (z0 + z1) / 2, -0.6)
        o = K.box(name, (c.x, c.y, c.z), (W, 1.2, z1 - z0), m, bev=0.02); o.rotation_euler = (0, 0, yc); return o
    slab("mineral soil", -0.2, 0.15, FX.ph_mat("rocky_trail", scale=1.0, tint="#6A5A48", name="mineral soil", bump=1.2))
    slab("peat deep", 0.15, 0.55, dark)
    slab("peat", 0.55, 0.95, peat)
    slab("moss mat", 0.95, 1.08, _mat("moss brown", "#5A4A2A", rough=0.95))
    slab("snowpack", 1.08, 1.62, _mat("snowpack plain", "#E9EEF5", rough=0.75))
    # the trench floor where he stands, and the far wall behind him (left), so it is a dug trench, not a step
    c = F(x0 - 1.8, 0.8, -0.6); o = K.box("trench far wall", (c.x, c.y + 0.0, c.z), (0.6, 4.0, 1.6), peat, bev=0.02); o.rotation_euler = (0, 0, yc)
    for k in range(3):
        drift(f"spoil heap {k}", F(x0 + 0.8 + 1.3 * k, 1.62, -0.4), 0.45, sq=0.3, seed=k)
    spruce("trench spruce", F(x0 + 3.0, 1.62, -1.8), 3.2, seed=21)
    spruce("trench spruce 2", F(x0 + 1.2, 1.62, -2.6), 2.8, seed=22)
    # the roots, half buried in the face, and the fire that creeps along them
    rnd = random.Random(4); roots = []; veins = []
    rm = _mat("root dark", "#2A1A10", rough=0.8)
    src = F(x0 + 0.3, 0.42, 0.0)                                # where his probe goes in
    def grow(start, ang, n, rr, name, depth=0):
        """one root: a wandering line down and across the face, with side roots off it"""
        pts = [start]
        for j in range(n):
            step = rt * (0.1 * math.cos(ang)) + Vector((0, 0, 0.1 * math.sin(ang)))
            q = pts[-1] + step
            if not (-0.1 < q.z < 0.95) or not (x0 - 0.1 < (q - C0).dot(rt) < x0 + W - 0.1): break
            pts.append(q); ang += rnd.uniform(-0.45, 0.45)
            if depth < 2 and rnd.random() < 0.3:
                grow(q, ang + rnd.choice((-1, 1)) * rnd.uniform(0.6, 1.1), n // 2, rr * 0.65, name + "b", depth + 1)
        for j, (p_, q_) in enumerate(zip(pts, pts[1:])):
            roots.append(K.capsule(f"root {name} {j}", tuple(p_ - fh * 0.012), tuple(q_ - fh * 0.012), rr, rm, seg=8))
            vm = emissive(f"vein {name} {j}", "#FF5A0E", 0.0); vm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*K.lin("#2A1A10"), 1)
            v = K.capsule(f"vein {name} {j}", tuple(p_ - fh * (0.012 + rr * 0.7)), tuple(q_ - fh * (0.012 + rr * 0.7)), rr * 0.55, vm, seg=8)
            dd = ((p_ + q_) / 2 - src).length
            ta = 0.3 + 0.42 * min(1.0, dd / 1.0) + rnd.uniform(0.0, 0.03)
            dim(s, vm, [(0.0, 0.0), (ta, 0.0), (ta + 0.07, 1.0), (1.0, 1.0)], 2.2)
            veins.append(v)
    for k, xs in enumerate((0.05, 0.3, 0.55, 0.8, 1.05, 1.3)):
        grow(F(x0 + xs, 0.94, 0.0), RAD(-90 + rnd.uniform(-40, 40)), 12, 0.02, str(k))
    for k, zs in enumerate((0.42, 0.7)):                       # roots running across, through where the probe goes
        grow(F(x0 - 0.05, zs, 0.0), RAD(rnd.uniform(-20, 20)), 14, 0.018, "x" + str(k))
    s.glow(src - fh * 0.25, power=60.0, col=(1.0, 0.42, 0.12), r=0.4, name="peat glow", keys=[(0.0, 0.0), (0.3, 0.0), (0.6, 1.0), (1.0, 1.0)])
    s.glow(F(x0 + 1.4, 0.6, 0.3), power=50.0, col=(1.0, 0.42, 0.12), r=0.5, name="peat glow far", keys=[(0.0, 0.0), (0.5, 0.0), (0.85, 1.0), (1.0, 1.0)])
    FX.smoke_column(base=tuple(F(x0 + 1.0, 1.62, -0.3)), w=0.6, h=2.2, lean=(0.15, 0.05), col=(0.5, 0.5, 0.52), dens=2.0, seed=3.0,
                    keys=[(0.0, 0.0), (s.T(0.5), 0.0), (s.T(0.8), 1.0), (s.T(1.0), 1.0)], rise=0.8, name="snow seep smoke")
    # the probe: a long steel soil thermometer with a dial
    pr = _E("probe")
    st = _mat("probe steel", "#9AA0A6", rough=0.25, metal=0.9)
    K.cyl("probe rod", (0, 0, 0.19), 0.011, 0.32, st, v=12, parent=pr)
    K.cyl("probe dial", (0, 0, 0.02), 0.05, 0.03, _mat("dial face", "#F2F0E8", rough=0.4), v=24, parent=pr)
    K.cyl("probe dial rim", (0, 0, 0.005), 0.054, 0.014, st, v=24, parent=pr)
    K.capsule("probe handle", (-0.06, 0, -0.02), (0.06, 0, -0.02), 0.016, _mat("grip black", "#1C1C1C", rough=0.6), parent=pr)
    dirv = (rt * 0.9 + fh * 0.44).normalized()                    # it goes into the face at a slant, so the lens sees its length
    pr.rotation_mode = 'QUATERNION'; pr.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(dirv)
    tip_in = src + fh * 0.06
    into = tip_in - dirv * 0.33                                    # the probe's middle when its tip is in the peat
    s.handle(pr, [(0.0, (0.45, 0.6, -0.35)), (0.12, (0.5, 0.8, -0.3)), (0.24, into - dirv * 0.14), (0.3, into), (1.0, into)],
             side="R", back=None, both=False, under=0.0, lead=0.3)
    s.rack(0.32, 0.6, F(x0 + 0.9, 0.6, 0.0))
    s.push(0.3, 1.0, F(x0 + 0.6, 0.7, 1.6), k=0.18)
    s.touch = ("root:", "vein:", "probe:", "peat", "mineral soil:", "moss mat:", "snowpack:", "trench far wall:", "spoil heap:", "snowpack lump:", "trench spruce", "snow seep smoke:",
               "root:peat", "vein:peat", "probe:peat")
    s.act([(0.02, "look", src), (0.04, "face", "determined"), (0.45, "look", F(x0 + 1.0, 0.6), 0.8), (0.5, "face", "worried"),
           (0.7, "look", F(x0 + 1.6, 0.8), 0.8), (0.86, "look", "lens")])
    s.happens("in a trench dug through deep snow and dark peat, he pushes a long steel probe into the cut face of the peat; "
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
    tent = _mat("tent canvas", "#C8642A", rough=0.85)
    t_ = K.box("crew tent", (tc.x, tc.y, 0.55), (2.2, 1.6, 1.1), tent, bev=0.05); t_.rotation_euler = (0, 0, yc)
    roof = cone("crew tent roof", (tc.x, tc.y, 1.4), 1.6, 0.7, tent, v=4, rot=(0, 0, yc + RAD(45)))
    roof.scale = (1.0, 0.75, 1.0)
    K.box("tent door", tuple(tc - fh * 0.81 + Vector((0, 0, 0.4))), (0.6, 0.02, 0.8), _mat("tent door dark", "#2A1A10", rough=0.9), bev=0.0).rotation_euler = (0, 0, yc)
    firefighter("crew member", s.at(0.55, 5.0), math.atan2(fh.x, -fh.y) + RAD(150), h=1.3)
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
    # the heat camera: a yellow body with a handle and a screen that blooms orange
    cam = _E("heat camera")
    body = _mat("camera yellow", "#E2B21E", rough=0.45)
    K.box("heat camera body", (0, 0, 0), (0.13, 0.08, 0.1), body, bev=0.012, parent=cam)
    K.box("heat camera grip", (0, 0.01, -0.08), (0.04, 0.05, 0.09), _mat("grip black", "#1C1C1C", rough=0.6), bev=0.01, parent=cam)
    K.cyl("heat camera lens", (0, 0.05, 0.0), 0.03, 0.03, _mat("lens glass", "#101418", rough=0.1, metal=0.5), v=20, rot=(RAD(90), 0, 0), parent=cam)
    K.box("heat camera screen", (0, -0.042, 0.005), (0.11, 0.004, 0.08), emissive("screen cold", "#2A1450", 3.0), bev=0.0, parent=cam)
    blob_m = emissive("screen hot", "#FF8A1E", 6.0)
    blob = K.sph("heat camera blob", (0, -0.046, 0.0), 0.028, blob_m, scale=(1.0, 0.1, 0.8), seg=16, ring=8, parent=cam)
    _key(blob, "scale", [(0.0, Vector((0.05, 0.1, 0.05))), (0.4, Vector((0.05, 0.1, 0.05))), (0.55, Vector((1.0, 0.1, 0.8))), (0.8, Vector((1.6, 0.1, 1.2))), (1.0, Vector((1.6, 0.1, 1.2)))], s)
    cam.rotation_euler = (0, 0, yc)
    s.handle(cam, [(0.0, (0.5, 0.3, -0.35)), (0.08, (0.65, 0.35, -0.1)), (0.15, (0.8, 0.15, -0.2)), (0.3, (0.8, -0.05, -0.2)), (0.45, (0.8, 0.35, -0.22)), (0.6, (0.8, 0.15, -0.25)), (1.0, (0.8, 0.15, -0.25))],
             side="R", back=None, both=False)
    s.crane(0.6, 1.0, 0.6, look=s.at(0.55, 3.0, 0.0), k=0.0)
    s.touch = ("night spruce:", "camp spruce:", "flood lights:", "crew tent", "tent door:", "crew member", "under snow glow:", "melt steam:", "heat camera:", "camp gear")
    s.act([(0.02, "look", s.at(0.4, 2.5)), (0.04, "face", "determined"), (0.3, "look", s.at(0.8, 3.0), 0.8), (0.45, "look", s.at(0.52, 1.1), 0.8),
           (0.5, "face", "surprised"), (0.7, "look", s.at(0.6, 5.0), 0.8), (0.82, "face", "determined"), (0.86, "look", "lens")])
    s.happens("at a floodlit wildfire crew camp in the snow at night, he sweeps a yellow heat camera over the white ground; its "
              "screen blooms orange and the snow at his feet starts to glow and steam, then more orange glows bloom under the "
              "snow across the clearing",
              glows + _meshes(cam), 0.3, 0.95, moves=_meshes(cam))
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
