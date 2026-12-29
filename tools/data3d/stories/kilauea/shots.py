"""Why Kilauea keeps shooting lava sky high (USGS Hawaiian Volcano Observatory, 2024-2026). The first story made the
way the reference reel caaleb sent on 2026-12-28 is made: the volcano is the subject of nearly every set-up, seen
from the air and from far off; every line is cut into two or three set-ups (s.cuts), about one every two seconds;
diagram set-ups stand in the same world (a lineup against the Statue of Liberty, the ground seen through); Data is
the watcher on the crater rim in a few of them."""
import math, random
import bpy
from mathutils import Vector
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
H = 16.0            # the fountain's height in this world
FAR = 46.0          # how far the vent is from where Data stands


def caused(s, *objs):
    flat = []
    for o in objs:
        if isinstance(o, dict): flat += [x for v in o.values() for x in (v if isinstance(v, (list, tuple)) else [v]) if hasattr(x, "name")]
        elif isinstance(o, (list, tuple)): flat += [x for x in o if hasattr(x, "name")]
        elif hasattr(o, "name"): flat.append(o)
    s._caused = getattr(s, "_caused", set()) | {o.name for o in flat}


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


_NM = ("vent gas", "vent pond", "kilauea fountain", "lava river", "ground", "far land", "crater fume", "liberty", "Data", "slice", "magma", "chamber gas",
       "giant soda bottle", "soda foam", "pond drain", "vent hole", "lava_field", "tap", "soda bottle", "soda fizz")
TOUCH = tuple(f"{a}:{b}" for a in _NM for b in _NM)      # everything here lies on, rises out of or stands in the crater


def P(v, z=0.0): return (v.x, v.y, z)


def tongue(vent, ang, length, width, seed, n=14):
    """the outline of one lava river running out from the vent, winding, wide at its toe"""
    rnd = random.Random(seed); d = Vector((math.cos(ang), math.sin(ang), 0)); side = Vector((-d.y, d.x, 0)); L, R = [], []
    for i in range(n + 1):
        u = i / n; c = vent + d * (3.0 + length * u) + side * math.sin(u * 5.0 + seed) * length * 0.08
        w = width * (0.55 + 0.9 * u + 0.25 * rnd.random())
        L.append((c.x + side.x * w, c.y + side.y * w)); R.append((c.x - side.x * w, c.y - side.y * w))
    return L + R[::-1]


def crater(s, fh, rt, seed=0, pool=7.0, heat=1.0, rivers=True):
    """the crater: a black lava floor ringed by its own barren walls (no trees: this is a summit caldera), a pond of
    lava round the vent and glowing rivers running out of it across the floor"""
    vent = fh * FAR
    s.ground(kind="lava_field", area=(-110, 110, -80, 150), relief=0.3, seed=seed, tint="#2A2826")
    FX.far_land(centre=(vent.x, vent.y), r0=56.0, r1=170.0, h=(22.0, 46.0), seed=seed, kind="lava_field", tint="#2E2B28", name="far land crater wall")
    pl = FX.lava_pool(centre=(vent.x, vent.y), r=pool, z=0.03, seed=seed, heat=heat, name="vent pond")
    caused(s, pl); s._pond = pl
    if rivers:
        a0 = math.atan2(-fh.y, -fh.x)
        for k, (da, ln, wd) in enumerate(((-0.5, 20, 0.9), (0.4, 24, 1.0), (1.3, 18, 0.8), (-1.5, 20, 0.8), (2.6, 18, 0.8), (-2.6, 16, 0.7))):
            fl = FX.lava_flow(tongue(vent, a0 + da, ln, wd, seed + k), z=0.02, thick=0.3, fresh=0.18, heat=1.3, seed=seed + k, name=f"lava river {k}")
            caused(s, fl)
    return vent


def KS(s, keys):
    """the kit's keys are in SECONDS; a story writes shares of the shot"""
    return None if keys is None else [(s.T(t), v) for t, v in keys]


def fountain(s, vent, keys=None, h=H, seed=1, off=None, on=0.0, surge=None, w=1.0, clots=700, clot_size=2.8, sink=1.3):
    """off / on: the share of the shot at which it cuts out / starts: no clot is thrown outside them. surge: [(share,
    0..1)] of its HEIGHT (the jet itself stands taller or drops; keys only thin it)"""
    f = FX.lava_fountain(base=(vent.x, vent.y, vent.z - sink), h=h + sink, w=w, clots=clots, seed=seed, keys=KS(s, keys), clot_size=clot_size, lean=(-0.2, 0.08), name="kilauea fountain",
                         until=None if off is None else s.T(off), t0=s.T(on), core=(0.0, 0.07))
    if surge:
        j = f["jet"]; z0 = j.location.z; half = z0 - (vent.z - sink)
        for t, k in surge:
            k = max(k, 0.02); j.scale = (1.0, 1.0, k); j.location.z = (vent.z - sink) + half * k
            j.keyframe_insert("scale", frame=D._F(s.T(t))); j.keyframe_insert("location", frame=D._F(s.T(t)))
    caused(s, f)
    return f


