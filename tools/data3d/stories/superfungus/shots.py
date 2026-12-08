"""why a fungus medicine can't kill is spreading (Candida auris: CDC, 8,780 US clinical cases in 2025, up every
year since the first in 2016; it persists on surfaces for months and some common disinfectants don't kill it; Johns
Hopkins, 2019: it may have adapted to heat in warming wetlands, beating the body heat that keeps most fungi out):
a daily-pipeline GROUNDED explainer staged with store/director.py. The microbe is drawn the channel's way, scaled up:
a lumpy purple crust a viewer can watch creep. Five built places, one locked lens each: in a dim ward at night it
creeps along a bed rail toward his hand; in a lab at dusk he starts the pump and a glass column for each year fills,
2025 towering over 2016; in a tiled cleaning room he scrubs a rail and the crust grows back behind his cloth; in a hot
swamp at sunset he turns up a heat lamp and the ordinary mould shrivels while this one spreads; in a sunny nursing
home sunroom he wipes the armrest with the right cleaner and the crust is gone."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0): return K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _tree(o): return [o] + list(o.children_recursive)


def _meshes(o): return [x for x in _tree(o) if x.type in ('MESH', 'FONT')]


def _bump(s, t, up=0.05, dur=0.22):
    """the floor drops out from under him: his whole body lifts `up` metres and lands again (a stagger with a course)"""
    d = s.data; arm = d.arm
    for tt, z in ((t, 0.0), (t + dur * 0.4, up), (t + dur, 0.0), (t + dur + 0.08, -0.012), (t + dur + 0.2, 0.0)):
        F = D._F(s.T(tt)); s.sc.frame_set(F); bpy.context.view_layer.update()
        arm.location = (arm.location.x, arm.location.y, z); arm.keyframe_insert("location", frame=F)
    s.sc.frame_set(1)


def _key(o, path, keys, s):
    for t, v in keys:
        setattr(o, path, v); o.keyframe_insert(path, frame=D._F(s.T(t)))


def _label(name, body, loc, size, yaw, parent=None):
    """dark ink on a light band, standing up, facing the lens (yaw degrees about Z)"""
    root = _E(name)
    w = size * 0.62 * len(body) + size * 0.6
    K.box(name + " band", (0, 0.004, 0), (w, 0.01, size * 1.5), _mat("label band", "#EEEBE3", rough=0.6), bev=0.004, parent=root)
    K.text(name + " ink", body, (0, -0.004, -size * 0.36), size, (RAD(90), 0, 0), _mat("label ink", "#14161A", rough=0.6), extrude=0.002, parent=root)
    if parent: root.parent = parent
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw))
    return root


def seat(name, loc, cloth, yaw=0.0):
    """an airliner seat: legs, pan, back, headrest and an armrest; origin on the floor under the pan's centre"""
    root = _E(name); fr = _mat("seat frame", "#8E9296", rough=0.35, metal=1.0)
    for lx in (-0.12, 0.12): K.box(name + " leg", (lx, 0, 0.12), (0.025, 0.3, 0.24), fr, bev=0.004, parent=root)
    K.box(name + " pan", (0, 0, 0.3), (0.3, 0.36, 0.09), cloth, bev=0.03, parent=root)
    K.box(name + " back", (0, 0.2, 0.62), (0.3, 0.08, 0.66), cloth, bev=0.035, parent=root)
    K.box(name + " headrest", (0, 0.17, 0.92), (0.22, 0.06, 0.14), _mat("headrest cover", "#DDE1E6", rough=0.6), bev=0.02, parent=root)
    K.box(name + " armrest", (0.17, 0.02, 0.44), (0.04, 0.3, 0.04), fr, bev=0.01, parent=root)
    root.location = loc; root.rotation_euler = (0, 0, RAD(yaw))
    return root


def sitter(name, shirt, skin="#C99A7A", hair="#2A1C14"):
    """a seated passenger: hips on the pan, thighs forward, shins down, hands on the thighs; origin at the hips' base"""
    root = _E(name)
    sh = _mat(f"shirt {shirt}", shirt, rough=0.8); sk = _mat(f"skin {skin}", skin, rough=0.55); hr = _mat(f"hair {hair}", hair, rough=0.7)
    tr = _mat("trousers navy", "#262B38", rough=0.8); shoe = _mat("shoe dark", "#151413", rough=0.5)
    for sx in (-1, 1):
        K.capsule(name + " thigh", (sx * 0.06, 0.0, 0.05), (sx * 0.065, -0.22, 0.06), 0.05, tr, parent=root, seg=12)
        K.capsule(name + " shin", (sx * 0.065, -0.23, 0.05), (sx * 0.065, -0.25, -0.28), 0.042, tr, parent=root, seg=12)
        K.box(name + " shoe", (sx * 0.065, -0.28, -0.31), (0.07, 0.12, 0.05), shoe, bev=0.02, parent=root)
    K.capsule(name + " torso", (0, 0.04, 0.08), (0, 0.06, 0.42), 0.12, sh, parent=root, seg=16)
    K.cyl(name + " neck", (0, 0.06, 0.5), 0.035, 0.08, sk, parent=root, v=12)
    K.sph(name + " head", (0, 0.05, 0.62), 0.09, sk, scale=(0.9, 1.0, 1.1), parent=root, seg=24, ring=14)
    K.sph(name + " hair", (0, 0.07, 0.67), 0.092, hr, scale=(0.94, 1.02, 0.8), parent=root, seg=24, ring=14)
    K.sph(name + " nose", (0, -0.035, 0.61), 0.016, sk, parent=root, seg=10, ring=8)
    for sx in (-1, 1):
        K.capsule(name + " upper arm", (sx * 0.13, 0.06, 0.4), (sx * 0.13, 0.02, 0.18), 0.035, sh, parent=root, seg=10)
        K.capsule(name + " forearm", (sx * 0.13, 0.02, 0.18), (sx * 0.08, -0.16, 0.12), 0.03, sk, parent=root, seg=10)
    return root



PURPLE = "#8A4BA8"
CREAM = "#D9D2B0"


def SPORE(): return bpy.data.materials.get("candida spore") or _mat("candida spore", "#2A2E22", rough=0.6)


