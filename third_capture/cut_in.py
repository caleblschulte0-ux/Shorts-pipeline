"""Cut to footage of WHAT is being talked about, while the voice goes on.

Operator, 2026-10-17: *"maybe that clip can spark a couple more clips
that turns this not into just us stealing moments from the internet, but
making something of our own"* — any clip, not only a sad one.

Operator, 2026-10-17: *"when Russ is talking about KD and it's like all
sad ... show highlights of the two together"*. The author names it
(`edit.broll`: who, what the footage must show, the second it is said);
`plan` puts it on the cut's clock, `ready` finds the footage through the
SHARED finder (`funnel/find_footage.py`, checked by the brain), and
`overlay` lays it over the whole frame for its seconds. The clip's own
sound carries on under it; the mood (grey, the song) colours it too,
because it goes in under the camera and the colour.
"""
from __future__ import annotations

import re
from pathlib import Path

MAX_CUTS = 5           # Shaq named five centers (2026-12-03); three were cut
GAP = 3.0               # seconds between two cut-ins
FILL_GAP = 6.0          # a filler b-roll keeps this clear of any cut-in
FILL_EVERY = 9.0        # a talking cut wants a cut-in about this often
STILL_S = 2.2           # a picture of who they name, when no footage checks


def _num(v, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _text(v, n: int) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def parse(raw, clip_dur: float = 0.0) -> list[dict]:
    """The author's `broll` list, validated (the renderer re-plans it)."""
    out = []
    for r in (raw or [])[:MAX_CUTS + 2] if isinstance(raw, list) else []:
        if not isinstance(r, dict):
            continue
        who, at = _text(r.get("who"), 80), _num(r.get("at"), -1.0)
        if who and at >= 0:
            out.append({"who": who, "look": _text(r.get("look"), 90) or who,
                        "at": round(min(at, clip_dur) if clip_dur else at,
                                    2),
                        **({"said": _text(r.get("said"), 60)}
                           if r.get("said") else {}),
                        **({"game": False} if r.get("game") is False
                           else {}),
                        **({"about": _text(r.get("about"), 80)}
                           if r.get("about") else {}),
                        **({"filler": True} if r.get("filler") else {})})
    return out


SNAP_S = 5.0            # how far from the author's second a mention counts
LEAD_S = 0.2            # the footage lands just as the word is said


def _tok(s: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9']+", str(s or "").lower())
            if len(t) >= 3]


def snap(items: list[dict], words: list[dict],
         offset: float = 0.0) -> list[dict]:
    """Each cut-in ON THE WORD that names it, or dropped (operator,
    2026-10-28: "if we're going to play a clip in the middle of a video
    that it times up right"). The author's "at" is a guess from the
    transcript; this puts it on the start of the closest word, within
    SNAP_S, that is in what the author says was `said` (else in the
    name of `who`). A cut-in with no such word near it is about nothing
    the person is saying then, and is not cut in. No transcript: as the
    author gave it. `words` are on the cut's clock, which starts at
    `offset` of the source the author's seconds are on."""
    if not words:
        return list(items or [])
    out = []
    for it in items or []:
        want = set(_tok(it.get("said"))) or set(_tok(it.get("who")))
        off = float(offset or 0.0)
        near = [w for w in words
                if abs(float(w.get("s", 0)) + off - float(it["at"])) <= SNAP_S
                and set(_tok(w.get("w"))) & want]
        if not near:
            print(f"[cut-in] {it.get('who')!r} @{it['at']}: nothing said "
                  "near it names it — not cut in", flush=True)
            continue
        w = min(near, key=lambda w: abs(float(w["s"]) + off
                                        - float(it["at"])))
        out.append({**it, "at": round(max(0.0, float(w["s"]) + off
                                          - LEAD_S), 2)})
    return out


def _norm_who(who) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(who or "").lower())


