"""ANIMALS WITH BODIES (caaleb 2026-12-12: "our videos look like shit ... cheap"; the screwworm calf was a capsule on
four sticks). An animal is one smooth skinned body grown from a skeleton (Blender's Skin modifier, then subdivision),
so muscle runs into muscle the way a real one does, with a coat shader that carries the breed's markings, eyes that
catch the light and a wet nose. Poly Haven has no animals, so they are built here, once, and reused.

    cow(name, loc, yaw, size=1.0, breed="hereford")   an adult at size 1 (1.4 m at the shoulder); a calf at ~0.5
"""
import math
import bpy
from mathutils import Vector
import scene_kit as K

# a cow's skeleton in metres at size 1, nose toward -Y: (point, (radius across, radius up)); edges join them
_COW = {
    "rump":    ((0, 0.78, 1.22), (0.34, 0.30)),
    "loin":    ((0, 0.35, 1.22), (0.40, 0.36)),
    "barrel":  ((0, -0.05, 1.08), (0.48, 0.50)),
    "chest":   ((0, -0.50, 1.08), (0.38, 0.44)),
    "withers": ((0, -0.68, 1.30), (0.22, 0.22)),
    "neck":    ((0, -0.95, 1.30), (0.20, 0.24)),
    "poll":    ((0, -1.12, 1.36), (0.17, 0.17)),
    "face":    ((0, -1.30, 1.20), (0.15, 0.15)),
    "muzzle":  ((0, -1.40, 1.06), (0.14, 0.11)),
    "tailhead": ((0, 0.98, 1.22), (0.06, 0.06)),
    "tailmid": ((0, 1.04, 0.80), (0.03, 0.03)),
    "switch":  ((0, 1.04, 0.45), (0.06, 0.06)),
}
for sx, nm in ((-1, "l"), (1, "r")):
    _COW.update({
        f"fshoulder_{nm}": ((sx * 0.20, -0.52, 0.92), (0.15, 0.16)),
        f"fknee_{nm}":     ((sx * 0.20, -0.52, 0.48), (0.075, 0.08)),
        f"ffetlock_{nm}":  ((sx * 0.20, -0.55, 0.14), (0.06, 0.06)),
        f"fhoof_{nm}":     ((sx * 0.20, -0.58, 0.04), (0.075, 0.05)),
        f"hthigh_{nm}":    ((sx * 0.22, 0.72, 0.98), (0.18, 0.20)),
        f"hhock_{nm}":     ((sx * 0.22, 0.84, 0.50), (0.07, 0.08)),
        f"hfetlock_{nm}":  ((sx * 0.22, 0.76, 0.14), (0.06, 0.06)),
        f"hhoof_{nm}":     ((sx * 0.22, 0.74, 0.04), (0.075, 0.05)),
        f"ear_{nm}":       ((sx * 0.27, -1.10, 1.40), (0.07, 0.025)),
    })
_EDGES = [("rump", "loin"), ("loin", "barrel"), ("barrel", "chest"), ("chest", "withers"), ("withers", "neck"),
          ("neck", "poll"), ("poll", "face"), ("face", "muzzle"), ("rump", "tailhead"), ("tailhead", "tailmid"),
          ("tailmid", "switch")]
for nm in ("l", "r"):
    _EDGES += [("chest", f"fshoulder_{nm}"), (f"fshoulder_{nm}", f"fknee_{nm}"), (f"fknee_{nm}", f"ffetlock_{nm}"),
               (f"ffetlock_{nm}", f"fhoof_{nm}"), ("rump", f"hthigh_{nm}"), (f"hthigh_{nm}", f"hhock_{nm}"),
               (f"hhock_{nm}", f"hfetlock_{nm}"), (f"hfetlock_{nm}", f"hhoof_{nm}"), ("poll", f"ear_{nm}")]

BREEDS = {   # coat, markings (white face and underline), muzzle
    "hereford": ("#7A3218", True, "#D8A8A0"),
    "angus":    ("#141212", False, "#2A2424"),
    "brahman":  ("#C8C0B4", False, "#3A3230"),
    "jersey":   ("#9A6A3E", False, "#2E2622"),
}


