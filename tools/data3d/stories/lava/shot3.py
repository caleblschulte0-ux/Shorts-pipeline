"""BEAT 3: "So when the lava came, it hit the wall, and the wall held."

ONE LENS ALONG THE WALL (the coordinator, 2026-11-29, after the finished video's judge -- "lava piles up and stops
against the wall on one side, the town's houses untouched on the other" -- and seven blocked pre-flight sheets: "lens
on/just above the crest looking ALONG the wall ... The four stills differ by the LAVA"). The lens stands on the crest
behind him and looks down the wall's length: the wall runs from the bottom of the frame away up its middle; on the left
is the lava field at its foot, on the right the town's houses, a metre lower, never touched. Data stands on the crest in
front of the lens, on its town side, braced with both hands on a boulder on the lip, looking down at the lava. The
glowing front comes across the field; it hits the face below him in a burst of steam; it builds up bright against the
face, part-way up it; it stops and crusts dark, its cracks still glowing, and he throws his arms wide to us."""

S3_H = 4.4                     # the wall (as built in the works beat)
S3_CREST = 1.6
S3_BASE = 6.4
S3_FOOT = -S3_BASE / 2         # the outer face's foot (y); the lava field is y < this
S3_X0, S3_X1 = -52.0, 12.0     # how far the wall runs (x): from far down its length to past the lens
S3_P0 = (0.0, -0.3)            # where he stands: on the crest's outer half
S3_CAM = (1.3, -0.3, 0.85)       # the lens: on the crest's outer edge in front of him, just over his head
S3_YAW, S3_PITCH = -6.0, 13.0  # where it looks: along the wall's length (a touch to the town side), tipped down
S3_LENS = 24.0
S3_FX0, S3_FX1 = 6.0, -30.0     # the flow's front along the face (x): from past the lens, beside him, to far down the wall
S3_HOUSE_Y = (4.75, 10.6)       # the town's two rows of houses (y of their middles)
S3_ROAD_Y = 7.65               # the town's street between them


def s3_face_z(y):
    """the outer face's height at y (between the foot and the crest's outer edge)"""
    y0, y1 = -S3_BASE / 2, -S3_CREST / 2 - 0.1
    return S3_H * 0.97 * max(0.0, min(1.0, (y - y0) / (y1 - y0)))


def s3_ground_z(x, y):
    """the black lava field outside the wall; inside, the town's ground a metre lower"""
    if y > 0.5: return 0.08 * lw_fbm(x * 0.3, y * 0.3, 19) - 1.0 * ease(max(0.0, min(1.0, (y - 3.1) / 1.2)))
    return 0.2 + 0.07 * lw_fbm(x * 0.3, y * 0.3, 19)


def s3_front_y(x):
    """where the flow's front comes to rest along the wall: up the foot of the outer face, lobed"""
    return S3_FOOT + 0.55 + 0.22 * math.sin(0.61 * x + 0.4) + 0.12 * math.sin(1.73 * x)


