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
# A PICTURE MOVES, AND A CUT-IN THAT DOES NOT IS NOT CUT IN (2026-12-16:
# the gate held two renders before any judge saw them, "a frozen stretch
# ... ~2.2s frozen" under a still of Teddy Atlas's subject and "~4.4s
# frozen" under found footage that was one product shot held). The still
# is pushed in on, far enough that every frame differs, and the seconds
# of a found cut are measured the way the gate measures the render.
STILL_ZOOM = 0.22       # how far a still is pushed in over its seconds
FROZEN_DIFF = 1.5       # block-mean grey step under which two frames are one
FROZEN_MAX_S = 1.0      # the longest a cut-in may hold one frame
# A CUT-IN IS SHORT AND NEVER THE VIDEO (2026-12-15, ten days of holds:
# "Over half the runtime is unrelated college football footage", "about 8s
# of ... gameplay with nobody speaking"). Each ran up to MAX_MOMENT (10s),
# five to a cut, with no total.
OPEN_S = 2.0            # the first seconds are the clip's own, always
PAYOFF_S = 3.0          # and so are the last: the payoff is never covered
MAX_CUT_S = 5.0         # the most one cut-in of what they talk about runs
LOOSE_S = 3.5           # the most one loose b-roll runs
MAX_SHARE = 1 / 3       # all cut-ins together, as a share of the cut
CLEAR_S = 0.6           # kept clear either side of the reaction's zoom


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
                        **({"team": _text(r.get("team"), 60)}
                           if r.get("team") else {}),
                        **({"sport": _text(r.get("sport"), 40)}
                           if r.get("sport") else {}),
                        **({"one": True} if r.get("one") is True
                           and r.get("game") is not False else {}),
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


def plan(items, dur: float, offset: float = 0.0,
         clear: list[float] | None = None) -> list[dict]:
    """The cut-ins this cut can carry, on the cut's clock, each with the
    `secs` there is ROOM for (to the next cut-in, the payoff or a moment
    in `clear`; at most MAX_CUT_S, LOOSE_S for filler): how long it runs
    is the moment's own length, as the footage finder watched it, inside
    that. One said before the cut, in its first OPEN_S, or with no room
    left, is dropped. `clear` are seconds of the cut (the zoom on the
    reaction) no cut-in may cover. All of them together stay within
    MAX_SHARE of the cut (`budget`)."""
    from funnel.find_footage import MIN_MOMENT
    last = dur - PAYOFF_S
    stops = sorted(float(t) for t in clear or [])
    keep: list[dict] = []
    # what they talk about is placed first; filler only in the gaps left
    for r in sorted(parse(items),
                    key=lambda r: (bool(r.get("filler")), r["at"])):
        at = r["at"] - float(offset or 0.0)
        if at < OPEN_S or at + MIN_MOMENT > last or any(
                at - CLEAR_S <= t < at + MIN_MOMENT + CLEAR_S
                for t in stops):
            print(f"[cut-in] {r['who']!r} @{r['at']}: outside the cut, "
                  "in its opening or over its payoff — not cut in",
                  flush=True)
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
        nxt = keep[k + 1]["at"] - 0.3 if k + 1 < len(keep) else last
        nxt = min([nxt] + [t - CLEAR_S for t in stops if t >= r["at"]])
        cap = LOOSE_S if r.get("filler") else MAX_CUT_S
        out.append({**r, "secs": round(min(cap, nxt - r["at"]), 2)})
    return budget(out, dur)


def budget(cuts: list[dict], dur: float) -> list[dict]:
    """`cuts` held to MAX_SHARE of the cut together. Filler goes first
    (the latest first); then what they talk about is shortened evenly,
    never under a moment's length, so a list of five names keeps all
    five; only then is the last one dropped."""
    from funnel.find_footage import MIN_MOMENT
    room = max(0.0, float(dur) * MAX_SHARE)
    cuts = [dict(c) for c in cuts]

    def total():
        return sum(float(c["secs"]) for c in cuts)
    while total() > room and any(c.get("filler") for c in cuts):
        gone = [c for c in cuts if c.get("filler")][-1]
        cuts.remove(gone)
        print(f"[cut-in] b-roll of {gone['who']!r} @{gone['at']}: the "
              "cut-ins would run over a third of the cut — not cut in",
              flush=True)
    if cuts and total() > room:
        k = room / total()
        for c in cuts:
            c["secs"] = round(max(MIN_MOMENT, float(c["secs"]) * k), 2)
    while cuts and total() > room + 0.05:
        gone = cuts.pop()
        print(f"[cut-in] {gone['who']!r} @{gone['at']}: the cut-ins would "
              "run over a third of the cut — not cut in", flush=True)
    return cuts


