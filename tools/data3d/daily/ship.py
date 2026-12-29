"""THE DEADLINE: when a 3D short renders although a shot never passed the panel (2026-11-28).

The operator, 2026-11-25: "a shot should take 2-3 render+judge rounds max"; 2026-11-23: "You've been sitting all day
because you were waiting for me to say render it?"; 2026-11-28, after the lava short spent 90 hours without a video:
"fix whatever is broken and make this into a fully autonomous system that produces a new 3d video in a timely
manner like at the very least 1 a day."

What was broken is that the only way out of the judge loop was a pass. The panel's ceiling is 78, three of four passes
are 70 to 74, it re-rolls 7 points on the same sheet, and 22 strict checks were stacked in front of it, so one shot
could (and did) hold a finished video for days. A round cap existed only as a note to the session.

The rule here is code: a short is SHIPPED (rendered in full, assembled, put on preview-renders for the operator's
yes or no) when every shot has either passed the panel once or been judged CAP times, or when the story was born in
the daily pipeline (script.json "pipeline": "daily"), whose looks and fixes are bounded before this is ever called
(daily/README.md). A shipped render builds every shot with the measured checks REPORTING (STAGING=on): they print
what they find beside the video, and stop nothing. Nothing here posts: the showrunner still watches the finished
cut, and posting is data3d_upload.yml, as before.

    python ship.py check STORY     exit 0 and why it may ship; exit 1 and what it still owes
"""
import hashlib, json, math, re, sys
from pathlib import Path

STORIES = Path(__file__).resolve().parents[1] / "stories"
CAP = 3          # judged rounds a shot gets before the best take ships (the operator's "2-3 rounds max")
ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*([^|]*)\|\s*([^|]*)\|\s*(PASS(?: \(kept\))?|FAIL)\s*\|\s*$")


def tally(text):
    """{shot: (rounds judged, passed once)} from a story's judge_rounds.md"""
    out = {}
    for line in text.splitlines():
        m = ROW.match(line)
        if not m:
            continue
        n = int(m.group(1)); rounds, passed = out.get(n, (0, False))
        out[n] = (rounds + 1, passed or m.group(4).startswith("PASS"))
    return out


def owed(story, script=None, rounds_text=None):
    """what the story still owes before it may ship: [] means ship it. Pure: tests call it with texts."""
    d = STORIES / story
    script = script if script is not None else json.loads((d / "script.json").read_text())
    if script.get("pipeline") == "daily":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "store"))
        import shot_sizes      # wide, medium and close, never one size five times (caaleb 2026-12-12)
        src = (d / "shots.py").read_text() if (d / "shots.py").exists() else ""
        return shot_sizes.owed(script, src) + look_owed(story, script)
    if rounds_text is None:
        p = d / "judge_rounds.md"; rounds_text = p.read_text() if p.exists() else ""
    t = tally(rounds_text); out = []
    for n in range(1, len(script["lines"]) + 1):
        rounds, passed = t.get(n, (0, False))
        if not passed and rounds < CAP:
            out.append(f"shot {n}: judged {rounds} time(s), never passed; it gets {CAP} rounds before the best take ships")
    return out


# THE STRANGER LOOKS BEFORE THE RENDER, OR IT DOES NOT START (operator, 2026-12-06, of the plastic-brain short the
# judge then held at 78: "the scripts and animations still need work the next video better be better"). Its
# hammer never visibly struck, the "plastic" it cracked read as a rock, Data stood with a pole in one beat, and the
# brain-vs-liver and 2016-vs-2024 beats never SHOWED the difference they claimed. daily/look.py asks exactly those
# questions of four stills a shot, ten minutes before the render; it was a step in daily/README.md, and a step a
# session may skip is how those two shorts rendered on the session's own eye. Now the ship run refuses a daily story
# until its stranger's look is in the story folder (look.json, copied from preview-renders) for THESE shots, clean,
# or LOOKS looks have been spent (the operator's "three looks a shot at most"), when the best stills render.
LOOKS = 3
LOOK_SINCE = "2026-12-06"     # stories picked before this rendered on the old rule; they are not re-held
LOOK_GRANDFATHERED = {"firestorm", "brainplastic"}     # rendering under the old rule when it was written


def shots_hash(story):
    """what the stranger looked at: the story's shots.py and its lines. A look at other shots is no look at these."""
    d = STORIES / story
    h = hashlib.sha256((d / "shots.py").read_bytes() if (d / "shots.py").exists() else b"")
    h.update(json.dumps(json.loads((d / "script.json").read_text()).get("lines") or []).encode())
    return h.hexdigest()[:16]


