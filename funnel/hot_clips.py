"""The clips the INTERNET already found entertaining.

Operator, 2026-10-10, after backtest 18 (fourteen stories that hung
together, best 74): *"None of them are entertaining is the issue."* The
story arm was building from each streamer's own most-viewed clips, and a
streamer's top clip of the week is often just their least boring minute.
What strangers actually found funny, shocking or dramatic is already
voted on in public: r/LivestreamFail's top posts are Twitch clips the
whole streamer-watching internet upvoted, each with a title that says in
plain words what happens ("xQc loses it all on a meme coin").

    livestreamfail(period="week") -> [{slug, url, post_title, upvotes,
                                       comments, permalink, created}]

Twitch clip posts only (clips.twitch.tv/<slug>, twitch.tv/<ch>/clip/<slug>),
best first. Reddit's app-only OAuth (REDDIT_CLIENT_ID/SECRET, the media
funnel's token) when set, the public JSON otherwise; nothing on failure.
A shared capability: any channel looking for what is entertaining on
stream right now can call it.

    about(query, period="month") -> [{url, platform, post_title, upvotes,
                                      comments, permalink, created}]

THE OTHER SIDE (operator, 2026-10-10, of the Kai Cenat / Reggie saga:
*"take whoever made those allegations originally, that stream, take a
clip from there, and then go to Kai's stream of him saying, oh, this is
bullshit ... here's part two ... Kai saying part two came and there was
no evidence. Like, that's a story"*). The channel only ever discovered
the Twitch clips of the streamers it follows, so it held Kai's half of
that feud for weeks and never once the other half: Reggie's videos are
not on Twitch. `about()` searches r/LivestreamFail for everything posted
about a person, on ANY platform yt-dlp can download (Twitch, Kick,
YouTube, X, Streamable, TikTok, Reddit's own video), oldest first, so a
back-and-forth across two people's channels arrives as its turns.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

SUB = "LivestreamFail"
TIMEOUT = 15

_SLUG = re.compile(
    r"(?:clips\.twitch\.tv/(?:embed\?clip=)?|twitch\.tv/[^/\s]+/clip/)"
    r"([A-Za-z0-9_-]{6,120})")


def clip_slug(url: str) -> str | None:
    """The Twitch clip id in a clip URL, else None."""
    m = _SLUG.search(str(url or ""))
    return m.group(1) if m else None


# Where a post's video lives, by host. Everything here downloads with
# yt-dlp; a link to an article or an image is not footage.
_VIDEO_HOSTS = (("clips.twitch.tv", "twitch"), ("twitch.tv", "twitch"),
                ("kick.com", "kick"), ("youtube.com", "youtube"),
                ("youtu.be", "youtube"), ("streamable.com", "streamable"),
                ("twitter.com", "x"), ("x.com", "x"),
                ("tiktok.com", "tiktok"), ("v.redd.it", "reddit"))


def video_link(post: dict) -> tuple[str, str] | None:
    """(url, platform) of the footage a post links to, else None. A
    Reddit-hosted video is downloaded from the post itself."""
    url = str(post.get("url_overridden_by_dest") or post.get("url") or "")
    low = url.lower()
    for host, platform in _VIDEO_HOSTS:
        if host in low:
            if platform == "reddit":
                return ("https://www.reddit.com"
                        + str(post.get("permalink") or ""), "reddit")
            if platform == "youtube" and "/channel/" in low:
                return None
            return url, platform
    return None


# Reddit refuses an anonymous JSON request from a cloud runner (backtest
# 19, 2026-10-10: both listings HTTPError, 0 clips — the internet seeds
# never reached the director). So every read tries, in order: the API
# (app-only OAuth when REDDIT_CLIENT_ID/SECRET are set, else public), the
# PullPush (a public archive of Reddit posts), then the subreddit's public
# RSS feed of the same listing. Each returns Reddit's own listing shape, and
# the run says which one answered.
_PERIOD_S = {"hour": 3600, "day": 86400, "week": 7 * 86400,
             "month": 30 * 86400, "year": 365 * 86400}


def _fetch(url: str, headers: dict, timeout: float = TIMEOUT) -> bytes:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _err(e: BaseException) -> str:
    """`HTTPError 403`, not `HTTPError`: 2026-11-18/19 every route refused
    the sports run for two days and the log never said whether Reddit was
    rate-limiting (429, wait) or blocking the runner (403, authenticate)."""
    code = getattr(e, "code", None)
    return f"{type(e).__name__}{f' {code}' if code else ''}"


def _get(path: str) -> dict | None:
    from funnel import media_funnel
    token = media_funnel._reddit_token()
    host = "https://oauth.reddit.com" if token else "https://www.reddit.com"
    headers = {"User-Agent": media_funnel._UA_REDDIT}
    if token:
        headers["Authorization"] = f"bearer {token}"
    try:
        return json.loads(_fetch(f"{host}{path}", headers)
                          .decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[hot_clips] {path.split('?')[0]} "
              f"API failed ({_err(e)})", flush=True)
        return None


_ENTRY = re.compile(r"<entry>(.*?)</entry>", re.S)


def _from_atom(xml: str) -> dict:
    """Reddit's Atom feed as its JSON listing shape: title, permalink,
    the post's own link (the "[link]" in the entry body), time. No vote
    counts — a feed keeps the listing's ORDER, which is the ranking."""
    import html
    from datetime import datetime
    kids = []
    for body in _ENTRY.findall(xml or ""):
        title = re.search(r"<title>(.*?)</title>", body, re.S)
        link = re.search(r'<link href="([^"]+)"', body)
        content = html.unescape((re.search(
            r"<content[^>]*>(.*?)</content>", body, re.S) or [None, ""])[1])
        out = re.search(r'<a href="([^"]+)">\[link\]</a>', content)
        when = re.search(r"<(?:published|updated)>([^<]+)<", body)
        try:
            ts = datetime.fromisoformat(when.group(1)).timestamp() \
                if when else 0.0
        except ValueError:
            ts = 0.0
        perm = html.unescape(link.group(1)) if link else ""
        kids.append({"data": {
            "title": html.unescape(title.group(1)) if title else "",
            "url": html.unescape(out.group(1)) if out else perm,
            "permalink": re.sub(r"^https?://[^/]+", "", perm),
            "created_utc": ts}})
    return {"data": {"children": kids}}


