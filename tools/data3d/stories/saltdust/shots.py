"""Utah's Great Salt Lake is drying into poison dust (University of Utah, Kevin Perry, 2025: overuse exposed 800 square
miles of lakebed, every arsenic sample above what the EPA deems healthy, by more than ten times, "not being caused by
drought"; Think Global Health 2024: a crust of salt and clay holds it down, cold fronts carry it over the 2.5 million
people of the Wasatch Front, the lake down nearly seven metres since the mid-1980s, the decline is human water
diversions). Five built places, a planned size and move each, and Data does the work in every one: a Salt Lake City
park where a brown dust wall rolls over the houses and turns his tray of green Jell-O brown (medium, orbit); the old
marina, where the lake slides away into the distance past a sailboat lying on white bed while he tops it up with a
watering can (wide, crane); the bare bed close up, where his rock hammer cracks the white crust off the dark mud under
it and the wind tears the flakes away (close, push); a canal where he waters a green lawn with a hose while the
channel to the lake runs dry (medium, orbit); a river headgate where he spins the handwheel, the gate lifts and the
river runs back out over the white bed, darkening it, and the gulls come down to it (medium-wide, crane)."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
DUST = (0.6, 0.47, 0.33)                 # the one colour of the lakebed dust in the air, in every shot
CRUST = "#ECE7DB"                        # the white salt crust
MUD = "#3B342C"                          # the dark mud under it


def _P(o, parent):
    o.parent = parent; o.matrix_parent_inverse.identity(); return o


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _E(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o


def _keyloc(s, o, keys):
    for t, v in keys:
        o.location = v; o.keyframe_insert("location", frame=D._F(s.T(t)))


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def _keyrot(s, o, keys):
    o.rotation_mode = 'XYZ'
    for t, v in keys:
        o.rotation_euler = tuple(RAD(a) for a in v); o.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))


def caused(s, *objs):
    flat = []
    for o in objs:
        if isinstance(o, (list, tuple)): flat += [x for x in o if hasattr(x, "name")]
        elif hasattr(o, "name"): flat.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in flat}


def hang(parent, parts):
    bpy.context.view_layer.update()
    for o in parts:
        mw = o.matrix_world.copy(); o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted(); o.matrix_world = mw


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def pave(name, area, aid, tint=None, scale=1.2, z=0.0, bump=1.0, zfn=None):
    m = FX.ph_mat(aid, scale=scale, tint=tint, name=f"{name} {aid}", bump=bump)
    o = FX.grid(name, area[0], area[1], area[2], area[3], zfn or (lambda x, y: 0.0), m, step=max(0.5, (area[1] - area[0]) / 60))
    o.location.z = z
    return o


def crust_mat(name="salt crust"):
    return FX.ph_mat("snow_02", scale=1.6, tint=CRUST, name=name, bump=1.2)


def mud_mat(name="lake mud"):
    return FX.ph_mat("brown_mud", scale=1.0, tint=MUD, name=name, bump=1.4)


def mountains(name, y0, y1, x0=-160, x1=160, h=38.0, seed=3, z=0.0):
    """the Wasatch: a far ridge of rock and dry grass behind everything"""
    m = FX.ph_mat("rock_face", scale=8.0, tint="#8F8676", name=f"{name} rock", bump=1.0)
    def zf(x, y):
        u = (y - y0) / (y1 - y0)
        return z + h * max(0.0, min(1.0, u * 1.6)) * (0.55 + 0.6 * FX.fbm(x * 0.012, y * 0.02, seed=seed))
    return FX.grid(name, x0, x1, y0, y1, zf, m, step=3.0)


def city(s, y0, y1, x0, x1, z=0.0, seed=0, gap=0.4, name="house"):
    """rows of Salt Lake City houses: red brick and pale siding"""
    rnd = random.Random(seed); out = []; y = y0; k = 0
    walls = ["#A65E46", "#C9B79C", "#E8E1D3", "#8E5A44", "#B8C2C8", "#D9C9A8"]
    roofs = ["#3E3A38", "#5A4A40", "#4A4E52"]
    while y < y1:
        x = x0
        while x < x1:
            w = rnd.uniform(1.8, 2.8)
            hs = FX.house(name=f"{name} {k}", loc=(x + w / 2, y, z), yaw=0.0, w=w, d=rnd.uniform(1.8, 2.6), h=rnd.uniform(1.4, 2.4),
                          wall=walls[rnd.randrange(len(walls))], roof=roofs[rnd.randrange(len(roofs))], seed=seed * 100 + k, storeys=rnd.choice([1, 1, 2]))
            out.append(hs); x += w + gap; k += 1
        y += 3.4
    return out


def haboob_mat(name, col, dens=0.06, glow=0.009):
    """churned lakebed hanging in the air: a homogeneous volume in each billow (one step for Cycles, no noise march)"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (*K.lin(col), 1); pv.inputs["Density"].default_value = dens
    pv.inputs["Anisotropy"].default_value = 0.25
    pv.inputs["Emission Color"].default_value = (*K.lin(col), 1); pv.inputs["Emission Strength"].default_value = glow
    nt.links.new(pv.outputs[0], out.inputs["Volume"])
    return m


