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
MAX_CLIP_S = 45.0      # the most of one post a countdown plays
TRIM_OVER = 30.0       # a longer post is cut down to its moment
MIN_CLIP_S = 4.0
TARGET_MIN = 8.5       # minutes: long enough for mid-roll ads, no padding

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
    "it. Drop the same moment posted twice (keep the higher-voted one), "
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
    r"election|congress|senator|democrat|republican|politic\w*)\b",
    re.I)
#: Subreddits a compilation never takes. The Premier League's Content ID
#: BLOCKS a whole long video worldwide over a few seconds of its broadcast
#: (2026-12-02: the first Funniest Sports Moments of 2026 was blocked
#: globally within the hour over a Chelsea v Man City clip), where the US
#: leagues' claims only take the ad money. A Short can risk it; ten minutes
#: of work cannot.
NO_SUBS = {"soccer"}



def _run(cmd: list[str], timeout: int = 900) -> None:
    subprocess.run(cmd, check=True, timeout=timeout)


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
        label = re.sub(r"\s+", " ", str(k.get("label") or "")).strip()
        if c["permalink"] in seen or not label:
            continue
        if POLITICS.search(str(c.get("post_title") or "") + " " + label):
            print(f"[comp] refused (politics): {c['post_title'][:60]!r}",
                  flush=True)
            continue
        try:
            score = float(k.get("score"))
        except (TypeError, ValueError):
            score = 0.0
        seen.add(c["permalink"])
        out.append(dict(c, label=label[:60], score=score))
    # the countdown is the brain's SCORE, never its list order (the first
    # cut took list order, which was upvote order, and put a goalkeeper
    # consoling his team at #1 of "funniest")
    out.sort(key=lambda c: (c["score"], int(c.get("upvotes") or 0)))
    out = [c for c in out if c.get("sub") not in NO_SUBS]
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
                        permalink=c.get("permalink"), label=c.get("label"),
                        url=url, media=media or ""))
    return out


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
    "sentence. 8 to 30 seconds. "
    'Answer JSON only: {"start": <seconds>, "end": <seconds>}')


def moment(c: dict, path: Path, theme: dict) -> tuple[float, float]:
    """Where in a long post its moment is (start, end). A short post is
    played whole; a long one is cut to the window a brain reads off the
    transcript; with no brain or no speech, its first MAX_CLIP_S."""
    import sports_samples as ss
    from third_capture import clip_edit
    dur = _dur(path)
    if dur <= TRIM_OVER:
        return 0.0, dur
    fallback = (0.0, min(dur, MAX_CLIP_S))
    try:
        words = clip_edit.transcribe_words(path)
    except Exception:  # noqa: BLE001
        words = []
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
    if b - a < 6 or b - a > MAX_CLIP_S:
        return fallback
    return a, b


def segment(src: Path, rank: int, label: str, out: Path, work: Path,
            headline: str = "", start: float = 0.0,
            end: float | None = None) -> Path | None:
    """One clip at 1920x1080/30: the whole picture over a blur of itself,
    the plate for LABEL_S, the corner number after, sound at -16 LUFS."""
    end = _dur(src) if end is None else end
    dur = min(end - start, MAX_CLIP_S)
    if dur < MIN_CLIP_S:
        return None
    plate = label_png(rank, label, work / f"plate{rank}.png", headline)
    corner = corner_png(rank, work / f"corner{rank}.png")
    vf = (f"[0:v]fps={FPS},split=2[b][f];"
          f"[b]scale={W}:{H}:force_original_aspect_ratio=increase,"
          f"crop={W}:{H},gblur=sigma=30,eq=brightness=-0.08[bg];"
          f"[f]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v0];"
          f"[v0][1:v]overlay=0:0:enable='lt(t,{LABEL_S})'[v1];"
          f"[v1][2:v]overlay=0:0:enable='gte(t,{LABEL_S})',"
          f"format=yuv420p[v]")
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
              "aresample=48000,aformat=channel_layouts=stereo[a]",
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


def _stamp(s: float) -> str:
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


# ---- the run -----------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", default="funniest", choices=sorted(THEMES))
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    ap.add_argument("--n", type=int, default=30,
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
        a, b = moment(c, Path(info["path"]), theme)
        print(f"[comp] KEEP {c['post_title'][:60]!r}: {a:.1f}-{b:.1f}s "
              f"of {secs:.0f}s", flush=True)
        got.append(dict(c, path=info["path"], start=a, end=b, secs=b - a))
        total += b - a
    if len(got) < 8:
        print(f"::error::[comp] only {len(got)} clips survived; a countdown "
              "needs at least 8", flush=True)
        return 1

    # countdown: the last fetched is the weakest; #1 is the brain's best
    got.reverse()
    n = len(got)
    parts, chapters, at = [], [], 0.0
    for k, c in enumerate(got):
        rank = n - k
        seg = segment(Path(c["path"]), rank, c["label"],
                      work / f"seg{k:02d}.mp4", work,
                      headline=title if k == 0 else "",
                      start=c["start"], end=c["end"])
        if not seg:
            continue
        parts.append(seg)
        chapters.append(f"{_stamp(at)} #{rank} {c['label']}")
        c["rank"] = rank
        at += _dur(seg)
    video = concat(parts, out / "video.mp4", work)
    best = got[-1]
    thumb = thumbnail(Path(best["path"]), theme["thumb"].format(year=args.year),
                      out / "thumb.jpg",
                      at=best["start"] + 0.55 * (best["end"] - best["start"]))
    credits = "\n".join(f"#{c['rank']}: r/{c['sub']} {c['permalink']}"
                        for c in reversed(got) if c.get("rank"))
    desc = (f"{title}, counted down from #{n} to #1.\n\n"
            + "\n".join(chapters)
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
