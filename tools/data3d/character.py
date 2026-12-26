"""Data, the rigged 3D character (rebuild of 2026-11-06, after the scratchpad was wiped).

Geometry is ChatGPT/Codex's approved model, built verbatim by base_build.py (NEVER redesign him). This module only
replaces what has to be animated: each one-capsule sleeve becomes upper arm + forearm with an ELBOW, each leg
thigh + shin with a KNEE, the eye pads become sunk eye SPHERES with lids, pupils and glints that move, the smile curve
becomes a lip tube with shape keys (rest flat line, smile, open, oh), and a deforming armature drives it all.

Units: the model is in rig units (0.2 m per unit); the armature object is scaled 0.2 so the world is in metres and
Data is 0.95 m tall. Rest facing is -Y. clock.FPS (30) fps; every time is seconds; frame F(t) = round(t*FPS) + 1.

    from character import load
    data = load(bpy.context.scene)
    data.place(x, y, rot_deg=90)           # faces +X
    data.walk_to((x1, y1), t0, t1)         # procedural walk: planted feet (measured), knees, bob
    data._arm_ik('L', world_point, t, elbow_out)   # 2-bone IK; at >= 99% reach the arm is EXACTLY straight
    data.look_at(point, t, max_yaw=40); data.expression('surprised', t0, t1); data.blink(t); data.breathe(t0, t1)
    data.act('shrug'|'wave'|'thumbs_up', t0, dur=0.3, hold=0.5); data.release(t)
    n = data.finish()
    arm_bend(data, f0, f1) -> (max_deg, mean_deg) elbow angle over frames (0 = straight)
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Euler, Quaternion

from clock import FPS   # the one clock (clock.py)
SCALE = 0.2
SOFT_Z = -0.0006   # metres the body settles when standing: a 0.198 m leg bends ~9 deg at the knee (-0.003 had him in a 20 deg squat all the time)
LEG_USE = 0.993     # the most of a leg the body ever stands on: 0.985 kept every planted knee bent 20-26 deg (a squat); 0.993 is ~13 deg, under the IK straight_at 0.995
HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_FIX = os.environ.get('PROFILE_FIX', '1') == '1'
EYE_CAP_DEG = 50     # the eyeball is a cap this many degrees off its front; its rim sits ~3 cm inside the head


# THE COAT FOLLOWS HIS LEGS (caaleb 2026-11-23, of the lightning short: "his legs are kind of glitching out of his
# coat"). The coat was skinned to his hips and spine only, so a leg that swung forward or back, a hop, a crouch or a sit
# drove the thigh straight through its front or back wall (measured on the rig: a 35 deg stride put 2 cm of thigh through
# the coat, a 60 deg step 3 cm, a sit 2.5 cm). Its skirt now rides the legs like a coat's: below the hip line each side
# goes with its own thigh (the middle shared), eased up into the body. The front follows higher than the back, so a
# thigh lifted to sit carries the front over the lap while the back stays on the seat. Weights in rig units (z up, -y
# front, the hips at z 1.25, x +-0.261). The coat's shape at rest is unchanged: these are only how it moves.
COAT_LEGS = (1.50, 1.70, 1.05, 1.20)   # full leg below / none above: the front (1.50, 1.70), the back (1.05, 1.20)
COAT_MID = 0.18                         # rig units either side of the middle where the two legs share the coat
SEW_STEP = 0.02     # rig units (2 cm on the model): how finely a sewn part is sliced up its height so it bends with the coat's folds
COAT_SEWN = ('Coat button', 'Coat center seam', 'Pocket', 'Pen')   # sewn on the coat: they ride its skin, not the chest


def _sstep(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


def coat_weights(p):
    """{bone: weight} for a point of the coat (rig units, rest pose): the body's share by height (root / spine / chest),
    and below the hip line its own thigh's share. Pure: tests read it without a scene."""
    z = p[2]; w = {'root': 0.0, 'spine': 0.0, 'chest': 0.0}
    if z < 1.45: w['root'] = 1.0
    elif z < 1.75: u = (z - 1.45) / 0.3; w['root'] = 1 - u; w['spine'] = u
    elif z < 2.0: w['spine'] = 1.0
    elif z < 2.3: u = (z - 2.0) / 0.3; w['spine'] = 1 - u; w['chest'] = u
    else: w['chest'] = 1.0
    zff, ztf, zfb, ztb = COAT_LEGS
    back = _sstep((p[1] + 0.1) / 0.2)
    zf, zt = zff + (zfb - zff) * back, ztf + (ztb - ztf) * back
    leg = 0.0 if z >= zt else _sstep((zt - z) / (zt - zf))
    if leg > 0:
        r = max(0.0, min(1.0, 0.5 + p[0] / (2 * COAT_MID)))
        w = {k: v * (1 - leg) for k, v in w.items()}
        w['leg.R'] = leg * r; w['leg.L'] = leg * (1 - r)
    return w


STEADY = os.environ.get("DATA_STEADY", "1") == "1"   # cast faces and human head speed (face_plan, head_follow); 0 only to compare
FACE_HOLD = 1.5        # s: the least a face he shows is held (lightning: 0.07-1.2 s)
FACE_HOLD_CUT = 0.5    # s: ... the first and last of a shot, which a cut bounds (the face he walks in with before the
                       # first bolt, the gulp the beat ends on): long enough to read, and the cut, not he, ends it
FACE_WINDOW, FACE_MAX = 6.0, 3   # at most this many faces START in any FACE_WINDOW seconds (lightning: 6-8 in a 4-5 s beat)
FACE_OPEN = 0.2        # s: the face a shot opens on, before its first reason (a bolt at 0.23 s): the reaction must
                       # not start before the thing it reacts to, so the face before it may be short
FACE_BLEND = 0.25      # s: the least a face takes to arrive (lightning: 0.06-0.12 s, a pop)
FACE_KIN = {'surprised': 'shock', 'alarmed': 'shock', 'worried': 'low', 'sad': 'low', 'happy': 'up', 'pleased': 'up',
            'determined': 'set', 'angry': 'set'}
KIN_SHARE, REST_SHARE, CHANGE_COST = 0.6, 0.2, 3.0


def _face_sim(a, b):
    if a == b: return 1.0
    if FACE_KIN.get(a) and FACE_KIN.get(a) == FACE_KIN.get(b): return KIN_SHARE
    if 'neutral' in (a, b): return REST_SHARE
    return 0.0


def face_plan(asked, T, fps=None, hold=FACE_HOLD, hold_cut=FACE_HOLD_CUT, hold_open=FACE_OPEN, window=FACE_WINDOW, most=FACE_MAX,
              blend_min=FACE_BLEND):
    """the faces he SHOWS, from the faces a shot ASKED for. asked: [(name, blend start, t0, t1 or None, blend)] in call
    order (the latest call owns a moment, as expression() always did); T: the shot's length in seconds. Returns
    [(name, blend start, t0, None, blend)]: a face changes only where the shot asked for a change (its reason), every
    face is held at least `hold` (the last, which the cut ends, `hold_cut`; the one it opens on, before the first
    reason, `hold_open`), at most `most` start in any `window` seconds, and each stretch
    shows the face asked for most of it (a kin face, shock for shock, counting KIN_SHARE). Pure."""
    fps = fps or FPS
    nf = max(1, int(round(T * fps)) + 1)
    if not asked: return []
    at = []
    for f in range(nf):
        t = f / fps; who = None
        for i, (nm, ta, t0, t1, bl) in enumerate(asked):
            if ta - 1e-6 <= t <= (math.inf if t1 is None else t1 + bl): who = i
        at.append(who)
    if any(w is not None for w in at):        # between two asks he keeps the face he has (he does not go blank), and
        first = next(w for w in at if w is not None)          # before the first ask he already wears it
        for f in range(nf):
            if at[f] is None: at[f] = first if f == 0 or at[f - 1] is None else at[f - 1]
    names = [('neutral' if w is None else asked[w][0]) for w in at]
    kin = [FACE_KIN.get(m, m) for m in names]       # a shock that flickers surprised / alarmed is ONE shock: it changes
    cand = [0] + [f for f in range(1, nf) if kin[f] != kin[f - 1]]     # where the feeling does
    H = int(round(hold * fps)); HC = int(round(hold_cut * fps)); HO = int(round(hold_open * fps)); Wn = window * fps
    pool = sorted(set(names))
    cum = {m: [0.0] for m in pool}
    for f in range(nf):
        for m in pool: cum[m].append(cum[m][-1] + _face_sim(m, names[f]))
    def seg(a, b):
        return max(((cum[m][b] - cum[m][a], m) for m in pool), key=lambda x: (x[0], x[1] == names[a]))
    blends = {f: int(math.ceil(max(blend_min, asked[at[f]][4] if at[f] is not None else 0.0) * fps)) for f in cand}
    import functools
    @functools.lru_cache(maxsize=None)
    def best(i, hist):
        """the best score from kept change cand[i] (hist: the kept starts before it, newest last, at most most-1)"""
        s = cand[i]; out = None
        B = 0 if s == 0 else blends[s]                     # a face is HELD from when it has arrived
        if nf - s >= HC + B or s == 0:
            sc_, nm = seg(s, nf); out = (sc_, ((s, nm),))
        h2 = (hist + (s,))[-(most - 1):] if most > 1 else ()
        for j in range(i + 1, len(cand)):
            e = cand[j]
            if e - s < (HO if s == 0 else H + B): continue
            if most >= 1 and len(hist) >= most - 1 and hist and e - (hist + (s,))[-most] <= Wn: continue
            r = best(j, h2)
            if r is None: continue
            sc_, nm = seg(s, e)
            v = (sc_ + r[0] - CHANGE_COST, ((s, nm),) + r[1])
            if out is None or v[0] > out[0]: out = v
        return out
    picked = best(0, ())[1]
    plan = []
    for k, (s, nm) in enumerate(picked):
        if k == 0:
            plan.append((nm, -blend_min, 0.0, None, blend_min)); continue
        w = at[s]
        ta = asked[w][1] if w is not None else s / fps          # the moment the shot asked for a change: the reason
        bl = max(blend_min, asked[w][4] if w is not None else 0.0)
        ta = max(ta, plan[-1][2])
        plan.append((nm, ta, ta + bl, None, bl))
    return plan


# THE HEAD MOVES AT A PERSON'S SPEED (same note: "his head moves really fast"). Measured on the lightning shots: the
# head whipped round at up to ~310 deg/s (a look keyed 0.08 s after the last, 40 deg away), with every face change
# adding a body take on top. Every bone that carries the head is FOLLOWED, not keyed: it chases the pose the shot asked
# for at no more than its top speed (deg/s), speeding up and slowing down at no more than its acceleration (deg/s^2),
# so a turn eases in, travels and settles on its mark, never overshooting. Head + neck + chest + spine together stay
# under a person's quick look (155 deg/s, all four turning one way at once); a small drift is untouched.
LIFE_AMP, LIFE_SLOW = 0.5, 1.8   # a held pose's drift: half as big, 1.8x as slow (alive())
HEAD_LIMITS = {'head': (70.0, 500.0), 'neck': (35.0, 300.0), 'chest': (25.0, 250.0), 'spine': (25.0, 250.0)}   # sum 155: store/steady.py HEAD_MAX


def _qmul(a, b):
    aw, ax, ay, az = a; bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz, aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw)


def _qrv(v):
    """the unit quaternion of a rotation vector (radians)"""
    a = math.sqrt(sum(x * x for x in v))
    if a < 1e-12: return (1.0, 0.0, 0.0, 0.0)
    s = math.sin(a / 2) / a; return (math.cos(a / 2), v[0] * s, v[1] * s, v[2] * s)


def head_follow(comps, vmax, amax, fps=None):
    """comps: four per-frame lists (w, x, y, z) of a bone's rotation. Returns them FOLLOWED: each frame turns toward
    the asked rotation at most vmax deg/s, changing speed by at most amax deg/s^2, braking in time to stop on it, so a
    turn eases in, travels and settles, never overshooting. Pure python: the tests run it without Blender."""
    fps = fps or FPS; n = len(comps[0])
    if n < 3: return comps
    dt = 1.0 / fps; V = math.radians(vmax); A = math.radians(amax)
    def unit(q):
        l = math.sqrt(sum(x * x for x in q)) or 1.0; return tuple(x / l for x in q)
    tg = [unit(tuple(comps[i][k] for i in range(4))) for k in range(n)]
    q = tg[0]; w = (0.0, 0.0, 0.0); out = [q]
    for k in range(1, n):
        t = tg[k]
        if sum(a * b for a, b in zip(q, t)) < 0: t = tuple(-x for x in t)
        d = _qmul(t, (q[0], -q[1], -q[2], -q[3]))            # parent-space turn from q to t
        sv = math.sqrt(d[1] ** 2 + d[2] ** 2 + d[3] ** 2); ang = 2 * math.atan2(sv, d[0])
        err = tuple(c / sv * ang for c in d[1:]) if sv > 1e-12 else (0.0, 0.0, 0.0)
        a_ = A * dt * dt                                       # per frame: the most the step may grow or shrink by
        want = min(V * dt, (-a_ + math.sqrt(a_ * a_ + 8 * a_ * ang)) / 2) / dt   # the fastest it can go and still stop
        vdes = tuple(e / ang * want for e in err) if ang > 1e-9 else (0.0, 0.0, 0.0)   # on the mark, frame by frame
        dv = tuple(a - b for a, b in zip(vdes, w)); dl = math.sqrt(sum(x * x for x in dv))
        if dl > A * dt: dv = tuple(x * A * dt / dl for x in dv)
        w = tuple(a + b for a, b in zip(w, dv))
        step = tuple(x * dt for x in w)
        if ang > 1e-9 and math.sqrt(sum(x * x for x in step)) > ang and sum(a * b for a, b in zip(step, err)) > 0:
            step = err; w = tuple(x / dt for x in err)       # land on it, no overshoot
        q = unit(_qmul(_qrv(step), q))
        if sum(a * b for a, b in zip(q, out[-1])) < 0: q = tuple(-x for x in q)
        out.append(q)
    return [[o[i] for o in out] for i in range(4)]



GAZE_SIG, GAZE_HOLD, GAZE_CAP, GAZE_EASE = 8.0, 0.85, 18.0, 2.0   # frames, share, degrees, frames: the neck soaks up the body's bob (gaze_steady)


def _qinv(q): return (q[0], -q[1], -q[2], -q[3])


def _qang_(a, b):
    d = abs(sum(x * y for x, y in zip(a, b))); return math.degrees(2 * math.acos(min(1.0, d)))


def gaze_steady(world, sig=GAZE_SIG, hold=GAZE_HOLD, cap=GAZE_CAP, ease=GAZE_EASE):
    """THE NECK STEADIES THE HEAD (caaleb 2026-11-23: "he's twidgeting too fast ... his head moves really fast"). A
    person's neck counters the bob of a hop, a stagger, a stride, so the head (and the gaze) rides smooth while the body
    jolts; Data's head was bolted to his chest and shook with every one (lightning: the head's turn in the world off its
    own 1 s course by 26-45 deg/s at the median). world: per-frame unit quaternions (w, x, y, z) of the head in the
    world. Returns the per-frame WORLD correction (a quaternion to put in front) that takes `hold` of the way to the
    head's own low-passed course (Gaussian, `sig` frames), at most `cap` degrees: a deliberate turn, slower than the
    jolt, passes through; the jolt is soaked up. The correction is itself low-passed (`ease` frames), so the neck never
    snaps: it moves like a neck, not like a gimbal. Pure."""
    n = len(world)
    if n < 3: return [(1.0, 0.0, 0.0, 0.0)] * n
    qs = [tuple(world[0])]
    for q in world[1:]:
        q = tuple(q); qs.append(q if sum(a * b for a, b in zip(q, qs[-1])) >= 0 else tuple(-x for x in q))
    comps = [_gauss([q[i] for q in qs], sig) for i in range(4)]
    out = []
    for k in range(n):
        t = tuple(c[k] for c in comps); l = math.sqrt(sum(x * x for x in t)) or 1.0; t = tuple(x / l for x in t)
        d = _qmul(t, _qinv(qs[k]))                                     # world turn from where it is to its course
        if d[0] < 0: d = tuple(-x for x in d)
        sv = math.sqrt(d[1] ** 2 + d[2] ** 2 + d[3] ** 2); ang = 2 * math.atan2(sv, d[0])
        if sv < 1e-12: out.append((1.0, 0.0, 0.0, 0.0)); continue
        a = min(ang * hold, math.radians(cap))
        out.append(_qrv(tuple(c / sv * a for c in d[1:])))
    if ease:
        cs = [_gauss([q[i] for q in out], ease) for i in range(4)]
        out = []
        for k in range(n):
            q = tuple(c[k] for c in cs); l = math.sqrt(sum(x * x for x in q)) or 1.0; out.append(tuple(x / l for x in q))
    return out

LOOK_GAP = 0.8        # s between the moments two head turns arrive (lightning: looks asked 0.35-0.45 s apart, the head
                      # always on its way somewhere). A look asked sooner is a glance: the eyes go, the head stays
LOOK_SMALL = 6.0      # degrees: a turn this small is not worth a head move of its own either


def look_plan(dirs, T, gap=LOOK_GAP, small=LOOK_SMALL, fps=None):
    """which asked looks he turns his HEAD for. dirs: [(t, (yaw, tilt))] by time, each the moment a look arrives and
    where it points. Keeps a set whose arrivals are at least `gap` apart that leaves his head as close as it can to
    where the shot asked it to point, over the whole shot (degrees off, frame by frame), each kept turn costing a
    little, so a flick there and back inside `gap` is one held look, not two whips. The first look is always kept
    (he has to be looking somewhere). Returns the kept indices. Pure."""
    fps = fps or FPS
    nl = len(dirs)
    if nl == 0: return []
    nf = max(1, int(round(T * fps)) + 1)
    fr = [max(0, min(nf - 1, int(round(t * fps)))) for t, _ in dirs]
    def off(a, b): return math.hypot(a[0] - b[0], a[1] - b[1])
    asked_at = []; j = 0
    for f in range(nf):
        while j + 1 < nl and fr[j + 1] <= f: j += 1
        asked_at.append(dirs[j][1])
    pre = [[0.0] * (nf + 1) for _ in range(nl)]
    for i in range(nl):
        for f in range(nf): pre[i][f + 1] = pre[i][f] + off(dirs[i][1], asked_at[f])
    G = gap * fps; COST = small * fps * 0.25
    import functools
    @functools.lru_cache(maxsize=None)
    def best(i):
        """least error from kept look i (held from its arrival) to the end"""
        a = fr[i] if i else 0
        out = (pre[i][nf] - pre[i][a], (i,))
        for j in range(i + 1, nl):
            if fr[j] - fr[i] < G: continue
            if off(dirs[i][1], dirs[j][1]) < small: continue
            r = best(j)
            v = (pre[i][fr[j]] - pre[i][a] + COST + r[0], (i,) + r[1])
            if v[0] < out[0]: out = v
        return out
    return list(best(0)[1])


