#!/usr/bin/env python3
"""Clip pillar — Twitch/Kick clip -> edited 9:16 Short.

Pipeline per clip:
  1. discover(channel) — yt-dlp reads the channel's top clips of the last
     24h (no API key needed; Twitch Helix can slot in later).
  2. download(url) — grabs the source mp4 + metadata.
  3. edit(...) — reframe to 1080x1920 (blurred fill + centered clip),
     whisper word-timed captions in 1-3 word pops, streamer credit
     banner, optional hook card over the first seconds, loudness
     normalize. One ffmpeg pass for the visual chain.

Credit doctrine (THIRD_BRAIN.md): the streamer is credited + source-linked
in every platform's CAPTION/description, and any clip is taken down on
request. Credit is NO LONGER burned on screen by default (edit(burn_credit)
opts back in): a full-video third-party watermark is the single loudest
"reposted / unoriginal" signal to TikTok's originality filter and caps a
clip at ~300 views on the FYP. Attribution in the caption honors the doctrine
without the watermark that strangles reach. Only allowlisted channels used.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

CANVAS_W, CANVAS_H = 1080, 1920
REPO = Path(__file__).resolve().parent.parent
FONTS_DIR = REPO / "assets" / "fonts"            # bundled Anton (OFL)
FONT_BOLD = str(FONTS_DIR / "Anton-Regular.ttf")
EMOJI_DIR = REPO / "assets" / "emoji"            # baked reaction-emoji PNGs
FX_DIR = REPO / "assets" / "fx"                  # procedural FX overlays


# Hard ceiling on every external tool call (yt-dlp download, ffprobe,
# ffmpeg encode). Without this a stalled download/encode hangs the whole
# run until GitHub's 60-min job timeout — the batch-4 incident. On
# timeout the package raises and the orchestrator moves to the next one.
_RUN_TIMEOUT = 300  # seconds
# a VOD window is minutes of HLS segments, not one clip file
_VOD_TIMEOUT = 480


def _run(cmd: list[str], timeout: int = _RUN_TIMEOUT) -> str:
    return subprocess.check_output(cmd, text=True,
                                   stderr=subprocess.STDOUT,
                                   timeout=timeout)


def _opening_guard(raw: Path, t0: float, t1: float) -> tuple[float, float]:
    """Never let a scroller's FIRST glimpse be a dead frame. The cut chooses
    t0 for narrative/audio reasons and never checks what is actually ON SCREEN
    there — a Twitch clip can open on a black scene-transition, a loading
    screen, an alt-tab, or a stuck/frozen frame, and QA (which only flags
    black >0.7s / frozen >2.5s ANYWHERE) waves it through. This probes just
    the first ~0.6s from t0 and, when it opens on black/near-black or a
    freeze, advances t0 past it — bounded to <=0.5s and never past t1-3.0s,
    so the moment itself is untouched. This is the audio 'never open on dead
    air' rule extended to VIDEO, and it compounds the retention opening-steer
    from the visual side. Returns (t0, advanced_by). Fail-open: any error or
    a healthy opening returns the original t0 unchanged."""
    MAX_ADV = 0.5
    headroom = (t1 - t0) - 3.0            # keep >=3s of real clip after t0
    if headroom <= 0.1:
        return t0, 0.0
    win = min(0.6, headroom)
    if win < 0.15:
        return t0, 0.0
    try:
        p = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", f"{t0}", "-t", f"{win}",
             "-i", str(raw), "-an", "-vf",
             # lenient pic_th catches dark/low-detail, not just pure black;
             # freezedetect d=0.3 catches a genuinely STUCK opening frame
             # (paused clip) while ignoring the 1-2 near-identical frames any
             # normal video opens with — those tripped a false trim at d=0.05.
             "blackdetect=d=0.05:pic_th=0.90,"
             "freezedetect=n=-55dB:d=0.3",
             "-f", "null", "-"],
            capture_output=True, text=True, timeout=30)
        err = (p.stderr or "") + (p.stdout or "")
    except Exception:  # noqa: BLE001 — a probe must never break a render
        return t0, 0.0
    adv = 0.0
    # black lead-in that STARTS at the very opening (within ~0.12s)
    for m in re.finditer(r"black_start:([\d.]+).*?black_duration:([\d.]+)",
                         err):
        if float(m.group(1)) <= 0.12:
            adv = max(adv, min(float(m.group(2)), MAX_ADV))
    # frozen opening frame (stuck at the start)
    if re.search(r"freeze_start:\s*0(\.0\d*)?\b", err):
        fe = re.search(r"freeze_end:\s*([\d.]+)", err)
        adv = max(adv, min(float(fe.group(1)) if fe else 0.3, MAX_ADV))
    if adv <= 0.02:
        return t0, 0.0
    adv = min(adv, MAX_ADV, headroom)
    return round(t0 + adv, 2), round(adv, 2)


def _closing_guard(raw: Path, t0: float, t1: float) -> tuple[float, float]:
    """Never let the LAST frame be a dead frame — the closing twin of
    _opening_guard, which existed alone for months while nothing ever
    checked t1. Production proof (2026-07-29, run 30459022509): the +2.2s
    reaction tail ran a cut into the source's fade-to-black, the black tail
    was under QA's 0.7s blackdetect floor, and — because the contact sheet
    stamps its last tile at 0.958*dur — it was GUARANTEED to be the frame
    the vision critic saw: 'last frame (~14.7s) is solid black'.

    Probes the final ~1.2s before t1; if black or a frozen frame runs to
    the very end, pulls t1 back to where the dead tail starts. Bounded to
    <=2.5s (the reaction-tail scale) and never below t0+3.0s. Returns
    (t1, trimmed_by). Fail-open: errors or a healthy ending return t1."""
    MAX_TRIM = 2.5
    room = (t1 - t0) - 3.0
    if room <= 0.1:
        return t1, 0.0
    # PROBE THE WHOLE BUDGET. `win` was 1.2s while MAX_TRIM was 2.5, and
    # `trim` is derived entirely from offsets inside the probe window — so
    # the 2.5s budget was unreachable and the docstring's stated contract
    # was false. A clip whose source fades to black over 2.0s filled the
    # whole 1.2s window, trimmed 1.2s, and left 0.8s of black tail: enough
    # for render_qa's black-tail check to fire, which self-heals to the
    # simple render, which makes the identical 1.2s trim, fails again, and
    # blocklists a good clip. (_opening_guard already gets this right —
    # its window, 0.6s, is WIDER than its 0.5s budget.)
    win = min(MAX_TRIM + 0.5, room)
    try:
        p = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", f"{max(0.0, t1 - win)}",
             "-t", f"{win}", "-i", str(raw), "-an", "-vf",
             "blackdetect=d=0.2:pic_th=0.90,freezedetect=n=-55dB:d=0.4",
             "-f", "null", "-"],
            capture_output=True, text=True, timeout=30)
        err = (p.stderr or "") + (p.stdout or "")
    except Exception:  # noqa: BLE001 — a probe must never break a render
        return t1, 0.0
    trim = 0.0
    # black that runs to (or within ~0.15s of) the end of the window
    for m in re.finditer(r"black_start:([\d.]+).*?black_end:([\d.]+)", err):
        if float(m.group(2)) >= win - 0.15:
            trim = max(trim, win - float(m.group(1)))
    # frozen final frames (stream-end stall) — keep a 0.3s beat of the hold
    fz = re.search(r"freeze_start:\s*([\d.]+)", err)
    if fz and not re.search(r"freeze_end", err):
        trim = max(trim, win - float(fz.group(1)) - 0.3)
    if trim <= 0.05:
        return t1, 0.0
    trim = min(trim, MAX_TRIM, room)
    return round(t1 - trim, 2), round(trim, 2)


def _content_crop(src: Path, dur: float) -> str:
    """Detect near-black letterbox/pillarbox bars baked into the SOURCE and
    return a crop filter prefix ('crop=W:H:X:Y,') that strips them — or ''
    when the frame is genuinely full. Without this, an already-boxed source
    (vertical stream inside 1920x1080, small game window with bars) goes
    through the blur-fill graph bars and all: shrunk a second time into a
    'tiny letterboxed rectangle surrounded by blurred/dead padding' (the
    2026-07-29 vision reject, and the recurring letterbox-class reject in
    third_qa_stats). Conservative on purpose: only crops when the detected
    picture is 25-92% of the frame — under 25% is a detection failure, over
    92% is normal edge noise. Fail-open: any error returns ''."""
    try:
        probe = subprocess.check_output(
            ["ffprobe", "-v", "quiet", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0",
             str(src)], text=True, timeout=30).strip().split(",")
        full_w, full_h = int(probe[0]), int(probe[1])
        rects = []
        for frac in (0.25, 0.5, 0.75):
            p = subprocess.run(
                ["ffmpeg", "-v", "info", "-ss", f"{max(0.0, dur * frac)}",
                 "-t", "0.5", "-i", str(src), "-an",
                 "-vf", "cropdetect=limit=24:round=2", "-f", "null", "-"],
                capture_output=True, text=True, timeout=30)
            for m in re.finditer(r"crop=(\d+):(\d+):(\d+):(\d+)",
                                 p.stderr or ""):
                rects.append(tuple(int(g) for g in m.groups()))
        if not rects:
            return ""
        # take the LARGEST detected rect across samples — content moves,
        # bars don't, so the union over time is the safe crop
        w = max(r[0] for r in rects)
        h = max(r[1] for r in rects)
        x = min(r[2] for r in rects)
        y = min(r[3] for r in rects)
        ratio = (w * h) / float(full_w * full_h)
        if not (0.25 <= ratio <= 0.92):
            return ""
        print(f"[reframe] source carries baked-in bars — cropping to "
              f"{w}x{h}+{x}+{y} ({ratio:.0%} of frame) before compose",
              flush=True)
        return f"crop={w}:{h}:{x}:{y},"
    except Exception:  # noqa: BLE001 — a probe must never break a render
        return ""


# ---------- 1. discover ----------

# Twitch Helix path — used automatically when TWITCH_CLIENT_ID/SECRET are
# set. Gives exact created_at (real velocity, no per-clip age probes),
# proper 24h windowing, and vod offsets for future VOD mining.
_HELIX_TOKEN: dict = {}
_HELIX_IDS: dict[str, str] = {}


def _helix_creds() -> tuple[str, str] | None:
    import os
    cid = os.environ.get("TWITCH_CLIENT_ID", "").strip()
    sec = os.environ.get("TWITCH_CLIENT_SECRET", "").strip()
    return (cid, sec) if cid and sec else None


def _helix_headers() -> dict:
    import time
    import requests
    cid, sec = _helix_creds()
    if not _HELIX_TOKEN or _HELIX_TOKEN["exp"] < time.time() + 60:
        r = requests.post("https://id.twitch.tv/oauth2/token",
                          data={"client_id": cid, "client_secret": sec,
                                "grant_type": "client_credentials"},
                          timeout=20)
        r.raise_for_status()
        d = r.json()
        _HELIX_TOKEN.update(tok=d["access_token"],
                            exp=time.time() + d.get("expires_in", 3600))
    return {"Client-Id": cid,
            "Authorization": f"Bearer {_HELIX_TOKEN['tok']}"}


def _helix_user_id(login: str) -> str | None:
    import requests
    if login not in _HELIX_IDS:
        r = requests.get("https://api.twitch.tv/helix/users",
                         params={"login": login},
                         headers=_helix_headers(), timeout=20)
        r.raise_for_status()
        data = r.json().get("data", [])
        _HELIX_IDS[login] = data[0]["id"] if data else ""
    return _HELIX_IDS[login] or None


_HELIX_GAMES: dict = {}


def helix_game_names(ids) -> dict:
    """{game_id: name} for helix clip `game_id`s, cached for the run.

    A story the critic calls confusing is usually one where a stranger
    cannot tell who the streamer is or what they are playing ("a stranger
    doesn't know who Forsen is, or that this is Terraria", backtest
    2026-10-07) — and nobody on stream says it out loud, so the director
    could not either. Twitch knows; this is that fact. Best-effort: {} on
    any failure, never raises."""
    want = [str(i) for i in dict.fromkeys(ids or []) if i
            and str(i) not in _HELIX_GAMES]
    if want and _helix_creds():
        try:
            import requests
            for k in range(0, len(want), 100):
                chunk = want[k:k + 100]
                r = requests.get("https://api.twitch.tv/helix/games",
                                 params=[("id", g) for g in chunk],
                                 headers=_helix_headers(), timeout=20)
                r.raise_for_status()
                for g in r.json().get("data", []):
                    _HELIX_GAMES[str(g.get("id"))] = str(g.get("name", ""))
                for g in chunk:
                    _HELIX_GAMES.setdefault(g, "")
        except Exception as e:  # noqa: BLE001
            print(f"[helix] game names unavailable ({type(e).__name__})",
                  flush=True)
    return {str(i): _HELIX_GAMES.get(str(i), "") for i in ids or [] if i}


_HELIX_VIDEOS: dict[str, str] = {}


def helix_video_titles(ids) -> dict:
    """{video_id: broadcast title} for the VODs clips were cut from, cached
    for the run. The title is the STREAMER'S OWN line for that stream
    ("FNCS QUALIFIERS DAY 2 | !gfuel") — the context a stranger is missing
    and nobody on stream says: story backtest 9's best cut (Lacy, 78) was
    marked down because "a stranger never learns what the qualifier was".
    Best-effort: {} on any failure, never raises."""
    want = [str(i) for i in dict.fromkeys(ids or []) if i
            and str(i) not in _HELIX_VIDEOS]
    if want and _helix_creds():
        try:
            import requests
            for k in range(0, len(want), 100):
                chunk = want[k:k + 100]
                r = requests.get("https://api.twitch.tv/helix/videos",
                                 params=[("id", v) for v in chunk],
                                 headers=_helix_headers(), timeout=20)
                r.raise_for_status()
                for v in r.json().get("data", []):
                    _HELIX_VIDEOS[str(v.get("id"))] = \
                        str(v.get("title", ""))[:140]
                for v in chunk:
                    _HELIX_VIDEOS.setdefault(v, "")
        except Exception as e:  # noqa: BLE001
            print(f"[helix] stream titles unavailable ({type(e).__name__})",
                  flush=True)
    return {str(i): _HELIX_VIDEOS.get(str(i), "") for i in ids or [] if i}


def _note_name(c: dict, channel: str = "") -> None:
    """Twitch's own casing of a channel name, for titles
    (third_capture/names.py). Never raises."""
    try:
        from third_capture import names
        shown = str(c.get("broadcaster_name") or "")
        names.remember(channel or shown, shown)
    except Exception:  # noqa: BLE001
        pass


def _discover_helix(channel: str, top: int, hours: int = 24) -> list[dict]:
    import time
    import requests
    from datetime import datetime, timezone, timedelta
    bid = _helix_user_id(channel)
    if not bid:
        return []
    started = (datetime.now(timezone.utc) - timedelta(hours=hours)) \
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    r = requests.get("https://api.twitch.tv/helix/clips",
                     params={"broadcaster_id": bid, "started_at": started,
                             "first": max(top, 12)},
                     headers=_helix_headers(), timeout=20)
    r.raise_for_status()
    clips = []
    now = time.time()
    for c in r.json().get("data", [])[:top]:   # helix returns views desc
        _note_name(c, channel)
        created = datetime.fromisoformat(
            c["created_at"].replace("Z", "+00:00")).timestamp()
        clips.append({"url": c["url"], "views": int(c["view_count"]),
                      "duration": float(c.get("duration", 0)),
                      "title": c["title"], "channel": channel,
                      "platform": "twitch",
                      "age_h": max(0.05, (now - created) / 3600),
                      "vod_offset": c.get("vod_offset"),
                      "video_id": c.get("video_id"),
                      "game_id": c.get("game_id") or ""})
    return clips


def history(channel: str, *, years: float = 3.0, window_days: int = 90,
            top: int = 12) -> list[dict]:
    """A streamer's most-watched Twitch clips of EVERY quarter going back
    `years`, in discovery's own shape. The saga arm reads these: the
    story shorts that get millions of views ("Ray's Origin Story", "The
    History of SZA & Kai Cenat", "YourRAGE's Best Friend Betrayed Him")
    are told across months and years of streams, and discovery only ever
    reached back 90 days. Each chapter is a clip the audience already
    made big in its own quarter. [] without creds or on failure."""
    import time
    import requests
    from datetime import datetime, timezone, timedelta
    if not _helix_creds():
        return []
    bid = _helix_user_id(channel)
    if not bid:
        return []
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    end = datetime.now(timezone.utc)
    stop = end - timedelta(days=365.0 * years)
    out, now = [], time.time()
    while end > stop:
        start = end - timedelta(days=window_days)
        try:
            r = requests.get("https://api.twitch.tv/helix/clips",
                             params={"broadcaster_id": bid,
                                     "started_at": start.strftime(fmt),
                                     "ended_at": end.strftime(fmt),
                                     "first": min(max(top, 1), 100)},
                             headers=_helix_headers(), timeout=20)
            r.raise_for_status()
            data = r.json().get("data", [])
        except Exception as e:  # noqa: BLE001
            print(f"::warning::[helix] {channel} history "
                  f"{start:%Y-%m}: {type(e).__name__}", flush=True)
            data = []
        for c in data[:top]:
            _note_name(c)
            created = datetime.fromisoformat(
                c["created_at"].replace("Z", "+00:00")).timestamp()
            out.append({"url": c["url"], "views": int(c["view_count"]),
                        "duration": float(c.get("duration", 0)),
                        "title": c["title"], "channel": channel,
                        "platform": "twitch", "slug": c["id"],
                        "age_h": max(0.05, (now - created) / 3600),
                        "vod_offset": c.get("vod_offset"),
                        "video_id": c.get("video_id"),
                        "game_id": c.get("game_id") or ""})
        end = start
    return out


# Twitch's most-watched clips across a whole category for the week — the
# moments the platform itself watched most, from any streamer. Operator,
# 2026-10-13: "the clips are trash ... its the clips at their raw". The
# followed streamers' own top clips are often their least boring minute;
# a category's top clips are the week's real moments.
TOP_CATEGORIES = {"509658": "Just Chatting", "32982": "Grand Theft Auto V",
                  "509672": "IRL"}


def top_by_category(game_ids=None, *, days: int = 7,
                    top: int = 40) -> list[dict]:
    """The `top` most-viewed Twitch clips of the last `days` in each
    category, in discovery's own shape. [] without creds or on failure."""
    import time
    import requests
    from datetime import datetime, timezone, timedelta
    if not _helix_creds():
        return []
    started = (datetime.now(timezone.utc) - timedelta(days=days)) \
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    out, now = [], time.time()
    for gid in list(game_ids or TOP_CATEGORIES):
        try:
            r = requests.get("https://api.twitch.tv/helix/clips",
                             params={"game_id": str(gid),
                                     "started_at": started,
                                     "first": min(int(top), 100)},
                             headers=_helix_headers(), timeout=20)
            r.raise_for_status()
        except Exception as e:  # noqa: BLE001
            print(f"::warning::[helix] top clips for game {gid} failed "
                  f"({type(e).__name__})", flush=True)
            continue
        for c in r.json().get("data", [])[:top]:
            _note_name(c)
            created = datetime.fromisoformat(
                c["created_at"].replace("Z", "+00:00")).timestamp()
            out.append({"url": c["url"], "views": int(c["view_count"]),
                        "duration": float(c.get("duration", 0)),
                        "title": c["title"],
                        "channel": str(c.get("broadcaster_name",
                                             "")).lower(),
                        "platform": "twitch", "slug": c["id"],
                        "age_h": max(0.05, (now - created) / 3600),
                        "vod_offset": c.get("vod_offset"),
                        "video_id": c.get("video_id"),
                        "game_id": c.get("game_id") or "",
                        "category_top": TOP_CATEGORIES.get(str(gid),
                                                           str(gid))})
    return out


_GAME_IDS: dict = {}


def game_id(name: str) -> str | None:
    """Twitch's id for a category by its exact name (helix /games), or
    None without creds or when Twitch does not know it. Remembered for the
    run, so a game that launched after this code was written (GTA VI) is
    found by name instead of by a hard-coded id."""
    if name in _GAME_IDS:
        return _GAME_IDS[name]
    gid = None
    if _helix_creds():
        try:
            import requests
            r = requests.get("https://api.twitch.tv/helix/games",
                             params={"name": name},
                             headers=_helix_headers(), timeout=20)
            r.raise_for_status()
            data = r.json().get("data") or []
            gid = str(data[0]["id"]) if data else None
        except Exception as e:  # noqa: BLE001
            print(f"::warning::[helix] game id for {name!r} failed "
                  f"({type(e).__name__})", flush=True)
    _GAME_IDS[name] = gid
    return gid


def helix_clips(ids) -> list[dict]:
    """Twitch clips by id (slug), in discovery's own shape — the clips
    the internet picked (funnel/hot_clips.py) join the story pool with
    their VOD coordinates like any discovered clip. [] without creds."""
    import time
    import requests
    from datetime import datetime
    ids = [str(i) for i in ids if i][:100]
    if not ids or not _helix_creds():
        return []
    try:
        r = requests.get("https://api.twitch.tv/helix/clips",
                         params=[("id", i) for i in ids],
                         headers=_helix_headers(), timeout=20)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[helix] clips by id failed ({type(e).__name__})",
              flush=True)
        return []
    out, now = [], time.time()
    for c in r.json().get("data", []):
        _note_name(c)
        created = datetime.fromisoformat(
            c["created_at"].replace("Z", "+00:00")).timestamp()
        out.append({"url": c["url"], "views": int(c["view_count"]),
                    "duration": float(c.get("duration", 0)),
                    "title": c["title"],
                    "channel": str(c.get("broadcaster_name", "")).lower(),
                    "platform": "twitch", "slug": c["id"],
                    "age_h": max(0.05, (now - created) / 3600),
                    "vod_offset": c.get("vod_offset"),
                    "video_id": c.get("video_id"),
                    "game_id": c.get("game_id") or ""})
    return out


