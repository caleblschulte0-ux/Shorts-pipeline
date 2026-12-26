"""SHOT SIZES: a short is cut from WIDE, MEDIUM and CLOSE shots, never one size five times (caaleb 2026-12-12, with a
frame of the plastic-spoon short: "we need to be taking a much more fucking filmmaker mindset to this shit ... the guy
takes up like fucking 5/16 of the screen at almost all times ... sometimes he can be far away. Sometimes, like, we just
don't establish shots well. We don't show stuff well ... every shot needs to be able to be understood within a couple
seconds ... it's not that hard to establish shots so that as soon as the first 1 or 2 seconds happen, everything is
understood").

Measured before he said it: every shot of the five shorts in flight that day was framed by s.hero(height=0.22-0.32):
Data a third of the frame tall, full-body, beside the event, in all 25 shots. 5/16 is 0.31. The event was never shown
wide enough to read, and never close enough to feel.

The rule, read off each shot's own s.hero(height=...) (the share of the frame Data stands tall), before anything
renders, so it binds in the ship run's cfg job:
  - at least one WIDE shot (height <= WIDE_H): the place and the event fill the frame and he is a figure in it. That is
    the shot that is understood in the first second; shot 1 or 2 should usually be it.
  - at least one CLOSE shot (height >= CLOSE_H): him and the thing in his hands, big.
  - every cut changes size: two shots in a row may not be within CUT_RATIO of each other's height.
Stories picked before SINCE are not re-held."""
import math
import re

WIDE_H = 0.16
CLOSE_H = 0.42
CUT_RATIO = 1.35
SINCE = "2026-12-11"   # the two stories in flight that day are held too: both were five shots at one size


def heights(src):
    """{shot: height} from a story's shots.py source: the height= of the s.hero(...) inside each `def shotN():`"""
    out = {}
    parts = re.split(r"^def shot(\d+)\(\):", src, flags=re.M)
    for i in range(1, len(parts) - 1, 2):
        m = re.search(r"\.hero\(([^)]*)\)", parts[i + 1])
        if not m: continue
        h = re.search(r"height\s*=\s*([0-9.]+)", m.group(1))
        out[int(parts[i])] = float(h.group(1)) if h else 0.42      # director.hero's default
    return out


def problems(hs):
    """[problem] for {shot: height}; [] means the short is cut from different sizes"""
    if len(hs) < 3: return []
    ks = sorted(hs); out = []
    if not any(hs[k] <= WIDE_H for k in ks):
        out.append(f"no WIDE shot: every shot has Data {min(hs.values()):.2f}+ of the frame tall. Make one (usually shot 1 or 2) "
                   f"s.hero(height<={WIDE_H}): the place and the event fill the frame and read in the first second")
    if not any(hs[k] >= CLOSE_H for k in ks):
        out.append(f"no CLOSE shot: Data is at most {max(hs.values()):.2f} of the frame in every shot. Make one "
                   f"s.hero(height>={CLOSE_H}): him and the thing he works on, big")
    for a, b in zip(ks, ks[1:]):
        r = max(hs[a], hs[b]) / max(1e-6, min(hs[a], hs[b]))
        if r < CUT_RATIO:
            out.append(f"shots {a} and {b} are the same size (Data {hs[a]:.2f} then {hs[b]:.2f} of the frame): a cut changes size "
                       f"by {CUT_RATIO}x or more, wide to medium to close")
    return out


def owed(script, src):
    if str((script.get("pick") or {}).get("date") or "") < SINCE: return []
    return ["SIZES: " + p for p in problems(heights(src))]