def plan(items, dur: float, offset: float = 0.0) -> list[dict]:
    """The cut-ins this cut can carry, on the cut's clock, each with the
    `secs` there is ROOM for (to the next cut-in or the end of the cut,
    at most MAX_MOMENT): how long it runs is the moment's own length, as
    the footage finder watched it, never a fixed time. One said before
    the cut, in its first second, or with no room left, is dropped."""
    from funnel.find_footage import MAX_MOMENT, MIN_MOMENT
    keep: list[dict] = []
    # what they talk about is placed first; filler only in the gaps left
    for r in sorted(parse(items),
                    key=lambda r: (bool(r.get("filler")), r["at"])):
        at = r["at"] - float(offset or 0.0)
        if at < 1.0 or at + MIN_MOMENT > dur - 0.8:
            print(f"[cut-in] {r['who']!r} @{r['at']}: outside the cut "
                  "— not cut in", flush=True)
            continue
        if not r.get("filler") and any(
                _norm_who(k["who"]) == _norm_who(r["who"])
                and not k.get("filler") for k in keep):
            # ONE CUT-IN A PERSON (2026-12-03: Wilt was cut in twice, four
            # seconds apart, the same play from two re-uploads)
            print(f"[cut-in] {r['who']!r} @{r['at']}: already cut in — "
                  "not again", flush=True)
            continue
        if any(abs(at - k["at"]) < GAP for k in keep) or (
                r.get("filler") and any(abs(at - k["at"]) < FILL_GAP
                                        for k in keep)):
            print(f"[cut-in] {r['who']!r} @{r['at']}: too close to the "
                  "last — not cut in", flush=True)
            continue
        keep.append({**r, "at": round(at, 2)})
        if len(keep) >= MAX_CUTS:
            break
    keep.sort(key=lambda r: r["at"])
    out = []
    for k, r in enumerate(keep):
        nxt = keep[k + 1]["at"] - 0.3 if k + 1 < len(keep) else dur - 0.8
        out.append({**r, "secs": round(min(MAX_MOMENT, nxt - r["at"]), 2)})
    return out


def ready(items: list[dict], work: Path, title: str = "") -> list[dict]:
    """`plan` items that found footage, each with its `mp4`, as long as
    the moment the finder watched."""
    from funnel import find_footage
    out = []
    for it in items:
        hit = find_footage.find(it["who"], it["look"], secs=it["secs"],
                                work=work, title=title,
                                context=it.get("said") or "",
                                avoid=[{"url": o["url"], "from_s": o["from_s"]}
                                       for o in out])
        if not hit and it["look"] != find_footage.PLAY_LOOK \
                and it.get("game") is not False:
            # any play of theirs is enough (find_footage.PLAY_LOOK) —
            # only for a PLAY: a show, a stream or a fan they talk about
            # is that thing or nothing, never a jumper of the speaker
            # (operator, 2026-12-04, of Durant on Istanbul's commentators:
            # "why are we showing him playing basketball when he's not
            # talking about basketball")
            hit = find_footage.any_play(
                it["who"], secs=it["secs"], work=work, title=title,
                context=it.get("said") or "",
                avoid=[{"url": o["url"], "from_s": o["from_s"]}
                       for o in out])
        if not hit and it.get("game") is False and not it.get("filler"):
            # not a play: its picture before anything looser
            hit = still(it, work)
        if not hit and it.get("game") is False and it.get("about"):
            # STILL NOT JUST A FACE TALKING (operator, 2026-12-08: "we
            # need to be more prone to showing clips, even if it's more
            # B-roll than what they're actually talking about ... not
            # forced"): the thing could not be found, so footage of who it
            # is about stands in, rather than nothing
            hit = find_footage.any_play(
                it["about"], secs=it["secs"], work=work, title=title,
                context=it.get("said") or "",
                avoid=[{"url": o["url"], "from_s": o["from_s"]}
                       for o in out])
            if hit:
                print(f"[cut-in] {it['who']!r}: not found — b-roll of "
                      f"{it['about']!r} instead", flush=True)
        if not hit and not it.get("filler"):
            # NAMED AND NEVER SHOWN (operator, 2026-12-03, of Shaq naming
            # five centers: "he starts talking about other players and we
            # just don't show anything" — the footage for Ewing, Robinson
            # and Shaq himself never checked, and a judge asked for "a
            # photo or clip of each center"): their checked picture.
            hit = still(it, work)
        print(f"[cut-in] {it['who']!r} @{it['at']}: "
              f"{('cut in' + (' (picture)' if hit.get('still') else '')) if hit else 'no checked footage or picture — not cut in'}",
              flush=True)
        if hit:
            from third_capture.shot_plan import fill_crop
            out.append({**it, "mp4": hit["path"], "url": hit["url"],
                        "crop": fill_crop(Path(hit["path"])),
                        "from_s": hit.get("from_s"),
                        "secs": min(it["secs"], hit.get("secs") or it["secs"])})
    return out