def F(t):
    return int(round(t * FPS)) + 1


def ease(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


# ------------------------------------------------------------------------------------------------ geometry helpers
def head_surface_y(x, z, cx=0.0, cz=3.525, rx=0.929, ry=0.69, rz=0.86):
    """y of the head ellipsoid's front surface at (x, z) in rig units (the base head after every shift)."""
    v = 1 - ((x - cx) / rx) ** 2 - ((z - cz) / rz) ** 2
    return -ry * math.sqrt(max(0.01, v))


def _capsule(name, a, b, r, mat, segs=40):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=24, location=(a + b) / 2)
    o = bpy.context.object; o.name = name
    o.scale = (r, r, (b - a).length / 2 + r)
    o.rotation_euler = (b - a).to_track_quat('Z', 'Y').to_euler()
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    return o


def _sphere(name, loc, r, mat, scale=None, segs=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=24, location=loc)
    o = bpy.context.object; o.name = name; o.scale = scale or (r, r, r)
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    return o


def _cap(name, centre, r, mat, keep, segs=48):
    """a spherical shell piece: the verts of a sphere of radius r (local, centred at origin) for which keep(n) holds"""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=32, location=centre)
    o = bpy.context.object; o.name = name; o.scale = (r, r, r)
    bm = bmesh.new(); bm.from_mesh(o.data)
    for v in bm.verts: v.co = Vector((v.co.x, -v.co.z, v.co.y))        # poles on Y: a y-cut is a ring, a z-cut a meridian
    kill = [v for v in bm.verts if not keep(v.co.normalized())]
    bmesh.ops.delete(bm, geom=kill, context='VERTS')
    bm.to_mesh(o.data); bm.free(); o.data.update()
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = True
    return o


def _tube(path, r=0.016, m=10, normal=Vector((0, -1, 0))):
    """verts/faces of a closed tube along a closed path (list of Vectors)"""
    n = len(path); verts = []; faces = []
    for i, p in enumerate(path):
        tn = (path[(i + 1) % n] - path[i - 1]).normalized()
        nx = normal - normal.dot(tn) * tn
        if nx.length < 1e-4: nx = Vector((0, 0, 1)) - tn.z * tn
        nx.normalize(); bn = tn.cross(nx)
        for k in range(m):
            a = 2 * math.pi * k / m
            verts.append(p + r * (math.cos(a) * nx + math.sin(a) * bn))
    for i in range(n):
        for k in range(m):
            faces.append((i * m + k, i * m + (k + 1) % m, ((i + 1) % n) * m + (k + 1) % m, ((i + 1) % n) * m + k))
    return verts, faces


def _mouth_paths(n=24):
    """closed paths of 2n points on the head surface: rest (thin closed lips), smile, open, oh"""
    def on_head(x, z, off=0.03):
        return Vector((x, head_surface_y(x, z) - off, z))
    def two_rows(fz, x0, x1, gap):
        top = [on_head(x0 + (x1 - x0) * i / (n - 1), fz(x0 + (x1 - x0) * i / (n - 1)) + gap) for i in range(n)]
        bot = [on_head(x1 + (x0 - x1) * i / (n - 1), fz(x1 + (x0 - x1) * i / (n - 1)) - gap) for i in range(n)]
        return top + bot
    def ellipse(cx, cz, rx, rz):
        pts = []
        for i in range(2 * n):
            a = math.pi - 2 * math.pi * i / (2 * n)          # start at the left corner, over the top, back under
            pts.append(on_head(cx + rx * math.cos(a), cz + rz * math.sin(a)))
        return pts
    # REST is a still, closed smile: a thin line with the corners turned up (operator, 2026-11-06: from the side the flat
    # dark slab read as a moustache). 'smile' is the bigger version; talking keys still move freely over it.
    rest = two_rows(lambda x: 3.085 + 0.07 * (x / 0.30) ** 2, -0.30, 0.30, 0.005)
    smile = two_rows(lambda x: 3.065 + 0.16 * (x / 0.37) ** 2, -0.37, 0.37, 0.009)
    opn = ellipse(0.0, 3.10, 0.27, 0.17)
    oh = ellipse(0.0, 3.08, 0.13, 0.13)
    # FROWN: the same thin closed line with its corners turned DOWN (2026-11-12, the second 3D short: every face he had
    # was some amount of smile, so "worried" over a rotting banana still read as pleased). Closed, never a hole.
    frown = two_rows(lambda x: 3.10 - 0.055 * (x / 0.26) ** 2, -0.26, 0.26, 0.005)
    # GRIN: the open smile, a D on its back (caaleb 2026-11-13: "he needs be be able to open his mouth"): the top lip is
    # the smile's own curve, the bottom drops into a deep round. Filled (inside, tongue), never a black hole.
    def d_shape(x0, x1, top, depth):
        tp = [on_head(x0 + (x1 - x0) * i / (n - 1), top(x0 + (x1 - x0) * i / (n - 1))) for i in range(n)]
        bt = []
        for i in range(n):
            x = x1 + (x0 - x1) * i / (n - 1); u = x / x1
            bt.append(on_head(x, top(x) - depth * max(0.0, 1 - u * u) ** 0.75))
        return tp + bt
    grin = d_shape(-0.34, 0.34, lambda x: 3.10 + 0.13 * (x / 0.34) ** 2, 0.22)
    # SIDE: the mouth PULLED TO ONE SIDE (2026-11-14, of 'wry' read as contented: a symmetric face has no skepticism in
    # it). The closed line slides toward one cheek and shortens; the near corner hitches up a touch, the far one goes
    # flat and a little down. side_R pulls toward +x (his right), side_L is its mirror. A shape key only: at 0 the
    # mouth is the approved rest line, so his look is unchanged.
    def pulled(sg):
        c = sg * 0.15; half = 0.25
        def fz(x):
            u = (x - c) / half * sg                       # +1 at the pulled corner, -1 at the far one
            return 3.09 + 0.06 * max(0.0, u) ** 2 - 0.04 * max(0.0, -u) ** 2
        return two_rows(fz, c - half, c + half, 0.005)
    return {'rest': rest, 'smile': smile, 'open': opn, 'oh': oh, 'frown': frown, 'grin': grin,
            'side_R': pulled(1), 'side_L': pulled(-1)}


MOUTH_KEYS = ('smile', 'open', 'oh', 'frown', 'grin', 'side_R', 'side_L')


