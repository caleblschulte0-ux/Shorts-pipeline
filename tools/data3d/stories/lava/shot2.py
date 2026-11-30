"""BEAT 2: "So Iceland built a wall of rock taller than a house."

THE WALL RISES (the coordinator, 2026-11-29, after the cab sheets were blocked at pre-flight -- "his hand does not
clearly grip a joystick", "the boom and bucket vanish in stills 2-4": "the four stills must differ by the WALL's height
(low row, half, above the house roofline), with the bucket in frame tipping rock on that same wall in every still ...
If the cab pose cannot be read, put him standing beside the digger holding a remote/lever box"). One locked lens, three
props: the wall, the house, the digger. Data stands in the yard in the foreground holding the digger's remote box in
both hands, facing us. Behind him a big yellow digger stands beside a painted tin house whose back is right against the
wall, and on every still its bucket is up over that same wall tipping rock onto its crest: the wall is a low row, then
up to the eaves, then over the ridge, then finished well over the roof. Between the tips he glances round at it; at the
end he grins at us."""

S2_H = 4.4                     # the finished wall (beat 3's S3_H)
S2_CREST = 1.2
S2_BASE = 3.6                  # a steep heaped face, so its top stands close over the house's back
S2_WY = -9.0                   # the wall's crest (y), behind the house
S2_HOUSE = (2.15, -5.9, 3.2, 2.6)     # centre x, y, width (x), depth (y): its back on the wall's foot (y -7.2)
S2_TOPS = (1.0, 1.6, 2.9, 4.4)  # the wall's height on the four stills: a low row (s2y: 0.7 hid behind the digger's tracks), the eaves (1.6), over the ridge (2.7), finished (beat 3's)
S2_DIG = (-1.7, -5.3)          # the digger's side of the yard (x, y): it stands on the line from here to the tip
S2_TIP = (-0.45, -8.75)        # where its bucket tips (x, y): over the wall's crest, just left of the house
S2_SCALE = 1.6                 # a full-size digger: its bucket reaches over the finished wall
S2_REACH = 3.5                 # its tracks' centre to the tip (m)
S2_DATA = (0.15, 3.25)         # him, in the yard in front of it all (s2y CLOSE: 0.24 of the frame: nearer the lens)
S2_CAM = (0.0, 4.15, 1.05)     # the lens: in the yard behind him, a little over his head
S2_LOOK = (0.0, -5.85, -1.45)  # tipped down: him whole in the foreground, the wall from its foot to its top over his head
S2_LENS = 21.0                 # wide enough for the house, the whole digger and its bucket over the finished wall


def s2_ground_z(x, y):
    """the town's ground (y > 0); the black field beyond the wall"""
    if y > 0.0: return 0.04 + 0.05 * lw_fbm(x * 0.3, y * 0.3, 19)
    return 0.06 + 0.06 * lw_fbm(x * 0.3, y * 0.3, 19)


S2_X_IN, S2_X_OUT, S2_BEND = 3.0, -1.0, 2.0     # the straight stretch (x) and the radius it curves away on at both ends (s2y: the right end still ran to the frame's edge)


def s2_wall_path():
    """the stretch being built (coordinator, after s2w's pre-flight "the rock wall runs off both edges"): straight
    behind the house and the digger, curving away from us at both ends, each end inside the frame"""
    pts = []
    for k in range(8):                                   # the left-of-frame end: curving in from behind the house
        ph = math.radians(20 + 70 * k / 8); pts.append((S2_X_IN + S2_BEND * math.cos(ph), S2_WY - S2_BEND + S2_BEND * math.sin(ph)))
    x = S2_X_IN
    while x > S2_X_OUT:
        pts.append((x, S2_WY)); x -= 0.5
    for k in range(9):                                   # the right-of-frame end: curving away behind the digger
        ph = math.radians(90 + 70 * k / 8); pts.append((S2_X_OUT + S2_BEND * math.cos(ph), S2_WY - S2_BEND + S2_BEND * math.sin(ph)))
    return pts


