#!/usr/bin/env python3
"""What YouTube itself says about a channel's recent posts: status,
licensed content (a Content ID claim), and where each video's views came
from. Read-only. Written 2026-12-11 when Baller Bro's views fell from
~1k a video to single digits overnight (operator: "What happened here on
our YouTube?")."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.uploaders import YouTubeUploader  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", default="")
    ap.add_argument("--log", default="state/posted_log.json")
    ap.add_argument("--last", type=int, default=24)
    a = ap.parse_args()
    up = YouTubeUploader(channel=a.channel)
    yt = up._service()
    try:
        an = up.analytics_service()
    except Exception as e:  # noqa: BLE001
        print(f"analytics unavailable: {e}")
        an = None
    ch = yt.channels().list(part="status,statistics,snippet",
                            mine=True).execute()
    for c in ch.get("items") or []:
        print("CHANNEL", c["snippet"]["title"], json.dumps(c.get("status")),
              json.dumps(c.get("statistics")))
    posted = json.loads((ROOT / a.log).read_text()).get("posted") or []
    ids = []
    for e in posted[-a.last:]:
        u = e.get("video_url") or ""
        if "/shorts/" in u:
            ids.append(u.rsplit("/", 1)[-1])
    items = []
    for i in range(0, len(ids), 50):
        items += yt.videos().list(
            part="status,statistics,contentDetails,snippet",
            id=",".join(ids[i:i + 50])).execute().get("items") or []
    start = (date.today() - timedelta(days=28)).isoformat()
    end = date.today().isoformat()
    for v in items:
        s, cd, st = v.get("status", {}), v.get("contentDetails", {}), \
            v.get("statistics", {})
        src = {}
        if an is not None:
            try:
                r = an.reports().query(
                    ids="channel==MINE", startDate=start, endDate=end,
                    metrics="views", dimensions="insightTrafficSourceType",
                    filters=f"video=={v['id']}").execute()
                src = {row[0]: int(row[1]) for row in r.get("rows") or []}
            except Exception as e:  # noqa: BLE001
                src = {"error": str(e)[:80]}
        print(f"{v['snippet'].get('publishedAt')} {v['id']} "
              f"views={st.get('viewCount')} privacy={s.get('privacyStatus')} "
              f"upload={s.get('uploadStatus')} rej={s.get('rejectionReason')} "
              f"licensed={cd.get('licensedContent')} "
              f"restrict={json.dumps(cd.get('regionRestriction'))} "
              f"kids={s.get('madeForKids')} embeddable={s.get('embeddable')} "
              f"src={json.dumps(src)} | {v['snippet'].get('title')[:60]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
