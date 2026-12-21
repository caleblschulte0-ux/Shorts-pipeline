#!/usr/bin/env python3
"""Baller Bro's daily posts: SPORTS MOMENTS (registry channel `trending`).

Operator, 2026-10-11, of the OG channel (439 graph races and Reddit
stories at ~3 views each): *"we need to turn that into something"*,
picked "sports moments" off the samples, then *"we'll switch it to
sports moments"*. The registry's `sports_moment` format says how many;
this is the run that makes and posts them.

Each slot is the sample maker's pipeline (`scripts/sports_samples.py`:
the week's most upvoted video posts on the sports subreddits, the brain
picks the moments with PEOPLE in them, the Twitch channel's editor cuts
them) plus the two things a post owes that a sample does not:

  * the SHOWRUNNER watches it and its block is sovereign, through the
    one shared policy (`shared/showrunner_gate`), fail-closed on a
    publish run;
  * the upload is CLAIMED ON MAIN before the API call, through the
    trending posted log's own `_guarded_upload` (`ClaimNotDurable`
    refuses an upload no later run could see). The Reddit permalink is
    the `topic`, so the same post is never cut twice whatever the title
    says.

    python scripts/run_sports.py              # post the registry's count
    python scripts/run_sports.py --dry-run    # render + judge, upload nothing
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import run_trending_daily as rt  # noqa: E402
from scripts import sports_samples as ss  # noqa: E402
from shared import channel_registry as reg  # noqa: E402
from shared import sports_scope  # noqa: E402

CHANNEL = "trending"
FORMAT = "sports_moment"
OUT = ROOT / "output" / "sports"
REPORT = ROOT / "sports_report.json"
#: Candidates one run may cut per slot it owes. Each costs a download, a
#: transcription, an author call, a render and a judge (about three
#: minutes), and a gate that refuses everything on a bad day must not eat
#: the whole job timeout. The first dry run (2026-10-11) passed one cut in
#: seven, so three tries a slot would post one video a day, not three.
TRIES_PER_SLOT = 5
# A refused cut is REPAIRED before the post is dropped (2026-10-14: an
# Ovechkin cut scored 83 and was held for our line over the source's
# banner and an ending that drifted off the emotion, and the run moved on
# to weaker posts). The judge's own problems and fixes go back to the
# author, the post is cut again and judged again by the same gate, up to
# REPAIRS times. Below REPAIR_MIN there is no moment worth repairing.
REPAIR_MIN = 60
REPAIRS = 2
# A run PICKS AGAIN when its picks are spent and the day is still short
# (2026-12-09: the brain picked eleven of 192 fresh posts, the judge passed
# one, and the run stopped at "shipped 1/6" with an hour of its job left;
# caaleb: "I'm only seeing 2 videos from today"). The untried posts go back
# to the same picker, REPICKS times, never past BUDGET_S, so a run on a bad
# day stops in time to commit its log instead of being killed mid-render.
REPICKS = 2
BUDGET_S = 90 * 60
# The picker's per-subreddit caps hold for the RUN, not for each pick
# (2026-12-10: the second pick started its counts at zero and the run cut
# eight MMA interviews out of nine, none of which passed).


def candidates(first: list[dict], fresh: list[dict], n: int, *,
               started: float, pick=None, clock=time.time,
               rounds: int = REPICKS, budget_s: float = BUDGET_S):
    """The run's picks, then fresh picks from the posts not yet tried,
    until the caller stops asking, the pool is spent or time is up."""
    tried: set[str] = set()
    per: dict[str, int] = {}
    caps = ss.sub_caps() if pick is None else {}
    batch = list(first)
    for r in range(rounds + 1):
        for c in batch:
            if c.get("url") in tried:
                continue
            if clock() - started > budget_s:
                print(f"[sports] out of time after {len(tried)} tries: "
                      f"stopping so the log is committed", flush=True)
                return
            sub = c.get("sub")
            if r and per.get(sub, 0) >= caps.get(sub, ss.PER_SUB):
                continue
            per[sub] = per.get(sub, 0) + 1
            tried.add(c.get("url"))
            yield c
        if r == rounds:
            return
        left = [c for c in fresh if c.get("url") not in tried
                and per.get(c.get("sub"), 0) < caps.get(c.get("sub"),
                                                        ss.PER_SUB)]
        if not left:
            return
        print(f"[sports] picks spent, the day is still short: picking "
              f"again from {len(left)} untried posts", flush=True)
        batch = (pick or ss.pick)(left, n)
        if not batch:
            return

def clip_edit_words(info: dict) -> list[dict]:
    """The downloaded post's transcript (cached by clip_edit)."""
    from third_capture import clip_edit
    try:
        return clip_edit.transcribe_words(Path(info["path"]))
    except Exception:  # noqa: BLE001
        return []


