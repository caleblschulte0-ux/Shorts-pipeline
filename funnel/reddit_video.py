"""A Reddit-hosted video when reddit.com refuses the runner.

yt-dlp reads a Reddit video through the post's JSON on reddit.com, and
Reddit answers a cloud runner's anonymous requests with 403 (backtest 19,
2026-10-10). The video itself lives on v.redd.it, Reddit's CDN, which
serves the files directly: an HLS playlist with picture and sound
together, and DASH files with picture and sound apart.

`fetch(media, out)` takes the v.redd.it address a listing gave
(`funnel.hot_clips.top_videos(...)["media"]`), saves an mp4 with sound to
`out`, and returns the clip's meta in `clip_edit.download`'s shape, or
None. Never raises. The file is only accepted once ffprobe reads a video
stream from it.

Shared capability (any channel that needs "this Reddit video"), so it
lives in funnel/.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

TIMEOUT = 180
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/128.0 Safari/537.36")
_ID = re.compile(r"v\.redd\.it/([A-Za-z0-9]+)")
# newest names first; Reddit renamed the DASH files in 2023 and again to
# CMAF in 2024 (a post's own `fallback_url` says which, see `record`)
VIDEO = ("DASH_1080.mp4", "DASH_720.mp4", "DASH_480.mp4", "DASH_360.mp4",
         "CMAF_1080.mp4", "CMAF_720.mp4", "CMAF_480.mp4", "CMAF_360.mp4",
         "DASH_1080", "DASH_720", "DASH_480")
AUDIO = ("DASH_AUDIO_128.mp4", "DASH_AUDIO_64.mp4", "CMAF_AUDIO_128.mp4",
         "CMAF_AUDIO_64.mp4", "DASH_audio.mp4", "audio")
_CDN = re.compile(r"^https://v\.redd\.it/[A-Za-z0-9]+/[\w.\-]+(\?[\w=&%.\-]*)?$")


def _posts(data):
    """Every post dict inside any shape Reddit or its archives answer with:
    a post, a listing, a permalink's [post listing, comments listing], or
    PullPush / Arctic Shift's {"data": [post, ...]}."""
    if isinstance(data, list):
        for d in data:
            yield from _posts(d)
    elif isinstance(data, dict):
        inner = data.get("data")
        if isinstance(inner, dict) and "children" in inner:
            yield from _posts(inner.get("children"))
        elif isinstance(inner, (dict, list)) and "title" not in data:
            yield from _posts(inner)
        else:
            yield data
            yield from _posts(data.get("crosspost_parent_list") or [])


def record(data) -> dict:
    """Where a Reddit-hosted video's files are, from the post's own JSON
    (2026-12-15: most Reddit downloads died after yt-dlp because the file
    names were GUESSED; the post says them): {"hls", "dash", "fallback",
    "has_audio", "seconds"}, only v.redd.it addresses, {} when the post
    carries no Reddit video. `has_audio` is None when the post does not
    say."""
    import html
    for p in _posts(data):
        for k in ("secure_media", "media"):
            m = p.get(k)
            rv = m.get("reddit_video") if isinstance(m, dict) else None
            if not isinstance(rv, dict):
                continue
            out = {}
            for name, key in (("hls", "hls_url"), ("dash", "dash_url"),
                              ("fallback", "fallback_url")):
                u = html.unescape(str(rv.get(key) or "")).strip()
                if _CDN.match(u):
                    out[name] = u
            if not out:
                continue
            ha = rv.get("has_audio")
            out["has_audio"] = ha if isinstance(ha, bool) else None
            try:
                out["seconds"] = float(rv.get("duration") or 0)
            except (TypeError, ValueError):
                out["seconds"] = 0.0
            return out
    return {}


def audio_for(fallback: str) -> list[str]:
    """The sound files that sit beside a picture file on v.redd.it (the
    picture and the sound are separate DASH tracks), the post's own
    naming first: CMAF_720.mp4 -> CMAF_AUDIO_128.mp4."""
    base, _, name = str(fallback or "").split("?")[0].rpartition("/")
    if not base:
        return []
    names = sorted(AUDIO, key=lambda a: not a.upper().startswith(
        name.split("_")[0].upper()))
    return [f"{base}/{a}" for a in names]


_POST_ID = re.compile(r"/comments/([a-z0-9]+)")