# ------------------------------------------------------------------------------------------------ the character
class Data:
    EXPRESSIONS = {
        # 2026-11-13 (caaleb: "we need to do a lot of work on how he express"): rendered side by side the seven faces
        # were nearly one face. Each now has its own BROW SHAPE (worry lifts the inner ends, mad drops them) and its
        # own EYES (squint is the lower lid rising: the eye smile), so it reads at phone size from the brows alone.
        # The glasses frame hides the top and bottom ~30 deg of each eye, so a lid under ~0.35 is never SEEN.
        'neutral': dict(smile=0.0, open=0.0, oh=0.0, brow=0.0, lid=0.0),
        'happy': dict(smile=0.0, open=0.0, oh=0.0, brow=0.1, lid=0.0, squint=0.95, grin=1.0),
        'pleased': dict(smile=1.0, open=0.0, oh=0.0, brow=0.08, lid=0.0, squint=0.95),
        # 2026-11-14: held APART by tests/test_data3d_face.py (every face at least MIN_APART from neutral and from every
        # other face over what a viewer can see). worried/sad, surprised/alarmed and talk/neutral were under it.
        'surprised': dict(smile=0.0, open=0.75, oh=0.0, brow=0.4, lid=0.0, frown=0.0, worry=0.1),    # brows at their highest, the mouth dropped open, nothing turned down
        'worried': dict(smile=0.0, open=0.0, oh=0.0, brow=0.18, lid=0.25, frown=0.9, worry=1.0),     # inner brows lifted high, eyes open, the mouth pressed down
        'alarmed': dict(smile=0.0, open=0.5, oh=0.0, brow=0.3, lid=0.0, frown=0.85, worry=0.75),     # brows high and pinched up in the middle, eyes wide, the mouth turned down: shock without the mouth hole
        'talk': dict(smile=0.2, open=0.6, oh=0.0, brow=0.08, lid=0.0),
        # SKEPTICAL: one brow cocked up, the mouth pulled flat to one side, heavy lids. The symmetric "flat half smile"
        # read as contented (judge, 11-14); a face that is the same on both sides cannot doubt anything.
        'wry': dict(smile=0.0, open=0.0, oh=0.0, brow=0.1, lid=0.45, frown=0.15, squint=0.15, cock=1.0, side=0.85),
        # the mouth PRESSED, not smiling: at smile 0.15 over his resting smile 'determined' read as pleased (face lint, 11-14)
        'determined': dict(smile=0.0, open=0.0, oh=0.0, brow=0.12, lid=0.5, mad=0.75, squint=0.55, frown=0.45),
        'sad': dict(smile=0.0, open=0.0, oh=0.0, brow=0.0, lid=0.7, frown=0.8, worry=0.8),          # brows not raised, lids heavy, the mouth down
        # OUTRAGED (11-19 judge, twice: "his outraged look reads as sad or dazed, flat brows, no anger"): no face here
        # was ANGRY. Brows slammed down hard in the middle, a hard squint, the mouth open and turned down: a shout.
        # (an open, turned-down mouth read as crying: the shout is a wide flat grimace under glaring lids)
        'angry': dict(smile=0.0, open=0.28, oh=0.0, brow=0.0, lid=0.62, mad=1.0, squint=0.9, frown=0.75),
    }
    NOT_SMILING = ('worried', 'alarmed', 'surprised', 'sad', 'wry', 'determined', 'angry')   # store/facelint.py holds their windows

    def __init__(self, sc):
        self.sc = sc; self._end = 0.0; self._ik_last = {}
        self.face_log = []      # every expression() as (name, start of its blend, t0, t1 or None, blend): store/facelint.py reads it
        self.face_asked = []    # what the shot ASKED for, in call order; finish() casts face_log from it (face_plan)
        self._blink_calls = []  # the shot's own blinks, keyed in finish() once the faces are cast
        self._directing = False
        self.look_asked = []    # every look_at() the shot asked for: (target, t, max_yaw, max_pitch, blend, eyes, gaze calls before it)
        self._look_k = None
        self._neck_looks = []   # look_at's neck share: (t, blend, degrees), layered onto the neck in finish()
        self._eye_looks = []    # look_at's eye targets: (t, blend, target, gaze calls before it), aimed in finish()
        self._gaze_calls = []   # every explicit gaze() frame, in call order: a later gaze() at a look's frame wins
        self._blinks = []       # every blink() time: the life pass spaces its own around them
        self._turns = []        # (t, blend, yaw, tilt) of every look_at: a big head turn gets a blink, as people do
        self._approaches = []   # (side, f0, f1) of every hand travel (_hand_path): store/twitch.py measures their bulge
        self._performs = []     # every perform() start: a face change there already has its whole-body act
        self._ik_keys = {}      # (side, frame) -> (world target, elbow_out, error when solved): finish() re-solves drift
        self.hands_resolved = (0, 0.0)
        self._build()
        # the RESTING face is keyed on frame one. Unkeyed, every shape key and the mouth cavity sat at full value, and the
        # first expression() keyed that "current" state as its start: a shot whose first expression came late opened on
        # a wide dark mouth hole (11-12 judge, shot 3: "a large dark open-mouth slab ... the first thing seen").
        self._face(0.0, **self.EXPRESSIONS['neutral'])

    # ---------------------------------------------------------------- build
    def _build(self):
        src = open(os.path.join(HERE, 'base_build.py')).read().split('\n')
        keep = [l for i, l in enumerate(src, 1) if i not in (8, 9, 10, 11) and i < 197]
        ns = {'__name__': 'base_build'}
        before = set(bpy.data.objects)
        exec('\n'.join(keep), ns)
        parts = [o for o in ns['parts']]
        root = bpy.data.objects.get('DATA_ROOT')
        for o in parts: o.parent = None
        if root: bpy.data.objects.remove(root)
        mats = {m.name: m for m in bpy.data.materials}
        self.M = lambda n: mats[n]
        teal, ivory, black, eye, pupil = mats['Data / teal'], mats['Coat / warm ivory'], mats['Frames / charcoal'], mats['Eyes / ivory'], mats['Pupils / deep charcoal']
        P = {}
        for o in parts: P.setdefault(o.name.split('.')[0], []).append(o)
        # ---- limbs: the one-capsule sleeve and leg become two capsules with a joint
        for o in P['Sleeve'] + P['Leg']: bpy.data.objects.remove(o)
        self.J = {}            # joints in rig units
        for s, sg in (('L', -1), ('R', 1)):
            sh = Vector((sg * 0.37, 0.0, 2.42)); el = Vector((sg * 0.52, -0.01, 1.95)); wr = el + (el - sh) * 0.95   # collinear at rest: 0 deg
            hip = Vector((sg * 0.261, 0.007, 1.25)); kn = Vector((sg * 0.261, 0.007, 0.72)); an = Vector((sg * 0.261, 0.007, 0.26))
            self.J[s] = dict(sh=sh, el=el, wr=wr, hip=hip, kn=kn, an=an)
            P.setdefault('Upper arm', []).append(_capsule(f'Upper arm.{s}', sh, el, 0.214, ivory))
            P.setdefault('Forearm', []).append(_capsule(f'Forearm.{s}', el, wr, 0.205, ivory))
            P.setdefault('Thigh', []).append(_capsule(f'Thigh.{s}', hip, kn, 0.162, teal))
            P.setdefault('Shin', []).append(_capsule(f'Shin.{s}', kn, an, 0.150, teal))
        # ---- face: eye spheres sunk into the head, lids, pupils and glints on the sphere, the lip tube, a cavity
        for o in P['Eye white'] + P['Pupil'] + P['Eye glint'] + P['Eye glint small'] + P['Smile']: bpy.data.objects.remove(o)
        self.R_EYE = 0.30; self.EYE = {}
        for s, sg in (('L', -1), ('R', 1)):
            ex, ez = sg * 0.411, 3.73
            ys = head_surface_y(ex, ez); protrude = 0.07
            c = Vector((ex, ys - protrude + self.R_EYE, ez))
            self.EYE[s] = c
            ball = _cap(f'Eye ball.{s}', c, self.R_EYE, eye, lambda n: -n.y > math.cos(math.radians(EYE_CAP_DEG)))   # only the front dome: a whole sphere showed its white outside the lens in three-quarter view
            gaze = bpy.data.objects.new(f'Gaze.{s}', None); bpy.context.collection.objects.link(gaze); gaze.location = c
            bpy.context.view_layer.update()
            pup = _cap(f'Pupil.{s}', c, self.R_EYE + 0.005, pupil, lambda n: -n.y > math.cos(math.radians(31)))   # a cap ON the sphere: under a closed lid everywhere
            g1 = _sphere(f'Eye glint.{s}', c + (self.R_EYE + 0.004) * Vector((-0.17, -0.97, 0.18)).normalized(), 0.04, eye, (0.045, 0.012, 0.043))
            g2 = _sphere(f'Eye glint small.{s}', c + (self.R_EYE + 0.004) * Vector((0.17, -0.97, -0.12)).normalized(), 0.02, eye, (0.02, 0.009, 0.019))
            for o in (pup, g1, g2): o.parent = gaze; o.matrix_parent_inverse = gaze.matrix_world.inverted()
            gaze.rotation_euler = (0, 0, math.radians(-4 * sg))        # a slight convergence, like the base model's gaze
            up = _cap(f'Lid upper.{s}', c, self.R_EYE + 0.025, teal, lambda n: -n.y > math.cos(math.radians(88)) and n.z > -0.001)
            lo = _cap(f'Lid lower.{s}', c, self.R_EYE + 0.025, teal, lambda n: -n.y > math.cos(math.radians(88)) and n.z < 0.001)
            pu = bpy.data.objects.new(f'Lid pivot upper.{s}', None); pl = bpy.data.objects.new(f'Lid pivot lower.{s}', None)
            for e in (pu, pl): bpy.context.collection.objects.link(e); e.location = c
            bpy.context.view_layer.update()
            up.parent = pu; up.matrix_parent_inverse = pu.matrix_world.inverted()
            lo.parent = pl; lo.matrix_parent_inverse = pl.matrix_world.inverted()
            pu.rotation_euler = (math.radians(-100), 0, 0); pl.rotation_euler = (math.radians(100), 0, 0)
            self.EYE[s + 'gaze'] = gaze; self.EYE[s + 'up'] = pu; self.EYE[s + 'lo'] = pl
            P.setdefault('face', []).extend([ball, gaze, pu, pl])
        paths = _mouth_paths()
        LIP_R = 0.009                                        # a thin line, not a slab
        verts, faces = _tube(paths['rest'], r=LIP_R)
        me = bpy.data.meshes.new('Lips'); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
        # the lip is a slightly darker tint of his own skin, never dark brown: nothing in profile reads as facial hair
        lip_m = bpy.data.materials.new('Mouth / lip'); lip_m.use_nodes = True
        lb = lip_m.node_tree.nodes['Principled BSDF']; tb = teal.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value
        lb.inputs['Base Color'].default_value = (tb[0] * 0.55, tb[1] * 0.6, tb[2] * 0.6, 1); lb.inputs['Roughness'].default_value = 0.5
        lips = bpy.data.objects.new('Lips', me); bpy.context.collection.objects.link(lips); lips.data.materials.append(lip_m)
        for p in me.polygons: p.use_smooth = True
        lips.shape_key_add(name='Basis')
        for key in MOUTH_KEYS:
            v2, _ = _tube(paths[key], r=LIP_R); sk = lips.shape_key_add(name=key)
            for i, v in enumerate(v2): sk.data[i].co = v
        # THE INSIDE OF THE MOUTH: a skin of the lip outline itself, a little behind the lip, in a deep warm red, with the
        # same shape keys as the lips, so it is exactly as big as the mouth is open and nothing when it is shut. The old
        # inside was a black sphere scaled up behind the lips: "a dark open-mouth slab", the reason the mouth was banned.
        nn = len(paths['rest']) // 2
        def fill_pts(path):
            return [Vector(v) + Vector((0, 0.006, 0)) for v in path]
        fv = fill_pts(paths['rest'])
        ffaces = [(i, i + 1, 2 * nn - 2 - i, 2 * nn - 1 - i) for i in range(nn - 1)]
        fme = bpy.data.meshes.new('Mouth inside'); fme.from_pydata([tuple(v) for v in fv], [], ffaces); fme.update()
        in_m = bpy.data.materials.new('Mouth / inside'); in_m.use_nodes = True
        ib = in_m.node_tree.nodes['Principled BSDF']; ib.inputs['Base Color'].default_value = (0.16, 0.025, 0.03, 1); ib.inputs['Roughness'].default_value = 0.45
        fill = bpy.data.objects.new('Mouth inside', fme); bpy.context.collection.objects.link(fill); fill.data.materials.append(in_m)
        fill.shape_key_add(name='Basis')
        for key in MOUTH_KEYS:
            sk = fill.shape_key_add(name=key)
            for i, v in enumerate(fill_pts(paths[key])): sk.data[i].co = v
        # each lip key drives the same key on the inside
        for key in MOUTH_KEYS:
            fc = fill.data.shape_keys.key_blocks[key].driver_add('value'); dr = fc.driver; dr.type = 'AVERAGE'
            var = dr.variables.new(); var.type = 'SINGLE_PROP'; var.targets[0].id_type = 'KEY'
            var.targets[0].id = lips.data.shape_keys; var.targets[0].data_path = f'key_blocks["{key}"].value'
        # the tongue: a soft pink lozenge low in the mouth, scaled with how open it is (the old cavity's job)
        tg_m = bpy.data.materials.new('Mouth / tongue'); tg_m.use_nodes = True
        tb_ = tg_m.node_tree.nodes['Principled BSDF']; tb_.inputs['Base Color'].default_value = (0.62, 0.17, 0.2, 1); tb_.inputs['Roughness'].default_value = 0.4
        cav = _sphere('Mouth tongue', (0, head_surface_y(0, 2.99) - 0.027, 2.99), 1.0, tg_m, (0.001, 0.001, 0.001))
        self.lips = lips; self.cavity = cav; self.mouth_inside = fill
        P.setdefault('face', []).extend([lips, cav, fill])
        # ---- profile fix: ears swept back, temples on the head
        if PROFILE_FIX:
            for o in P['Ear']: o.rotation_euler.x = math.radians(-30)
        # ---- the armature
        arm_data = bpy.data.armatures.new('DataRig'); arm = bpy.data.objects.new('Data', arm_data)
        bpy.context.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        eb = arm_data.edit_bones
        def bone(name, head, tail, parent=None):
            b = eb.new(name); b.head = Vector(head); b.tail = Vector(tail); b.use_connect = False
            if parent: b.parent = eb[parent]
            return b
        bone('root', (0, 0, 1.25), (0, 0, 1.55))
        bone('spine', (0, 0, 1.55), (0, 0, 2.05), 'root'); bone('chest', (0, 0, 2.05), (0, 0, 2.55), 'spine')
        bone('neck', (0, 0, 2.55), (0, 0, 2.75), 'chest'); bone('head', (0, 0, 2.75), (0, 0, 3.6), 'neck')
        for s in 'LR':
            J = self.J[s]
            bone(f'clav.{s}', (J['sh'].x * 0.3, 0, 2.45), J['sh'], 'chest')
            bone(f'arm.{s}', J['sh'], J['el'], f'clav.{s}'); bone(f'fore.{s}', J['el'], J['wr'], f'arm.{s}')
            bone(f'hand.{s}', J['wr'], J['wr'] + Vector((0.08 * (1 if s == 'R' else -1), -0.04, -0.34)), f'fore.{s}')
            bone(f'leg.{s}', J['hip'], J['kn'], 'root'); bone(f'shin.{s}', J['kn'], J['an'], f'leg.{s}')
            bone(f'foot.{s}', J['an'], J['an'] + Vector((0, -0.36, -0.18)), f'shin.{s}')
        # EARS THAT ACT (caaleb 2026-11-13, "that was just smiles and frowns"): each ear gets a bone from its base on
        # the head to its tip, so it can droop, perk and flick. At rest the bone does nothing: the silhouette is as approved.
        bpy.context.view_layer.update()
        self.EAR = {}
        for o in P['Ear']:
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            sd = 'L' if o.matrix_world.translation.x < 0 else 'R'
            lo_z = min(p_.z for p_ in pts); hi = max(pts, key=lambda p_: p_.z)
            ctr = sum(pts, Vector()) / 8
            base = Vector((ctr.x, ctr.y, lo_z + 0.25 * (hi.z - lo_z)))
            bone(f'ear.{sd}', base, Vector((ctr.x, hi.y if abs(hi.y - ctr.y) < 0.3 else ctr.y, hi.z)), 'head')
            self.EAR[sd] = o
        bpy.ops.object.mode_set(mode='OBJECT')
        self.arm = arm; self.pb = arm.pose.bones
        for pb in self.pb: pb.rotation_mode = 'XYZ'
        arm.scale = (SCALE, SCALE, SCALE)
        self.U = (self.J['L']['el'] - self.J['L']['sh']).length * SCALE
        self.Fo = (self.J['L']['wr'] - self.J['L']['el']).length * SCALE
        self.LEG = ((self.J['L']['kn'] - self.J['L']['hip']).length, (self.J['L']['an'] - self.J['L']['kn']).length)   # rig units
        self.height = 0.95
        # ---- attach: rigid parts to bones, the coat deforms over root/spine/chest
        def rigid(o, bname):
            b = arm_data.bones[bname]
            o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = bname
            o.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
        head_parts = ['Head', 'Glasses frame', 'Glasses bridge', 'Temple', 'Brow', 'Nose', 'face']
        for key in head_parts:
            for o in P.get(key, []): rigid(o, 'head')
        for sd, o in self.EAR.items(): rigid(o, f'ear.{sd}')
        for o in P['Neck']: rigid(o, 'neck')
        for key in ('Shirt opening', 'Tie knot', 'Tie blade', 'Lapel', 'Pocket', 'Pen', 'Coat button', 'Coat center seam'):
            for o in P.get(key, []): rigid(o, 'chest')
        for o in P['Upper arm']: rigid(o, 'arm.' + o.name[-1])
        for o in P['Forearm']: rigid(o, 'fore.' + o.name[-1])
        for o in P['Thigh']: rigid(o, 'leg.' + o.name[-1])
        for o in P['Shin']: rigid(o, 'shin.' + o.name[-1])
        for o in P['Mitten'] + P['Thumb']:
            rigid(o, 'hand.' + ('L' if o.matrix_world.translation.x < 0 else 'R'))
        for o in P['Shoe']:
            rigid(o, 'foot.' + ('L' if o.matrix_world.translation.x < 0 else 'R'))
        coat = P['Coat / continuous tapered body'][0]
        coat.parent = arm; coat.matrix_parent_inverse = Matrix.Identity(4)
        for name in ('root', 'spine', 'chest', 'leg.L', 'leg.R'): coat.vertex_groups.new(name=name)
        for v in coat.data.vertices:
            p = Vector((v.co.x * coat.scale.x + coat.location.x, v.co.y * coat.scale.y + coat.location.y, v.co.z * coat.scale.z + coat.location.z))
            for name, ww in coat_weights(p).items():
                if ww > 0: coat.vertex_groups[name].add([v.index], ww, 'REPLACE')
        md = coat.modifiers.new('Rig', 'ARMATURE'); md.object = arm
        while coat.modifiers[0] != md: bpy.ops.object.modifier_move_up({'object': coat}, modifier=md.name) if False else coat.modifiers.move(len(coat.modifiers) - 1, 0)
        # what is sewn on the lower coat (its buttons, its seam, the pocket and its pen) rides the coat's own SURFACE, so a
        # hem that swings with a leg takes them with it: rigid to the chest, the seam hung under a lifted hem like a stick;
        # skinned like the coat's cage, it stood off the smoothed coat across a fold (a thin line in front of a tuck)
        bpy.context.view_layer.update()
        Ai = arm.matrix_world.inverted()
        for key in COAT_SEWN:
            for o in list(P.get(key, [])):
                if o.type == 'CURVE':                  # the binding takes a mesh: the same tube, as a mesh
                    dg = bpy.context.evaluated_depsgraph_get()
                    me_ = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); mw = o.matrix_world.copy(); nm = o.name
                    o2 = bpy.data.objects.new(nm + ' mesh', me_); bpy.context.collection.objects.link(o2)
                    if not me_.materials:
                        for m_ in o.data.materials: me_.materials.append(m_)
                    P[key] = [x for x in P[key] if x != o] + [o2]
                    bpy.data.objects.remove(o); o2.name = nm; o2.matrix_world = mw; o = o2
                    bpy.context.view_layer.update()
                pts = [Ai @ (o.matrix_world @ v.co) for v in o.data.vertices]
                if min(p.z for p in pts) >= COAT_LEGS[1]: continue
                # a straight part has rings only at its ends (the seam: two, 64 cm apart), and a chord cannot bend over
                # a fold, so across a tuck it stood straight in front of the coat (the thin line, 2026-11-23): slice it
                # every SEW_STEP up its height so every ring rides the coat's surface where it is
                import bmesh
                bm = bmesh.new(); bm.from_mesh(o.data)
                L = Ai @ o.matrix_world; Li = L.inverted(); zs = [(L @ v.co).z for v in bm.verts]   # in the rig's own units
                no = (Li.to_3x3().transposed() @ Vector((0, 0, 1))).normalized()
                z = min(zs) + SEW_STEP
                while z < max(zs):
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Li @ Vector((0, 0, z)), plane_no=no)
                    z += SEW_STEP
                bm.to_mesh(o.data); bm.free()
                mw = o.matrix_world.copy(); o.parent = arm; o.parent_type = 'OBJECT'; o.matrix_parent_inverse = Matrix.Identity(4)
                o.matrix_world = mw; bpy.context.view_layer.update()
                m2 = o.modifiers.new('Sewn', 'SURFACE_DEFORM'); m2.target = coat
                while o.modifiers[0] != m2: o.modifiers.move(len(o.modifiers) - 1, 0)
                with bpy.context.temp_override(object=o, active_object=o):
                    bpy.ops.object.surfacedeform_bind(modifier=m2.name)
        self.parts = [o for o in bpy.data.objects if o not in before and o != arm]
        self.brows = P['Brow']
        bpy.context.view_layer.update()
        # which brow is on which side (each is its own curve object, origin at the head; the side is in its points)
        self.BROW_SIDE = {}
        for b in self.brows:
            xs = [(b.matrix_world @ Vector(p.co[:3])).x for sp in b.data.splines for p in sp.points]
            self.BROW_SIDE[b.name] = 'L' if sum(xs) / max(1, len(xs)) < 0 else 'R'
        self._brow_shapes()
        self.sc.frame_set(1)
        self._rest = {pb.name: pb.bone.matrix_local.copy() for pb in self.pb}

    # ---------------------------------------------------------------- basics
    def place(self, x, y, rot_deg=0.0):
        self.arm.location = (x, y, 0); self.arm.rotation_euler = (0, 0, math.radians(rot_deg)); bpy.context.view_layer.update()

    def pos(self):
        return Vector(self.arm.location)

    def forward(self, yaw=None):
        yaw = self.arm.rotation_euler.z if yaw is None else yaw
        return Vector((math.sin(yaw), -math.cos(yaw), 0))

    def _obj_loc(self, t):
        self.sc.frame_set(F(t)); return Vector(self.arm.location), self.arm.rotation_euler.z

    def _kobj(self, t, loc=None, rot=None):
        if loc is not None: self.arm.location = (loc[0], loc[1], loc[2] if len(loc) > 2 else self.arm.location.z); self.arm.keyframe_insert('location', frame=F(t))
        if rot is not None: self.arm.rotation_euler.z = rot; self.arm.keyframe_insert('rotation_euler', frame=F(t))
        self._end = max(self._end, t)

    def _k(self, bone, t, rot=None):
        pb = self.pb[bone]
        if rot is not None:
            pb.rotation_euler = tuple(math.radians(v) for v in rot); pb.keyframe_insert('rotation_euler', frame=F(t))
            if bone[:4] in ('arm.', 'fore'):          # an FK key on this frame replaces the IK solve there: nothing to re-solve
                self._ik_keys.pop((bone[-1], F(t)), None)
        self._end = max(self._end, t)

    def _set_bone(self, pb, head_world, R_world, t):
        """pose a bone so its head sits at head_world with world rotation R_world (3x3, bone Y = direction); key it"""
        M = self.arm.matrix_world
        Ra = M.to_3x3().normalized().inverted() @ R_world
        Ma = Ra.to_4x4(); Ma.translation = M.inverted() @ head_world
        pb.matrix = Ma; bpy.context.view_layer.update()
        pb.keyframe_insert('rotation_euler', frame=F(t))

    @staticmethod
    def _frame(dirn, up_hint=Vector((0, 0, 1))):
        y = dirn.normalized(); x = y.cross(up_hint)
        if x.length < 1e-4: x = y.cross(Vector((0, 1, 0)))
        x.normalize(); z = x.cross(y)
        return Matrix((x, y, z)).transposed()

    def _two_bone(self, A, B, target, pole, t, La, Lb, straight_at=0.99, roll_ref=None):
        """2-bone IK on pose bones A (upper) and B (lower) toward a world target; pole = world direction the joint
        bends toward. At >= straight_at of full reach the chain is EXACTLY straight. roll_ref: a world direction the
        bones' x keeps to (the legs: the body's right, as at rest), so the hinge never turns a bone over on its length."""
        self.sc.frame_set(F(t))
        A.rotation_euler = (0, 0, 0); B.rotation_euler = (0, 0, 0); bpy.context.view_layer.update()
        M = self.arm.matrix_world
        head = M @ A.head; tgt = Vector(target)
        d = tgt - head; D = d.length; reach = La + Lb
        if D >= reach * straight_at: tgt = head + d.normalized() * reach * 0.999; D = reach * 0.999; ang = 0.0; clamped = D < d.length - 1e-4
        else:
            cosA = (La * La + D * D - Lb * Lb) / (2 * La * D); ang = math.acos(max(-1, min(1, cosA))); clamped = False
        n = d.cross(pole)
        f_ = F(t); last = self._ik_last.get(A.name)
        near = last is not None and abs(f_ - last[0]) <= 2
        if n.length < 0.15 * d.length * pole.length and near:   # the bend plane is degenerate (target in line with the pole):
            n = last[1].copy()                                   # keep last frame's, never let the elbow flip sides
        if n.length < 1e-6: n = Vector((1, 0, 0))
        n.normalize()
        if near and n.dot(last[1]) < 0 and d.cross(pole).length < 0.35 * d.length * pole.length:
            n = -n                                               # a sign flip near the degenerate pose: hold the side
        upper = Matrix.Rotation(ang, 4, n) @ d.normalized()
        joint = head + upper * La; lower = (tgt - joint).normalized()
        # THE ELBOW IS A HINGE: both bones take the bend plane's normal as their x, so the forearm only ever turns ABOUT
        # the elbow and never spins about its own length (measured 2026-11-13: the forearm rolled ~300 deg as he let go
        # of the lever, the mitten spinning, because each bone took its roll from world up on its own)
        xh = upper.cross(Vector((0, 0, 1)))
        sgn = last[2] if near and len(last) > 2 else (1.0 if xh.length < 1e-4 or n.dot(xh) >= 0 else -1.0)
        if roll_ref is not None: sgn = 1.0 if n.dot(roll_ref) >= 0 else -1.0
        x = n * sgn
        RA = Matrix((x, upper.normalized(), x.cross(upper.normalized()))).transposed()
        RB = Matrix((x, lower, x.cross(lower))).transposed()
        self._ik_last[A.name] = (f_, n.copy(), sgn)
        self._set_bone(A, head, RA, t); self._set_bone(B, joint, RB, t)
        return clamped

    def _frame_cont(self, key, dirn, f_):
        """_frame with a CONTINUOUS roll (caaleb 2026-11-13, "why does data tweak out"): _frame takes the roll from
        world up, which is undefined for an arm that hangs or reaches straight up, so a lever pull down to his side
        spun the forearm up to 50 deg in one frame. Near vertical, the roll follows the previous frame's instead."""
        y = dirn.normalized(); xh = y.cross(Vector((0, 0, 1)))
        prev = self._ik_last.get('roll ' + key)
        if prev is not None and abs(f_ - prev[0]) <= 2:
            xc = prev[1] - y * prev[1].dot(y)
            if xc.length > 1e-4:
                xc.normalize()
                w = min(1.0, max(0.0, (xh.length - 0.35) / 0.4))          # 0 when within ~20 deg of vertical
                xh = xh.normalized() if xh.length > 1e-4 else xc
                if xh.dot(xc) < 0 and w < 1.0: xh = -xh
                x = (xc * (1 - w) + xh * w)
                x = x.normalized() if x.length > 1e-4 else xc
            else:
                x = xh.normalized() if xh.length > 1e-4 else y.cross(Vector((0, 1, 0))).normalized()
        else:
            x = xh.normalized() if xh.length > 1e-4 else y.cross(Vector((0, 1, 0))).normalized()
        self._ik_last['roll ' + key] = (f_, x.copy())
        z = x.cross(y)
        return Matrix((x, y, z)).transposed()

    # THE PALM IS ON THE JOB, NOT THE WRIST (2026-11-19, card rewards judge, eight rounds running: "his hand rests on
    # his chest while the shovel sits in the heap by itself", "his hands sit above the pump's T-handle", "his hand is
    # not on the crank"). The IK put the WRIST on the grip, so the mitten stood 4-5 cm past it, beside the handle, and
    # every check passed because every check measured the wrist. With PALM on (the harness turns it on for every story
    # store/variety.py binds), each solve is done twice: the second aims the wrist so the middle of the mitten lands on
    # the point. The remembered target (_ik_keys, the REACH check, _resolve_hands) is the wrist's, so all agree.
    PALM = False
    PALM_AT = 0.45           # share of the hand bone from the wrist: the middle of the mitten's palm

    def _arm_ik(self, s, target, t, elbow_out=0.5):
        A, Fo = self.pb[f'arm.{s}'], self.pb[f'fore.{s}']
        fw = self.forward(); side = Vector((-1 if s == 'L' else 1, 0, 0)); side = (self.arm.matrix_world.to_3x3() @ side).normalized()
        pole = (fw + side * elbow_out)
        if pole.length < 1e-4: pole = fw
        over = self._two_bone(A, Fo, target, -pole, t, self.U, self.Fo)
        if self.PALM and not getattr(self, '_resolving', False):       # (a re-solve gets the wrist target it remembered)
            Hb = self.pb[f'hand.{s}']; Hb.rotation_euler = (0, 0, 0); bpy.context.view_layer.update(); M = self.arm.matrix_world
            off = (M @ Hb.head).lerp(M @ Hb.tail, self.PALM_AT) - (M @ Fo.tail)
            target = Vector(target) - off
            over = self._two_bone(A, Fo, target, -pole, t, self.U, self.Fo)
        if over: print(f'hold: {s} hand out of reach, clamped')
        self._k(f'hand.{s}', t, rot=(0, 0, 0))
        if not getattr(self, '_resolving', False):     # remembered, so finish() can put the hand back on it (see _resolve_hands)
            M = self.arm.matrix_world
            self._ik_keys[(s, F(t))] = (Vector(target), elbow_out, ((M @ Fo.tail) - Vector(target)).length)

    def _leg_ik(self, s, target, t, pitch=0.0):
        """pitch: degrees, toe UP positive, about the body's right axis (heel strike / toe-off roll)"""
        L, Sh = self.pb[f'leg.{s}'], self.pb[f'shin.{s}']
        knee_dir = self.forward()                               # the knee bends FORWARD: _two_bone bends toward `pole` (the arm passes -pole so the ELBOW goes back; the leg had copied that and walked on bird knees, measured knee_fwd < 0 every frame)
        # roll_ref: the leg keeps its rest roll (x to his right). It was solved turned over, 180 deg about its own length
        # (rotation y 174..180 on every frame): a round thigh hid it, but the coat that rides the legs (coat_weights) spun
        # round the thigh with it, its outside wall folded in onto the leg
        over = self._two_bone(L, Sh, target, knee_dir, t, self.LEG[0] * SCALE, self.LEG[1] * SCALE, straight_at=0.995,
                              roll_ref=self.arm.matrix_world.to_3x3().normalized() @ self._rest[f'leg.{s}'].to_3x3().col[0])
        # the foot stays LEVEL in the world whatever the shin does (else the shoe pivots about the ankle: a slide)
        fb = self.pb[f'foot.{s}']; M = self.arm.matrix_world
        R0 = M.to_3x3().normalized() @ self._rest[f'foot.{s}'].to_3x3()
        if pitch:
            yaw = self.arm.rotation_euler.z; right = Vector((math.cos(yaw), math.sin(yaw), 0))
            R0 = Matrix.Rotation(math.radians(-pitch), 3, right) @ R0
        self._set_bone(fb, M @ Sh.tail, R0, t)
        return over

    # the shoe, in metres from the ankle: heel contact behind, ball of the foot ahead, both on the sole
    HEEL = (-0.033, -0.052); BALL = (0.090, -0.052)   # the ends of the flat sole: the shoe is rigid, so it rolls on its edges

    def _foot_ankle(self, ground_pt_ankle, fw, pitch):
        """ankle position for a foot rolled `pitch` degrees about its heel (toe up, pitch>0) or its ball (heel up,
        pitch<0), given where the ankle would sit if the foot were flat. Returns the rolled ankle."""
        if abs(pitch) < 1e-6: return ground_pt_ankle
        piv = self.HEEL if pitch > 0 else self.BALL
        P = ground_pt_ankle + fw * piv[0] + Vector((0, 0, piv[1]))
        axis = Vector((fw.y, -fw.x, 0)).normalized()           # right of travel: +angle about it lifts the toe
        R = Matrix.Rotation(math.radians(pitch), 3, axis)
        return P + R @ (ground_pt_ankle - P)

    def hold(self, pL, pR, t0, t1=None, elbow_out=0.6):
        self._arm_ik('L', Vector(pL), t0, elbow_out); self._arm_ik('R', Vector(pR), t0, elbow_out)
        if t1 is not None:
            self._arm_ik('L', Vector(pL), t1, elbow_out); self._arm_ik('R', Vector(pR), t1, elbow_out)

    def reach(self, side, fn, t0, t1, lead=0.4, back=0.45, elbow_out=0.45, after=0.0):
        """ONE HAND DOES A JOB, and only then: the arm hangs relaxed (FK, RELAXED: the hand clear of the coat), swings to
        the job over `lead`, is ON the moving point fn(t) every frame of t0..t1, and falls back relaxed over `back`
        (back=None: it stays where the job left it). (An IK 'hang' point kept the mitten 3 cm inside his coat on every
        idle frame: the clipping check found it.) Shared by every story; the stories' own copies delegate here. Its IK
        frames are re-solved in finish() if a body act keyed after it moves the shoulder (_resolve_hands)."""
        bones = (f"arm.{side}", f"fore.{side}", f"hand.{side}")
        if t0 > 0.05:            # FLUID: a swing gets the time it needs (hand speed at most REACH_SPEED), never a snap
            self.sc.frame_set(F(max(0.0, t0 - lead)))
            d = ((self.arm.matrix_world @ self.pb[f'fore.{side}'].tail) - Vector(fn(t0))).length
            lead = min(max(lead, d / self.REACH_SPEED), max(lead, t0))
            if after and t0 - lead < after < t0: lead = max(0.25, t0 - after)      # he has only just arrived: the swing starts once he stands (director.enter/go)
        # a hand already ON a job at the start (an IK key: the last frame of an earlier reach) leaves from that solve; an
        # FK copy of it there drops out of _resolve_hands, so the body's later lean moved it off the path (helium shot 5)
        on_job = (side, F(max(0.0, t0 - lead))) in self._ik_keys
        for b in bones:
            if not self._has_keys(self.arm, f'pose.bones["{b}"].rotation_euler'): self._k(b, 0.0, rot=self.RELAXED[b])
            if not on_job:
                self._k(b, max(0.0, t0 - lead), rot=self._pose_now(b, max(0.0, t0 - lead)) if t0 - lead > 0.05 else self.RELAXED[b])
        if t0 - lead > 0.05: self._hand_path(side, max(0.0, t0 - lead), t0, Vector(fn(t0)), elbow_out, ik_end=True)
        for f in range(F(t0), F(t1) + 1):
            t = (f - 1) / FPS; self.sc.frame_set(f); self._arm_ik(side, Vector(fn(t)), t, elbow_out)
        if back is not None:
            for b in bones: self._k(b, t1 + back, rot=self.RELAXED[b])
            self._hand_path(side, t1, t1 + back, None, elbow_out)

    # THE HAND TRAVELS, NOT THE JOINTS (caaleb 2026-11-14: "sometimes his arms and body like don't follow the rules and
    # his arms will bend goofy"). Seen in the posted saffron short at 1.7-3.3 s: on the way to the money stack his arm
    # swung out wide to the side like a wing, stiff and nearly straight, then swept down. reach() used to go from the
    # hanging FK pose to the grip by slerping JOINT angles, so the hand drew a wide arc and the elbow took in-between
    # angles no arm takes. A person moves the HAND: on a near-straight eased line (a slight lift) from where it is to
    # where it is going, the elbow following. So every frame between is an IK solve on that line; only the first and
    # last PATH_BLEND of it blend with the hanging pose, so leaving and arriving at the hang never pops.
    PATH_ARC = 0.015        # m the hand lifts at the middle of its travel
    PATH_CLEAR = 0.1        # m the hand's travel keeps off his shoulder
    PATH_BLEND = 0.3        # share of the path at each FK end that eases between the FK pose and the IK solve

    def _shoulder_w(self, side):
        bpy.context.view_layer.update(); return self.arm.matrix_world @ self.pb[f'arm.{side}'].head

    def _wrist(self, side, f):
        self.sc.frame_set(f); bpy.context.view_layer.update()
        return self.arm.matrix_world @ self.pb[f'fore.{side}'].tail

    def _hand_path(self, side, ta, tb, p1=None, elbow_out=0.45, ik_end=False):
        """IK every frame strictly between ta and tb, the wrist on an eased line from where it is at ta to p1 (None:
        to where the keys put it at tb, e.g. the relaxed hang). The end that is an FK pose (not an IK key) blends.
        ik_end: tb is where a job starts (reach() solves the path first, then the job on from it)."""
        fa, fb = F(ta), F(tb)
        if fb - fa < 2: return
        p0 = self._wrist(side, fa); s0 = self._shoulder_w(side)
        if p1 is None: p1 = self._wrist(side, fb)
        self.sc.frame_set(fb); s1 = self._shoulder_w(side)
        # the line is drawn IN HIS FRAME (off the shoulder), so a hand coming down as he lands from a jump comes down
        # with him: drawn in the world it stayed up where the jump left it, out of reach (helium shot 3, 4 cm short)
        r0, r1 = p0 - s0, p1 - s1
        fk_a = (side, fa) not in self._ik_keys
        fk_b = (side, fb) not in self._ik_keys and not ik_end
        poses = {}
        for b in (f'arm.{side}', f'fore.{side}'):
            poses[b] = (self._euler_at(b, fa).to_quaternion(), self._euler_at(b, fb).to_quaternion())
        self._approaches.append((side, fa, fb))
        # ONE CHAIN OF SOLVES, in time order: each frame's elbow carries on from the frame before (_two_bone keeps the
        # last bend plane near a degenerate pose). Solved as separate runs, a path met the job it came from, or the job
        # it went to, with the elbow on the other side: the same wrist, a different arm, and the smoothing pass turned
        # that flip into a 65-75 deg/frame swing off the line (helium shot 5, the open hand after the tie). So a path
        # leaving a job starts from that job's last solve, and reach() solves its path BEFORE the job (ik_end).
        if not fk_a: self.sc.frame_set(fa); self._arm_ik(side, p0, (fa - 1) / FPS, elbow_out)
        for f in range(fa + 1, fb):
            u = (f - fa) / (fb - fa); e = ease(u); t = (f - 1) / FPS
            self.sc.frame_set(f)
            sh = self._shoulder_w(side)                                # a line from overhead down to the hang runs through
            r = r0.lerp(r1, e) + Vector((0, 0, self.PATH_ARC * math.sin(math.pi * u)))
            tgt = sh + r                                               # his own shoulder: the arm folds flat there and the
            if r.length < self.PATH_CLEAR:                             # elbow spins (29 deg/frame, helium shot 3's landing).
                out = r if r.length > 1e-4 else Vector((0, 0, 0))      # The hand goes round it, PATH_CLEAR off, out in front.
                out = out + self.forward() * 0.5 * self.PATH_CLEAR
                tgt = sh + out.normalized() * self.PATH_CLEAR
            self._arm_ik(side, tgt, t, elbow_out)   # kept as an IK key: finish() re-solves it on
            w = 1.0                                  # the final body (a later take or lean must not carry it off its line)
            if fk_a and u < self.PATH_BLEND: w = ease(u / self.PATH_BLEND)
            if fk_b and u > 1 - self.PATH_BLEND: w = min(w, ease((1 - u) / self.PATH_BLEND))
            if w < 1.0:
                self._ik_keys.pop((side, f), None)   # a blend with the hang is not ON the line: nothing to re-solve
                for b, (qa, qb) in poses.items():
                    pb = self.pb[b]; q_ik = pb.rotation_euler.to_quaternion()
                    q_fk = qa if u < 0.5 else qb
                    if q_fk.dot(q_ik) < 0: q_fk = -q_fk
                    pb.rotation_euler = q_fk.slerp(q_ik, w).to_euler('XYZ', pb.rotation_euler)
                    pb.keyframe_insert('rotation_euler', frame=f)

    def _euler_at(self, bone, f):
        self.sc.frame_set(f); return self.pb[bone].rotation_euler.copy()

    REACH_SPEED = 1.0     # m/s the hand averages on a swing to its job (eased, so it peaks near twice that)
    RELAXED = {'arm.L': (-4, 0, 5), 'arm.R': (-4, 0, -5), 'fore.L': (-22, 0, 0), 'fore.R': (-22, 0, 0), 'hand.L': (0, 0, 0), 'hand.R': (0, 0, 0)}

    def _pose_now(self, bone, t):
        self.sc.frame_set(F(t)); return tuple(math.degrees(v) for v in self.pb[bone].rotation_euler)

    def release(self, t, dur=0.45):
        """let go: the arms hold where they are at t, then fall to a RELAXED hang (elbows soft, never dead straight)
        over `dur`, the hand coming down on a line (_hand_path), instead of snapping to the rest pose in three frames"""
        bones = list(self.RELAXED)
        now = {b: self._pose_now(b, t) for b in bones}
        for b in bones: self._k(b, t, rot=now[b])
        for b in bones: self._k(b, t + dur, rot=self.RELAXED[b])
        for side in "LR": self._hand_path(side, t, t + dur, None)      # the hand comes down on a line, not a wing

    def idle(self, t0, t1, seed=3):
        """standing life: breath in the chest, a slow weight shift in the hips, a little sway in the relaxed arms"""
        import random
        rnd = random.Random(seed); ph = rnd.random() * 6.28
        for f in range(F(t0), F(t1) + 1, 3):
            t = (f - 1) / FPS; u = t - t0; w = min(1.0, u / 0.4)
            br = math.sin(2 * math.pi * u / 3.0 + ph)
            self._k('chest', t, rot=(-1.4 * br * w, 0, 0)); self._k('spine', t, rot=(0.6 * br * w, 0, 1.2 * math.sin(2 * math.pi * u / 4.6 + ph) * w))
            self._k('neck', t, rot=(0.8 * br * w, 0, 0))

    # ---------------------------------------------------------------- head and face
    # HOW FAR HE LOOKS UP AND DOWN (2026-11-14: "looks down at the flower" was a 13 deg nod, max_pitch 22 x 0.6, that no
    # phone viewer could read). Up to SOFT_PITCH a look is still 0.6 of the angle in the head (the eyes take the rest);
    # past it the tilt grows 1:1 to TILT_DOWN (TILT_UP looking up). The head takes up to HEAD_TILT of that and the NECK
    # bends the rest, so a big look-down is the whole head going down off the neck, not a skull rolling on a stiff post.
    # store/anatomy.py holds the head+neck bend under HEAD_BEND_MAX; twitch holds its speed.
    SOFT_PITCH, TILT_DOWN, TILT_UP, HEAD_TILT = 22.0, 38.0, 25.0, 22.0
    EYE_YAW, EYE_PITCH = 25.0, 22.0      # the pupils stay on the front of the eye, inside the glasses (saffron shot 4 looks down with gaze -22)

    @classmethod
    def _tilt(cls, pitch):
        """degrees of head+neck tilt for a target `pitch` degrees above (+) or below (-) the eye line"""
        a = abs(pitch); s = 1.0 if pitch >= 0 else -1.0
        tilt = 0.6 * a if a <= cls.SOFT_PITCH else 0.6 * cls.SOFT_PITCH + (a - cls.SOFT_PITCH)
        return s * min(tilt, cls.TILT_UP if s > 0 else cls.TILT_DOWN)

    def look_at(self, target, t, max_yaw=40, max_pitch=60, blend=0.3, eyes=True):
        """he turns his head to `target` by t. The neck bends for a big look up or down (_tilt), and with eyes=True (the
        default) the pupils take whatever the head does not, so "he looks at X" is his eyes ON X, not a head pointed
        near it. eyes=False leaves the pupils where they are (a shot keying gaze() itself)."""
        if STEADY and not self._directing:      # ASKED: finish() casts the looks he makes (look_plan), at a person's pace
            self.look_asked.append((Vector(target), t, max_yaw, max_pitch, blend, eyes, len(self._gaze_calls)))
            self._end = max(self._end, t)
            return
        hb = self.pb['head']
        if not self._has_keys(self.arm, 'pose.bones["head"].rotation_euler'):      # the first look: hold the rest pose until it starts
            self.sc.frame_set(F(max(0.0, t - blend))); hb.rotation_euler = (0, 0, 0); hb.keyframe_insert('rotation_euler', frame=F(max(0.0, t - blend)))
        elif STEADY and F(t - blend) > 1:      # every look HOLDS the last one until it starts. Keyed only where it arrived,
            fh = F(t - blend)                 # the head drifted from each look to the next the whole time between them
            self.sc.frame_set(fh); hb.keyframe_insert('rotation_euler', frame=fh)   # (lightning: never still, 30-60 deg/s)
        self.sc.frame_set(F(t)); M = self.arm.matrix_world; head = M @ hb.head
        d = Vector(target) - head - Vector((0, 0, 0.12))
        # in the ARMATURE's own frame (rest face is -Y): the body's yaw is already in M, so it must not be added again.
        # (it was: every look_at after a turn twisted the head by the body's yaw, so at 180 he faced away with his head screwed round)
        dl = M.to_3x3().normalized().inverted() @ d
        yaw = math.degrees(math.atan2(dl.y, dl.x) + math.pi / 2)
        want_yaw = (yaw + 180) % 360 - 180; yaw = max(-max_yaw, min(max_yaw, want_yaw))
        want_pitch = math.degrees(math.atan2(dl.z, Vector((dl.x, dl.y, 0)).length)); pitch = max(-max_pitch, min(max_pitch, want_pitch))
        tilt = self._tilt(pitch)
        head_tilt = max(-self.HEAD_TILT, min(self.HEAD_TILT, tilt)); neck_tilt = tilt - head_tilt
        # the neck's share is LAYERED onto whatever else keys the neck (idle, alive, perform) in finish(), so a breath
        # keyed later never wipes the look out and a look never pops a frame out of a breath
        self._neck_looks.append((t, blend, -neck_tilt))           # neck x + pitches forward (down): a look down is +
        # bone Y is up; yaw about the armature's Z, pitch tilts the top of the head toward the target
        Rl = Matrix.Rotation(math.radians(yaw), 3, 'Z') @ Matrix.Rotation(math.radians(-head_tilt), 3, 'X') @ self._rest['head'].to_3x3()
        self._set_bone(hb, head, M.to_3x3().normalized() @ Rl, t)
        self._turns.append((t, blend, yaw, tilt))
        if eyes:     # the eyes take the rest of the way, each pupil aimed from where IT is once the body is final
            self._eye_looks.append((t, blend * 0.6, Vector(target), len(self._gaze_calls) if self._look_k is None else self._look_k))
            self._end = max(self._end, t)

    def _has_keys(self, obj, data_path):
        ad = obj.animation_data
        if not ad or not ad.action: return False
        return any(fc.data_path == data_path for fc in _fcurves(ad.action))

    def _key_val(self, obj, path, t, value, index=-1):
        if index >= 0: getattr(obj, path)[index] = value
        else: setattr(obj, path, value)
        obj.keyframe_insert(path, frame=F(t), index=index)

    OH_MAX = 0.0    # caaleb 11-04 and 11-12 ("data's mouth looked weird"): never an open 'o' / mouth hole, in ANY shot.
                    # Shock is the brows, the eyes and the body. Held here, where every expression is keyed, so no shot can ask for one.

    def _brow_shapes(self):
        """Two shape keys on each brow (caaleb 2026-11-13: "we need to do a lot of work on how he express"): a brow that
        only slides up and down cannot act. 'worry' lifts the INNER end (sad, pleading, worried), 'mad' drops it
        (determined, angry, focused). The outer end stays put, so it is a tilt, and the brow stays on the head."""
        self.sc.frame_set(1); bpy.context.view_layer.update()
        for b in self.brows:
            if b.type != 'CURVE' or b.data.shape_keys: continue
            M = b.matrix_world; Mi = M.inverted().to_3x3()
            pts = [p for sp in b.data.splines for p in sp.points]
            wx = [(M @ Vector(p.co[:3])).x for p in pts]
            head_x = (self.arm.matrix_world @ self.pb['head'].head).x
            inner = min(range(len(pts)), key=lambda i: abs(wx[i] - head_x))
            outer = max(range(len(pts)), key=lambda i: abs(wx[i] - head_x))
            span = abs(wx[outer] - wx[inner]) or 1.0
            up = (Mi @ Vector((0, 0, 1)))
            b.shape_key_add(name='Basis')
            for name, sgn in (('worry', 1.0), ('mad', -1.0)):
                k = b.shape_key_add(name=name)
                for i, p in enumerate(pts):
                    w = max(0.0, 1.0 - abs(wx[i] - wx[inner]) / span) ** 1.3
                    k.data[i].co = Vector(p.co[:3]) + up * (sgn * 0.42 * span * w)
                k.slider_min, k.slider_max = 0.0, 1.0

    def _brow_key(self, name):
        sk = self.brows[0].data.shape_keys
        return sk.key_blocks[name].value if sk and name in sk.key_blocks else 0.0

    COCK_B = 0.22    # brow units a COCKED brow rises above the other (cock=1). 0.45 lifted it clear of the skull: the judge saw a brow
                     # "floating above the head" on every wry ending of the card rewards short (2026-11-18, round 2)
    COCK_MAD = 0.6   # ... and the other one drops at its inner end that much: one up, one down is the skeptic's look

    def _brow_side_val(self, b, brow, cock, mad):
        """(height, mad) of this brow for a face: cock > 0 raises his RIGHT brow (+x), cock < 0 his left"""
        up = max(0.0, cock) if self.BROW_SIDE.get(b.name) == 'R' else max(0.0, -cock)
        low = abs(cock) - up                              # the brow that is NOT cocked
        return brow + self.COCK_B * up, min(1.0, mad + self.COCK_MAD * low)

    def _face(self, t, smile=0.0, open=0.0, oh=0.0, brow=0.0, lid=0.0, frown=0.0, worry=0.0, mad=0.0, squint=0.0, grin=0.0,
              cock=0.0, side=0.0):
        """cock: ONE brow up (+ his right, - his left); side: the mouth pulled to one side (+ his right, - his left)"""
        oh = min(oh, self.OH_MAX)
        kb = self.lips.data.shape_keys.key_blocks
        for name, v in (('smile', smile), ('open', open), ('oh', oh), ('frown', frown), ('grin', grin),
                        ('side_R', max(0.0, side)), ('side_L', max(0.0, -side))):
            kb[name].value = v; kb[name].keyframe_insert('value', frame=F(t))
        sc = Vector((0.13, 0.004, 0.055)) * max(open * 0.9, grin)
        self.cavity.scale = tuple(max(0.001, v) for v in sc); self.cavity.keyframe_insert('scale', frame=F(t))
        for b in self.brows:                                   # the brow rides UP the head surface, so it goes back as it rises
            bs, _ = self._brow_side_val(b, brow, cock, mad)
            b.location.z = 0.305 + bs * 0.5; b.location.y = bs * 0.45; b.keyframe_insert('location', frame=F(t))
        for s in 'LR':
            self.EYE[s + 'up'].rotation_euler.x = math.radians(-100 + 100 * lid); self.EYE[s + 'up'].keyframe_insert('rotation_euler', frame=F(t), index=0)
            self.EYE[s + 'lo'].rotation_euler.x = math.radians(100 - 100 * min(0.95, lid * 0.6 + squint * 0.8)); self.EYE[s + 'lo'].keyframe_insert('rotation_euler', frame=F(t), index=0)
        for b in self.brows:
            sk = b.data.shape_keys
            if not sk: continue
            _, md = self._brow_side_val(b, brow, cock, mad)
            for name, v in (('worry', worry), ('mad', md)):
                sk.key_blocks[name].value = v; sk.key_blocks[name].keyframe_insert('value', frame=F(t))
        self._squint = squint
        self._end = max(self._end, t)

    def expression(self, name, t0, t1=None, blend=0.22, cross='other'):
        e = self.EXPRESSIONS[name]
        if STEADY and not self._directing:      # ASKED, not shown yet: finish() casts the faces he shows (face_plan)
            self.face_asked.append((name, t0 - blend, t0, t1, blend))
            self._end = max(self._end, t0 if t1 is None else t1)
            return
        self.face_log.append((name, t0 - blend, t0, t1, blend))
        if t0 - blend <= 1.0 / FPS:          # a shot that OPENS on a face starts in it (it popped in over frame 1-2)
            self._face(0.0, **e)
        self.sc.frame_set(F(max(0, t0 - blend)))
        cur = self._face_state()
        # a new face OWNS its window. 2026-11-14 saffron shot 4: a worried face whose release keyed the resting face
        # 0.15 s AFTER the alarm began, so the alarm was overwritten and he ended the shot on a contented smile (judge:
        # "the opposite emotion"), whatever order the calls were made in. Clear any older face keys inside the window.
        self._clear_face(t0 - blend, t1 if t1 is not None else t0)
        self._face(t0 - blend, **cur); self._face(t0, **e)
        if t1 is not None:
            self._face(t1, **e)
        self._rekey_releases()

    def _release_face(self, i):
        """the face an expression lets go INTO: whichever other expression holds the moment it ends (the latest call,
        like every other ownership here), else neutral. 2026-11-14, the face lint on the banana hook: 'happy' and a
        'surprised' flash both released to the resting face in the middle of an open-ended 'alarmed', so the alarm
        smiled for 0.7 s twice (rest is itself a small smile). A face only goes back to rest when nothing else holds."""
        r = self.face_log[i][3] + self.face_log[i][4]
        best = None
        for j, (nm, ta, t0, t1, bl) in enumerate(self.face_log):
            if j != i and ta < r <= (math.inf if t1 is None else t1):
                best = j
        if best is None: return self.EXPRESSIONS['neutral']
        if best > i and r < self.face_log[best][2]: return None      # inside a later face's blend in: its own keys rule there
        return self.EXPRESSIONS[self.face_log[best][0]]

    def _held_at(self, i, r):
        """the face another expression HOLDS (past its blend in) at r, the latest call winning; None if none does"""
        best = None
        for j, (nm, ta, t0, t1, bl) in enumerate(self.face_log):
            if j != i and t0 <= r <= (math.inf if t1 is None else t1):
                best = j
        return None if best is None else self.EXPRESSIONS[self.face_log[best][0]]

    def _rekey_releases(self):
        """every expression's release AND blend-in start, keyed again now that the log may hold a face that covers
        them. The blend-in start is keyed with the face as it was when that call was made; a face declared LATER that
        holds that moment (banana shot 1: 'surprised' at 2.8 s keyed the resting face, then an open-ended 'alarmed'
        from 2.1 s was declared) must own it, or the face slides back to a smile between the two."""
        for i, (nm, ta, t0, t1, bl) in enumerate(self.face_log):
            if ta > 1.0 / FPS:
                e = self._held_at(i, ta)
                if e is not None: self._face(ta, **e)
            if t1 is not None:
                e = self._release_face(i)
                if e is not None: self._face(t1 + bl, **e)

    def _face_owners(self):
        """every animated thing that makes up the face: (id with animation_data, data_path prefix or None for all)"""
        out = [(self.lips.data.shape_keys, None), (self.cavity, 'scale')]
        for br in self.brows:
            out.append((br, 'location'))
            if br.data.shape_keys: out.append((br.data.shape_keys, None))
        for s_ in 'LR':
            out += [(self.EYE[s_ + 'up'], 'rotation_euler'), (self.EYE[s_ + 'lo'], 'rotation_euler')]
        return out

    def _clear_face(self, ta, tb):
        """remove face keys strictly between ta and tb (seconds): a later face never inherits an older face's release"""
        fa, fb = F(ta), F(tb)
        if fb - fa < 2: return
        for owner, prefix in self._face_owners():
            ad = getattr(owner, 'animation_data', None)
            if not ad or not ad.action: continue
            for fc in _fcurves(ad.action):
                if prefix and not fc.data_path.startswith(prefix): continue
                for i in sorted((i for i, k in enumerate(fc.keyframe_points) if fa < k.co.x < fb), reverse=True):
                    fc.keyframe_points.remove(fc.keyframe_points[i], fast=True)
                fc.update()

    def _face_state(self):
        kb = self.lips.data.shape_keys.key_blocks
        lid = (math.degrees(self.EYE['Lup'].rotation_euler.x) + 100) / 100
        lo = (100 - math.degrees(self.EYE['Llo'].rotation_euler.x)) / 100      # = lid*0.6 + squint*0.8
        bh = {self.BROW_SIDE.get(b.name, 'L'): (b.location.z - 0.305) * 2 for b in self.brows}
        mads = [b.data.shape_keys.key_blocks['mad'].value for b in self.brows if b.data.shape_keys and 'mad' in b.data.shape_keys.key_blocks]
        return dict(smile=kb['smile'].value, open=kb['open'].value, oh=kb['oh'].value, frown=kb['frown'].value, grin=kb['grin'].value,
                    brow=min(bh.values()), cock=(bh.get('R', 0.0) - bh.get('L', 0.0)) / self.COCK_B, side=kb['side_R'].value - kb['side_L'].value,
                    lid=lid, worry=self._brow_key('worry'), mad=min(mads) if mads else 0.0, squint=max(0.0, (lo - lid * 0.6) / 0.8))

    def say(self, keys, key='open'):
        for t, v in keys: self._face(t, **{key: v})

    def blink(self, t, dur=0.2):
        self._blinks.append(t)
        if STEADY and not self._directing:      # keyed in finish(), on the faces he really shows: a blink keyed now
            self._blink_calls.append((t, dur))  # would read (and put back) lids of a face that is not cast yet
            self._end = max(self._end, t + dur)
            return
        for s in 'LR':
            up, lo = self.EYE[s + 'up'], self.EYE[s + 'lo']
            self.sc.frame_set(F(t - dur / 2)); u0, l0 = up.rotation_euler.x, lo.rotation_euler.x         # the lids as they were
            for tt, (uu, ll) in ((t - dur / 2, (u0, l0)), (t, (math.radians(25), math.radians(-10))), (t + dur / 2, (u0, l0))):   # the lids overlap at the centre: shut
                up.rotation_euler.x = uu; lo.rotation_euler.x = ll
                up.keyframe_insert('rotation_euler', frame=F(tt), index=0); lo.keyframe_insert('rotation_euler', frame=F(tt), index=0)
        self._end = max(self._end, t + dur)

    def _aim_eyes(self):
        """every look_at's pupils, solved per eye on the FINAL body (after the neck layer and the hand re-solve). The
        first version split the look's planned angles between head and eyes from a point 12 cm above the head bone: a
        close target was missed by 25 deg (each eye sees it from its own side) and a far one was made WORSE by the
        eyes (1 deg off with them still, 6 with them moving). Clamped to EYE_YAW / EYE_PITCH, so the pupils stay in
        the glasses."""
        for t, bl, tgt, k in sorted(self._eye_looks, key=lambda x: x[0]):
            if F(t) in self._gaze_calls[k:]: continue              # a shot keyed the pupils itself there, after this look
            self.sc.frame_set(F(t)); bpy.context.view_layer.update()
            for s in 'LR':
                g = self.EYE[s + 'gaze']
                P = g.matrix_world @ g.matrix_basis.inverted()           # its parent's frame, bone-parented or not
                v = (P.to_3x3().normalized().inverted() @ (tgt - g.matrix_world.translation)).normalized()
                # rotation_euler (-dz, 0, dx) takes the rest pupil (-Y) to (cos dz sin dx, -cos dz cos dx, sin dz)
                dz = max(-self.EYE_PITCH, min(self.EYE_PITCH, math.degrees(math.asin(max(-1.0, min(1.0, v.z))))))
                dx = max(-self.EYE_YAW, min(self.EYE_YAW, math.degrees(math.atan2(v.x, -v.y))))
                if not self._has_keys(g, 'rotation_euler'): g.keyframe_insert('rotation_euler', frame=F(max(0.0, t - bl)))
                g.rotation_euler = (math.radians(-dz), 0, math.radians(dx)); g.keyframe_insert('rotation_euler', frame=F(t))

    def gaze(self, t, dx, dz, blend=0.15):
        """the pupils turn dx degrees (positive = his right) and dz up, on their spheres"""
        self._gaze_calls.append(F(t))
        for s in 'LR':
            g = self.EYE[s + 'gaze']
            if not self._has_keys(g, 'rotation_euler'): g.keyframe_insert('rotation_euler', frame=F(max(0.0, t - blend)))   # hold the rest gaze until now
            g.rotation_euler = (math.radians(-dz), 0, math.radians(dx)); g.keyframe_insert('rotation_euler', frame=F(t))   # +X turns the -Y pupil DOWN, so up is -dz (it was +dz: 'look down' rolled his eyes up out of his glasses)
        self._end = max(self._end, t)

    def breathe(self, t0, t1, amp=1.5, period=3.2):
        f0, f1 = F(t0), F(t1)
        for f in range(f0, f1 + 1, 3):
            t = (f - 1) / FPS; a = amp * math.sin(2 * math.pi * (t - t0) / period)
            self._k('chest', t, rot=(-a * 0.6, 0, 0)); self._k('spine', t, rot=(a * 0.3, 0, 0))

    # ---------------------------------------------------------------- locomotion
    def turn_to(self, rot_deg, t0, t1, lift=0.022):
        """turn on the spot by STEPPING: each foot holds its spot, lifts, and is put down under the new facing (the
        farther foot first, the other overlapping it), the body easing round and dipping a little as it shifts"""
        p, y0 = self._obj_loc(t0); y1 = math.radians(rot_deg)
        while y1 - y0 > math.pi: y1 -= 2 * math.pi
        while y1 - y0 < -math.pi: y1 += 2 * math.pi
        z0 = p.z
        self.sc.frame_set(F(t0)); M = self.arm.matrix_world
        start = {s: M @ self.pb[f'shin.{s}'].tail for s in 'LR'}
        def under(yaw, s):
            c, sn = math.cos(yaw), math.sin(yaw); j = self.J[s]['an'] * SCALE
            return Vector((p.x + c * j.x - sn * j.y, p.y + sn * j.x + c * j.y, j.z))
        end = {s: under(y1, s) for s in 'LR'}
        first = max('LR', key=lambda s: (start[s] - end[s]).length)
        win = {first: (0.0, 0.6), ('R' if first == 'L' else 'L'): (0.4, 1.0)}
        legL = sum(self.LEG) * SCALE; hipz = self.J['L']['hip'].z * SCALE
        for f in range(F(t0), F(t1) + 1):
            t = (f - 1) / FPS; u = (t - t0) / max(1e-6, t1 - t0)
            yaw = y0 + (y1 - y0) * ease(u)
            feet = {}
            for s in 'LR':
                a, b = win[s]; v = min(1.0, max(0.0, (u - a) / (b - a)))
                pos = start[s].lerp(end[s], ease(v)); pos.z = start[s].z + (end[s].z - start[s].z) * v + lift * math.sin(math.pi * v)
                feet[s] = pos
            loc = Vector((p.x, p.y, z0 + (SOFT_Z - z0) * ease(u) - 0.006 * math.sin(math.pi * u)))
            c, sn = math.cos(yaw), math.sin(yaw)
            for s in 'LR':
                h = self.J[s]['hip'] * SCALE; hip = Vector((p.x + c * h.x - sn * h.y, p.y + sn * h.x + c * h.y, loc.z + hipz))
                horiz = (Vector((feet[s].x, feet[s].y, 0)) - Vector((hip.x, hip.y, 0))).length
                need = feet[s].z + math.sqrt(max(0.0, (LEG_USE * legL) ** 2 - horiz ** 2)) - hipz
                if need < loc.z: loc.z = need
            self.arm.location = loc; self.arm.rotation_euler.z = yaw
            self.arm.keyframe_insert('location', frame=f); self.arm.keyframe_insert('rotation_euler', frame=f)
            self._end = max(self._end, t)
            bpy.context.view_layer.update()
            for s in 'LR': self._leg_ik(s, feet[s], t)

    def _plant_feet_here(self, t, lift=(0.0, 0.0)):
        """both feet under the body at the current pose (standing)"""
        self.sc.frame_set(F(t)); M = self.arm.matrix_world
        for s, lf in (('L', lift[0]), ('R', lift[1])):
            an = M @ self.J[s]['an']; an.z = self.J[s]['an'].z * SCALE + lf
            self._leg_ik(s, an, t)

    def walk_to(self, target, t0, t1, step=None, bob=0.005, lift=0.015, lean=5.0, stance=0.6, ramp=0.35, pushing=False):
        """procedural walk for a short-legged character: SHORT QUICK steps (no lunge, no crouch), a 60% stance with
        heel strike and toe-off roll, the hip high at mid-stance, the pelvis turning with the leg and the shoulders
        held square against it (square when pushing), a lean into the travel, and an eased start and stop."""
        p0, yaw0 = self._obj_loc(t0)
        tgt = Vector((target[0], target[1], 0)); d = tgt - p0; dist = d.length
        if dist < 1e-4: return t1
        dirn = d.normalized(); yaw = math.atan2(dirn.x, -dirn.y)
        self._kobj(t0, loc=p0, rot=yaw0)
        legL = sum(self.LEG) * SCALE
        L = step if step else 0.75 * legL                   # metres per step: 0.62 leg length with a 3 cm lift read as a high-knee scurry; 0.75 with 1.5 cm is a walk
        T = t1 - t0; ra = min(ramp, T / 3)
        vmax = dist / (T - ra)                              # trapezoid speed: ramps of `ra` at both ends
        def s_of(t):
            u = t - t0
            if u <= 0: return 0.0
            if u < ra: return vmax * u * u / (2 * ra)
            if u < T - ra: return vmax * (ra / 2 + (u - ra))
            if u < T: w = T - u; return dist - vmax * w * w / (2 * ra)
            return dist
        right = Vector((math.cos(yaw), math.sin(yaw), 0)); hipz = self.J['L']['hip'].z * SCALE
        anz = self.J['L']['an'].z * SCALE
        self.walk_slide = []; self.walk_drop = 0.0
        # the gait starts at L's mid-stance with R passing it (feet side by side at rest) and ends in double support:
        # dist = (k + 0.5) steps, so the last foot lands as the body stops
        k = max(1, round(dist / L - 0.5)); L = dist / (k + 0.5)
        def planted(o, jj):
            return p0 + dirn * ((2 * jj - o) * L)
        for f in range(F(t0), F(t1) + 1):
            t = (f - 1) / FPS; sdist = s_of(t); ph = sdist / L + stance
            yaw_now = yaw0 + (yaw - yaw0) * ease((t - t0) / 0.2) if t - t0 < 0.2 else yaw
            loc = p0 + dirn * sdist
            moving = 0.0 if sdist >= dist - 1e-4 or sdist <= 1e-4 else min(1.0, (t - t0) / ra, max(0.0, (t1 - t) / ra))
            started = min(1.0, sdist / (0.25 * L))
            loc.z = -bob * moving * (1 - abs(math.sin(math.pi * (ph - (stance - 0.5)))))
            feet = {}; sway = 0.0
            for s, o in (('L', 0.0), ('R', 1.0)):
                php = ph + o; j = math.floor(php / 2); psi = php / 2 - j
                lat = right * self.J[s]['hip'].x * SCALE
                if psi < stance:
                    base = planted(o, j) + lat; fz = 0.0; u = psi / stance
                    # heel strike settles flat by 15% of stance; heel peels off from 70%
                    pitch = 12 * (1 - ease(u / 0.15)) if u < 0.15 else (-16 * ease((u - 0.7) / 0.3) if u > 0.7 else 0.0)
                    if psi < 0.5: sway += (1 if s == 'R' else -1)
                else:
                    u = (psi - stance) / (1 - stance); a, b = planted(o, j) + lat, planted(o, j + 1) + lat
                    travel = (b - a).length > 1e-3
                    base = a.lerp(b, ease(u)); fz = lift * started * math.sin(math.pi * u) * (1 if travel else 0)
                    pitch = (-16 * (1 - ease(u / 0.5)) + 12 * ease((u - 0.5) / 0.5)) if travel else 0.0
                pitch *= moving if moving > 0 else 0.0
                ankle = self._foot_ankle(Vector((base.x, base.y, anz + fz)), dirn, pitch)
                feet[s] = (ankle, psi < stance, base, pitch)
            # the hip drops only as much as a reaching leg truly needs (short steps: rarely)
            for s in 'LR':
                lat = right * self.J[s]['hip'].x * SCALE
                hip = loc + lat + Vector((0, 0, hipz)); ank = feet[s][0]
                horiz = (Vector((ank.x, ank.y, 0)) - Vector((hip.x, hip.y, 0))).length
                need = ank.z + math.sqrt(max(0.0, (LEG_USE * legL) ** 2 - horiz ** 2)) - hipz
                if need < loc.z: self.walk_drop = max(self.walk_drop, loc.z - need); loc.z = need
            cyc = math.cos(math.pi * ph)                    # +1 at the left heel strike: the left leg is forward
            self.arm.location = loc; self.arm.rotation_euler.z = yaw_now
            self.arm.keyframe_insert('location', frame=f); self.arm.keyframe_insert('rotation_euler', frame=f)
            # pelvis turns with the forward leg and rolls toward the swing side; spine and chest undo the turn so the
            # shoulders stay square (they hold the cart); the lean rises with the speed
            pel = 6.0 * cyc * moving; roll = 2.5 * math.sin(math.pi * ph) * moving
            lean_now = lean * moving
            self._k('root', t, rot=(0, pel, roll))
            sq = 1.0 if pushing else 0.7
            self._k('spine', t, rot=(lean_now * 0.6, -pel * 0.5 * sq, -roll * 0.6))
            self._k('chest', t, rot=(lean_now * 0.4, -pel * 0.5 * sq, -roll * 0.4))
            bpy.context.view_layer.update()
            for s in 'LR':
                ankle, st, base, pitch = feet[s]
                self._leg_ik(s, ankle, t, pitch)
                self.walk_slide.append((f, s, st, tuple(base)))
            # arms swing opposite the legs (a grip keys them afterwards when pushing); the head lags the bob
            a = 16 * cyc * moving
            self._k('arm.L', t, rot=(a, 0, 0)); self._k('arm.R', t, rot=(-a, 0, 0))   # +X swings an arm BACK: the arm opposite the forward leg leads
            self._k('fore.L', t, rot=(-14, 0, 0)); self._k('fore.R', t, rot=(-14, 0, 0))
            self._k('neck', t, rot=(-lean_now * 0.7 + 1.6 * moving * math.cos(2 * math.pi * (ph - (stance - 0.5))), 0, 0))
        self._end = max(self._end, t1)
        return t1

    def foot_slide(self):
        """max and mean planted-foot movement per frame in mm (stance frames only), from the last walk_to"""
        import collections
        last = {}; mv = []
        for f, s, stance, foot in self.walk_slide:
            if stance and s in last and last[s][0] == f - 1 and last[s][2]: mv.append((Vector(foot) - Vector(last[s][1])).length * 1000)
            last[s] = (f, foot, stance)
        return (round(max(mv), 2), round(sum(mv) / len(mv), 2)) if mv else (0, 0)

    # ---------------------------------------------------------------- acts
    def act(self, name, t0, dur=0.3, hold=0.5, side='R'):
        M = self.arm.matrix_world; fw = self.forward(); right = Vector((math.cos(self.arm.rotation_euler.z), math.sin(self.arm.rotation_euler.z), 0))
        sh = {s: M @ self.J[s]['sh'] for s in 'LR'}
        t1, t2 = t0 + dur, t0 + dur + hold; t3 = t2 + dur
        if name in ('shrug', 'whoa'):
            # caaleb 2026-11-12, of a shrug that held the hands up by the shoulders: "inverted ... a normal person
            # would ... their arms would be bent downwards at a 45-ish degree angle ... hands pointed outwards".
            # FK SOLVED to directions (tools/data3d/pose_dirs in the commit): upper arm down and a little out, forearm
            # out to the side, a little forward, 45 degrees BELOW horizontal; palms up for a shrug, open toward the
            # lens for a whoa. FK, not IK: IK Euler triples like (66, -103, -52) flail on the way back to the hang.
            for s, sg in (('L', -1), ('R', 1)):
                # 11-12 judge: the first shrug (forearms out sideways) read at phone size as "arms held straight out,
                # palms down, a T-pose spread". A shrug tucks the elbows and brings the forearms FORWARD and out.
                if name == 'shrug': arm = (-4, 0, -sg * 20); fore = (-18, 0, -sg * 48); hand = (-10, sg * -86, 0)   # palms up, inside anatomy's TWIST_MAX (-95 read 100+)
                else:               arm = (-16, 0, -sg * 18); fore = (-20, 0, -sg * 40); hand = (-15, sg * -20, -sg * 25)
                for bn in (f'arm.{s}', f'fore.{s}', f'hand.{s}'): self._k(bn, t0, rot=self._pose_now(bn, t0))   # from the pose he is IN
                self._k(f'arm.{s}', t1, rot=arm); self._k(f'fore.{s}', t1, rot=fore); self._k(f'hand.{s}', t1, rot=hand)
                self._k(f'arm.{s}', t2, rot=(arm[0] - 2, 0, arm[2] * 1.15)); self._k(f'fore.{s}', t2, rot=(fore[0] - 3, 0, fore[2] * 1.1)); self._k(f'hand.{s}', t2, rot=hand)
                for bn in (f'arm.{s}', f'fore.{s}', f'hand.{s}'): self._k(bn, t3, rot=self.RELAXED[bn])
                lift = -30 if name == 'shrug' else -6
                self._k(f'clav.{s}', t0, rot=(0, 0, 0)); self._k(f'clav.{s}', t1, rot=(0, 0, sg * lift)); self._k(f'clav.{s}', t2, rot=(0, 0, sg * lift)); self._k(f'clav.{s}', t3, rot=(0, 0, 0))
            self.expression('wry' if name == 'shrug' else 'surprised', t0, t2)
            if name == 'shrug':      # the head goes with it: tipped to one side and a little down
                self._k('neck', t0, rot=self._pose_now('neck', t0)); self._k('neck', t1, rot=(6, 9, 0)); self._k('neck', t2, rot=(6, 9, 0)); self._k('neck', t3, rot=(0, 0, 0))
        elif name == 'wave':
            s = side; sg = 1 if s == 'R' else -1
            # 11-12 judge: a wave at shoulder height "doesn't read". The hand goes up BESIDE THE HEAD, palm to the lens,
            # the elbow still bent, and it swings wide enough to see on a phone.
            up = sh[s] + right * sg * 0.15 + fw * 0.05 + Vector((0, 0, 0.25))
            self._arm_ik(s, sh[s] + right * sg * 0.04 + Vector((0, 0, -0.17)), t0, 0.3)
            self._arm_ik(s, up, t1, 1.2)
            n = max(2, int(hold / 0.3)); self._k(f'hand.{s}', t1, rot=(0, 0, 0))
            for i in range(n):
                tt = t1 + (i + 0.5) * hold / n
                self._arm_ik(s, up + right * sg * (0.05 if i % 2 else -0.05), tt, 1.2); self._k(f'hand.{s}', tt, rot=(0, 0, sg * (40 if i % 2 else -40)))
            self._arm_ik(s, up, t2, 1.2); self._k(f'hand.{s}', t2, rot=(0, 0, 0))
            self._arm_ik(s, sh[s] + right * sg * 0.04 + Vector((0, 0, -0.17)), t3, 0.3)
            self.expression('happy', t0, t2)
        elif name == 'thumbs_up':
            s = side; sg = 1 if s == 'R' else -1
            p = sh[s] + fw * 0.17 + right * sg * 0.02 + Vector((0, 0, -0.02))
            self._arm_ik(s, sh[s] + right * sg * 0.04 + Vector((0, 0, -0.17)), t0, 0.3); self._k(f'hand.{s}', t0, rot=(0, 0, 0))
            self._arm_ik(s, p, t1, 0.4); self._k(f'hand.{s}', t1, rot=(-85, 0, sg * 15))     # the fist turns so the thumb points UP
            self._arm_ik(s, p, t2, 0.4); self._k(f'hand.{s}', t2, rot=(-85, 0, sg * 15))
            self._arm_ik(s, sh[s] + right * sg * 0.04 + Vector((0, 0, -0.17)), t3, 0.3); self._k(f'hand.{s}', t3, rot=(0, 0, 0))
            self.expression('happy', t0, t2)
        else:
            raise KeyError(name)
        self._end = max(self._end, t3)
        return t3

    # ---------------------------------------------------------------- acting
    # caaleb 2026-11-13, of the face-only pass: "So that was just smiles and frowns". On a phone the BODY carries the
    # feeling: how the ears hang, where the head goes, what the shoulders do, which way he leans. Each performance is a
    # pose of the whole body (degrees, local bone axes: x pitches forward, z bends sideways; clav z lifts the shoulder)
    # reached the way an animator reaches it: a small ANTICIPATION the other way, an OVERSHOOT past the pose, a SETTLE
    # into it, a HOLD with a little life in it, then back. The face expression of the same name rides on top.
    PERFORM = {
        #             spine        chest        neck          head          clav (sg*z)  ears (x, out)   arms        face        speed
        'happy':      dict(spine=(-3, 0, 0), chest=(-2, 0, 0), neck=(0, 6, 0), head=(-4, 8, 0), clav=-6, ears=(-12, -6), arms='open', face='happy', speed=1.0, bounce=0.02),
        'surprised':  dict(spine=(-7, 0, 0), chest=(-5, 0, 0), neck=(-3, 0, 0), head=(-3, 0, 0), clav=-14, ears=(-22, -4), arms='whoa', face='surprised', speed=1.5),
        'alarmed':    dict(spine=(-10, 0, 0), chest=(-6, 0, 0), neck=(-3, 0, 0), head=(-2, 0, 0), clav=-18, ears=(-28, -2), arms='whoa', face='alarmed', speed=1.7),
        'sad':        dict(spine=(10, 0, 0), chest=(8, 0, 0), neck=(8, 0, 0), head=(7, -6, 0), clav=10, ears=(35, 30), arms='hang', face='sad', speed=0.6),
        'worried':    dict(spine=(4, 0, 0), chest=(3, 0, 0), neck=(8, 0, 0), head=(6, 5, 0), clav=-12, ears=(20, 14), arms='clasp', face='worried', speed=0.9),
        'determined': dict(spine=(6, 0, 0), chest=(4, 0, 0), neck=(4, 0, 0), head=(6, 0, 0), clav=-4, ears=(28, -4), arms='fists', face='determined', speed=1.2),
        'wry':        dict(spine=(0, 0, 3), chest=(0, 0, 2), neck=(4, 10, 0), head=(2, 10, 0), clav=-8, ears=(8, 18), arms='shrug', face='wry', speed=0.9),
        # outrage is in the BODY too: he leans in at us, chin down, shoulders up, ears pinned back, fists
        'angry':      dict(spine=(8, 0, 0), chest=(5, 0, 0), neck=(2, 0, 0), head=(9, 0, 0), clav=-12, ears=(38, -8), arms='fists', face='angry', speed=1.6),
    }
    ARMS = {   # FK arm poses per side sign sg (L = -1): (arm, fore, hand)
        'hang':  lambda sg: ((6, 0, sg * 3), (-10, 0, 0), (0, 0, 0)),
        'open':  lambda sg: ((-10, 0, -sg * 14), (-30, 0, -sg * 20), (-10, sg * -40, 0)),
        'whoa':  lambda sg: ((-16, 0, -sg * 18), (-20, 0, -sg * 40), (-15, sg * -20, -sg * 25)),
        'clasp': lambda sg: ((-18, 0, sg * 10), (-62, 0, sg * 22), (0, 0, 0)),
        'fists': lambda sg: ((-8, 0, -sg * 6), (-48, 0, sg * 8), (-20, 0, 0)),
        'shrug': lambda sg: ((-4, 0, -sg * 20), (-18, 0, -sg * 48), (-10, sg * -95, 0)),
    }

    def perform(self, name, t0, hold=1.0, arms=True, pace=1.0):
        """the whole body acts `name` from t0: anticipation, overshoot, settle, hold (with life), release.
        pace < 1 plays it slower (a hit that measures as a whip from a hanging arm). Returns the time he is back at rest."""
        P_ = self.PERFORM[name]; sp = P_['speed'] * pace
        self._performs.append(t0)
        ta = t0 + 0.12 / sp                 # anticipation: a small move the other way
        th = ta + 0.22 / sp                 # the hit: past the pose
        ts = th + 0.2 / sp                  # settled
        te = ts + hold                      # end of the hold
        tr = te + 0.4 / sp                  # back at rest
        def key(bone, rot):
            now = self._pose_now(bone, t0)
            self._k(bone, t0, rot=now)
            self._k(bone, ta, rot=tuple(n - 0.25 * (r - n) for n, r in zip(now, rot)))
            self._k(bone, th, rot=tuple(n + 1.18 * (r - n) for n, r in zip(now, rot)))
            self._k(bone, ts, rot=rot)
            self._k(bone, te, rot=tuple(n + 0.92 * (r - n) for n, r in zip(now, rot)))   # it eases off a touch while held
            self._k(bone, tr, rot=now)
        for b in ('spine', 'chest', 'neck', 'head'): key(b, P_[b])
        for sd, sg in (('L', -1), ('R', 1)):
            key(f'clav.{sd}', (0, 0, sg * P_['clav']))
            ex, eo = P_['ears']
            if f'ear.{sd}' in self.pb: key(f'ear.{sd}', (ex, 0, sg * eo))
            if arms and P_.get('arms'):
                a_, f_, h_ = self.ARMS[P_['arms']](sg)
                for bn, r in ((f'arm.{sd}', a_), (f'fore.{sd}', f_), (f'hand.{sd}', h_)): key(bn, r)
        if P_.get('bounce'):                 # happy: two little hops of the whole body in the hold
            for i in range(2):
                tb = ts + i * 0.32
                self._k('root', tb, rot=(0, 0, 0)); self._k('root', tb + 0.16, rot=(-3, 0, 0)); self._k('root', tb + 0.32, rot=(0, 0, 0))
        if 'ear.L' in self.pb:               # an ear flick on the hit: the ears lag, like soft things do
            for sd, sg in (('L', -1), ('R', 1)):
                ex, eo = P_['ears']
                self._k(f'ear.{sd}', th + 0.08, rot=(ex * 1.3, 0, sg * eo * 1.3))
        self.expression(P_['face'], ta, te, blend=0.18 / sp)
        self.alive(ts, te, seed=len(name))
        self._end = max(self._end, tr)
        return tr

    # caaleb 2026-11-13, of the acting clip: "had a bit of a dr.Katz effect". Measured: in every HOLD the body moved
    # 0.2 (frame diff) -- frozen -- while the mouth flapped open/shut every 0.07 s. A stiff body with a flapping mouth is
    # exactly that look. A person holding a feeling still breathes, drifts and shifts; a person talking talks with the
    # head (a nod on the stressed word, a turn between phrases) and the brows, in syllables of uneven length with pauses.
    def alive(self, t0, t1, seed=0, amp=1.8):
        """a held pose keeps living: breath in the chest, the head drifting and tilting, layered ON the pose"""
        import random
        if t1 - t0 < 0.4: return
        rnd = random.Random(seed); ph = rnd.random() * 6.28
        # LOW AND SLOW (caaleb 2026-11-23: "he's twidgeting too fast"): the drift was +-4-5 deg of head every 2.1-3.3 s,
        # so a held feeling never held. Steady: LIFE_AMP of it, LIFE_SLOW times slower; breathing keeps its own pace
        da, sl = (LIFE_AMP, LIFE_SLOW) if STEADY else (1.0, 1.0)
        dk = 0.4 * sl
        ts = [t0 + k * dk for k in range(1, int((t1 - t0) / dk))]
        base = {b: [self._pose_now(b, t) for t in ts] for b in ('spine', 'chest', 'neck', 'head')}
        for i, t in enumerate(ts):
            u = t - t0; br = math.sin(2 * math.pi * u / 2.8 + ph)
            dh = tuple(da * x for x in (amp * 2.2 * math.sin(2 * math.pi * u / (2.1 * sl) + ph * 1.7), amp * 3.0 * math.sin(2 * math.pi * u / (3.3 * sl) + ph), amp * 1.6 * math.sin(2 * math.pi * u / (2.6 * sl) + ph * 0.6)))
            off = {'spine': (0, 0, da * 1.2 * amp * math.sin(2 * math.pi * u / (3.7 * sl) + ph * 1.3)),          # a slow weight shift
                   'chest': (-1.6 * br * amp, 0, 0), 'neck': (0.8 * br * amp, dh[1] * 0.4, 0), 'head': dh}
            for b in base:
                self._k(b, t, rot=tuple(a + o for a, o in zip(base[b][i], off[b])))

    def talk(self, t0, t1, seed=0, rate=4.3, energy=1.0, head=True):
        """he SAYS something from t0 to t1: syllables of uneven length and size in phrases of 3-7 with a breath between,
        a nod (and the brows up) on each phrase's stressed syllable, the head turning a little between phrases.
        The mouth is layered on whatever face he wears (it keys only 'open' and 'brow')."""
        import random
        rnd = random.Random(seed + 7)
        syl = syllables(t0, t1, seed, rate, energy)
        kb = self.lips.data.shape_keys.key_blocks
        def k_open(tt, v):
            self._face_open = True; kb['open'].value = v; kb['open'].keyframe_insert('value', frame=F(tt))
        k_open(t0 - 0.05, 0.0)
        for tt, d, v, st in syl:
            k_open(tt + d * 0.35, v); k_open(tt + d * 0.85, v * 0.18)
        k_open(min(t1, syl[-1][0] + syl[-1][1]) + 0.08 if syl else t1, 0.0)
        if not head: return
        stresses = [tt for tt, d, v, st in syl if st]
        base = {b: {tt: self._pose_now(b, tt) for tt in stresses for tt in (tt - 0.1, tt + 0.08, tt + 0.38)} for b in ('neck', 'head')}
        for k_, tt in enumerate(stresses):
            turn = (rnd.uniform(-4, 4) if k_ else 0.0)
            for b, amt in (('neck', 1.2), ('head', 3.2)):
                b0 = base[b]
                self._k(b, tt - 0.1, rot=b0[tt - 0.1])
                self._k(b, tt + 0.08, rot=(b0[tt + 0.08][0] + amt * energy, b0[tt + 0.08][1] + turn * 0.5, b0[tt + 0.08][2]))   # the nod lands ON the word
                self._k(b, tt + 0.38, rot=(b0[tt + 0.38][0], b0[tt + 0.38][1] + turn, b0[tt + 0.38][2]))
            for br in self.brows:                 # the brows lift on the stressed word
                z0 = br.location.z; self.sc.frame_set(F(tt - 0.1)); z0 = br.location.z
                y0 = br.location.y; br.keyframe_insert('location', frame=F(tt - 0.1))
                br.location.z = z0 + 0.012; br.location.y = y0 + 0.011; br.keyframe_insert('location', frame=F(tt + 0.06))
                br.location.z = z0; br.location.y = y0; br.keyframe_insert('location', frame=F(tt + 0.4))
        self._end = max(self._end, t1)

    # ---------------------------------------------------------------- end
    NECK_SPEED = 90.0    # deg/s the neck's look layer may change at most (3 deg a frame): a big look-down takes its time

    def _neck_layer(self, t):
        """degrees the looks add to the neck's forward bend at time t: each look eases there over its ramp, ending at its t"""
        v = 0.0
        for tl, bl, deg in sorted(self._neck_looks, key=lambda x: x[0]):
            ramp = max(bl, abs(deg - v) / self.NECK_SPEED, 1.0 / FPS)
            if t >= tl: v = deg; continue
            if t > tl - ramp: v = v + (deg - v) * ease((t - (tl - ramp)) / ramp)
            break
        return v

    def _layer_neck(self, n):
        """LOOKS BEND THE NECK, ON TOP of everything else that keys it (idle's breath, alive's drift, a performance)"""
        if not any(abs(d) > 1e-6 for *_, d in self._neck_looks): return
        path = 'pose.bones["neck"].rotation_euler'
        ad = self.arm.animation_data
        fcs = {fc.array_index: fc for fc in (_fcurves(ad.action) if ad and ad.action else []) if fc.data_path == path}
        base = [[(fcs[i].evaluate(f) if i in fcs else 0.0) for i in range(3)] for f in range(1, n + 1)]
        pb = self.pb['neck']
        for f in range(1, n + 1):
            b = base[f - 1]
            pb.rotation_euler = (b[0] + math.radians(self._neck_layer((f - 1) / FPS)), b[1], b[2])
            pb.keyframe_insert('rotation_euler', frame=f)

    def _resolve_hands(self, tol=0.01):
        """HANDS ARE SOLVED LAST (2026-11-14: a hand keyed on a prop by reach() and then a perform() bending the chest
        carried the hand off the prop; a story had to remember to call reach() after every body act). Every IK key is
        remembered with its target; here, after everything is keyed, each one whose hand has drifted more than `tol`
        off its target (beyond what the solve itself left, e.g. a clamped reach) is solved again on the final body."""
        todo = []
        for (s, f), (tgt, eo, err0) in sorted(self._ik_keys.items()):
            self.sc.frame_set(f)
            err = ((self.arm.matrix_world @ self.pb[f'fore.{s}'].tail) - tgt).length
            if err > err0 + tol: todo.append((s, f, tgt, eo, err - err0))   # the drift, not what a clamped reach already missed by
        if todo:
            self._resolving = True
            try:
                for s, f, tgt, eo, err in todo:
                    self.sc.frame_set(f); self._arm_ik(s, tgt, (f - 1) / FPS, eo)
            finally:
                self._resolving = False
        self.hands_resolved = (len(todo), max((e for *_, e in todo), default=0.0))
        if todo:
            print(f"HANDS: {len(todo)} IK frames had drifted off their targets after a later body move (worst "
                  f"{self.hands_resolved[1] * 100:.1f} cm): re-solved on the final body", flush=True)

    # ONE PERSON, NOT A SLIDESHOW OF FACES (caaleb 2026-11-23, of the lightning short: "he's changing emotions too often
    # ... it makes it hard to get attuned with the character when he's constantly ... changing his faces"). Measured on
    # its five shots: 6-8 faces a beat of 4-5 s, held 0.07-1.2 s, the shock and the alarm swapping back and forth on
    # every bolt, each arriving in 0.06-0.12 s. A shot now ASKS for faces (expression() only records them) and finish()
    # CASTS the faces he shows: each held at least FACE_HOLD, at most FACE_MAX starting in any FACE_WINDOW, each change
    # on a moment the shot asked for one (the reason), the face of each stretch the one the shot asked for most of it
    # (a kin face counts for part), arriving over at least FACE_BLEND. face_plan is pure: the tests run it on lists.
    def _look_dir(self, target, t, max_yaw, max_pitch):
        """(yaw, tilt) degrees the head would take to look at target at t, as look_at() works it out, keying nothing"""
        self.sc.frame_set(F(t)); M = self.arm.matrix_world; head = M @ self.pb['head'].head
        dl = M.to_3x3().normalized().inverted() @ (Vector(target) - head - Vector((0, 0, 0.12)))
        yaw = (math.degrees(math.atan2(dl.y, dl.x) + math.pi / 2) + 180) % 360 - 180
        pitch = math.degrees(math.atan2(dl.z, Vector((dl.x, dl.y, 0)).length))
        return max(-max_yaw, min(max_yaw, yaw)), self._tilt(max(-max_pitch, min(max_pitch, pitch)))

    def _cast_looks(self, n):
        """THE LOOKS HE MAKES (look_plan) from the looks the shot asked for. A look he does not turn his head for is
        still a GLANCE: his eyes go there (the eyes lead, the head follows only when it is worth turning for)."""
        if not self.look_asked: return
        T = (n - 1) / FPS
        if self.SHOT_LEN: T = min(T, self.SHOT_LEN)
        asked = sorted(enumerate(self.look_asked), key=lambda x: (x[1][1], x[0]))
        dirs = [(a[1], self._look_dir(a[0], a[1], a[2], a[3])) for _, a in asked]
        keep = set(look_plan(dirs, T))
        self._directing = True
        try:
            for j, (i, (tgt, t, my, mp, bl, eyes, k)) in enumerate(asked):
                self._look_k = k
                if j in keep: self.look_at(tgt, t, max_yaw=my, max_pitch=mp, blend=bl, eyes=eyes)
                elif eyes: self._eye_looks.append((t, bl * 0.6, Vector(tgt), k)); self._end = max(self._end, t)
        finally:
            self._directing = False; self._look_k = None
        self.look_kept = [asked[j][1][1] for j in sorted(keep)]

    SHOT_LEN = None     # seconds: set by the shot harness (store/shots.py load_data) before the rig is built

    def _cast_faces(self, n):
        T = (n - 1) / FPS                      # a shot often asks for a face past its own end (t1 = DUR + 1):
        if self.SHOT_LEN: T = min(T, self.SHOT_LEN)   # the last face is held to the CUT, which the harness tells us
        plan = face_plan(self.face_asked, T)
        self.face_log = []
        self._directing = True
        try:
            for nm, ta, t0, t1, bl in plan:
                self.expression(nm, t0, t1, blend=bl)
            for t, dur in self._blink_calls:
                if t in self._blinks: self._blinks.remove(t)       # blink() records it again as it keys it
                self.blink(t, dur)
        finally:
            self._directing = False

    def finish(self):
        n = F(self._end)
        self.sc.frame_start, self.sc.frame_end = 1, max(2, n)
        if STEADY: self._cast_looks(n); self._cast_faces(n)
        if TAKES: self._takes()
        self._layer_neck(n)
        self._resolve_hands()
        self._aim_eyes()
        if LIFE: self._live(n)
        owners = [self.arm, self.lips, self.cavity, self.lips.data.shape_keys] + list(self.brows) + [self.EYE[k] for k in self.EYE if k[-2:] in ('up', 'lo') or k.endswith('gaze')]
        for o in owners:
            ad = getattr(o, 'animation_data', None)
            if ad and ad.action:
                for fc in _fcurves(ad.action):
                    for kp in fc.keyframe_points: kp.interpolation = 'BEZIER'; kp.easing = 'AUTO'
        if SMOOTH: self.smooth(n)
        if STEADY and SMOOTH: self._steady_gaze(n)
        self.sc.frame_set(1)
        return n

    # caaleb 2026-11-14, of the saffron short: "Data facial expressions and the like, making him feel like a real
    # character in a real world instead of just like a series of animations." Measured on that cut: one or two hand-
    # placed blinks a shot (28.8 s, 7 blinks; a person blinks every 2-6 s and on every big turn of the head) and pupils
    # that never moved except when a look_at moved them, so between scripted moves his eyes were painted on. A living
    # face is never still: the eyes dart between points of what they look at, and the lids come down as the head turns.
    BLINK_GAP = (2.2, 4.8)      # seconds between his own blinks
    BLINK_TURN = 18.0           # degrees of head turn that bring a blink with them
    SACCADE = (3.0, 2.0)        # degrees each way the pupils dart (yaw, pitch) while he holds a look
    SACCADE_GAP = (0.45, 1.4)   # seconds between darts

    # The other half of that note: every feeling a shot gives him was a FACE cross-fading on a body that carried on
    # as if nothing had happened, so a turn of the story read as a mask swap. A person who feels something moves with
    # it: the body takes it (a pull back at a shock, a lift and a tilt at a win, a sink at bad news, a lean and a nod
    # at resolve) with a beat of anticipation, an overshoot and a settle, the ears a frame behind. Every expression()
    # a shot calls after its opening now carries that take, layered on whatever the body is doing, unless a perform()
    # already acts that moment.
    TAKE = {      # spine, chest, head (x, tilt) degrees, ears x: + leans in / down, - pulls back / up
        'happy': ((-2, 0, 0), (-2, 0, 0), (-3, 7, 0), -16), 'pleased': ((-1.5, 0, 0), (-1.5, 0, 0), (-2, 6, 0), -12),
        'surprised': ((-5, 0, 0), (-4, 0, 0), (-5, 0, 0), -26), 'alarmed': ((-6, 0, 0), (-4, 0, 0), (-4, 0, 0), -28),
        'worried': ((4, 0, 0), (3, 0, 0), (5, 4, 0), 18), 'sad': ((5, 0, 0), (4, 0, 0), (6, -5, 0), 26),
        'determined': ((3, 0, 0), (2, 0, 0), (6, 0, 0), 10), 'wry': ((0, 0, 0), (0, 0, 0), (2, 9, 0), 8),
    }
    TAKE_FROM = 0.5      # a face set in a shot's first half second is where it starts, not something that happens

    def take_plan(self):
        """[(t0, name)] for every face change that gets a body take. Pure: tests read it without a render."""
        out = []
        for nm, ta, t0, t1, bl in self.face_log:
            if nm not in self.TAKE or t0 < self.TAKE_FROM: continue
            if any(abs(t0 - p) < 0.45 for p in self._performs): continue
            if any(abs(t0 - o) < 0.6 for o, _ in out): continue
            out.append((t0, nm))
        return out

    def _takes(self):
        for t0, nm in self.take_plan():
            sp_, ch_, hd_, ear = self.TAKE[nm]
            ta, th, ts, te, tr = t0 - 0.1, t0 + 0.12, t0 + 0.3, t0 + 0.75, t0 + 1.15
            # a hand holding something (an IK key in the window) keeps the torso out of it: a spine move under a held
            # grip is re-solved into an elbow flip (helium shot 1, 37 deg/frame); the head and ears still take it
            held = any(F(t0 - 0.2) <= f <= F(tr) for (_, f) in self._ik_keys)
            parts = (('head', tuple(1.4 * x for x in hd_)),) if held else (('spine', sp_), ('chest', ch_), ('head', hd_))
            for bone, off in parts:
                base = [self._pose_now(bone, t) for t in (t0 - 0.2, ta, th, ts, te, tr)]
                for (t, b), w in zip(zip((t0 - 0.2, ta, th, ts, te, tr), base), (0.0, -0.2, 1.2, 1.0, 0.85, 0.0)):
                    self._k(bone, t, rot=tuple(x + w * o for x, o in zip(b, off)))
            for sd, sg in (('L', -1), ('R', 1)):
                eb = f'ear.{sd}'
                if eb not in self.pb: continue
                tt = (t0 - 0.2, th + 0.06, ts + 0.06, te, tr)
                base = [self._pose_now(eb, t) for t in tt]
                for t, b, w in zip(tt, base, (0.0, 1.3, 1.0, 0.8, 0.0)):
                    self._k(eb, t, rot=(b[0] + w * ear, b[1], b[2]))

    def life_plan(self, n, seed=None):
        """(blinks, darts): the blink times and the (t, dx, dz) pupil offsets the life pass will add, from the shot's own
        looks and blinks. Pure: tests read it without a render."""
        import random
        rnd = random.Random(11 if seed is None else seed)
        T = (n - 1) / FPS
        taken = sorted(self._blinks)
        blinks = []
        def free(t, gap=0.6):
            return 0.25 < t < T - 0.25 and all(abs(t - b) >= gap for b in taken + blinks)
        prev = None
        for t, bl, yaw, tilt in sorted(self._turns):
            if prev is not None and abs(yaw - prev[0]) + abs(tilt - prev[1]) >= self.BLINK_TURN:
                tb = t - bl * 0.6                          # the lids drop as the head starts to go
                if free(tb, 0.4): blinks.append(tb)
            prev = (yaw, tilt)
        t = rnd.uniform(0.6, 1.8)
        while t < T - 0.3:
            if free(t): blinks.append(t)
            t += rnd.uniform(*self.BLINK_GAP)
        darts = []; t = rnd.uniform(0.3, 0.9)
        while t < T:
            if rnd.random() < 0.35: darts.append((t, 0.0, 0.0))              # back to the point he is looking at
            else: darts.append((t, rnd.uniform(-1, 1) * self.SACCADE[0], rnd.uniform(-1, 1) * self.SACCADE[1]))
            t += rnd.uniform(*self.SACCADE_GAP)
        return sorted(blinks), darts

    def _live(self, n):
        """THE LIFE PASS, on every shot in finish(): his own blinks (a cadence, and one with each big head turn) and
        small saccades of the pupils layered on whatever the shot keyed. A dart is held, never drifted, and none lands
        while the gaze is already travelling (a look in progress)."""
        blinks, darts = self.life_plan(n)
        lids = [(self.EYE[s + k], k) for s in 'LR' for k in ('up', 'lo')]
        lidv = {}
        for o, _ in lids:
            fc = next((c for c in _fcurves(o.animation_data.action) if c.data_path == 'rotation_euler' and c.array_index == 0), None) \
                if o.animation_data and o.animation_data.action else None
            lidv[o.name] = (fc, [fc.evaluate(f) if fc else o.rotation_euler.x for f in range(1, n + 1)])
        dur = 0.2
        for tb in blinks:
            fa, fm, fb = F(tb - dur / 2), F(tb), F(tb + dur / 2)
            if fa < 1 or fb > n: continue
            for o, k in lids:
                v = lidv[o.name][1]
                shut = math.radians(25) if k == 'up' else math.radians(-10)      # as blink(): the lids overlap, shut
                for f, val in ((fa, v[fa - 1]), (fm, shut), (fb, v[fb - 1])):
                    o.rotation_euler.x = val; o.keyframe_insert('rotation_euler', frame=f, index=0)
        for s in 'LR':
            g = self.EYE[s + 'gaze']
            if not self._has_keys(g, 'rotation_euler'): g.keyframe_insert('rotation_euler', frame=1)
            fcs = {c.array_index: c for c in _fcurves(g.animation_data.action) if c.data_path == 'rotation_euler'}
            base = {i: [fcs[i].evaluate(f) for f in range(1, n + 1)] for i in (0, 2)}
            off = [(0.0, 0.0)] * n; cur = (0.0, 0.0); j = 0
            for f in range(1, n + 1):
                t = (f - 1) / FPS
                while j < len(darts) and darts[j][0] <= t:
                    cur = (darts[j][1], darts[j][2]); j += 1
                moving = f > 1 and (abs(base[0][f - 1] - base[0][f - 2]) + abs(base[2][f - 1] - base[2][f - 2])) > math.radians(0.4)
                if moving: cur = (0.0, 0.0)
                off[f - 1] = cur
            for i in (0, 2):
                fc = fcs[i]
                fc.keyframe_points.clear(); fc.keyframe_points.add(n)
                for k in range(n):
                    dx, dz = off[k]
                    lim = math.radians(self.EYE_YAW if i == 2 else self.EYE_PITCH)
                    v = base[i][k] + (math.radians(dx) if i == 2 else -math.radians(dz))
                    kp = fc.keyframe_points[k]; kp.co = (k + 1, max(-lim, min(lim, v))); kp.interpolation = 'LINEAR'
                fc.update()

    def _steady_gaze(self, n):
        """gaze_steady, applied: the head bone's own rotation takes the correction, frame by frame (the neck's work)"""
        pb = self.pb['head']
        Aw, B = [], []
        for f in range(1, n + 1):
            self.sc.frame_set(f); bpy.context.view_layer.update(); R = self.arm.matrix_world.to_quaternion()
            Aw.append(tuple(R @ pb.matrix.to_quaternion())); B.append(tuple(pb.matrix_basis.to_quaternion()))
        D = gaze_steady(Aw)
        act = self.arm.animation_data.action if self.arm.animation_data else None
        if act is None: return
        dp = 'pose.bones["head"].rotation_euler'
        fcs = {fc.array_index: fc for fc in _fcurves(act) if fc.data_path == dp}
        if len(fcs) < 3: return
        prev = None; outs = [[], [], []]
        for k in range(n):
            a = Aw[k]; q = _qmul(B[k], _qmul(_qinv(a), _qmul(D[k], a)))   # basis' = B A^-1 D A: the world turn D, made by the head joint
            e = Quaternion(q).normalized(); e = e.to_euler('XYZ', prev) if prev is not None else e.to_euler('XYZ'); prev = e
            for i in range(3): outs[i].append(e[i])
        for i in range(3):
            fc = fcs[i]; fc.keyframe_points.clear(); fc.keyframe_points.add(n)
            for k in range(n):
                kp = fc.keyframe_points[k]; kp.co = (k + 1, outs[i][k]); kp.interpolation = 'LINEAR'
            fc.update()

    def smooth(self, n):
        """THE TWITCH FILTER (caaleb 2026-11-13, of the banana short: "why does data tweak out"). Measured with
        store/twitch.py: arms whipping 26-30 deg in ONE frame (900 deg/s) where a grip key met a sparse pose key, the
        torso stopping dead from 5.6 deg/frame to 0, and the smile dropping 0.6 -> 0.2 between two frames. Every body
        channel and face control is baked per frame and low-passed (a Gaussian, wider on the torso and head than on
        the hands, angle jumps unwrapped first), so every move eases in and out the way a person's does. Blinks (the
        lids) keep their speed. The staging, anatomy and clipping checks run after this, on what is rendered."""
        if n < 4: return
        body = self.arm.animation_data.action if self.arm.animation_data else None
        jobs = []
        if body:
            for fc in _fcurves(body):
                dp = fc.data_path
                if not dp.startswith('pose.bones['): continue
                bone = dp.split('"')[1]
                sig = SMOOTH_TORSO if bone.startswith(('head', 'neck', 'spine', 'chest', 'hips', 'root', 'clav')) else SMOOTH_LIMB
                jobs.append((fc, sig, 'rotation' in dp))
        sk = self.lips.data.shape_keys
        if sk.animation_data and sk.animation_data.action:
            jobs += [(fc, SMOOTH_FACE, False) for fc in _fcurves(sk.animation_data.action)]
        for b in self.brows:
            k = b.data.shape_keys if b.type == 'CURVE' else None
            if k and k.animation_data and k.animation_data.action:
                jobs += [(fc, SMOOTH_FACE, False) for fc in _fcurves(k.animation_data.action)]
        for o in [self.cavity] + list(self.brows):
            if o.animation_data and o.animation_data.action:
                jobs += [(fc, SMOOTH_FACE, False) for fc in _fcurves(o.animation_data.action)]
        bones = {}
        for fc, sig, is_angle in jobs:
            if is_angle and fc.data_path.endswith('rotation_euler'):
                bones.setdefault(fc.data_path.split('"')[1], (sig, {}))[1][fc.array_index] = fc
        for bname, (sig, fcs) in bones.items():           # rotations are smoothed as ROTATIONS (quaternions), so a
            if len(fcs) < 3 or all(len(fc.keyframe_points) < 2 for fc in fcs.values()): continue   # turn is never averaged channel by channel through a flip
            # between two keys the bone turns the SHORT way (a slerp, eased): Euler channels interpolated one by one
            # tumble the arm the long way round when an IK key (pb.matrix decomposed) meets a hand-written pose key,
            # which is the 77-112 deg/frame whip measured as he let go of the rail lever
            ts = sorted({round(kp.co.x) for fc in fcs.values() for kp in fc.keyframe_points})
            kq = []
            for tk in ts:
                q = Euler([fcs[i].evaluate(tk) for i in range(3)], 'XYZ').to_quaternion()
                if kq and q.dot(kq[-1]) < 0: q.negate()
                kq.append(q)
            qs = []
            for f in range(1, n + 1):
                if f <= ts[0]: q = kq[0].copy()
                elif f >= ts[-1]: q = kq[-1].copy()
                else:
                    j = max(i for i in range(len(ts)) if ts[i] <= f)
                    u = (f - ts[j]) / max(1, ts[j + 1] - ts[j]); q = kq[j].slerp(kq[j + 1], ease(u))
                if qs and q.dot(qs[-1]) < 0: q.negate()
                qs.append(q)
            comps = [_gauss([q[i] for q in qs], sig) for i in range(4)]
            if STEADY and bname in HEAD_LIMITS:          # the head turns at a person's speed, eases in and settles
                comps = head_follow(comps, *HEAD_LIMITS[bname])
            if FLUID and bname.startswith(('arm.', 'fore.', 'hand.')):
                pins = {f - 1 for (s, f) in self._ik_keys if s == bname[-1]}
                comps = fluid(comps, pins)
            prev = None; outs = [[], [], []]
            for k in range(n):
                q = Quaternion((comps[0][k], comps[1][k], comps[2][k], comps[3][k])).normalized()
                e = q.to_euler('XYZ', prev) if prev is not None else q.to_euler('XYZ'); prev = e
                for i in range(3): outs[i].append(e[i])
            for i in range(3):
                fc = fcs[i]; fc.keyframe_points.clear(); fc.keyframe_points.add(n)
                for k in range(n):
                    kp = fc.keyframe_points[k]; kp.co = (k + 1, outs[i][k]); kp.interpolation = 'LINEAR'
                fc.update()
        done = {id(fc) for _, fcs in bones.values() for fc in fcs.values() if len(fcs) >= 3}
        for fc, sig, is_angle in jobs:
            if id(fc) in done or len(fc.keyframe_points) < 2: continue
            v = [fc.evaluate(f) for f in range(1, n + 1)]
            if is_angle:                                     # unwrap: a 359 -> 1 degree step is 2 degrees, not 358
                for i in range(1, len(v)):
                    while v[i] - v[i - 1] > math.pi: v[i] -= 2 * math.pi
                    while v[i] - v[i - 1] < -math.pi: v[i] += 2 * math.pi
            out = _gauss(v, sig)
            fc.keyframe_points.clear()
            fc.keyframe_points.add(len(out))
            for i, val in enumerate(out):
                kp = fc.keyframe_points[i]; kp.co = (i + 1, val); kp.interpolation = 'LINEAR'
            fc.update()


