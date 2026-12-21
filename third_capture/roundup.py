"""THE ROUNDUP: one thing that happened, seen from several streams.

Operator, 2026-12-14: *"We need to change from a clip channel to an edit
channel"*; of a single clip tightened and punched up, 2026-12-16: *"How
is that different"*. It was not: one clip with zooms and captions is
still someone else's clip, and YouTube's 2026-10-01 change holds back
channels that re-upload clips "without significant changes".

A roundup is a video nobody else has. Streamers who are together (a
trip, an event, a lobby) or who all watch the same thing each get
clipped on their OWN channel, and nobody puts those clips side by side.
This module does:

  * `find`    a brain reads the week's clips (streamer, title, when) and
              proposes EVENTS; code keeps one only when it has clips
              from enough different streamers inside one window of time.
  * `author_plan`  a brain reads what each clip SAYS and picks the few
              seconds of each that are the moment, their order (the
              biggest last) and the one line; `problems` checks it.
  * `render`  each part full frame, a tag saying whose stream it is and
              where we are ("2/4"), a whoosh on every cut, the one line
              for the whole video. No narrator, no speed change, no
              music over the voices.

It never raises and never falls back to a stock plan: no brain, or no
event that holds, is no roundup.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from third_capture import caption_line, hard_edit

W, H, FPS = hard_edit.W, hard_edit.H, hard_edit.FPS
REPO = Path(__file__).resolve().parent.parent
SFX = REPO / "assets" / "sfx"
ANTON = REPO / "assets" / "fonts" / "Anton-Regular.ttf"

MIN_STREAMERS = 3               # fewer is a clip and a reply, not a roundup
MIN_PARTS, MAX_PARTS = 3, 6
PART_MIN_S, PART_MAX_S = 2.5, 12.0
MIN_S, MAX_S = 14.0, 55.0
CATALOGUE_MAX = 260             # clips the finder reads
WINDOW_H = 72.0                 # one event: its clips are made within this
LINE_MAX = 70
TAG_Y = 150
TAG_SIZE = 84
WORDS_Y = 1180
LINE_Y = caption_line.LINE_Y


def _run(cmd, timeout=900):
    subprocess.run(cmd, check=True, timeout=timeout,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def _shown(streamer: str) -> str:
    from third_capture import names
    return names.display(streamer) or str(streamer)


# ---- which clips are one event -------------------------------------------
FIND_SYSTEM = """You find ROUNDUPS for a streamer edit channel. You get \
this week's clips, one per line: index, streamer, when it was clipped \
(hours ago), views, the category it was streamed under in brackets when \
known, title, and after a bar what the clip was seen to show and say \
when somebody has watched it (trust that over the title). A roundup is ONE thing that happened, seen \
from several streamers' channels: streamers on the same trip or at the \
same event or in the same lobby whose clips show the same moment or the \
same day going the same way for each of them; or several streamers each \
reacting to the same thing. Titles are written by viewers and are often \
junk ("a", "LMAO"): go by names that appear in each other's titles, by \
clips made within minutes of each other, by the same words, and by the \
category: streamers out in the world together are under an IRL or travel \
category in the same hours, and a clip under a game's category in those \
hours is that streamer at a desk, not on the trip.

