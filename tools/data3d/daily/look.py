"""THE LOOK: the showrunner's eye on a daily short's STILLS, before the two-hour render (2026-11-29).

The hailstone short rendered in full twice in one night (52, then 65) for defects four stills a shot already showed:
the hailstone was a smooth white blob, the can that proves its size was hidden, the melt and the ruler's seven inches
were not in the picture. The session that staged it looked at the stills and passed them, because it knew what each
thing was meant to be. The showrunner did not know, and said so, but only after the render. This puts that same
stranger in front of the stills: it is told the lines, shown four stills a shot, and asked what a viewer asks.

    python look.py <stills dir with q1..qN/f*.png> <story script.json> <out dir>

Writes <out>/look.jpg (every shot's stills, a row a shot) and <out>/look.json:
    {"ok": bool, "shots": [{"shot", "line", "sees", "props": [{"name", "visible", "reads_as", "size_reads"}],
                            "he_does", "problems": [..], "fix": ".."}], "worst": n,
     "repeats": [{"what", "shots"}], "dull": [..], "repeat_fix": ".."}      (a gag in more than two shots is not ok)
It judges nothing but the picture and stops nothing by itself: data3d_look.yml publishes it, and the session making
the short fixes every problem it names before it ships (daily/README.md step 4). Three looks at most."""
import glob, json, os, sys
from pathlib import Path

PROMPT = """You are the showrunner of a YouTube Shorts channel, looking at the STORYBOARD STILLS of a 3D short before it is
rendered. The host is Data, a teal cartoon scientist in a lab coat. You are a stranger to this video: judge only what
a phone viewer would SEE with the sound on. Each shot has four stills in time order and one narration line.

For EVERY shot answer:
- sees: one sentence, what the stills show, as a stranger would describe them (do not repeat the line).
- props: every THING the line names that the picture needs (the object the story is about, whatever measures or
  proves it, whatever the line says happens to it). For each: visible (is it in frame, unhidden, at least thumbnail
  size, in at least two stills), reads_as (what a stranger would call it from its SHAPE and SURFACE alone: say
  "white blob", "grey box" if that is what it is), size_reads (if the line makes a claim about size, amount or
  change, can you SEE it against something of known size in the same still; null if the line makes no such claim).
- he_does: what Data physically does with the thing (or "stands and reacts").
- problems: each a short sentence. Name a problem when: a named thing is missing, hidden, tiny or reads as something
  else; a made object is a smooth featureless lump with no real surface, parts or material; a size, number or change
  the line says is not visible in the picture; what the line says HAPPENS (melts, falls, is thrown, is measured) is
  not shown happening across the four stills; Data only stands beside the event; the frame is mostly empty ground
  and sky; the first shot would not stop a scrolling thumb in one second; the last shot does not show the answer.
  Also a problem: a word or number written on a prop that the frame edge or Data's body cuts into, or that has
  little contrast with what it is written on; Data's face or the story's prop inside the band from 14% to 28% down
  the frame in SHOT 1 (the hook text is laid there on the finished video and will cover it); a prop held at his
  mouth, which reads as him eating or drinking it; two things the line compares that are never in one still together.
  And, from the plastic-brain short the operator called not good enough (2026-12-06): a COMPARISON whose difference
  a stranger cannot read at a glance (more, bigger, fuller, then versus now: the winner must be plainly, hugely
  bigger, side by side, each labelled, the change seen happening); a TOOL (hammer, pick, axe, pump) or a hand act
  whose CONTACT is never in a still (the tool must be seen touching the thing as it breaks, not raised while the
  result appears); the thing acted on not MADE of what the line names (plastic that reads as a rock); Data holding
  something that does nothing (a pole, a stick) while the event happens without him; any shape a stranger could
  read as something rude or silly (a body part that reads as a butt).
- fix: one concrete restaging that would solve the shot's problems (where each thing is in frame, how big, what moves).

Then look at the WHOLE video, every shot side by side, as the viewer who has to stay to the end:
- repeats: each visual gag, reveal or kind of event that more than TWO shots use (the same reveal shown again, the
  same thing counted again, the same prop doing the same thing in another room). Say which shots. A gag is good
  once, maybe twice; the third time the viewer swipes. Also list here a pair of shots a stranger could not tell
  apart at a glance. Empty when every shot is a different picture of a different event.
- dull: the shots (numbers) where nothing a viewer would call exciting, funny or alarming happens, and why.
- repeat_fix: for each repeat, what DIFFERENT event that shot's line could show instead.

Be exacting. A shot with no problems is rare. Return ONLY JSON:
{"shots": [{"shot": 1, "sees": "", "props": [{"name": "", "visible": true, "reads_as": "", "size_reads": null}],
            "he_does": "", "problems": [], "fix": ""}],
 "repeats": [{"what": "", "shots": [1, 3, 5]}], "dull": [{"shot": 2, "why": ""}], "repeat_fix": "", "one_line": ""}
"""