#: What every cut-in's PICTURE must be, whatever it shows (the judge,
#: 2026-12: "blurry, letterboxed GTA gameplay", "the inserted clip's own
#: caption is cut off at both frame edges").
QUALITY = ("and the picture is the footage itself, sharp and filling its "
           "frame: NOT letterboxed inside black or blurred bars, NOT a "
           "video game, and with NO caption, subtitle or title words laid "
           "over it by an editor (a broadcast's own scoreboard is fine)")
CHECK_AT = (0.15, 0.5, 0.85)    # where in a cut-in its frames are checked


def must_show(it: dict, loose: str = "") -> str:
    """What the frames of this cut-in have to show, by name: the thing
    the author asked for, or, for loose b-roll of `loose`, that person or
    their team in their sport (`find_footage.play_look`)."""
    from funnel import find_footage
    if loose:
        look = find_footage.play_look(loose, it.get("team") or "",
                                      it.get("sport") or "")
        said = re.sub(r"\s+", " ", str(it.get("said") or "")).strip()
        if it.get("game") is False and said:
            # STANDING IN FOR A THING THAT IS NOT A PLAY (the judge,
            # 2026-12-16, of game footage under Bryce Young on his
            # sneakers: "a random game cutaway at 12s breaks the
            # moment"): it must also sit under the words it plays over.
            look += (f". It plays while the speaker says: \"{said[:220]}\" "
                     "-- and it must fit those words: NOT a play that has "
                     "nothing to do with what is being said")
        return look
    return f"{it['look']} (it is of: {it['who']})"


def verify(hit: dict, it: dict, work: Path, title: str = "",
           loose: str = "") -> bool:
    """THE CUT ITSELF is looked at before it is used: frames of the very
    seconds that will play, judged against `must_show` and QUALITY. The
    finder judges one frame of a reel and watches thumbnails around it;
    what it cut is what the viewer sees. Loose b-roll must hold on every
    frame; a thing they talk about on all but one. No frame, or no brain
    to look: False — an unchecked cut-in is not cut in."""
    from funnel import find_footage
    from shared import shot_relevance
    work = Path(work)
    try:
        work.mkdir(parents=True, exist_ok=True)
        secs = float(hit.get("secs") or it.get("secs") or 0)
        tag = re.sub(r"[^a-z0-9]+", "_", str(it["who"]).lower())[:24]
        frames = [(i, p) for i, f in enumerate(CHECK_AT)
                  if (p := find_footage._frame(
                      Path(hit["path"]), secs * f,
                      work / f"chk_{tag}_{int(float(it['at']) * 100)}_{i}"
                             ".png"))]
        if not frames:
            print(f"[cut-in] {it['who']!r}: its frames could not be read "
                  "— not cut in", flush=True)
            return False
        held = frozen_s(hit["path"], secs)
        if held > FROZEN_MAX_S:
            print(f"[cut-in] {it['who']!r}: the cut holds one frame for "
                  f"{held}s — not cut in", flush=True)
            return False
        line = f"{must_show(it, loose)} -- {QUALITY}"
        got = shot_relevance.judge_panels(
            [(i, p, line) for i, p in frames], title=title or it["who"])
    except Exception as e:  # noqa: BLE001
        print(f"[cut-in] {it['who']!r}: check failed ({type(e).__name__}) "
              "— not cut in", flush=True)
        return False
    if not got:
        print(f"[cut-in] {it['who']!r}: no brain to check the cut — not "
              "cut in", flush=True)
        return False
    no = [i for i, _p in frames if not (got.get(i) or {}).get("depicts")]
    if len(no) > (0 if loose else 1) or len(no) == len(frames):
        why = (got.get(no[0]) or {}).get("why") or "does not show it"
        print(f"[cut-in] {it['who']!r}: the cut does not hold up "
              f"({why[:110]}) — not cut in", flush=True)
        return False
    return True