def haboob(s, name, y0, y1, H, x_from, x_to, t0=0.0, t1=1.0, r=None, lean=0.28, depth=None, seed=1, col="#B08A62", dens=0.06, z0=-2.0):
    """the wall of dust as a thing with a FRONT: a cliff of billowing lumps from y0 to y1 (away from the lens), H high,
    its top torn and curling forward, the storm banked up behind it; it rolls across the lens (+x) from x_from to x_to
    between t0 and t1, its billows boiling as it comes (chicagodust's wall, the system's proven haboob)"""
    rnd = random.Random(seed); m = haboob_mat(f"haboob {col} {dens}", col, dens)
    r = r or H / 9.0; L = depth or H * 1.2
    rt, fh, _ = basis(s); ax = rt; side = fh
    root = _E(name); lumps = []
    ny = max(3, int((y1 - y0) / (r * 1.15))); rows = max(3, int(H / (r * 0.95)))
    pts = []
    for i in range(rows + 1):
        zr = H * i / rows
        for j in range(ny + 1):
            pts.append((lean * zr, y0 + (y1 - y0) * (j + rnd.uniform(-0.35, 0.35)) / ny, zr, i == rows))
    nx = max(3, int(L / (r * 1.1)))
    for c in range(1, nx + 1):
        xb = -L * c / nx; hc = H * (0.8 + 0.25 * rnd.random())
        for i in range(rows + 1):
            zr = hc * i / rows
            pts.append((xb + lean * zr * 0.4, y0 + rnd.uniform(-0.4, 0.4) * r, zr, i == rows))
        for j in range(1, 4):
            pts.append((xb + rnd.uniform(-0.5, 0.5) * r, y0 + (y1 - y0) * j / 4.0, hc, True))
    for xx, yy, zr, top in pts:
        k = zr / max(H, 1e-3)
        rr = r * (0.8 + 0.8 * k) * rnd.uniform(0.85, 1.3)
        xx += rnd.uniform(-0.35, 0.35) * rr
        zz = z0 + zr + rnd.uniform(-0.2, 0.2) * rr + (rnd.uniform(0.0, 0.5) * rr if top else 0.0)
        l_ = K.sph(f"{name} billow", (0, 0, 0), 1.0, m, scale=(rr * rnd.uniform(0.85, 1.1), rr * rnd.uniform(0.9, 1.2), rr * rnd.uniform(0.55, 0.8)), seg=18, ring=10)
        _P(l_, root); l_.location = tuple(ax * xx + side * yy + Vector((0, 0, zz)))
        l_.rotation_euler = (rnd.uniform(0, 6.3), rnd.uniform(0, 6.3), rnd.uniform(0, 6.3))
        sc = Vector(l_.scale); g = rnd.uniform(1.05, 1.2); sp = rnd.uniform(-0.6, 0.6)
        l_.scale = sc * 0.92; l_.keyframe_insert("scale", frame=D._F(s.T(0.0)))
        l_.scale = sc * g; l_.keyframe_insert("scale", frame=D._F(s.T(1.0)))
        e0 = Euler(l_.rotation_euler); l_.keyframe_insert("rotation_euler", frame=D._F(s.T(0.0)))
        l_.rotation_euler = (e0.x + sp, e0.y, e0.z + sp * 0.5); l_.keyframe_insert("rotation_euler", frame=D._F(s.T(1.0)))
        lumps.append(l_)
    for l_ in lumps:
        ad = l_.animation_data
        if ad and ad.action:
            for fc in FX._fcurves(ad.action):
                for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    p0 = ax * x_from; p1 = ax * x_to
    root.location = p0; root.keyframe_insert("location", frame=D._F(s.T(0.0)))
    root.location = p0; root.keyframe_insert("location", frame=D._F(s.T(t0)))
    root.location = p1; root.keyframe_insert("location", frame=D._F(s.T(t1)))
    if root.animation_data and root.animation_data.action:
        for fc in FX._fcurves(root.animation_data.action):
            for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    caused(s, *lumps)
    for l_ in lumps: l_.visible_shadow = True
    return root, lumps


def key_color(s, m, keys):
    """a material's colour keyed over the shot: [(t, hex)]"""
    b = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    for t, hx in keys:
        b.default_value = (*K.lin(hx), 1); b.keyframe_insert("default_value", frame=D._F(s.T(t)))


def jet(s, name, a, b, t_on, t_off, w=0.05):
    """a stream of water from a to b: the kit's gas, white, turned along the stream (firestorm's hose spray)"""
    a = Vector(a); dv = Vector(b) - a; L = max(dv.length, 0.05)
    o = FX.gas(name, (0, 0, 0), w=w, h_fire=0.02, h_smoke=L, lean=(0.0, 0.0), fire=0.0, flame_d=0.0, smoke_d=9.0,
               smoke=(0.85, 0.92, 0.97), rise=4.0, keys=[(0.0, 0.0), (s.T(t_on), 0.0), (s.T(t_on + 0.04), 1.0), (s.T(t_off), 1.0), (s.T(min(1.0, t_off + 0.04)), 0.0), (s.T(1.0), 0.0)],
               spread=0.06, foot=0.02)
    o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = dv.to_track_quat('Z', 'Y'); o.location = a + dv * 0.5
    s._caused = getattr(s, "_caused", set()) | {o.name}
    return o


def sailboat(name, loc, yaw=0.0, tilt=14.0):
    """a small white sailboat lying on its keel on the dry bed: hull, cabin, mast, furled sail"""
    root = _E(name, loc=loc); root.rotation_euler = (RAD(tilt), 0, RAD(yaw))
    hull = _mat("boat hull white", "#EEF0EE", rough=0.35); trim = _mat("boat hull stripe", "#1F4E79", rough=0.4)
    h = K.sph(f"{name} hull", (0, 0, 0.55), 1.0, hull, scale=(0.95, 3.0, 0.55), seg=32, ring=16); _P(h, root)
    st = K.sph(f"{name} hull stripe", (0, 0, 0.72), 1.0, trim, scale=(0.97, 3.02, 0.08), seg=32, ring=8); _P(st, root)
    K.box(f"{name} deck", (0, 0, 1.02), (1.5, 4.2, 0.06), _mat("boat deck teak", "#B08A5A", rough=0.6), bev=0.02).parent = root
    c = K.box(f"{name} cabin", (0, -0.3, 1.3), (1.1, 1.6, 0.5), hull, bev=0.08); _P(c, root); c.location = (0, -0.3, 1.3)
    for o in root.children: o.matrix_parent_inverse.identity()
    for o in list(root.children):
        if o.name.startswith(f"{name} deck"): o.location = (0, 0, 1.02)
    m = K.cyl(f"{name} mast", (0, 0.4, 3.6), 0.06, 5.2, _mat("boat mast alloy", "#C8CCD0", rough=0.3, metal=0.8), v=12); _P(m, root); m.location = (0, 0.4, 3.6)
    b = K.cyl(f"{name} boom", (0, 1.3, 1.6), 0.05, 1.9, _mat("boat mast alloy", "#C8CCD0"), rot=(RAD(90), 0, 0), v=10); _P(b, root); b.location = (0, 1.3, 1.6)
    sl = K.cyl(f"{name} furled sail", (0, 1.3, 1.72), 0.11, 1.8, _mat("sail cover blue", "#2A5C8A", rough=0.8), rot=(RAD(90), 0, 0), v=12); _P(sl, root); sl.location = (0, 1.3, 1.72)
    return root


