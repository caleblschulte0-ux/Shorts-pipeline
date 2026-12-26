"""Time a SHORT render on caaleb's PC shot by shot, readable WHILE it runs (coordinator 2026-12-13: "time one short PC
render shot by shot, add per-frame progress output you can read mid-run, and find why it's so slow").

A job log on the self-hosted runner can't be read until the job ends (BlobNotFound), so this pushes its progress to
the branch `data3d-progress` (one file, progress.json, force-pushed every PUSH_S seconds and at the end).
Read it from anywhere:  git fetch origin data3d-progress && git show FETCH_HEAD:progress.json

    usage: python pc_time.py OUTDIR      env: STORY, N (frames a shot, default 6), SPP, PCT, VARIANTS ("base persist")
Each variant renders the first N frames of every shot in a fresh Blender: build seconds (scene + checks, to the first
frame), each frame's render seconds and the rest PC_SHARE adds, the device Blender actually used, and the card's
own load (nvidia-smi) sampled while it renders."""
import json, os, subprocess, sys, threading, time, traceback, atexit
here = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
STORY = os.environ["STORY"]; N = int(os.environ.get("N", "6")); SPP = os.environ.get("SPP", "128"); PCT = os.environ.get("PCT", "100")
VARIANTS = os.environ.get("VARIANTS", "base hq persist").split()
PUSH_S = int(os.environ.get("PUSH_S", "60"))
script = json.load(open(os.path.join(os.path.dirname(here), "stories", STORY, "script.json")))
shots = list(range(1, len(script["lines"]) + 1))
P = {"story": STORY, "spp": SPP, "pct": PCT, "n": N, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
     "env": {k: os.environ.get(k) for k in ("PC_SHARE", "PC_GPU_FULL", "CYCLES_DEVICE", "HQ")}, "cpu_count": os.cpu_count(),
     "runs": [], "gpu_samples": [], "now": None, "done": False, "tail": []}
lock = threading.Lock()


def smi():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,power.draw,temperature.gpu,clocks.sm",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() or r.stderr.strip()[:200]
    except Exception as e:
        return f"no nvidia-smi: {e}"


def push():
    with lock:
        P["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        body = json.dumps(P, indent=1)
    f = os.path.join(OUT, "progress.json"); open(f, "w").write(body)
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(OUT, ".progress-index"))
    try:
        g = lambda *a, **k: subprocess.run(["git", *a], capture_output=True, text=True, env=env, timeout=60, **k).stdout.strip()
        blob = g("hash-object", "-w", f)
        subprocess.run(["git", "read-tree", "--empty"], env=env, timeout=30)
        g("update-index", "--add", "--cacheinfo", f"100644,{blob},progress.json")
        tree = g("write-tree")
        c = g("-c", "user.name=data3d", "-c", "user.email=data3d@users.noreply.github.com", "commit-tree", tree, "-m", "pc timing progress")
        r = subprocess.run(["git", "push", "-q", "-f", "origin", f"{c}:refs/heads/data3d-progress"], capture_output=True, text=True, timeout=120)
        if r.returncode: print("progress push failed:", r.stderr.strip()[:300], flush=True)
    except Exception as e:
        print("progress push failed:", e, flush=True)


stop = threading.Event()


def ticker():
    while not stop.wait(PUSH_S):
        with lock:
            P["gpu_samples"].append([round(time.time() - T_START), P["now"], smi()])
            P["gpu_samples"] = P["gpu_samples"][-120:]
        push()


T_START = time.time()


def _last():
    if not P['done']:
        P['now'] = 'pc_time.py stopped early: ' + (traceback.format_exc()[-300:] if sys.exc_info()[0] else 'killed or exited')
        push()
atexit.register(_last)
P["gpu_idle"] = smi()
push()
threading.Thread(target=ticker, daemon=True).start()
for v in VARIANTS:
    for shot in shots:
        out = os.path.join(OUT, v, f"s{shot}"); os.makedirs(out, exist_ok=True)
        env = dict(os.environ, SHOT=str(shot), FRAMES=f"1-{N}", PYTHONUNBUFFERED="1")
        if v == "persist": env["PERSIST"] = "1"
        if v == "hq": env["HQ"] = "1"
        R = {"variant": v, "shot": shot, "build_s": None, "frames": [], "device": [], "exit": None}
        with lock: P["runs"].append(R); P["now"] = f"{v} shot {shot}: building"
        t0 = time.time(); last = t0
        pr = subprocess.Popen([sys.executable, "-I", "-X", "utf8", os.path.join(here, "shots.py"), out, SPP, PCT], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in pr.stdout:
            line = line.rstrip()
            if line.startswith("Fra:"): continue
            print(line, flush=True)
            with lock:
                P["tail"] = (P["tail"] + [line[:240]])[-40:]
                if line.startswith(("GPU ", "PC_SHARE")): R["device"].append(line[:200])
                if line.startswith("SHOT "): R["build_s"] = round(time.time() - t0, 1); P["now"] = f"{v} shot {shot}: rendering"
                if line.startswith("FRAME "):
                    p = line.split(); took = float(p[2]); rest = float(p[4]) if len(p) > 4 else 0.0
                    R["frames"].append({"took": took, "rest": rest, "wall": round(time.time() - last, 1)})
                    P["now"] = f"{v} shot {shot}: frame {len(R['frames'])}/{N}"
                last = time.time() if line.startswith(("FRAME ", "SHOT ")) else last
        R["exit"] = pr.wait(); R["total_s"] = round(time.time() - t0, 1)
        if R["frames"]:
            R["render_s_per_frame"] = round(sum(f["took"] for f in R["frames"]) / len(R["frames"]), 1)
        push()
with lock: P["done"] = True; P["now"] = "done"; P["total_s"] = round(time.time() - T_START)
stop.set(); push()
print(json.dumps({k: P[k] for k in ("runs", "total_s")}, indent=1))