def sheet(stills, out):
    from PIL import Image
    rows = []
    for n in sorted(stills): rows.append([Image.open(f).convert("RGB") for f in stills[n]])
    w = 360; h = round(w * rows[0][0].height / rows[0][0].width); k = max(len(r) for r in rows)
    s = Image.new("RGB", (w * k, h * len(rows)), (18, 18, 18))
    for r, ims in enumerate(rows):
        for i, im in enumerate(ims): s.paste(im.resize((w, h)), (i * w, r * h))
    s.save(out, quality=85)


def judge(stills, script, repo):
    sys.path.insert(0, repo)
    from scripts import showrunner_review as sr
    lines = script["lines"]; labeled = []
    for n in sorted(stills):
        for i, f in enumerate(stills[n]): labeled.append((Path(f), f"shot {n} still {i + 1} of {len(stills[n])}", float(i)))
    prompt = PROMPT + f"\nTITLE: {script.get('title', '')}\n" + "\n".join(f"SHOT {i + 1} LINE: {l}" for i, l in enumerate(lines))
    return sr._headless_claude_judge(prompt, labeled)


def verdict(raw, lines):
    shots = []
    for s in raw.get("shots", []):
        if not isinstance(s, dict): continue
        probs = [str(p) for p in s.get("problems") or [] if str(p).strip()]
        for p in s.get("props") or []:                      # its own answers bind it: a hidden or unreadable prop is a problem
            if isinstance(p, dict) and p.get("visible") is False: probs.append(f"{p.get('name')}: not visible")
            if isinstance(p, dict) and p.get("size_reads") is False: probs.append(f"{p.get('name')}: its size does not read")
        n = int(s.get("shot", len(shots) + 1))
        shots.append({**s, "shot": n, "line": lines[n - 1] if 0 < n <= len(lines) else "", "problems": list(dict.fromkeys(probs))})
    missing = [i + 1 for i in range(len(lines)) if i + 1 not in {s["shot"] for s in shots}]
    worst = max(shots, key=lambda s: len(s["problems"]))["shot"] if shots else None
    reps = [r for r in raw.get("repeats") or [] if isinstance(r, dict) and str(r.get("what", "")).strip()]   # one gag all video: not retention worthy
    return {"ok": bool(shots) and not missing and not reps and not any(s["problems"] for s in shots), "shots": shots, "unjudged": missing,
            "worst": worst, "repeats": reps, "dull": raw.get("dull") or [], "repeat_fix": raw.get("repeat_fix", ""), "one_line": raw.get("one_line", "")}


if __name__ == "__main__":
    src, script_p, out = sys.argv[1:4]
    script = json.load(open(script_p)); os.makedirs(out, exist_ok=True)
    stills = {}
    for d in glob.glob(os.path.join(src, "q*")):
        fs = sorted(glob.glob(os.path.join(d, "f*.png")))
        if fs: stills[int(os.path.basename(d)[1:])] = fs
    if len(stills) != len(script["lines"]): sys.exit(f"stills for shots {sorted(stills)}, the story has {len(script['lines'])} lines: a shot did not build")
    sheet(stills, os.path.join(out, "look.jpg"))
    repo = os.environ.get("REPO") or str(Path(__file__).resolve().parents[3])
    try: v = verdict(judge(stills, script, repo), script["lines"])
    except Exception as e:  # noqa: BLE001      no judge is said, never read as a pass
        v = {"ok": False, "error": f"no judge answered: {e}"[:300], "shots": []}
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ship                                        # what ship.py checks this look against (daily/ship.look_owed)
    v["shots_hash"] = ship.shots_hash(Path(script_p).resolve().parent.name)
    v["round"] = int(os.environ.get("LOOK_ROUND") or 1)
    json.dump(v, open(os.path.join(out, "look.json"), "w"), indent=1)
    print("LOOK", "clean" if v["ok"] else "problems", v.get("error") or v.get("one_line"))
    for r in v.get("repeats") or []: print(f"  REPEATS in shots {r.get('shots')}: {r.get('what')}")
    for s in v["shots"]:
        print(f"  shot {s['shot']}: {s.get('sees')}"); [print(f"     - {p}") for p in s["problems"]]; print(f"     fix: {s.get('fix')}")
