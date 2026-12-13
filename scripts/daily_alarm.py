#!/usr/bin/env python3
"""Did today actually work? The alarm that fires when nothing else does.

Every failure this pipeline has had was SILENT. Not one of them turned a
workflow red:

  * 2026-07-26..28 — three days, zero videos. No alert, no red check.
  * 2026-08-01 — Phase B consumed the wrong day's bundle, applied a
    two-day-old one, exited green, and 16 verified ChatGPT images were
    thrown away.
  * For the channel's whole life — 21 hashtags per upload, which YouTube
    silently discards entirely, and a description that was a bare wall of
    them on four of every six videos.

The pattern is always the same: the pipeline reports on the STEPS it ran,
never on the OUTCOME it produced. A step can succeed at the wrong thing.

So this checks OUTCOMES, from artifacts on disk, against
`config/channel_registry.json`. It is deliberately the last thing to run and
deliberately the only thing allowed to be loud.

    python scripts/daily_alarm.py                 # today, human-readable
    python scripts/daily_alarm.py --json
    python scripts/daily_alarm.py --date 20260801

Exit 0 = the day did what it was supposed to. Exit 1 = at least one alarm.
Never exit non-zero for a reason it cannot evidence — a false alarm teaches
people to ignore the real one.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared import channel_registry as reg          # noqa: E402

#: A day is not judged until its last publish slot has had time to land.
#: Publishing runs on Central wall-clock; the last trending slot is 15:30,
#: and a render takes ~an hour, so nothing before ~18:00 Central means
#: anything.
JUDGE_AFTER_HOUR_CENTRAL = 18
from shared.centraltime import TZ as CENTRAL      # noqa: E402  (one definition)


def _load(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except Exception:                                    # noqa: BLE001
        return default


#: Every field a channel has used to stamp "when this went out". The third
#: channel writes `ts`; trending and explainer write `posted_at`.
_STAMP_FIELDS = ("posted_at", "publish_at", "ts", "uploaded_at", "at")


def is_real_upload(key: str, e: dict, keyed: bool) -> bool:
    """True when a posted-log row is an actual upload, not a QA refusal or
    a slot claim written before the upload finished.

    AN ENTRY IS NOT AN UPLOAD JUST BECAUSE IT IS IN THE LOG.
    third's log also records the clips it REFUSED (`rejected-*` keys,
    `qa_rejected`) and slot CLAIMS written before an upload finishes. On
    2026-08-05 that was 5 refusals against 3 real uploads — so counting rows
    would have reported a full 8/3 slate on a day the channel shipped 3.
    Overcounting hides a short slate exactly as effectively as undercounting
    invents an outage.

    Shared by every reader of these logs (the alarm's date-scoped
    `_posted_on`, and the managing-editor cadence rollup in
    `scripts/doctor.py`) — a second, drifted copy of this predicate is how
    the editor desk reported a full 8-post day for third on 2026-08-15 when
    six of those rows were refusals and the alarm itself already knew it was
    2/6."""
    if not isinstance(e, dict):
        return False
    if str(key).startswith("rejected-") or e.get("qa_rejected"):
        return False
    if "rejected" in str(e.get("status", "")).lower():
        return False
    # A post is a post when it has a URL. Entries that carry no url and
    # no explicit title are claims, not uploads. Only the dict-keyed shape
    # (third) parks pending claims this way — the list shape never has.
    if keyed and not (e.get("url") or e.get("video_url")):
        return False
    return True


def _posted_items(log_path: Path) -> tuple[list[tuple[str, dict]], bool]:
    """Every (key, entry) pair in a posted log, plus whether it is the
    dict-keyed shape (third) or the list shape (trending/explainer).

    THE LOGS ARE NOT ALL THE SAME SHAPE, and assuming they were made this
    function silently blind to an entire channel:

        trending / explainer   {"posted": [ {...}, {...} ]}      a LIST
        third                  {"posted": {"clip-20260805-2": {...}}}  a DICT
                               keyed by clip id, timestamped `ts`

    Iterating a dict yields its KEYS — plain strings — so the old
    `if not isinstance(e, dict): continue` dropped every third-channel entry
    on the floor and the alarm reported `no_posts_third` as CRITICAL on days
    third had posted its full slate. A false critical every morning is worse
    than no alarm: it is precisely how people learn to ignore the real one,
    which this file's own docstring warns about."""
    log = _load(log_path, {})
    entries = log.get("posted") if isinstance(log, dict) else log
    keyed = isinstance(entries, dict)
    items = (list(entries.items()) if keyed
             else [("", e) for e in (entries or [])])
    return items, keyed


def _stamp_of(e: dict) -> str:
    for field in _STAMP_FIELDS:
        if e.get(field):
            return str(e[field])
    return ""


def real_uploads(log_path: Path) -> list[tuple[str, dict]]:
    """Every (yyyy-mm-dd stamp, entry) pair in a posted log that is an
    actual upload — refusals and pending claims excluded. Unscoped by date,
    so a caller doing its own multi-day rollup (the editor desk) does not
    have to re-derive the exclusion rules `_posted_on` already got right."""
    items, keyed = _posted_items(log_path)
    out = []
    for key, e in items:
        if not is_real_upload(key, e, keyed):
            continue
        out.append((_stamp_of(e)[:10], e))
    return out


def _posted_on(log_path: Path, date: str) -> list[dict]:
    """Entries in a posted log that are real uploads stamped with this
    production date. See `real_uploads` / `is_real_upload` for the shape and
    exclusion rules; this just adds the date scope."""
    want = f"{date[:4]}-{date[4:6]}-{date[6:8]}"
    return [e for stamp, e in real_uploads(log_path) if stamp == want]


