"""Long-form sports compilations for Baller Bro ("Funniest Sports Moments
of 2026", "Biggest Hits", "Wildest Moments"), 16:9, as a countdown.

Operator, 2026-12-02: *"more like some of the video compilations you see on
the internet right now of sports, where it's, like, funniest sports moments
of 2026 ... biggest hits, or like wildest moments ... not necessarily
Baller Bro's best post from the last week."*

The year's most upvoted sports video posts on Reddit (the same subs and
scope as the Shorts, `hot_clips.year_top`) are the pool; a brain keeps the
ones that fit the THEME and ranks them; each is downloaded with the
Shorts' own fetch, refused for no sound or not English, and laid full
frame at 1920x1080 under a countdown number and a one-line title of OUR
words (the countdown and the words are what make it ours, not a
re-upload). The video, a thumbnail and the description with chapters
and credits land in --out. Uploading is a separate, deliberate step.

    python scripts/sports_compilation.py --theme funniest --out output/comp
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

W, H, FPS = 1920, 1080, 30
FONT = ROOT / "assets" / "fonts" / "Anton-Regular.ttf"
LABEL_S = 4.0          # the countdown title stays this long on each clip
#: The most of one post a countdown plays. Operator, 2026-12-03, of the
#: first compilation ("a lot of things we could have done better"): it
#: OPENED on 45 seconds of a far-off kids' hockey scrum and held a static
#: Barkley talking head for 45 more. A moment is a moment.
MAX_CLIP_S = 25.0
TRIM_OVER = 20.0       # a longer post is cut down to its moment
#: A clip with nothing said is a visual gag: it gets this long, not
#: MAX_CLIP_S (the re-cut still opened on 25 seconds of a far-off,
#: wordless kids' hockey scrum).
SILENT_MAX_S = 14.0
MIN_CLIP_S = 4.0
TARGET_MIN = 8.5       # minutes: long enough for mid-roll ads, no padding
#: A pick the brain scores under this is filler, not a countdown entry
#: (the first cut carried a duck in a jersey and a dog on a couch).
MIN_SCORE = 5.0
#: The cold open: the payoff seconds of the top three, before #N, so the
#: first ten seconds are the best of the video, not the weakest.
TEASE_N, TEASE_S = 3, 3.6
END_S = 5.0            # the closing card (and YouTube's end screen)

THEMES = {
    "funniest": {
        "title": "Funniest Sports Moments of {year}",
        "thumb": "FUNNIEST\nMOMENTS {year}",
        "fit": ("it makes a stranger LAUGH: bloopers, mascots, fans doing "
                "something ridiculous, mic'd-up lines, trash talk that lands, "
                "pranks, refs and coaches losing it in a funny way, "
                "awkward interviews, animals on the field. NOT injuries, "
                "NOT fights where someone is hurt, NOT plain great plays."),
    },
    "wildest": {
        "title": "Wildest Sports Moments of {year}",
        "thumb": "WILDEST\nMOMENTS {year}",
        "fit": ("a stranger says 'no way': unbelievable plays, chaos, brawls "
                "with no one badly hurt, fans storming, impossible finishes."),
    },
    "biggest_hits": {
        "title": "Biggest Hits of {year}",
        "thumb": "BIGGEST\nHITS {year}",
        "fit": ("a huge, clean, legal collision a crowd reacts to: football "
                "tackles, hockey checks, a body slam in a game. NOT a player "
                "lying motionless, NOT a head injury, NOT a cheap shot."),
    },
}

PICK_SYSTEM = (
    "You program a long-form sports compilation for a YouTube channel "
    "whose viewers are American sports fans. You are given the year's "
    "most upvoted sports video posts on Reddit, one per line: [index] "
    "subreddit upvotes title. Keep only posts whose moment fits the THEME "
    "and is a moment a stranger understands with no context, in English. "
    "Only the NFL, NBA, WNBA, MLB, NHL, college sports, UFC, golf and "
    "the like: no soccer at all. Skip other countries' fans and national "
    "teams, anything about politics "
    "or a politician (a president, an anthem protest, a chant about one), "
    "and anything sad, sentimental or wholesome unless the THEME asks for "
    "it. Drop the same moment posted twice — another angle, a slow-mo, "
    "the same game's winning play — (keep the higher-voted one), "
    "a press conference with no moment in it, and highlight packages or "
    "full games. SCORE each one you keep from 1 to 10 for how hard a "
    "stranger reacts to it on THIS theme (10 = the moment everyone sends "
    "their friends); the countdown is ordered by your score, so be "
    "honest and spread the scores. For each, write a LABEL: what "
    "happens, 3-7 words, plain and punchy, no swearing, no emoji, no "
    "hashtags, never invented beyond the title (it goes on screen). "
    'Answer JSON only: {"keep": [{"i": <index>, "score": <1-10>, '
    '"label": "..."}]}')

#: Never in a compilation, whatever a brain says (Baller Bro is sports,
#: not politics; 2026-12-02's first cut had a Trump chant and a
#: "Leave Greenland alone" heckler).
POLITICS = re.compile(
    r"\b(trump|obama|biden|harris|vance|maga|greenland|president|"
    r"election|congress|senator|democrat|republican|politic\w*|"
    r"mayor|governor|mamdani|newsom|desantis|pelosi|schumer|"
    r"white house|campaign)\b",
    re.I)
#: A label never pads itself with the year: "Girlfriend cheers up Red Sox
#: fan in 2026" (the whole video is 2026).
_YEAR_PAD = re.compile(r"\s*\b(in|of|from)\s+20\d\d\b|\s*\b20\d\d\b", re.I)
#: Subreddits a compilation never takes. The Premier League's Content ID
#: BLOCKS a whole long video worldwide over a few seconds of its broadcast
#: (2026-12-02: the first Funniest Sports Moments of 2026 was blocked
#: globally within the hour over a Chelsea v Man City clip), where the US
#: leagues' claims only take the ad money. A Short can risk it; ten minutes
#: of work cannot.
NO_SUBS = {"soccer"}



#: What ffmpeg last said when a render was refused (`-v error` prints only
#: the errors), for a caller that can only see a None.
LAST_ERROR = ""


def _run(cmd: list[str], timeout: int = 900) -> None:
    """ffmpeg, or a RuntimeError that carries what ffmpeg SAID. A bare
    CalledProcessError names the exit code and nothing else — which is all
    the 2026-12-04 auto-merge run left behind when the tease segment would
    not render on the ubuntu-26.04 runner (ffmpeg 8) and rendered fine on
    the one before it."""
    global LAST_ERROR
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        LAST_ERROR = (p.stderr or "").strip()[-1500:]
        raise RuntimeError(
            f"ffmpeg exit {p.returncode}: {LAST_ERROR or 'no stderr'}")


def _dur(path: Path) -> float:
    try:
        return float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)], text=True, timeout=60).strip())
    except Exception:  # noqa: BLE001
        return 0.0


# ---- the pool ----------------------------------------------------------------

def discover(year: int) -> list[dict]:
    from funnel import hot_clips
    import sports_samples as ss
    since = int(dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    pool: list[dict] = []
    for sub in [s for s in ss.SUBS if s not in NO_SUBS]:
        got = hot_clips.year_top(sub, since)
        print(f"[comp] r/{sub}: {len(got)} video posts since {year}-01-01",
              flush=True)
        pool += got[:60]
    from shared import sports_scope
    # the Shorts' scope (American sports + English soccer), but a short
    # post is fine here: a five-second blooper is a compilation's staple
    return [c for c in pool if c.get("created", 0) >= since
            and c.get("sub") not in NO_SUBS
            and not sports_scope.out_of_scope(c.get("sub"),
                                              c.get("post_title"))]


#: Two posts of ONE play (2026-12-03's Wildest cut had Jo Adell's three
#: robberies at #10 and #8, LeBron's steal-and-three at #22 and #5, and
#: the Knicks' comeback at #1 with its own winning tip at #15): a name in
#: common, posted inside `SAME_EVENT_S` of each other.
SAME_EVENT_S = 36 * 3600
_NAME = re.compile(r"\b[A-Z][a-z]*[A-Z]?[a-z]{2,}\w*")
_NOT_NAMES = {
    "highlight", "highlights", "the", "this", "that", "with", "after",
    "when", "what", "from", "into", "game", "games", "team", "goalie",
    "fight", "slow", "motion", "sequence", "nasty", "time", "wins", "win",
    "scores", "first", "last", "final", "finals", "night", "world",
    "fans", "fan", "kid", "kids", "young", "woman", "man", "guy", "his",
    "her", "they", "their", "watch", "insane", "crazy", "best", "how",
    "stadium", "series", "classic", "cup", "bowl", "super", "olympic",
    "olympics", "league", "baseball", "football", "basketball", "hockey",
    "college", "state", "university", "coach", "reporter", "interview",
}


def _names(title: str) -> set[str]:
    return {w.lower() for w in _NAME.findall(title or "")
            if w.lower() not in _NOT_NAMES}


def _post_id(c: dict) -> int:
    try:
        return int(str(c.get("permalink") or "").split("/comments/")[1]
                   .split("/")[0], 36)
    except (IndexError, ValueError):
        return 0


def same_event(a: dict, b: dict) -> bool:
    """One play posted twice: a player or team named in both titles, and
    the posts close in time (their `created`, or — with none — reddit's
    ids, which count up ~1.6M posts a day)."""
    if not _names(a.get("post_title")) & _names(b.get("post_title")):
        return False
    ta, tb = float(a.get("created") or 0), float(b.get("created") or 0)
    if ta and tb:
        return abs(ta - tb) <= SAME_EVENT_S
    ia, ib = _post_id(a), _post_id(b)
    return bool(ia and ib) and abs(ia - ib) <= 2_400_000


def one_per_event(picks: list[dict]) -> list[dict]:
    """`picks` (worst first) with each play once: the better-scored post
    of a pair stays, then the more upvoted."""
    best = sorted(picks, key=lambda c: (-float(c.get("score") or 0),
                                        -int(c.get("upvotes") or 0)))
    keep: list[dict] = []
    for c in best:
        twin = next((k for k in keep if same_event(c, k)), None)
        if twin:
            print(f"[comp] same play as {twin['post_title'][:40]!r}: "
                  f"{c['post_title'][:50]!r}", flush=True)
            continue
        keep.append(c)
    ids = {id(c) for c in keep}
    return [c for c in picks if id(c) in ids]


def pick(pool: list[dict], theme: dict, want: int) -> list[dict]:
    """The posts that fit the theme, worst first (the countdown order, by
    the brain's score), each with its on-screen `label`; politics refused
    and nothing from `NO_SUBS`."""
    import sports_samples as ss
    pool = sorted(pool, key=lambda c: -int(c.get("upvotes") or 0))[:220]
    lines = [f"[{i}] r/{c['sub']} {c['upvotes']} {c['post_title']}"
             for i, c in enumerate(pool)]
    user = (f"THEME: {theme['fit']}\n\nKeep about {want} (more is fine, "
            f"they may fail to download).\n\n" + "\n".join(lines))
    got = ss._brain(user, PICK_SYSTEM) or {}
    keep = got.get("keep") if isinstance(got, dict) else None
    out = []
    seen = set()
    for k in keep or []:
        try:
            c = pool[int(k["i"])]
        except (KeyError, ValueError, TypeError, IndexError):
            continue
        label = re.sub(r"\s+", " ", _YEAR_PAD.sub(
            "", str(k.get("label") or ""))).strip(" ,-")
        if c["permalink"] in seen or not label:
            continue
        if POLITICS.search(str(c.get("post_title") or "") + " " + label):
            print(f"[comp] refused (politics): {c['post_title'][:60]!r}",
                  flush=True)
            continue
        try:
            score = float(k.get("score"))
        except (TypeError, ValueError):
            score = None      # unscored: kept, ranked last
        if score is not None and score < MIN_SCORE:
            continue
        score = 0.0 if score is None else score
        seen.add(c["permalink"])
        out.append(dict(c, label=label[:60], score=score))
    # the countdown is the brain's SCORE, never its list order (the first
    # cut took list order, which was upvote order, and put a goalkeeper
    # consoling his team at #1 of "funniest")
    out.sort(key=lambda c: (c["score"], int(c.get("upvotes") or 0)))
    out = one_per_event([c for c in out if c.get("sub") not in NO_SUBS])
    if not out:
        print("::warning::[comp] no brain answered the pick — nothing to "
              "compile (a compilation is never programmed by upvotes "
              "alone)", flush=True)
    return out


def recut_picks(meta: dict, pool: list[dict] | None = None) -> list[dict]:
    """A past compilation's clips, worst first, as picks again, without
    what `NO_SUBS` or `POLITICS` now refuse. A clip whose meta lacks its
    download urls takes them from the same post in `pool` (rediscovered),
    or is dropped."""
    by_link = {c.get("permalink"): c for c in pool or []}
    clips = sorted(meta.get("clips") or [],
                   key=lambda c: -int(c.get("rank") or 0))
    out = []
    for c in clips:
        if c.get("sub") in NO_SUBS or POLITICS.search(
                str(c.get("post_title") or "")):
            print(f"[comp] re-cut drops r/{c.get('sub')} "
                  f"{str(c.get('post_title'))[:60]!r}", flush=True)
            continue
        src = by_link.get(c.get("permalink")) or {}
        url, media = c.get("url") or src.get("url"), \
            c.get("media") or src.get("media")
        if not url and not media:
            print(f"[comp] re-cut cannot find {c.get('permalink')}",
                  flush=True)
            continue
        out.append(dict(src, sub=c.get("sub"), upvotes=c.get("upvotes"),
                        post_title=c.get("post_title"),
                        permalink=c.get("permalink"),
                        label=_YEAR_PAD.sub("", str(c.get("label") or ""))
                        .strip(" ,-"),
                        url=url, media=media or "", score=len(out)))
    return one_per_event(out)


# ---- the edit ----------------------------------------------------------------

def _font(size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONT), size)


def _text(draw, xy, text, size, fill=(255, 255, 255), anchor="la",
          stroke=8):
    draw.text(xy, text, font=_font(size), fill=fill, anchor=anchor,
              stroke_width=stroke, stroke_fill=(0, 0, 0))


def label_png(rank: int, label: str, out: Path, headline: str = "") -> Path:
    """The countdown plate for one clip: the number big at the left of the
    lower third, our line beside it; `headline` (the video's title) across
    the top on the first clip only."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # a soft dark band so white type reads on any footage
    band = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    for y in range(260):
        bd.line([(0, y), (W, y)], fill=(0, 0, 0, int(150 * y / 260)))
    im.alpha_composite(band, (0, H - 260))
    _text(d, (70, H - 60), f"#{rank}", 190, fill=(255, 214, 0),
          anchor="ls", stroke=10)
    x = 70 + d.textlength(f"#{rank}", font=_font(190)) + 40
    size = 92
    while size > 50 and x + d.textlength(label.upper(), font=_font(size)) \
            > W - 70:
        size -= 4
    _text(d, (x, H - 82), label.upper(), size, anchor="ls")
    if headline:
        _text(d, (W // 2, 120), headline.upper(), 96, anchor="mm",
              stroke=10)
    im.save(out)
    return out


def corner_png(rank: int, out: Path) -> Path:
    """The small number that stays on after the plate goes."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _text(ImageDraw.Draw(im), (60, 70), f"#{rank}", 90,
          fill=(255, 214, 0), anchor="lt", stroke=7)
    im.save(out)
    return out


MOMENT_SYSTEM = (
    "You cut one clip for a sports compilation countdown. You get the "
    "post's title, the THEME, the clip's length and what is said in it "
    "with timestamps. Give the window that holds the moment the title "
    "promises, with just enough lead-in to follow it, and that ends right "
    "after the payoff (the laugh, the hit, the reaction), never mid-"
    "sentence. 6 to 22 seconds: cut every second a stranger would skip. "
    'Answer JSON only: {"start": <seconds>, "end": <seconds>}')


def words_of(path: Path) -> list[dict]:
    """What is said in a clip, word by word (cached by clip_edit)."""
    from third_capture import clip_edit
    try:
        return clip_edit.transcribe_words(path) or []
    except Exception:  # noqa: BLE001
        return []


def moment(c: dict, path: Path, theme: dict,
           words: list[dict] | None = None) -> tuple[float, float]:
    """Where in a long post its moment is (start, end). A short post is
    played whole; a long one is cut to the window a brain reads off the
    transcript; with no brain or no speech, its first MAX_CLIP_S."""
    import sports_samples as ss
    dur = _dur(path)
    if dur <= TRIM_OVER:
        return 0.0, dur
    if words is None:
        words = words_of(path)
    fallback = (0.0, min(dur, MAX_CLIP_S if len(words) >= 12
                         else SILENT_MAX_S))
    if len(words) < 12:
        return fallback
    lines, cur, t = [], [], None
    for w in words:
        if t is None:
            t = float(w.get("s", 0))
        cur.append(str(w.get("w", "")))
        if len(cur) >= 12 or str(w.get("w", "")).endswith((".", "?", "!")):
            lines.append(f"[{t:.1f}s] {' '.join(cur)}")
            cur, t = [], None
    if cur:
        lines.append(f"[{t:.1f}s] {' '.join(cur)}")
    got = ss._brain(f"TITLE: {c['post_title']}\nTHEME: {theme['fit']}\n"
                    f"LENGTH: {dur:.1f}s\n\n" + "\n".join(lines),
                    MOMENT_SYSTEM) or {}
    try:
        a, b = float(got["start"]), float(got["end"])
    except (KeyError, TypeError, ValueError):
        return fallback
    a, b = max(0.0, a), min(dur, b)
    if b - a < 6:
        return fallback
    # too long: keep the END, which is where the brain put the payoff
    return max(a, b - MAX_CLIP_S), b


def bars(src: Path, start: float = 0.0, secs: float = 6.0) -> str:
    """The ffmpeg crop that cuts a repost's black bars, or "". Half the
    first compilation was a phone strip with black above and below the
    actual picture inside it, then pillarboxed again: the footage filled a
    sixth of the frame."""
    try:
        err = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", f"{start + 0.5:.2f}", "-i",
             str(src), "-t", f"{secs:.1f}", "-vf",
             "cropdetect=limit=24:round=2:reset=0", "-f", "null", "-"],
            capture_output=True, text=True, timeout=120).stderr
    except Exception:  # noqa: BLE001
        return ""
    got = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", err)
    if not got:
        return ""
    w, h, x, y = map(int, got[-1])
    try:
        sw, sh = map(int, subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0",
             str(src)], text=True, timeout=60).strip().split(",")[:2])
    except Exception:  # noqa: BLE001
        return ""
    # only a real bar (>6% gone), and never down to a sliver
    if w * h >= 0.94 * sw * sh or w < 0.4 * sw or h < 0.3 * sh:
        return ""
    return f"crop={w}:{h}:{x}:{y},"


def _ass_time(t: float) -> str:
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def captions_ass(words: list[dict], start: float, end: float,
                 out: Path) -> Path | None:
    """What is said, on screen, a few words at a time. Most of a funny
    countdown is somebody SAYING something (a coach's answer, a kid
    ripping his team), and the first cut played all of it uncaptioned to
    viewers who watch with the sound low."""
    ws = [w for w in words
          if start <= float(w.get("s", -1)) < end and str(w.get("w")).strip()]
    if len(ws) < 3:
        return None
    groups, cur = [], []
    for w in ws:
        if cur and (len(cur) >= 5 or float(w["s"]) - float(
                cur[-1].get("e", cur[-1]["s"])) > 0.9):
            groups.append(cur)
            cur = []
        cur.append(w)
        if str(w["w"]).rstrip().endswith((".", "?", "!")):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    lines = []
    for i, g in enumerate(groups):
        a = float(g[0]["s"]) - start
        b = float(g[-1].get("e", g[-1]["s"])) - start + 0.25
        if i + 1 < len(groups):
            b = min(b, float(groups[i + 1][0]["s"]) - start)
        text = " ".join(str(w["w"]).strip() for w in g).upper()
        text = re.sub(r"[{}\\]", "", text)
        lines.append(f"Dialogue: 0,{_ass_time(a)},{_ass_time(max(b, a + 0.4))},"
                     f"Cap,,0,0,0,,{text}")
    out.write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\n"
        "WrapStyle: 0\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, "
        "PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
        "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, "
        "MarginV, Encoding\nStyle: Cap,Anton,130,&H00FFFFFF,&H00FFFFFF,"
        "&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,6,2,2,160,160,290,1"
        "\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, "
        "MarginR, MarginV, Effect, Text\n" + "\n".join(lines) + "\n")
    return out


def tease_png(out: Path) -> Path:
    """The cold open's tag: COMING UP, top left."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _text(ImageDraw.Draw(im), (60, 60), "COMING UP", 96,
          fill=(255, 214, 0), anchor="lt", stroke=8)
    im.save(out)
    return out


def segment(src: Path, rank: int, label: str, out: Path, work: Path,
            headline: str = "", start: float = 0.0,
            end: float | None = None, words: list[dict] | None = None,
            tease: bool = False) -> Path | None:
    """One clip at 1920x1080/30: the picture (its black bars cut) over a
    blur of itself, a white flash in, the plate for LABEL_S, the corner
    number after, what is said captioned unless the clip already shows
    it, sound at -16 LUFS. `tease`: a cold-open flash with COMING UP and
    no number or captions."""
    end = _dur(src) if end is None else end
    dur = min(end - start, MAX_CLIP_S)
    if dur < (1.5 if tease else MIN_CLIP_S):
        return None
    crop = bars(src, start, min(dur, 6.0))
    if tease:
        plate = tease_png(work / f"tease{rank}.png")
        corner = plate
        show = f"lt(t,{dur + 1})"
    else:
        plate = label_png(rank, label, work / f"plate{rank}.png", headline)
        corner = corner_png(rank, work / f"corner{rank}.png")
        show = f"lt(t,{LABEL_S})"
    subs = ""
    if words and not tease:
        ass = captions_ass(words, start, start + dur, work / f"cap{rank}.ass")
        own = False
        if ass:
            try:
                from third_capture import clip_edit
                own = clip_edit.own_captions(src, [
                    w for w in words if start <= float(w.get("s", -1))
                    < start + dur])
            except Exception:  # noqa: BLE001
                own = False
        if ass and not own:
            subs = (f",subtitles='{ass}':fontsdir='{FONT.parent}'")
    vf = (f"[0:v]{crop}fps={FPS},split=2[b][f];"
          f"[b]scale={W}:{H}:force_original_aspect_ratio=increase,"
          f"crop={W}:{H},gblur=sigma=30,eq=brightness=-0.08[bg];"
          f"[f]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1{subs}[v0];"
          f"[v0][1:v]overlay=0:0:enable='{show}'[v1];"
          f"[v1][2:v]overlay=0:0:enable='not({show})',"
          f"fade=t=in:st=0:d=0.18:color=white,format=yuv420p[v]")
    has_audio = bool(subprocess.run(
        ["ffprobe", "-v", "quiet", "-select_streams", "a", "-show_entries",
         "stream=index", "-of", "csv=p=0", str(src)],
        capture_output=True, text=True).stdout.strip())
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.2f}",
           "-i", str(src),
           "-loop", "1", "-i", str(plate), "-loop", "1", "-i", str(corner)]
    if not has_audio:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    amap = "0:a" if has_audio else "3:a"
    cmd += ["-filter_complex", vf
            + f";[{amap}]loudnorm=I=-16:TP=-1.5:LRA=11,"
              "aresample=48000,aformat=channel_layouts=stereo,"
              f"afade=t=in:d=0.06,afade=t=out:st={max(0.0, dur - 0.12):.2f}"
              ":d=0.12[a]",
            "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            str(out)]
    try:
        _run(cmd)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[comp] #{rank} would not render ({e})", flush=True)
        return None
    return out


def end_card(src: Path, at: float, out: Path, work: Path) -> Path | None:
    """The close: a held, darkened frame of #1 under a question that asks
    for the comment, with room for YouTube's end screen. The first cut
    simply stopped on #1."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _text(d, (W // 2, 360), "WHICH ONE WAS YOUR #1?", 130,
          fill=(255, 214, 0), anchor="mm", stroke=10)
    _text(d, (W // 2, 520), "TELL US IN THE COMMENTS", 80, anchor="mm",
          stroke=8)
    card = work / "endcard.png"
    im.save(card)
    try:
        _run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, at):.2f}",
              "-i", str(src), "-loop", "1", "-i", str(card), "-f", "lavfi",
              "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex",
              f"[0:v]trim=end_frame=1,loop=loop=-1:size=1,fps={FPS},"
              f"scale={W}:{H}:force_original_aspect_ratio=increase,"
              f"crop={W}:{H},gblur=sigma=18,eq=brightness=-0.25,setsar=1[bg];"
              f"[bg][1:v]overlay=0:0,fade=t=in:st=0:d=0.3,format=yuv420p[v]",
              "-map", "[v]", "-map", "2:a", "-t", f"{END_S:.2f}",
              "-c:v", "libx264", "-preset", "medium", "-crf", "20",
              "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
              str(out)])
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[comp] end card would not render ({e})",
              flush=True)
        return None
    return out


def teasers(got: list[dict]) -> list[dict]:
    """The cold open: TEASE_S of each of the top TEASE_N, ending just
    before its payoff lands (the end of its window), #3 then #2 then #1
    held back to a glimpse. `got` is worst first."""
    out = []
    for c in got[::-1][:TEASE_N][::-1]:
        b = float(c["end"]) - 0.6
        a = max(float(c["start"]), b - TEASE_S)
        if b - a >= 1.5:
            out.append(dict(c, start=a, end=b))
    return out


def concat(parts: list[Path], out: Path, work: Path) -> Path:
    lst = work / "parts.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    _run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
          "-i", str(lst), "-c", "copy", "-movflags", "+faststart",
          str(out)], timeout=1800)
    return out


def thumbnail(src: Path, text: str, out: Path, at: float | None = None) -> Path:
    """1280x720: a frame from #1's moment with the theme in big type."""
    from PIL import Image, ImageDraw, ImageEnhance
    fr = out.with_suffix(".frame.png")
    at = max(0.5, _dur(src) * 0.45) if at is None else at
    _run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", str(src),
          "-frames:v", "1", "-filter_complex",
          "[0:v]split[a][b];[a]scale=1280:720:force_original_aspect_ratio="
          "increase,crop=1280:720,boxblur=20:2[bg];[b]scale=1280:720:"
          "force_original_aspect_ratio=decrease[fg];[bg][fg]overlay="
          "(W-w)/2:(H-h)/2", str(fr)])
    im = Image.open(fr).convert("RGB")
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(1.35)) \
        .enhance(1.15)
    d = ImageDraw.Draw(im)
    lines = text.split("\n")
    y = 60
    for i, ln in enumerate(lines):
        size = 150 if i == 0 else 120
        _text(d, (60, y), ln, size, fill=(255, 214, 0) if i == 0
              else (255, 255, 255), anchor="lt", stroke=12)
        y += size + 10
    im.save(out, quality=92)
    return out