def fumes(s, vent, fh, rt, seed=0):
    """the crater breathes: pale gas rising off the floor and the far wall, so the sky behind the fountain is never one
    flat sheet"""
    for k, (a, b, w, h) in enumerate(((30, -26, 5.0, 16.0), (44, 20, 6.0, 20.0), (18, 34, 4.0, 13.0), (52, -8, 7.0, 24.0), (26, -44, 5.0, 15.0))):
        q = vent + fh * a + rt * b
        caused(s, FX.steam(base=(q.x, q.y, 0.0), w=w, h=h, lean=(-0.35, 0.1), dens=1.2, seed=seed + k * 1.7, name=f"crater fume {k}"))


def W(rt, fh, r, f, z=0.0):
    p = rt * r + fh * f
    return Vector((p.x, p.y, z))


def shot1():
    """FEELING: awe. From the air the fountain surges up past three Statues of Liberty stacked beside it; from low
    under the statues it stands far over the top torch; then Data in front, lit orange, the fountain behind him."""
    s = D.Shot(globals(), "crater_night_fountain_over_the_rim")
    s.sky("evening", sun_az=-150, strength=0.34)
    s.hero(u=0.3, height=0.22, yaw=20)
    s.enter((-0.4, 0.0), t1=0.3)
    rt, fh, yc = basis(s)
    vent = crater(s, fh, rt, seed=2)
    fountain(s, vent, surge=[(0.0, 0.7), (0.16, 1.0), (1.0, 1.0)])
    fumes(s, vent, fh, rt, seed=2)
    sh = H * 0.56 / 3                                    # three of them reach a little over half of it
    st = []
    for i in range(3):
        o = s.real("statue_of_liberty", at=P(vent + rt * 6.0, i * sh), yaw=math.degrees(yc) + 180, height=sh / D.U, name=f"liberty {i + 1}")
        st.append(o)
    caused(s, st)
    for i in range(3):                                   # the torches glow: each casts its light
        tq = vent + rt * 6.0; FX.glow_light((tq.x, tq.y, (i + 0.97) * sh), power=40.0, r=0.15, name=f"liberty torch {i + 1}")
    lq = vent + rt * 6.5 - fh * 5.0
    s.glow(Vector(P(lq, sh * 1.6)), power=1400.0, col=(1.0, 0.95, 0.85), r=1.5, name="statue flood light")
    s.subject(Vector(P(vent, H * 0.6)), 3.0); s.subject(st[1], 3.0); s.subject(Vector(P(vent, 1.0)), 3.0)
    C0 = s.C.copy()
    air = vent - fh * 34 + rt * 14
    s.cuts([(0.0, P(air, 9.0), P(vent + rt * 2.0, H * 0.55), dict(lens=30, to=P(air + fh * 7 - rt * 5, 7.0))),
            (0.40, P(vent - fh * 12 + rt * 3.6, 0.8), P(vent + rt * 3.4, H * 0.4), dict(lens=28, to=P(vent - fh * 11 + rt * 3.6, 1.4), look_to=P(vent + rt * 3.4, H * 0.46))),
            (0.74, (C0.x * 0.6, C0.y * 0.6, 0.22), (0.0, 0.0, 0.6), dict(lens=40, fstop=22, to=(C0.x * 0.55, C0.y * 0.55, 0.22)))])
    s.glow(Vector((C0.x * 0.4, C0.y * 0.4, 0.75)), power=18.0, col=(1.0, 0.62, 0.3), r=0.3, name="fountain light on Data")
    s.act([(0.0, "face", "alarmed", 1.5), (0.76, "whoa")])
    s.touch = TOUCH
    s.happens("at night a fountain of orange lava surges up out of a black crater floor until it stands far taller than three Statues of Liberty stacked beside it, and Data throws his hands up in front of it", [], 0.0, 1.0)
    return s.done()


