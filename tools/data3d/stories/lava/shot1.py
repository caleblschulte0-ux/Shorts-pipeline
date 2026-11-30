"""BEAT 1, THE HOOK: "A volcano keeps erupting right beside one Icelandic town, and everyone had to run."

THE WORLD ACTS, A NEW EVENT IN EVERY STILL (coordinator, 2026-11-30, after the s1g pre-flight: "the same event only
bigger ... the fountain reads as soft fire ... nothing around it changes"). One locked lens low in Grindavik's main
street, looking up it to the ridge right behind the last houses; Data near the lens at the left, full body, a suitcase
in his hand. Four events, each leaving its result in the street:
  1 a lava fountain bursts on the ridge behind the houses, the town's GRINDAVIK sign by the road; he turns his head to it, shocked
  2 a bright lava river runs down the ridge toward the far houses; the cars parked down the street pull out, headlights
    on, and stream down the street past him; he turns back from the road as they go
  3 the lava reaches the end of the street, glowing on the far houses; the last car goes by; he walks toward us,
    looking back over his shoulder
  4 the street empty, every window dark, lava pooled across the far end of the road; he faces us, scared, the suitcase
    hugged to his chest
The lava is lava: an opaque glowing orange-yellow fountain of clots with dark crust, spatter arcing up and falling back,
grey-brown ash above; the river and the pool are the crusted lava material shots 4 and 5 pass with."""

S1_RIDGE_Y = 14.0              # the fissure's line on the ridge's crest, right behind the last houses
S1_FX = 1.0                    # the fissure's middle (x)
S1_STREET_END = 10.0           # where the street ends at the ridge's foot
S1_CAM = (-0.5, -4.35, 0.5)    # the one lens: low in the street's left lane, looking up it to the ridge
S1_YAW = 4.0                   # degrees to the left of straight up the street (room for him at the left)
S1_TILT = 9.0                  # degrees up
S1_LENS = 26.0
S1_P0 = (-0.85, -2.6)          # where he stands: near the lens at the left, on the edge of the street
S1_WALK = 0.53                 # how far he walks toward us after the last car (m)
S1_CAR_X = 0.72                # the parked cars' line along the right kerb
S1_LANE_X = 0.55               # the right lane they drive down
S1_CARS = (0.6, 3.2, 5.8, 8.4)   # where each car is parked (y), the nearest first
S1_SIGN = (1.75, 3.0)          # the town sign on the right pavement


def s1_ground_z(x, y):
    """the street flat, the land round the town rolling, and the ridge rising right behind the last houses to the fissure"""
    z = -0.07 if abs(x) < 1.1 else 0.0                    # (the road's own deck lies in this shallow bed: the kit's road, never the rock showing through it)
    if abs(x) > 2.4: z += 0.15 * lw_fbm(x * 0.3, y * 0.3, 3) + 0.03 * (abs(x) - 2.4)
    r = max(0.0, (y - (S1_STREET_END + 0.5)) / (S1_RIDGE_Y - S1_STREET_END - 0.5))
    z += 3.0 * (r * r * (3 - 2 * r) if r < 1 else 1.0) + (0.35 * lw_fbm(x * 0.25, y * 0.3, 7) if y > S1_STREET_END + 0.3 else 0.0)
    if y > S1_RIDGE_Y: z -= 0.6 * min(1.0, (y - S1_RIDGE_Y) / 2.0)
    return z


