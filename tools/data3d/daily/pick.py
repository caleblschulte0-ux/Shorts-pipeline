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
  beats  five pictures, one a beat, each a DIFFERENT event a viewer would see (operator, 2026-12-02, of a short that
         showed one reveal five times: "that gag only is good once, maybe twice ... not very exciting or retention worthy")
"""
import datetime, json, os, re, shutil, subprocess, sys
from pathlib import Path

STAKES = ("threat", "money", "villain", "extreme")        # memory data-3d-topic-pick: a threat, their money, a villain, an extreme
MIN_CANDIDATES = 8
BEATS = 5                                                  # a candidate is pitched as five pictures, not one twist
BEATS_SINCE = "2026-12-03"                                 # batches written before the rule are not asked for them
MIN_PICTURES = 6                                           # the stranger's 0-10 for "are these five different things to watch"
SINCE = "2026-12-01"                                       # stories delivered before the pick existed are not asked for one

PROMPT = """You are a stranger scrolling short videos on your phone, thumb moving. You follow no science or "fun fact" channels and you owe nobody your attention. Below are {n} videos you could be shown next. For each you get the line it opens on, what happens in it, and the one picture you would see.

Judge each as that stranger, honestly and harshly. Most videos get scrolled past. A video that is only "huh, neat" is scrolled past. Ask of each one:
- FIRST FRAME: with the sound off, is there one picture in it so extreme that its first frame alone would stop your thumb (a jet upside down, a wall of lava at a door, a ship on a lawn)? A video whose best picture is a person explaining something is scrolled past.
- STOP: would you stop scrolling for it within two seconds? Is there a threat to someone like you, your own money, somebody to be angry at, or something so extreme you have to see it?
- SEND: would you send it to a friend, and what would you type with it? If you cannot think of the message, you would not send it.
- PICTURES: read its five pictures in order. Are they five different things happening, each worth watching, or one idea shown again and again (the same reveal, the same thing counted, a person looking at a screen)? Score 0-10; a video that shows one gag five times gets 3 or less, because by the third time you have swiped.
- SO WHAT: after the first line, could a viewer say "so what"? A curiosity about an object, a plant, an animal or a place with nothing at stake for a person gets a low score however odd it is.
{evidence}
THE VIDEOS:
{items}

Return ONLY a JSON object:
{{"ranking": [{{"id": "<id>", "stop": 0-10, "send": 0-10, "pictures": 0-10, "so_what": true|false, "message_to_friend": "<what you would type, or empty>", "why": "<one sentence>"}}, ...best first, every video listed],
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
        if str(doc.get("date", "")) >= BEATS_SINCE:
            bs = [str(b).strip() for b in c.get("beats") or [] if str(b).strip()]
            if len(bs) < BEATS: out.append(f"{i}: {len(bs)} beats; pitch it as {BEATS} pictures, each a different event")
            elif len({b.lower() for b in bs}) < len(bs): out.append(f"{i}: two beats are the same picture")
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
    own = ""
    try:                                                    # this channel's OWN 3D shorts first (operator 2026-12-03: "check the analytics ... on every video we post")
        import scoreboard
        own = scoreboard.lesson(scoreboard.build(path, os.environ.get("DATA3D_POSTED_LOG") or Path(__file__).resolve().parents[3] / "state" / "explainer_posted_log.json"))
    except Exception:
        own = ""
    if len(vs) < 12: return own
    vs.sort(key=lambda v: v.get("views") or 0, reverse=True)
    top = "\n".join(f"  {v.get('views')} views: {v['title']}" for v in vs[:8]); low = "\n".join(f"  {v.get('views')} views: {v['title']}" for v in vs[-6:])
    return own + f"\nFor calibration only, here is what real viewers of one such channel watched most and least (titles, views):\nMOST\n{top}\nLEAST\n{low}\n"


def _json(text):
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else {}


def rank(doc, ev=""):
    cs = doc["candidates"]
    items = "\n".join(f"[{c['id']}]\n  opens on: {c['hook']}\n  what happens: {c['story']}\n  the picture: {c['seen']}" + "".join(f"\n  picture {k + 1}: {b}" for k, b in enumerate(c.get("beats") or [])) for c in cs)
    if not shutil.which("claude"): raise RuntimeError("claude CLI not installed")
    proc = subprocess.run(["claude", "-p", PROMPT.format(n=len(cs), items=items, evidence=ev), "--model", os.environ.get("SHOWRUNNER_MODEL", "opus"), "--output-format", "text"], capture_output=True, text=True, timeout=420)
    if proc.returncode != 0: raise RuntimeError(f"claude CLI rc={proc.returncode}: {(proc.stderr or proc.stdout)[:200]}")
    return _json(proc.stdout or "")


def decide(doc, raw):
    """code decides from the stranger's numbers: best stop+send among those no one would say 'so what' to"""
    ids = {c["id"] for c in doc["candidates"]}; rows = [r for r in raw.get("ranking", []) if r.get("id") in ids]
    beats = {c["id"]: bool(c.get("beats")) for c in doc["candidates"]}
    for r in rows:
        r["score"] = int(r.get("stop") or 0) + int(r.get("send") or 0)
        r["one_gag"] = beats.get(r["id"], False) and r.get("pictures") is not None and int(r.get("pictures") or 0) < MIN_PICTURES      # one twist retold: not picked
    rows.sort(key=lambda r: (not r.get("so_what"), r["score"]), reverse=True)
    ok = [r for r in rows if not r.get("so_what") and not r["one_gag"] and int(r.get("stop") or 0) >= 7 and str(r.get("message_to_friend", "")).strip()]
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