def shot2():
    """FEELING: surprise, a joke. Close under the fountain, roaring; Data winds a valve wheel on a standpipe at the rim
    and the fountain behind him drops to nothing as the wheel stops; from above the crater is black, only the vent a
    dull red, gas rising where the fire was."""
    s = D.Shot(globals(), "crater_fountain_shuts_off_black")
    s.sky("evening", sun_az=-150, strength=0.34)
    s.hero(u=0.24, height=0.3, yaw=40)
    rt, fh, yc = basis(s)
    s.enter((-0.4, 0.2), t1=0.14)
    hp = s.hand_point("R", (0.5, 0.55, -0.1), 0.2)
    hr, hf = Vector((hp.x, hp.y, 0)).dot(rt), Vector((hp.x, hp.y, 0)).dot(fh)
    vent = crater(s, fh, rt, seed=5, heat=0.3, rivers=False)
    wheel = s.real("valve_wheel", at=(hp.x + fh.x * 0.03, hp.y + fh.y * 0.03, hp.z - 0.09), yaw=math.degrees(yc), height=0.18, name="tap wheel")
    st = _mat("tap grey pipe", "#8A9096", rough=0.4, metal=0.7)
    ps = W(rt, fh, hr, hf + 0.15)
    K.cyl("tap pipe stand", (ps.x, ps.y, (hp.z + 0.05) / 2 - 0.03), 0.03, hp.z + 0.11, st, v=20)
    red = _mat("tap wheel red", "#C22A1F", rough=0.38, metal=0.55)
    wz = hp.z - 0.12                                     # a red hand-wheel a viewer can read, wide of his hand, turning with the hub he winds
    bpy.ops.mesh.primitive_torus_add(major_radius=0.095, minor_radius=0.014, major_segments=48, minor_segments=10, location=(wheel.location.x, wheel.location.y, wz))
    rim = bpy.context.active_object; parts = [rim]
    for k in range(3):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.01, depth=0.19, vertices=10, location=rim.location, rotation=(math.pi / 2, 0, k * math.pi / 3))
        parts.append(bpy.context.active_object)
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = rim
    bpy.ops.object.join(); bpy.ops.object.shade_smooth()
    rim.name = "tap wheel rim"; rim.data.materials.append(red)
    bpy.context.view_layer.update()
    rim.parent = wheel; rim.matrix_parent_inverse = wheel.matrix_world.inverted()
    s.crank(wheel, 0.3, 0.75, turns=1.0, r=0.045)
    CUT = 0.7
    fountain(s, vent, keys=[(0.0, 1.0), (CUT, 1.0), (CUT + 0.05, 0.0), (1.0, 0.0)], seed=3, off=0.5,
             surge=[(0.0, 1.0), (0.32, 1.0), (0.45, 0.72), (0.58, 0.4), (CUT, 0.1), (CUT + 0.05, 0.03), (1.0, 0.03)])       # it sinks as he winds, turn by turn
    caused(s, FX.steam(base=(vent.x, vent.y, 0.5), w=6.0, h=40.0, keys=KS(s, [(0.0, 0.0), (CUT, 0.0), (CUT + 0.14, 1.0), (1.0, 1.0)]), lean=(-0.3, 0.1), dens=3.0, seed=9.0, name="vent gas after"))
    fumes(s, vent, fh, rt, seed=5)
    hot = s._pond; cold = FX.lava_pool(centre=(vent.x, vent.y), r=7.0, z=0.035, seed=5, heat=0.04, glow=0.4, name="vent pond crusted", rim=False)
    for o in list(hot["objects"]) + list(hot.get("lights", [])): s.appear(o, CUT + 0.05, show=False)      # the crater goes dark: the pond crusts over black
    for o in list(cold["objects"]) + list(cold.get("lights", [])): s.appear(o, CUT + 0.05)
    caused(s, wheel, cold)
    s.subject(Vector(P(vent, H * 0.4)), 3.0)
    C0 = s.C.copy()
    s.cuts([(0.0, P(vent - fh * 19 - rt * 6, 2.0), P(vent, H * 0.42), dict(lens=28, to=P(vent - fh * 16 - rt * 4, 1.6))),
            (0.24, (C0.x * 0.62, C0.y * 0.62, 0.74), (0.2, 0.0, 0.33), dict(lens=50, fstop=22, to=(C0.x * 0.62 + rt.x * 0.12, C0.y * 0.62 + rt.y * 0.12, 0.7))),
            (0.84, P(vent - fh * 19 + rt * 9, 6.0), P(vent, 3.5), dict(lens=32, to=P(vent - fh * 16 + rt * 10, 5.0), look_to=P(vent, 3.0)))])
    s.glow(Vector((C0.x * 0.4, C0.y * 0.4, 0.8)), power=30.0, col=(1.0, 0.95, 0.9), r=0.3, name="rim light on Data")
    s.act([(0.0, "face", "determined"), (0.78, "face", "surprised", 2.0)])
    s.touch = TOUCH
    s.happens("the fountain of lava roars out of the black crater; Data winds a tap wheel shut on a pipe at the rim, and as the wheel stops the fountain behind him drops to nothing and the crater goes dark", [wheel], 0.3, 0.65)
    return s.done()