def _report_row_date(row: dict) -> str:
    """Which production date (YYYYMMDD) a daily_report.json row belongs to,
    or "" when the row carries no evidence of one.

    The root daily_report.json is overwritten every render run and has no
    report_date field, so the DATE LIVES IN THE ROWS: `package_path` embeds
    the package folder (state/trending_packages/<YYYYMMDD>/...) and
    `publish_at` is the slot's ISO timestamp. The package path wins when both
    are present — a slot can publish a few minutes past midnight UTC while
    still belonging to the previous production date, and the package folder
    is the production date by construction. A row with neither field cannot
    be attributed to any date and must never be counted: an unattributable
    row is missing evidence, and this alarm does not fabricate evidence.

    This is the transitional shape from doctor finding 06e600e3ecaa; the
    durable fix is a date-keyed report path, at which point this derivation
    becomes a cross-check rather than the only source of truth."""
    m = re.search(r"(?:^|/)(\d{8})(?:/|$)", str(row.get("package_path") or ""))
    if m:
        return m.group(1)
    pub = str(row.get("publish_at") or "")
    if re.match(r"^\d{4}-\d{2}-\d{2}", pub):
        return pub[:10].replace("-", "")
    return ""



# The credentials a video needs a TEXT brain from, in `credential_check`'s
# names. A dead one is the cause of every dark data channel that day: the
# explainer draws and verifies its scenes with a brain, and the showrunner
# judges with one (fail-closed, so no judge means nothing ships).
TEXT_BRAINS = frozenset({"groq", "gemini", "anthropic", "claude-subscription"})

#: What to do about each dead credential, by name. `env` is the secret.
_CREDENTIAL_FIXES = {
    "groq": ("Mint a new key at console.groq.com/keys and replace the "
             "GROQ_API_KEY repository secret. Groq is the FIRST text brain in "
             "`_call_llm`; with it refused every call falls through to "
             "Gemini's free quota, which one run exhausts."),
    "gemini": ("Replace the GEMINI_API_KEY repository secret "
               "(aistudio.google.com/apikey). It is the showrunner's fallback "
               "judge and the TTS voice."),
    "anthropic": "Replace the ANTHROPIC_API_KEY repository secret.",
    "claude-subscription": (
        "If the detail names a limit or a reset, there is nothing to rotate: "
        "the subscription comes back on its own at that reset. Until then the "
        "explainer has no brain to draw or verify a scene and the showrunner "
        "has no judge, so the channel ships nothing — the gate is right to "
        "hold. Same-day options are the operator's call: a funded text brain "
        "(ANTHROPIC_API_KEY, or Gemini on a paid tier). Anything else: run "
        "`claude setup-token` and replace CLAUDE_CODE_OAUTH_TOKEN."),
}


def _code(name: str) -> str:
    """`youtube:explainer` -> `youtube_explainer` — an alarm code is a word."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


#: A SPENT window asks for a different fix than a DEAD key, and for Groq the
#: difference cost seventeen days: the heartbeat said DEAD (an edge 403, see
#: scripts/credential_check.py), the fix said "mint a new key", and the real
#: constraint the runs hit was the free tier's per-minute token cap (six 429s
#: a run, then benched). Rotating a key does nothing about a quota.
_CREDENTIAL_LIMITED_FIXES = {
    "groq": ("Nothing to rotate — the key was ACCEPTED and throttled. Groq's "
             "FREE tier caps tokens per minute; the runs hit it within six "
             "calls and bench Groq, so every text call falls to Gemini's free "
             "quota. The fix is budget, not a key: a paid Groq tier "
             "(console.groq.com/settings/billing) or fewer brain calls a run."),
    "gemini": ("Nothing to rotate — Gemini's free quota is spent for the "
               "window. A paid tier (aistudio.google.com) or fewer calls; the "
               "showrunner's fallback judge and the TTS voice wait for it."),
}


def _credential_fix(row: dict) -> str:
    name = row.get("name", "")
    if row.get("status") == "limited" and name in _CREDENTIAL_LIMITED_FIXES:
        return _CREDENTIAL_LIMITED_FIXES[name]
    if name in _CREDENTIAL_FIXES:
        return _CREDENTIAL_FIXES[name]
    env = row.get("env") or "<its secret>"
    if name.startswith("youtube:"):
        return (f"Re-authorise that channel and replace the `{env}` "
                f"repository secret (verify_token.yml checks it). A dead "
                f"YouTube token does not degrade the day, it ends it: the "
                f"video renders, passes every gate, and has nowhere to go.")
    return f"Replace the `{env}` repository secret."


def _dead_credentials() -> list[dict]:
    """Every credential the heartbeat found DEAD or LIMITED, newest record
    only, each row carrying the probe time. Missing or junk record: nothing
    — the heartbeat's absence is not evidence about any key."""
    rec = _load(ROOT / "state" / "credentials.json")
    if not isinstance(rec, dict):
        return []
    out = []
    for row in rec.get("credentials") or []:
        if not isinstance(row, dict):
            continue
        if row.get("status") in ("dead", "limited") and row.get("name"):
            r = dict(row)
            r["checked_at"] = rec.get("checked_at", "")
            out.append(r)
    return out


#: Days the story forge may go without KEEPING a story before the alarm
#: calls it dead. It runs on every explainer posting run (several a day),
#: so three silent days is not a quiet spell, it is a dry well.
FORGE_SILENT_DAYS = 3


def _forge_silence(date: str) -> dict | None:
    """How long the explainer's story forge has written nothing, read from
    its own heartbeat (`state/forge_used.json` `updated`, stamped only when
    a story is KEPT). 2026-09-07..11-19: ten weeks of "forged 0", exit 0,
    every check green, until the queue it was meant to fill ran out and
    the channel went dark. Missing heartbeat: nothing — its absence is not
    evidence."""
    rec = _load(ROOT / "state" / "forge_used.json")
    if not isinstance(rec, dict) or not rec.get("updated"):
        return None
    try:
        last = datetime.strptime(str(rec["updated"])[:10], "%Y-%m-%d").date()
        day = datetime.strptime(date, "%Y%m%d").date()
    except ValueError:
        return None
    silent = (day - last).days
    if silent < FORGE_SILENT_DAYS:
        return None
    return {"last": last.isoformat(), "days": silent,
            "unusable": len(rec.get("unusable") or []),
            "used": len(rec.get("indicators") or [])}


