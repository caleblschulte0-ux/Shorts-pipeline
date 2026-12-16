"""The CLEAN ORIGINAL of a moment a post shows as someone else's edit.

Baller Bro (2026-12-16): half of a posting run's skipped posts (7 of 14)
were refused as "someone else's edit: the footage already carries burned-in
captions of what is said": a Michael Jordan interview, Erik Spoelstra and
Bryce Young press conferences, a Dave Canales sideline highlight. The
refusal is right (the judge blocks the same cuts as a re-upload of another
creator's captioned edit) and it stays. But every one of those is a real
press conference or broadcast that a team or fan account captioned, and
the uncaptioned original is on YouTube.

So when a post is refused that way, the run asks here for the original:

    from funnel import clean_source
    got = clean_source.find(title, who, post_words, work,
                            transcribe=..., fit=...)

- SEARCH and DOWNLOAD are the funnel's own (`hot_clips.youtube`,
  `find_footage.download`, which falls back to `yt_convert`): free
  downloads only, nothing private here.
- A candidate is the same moment only when it is PROVEN (`locate`): its
  own transcript holds a long run of the post's spoken words, in order,
  and most of the post's words around that run. That also says WHERE in
  the candidate the moment is; `window` cuts it out with a lead-in and a
  tail, so the setup and ending passes downstream have room.
- A phone edit, a low or letterboxed picture, a title that says it is an
  edit or a compilation, and anything the caller's `fit` refuses (the
  channel's own checks: burned-in captions, language, length) is not used.
- A handful of candidates and a time budget a post; nothing is kept
  outside `work`; it NEVER raises. No original found means None, and the
  caller's refusal stands exactly as it was.
"""
from __future__ import annotations

import re
import subprocess
import time
from difflib import SequenceMatcher
from pathlib import Path

RUN = 8             # consecutive spoken words that must match, in order
SHARE = 0.5         # and this share of the post's words, around that run
SLACK_S = 8.0       # how far outside the implied span the rest is looked for
LEAD_S = 10.0       # kept in front of the moment (room for the setup)
TAIL_S = 10.0       # and behind it (room for the ending to land)
CANDIDATES = 4      # videos tried per post
BUDGET_S = 420      # no new candidate is started after this long
DAYS = 365          # how far back the search reaches
MAX_S = 900         # a press conference, not a full game (find_footage's)

#: A title that says the video is itself somebody's edit.
EDITED = re.compile(r"\b(compilation|mix(tape)?|edit(ed|s)?|meme[sd]?|tiktok|"
                    r"reacts?|reaction|reacting|#shorts?|shorts)\b", re.I)
_TAG = re.compile(r"^\s*(\[[^\]]*\]|\([^)]*\))\s*")
_KIND = re.compile(r"\b(press conference|presser|interview|post ?game|"
                   r"postgame|media day|mic'?d up|sideline)\b", re.I)


def _key(w) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(w or "").lower())


def _spoken(words: list[dict]) -> list[tuple[str, float, float]]:
    out = []
    for w in words or []:
        k = _key(w.get("w"))
        if k:
            s = float(w.get("s") or 0)
            out.append((k, s, float(w.get("e") or s)))
    return out


def queries(title: str, who: str = "") -> list[str]:
    """What is searched, most specific first: the post's own title (its
    "[Highlight]" tag off), then who it is about and what kind of talk."""
    t = str(title or "")
    while _TAG.match(t):
        t = _TAG.sub("", t, count=1)
    t = " ".join(re.sub(r"\s+", " ", t).strip().split()[:14])
    qs = [t] if t else []
    kind = _KIND.search(str(title or ""))
    if who and kind:
        q = f"{who} {kind.group(0)}"
        if q.lower() != t.lower():
            qs.append(q)
    return qs


def locate(post: list[dict], cand: list[dict], *, run: int = RUN,
           share: float = SHARE) -> dict | None:
    """Where the post's moment is in a candidate's transcript, or None.
    `post` and `cand` are word lists ({w, s, e}). PROVEN means: `run`
    consecutive words of the post appear in the candidate in order, and
    at least `share` of the post's words are matched in order around
    where that run puts the post. Returns {start, end, run, share} on the
    candidate's clock."""
    p, c = _spoken(post), _spoken(cand)
    if len(p) < run or len(c) < run:
        return None
    pk = [w[0] for w in p]
    blocks = SequenceMatcher(None, pk, [w[0] for w in c],
                             autojunk=False).get_matching_blocks()
    anchor = max(blocks, key=lambda b: b.size)
    if anchor.size < run:
        return None
    # the run says how the two clocks line up: the whole post, on the
    # candidate's clock, with some slack for an edit that closed pauses
    off = c[anchor.b][1] - p[anchor.a][1]
    lo, hi = p[0][1] + off - SLACK_S, p[-1][2] + off + SLACK_S
    idx = [j for j, w in enumerate(c) if lo <= w[1] <= hi]
    if not idx:
        return None
    j0, j1 = idx[0], idx[-1] + 1
    near = [b for b in SequenceMatcher(None, pk, [w[0] for w in c[j0:j1]],
                                       autojunk=False).get_matching_blocks()
            if b.size]
    hit = sum(b.size for b in near)
    if not near or hit / len(p) < share:
        return None
    first, last = near[0], near[-1]
    return {"start": round(c[j0 + first.b][1], 2),
            "end": round(c[j0 + last.b + last.size - 1][2], 2),
            "run": anchor.size, "share": round(hit / len(p), 2)}


