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


def SPORE(): return bpy.data.materials.get("candida spore") or _mat("candida spore", "#EDE2F2", rough=0.7, emit=0.2)


def crust_mat():
    """a mould colony's surface: velvety purple with paler fuzz and a fine bumpy grain (look 1: "reads as soft lilac
    foam ... it has no spore, fuzz or colony surface")"""
    m = bpy.data.materials.get("candida colony")
    if m: return m
    m = _mat("candida colony", PURPLE, rough=0.9, emit=0.25); nt = m.node_tree; bs = nt.nodes.get("Principled BSDF")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 260.0; nz.inputs["Detail"].default_value = 8.0
    rmp = nt.nodes.new("ShaderNodeValToRGB"); rmp.color_ramp.elements[0].position = 0.45; rmp.color_ramp.elements[1].position = 0.7
    rmp.color_ramp.elements[0].color = (0.2, 0.05, 0.3, 1.0); rmp.color_ramp.elements[1].color = (0.62, 0.38, 0.72, 1.0)
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.9; bump.inputs["Distance"].default_value = 0.002
    nt.links.new(nz.outputs["Fac"], rmp.inputs["Fac"]); nt.links.new(rmp.outputs["Color"], bs.inputs["Base Color"])
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    if "Sheen Weight" in bs.inputs: bs.inputs["Sheen Weight"].default_value = 1.0; bs.inputs["Sheen Tint"].default_value = (0.95, 0.9, 1.0, 1.0)
    return m


