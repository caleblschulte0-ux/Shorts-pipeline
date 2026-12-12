"""a flesh-eating fly is crawling back toward Texas (New World screwworm: wiped out of the US by sterile flies dropped
from planes; the sterile-fly barrier at Panama was breached and the fly spread north through Central America and
Mexico; in August 2025 the CDC confirmed a travel-linked human case in Maryland; the USDA is building a sterile fly
facility in Texas). Five built places, one lens each: in a Texas cattle pen at dusk a cloud of metallic blue flies
boils off a calf as Data sprays its wound; under a clinic lamp in Maryland he lifts a maggot out of a traveller's
ankle with tweezers; in the open door of a 1960s cargo plane over Texas he shoves out boxes that burst into clouds of
sterile flies; in the Panama jungle the great net wall he is patching tears open and the swarm pours through; in a
Texas fly factory he hauls the lever and a hatch in the roof lets a river of sterile flies out into the sky."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX
import fx_vehicles as FXV
import fx_animals as FA

RAD = math.radians
def _P(o, parent):
    """parent o to `parent` keeping its coordinates LOCAL to it (scene_kit takes absolute positions)"""
    o.parent = parent; o.matrix_parent_inverse.identity(); return o


class _Local:
    """scene_kit's builders, but a part given parent= is placed in the parent's own coordinates"""
    def __getattr__(self, n):
        f = getattr(K, n)
        def g(*a, parent=None, **kw):
            o = f(*a, **kw)
            return _P(o, parent) if parent is not None else o
        return g


LK = _Local()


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


def _lin_keys(o, path, fn, s, step=1):
    """o.path = fn(t) keyed on every `step`th frame of the shot"""
    for f in range(1, s.NF + 1, step):
        setattr(o, path, fn((f - 1) / D.FPS)); o.keyframe_insert(path, frame=f)
    for fc in (o.animation_data.action.fcurves if o.animation_data and o.animation_data.action and hasattr(o.animation_data.action, "fcurves") else []):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def caused(s, *objs):
    s._caused = getattr(s, "_caused", set()) | {o.name for o in objs}

def person(name, shirt, pants="#3A4458", skin="#8A5A3E", hair="#1A1410", h=1.2):
    """a standing person, every part a direct child of the root at the feet, front -Y"""
    root = _E(name); k = h / 1.2
    sk = _mat(f"skin {skin}", skin, rough=0.55); sh = _mat(f"shirt {shirt}", shirt, rough=0.8)
    tr = _mat(f"trousers {pants}", pants, rough=0.8); hr = _mat(f"hair {hair}", hair, rough=0.7)
    shoe = _mat("shoe dark", "#2A2624", rough=0.6)
    for sx in (-1, 1):
        LK.box(name + " shoe", (sx * 0.06 * k, -0.03 * k, 0.03 * k), (0.08 * k, 0.15 * k, 0.06 * k), shoe, bev=0.02 * k, parent=root)
        LK.capsule(name + " leg", (sx * 0.06 * k, 0, 0.08 * k), (sx * 0.06 * k, 0, 0.5 * k), 0.05 * k, tr, parent=root, seg=12)
    LK.capsule(name + " torso", (0, 0, 0.56 * k), (0, 0, 0.84 * k), 0.13 * k, sh, parent=root, seg=16)
    LK.cyl(name + " neck", (0, 0, 0.93 * k), 0.035 * k, 0.08 * k, sk, parent=root, v=12)
    LK.sph(name + " head", (0, 0, 1.04 * k), 0.095 * k, sk, scale=(0.92, 1.0, 1.1), parent=root, seg=22, ring=12)
    LK.sph(name + " hair", (0, 0.02 * k, 1.09 * k), 0.094 * k, hr, scale=(0.96, 1.0, 0.72), parent=root, seg=22, ring=12)
    eye = _mat("eye dark", "#1A1512", rough=0.3)
    for sx in (-1, 1):
        LK.sph(name + " eye", (sx * 0.03 * k, -0.085 * k, 1.06 * k), 0.011 * k, eye, parent=root, seg=10, ring=8)
        LK.capsule(name + " upper arm", (sx * 0.16 * k, 0, 0.82 * k), (sx * 0.18 * k, 0, 0.62 * k), 0.038 * k, sh, parent=root, seg=10)
        LK.capsule(name + " forearm", (sx * 0.18 * k, 0, 0.62 * k), (sx * 0.18 * k, -0.08 * k, 0.48 * k), 0.032 * k, sk, parent=root, seg=10)
    return root


# ======================================================================================================= shot 1


# ======================================================================================================= the jellyfish
def ease(u): u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


def frame(s, world=False):
    """local ground coordinates: x across the lens, y away from it, Data at the origin (world=True: the world's own
    axes, for a built room, whose walls stand on them)"""
    rt, fh, yc = basis(s)
    if world: rt, fh, yc = Vector((1, 0, 0)), Vector((0, 1, 0)), 0.0
    def W(x, y, z=0.0): return rt * x + fh * y + Vector((0, 0, z))
    def ob(name, x, y, z, sx, sy, sz, m, bev=0.01):
        o = K.box(name, tuple(W(x, y, z)), (sx, sy, sz), m, bev=bev); o.rotation_euler = (0, 0, yc); return o
    return W, ob, yc


def facing(fh_vec):
    """the yaw that turns a person() (front -Y) to look along fh_vec"""
    return math.atan2(fh_vec.x, -fh_vec.y)


def worker(name, loc, yaw, vest="#E8781E", helmet="#F2F2EE", h=1.2):
    """a plant engineer: a person() in a hi-vis vest with a reflective band and a hard hat"""
    p = person(name, "#2E3A4A", pants="#2A3038", skin="#C89A7A", hair="#3A2A1E", h=h); k = h / 1.2
    vm = _mat(f"vest {vest}", vest, rough=0.6); band = _mat("vest reflective band", "#DADCD6", rough=0.3, metal=0.3)
    LK.capsule(name + " vest", (0, 0, 0.6 * k), (0, 0, 0.8 * k), 0.14 * k, vm, parent=p, seg=16)
    LK.cyl(name + " vest band", (0, 0, 0.66 * k), 0.142 * k, 0.03 * k, band, v=20, parent=p)
    hm = _mat(f"hard hat {helmet}", helmet, rough=0.3)
    LK.sph(name + " hard hat", (0, 0.0, 1.1 * k), 0.105 * k, hm, scale=(1.0, 1.05, 0.7), parent=p, seg=20, ring=10)
    LK.cyl(name + " hard hat brim", (0, -0.02 * k, 1.07 * k), 0.12 * k, 0.012 * k, hm, v=20, parent=p)
    p.location = tuple(loc); p.rotation_euler = (0, 0, yaw)
    return p


def concrete(name="quay concrete", tint="#A8A49C", scale=2.0):
    return FX.ph_mat("concrete_floor_02", scale=scale, tint=tint, name=name, bump=1.0)


def wallcrete(name="wall concrete", tint="#9A968E"):
    return FX.ph_mat("concrete_wall_008", scale=2.5, tint=tint, name=name, bump=1.0)


def steel(name="grate steel", col="#59616A"):
    return _mat(name, col, rough=0.38, metal=0.85)


def emissive(name, col, strength):
    m = bpy.data.materials.get(name)
    if m: return m
    m = K.mat(name, col, rough=0.4); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*K.lin(col), 1); b.inputs["Emission Strength"].default_value = strength
    return m


def dim(s, m, keys, full):
    """a lit material's glow, keyed: keys [(t, 0..1)] shares of the shot"""
    b = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for t, v in keys: b.default_value = full * v; b.keyframe_insert("default_value", frame=D._F(s.T(t)))