def chapter_lines(marks: list[tuple[float, str]], total: float) -> list[str]:
    """YouTube chapters from (start, title): a chapter under 10 seconds
    turns EVERY chapter off, and a countdown has five-second bloopers (the
    first cut's #18 ran six seconds, so it had no chapters at all). A
    short entry shares a line with the one after it."""
    out: list[tuple[float, str]] = []
    for i, (t, name) in enumerate(marks):
        nxt = marks[i + 1][0] if i + 1 < len(marks) else total
        if out and (t - out[-1][0] < 10):
            out[-1] = (out[-1][0], out[-1][1] + " / " + name)
        else:
            out.append((t, name))
        if i + 1 == len(marks) and nxt - out[-1][0] < 10 and len(out) > 1:
            last = out.pop()
            out[-1] = (out[-1][0], out[-1][1] + " / " + last[1])
    return [f"{_stamp(t)} {name}" for t, name in out]


def _stamp(s: float) -> str:
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


# ---- the run -----------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", default="funniest", choices=sorted(THEMES))
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    ap.add_argument("--n", type=int, default=45,
                    help="most clips in the countdown")
    ap.add_argument("--out", default="output/compilation")
    ap.add_argument("--from-meta", default="",
                    help="re-cut a past compilation from its meta.json: "
                         "the same picks, labels and order, minus anything "
                         "a compilation may no longer take")
    args = ap.parse_args()
    import sports_samples as ss
    theme = THEMES[args.theme]
    title = theme["title"].format(year=args.year)
    out = ROOT / args.out
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    if args.from_meta:
        meta = json.loads(Path(args.from_meta).read_text())
        needs = any(not c.get("url") and not c.get("media")
                    for c in meta.get("clips") or [])
        picks = recut_picks(meta, discover(args.year) if needs else None)
        print(f"[comp] re-cutting {len(picks)} picks from {args.from_meta}",
              flush=True)
    else:
        pool = discover(args.year)
        print(f"[comp] {len(pool)} posts in the pool", flush=True)
        picks = pick(pool, theme, want=args.n * 2)
        print(f"[comp] the brain kept {len(picks)} for '{title}'",
              flush=True)

    # best first while fetching, so failures cost the bottom of the list
    got: list[dict] = []
    total = 0.0
    for c in reversed(picks):
        if len(got) >= args.n or total >= TARGET_MIN * 60 * 1.15:
            break
        info = ss.fetch(c, work)
        if not info:
            print(f"[comp] SKIP {c['post_title'][:60]!r}: download failed",
                  flush=True)
            continue
        why = ss.unfit(info)
        if not why:
            try:
                why = ss.not_english(info)
            except Exception:  # noqa: BLE001
                why = ""
        secs = _dur(Path(info["path"]))
        if not why and secs > 240:
            why = f"a whole segment, not a moment ({secs:.0f}s)"
        if not why and secs < MIN_CLIP_S:
            why = f"too short ({secs:.1f}s)"
        if why:
            print(f"[comp] SKIP {c['post_title'][:60]!r}: {why}", flush=True)
            continue
        words = words_of(Path(info["path"]))
        a, b = moment(c, Path(info["path"]), theme, words)
        print(f"[comp] KEEP {c['post_title'][:60]!r}: {a:.1f}-{b:.1f}s "
              f"of {secs:.0f}s", flush=True)
        got.append(dict(c, path=info["path"], start=a, end=b, secs=b - a,
                        words=words))
        total += b - a
    if len(got) < 8:
        print(f"::error::[comp] only {len(got)} clips survived; a countdown "
              "needs at least 8", flush=True)
        return 1

    # countdown: the last fetched is the weakest; #1 is the brain's best
    got.reverse()
    n = len(got)
    parts, chapters, at = [], [], 0.0
    for k, c in enumerate(teasers(got)):
        seg = segment(Path(c["path"]), 900 + k, "", work / f"tease{k}.mp4",
                      work, start=c["start"], end=c["end"], tease=True)
        if seg:
            parts.append(seg)
            at += _dur(seg)
    if parts:
        chapters.append((0.0, "Coming up"))
    for k, c in enumerate(got):
        rank = n - k
        seg = segment(Path(c["path"]), rank, c["label"],
                      work / f"seg{k:02d}.mp4", work,
                      headline=title if k == 0 else "",
                      start=c["start"], end=c["end"], words=c.get("words"))
        if not seg:
            continue
        parts.append(seg)
        chapters.append((at, f"#{rank} {c['label']}"))
        c["rank"] = rank
        at += _dur(seg)
    best = got[-1]
    card = end_card(Path(best["path"]), float(best["end"]) - 0.3,
                    work / "end.mp4", work)
    if card:
        parts.append(card)
    video = concat(parts, out / "video.mp4", work)
    thumb = thumbnail(Path(best["path"]), theme["thumb"].format(year=args.year),
                      out / "thumb.jpg",
                      at=best["start"] + 0.55 * (best["end"] - best["start"]))
    credits = "\n".join(f"#{c['rank']}: r/{c['sub']} {c['permalink']}"
                        for c in reversed(got) if c.get("rank"))
    desc = (f"{title}, counted down from #{n} to #1.\n\n"
            + "\n".join(chapter_lines(chapters, at))
            + "\n\nClips as posted on Reddit (credit to the original "
              "uploaders):\n" + credits)
    meta = {"title": title, "description": desc, "theme": args.theme,
            "duration_s": round(_dur(video), 1), "clips": [
                {k: c.get(k) for k in ("rank", "label", "post_title", "sub",
                                       "upvotes", "permalink", "url",
                                       "media", "secs")}
                for c in got if c.get("rank")],
            "made_in_s": round(time.time() - t0)}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(f"[comp] DONE {title}: {n} clips, {meta['duration_s'] / 60:.1f} "
          f"min -> {video}", flush=True)
    return 0 if thumb else 1


if __name__ == "__main__":
    sys.exit(main())