SMOOTH = os.environ.get("TWITCH_FILTER", "1") == "1"
LIFE = os.environ.get("DATA_LIFE", "1") == "1"
TAKES = os.environ.get("DATA_TAKES", "1") == "1"    # a body take with every change of feeling; 0 only to compare      # the life pass (blinks, saccades); 0 only to compare
SMOOTH_TORSO, SMOOTH_LIMB, SMOOTH_FACE = 2.5, 1.5, 1.2   # face 2.0 blurred syllables into a mumble       # Gaussian sigma, in frames at 30 fps


FLUID = os.environ.get("DATA_FLUID", "1") == "1"
ACC_MAX = 3.0       # deg/frame per frame an arm bone may change its speed by: a person's arm speeds up and slows down
HITCH_DIP = 0.3     # an arm that drops under this share of its speed for a frame or three, then goes on, has stuttered


def _qang(a, b):
    """degrees between two unit quaternions given as 4-tuples"""
    d = abs(sum(x * y for x, y in zip(a, b)))
    return math.degrees(2 * math.acos(min(1.0, d)))


def _qvel(a, b):
    """the turn from a to b as a vector (the vector part of conj(a)*b, short way round): its sign says which way"""
    aw, ax, ay, az = a; bw, bx, by, bz = b
    w = aw * bw + ax * bx + ay * by + az * bz
    x = aw * bx - ax * bw - ay * bz + az * by
    y = aw * by + ax * bz - ay * bw - az * bx
    z = aw * bz - ax * by + ay * bx - az * bw
    return (x, y, z) if w >= 0 else (-x, -y, -z)


