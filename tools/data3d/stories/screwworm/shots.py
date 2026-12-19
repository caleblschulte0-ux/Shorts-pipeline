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


def his_step(s, t, dist):
    """a step straight AHEAD along the way he faces: walk_to always turns him to face where he walks, so any other
    direction swings his whole body round first and back after (a root whip the motion check rightly fails)"""
    f = s.hand_point("R", (1.0, 0.0, 0.0), t) - s.hand_point("R", (0.0, 0.0, 0.0), t)
    f = Vector((f.x, f.y, 0)).normalized() * dist
    return (f.x, f.y)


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


FLY_BLUE = "#1E7A86"                   # the one metallic blue-green of the screwworm fly, in every shot


def fly(name, sz=0.03):
    """a screwworm fly: a metallic blue-green body with dark stripes, big orange-red eyes, two glassy wings. sz is
    its body length; built round its own origin, nose along +X"""
    root = _E(name)
    bm = bpy.data.materials.get("screwworm body") or _mat("screwworm body", FLY_BLUE, rough=0.25, metal=0.85)
    em = bpy.data.materials.get("screwworm eye") or _mat("screwworm eye", "#D2401E", rough=0.3)
    wm = bpy.data.materials.get("screwworm wing") or _alpha(_mat("screwworm wing", "#E8F0F6", rough=0.05), 0.55)
    lg = bpy.data.materials.get("screwworm leg") or _mat("screwworm leg", "#141618", rough=0.5)
    bd = bpy.data.materials.get("screwworm band") or _mat("screwworm band", "#0C2226", rough=0.4, metal=0.6)
    LK.sph(name + " thorax", (0, 0, 0), 0.3 * sz, bm, scale=(1.0, 0.9, 0.9), seg=10, ring=6, parent=root)
    LK.sph(name + " abdomen", (-0.42 * sz, 0, -0.02 * sz), 0.32 * sz, bm, scale=(1.2, 0.95, 0.85), seg=10, ring=6, parent=root)
    for sy in (-1, 1):
        LK.sph(name + " eye", (0.36 * sz, sy * 0.15 * sz, 0.06 * sz), 0.17 * sz, em, seg=10, ring=8, parent=root)
        w = LK.sph(name + " wing", (-0.25 * sz, sy * 0.55 * sz, 0.22 * sz), 0.5 * sz, wm, scale=(1.5, 0.55, 0.04), seg=10, ring=6, parent=root)
        w.rotation_euler = (sy * 0.25, 0, sy * 0.5)
        for j in range(3):
            l_ = LK.cyl(name + " leg", (0.1 * sz - 0.15 * sz * j, sy * 0.25 * sz, -0.25 * sz), 0.025 * sz, 0.4 * sz, lg, v=5, parent=root)
            l_.rotation_euler = (sy * 0.7, 0, 0)
    for j in range(3):
        LK.sph(name + " band", (-0.3 * sz - 0.15 * sz * j, 0, 0), 0.3 * sz, bd, scale=(0.12, 1.0, 0.9), seg=10, ring=6, parent=root)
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
    """FEELING: dread (score: dread). TECHNIQUE: held still and low, the calf big in the foreground and the swarm doing
    the moving; the herd behind for what is at stake. Full sun in a south Texas cattle pen, a Texas flag on the rails:
    a calf with a raw, crawling wound on its flank, fat metallic blue-green flies landing on it; Data leans in with a
    magnifying glass, the calf bucks, the flies burst up and come straight back, and he recoils as the wound widens"""
    s = D.Shot(globals(), "texas_cattle_pen_fly_cloud")
    s.sky("day", sun_az=-40)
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
    s.grove(["island_tree_02", "island_tree_01"], 10, u=(-0.4, 1.4), depth=(14.0, 40.0), scale=(2.6, 3.8), clear=8.0, seed=6, name="mesquite tree")
    s.grove(["grass_medium_02", "grass_bermuda_01"], 30, u=(-0.3, 1.3), depth=(0.8, 3.2), scale=(1.0, 1.6), clear=0.9, seed=5, name="pen grass")
    # the herd behind the rails, heads down at the hay: the size of what is at stake
    for k, (u, dep, br) in enumerate(((0.5, 6.0, "hereford"), (0.75, 6.8, "angus"), (0.32, 7.2, "hereford"), (0.95, 7.6, "brahman"), (0.62, 8.4, "angus"), (0.85, 9.2, "hereford"), (0.42, 9.6, "brahman"), (1.1, 10.4, "angus"))):
        FA.cow(f"herd cow {k}", tuple(s.at(u, dep)), yaw=yc + RAD(150 + 25 * (k % 3)), size=0.95 + 0.05 * (k % 3), breed=br)
    K.cyl("windmill tower", tuple(W(-6, 14, 3.5)), 0.08, 7.0, steel("windmill steel", "#7A7E80"), v=6)
    wm_ = _E("windmill wheel", loc=tuple(W(-6, 13.8, 7.1)))
    for j in range(12):
        o = LK.box(f"windmill blade {j}", (0, 0, 0), (0.08, 0.02, 0.9), steel("windmill steel", "#7A7E80"), bev=0.0, parent=wm_)
        a = 2 * math.pi * j / 12; o.location = (0.45 * math.sin(a), 0, 0.45 * math.cos(a)); o.rotation_euler = (0, a, 0)
    _lin_keys(wm_, "rotation_euler", lambda t: Euler((0, 2.0 * t, yc)), s, step=2); caused(s, wm_)
    FX.house("ranch house", loc=tuple(W(12, 20, 0)), yaw=yc, seed=51, storeys=1, lit=(0,))
    # THE CALF and its wound, and the cloud of flies on it
    cvd = FA.cow("calf", tuple(W(0.55, 1.15, 0)), yaw=yc + RAD(105), size=0.6, breed="hereford"); cv = cvd["root"]
    fl = min((cvd["flank"](sd) for sd in (-1, 1)), key=lambda q: (q - s.C).length)
    wd = fl + (fl - cvd["at"]("barrel")).normalized() * 0.01
    nrm = (fl - cvd["at"]("barrel")).normalized(); mr = random.Random(9)
    wound = _E("calf wound", loc=tuple(wd))                  # a ragged wet wound that WIDENS as the flies feed
    for k in range(6):
        off = rt * mr.uniform(-0.07, 0.07) + Vector((0, 0, mr.uniform(-0.05, 0.05)))
        K.sph(f"calf wound flesh {k}", tuple(wd + off), mr.uniform(0.05, 0.08), _mat("wound red", "#7A1412", rough=0.2, emit=0.15), scale=(1.0, 0.45, 0.8), seg=12, ring=8, parent=wound)
    K.sph("calf wound rim", tuple(wd - nrm * 0.006), 0.15, _mat("wound rim pink", "#C86A6A", rough=0.5), scale=(1.1, 0.35, 0.85), seg=14, ring=10, parent=wound)
    _key(wound, "scale", [(0.0, Vector((0.55, 0.55, 0.55))), (0.5, Vector((0.85, 0.85, 0.85))), (1.0, Vector((1.15, 1.15, 1.15)))], s)
    caused(s, wound)
    for k in range(10):                                      # maggots crawling in the wound
        q = wd + nrm * 0.045 + rt * mr.uniform(-0.08, 0.08) + Vector((0, 0, mr.uniform(-0.07, 0.07)))
        K.sph(f"calf wound maggot {k}", tuple(q), 0.014, _mat("maggot white", "#EEE6D2", rough=0.5), scale=(2.2, 1.0, 1.0), seg=8, ring=6)
    TS = 0.4
    tex = _E("texas flag", loc=tuple(W(2.2, 3.36, 0.7)))         # a Texas flag hung on the back rails
    LK.box("texas flag blue", (-0.3, 0, 0), (0.3, 0.01, 0.6), _mat("flag blue", "#1A2E6A", rough=0.7), bev=0.0, parent=tex)
    LK.box("texas flag white", (0.15, 0, 0.15), (0.6, 0.01, 0.3), _mat("flag white", "#F2F2EE", rough=0.7), bev=0.0, parent=tex)
    LK.box("texas flag red", (0.15, 0, -0.15), (0.6, 0.01, 0.3), _mat("flag red", "#B8241E", rough=0.7), bev=0.0, parent=tex)
    LK.sph("texas flag star", (-0.3, -0.008, 0), 0.07, _mat("flag white", "#F2F2EE", rough=0.7), scale=(1, 0.1, 1), seg=5, ring=3, parent=tex)
    tex.rotation_euler = (0, 0, yc)
    K.board("ranch sign", ["TEXAS", "CATTLE CO."], tuple(W(-0.6, 3.36, 0.72)), yc, w=1.0, h=0.42, col="#E8DCC0", ink="#3A2418")
    def around(t):                                           # they hug the wound, burst away from the spray, circle back
        k = 0.0 if t < TS else (math.sin(math.pi * min(1.0, (t - TS) / 0.35)))
        return wd + Vector((0, 0, 0.12)) + (rt * 0.5 + Vector((0, 0, 0.6))) * k
    flies = swarm(s, "pen", 45, around, 0.32, 0.0, seed=3, sz=0.075)
    # the glass goes out toward the wound, comes slowly back in when the flies burst up, and he recoils a step as they return
    s.act([(0.5, "step", his_step(s, 0.5, 0.19), 2.0)])          # he edges in on the flies as they come back
    sp = s.model("magnifying_glass_01", at=(0, 0, 0), scale=1.4, name="his magnifying glass"); sp.rotation_euler = (RAD(70), 0, yc + RAD(90))
    def _sh(t):                                              # out at the wound, easing back to rest by 0.68
        k = min(1.0, max(0.0, (t - 0.46) / 0.22)); k = k * k * (3 - 2 * k)
        return (0.7 - 0.25 * k, 0.45 - 0.1 * k, 0.02 + 0.03 * k)
    back = [(0.46 + i / s.NF, s.hand_point("R", _sh(0.46 + i / s.NF), 0.46 + i / s.NF)) for i in range(int(0.54 * s.NF))]   # carried along his real step, one key a frame
    s.handle(sp, [(0.0, (0.45, 0.35, -0.2)), (0.12, (0.45, 0.35, -0.2)), (0.3, (0.7, 0.45, 0.0)), (TS + 0.04, (0.7, 0.45, 0.02))] + back, side="R", back=1.0, both=False, under=0.0, lead=0.6)
    s.act([(0.12, "face", "angry"), (0.2, "look", wd, 1.0), (0.38, "face", "determined"), (TS + 0.1, "look", wd + Vector((0, 0, 0.4)), 1.0),
           (TS + 0.04, "face", "alarmed"), (0.8, "look", wd, 1.0), (0.84, "face", "worried")])
    nm = ["ground", "corral", "water trough", "hay bale", "mesquite", "pen grass", "herd cow", "windmill", "ranch house", "calf", "pen fly", "his magnifying glass", "texas flag", "ranch sign", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("in full sun in a south Texas cattle pen, fat metallic blue-green flies land on a raw wound crawling with maggots on a calf's flank; Data holds a magnifying glass up to it, the flies burst up, circle and come straight back, and Data recoils as the wound widens",
              flies + [wound], 0.05, 1.0, moves=flies + [wound])
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """FEELING: dread, closer (score: dread). TECHNIQUE: discovery: held close on Data at a patient's arm under a
    hospital lamp; as he pulls one maggot out of the wound into the light the focus pulls off his face onto it,
    wriggling, sharp. A hospital room at night: a man asleep on the bed, his forearm on the arm board with the bandage
    peeled back off a red hole, an IV pole, a privacy curtain, a monitor on its arm"""
    s = D.Shot(globals(), "maryland_clinic_exam_lamp")
    s.room(floor="laminate_floor_02", wall="painted_plaster_wall", tint="#D8E4E0", w=(-1.8, 2.4), d=(-3.4, 1.8), h=1.85, window=(-1.2, -0.3), sky="night", lamp=60.0, floor_tile=1.0)
    s.hero(u=0.3, height=0.45, face_v=0.46, cam_h=1.15, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s, world=True)
    st = steel("tray steel", "#C8CCCE"); white = _mat("sheet white", "#ECEEEC", rough=0.85)
    # THE BED someone was just in: steel frame, mattress, the sheet thrown back in folds, a dented pillow, side rails
    bx, by = 1.25, 1.0
    ob("hospital bed frame", bx, by, 0.32, 0.95, 2.0, 0.1, st, bev=0.02)
    for sx in (-0.42, 0.42):
        for sy in (-0.92, 0.92): K.cyl(f"hospital bed leg {sx} {sy}", tuple(W(bx + sx, by + sy, 0.16)), 0.025, 0.32, st, v=10)
    ob("hospital bed mattress", bx, by, 0.45, 0.9, 1.95, 0.16, _mat("mattress blue", "#6A8AA0", rough=0.6), bev=0.05)
    ob("hospital bed sheet", bx, by, 0.54, 0.92, 1.9, 0.02, white, bev=0.01)
    K.sph("hospital bed pillow", tuple(W(bx, by + 0.78, 0.6)), 0.22, white, scale=(1.7, 0.9, 0.45), seg=16, ring=10)
    ob("hospital bed head board", bx, by + 1.0, 0.7, 0.95, 0.05, 0.6, _mat("bed board grey", "#BCC2C4", rough=0.4), bev=0.03)
    for sx in (-0.48, 0.48): ob(f"hospital bed rail {sx}", bx + sx, by + 0.35, 0.68, 0.03, 0.9, 0.16, st, bev=0.01)
    # the IV pole beside it, its bag hung on the hook and the line clipped back to the pole
    K.cyl("iv pole", tuple(W(bx + 0.7, by + 0.6, 0.95)), 0.015, 1.9, st, v=10)
    K.cyl("iv pole base", tuple(W(bx + 0.7, by + 0.6, 0.03)), 0.2, 0.04, st, v=16)
    ob("iv bag", bx + 0.7, by + 0.52, 1.62, 0.12, 0.03, 0.2, _mat("iv bag clear", "#DDE8EC", rough=0.15), bev=0.02)
    s.tether("iv line", tuple(W(bx + 0.7, by + 0.52, 1.52)), tuple(W(bx + 0.7, by + 0.585, 1.1)), r=0.004, m=_mat("iv line", "#E8F0F2", rough=0.2), sag=0.12)
    # the privacy curtain on its ceiling track, half drawn, and a monitor on a wall arm
    ob("curtain track", -0.3, 1.2, 1.83, 0.03, 2.8, 0.03, st, bev=0.0)
    cm = _mat("privacy curtain", "#7AA8A8", rough=0.9)
    for k in range(9): ob(f"privacy curtain fold {k}", -0.3 + 0.04 * (k % 2), 0.2 + 0.11 * k, 1.0, 0.05, 0.12, 1.65, cm, bev=0.02)
    ob("monitor arm", bx + 0.2, 1.75, 1.5, 0.05, 0.3, 0.05, st, bev=0.01)
    ob("monitor", bx + 0.2, 1.58, 1.5, 0.42, 0.05, 0.3, _mat("monitor black", "#16181A", rough=0.3), bev=0.02)
    ob("monitor screen", bx + 0.2, 1.555, 1.5, 0.38, 0.005, 0.26, emissive("monitor glow", "#1E6A5A", 1.6), bev=0.0)
    wm = _mat("wall cabinet", "#C8CED0", rough=0.45)
    for k in range(3): ob(f"clinic wall cabinet {k}", -1.55 + 0.42 * k, 1.62, 1.45, 0.4, 0.3, 0.5, wm, bev=0.015)
    ob("wall clock", 0.25, 1.77, 1.5, 0.26, 0.03, 0.26, _mat("clock face", "#F4F4F0", rough=0.3), bev=0.12)
    ob("glove box dispenser", -0.05, 1.76, 1.15, 0.26, 0.08, 0.14, _mat("glove box blue", "#4A7AB8", rough=0.5), bev=0.01)
    ob("sanitizer pump", 0.5, 1.75, 1.1, 0.1, 0.1, 0.22, _mat("sanitizer white", "#E4E6E8", rough=0.35), bev=0.02)
    ob("headwall rail", bx, 1.76, 1.25, 1.6, 0.05, 0.22, _mat("headwall grey", "#9AA4A8", rough=0.4), bev=0.01)
    for k in range(4): ob(f"headwall outlet {k}", bx - 0.6 + 0.4 * k, 1.735, 1.25, 0.1, 0.02, 0.1, _mat("outlet green" if k % 2 else "outlet white", "#3A8A5A" if k % 2 else "#EEEEEE", rough=0.4), bev=0.005)
    ob("wall guard rail", 0.2, 1.77, 0.85, 3.6, 0.04, 0.12, _mat("guard rail", "#8AA8A6", rough=0.5), bev=0.01)
    ob("clinic cabinet", -1.3, 1.5, 0.45, 0.9, 0.55, 0.9, _mat("cabinet grey", "#BAC0C2", rough=0.4), bev=0.02)
    ob("clinic sink", -1.3, 1.5, 0.92, 0.45, 0.35, 0.06, st, bev=0.02)
    ob("sharps box", -0.95, 1.6, 1.0, 0.16, 0.12, 0.18, _mat("sharps red", "#C82A22", rough=0.45), bev=0.01)
    # the patient whiteboard and a framed print on the bare upper wall
    ob("patient whiteboard frame", -0.6, 1.775, 1.62, 0.62, 0.02, 0.42, _mat("board frame", "#9AA0A4", rough=0.4), bev=0.005)
    ob("patient whiteboard", -0.6, 1.765, 1.62, 0.58, 0.01, 0.38, _mat("board white", "#F6F6F4", rough=0.25), bev=0.0)
    for k in range(4): ob(f"patient whiteboard marker {k}", -0.72 + 0.05 * (k % 2), 1.758, 1.74 - 0.08 * k, 0.24 - 0.04 * k, 0.004, 0.018, _mat("marker blue", "#2A4A8A", rough=0.5), bev=0.0)
    ob("framed print", 0.85, 1.775, 1.62, 0.34, 0.02, 0.26, _mat("print frame", "#6A5A48", rough=0.5), bev=0.005)
    ob("framed print picture", 0.85, 1.765, 1.62, 0.3, 0.01, 0.22, _mat("print picture", "#7FA6B8", rough=0.6), bev=0.0)
    ob("framed print hills", 0.85, 1.76, 1.57, 0.3, 0.008, 0.08, _mat("print hills", "#6E9A5E", rough=0.6), bev=0.0)
    # THE TRAY on its rolling stand in front of him, a petri dish of maggots on it, and the lamp over it
    GRAB = (0.62, 0.55, -0.28)                                 # where his hand pinches, beside him and low; the wound is laid under the tweezers' tips
    tip = s.hand_point("R", GRAB, 0.0) - Vector((0, 0, 0.17)); dish = Vector((tip.x, tip.y, tip.z - 0.065))
    away = dish - s.hand_point("R", (0.0, 0.0, 0.0), 0.0); away = Vector((away.x, away.y, 0)).normalized()
    top = dish.z - 0.02; tq = dish + away * 0.14                # the stand under the tray's far side, clear of his feet
    K.cyl("tray stand post", (tq.x, tq.y, top / 2), 0.02, top, st, v=10)
    K.cyl("tray stand base", (tq.x, tq.y, 0.03), 0.09, 0.04, st, v=16)
    tr = K.box("steel tray", (tq.x, tq.y, top + 0.01), (0.4, 0.3, 0.02), st, bev=0.005); tr.rotation_euler = (0, 0, yc)
    tx, ty = 0.55, 0.3
    # THE PATIENT: a man asleep under the sheet on the bed, his forearm laid out on the arm board in front of Data,
    # the bandage peeled back off a red hole that maggots are crawling out of and back into
    skin = _mat("patient skin", "#D9A07A", rough=0.55); gown = _mat("patient gown", "#8AB4D0", rough=0.8)
    K.capsule("patient body under sheet", tuple(W(bx, by + 0.55, 0.66)), tuple(W(bx, by - 0.6, 0.62)), 0.2, white)
    K.sph("patient head", tuple(W(bx, by + 0.8, 0.72)), 0.12, skin, scale=(1.0, 1.1, 1.0), seg=16, ring=10)
    K.sph("patient hair", tuple(W(bx, by + 0.86, 0.77)), 0.115, _mat("patient hair", "#3A2A20", rough=0.8), scale=(1.0, 0.9, 0.7), seg=14, ring=8)
    bd = Vector((W(bx, by, 0).x - dish.x, W(bx, by, 0).y - dish.y, 0)).normalized()
    a0 = Vector((dish.x, dish.y, top + 0.05)) + bd * 0.55; a1 = Vector((dish.x, dish.y, top + 0.045)) - bd * 0.08
    K.capsule("patient arm sleeve", tuple(a0 + bd * 0.25 + Vector((0, 0, 0.02))), tuple(a0), 0.055, gown)
    K.capsule("patient arm", tuple(a0), tuple(a1), 0.042, skin)
    K.sph("patient hand", tuple(a1 - bd * 0.06), 0.05, skin, scale=(1.4, 1.0, 0.55), seg=12, ring=8)
    wnd = Vector((dish.x, dish.y, top + 0.085))
    K.sph("patient arm wound", tuple(wnd), 0.04, _mat("wound red", "#8A1A16", rough=0.35, emit=0.2), scale=(1.4, 1.0, 0.35), seg=12, ring=8)
    K.sph("patient arm wound rim", tuple(wnd - Vector((0, 0, 0.003))), 0.055, _mat("wound rim pink", "#C86A6A", rough=0.5), scale=(1.4, 1.0, 0.3), seg=12, ring=8)
    ob_b = K.box("patient arm bandage", tuple(wnd + bd * 0.09 + Vector((0, 0, 0.0))), (0.1, 0.11, 0.01), _mat("bandage white", "#F4F2EA", rough=0.9), bev=0.004)
    ob_b.rotation_euler = (0.5, 0, math.atan2(bd.y, bd.x))
    maggots = []
    mr = random.Random(5)
    for k in range(5):
        # small grubs lying in and along the hole, heads down in it, wriggling flat (not standing up like fingers)
        ang = 2 * math.pi * k / 5 + mr.uniform(-0.3, 0.3)
        m_ = _E(f"maggot {k}", loc=tuple(wnd + Vector((0.03 * math.cos(ang), 0.022 * math.sin(ang), 0.006))))
        for j in range(6):
            LK.sph(f"maggot {k} segment {j}", (0.012 * j, 0, 0), 0.0115 - 0.001 * abs(j - 2), _mat("maggot white", "#E6D9B4", rough=0.5), seg=8, ring=6, parent=m_)
        ph = mr.uniform(0, 6)
        _lin_keys(m_, "rotation_euler", lambda x, ph=ph, ang=ang: Euler((0, -0.15 + 0.12 * math.sin(7 * x + ph), ang + math.pi + 0.5 * math.sin(4 * x + ph))), s, step=2)
        maggots.append(m_)
    caused(s, *maggots)
    lm = steel("lamp arm", "#D8DADC")
    lp = dish + rt * 0.3 + fh * 0.7
    K.cyl("exam lamp stand", (lp.x, lp.y, 0.75), 0.025, 1.5, lm, v=10)
    K.cyl("exam lamp base", (lp.x, lp.y, 0.02), 0.18, 0.04, lm, v=16)
    lh = Vector((dish.x, dish.y, top + 0.8)) + away * 0.12      # high over the tray, clear of his head
    K.capsule("exam lamp arm", (lp.x, lp.y, 1.48), tuple(lh + Vector((0, 0, 0.03))), 0.02, lm)
    K.cyl("exam lamp head", tuple(lh), 0.11, 0.08, lm, v=20)
    K.cyl("exam lamp glass", tuple(lh - Vector((0, 0, 0.045))), 0.09, 0.01, emissive("exam lamp glass", "#FFFFF4", 18.0), v=20)
    s.glow(lh - Vector((0, 0, 0.14)), power=60.0, col=(1.0, 0.98, 0.94), r=0.08, name="exam lamp light")
    # HIS TWEEZERS: down into the dish, one maggot pinched, and up into the light; it wriggles
    TT = 0.4
    tw = _E("tweezers")
    for sy in (-1, 1):
        o = LK.box(f"tweezers blade {sy}", (0.0, sy * 0.006, -0.07), (0.008, 0.004, 0.15), st, bev=0.001, parent=tw); o.rotation_euler = (sy * 0.04, 0, 0)
    mg = _E("lifted maggot", parent=tw); mg.location = (0, 0, -0.15)
    for j in range(7):
        LK.sph(f"lifted maggot segment {j}", (0, 0, -0.015 * j), 0.0155 - 0.0012 * abs(j - 2), _mat("maggot white", "#E6D9B4", rough=0.5), seg=8, ring=6, parent=mg)
    s.appear(mg, TT)
    _lin_keys(mg, "rotation_euler", lambda x: Euler((0.5 * math.sin(x * 11.0), 0.4 * math.sin(x * 7.0), 0)), s, step=1)
    caused(s, mg)
    up = (0.55, 0.5, 0.1)
    s.act([(0.64, "turn", math.degrees(s.data._obj_loc(0.64)[1]) + 28, 1.2)])   # he turns away from it, before the hand keys are read off his body
    s.handle(tw, [(0.0, (0.4, 0.4, -0.05)), (0.2, GRAB), (TT, GRAB),
                  (0.6, up)] + [(0.62 + i / s.NF, s.hand_point("R", up, 0.62 + i / s.NF)) for i in range(int(0.38 * s.NF))], side="R", back=1.0, both=False, under=0.0, lead=0.6)
    # the focus leaves his face for the maggot as it rises into the light, and comes back to him as he reacts
    s.rack(TT + 0.04, 0.6, mg, back=(0.8, 0.92))
    s.act([(0.1, "look", wnd, 1.0), (0.05, "face", "worried"), (0.34, "face", "determined"), (0.62, "look", tw, 1.0), (0.64, "face", "alarmed"),
           (0.86, "look", W(bx, by + 0.8, 0.7), 1.0), (0.88, "face", "worried")])
    nm = ["room", "hospital bed", "iv ", "curtain", "privacy curtain", "monitor", "clinic", "sharps box", "tray", "steel tray", "patient", "maggot", "exam lamp", "tweezers", "lifted maggot", "wall clock", "patient whiteboard", "framed print", "glove box", "sanitizer", "headwall", "wall guard", "clinic wall"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("in a hospital room at night, beside a sleeping patient, Data pulls a wriggling white maggot out of a red hole in the man's forearm with long tweezers, holds it up into the exam lamp's light and jumps back as it squirms",
              [mg, tw] + maggots, TT, 1.0, moves=[mg, tw] + maggots)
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
    land = FX.ph_mat("aerial_grass_rock", scale=12.0, tint="#8AA860", name="texas land below")
    ld = ob("texas land", 0.0, 260.0, -45.0, 900.0, 900.0, 1.0, land, bev=0.0); ld0 = Vector(ld.location)
    _key(ld, "location", [(0.0, ld0), (1.0, ld0 + fh * 60.0)], s)
    rv = ob("river below", 20.0, 260.0, -44.4, 8.0, 900.0, 0.1, _mat("river water", "#3A5A6A", rough=0.1), bev=0.0); rv0 = Vector(rv.location)
    _key(rv, "location", [(0.0, rv0), (1.0, rv0 + fh * 60.0)], s)
    caused(s, ld, rv)
    # THE TRACK: rollers down the middle to the ramp; boxes ride it and drop off the lip
    for k in range(18):
        y = Y1 - 4.4 + 0.24 * k; q = W(0.9, y, 0.12)
        K.cyl(f"roller track roller {k}", (q.x, q.y, q.z), 0.035, 0.5, steel("roller steel", "#A8ACAE"), rot=(0, math.pi / 2, yc), v=10)
    ob("roller track rail l", 0.64, Y1 - 2.4, 0.1, 0.04, 4.4, 0.08, steel("roller steel", "#A8ACAE"), bev=0.005)
    ob("roller track rail r", 1.16, Y1 - 2.4, 0.1, 0.04, 4.4, 0.08, steel("roller steel", "#A8ACAE"), bev=0.005)
    bxm = _mat("fly box yellow", "#E2B42A", rough=0.7)
    def box_(name, loc, k=1.0):
        b = _E(name, loc=tuple(loc))
        LK.box(name + " body", (0, 0, 0), (0.3 * k, 0.3 * k, 0.24 * k), bxm, bev=0.01, parent=b)
        LK.box(name + " tape", (0, 0, 0.121 * k), (0.3 * k, 0.06 * k, 0.004), _mat("box tape", "#D8C8A0", rough=0.5), bev=0.0, parent=b)
        for sx in (-1, 1): LK.box(name + " air hole", (sx * 0.151 * k, 0, 0.03 * k), (0.004, 0.12 * k, 0.05 * k), _mat("box holes", "#3A2E22", rough=0.8), bev=0.0, parent=b)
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
                   0.5, t_on + 0.26, seed=10 + k, sz=0.08, spread_from=bp, t_in=0.06, wob=1.6)
        for j in range(3):                                    # at distance a swarm reads as a dark drifting smoke
            s.dust(bp + fh * (1.5 + 2.5 * j) + Vector((0, 0, 0.3 * j)), t_on + 0.27 + 0.05 * j, w=2.2 + 1.4 * j, h=1.8 + 1.0 * j, dur=2.4, col=(0.12, 0.2, 0.24), dens=1.2, seed=40 + 7 * k + j)
        return cl
    b0 = box_("fly box 0", W(0.9, Y1 - 4.3, 0.29)); s.appear(b0, 0.0); clouds += drop(b0, 0.0, 0)
    for k in range(5):                                        # the stacks behind him
        box_(f"fly box stack {k}", W(-0.55 + 0.34 * (k % 2), 0.9 + 0.34 * (k // 2), 0.12))
    # his box waits on a stack right at his hand (the spot comes from where his own hand can reach, not from the set)
    PICK, LIFT = (0.8, 0.45, -0.5), (0.92, 0.3, -0.2); BK = 0.55          # a small carton, his size
    T0 = 0.16
    s.act([(0.0, "step", his_step(s, 0.0, 0.18), 0.9)])        # he steps up to the stack first, hands free
    pk = s.hand_point("R", PICK, T0) + Vector((0, 0, 0.02))
    zz = pk.z - 0.24 * BK
    while zz > 0.0:
        box_(f"fly box stack his {zz:.2f}", Vector((pk.x, pk.y, zz)), BK); zz -= 0.24 * BK
    TH = 0.4
    hb = box_("fly box his", pk, BK)
    lf = s.hand_point("R", LIFT, TH) + Vector((0, 0, 0.02))
    s.handle(hb, [(T0, PICK), (T0 + 0.06, PICK), (TH, LIFT)], side="R", back=None, both=False, under=0.02, lead=0.5)
    # he tears the lid open and the flies POUR out of his box, over the rollers, out of the tail and down into the sky
    for sx in (-1, 1):
        fp = _E(f"fly box his flap {sx}", parent=hb); fp.location = (0, sx * 0.15 * BK, 0.122 * BK)
        LK.box(f"fly box his flap {sx} board", (0, -sx * 0.075 * BK, 0), (0.3 * BK, 0.15 * BK, 0.006), bxm, bev=0.0, parent=fp)
        _key(fp, "rotation_euler", [(0.0, Euler((0, 0, 0))), (TH, Euler((0, 0, 0))), (TH + 0.05, Euler((sx * RAD(120), 0, 0))), (1.0, Euler((sx * RAD(120), 0, 0)))], s)
        caused(s, fp)
    top_ = lf + Vector((0, 0, 0.16)) + (W(1.5, 0.4, 1.6) - lf).normalized() * 0.3
    def pour(t, k):
        u = max(0.0, (t - TH - 0.02) * s.DUR - 0.12 * k)
        a = min(1.0, u / 2.2)
        mid = W(1.5, 0.4, 1.6); end = lip + Vector((0, 0, 0.6))     # out to his side and over the rollers, never through him
        p = top_ * (1 - a) ** 2 + mid * (2 * a * (1 - a)) + end * a * a
        return p + fh * max(0.0, u - 2.2) * 2.0 + Vector((0, 0, -max(0.0, u - 2.2) * 0.8))
    for k in range(5):
        clouds += swarm(s, f"pour {k}", 55, lambda t, k=k: pour(t, k), 0.3 + 0.06 * k, TH + 0.02 + 0.02 * k, seed=70 + k, sz=0.1, spread_from=top_, t_in=0.05, wob=1.3)
    nm = ["hold", "hull", "tail ramp", "static line", "texas land", "river", "roller track", "fly box", "drop", "box tape", "pour"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", lip), (0.05, "face", "determined"), (0.12, "look", hb), (TH + 0.04, "look", top_ + Vector((0, 0, 0.5)), 1.0), (TH + 0.06, "face", "surprised"), (0.62, "look", lip + fh * 2.0, 1.0), (0.7, "face", "happy")])
    s.happens("in the hold of a 1960s cargo plane flying low over Texas, its tail ramp open on the sky, boxes ride a roller track to the ramp's lip and tumble out, each bursting into a cloud of sterile flies behind the plane; Data heaves a yellow box onto the rollers and tears its lid open, and a thick stream of flies pours out of it, out of the tail and down into the sky",
              clouds + [hb, b0, ld], 0.0, 1.0, moves=clouds + [hb, b0])
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """FEELING: dread turning to danger (score: danger). TECHNIQUE: a reveal for scale, then a jolt on the rip. The
    Panama jungle, a sunlit clearing cut for the barrier at the narrow neck of the Americas: a tall net wall on poles runs off through the trees in
    both directions, the line the flies were held at for decades. Data hauls the torn panel's rope tight to patch it,
    the net rips wide open above him, and a river of blue flies pours through, past him and north"""
    s = D.Shot(globals(), "panama_jungle_fly_net_wall")
    s.sky("noon", sun_az=-35, strength=1.1, sun=5.0)
    s.hero(u=0.3, height=0.14, face_v=0.34, cam_h=0.4, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("mud", area=(-40, 40, -6, 60), relief=0.1, tint="#6A5A3A", step=0.4)
    jr = random.Random(12)
    # the jungle, in layers: giant scanned tropical trees close the sky behind the wall, a thicket of plants at their
    # feet, and big leaves soft in the foreground at the frame's edges
    NY = 2.2
    fhv = Vector((s.fw.x, s.fw.y, 0)).normalized(); dD = (Vector((0, 0, 0)) - s.C).dot(fhv)   # how far he stands from the lens
    s.grove(["island_tree_02", "island_tree_01"], 26, u=(-0.8, 1.8), depth=(dD + NY + 6.0, dD + 36.0), scale=(3.5, 6.0), clear=3.0, seed=12, name="jungle tree")
    s.grove(["pachira_aquatica_01", "calathea_orbifolia_01", "fern_02", "anthurium_botany_01", "shrub_04"], 36, u=(-0.6, 1.6), depth=(dD + NY + 0.6, dD + NY + 7.0), scale=(1.4, 2.6), clear=2.0, seed=13, name="jungle plant")
    s.grove(["moss_01", "grass_bermuda_01", "fern_02"], 30, u=(-0.4, 1.4), depth=(dD + 0.6, dD + NY - 0.3), scale=(0.8, 1.2), clear=0.8, seed=14, name="jungle floor")
    s.grove(["calathea_orbifolia_01", "fern_02"], 2, u=(-0.3, -0.12), depth=(1.2, 1.6), scale=(1.4, 1.7), clear=0.5, seed=15, name="jungle near")
    s.grove(["calathea_orbifolia_01", "fern_02"], 2, u=(1.12, 1.3), depth=(1.2, 1.6), scale=(1.4, 1.7), clear=0.5, seed=16, name="jungle near")
    # THE NET WALL: poles every 2 m across the frame, a fine dark mesh between them; the panel over him tears
    pm = _mat("net pole", "#6A6E70", rough=0.5, metal=0.5); nmat = _mat("fly net mesh", "#1E2224", rough=0.6)
    # the wall runs straight behind him and bends away into the jungle on both sides, so it reads as a line that goes on
    SL = 0.6
    def wy(x): return NY + SL * max(0.0, abs(x - 1.0) - 3.0)
    def wslope(x): return 0.0 if abs(x - 1.0) <= 3.0 else (SL if x > 1.0 else -SL)
    for k in range(-12, 16):
        q = W(2.0 * k, wy(2.0 * k), 0); K.cyl(f"net wall pole {k}", (q.x, q.y, 2.2), 0.06, 4.4, pm, v=10)
    for k in range(-12, 15):
        s.tether(f"net wall top cable {k}", tuple(W(2.0 * k, wy(2.0 * k), 4.35)), tuple(W(2.0 * k + 2.0, wy(2.0 * k + 2.0), 4.35)), r=0.012, m=steel("cable steel", "#5A5E60"), sag=0.0)
    TB = 0.42; torn = []
    for k in range(-12, 15):
        x0 = 2.0 * k
        for j in range(10):                                   # uprights
            x = x0 + 0.2 * (j + 0.5); o = ob(f"net strand v {k} {j}", x, wy(x), 2.2, 0.012, 0.012, 4.3, nmat, bev=0.0)
            if k in (0, 1) and 0.6 < x < 2.6: torn.append(o)
        xc = x0 + 1.0; sl = wslope(xc)
        for j in range(21):                                   # cross strands, turned to follow the wall
            z = 0.1 + 0.2 * j; o = ob(f"net strand h {k} {j}", xc, wy(xc), z, 2.0 * math.sqrt(1 + sl * sl), 0.012, 0.012, nmat, bev=0.0)
            o.rotation_euler = (0, 0, yc + math.atan(sl))
            if k in (0, 1) and z > 1.6: torn.append(o)
    for i, o in enumerate(torn):                              # the panel above him rips and its strands whip away
        r = random.Random(i); p0 = Vector(o.location)
        if p0.z < 1.6 and o.dimensions.z > 1.0:              # an upright: only its upper part goes; keep it standing (rips at its top)
            continue
        p1 = p0 + fh * r.uniform(-1.5, -0.4) + rt * r.uniform(-1.0, 1.0) + Vector((0, 0, r.uniform(-1.4, -0.4)))
        s.move(o, [(0.0, p0, (0, 0, math.degrees(yc))), (TB, p0, (0, 0, math.degrees(yc))), (TB + 0.12, p1, (r.uniform(-90, 90), r.uniform(-60, 60), math.degrees(yc)))], by="wind")
    caused(s, *torn)
    K.board("barrier sign", ["PANAMA", "FLY BARRIER"], tuple(W(-1.3, NY - 0.12, 1.5)), yc, w=1.1, h=0.5, col="#F2E8C8", ink="#2A2418")
    # HIS ROPE: he hauls the patch line tight; when the net rips it yanks out of his hands
    TP = 0.12
    gp = s.hand_point("R", (0.55, 0.45, 0.2), 0.0)
    rg = _E("net patch rope grip", loc=tuple(gp))
    anchor = W(1.4, NY, 2.4)
    s.handle(rg, [(0.0, (0.55, 0.45, 0.2)), (TP, (0.5, 0.5, 0.1)), (0.24, (0.45, 0.5, 0.05)), (TB, (0.45, 0.5, 0.05)), (TB + 0.05, (0.7, 0.6, 0.18))],
             side="R", back=1.0, both=False, under=0.0, lead=0.5)
    s.tether("net patch rope", rg, anchor, r=0.01, m=_mat("rope tan", "#C8A878", rough=0.9), sag=0.3)
    # THE FLIES: a river pouring through the hole, past him and north toward the lens
    hole = W(1.6, NY, 2.6)
    def pour(t, k):
        u = max(0.0, (t - TB) * s.DUR - 0.08 * k)
        return hole + fh * (3.0 - 2.0 * u) + Vector((0, 0, -0.35 * u)) + rt * (0.6 * math.sin(0.7 * k)) if t > TB else hole + fh * 3.0
    flies = []
    for k in range(6):
        flies += swarm(s, f"river {k}", 60, lambda t, k=k: pour(t, k), 0.9, TB + 0.02 * k, seed=30 + k, sz=0.12, spread_from=hole + fh * 3.5, t_in=0.08)
    # before the rip: the wild swarm already batters the far side of the net, a dark boil of flies over his head
    def press(t, k):
        if t > TB + 0.03:
            return pour(t - 0.03, k + 2).lerp(hole + fh * 0.5, max(0.0, 1.0 - (t - TB - 0.03) * s.DUR / 0.4))
        return hole + fh * (0.5 + 0.25 * math.sin(3.0 * t * s.DUR + k)) + rt * (1.2 * math.sin(0.9 * k + t * s.DUR)) + Vector((0, 0, 0.3 * math.cos(1.3 * k + 2 * t * s.DUR)))
    for k in range(3):
        flies += swarm(s, f"press {k}", 50, lambda t, k=k: press(t, k), 1.1, 0.0, seed=60 + k, sz=0.12, spread_from=hole + fh * 0.6, t_in=0.02)
    # SCALE, then DANGER: the shot opens close on him knotting the patch, and as the swarm boils up behind the mesh the
    # lens pulls way back and the wall is shown running off through the jungle both ways; then it rips
    s.reveal(0.16, 0.4, tight=0.5, face=(0.42, 0.55))
    s.shake(TB + 0.01, 0.03, 0.6)
    s.act([(0.02, "look", anchor), (0.05, "face", "determined"), (TB + 0.02, "face", "surprised"), (TB + 0.04, "look", hole + Vector((0, 0, 0.4)), 1.0),
           (0.7, "face", "alarmed"), (0.72, "look", W(-1.0, -2.0, 1.0), 1.0), (0.76, "step", his_step(s, 0.76, 0.17), 1.0)])
    nm = ["ground", "jungle", "net wall", "net strand", "net patch rope", "river", "press", "barrier sign", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("in the Panama jungle a tall net wall on poles runs off through the trees; Data hauls a rope tight to patch a panel, the net rips wide open above him, and a river of metallic blue flies pours through the hole, past him and north",
              torn + flies, TB, 1.0, moves=torn + flies)
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """FEELING: unease, the question turned on the viewer (score: resolve). TECHNIQUE: low angle, held still: the sky is
    the event. A small Texas town's main street at noon, houses and shade trees down both sides, a church steeple and
    a water tower at the end: a plane crosses low overhead and a dark rain of sterile flies falls out of its belly over
    the roofs and the street. Data snaps his umbrella open over his head, the flies drum off it, and he looks up and
    then at us"""
    s = D.Shot(globals(), "texas_town_fly_rain")
    s.sky("day", sun_az=-40)
    s.hero(u=0.26, height=0.3, face_v=0.3, cam_h=0.35, yaw=14)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("grass", area=(-40, 40, -6, 80), relief=0.04, tint="#9AA868", step=0.5)
    A = W(0.9, -3.0, 0); B = W(0.9, 60.0, 0)
    FX.road(a=(A.x, A.y), b=(B.x, B.y), width=3.0, line=True, shoulders=0.5, seed=3, z=0.01, name="main street")
    side = _mat("sidewalk concrete", "#C8C4BA", rough=0.8)
    for x in (-1.1, 2.9): ob(f"sidewalk {x}", x, 28.0, 0.04, 1.0, 62.0, 0.08, side, bev=0.01)
    yl = math.atan2(rt.x, -rt.y); yr = math.atan2(-rt.x, rt.y)      # houses face the street from both sides
    for k in range(7):
        FX.house(f"main street house l {k}", loc=tuple(W(-3.2, 2.5 + 3.4 * k, 0)), yaw=yl, seed=60 + k, storeys=1 + (k % 2))
        FX.house(f"main street house r {k}", loc=tuple(W(5.0, 3.6 + 3.4 * k, 0)), yaw=yr, seed=80 + k, storeys=1 + ((k + 1) % 2))
    s.grove(["island_tree_01", "island_tree_02"], 6, u=(0.02, 0.28), depth=(7.0, 26.0), scale=(1.8, 2.8), clear=2.5, seed=21, name="shade tree")
    s.grove(["island_tree_01", "island_tree_02"], 6, u=(0.82, 1.08), depth=(7.0, 26.0), scale=(1.8, 2.8), clear=2.5, seed=22, name="shade tree")
    pm = _mat("utility pole wood", "#6A5442", rough=0.9)                # utility poles and their wires down the street
    for k in range(6):
        for x in (-1.6, 3.4):
            q = W(x, 3.0 + 5.0 * k, 0); K.cyl(f"utility pole {x} {k}", (q.x, q.y, 2.6), 0.06, 5.2, pm, v=8)
            ob(f"utility pole arm {x} {k}", x, 3.0 + 5.0 * k, 4.9, 0.9, 0.08, 0.08, pm, bev=0.0)
            if k < 5:
                for dx in (-0.35, 0.35):
                    s.tether(f"utility wire {x} {k} {dx}", tuple(W(x + dx, 3.0 + 5.0 * k, 4.95)), tuple(W(x + dx, 8.0 + 5.0 * k, 4.95)), r=0.008, m=_mat("wire black", "#1A1A1A", rough=0.6), sag=0.35)
    # the church at the end of the street, its white steeple over the roofs, and the water tower beyond
    ch = W(0.9, 30.0, 0)
    FX.house("town church", loc=tuple(ch), yaw=math.atan2(-fh.x, fh.y), seed=99, storeys=2, wall="#F2EEE4", roof="#5A5A60")
    stc = W(0.9, 30.2, 0)
    ob("church steeple tower", 0.9, 30.2, 3.6, 0.9, 0.9, 1.8, _mat("steeple white", "#F4F2EC", rough=0.6), bev=0.02)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.7, depth=2.2, location=(stc.x, stc.y, 5.6), rotation=(0, 0, yc + math.pi / 4))
    co = bpy.context.object; co.name = "church steeple spire"; co.data.materials.append(_mat("steeple roof", "#4A4A52", rough=0.5))
    wt = W(-5.5, 34.0, 0); tm = steel("water tower steel", "#B8C2C8")
    for sx, sy in ((-0.9, -0.9), (0.9, -0.9), (-0.9, 0.9), (0.9, 0.9)):
        K.cyl(f"water tower leg {sx} {sy}", tuple(W(-5.5 + sx, 34.0 + sy, 3.2)), 0.06, 6.4, tm, v=8)
    K.cyl("water tower tank", (wt.x, wt.y, 7.4), 1.6, 2.2, tm, v=32)
    K.sph("water tower roof", (wt.x, wt.y, 8.5), 1.6, tm, scale=(1, 1, 0.35), seg=24, ring=10)
    # THE FLY FACTORY at the end of the street: a long plant with stacks and its name across the front
    fq = W(7.5, 36.0, 0); fm = _mat("factory wall", "#D8D4CC", rough=0.7)
    fb = K.box("fly factory", (fq.x, fq.y, 4.0), (16.0, 9.0, 8.0), fm, bev=0.05); fb.rotation_euler = (0, 0, yc)
    for k in range(6):
        ob(f"fly factory window {k}", 1.0 + 2.6 * k, 31.45, 3.0, 1.6, 0.05, 1.2, _mat("factory window glass", "#2A3A48", rough=0.1, metal=0.3), bev=0.0)
    for k, dx in enumerate((2.0, 5.5, 13.0)):
        q = W(dx, 38.0, 0); K.cyl(f"fly factory stack {k}", (q.x, q.y, 9.0), 0.6, 18.0, _mat("stack steel", "#9AA2A8", rough=0.4, metal=0.6), v=16)
    K.board("fly factory sign", ["TEXAS FLY FACTORY"], tuple(W(7.5, 31.4, 6.6)), yc, w=9.0, h=1.1, col="#F4F2EC", ink="#16181C")
    # THE PLANE: low across the sky, left to right, a dark rain of flies falling out of its belly behind it
    pl = _E("drop plane"); pm = _mat("plane white", "#E8E8E4", rough=0.4, metal=0.3)
    LK.capsule("drop plane fuselage", (-1.6, 0, 0), (1.6, 0, 0), 0.32, pm, parent=pl)
    LK.box("drop plane wing", (0.2, 0, 0.05), (0.8, 5.2, 0.08), pm, bev=0.02, parent=pl)
    LK.box("drop plane tail", (-1.5, 0, 0.5), (0.5, 0.06, 0.8), pm, bev=0.02, parent=pl)
    LK.box("drop plane tailplane", (-1.5, 0, 0.2), (0.4, 1.8, 0.06), pm, bev=0.01, parent=pl)
    for sy in (-1.3, 1.3): LK.cyl(f"drop plane engine {sy}", (0.6, sy, -0.05), 0.18, 0.8, _mat("engine grey", "#6A6E72", rough=0.4), rot=(0, math.pi / 2, 0), v=14, parent=pl)
    P0 = W(7.0, 32.0, 9.0); P1 = W(-3.0, 6.0, 7.0)
    def ppos(t): return P0.lerp(P1, t)
    _lin_keys(pl, "location", lambda x: tuple(ppos(min(1.0, x / s.DUR))), s, step=2)
    dv = P1 - P0; pl.rotation_euler = (0, 0, math.atan2(dv.y, dv.x)); caused(s, pl)
    flies = []
    for k in range(9):                                       # each release falls in a widening curtain onto the town
        tr = 0.12 + 0.06 * k
        def rain(t, tr=tr):
            u = max(0.0, (t - tr) * s.DUR); src = ppos(tr)
            return src + Vector((0, 0, -min(src.z - 0.6, 2.2 * u))) + fh * (-0.4 * u)
        flies += swarm(s, f"rain {k}", 55, rain, 1.8, tr, seed=110 + k, sz=0.1, spread_from=ppos(tr), t_in=0.04, wob=1.5)
    # HIS UMBRELLA: snapped open over his head; the flies that reach him drum on it
    TU = 0.3
    um = _E("umbrella"); us = steel("umbrella steel", "#3A3A3E")
    LK.cyl("umbrella shaft", (0, 0, 0.48), 0.008, 0.98, us, v=8, parent=um)
    LK.capsule("umbrella handle", (0, 0, 0.0), (0, 0, -0.08), 0.014, _mat("umbrella handle", "#4A2A18", rough=0.5), parent=um)
    LK.capsule("umbrella handle hook", (0, 0, -0.08), (0.05, 0, -0.1), 0.014, _mat("umbrella handle", "#4A2A18", rough=0.5), parent=um)
    can = _E("umbrella canopy", parent=um); can.location = (0, 0, 0.94)
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.5, radius2=0.0, depth=0.2, location=(0, 0, 0))
    co = bpy.context.object; co.name = "umbrella canopy cloth"; co.data.materials.append(_mat("umbrella red", "#B8241E", rough=0.6)); co.parent = can
    for j in range(8):
        a_ = 2 * math.pi * (j + 0.5) / 8
        r_ = LK.cyl(f"umbrella rib {j}", (0.25 * math.cos(a_), 0.25 * math.sin(a_), -0.012), 0.005, 0.55, us, v=5, parent=can)
        r_.rotation_euler = (0, math.radians(115), a_)            # apex to rim, under the cloth
    LK.cyl("umbrella tip", (0, 0, 0.13), 0.008, 0.08, us, v=6, parent=can)
    s.act([(0.06, "step", his_step(s, 0.06, 0.18), 1.4)])          # he walks out into the street under it, then stands his ground
    UM = (0.25, 0.65, 0.22)                                  # hand out at his shoulder, clear of his big head; the long shaft puts the canopy over it
    s.handle(um, [(i / s.NF, s.hand_point("R", UM, i / s.NF)) for i in range(int(0.36 * s.NF))] + [(1.0, UM)], side="R", back=None, both=False, under=0.0, lead=0.3)
    top_ = s.hand_point("R", UM, 0.5) + Vector((0, 0, 0.98))
    flies += swarm(s, "drum", 18, lambda t: top_ + Vector((0, 0, 0.12 + 0.1 * abs(math.sin(9 * t)))), 0.32, 0.55, seed=140, sz=0.09, spread_from=top_ + Vector((0, 0, 2.5)), t_in=0.08, wob=1.8)
    s.act([(0.02, "look", ppos(0.2)), (0.05, "face", "worried"), (0.35, "look", ppos(0.5), 1.0), (0.4, "face", "alarmed"), (0.62, "look", top_, 1.0),
           (0.8, "look", s.C, 1.0), (0.82, "face", "wry")])
    nm = ["ground", "main street", "sidewalk", "main street house", "shade tree", "utility", "town church", "church steeple", "water tower", "fly factory", "drop plane", "rain", "umbrella", "drum", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("on a small Texas town's main street at noon, a plane comes from the fly factory at the end of the street and crosses low overhead, and a dark rain of sterile flies falls out of its belly over the roofs and the street; Data holds his umbrella over his head and the flies drum off it",
              flies + [pl], 0.12, 1.0, moves=flies + [pl])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
