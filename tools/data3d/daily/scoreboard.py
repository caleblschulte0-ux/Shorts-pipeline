"""The 3D shorts' own scoreboard: every one we posted, how the feed treated it, read before every topic is picked.

Operator, 2026-12-03: "we need to be sure we're frequently checking the analytics ... on every video we post every
day ... it's very clear what types of videos get views and what types don't ... We don't need to be doing anything
like this ever again." So no topic is picked blind. The daily run reads this first (README step 0), and the stranger
who ranks a batch (`pick.py`) is shown THIS channel's own hits and flops, not just the whole explainer channel's.

    python tools/data3d/daily/scoreboard.py <analytics_explainer/latest.json> <explainer_posted_log.json> [--write]

What it measures, honestly:
  views     at the video's age; a short younger than MIN_AGE_H is listed as "too young", never judged
  engaged   engagedViews / views: the share of people shown it who chose to watch instead of swiping (the opening)
  verdict   against the MEDIAN of the judged 3D shorts: HIT at HIT_X times it or more, FLOP under FLOP_X of it,
            otherwise STALLED (the feed's first test batch, about a thousand views, and no further)
With a dozen videos this is a pattern, not a law: the scoreboard says how many it judged, and a lesson is the titles
themselves, read side by side, not a statistic.
"""
import json, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "scoreboard.json"
MIN_AGE_H = 24          # under a day, the feed has not finished its first test
HIT_X, FLOP_X = 2.0, 0.5


def rows(analytics, log, used=None):
    posted = {v["url"].rsplit("/", 1)[-1]: (slug, v) for slug, v in (log.get("posted") or {}).items()
              if v.get("style_arm") == "3d" and v.get("url")}
    gags = {}
    for u in (used or {}).get("stories", used if isinstance(used, list) else []) or []:
        if isinstance(u, dict): gags[u.get("slug")] = u
    out = []
    for v in analytics.get("videos") or []:
        hit = posted.get(v.get("video_id"))
        if not hit and (v.get("catalog_id") or "").endswith("-3d"): hit = (v["catalog_id"], {})      # every 3D slug ends -3d
        if not hit: continue
        slug, entry = hit
        views = v.get("views") or 0; eng = v.get("engaged_views")
        real = v.get("usable_for_retention") and eng is not None and eng != views      # == views is the fetcher's fallback
        out.append({"slug": slug, "title": v.get("title") or entry.get("title"), "published": (v.get("published_at") or "")[:10],
                    "age_h": round(v.get("age_hours") or 0), "views": views, "likes": v.get("likes") or 0,
                    "engaged": round(eng / views, 2) if real and views else None,
                    "watched_pct": v.get("average_view_percentage")})
    return out


def judge(rs):
    old = [r for r in rs if r["age_h"] >= MIN_AGE_H]
    med = statistics.median([r["views"] for r in old]) if old else 0
    for r in rs:
        if r["age_h"] < MIN_AGE_H: r["verdict"] = "too young"
        elif med and r["views"] >= HIT_X * med: r["verdict"] = "HIT"
        elif med and r["views"] < FLOP_X * med: r["verdict"] = "FLOP"
        else: r["verdict"] = "STALLED"
    rs.sort(key=lambda r: -r["views"])
    return {"judged": len(old), "median_views": med, "videos": rs}


def lesson(board):
    """the evidence the topic picker and the stranger read: this channel's own shorts, best and worst, titles and numbers"""
    vs = [r for r in board["videos"] if r["verdict"] != "too young"]
    if len(vs) < 4: return ""
    def line(r):
        e = f", {int(r['engaged'] * 100)}% chose to watch" if r.get("engaged") is not None else ""
        return f"  {r['views']} views{e}: {r['title']}"
    best = [r for r in vs if r["verdict"] in ("HIT", "STALLED")][:5]; worst = [r for r in vs if r["verdict"] == "FLOP"]
    s = f"\nTHIS channel's own 3D shorts so far ({board['judged']} judged, median {int(board['median_views'])} views):\nWATCHED\n" + "\n".join(map(line, best))
    if worst: s += "\nIGNORED (the feed stopped showing them)\n" + "\n".join(map(line, worst))
    return s + "\n"


def build(analytics_path, log_path=None):
    used = json.loads((HERE / "used.json").read_text()) if (HERE / "used.json").exists() else {}
    try:
        log = json.loads(Path(log_path).read_text()) if log_path else {}
    except Exception:
        log = {}
    return judge(rows(json.loads(Path(analytics_path).read_text()), log, used))


if __name__ == "__main__":
    b = build(sys.argv[1], sys.argv[2])
    print(f"{b['judged']} 3D shorts judged, median {b['median_views']} views (HIT >= {HIT_X}x, FLOP < {FLOP_X}x)")
    for r in b["videos"]:
        e = "  -" if r["engaged"] is None else f"{int(r['engaged'] * 100):3d}%"
        print(f"{r['verdict']:>9} {r['views']:6d} views {e} engaged {r['likes']:3d} likes {r['age_h']:4d}h  {r['title']}")
    if "--write" in sys.argv:
        OUT.write_text(json.dumps(b, indent=1) + "\n"); print("wrote", OUT)