def still(it: dict, work: Path) -> dict | None:
    """A checked picture of `who` (the shared finder,
    `funnel/find_image.py`), as a STILL_S clip the overlay lays like
    footage. None when no picture checks: a wrong face is worse than
    none."""
    import subprocess
    from funnel import find_image
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    try:
        pic = find_image.find(it["who"], f"{it['who']} photo",
                              work=work, about=it["who"])
    except Exception as e:  # noqa: BLE001
        print(f"[cut-in] {it['who']!r}: picture search failed ({e})",
              flush=True)
        return None
    if not pic or not pic.get("path"):
        return None
    secs = round(min(STILL_S, float(it.get("secs") or STILL_S)), 2)
    tag = re.sub(r"[^a-z0-9]+", "_", it["who"].lower())[:30] or "x"
    out = work / f"still_{tag}_{int(float(it['at']) * 100)}.mp4"
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate",
             "30", "-t", f"{secs:.2f}", "-i", str(pic["path"]), "-vf",
             "scale='min(1280,iw)':-2,pad=ceil(iw/2)*2:ceil(ih/2)*2,"
             "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
             "-an", str(out)], check=True, timeout=120)
    except Exception as e:  # noqa: BLE001
        print(f"[cut-in] {it['who']!r}: picture would not render ({e})",
              flush=True)
        return None
    return {"path": str(out), "url": pic.get("url") or "", "from_s": 0.0,
            "secs": secs, "still": True}


def clear_of(words: list[dict], cuts: list[dict]) -> list[dict]:
    """The spoken words that do not fall inside a cut-in: footage cut in
    carries its own scorebug and chyron, and our captions printed over it
    were held by the judge (2026-12-04). Words and cuts share the cut's
    clock."""
    spans = [(float(c["at"]), float(c["at"]) + float(c.get("secs") or 0))
             for c in cuts or []]

    def inside(w):
        s = float(w.get("s") or 0)
        e = float(w.get("e") or s)
        return any(s < b and e > a for a, b in spans)
    return [w for w in words or [] if not inside(w)]


def off_expr(cuts: list[dict]) -> str:
    """An ffmpeg `enable` suffix that turns our line off while a cut-in
    is on screen ("" with none): "*not(between(t,a,b))" per cut."""
    return "".join(
        f"*not(between(t,{float(c['at']):.2f},"
        f"{float(c['at']) + float(c.get('secs') or 0):.2f}))"
        for c in cuts or [])


def overlay(cur: str, n: int, item: dict, w: int, h: int, out: str) -> str:
    """Filter fragment laying input `n` (the footage) over the whole of
    `[cur]` for the item's seconds, cut in hard. Laid out like the clip
    itself: the whole picture across the frame on a blur of itself, so
    two people side by side both stay in it."""
    from third_capture.shot_plan import crop_vf
    a, b = item["at"], item["at"] + item["secs"]
    k = f"ci{out}"
    return (f"[{n}:v]{crop_vf(item.get('crop'))}"
            f"setpts=PTS-STARTPTS+{a:.2f}/TB,setsar=1,"
            f"split=2[{k}b][{k}f];"
            f"[{k}b]scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},gblur=sigma=24,eq=brightness=-0.03[{k}bd];"
            f"[{k}f]scale={w}:{h}:force_original_aspect_ratio=decrease"
            f"[{k}fs];"
            f"[{k}bd][{k}fs]overlay=(W-w)/2:(H-h)/2,format=yuv420p[{k}];"
            f"[{cur}][{k}]overlay=0:0:eof_action=pass:"
            f"enable='between(t,{a:.2f},{b:.2f})'[{out}]")
