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

GROUNDED (operator, 2026-12-04, of a freight-train heist and a pickup driven into a card shop: "did we forget this is
supposed to be a data explainer channel ... there's no what, when, where, why, how, who ... these stories about someone
crashing a pickup truck into a shop ... is just not anywhere close to what this is supposed to be"; and "not everything
needs to be ... all pure data ... but our stories are getting very ungrounded"). From GROUNDED_SINCE a candidate is an
EXPLAINER with a real event as its face:
  question  the why or how about the real world the video answers ("Why are hailstones getting bigger?")
  data      {"finding", "publisher", "url"}: the measured fact it teaches, with its number, from a named source in `sources`
  w5        {"who", "what", "when", "where", "why"}: all five, so a viewer is never asking "are these real people? when?"
No topic is banned by name (operator, same night: "we don't need to do anything crazy like, oh, block crime, block
heist ... we gotta remember what the main point of this channel is ... It's to explain stuff to people"): a story of
any kind passes when it EXPLAINS something, which the three fields and the stranger's LEARN score hold.

RARE (operator, 2026-12-05, of a Texas highway that buckled and launched a pickup: "It's just the concept. Like, no
one gives a fuck about some truck ramping. Things ramp trucks all the time"). A grounded, well-made explainer about
something a viewer has seen a hundred times is still scrolled past. From RARE_SINCE the stranger scores RARE, "have
I seen this kind of thing before?", and code refuses a topic under MIN_RARE however well it explains.

MINE (operator, 2026-12-05, after a sinking city, a meteorite and a geyser blast: "these topics suck I think there is
just somthing your getting fundamentally wrong"). They were freak events that happened to someone else, somewhere
else. The channel's best numbers (saffron, bananas, the $25M fake call, lightning) touch the viewer's own life; the
far-off spectacles (Grindavik's lava walls 127 views, the flipped jet 1) flopped. From MINE_SINCE the stranger scores
MINE, "does this touch MY life: my money, my food, my phone, my home, my family, my safety?", and code refuses a topic
under MIN_MINE however rare or spectacular it is.

WHY (operator, 2026-12-06, of a batch of "your own life" ideas, car-key theft first: "Those are all bad. Like the idea
you had the other day, why is hail getting bigger? That's a good idea. There's plastic in your brain"; then "we should
be able to pick thousands of topics", and "Sure" to fifteen more in that shape, `topic_seeds.json`). The channel's
topic is a WHY about a real, physical thing you can SEE getting bigger, stranger or worse, answered by science. From
WHY_SINCE every `question` starts with Why or How, the stranger scores WHY, and code refuses a topic under MIN_WHY.
MINE stops being a floor then: the pattern it taught (car keys, bills, scams) is the one the operator threw out; it is
still scored, as a tie-break the stranger weighs.
"""
import datetime, json, os, re, shutil, subprocess, sys
from pathlib import Path

STAKES = ("threat", "money", "villain", "extreme")        # memory data-3d-topic-pick: a threat, their money, a villain, an extreme
GROUNDED_SINCE = "2026-12-05"                              # batches from here on are explainers (operator 2026-12-04)
GROUNDED_STAKES = STAKES + ("you",)                       # "you": it changes the viewer's own everyday life
W5 = ("who", "what", "when", "where", "why")
MIN_LEARN = 6                                              # the stranger's 0-10 for "I now know something true about the world"
MIN_CANDIDATES = 8
BEATS = 5                                                  # a candidate is pitched as five pictures, not one twist
BEATS_SINCE = "2026-12-03"                                 # batches written before the rule are not asked for them
RARE_SINCE = "2026-12-06"                                  # batches from here on are asked how rare the thing is (operator 2026-12-05)
MIN_RARE = 7                                               # the stranger's 0-10 for "I have never seen this kind of thing happen"
MINE_SINCE = "2026-12-06"                                  # batches from here on are asked whether it touches the viewer (operator 2026-12-05)
MIN_MINE = 6                                               # the stranger's 0-10 for "this is about my own life"
WHY_SINCE = "2026-12-06"                                   # batches from here on are a WHY about a visible thing changing (operator 2026-12-06)
MIN_WHY = 7                                                # the stranger's 0-10 for "a real thing I could see is changing, and now I know why"
SEEDS = Path(__file__).parent / "topic_seeds.json"         # the operator's own yes and no, shown to the writer and the stranger
MIN_PICTURES = 6                                           # the stranger's 0-10 for "are these five different things to watch"
SINCE = "2026-12-01"                                       # stories delivered before the pick existed are not asked for one

PROMPT = """You are a stranger scrolling short videos on your phone, thumb moving. You follow no science or "fun fact" channels and you owe nobody your attention. Below are {n} videos you could be shown next. For each you get the line it opens on, what happens in it, and the one picture you would see.

Judge each as that stranger, honestly and harshly. Most videos get scrolled past. A video that is only "huh, neat" is scrolled past. Ask of each one:
- FIRST FRAME: with the sound off, is there one picture in it so extreme that its first frame alone would stop your thumb (a jet upside down, a wall of lava at a door, a ship on a lawn)? A video whose best picture is a person explaining something is scrolled past.
- STOP: would you stop scrolling for it within two seconds? Is there a threat to someone like you, your own money, somebody to be angry at, or something so extreme you have to see it?
- SEND: would you send it to a friend, and what would you type with it? If you cannot think of the message, you would not send it.
- PICTURES: read its five pictures in order. Are they five different things happening, each worth watching, or one idea shown again and again (the same reveal, the same thing counted, a person looking at a screen)? Score 0-10; a video that shows one gag five times gets 3 or less, because by the third time you have swiped.
- SO WHAT: after the first line, could a viewer say "so what"? A curiosity about an object, a plant, an animal or a place with nothing at stake for a person gets a low score however odd it is.
- LEARN: when it ends, do you know something TRUE about how the world works that you did not know, with a real number you could repeat to a friend, and do you know who, what, when, where and why? Or did you just watch some people do something? Score 0-10; a news story about strangers or a stunt with nothing to understand gets 3 or less, however wild.
- MINE: does this touch YOUR life: your money, your food, your phone, your home, your family, your safety, something you will run into? A freak event that happened to strangers far away (a city sinking, a meteorite, a geyser blast, a ship in a garden) gets 3 or less however spectacular it is. Only a thing you could feel the next time you shop, eat, drive, answer the phone or pay a bill scores 6 or more.
- WHY: is this a WHY about a real, physical thing you could see with your own eyes getting bigger, stranger or worse (hailstones the size of softballs, plastic in human brains, turbulence on planes), and do you learn the science of why? Score 0-10. A scam, a price, a tip, a gadget, a crime or a one-off stunt gets 3 or less however useful it is.
{seeds}- RARE: have you seen this KIND of thing before, in the news or in your own life? A car hitting a bump, a road crack, a crash, a storm knocking down trees, a fire, a flood, a robbery: things that happen all the time get 3 or less, however well the video explains them and however big the number. Only a thing that almost never happens, or that you did not know could happen at all, scores 7 or more.
{evidence}
THE VIDEOS:
{items}

Return ONLY a JSON object:
{{"ranking": [{{"id": "<id>", "stop": 0-10, "send": 0-10, "pictures": 0-10, "learn": 0-10, "rare": 0-10, "mine": 0-10, "why_score": 0-10, "so_what": true|false, "message_to_friend": "<what you would type, or empty>", "why": "<one sentence>"}}, ...best first, every video listed],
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
        grounded = str(doc.get("date", "")) >= GROUNDED_SINCE
        stakes = GROUNDED_STAKES if grounded else STAKES
        if c.get("stake") not in stakes: out.append(f"{i}: stake must be one of {stakes}, not {c.get('stake')!r}")
        if grounded: out += grounded_problems(c)
        if str(doc.get("date", "")) >= WHY_SINCE and not re.match(r"(why|how)\b", str(c.get("question", "")).strip(), re.I):
            out.append(f"{i}: the `question` starts with Why or How about a thing you can see changing, e.g. \"Why are hailstones getting bigger?\"")
        if not c.get("sources"): out.append(f"{i}: no source")
        if str(doc.get("date", "")) >= BEATS_SINCE:
            bs = [str(b).strip() for b in c.get("beats") or [] if str(b).strip()]
            if len(bs) < BEATS: out.append(f"{i}: {len(bs)} beats; pitch it as {BEATS} pictures, each a different event")
            elif len({b.lower() for b in bs}) < len(bs): out.append(f"{i}: two beats are the same picture")
        try:
            if int(c.get("when", 0)) < year - 2: out.append(f"{i}: {c.get('when')} is history; Data tells what is true now")
        except (TypeError, ValueError): out.append(f"{i}: no year in `when`")
    return out


def grounded_problems(c):
    """an explainer: a question about the world, the measured finding, and all five Ws"""
    i = c.get("id", "?"); out = []
    q = str(c.get("question", "")).strip()
    if not q.endswith("?") or not re.match(r"(why|how|what)\b", q, re.I):
        out.append(f"{i}: no `question`: the why or how about the real world the video answers, e.g. \"Why are hailstones getting bigger?\"")
    d = c.get("data") if isinstance(c.get("data"), dict) else {}
    if not str(d.get("finding", "")).strip() or not re.search(r"\d|\b(half|double|doubled|tripled|twice|times)\b", str(d.get("finding", ""))):
        out.append(f"{i}: no `data.finding` with its number: the measured fact the video teaches")
    if not str(d.get("publisher", "")).strip() or d.get("url") not in (c.get("sources") or []):
        out.append(f"{i}: `data` needs its publisher and a url that is one of the candidate's sources")
    w = c.get("w5") if isinstance(c.get("w5"), dict) else {}
    miss = [k for k in W5 if not str(w.get(k, "")).strip()]
    if miss: out.append(f"{i}: `w5` is missing {', '.join(miss)}: a viewer must never ask who, what, when, where or why")
    return out


def seeds(path=SEEDS):
    """the operator's own verdicts on topics, for calibration"""
    try:
        d = json.loads(Path(path).read_text())
    except Exception:
        return ""
    good = "; ".join(d.get("good") or []); bad = "; ".join(d.get("bad") or [])
    return (f"  For calibration, topics the owner liked: {good}.\n" if good else "") + (f"  Topics the owner threw out: {bad}.\n" if bad else "")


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
    """the stranger's reply as json; a trailing comma before ] or } (2026-12-09: a whole batch's ranking lost to one)
    is dropped rather than losing the pick"""
    m = re.search(r"\{.*\}", text, re.S)
    if not m: return {}
    try: return json.loads(m.group(0))
    except json.JSONDecodeError: return json.loads(re.sub(r",(\s*[\]}])", r"\1", m.group(0)))


def rank(doc, ev=""):
    cs = doc["candidates"]
    items = "\n".join(f"[{c['id']}]\n  opens on: {c['hook']}\n  what happens: {c['story']}\n  the picture: {c['seen']}"
                      + (f"\n  it answers: {c['question']}" if c.get("question") else "")
                      + (f"\n  the fact it teaches: {c['data'].get('finding')} ({c['data'].get('publisher')})" if isinstance(c.get("data"), dict) else "") + "".join(f"\n  picture {k + 1}: {b}" for k, b in enumerate(c.get("beats") or [])) for c in cs)
    if not shutil.which("claude"): raise RuntimeError("claude CLI not installed")
    proc = subprocess.run(["claude", "-p", PROMPT.format(n=len(cs), items=items, evidence=ev, seeds=seeds()), "--model", os.environ.get("SHOWRUNNER_MODEL", "opus"), "--output-format", "text"], capture_output=True, text=True, timeout=420)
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
    grounded = str(doc.get("date", "")) >= GROUNDED_SINCE
    for r in rows: r["shallow"] = grounded and int(r.get("learn") or 0) < MIN_LEARN       # nothing true to take away: not picked
    rare = str(doc.get("date", "")) >= RARE_SINCE
    for r in rows: r["everyday"] = rare and int(r.get("rare") or 0) < MIN_RARE            # "things ramp trucks all the time": not picked
    mine = str(doc.get("date", "")) >= MINE_SINCE
    for r in rows: r["far_off"] = mine and int(r.get("mine") or 0) < MIN_MINE             # "these topics suck": a stranger's freak event, not picked
    why = str(doc.get("date", "")) >= WHY_SINCE
    for r in rows:
        r["not_why"] = why and int(r.get("why_score") or 0) < MIN_WHY                   # "why is hail getting bigger? That's a good idea"
        if why: r["far_off"] = False                                                   # MINE taught car keys and scams: scored, no longer a floor
    ok = [r for r in rows if not r.get("so_what") and not r["one_gag"] and not r["shallow"] and not r["everyday"] and not r["far_off"] and not r["not_why"] and int(r.get("stop") or 0) >= 7 and str(r.get("message_to_friend", "")).strip()]
    return {"ok": bool(ok), "pick": ok[0]["id"] if ok else None, "order": [r["id"] for r in ok], "ranking": rows,
            "note": raw.get("note", ""), "why_not": "" if ok else "the stranger would stop for none of them (stop under 7, 'so what', nothing to send, nothing learned, an everyday thing, nothing to do with the viewer's own life, or not a why about a thing you can see changing): write a new batch with real stakes"}


def check(script, used):
    """a daily story made after the pick existed has to name the pick it came from"""
    slug = script.get("slug"); done = {s["slug"] for s in used.get("stories", [])}
    if script.get("pipeline") != "daily" or slug in done: return []
    p = script.get("pick") or {}
    if not p: return [f"{slug}: no `pick` in script.json. The topic comes from daily/pick.py (README step 1), never from the run's first idea."]
    out = []
    f = Path(__file__).parent / "picks" / f"{p.get('date')}.pick.json"
    if not f.exists(): return [f"{slug}: {f.name} is not in daily/picks/"]
    cid = p.get("id") or slug          # the candidate's id, when the story folder is named differently
    d = json.loads(f.read_text())
    for g in sorted(f.parent.glob(f"{p.get('date')}.*.pick.json")):   # a day can rank more than one batch: the earlier ones are kept as <date>.<name>.pick.json
        e = json.loads(g.read_text())
        if cid not in d.get("order", []) and cid in e.get("order", []): d, f = e, g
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