def lookup(permalink: str, get=None, fetch_=None) -> dict:
    """`record` for a post by its permalink: the post's own JSON on
    reddit.com (OAuth when the run has it), then the two public archives
    by post id. {} when nobody answers. Never raises."""
    m = _POST_ID.search(str(permalink or ""))
    if not m:
        return {}
    try:
        from funnel import hot_clips
    except Exception:  # noqa: BLE001
        return {}
    get = get or hot_clips._get
    fetch_ = fetch_ or hot_clips._fetch
    try:
        got = record(get(f"/comments/{m.group(1)}.json?raw_json=1&limit=1"))
    except Exception:  # noqa: BLE001
        got = {}
    for url in (f"https://arctic-shift.photon-reddit.com/api/posts/ids"
                f"?ids={m.group(1)}",
                f"https://api.pullpush.io/reddit/search/submission/"
                f"?ids={m.group(1)}"):
        if got:
            break
        try:
            got = record(json.loads(fetch_(
                url, {"User-Agent": "shorts-pipeline/1.0"})
                .decode("utf-8", "replace")))
        except Exception:  # noqa: BLE001
            got = {}
    return got


def video_id(url: str) -> str | None:
    m = _ID.search(str(url or ""))
    return m.group(1) if m else None


def _probe(path: Path) -> dict | None:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=60).stdout
        info = json.loads(out or "{}")
    except Exception:  # noqa: BLE001
        return None
    kinds = {s.get("codec_type") for s in info.get("streams") or []}
    if "video" not in kinds:
        return None
    return {"duration": float((info.get("format") or {}).get("duration")
                              or 0.0),
            "audio": "audio" in kinds}


def _ffmpeg(args: list[str]) -> bool:
    try:
        return subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-user_agent", UA] + args,
            capture_output=True, timeout=TIMEOUT).returncode == 0
    except Exception:  # noqa: BLE001
        return False


def _tries(base: str, rec: dict) -> list[list[str]]:
    """ffmpeg inputs to try, best first: the post's own playlist and
    files (`record`), then the guessed names. Each is one or two `-i`."""
    out: list[list[str]] = []
    for u in (rec.get("hls"), f"{base}/HLSPlaylist.m3u8" if base else None,
              rec.get("dash")):
        if u and [u] not in out:
            out.append([u])
    pictures = ([rec["fallback"]] if rec.get("fallback") else []) + \
        ([f"{base}/{v}" for v in VIDEO] if base else [])
    for v in pictures:
        sounds = audio_for(v) if v == rec.get("fallback") else \
            [f"{base}/{a}" for a in AUDIO]
        out += [[v, a] for a in sounds] + [[v]]
    return out


def fetch(media: str, out: Path, *, title: str = "",
          max_s: float | None = None, rec: dict | None = None,
          want_audio: bool = False) -> dict | None:
    """The v.redd.it video at `media` as an mp4 at `out`, or None. `rec`
    is the post's own `record` when the caller has it. `want_audio`
    keeps a file only when ffprobe reads picture AND sound from it,
    unless the post itself says the video has no sound."""
    rec = rec or {}
    vid = video_id(media) or video_id(rec.get("fallback") or rec.get("hls")
                                      or rec.get("dash") or "")
    if not vid:
        return None
    if max_s and float(rec.get("seconds") or 0) > max_s:
        return None
    silent_ok = not want_audio or rec.get("has_audio") is False
    base = f"https://v.redd.it/{vid}"
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    got = None
    for inputs in _tries(base, rec):
        if len(inputs) == 1 and ".m3u8" not in inputs[0] \
                and ".mpd" not in inputs[0] and not silent_ok:
            continue            # a picture file alone has no sound
        args = []
        for u in inputs:
            args += ["-i", u]
        if len(inputs) == 2:
            args += ["-map", "0:v:0", "-map", "1:a:0"]
        elif ".m3u8" in inputs[0]:
            args += ["-bsf:a", "aac_adtstoasc"]
        out.unlink(missing_ok=True)
        if _ffmpeg(args + ["-c", "copy", str(out)]):
            got = _probe(out)
            if got and (got["audio"] or silent_ok):
                break
            got = None
    if not got:
        print(f"::warning::[reddit_video] no file for {base}", flush=True)
        out.unlink(missing_ok=True)
        return None
    if max_s and got["duration"] > max_s:
        out.unlink(missing_ok=True)
        return None
    return {"path": out, "clip_id": vid, "title": title, "clipper": "",
            "views": 0, "duration": got["duration"], "url": media,
            "audio": got["audio"]}