def _rss(path: str, sub: str = SUB) -> dict | None:
    from funnel import media_funnel
    tail = path.replace(".json?", ".rss?", 1)
    hdr = {"User-Agent": media_funnel._UA_REDDIT}
    tails = [tail]
    m = re.match(r"^(/r/[^/]+)/(top|new|hot)\.rss\?(.*)$", tail)
    if m:
        tails.append(f"{m.group(1)}/{m.group(2)}/.rss?{m.group(3)}")
    for host, t in [(h, t) for t in tails
                    for h in ("https://www.reddit.com",
                              "https://old.reddit.com")]:
        got = _rss_at(host + t, hdr, sub)
        if got is not None:
            return got
    return None


def _rss_at(url: str, hdr: dict, sub: str) -> dict | None:
    import time as _t
    import urllib.error as urllib_error
    try:
        try:
            raw = _fetch(url, hdr)
        except urllib_error.HTTPError as e:
            # Reddit answers a second feed request inside a few seconds
            # with 429 (backtest 20: the week listing answered, the month
            # one 429'd, and every other-side search was then skipped)
            if e.code != 429:
                raise
            _t.sleep(min(float(e.headers.get("Retry-After") or 8), 15))
            raw = _fetch(url, hdr)
        got = _from_atom(raw.decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[hot_clips] r/{sub} RSS failed at "
              f"{urllib.parse.urlparse(url).netloc} ({_err(e)})",
              flush=True)
        return None
    return got


def _pullpush(query: str | None, period: str, limit: int,
              sub: str = SUB) -> dict | None:
    import time as _t
    q = {"subreddit": sub, "size": min(int(limit), 100),
         "after": int(_t.time() - _PERIOD_S.get(period, _PERIOD_S["week"])),
         "sort_type": "score", "sort": "desc"}
    if query:
        q["q"] = query
    url = ("https://api.pullpush.io/reddit/search/submission/?"
           + urllib.parse.urlencode(q))
    from urllib.error import HTTPError
    try:
        try:
            raw = _fetch(url, {"User-Agent": "shorts-pipeline/1.0"})
        except HTTPError as e:
            # a 429 is "wait", not "never": one wait before giving up
            if e.code != 429:
                raise
            _t.sleep(min(float(e.headers.get("Retry-After") or 10), 20))
            raw = _fetch(url, {"User-Agent": "shorts-pipeline/1.0"})
        data = json.loads(raw.decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[hot_clips] PullPush failed "
              f"({_err(e)})", flush=True)
        return None
    posts = data.get("data") if isinstance(data, dict) else None
    if not isinstance(posts, list):
        return None
    return {"data": {"children": [{"data": p} for p in posts]}}


