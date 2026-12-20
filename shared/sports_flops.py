"""Baller Bro learns which KINDS of clip flop, and stops making them.

Operator, 2026-12-03: *"we need to be sure we're frequently checking the
analytics, like, on every video we post every day ... it's very clear
what types of videos get views and what types don't ... that one baseball
guy standing there with his jersey ... got no views ... We don't need to
be doing anything like this ever again ... not everything is, like, oh,
one time and you can call it off, but ... the hockey shit, like, no one
really gives a fuck. We need to cut that shit out."*

Every posted sports moment is filed under one KIND from a fixed list,
read once by a brain from its title and remembered
(`state/sports_kinds.json`). Every run, against the day's analytics
snapshot (refreshed daily by daily.yml), a kind with at least `MIN_N`
judged videos whose median views are under `DROP_SHARE` of the channel's
median is DROPPED: the picker is told, and code refuses any pick of that
kind. A subreddit far enough below the best (`SUB_DROP_SHARE`, at least
`SUB_MIN_N` posts) is dropped the same way. One flop never drops
anything: a pattern does. Nothing is dropped for good either: a kind
whose numbers recover comes back on its own.
"""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KINDS_FILE = ROOT / "state" / "sports_kinds.json"

#: The kinds a clip can be. A fixed list, so a kind's record adds up.
KINDS = {
    "star_talk": "a known player or coach saying something spicy, funny "
                 "or surprising about another star, a team or themselves",
    "funny_interview": "a funny press conference, interview or mic'd-up "
                       "line from someone fans may not know",
    "emotional": "tears, a tribute, a heartfelt speech",
    "big_play": "a play itself: a dunk, a catch, a goal, a hit",
    "fight": "a fight, scuffle, bench clearing or heated argument",
    "fan": "a fan or crowd doing something",
    "blooper": "a mistake, fall or fail that is funny",
    "ceremony": "a ceremony or moment where nobody says anything worth "
                "hearing: anthem, jersey or statue reveal, ovation, "
                "someone standing there",
    "behind_scenes": "locker room, practice, tunnel, warmups",
    "other": "none of these",
}
MIN_N = 4              # judged videos of a kind before it can be dropped
DROP_SHARE = 0.35      # a kind under this share of the channel median
SUB_MIN_N = 6
SUB_DROP_SHARE = 0.25  # a subreddit under this share of the best's median

CLASSIFY = ("You sort sports Short titles into kinds. Kinds:\n"
            + "\n".join(f"- {k}: {v}" for k, v in KINDS.items())
            + "\nReturn ONLY JSON {\"kinds\": {\"<number>\": \"<kind>\"}}"
            " with one kind from that list for every numbered title.")


def norm(title) -> str:
    return re.sub(r"\s+", " ", str(title or "")).strip().lower()


def load(path: Path = KINDS_FILE) -> dict[str, str]:
    try:
        d = json.loads(Path(path).read_text())
        return {k: v for k, v in d.items() if v in KINDS} \
            if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def classify(titles: list[str], ask, path: Path = KINDS_FILE,
             batch: int = 60) -> dict[str, str]:
    """Every title's kind: the remembered ones, then one brain call per
    `batch` new ones (`ask(user, system)`), written back. A title no brain
    answered stays unknown, and is asked again next run."""
    known = load(path)
    before = dict(known)
    new = [t for t in dict.fromkeys(norm(t) for t in titles if t)
           if t not in known]
    for i in range(0, len(new), batch):
        part = new[i:i + batch]
        try:
            got = (ask("\n".join(f"[{j}] {t}" for j, t in enumerate(part)),
                       CLASSIFY) or {}).get("kinds") or {}
        except Exception:  # noqa: BLE001
            got = {}
        for j, t in enumerate(part):
            k = str(got.get(str(j)) or got.get(j) or "").strip()
            if k in KINDS:
                known[t] = k
    if known == before:
        return known          # nothing learned: the file is left alone
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(dict(sorted(known.items())),
                                         indent=1) + "\n")
    except OSError:
        pass
    return known


def kind_medians(judged: list[dict], kinds: dict[str, str]
                 ) -> dict[str, tuple[float, int]]:
    by: dict[str, list[int]] = {}
    for v in judged:
        k = kinds.get(norm(v.get("title")))
        if k:
            by.setdefault(k, []).append(int(v.get("views") or 0))
    return {k: (statistics.median(x), len(x)) for k, x in by.items()}


def dropped_kinds(judged: list[dict], kinds: dict[str, str]
                  ) -> dict[str, str]:
    """{kind: why} for every kind that keeps flopping."""
    views = [int(v.get("views") or 0) for v in judged]
    if len(views) < 2 * MIN_N:
        return {}
    channel = statistics.median(views)
    out = {}
    for k, (m, n) in kind_medians(judged, kinds).items():
        if k != "other" and n >= MIN_N and m < DROP_SHARE * channel:
            out[k] = (f"{n} videos, median {int(m)} views against "
                      f"{int(channel)} for the channel")
    return out


#: A post the feed never tested says nothing about its kind (2026-12-20:
#: from 12-09 YouTube stopped showing the whole channel in the Shorts
#: feed for days at a time; every post in those days got 2-50 views
#: whatever it was, eleven of them were big plays, and `dropped_kinds`
#: refused every big play the picker offered, "median 53 views against
#: 587", so the channel filled with press conferences). A post counts
#: only if the feed was carrying the channel around it: the median of the
#: `DARK_SPAN` posts either side of it in time, itself included, reaches
#: `DARK_SHARE` of what a tested post here gets (the upper quartile), or
#: the post itself does.
DARK_SPAN = 4
DARK_SHARE = 0.1
DARK_MIN_N = 12


def lit(judged: list[dict]) -> list[dict]:
    """`judged` without the posts made while the feed was not carrying
    the channel; all of it when there is too little to tell."""
    rows = sorted(judged, key=lambda v: str(v.get("published_at") or ""))
    if len(rows) < DARK_MIN_N:
        return list(judged)
    views = [int(v.get("views") or 0) for v in rows]
    floor = DARK_SHARE * statistics.quantiles(views, n=4)[2]
    out = []
    for i, v in enumerate(rows):
        near = views[max(0, i - DARK_SPAN):i + DARK_SPAN + 1]
        if views[i] >= floor or statistics.median(near) >= floor:
            out.append(v)
    return out


def dropped_subs(rows: list[tuple[float, int, str]]) -> dict[str, str]:
    """{subreddit: why} from (median, posts, sub) rows, best first."""
    if len(rows) < 2:
        return {}
    best = rows[0][0]
    return {s: f"{n} videos, median {int(m)} views against {int(best)} "
               f"for r/{rows[0][2]}"
            for m, n, s in rows
            if n >= SUB_MIN_N and m < SUB_DROP_SHARE * best}


def brief(kinds_out: dict[str, str], subs_out: dict[str, str]) -> str:
    """What the picker is told, or ''."""
    if not kinds_out and not subs_out:
        return ""
    lines = [f"  - {k} ({KINDS[k]}): {why}" for k, why in kinds_out.items()]
    lines += [f"  - anything from r/{s}: {why}" for s, why in subs_out.items()]
    return ("\n\nNEVER PICK THESE: our viewers keep scrolling past them "
            "(our own numbers):\n" + "\n".join(lines))