Y0 = -0.9           # the slice: the world is cut open here, and the near face shows what is under the crater
DEEP = 12.0         # how far down the slice goes
VX = 9.0            # where the pipe comes up, across the picture from Data


def _mat(name, hexc, rough=0.5, metal=0.0, emit=0.0):
    return bpy.data.materials.get(name) or K.mat(name, hexc, rough=rough, metal=metal, emit=emit)


def _keyscale(s, o, keys):
    for t, v in keys:
        o.scale = v; o.keyframe_insert("scale", frame=D._F(s.T(t)))


def magma():
    return FX.lava_mat("magma", heat=2.0, fresh=1.0)


def section(s, seed=0, level=None, pipe=None, bubbles=0, grow=False, bottle=True, fountain_keys=None, gas=0, pipe_r=0.3):
    """THE GROUND SEEN THROUGH: the crater floor cut straight down in front of the lens. Dark rock DEEP metres down, a
    chamber of molten rock at the bottom, one narrow pipe up to the vent; a soda bottle as tall as the whole slice
    stands in front of the face beside them (its body the chamber, its neck the pipe). level: keys [(share, 0..1)] of
    how FULL the chamber is (a hollow cavern whose lava climbs; without it the chamber is full). pipe: keys of how
    wide the lava in the pipe is. bubbles: how many climb the pipe (grow: they swell as they climb). gas: how many
    bubbles crowd the chamber. Assumes the lens looks along +Y (hero yaw small): the slice is on the world's own axes."""
    rnd = random.Random(seed)
    s.ground(kind="lava_field", area=(-110, 110, Y0, 150), relief=0.2, seed=seed, tint="#2A2826")
    FX.far_land(centre=(0.0, 80.0), r0=118.0, r1=240.0, h=(56.0, 105.0), seed=seed, kind="lava_field", tint="#2E2B28", name="far land crater wall")
    rk = FX.ph_mat("gray_rocks", scale=3.0, tint="#3A3431", name="slice rock", bump=2.2)
    K.box("slice rock wall", (0.0, Y0 + 30.0, -DEEP / 2 - 0.02), (220.0, 60.0, DEEP), rk, bev=0.0)
    K.box("slice floor", (0.0, Y0 - 30.0, -DEEP - 0.05), (220.0, 60.0, 0.1), FX.ph_mat("gray_rocks", scale=3.0, tint="#1F1C1A", name="slice floor rock", bump=1.5), bev=0.0)
    cz = -DEEP + 2.6
    ch = K.sph("magma chamber", (VX, Y0 + 0.35, cz), 2.0, magma(), scale=(2.3, 0.5, 1.0), seg=48, ring=24)
    pp = K.cyl("magma pipe", (VX, Y0 + 0.06, (cz + 1.6) / 2), pipe_r, -(cz + 1.6) + 0.1, magma(), v=20)
    caused(s, ch, pp)
    top = lambda v: cz - 2.0 + 4.0 * v                                 # the lava's surface at that fullness
    if level:
        hol = K.sph("magma chamber hollow", (VX, Y0 + 0.45, cz), 2.08, FX.ph_mat("gray_rocks", scale=2.0, tint="#17120F", name="magma hollow rock", bump=2.0), scale=(2.3, 0.5, 1.0), seg=48, ring=24)
        cut = K.box("magma level box", (VX, Y0, top(level[0][1]) - 3.0), (12.0, 4.0, 6.0), _mat("magma level none", "#000000"), bev=0.0)
        cut.hide_render = True; cut.display_type = 'WIRE'
        for t, v in level:
            cut.location.z = top(v) - 3.0; cut.keyframe_insert("location", frame=D._F(s.T(t)))
        md = ch.modifiers.new("level", 'BOOLEAN'); md.operation = 'INTERSECT'; md.object = cut; md.solver = 'EXACT'
        caused(s, hol)
    if pipe: _keyscale(s, pp, [(t, (max(0.05, v), max(0.05, v), 1.0)) for t, v in pipe])
    s.glow(Vector((VX, Y0 - 2.5, cz)), power=2500.0, col=(1.0, 0.45, 0.12), r=2.0, keys=[(t, 0.2 + 0.8 * v) for t, v in level] if level else None, name="chamber glow")
    for k, dx in enumerate((-3.4, 0.0, 3.4)): s.glow(Vector((VX + dx, Y0 - 1.6, cz)), power=300.0 if dx == 0 else 120.0, col=(1.0, 0.6, 0.25), r=1.0, name=f"chamber gas light {k}")
    for k, (a, b, w, h) in enumerate(((-16, 24, 5.0, 18.0), (2, 34, 6.0, 22.0), (20, 22, 5.0, 16.0), (-4, 16, 4.0, 13.0), (30, 40, 7.0, 24.0))):     # the crater behind the slice breathes
        caused(s, FX.steam(base=(a, b, 0.0), w=w, h=h, lean=(-0.35, 0.1), dens=1.2, seed=seed + k * 1.7, name=f"crater fume {k}"))
    s.glow(Vector((VX - 3.0, Y0 - 14.0, -DEEP * 0.45)), power=30000.0, col=(0.75, 0.8, 1.0), r=6.0, name="slice fill light")
    bb = _mat("magma bubble", "#FFC56A", rough=0.2, emit=0.9); bs = []
    for k in range(bubbles):
        t0 = 0.72 * k / max(1, bubbles - 1) + rnd.uniform(-0.01, 0.01); t0 = max(0.0, t0); r = rnd.uniform(0.08, 0.11); x = VX + rnd.uniform(-0.5, 0.5) * pipe_r
        o = K.sph(f"magma bubble {k}", (x, Y0 - pipe_r - 0.08, cz + 1.2), r, bb, seg=14, ring=10)
        s.move(o, [(0.0, (x, Y0 - pipe_r - 0.08, cz + 1.2), None), (t0, (x, Y0 - pipe_r - 0.08, cz + 1.2), None), (min(1.0, t0 + 0.26), (x, Y0 - pipe_r - 0.08, -1.3), None), (1.0, (x, Y0 - pipe_r - 0.08, -1.3), None)], ease=False, by="water")
        if grow: _keyscale(s, o, [(t0, (1, 1, 1)), (min(1.0, t0 + 0.26), (3.2, 3.2, 3.2))])
        s.appear(o, t0); s.appear(o, min(1.0, t0 + 0.26), show=False); bs.append(o)
    for k in range(gas):                                                # the gas packed into the chamber: it is crowded with bubbles
        a = rnd.uniform(0, 6.28); u = rnd.random() ** 0.5; gx = VX + math.cos(a) * 4.2 * u; gz = cz + math.sin(a) * 1.75 * u
        o = K.sph(f"chamber gas {k}", (gx, Y0 - 0.2 - 0.48 * math.sqrt(max(0.0, 1 - u * u)), gz), rnd.uniform(0.03, 0.1), bb, seg=10, ring=6)
        if level:                                                       # a bubble is there once the lava has reached it
            tt = next((t for t, v in level if top(v) >= gz + 0.2), None)
            if tt is None: o.hide_render = True
            else:
                (ta, va), (tb, vb) = max(((p, q) for p, q in zip(level, level[1:]) if q[0] <= tt or p[0] < tt), key=lambda pq: pq[0][0], default=(level[0], level[0]))
                f = 0.0 if top(vb) == top(va) else (gz + 0.2 - top(va)) / (top(vb) - top(va))
                s.appear(o, min(0.99, max(0.0, ta + (tb - ta) * min(1.0, max(0.0, f)))))
    caused(s, bs)
    bt = None
    if bottle:
        bt = s.real("soda_bottle", at=(VX - 7.5, Y0 - 3.0, -DEEP), yaw=0, height=(DEEP - 0.5) / D.U, name="giant soda bottle")
        caused(s, bt)
    f = None
    if fountain_keys:
        on = min(t for t, v in fountain_keys if v > 0.5)
        f = FX.lava_fountain(base=(VX, Y0 + 1.2, -0.8), h=9.0, w=0.8, clots=500, seed=seed + 1, keys=KS(s, fountain_keys), clot_size=1.6, lean=(-0.2, 0.08), name="kilauea fountain", t0=s.T(on), core=(0.0, 0.07))
        caused(s, f)
    return dict(chamber=ch, pipe=pp, bubbles=bs, bottle=bt, fountain=f, cz=cz)