def _arctic(period: str, limit: int, sub: str = SUB,
            query: str | None = None) -> dict | None:
    """Arctic Shift (a free, live public archive of Reddit) as Reddit's
    own listing shape, most upvoted first. It lists by time only, so the
    whole `period` is paged in (up to ARCTIC_PAGES x 100 posts) and ranked
    here by score, then comments.

    Added 2026-11-23: from 11-18 on the API 403'd, the feed 404/429'd and
    PullPush 429'd on every sub, and Baller Bro posted nothing for six
    days. A route that does not share Reddit's or PullPush's runner block
    is the difference between a day of posts and none."""
    import time as _t
    since = int(_t.time() - _PERIOD_S.get(period, _PERIOD_S["week"]))
    posts = None
    # 2026-11-24 the first shape (sort=desc from `after`) answered 422 on
    # r/nfl and the route was dropped for the run. The README documents no
    # 422; a busy sub's query can time out. So each shape is tried in turn
    # (newest-first, oldest-first, then a day at a time), the server's own
    # words are logged, and the shape that answers is kept for the run.
    shapes = list(ARCTIC_SHAPES)
    if _ARCTIC_OK:
        shapes.remove(_ARCTIC_OK[0])
        shapes.insert(0, _ARCTIC_OK[0])
    for shape in shapes:
        posts = _arctic_pages(shape, sub, since, query)
        if posts is not None:
            _ARCTIC_OK[:] = [shape]
            break
    if not posts:
        return None
    posts.sort(key=lambda p: (-int(p.get("score") or 0),
                              -int(p.get("num_comments") or 0)))
    return {"data": {"children": [{"data": p} for p in posts[:max(
        int(limit), 100)]]}}


ARCTIC_PAGES = 10
ARCTIC_SHAPES = ("desc", "asc", "daily")
_ARCTIC_OK: list = []