def permalink_key(c: dict) -> str:
    """The post's identity: its Reddit permalink, else its video URL."""
    p = (c.get("permalink") or "").strip()
    if p.startswith("/"):
        p = "https://www.reddit.com" + p
    return (p or c.get("url") or "").split("?")[0].rstrip("/")


# A POST THAT CAN NEVER BE CUT IS NOT PICKED AGAIN (2026-11-14: 72 of 252
# slots in ten days went to 28 posts already refused for being too short or
# silent; one Kaka post was downloaded and refused twelve times, each time
# in place of a post that could have run). What the footage itself rules
# out is remembered for good; a failed download only after `DL_TRIES`.
REFUSED = ROOT / "state" / "sports_refused.json"
FOR_GOOD = ("too short: the post runs", "no sound", "not English",
            "author: no setup or no payoff", "someone else's edit")
# A POST THE JUDGE BLOCKED IN TWO RUNS IS DONE (2026-12-04: Baker
# Mayfield's presser was cut, judged and blocked six times across three
# runs, Al Michaels on Tucker and Joey McGuire three each; every try took
# a slot's minutes from a post never judged). A run already repairs a
# block REPAIRS times from the judge's own notes. One more run gets a
# second look (the cutter may have improved since); a second block, like
# a second failed download, is for good.
STRIKES = ("download failed", "showrunner_block")
DL_TRIES = 2