def crust(name, pts, times, s, r=0.02, grow=0.05, seed=1, m=None):
    """a lumpy crust of blobs at pts, each arriving (growing from nothing) at its share of the shot in times"""
    rnd = random.Random(seed); m = m or crust_mat(); out = []
    for k, (p, t) in enumerate(zip(pts, times)):
        rr = r * rnd.uniform(0.7, 1.25)
        b = K.sph(f"{name} {k}", tuple(p), rr, m, scale=(1.0, 1.0, rnd.uniform(0.55, 0.8)), seg=12, ring=8)
        full = tuple(b.scale)
        for j in range(4):                                # pale spore heads standing out of the fuzz
            a = rnd.uniform(0, 2 * math.pi); q = Vector(p) + Vector((math.cos(a) * rr * 0.5, math.sin(a) * rr * 0.5, rr * full[2] * 0.85))
            K.sph(f"{name} {k} spore", tuple(q), rr * 0.16, SPORE(), seg=8, ring=6, parent=b)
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
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#B9CBC4", w=(-1.4, 2.6), d=(-2.6, 3.4), h=h, window=(0.2, 1.4), sky="night", sun_az=160, lamp=130.0, trim="#8FA39C", floor_tile=1.0)
    s.hero(u=0.32, height=0.4, face_v=0.5, cam_h=0.7, yaw=24)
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
    # the crust: from the far end of the rail toward the near end where his hand is
    n = 22; pts = []; ts = []
    for k in range(n):
        f = k / (n - 1); p = a.lerp(b, f * 0.97)
        pts.append(p + Vector((0, -0.005, 0.012))); ts.append(0.06 + 0.5 * f)
    blobs = crust("crust on rail", pts, ts, s, r=0.034, seed=3)
    for k in range(26):                                   # and over the mattress's near edge, the whole length
        f = k / 25; p = a.lerp(b, -0.15 + f * 1.05) + Vector((0.1 + 0.05 * math.sin(k * 1.7), 0, 0.17))
        blobs += crust(f"crust on sheet {k}", [p], [0.06 + 0.44 * f], s, r=0.055, seed=10 + k)
    near = a.lerp(b, (a.y - hp.y) / (a.y - b.y)) + Vector((0, 0, 0.06))
    # the medicine: he squeezes a dropper over the colony, and the drops bead and roll straight off it
    drop_at = a.lerp(b, 0.45) + Vector((0, -0.005, 0.05))           # the colony is there by the time he drips
    dr = _E("medicine dropper")
    K.cyl("dropper glass", (0, 0, 0.05), 0.014, 0.1, _mat("dropper glass", "#CFE6F0", rough=0.1), v=14, parent=dr)
    K.sph("dropper bulb", (0, 0, 0.12), 0.024, _mat("dropper bulb", "#D8322A", rough=0.5), scale=(1, 1, 1.3), seg=16, ring=10, parent=dr)
    tip_up = 0.0
    s.handle(dr, [(0.04, "out"), (0.12, (0.45, 0.75, 0.25)), (0.42, (0.45, 0.75, 0.25)), (0.52, (0.4, 0.75, 0.0)), (0.6, (0.4, 0.75, 0.0))], side="R", back=0.6, both=False, lead=0.6)
    s.sc.frame_set(D._F(s.T(0.2))); bpy.context.view_layer.update(); tip = dr.matrix_world.translation.copy()
    med = _mat("medicine drop", "#3FD0FF", rough=0.05, emit=1.5)
    for j, t in enumerate((0.2, 0.27, 0.34)):
        d_ = K.sph("medicine drop", tuple(tip), 0.012, med, seg=12, ring=8)
        hit = drop_at + Vector((0.03 * (j - 1), 0, 0.02)); off = hit + Vector((0.0, -0.12, -hit.z + 0.01))
        _key(d_, "scale", [(0.0, (0.001,) * 3), (t - 0.005, (0.001,) * 3), (t, (1, 1, 1)), (1.0, (1, 1, 1))], s)
        s.move(d_, [(t, tuple(tip), None), (t + 0.04, tuple(hit), None), (t + 0.1, tuple(off), None)], ease=False, by="machine")
    s.sc.frame_set(1)
    s.touch = ("crust on:crust on", "crust on rail:ward bed", "crust on sheet:ward bed", "medicine drop:", "medicine dropper:ward bed")
    s.glow(near + Vector((0, -0.05, 0.1)), power=2.0, col=(0.7, 0.4, 1.0), keys=[(0.0, 0.0), (0.3, 0.0), (0.5, 1.0), (1.0, 1.0)], r=0.06, name="crust glow")
    s.act([(0.02, "look", drop_at), (0.05, "face", "determined"), (0.38, "look", near), (0.4, "face", "alarmed"), (0.74, "turn", -5, 0.8), (0.8, "step", (0.0, -0.13), 1.0), (0.84, "look", "lens"), (0.86, "face", "worried")])
    s.happens("in a hospital ward at night he drips medicine from a dropper onto a fuzzy purple mould on the bed rail; the drops roll straight off and the mould keeps creeping along the rail toward his hand; he yanks the dropper back and backs away", blobs, 0.08, 0.6, moves=blobs)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a white lab at dusk, a city in the window: he presses the pump button on the bench and a row of glass columns,
    one a year from 2016 to 2025, fills with the purple culture one after another, the last towering over him"""
    s = D.Shot(globals(), "window_lab_culture_columns")
    s.room(floor="concrete_floor_02", wall="white_rough_plaster", tint="#F2F4F5", w=(-1.6, 3.4), d=(-2.6, 3.0), h=2.4, window=(-1.0, 0.6), sky="dusk", sun_az=-150, lamp=150.0, trim="#C9CED2", floor_tile=1.0)
    s.hero(u=0.25, height=0.4, face_v=0.56, cam_h=0.75, yaw=48)
    s.act([(0.78, "turn", 15, 1.0)])                      # at the end he turns from the columns to us
    hp = s.hand_point("R", "out", 0.0)
    # the pump's hand controller: a yellow pendant on a cable to the manifold, a big red button on its face
    pend = _E("pump pendant")
    K.box("pendant case", (0.0, 0, 0.06), (0.07, 0.05, 0.13), _mat("pendant yellow", "#E8B92E", rough=0.45), bev=0.012, parent=pend)
    btn = K.cyl("pump button", (0.0, -0.028, 0.09), 0.02, 0.012, _mat("button red", "#D2332B", rough=0.35, emit=0.0), rot=(math.radians(90), 0, 0), v=20, parent=pend)
    em = btn.data.materials[0].node_tree.nodes.get("Principled BSDF")
    if em and "Emission Strength" in em.inputs:
        ek = [(0.0, 0.0)]
        for k in range(10): t = 0.22 + 0.045 * k; ek += [(t - 0.012, 0.0), (t, 8.0), (t + 0.025, 0.0)]     # it flashes with every press
        for t, v in ek + [(1.0, 0.0)]:
            em.inputs["Emission Strength"].default_value = v; em.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    if em and "Emission Color" in em.inputs: em.inputs["Emission Color"].default_value = (1.0, 0.2, 0.1, 1.0)
    glass = _mat("column glass", "#DDEBF2", rough=0.05); glass.blend_method = 'BLEND'
    bs = glass.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Alpha"].default_value = 0.12
        if "Transmission Weight" in bs.inputs: bs.inputs["Transmission Weight"].default_value = 0.0
    culture = _mat("culture purple", PURPLE, rough=0.35, emit=1.2)
    heights = [0.03, 0.06, 0.1, 0.18, 0.3, 0.45, 0.72, 0.98, 1.3, 1.6]   # shares of the 2025 column (CDC counts, rounded to the eye)
    H = 1.5; fills = []; x0 = hp.x + 0.14
    for k, hh in enumerate(heights):
        x = x0 + 0.088 * k; y = hp.y + 0.6
        K.cyl("column glass", (x, y, 0.06 + H / 2), 0.04, H, glass, v=24)
        K.cyl("column base", (x, y, 0.03), 0.044, 0.06, _mat("column base", "#3A3F45", rough=0.4, metal=0.6), v=24)
        K.cyl("column cap", (x, y, 0.06 + H), 0.043, 0.03, _mat("column base", "#3A3F45", rough=0.4, metal=0.6), v=24)
        rise = _E(f"column rise {k}")
        K.cyl(f"column culture {k}", (0, 0, 0.5), 0.034, 1.0, culture, v=24, parent=rise)
        rise.location = (x, y, 0.06)
        t0 = 0.22 + 0.045 * k; t1 = t0 + 0.04
        _key(rise, "scale", [(0.0, (1, 1, 0.001)), (t0, (1, 1, 0.001)), (t1, (1, 1, H * hh / 1.6)), (1.0, (1, 1, H * hh / 1.6))], s)
        fills.append(rise)
        K.box("feed pipe", (x, y - 0.12, 0.05), (0.03, 0.16, 0.03), _mat("pipe grey", "#8A9096", rough=0.35, metal=0.8), bev=0.005)
    K.box("feed manifold", (x0 + 0.4, hp.y + 0.46, 0.05), (0.9, 0.04, 0.04), _mat("pipe grey", "#8A9096", rough=0.35, metal=0.8), bev=0.005)
    _label("label 2016", "2016", (x0 + 0.02, hp.y + 0.5, 0.2), 0.07, 0)
    _label("label 2025", "2025", (x0 + 0.77, hp.y + 0.5, 0.2), 0.07, 0)
    _label("wall title", "C. AURIS CASES", (x0 + 0.4, hp.y + 1.2, 1.85), 0.09, 0)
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
    keys = [(0.0, "out"), (0.16, (0.4, 0.7, 0.2))]     # he lifts it and clicks the button once a year, the hand dipping with each click
    for k in range(10):
        t = 0.22 + 0.045 * k; keys += [(t - 0.015, (0.4, 0.7, 0.2)), (t, (0.4, 0.7, 0.17))]
    keys += [(0.7, (0.4, 0.7, 0.2)), (0.76, "out")] + [(0.76 + 0.02 * k, "out") for k in range(1, 13)]
    s.handle(pend, keys, side="R", back=None, both=False, lead=0.6)
    s.act([(0.02, "look", pend), (0.05, "face", "determined"), (0.3, "look", fills[5]), (0.6, "look", fills[9]), (0.62, "face", "surprised"), (0.86, "look", "lens"), (0.88, "face", "worried")])
    s.touch = ("culture in jar:culture in jar", "culture in jar:culture jar", "culture jar:lab cart", "jar label:culture jar", "reagent bottle:lab shelf", "column:column", "feed pipe:column", "feed manifold:feed pipe", "label 2016:", "label 2025:")
    s.happens("in a white lab at dusk he clicks the pump button once a year and a row of glass columns, one a year from 2016 to 2025, fills with purple culture one after another, each taller than the last, the 2025 one towering over him", [x for r in fills for x in r.children], 0.2, 0.7, moves=[x for r in fills for x in r.children])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a bright ward by day, a calendar on the wall: the steel side rail of the bed beside him is crusted with the
    fuzzy purple colony; he scrubs it with a cleaning cloth and the rail comes up clean, and then, as the calendar
    flips from January to April to July, the colony grows right back where he wiped; he flings the cloth down (look 1:
    "the cleaner isn't seen failing ... 'for months' isn't shown ... go back to the ward rail")"""
    s = D.Shot(globals(), "bright_day_ward_calendar")
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#E8EEF0", w=(-1.3, 2.4), d=(-2.6, 1.8), h=2.0, window=(-1.0, 0.2), sky="day", sun_az=-150, lamp=170.0, trim="#AFC2C8", floor_tile=1.0)
    s.hero(u=0.3, height=0.42, face_v=0.55, cam_h=0.65, yaw=30)
    s.act([(0.01, "step", (0.075, -0.13), 0.8)])                 # he walks up to the bed
    hp = s.hand_point("R", "out", 0.22)
    q0 = hp + Vector((0, 0, -0.05)); q1 = hp.lerp(s.hand_point("R", "show", 0.22), 0.6) + Vector((0, 0, -0.05)); q1.z = q0.z
    dv = (q1 - q0).normalized()
    a = q1 - dv * 0.06 - Vector((0, 0, 0.095)); b = q0 - dv * 0.5 - Vector((0, 0, 0.095))      # the rail's run: out past his reach, away from him
    # the bed whose side rail that is: turned along the rail, its mattress on the far side of it, sized so the rail is at his hand
    c = (a + b) / 2; u = Vector((b.x - a.x, b.y - a.y, 0)).normalized(); n = Vector((-u.y, u.x, 0))
    yaw = math.atan2(u.y, u.x)
    if n.dot(Vector((c.x, c.y, 0))) < 0: yaw += math.pi; n = -n
    RZ = 0.72; sc = c.z / RZ
    bed, ry = hospital_bed("ward bed", (0, 0, 0), RZ, yaw=0.0, gap=0.12)
    bed.scale = (sc, sc, sc); bed.rotation_euler = (0, 0, yaw); bed.location = (c.x - n.x * ry * sc, c.y - n.y * ry * sc, 0.0)
    bpy.context.view_layer.update()
    # the bedside cabinet with the ward's cleaner on it, a chair, a drip stand
    cab = Vector((c.x - n.x * ry * sc, c.y - n.y * ry * sc, 0)) + Vector((u.x, u.y, 0)) * (1.25 * sc)
    K.box("bedside cabinet", (cab.x, cab.y, 0.25 * sc), (0.4 * sc, 0.4 * sc, 0.5 * sc), _mat("cabinet", "#DCE3E6", rough=0.5), bev=0.01)
    K.cyl("cleaner bottle", (cab.x, cab.y, 0.5 * sc + 0.09), 0.035, 0.18, _mat("cleaner blue", "#2F7FD0", rough=0.3), v=16)
    K.box("cleaner trigger", (cab.x, cab.y, 0.5 * sc + 0.2), (0.05, 0.03, 0.05), _mat("trigger white", "#F2F2F2", rough=0.4), bev=0.006)
    K.cyl("drip stand", (cab.x + 0.2, cab.y + 0.25, 0.8), 0.012, 1.6, _mat("bed steel", "#C3C8CC", rough=0.3, metal=1.0), v=10)
    K.box("drip bag", (cab.x + 0.2, cab.y + 0.22, 1.45), (0.1, 0.03, 0.16), _mat("drip bag", "#DDEBF0", rough=0.2), bev=0.02)
    # the wall calendar: January, then April, then July
    cal = Vector((hp.x + 0.75, 1.77, 1.2))
    K.box("calendar page", (cal.x, cal.y, cal.z), (0.42, 0.01, 0.5), _mat("calendar white", "#FAFAF7", rough=0.6), bev=0.004)
    K.box("calendar top", (cal.x, cal.y - 0.006, cal.z + 0.19), (0.42, 0.01, 0.12), _mat("calendar red", "#C8362E", rough=0.5), bev=0.004)
    ink = _mat("calendar ink", "#14161A", rough=0.6)
    for k in range(4):
        for j in range(5): K.box("calendar day", (cal.x - 0.15 + 0.075 * j, cal.y - 0.007, cal.z - 0.18 + 0.065 * k), (0.05, 0.004, 0.04), _mat("day grey", "#D4D6D8", rough=0.6), bev=0.0)
    months = []
    for m, (t0, t1) in zip(("JAN", "APR", "JUL"), ((0.0, 0.56), (0.56, 0.66), (0.66, 1.01))):
        o = K.text("calendar month", m, (cal.x, cal.y - 0.015, cal.z + 0.04), 0.13, (RAD(90), 0, 0), ink, extrude=0.003)
        for f in range(1, s.NF + 1, 1):
            t = (f - 1) / 30.0; vis = s.T(t0) <= t < s.T(t1)
            if f == 1 or (s.T(t0) <= t < s.T(t0) + 1 / 30.0) or (s.T(t1) <= t < s.T(t1) + 1 / 30.0):
                o.hide_render = not vis; o.keyframe_insert("hide_render", frame=f)
        months.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in months}
    # the colony on the rail, thick along the stretch he wipes
    nb = 18; pts = [a.lerp(b, 0.06 + 0.88 * k / (nb - 1)) + Vector((0, 0, 0.03)) for k in range(nb)]
    blobs = crust("crust on bed rail", pts, [0.0] * nb, s, r=0.034, seed=5, grow=0.01)
    cloth = _E("cleaning cloth")
    K.box("cloth", (0, 0, 0.025), (0.12, 0.08, 0.04), _mat("cloth blue", "#3A7BC8", rough=0.9), bev=0.01, parent=cloth)
    p0 = q0 + Vector((0, 0, -0.012)); p1 = q1 + Vector((0, 0, -0.012))
    t_a, t_b = 0.28, 0.5
    cloth.location = p0
    s.handle(cloth, [(0.22, p0), (t_a, p0), (t_b, p1), (0.56, p0.lerp(p1, 0.5)), (0.64, (0.4, 0.8, -0.3))] + [(0.64 + 0.02 * k, (0.4, 0.8, -0.3)) for k in range(1, 19)], side="R", back=None, both=False, lead=0.9)     # he picks it up off the rail, scrubs, and lowers it
    L = (b - a).length; fq0 = (q0 - a).dot((b - a).normalized()) / L; fq1 = (q1 - a).dot((b - a).normalized()) / L
    fk = [0.06 + 0.88 * k / (nb - 1) for k in range(nb)]
    under = [k for k in range(nb) if min(fq0, fq1) - 0.02 <= fk[k] <= max(fq0, fq1) + 0.02]        # the stretch his cloth covers
    wipe = [t_a + (t_b - t_a) * (fq0 - fk[k]) / (fq0 - fq1) for k in under]
    _gone([blobs[k] for k in under], wipe, s)
    _back([blobs[k] for k in under], [0.56 + 0.01 * j for j in range(len(under))], s, dur=0.1)       # back by April
    s.touch = ("cloth:crust on", "crust on:crust on", "crust on bed rail:ward bed", "cloth:ward bed", "calendar:calendar", "cleaner:bedside cabinet", "drip:drip")
    s.act([(0.02, "look", cloth), (0.05, "face", "determined"), (0.5, "look", cal), (0.52, "face", "surprised"), (0.6, "look", blobs[3]), (0.66, "face", "angry"), (0.86, "look", "lens"), (0.88, "face", "sad")])
    s.happens("in a bright hospital ward he scrubs a fuzzy purple fungus off a bed's steel rail with a cloth; the rail comes up clean, but as the wall calendar flips from January to April to July the fungus grows right back, and he backs away from it", blobs + [cloth], t_a, 0.8, moves=blobs)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """a hot mangrove swamp at sunset: on a fallen log beside him an ordinary green mould and the purple crust sit side
    by side under a heat lamp; he turns the lamp's dial up, the lamp glows orange, the green mould shrivels black and
    the purple crust spreads over the whole log"""
    s = D.Shot(globals(), "sunset_mangrove_heat_lamp"); s.sky("sunset", sun_az=-120)
    s.hero(u=0.24, height=0.4, face_v=0.57, cam_h=0.6, yaw=26)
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
    lg = K.cyl("fallen log", (hp.x + 0.5, hp.y - 0.1, log_z / 2 + 0.06), log_z / 2 + 0.06, 0.9, logbark, rot=(0, math.radians(90), math.radians(15)), v=20)
    for sgn in (-1, 1):                                 # the sawn ends show their rings
        e = Vector((hp.x + 0.5, hp.y - 0.1, log_z / 2 + 0.06)) + sgn * 0.451 * Vector((math.cos(math.radians(15)), math.sin(math.radians(15)), 0))
        K.cyl("log end", tuple(e), log_z / 2 + 0.055, 0.004, _mat("log rings", "#B08A5A", rough=0.8), rot=(0, math.radians(90), math.radians(15)), v=20)
    top = Vector((hp.x + 0.5, hp.y - 0.1, log_z + 0.12))
    lamp_p = top + Vector((0.05, 0.25, 0.0))
    steel = _mat("lamp steel", "#9AA0A6", rough=0.35, metal=0.9)
    K.cyl("lamp stand", (lamp_p.x, lamp_p.y, 0.6), 0.02, 1.2, steel, v=12)
    K.capsule("lamp arm", (lamp_p.x, lamp_p.y, 1.2), (top.x, top.y + 0.05, top.z + 0.47), 0.016, steel, seg=8)
    K.cyl("lamp hood", (top.x, top.y + 0.05, top.z + 0.42), 0.12, 0.1, _mat("lamp hood", "#2A2D31", rough=0.4, metal=0.5), v=24)
    coil = K.cyl("lamp coil", (top.x, top.y + 0.05, top.z + 0.365), 0.09, 0.012, _mat("lamp coil", "#FF7A2A", rough=0.4, emit=0.0), v=24)
    em = coil.data.materials[0].node_tree.nodes.get("Principled BSDF")
    if em and "Emission Strength" in em.inputs:
        for t, v in ((0.0, 0.5), (0.22, 0.5), (0.34, 25.0), (1.0, 25.0)):
            em.inputs["Emission Strength"].default_value = v; em.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    dial_box = K.box("lamp control box", (hp.x + 0.04, hp.y + 0.08, (hp.z - 0.05) / 2), (0.14, 0.12, hp.z - 0.05), _mat("control box", "#3A3F45", rough=0.4), bev=0.01)
    dial = K.cyl("heat dial", (hp.x + 0.04, hp.y + 0.06, hp.z - 0.02), 0.04, 0.025, _mat("dial red", "#C8362E", rough=0.35), v=20)
    K.capsule("lamp cable", (hp.x + 0.04, hp.y + 0.14, 0.05), (lamp_p.x, lamp_p.y, 0.05), 0.008, _mat("cable", "#111111", rough=0.6), seg=6)
    s.press(dial, [0.2], side="R", depth=0.006, hover=0.03, lift=0.05)
    s.glow(top + Vector((0, 0.05, 0.3)), power=40.0, col=(1.0, 0.5, 0.2), keys=[(0.0, 0.0), (0.22, 0.0), (0.34, 1.0), (1.0, 1.0)], r=0.1, name="heat glow")
    # the ordinary mould: green, shrivels black; the crust: spreads along the log
    green = _mat("ordinary mould", "#6FA040", rough=0.6); dead = _mat("dead mould", "#1E1A14", rough=0.9)
    rnd2 = random.Random(8); molds = []
    ax = Vector((math.cos(math.radians(15)), math.sin(math.radians(15)), 0))
    for k in range(10):
        p = top + ax * (0.04 + 0.03 * k) + Vector((0, rnd2.uniform(-0.04, 0.04), 0))
        m_ = K.sph(f"green mould {k}", tuple(p), 0.065, green, scale=(1, 1, 0.6), seg=12, ring=8); molds.append(m_)
        _key(m_, "scale", [(0.0, (1, 1, 0.6)), (0.32 + 0.01 * k, (1, 1, 0.6)), (0.5 + 0.01 * k, (0.35, 0.35, 0.15))], s)
    for m_ in molds: m_.data.materials.append(dead)
    pts = []; ts = []
    for k in range(24):
        f = k / 23; p = top + ax * (-0.36 + 0.36 * f) + Vector((0, random.Random(k).uniform(-0.05, 0.05), 0))
        pts.append(p); ts.append(0.0 if f < 0.15 else 0.34 + 0.3 * f)
    blobs = crust("crust on log", pts, ts, s, r=0.065, seed=7)
    # the thermometer by the log: its red column climbs past body heat as he turns the lamp up
    th = top + Vector((-0.3, 0.45, -top.z))
    K.box("thermometer board", (th.x, th.y, 0.75), (0.16, 0.03, 1.3), _mat("thermo board", "#F2EFE8", rough=0.6), bev=0.01)
    K.cyl("thermometer tube", (th.x, th.y - 0.02, 0.8), 0.022, 1.0, _mat("thermo glass", "#DDEBF2", rough=0.05), v=16)
    K.sph("thermometer bulb", (th.x, th.y - 0.02, 0.25), 0.045, _mat("thermo red", "#D2232A", rough=0.3, emit=1.0), seg=16, ring=10)
    col = _E("thermometer rise"); col.location = (th.x, th.y - 0.03, 0.28)
    K.cyl("thermometer column", (th.x, th.y - 0.03, 0.28 + 0.5), 0.014, 1.0, _mat("thermo red", "#D2232A", rough=0.3, emit=1.0), v=12, parent=col)
    col.location = (th.x, th.y - 0.03, 0.28)
    _key(col, "scale", [(0.0, (1, 1, 0.35)), (0.22, (1, 1, 0.35)), (0.5, (1, 1, 0.82)), (1.0, (1, 1, 0.84))], s)
    s._caused = getattr(s, "_caused", set()) | {col.name}
    K.box("body heat mark", (th.x, th.y - 0.025, 0.28 + 0.62), (0.1, 0.006, 0.012), _mat("mark ink", "#14161A", rough=0.6), bev=0.0)
    _label("body heat label", "37°C", (th.x + 0.17, th.y - 0.02, 0.28 + 0.62), 0.05, 0)
    s.touch = ("crust on:crust on", "crust on log:fallen log", "green mould:fallen log", "green mould:green mould", "green mould:crust on", "thermometer:thermometer", "log end:fallen log", "crust on log:log end")
    s.act([(0.02, "look", dial), (0.05, "face", "determined"), (0.42, "turn", 50, 0.9), (0.38, "look", molds[3]), (0.55, "look", blobs[-1]), (0.56, "face", "surprised"), (0.84, "look", "lens"), (0.86, "face", "wry")])
    s.happens("in a hot mangrove swamp at sunset he turns a heat lamp up over a log: the ordinary green mould shrivels and dies, and the purple fungus spreads across the whole log", blobs + molds, 0.34, 0.8, moves=blobs + molds)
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
    # the bed across the frame right beside him, its rail at his hand, her pillow at the far (right) end
    hp = s.hand_point("R", "out", 0.2); RZ = 0.72; sc = hp.z / RZ
    bed, ry = hospital_bed("resident bed", (0, 0, 0), RZ, yaw=0.0)
    bed.scale = (-sc, sc, sc); bed.location = (hp.x + 0.35, hp.y + 0.05 - ry * sc, 0.0)
    bpy.context.view_layer.update()
    rail_mid = bed.matrix_world @ Vector((0.0, ry, RZ))
    # grandma: propped up on the pillow end, under a pink blanket, white hair, a face and glasses
    sk = _mat("grandma skin", "#E8C2A6", rough=0.55)
    gm = _E("grandma"); gm.location = (0, 0, 0)
    hd = bed.matrix_world @ Vector((-0.72, 0.02, 0.98))
    K.box("grandma blanket", tuple(bed.matrix_world @ Vector((0.2, 0.0, 0.7))), (1.3 * sc, 0.8 * sc, 0.12 * sc), _mat("blanket pink", "#E39AB0", rough=0.9), bev=0.03, parent=gm)
    K.capsule("grandma body", tuple(bed.matrix_world @ Vector((-0.5, 0.02, 0.68))), tuple(bed.matrix_world @ Vector((-0.66, 0.02, 0.9))), 0.13 * sc / 0.62 * 0.62, _mat("nightgown", "#9FB8D8", rough=0.8), parent=gm)
    r = 0.075
    K.sph("grandma head", tuple(hd), r, sk, scale=(0.95, 1.0, 1.08), seg=24, ring=14, parent=gm)
    K.sph("grandma hair", tuple(hd + Vector((0, 0.012, 0.02))), r * 1.04, _mat("white hair", "#ECECEA", rough=0.8), scale=(0.98, 0.98, 0.9), seg=24, ring=14, parent=gm)
    face("grandma", hd, r, sk, gm, glasses=True)
    # the patch on the rail, on the stretch near us
    patch = Vector((hp.x + 0.04, rail_mid.y, rail_mid.z))
    pts = [patch + Vector((0.022 * k - 0.055, -0.004, 0.014 + 0.004 * (k % 2))) for k in range(6)]
    blobs = crust("crust on bed rail", pts, [0.0] * 6, s, r=0.022, seed=31, grow=0.01)
    # the nurse at the foot of the bed, spraying the rail and wiping it with a cloth
    nz = Vector((hp.x + 0.2, rail_mid.y + 0.9 * sc + 0.2, 0.0))
    scrubs = _mat("scrubs teal", "#2E8C8A", rough=0.8); nsk = _mat("nurse skin", "#8A5A40", rough=0.55)
    nurse = _E("nurse"); hN = 1.2
    for sx in (-1, 1): K.capsule("nurse leg", (nz.x + sx * 0.06, nz.y, 0.56 * hN / 1.55), (nz.x + sx * 0.06, nz.y, 0.05), 0.055, scrubs, parent=nurse)
    K.capsule("nurse torso", (nz.x, nz.y, 0.6 * hN / 1.55 * 1.0), (nz.x, nz.y, 1.0 * hN / 1.55), 0.14, scrubs, parent=nurse)
    nh = Vector((nz.x, nz.y, 1.18 * hN / 1.55)); K.sph("nurse head", tuple(nh), 0.09, nsk, scale=(0.92, 1.0, 1.08), seg=24, ring=14, parent=nurse)
    K.sph("nurse hair", tuple(nh + Vector((0, 0.015, 0.03))), 0.092, _mat("nurse hair", "#1E1410", rough=0.7), scale=(0.98, 0.98, 0.82), seg=24, ring=14, parent=nurse)
    face("nurse", nh, 0.09, nsk, nurse)
    sh_l = Vector((nz.x - 0.16, nz.y, 0.98 * hN / 1.55)); sh_r = Vector((nz.x + 0.16, nz.y, 0.98 * hN / 1.55))
    K.capsule("nurse arm", tuple(sh_r), (nz.x + 0.2, nz.y, 0.6 * hN / 1.55), 0.04, scrubs, parent=nurse)
    tgt = Vector((hp.x + 0.25, rail_mid.y + 0.35 * sc, rail_mid.z + 0.25))
    hand_n = sh_l.lerp(tgt, 0.6)
    K.capsule("nurse arm", tuple(sh_l), tuple(hand_n), 0.04, scrubs, parent=nurse)
    K.sph("nurse hand", tuple(hand_n), 0.035, nsk, parent=nurse)
    bt = Vector((hand_n.x, hand_n.y, hand_n.z + 0.04))
    K.cyl("nurse spray bottle", tuple(bt), 0.03, 0.14, _mat("cleaner blue", "#2F7FD0", rough=0.3), v=16, parent=nurse)
    K.box("nurse spray trigger", tuple(bt + Vector((0, 0, 0.09))), (0.04, 0.05, 0.04), _mat("trigger white", "#F2F2F2", rough=0.4), bev=0.005, parent=nurse)
    nurse.rotation_euler = (0, 0, 0)
    mist = _mat("cleaner mist", "#E8F4FF", rough=0.2, emit=0.6)
    for k, t in enumerate((0.3, 0.42, 0.54)):
        s.debris(bt + Vector((-0.03, -0.02, 0.09)), 14, t, mist, speed=0.6, size=(0.004, 0.009), seed=60 + k, spread=0.4, up=0.2, ground_z=rail_mid.z - 0.02)
    # the window light, a plant, a side table, a framed picture
    s.model("potted_plant_01", at=tuple(s.at(1.15, 3.0)), scale=1.0)
    s.model("side_table_01", at=tuple(s.at(-0.2, 2.8)), scale=1.0)
    s.touch = ("crust on:crust on", "crust on bed rail:resident bed", "grandma:resident bed", "grandma:grandma", "nurse:nurse", "nurse:resident bed")
    above = patch + Vector((0.0, -0.02, 0.05))
    s.data.reach("R", lambda t: above, s.T(0.1), s.T(0.42), back=0.5)            # he points right at the patch still on the rail
    s.act([(0.02, "look", patch), (0.05, "face", "worried"), (0.3, "face", "alarmed"), (0.48, "look", nh), (0.52, "shrug"),
           (0.66, "turn", 0, 0.8), (0.78, "step", (0.0, -0.13), 1.0), (0.8, "look", "lens"), (0.82, "face", "worried"), (0.84, "talk", 1.2)])
    s.happens("in a sunny nursing-home room a nurse sprays and wipes the steel rail of grandma's bed, but a fuzzy purple patch of the fungus is still on it; he walks in, sees it, shrugs at the nurse and turns to ask us", blobs + [bed], 0.06, 0.8, moves=blobs)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
