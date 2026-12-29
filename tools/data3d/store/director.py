"""THE DIRECTOR: a shot of a daily 3D short in twenty lines (2026-11-28).

The operator, 2026-11-28, after the lava short spent 90 hours without a video: "fix whatever is broken and make this
into a fully autonomous system that produces a new 3d video in a timely manner like at the very least 1 a day."

What was slow was never the render (about two hours on twenty runners). It was that every shot of every short was
three hundred lines of hand-written Blender: its own ground, its own houses, its own typed coordinates, found wrong
one forty-minute judge round at a time. The audit of 280 panel verdicts (memory data-3d-audit-world-acts) says which
shots pass: the WORLD acts, Data reacts, one locked camera, two or three props. This module is that grammar, with the
place and the props taken from the real world instead of modelled:

  a PLACE   BUILT, never a photograph (operator 2026-11-28: "It looks so weird just having random real-life
            backgrounds in there"): s.room(...) indoors; s.sky + s.ground + s.kit("house"/"road") outdoors.
            (retired) s.place("suburban_garden")       one of Poly Haven's ~700 photographed environments: its HDRI lights the
                                              scene and its plate is what the lens sees, so every beat stands in a
                                              real, new place and no set is ever built or reused. The ground under him
                                              is the plate's own ground (he and the props shade it where they stand).
            s.sky("dusk"); s.ground("grass")  or a built outdoor place from the realism kit (store/fx_kit.py), for
                                              what no photograph has (a lava field, a burning street)
  the HERO  s.hero(u=0.3, height=0.42)        Data, three-quarter to the lens, on his side of the frame; the ONE
                                              locked camera is solved from where he should be on the screen
  PROPS     s.model("sofa_03", u, depth)      real scanned props (Poly Haven models, 522 of them), placed by where
                                              they are ON THE SCREEN (u across, depth from the lens), never by typed
                                              world coordinates; s.kit("fire", ...) for the realism kit's elements
  the EVENT s.fall / s.move / s.appear / s.dust / s.flash / s.shake / s.debris     what the world DOES
  ACTING    s.act([(t, "look", thing), (t, "alarmed"), (t, "step", (dx, dy)), (t, "shrug")])     what he does about it
  s.done()                                    the dict store/shots.py wants

Screen placement: u is 0 (left edge) to 1 (right edge), v is 0 (bottom) to 1 (top), depth is metres from the lens
along its axis. s.at(u, depth) is the point on the ground there; s.air(u, v, depth) is a point in the air. Sizes are
Data's world (K.U = 0.56 of ours): a model comes in at that scale, so a sofa is a sofa beside him.

Times are fractions of the beat when under 1.5 (0.3 = 30% in), seconds otherwise; the beat's length is the voice's.
Nothing here judges anything: it only makes the staging that passes the easy way to write.
"""
import math, os, random
import bpy
from mathutils import Vector, Euler, Matrix
import scene_kit as K, fx_kit as FX, compose
from clock import FPS

LENS = 24.0
# THE FILM LOOK IS THE DEFAULT (operator, 2026-12-21: "we frame stuff like a kid copy and pasting assets onto a blank
# page"; then, of a reframed shot: "what did we fix in the system to make stuff like this never happen again"). Every
# shot stands back on a long lens with the background soft unless its script pins another ("lens": 24 in script.json,
# as the stories written for the old wide lens do). At 50 mm a lens about 0.7 high keeps the sky and the ground both
# to a strip (measured on the yellow city shots: 0.64-0.8 passed EMPTY and FLOOR, 0.45 was half sky, 1.1 was dirt).
FILM_LENS = 50.0; FILM_FSTOP = 2.8; FILM_CAM_H = 0.42   # below his chest: the world stands up behind him, the ground is a strip
# WHAT THE SHOT IS ABOUT (caaleb 2026-12-21, of the name Data wrote in the pollen: "unreadable"; the judge of the cut
# rebuilt that day: a caption sat across the written name). Every shot keeps a list of the things a viewer has to SEE:
# what the lens cranes or racks to, what his hands work, anything a story names with s.subject(). store/shots.py
# measures where they and his face sit on screen and stamps the caption band that covers them least into every frame;
# story/assemble.py reads it. Nobody places a caption by hand.
SUBJECTS = []
TANV = 18.0 / LENS                 # half the frame's height at 1 m (scene_kit.camera: a 36 mm vertical sensor)
TANH = TANV * 9.0 / 16.0           # half its width
U = K.U
TITLE_V = 0.70                     # the hook title's lower edge, from the bottom of the frame (see Shot._under_title)
HEAD_TOP = 2.5                     # the top of his head (his brow and glasses clear, the ears may cross) above his face, in face-to-head-bone-tip lengths: measured on the tarantulas stills 2026-12-04
ENV_H = 1.5 * U                    # a plate is shot from about 1.5 m: this lens height makes him a grown man in it
EMOTES = ("happy", "surprised", "alarmed", "sad", "worried", "determined", "wry", "angry")
GESTURES = ("shrug", "whoa", "wave", "thumbs_up")


def _F(t):
    return int(round(t * FPS)) + 1