def s1_fountain_mat(name="fountain lava"):
    """FOUNTAIN LAVA (s1g pre-flight: "the fountain reads as soft fire"): opaque molten rock, not a gas. Orange-yellow
    light through it, darker orange where it thins, and black clots of crust riding in it"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.7
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.5; nz.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB"); el = cr.color_ramp.elements
    el[0].position = 0.36; el[0].color = (0.012, 0.006, 0.004, 1)
    el[1].position = 0.78; el[1].color = (1.0, 0.62, 0.12, 1)
    e2 = el.new(0.47); e2.color = (0.7, 0.12, 0.01, 1)
    nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bs.inputs["Base Color"]); nt.links.new(cr.outputs["Color"], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 14.0
    return m


def s1_suitcase(name="suitcase"):
    """his suitcase: a canvas case with a rubber handle on top, corner caps and two clasps; its origin is the handle's
    grip, its width along local X, its thickness along Y, hanging down -Z"""
    W_, T_, H_ = 0.3, 0.11, 0.18
    root = K.empty(name, (0, 0, 0))
    shell = lw_canvas("suitcase canvas", "#2F4A63")
    rub = lw_rubber("suitcase rubber")
    clasp = lw_metal("suitcase clasp", "#A9ADB1")
    top = -0.035
    K.box(name + " body", (0, 0, top - H_ / 2), (W_, T_, H_), shell, bev=0.02, parent=root)
    K.box(name + " seam", (0, 0, top - 0.035), (W_ + 0.006, T_ + 0.006, 0.012), rub, bev=0.004, parent=root)
    for sx in (-1, 1):
        for sz in (0, 1):
            K.box(name + " corner", (sx * (W_ / 2 - 0.012), 0, top - 0.012 - sz * (H_ - 0.024)), (0.03, T_ + 0.008, 0.03), rub, bev=0.008, parent=root)
        K.box(name + " clasp", (sx * 0.075, -T_ / 2 - 0.004, top - 0.03), (0.03, 0.008, 0.02), clasp, bev=0.003, parent=root)
        K.box(name + " handle post", (sx * 0.045, 0, top + 0.015), (0.014, 0.022, 0.032), rub, bev=0.004, parent=root)
    K.box(name + " handle", (0, 0, 0.0), (0.11, 0.024, 0.016), rub, bev=0.007, parent=root)
    return root


def s1_sign(name="town sign"):
    """GRINDAVIK's town sign by the road: a white plate with a black border and the name in black, on two grey posts,
    facing down the street at us"""
    X, Y = S1_SIGN; z0 = s1_ground_z(X, Y)
    root = K.empty(name, (X, Y, z0))
    post = lw_paint("town sign post", "#8C9196")
    white = K.mat("town sign face", "#F2F2EE", rough=0.45)
    ink = K.mat("town sign ink", "#111111", rough=0.5)
    PW, PH, PZ = 1.5, 0.42, 0.95
    for sx in (-1, 1):
        K.cyl(name + " post", (sx * 0.55, 0.03, PZ / 2), 0.03, PZ + PH / 2, post, v=12, parent=root)
    K.box(name + " plate", (0, 0, PZ), (PW, 0.03, PH), ink, bev=0.01, parent=root)
    K.box(name + " plate face", (0, -0.017, PZ), (PW - 0.06, 0.006, PH - 0.06), white, bev=0.0, parent=root)
    cu = bpy.data.curves.new(name + " text", 'FONT'); cu.body = "GRINDAVÍK"; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    cu.size = 0.26; cu.extrude = 0.003
    tx = lw_link(bpy.data.objects.new(name + " text", cu)); tx.data.materials.append(ink)
    tx.parent = root; tx.location = (0, -0.022, PZ); tx.rotation_euler = (math.pi / 2, 0, 0)
    try: tx.data.body = "GRINDAVÍK"
    except Exception: pass
    return root


def place_grindavik_street():
    """GRINDAVIK'S MAIN STREET: the asphalt street with its kerbs running away from the lens up to the ridge, the low
    coloured-roof houses down both sides with their windows lit, the town's sign by the road, four cars parked along the
    right kerb, the old lava field round the town, the ridge right behind the last houses where the fissure opens, far
    blue mountains."""
    rnd = lw_random.Random(5)
    lw_grid("lava field ground", -50, 50, -14, 60, 160, 180, s1_ground_z, ph_mat("aerial_rocks_02", scale=1.4, tint="#4E4A45", name="lava field rock ground"))
    asph = lw_noise("street asphalt", "#28292C", "#4E5054", scale=40.0, rough=0.85, bump=0.35, detail=12, lo=0.38, hi=0.62)
    L0, L1 = -7.0, S1_STREET_END + 0.4
    K.box("street road", (0, (L0 + L1) / 2, -0.035), (2.3, L1 - L0, 0.07), asph, bev=0.0)
    paint = K.mat("street line paint", "#E6E2D6", rough=0.6)
    y_ = L0
    while y_ < L1 - 1.0:
        K.box("street road line", (0, y_ + 0.5, 0.0015), (0.07, 1.0, 0.004), paint, bev=0.0); y_ += 2.2
    for sx in (-1, 1):
        K.box("street road edge line", (sx * 0.98, (L0 + L1) / 2, 0.0015), (0.06, L1 - L0, 0.004), paint, bev=0.0)
    iron = lw_noise("street cast iron", "#232325", "#45474A", scale=30.0, rough=0.6, bump=0.6)
    K.cyl("street manhole cover", (0.15, -3.4, 0.004), 0.3, 0.012, iron, v=40, bev=0.003)
    for gy in (-3.0, 0.2, 3.4):
        for sx in (-1, 1):
            K.box("street drain grate", (sx * 1.0, gy, 0.003), (0.22, 0.45, 0.01), iron, bev=0.0)
    kerb = ph_mat("concrete_wall_008", scale=1.0, tint="#C8C4BC", name="kerb concrete")
    for sx in (-1, 1):
        K.box("kerb", (sx * 1.15, (L0 + L1) / 2, 0.04), (0.12, L1 - L0, 0.08), kerb, bev=0.01)
        K.box("pavement", (sx * 1.45, (L0 + L1) / 2, 0.035), (0.5, L1 - L0, 0.07), ph_mat("concrete_wall_008", scale=1.6, tint="#A8A49C", name="pavement"), bev=0.005)
    houses = []
    for sx in (-1, 1):
        y = -6.2 if sx < 0 else -5.6
        k = 0
        while True:
            w = rnd.uniform(3.2, 3.8); d = rnd.uniform(2.6, 3.0)
            if y + w > S1_STREET_END - 0.8: break                # the last houses stop short of the street's end, where the lava pools
            hs = town_house(f"town house {sx}_{k}", (sx * (1.65 + d / 2), y + w / 2, 0), yaw=-sx * math.pi / 2, w=w, d=d, storeys=1,
                            roof=("#B8352B", "#2F5E8C", "#3F7A4A", "#C9A23A")[(k + (sx > 0)) % 4], wall=("#B44A3C", "#E9D9A2", "#BFD3DD", "#F1EEE6", "#7E9A86")[(k + 2 * (sx > 0)) % 5],
                            base=0.3, seed=k, lit=tuple(range(0, 12, 2)))
            houses.append(hs); y += w + rnd.uniform(0.4, 0.7); k += 1
    lava_rock("lava field rock", 60, (-14, 14, -6, 8), s1_ground_z, seed=3, r=(0.04, 0.12), moss=0.6, avoid=lambda x, y: abs(x) < 5.2)
    lava_rock("ridge slope stone", 300, (-12, 14, S1_STREET_END + 0.6, S1_RIDGE_Y + 0.5), s1_ground_z, seed=12, r=(0.08, 0.22), moss=0.0,
              avoid=lambda x, y: abs(x - S1_FX * (y - S1_STREET_END) / (S1_RIDGE_Y - S1_STREET_END)) < 1.6)
    for k in range(6):
        x = -40 + 16 * k
        K.sph("far mountain", (x, 70, -4), 14.0, K.mat("far mountain", "#7D8A9C", rough=1.0), scale=(1.4, 0.5, 0.7 + 0.15 * (k % 3)), seg=24, ring=12)
    fl = lava_mat("fissure lava", heat=2.0, scale=3.0, fresh=1.0)
    for k in range(10):                                     # the fissure: a torn glowing slot along the ridge top
        x = S1_FX - 4.0 + 8.0 * k / 9; w_ = 0.45 + 0.25 * math.sin(1.7 * k)
        o = K.box("fissure glow", (x, S1_RIDGE_Y + 0.12 * math.sin(2.3 * k), s1_ground_z(x, S1_RIDGE_Y) + 0.12), (0.95, w_ * 1.6, 0.3), fl, bev=0.05)
        o.rotation_euler = (0, 0, 0.15 * math.sin(3.1 * k))
    sign = s1_sign()
    bpy.context.view_layer.update()
    for o in bpy.data.objects:                             # (the near houses' door steps stood in the frame's corner as bare pale blocks: cut)
        if o.name.endswith(" step") or " step." in o.name:
            c = o.matrix_world.translation
            if -4.5 < c.y < 2.5: o.hide_render = True; o.hide_viewport = True
    def light():
        k = iceland_light(sun_elev=30, sun_az=-30, sun=3.2, sky=0.45, haze=1.2)           # shot 4's light and sky exactly
        bg = ph_sky("kloofendal_48d_partly_cloudy_puresky", strength=0.6, rot=math.radians(20))
        nt = sc.world.node_tree; env = next(n for n in nt.nodes if n.type == 'TEX_ENVIRONMENT')
        hs = nt.nodes.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = 0.45; hs.inputs["Value"].default_value = 1.05
        nt.links.new(env.outputs["Color"], hs.inputs["Color"]); nt.links.new(hs.outputs["Color"], bg.inputs["Color"])
        return k
    return dict(light=light, houses=houses, sign=sign, fz=s1_ground_z(S1_FX, S1_RIDGE_Y))


def shot1():
    """THE ERUPTION, THE TOWN EMPTIES, AND HE GOES. See the module's head."""
    W = lw_win
    yaw_of = lambda dx, dy: math.atan2(dx, -dy)
    TS = [f_ * DUR for f_ in (0.08, 0.38, 0.68, 0.98)]           # the four stills
    T_RIVER = 0.45                                               # the lava river leaves the fissure
    T_FOOT = TS[2] - 0.55                                        # it reaches the ridge's foot, the end of the street
    T_POOL = TS[3] - 0.45                                        # pooled right across the street's end
    T_DARK = TS[2] + 0.35                                        # every window in the street goes dark
    T_W0, T_W1 = TS[1] + 0.55, TS[2] + 0.55                      # he walks toward us
    T_H0, T_H1 = T_W1 - 0.1, T_W1 + 0.35                         # and hugs the suitcase to his chest
    P = place_grindavik_street()
    light = P["light"]; FZ = P["fz"]
    # ---- the fountain: opaque clots of molten rock thrown up off the fissure, arcing and falling back, under grey-brown ash
    fm = s1_fountain_mat()
    sp = lava_mat("spatter lava", heat=2.6, scale=12.0, fresh=1.0)
    core = []
    for k, (dx, h_, r_) in enumerate(((0.0, 7.5, 1.0), (-1.6, 5.0, 0.75), (1.5, 5.8, 0.8))):
        o = lw_billow(f"lava fountain core {k}", (S1_FX + dx, S1_RIDGE_Y, FZ), r_, fm, seed=20 + k, scale=(1.0, 0.8, 1.0))
        core.append((o, h_, r_))
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        for k, (o, h_, r_) in enumerate(core):
            g = 0.85 + 0.15 * W(t, 0.0, TS[2]) + 0.06 * math.sin(2 * math.pi * (t * 3.1 + 0.3 * k))
            o.scale = (1.0 + 0.05 * math.sin(7.0 * t + k), 0.8, h_ * g / (2 * r_)); o.location.z = FZ - 0.3 + h_ * g / 2 - r_ * 0.3
            o.keyframe_insert("scale", frame=f); o.keyframe_insert("location", frame=f)
    rb = lw_random.Random(17); clots = []
    for k in range(130):
        r_ = rb.uniform(0.1, 0.32)
        o = lw_billow(f"lava fountain clot {k}", (0, 0, -50), r_, fm if r_ > 0.22 else sp, seed=40 + k)
        x0 = S1_FX + rb.uniform(-2.4, 2.4); vz = rb.uniform(9.0, 13.5); vx = rb.uniform(-2.2, 2.2) + 0.25 * (x0 - S1_FX); vy = rb.uniform(-1.6, 1.0)
        life = 2 * vz / 9.8; ph = rb.uniform(0, life)
        clots.append((o, x0, vx, vy, vz, life, ph))
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        for o, x0, vx, vy, vz, life, ph in clots:
            u = (t + ph) % life
            o.location = (x0 + vx * u, S1_RIDGE_Y + vy * u, FZ + 0.2 + vz * u - 4.9 * u * u)
            o.keyframe_insert("location", frame=f)
    glows = [lw_point(f"eruption glow {k}", (S1_FX + dx, S1_RIDGE_Y - 1.5, FZ + 2.0), 14000.0, col=(1.0, 0.45, 0.12), r=1.5) for k, dx in enumerate((-3.0, 0.0, 3.0))]
    ash_m = lw_billow_mat("eruption ash billow", col="#6A5E54", glow="#FF6A1E")
    ash_m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.08
    rb_ = lw_random.Random(11); billows = []
    for k in range(16):                                          # the grey-brown ash over it, billowing up
        bx = S1_FX + rb_.uniform(-8.0, 9.0); bz = FZ + rb_.uniform(9.5, 15.0); br = rb_.uniform(1.8, 3.0)
        o_ = lw_billow(f"eruption ash billow {k}", (bx, S1_RIDGE_Y + rb_.uniform(2.0, 5.0), bz), br, ash_m, seed=k, scale=(1.0, 0.8, 0.85))
        billows.append((o_, bz, br, rb_.uniform(0.3, 0.7)))
    for f in range(1, NF + 8):
        t = (f - 1) / FPS
        for o_, bz, br, rise in billows:
            o_.location.z = bz + rise * t; o_.keyframe_insert("location", index=2, frame=f)
    PX, PY = S1_FX - 0.5, S1_RIDGE_Y + 3.0; PZ = s1_ground_z(PX, PY)
    plumes = []
    for k, (dx, w_, h_, dy) in enumerate(((0.0, 9.0, 40.0, 0.0), (-5.0, 6.5, 30.0, 1.5), (5.0, 7.0, 34.0, 1.0))):
        plumes.append(ash_plume((PX + dx, PY + dy, PZ + 6.0), w=w_, h=h_, S=8.0, dens=12.0, lean=(-0.02 + 0.02 * k, 0.03), col=(0.2, 0.17, 0.15),
                                seed=4.1 + 2.7 * k, t_end=DUR + 1.0, name=f"eruption plume {k}"))
    # ---- the lava river: out of the fissure, down the ridge's face to the end of the street, then pooling across it
    rl = lava_mat("ridge lava", heat=2.2, scale=4.0, fresh=0.7)
    path = [(S1_FX, S1_RIDGE_Y - 0.2), (S1_FX - 0.2, S1_RIDGE_Y - 1.4), (S1_FX - 0.5, S1_RIDGE_Y - 2.6), (S1_FX - 0.7, S1_STREET_END + 0.6), (0.2, S1_STREET_END - 0.1)]
    segs = []
    NSEG = 8
    for k in range(NSEG):
        u0, u1 = k / NSEG, (k + 1) / NSEG
        def at(u):
            s = u * (len(path) - 1); i = min(len(path) - 2, int(s)); a = s - i
            return (path[i][0] + (path[i + 1][0] - path[i][0]) * a, path[i][1] + (path[i + 1][1] - path[i][1]) * a)
        (xa, ya), (xb, yb) = at(u0), at(u1)
        wd = 0.85 + 0.35 * u1
        o = lw_grid(f"ridge lava river {k}", min(xa, xb) - wd, max(xa, xb) + wd, min(ya, yb) - 0.05, max(ya, yb) + 0.05, 12, 8,
                    lambda x, y: s1_ground_z(x, y) + 0.1, rl)
        t_on = T_RIVER + (T_FOOT - T_RIVER) * u0
        o.hide_render = True; o.keyframe_insert("hide_render", frame=1); o.keyframe_insert("hide_render", frame=max(1, F(t_on)))
        o.hide_render = False; o.keyframe_insert("hide_render", frame=F(t_on) + 1)
        segs.append(o)
    front = lava("ridge lava front", [(0.9 * math.cos(2 * math.pi * k / 30), 0.55 * math.sin(2 * math.pi * k / 30) + 0.05 * math.sin(7 * k)) for k in range(30)],
                 z=0.0, thick=0.3, m=rl, seed=3, lumpy=0.12, n=30)
    def path_at(u):
        s = max(0.0, min(1.0, u)) * (len(path) - 1); i = min(len(path) - 2, int(s)); a = s - i
        return (path[i][0] + (path[i + 1][0] - path[i][0]) * a, path[i][1] + (path[i + 1][1] - path[i][1]) * a)
    for f in range(1, NF + 8):
        t = (f - 1) / FPS; u = W(t, T_RIVER, T_FOOT - T_RIVER)
        x_, y_ = path_at(u); front.location = (x_, y_, s1_ground_z(x_, y_) + 0.02)
        front.hide_render = t < T_RIVER; front.keyframe_insert("location", frame=f); front.keyframe_insert("hide_render", frame=f)
    pm = lava_mat("street end lava", heat=1.6, scale=6.0, fresh=0.35)
    for n_ in pm.node_tree.nodes:                             # black crust plates over bright seams, as shot 4's street lava
        if n_.type == 'MAP_RANGE' and abs(n_.inputs["To Max"].default_value - 0.35) < 1e-4 and abs(n_.inputs["From Min"].default_value - 0.5) < 1e-4:
            n_.inputs["To Max"].default_value = 0.06
    out = [(1.0 * math.cos(2 * math.pi * k / 40) + 0.04 * math.sin(5 * k), 1.0 * math.sin(2 * math.pi * k / 40) + 0.08 * math.cos(9 * k)) for k in range(40)]
    pool = lava("street end lava", out, z=0.0, thick=0.4, m=pm, seed=6, lumpy=0.12, n=40)
    for f in range(1, NF + 8):
        t = (f - 1) / FPS; u = W(t, T_FOOT - 0.1, T_POOL - T_FOOT + 0.1)
        pool.location = (0.1, S1_STREET_END + 0.2 - 0.5 * u, -0.05)
        pool.scale = (0.4 + 3.4 * u, 0.4 + 0.6 * u, 0.6 + 0.4 * u)
        pool.hide_render = t < T_FOOT - 0.1; pool.keyframe_insert("location", frame=f); pool.keyframe_insert("scale", frame=f); pool.keyframe_insert("hide_render", frame=f)
    lava_flow_key(rl, 0.0, DUR + 0.5, 0.35, axis=1); lava_flow_key(pm, 0.0, DUR + 0.5, 0.15)
    # its glow on the far houses as it comes (a warm light low by the lava, rising as it arrives)
    hglow = [lw_point(f"street end lava glow {k}", (x_, S1_STREET_END - 0.6, 0.5), 0.0, col=(1.0, 0.42, 0.1), r=0.4) for k, x_ in enumerate((-2.4, 0.1, 2.4))]
    fglow = lw_point("ridge lava front glow", (0, 0, 0), 900.0, col=(1.0, 0.45, 0.12), r=0.5)
    for f in range(1, NF + 8, 2):
        t = (f - 1) / FPS
        for l_ in hglow:
            l_.data.energy = 700.0 * W(t, T_FOOT - 0.2, 0.6); l_.data.keyframe_insert("energy", frame=f)
        x_, y_ = path_at(W(t, T_RIVER, T_FOOT - T_RIVER)); fglow.location = (x_, y_ - 0.8, s1_ground_z(x_, y_) + 0.8); fglow.keyframe_insert("location", frame=f)
        fglow.data.energy = 900.0 * W(t, T_RIVER, 0.3); fglow.data.keyframe_insert("energy", frame=f)
    # every window in the street goes dark as the lava takes the end of the street (the power is cut)
    win = bpy.data.materials.get("window lit")
    if win:
        es = win.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        for t_, v_ in ((0.0, 2.5), (T_DARK, 2.5), (T_DARK + 0.06, 0.4), (T_DARK + 0.12, 1.8), (T_DARK + 0.2, 0.0)):
            es.default_value = v_; es.keyframe_insert("default_value", frame=F(t_))
        bc = win.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
        for t_, v_ in ((T_DARK + 0.12, (*K.lin("#FFC070"), 1)), (T_DARK + 0.2, (*K.lin("#2B3238"), 1))):
            bc.default_value = v_; bc.keyframe_insert("default_value", frame=F(t_))
    # ---- the cars: parked along the right kerb, headlights on; one after another they pull out and stream down the street at us
    cars = []
    for k, y0 in enumerate(S1_CARS):
        c = FX.car(name=f"fleeing car {k}", loc=(S1_CAR_X, y0, 0.0), yaw=0.0, kind="hatch", lights=True, seed=3 + k, power=70.0)
        ts = 0.7 + 0.27 * k + 0.08 * k * k
        cars.append((c, y0, ts))
        A, V = 5.0, 6.5
        for f in range(1, NF + 8):
            t = (f - 1) / FPS; u = max(0.0, t - ts)
            s = 0.5 * A * u * u if u < V / A else V * V / (2 * A) + V * (u - V / A)
            w_ = W(t, ts, 0.6)
            c["root"].location = (S1_CAR_X + (S1_LANE_X - S1_CAR_X) * w_, y0 - s, 0.0)
            c["root"].rotation_euler = (0, 0, -0.14 * math.sin(math.pi * w_))
            c["root"].keyframe_insert("location", frame=f); c["root"].keyframe_insert("rotation_euler", frame=f)
    # ---- him: near the lens at the left, the suitcase in his right hand, three-quarter to us
    data = load_data()
    CAM0 = Vector(S1_CAM)
    D = Vector((-math.sin(math.radians(S1_YAW)) * math.cos(math.radians(S1_TILT)), math.cos(math.radians(S1_YAW)) * math.cos(math.radians(S1_TILT)), math.sin(math.radians(S1_TILT))))
    LOOK0 = CAM0 + D * 5.0
    X0, Y0 = S1_P0
    LENS = yaw_of(CAM0.x - X0, CAM0.y - Y0)
    YAW0 = LENS + math.radians(30)                               # three-quarter to us, turned toward the road and the ridge
    YAW1 = LENS + math.radians(8)                                # turned back from the road as the cars go by
    data.place(X0, Y0, math.degrees(YAW0))
    kit = hard_hat(data)
    for f in range(1, F(TS[1] - 0.55) + 1):
        t = (f - 1) / FPS
        data._kobj(t, loc=(X0, Y0, 0.0), rot=YAW0); data._plant_feet_here(t)
    data.turn_to(math.degrees(YAW1), TS[1] - 0.55, TS[1] - 0.1)
    for f in range(F(TS[1] - 0.1) + 1, F(T_W0) + 1):
        t = (f - 1) / FPS
        data._kobj(t, loc=(X0, Y0, 0.0), rot=YAW1); data._plant_feet_here(t)
    to_cam = Vector((CAM0.x - X0, CAM0.y - Y0, 0)).normalized()
    END = Vector((X0, Y0, 0)) + to_cam * S1_WALK
    data.walk_to((END.x, END.y), T_W0, T_W1)
    lw_layer(data, "spine", lambda t: (-9 * lw_kick(t - 0.15, 0.35) - 7 * W(t, TS[1] - 0.35, 0.25) * (1 - W(t, T_W0 - 0.2, 0.3)) - 6 * W(t, T_H0, 0.4), 0, 0), 0, DUR + 0.6)
    RIDGE = Vector((S1_FX, S1_RIDGE_Y, FZ + 5.0))
    CARPT = Vector((S1_LANE_X, Y0 + 3.0, 0.5))
    data.look_at(RIDGE, 0.0, max_yaw=32, max_pitch=22, blend=0.0)                              # 1 round at it, shocked
    data.look_at(CARPT, TS[1] - 0.5, max_yaw=40, max_pitch=15, blend=0.25)                     # 2 the cars coming down at him
    data.look_at(RIDGE, T_W0 + 0.25, max_yaw=50, max_pitch=20, blend=0.3)                     # 3 looking back over his shoulder as he goes
    data.look_at(CAM0 + Vector((0, 0, 0.15)), T_W1 - 0.15, max_yaw=50, max_pitch=25, blend=0.3)  # 4 scared, at us
    data.expression("surprised", 0.0, TS[1] - 0.4, blend=0.1)
    data.expression("alarmed", TS[1] - 0.4, DUR + 1.0, blend=0.15)
    case = s1_suitcase()
    def hang(t):
        sc.frame_set(F(t)); sh, fw, out, up = lw_frame(data, "R")
        return sh + fw * 0.02 + out * 0.05 + Vector((0, 0, -0.2)), fw, out
    def hug(t):
        sc.frame_set(F(t)); bpy.context.view_layer.update()
        shs = [acts._shoulder(data, s_) for s_ in "LR"]; mid = (shs[0] + shs[1]) / 2
        yaw = data.arm.rotation_euler.z; fw = Vector((math.sin(yaw), -math.cos(yaw), 0)); rt = Vector((math.cos(yaw), math.sin(yaw), 0))
        return mid + fw * 0.15 + Vector((0, 0, -0.06)), fw, rt
    def case_at(t):
        """(grip point, yaw, R hand point, L hand point) of the suitcase at t"""
        g0, fw0, out0 = hang(t); w_ = W(t, T_H0, T_H1 - T_H0)
        y_hang = math.atan2(fw0.y, fw0.x)
        if w_ <= 0.0:
            return g0, y_hang, g0 + Vector((0, 0, 0.012)), None
        c1, fw1, rt1 = hug(t)
        g1 = c1 + Vector((0, 0, 0.13))
        y_hug = math.atan2(rt1.y, rt1.x)
        while y_hug - y_hang > math.pi: y_hug -= 2 * math.pi
        while y_hug - y_hang < -math.pi: y_hug += 2 * math.pi
        g = g0.lerp(g1, w_); yw = y_hang + (y_hug - y_hang) * w_
        rh = (g0 + Vector((0, 0, 0.012))).lerp(c1 + rt1 * 0.165 + Vector((0, 0, 0.02)), w_)
        return g, yw, rh, c1 - rt1 * 0.165 + Vector((0, 0, 0.02))
    data.reach("R", lambda t: case_at(t)[2], 0.0, DUR + 1.0, lead=0.05, back=None, elbow_out=0.35)
    data.reach("L", lambda t: case_at(max(t, T_H1))[3], T_H1, DUR + 1.0, lead=0.45, back=None, elbow_out=0.5)
    data.finish()
    for f in range(1, NF + 8):
        t = (f - 1) / FPS; g, yw, _r, _l = case_at(t)
        case.location = g; case.rotation_euler = (0, 0, yw)
        case.keyframe_insert("location", frame=f); case.keyframe_insert("rotation_euler", frame=f)
    cam = K.camera(tuple(CAM0), tuple(LOOK0), lens=S1_LENS, fstop=11.0)
    print("S1 CAM", tuple(round(v, 2) for v in CAM0), "look", tuple(round(v, 2) for v in LOOK0), "data", tuple(round(v, 2) for v in data.pos()),
          "end", tuple(round(v, 2) for v in END), "stills", [round(t, 2) for t in TS], "walk", round(T_W0, 2), round(T_W1, 2),
          "cars", [round(ts, 2) for _c, _y, ts in cars], flush=True)
    def cam_at(t):
        return CAM0, LOOK0, data.pos() + Vector((0, 0, 0.5))          # LOCKED
    lw_cut(cam, cam_at, cam_at, -1.0, -1.0, S1_LENS, S1_LENS)
    return dict(lanes=[], kiosks=[], place="grindavik_street", light=light, data=data, rest=1, grips=("suitcase",), cutaway=None,
                boxes=[],
                conseq=[("a lava river runs down the ridge from the fountain and pools across the end of the street",
                         lambda: segs + [front, pool], T_FOOT - 0.2, DUR, {"whole": False}),
                        ("the cars parked down the street pull out and drive away down it past him",
                         lambda: [o for c, _y, _t in cars for o in c["objects"]], TS[1] - 0.3, TS[2] + 0.2, {"whole": False})])
