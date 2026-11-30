"""THE PICK: the day's topic is chosen from a batch by a stranger, never by the run's first idea.

Operator, 2026-11-30, of a short the judge passed at 91: "What's picking these topics? Because, like, yes, that was a
great video about tumbleweeds, but at the end of the day, it's still a video about tumbleweeds." Until then step 1 of
the nightly run was one sentence and the run that wrote the candidates also chose among them.

  pick.py rank  <candidates.json> <used.json> <out dir> [analytics.json]   a blind brain ranks them (CI: data3d_pick.yml)
  pick.py check <script.json> <used.json>                                   a story names the pick it came from, or is refused

candidates.json: {"date": "YYYY-MM-DD", "candidates": [{"id", "hook", "story", "stake", "seen", "when", "sources": [url]}]}
  hook   the line the video opens on            story  who wants what, the turn, the payoff (two sentences)
  stake  why a stranger cares: one of STAKES    seen   the single picture a viewer would describe to a friend
  when   the year it happened (current: this year or the last two)
"""
import datetime, json, os, re, shutil, subprocess, sys
from pathlib import Path

STAKES = ("threat", "money", "villain", "extreme")        # memory data-3d-topic-pick: a threat, their money, a villain, an extreme
MIN_CANDIDATES = 8
SINCE = "2026-12-01"                                       # stories delivered before the pick existed are not asked for one

PROMPT = """You are a stranger scrolling short videos on your phone, thumb moving. You follow no science or "fun fact" channels and you owe nobody your attention. Below are {n} videos you could be shown next. For each you get the line it opens on, what happens in it, and the one picture you would see.

Judge each as that stranger, honestly and harshly. Most videos get scrolled past. A video that is only "huh, neat" is scrolled past. Ask of each one:
- STOP: would you stop scrolling for it within two seconds? Is there a threat to someone like you, your own money, somebody to be angry at, or something so extreme you have to see it?
- SEND: would you send it to a friend, and what would you type with it? If you cannot think of the message, you would not send it.
- SO WHAT: after the first line, could a viewer say "so what"? A curiosity about an object, a plant, an animal or a place with nothing at stake for a person gets a low score however odd it is.
{evidence}
THE VIDEOS:
{items}

Return ONLY a JSON object:
{{"ranking": [{{"id": "<id>", "stop": 0-10, "send": 0-10, "so_what": true|false, "message_to_friend": "<what you would type, or empty>", "why": "<one sentence>"}}, ...best first, every video listed],
 "none_good_enough": true|false,
 "note": "<one sentence on what the batch lacks, if anything>"}}"""


def problems(doc, used):
    """the floor code holds before any brain is asked"""
    out = []; cs = doc.get("candidates") or []
    if len(cs) < MIN_CANDIDATES: out.append(f"{len(cs)} candidates: a pick needs at least {MIN_CANDIDATES}")
    year = datetime.date.today().year; slugs = {s["slug"] for s in used.get("stories", [])}; seen = set()
    for c in cs:
        i = c.get("id", "?")
        if i in seen: out.append(f"{i}: listed twice")
        seen.add(i)
        if i in slugs: out.append(f"{i}: already made (daily/used.json)")
        for k in ("hook", "story", "seen"):
            if not str(c.get(k, "")).strip(): out.append(f"{i}: no {k}")
        if c.get("stake") not in STAKES: out.append(f"{i}: stake must be one of {STAKES}, not {c.get('stake')!r}")
        if not c.get("sources"): out.append(f"{i}: no source")
        try:
            if int(c.get("when", 0)) < year - 2: out.append(f"{i}: {c.get('when')} is history; Data tells what is true now")
        except (TypeError, ValueError): out.append(f"{i}: no year in `when`")
    return out


