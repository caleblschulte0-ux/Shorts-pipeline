"""The LOOK: 'kinda real, clean, professional' - not clay, not toon, not chrome. One place for materials, lights and
render settings. Materials are looked up by NAME from scene_kit's cache and restyled here."""
import os as _o, sys as _s; _s.path.insert(0, _o.path.dirname(_o.path.dirname(_o.path.abspath(__file__)))); from clock import FPS   # the one clock
import bpy, math, os
from mathutils import Vector
import scene_kit as K

def _nodes(m):
    m.use_nodes = True; nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None); return nt, bsdf

def _tex_noise(nt, scale=40.0, detail=4.0, rough=0.6):
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
    return n

def _bump(nt, bsdf, src, strength=0.08, distance=0.002):
    b = nt.nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = distance
    nt.links.new(src, b.inputs["Height"]); nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"]); return b

def _ramp(nt, src, a, b):
    r = nt.nodes.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = a; r.inputs["To Max"].default_value = b
    nt.links.new(src, r.inputs["Value"]); return r.outputs["Result"]

def _mix_col(nt, bsdf, fac, col2, amount=0.3):
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MIX'
    base = bsdf.inputs["Base Color"].default_value[:]
    mx.inputs["A"].default_value = base; mx.inputs["B"].default_value = col2
    src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].is_linked else None
    if src is not None: nt.links.new(src, mx.inputs["A"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = amount
    nt.links.new(fac, mul.inputs[0]); nt.links.new(mul.outputs[0], mx.inputs["Factor"])
    nt.links.new(mx.outputs["Result"], bsdf.inputs["Base Color"]); return mx

def _get(name):
    return bpy.data.materials.get(name)

def restyle():
    # floor: speckled lino, satin, low-frequency scuff patches
    m = _get("floor")
    if m:
        nt, b = _nodes(m)
        if b:
            b.inputs["Roughness"].default_value = 0.18; b.inputs["Specular IOR Level"].default_value = 0.6; b.inputs["Coat Weight"].default_value = 0.35; b.inputs["Coat Roughness"].default_value = 0.12   # polished vinyl: the ceiling lights lie in it
            spk = _tex_noise(nt, 90, 3, 0.6); tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], spk.inputs["Vector"])
            sharp = _ramp(nt, spk.outputs["Fac"], -1.2, 2.2)      # noise Fac sits near 0.5: stretch it so the speckle shows
            cl = nt.nodes.new("ShaderNodeClamp"); nt.links.new(sharp, cl.inputs["Value"])
            _mix_col(nt, b, cl.outputs["Result"], (0.42, 0.41, 0.4, 1), 0.45)
            scuff = _tex_noise(nt, 0.6, 3, 0.7); nt.links.new(tc.outputs["Object"], scuff.inputs["Vector"])
            rr = nt.nodes.new("ShaderNodeMath"); rr.operation = 'MULTIPLY_ADD'; rr.inputs[1].default_value = 0.2; rr.inputs[2].default_value = 0.1
            nt.links.new(scuff.outputs["Fac"], rr.inputs[0]); nt.links.new(rr.outputs[0], b.inputs["Roughness"])
            # grout is recessed: the brick node's Fac is 1 in the mortar; invert it into a bump with the speckle on top
            brk = next((n for n in nt.nodes if n.type == 'TEX_BRICK'), None)
            if brk is not None:
                inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'MULTIPLY_ADD'; inv.inputs[1].default_value = -1.0; inv.inputs[2].default_value = 1.0
                nt.links.new(brk.outputs["Fac"], inv.inputs[0])
                ad = nt.nodes.new("ShaderNodeMath"); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = 0.08
                nt.links.new(spk.outputs["Fac"], ad.inputs[0]); nt.links.new(inv.outputs[0], ad.inputs[2])
                _bump(nt, b, ad.outputs[0], 0.5, 0.004)
                # the mortar is matt
                mr = nt.nodes.new("ShaderNodeMath"); mr.operation = 'MULTIPLY_ADD'; mr.inputs[1].default_value = 0.6
                nt.links.new(brk.outputs["Fac"], mr.inputs[0]); nt.links.new(rr.outputs[0], mr.inputs[2]); nt.links.new(mr.outputs[0], b.inputs["Roughness"])
            else: _bump(nt, b, spk.outputs["Fac"], 0.04, 0.0005)
    for name in ("counter", "laminate", "counter edge"):
        m = _get(name)
        if m:
            nt, b = _nodes(m)
            if b:
                b.inputs["Roughness"].default_value = 0.38
                g = _tex_noise(nt, 18, 6, 0.8); g2 = nt.nodes.new("ShaderNodeMapping"); 
                _mix_col(nt, b, g.outputs["Fac"], (0.6, 0.55, 0.48, 1), 0.12); _bump(nt, b, g.outputs["Fac"], 0.03, 0.0004)
    for name in ("shelf", "plank", "rack", "rack shelf", "aisle shelf", "kiosk body", "register", "counter edge", "light frame"):
        m = _get(name)
        if m:
            nt, b = _nodes(m)
            if b:
                b.inputs["Roughness"].default_value = 0.42; b.inputs["Specular IOR Level"].default_value = 0.5
                geo = nt.nodes.new("ShaderNodeNewGeometry"); pt = _ramp(nt, geo.outputs["Pointiness"], 0.0, 1.0)
                mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.52; mr.inputs["From Max"].default_value = 0.6; nt.links.new(geo.outputs["Pointiness"], mr.inputs["Value"])
                _mix_col(nt, b, mr.outputs["Result"], (0.75, 0.75, 0.75, 1), 0.35)        # edges catch the light: paint worn to the primer
                n = _tex_noise(nt, 60, 3, 0.6); rr = nt.nodes.new("ShaderNodeMath"); rr.operation = 'MULTIPLY_ADD'; rr.inputs[1].default_value = 0.2; rr.inputs[2].default_value = 0.32
                nt.links.new(n.outputs["Fac"], rr.inputs[0]); nt.links.new(rr.outputs[0], b.inputs["Roughness"])
                _bump(nt, b, n.outputs["Fac"], 0.02, 0.0003)
    for name in ("cart metal", "belt rail", "rail", "pole", "basket metal", "hub"):
        m = _get(name)
        if m:
            nt, b = _nodes(m)
            if b:
                b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = 0.42; b.inputs["Anisotropic"].default_value = 0.6   # brushed, not chrome
                b.inputs["Base Color"].default_value = (0.66, 0.67, 0.69, 1)
                n = _tex_noise(nt, 400, 2, 0.5); 
                rr = nt.nodes.new("ShaderNodeMath"); rr.operation = 'MULTIPLY_ADD'; rr.inputs[1].default_value = 0.1; rr.inputs[2].default_value = 0.38
                nt.links.new(n.outputs["Fac"], rr.inputs[0]); nt.links.new(rr.outputs[0], b.inputs["Roughness"])
    m = _get("belt")
    if m:
        nt, b = _nodes(m)
        if b:
            b.inputs["Roughness"].default_value = 0.62; b.inputs["Base Color"].default_value = (0.05, 0.05, 0.055, 1)
            wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'Y'; wv.inputs["Scale"].default_value = 160; wv.inputs["Distortion"].default_value = 0.3
            tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
            _bump(nt, b, wv.outputs["Fac"], 0.25, 0.001)   # the ribs across a checkout belt
            n = _tex_noise(nt, 50, 3, 0.6); rr = nt.nodes.new("ShaderNodeMath"); rr.operation = 'MULTIPLY_ADD'; rr.inputs[1].default_value = 0.2; rr.inputs[2].default_value = 0.52
            nt.links.new(n.outputs["Fac"], rr.inputs[0]); nt.links.new(rr.outputs[0], b.inputs["Roughness"])
    for m in bpy.data.materials:
        if m.name == "reg screen" or m.name.startswith("kiosk screen"):
            nt, b = _nodes(m)
            if b:
                b.inputs["Roughness"].default_value = 0.06; b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.03
                if m.name == "reg screen": b.inputs["Emission Color"].default_value = (0.55, 0.78, 1.0, 1); b.inputs["Emission Strength"].default_value = 1.0   # kiosk screens are KEYED by the stager
    for name in ("paper bag", "bag"):
        m = _get(name)
        if m:
            nt, b = _nodes(m)
            if b:
                b.inputs["Roughness"].default_value = 0.85; n = _tex_noise(nt, 120, 3, 0.6); _bump(nt, b, n.outputs["Fac"], 0.1, 0.001)
    for name in ("uniform", "apron", "pants", "lanyard"):
        m = _get(name)
        if m:
            nt, b = _nodes(m)
            if b:
                b.inputs["Roughness"].default_value = 0.85; b.inputs["Sheen Weight"].default_value = 0.4; b.inputs["Sheen Roughness"].default_value = 0.5; b.inputs["Specular IOR Level"].default_value = 0.2
                wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.inputs["Scale"].default_value = 900; wv.inputs["Distortion"].default_value = 1.5
                tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
                _bump(nt, b, wv.outputs["Fac"], 0.06, 0.0002)   # a weave
    m = _get("counter")
    if m:   # laminate with a faint speckle and a satin
        nt, b = _nodes(m)
        if b: b.inputs["Coat Weight"].default_value = 0.3; b.inputs["Coat Roughness"].default_value = 0.25
    m = _get("wall")
    if m:
        nt, b = _nodes(m)
        if b:
            b.inputs["Roughness"].default_value = 0.9; n = _tex_noise(nt, 160, 3, 0.6); _bump(nt, b, n.outputs["Fac"], 0.06, 0.0008)
    m = _get("Data / teal")
    if m:
        nt, b = _nodes(m)
        if b:
            b.inputs["Roughness"].default_value = 0.45; b.inputs["Specular IOR Level"].default_value = 0.3   # soft, no plastic hotspot
            b.inputs["Subsurface Weight"].default_value = 0.12; b.inputs["Subsurface Radius"].default_value = (0.02, 0.012, 0.01)
            b.inputs["Coat Weight"].default_value = 0.0
            if os.environ.get("DATA_SKIN", "1") == "1":   # a real surface, not a CG ball: faint mottling and micro-bump, a touch rougher
                b.inputs["Roughness"].default_value = 0.55
                n = _tex_noise(nt, 90, 6, 0.65); _bump(nt, b, n.outputs["Fac"], 0.04, 0.0006)
                n2 = _tex_noise(nt, 6, 3, 0.5); _mix_col(nt, b, n2.outputs["Fac"], (0.05, 0.16, 0.13, 1), 0.12)
    m = _get("Coat / warm ivory")
    if m:
        nt, b = _nodes(m)
        if b:
            b.inputs["Roughness"].default_value = 0.8; b.inputs["Sheen Weight"].default_value = 0.3; b.inputs["Sheen Roughness"].default_value = 0.6; b.inputs["Specular IOR Level"].default_value = 0.2   # fabric
            n = _tex_noise(nt, 300, 2, 0.5); _bump(nt, b, n.outputs["Fac"], 0.05, 0.0004)
    m = _get("Frames / charcoal")
    if m:
        nt, b = _nodes(m)
        if b: b.inputs["Roughness"].default_value = 0.3; b.inputs["Coat Weight"].default_value = 0.5
    # product materials: desaturate a touch so the gondola reads as a store not a toy shop
    for m in bpy.data.materials:
        if m.name.startswith(("prod", "candy", "label")) and m.use_nodes:
            nt, b = _nodes(m)
            if b and not any(n.type == 'HUE_SAT' for n in nt.nodes):
                hs = nt.nodes.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = 0.72
                hs.inputs["Color"].default_value = b.inputs["Base Color"].default_value[:]
                nt.links.new(hs.outputs["Color"], b.inputs["Base Color"])


