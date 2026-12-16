"""THE HERO IS NEVER A FLAT BLOCK (caaleb 2026-12-16, of the ice lake short: "the house in the background is like ultra
detailed and the main thing the ice block in the sky looks like 6 white polygons like where is the texture"; then: "I
need you to do a better job of designing the system that makes the videos").

The scanned models a shot places (s.real, s.model, Poly Haven) arrive textured and dense. The thing a beat is ABOUT is
often built by hand in the story's shots.py (a block of ice, a core of clay, a pump, a track) out of K.box / K.cyl /
K.sph with one flat K.mat colour: six faces and a single RGB value, standing next to a photographed house. That is
backwards: the eye goes to the event, so the event must be the richest surface in the frame.

So the director dresses every hand-built part of every s.happens() event at done(), with no call from the story:

- SURFACE: a flat material (no texture node) is given a real surface built from its own colour and name: colour
  variation at two scales, roughness that varies, a bump, and edges that catch light (Cycles pointiness). Its kind is
  read from the material/object name (ice, rock, clay, metal, wood, concrete, paint), so ice gets deep veins and
  frost, rock and clay get grit, metal gets brushing and wear, wood gets grain.
- SHAPE: a low-poly natural thing (ice, rock, clay, mud, snow, under LOWPOLY faces) is subdivided and displaced so it
  has a silhouette of its own, never a faceted lump; a manufactured box with no bevel gets one, so its edges catch the
  key light.

ONE WORLD (caaleb, same morning: "we should be giving everything more texture and feel and a better look ... we just
have random assets that look really good but out of place with the rest of the shit world"): the scanned models are
then pulled into the same world (`unify`): their colour is brought to the scene's saturation and value, and the same
weathering the hand-built surfaces wear (a broad grime and a fine grit in object space) is laid over them, with a
roughness floor so a glossy toy-like scan does not shine like plastic beside matte plaster. Everything in the frame
then reads as made of the same light, the same dust and the same age.

It never touches Data (his rig and coat are approved and fixed), a scanned model (it already has image textures), an
emitter, glass, a printed board or label, smoke or fluid, or anything already dressed. It is not a check and holds
nothing: it makes the surface, every time, for every story (no new gates, caaleb 2026-12-12)."""
import bpy

LOWPOLY = 400
KINDS = (   # first match wins; read from the material name, then the object name
    ("ice", ("ice", "glacier", "frost", "frozen", "serac", "berg")),
    ("snow", ("snow",)),
    ("lava", ("lava", "magma")),
    ("clay", ("clay", "mud", "silt", "sludge", "soil", "dirt", "core")),
    ("rock", ("rock", "stone", "boulder", "basalt", "cliff", "step", "pedestal", "column", "monument", "slab", "ash")),
    ("concrete", ("concrete", "cement", "pile", "pad", "tie", "curb", "kerb", "parapet", "plaster", "asphalt", "road")),
    ("metal", ("steel", "iron", "metal", "rail", "pipe", "tank", "chrome", "alumin", "copper", "brass", "gold", "mast")),
    ("wood", ("wood", "timber", "plank", "log", "shaft", "crate", "board")),
)
NATURAL = {"ice", "snow", "clay", "rock", "lava"}
SKIP_MAT = ("glass", "pane", "window", "water", "glow", "flame", "fire", "smoke", "steam", "dust", "spark", "ember", "lamp", "light",
            "screen", "label", "sign", "board ink", "ink", "text", "decal", "shadow")


def _kind(*names):
    s = " ".join(n.lower() for n in names if n)
    for k, keys in KINDS:
        if any(w in s for w in keys): return k
    return "paint"


def _flat(m):
    if m is None or not m.use_nodes or m.get("dressed"): return False
    nt = m.node_tree
    if any(n.type in ('TEX_IMAGE', 'TEX_NOISE', 'TEX_VORONOI', 'TEX_MUSGRAVE', 'TEX_WAVE', 'GROUP', 'TEX_ENVIRONMENT') for n in nt.nodes): return False
    b = nt.nodes.get("Principled BSDF")
    if b is None: return False
    if b.inputs["Emission Strength"].default_value > 0.05: return False
    if "Transmission Weight" in b.inputs and b.inputs["Transmission Weight"].default_value > 0.3: return False
    if b.inputs["Alpha"].default_value < 0.95: return False
    return not any(w in m.name.lower() for w in SKIP_MAT)