def place_wall_crest():
    """THE WALL FROM ITS CREST: the black lava field outside it, the wall running away from the lens, the town's two rows
    of tin houses and its street inside it, a metre lower."""
    lw_grid("lava field ground", S3_X0 - 14, S3_X1 + 10, -50, 30, 120, 110, s3_ground_z,
            ph_mat("aerial_rocks_02", scale=1.4, tint="#4E4A45", name="lava field rock ground"))   # REAL rock (Poly Haven)
    px, py = S3_P0
    clear = lambda x, y: abs(x - px) < 0.55 and abs(y - py) < 0.5          # his footing and the lip he packs: no loose stones
    wall = earth_wall("earth wall", [(x, 0.0) for x in range(int(S3_X0), int(S3_X1) + 1, 2)], h=S3_H, crest=S3_CREST, base=S3_BASE, seed=8,
                      clear=clear)
    off = lambda x, y: y > S3_FOOT - 0.3
    lava_rock("lava field rock", 160, (S3_X0, S3_X1, -30, S3_FOOT - 0.3), s3_ground_z, seed=9, r=(0.1, 0.35), moss=0.0, avoid=off)
    lava_rock("wall face rock", 260, (-30, S3_X1, S3_FOOT + 0.1, -1.0), lambda x, y: max(s3_ground_z(x, y), s3_face_z(y)), seed=27,
              r=(0.08, 0.24), moss=0.0, avoid=lambda x, y: abs(x - px) < 0.6 and y > -1.4)      # the black rock it is built of, on its face
    lava_rock("wall face boulder", 320, (-7.0, 2.5, S3_FOOT + 0.3, -1.0), lambda x, y: max(s3_ground_z(x, y), s3_face_z(y)), seed=29,
              r=(0.12, 0.3), moss=0.0, avoid=lambda x, y: abs(x - px) < 0.6 and y > -1.4)      # (s3Q EMPTY 23%: the face under the close lens read as a smooth slope) its boulders, near the lens
    # the town inside it: its street and two rows of painted tin houses facing the wall, untouched
    K.box("town street", ((S3_X0 + S3_X1) / 2, S3_ROAD_Y, -0.97), (S3_X1 - S3_X0, 2.3, 0.06),
          ph_mat("asphalt_02", scale=1.6, tint="#55575B", name="town street asphalt"), bev=0.0)
    houses = []
    for row, hy in enumerate(S3_HOUSE_Y):
        x = -2.5 - 1.7 * row; k = 0
        while x > S3_X0 + 8:
            w = 3.4 + 0.5 * math.sin(2.1 * k + row); d = 2.9
            hs = town_house(f"town house {row}_{k}", (x, hy, s3_ground_z(x, hy)), yaw=0.0 if row == 0 else math.pi, w=w, d=d, storeys=1 + ((k + row) % 3 == 0),
                            roof=ROOFS[(k + 3 * row) % len(ROOFS)], wall=WALLS[(2 * k + row) % len(WALLS)], base=0.3, seed=20 + k + 9 * row)
            houses.append(hs); x -= w + 1.4; k += 1
    lw_steam("eruption smoke", (-120.0, -16.0, -6.0), w=16.0, h=34.0, seed=3.3, col=(0.3, 0.29, 0.3), dens=2.5, lean=(0.3, 0.1), rise=1.2, t_end=DUR + 1.0)   # (s3O EMPTY 28%: a bare sky) the eruption's plume down the field, where the flow came from
    def light():
        k = iceland_light(sun_elev=28, sun_az=-120, sun=3.0, sky=0.45, haze=1.3)
        ph_sky("kloofendal_48d_partly_cloudy_puresky", strength=0.6, rot=math.radians(200))     # a REAL sky with cloud in it (Poly Haven)
        return k
    return dict(light=light, wall=wall, houses=houses)


