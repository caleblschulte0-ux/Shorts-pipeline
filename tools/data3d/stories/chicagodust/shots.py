"""a dust storm swallowed Chicago (NWS Chicago, 16 May 2025: the first Dust Storm Warnings ever issued for the Chicago
metropolitan area; the last dust storm of this magnitude to hit Chicago was in the Dust Bowl of the early to mid 1930s;
near zero visibility on I-55. CBS: drivers pulled over. NBC: high winds blowing topsoil from recently tilled fields.
EHN: row-crop fields left bare). Five built places, one locked lens each: on a Loop office roof Data cranks the flag
down as a brown wall swallows the skyline; on the interstate shoulder he signals with a torch as the road vanishes in
brown; on a 1934 Dust Bowl farmstead a black roller buries the fence and hits him; in a spring field plowed bare the
clod in his hand crumbles and blows away behind a harrowing tractor; at the field edge he lifts a rooted seedling whose
roots hold its soil while the bare field streams away toward the far skyline."""
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX
import fx_vehicles as FXV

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



DUST = (0.56, 0.43, 0.29)              # the one colour of Illinois topsoil in the air, in every shot


def glassm(): return _mat("tower glass", "#34465A", rough=0.08, metal=0.55)


def tower(name, W, yc, x, y, w, d, h, wall, z0=-28.0, band=1.7):
    """an office tower standing up from the street far below the roof: a shaft with rows of dark glass on its faces"""
    q = W(x, y, 0); H = h - z0
    o = K.box(name, (q.x, q.y, z0 + H / 2), (w, d, H), wall, bev=0.05); o.rotation_euler = (0, 0, yc)
    g = glassm(); z = max(z0, -6.0) + 0.6; k = 0
    while z < h - 0.6:
        for face, (fx, fy, sx, sy) in enumerate(((0, -d / 2 - 0.02, w * 0.92, 0.04), (-w / 2 - 0.02, 0, 0.04, d * 0.92))):
            p = W(x + fx, y + fy, 0); b = K.box(f"{name} glass {k} {face}", (p.x, p.y, z), (sx, sy, band * 0.55), g, bev=0.0); b.rotation_euler = (0, 0, yc)
        z += band; k += 1
    p = W(x, y, 0); K.box(f"{name} crown", (p.x, p.y, h + 0.25), (w * 0.7, d * 0.7, 0.5), wall, bev=0.03).rotation_euler = (0, 0, yc)
    return o


def dust_wall(s, name, W, y0, y1, x=0.0, w=16.0, h=34.0, z=-10.0, dens=2.2, t0=0.0, t1=1.0, col=DUST, seed=0.0, keys=None, n=None):
    """the storm front: a towering brown WALL of soil, `w` wide across the lens, made of billowing columns shoulder
    to shoulder (one column reads as a tornado), that rolls in toward the lens from y0 to y1 between t0 and t1"""
    n = n or max(3, int(w / 7.0)); cw = w / n; vs = []
    for k in range(n):
        xx = x - w / 2 + cw * (k + 0.5); hh = h * (0.85 + 0.3 * ((k * 0.618 + seed) % 1.0)); yy = y0 + 3.0 * math.sin(k * 2.1 + seed)
        v = FX.gas(f"{name} {k}", tuple(W(xx, yy, z)), w=cw * 1.3, h_fire=0.3, h_smoke=hh, lean=(0.0, 0.0), seed=seed + k * 3.7, fire=0.0,
                   smoke_d=dens, smoke=col, rise=0.5, keys=keys or [(0.0, 0.8), (s.T(1.0), 1.0)], flame_d=0.0, spread=0.3, foot=0.02 * hh)
        p0 = v.location.copy(); off = W(xx, y1, z) - W(xx, y0, z)
        s.move(v, [(t0, p0, None), (t1, p0 + off, None)], by="wind", ease=False)
        v.visible_shadow = False; vs.append(v)
    caused(s, *vs)
    return vs


def pivot_grip(s, piv, loc_g, t0, t1, n=None):
    """his hand rides a point fixed on a turning part, keyed on every frame"""
    gk = []; n = n or max(8, int((t1 - t0) * s.NF))
    for j in range(n + 1):
        t = t0 + (t1 - t0) * j / n; s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()
        gk.append((t, piv.matrix_world @ loc_g))
    return gk