def _arctic_get(q: dict, sub: str) -> list | None:
    """One Arctic Shift page, or None (the server's reason logged)."""
    url = ("https://arctic-shift.photon-reddit.com/api/posts/search?"
           + urllib.parse.urlencode(q))
    try:
        data = json.loads(_fetch(url, {"User-Agent": "shorts-pipeline/1.0"})
                          .decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")[:200]  # type: ignore
        except Exception:  # noqa: BLE001
            pass
        print(f"::warning::[hot_clips] r/{sub} Arctic Shift failed "
              f"({_err(e)}) {body!r} for {sorted(q)}", flush=True)
        return None
    page = data.get("data") if isinstance(data, dict) else None
    if isinstance(data, dict) and data.get("error"):
        print(f"::warning::[hot_clips] r/{sub} Arctic Shift said "
              f"{str(data.get('error'))[:200]!r}", flush=True)
        return None
    return [p for p in page if isinstance(p, dict)] \
        if isinstance(page, list) else []


def _arctic_pages(shape: str, sub: str, since: int,
                  query: str | None) -> list | None:
    """Every post in r/`sub` since `since`, paged in one `shape`; None
    when the first page is refused."""
    import time as _t
    base = {"subreddit": sub, "limit": 100}
    if query:
        base["title"] = query
    posts: list = []
    if shape == "daily":
        now = int(_t.time())
        for lo in range(since, now, 86400):
            page = _arctic_get(dict(base, after=lo, before=min(lo + 86400,
                                                                now)), sub)
            if page is None:
                if not posts and lo == since:
                    return None
                continue
            posts += page
        return posts
    cursor = None
    for _ in range(ARCTIC_PAGES):
        q = dict(base, sort=shape, after=since)
        if cursor:
            q["before" if shape == "desc" else "after"] = cursor
        page = _arctic_get(q, sub)
        if page is None:
            return None if not posts else posts
        posts += page
        if len(page) < 100:
            break
        stamps = [float(p.get("created_utc") or 0) for p in page]
        cursor = int(min(stamps) if shape == "desc" else max(stamps))
        if not cursor:
            break
    return posts


# A route that failed once is not asked again this run: the story pool
# searches seventy names, and a host that hangs for TIMEOUT on each would
# spend the run's whole budget waiting (PR 594's CI did exactly that).
_DEAD: set[str] = set()


def _first(path: str, query: str | None, period: str,
           limit: int, sub: str = SUB) -> dict | None:
    # PullPush before RSS: it carries scores and the over_18 flag; a feed
    # carries neither.
    for name, fn in (("api", lambda: _get(path)),
                     ("pullpush", lambda: _pullpush(query, period, limit,
                                                    sub)),
                     ("arctic", lambda: _arctic(period, limit, sub,
                                                query)),
                     ("rss", lambda: _rss(path, sub))):
        if name in _DEAD:
            continue
        try:
            got = fn()
        except Exception as e:  # noqa: BLE001
            # a route's own bug never ends discovery (2026-11-24: a local
            # `import urllib.error` shadowed `urllib` in _pullpush and the
            # UnboundLocalError killed every sports run before Arctic Shift
            # was ever asked)
            print(f"::warning::[hot_clips] {name} crashed "
                  f"({type(e).__name__}: {e})", flush=True)
            got = None
        if got is None:
            _DEAD.add(name)
            continue
        if (got.get("data") or {}).get("children"):
            if name != "api":
                print(f"[hot_clips] r/{sub} answered by {name}", flush=True)
            return got
    return None


def _listing(period: str, limit: int) -> dict | None:
    return _first(f"/r/{SUB}/top.json?t={period}&limit={limit}&raw_json=1",
                  None, period, limit)


def _search(query: str, period: str, limit: int) -> dict | None:
    q = urllib.parse.quote(query)
    return _first(f"/r/{SUB}/search.json?q={q}&restrict_sr=1"
                  f"&sort=relevance&t={period}&limit={limit}&raw_json=1",
                  query, period, limit)


_LSF_CACHE: dict = {}


def livestreamfail(period: str = "week", limit: int = 100) -> list[dict]:
    """r/LivestreamFail's top Twitch clips for `period`, most upvoted
    first. [] when Reddit cannot be reached. Remembered for the run: the
    RSS fallback answers once and refuses a second read, and the Twitch
    channel's story and clip arms both ask."""
    if (period, limit) in _LSF_CACHE:
        return [dict(c) for c in _LSF_CACHE[(period, limit)]]
    out = _livestreamfail(period, limit)
    if out:
        _LSF_CACHE[(period, limit)] = out
    return [dict(c) for c in out]


def _livestreamfail(period: str, limit: int) -> list[dict]:
    data = _listing(period, limit) or {}
    out, seen = [], set()
    for ch in ((data.get("data") or {}).get("children") or []):
        p = ch.get("data") or {}
        if p.get("over_18") or p.get("removed_by_category"):
            continue
        slug = clip_slug(p.get("url") or p.get("url_overridden_by_dest"))
        if not slug or slug in seen:
            continue
        seen.add(slug)
        out.append({"slug": slug,
                    "url": f"https://clips.twitch.tv/{slug}",
                    "post_title": str(p.get("title") or "")[:200],
                    "upvotes": int(p.get("ups") or p.get("score") or 0),
                    "comments": int(p.get("num_comments") or 0),
                    "permalink": "https://www.reddit.com"
                                 + str(p.get("permalink") or ""),
                    "created": float(p.get("created_utc") or 0)})
    out.sort(key=lambda c: -c["upvotes"])
    return out


def about(query: str, period: str = "month", limit: int = 50) -> list[dict]:
    """Every r/LivestreamFail post about `query` (a person, usually) that
    links to footage on any platform, OLDEST FIRST — a feud reads in the
    order it was said. [] when Reddit cannot be reached."""
    data = _search(query, period, limit) or {}
    out, seen = [], set()
    for ch in ((data.get("data") or {}).get("children") or []):
        p = ch.get("data") or {}
        if p.get("over_18") or p.get("removed_by_category"):
            continue
        link = video_link(p)
        if not link or link[0] in seen:
            continue
        seen.add(link[0])
        out.append({"url": link[0], "platform": link[1],
                    "slug": clip_slug(link[0]),
                    "post_title": str(p.get("title") or "")[:200],
                    "upvotes": int(p.get("ups") or p.get("score") or 0),
                    "comments": int(p.get("num_comments") or 0),
                    "permalink": "https://www.reddit.com"
                                 + str(p.get("permalink") or ""),
                    "created": float(p.get("created_utc") or 0)})
    out.sort(key=lambda c: c["created"])
    return out


def _seconds(post: dict) -> float:
    """A Reddit-hosted video's length, from the post itself (0 = unknown).
    Every listing shape carries it under media/secure_media."""
    for k in ("secure_media", "media"):
        rv = ((post.get(k) or {}) if isinstance(post.get(k), dict)
              else {}).get("reddit_video") or {}
        try:
            if float(rv.get("duration") or 0) > 0:
                return float(rv["duration"])
        except (TypeError, ValueError):
            pass
    return 0.0


def _video(post: dict) -> dict:
    """{"video": where a Reddit-hosted video's files are}, from the post
    the listing already holds (`funnel.reddit_video.record`), or {}: the
    download then needs neither reddit.com nor a guessed file name."""
    try:
        from funnel import reddit_video
        rec = reddit_video.record(post)
    except Exception:  # noqa: BLE001
        rec = {}
    return {"video": rec} if rec else {}


def top_videos(sub: str, period: str = "week",
               limit: int = 100) -> list[dict]:
    """Any subreddit's top posts for `period` that link to footage on a
    platform yt-dlp downloads, most upvoted first (a feed carries no
    votes, so there the listing's own order stands): [{url, platform,
    media, post_title, upvotes, comments, permalink, created, sub}].
    `media` is the v.redd.it address of a Reddit-hosted video (what
    `funnel.reddit_video.fetch` reads when reddit.com refuses the
    runner), else the url. Same routes as r/LivestreamFail (API, PullPush,
    RSS). [] when Reddit cannot be reached.

    Shared capability: Baller Bro's sports moments (operator, 2026-10-11)
    are r/nba, r/nfl, r/soccer... read exactly as the Twitch channel
    reads r/LivestreamFail."""
    data = _first(f"/r/{sub}/top.json?t={period}&limit={limit}&raw_json=1",
                  None, period, limit, sub) or {}
    out, seen = [], set()
    for ch in ((data.get("data") or {}).get("children") or []):
        p = ch.get("data") or {}
        if p.get("over_18") or p.get("removed_by_category"):
            continue
        link = video_link(p)
        if not link or link[0] in seen:
            continue
        seen.add(link[0])
        raw = str(p.get("url_overridden_by_dest") or p.get("url") or "")
        out.append({"url": link[0], "platform": link[1],
                    "media": raw if "v.redd.it" in raw.lower() else link[0],
                    "post_title": str(p.get("title") or "")[:200],
                    "upvotes": int(p.get("ups") or p.get("score") or 0),
                    "comments": int(p.get("num_comments") or 0),
                    "permalink": "https://www.reddit.com"
                                 + str(p.get("permalink") or ""),
                    "created": float(p.get("created_utc") or 0),
                    "sub": sub,
                    "seconds": _seconds(p), **_video(p)})
    out.sort(key=lambda c: -c["upvotes"])
    return out


def reddit_videos(query: str, period: str = "all",
                  limit: int = 25) -> list[dict]:
    """Every Reddit post (any subreddit) that matches `query` and is a
    Reddit-hosted video, top first: [{url, media, post_title, permalink,
    sub, created}], `media` being the v.redd.it address
    `funnel.reddit_video.fetch` downloads. Reddit's own site search, read
    as RSS (the JSON API refuses runners). [] when Reddit cannot be read.

    Shared capability: footage of a named moment when YouTube refuses the
    runner and every free converter does too (2026-10-21) — r/nba,
    r/nbaclips, r/sports... carry the plays themselves, and v.redd.it
    serves them to anyone."""
    query = str(query or "").strip()
    if not query:
        return []
    # Reddit's search takes site: — without it a moment's name returns the
    # discussion threads about it (19 of 25 for "Kobe 81 points")
    kids = []
    for site in ("v.redd.it", "streamable.com"):
        q = urllib.parse.quote(f"{query} site:{site}")
        got = _rss(f"/search.json?q={q}&sort=top&t={period}&type=link"
                   f"&limit={int(limit)}", "all") or {}
        kids += (got.get("data") or {}).get("children") or []
    out, seen, hosts = [], set(), {}
    for ch in kids:
        p = ch.get("data") or {}
        url = str(p.get("url") or "")
        host = urllib.parse.urlparse(url).netloc.lower()
        hosts[host] = hosts.get(host, 0) + 1
        # Reddit's own videos and streamable (r/nba's highlight host) — both
        # download from a runner; YouTube links are what refuses it
        if not any(h in host for h in ("v.redd.it", "streamable.com")) \
                or url in seen:
            continue
        seen.add(url)
        perm = str(p.get("permalink") or "")
        m = re.match(r"/r/([^/]+)/", perm)
        out.append({"url": url, "media": url,
                    "post_title": str(p.get("title") or "")[:200],
                    "permalink": "https://www.reddit.com" + perm,
                    "sub": m.group(1) if m else "",
                    "created": float(p.get("created_utc") or 0)})
    print(f"[hot_clips] reddit search {query[:50]!r}: {len(out)} "
          f"video post(s) of {sum(hosts.values())} "
          f"({', '.join(f'{h} {n}' for h, n in sorted(hosts.items(), key=lambda x: -x[1])[:6])})",
          flush=True)
    return out


# ---- the other side, searched for by name -------------------------------

def _yt(params: dict) -> dict:
    import os
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        return {}
    url = ("https://www.googleapis.com/youtube/v3/" + params.pop("_api")
           + "?" + urllib.parse.urlencode({**params, "key": key}))
    try:
        return json.loads(_fetch(url, {"User-Agent": "shorts-pipeline/1.0"})
                          .decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[hot_clips] YouTube search failed "
              f"({type(e).__name__} {getattr(e, 'code', '')})", flush=True)
        return {}


def _ytsearch(query: str, n: int = 15) -> list[dict]:
    """YouTube's own search page through yt-dlp (no API key, no quota):
    the Data API's daily quota ran out on 2026-10-22 and every montage
    fell back to this month's Reddit posts. [{id, title, channel,
    duration}]; [] when it fails."""
    import subprocess
    try:
        out = subprocess.run(
            ["yt-dlp", "--flat-playlist", "-J", "--no-warnings",
             f"ytsearch{n}:{query}"], capture_output=True, text=True,
            timeout=90)
        return [{"id": e.get("id"), "title": e.get("title") or "",
                 "channel": e.get("channel") or e.get("uploader") or "",
                 "duration": int(e.get("duration") or 0)}
                for e in (json.loads(out.stdout or "{}").get("entries") or [])
                if e.get("id")]
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[hot_clips] yt-dlp search failed "
              f"({type(e).__name__})", flush=True)
        return []