def shot3():
    """THE WALL HOLDS. See the module's head."""
    W = lw_win
    TS = [f_ * DUR for f_ in (0.08, 0.38, 0.68, 0.98)]
    T_HIT = 0.85                                             # the front hits the face (still 1: coming; still 2: the steam burst)
    T_FULL = TS[2] - 0.1                                     # built up part-way up the face by still 3
    T_STOP = T_FULL; T_DARK = TS[3] - 0.15                   # then it stops and crusts dark by still 4
    T_LET = 2.3; T_UP = 2.55                                 # he comes up off the boulder and throws his arms wide
    P = place_wall_crest()
    light = P["light"]
    X0, Y0 = S3_P0
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    hit = sc.ray_cast(dg, Vector((X0, Y0, S3_H + 3.0)), Vector((0, 0, -1)))
    Z0 = (hit[1].z if hit[0] else S3_H) + 0.01
    data = load_data()
    CAM0 = Vector((X0 + S3_CAM[0], Y0 + S3_CAM[1], Z0 + S3_CAM[2]))
    ya, pa = math.radians(S3_YAW), math.radians(S3_PITCH)
    LOOK0 = CAM0 + 10.0 * Vector((-math.cos(ya) * math.cos(pa), -math.sin(ya) * math.cos(pa), -math.sin(pa)))
    to_cam = Vector((CAM0.x - X0, CAM0.y - Y0, 0)).normalized()
    FACE = Vector((math.cos(math.radians(17)), math.sin(math.radians(17)), 0))   # chest to us, a little round to his boulder
    YAW = math.atan2(FACE.x, -FACE.y)
    data.place(X0, Y0, math.degrees(YAW))
    data.arm.location.z = Z0
    kit = hard_hat(data)
    fw = Vector((math.sin(YAW), -math.cos(YAW), 0)); right = Vector((math.cos(YAW), math.sin(YAW), 0))
    BASE = Vector((X0, Y0, Z0))
    # ---- the boulder he braces on: a real scanned one (Poly Haven), hip high, on the lip in front of him
    sc.frame_set(1); bpy.context.view_layer.update()
    B0 = BASE + Vector((0.15, 0.16, 0))                          # in front of him on the town side: clear of his legs from the lens
    bo = ph_model("boulder_01", (B0.x, B0.y, Z0), rot=(0.05, -0.08, 1.1), name="brace boulder")
    bpy.context.view_layer.update()
    ms = [c for c in bo.children_recursive if c.type == 'MESH']
    pts = [c.matrix_world @ Vector(b) for c in ms for b in c.bound_box]
    span = max(max(q.x for q in pts) - min(q.x for q in pts), max(q.y for q in pts) - min(q.y for q in pts), 1e-3)
    hgt = max(q.z for q in pts) - min(q.z for q in pts)
    s_ = 0.34 / span; sz = 0.4 / max(hgt * s_, 1e-3)
    bo.scale = (s_, s_, s_ * sz)
    bpy.context.view_layer.update()
    zmin = min((c.matrix_world @ Vector(b)).z for c in ms for b in c.bound_box)
    bo.location.z += Z0 - zmin - 0.03                        # sat into the crest, never perched on it
    bpy.context.view_layer.update()
    vs = [c.matrix_world @ v.co for c in ms for v in c.data.vertices]
    tops = {}
    for sd, sg in (("L", -1), ("R", 1)):
        want = B0 + right * (sg * 0.08) - (B0 - BASE).normalized() * 0.05
        ztop = max(q.z for q in vs)
        up_ = [q for q in vs if q.z > ztop - 0.1]
        v_ = max((q for q in up_ if (Vector((q.x, q.y, 0)) - Vector((want.x, want.y, 0))).length < 0.06), key=lambda q: q.z,
                 default=min(up_, key=lambda q: (Vector((q.x, q.y, 0)) - Vector((want.x, want.y, 0))).length))   # a point ON the boulder's own top, his hand's width apart
        tops[sd] = v_ + Vector((0, 0, 0.02))
    print("S3 boulder top", tuple(round(v, 2) for v in (tops["L"] - BASE)), tuple(round(v, 2) for v in (tops["R"] - BASE)), flush=True)
    clear = lambda x, y: (Vector((x, y, 0)) - Vector((X0, Y0, 0))).length < 0.5 or (Vector((x, y, 0)) - Vector((B0.x, B0.y, 0))).length < 0.4
    lava_rock("crest gravel", 520, (-5.0, X0 + 3.0, -0.75, 0.75), lambda x, y: S3_H + 0.02, seed=41, r=(0.025, 0.07), moss=0.0, avoid=clear)
    # ---- the flow: a broad sheet of lava across the field, its front coming in and hitting the whole face
    out = []
    for k in range(60):
        x = S3_FX0 + (S3_FX1 - S3_FX0) * k / 59
        out.append((x, s3_front_y(x)))
    out += [(S3_FX1 - 3.0, -12.0), (S3_FX1 - 5.0, -42.0), (S3_FX0 - 4.0, -42.0), (S3_FX0 + 1.5, -11.0)]
    sgn = sum(out[i][0] * out[(i + 1) % len(out)][1] - out[(i + 1) % len(out)][0] * out[i][1] for i in range(len(out)))
    if sgn < 0: out.reverse()
    lm = lava_mat("lava river", heat=2.2, scale=6.0, fresh=0.3)
    river = lava("lava river", out, z=0.0, thick=0.4, m=lm, seed=7, lumpy=0.22, n=80)
    home = Vector(river.location); RUN = 8.0                 # still 1: its front a few metres out from the face
    for f in range(1, NF + 8):
        t = (f - 1) / FPS; u = min(1.0, max(0.0, (t + 0.6) / (T_HIT + 0.6))); back = RUN * (1 - u) ** 1.1
        river.location = (home.x, home.y - back, 0.16); river.keyframe_insert("location", frame=f)
    lava_flow_key(lm, 0.0, DUR + 0.5, 0.25, axis=1)
    # it builds up against the face: a bank of the same lava rising part-way up it, from the hit to still 3
    bank = [(S3_FX0 + 0.5 + (S3_FX1 - S3_FX0 - 0.5) * k / 40, S3_FOOT - 0.6) for k in range(41)]
    bank += [(x, S3_FOOT + 1.5) for x, _y in reversed(bank)]
    sgn = sum(bank[i][0] * bank[(i + 1) % len(bank)][1] - bank[(i + 1) % len(bank)][0] * bank[i][1] for i in range(len(bank)))
    if sgn < 0: bank.reverse()
    heap = lava("lava bank", bank, z=0.0, thick=0.5, m=lm, seed=9, lumpy=0.3, n=60)
    hh = Vector(heap.location)
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        heap.location = (hh.x, hh.y, -1.6 + 3.6 * W(t, T_HIT, T_FULL - T_HIT)); heap.keyframe_insert("location", frame=f)
    # broken crust plates tip up against the face along its front as it hits
    cm_ = lava_mat("lava crust block", heat=1.4, scale=1.6, fresh=0.0); rb = lw_random.Random(23); fb = []
    for k in range(110):
        x_ = rb.uniform(S3_FX1 + 1.0, S3_FX0 - 0.5); o_ = lw_block("front crust", (0, 0, -6), rb.uniform(0.12, 0.3), cm_, rb, squash=0.55)
        fb.append((o_, x_, rb.uniform(-0.4, 0.4), rb.uniform(-0.4, 0.4), rb.uniform(0, 6.3), rb.uniform(0.0, 0.3)))
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        lift = 1.6 * W(t, T_HIT, T_FULL - T_HIT)
        for o_, x_, dy_, tilt, spin, lag in fb:
            on = t >= T_HIT - 0.05 + lag * 0.5; buck = W(t, T_HIT + lag, 0.5)
            y_ = s3_front_y(x_) - 0.5 + dy_ * (1 - 0.5 * buck)
            o_.location = (x_, y_, (s3_face_z(y_) + 0.1 + 0.15 * buck + lift) if on else -6.0)     # riding the lava as it builds, never thrown
            o_.rotation_euler = (tilt + 1.0 * buck, 0.5 * buck * dy_, spin)
            o_.keyframe_insert("location", frame=f); o_.keyframe_insert("rotation_euler", frame=f)
    heat = lm.node_tree.nodes["lava heat"].inputs[1]; heat_c = cm_.node_tree.nodes["lava heat"].inputs[1]
    for f in range(1, NF + 8, 2):                           # stopped, it crusts over: its seams go dark, its cracks still glow
        t = (f - 1) / FPS; cool = 1 - 0.85 * W(t, T_STOP, T_DARK - T_STOP)
        heat.default_value = 2.4 * (1 + 0.6 * lw_kick(t - T_HIT, 0.35)) * cool; heat.keyframe_insert("default_value", frame=f)
        heat_c.default_value = 1.5 * cool; heat_c.keyframe_insert("default_value", frame=f)
    glows = [(lw_point(f"lava front glow {k_}", (x_, S3_FOOT - 0.6, 1.0), 0.0, col=(1.0, 0.42, 0.1), r=0.4), 90.0) for k_, x_ in enumerate(range(-26, 5, 3))]
    steam = [lw_steam(f"front steam {k_}", (x_, S3_FOOT + 0.4, 0.8), w=1.6, h=3.6, seed=8.5 + k_, col=(0.96, 0.96, 0.96), dens=1.4, lean=(0.1, 0.25), rise=1.6,
                      keys=[(T_HIT - 0.1, 0.0), (T_HIT + 0.3, 1.0), (T_HIT + 1.0, 0.35), (DUR + 1.0, 0.25)], t_end=DUR + 1.0) for k_, x_ in enumerate((-9.0, -14.0, -20.0))]
    try:
        gc = bpy.data.collections.new("glow receivers"); bpy.context.scene.collection.children.link(gc)
        for o_ in [river, heap] + [b[0] for b in fb]: gc.objects.link(o_)
        for co_ in gc.collection_objects: co_.light_linking.link_state = 'EXCLUDE'
        for l_, _e in glows: l_.light_linking.receiver_collection = gc
    except Exception as e_:
        print("S3 light linking unavailable:", e_, flush=True)
    for f in range(1, NF + 8, 2):
        t = (f - 1) / FPS
        for l_, e_ in glows:
            l_.data.energy = e_ * (0.25 + 0.75 * W(t, T_HIT - 0.25, 0.4)) * (1 - 0.8 * W(t, T_STOP, T_DARK - T_STOP)); l_.data.keyframe_insert("energy", frame=f)
    # ---- him: braced on the boulder, looking down at the lava; the hit jolts him; he slaps the boulder as it
    # builds up; it stops; he steps off the boulder toward us and throws his arms wide
    LAVA_AT = Vector((X0 + 3.0, S3_FOOT - 0.3, 1.2))           # the lava below him on his left, at the face's foot
    T_STEP0, T_STEP1 = T_LET, T_LET + 0.5                    # he steps off the boulder, toward us (real steps)
    STEP = Vector((CAM0.x - X0, CAM0.y - Y0, 0)).normalized()
    YAW_W = math.atan2(STEP.x, -STEP.y)
    STEP = STEP * 0.24
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        j = lw_kick(t - T_HIT, 0.2)
        z_ = -0.04 * j - 0.03 * lw_kick(t - 1.15, 0.24) - 0.05 * (1 - W(t, T_LET, 0.3)) + 0.03 * lw_kick(t - T_UP - 0.1, 0.22)
        p_ = BASE + Vector((0, 0, z_)) + fw * (-0.015 * j + 0.03 * W(t, 0.1, 0.6)) + right * (0.04 * math.sin(math.pi * W(t, 1.25, 0.8)) - 0.04 * math.sin(math.pi * W(t, 0.15, 0.7)))
        u_ = W(t, T_STEP0, T_STEP1 - T_STEP0)
        p_ = p_ + STEP * u_ + Vector((0, 0, 0.012 * math.sin(math.pi * u_)))
        data._kobj(t, loc=tuple(p_), rot=YAW + (YAW_W - YAW) * u_)
        if t <= T_STEP0 or t >= T_STEP1: data._plant_feet_here(t, lift=(Z0, Z0))
    # the step itself: left foot then right, each lifted and set down on the crest, never sliding
    ank = {}
    for tt in (T_STEP0, T_STEP1):
        sc.frame_set(F(tt)); bpy.context.view_layer.update(); M_ = data.arm.matrix_world
        for sd in "LR":
            a_ = M_ @ data.J[sd]['an']; a_.z = data.J[sd]['an'].z * 0.2 + Z0; ank[(sd, tt)] = a_
    half = (T_STEP1 - T_STEP0) / 2
    for f in range(F(T_STEP0) + 1, F(T_STEP1)):
        t = (f - 1) / FPS
        for sd, t0_ in (("L", T_STEP0), ("R", T_STEP0 + half)):
            u = min(1.0, max(0.0, (t - t0_) / half))
            a_ = ank[(sd, T_STEP0)].lerp(ank[(sd, T_STEP1)], ease(u)) + Vector((0, 0, 0.03 * math.sin(math.pi * u)))
            data._leg_ik(sd, a_, t)
    lw_layer(data, "spine", lambda t: ((8 + 9 * W(t, 0.05, 0.7) + 6 * W(t, T_HIT, 0.3) + 6 * lw_kick(t - T_HIT, 0.2) - 6 * W(t, T_STOP, 0.4)) * (1 - 0.7 * W(t, T_LET, 0.35)), 0, 0), 0, DUR + 0.6)
    data.look_at(LAVA_AT + Vector((-0.5, -3.0, -0.8)), 0.0, max_yaw=60, max_pitch=26, blend=0.0)      # 1 down at the front coming
    data.look_at(LAVA_AT + Vector((0.0, -1.5, -0.5)), 0.45, max_yaw=60, max_pitch=26, blend=0.3)
    data.look_at(LAVA_AT, T_HIT - 0.15, max_yaw=60, max_pitch=26, blend=0.2)                           # 2, 3 down at it hitting, building
    data.look_at(CAM0, T_LET + 0.05, max_yaw=60, max_pitch=35, blend=0.4)                              # 4 round to us (s3f2: turning his chest while both hands were still on the boulder threw the left arm out of reach)
    data.expression("worried", 0.0, T_HIT, blend=0.12)
    data.expression("determined", T_HIT, T_LET - 0.1, blend=0.12)
    data.expression("happy", T_LET - 0.1, DUR + 1.0, blend=0.25)
    for sd in "LR":
        up = (lambda t: 0.0) if sd == "L" else (lambda t: math.sin(math.pi * W(t, 1.15, 0.65)))      # his right hand lifts and slaps down on the boulder as it builds
        data.reach(sd, (lambda t, sd=sd, up=up: tops[sd] + Vector((0, 0, 0.11 * up(t))) - (B0 - BASE).normalized() * (0.05 * up(t))), 0.0, T_LET, lead=0.05, back=None, elbow_out=0.7)
    for sd in "LR":                                          # then his arms thrown wide, out to his sides at his shoulders
        sg = -1 if sd == "L" else 1
        sc.frame_set(F(T_UP + 0.5)); bpy.context.view_layer.update()
        sh_ = data.arm.matrix_world @ data.pb[f"arm.{sd}"].head
        rt_ = Vector((math.cos(YAW_W), math.sin(YAW_W), 0)); fw_ = Vector((rt_.y, -rt_.x, 0))
        mid = sh_ + rt_ * (sg * 0.05) + fw_ * 0.16 + Vector((0, 0, -0.1))       # up off the boulder in front of his chest, each hand on its own side
        wide = sh_ + rt_ * (sg * 0.11) + fw_ * 0.14 + Vector((0, 0, 0.02))      # then wide open to us
        data.reach(sd, (lambda t, mid=mid: mid), T_LET + 0.25, T_LET + 0.3, lead=0.25, back=None, elbow_out=0.5)
        data.reach(sd, (lambda t, wide=wide: wide), T_LET + 0.75, DUR + 1.0, lead=0.45, back=None, elbow_out=0.4)
    data.perform("happy", T_UP, hold=DUR - T_UP + 0.6, arms=False)
    data.finish()
    cam = K.camera(tuple(CAM0), tuple(LOOK0), lens=S3_LENS, fstop=11.0)
    def cam_at(t):
        return CAM0, LOOK0, data.pos() + Vector((0, 0, 0.5))          # LOCKED
    lw_cut(cam, cam_at, cam_at, -1.0, -1.0, S3_LENS, S3_LENS)
    print("S3 CAM", tuple(round(v, 2) for v in CAM0), "data", tuple(round(v, 2) for v in data.pos()), "Z0", round(Z0, 2), "stills", [round(t, 2) for t in TS], flush=True)
    return dict(lanes=[], kiosks=[], place="wall_crest", light=light, data=data, rest=1, grips=("brace boulder",), cutaway=None,
                boxes=[],
                conseq=[("the lava comes across the field and hits the wall's outer face, building up part-way up it", lambda: [river, heap] + [b[0] for b in fb], T_HIT - 0.4, T_FULL, {"whole": False}),
                        ("it stops against the wall and its crust goes dark", lambda: [river, heap], T_STOP, DUR, {"whole": False})])