def window(moment: dict, dur: float, *, lead: float = LEAD_S,
           tail: float = TAIL_S, max_s: float = 0) -> tuple[float, float]:
    """(start, seconds) to cut from the candidate: the moment with a
    lead-in and a tail, inside the video, no longer than `max_s`."""
    a, b = float(moment["start"]), float(moment["end"])
    if max_s and (b - a) + lead + tail > max_s:
        spare = max(0.0, max_s - (b - a)) / 2
        lead, tail = min(lead, spare), min(tail, spare)
    start = max(0.0, a - lead)
    end = min(dur, b + tail) if dur > 0 else b + tail
    if max_s:
        end = min(end, start + max_s)
    return round(start, 2), round(max(0.0, end - start), 2)


def cut(video: Path, start: float, secs: float, out: Path) -> Path | None:
    """`secs` of `video` from `start`, picture AND sound, or None."""
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}",
                        "-i", str(video), "-t", f"{secs:.2f}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf",
                        "18", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        str(out)],
                       check=True, capture_output=True, timeout=300)
        return out if out.exists() and out.stat().st_size > 0 else None
    except Exception:  # noqa: BLE001
        return None


def candidates(title: str, who: str = "", *, avoid=(), n: int = CANDIDATES,
               max_s: int = MAX_S) -> list[dict]:
    """Up to `n` videos that could be the original: [{url, title,
    channel}]. Never the post's own address, never a title that says it
    is an edit."""
    from funnel import hot_clips
    skip = {str(a) for a in avoid if a}
    out: list[dict] = []
    for q in queries(title, who):
        try:
            got = hot_clips.youtube(q, days=DAYS, n=n * 2, max_s=max_s)
        except Exception:  # noqa: BLE001
            got = []
        for v in got:
            u = str(v.get("url") or "")
            if (not u or u in skip or EDITED.search(str(v.get("title") or ""))
                    or any(o["url"] == u for o in out)):
                continue
            out.append({"url": u, "title": str(v.get("title") or ""),
                        "channel": str(v.get("channel") or "")})
        if len(out) >= n:
            break
    return out[:n]


def find(title: str, who: str, post_words: list[dict], work: Path, *,
         transcribe, fit=None, avoid=(), max_s: float = 0,
         budget_s: float = BUDGET_S) -> dict | None:
    """The clean original of the post's moment as a file to cut, or None.

    `transcribe(path) -> words`; `fit(info) -> why it cannot be used, or
    ''` is the caller's own checks (it may replace `info["path"]`).
    Returns {path, title, original: {url, title, channel, start, end,
    run, share}}. One `[source]` line says how it ended. Never raises."""
    tag = str(title or "")[:60]
    tried: list[str] = []
    try:
        from funnel import find_footage
        if len(_spoken(post_words)) < RUN:
            print(f"[source] no clean original for {tag!r}: the post says "
                  f"fewer than {RUN} words, nothing to prove a match with",
                  flush=True)
            return None
        cands = candidates(title, who, avoid=avoid)
        work = Path(work)
        work.mkdir(parents=True, exist_ok=True)
        t0 = time.monotonic()

        def path_of(k: int) -> Path:
            stem = re.sub(r"\W+", "", cands[k]["url"])[-12:]
            return work / f"orig_{stem}.mp4"

        for k, v, video in find_footage._downloads(cands, path_of):
            if time.monotonic() - t0 > budget_s:
                tried.append("out of time")
                break
            name = v["title"][:40]
            if video is None:
                tried.append(f"{name!r} download failed")
                continue
            if find_footage.portrait(video):
                tried.append(f"{name!r} is a phone edit")
                continue
            bad = find_footage.picture_problem(video)
            if bad:
                tried.append(f"{name!r} {bad}")
                continue
            m = locate(post_words, transcribe(video))
            if not m:
                tried.append(f"{name!r} is not the same moment")
                continue
            start, secs = window(m, find_footage._seconds(video),
                                 max_s=max_s)
            clip = cut(video, start, secs,
                       video.with_name(video.stem + "_moment.mp4"))
            if clip is None:
                tried.append(f"{name!r} could not be cut")
                continue
            info = {"path": str(clip), "title": title,
                    "original": {"url": v["url"], "title": v["title"],
                                 "channel": v["channel"],
                                 "start": start,
                                 "end": round(start + secs, 2),
                                 "run": m["run"], "share": m["share"]}}
            why = fit(info) if fit else ""
            if why:
                tried.append(f"{name!r} {why}")
                continue
            print(f"[source] clean original for {tag!r}: {v['url']} "
                  f"({v['channel'] or 'YouTube'}) at {start:.1f}-"
                  f"{start + secs:.1f}s, {m['run']} words in a row, "
                  f"{m['share']:.0%} of the post's words", flush=True)
            return info
    except Exception as e:  # noqa: BLE001 — the refusal stands
        tried.append(f"{type(e).__name__}: {e}"[:120])
    print(f"[source] no clean original for {tag!r}: "
          + ("; ".join(tried) if tried else "the search found nothing"),
          flush=True)
    return None