#: How old a channel's analytics snapshot may be before the alarm calls the
#: MEASUREMENT loop broken. Every collector runs daily, so two days is one
#: missed run plus a day of grace — and every day past it is a day the
#: retro, the managing editor and the selection brains argue from numbers
#: that are no longer true. Doctor 2b0e2fafca9b: the collectors were tied
#: to production runs, so a channel that stopped producing the usual way
#: stopped being measured, with every check green. The explainer's
#: snapshot was ten days old on 2026-12-13 (its posting workflow stops at
#: the format_off gate, and the 3D posts fetch nothing) and nothing said so.
ANALYTICS_STALE_DAYS = 2

#: The workflow that refreshes each channel's snapshot WITHOUT a production
#: run — the thing the fix names. A channel absent here still gets
#: measured; the fix just cannot name its collector.
ANALYTICS_COLLECTORS = {
    "trending": "analytics.yml",
    "explainer": "analytics.yml",
    "third": "third-analytics.yml",
}

#: The window a collector reads back over (`fetch_analytics.py
#: --max-age-days`), so a channel with no upload inside it has nothing to
#: measure and raises no alarm.
ANALYTICS_WINDOW_DAYS = 30


def _fetch_analytics():
    try:
        import fetch_analytics as fa                  # scripts/ on sys.path
    except ImportError:                               # imported as a package
        from scripts import fetch_analytics as fa
    return fa


def analytics_age(cid: str, now=None, root: Path | None = None) -> dict:
    """How old `cid`'s analytics snapshot is, read from the snapshot's own
    `fetched_at` (written by scripts/fetch_analytics.py). `stale` is True
    past ANALYTICS_STALE_DAYS and when there is no readable snapshot at
    all (`missing`), because for a channel that uploads, never measured
    and no longer measured are the same blind spot."""
    root = Path(root) if root is not None else ROOT
    path = _fetch_analytics().snapshot_dir(cid, root=root) / "latest.json"
    try:
        rel = str(path.relative_to(root))
    except ValueError:
        rel = str(path)
    out = {"channel": cid, "path": rel, "fetched_at": None,
           "age_hours": None, "videos": 0, "missing": True, "stale": True,
           "stale_after_days": ANALYTICS_STALE_DAYS,
           "collector": ANALYTICS_COLLECTORS.get(cid)}
    rec = _load(path)
    if not isinstance(rec, dict) or not rec.get("fetched_at"):
        return out
    try:
        fetched = datetime.fromisoformat(
            str(rec["fetched_at"]).replace("Z", "+00:00"))
    except ValueError:
        return out
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    now = now or datetime.now(timezone.utc)
    age_h = (now - fetched).total_seconds() / 3600.0
    out.update(fetched_at=fetched.isoformat(), age_hours=round(age_h, 1),
               videos=len(rec.get("videos") or []), missing=False,
               stale=age_h > ANALYTICS_STALE_DAYS * 24)
    return out


def _measured_recently(log_path: Path, date: str) -> bool:
    """Did this channel upload anything inside the collector's window
    ending on `date`? If not, there is nothing a snapshot could hold."""
    try:
        day = datetime.strptime(date, "%Y%m%d").date()
    except ValueError:
        return False
    cutoff = (day - timedelta(days=ANALYTICS_WINDOW_DAYS)).isoformat()
    return any(stamp and stamp[:10] >= cutoff
               for stamp, _e in real_uploads(log_path))


def _sports_source_dead(date: str) -> dict | None:
    """The sports run's own report for this date saying its source pool was
    EMPTY — every Reddit route refused the runner, so it had nothing to cut
    and exited. 2026-11-18/19: two days, five failed runs, and the alarm
    blamed the Groq key. Another date's report, or a pool with posts in it:
    nothing."""
    rec = _load(ROOT / "sports_report.json")
    if not isinstance(rec, dict):
        return None
    day = f"{date[:4]}-{date[4:6]}-{date[6:8]}"
    if str(rec.get("date") or "") != day:
        return None
    if int(rec.get("pool") or 0) > 0:
        return None
    return {"want": rec.get("want")}


def _too_early(date: str, now=None) -> bool:
    """Is it still plausibly mid-day for this production date?"""
    try:
        from zoneinfo import ZoneInfo
        now = (now or datetime.now(timezone.utc)).astimezone(ZoneInfo(CENTRAL))
    except Exception:                                    # noqa: BLE001
        now = now or datetime.now(timezone.utc)
    try:
        day = datetime.strptime(date, "%Y%m%d").date()
    except ValueError:
        return False
    if now.date() > day:
        return False                     # the day is over, judge it
    return now.hour < JUDGE_AFTER_HOUR_CENTRAL