def maybe_vod_window(clip: dict, work: Path, *, before: float = 60.0,
                     after: float = 60.0) -> dict | None:
    """VOD context expansion (STORY_DIRECTOR_PLAYBOOK §6): a Twitch clip
    often starts after the setup or ends before the reaction. When helix
    gave us the source VOD id + offset, pull the surrounding window so the
    story director can recover the missing context. Returns
    {"path", "vod_start_s", "clip_offset_s"} or None (sub-only VODs,
    deleted VODs, non-helix sources) — callers must REJECT a story whose
    essential context can't be recovered, never invent it."""
    vid = clip.get("video_id")
    off = clip.get("vod_offset")
    if not vid or off is None:
        return None
    try:
        start = max(0.0, float(off) - before)
        end = float(off) + float(clip.get("duration") or 30.0) + after
        work = Path(work)
        work.mkdir(parents=True, exist_ok=True)
        stem = f"vod_{vid}_{int(start)}_{int(end)}"
        out = work / f"{stem}.mp4"
        # STREAM COPY, not a re-encode. `--force-keyframes-at-cuts` plus
        # `--recode-video` re-encoded every expanded window on a 2-core
        # runner and ran into the 300s timeout (story backtest 2026-10-07:
        # `TimeoutExpired`, twice on one video) — so the stories that most
        # needed the setup or payoff around a clip never got it. A copy
        # snaps the start to the keyframe before `start` (Twitch: every 2s);
        # the director plans from this FILE's own transcript, so its cuts
        # stay exact and only `vod_start_s` is approximate.
        if not out.exists():
            t = time.monotonic()
            _ytdlp(["--download-sections", f"*{start:.0f}-{end:.0f}",
                    "-f", "b[height<=720]/b",
                    "-o", str(out), "--remux-video", "mp4",
                    f"https://www.twitch.tv/videos/{vid}"],
                   timeout=_VOD_TIMEOUT)
            print(f"[vod] expanded video {vid} {start:.0f}-{end:.0f}s "
                  f"in {time.monotonic() - t:.0f}s", flush=True)
        if not out.exists() or out.stat().st_size < 10_000:
            return None
        return {"path": str(out), "vod_start_s": start,
                "clip_offset_s": float(off) - start}
    except Exception as e:  # noqa: BLE001
        print(f"[vod] expansion failed for video {vid} "
              f"({type(e).__name__}) — context unrecoverable", flush=True)
        return None


def maybe_vod_segment(video_id: str, start: float, end: float,
                      work: Path) -> Path | None:
    """One stretch of a broadcast as its own file, or None. The moment
    story's BEFORE and AFTER (storyline.find_moments): what led up to the
    clip and what came of it, each a source the director can cut from.
    Same stream copy and timeout as `maybe_vod_window`; never raises."""
    if not video_id or end - start < 5:
        return None
    try:
        start = max(0.0, float(start))
        work = Path(work)
        work.mkdir(parents=True, exist_ok=True)
        out = work / f"vodseg_{video_id}_{int(start)}_{int(end)}.mp4"
        if not out.exists():
            t = time.monotonic()
            _ytdlp(["--download-sections", f"*{start:.0f}-{end:.0f}",
                    "-f", "b[height<=720]/b",
                    "-o", str(out), "--remux-video", "mp4",
                    f"https://www.twitch.tv/videos/{video_id}"],
                   timeout=_VOD_TIMEOUT)
            print(f"[vod] segment {video_id} {start:.0f}-{end:.0f}s "
                  f"in {time.monotonic() - t:.0f}s", flush=True)
        if not out.exists() or out.stat().st_size < 10_000:
            return None
        return out
    except Exception as e:  # noqa: BLE001
        print(f"[vod] segment failed for video {video_id} "
              f"({type(e).__name__})", flush=True)
        return None


# Kick and Rumble sit behind bot protection; yt-dlp's TLS impersonation
# (curl_cffi) gets through from clean egress (e.g. CI runners). Twitch
# needs nothing.
def _needs_impersonation(platform_or_url: str) -> bool:
    return any(s in platform_or_url for s in ("kick", "rumble"))


def _ytdlp(args: list[str], *, impersonate: bool = False,
           timeout: int = _RUN_TIMEOUT) -> str:
    cmd = ["yt-dlp"] + (["--impersonate", "chrome"] if impersonate else [])
    return _run(cmd + args, timeout=timeout)


def _discover_kick(channel: str, top: int, range_: str) -> list[dict]:
    """Kick has NO working yt-dlp channel-clips extractor — kick.com/<ch>/
    clips misroutes to the live-stream extractor (`kick:live`) and dies, so
    the old path returned nothing on every run. Hit Kick's public clips API
    directly with the same TLS impersonation yt-dlp uses for single Kick
    clips (curl_cffi chrome), and hand the resulting clip PAGE urls to the
    normal download() path (yt-dlp's KickClipIE handles those). Best-effort:
    returns [] on any failure so a Kick outage never blocks the run."""
    from datetime import datetime, timezone
    period = {"24hr": "day", "7d": "week", "30d": "month"}.get(range_, "day")
    url = (f"https://kick.com/api/v2/channels/{channel}/clips"
           f"?sort=view&time={period}")
    try:
        from curl_cffi import requests as _creq
        r = _creq.get(url, impersonate="chrome", timeout=25)
        if r.status_code != 200:
            print(f"::warning::[kick] {channel}: HTTP {r.status_code}",
                  flush=True)
            return []
        items = r.json().get("clips") or r.json().get("data") or []
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[kick] {channel}: {type(e).__name__} {e}",
              flush=True)
        return []
    out = []
    for c in items:
        cid = str(c.get("id") or "")
        if not cid:
            continue
        views = int(c.get("view_count") or c.get("views") or 0)
        dur = float(c.get("duration") or 0)
        title = (str(c.get("title") or "").strip() or f"{channel} clip")
        # exact age → real velocity (like Helix), when the API gives it
        age_h = None
        created = c.get("created_at") or c.get("clipped_at")
        if created:
            try:
                dt = datetime.fromisoformat(
                    str(created).replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                age_h = max(0.5, (datetime.now(timezone.utc) - dt)
                            .total_seconds() / 3600.0)
            except (ValueError, TypeError):
                pass
        d = {"url": f"https://kick.com/{channel}/clips/{cid}",
             "views": views, "duration": dur, "title": title,
             "channel": channel, "platform": "kick"}
        if age_h is not None:
            d["age_h"] = round(age_h, 2)
        out.append(d)
    if not out:
        # Kick's failure was SILENT: a 200 that parsed to zero clips
        # returned [] with no log line at all, which is worse than
        # Rumble's loud one — 0 of 168 posted videos have ever come from
        # Kick and nothing in the logs said why. Say it.
        print(f"::warning::[kick] {channel}: API responded but yielded 0 "
              f"clips — adapter or response shape may have drifted",
              flush=True)
    return out[:top]


def credit_label(platform: str, channel: str) -> str:
    return {"twitch": f"twitch.tv/{channel}",
            "kick": f"kick.com/{channel}",
            "rumble": f"rumble.com/c/{channel}"}[platform]


def discover(platform: str, channel: str, *, top: int = 8,
             range_: str = "24hr") -> list[dict]:
    """Top clips for a channel, best-first. No API keys on any platform.
    twitch: clips page sorted by views in the window. kick: the channel's
    clips page (site-ranked). rumble: latest channel uploads filtered to
    clip-length (<=2min) — rumble has no clip system, streamers post
    short highlights as videos."""
    if platform == "twitch":
        if _helix_creds():
            try:
                hours = {"24hr": 24, "7d": 168, "30d": 720,
                         "90d": 2160}.get(range_, 24)
                return _discover_helix(channel, top, hours=hours)
            except Exception as e:  # noqa: BLE001 — fall back to yt-dlp
                print(f"[helix] {channel}: {e} — falling back to yt-dlp",
                      flush=True)
        url = (f"https://www.twitch.tv/{channel}/clips"
               f"?filter=clips&range={range_}")
    elif platform == "kick":
        # Kick has no yt-dlp channel-clips extractor — use the API adapter.
        return _discover_kick(channel, top, range_)
    elif platform == "rumble":
        # Rumble has no clip system; streamers post highlights as short
        # videos on their channel. The handle can live under /c/ (brand
        # channel) OR /user/ (user page) — try both, first that yields wins.
        rumble_urls = [f"https://rumble.com/c/{channel}",
                       f"https://rumble.com/user/{channel}"]
        for i, ru in enumerate(rumble_urls):
            try:
                return _discover_ytdlp(ru, channel, "rumble", top)
            except Exception as e:  # noqa: BLE001
                # Surface yt-dlp's OWN message. _run merges stderr into
                # e.output, and both this handler and run_third's used to
                # print only the exception TYPE — so "CalledProcessError"
                # was the entire diagnosis available for days. The string
                # that explains the failure (e.g. "HTTP Error 403:
                # Forbidden") was captured and then discarded.
                detail = (getattr(e, "output", "") or "").strip()
                detail = detail.splitlines()[-1][:200] if detail else ""
                if i == len(rumble_urls) - 1:
                    if detail:
                        print(f"[rumble] {channel}: {ru} failed — {detail}",
                              flush=True)
                    raise
                print(f"[rumble] {channel}: {ru} failed "
                      f"({type(e).__name__}) {detail} — trying next form",
                      flush=True)
    else:
        raise ValueError(f"unknown platform {platform!r}")
    return _discover_ytdlp(url, channel, platform, top)


def _discover_ytdlp(url: str, channel: str, platform: str,
                    top: int) -> list[dict]:
    """Flat-playlist scrape of a channel/clips page via yt-dlp (Twitch
    non-Helix + Rumble). Kick/Rumble get TLS impersonation."""
    out = _ytdlp(
        ["--flat-playlist", "--playlist-items", f"1-{max(top, 12)}",
         "--print", "%(url)s\t%(view_count|0)s\t%(duration|0)s\t%(title)s",
         url],
        impersonate=_needs_impersonation(platform))
    clips = []
    for line in out.strip().splitlines():
        try:
            u, views, dur, title = line.split("\t", 3)
        except ValueError:
            continue
        dur = float(dur or 0)
        # Rumble's channel extractor yields bare url_result entries, so
        # under --flat-playlist duration renders as 0 for EVERY row. The
        # old `dur == 0` drop therefore discarded the entire page — a
        # second bug stacked under the 403, which would have kept Rumble
        # at zero results even if the bot-wall were solved. Unknown
        # duration is now let through (the preflight + content gate judge
        # the actual file); only a known-too-long video is dropped.
        if platform == "rumble" and dur > 120:
            continue                      # VODs/streams, not clip-length
        clips.append({"url": u, "views": int(float(views or 0)),
                      "duration": dur, "title": title,
                      "channel": channel, "platform": platform})
    return clips[:top]


# ---------- 2. download ----------

def download(url: str, work: Path, *, max_s: float | None = None) -> dict:
    """yt-dlp the clip at `url` (any platform it supports). `max_s` refuses
    a longer video BEFORE downloading it: a story's other side can be a
    forty-minute YouTube upload, and only a clip-length source is footage
    a story can cut from (ValueError)."""
    work.mkdir(parents=True, exist_ok=True)
    # per-clip filenames — a shared name collides when several packages
    # run in one invocation (and --print-to-file APPENDS across runs)
    stem = f"raw_{hashlib.sha1(url.encode()).hexdigest()[:10]}"
    raw = work / f"{stem}.mp4"
    meta = work / f"{stem}.meta"
    meta.unlink(missing_ok=True)
    try:
        _ytdlp(["-q", "--force-overwrites",
            "-o", str(work / (stem + ".%(ext)s")),
                "--recode-video", "mp4",
                "--print-to-file",
                "%(id)s\t%(title)s\t%(uploader)s\t%(view_count|0)s\t%(duration)s",
                str(meta)]
               + (["--match-filter", f"duration<=?{int(max_s)}"] if max_s else [])
               + [url],
               impersonate=_needs_impersonation(url))
    except subprocess.CalledProcessError:
        # YouTube refuses yt-dlp from a datacenter ("not a bot"); the same
        # video through a public converter (operator, 2026-10-11).
        from funnel import yt_convert
        if not yt_convert.video_id(url):
            raise
        got = yt_convert.fetch(url, raw, max_s=max_s)
        if not got:
            raise
        got.pop("via", None)
        return got
    if max_s and not meta.exists():
        raise ValueError(f"longer than {int(max_s)}s")
    cid, title, clipper, views, dur = \
        meta.read_text().strip().splitlines()[-1].split("\t")
    return {"path": raw, "clip_id": cid, "title": title,
            "clipper": clipper, "views": _num(views),
            "duration": float(_num(dur, float)), "url": url}


def _num(v, kind=int):
    """yt-dlp prints "NA" for a field a site does not report (an X post
    has no view count)."""
    try:
        return kind(float(v))
    except (TypeError, ValueError):
        return kind(0)


# ---------- 3. captions ----------

_JUNK = re.compile(r"^[\W_]+$|♪|^\[.*\]$|^\(.*\)$")


def _transcript_cache_path(video: Path, model_name: str) -> Path | None:
    """Content-addressed transcript cache key: sha1 of the media bytes +
    model name, under cache/ (gitignored; persisted by actions/cache).
    Whisper-small on CPU costs 30-60s per clip and a story build transcribes
    every beat — the same clip re-picked across runs (or reused as a story
    member) should never pay that twice. None on any hashing error (cache
    silently disabled for that call)."""
    try:
        h = hashlib.sha1()
        with open(video, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return (REPO / "cache" / "transcripts"
                / f"{h.hexdigest()[:24]}-{model_name}.json")
    except Exception:  # noqa: BLE001
        return None


_WHISPER: dict = {}


# THE EARS. Whisper-small on CPU hears a streamer over game audio as
# "what do you to fucking do it? Hold on wait?" — backtest 15's critic docked
# cut after cut for garbled lines the viewer would have understood, the
# director chose its seconds from those words, and the burned captions
# showed them. THIRD_ASR=groq sends the audio to Groq's large-v3-turbo
# (free tier, seconds per clip) and falls back to the local model on any
# failure; a 429 rests it for the run.
GROQ_ASR_MODEL = "whisper-large-v3-turbo"
GROQ_ASR_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
_GROQ_ASR_DOWN = {"until": 0.0}


def _groq_words(video: Path) -> list[dict] | None:
    """Word timestamps from Groq's large Whisper, or None (caller falls
    back). Same filters as the local path: segments Whisper calls
    no-speech are dropped, junk tokens skipped."""
    import os
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if (os.environ.get("THIRD_ASR", "").lower() != "groq" or not key
            or time.time() < _GROQ_ASR_DOWN["until"]):
        return None
    try:
        import requests
        with tempfile.TemporaryDirectory() as td:
            aud = Path(td) / "a.mp3"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video),
                            "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k",
                            str(aud)], check=True, timeout=300)
            if aud.stat().st_size > 24 * 1024 * 1024:
                return None
            with open(aud, "rb") as f:
                r = requests.post(
                    GROQ_ASR_URL, headers={"Authorization": f"Bearer {key}"},
                    files={"file": ("a.mp3", f, "audio/mpeg")},
                    data=[("model", GROQ_ASR_MODEL), ("language", "en"),
                          ("response_format", "verbose_json"),
                          ("timestamp_granularities[]", "word"),
                          ("timestamp_granularities[]", "segment")],
                    timeout=120)
        if r.status_code == 429:
            _GROQ_ASR_DOWN["until"] = time.time() + 600
            print("::warning::[asr] groq 429 — local whisper for 10 min",
                  flush=True)
            return None
        r.raise_for_status()
        return groq_words_from(r.json())
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[asr] groq failed ({type(e).__name__}) — local "
              f"whisper", flush=True)
        return None


