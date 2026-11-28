"""Render GLOBAL frames A..B of a multi-shot short: each shot that overlaps the range renders its own part.
    usage: python render_range.py A B OUTDIR SPP PCT      env: STORY, NARR (required on CI), VBPY (the bpy python)
The shot boundaries come from clock.span, exactly as shots.py computes them (from the narration windows).
env RESHOOT="3 4": render only those shots (a fix to two shots re-renders two shots; the rest of the frames are
reused from an earlier run's shards, see data3d_render.yml reuse_run)."""
import json, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(here))
import clock
A, B, OUT, SPP, PCT = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
story = os.environ.get("STORY", "checkout")
W = (json.load(open(os.environ["NARR"])) if os.environ.get("NARR") else
     json.load(open(os.path.join(os.path.dirname(here), "stories", story, "script.json"))))["windows" if os.environ.get("NARR") else "draft_windows"]
py = os.environ.get("VBPY", sys.executable)
TRIES = 3
only = {int(x) for x in os.environ.get("RESHOOT", "").split()}
for shot in range(1, len(W) + 1):
    if only and shot not in only: continue
    T0, T1, G0, NF = clock.span(W, shot)
    a, b = max(A, G0 + 1) - G0, min(B, G0 + NF) - G0
    if a > b: continue
    print(f"shot {shot}: local {a}-{b} (global {G0 + a}-{G0 + b})", flush=True)
    # A crash is not the end of the part (2026-11-28: Blender died with SIGSEGV three frames into two parts of a
    # daily short and the whole video was lost with them). Pick up at the first frame not on disk; give up only
    # when a try renders no new frame TRIES times in a row.
    have = lambda f: os.path.getsize(p) > 0 if os.path.exists(p := os.path.join(OUT, f"f{G0 + f:04d}.png")) else False
    stuck = 0
    while True:
        todo = [f for f in range(a, b + 1) if not have(f)]
        if not todo: break
        env = dict(os.environ, SHOT=str(shot), FRAMES=f"{todo[0]}-{b}")
        r = subprocess.run([py, "-I", os.path.join(here, "shots.py"), OUT, SPP, PCT], env=env)
        left = [f for f in range(a, b + 1) if not have(f)]
        if r.returncode == 0 and not left: break
        stuck = 0 if len(left) < len(todo) else stuck + 1
        print(f"RENDER DIED shot {shot} (exit {r.returncode}) with {len(left)} of {b - a + 1} frames to go; "
              f"try {stuck} of {TRIES} without a new frame", flush=True)
        if stuck >= TRIES or (r.returncode == 0 and left):
            sys.exit(f"shot {shot}: frames {left} never rendered")
print("TOTAL", clock.total(W))