# kind: (big noise scale, fine scale, colour spread, rough spread, bump strength, edge lift)
LOOK = {"ice": (2.2, 18.0, 0.35, 0.12, 0.25, 0.25), "snow": (3.0, 30.0, 0.08, 0.1, 0.3, 0.1),
        "lava": (2.0, 14.0, 0.3, 0.15, 0.5, 0.0), "clay": (3.0, 40.0, 0.22, 0.2, 0.45, 0.05),
        "rock": (2.5, 30.0, 0.3, 0.2, 0.6, 0.12), "concrete": (3.0, 60.0, 0.16, 0.15, 0.3, 0.1),
        "metal": (6.0, 120.0, 0.12, 0.25, 0.08, 0.25), "wood": (4.0, 50.0, 0.25, 0.15, 0.25, 0.08),
        "paint": (3.0, 80.0, 0.08, 0.12, 0.08, 0.12)}


def dress_material(m, kind):
    nt = m.node_tree; N = nt.nodes; L = nt.links; b = N["Principled BSDF"]
    big, fine, spread, rspread, bump, edge = LOOK[kind]
    base = tuple(b.inputs["Base Color"].default_value); r0 = b.inputs["Roughness"].default_value
    tc = N.new("ShaderNodeTexCoord")
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = big; n1.inputs["Detail"].default_value = 6.0
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = fine; n2.inputs["Detail"].default_value = 4.0
    for n in (n1, n2): L.new(tc.outputs["Object"], n.inputs["Vector"])
    if kind == "wood":
        w = N.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = 6.0; w.inputs["Distortion"].default_value = 6.0
        L.new(tc.outputs["Object"], w.inputs["Vector"]); grain = w.outputs["Fac"]
    elif kind == "metal":
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 40.0)   # brushed along one axis
        L.new(tc.outputs["Object"], mp.inputs["Vector"]); L.new(mp.outputs["Vector"], n2.inputs["Vector"]); grain = n2.outputs["Fac"]
    else:
        grain = n2.outputs["Fac"]
    mix = N.new("ShaderNodeMath"); mix.operation = 'MULTIPLY_ADD'
    L.new(n1.outputs["Fac"], mix.inputs[0]); mix.inputs[1].default_value = 0.7; L.new(grain, mix.inputs[2])
    ramp = N.new("ShaderNodeValToRGB"); E = ramp.color_ramp.elements
    lo = tuple(max(0.0, c * (1 - spread)) for c in base[:3]); hi = tuple(min(1.0, c * (1 + spread) + 0.02 * spread) for c in base[:3])
    if kind == "ice":   # deep blue veins through white
        lo = (base[0] * 0.45, base[1] * 0.7, min(1.0, base[2] * 1.05)); hi = tuple(min(1.0, c * 1.12 + 0.05) for c in base[:3])
    E[0].position = 0.35; E[0].color = (*lo, 1); E[1].position = 0.95; E[1].color = (*hi, 1)
    L.new(mix.outputs["Value"], ramp.inputs["Fac"])
    col = ramp.outputs["Color"]
    if edge > 0:   # worn, catching edges (Cycles pointiness; flat 0.5 elsewhere, where it does nothing)
        geo = N.new("ShaderNodeNewGeometry"); er = N.new("ShaderNodeValToRGB"); EE = er.color_ramp.elements
        EE[0].position = 0.5; EE[0].color = (0, 0, 0, 1); EE[1].position = 0.6; EE[1].color = (1, 1, 1, 1)
        L.new(geo.outputs["Pointiness"], er.inputs["Fac"])
        mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'SCREEN'
        mx.inputs["Factor"].default_value = edge
        fm = N.new("ShaderNodeMath"); fm.operation = 'MULTIPLY'; L.new(er.outputs["Color"], fm.inputs[0]); fm.inputs[1].default_value = edge
        L.new(fm.outputs["Value"], mx.inputs["Factor"])
        L.new(col, mx.inputs[6]); mx.inputs[7].default_value = (*hi, 1); col = mx.outputs[2]
    L.new(col, b.inputs["Base Color"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = max(0.02, r0 - rspread); rr.inputs["To Max"].default_value = min(1.0, r0 + rspread)
    L.new(n2.outputs["Fac"], rr.inputs["Value"]); L.new(rr.outputs["Result"], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.02
    L.new(mix.outputs["Value"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    if kind == "ice" and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = max(b.inputs["Subsurface Weight"].default_value, 0.25)
        if "Subsurface Radius" in b.inputs: b.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 1.0)
    m["dressed"] = kind


def dress_shape(o, kind):
    if o.type != 'MESH' or o.get("dressed"): return
    nf = len(o.data.polygons)
    mods = {md.type for md in o.modifiers}
    if kind in NATURAL and nf < LOWPOLY and 'SUBSURF' not in mods:
        size = max(o.dimensions) or 0.1
        sd = o.modifiers.new("dress subdivide", 'SUBSURF'); sd.levels = sd.render_levels = 3; sd.subdivision_type = 'SIMPLE'   # keeps the built shape (a box stays a box, a core stays a core); the displace gives it a surface
        tx = bpy.data.textures.new(f"dress {o.name}", 'CLOUDS'); tx.noise_scale = max(0.05, size * 0.35); tx.noise_depth = 3
        dp = o.modifiers.new("dress displace", 'DISPLACE'); dp.texture = tx; dp.texture_coords = 'OBJECT'
        dp.strength = min(size * 0.1, 0.25) if kind == "ice" else min(size * 0.03, 0.04); dp.mid_level = 0.5
    elif kind not in NATURAL and 'BEVEL' not in mods and nf < LOWPOLY:
        bv = o.modifiers.new("dress bevel", 'BEVEL'); bv.width = min(0.01, min(o.dimensions) * 0.15 or 0.005); bv.segments = 2; bv.limit_method = 'ANGLE'
    o["dressed"] = kind


def _scanned(m):
    return m is not None and m.use_nodes and any(n.type in ('TEX_IMAGE', 'TEX_ENVIRONMENT') for n in m.node_tree.nodes)


def dress(heroes, data=None):
    """give every hand-built flat surface in the scene a real one, and every hand-built hero part a shape of its own
    (see the module note). Returns the names whose shape was dressed."""
    mine = set()
    if data is not None:
        arm = getattr(data, "arm", None)
        if arm is not None: mine = {arm.name} | {c.name for c in arm.children_recursive}
    hero = {o.name for o in heroes if hasattr(o, "name")}
    mats = 0; shaped = []
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or o.name in mine or o.get("dressed") or o.get("scanned"): continue
        if any(w in o.name.lower() for w in SKIP_MAT): continue
        ms = [s.material for s in o.material_slots if s.material]
        if not ms or any(_scanned(m) for m in ms): continue          # a scanned or photographed surface: it is already real
        for m in ms:
            if _flat(m): dress_material(m, _kind(m.name, o.name)); mats += 1
        if o.name in hero and all(m.get("dressed") or not _flat(m) for m in ms):
            dress_shape(o, _kind(ms[0].name, o.name)); shaped.append(o.name)
    nu = unify(mine)
    print(f"SURFACE: {nu} scanned materials pulled into the world's look; {mats} flat materials given a surface; {len(shaped)} hand-built hero parts shaped" + (": " + ", ".join(shaped[:8]) if shaped else ""), flush=True)
    return shaped


GRADE = dict(sat=0.86, val=0.94, grime=(0.8, 1.0), rough_floor=0.38)


def unify(mine=()):
    """pull every scanned model's materials into the world's look (see the module note). Returns how many."""
    done = 0; seen = set()
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or o.name in mine or not o.get("scanned"): continue
        for sl in o.material_slots:
            m = sl.material
            if m is None or m.name in seen or m.get("unified") or not m.use_nodes: continue
            seen.add(m.name)
            nt = m.node_tree; N = nt.nodes; L = nt.links
            b = next((n for n in N if n.type == 'BSDF_PRINCIPLED'), None)
            if b is None: continue
            if b.inputs["Emission Strength"].default_value > 0.05 or ("Transmission Weight" in b.inputs and b.inputs["Transmission Weight"].default_value > 0.3): continue
            bc = b.inputs["Base Color"]
            src = bc.links[0].from_socket if bc.is_linked else None
            hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = GRADE["sat"]; hs.inputs["Value"].default_value = GRADE["val"]
            if src is not None: L.new(src, hs.inputs["Color"])
            else: hs.inputs["Color"].default_value = tuple(bc.default_value)
            tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.5; nz.inputs["Detail"].default_value = 6.0
            L.new(tc.outputs["Object"], nz.inputs["Vector"])
            mr = N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = GRADE["grime"]
            L.new(nz.outputs["Fac"], mr.inputs["Value"])
            mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs["Factor"].default_value = 1.0
            L.new(hs.outputs["Color"], mx.inputs[6]); L.new(mr.outputs["Result"], mx.inputs[7])
            L.new(mx.outputs[2], bc)
            if b.inputs["Metallic"].default_value < 0.5 and not b.inputs["Metallic"].is_linked:
                rg = b.inputs["Roughness"]
                if rg.is_linked:
                    mm = N.new("ShaderNodeMath"); mm.operation = 'MAXIMUM'; mm.inputs[1].default_value = GRADE["rough_floor"]
                    L.new(rg.links[0].from_socket, mm.inputs[0]); L.new(mm.outputs["Value"], rg)
                else: rg.default_value = max(rg.default_value, GRADE["rough_floor"])
            m["unified"] = True; done += 1
    return done