def _alpha(m, a):
    m.blend_method = 'BLEND'
    b = m.node_tree.nodes.get("Principled BSDF")
    if b: b.inputs["Alpha"].default_value = a
    return m


def pivot_grip(s, piv, loc_g, t0, t1, n=None):
    """his hand rides a point fixed on a turning part, keyed on every frame"""
    gk = []; n = n or max(8, int((t1 - t0) * s.NF))
    for j in range(n + 1):
        t = t0 + (t1 - t0) * j / n; s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        gk.append((t, piv.matrix_world @ loc_g))
    return gk


FLY_BLUE = "#1E7A86"                   # the one metallic blue-green of the screwworm fly, in every shot


def fly(name, sz=0.03):
    """a screwworm fly: a metallic blue-green body with dark stripes, big orange-red eyes, two glassy wings. sz is
    its body length; built round its own origin, nose along +X"""
    root = _E(name)
    bm = bpy.data.materials.get("screwworm body") or _mat("screwworm body", FLY_BLUE, rough=0.25, metal=0.85)
    em = bpy.data.materials.get("screwworm eye") or _mat("screwworm eye", "#D2401E", rough=0.3)
    wm = bpy.data.materials.get("screwworm wing") or _alpha(_mat("screwworm wing", "#D8E2EA", rough=0.1), 0.4)
    LK.sph(name + " thorax", (0, 0, 0), 0.3 * sz, bm, scale=(1.0, 0.9, 0.9), seg=10, ring=6, parent=root)
    LK.sph(name + " abdomen", (-0.42 * sz, 0, -0.02 * sz), 0.32 * sz, bm, scale=(1.2, 0.95, 0.85), seg=10, ring=6, parent=root)
    for sy in (-1, 1):
        LK.sph(name + " eye", (0.34 * sz, sy * 0.13 * sz, 0.04 * sz), 0.14 * sz, em, seg=8, ring=6, parent=root)
        w = LK.sph(name + " wing", (-0.3 * sz, sy * 0.38 * sz, 0.18 * sz), 0.32 * sz, wm, scale=(1.4, 0.6, 0.06), seg=8, ring=5, parent=root)
        w.rotation_euler = (sy * 0.3, 0, sy * 0.35)
    return root


def swarm(s, name, n, path, rad, t0, seed=0, sz=0.03, spread_from=None, t_in=0.12, wob=1.0):
    """a cloud of n flies that comes in at t0 and rides `path(t)` (a world point at shot share t), each on its own
    restless orbit inside a ball `rad` wide; spread_from: where they burst out of, filling the ball over t_in"""
    rnd = random.Random(seed); out = []
    for k in range(n):
        f_ = fly(f"{name} fly {k}", sz * rnd.uniform(0.85, 1.2)); out.append(f_)
        ph = [rnd.uniform(0, 6.28) for _ in range(3)]; rr = rad * rnd.random() ** 0.5; sp = rnd.uniform(1.5, 3.2)
        dirn = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.6, 1))).normalized()
        ta = t0 + rnd.uniform(0.0, 0.04)
        for f in range(1, s.NF + 1, 2):
            t = (f - 1) / s.NF; x = (f - 1) / D.FPS
            o = Vector((math.sin(sp * x + ph[0]), math.sin(sp * 1.3 * x + ph[1]), 0.6 * math.sin(sp * 0.8 * x + ph[2]))) * rr * wob + dirn * rr * 0.4
            p = path(t) + o
            if spread_from is not None:
                u = ease((t - ta) / t_in); p = Vector(spread_from).lerp(p, u)
            f_.location = tuple(p); f_.rotation_euler = (0, 0, sp * x + ph[0]); f_.keyframe_insert("location", frame=f); f_.keyframe_insert("rotation_euler", frame=f)
        s.appear(f_, ta)
    caused(s, *out)
    return out