BESIDE = dict(at=(-1.7, -0.75, 0.42), look=(3.2, 0.6, 1.6))    # Data in front, the vent behind him across the picture


def shot3():
    """FEELING: curiosity. The crater floor cut open: the glowing chamber far below and a soda bottle as tall as the
    slice beside it; close on the chamber, crowded with bubbles; then Data at the lip shaking a bottle of soda."""
    s = D.Shot(globals(), "magma_chamber_and_shaken_soda_bottle")
    s.sky("evening", sun_az=-150, strength=0.34)
    s.hero(u=0.3, height=0.16, yaw=72)
    s.enter((-0.4, 0.0), t1=0.3)
    g = section(s, seed=3, bubbles=5, gas=240)
    cz = g["cz"]
    s.subject(g["chamber"], 3.0)
    T0, T1 = 0.46, 0.54                                       # he shoves a soda bottle taller than he is, and it rocks and fizzes over
    pop = s.real("soda_bottle", at=(0, 0, 0), yaw=0, height=1.3, name="soda bottle tall")
    s.lean(pop, T0, T1, r=0.1, grip=(0.82, 0.3, -0.1))
    bpy.context.view_layer.update()
    pop.rotation_mode = 'XYZ'
    for t, a in ((0.0, 0.0), (T1 - 0.02, 0.0), (T1 + 0.04, 11.0), (T1 + 0.1, -4.0), (T1 + 0.16, 10.0), (T1 + 0.22, -3.0), (T1 + 0.28, 8.0), (T1 + 0.36, 0.0), (1.0, 0.0)):
        pop.rotation_euler[1] = RAD(a); pop.keyframe_insert("rotation_euler", index=1, frame=D._F(s.T(t)))
    pq = Vector(pop.location)
    caused(s, pop, FX.steam(base=(pq.x, pq.y, 1.28 * D.U), w=0.1, h=0.8, keys=KS(s, [(0.0, 0.0), (T1 + 0.06, 0.0), (T1 + 0.14, 1.0), (1.0, 1.0)]), dens=18.0, seed=3.0, name="soda fizz", col=(1.0, 1.0, 1.0)))
    C0 = s.C.copy()
    s.cuts([(0.0, (VX - 3.5, Y0 - 30.0, -2.5), (VX - 3.5, Y0, -4.0), dict(lens=32, to=(VX - 3.5, Y0 - 30.0, -6.0), look_to=(VX - 3.5, Y0, -6.6))),
            (0.38, (VX + 1.0, Y0 - 9.0, cz + 0.4), (VX, Y0, cz), dict(lens=35, to=(VX - 0.6, Y0 - 7.5, cz + 0.2))),
            (0.64, (C0.x * 0.5 + 0.15, C0.y * 0.5, 0.4), (0.18, 0.0, 0.42), dict(lens=40, fstop=22, to=(C0.x * 0.45 + 0.15, C0.y * 0.45, 0.4)))])
    s.glow(Vector((C0.x * 0.4, C0.y * 0.4, 0.8)), power=14.0, col=(0.85, 0.88, 1.0), r=0.3, name="rim light on Data")
    s.act([(0.0, "face", "determined"), (0.72, "face", "surprised", 1.5)])
    s.touch = TOUCH
    s.happens("the crater floor is cut open like a slice of cake: far below the surface a chamber of glowing molten rock crowded with gas bubbles, a narrow pipe leading up from it, a giant soda bottle beside it, and Data at the lip shoves a soda bottle taller than he is, which rocks and fizzes over", [pop], 0.46, 0.9)
    return s.done()


