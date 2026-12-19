"""Why giant holes keep swallowing Turkey's farms (Reuters, 23 Dec 2025: farmer Mustafa Sik of Karapinar, two sinkholes
on his land, his brother a short distance from one in August 2024, two more weak areas found; groundwater falling 4 to
5 metres a year; about 160,000 wells. IntelliNews, 20 Aug 2026: AFAD has mapped 739; limestone caverns lose their
strength as the water drops and the surface falls in). Five built places, a planned size and move each, and Data does
the work in every one: a wheat field where he pushes a soil probe into the ground and a crater drops open beside the
tractor (medium-wide, crane); the beet rows where he drives a warning stake as the ground opens behind Mustafa's
brother and a crate goes in (medium, orbit); a corn field crowded with well pumps where he starts a pump and more well
heads pop up (close, push); the flooded limestone cave under the wheat where the water sinks under his lantern, the
boat goes down with it and the roof falls in (wide, crane); and the stubble at sunset where he plants a survey flag
and the scarecrow sinks (medium, push)."""
import math, random
import bpy
from mathutils import Vector, Euler
import director as D
import scene_kit as K, fx_kit as FX

RAD = math.radians
WHEAT = "#A9A24A"; SOIL = "#8B6B48"; LIME = "#D8D0BC"; STUB = "#C9A85A"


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


def basis(s):
    rt = Vector((s.rt.x, s.rt.y, 0)).normalized(); fh = Vector((s.fw.x, s.fw.y, 0)).normalized()
    return rt, fh, math.atan2(rt.y, rt.x)


def rel(pts, n=20):
    """dense body-relative hand keys through [(t, (fwd, out, up))], so the hand rides his body as it turns"""
    out = []
    for k in range(n + 1):
        t = k / n
        for (t0, a), (t1, b) in zip(pts, pts[1:]):
            if t0 <= t <= t1:
                u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u)
                out.append((t, tuple(a[i] + (b[i] - a[i]) * u for i in range(3)))); break
    return out


def hills(name="konya hills", y0=70.0, y1=130.0, h=9.0, seed=3):
    m = FX.ph_mat("rock_face", scale=9.0, tint="#A59A80", name=f"{name} rock", bump=1.0)
    def zf(x, y):
        u = (y - y0) / (y1 - y0)
        return h * max(0.0, min(1.0, u * 1.6)) * (0.5 + 0.7 * FX.fbm(x * 0.012, y * 0.02, seed=seed))
    return FX.grid(name, -200, 200, y0, y1, zf, m, step=3.0)


def field(s, holes=(), aid="leafy_grass", tint=WHEAT, name="field", scale=1.6, far=75.0):
    """the flat Konya plain under a crop, with round sheer-walled craters cut in it. holes: [(x, y, R, depth)]. The crop
    soil stops at each rim; inside is pale layered limestone down to the floor."""
    fm = FX.ph_mat(aid, scale=scale, tint=tint, name=f"{name} crop", bump=1.4)
    lm = FX.ph_mat("rock_face_01", scale=1.4, tint=LIME, name="crater limestone", bump=1.6)
    def rag(x, y, h):
        a = math.atan2(y - h[1], x - h[0])
        return h[2] * (0.9 + 0.2 * max(0.0, min(1.0, FX.fbm(h[0] + 2.2 * math.cos(a), h[1] + 2.2 * math.sin(a), seed=11))))
    def inside(x, y, grow=0.0):
        for h in holes:
            if math.hypot(x - h[0], y - h[1]) < rag(x, y, h) + grow: return h
        return None
    def near(x, y, m=0.0):
        for hx, hy, R, dp in holes:
            if abs(x - hx) < R + 1.2 + m and abs(y - hy) < R + 1.2 + m: return True
        return False
    FX.grid(f"{name} far", -90, 90, -8, far, lambda x, y: (-30.0 if near(x, y) else 0.02 * FX.fbm(x * 0.5, y * 0.5, seed=2)), fm, step=1.5)
    FX.grid(f"{name} mid", -14, 14, -7, 16, lambda x, y: (-30.0 if near(x, y) else 0.012 + 0.02 * FX.fbm(x * 0.5, y * 0.5, seed=2)), fm, step=0.5)
    for k, (hx, hy, R, dp) in enumerate(holes):
        a = R + 4.5
        FX.grid(f"{name} rim {k}", hx - a, hx + a, hy - a, hy + a,
                lambda x, y: (-inside(x, y)[3] - 2.0 if inside(x, y) else 0.02 + 0.02 * FX.fbm(x * 0.5, y * 0.5, seed=2)), fm, step=0.12)
        def pit(x, y, h=(hx, hy, R, dp)):
            r = math.hypot(x - h[0], y - h[1]); e = rag(x, y, h) - 0.14
            if r >= e: return -0.06
            u = min(1.0, (e - r) / 0.35); u = u * u * (3 - 2 * u)
            return -0.06 - h[3] * u + 0.25 * (FX.fbm(x * 1.1, y * 1.1, seed=7) - 0.5) * (1.0 if r < e - 0.4 else 0.0)
        FX.grid(f"crater limestone {k}", hx - R * 1.15 - 0.3, hx + R * 1.15 + 0.3, hy - R * 1.15 - 0.3, hy + R * 1.15 + 0.3, pit, lm, step=0.1)
    return fm