def look_owed(story, script, look=None, current=None):
    """what a daily story still owes the stranger's look: [] means it may render. Pure when look and current are given."""
    if str((script.get("pick") or {}).get("date") or "") < LOOK_SINCE or story in LOOK_GRANDFATHERED:
        return []
    if look is None:
        p = STORIES / story / "look.json"
        look = json.loads(p.read_text()) if p.exists() else None
    if not look:
        return [f"no stranger's look: push .github/triggers/data3d_look (story={story}), copy "
                f"preview-renders:data3d/{story}/look/look.json to stories/{story}/look.json, fix what it names"]
    rounds = int(look.get("round") or 1)
    if rounds >= LOOKS:
        return []
    if look.get("error"):
        return [f"the look did not finish ({look['error'][:80]}): look again"]
    current = current if current is not None else shots_hash(story)
    probs = sum(len(s.get("problems") or []) for s in look.get("shots") or []) + len(look.get("repeats") or [])
    if not look.get("ok"):
        return [f"look {rounds} of {LOOKS} found {probs} problem(s): fix every one, then look again"]
    if look.get("shots_hash") != current:
        return [f"the shots changed after the stranger's clean look {rounds}: look again"]
    return []


def review_context(script, narration):
    """Pair the review's segN labels with the corresponding narrated beats."""
    lines = script["lines"]
    windows = narration["windows"]
    if narration.get("slug") != script["slug"] or narration.get("lines") != lines:
        raise ValueError("Narration belongs to a different story or script revision")
    if len(windows) != len(lines) or len(windows) < 2:
        raise ValueError("Narration needs one window per story line")
    previous_end = 0.0
    for start, end in windows:
        if not (math.isfinite(start) and math.isfinite(end) and previous_end <= start < end):
            raise ValueError("Narration windows must be finite, ordered and non-overlapping")
        previous_end = end
    return {
        "slug": script["slug"],
        "title": script.get("title", ""),
        "hook": lines[0],
        "segments": lines[1:-1],
        "closing": lines[-1],
        "style_arm": "3d",
        "manifest": {
            "segment_windows": [[start, windows[i + 1][0]] for i, (start, _) in enumerate(windows)
                                if 0 < i < len(windows) - 1],
        },
    }


TARGET = 85      # the judge's "ship" is 70; the operator's is not (2026-12-01, of a 70: "that's mid ... it's a video, but it's not great")
POLISH = 2       # reshoot rounds a shipped-but-mid take gets from the judge's own fixes before the best take is brought


def _rank(v):
    return ((v or {}).get("verdict") == "ship", int((v or {}).get("score") or 0))


def deliver(verdict, polish=0, earlier=None, run=None):
    """is this take what the operator is brought? Pure. A take under TARGET is reshot from the judge's fixes, POLISH times.
    earlier: the verdict of the take this one reshot (the reuse_run's showrunner_preview.json), which carries its own
    `best_take`, so the chain remembers every round. At the deadline the BEST take is brought, not the last one: the
    judge is noisy, and tickmeat's second polish scored 57 (block) after the first scored 74 (ship) on near the same
    cut, and the 57 was delivered as "the best take". `best_take` names the run whose short to bring."""
    score = int((verdict or {}).get("score") or 0); ships = (verdict or {}).get("verdict") == "ship"
    fixes = list((verdict or {}).get("fixes") or [])
    me = {"run": run, "verdict": (verdict or {}).get("verdict"), "score": score}
    best = me
    for c in (((earlier or {}).get("best_take")), ({"run": (earlier or {}).get("run"), "verdict": (earlier or {}).get("verdict"), "score": (earlier or {}).get("score")} if earlier else None)):
        if c and c.get("run") and _rank(c) > _rank(best): best = c
    if ships and score >= TARGET:
        return {"deliver": True, "why": f"{score}: at or over the target of {TARGET}", "fixes": [], "best_take": me}
    if polish >= POLISH:
        if best is not me:
            return {"deliver": True, "why": f"{score} after {polish} polish rounds, under an earlier take's {best['score']} ({best['verdict']}): bring run {best['run']}'s short, with its score said plainly", "fixes": fixes, "best_take": best}
        return {"deliver": True, "why": f"{score} after {polish} polish rounds: the best take is brought, with its score said plainly", "fixes": fixes, "best_take": me}
    return {"deliver": False, "why": f"{score} is under the target of {TARGET}: reshoot the shots the fixes name (reshoot=, reuse_run=, polish={polish + 1}), do not bring this take", "fixes": fixes, "best_take": best}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "check":
        sys.exit(__doc__)
    o = owed(sys.argv[2])
    for line in o:
        print("SHIP", sys.argv[2], line)
    if o:
        sys.exit(1)
    print(f"SHIP {sys.argv[2]}: every shot has passed or had its {CAP} rounds (or the story is the daily pipeline's): the best take ships")