def _iso_s(d: str) -> int:
    """ISO-8601 duration (PT4M13S) in seconds."""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",
                     str(d or ""))
    if not m:
        return 0
    d_, h, mi, s_ = (int(x or 0) for x in m.groups())
    return ((d_ * 24 + h) * 60 + mi) * 60 + s_


def youtube(query: str, *, days: int = 45, n: int = 6,
            max_s: int = 600) -> list[dict]:
    """YouTube videos for `query` from the last `days`, no longer than
    `max_s`, most relevant first: [{url, platform, title, channel,
    created}]. [] without YOUTUBE_API_KEY."""
    from datetime import datetime, timedelta, timezone
    after = (datetime.now(timezone.utc) - timedelta(days=days)) \
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    found = _yt({"_api": "search", "part": "snippet", "q": query,
                 "type": "video", "order": "relevance", "maxResults": 15,
                 "publishedAfter": after, "safeSearch": "moderate"})
    items = [i for i in (found.get("items") or [])
             if (i.get("id") or {}).get("videoId")]
    if not items:
        # no key, or its quota spent: YouTube's own search (no dates)
        hits = [h for h in _ytsearch(query) if 0 < h["duration"] <= max_s]
        if hits:
            print(f"[hot_clips] YouTube search {query[:50]!r}: "
                  f"{len(hits)} via its own search page", flush=True)
        return [{"url": f"https://www.youtube.com/watch?v={h['id']}",
                 "platform": "youtube", "title": h["title"][:200],
                 "channel": h["channel"][:60], "created": 0.0}
                for h in hits[:n]]
    ids = [i["id"]["videoId"] for i in items]
    lens = {v["id"]: _iso_s((v.get("contentDetails") or {})
                            .get("duration"))
            for v in (_yt({"_api": "videos", "part": "contentDetails",
                           "id": ",".join(ids)}).get("items") or [])}
    out = []
    for i in items:
        vid, sn = i["id"]["videoId"], i.get("snippet") or {}
        if not 0 < lens.get(vid, 0) <= max_s:
            continue
        try:
            created = datetime.fromisoformat(
                str(sn.get("publishedAt", "")).replace("Z", "+00:00")
            ).timestamp()
        except ValueError:
            created = 0.0
        import html
        out.append({"url": f"https://www.youtube.com/watch?v={vid}",
                    "platform": "youtube",
                    "title": html.unescape(str(sn.get("title") or ""))[:200],
                    "channel": str(sn.get("channelTitle") or "")[:60],
                    "created": created})
        if len(out) >= n:
            break
    return out