def ready(items: list[dict], work: Path, title: str = "") -> list[dict]:
    """`plan` items that found footage, each with its `mp4`, as long as
    the moment the finder watched. What they talk about first; loose
    b-roll (any play of a named player, footage of who a thing is about,
    filler) second and only when the cut itself `verify`s as that person
    or their team in their sport; nothing unchecked, ever."""
    from funnel import find_footage
    out = []

    def avoid():
        return [{"url": o["url"], "from_s": o["from_s"]} for o in out]

    def play(it, who):
        return find_footage.any_play(
            who, team=it.get("team") or "", sport=it.get("sport") or "",
            secs=min(it["secs"], LOOSE_S), work=work, title=title,
            context=it.get("said") or "", avoid=avoid())

    for it in items:
        hit, loose = None, ""
        generic = bool(it.get("filler")) \
            or it["look"] == find_footage.PLAY_LOOK
        if not generic:
            hit = find_footage.find(it["who"], it["look"], secs=it["secs"],
                                    work=work, title=title,
                                    context=it.get("said") or "",
                                    avoid=avoid())
            if hit and not verify(hit, it, work, title):
                hit = None
        if not hit and it.get("one"):
            # ONE PLAY IS THAT PLAY OR NOTHING (the judge, 2026-12-16,
            # four renders of D.J. Moore explaining why he stayed down
            # short of the end zone, each with another game cut in: "the
            # cut never shows the play he is explaining", "an unrelated
            # Bears/Browns clip", "a watermarked college stock photo",
            # "years-old Panthers footage from an unrelated game"). The
            # interview alone was "clear and well framed".
            print(f"[cut-in] {it['who']!r} @{it['at']}: that one play "
                  "was not found, and another play is not it — not cut "
                  "in", flush=True)
            continue
        if not hit and it.get("game") is not False:
            # any play of theirs is enough — only for a PLAY: a show, a
            # stream or a fan they talk about is that thing or nothing,
            # never a jumper of the speaker (operator, 2026-12-04, of
            # Durant on Istanbul's commentators: "why are we showing him
            # playing basketball when he's not talking about basketball").
            # FILLER COMES HERE DIRECTLY (2026-12-15): its look is
            # PLAY_LOOK, and `find` with that searched "<who> highlights"
            # with no title rule and asked the judge only "is this a
            # game" — soccer under a Max Kellerman interview.
            hit, loose = play(it, it["who"]), it["who"]
            if hit and not verify(hit, it, work, title, loose=loose):
                hit = None
        if not hit and it.get("game") is False and not it.get("filler"):
            # not a play: its picture before anything looser
            hit, loose = still(it, work), ""
        if not hit and it.get("game") is False and it.get("about"):
            # STILL NOT JUST A FACE TALKING (operator, 2026-12-08: "we
            # need to be more prone to showing clips, even if it's more
            # B-roll than what they're actually talking about ... not
            # forced"): the thing could not be found, so footage of who it
            # is about stands in, rather than nothing
            hit, loose = play(it, it["about"]), it["about"]
            if hit and not verify(hit, it, work, title, loose=loose):
                hit = None
            if hit:
                print(f"[cut-in] {it['who']!r}: not found — b-roll of "
                      f"{it['about']!r} instead", flush=True)
        if not hit and not it.get("filler"):
            # NAMED AND NEVER SHOWN (operator, 2026-12-03, of Shaq naming
            # five centers: "he starts talking about other players and we
            # just don't show anything" — the footage for Ewing, Robinson
            # and Shaq himself never checked, and a judge asked for "a
            # photo or clip of each center"): their checked picture.
            hit, loose = still(it, work), ""
        print(f"[cut-in] {it['who']!r} @{it['at']}: "
              f"{('cut in' + (' (picture)' if hit.get('still') else '')) if hit else 'no checked footage or picture — not cut in'}",
              flush=True)
        if hit:
            from third_capture.shot_plan import fill_crop
            cap = LOOSE_S if loose else MAX_CUT_S
            out.append({**it, "mp4": hit["path"], "url": hit["url"],
                        "crop": fill_crop(Path(hit["path"])),
                        "from_s": hit.get("from_s"),
                        **({"loose": loose} if loose else {}),
                        "secs": min(it["secs"], cap,
                                    hit.get("secs") or it["secs"])})
    return out


