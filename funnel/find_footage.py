"""A few seconds of REAL FOOTAGE of the people a clip talks about.

Operator, 2026-10-17, of Russell Westbrook talking about Kevin Durant:
*"show highlights of the two together, like stuff like that"*. When a
person on screen talks about someone or something that is not on screen
(an old teammate, the game everyone remembers, the night it happened),
the edit cuts to footage of it while the voice carries on: the b-roll a
human editor would lay in.

`find(who, look)` searches YouTube for highlights (the Data API, through
`funnel.hot_clips.youtube`, any age), downloads a candidate (yt-dlp, then
the public converters of `funnel.yt_convert` when YouTube refuses the
runner), and shows the brain one frame from a few points well inside it
(never the intro or the outro card). The first frame the brain says
DEPICTS `look` is where the cut is taken. With no brain to look, nothing
is cut in: unchecked footage of the wrong people is worse than none,
which is `funnel/find_image.py`'s rule too.

Copyrighted highlights are used briefly and transformatively (operator,
2026-10-09: *"we 100% can use copyrighted images. This is 100% fair
use"*); the cut is seconds long and carries none of the source's sound.
"""
from __future__ import annotations

from typing import Iterator

import re
import subprocess
from pathlib import Path

SECS = 3.2                 # a montage shot's length (outro passes its own)
MIN_VIDEO = 9.6            # a video shorter than this is a clip, not a reel
# A CUT-IN IS WATCHED, NOT TIMED (operator, 2026-10-29: "it can't just be
# 4.5 seconds later ... something that checks, is this the beginning of
# the play? Yes. Is this the end of the play? Yes. Did they show what we
# needed to show? Yes"). Frames around the judged one are laid out as
# numbered contact sheets and the brain says where the moment begins and
# ends (shared.shot_relevance.watch_moment); the cut is exactly that.
WATCH_BACK = 8.0           # seconds watched before the judged frame
WATCH_AHEAD = 10.0         # and after it
WATCH_STEP = 0.5           # one frame per this many seconds
SHEET_TILES = 12           # frames per contact sheet (4 x 3)
MIN_MOMENT = 1.5           # shorter than this is a flash, not a moment
MAX_MOMENT = 10.0          # the most a cut-in may run over the voice
MAX_S = 900                # a highlight reel, not a full game
YEARS = 25                 # how far back the search reaches
CANDIDATES = 3             # videos tried per request
POINTS = (0.22, 0.40, 0.58, 0.76)   # where in a video a frame is judged
MIN_SHOT = 1.6             # a shot shorter than this is a flash, not a cut-in
SCENE = 0.3                # ffmpeg scene score that counts as a new shot


#: What a cut-in must be: the GAME, not people talking about it (operator,
#: 2026-10-17, of a Russ-on-KD sample that cut to Stephen A at a news desk:
#: "there was no basketball clips in there. There was maybe one").
ACTION = ("real game footage of play on the court or field, the athletes "
          "playing; NOT a studio show, news desk, interview, podcast, press "
          "conference or someone talking to the camera; and NOT a fan edit: "
          "no caption words, circles or arrows laid over the picture (the "
          "game's own scoreboard is fine)")
#: A video whose title says it is talk is never downloaded.
TALK = re.compile(r"\b(react(s|ion|ing)?|podcast|interview|press conference|"
                  r"presser|breaking news|debate|first take|undisputed|"
                  r"analysis|explains?|talks?|says|speaks|rant|show|"
                  r"recalls?|opens? up|tells?|reveals?|remembers?|"
                  r"on why|story of|storytime)\b", re.I)


def is_talk(title: str) -> bool:
    return bool(TALK.search(str(title or "")))


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def queries(who: str, look: str) -> list[str]:
    """What is searched, most specific first."""
    qs = []
    # the look on its own too: "Jimmy Butler sideline coach outfit" is not
    # a highlight, and "... highlights" finds reels of everything else
    for q in (f"{look} highlights" if look else "", look,
              f"{who} highlights"):
        q = re.sub(r"\s+", " ", q).strip()
        if q and q.lower() not in (x.lower() for x in qs):
            qs.append(q)
    return qs


