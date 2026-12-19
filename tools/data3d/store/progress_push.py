"""Push a PC render's progress to the branch data3d-progress every PUSH_S seconds, so it can be read WHILE the job
runs (a self-hosted job's log can't be read until it ends; 2026-12-13).
    usage: python progress_push.py FRAMES_DIR TOTAL LOG [label]      (runs until FRAMES_DIR holds TOTAL frames, or killed)
Read it:  git fetch origin data3d-progress && git show FETCH_HEAD:progress.json"""
import glob, json, os, subprocess, sys, time
D, TOTAL, LOG = sys.argv[1], int(sys.argv[2]), sys.argv[3]
LABEL = sys.argv[4] if len(sys.argv) > 4 else ""
PUSH_S = int(os.environ.get("PUSH_S", "120"))
T0 = time.time()


def push(body):
    f = os.path.join(os.path.dirname(os.path.abspath(LOG)), "progress.json"); open(f, "w").write(body)
    env = dict(os.environ, GIT_INDEX_FILE=f + ".index")
    g = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, env=env, timeout=120).stdout.strip()
    try:
        blob = g("hash-object", "-w", f); g("read-tree", "--empty")
        g("update-index", "--add", "--cacheinfo", f"100644,{blob},progress.json")
        c = g("-c", "user.name=data3d", "-c", "user.email=data3d@users.noreply.github.com", "commit-tree", g("write-tree"), "-m", LABEL or "progress")
        g("push", "-q", "-f", "origin", f"{c}:refs/heads/data3d-progress")
    except Exception as e:
        print("progress push failed:", e, flush=True)


def card():
    """what is on the graphics card right now: a frame ~4x slower than usual was another program holding it
    (2026-12-13, 49 s vs 13 s), which is how previews ran 8 h+ with nothing to show for why"""
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=20).stdout.strip().split(",")
        apps = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                              capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
        return {"util_pct": int(q[0]), "mem_used_mb": int(q[1]), "mem_total_mb": int(q[2]), "apps": apps[:8]}
    except Exception as e:
        return {"error": str(e)[:120]}


def idle():
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import style
        s = style.pc_idle_s()
        return None if s is None else round(s)
    except Exception:
        return None


LAST = [0, time.time()]
while True:
    n = len(glob.glob(os.path.join(D, "f*.png")))
    try:
        tail = [l.rstrip()[:200] for l in open(LOG, encoding="utf-8", errors="replace").readlines()[-30:]]
    except OSError:
        tail = []
    frames = [l for l in tail if l.startswith("FRAME ")]
    el = time.time() - T0
    if n != LAST[0]: LAST[:] = [n, time.time()]
    since = round((time.time() - LAST[1]) / 60, 1)
    push(json.dumps({"label": LABEL, "frames_done": n, "total": TOTAL, "elapsed_min": round(el / 60, 1),
                     "min_since_last_frame": since, "stalled": since > 15,
                     "card": card(), "pc_idle_s": idle(),
                     "eta_min": round(el / n * (TOTAL - n) / 60) if n else None, "last_frames": frames[-5:], "tail": tail,
                     "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=1))
    if n >= TOTAL: break
    time.sleep(PUSH_S)