def is_stutter(v, vel, k):
    """moving at k-1, all but stopped at k, moving again within 3 frames IN THE SAME DIRECTION. A swing that turns
    round at the end of its arc (an arm pumping, a pendulum) also slows to nothing for a frame, but it comes back the
    other way: that is a swing, not a stutter (lightning ridge 2026-11-21: a running arm pump read as 'stutters' and
    the arms had to move in loops). vel[k]: the turn into frame k as a vector."""
    if not (v[k - 1] > 1.5 and v[k] < HITCH_DIP * v[k - 1]): return False
    for j in range(k + 1, min(len(v), k + 4)):
        if v[j] > 1.5 and sum(p * q for p, q in zip(vel[k - 1], vel[j])) > 0: return True
    return False


def hot_frames(qs, acc_max=ACC_MAX):
    """frames where a per-frame rotation series speeds up or slows down faster than acc_max, or stutters (moving,
    nearly stops for 1-3 frames, moves on the same way). Pure: the fluid pass and its test both read it."""
    v = [0.0] + [_qang(qs[k - 1], qs[k]) for k in range(1, len(qs))]
    vel = [(0.0, 0.0, 0.0)] + [_qvel(qs[k - 1], qs[k]) for k in range(1, len(qs))]
    hot = set()
    for k in range(2, len(v)):
        if abs(v[k] - v[k - 1]) > acc_max: hot.add(k)
    for k in range(2, len(v) - 3):
        if is_stutter(v, vel, k): hot.add(k)
    return hot, v