def _seconds(path: Path) -> float:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30)
        return float((out.stdout or "0").strip() or 0)
    except Exception:  # noqa: BLE001
        return 0.0


def portrait(path: Path) -> bool:
    """Taller than wide: a phone edit of the play, which carries its own
    captions ("CAM SKATTEBOO", "TRUCK STICKED" under Skattebo's voice,
    2026-10-28), never the broadcast."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0",
             str(path)], capture_output=True, text=True, timeout=30)
        w, h = (int(x) for x in out.stdout.strip().split(",")[:2])
        return h > w
    except Exception:  # noqa: BLE001
        return False


def _has_video(path: Path) -> bool:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0",
             str(path)], capture_output=True, text=True, timeout=30)
        return "video" in (out.stdout or "")
    except Exception:  # noqa: BLE001
        return False


#: Every video this run already downloaded, by url. A montage searches
#: three or four ways for one player and the same highlight reels come
#: back each time: on 2026-11-12 one reel was fetched five times, minutes
#: through the converter each.
_GOT: dict[str, Path] = {}


def download(url: str, out: Path) -> Path | None:
    """The video at `url` as an mp4, or None. yt-dlp first; YouTube
    refuses it from GitHub's runners, so the converters next. A url this
    run already fetched is handed back from disk."""
    have = _GOT.get(url)
    if have is not None and have.exists():
        return have
    got = _download(url, out)
    if got is not None:
        _GOT[url] = got
    return got


def _download(url: str, out: Path) -> Path | None:
    out.parent.mkdir(parents=True, exist_ok=True)
    if "v.redd.it" in str(url).lower():
        from funnel import reddit_video
        got = reddit_video.fetch(url, out, max_s=MAX_S)
        p = Path(got["path"]) if got and got.get("path") else None
        return p if p and p.exists() and _has_video(p) else None
    try:
        subprocess.run(["yt-dlp", "-q", "--no-playlist", "-f",
                        "bv*[height<=720][ext=mp4]+ba/b[height<=720]/b",
                        "--merge-output-format", "mp4", "-o", str(out), url],
                       capture_output=True, timeout=240)
        if out.exists() and _has_video(out):
            return out
    except Exception:  # noqa: BLE001
        pass
    try:
        from funnel import yt_convert
        got = yt_convert.fetch(url, out, max_s=MAX_S, budget_s=240)
        p = Path(got["path"]) if got and got.get("path") else None
        return p if p and p.exists() and _has_video(p) else None
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[footage] convert failed ({type(e).__name__})",
              flush=True)
        return None


#: Downloads kept in flight at once. The converter that answers from
#: GitHub's runners (loader.to's page) takes minutes a video, so one at a
#: time spent a montage's whole budget on two or three candidates and the
#: montage came back empty (2026-11-11).
PARALLEL = 3


def _downloads(cands: list[dict], path_of) -> "Iterator[tuple[int, dict, Path | None]]":
    """(k, candidate, downloaded path or None) in candidate ORDER, with up
    to `PARALLEL` downloads running ahead of the one being judged. Stop
    iterating and the ones not yet started are never started."""
    from concurrent.futures import ThreadPoolExecutor
    pool = ThreadPoolExecutor(max_workers=max(1, PARALLEL))
    futs: dict[int, object] = {}
    nxt = 0
    try:
        for k, v in enumerate(cands):
            while nxt < len(cands) and nxt < k + max(1, PARALLEL):
                futs[nxt] = pool.submit(download, cands[nxt]["url"],
                                        path_of(nxt))
                nxt += 1
            try:
                video = futs.pop(k).result()
            except Exception:  # noqa: BLE001
                video = None
            yield k, v, video
    finally:
        for f in futs.values():
            f.cancel()
        pool.shutdown(wait=False, cancel_futures=True)


def _frame(video: Path, at: float, out: Path, width: int = 640
           ) -> Path | None:
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}",
                        "-i", str(video), "-frames:v", "1", "-vf",
                        f"scale={width}:-2", str(out)],
                       check=True, capture_output=True, timeout=60)
        return out if out.exists() else None
    except Exception:  # noqa: BLE001
        return None


def sheets(frames: list[Path], work: Path, tag: str) -> list[Path]:
    """The frames as numbered contact sheets, SHEET_TILES to a sheet, so
    one watch reads a stretch of footage in two or three images."""
    from PIL import Image, ImageDraw, ImageFont
    out = []
    try:
        font = ImageFont.truetype(
            str(Path(__file__).resolve().parent.parent / "assets" / "fonts"
                / "InterDisplay-Bold.ttf"), 28)
    except Exception:  # noqa: BLE001
        font = ImageFont.load_default()
    for k in range(0, len(frames), SHEET_TILES):
        group = frames[k:k + SHEET_TILES]
        tiles = [Image.open(p).convert("RGB") for p in group]
        w, h = 320, int(320 * tiles[0].height / max(1, tiles[0].width))
        sheet = Image.new("RGB", (4 * w, 3 * h), (0, 0, 0))
        d = ImageDraw.Draw(sheet)
        for j, im in enumerate(tiles):
            x, y = (j % 4) * w, (j // 4) * h
            sheet.paste(im.resize((w, h)), (x, y))
            d.rectangle((x, y, x + 58, y + 36), fill=(0, 0, 0))
            d.text((x + 6, y + 2), str(k + j), font=font, fill=(255, 255, 0))
        p = Path(work) / f"sheet_{tag}_{k // SHEET_TILES}.png"
        sheet.save(p)
        out.append(p)
    return out


def watch(video: Path, at: float, dur: float, look: str, context: str,
          title: str, work: Path) -> tuple[float, float] | None:
    """(start, end) of the moment around second `at` that shows `look`,
    from beginning to result, as the brain WATCHED it; None when it does
    not show it, is too short, or nothing could watch."""
    from shared import shot_relevance
    lo, hi = max(0.0, at - WATCH_BACK), min(dur - 0.1, at + WATCH_AHEAD)
    times, frames = [], []
    t = lo
    while t <= hi:
        p = _frame(video, t, Path(work) / f"w_{Path(video).stem}_"
                   f"{int(t * 10)}.png", width=320)
        if p:
            times.append(t)
            frames.append(p)
        t += WATCH_STEP
    if len(frames) < 4:
        return None
    m = shot_relevance.watch_moment(
        sheets(frames, Path(work), f"{Path(video).stem}_{int(at)}"),
        look, context=context, title=title, step=WATCH_STEP)
    if not m or not m.get("shows"):
        print(f"[footage] watched {lo:.0f}-{hi:.0f}s: "
              f"{(m or {}).get('why') or 'no answer'} — not used", flush=True)
        return None
    b = max(0, min(m["begin"], len(times) - 1))
    e = max(0, min(m["end"], len(times) - 1))
    start, end = times[b], times[e] + WATCH_STEP
    if end - start < MIN_MOMENT:
        return None
    print(f"[footage] watched: {m.get('why', '')[:90]} "
          f"({start:.1f}-{end:.1f}s)", flush=True)
    return start, end


def judge(frames: list[tuple[int, Path]], look: str, title: str = ""
          ) -> dict[int, dict] | None:
    """The brain's per-frame verdict on whether it DEPICTS `look`, or None
    when no brain could look (shared.shot_relevance)."""
    from shared import shot_relevance
    return shot_relevance.judge_panels(
        [(i, p, f"{look} -- {ACTION}") for i, p in frames],
        title=title or look)


def shot_around(video: Path, at: float, span: float = 8.0) -> tuple[float, float]:
    """(start, end) of the SHOT that holds second `at`: a highlight reel
    cuts every second or two, and the first sample (2026-10-17) judged a
    frame of Westbrook and Durant and cut in Kobe Bryant from the next
    shot. Scene changes within `span` either side bound it."""
    lo = max(0.0, at - span)
    try:
        log = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", f"{lo:.2f}", "-t",
             f"{2 * span:.2f}", "-i", str(video), "-an", "-vf",
             f"scale=320:-2,select='gt(scene,{SCENE})',showinfo",
             "-f", "null", "-"],
            capture_output=True, text=True, timeout=120).stderr
    except Exception:  # noqa: BLE001
        return at, at
    cuts = [lo + float(x) for x in re.findall(r"pts_time:([\d.]+)", log)]
    start = max([c for c in cuts if c <= at] or [lo])
    end = min([c for c in cuts if c > at] or [lo + 2 * span])
    return start, end


def cut(video: Path, start: float, secs: float, out: Path) -> Path | None:
    """`secs` of `video` from `start`, picture only, 30fps mp4."""
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}",
                        "-i", str(video), "-t", f"{secs:.2f}", "-an",
                        "-vf", "scale=-2:720,fps=30", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", str(out)],
                       check=True, capture_output=True, timeout=120)
        return out if _seconds(out) >= secs * 0.8 else None
    except Exception:  # noqa: BLE001
        return None


def _wide_first(got, who: str):
    """`got` with every phone edit held back until the broadcast footage
    has been tried. A phone edit was refused outright (it carries its own
    captions), and on 2026-11-14 that left nothing: every search for
    Jimmy Butler's coach act and Cooper Flagg's bench PB&J came back as
    Shorts, so the clip talking about them showed neither (operator:
    "it's a cut-in. They're talking about something, it shows that
    something"). A tall one is still judged like any other, and it fills
    the frame."""
    tall = []
    for n, v, video in got:
        if video and portrait(video):
            print(f"[footage] {who!r}: {v['title'][:50]!r} is a phone "
                  "edit — tried after the broadcast footage", flush=True)
            tall.append((n, v, video))
            continue
        yield n, v, video
    yield from tall


#: ANY PLAY OF THEIRS (operator, 2026-12-03, of Shaq naming five centers
#: and none shown: "any video of the mentioned players playing is all
#: that's needed"). A named player's cut-in asked for "Patrick Ewing Knicks
#: dunk" and "David Robinson spin move", and the judge, unable to tell a
#: face at broadcast distance or find that exact play, refused every reel.
#: When a person is only NAMED, the reel's TITLE says whose plays they are
#: and the frames only have to be the game.
PLAY_LOOK = ("a play in a real game, start to finish (any play: whose it "
             "is, the video's title already says)")


#: LOOSE B-ROLL IS STILL THEM (2026-12-15: ten days of holds for "about 7
#: seconds of unrelated soccer footage cut into a Max Kellerman interview",
#: "an unrelated college game that shows neither Hart nor Brunson",
#: "generic Suns highlights", "blurry, letterboxed GTA gameplay"). PLAY_LOOK
#: asked the judge only "is this a game", so any game passed. The frames
#: are judged against who it must be, their team and their sport.
def play_look(who: str, team: str = "", sport: str = "") -> str:
    """What loose footage of `who` must VISIBLY be, for the frame check."""
    who = re.sub(r"\s+", " ", str(who or "")).strip()
    team = re.sub(r"\s+", " ", str(team or "")).strip()
    sport = re.sub(r"\s+", " ", str(sport or "")).strip()
    side = f"{who} or {who}'s team ({team})" if team \
        else f"{who} or {who}'s own team"
    game = f"a real {sport} game" if sport else "a real game of their sport"
    return (f"{side} playing in {game}, a play start to finish: the "
            f"jersey, team colours or the broadcast's scoreboard must show "
            f"it is them. NOT a different sport, NOT other teams, NOT a "
            f"different level (college or high school for a pro, or the "
            f"other way round), NOT a video game, and NOT them in the "
            f"uniform of a team they no longer play for")


#: Words in a reel's title that say it is another level or not real, when
#: the request itself does not use them.
OTHER_LEVEL = re.compile(
    r"\b(high school|college|ncaa|aau|nba ?2k\d*|2k\d\d|madden|fifa \d\d|"
    r"ea fc|gta|gameplay|video game|mycareer|my career mode|simulation)\b",
    re.I)


def off_level(title: str, wanted: str = "") -> bool:
    """The title names a level or a video game the request did not."""
    w = str(wanted or "").lower()
    return any(m.group(0).lower() not in w
               for m in OTHER_LEVEL.finditer(str(title or "")))


MIN_HEIGHT = 360           # footage under this many lines is not cut in
PICTURE_MIN = 0.7          # a picture under this share of its frame is a
                           # letterboxed repost, the rest black or blur


def picture_problem(video: Path) -> str:
    """Why this video's PICTURE cannot be cut in ("" when it can): too low
    a resolution, or a small picture padded into its frame (measured,
    `shot_plan.picture_area`). Never raises."""
    try:
        from third_capture import shot_plan
        w, h, _d = shot_plan._probe_wh_dur(Path(video))
        if 0 < min(w, h) < MIN_HEIGHT:
            return f"low resolution ({w}x{h})"
        pa = shot_plan.picture_area(Path(video))
        if pa and w > 0 and h > 0 and pa[0] * pa[1] < PICTURE_MIN * w * h:
            return (f"letterboxed: the picture is {pa[0]}x{pa[1]} of "
                    f"{w}x{h}")
    except Exception:  # noqa: BLE001
        return ""
    return ""


def surname(who: str) -> str:
    """The word a highlight reel of `who` is titled with: the last word of
    their name (the first two words of `who`, which may go on with a
    team), or a team's own last word."""
    ws = [w for w in re.findall(r"[A-Za-z][A-Za-z.'-]+", str(who or ""))]
    name = ws[:2] if len(ws) >= 2 else ws
    return name[-1] if name else ""


def any_play(who: str, *, team: str = "", sport: str = "",
             **kw) -> dict | None:
    """`find` for ANY game footage of `who`: reels titled with their name,
    every frame judged on being THEM (or their team) in their sport
    (`play_look`), never just "a game"."""
    return find(who, play_look(who, team, sport),
                titled_with=[surname(who)], loose=(team, sport), **kw)


def find(who: str, look: str = "", *, secs: float = MAX_MOMENT,
         work: Path | str = ".", title: str = "",
         avoid: list[dict] | None = None, context: str = "",
         titled_with: list[str] | None = None,
         loose: tuple | None = None) -> dict | None:
    """A CHECKED cut of footage showing `look` (who it is of: `who`):
    {"path", "url", "title", "from_s"}, or None. Never raises. `avoid`
    are cuts this video already shows ({"url", "from_s"}): never the same
    shot twice (Skattebo's two cut-ins, 2026-10-28, were one play).
    `titled_with`: only reels whose title has every one of these words,
    searched by name alone (`any_play`). `loose`: (team, sport) of a
    request for any footage of them, which also refuses a reel titled as
    another level or a video game, and a phone edit."""
    who = str(who or "").strip()
    look = str(look or "").strip() or who
    if not who:
        return None
    work = Path(work)
    tag = _norm(who)[:24] or "x"
    try:
        from funnel import hot_clips
        seen, cands = set(), []
        team, sport = (list(loose or ()) + ["", ""])[:2]
        qs = (loose_queries(who, team, sport) if titled_with
              else queries(who, look))
        for q in qs:
            for v in hot_clips.youtube(q, days=365 * YEARS, n=CANDIDATES,
                                       max_s=MAX_S):
                if titled_with and not titled(v.get("title"), titled_with):
                    continue
                if loose is not None and off_level(
                        v.get("title"), f"{who} {team} {sport}"):
                    print(f"[footage] {who!r}: {str(v.get('title'))[:50]!r}"
                          " is another level or a video game — not "
                          "downloaded", flush=True)
                    continue
                if v["url"] not in seen and not is_talk(v.get("title")):
                    seen.add(v["url"])
                    cands.append(v)
        for n, v, video in _wide_first(_downloads(
                cands[:CANDIDATES],
                lambda i: work / f"foot_{tag}_{i}.mp4"), who):
            if not video:
                continue
            dur = _seconds(video)
            if dur < MIN_VIDEO:
                continue
            if loose is not None and portrait(video):
                # loose b-roll is the broadcast or nothing: a phone edit
                # carries its own captions ("the inserted clip's own
                # caption is cut off at both frame edges")
                continue
            bad = picture_problem(video)
            if bad:
                print(f"[footage] {who!r}: {v['title'][:50]!r} {bad} — "
                      "not used", flush=True)
                continue
            frames = []
            for i, f in enumerate(POINTS):
                p = _frame(video, dur * f, work / f"foot_{tag}_{n}_{i}.png")
                if p:
                    frames.append((i, p))
            verdicts = judge(frames, look, title) if frames else None
            if verdicts is None:
                print(f"[footage] {who!r}: no brain to check the footage — "
                      "nothing cut in", flush=True)
                return None
            for i, _p in frames:
                if (verdicts.get(i) or {}).get("depicts"):
                    at = dur * POINTS[i]
                    if any(a.get("url") == v["url"]
                           and abs(at - float(a.get("from_s") or 0))
                           <= WATCH_BACK + WATCH_AHEAD for a in avoid or []):
                        continue
                    # WATCHED, not timed: where this moment begins and
                    # ends, and whether it shows `look` at all
                    m = watch(video, at, dur, look, context, title, work)
                    if not m:
                        continue
                    start, end = m
                    if end - start > secs:
                        # KEEP ITS END, don't throw it away (2026-11-13:
                        # three watched Brunson plays of 5.5-7s were all
                        # refused for a 4.8s slot and the Dirk cut went
                        # without them; operator: "Cut-ins should be very
                        # simple to do"). A play pays off at its end, so
                        # the slot plays the last `secs` of it.
                        print(f"[footage] {who!r}: the moment runs "
                              f"{end - start:.1f}s, the last {secs:.1f}s "
                              "of it fit", flush=True)
                        start = end - secs
                    clip = cut(video, start, end - start,
                               work / f"foot_{tag}_{n}_{start:.0f}_cut.mp4")
                    if clip:
                        print(f"[footage] {who!r}: {v['title'][:60]!r} "
                              f"{start:.1f}-{end:.1f}s", flush=True)
                        return {"path": str(clip), "url": v["url"],
                                "title": v["title"], "from_s": round(start, 1),
                                "secs": round(end - start, 2)}
        print(f"[footage] {who!r}: no footage showed {look!r}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[footage] {who!r} failed ({type(e).__name__})",
              flush=True)
    return None


def loose_queries(who: str, team: str = "", sport: str = "") -> list[str]:
    """What is searched for any footage of `who`, their team and sport
    first: "Josh Hart highlights" alone returned his college reel."""
    qs = []
    for q in (f"{who} {team} highlights" if team else "",
              f"{who} {sport} highlights" if sport else "",
              f"{who} highlights", f"{who} best plays"):
        q = re.sub(r"\s+", " ", q).strip()
        if q and q.lower() not in (x.lower() for x in qs):
            qs.append(q)
    return qs


def titled(title: str, words: list[str] | None) -> bool:
    """Every one of `words` is in `title` (case and punctuation aside)."""
    t = _norm(title)
    return all(_norm(w) in t for w in (words or []) if _norm(w))


#: Where a video is sampled when a MONTAGE wants several shots from it.
MANY_POINTS = tuple(round(0.1 + 0.05 * i, 2) for i in range(17))  # .1-.9
#: Reels tried per montage look: the rule "both of them, as teammates"
#: refuses most frames of most reels.
MANY_CANDIDATES = 5
SAME_PICTURE = 14          # mean grey difference (0-255) under which two
                           # shots are the same picture: Keenum's montage was
                           # one pre-snap line-up three times (2026-10-22)


def _thumb(png) -> bytes:
    """A 16x16 grey thumbnail of a frame, b"" when it cannot be read."""
    try:
        return subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(png), "-vf",
             "scale=16:16,format=gray", "-f", "rawvideo", "-"],
            capture_output=True, timeout=30).stdout
    except Exception:  # noqa: BLE001
        return b""


