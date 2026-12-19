"""how a storm floated an Alaska village's houses away (Alaska Public Media, 22 Oct 2025: on 12 October 2025 the
remnants of Typhoon Halong pushed seawater more than six and a half feet above the normal high tide line at Kipnuk,
lifted homes off their foundations and deposited some miles away; most residents evacuated on military helicopters.
Rick Thoman, UAF, in The Conversation via PBS: homes set afloat with people inside, permafrost thawing, land subsiding).
Five built places, one locked lens each, five different events: on a boardwalk in a flooded village a house lifts off
its posts and floats past him and a wave throws spray over him; in a village street at dusk the storm rips a tin roof
sheet off a house and it tumbles past him as he carries the fuel can; on a pier he hits the siren as the sea climbs
the tide staff past the red high-tide mark and over a shed's whole front door; on flat tundra he drives a stake that
sinks into the thawed mush and a sheet of sea races across the plain onto him; on the airstrip he loads a family's
suitcase onto the luggage cart and the military helicopter lifts off in a storm of grit."""
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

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


def hop(s, keys):
    """his whole body leaves the ground: keys of (t, height)"""
    arm = s.data.arm
    for t, dz in keys:
        s.sc.frame_set(D._F(s.T(t))); bpy.context.view_layer.update()

def foam_mat():
    return _mat("white foam spray", "#EEF3F4", rough=0.6)


def soil_mat(tint="#5A4A3C"):
    """frozen tundra soil: peaty brown, stony, bumped"""
    return FX.ph_mat("brown_mud", scale=1.4, tint=tint, name=f"frozen soil {tint}", bump=1.6)


def moss_mat():
    return FX.ph_mat("rocky_terrain_02", scale=2.5, tint="#8C8E6A", name="tundra moss", bump=1.2)


def tundra_ground(s, zfn, area=(-30, 30, -6, 50), tint="#9C9A78", step=0.25, kind="meadow"):
    return s.ground(kind, area=area, zfn=zfn, step=step, tint=tint)


def snow_mat():
    return FX.ph_mat("snow_02", scale=1.5, tint="#EEF2F5", name="crusted snow", bump=0.8)