def other_side(person: str, versus: str, *, days: int = 45,
               n: int = 4) -> list[dict]:
    """The footage of `person` in their back-and-forth with `versus` —
    the half of a feud a channel that follows `versus` never discovers
    (operator, 2026-10-10: "take whoever made those allegations
    originally, that stream, take a clip from there"). r/LivestreamFail
    posts first (strangers posted the moment itself, often from the
    person's own channel), then YouTube. Oldest first, at most `n`;
    each with the title a stranger gave it."""
    q = f"{person} {versus}".strip()
    got, seen = [], set()
    for h in about(q):
        if h["url"] not in seen:
            seen.add(h["url"])
            got.append({"url": h["url"], "platform": h["platform"],
                        "title": h["post_title"], "channel": "",
                        "created": h["created"],
                        "internet": {"upvotes": h["upvotes"],
                                     "comments": h["comments"],
                                     "post_title": h["post_title"],
                                     "permalink": h["permalink"]}})
    for v in youtube(q, days=days):
        if v["url"] not in seen:
            seen.add(v["url"])
            got.append(v)
    got = got[:n]
    got.sort(key=lambda c: c["created"])
    return got



# ---- a year's top video posts (long-form compilations) -------------------

#: Hosts a compilation can download from a runner: Reddit's own video and
#: streamable (YouTube refuses the runner; see youtube-downloads notes)
YEAR_HOSTS = ("https://v.redd.it", "https://streamable.com")
YEAR_TIMEOUT = 90
#: Arctic Shift answers a heavy query with 422 "slow down" and then 429:
#: each page is asked again after these waits (2026-12-02: r/nba, r/MMA,
#: r/soccer came back empty from a run that never waited)
ARCTIC_WAITS = (0, 8, 25, 60)