def lid(s, hole, fm, t0, name="field lid", tilt=(14, -9), dur=0.16, sink=None):
    """the ground over a crater: whole until t0, then it drops away into the hole, tipping as it goes"""
    hx, hy, R, dp = hole
    o = K.cyl(name, (hx, hy, -0.02), R * 1.13, 0.09, fm, v=48)
    end = Vector((hx, hy, -(sink if sink is not None else dp) + 0.05))
    s.move(o, [(0.0, Vector((hx, hy, -0.02)), (0, 0, 0)), (t0, Vector((hx, hy, -0.02)), (0, 0, 0)), (t0 + dur, end, (tilt[0], tilt[1], 0)), (1.0, end, (tilt[0], tilt[1], 0))], by="slide", ease=False)
    caused(s, o)
    return o


def crop(s, models, n, holes=(), u=(-0.5, 1.5), depth=(1.5, 16.0), scale=(1.2, 2.0), seed=0, name="wheat tuft", clear=0.9, keep=None):
    """real scanned plants stood across the field, none on a crater or on him"""
    rnd = random.Random(seed); out = []; tries = 0
    while len(out) < n and tries < n * 30:
        tries += 1
        p = s.at(rnd.uniform(*u), depth[0] + (depth[1] - depth[0]) * rnd.random() ** 1.4)
        if Vector((p.x, p.y)).length < clear: continue
        if any(math.hypot(p.x - hx, p.y - hy) < R + 0.35 for hx, hy, R, dp in holes): continue
        if keep and not keep(p): continue
        out.append(s.model(models[len(out) % len(models)], at=(p.x, p.y, 0.0), yaw=rnd.uniform(0, 360), scale=rnd.uniform(*scale), name=name))
    return out


def rod(s, name, keys, length=0.5, r=0.012, mat=None, top=None, side="R"):
    """a rod held by its top, its foot down at the ground (a soil probe, a stake, a flag pole)"""
    tm = _E(name)
    K.cyl(f"{name} shaft", (0, 0, -length / 2), r, length, mat or _mat("probe steel", "#8A9096", rough=0.3, metal=0.9), v=10, parent=tm)
    if top: top(tm)
    s.handle(tm, keys, side=side, back=None, both=False, under=0.0, lead=0.9)
    return tm


# ============================================================ 1: the field drops out beside the tractor
def shot1():
    """FEELING: danger. TECHNIQUE: MEDIUM-WIDE (about 0.22), a crane up over the rim. Blocking: Data at frame left in
    green wheat; a red tractor at frame right; between them, flat field. Performance: he pushes a soil probe down into
    the ground; the field beside him drops out in a round crater as wide as a house, the tractor tips toward the rim,
    and he stares down into it, then at us."""
    s = D.Shot(globals(), "wheat_field_crater_tractor")
    s.sky("day", sun_az=-50, strength=1.1)
    s.hero(u=0.27, height=0.22, face_v=0.42, cam_h=1.05, yaw=14)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    H = s.at(0.68, D0 + 3.9); R = 2.9; hole = (H.x, H.y, R, 4.4); t0 = 0.26
    fm = field(s, [hole]); hills()
    ld = lid(s, hole, fm, t0, dur=0.5, tilt=(7, -5), sink=3.3)
    crop(s, ["grass_medium_01", "grass_medium_02"], 110, [hole], seed=3, scale=(1.6, 2.6))
    hs_ = s.real("house", at=(H.x, H.y, 0.0), yaw=math.degrees(yc) + 200, height=3.3, name="farm house")
    yh = math.degrees(hs_.rotation_euler.z)
    s.move(hs_, [(0.0, Vector((H.x, H.y, 0.0)), (0, 0, yh)), (t0, Vector((H.x, H.y, 0.0)), (0, 0, yh)), (t0 + 0.14, Vector((H.x, H.y, -0.5)), (5, -3, yh)), (t0 + 0.36, Vector((H.x + 0.1, H.y, -2.1)), (11, -8, yh + 4)),
                 (t0 + 0.5, Vector((H.x + 0.15, H.y - 0.05, -3.2)), (9, -6, yh + 6)), (1.0, Vector((H.x + 0.15, H.y - 0.05, -3.2)), (9, -6, yh + 6))], by="slide", ease=False)
    caused(s, hs_)
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    def knob(tm): K.box("soil probe grip", (0, 0, 0.012), (0.12, 0.025, 0.025), _mat("probe grip red", "#C8261C", rough=0.5), bev=0.006, parent=tm)
    pr = rod(s, "soil probe", rel([(0.0, (0.62, 0.85, -0.05)), (0.14, (0.62, 0.85, -0.05)), (0.3, (0.62, 0.85, -0.3)), (1.0, (0.62, 0.85, -0.3))]), length=0.52, top=knob)
    s.dust(Vector((H.x - 2.0, H.y - 2.0, 0.1)), t0 + 0.02, w=2.0, h=1.0, dur=2.0, col=(0.78, 0.72, 0.6), dens=1.2, seed=2.0)
    clods = s.debris(Vector((H.x - 1.2, H.y - 1.0, 0.1)), 16, t0 + 0.03, FX.ph_mat("brown_mud", scale=0.6, tint=SOIL, name="soil clod"), speed=2.4, size=(0.04, 0.12), seed=4, spread=1.2, up=1.2)
    caused(s, pr, clods); s.shake(t0, amp=0.03, dur=0.6)
    s.act([(0.03, "look", pr, 0.6), (0.05, "face", "determined"), (t0 + 0.03, "look", Vector((H.x, H.y, -0.5)), 0.9), (t0 + 0.05, "face", "alarmed", 1.0),
           (0.66, "look", hs_, 0.7), (0.86, "look", "lens", 1.0), (0.88, "face", "worried")])
    nm = ["field", "crater limestone", "wheat tuft", "field lid", "farm house", "soil probe", "soil clod", "dust", "konya hills"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a green wheat field Data pushes a soil probe into the ground and the field right beside him drops out into a round sheer-walled crater and a whole farm house tilts and sinks down into it until only its roof shows",
              [pr, ld, hs_] + list(clods)[:4], 0.12, 0.9, moves=[pr])
    s.crane(0.36, 1.0, 0.7, look=Vector((H.x, H.y, -0.4)))
    return s.done()