def evidence(path):
    """what this channel's own viewers watched and ignored: titles only, from the newest analytics file on main"""
    try:
        vs = json.loads(Path(path).read_text()).get("videos") or []
    except Exception:
        return ""
    vs = [v for v in (vs.values() if isinstance(vs, dict) else vs) if not v.get("streamer") and v.get("format") != "sports_moment" and (v.get("age_hours") or 0) >= 48 and v.get("title")]
    if len(vs) < 12: return ""
    vs.sort(key=lambda v: v.get("views") or 0, reverse=True)
    top = "\n".join(f"  {v.get('views')} views: {v['title']}" for v in vs[:8]); low = "\n".join(f"  {v.get('views')} views: {v['title']}" for v in vs[-6:])
    return f"\nFor calibration only, here is what real viewers of one such channel watched most and least (titles, views):\nMOST\n{top}\nLEAST\n{low}\n"


def _json(text):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {}


def rank(doc, ev=""):
    cs = doc["candidates"]
    items = "\n".join(f"[{c['id']}]\n  opens on: {c['hook']}\n  what happens: {c['story']}\n  the picture: {c['seen']}" for c in cs)
    if not shutil.which("claude"): raise RuntimeError("claude CLI not installed")
    proc = subprocess.run(["claude", "-p", PROMPT.format(n=len(cs), items=items, evidence=ev), "--model", os.environ.get("SHOWRUNNER_MODEL", "opus"), "--output-format", "text"], capture_output=True, text=True, timeout=420)
    if proc.returncode != 0: raise RuntimeError(f"claude CLI rc={proc.returncode}: {(proc.stderr or proc.stdout)[:200]}")
    return _json(proc.stdout or "")


def decide(doc, raw):
    """code decides from the stranger's numbers: best stop+send among those no one would say 'so what' to"""
    ids = {c["id"] for c in doc["candidates"]}; rows = [r for r in raw.get("ranking", []) if r.get("id") in ids]
    for r in rows: r["score"] = int(r.get("stop") or 0) + int(r.get("send") or 0)
    rows.sort(key=lambda r: (not r.get("so_what"), r["score"]), reverse=True)
    ok = [r for r in rows if not r.get("so_what") and int(r.get("stop") or 0) >= 7 and str(r.get("message_to_friend", "")).strip()]
    return {"ok": bool(ok), "pick": ok[0]["id"] if ok else None, "order": [r["id"] for r in ok], "ranking": rows,
            "note": raw.get("note", ""), "why_not": "" if ok else "the stranger would stop for none of them (stop under 7, 'so what', or nothing to send): write a new batch with real stakes"}


def check(script, used):
    """a daily story made after the pick existed has to name the pick it came from"""
    slug = script.get("slug"); done = {s["slug"] for s in used.get("stories", [])}
    if script.get("pipeline") != "daily" or slug in done: return []
    p = script.get("pick") or {}
    if not p: return [f"{slug}: no `pick` in script.json. The topic comes from daily/pick.py (README step 1), never from the run's first idea."]
    out = []
    f = Path(__file__).parent / "picks" / f"{p.get('date')}.pick.json"
    if not f.exists(): return [f"{slug}: {f.name} is not in daily/picks/"]
    d = json.loads(f.read_text()); cid = p.get("id") or slug          # the candidate's id, when the story folder is named differently
    if cid not in d.get("order", []): out.append(f"{slug}: the stranger did not pass candidate {cid!r} ({f.name}: order {d.get('order')})")
    elif d["order"][0] != cid and not str(p.get("why_not_first", "")).strip(): out.append(f"{slug}: not the first pick ({d['order'][0]}) and no `why_not_first`")
    return out


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "rank":
        doc = json.loads(Path(sys.argv[2]).read_text()); used = json.loads(Path(sys.argv[3]).read_text()); out = Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True)
        ps = problems(doc, used)
        res = {"ok": False, "pick": None, "order": [], "problems": ps, "why_not": "the batch does not meet the floor"} if ps else decide(doc, rank(doc, evidence(sys.argv[5]) if len(sys.argv) > 5 else ""))
        res["date"] = doc.get("date"); (out / "pick.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))
    elif mode == "check":
        ps = check(json.loads(Path(sys.argv[2]).read_text()), json.loads(Path(sys.argv[3]).read_text()))
        for p in ps: print("::error::" + p)
        sys.exit(1 if ps else 0)