# ======================================================================================================= shot 1
def shot1():
    """late afternoon on a Chicago office roof, the Loop's towers all round: a brown wall of dust a hundred metres
    tall rolls in across the city and swallows the skyline tower by tower, while Data cranks the roof flag down its
    pole as fast as the winch turns"""
    s = D.Shot(globals(), "chicago_rooftop_dust_wall_skyline")
    s.sky("day", sun_az=-130)
    s.hero(u=0.22, height=0.14, face_v=0.24, cam_h=0.55, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    deck = FX.ph_mat("gravel_floor_02", scale=1.4, tint="#8C8780", name="roof gravel")
    ob("roof deck", 1.0, 0.0, -0.15, 16.0, 7.0, 0.3, deck, bev=0.0)
    par = wallcrete("parapet brick", "#8A5A48")
    ob("roof parapet", 1.0, 3.3, 0.35, 16.0, 0.3, 1.0, par, bev=0.02)
    ob("roof parapet cap", 1.0, 3.3, 0.88, 16.2, 0.4, 0.06, _mat("parapet cap", "#B8B2A6", rough=0.6), bev=0.01)
    hv = steel("rooftop unit steel", "#9EA2A4")
    ob("rooftop unit", -2.8, 2.0, 0.45, 1.6, 1.0, 0.9, hv, bev=0.04)
    for k, (x, y) in enumerate(((2.2, 1.4), (3.4, 2.4), (-1.6, 2.6), (4.6, 0.8))):       # the roof's own kit: vent stacks, a skylight, conduit
        ob(f"rooftop vent {k}", x, y, 0.18, 0.16, 0.16, 0.36, steel("vent steel", "#A6AAAC"), bev=0.02)
        ob(f"rooftop vent cap {k}", x, y, 0.39, 0.26, 0.26, 0.05, steel("vent steel", "#A6AAAC"), bev=0.01)
    ob("rooftop skylight", 3.0, 1.6, 0.12, 1.0, 0.7, 0.24, _mat("skylight frame", "#C8CCCE", rough=0.4, metal=0.5), bev=0.02)
    ob("rooftop skylight glass", 3.0, 1.6, 0.245, 0.9, 0.6, 0.01, glassm(), bev=0.0)
    for k, y in enumerate((0.9, 1.05)): ob(f"rooftop conduit {k}", 1.5, y, 0.03, 9.0, 0.05, 0.05, steel("conduit grey", "#8A8E90"), bev=0.01)
    for k in range(3): ob(f"rooftop unit fan {k}", -3.3 + 0.5 * k, 2.0, 0.92, 0.36, 0.36, 0.04, _mat("fan grille", "#2C3034", rough=0.5, metal=0.6), bev=0.0)
    # the Loop: towers of every height across the frame, nearest first
    walls = [wallcrete(f"tower stone {k}", c) for k, c in enumerate(("#B8AE9E", "#8E949A", "#C9C2B4", "#6E747A", "#A89A86"))]
    TW = [(-30, 60, 12, 12, 24), (-14, 75, 14, 14, 38), (2, 95, 12, 12, 52), (16, 62, 12, 13, 28), (30, 80, 14, 14, 44),
          (44, 66, 12, 12, 22), (58, 90, 16, 16, 56), (-44, 85, 14, 14, 32), (10, 120, 14, 14, 62), (72, 70, 12, 12, 30),
          (-22, 110, 12, 12, 46), (36, 115, 12, 12, 40), (24, 48, 10, 10, 30), (-8, 52, 10, 10, 26), (40, 56, 11, 11, 36)]
    tows = [tower(f"loop tower {k}", W, yc, x, y, w, d, h, walls[k % 5], z0=-40.0, band=3.2) for k, (x, y, w, d, h) in enumerate(TW)]
    K.cyl("water tank", tuple(W(-8.5, 9.0, 3.6)), 1.1, 2.2, _mat("water tank wood", "#6A4A32", rough=0.8), v=24)
    K.sph("water tank roof", tuple(W(-8.5, 9.0, 4.7)), 1.15, _mat("water tank roof", "#3A3230", rough=0.7), scale=(1, 1, 0.45), seg=24, ring=8)
    for dx in (-0.7, 0.7):
        for dy in (-0.7, 0.7): K.cyl("water tank leg", tuple(W(-8.5 + dx, 9.0 + dy, 1.2)), 0.06, 2.6, steel(), v=8)
    ob("neighbour roof", -8.5, 9.0, -0.4, 7.0, 6.0, 0.8, par, bev=0.02)
    # THE WALL: it rolls across the city toward the roof and eats the towers from the back
    wall = dust_wall(s, "fx dust wall", W, 175.0, 62.0, x=15.0, w=120.0, h=140.0, z=-40.0, dens=1.6, n=6, t0=0.0, t1=1.05, seed=1.0)
    # HIS flag: he cranks the halyard winch on the pole at his right hand and the flag comes down
    TG = 0.3; TE = 0.84
    s.act([(0.0, "step", (0.06, -0.14), 0.85)])          # he strides to the pole first; the crank keys are taken after it
    g0 = s.hand_point("R", (0.62, 0.52, -0.18), TG)
    s.sc.frame_set(D._F(s.T(TG))); bpy.context.view_layer.update()
    root = Vector((s.data.arm.matrix_world.translation.x, s.data.arm.matrix_world.translation.y, 0))
    out = Vector((g0.x - root.x, g0.y - root.y, 0)).normalized()
    pole = g0 + out * 0.13; pole.z = 0.0; R = 0.07
    pm = _mat("flagpole white", "#E6E6E2", rough=0.3, metal=0.4)
    K.cyl("flagpole", (pole.x, pole.y, 1.9), 0.035, 3.8, pm, v=12)
    K.cyl("flagpole foot", (pole.x, pole.y, 0.04), 0.12, 0.08, steel(), v=16)
    K.sph("flagpole ball", (pole.x, pole.y, 3.83), 0.06, _mat("flagpole ball", "#C8A24A", rough=0.3, metal=0.9), seg=12, ring=8)
    hub = Vector((pole.x, pole.y, g0.z - R * 0.5)) - out * 0.015         # the winch on the pole's face toward him
    bx = K.box("flag winch box", tuple(hub), (0.05, 0.08, 0.12), steel("winch steel", "#4A4E52"), bev=0.01); bx.rotation_euler = (0, 0, math.atan2(out.y, out.x))
    sh = K.cyl("flag winch shaft", tuple(hub - out * 0.06), 0.012, 0.09, steel(), rot=(0, math.pi / 2, 0), v=8); sh.rotation_euler = (0, math.pi / 2, math.atan2(out.y, out.x))
    piv = _E("flag winch crank", loc=tuple(g0 - Vector((0, 0, R * 0.5))))
    piv.rotation_euler = (0, 0, math.atan2(out.y, out.x))            # its local X along `out`: it turns about that axis
    loc_g = Vector((0.0, 0.0, R)); arm_ = K.box("flag winch crank arm", (0, 0, 0), (0.02, 0.02, R), steel(), bev=0.003); _P(arm_, piv); arm_.location = (0, 0, R / 2)
    kn = K.cyl("flag winch grip knob", (0, 0, 0), 0.016, 0.07, _mat("knob black", "#1A1A1C", rough=0.5), rot=(0, math.pi / 2, 0), v=10); _P(kn, piv); kn.location = (-0.05, 0, R)
    turns = 1.0
    for f in range(1, s.NF + 1):
        t = (f - 1) / s.NF; u = ease((t - TG) / (TE - TG)) if t > TG else 0.0
        piv.rotation_euler = (2 * math.pi * turns * u, 0, math.atan2(out.y, out.x)); piv.keyframe_insert("rotation_euler", frame=f)
    gk = pivot_grip(s, piv, loc_g, TG, TE)
    gk += [(TE + 0.03, gk[-1][1])]
    s.handle(_E("flag winch grip"), gk, side="R", back=None, both=False, under=0.0, lead=0.9)
    fl = _E("roof flag", loc=(pole.x, pole.y, 3.45))
    cl = K.box("roof flag cloth", (0, 0, 0), (0.9, 0.01, 0.56), _mat("flag chicago white", "#F2F2EE", rough=0.8), bev=0.0); _P(cl, fl); cl.location = (0.47, 0, 0)
    for zz in (-0.1, 0.1):
        st = K.box("roof flag stripe", (0, 0, 0), (0.9, 0.012, 0.07), _mat("flag chicago blue", "#5AAEE0", rough=0.8), bev=0.0); _P(st, fl); st.location = (0.47, 0, zz)
    for k in range(4):
        sr = K.box("roof flag star", (0, 0, 0), (0.07, 0.014, 0.07), _mat("flag chicago red", "#D8202A", rough=0.8), bev=0.0); _P(sr, fl); sr.location = (0.2 + 0.18 * k, 0, 0); sr.rotation_euler = (0, math.pi / 4, 0)
    for f in range(1, s.NF + 1):
        t = (f - 1) / s.NF; u = ease((t - TG) / (TE - TG)) if t > TG else 0.0
        fl.location = (pole.x, pole.y, 3.45 - 2.1 * u); fl.keyframe_insert("location", frame=f)
        fl.rotation_euler = (0.05 * math.sin(f * 0.9), 0.0, yc + math.pi + 0.35 * math.sin(f * 0.55) + 0.12 * math.sin(f * 1.7))
        fl.keyframe_insert("rotation_euler", frame=f)
    caused(s, piv, fl)
    # the halyard: off the winch drum, up to the sheave at the truck of the pole, and down to the flag's top corner
    hl = _mat("halyard rope", "#E8E4DA", rough=0.8)
    top = Vector((pole.x, pole.y, 3.76))
    s.tether("flag halyard up", tuple(hub - out * 0.03), tuple(top), r=0.006, m=hl, sag=0.0)
    s.tether("flag halyard down", tuple(top), fl, r=0.006, m=hl, sag=0.0, b_at=(0.02, 0, 0.28))
    s.dust(W(1.5, 2.0, 0.1), 0.7, w=3.0, h=1.0, dur=1.6, col=DUST, dens=0.8, seed=3)
    s.act([(0.02, "look", W(10.0, 80.0, 40.0)), (0.05, "face", "surprised"), (0.45, "look", pole + Vector((0, 0, 2.2))),
           (0.5, "face", "worried"), (0.74, "look", W(10.0, 70.0, 25.0), 1.0), (0.8, "face", "alarmed")])
    nm = ["roof", "rooftop", "loop tower", "water tank", "neighbour roof", "flagpole", "flag winch", "flag halyard", "roof flag", "fx "]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("late afternoon on a Chicago office roof among the Loop's towers: a brown wall of dust taller than the skyscrapers rolls across the city toward the roof and swallows the towers one after another; Data cranks the roof's winch and hauls the flag down its pole before it hits",
              tows + wall + [fl, piv], 0.05, 1.0, moves=wall + [fl, piv])
    return s.done()


# ======================================================================================================= shot 2
def shot2():
    """the interstate into Chicago at the moment the storm reaches it: Data on the shoulder beside his car with its
    hazards blinking, the stopped traffic in front of him with its brake lights on; the brown wall comes down the
    highway and swallows the cars one after another, their lights dying in it, while he waves his torch at the cars
    behind to stop, and it rolls over him"""
    s = D.Shot(globals(), "interstate55_shoulder_brown_out")
    s.sky("day", sun_az=-130)
    s.hero(u=0.3, height=0.3, face_v=0.3, cam_h=1.2, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("grass", area=(-30, 30, -6, 120), tint="#9A9468")
    A = W(2.6, -8.0); B = W(2.6, 170.0)
    FX.road(a=(A.x, A.y), b=(B.x, B.y), width=3.2, line=True, shoulders=0.8, seed=2, z=0.01, name="interstate north")
    A2 = W(-5.4, -8.0); B2 = W(-5.4, 170.0)
    FX.road(a=(A2.x, A2.y), b=(B2.x, B2.y), width=3.2, line=True, shoulders=0.8, seed=5, z=0.01, name="interstate south")
    med = _mat("median barrier", "#B4B0A6", rough=0.8)
    for k in range(40): ob(f"median barrier {k}", -1.4, -2.0 + 4.2 * k, 0.17, 0.22, 4.1, 0.34, med, bev=0.03)
    # light poles down the median
    pm = steel("light pole", "#7E8286")
    for k in range(16):
        q = W(-1.4, 4.0 + 8.0 * k, 0); K.cyl(f"light pole {k}", (q.x, q.y, 2.6), 0.05, 5.2, pm, v=10)
        ob(f"light pole arm {k}", -0.6, 4.0 + 8.0 * k, 5.15, 1.6, 0.08, 0.06, pm, bev=0.005)
    for k in range(10):
        q = W(6.2, 10.0 + 9.0 * k, 0); K.cyl(f"verge light pole {k}", (q.x, q.y, 2.6), 0.05, 5.2, pm, v=10)
        ob(f"verge light pole arm {k}", 5.4, 10.0 + 9.0 * k, 5.15, 1.6, 0.08, 0.06, pm, bev=0.005)
    # an overpass across both carriageways, billboards on the verge, the city's towers far up the road
    oc = wallcrete("overpass concrete", "#A8A49A")
    ob("overpass deck", -1.0, 30.0, 3.4, 26.0, 2.2, 0.6, oc, bev=0.05)
    ob("overpass parapet", -1.0, 29.0, 3.95, 26.0, 0.2, 0.5, oc, bev=0.02)
    for x in (-8.8, -1.4, 5.8):
        ob(f"overpass pier {x}", x, 30.0, 1.6, 0.6, 1.4, 3.2, oc, bev=0.04)
    gsm = _mat("sign green", "#1E6A3A", rough=0.5); wm = _mat("sign white", "#F0F0EA", rough=0.5)
    ob("overpass sign", 2.6, 28.85, 3.3, 3.0, 0.08, 1.0, gsm, bev=0.02)
    ob("overpass sign border", 2.6, 28.8, 3.3, 3.1, 0.04, 1.1, wm, bev=0.01)
    ob("overpass sign arrow", 2.6, 28.78, 3.05, 0.14, 0.04, 0.45, wm, bev=0.01)
    for k, (x, y, c) in enumerate(((8.0, 14.0, "#C8362A"), (9.0, 44.0, "#2A6AB0"), (-10.5, 22.0, "#E0A020"))):
        q = W(x, y, 0); K.cyl(f"billboard post {k}", (q.x, q.y, 2.2), 0.08, 4.4, pm, v=10)
        ob(f"billboard face {k}", x, y, 4.6, 3.6, 0.12, 1.8, _mat(f"billboard {c}", c, rough=0.6), bev=0.02)
        ob(f"billboard frame {k}", x, y + 0.08, 4.6, 3.8, 0.1, 2.0, _mat("billboard back", "#3A3E42", rough=0.6), bev=0.02)
    tw = wallcrete("far tower", "#7E8894")
    for k, (x, y, w_, h_) in enumerate(((-14, 150, 8, 40), (-4, 165, 9, 62), (6, 155, 8, 48), (16, 170, 10, 75), (26, 150, 8, 36), (-24, 160, 9, 52))):
        tower(f"far tower {k}", W, yc, x, y, w_, w_, h_, tw, z0=0.0, band=3.0)
    for k in range(14):
        q = W(-16.0 + (k % 7) * 1.2 - 3, 6.0 + 7.0 * k, 0)
        K.sph(f"verge tree {k}", (q.x - 4, q.y, 1.6), 1.2, _mat("tree green dusty", "#5E6A3E", rough=0.9), scale=(1, 1, 1.2), seg=12, ring=8)
    # the stopped traffic, tails to him, brake lights on
    cars = []
    for k, (x, y, kind) in enumerate(((2.0, 6.0, "suv"), (3.3, 9.5, "hatch"), (2.0, 13.0, "pickup"), (3.3, 17.0, "van"), (2.0, 22.0, "hatch"),
                                      (3.3, 27.0, "suv"), (2.0, 33.0, "hatch"), (3.3, 40.0, "pickup"), (2.0, 48.0, "suv"), (3.3, 56.0, "hatch"))):
        c = FXV.car(f"stopped car {k}", tuple(W(x, y, 0)), yaw=facing(fh), kind=kind, lights=True, brake=True, seed=10 + k, power=40.0)
        cars.append(c["root"])
    for k, (x, y, c) in enumerate(((3.3, 13.0, "#D8D8D4"), (2.0, 19.0, "#C84A2A"), (3.3, 31.0, "#2A5A9A"))):
        tk = FXV.truck(f"semi truck {k}", tuple(W(x, y, 0)), yaw=facing(fh), col="#C8CACB", body_col=c, lights=True, seed=60 + k)
        cars.append(tk["root"] if isinstance(tk, dict) else tk)
    # oncoming traffic on the far side, headlights on in the gloom
    for k, (x, y) in enumerate(((-4.6, 20.0), (-6.0, 34.0), (-4.6, 52.0))):
        c = FXV.car(f"oncoming car {k}", tuple(W(x, y, 0)), yaw=facing(-fh), kind="hatch", lights=True, seed=30 + k, power=80.0)
        cars.append(c["root"])
    # HIS car on the shoulder ahead of him, hazards blinking
    mine = FXV.car("his car", tuple(W(0.55, 2.6, 0)), yaw=facing(fh), kind="hatch", col="#2E5E8E", lights=False, seed=4)
    hz = emissive("hazard amber", "#FFA01E", 0.0)
    # the hazards ARE his car's own tail lamps: their lenses wear the blinking amber
    hzl = list(mine["tail"])
    for o in hzl:
        o.data.materials.clear(); o.data.materials.append(hz)
    blink = []
    t = 0.0
    while t < 1.0:
        blink += [(t, 1.0), (t + 0.06, 1.0), (t + 0.065, 0.0), (t + 0.12, 0.0), (t + 0.125, 1.0)]; t += 0.12
    b = hz.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f in range(1, s.NF + 1):
        x = (f - 1) / D.FPS; b.default_value = 9.0 if int(x / 0.5) % 2 == 0 else 0.0; b.keyframe_insert("default_value", frame=f)
        for fc in hz.node_tree.animation_data.action.fcurves if hz.node_tree.animation_data and hasattr(hz.node_tree.animation_data.action, "fcurves") else []:
            pass
    caused(s, *hzl)
    # THE WALL comes down the highway at them
    wall = dust_wall(s, "fx dust wall", W, 110.0, 7.0, x=0.0, w=40.0, h=42.0, z=-4.0, dens=1.6, t0=0.0, t1=1.0, seed=7.0)
    for k, (x, y, tt) in enumerate(((3.0, 12.0, 0.6), (1.0, 6.0, 0.75), (-1.0, 3.0, 0.85))):
        s.dust(W(x, y, 0.1), tt, w=3.0, h=1.6, dur=1.8, col=DUST, dens=1.0, seed=20 + k)
    # an overhead sign gantry across the northbound lanes, near
    gsm2 = _mat("gantry sign green", "#1E6A3A", rough=0.5)
    for x in (0.6, 4.6):
        q = W(x, 11.0, 0); K.cyl(f"sign gantry post {x}", (q.x, q.y, 2.3), 0.08, 4.6, pm, v=10)
    ob("sign gantry beam", 2.6, 11.0, 4.5, 4.4, 0.16, 0.2, pm, bev=0.01)
    ob("sign gantry board", 2.0, 10.9, 3.9, 2.4, 0.08, 1.1, gsm2, bev=0.02)
    ob("sign gantry board 2", 3.9, 10.9, 3.9, 1.3, 0.08, 1.1, gsm2, bev=0.02)
    for j in range(3):
        ob(f"sign gantry line {j}", 2.0, 10.84, 4.2 - 0.28 * j, 1.8 - 0.4 * j, 0.03, 0.1, _mat("sign white", "#F0F0EA", rough=0.5), bev=0.005)
    # and as its front reaches him the whole road browns out round him: the cars, the poles, the sky
    bo_ = FX.gas("fx brown out dust", tuple(W(1.0, 4.0, -1.0)), w=9.0, h_fire=0.3, h_smoke=12.0, lean=(0.0, 0.0), seed=3.0, fire=0.0, smoke_d=0.5,
                 smoke=DUST, rise=0.4, keys=[(0.0, 0.0), (s.T(0.68), 0.0), (s.T(1.0), 1.0)], flame_d=0.0, spread=0.3, foot=0.1, grow=True)
    bo_.visible_shadow = False; caused(s, bo_); wall = wall + [bo_]
    # HIS torch: up and waving at the cars behind him to stop
    tor = _E("torch")
    tm = _mat("torch body", "#E2B22A", rough=0.4)
    tb = K.cyl("torch barrel", (0, 0, 0), 0.025, 0.16, tm, rot=(math.pi / 2, 0, 0), v=14); _P(tb, tor); tb.location = (0, 0.04, 0)
    tl = K.cyl("torch lens", (0, 0, 0), 0.03, 0.01, emissive("torch lens", "#FFF4D6", 6.0), rot=(math.pi / 2, 0, 0), v=14); _P(tl, tor); tl.location = (0, 0.125, 0)
    bl = bpy.data.lights.new("torch beam", 'SPOT'); bl.energy = 300.0; bl.spot_size = math.radians(30); bl.spot_blend = 0.4; bl.color = (1.0, 0.95, 0.85)
    bo = bpy.data.objects.new("torch beam", bl); bpy.context.collection.objects.link(bo); _P(bo, tor); bo.location = (0, 0.13, 0); bo.rotation_euler = (-math.pi / 2, 0, 0)
    tor.rotation_euler = (0, 0, yc + math.pi)              # it shines back down the road toward the lens: at the cars behind
    keys = [(0.0, (0.3, 0.6, 0.0)), (0.25, (0.2, 0.85, 0.45)), (0.42, (0.3, 0.8, 0.15)), (0.58, (0.2, 0.85, 0.45)), (0.72, (0.3, 0.8, 0.15)), (1.0, (0.3, 0.8, 0.15))]
    s.act([(0.6, "turn", 0, 1.0)])          # he turns to the cars behind him; the torch keys after it follow the turn
    s.handle(tor, keys, side="R", back=None, both=False)
    s.act([(0.02, "look", W(2.5, 40.0, 3.0), 1.0), (0.05, "face", "alarmed"), (0.3, "look", s.C, 1.0), (0.32, "face", "worried"),
           (0.66, "face", "alarmed")])
    caused(s, tor)
    s.shake(0.86, amp=0.02, dur=0.6)
    nm = ["interstate", "median", "light pole", "sign gantry", "semi truck", "overpass", "billboard", "far tower", "verge tree", "stopped car", "oncoming car", "his car", "torch", "fx ", "grass"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("on the interstate into Chicago a towering brown wall of dust comes down the highway and swallows the stopped traffic car by car, their red brake lights dying in it, until it rolls over Data on the shoulder beside his car with its hazards blinking; he waves his torch at the cars behind",
              cars + wall + [tor], 0.05, 1.0, moves=wall + [tor])
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """April 1934, a Dust Bowl farmstead on the plains under a sepia sky: a farmhouse and a red barn already half
    buried in drifted dirt, the fence line sinking under it, a windmill spinning hard in the gale. A black roller of
    dust a hundred metres high comes over the farm; Data hauls the windmill's brake lever down and the wheel stops
    as the drifts climb the fence and the barn wall, and the roller swallows the farm and hits him"""
    s = D.Shot(globals(), "dust_bowl_1934_farmstead_buried")
    s.sky("sunset", sun_az=-60)
    s.hero(u=0.24, height=0.15, face_v=0.24, cam_h=0.7, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    zf = lambda x, y: (0.08 * FX.fbm(x * 0.2, y * 0.2, 3) + 0.05 * math.sin(y * 4.2 + 0.6 * x + 0.8 * math.sin(x * 0.7))
                       + (0.5 * math.exp(-((x - 6) ** 2) / 30.0) if y > 6 else 0.0))
    s.ground("sand", area=(-40, 40, -6, 120), zfn=zf, tint="#A88A66", step=0.2)
    # the yard is half buried: a walking plow, a pail, a wagon wheel and fallen fence posts poke out of the drift
    rust = _mat("rusted iron", "#5A3A26", rough=0.8, metal=0.4); wood = _mat("grey weathered wood", "#7A6E60", rough=0.9)
    for k, (x, y, a_) in enumerate(((-1.6, 2.2, 0.4), (1.8, 2.8, -0.6), (-2.8, 3.6, 1.1), (2.9, 1.6, 0.2), (0.6, 4.2, -1.2))):
        q = W(x, y, 0.06); po = K.box(f"yard fallen post {k}", (q.x, q.y, q.z), (1.4, 0.12, 0.12), wood, bev=0.01); po.rotation_euler = (0.1, 0.15, yc + a_)
    q = W(-2.2, 2.9, 0.0); wh = K.cyl("yard wagon wheel", (q.x, q.y, 0.3), 0.45, 0.06, wood, v=24); wh.rotation_euler = (1.2, 0, yc + 0.5)
    for j in range(6):
        sp = K.box("yard wagon wheel spoke", (q.x, q.y, 0.3), (0.86, 0.04, 0.04), rust, bev=0.0); sp.rotation_euler = (1.2, j * 0.52, yc + 0.5)
    q = W(2.3, 3.4, 0.05); K.cyl("yard pail", (q.x, q.y, 0.12), 0.14, 0.24, rust, v=16).rotation_euler = (0.9, 0.2, yc)
    q = W(1.2, 2.0, 0.1); pw = K.box("yard plow beam", (q.x, q.y, 0.15), (1.2, 0.08, 0.08), rust, bev=0.01); pw.rotation_euler = (0, 0.25, yc - 0.4)
    for j in (-1, 1):
        hd = K.box("yard plow handle", (q.x + 0.4 * j * rt.x, q.y + 0.4 * j * rt.y, 0.35), (0.04, 0.7, 0.04), wood, bev=0.0); hd.rotation_euler = (0.7, 0, yc - 0.4)
    for k in range(14):
        q = W(-5.0 + 0.8 * k, 1.2 + 2.6 * ((k * 5) % 3), 0.0)
        for j in range(4):
            t_ = K.box("yard dead grass", (q.x + 0.06 * j, q.y, 0.08), (0.012, 0.012, 0.18), _mat("dead grass", "#9A845E", rough=0.9), bev=0.0); t_.rotation_euler = (0.3 * math.sin(j + k), 0.4 * math.cos(j * 2 + k), 0)
    hs = FX.house("farmhouse", tuple(W(-3.5, 10.0, 0)), yaw=yc + 0.3, w=4.2, d=3.6, storeys=1, wall="#D8CCB0", roof="#5A4A3E", seed=11, weather=0.9)
    bn = FX.house("barn", tuple(W(5.0, 13.0, 0)), yaw=yc - 0.2, w=6.0, d=5.0, storeys=1, base=0.3, wall="#8E3A2A", roof="#4A4038", seed=12, weather=0.95, pitch=48)
    sand = FX.ph_mat("sand_01", scale=2.0, tint="#B4966E", name="drift sand", bump=1.2)
    drifts = []
    for k, (x, y, rx, ry, rz, g0_) in enumerate(((-3.5, 7.8, 3.4, 1.3, 1.0, 0.45), (5.0, 10.6, 4.0, 1.4, 1.1, 0.45), (-1.0, 4.8, 6.0, 0.7, 0.55, 0.2),
                                                (3.0, 5.0, 4.0, 0.7, 0.5, 0.2), (9.0, 8.0, 4.0, 1.6, 0.8, 0.3), (-9.0, 9.0, 4.0, 1.6, 0.8, 0.3))):
        m_ = K.sph(f"drift {k}", tuple(W(x, y, 0)), 1.0, sand, scale=(rx, ry, rz * g0_), seg=28, ring=12)
        m_.rotation_euler = (0, 0, yc)
        for t, gz in ((0.0, g0_), (0.35, g0_ + 0.25 * (1 - g0_)), (1.0, 1.0)):
            m_.scale = (rx, ry, rz * gz); m_.keyframe_insert("scale", frame=D._F(s.T(t)))
        drifts.append(m_)
    caused(s, *drifts)
    # dead trees, hay bales and a stock tank in the yard
    bark = _mat("dead bark", "#4A3C30", rough=0.9)
    for k, (x, y, h_) in enumerate(((-8.0, 10.0, 4.0), (-11.0, 16.0, 5.0), (10.5, 12.0, 4.5), (12.0, 22.0, 5.5), (-6.0, 22.0, 4.5))):
        q = W(x, y, 0); K.cyl(f"dead tree {k}", (q.x, q.y, h_ / 2), 0.12, h_, bark, v=8)
        for j in range(4):
            a = j * 1.6 + k; br = K.cyl(f"dead tree {k} branch {j}", (q.x + 0.5 * math.cos(a), q.y + 0.5 * math.sin(a), h_ * (0.6 + 0.1 * j)), 0.04, 1.4, bark, v=6)
            br.rotation_euler = (0.9 * math.sin(a), 0.9 * math.cos(a), 0)
    # two big cottonwoods, killed by the drought, spread bare branches up against the oncoming roller
    for k, (x, y, h_) in enumerate(((-2.4, 5.5, 7.5), (6.8, 8.0, 9.0), (-0.5, 24.0, 12.0), (2.2, 15.0, 13.0), (4.8, 26.0, 15.0))):
        q = W(x, y, 0); K.cyl(f"dead tree big {k}", (q.x, q.y, h_ * 0.35), 0.22, h_ * 0.7, bark, v=10)
        for j in range(7):
            a = j * 0.9 + 0.4 * k; L = h_ * (0.35 - 0.02 * j); z0 = h_ * (0.45 + 0.06 * j); tilt = 0.55 + 0.08 * (j % 3)
            d = Vector((math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)))
            c = Vector((q.x, q.y, z0)) + d * (L / 2)
            br = K.cyl(f"dead tree big {k} branch {j}", tuple(c), 0.07, L, bark, v=6); br.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
            tip = Vector((q.x, q.y, z0)) + d * L
            for i in range(3):
                b_ = a + (i - 1) * 0.7; t2 = tilt * 0.6
                e = Vector((math.cos(b_) * math.sin(t2), math.sin(b_) * math.sin(t2), math.cos(t2))); l2 = L * 0.5
                tw_ = K.cyl(f"dead tree big {k} twig {j} {i}", tuple(tip + e * (l2 / 2) - d * 0.2), 0.03, l2, bark, v=5); tw_.rotation_euler = e.to_track_quat("Z", "Y").to_euler()
    # a telephone line sagging across the yard
    for k in range(5):
        q = W(-7.0 + 4.0 * k, 8.0 + 3.0 * k, 0); K.cyl(f"phone pole {k}", (q.x, q.y, 3.6), 0.1, 7.2, bark, v=8)
        ob(f"phone pole arm {k}", -7.0 + 4.0 * k, 8.0 + 3.0 * k, 6.8, 1.4, 0.08, 0.08, bark, bev=0.0)
    hay = _mat("hay bale", "#B89A5A", rough=0.9)
    for k, (x, y) in enumerate(((1.6, 6.8), (2.4, 7.1), (-5.8, 6.4), (7.2, 6.6))):
        q = W(x, y, 0.35); K.cyl(f"hay bale {k}", tuple(q), 0.38, 0.7, hay, rot=(math.pi / 2, 0, yc + 0.3 * k), v=20)
    # the fence line along the drifts, posts going under
    wood = _mat("old fence wood", "#6E5A44", rough=0.9)
    for k in range(16):
        x = -8.0 + 1.1 * k; q = W(x, 4.4, 0); K.cyl(f"fence post {k}", (q.x, q.y, 0.35), 0.04, 0.7, wood, v=8)
    for zz in (0.25, 0.5):
        ob(f"fence wire {zz}", 0.25, 4.4, zz, 16.5, 0.012, 0.012, _mat("fence wire", "#3A3632", rough=0.5, metal=0.5), bev=0.0)
    # an old truck abandoned in the yard, buried to its axles
    tr = FXV.car("old truck", tuple(W(-0.5, 5.8, -0.15)), yaw=yc + 1.2, kind="pickup", col="#3A4A3A", lights=False, seed=21, dirt=1.0)
    # the windmill in the yard spins flat out in the gale until the roller takes it
    gm = steel("windmill galvanised", "#8C9094"); base = W(3.2, 9.0, 0); TH = 5.5
    for sx in (-1, 1):
        for sy in (-1, 1):
            K.cyl(f"windmill leg {sx} {sy}", tuple(base + rt * (0.45 * sx) + fh * (0.45 * sy) + Vector((0, 0, TH / 2))), 0.03, TH, gm, v=8)
    for zz in (1.5, 3.0, 4.5):
        K.box(f"windmill brace {zz}", (base.x, base.y, zz), (0.9, 0.9, 0.03), gm, bev=0.0).rotation_euler = (0, 0, yc)
    hub = _E("windmill wheel", loc=(base.x, base.y, TH + 0.5))
    for k in range(16):
        bl_ = K.box(f"windmill blade {k}", (0, 0, 0), (0.18, 0.012, 0.85), _mat("windmill blade", "#B8B2A6", rough=0.5, metal=0.4), bev=0.0)
        _P(bl_, hub); a_ = 2 * math.pi * k / 16; bl_.location = (0.7 * math.sin(a_), -0.05, 0.7 * math.cos(a_)); bl_.rotation_euler = (0, a_, 0)
    tail = K.box("windmill tail vane", (0, 0, 0), (0.02, 1.4, 0.6), gm, bev=0.0); _P(tail, hub); tail.location = (0, 1.0, 0)
    spin = 0.0; yh = math.atan2(fh.y, fh.x) - math.pi / 2 + 0.5
    for f in range(1, s.NF + 1):
        spin += 8.0 / D.FPS; hub.rotation_euler = (0, spin, yh); hub.keyframe_insert("rotation_euler", frame=f)
    piv = None
    # THE BLACK ROLLER comes over the farm and hits him
    wall = dust_wall(s, "fx black roller dust", W, 100.0, 10.0, x=0.0, w=80.0, h=40.0, z=-5.0, dens=1.3, t0=0.0, t1=1.0, col=(0.34, 0.23, 0.14), seed=4.0, n=7)
    for k, (x, y, tt) in enumerate(((-3.0, 6.0, 0.55), (2.0, 3.0, 0.7), (0.5, 1.0, 0.84))):
        s.dust(W(x, y, 0.1), tt, w=3.0, h=1.4, dur=1.8, col=DUST, dens=1.0, seed=40 + k)
    s.shake(0.86, amp=0.025, dur=0.6)
    s.act([(0.02, "look", W(0.0, 60.0, 20.0)), (0.04, "face", "alarmed"), (0.3, "step", (0.0, -0.16), 0.9), (0.55, "look", W(0.0, 20.0, 6.0)),
           (0.6, "face", "alarmed"), (0.62, "whoa", None, 1.2)])
    nm = ["farmhouse", "barn", "drift", "fence", "old truck", "windmill", "dead tree", "phone pole", "hay bale", "yard", "fx ", "sand"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("April 1934 on a Dust Bowl farm under a sepia sky: a farmhouse and a red barn half buried in drifted dirt, the drifts climbing the fence and the barn wall; a black roller of dust a hundred metres high rolls over the farm and swallows the farm, its windmill still spinning, and hits Data, who staggers back with his arm up as the drifts climb over his boots",
              drifts + wall + [hub], 0.05, 1.0, moves=wall + [hub])
    return s.done()


def furrows(x, y):
    """a field plowed bare: straight ridges and furrows running away from the lens"""
    return 0.06 * math.sin(x * 9.0) + 0.02 * FX.fbm(x * 0.6, y * 0.6, 7)


def tractor(name, W, yc, x, y):
    """a green farm tractor pulling a disc harrow: big rear wheels, small fronts, a cab, an exhaust stack"""
    root = _E(name, loc=tuple(W(x, y, 0))); root.rotation_euler = (0, 0, yc)
    gr = _mat("tractor green", "#2E7A3A", rough=0.4); yl = _mat("tractor yellow", "#E2B42A", rough=0.4)
    bk = _mat("tractor tyre", "#161616", rough=0.85); gl = _mat("tractor glass", "#2A3A44", rough=0.1)
    LK.box(name + " body", (0.0, 0.0, 0.72), (1.6, 0.6, 0.5), gr, bev=0.06, parent=root)
    LK.box(name + " hood", (0.55, 0.0, 0.9), (0.9, 0.5, 0.3), gr, bev=0.06, parent=root)
    LK.box(name + " grille", (1.0, 0.0, 0.8), (0.04, 0.44, 0.34), _mat("grille dark", "#222222", rough=0.5), bev=0.01, parent=root)
    LK.box(name + " cab roof", (-0.45, 0.0, 1.9), (0.9, 0.9, 0.06), gr, bev=0.02, parent=root)
    for sx in (-1, 1):
        for sy in (-1, 1): LK.box(name + " cab post", (-0.45 + 0.42 * sx, 0.42 * sy, 1.4), (0.04, 0.04, 1.0), bk, bev=0.0, parent=root)
    LK.box(name + " cab glass", (-0.45, 0.0, 1.45), (0.86, 0.86, 0.85), gl, bev=0.02, parent=root)
    LK.cyl(name + " exhaust", (0.7, 0.18, 1.35), 0.035, 0.6, _mat("exhaust black", "#1A1A1A", rough=0.4, metal=0.6), v=10, parent=root)
    wheels = []
    for (wx, r, wd) in ((-0.5, 0.62, 0.32), (0.75, 0.32, 0.18)):
        for sy in (-1, 1):
            wh = _E(f"{name} wheel {wx} {sy}", parent=root); wh.location = (wx, sy * 0.48, r)
            t_ = K.cyl(name + " tyre", (0, 0, 0), r, wd, bk, rot=(math.pi / 2, 0, 0), v=28); _P(t_, wh)
            h_ = K.cyl(name + " hub", (0, 0, 0), r * 0.55, wd + 0.02, yl, rot=(math.pi / 2, 0, 0), v=20); _P(h_, wh)
            wheels.append((wh, r))
    # the disc harrow it drags
    LK.box(name + " hitch", (-1.4, 0.0, 0.35), (0.9, 0.06, 0.06), yl, bev=0.01, parent=root)
    LK.box(name + " harrow bar", (-1.9, 0.0, 0.3), (0.1, 2.4, 0.08), yl, bev=0.01, parent=root)
    for k in range(9):
        d_ = K.cyl(name + " harrow disc", (0, 0, 0), 0.2, 0.02, steel("disc steel", "#8A8E92"), rot=(math.pi / 2 - 0.3, 0, 0), v=18); _P(d_, root); d_.location = (-1.95, -1.1 + 0.275 * k, 0.17)
    return root, wheels


# ======================================================================================================= shot 4
def shot4():
    """spring 2025 on the Illinois farmland south of the city: a field plowed bare for planting, furrows to the
    horizon, grain bins and a farmstead far off. A tractor drags a disc harrow across the field behind Data, leaving
    a trail of loose dust; the wind rises; in his hand the clod he picked up crumbles to powder and blows off his palm,
    and the bare furrows start to smoke with dust all round him"""
    s = D.Shot(globals(), "illinois_spring_field_plowed_bare")
    s.sky("day", sun_az=-60)
    s.hero(u=0.32, height=0.3, face_v=0.42, cam_h=0.9, yaw=26)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("mud", area=(-40, 40, -6, 140), zfn=furrows, tint="#8C6C4C", step=0.09)
    # clods the disc turned up, scattered over the furrows all the way to him
    cl = FX.ph_mat("brown_mud", scale=6.0, tint="#9A7854", name="field clod", bump=1.5)
    for k in range(90):
        x = -6.0 + 12.0 * ((k * 0.618) % 1.0); y = 0.8 + 14.0 * ((k * 0.381) % 1.0) ** 1.4
        if abs(x) < 0.7 and y < 1.4: continue
        r = 0.05 + 0.07 * ((k * 0.73) % 1.0) * (1 + y / 10)
        K.sph(f"field clod {k}", tuple(W(x, y, r * 0.3)), r, cl, scale=(1.2, 1.0, 0.6), seg=10, ring=6)
    # far off: the farmstead, grain bins, a line of trees
    bins = _mat("grain bin steel", "#C8CCCE", rough=0.35, metal=0.8)
    for k, (x, y, r, h) in enumerate(((-12, 50, 2.6, 7.0), (-6.5, 52, 3.0, 8.5), (-1, 50, 2.6, 7.0))):
        q = W(x, y, 0); K.cyl(f"grain bin {k}", (q.x, q.y, h / 2), r, h, bins, v=32)
        K.sph(f"grain bin roof {k}", (q.x, q.y, h), r, bins, scale=(1, 1, 0.35), seg=32, ring=8)
    FX.house("far farmhouse", tuple(W(8.0, 52.0, 0)), yaw=yc, w=5.0, d=4.0, storeys=2, wall="#E8E2D6", roof="#3A3A3E", seed=41)
    q = W(20.0, 60.0, 0); K.cyl("silo", (q.x, q.y, 6.0), 2.2, 12.0, _mat("silo concrete", "#B8B0A0", rough=0.7), v=28)
    K.sph("silo dome", (q.x, q.y, 12.0), 2.2, _mat("silo dome", "#8A8E92", rough=0.4, metal=0.7), scale=(1, 1, 0.6), seg=28, ring=8)
    for k in range(22):
        q = W(-30.0 + 3.0 * k, 90.0 + 4.0 * math.sin(k), 0)
        K.sph(f"far tree {k}", (q.x, q.y, 3.0), 2.6, _mat("tree green", "#4A5E32", rough=0.9), scale=(1, 1, 1.25), seg=12, ring=8)
    pm = _mat("pole wood", "#5A4A3A", rough=0.9)
    for k in range(7):
        q = W(-12.0 + 0.0 * k, 10.0 + 14.0 * k, 0); K.cyl(f"power pole {k}", (q.x, q.y, 3.5), 0.1, 7.0, pm, v=8)
        ob(f"power pole arm {k}", -12.0, 10.0 + 14.0 * k, 6.6, 1.6, 0.1, 0.1, pm, bev=0.0)
    # a shelterbelt of tall cottonwoods and a concrete grain elevator stand against the oncoming wall
    for k in range(9):
        q = W(2.0 + 3.6 * k, 30.0 + 3.0 * math.sin(1.3 * k), 0); hh = 9.0 + 2.0 * math.sin(2.1 * k)
        K.cyl(f"shelterbelt trunk {k}", (q.x, q.y, hh * 0.3), 0.3, hh * 0.6, _mat("trunk", "#4A3A2C", rough=0.9), v=8)
        for j in range(3):
            K.sph(f"shelterbelt tree {k} {j}", (q.x + 0.9 * math.cos(2.1 * j + k), q.y + 0.6 * math.sin(2.1 * j), hh * (0.62 + 0.14 * j)), 2.0 - 0.3 * j,
                  _mat("cottonwood", "#556B34" if j % 2 else "#465C2C", rough=0.9), scale=(1, 1, 1.2), seg=12, ring=8)
    el = wallcrete("grain elevator", "#C4BCAE")
    q = W(-9.0, 40.0, 0)
    for j in range(4): K.cyl(f"grain elevator tank {j}", (q.x + 2.4 * j * rt.x, q.y + 2.4 * j * rt.y, 11.0), 1.2, 22.0, el, v=24)
    ob("grain elevator head house", -6.0, 40.0, 24.0, 4.0, 3.0, 5.0, el, bev=0.05)
    # THE TRACTOR crosses the field behind him dragging the harrow, a trail of dust boiling up behind it
    for k in range(12):
        q = W(-3.0 + 1.6 * k, 16.0, 0); K.cyl(f"field fence post {k}", (q.x, q.y, 0.45), 0.05, 0.9, pm, v=8)
    ob("field fence wire", 6.0, 16.0, 0.7, 19.0, 0.015, 0.015, _mat("fence wire", "#3A3632", rough=0.5, metal=0.5), bev=0.0)
    pk = FXV.car("farm pickup", tuple(W(-6.5, 14.0, 0)), yaw=facing(rt), kind="pickup", col="#8A2A22", lights=False, seed=44)
    for k in range(10):
        q = W(14.0 + 2.5 * (k % 5), 26.0 + 5.0 * (k // 5), 0)
        K.sph(f"farm tree {k}", (q.x, q.y, 2.4), 2.0, _mat("tree green", "#4A5E32", rough=0.9), scale=(1, 1, 1.3), seg=12, ring=8)
    trc, wheels = tractor("tractor", W, yc, -5.0, 6.0)
    p0 = trc.location.copy(); p1 = W(4.5, 6.0, 0)
    s.move(trc, [(0.0, p0, None), (1.0, p1, None)], by="self", ease=False)
    dist = (p1 - p0).length
    for wh, r in wheels:
        for f in range(1, s.NF + 1):
            t = (f - 1) / s.NF; wh.rotation_euler = (0, dist * t / r, 0); wh.keyframe_insert("rotation_euler", frame=f)
    for k in range(6):
        t = 0.08 + 0.15 * k; q = p0.lerp(p1, t) - (p1 - p0).normalized() * 2.2
        s.dust(q + Vector((0, 0, 0.1)), t, w=3.0, h=5.0, dur=2.8, col=DUST, dens=2.4, seed=50 + k)
    caused(s, trc)
    # far off, the wind is already lifting whole fields into the sky
    far = dust_wall(s, "fx far blowing field", W, 85.0, 58.0, x=4.0, w=90.0, h=34.0, z=-4.0, dens=0.9, t0=0.0, t1=1.0, seed=12.0, n=7)
    # the bare furrows start to smoke as the wind rises
    for k, (x, y, tt) in enumerate(((-2.0, 4.0, 0.45), (2.5, 6.0, 0.55), (1.0, 2.2, 0.65), (-3.5, 7.5, 0.7), (4.0, 3.0, 0.78))):
        s.dust(W(x, y, 0.05), tt, w=2.6, h=1.2, dur=2.0, col=DUST, dens=2.0, seed=60 + k)
    # HIS clod: he holds it up to look at it, it crumbles to powder and blows off his palm
    clod = _E("soil clod")
    soil = FX.ph_mat("brown_mud", scale=6.0, tint="#B08A62", name="clod soil", bump=1.5)
    for k, (dx, dy, dz, r) in enumerate(((0, 0, 0, 0.07), (0.04, 0.015, 0.015, 0.045), (-0.035, -0.015, 0.02, 0.042), (0.0, 0.03, -0.02, 0.045))):
        c_ = K.sph(f"soil clod lump {k}", (0, 0, 0), r, soil, scale=(1, 0.9, 0.8), seg=14, ring=8); _P(c_, clod); c_.location = (dx, dy, dz)
    TC = 0.5
    s.act([(0.66, "turn", 0, 1.0)])          # he turns to the field smoking behind him; the palm keys after it follow the turn
    s.handle(clod, [(0.0, (0.5, 0.45, -0.45)), (0.3, (0.75, 0.5, -0.15)), (TC, (0.75, 0.5, -0.15)), (0.64, (0.75, 0.5, -0.15)), (1.0, (0.6, 0.5, -0.25))], side="R", back=None, both=False)
    s.appear(clod, 0.64, False)                          # blown off his palm: nothing left in it when his hand drops
    s.act([(0.02, "look", clod, 1.0), (0.04, "face", "worried"), (0.52, "face", "surprised"),
           (0.74, "face", "worried")])
    for f in range(1, s.NF + 1):
        t = (f - 1) / s.NF; k_ = 1.0 if t < TC else max(0.02, 1 - (t - TC) / 0.12)
        clod.scale = (k_, k_, k_); clod.keyframe_insert("scale", frame=f)
    s.sc.frame_set(D._F(s.T(TC))); bpy.context.view_layer.update(); hp = clod.matrix_world.translation.copy()
    s.dust(hp + Vector((0, 0, -0.02)), TC, w=0.6, h=0.8, dur=1.8, col=DUST, dens=3.5, seed=70)
    s.debris(hp, 14, TC, soil, speed=0.9, size=(0.006, 0.014), seed=71, spread=0.7, up=0.2, ground_z=0.0)
    caused(s, clod)
    nm = ["grain bin", "field clod", "grain elevator", "shelterbelt", "far farmhouse", "silo", "far tree", "farm tree", "field fence", "farm pickup", "power pole", "tractor", "soil clod", "fx ", "debris", "mud"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("a spring Illinois field plowed bare to the horizon: a green tractor drags a disc harrow across it behind Data, leaving a boiling trail of dust; the wind rises and the bare furrows around him start to smoke with blowing soil",
              [trc] + far, 0.05, 1.0, moves=[trc] + far)
    s.happens("the clod of field soil in Data's hand crumbles to powder and blows off his palm in the wind", [clod], TC - 0.05, TC + 0.2, moves=[clod])
    return s.done()


# ======================================================================================================= shot 5
def shot5():
    """sunset at the field's edge: on the left a strip of field kept planted, green and still; on the right the bare
    plowed field streaming away in the wind in long low ribbons of dust, toward the far towers of Chicago on the
    horizon under a brown haze. Data lifts a seedling out of the tray on the crate at his side: its roots hold its
    block of soil together in his hand while the bare dirt beyond pours away"""
    s = D.Shot(globals(), "bare_field_edge_soil_streaming_to_city")
    s.sky("sunset", sun_az=-110)
    s.hero(u=0.3, height=0.45, face_v=0.4, cam_h=1.5, yaw=24)
    rt, fh, yc = basis(s); W, ob, _ = frame(s)
    s.ground("mud", area=(1.5, 40, -6, 140), zfn=furrows, tint="#8A6844", step=0.12)
    FX.ground("grass", area=(-40, 2.0, -6, 140), tint="#A8CC62", relief=0.08, name="planted rye")
    ob("far field", 0.0, 500.0, -0.06, 1400.0, 740.0, 0.1, _mat("far field soil", "#5A4632", rough=0.95), bev=0.0)
    tw = wallcrete("far tower", "#7E8894")
    for k, (x, y, w_, h_) in enumerate(((10, 180, 8, 40), (20, 190, 9, 62), (30, 182, 8, 48), (40, 195, 10, 75), (50, 185, 8, 36), (0, 188, 9, 52), (60, 192, 9, 44))):
        tower(f"far tower {k}", W, yc, 3.0 * x + 40.0, 3.2 * y, w_ * 1.5, w_ * 1.5, h_ * 1.2, tw, z0=0.0, band=4.0)
    # the haze the field becomes, drifting off toward the city
    haze = []
    for k in range(8):
        dp = FX.dust_puff(tuple(W(3.0 + 5.0 * (k % 4), 14.0 + 16.0 * (k // 4) + 3.0 * k, 0.05)), w=12.0, h=2.2, t0=s.T(0.02 * k),
                          dur=1.5 * (s.T(1.0) - s.T(0.0)), col=DUST, dens=0.7, seed=30 + k, lean=(0.9, 0.9), name=f"fx field haze {k}")
        for o in dp["objects"]: o.visible_shadow = False
        haze += dp["objects"]
    caused(s, *haze)
    # the windbreak the planted farm kept: a broken row of tall trees on the green side
    for k in range(9):
        q = W(-30.0 + 3.4 * k, 46.0 + 2.0 * math.sin(1.7 * k), 0); hh = 6.0 + 1.6 * math.sin(2.3 * k)
        K.cyl(f"windbreak trunk {k}", (q.x, q.y, hh * 0.3), 0.25, hh * 0.6, _mat("trunk", "#4A3A2C", rough=0.9), v=8)
        K.sph(f"windbreak tree {k}", (q.x, q.y, hh * 0.7), 2.2, _mat("tree green", "#3E5A2C", rough=0.9), scale=(1, 1, 1.6), seg=12, ring=8)
    for k in range(9):
        x = 1.0 + 3.2 * (k % 3) + 0.6 * (k // 3); y = 2.0 + 5.0 * (k // 3) + (k % 3); tt = 0.05 + 0.09 * k
        s.dust(W(x, y, 0.05), tt, w=3.0, h=1.2, dur=2.2, col=DUST, dens=2.2, seed=80 + k)
    # the crate and the seedling tray at his right hand
    rest = s.hand_point("R", (0.45, 1.75, -0.3), 0.0)
    cw = _mat("crate wood", "#9A7448", rough=0.8)
    cr = K.box("seed crate", (rest.x, rest.y, (rest.z - 0.05) / 2), (0.36, 0.3, rest.z - 0.05), cw, bev=0.01); cr.rotation_euler = (0, 0, yc)
    gap = _mat("crate gap", "#3A2A1A", rough=0.9); ch = rest.z - 0.05
    for j in range(1, 6):
        for o_, sz in ((-fh * 0.152, (0.37, 0.006, 0.012)), (-rt * 0.182, (0.006, 0.31, 0.012)), (rt * 0.182, (0.006, 0.31, 0.012))):
            g_ = K.box(f"seed crate slat gap {j}", (rest.x + o_.x, rest.y + o_.y, ch * j / 6), sz, gap, bev=0.0); g_.rotation_euler = (0, 0, yc)
    for k in range(10):
        x = 1.6 + 1.3 * (k % 3); y = 3.0 + 2.2 * ((k * 7) % 5); tt = 0.0 + 0.1 * k
        dp = FX.dust_puff(tuple(W(x, y, 0.05)), w=2.4, h=1.4, t0=s.T(tt), dur=2.4, col=DUST, dens=3.0, seed=90 + k, lean=(0.6, 0.6), name=f"fx field blow dust {k}")
        for o in dp["objects"]: o.visible_shadow = False; o.visible_diffuse = False
    tray = K.box("seedling tray", (rest.x, rest.y, rest.z - 0.035), (0.34, 0.26, 0.03), _mat("tray black", "#1C1C1E", rough=0.6), bev=0.004); tray.rotation_euler = (0, 0, yc)
    lf = _mat("seedling green", "#5EA83A", rough=0.6)
    for k in range(6):
        if k == 2: continue
        q = Vector((rest.x, rest.y, 0)) + rt * (-0.12 + 0.12 * (k % 3)) + fh * (-0.07 + 0.14 * (k // 3))
        K.box(f"tray seedling soil {k}", (q.x, q.y, rest.z - 0.015), (0.08, 0.08, 0.03), _mat("plug soil", "#3E2C1E", rough=0.9), bev=0.004)
        for j in range(7):                                  # a cereal rye seedling: slender blades fanning up out of the plug
            a_ = j * 0.9 + k; tl = 0.35 + 0.12 * math.sin(j * 1.7 + k)
            bl = K.sph(f"tray seedling leaf {k} {j}", (q.x + 0.012 * math.cos(a_), q.y + 0.012 * math.sin(a_), rest.z + 0.055), 1.0, lf, scale=(0.0035, 0.006, 0.05), seg=8, ring=6)
            bl.rotation_euler = (tl * math.cos(a_ + 1.57), tl * math.sin(a_ + 1.57), a_)
    q0 = Vector((rest.x, rest.y, 0)) + rt * 0.0 + fh * (-0.07); P0 = Vector((q0.x, q0.y, rest.z + 0.005))
    pl = _E("seedling plug")
    LK.box("seedling plug soil", (0, 0, -0.02), (0.08, 0.08, 0.06), _mat("plug soil", "#3E2C1E", rough=0.9), bev=0.006, parent=pl)
    rm = _mat("root white", "#E8DCC0", rough=0.7)
    for j in range(7):
        a = j * 0.9; r_ = K.cyl("seedling root", (0, 0, 0), 0.003, 0.07, rm, v=5); _P(r_, pl); r_.location = (0.03 * math.cos(a), 0.03 * math.sin(a), -0.06); r_.rotation_euler = (0.4 * math.sin(a), 0.4 * math.cos(a), 0)
    for j in range(5):
        for i in range(2):
            a_ = j * 1.25 + i * 0.6; tl = 0.3 + 0.15 * i
            l_ = K.sph("seedling leaf", (0, 0, 0), 1.0, lf, scale=(0.004, 0.007, 0.065), seg=8, ring=6); _P(l_, pl)
            l_.location = (0.012 * math.cos(a_), 0.012 * math.sin(a_), 0.075); l_.rotation_euler = (tl * math.cos(a_ + 1.57), tl * math.sin(a_ + 1.57), a_)
    TL = 0.28
    s.act([(0.5, "turn", 0, 1.0)])          # he turns toward the city with it; the keys after it follow the turn
    s.handle(pl, [(0.0, (0.55, 0.35, -0.2)), (0.2, (0.55, 0.35, -0.2)), (0.45, (0.6, 0.45, 0.1)), (1.0, (0.6, 0.45, 0.1))], side="R", back=None, both=False, under=0.0, lead=0.5)
    s.act([(0.02, "look", W(6.0, 20.0, 1.0)), (0.04, "face", "worried"), (0.18, "look", pl, 1.0), (0.6, "face", "determined")])
    caused(s, pl)
    nm = ["planted rye", "far field", "far tower", "windbreak", "seed crate", "seedling", "tray", "fx ", "mud"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("sunset at a field edge: on the left a strip kept planted, green and still; on the right the bare plowed field streams away in low ribbons of dust toward the far towers of Chicago; Data lifts a seedling out of a tray and its roots hold its block of soil together in his hand",
              haze + [pl], 0.05, 1.0, moves=haze + [pl])
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