def _coat(name, base, white):
    """the coat: the breed's colour with a soft hair noise, a white face and belly line on a Hereford (by the body's
    own coordinates, so it moves with him), a little sheen along the hair"""
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Lk = nt.links
    bs = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); Lk.new(tc.outputs["Object"], sep.inputs[0])
    noise = N.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 60.0; noise.inputs["Detail"].default_value = 8.0
    Lk.new(tc.outputs["Object"], noise.inputs["Vector"])
    col = N.new("ShaderNodeMix"); col.data_type = 'RGBA'
    c = tuple(int(base[i:i + 2], 16) / 255 for i in (1, 3, 5))
    dark = tuple(x * 0.7 for x in c) + (1,); col.inputs[6].default_value = dark; col.inputs[7].default_value = c + (1,)
    Lk.new(noise.outputs["Fac"], col.inputs[0])
    out = col.outputs[2]
    if white:
        # white where the body is forward of the poll (the face) or low on the belly line, with a soft edge
        mf = N.new("ShaderNodeMapRange"); mf.inputs[1].default_value = -1.04; mf.inputs[2].default_value = -1.14
        Lk.new(sep.outputs["Y"], mf.inputs[0])
        mb = N.new("ShaderNodeMapRange"); mb.inputs[1].default_value = 0.86; mb.inputs[2].default_value = 0.76
        Lk.new(sep.outputs["Z"], mb.inputs[0])
        both = N.new("ShaderNodeMath"); both.operation = 'MAXIMUM'
        Lk.new(mf.outputs[0], both.inputs[0]); Lk.new(mb.outputs[0], both.inputs[1])
        wm = N.new("ShaderNodeMix"); wm.data_type = 'RGBA'; wm.inputs[7].default_value = (0.86, 0.83, 0.78, 1)
        Lk.new(both.outputs[0], wm.inputs[0]); Lk.new(out, wm.inputs[6]); out = wm.outputs[2]
    Lk.new(out, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.72
    if "Sheen Weight" in bs.inputs: bs.inputs["Sheen Weight"].default_value = 0.4
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.15
    Lk.new(noise.outputs["Fac"], bump.inputs["Height"]); Lk.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def cow(name="cow", loc=(0, 0, 0), yaw=0.0, size=1.0, breed="hereford", parent=None):
    """an adult cow at size 1 (a calf at about 0.5), standing, nose toward its own -Y, turned to yaw (radians) on the
    ground at loc. Returns dict(root, body, objects, size) and points to hang things on: dict['at'](part) is the world
    point of a skeleton part ("barrel", "rump", "muzzle", ...), dict['flank'](side) a point on the coat over the ribs"""
    base, white, muz = BREEDS[breed]
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    names = list(_COW); idx = {n: i for i, n in enumerate(names)}
    me = bpy.data.meshes.new(name + " body")
    me.from_pydata([_COW[n][0] for n in names], [(idx[a], idx[b]) for a, b in _EDGES], [])
    body = bpy.data.objects.new(name + " body", me); bpy.context.collection.objects.link(body); body.parent = root
    body.modifiers.new("skin", 'SKIN')
    for n, sv in zip(names, me.skin_vertices[0].data):
        sv.radius = _COW[n][1]
    me.skin_vertices[0].data[idx["barrel"]].use_root = True
    body.modifiers["skin"].use_smooth_shade = True
    sub = body.modifiers.new("smooth", 'SUBSURF'); sub.levels = 2; sub.render_levels = 3
    body.data.materials.append(_coat(f"cow coat {breed}", base, white))
    for p in me.polygons: p.use_smooth = True
    eye = bpy.data.materials.get("cow eye") or K.mat("cow eye", "#0C0A0A", rough=0.05)
    nose = bpy.data.materials.get(f"cow nose {breed}") or K.mat(f"cow nose {breed}", muz, rough=0.25)
    hoof = bpy.data.materials.get("cow hoof") or K.mat("cow hoof", "#2A2220", rough=0.55)
    parts = [body]
    for sx in (-1, 1):
        parts.append(K.sph(name + " eye", (sx * 0.15, -1.22, 1.30), 0.035, eye, seg=12, ring=8, parent=root))
    parts.append(K.sph(name + " nose", (0, -1.52, 1.04), 0.1, nose, scale=(1.3, 0.45, 0.8), seg=14, ring=8, parent=root))
    for key in ("fhoof_l", "fhoof_r", "hhoof_l", "hhoof_r"):
        p = _COW[key][0]
        parts.append(K.cyl(name + " hoof", (p[0], p[1], 0.04), 0.07, 0.08, hoof, v=12, parent=root))
    root.scale = (size, size, size); root.location = tuple(loc); root.rotation_euler = (0, 0, yaw)
    if parent: root.parent = parent
    bpy.context.view_layer.update()
    M = root.matrix_world
    at = lambda part: M @ Vector(_COW[part][0])
    flank = lambda side=1: M @ Vector((side * 0.47, -0.05, 1.12))
    return dict(root=root, body=body, objects=[root] + parts, size=size, at=at, flank=flank)