Return JSON: {"events": [{"what": "<what happened, one plain sentence>", \
"clips": [<index>, ...]}]} with at most 5 events, best first, \
each a DIFFERENT thing that happened (never two events about one game's \
release or one trip). An event \
needs clips from at least 3 different streamers. Do not pad one with \
clips that are not about it. Never propose an event about a death, an \
injury that is not plainly a harmless fall, an illness or an accusation. \
No event that holds: {"events": []}."""


def catalogue(pool: list[dict], now: float) -> str:
    """One line per clip, the way the finder reads it. Pure."""
    rows = []
    for i, c in enumerate(pool):
        hrs = max(0.0, (now - float(c.get("created") or now)) / 3600.0)
        game = str(c.get("game") or "").strip()
        seen = str(c.get("evidence") or "").strip()
        rows.append(f"{i} {_shown(c.get('streamer', '?'))} {hrs:.0f}h "
                    f"{int(c.get('views') or 0)}v "
                    + (f"[{game[:30]}] " if game else "")
                    + str(c.get('title') or '')[:90]
                    + (f" | {seen[:160]}" if seen else ""))
    return "\n".join(rows)


def event_problems(clips: list[dict]) -> list[str]:
    """Why these clips are not one event seen from several streams."""
    out = []
    who = {str(c.get("streamer") or "").lower() for c in clips} - {""}
    if len(who) < MIN_STREAMERS:
        out.append(f"clips from {len(who)} streamer(s), not {MIN_STREAMERS}")
    if len(clips) < MIN_PARTS:
        out.append(f"{len(clips)} clip(s), not {MIN_PARTS}")
    when = [float(c["created"]) for c in clips if c.get("created")]
    if when and (max(when) - min(when)) / 3600.0 > WINDOW_H:
        out.append(f"clips made more than {WINDOW_H:.0f}h apart")
    return out


def densest(clips: list[dict]) -> list[dict]:
    """The most of these clips that were made inside one `WINDOW_H`:
    an event the finder padded with a clip from another day keeps its
    day and loses the stray. Dry run 50724109179 refused its second
    event whole for one clip made days later. Pure."""
    timed = sorted((c for c in clips if c.get("created")),
                   key=lambda c: float(c["created"]))
    if not timed:
        return list(clips)
    best, j = [], 0
    for i, c in enumerate(timed):
        while float(c["created"]) - float(timed[j]["created"]) \
                > WINDOW_H * 3600:
            j += 1
        if i - j + 1 > len(best):
            best = timed[j:i + 1]
    keep = {id(c) for c in best}
    return [c for c in clips if id(c) in keep or not c.get("created")]


EVENTS = 5                      # events the finder may propose
SAMPLES = 2                     # roundups one dry run makes, of different events
DEEP_TOP = 40                   # clips a streamer, where an event is widened
CANDIDATES = 24                 # clips of one event that are fetched
GUESTS = 6                      # of them, from streamers the finder did not name
COMMON = {"just chatting", "irl", ""}   # a category that says nothing
WIDEN_H = 2.0


def widen(clips: list[dict], pool: list[dict],
          said: str = "") -> list[dict]:
    """The event's clips plus what was clipped in the same hours, up to
    CANDIDATES: first the SAME streamers' clips, a turn each (most
    watched first), then up to GUESTS clips of other streamers under the
    event's own category when that category is not one everybody is in
    (`COMMON`), or whom the event's sentence or its clips' titles name
    (`said` is that sentence). Titles are junk ("a", "LMAO"), so the finder misses most
    of an event's clips and names some that are not it; the viewer sorts
    them out on the pictures (`screen`). Dry runs 50644249889 and
    50654647069 each lost a ski trip that was in the pool to four
    proposed clips that were not it; 50743925572 filled its fourteen
    with one streamer's most watched talk while the falls the hand-made
    sample used sat unread on two other channels. Pure."""
    when = [float(c["created"]) for c in clips if c.get("created")]
    who = {str(c.get("streamer") or "").lower() for c in clips} - {""}
    if not when or not who:
        return list(clips)
    lo, hi = min(when) - WIDEN_H * 3600, max(when) + WIDEN_H * 3600
    have = {c.get("url") for c in clips}
    near = sorted((c for c in pool
                   if c.get("url") not in have and c.get("created")
                   and lo <= float(c["created"]) <= hi),
                  key=lambda c: -int(c.get("views") or 0))
    seats: dict[str, list] = {}
    for c in near:
        name = str(c.get("streamer") or "").lower()
        if name in who:
            seats.setdefault(name, []).append(c)
    more = []
    while any(seats.values()):
        for name in sorted(seats):
            if seats[name]:
                more.append(seats[name].pop(0))
    games = [str(c.get("game") or "").strip().lower() for c in clips]
    games = [g for g in games if g]
    game = max(set(games), key=games.count) if games else ""
    text = " ".join([said] + [str(c.get("title") or "")
                              for c in clips]).lower()

    def named(c) -> bool:
        raw = str(c.get("streamer") or "").lower()
        return any(len(n) >= 4 and n in text
                   for n in (raw, _shown(raw).lower()))

    guests = [c for c in near
              if str(c.get("streamer") or "").lower() not in who
              and (named(c) or (game and game not in COMMON and str(
                  c.get("game") or "").strip().lower() == game))][:GUESTS]
    room = max(0, CANDIDATES - len(clips))
    own = more[:max(0, room - len(guests))]
    out = list(clips) + own + guests[:room - len(own)]
    return out if not event_problems(out) else list(clips)


def find(pool: list[dict], now: float,
         deep: list[dict] | None = None) -> list[dict]:
    """[{"what", "clips": [clip, ...]}] the brain proposed and the code
    kept, best first. [] with no brain or nothing that holds. `deep` is
    a longer list of the same streamers' clips (`DEEP_TOP` each) that an
    event is widened from: the finder reads each streamer's few most
    watched, and an event's best seconds are seldom among them."""
    from third_capture import author
    if len(pool) < MIN_PARTS:
        return []
    user = "Clips:\n" + catalogue(pool, now)
    ans = author._call_claude(user, FIND_SYSTEM) \
        or author._call_text_fallback(user, FIND_SYSTEM, tag="roundup")
    out = []
    for ev in (ans or {}).get("events") or [] if isinstance(ans, dict) else []:
        try:
            idx = sorted({int(i) for i in ev.get("clips") or []
                          if 0 <= int(i) < len(pool)})
        except (TypeError, ValueError):
            continue
        clips = widen(densest([pool[i] for i in idx])[:MAX_PARTS + 2],
                      deep or pool, str(ev.get("what") or ""))
        why = event_problems(clips)
        what = str(ev.get("what") or "").strip()
        if why or not what:
            print(f"[roundup] event refused ({what[:50]!r}): "
                  + "; ".join(why or ["no sentence"]), flush=True)
            continue
        out.append({"what": what, "clips": clips})
    return out[:EVENTS]


# ---- the plan --------------------------------------------------------------
PLAN_SYSTEM = """You are the editor of a streamer EDIT channel cutting a \
ROUNDUP: one thing that happened, seen from several streamers' clips. \
You get what happened and, for each clip, the streamer and every word \
said with its time. Pick from each clip you use the few seconds that ARE \
the moment (the fall, the scream, the reaction), starting just before it \
and ending when the reaction is over, never mid-word. You cannot see the \
picture: somebody who can has given the second each clip's moment is SEEN \
at (to within a few seconds), and a part must hold it. A clip's loudest \
seconds are given too: a shout, a crash or a burst of laughing close to \
the seen second is the moment itself. People standing around \
talking are not a moment, and the line has to be true of every part. Order them so the \
video builds: the best part LAST. Leave a clip out when it has no moment \
or shows the same seconds as another clip from a worse seat.

Return JSON: {"parts": [{"clip": <clip number>, "start": <seconds>, \
"end": <seconds>}, ...], "line": "<the one line on screen the whole \
video>"}. 3 to 6 parts from at least 3 different streamers, each 3 to 10 \
seconds, 15 to 50 seconds in all. The line is one sentence-case sentence \
under 70 characters that says what happened to ALL of them, the way a \
fan would post it, with one emoji at the end; it names no one who is not \
in the clips and gives no ending away."""


def problems(answer: dict, clips: list[dict]) -> list[str]:
    """Why a brain's roundup plan cannot be cut. Empty means it can."""
    if not isinstance(answer, dict):
        return ["not an object"]
    out, parts = [], answer.get("parts") or []
    if not MIN_PARTS <= len(parts) <= MAX_PARTS:
        out.append(f"{len(parts)} parts (it must be {MIN_PARTS}-{MAX_PARTS})")
    total, who, used = 0.0, set(), []
    for p in parts:
        try:
            i, a, b = int(p["clip"]), float(p["start"]), float(p["end"])
        except (KeyError, TypeError, ValueError):
            out.append("a part needs clip, start and end")
            break
        if not 0 <= i < len(clips):
            out.append("a part names a clip that is not there")
            break
        dur = float(clips[i].get("dur") or 0)
        if a < 0 or b <= a or (dur and b > dur + 0.05):
            out.append(f"part of clip {i} runs outside the clip")
            break
        if not PART_MIN_S <= b - a <= PART_MAX_S:
            out.append(f"a part runs {b - a:.1f}s (it must be "
                       f"{PART_MIN_S:.1f}-{PART_MAX_S:.0f}s)")
            break
        at = clips[i].get("seen")
        if not holds(a, b, clips[i]):
            out.append(f"the part of clip {i} ({a:.0f}-{b:.0f}s) misses "
                       f"its moment, seen at {float(at):.0f}s")
            break
        if any(j == i and a < y and x < b for j, x, y in used):
            out.append("the same seconds of a clip are used twice")
            break
        used.append((i, a, b))
        total += b - a
        who.add(str(clips[i].get("streamer") or "").lower())
    else:
        if len(who) < MIN_STREAMERS:
            out.append(f"parts from {len(who)} streamer(s), "
                       f"not {MIN_STREAMERS}")
        if parts and not MIN_S <= total <= MAX_S:
            out.append(f"the roundup would run {total:.1f}s "
                       f"(it must be {MIN_S:.0f}-{MAX_S:.0f}s)")
    line = str(answer.get("line") or "").strip()
    if not line or len(line) > LINE_MAX:
        out.append(f"the line is missing or over {LINE_MAX} characters")
    return out


LEAD = 0.6                      # of a moved part comes before its moment


def holds(a: float, b: float, clip: dict) -> bool:
    """A part from a to b shows the clip's seen moment. Pure."""
    at = clip.get("seen")
    return at is None or (a <= at + around(clip)
                          and b >= at - around(clip) + 1.0)


def onto_moment(answer: dict, clips: list[dict]) -> dict:
    """The answer with every part that misses its clip's seen moment
    moved onto it: the same length, the moment `LEAD` of the way in,
    inside the clip. The planner cannot see; where it happens is the
    viewer's word, so a miss is moved, not sent back. Pure."""
    if not isinstance(answer, dict) or not isinstance(
            answer.get("parts"), list):
        return answer
    parts = []
    for p in answer["parts"]:
        try:
            i, a, b = int(p["clip"]), float(p["start"]), float(p["end"])
            c = clips[i] if 0 <= i < len(clips) else None
        except (KeyError, TypeError, ValueError):
            c = None
        if c is not None and b > a and not holds(a, b, c):
            n, dur = b - a, float(c.get("dur") or 0)
            a = max(0.0, float(c["seen"]) - LEAD * n)
            if dur:
                a = max(0.0, min(a, dur - n))
            print(f"[roundup] part of clip {i} moved onto its moment: "
                  f"{a:.1f}-{a + n:.1f}s", flush=True)
            p = dict(p, start=round(a, 2), end=round(a + n, 2))
        parts.append(p)
    return dict(answer, parts=parts)


def to_plan(answer: dict, clips: list[dict]) -> dict:
    """A checked answer as the plan `render` draws."""
    parts = []
    for p in answer["parts"]:
        c = clips[int(p["clip"])]
        a, b = float(p["start"]), float(p["end"])
        parts.append({"src": str(c["path"]), "start": round(a, 2),
                      "end": round(b, 2), "streamer": c.get("streamer"),
                      "url": c.get("url"),
                      "words": [w for w in c.get("words") or []
                                if w["s"] >= a - 0.05 and w["e"] <= b + 0.05]})
    return {"parts": parts, "line": str(answer["line"]).strip()}


def author_plan(what: str, clips: list[dict], tries: int = 2) -> dict | None:
    """The brain's cut of this event, checked, its problems fed back
    once. None with no brain or no plan that holds."""
    from third_capture import author
    blocks = []
    for i, c in enumerate(clips):
        said = " ".join(f"[{w['s']:.1f}]{w['w']}" if k % 5 == 0 else w["w"]
                        for k, w in enumerate(c.get("words") or []))
        blocks.append(f"CLIP {i}: {_shown(c.get('streamer', '?'))}, "
                      f"{float(c.get('dur') or 0):.0f}s, titled "
                      f"{str(c.get('title') or '')[:80]!r}"
                      + (f", THE MOMENT IS SEEN AT ABOUT {c['seen']:.0f}s"
                         if c.get("seen") is not None else "")
                      + (", loudest at " + ", ".join(
                          f"{t:.0f}s" for t in c["loud"])
                         if c.get("loud") else "")
                      + f"\n{said or '(no words)'}")
    user = f"What happened: {what}\n\n" + "\n\n".join(blocks)
    said = ""
    for _ in range(max(1, tries)):
        ans = author._call_claude(user + said, PLAN_SYSTEM) \
            or author._call_text_fallback(user + said, PLAN_SYSTEM,
                                          tag="roundup")
        if not ans:
            print("[roundup] no brain answered", flush=True)
            return None
        ans = onto_moment(ans, clips)
        why = problems(ans, clips)
        if not why:
            return to_plan(ans, clips)
        print("[roundup] plan refused: " + "; ".join(why), flush=True)
        said = ("\n\nYOUR LAST PLAN COULD NOT BE CUT: " + "; ".join(why)
                + ". Fix exactly that.")
    return None


# ---- the picture -----------------------------------------------------------
def window(an: dict | None, sw: int = 0, sh: int = 0) -> list[int]:
    """[x, y, w, h]: the tallest 9:16 window of the source, over the
    face that talks when there is one, else over where the picture
    MOVES (an IRL wide shot keeps its subject, not its middle)."""
    full = hard_edit.full(an) if an else None
    sw = int((an or {}).get("sw") or sw)
    sh = int((an or {}).get("sh") or sh)
    if full is None:
        w = int(min(sw, sh * W / H)) // 2 * 2
        return [max(0, (sw - w) // 2), 0, w, sh // 2 * 2]
    x, y, w, h = full["full"]
    faces = [s for s in an.get("subjects") or []
             if getattr(s, "presence", 0) >= hard_edit.PRESENT]
    energy = list(an.get("col_energy") or [])
    if not faces and len(energy) == sw and sw > w:
        # the window with the most motion in it; the outer tenth of the
        # frame is where chat boxes and overlays scroll
        lo, hi = int(sw * 0.10), int(sw * 0.90)
        pre = [0.0]
        for i, v in enumerate(energy):
            pre.append(pre[-1] + (float(v) if lo <= i < hi else 0.0))
        best = max(range(0, sw - w + 1, 4),
                   key=lambda a: (pre[a + w] - pre[a], -abs(a + w / 2 - sw / 2)))
        x = best
    return [int(x), int(y), int(w), int(h)]


def picture(crop, w: int = W, h: int = H) -> str:
    """The filter chain that draws a part's picture w x h from its
    source. `crop` is [x, y, w, h] (one full-frame window) or
    {"top": [...], "bottom": [...], "top_h": n}: what a facecam stream
    shows above, the faces below (`hard_edit.crops`). Dry run
    50763089018 cut three Valorant streamers as one tall window each:
    a scoreboard with half a face under it. Pure."""
    if isinstance(crop, dict):
        tx, ty, tw, th = crop["top"]
        bx, by, bw, bh = crop["bottom"]
        top = int(round(int(crop.get("top_h") or hard_edit.TOP_H)
                        * h / H)) // 2 * 2
        return (f"split[pa][pb];[pa]crop={tw}:{th}:{tx}:{ty},"
                f"scale={w}:{top},setsar=1[pt];"
                f"[pb]crop={bw}:{bh}:{bx}:{by},scale={w}:{h - top},"
                f"setsar=1[pu];[pt][pu]vstack,setsar=1")
    x, y, cw, ch = crop
    return f"crop={cw}:{ch}:{x}:{y},scale={w}:{h},setsar=1"


def words_y(crop) -> int:
    """Where a part's word captions go: on the seam of a stack. Pure."""
    if isinstance(crop, dict):
        return int(crop.get("top_h") or hard_edit.TOP_H)
    return WORDS_Y


def line_y(parts: list[dict]) -> int:
    """Where the one line goes: under the faces when any part is a
    stack (its faces sit where the bottom third's line would), else
    the bottom third. Pure."""
    if any(isinstance(p.get("crop"), dict) for p in parts):
        return hard_edit.LINE_Y
    return LINE_Y


def frame(an: dict | None, src: Path | None = None):
    """A source's picture from its analysis: the facecam stack when it
    is a face beside something worth seeing, else one window."""
    try:
        cr = hard_edit.crops(an)
    except Exception:  # noqa: BLE001
        cr = None
    if cr is None:
        return window(an)
    if src is not None:
        try:
            from third_capture import shot_plan
            cam = max(an["subjects"], key=lambda f: -abs(
                f.cx - cr["lead"][0]) - abs(f.cy - cr["lead"][1]))
            cr = hard_edit.to_the_cam(cr, shot_plan.cam_rect(
                Path(src), cam, an["sw"], an["sh"],
                float(an.get("dur") or 0)))
        except Exception:  # noqa: BLE001
            pass
    return {"top": list(cr["top"]), "bottom": list(cr["bottom"]),
            "top_h": int(cr.get("top_h") or hard_edit.TOP_H)}


def _tag(text: str, out: Path) -> Path:
    """The tag in the top-left corner: whose stream, and where we are."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(str(ANTON), TAG_SIZE)
    box = font.getbbox(text, stroke_width=6)
    img = Image.new("RGBA", (box[2] - box[0] + 24, box[3] - box[1] + 24),
                    (0, 0, 0, 0))
    ImageDraw.Draw(img).text((12 - box[0], 12 - box[1]), text, font=font,
                             fill=(255, 255, 255, 255), stroke_width=6,
                             stroke_fill=(0, 0, 0, 255))
    img.save(out)
    return out


def render(plan: dict, out: Path, work: Path) -> dict:
    """Draw the plan. Each part: {"src", "start", "end", "streamer",
    "crop": [x, y, w, h], "words", "own_captions"}."""
    work.mkdir(parents=True, exist_ok=True)
    parts, n = plan["parts"], len(plan["parts"])
    segs, total = [], 0.0
    for i, p in enumerate(parts):
        a, b = float(p["start"]), float(p["end"])
        tag = _tag(f"{i + 1}/{n}  {_shown(p['streamer']).upper()}",
                   work / f"tag{i}.png")
        keep = [[a, b]]
        caps = ([] if p.get("own_captions")
                else hard_edit.captions(p.get("words") or [], keep))
        sub = hard_edit.ass(caps, work / f"words{i}.ass",
                            words_y(p["crop"]))
        seg = work / f"seg{i}.mkv"
        _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}",
              "-t", f"{b - a:.3f}", "-i", str(p["src"]), "-i", str(tag),
              "-filter_complex",
              f"[0:v]{picture(p['crop'])},fps={FPS},"
              f"subtitles={sub}:fontsdir={hard_edit.FONT_DIR}[v0];"
              f"[v0][1:v]overlay=60:{TAG_Y}[v];"
              f"[0:a]{hard_edit.VOICE_PEAK},aresample=44100,"
              f"afade=t=in:d=0.03,afade=t=out:st={b - a - 0.05:.3f}:d=0.05[a]",
              "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
              "-preset", "veryfast", "-crf", "16", "-c:a", "pcm_s16le",
              "-ac", "2", str(seg)])
        segs.append((seg, total))
        total += b - a
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for seg, _ in segs:
        cmd += ["-i", str(seg)]
    fc = "".join(f"[{i}:v][{i}:a]" for i in range(n))
    fc += f"concat=n={n}:v=1:a=1[vc][voice]"
    k, last, mix = n, "vc", ["[voice]"]
    for i, (_, at) in enumerate(segs):
        if i == 0:
            continue
        final = i == n - 1
        snd = SFX / ("boom.wav" if final else "whoosh.wav")
        cmd += ["-i", str(snd)]
        fc += (f";[{k}:a]aresample=44100,volume={0.7 if final else 0.9},"
               f"adelay={int(max(0.0, at - 0.08) * 1000)}:all=1[s{k}]")
        mix.append(f"[s{k}]")
        k += 1
    png = caption_line.render(plan["line"], work / "line.png")
    if png:
        cmd += ["-i", str(png)]
        fc += f";[{last}][{k}:v]overlay=0:{line_y(parts)}[vl]"
        last = "vl"
    fc += (";" + "".join(mix) + f"amix=inputs={len(mix)}:normalize=0:"
           f"duration=first,alimiter=limit=0.95[aout]")
    cmd += ["-filter_complex", fc, "-map", f"[{last}]", "-map", "[aout]",
            "-t", f"{total:.2f}", "-r", str(FPS), "-c:v", "libx264",
            "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(out)]
    _run(cmd)
    return {"secs": round(total, 2), "parts": n}


# ---- somebody LOOKS before it is cut ---------------------------------------
LOOK_SYSTEM = """You check a ROUNDUP before it is cut: one thing that \
happened, seen from several streamers' clips. You get what happened and a \
contact sheet image: one ROW per part, a few frames across each part, \
exactly as a phone will show it. For each row answer three things from \
the picture alone:
  about: is this part plainly that event (the same place, trip, show or \
thing)? A streamer at a desk playing a game is not part of a ski trip.
  seen: can a viewer SEE what happens in it at phone size? People as \
specks far away on a hill, a black frame, a wall of chat: no.
  moment: does something HAPPEN across these frames (a fall, a crash, a \
jump, a chase, a big reaction on a face)? People only standing, sitting \
or walking while they talk: no.

Return JSON: {"parts": [{"row": 1, "about": true, "seen": true, \
"moment": true, "why": "<five words>"}, ...]} with one entry per row, in \
order."""

LOOK_FRAMES = 4


def sheet(plan: dict, out: Path) -> Path | None:
    """The contact sheet the viewer reads: a row per part, cropped the
    way the part will be drawn."""
    rows = []
    for i, p in enumerate(plan["parts"]):
        a, b = float(p["start"]), float(p["end"])
        row = out.parent / f"{out.stem}_row{i}.jpg"
        try:
            _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.2f}",
                  "-t", f"{b - a:.2f}", "-i", str(p["src"]), "-vf",
                  f"fps={LOOK_FRAMES}/{b - a:.2f},"
                  f"{picture(p['crop'], 270, 480)},"
                  f"tile={LOOK_FRAMES}x1", "-frames:v", "1",
                  str(row)], timeout=120)
        except Exception:  # noqa: BLE001
            return None
        rows.append(row)
    try:
        from PIL import Image
        ims = [Image.open(r).convert("RGB") for r in rows]
        w = max(i.width for i in ims)
        img = Image.new("RGB", (w, sum(i.height for i in ims)), "black")
        y = 0
        for i in ims:
            img.paste(i, (0, y))
            y += i.height
        img.save(out, quality=88)
        return out
    except Exception:  # noqa: BLE001
        return None


def look(plan: dict, what: str, work: Path) -> list[str] | None:
    """What a viewer says is wrong with each part: [] for a part that is
    about the event and can be seen, a reason otherwise. None when nobody
    could look, and then there is NO roundup: the first one the pipeline
    cut by itself (dry run 50633638410) put a streamer playing a game at
    his desk into a ski trip and ended on a fall too far away to see."""
    from third_capture import author
    work.mkdir(parents=True, exist_ok=True)
    img = sheet(plan, work / "look.jpg")
    if img is None:
        return None
    n = len(plan["parts"])
    user = (f"What happened: {what}\nContact sheet image ({n} rows, "
            f"{LOOK_FRAMES} frames each): {img}\n"
            + "\n".join(f"Row {i + 1}: {_shown(p['streamer'])}'s stream"
                        for i, p in enumerate(plan["parts"])))
    ans = None
    try:
        ans = author._call_claude(user, LOOK_SYSTEM, read_files=True)
    except Exception:  # noqa: BLE001
        ans = None
    if not _rows(ans, n):
        try:
            ans = author._call_gemini_vision(user, LOOK_SYSTEM, str(img),
                                             tag="roundup")
        except Exception:  # noqa: BLE001
            ans = None
    rows = _rows(ans, n)
    if not rows:
        print("[roundup] nobody could look at the parts: no roundup",
              flush=True)
        return None
    out = []
    for r in rows:
        why = str(r.get("why") or "").strip()[:60]
        if r.get("about") is not True:
            out.append(f"not about the event ({why})")
        elif r.get("seen") is not True:
            out.append(f"what happens cannot be seen ({why})")
        elif r.get("moment") is not True:
            # dry run 50664799353: the first roundup the pipeline cut
            # whole was on the event and half of it was people standing
            # outside a lodge and sitting in a shop, under a line about
            # wiping out
            out.append(f"nothing happens in it ({why})")
        else:
            out.append("")
    return out


SCREEN_ROWS = 3                 # clips on one sheet the viewer reads
SPOT_FRAMES = 12                # frames of each clip, each with its second
SPOT_COLS = 6
SPOT_W, SPOT_H = 180, 320

SPOT_SYSTEM = """You find THE MOMENT in clips for a ROUNDUP: one thing \
that happened, seen from several streamers' clips. You get what happened \
and a sheet image. Each clip is a block of two rows of frames in time \
order, cropped as a phone will show them; every frame has the second it \
was taken at printed on it, and each block is headed with its clip \
number. For each clip answer from the picture alone:
  about: is this clip plainly that event (the same place, trip, show or \
thing)? A streamer at a desk playing a game is not part of a ski trip.
  at: the second printed on the frame where something HAPPENS that a \
viewer can see at phone size: a fall, a crash, a jump, a chase, a big \
reaction on a face. People only standing, sitting or walking while they \
talk, people as specks far away, a black frame: there is no moment, and \
at is null. When it happens across several frames give the first.

Return JSON: {"clips": [{"clip": 1, "about": true, "at": 12, \
"why": "<five words>"}, ...]} with one entry per clip, in order."""


def spot_times(dur: float) -> list[float]:
    """The seconds a clip's frames are taken at. Pure."""
    n = SPOT_FRAMES
    return [round((i + 0.5) * max(1.0, float(dur)) / n, 1) for i in range(n)]


def strip(clips: list[dict], out: Path) -> Path | None:
    """The sheet `spot` reads: for each clip a headed block of
    SPOT_FRAMES frames, cropped as drawn, its second on every frame."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype(str(ANTON), 30)
        rows = -(-SPOT_FRAMES // SPOT_COLS)
        head = 44
        img = Image.new("RGB", (SPOT_COLS * SPOT_W,
                                len(clips) * (head + rows * SPOT_H)),
                        "black")
        dr = ImageDraw.Draw(img)
        for k, c in enumerate(clips):
            top = k * (head + rows * SPOT_H)
            dr.text((8, top + 4), f"CLIP {k + 1}: "
                    f"{_shown(c['streamer'])}", font=font, fill="yellow")
            for i, t in enumerate(spot_times(c["dur"])):
                f = out.parent / f"{out.stem}_{k}_{i}.jpg"
                _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                      "-i", str(c["path"]), "-frames:v", "1", "-vf",
                      picture(c["crop"], SPOT_W, SPOT_H),
                      str(f)], timeout=60)
                fr = Image.open(f).convert("RGB")
                px = (i % SPOT_COLS) * SPOT_W
                py = top + head + (i // SPOT_COLS) * SPOT_H
                img.paste(fr, (px, py))
                dr.rectangle([px, py, px + 62, py + 36], fill="black")
                dr.text((px + 4, py), f"{t:.0f}s", font=font, fill="white")
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out, quality=88)
        return out
    except Exception:  # noqa: BLE001
        return None


def _spots(ans, n: int) -> list | None:
    """The viewer's answer, one dict per clip, or None (half an answer
    is no answer)."""
    rows = (ans or {}).get("clips") if isinstance(ans, dict) else None
    if not isinstance(rows, list) or len(rows) != n \
            or not all(isinstance(r, dict) for r in rows):
        return None
    return rows


def screen(clips: list[dict], what: str, work: Path) -> list[dict] | None:
    """The fetched clips a viewer says ARE the event and in which the
    moment can be SEEN, each with the second it is seen at (`seen`),
    read whole before anything is listened to or planned. None when
    nobody could look. The planner reads words and cannot see: dry runs
    50664799353 and 50673435035 cut the talk around the falls, and every
    part was then refused as "nothing happens in it"."""
    from third_capture import author
    kept: list = []
    work.mkdir(parents=True, exist_ok=True)
    for at in range(0, len(clips), SCREEN_ROWS):
        some = clips[at:at + SCREEN_ROWS]
        whole = {"parts": [{"src": c["path"], "streamer": c["streamer"]}
                           for c in some]}
        _framed(whole, [dict(c, words=[]) for c in some])
        some = [dict(c, crop=p["crop"])
                for c, p in zip(some, whole["parts"])]
        img = strip(some, work / f"spot{at}.jpg")
        if img is None:
            print("[roundup] the clips could not be laid out to look at",
                  flush=True)
            return None
        user = (f"What happened: {what}\nSheet image ({len(some)} clips): "
                f"{img}")
        ans = None
        try:
            ans = author._call_claude(user, SPOT_SYSTEM, read_files=True)
        except Exception:  # noqa: BLE001
            ans = None
        if not _spots(ans, len(some)):
            try:
                ans = author._call_gemini_vision(user, SPOT_SYSTEM,
                                                 str(img), tag="roundup")
            except Exception:  # noqa: BLE001
                ans = None
        rows = _spots(ans, len(some))
        if not rows:
            print("[roundup] nobody could look at the clips: no roundup",
                  flush=True)
            return None
        for c, r in zip(some, rows):
            why = str(r.get("why") or "").strip()[:60]
            who = _shown(c["streamer"])
            if r.get("about") is not True:
                print(f"[roundup] {who}'s clip is left out: not about "
                      f"the event ({why})", flush=True)
                continue
            try:
                seen = float(r["at"])
            except (KeyError, TypeError, ValueError):
                seen = -1.0
            if isinstance(r.get("at"), bool) \
                    or not 0 <= seen <= float(c["dur"]):
                print(f"[roundup] {who}'s clip is left out: nothing "
                      f"happens in it ({why})", flush=True)
                continue
            kept.append(dict(c, seen=seen))
    return kept


def around(clip: dict) -> float:
    """How far from `seen` the moment may really be: the frames the
    viewer read are this far apart. Pure."""
    return max(1.5, float(clip.get("dur") or 0) / SPOT_FRAMES)


def _rows(ans, n: int) -> list | None:
    """The viewer's answer, one dict per part in order, or None when it
    is not a whole answer (half an answer is no answer)."""
    rows = (ans or {}).get("parts") if isinstance(ans, dict) else None
    if not isinstance(rows, list) or len(rows) != n \
            or not all(isinstance(r, dict) for r in rows):
        return None
    return rows


def _framed(plan: dict, clips: list[dict]) -> None:
    """Each part's crop and whether its stream captions itself."""
    from third_capture import clip_edit, shot_plan
    seen: dict = {}
    for p in plan["parts"]:
        src = p["src"]
        had = next((c["crop"] for c in clips
                    if c["path"] == src and c.get("crop")), None)
        if src not in seen and had:
            try:
                own = bool(clip_edit.own_captions(
                    Path(src), [w for c in clips if c["path"] == src
                                for w in c.get("words") or []]))
            except Exception:  # noqa: BLE001
                own = False
            seen[src] = (dict(had) if isinstance(had, dict)
                         else list(had), own)
        if src not in seen:
            an = shot_plan.analyze(Path(src))
            if an is None:
                sw, sh, _ = shot_plan._probe_wh_dur(Path(src))
                seen[src] = (window(None, sw, sh), False)
            else:
                try:
                    own = bool(clip_edit.own_captions(
                        Path(src), [w for c in clips if c["path"] == src
                                    for w in c["words"]]))
                except Exception:  # noqa: BLE001
                    own = False
                seen[src] = (frame(an, Path(src)), own)
        p["crop"], p["own_captions"] = seen[src]


LOUD_N = 3                      # loudest seconds the planner is told
LOUD_APART_S = 5.0
LOUD_OVER = 1.5                 # times the clip's usual level, or it is not


def loudest(levels: list[float]) -> list[float]:
    """The seconds (one level a second) that stand out of a clip's own
    sound, loudest first, LOUD_APART_S apart. Pure."""
    if len(levels) < 4:
        return []
    usual = sorted(levels)[len(levels) // 2] or 1e-6
    out: list[float] = []
    for t in sorted(range(len(levels)), key=lambda t: -levels[t]):
        if levels[t] < LOUD_OVER * usual or len(out) >= LOUD_N:
            break
        if all(abs(t - o) >= LOUD_APART_S for o in out):
            out.append(float(t))
    return out


def loud(path) -> list[float]:
    """`loudest` of a clip's own sound; [] when it cannot be read."""
    import numpy as np
    try:
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1",
             "-ar", "8000", "-f", "s16le", "-"], capture_output=True,
            timeout=120).stdout
        a = np.frombuffer(raw[:len(raw) // 2 * 2], np.int16) \
            .astype(np.float32)
        n = len(a) // 8000
        if n < 4:
            return []
        rms = np.sqrt((a[:n * 8000].reshape(n, 8000) ** 2).mean(1))
        return loudest([float(x) for x in rms])
    except Exception:  # noqa: BLE001
        return []


SAME_AT = 0.9                    # two frames this alike are one picture
SAME_SHARE = 0.3                # of the shorter clip, and it is one feed
_TW, _TH = 32, 18


def _thumbs(path, fps: int = 2):
    """A clip as small normalised grey frames, or None."""
    import numpy as np
    try:
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(path), "-vf",
             f"fps={fps},scale={_TW}:{_TH},format=gray", "-f", "rawvideo",
             "-"], capture_output=True, timeout=180).stdout
    except Exception:  # noqa: BLE001
        return None
    n = len(raw) // (_TW * _TH)
    if n < 2:
        return None
    a = np.frombuffer(raw[:n * _TW * _TH], np.uint8) \
        .reshape(n, _TW * _TH).astype(np.float32)
    a -= a.mean(1, keepdims=True)
    a /= a.std(1, keepdims=True) + 1e-6
    return a


def shared(a, b) -> float:
    """How much of the shorter clip's picture is also in the other, 0..1.
    Two streamers carrying ONE camera are one seat, not two. Pure."""
    if a is None or b is None:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    best = (a @ b.T / (_TW * _TH)).max(1)
    return float((best > SAME_AT).mean())


def one_seat_each(clips: list[dict], thumbs=_thumbs) -> list[dict]:
    """The clips with every second copy of one camera feed left out: of
    two that show the same picture the more watched is kept."""
    kept: list = []
    for c in sorted(clips, key=lambda c: -int(c.get("views") or 0)):
        t = thumbs(c["path"])
        twin = next((k for k, kt in kept if shared(t, kt) >= SAME_SHARE),
                    None)
        if twin is not None:
            print(f"[roundup] {_shown(c.get('streamer', '?'))}'s clip is "
                  f"the same camera as {_shown(twin.get('streamer', '?'))}"
                  "'s; one is kept", flush=True)
            continue
        kept.append((c, t))
    keep = {id(k) for k, _ in kept}
    return [c for c in clips if id(c) in keep]


LOOKS = 3                       # a plan, and two more without what failed


def still_a_roundup(parts: list[dict]) -> bool:
    """Do the parts a viewer passed make a roundup by themselves? Pure."""
    secs = sum(float(p["end"]) - float(p["start"]) for p in parts)
    return (len(parts) >= MIN_PARTS and secs >= MIN_S
            and len({p["streamer"] for p in parts}) >= MIN_STREAMERS)


def make(event: dict, out: Path, work: Path, *, fetch, transcribe) -> dict | None:
    """The whole roundup of one event. `fetch(clip, path) -> Path|None`
    downloads a clip, `transcribe(path) -> [words]` says what is said.
    Returns a ledger, or None with the reason printed. NEVER raises."""
    try:
        from third_capture import clip_edit, shot_plan
        work = Path(work)
        work.mkdir(parents=True, exist_ok=True)
        clips = []
        for i, c in enumerate(event["clips"]):
            path = fetch(c, work / f"src{i}.mp4")
            if not path:
                continue
            dur = shot_plan._probe_wh_dur(Path(path))[2]
            clips.append(dict(c, path=str(path), dur=dur))
        clips = one_seat_each(clips)
        if not event_problems(clips):
            clips = screen(clips, event["what"], work)
            if clips is None:
                return None
        # only what the viewer kept is worth listening to
        if not event_problems(clips):
            clips = [dict(c, words=transcribe(Path(c["path"])) or [],
                          loud=loud(c["path"])) for c in clips]
        why = event_problems(clips)
        if why:
            print("[roundup] not enough of the event could be fetched: "
                  + "; ".join(why), flush=True)
            return None
        plan = None
        for go in range(LOOKS):
            plan = author_plan(event["what"], clips)
            if plan is None:
                return None
            _framed(plan, clips)
            said = look(plan, event["what"], work / f"look{go}")
            if said is None:
                return None
            bad = {p["src"]: why for p, why in zip(plan["parts"], said)
                   if why}
            if not bad:
                break
            for src, why in bad.items():
                print(f"[roundup] a part is left out: {why}", flush=True)
            # what the viewer passed is cut as it is when it is still a
            # roundup by itself: a second plan is a second set of parts
            # nobody has looked at
            left = [p for p in plan["parts"] if p["src"] not in bad]
            if not still_a_roundup(left):
                # the clip that failed is not offered again; what is
                # left has to be an event by itself
                clips = [c for c in clips if c["path"] not in bad]
                plan = None
                why = event_problems(clips)
                if why:
                    print("[roundup] what is left is not a roundup: "
                          + "; ".join(why), flush=True)
                    return None
                continue
            plan["parts"] = left
            break
        if plan is None:
            print("[roundup] no plan a viewer passed", flush=True)
            return None
        led = render(plan, Path(out), work / "render")
        who = []
        for p in plan["parts"]:
            if p["streamer"] not in who:
                who.append(p["streamer"])
        print(f"[roundup] {led['secs']}s, {led['parts']} parts from "
              f"{len(who)} streamers: {plan['line']}", flush=True)
        return {"kind": "twitch_roundup", "render_level": "roundup",
                "what": event["what"], "hook": plan["line"],
                "duration_s": led["secs"], "streamers": who,
                "credit": ", ".join(_shown(s) for s in who),
                "parts": [{"url": p.get("url"), "streamer": p["streamer"],
                           "cut": [p["start"], p["end"]]}
                          for p in plan["parts"]]}
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[roundup] failed ({type(e).__name__}: {e})",
              flush=True)
        return None
