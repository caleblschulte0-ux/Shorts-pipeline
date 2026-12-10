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
MAX_HELD = 3
only = {int(x) for x in os.environ.get("RESHOOT", "").split()}
for shot in range(1, len(W) + 1):
    if only and shot not in only: continue
    T0, T1, G0, NF = clock.span(W, shot)
    a, b = max(A, G0 + 1) - G0, min(B, G0 + NF) - G0
    if a > b: continue
    print(f"shot {shot}: local {a}-{b} (global {G0 + a}-{G0 + b})", flush=True)
    # A crash is not the end of the part (2026-11-28: Blender died with SIGSEGV on a few frames of one shot, on some
    # runners and not others, the same way three tries in a row, and the whole video was lost with them). So, frame
    # by frame: pick up at the first frame not on disk; a frame that kills the render twice is tried once alone with
    # SAFE_RENDER=1 (no motion blur, shots.py); one that still dies is HELD (the nearest rendered frame of this part
    # stands in for it, a thirtieth of a second) and the rest render. More than MAX_HELD held frames, or a part with
    # no frame at all, fails as before.
    path = lambda f: os.path.join(OUT, f"f{G0 + f:04d}.png")
    have = lambda f: os.path.exists(path(f)) and os.path.getsize(path(f)) > 0
    run = lambda fa, fb, **kw: subprocess.run([py, "-I", "-X", "utf8", os.path.join(here, "shots.py"), OUT, SPP, PCT],
                                              env=dict(os.environ, SHOT=str(shot), FRAMES=f"{fa}-{fb}", **kw)).returncode
    died, held = {}, []
    while True:
        todo = [f for f in range(a, b + 1) if not have(f) and f not in held]
        if not todo: break
        f0 = todo[0]
        rc = run(f0, f0, SAFE_RENDER="1") if died.get(f0, 0) >= 2 else run(f0, b)
        if have(f0): continue
        died[f0] = died.get(f0, 0) + 1
        print(f"RENDER DIED shot {shot} at frame {f0} (exit {rc}), time {died[f0]}", flush=True)
        if died[f0] >= 3:
            held.append(f0)
            if len(held) > MAX_HELD: sys.exit(f"shot {shot}: frames {held} never rendered")
    if held:
        import shutil
        done = [f for f in range(a, b + 1) if have(f)]
        if not done: sys.exit(f"shot {shot}: frames {held} never rendered and no frame of the part did")
        for f in held:
            src = min(done, key=lambda d: abs(d - f)); shutil.copyfile(path(src), path(f))
            print(f"HELD FRAME shot {shot} frame {f}: frame {src} stands in for it (the render died on it {died[f]} times)", flush=True)
print("TOTAL", clock.total(W))