def tussocks(n, area, zfn, avoid=lambda x, y: False, seed=0, tint="#8C8052", size=(0.07, 0.2), name="sedge tussocks"):
    """the tundra's own cover: clumps of dry sedge, each a fan of thin blades bent outward from a mossy hump, all built
    into ONE mesh so a field of hundreds costs one object"""
    import bmesh
    rnd = random.Random(seed); bm = bmesh.new()
    x0, x1, y0, y1 = area; made = 0; tries = 0
    while made < n and tries < n * 6:
        tries += 1
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        if avoid(x, y): continue
        made += 1; z0 = zfn(x, y) - 0.01; h = rnd.uniform(*size)
        for b in range(9):
            a = rnd.uniform(0, 2 * math.pi); lean = rnd.uniform(0.25, 0.9); w = h * 0.07
            bx, by = x + math.cos(a) * h * 0.08, y + math.sin(a) * h * 0.08
            px, py = -math.sin(a) * w, math.cos(a) * w
            mid = (bx + math.cos(a) * h * lean * 0.4, by + math.sin(a) * h * lean * 0.4, z0 + h * 0.6)
            tip = (bx + math.cos(a) * h * lean, by + math.sin(a) * h * lean, z0 + h * (1.0 - 0.3 * lean))
            v = [bm.verts.new((bx - px, by - py, z0)), bm.verts.new((bx + px, by + py, z0)),
                 bm.verts.new((mid[0] + px * 0.6, mid[1] + py * 0.6, mid[2])), bm.verts.new((mid[0] - px * 0.6, mid[1] - py * 0.6, mid[2])),
                 bm.verts.new(tip)]
            bm.faces.new((v[0], v[1], v[2], v[3])); bm.faces.new((v[3], v[2], v[4]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    m = bpy.data.materials.get(name) or K.mat(name, tint, rough=0.8)
    m.use_backface_culling = False; me.materials.append(m)
    for f in me.polygons: f.use_smooth = True
    return o



# ======================================================================================================= the village kit

def plank_mat(tint="#7A6450", name="boardwalk planks"):
    return FX.ph_mat("weathered_planks", scale=0.7, tint=tint, name=name, bump=1.2)


def flood_mat():
    return "#4A4232"


def boardwalk(s, a, b, z=0.0, w=0.8, post_to=-0.8, name="boardwalk"):
    """a plank boardwalk from a to b (ground points), its deck top at z, on posts down to post_to"""
    pm = plank_mat(); post = _mat("boardwalk post", "#4A3C30", rough=0.8)
    d = (b - a); L = d.length; u = d.normalized(); n = Vector((-u.y, u.x, 0)); yaw = math.atan2(u.y, u.x)
    k = 0; x = 0.0
    while x < L:
        c = a + u * (x + 0.07); c.z = z - 0.02
        o = K.box(f"{name} plank {k}", tuple(c), (0.13, w, 0.04), pm, bev=0.006); o.rotation_euler = (0, 0, yaw)
        x += 0.15; k += 1
    for j in range(int(L / 1.2) + 1):
        for sd in (-1, 1):
            c = a + u * (j * 1.2 + 0.1) + n * (sd * (w / 2 - 0.05))
            K.cyl(f"{name} post {j} {sd}", (c.x, c.y, (z - 0.04 + post_to) / 2), 0.04, z - 0.04 - post_to, post, v=10)
    for sd in (-1, 1):
        c = a + u * (L / 2) + n * (sd * (w / 2 - 0.05)); c.z = z - 0.07
        o = K.box(f"{name} stringer {sd}", tuple(c), (L, 0.06, 0.06), post, bev=0.004); o.rotation_euler = (0, 0, yaw)


def stilt_house(name, loc, yaw, seed, ground_z, w=2.6, d=2.2, lit=(), wall=None, roof=None):
    """a small one-storey village house up on wooden posts above the tundra, the way houses in Kipnuk stand. Returns
    the FX.house dict; its root sits on the posts' tops at loc.z"""
    hs = FX.house(name, loc=tuple(loc), yaw=yaw, w=w, d=d, h=1.05, storeys=1, base=0.12, seed=seed, lit=lit, wall=wall, roof=roof, pitch=30)
    post = _mat("house post", "#3E3228", rough=0.85)
    c, sn = math.cos(yaw), math.sin(yaw)
    for i in (-1, 0, 1):
        for j in (-1, 1):
            lx, ly = i * (w / 2 - 0.15), j * (d / 2 - 0.15)
            x = loc.x + lx * c - ly * sn; y = loc.y + lx * sn + ly * c
            K.cyl(f"{name} post {i} {j}", (x, y, (loc.z + ground_z) / 2), 0.06, loc.z - ground_z, post, v=10)
    return hs


def rain_mat(name="rain", dens=0.6, alpha=0.75):
    """driving rain: thin bright streaks on a clear sheet (a stretched noise, thresholded)"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Ln = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.name = "rain fall"
    mp.inputs["Scale"].default_value = (60.0, 1.0, 1.2)
    Ln.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 1.0
    Ln.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    E[0].position = dens; E[0].color = (0, 0, 0, 1); E[1].position = dens + 0.06; E[1].color = (alpha, alpha, alpha, 1)
    Ln.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.75, 0.8, 0.85, 1); em.inputs["Strength"].default_value = 0.9
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    Ln.new(ramp.outputs["Color"], mx.inputs[0]); Ln.new(tr.outputs[0], mx.inputs[1]); Ln.new(em.outputs[0], mx.inputs[2])
    Ln.new(mx.outputs[0], out.inputs["Surface"])
    for f in (1, FX._nf() + 1):
        t = (f - 1) / D.FPS
        mp.inputs["Location"].default_value = (0.9 * t, 0.0, 9.0 * t); mp.inputs["Location"].keyframe_insert("default_value", frame=f)
    FX._linear(nt, "nodes")
    return m


def rain_sheet(s, name, depth, w=30.0, h=8.0, tilt=14.0, dens=0.74, alpha=0.42):
    """a sheet of rain standing across the view `depth` metres out, leaning with the wind"""
    p = s.at(0.5, depth); o = LK.box(name, (p.x, p.y, h / 2 - 0.3), (w, 0.01, h), rain_mat(f"rain {dens} {alpha}", dens, alpha), bev=0.0)
    o.rotation_euler = (0, RAD(tilt), math.atan2(s.rt.y, s.rt.x)); o.visible_shadow = False
    return o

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
def shot1():
    """storm light over a flooded Yup'ik village on the tundra: small houses up on posts, brown floodwater all round,
    Data on a plank boardwalk. The house beside the boardwalk lifts off its posts and floats away, turning; a swell
    runs under the boardwalk and throws spray over him"""
    s = D.Shot(globals(), "kipnuk_flooded_boardwalk_house_afloat")
    s.sky("overcast", sun_az=-50)
    s.hero(u=0.7, height=0.3, face_v=0.5, cam_h=1.75, yaw=-30)
    rt, fh, yc = basis(s)
    GZ = -0.75
    s.ground("mud", area=(-40, 40, -6, 80), zfn=lambda x, y: GZ + 0.06 * FX.fbm(x * 0.3, y * 0.3, 4), step=0.5, tint="#6A5A44")
    w = FX.water(area=(-60, 60, -6, 120), z=GZ, col="#4A4232", wave=1.6, rough=0.08, drift=(1.4, 0.4), name="floodwater")
    _key(w["water"], "location", [(0.0, Vector((0, 0, 0.3))), (0.45, Vector((0, 0, 0.52))), (1.0, Vector((0, 0, 0.6)))], s)
    caused(s, w["water"])
    boardwalk(s, -fh * 1.4 + rt * 0.1, fh * 3.0 + rt * 0.3, z=0.0, post_to=GZ)
    # the village, far off across the flood: houses on posts, low on the horizon
    for k, (u, dp) in enumerate(((0.12, 22.0), (0.4, 25.0), (0.66, 21.0), (0.92, 24.0), (0.26, 30.0), (0.8, 31.0), (0.52, 16.0), (0.82, 15.0), (0.3, 17.5), (1.0, 17.0))):
        q = s.at(u, dp); q.z = 0.35
        stilt_house(f"village house {k}", q, yc + math.radians(180 + 12 * (k - 2)), 70 + k, GZ, lit=(0,) if k % 2 else ())
    # a second house already knocked off its posts, tilted in the water
    q = s.at(0.12, 13.0); q.z = GZ + 0.25
    hs2 = stilt_house("tilted house", q, yc + math.radians(160), 88, GZ - 0.4, wall="#8A8A70", roof="#3A3A3A")
    r2 = hs2["root"]; _key(r2, "rotation_euler", [(0.0, Euler((0.16, -0.1, r2.rotation_euler.z))), (1.0, Euler((0.24, -0.16, r2.rotation_euler.z + 0.12)))], s)
    _key(r2, "location", [(0.0, Vector(r2.location)), (1.0, Vector(r2.location) - rt * 0.6)], s); caused(s, r2)
    # THE house: torn off its posts by the flood, it sails right across the frame with a family on its porch
    a0 = s.at(1.0, 6.4); a0.z = -0.12; a1 = s.at(-0.05, 7.2); a1.z = -0.2
    hs = stilt_house("floating house", a0, yc + math.radians(200), 81, GZ, wall="#B8402E", roof="#3A3430", lit=(0,))
    r = hs["root"]; p0 = Vector(r.location)
    porch = LK.box("floating porch deck", (0.0, 1.45, 0.02), (2.2, 0.7, 0.08), plank_mat("#7A6450", "porch planks"), bev=0.01, parent=r)
    for nm_, sh_, h_, x_ in (("floating house dad", "#2E4A6A", 1.05, -0.45), ("floating house mum", "#8A3A4A", 0.98, 0.1), ("floating house kid", "#D8A030", 0.66, 0.5)):
        pp = person(nm_, sh_, h=h_); _P(pp, r); pp.location = (x_, 1.45, 0.06); pp.rotation_euler = (0, 0, math.pi)
    am = s.at(0.32, 6.8); am.z = -0.16
    pts = [(0.0, p0), (0.06, p0 + Vector((0, 0, 0.06))), (0.42, am), (1.0, a1)]
    for k in range(0, s.NF + 1, 2):
        t = k / max(1, s.NF)
        for (ta, pa), (tb, pb) in zip(pts, pts[1:]):
            if ta <= t <= tb:
                u_ = (t - ta) / max(1e-6, tb - ta); u_ = u_ if tb >= 0.42 else u_ * u_ * (3 - 2 * u_)
                p = pa.lerp(pb, u_); break
        bob = 0.05 * math.sin(t * 11.0) if t > 0.12 else 0.0
        r.location = p + Vector((0, 0, bob)); r.keyframe_insert("location", frame=max(1, k))
        r.rotation_euler = (0.16 * min(1.0, t * 3) + 0.05 * math.sin(t * 7.0), -0.1 * min(1.0, t * 3) + 0.04 * math.sin(t * 5.0 + 1.0), yc + math.radians(200 + 40 * t))
        r.keyframe_insert("rotation_euler", frame=max(1, k))
    caused(s, r)
    # its snapped posts still hang under it, dragging in the current
    for i in (-1, 1):
        for j in (-1, 1):
            o = LK.cyl(f"floating stilt stub {i} {j}", (i * 1.15, j * 0.95, -0.25), 0.06, 0.5, _mat("house post", "#3E3228", rough=0.85), v=10, parent=r)
            o.rotation_euler = (0.25 * j, -0.2 * i, 0)
    # the posts it tore off, left standing in the flood
    for i in (-1, 0, 1):
        q = p0 + rt * (i * 1.1) - fh * 0.3; K.cyl(f"torn house post {i}", (q.x, q.y, (0.1 + GZ) / 2), 0.06, 0.1 - GZ, _mat("house post", "#3E3228", rough=0.85), v=10)
    # a fuel drum drifting past on the flood
    drum = _E("drifting fuel drum")
    LK.cyl("drifting fuel drum body", (0, 0, 0), 0.2, 0.55, _mat("drum blue", "#2C4E7A", rough=0.5, metal=0.4), v=24, parent=drum)
    for zz in (-0.15, 0.15): LK.cyl(f"drifting fuel drum rib {zz}", (0, 0, zz), 0.205, 0.025, _mat("drum rib", "#22405F", rough=0.45, metal=0.5), v=24, parent=drum)
    a = s.at(0.98, 4.4); a.z = GZ + 0.45; b = s.at(0.86, 5.0); b.z = GZ + 0.55
    _key(drum, "location", [(0.0, a), (1.0, b)], s); _key(drum, "rotation_euler", [(0.0, Euler((0.15, 0, 0.3))), (1.0, Euler((-0.12, 0.1, 1.4)))], s)
    caused(s, drum)
    # the flood carries the village's wreckage: planks, a door, a cooler, all drifting the same way
    rw = random.Random(23); pm = plank_mat("#8A7058", "drift wood")
    for k in range(26):
        o = _E(f"drifting wreck {k}")
        kind = k % 4
        if kind == 3: LK.box(f"drifting wreck cooler {k}", (0, 0, 0), (0.35, 0.22, 0.2), _mat("cooler blue", "#3A6A8A", rough=0.5), bev=0.02, parent=o)
        elif kind == 2: LK.box(f"drifting wreck door {k}", (0, 0, 0), (0.45, 0.9, 0.04), _mat("door green", "#3E5A44", rough=0.6), bev=0.01, parent=o)
        else: LK.box(f"drifting wreck plank {k}", (0, 0, 0), (rw.uniform(0.6, 1.4), 0.12, 0.03), pm, bev=0.005, parent=o)
        u = rw.uniform(0.0, 1.0); dp = rw.uniform(2.2, 5.6) if k % 2 else rw.uniform(9.0, 16.0)
        if k >= 12: u = rw.uniform(0.0, 0.42); dp = rw.uniform(1.8, 4.0)
        if 0.45 < u < 0.95 and dp < 4.5: u = rw.choice((0.1, 0.25))
        a = s.at(u, dp); a.z = GZ + 0.58; b = a - rt * rw.uniform(0.6, 1.2) - fh * rw.uniform(0.1, 0.4)
        if min(math.hypot(a.x, a.y), math.hypot(b.x, b.y), math.hypot((a.x + b.x) / 2, (a.y + b.y) / 2)) < 1.8:
            for x_ in _tree(o)[::-1]: bpy.data.objects.remove(x_)
            continue
        _key(o, "location", [(0.0, a), (1.0, b)], s); _key(o, "rotation_euler", [(0.0, Euler((0, 0, rw.uniform(0, 6)))), (1.0, Euler((0.05, -0.04, rw.uniform(0, 6))))], s)
        caused(s, o)
    for k, dp in enumerate((5.0, 12.0, 20.0)): rain_sheet(s, f"rain sheet {k}", dp, tilt=24.0, dens=0.66, alpha=0.6)
    # the flood's skin: churned foam and drifting sedge clumps all over the water, riding it up and along
    fm = _mat("dirty foam", "#9A9282", rough=0.7); sg = _mat("drift sedge", "#6A6040", rough=0.9); rf = random.Random(41)
    for k in range(240):
        u = rf.uniform(-0.1, 1.1); dp = rf.uniform(1.4, 18.0) if k < 150 else rf.uniform(1.2, 6.0)
        if 0.55 < u < 0.85 and dp < 3.5: continue
        a = s.at(u, dp)
        if math.hypot(a.x, a.y) < 1.2: continue
        a.z = GZ + 0.3 + 0.01; sc = rf.uniform(0.05, 0.16) * (1 + dp / 8)
        o = LK.sph(f"flood foam {k}", tuple(a), sc, fm if k % 3 else sg, scale=(1.0, rf.uniform(0.12, 0.3), 0.04), seg=10, ring=5)
        o.rotation_euler = (0, 0, rf.uniform(0, 6))
        b = a - rt * rf.uniform(0.5, 1.0); b.z = GZ + 0.6 + 0.01; a2 = Vector(a)
        _key(o, "location", [(0.0, a2), (0.45, a2.lerp(b, 0.5) + Vector((0, 0, 0.22 - 0.15))), (1.0, b)], s); caused(s, o)
    nm = ["floodwater", "mud", "ground", "boardwalk", "village house", "floating house", "floating porch", "floating stilt", "tilted house", "torn house post", "house post", "sedge", "drifting fuel drum", "fx ", "drifting wreck", "rain sheet", "flood foam"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", r), (0.04, "face", "surprised"), (0.4, "look", a1 + Vector((0, 0, 0.6)), 1.0), (0.5, "face", "alarmed"),
           (0.64, "whoa"), (0.8, "step", (-0.1, -0.14), 1.0)])
    s.happens("a storm over a flooded village of small houses on posts, rain driving across; a red house, torn off its posts with a family still on its porch, floats right across the frame behind Data on the brown flood while he stares",
              [r, w["water"]], 0.05, 0.9, moves=[r])
    return s.done()

# ======================================================================================================= shot 2
def shot2():
    """blue hour in the village street as the storm comes in: houses on posts with lit windows, puddles on the mud.
    A lit storm lantern sits on a fuel drum beside Data; the sea comes up the street as a foaming wall under the stilt
    houses and slams over his boots, and he staggers back"""
    s = D.Shot(globals(), "storm_porch_boarding_window")
    s.sky("dusk", sun_az=120)
    s.hero(u=0.3, height=0.3, face_v=0.5, cam_h=1.2, yaw=26)
    rt, fh, yc = basis(s)
    gz = lambda x, y: 0.04 * FX.fbm(x * 0.4, y * 0.4, 8)
    s.ground("mud", area=(-30, 30, -6, 60), zfn=gz, step=0.3, tint="#9A8A70")
    L0 = s.at(0.55, 2.0); ra = s.at(1.1, 7.6); ra.z = 0.2; rb = s.at(-0.15, 7.0); rb.z = 0.2
    def lane(x, y):                # the drum's path down the street, kept clear of sedge
        d_ = rb - ra; t_ = max(0.0, min(1.0, ((x - ra.x) * d_.x + (y - ra.y) * d_.y) / d_.length_squared))
        return math.hypot(x - (ra.x + d_.x * t_), y - (ra.y + d_.y * t_)) < 0.55
    clear = lambda x, y: math.hypot(x, y) < 1.0 or math.hypot(x - L0.x, y - L0.y) < 1.3 or lane(x, y)
    cs = [s.at(u_, d_) for u_ in (-0.4, 1.4) for d_ in (0.3, 14.0)]
    tussocks(3500, (min(c.x for c in cs), max(c.x for c in cs), min(c.y for c in cs), max(c.y for c in cs)), gz, avoid=clear, seed=31, tint="#9A8C56", size=(0.08, 0.24))
    FX.rocks(n=70, area=(min(c.x for c in cs), max(c.x for c in cs), min(c.y for c in cs), max(c.y for c in cs)), zfn=gz, size=(0.06, 0.2), seed=33, avoid=clear, tint="#6E6A62")
    # rain puddles pooling in the ruts, a glassy dark skin the rain stipples
    pud = _mat("rain puddle", "#8A96A4", rough=0.03, metal=0.85); rq = random.Random(35)
    for j in range(40):
        q_ = s.at(rq.uniform(-0.1, 1.1), rq.uniform(0.6, 6.0)); x, y = q_.x, q_.y
        if clear(x, y) or math.hypot(x, y) < 1.4: continue
        o = K.sph(f"rain puddle {j}", (x, y, gz(x, y) + 0.02), rq.uniform(0.2, 0.5), pud, scale=(1.0, rq.uniform(0.4, 0.8), 0.02), seg=16, ring=6)
        o.rotation_euler = (0, 0, rq.uniform(0, 6))
    # a heap of drift planks, and sedge and puddles right in front of the lens
    pm2 = plank_mat("#7A6650", "heap planks"); rp2 = random.Random(37); pq = s.at(0.02, 2.4)
    for j in range(9):
        o = K.box(f"plank heap {j}", (pq.x + rp2.uniform(-0.3, 0.3), pq.y + rp2.uniform(-0.3, 0.3), gz(pq.x, pq.y) + 0.03 + 0.035 * (j // 3)), (rp2.uniform(0.9, 1.5), 0.14, 0.03), pm2, bev=0.005)
        o.rotation_euler = (0, rp2.uniform(-0.06, 0.06), rp2.uniform(0, 3))
    ns = [s.at(u_, d_) for u_ in (-0.3, 1.3) for d_ in (0.2, 2.6)]
    tussocks(500, (min(c.x for c in ns), max(c.x for c in ns), min(c.y for c in ns), max(c.y for c in ns)), gz,
             avoid=lambda x, y: math.hypot(x, y) < 0.55 or math.hypot(x - L0.x, y - L0.y) < 1.3, seed=39, tint="#A89458", size=(0.1, 0.26), name="near sedge")
    for j in range(14):
        q_ = s.at(rq.uniform(-0.1, 1.1), rq.uniform(0.3, 2.4)); x, y = q_.x, q_.y
        if math.hypot(x, y) < 0.6 or math.hypot(x - L0.x, y - L0.y) < 1.3: continue
        o = K.sph(f"rain puddle near {j}", (x, y, gz(x, y) + 0.03), rq.uniform(0.12, 0.3), pud, scale=(1.0, rq.uniform(0.4, 0.8), 0.02), seg=16, ring=6)
    FX.water(area=(-30, 30, 9, 60), z=0.02, col="#2A3036", wave=0.3, rough=0.1, name="puddled street")
    for k, (u, dp) in enumerate(((0.05, 9.0), (0.35, 12.0), (0.95, 11.0), (0.6, 16.0), (0.2, 17.0))):
        q = s.at(u, dp); q.z = 0.7
        stilt_house(f"village house {k}", q, yc + math.radians(180 + 10 * (k - 2)), 90 + k, 0.0, lit=(0, 1))
    q = s.at(0.78, 5.6); q.z = 0.6
    hs = stilt_house("windward house", q, yc + math.radians(160), 97, 0.0, lit=(0, 1), wall="#8A5A3A", roof="#5E6A70")
    rp = q + Vector((0, 0, hs["top"] + 0.35))
    # where this is: the village sign on the windward house's posts
    sgn = q - Vector((0, 0, 0.35)) - fh * 1.3 - rt * 0.2; sgn.z = 0.0
    sw = _mat("village sign white", "#ECEAE2", rough=0.5); sk = _mat("village sign ink", "#1E3A5A", rough=0.5)
    for dx in (-0.55, 0.55): K.cyl(f"village sign post {dx}", tuple(sgn + rt * dx + Vector((0, 0, 0.55))), 0.03, 1.1, _mat("sign post", "#4A3C30", rough=0.8), v=10)
    pl = K.box("village sign board", tuple(sgn + Vector((0, 0, 0.95))), (1.4, 0.03, 0.42), sw, bev=0.01); pl.rotation_euler = (0, 0, yc)
    for txt, dz, sz in (("KIPNUK", 1.02, 0.17), ("ALASKA", 0.85, 0.11)):
        K.text(f"village sign label {txt}", txt, tuple(sgn - fh * 0.02 + Vector((0, 0, dz))), sz, (math.pi / 2, 0, yc), sk, extrude=0.003)
    # THE SURGE: the sea comes up the street as a foaming brown wall, under the stilt houses, and over his boots
    sw = FX.water(area=(-30, 30, 0, 50), z=0.0, col="#4A4232", wave=1.5, rough=0.08, drift=(0.0, -1.8), name="fx surge flood")["water"]
    far = fh * 9.0; near = -fh * 1.2
    _key(sw, "location", [(0.0, far + Vector((0, 0, -0.04))), (0.22, far + Vector((0, 0, 0.0))), (0.56, near + Vector((0, 0, 0.12))), (1.0, near - fh * 0.6 + Vector((0, 0, 0.2)))], s)
    caused(s, sw)
    fw = foam_mat(); rs = random.Random(43)
    swm = sw.data.materials[0] if sw.data.materials else fw
    crest = _E("fx surge crest"); _P(crest, sw); crest.location = (0, 0, 0)
    LK.capsule("fx surge wave body", (-30, 0.3, 0.06), (30, 0.3, 0.06), 0.34, swm, parent=crest, seg=12)    # the wall itself, the sea's own skin
    LK.capsule("fx surge foam lip", (-30, 0.16, 0.34), (30, 0.16, 0.34), 0.14, fw, parent=crest, seg=10)     # breaking white along its crest
    for k in range(90):                                                                                    # spume torn off the crest
        LK.sph(f"fx surge spume {k}", (rs.uniform(-14, 14), rs.uniform(0.0, 0.35), 0.42 + rs.uniform(0, 0.12)), rs.uniform(0.06, 0.14), fw, scale=(1.0, 0.6, 0.5), parent=crest, seg=10, ring=5)
    _key(crest, "location", [(0.0, Vector((0, 0, 0))), (0.43, Vector((0, 0, 0))), (0.52, Vector((0, 0, -0.75))), (1.0, Vector((0, 0, -0.75)))], s)   # it breaks into the flood before it reaches him
    for k in range(260):
        fx_, fy_ = rs.uniform(-14, 14), (rs.uniform(-0.1, 1.6) if k % 3 else rs.uniform(1.6, 6.0))
        if any(math.hypot(fx_ + e.x, fy_ + e.y) < 1.0 for e in (near, near - fh * 0.6)): continue    # no fleck ends up at his legs
        LK.sph(f"fx surge foam {k}", (fx_, fy_, 0.02), rs.uniform(0.05, 0.18), fw, scale=(1.0, rs.uniform(0.2, 0.45), 0.08), parent=sw, seg=10, ring=5).rotation_euler = (0, 0, rs.uniform(0, 6))
    sp = s.debris(Vector((0, 0, 0.12)) + fh * 0.5, 50, 0.56, _mat("surge spray", "#E4ECEC", rough=0.3), speed=1.8, size=(0.01, 0.03), seed=21, up=1.2, spread=0.8, ground_z=0.12)
    s.shake(0.56, amp=0.015, dur=0.4)
    # the storm: driving rain, and an empty drum bowled down the street by the wind
    for j, dp in enumerate((3.6, 7.0, 13.0)): rain_sheet(s, f"rain sheet {j}", dp, tilt=30.0, dens=0.64, alpha=0.6)
    rd = _E("rolling drum")
    LK.cyl("rolling drum body", (0, 0, 0), 0.2, 0.55, _mat("drum blue", "#2C4E7A", rough=0.5, metal=0.4), v=24, parent=rd)
    for zz in (-0.15, 0.15): LK.cyl(f"rolling drum rib {zz}", (0, 0, zz), 0.205, 0.025, _mat("drum rib", "#22405F", rough=0.45, metal=0.5), v=24, parent=rd)
    dist = (rb - ra).length; ax = math.atan2((rb - ra).y, (rb - ra).x)
    _key(rd, "location", [(0.0, ra), (0.2, ra), (1.0, rb)], s)
    _key(rd, "rotation_euler", [(0.0, Euler((math.pi / 2, 0, ax + math.pi / 2))), (0.2, Euler((math.pi / 2, 0, ax + math.pi / 2))), (1.0, Euler((math.pi / 2, -dist / 0.2, ax + math.pi / 2)))], s)
    caused(s, rd)
    # the fuel drum at his side and the lantern he lifts onto it
    hp = s.hand_point("R", (0.4, 0.8, -0.45), 0.0)
    ob = Vector((hp.x, hp.y, 0)).normalized(); dc = Vector((hp.x, hp.y, 0)) + ob * 0.16
    K.cyl("fuel drum", (dc.x, dc.y, (hp.z - 0.06) / 2), 0.13, hp.z - 0.06, _mat("drum red", "#8E2A1E", rough=0.5, metal=0.4), v=24)
    K.cyl("fuel drum lid", (dc.x, dc.y, hp.z - 0.06), 0.125, 0.012, _mat("drum lid", "#5E1C14", rough=0.4, metal=0.5), v=24)
    lan = _E("storm lantern")
    brass = _mat("lantern brass", "#8A6A2E", rough=0.35, metal=0.8)
    HB = 0.17      # the lantern hangs from his hand by its bail: its origin is the bail's top
    LK.cyl("storm lantern base", (0, 0, 0.015 - HB), 0.045, 0.03, brass, v=16, parent=lan)
    LK.cyl("storm lantern glass", (0, 0, 0.075 - HB), 0.035, 0.09, _mat("lantern glass glow", "#FFD08A", rough=0.1, emit=6.0), v=16, parent=lan)
    LK.cyl("storm lantern cap", (0, 0, 0.13 - HB), 0.04, 0.02, brass, v=16, parent=lan)
    LK.capsule("storm lantern bail", (0, 0, 0.14 - HB), (0, 0, -0.005), 0.006, brass, parent=lan, seg=8)
    for a in (0, 1, 2, 3):
        LK.cyl(f"storm lantern guard {a}", (0.04 * math.cos(a * 1.57), 0.04 * math.sin(a * 1.57), 0.075 - HB), 0.004, 0.1, brass, v=6, parent=lan)
    lamp = s.glow(Vector((0, 0, 0)), power=40.0, col=(1.0, 0.72, 0.4), r=0.05, name="storm lantern light"); _P(lamp, lan); lamp.location = (0, 0, 0.075 - HB)
    top = Vector((hp.x, hp.y, hp.z - 0.054 + HB)) + ob * 0.06
    lan.location = top                 # the storm lantern already lit on the drum
    nm = ["mud", "ground", "puddled street", "street boardwalk", "village house", "windward house", "house post", "debris", "fx ", "fuel drum", "storm lantern", "rain sheet", "rolling drum", "rain puddle", "plank heap", "sedge", "village sign", "sign post", "rock"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", lan), (0.04, "face", "determined"), (0.26, "look", fh * 4.0 + Vector((0, 0, 0.2)), 1.0), (0.32, "face", "alarmed"),
           (0.5, "step", (0.0, -0.3), 0.9), (0.62, "whoa"), (0.82, "look", Vector((0, 0, 0.1)) + fh * 0.6, 1.0)])
    s.happens("blue hour in a village street of small houses on posts with lit windows as the typhoon hits, rain driving sideways and an empty drum bowling down the street; the sea comes up the street as a foaming brown wall, under the stilt houses past the KIPNUK sign, and slams over Data's boots in a burst of spray; he staggers back from it",
              [sw] + sp, 0.05, 0.9, moves=[sw] + sp)
    return s.done()


# ======================================================================================================= shot 3
def shot3():
    """a grey evening on the Bering Sea shore: a plank pier on tall posts, a tide staff painted in bands with a red
    high-tide mark, and below it on the beach a fish shed with its front door. Data hits the storm siren on its post
    and the red lamp starts to flash, while the sea climbs the staff past the red mark and up the shed's whole door"""
    s = D.Shot(globals(), "bering_sea_steaming_tide_staff")
    s.sky("overcast", sun_az=-120)
    s.hero(u=0.72, height=0.3, face_v=0.52, cam_h=2.0, yaw=-28)
    rt, fh, yc = basis(s)
    BZ = -1.2
    s.ground("shore", area=(-40, 40, -6, 80), zfn=lambda x, y: BZ - 0.22 + 0.06 * FX.fbm(x * 0.3, y * 0.3, 6) - 0.05 * max(0.0, y - 9.0), step=0.4, tint="#8A8270")
    w = FX.water(area=(-80, 80, -6, 200), z=0.0, col="#3A4A48", wave=0.9, rough=0.06, drift=(0.8, 0.4), name="rising sea")
    w["water"].location.z = BZ - 0.35
    sh_top = BZ - 0.2 + 0.9
    _key(w["water"], "location", [(0.0, Vector((0, 0, BZ - 0.35))), (0.12, Vector((0, 0, BZ - 0.3))), (0.9, Vector((0, 0, sh_top - 0.02))), (1.0, Vector((0, 0, sh_top)))], s)
    caused(s, w["water"])
    boardwalk(s, -fh * 1.4 + rt * 0.05, fh * 8.0 + rt * 0.4, z=0.0, w=1.1, post_to=BZ - 0.6, name="pier")
    # the fish shed on the beach right below the pier, its front door to the lens: the door is the yardstick
    ff = math.atan2(-fh.x, fh.y) + math.radians(18)           # its -Y face turned to the lens, a little three-quarter
    sh = s.at(0.2, 5.0); sh.z = BZ - 0.2
    shed = FX.house("fish shed", loc=(sh.x, sh.y, sh.z), yaw=ff, w=2.0, d=1.6, h=1.3, storeys=1, base=0.1, seed=111, wall="#6E8A9A", roof="#4E5458", pitch=24, door="#B8402E")
    caused(s, w["water"])
    # the tide marks painted up the shed's front beside the door: HIGH TIDE at its foot, 6.5 FT up near the eave
    white = _mat("tide staff white", "#E8E6DE", rough=0.5); ink = _mat("tide staff ink", "#1C1C1C", rough=0.5); red = _mat("high tide red", "#C2261C", rough=0.4)
    sr = shed["root"]; fy = -0.8 - 0.035; sx = -0.1
    HT, TOP = sh.z + 0.1, sh.z + 0.88
    LK.box("tide staff board", (sx, fy, 0.5), (0.16, 0.02, 0.92), white, bev=0.004, parent=sr)
    for j_ in range(9):
        LK.box(f"tide staff tick {j_}", (sx - (0.0 if j_ % 2 else 0.03), fy - 0.012, 0.1 + 0.1 * j_), (0.07 if j_ % 2 else 0.12, 0.006, 0.022), ink, bev=0.0, parent=sr)
    LK.box("tide staff band high tide", (sx, fy - 0.014, HT - sh.z), (0.2, 0.006, 0.04), red, bev=0.0, parent=sr)
    # ONE headline: 6.5 FT, big, on a white board across the front at the height the sea reaches
    lz = TOP - sh.z - 0.08
    LK.box("tide staff band 6.5 FT", (sx + 0.4, fy - 0.014, lz - 0.17), (1.0, 0.006, 0.05), red, bev=0.0, parent=sr)
    LK.box("tide staff plate 6.5 FT", (sx + 0.48, fy - 0.01, lz), (0.98, 0.012, 0.3), white, bev=0.006, parent=sr)
    t_ = K.text("tide staff label 6.5 FT", "6.5 FT", (0, 0, 0), 0.25, (math.pi / 2, 0, 0), red, extrude=0.003); _P(t_, sr); t_.location = (sx + 0.48, fy - 0.019, lz); t_.rotation_euler = (math.pi / 2, 0, 0)
    st = Vector((sh.x, sh.y, 0))
    FX.rocks(n=60, area=(-10, 6, 2, 14), zfn=lambda x, y: BZ - 0.3, size=(0.1, 0.4), seed=41, avoid=lambda x, y: math.hypot(x - sh.x, y - sh.y) < 2.0, tint="#5E5A54")
    for j in range(10):
        q = s.at(0.05 + 0.09 * j, 12.0 + 1.5 * (j % 3)); q.z = BZ - 0.2
        K.cyl(f"old pier pile {j}", (q.x, q.y, q.z + 0.6), 0.06, 1.6 + 0.3 * (j % 2), _mat("pile wood", "#4A3C30", rough=0.85), v=10)
    # what the sea lifts off the beach rides up on it: planks, floats, a crate, a gas can
    rf = random.Random(47); fl = [plank_mat("#7A6650", "beach planks"), _mat("net float orange", "#D8641E", rough=0.4), _mat("crate wood", "#9A7A52", rough=0.8), _mat("gas can red", "#A8261C", rough=0.4)]
    for j in range(28):
        q = s.at(rf.uniform(-0.1, 0.55), rf.uniform(2.0, 9.0))
        if math.hypot(q.x - sh.x, q.y - sh.y) < 1.5 or math.hypot(q.x - st.x, q.y - st.y) < 0.5 or math.hypot(q.x, q.y) < 1.4: continue
        m_ = fl[j % 4]; c_ = (q.x, q.y, 0.03)
        if j % 4 == 0: o = LK.box(f"floating plank {j}", c_, (rf.uniform(0.6, 1.2), 0.12, 0.03), m_, bev=0.005, parent=w["water"])
        elif j % 4 == 1: o = LK.sph(f"floating float {j}", c_, 0.07, m_, parent=w["water"], seg=12, ring=8)
        elif j % 4 == 2: o = LK.box(f"floating crate {j}", (q.x, q.y, 0.06), (0.3, 0.24, 0.16), m_, bev=0.01, parent=w["water"])
        else: o = LK.box(f"floating gas can {j}", (q.x, q.y, 0.06), (0.16, 0.1, 0.2), m_, bev=0.02, parent=w["water"])
        o.rotation_euler = (0, 0, rf.uniform(0, 6))
    # the rest of the shore: more sheds along the beach, and the storm's rain
    for j, (u_, d_) in enumerate(((-0.05, 9.0), (0.18, 12.0), (0.5, 16.0))):
        q = s.at(u_, d_); q.z = BZ - 0.15
        FX.house(f"shore shed {j}", loc=(q.x, q.y, q.z), yaw=ff + math.radians(10 * j - 10), w=1.8, d=1.5, h=1.2, storeys=1, base=0.1, seed=120 + j, pitch=24)
    for j, dp in enumerate((3.4, 9.0)): rain_sheet(s, f"rain sheet {j}", dp, tilt=24.0, dens=0.66, alpha=0.6)
    # the sea's last surge slaps the pier and throws spray over him
    sp = s.debris(Vector((0, 0, -0.3)) + fh * 1.3 - rt * 0.4, 70, 0.74, _mat("sea spray", "#C8D0D0", rough=0.2), speed=2.0, size=(0.01, 0.026), seed=13, up=1.3, spread=0.9, ground_z=-0.05)
    nm = ["rising sea", "shore", "ground", "pier", "tide staff", "fish shed", "rock", "old pier pile", "fx ", "pile wood", "debris", "shore shed", "rain sheet", "floating"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    kn = Vector((sh.x, sh.y, sh.z + 0.6))
    s.act([(0.02, "look", kn, 1.0), (0.04, "face", "worried"), (0.28, "look", Vector((st.x, st.y, TOP)), 1.0),
           (0.5, "step", (-0.1, -0.12), 1.0), (0.56, "face", "alarmed"), (0.74, "whoa")])
    s.happens("a grey evening on the Bering Sea shore: right below Data's plank pier the sea climbs the front of a fish shed, past its doorknob and over the whole red door, up the tide staff from the HIGH TIDE mark to the 6.5 FT mark; the surge slaps the pier and throws spray over him",
              [w["water"]] + sp, 0.05, 0.9, moves=[w["water"]] + sp)
    return s.done()


# ======================================================================================================= shot 4
def shot4():
    """sunset on the flat tundra outside the village, dead flat to the horizon, pocked with thaw ponds. The survey
    stake beside Data sinks into the thawed mush, the ground swallowing it; then a sheet of sea races
    across the plain from the horizon, foaming at its edge, and runs over his feet in a burst of spray"""
    s = D.Shot(globals(), "flat_tundra_surge_sinking_ground")
    s.sky("sunset", sun_az=-150)
    s.hero(u=0.68, height=0.3, face_v=0.55, cam_h=1.6, yaw=-30)
    rt, fh, yc = basis(s)
    gz = lambda x, y: 0.03 * FX.fbm(x * 0.25, y * 0.25, 12)
    bc = s.at(0.2, 2.4); bc.z = 0.0
    s.ground("meadow", area=(-60, 60, -6, 160), zfn=gz, step=0.5, tint="#8E7E58")
    tussocks(5000, (-20, 20, -4, 30), gz, avoid=lambda x, y: math.hypot(x, y) < 0.7 or math.hypot(x - bc.x, y - bc.y) < 1.5, seed=43, tint="#A08A50", size=(0.08, 0.26))
    ns = [s.at(u_, d_) for u_ in (-0.3, 1.3) for d_ in (0.2, 3.0)]
    tussocks(700, (min(c.x for c in ns), max(c.x for c in ns), min(c.y for c in ns), max(c.y for c in ns)), gz,
             avoid=lambda x, y: math.hypot(x, y) < 0.6 or math.hypot(x - bc.x, y - bc.y) < 1.3, seed=49, tint="#A89458", size=(0.1, 0.28), name="near sedge")
    rp = random.Random(44)
    for k in range(9):
        q = s.at(rp.uniform(0.0, 1.0), rp.uniform(6.0, 30.0)); r_ = rp.uniform(0.6, 1.8)
        o = K.cyl(f"thaw pond {k}", (q.x, q.y, 0.012), r_, 0.01, _mat("thaw pond", "#3E4E52", rough=0.05), v=28); o.scale = (1.0, rp.uniform(0.4, 0.7), 1.0)
    # THE SEA: a sheet in the lens's own frame (its x along the frame, y away from the lens), its near edge racing in
    sea = FX.water(area=(-60, 60, 0, 160), z=0.0, col="#4E5A52", wave=0.8, rough=0.06, drift=(0.0, -1.2), name="surging sea")
    so = sea["water"]; so.rotation_euler = (0, 0, yc)
    froth = _mat("surge froth", "#E6E8E2", rough=0.55); rf = random.Random(45)
    for k in range(70):
        b = FX.block(f"surge froth {k}", (0, 0, 0), rf.uniform(0.05, 0.14), froth, rf, squash=0.4); _P(b, so)
        x_ = rf.uniform(-14, 14) * (1 if k < 50 else 0.3)
        if abs(x_) < 0.6: x_ = 0.6 * (1 if x_ >= 0 else -1) + x_
        b.location = (x_, rf.uniform(-0.15, 0.5), rf.uniform(-0.02, 0.04))
    ks = [(0.0, 34.0), (0.45, 30.0), (0.7, 6.0), (0.82, -0.4), (1.0, -3.0)]
    for tt, d in ks:
        p = fh * d; p.z = 0.06
        so.location = p; so.keyframe_insert("location", frame=D._F(s.T(tt)))
    caused(s, so)
    # THE PERMAFROST: a bank cut open by a thaw pond right beside him, its layers bare: sod, peat, a thick band of
    # white ground ice, mud. The ice melts away to a thin dark seam and the sod and peat above slump down onto it
    by = math.atan2(rt.y, rt.x)
    bank = _E("permafrost bank", loc=tuple(bc)); bank.rotation_euler = (0, 0, by)
    BW, BD = 1.0, 0.7
    LK.box("permafrost bank mud", (0, 0, 0.12), (BW, BD, 0.24), FX.ph_mat("brown_mud", scale=0.8, tint="#3E3226", name="bank mud", bump=1.0), bev=0.02, parent=bank)
    ice = _E("permafrost bank ice", parent=bank, loc=(0, 0, 0.24))
    icem = _mat("ground ice", "#DCEAF2", rough=0.12)
    LK.box("permafrost bank ice band", (0, 0, 0.15), (BW - 0.02, BD - 0.02, 0.3), icem, bev=0.02, parent=ice)
    for q_ in range(5):
        LK.sph(f"permafrost bank ice lens {q_}", (-0.4 + 0.2 * q_, -BD / 2 + 0.02, 0.15 + 0.04 * ((q_ * 7) % 3 - 1)), 0.1, icem, scale=(1.4, 0.4, 0.7), parent=ice, seg=14, ring=8)
    lid = _E("permafrost bank top", parent=bank, loc=(0, 0, 0.54))
    LK.box("permafrost bank peat", (0, 0, 0.08), (BW, BD, 0.16), soil_mat("#4A3A2C"), bev=0.02, parent=lid)
    LK.box("permafrost bank sod", (0, 0, 0.2), (BW + 0.04, BD + 0.04, 0.08), moss_mat(), bev=0.03, parent=lid)
    _key(ice, "scale", [(0.0, Vector((1, 1, 1))), (0.12, Vector((1, 1, 1))), (0.6, Vector((1, 1, 0.12)))], s)
    _key(lid, "location", [(0.0, Vector((0, 0, 0.54))), (0.12, Vector((0, 0, 0.54))), (0.6, Vector((0, 0, 0.276)))], s)
    _key(lid, "rotation_euler", [(0.0, Euler((0, 0, 0))), (0.12, Euler((0, 0, 0))), (0.6, Euler((0.08, -0.05, 0)))], s)
    caused(s, ice, lid)
    pond = K.cyl("meltwater pond", tuple(bc - fh * 0.85 + Vector((0, 0, 0.006))), 0.9, 0.01, _mat("meltwater", "#3E4E52", rough=0.04), v=32)
    pond.scale = (1.0, 0.55, 1.0); pond.rotation_euler = (0, 0, by)
    _key(pond, "scale", [(0.0, Vector((0.6, 0.35, 1))), (0.15, Vector((0.6, 0.35, 1))), (0.6, Vector((1.1, 0.6, 1)))], s)
    caused(s, pond)
    # how far the sea goes: mile posts out across the plain, and the village tiny on the horizon
    pw = _mat("mile post wood", "#5A4A3A", rough=0.85); sw = _mat("mile sign white", "#ECEAE2", rough=0.5); sk_ = _mat("mile sign ink", "#B01E16", rough=0.5)
    for n_, (u_, d_) in enumerate(((0.14, 8.0), (0.42, 16.0), (0.66, 28.0))):
        q = s.at(u_, d_); sc_ = 1.0 + d_ / 14.0
        K.cyl(f"mile post {n_}", (q.x, q.y, 0.45 * sc_), 0.03 * sc_, 0.9 * sc_, pw, v=10)
        pl = K.box(f"mile post sign {n_}", (q.x, q.y, 0.9 * sc_), (0.5 * sc_, 0.02 * sc_, 0.24 * sc_), sw, bev=0.01 * sc_); pl.rotation_euler = (0, 0, by)
        K.text(f"mile post label {n_}", f"{n_ + 1} MI", tuple(Vector((q.x, q.y, 0.9 * sc_)) - fh * 0.02 * sc_), 0.16 * sc_, (math.pi / 2, 0, by), sk_, extrude=0.003)
    for n_, u_ in enumerate((0.3, 0.36, 0.45, 0.52)):
        q = s.at(u_, 55.0 + 3 * n_); q.z = 0.6
        stilt_house(f"far village house {n_}", q, by + math.radians(170 + 15 * n_), 130 + n_, 0.0, lit=(0,))
    sp = s.debris(Vector((0, 0, 0.05)) + fh * 0.6 - rt * 0.4, 70, 0.8, froth, speed=2.4, size=(0.012, 0.035), seed=46, up=1.9, spread=1.0, ground_z=0.05)
    sp += s.debris(Vector((0, 0, 0.05)) + fh * 1.2 + rt * 1.2, 40, 0.76, froth, speed=2.0, size=(0.012, 0.035), seed=47, up=1.6, spread=1.0, ground_z=0.05)
    # HE drives a survey stake to mark where the shore is, and the thawed ground swallows it under the mallet:
    # two blows, and each one sinks it a hand's width into the mush (judge, 2026-12-11: "drive a mile stake")
    STEP = Vector((-0.12, -0.12, 0.0))                     # his opening step: hand points are read before it
    rest = s.hand_point("R", (0.45, 0.9, -0.45), 0.0) + STEP
    rest0 = s.hand_point("R", (0.45, 0.9, -0.45), 0.0)       # he walks in with the mallet already in his hand
    STEP_T = 2.0 / s.DUR                                     # the step's share of the shot
    upp = s.hand_point("R", (0.45, 0.95, 0.05), 0.0) + STEP
    S = s.hand_point("R", (0.55, 0.85, -0.3), 0.0) + STEP
    from mathutils import Quaternion
    rr_ = (S - (s.hand_point("L", (0.55, 0.85, -0.3), 0.0) + STEP)); rr_.z = 0.0; rr_.normalize()   # out to his right
    kax = Vector((0, 0, 1)).cross(rr_).normalized()
    sx, sy = S.x + rr_.x * 0.2, S.y + rr_.y * 0.2; SK = 0.05
    stake = _E("survey stake", loc=(sx, sy, S.z - 0.015))
    LK.cyl("survey stake post", (0, 0, -0.3), 0.022, 0.6, _mat("stake wood", "#B89A6A", rough=0.7), v=10, parent=stake)
    LK.cyl("survey stake paint", (0, 0, -0.04), 0.023, 0.08, _mat("stake red", "#C8281E", rough=0.45), v=10, parent=stake)
    LK.box("survey stake flag", (0.06, 0, -0.06), (0.1, 0.004, 0.06), _mat("flag orange", "#F07A1A", rough=0.6), bev=0.0, parent=stake)
    t1h, t2h = 0.62, 0.78
    _key(stake, "location", [(0.0, Vector((sx, sy, S.z - 0.015))), (t1h, Vector((sx, sy, S.z - 0.015))), (t1h + 0.02, Vector((sx, sy, S.z - 0.015 - SK))),
                             (t2h, Vector((sx, sy, S.z - 0.015 - SK))), (t2h + 0.02, Vector((sx, sy, S.z - 0.015 - 2 * SK))), (1.0, Vector((sx, sy, S.z - 0.015 - 2 * SK)))], s)
    caused(s, stake)
    hm = _E("mallet")
    LK.cyl("mallet handle", (0, 0, 0.08), 0.012, 0.22, _mat("hammer wood", "#9A6B3E", rough=0.6), v=12, parent=hm)
    LK.box("mallet head", (0, 0, 0.2), (0.11, 0.045, 0.045), _mat("mallet head steel", "#5E6368", rough=0.35, metal=0.9), bev=0.006, parent=hm)
    S2 = S - Vector((0, 0, SK))
    s.act([(0.0, "step", (-0.12, -0.12), 2.0), (0.02, "look", Vector((sx, sy, S.z)), 1.0), (0.3, "face", "determined"),
           (0.72, "look", fh * 6, 1.0), (0.76, "face", "alarmed")])
    # his performance goes on FIRST, so the mallet rides his real walk: the hand point is read on every key of the step
    carry = [(0.43 * i / 12, s.hand_point("R", (0.45, 0.9, -0.45), 0.43 * i / 12)) for i in range(13)]
    s.handle(hm, carry + [(0.47, s.hand_point("R", (0.45, 0.9, -0.45), 0.47)), (0.55, upp), (t1h, S), (0.7, upp - Vector((0, 0, 0.03))), (t2h, S2), (0.88, S2 + Vector((-0.02, 0, 0.05))), (1.0, S2 + Vector((-0.02, 0, 0.05)))],
             side="R", back=None, both=False, under=0.0, lead=0.5)
    hm.rotation_mode = 'XYZ'
    for t_, a_ in ((0.0, 0), (0.47, 0), (0.55, 20), (t1h, 85), (0.7, 25), (t2h, 85), (0.88, 70), (1.0, 70)):
        hm.rotation_euler = Quaternion(kax, RAD(a_)).to_euler(); hm.keyframe_insert("rotation_euler", frame=D._F(s.T(t_)))
    mud = FX.ph_mat("brown_mud", scale=0.8, tint="#3E3226", name="bank mud", bump=1.0)
    for k_, th in enumerate((t1h, t2h)):
        sp += s.debris(Vector((sx, sy, 0.03)), 18, th, mud, speed=0.8, size=(0.01, 0.025), seed=60 + k_, up=0.8, spread=0.8, ground_z=0.0)
    nm = ["surging sea", "surge froth", "meadow", "ground", "sedge", "thaw pond", "debris", "permafrost bank", "meltwater pond", "mile post", "far village house", "house post", "fx ", "near sedge", "survey stake", "mallet"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.happens("sunset on dead-flat tundra pocked with thaw ponds: beside Data a bank of frozen ground cut open shows a thick band of white ice that melts away while the sod on top slumps down into the mud; then a sheet of sea races across the plain past mile posts marked 1 MI, 2 MI, 3 MI from the tiny village on the horizon, foaming at its edge, and runs over his feet in a burst of spray",
              [so, ice, lid] + sp, 0.05, 0.9, moves=[so, lid] + sp)
    s.happens("Data drives a survey stake into the thawed ground with a mallet, and each blow sinks it deeper into the mush", _meshes(stake), t1h - 0.02, t2h + 0.04, moves=[hm])
    return s.done()


def helicopter(name, loc, yaw, s, lift=(0.55, 1.0), up=3.2, drift=None):
    """a grey-green military helicopter on its skids: cabin with an open side door, glass nose, tail boom and fin,
    a four-blade main rotor and a tail rotor spinning the whole shot. It lifts off between lift[0] and lift[1]"""
    root = _E(name, loc=tuple(loc)); root.rotation_euler = (0, 0, yaw); root.scale = (1.35, 1.35, 1.35)
    olive = _mat("heli olive drab", "#4E5844", rough=0.5, metal=0.3); dark = _mat("heli dark", "#22261F", rough=0.5, metal=0.4)
    glass = _mat("heli glass", "#1E2A30", rough=0.05, metal=0.2)
    LK.sph(f"{name} cabin", (0, 0, 0.75), 0.6, olive, scale=(1.55, 0.95, 0.85), parent=root, seg=32, ring=16)
    LK.sph(f"{name} nose glass", (0.62, 0, 0.82), 0.42, glass, scale=(0.9, 0.85, 0.75), parent=root, seg=24, ring=12)
    LK.box(f"{name} door opening", (-0.05, -0.55, 0.72), (0.6, 0.06, 0.5), _mat("heli cabin dark", "#0E100E", rough=0.9), bev=0.02, parent=root)
    LK.capsule(f"{name} tail boom", (-0.7, 0, 0.95), (-2.6, 0, 1.15), 0.14, olive, parent=root, seg=16, rb=0.07)
    LK.box(f"{name} tail fin", (-2.6, 0, 1.45), (0.35, 0.05, 0.65), olive, bev=0.02, parent=root)
    for sd in (-1, 1):
        LK.capsule(f"{name} skid {sd}", (0.9, sd * 0.55, 0.05), (-0.8, sd * 0.55, 0.05), 0.035, dark, parent=root, seg=10)
        for x in (0.45, -0.45): LK.capsule(f"{name} strut {sd} {x}", (x, sd * 0.55, 0.05), (x, sd * 0.35, 0.4), 0.03, dark, parent=root, seg=8)
    LK.cyl(f"{name} mast", (0, 0, 1.45), 0.06, 0.25, dark, v=12, parent=root)
    rot = _E(f"{name} main rotor", parent=root, loc=(0, 0, 1.58))
    for k in range(4):
        b = LK.box(f"{name} main rotor blade {k}", (1.7 * math.cos(k * math.pi / 2), 1.7 * math.sin(k * math.pi / 2), 0), (3.3, 0.14, 0.025), dark, bev=0.005, parent=rot)
        b.rotation_euler = (0, 0, k * math.pi / 2)
    tr = _E(f"{name} tail rotor", parent=root, loc=(-2.62, 0.1, 1.5))
    for k in range(2):
        b = LK.box(f"{name} tail rotor blade {k}", (0, 0, 0), (0.06, 0.02, 0.6), dark, bev=0.003, parent=tr); b.rotation_euler = (0, k * math.pi / 2, 0)
    _lin_keys(rot, "rotation_euler", lambda x: Euler((0, 0, x * 26.0)), s)
    _lin_keys(tr, "rotation_euler", lambda x: Euler((0, x * 40.0, 0)), s)
    p0 = Vector(loc); drift = drift or Vector((0, 0, 0))
    for f in range(1, s.NF + 1, 2):
        x = (f - 1) / D.FPS / s.DUR; u = max(0.0, min(1.0, (x - lift[0]) / (lift[1] - lift[0])))
        root.location = p0 + Vector((0, 0, up * u * u)) + drift * (u ** 3); root.keyframe_insert("location", frame=f)
        root.rotation_euler = (0, -0.12 * u, yaw); root.keyframe_insert("rotation_euler", frame=f)
    return root, rot, tr


# ======================================================================================================= shot 5
def shot5():
    """a grey dawn on the village airstrip: gravel pad, the houses on posts far behind, a military helicopter turning
    its rotors. Beside Data a luggage cart already piled with the families' bags; he lifts one more suitcase onto it,
    then the helicopter with a family and a crewman sitting in its open door lifts off in a blast of grit and climbs away over the empty, half-sunk village and a house drifting in the flood"""
    s = D.Shot(globals(), "evacuation_helicopter_pad")
    s.sky("dawn", sun_az=60)
    s.hero(u=0.7, height=0.3, face_v=0.55, cam_h=1.45, yaw=-26)
    rt, fh, yc = basis(s)
    # the airstrip is the one high ground left: past its edge the land falls away under the flood
    gz = lambda x, y: 0.03 * FX.fbm(x * 0.4, y * 0.4, 14) - 0.09 * max(0.0, math.hypot(x, y) - 11.0)
    s.ground("gravel", area=(-40, 40, -6, 120), zfn=gz, step=0.4, tint="#9A948A")
    FX.water(area=(-80, 80, -6, 200), z=-0.3, col="#4A4636", wave=0.6, rough=0.08, drift=(0.4, 0.2), name="flooded village water")
    for k, (u, dp) in enumerate(((0.1, 22.0), (0.3, 25.0), (0.55, 21.0), (0.8, 24.0), (0.95, 20.0))):
        q = s.at(u, dp); q.z = -0.05 + 0.08 * (k % 2)
        stilt_house(f"village house {k}", q, yc + math.radians(180 + 9 * (k - 2)), 120 + k, -1.6)
    # a house adrift off the strip's end, half under, turning slowly away
    q = s.at(0.08, 15.0); q.z = -0.45
    dh = stilt_house("adrift house", q, yc + math.radians(150), 129, -0.5, wall="#6E8A9A", roof="#4E5458")["root"]
    _key(dh, "location", [(0.0, Vector(dh.location)), (1.0, Vector(dh.location) - rt * 0.8 + fh * 0.4)], s)
    _key(dh, "rotation_euler", [(0.0, Euler((0.12, 0.06, dh.rotation_euler.z))), (1.0, Euler((0.18, 0.02, dh.rotation_euler.z + 0.25)))], s); caused(s, dh)
    for o in [o for o in bpy.data.objects if o.name.startswith("adrift house post")]: bpy.data.objects.remove(o)
    for k in range(6):
        q = s.at(0.05 + 0.18 * k, 9.0); q.z = 0
        K.box(f"pad edge light {k}", (q.x, q.y, 0.06), (0.1, 0.1, 0.12), _mat("pad light amber", "#D9921E", rough=0.4, emit=2.0), bev=0.01)
    hq = s.at(0.32, 7.2); hq.z = 0.0
    # the pad's painted ring and H under the helicopter, and the strip's rain puddles
    pm_ = _mat("pad paint", "#D8C27A", rough=0.6)
    for j in range(48):
        a_ = j / 48 * 2 * math.pi; c_ = hq + Vector((math.cos(a_), math.sin(a_), 0)) * 2.1
        o = K.box(f"pad ring {j}", (c_.x, c_.y, gz(c_.x, c_.y) + 0.006), (0.26, 0.12, 0.01), pm_, bev=0.0); o.rotation_euler = (0, 0, a_ + math.pi / 2)
    hy = math.atan2(fh.y, fh.x)
    for dx in (-0.5, 0.5):
        c_ = hq + rt * dx; o = K.box(f"pad H leg {dx}", (c_.x, c_.y, gz(c_.x, c_.y) + 0.006), (0.16, 1.4, 0.01), pm_, bev=0.0); o.rotation_euler = (0, 0, hy - math.pi / 2)
    o = K.box("pad H bar", (hq.x, hq.y, gz(hq.x, hq.y) + 0.006), (1.0, 0.16, 0.01), pm_, bev=0.0); o.rotation_euler = (0, 0, hy - math.pi / 2)
    pud = _mat("strip puddle", "#8A96A4", rough=0.03, metal=0.85); rq = random.Random(53)
    for j in range(14):
        q_ = s.at(rq.uniform(-0.1, 1.1), rq.uniform(0.5, 9.0))
        if math.hypot(q_.x, q_.y) < 0.9 or math.hypot(q_.x - hq.x, q_.y - hq.y) < 2.4: continue
        o = K.sph(f"strip puddle {j}", (q_.x, q_.y, gz(q_.x, q_.y) + 0.01), rq.uniform(0.1, 0.28), pud, scale=(1.0, rq.uniform(0.4, 0.8), 0.015), seg=16, ring=6)
        o.rotation_euler = (0, 0, rq.uniform(0, 6))
    s.glow(s.at(0.5, 9.0) + Vector((0, 0, 0.3)), power=20.0, col=(1.0, 0.6, 0.2), r=0.5, name="pad edge glow")
    heli, rot, tr = helicopter("military helicopter", hq, yc + math.radians(-15), s, lift=(0.55, 1.0), up=3.0, drift=fh * 5.0 - rt * 1.0)
    caused(s, heli, rot, tr)
    # the family aboard, sat in the open door, and a crewman in a helmet beside them
    for nm_, sh_, h_, x_ in (("evacuee dad", "#2E4A6A", 0.5, -0.22), ("evacuee kid", "#D8A030", 0.38, -0.02), ("evacuee mum", "#8A3A4A", 0.48, 0.14)):
        pp = person(nm_, sh_, h=h_); _P(pp, heli); pp.location = (x_, -0.7, 0.47); pp.rotation_euler = (0, 0, 0)
    cm = person("heli crewman", "#4E5844", pants="#3A4234", h=0.74); _P(cm, heli); cm.location = (0.4, -0.75, 0.08)
    LK.sph("heli crewman helmet", (0.4, -0.75, 0.08 + 0.74 * 1.06 / 1.2), 0.074, _mat("crew helmet", "#3A4234", rough=0.4), scale=(1.0, 1.05, 0.9), parent=heli, seg=16, ring=8)
    dust = s.dust(hq + Vector((0, 0, 0.05)), 0.5, w=4.0, h=1.4, dur=2.5, col=(0.7, 0.66, 0.6), dens=1.4, seed=5)
    grit = s.debris(hq + Vector((0, 0, 0.05)) + fh * 0.0, 50, 0.52, FX.ph_mat("gravel_floor_02", scale=0.2, name="flying grit"), speed=2.6, size=(0.01, 0.03), seed=52, up=0.8, spread=1.6, ground_z=0.02)
    # the luggage cart at his side, piled with the families' bags, and the suitcase he lifts onto it
    land = s.hand_point("R", (0.2, 0.88, -0.4), 0.0); top = land.z - 0.185
    ob = Vector((land.x, land.y, 0)).normalized()
    cc = Vector((land.x, land.y, 0)) + ob * 0.19
    cart = _mat("cart steel", "#5A6064", rough=0.4, metal=0.7)
    deck = K.box("luggage cart deck", (cc.x, cc.y, top - 0.02), (0.42, 0.34, 0.03), FX.ph_mat("weathered_planks", scale=0.5, tint="#7A6450", name="cart planks"), bev=0.005); deck.rotation_euler = (0, 0, math.atan2(ob.y, ob.x))
    for sx in (-1, 1):
        for sy in (-1, 1):
            lp = cc + ob * (sx * 0.18) + Vector((-ob.y, ob.x, 0)) * (sy * 0.14)
            K.cyl(f"luggage cart leg {sx} {sy}", (lp.x, lp.y, (top - 0.035) / 2), 0.015, top - 0.035, cart, v=8)
    bags = [("#2E4A6E", (0.24, 0.16, 0.14)), ("#7A2E26", (0.2, 0.14, 0.12)), ("#3E5A3A", (0.18, 0.13, 0.1))]
    for k, (c_, sz) in enumerate(bags):
        q = cc + ob * 0.1 + Vector((-ob.y, ob.x, 0)) * (0.1 - 0.1 * k)
        K.box(f"family bag {k}", (q.x, q.y, top + sz[2] / 2 + (0.0 if k != 1 else 0.0)), sz, _mat(f"bag {c_}", c_, rough=0.7), bev=0.02)
    case = _E("suitcase")
    LK.box("suitcase body", (0, 0, -0.1), (0.22, 0.08, 0.16), _mat("suitcase yellow", "#C9A030", rough=0.55), bev=0.015, parent=case)
    LK.box("suitcase handle", (0, 0, -0.008), (0.07, 0.015, 0.025), _mat("suitcase handle", "#2A2420", rough=0.6), bev=0.004, parent=case)
    s.handle(case, [(0.0, (0.25, 0.8, -0.42)), (0.14, (0.25, 0.8, -0.3)), (0.34, land)], side="R", both=False, under=0.0, back=None, lead=0.5)
    nm = ["gravel", "ground", "sedge", "village house", "house post", "pad edge", "military helicopter", "dust", "debris", "flying grit", "luggage cart", "family bag", "suitcase", "fx ", "flooded village water", "adrift house", "evacuee", "heli crewman", "pad ring", "pad H", "strip puddle"]
    s.touch = tuple(f"{x}:{y}" for x in nm for y in nm)
    s.act([(0.02, "look", case), (0.04, "face", "sad"), (0.42, "look", heli, 1.0), (0.5, "face", "worried"), (0.62, "look", hq + Vector((0, 0, 2.2)), 1.2), (0.7, "sad", None, 1.4)])
    s.happens("a grey dawn on the village airstrip: beside Data a luggage cart piled with the families' bags; he lifts one more suitcase onto it, then the military helicopter on the gravel pad with a family and a crewman sitting in its open door lifts off in a blast of grit and climbs away over the empty, half-sunk village and a house drifting in the flood",
              [heli, case] + grit, 0.05, 0.9, moves=[heli, case] + grit)
    return s.done()

SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