#: A PICTURE IS OF THE THING AS IT IS NOW (the judge, 2026-12-16, of a
#: Library of Congress print laid under Bucky Irving on where he grew up:
#: "an archival stock photo of tenements that pretends to be his
#: neighborhood"). The finder's judge is asked for it in these words.
TODAY = ("as it looks today: a colour photograph of that very thing, NOT "
         "an old archival, black-and-white or historical picture, and NOT "
         "a generic stock picture standing in for it, NOT a picture with a "
         "watermark across it, and NOT of them at another level or on a "
         "team they no longer play for")


def push_in(secs: float, w: int, h: int) -> str:
    """Filter turning one `w` by `h` picture into `secs` of a steady
    push-in at its own shape: scaled up first so the zoom moves whole
    pixels every frame, never a sub-pixel glide the gate reads as a
    freeze."""
    n = max(2, int(round(float(secs) * 30)))
    return (f"scale={w * 2}:{h * 2},"
            f"zoompan=z='1+{STILL_ZOOM}*on/{n}':d=1:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"s={w}x{h}:fps=30,format=yuv420p")


def _size(pic, cap: int = 1280) -> tuple[int, int]:
    """The even width and height a picture is shown at (`cap` wide at
    most)."""
    import subprocess
    got = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0",
         str(pic)], capture_output=True, text=True, timeout=30).stdout
    w, h = (int(x) for x in got.strip().split(",")[:2])
    k = min(1.0, cap / float(w))
    return max(2, int(w * k) // 2 * 2), max(2, int(h * k) // 2 * 2)


def frozen_s(mp4, secs: float, from_s: float = 0.0) -> float:
    """The longest stretch, in seconds, over which `secs` of `mp4` hold
    ONE frame: the gate's own measure (24 frames a second, 192 wide,
    grey, the most any block of a 12 by 12 grid changed). 0.0 when it
    cannot be read: an unreadable cut fails its frame check anyway."""
    import subprocess
    try:
        import numpy as np
        w = 192
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, from_s):.2f}",
             "-t", f"{max(0.1, float(secs)):.2f}", "-i", str(mp4), "-vf",
             f"fps=24,scale={w}:108,format=gray", "-f", "rawvideo", "-"],
            capture_output=True, check=True, timeout=120).stdout
        f = np.frombuffer(raw, np.uint8)
        n = len(f) // (w * 108)
        if n < 3:
            return 0.0
        f = f[:n * w * 108].reshape(n, 108, w).astype(np.int16)
        d = np.abs(f[1:] - f[:-1])
        blocks = d[:, :108 // 9 * 9, :w // 16 * 16].reshape(
            n - 1, 12, 9, 12, 16).mean(axis=(2, 4)).max(axis=(1, 2))
        run = best = 0
        for same in blocks < FROZEN_DIFF:
            run = run + 1 if same else 0
            best = max(best, run)
        return round((best + 1) / 24.0, 2) if best else 0.0
    except Exception:  # noqa: BLE001
        return 0.0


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
        pic = find_image.find(it["who"], f"{it['who']} photo, {TODAY}",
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
             push_in(secs, *_size(pic["path"])), "-c:v", "libx264", "-preset", "veryfast",
             "-an", str(out)], check=True, timeout=120)
        if frozen_s(out, secs) > FROZEN_MAX_S:
            print(f"[cut-in] {it['who']!r}: its picture does not move "
                  "— not cut in", flush=True)
            return None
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
    is on screen ("" with none): "*not(between(t,a,b))" per cut. A cut-in
    measured as clear where the line sits (`line_room`) keeps the line."""
    return "".join(
        f"*not(between(t,{float(c['at']):.2f},"
        f"{float(c['at']) + float(c.get('secs') or 0):.2f}))"
        for c in cuts or [] if not c.get("line_clear"))


# OUR LINE STAYS WHEN THERE IS ROOM FOR IT (2026-12-15: the line was
# turned off on every cut-in after it was printed over scorebugs, and the
# judge now holds cuts for "Our on-screen line disappears for the whole
# B-roll"). Whether the band the line sits in is clear is MEASURED on the
# cut-in as it will be laid: a scorebug, a chyron or a burned-in caption is
# sharp and does not move, so its edges are in the same place in every
# frame; the blur a wide broadcast is laid on, and the game itself, are
# not.
EDGE = 28               # grey step (0-255) between neighbours that is an edge
GRAPHIC_MAX = 0.025     # share of the band that may be edges in every frame


def _lay(k: str, w: int, h: int) -> str:
    """Filter body laying a cut-in over the whole frame: the whole picture
    across it on a blur of itself. Ends in [`k`]."""
    return (f"split=2[{k}b][{k}f];"
            f"[{k}b]scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},gblur=sigma=24,eq=brightness=-0.03[{k}bd];"
            f"[{k}f]scale={w}:{h}:force_original_aspect_ratio=decrease"
            f"[{k}fs];"
            f"[{k}bd][{k}fs]overlay=(W-w)/2:(H-h)/2,format=yuv420p[{k}]")


def band_graphics(item: dict, y: int, band_h: int, w: int, h: int
                  ) -> float | None:
    """The share of the band (`band_h` tall from `y` on the `w`x`h`
    canvas) that holds an edge in the same place in EVERY sampled frame of
    this cut-in as laid; None when it could not be measured."""
    import subprocess
    try:
        import numpy as np
        from third_capture.shot_plan import crop_vf
        secs = float(item.get("secs") or 0)
        y0 = max(0, int(y) - 20)
        bh = min(h - y0, int(band_h) + 40)
        bh -= bh % 2
        sw, sh = w // 4, max(2, bh // 4)
        held = None
        for f in CHECK_AT:
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-ss", f"{secs * f:.2f}", "-i",
                 str(item["mp4"]), "-filter_complex",
                 f"[0:v]{crop_vf(item.get('crop'))}setsar=1,"
                 f"{_lay('m', w, h)};[m]crop={w}:{bh}:0:{y0},"
                 f"scale={sw}:{sh},format=gray[o]", "-map", "[o]",
                 "-frames:v", "1", "-f", "rawvideo", "-"],
                capture_output=True, timeout=90).stdout
            if len(raw) != sw * sh:
                return None
            g = np.frombuffer(raw, dtype=np.uint8).reshape(sh, sw)
            g = g.astype(np.int16)
            e = np.zeros((sh, sw), dtype=bool)
            e[:, 1:] |= np.abs(np.diff(g, axis=1)) > EDGE
            e[1:, :] |= np.abs(np.diff(g, axis=0)) > EDGE
            held = e if held is None else (held & e)
        return float(held.mean()) if held is not None else None
    except Exception:  # noqa: BLE001
        return None


def line_room(cuts: list[dict], y: int, band_h: int, w: int, h: int
              ) -> list[dict]:
    """`cuts`, each marked `line_clear` when the band our line sits in is
    measurably free of graphics while it plays. Unmeasured is not clear:
    the line steps off, as it did on every cut-in before."""
    out = []
    for c in cuts or []:
        share = band_graphics(c, y, band_h, w, h)
        ok = share is not None and share <= GRAPHIC_MAX
        print(f"[cut-in] {c.get('who')!r} @{c.get('at')}: our line "
              + ("stays (its band is clear)" if ok else
                 "steps off (" + ("unmeasured" if share is None else
                                  f"graphics in {share:.0%} of its band")
                 + ")"), flush=True)
        out.append({**c, "line_clear": ok})
    return out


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
            f"{_lay(k, w, h)};"
            f"[{cur}][{k}]overlay=0:0:eof_action=pass:"
            f"enable='between(t,{a:.2f},{b:.2f})'[{out}]")
