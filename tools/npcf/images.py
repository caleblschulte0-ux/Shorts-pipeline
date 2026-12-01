"""Paint the NPCF storybook's pictures with a Gemini image model (portrait 9:16). Lists the image models the key can
reach, then paints every scene in scenes.json (keys in argv[2], default all) with the first model that answers."""
import base64, json, os, sys, time, urllib.request, urllib.error
from pathlib import Path
KEY = os.environ["GEMINI_API_KEY"]; API = "https://generativelanguage.googleapis.com/v1beta/models"
d = json.load(open(Path(__file__).with_name("scenes.json"))); out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
keys = sys.argv[2].split(",") if len(sys.argv) > 2 and sys.argv[2] else list(d["images"])

def call(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": KEY}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r: return json.loads(r.read()), None
    except urllib.error.HTTPError as e: return None, f"{e.code} {e.read().decode()[:400]}"
    except Exception as e: return None, str(e)[:300]

req = urllib.request.Request(f"{API}?pageSize=200", headers={"x-goog-api-key": KEY})
names = [m["name"].split("/")[-1] for m in json.loads(urllib.request.urlopen(req).read()).get("models", [])]
img = [n for n in names if "image" in n or "imagen" in n]; print("image models:", img, flush=True)
order = [m for m in ("gemini-2.5-flash-image", "gemini-3-pro-image-preview", "gemini-2.5-flash-image-preview", "gemini-2.0-flash-preview-image-generation") if m in img] + [m for m in img if m.startswith("gemini") and m not in ("gemini-2.5-flash-image",)]
dead = set()
for k in keys:
    p = "Portrait 9:16 vertical image. " + d["images"][k].replace("{maya}", d["maya"]) + ". Style: " + d["style"]
    done = False
    for m in order:
        if m in dead or done: continue
        body = {"contents": [{"parts": [{"text": p}]}], "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
        for attempt in range(2):
            r, err = call(f"{API}/{m}:generateContent", body)
            if err and "imageConfig" in err:
                body["generationConfig"].pop("imageConfig", None); r, err = call(f"{API}/{m}:generateContent", body)
            if r:
                parts = r.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                ims = [x["inlineData"]["data"] for x in parts if "inlineData" in x]
                if ims: (out / f"{k}.png").write_bytes(base64.b64decode(ims[0])); print("ok", k, m, flush=True); done = True; break
                print("no image", k, m, str(r)[:300], flush=True)
            else:
                print("fail", k, m, err, flush=True)
                if err and err.startswith(("429", "403", "404", "400")) and "PerDay" in err or (err or "").startswith(("404", "403")) or "limit: 0" in (err or ""): dead.add(m); break
                time.sleep(20)
    if not done: print("MISSING", k, flush=True)