def hand_tool(s, name, keys, length=0.3, head=(0.14, 0.05, 0.05), head_mat=None, handle_mat=None, side="R"):
    """a hand tool held by the top of its handle, the head at the bottom (a hammer swung down at the ground)"""
    tm = _E(name)
    K.cyl(f"{name} handle", (0, 0, -length / 2), 0.016, length, handle_mat or _mat("tool hickory", "#A0743E", rough=0.6), v=10, parent=tm)
    K.box(f"{name} head", (0, 0, -length), head, head_mat or _mat("tool steel", "#3A3E42", rough=0.35, metal=0.85), bev=0.006, parent=tm)
    s.handle(tm, keys, side=side, back=None, both=False, under=0.0, lead=0.9)
    return tm


# ============================================================ 1: the dust wall and the Jell-O
def shot1():
    """FEELING: danger (the cold open). TECHNIQUE: MEDIUM (about 0.3), a slow orbit. Blocking: Data at frame left on the
    lawn of a Salt Lake City park, a tray of green Jell-O in both hands, the red brick houses behind him and the
    Wasatch ridge far behind them. Performance: the brown wall of lakebed dust is already over the left of the houses
    and rolls right across them; a gull bolts off the picnic table; the first gusts hit him and his green Jell-O goes
    brown under the dust; he looks down at it, then at us."""
    s = D.Shot(globals(), "city_park_jello_dust_wall")
    s.sky("afternoon", sun_az=-55, strength=1.0)
    s.hero(u=0.3, height=0.3, face_v=0.34, cam_h=0.5, yaw=14)
    rt, fh, yc = basis(s)
    pave("park lawn", (-60, 60, -8, 40), "leafy_grass", tint="#7E9A52", scale=1.4)
    pave("park path", (-60, 60, 3.2, 4.4), "concrete_floor_02", tint="#C8C2B6", scale=1.0, z=0.01)
    city(s, 6.0, 16.0, -18, 18, seed=4, name="park house")
    s.grove(["grass_medium_02", "grass_bermuda_01"], 16, depth=(1.2, 6.0), seed=2, name="park grass")
    s.grove(["shrub_04", "island_tree_01"], 5, u=(-0.3, 1.3), depth=(4.5, 9.0), clear=2.0, seed=5, name="park trees")
    mountains("wasatch ridge", 70.0, 140.0, h=34.0)
    tbl = _mat("picnic table wood", "#8A6440", rough=0.7)
    tp = s.at(0.72, 3.0)
    K.box("picnic table top", (tp.x, tp.y, 0.38), (1.4, 0.6, 0.04), tbl, bev=0.01)
    for dx in (-0.55, 0.55):
        K.box("picnic table leg", (tp.x + dx, tp.y, 0.18), (0.05, 0.55, 0.36), tbl, bev=0.005)
    # THE TRAY: green Jell-O in both his hands from the first frame, lifted a little when he looks down at it
    tray = _E("jello tray")
    K.box("jello tray metal", (0, 0, 0.0), (0.34, 0.22, 0.015), _mat("tray steel", "#B8BCC0", rough=0.3, metal=0.8), bev=0.004, parent=tray)
    jm = K.mat("jello glow green", "#3FBF3A", rough=0.12)
    jb = jm.node_tree.nodes["Principled BSDF"]; jb.inputs["Emission Color"].default_value = (*K.lin("#3FBF3A"), 1); jb.inputs["Emission Strength"].default_value = 0.25
    K.cyl("jello mould", (0, 0, 0.055), 0.08, 0.09, jm, v=24, parent=tray)
    K.cyl("jello mould top", (0, 0, 0.105), 0.055, 0.02, jm, v=24, parent=tray)
    key_color(s, jm, [(0.0, "#3FBF3A"), (0.6, "#3FBF3A"), (0.78, "#7A6A3A"), (1.0, "#8A6E4A")])
    for t, v in ((0.0, 0.25), (0.6, 0.25), (0.78, 0.0)):
        jb.inputs["Emission Strength"].default_value = v; jb.inputs["Emission Strength"].keyframe_insert("default_value", frame=D._F(s.T(t)))
    caused(s, tray)
    s.act([(0.3, "step", (0.0, -0.3))])     # he backs away from the wall with the tray, toward us
    s.handle(tray, [(k / 20, (0.76, -0.4, -0.25) if k / 20 < 0.6 else (0.78, -0.4, -0.2)) for k in range(21)], back=None, both=True, lead=0.9)
    # THE WALL: already over the left of the houses as the shot opens, rolling right over the town and the park
    _r, wall = haboob(s, "fx dust wall", 18.0, 120.0, 46.0, -40.0, 34.0, r=6.0, lean=0.3, seed=5, depth=90.0, col="#B9936A", dens=0.12)
    gull = s.real("seagull", at=(tp.x + 0.2, tp.y, 0.4), yaw=200, height=0.35, name="park gull")
    g0 = Vector(gull.location)
    s.move(gull, [(0.0, g0, (0, 0, 200)), (0.42, g0, (0, 0, 200)), (0.6, g0 + Vector((2.0, 3.0, 2.2)), (10, 0, 160)), (1.0, g0 + Vector((7.0, 9.0, 4.5)), (10, 0, 150))], by="self", ease=False)
    caused(s, gull)
    for k, (u, d, tt) in enumerate(((-0.2, 3.5, 0.12), (0.2, 2.8, 0.22), (0.55, 2.4, 0.32), (0.9, 2.0, 0.42))):     # the first gusts sweep the lawn left to right
        p = s.at(u, d); s.dust(Vector((p.x, p.y, 0.05)), tt, w=1.0, h=0.4, dur=1.0, col=DUST, dens=1.6, seed=20 + k)
    s.sc.frame_set(D._F(s.T(0.6))); bpy.context.view_layer.update()
    s.dust(tray.matrix_world.translation + Vector((0, 0, 0.12)), 0.6, w=0.35, h=0.3, dur=1.0, col=DUST, dens=2.0, seed=31)    # the dust lands on the Jell-O
    s.sc.frame_set(1)
    for k, (u, d, tt) in enumerate(((0.1, 1.5, 0.58), (0.5, 1.2, 0.66), (0.85, 1.8, 0.74))):
        p = s.at(u, d); s.dust(Vector((p.x, p.y, 0.15)), tt, w=1.8, h=1.2, dur=1.6, col=DUST, dens=1.2, seed=3 + k)
    s.act([(0.02, "look", Vector(rt * -10.0 + fh * 30.0 + Vector((0, 0, 8.0)))), (0.04, "face", "alarmed"), (0.36, "look", gull, 0.6),
           (0.6, "look", tray, 0.8), (0.64, "face", "sad", 0.8), (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    nm = ["park lawn", "park path", "park house", "wasatch ridge", "picnic table", "fx dust wall", "park gull", "dust", "jello", "park grass", "park trees"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a Salt Lake City park a towering brown wall of lakebed dust rolls over the red brick houses toward Data; a gull bolts off the picnic table and the gusts hit him, and the green Jell-O on the tray in his hands goes brown under the dust",
              [tray] + wall[:8] + [gull], 0.0, 0.85, moves=[tray])
    s.orbit(0.0, 1.0, -8)
    return s.done()


# ============================================================ 2: the lake walks away from the marina
def shot2():
    """FEELING: dread. TECHNIQUE: WIDE (about 0.15), a crane up. Blocking: Data small at frame left at the end of a
    wooden marina pier that now stands on dry white bed; a sailboat lies on its keel beside the pier; far out, the
    lake. Performance: he tips his watering can over the white bed to top the lake up, while the water slides away
    from the pier into the distance, the white bed growing behind it; he looks at the can, at the lake, at us."""
    s = D.Shot(globals(), "white_lakebed_far_shore_dig")
    s.sky("day", sun_az=40, strength=1.1)
    s.hero(u=0.28, height=0.15, face_v=0.4, cam_h=1.3, yaw=-10)
    pave("lakebed crust", (-120, 120, -10, 140), "snow_02", tint=CRUST, scale=2.6, bump=1.0,
         zfn=lambda x, y: 0.04 * FX.fbm(x * 0.4, y * 0.4, seed=2))
    mountains("wasatch ridge", 170.0, 240.0, h=48.0, seed=5)
    wat = FX.water(area=(-200, 200, 0, 220), z=-0.02, col="#3E6E78", wave=0.25, name="great salt lake")
    lake = wat["water"] if isinstance(wat, dict) else wat
    _keyloc(s, lake, [(0.0, (0, 2.5, 0.03)), (0.15, (0, 2.5, 0.03)), (0.85, (0, 70.0, 0.03)), (1.0, (0, 72.0, 0.03))])
    caused(s, lake)
    # the marina pier: planks on pilings running from behind him out toward where the water was
    pm = FX.ph_mat("weathered_planks", scale=1.4, tint="#9C8A72", name="pier planks", bump=1.0)
    pl = _mat("piling wood", "#5E4A38", rough=0.8)
    for k in range(10):
        y = 1.2 + 1.6 * k
        K.box("pier deck", (0.9, y, 0.62), (1.4, 1.6, 0.08), pm, bev=0.01)
        for dx in (0.25, 1.55):
            K.cyl("pier piling", (dx, y - 0.6, 0.4), 0.08, 0.8, pl, v=12)
            K.cyl("pier piling waterline", (dx, y - 0.6, 0.62), 0.085, 0.06, _mat("piling old waterline", "#2E4A4E", rough=0.7), v=12)
    sailboat("stranded sailboat", (4.2, 7.0, 0.0), yaw=20, tilt=16)
    gp = Vector((-0.4, 3.2, 0.0)); GH = 3.6
    K.cyl("water gauge post", (gp.x, gp.y, GH / 2), 0.09, GH, _mat("gauge post wood", "#6A5440", rough=0.8), v=16)
    for k in range(12):
        K.cyl("water gauge band", (gp.x, gp.y, 0.15 + 0.3 * k), 0.093, 0.04, _mat("gauge band white" if k % 2 else "gauge band red", "#E8E4DA" if k % 2 else "#B8261C", rough=0.5), v=16)
    K.cyl("old water line", (gp.x, gp.y, GH - 0.3), 0.11, 0.45, _mat("old waterline salt ring", "#F2EFE6", rough=0.9), v=16)
    for dx in (0.25, 1.55):
        for k in range(10):
            K.cyl("piling bathtub ring", (dx, 1.2 + 1.6 * k - 0.6, 0.66), 0.088, 0.04, _mat("piling ring white", "#D8D4C8", rough=0.6), v=12)
    # THE CAN: in his right hand from the first frame, tipped to pour on the bed
    can = s.real("watering_can", at=(0, 0, 0), yaw=0, height=0.2, name="watering can")
    hold = s.hand_point("R", (0.55, 0.7, -0.15), 0.0)
    s.handle(can, [(0.0, hold), (0.25, hold), (0.35, hold + Vector((0.03, 0.0, 0.03))), (1.0, hold + Vector((0.03, 0.0, 0.03)))], side="R", back=None, both=False, lead=0.9)
    _keyrot(s, can, [(0.0, (0, 0, 0)), (0.25, (0, 0, 0)), (0.35, (0, 38, 0)), (0.8, (0, 38, 0)), (0.9, (0, 0, 0)), (1.0, (0, 0, 0))])
    s.sc.frame_set(D._F(s.T(0.4))); bpy.context.view_layer.update()
    p0 = can.matrix_world.translation + Vector((0.12, 0.0, 0.02))
    drops = [jet(s, "can water pour", p0, (p0.x + 0.06, p0.y, 0.0), 0.36, 0.8, w=0.025)]
    s.sc.frame_set(1)
    wet = K.cyl("can wet patch", (hold.x + 0.16, hold.y, 0.004), 0.12, 0.004, _mat("crust wet dark", "#9A9488", rough=0.2), v=24)
    _keyscale(s, wet, [(0.0, (0.05, 0.05, 1)), (0.38, (0.05, 0.05, 1)), (0.8, (1, 1, 1)), (1.0, (1, 1, 1))])
    caused(s, wet)
    s.act([(0.02, "turn", 20, 0.9), (0.04, "look", wet, 0.6), (0.05, "face", "determined"), (0.5, "look", Vector((0, 40.0, 0.0)), 0.9), (0.55, "face", "worried", 0.7),
           (0.84, "look", "lens", 1.0), (0.86, "face", "wry")])
    nm = ["lakebed crust", "wasatch ridge", "great salt lake", "pier", "stranded sailboat", "water gauge", "old water line", "piling bathtub ring", "watering can", "can water", "can wet patch"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at the end of an old marina pier that now stands on dry white lakebed, beside a sailboat lying on its keel, Data tips his watering can over the bed to top the lake up while the lake itself slides away into the distance and the white bed grows behind it",
              [can, lake] + drops[:4], 0.1, 0.9, moves=[can])
    s.crane(0.2, 1.0, 0.8)
    return s.done()


# ============================================================ 3: the crust cracks off the poison mud
def shot3():
    """FEELING: curiosity. TECHNIQUE: CLOSE (about 0.46), a push in. Blocking: Data close at frame left, crouched over the
    bare bed; the white salt crust in plates at his feet. Performance: three blows of his rock hammer crack the crust;
    the plates split and tip up, the black mud under them shows, and the wind tears flakes and dust off it and away
    to the right; he looks at the mud, at the dust going, at us."""
    s = D.Shot(globals(), "dry_marina_crust_storm")
    s.sky("evening", sun_az=-30, strength=1.0)
    s.hero(u=0.3, height=0.43, face_v=0.52, cam_h=0.9, yaw=16)
    pave("lakebed crust", (-40, 40, -6, 60), "snow_02", tint=CRUST, scale=1.6, bump=1.0, zfn=lambda x, y: 0.03 * FX.fbm(x * 0.6, y * 0.6, seed=4))
    mountains("wasatch ridge", 60.0, 120.0, h=26.0, seed=7)
    s.grove(["searsia_lucida", "wild_rooibos_bush"], 10, u=(-0.3, 1.3), depth=(3.0, 30.0), scale=(0.5, 0.9), clear=1.5, seed=8, name="dead brush")
    s.real("fence", at=(-14.0, 22.0, 0.0), yaw=8, height=1.0, name="old shore fence")
    s.act([(0.02, "turn", 38, 1.0)])
    hits = [s.hand_point("R", (0.65, 0.85, -0.45), 0.24), s.hand_point("R", (0.65, 0.85, -0.42), 0.36), s.hand_point("R", (0.65, 0.85, -0.45), 0.48)]
    L = 0.3; foot = hits[0] - Vector((0, 0, L)); c = Vector((foot.x, foot.y, 0.0)); c += Vector((c.x, c.y, 0.0)).normalized() * 0.12
    mud = K.box("arsenic mud", (c.x, c.y, 0.005), (0.9, 0.7, 0.012), mud_mat(), bev=0.0)
    rnd = random.Random(6); plates = []; cm = crust_mat("crust plate")
    for i in range(3):
        for j in range(3):
            px = c.x + (i - 1) * 0.28 + rnd.uniform(-0.02, 0.02); py = c.y + (j - 1) * 0.22 + rnd.uniform(-0.02, 0.02)
            o = K.box("crust plate", (px, py, 0.008), (0.27, 0.21, 0.014), cm, bev=0.004)
            o.rotation_euler = (0, 0, rnd.uniform(-0.2, 0.2)); plates.append(o)
    for k, o in enumerate(plates):
        p = Vector(o.location); d = Vector((p.x - c.x, p.y - c.y, 0)); d = d.normalized() if d.length > 1e-3 else Vector((1, 0, 0))
        tip = 0.0 if k == 4 else 1.0
        o.keyframe_insert("location", frame=D._F(s.T(0.0))); o.keyframe_insert("location", frame=D._F(s.T(0.47)))
        o.location = p + d * 0.06 + Vector((0, 0, 0.02 * tip)); o.keyframe_insert("location", frame=D._F(s.T(0.52)))
        e = Euler(o.rotation_euler); o.keyframe_insert("rotation_euler", frame=D._F(s.T(0.47)))
        o.rotation_euler = (e.x + tip * RAD(18) * (-d.y), e.y + tip * RAD(18) * d.x, e.z); o.keyframe_insert("rotation_euler", frame=D._F(s.T(0.52)))
    mid = plates[4]
    _keyscale(s, mid, [(0.0, (1, 1, 1)), (0.47, (1, 1, 1)), (0.5, (0.15, 0.15, 0.15)), (1.0, (0.15, 0.15, 0.15))])
    for t, h in ((0.0, False), (0.5, True)):
        mid.hide_render = h; mid.keyframe_insert("hide_render", frame=D._F(s.T(t)))
    caused(s, plates)
    tm = hand_tool(s, "rock hammer", [(0.0, s.hand_point("R", (0.5, 0.85, -0.42), 0.0)), (0.18, hits[0] + Vector((0, 0, 0.16))), (0.24, hits[0]),
                                       (0.3, hits[1] + Vector((0, 0, 0.16))), (0.36, hits[1]), (0.42, hits[2] + Vector((0, 0, 0.16))), (0.48, hits[2]),
                                       (0.54, hits[2] + Vector((0, 0, 0.16))), (1.0, hits[2] + Vector((0, 0, 0.16)))], length=L, head=(0.12, 0.04, 0.04))
    _keyrot(s, tm, [(0.0, (0, 0, 0)), (0.12, (0, 0, 0)), (0.18, (-55, 0, 0)), (0.24, (0, 0, 0)), (0.3, (-55, 0, 0)), (0.36, (0, 0, 0)),
                    (0.42, (-55, 0, 0)), (0.48, (0, 0, 0)), (0.56, (-30, 0, 0)), (1.0, (-30, 0, 0))])     # each blow is a swing: wound back, then down on the crust
    for k, t in enumerate((0.24, 0.36, 0.48)):
        s.dust(Vector((c.x, c.y, 0.03)), t, w=0.35, h=0.2, dur=0.8, col=(0.9, 0.88, 0.84), dens=1.4, seed=1.0 + k)
    # the wind takes it: flakes of crust and the dark dust under them go streaming off to the right
    flakes = []; fm = _mat("crust flake white", CRUST, rough=0.85)
    for k in range(14):
        t0 = 0.55 + 0.025 * k; p0 = Vector((c.x + rnd.uniform(-0.25, 0.25), c.y + rnd.uniform(-0.2, 0.2), 0.04))
        o = K.box("crust flake", tuple(p0), (0.05, 0.04, 0.012), fm, bev=0.0)
        s.move(o, [(0.0, p0, (0, 0, 0)), (t0, p0, (0, 0, 0)), (t0 + 0.12, p0 + Vector((1.2, 0.8, 0.5)), (60, 30, 20)), (1.0, p0 + Vector((4.5, 3.0, 1.2)), (150, 80, 40))], by="wind", ease=False)
        flakes.append(o)
    caused(s, flakes)
    for k, (dx, t) in enumerate(((0.2, 0.56), (1.6, 0.72))):
        s.dust(Vector((c.x + dx, c.y + 0.4 * dx, 0.05)), t, w=1.0 + 0.6 * k, h=0.6 + 0.4 * k, dur=1.4, col=DUST, dens=1.4, seed=10 + k)
    s.act([(0.04, "look", mud, 0.7), (0.05, "face", "determined"), (0.52, "look", mud, 0.6), (0.54, "face", "surprised", 0.6),
           (0.66, "look", Vector((c.x + 2.0, c.y + 1.5, 0.6)), 0.8), (0.84, "look", "lens", 1.0), (0.86, "face", "worried")])
    nm = ["lakebed crust", "wasatch ridge", "arsenic mud", "crust plate", "crust flake", "rock hammer", "dust", "dead brush", "stuck pickup", "old shore fence"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on the bare white lakebed Data cracks the salt crust with three blows of his rock hammer; the plates split and tip up, the black mud under them shows, and the wind tears crust flakes and dark dust off it and away",
              [tm, mud] + plates[:4] + flakes[:4], 0.15, 0.85, moves=[tm])
    s.push(0.3, 1.0, Vector((c.x, c.y, 0.2)), k=0.15)
    return s.done()


# ============================================================ 4: the river goes on the lawns
def shot4():
    """FEELING: unease (the turn). TECHNIQUE: MEDIUM (about 0.28), a slow orbit. Blocking: Data at frame left on a
    bright green lawn with a garden hose; behind him a concrete canal carries the river across the frame onto the
    lawns and fields, and a second channel branches off toward the white lakebed beyond the fence. Performance: he
    sprays the lawn with the hose and the sprinklers pop up and spray, while the channel to the lake drains to mud;
    he looks at the empty channel, then at us."""
    s = D.Shot(globals(), "farm_canal_lawn_sprinklers")
    s.sky("day", sun_az=60, strength=1.1)
    s.hero(u=0.24, height=0.28, face_v=0.4, cam_h=1.4, yaw=12)
    pave("green lawn", (-40, 40, -6, 5.0), "leafy_grass", tint="#5E9A3E", scale=1.2)
    pave("canal bank", (-40, 40, 5.0, 9.0), "concrete_floor_02", tint="#B9B4AA", scale=1.0)
    for k in range(5):     # the farm fields the canal waters, strips of green out to the bare white bed
        pave(f"farm field {k}", (-60 + 12.6 * k, -60 + 12.6 * (k + 1), 9.0, 40.0), "leafy_grass", tint=("#4E8A32" if k % 2 else "#6FA040"), scale=1.0, z=0.0)
    pave("lakebed crust", (3.0, 60, 9.0, 40.0), "snow_02", tint=CRUST, scale=2.2, bump=1.0)
    pave("lakebed crust far", (-60, 60, 40.0, 120), "snow_02", tint=CRUST, scale=2.2, bump=1.0)
    s.grove(["grass_medium_02", "grass_bermuda_01"], 14, depth=(1.0, 4.5), seed=3, name="lawn tufts")
    s.grove(["shrub_04"], 4, u=(-0.4, 0.3), depth=(2.5, 4.6), clear=1.5, seed=9, name="lawn shrubs")
    mountains("wasatch ridge", 130.0, 190.0, h=40.0, seed=9)
    # the canal: a concrete trough across the frame with the river in it
    cc = FX.ph_mat("concrete_wall_008", scale=1.5, tint="#A9A398", name="canal concrete", bump=1.0)
    K.box("canal floor", (0.0, 7.0, -0.55), (80.0, 2.2, 0.1), cc, bev=0.0)
    for y in (5.85, 8.15):
        K.box("canal wall", (0.0, y, -0.25), (80.0, 0.12, 0.7), cc, bev=0.01)
    river = FX.water(area=(-40, 40, 5.95, 8.05), z=-0.04, col="#3A7FA0", wave=0.4, drift=(0.8, 0.0), name="canal river")
    # the branch to the lake: a channel running off to the white bed, its water draining away
    K.box("lake channel floor", (5.0, 12.0, -0.5), (2.0, 8.0, 0.1), cc, bev=0.0)
    lw = FX.water(area=(4.0, 6.0, 8.2, 16.0), z=-0.2, col="#3D6A6E", wave=0.3, name="lake channel water")
    lwo = lw["water"] if isinstance(lw, dict) else lw
    _keyloc(s, lwo, [(0.0, (0, 0, 0.0)), (0.3, (0, 0, 0.0)), (0.85, (0, 0, -0.28)), (1.0, (0, 0, -0.28))])
    caused(s, lwo)
    K.box("channel mud bed", (5.0, 12.0, -0.44), (1.9, 7.8, 0.02), mud_mat("channel mud"), bev=0.0)
    s.real("fence", at=(-6.0, 9.4, 0.0), yaw=0, height=1.0, name="field fence")
    # sprinklers on the lawn: they pop up and throw arcs of water
    spm = _mat("sprinkler black", "#1E1E1E", rough=0.5); wm = _mat("spray water", "#B8DDEA", rough=0.05)
    spray = []
    for k, (u, d) in enumerate(((0.55, 2.4), (0.8, 3.4), (0.35, 4.2))):
        p = s.at(u, d); head = K.cyl("sprinkler head", (p.x, p.y, 0.03), 0.03, 0.06, spm, v=12)
        _keyloc(s, head, [(0.0, (p.x, p.y, -0.02)), (0.32 + 0.05 * k, (p.x, p.y, -0.02)), (0.36 + 0.05 * k, (p.x, p.y, 0.06)), (1.0, (p.x, p.y, 0.06))])
        caused(s, head)
        for j in range(3):
            a = 2 * math.pi * (j / 3 + 0.1 * k)
            spray.append(jet(s, "sprinkler spray", (p.x, p.y, 0.08), (p.x + 0.9 * math.cos(a), p.y + 0.9 * math.sin(a), 0.5), 0.37 + 0.05 * k, 0.95, w=0.07))
    caused(s, spray)
    # THE HOSE: the nozzle in his right hand from the first frame, the hose running back to a spigot
    noz = _E("hose nozzle")
    K.cyl("nozzle brass barrel", (0, 0, 0), 0.026, 0.08, _mat("nozzle brass", "#C8A040", rough=0.3, metal=0.9), rot=(0, RAD(90), 0), v=12, parent=noz)
    hp = s.hand_point("R", (0.6, 0.75, -0.1), 0.0)
    s.handle(noz, [(0.0, hp), (1.0, hp)], side="R", back=None, both=False, under=0.0, lead=0.9)
    hm = _mat("garden hose green", "#2E7D32", rough=0.5)
    sp = Vector((hp.x + 0.9, hp.y + 0.5, 0.0))
    K.cyl("hose spigot", (sp.x, sp.y, 0.25), 0.03, 0.5, _mat("spigot pipe", "#8A8F94", rough=0.35, metal=0.8), v=10)
    hose = s.tether("garden hose", noz, Vector((sp.x, sp.y, 0.06)), r=0.014, m=hm, sag=0.3)
    s.sc.frame_set(D._F(s.T(0.3))); bpy.context.view_layer.update()
    p0 = noz.matrix_world.translation.copy(); dd = Vector((p0.x, p0.y, 0)).normalized()
    hdrops = [jet(s, "hose spray", p0, p0 + dd * 1.0 + Vector((0, 0, -p0.z)), 0.26, 0.95, w=0.04)]
    s.sc.frame_set(1)
    s.act([(0.02, "turn", 34, 0.9), (0.04, "look", hdrops[0], 0.6), (0.05, "face", "happy"), (0.4, "look", Vector((5.0, 12.0, -0.3)), 0.9), (0.46, "surprised"),
           (0.84, "look", "lens", 1.0), (0.86, "face", "worried")])
    nm = ["green lawn", "canal", "lakebed crust", "farm field", "wasatch ridge", "lake channel", "field fence", "sprinkler head", "sprinkler spray", "spray water", "hose", "garden hose", "lawn tufts", "lawn shrubs", "channel mud", "hose nozzle", "hose spigot", "nozzle brass"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on a bright green lawn beside a canal that carries the river onto the lawns, Data sprays the grass with a garden hose and the sprinklers pop up and spray, while the channel that should carry the river on to the white lakebed drains to mud",
              [noz, lwo] + spray[:4] + hdrops, 0.08, 0.9, moves=[noz])
    s.orbit(0.0, 1.0, 9)
    return s.done()


# ============================================================ 5: the river goes back to the lake
def shot5():
    """FEELING: wonder (the answer, and the question). TECHNIQUE: MEDIUM-WIDE (about 0.18), a crane up. Blocking: Data at
    frame left on the concrete walk of a river headgate, its big handwheel at his hand; the gate holds the river back
    on the right; in front of it the white lakebed runs out to the far water. Performance: he spins the handwheel;
    the steel gate lifts, the river pours through and spreads out over the white bed, darkening it, and gulls come
    down to the new water; he turns to us."""
    s = D.Shot(globals(), "river_headgate_back_to_lake")
    s.sky("sunset", sun_az=-110, strength=1.0)
    s.hero(u=0.26, height=0.18, face_v=0.4, cam_h=1.2, yaw=-8)
    pave("lakebed crust", (-80, 80, -6, 140), "snow_02", tint=CRUST, scale=2.4, bump=1.0)
    mountains("wasatch ridge", 150.0, 220.0, h=44.0, seed=11)
    FX.water(area=(-200, 200, 90, 220), z=0.02, col="#4A6E78", wave=0.2, name="far lake")
    s.grove(["searsia_lucida", "wild_rooibos_bush"], 9, u=(-0.4, 0.4), depth=(2.5, 25.0), scale=(0.5, 0.9), clear=1.5, seed=12, name="shore brush")
    cc = FX.ph_mat("concrete_wall_008", scale=1.5, tint="#ABA59A", name="gate concrete", bump=1.0)
    G = s.at(0.62, 4.0); gx, gy = G.x, G.y
    K.box("headgate wall", (gx - 1.6, gy, 0.6), (1.2, 0.6, 1.2), cc, bev=0.02)
    K.box("headgate wall", (gx + 1.6, gy, 0.6), (1.2, 0.6, 1.2), cc, bev=0.02)
    K.box("headgate walk", (gx, gy, 1.25), (4.4, 0.7, 0.1), cc, bev=0.01)
    K.box("river pool floor", (gx, gy + 3.0, -0.35), (2.2, 5.0, 0.1), cc, bev=0.0)
    FX.water(area=(gx - 1.0, gx + 1.0, gy + 0.3, gy + 5.5), z=0.5, col="#3D6A6E", wave=0.3, name="held river")
    gate = K.box("headgate steel gate", (gx, gy, 0.55), (2.0, 0.08, 1.1), _mat("gate steel", "#5A6066", rough=0.4, metal=0.8), bev=0.01)
    _keyloc(s, gate, [(0.0, (gx, gy, 0.55)), (0.22, (gx, gy, 0.55)), (0.7, (gx, gy, 1.5)), (1.0, (gx, gy, 1.5))])
    caused(s, gate)
    # the river out over the bed: a sheet of water spreading from the gate, the crust under it going dark
    sheet = FX.water(area=(-6.0, 6.0, -10.0, 0.0), z=0.015, col="#4A7A82", wave=0.15, name="returning river")
    sh = sheet["water"] if isinstance(sheet, dict) else sheet
    sh.location = (gx, gy - 0.3, 0.0)
    _keyscale(s, sh, [(0.0, (0.02, 0.02, 1)), (0.35, (0.02, 0.02, 1)), (0.95, (1.0, 1.0, 1)), (1.0, (1.0, 1.0, 1))])
    caused(s, sh)
    wetm = _mat("crust wet dark", "#8A847A", rough=0.15)
    wet = K.cyl("wet crust", (gx, gy - 4.0, 0.008), 4.5, 0.006, wetm, v=48)
    _keyscale(s, wet, [(0.0, (0.02, 0.02, 1)), (0.4, (0.02, 0.02, 1)), (1.0, (1.0, 1.0, 1))])
    caused(s, wet)
    gulls = []
    for k, (dx, dy, t) in enumerate(((-2.0, -3.0, 0.62), (1.5, -5.0, 0.72))):
        g = s.real("seagull", at=(gx + dx, gy + dy, 6.0), yaw=160, height=0.35, name=f"lake gull {k}")
        g0 = Vector((gx + dx - 4.0, gy + dy + 6.0, 7.0)); g1 = Vector((gx + dx, gy + dy, 0.03))
        s.move(g, [(0.0, g0, (0, 0, 160)), (0.4, g0, (0, 0, 160)), (t, g1 + Vector((0, 0, 1.0)), (0, 0, 170)), (t + 0.12, g1, (0, 0, 180)), (1.0, g1, (0, 0, 180))], by="self", ease=True)
        gulls.append(g)
    caused(s, gulls)
    # THE HANDWHEEL: at his hand; he spins it two turns and the gate lifts
    s.act([(0.01, "turn", 24, 0.9)])
    hp = s.hand_point("R", (0.75, 0.35, -0.4), 0.2)
    Rw = 0.05; wx, wy, wz = hp.x, hp.y + Rw, hp.z - 0.06
    K.box("handwheel post", (wx, wy, wz / 2), (0.08, 0.08, wz), _mat("gate steel", "#5A6066"), bev=0.008)
    wheel = _E("headgate handwheel", loc=(wx, wy, wz))
    K.cyl("handwheel rim", (wx, wy, wz + 0.01), Rw, 0.02, _mat("wheel red", "#B8261C", rough=0.4), v=32, parent=wheel)
    for a in range(3):
        sk = K.box("handwheel spoke", (wx, wy, wz + 0.01), (2 * Rw, 0.012, 0.014), _mat("wheel red", "#B8261C"), bev=0.0, parent=wheel)
        sk.rotation_euler = (0, 0, RAD(60 * a))
    K.cyl("handwheel knob", (wx, wy - Rw, wz + 0.04), 0.014, 0.04, _mat("crank grip", "#222222", rough=0.6), v=10, parent=wheel)
    wheel.rotation_mode = 'XYZ'; t0, t1 = 0.22, 0.7
    for t, a in ((0.0, 0), (t0, 0), (t1, 720), (1.0, 720)):
        wheel.rotation_euler = (0, 0, RAD(a)); wheel.keyframe_insert("rotation_euler", frame=D._F(s.T(t)))
    caused(s, wheel)
    keys = []
    for i in range(25):
        t = t0 + (t1 - t0) * i / 24; a = RAD(-90 + 720 * i / 24)
        keys.append((t, Vector((wx + Rw * math.cos(a), wy + Rw * math.sin(a), wz + 0.1))))
    s.handle(_E("wheel hand point"), [(0.0, keys[0][1])] + keys + [(1.0, keys[-1][1])], side="R", back=None, both=False, under=0.0, lead=0.9)
    s.act([(0.03, "look", wheel, 0.6), (0.04, "face", "determined"), (0.4, "look", gate, 0.7), (0.5, "look", Vector((gx, gy - 4.0, 0.0)), 0.9), (0.54, "face", "happy", 0.6),
           (0.84, "look", "lens", 1.0), (0.86, "face", "wry")])
    nm = ["lakebed crust", "wasatch ridge", "far lake", "headgate", "river pool", "held river", "returning river", "wet crust", "lake gull", "handwheel", "shore brush"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("at a river headgate on the edge of the white lakebed Data spins the big red handwheel; the steel gate lifts and the river pours through and spreads out over the white bed, darkening the crust, and gulls come down to the new water",
              [wheel, gate, sh, wet] + gulls, 0.2, 0.95, moves=[wheel])
    s.crane(0.3, 1.0, 0.35)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
