"""A Streamable video without yt-dlp.

yt-dlp is refused on streamable.com from a cloud runner often enough that
"yt-dlp refused https://streamable.com/..." then "download failed" was a
standing line in Baller Bro's logs (2026-12). Streamable's own public API
(`https://api.streamable.com/videos/<id>`, no login, no key) answers with
the direct mp4 addresses, picture and sound in one file.

`fetch(url, out)` saves the best file at or under `MAX_HEIGHT` and returns
the clip's meta in `clip_edit.download`'s shape, or None. Never raises. A
file is kept only when ffprobe reads picture AND sound from it.

Shared capability (any channel that needs "this Streamable"), so it lives
in funnel/.
"""
from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from pathlib import Path

API = "https://api.streamable.com/videos/"
TIMEOUT = 20
SAVE_TIMEOUT = 180
MAX_HEIGHT = 1080
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/128.0 Safari/537.36")
_ID = re.compile(r"streamable\.com/(?:[eos]/)?([A-Za-z0-9]+)", re.I)
_FILE = re.compile(r"^https://[\w.\-]*streamable\.com/[^\s\"'<>]+$", re.I)


def video_id(url: str) -> str | None:
    m = _ID.search(str(url or ""))
    return m.group(1) if m else None


def files(data) -> list[dict]:
    """The API answer's playable mp4 files, best first: [{"url", "height",
    "seconds"}]. Only https addresses on streamable.com's own hosts; the
    largest picture at or under MAX_HEIGHT first, then anything taller."""
    out = []
    got = (data or {}).get("files") if isinstance(data, dict) else None
    for name, f in (got or {}).items() if isinstance(got, dict) else []:
        if not isinstance(f, dict) or "mp4" not in str(name).lower():
            continue
        u = str(f.get("url") or "").strip()
        if u.startswith("//"):
            u = "https:" + u
        if not _FILE.match(u):
            continue
        try:
            h, secs = int(f.get("height") or 0), float(f.get("duration") or 0)
        except (TypeError, ValueError):
            h, secs = 0, 0.0
        out.append({"url": u, "height": h, "seconds": secs})
    out.sort(key=lambda f: (f["height"] > MAX_HEIGHT, -f["height"]))
    return out


def _api(vid: str) -> dict:
    req = urllib.request.Request(API + vid, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _probe(path: Path) -> dict | None:
    """{"duration"} when `path` holds picture AND sound, else None."""
    try:
        info = json.loads(subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, timeout=60).stdout or "{}")
    except Exception:  # noqa: BLE001
        return None
    kinds = {s.get("codec_type") for s in info.get("streams") or []}
    if not {"video", "audio"} <= kinds:
        return None
    try:
        return {"duration": float((info.get("format") or {})
                                  .get("duration") or 0.0)}
    except (TypeError, ValueError):
        return {"duration": 0.0}


def _save(url: str, out: Path) -> bool:
    try:
        return subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-user_agent", UA, "-i", url,
             "-c", "copy", str(out)],
            capture_output=True, timeout=SAVE_TIMEOUT).returncode == 0
    except Exception:  # noqa: BLE001
        return False


def fetch(url: str, out: Path, *, title: str = "",
          max_s: float | None = None, api=None, save=None) -> dict | None:
    """The Streamable at `url` as an mp4 at `out`, or None."""
    vid = video_id(url)
    if not vid:
        return None
    try:
        data = (api or _api)(vid)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[streamable] {vid}: the API did not answer "
              f"({type(e).__name__})", flush=True)
        return None
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for f in files(data):
        if max_s and f["seconds"] > max_s:
            return None
        out.unlink(missing_ok=True)
        if not (save or _save)(f["url"], out):
            continue
        got = _probe(out)
        if not got:
            continue
        if max_s and got["duration"] > max_s:
            break
        return {"path": out, "clip_id": vid,
                "title": title or str(data.get("title") or ""),
                "clipper": "", "views": 0, "duration": got["duration"],
                "url": url, "audio": True}
    out.unlink(missing_ok=True)
    print(f"::warning::[streamable] no file for {vid}", flush=True)
    return None