def lights(sc, data_follow=None):
    def area(name, loc, size, energy, col=(1, 1, 1), shape='SQUARE', size_y=None, aim=None):
        ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.color = col; ld.shape = shape; ld.size = size
        if size_y: ld.size_y = size_y
        o = bpy.data.objects.new(name, ld); o.location = loc; bpy.context.collection.objects.link(o)
        if aim is not None: o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        return o
    # ceiling panels: a row over the lanes, a row behind
    for x in (-1.6, -0.4, 0.8, 2.0, 3.2):
        for y in (-0.9, 0.6):
            area(f"panel {x}_{y}", (x, y, 2.45), 1.1, 12, (1.0, 0.97, 0.92), shape='RECTANGLE', size_y=0.3, aim=(x, y, 0))
    for x in (-3.4, -1.0, 1.4, 3.8, 6.2):   # the far store is lit too: rows of panels going off into the distance
        for y in (2.4, 3.8, 5.2, 6.6, 8.0):
            area(f"far panel {x}_{y}", (x, y, 2.45), 2.2, 30, (1.0, 0.97, 0.92), shape='RECTANGLE', size_y=0.6, aim=(x, y, 0))
    # shopfront daylight
    sd = bpy.data.lights.new("daylight", 'SUN'); sd.energy = 2.5; sd.angle = math.radians(8); sd.color = (1.0, 0.96, 0.9)
    so = bpy.data.objects.new("daylight", sd); bpy.context.collection.objects.link(so)
    so.rotation_euler = Vector((0.75, 0.25, -0.6)).to_track_quat('-Z', 'Y').to_euler()   # from camera-left-front and above: his shadow falls to camera-right where it is SEEN
    # window: big soft area from camera-left-front, half strength
    area("window", (-2.8, -2.6, 1.8), 3.2, 240, (0.95, 0.96, 1.0), shape='RECTANGLE', size_y=2.6, aim=(0.6, 0.3, 0.6))   # the big soft key: daylight through the shopfront side
    # cool fill from the right
    area("fill", (3.2, -2.6, 1.4), 2.0, 7, (0.85, 0.9, 1.0), aim=(0.8, 0.3, 0.5))
    # warm hero key following Data
    key = area("hero key", (0, -1, 1), 0.9, float(os.environ.get("HERO_KEY", "9")), (1.0, 0.93, 0.85), aim=(0, 0, 0.6))
    w = sc.world or bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        sky = w.node_tree.nodes.new("ShaderNodeTexSky"); sky.sky_type = 'SINGLE_SCATTERING'; sky.sun_elevation = math.radians(42); sky.sun_rotation = math.radians(200); sky.sun_intensity = 0.0; sky.altitude = 50
        w.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.02   # the open shopfront lets a little sky in; the sun itself is the SUN lamp
    return key


