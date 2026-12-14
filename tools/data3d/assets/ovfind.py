"""Find REAL 3D models for a 3D short: no more cows built out of tubes (caaleb, 2026-12-14: "the way we're building assets
is shit ... it's not beautiful, it's not crisp, it doesn't look real ... look at the fucking cows").

Poly Haven (our CC0 source) has plants, rocks and props but no animals, vehicles or houses, so the kit built those from
code primitives. Objaverse mirrors ~800k Sketchfab models on HuggingFace (no account, reachable from CI), and its ids
ARE Sketchfab's, so Sketchfab's own search (likes, license, face count) finds the good ones and HuggingFace serves the
file. Only licenses a monetized channel may use are kept: CC0 and CC-BY (credited in the description).

  python tools/data3d/assets/ovfind.py search "holstein cow" [n]   download the top n hits, render a numbered sheet
  python tools/data3d/assets/ovfind.py pick <kind> <uid> <height_m> [drop=mesh,mesh]   add one to models.json
  python tools/data3d/assets/ovfind.py credits <story>             the credit lines for every model a story uses

A picked model is fetched for CI by a line `ov <uid>` in .github/triggers/data3d_assets (fetch.py), and placed in a shot
with s.real(kind or uid, ...) (store/director.py), which scales it to its real height in Data's world.
"""
import gzip, json, os, re, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CACHE = ROOT / "cache" / "polyhaven" / "ov"          # the same tree fetch.py writes on the data3d-assets branch
CATALOGUE = HERE / "models.json"
HF = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/"
OK_LICENSES = ("CC Attribution", "CC0 Public Domain")   # never NonCommercial / NoDerivs / Editorial
UA = {"User-Agent": "shorts-pipeline-data3d-assets"}
BPY = os.environ.get("BPY_PYTHON", "/home/user/vbpy/bin/python")


def _get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


_PATHS = None


def paths():
    """uid -> its file under the Objaverse dataset (cached: 20 MB)"""
    global _PATHS
    if _PATHS is None:
        p = ROOT / "cache" / "objaverse-paths.json.gz"
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(_get(HF + "object-paths.json.gz", 600))
        _PATHS = json.load(gzip.open(p))
    return _PATHS


def fetch(uid, out=CACHE):
    """the .glb for uid, downloaded once"""
    f = Path(out) / f"{uid}.glb"
    if not (f.exists() and f.stat().st_size):
        f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(_get(HF + paths()[uid], 600))
    return f


def search(q, n=24):
    """Sketchfab's search, most liked first, kept only where Objaverse has the file and the license is usable"""
    out, url = [], ("https://api.sketchfab.com/v3/search?type=models&downloadable=true&sort_by=-likeCount&count=24&q="
                    + urllib.parse.quote(q))
    while url and len(out) < n:
        d = json.loads(_get(url, 60))
        for r in d["results"]:
            lic = (r.get("license") or {}).get("label", "")
            if r["uid"] in paths() and lic in OK_LICENSES:
                out.append(dict(uid=r["uid"], name=r["name"], author=(r.get("user") or {}).get("username", ""),
                                license=lic, faces=r.get("faceCount"), url=r.get("viewerUrl")))
        url = d.get("next")
    return out[:n]


THUMB = r'''
import bpy, sys, os
from mathutils import Vector
fs = sys.argv[sys.argv.index("--") + 1:]
for f in fs:
    png = f[:-4] + ".png"
    if os.path.exists(png): continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try: bpy.ops.import_scene.gltf(filepath=f)
    except Exception as e: print("FAIL", f, e); continue
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if not ms: continue
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    c = (lo + hi) / 2; r = max((hi - lo).length / 2, 1e-3); sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = c + Vector((1.0, -1.7, 0.45)).normalized() * r * 2.7
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.clip_end = r * 100
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.65, 0.8, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); sun.data.energy = 3.5
    sun.rotation_euler = (0.9, 0.3, -0.8); sc.collection.objects.link(sun)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.view_settings.view_transform = 'AgX'
    sc.render.resolution_x = sc.render.resolution_y = 320; sc.render.filepath = png
    bpy.ops.render.render(write_still=True)
'''