def groq_words_from(res: dict) -> list[dict]:
    """Groq's verbose_json -> [{w, s, e}], minus words inside a segment
    Whisper marked as no speech (the local path's 0.66 rule)."""
    quiet = [(float(sg.get("start", 0)), float(sg.get("end", 0)))
             for sg in res.get("segments") or []
             if float(sg.get("no_speech_prob", 0) or 0) > 0.66]
    out = []
    for w in res.get("words") or []:
        token = str(w.get("word", "")).strip()
        s, e = float(w.get("start", 0)), float(w.get("end", 0))
        if not token or _JUNK.match(token):
            continue
        if any(a <= (s + e) / 2 <= b for a, b in quiet):
            continue
        out.append({"w": token, "s": s, "e": e})
    return out


def _ocr_text(img: Path) -> str:
    """Letters tesseract reads in a frame, lowercased and run together, so
    a word glued to its neighbour ("SOMEBODYSTOLE") still matches."""
    return _letters(img)


def _letters(img: Path) -> str:
    out = []
    for psm in ("11", "6"):
        r = subprocess.run(["tesseract", str(img), "-", "--psm", psm],
                           capture_output=True, text=True, timeout=60)
        out.append(re.sub(r"[^a-z]", "", (r.stdout or "").lower()))
    return " ".join(out)


def _ocr_as_is(img: Path) -> str:
    """`_ocr_text` of a frame nothing was filtered out of (the second read
    `own_captions` gives a frame whose white pixels showed no caption)."""
    return _letters(img)


def own_captions(video: Path, words: list[dict], samples: int = 8) -> bool:
    """Does the video ALREADY show what is said, as text on screen?

    Operator, 2026-10-09: *"don't put captions over the captions of the
    video. Like, you can't read either of them then"*. Plenty of streamers
    run live captions. A frame is read (tesseract, white pixels only) while someone is
    talking, and the words the transcript says within a second and a half
    are looked for in it: two found is a caption, a game's
    HUD never matches speech. Two such frames, and at least 40% of those
    read, says the video captions itself. No tesseract -> False (the old
    behaviour)."""
    import shutil
    if not shutil.which("tesseract") or not words:
        return False
    spoken = [w for w in words if len(re.sub(r"[^a-z']", "",
                                             str(w["w"]).lower())) >= 3]
    if len(spoken) < 4:
        return False
    step = max(1, len(spoken) // samples)
    times = [float(spoken[i]["s"]) + 0.15
             for i in range(0, len(spoken), step)][:samples]
    hits = read = 0
    with tempfile.TemporaryDirectory() as td:
        for k, t in enumerate(times):
            fr = Path(td) / f"f{k}.png"
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                     "-i", str(video), "-frames:v", "1",
                     # captions are WHITE: keep only near-white pixels, as
                     # black text on white, so busy footage drops out
                     # 2.5x: a stream's captions are often SMALL (a
                     # reaction's purple-bar captions at ~20px tall)
                     "-vf", "crop=iw:ih*0.7:0:ih*0.3,scale=iw*2.5:-2,"
                     "format=gray,lut=y='if(gt(val\\,215)\\,0\\,255)'",
                     str(fr)], check=True, timeout=60)
                seen = _ocr_text(fr)
            except Exception:  # noqa: BLE001
                continue
            read += 1
            seq = [re.sub(r"[^a-z]", "", str(w["w"]).lower())
                   for w in words if abs(float(w["s"]) - t) <= 1.5]
            near = set(seq)
            # two words a HUD never says, or two SPOKEN IN A ROW read
            # together ("ohmygod", "thatpoorman"): short captions are
            # mostly short words
            pairs = {a + b for a, b in zip(seq, seq[1:])
                     if a and b and len(a + b) >= 6}

            def shows(text: str) -> bool:
                return (sum(1 for n in near if len(n) >= 4 and n in text)
                        >= 2 or any(p in text for p in pairs))

            if shows(seen):
                hits += 1
                continue
            # ...AND CAPTIONS THAT ARE NOT WHITE (the judge, 2026-12-21,
            # of a Kevin Durant repost with black words on a yellow box:
            # "our line covers the source's subtitles through the whole
            # video, and it is a re-upload of another channel's edit";
            # this read 0/8 on it). The same frame as it is, read again:
            # the test is still the words being said, which no scorebug
            # shows.
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                     "-i", str(video), "-frames:v", "1",
                     "-vf", "crop=iw:ih*0.7:0:ih*0.3,scale=iw*2.5:-2,"
                     "format=gray", str(fr)], check=True, timeout=60)
                if shows(_ocr_as_is(fr)):
                    hits += 1
            except Exception:  # noqa: BLE001
                pass
    print(f"[edit] own captions: {hits}/{read} frames show the words said",
          flush=True)
    # word-by-word captions (two or three words at a time, a yellow word
    # among white) read in only 2 of 8 frames on the Anne Hathaway repost
    # (2026-10-22) and our captions went on top of them: two frames each
    # showing two words just said is no accident, a HUD never says them
    return hits >= 2 and hits >= 0.25 * max(1, read)


def _ocr_words(img: Path) -> list[str]:
    """Words tesseract reads in a picture with confidence (>= 70), letters
    only, 3+ long: what a person would read as text, not the noise a
    textured shirt or a crowd gives it."""
    out = []
    try:
        r = subprocess.run(["tesseract", str(img), "-", "--psm", "11",
                            "tsv"], capture_output=True, text=True,
                           timeout=60)
    except Exception:  # noqa: BLE001
        return out
    for row in (r.stdout or "").splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12:
            continue
        try:
            conf = float(cols[10])
        except ValueError:
            continue
        word = re.sub(r"[^A-Za-z]", "", cols[11])
        if conf >= 70 and len(word) >= 3:
            out.append(word.lower())
    return out



def _ocr_blocks(img: Path) -> list[list[str]]:
    """The confident words tesseract reads in a picture, grouped by the
    block of text it found them in: a sentence someone typed is one block,
    a wall of sponsor logos is a dozen blocks of a word each."""
    by: dict[str, list[str]] = {}
    try:
        r = subprocess.run(["tesseract", str(img), "-", "--psm", "11",
                            "tsv"], capture_output=True, text=True,
                           timeout=60)
    except Exception:  # noqa: BLE001
        return []
    for row in (r.stdout or "").splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12:
            continue
        try:
            conf = float(cols[10])
        except ValueError:
            continue
        word = re.sub(r"[^A-Za-z]", "", cols[11])
        if conf >= 70 and len(word) >= 3:
            by.setdefault(cols[2], []).append(word.lower())
    return list(by.values())


#: A creator's TITLE BOX: one block of at least TITLE_WORDS words, the
#: same words in TITLE_SHARE of TITLE_FRAMES frames spread over the whole
#: video, in its top TITLE_TOP (a broadcast's lower third and score bug
#: sit under that, and change).
TITLE_FRAMES = 8
TITLE_WORDS = 4
TITLE_SHARE = 0.8
TITLE_TOP = 0.55


def _white_only(img: Path) -> Path:
    """`img` with only its near-white pixels kept, as black on white, in a
    file beside it; `img` itself when that cannot be made."""
    out = img.with_name(img.stem + "_w.png")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(img), "-vf",
             "format=gray,lut=y='if(gt(val\\,215)\\,0\\,255)'",
             str(out)], check=True, timeout=60)
        return out
    except Exception:  # noqa: BLE001
        return img


def title_box(video: Path, read=None, grab=None, white=None) -> list[str]:
    """The words of a title someone typed over this video, or [] (the
    judge, 2026-12-21: "a reupload of another account's finished edit,
    with their caption box burned into every frame", found only after the
    post had been authored, cut, given footage and rendered twice; a
    title box says nothing that is spoken, so `own_captions` never sees
    it). One sentence that sits in the same place from the first second
    to the last is not the broadcast's. No tesseract, or a video that
    cannot be read -> []."""
    import shutil
    if read is None:
        if not shutil.which("tesseract"):
            return []
        read = _ocr_blocks
        white = white or _white_only
    try:
        if grab is None:
            dur = float(subprocess.check_output(
                ["ffprobe", "-v", "quiet", "-show_entries",
                 "format=duration", "-of", "csv=p=0", str(video)],
                text=True, timeout=30).strip())
            if dur < 4:
                return []
            td = tempfile.mkdtemp(prefix="titlebox_")

            def grab(k: int) -> Path:
                fr = Path(td) / f"t{k}.png"
                t = dur * (k + 0.5) / TITLE_FRAMES
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                     "-i", str(video), "-frames:v", "1", "-vf",
                     f"crop=iw:ih*{TITLE_TOP}:0:0,scale=iw*2:-2",
                     str(fr)], check=True, timeout=60)
                return fr
        seen: list[list[set]] = []
        for k in range(TITLE_FRAMES):
            try:
                fr = grab(k)
                blocks = [set(b) for b in read(fr)]
                # ...AND AS ITS WHITE PIXELS ALONE: a title typed over the
                # footage itself, white with a black outline, is how most
                # reposts are titled, and read as it is the picture behind
                # the letters hides them (measured 2026-12-21 on such a
                # line: nothing read plain, every word read this way)
                if white is not None:
                    blocks += [set(b) for b in read(white(fr))]
                seen.append(blocks)
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        return []
    if len(seen) < TITLE_FRAMES - 2:
        return []
    need = TITLE_SHARE * len(seen)
    for blocks in seen[:2]:
        for block in blocks:
            if len(block) < TITLE_WORDS:
                continue
            # the words of this block that some ONE block of each other
            # frame also holds
            held = {w: 0 for w in block}
            for other in seen:
                best = max((block & b for b in other), key=len,
                           default=set())
                for w in best:
                    held[w] += 1
            stays = sorted(w for w, n in held.items() if n >= need)
            if len(stays) >= TITLE_WORDS:
                print(f"[edit] title box: {' '.join(stays)!r} is on "
                      f"screen the whole video", flush=True)
                return stays
    return []


def _has_text(words: list[str]) -> bool:
    return len(words) >= 2 and any(len(w) >= 4 for w in words)


#: A band is TAKEN by text read in at least this many sampled frames...
TEXT_FRAMES = 2
#: ...and this share of them. It was a third: a lower third or a scorebug
#: that is up for five seconds of a thirty second cut never reached it,
#: and the line was printed over it for those five seconds.
TEXT_SHARE = 1 / 6
#: An edge that sits on the same pixel in this share of the sampled frames
#: is a graphic burned into the footage (a scorebug, a logo bar, a lower
#: third's box), not the picture: the picture moves between samples.
GRAPHIC_PERSIST = 0.7
#: A band with this share of its pixels (where our text would go) on such
#: edges has a graphic in it.
GRAPHIC_MIN = 0.02
#: ...and this many times the share of the usual strip of the frame that
#: never moves (the median of twelve strips, top to bottom).
GRAPHIC_STANDS_OUT = 2.5
#: Brightness step between neighbouring pixels that counts as an edge.
GRAPHIC_EDGE = 28
#: How far a pixel's brightness may wander (standard deviation across the
#: frames) and still be the same drawn pixel.
GRAPHIC_STILL = 14
#: Frames needed before "it never moves" means anything.
GRAPHIC_FRAMES = 4
#: A face under our text in this share of the frames is a face we cover.
FACE_SHARE = 1 / 3
#: Words that CHANGE from frame to frame in one band, in this many frames,
#: are the footage's own captions or subtitles, whatever they say and in
#: whatever language (`own_captions` only knows captions that match our
#: English transcript, in white).
CAPTION_FRAMES = 3
#: Two reads share a word when one holds at least this many letters of it.
SAME_WORD = 4