def fluid(comps, pins=(), acc_max=ACC_MAX, iters=600, win=6):
    """THE FLUID PASS (caaleb 2026-11-14: "sometimes data's movements are not the best or most fluid"). Measured on
    the posted saffron short: his arms went from still to 20-29 deg a frame inside two frames (accel up to 9.9
    deg/frame^2) where a reach() swing met its grip, and stuttered (a fast move that all but stops for a frame, then
    goes on) 37 times across the five shots. A Gaussian of fixed width cannot fix a key placed too close to the next
    one. This relaxes the curve itself, only around the frames that are too sudden: each free frame is moved to lower
    the curvature of the motion around it, and the frames a hand is ON its job (pins: IK
    contact frames) never move, so the hand stays on the handle. Each step lowers the change of acceleration, so a
    sudden swing becomes one that eases in and out, never a constant-speed ramp. comps: four per-frame lists (w, x, y, z)."""
    n = len(comps[0])
    if n < 5: return comps
    q = [[comps[i][k] for i in range(4)] for k in range(n)]
    for k in range(1, n):
        if sum(a * b for a, b in zip(q[k], q[k - 1])) < 0: q[k] = [-x for x in q[k]]
    fixed = set(pins) | {0, n - 1}
    free = []
    for it in range(iters):
        if it % 15 == 0:
            hot, _ = hot_frames(q, acc_max)
            if not hot: break
            free = sorted({j for k in hot for j in range(k - win, k + win + 1) if 0 < j < n - 1} - fixed)
            if not free: break
        for k in free:                     # one step down the ACCELERATION's slope (a biharmonic step): a straight
            a, b, c, d = q[max(0, k - 2)], q[k - 1], q[k + 1], q[min(n - 1, k + 2)]   # Laplacian would flatten a
            r = [x - 0.1 * (p0 - 4 * p1 + 6 * x - 4 * p3 + p4) for x, p0, p1, p3, p4 in zip(q[k], a, b, c, d)]   # move into a ramp that starts and stops dead
            l = math.sqrt(sum(x * x for x in r)) or 1.0
            q[k] = [x / l for x in r]
    return [[q[k][i] for k in range(n)] for i in range(4)]