# ============================================================ 2: a few steps from his brother
def shot2():
    """FEELING: dread. TECHNIQUE: MEDIUM (about 0.31), a slow orbit. Blocking: Data at frame left among beet rows; the
    farmer's brother at frame centre-right with his hoe; a crate of beets behind him. Performance: Data drives a red
    warning stake with a mallet; the ground a few steps behind the brother falls in, the crate goes over the edge, the
    brother jumps clear; Data looks at the hole, at us."""
    s = D.Shot(globals(), "karapinar_beet_rows_brother_hoe")
    s.sky("afternoon", sun_az=40, strength=1.1)
    s.hero(u=0.27, height=0.31, face_v=0.5, cam_h=1.1, yaw=16)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    H = s.at(0.82, D0 + 3.3); R = 1.4; hole = (H.x, H.y, R, 3.0); t0 = 0.36
    H2 = s.at(1.0, D0 + 0.7); hole2 = (H2.x, H2.y, 0.9, 2.4); t2 = 0.68
    fm = field(s, [hole, hole2], aid="brown_mud", tint="#7E6245", name="beet field", scale=1.0); hills(seed=9)
    ld = lid(s, hole, fm, t0, tilt=(-12, 10)); ld2 = lid(s, hole2, fm, t2, tilt=(10, 8))
    s.dust(Vector((H2.x, H2.y, 0.05)), t2 + 0.02, w=0.9, h=0.6, dur=1.6, col=(0.7, 0.62, 0.5), dens=1.1, seed=8.0)
    crop(s, ["calathea_orbifolia_01", "anthurium_botany_01"], 170, [hole, hole2], seed=5, scale=(0.5, 0.8), name="beet plant", depth=(1.2, 11.0), u=(-0.6, 1.6))
    bp = s.at(0.6, D0 + 2.0)
    bro = s.real("farmer", at=(bp.x, bp.y, 0.0), yaw=math.degrees(yc) + 20, name="farmer brother")
    yb = math.degrees(bro.rotation_euler.z); away = (Vector((bp.x, bp.y, 0)) - Vector((H.x, H.y, 0))).normalized()
    away_b = (rt * 0.9 - fh * 0.35).normalized()
    s.move(bro, [(0.0, Vector((bp.x, bp.y, 0)), (0, 0, yb)), (t0 + 0.04, Vector((bp.x, bp.y, 0)), (0, 0, yb)), (t0 + 0.12, Vector((bp.x, bp.y, 0.18)) + away_b * 0.5, (-14, 0, yb + 10)),
                 (t0 + 0.2, Vector((bp.x, bp.y, 0)) + away_b * 0.8, (-18, 0, yb + 25)), (1.0, Vector((bp.x, bp.y, 0)) + away_b * 0.8, (-18, 0, yb + 30))], by="self", ease=False)
    hoe = _E("farm hoe", loc=(bp.x + rt.x * 0.42, bp.y + rt.y * 0.42, 0.0))
    K.cyl("farm hoe handle", (hoe.location.x, hoe.location.y, 0.36), 0.014, 0.72, _mat("hoe ash wood", "#A8834F", rough=0.6), v=10, parent=hoe)
    K.box("farm hoe blade", (hoe.location.x, hoe.location.y - 0.07, 0.04), (0.16, 0.14, 0.02), _mat("hoe iron", "#4A4E52", rough=0.4, metal=0.8), bev=0.004, parent=hoe)
    s.move(hoe, [(0.0, Vector(hoe.location), (0, 0, 0)), (t0 + 0.05, Vector(hoe.location), (0, 0, 0)), (t0 + 0.2, Vector(hoe.location), (80, 0, 20)), (1.0, Vector(hoe.location), (80, 0, 20))], by="hand", ease=True)
    cp = Vector((H.x, H.y, 0)) + away * (R * 0.55)
    cr = s.model("wooden_crate_01", at=(cp.x, cp.y, 0.02), yaw=20, scale=0.9, name="beet crate")
    beets = []
    for k in range(5):
        b = K.sph("sugar beet", (cp.x + 0.09 * (k % 3 - 1), cp.y + 0.08 * (k // 3) - 0.04, 0.36), 0.07, _mat("beet skin pale", "#D9CDA8", rough=0.7), scale=(1, 1, 1.3)); b.parent = cr
        b.matrix_parent_inverse = cr.matrix_world.inverted(); beets.append(b)
    s.fall(cr, Vector((cp.x, cp.y, 0.02)), Vector((cp.x - away.x * 0.2, cp.y - away.y * 0.2, -2.8)), t0, t0 + 0.16, spin=(140, 60, 0))
    caused(s, bro, hoe, cr, beets)
    s.dust(Vector((H.x, H.y, 0.1)), t0 + 0.02, w=2.0, h=1.4, dur=2.0, col=(0.7, 0.62, 0.5), dens=1.2, seed=3.0)
    s.shake(t0, amp=0.025, dur=0.5)
    # he is helping with the harvest: he pulls one sugar beet up out of the row
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    bt = _E("pulled beet")
    K.sph("pulled beet root", (0, 0, -0.1), 0.055, _mat("beet skin pale", "#D9CDA8", rough=0.7), scale=(1, 1, 2.2), parent=bt)
    for k in range(5):
        lf = K.sph("pulled beet leaf", (0.05 * math.cos(k * 1.26), 0.05 * math.sin(k * 1.26), 0.1), 0.05, _mat("beet leaf green", "#3E7A32", rough=0.6), scale=(0.5, 0.16, 1.7), parent=bt); lf.rotation_euler = (0.5 * math.sin(k * 1.26), -0.5 * math.cos(k * 1.26), k * 1.26)
    s.handle(bt, rel([(0.0, (0.62, 0.85, -0.3)), (0.12, (0.62, 0.85, -0.3)), (0.26, (0.62, 0.88, 0.02)), (1.0, (0.62, 0.88, 0.02))], n=40), side="R", back=None, both=False, under=0.0, lead=0.9)
    caused(s, bt)
    s.act([(0.03, "look", bt, 0.6), (0.05, "face", "determined"), (t0 + 0.04, "look", Vector((H.x, H.y, 0.3)), 0.9), (t0 + 0.06, "face", "alarmed", 1.0),
           (0.7, "look", bro, 0.7), (0.87, "look", "lens", 1.0), (0.89, "face", "worried")])
    nm = ["beet field", "field lid", "crater limestone", "beet plant", "farmer brother", "farm hoe", "beet crate", "sugar beet", "pulled beet", "dust", "konya hills"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("between rows of sugar beet Data pulls a sugar beet up out of the row; a few steps behind a farmer with a hoe the ground falls in to a round crater, his crate of beets tips over the edge and he jumps clear, then a second smaller hole drops open in the rows nearby",
              [bt, ld, ld2, cr, bro, hoe], 0.1, 0.94, moves=[bt])
    s.orbit(0.0, 1.0, 4)
    return s.done()


# ============================================================ 3: wells all over the plain
def shot3():
    """FEELING: curiosity turning to unease. TECHNIQUE: MEDIUM-WIDE (about 0.21), a slow orbit. Blocking: Data at frame
    left at a control post; an orange drill rig at centre; a ditch runs from it; behind, the dry plain and corn.
    Performance: he presses the green start button; the rig shudders, water gushes from it down the ditch, and old
    cast-iron hand pumps pop up out of the field one after another, all over the plain; he looks at them, less sure."""
    s = D.Shot(globals(), "corn_field_forest_of_well_pumps")
    s.sky("noon", sun_az=-25, strength=1.05)
    s.hero(u=0.25, height=0.21, face_v=0.38, cam_h=0.8, yaw=34)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    field(s, [], aid="brown_mud", tint="#93764F", name="dry field", scale=1.0); hills(seed=5)
    crop(s, ["grass_medium_02", "grass_medium_01"], 70, [], seed=9, scale=(2.0, 3.0), name="corn plant", depth=(D0 + 8.0, D0 + 18.0), u=(-0.6, 1.6))
    s.act([(0.01, "turn", -40, 1.0)])
    hp = s.hand_point("R", (0.72, 0.36, -0.38), 0.2)
    dark = FX.ph_mat("rust_coarse_01", scale=0.4, tint="#4A4038", name="pump dark iron", bump=1.4)
    bz = hp.z - 0.035
    K.cyl("pump control post", (hp.x, hp.y, bz / 2 - 0.04), 0.014, bz - 0.08, dark, v=10)
    btn = K.cyl("pump start button", (hp.x, hp.y, bz - 0.015), 0.034, 0.07, _mat("start button green", "#2FB44A", rough=0.35), v=20)
    rp = s.at(0.74, D0 + 1.9)
    rig = s.real("drill_rig", at=(rp.x, rp.y, 0.0), yaw=math.degrees(yc) + 200, height=2.7, name="drill rig")
    yr = math.degrees(rig.rotation_euler.z); t_on = 0.24; keys = [(0.0, Vector((rp.x, rp.y, 0)), (0, 0, yr)), (t_on, Vector((rp.x, rp.y, 0)), (0, 0, yr))]
    for i in range(1, 16):
        tt = t_on + i * 0.045; keys.append((tt, Vector((rp.x, rp.y, 0.012 * (i % 2))), (0.8 * (1 if i % 2 else -1), 0, yr)))
    keys.append((1.0, Vector((rp.x, rp.y, 0)), (0, 0, yr)))
    s.move(rig, keys, by="machine", ease=False)
    out = Vector((rp.x, rp.y, 0.6)) - fh * 0.7
    land = out - fh * 0.4 + Vector((0, 0, -out.z + 0.02))
    jet = FX.gas("pump gush", (0, 0, 0), w=0.09, h_fire=0.02, h_smoke=max((land - out).length, 0.05), lean=(0.0, 0.0), fire=0.0, flame_d=0.0, smoke_d=9.0,
                 smoke=(0.8, 0.9, 0.97), rise=4.0, keys=[(0.0, 0.0), (s.T(t_on), 0.0), (s.T(t_on + 0.04), 1.0), (s.T(1.0), 1.0)], spread=0.05, foot=0.02)
    dv = land - out; jet.rotation_mode = 'QUATERNION'; jet.rotation_quaternion = dv.to_track_quat('Z', 'Y'); jet.location = out + dv * 0.5
    ditch = FX.water(area=(-0.1, 0.1, 0.0, 6.0), z=0.012, col="#2F5F70", wave=0.2, rough=0.1, name="ditch water")
    dw = ditch["water"] if isinstance(ditch, dict) else ditch
    dw.location = (land.x, land.y, 0.0); dw.rotation_euler = (0, 0, yc - RAD(100))
    _keyscale(s, dw, [(0.0, (1, 0.01, 1)), (t_on + 0.03, (1, 0.01, 1)), (0.8, (1, 1, 1)), (1.0, (1, 1, 1))])
    caused(s, rig, jet, dw, btn)
    s.dust(Vector((rp.x, rp.y, 0.05)), t_on, w=0.8, h=0.5, dur=1.4, col=(0.7, 0.6, 0.45), dens=1.2, seed=1.0)
    wells = []; spots = [(0.52, 0.5, 0.36), (0.9, 0.1, 0.42), (0.44, 1.8, 0.48), (1.05, 1.2, 0.53), (0.5, 3.4, 0.58), (0.36, 2.6, 0.62), (0.98, 3.0, 0.66), (0.6, 4.6, 0.7),
                         (1.1, 4.4, 0.73), (0.42, 5.4, 0.76), (0.86, 5.6, 0.79), (0.3, 4.2, 0.82), (1.0, 6.4, 0.85), (0.66, 6.6, 0.88), (0.08, 1.6, 0.6), (0.7, 0.3, 0.5)]
    for k, (u, d, t) in enumerate(spots):
        p = s.at(u, D0 + d)
        w = s.real("hand_pump", at=(p.x, p.y, -1.8), yaw=math.degrees(yc) + 150 + 25 * (k % 3), height=1.5, name=f"well head {k}")
        yw = math.degrees(w.rotation_euler.z)
        s.move(w, [(0.0, Vector((p.x, p.y, -1.8)), (0, 0, yw)), (t, Vector((p.x, p.y, -1.8)), (0, 0, yw)), (t + 0.05, Vector((p.x, p.y, 0.06)), (0, 0, yw)), (t + 0.08, Vector((p.x, p.y, 0.0)), (0, 0, yw)), (1.0, Vector((p.x, p.y, 0.0)), (0, 0, yw))], by="machine", ease=False)
        wells.append(w)
    caused(s, wells)
    s.press(btn, [0.2, 0.985], side="R", back=1.1)
    s.act([(0.03, "look", btn, 0.6), (0.05, "face", "determined"), (0.3, "look", rig, 0.7), (0.32, "face", "happy", 0.6), (0.46, "look", wells[1], 0.8), (0.5, "face", "surprised", 0.8),
           (0.7, "look", wells[4], 0.7), (0.87, "look", "lens", 1.0), (0.89, "face", "worried")])
    nm = ["dry field", "corn plant", "drill rig", "pump control post", "pump start button", "pump gush", "ditch water", "well head", "dust", "konya hills"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("in a dry corn field Data presses the green start button of an orange drill rig; the rig shudders and water gushes from it down a ditch, while old cast-iron hand pumps pop up out of the ground one after another all over the plain",
              [btn, rig, jet, dw] + wells[:5], 0.15, 0.9, moves=[btn])
    s.orbit(0.0, 1.0, 8)
    return s.done()


# ============================================================ 4: the cave under the wheat
def shot4():
    """FEELING: dread (the answer, and the cold open). TECHNIQUE: WIDE (about 0.15), a crane up toward the roof.
    Blocking: Data small at frame left on a rock ledge inside a flooded limestone cave, a lantern in his hand; his
    boat floats on the water at frame centre; a steel well pipe comes down through the roof into the water at right.
    Performance: he lifts the lantern; the water sinks down the walls and takes the boat with it; the roof cracks and
    slabs fall in, daylight and wheat come down through the hole; he looks up, then at us."""
    s = D.Shot(globals(), "flooded_limestone_cave_under_the_wheat")
    s.sky("day", sun_az=10, strength=1.2)
    s.hero(u=0.27, height=0.15, face_v=0.3, cam_h=0.9, yaw=20)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    ax, ay = s.C.x * 1.6, s.C.y * 1.6
    def floor(x, y):
        t = max(0.0, min(1.0, (x * ax + y * ay) / (ax * ax + ay * ay)))
        d = math.hypot(x - ax * t, y - ay * t) - 0.9 * (1.0 + 1.5 * t) + 0.15 * (FX.fbm(x * 1.2, y * 1.2, seed=5) - 0.5)
        return 0.03 * FX.fbm(x * 0.9, y * 0.9, seed=3) if d < 0 else -min(1.7, d * 0.75) - 0.03
    lm = FX.ph_mat("rock_face_01", scale=2.2, tint=LIME, name="cave limestone", bump=1.8)
    FX.grid("cave floor", -16, 16, -14, 22, floor, lm, step=0.16)
    CH = 2.3; hc = s.at(0.62, D0 + 3.4); hh = 1.3
    dm = FX.ph_mat("rock_face", scale=3.5, tint="#C9BEA6", name="cave roof rock", bump=2.0)
    wm = FX.ph_mat("cliff_side", scale=5.0, tint="#B9AE96", name="cave wall rock", bump=2.0)
    c = fh * (D0 + 9.0); o = K.box("cave back wall", (c.x, c.y, 2.0), (44, 1.0, 9.0), wm, bev=0.0); o.rotation_euler = (0, 0, yc)
    for sgn in (-1, 1):
        c = s.at(0.5, D0 + 2.0) + rt * (9.5 * sgn)
        o = K.box("cave side wall", (c.x, c.y, 2.0), (1.0, 44, 9.0), wm, bev=0.0); o.rotation_euler = (0, 0, yc + RAD(12 * sgn))
    # the roof: one sheet of limestone with a square weak spot over the pool, plugged by boulders under a sod of wheat
    hc0 = Vector((hc.x, hc.y, 0))
    for nm_, c, sz in (("cave roof left", hc0 - rt * (hh + 15), (30, 64, 0.9)), ("cave roof right", hc0 + rt * (hh + 15), (30, 64, 0.9)),
                       ("cave roof near", hc0 - fh * (hh + 16), (2 * hh, 32, 0.9)), ("cave roof far", hc0 + fh * (hh + 16), (2 * hh, 32, 0.9))):
        o = K.box(nm_, (c.x, c.y, CH + 0.45), sz, dm, bev=0.0); o.rotation_euler = (0, 0, yc)
    topm = FX.ph_mat("leafy_grass", scale=1.6, tint=WHEAT, name="wheat above", bump=1.2)
    falling = []; rnd = random.Random(8)
    for k, (i, j) in enumerate(((-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5), (0.5, 0.5), (0.0, 0.0))):
        c = hc0 + rt * (i * hh) + fh * (j * hh)
        o = s.model("boulder_01", at=(c.x, c.y, CH - 0.15 + 0.1 * (k % 2)), yaw=70 * k, scale=2.7, name="cave roof boulder")
        tf = 0.66 + 0.03 * k
        s.fall(o, Vector(o.location), Vector((c.x + rnd.uniform(-0.3, 0.3), c.y + rnd.uniform(-0.3, 0.3), -1.5 + 0.25 * (k % 3))), tf, tf + 0.2, spin=(rnd.uniform(-90, 90), rnd.uniform(-90, 90), 0))
        falling.append(o)
    sod = K.box("wheat sod", (hc.x, hc.y, CH + 0.86), (2 * hh + 0.06, 2 * hh + 0.06, 0.08), topm, bev=0.0); sod.rotation_euler = (0, 0, yc)
    s.fall(sod, Vector(sod.location), Vector((hc.x + 0.3, hc.y - 0.2, -1.0)), 0.72, 0.9, spin=(25, -18, 0))
    wheat = [sod]
    caused(s, falling, wheat)
    wz0, wz1 = -0.08, -1.95
    wa = FX.water(area=(-16, 16, -14, 22), z=0.0, col="#2F6E7A", wave=0.1, rough=0.06, drift=(0.01, 0.0), name="cave water")
    w = wa["water"] if isinstance(wa, dict) else wa
    _keyloc(s, w, [(0.0, (0, 0, wz0)), (0.1, (0, 0, wz0)), (0.62, (0, 0, wz1)), (1.0, (0, 0, wz1))])
    caused(s, w)
    bp = s.at(0.52, D0 + 2.0)
    boat = s.real("canoe", at=(bp.x, bp.y, wz0), yaw=math.degrees(yc) + 25, name="cave boat")
    yb = math.degrees(boat.rotation_euler.z); keys = []
    for i in range(21):
        t = i / 20; z = wz0 if t < 0.12 else (wz1 if t > 0.58 else wz0 + (wz1 - wz0) * (t - 0.12) / 0.46)
        z = max(z, floor(bp.x, bp.y) + 0.02)
        keys.append((t, Vector((bp.x, bp.y, z + 0.01 * math.sin(i * 1.3))), (2 * math.sin(i * 0.9), 0, yb + 2 * math.sin(i * 0.7))))
    s.move(boat, keys, by="water", ease=False)
    pp = s.at(0.9, D0 + 3.0)
    K.cyl("well pipe", (pp.x, pp.y, (CH - 1.6) / 2), 0.07, CH + 1.6, _mat("well pipe steel", "#6E757B", rough=0.35, metal=0.9), v=16)
    K.cyl("well pipe collar", (pp.x, pp.y, CH - 0.05), 0.12, 0.1, _mat("well pipe steel", "#6E757B", rough=0.35, metal=0.9), v=16)
    for k, (u, d, sc) in enumerate(((0.1, 1.0, 0.9), (0.42, 0.4, 0.6))):
        p = s.at(u, D0 + d); zf = floor(p.x, p.y)
        if zf > -0.1: s.model("boulder_01", at=(p.x, p.y, zf), yaw=40 * k, scale=sc, name="cave boulder")
    s.glow(Vector((0.5, -0.5, 1.0)), power=160.0, col=(1.0, 0.72, 0.42), r=0.3, name="lantern glow")
    s.glow(Vector((hc.x, hc.y, 1.6)), power=900.0, col=(0.6, 0.8, 1.0), r=1.5, name="cave fill")
    s.glow(Vector((hc.x, hc.y, CH + 3.0)), power=9000.0, col=(1.0, 0.96, 0.86), keys=[(0.0, 0.0), (0.7, 0.0), (0.8, 1.0), (1.0, 1.0)], r=1.2, name="daylight shaft")
    for k in range(2):
        s.dust(Vector((hc.x + 0.4 * k, hc.y, CH - 0.4 - 1.2 * k)), 0.7 + 0.08 * k, w=1.8, h=1.4, dur=1.8, col=(0.85, 0.82, 0.74), dens=1.2, seed=5.0 + k)
    s.shake(0.68, amp=0.035, dur=0.7)
    s.act([(0.04, "step", (0.07, -0.15), 0.9)])
    lan = s.model("Lantern_01", at=(0.0, 0.0, 0.0), scale=0.55, name="hand lantern")
    s.handle(lan, rel([(0.0, (0.6, 0.85, -0.12)), (0.14, (0.6, 0.85, -0.12)), (0.3, (0.62, 0.9, 0.06)), (1.0, (0.62, 0.9, 0.06))]), side="R", back=None, both=False, under=0.0, lead=0.9)
    caused(s, lan)
    s.act([(0.03, "look", boat, 0.6), (0.05, "face", "determined"), (0.34, "look", Vector((bp.x, bp.y, wz1)), 0.7), (0.4, "face", "worried", 0.7),
           (0.67, "look", Vector((hc.x, hc.y, CH)), 0.9), (0.7, "face", "alarmed", 1.0), (0.88, "look", "lens", 1.0), (0.9, "face", "worried")])
    nm = ["cave floor", "cave back wall", "cave side wall", "cave roof", "cave roof boulder", "wheat sod", "cave water", "cave boat", "well pipe", "cave boulder", "hand lantern", "dust"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("inside a flooded limestone cave under a wheat field Data holds up a lantern on a rock ledge; the water sinks down the walls and takes his boat down with it, then the roof cracks and slabs of rock and wheat fall in, letting daylight through",
              [lan, w, boat] + falling, 0.1, 0.92, moves=[lan])
    s.crane(0.45, 1.0, 0.15, look=Vector((hc.x * 0.6, hc.y * 0.6, 1.3)))
    return s.done()


# ============================================================ 5: two more weak spots
def shot5():
    """FEELING: unease (the question). TECHNIQUE: MEDIUM (about 0.24), a slow push toward the scarecrow. Blocking: Data
    at frame left on golden stubble at sunset, one red survey flag already in the ground in front of him, a second in
    his hand; a scarecrow at frame right; an old crater and the tractor far behind. Performance: he plants the second
    flag; behind him the scarecrow slowly sinks into the ground up to its hat; he turns to look, then to us."""
    s = D.Shot(globals(), "sunset_stubble_survey_flags_scarecrow")
    s.sky("sunset", sun_az=-115, strength=1.0)
    s.hero(u=0.27, height=0.43, face_v=0.5, cam_h=1.0, yaw=-10)
    rt, fh, yc = basis(s)
    D0 = Vector((s.C.x, s.C.y, 0)).length
    Hs = s.at(0.74, D0 + 2.0); t_s = 0.74
    small = (Hs.x, Hs.y, 1.1, 1.9)
    fm = field(s, [small], aid="leafy_grass", tint=STUB, name="stubble field", scale=1.4); hills(seed=13)
    crop(s, ["grass_medium_01", "grass_medium_02"], 80, [small], seed=21, scale=(0.9, 1.4), name="stubble tuft")
    tp = s.at(1.0, D0 + 13.0); tdir = (Vector((tp.x, tp.y, 0)) - Vector((Hs.x, Hs.y, 0))).normalized(); tq = Vector((Hs.x, Hs.y, 0)) + tdir * 2.9; trc = s.real("tractor", at=(tp.x, tp.y, 0.0), yaw=math.degrees(math.atan2(tq.y - tp.y, tq.x - tp.x)) + 90, height=2.3, name="red tractor")
    ytr = math.degrees(trc.rotation_euler.z)
    s.move(trc, [(0.0, Vector((tp.x, tp.y, 0)), (0, 0, ytr)), (0.2, Vector((tp.x, tp.y, 0)), (0, 0, ytr)), (0.68, Vector((tq.x, tq.y, 0)), (0, 0, ytr)), (1.0, Vector((tq.x, tq.y, 0)), (0, 0, ytr))], by="machine", ease=True)
    caused(s, trc)
    ld = lid(s, small, fm, t_s, name="weak spot sod", tilt=(2, -3), dur=0.07, sink=0.3)
    s.dust(Vector((Hs.x, Hs.y, 0.05)), t_s, w=1.2, h=0.4, dur=1.4, col=(0.8, 0.7, 0.5), dens=1.0, seed=6.0); s.shake(t_s, amp=0.02, dur=0.4)
    red = _mat("survey flag red", "#D8281C", rough=0.6)
    def pennant(tm): K.box("survey flag cloth", (0.075, 0, -0.05), (0.15, 0.006, 0.1), red, bev=0.0, parent=tm)
    f1 = Hs; fl1 = _E("survey flag one", loc=(f1.x, f1.y, 0.5))
    K.cyl("survey flag one pole", (f1.x, f1.y, 0.25), 0.01, 0.5, _mat("probe steel", "#8A9096", rough=0.3, metal=0.9), v=10, parent=fl1)
    K.box("survey flag one cloth", (f1.x + 0.075, f1.y, 0.45), (0.15, 0.006, 0.1), red, bev=0.0, parent=fl1)
    _keyloc(s, fl1, [(0.0, (f1.x, f1.y, 0.5)), (t_s, (f1.x, f1.y, 0.5)), (t_s + 0.07, (f1.x, f1.y, 0.22)), (1.0, (f1.x, f1.y, 0.22))])
    caused(s, fl1)
    s.act([(0.04, "step", (0.06, -0.14), 0.9)])
    fl2 = rod(s, "survey flag", rel([(0.0, (0.62, 0.85, -0.1)), (0.16, (0.62, 0.85, -0.1)), (0.32, (0.62, 0.85, -0.26)), (1.0, (0.62, 0.85, -0.26))]), length=0.5, r=0.01, top=pennant)
    caused(s, fl2)
    s.act([(0.03, "look", fl2, 0.6), (0.05, "face", "determined"), (0.5, "look", trc, 0.8), (t_s + 0.02, "look", Vector((Hs.x, Hs.y, 0.0)), 0.9), (t_s + 0.04, "face", "alarmed", 0.9),
           (0.9, "look", "lens", 1.0), (0.92, "face", "worried")])
    nm = ["stubble field", "crater limestone", "stubble tuft", "red tractor", "weak spot sod", "survey flag", "dust", "konya hills"]
    s.touch = tuple(f"{a}:{b}" for a in nm for b in nm)
    s.happens("on golden stubble at sunset Data plants a second red survey flag in the ground, a red tractor rolls up to the first flag and stops, and the marked ground under that flag sags a hand's depth without falling in",
              [fl2, trc, ld, fl1], 0.1, 0.92, moves=[fl2])
    s.orbit(0.0, 1.0, 7)
    return s.done()


SHOTS = {1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5}