def shot4():
    """FEELING: wonder. Close on the pipe: single bubbles swell as they climb; then Data in front as the vent behind
    him blasts into a fountain and drives him back; the giant bottle's foam jets out of its neck."""
    s = D.Shot(globals(), "narrow_pipe_bubbles_blast_out")
    s.sky("evening", sun_az=-150, strength=0.34)
    s.hero(u=0.3, height=0.24, yaw=8)
    s.enter((-0.4, 0.0), t1=0.3)
    g = section(s, seed=4, bubbles=42, grow=True, pipe_r=0.46, fountain_keys=[(0.0, 0.0), (0.4, 0.0), (0.46, 1.0), (1.0, 1.0)])
    cz = g["cz"]; bt = g["bottle"]
    s.subject(g["pipe"], 3.0)
    top = Vector((VX - 7.5, Y0 - 3.0, -0.4))
    caused(s, FX.steam(base=tuple(top), w=1.8, h=5.5, keys=KS(s, [(0.0, 0.0), (0.68, 0.0), (0.74, 1.0), (1.0, 1.0)]), dens=14.0, seed=2.0, name="soda foam", col=(1.0, 1.0, 1.0)))
    s.cuts([(0.0, (VX + 2.2, Y0 - 8.0, -6.5), (VX, Y0, -5.5), dict(lens=35, to=(VX + 1.6, Y0 - 7.0, -3.0), look_to=(VX, Y0, -2.2))),
            (0.45, BESIDE["at"], (3.2, 0.85, 1.6), dict(lens=28, fstop=22, to=(BESIDE["at"][0] - 0.2, BESIDE["at"][1] - 0.15, 0.42), look_to=(3.2, 0.85, 2.4))),
            (0.70, (VX - 4.0, Y0 - 12.0, 4.0), (VX - 7.3, Y0 - 3.0, -2.6), dict(lens=32, to=(VX - 4.4, Y0 - 11.0, 3.4), look_to=(VX - 7.3, Y0 - 3.0, -1.8)))])
    s.glow(Vector((-0.9, Y0 - 0.6, 0.8)), power=14.0, col=(0.85, 0.88, 1.0), r=0.3, name="rim light on Data")
    s.act([(0.0, "face", "determined"), (0.5, "recoil", (-0.6, 0.0)), (0.56, "face", "alarmed", 2.0)])
    s.touch = TOUCH
    s.happens("single bubbles of gas swell as they climb the narrow glowing pipe through the rock, and at the top the vent blasts a fountain of lava into the air behind Data and drives him back; the giant soda bottle beside the slice jets white foam out of its neck", [g["pipe"]], 0.0, 0.8)
    return s.done()