def _as_videos(posts: list[dict], sub: str) -> list[dict]:
    """Reddit posts as top_videos' candidates, most upvoted first."""
    data = {"data": {"children": [{"data": p} for p in posts]}}
    out, seen = [], set()
    for ch in data["data"]["children"]:
        p = ch.get("data") or {}
        if p.get("over_18") or p.get("removed_by_category"):
            continue
        link = video_link(p)
        if not link or link[0] in seen:
            continue
        seen.add(link[0])
        raw = str(p.get("url_overridden_by_dest") or p.get("url") or "")
        out.append({"url": link[0], "platform": link[1],
                    "media": raw if "v.redd.it" in raw.lower() else link[0],
                    "post_title": str(p.get("title") or "")[:200],
                    "upvotes": int(p.get("ups") or p.get("score") or 0),
                    "comments": int(p.get("num_comments") or 0),
                    "permalink": "https://www.reddit.com"
                                 + str(p.get("permalink") or ""),
                    "created": float(p.get("created_utc") or 0),
                    "sub": sub, "seconds": _seconds(p), **_video(p)})
    out.sort(key=lambda c: -c["upvotes"])
    return out


def _year_arctic(sub: str, since: int, until: int) -> list[dict] | None:
    """Every video post in r/`sub` between `since` and `until` from Arctic
    Shift, a month at a time per host (it lists by time only, so the
    ranking is ours). None when the first window is refused."""
    import time as _t
    posts: list[dict] = []
    month = 30 * 86400
    first = True
    for host in YEAR_HOSTS:
        for lo in range(since, until, month):
            hi = min(lo + month, until)
            cursor = hi
            for _ in range(5):
                page = None
                for wait in ARCTIC_WAITS:
                    _t.sleep(wait)
                    page = _arctic_get({"subreddit": sub, "url": host,
                                        "after": lo, "before": cursor,
                                        "sort": "desc", "limit": 100}, sub)
                    if page is not None:
                        break
                if page is None:
                    if first:
                        return None
                    break
                first = False
                posts += page
                if len(page) < 100:
                    break
                cursor = int(min(float(p.get("created_utc") or hi)
                                 for p in page))
                _t.sleep(2.0)
            _t.sleep(2.0)
    return posts