def _ease(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


RECOIL_EDGE = 0.16      # a recoil never leaves him closer than this share of the width to either edge


class Shot:
    def __init__(self, G, place):
        """G: the harness's globals (a story's shots.py passes globals()); place: this beat's name in script.json 'sets'"""
        self.G = G; self.DUR = G["DUR"]; self.NF = G["NF"]; self.sc = bpy.context.scene
        self.name = place; self.data = None; self.cam = None; self.conseq = []; self.grips = (); self._light = None
        self._env = None; self._shakes = []; self._acts = []; self._n = 0; self.things = {}
        del SUBJECTS[:]
        self.sc.render.resolution_x, self.sc.render.resolution_y = 1080, 1920

    # ------------------------------------------------------------------------------------------------ time
    def T(self, t):
        """a time in seconds: a fraction of the beat when under 1.5"""
        return t * self.DUR if t < 1.5 else float(t)

    # ------------------------------------------------------------------------------------------------ the place
    def place(self, env, turn=0.0, light=1.5, plate=1.7, floor_shade=1.0):
        """a REAL place: the environment `env` (fetched by `env <id>` in .github/triggers/data3d_assets). turn (degrees)
        swings the whole place round him, so the lens looks at the part of it the beat is about. The ground he stands
        on is the photograph's own ground, darkened where he and the props stand on it."""
        raise RuntimeError("s.place (a photograph as the visible world) is retired: operator 2026-11-28, 'It looks so weird just having "
                           "random real-life backgrounds in there.' Build the place: s.room(...) or s.sky(...) + s.ground(...) + s.kit('house', ...)")
        hdr = FX.ph_path("hdri", f"{env}_2k.hdr")
        jpg = FX.ph_path("env", f"{env}.jpg")
        if not os.path.exists(jpg): jpg = FX.ph_path("hdri", f"{env}_4k.hdr") if os.path.exists(FX.ph_path("hdri", f"{env}_4k.hdr")) else hdr
        w = self.sc.world or bpy.data.worlds.new("World"); self.sc.world = w; w.use_nodes = True; nt = w.node_tree
        for n in list(nt.nodes): nt.nodes.remove(n)
        out = nt.nodes.new("ShaderNodeOutputWorld")
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, math.radians(turn))
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        e_l = nt.nodes.new("ShaderNodeTexEnvironment"); e_l.image = bpy.data.images.load(hdr, check_existing=True)
        e_p = nt.nodes.new("ShaderNodeTexEnvironment"); e_p.image = bpy.data.images.load(jpg, check_existing=True)
        nt.links.new(mp.outputs["Vector"], e_l.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], e_p.inputs["Vector"])
        b_l = nt.nodes.new("ShaderNodeBackground"); b_l.inputs["Strength"].default_value = light
        b_p = nt.nodes.new("ShaderNodeBackground"); b_p.inputs["Strength"].default_value = plate
        nt.links.new(e_l.outputs["Color"], b_l.inputs["Color"]); nt.links.new(e_p.outputs["Color"], b_p.inputs["Color"])
        lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); nt.links.new(b_l.outputs[0], mx.inputs[1]); nt.links.new(b_p.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
        # the ground: the plate itself, seen along the lens's own ray, shaded where things stand on it
        m = bpy.data.materials.new("plate ground"); m.use_nodes = True; mt = m.node_tree
        for n in list(mt.nodes): mt.nodes.remove(n)
        mo = mt.nodes.new("ShaderNodeOutputMaterial"); geo = mt.nodes.new("ShaderNodeNewGeometry")
        neg = mt.nodes.new("ShaderNodeVectorMath"); neg.operation = 'SCALE'; neg.inputs["Scale"].default_value = -1.0
        mt.links.new(geo.outputs["Incoming"], neg.inputs[0])
        gm = mt.nodes.new("ShaderNodeMapping"); gm.inputs["Rotation"].default_value = (0, 0, math.radians(turn)); gm.vector_type = 'POINT'
        mt.links.new(neg.outputs["Vector"], gm.inputs["Vector"])
        ge = mt.nodes.new("ShaderNodeTexEnvironment"); ge.image = e_p.image; mt.links.new(gm.outputs["Vector"], ge.inputs["Vector"])
        ao = mt.nodes.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.7; ao.samples = 16
        pw = mt.nodes.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.6 * floor_shade
        mt.links.new(ao.outputs["AO"], pw.inputs[0])
        mul = mt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs["Factor"].default_value = 1.0
        mt.links.new(ge.outputs["Color"], mul.inputs["A"]); mt.links.new(pw.outputs[0], mul.inputs["B"])
        em = mt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = plate; mt.links.new(mul.outputs["Result"], em.inputs["Color"])
        mt.links.new(em.outputs[0], mo.inputs["Surface"])
        bpy.ops.mesh.primitive_circle_add(vertices=64, radius=80.0, fill_type='NGON', location=(0, 0, 0))
        g = bpy.context.active_object; g.name = "plate ground"; g.data.materials.append(m)
        g.visible_shadow = False
        ld = bpy.data.lights.new("hero key", 'AREA'); ld.energy = 0.0; ld.size = 0.9           # style.follow_key wants a lamp; the place lights him
        key = bpy.data.objects.new("hero key", ld); bpy.context.collection.objects.link(key)
        self._light = lambda: key
        self._env = dict(env=env, ground=g, turn=turn, world=(b_l, b_p), mat=m)
        return self._env

    def room(self, floor="wood_floor", wall="beige_wall_001", tint="#F1E9DA", w=(-1.7, 2.9), d=(-3.6, 2.4), h=1.75, window=(0.9, 2.3),
             sky="day", sun_az=-150, lamp=170.0, trim="#E9E4DA", floor_tile=1.2, hole=None, sill=(0.42, 0.86), z=0.0):
        """a BUILT room round him (he stands at the origin): a real scanned floor, plastered walls with a skirting
        board and a cornice, a ceiling, a framed window in the back wall (window: its x range) that the sky's own sun
        comes through, and a ceiling lamp. floor / wall: Poly Haven texture ids; tint: paint over the wall.
        hole: (x, y, r) a hole through the ceiling that daylight falls through. Nothing in it is a photograph."""
        x0, x1 = w; y0, y1 = d; th = 0.08
        FX.sky(sky, sun_az=sun_az)
        fm = FX.ph_mat(floor, scale=floor_tile, name=f"room floor {floor}")
        wm = FX.ph_mat(wall, scale=1.4, tint=tint, name=f"room wall {wall} {tint}", paint=bool(tint))
        cm = K.mat("room ceiling", "#F3F1EC", rough=0.9); tm = K.mat(f"room trim {trim}", trim, rough=0.45)
        gm = K.mat("room window frame", "#F4F2EC", rough=0.35)
        B = lambda n, loc, size, m, bev=0.0: K.box("room " + n, loc, size, m, bev=bev)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; W, D_ = x1 - x0, y1 - y0
        objs = [B("floor", (cx, cy, -th / 2), (W, D_, th), fm)]
        if hole:                                           # the ceiling in four slabs round the hole
            hx, hy, hr = hole
            for n, loc, size in (("ceiling l", ((x0 + hx - hr) / 2, cy, h + th / 2), (hx - hr - x0, D_, th)), ("ceiling r", ((hx + hr + x1) / 2, cy, h + th / 2), (x1 - hx - hr, D_, th)),
                                 ("ceiling f", (hx, (y0 + hy - hr) / 2, h + th / 2), (2 * hr, hy - hr - y0, th)), ("ceiling b", (hx, (hy + hr + y1) / 2, h + th / 2), (2 * hr, y1 - hy - hr, th))):
                objs.append(B(n, loc, size, cm))
        else: objs.append(B("ceiling", (cx, cy, h + th / 2), (W, D_, th), cm))
        for n, x in (("wall left", x0 - th / 2), ("wall right", x1 + th / 2)): objs.append(B(n, (x, cy, h / 2), (th, D_, h), wm))
        objs.append(B("wall front", (cx, y0 - th / 2, h / 2), (W, th, h), wm))
        if window:                                         # the back wall in four pieces round the opening, then its frame
            a, b = window; s0, s1 = sill[0] * h, sill[1] * h; yb = y1 + th / 2
            for n, loc, size in (("wall back l", ((x0 + a) / 2, yb, h / 2), (a - x0, th, h)), ("wall back r", ((b + x1) / 2, yb, h / 2), (x1 - b, th, h)),
                                 ("wall back sill", ((a + b) / 2, yb, s0 / 2), (b - a, th, s0)), ("wall back head", ((a + b) / 2, yb, (s1 + h) / 2), (b - a, th, h - s1))):
                objs.append(B(n, loc, size, wm))
            f = 0.035
            for n, loc, size in (("frame l", (a, y1, (s0 + s1) / 2), (f, th * 1.3, s1 - s0)), ("frame r", (b, y1, (s0 + s1) / 2), (f, th * 1.3, s1 - s0)),
                                 ("frame t", ((a + b) / 2, y1, s1), (b - a + f, th * 1.3, f)), ("frame b", ((a + b) / 2, y1 - 0.02, s0), (b - a + 0.1, th * 1.9, f)),
                                 ("frame mid", ((a + b) / 2, y1, (s0 + s1) / 2), (f * 0.7, th * 0.8, s1 - s0)), ("frame bar", ((a + b) / 2, y1, (s0 + s1) / 2), (b - a, th * 0.8, f * 0.7))):
                objs.append(B(n, loc, size, gm, bev=0.006))
        else: objs.append(B("wall back", (cx, y1 + th / 2, h / 2), (W, th, h), wm))
        sk = 0.07
        for n, loc, size in (("skirting back", (cx, y1 - 0.008, sk / 2), (W, 0.016, sk)), ("skirting left", (x0 + 0.008, cy, sk / 2), (0.016, D_, sk)), ("skirting right", (x1 - 0.008, cy, sk / 2), (0.016, D_, sk)),
                             ("cornice back", (cx, y1 - 0.02, h - 0.025), (W, 0.04, 0.05)), ("cornice left", (x0 + 0.02, cy, h - 0.025), (0.04, D_, 0.05)), ("cornice right", (x1 - 0.02, cy, h - 0.025), (0.04, D_, 0.05))):
            objs.append(B(n, loc, size, tm, bev=0.006))
        ld = bpy.data.lights.new("room lamp", 'AREA'); ld.energy = lamp; ld.size = 2.2; ld.color = (1.0, 0.96, 0.9)
        lo = bpy.data.objects.new("room lamp", ld); bpy.context.collection.objects.link(lo); lo.location = (cx * 0.6, -0.6, h - 0.04)
        kd = bpy.data.lights.new("hero key", 'AREA'); kd.energy = 0.0; kd.size = 0.9
        key = bpy.data.objects.new("hero key", kd); bpy.context.collection.objects.link(key); self._light = lambda: key
        if z:                                              # a room whose floor is not his ground: a sunk house, a cellar, an upstairs
            for o in objs + [lo]: o.location.z += z
        self._room = dict(w=w, d=d, h=h, objects=objs, lamp=lo)
        return self._room

    def sky(self, preset="day", sun_az=-45, **kw):
        """a built outdoor place's sky (the realism kit's real HDRI skies); follow it with s.ground(...)"""
        s = FX.sky(preset, sun_az=sun_az, **kw)
        ld = bpy.data.lights.new("hero key", 'AREA'); ld.energy = 0.0; ld.size = 0.9
        key = bpy.data.objects.new("hero key", ld); bpy.context.collection.objects.link(key)
        self._light = lambda: key
        return s

    def ground(self, kind="grass", area=(-12, 12, -6, 40), **kw):
        return FX.ground(kind, area=area, **kw)

    # ------------------------------------------------------------------------------------------------ the hero and the lens
    lens = LENS; tanv = TANV; tanh = TANH

    def hero(self, u=0.3, height=0.42, yaw=None, face_v=None, cam_h=None, costume=None, lens=None, fstop=None):
        """Data at the origin, three-quarter to the lens, his face at (u, face_v) of the frame and `height` of it
        tall. lens: 24 mm unless given; a LONG lens (50-85) stands further back, so the world behind him is big and
        close and the sky is a strip, and fstop 2.0-4.0 lets it fall soft behind him (the film look; 24 mm at f/11
        is a phone snapshot: a small figure on a wide flat ground under half a frame of sky). yaw: degrees he is turned toward frame right (+) or left (-); default: turned
        a little toward the far side of the frame, where the event is."""
        d = self.data = self.G["load_data"]()
        scr = self.G.get("SCRIPT") or {}
        # HIS FEET NEAR THE BOTTOM OF THE FRAME, THE WORLD ABOVE THEM (caaleb 2026-12-12: "90% of this frame is dirt";
        # 2026-12-21: "our framing sucks ... I don't know how many times I can tell you this"). A face left at 0.56 of
        # the frame with a figure 0.16 tall put his feet at 0.40: four tenths of the picture was the ground in front of
        # him. With no face_v given his feet stand about a seventh up the frame, whatever his size.
        if face_v is None: face_v = max(0.3, min(0.6, height + 0.15))
        self._auto_h = cam_h is None                  # the lens height is the director's to balance once the set stands (_balance)
        lens = lens or scr.get("lens") or FILM_LENS; fstop = fstop or scr.get("fstop") or (FILM_FSTOP if lens >= 40 else 11.0)
        self.lens = float(lens); self.tanv = 18.0 / self.lens; self.tanh = self.tanv * 9.0 / 16.0
        LENS = self.lens
        if yaw is None: yaw = 24 if u < 0.5 else -24
        d.place(0.0, 0.0, yaw); self.yaw = yaw
        d._own = {o.name for o in bpy.data.objects if o.type == 'MESH' and o.parent == d.arm}   # HIM; anything later is worn (store/fit.py)
        if costume: costume(d)
        h = (FILM_CAM_H if self.lens >= 40 else ENV_H) if cam_h is None else cam_h
        side = -1 if u < 0.5 else 1                   # the lens stands off to the side he is on, so the far side opens up
        c0 = Vector((0.35 * side, -2.2, h)); l0 = Vector((0.0, 0.0, 0.55))
        C, L = compose.frame_data(d, c0, l0, LENS, face_at=(u, face_v), height=height, t=0.0, fps=FPS)
        C.z = max(0.12, C.z)
        self.cam = K.camera(tuple(C), tuple(L), lens=LENS, fstop=fstop or 11.0)
        self._basis()
        fv = face_v
        for _ in range(4):                  # the title would sit on his face: the same shot, his face lower, measured again
            clear = self._under_title(d, fv)
            if clear >= fv - 0.005: break
            fv = clear
            C, L = compose.frame_data(d, c0, l0, LENS, face_at=(u, fv), height=height, t=0.0, fps=FPS)
            C.z = max(0.12, C.z)
            self.cam.location = tuple(C); self.cam.rotation_euler = (L - C).to_track_quat('-Z', 'Y').to_euler(); self.cam.data.dof.focus_distance = (L - C).length
            self._basis()
        bpy.context.view_layer.update(); self._face0 = Vector(compose.data_points(d)[0])   # where his face is as framed
        if fv < face_v: print(f"TITLE shot {self.G.get('SHOT')}: his face moved from {face_v:.2f} to {fv:.2f} of the frame, under the hook title", flush=True)
        return d

    def person(self, name, at, yaw=0.0, skin="#A9744A", coat="#3F5A3A", size=1.0, drop=("Glass", "Frame", "Lens", "Tie", "Pen", "Bridge", "Temple")):
        """SOMEONE ELSE IN THE STORY, one of Data's own kind (caaleb 2026-12-27: "who the fuck is this Wendell
        Twitchell? ... show him, or our version of him, whatever, right away ... Add some ethos"). The man or woman a
        line names stands in the picture as a second character built from the same body as Data, in their own skin
        and coat colour, a little bigger or smaller (`size`), and plays like him: the returned character takes
        look_at(point, t), perform(emotion, t), walk_to((x, y), t0, t1), turn_to(yaw, t0, t1). Scanned people were
        tried first: every free one is a stiff low-poly figure with its arms out, and reads as a toy next to him.
        at: (x, y) on the ground; yaw: degrees, 0 faces the lens side like hero()'s."""
        import character as CH
        base = ('Data / teal', 'Coat / warm ivory', 'Frames / charcoal', 'Eyes / ivory', 'Pupils / deep charcoal')
        held = {}
        for n in base:
            m = bpy.data.materials.get(n)
            if m is not None: held[n] = m; m.name = n + " (his)"
        before = set(bpy.data.objects); was = {}
        for o in before: was[o] = o.name; o.name = "~" + o.name          # his parts keep their names free for the new body's
        p = CH.load(self.sc)
        for o in set(bpy.data.objects) - before: o.name = f"{name} {o.name}"
        for o, n in was.items(): o.name = n
        for n in base:
            m = bpy.data.materials.get(n)
            if m is not None: m.name = f"{name} / {n.split(' / ')[0].lower()}"
        for n, m in held.items(): m.name = n
        def tint(m, hx):
            c = K.rgb(hx) if hasattr(K, "rgb") else tuple(int(hx[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
            c = tuple(x ** 2.2 for x in c[:3]) + (1.0,)
            m.diffuse_color = c
            if m.use_nodes:
                for nd in m.node_tree.nodes:
                    if nd.type == 'BSDF_PRINCIPLED': nd.inputs["Base Color"].default_value = c
        for o in set(bpy.data.objects) - before:
            if o.type == 'MESH':
                for sl in o.material_slots:
                    m = sl.material
                    if m is None: continue
                    if m.name == f"{name} / data": tint(m, skin)
                    elif m.name == f"{name} / coat": tint(m, coat)
                if o.name == f"{name} Lips" and o.material_slots and o.material_slots[0].material is not None:
                    c_ = [int(skin[i:i + 2], 16) for i in (1, 3, 5)]            # his own lips: a darker shade of his own skin, not Data's teal
                    tint(o.material_slots[0].material, "#%02X%02X%02X" % tuple(int(v * 0.55) for v in c_))
        mine = sorted(o.name[len(name) + 1:] for o in set(bpy.data.objects) - before)
        print(f"PERSON {name}: parts " + ", ".join(mine), flush=True)
        for o in set(bpy.data.objects) - before:                   # not Data's twin: no glasses, tie or pen unless the story keeps them
            if any(o.name[len(name) + 1:].startswith(k) for k in drop): o.hide_render = True; o.hide_viewport = True
        p.place(float(at[0]), float(at[1]), yaw)
        if abs(size - 1.0) > 1e-3: p.arm.scale = tuple(v * size for v in p.arm.scale)
        self._people = getattr(self, "_people", []) + [p]
        bpy.context.view_layer.update()
        return p

    def through(self, at, look, lens=35.0, fstop=8.0):
        """THE LENS STANDS SOMEWHERE ELSE AND LOOKS AT THE WORLD THROUGH SOMETHING: inside a room looking out of its
        window at him passing, down a pipe, from under a table. hero() frames every shot on his face; this replaces
        that framing with a lens at `at` aimed at `look` (world points) for a picture that is about what the opening
        shows of him (his knees past a sunk window), not his face. The director then leaves the lens alone: no
        balancing, no foreground stones, no moves."""
        self._through = (Vector(at), Vector(look), float(lens), float(fstop))

    def cuts(self, setups):
        """A CUT EVERY TWO SECONDS (the reference reel caaleb sent 2026-12-28, "Why can't our stuff look like this":
        about forty set-ups in 89 s, one per phrase, the thing the story is about large and moving in each, the lens
        flying with it; ours held one set-up for five). One shot is still one spoken line and one world, but the
        lens takes several set-ups inside it:
            s.cuts([(0.0, at, look), (0.4, at, look, dict(lens=85, to=at1, look_to=look1)), ...])
        share of the shot it starts on, where the lens stands, what it looks at. at / look: a world point, or an
        object (its place at each frame, so the lens follows it), or (object, (dx, dy, dz)) for a lens riding beside
        it. `to` / `look_to`: where the set-up has drifted to by its end, so no set-up is a locked-off frame. The
        first set-up replaces hero()'s framing as s.through does; the director leaves the lens alone otherwise."""
        self._cuts = [(float(c[0]), c[1], c[2], dict(c[3]) if len(c) > 3 else {}) for c in sorted(setups, key=lambda c: c[0])]
        if self._cuts and self._cuts[0][0] > 0.0: self._cuts[0] = (0.0,) + self._cuts[0][1:]
        self._through = (Vector((0, -3, 1)), Vector((0, 0, 0.5)), float(self._cuts[0][3].get("lens", 35.0)), float(self._cuts[0][3].get("fstop", 8.0)))

    def _key_cuts(self):
        cam = self.cam; sc = self.sc
        def pt(w):
            if hasattr(w, "matrix_world"): return w.matrix_world.translation.copy()
            if isinstance(w, (tuple, list)) and len(w) == 2 and hasattr(w[0], "matrix_world"): return w[0].matrix_world.translation + Vector(w[1])
            return Vector(w)
        starts = [max(1, _F(self.T(c[0]))) for c in self._cuts]; ends = starts[1:] + [self.NF + 1]
        if cam.animation_data: cam.animation_data_clear()
        if cam.data.animation_data: cam.data.animation_data_clear()
        def put(f, C, L, lens, fstop, at):
            cam.location = tuple(C); cam.rotation_euler = (L - C).to_track_quat('-Z', 'Y').to_euler()
            cam.data.lens = lens; cam.data.dof.aperture_fstop = fstop; cam.data.dof.focus_distance = max(0.3, (L - C).length)
            cam.keyframe_insert("location", frame=at); cam.keyframe_insert("rotation_euler", frame=at)
            cam.data.keyframe_insert("lens", frame=at); cam.data.dof.keyframe_insert("focus_distance", frame=at)
        prev = None
        for (t_, at, look, o), f0, f1 in zip(self._cuts, starts, ends):
            if f1 <= f0: continue
            lens = float(o.get("lens", 35.0)); fstop = float(o.get("fstop", 8.0)); n = max(1, f1 - 1 - f0)
            for f in range(f0, f1):
                sc.frame_set(f); u = (f - f0) / n
                C = pt(at) if o.get("to") is None else pt(at).lerp(pt(o["to"]), u)
                L = pt(look) if o.get("look_to") is None else pt(look).lerp(pt(o["look_to"]), u)
                if f == f0 and prev is not None:
                    # the jump sits between two sub-frame keys that no frame's shutter reaches (a frame's blur reads
                    # a quarter frame either side of it), so the cut is a cut and never a one-frame smear
                    put(f - 0.7, *prev, f - 0.7); put(f - 0.3, C, L, lens, fstop, f - 0.3)
                put(f, C, L, lens, fstop, f); prev = (C.copy(), L.copy(), lens, fstop)
        sc.frame_set(1); self._basis()
        self.lens = float(cam.data.lens); self.tanv = 18.0 / self.lens; self.tanh = self.tanv * 9.0 / 16.0
        print(f"CUTS {self.name}: {len(self._cuts)} set-ups, the longest {max(b - a for a, b in zip(starts, ends)) / FPS:.1f} s", flush=True)

    def _set_through(self):
        C, L, lens, fstop = self._through
        cam = self.cam
        if cam.animation_data: cam.animation_data_clear()
        if cam.data.animation_data: cam.data.animation_data_clear()
        cam.location = tuple(C); cam.rotation_euler = (L - C).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens; cam.data.dof.aperture_fstop = fstop; cam.data.dof.focus_distance = (L - C).length
        self.lens = lens; self.tanv = 18.0 / lens; self.tanh = self.tanv * 9.0 / 16.0
        self._auto_h = False; self._basis()
        print(f"THROUGH {self.name}: lens at ({C.x:.2f}, {C.y:.2f}, {C.z:.2f}) looking at ({L.x:.2f}, {L.y:.2f}, {L.z:.2f}), {lens:.0f} mm", flush=True)

    def _ground_feet(self, r0=0.32, r1=0.8):
        """THE GROUND MEETS HIS FEET (the judge and three looks, 2026-12-26/27, of a story whose ground had slumped
        hollows and a cut bank: "Data's feet appear to float above the mud", "his feet hover above their shadow"). He
        stands at height 0 wherever he goes, so wherever he goes the story's own ground is brought to 0: every vertex
        of a still ground mesh within r0 of his path is set level, easing back to the story's shape by r1. A keyed
        sheet (rising mud, water) is the story's to place and is left alone."""
        try:
            d = self.data; f1 = max(2, _F(self.DUR)); path = []
            for f in range(1, f1 + 1, 5):
                self.sc.frame_set(f); q = d.pos(); path.append((q.x, q.y))
            self.sc.frame_set(1)
            moved = 0; worst = 0.0
            for o in bpy.data.objects:
                if o.type != 'MESH' or o.animation_data is not None or o.parent is not None: continue
                n = o.name.lower()
                if "ground" not in n or n.startswith("far land") or len(o.data.vertices) < 400: continue
                M = o.matrix_world; Mi = M.inverted()
                for v in o.data.vertices:
                    w = M @ v.co
                    dd = min(math.hypot(w.x - px, w.y - py) for px, py in path)
                    if dd >= r1 or abs(w.z) < 0.004 or abs(w.z) > 0.6: continue      # a wall or a pit is scenery, not his footing
                    k = 1.0 if dd <= r0 else 1.0 - (dd - r0) / (r1 - r0); k = k * k * (3 - 2 * k)
                    worst = max(worst, abs(w.z) * k); w.z *= (1.0 - k); v.co = Mi @ w; moved += 1
                if moved: o.data.update()
            print(f"GROUNDED {self.name}: {moved} ground points brought to his feet (most {worst * 100:.0f} cm)", flush=True)
        except Exception as _e: print(f"GROUNDED {self.name}: not done ({_e})", flush=True)

    def _foreground(self):
        """THE GROUND IN FRONT OF HIM IS NOT A BLANK STRIP. Through a long lens the near ground is out of focus, and a
        soft bare strip across the bottom of every frame is the blank page again (the bare-set check measured it as the
        largest empty region in three of five landfill shots, 2026-12-21). Real stones and boulders lie between the lens
        and him, clear of everywhere he stands or walks; a story says "foreground": false to keep its ground clean
        (a road, a floor, a rink)."""
        if (self.G.get("SCRIPT") or {}).get("foreground", True) is False or getattr(self, "_env", None) is not None: return
        if getattr(self, "foreground", True) is False: return                              # s.foreground = False: a shot with no ground in front of him (a cutaway)
        if any(o.name.startswith("foreground") or any(w in o.name.lower() for w in ("street", "road", "pavement", "floor", "runway", "deck", "ice"))
               for o in bpy.data.objects): return                                         # made ground is kept clean
        try:
            import fx_kit as _FX
            if (_FX.LAND.get("kind") or "") in ("", "lawn") or not _FX.LAND.get("kind"): return     # only on open ground the shot laid with FX.ground
            sc = self.sc; f0 = sc.frame_current; path = []
            for i in range(9):
                sc.frame_set(max(1, int(1 + (self.NF - 1) * i / 8))); p = self.data.pos(); path.append(Vector((p.x, p.y)))
            sc.frame_set(f0); self._basis()
            C = Vector((self.C.x, self.C.y)); fh = Vector((self.fw.x, self.fw.y)).normalized(); rt = Vector((self.rt.x, self.rt.y)).normalized()
            dmin = min((q - C).dot(fh) for q in path)
            def avoid(x, y):
                q = Vector((x, y)); d = (q - C).dot(fh); r = (q - C).dot(rt)
                if d < dmin * 0.3 or d > dmin * 0.86 or abs(r) > d * 0.42: return True      # outside the strip the lens sees in front of him
                return any((q - a).length < 0.45 for a in path)
            pts = [C + fh * d + rt * r for d in (dmin * 0.3, dmin * 0.86) for r in (-dmin * 0.4, dmin * 0.4)]
            area = (min(q.x for q in pts), max(q.x for q in pts), min(q.y for q in pts), max(q.y for q in pts))
            got = _FX.rocks(n=46, area=area, size=(0.05, 0.14), seed=len(self.name), avoid=avoid, stones=3.0, name="foreground")
            print(f"FOREGROUND {self.name}: {len(got.get('boulders', []))} stones lie in front of him", flush=True)
        except Exception as _e: print(f"FOREGROUND {self.name}: none ({_e})", flush=True)

    def _balance(self):
        """THE LENS FINDS ITS OWN HEIGHT (caaleb 2026-12-21: "we need to be framing stuff like a movie director ... I've
        said this so many times, and you've never fixed it"). Every shot's lens height used to be a number a story
        typed and then tuned against two checks: too high and the frame is the dirt in front of him, too low and it is
        bare sky. With no cam_h given, the director measures both once the set is built (the FLOOR check's own rays;
        sky = rays that hit nothing) and moves the lens down while ground is winning and up while sky is, keeping his
        face exactly where it was framed; and when the lens is as low as it goes and the frame is still bare sky,
        it raises the far land (FX.far_land) until the horizon stands behind him."""
        if not getattr(self, "_auto_h", False) or getattr(self, "_face0", None) is None: return
        import floor
        from bpy_extras.object_utils import world_to_camera_view as w2c
        sc = self.sc; cam = self.cam; dg = bpy.context.evaluated_depsgraph_get()
        f0 = sc.frame_current; sc.frame_set(max(1, int(self.NF * 0.5))); bpy.context.view_layer.update()
        v0 = None

        def sky():
            mw = cam.matrix_world; fr = [mw @ v for v in cam.data.view_frame(scene=sc)]; o = mw.translation; miss = 0; n = 0
            for j in range(18):
                for i in range(10):
                    a = (i + 0.5) / 10; b = (j + 0.5) / 18
                    top = fr[3].lerp(fr[0], a); bot = fr[2].lerp(fr[1], a); p = bot.lerp(top, b)
                    hit = sc.ray_cast(dg, o, (p - o).normalized())[0]; n += 1; miss += 0 if hit else 1
            return miss / n

        def aim(z):
            """the lens at height z, pitched so his face sits where it was framed"""
            cam.location.z = z; e = cam.rotation_euler; lo, hi = e.x - 0.6, e.x + 0.6
            for _ in range(22):
                e.x = (lo + hi) / 2; bpy.context.view_layer.update()
                if w2c(sc, cam, self._face0).y > v0: lo = e.x          # face too high in frame: tip the lens up
                else: hi = e.x
            bpy.context.view_layer.update()

        cam.rotation_mode = 'XYZ'; bpy.context.view_layer.update(); v0 = w2c(sc, cam, self._face0).y
        z = z0 = cam.location.z; log = []
        land = [o for o in sc.objects if o.name.startswith("far land")]; k = 1.0
        for _ in range(9):
            F = floor.share(sc, cam, self.data); S = sky(); log.append(f"{z:.2f} m x{k:.1f}: ground {F:.0%} sky {S:.0%}")
            if F > 0.29 and z > 0.16: z = max(0.14, z - 0.08); aim(z)           # the dirt is winning: come down
            elif S > 0.2 and F < 0.22 and z < 1.6: z += 0.08; aim(z)          # room under him: come up, the land rises in frame
            elif S > 0.2 and land and k < 3.0:                                 # still bare sky: the horizon is too low for this lens
                k *= 1.25
                for o in land: o.scale.z = k
                bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
            else: break
        both = F > 0.31 or S > 0.2
        print(f"BALANCE {self.name}: lens {z0:.2f} -> {z:.2f} m, far land x{k:.1f} ({'; '.join(log[-3:])})" + (" -> still bare: dress the set" if both else ""), flush=True)
        sc.frame_set(f0); self._basis()

    def _under_title(self, d, face_v):
        """THE TITLE IS NOT ON HIS FACE (judge 2026-12-04 on the tarantulas: "the hook title sits on top of Data's face
        and glasses"). A story with `hook_text` lays it big at the top of the frame (story/assemble.py, HOOK_TOP 270 px,
        two lines of 112 pt: down to about TITLE_V of the frame) over shot 1 and the cold-open shot. In those shots his
        crown must be under it; returns the face_v that puts it there (face_v itself when it already is)."""
        G = self.G; scr = G.get("SCRIPT") or {}
        if not str(scr.get("hook_text") or "").strip(): return face_v
        if G.get("SHOT") not in (1, scr.get("cold_open_shot")): return face_v
        from bpy_extras.object_utils import world_to_camera_view as w2c
        bpy.context.view_layer.update()
        face, crown, _ = compose.data_points(d)
        sc = bpy.context.scene
        mv = w2c(sc, self.cam, Vector(face)).y
        cv = mv + HEAD_TOP * (w2c(sc, self.cam, Vector(crown)).y - mv)       # the head bone stops well inside his big head
        return face_v if cv <= TITLE_V else max(0.3, face_v - (cv - TITLE_V))

    def _basis(self):
        bpy.context.view_layer.update(); M = self.cam.matrix_world
        self.C = M.translation.copy(); q = M.to_quaternion()
        self.fw = (q @ Vector((0, 0, -1))).normalized(); self.rt = (q @ Vector((1, 0, 0))).normalized(); self.up = (q @ Vector((0, 1, 0))).normalized()

    def at(self, u, depth, z=0.0):
        """the point at height z whose picture is at `u` across the frame, `depth` metres from the lens"""
        fh = Vector((self.fw.x, self.fw.y, 0)).normalized()
        base = self.C + fh * depth; base.z = z
        d = (base - self.C).dot(self.fw)
        return base + self.rt * ((u - 0.5) * 2 * TANH * d)

    def air(self, u, v, depth):
        """the point in the air at (u, v) of the frame, `depth` metres along the lens's axis"""
        return self.C + (self.fw + self.rt * ((u - 0.5) * 2 * self.tanh) + self.up * ((v - 0.5) * 2 * self.tanv)) * depth

    def spot(self, u, v, z=0.0):
        """the point of the GROUND (height z) whose picture is at (u, v) of the frame: how a thing is stood in a
        photographed place. Read (u, v) off the scout sheet (daily/scout.py): a spot on the open floor, in front of the
        photograph's own walls and furniture (v under about 0.4; the floor ends where the wall starts)"""
        d = self.fw + self.rt * ((u - 0.5) * 2 * self.tanh) + self.up * ((v - 0.5) * 2 * self.tanv)
        if d.z >= -1e-4: raise SystemExit(f"director: ({u}, {v}) is above the horizon, there is no ground there")
        return self.C + d * ((z - self.C.z) / d.z)

    def see(self, p):
        """(u, v, depth) of a world point"""
        r = Vector(p) - self.C; d = r.dot(self.fw)
        return (0.5 + r.dot(self.rt) / (2 * self.tanh * d), 0.5 + r.dot(self.up) / (2 * self.tanv * d), d)

    # ------------------------------------------------------------------------------------------------ props
    def model(self, aid, u=0.7, depth=3.0, yaw=0.0, scale=1.0, z=0.0, name=None, at=None, only=None, v=None):
        """a real scanned prop (Poly Haven model `aid`), standing on the ground at (u, depth). yaw in degrees; scale 1
        is its real size in Data's world."""
        p = Vector(at) if at is not None else self.spot(u, v, z) if v is not None else self.at(u, depth, z)
        self._n += 1
        o = FX.ph_model(aid, loc=tuple(p), rot=(0, 0, math.radians(yaw)), scale=U * scale, name=name or f"{aid} {self._n}", only=only)
        self.things[o.name] = o
        for x in [o] + list(o.children_recursive): x["scanned"] = True
        return o

    def real(self, what, u=0.7, depth=3.0, yaw=0.0, height=None, z=0.0, name=None, at=None, pick=0, snow=False, coat=None):
        """A THING IS A REAL MODEL, NOT CODE SHAPES (caaleb 2026-12-14, of tube cows and box fences: "the way we're
        building assets is shit ... it doesn't look real"). `what` is a kind in tools/data3d/assets/models.json ("cow",
        "pickup", "house"...; `pick` chooses among its models) or an Objaverse uid. It stands on the ground at (u, depth)
        or `at`, turned `yaw` degrees (0: its front faces -Y, as the kit's cars; the catalogue's `turn` squares each model to
        that), at its REAL height in metres (the catalogue's, or `height`) in Data's world."""
        import json as _j
        cat = _j.loads(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models.json")).read())
        es = cat.get(what) or [e for k in cat.values() for e in k if e["uid"] == what]
        if not es: raise KeyError(f"no real model for {what!r}: find one (python tools/data3d/assets/ovfind.py search ...) and pick it")
        e = es[pick % len(es)]
        p = Vector(at) if at is not None else self.at(u, depth, z)
        self._n += 1
        o = FX.ov_model(e["uid"], loc=tuple(p), yaw=math.radians(yaw + e.get("turn", 0)), height=(height or e["height"]) * U,
                        name=name or f"{what} {self._n}", drop=tuple(e.get("drop", ())), snow=snow)
        self.things[o.name] = o
        for x in [o] + list(o.children_recursive): x["scanned"] = True     # surface.py leaves a real model as it is
        if coat:                            # what lies on it (pollen, snow, ash, dust) is grown from its own surface
            kw = dict(coat) if isinstance(coat, dict) else ({} if coat is True else dict(col=coat))
            self.things[o.name + " coat"] = FX.coating(f"{o.name} dust coat", o, **kw)
        return o

    def _real_for(self, o):
        """THE THING HE WORKS IS A REAL MODEL TOO (operator, 2026-12-21: "you could tell, oh, he's going to touch this
        thing because it looks completely different than everything else"). A hand-built stand-in handed to a hands-on
        verb is swapped for the catalogue's scanned model when its name says what it is ("yard bin" -> trash_bin,
        "garden gate" -> ...): the model takes its place, footprint and height, and rides the same object."""
        import json as _j
        if o.get("scanned") or any(x.get("scanned") for x in o.children_recursive): return o
        cat = _j.loads(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models.json")).read())
        nm = " " + o.name.lower().replace("_", " ") + " "; words = {k: (k.replace("_", " "),) + tuple(cat[k][0].get("aka", ())) for k in cat}
        hit = [k for k, ws in words.items() if any(f" {w} " in nm for w in ws)]
        if not hit:
            print(f"HANDBUILT shot {self.G.get('SHOT')}: he works {o.name!r}, which is code shapes with no scanned model by that name: find one (assets/ovfind.py) or name it for what it is", flush=True)
            return o
        kind = max(hit, key=len); bpy.context.view_layer.update()
        cs = self._extent(o); lo = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs)))
        hi = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs))); mid = (lo + hi) / 2
        m = self.real(kind, at=(mid.x, mid.y, lo.z), yaw=math.degrees(o.matrix_world.to_euler().z), height=max(0.05, (hi.z - lo.z) / U), name=o.name + " model")
        bpy.context.view_layer.update()
        for x in [o] + list(o.children_recursive):
            if x.type == 'MESH' and not x.get("scanned"): x.hide_render = True; x.hide_viewport = True; x.data = bpy.data.meshes.new(x.name + " gone")
        m.parent = o; m.matrix_parent_inverse = o.matrix_world.inverted(); o["scanned"] = True
        print(f"SWAP shot {self.G.get('SHOT')}: the hand-built {o.name!r} is the scanned {kind} now", flush=True)
        return o

    def grove(self, models, n, u=(-0.4, 1.4), depth=(2.0, 20.0), scale=(0.8, 1.2), clear=1.0, seed=0, name="grove"):
        """A PLACE IS BUILT FROM REAL THINGS (caaleb 2026-12-12: "our film brain sucks"; a jungle of sphere trees on
        capsules read as a toy). n real scanned models (Poly Haven ids, taken in turn) stood on the ground across the
        frame (u) from `depth` near to far, each turned and sized at random in `scale`, none within `clear` metres of
        him. The near ones are the foreground layer, the far ones close the sky. Returns them."""
        rnd = random.Random(seed); out = []; k = 0; tries = 0
        while len(out) < n and tries < n * 20:
            tries += 1
            d = depth[0] + (depth[1] - depth[0]) * rnd.random() ** 1.3
            p = self.at(rnd.uniform(*u), d)
            if Vector((p.x, p.y)).length < clear: continue
            out.append(self.model(models[k % len(models)], at=tuple(p), yaw=rnd.uniform(0, 360), scale=rnd.uniform(*scale),
                                  name=f"{name} {models[k % len(models)]} {k}"))
            k += 1
        return out

    def kit(self, element, u=None, depth=None, z=0.0, **kw):
        """an element of the realism kit (fire, smoke_column, steam, dust_puff, house, car, truck, lava_pool, embers
        ...) at (u, depth): its first argument (base / loc / origin / centre) is put there"""
        fn = getattr(FX, element)
        if u is not None:
            p = self.at(u, depth, z)
            import inspect
            first = [a for a in inspect.signature(fn).parameters if a in ("base", "loc", "origin", "centre")]
            if first: kw[first[0]] = (p.x, p.y) if first[0] == "centre" else tuple(p)
        return fn(**kw)

    def parts(self, o):
        o = o["root"] if isinstance(o, dict) and "root" in o else o
        if isinstance(o, dict): return [x for x in o.get("objects", []) if hasattr(x, "type")]
        return [x for x in [o] + list(o.children_recursive) if x.type in ('MESH', 'FONT', 'CURVE')]

    # ------------------------------------------------------------------------------------------------ what the world does
    def _float_props(self):
        """every object whose location is keyed to travel, that no hand holds, that does not fall (s.fall, s.debris), and
        that no s.move(by=...) gave a cause: a prop moving by itself"""
        caused = set(self.grips) | getattr(self, "_caused", set())
        arm = self.data.arm if self.data is not None else None
        arms = {arm} | {p_.arm for p_ in getattr(self, "_people", [])}        # the others in the story move themselves, as he does
        cand = [o for o in bpy.context.scene.objects if o.type in ('MESH', 'EMPTY', 'FONT', 'CURVE') and o.name not in caused
                and o.animation_data and o.animation_data.action and o not in arms and o.parent not in arms and not o.name.startswith("debris")
                and not any(w in o.name.lower() for w in ("dust", "smoke", "fire", "steam", "flash", "glow", "puff"))]
        def ancestors(o):
            while o.parent is not None: o = o.parent; yield o
        names = {o.name for o in cand}
        cand = [o for o in cand if not any(a.name in caused or a.name in names or a in arms for a in ancestors(o))]   # a part rides its parent: the parent answers for it
        if not cand: return []
        first = {}; far = {}
        for f in range(1, self.NF + 1, 3):                      # sampled the way the render sees it (Blender 5's layered actions have no flat fcurves)
            self.sc.frame_set(f)
            for o in cand:
                p = o.matrix_world.translation.copy()
                if o.name not in first: first[o.name] = p
                far[o.name] = max(far.get(o.name, 0.0), (p - first[o.name]).length)
        self.sc.frame_set(1)
        out = [(n, tr) for n, tr in far.items() if tr > 0.08]
        return out

    MOVERS = ("hand", "self", "machine", "hinge", "wind", "water", "slide")

    def move(self, o, keys, ease=True, by=None):
        """keys: [(t, location, rotation_euler_degrees or None)]; keyed every frame between them (eased).
        by: WHAT moves it, one of MOVERS: "hand" (a hand in the picture carries or pushes it), "self" (a person, an
        animal or a vehicle moving itself), "machine" (a machine in the picture drives it), "hinge" (a door or lid on
        its hinge), "wind", "water", "slide" (it slides down something it rests on). A loose prop moved with no `by`
        is reported at done() as FLOAT (operator, 2026-12-03, of gold bars flying one by one off a counter into a box
        with nobody touching them: "how the gold moves and exist in the world")."""
        if by is not None and by not in self.MOVERS: raise ValueError(f"move(by={by!r}): one of {self.MOVERS}")
        if by is not None: self._caused = getattr(self, "_caused", set()) | {o.name}
        ks = [(self.T(t), Vector(loc), None if rot is None else Vector([math.radians(a) for a in rot])) for t, loc, rot in keys]
        r0 = Vector(o.rotation_euler)
        for (ta, la, ra), (tb, lb, rb) in zip(ks, ks[1:]):
            for f in range(_F(ta), _F(tb) + 1):
                u = ((f - 1) / FPS - ta) / max(1e-6, tb - ta); e = _ease(u) if ease else max(0.0, min(1.0, u))
                o.location = la.lerp(lb, e); o.keyframe_insert("location", frame=f)
                if ra is not None or rb is not None:
                    a = ra if ra is not None else r0; b = rb if rb is not None else a
                    o.rotation_euler = Euler(a.lerp(b, e)); o.keyframe_insert("rotation_euler", frame=f)
        return o

    def fall(self, o, start, end, t0, t1, spin=(0, 0, 0), bounce=0.0):
        """o falls from `start` to `end` between t0 and t1 under gravity's curve (it speeds up; it does not ease in to
        land), turning by `spin` degrees on the way; bounce: how high it hops once after it lands (metres)"""
        t0, t1 = self.T(t0), self.T(t1); a, b = Vector(start), Vector(end); r0 = Vector(o.rotation_euler)
        sp = Vector([math.radians(x) for x in spin]); self._caused = getattr(self, "_caused", set()) | {o.name}
        o.location = a; o.keyframe_insert("location", frame=1)
        for f in range(_F(t0), _F(t1) + 1):
            u = max(0.0, min(1.0, ((f - 1) / FPS - t0) / max(1e-6, t1 - t0)))
            o.location = a.lerp(b, u * u); o.keyframe_insert("location", frame=f)
            o.rotation_euler = Euler(r0 + sp * u); o.keyframe_insert("rotation_euler", frame=f)
        if bounce:
            tb = 0.12 + 0.45 * math.sqrt(bounce)
            for f in range(_F(t1), _F(t1 + tb) + 1):
                u = ((f - 1) / FPS - t1) / tb; o.location = b + Vector((0, 0, bounce * 4 * u * (1 - u))); o.keyframe_insert("location", frame=f)
        return t1

    def appear(self, o, t, show=True):
        """o (and its parts) is in the picture only from t (show=False: only until t)"""
        f = _F(self.T(t))
        for x in ([o] + list(o.children_recursive)) if hasattr(o, "children_recursive") else self.parts(o):
            x.hide_render = show; x.keyframe_insert("hide_render", frame=max(1, f - 1))
            x.hide_render = not show; x.keyframe_insert("hide_render", frame=f)

    def dust(self, p, t, w=1.0, h=1.2, dur=1.8, col=(0.72, 0.68, 0.62), dens=1.5, seed=0.0):
        """a puff of dust at p from t (plaster, soil, ash by its colour)"""
        d = FX.dust_puff(tuple(p), w=w, h=h, t0=self.T(t), dur=dur, col=col, dens=dens, seed=seed)
        for o in d["objects"]: o.visible_shadow = False; o.visible_diffuse = False      # its box must not shade the photographed ground
        return d

    def flash(self, p, t, power=400.0, col=(1.0, 0.85, 0.6), dur=0.35, r=0.3, name="flash"):
        """a burst of light at p at t that dies away over dur (an impact, a spark, a bolt)"""
        t = self.T(t); ld = bpy.data.lights.new(name, 'POINT'); ld.color = col; ld.shadow_soft_size = r; ld.energy = 0.0
        o = bpy.data.objects.new(name, ld); o.location = tuple(p); bpy.context.collection.objects.link(o)
        for f in range(1, self.NF + 1):
            x = (f - 1) / FPS - t; ld.energy = power * math.exp(-4.0 * x / dur) if x >= 0 else 0.0; ld.keyframe_insert("energy", frame=f)
        return o

    def glow(self, p, power=30.0, col=(1.0, 0.5, 0.15), keys=None, r=0.25, name="glow"):
        """a lamp at p (what a glowing thing casts); keys [(t, 0..1)] brings it up and down"""
        ld = bpy.data.lights.new(name, 'POINT'); ld.color = col; ld.shadow_soft_size = r; ld.energy = power
        o = bpy.data.objects.new(name, ld); o.location = tuple(p); bpy.context.collection.objects.link(o)
        if keys:
            ks = [(self.T(t), v) for t, v in keys]
            for f in range(1, self.NF + 1):
                x = (f - 1) / FPS; v = ks[0][1] if x <= ks[0][0] else ks[-1][1]
                for (ta, va), (tb, vb) in zip(ks, ks[1:]):
                    if ta <= x <= tb: v = va + (vb - va) * _ease((x - ta) / max(1e-6, tb - ta))
                ld.energy = power * v; ld.keyframe_insert("energy", frame=f)
        return o

    def shake(self, t, amp=0.03, dur=0.5):
        """the lens jolts at t (an impact felt): it is still LOCKED, it only shudders and settles"""
        self._shakes.append((self.T(t), amp, dur))

    def push(self, t0, t1, to, k=0.3, look=None):
        """THE LENS CREEPS IN (judge 2026-12-12 on the jellyfish drum: "push in on the drum as it slows and stops"). The
        same lens, no cut: between shares t0 and t1 it dollies k of the way from where it stands toward `to` on one
        smooth ease, and its aim turns toward `look` (a world point; None keeps the aim). Pushes chain in order, and an
        impact's shudder (s.shake) rides on top of the path."""
        self._pushes = getattr(self, "_pushes", []) + [(self.T(t0), self.T(t1), Vector(to), k, None if look is None else Vector(look))]

    # ------------------------------------------------------------------------------------------- the director's camera
    # caaleb 2026-12-12: "every scene should feel like it was directed by a real director ... to show how big something
    # is, start semi-close on Data then zoom way out to reveal the big thing he was standing next to". The hero's framing
    # is where a move LANDS (or starts); these are the moves a beat picks by what it has to make the viewer feel.
    def reveal(self, t0, t1, tight=0.5, face=(0.5, 0.55)):
        """SCALE: the shot opens semi-close on him (`tight` of the frame tall, his face at `face`), holds, and between
        shares t0 and t1 pulls way back to the hero framing, revealing what he was standing next to"""
        d = self.data
        c0 = self.C + (Vector((0, 0, 0.55)) - self.C) * 0.6
        C, L = compose.frame_data(d, c0, Vector((0.0, 0.0, 0.55)), self.lens, face_at=face, height=tight, t=0.0, fps=FPS)
        C.z = max(0.12, C.z)
        self._open = (self.T(t0), self.T(t1), Vector(C), (Vector(L) - Vector(C)).normalized())

    def subject(self, what, weight=2.0):
        """a thing this shot is ABOUT (a world point or an object): no caption is laid over it"""
        if what is not None: SUBJECTS.append((what if hasattr(what, "matrix_world") else Vector(what), float(weight)))

    def crane(self, t0, t1, rise, look=None, k=0.0, to=None):
        """CAUSE TO EFFECT: the lens rises `rise` metres (and dollies k toward `to`) while its aim turns up to `look`,
        from his hands to what they set off"""
        base = self.C if to is None else Vector(to)
        self.subject(look, 3.0); self.subject(to, 3.0)
        tgt = self.C + (base - self.C) * k + Vector((0, 0, rise))
        self._pushes = getattr(self, "_pushes", []) + [(self.T(t0), self.T(t1), tgt, 1.0, None if look is None else Vector(look))]

    def orbit(self, t0, t1, deg, about=None):
        """the lens circles `deg` degrees around `about` (default: him) keeping it centred: a slow arc that turns a
        flat backdrop into a place with depth"""
        self._orbits = getattr(self, "_orbits", []) + [(self.T(t0), self.T(t1), math.radians(deg),
                                                         Vector(about) if about is not None else Vector((0, 0, 0.55)))]

    def dolly_zoom(self, t0, t1, k=0.4):
        """DREAD: the lens dollies k of the way in to him while the lens widens to keep him the same size, so the world
        behind him swells and warps (the vertigo shot). k < 0 pulls out and the world closes in."""
        self._dz = (self.T(t0), self.T(t1), k)

    def rack(self, t0, t1, to, back=None):
        """DISCOVERY: a shallow lens, focus on him, then between t0 and t1 the focus pulls to `to` (a world point or an
        object) so what he has seen sharpens as he goes soft; back=(t2, t3) pulls it back to him"""
        self.subject(to, 3.0)
        self._racks = getattr(self, "_racks", []) + [(self.T(t0), self.T(t1), to, None if back is None else (self.T(back[0]), self.T(back[1])))]
        self.cam.data.dof.use_dof = True; self.cam.data.dof.aperture_fstop = 2.0

    def _cam_path(self):
        """the camera for every frame: an opening reveal, the pushes and cranes in order, the orbits, a dolly zoom,
        then the shudders on top; the lens length and the focus are keyed with it"""
        pushes = getattr(self, "_pushes", []); opn = getattr(self, "_open", None); orbs = getattr(self, "_orbits", [])
        dz = getattr(self, "_dz", None); racks = getattr(self, "_racks", [])
        fol = getattr(self, "_follow", None)
        moving = bool(pushes or opn or orbs or dz or fol)
        if not (moving or self._shakes or racks): return
        C0 = self.cam.location.copy(); A0 = self.cam.matrix_world.to_3x3() @ Vector((0, 0, -1)); L0 = self.cam.data.lens
        him = lambda: self.data.pos() + Vector((0, 0, 0.5))
        sm = lambda x, a, b: (lambda u: u * u * (3 - 2 * u))(max(0.0, min(1.0, (x - a) / max(1e-6, b - a))))
        for f in range(1, self.NF + 1):
            x = (f - 1) / FPS; pos = C0.copy(); aim = A0.copy(); lens = L0
            if fol:
                self.sc.frame_set(f); hp_ = self.data.pos()
                w = 1.0 if fol[0] <= x <= fol[1] else 0.0
                if x > fol[1]: self.sc.frame_set(_F(fol[1])); hp_ = self.data.pos(); w = 1.0
                elif x < fol[0]: self.sc.frame_set(_F(fol[0])); hp_ = self.data.pos(); w = 1.0
                pos = pos + Vector((hp_.x, hp_.y, 0.0)) * (fol[2] * w)
            if opn:
                a, b, Cs, As = opn; u = sm(x, a, b)
                pos = Cs.lerp(C0, u); aim = As.lerp(A0, u).normalized()
            for t0, t1, to, k, look in pushes:
                u = sm(x, t0, t1)
                end = pos + (to - pos) * k
                if look is not None: aim = aim.lerp((look - end).normalized(), u).normalized()
                pos = pos.lerp(end, u)
            for t0, t1, ang, pv in orbs:
                u = sm(x, t0, t1); r = Matrix.Rotation(ang * u, 4, 'Z')
                pos = pv + (r @ (pos - pv)); aim = (r.to_3x3() @ aim).normalized()
            if dz:
                t0, t1, k = dz; u = sm(x, t0, t1); tg = Vector((0, 0, 0.55))
                d0 = (tg - pos).length; pos = pos + (tg - pos) * (k * u); d1 = (tg - pos).length
                lens = L0 * d1 / max(1e-6, d0)
            off = Vector()
            for t, amp, dur in self._shakes:
                if x >= t:
                    kk = math.exp(-5.0 * (x - t) / dur)
                    off += Vector((amp * math.sin(2 * math.pi * 13 * (x - t)), 0, amp * 0.8 * math.sin(2 * math.pi * 17 * (x - t) + 1.0))) * kk
            self.cam.location = pos + off; self.cam.keyframe_insert("location", frame=f)
            if moving:
                self.cam.rotation_euler = aim.to_track_quat('-Z', 'Y').to_euler(); self.cam.keyframe_insert("rotation_euler", frame=f)
            if dz:
                self.cam.data.lens = lens; self.cam.data.keyframe_insert("lens", frame=f)
            if moving or racks:
                self.sc.frame_set(f)
                fd = (him() - pos).length
                for t0, t1, to, back in racks:
                    tp = Vector(to.matrix_world.translation) if hasattr(to, "matrix_world") else Vector(to)
                    u = sm(x, t0, t1)
                    if back: u *= 1.0 - sm(x, back[0], back[1])
                    fd = fd + ((tp - pos).length - fd) * u
                self.cam.data.dof.focus_distance = fd; self.cam.data.dof.keyframe_insert("focus_distance", frame=f)
        if dz: self.cam.data.lens = L0
        self.sc.frame_set(1)

    def debris(self, p, n, t, mat, speed=2.2, size=(0.02, 0.07), seed=0, spread=1.0, up=1.0, ground_z=0.0, life=None):
        """n broken pieces thrown from p at t on real arcs, tumbling, coming to rest on the ground. mat: a material
        (FX.ph_mat("plastered_wall") for plaster, a roof tile's, a plank's). Returns the pieces."""
        t = self.T(t); rnd = random.Random(seed); out = []; g = 9.81 * U
        for k in range(n):
            s = rnd.uniform(*size); o = FX.block(f"debris {self._n} {k}", tuple(p), s, mat, rnd, squash=rnd.uniform(0.25, 0.8))
            self._caused = getattr(self, "_caused", set()) | {o.name}
            a = rnd.uniform(0, 2 * math.pi); v = Vector((math.cos(a) * spread, math.sin(a) * spread, rnd.uniform(0.3, 1.0) * up)) * speed * rnd.uniform(0.4, 1.0)
            spin = Vector((rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-9, 9))); r0 = Vector((rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6)))
            p0 = Vector(p); rest_t = None; rest_p = None
            o.hide_render = True; o.keyframe_insert("hide_render", frame=max(1, _F(t) - 1)); o.hide_render = False; o.keyframe_insert("hide_render", frame=_F(t))
            for f in range(_F(t), self.NF + 1):
                x = (f - 1) / FPS - t
                if rest_t is None:
                    q = p0 + v * x + Vector((0, 0, -0.5 * g * x * x))
                    if q.z <= ground_z + s * 0.3 and x > 0.05: rest_t = x; q.z = ground_z + s * 0.3; rest_p = q.copy()
                else: q = rest_p
                o.location = q; o.keyframe_insert("location", frame=f)
                xx = x if rest_t is None else rest_t
                o.rotation_euler = Euler(r0 + spin * xx); o.keyframe_insert("rotation_euler", frame=f)
            out.append(o)
        self._n += 1
        return out

    # ------------------------------------------------------------------------------------------------ what he does about it
    def act(self, beats):
        """his performance, in order: [(t, what, arg)]
          "look", target      his head and eyes go to a thing, a point, or "lens"
          an emotion          happy surprised alarmed sad worried determined wry angry: the whole body plays it
          a gesture           shrug whoa wave thumbs_up
          "step", (dx, dy)    he walks that far (metres; +x frame right, +y away from the lens) over about a second
          "recoil", (dx, dy)  the event drives him back that far, fast, arms up (lens frame: +x right, +y away); free his hands first
          "walk", point       he walks to a point (s.at(u, depth))
          "turn", degrees     he turns on the spot to that yaw
          "face", name        only his face changes (neutral happy pleased surprised worried alarmed sad wry ...)
          "talk", seconds     he says something"""
        d = self.data; last_t = 0.0
        for b in sorted(beats, key=lambda b: self.T(b[0])):
            t = self.T(b[0]); what = b[1]; arg = b[2] if len(b) > 2 else None; hold = b[3] if len(b) > 3 else None
            if what == "look":
                self.sc.frame_set(_F(t)); bpy.context.view_layer.update()       # where the thing IS at that moment
                p = self.C if isinstance(arg, str) and arg == "lens" else self._point(arg)
                d.look_at(Vector(p), t, max_yaw=55, max_pitch=45)
            elif what in EMOTES:
                h = hold if hold is not None else 0.9          # a hand that is carrying a thing (handle) keeps it: the body plays the emotion
                d.perform(what, t, hold=h, arms=not self._busy(t - 0.4, t + h + 0.6))
            elif what in GESTURES:
                h = hold if hold is not None else 0.7; busy = self._busy(t - 0.4, t + h + 0.6)
                if len(busy) < 2: d.act(what, t, dur=0.3, hold=h, side=({"L", "R"} - busy).pop() if busy else "R")
            elif what == "step":
                p0 = d._obj_loc(t)[0]; tgt = (p0.x + arg[0], p0.y + arg[1]); yaw_keep = d._obj_loc(t)[1]
                t1 = t + (hold if hold is not None else max(0.7, 1.6 * math.hypot(*arg)))
                d.walk_to(tgt, t, t1); d.turn_to(math.degrees(yaw_keep), t1, t1 + 0.35)
            elif what == "recoil":
                # THE EVENT MOVES HIM (every look and judge of trashgeyser, 2026-12-21/22: "Data stands rigid in profile
                # and hardly reacts while garbage rains around him ... give him a physical reaction: thrown back,
                # ducking"). He is driven back (dx, dy) fast, arms up, still facing what hit him. His hands must be
                # free by then (s.lever(until=), a haul or shove that has ended): a hand on a job cannot fly up.
                if self._busy(t - 0.1, t + 1.0):            # a hand still on a job (a haul carries to the end of the shot): the body cannot be thrown off it
                    print(f"RECOIL {self.name if hasattr(self, 'name') else ''}: a hand is on a job at {t:.2f}s, so only his face reacts; end the job first (lever(until=))", flush=True)
                    d.expression("alarmed", t, t + 1.5); last_t = max(last_t, t); continue
                hold_arms = len(b) > 4 and b[4]            # arms up too: only from a stance where the raise clears his coat (it brushed it by 3 cm from the lever stance)
                p0, yaw_keep = d._obj_loc(t)[0], d._obj_loc(t)[1]
                t1 = t + (hold if hold is not None else max(0.45, 0.9 * math.hypot(*self._lens_xy(arg)[:2])))
                q = self._lens_xy(arg); n = 8                       # knocked back on his heels: he never turns away (a walk turned him and whipped his head)
                # HE STAYS IN THE PICTURE (preview judge 2026-12-23, of a 0.4 m recoil from a mark a third of the way
                # in: "against the left edge, partly cropped"). The throw is shortened until his body is still
                # RECOIL_EDGE inside the frame at the lens of that moment; the event moves him, it does not lose him.
                try:
                    from bpy_extras.object_utils import world_to_camera_view as _w2c_
                    f_ = self.sc.frame_current; self.sc.frame_set(_F(t1)); bpy.context.view_layer.update()
                    k_ = 1.0
                    for _ in range(8):
                        u_ = _w2c_(self.sc, self.cam, Vector((p0.x + q.x * k_, p0.y + q.y * k_, 0.25))).x
                        if RECOIL_EDGE <= u_ <= 1.0 - RECOIL_EDGE: break
                        k_ *= 0.7
                    self.sc.frame_set(f_)
                    if k_ < 1.0: print(f"RECOIL: shortened to {k_:.2f} of {tuple(arg)} so he stays in frame (u {u_:.2f})", flush=True); q = q * k_
                except Exception as ex_: print(f"RECOIL: frame check skipped ({ex_})", flush=True)
                for k in range(n + 1):
                    u = k / n; e = 1.0 - (1.0 - u) ** 2.2
                    d._kobj(t + (t1 - t) * u, loc=(p0.x + q.x * e, p0.y + q.y * e), rot=yaw_keep)
                d.perform("alarmed", t, hold=max(1.6, self.DUR - t + 1.0), arms=bool(hold_arms) and not self._busy(t - 0.6, t + 2.0), pace=0.5)   # held to the cut: letting it go inside the shot measured as a twitch
            elif what == "walk":
                p = self._point(arg); t1 = t + (hold if hold is not None else 1.4)
                d.walk_to((p[0], p[1]), t, t1)
            elif what == "turn":
                d.turn_to(arg, t, t + (hold if hold is not None else 0.5))
            elif what == "face":
                d.expression(arg, t, t + (hold if hold is not None else 1.5))
            elif what == "talk":
                d.talk(t, t + float(arg or 1.2))
            else:
                raise SystemExit(f"director: no act {what!r} (look, step, recoil, walk, turn, face, talk, {', '.join(EMOTES + GESTURES)})")
            last_t = max(last_t, t)
        self._acts = beats

    # HE IS PART OF THE PLACE (caaleb 2026-12-19: "he's always standing in the same spot ... he has no life ... he feels
    # like he's not part of the thing"). hero() composes the lens on his MARK, and every shot used to begin and end
    # with him planted on it. These let a shot be blocked like a scene: he comes in from somewhere, works at his mark,
    # crosses to a second place, and the lens can travel with him. Call enter() right after hero(), before any hand
    # work (a hand point is measured where he stands at that moment), and go() after the hand work has let go.
    def _lens_xy(self, p):
        """(right, away) metres from his mark, in the lens's own frame, as a world point on the ground"""
        fh = Vector((self.fw.x, self.fw.y, 0)).normalized(); rt = Vector((self.rt.x, self.rt.y, 0)).normalized()
        return rt * p[0] + fh * p[1]

    def enter(self, frm, t1=0.3, t0=0.0, yaw=None):
        """he starts at `frm` (right, away) from his mark and walks to it between shares t0 and t1, then squares up to
        the shot's yaw (or `yaw`): he ARRIVES at the thing he is about to work"""
        d = self.data; p = self._lens_xy(frm)
        if p.length < 0.05: return
        dirn = (-p).normalized()
        d._kobj(0.0, loc=(p.x, p.y, 0.0), rot=math.atan2(dirn.x, -dirn.y))
        d.walk_to((0.0, 0.0), self.T(t0), self.T(t1))
        d.turn_to(self.yaw if yaw is None else yaw, self.T(t1), self.T(t1) + 0.4)
        self._settle = self.T(t1) + 0.45

    def go(self, to, t0, t1, yaw=None):
        """he walks from where he stands to `to` (right, away from his mark) between shares t0 and t1 and, with `yaw`,
        turns to it on arrival: he crosses to the next thing, backs off from the fire, chases what rolled away"""
        d = self.data; p = self._lens_xy(to)
        d.walk_to((p.x, p.y), self.T(t0), self.T(t1))
        if yaw is not None: d.turn_to(yaw, self.T(t1), self.T(t1) + 0.4)

    # HIS HANDS DO THE EVENT (caaleb 2026-12-19: "[Data] just stands there while things happen around him ... he feels
    # like he's not part of the thing"). Seven outside looks of one story read a lever post, a valve wheel and a button
    # box beside the action as "a pole that does nothing". These verbs put both hands ON the thing that changes and
    # place the thing where his hands will be, so a shot written with one passes the physical checks without a hunt
    # for the spot (stories/handson proves each of them). Pick the verb at the SCRIPT stage: the beat is the verb.
    def _corners(self, o):
        import compose as _c
        bpy.context.view_layer.update()
        return [Vector(c) for c in _c.corners(self.parts(o) or [o])] or [o.matrix_world.translation.copy()]

    def _hands_mid(self, grip, t):
        return (self.hand_point("R", grip, t) + self.hand_point("L", grip, t)) / 2

    def bring(self, o, grip, t, toward=None, gap=0.045, centre=False):
        """stand the thing where his two hands will be at share t: its near face `gap` past his palms along `toward`
        (right, away; default: the way he faces), centred on him across that line. centre=True puts its MIDDLE at his
        palms instead (a thing he carries). Its height is left alone. Returns the ground shift applied."""
        hm = self._hands_mid(grip, t)
        if toward is None:
            f = Vector(self.data.forward()); dirn = Vector((f[0], f[1], 0)).normalized()
        else: dirn = self._lens_xy(toward).normalized()
        side = Vector((-dirn.y, dirn.x, 0)); cs = self._corners(o)
        along = [c.dot(dirn) for c in cs]; across = [c.dot(side) for c in cs]
        a0 = (min(along) + max(along)) / 2 if centre else min(along) - gap
        sh = dirn * (hm.dot(dirn) - a0) + side * (hm.dot(side) - (min(across) + max(across)) / 2)
        o.location = Vector(o.location) + Vector((sh.x, sh.y, 0)); bpy.context.view_layer.update()
        return sh

    def _ride(self, o, T0, p0):
        """the thing travels exactly as far over the ground as he does from second T0 on"""
        home = Vector(o.location); d = self.data
        for f in range(1, self.NF + 1):
            self.sc.frame_set(max(f, _F(T0))); q = d.pos() - p0
            o.location = home + Vector((q.x, q.y, 0.0)); o.keyframe_insert("location", frame=f)
        self._caused = getattr(self, "_caused", set()) | {o.name}

    def shove(self, o, by, t0, t1, grip=(0.82, 0.2, -0.1), hold=None, place=True):
        """HE PUSHES IT THERE HIMSELF: both hands on the thing in front of him, he walks `by` (right, away) between
        shares t0 and t1 leaning into it, and the thing travels exactly as far as he does (the blade, the cart, the
        boulder, the door). place=True stands it at his palms first (s.bring); he has to face the way he pushes (hero
        yaw, or enter(yaw=)), and enter() has to end about 0.18 of the shot before t0 so his arms have time. His hands
        stay on it until `hold` (a share; default: the end of the shot). A lens that follows him fully cancels the push
        on screen: s.follow(0.5..0.75, t0, t1). Call BEFORE s.act()."""
        o = self._real_for(o); self.subject(o, 1.0)
        d = self.data; T0, T1 = self.T(t0), self.T(t1)
        p0 = d._obj_loc(T0)[0].copy(); v = self._lens_xy(by)
        if place: self.bring(o, grip, max(0.0, t0 - 0.01), toward=by)
        d.walk_to((p0.x + v.x, p0.y + v.y), T0, T1, pushing=True)
        self._ride(o, T0, p0)
        tg = max(0.0, t0 - 0.03); te = 1.0 if hold is None else hold; n = max(8, int((te - tg) * 60))
        for sd in ("R", "L"):
            e = bpy.data.objects.new(f"{o.name} grip {sd}", None); bpy.context.collection.objects.link(e)
            self.handle(e, [(tg + (te - tg) * i / n, grip) for i in range(n + 1)], side=sd, back=None if hold is None else 0.5, both=False, under=0.0, lead=0.5)
        self.grips = tuple(self.grips) + tuple(x.name for x in [o] + list(self.parts(o) or []))
        self._settle = T1
        return o

    def lean(self, o, t0, t1, grip=(0.82, 0.2, -0.1), step=0.05, hold=None, r=0.0, place=True):
        """HE SHOVES A THING THAT STANDS FAST: both hands go onto it and at share t0 he steps `step` into it (the tree
        he shakes, the wall, the stuck door, the boulder that will not move). It does not travel; key what his shove
        does to it (the sway, the cloud, the fruit falling) from t1. place=True stands its ORIGIN `r` (its radius: a
        trunk's, a post's) plus a palm's gap beyond where his hands END, so a tree is placed by its trunk and not by
        its crown. He has to face it (hero yaw). Call BEFORE s.act()."""
        o = self._real_for(o); self.subject(o, 1.0)
        d = self.data; T0, T1 = self.T(t0), self.T(t1)
        p0 = d._obj_loc(T0)[0].copy(); f = Vector(d.forward()); f = Vector((f[0], f[1], 0)).normalized()
        if place:
            hm = self._hands_mid(grip, max(0.0, t0 - 0.01)); q = hm + f * (step + 0.045 + r)
            o.location = Vector((q.x, q.y, o.location.z)); bpy.context.view_layer.update()
        d.walk_to((p0.x + f.x * step, p0.y + f.y * step), T0, T1, pushing=True)
        tg = max(0.0, t0 - 0.03); te = 1.0 if hold is None else hold; n = max(8, int((te - tg) * 60))
        for sd in ("R", "L"):
            e = bpy.data.objects.new(f"{o.name} grip {sd}", None); bpy.context.collection.objects.link(e)
            self.handle(e, [(tg + (te - tg) * i / n, grip) for i in range(n + 1)], side=sd, back=None if hold is None else 0.5, both=False, under=0.0, lead=0.5)
        self.grips = tuple(self.grips) + tuple(x.name for x in [o] + list(self.parts(o) or []))
        self._caused = getattr(self, "_caused", set()) | {o.name}
        self._settle = T1
        return o

    def _extent(self, o):
        """the world corners of every mesh of a thing, whatever scale its scan was imported at (compose.corners skips a
        tiny-scaled mesh as keyed off, which left a scanned sack with no width and both hands on one point)"""
        bpy.context.view_layer.update()
        return [x.matrix_world @ Vector(c) for x in (self.parts(o) or [o]) if x.type == 'MESH' for c in x.bound_box] or [o.matrix_world.translation.copy()]

    def _fit_carry(self, o, grip, t, inset=0.03):
        """a carried thing is put where BOTH hands really reach it: he holds it by the NEAR end of its two sides (the
        way a person carries a crate: the load is out in front, past his elbows, not hugged into his chest), its
        middle lifted to palm height whatever height the story built it at, and brought in from `grip` until neither
        arm has to lock out straight. A load of any depth then fits by itself; one too wide for him is said so here.
        Returns how far behind its middle (along the way he faces) his hands sit."""
        d = self.data; fw = grip[0]; last = None; back = 0.0
        for _ in range(12):
            g = (fw, grip[1], grip[2]); hm = self._hands_mid(g, t)
            f = Vector(d.forward()); f = Vector((f[0], f[1], 0)).normalized(); side = Vector((-f.y, f.x, 0))
            cs = self._extent(o); ac = [c.dot(side) for c in cs]; al = [c.dot(f) for c in cs]; zs = [c.z for c in cs]
            sh = f * (hm.dot(f) - (min(al) + inset)) + side * (hm.dot(side) - (min(ac) + max(ac)) / 2)
            o.location = Vector(o.location) + Vector((sh.x, sh.y, hm.z - (max(zs) + min(zs)) / 2)); bpy.context.view_layer.update()
            hw = min((max(ac) - min(ac)) / 2, 0.2)
            back = max(0.0, (max(al) - min(al)) / 2 - inset); M = d.arm.matrix_world; worst = 0.0
            for sd, sg in (("L", 1), ("R", -1)):
                sh = M @ d.pb[f"arm.{sd}"].head
                L = (d.pb[f"arm.{sd}"].bone.length + d.pb[f"fore.{sd}"].bone.length) * M.to_scale().z
                worst = max(worst, ((hm + side * (sg * hw)) - sh).length / L)
            last = (fw, hw, worst)
            if worst <= 1.12 or fw <= 0.45: break
            fw -= 0.05
        print("CARRY %s: held %.2f of an arm out, hands %.2f m apart, reach %.0f%% of his arm%s" % (o.name, last[0], 2 * last[1], 100 * last[2], "" if last[2] <= 1.3 else " -> TOO WIDE for him to carry; make it narrower"), flush=True)
        return back

    def haul(self, o, by, t0, t1, grip=(0.62, 0.0, -0.3), place=True):
        """HE CARRIES IT ACROSS: the thing sits between his two hands in front of his chest and he walks `by` (right,
        away) with it between shares t0 and t1 (the sandbag to the wall, the crate to the truck, the block onto the
        pile). It moves rigidly with his body, so his arms do not stutter the way a palm-carried prop does through a
        walk. place=True centres it on his palms first; it is in his hands from the first frame, so open the shot on
        him already holding it (or s.appear it). Keep it lighter-looking than he is tall. Call BEFORE s.act()."""
        o = self._real_for(o); self.subject(o, 1.0)
        d = self.data; T0, T1 = self.T(t0), self.T(t1)
        p0 = d._obj_loc(T0)[0].copy(); v = self._lens_xy(by)
        back = self._fit_carry(o, grip, max(0.0, t0 - 0.01)) if place else 0.0
        cs = self._extent(o); f = Vector(d.forward()); f = Vector((f[0], f[1], 0)).normalized(); side = Vector((-f.y, f.x, 0))
        ac = [c.dot(side) for c in cs]; zs = [c.z for c in cs]
        hw = min((max(ac) - min(ac)) / 2, 0.2); mid = Vector(o.matrix_world.translation)
        al = [c.dot(f) for c in cs]
        off = Vector((0, 0, (max(zs) + min(zs)) / 2 - mid.z)) + f * ((max(al) + min(al)) / 2 - mid.dot(f) - back) + side * ((max(ac) + min(ac)) / 2 - mid.dot(side))
        d.walk_to((p0.x + v.x, p0.y + v.y), T0, T1, pushing=True)
        self._ride(o, T0, p0)
        for sd, sg in (("L", 1), ("R", -1)):
            def fn(t, o=o, sg=sg):
                self.sc.frame_set(_F(t)); bpy.context.view_layer.update()
                return o.matrix_world.translation + off + side * (sg * hw)
            d.reach(sd, fn, 0.0, self.DUR, back=None)
            self._held = getattr(self, "_held", []) + [(sd, -0.5, self.DUR + 1.0)]
        self.grips = tuple(self.grips) + tuple(x.name for x in [o] + list(self.parts(o) or []))
        self._settle = T1
        return o

    def lever(self, o, t0, throw=0.14, dur=0.05, side="R", where=(0.32, 0.5, -0.05), place=True, first=None, until=None):
        """HE THROWS THE HANDLE THAT IS ON THE THING ITSELF: `o` is the handle (build it on the machine's own flank,
        never on a post beside it). His `side` hand takes it as he arrives and at share t0 pulls it down `throw`; it
        stays down in his hand. place=True moves the handle to his palm (s.hand_point(side, where)); move the machine
        by the same shift it returns so the handle stays on it. Returns that shift. Call BEFORE s.act()."""
        hp = self.hand_point(side, where, max(0.0, t0 - 0.02)); sh = Vector((0, 0, 0))
        if place:
            cs = self._corners(o); c = sum(cs, Vector()) / len(cs)
            rz = (max(x.z for x in cs) - min(x.z for x in cs)) / 2                 # his palm rests ON the handle, not in it
            sh = Vector((hp.x - c.x, hp.y - c.y, hp.z - (rz + 0.045) - c.z)); o.location = Vector(o.location) + sh
            bpy.context.view_layer.update()
        p = Vector(o.location); dn = p - Vector((0, 0, throw))
        g = bpy.data.objects.new(f"{o.name} grip", None); bpy.context.collection.objects.link(g)
        down = (where[0], where[1], where[2] - throw / max(1e-6, (hp - self.hand_point(side, (where[0], where[1], where[2] - 1.0), max(0.0, t0 - 0.02))).length))
        ts = first if first is not None else max(0.02, min(t0 - 0.06, (getattr(self, "_settle", 0.0) / self.DUR) + 0.08))
        n = 40; keys = []
        for k in range(n + 1):
            t = ts + ((until or 1.0) - ts) * k / n; u = min(1.0, max(0.0, (t - t0) / dur)); u = u * u * (3 - 2 * u)
            keys.append((t, tuple(where[i] + (down[i] - where[i]) * u for i in range(3))))
        # until=share: he LETS GO then, so what the lever sets off can move him (s.act "recoil"); else he holds it down
        self.handle(g, keys, side=side, back=None if until is None else 0.45, both=False, under=0.0, lead=0.9)
        self.move(o, [(0.0, p, None), (t0, p, None), (t0 + dur, dn, None), (1.0, dn, None)], by="hand")
        return sh

    def crank(self, o, t0, t1, turns=1.25, r=None, side="R", start=90.0):
        """HE WINDS IT: `o` is a wheel or crank that faces the lens, built within his `side` hand's reach (hero yaw
        about 40; centre it on s.hand_point(side, (0.5, 0.55, -0.1)), r about 0.06, one turn in 0.45 of the shot) and
        joined by an axle to the machine it drives, whose body starts 0.14 beyond his shoulder (stories/handson shot 4). His hand rides its
        rim round `turns` times between shares t0 and t1 and the wheel turns with it. Returns [(share, degrees)] so
        the thing it drives can be keyed from the same turn. Call BEFORE s.act()."""
        cs = self._corners(o); c = sum(cs, Vector()) / len(cs)
        rt = Vector((self.rt.x, self.rt.y, 0)).normalized(); fw = Vector((self.fw.x, self.fw.y, 0)).normalized()
        if r is None: r = 0.8 * (max(x.dot(rt) for x in cs) - min(x.dot(rt) for x in cs)) / 2
        from mathutils import Quaternion
        o.rotation_mode = 'QUATERNION'; q0 = o.rotation_quaternion.copy()
        g = bpy.data.objects.new(f"{o.name} grip", None); bpy.context.collection.objects.link(g)
        n = max(24, int(48 * turns)); out = []; pts = []
        for k in range(n + 1):
            u = k / n; e = u * u * u * (u * (6 * u - 15) + 10); deg = 360.0 * turns * e; a = math.radians(start - deg)
            t = t0 + (t1 - t0) * u
            pts.append((t, c + (rt * math.cos(a) + Vector((0, 0, 1)) * math.sin(a)) * r - fw * 0.015)); out.append((t, deg))
            o.rotation_quaternion = Quaternion(fw, math.radians(deg)) @ q0
            o.keyframe_insert("rotation_quaternion", frame=_F(self.T(t)))
        o.rotation_quaternion = q0; o.keyframe_insert("rotation_quaternion", frame=1)
        ts = max(0.02, min(t0 - 0.06, (getattr(self, "_settle", 0.0) / self.DUR) + 0.08))
        self.handle(g, [(ts, pts[0][1])] + pts + [(1.0, pts[-1][1])], side=side, back=None, both=False, under=0.0, lead=0.9)
        self._caused = getattr(self, "_caused", set()) | {o.name}
        self.grips = tuple(self.grips) + tuple(x.name for x in [o] + list(self.parts(o) or []))
        return out

    def follow(self, k=1.0, t0=0.0, t1=1.0):
        """THE LENS TRAVELS WITH HIM: it trucks k of the way he moves off his mark between shares t0 and t1 (1.0 keeps
        him where hero() framed him; 0.5 lets him cross half the frame), so a walk can cover real ground"""
        self._follow = (self.T(t0), self.T(t1), k)

    # HE DOES IT (the showrunner held the first two daily shorts, 44 and 57, as `decorative_mascot`: "Data only reacts
    # and gestures in every scene ... He never drops, carries or compares the fragment himself". act() had no verb
    # that puts a hand on a thing, so he could not.)
    HAND_AT = {"chest": (0.55, -0.3, -0.25), "show": (0.8, -0.15, 0.05), "up": (0.35, 0.1, 0.8), "out": (0.25, 0.75, 0.05),
               "low": (0.45, 0.1, -0.6)}       # (toward where he faces, out to that side, up) as shares of his arm

    def _busy(self, ta, tb):
        """which of his hands are carrying something between ta and tb (seconds)"""
        return {sd for sd, a, b in getattr(self, "_held", []) if a < tb and b > ta}

    def hand_point(self, side, where, t=0.0):
        """a point his `side` hand can hold a thing at: a name from HAND_AT, or (forward, out, up) shares of his arm"""
        d = self.data; self.sc.frame_set(_F(self.T(t))); bpy.context.view_layer.update()
        M = d.arm.matrix_world; sh = M @ d.pb[f"arm.{side}"].head
        L = (d.pb[f"arm.{side}"].bone.length + d.pb[f"fore.{side}"].bone.length) * M.to_scale().z
        fw = Vector(d.forward()); fw = Vector((fw[0], fw[1], 0)).normalized()
        rt = sh - M @ d.pb[f"arm.{'L' if side == 'R' else 'R'}"].head; rt = Vector((rt.x, rt.y, 0)).normalized()   # out to THAT side: from the other shoulder to this one
        a, b, c = self.HAND_AT[where] if isinstance(where, str) else where
        return sh + (fw * a + rt * b + Vector((0, 0, c))) * L * 0.92

    CARRY_W = 0.16          # wider than this across the lens, a thing he carries is held in both hands

    def _carry(self, o, ps, keys, back, hw, gz, rt, weight=0.0):
        """both hands on it, one on each side at its middle height; it sits between them"""
        d = self.data
        def mid(t, w):
            if isinstance(w, (str, tuple)):
                return (self.hand_point("L", w, t) + self.hand_point("R", w, t)) / 2 - Vector((0, 0, gz))
            return Vector(w)
        pts = [(t, mid(t, w)) for t, w in keys]
        if weight:                                         # heavy: it settles lower in his hands once lifted, with a dip as the weight comes on
            pts = [pts[0]] + [(t, p - Vector((0, 0, 0.035 * weight))) for t, p in pts[1:]]
            if len(pts) > 1:
                ta, pa = pts[0]; tb, pb = pts[1]; tm = ta + 0.35 * (tb - ta)
                pts.insert(1, (tm, pa.lerp(pb, 0.35) - Vector((0, 0, 0.03 * weight))))
        self.move(o, [(t, p, None) for t, p in pts], by="hand")
        t0, t1 = self.T(keys[0][0]), self.T(keys[-1][0])
        for sd, sg in (("L", -1), ("R", 1)):
            def fn(t, o=o, sg=sg):
                self.sc.frame_set(_F(t)); bpy.context.view_layer.update()
                return o.matrix_world.translation + Vector((0, 0, gz)) + rt * (sg * hw)
            d.reach(sd, fn, t0, t1, back=back)
            self._held = getattr(self, "_held", []) + [(sd, t0 - 0.5, t1 + (back or 0.0) if back is not None else self.DUR + 1.0)]
        self.grips = tuple(self.grips) + tuple(x.name for x in [o] + list(ps))
        return o

    def handle(self, o, keys, side="R", back=0.45, under=None, both=None, weight=0.0, lead=0.4):
        """HE moves the thing with his own hand. keys: [(t, where)] in order; `where` is a hand_point name ("chest", "show", "up",
        "out", "low"), a tuple (forward, out, up) of shares of his arm, or a world point as a Vector (where the thing
        rests: a table top, a crate). The
        thing rides his palm from the first key to the last, then his arm falls back (back=None: he keeps holding it).
        A thing he picks up or sets down has to be within his reach: on something at hand height, never on the floor.
        Call it BEFORE s.act(); declare the event with s.happens(..., moves=[o]) and the cause check finds his hand on it.
        both: he carries it in BOTH hands, one on each side of it, the way a person carries a box, a tray or a drawer.
        By default anything wider than CARRY_W across the lens is carried that way (operator, 2026-12-03, of the gold
        bars short, where a drawer of gold rode in front of his belly on one hidden hand: "look at how data interacts
        with any prop"). A one-handed palm under a wide thing reads as the thing floating.
        weight (0..1): how heavy it is; a heavy load dips as it comes on and rides lower in his hands (gold, a battery,
        a sack of soil), so it is not carried like an empty box.
        lead: seconds his free hand takes to swing to the first key (more, for a calm first reach that is not a snap)."""
        d = self.data; ps = self.parts(o) or [o]
        if both is None or both:
            self.sc.frame_set(_F(self.T(keys[0][0]))); bpy.context.view_layer.update()
            import compose as _c
            cs = [Vector(c) for c in _c.corners(ps)]
            rt = Vector((self.rt.x, self.rt.y, 0)).normalized()
            if cs:
                ws = [c.dot(rt) for c in cs]; zs = [c.z for c in cs]
                hw = (max(ws) - min(ws)) / 2; gz = (max(zs) + min(zs)) / 2 - o.matrix_world.translation.z
                if both is None: both = 2 * hw > self.CARRY_W
            else:
                both = False
        if both:
            return self._carry(o, ps, keys, back, hw, gz, rt, weight)
        if under is None:                                        # his palm sits under the thing: half its height below its origin
            self.sc.frame_set(_F(self.T(keys[0][0]))); bpy.context.view_layer.update()
            import compose as _c
            zs = [c[2] for c in _c.corners(ps)] or [o.matrix_world.translation.z]
            under = max(0.0, o.matrix_world.translation.z - min(zs))
        off = Vector((0, 0, under))
        pts = [(t, self.hand_point(side, w, t) + off if isinstance(w, (str, tuple)) else Vector(w)) for t, w in keys]
        self.move(o, [(t, p, None) for t, p in pts], by="hand")
        t0, t1 = self.T(keys[0][0]), self.T(keys[-1][0])
        def fn(t, o=o, off=off):
            self.sc.frame_set(_F(t)); bpy.context.view_layer.update(); return o.matrix_world.translation - off
        d.reach(side, fn, t0, t1, back=back, lead=lead, after=getattr(self, "_settle", 0.0))
        self._held = getattr(self, "_held", []) + [(side, t0 - 0.5, t1 + (back or 0.0) if back is not None else self.DUR + 1.0)]
        self.grips = tuple(self.grips) + tuple(x.name for x in [o] + list(ps))
        return o

    def press(self, o, times, side="R", depth=0.025, lift=0.07, dur=0.05, hover=0.02, back=0.4, lead=0.4):
        """HE presses a thing that stays where it is built: a button, a plunger, a key, a stamp pad. times: [t] shares
        of the shot. The thing only dips `depth` at each press and springs back; HIS HAND travels: it waits `hover`
        above it, lifts `lift`, comes down onto it, and lifts off again. Never s.handle a fixed thing: it would ride
        his palm (operator, 2026-12-02: "The button sticks to his hand. The button should be seated ... and then his
        hand moves"). The thing must be within his reach (build it at s.hand_point). Call BEFORE s.act()."""
        d = self.data; bpy.context.view_layer.update()
        import compose as _c
        ps = self.parts(o) or [o]; home = Vector(o.location); zs = [c[2] for c in _c.corners(ps)] or [o.matrix_world.translation.z]
        top = Vector((o.matrix_world.translation.x, o.matrix_world.translation.y, max(zs)))
        times = sorted(times); D_ = self.T(dur)
        def dip(t):                                               # 0 at rest, 1 fully down, seconds
            for tp in (self.T(x) for x in times):
                if tp - D_ * 0.35 <= t <= tp + D_: return 1.0 - abs(t - tp) / (D_ * 0.35 if t < tp else D_)
            return 0.0
        def up(t):                                                # how far his palm is above the thing's top, seconds
            best = lift
            for tp in (self.T(x) for x in times):
                if abs(t - tp) < D_ * 2.2: best = min(best, lift * _ease(max(0.0, abs(t - tp) - D_ * 0.2) / (D_ * 2.0)))
            return best
        for f in range(1, self.NF + 1):
            o.location = home - Vector((0, 0, depth * max(0.0, dip((f - 1) / FPS)))); o.keyframe_insert("location", frame=f)
        t0, t1 = max(0.0, self.T(times[0]) - D_ * 4), min(self.DUR, self.T(times[-1]) + D_ * 3)
        def fn(t):
            return top + Vector((0, 0, hover * 0 + up(t) - depth * max(0.0, dip(t))))
        d.reach(side, fn, t0, t1, lead=lead, back=back, after=getattr(self, "_settle", 0.0))       # back: seconds his hand takes to fall relaxed after the last press
        self._held = getattr(self, "_held", []) + [(side, t0 - 0.5, t1 + 0.4)]
        self.grips = tuple(self.grips) + tuple(x.name for x in [o] + list(ps))
        return o

    def _point(self, x):
        if isinstance(x, dict): x = x.get("root") or x.get("objects", [None])[0]
        if hasattr(x, "matrix_world"):
            ps = [x.matrix_world.translation] if x.type == 'EMPTY' and not x.children else None
            if ps is None:
                import compose as _c
                cs = [Vector(c) for c in _c.corners(self.parts(x))] if self.parts(x) else []
                cs = cs or [o.matrix_world.translation.copy() for o in self.parts(x)] or [x.matrix_world.translation.copy()]
                return sum(cs, Vector()) / len(cs)
            return ps[0]
        return Vector(x)

    # ------------------------------------------------------------------------------------------------ hand it over
    def happens(self, what, objs, t0, t1=None, moves=None, whole=False):
        """declare the beat's EVENT for the measured checks: what happens (words), to which things, from t0 to t1"""
        ps = []
        for o in (objs if isinstance(objs, (list, tuple)) else [objs]): ps += self.parts(o)
        opt = {"whole": whole, "hero": False}
        if moves: opt["moves"] = True if moves is True else sum((self.parts(o) for o in moves), [])
        self.conseq.append((what, ps, self.T(t0), self.T(t1) if t1 is not None else self.DUR, opt))

    def tether(self, name, a, b, r=0.015, m=None, sag=0.12, a_at=(0, 0, 0), b_at=(0, 0, 0), n=14, floor=0.0):
        """a hose, a rope, a cable, a halyard: a line whose two ENDS stay on the two things it joins on every frame
        (caaleb 2026-12-12, of a fire hose that left the nozzle in Data's hand: "the hose doesn't connect to the bottom
        of it, or the part that's in his hand ... we take so many shortcuts"). `a` and `b` are objects (the end rides
        `a_at` in that object's own axes) or fixed world points. It hangs in a sag between them, never through the floor,
        and is keyed at done(), after every hand and prop has moved. tether.check measures both ends in PHYS; a line
        built by hand that moves (capsules parented to a nozzle) is refused there."""
        cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 3
        cu.use_fill_caps = True
        sp = cu.splines.new('POLY'); sp.points.add(n - 1)
        o = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(o)
        if m is not None: cu.materials.append(m)
        self._tethers = getattr(self, "_tethers", []) + [dict(obj=o, a=a, b=b, a_at=Vector(a_at), b_at=Vector(b_at), sag=sag, r=r, floor=floor)]
        self._caused = getattr(self, "_caused", set()) | {o.name}
        return o

    @staticmethod
    def tether_end(e, at):
        return (e.matrix_world @ at) if hasattr(e, "matrix_world") else Vector(e)

    def _key_tethers(self):
        tl = getattr(self, "_tethers", [])
        if not tl: return
        for f in range(1, self.NF + 1):
            self.sc.frame_set(f); bpy.context.view_layer.update()
            for t in tl:
                pa, pb = self.tether_end(t["a"], t["a_at"]), self.tether_end(t["b"], t["b_at"])
                pts = t["obj"].data.splines[0].points; n = len(pts); span = (pb - pa).length
                for i, p in enumerate(pts):
                    u = i / (n - 1); q = pa.lerp(pb, u) - Vector((0, 0, t["sag"] * span * 4 * u * (1 - u)))
                    if 0 < i < n - 1: q.z = max(q.z, t["floor"] + t["r"])
                    p.co = (q.x, q.y, q.z, 1.0); p.keyframe_insert("co", frame=f)
        self.sc.frame_set(1)

    def done(self):
        d = self.data
        # the land beyond the set (FX.far_land): every outdoor shot gets it unless the story built one or says "far_land": false
        if (self.G.get("SCRIPT") or {}).get("far_land", True) is not False and getattr(self, "_env", None) is None \
                and not any(o.name.startswith("far land") for o in bpy.data.objects):
            try:
                import fx_kit as _FX
                self._far = _FX.far_land(centre=(self.C.x, self.C.y), seed=len(self.name))["land"]
            except Exception as _e: print(f"FAR LAND {self.name}: not built ({_e})", flush=True)
        d.alive(0.0, self.DUR + 0.3)
        d.finish()
        for k_, p_ in enumerate(getattr(self, "_people", [])):       # the others in the story live and breathe like him
            p_.alive(0.0, self.DUR + 0.3, seed=7 + k_); p_.finish()
        self._key_tethers()
        self.cam.data.dof.focus_distance = (d.pos() + Vector((0, 0, 0.5)) - self.C).length
        thr = getattr(self, "_through", None) is not None
        if thr: self._set_through()
        self._ground_feet()
        self._balance()
        if getattr(self, "_far", None) is not None:          # the hills carry trees, set on them once the horizon has its height
            try:
                import fx_kit as _FX
                back = self.C - self.fw * 400.0
                protos = [self.real(w, at=(back.x, back.y, -60.0), name=f"far land {w} proto") for w in ("oak", "spruce")]
                bpy.context.view_layer.update()
                n = len(_FX.far_trees(self._far, protos, self.C, Vector((self.fw.x, self.fw.y, 0)).normalized(), seed=len(self.name),
                                          clear=getattr(self, "far_clear", ())))        # s.far_clear = [(x, y, r)]: where the story's own far thing stands
                print(f"FAR LAND {self.name}: {n} trees on the hills", flush=True)
            except Exception as _e: print(f"FAR LAND {self.name}: no trees ({_e})", flush=True)
        if getattr(self, "_cuts", None): self._key_cuts()
        if not thr:
            self._foreground()
            self._cam_path()                                    # the director's moves (reveal, push, crane, orbit, dolly zoom, rack) and the shudders
        import surface                                       # the event is the richest surface in the frame, never a flat block (surface.py)
        heroes = []
        for _w, ps, *_r in self.conseq: heroes += [p for p in ps if hasattr(p, "type")]
        surface.dress(heroes, d)
        fl = self._float_props()
        print(f"FLOAT {self.name}: " + ("; ".join(f"{n} travels {tr:.2f} m with nothing moving it" for n, tr in fl) + " -> FAIL: a hand, a machine or gravity moves a prop, never nothing (s.move(..., by=...), s.handle, s.fall)" if fl else "every moving prop has a cause -> OK"), flush=True)
        return dict(lanes=[], kiosks=[], place=self.name, light=self._light, data=d, rest=1, grips=self.grips, cutaway=None,
                    boxes=[], conseq=self.conseq, no_blur=False,
                    touch=tuple(getattr(self, "touch", ())),      # pairs a story puts INTO each other on purpose (clipping.props)
                    tethers=list(getattr(self, "_tethers", [])))    # hoses, ropes, cables with both ends held (tether.check)