def load_refused(path: Path | None = None) -> dict:
    try:
        d = json.loads((path or REFUSED).read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def note_refused(refused: dict, key: str, why: str) -> None:
    """Remember why `key` was refused, when it is a reason that lasts."""
    if not key or not why:
        return
    if why.startswith(FOR_GOOD):
        refused[key] = {"why": why[:160], "n": DL_TRIES}
    elif why.startswith(STRIKES):
        n = int((refused.get(key) or {}).get("n") or 0) + 1
        refused[key] = {"why": why[:160], "n": n}


def never_again(refused: dict) -> set[str]:
    return {k for k, v in refused.items()
            if int((v or {}).get("n") or 0) >= DL_TRIES}


def already_used(pool: list[dict], log: dict) -> set[str]:
    """Keys of pool posts the channel has already posted or claimed."""
    seen = {rt._norm(e.get("topic")) for e in log.get("posted") or []}
    seen |= {rt._norm(u.get("topic")) for u in log.get("uploads") or []}
    seen.discard("")
    return {permalink_key(c) for c in pool
            if rt._norm(permalink_key(c)) in seen}


def next_slot(slots, *, after: str = "", now: datetime | None = None,
              log: dict | None = None) -> str:
    """The next publish slot at least fifteen minutes out, later than the
    one the last post took AND the registry's gap clear of every other
    Baller Bro video going live (`log`, the trending posted log) — asked
    at upload time, not run start, because a run that spent an hour on
    cuts the gate refused must not hand YouTube a publishAt that has
    already passed, and a catch-up run must not land on a slot an earlier
    run or a mailbox ship already filled (operator, 2026-10-14: "we can't
    drop 3 videos in 2 hours")."""
    from shared import post_spacing
    now = now or datetime.now(timezone.utc)
    busy = post_spacing.taken(log or {}, now=now)
    gap = post_spacing.min_gap(CHANNEL)
    t = post_spacing.next_free_slot(slots or rt._publish_slots(), busy, gap,
                                    after=post_spacing.parse(after), now=now)
    return post_spacing.iso(t)


def description(meta: dict, c: dict, music: list | None = None) -> str:
    """Caption, the call to action, the credit, the music's credit (the
    NCS licence asks for it), the tags."""
    parts = [meta.get("caption") or c.get("post_title") or "",
             meta.get("cta") or ""]
    parts.append(f"Via r/{c.get('sub')}: {permalink_key(c)}")
    orig = c.get("original") if isinstance(c.get("original"), dict) else {}
    if orig.get("url"):
        # the cut is made from the uncaptioned original, and says so
        parts.append(f"Footage: {orig.get('channel') or 'YouTube'}: "
                     f"{orig['url']}")
    parts += [m["credit"] for m in music or []
              if isinstance(m, dict) and m.get("credit")]
    tags = " ".join(f"#{t.lstrip('#')}" for t in meta.get("hashtags") or [])
    if tags:
        parts.append(tags)
    return "\n\n".join(p for p in parts if p.strip())


def tags(meta: dict, c: dict) -> list[str]:
    out = [t.lstrip("#") for t in meta.get("hashtags") or []]
    out += [c.get("who") or "", c.get("sub") or "", "sports", "shorts"]
    return [t for i, t in enumerate(out) if t and t not in out[:i]][:15]


def over_graphic(v: dict) -> bool:
    """The judge saw our line over a graphic the footage carries."""
    ws = v.get("weakest_scene") or {}
    text = " ".join([str(ws.get("failure_class") or "")]
                    + [str(x) for x in v.get("auto_fails") or []]
                    + [str(x) for x in v.get("problems") or []]).lower()
    return ("text_over_source" in text or "over the source" in text
            or "banner" in text or "lower-third" in text
            or "lower third" in text or "scorebug" in text)


def someone_elses_edit(ledger: dict | None) -> str:
    """A post that is another channel's finished edit, not the moment
    (2026-11-16: Keyshawn Bryant and Hutchinson went out as GTV-style
    edits, their burned-in word captions under our line, two sets of text
    on one clip). OCR read the footage's own words on screen while they
    were said (`clip_edit.own_captions`), on the first cut, before any
    repair turned our captions off. Refused for good."""
    if (ledger or {}).get("own_captions"):
        return ss.THEIR_EDIT
    return ""


TALKING_HEAD_NOTES = (
    "THIS CUT IS A TALKING HEAD: someone talks the whole time and nothing "
    "they talk about is ever shown (2026-11-17: Carlisle calling LeBron an "
    "AI machine posted as 32 seconds of two faces and no basketball). Cut "
    "in what they talk about at the second they say it, the player, the "
    "play, the game, for at least a fifth of the cut, and end on it. If "
    "nothing they talk about can be shown, complete=false.")


# A talking cut must SHOW what is talked about for at least this share of
# it (2026-11-25: Andrew Heaney posted as 42 seconds of a podcast face
# with one five-second cut-in of an unrelated field, 12%: a talking head
# with a fig leaf, which the any-cut-in rule passed).
SHOWN_MIN = 0.2


def talking_head(ledger: dict | None) -> bool:
    """Someone talks the whole cut and nothing they talk about is played
    after it (no montage) or cut in for at least SHOWN_MIN of the cut. A
    clip that IS the game is not this."""
    led = ledger or {}
    if not led.get("talking") or led.get("outro"):
        return False
    if not led.get("cut_in"):
        return True
    shown, dur = led.get("cut_in_s"), led.get("duration")
    try:
        return float(shown) / float(dur) < SHOWN_MIN
    except (TypeError, ValueError, ZeroDivisionError):
        return False


def words_collide(v: dict) -> bool:
    """The judge saw our word captions on top of the footage's own text
    (its subtitles, a scorebug, a burned-in title). Four of the 68 holds
    in the 2026-11-14 audit said so while OCR had read the band as free;
    the repair then turned the line, never the words, off it."""
    # ONE NOTE HAS TO SAY BOTH (2026-12-21, Bucky Irving: "our line runs
    # over the TV scorebug in the game cut-in" in one note and "with no
    # captions the payoff only lands with sound on" in another read as a
    # caption clash, the repair took the word captions off, and the judge
    # asked for them back twice more). A note that the captions are
    # MISSING is never a clash.
    notes = [str(v.get("one_line") or "")] \
        + [str(x) for x in v.get("problems") or []] \
        + [str(x) for x in v.get("auto_fails") or []]
    for note in notes:
        for part in re.split(r"(?<=[.;:!?])\s+|,\s+(?:and|but)\s+",
                             note.lower()):
            if _MISSING_WORDS.search(part):
                continue
            ours = ("caption" in part or "subtitle" in part
                    or "our words" in part)
            clash = any(w in part for w in (
                "collide", "on top of", "stacked", "over the clip's own",
                "burned-in", "burned in", "scorebug", "overlap"))
            if ours and clash:
                return True
    return False


_MISSING_WORDS = re.compile(
    r"\b(?:no|without|lacks?|missing|needs?|add|adds|adding|absent)\b"
    r"[^.;]{0,40}\b(?:captions?|subtitles?)\b"
    r"|\b(?:captions?|subtitles?)\b[^.;]{0,25}\b(?:missing|absent|"
    r"would help|are needed)\b")


def repair_notes(v: dict, meta: dict) -> str:
    """The refused cut's verdict, in words the author can cut from."""
    cut = (meta.get("edit") or {}).get("cut") or {}
    lines = [f"THE JUDGE REFUSED YOUR LAST CUT ({v.get('score')}/100). "
             f"It was titled {meta.get('title')!r} with the line "
             f"{meta.get('hook')!r}, cut from {cut.get('start')}s to "
             f"{cut.get('end')}s of the source. Cut it again so every "
             "problem below is gone: move the start and end, rewrite the "
             "title and line so they promise only what the footage shows. "
             "If it cannot be fixed from this footage, complete=false.",
             f"Verdict: {v.get('one_line') or ''}"]
    lines += [f"Problem: {p}" for p in (v.get("problems") or [])[:5]]
    lines += [f"Fix: {f}" for f in (v.get("fixes") or [])[:5]]
    said = ss.ending_notes("\n".join(lines[2:]))
    if said:
        # the judge's most common sports note, and the one a repair kept
        # answering with the same last second
        lines.append(
            f"THE ENDING WAS REFUSED. The last cut ended at "
            f"{cut.get('end')}s of the source; do not end there again. "
            "End on the line or the reaction the judge names, said in "
            "full, a beat after it, and keep nothing after it:\n" + said)
    return "\n".join(lines)


# THE SAME STORY FROM ANOTHER POST IS A REPEAT (2026-12-02: the Luka
# Doncic fan incident went out on 11-28 and again on 12-01 from a second
# Reddit post, and Josh Hokit three times in four days; the permalink was
# the only dedupe). The guard is the shared one, `shared/near_duplicate`;
# the person window is the registry's `repeat.same_person_days`.
def person_days(reg_=None) -> int:
    """`repeat.same_person_days` under trending's sports_moment; a registry
    without it gets the whole no-repeat window (strict, never open)."""
    from shared import near_duplicate as nd
    try:
        v = (reg.format_spec(CHANNEL, FORMAT, reg_).get("repeat") or {}) \
            .get("same_person_days")
    except Exception:  # noqa: BLE001
        v = None
    return nd.window_days(CHANNEL) if v is None else int(v)


def recent_posts(now: datetime | None = None) -> list[dict]:
    """Every trending upload posted or claimed inside the no-repeat window."""
    from shared import near_duplicate as nd
    return nd.posted_corpus(nd.window_days(CHANNEL), channels=(CHANNEL,),
                            root=ROOT, now=now, claims=True)


def _named(r: dict) -> str:
    return f"{r.get('title')!r} ({r.get('at', '')[:10]}, {r.get('url') or r.get('topic')})"


def repeats(c: dict, corpus: list[dict], *, title: str = "",
            brain: bool = True, person: bool = True,
            now: datetime | None = None, days: int | None = None,
            log=print) -> str:
    """Why posting `c` would repeat something on the channel, naming the
    video it repeats; "" when it is new. `title` is ours once the author
    wrote it, else the Reddit title stands in. Three checks, cheapest
    first: the title words (`duplicate_of`); the person, who may not be
    back inside `same_person_days` unless a brain ANSWERS that this is
    clearly a different story (no brain keeps it out); and the brain over
    the whole window, which fails open."""
    from datetime import timedelta
    from shared import near_duplicate as nd
    text = (title or c.get("post_title") or "").strip()
    if not text:
        return ""
    rows = [r for r in corpus if r.get("title")]
    by_title = {r["title"]: r for r in rows}
    hit = nd.duplicate_of(text, list(by_title))
    if hit:
        return f"same story: repeats {_named(by_title[hit])}"
    cand = {"title": text}
    if title and c.get("post_title"):
        cand["topic"] = c["post_title"]
    who = (c.get("who") or "").strip() if person else ""
    if who:
        now = now or datetime.now(timezone.utc)
        since = (now - timedelta(days=person_days() if days is None
                                 else days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        recent = [r for r in rows if r.get("at", "") >= since
                  and nd.person_in(who, f"{r['title']} {r.get('topic', '')}")]
        # The same person on two days running is ALLOWED when a brain
        # says it is a different clip (operator, 2026-12-10, taking back
        # a two-day hard block: "at the end of the day, 2 different
        # clips ... an overkill rule where someone can't get posted 2 days
        # in a row").
        if recent and not (brain and nd.brain_says_different(
                cand, [r["title"] for r in recent], log=log)):
            return (f"same person: {who} was already in "
                    f"{_named(recent[-1])} and no brain said this is "
                    f"clearly a different story")
    if brain:
        hit = nd.brain_duplicate_of(cand, list(by_title), log=log)
        if hit:
            return f"same story (brain): repeats {_named(by_title[hit])}"
    return ""


def _rank(gate: dict) -> tuple:
    return (not gate.get("blocked"),
            (gate.get("verdict") or {}).get("score") or 0)


def keep_best(best, gate, made, meta, mp4: Path):
    """The best cut so far (ships first, then score), its file copied
    aside so a polish that makes it worse costs nothing."""
    import shutil
    if best is not None and best["gate"] is gate:
        return best
    if best is None or _rank(gate) > _rank(best["gate"]):
        keep = mp4.with_suffix(".best.mp4")
        try:
            shutil.copyfile(mp4, keep)
        except OSError:
            return best
        return {"gate": gate, "made": made, "meta": meta, "mp4": keep}
    return best


def wants_repair(gate: dict, q: dict, done: int) -> bool:
    """A block worth fixing gets REPAIRS tries; a cut the judge SHIPS
    under the format's quality.target is polished from the judge's own
    notes polish_rounds more (operator, 2026-12-05, of a day of 70-78
    passes the judge itself called "a flat talking head": "This recent
    string of videos we posted are all kind of ass")."""
    score = (gate.get("verdict") or {}).get("score") or 0
    if score < REPAIR_MIN:
        return False
    if gate.get("blocked"):
        return done < REPAIRS
    t = q.get("target")
    return bool(t) and score < t and \
        done < REPAIRS + int(q.get("polish_rounds") or 0)


def below_bar(gate: dict, q: dict) -> str:
    """A shipped cut under the format's quality.ship_min does not post:
    code adding a block, never removing one."""
    m = q.get("ship_min")
    score = (gate.get("verdict") or {}).get("score") or 0
    if gate.get("blocked") or not m or score >= m:
        return ""
    return (f"below the channel bar: the judge shipped it at {score}, "
            f"the bar is {m}")


def judge(mp4: Path, c: dict, meta: dict, hook: str, *,
          will_upload: bool) -> dict:
    from shared import showrunner_gate
    slug = rt._slug(f"sports {c.get('who')} {permalink_key(c)[-12:]}")
    ctx = {"slug": slug, "title": meta.get("title"), "hook": hook,
           "format": FORMAT, "topic": permalink_key(c),
           "segments": [c.get("post_title"), meta.get("caption")]}
    gate = showrunner_gate.run(mp4, slug=slug, context=ctx,
                               will_upload=will_upload)
    showrunner_gate.log(gate, slug)
    return gate


STARTED = time.time()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=None,
                    help="default: the registry's sports_moment target")
    ap.add_argument("--period", default="week")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    # the registry's take.state "sample" is made on a dry run only
    from third_capture import take
    take.set_run(publishing=not a.dry_run)

    want = a.count if a.count is not None else \
        reg.target_mix(CHANNEL).get(FORMAT, 0)
    report = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
              "format": FORMAT, "want": want, "dry_run": a.dry_run,
              "slots": []}

    refused: dict = {}
    noted: set[int] = set()

    def _save():
        REPORT.write_text(json.dumps(report, indent=1, default=str))
        for k, r in enumerate(report["slots"]):
            if k not in noted and r.get("skipped"):
                noted.add(k)
                note_refused(refused, r.get("topic") or "", r["skipped"])
        if refused:
            REFUSED.parent.mkdir(parents=True, exist_ok=True)
            REFUSED.write_text(json.dumps(refused, indent=1, sort_keys=True))

    if not want:
        print(f"[sports] the registry asks for no {FORMAT} today", flush=True)
        _save()
        return 0

    rt._refresh_log_from_origin()
    log = rt.load_log()
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    done_today = [e for e in rt.uploaded_on(log, today)
                  if e.get("format") == FORMAT]
    need = max(0, want - len(done_today))
    report["already_today"] = len(done_today)
    if not need and not a.dry_run:
        print(f"[sports] {len(done_today)}/{want} already posted today",
              flush=True)
        _save()
        return 0
    need = need or want

    pool = ss.discover(a.period)
    used = already_used(pool, log)
    refused = load_refused()
    gone = never_again(refused)
    fresh = [c for c in pool if permalink_key(c) not in used
             and permalink_key(c) not in gone]
    report.update(pool=len(pool), already_posted=len(used),
                  refused_before=len([c for c in pool
                                      if permalink_key(c) in gone]))
    print(f"[sports] {len(pool)} posts, {len(used)} already used, "
          f"{len(fresh)} fresh", flush=True)
    if not fresh:
        print("::error::no fresh sports video posts reached the runner",
              flush=True)
        _save()
        return 1

    picks = ss.pick(fresh, need * TRIES_PER_SLOT)
    corpus = recent_posts()
    slots = [tuple(s) for s in
             reg.channel(CHANNEL).get("cadence", {})
             .get("publish_slots_central") or []] or None
    last_slot = ""
    work = OUT / "work"
    work.mkdir(parents=True, exist_ok=True)
    shipped = 0
    for c in candidates(picks, fresh, need * TRIES_PER_SLOT,
                        started=STARTED):
        if shipped >= need:
            break
        row = {k: c.get(k) for k in ("sub", "who", "why", "post_title",
                                     "upvotes", "url")}
        row["topic"] = permalink_key(c)
        report["slots"].append(row)
        again_ = repeats(c, corpus)
        if again_:
            row["skipped"] = again_
            print(f"[sports] REFUSED {c.get('post_title')!r}: {again_}",
                  flush=True)
            _save()
            continue
        _save()
        t0 = time.time()
        info = ss.fetch(c, work)
        if not info:
            row["skipped"] = "download failed"
            continue
        # everything the footage itself rules out, before the author and
        # the render are spent on it
        short = (ss.unfit(info) or ss.too_short(info)
                 or ss.not_english(info) or ss.their_edit(info))
        if short == ss.THEIR_EDIT:
            # THE CLEAN ORIGINAL (funnel/clean_source.py): a captioned
            # re-edit of a real press conference or broadcast is still
            # refused, but the same moment, proven word for word in an
            # uncaptioned original, is cut in its place. The Reddit post
            # stays the topic; none found, the refusal stands.
            clean = ss.clean_source(c, info, work)
            if clean:
                info, short = clean, ""
                row["original"] = clean.get("original")
        if short:
            row["skipped"] = short
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", (c.get("who") or "").lower()
                      ).strip("-")[:40] or "clip"
        mp4 = OUT / f"{len(report['slots']):02d}_{slug}.mp4"
        try:
            made = ss.make(c, info, mp4)
        except Exception as e:  # noqa: BLE001
            row["skipped"] = f"render failed: {type(e).__name__}: {e}"[:300]
            continue
        if made.get("skipped") or not mp4.exists():
            row["skipped"] = made.get("skipped") or "no render"
            continue
        meta = made.get("meta") or {}
        if not meta.get("title"):
            # no brain wrote it: a post with no title of ours is not a post
            row["skipped"] = "author: no title"
            continue
        row.update(title=meta["title"], hook=made.get("hook"),
                   ledger=made.get("ledger"))
        # our own title, words only: the person and the brain were asked
        # before the cut
        again_ = repeats(c, corpus, title=meta["title"], brain=False,
                         person=False)
        if again_:
            row["skipped"] = again_
            print(f"[sports] REFUSED {meta['title']!r}: {again_}", flush=True)
            continue
        theirs = someone_elses_edit(made.get("ledger"))
        if theirs:
            row["skipped"] = theirs
            continue
        if talking_head(made.get("ledger")):
            try:
                again = ss.make(c, info, mp4, notes=TALKING_HEAD_NOTES)
            except Exception as e:  # noqa: BLE001
                again = {"skipped": f"render failed: {type(e).__name__}"}
            if (not again.get("skipped") and mp4.exists()
                    and (again.get("meta") or {}).get("title")
                    and not talking_head(again.get("ledger"))):
                made, meta = again, again["meta"]
                row.update(title=meta["title"], hook=made.get("hook"),
                           ledger=made.get("ledger"))
            else:
                # A TALKING HEAD IS FINE WHEN IT IS INTERESTING (operator,
                # 2026-12-08: "interview clips that are just like talking
                # heads, like that's fine, especially if they're
                # interesting ... I didn't say this has to be forced"):
                # the retry asked for more b-roll and found none, so the
                # first cut goes to the judge as it is
                print("[sports] talking head: no more b-roll found — "
                      "the judge decides", flush=True)
        said = " ".join(w["w"] for w in clip_edit_words(info))
        made_up = sports_scope.invented(meta["title"], c.get("post_title"),
                                        said)
        if made_up:
            # RETITLED, not dropped (2026-11-13: Kerr on Butler's coach act
            # was refused twice for "Warriors", true but unsaid, and a good
            # post was lost over one word). The author gets one more go
            # with the word named; the same check then decides.
            try:
                again = ss.make(c, info, mp4, notes=(
                    f"YOUR TITLE {meta['title']!r} WAS REFUSED: {made_up}. "
                    "Write the title again naming only what the post title "
                    "or the clip itself says."))
            except Exception as e:  # noqa: BLE001
                again = {"skipped": f"render failed: {type(e).__name__}"}
            ameta = again.get("meta") or {}
            if not again.get("skipped") and ameta.get("title") and \
                    not sports_scope.invented(ameta["title"],
                                              c.get("post_title"), said):
                made, meta = again, ameta
                row.update(title=meta["title"], hook=made.get("hook"),
                           ledger=made.get("ledger"))
                made_up = ""
        if made_up:
            row["skipped"] = f"author: {made_up}"
            continue
        # A length floor in code, ahead of any judge (operator, 2026-11-11:
        # a three-second Tomlin cut posted on a fallback judge's pass)
        brief = sports_scope.too_short(ss._dur(mp4))
        if brief:
            row["skipped"] = brief
            continue

        gate = judge(mp4, c, meta, made.get("hook") or "",
                     will_upload=not a.dry_run)
        line_top = False
        no_words = False
        q = reg.quality(CHANNEL, FORMAT)
        best = None
        for _ in range(REPAIRS + int(q.get("polish_rounds") or 0)):
            v = gate.get("verdict") or {}
            best = keep_best(best, gate, made, meta, mp4)
            if not wants_repair(gate, q, len(row.get("repairs") or [])):
                break
            line_top = line_top or over_graphic(v)
            no_words = no_words or words_collide(v)
            row.setdefault("repairs", []).append(
                {"score": v.get("score"), "reason": gate.get("reason")})
            try:
                again = ss.make(c, info, mp4, notes=repair_notes(v, meta),
                                line_top=line_top, no_words=no_words,
                                carry=ss.worked(made))
            except Exception as e:  # noqa: BLE001
                print(f"[sports] repair failed: {e}", flush=True)
                break
            if (again.get("skipped") or not mp4.exists()
                    or not (again.get("meta") or {}).get("title")):
                break
            made, meta = again, again["meta"]
            row.update(title=meta["title"], hook=made.get("hook"),
                       ledger=made.get("ledger"))
            gate = judge(mp4, c, meta, made.get("hook") or "",
                         will_upload=not a.dry_run)
        best = keep_best(best, gate, made, meta, mp4)
        if best and best["gate"] is not gate:
            # the polish made it worse: the better cut goes out
            import shutil
            shutil.copyfile(best["mp4"], mp4)
            gate, made, meta = best["gate"], best["made"], best["meta"]
            row.update(title=meta["title"], hook=made.get("hook"),
                       ledger=made.get("ledger"))
        low = below_bar(gate, q)
        if low:
            row["skipped"] = low
            continue
        brief = sports_scope.too_short(ss._dur(mp4))
        if brief:                     # a repair re-cut it short
            row["skipped"] = brief
            continue
        row["showrunner"] = {"blocked": gate["blocked"],
                             "reason": gate.get("reason"),
                             "score": (gate.get("verdict") or {})
                             .get("score")}
        if gate["blocked"]:
            row["skipped"] = f"showrunner_block: {gate.get('reason')}"
            continue
        if a.dry_run:
            row.update(ok=True, video_url="(dry-run)", file=mp4.name)
            shipped += 1
            continue

        rt._refresh_log_from_origin()
        publish_at = next_slot(slots, after=last_slot, log=rt.load_log())
        desc = description(meta, c, (made.get("ledger") or {}).get("music"))
        tg = tags(meta, c)

        def _do_upload():
            from shared.uploaders import YouTubeUploader
            up = YouTubeUploader(channel="").upload(
                file_path=mp4, title=meta["title"][:100], description=desc,
                tags=tg, publish_at=publish_at, category="17",
                # Real game footage, no AI voice or imagery: no label.
                synthetic_media=False)
            return getattr(up, "url", None) or str(up)
        try:
            row["video_url"] = rt._guarded_upload(
                title=meta["title"], topic=row["topic"], fmt=FORMAT,
                publish_at=publish_at, do_upload=_do_upload,
                extra={"songs": made.get("songs")})
        except rt.DuplicateUpload as e:
            row["skipped"] = f"duplicate: {e}"
            continue
        except rt.ClaimNotDurable as e:
            row["error"] = f"claim not durable: {e}"
            print(f"::error::{e}", flush=True)
            break
        except Exception as e:  # noqa: BLE001
            row["error"] = f"upload failed: {type(e).__name__}: {e}"[:300]
            print(f"::error::[sports] {row['error']}", flush=True)
            continue
        last_slot = publish_at
        corpus.append({"title": meta["title"], "topic": row["topic"],
                       "channel": CHANNEL, "url": row["video_url"],
                       "at": datetime.now(timezone.utc)
                       .strftime("%Y-%m-%dT%H:%M:%SZ")})
        row.update(ok=True, publish_at=publish_at,
                   seconds=round(time.time() - t0))
        shipped += 1
        print(f"[sports] POSTED {meta['title']!r} -> {row['video_url']} "
              f"(goes live {publish_at})", flush=True)
        try:
            from shared.crosspost import crosspost
            x = crosspost(CHANNEL, mp4, meta["title"][:100], desc, tg,
                          publish_at=publish_at)
            if x:
                row["crossposts"] = x
        except Exception as e:  # noqa: BLE001
            print(f"[sports] crosspost skipped: {e}", flush=True)
        _save()

    report["shipped"] = shipped
    _save()
    print(f"[sports] shipped {shipped}/{need}", flush=True)
    for r in report["slots"]:
        print(f"  {'OK  ' if r.get('ok') else 'SKIP'} r/{r['sub']} "
              f"{r['who']}: {r.get('title') or r['post_title'][:60]!r} "
              f"{r.get('skipped') or r.get('error') or ''}", flush=True)
    return 0 if shipped else 1


if __name__ == "__main__":
    sys.exit(main())