def follow_key(key, data, f0, f1):
    sc = data.sc
    for f in range(f0, f1 + 1):
        sc.frame_set(f); p = Vector(data.arm.location); fw = data.forward()
        side = Vector((fw.y, -fw.x, 0))  # camera side is -y always; key sits camera-left-front of him
        loc = p + Vector((-0.45, -0.95, 0.95)); key.location = loc; key.keyframe_insert("location", frame=f)
        aim = p + Vector((0, 0, 0.7)); key.rotation_euler = (aim - loc).to_track_quat('-Z', 'Y').to_euler(); key.keyframe_insert("rotation_euler", frame=f)


def share():
    """PC_SHARE: the part of caaleb's PC a render may use (caaleb 2026-12-12: "This is getting half the PC ... 50% ...
    If it needs like some extra on the graphics cards when it's rendering a final 3D thing, fine"). Unset: all of it."""
    try:
        return min(1.0, max(0.1, float(os.environ.get('PC_SHARE', '1'))))
    except ValueError:
        return 1.0


def share_cpu(sc):
    """half the PC's cores, at below-normal priority so his own programs always come first"""
    k = share()
    if k >= 1.0: return
    sc.render.threads_mode = 'FIXED'; sc.render.threads = max(1, int((os.cpu_count() or 2) * k))
    if os.name == 'nt':
        try:
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)   # BELOW_NORMAL
        except Exception as e:
            print("PC_SHARE: could not lower priority:", e, flush=True)
    print(f"PC_SHARE {k:.2f}: {sc.render.threads} CPU threads, below-normal priority", flush=True)


