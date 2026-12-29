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
    FX.far_land(centre=(vent.x, vent.y), r0=62.0, r1=170.0, h=(9.0, 22.0), seed=seed, kind="lava_field", tint="#2E2B28", name="far land crater wall")
    pl = FX.lava_pool(centre=(vent.x, vent.y), r=pool, z=0.03, seed=seed, heat=heat, name="vent pond")
    caused(s, pl)
    if rivers:
        a0 = math.atan2(-fh.y, -fh.x)
        for k, (da, ln, wd) in enumerate(((-0.5, 20, 0.9), (0.4, 24, 1.0), (1.3, 18, 0.8), (-1.5, 20, 0.8), (2.6, 18, 0.8), (-2.6, 16, 0.7))):
            fl = FX.lava_flow(tongue(vent, a0 + da, ln, wd, seed + k), z=0.02, thick=0.3, fresh=0.18, heat=1.3, seed=seed + k, name=f"lava river {k}")
            caused(s, fl)
    return vent


def fountain(s, vent, keys=None, h=H, seed=1):
    f = FX.lava_fountain(base=(vent.x, vent.y, -1.3), h=h + 1.3, w=1.0, clots=700, seed=seed, keys=keys, clot_size=2.8, lean=(-0.2, 0.08), name="kilauea fountain")
    caused(s, f)
    return f


def shot1():
    """FEELING: awe. The fountain from the air at night; then three Statues of Liberty stacked beside it and the lava
    still taller; then Data small on the rim, lit orange."""
    s = D.Shot(globals(), "crater_night_fountain_over_the_rim")
    s.sky("blue_hour", sun_az=-150)
    s.hero(u=0.3, height=0.3, yaw=20)
    rt, fh, yc = basis(s)
    vent = crater(s, fh, rt, seed=2)
    fountain(s, vent)
    sh = H / 3.25
    st = []
    for i in range(3):
        o = s.real("statue_of_liberty", at=P(vent + rt * 7.5, i * sh), yaw=math.degrees(yc) + 180, height=sh / D.U, name=f"liberty {i + 1}")
        st.append(o)
    caused(s, st)
    s.subject(Vector(P(vent, H * 0.6)), 3.0)
    C0 = s.C.copy()
    air = vent - fh * 34 + rt * 14
    s.cuts([(0.0, P(air, 9.0), P(vent + rt * 2.0, H * 0.6), dict(lens=30, to=P(air + fh * 7 - rt * 5, 7.0))),
            (0.40, P(vent - fh * 30 + rt * 3.5, 3.0), P(vent + rt * 3.6, H * 0.52), dict(lens=35, to=P(vent - fh * 30 + rt * 3.5, 8.0), look_to=P(vent + rt * 3.6, H * 0.58))),
            (0.74, (C0.x, C0.y, 0.2), (0.0, 0.0, 0.62), dict(lens=40, to=(C0.x + rt.x * 0.3, C0.y + rt.y * 0.3, 0.2)))])
    s.act([(0.0, "face", "alarmed", 1.5)])
    s.touch = ("*:*",)
    s.happens("at night a fountain of orange lava stands out of a black crater floor, taller than three Statues of Liberty stacked beside it, and Data watches it from far off on the rim", [], 0.0, 1.0)
    return s.done()


SHOTS = {1: shot1, 2: shot1, 3: shot1, 4: shot1, 5: shot1, 6: shot1}