def _gauss(v, sig):
    """a Gaussian low-pass of a per-frame series, the ends held (a shot starts and ends on its own pose)"""
    r = max(1, int(3 * sig)); w = [math.exp(-0.5 * (k / sig) ** 2) for k in range(-r, r + 1)]
    n = len(v); out = []
    for i in range(n):
        acc = tw = 0.0
        for k, wk in zip(range(-r, r + 1), w):
            j = min(n - 1, max(0, i + k)); acc += wk * v[j]; tw += wk
        out.append(acc / tw)
    return out


def _fcurves(action):
    """every fcurve of an action, legacy or slotted (Blender 5)"""
    if hasattr(action, 'fcurves'): return list(action.fcurves)
    out = []
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags: out.extend(cb.fcurves)
    return out


def syllables(t0, t1, seed=0, rate=4.3, energy=1.0):
    """a spoken line's syllables: [(t, dur, open, stressed)], in phrases of 3-7 with a breath (0.22-0.4 s, mouth shut)
    between, each syllable 0.7-1.35 of 1/rate long and its own size, the phrase's stressed one bigger. (The acting
    clip's flap was every 0.07 s, all one size: caaleb, 2026-11-13, "a bit of a dr.Katz effect".)"""
    import random
    rnd = random.Random(seed)
    syl, t = [], t0
    while t < t1 - 0.15:
        n = rnd.randint(3, 7); stress = rnd.randint(0, n - 1)
        for i in range(n):
            if t >= t1 - 0.15: break
            d = (1.0 / rate) * rnd.uniform(0.7, 1.35)
            v = rnd.uniform(0.28, 0.55) * energy + (0.2 if i == stress else 0.0)
            syl.append((t, min(d, t1 - t), min(0.85, v), i == stress))
            t += d
        t += rnd.uniform(0.22, 0.4)
    return syl


def load(sc):
    return Data(sc)


def arm_bend(data, f0, f1, step=4):
    """MEASURED: the angle between upper arm and forearm, both arms, over frames (0 = straight)"""
    worst = 0.0; tot = 0.0; n = 0
    for f in range(f0, f1 + 1, step):
        data.sc.frame_set(f); M = data.arm.matrix_world
        for s in 'LR':
            A, Fo = data.pb[f'arm.{s}'], data.pb[f'fore.{s}']
            u = (M @ A.tail - M @ A.head).normalized(); v = (M @ Fo.tail - M @ Fo.head).normalized()
            a = math.degrees(math.acos(max(-1.0, min(1.0, u.dot(v))))); worst = max(worst, a); tot += a; n += 1
    return round(worst, 1), round(tot / max(1, n), 1)