def s2_wall_ends(root, m, rnd):
    """each end of the stretch tapers into a heap of its own rubble, from the crest down to the ground, never a cut face"""
    path = s2_wall_path()
    for (e, b_) in ((path[0], path[1]), (path[-1], path[-2])):
        E = Vector((e[0], e[1], 0)); T = (E - Vector((b_[0], b_[1], 0))).normalized(); N = Vector((-T.y, T.x, 0))
        L_ = 2.4
        for k in range(230):
            s_ = rnd.uniform(-0.3, L_); hs = S2_H * max(0.0, 1 - max(0.0, s_) / L_) ** 1.15
            half = max(0.3, S2_BASE / 2 * (1 - 0.55 * max(0.0, s_) / L_)); u = rnd.uniform(-1, 1)
            z = hs * (1 - abs(u) ** 1.6) - 0.1; r_ = rnd.uniform(0.2, 0.5)
            if z < -0.2: continue
            bo = lw_block("wall end rubble", (0, 0, 0), r_, m, rnd, squash=0.75); bo.parent = root
            bo.location = E + T * s_ + N * (u * half) + Vector((0, 0, max(0.0, z)))


def place_wall_works():
    """THE WALL GOING UP BEHIND THE TOWN: the dark volcanic ground and yard stones, the wall running across behind one
    painted tin house (its back on the wall's foot)."""
    lw_grid("lava field ground", -60, 60, -60, 0.6, 90, 70, s2_ground_z, ph_mat("aerial_rocks_02", scale=1.4, tint="#4E4A45", name="lava field rock ground"))
    lw_grid("town ground", -40, 40, 0.0, 30, 80, 40, s2_ground_z, ph_mat("aerial_rocks_02", scale=1.4, tint="#5A5650", name="town ground rock"))
    hx, hy, hw, hd = S2_HOUSE
    in_house = lambda x, y: abs(x - hx) < hw / 2 + 0.3 and abs(y - hy) < hd / 2 + 0.3
    in_dig = lambda x, y: (x - S2_DIG[0]) ** 2 + (y - S2_DIG[1]) ** 2 < 2.6 ** 2
    in_him = lambda x, y: (x - S2_DATA[0]) ** 2 + (y - S2_DATA[1]) ** 2 < 0.6 ** 2
    lava_rock("town yard stones", 700, (-5.0, 6.0, -7.0, 5.0), lambda x, y: s2_ground_z(x, y) + 0.02, seed=78, r=(0.03, 0.12), moss=0.0,
              avoid=lambda x, y: in_house(x, y) or in_dig(x, y) or in_him(x, y))
    lava_rock("near yard stones", 260, (-2.2, 2.8, 3.25, 4.8), lambda x, y: s2_ground_z(x, y) + 0.02, seed=79, r=(0.04, 0.14), moss=0.0,
              avoid=lambda x, y: in_him(x, y))            # (s2r EMPTY 24%: bare ground right in front of the lens)
    lava_rock("mid yard stones", 320, (-3.0, 3.2, -4.0, 2.4), lambda x, y: s2_ground_z(x, y) + 0.02, seed=80, r=(0.05, 0.16), moss=0.0,
              avoid=lambda x, y: in_house(x, y) or in_dig(x, y) or in_him(x, y))     # (s2s EMPTY 24%: the yard behind him read bare)
    wall = earth_wall("earth wall", s2_wall_path(), h=S2_H, crest=S2_CREST, base=S2_BASE, seed=8)
    for m_ in [bpy.data.materials.get("wall rock"), bpy.data.materials.get("wall heaped rock")]:      # (r2zd pre-flight: "the wall a flat dark slab") a grey basalt, sunlit
        if m_ and m_.use_nodes:
            for n_ in m_.node_tree.nodes:
                if n_.bl_idname == "ShaderNodeMix" and n_.blend_type == 'MULTIPLY': n_.inputs[7].default_value = (*K.lin("#8E877E"), 1)
    house = town_house("town house by the wall", (hx, hy, s2_ground_z(hx, hy)), yaw=math.pi, w=hw, d=hd, storeys=1, base=0.3, pitch=40, roof="#B8352B", wall="#E9D9A2", seed=5)
    bpy.context.view_layer.update()
    for o in house["root"].children_recursive:                 # (r3d pre-flight BROKEN: "a dark vertical rod": its downpipes)
        if "downpipe" in o.name: o.hide_render = True; o.hide_viewport = True
    def light():
        k = iceland_light(sun_elev=30, sun_az=160, sun=3.2, sky=0.45, haze=1.2)
        bg = ph_sky("kloofendal_48d_partly_cloudy_puresky", strength=0.6, rot=math.radians(185))
        nt = sc.world.node_tree; env = next(n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT')
        hs = nt.nodes.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = 0.45; hs.inputs["Value"].default_value = 1.05
        nt.links.new(env.outputs["Color"], hs.inputs["Color"]); nt.links.new(hs.outputs["Color"], bg.inputs["Color"])
        return k
    return dict(light=light, wall=wall, house=house)


def shot2():
    """THE WALL RISES. See the module's head."""
    W = lw_win
    TS = [f_ * DUR for f_ in (0.08, 0.38, 0.68, 0.98)]
    P = place_wall_works()
    light = P["light"]; wall = P["wall"]
    def top(t):
        if t <= TS[0]: return S2_TOPS[0]
        for k in range(3):
            if t <= TS[k + 1]: return S2_TOPS[k] + (S2_TOPS[k + 1] - S2_TOPS[k]) * W(t, TS[k] + 0.25, TS[k + 1] - TS[k] - 0.45)
        return S2_TOPS[3]
    # rubble on the crest and boulders proud of the town face (r3d/r4a: "a flat slab edge", "a flat textured backdrop")
    crest_m = lw_noise("crest rubble", "#3A3633", "#8E877E", scale=10, rough=0.95, bump=0.9, detail=10)
    rr = lw_random.Random(31)
    for k in range(240):
        x = rr.uniform(S2_X_OUT, S2_X_IN); y = rr.uniform(S2_WY - S2_CREST / 2, S2_WY + S2_CREST / 2); r_ = rr.uniform(0.16, 0.36)
        bo = lw_block(f"crest rubble {k}", (0, 0, 0), r_, crest_m, rr, squash=0.75); bo.parent = wall["root"]; bo.location = (x, y, S2_H + r_ * 0.35)
    fh = S2_H * 0.97; foot = S2_WY + S2_BASE / 2; run = S2_BASE / 2 - S2_CREST / 2 - 0.1
    nrm_ = Vector((0.0, fh, run)).normalized()
    for k in range(300):
        x = rr.uniform(S2_X_OUT, S2_X_IN); z = rr.uniform(0.3, fh - 0.15); r_ = rr.uniform(0.14, 0.36)
        q = Vector((x, foot - run * z / fh, z)) + nrm_ * r_ * 0.35
        bo = lw_block(f"wall face boulder {k}", (0, 0, 0), r_, crest_m, rr, squash=0.7); bo.parent = wall["root"]; bo.location = q
    s2_wall_ends(wall["root"], crest_m, rr)
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        wall["root"].location = (0, 0, top(t) - S2_H); wall["root"].keyframe_insert("location", frame=f)
    # ---- the digger: its arm over the wall's crest. Its kit is posed when built, so each arm pose is its own digger
    # shown for its moment: on each still its bucket tips at the crest's height then; between, it curls up and back
    S = S2_SCALE
    tip = Vector((S2_TIP[0], S2_TIP[1], 0.0)); d0 = Vector((S2_DIG[0], S2_DIG[1], 0.0))
    F_ = (tip - d0).normalized(); RT = Vector((-F_.y, F_.x, 0.0))
    th = math.atan2(F_.x, -F_.y)
    base = tip - F_ * S2_REACH
    gz = s2_ground_z(base.x, base.y)
    hz = 0.59; AY, AZ = -0.5, hz + 0.3; L1, L2 = 1.75, 1.05
    def solve(h):
        """boom and stick (deg) that put the bucket's pin over the crest at height h (m)"""
        fwd = S2_REACH / S + AY; zz = (h + 0.55 - gz) / S - AZ
        d = min(L1 + L2 - 1e-3, math.hypot(fwd, zz))
        a = math.atan2(zz, fwd) + math.acos((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))
        bx, bz = L1 * math.cos(a), L1 * math.sin(a)
        b2 = math.atan2(zz - bz, fwd - bx)
        return math.degrees(a), math.degrees(b2 - a)
    POSES = [solve(h) + (80,) for h in S2_TOPS]               # tipping at each still's height
    up = solve(S2_TOPS[3] + 1.2); POSES.append((up[0] + 6, up[1] - 25, -24))     # curled, swung up loaded
    rock_m = lw_noise("loose lava rock", "#141312", "#3E3A36", scale=12, rough=0.95, bump=0.9, detail=10)
    rnd = lw_random.Random(12)
    diggers = []; lips = []
    for k, (boom, stick, bucket) in enumerate(POSES):
        before = set(bpy.data.objects)
        d = FX.digger(name=f"digger {k}", loc=(0, 0, 0), yaw=0.0, slew=0.0, boom=boom, stick=stick, bucket=bucket, lights=False, seed=3)
        d["root"].rotation_euler[2] = th; d["root"].scale = (S, S, S); d["root"].location = (base.x, base.y, gz)
        bpy.context.view_layer.update()
        for o in d["house"].children_recursive:
            if "beacon" in o.name or "work lamp" in o.name: o.hide_render = True; o.hide_viewport = True
        scoop = [o for o in d["bucket"].children_recursive if o.type == 'MESH']
        vs = [o.matrix_world @ v.co for o in scoop for v in o.data.vertices]
        lips.append(min(vs, key=lambda v: v.z) if vs else d["bucket"].matrix_world.translation.copy())
        if k == len(POSES) - 1:
            bt = d["bucket"].matrix_world.translation
            for j in range(3):
                bo = lw_block(f"digger {k} boulder {j}", (bt.x + 0.15 * (j - 1), bt.y, bt.z + 0.1), 0.17, rock_m, rnd, squash=0.8); bo.parent = d["house"]
                bo.matrix_parent_inverse = d["house"].matrix_world.inverted()
        diggers.append([o for o in bpy.data.objects if o not in before])
    # tip at each still, curl up and back between (pose index by time)
    CYC = [(0.0, 0)]
    for k in range(1, 4):
        CYC += [(TS[k - 1] + 0.3, 4), (TS[k] - 0.3, k)]
    def pose_at(t):
        k = 0
        for t_, p_ in CYC:
            if t >= t_: k = p_
        return k
    perm = {o.name for objs in diggers for o in objs if o.hide_render}
    for k, objs in enumerate(diggers):
        prev = None
        for f in range(1, NF + 8):
            t = (f - 1) / FPS; hid = pose_at(t) != k
            if hid != prev:
                for o in objs:
                    o.hide_render = hid or o.name in perm; o.hide_viewport = o.hide_render
                    o.keyframe_insert("hide_render", frame=f); o.keyframe_insert("hide_viewport", frame=f)
                prev = hid
    # the load leaving the bucket on each tip: boulders pour off its lip onto the crest
    G_ = 9.8
    tip_m = lw_noise("tipped rock", "#4A4642", "#8E877E", scale=12, rough=0.95, bump=0.9, detail=10)
    for k in range(4):
        ts = 0.0 if k == 0 else TS[k] - 0.3
        for j in range(8):
            t0 = ts + j * 0.04; life = 0.55
            v_ = F_ * rnd.uniform(0.2, 0.6) + RT * rnd.uniform(-0.4, 0.4)
            bo = lw_block(f"tipped boulder {k}_{j}", (0, 0, 0), rnd.uniform(0.14, 0.24), tip_m, rnd, squash=0.8)
            prev = None
            for f in range(1, NF + 8):
                t = (f - 1) / FPS; tau = t - t0; on = 0.0 <= tau < life
                if on:
                    l0 = lips[k]
                    bo.location = (l0.x + v_.x * tau, l0.y + v_.y * tau, max(top(t) + 0.1, l0.z - 0.5 * G_ * tau * tau))
                    bo.rotation_euler = (3.0 * tau + j, 2.0 * tau, 0.0)
                    bo.keyframe_insert("location", frame=f); bo.keyframe_insert("rotation_euler", frame=f)
                if on != prev:
                    bo.hide_render = not on; bo.hide_viewport = not on
                    bo.keyframe_insert("hide_render", frame=f); bo.keyframe_insert("hide_viewport", frame=f); prev = on
    # ---- him: standing in the yard, the digger's remote box in both hands, facing us
    X0, Y0 = S2_DATA
    Z0 = s2_ground_z(X0, Y0)
    CAM = Vector(S2_CAM); LOOK = Vector(S2_LOOK)
    to_cam = Vector((CAM.x - X0, CAM.y - Y0, 0)).normalized()
    YAW = math.atan2(to_cam.x, -to_cam.y) + math.radians(10)      # chest to us, a little round towards the digger
    data = load_data()
    data.place(X0, Y0, math.degrees(YAW))
    data.arm.location.z = Z0
    kit = hard_hat(data)
    fw = Vector((math.sin(YAW), -math.cos(YAW), 0)); right = Vector((math.cos(YAW), math.sin(YAW), 0))
    sc.frame_set(1); bpy.context.view_layer.update()
    SH = sum(((data.arm.matrix_world @ data.pb[f"arm.{sd}"].head) for sd in "LR"), Vector()) / 2
    box_m = K.mat("digger remote", "#E3A008", rough=0.5)
    stk_m = K.mat("digger remote stick", "#1D1E20", rough=0.6)
    BW = 0.2
    rem = K.empty("digger remote", (0, 0, 0))
    K.box("digger remote box", (0, 0, 0), (BW, 0.11, 0.06), box_m, bev=0.012, parent=rem)
    for sg in (-1, 1):
        K.cyl("digger remote stick", (sg * 0.05, 0.0, 0.055), 0.008, 0.07, stk_m, v=10, parent=rem)
        K.sph("digger remote knob", (sg * 0.05, 0.0, 0.095), 0.014, stk_m, seg=12, ring=8, parent=rem)
    R0 = Vector((SH.x, SH.y, SH.z)) + fw * 0.14 + Vector((0, 0, -0.13))     # at his belly, out in front, in his hands' reach
    # he works it: jabs it up as each load swings up, eases it down as it tips; glances round at the wall between
    def rem_at(t):
        lift = sum(lw_kick(t - (TS[k - 1] + 0.3), 0.22) for k in range(1, 4)) * 0.07
        dip = sum(lw_kick(t - (TS[k] - 0.42), 0.22) for k in range(1, 4)) * 0.05
        up_ = 0.08 * W(t, TS[3] - 0.6, 0.4)                  # at the end he lifts it up to his chest
        return R0 + Vector((0, 0, lift - dip + up_))
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        rem.location = rem_at(t); rem.rotation_euler = (0.25, 0, YAW); rem.keyframe_insert("location", frame=f); rem.keyframe_insert("rotation_euler", frame=f)
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        bob = -0.025 * sum(lw_kick(t - (TS[k] - 0.3), 0.2) for k in range(1, 4))
        sway = 0.09 * math.sin(2 * math.pi * t / 1.6)                  # he shifts his weight foot to foot as he works it
        data._kobj(t, loc=tuple(Vector((X0, Y0, Z0 + bob)) + right * sway), rot=YAW)
        data._plant_feet_here(t, lift=(Z0, Z0))
    lw_layer(data, "spine", lambda t: (4 + 6 * sum(lw_kick(t - (TS[k - 1] + 0.3), 0.22) for k in range(1, 4)) - 9 * W(t, TS[3] - 0.55, 0.35), 0, 0), 0, DUR + 0.6)
    WALLPT = Vector((S2_TIP[0], S2_TIP[1], 2.5))
    for k in range(3):                                         # round at the wall going up between the stills, back to us on each
        data.look_at(WALLPT, TS[k] + 0.25, max_yaw=70, max_pitch=25, blend=0.2)
        data.look_at(CAM, TS[k] + 0.6, max_yaw=60, max_pitch=20, blend=0.2)
    data.look_at(CAM, 0.0, max_yaw=60, max_pitch=20, blend=0.0)
    data.expression("determined", 0.0, TS[3] - 0.45, blend=0.15)
    data.expression("happy", TS[3] - 0.5, DUR + 1.0, blend=0.2)
    data.perform("happy", TS[3] - 0.5, hold=DUR - TS[3] + 1.0, arms=False)      # the grin, mouth open, at us
    for sd in "LR":                                            # his hands ON the box's two ends the whole shot
        sg = -1 if sd == "L" else 1
        on = right * (sg * (BW / 2 + 0.015)) + Vector((0, 0, 0.01))
        data.reach(sd, (lambda t, on=on: rem_at(t) + on), 0.0, DUR + 1.0, lead=0.05, back=None, elbow_out=0.6)
    data.finish()
    cam = K.camera(tuple(CAM), tuple(LOOK), lens=S2_LENS, fstop=11.0)
    def cam_at(t):
        return CAM, LOOK, data.pos() + Vector((0, 0, 0.5))          # LOCKED
    lw_cut(cam, cam_at, cam_at, -1.0, -1.0, S2_LENS, S2_LENS)
    print("S2 data", tuple(round(v, 2) for v in data.pos()), "digger", tuple(round(v, 2) for v in base), "poses", [tuple(round(v, 1) for v in p_) for p_ in POSES],
          "lips", [tuple(round(v, 2) for v in l) for l in lips], flush=True)
    return dict(lanes=[], kiosks=[], place="wall_works", light=light, data=data, rest=1, grips=("digger remote",), cutaway=None,
                boxes=[],
                conseq=[("the digger he works by remote tips rock onto the wall's crest, and the wall behind the house climbs from a low row to well over its roof",
                         lambda: [wall["body"]], TS[0], TS[3], {"whole": False})])