def check(date: str, now=None) -> dict:
    """Every outcome check for one production date."""
    alarms: list[dict] = []
    notes: list[str] = []

    def alarm(code, severity, detail, fix=""):
        alarms.append({"code": code, "severity": severity, "detail": detail,
                       "fix": fix})

    # ---- the registry must be readable at all ---------------------------
    try:
        registry = reg.load()
    except reg.RegistryError as exc:
        alarm("registry_unusable", "critical",
              f"config/channel_registry.json will not load: {exc}",
              "Nothing can resolve a slate. Fix the JSON first; every other "
              "check below is meaningless until it loads.")
        return {"date": date, "alarms": alarms, "notes": notes, "ok": False}

    # ---- the DETERMINISTIC ChatGPT artifact verdict ---------------------
    # `scripts/chatgpt_watchdog.py` runs on a cron shortly after each task's
    # deadline and records, on evidence, whether the artifact landed. That
    # record is AUTHORITATIVE here: it was written by us, at a known time,
    # from the filesystem — not inferred hours later from an absence.
    #
    # It is deliberately NOT subject to the mid-day deferral below. Whether a
    # 06:00 task left a file by 07:00 is a settled fact by 07:00; waiting
    # until 20:15 to mention it is how 2026-08-12 got to mid-afternoon with
    # three silent tasks and nothing on fire.
    # If the watchdog never ran there is no record — and a MISSING RECORD
    # must not be silent, or this fix just moves the blind spot up one level.
    # So: prefer the recorded verdict, and evaluate live for any task that
    # has none. The live answer reads the same filesystem and is just as
    # true; it only lacks the "we checked at 07:00" timestamp.
    # PHASE A READINESS — judged BEFORE the media worker, so a day that
    # never got a bundle is named as such instead of arriving later as a
    # media-worker no-show. Same rule as below: prefer the recorded
    # verdict, evaluate live when there is none, because a watchdog that
    # did not fire must not read as a clean day.
    try:
        import phase_a_watchdog as _paw
        _pa = _paw.verdict(date)
        _pa_live = False
        if not isinstance(_pa, dict):
            _pa, _pa_live = _paw.evaluate(date), True
        if _pa.get("status") == "MISSING":
            alarm("phase_a_never_ran", "critical",
                  _pa.get("headline") or
                  f"No exchange bundle exists for {date}.",
                  "Phase A's only trigger independent of upstream authoring "
                  "is one cron whose drift is measured in hours. With no "
                  "bundle the 06:00 Central media worker has nothing to work "
                  "from and the day renders without the exchange. Dispatch "
                  "exchange_phase_a.yml for this date."
                  + (" (No readiness record — computed live, so check that "
                     "phase_a_watchdog.yml is firing too.)"
                     if _pa_live else ""))
    except Exception as exc:  # noqa: BLE001
        notes.append(f"phase A readiness not read: {exc}")

    _wd = {}
    try:
        import chatgpt_watchdog as _cw
        _wd = _cw.outcomes(date)
        for _t in _cw.TASKS:
            if _t not in _wd:
                _wd[_t] = _cw.evaluate(_t, date)
                _wd[_t]["unrecorded"] = True
    except Exception as exc:                             # noqa: BLE001
        notes.append(f"chatgpt watchdog not read: {exc}")
    for _t, _o in sorted(_wd.items()):
        if _o.get("status") == "FAILED_NO_ARTIFACT":
            alarm(f"chatgpt_task_failed_{_t}", "critical",
                  _o.get("headline") or f"{_t} left no artifact for {date}.",
                  "The scheduled task fired and committed nothing. Its work "
                  "is judged only by what reaches the repo, so this is a "
                  "FAILED run, not an idle one. Expected: "
                  + ", ".join(_o.get("expected") or []) + ". Re-fire the task "
                  "in the ChatGPT app; the repo side needs no changes."
                  + (" (No watchdog record for this date — this verdict was "
                     "computed live, so check that chatgpt_watchdog.yml is "
                     "firing too.)" if _o.get("unrecorded") else ""))
        elif _o.get("partial"):
            alarm(f"chatgpt_task_partial_{_t}", "critical",
                  f"{_t} wrote response.json but never DONE for {date}.",
                  "DONE is the only thing that fires the render, so the day "
                  "is authored and will not ship. Nothing else may create "
                  "DONE — re-fire the finalizer.")
        elif _o.get("status") == "ok":
            notes.append(f"chatgpt {_t}: artifact present")

    early = _too_early(date, now)
    if early:
        notes.append(f"still before {JUDGE_AFTER_HOUR_CENTRAL}:00 Central on "
                     f"{date} — publishing checks deferred, everything else "
                     f"still checked")

    # ---- 0. ARE THE BRAINS ALIVE? ---------------------------------------
    # 2026-11-08..10: the explainer posted nothing for three days. The Groq
    # key was REFUSED (HTTP 403), the Claude subscription had hit its weekly
    # limit, and Gemini's free quota was 429 by the second story — so no scene
    # could be drawn or verified, the showrunner had no judge, and the gate
    # correctly held everything. `state/credentials.json` (the credential
    # heartbeat, `scripts/credential_check.py`) had the whole diagnosis
    # written down and nothing read it: the alarm said `no_posts_explainer`
    # each morning — true, and useless, exactly the 08-03 auto-pause shape.
    # A dead credential explains every dark channel downstream of it, so it
    # is read first and the no_posts_* it explains cite it by name.
    brains_out = _dead_credentials()
    for row in brains_out:
        name, status = row["name"], row["status"]
        if status == "dead":
            alarm(f"credential_dead_{_code(name)}", "critical",
                  f"the `{name}` credential is DEAD ({row.get('detail') or '?'}; "
                  f"probed {row.get('checked_at') or '?'}).",
                  _credential_fix(row))
        else:
            alarm(f"credential_limited_{_code(name)}", "warning",
                  f"the `{name}` credential is SPENT, not broken "
                  f"({row.get('detail') or '?'}; probed "
                  f"{row.get('checked_at') or '?'}).",
                  _credential_fix(row))
    brains_text = [r for r in brains_out if r["name"] in TEXT_BRAINS]

    # ---- 0b. IS THERE ANYTHING TO MAKE? ---------------------------------
    # A channel can be dark with every brain alive and every gate right:
    # when nothing reaches the gate. The explainer's supply is the story
    # forge; the sports channel's is Reddit. Each writes its own record,
    # and from 2026-09-07 (forge) and 2026-11-18 (Reddit) nothing read
    # them — the morning alarm said `no_posts_*` and pointed at a key.
    forge_out = _forge_silence(date) \
        if reg.is_enabled("explainer", registry) \
        and not reg.format_off("explainer", "data_story", registry) else None
    if forge_out:
        alarm("forge_silent", "critical",
              f"the explainer's story forge has KEPT NO STORY since "
              f"{forge_out['last']} ({forge_out['days']} days; "
              f"{forge_out['used']} indicators used, "
              f"{forge_out['unusable']} remembered as unusable). Every "
              f"posting run says 'forged 0' and exits green; the queue "
              f"only shrinks.",
              "Read the forge step of the latest explainer AND story_forge "
              "runs: 'queue already full' means the top-up is counting "
              "stories the posting run holds (it must count POSTABLE ones, "
              "shared/queue_supply.py); 'catalogue is EXHAUSTED' means "
              "widen WB_SOURCES/THEMES in scripts/story_forge.py; '[net]' "
              "lines mean the World Bank API is unreachable from the "
              "runner; 'HELD by the publish gate' or 'WEAK PITCH' on every "
              "candidate means the words, not the well. The gate stays "
              "where it is.")
    sports_out = {}
    for _cid in reg.channel_ids(registry):
        if reg.captured(_cid, registry) and _sports_source_dead(date):
            sports_out[_cid] = _sports_source_dead(date)
            alarm("sports_source_dead", "critical",
                  f"{_cid}: the sports run found ZERO Reddit video posts "
                  f"for {date} (sports_report.json pool=0) — every route "
                  f"(API, PullPush, RSS) refused the runner, so nothing "
                  f"was cut or judged.",
                  "Authenticate the Reddit reads: create a 'script' app at "
                  "reddit.com/prefs/apps and set the repository secrets "
                  "REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET — the OAuth "
                  "path (funnel/media_funnel._reddit_token) is already "
                  "built and sports.yml already passes both. Until then "
                  "the channel posts nothing, however healthy every brain "
                  "is.")

    # ---- 0c. IS THE MEASUREMENT LOOP ALIVE? -----------------------------
    # A channel can post every day and still be flying blind: the retro,
    # the managing editor and the selection brains read
    # state/analytics*/latest.json, and every collector was a step at the
    # end of a PRODUCTION run — so when a channel stopped producing the
    # usual way (trending captured by sports.yml; the explainer's 2D format
    # switched off while 3D posts go through a by-hand workflow) its
    # snapshot quietly froze. This reads the snapshot's own `fetched_at`.
    # A snapshot's age is a settled fact at any hour, so it is not deferred
    # mid-day. Warning, not critical: nothing failed to post — but the
    # numbers everyone argues from are stale, and the fix is one dispatch.
    for cid in reg.channel_ids(registry):
        log_rel = reg.paths(cid, registry).get("posted_log")
        if not log_rel or not _measured_recently(ROOT / log_rel, date):
            continue
        age = analytics_age(cid, now)
        if not age["stale"]:
            notes.append(f"{cid}: analytics {age['age_hours']}h old "
                         f"({age['videos']} videos)")
            continue
        collector = age.get("collector")
        how = (f"Dispatch .github/workflows/{collector} (it needs no "
               f"production run) and read its fetch step's output"
               if collector else
               f"Run scripts/fetch_analytics.py for this channel and "
               f"commit {age['path']}")
        if age["missing"]:
            what = (f"{cid}: NO analytics snapshot at {age['path']} although "
                    f"the channel uploaded inside the last "
                    f"{ANALYTICS_WINDOW_DAYS} days.")
        else:
            what = (f"{cid}: analytics snapshot at {age['path']} is "
                    f"{age['age_hours'] / 24:.1f} days old (fetched "
                    f"{age['fetched_at']}; the bar is "
                    f"{ANALYTICS_STALE_DAYS} days). Every retro brief, "
                    f"evidence pack and selection prior is reading numbers "
                    f"that are no longer true.")
        alarm(f"analytics_stale_{cid}", "warning", what,
              f"{how}. Measurement must not depend on a perfect "
              f"production day: the collector is independent of every "
              f"posting run on purpose, so if it ran and the snapshot is "
              f"still old, the token is the suspect "
              f"(scripts/credential_check.py probes youtube:{cid}).")

    # ---- 1. did each channel ship what the registry asked for? ----------
    for cid in reg.channel_ids(registry):
        paths = reg.paths(cid, registry)
        log_rel = paths.get("posted_log")
        target = reg.target_count(cid, registry)
        if not log_rel or not target:
            continue
        posted = _posted_on(ROOT / log_rel, date)
        if early:
            continue
        if not posted:
            cause = [r for r in brains_out
                     if r["name"] in TEXT_BRAINS or r["name"] == f"youtube:{cid}"]
            why = ""
            fix_first = ""
            if cause:
                why = (" The last credential probe found "
                       + ", ".join(f"{r['name']} {r['status'].upper()} "
                                   f"({r.get('detail') or '?'})" for r in cause)
                       + " — see the credential_* alarm(s) above.")
                fix_first = ("Fix the credential FIRST: a run with no brain "
                             "draws and verifies nothing, the judge cannot "
                             "watch, and the gate holds the rest — that is "
                             "the gate working, not the fault. Then: ")
            if cid in sports_out:
                why += (" The sports run found 0 Reddit posts to cut — "
                        "see sports_source_dead above.")
                fix_first = ("Fix the SOURCE first (sports_source_dead): "
                             "no posts, no cuts, no videos. Then: ")
            if cid == "explainer" and forge_out:
                why += (f" The story forge has kept no story since "
                        f"{forge_out['last']} — see forge_silent above.")
            alarm(f"no_posts_{cid}", "critical",
                  f"{cid}: ZERO videos posted for {date} (registry wants "
                  f"{target}).{why}",
                  f"{fix_first}Check the {cid} workflow run for {date}. A day "
                  f"that ships nothing has never once turned a check red — "
                  f"that is why this alarm exists.")
        elif len(posted) < target:
            alarm(f"short_slate_{cid}", "warning",
                  f"{cid}: {len(posted)}/{target} posted for {date}.",
                  "Some slots failed or were skipped. The per-video reason "
                  "is in that day's run log.")
        else:
            notes.append(f"{cid}: {len(posted)}/{target} posted")

    # ---- 1b. IS THE GATE REFUSING EVERYTHING WE RENDER? -----------------
    # 08-22 and 08-23: the pipeline rendered and judged 18 videos a day,
    # the showrunner blocked every one, and the only alarm was the same
    # no_posts_* that fires for ANY dead day — nothing distinguished "the
    # runs are broken" from "the runs work and the videos aren't good
    # enough", which have opposite fixes. This reads the gate's own ledger:
    # many verdicts with zero ships is a QUALITY crisis (fix the renders,
    # never the gate), and repeated same-slug blocks mean the queue is
    # churning on stories that will keep failing unchanged.
    if not early:
        try:
            _rows = []
            for _ln in (ROOT / "state" /
                        "showrunner_verdicts.jsonl").read_text().splitlines():
                try:
                    _r = json.loads(_ln)
                    _d = str(_r.get("ts", ""))[:10].replace("-", "")
                    if _d == date:
                        _rows.append(_r)
                except Exception:  # noqa: BLE001
                    continue
            _blocks = [r for r in _rows
                       if str(r.get("verdict", "")).lower() == "block"]
            _ships = [r for r in _rows
                      if str(r.get("verdict", "")).lower() == "ship"]
            if len(_blocks) >= 6 and not _ships:
                from collections import Counter as _Counter
                _per = _Counter(str(r.get("slug", "?")) for r in _blocks)
                _rep = [f"{s} x{n}" for s, n in _per.most_common(4) if n >= 2]
                alarm("showrunner_starving_the_slate", "critical",
                      f"the showrunner judged {len(_blocks)} renders on "
                      f"{date} and shipped NONE"
                      + (f" — repeat offenders: {', '.join(_rep)}" if _rep
                         else "") + ".",
                      "This is a render-quality crisis, not a gate problem: "
                      "the runs complete and every video fails the bar. Read "
                      "the ledger's auto_fails/problems for the pattern and "
                      "fix the RENDER. Weakening the gate is not on the "
                      "table.")
        except OSError:
            pass

    # ---- 1a. IS THE CHANNEL EVEN ALLOWED TO RUN? ------------------------
    # This is checked FIRST and unconditionally, because a paused channel
    # explains every other symptom below and none of them explain it.
    #
    # 2026-08-03..05: `state/failure_count.txt` hit 2 during the takeover
    # chaos, which correctly tripped daily.yml's auto-pause. But the step
    # that RESETS the counter is itself gated on the run not being skipped,
    # so once paused the counter can never clear itself — and the skipped
    # job still reports SUCCESS. Three days, zero trending videos, every
    # check green. The alarm said `no_posts_trending`, which was true and
    # useless: it named the symptom every morning while the cause sat in a
    # one-byte file nobody thought to open.
    #
    # The pause is a real safety gate and stays. What was missing is a
    # signal that says WHICH gate, and how to clear it.
    for switch, scope in (("PAUSED", "every channel"),
                          ("PAUSED_DAILY", "the trending channel")):
        if (ROOT / switch).exists():
            alarm(f"paused_{switch.lower()}", "critical",
                  f"{scope} is PAUSED — the `{switch}` file exists in the "
                  f"repo root, so runs skip and report success.",
                  f"If this is deliberate, ignore it. If not: "
                  f"`git rm {switch} && git commit -m 'resume' && git push`.")
    try:
        fc = int((ROOT / "state" / "failure_count.txt").read_text().strip())
    except Exception:                                    # noqa: BLE001
        fc = 0
    if fc >= 2:
        alarm("channel_auto_paused", "critical",
              f"trending is AUTO-PAUSED: state/failure_count.txt is {fc} "
              f"(threshold 2). daily.yml skips the orchestrator and the job "
              f"still reports success, so nothing else will look wrong.",
              "It CANNOT clear itself — the reset step is skipped while "
              "paused. Fix whatever failed, then: "
              "`echo 0 > state/failure_count.txt && git commit -am "
              "'resume trending' && git push`.")
    elif fc == 1:
        notes.append(f"failure counter at {fc}/2 — one more failing day "
                     f"auto-pauses trending")

    # ---- 1b. the orchestrator's own production outcome ------------------
    # Written by the render run since 2026-08-02 (ChatGPT's takeover
    # contract, ratified): `response.json`/`DONE` mean handoff, never
    # production. `repair_required` sitting there at end of day means the
    # day KNOWS it is short and nobody repaired it — that is exactly the
    # kind of silent-but-recorded failure this alarm exists to shout about.
    outcome_dir = ROOT / "state" / "production_runs" / date
    if outcome_dir.is_dir() and not early:
        for f in sorted(outcome_dir.glob("*.json")):
            oc = _load(f)
            if not isinstance(oc, dict):
                notes.append(f"{f.stem}: production outcome file {f.name} "
                             f"is unreadable - ignored, NOT counted as complete")
                continue
            cid = oc.get("channel") or f.stem
            status = str(oc.get("status") or "")
            if status == "repair_required":
                alarm(f"production_repair_{cid}", "critical",
                      f"{cid} {date}: production outcome says "
                      f"{oc.get('uploaded', '?')}/{oc.get('expected', '?')} "
                      f"uploaded and repair never completed "
                      f"({oc.get('quarantined', 0)} quarantined, "
                      f"{oc.get('failed', 0)} failed).",
                      "The repair path is a push to .github/triggers/daily "
                      "(resumes the unposted remainder; posted-title dedupe "
                      "makes it safe). A held video may also just be the "
                      "showrunner doing its job — read the run log before "
                      "re-kicking.")
            elif status == "production_complete":
                notes.append(f"{cid}: production outcome complete "
                             f"({oc.get('uploaded')}/{oc.get('expected')})")

    # ---- 2. did the exchange actually land? -----------------------------
    bundle_dir = ROOT / "exchange" / "bundles" / date
    bundle = _load(bundle_dir / "bundle.json")
    response = _load(bundle_dir / "response.json")
    report = _load(bundle_dir / "phase_b_report.json")
    done = (bundle_dir / "DONE").exists()

    if bundle is None:
        alarm("no_bundle", "warning",
              f"no exchange/bundles/{date}/bundle.json — Phase A never "
              f"wrote one.",
              "A Phase A that finds no packages exits 0, so this is "
              "invisible in the Actions tab. Check exchange_phase_a.yml.")
    elif done and report is None:
        # THE 2026-08-01 BUG, caught by outcome rather than by luck.
        alarm("done_but_no_report", "critical",
              f"{date} has a DONE marker but NO phase_b_report.json — "
              f"ChatGPT finished and Phase B never applied it to this date.",
              "Phase B resolved a different date. Check which date its run "
              "logged; it must come from `git diff-tree -r HEAD` on a "
              "checkout with fetch-depth >= 2.")
    # TOTAL SILENCE is its own failure mode and it was invisible: from
    # 08-04 to 08-07 Phase A published 10-12 image requests every morning
    # and ChatGPT returned nothing — no checkpoint, no response, no DONE —
    # while every alarm below stayed quiet because they all key off a
    # response that exists. Policy A self-fill kept the days shipping, so
    # the only symptom was the showrunner blocking reddit stories for weak
    # stock, two days running, with nobody connecting the two. Silence
    # must page.
    if bundle is not None and response is None and not done:
        asked = len(bundle.get("media_requests")
                    or bundle.get("requests") or [])
        progress = list((bundle_dir / "media-progress").glob("*.json")) \
            if (bundle_dir / "media-progress").exists() else []
        if asked and not progress:
            streak = 0
            for i in range(0, 14):
                d = (datetime.strptime(str(date), "%Y%m%d")
                     - timedelta(days=i)).strftime("%Y%m%d")
                bd = ROOT / "exchange" / "bundles" / d
                if not (bd / "bundle.json").exists():
                    break
                if (bd / "response.json").exists() or (bd / "DONE").exists() \
                        or list((bd / "media-progress").glob("*.json")
                                if (bd / "media-progress").exists() else []):
                    break
                streak += 1
            # The watchdog already reported this outage precisely, hours
            # earlier and by task. Saying it twice in different words makes
            # the report harder to read, not louder.
            _already = any(
                _wd.get(k, {}).get("status") == "FAILED_NO_ARTIFACT"
                for k in ("media", "finalizer"))
            alarm("chatgpt_exchange_silent",
                  "note" if _already else
                  "critical" if streak >= 2 else "warning",
                  f"ChatGPT answered NOTHING for {date} — {asked} image "
                  f"request(s) published, zero checkpoints, no response, no "
                  f"DONE (day {streak} of silence).",
                  "The days still ship via self-fill (Policy A), but weak "
                  "stock is what the showrunner keeps blocking. Check the "
                  "6:00/7:00 ChatGPT scheduled tasks in the ChatGPT app — "
                  "the repo side is verified and waiting.")
    elif report is not None:
        media = report.get("media") or {}
        offered = len((response or {}).get("media") or [])
        got = int(media.get("fulfilled") or 0)
        if offered and got == 0:
            alarm("chatgpt_media_dropped", "critical",
                  f"ChatGPT delivered {offered} media pointer(s) for {date} "
                  f"and Phase B pinned {got}.",
                  "Every one was refused or failed to fetch. See "
                  f"exchange/bundles/{date}/phase_b_report.json -> "
                  f"checkpoints.rejected_detail.")
        elif offered and got < offered:
            alarm("chatgpt_media_partial", "warning",
                  f"{got}/{offered} ChatGPT images pinned for {date} "
                  f"({media.get('refused', 0)} refused, "
                  f"{media.get('self_filled', 0)} self-filled).", "")
        elif offered:
            notes.append(f"exchange: {got}/{offered} ChatGPT images pinned")
        if report.get("date") and str(report["date"]) != str(date):
            alarm("report_wrong_date", "critical",
                  f"phase_b_report.json under {date}/ says it is for "
                  f"{report['date']}.", "Phase B wrote to the wrong folder.")

    # ---- 3. the slate matched the contract ------------------------------
    if isinstance(bundle, dict) and isinstance(bundle.get("contract"), dict):
        for cid, plan in (bundle["contract"].get("channels") or {}).items():
            pkg_dir = ROOT / "state" / f"{cid}_packages" / date
            if cid == "trending":
                pkg_dir = ROOT / "state" / "trending_packages" / date
            if not pkg_dir.is_dir():
                continue
            pkgs = []
            for p in sorted(pkg_dir.glob("*.json")):
                if p.name.startswith("_"):
                    continue
                obj = _load(p)
                if isinstance(obj, dict):
                    pkgs.append(obj)
            if not pkgs:
                continue
            retired = set(plan.get("retired_formats") or [])
            used = {}
            for p in pkgs:
                f = reg.classify(p, cid, registry)
                used[f] = used.get(f, 0) + 1
            bad = sorted(retired & set(used))
            if bad:
                alarm(f"retired_format_shipped_{cid}", "warning",
                      f"{cid} {date}: {', '.join(bad)} is RETIRED but "
                      f"{sum(used[b] for b in bad)} package(s) used it.",
                      "Promotion should have refused these. If they predate "
                      "the retirement that is expected once, not twice.")

    # ---- 4. every slot ended up filled -----------------------------------
    # Replaces the old reserve-bank-inventory alarm (the bank was retired
    # 2026-08-05). The question a shelf was answering — "is there cover for a
    # bad day" — is now answered by whether bad days actually recover, which
    # is a fact about last night rather than a guess about tomorrow.
    #
    # daily_report.json is a SINGLE root file that the render run overwrites
    # each day — it carries no report_date of its own. Every other section
    # here reads date-keyed evidence, but this one used to read whatever the
    # file held and attribute it to the requested date: check('20260811')
    # emitted trending_short_after_retries built from August 12's rows while
    # the dated production outcome in the SAME alarm correctly said 0/6 for
    # the 11th — a contradictory evidence pack that sends repair work at the
    # wrong day's packages. So each row is dated from its own fields
    # (package_path carries state/trending_packages/<date>/, publish_at is an
    # ISO timestamp) and only rows that belong to the requested date count.
    # A report whose rows all belong to some other date is treated as ABSENT
    # for this date — a stale file is not evidence, and this alarm never
    # fires on a claim it cannot evidence.
    try:
        rows = json.loads((ROOT / "daily_report.json").read_text())
        if isinstance(rows, list) and rows:
            dated = [r for r in rows if isinstance(r, dict)
                     and _report_row_date(r) == date]
            if not dated:
                notes.append(
                    f"slot fill not checked: daily_report.json has "
                    f"{len(rows)} row(s) and none belong to {date} — "
                    f"treating the report as absent for this date")
            rows = dated
        if isinstance(rows, list) and rows:
            shipped = sum(1 for r in rows if r.get("ok"))
            want = int(reg.channel("trending").get("target_count") or 0)
            retried = sum(1 for r in rows if r.get("backfill"))
            if want and shipped < want:
                alarm("trending_short_after_retries", "warning",
                      f"trending shipped {shipped}/{want}; {retried} "
                      f"re-authored replacement(s) also failed to fill it.",
                      "Read daily_report.json for each hold reason. The gate "
                      "being right is not the bug — the authoring feeding it "
                      "is. NEVER weaken the gate to close this alarm.")
    except Exception as exc:                             # noqa: BLE001
        notes.append(f"slot fill not checked: {exc}")

    # ---- the DOCTOR's input can go silent and nothing notices -----------
    # The doctor is two halves and only one of them is ours. `doctor.yml`
    # writes the evidence pack every morning and the triage rules whatever is
    # waiting — both ran daily through 2026-08-12. The REVIEWER half is a
    # ChatGPT scheduled task that files `doctor/reports/<date>.json`, and it
    # stopped after 2026-08-10: nothing on 08-11, nothing on 08-12.
    #
    # Nothing shouted. `backlog --state new` reads "empty", which is what a
    # HEALTHY fully-ruled backlog also reads, so a dead reviewer and a
    # perfectly-serviced one are indistinguishable from the outside. That is
    # the same shape as the 08-03 auto-pause (a green check on a dead
    # channel) and the Phase A "exits 0 with no packages" bug — the ones this
    # repo keeps re-learning. A queue with no producer is not an empty queue.
    try:
        rdir = ROOT / "doctor" / "reports"
        stamps = sorted(f.stem for f in rdir.glob("*.json")
                        if f.stem.isdigit()) if rdir.is_dir() else []
        if stamps:
            from datetime import date as _d
            last = stamps[-1]
            _l = _d(int(last[:4]), int(last[4:6]), int(last[6:8]))
            _t = _d(int(date[:4]), int(date[4:6]), int(date[6:8]))
            gap = (_t - _l).days
            if gap >= 2:
                alarm("doctor_reviewer_silent",
                      "critical" if gap >= 3 else "warning",
                      f"No doctor findings filed since {last} ({gap} days). "
                      f"The evidence pack and triage are still running — the "
                      f"REVIEWER stopped.",
                      "An empty backlog looks identical whether every finding "
                      "was ruled or nobody filed one. Check the doctor "
                      "scheduled task in the ChatGPT app; it writes "
                      "doctor/reports/<date>.json. The repo side is waiting "
                      "and needs no changes.")
            else:
                notes.append(f"doctor: findings current ({last})")
        elif rdir.is_dir():
            alarm("doctor_reviewer_silent", "warning",
                  "doctor/reports/ has no findings at all.",
                  "The doctor loop has never received input. See "
                  "doctor/PROMPTS.md section 1.")
    except Exception as exc:                             # noqa: BLE001
        notes.append(f"doctor freshness not checked: {exc}")

    ok = not any(a["severity"] == "critical" for a in alarms)
    return {"date": date, "ok": ok, "alarms": alarms, "notes": notes,
            "deferred": early}