def _year_pullpush(sub: str, since: int, until: int) -> list[dict] | None:
    """The 100 most upvoted posts of each month in r/`sub` between `since`
    and `until`, from PullPush (it ranks by score itself; one call a month
    reaches far deeper than one call for the year). None when the first
    month is refused."""
    import time as _t
    from urllib.error import HTTPError
    posts: list[dict] = []
    month = 30 * 86400
    missed = 0
    for lo in range(since, until, month):
        q = {"subreddit": sub, "size": 100, "after": lo,
             "before": min(lo + month, until),
             "sort_type": "score", "sort": "desc"}
        url = ("https://api.pullpush.io/reddit/search/submission/?"
               + urllib.parse.urlencode(q))
        data = None
        # a month ranked by score is a heavy query: PullPush took longer
        # than the Shorts' 15s on every sub (2026-12-02), so it is given
        # YEAR_TIMEOUT and asked again after a timeout or a 429
        for wait in (0, 10, 30):
            _t.sleep(wait)
            try:
                data = json.loads(_fetch(url, {"User-Agent":
                                               "shorts-pipeline/1.0"},
                                         timeout=YEAR_TIMEOUT)
                                  .decode("utf-8", "replace"))
                break
            except HTTPError as e:
                print(f"::warning::[hot_clips] r/{sub} PullPush month "
                      f"failed ({_err(e)})", flush=True)
                if e.code not in (429, 500, 502, 503, 504):
                    break
            except Exception as e:  # noqa: BLE001
                print(f"::warning::[hot_clips] r/{sub} PullPush month "
                      f"failed ({_err(e)})", flush=True)
        page = data.get("data") if isinstance(data, dict) else None
        if not isinstance(page, list):
            if not posts and lo == since:
                return None
            # three months refused in a row is a rate limit, not a gap:
            # asking on cost r/CollegeBasketball eight minutes of 429s
            # (2026-12-02) for nothing
            missed += 1
            if missed >= 3:
                print(f"::warning::[hot_clips] r/{sub} PullPush is rate "
                      f"limiting; keeping {len(posts)} posts", flush=True)
                break
            continue
        missed = 0
        _t.sleep(2)
        posts += [p for p in page if isinstance(p, dict)]
        _t.sleep(1.0)
    return posts


def year_top(sub: str, since: int, until: int | None = None) -> list[dict]:
    """The most upvoted video posts in r/`sub` since `since` (unix time),
    most upvoted first, in top_videos' shape: the pool a long-form
    compilation ("Funniest Sports Moments of 2026", operator 2026-12-02)
    is programmed from. PullPush ranks by score itself (measured from a
    runner 2026-12-02: it answered the year, Reddit 403/404/429'd); Arctic
    Shift is paged a month at a time and ranked here; Reddit's own search
    feed is the last word. [] when none answer."""
    import time as _t
    until = int(until or _t.time())
    for name, fn in (("pullpush", _year_pullpush), ("arctic", _year_arctic)):
        try:
            posts = fn(sub, since, until)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::[hot_clips] {name} year crashed "
                  f"({type(e).__name__}: {e})", flush=True)
            posts = None
        vids = _as_videos(posts or [], sub)
        if vids:
            print(f"[hot_clips] r/{sub} year answered by {name} "
                  f"({len(posts or [])} posts, {len(vids)} videos)",
                  flush=True)
            return vids
    t = "year" if until - since > 200 * 86400 else "month"
    feed = _rss(f"/r/{sub}/search.json?q=site%3Av.redd.it&restrict_sr=1"
                f"&sort=top&t={t}&limit=100", sub) or {}
    vids = _as_videos([c.get("data") or {} for c in (feed.get("data") or {})
                       .get("children") or []], sub)
    if vids:
        print(f"[hot_clips] r/{sub} year answered by rss search", flush=True)
    return vids