def crust_mat():
    """a mould colony's surface: a creamy, khaki-grey crust mottled darker, with a fine bumpy grain (look 1 and 2: the
    smooth lilac lumps read as "purple foam or pillows ... no fuzzy, moldy or colony surface"; it is now drawn the
    way people know mould: a pale, sickly crust furred with white hairs and dotted with spore heads)"""
    m = bpy.data.materials.get("candida colony")
    if m: return m
    m = _mat("candida colony", CREAM, rough=0.95, emit=0.05); nt = m.node_tree; bs = nt.nodes.get("Principled BSDF")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 140.0; nz.inputs["Detail"].default_value = 8.0
    rmp = nt.nodes.new("ShaderNodeValToRGB"); rmp.color_ramp.elements[0].position = 0.4; rmp.color_ramp.elements[1].position = 0.68
    rmp.color_ramp.elements[0].color = (0.12, 0.14, 0.07, 1.0); rmp.color_ramp.elements[1].color = (0.5, 0.52, 0.34, 1.0)
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 1.0; bump.inputs["Distance"].default_value = 0.004
    nt.links.new(nz.outputs["Fac"], rmp.inputs["Fac"]); nt.links.new(rmp.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    if "Sheen Weight" in bs.inputs: bs.inputs["Sheen Weight"].default_value = 1.0; bs.inputs["Sheen Tint"].default_value = (1.0, 1.0, 0.95, 1.0)
    return m


def fuzz_mat(): return bpy.data.materials.get("mould fuzz") or _mat("mould fuzz", "#D6D9C6", rough=0.8)


def fur(b, rr, n=160, seed=1):
    """white hairs standing out of a blob: a hair particle system on its mesh (Cycles draws them as curves)"""
    b.data.materials.append(fuzz_mat())
    mod = b.modifiers.new("mould fuzz", 'PARTICLE_SYSTEM'); st = mod.particle_system.settings
    st.type = 'HAIR'; st.count = n; st.hair_length = rr * 0.28
    st.material = 2; st.root_radius = 1.0; st.tip_radius = 0.2; st.radius_scale = rr * 0.035
    st.child_type = 'INTERPOLATED'; st.rendered_child_count = 6; st.child_percent = 2; st.child_length = 0.9; st.roughness_1 = 0.02
    mod.particle_system.seed = seed
    return b


def crust(name, pts, times, s, r=0.02, grow=0.05, seed=1, m=None, hair=True):
    """a mould colony of blobs at pts, each arriving (growing from nothing) at its share of the shot in times: a pale
    mottled crust, furred white, with spore heads on stalks standing out of it"""
    rnd = random.Random(seed); m = m or crust_mat(); out = []
    stalk = bpy.data.materials.get("spore stalk") or _mat("spore stalk", "#B8BBA6", rough=0.7)
    for k, (p, t) in enumerate(zip(pts, times)):
        rr = r * rnd.uniform(0.7, 1.25)
        b = K.sph(f"{name} {k}", tuple(p), rr, m, scale=(1.0, 1.0, rnd.uniform(0.55, 0.8)), seg=16, ring=10)
        full = tuple(b.scale)
        if hair: fur(b, rr, seed=seed * 31 + k)
        for j in range(5):                                # spore heads on stalks standing out of the fuzz
            a = rnd.uniform(0, 2 * math.pi); rad = rnd.uniform(0.0, 0.6) * rr
            base = Vector(p) + Vector((math.cos(a) * rad, math.sin(a) * rad, rr * full[2] * 0.7)); hgt = rr * rnd.uniform(0.6, 1.0)
            K.cyl(f"{name} {k} stalk", tuple(base + Vector((0, 0, hgt / 2))), rr * 0.035, hgt, stalk, v=6, parent=b)
            K.sph(f"{name} {k} spore", tuple(base + Vector((0, 0, hgt))), rr * 0.13, SPORE(), seg=10, ring=6, parent=b)
        _key(b, "scale", [(0.0, (0.001, 0.001, 0.001)), (max(0.0, t), (0.001, 0.001, 0.001)), (min(1.0, t + grow), full)], s)
        b["full"] = full; out.append(b)
    return out


def _gone(blobs, times, s, dur=0.04):
    for b, t in zip(blobs, times):
        full = tuple(b["full"]); _key(b, "scale", [(t, full), (t + dur, (0.001, 0.001, 0.001))], s)


def _back(blobs, times, s, dur=0.06):
    for b, t in zip(blobs, times):
        full = tuple(b["full"]); _key(b, "scale", [(t, (0.001, 0.001, 0.001)), (t + dur, full)], s)


def hospital_bed(name, loc, rail_z, yaw=0.0, gap=0.0):
    """a ward bed: frame, mattress, sheet, pillow, a steel side rail along its near (-y) side at rail_z. Returns
    (root, rail_y_local)"""
    root = _E(name); steel = _mat("bed steel", "#C3C8CC", rough=0.3, metal=1.0)
    for x in (-0.95, 0.95):
        for y in (-0.42, 0.42): K.cyl(name + " leg", (x, y, 0.2), 0.025, 0.4, steel, v=12, parent=root)
    K.box(name + " frame", (0, 0, 0.42), (2.0, 0.9, 0.06), steel, bev=0.01, parent=root)
    K.box(name + " mattress", (0, 0, 0.52), (1.96, 0.86, 0.14), _mat("mattress blue", "#8FB4CE", rough=0.7), bev=0.04, parent=root)
    K.box(name + " sheet", (0.25, 0, 0.6), (1.4, 0.9, 0.04), _mat("sheet white", "#EEF1F2", rough=0.8), bev=0.02, parent=root)
    K.box(name + " pillow", (-0.75, 0.0, 0.64), (0.34, 0.6, 0.1), _mat("pillow white", "#F4F4F2", rough=0.8), bev=0.04, parent=root)
    K.box(name + " headboard", (-1.02, 0, 0.75), (0.05, 0.9, 0.55), _mat("headboard", "#D9DEE2", rough=0.5), bev=0.02, parent=root)
    ry = -0.5 - gap
    K.cyl(name + " rail", (0, ry, rail_z), 0.016, 1.3, steel, rot=(0, math.radians(90), 0), v=16, parent=root)
    for x in (-0.6, 0.0, 0.6):
        K.cyl(name + " rail post", (x, ry, (rail_z + 0.45) / 2), 0.012, rail_z - 0.45, steel, v=10, parent=root)
        if gap: K.box(name + " rail arm", (x, (ry - 0.45) / 2, 0.45), (0.024, -ry - 0.45 + 0.02, 0.024), steel, bev=0.004, parent=root)
    root.location = loc; root.rotation_euler = (0, 0, math.radians(yaw))
    return root, ry


# ======================================================================================================= shot 1
def shot1():
    """a dim ward at night: he reaches for the bed rail beside him, and a purple crust creeps along it from the far end
    toward his hand; he snatches the hand back and turns to us"""
    h = 1.7
    s = D.Shot(globals(), "night_ward_bed_rail")
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#B9CBC4", w=(-1.4, 2.6), d=(-2.6, 5.2), h=h, window=(0.2, 1.4), sky="night", sun_az=160, lamp=130.0, trim="#8FA39C", floor_tile=1.0)
    s.hero(u=0.3, height=0.46, face_v=0.58, cam_h=0.9, yaw=24)
    hp = s.hand_point("R", "out", 0.2)
    rail_z = hp.z
    bed, ry = hospital_bed("ward bed", (hp.x + 0.57, hp.y + 0.05, 0), rail_z, yaw=-90)     # its length runs away from us at his right
    bpy.context.view_layer.update()
    a = bed.matrix_world @ Vector((-0.6, ry, rail_z)); b = bed.matrix_world @ Vector((0.6, ry, rail_z))
    # the monitor and a drip stand behind the bed, a second bed far off in the dark
    mon = _mat("monitor glow", "#2FD27A", rough=0.3, emit=3.0)
    K.box("bedside monitor", (hp.x + 1.25, hp.y + 2.0, 1.05), (0.34, 0.06, 0.26), _mat("monitor case", "#2A2E33", rough=0.4), bev=0.02)
    K.box("monitor trace", (hp.x + 1.25, hp.y + 1.965, 1.05), (0.28, 0.005, 0.02), mon, bev=0.0)
    K.cyl("drip stand", (hp.x + 1.25, hp.y + 1.3, 0.8), 0.012, 1.6, _mat("bed steel", "#C3C8CC", rough=0.3, metal=1.0), v=10)
    K.box("drip bag", (hp.x + 1.25, hp.y + 1.27, 1.45), (0.1, 0.03, 0.16), _mat("drip bag", "#DDEBF0", rough=0.2), bev=0.02)
    hospital_bed("far bed", (hp.x - 0.9, hp.y + 2.8, 0), 0.62, yaw=-90)
    hospital_bed("far bed 2", (hp.x + 0.15, hp.y + 3.7, 0), 0.62, yaw=0)
    for k in range(3): K.box("ceiling light", (hp.x + 0.3, hp.y + 0.6 + 1.2 * k, 1.69), (0.5, 0.25, 0.02), _mat("ceiling panel", "#FFF6E0", rough=0.3, emit=4.0), bev=0.004)
    K.cyl("curtain track", (hp.x + 1.0, hp.y + 1.2, 1.62), 0.01, 3.0, _mat("bed steel", "#C3C8CC", rough=0.3, metal=1.0), rot=(RAD(90), 0, 0), v=8)
    K.cyl("mop bucket", (hp.x - 0.45, hp.y + 0.9, 0.15), 0.15, 0.3, _mat("bucket yellow", "#E2B32A", rough=0.5), v=24)
    K.cyl("mop handle", (hp.x - 0.42, hp.y + 0.92, 0.75), 0.012, 1.2, _mat("mop handle", "#6A6E72", rough=0.4, metal=0.6), rot=(RAD(8), RAD(-6), 0), v=8)
    K.box("wet floor sign", (hp.x - 0.75, hp.y + 1.6, 0.3), (0.28, 0.14, 0.6), _mat("caution yellow", "#F2C230", rough=0.5), bev=0.03)
    sign = _label("ward sign", "U.S. HOSPITAL WARD", (hp.x + 0.2, 5.17, 1.3), 0.08, 0)
    # the colony: already thick on the rail and the mattress edge when we cut in, and still creeping toward his hand
    n = 22; pts = []; ts = []
    for k in range(n):
        f = k / (n - 1); p = a.lerp(b, f * 0.97)
        if k == 12: continue                              # the spot under his bottle: the drops land there and it regrows
        pts.append(p + Vector((0, -0.005, 0.012))); ts.append(0.0 if f < 0.85 else 0.4 + 0.6 * (f - 0.85))
    blobs = crust("crust on rail", pts, ts, s, r=0.045, seed=3)
    for k in range(26):                                   # and over the mattress's near edge, the whole length
        if k == 17: continue
        f = k / 25; p = a.lerp(b, -0.15 + f * 1.05) + Vector((0.1 + 0.05 * math.sin(k * 1.7), 0, 0.17))
        blobs += crust(f"crust on sheet {k}", [p], [0.0 if f < 0.75 else 0.35 + 0.4 * (f - 0.75)], s, r=0.07, seed=10 + k)
    # and then it jumps to the beds down the ward
    for bi, (bx, by) in enumerate(((hp.x - 0.9, hp.y + 2.8), (hp.x + 0.15, hp.y + 3.7))):
        for k in range(9):
            p = Vector((bx + 0.33 + 0.05 * math.sin(k), by - 0.7 + 0.17 * k, 0.66)) if bi == 0 else Vector((bx - 0.8 + 0.2 * k, by - 0.42, 0.66))
            blobs += crust(f"crust on far bed {bi} {k}", [p], [0.5 + 0.12 * bi + 0.02 * k], s, r=0.06, seed=70 + 10 * bi + k)
    near = a.lerp(b, (a.y - hp.y) / (a.y - b.y)) + Vector((0, 0, 0.06))
    # the medicine: a big labelled antifungal bottle; he squeezes it over the colony, every drop fizzes on it and
    # the colony grows straight over the spot (look 2: "nothing is seen hitting the fungus and failing")
    drop_at = a.lerp(b, 0.42) + Vector((0, -0.005, 0.05))
    dr = _E("antifungal bottle")
    K.cyl("antifungal glass", (0, 0, 0.07), 0.045, 0.14, _mat("antifungal amber", "#9A5A1E", rough=0.15), v=20, parent=dr)
    K.cyl("antifungal cap", (0, 0, 0.16), 0.022, 0.04, _mat("dropper cap", "#F2F2F2", rough=0.4), v=16, parent=dr)
    K.cyl("antifungal tip", (0, 0, 0.2), 0.008, 0.05, _mat("dropper cap", "#F2F2F2", rough=0.4), v=10, parent=dr)
    _label("antifungal label", "ANTIFUNGAL", (0, -0.047, 0.07), 0.016, 0, parent=dr)
    rt1 = Vector((s.rt.x, s.rt.y, 0)).normalized(); aimv = (rt1 * math.sin(RAD(55)) + Vector((0, 0, math.cos(RAD(55))))).normalized()
    eul = Vector((0, 0, 1)).rotation_difference(aimv).to_euler(); dr.rotation_euler = eul     # tipped over the colony, squeezing, never up at his mouth
    _key(dr, "rotation_euler", [(0.0, tuple(eul)), (1.0, tuple(eul))], s)
    s.handle(dr, [(0.0, (0.38, 0.75, 0.3)), (0.04, (0.38, 0.75, 0.3)), (0.12, (0.42, 0.75, 0.27)), (0.46, (0.42, 0.75, 0.27)), (0.54, (0.38, 0.75, 0.24)), (0.6, (0.38, 0.75, 0.24))], side="R", back=0.6, both=False, lead=0.6)
    s.sc.frame_set(D._F(s.T(0.2))); bpy.context.view_layer.update(); tip = dr.matrix_world @ Vector((0, 0, 0.225))
    med = _mat("medicine drop", "#3FD0FF", rough=0.05, emit=1.5); fizz = _mat("fizz bubble", "#F4FBFF", rough=0.1, emit=0.8)
    for j, t in enumerate((0.22, 0.31, 0.4)):
        d_ = K.sph("medicine drop", tuple(tip), 0.016, med, seg=12, ring=8)
        hit = drop_at + Vector((0.03 * (j - 1), 0, 0.02))
        _key(d_, "scale", [(0.0, (0.001,) * 3), (t - 0.005, (0.001,) * 3), (t, (1, 1, 1)), (t + 0.04, (1, 1, 1)), (t + 0.06, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
        s.move(d_, [(t, tuple(tip), None), (t + 0.04, tuple(hit), None)], ease=False, by="machine")
        for q in range(5):                               # it fizzes on the colony and is gone
            bb = K.sph("fizz bubble", tuple(hit + Vector((0.012 * (q - 2), 0.01 * ((q * 7) % 3 - 1), 0.01))), 0.009, fizz, seg=10, ring=6)
            tq = t + 0.04 + 0.008 * q
            _key(bb, "scale", [(0.0, (0.001,) * 3), (tq, (0.001,) * 3), (tq + 0.03, (1.4, 1.4, 1.4)), (tq + 0.07, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
            s.move(bb, [(tq, tuple(bb.location), None), (tq + 0.07, tuple(Vector(bb.location) + Vector((0, 0, 0.06))), None)], ease=False, by="machine")
        blobs += crust(f"crust regrows {j}", [hit + Vector((0, 0, 0.01))], [t + 0.12], s, r=0.04, seed=90 + j)
    s.sc.frame_set(1)
    s.touch = ("crust on:crust on", "crust on:crust regrows", "crust regrows:crust regrows", "crust on rail:ward bed", "crust on sheet:ward bed", "crust regrows:ward bed", "crust on far bed:far bed", "medicine drop:crust", "fizz bubble:crust", "fizz bubble:fizz bubble", "fizz bubble:medicine drop", "antifungal:ward bed", "antifungal:antifungal", "ward sign:", "far bed:far bed", "mop:mop")
    s.glow(near + Vector((0, -0.05, 0.1)), power=2.0, col=(1.0, 0.95, 0.8), keys=[(0.0, 0.0), (0.3, 0.0), (0.5, 1.0), (1.0, 1.0)], r=0.06, name="crust glow")
    s.act([(0.02, "look", drop_at), (0.05, "face", "determined"), (0.38, "look", near), (0.4, "face", "alarmed"), (0.74, "turn", -5, 0.8), (0.78, "step", (0.0, -0.13), 0.8), (0.84, "look", "lens"), (0.86, "face", "worried")])
    s.happens("in a hospital ward at night a fuzzy white mould covers a bed rail; he squeezes an ANTIFUNGAL bottle over it, every drop fizzes and the mould grows straight back over the spot, creeps toward his hand and jumps to the beds down the ward; he backs away", blobs, 0.0, 0.8, moves=blobs)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a white lab at dusk, a city in the window: he presses the pump button on the bench and a row of glass columns,
    one a year from 2016 to 2025, fills with the purple culture one after another, the last towering over him"""
    s = D.Shot(globals(), "window_lab_culture_columns")
    s.room(floor="concrete_floor_02", wall="white_rough_plaster", tint="#F2F4F5", w=(-1.6, 3.4), d=(-2.6, 3.0), h=2.4, window=(-1.0, 0.6), sky="dusk", sun_az=-150, lamp=150.0, trim="#C9CED2", floor_tile=1.0)
    s.hero(u=0.25, height=0.4, face_v=0.56, cam_h=0.75, yaw=48)
    hp = s.hand_point("R", "out", 0.2)
    # the pump console beside him on the floor, a big red button on its top at his hand, PUMP written on its face
    con = Vector((hp.x + 0.02, hp.y + 0.1, 0.0))
    con = con + Vector((0.01, 0.01, 0))
    K.box("pump console", (con.x, con.y, (hp.z - 0.06) / 2), (0.14, 0.13, hp.z - 0.06), _mat("console grey", "#3A3F45", rough=0.4, metal=0.3), bev=0.012)
    btn = K.cyl("pump button", (con.x, con.y, hp.z - 0.03), 0.04, 0.06, _mat("button red", "#D2332B", rough=0.35, emit=0.0), v=24)
    _label("console label", "PUMP", (con.x, con.y - 0.07, hp.z - 0.2), 0.03, 0)
    em = btn.data.materials[0].node_tree.nodes.get("Principled BSDF")
    if em and "Emission Strength" in em.inputs:
        for t, v in ((0.0, 0.0), (0.2, 0.0), (0.22, 6.0), (0.7, 6.0), (0.74, 0.0), (1.0, 0.0)):
            em.inputs["Emission Strength"].default_value = v; em.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    if em and "Emission Color" in em.inputs: em.inputs["Emission Color"].default_value = (1.0, 0.2, 0.1, 1.0)
    s.press(btn, [0.2], side="R", depth=0.012, hover=0.03, lift=0.06)
    s.act([(0.72, "turn", 5, 1.0)])                       # at the end he turns from the columns to us
    glass = _mat("column glass", "#DDEBF2", rough=0.05); glass.blend_method = 'BLEND'
    bs = glass.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Alpha"].default_value = 0.12
        if "Transmission Weight" in bs.inputs: bs.inputs["Transmission Weight"].default_value = 0.0
    culture = _mat("culture mould", "#55603A", rough=0.8, emit=0.35)
    heights = [0.03, 0.06, 0.1, 0.18, 0.3, 0.45, 0.72, 0.98, 1.3, 1.6]   # shares of the 2025 column (CDC counts, rounded to the eye)
    H = 1.5; fills = []; x0 = hp.x + 0.2
    for k, hh in enumerate(heights):
        x = x0 + 0.068 * k; y = hp.y + 0.6
        K.cyl("column glass", (x, y, 0.06 + H / 2), 0.04, H, glass, v=24)
        K.cyl("column base", (x, y, 0.03), 0.044, 0.06, _mat("column base", "#3A3F45", rough=0.4, metal=0.6), v=24)
        K.cyl("column cap", (x, y, 0.06 + H), 0.043, 0.03, _mat("column base", "#3A3F45", rough=0.4, metal=0.6), v=24)
        rise = _E(f"column rise {k}")
        K.cyl(f"column culture {k}", (0, 0, 0.5), 0.034, 1.0, culture, v=24, parent=rise)
        rise.location = (x, y, 0.06)
        t0 = 0.22 + 0.045 * k; t1 = t0 + 0.04
        if k < 3: t0, t1 = 0.0, 0.0                       # the first years are there when we cut in
        _key(rise, "scale", [(0.0, (1, 1, 0.001 if k >= 3 else H * hh / 1.6)), (max(t0, 0.0), (1, 1, 0.001 if k >= 3 else H * hh / 1.6)), (max(t1, 0.001), (1, 1, H * hh / 1.6)), (1.0, (1, 1, H * hh / 1.6))], s)
        fills.append(rise)
        K.box("feed pipe", (x, y - 0.12, 0.05), (0.03, 0.16, 0.03), _mat("pipe grey", "#8A9096", rough=0.35, metal=0.8), bev=0.005)
    K.box("feed manifold", (x0 + 0.32, hp.y + 0.46, 0.05), (0.75, 0.04, 0.04), _mat("pipe grey", "#8A9096", rough=0.35, metal=0.8), bev=0.005)
    _label("label 2016", "2016", (x0, hp.y + 0.53, 0.62), 0.05, 0)
    _label("label 2025", "2025", (x0 + 0.612, hp.y + 0.53, 0.62), 0.05, 0)
    _label("name card", "CANDIDA AURIS", (hp.x + 0.3, hp.y + 1.2, 2.0), 0.085, 0)
    _label("wall title", "U.S. PATIENTS INFECTED", (x0 + 0.31, hp.y + 0.5, 0.36), 0.04, 0)
    # the culture it comes from: a labelled jar of the purple colony on a cart beside him, and the lab around him
    cart = K.box("lab cart", (hp.x - 0.35, hp.y + 0.5, 0.3), (0.4, 0.3, 0.6), _mat("cart steel", "#C9CDD1", rough=0.3, metal=0.9), bev=0.01)
    K.cyl("culture jar", (hp.x - 0.35, hp.y + 0.5, 0.72), 0.08, 0.24, glass, v=24)
    crust("culture in jar", [Vector((hp.x - 0.35 + 0.03 * math.cos(j), hp.y + 0.5 + 0.03 * math.sin(j), 0.64 + 0.02 * (j % 3))) for j in range(8)], [0.0] * 8, s, r=0.035, seed=21, grow=0.01)
    _label("jar label", "C. AURIS", (hp.x - 0.35, hp.y + 0.415, 0.68), 0.03, 0)
    for k in range(4):
        K.box("lab shelf", (x0 + 0.4, hp.y + 1.25, 0.9 + 0.3 * k), (1.3, 0.22, 0.025), _mat("shelf white", "#E4E6E8", rough=0.5), bev=0.004) if k else None
    for k in range(9):
        c = ("#3A7BC8", "#E8C83A", "#5AA05A", "#D0402F")[k % 4]
        K.cyl("reagent bottle", (x0 - 0.15 + 0.15 * k, hp.y + 1.25, 1.27 + 0.3 * (k % 2)), 0.03, 0.12, _mat(f"reagent {c}", c, rough=0.3), v=14)
    s.act([(0.02, "look", btn), (0.05, "face", "worried"), (0.3, "look", fills[5]), (0.6, "look", fills[9]), (0.62, "face", "alarmed"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.touch = ("culture in jar:culture in jar", "culture in jar:culture jar", "culture jar:lab cart", "jar label:culture jar", "reagent bottle:lab shelf", "column:column", "feed pipe:column", "feed manifold:feed pipe", "label 2016:", "label 2025:", "pump button:pump console", "console label:pump console", "name card:", "wall title:")
    s.happens("in a white lab at dusk, under a CANDIDA AURIS card, he presses the PUMP button and a row of glass columns, one a year from 2016 to 2025, fills with the mould one after another, each taller than the last, the 2025 one towering over him", [x for r in fills for x in r.children], 0.2, 0.7, moves=[x for r in fills for x in r.children])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a bright ward by day, a calendar on the wall: the steel side rail of the bed beside him is crusted with the
    fuzzy purple colony; he scrubs it with a cleaning cloth and the rail comes up clean, and then, as the calendar
    flips from January to April to July, the colony grows right back where he wiped; he flings the cloth down (look 1:
    "the cleaner isn't seen failing ... 'for months' isn't shown ... go back to the ward rail")"""
    s = D.Shot(globals(), "bright_day_ward_calendar")
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#E8EEF0", w=(-1.3, 2.4), d=(-2.6, 1.8), h=2.0, window=(-1.0, 0.2), sky="day", sun_az=-150, lamp=170.0, trim="#AFC2C8", floor_tile=1.0)
    s.hero(u=0.22, height=0.42, face_v=0.55, cam_h=0.65, yaw=30)
    s.act([(0.01, "step", (0.075, -0.13), 0.8)])                 # he walks up to the bed
    hp = s.hand_point("R", "out", 0.22)
    # the bed across the frame to his right, its side rail running away from his hand at its height
    RZ = 0.56; sc = (hp.z - 0.12) / RZ
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); perp = Vector((-rt.y, rt.x, 0))
    mid = hp + rt * (0.15 + 0.62 * sc) + perp * 0.02; mid.z = 0.0
    bed, ry = hospital_bed("ward bed", (0, 0, 0), RZ, yaw=0.0)
    bed.scale = (-sc, sc, sc); bed.rotation_euler = (0, 0, math.atan2(rt.y, rt.x)); bed.location = tuple(mid - perp * ry * sc)     # mirrored: the headboard is the far end
    bpy.context.view_layer.update()
    a = bed.matrix_world @ Vector((0.62, ry, RZ)); b = bed.matrix_world @ Vector((-0.62, ry, RZ))
    cab = bed.matrix_world @ Vector((-1.25, 0.0, 0.0)); cab.z = 0.0
    K.box("bedside cabinet", (cab.x, cab.y, 0.25 * sc), (0.4 * sc, 0.4 * sc, 0.5 * sc), _mat("cabinet", "#DCE3E6", rough=0.5), bev=0.01)
    K.cyl("drip stand", (cab.x + 0.1, cab.y + 0.35, 0.8), 0.012, 1.6, _mat("bed steel", "#C3C8CC", rough=0.3, metal=1.0), v=10)
    K.box("drip bag", (cab.x + 0.1, cab.y + 0.32, 1.45), (0.1, 0.03, 0.16), _mat("drip bag", "#DDEBF0", rough=0.2), bev=0.02)
    # the wall calendar, big beside the bed: January, then April, then July
    cal = Vector((hp.x + 0.8, 1.77, 1.15))
    K.box("calendar page", (cal.x, cal.y, cal.z), (0.66, 0.01, 0.8), _mat("calendar white", "#FAFAF7", rough=0.6), bev=0.004)
    K.box("calendar top", (cal.x, cal.y - 0.006, cal.z + 0.31), (0.66, 0.01, 0.18), _mat("calendar red", "#C8362E", rough=0.5), bev=0.004)
    ink = _mat("calendar ink", "#14161A", rough=0.6)
    for k in range(4):
        for j in range(6): K.box("calendar day", (cal.x - 0.25 + 0.1 * j, cal.y - 0.007, cal.z - 0.3 + 0.09 * k), (0.07, 0.004, 0.06), _mat("day grey", "#D4D6D8", rough=0.6), bev=0.0)
    months = []
    for m, (t0, t1) in zip(("JAN", "APR", "JUL"), ((0.0, 0.56), (0.56, 0.68), (0.68, 1.01))):
        o = K.text("calendar month", m, (cal.x, cal.y - 0.015, cal.z + 0.07), 0.2, (RAD(90), 0, 0), ink, extrude=0.003)
        for f in range(1, s.NF + 1, 1):
            t = (f - 1) / 30.0; vis = s.T(t0) <= t < s.T(t1)
            if f == 1 or (s.T(t0) <= t < s.T(t0) + 1 / 30.0) or (s.T(t1) <= t < s.T(t1) + 1 / 30.0):
                o.hide_render = not vis; o.keyframe_insert("hide_render", frame=f)
        months.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in months}
    # the colony, thick on the bed's own rail
    nb = 16; pts = [a.lerp(b, 0.06 + 0.55 * k / (nb - 1)) + Vector((0, 0, 0.035)) for k in range(nb)]
    blobs = crust("crust on bed rail", pts, [0.0] * nb, s, r=0.065, seed=5, grow=0.01)
    # the ward's disinfectant: a big trigger bottle with its name on it; he sprays the colony three times and it
    # shrugs the mist off and grows (look 2: "no spray, wipe or contact with a visible effect is shown")
    sp = _E("disinfectant bottle")
    K.cyl("disinfectant body", (0, 0, -0.06), 0.045, 0.18, _mat("cleaner white", "#EEF2F4", rough=0.35), v=20, parent=sp)
    K.box("disinfectant head", (0, -0.025, 0.06), (0.05, 0.09, 0.05), _mat("trigger blue", "#2F6FD0", rough=0.4), bev=0.01, parent=sp)
    K.cyl("disinfectant nozzle", (0, -0.085, 0.065), 0.01, 0.04, _mat("trigger blue", "#2F6FD0", rough=0.4), rot=(RAD(90), 0, 0), v=10, parent=sp)
    K.box("disinfectant trigger", (0, -0.05, 0.02), (0.02, 0.02, 0.05), _mat("trigger blue", "#2F6FD0", rough=0.4), bev=0.004, parent=sp)
    _label("disinfectant label", "DISINFECTANT", (0, -0.047, -0.06), 0.012, 0, parent=sp)
    th = math.atan2(rt.x, -rt.y); sp.rotation_euler = (0, 0, th)      # its nozzle points along the rail, at the colony
    _key(sp, "rotation_euler", [(0.0, (0, 0, th)), (1.0, (0, 0, th))], s)
    hold = (0.45, 0.7, -0.2)
    s.handle(sp, [(0.0, hold)] + [(0.02 * k, hold) for k in range(1, 50)] + [(1.0, hold)], side="R", back=None, both=False, lead=0.6)
    mist = _mat("cleaner mist", "#E8F4FF", rough=0.2, emit=0.8)
    for k, t in enumerate((0.26, 0.36, 0.5, 0.64)):
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update(); nz = sp.matrix_world @ Vector((0, -0.11, 0.065))
        s.debris(nz, 40, t, mist, speed=0.45, size=(0.008, 0.016), seed=40 + k, spread=0.3, up=0.1, ground_z=a.z + 0.02)
    s.sc.frame_set(1)
    for k, bl in enumerate(blobs):                       # the colony keeps growing through the spray, month after month
        full = tuple(bl["full"]); big = tuple(v * 1.4 for v in full)
        _key(bl, "scale", [(0.5, full), (0.7 + 0.01 * k, big), (1.0, big)], s)
    s.touch = ("crust on:crust on", "crust on bed rail:ward bed", "calendar:calendar", "drip:drip", "debris:crust", "debris:debris", "debris:ward bed", "debris:disinfectant", "disinfectant:disinfectant")
    s.act([(0.02, "look", blobs[4]), (0.05, "face", "determined"), (0.5, "look", cal), (0.52, "face", "surprised"), (0.62, "look", blobs[3]), (0.66, "face", "angry"), (0.86, "look", "lens"), (0.88, "face", "sad")])
    s.happens("in a bright hospital ward he sprays a fuzzy mould on a bed's steel rail with a DISINFECTANT bottle; the mist lands on it and it keeps growing as the big wall calendar flips from January to April to July", blobs, 0.26, 0.8, moves=blobs)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """a hot mangrove swamp at sunset: on a fallen log beside him an ordinary green mould and the purple crust sit side
    by side under a heat lamp; he turns the lamp's dial up, the lamp glows orange, the green mould shrivels black and
    the purple crust spreads over the whole log"""
    s = D.Shot(globals(), "sunset_mangrove_heat_lamp"); s.sky("sunset", sun_az=-120)
    s.hero(u=0.17, height=0.38, face_v=0.57, cam_h=0.6, yaw=26)
    s.ground("mud", area=(-8, 8, -4, 2.8))
    # a scorching sun low over the swamp, and its heat haze
    sun_p = s.at(0.62, 40.0, 7.0)
    K.sph("scorching sun", tuple(sun_p), 2.2, _mat("sun disc", "#FF8A20", rough=1.0, emit=2.5), seg=32, ring=16)
    FX.glow_light(tuple(sun_p + Vector((0, -6, 0))), power=60000, col=(1.0, 0.55, 0.2), r=3.0, name="sun glow")
    FX.water(area=(-60, 60, 2.6, 80), z=0.02, col="#3E4A2E", wave=0.15, name="swamp water")
    rnd = random.Random(4); bark = _mat("mangrove bark", "#4A3A2C", rough=0.85); leaf = _mat("mangrove leaf", "#3F5A2A", rough=0.7)
    for k in range(18):
        x = rnd.uniform(-6, 7); y = rnd.uniform(3.5, 14); hh = rnd.uniform(2.2, 4.5)
        K.cyl("mangrove trunk", (x, y, hh / 2), 0.08, hh, bark, v=10)
        for j in range(5):
            ang = 2 * math.pi * j / 5 + rnd.uniform(-0.3, 0.3); rx, ry_ = math.cos(ang) * 0.5, math.sin(ang) * 0.5
            K.capsule("mangrove root", (x, y, 0.6), (x + rx, y + ry_, -0.05), 0.03, bark, seg=8)
        K.sph("mangrove crown", (x, y, hh + 0.3), 1.0, leaf, scale=(1.4, 1.2, 0.8), seg=16, ring=10)
    hp = s.hand_point("R", "out", 0.1)
    log_z = hp.z - 0.2
    logbark = FX.ph_mat("bark_brown_02" if FX.have("bark_brown_02") else "brown_mud", scale=0.3, tint="#5A4232", name="log bark", bump=1.6)
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); LY = math.degrees(math.atan2(rt.y, rt.x))
    fwh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    LC = Vector((hp.x, hp.y, 0)) + rt * 0.36 + fwh * 0.45
    lg = K.cyl("fallen log", (LC.x, LC.y, log_z / 2 + 0.06), log_z / 2 + 0.06, 0.72, logbark, rot=(0, math.radians(90), math.radians(LY)), v=20)
    for sgn in (-1, 1):                                 # the sawn ends show their rings
        e = Vector((LC.x, LC.y, log_z / 2 + 0.06)) + sgn * 0.361 * rt
        K.cyl("log end", tuple(e), log_z / 2 + 0.055, 0.004, _mat("log rings", "#B08A5A", rough=0.8), rot=(0, math.radians(90), math.radians(LY)), v=20)
    top = Vector((LC.x, LC.y, log_z + 0.12))
    lamp_p = top + Vector((0.05, 0.25, 0.0))
    steel = _mat("lamp steel", "#9AA0A6", rough=0.35, metal=0.9)
    K.cyl("lamp stand", (lamp_p.x, lamp_p.y, 0.6), 0.02, 1.2, steel, v=12)
    K.capsule("lamp arm", (lamp_p.x, lamp_p.y, 1.2), (top.x, top.y + 0.05, top.z + 0.47), 0.016, steel, seg=8)
    K.cyl("lamp hood", (top.x, top.y + 0.05, top.z + 0.42), 0.12, 0.1, _mat("lamp hood", "#2A2D31", rough=0.4, metal=0.5), v=24)
    coil = K.sph("lamp bulb", (top.x, top.y + 0.05, top.z + 0.34), 0.06, _mat("lamp coil", "#FF7A2A", rough=0.4, emit=0.0), scale=(1, 1, 0.7), seg=20, ring=12)
    em = coil.data.materials[0].node_tree.nodes.get("Principled BSDF")
    if em and "Emission Strength" in em.inputs:
        for t, v in ((0.0, 0.3), (0.22, 0.3), (0.34, 40.0), (1.0, 40.0)):
            em.inputs["Emission Strength"].default_value = v; em.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    dial_box = K.box("lamp control box", (hp.x + 0.04, hp.y + 0.08, (hp.z - 0.05) / 2), (0.14, 0.12, hp.z - 0.05), _mat("control box", "#3A3F45", rough=0.4), bev=0.01)
    dial = K.cyl("heat dial", (hp.x + 0.04, hp.y + 0.06, hp.z - 0.02), 0.04, 0.025, _mat("dial red", "#C8362E", rough=0.35), v=20)
    K.capsule("lamp cable", (hp.x + 0.04, hp.y + 0.14, 0.05), (lamp_p.x, lamp_p.y, 0.05), 0.008, _mat("cable", "#111111", rough=0.6), seg=6)
    s.press(dial, [0.2], side="R", depth=0.006, hover=0.03, lift=0.05)
    s.glow(top + Vector((0, 0.05, 0.3)), power=40.0, col=(1.0, 0.5, 0.2), keys=[(0.0, 0.0), (0.22, 0.0), (0.34, 1.0), (1.0, 1.0)], r=0.1, name="heat glow")
    # the ordinary mould: green, shrivels black; the crust: spreads along the log
    green = _mat("ordinary mould", "#8FB060", rough=0.7); dead = _mat("dead mould", "#1E1A14", rough=0.9)
    rnd2 = random.Random(8); molds = []
    ax = rt
    for k in range(10):
        p = top + ax * (0.04 + 0.025 * k) + Vector((0, rnd2.uniform(-0.04, 0.04), 0))
        m_ = K.sph(f"green mould {k}", tuple(p), 0.065, green, scale=(1, 1, 0.6), seg=12, ring=8); molds.append(m_)
        _key(m_, "scale", [(0.0, (1, 1, 0.6)), (0.32 + 0.01 * k, (1, 1, 0.6)), (0.5 + 0.01 * k, (0.3, 0.3, 0.08)), (0.62, (0.12, 0.12, 0.04)), (1.0, (0.12, 0.12, 0.04))], s)
    smoke = _mat("mould smoke", "#5A5650", rough=1.0)
    for k in range(8):                                    # the old mould cooks: wisps of smoke rise off it as it shrivels
        p0 = top + ax * (0.05 + 0.028 * k) + Vector((0, 0, 0.04)); t0 = 0.36 + 0.025 * k
        w = K.sph("mould smoke", tuple(p0), 0.03, smoke, seg=10, ring=6)
        _key(w, "scale", [(0.0, (0.001,) * 3), (t0, (0.001,) * 3), (t0 + 0.06, (1, 1, 1)), (t0 + 0.2, (1.8, 1.8, 1.8)), (t0 + 0.24, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
        s.move(w, [(t0, tuple(p0), None), (t0 + 0.24, tuple(p0 + Vector((0.02, 0, 0.45))), None)], ease=False, by="machine")
    _label("old label", "OLD FUNGUS", tuple(top + ax * 0.2 + Vector((0, 0.1, 0.2))), 0.026, LY)
    _label("swamp label", "SWAMP-TRAINED", tuple(top + ax * (-0.19) + Vector((0, 0.1, 0.2))), 0.026, LY)
    _label("hopkins label", "JOHNS HOPKINS", (hp.x + 0.04, hp.y + 0.015, hp.z - 0.2), 0.016, 0)
    pts = []; ts = []
    for k in range(24):
        f = k / 23; p = top + ax * (-0.29 + 0.29 * f) + Vector((0, random.Random(k).uniform(-0.05, 0.05), 0))
        pts.append(p); ts.append(0.0 if f < 0.15 else 0.34 + 0.3 * f)
    blobs = crust("crust on log", pts, ts, s, r=0.065, seed=7)
    # the thermometer by the log: its red column climbs past body heat as he turns the lamp up
    th = top + Vector((-0.3, 0.45, -top.z))
    K.box("thermometer board", (th.x, th.y, 0.75), (0.16, 0.03, 1.3), _mat("thermo board", "#F2EFE8", rough=0.6), bev=0.01)
    K.cyl("thermometer tube", (th.x, th.y - 0.02, 0.8), 0.022, 1.0, _mat("thermo glass", "#DDEBF2", rough=0.05), v=16)
    K.sph("thermometer bulb", (th.x, th.y - 0.02, 0.25), 0.045, _mat("thermo red", "#D2232A", rough=0.3, emit=1.0), seg=16, ring=10)
    col = _E("thermometer rise"); col.location = (th.x, th.y - 0.03, 0.28)
    K.cyl("thermometer column", (th.x, th.y - 0.045, 0.28 + 0.5), 0.016, 1.0, _mat("thermo red", "#D2232A", rough=0.3, emit=1.0), v=12, parent=col)
    col.location = (th.x, th.y - 0.03, 0.28)
    _key(col, "scale", [(0.0, (1, 1, 0.15)), (0.22, (1, 1, 0.15)), (0.5, (1, 1, 0.66)), (1.0, (1, 1, 0.7))], s)
    s._caused = getattr(s, "_caused", set()) | {col.name}
    K.box("body heat mark", (th.x, th.y - 0.025, 0.28 + 0.62), (0.1, 0.006, 0.012), _mat("mark ink", "#14161A", rough=0.6), bev=0.0)
    _label("body heat label", "37°C", (th.x + 0.13, th.y - 0.02, 0.28 + 0.62), 0.035, 0)
    s.touch = ("crust on:crust on", "crust on log:fallen log", "green mould:fallen log", "green mould:green mould", "green mould:crust on", "thermometer:thermometer", "log end:fallen log", "crust on log:log end", "mould smoke:", "old label:", "swamp label:", "hopkins label:", "body heat label:")
    s.act([(0.02, "look", dial), (0.05, "face", "determined"), (0.42, "turn", 50, 0.9), (0.38, "look", molds[3]), (0.55, "look", blobs[-1]), (0.56, "face", "surprised"), (0.84, "look", "lens"), (0.86, "face", "wry")])
    s.happens("in a hot mangrove swamp at sunset he turns a heat lamp up over a log as the thermometer climbs past 37°C body heat: the OLD FUNGUS shrivels and smokes, and the SWAMP-TRAINED fuzzy mould stays plump and spreads across the log", blobs + molds, 0.34, 0.8, moves=blobs + molds)
    return s.done()


# ======================================================================================================= shot 5
def face(name, head, r, sk, parent, glasses=False, look=(0, -1, 0)):
    """eyes, brows, nose and mouth on a round head at `head` (radius r) facing -y; glasses: round wire frames"""
    dark = _mat("eye dark", "#1A1512", rough=0.4); lip = _mat("lip", "#A85A50", rough=0.5)
    for sx in (-1, 1):
        K.sph(name + " eye", (head.x + sx * 0.36 * r, head.y - 0.9 * r, head.z + 0.1 * r), 0.11 * r, dark, seg=10, ring=8, parent=parent)
        K.box(name + " brow", (head.x + sx * 0.36 * r, head.y - 0.88 * r, head.z + 0.32 * r), (0.26 * r, 0.04 * r, 0.05 * r), dark, bev=0.002, parent=parent)
        if glasses:
            bpy.ops.mesh.primitive_torus_add(major_radius=0.2 * r, minor_radius=0.025 * r, location=(head.x + sx * 0.36 * r, head.y - 0.98 * r, head.z + 0.1 * r), rotation=(RAD(90), 0, 0))
            g = bpy.context.active_object; g.name = name + " glasses"; g.data.materials.append(_mat("glasses wire", "#6A6A70", rough=0.3, metal=1.0))
            K._link  # (already linked by the operator)
            g.parent = parent; g.matrix_parent_inverse = parent.matrix_world.inverted()
    K.sph(name + " nose", (head.x, head.y - 0.98 * r, head.z - 0.1 * r), 0.1 * r, sk, seg=10, ring=8, parent=parent)
    K.box(name + " mouth", (head.x, head.y - 0.93 * r, head.z - 0.4 * r), (0.3 * r, 0.04 * r, 0.05 * r), lip, bev=0.002, parent=parent)


def shot5():
    """a sunny nursing-home room: grandma is propped up in a hospital bed under a pink blanket, and on the near steel rail
    of her bed is a small fuzzy patch of the purple colony; a nurse in teal scrubs is spraying the rail with a cleaner
    and wiping. He walks in, sees the patch still there, looks at the nurse, and turns to us and asks (look 1: "there are
    no rails ... the cleaning works and the purple vanishes, which contradicts shot 3")"""
    s = D.Shot(globals(), "sunny_nursing_home_sunroom")
    s.room(floor="herringbone_parquet", wall="beige_wall_001", tint="#F3E6CC", w=(-1.5, 2.6), d=(-2.6, 2.4), h=2.1, window=(-0.6, 1.8), sky="day", sun_az=-140, lamp=120.0, trim="#D9C7A6", floor_tile=1.0)
    s.hero(u=0.26, height=0.38, face_v=0.55, cam_h=0.75, yaw=24)
    s.act([(0.02, "turn", 50, 0.6)])                              # he turns to her bed
    # the bed across the frame right beside him, its rail at his hand, her pillow at the far (right) end
    hp = s.hand_point("R", "out", 0.22); RZ = 0.72; sc = hp.z / RZ
    bed, ry = hospital_bed("resident bed", (0, 0, 0), RZ, yaw=0.0)
    bed.scale = (-sc, sc, sc); bed.location = (hp.x + 0.12, hp.y + 0.05 - ry * sc, 0.0)
    bpy.context.view_layer.update()
    rail_mid = bed.matrix_world @ Vector((0.0, ry, RZ))
    # grandma: propped up on the pillow end, under a pink blanket, white hair, a face and glasses
    sk = _mat("grandma skin", "#E8C2A6", rough=0.55)
    gm = _E("grandma"); gm.location = (0, 0, 0)
    hd = bed.matrix_world @ Vector((-0.72, 0.02, 0.98))
    K.box("grandma blanket", tuple(bed.matrix_world @ Vector((0.2, 0.0, 0.7))), (1.3 * sc, 0.8 * sc, 0.12 * sc), _mat("blanket pink", "#E39AB0", rough=0.9), bev=0.03, parent=gm)
    K.capsule("grandma body", tuple(bed.matrix_world @ Vector((-0.5, 0.02, 0.68))), tuple(bed.matrix_world @ Vector((-0.66, 0.02, 0.9))), 0.13 * sc / 0.62 * 0.62, _mat("nightgown", "#9FB8D8", rough=0.8), parent=gm)
    r = 0.1
    K.sph("grandma head", tuple(hd), r, sk, scale=(0.95, 1.0, 1.08), seg=24, ring=14, parent=gm)
    K.sph("grandma hair", tuple(hd + Vector((0, 0.012, 0.02))), r * 1.04, _mat("white hair", "#ECECEA", rough=0.8), scale=(0.98, 0.98, 0.9), seg=24, ring=14, parent=gm)
    face("grandma", hd, r, sk, gm, glasses=True)
    # the patch on the rail, on the stretch near us
    patch = Vector((hp.x + 0.03, rail_mid.y, rail_mid.z))
    pts = [patch + Vector((0.018 * k - 0.054, -0.004, 0.022 + 0.006 * (k % 2))) for k in range(7)]
    blobs = crust("crust on bed rail", pts, [0.0] * 7, s, r=0.034, seed=31, grow=0.01)
    # the nurse at the foot of the bed, spraying the rail and wiping it with a cloth
    nz = Vector((hp.x + 0.22, rail_mid.y + 0.9 * sc + 0.2, 0.0))
    scrubs = _mat("scrubs teal", "#2E8C8A", rough=0.8); nsk = _mat("nurse skin", "#8A5A40", rough=0.55)
    nurse = _E("nurse"); hN = 1.2
    for sx in (-1, 1): K.capsule("nurse leg", (nz.x + sx * 0.06, nz.y, 0.56 * hN / 1.55), (nz.x + sx * 0.06, nz.y, 0.05), 0.055, scrubs, parent=nurse)
    K.capsule("nurse torso", (nz.x, nz.y, 0.6 * hN / 1.55 * 1.0), (nz.x, nz.y, 1.0 * hN / 1.55), 0.14, scrubs, parent=nurse)
    nh = Vector((nz.x, nz.y, 1.18 * hN / 1.55)); K.sph("nurse head", tuple(nh), 0.09, nsk, scale=(0.92, 1.0, 1.08), seg=24, ring=14, parent=nurse)
    K.sph("nurse hair", tuple(nh + Vector((0, 0.015, 0.03))), 0.092, _mat("nurse hair", "#1E1410", rough=0.7), scale=(0.98, 0.98, 0.82), seg=24, ring=14, parent=nurse)
    face("nurse", nh, 0.09, nsk, nurse)
    sh_l = Vector((nz.x - 0.16, nz.y, 0.98 * hN / 1.55)); sh_r = Vector((nz.x + 0.16, nz.y, 0.98 * hN / 1.55))
    for sh_ in (sh_l, sh_r):                               # her arms at her sides, a clipboard held to her chest
        K.capsule("nurse arm", tuple(sh_), (sh_.x + (0.04 if sh_.x > nz.x else -0.04), nz.y - 0.03, 0.6 * hN / 1.55), 0.04, scrubs, parent=nurse)
    K.box("nurse clipboard", (nz.x, nz.y - 0.16, 0.82 * hN / 1.55), (0.18, 0.02, 0.24), _mat("clipboard brown", "#8A6A44", rough=0.6), bev=0.006, parent=nurse)
    # the window light, a plant, a side table, a framed picture
    s.model("potted_plant_01", at=tuple(s.at(1.15, 3.0)), scale=1.0)
    s.model("side_table_01", at=tuple(s.at(-0.2, 2.8)), scale=1.0)
    s.touch = ("crust on:crust on", "crust on bed rail:resident bed", "grandma:resident bed", "grandma:grandma", "nurse:nurse", "nurse:resident bed")
    # the right cleaner: a white BLEACH wipe; he wipes the patch off the rail and it is gone for good, a green tick pops
    wipe = _E("bleach wipe")
    K.box("bleach wipe cloth", (0, 0, 0.02), (0.11, 0.08, 0.035), _mat("wipe white", "#F4F6F4", rough=0.9), bev=0.01, parent=wipe)
    _label("bleach label", "BLEACH", (0, -0.042, 0.02), 0.016, 0, parent=wipe)
    p0 = patch + Vector((0.055, -0.01, 0.05)); p1 = patch + Vector((-0.06, -0.01, 0.05))
    wipe.location = p0
    pe = p0.lerp(p1, 0.3)
    s.handle(wipe, [(0.0, (0.4, 0.75, -0.12))] + [(0.02 * k, (0.4, 0.75, -0.12)) for k in range(1, 9)] + [(0.22, p0), (0.26, p0), (0.42, p1), (0.5, pe)] + [(0.5 + 0.025 * k, pe) for k in range(1, 21)], side="R", back=None, both=False, lead=0.8)
    xs = [bl.location.x for bl in blobs]
    _gone(blobs, [0.26 + 0.16 * (p0.x - x) / (p0.x - p1.x) for x in xs], s)
    green = _mat("tick green", "#2DBE5A", rough=0.4, emit=1.5); tk = _E("clean tick")
    K.box("tick short", (-0.035, 0, -0.01), (0.07, 0.015, 0.022), green, bev=0.005, parent=tk).rotation_euler = (0, RAD(45), 0)
    K.box("tick long", (0.04, 0, 0.025), (0.14, 0.015, 0.022), green, bev=0.005, parent=tk).rotation_euler = (0, RAD(-50), 0)
    tk.location = tuple(patch + Vector((0.0, -0.02, 0.2)))
    _key(tk, "scale", [(0.0, (0.001,) * 3), (0.46, (0.001,) * 3), (0.5, (1.3, 1.3, 1.3)), (0.53, (1, 1, 1)), (0.8, (1, 1, 1)), (0.84, (0.001,) * 3), (1.0, (0.001,) * 3)], s)
    s._caused = getattr(s, "_caused", set()) | {"tick short", "tick long"}
    s.touch = s.touch + ("bleach:crust", "bleach:resident bed", "bleach wipe:bleach", "tick:tick", "tick:resident bed", "nurse clipboard:nurse", "nurse:nurse")
    s.act([(0.02, "look", patch), (0.05, "face", "determined"), (0.44, "look", tk), (0.47, "face", "happy"), (0.56, "look", nh), (0.6, "face", "worried"),
           (0.78, "look", "lens"), (0.8, "face", "worried")])
    s.happens("in a sunny nursing-home room grandma lies in bed with a fuzzy mould patch on her bed rail; he wipes it with a BLEACH wipe, the rail comes up clean and a green tick pops; he looks at the nurse and turns to ask us", blobs + [wipe], 0.2, 0.6, moves=blobs)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