def same_picture(a: bytes, b: bytes) -> bool:
    return bool(a) and len(a) == len(b) and \
        sum(abs(x - y) for x, y in zip(a, b)) / len(a) < SAME_PICTURE


#: How far inside each end of a cut its own frames are checked.
EDGE_S = 0.3


def holds(video: Path, cuts: list[dict], look: str, title: str,
          work: Path) -> list[dict]:
    """The cuts whose OWN first and last frames show `look` too. One frame
    judged in a reel says nothing about the 2.4s cut around it: the
    2026-10-22 Dan Miller montage judged a frame of him in the booth and
    played the field below it (operator: "there is a lot of videos of
    football being played, not a lot of videos of the announcer. So, just
    make sure that we're really getting the subject"). No brain: none."""
    if not cuts:
        return cuts
    work = Path(work)
    frames = []
    for k, c in enumerate(cuts):
        a, b = float(c["from_s"]), float(c["from_s"]) + float(c["secs"])
        for j, at in enumerate((a + EDGE_S, b - EDGE_S)):
            p = _frame(video, at, work / f"edge_{Path(video).stem}_"
                       f"{int(a * 10)}_{j}.png", width=1280)
            if p:
                frames.append((2 * k + j, p))
    verdicts = judge(frames, look, title) if frames else None
    if not verdicts:
        return []
    keep = [c for k, c in enumerate(cuts)
            if all((verdicts.get(2 * k + j) or {}).get("depicts")
                   for j in (0, 1))]
    if len(keep) < len(cuts):
        print(f"[footage] {len(cuts) - len(keep)} cut(s) leave {look[:40]!r} "
              "before they end: dropped", flush=True)
    return keep