def render(result: dict) -> str:
    """Markdown for a GitHub issue comment. Only ever posted when something
    is wrong — a daily 'all good' comment is how people stop reading."""
    date = result["date"]
    crit = [a for a in result["alarms"] if a["severity"] == "critical"]
    warn = [a for a in result["alarms"] if a["severity"] != "critical"]
    lines = [f"## Pipeline alarm — {date}", ""]
    if crit:
        lines.append(f"**{len(crit)} CRITICAL** — the day did not do what it "
                     f"was supposed to.")
    elif warn:
        lines.append(f"{len(warn)} warning(s). Nothing critical.")
    lines.append("")
    for a in crit + warn:
        mark = "🔴" if a["severity"] == "critical" else "🟠"
        lines.append(f"{mark} **`{a['code']}`** — {a['detail']}")
        if a.get("fix"):
            lines.append(f"   > {a['fix']}")
        lines.append("")
    if result.get("notes"):
        lines.append("<details><summary>what did work</summary>")
        lines.append("")
        for n in result["notes"]:
            lines.append(f"- {n}")
        lines.append("</details>")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", default=None,
                    help="production date (default: today UTC)")
    ap.add_argument("--yesterday", action="store_true",
                    help="judge the previous day, which is always complete")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    args = ap.parse_args()

    date = args.date
    if not date:
        now = datetime.now(timezone.utc)
        if args.yesterday:
            now -= timedelta(days=1)
        date = now.strftime("%Y%m%d")

    result = check(date)
    if args.json:
        print(json.dumps(result, indent=2))
    elif args.markdown:
        print(render(result))
    else:
        for a in result["alarms"]:
            mark = "CRITICAL" if a["severity"] == "critical" else "warning "
            print(f"[{mark}] {a['code']}: {a['detail']}")
            if a.get("fix"):
                print(f"           -> {a['fix']}")
        for n in result["notes"]:
            print(f"[ ok      ] {n}")
        print(f"\n{date}: "
              + ("OK" if result["ok"] else "SOMETHING IS WRONG")
              + (" (publishing checks deferred — still mid-day)"
                 if result.get("deferred") else ""))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