IDLE_S = 600   # nobody has touched the PC's mouse or keyboard for this long: he is not using it


def pc_idle_s():
    """seconds since the last mouse or keyboard input on caaleb's PC (Windows GetLastInputInfo); None elsewhere"""
    if os.name != 'nt': return None
    try:
        import ctypes

        class LII(ctypes.Structure):
            _fields_ = [('cbSize', ctypes.c_uint), ('dwTime', ctypes.c_uint)]
        li = LII(); li.cbSize = ctypes.sizeof(LII)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)): return None
        return ((ctypes.windll.kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000.0
    except Exception:
        return None


def share_rest(seconds):
    """after a frame that took `seconds` on the graphics card, rest so the card works only PC_SHARE of the time --
    WHILE HE IS USING THE PC. The 50% rule (caaleb 2026-12-12) is there so his own programs stay fast; resting a card
    nobody is using only doubled every preview (3.5-4 h, pc_time.py run 49153095221) and made the PC look stalled
    (caaleb 2026-12-14: "why are things not in my PC by default? ... That's an issue that needs to be fixed").
    So: no input for IDLE_S -> no rest; any input -> half again from the next frame. A FINAL (PC_GPU_FULL=1) never rests."""
    k = share()
    if k >= 1.0 or os.environ.get('PC_GPU_FULL') == '1': return 0.0
    idle = pc_idle_s()
    if idle is not None and idle >= IDLE_S: return 0.0
    import time
    r = seconds * (1.0 / k - 1.0); time.sleep(r); return r


def gpu(sc):
    """CYCLES_DEVICE=OPTIX|CUDA renders on the graphics card (caaleb's PC, 2026-12-10); unset or no card stays CPU."""
    share_cpu(sc)
    want = os.environ.get('CYCLES_DEVICE', '').upper()
    if want not in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'): return False
    import bpy
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in (want, 'CUDA'):
        try:
            prefs.compute_device_type = kind; prefs.get_devices()
        except Exception:
            continue
        cards = [d for d in prefs.devices if d.type == kind]
        if not cards: continue
        for d in prefs.devices: d.use = d.type == kind
        sc.cycles.device = 'GPU'
        print("GPU", kind, [d.name for d in cards], flush=True); return True
    print("GPU", want, "asked for, none found: rendering on the CPU", flush=True); return False


def render_settings(sc, spp=24, pct=60, out=None):
    sc.render.engine = 'CYCLES'; cy = sc.cycles
    cy.device = 'CPU'; cy.samples = spp; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05
    cy.use_denoising = True; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.seed = 7; cy.use_animated_seed = False
    cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transparent_max_bounces = 16; cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.filter_width = 1.05
    gpu(sc)
    if os.environ.get('HQ'):   # the PC's graphics card makes the finer settings affordable (data3d_ship.yml where=pc)
        cy.adaptive_threshold = 0.01; cy.max_bounces = 12; cy.diffuse_bounces = 4; cy.glossy_bounces = 6
        cy.transmission_bounces = 8
        # NOT volume_bounces: 2 made every fire and smoke frame ~86 s on the card (zombiefire shot 1, run 49366573440,
        # 2026-12-14: an 18 h ETA for one preview). Light scattering twice inside smoke is invisible at phone size.
    cy.volume_bounces = 0; cy.volume_max_steps = 256   # a big column marches at most 256 steps a ray (default 1024)
    # Blender 5 renders volumes UNBIASED by default and then ignores every volume_step_rate in fx_kit (3.5 for gas):
    # biased ray marching is what those rates were tuned for, and it cut zombie fire's frame ~40% with no visible change
    try: cy.volume_biased = True
    except AttributeError: pass
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    if os.environ.get('PERSIST') == '1':   # keep the scene and its BVH on the card between frames (pc_time.py measures it)
        sc.render.use_persistent_data = True
    sc.render.resolution_x = 1080; sc.render.resolution_y = 1920; sc.render.resolution_percentage = pct; sc.render.fps = FPS
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = float(os.environ.get('EXPOSURE', '-0.4'))
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'
    if out: sc.render.filepath = out
