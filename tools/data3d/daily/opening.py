"""THE OPENING: what a stranger sees in the first second decides the video.

Operator, 2026-12-02: "our 3D videos aren't compelling ... look at our analytics on them, like everyone swipes away."
Measured that night on the explainer channel's own analytics (state/analytics_explainer):

  - Every 3D short stalled at the feed's first test batch, about 1,000 views; none broke out (nor has any 2D short:
    the channel's best is 1,737). Of the 3D shorts old enough to read, the ENGAGED share (viewers who chose to watch,
    versus swiped) is 0.36 (lightning, banana) and 0.47 (saffron), against 0.43-0.50 for the best 2D shorts: more
    than half of everyone the feed shows them to is gone in the first second, and the feed stops showing a short
    that loses half its audience at the door. A viewer who stays, stays: the watch curves past second three hold
    (with replays, over 1.0). The loss is the first second. (The engaged count trails views by a day or two, so a
    two-day-old short's share reads low; `report` shows it, judge it at a week.)
  - The first frames of all seven recent 3D shorts are the SAME picture: Data standing in the middle of the frame,
    facing the lens, holding a small prop, under a block of 25 to 30 words of hook text. The event the story is
    about is small, behind him, or not in the frame yet (the jet is already a wreck in the back, the lava is a smudge
    on the horizon). Nothing moves for the first second, and nobody reads 30 words in one.

So the opening is held here, in code:

  - `hook_text` in script.json: the words ON SCREEN at frame one, at most HOOK_WORDS, big. The full first line is
    only SPOKEN (and captioned below, like every other line).
  - The spoken first line is at most HOOK_SAY_WORDS: the most extreme true thing, said in about three seconds.
  - assemble.py opens COLD: the first COLD_S of the video is the video's most violent moment (the window of frames
    with the most motion inside the shot named by `cold_open_shot`), under the hook text, held about three seconds so it
    can be read (caaleb 2026-12-12), then shot 1 begins. The viewer's first
    second is the climax, not a mascot presenting it.

  opening.py check <script.json>       the floor a daily story's opening meets (the ship run calls it)
  opening.py report <analytics.json> <posted_log.json>   every posted 3D short: views, engaged share, early watch
"""
import json, re, sys
from pathlib import Path

HOOK_WORDS = 6          # on screen at frame one
HOOK_SAY_WORDS = 14     # the first spoken line
SINCE = "2026-12-03"    # stories picked before the rule are not asked for it
SAY_SINCE = "2026-12-04"  # the two stories of 12-03 were voiced before the spoken-length rule


def words(s):
    return [w for w in re.split(r"\s+", str(s or "").strip()) if re.search(r"[A-Za-z0-9]", w)]


def problems(script):
    if script.get("pipeline") != "daily": return []
    if str((script.get("pick") or {}).get("date", "")) < SINCE: return []
    slug = script.get("slug", "?"); out = []
    ht = words(script.get("hook_text"))
    if not ht: out.append(f"{slug}: no `hook_text`, the words on screen at frame one (at most {HOOK_WORDS})")
    elif len(ht) > HOOK_WORDS: out.append(f"{slug}: `hook_text` is {len(ht)} words; at most {HOOK_WORDS} are read in the first second")
    cs = script.get("cold_open_shot")
    # `cold_open_shot: 1` (2026-12-25): shot 1 IS the event, already happening on its first frame, so the video opens
    # on its own shot and nothing is cut in from later. Both judges of trashgeyser named the borrowed opening: cut
    # from the ending, "the payoff shares the hook's shot"; cut from the middle, "the hook promises a volcano and
    # shows a reused underground glow". An opening that is its own shot can do neither.
    if cs == 1: pass
    elif not isinstance(cs, int) or not 2 <= cs <= len(script.get("lines") or []):
        out.append(f"{slug}: no `cold_open_shot`: 1 when shot 1 is the event from its first frame, else the shot (2 to {len(script.get('lines') or [])}) whose most violent three seconds open the video")
    elif cs == 2 and str((script.get("pick") or {}).get("date", "")) >= "2026-12-22":
        # the preview judge, 2026-12-22, of yellowcity (cold open cut from shot 2): "the opening shot plays twice in a
        # row ... the first 8.6s is one action shown twice". The cold open is followed at once by line one and then
        # shot 2 itself, so a cold open cut from shot 2 is the same picture twice inside nine seconds.
        out.append(f"{slug}: `cold_open_shot` is 2, the shot the viewer sees again seconds later; open on shot 3 to {len(script.get('lines') or [])}")
    say = words((script.get("lines") or [""])[0])
    if len(say) > HOOK_SAY_WORDS and str(script["pick"].get("date", "")) >= SAY_SINCE:
        out.append(f"{slug}: the first line is {len(say)} spoken words; at most {HOOK_SAY_WORDS}, the most extreme true thing first")
    return out


def report(analytics, log):
    """the 3D shorts as the feed saw them; engaged = chose to watch rather than swiped (YouTube's engagedViews)"""
    ids = {v["url"].rsplit("/", 1)[-1]: v for v in log.get("posted", {}).values() if v.get("style_arm") == "3d"}
    rows = []
    for v in analytics.get("videos", []):
        if v.get("video_id") not in ids: continue
        views = v.get("views") or 0; eng = v.get("engaged_views")
        real = v.get("usable_for_retention") and eng is not None and eng != views       # == views is the fetcher's fallback
        c = v.get("retention_curve") or []
        early = min(c, key=lambda r: abs(r[0] - 3 / (v.get("duration_s") or 28)))[1] if c else None
        rows.append({"title": v.get("title"), "views": views, "engaged_share": round(eng / views, 2) if real and views else None,
                     "watch_at_3s": early, "published": (v.get("published_at") or "")[:10]})
    return sorted(rows, key=lambda r: r["published"])


if __name__ == "__main__":
    if sys.argv[1] == "check":
        ps = problems(json.loads(Path(sys.argv[2]).read_text()))
        for p in ps: print("::error::" + p)
        sys.exit(1 if ps else 0)
    elif sys.argv[1] == "report":
        for r in report(json.loads(Path(sys.argv[2]).read_text()), json.loads(Path(sys.argv[3]).read_text())): print(json.dumps(r))