def _same_words(a, b) -> bool:
    """Two frames' reads are the same sign read twice: at least half the
    long words of the shorter read are (or are inside, or hold) a word of
    the other. One shared "about" between two captions is not that."""
    la = [x for x in a if len(x) >= SAME_WORD]
    lb = [y for y in b if len(y) >= SAME_WORD]
    if not la or not lb:
        return False
    small, big = (la, lb) if len(la) <= len(lb) else (lb, la)
    hit = sum(1 for x in small if any(x in y or y in x for y in big))
    return hit * 2 >= len(small)


def changing_words(reads: list) -> int:
    """How many of the frames' reads are DIFFERENT words from each other.
    A sponsor wall behind a hand-held close-up reads "adventhealth",
    "advent", "tHealth" as the camera moves: three reads that are not
    equal, and one sign (Bucky Irving, 2026-12-21: no word captions, and
    the judge asked for them three times). Captions say new words."""
    kept: list = []
    for r in reads:
        r = {str(w).lower() for w in r}
        if not any(_same_words(r, k) for k in kept):
            kept.append(r)
    return len(kept)


#: The band between the top zones and the word captions, read for the
#: footage's own captions (a repost captions itself mid-frame).
MIDDLE_BAND = (560, 520)        # (y, height) on the 1080x1920 picture

#: OUR LINE IS NEVER ON A FACE (the judge, sports dry run 2026-12-15, of
#: a Trent Williams press conference held at 79 and 78: "our text covers
#: his eyes for most of the clip", "our top line sits across his eyes").
#: Three things put it there:
#:   * a face was counted under the line only from a third of the way down
#:     its box and only when a quarter of it was covered, so a line across
#:     the EYES of a head in the top of the frame measured as clear;
#:   * a 2% "graphic that never moves" in the bottom third (a mic flag on
#:     a locked-off shot) sent the line up onto the head, and so did a
#:     judge's repair note, with no measurement at all;
#:   * with a face in every zone it took the zone with the fewest FRAMES
#:     of face (13/15 against 14/15: the top, across his eyes).
#: A face box (Haar: brow to chin) counts from EYES_AT of the way down it
#: (the top of the brow alone is a hairline, not a face covered)...
EYES_AT = 0.1
#: ...when the line's band reaches this share of the face's height past
#: that: a fifth of the way into the box, where the eyes begin.
FACE_REACH = 0.1
#: Our line's box may cover this share of itself in face and count as clear.
FACE_CLEAR = 0.01
#: The lowest the bottom of our line may sit: under it is the app's own
#: title and buttons.
LINE_LOW = 1640
#: The highest its top may sit (the status bar).
LINE_HIGH = 120
#: Half the height of the band the word captions pop in, around SPEECH_Y.
SPEECH_HALF = 90
#: A TALKING HEAD the face finder cannot see (a cap and glasses: the Trent
#: Williams cut had no face in its shot plan either) still has a head, and
#: in a tight 9:16 crop it is here: (x, y, w, h) on the 1080x1920 picture.
#: Used only when the caller says the cut is a talking head and no face
#: was found in any frame.
PRESUMED_HEAD = (300, 200, 480, 600)

#: The last line_spot() read, for the ledger and for tests.
LAST_SPOT: dict = {}
#: The faces of its frames, [[(x, y, w, h), ...], ...]: `least_face` can be
#: asked again (a shorter line) without reading the cut twice.
LAST_FACES: list = []


def _faces(img: Path) -> list[tuple]:
    """Faces in a picture, as (x, y, w, h) boxes; [] without cv2 or the
    cascade. Best effort: it only ever ADDS a reason to move the line."""
    try:
        import cv2
        from third_capture.shot_plan import MODELS_DIR
        cc = cv2.CascadeClassifier(
            str(MODELS_DIR / "haarcascade_frontalface_default.xml"))
        gray = cv2.imread(str(img), cv2.IMREAD_GRAYSCALE)
        if gray is None or cc.empty():
            return []
        k = 540 / gray.shape[1]
        small = cv2.resize(gray, None, fx=k, fy=k)
        return [tuple(int(v / k) for v in f) for f in cc.detectMultiScale(
            small, scaleFactor=1.15, minNeighbors=6, minSize=(60, 60))]
    except Exception:  # noqa: BLE001
        return []


def static_graphics(frames: list, boxes: dict) -> dict:
    """{name: share} of each box's pixels that sit on an edge which never
    moves: the cheap read of a scorebug, a logo bar or a lower third's
    plate, none of which tesseract reads as words ("KC 21  BUF 17  2:13").

    `frames` are same-sized greyscale arrays of the FINAL picture, sampled
    across the whole cut; `boxes` are (x0, y0, x1, y1) in their pixels. An
    edge is a brightness step (`GRAPHIC_EDGE`); it is a graphic when it is
    on the same pixel in `GRAPHIC_PERSIST` of the frames and that pixel
    holds its brightness (`GRAPHIC_STILL`). The picture's own edges move
    between samples, and the blur fill has none. Fewer than
    `GRAPHIC_FRAMES` frames, or no numpy: every share is 0."""
    out = {k: 0.0 for k in boxes}
    try:
        import numpy as np
        if len(frames) < GRAPHIC_FRAMES:
            return out
        st = np.stack([np.asarray(f, dtype=np.int16) for f in frames])
        gx = np.abs(np.diff(st, axis=2))[:, :-1, :]
        gy = np.abs(np.diff(st, axis=1))[:, :, :-1]
        edge = np.maximum(gx, gy) >= GRAPHIC_EDGE
        # ...and the pixel itself holds still: grass, a crowd and a net
        # have an edge on every pixel of every frame, never the same one
        still = (st.std(axis=0) <= GRAPHIC_STILL)[:-1, :-1]
        persist = (edge.mean(axis=0) >= GRAPHIC_PERSIST) & still
        for k, (x0, y0, x1, y1) in boxes.items():
            part = persist[max(0, y0):max(0, y1), max(0, x0):max(0, x1)]
            out[k] = float(part.mean()) if part.size else 0.0
    except Exception:  # noqa: BLE001
        return {k: 0.0 for k in boxes}
    return out


def face_cover(face_frames: list, x0: int, y0: int, x1: int, y1: int) -> float:
    """How much of the box (x0, y0)-(x1, y1) sits on a face, 0..1+: the
    mean over the frames of the share of the box under a face box, the
    band of the EYES counted twice (a line across the eyes is the worst
    place it can be)."""
    area = max(1, (x1 - x0) * (y1 - y0))
    if not face_frames:
        return 0.0
    total = 0.0
    for found in face_frames:
        for fx, fy, fw, fh in found:
            w = min(fx + fw, x1) - max(fx, x0)
            if w <= 0:
                continue
            h = min(fy + fh, y1) - max(fy, y0)
            eyes = (min(fy + fh * 0.55, y1) - max(fy + fh * 0.2, y0))
            total += (max(0, h) + max(0, eyes)) * w / area
    return total / len(face_frames)


def least_face(face_frames: list, line_h: int, line_w: int | None = None,
               skip: list | None = None, graphic=None) -> tuple:
    """(y, cover): where the line's top goes to cover the LEAST face, and
    how much of the line is then on one (`face_cover`).

    Every 20 pixels from `LINE_HIGH` down to where the line still ends
    above `LINE_LOW` is tried, less the (y0, y1) bands in `skip` (the word
    captions, a zone with the footage's own text in it). `graphic(y)`, when
    given, is the share of the band at y on a graphic that never moves: it
    breaks a tie between two places equally clear of faces. Remaining ties
    go to the place nearest the bottom third. In a tight talking head that
    is the strip under the chin. Nothing allowed: the bottom third."""
    from third_capture import caption_line as cl
    w = min(CANVAS_W, int(line_w or CANVAS_W))
    x0, x1 = (CANVAS_W - w) // 2, (CANVAS_W + w) // 2
    best = None
    for y in range(LINE_HIGH, max(LINE_HIGH, LINE_LOW - line_h) + 1, 20):
        if any(y < b and y + line_h > a for a, b in skip or []):
            continue
        fc = face_cover(face_frames, x0, y, x1, y + line_h)
        key = (round(fc, 2),
               round(graphic(y) / GRAPHIC_MIN) if graphic else 0,
               abs(y - cl.LINE_Y))
        if best is None or key < best[0]:
            best = (key, y, fc)
    if best is None:
        return cl.LINE_Y, face_cover(face_frames, x0, cl.LINE_Y, x1,
                                     cl.LINE_Y + line_h)
    return best[1], best[2]


def subject_box(src: Path, picture_vf: str, t0: float, t1: float,
                head: bool = False, samples: int = 3) -> tuple | None:
    """(x0, y0, x1, y1) on the final 1080x1920 picture of the face(s) on
    screen from t0 to t1: what a punch-in there must keep in frame
    (`moves.aim`). Every face at least half as tall as the biggest one, in
    each of `samples` frames, so someone who leans or a second person is
    inside it. None when no face is found; a talking head (`head`) is then
    presumed where a tight crop puts it (`PRESUMED_HEAD`). Never raises."""
    boxes = []
    try:
        with tempfile.TemporaryDirectory() as td:
            for k in range(samples):
                t = max(0.0, t0 + (t1 - t0) * k / max(1, samples - 1))
                fr = Path(td) / f"s{k}.png"
                try:
                    _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                          "-i", str(src), "-filter_complex", picture_vf,
                          "-map", "[vout]", "-frames:v", "1", str(fr)],
                         timeout=60)
                except Exception:  # noqa: BLE001
                    continue
                found = [tuple(f) for f in _faces(fr)]
                tall = max((f[3] for f in found), default=0)
                boxes += [f for f in found if f[3] >= 0.5 * tall]
    except Exception:  # noqa: BLE001
        boxes = []
    if not boxes and head:
        boxes = [PRESUMED_HEAD]
    if not boxes:
        return None
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes))