# ======================================================================================================= shot 1
def shot1():
    """FEELING: dread (score: dread). TECHNIQUE: held still and low, the swarm doing the moving; the herd behind for what is at stake. Dusk in
    a south Texas cattle pen, the herd behind the rails, brush and a windmill beyond the rails: a calf stands with a raw wound on
    its flank, and a cloud of metallic blue flies boils up off it; Data sprays the wound from a pump bottle and the
    flies burst away from the spray, circle, and come right back"""
    s = D.Shot(globals(), "texas_cattle_pen_fly_cloud")
    s.sky("sunset", sun_az=-150)
    s.hero(u=0.26, height=0.3, face_v=0.34, cam_h=0.6, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("mud", area=(-40, 40, -6, 80), relief=0.06, tint="#A88A6A", step=0.4)
    rail = _mat("corral rail", "#7A6248", rough=0.85)
    for k in range(9):                                       # the corral: posts and three rails, round the back and sides
        q = W(-3.0 + 1.1 * k, 3.4, 0); K.cyl(f"corral post {k}", (q.x, q.y, 0.55), 0.05, 1.1, rail, v=8)
    for z in (0.35, 0.65, 0.95): ob(f"corral rail {z}", 1.4, 3.4, z, 9.0, 0.05, 0.1, rail, bev=0.01)
    for sx in (-3.0, 5.8):
        for k in range(4):
            q = W(sx, 0.2 + 1.05 * k, 0); K.cyl(f"corral side post {sx} {k}", (q.x, q.y, 0.55), 0.05, 1.1, rail, v=8)
        for z in (0.35, 0.65, 0.95): ob(f"corral side rail {sx} {z}", sx, 1.8, z, 0.05, 3.2, 0.1, rail, bev=0.01)
    ob("water trough", -1.8, 2.6, 0.18, 1.2, 0.4, 0.36, steel("trough steel", "#8A9094"), bev=0.03)
    ob("water trough water", -1.8, 2.6, 0.33, 1.12, 0.32, 0.01, _mat("trough water", "#3A4A48", rough=0.05), bev=0.0)
    for k in range(6):                                       # hay on the ground, a feed bunk
        ob(f"hay bale {k}", -2.4 + 0.9 * k if k < 3 else 4.0, 4.4 + 0.0 * k if k < 3 else 0.6 + 0.6 * (k - 3), 0.2, 0.8, 0.45, 0.4, _mat("hay gold", "#C8A85A", rough=0.95), bev=0.04)
    # the brush land past the pen: real scanned scrub and low trees, thick to the horizon
    s.grove(["searsia_lucida", "wild_rooibos_bush", "island_tree_01", "shrub_04"], 34, u=(-0.5, 1.5), depth=(7.0, 40.0), scale=(1.4, 2.6), clear=5.0, seed=4, name="mesquite brush")
    s.grove(["grass_medium_02", "grass_bermuda_01"], 30, u=(-0.3, 1.3), depth=(0.8, 3.2), scale=(1.0, 1.6), clear=0.9, seed=5, name="pen grass")
    # the herd behind the rails, heads down at the hay: the size of what is at stake
    for k, (u, dep, br) in enumerate(((0.5, 6.0, "hereford"), (0.75, 6.8, "angus"), (0.32, 7.2, "hereford"), (0.95, 7.6, "brahman"), (0.62, 8.4, "angus"), (0.85, 9.2, "hereford"), (0.42, 9.6, "brahman"), (1.1, 10.4, "angus"))):
        FA.cow(f"herd cow {k}", tuple(s.at(u, dep)), yaw=yc + RAD(60 + 47 * k), size=0.95 + 0.05 * (k % 3), breed=br)
    K.cyl("windmill tower", tuple(W(-6, 14, 3.5)), 0.08, 7.0, steel("windmill steel", "#7A7E80"), v=6)
    wm_ = _E("windmill wheel", loc=tuple(W(-6, 13.8, 7.1)))
    for j in range(12):
        o = LK.box(f"windmill blade {j}", (0, 0, 0), (0.08, 0.02, 0.9), steel("windmill steel", "#7A7E80"), bev=0.0, parent=wm_)
        a = 2 * math.pi * j / 12; o.location = (0.45 * math.sin(a), 0, 0.45 * math.cos(a)); o.rotation_euler = (0, a, 0)
    _lin_keys(wm_, "rotation_euler", lambda t: Euler((0, 2.0 * t, yc)), s, step=2); caused(s, wm_)
    FX.house("ranch house", loc=tuple(W(12, 20, 0)), yaw=yc, seed=51, storeys=1, lit=(0,))
    # THE CALF and its wound, and the cloud of flies on it
    cvd = FA.cow("calf", tuple(W(0.95, 1.35, 0)), yaw=yc + RAD(80), size=0.5, breed="hereford"); cv = cvd["root"]
    fl = min((cvd["flank"](sd) for sd in (-1, 1)), key=lambda q: (q - s.C).length)
    wd = fl + (fl - cvd["at"]("barrel")).normalized() * 0.01
    K.sph("calf wound", tuple(wd), 0.07, _mat("wound red", "#8A1A16", rough=0.35, emit=0.2), scale=(1.0, 0.4, 0.8), seg=12, ring=8)
    TS = 0.4
    def around(t):                                           # they hug the wound, burst away from the spray, circle back
        k = 0.0 if t < TS else (math.sin(math.pi * min(1.0, (t - TS) / 0.35)))
        return wd + Vector((0, 0, 0.12)) + (rt * 0.5 + Vector((0, 0, 0.6))) * k
    flies = swarm(s, "pen", 70, around, 0.3, 0.0, seed=3, sz=0.035)
    # HIS SPRAY: a pump bottle at the wound; a mist bursts out of its nozzle and the cloud lifts off
    sp = _E("spray bottle")
    LK.cyl("spray bottle body", (0, 0, -0.07), 0.035, 0.14, _mat("bottle white", "#F2F0EA", rough=0.4), v=14, parent=sp)
    LK.box("spray bottle label", (0, -0.036, -0.07), (0.05, 0.004, 0.07), _mat("bottle label green", "#2E8A4A", rough=0.5), bev=0.0, parent=sp)
    LK.box("spray bottle head", (0.02, 0, 0.02), (0.07, 0.03, 0.04), _mat("bottle head blue", "#2A5A9A", rough=0.4), bev=0.005, parent=sp)
    s.act([(0.0, "step", (0.06, -0.12), 0.7)])
    s.handle(sp, [(0.1, "low"), (0.28, (0.6, 0.55, -0.15)), (TS + 0.2, (0.6, 0.55, -0.15)), (0.72, "low")], side="R", back=1.0, both=False, under=0.0, lead=0.6)
    s.dust(wd - fh * 0.05, TS, w=0.35, h=0.35, dur=0.8, col=(0.92, 0.95, 0.96), dens=1.4, seed=4)
    s.act([(0.02, "look", wd), (0.05, "face", "angry"), (0.38, "face", "determined"), (TS + 0.06, "look", wd + Vector((0, 0, 0.7))),
           (TS + 0.1, "face", "surprised"), (0.78, "look", wd, 1.0), (0.82, "face", "worried")])
    nm = ["ground", "corral", "water trough", "hay bale", "mesquite", "pen grass", "herd cow", "windmill", "ranch house", "calf", "pen fly", "spray bottle", "fx ", "dust"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("at dusk in a south Texas cattle pen a cloud of metallic blue flies swarms on a raw wound on a calf's flank; Data sprays the wound from a pump bottle, the flies burst up away from the spray, circle, and come straight back",
              flies, 0.05, 1.0, moves=flies)
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """a small clinic exam room in Maryland at night: a traveller in shorts sits on the exam table, his suitcase with an
    airline tag on the floor, his ankle under the bright exam lamp. Data lifts a white maggot out of the wound with
    long tweezers and holds it up under the lamp, wriggling"""
    s = D.Shot(globals(), "maryland_clinic_exam_lamp")
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#D8E4E0", w=(-1.6, 2.4), d=(-3.4, 1.6), h=1.75, window=(-1.0, -0.2), sky="night", lamp=140.0, floor_tile=1.0)
    s.hero(u=0.3, height=0.45, face_v=0.44, cam_h=0.9, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s, world=True)
    # the exam table and the traveller on it, his foot up on the step toward Data
    tb = _mat("exam table vinyl", "#3A6A8A", rough=0.45)
    ob("exam table", 0.85, 0.55, 0.3, 0.55, 1.2, 0.6, _mat("exam table cabinet", "#E8E6E0", rough=0.4), bev=0.03)
    ob("exam table pad", 0.85, 0.55, 0.64, 0.6, 1.25, 0.08, tb, bev=0.03)
    ob("exam table paper", 0.85, 0.5, 0.685, 0.45, 1.25, 0.004, _mat("exam paper", "#F4F4F0", rough=0.8), bev=0.0)
    man = person("traveller", "#C8603A", pants="#4A6A8A", skin="#C89A78", hair="#2A1E16", h=1.15)
    man.location = tuple(W(0.85, 0.75, 0.62)); man.rotation_euler = (0, 0, RAD(90) + 0.0)
    ankle = W(0.55, 0.38, 0.42)
    K.capsule("traveller shin", tuple(W(0.68, 0.52, 0.66)), tuple(ankle), 0.05, _mat("skin #C89A78", "#C89A78", rough=0.55))
    K.capsule("traveller foot", tuple(ankle), tuple(ankle + Vector((-0.12, -0.04, -0.02))), 0.04, _mat("skin #C89A78", "#C89A78", rough=0.55))
    wd = ankle + Vector((-0.01, -0.045, 0.02))
    K.sph("ankle wound", tuple(wd), 0.03, _mat("wound red", "#8A1A16", rough=0.35, emit=0.2), scale=(1.0, 0.4, 1.0), seg=10, ring=6)
    ob("suitcase", -0.7, 0.9, 0.3, 0.45, 0.25, 0.6, _mat("suitcase red", "#A8322A", rough=0.4), bev=0.04)
    ob("suitcase handle", -0.7, 0.9, 0.64, 0.2, 0.03, 0.05, _mat("handle black", "#1C1C1E", rough=0.5), bev=0.01)
    ob("suitcase airline tag", -0.55, 0.77, 0.52, 0.06, 0.005, 0.1, _mat("tag white", "#F2F0EA", rough=0.5), bev=0.0)
    ob("clinic counter", -1.2, 1.35, 0.45, 0.8, 0.45, 0.9, _mat("counter grey", "#BAC0C2", rough=0.4), bev=0.02)
    for k in range(3): ob(f"clinic jar {k}", -1.45 + 0.22 * k, 1.35, 0.96, 0.12, 0.12, 0.16, _mat("jar glass", "#C8E0E8", rough=0.05), bev=0.03)
    ob("sharps box", -0.95, 1.35, 0.98, 0.16, 0.12, 0.18, _mat("sharps red", "#C82A22", rough=0.45), bev=0.01)
    ob("eye chart", 0.0, 1.58, 1.15, 0.4, 0.01, 0.55, _mat("chart white", "#F4F4F0", rough=0.6), bev=0.0)
    for j in range(5): ob(f"eye chart line {j}", 0.0, 1.57, 1.36 - 0.09 * j, 0.32 - 0.05 * j, 0.004, 0.04 - 0.005 * j, _mat("chart ink", "#1C1C1C", rough=0.5), bev=0.0)
    # THE LAMP: a bright exam lamp on an arm over the ankle
    lm = steel("lamp arm", "#D8DADC")
    K.cyl("exam lamp stand", tuple(W(0.15, 0.9, 0.7)), 0.025, 1.4, lm, v=10)
    K.cyl("exam lamp base", tuple(W(0.15, 0.9, 0.02)), 0.18, 0.04, lm, v=16)
    K.capsule("exam lamp arm", tuple(W(0.15, 0.9, 1.38)), tuple(W(0.42, 0.45, 1.15)), 0.02, lm)
    K.cyl("exam lamp head", tuple(W(0.42, 0.45, 1.12)), 0.11, 0.08, lm, v=20)
    K.cyl("exam lamp glass", tuple(W(0.42, 0.45, 1.075)), 0.09, 0.01, emissive("exam lamp glass", "#FFFFF4", 18.0), v=20)
    s.glow(W(0.42, 0.42, 0.95), power=90.0, col=(1.0, 0.98, 0.94), r=0.08, name="exam lamp light")
    # HIS TWEEZERS: down into the wound, the maggot pinched, and up into the light; it wriggles
    TT = 0.42
    s.act([(0.6, "turn", 0, 1.0)])
    tw = _E("tweezers")
    st = steel("tweezer steel", "#C8CCCE")
    for sy in (-1, 1):
        o = LK.box(f"tweezers blade {sy}", (0.0, sy * 0.006, -0.07), (0.008, 0.004, 0.15), st, bev=0.001, parent=tw); o.rotation_euler = (sy * 0.04, 0, 0)
    mg = _E("maggot", parent=tw); mg.location = (0, 0, -0.15)
    for j in range(6):
        LK.sph(f"maggot segment {j}", (0, 0, -0.008 * j), 0.009 - 0.0008 * j, _mat("maggot white", "#EEE6D2", rough=0.5), seg=8, ring=6, parent=mg)
    s.appear(mg, TT)
    _lin_keys(mg, "rotation_euler", lambda x: Euler((0.5 * math.sin(x * 11.0), 0.4 * math.sin(x * 7.0), 0)), s, step=1)
    caused(s, mg)
    up = (0.45, 0.35, 0.25)
    s.handle(tw, [(0.0, (0.4, 0.4, -0.05)), (0.2, wd + Vector((0, 0, 0.2))), (0.32, wd + Vector((0, 0, 0.155))), (TT, wd + Vector((0, 0, 0.16))),
                  (0.6, up), (1.0, up)], side="R", back=None, both=False, under=0.0, lead=0.6)
    s.act([(0.02, "look", wd), (0.05, "face", "worried"), (0.34, "face", "determined"), (0.62, "look", tw, 1.0), (0.66, "face", "angry"),
           (0.86, "look", man, 1.0)])
    nm = ["room", "exam table", "traveller", "ankle wound", "suitcase", "clinic", "jar", "sharps box", "eye chart", "exam lamp", "tweezers", "maggot"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("in a Maryland clinic at night, under a bright exam lamp, Data lifts a wriggling white maggot out of a wound on a traveller's ankle with long tweezers and holds it up to the light",
              [mg, tw], TT, 1.0, moves=[mg, tw])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """FEELING: resolve, the win (score: resolve). TECHNIQUE: held still; the dark hold frames the bright open tail and
    the clouds of flies trail away behind. Inside the hold of a 1960s cargo plane flying low over Texas brush, its tail ramp open on the sky: a roller
    track carries boxes to the ramp's lip and off they tumble, each bursting into a cloud of sterile flies behind the
    plane; Data heaves the next box off the stack onto the rollers and it rides away and out"""
    s = D.Shot(globals(), "cargo_plane_hold_fly_drop_1960s")
    s.sky("day", sun_az=-40)
    s.hero(u=0.28, height=0.3, face_v=0.36, cam_h=0.8, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    hull = FX.ph_mat("metal_plate_02", scale=0.6, tint="#B8BEB4", name="hull plate", bump=1.0)
    dk = FX.ph_mat("metal_plate_02", scale=0.4, tint="#8A8E86", name="hold floor plate", bump=1.0)
    rib_m = _mat("hull rib green", "#5A6A4E", rough=0.5, metal=0.4)
    R_ = 1.45; Y0, Y1 = -5.5, 2.6
    ob("hold floor", 0.3, (Y0 + Y1) / 2, -0.03, 2.8, Y1 - Y0, 0.06, dk, bev=0.0)
    # THE HOLD is a real tube: one open-ended skin around the line of flight, with ring frames every 0.7 m. Dark and
    # close inside, it frames the bright open tail like a vignette.
    HC = W(0.3, (Y0 + Y1) / 2, 0.75)
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=R_, depth=Y1 - Y0, end_fill_type='NOTHING', location=tuple(HC), rotation=(math.pi / 2, 0, yc))
    sk = bpy.context.object; sk.name = "hull skin"; sk.scale = (1.0, 1.12, 1.0); sk.data.materials.append(hull)
    md = sk.modifiers.new("thick", 'SOLIDIFY'); md.thickness = 0.05
    for k in range(9):
        y = Y0 + 0.2 + (Y1 - Y0 - 0.4) * k / 8
        bpy.ops.mesh.primitive_torus_add(major_radius=R_ - 0.05, minor_radius=0.045, major_segments=40, minor_segments=8,
                                         location=tuple(W(0.3, y, 0.75)), rotation=(math.pi / 2, 0, yc))
        rb = bpy.context.object; rb.name = f"hull rib {k}"; rb.scale = (1.0, 1.12, 1.0); rb.data.materials.append(rib_m)
    for j in (2, 9):                                          # small round windows down both walls, bright with sky
        a = math.pi * (j + 0.5) / 12
        for k in range(4):
            ob(f"hull window {j} {k}", 0.3 + (R_ - 0.03) * math.cos(a), Y0 + 0.9 + 1.4 * k, 0.75 + (R_ - 0.03) * math.sin(a) * 1.12, 0.02, 0.28, 0.22, emissive("hull window sky", "#BCD8EE", 2.0), bev=0.02)
    for k in range(4):
        ob(f"hold lamp {k}", 0.3, Y0 + 2.2 + 1.3 * k, 0.75 + R_ * 1.08, 0.3, 0.12, 0.05, emissive("hold lamp", "#FFE8C0", 6.0), bev=0.01)
        s.glow(W(0.3, Y0 + 2.2 + 1.3 * k, 0.75 + R_ * 0.95), power=60.0, col=(1.0, 0.9, 0.75), r=0.1, name=f"hold lamp light {k}")
    ramp = ob("tail ramp", 0.3, Y1 + 0.6, -0.18, 2.6, 1.3, 0.06, dk, bev=0.0); ramp.rotation_euler = (-0.28, 0, yc)
    for sx in (-0.95, 1.55):                                  # cargo straps and a static line cable along the walls
        s.tether(f"static line cable {sx}", tuple(W(sx, Y0, 1.3)), tuple(W(sx, Y1, 1.3)), r=0.008, m=steel("cable steel", "#8A8E90"), sag=0.02)
    # the land far below, sliding away behind the plane: brush, a road, a river
    land = FX.ph_mat("aerial_grass_rock", scale=30.0, tint="#C8B890", name="texas land below")
    ld = ob("texas land", 0.0, 260.0, -140.0, 900.0, 900.0, 1.0, land, bev=0.0); ld0 = Vector(ld.location)
    _key(ld, "location", [(0.0, ld0), (1.0, ld0 + fh * 60.0)], s)
    rv = ob("river below", 20.0, 260.0, -139.4, 8.0, 900.0, 0.1, _mat("river water", "#3A5A6A", rough=0.1), bev=0.0); rv0 = Vector(rv.location)
    _key(rv, "location", [(0.0, rv0), (1.0, rv0 + fh * 60.0)], s)
    caused(s, ld, rv)
    # THE TRACK: rollers down the middle to the ramp; boxes ride it and drop off the lip
    for k in range(18):
        y = Y1 - 4.4 + 0.24 * k; q = W(0.9, y, 0.12)
        K.cyl(f"roller track roller {k}", (q.x, q.y, q.z), 0.035, 0.5, steel("roller steel", "#A8ACAE"), rot=(0, math.pi / 2, yc), v=10)
    ob("roller track rail l", 0.64, Y1 - 2.4, 0.1, 0.04, 4.4, 0.08, steel("roller steel", "#A8ACAE"), bev=0.005)
    ob("roller track rail r", 1.16, Y1 - 2.4, 0.1, 0.04, 4.4, 0.08, steel("roller steel", "#A8ACAE"), bev=0.005)
    bxm = _mat("fly box cardboard", "#C8A878", rough=0.8)
    def box_(name, loc):
        b = _E(name, loc=tuple(loc))
        LK.box(name + " body", (0, 0, 0), (0.3, 0.3, 0.24), bxm, bev=0.01, parent=b)
        LK.box(name + " tape", (0, 0, 0.121), (0.3, 0.06, 0.004), _mat("box tape", "#D8C8A0", rough=0.5), bev=0.0, parent=b)
        for sx in (-1, 1): LK.box(name + " air hole", (sx * 0.151, 0, 0.03), (0.004, 0.12, 0.05), _mat("box holes", "#3A2E22", rough=0.8), bev=0.0, parent=b)
        b.rotation_euler = (0, 0, yc); return b
    lip = W(0.9, Y1 + 1.15, -0.4); clouds = []
    def drop(b, t_on, k, y0=None):
        a = W(0.9, Y1 - 4.3 if y0 is None else y0, 0.29); e = W(0.9, Y1 - 0.05, 0.29)
        s.move(b, [(t_on, a, None), (t_on + 0.18, e, None)], ease=False, by="machine")
        out = lip + fh * 0.9 + Vector((0, 0, -0.35))
        s.fall(b, e, out, t_on + 0.18, t_on + 0.26, spin=(140, 60, 20))
        s.appear(b, t_on + 0.27, show=False)
        bp = Vector(out)
        cl = swarm(s, f"drop {k}", 45, lambda t, bp=bp, t0=t_on + 0.26: bp + fh * (3.5 * max(0.0, t - t0) * s.DUR) + Vector((0, 0, 0.15 * max(0.0, t - t0) * s.DUR)),
                   0.5, t_on + 0.26, seed=10 + k, sz=0.05, spread_from=bp, t_in=0.06, wob=1.6)
        for j in range(3):                                    # at distance a swarm reads as a dark drifting smoke
            s.dust(bp + fh * (1.5 + 2.5 * j) + Vector((0, 0, 0.3 * j)), t_on + 0.27 + 0.05 * j, w=2.2 + 1.4 * j, h=1.8 + 1.0 * j, dur=2.4, col=(0.12, 0.2, 0.24), dens=1.2, seed=40 + 7 * k + j)
        return cl
    b0 = box_("fly box 0", W(0.9, Y1 - 4.3, 0.29)); s.appear(b0, 0.0); clouds += drop(b0, 0.0, 0)
    for k in range(5):                                        # the stacks behind him
        box_(f"fly box stack {k}", W(-0.55 + 0.34 * (k % 2), 0.9 + 0.34 * (k // 2), 0.12))
    for z in (0.12, 0.36):                                    # the stack at his hand: his box sits on top of it
        box_(f"fly box stack his {z}", W(0.45, 0.6, z))
    TH = 0.4
    hb = box_("fly box his", W(0.45, 0.6, 0.6))
    s.act([(0.6, "turn", 0, 1.0)])
    s.handle(hb, [(0.0, W(0.45, 0.6, 0.6)), (0.12, W(0.45, 0.6, 0.6)), (0.24, (0.5, 0.45, 0.05)), (TH, W(0.9, 0.3, 0.38))], side="R", back=1.0, both=True, under=0.12, lead=0.6)
    clouds += drop(hb, TH + 0.02, 1, y0=0.3)
    nm = ["hold", "hull", "tail ramp", "static line", "texas land", "river", "roller track", "fly box", "drop", "box tape"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", lip), (0.05, "face", "determined"), (0.12, "look", hb), (TH + 0.04, "look", lip + fh * 2.0, 1.0), (0.7, "face", "happy")])
    s.happens("in the hold of a 1960s cargo plane flying low over Texas, its tail ramp open on the sky, boxes ride a roller track to the ramp's lip and tumble out, each bursting into a cloud of sterile flies behind the plane; Data heaves the next box onto the rollers and it rides away and out",
              clouds + [hb, b0, ld], 0.0, 1.0, moves=clouds + [hb, b0])
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """FEELING: dread turning to danger (score: danger). TECHNIQUE: a reveal for scale, then a jolt on the rip. The
    Panama jungle at the narrow neck of the Americas: a tall net wall on poles runs off through the trees in
    both directions, the line the flies were held at for decades. Data hauls the torn panel's rope tight to patch it,
    the net rips wide open above him, and a river of blue flies pours through, past him and north"""
    s = D.Shot(globals(), "panama_jungle_fly_net_wall")
    s.sky("overcast", sun_az=-60)
    s.hero(u=0.3, height=0.14, face_v=0.34, cam_h=0.4, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("mud", area=(-40, 40, -6, 60), relief=0.1, tint="#6A5A3A", step=0.4)
    jr = random.Random(12)
    # the jungle, in layers: giant scanned tropical trees close the sky behind the wall, a thicket of plants at their
    # feet, and big leaves soft in the foreground at the frame's edges
    NY = 2.2
    fhv = Vector((s.fw.x, s.fw.y, 0)).normalized(); dD = (Vector((0, 0, 0)) - s.C).dot(fhv)   # how far he stands from the lens
    s.grove(["island_tree_02", "island_tree_01"], 40, u=(-0.8, 1.8), depth=(dD + NY + 1.5, dD + 32.0), scale=(3.5, 6.0), clear=3.0, seed=12, name="jungle tree")
    s.grove(["pachira_aquatica_01", "calathea_orbifolia_01", "fern_02", "anthurium_botany_01", "shrub_04"], 60, u=(-0.6, 1.6), depth=(dD + NY + 0.3, dD + NY + 9.0), scale=(2.0, 3.5), clear=2.0, seed=13, name="jungle plant")
    s.grove(["moss_01", "grass_bermuda_01", "fern_02"], 30, u=(-0.4, 1.4), depth=(dD + 0.6, dD + NY - 0.3), scale=(0.8, 1.2), clear=0.8, seed=14, name="jungle floor")
    s.grove(["calathea_orbifolia_01", "fern_02"], 2, u=(-0.3, -0.12), depth=(1.2, 1.6), scale=(1.4, 1.7), clear=0.5, seed=15, name="jungle near")
    s.grove(["calathea_orbifolia_01", "fern_02"], 2, u=(1.12, 1.3), depth=(1.2, 1.6), scale=(1.4, 1.7), clear=0.5, seed=16, name="jungle near")
    # THE NET WALL: poles every 2 m across the frame, a fine dark mesh between them; the panel over him tears
    pm = _mat("net pole", "#6A6E70", rough=0.5, metal=0.5); nmat = _mat("fly net mesh", "#1E2224", rough=0.6)
    for k in range(-12, 16):
        q = W(2.0 * k, NY, 0); K.cyl(f"net wall pole {k}", (q.x, q.y, 2.2), 0.06, 4.4, pm, v=10)
    s.tether("net wall top cable", tuple(W(-24, NY, 4.35)), tuple(W(30, NY, 4.35)), r=0.012, m=steel("cable steel", "#5A5E60"), sag=0.0)
    TB = 0.42; torn = []
    for k in range(-12, 15):
        x0 = 2.0 * k
        for j in range(10):                                   # uprights
            x = x0 + 0.2 * (j + 0.5); o = ob(f"net strand v {k} {j}", x, NY, 2.2, 0.012, 0.012, 4.3, nmat, bev=0.0)
            if k in (0, 1) and 0.6 < x < 2.6: torn.append(o)
        for j in range(21):                                   # cross strands
            z = 0.1 + 0.2 * j; o = ob(f"net strand h {k} {j}", x0 + 1.0, NY, z, 2.0, 0.012, 0.012, nmat, bev=0.0)
            if k in (0, 1) and z > 1.6: torn.append(o)
    for i, o in enumerate(torn):                              # the panel above him rips and its strands whip away
        r = random.Random(i); p0 = Vector(o.location)
        if p0.z < 1.6 and o.dimensions.z > 1.0:              # an upright: only its upper part goes; keep it standing (rips at its top)
            continue
        p1 = p0 + fh * r.uniform(-1.5, -0.4) + rt * r.uniform(-1.0, 1.0) + Vector((0, 0, r.uniform(-1.4, -0.4)))
        s.move(o, [(0.0, p0, (0, 0, math.degrees(yc))), (TB, p0, (0, 0, math.degrees(yc))), (TB + 0.12, p1, (r.uniform(-90, 90), r.uniform(-60, 60), math.degrees(yc)))], by="wind")
    caused(s, *torn)
    # HIS ROPE: he hauls the patch line tight; when the net rips it yanks out of his hands
    TP = 0.12
    gp = s.hand_point("R", (0.55, 0.45, 0.2), 0.0)
    rg = _E("net patch rope grip", loc=tuple(gp))
    LK.cyl("net patch rope grip knot", (0, 0, 0), 0.02, 0.06, _mat("rope tan", "#C8A878", rough=0.9), v=8, parent=rg)
    anchor = W(1.4, NY, 2.4)
    s.act([(0.6, "turn", 0, 1.0)])
    s.handle(rg, [(0.0, (0.55, 0.45, 0.2)), (TP, (0.45, 0.4, 0.1)), (0.24, (0.35, 0.4, 0.05)), (TB, (0.35, 0.4, 0.05)), (TB + 0.05, (0.7, 0.4, 0.35))],
             side="R", back=1.0, both=False, under=0.0, lead=0.5)
    s.tether("net patch rope", rg, anchor, r=0.008, m=_mat("rope tan", "#C8A878", rough=0.9), sag=0.05)
    # THE FLIES: a river pouring through the hole, past him and north toward the lens
    hole = W(1.6, NY, 2.6)
    def pour(t, k):
        u = max(0.0, (t - TB) * s.DUR - 0.08 * k)
        return hole + fh * (3.0 - 3.2 * u) + Vector((0, 0, -0.5 * u)) + rt * (0.6 * math.sin(0.7 * k)) if t > TB else hole + fh * 3.0
    flies = []
    for k in range(6):
        flies += swarm(s, f"river {k}", 60, lambda t, k=k: pour(t, k), 0.9, TB + 0.02 * k, seed=30 + k, sz=0.065, spread_from=hole + fh * 3.5, t_in=0.08)
    # before the rip: the wild swarm already batters the far side of the net, a dark boil of flies over his head
    def press(t, k):
        if t > TB + 0.03:
            return pour(t - 0.03, k + 2).lerp(hole + fh * 0.5, max(0.0, 1.0 - (t - TB - 0.03) * s.DUR / 0.4))
        return hole + fh * (0.5 + 0.25 * math.sin(3.0 * t * s.DUR + k)) + rt * (1.2 * math.sin(0.9 * k + t * s.DUR)) + Vector((0, 0, 0.3 * math.cos(1.3 * k + 2 * t * s.DUR)))
    for k in range(3):
        flies += swarm(s, f"press {k}", 50, lambda t, k=k: press(t, k), 1.1, 0.0, seed=60 + k, sz=0.065, spread_from=hole + fh * 0.6, t_in=0.02)
    # SCALE, then DANGER: the shot opens close on him knotting the patch, and as the swarm boils up behind the mesh the
    # lens pulls way back and the wall is shown running off through the jungle both ways; then it rips
    s.reveal(0.16, 0.4, tight=0.5, face=(0.42, 0.55))
    s.shake(TB + 0.01, 0.03, 0.6)
    s.act([(0.02, "look", anchor), (0.05, "face", "determined"), (TB + 0.02, "face", "surprised"), (TB + 0.04, "look", hole + Vector((0, 0, 0.4)), 1.0),
           (0.66, "face", "alarmed"), (0.72, "look", W(-1.0, -2.0, 1.0), 1.0)])
    nm = ["ground", "jungle", "net wall", "net strand", "net patch rope", "river", "press", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("in the Panama jungle a tall net wall on poles runs off through the trees; Data hauls a rope tight to patch a panel, the net rips wide open above him, and a river of metallic blue flies pours through the hole, past him and north",
              torn + flies, TB, 1.0, moves=torn + flies)
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """inside a new sterile-fly plant in south Texas: a long bright hall of mesh cages glowing blue, racks of pupa
    trays, a big release hatch in the roof. Data hauls the red release lever down, the hatch doors swing open on the
    sky, and a column of sterile flies streams up out of the cages and away into the daylight"""
    s = D.Shot(globals(), "texas_sterile_fly_plant_hatch")
    s.room(floor="concrete_floor_02", wall="painted_plaster_wall", tint="#E2E6E8", w=(-3.0, 5.0), d=(-3.6, 9.0), h=3.2, window=None, sky="day", lamp=300.0, floor_tile=2.0,
           hole=(1.6, 3.6, 0.9))
    s.hero(u=0.26, height=0.3, face_v=0.34, cam_h=0.7, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s, world=True)
    mesh = _alpha(_mat("cage mesh", "#9AB8C8", rough=0.4, metal=0.4), 0.35)
    glow = emissive("cage glow blue", "#5AB8E8", 1.4)
    for side, x in (("l", -2.2), ("r", 4.2)):                 # rows of cages down both walls
        for k in range(6):
            y = 0.6 + 1.4 * k
            for j in range(3):
                ob(f"fly cage {side} {k} {j}", x, y, 0.45 + 0.75 * j, 1.1, 1.2, 0.7, mesh, bev=0.01)
                ob(f"fly cage back {side} {k} {j}", x + (0.56 if side == "r" else -0.56), y, 0.45 + 0.75 * j, 0.02, 1.2, 0.7, glow, bev=0.0)
    rr = random.Random(6)
    for k in range(4):                                        # trolleys of pupa trays down the middle
        q = W(0.0 + 3.2 * (k % 2), 5.0 + 1.6 * (k // 2), 0)
        for j in range(5):
            ob(f"pupa tray rack {k} {j}", q.x, q.y, 0.2 + 0.22 * j, 0.7, 0.5, 0.03, steel("tray steel", "#B8BCBE"), bev=0.005)
            ob(f"pupa tray brown {k} {j}", q.x, q.y, 0.225 + 0.22 * j, 0.64, 0.44, 0.02, _mat("pupa brown", "#6A4A32", rough=0.8), bev=0.0)
        for sx in (-0.33, 0.33):
            for sy in (-0.23, 0.23): ob(f"pupa tray rack leg {k} {sx} {sy}", q.x + sx, q.y + sy, 0.6, 0.03, 0.03, 1.2, steel("tray steel", "#B8BCBE"), bev=0.0)
    for k in range(3):
        ob(f"hall light {k}", 1.0, 1.0 + 3.0 * k, 3.12, 2.6, 0.2, 0.06, emissive("hall light tube", "#F4F2EC", 8.0), bev=0.01)
    ob("floor safety line", 1.0, 3.0, 0.004, 0.08, 10.0, 0.006, _mat("floor line yellow", "#E2B42A", rough=0.5), bev=0.0)
    # THE HATCH: two doors over the hole in the roof that swing up and open on the sky
    HX, HY, HZ = 1.6, 3.6, 3.24
    doors = []
    for sx in (-1, 1):
        hg = _E(f"release hatch hinge {sx}", loc=tuple(W(HX + sx * 0.95, HY, HZ)))
        LK.box(f"release hatch door {sx}", (-sx * 0.475, 0, 0.02), (0.95, 1.9, 0.05), steel("hatch steel", "#8A9094"), bev=0.01, parent=hg)
        doors.append(hg)
    TL = 0.36
    for sx, hg in zip((-1, 1), doors):
        _key(hg, "rotation_euler", [(0.0, Euler((0, 0, 0))), (TL, Euler((0, 0, 0))), (TL + 0.12, Euler((0, sx * RAD(100), 0))), (1.0, Euler((0, sx * RAD(100), 0)))], s)
    caused(s, *doors)
    # HIS LEVER: a big red lever on a post at his hand, hauled down through a quarter turn
    gp = s.hand_point("R", (0.55, 0.5, 0.1), 0.0)
    root = s.data.pos(); out = Vector((gp.x - root.x, gp.y - root.y, 0)).normalized()
    pv_ = gp + out * 0.12 - Vector((0, 0, 0.3))
    K.box("release lever post", (pv_.x, pv_.y, pv_.z / 2), (0.12, 0.12, pv_.z), _mat("lever post grey", "#5A6066", rough=0.4, metal=0.4), bev=0.01)
    piv = _E("release lever pivot", loc=tuple(pv_)); piv.rotation_euler = (0, 0, math.atan2(out.y, out.x))
    LK.box("release lever arm", (0, 0, 0.17), (0.03, 0.03, 0.34), _mat("lever red", "#C82A22", rough=0.4), bev=0.005, parent=piv)
    LK.sph("release lever grip knob", (0, 0, 0.34), 0.03, _mat("knob black", "#1A1A1C", rough=0.5), seg=10, ring=6, parent=piv)
    a0 = math.atan2(out.y, out.x)
    for f in range(1, s.NF + 1):
        t = (f - 1) / s.NF; u = ease((t - 0.16) / (TL - 0.16)) if t > 0.16 else 0.0
        piv.rotation_euler = (RAD(70) * u, 0, a0); piv.keyframe_insert("rotation_euler", frame=f)
    caused(s, piv)
    gk = pivot_grip(s, piv, Vector((0, 0, 0.34)), 0.16, TL)
    s.act([(0.6, "turn", 0, 1.0)])
    s.handle(_E("release lever grip"), [(0.0, gk[0][1])] + gk + [(TL + 0.08, gk[-1][1])], side="R", back=1.0, both=False, under=0.0, lead=0.6)
    # THE FLIES: up out of the cages, into one column under the hatch and away into the sky
    hole = W(HX, HY, HZ)
    flies = []
    for k, (x, y) in enumerate(((-2.0, 1.4), (4.0, 2.8), (-2.0, 4.2), (4.0, 5.6))):
        src = W(x, y, 1.2)
        def col_(t, k=k, src=src):
            u = max(0.0, (t - TL - 0.03 * k) * s.DUR)
            a = min(1.0, u / 0.9); p = src.lerp(hole - Vector((0, 0, 0.8)), ease(a))
            return p + Vector((0, 0, max(0.0, u - 0.9) * 2.6))
        flies += swarm(s, f"release {k}", 40, col_, 0.45, TL + 0.02, seed=50 + k, sz=0.04, spread_from=src, t_in=0.06)
    s.act([(0.02, "look", hole), (0.05, "face", "determined"), (TL + 0.06, "look", hole + Vector((0, 0, 1.0)), 1.0), (0.6, "face", "happy"),
           (0.8, "look", W(1.6, 3.6, 2.0), 1.0)])
    nm = ["room", "fly cage", "pupa tray", "hall light", "floor safety line", "release hatch", "release lever", "release"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("in a new sterile-fly plant in south Texas, a hall of blue-glowing mesh cages, Data hauls the red release lever down, the roof hatch doors swing open on the sky, and a column of sterile flies streams up out of the cages and away into the daylight",
              doors + flies + [piv], TL, 1.0, moves=doors + flies + [piv])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