def shot5():
    """FEELING: unease. The last of the fountain sinks into the vent; from above the lava lake turns like bathwater and
    drops down its own pit to a black hole; Data at the rim steps up and looks down into the dark."""
    s = D.Shot(globals(), "fountain_dies_lava_drains_down_vent")
    s.sky("evening", sun_az=-150, strength=0.34)
    s.hero(u=0.35, height=0.16, yaw=15)
    s.enter((-0.4, 0.0), t1=0.3)
    rt, fh, yc = basis(s)
    vent = fh * 10.0
    PR, PD = 8.5, 7.0                                     # the pit is a funnel: its radius at the top and its depth
    wide = lambda z: PR * (1 - (max(0.0, -z) / PD) ** (1 / 1.3))      # how wide the funnel is at that depth

    def zf(x, y):
        r = math.hypot(x - vent.x, y - vent.y)
        return 0.3 * FX.fbm(x * 0.35, y * 0.35, 7) * min(1.0, r / PR) - (PD * (1 - r / PR) ** 1.3 if r < PR else 0.0)
    s.ground(kind="lava_field", area=(-110, 110, -80, 150), zfn=zf, seed=7, tint="#2A2826")
    FX.far_land(centre=(vent.x, vent.y), r0=56.0, r1=170.0, h=(22.0, 46.0), seed=7, kind="lava_field", tint="#2E2B28", name="far land crater wall")
    pl = FX.lava_pool(centre=(vent.x, vent.y), r=wide(-1.0) + 0.4, z=0.0, seed=7, heat=1.3, name="vent pond", rim=False)
    hub = bpy.data.objects.new("pond drain", None); bpy.context.collection.objects.link(hub); hub.location = (vent.x, vent.y, 0.0)
    bpy.context.view_layer.update()
    for o in list(pl["objects"]) + list(pl.get("lights", [])):
        if o.parent is None:
            mw = o.matrix_world.copy(); o.parent = hub; o.matrix_world = mw
    hub.rotation_mode = 'XYZ'
    DRAIN = ((0.0, -1.0, 0.0), (0.26, -1.0, 20.0), (0.45, -2.0, 120.0), (0.6, -3.2, 260.0), (0.8, -5.0, 470.0), (0.92, -5.9, 600.0), (1.0, -6.4, 690.0))
    for t, z, a in DRAIN:
        k = max(0.03, (wide(z) + 0.4) / (wide(-1.0) + 0.4)); hub.location.z = z; hub.scale = (k, k, 1.0); hub.rotation_euler[2] = RAD(a)
        for dp in ("location", "scale", "rotation_euler"): hub.keyframe_insert(dp, frame=D._F(s.T(t)))
    tide = FX.lava_mat("tide line", heat=1.2, fresh=1.0)
    for k, z in enumerate((-1.4, -2.4, -3.4, -4.4)):                    # the tide lines it leaves glowing on the funnel's wall
        bpy.ops.mesh.primitive_torus_add(major_radius=wide(z) + 0.05, minor_radius=0.07, major_segments=64, minor_segments=8, location=(vent.x, vent.y, z))
        tr = bpy.context.active_object; tr.name = f"lava river tide {k}"; tr.data.materials.append(tide)
        ta = next(t0 + (t1 - t0) * (z - z0) / (z1 - z0) for (t0, z0, _), (t1, z1, _) in zip(DRAIN, DRAIN[1:]) if z1 <= z <= z0 and z1 != z0)
        s.appear(tr, min(0.98, ta + 0.02)); caused(s, tr)
    caused(s, pl, hub)
    fountain(s, Vector((vent.x, vent.y, -1.0)), keys=[(0.0, 1.0), (0.16, 0.8), (0.26, 0.0), (1.0, 0.0)], h=6.0, seed=6, off=0.14, clots=300, clot_size=1.4, sink=0.8,
             surge=[(0.0, 1.0), (0.12, 1.0), (0.26, 0.03), (1.0, 0.03)])
    caused(s, FX.steam(base=(vent.x + fh.x * 9, vent.y + fh.y * 9, 0.5), w=5.0, h=30.0, lean=(-0.3, 0.1), dens=2.0, seed=4.0, name="vent gas after"))
    fumes(s, vent, fh, rt, seed=7)
    s.subject(Vector(P(vent, -2.0)), 3.0)
    s.cuts([(0.0, P(vent - fh * 12 + rt * 9, 3.0), P(vent, 1.6), dict(lens=30, to=P(vent - fh * 11 + rt * 10, 3.6), look_to=P(vent, 0.4))),
            (0.3, P(vent - fh * 11.0 + rt * 5.0, 4.6), P(vent + fh * 1.5, -2.6), dict(lens=30, to=P(vent - fh * 10.0 + rt * 4.0, 3.8), look_to=P(vent + fh * 1.5, -4.2))),
            (0.72, P(rt * 0.9 + fh * 1.9, 0.12), P(fh * 0.55, 0.4), dict(lens=35, fstop=22, to=P(rt * 0.8 + fh * 1.8, 0.14)))])
    s.glow(Vector(P(vent, -1.5)), power=2500.0, col=(1.0, 0.4, 0.1), r=3.0, name="pit glow")
    s.glow(Vector(P(fh * 1.6 + rt * 0.5, 0.1)), power=220.0, col=(1.0, 0.45, 0.15), r=0.5, name="pit light on Data")
    s.glow(Vector(P(rt * 0.6 - fh * 1.2, 0.9)), power=40.0, col=(0.85, 0.88, 1.0), r=0.3, name="rim light on Data")
    s.act([(0.0, "face", "worried"), (0.3, "turn", 150, 2.3)])     # he turns to the pit, slowly: a step away from the lens spun him in four frames
    s.touch = TOUCH
    s.happens("the last of the fountain sinks into the vent, and the glowing lava lake turns like bathwater and drops down its own pit to a black hole at the bottom, while Data at the rim looks round and down into the dark", [hub], 0.26, 0.95, moves=[hub])
    return s.done()