def _spot_times(dur: float, samples: int,
                said_at: list[float] | None) -> list[float]:
    """Seconds to read: evenly across the WHOLE cut, and, when someone
    talks, while they talk as well (a stream's captions show only then;
    a scorebug and a lower third show whenever they like)."""
    even = [dur * (k + 0.5) / samples for k in range(samples)]
    if not said_at:
        return even
    said = sorted(t + 0.15 for t in said_at if 0 <= t < dur - 0.2)
    step = max(1, len(said) // samples)
    times = sorted(even + said[::step][:samples])
    out: list[float] = []
    for t in times:
        if not out or t - out[-1] >= 0.2:
            out.append(t)
    return out


def take_y(taken: bool, line_y: int | None, line_h: int) -> int | None:
    """Where the narrator's words go, clear of OUR OWN LINE (2026-12-16,
    a Donovan Mitchell cut: the line had gone to the upper third and the
    narrator's words, moved off a taken speech band to `take.ALT_Y`, were
    printed across it — "the hook line is printed over by the word
    captions for the first two seconds"). None is the speech band."""
    from third_capture import caption_line, take as _tk
    half = _tk.CAPTION_SIZE
    y = _tk.ALT_Y if taken else caption_line.SPEECH_Y
    if line_y is not None and (y + half > line_y - TAKE_GAP
                               and y - half < line_y + line_h + TAKE_GAP):
        y = line_y + line_h + TAKE_GAP + half
    return None if y == caption_line.SPEECH_Y else int(y)


#: Clear space kept between our line and the narrator's words.
TAKE_GAP = 40


def line_spot(src: Path, picture_vf: str, dur: float, line_h: int,
              samples: int = 8, speech: bool = False,
              said_at: list[float] | None = None,
              line_w: int | None = None,
              top_y: int | None = None, head: bool = False,
              avoid: tuple = ()):
    """(y, why) for the one line of text: the bottom third, unless the
    footage already has something THERE.

    Operator, 2026-10-09: *"don't put captions over the captions of the
    video"*. `own_captions` catches a stream captioning its speech; it
    cannot catch a reposted clip's burned-in title or a show's subtitles,
    and the first Baller Bro samples (2026-10-11) laid our line straight
    over both. The PICTURE the line goes on (`picture_vf`, the reframe
    graph ending in [vout], no captions: the FINAL 9:16 frame, after the
    crop) is read across the whole cut, and each allowed zone
    (`caption_line.ZONES`: bottom third, then two in the upper third) is
    measured three ways:

      * words tesseract reads there (`TEXT_FRAMES`, `TEXT_SHARE`);
      * edges that never move while the rest of the frame does
        (`static_graphics`, `GRAPHIC_STANDS_OUT`): a scorebug, a logo bar
        or a lower third has no words tesseract trusts, and 95 judge notes
        in ten days were our line printed over one (2026-12-15);
      * a face (`_faces`), where cv2 is there to find one.

    The line stays in the bottom third unless one of those is measured
    there; then it goes to the first clear zone, or with none clear to the
    least covered. No tesseract, or anything failing: the bottom.

    IT IS NEVER PUT ON A FACE (see `EYES_AT`). A zone with a face in it is
    not a place to move to while any place without one exists: every
    height on the frame is tried and the one that covers the least face
    is taken, and of those the one with the least graphic under it
    (`least_face`): in a tight talking head the strip under the chin. `head=True` says the cut is a talking head:
    when the face finder then sees no face in any frame, the head is
    presumed where a tight crop puts it (`PRESUMED_HEAD`). `avoid` names
    zones the line may not use whatever is measured there (a judge who saw
    our line on a graphic in the bottom third asks for ("bottom",)): the
    rest is measured the same way, so the answer is never the top of a
    head because somebody asked for "the top".

    `speech=True` also reads the band the word captions pop in
    (`caption_line.SPEECH_Y`) and the middle of the frame, and returns
    (y, why, speech_taken). On a 16:9 broadcast fitted into the 9:16
    canvas that band is the bottom strip of the picture, where a scorebug
    and a lower third sit: the 2026-10-11 Baller Bro dry run printed the
    speech captions over ESPN's scorebug. Taken means the words are not
    burned, the same rule as `own_captions`. It is taken by text or a
    graphic in the band itself, by text in the bottom third (a repost's
    captions: ours above them are two sets of words), and by words that
    CHANGE from frame to frame anywhere from the middle down
    (`CAPTION_FRAMES`): the footage captions itself.

    `said_at`: seconds someone is talking. A stream's live captions show
    only WHILE someone talks, so evenly spaced samples land in the pauses
    and miss them: the first audience backtest (2026-10-21) laid the line
    over Maya's and Marlon's own purple-bar captions that way. Given
    times, frames are read there AND evenly across the cut.

    `line_w`: how wide our line is drawn (it is centred); graphics and
    faces are measured under it, not in the corners it never reaches.

    `top_y`: where the line goes INSTEAD of the bottom third, when the
    layout has a better place than the top of the frame. On a cam-over-
    game stack the top of the frame is the streamer's forehead; the seam
    between the two panels is where a clip channel puts its line, so it
    is the only other zone."""
    import shutil
    from third_capture import caption_line as cl
    zone_list = (tuple(cl.ZONES) if top_y is None
                 else (("bottom", cl.LINE_Y), ("top", int(top_y))))
    zones = dict(zone_list)
    bands = dict(zones)
    if speech:
        bands["speech"] = max(0, cl.SPEECH_Y - line_h // 2)
    avoid = tuple(n for n in (avoid or ()) if n in zones)
    LAST_SPOT.clear()
    LAST_FACES.clear()

    def done(y, why, speech_taken=False):
        LAST_SPOT.update(y=y, why=why, speech_taken=bool(speech_taken))
        if not speech:
            return y, why
        return y, why, bool(speech_taken)

    # no tesseract is no longer "unchecked": the graphics and the faces
    # are measured without it
    if dur <= 0:
        return done(cl.LINE_Y, "unchecked")

    def box(y):
        y0 = max(0, y - 40)
        return y0, min(CANVAS_H - y0, line_h + 80)

    def columns(name):
        w = line_w if name != "speech" else 760
        if not w:
            return 0, CANVAS_W
        w = min(CANVAS_W, int(w) + 80)
        return (CANVAS_W - w) // 2, (CANVAS_W + w) // 2

    hits = {k: 0 for k in bands}
    faces = {k: 0 for k in bands}
    can_read = bool(shutil.which("tesseract"))
    seen: dict = {k: [] for k in list(bands) + ["middle"]}
    grays, read = [], 0
    SMALL = 4                       # graphics are measured at 270x480
    with tempfile.TemporaryDirectory() as td:
        for k, t in enumerate(_spot_times(dur, samples, said_at)):
            fr = Path(td) / f"p{k}.png"
            try:
                _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                      "-i", str(src), "-filter_complex", picture_vf,
                      "-map", "[vout]", "-frames:v", "1", str(fr)],
                     timeout=60)
                from PIL import Image
                with Image.open(fr) as im:
                    gray = im.convert("L")
                    if gray.size != (CANVAS_W, CANVAS_H):
                        gray = gray.resize((CANVAS_W, CANVAS_H))
            except Exception:  # noqa: BLE001
                continue
            read += 1
            grays.append(gray.resize((CANVAS_W // SMALL, CANVAS_H // SMALL)))
            found = [tuple(f) for f in _faces(fr)]
            LAST_FACES.append(found)
            crops = {name: box(y) for name, y in bands.items()}
            if speech:
                crops["middle"] = MIDDLE_BAND
            for name, (y0, h) in crops.items():
                crop = Path(td) / f"p{k}_{name}.png"
                try:
                    words = []
                    if can_read:
                        part = gray.crop((0, y0, CANVAS_W, y0 + h))
                        part.resize((int(CANVAS_W * 1.5),
                                     int(h * 1.5))).save(crop,
                                                         compress_level=1)
                        words = _ocr_words(crop)
                except Exception:  # noqa: BLE001
                    words = []
                if _has_text(words):
                    seen[name].append(frozenset(words))
                    if name in hits:
                        hits[name] += 1
    if not read:
        return done(cl.LINE_Y, "unchecked")
    # a talking head the finder is blind to still has a head
    presumed = bool(head) and not any(LAST_FACES)
    if presumed:
        LAST_FACES[:] = [[PRESUMED_HEAD]]
    for found in LAST_FACES:
        for name, y in bands.items():
            y0, h = box(y)
            x0, x1 = columns(name)
            for fx, fy, fw, fh in found:
                # from the EYES down: the brow alone is not a face covered
                top, bot = fy + fh * EYES_AT, fy + fh
                if (min(bot, y0 + h) - max(top, y0) > FACE_REACH * fh
                        and min(fx + fw, x1) - max(fx, x0) > 0.25 * fw):
                    faces[name] += 1
                    break
    seen_faces = len(LAST_FACES)

    boxes = {}
    for name, y in bands.items():
        y0, h = box(y)
        x0, x1 = columns(name)
        boxes[name] = (x0 // SMALL, y0 // SMALL, x1 // SMALL,
                       (y0 + h) // SMALL)
    # every height the line could sit at, for `least_face`
    _lx0, _lx1 = columns("bottom")
    for sy in range(LINE_HIGH, max(LINE_HIGH, LINE_LOW - line_h) + 1, 20):
        boxes[f"_scan{sy}"] = (_lx0 // SMALL, sy // SMALL, _lx1 // SMALL,
                               (sy + line_h) // SMALL)
    STRIPS = 12
    for i in range(STRIPS):
        boxes[f"_strip{i}"] = (0, CANVAS_H // SMALL * i // STRIPS,
                               CANVAS_W // SMALL,
                               CANVAS_H // SMALL * (i + 1) // STRIPS)
    graphic = static_graphics(grays, boxes)
    # a locked-off camera (a press conference) holds EVERYTHING still:
    # a shirt and a backdrop are not graphics. A graphic stands out from
    # the frame it is burned on: the usual strip of the frame (the
    # median of twelve, so a scorebug and a title bar do not hide each
    # other) moves.
    strips = sorted(graphic.pop(f"_strip{i}") for i in range(STRIPS))
    scan = {int(k[5:]): graphic.pop(k) for k in list(graphic)
            if k.startswith("_scan")}
    still_frame = (strips[STRIPS // 2 - 1] + strips[STRIPS // 2]) / 2

    def text(name):
        n = hits[name]
        return n >= TEXT_FRAMES and n >= read * TEXT_SHARE

    def drawn(name):
        return (graphic[name] >= GRAPHIC_MIN
                and graphic[name] >= GRAPHIC_STANDS_OUT * still_frame)

    def faced(name):
        if presumed:
            return faces[name] > 0
        return faces[name] >= 2 and faces[name] >= seen_faces * FACE_SHARE

    def taken(name):
        return (text(name) or drawn(name) or faced(name)
                or name in avoid)

    def cover(name):
        return (hits[name] / read + faces[name] / max(1, seen_faces)
                + min(1.0, graphic[name] * 5))

    def what(name):
        bits = []
        if text(name):
            bits.append(f"text {hits[name]}/{read} frames")
        if drawn(name):
            bits.append(f"a graphic that never moves "
                        f"({graphic[name]:.0%} of it)")
        if faced(name):
            bits.append("a face (a talking head: where the head is)"
                        if presumed else
                        f"a face {faces[name]}/{seen_faces} frames")
        if name in avoid:
            bits.append("our line was seen on a graphic there")
        return ", ".join(bits)

    def under(y):
        """How much of the line, drawn at y, is on a face."""
        return face_cover(LAST_FACES, _lx0, y, _lx1, y + line_h)

    def finish(y, why):
        LAST_SPOT["face_under"] = round(under(y), 4)
        return done(y, why, speech_taken)

    # the footage captions ITSELF: words that change, frame to frame
    captioned = [n for n in ("middle", "speech", "bottom")
                 if len(seen.get(n) or []) >= CAPTION_FRAMES
                 and changing_words(seen[n]) >= CAPTION_FRAMES]
    speech_taken = speech and bool(
        taken("speech") or text("bottom") or captioned)
    LAST_SPOT.update(read=read, text=dict(hits), faces=dict(faces),
                     graphic={k: round(v, 4) for k, v in graphic.items()},
                     still_frame=round(still_frame, 4),
                     captioned=captioned, presumed_head=presumed,
                     avoid=list(avoid), scanned=False)
    others = [n for n, _ in zone_list if n != "bottom"]
    free = [n for n in others if not taken(n)]
    if not taken("bottom"):
        # The footage's own words sit RIGHT ABOVE the line: a fan video's
        # captions wrap down into ours (LeBron and the Knicks fan,
        # 2026-10-26, posted with two sets of words touching). The line
        # goes to the top when the top is free.
        if speech and (text("speech") or "speech" in captioned) \
                and not taken("top"):
            return finish(zones["top"],
                          (f"footage text right above the line "
                           f"({hits['speech']}/{read} frames)"))
        return finish(cl.LINE_Y, "bottom free")
    if free:
        return finish(zones[free[0]],
                      f"the bottom third has {what('bottom')}")
    every = "every zone is taken: " + "; ".join(
        f"{n} {what(n)}" for n, _ in zone_list)
    usable = [n for n, _ in zone_list if n not in avoid]
    if usable and not any(faced(n) for n in usable):
        # no face anywhere: the least covered, as it always was
        best = min(usable, key=cover)                 # ties: the bottom
        return finish(zones[best], every)
    # A FACE OUTRANKS A GRAPHIC: with a face in a zone the line could
    # use, it goes wherever on the frame it covers the least face, and of
    # those places the one with the least graphic under it (a 2% "graphic"
    # in the bottom third no longer sends it up onto a head: it stays
    # down there, a little off the graphic)
    skip = [box(zones[n]) for n in zones if text(n) or n in avoid]
    skip = [(a, a + b) for a, b in skip]
    if speech:
        skip.append((cl.SPEECH_Y - SPEECH_HALF, cl.SPEECH_Y + SPEECH_HALF))
    y, fc = least_face(LAST_FACES, line_h, line_w, skip=skip,
                       graphic=lambda sy: scan.get(sy, 0.0))
    LAST_SPOT["scanned"] = True
    return finish(y, every + f" — at y={y}, where it covers the least face "
                  f"({fc:.0%} of the line)")


WORD_FLOOR_S = 0.12       # a word is on screen at least this long


def within(words: list[dict], dur: float) -> list[dict]:
    """`words` with no word ending after the file does. The transcriber
    times the last words of a clip by guess, and puts them up to half a
    second past the end of the audio they were heard in (2026-12-21, Bucky
    Irving, four renders: "...each and every day." ended 0.43s after the
    file by the transcript's clock, so the cut "ended mid-sentence" and
    went back six seconds to "man.", or stayed and never drew "DAY"; the
    judge: "the cut seems to stop mid-sentence on 'EVERY'"). A word that
    was heard was said before the file ended."""
    if not dur or dur <= 0:
        return words
    out, moved = [], 0
    for w in words or []:
        try:
            s, e = float(w["s"]), float(w["e"])
        except Exception:  # noqa: BLE001
            out.append(w)
            continue
        if e > dur:
            e = dur
            s = max(0.0, min(s, e - WORD_FLOOR_S))
            w = dict(w, s=round(s, 3), e=round(e, 3))
            moved += 1
        out.append(w)
    # ...and none starts before the one ahead of it has ended
    for i in range(len(out) - 2, -1, -1):
        try:
            if float(out[i]["e"]) > float(out[i + 1]["s"]) \
                    and float(out[i + 1]["e"]) >= dur - 1e-6:
                e = float(out[i + 1]["s"])
                out[i] = dict(out[i], e=round(e, 3), s=round(max(
                    0.0, min(float(out[i]["s"]), e - WORD_FLOOR_S)), 3))
        except Exception:  # noqa: BLE001
            break
    if moved:
        print(f"[edit] {moved} word(s) the transcript timed past the end "
              f"of the file ({dur:.1f}s) brought inside it", flush=True)
    return out


def _file_dur(video: Path) -> float:
    try:
        return float(subprocess.check_output(
            ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(video)], text=True, timeout=30).strip())
    except Exception:  # noqa: BLE001
        return 0.0


def transcribe_words(video: Path, model_name: str = "small") -> list[dict]:
    """What is said in `video`, word by word, timed inside the file."""
    return within(_transcribe_words(video, model_name), _file_dur(video))


def _transcribe_words(video: Path, model_name: str = "small") -> list[dict]:
    import os
    if os.environ.get("THIRD_ASR", "").lower() == "groq":
        gpath = _transcript_cache_path(Path(video), "groq-" + GROQ_ASR_MODEL)
        if gpath is not None and gpath.exists():
            try:
                return json.loads(gpath.read_text())
            except Exception:  # noqa: BLE001
                pass
        got = _groq_words(Path(video))
        if got is not None:
            if gpath is not None:
                try:
                    gpath.parent.mkdir(parents=True, exist_ok=True)
                    gpath.write_text(json.dumps(got))
                except Exception:  # noqa: BLE001
                    pass
            return got
    cpath = _transcript_cache_path(Path(video), model_name)
    if cpath is not None and cpath.exists():
        try:
            return json.loads(cpath.read_text())
        except Exception:  # noqa: BLE001 — corrupt cache entry: re-transcribe
            pass
    import whisper
    # MEMOIZE THE WEIGHTS. load_model re-reads and re-initialises the
    # 461MB `small` checkpoint on EVERY cache miss — 8-15s of pure
    # overhead, ~15 times a run on the story arm, for a model that never
    # changes within a process.
    model = _WHISPER.get(model_name)
    if model is None:
        model = _WHISPER[model_name] = whisper.load_model(model_name)
    # condition_on_previous_text=False stops the music/crowd-noise
    # hallucination loops stream audio triggers.
    # language="en" is REQUIRED: without it whisper auto-detects language on
    # noisy/music/crowd audio and hallucinates foreign-script warning text
    # ("CẨN TRỌNG", Vietnamese for CAUTION, burned into a live batch) that then
    # gets burned into the captions. Our channel is English streamer content —
    # pin the decode to English so a mishear is at worst an English word the
    # blocklist/low-probability filters can catch, never foreign glyphs.
    res = model.transcribe(str(video), word_timestamps=True, fp16=False,
                           condition_on_previous_text=False, language="en")
    words = []
    for seg in res["segments"]:
        if seg.get("no_speech_prob", 0) > 0.66:
            continue
        for w in seg.get("words", []):
            token = w["word"].strip()
            # low-probability words are usually crowd-noise mishears —
            # better no caption than a wrong (or offensive) one
            if (token and not _JUNK.match(token)
                    and w.get("probability", 1.0) >= 0.35):
                words.append({"w": token, "s": w["start"], "e": w["end"]})
    # WRITE the cache (reviewer-caught bug: the original cache read but
    # never wrote, so it stayed empty forever). Best-effort — a failed
    # write must never lose the transcription we just paid for.
    if cpath is not None:
        try:
            cpath.parent.mkdir(parents=True, exist_ok=True)
            cpath.write_text(json.dumps(words))
        except Exception:  # noqa: BLE001
            pass
    return words


_ASS_HEADER = """[Script Info]
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Pop,Anton,116,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,10,2,5,60,60,0,1
Style: Credit,Anton,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,1,0,1,5,0,2,40,40,64,1

[Events]
Format: Layer, Start, End, Style, Text
"""

# ASS colors are &HAABBGGRR
_YELLOW = r"\c&H00FFFF&"
_WHITE = r"\c&HFFFFFF&"
# Kinetic word-pop (the "someone edited this" caption): the word snaps in
# small, OVERSHOOTS past full size, then settles — the bounce every TikTok/
# Shorts editor uses, instead of a flat scale. Two chained \t transforms:
# 0-80ms grow 50%→114% (the snap), 80-150ms ease 114%→100% (the settle).
# A soft drop-shadow (\shad, \4c black) lifts it off busy footage. This is
# the biggest universal look upgrade — it renders on every caption in BOTH
# A/B arms, calm or not, so it improves clips the edit effects can't touch.
# Centre of the word-pop captions: ABOVE the story/clip line of text in
# the bottom third (caption_line.LINE_Y), never on it. At 1350 the two sat
# on top of each other (operator, 2026-10-09: "don't put captions over the
# captions ... you can't read either of them").
from third_capture.caption_line import SPEECH_Y as _SPEECH_Y  # noqa: E402
_POP_FX = (r"{\pos(540," + str(_SPEECH_Y) + r")\shad3\4c&H000000&\fscx50\fscy50"
           r"\t(0,80,\fscx114\fscy114)\t(80,150,\fscx100\fscy100)}")

# Caption safety: whisper mishears crowd noise into words we must never
# burn on screen ("higger" was a real incident). Any group containing a
# match is dropped entirely — no caption beats a catastrophic caption.
_CAPTION_BLOCKLIST = re.compile(
    r"n+[i1e]+gg+|higger|f+a+gg+[oe]t|retard|tranny|k[i1]ke|"
    r"sp[i1]c\b|ch[i1]nk|c+o+o+n\b|wetback",
    re.IGNORECASE)


def _ts(sec: float) -> str:
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _clean(token: str) -> str:
    return re.sub(r"[{}\\]", "", token).upper()


# Words that are never the point of a line, so never the word we colour.
_CAP_DULL = set("""
a an the and or but so if then than that this these those there here
i me my we us our you your he him his she her it its they them their
is am are was were be been being do does did done have has had
of to in on at by for from with without into onto up down out off over
about like just so very really too also not ok okay
im ive youre youve hes shes its theyre thats what when where who how why
gonna wanna gotta kinda sorta
""".split())


def _emphasis_index(group: list[dict], toks: list[str]) -> int | None:
    """Which word in this caption group should carry the colour, if any.

    This used to be `max(len(tok))` — the LONGEST word. That is a character
    count, not emphasis: it colours "ACTUALLY" over "NO" and highlights
    something in nearly every group, which is how captions end up looking
    auto-generated. Two better signals, both already in hand:

      1. DRAWL. We have per-word timings. A speaker stretching a word is
         literally stressing it, so duration-per-character is real prosodic
         emphasis rather than a proxy for it.
      2. It has to be a content word. A drawn-out "THEEE" is not the point
         of the line.

    Returns None when nothing in the group stands out — an uncoloured
    caption is the correct, common answer, and rationing the colour is what
    makes it mean anything when it does appear."""
    best, best_r = None, 0.0
    for i, g in enumerate(group):
        tok = toks[i].strip()
        core = re.sub(r"[^A-Za-z']", "", tok).lower()
        # >=2, not >=3: "NO", "OH", "WHY" are the punchiest words a
        # streamer says, and a 3-char floor excluded exactly those. The
        # stoplist, not the length, is what keeps "we"/"it"/"is" out.
        if len(core) < 2 or core in _CAP_DULL:
            continue
        dur = float(g.get("e", 0)) - float(g.get("s", 0))
        if dur <= 0:
            continue
        # seconds per character, normalised against a natural ~0.075 s/char
        r = (dur / len(core)) / 0.075
        if r > best_r:
            best, best_r = i, r
    # 1.25x the natural rate = audibly held. Calibrated against real word
    # timings: "INSANE" drawn out over 0.60s (0.10 s/char, 1.33x) is
    # emphasis and must qualify; "BRO" clipped at 0.15s (0.67x) is not.
    # Below the line nothing is being stressed and the caption reads fine
    # in one colour, which is the common case by design.
    return best if best is not None and best_r >= 1.25 else None


# Rough advance width of Anton in ALL CAPS, as a fraction of font size.
# Anton is a condensed grotesque; measured over A-Z it averages ~0.52em.
_ANTON_ADV = 0.52


def wrap_hook(hook: str, max_w: int = 980, size: int = 72,
              max_lines: int = 2) -> tuple[str, int]:
    """(text_with_newlines, fontsize) for the hook card.

    The card was drawn at a fixed 72px with no wrapping and centred by
    x=(w-text_w)/2. The author is instructed to write 4-8 words IN CAPS, and
    at 72px Anton that passes 1080px around 30 characters — past which
    text_w exceeds the canvas, x goes NEGATIVE and the hook runs off both
    edges of the first frame every viewer sees. Wrap to at most two lines,
    then shrink only if two lines still do not fit."""
    words = str(hook or "").split()
    if not words:
        return "", size
    for fs in range(size, 39, -4):
        per = max(1.0, fs * _ANTON_ADV)
        budget = int(max_w / per)
        lines, cur = [], ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if len(trial) <= budget or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if len(lines) <= max_lines and all(len(ln) <= budget for ln in lines):
            return "\n".join(lines), fs
    # Nothing fits in two lines even at the floor: let it wrap to as many as
    # it needs at the smallest size rather than clipping it off-screen.
    fs = 40
    per = max(1.0, fs * _ANTON_ADV)
    budget = int(max_w / per)
    lines, cur = [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if len(trial) <= budget or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return "\n".join(lines), fs


#: Two word captions never share the screen: one ends this long before
#: the next begins...
CAPTION_GAP_S = 0.02
#: ...and one squeezed under this is not drawn at all (three frames).
CAPTION_MIN_S = 0.1
#: A STUCK CAPTION (the judge, 2026-12-15, of the one cut that shipped: "a
#: stray word caption 'THE' hangs over the hook from 0.3s to 2.2s. It says
#: nothing and looks like a bug"). The transcriber, given a crowd and no
#: speech, hears a word and stretches it over the noise; a caption ran
#: from its word's start to its word's END, with a floor and no ceiling.
#: Nobody takes this long to say one word: a caption holds this long a
#: word at most...
CAPTION_WORD_S = 1.0
#: ...and never less than this in all, so a slow "No." is still read.
CAPTION_HOLD_S = 1.2
#: A single word the transcript stretches past this was not said: it is
#: noise, and it is not drawn.
WORD_MAX_S = 2.5
#: A cut with fewer words than this in it is not someone talking (the
#: same count `own_captions` and the sparse-speech guard use): the two or
#: three words heard in it are not burned.
SPEECH_MIN_WORDS = 4


def said_words(words: list[dict] | None) -> list[dict]:
    """The words worth burning as captions: none of a cut too quiet to be
    speech (`SPEECH_MIN_WORDS`), and no word the transcript holds longer
    than anyone says one (`WORD_MAX_S`)."""
    real = [w for w in words or []
            if float(w["e"]) - float(w["s"]) <= WORD_MAX_S]
    return real if len(real) >= SPEECH_MIN_WORDS else []


def build_ass(words: list[dict], credit: str, dur: float, out: Path,
              max_group: int = 3, burn_credit: bool = False) -> Path:
    """Word-pop subtitles (ALL-CAPS Anton, one yellow-emphasized word per
    group, pop-in). Groups split on gaps > 0.6s or punctuation. Groups
    containing blocklisted tokens are dropped entirely — no caption beats a
    catastrophic caption.

    burn_credit: draw a PERMANENT on-screen credit line. Default OFF — a
    full-video third-party watermark is the loudest "reposted / unoriginal"
    signal to TikTok's originality filter (the thing that caps a clip at
    ~300 views on the FYP). Credit is preserved in every platform's caption/
    description instead, which honors the credit+takedown doctrine without
    the watermark that strangles reach."""
    lines = [_ASS_HEADER]
    group: list[dict] = []
    events: list[list] = []          # [start, end, text], in order

    def flush():
        if not group:
            return
        s, e = group[0]["s"], max(group[-1]["e"], group[0]["s"] + 0.35)
        # ...and no longer than its words take to say (CAPTION_WORD_S)
        e = min(e, s + max(CAPTION_HOLD_S, CAPTION_WORD_S * len(group)))
        toks = [_clean(g["w"]) for g in group]
        if _CAPTION_BLOCKLIST.search(" ".join(toks)):
            group.clear()
            return
        emph = _emphasis_index(group, toks)
        if emph is not None:
            toks[emph] = "{%s}%s{%s}" % (_YELLOW, toks[emph], _WHITE)
        events.append([max(0.0, float(s)), float(e), " ".join(toks)])
        group.clear()

    # Grouping math is shared/captions.py — one grouper for every renderer
    # (audit finding C; five near-identical private copies existed). These
    # arguments reproduce this function's previous behaviour exactly,
    # including that a BLANK word broke a line here (the old test was
    # `w[-1:] in ".?!,"`, and `"" in ".?!,"` is True in Python).
    # tests/test_captions.py holds that equivalence.
    from shared import captions
    for grp in captions.group_words(
            words, max_words=max_group, max_gap=0.6, max_span=float("inf"),
            break_on_punct=True, break_chars=".?!,", drop_empty=False,
            blank_breaks=True):
        group.extend(grp)
        flush()
    # ONE WORD CAPTION AT A TIME. Every caption pops at the same \pos, so
    # two that are up together are printed on top of each other ("'I
    # HEY,T.'", "'PHE'S HAD AA'", "'KOCASHMAN'S TIME.' stacked on another
    # caption": the judge, December 2026). They were up together whenever
    # the 0.35s floor carried a short caption past the start of the next
    # (the quick first words of a clip: "make sure only one word caption
    # is on screen at a time in the hook") and whenever the transcript's
    # word times ran into each other. A caption now ends where the next
    # begins; one left with no time to be read is not drawn.
    events.sort(key=lambda ev: ev[0])
    for i, ev in enumerate(events):
        if i + 1 < len(events):
            ev[1] = min(ev[1], events[i + 1][0] - CAPTION_GAP_S)
    for s, e, text in events:
        if e - s < CAPTION_MIN_S:
            continue
        lines.append(f"Dialogue: 1,{_ts(s)},{_ts(e)},Pop,{_POP_FX}{text}\n")
    if burn_credit and credit:
        lines.append(
            f"Dialogue: 0,{_ts(0)},{_ts(dur)},Credit,{credit}\n")
    out.write_text("".join(lines))
    return out


# ---------- 4. edit ----------

def fetch_age_hours(url: str) -> float:
    """Clip age in hours from a metadata-only probe. 0.0 when unknown."""
    try:
        import time
        out = _ytdlp(["--skip-download", "--print", "%(timestamp|0)s", url],
                     impersonate=_needs_impersonation(url))
        ts = float(out.strip().splitlines()[-1] or 0)
        return max(0.0, (time.time() - ts) / 3600) if ts else 0.0
    except Exception:  # noqa: BLE001
        return 0.0


from third_capture.shot_plan import BG_TOP  # noqa: E402,F401  one share, both fills


#: A pause at least this long ends a spoken phrase.
PHRASE_GAP_S = 0.45
#: How far past the planned end a cut may run to finish the phrase.
FINISH_MAX_S = 6.0
#: Room after the last word, so the line lands before the cut.
FINISH_TAIL_S = 0.8


def finish_the_line(words: list[dict], t1: float, src_dur: float) -> float:
    """The cut's end, moved so it never lands while someone is talking.

    Speech runs across `t1` when a word straddles it or starts just after
    it. Then the cut runs on to the end of the first word followed by a
    pause (`PHRASE_GAP_S`), or by the end of the source, plus
    `FINISH_TAIL_S`. That pause has to come within `FINISH_MAX_S`; when it
    does not, the cut is left where it was (a stream that never stops
    talking is not a reason for a 45s clip). It only ever moves the end
    later: it cannot cut a payoff off.

    A pause is not always the end of the line: a word that carries . ? !
    ends it, pause or not, and a breath after "but" or a comma does not
    while a sentence still ends within `FINISH_MAX_S`."""
    ws = sorted((w for w in words if w.get("e", 0) > w.get("s", 0)),
                key=lambda w: w["s"])
    if not ws or t1 >= src_dur - 0.05:
        return t1
    across = any(w["s"] < t1 - 0.05 < w["e"] - 0.05 for w in ws)
    talking = across or any(t1 - 0.05 <= w["s"] < t1 + 0.25 for w in ws)
    if not talking:
        return t1
    # A CUT THAT ALREADY ENDS ON A SENTENCE IS LEFT THERE (2026-12-15, the
    # judge's most common sports note: "ends on 'It's frustrating, but'
    # instead of landing the quote"). The whole-thought pass ends a cut on
    # the last word of a sentence; when the speaker went straight on, the
    # next sentence began "just after the end", so this carried the cut on
    # into it, to wherever they next drew breath.
    said = [w for w in ws if w["e"] <= t1 + 0.05]
    if not across and said and (ends_sentence(said[-1]) or (
            not dangles(said[-1]) and len(said) < len(ws)
            and ws[len(said)]["s"] - said[-1]["e"] >= PHRASE_GAP_S)):
        return t1
    first_pause = None
    for i, w in enumerate(ws):
        if w["e"] <= t1 - 0.05:
            continue
        if w["e"] > t1 + FINISH_MAX_S:
            break
        nxt = ws[i + 1]["s"] if i + 1 < len(ws) else None
        pause = nxt is None or nxt - w["e"] >= PHRASE_GAP_S
        tail = w["e"] + FINISH_TAIL_S
        if ends_sentence(w) and not pause:
            # they go straight on: the beat after the line is what there is
            tail = min(tail, max(w["e"] + 0.05, nxt - 0.05))
        if ends_sentence(w) or (pause and not dangles(w)):
            return min(src_dur, max(t1, tail))
        if pause and first_pause is None:
            # a breath after "but" or a comma is not the end of the line;
            # it is only where the cut goes when no sentence ends in time
            first_pause = tail
    if first_pause is not None:
        return min(src_dur, max(t1, first_pause))
    return t1


def ends_sentence(w: dict) -> bool:
    """The word closes a sentence: it carries the transcript's . ? or !"""
    return str(w.get("w", "")).rstrip().rstrip("\"')")[-1:] in (".", "?", "!")


def dangles(w: dict) -> bool:
    """A word a line cannot land on: one a sentence cannot end with ("but",
    "and", "the"; the author's own list) or one the transcript follows
    with a comma."""
    from third_capture.author import DANGLING
    text = str(w.get("w", "")).strip()
    return text[-1:] in (",", ";", ":", "-") or \
        re.sub(r"[^a-z']", "", text.lower()) in DANGLING


def edit(raw: Path, out_path: Path, *, credit: str, hook: str = "",
         start: float = 0.0, end: float = 0.0,
         whisper_model: str = "small", words: list[dict] | None = None,
         auto: bool = True, series: str = "chaos",
         direct: dict | None = None, edit_mode: bool = False,
         when: float | None = None) -> dict:
    """Compose the 9:16 edit. `credit` is the full on-screen label
    (e.g. "twitch.tv/xqc", "kick.com/adinross"). Pass precomputed `words`
    (from transcribe_words on the SAME uncut file) to skip re-transcribing —
    only valid when start/end are unset.

    `auto=True` reframes with the shot plan, burns the speech captions
    (skipped when the video already shows its own), lays the ONE line of
    text in the bottom third (caption_line) and, when the author marked a
    sad turn, greys the picture and brings in the piano from that second
    (mood). The auto-editor's slow-mo, replay, speed-up and sticker
    overlays were retired 2026-10-09. Every layer degrades gracefully, so a
    clip always ships. Returns the ledger.
    """
    from funnel import songs as _songs
    _songs.reset_used()             # what this render plays, for its credit
    probe = json.loads(_run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_format", str(raw)]))
    src_dur = float(probe["format"]["duration"])
    t0 = max(0.0, start)
    t1 = min(src_dur, end) if end else src_dur
    # Auto tight-cut when no explicit cut was authored (playbook §9): never
    # open on dead air (start just before the first spoken word); keep a
    # 2.2s REACTION TAIL after the last word so the laugh/stunned-silence
    # lands (the reaction often IS the payoff); and cap at 45s WORD-SAFELY —
    # snap the cap back to the end of the last word that fully fits plus a
    # 1.0s tail, never slicing mid-word or mid-payoff.
    if not start and not end and words:
        dcut = (direct or {}).get("cut")
        if dcut:
            # DIRECTOR CUT (§9): the author read the timestamped transcript
            # and chose a window that includes the setup AND the full payoff
            # + reaction — so a clip never starts mid-story or ends before
            # the payoff lands. Validated upstream against clip length.
            t0 = max(0.0, min(float(dcut["start"]), src_dur - 3.0))
            t1 = min(src_dur, max(float(dcut["end"]), t0 + 3.0))
        else:
            t0 = max(0.0, words[0]["s"] - 0.8)
            t1 = min(src_dur, words[-1]["e"] + 2.2)
            if t1 - t0 > 45.0:
                cap = t0 + 45.0
                last_e = max((w["e"] for w in words if w["e"] <= cap - 1.0),
                             default=None)
                t1 = (last_e + 1.0) if last_e is not None else cap
            # SPARSE-SPEECH GUARD: on a near-silent reaction clip whisper
            # hears a word or two and the transcript cut collapses to
            # seconds (live incident: a 2.0s render, QA-rejected 4x). The
            # moment on a quiet clip is VISUAL — words can't locate it, so
            # keep the whole clip (front 45s) instead of a cut from nothing.
            if t1 - t0 < 8.0 or len(words) < 4:
                t0, t1 = 0.0, min(src_dur, 45.0)
    # NEVER END MID-SENTENCE (2026-10-11 Baller Bro dry run: two of seven
    # cuts blocked for ending "mid-sentence on 'YOUR' instead of on the
    # laugh" and "mid-sentence on 'tough start in'"): when someone is still
    # talking across the end of the cut, carry it to their next pause.
    # THE TAKE (third_capture/take.py): Baller Bro's own voiced lines. A
    # closing line ends the cut on OUR sentence, with the source ducked
    # under it, so the cut is not carried on to the speaker's next pause.
    _take_spec = (direct or {}).get("take") if auto else None
    if not start and not end and words and not (
            isinstance(_take_spec, dict) and _take_spec.get("close")
            and not _take_spec.get("close_on")):
        t1 = finish_the_line(words, t1, src_dur)
    # OPENING GUARD (opening visual craft): never open on a dead frame —
    # nudge t0 past a black/near-black/frozen lead-in. Runs for EVERY cut
    # (auto, director, explicit, whole-clip) and BEFORE the caption rebase so
    # the burned-in word times stay aligned to the guarded start.
    t0, opening_adv = _opening_guard(raw, t0, t1)
    if opening_adv:
        print(f"[opening] trimmed {opening_adv:.2f}s of dead lead-in "
              f"(t0 -> {t0:.2f}s)", flush=True)
    # CLOSING GUARD: the symmetric check on t1 — never END on black or a
    # stream-end freeze (the reaction tail and whole-clip fallbacks read
    # timestamps, not pixels). Runs before the caption rebase so word
    # filtering sees the final cut.
    t1, closing_trim = _closing_guard(raw, t0, t1)
    if closing_trim:
        print(f"[closing] trimmed {closing_trim:.2f}s of dead tail "
              f"(t1 -> {t1:.2f}s)", flush=True)
    if not start and not end and words:
        # captions: only words that fit ENTIRELY inside the cut — a caption
        # for a half-sliced word reads as a broken edit
        words = [{"w": w["w"], "s": w["s"] - t0, "e": w["e"] - t0}
                 for w in words if t0 <= w["s"] and w["e"] <= t1 - 0.05]
    dur = t1 - t0
    from third_capture import take as take_mod
    tk, _take_why, _take_tail = None, "", None
    if _take_spec:
        try:
            tk = take_mod.plan(_take_spec, dur, t0)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::[edit] the take failed ({type(e).__name__}) "
                  "— none", flush=True)
        _take_words = words
        if tk and words:
            # our voice is up: the clip's own words step off the frame
            words = take_mod.clear_of(words, tk)

    # THE POST'S OWN PICTURE, NOT ITS PADDING: a repost laid into a phone
    # frame on blur or black is cut down to the broadcast inside it before
    # anything frames it (shot_plan.picture_area)
    area = None
    # a BROADCAST source (the sports channel says so): framed so the person
    # speaking or the play is whole and large (shot_plan.keep_faces)
    broadcast = str((direct or {}).get("framing") or "") == "broadcast"
    if auto:
        try:
            from third_capture import shot_plan as _spa
            area = _spa.picture_area(raw)
            # ...and a broadcast boxed in flat bars of any size or side
            # ("boxed inside a dark frame", "dark blue bars", 2026-12)
            if not area and broadcast:
                area = _spa.dead_borders(raw)
        except Exception:  # noqa: BLE001
            area = None
        if area:
            print(f"[edit] the post is padded — using its picture "
                  f"{area[0]}x{area[1]} at {area[2]},{area[3]}", flush=True)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        cut = tmp / "cut.mp4"
        if area or t0 > 0.01 or t1 < src_dur - 0.01:
            _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0}",
                  "-to", f"{t1}", "-i", str(raw)]
                 + (["-vf", "crop={}:{}:{}:{}".format(*area)] if area
                    else [])
                 + ["-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "18", "-c:a", "aac",
                    str(cut)])
        else:
            cut = raw

        if words is None:
            words = transcribe_words(cut, whisper_model)

        # Detect chaotic / no-stable-subject footage (IRL, party, crowd) up
        # front: shot_plan classifies "wide" when nothing trackable persists.
        # Such clips get a CALM Stage 1 (no slow-mo/replay/impact — those smear
        # on unanchored motion) and the whole-frame reframe. This is the fix
        # for the IRL QA-rejects. Best-effort: no cv2/analysis → normal path.
        calm = False
        _cut_an = None      # reused by Stage 2 — see below
        if auto:
            try:
                from third_capture import shot_plan as _spn
                _an = _cut_an = _spn.analyze(cut)
                if _an is not None:
                    _layout, _, _ = _spn.classify(_an)
                    calm = (_layout == "wide")
                    if calm:
                        print("[edit] chaotic/no-subject footage — calm "
                              "treatment (no slow-mo/replay/impact)", flush=True)
            except Exception:  # noqa: BLE001 — default to the normal path
                calm = False

        # ---- Stage 1: RETIRED (operator, 2026-10-09) ----
        # The auto-editor's slow-mo + instant replay, dead-air speed-up,
        # impact shake/flash, slam word, sticker emoji and SFX: "That weird
        # slowdown thing we do never works, and then we speed up randomly
        # after it. It sucks." The clip plays at its own speed, as the
        # repost channels play it; the edit is the line of text and, on a
        # sad turn, the grey and the piano (third_capture/mood.py).
        program = cut
        ledger_ae = {"auto_edit": False, "fallback_reason": "retired",
                     "effects": [], "edl": None, "edit_mode": bool(edit_mode)}

        # ---- Stage 2: presentation ----
        # Shot-plan layer (playbook §3-§8): analyze subjects, classify the
        # layout, and execute an explicit reasoned plan — static close-up /
        # deliberate two-shot / designed split-screen / stacked facecam+
        # full-width-gameplay. None → blur-fill whole frame (action always
        # visible). Never blocks the render.
        reframed, sp_summary = None, None
        _read_subs = None
        if auto:
            try:
                from third_capture import shot_plan as spn
                # analysis on the SOURCE cut (§3), plan executed on the program
                #
                # PASS THE ANALYSIS WE ALREADY HAVE. The calm probe above
                # runs spn.analyze(cut) and throws the result away; build()
                # then ran analyze(analyze_on=cut) on the identical file —
                # a full cv2 decode plus a Haar pass, 15-45s, twice per
                # render, ~10 renders a run.
                # ...and say whether the words on screen are what is said
                # (read once, here; reused for the captions below): on
                # television a bar of words that are not is a graphic
                _read_subs = own_captions(cut, words)
                _capt = (False if broadcast and said_words(words)
                         and not _read_subs else None)
                reframed, sp_summary = spn.build(program, tmp, analyze_on=cut,
                                                 broadcast=broadcast,
                                                 captioned=_capt,
                                                 an=_cut_an, title=hook)
                ledger_ae["shot_plan"] = sp_summary
            except Exception:  # noqa: BLE001
                reframed = None

        # NO CAPTIONS OVER CAPTIONS (operator, 2026-10-09): a stream that
        # already shows what is said gets no second copy on top of it
        own_subs = (own_captions(cut, words) if _read_subs is None
                    else _read_subs) if auto else False
        # A GRAPHIC WHERE OUR WORDS GO IS NOT THEIR CAPTIONS (2026-12-16:
        # five real press conferences in one run, a name bar or a sponsor
        # wall behind each, were refused for good as "someone else's
        # edit" with no caption on any of them). `band_taken` only takes
        # our word captions off; `own_subs` stays what was read: the
        # footage shows the words while they are said.
        band_taken = False
        if direct and str(direct.get("speech") or "") == "off":
            # a repair: the judge saw our word captions on the footage's
            # own (2026-11-14 audit: Kerr, Jameis, Lewandowski, Shough all
            # held for it while OCR read the band as free)
            own_subs = True
        if own_subs:
            print("[edit] the video captions itself — no speech captions",
                  flush=True)
        # ...and no caption of a word nobody said (said_words)
        _spoken = said_words(words)
        if words and not _spoken and not own_subs:
            print(f"[edit] {len(words)} word(s) heard in {dur:.0f}s is not "
                  "speech — no speech captions", flush=True)
        elif len(_spoken) < len(words or []):
            print(f"[edit] {len(words) - len(_spoken)} word(s) the "
                  "transcript stretched over noise are not captioned",
                  flush=True)
        ass = build_ass([] if own_subs else _spoken, credit, dur,
                        tmp / "caps.ass")

        if reframed is not None:
            # program is already a sharp 1080x1920 face crop — just grade +
            # burn captions (reuse the longform grade: gentle sat + vignette).
            src = reframed
            base_vf = (
                "[0:v]eq=saturation=1.05,vignette=PI/5[base];"
                f"[base]ass={ass}:fontsdir={FONTS_DIR}[capped]"
            )
            # bulletproof visual if even captions fail: the crop is already 9:16
            plain_vf = "[0:v]null[vout]"
        else:
            # blur-fill center reframe — the guaranteed, battle-tested look
            # (auto=False renders exactly this path).
            src = program
            # strip baked-in letterbox/pillarbox bars FIRST, so a source
            # that is already boxed doesn't get boxed again inside the blur
            # fill (the 'tiny rectangle in dead padding' reject class)
            bar_crop = _content_crop(src, dur)
            _blur = (
                f"[0:v]{bar_crop}split=2[bg][fg];"
                # the fill is made from the TOP of the frame: the bottom is
                # where a stream burns its own captions, and blown up and
                # blurred they sat under ours as ghost text ("burned-in
                # stream captions ... and a blurred ghost caption in the
                # bottom padding all stack up", vision QA 2026-10-09)
                f"[bg]crop=iw:ih*{BG_TOP}:0:0,"
                f"scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio="
                "increase,crop=1080:1920,gblur=sigma=24,"
                # was brightness=-0.12 — darkening an already-dark IRL clip
                # crushed the whole frame to near-black (the top QA-reject on
                # Streamer University footage). A hair of darken keeps the
                # centered clip popping without swallowing dim sources.
                "eq=brightness=-0.03:saturation=1.15[bgd];"
                # fit INSIDE the canvas (identical 1080-wide result for 16:9,
                # but a taller-than-9:16 source now scales to fit instead of
                # overflowing and being silently edge-cropped by the overlay)
                f"[fg]scale={CANVAS_W}:{CANVAS_H}:"
                "force_original_aspect_ratio=decrease[fgs];"
                "[bgd][fgs]overlay=(W-w)/2:(H-h)/2[base]"
            )
            base_vf = _blur + f";[base]ass={ass}:fontsdir={FONTS_DIR}[capped]"
            plain_vf = _blur.replace("[base]", "[vout]")

        # ---- the line of text, and the mood (operator, 2026-10-09) ----
        # The hook card (3s, top), the REPLAY stamp, the slam word and the
        # sticker emoji are gone: "The fucking overlays we do suck." What
        # the repost channels put on a clip is ONE line, sentence case,
        # white with a black outline, in the bottom third, there the whole
        # video, emoji in the text (third_capture/caption_line.py) — and on
        # a sad turn the picture goes grey and a piano comes in under the
        # voices (third_capture/mood.py), from the second the author named.
        from third_capture import caption_line
        from third_capture import moves as moves_mod
        # The moves (operator, same day: "you have to add stuff other
        # clippers do ... we can't just do the sad grey thing"): a punch-in
        # with a boom, a shake, an awkward push-in with crickets, the sad
        # grey and piano or the hype colour and beat, and a second line at
        # the turn — each on the second the author named
        # (third_capture/moves.py).
        _mdirect = dict(direct) if (auto and direct) else {}
        if _mdirect.get("push") == "face":
            # THE OPENING MOVES (the judge, 2026-12: "the hook is a static
            # press-conference head with no motion"): a caller that does
            # not know whether the cut is a talking head asks for the push
            # when the shot plan framed a face
            _mdirect["push"] = (sp_summary or {}).get("layout") in \
                moves_mod.FACE_LAYOUTS
        mv = moves_mod.plan(_mdirect, dur, offset=t0)
        # a talking head, by the caller's word or the shot plan's framing:
        # where the head is when the face finder cannot see it
        _head = _mdirect.get("push") is True
        # THE TRIBUTE ENDING (operator, 2026-10-18): the clip plays as it
        # is and the song comes in AFTER it, over a montage of the people
        # (third_capture/outro.py) — so a sad bed under the voice goes
        from third_capture import outro as outro_mod
        _outro = outro_mod.parse(direct.get("outro")) if (auto and direct) \
            else None
        if _outro and mv["bed"] and mv["bed"]["move"] == "sad":
            mv["bed"] = None
        line_png, line2_png = None, None
        if hook:
            try:
                line_png = caption_line.render(hook, tmp / "line.png")
                if mv["line2"]:
                    line2_png = caption_line.render(mv["line2"]["text"],
                                                    tmp / "line2.png")
            except Exception as e:  # noqa: BLE001
                print(f"::warning::[edit] caption line failed "
                      f"({type(e).__name__})", flush=True)
        # NOT OVER THE FOOTAGE'S OWN TEXT EITHER (2026-10-11): a reposted
        # clip's burned-in title or a show's subtitles sit right where the
        # line goes; the line moves to the top when they do
        line_y = caption_line.LINE_Y
        _lh = 0
        if auto and line_png:
            try:
                from PIL import Image as _Img
                with _Img.open(line_png) as _im:
                    _lh = _im.height
                    # how wide the words are drawn: a corner bug the
                    # centred line never reaches is not a collision
                    _bb = _im.getchannel("A").getbbox() \
                        if "A" in _im.getbands() else None
                    _lw = (_bb[2] - _bb[0]) if _bb else None
                # read WHILE people talk as well as across the cut: the
                # footage's own captions are only up then, and this call
                # never passed the times (every sample could land in a
                # pause)
                # a cam-over-game stack: the other place for the line is
                # the seam between the panels, never the streamer's face
                _seam = (sp_summary or {}).get("seam") \
                    if reframed is not None else None
                _alt_y = (max(0, int(_seam) - _lh // 2) if _seam
                          else None)
                _said = [float(w["s"]) for w in words or []]
                # a repair: the judge saw our line over a graphic the
                # footage carries with no words in it, which OCR cannot
                # read (the Ovechkin banner, 2026-10-14). It used to FORCE
                # the top, onto a speaker's eyes ("our top line sits
                # across his eyes", 2026-12-15); now the bottom third is
                # ruled out and the rest is measured like any other cut
                _asked = bool(direct) and \
                    str(direct.get("line") or "") == "top"
                line_y, _why, _speech_taken = line_spot(src, plain_vf, dur,
                                                        _lh, speech=True,
                                                        line_w=_lw,
                                                        top_y=_alt_y,
                                                        said_at=_said,
                                                        head=_head,
                                                        avoid=("bottom",)
                                                        if _asked else ())
                if _asked:
                    _why = "the judge asked — " + _why
                    LAST_SPOT["why"] = _why
                if LAST_SPOT.get("face_under", 0) > FACE_CLEAR \
                        and _lh > 1.5 * caption_line.SIZE * 1.25:
                    # still on a face at its best place: ONE line of the
                    # same words covers half as much of it
                    _one = caption_line.render(hook, tmp / "line1.png",
                                               max_lines=1)
                    if _one is not None:
                        with _Img.open(_one) as _im:
                            _h1 = _im.height
                            _b1 = _im.getchannel("A").getbbox()
                        _w1 = (_b1[2] - _b1[0]) if _b1 else None
                        _skip = [(caption_line.SPEECH_Y - SPEECH_HALF,
                                  caption_line.SPEECH_Y + SPEECH_HALF)]
                        if _asked:
                            _skip.append((caption_line.LINE_Y - 40,
                                          caption_line.LINE_Y + _lh + 40))
                        _y1, _c1 = least_face(LAST_FACES, _h1, _w1,
                                              skip=_skip)
                        if _c1 < LAST_SPOT["face_under"] - 0.005:
                            line_png, line_y, _lh = _one, _y1, _h1
                            _why += (f" — set on one line at y={_y1} "
                                     f"({_c1:.0%} of it on a face)")
                            LAST_SPOT.update(y=_y1, why=_why, one_line=True,
                                             face_under=round(_c1, 4))
                ledger_ae["line_spot"] = dict(LAST_SPOT)
                ledger_ae["line_y"] = line_y
                if line_y in (caption_line.TOP_Y, caption_line.UPPER_Y):
                    print(f"[edit] the line goes on top: {_why}", flush=True)
                elif line_y != caption_line.LINE_Y:
                    print(f"[edit] the line goes to y={line_y}: {_why}",
                          flush=True)
                elif _why not in ("bottom free", "unchecked"):
                    print(f"[edit] the line stays in the bottom third: "
                          f"{_why}", flush=True)
                if _speech_taken and words and not own_subs:
                    # the footage's own graphics sit where the words pop:
                    # rewrite the captions file with no words in it
                    build_ass([], credit, dur, tmp / "caps.ass")
                    band_taken = True
                    print("[edit] the footage has its own text or "
                          "graphics where the words go, or captions "
                          "itself — no speech captions", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"::warning::[edit] line spot failed "
                      f"({type(e).__name__}) — bottom third", flush=True)
                line_y = caption_line.LINE_Y
        try:
            # make every sound now, so a synth failure drops the moves
            # rather than the render
            moves_mod.audio_graph(mv, "0:a", 1, dur, "amv")
        except Exception as e:  # noqa: BLE001
            print(f"::warning::[edit] move sounds failed "
                  f"({type(e).__name__}) — no moves", flush=True)
            # the opening push makes no sound: it stays
            mv = moves_mod.plan({"push": _mdirect.get("push")}, dur)
        # A PUNCH-IN KEEPS THE FACE IN FRAME (the judge, 2026-12-15: "the
        # punch-in at 8s crops the speaker's face out of frame"): every
        # hit and the push are aimed at the face measured on the final
        # picture at their own seconds, and capped to keep it whole
        if auto and (mv["hits"] or mv.get("push")):
            try:
                ledger_ae["aim"] = moves_mod.aim(
                    mv, lambda a, b: subject_box(src, plain_vf, a,
                                                 min(b, dur), head=_head),
                    CANVAS_W, CANVAS_H)
                for _note in ledger_ae["aim"]:
                    print(f"[edit] {_note}", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"::warning::[edit] aiming the moves failed "
                      f"({type(e).__name__}) — no camera moves", flush=True)
                for _k in mv["hits"]:
                    _k["peak"] = 0.0
                if mv.get("push"):
                    mv["push"]["peak"] = 0.0
        # the THING they're talking about, shown for a few seconds when
        # it is named (operator, 2026-10-09: "put a picture of the stock
        # he is talking about as a layover ... so they can get it") —
        # only an exact match is shown (third_capture/show_it.py)
        from third_capture import show_it
        shows = []
        if auto and direct and direct.get("show"):
            shows = show_it.ready(show_it.plan(direct["show"], dur,
                                               offset=t0), tmp, when)
        ledger_ae["shown"] = [f"{s['thing']}@{s['at']}" for s in shows]
        # FOOTAGE of who they are talking about, cut in while the voice
        # carries on (operator, 2026-10-17: "when Russ is talking about KD
        # ... show highlights of the two together") — only footage the
        # brain checked (third_capture/cut_in.py, funnel/find_footage.py)
        from third_capture import cut_in
        cuts = []
        if auto and direct and (direct.get("broll") or direct.get("fill")):
            # each on the word that names it (cut_in.snap); `fill` is the
            # b-roll a talking cut gets where nothing else is cut in
            # (sports_samples.fill), planned after what they talk about
            cuts = cut_in.ready(cut_in.plan(
                cut_in.snap(list(direct.get("broll") or [])
                            + list(direct.get("fill") or []),
                            words, offset=t0), dur,
                offset=t0,
                # never over the zoom on the reaction: that is the payoff
                clear=[float(k["at"]) for k in mv["hits"]]),
                tmp, title=hook)
        if cuts and line_png:
            # OUR LINE STAYS where the cut-in leaves its band clear, and
            # steps off only on a collision (cut_in.line_room, measured)
            try:
                from PIL import Image as _Img2
                with _Img2.open(line_png) as _im2:
                    _band_h = _im2.height
                cuts = cut_in.line_room(cuts, line_y, _band_h, CANVAS_W,
                                        CANVAS_H)
            except Exception as e:  # noqa: BLE001
                print(f"::warning::[edit] line room failed "
                      f"({type(e).__name__}) — the line steps off",
                      flush=True)
        if cuts and _spoken and not (own_subs or band_taken):
            # NOTHING OF OURS ON THE CUT-IN (2026-12-04: the judge held
            # Baker Mayfield, Joey McGuire and Herbstreit for "our line is
            # printed over the TV scorebug during the game b-roll"). A
            # broadcast cut in fills the frame with its own scorebug and
            # chyron, so for its seconds our words step off, and our line
            # too unless its band is measured clear (cut_in.line_room).
            build_ass(cut_in.clear_of(_spoken, cuts), credit, dur,
                      tmp / "caps.ass")
        ledger_ae["cut_in"] = [f"{c['who']}@{c['at']}" for c in cuts]
        ledger_ae["cut_in_s"] = round(sum(float(c.get("secs") or 0)
                                          for c in cuts), 2)
        _bed = mv["bed"]
        ledger_ae["mood"] = _bed["move"] if _bed else None
        ledger_ae["mood_at"] = _bed["at"] if _bed else None
        ledger_ae["moves"] = moves_mod.summary(mv)
        print(f"[edit] moves: {', '.join(ledger_ae['moves']) or 'none'}",
              flush=True)
        ledger_ae["own_captions"] = own_subs
        ledger_ae["band_taken"] = band_taken
        take_ass = None
        if tk:
            # THE VOICE IS PAID FOR HERE, LAST: the footage has been read
            # by now, and a cut that captions itself (not one a repair
            # only turned our captions off on) is never voiced when the
            # run will refuse it (take.voice)
            _planned = tk
            try:
                tk, _take_why = take_mod.voice(
                    tk, captioned=bool(own_subs) and str(
                        (direct or {}).get("speech") or "") != "off")
            except Exception as e:  # noqa: BLE001
                tk, _take_why = None, f"the voice failed ({type(e).__name__})"
                print(f"::warning::[edit] the take's voice failed "
                      f"({type(e).__name__}) — no take", flush=True)
            # THE CUT ENDS ON THE MEASURED LINE: its end was carried for
            # the longest close the caps allow; what the voiced line did
            # not need (all of it, when no close came) is not rendered
            _back = take_mod.handed_back(_planned, tk)
            if 0 < _back < dur - 1.0:
                dur -= _back
                t1 -= _back
                print(f"[take] the cut ends {_back:.1f}s sooner: the "
                      "closing line did not need them", flush=True)
            if not (tk and tk["lines"]) and words is not _take_words \
                    and not (own_subs or band_taken):
                # no voice came up over the cut after all: the clip's own
                # words go back where they stepped off for it
                words = _take_words
                build_ass(cut_in.clear_of(words, cuts) if cuts else words,
                          credit, dur, tmp / "caps.ass")
        if tk and tk["lines"]:
            try:
                # the narrator's words, in our colour; off the speech band
                # when the footage carries its own words there
                take_ass = take_mod.build_ass(
                    tk, tmp / "take.ass",
                    y=take_y(own_subs or band_taken,
                             line_y if line_png else None, _lh))
            except Exception as e:  # noqa: BLE001
                print(f"::warning::[edit] the take's captions failed "
                      f"({type(e).__name__}) — no take", flush=True)
                tk = None

        # §9: a 0.25s audio fade-out — the clip breathes out instead of the
        # audio slamming shut on the final frame
        afade = (f"loudnorm=I=-14:TP=-1.5,"
                 f"afade=t=out:st={max(0.0, dur - 0.25):.2f}:d=0.25")
        _has_moves = bool(mv["hits"] or mv["bed"] or mv.get("push")
                          or line2_png or shows or cuts)

        def _compose(with_line: bool, with_mood: bool) -> tuple[str, list]:
            """(filter_complex, extra_input_paths); it ends in [vout] and
            [aout]. with_mood carries every move."""
            vf0, inputs = base_vf, []
            if with_mood:
                # the camera and the colour act on the PICTURE, under the
                # captions, so the words neither zoom nor go grey
                pre = ",".join(f for f in (
                    moves_mod.camera(mv, CANVAS_W, CANVAS_H),
                    moves_mod.look(mv)) if f)
                # the footage goes in UNDER the camera and the colour, so
                # a sad turn greys it too, and under the words
                under, seg = "base", []
                for i, ci in enumerate(cuts):
                    inputs.append(ci["mp4"])
                    seg.append(cut_in.overlay(under, len(inputs), ci,
                                              CANVAS_W, CANVAS_H, f"cb{i}"))
                    under = f"cb{i}"
                if seg or pre:
                    vf0 = vf0.replace("[base]ass=", "".join(
                        f"{x};" for x in seg)
                        + f"[{under}]{pre + ',' if pre else ''}ass=")
            parts, cur = [vf0], "capped"
            if with_line and line_png:
                off = cut_in.off_expr(cuts) if with_mood else ""
                inputs.append(line_png)
                if with_mood and line2_png:
                    a2 = mv["line2"]["at"]
                    parts.append(f"[{cur}][{len(inputs)}:v]overlay=0:"
                                 f"{line_y}:"
                                 f"enable='lt(t,{a2:.2f}){off}'[ln1]")
                    inputs.append(line2_png)
                    parts.append(f"[ln1][{len(inputs)}:v]overlay=0:"
                                 f"{line_y}:"
                                 f"enable='gte(t,{a2:.2f}){off}'[ln]")
                else:
                    parts.append(f"[{cur}][{len(inputs)}:v]overlay=0:"
                                 f"{line_y}"
                                 + (f":enable='1{off}'" if off else "")
                                 + "[ln]")
                cur = "ln"
            if with_mood:
                for i, sh in enumerate(shows):
                    inputs.append(sh["png"])
                    parts.append(show_it.overlay(cur, len(inputs), sh,
                                                 f"sh{i}"))
                    cur = f"sh{i}"
            if tk and tk["lines"] and take_ass:
                parts.append(f"[{cur}]ass={take_ass}:fontsdir={FONTS_DIR}"
                             "[tkv]")
                cur = "tkv"
            parts.append(f"[{cur}]null[vout]")
            a_in = "0:a"
            if with_mood and (mv["hits"] or mv["bed"]):
                frag, files = moves_mod.audio_graph(
                    mv, "0:a", len(inputs) + 1, dur, "amood")
                inputs += files
                parts.append(frag)
                a_in = "amood"
            if tk and tk["lines"] and take_ass:
                # the clip ducks under our voice (take.audio_graph)
                frag, files = take_mod.audio_graph(
                    tk, a_in, len(inputs) + 1, "atake")
                inputs += files
                parts.append(frag)
                a_in = "atake"
            parts.append(f"[{a_in}]{afade}[aout]")
            return ";".join(parts), inputs

        def _render(chain: str, extra_inputs: list | None = None) -> bool:
            cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src)]
            for p in (extra_inputs or []):
                cmd += ["-i", str(p)]
            cmd += ["-filter_complex", chain, "-map", "[vout]",
                    "-map", "[aout]",
                    # cap the container at the cut length: without -t, an
                    # audio stream that outlasts the video (yt-dlp recode)
                    # extends the file with picture-less tail — the afade
                    # timing and QA's AV_DRIFT allowance both assume `dur`
                    "-t", f"{dur:.3f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                    "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "160k", str(out_path)]
            try:
                _run(cmd)
                return True
            except Exception:  # noqa: BLE001
                return False

        full_chain, full_inputs = _compose(with_line=True, with_mood=True)
        line_chain, line_inputs = _compose(with_line=True, with_mood=False)
        _a = f";[0:a]{afade}[aout]"
        caps_vf = base_vf.replace("[capped]", "[vout]") + _a
        plain_vf = plain_vf + _a

        # Render ladder — a clip must ALWAYS ship. Full (captions + line +
        # mood) -> line without the mood -> captions only -> plain reframe
        # -> raw re-encode. Record what shipped.
        if _render(full_chain, full_inputs):
            render_level = "full"
        elif _has_moves and _render(line_chain, line_inputs):
            render_level = "text_only"
        elif _render(caps_vf):
            render_level = "captions_only"
        elif _render(plain_vf):
            render_level = "plain"
        else:
            # LAST-RESORT RUNG — its whole premise is "a clip must ALWAYS
            # ship", so it must produce something QA can pass.
            # `pad` defaults to BLACK, which on a 16:9 source is 68% of
            # the frame — the letterbox check used to reject exactly this,
            # making the guaranteed-ship rung guaranteed to fail. It now
            # blur-fills like every other rung (same graph, no captions,
            # no overlays), so the fallback is a plainer video rather than
            # a mechanically-defective one. It also carries the same -t cap
            # as every other rung; without it this branch could still emit
            # the picture-less audio tail the cap was added to prevent,
            # which then trips the a/v-drift check too.
            _raw_vf = (f"[0:v]scale={CANVAS_W}:{CANVAS_H}:"
                       "force_original_aspect_ratio=increase,"
                       f"crop={CANVAS_W}:{CANVAS_H},gblur=sigma=28,"
                       "eq=brightness=-0.03[bg];"
                       f"[0:v]scale={CANVAS_W}:{CANVAS_H}:"
                       "force_original_aspect_ratio=decrease[fg];"
                       "[bg][fg]overlay=(W-w)/2:(H-h)/2[vout]")
            _raw_cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src),
                        "-filter_complex", _raw_vf, "-map", "[vout]",
                        "-map", "0:a?",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                        "-pix_fmt", "yuv420p", "-r", "30",
                        "-c:a", "aac", "-b:a", "160k"]
            if dur and dur > 0:
                _raw_cmd += ["-t", f"{dur:.3f}"]
            _run(_raw_cmd + [str(out_path)])
            render_level = "raw"
        if render_level != "full":
            ledger_ae["render_fallback"] = render_level
        # the take is in the two rungs that carry the line; a plainer
        # rung shipped without it, and the ledger says so
        _laid = tk if render_level in ("full", "text_only") else None
        if _laid and _laid.get("tail"):
            # THE SOURCE ENDS ON ITS PAYOFF: the closing line plays over
            # checked footage of who the cut is about, joined after it,
            # never footage this cut already cut in (take.tail). A cut
            # with a tribute montage ends on that instead.
            if _outro:
                _take_why = "the cut ends on its tribute montage"
            else:
                # first over seconds of THIS video the cut does not show
                # (measured, never a frame the cut shows), then b-roll
                _sp = (direct or {}).get("spliced") or {}
                if _sp.get("source") and _sp.get("spans") \
                        and Path(str(_sp["source"])).exists():
                    # a spliced cut: what lies between and before its
                    # spans, in the video they were taken from
                    _own = {"path": str(_sp["source"]),
                            "shown": [list(x) for x in _sp["spans"]],
                            "after": False}
                else:
                    _own = {"path": str(raw), "shown": [[t0, t1]],
                            "dur": src_dur,
                            "card_at": (direct or {}).get("card_at")}
                _take_tail, _take_why = take_mod.tail(
                    out_path, _laid, tmp / "take_tail", w=CANVAS_W,
                    h=CANVAS_H, used=cuts, title=hook,
                    y=take_y(own_subs or band_taken,
                             line_y if line_png else None, _lh),
                    source=_own)
            if _take_tail:
                dur += _take_tail["duck"][1] - _take_tail["duck"][0]
            else:
                print(f"[take] closing line dropped: {_take_why}",
                      flush=True)
        ledger_ae["take"] = take_mod.summary(_laid, tail_line=_take_tail,
                                             why=_take_why)
        if _take_spec and not ledger_ae["take"]:
            ledger_ae["take"] = {"skipped": (
                (_take_why or _take_spec.get("close_skipped")
                 or "no room in the cut")
                if render_level in ("full", "text_only")
                else f"the render fell back to {render_level}")}
        ledger_ae["outro"] = None
        if _outro:
            ledger_ae["outro"] = outro_mod.build(
                out_path, _outro, tmp, w=CANVAS_W, h=CANVAS_H,
                line_png=line_png, line_y=line_y if line_png else None,
                title=hook)
            if ledger_ae["outro"]:
                dur += ledger_ae["outro"]["secs"]

    return {"kind": "twitch_clip", "credit": credit,
            "render_level": render_level,
            "cut": [t0, t1], "duration_s": round(dur, 2),
            "opening_trim_s": opening_adv, "closing_trim_s": closing_trim,
            "caption_words": len(words), "hook": hook,
            # NAME THE REFRAME BY WHAT IT ACTUALLY IS. This said "face"
            # for ANY reframe, which was true while every reframe mode was
            # face-driven (closeup/two_shot/split/stacked). The action crop
            # is aimed at MOTION and by definition runs when no face is
            # trackable — labelling it "face" makes clip_qa run its
            # face-visibility check and reject it for containing no face,
            # which is every clip the crop exists to serve. Caught by
            # scripts/smoke_third.py before it reached the channel.
            "reframe": ("blur" if reframed is None else
                        (sp_summary or {}).get("layout") or "face"),
            # the music it plays, by track, with the credit its licence asks
            "music": [{"track": _songs.track_id(f), "credit": _songs.credit(f)}
                      for f in _songs.used()],
            **ledger_ae}