def sheet(hits, out):
    """render every hit and lay them out numbered, so the eye picks (the catalogue is full of toys and voxels)"""
    fs = []
    for h in hits:
        try: fs.append(str(fetch(h["uid"])))
        except Exception as e: print("skip", h["uid"], e)
    sc = ROOT / "cache" / "ov_thumb.py"; sc.write_text(THUMB)
    subprocess.run([BPY, "-I", str(sc), "--"] + fs, capture_output=True, timeout=3600)
    from PIL import Image, ImageDraw
    S, cols = 240, 6; rows = (len(hits) + cols - 1) // cols
    im = Image.new("RGB", (cols * S, rows * S), "white"); d = ImageDraw.Draw(im)
    for k, h in enumerate(hits):
        p = CACHE / f"{h['uid']}.png"
        if p.exists(): im.paste(Image.open(p).convert("RGB").resize((S, S)), ((k % cols) * S, (k // cols) * S))
        d.text(((k % cols) * S + 4, (k // cols) * S + 4), f"{k} {h['name'][:26]}", fill="black")
    im.save(out, quality=88)
    return out


def catalogue():
    return json.loads(CATALOGUE.read_text()) if CATALOGUE.exists() else {}


def pick(kind, uid, height, drop=(), hit=None):
    cat = catalogue(); hit = hit or {}
    e = dict(uid=uid, height=float(height), drop=list(drop), name=hit.get("name", ""), author=hit.get("author", ""),
             license=hit.get("license", ""), url=hit.get("url", f"https://sketchfab.com/3d-models/{uid}"))
    cat.setdefault(kind, [])
    cat[kind] = [x for x in cat[kind] if x["uid"] != uid] + [e]
    CATALOGUE.write_text(json.dumps(cat, indent=1, sort_keys=True) + "\n")
    trig = ROOT / ".github" / "triggers" / "data3d_assets"
    lines = trig.read_text().splitlines() if trig.exists() else []
    if f"ov {uid}" not in lines:
        trig.write_text("\n".join(lines + [f"ov {uid}"]) + "\n")
    return e


def credits(story):
    """every catalogue model the story's shots name (by kind or uid), as description lines"""
    src = (ROOT / "tools" / "data3d" / "stories" / story / "shots.py").read_text()
    seen, out = set(), []
    for kind, es in catalogue().items():
        for e in es:
            if e["uid"] in src or re.search(r"""real\(\s*['"]%s['"]""" % re.escape(kind), src):
                if e["uid"] not in seen:
                    seen.add(e["uid"]); out.append(f'"{e["name"]}" by {e["author"]} ({e["license"]}): {e["url"]}')
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "search":
        hits = search(a[1], int(a[2]) if len(a) > 2 else 24)
        safe = re.sub(r"\W+", "_", a[1])
        (ROOT / "cache" / f"ov_{safe}.json").write_text(json.dumps(hits, indent=1))
        for k, h in enumerate(hits): print(k, h["uid"], h["faces"], h["license"], h["name"][:50])
        print(sheet(hits, str(ROOT / "cache" / f"ov_{safe}.jpg")))
    elif a[0] == "pick":
        kind, uid, h = a[1], a[2], a[3]
        drop = a[4].split("=", 1)[1].split(",") if len(a) > 4 and a[4].startswith("drop=") else ()
        hit = next((x for f in (ROOT / "cache").glob("ov_*.json") for x in json.loads(f.read_text()) if x["uid"] == uid), None)
        print(pick(kind, uid, h, drop, hit))
    elif a[0] == "credits":
        print("\n".join(credits(a[1])))