def shot6():
    """FEELING: suspense. The hollow chamber in the slice fills from a crack below, the bubbling lava climbing its
    walls; the glow climbs the pipe; then Data in front as the vent behind him bursts into a fountain again."""
    s = D.Shot(globals(), "chamber_refills_glow_returns")
    s.sky("evening", sun_az=-150, strength=0.34)
    s.hero(u=0.3, height=0.42, yaw=8)
    s.enter((-0.4, 0.0), t1=0.3)
    g = section(s, seed=6, level=[(0.0, 0.25), (0.5, 1.0), (1.0, 1.0)], pipe=[(0.0, 0.0), (0.46, 0.0), (0.78, 1.0), (1.0, 1.0)], gas=150, bottle=False,
                fountain_keys=[(0.0, 0.0), (0.82, 0.0), (0.87, 1.0), (1.0, 1.0)])
    cz = g["cz"]
    s.subject(g["chamber"], 3.0)
    caused(s, FX.steam(base=(VX + 3.0, Y0 + 1.2, 0.0), w=2.2, h=26.0, lean=(0.3, 0.05), dens=3.0, seed=6.0, name="vent gas quiet"))
    s.cuts([(0.0, (VX + 0.5, Y0 - 11.0, cz + 0.6), (VX, Y0, cz), dict(lens=35, to=(VX, Y0 - 9.5, cz + 0.4))),
            (0.46, (VX - 1.0, Y0 - 14.0, -8.0), (VX - 0.3, Y0, -7.0), dict(lens=32, to=(VX - 1.0, Y0 - 14.0, -3.5), look_to=(VX - 0.3, Y0, -2.5))),
            (0.76, (VX - 2.5, Y0 - 21.0, -3.0), (VX - 2.5, Y0, -1.5), dict(lens=28, to=(VX - 2.5, Y0 - 19.0, -2.0), look_to=(VX - 2.5, Y0, 0.5)))])
    s.glow(Vector((-0.9, Y0 - 0.6, 0.8)), power=14.0, col=(0.85, 0.88, 1.0), r=0.3, name="rim light on Data")
    s.act([(0.0, "face", "determined"), (0.74, "look", Vector((VX, Y0 + 1.2, 1.0))), (0.88, "recoil", (-0.35, 0.0))])
    s.touch = TOUCH
    s.happens("the hollow chamber under the crater fills from a crack below, bubbling lava climbing its walls until it is full, the glow climbs the narrow pipe again, and the vent behind Data bursts into a fountain of lava once more", [g["chamber"], g["pipe"]], 0.0, 1.0)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5, 6: shot6}