def still_shows(video: Path, start: float, end: float, look: str,
                title: str, work: Path, step: float = 1.5) -> float:
    """How far past `start` the footage keeps showing `look`: frames every
    `step` seconds up to `end` are judged, and it stops before the first
    that does not. `start` when no brain could look."""
    points = []
    t = start + step
    while t < end - 0.1:
        points.append(t)
        t += step
    points.append(end - 0.1)
    frames = [(i, p) for i, at in enumerate(points)
              if (p := _frame(video, at, Path(work) / f"on_{Path(video).stem}"
                              f"_{int(at * 10)}.png", width=1280))]
    verdicts = judge(frames, look, title) if frames else None
    if not verdicts:
        return start
    last = start
    for i, _p in frames:
        if not (verdicts.get(i) or {}).get("depicts"):
            break
        last = points[i]
    return last


def find_many(who: str, look: str = "", *, n: int = 3, secs: float = SECS,
              work: Path | str = ".", title: str = "",
              skip: set | None = None,
              title_has: list[str] | None = None,
              max_s: int = MAX_S, per_video: int = 0,
              title_not: re.Pattern | None = None,
              query: str = "", avoid: set | None = None) -> list[dict]:
    """Up to `n` CHECKED shots showing `look`, from as few videos as it
    takes: a highlight reel of two players holds a dozen shots of them,
    and the tribute montage wants several (operator, 2026-10-21, of a
    three-shot montage: *"need to be significantly more basketball clips
    ... especially clips of just them on the basketball court"*). Each
    shot is its own scene, none overlapping another; `skip` holds
    (url, second) keys already used; `title_has` names words every
    candidate's title must hold (each person's surname, so a reel of one
    of them alone is never downloaded); `max_s` caps a candidate's
    length and `per_video` (0: no cap) how many shots one video gives, so
    a montage can be made of short clips of one play each instead of a
    fan reel's wide shots and cutaways; a title matching `title_not` is
    skipped. `query` is what YouTube is searched for when `look` (what
    the brain must see) is a sentence of rules — searching with the rules
    themselves returned one wrong video per search all of 2026-10-21.
    `avoid` holds the urls and the title of the clip being told: it is
    never its own montage. [] when none, or no brain. Never raises."""
    who = str(who or "").strip()
    look = str(look or "").strip() or who
    skip = skip if skip is not None else set()
    avoid = {a for a in (avoid or set()) if a}
    avoid_t = {_norm(a) for a in avoid}
    got: list[dict] = []
    if not who or n <= 0:
        return got
    work = Path(work)
    tag = _norm(look)[:24] or "x"
    thumbs: list[bytes] = []
    try:
        from funnel import hot_clips
        seen, cands = set(), []
        for q in queries(who, query or look):
            # YouTube first: a career's highlights live there, where
            # Reddit's search holds this month's posts (2026-10-22: a
            # "career highlights" montage cut from the clip being told).
            # Then Reddit's own video posts, short clips of one play that
            # v.redd.it serves when YouTube refuses the runner. Reddit's
            # search ANDs loosely and "highlights" is not how its posts are
            # titled: the words that name the play, without it
            found = hot_clips.youtube(q, days=365 * YEARS,
                                      n=MANY_CANDIDATES, max_s=max_s)
            rq = re.sub(r"\s*\bhighlights?\b", "", q, flags=re.I).strip()
            found += [{"url": r["media"], "title": r["post_title"],
                       "permalink": r.get("permalink", "")}
                      for r in hot_clips.reddit_videos(rq, limit=25)]
            for v in found:
                if v["url"] in avoid or v.get("permalink") in avoid \
                        or _norm(v.get("title") or "") in avoid_t:
                    continue
                if v["url"] not in seen and not is_talk(v.get("title")) \
                        and titled(v.get("title"), title_has) \
                        and not (title_not and title_not.search(
                            v.get("title") or "")):
                    seen.add(v["url"])
                    cands.append(v)
        print(f"[footage] {(query or look)[:50]!r}: {len(cands)} "
              "candidate(s)",
              flush=True)
        for k, v, video in _downloads(
                cands[:MANY_CANDIDATES * 2],
                lambda i: work / f"many_{tag}_{i}.mp4"):
            if len(got) >= n:
                break
            if not video:
                continue
            dur = _seconds(video)
            if dur < secs * 3:
                continue
            frames = [(i, p) for i, f in enumerate(MANY_POINTS)
                      if (p := _frame(video, dur * f,
                                      work / f"many_{tag}_{k}_{i}.png",
                                      width=1280))]   # numbers readable
            verdicts = judge(frames, look, title) if frames else None
            if verdicts is None:
                print(f"[footage] {who!r}: no brain to check the footage — "
                      "no montage shots", flush=True)
                return got
            yes = sum(bool((verdicts.get(i) or {}).get("depicts"))
                      for i, _p in frames)
            print(f"[footage] {v['title'][:60]!r} ({dur:.0f}s): {yes}/"
                  f"{len(frames)} frames show it", flush=True)
            spans: list[tuple[float, float]] = []
            mine = len(got)
            for i, _p in frames:
                if len(got) >= n or (per_video and len(spans) >= per_video):
                    break
                if not (verdicts.get(i) or {}).get("depicts"):
                    continue
                th = _thumb(_p)
                if any(same_picture(th, t) for t in thumbs):
                    continue
                at = dur * MANY_POINTS[i]
                s0, s1 = shot_around(video, at)
                if s1 - s0 < MIN_SHOT or any(a < s1 and s0 < b
                                             for a, b in spans):
                    continue
                key = (v["url"], round(s0))
                if key in skip:
                    continue
                start = min(max(s0 + 0.1, at - secs / 2),
                            max(s0 + 0.1, s1 - 0.1 - secs))
                length = min(secs, s1 - 0.1 - start)
                clip = cut(video, start, length,
                           work / f"many_{tag}_{k}_{i}_cut.mp4")
                if clip:
                    spans.append((s0, s1))
                    thumbs.append(th)
                    skip.add(key)
                    got.append({"path": str(clip), "url": v["url"],
                                "title": v["title"],
                                "from_s": round(start, 1),
                                "secs": round(length, 2),
                                # where the shot came from, so a caller can
                                # let it play on (outro.play_out)
                                "source": str(video),
                                "source_s": round(dur, 1),
                                "shot_end": round(s1 - 0.1, 2),
                                "look": look, "judge_title": title})
                    print(f"[footage] {look!r}: {v['title'][:50]!r} "
                          f"@{start:.1f}s", flush=True)
            got[mine:] = holds(video, got[mine:], look, title, work)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[footage] {look!r} failed ({type(e).__name__})",
              flush=True)
    return got
