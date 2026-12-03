#!/usr/bin/env python3
"""Post the curated data-explainer STORY shorts to a single channel.

This is a separate, self-contained path from the trending daily pipeline
(scripts/run_trending_daily.py) so the existing channel is never touched.
It renders each story slug with studio_render and uploads it with the
YouTubeUploader — which enforces YOUTUBE_EXPECTED_CHANNEL, so a wrong token
can never post to the wrong account.

Auth (env, set in the workflow from repo secrets):
    YOUTUBE_CLIENT_SECRETS_JSON   shared OAuth client (same app is fine)
    YOUTUBE_TOKEN_JSON            the TARGET channel's token
    YOUTUBE_EXPECTED_CHANNEL      e.g. "short_explainer67" (hard guard)

Usage:
    python scripts/post_stories.py --dry-run            # render only, no upload
    python scripts/post_stories.py                      # render + upload (public)
    python scripts/post_stories.py --slugs debt-trap grocery-squeeze
    python scripts/post_stories.py --every-hours 6      # schedule, spaced out
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

# studio_render (and its Pillow/matplotlib/numpy deps) is imported lazily
# inside the render loop so --check-channel works with only the google libs.

CONFIG = REPO / "data_learning" / "niche.config.json"
OUTPUT_DIR = REPO / "output"
STATE_DIR = REPO / "state"
# Deliberately a DIFFERENT log file from the trending pipeline's
# state/posted_log.json so the two channels never collide. Sibling channels
# (e.g. curiosity) pass --config/--log to get their own story config and
# posted-log; these module-level paths stay the explainer defaults.
LOG_PATH = STATE_DIR / "explainer_posted_log.json"


def _recent_gate_blocks(hours: int = 48) -> set:
    """Slugs the showrunner BLOCKED within the last `hours`, read from its
    durable ledger. Used only to reorder the default queue — a blocked story
    keeps its place in line, at the back. Any unreadable line or timestamp
    is skipped: this must never be able to fail a posting run.

    The window MUST exceed the gap between same-slot runs (~24h cron), or
    the rotation never fires for the run that needs it: at 20h, the 08-22
    evening blocks (19:52-21:53Z) had all expired by the 08-23 evening run
    (cutoff 23:49Z the day before), so the two daily slots each promoted
    the other's freshly-blocked slugs to the front — the same four stories
    re-rendered and re-blocked ~18 times over two days while ~40 untried
    stories waited. 48h covers both slots seeing both days' blocks."""
    out: set = set()
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        ledger = STATE_DIR / "showrunner_verdicts.jsonl"
        for line in ledger.read_text().splitlines():
            try:
                row = json.loads(line)
                if row.get("verdict") != "block" or not row.get("slug"):
                    continue
                ts = datetime.fromisoformat(str(row.get("ts")))
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                if ts >= cutoff:
                    out.add(str(row["slug"]))
            except Exception:  # noqa: BLE001 — one bad row is not a blocker
                continue
    except OSError:
        pass
    return out


# Doctor finding f6aa3e1f1c66 (ruled `doing` 2026-08-18, built 2026-09-25):
# 34 titles carrying an extreme/superlative cue measured a 50.1% median
# average-view-percentage against 29.1% for the other 97 — a real gap, but
# on this channel's noise floor it earns a controlled slot-level test, not
# a doctrine rewrite. This regex is the exact grouping the finding measured
# against state/analytics_explainer/latest.json; changing it silently
# changes what the registered experiment (retro/state/experiments.json,
# actual_structure="superlative_topic") is actually testing.
_SUPERLATIVE_RE = re.compile(
    r"\b(largest|hottest|strongest|deadliest|oldest|loudest|longest|"
    r"driest|fastest|deepest|biggest|most)\b", re.I)


def _is_superlative_topic(title: str) -> bool:
    return bool(_SUPERLATIVE_RE.search(title or ""))


def _reserve_superlative_slot(slugs: list[str], stories: dict,
                               log: dict) -> None:
    """The experiment's TREATMENT: one slot a day goes to a superlative-
    titled story ahead of plain queue order, if one is waiting and none has
    posted yet today. Mutates `slugs` in place; a day with no such story in
    the queue falls back to the untouched order, same as before this ran."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    posted_today = {slug for slug, e in log.get("posted", {}).items()
                    if e and not e.get("skipped")
                    and str(e.get("at") or "").startswith(today)}
    if any(_is_superlative_topic(stories[s].get("title", ""))
           for s in posted_today if s in stories):
        return  # today's slot is already spent
    for i, slug in enumerate(slugs):
        if slug in posted_today:
            continue
        if _is_superlative_topic(stories[slug].get("title", "")):
            slugs.insert(0, slugs.pop(i))
            return


def _load_log(path: Path = LOG_PATH) -> dict:
    # FAIL CLOSED on corruption (fsutil.CorruptStateError): this dict is the
    # explainer channel's only dedupe state, and the old JSONDecodeError
    # swallow meant a truncated file read as "nothing posted" — every slug
    # re-uploads and _save_log then overwrites the real history. Missing
    # file = first run = honest empty default, unchanged.
    from shared.fsutil import load_state_json
    return load_state_json(path, {"posted": {}}, expect_type=dict)


def _save_log(log: dict, path: Path = LOG_PATH) -> None:
    from shared.fsutil import atomic_write_json
    atomic_write_json(path, log)


# Evergreen hashtags every data-explainer Short carries, on top of whatever the
# story config specifies. Kept relevant (no spammy #viral/#fyp) so YouTube
# doesn't discard them, and deliberately short — YouTube IGNORES ALL hashtags in
# a description once there are more than 15, so we cap hard below.
BASE_HASHTAGS = ["shorts", "facts", "didyouknow", "data", "explained",
                 "education", "interesting"]
# Required attribution for the CC-BY music bed (Kevin MacLeod / incompetech).
ATTRIBUTION = ("Music by Kevin MacLeod (incompetech.com), licensed under "
               "Creative Commons: By Attribution 4.0 "
               "(creativecommons.org/licenses/by/4.0/)")


def _dedupe(seq):
    """Order-preserving, case-insensitive dedupe."""
    seen, out = set(), []
    for x in seq:
        k = x.lower()
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def _merged_tags(cfg: dict) -> list[str]:
    """Story hashtags first (most specific), then evergreen base. For the API
    `tags` field, capped at YouTube's 30 (well within the 500-char limit for
    these short tags)."""
    return _dedupe(list(cfg.get("hashtags", [])) + BASE_HASHTAGS)[:30]


def _human_body(cfg: dict) -> str:
    """The prose part of the description (caption, or hook + closing)."""
    cap = (cfg.get("caption") or "").strip()
    if cap:
        parts = [cap]
    else:
        parts = [cfg.get("hook", "").strip()]
        if cfg.get("closing"):
            parts += ["", cfg["closing"].strip()]
    return "\n".join(p for p in parts if p)


def _sources_block(cfg: dict) -> str:
    """EVERY data source behind the story, in full: publisher, dataset, link
    and access date, once each. The closing points here ("Sources in the
    description") because a phone screen has room for one short line, and a
    truncated citation is worse than a complete one a tap away."""
    import glob as _glob
    seen, out = set(), []
    for seg in cfg.get("segments") or []:
        f = (seg.get("params") or {}).get("file")
        if not f:
            continue
        hits = _glob.glob(str(REPO / "data_learning" / "data" / "**" / f),
                          recursive=True)
        if not hits:
            continue
        try:
            src = (json.loads(Path(hits[0]).read_text()).get("source") or {})
        except Exception:  # noqa: BLE001 — a missing source is not an upload failure
            continue
        pub, name = src.get("publisher") or "", src.get("name") or ""
        key = (pub, name, src.get("url"))
        if not pub or key in seen:
            continue
        seen.add(key)
        line = f"• {pub}" + (f" — {name}" if name else "")
        if src.get("url"):
            line += f" ({src['url']})"
        if src.get("access_date"):
            line += f", accessed {src['access_date']}"
        out.append(line)
    return ("Sources:\n" + "\n".join(out)) if out else ""


def _voice_credit(mp4) -> str:
    """The credit the Chatterbox narrator's licence asks for, on every video
    that voice narrated (a LibriTTS-R voice is CC BY; the GLOBE voices are
    CC0 and need none). Read off the render's own sidecar; a cut whose
    sidecar is gone is credited for the voice this run would use — an
    unneeded credit costs nothing, a missing one breaks the licence."""
    from engines import chatterbox_tts as cb
    if mp4 is None:
        return ""
    try:
        from shared import style_arms as _style_arms
        tts = _style_arms.read(Path(mp4)).get("tts")
    except Exception:  # noqa: BLE001
        tts = None
    if isinstance(tts, dict) and tts.get("engine") and tts["engine"] != "chatterbox":
        return ""
    voice = (tts or {}).get("voice") if isinstance(tts, dict) else None
    stem = str(voice).split(" (")[0] if voice else cb.voice_ref().stem
    return cb.credit_for(stem)


def _desc_suffix(cfg: dict, mp4=None) -> str:
    """The non-prose tail appended to EVERY description (English and localized):
    the full data sources, a hashtag block (<=15 so YouTube keeps them) + the
    CC-BY attributions (music, and the narrator's voice when `mp4` used it)."""
    tags = _merged_tags(cfg)[:15]
    block = " ".join(f"#{t}" for t in tags)
    srcs = _sources_block(cfg)
    voice = _voice_credit(mp4)
    return ((f"\n\n{srcs}" if srcs else "") + (f"\n\n{block}" if block else "")
            + f"\n\n{ATTRIBUTION}" + (f"\n{voice}" if voice else ""))


def _description(cfg: dict, mp4=None) -> str:
    return (_human_body(cfg) + _desc_suffix(cfg, mp4))[:5000]


def _creative_facts(slug: str, sc: dict, mp4: Path, verdict: dict | None) -> dict:
    """What this video WAS, recorded beside the fact that it posted.

    The channel has been writing its creative decisions into
    state/video_ledger.json for 92 videos — hook_type, words_first_10s,
    scene_changes_before_5s, depictions, ending_type — and every one of those
    rows has `video_id: null`. Meanwhile fetch_analytics reads structure off
    the POSTED LOG entry (`e.get("hook")`, `e.get("n_beats")`, ...), and the
    explainer log only ever stored url/title/at/publish_at. So retention could
    never be attributed to anything: 92 videos of creative bookkeeping that
    could not be joined to a single outcome.

    Both files are keyed by SLUG, so the join needs no new plumbing — the facts
    just have to be written down at the moment of upload. Field names match
    what fetch_analytics already carries, so the existing analytics and retro
    machinery pick them up with no change.

    Never raises: a video that just went public must be logged even if we
    cannot describe it.
    """
    facts: dict = {}
    # The topic-family experiment (retro/state/experiments.json,
    # actual_structure="superlative_topic") reads this straight off the
    # posted-log entry via fetch_analytics — same join style as style_arm.
    _arm = ("superlative_topic" if _is_superlative_topic(sc.get("title", ""))
            else "other_topic")
    facts["experiment_arm"] = _arm
    facts["actual_structure"] = _arm
    try:
        from shared import style_arms as _style_arms
        _st = _style_arms.read(mp4)
        facts["style_arm"] = _st.get("style_arm") or "current"
        if isinstance(_st.get("tts"), dict):     # which voice narrated it
            facts["tts"] = _st["tts"].get("engine")
            if _st["tts"].get("why_not_gemini") and _st["tts"].get("engine") != "gemini":
                facts["tts_why_not_gemini"] = _st["tts"]["why_not_gemini"]
            if _st["tts"].get("why_not_elevenlabs"):
                facts["tts_why_not_elevenlabs"] = _st["tts"]["why_not_elevenlabs"]
        if _st.get("style_arm") == "illustrated":
            facts["illustrated_beats"] = len(_st.get("illustrated_beats") or [])
            facts["fallback_beats"] = len(_st.get("fallback_beats") or [])
        # how long each beat WAS on screen (the renderer's narration windows:
        # hook, beats, closing) — the measure behind the pacing budget
        _bs = _st.get("beat_s") or []
        if len(_bs) >= 3:
            facts["beat_s_max"] = max(_bs[1:-1])
            facts["beat_s"] = _bs
    except Exception:  # noqa: BLE001
        pass
    try:
        segs = sc.get("segments") or []
        facts["n_beats"] = len(segs)
        kinds = [str(sg.get("viz") or
                     ("scene" if isinstance(sg.get("scene"), dict) else "auto"))
                 for sg in segs]
        facts["story_structure"] = "+".join(kinds) or None
        if verdict:
            # The gate's own score, so "did the reviewer's opinion predict the
            # audience's?" becomes an answerable question.
            facts["narrative_score"] = verdict.get("score")
        # duration decides view PERCENTAGE, which is the metric Shorts ranks on
        try:
            import subprocess as _sp
            r = _sp.run(["ffprobe", "-v", "error", "-show_entries",
                         "format=duration", "-of", "csv=p=0", str(mp4)],
                        capture_output=True, text=True, timeout=30)
            if r.returncode == 0 and r.stdout.strip():
                facts["duration_s"] = round(float(r.stdout.strip()), 1)
        except Exception:  # noqa: BLE001 — duration is a bonus, not a blocker
            pass
        # the creative decisions the director already recorded for this slug
        try:
            ledger = json.loads((STATE_DIR / "video_ledger.json").read_text())
            for row in reversed(ledger.get("videos", [])):
                if row.get("slug") == slug:
                    facts["hook"] = row.get("hook_type")
                    facts["topic_category"] = row.get("topic_category")
                    facts["ending_type"] = row.get("ending_type")
                    facts["depictions"] = row.get("depictions")
                    facts["words_first_10s"] = row.get("words_first_10s")
                    facts["scene_changes_before_5s"] = \
                        row.get("scene_changes_before_5s")
                    break
        except Exception:  # noqa: BLE001
            pass
    except Exception as e:  # noqa: BLE001
        print(f"[{slug}] could not describe the video for analytics: {e}",
              flush=True)
    return {k: v for k, v in facts.items() if v is not None}


def _persist_posted_log_now(log_path: Path, slug: str,
                            why: str = "posted") -> bool:
    """Push the posted log to git IMMEDIATELY. Best effort.

    Called TWICE per upload now: once to claim the slot before the API call,
    and once to record the URL after it. The claim is the important one — see
    the comment at the call site.

    An upload is irreversible and external: the video is on YouTube the moment
    the API returns. The record of it has to be just as durable, and until now
    it was not — `_save_log` writes the runner's LOCAL disk, and the git push
    lived in a final workflow step. When a runner is reclaimed mid-job (GitHub
    did exactly that to the 09:32 run on 2026-09-04) the disk goes with it, so
    videos already live on the channel disappear from the dedupe log and the
    next run posts them again.

    CLAUDE.md calls the posted logs sacred for this reason: "losing an entry
    means a duplicate upload". This closes the window from "the rest of the
    run" to "one upload".

    Never raises. After an upload, failing here must not abort the run or
    mask the URL we just printed. Returns whether the record reached the
    remote: off CI there is no remote to share (True); on CI a failed push
    is False, and the CLAIM call site refuses to upload on False — a claim
    nobody else can see protects nobody (2026-10-02).
    """
    import os as _os
    import subprocess as _sp
    if not _os.environ.get("GITHUB_ACTIONS"):
        return True
    script = REPO / "scripts" / "ci_commit_state.sh"
    if not script.exists():
        print(f"[{slug}] WARNING: scripts/ci_commit_state.sh is missing — "
              f"nothing can be persisted mid-run", flush=True)
        return False
    try:
        r = _sp.run(["bash", str(script),
                     f"explainer: {why} {slug} [skip ci]", str(log_path)],
                    capture_output=True, text=True, timeout=180)
        if r.returncode != 0:
            print(f"[{slug}] WARNING: could not persist the posted log now "
                  f"(rc={r.returncode}); the end-of-run persist must catch it: "
                  f"{(r.stderr or r.stdout)[-200:]}", flush=True)
            return False
        if "union-merging" in (r.stdout or ""):
            # A lost push race used to be invisible here (rc=0 after the
            # retry) — and it used to cost the run every other uncommitted
            # artifact. Say it happened, so a missing verdict can be traced.
            print(f"[{slug}] posted-log push raced main and was union-merged; "
                  f"the run's other artifacts were kept", flush=True)
        return True
    except Exception as e:  # noqa: BLE001 — never break a run over bookkeeping
        print(f"[{slug}] WARNING: posted-log persist raised: {e}", flush=True)
        return False


def _absorb(log: dict, other: dict) -> int:
    """Add every upload `other` records that `log` lacks. Adds only: the
    run's own entry wins its slug, and nothing the run removed on purpose (a
    released claim, never persisted) can come back from a copy that never
    had it."""
    from scripts.merge_posted_log import _identity
    gained = 0
    posted = log.setdefault("posted", {})
    for slug, entry in (other.get("posted") or {}).items():
        if slug not in posted:
            posted[slug] = entry
            gained += 1
    uploads = log.setdefault("uploads", [])
    have = {_identity(u) for u in uploads}
    for u in other.get("uploads") or []:
        if _identity(u) not in have:
            uploads.append(u)
            have.add(_identity(u))
            gained += 1
    return gained


def _absorb_persisted(log: dict, log_path: Path) -> int:
    """Take back what a persist brought in from main. Returns how many.

    When a persist loses its push race, ci_commit_state.sh union-merges the
    file ON DISK with main, so the disk then holds every other run's uploads
    as well as ours. This run's `log` is still the dict it loaded at the
    start, and the next `_save_log` wrote that over the merged file — the
    push after it is a clean fast-forward, so nothing merges it back. From
    2026-10-07 to 2026-10-09 that wrote eight live videos out of the ledger
    (the twins video among them, re-uploaded two days later and sent to
    TikTok from its first render)."""
    try:
        disk = json.loads(Path(log_path).read_text())
    except Exception:  # noqa: BLE001 — the in-memory log is still the run's
        return 0
    gained = _absorb(log, disk)
    if gained:
        print(f"[posted-log] kept {gained} entr{'y' if gained == 1 else 'ies'} "
              f"other runs had put on main", flush=True)
    return gained


def _refresh_from_origin(log: dict, log_path: Path) -> int:
    """Add main's uploads to `log` (CI only, best effort, never raises).

    A run decides "already posted?" on the checkout it started from, and a
    queued explainer run starts from its DISPATCH commit: on 2026-10-09 the
    14:00 dispatch waited for the concurrency group until 15:32, missed the
    twins upload made at 15:31, and uploaded the twins story again at 16:43.
    Called before the run decides anything and again before every claim.
    run_trending_daily has refreshed this way since 2026-10-02."""
    import os as _os
    import subprocess as _sp
    if not _os.environ.get("GITHUB_ACTIONS"):
        return 0
    branch = _os.environ.get("CI_COMMIT_BRANCH", "main")
    try:
        try:
            rel = Path(log_path).resolve().relative_to(REPO).as_posix()
        except ValueError:
            rel = "state/explainer_posted_log.json"
        _sp.run(["git", "fetch", "-q", "origin", branch], cwd=REPO,
                capture_output=True, text=True, timeout=90, check=True)
        r = _sp.run(["git", "show", f"origin/{branch}:{rel}"], cwd=REPO,
                    capture_output=True, text=True, timeout=30, check=True)
        gained = _absorb(log, json.loads(r.stdout))
    except Exception as e:  # noqa: BLE001 — decide on the local ledger
        print(f"[posted-log] could not read origin/{branch} "
              f"({type(e).__name__}: {str(e)[:120]}) — deciding on the "
              f"local ledger", flush=True)
        return 0
    if gained:
        print(f"[posted-log] main had {gained} entr"
              f"{'y' if gained == 1 else 'ies'} this run's checkout did not",
              flush=True)
    return gained

# --------------------------------------------------------------------------
# NEAR-DUPLICATE GUARD
# --------------------------------------------------------------------------
# The posted log deduped on SLUG and nothing else, so two stories that were
# different rows in the config but the same VIDEO to a viewer both shipped.
# Auditing the log found 25 such pairs, including straight repeats:
#
#   2026-06-28  Human Brain Capacity          (posted twice the same day)
#   2026-06-28 / 2026-07-07  Space Debris Removal
#   2026-07-01 / 2026-07-10  Space Exploration Milestones
#   2026-08-21  World Hydropower Fell Below Its 1990 Level
#   2026-08-25  World Coal Power Fell Below Its 1990 Level
#
# That last pair is the shape the current forge produces: one template, one
# noun swapped. YouTube's repetitious-content policy is aimed squarely at it,
# and the operator is being penalised right now.
#
# Two measures, because they fail differently. Sequence ratio catches a
# reworded title; a significant-word overlap catches the template-with-one-swap
# that reads as a low ratio because the swapped word is long. Calibrated
# against the real 234-upload log: this refuses 16 of them (7%), which is the
# repeats and not the legitimately distinct stories.
# Calibrated against the real 234-upload log. 0.80/0.70 refused 16 (7%) but let
# "Human Memory Capacity" through four days after "Human Brain Capacity";
# 0.75/0.60 refuses 24 (10%) and catches it. The extra eight it takes are all
# one template with a noun swapped — "Caffeine Content Revealed" after "Sugar
# Content Revealed", "Longest Rivers On Earth" after "Tallest Trees on Earth" —
# which is exactly the pattern being penalised, even when the underlying data
# is genuinely different. The error costs are not symmetric: a false refusal
# costs one video from a queue that holds hundreds, a false accept costs
# channel standing.
# The guard itself moved to shared/near_duplicate.py (2026-10-02) so the
# trending channel runs the SAME one; these names stay for the callers and
# the tests, and tests/test_near_duplicate.py holds the shared copy to the
# original's behaviour.
from shared.near_duplicate import (_DUP_JACCARD, _DUP_SEQ, _DUP_STOP,  # noqa: E402,F401
                                   duplicate_of, sig_words as _sig_words)


# Outcomes a run can have. A gate HOLD is the fail-closed review working as
# designed; it is not a fault and must never be reported as one.
HELD_REASONS = {"editorial_hold", "story_hold", "showrunner_block", "duplicate_hold",
                "arm_quota_full", "not_current"}


def classify_results(results: list[dict]) -> dict:
    """Split a run's per-story results into posted / held / faults / dry.

    This exists as a named function because the exit code used to be
    `0 if ok == len(results) else 1`: one story held by the review gate turned
    a three-video day red, so every run looked the same and a genuinely dead
    run (2026-09-04, runner reclaimed mid-job) was indistinguishable from a
    healthy one. The rule is now explicit and tested.
    """
    posted = [r for r in results
              if r.get("ok") and str(r.get("url", "")).startswith("http")]
    held = [r for r in results
            if not r.get("ok") and r.get("error") in HELD_REASONS]
    faults = [r for r in results
              if not r.get("ok") and r.get("error") not in HELD_REASONS]
    dry = [r for r in results if r.get("ok") and r not in posted]
    return {"posted": posted, "held": held, "faults": faults, "dry": dry}


RUNS_PATH = REPO / "state" / "explainer_runs.json"
RUNS_KEEP = 30


def run_record(buckets: dict, dry_run: bool = False) -> dict:
    """One run's outcome, small enough to keep thirty of in state/.

    The explainer kept NOTHING about a run but its log: 2026-11-08..11
    posted zero across sixteen runs, each holding the same 75 stories, and
    the only way to see that was to open sixteen logs. Held stories are
    kept as slugs under their reason code, with one example of the words,
    so `scripts/explainer_health.py` can see a story stuck run after run.
    """
    held: dict[str, list[str]] = {}
    example: dict[str, str] = {}
    for r in buckets["held"]:
        code = str(r.get("error") or "?")
        held.setdefault(code, []).append(str(r.get("slug")))
        why = (r.get("reasons") or [None])[0]
        if why and code not in example:
            example[code] = str(why)[:160]
    return {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dry_run": bool(dry_run),
        "posted": [str(r.get("slug")) for r in buckets["posted"]],
        "held": held, "example": example,
        "faults": [{"slug": str(r.get("slug")),
                    "error": str(r.get("error"))[:200]}
                   for r in buckets["faults"]],
    }


def record_run(buckets: dict, dry_run: bool = False,
               path: Path | None = None) -> None:
    """Append this run's record to state/explainer_runs.json. A run that
    tried nothing (the day's slate already posted) is not recorded."""
    if not any(buckets[k] for k in ("posted", "held", "faults")):
        return
    path = path or RUNS_PATH
    try:
        runs = json.loads(path.read_text()).get("runs", [])
    except (OSError, ValueError):
        runs = []
    runs.append(run_record(buckets, dry_run))
    from shared.fsutil import atomic_write_json
    atomic_write_json(path, {"runs": runs[-RUNS_KEEP:]})


def exit_code_for(buckets: dict) -> int:
    """1 means SOMETHING IS BROKEN. Nothing else."""
    if buckets["faults"]:
        return 1
    if buckets["posted"] or buckets["held"] or buckets["dry"]:
        return 0
    # Nothing uploaded, nothing held, nothing rendered: the run did nothing and
    # cannot say why. That is a fault.
    return 1


_RUN_T0 = __import__("time").monotonic()


def _minutes_since(t0: float) -> float:
    import time
    return (time.monotonic() - t0) / 60.0


def _quality(channel: str) -> dict:
    """The registry's quality target for this channel's stories. Never
    raises: no target means the old behaviour — repair only on a block."""
    try:
        from shared import channel_registry as _cr
        return _cr.quality(channel, "data_story")
    except Exception:  # noqa: BLE001
        return {"target": None, "polish_rounds": 0, "polish_budget_min": 0}


#: Where `scene_repair` persists a repaired segment's {viz, perf}. The
#: renderer honours it as `plan_locked` on every later run.
_PLANS_DIR = REPO / "state" / "scene_plans"


def _plan_snapshot(slug: str):
    """The plan file's contents before a repair touches it — or None if
    there was none. Taken BEFORE `scene_repair.propose(apply_plan=True)`,
    which writes the plan before anyone knows whether the repair will
    stick."""
    try:
        pf = _PLANS_DIR / f"{slug}.json"
        return pf.read_text() if pf.exists() else None
    except Exception:  # noqa: BLE001
        return None


def _plan_restore(slug: str, snapshot) -> None:
    """Put the plan back the way it was — or remove it, if there was none.

    THE LOSING REPAIR'S PLAN OUTLIVED THE REPAIR. `fusion-net-energy-gain`,
    2026-09-16, off the CI logs: the bolt-grid cut blocked at 48; the
    repair re-rendered seg1 as a chart, scored 40, and this loop correctly
    REVERTED to the better cut — then the persist step committed the plan
    the repair had already written, and the next run printed
    "[studio] scene plan seg1: pictorial_race+block_wall" and replaced the
    bar race the showrunner had praised with a chart, before it started,
    on a decision this very loop had just rejected.

    A repair only sticks if it scores higher. Its plan now only sticks under
    the same rule. Never raises: this runs on the revert path of a live
    publish and a failed cleanup must not cost the kept cut.
    """
    try:
        pf = _PLANS_DIR / f"{slug}.json"
        if snapshot is None:
            if pf.exists():
                pf.unlink()
                print(f"[{slug}] losing repair's plan removed", flush=True)
            return
        _PLANS_DIR.mkdir(parents=True, exist_ok=True)
        pf.write_text(snapshot)
        print(f"[{slug}] plan restored to its pre-repair state", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[{slug}] plan restore skipped: {e}", flush=True)


def _opening_to_draw(sc: dict) -> int:
    """1 when a story has a hook line but no saved hook scene: it would
    open on its first beat's picture, held across the hook and the beat."""
    return int(bool((sc.get("hook") or "").strip())
               and not (isinstance(sc.get("hook_scene"), str)
                        and sc["hook_scene"].strip()))


def _beats_to_draw(sc: dict) -> int:
    """How many of a story's beats have no saved subject scene yet."""
    segs = [g for g in (sc.get("segments") or []) if isinstance(g, dict)]
    return sum(1 for g in segs if not g.get("illustrated_scene"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slugs", nargs="*",
                    help="story slugs to post (default: every story in config)")
    ap.add_argument("--channel", default="explainer",
                    help="channel slug for token routing: 'explainer' reads "
                         "YOUTUBE_TOKEN_JSON_EXPLAINER (default); '' uses the "
                         "original YOUTUBE_TOKEN_JSON")
    ap.add_argument("--check-channel", action="store_true",
                    help="print which channel the token maps to and exit "
                         "(read-only, posts nothing)")
    ap.add_argument("--dry-run", action="store_true",
                    help="render but do not upload")
    ap.add_argument("--publish", action="store_true",
                    help="EXPLICITLY opt in to uploading. Without this (and "
                         "without PUBLISH_ENABLED=1) publishing is FROZEN: the "
                         "pipeline renders + reviews but never uploads. The "
                         "channel's fail-closed kill-switch.")
    ap.add_argument("--force", action="store_true",
                    help="re-post even if the slug is in the posted log")
    ap.add_argument("--every-hours", type=float, default=0.0,
                    help="schedule uploads this many hours apart (private until "
                         "publishAt); 0 = publish immediately")
    ap.add_argument("--start-in-hours", type=float, default=1.0,
                    help="when scheduling, how long from now the first one posts")
    ap.add_argument("--config", type=Path, default=CONFIG,
                    help="story config JSON (default: data_learning/"
                         "niche.config.json; sibling channels pass their own)")
    ap.add_argument("--log", type=Path, default=LOG_PATH,
                    help="posted-log JSON (default: state/"
                         "explainer_posted_log.json)")
    ap.add_argument("--repair", type=int, default=2,
                    help="on a showrunner BLOCK, restructure the weakest scene "
                         "and re-render this many times before giving up "
                         "(0 = never repair)")
    ap.add_argument("--max-per-run", type=int, default=0,
                    help="render at most N new videos this run (0 = all); the "
                         "rest wait for the next run. Guards the CI job cap now "
                         "that each 3D render is slow.")
    args = ap.parse_args()

    if args.check_channel:
        from shared.uploaders import YouTubeUploader
        me = YouTubeUploader(channel=args.channel).whoami()
        print(f"token maps to channel: title={me['title']!r} "
              f"handle={me['handle']!r} id={me['id']}")
        return 0

    # THE FORMAT IS OFF (registry): nothing is authored, rendered or posted.
    # Above the rewrite claim on purpose - an off format changes no config.
    # A dry run uploads nothing and stays available for looking at a render.
    if not args.dry_run:
        from shared import channel_registry as _reg_off
        _off = _reg_off.format_off("explainer", "data_story")
        if _off:
            print(f"[post_stories] OFF: {_off}", flush=True)
            return 0

    # THE RE-AUTHOR LOOP, inbound: apply any ChatGPT rewrites that landed
    # since the last run BEFORE reading the config (shared/rewrite_mailbox:
    # validated by code, gated by the same rules this run applies). A held
    # story with an accepted rewrite renders in THIS run.
    if not args.dry_run:
        try:
            from shared import rewrite_mailbox as _rw
            _rep = _rw.claim_all(args.config)
            if _rep["applied"] or _rep["rejected"]:
                print(f"[rewrites] applied {len(_rep['applied'])}, "
                      f"rejected {len(_rep['rejected'])}, open {_rep['open']}",
                      flush=True)
        except Exception as _e:  # noqa: BLE001
            print(f"[rewrites] claim skipped: {_e}", flush=True)
    cfg = json.loads(args.config.read_text())
    stories = {s["slug"]: s for s in cfg.get("stories", [])}
    slugs = args.slugs or list(stories)
    # ROTATE PAST THE STICKY LOSERS. The default candidate list is config
    # order, and --max-per-run renders only its first N unposted entries —
    # THE SAME N EVERY RUN until one posts. On 2026-08-15 the four lead
    # candidates scored 39-48, got re-rendered and re-blocked by three
    # consecutive runs, and the channel posted NOTHING while ~40 untried
    # stories waited behind them. A story the showrunner blocked in the
    # last day is sent to the BACK of the queue — never skipped (the
    # standing ruling: it goes through and tries again; if everything was
    # recently blocked the order degrades to exactly the old behaviour),
    # just no longer allowed to starve stories that have never had a turn.
    if not args.slugs:
        recently_blocked = _recent_gate_blocks()
        if recently_blocked:
            slugs.sort(key=lambda s: s in recently_blocked)  # stable sort
            print(f"[post_stories] {len(recently_blocked)} recently-blocked "
                  f"stor(y/ies) rotated to the back of the queue", flush=True)
    # DRAWN FIRST. Only the illustrated look posts, and a story renders in
    # it only when every beat has a verified scene; the drawing clock is
    # ~20 minutes a video, so a story with none drawn rarely finishes. On
    # 2026-10-11 the morning run spent four hours on seven such stories and
    # posted nothing while stories with two of three beats drawn waited. A
    # stable sort: fewest beats still to draw go first, nothing is skipped.
    # A story the showrunner blocked recently still goes behind the rest
    # (the rotation above), whatever it has drawn — the posting workflow
    # passes its queue as --slugs, so this is where that list is ordered.
    _blocked = _recent_gate_blocks()
    # And among those, a story whose OPENING is drawn goes first (operator,
    # 2026-10-17, of three videos that each opened on their first beat's
    # picture for ten seconds because no hook scene had been drawn: "That
    # can't be an opening clip"). A tie-break, never a skip.
    slugs.sort(key=lambda s: (s in _blocked, _beats_to_draw(stories.get(s) or {}),
                              _opening_to_draw(stories.get(s) or {})))
    unknown = [s for s in slugs if s not in stories]
    if unknown:
        print(f"unknown slugs: {unknown}\navailable: {list(stories)}",
              file=sys.stderr)
        return 2

    log = _load_log(args.log)
    _refresh_from_origin(log, args.log)
    if not args.slugs:
        _reserve_superlative_slot(slugs, stories, log)
    results = []
    uploader = None
    # `posted` gates the SLATE (what the registry asks for); `attempts`
    # bounds the cost. A block costs a story, never the day — see the loop.
    posted = 0
    attempts = 0
    # Three tries per slot before the run gives up. Wide enough to survive a
    # bad patch in the queue (this morning four in a row were held), narrow
    # enough that a systematically broken render does not walk the catalogue.
    attempt_cap = max(6, (args.max_per_run or 4) * 3)
    when = datetime.now(timezone.utc) + timedelta(hours=args.start_in_hours)

    # PER-DAY cap, not just per-RUN. `--max-per-run` alone cannot hold the
    # registry's daily count when the workflow fires twice in a day (a cron
    # AND a chained trigger, or a manual re-run after a partial): the posted
    # log dedupes SLUGS, so a second run simply posts the NEXT four stories
    # — different videos, same day, 8/4. Count what already went out today
    # and shrink this run's budget by it. `--force` re-posts are exempt: an
    # operator explicitly re-shipping a fixed video is not a scheduling bug.
    # THE A/B SPLIT IS A SLATE, not a coin per story (shared/style_arms.py
    # quota): with 4 a day at 50/50 the day is 2 of each look. Per story
    # alone, the look the gate held all day simply lost its slots to the
    # other one and "50/50" shipped 4-0.
    from shared import style_arms as _arms_q
    _day_cap = args.max_per_run
    _arm_quota = _arms_q.quota(_day_cap) if _day_cap else {}
    _today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    _arm_done: dict = {}
    for _e in log["posted"].values():
        if str(_e.get("at", "")).startswith(_today):
            _a = _e.get("style_arm") or "current"
            _arm_done[_a] = _arm_done.get(_a, 0) + 1
    if _arm_quota:
        print(f"[post_stories] today's looks: quota {_arm_quota}, "
              f"posted {_arm_done or {}}", flush=True)

    if args.max_per_run and not args.force:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        posted_today = sum(
            1 for e in log["posted"].values()
            if str(e.get("at", "")).startswith(today))
        if posted_today:
            budget = max(0, args.max_per_run - posted_today)
            print(f"[post_stories] {posted_today} already posted today — "
                  f"this run's budget is {budget} (per-day cap "
                  f"{args.max_per_run})", flush=True)
            args.max_per_run = budget
            if budget == 0:
                print("[post_stories] the day is full — nothing to do",
                      flush=True)
                return 0

    # FAIL-CLOSED publish control. Publishing is FROZEN unless explicitly opted
    # into; nothing here can silently upload. See scripts/editorial_gate.py.
    from scripts import editorial_gate as _eg
    frozen = not args.dry_run and not _eg.publish_enabled(args.publish)
    if frozen:
        print("[post_stories] PUBLISH FROZEN — rendering + reviewing only, NOT "
              "uploading. Pass --publish (or set PUBLISH_ENABLED=1) to upload.",
              flush=True)

    # WHERE THE RUN IS (shared/run_progress.py; operator, 2026-10-12: "you
    # need to add something so we have a better guess"). Bookkeeping only.
    from shared import run_progress as _run_progress
    _prog = _run_progress.Tracker(
        args.channel or "explainer",
        push=bool(os.environ.get("GITHUB_ACTIONS")) and not args.dry_run)
    _prog_slug = None

    def _prog_close():
        if _prog_slug is None:
            return
        _r = next((r for r in reversed(results)
                   if r.get("slug") == _prog_slug), None)
        if _r and _r.get("ok") and _r.get("url"):
            _prog.finish(_prog_slug, "posted", _r.get("url"))
        else:
            _prog.finish(_prog_slug, str((_r or {}).get("error") or "skipped"))

    for slug in slugs:
        _prog_close()
        _prog_slug = None
        sc = stories[slug]
        if not args.force and slug in log["posted"]:
            _rec = log["posted"][slug]
            if _rec.get("state") == "uploading" or _rec.get("url") is None:
                # A CLAIM WITH NO URL. Some previous run reached the upload
                # call and never came back to record the result — the video
                # may well be live. Re-posting is the one action that cannot
                # be undone, so this stays held until a person looks.
                print(f"[{slug}] HELD — a previous run claimed this slot at "
                      f"{_rec.get('claimed_at')} and never confirmed a URL. "
                      f"The video may already be on the channel. Check it, "
                      f"then either delete it or add the URL to the log; "
                      f"--force overrides.")
                results.append({"slug": slug, "ok": False,
                                "error": "unconfirmed_upload_hold"})
                continue
            print(f"[{slug}] already posted -> {_rec.get('url')}, "
                  f"skipping (use --force to repost)")
            continue

        # NEAR-DUPLICATE OF SOMETHING ALREADY UP. Checked before the render
        # budget and before the editorial gate: it costs nothing, it can never
        # become un-true later in the run, and a repeat is the one refusal that
        # protects the CHANNEL rather than the video.
        if not args.force:
            # ...on ANY data channel: trending told the landline story three
            # times before this channel told it a fourth (2026-10-02)
            try:
                from shared import near_duplicate as _nd
                _others = _nd.corpus_titles(_nd.posted_corpus(root=REPO))
            except Exception:  # noqa: BLE001
                _others = []
            _dup = duplicate_of(
                sc.get("title") or slug,
                [e.get("title") for e in log["posted"].values()] + _others)
            if _dup:
                print(f"[{slug}] NOT POSTING — too close to a video already "
                      f"up: {_dup!r}. The story is fine; the PACKAGING "
                      f"repeats. Retitle it and it ships.")
                # `repeat` says WHICH kind, for the rewrite mailbox: a
                # title repeat is a words job (retitle it), a story repeat
                # is not (shared/rewrite_mailbox.file_for_run).
                results.append({"slug": slug, "ok": False,
                                "error": "duplicate_hold", "duplicate_of": _dup,
                                "repeat": "title"})
                continue

        # Check the run's render budget FIRST — before the editorial gate.
        # `pre_render_verdict` is an LLM call (rate-limited on the free Groq
        # tier); running it on every backlog story ahead of this check burns
        # the whole run's rate-limit budget reviewing stories that get
        # deferred anyway, and starves the ones that would actually render
        # (see the 2026-08-06/07 explainer.yml failures: "done: 0/5 ok"
        # after dozens of "[groq] 429 rate-limited" retries). Deferred
        # stories still get reviewed — on the run where they're actually up.
        # THE SLATE COUNTS WHAT POSTED, NOT WHAT WAS ATTEMPTED.
        #
        # Operator, 2026-09-09: "the gates can block stuff but then we try
        # again — no, never posting."
        #
        # `rendered` was incremented BEFORE the render and before the
        # showrunner, so a BLOCK consumed a slot exactly as if it had posted.
        # That morning's run rendered four stories, the gate held all four,
        # the budget hit zero, and all 79 remaining stories in the queue
        # printed "deferred to next run". The channel went dark for a day
        # with a full queue and a working pipeline — the gates were right
        # every time and it still cost the whole slate.
        #
        # A block costs a STORY. It must never cost the day. So the slate is
        # gated on `posted`, and a separate, larger cap bounds the ATTEMPTS
        # so a systematically broken run still stops instead of grinding
        # through the whole catalogue.
        if args.max_per_run and posted >= args.max_per_run:
            print(f"[{slug}] slate full ({posted}/{args.max_per_run} posted)")
            continue
        if _arm_quota and not args.force:
            _planned = _arms_q.choose(slug)
            if _arm_done.get(_planned, 0) >= _arm_quota.get(_planned, 0):
                print(f"[{slug}] {_planned} look's slots are full today "
                      f"({_arm_done.get(_planned, 0)}/{_arm_quota.get(_planned, 0)})"
                      f" — kept for another day", flush=True)
                continue
        if attempts >= attempt_cap:
            print(f"[{slug}] deferred to next run — {attempts} attempts made "
                  f"for {posted} post(s), attempt cap {attempt_cap} reached",
                  flush=True)
            continue

        # PRE-RENDER editorial gate (#2 real data, #3 premise bar). A story that
        # can never publish — synthetic numbers, or a searchable-noun premise —
        # is HELD before we spend a render on it. Previews (--dry-run) still
        # render so the result can be eyeballed, but the verdict is printed.
        # PACE (operator, 2026-10-05: "15 seconds per beat is far too long").
        # The gate below holds a story over the registry's beat budget; the
        # brain gets to tighten it first — validated like any rewrite (the
        # numbers derivable, no new entity, the gate still passes) and
        # persisted to the config the renderer re-reads, once.
        _prog_slug = slug
        _prog.mark(slug, "prep")
        try:
            from shared import pacing as _pacing
            _pacing.tighten(sc, config_path=args.config,
                            log=lambda m: print(f"[{slug}] {m}", flush=True))
        except Exception as _pe:  # noqa: BLE001 — the gate still decides
            print(f"[{slug}] pace tighten skipped: {_pe}", flush=True)
        # THE NARRATION TELLS A STORY (operator, 2026-10-09: "this whole
        # thing is just us reading off numbers to people"). A beat that reads
        # off a list, or names a group nobody knows, is retold by the brain
        # — validated like any rewrite, heard against the old one by a
        # listener, persisted once. A story still told as a readout after
        # the retell is not rendered this run (operator, same day: "make
        # sure that this never happens again ... stuff posting that isn't
        # updated"): it stays in the queue and the next run retells it again.
        try:
            from shared import narration as _narration
            _rt = _narration.retell(sc, config_path=args.config,
                                    log=lambda m: print(f"[{slug}] {m}", flush=True))
            # A retell that did nothing says WHY: until 2026-11-29 a story
            # the deterministic gate held on its words was skipped here in
            # silence and then held `not_current` as "kept for the next
            # retell" -- five forge stories, every run of 11-28.
            if _rt and not _rt.get("changed") and _rt.get("reasons"):
                print(f"[{slug}] not retold: {_rt['reasons'][0]}", flush=True)
        except Exception as _ne:  # noqa: BLE001
            print(f"[{slug}] retell skipped: {_ne}", flush=True)
        if not args.dry_run:
            from shared import narration as _narration
            _told = _narration.problems(sc)
            if _told:
                print(f"[{slug}] NOT RENDERING — the narration is not to "
                      f"today's standard: {_told[0]}; kept for the next "
                      f"retell", flush=True)
                results.append({"slug": slug, "ok": False,
                                "error": "not_current", "reasons": _told})
                continue
        # The brain's verdict on these words is kept on the story
        # (`editorial_gate.judged`): asked once per wording, honoured by the
        # rewrite mailbox's claim and by this run alike.
        pre = _eg.judged(sc, config_path=args.config,
                         log=lambda m: print(f"[{slug}] {m}", flush=True))
        if not pre["ok"]:
            print(f"[{slug}] EDITORIAL HOLD (pre-render): "
                  + "; ".join(pre["reasons"][:8]), flush=True)
            if not args.dry_run:
                results.append({"slug": slug, "ok": False,
                                "error": "editorial_hold",
                                "reasons": pre["reasons"]})
                continue
        # STORY FIRST (operator, 2026-11-17: "our scripts suck ... go find
        # that and do it" — data_learning/STORY_FIRST_SCRIPT_PLAYBOOK.md
        # §11). A blind 100-point scorecard on the script and its planned
        # pictures, BEFORE the render: under the registry's `story_gate`
        # bar the story is not rendered — it goes to the rewrite mailbox
        # with its weakest criterion named (or to be re-conceived from its
        # data), never parked. One brain call per wording; the card is kept
        # on the story. No judge answering adds nothing: the gates above and
        # the showrunner still decide, and the log says so.
        try:
            from shared import story_brief as _sb
            _sd = _sb.gate(sc, config_path=args.config,
                           log=lambda m: print(f"[{slug}] {m}", flush=True))
        except Exception as _se:  # noqa: BLE001
            print(f"[{slug}] scorecard skipped: {_se}", flush=True)
            _sd = {"action": "unscored"}
        if _sd["action"] in ("rewrite", "reconceive", "hold"):
            print(f"[{slug}] STORY HOLD (pre-render): {_sd['reason']}",
                  flush=True)
            if not args.dry_run:
                results.append({"slug": slug, "ok": False,
                                "error": "story_hold",
                                "reasons": _sb.hold_reasons(_sd)})
                continue
        # THE SAME STORY BY THE BRAIN'S READING, across the data channels —
        # one text call per story that is about to render, after the gate
        # (the word measures ran before the budget). "Landlines Peaked In
        # 2006" was the fourth telling of a race trending had already run
        # three times (2026-10-02). Fails open when no backend answers.
        if not args.force and not args.dry_run:
            try:
                from shared import near_duplicate as _nd
                _cand = {"title": sc.get("title"), "hook": sc.get("hook"),
                         "topic": " / ".join((g.get("topic") or "")
                                             for g in sc.get("segments", [])[:3])}
                _same = _nd.brain_duplicate_of(
                    _cand, _nd.corpus_titles(_nd.posted_corpus(root=REPO)))
            except Exception:  # noqa: BLE001
                _same = None
            if _same:
                print(f"[{slug}] NOT POSTING — the same story as a video "
                      f"already up on a data channel: {_same!r} (the brain's "
                      f"reading). A new title over the same comparison is a "
                      f"repeat.", flush=True)
                results.append({"slug": slug, "ok": False,
                                "error": "duplicate_hold", "duplicate_of": _same,
                                "repeat": "story"})
                continue
        attempts += 1
        out = OUTPUT_DIR / f"story_{slug}.mp4"
        print(f"[{slug}] rendering -> {out}", flush=True)
        _prog.mark(slug, "render")
        from data_learning import studio_render       # lazy: needs Pillow etc.
        try:
            studio_render.render(slug, out, config_path=args.config,
                                 stop_if_retired=not args.force)
        except studio_render.RetiredLook as _rl:
            print(f"[{slug}] NOT RENDERED — {_rl}; the next run finishes "
                  f"drawing it", flush=True)
            results.append({"slug": slug, "ok": False,
                            "error": "not_current", "reasons": [str(_rl)]})
            continue

        # MADE TO TODAY'S STANDARD, or not judged and not posted: the look,
        # the hook the render settled on, the narration (shared/currency).
        if not args.dry_run:
            from shared import currency as _currency
            try:
                _fresh = next((s_ for s_ in json.loads(Path(args.config).read_text())
                               .get("stories", []) if s_.get("slug") == slug), sc)
            except Exception:  # noqa: BLE001
                _fresh = sc
            _stale = _currency.problems(out, _fresh)
            if _stale:
                print(f"[{slug}] NOT POSTING — not made to today's standard: "
                      + "; ".join(_stale[:3]) + " — kept for another run",
                      flush=True)
                results.append({"slug": slug, "ok": False,
                                "error": "not_current", "reasons": _stale})
                continue

        # A render that fell back to a look with no slot today (operator,
        # 2026-10-09: "we are only posting b type videos from here on out" —
        # the old look's weight is 0, so its quota is 0) is not judged at
        # all: the showrunner's minutes go to a story that can post. Its
        # drawn beats are kept on the story, so a later render can finish it.
        if _arm_quota and not args.force:
            from shared import style_arms as _style_arms0
            _rendered = _style_arms0.read(out).get("style_arm") or "current"
            if _arm_done.get(_rendered, 0) >= _arm_quota.get(_rendered, 0):
                print(f"[{slug}] rendered in the {_rendered} look, which has no "
                      f"slot today — skipping the review, kept for another "
                      f"day", flush=True)
                results.append({"slug": slug, "ok": False,
                                "error": "arm_quota_full"})
                continue

        # SHOWRUNNER gate  (see the repair loop below: a BLOCK is a diagnosis
        # to act on, not the end of the story) — the editor with a veto. A headless Claude actually
        # WATCHES the finished video (extracts frames + reads the transcript)
        # and grades it against docs/DIRECTOR.md. Its verdict is authoritative.
        #
        # Fail direction depends on intent: on a PUBLISH run the gate fails
        # CLOSED — if the reviewer can't run (no key, API/ffmpeg error, timeout)
        # we do NOT know the video is good, so we HOLD it. Only a preview/frozen
        # run fails open (so iteration isn't blocked by infra). "If this is not
        # clearly good, it does not publish."
        will_upload = not args.dry_run and not frozen
        ctx = {"slug": slug, "title": sc.get("title"),
               "hook": sc.get("hook"), "closing": sc.get("closing"),
               "segments": [s.get("say") or s.get("topic")
                            for s in sc.get("segments", [])][:8]}
        # which A/B look this render is (shared/style_arms.py) — recorded
        # with the verdict so the arms can be compared; never a gate input
        from shared import style_arms as _style_arms
        ctx["style_arm"] = _style_arms.read(out).get("style_arm") or "current"
        # The policy — fail CLOSED on a publish run, SHOWRUNNER=off refused on
        # a publish run, a BLOCK is sovereign — moved to
        # `shared/showrunner_gate.py` so the trending channel (6 videos a day,
        # previously unwatched) runs the SAME gate rather than a second copy
        # of it. See docs/SYSTEM_AUDIT.md §D.
        from shared import showrunner_gate as _gate
        if will_upload and os.environ.get("REVIEW_MAILBOX", "1") not in ("0", "off"):
            # THE JUDGE OF LAST RESORT (shared/review_mailbox.py). This only
            # ADDS: if nobody can watch this render the gate still holds it
            # exactly as before, but the render is kept as an artifact and a
            # review request is filed for ChatGPT. `scripts/claim_reviews.py`
            # publishes it later, only on a code-decided ship.
            _rid = os.environ.get("GITHUB_RUN_ID", "")
            ctx["mailbox"] = {"channel": args.channel, "run_id": _rid,
                              "artifact": f"held-renders-{_rid or 'local'}"}
        _prog.mark(slug, "review")
        gate = _gate.run(out, slug=slug, context=ctx, will_upload=will_upload)
        _gate.log(gate, slug)
        blocked = gate["blocked"]
        verdict = gate["verdict"]

        # ---- BOUNDED SELF-REPAIR ------------------------------------------
        # The gate's verdict names the weakest scene and why. Rather than drop
        # the video there, restructure that ONE scene (scene_repair picks a
        # claim-compatible depiction, objective-gated then vision-ranked),
        # re-render, and let the gate judge again. The gate still decides —
        # this only gives it a better cut to judge. Bounded: a cut only ever
        # uploads on a SHIP verdict, so a repair that lands worse simply keeps
        # the video held, exactly as before.
        #
        # ...AND IT DOES NOT STOP AT THE PASS BAR (operator 2026-09-23: "We
        # need to be building a system that consistently puts out 90s").
        # A cut that SHIPS below the registry's quality target is repaired
        # too, `polish_rounds` times, while the run's wall clock allows —
        # the gate still decides everything, this only hands it better cuts.
        repairs = 0
        _q = _quality(args.channel)
        while (verdict or {}).get("score") is not None:
            _score = verdict["score"]
            _under = _q["target"] is not None and _score < _q["target"]
            _cap = max(args.repair, _q["polish_rounds"]) if blocked \
                else _q["polish_rounds"]
            if not (blocked or _under) or repairs >= _cap:
                break
            if not blocked and _minutes_since(_RUN_T0) > _q["polish_budget_min"]:
                print(f"[{slug}] polish skipped: {_minutes_since(_RUN_T0):.0f} "
                      f"min into the run, budget {_q['polish_budget_min']:.0f}",
                      flush=True)
                break
            repairs += 1
            _undo = None
            _plan_before = _plan_snapshot(slug)
            try:
                if ctx.get("style_arm") == "illustrated":
                    # An illustrated video has no chart to swap: the brain
                    # redraws the scene the judge named, from its words.
                    from scripts import scene_redraw as _rd
                    plan = _rd.propose(slug, verdict, args.config)
                    _undo = plan["undo"]
                    print(f"[{slug}] {'repair' if blocked else 'polish'} "
                          f"{repairs}/{_cap}: redrew seg{plan['window']} "
                          f"({plan['role']}) toward {_q['target']}", flush=True)
                else:
                    from scripts import scene_repair as _sr2
                    # `propose` WRITES the plan file before the A/B is judged —
                    # keep what was there so a losing repair can be undone.
                    plan = _sr2.propose(slug, verdict, apply_plan=True)
                    print(f"[{slug}] {'repair' if blocked else 'polish'} "
                          f"{repairs}/{_cap}: seg {plan.get('seg')} -> "
                          f"{plan.get('chosen')}", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"[{slug}] repair {repairs} could not plan a fix: "
                      f"{str(e)[:160]}", flush=True)
                break
            # KEEP THE BEST CUT, NOT THE LAST ONE.
            #
            # This re-rendered over `out` and replaced the verdict
            # unconditionally, so a repair that landed WORSE threw away a
            # better video — and the docstring above ("a repair that lands
            # worse simply keeps the video held, exactly as before") was
            # describing behaviour the code did not have. Measured on the
            # 2026-08-12 explainer slate, where repair moved:
            #
            #     urban   53 -> 48      hydro   48 -> 39
            #     hunger  44 -> 35      macao   56 -> 69
            #
            # three of four downhill, each one discarding the better cut.
            # The gate still decides everything; we just stop throwing away
            # its best judgment. A repair only sticks if it scores higher.
            import shutil as _sh
            _prev_score = (verdict or {}).get("score")
            _keep = out.with_suffix(".prerepair.mp4")
            try:
                _sh.copy2(out, _keep)
            except Exception:                        # noqa: BLE001
                _keep = None
            # The cut's ARM travels with the cut. A re-render can land in a
            # different arm than the first (the first fell back to the current
            # look, the repair's drafts were verified): ctx was read once, so
            # invasive-species-price-tag shipped illustrated with "current" in
            # every verdict row and got the chart repair instead of a redraw
            # (2026-09-23). Its sidecar is kept and restored with the video.
            _arm_before = ctx.get("style_arm")
            _side = _style_arms.sidecar(out)
            _side_keep = None
            try:
                if _side.exists():
                    _side_keep = _side.read_bytes()
            except Exception:                        # noqa: BLE001
                _side_keep = None
            studio_render.render(slug, out, config_path=args.config)
            ctx["style_arm"] = _style_arms.read(out).get("style_arm") or "current"
            new_gate = _gate.run(out, slug=slug, context=ctx,
                                 will_upload=will_upload)
            _new_score = (new_gate.get("verdict") or {}).get("score")
            # Ranked by (ships, score): a higher-scoring cut the gate BLOCKS
            # never replaces one it ships — a polish round can only improve
            # what goes out, never cost the slot.
            _better = (_new_score is not None and _prev_score is not None
                       and (not new_gate["blocked"], _new_score)
                       > (not blocked, _prev_score))
            if _better or _prev_score is None:
                gate, blocked = new_gate, new_gate["blocked"]
                verdict = new_gate["verdict"]
                print(f"[{slug}] after repair {repairs}: "
                      f"{'BLOCK' if blocked else 'SHIP'} "
                      f"score={_new_score} — "
                      f"{verdict.get('one_line') or gate['reason']}",
                      flush=True)
            else:
                print(f"[{slug}] repair {repairs} scored {_new_score}"
                      f"{' but the gate BLOCKED it' if new_gate['blocked'] else ''}"
                      f" vs {'shipping ' if not blocked else ''}{_prev_score} "
                      f"— REVERTING to the better cut", flush=True)
                if _keep and _keep.exists():
                    _sh.move(str(_keep), str(out))
                    ctx["style_arm"] = _arm_before
                    if _side_keep is not None:
                        _side.write_bytes(_side_keep)
                    _gate.log(gate, slug)      # re-assert the kept verdict
                # ...and the plan that produced the losing cut goes with it,
                # or the next run locks it in anyway (fusion, 2026-09-16).
                _plan_restore(slug, _plan_before)
                if _undo is not None:          # ...and so does a losing redraw
                    _undo()
            if _keep and Path(_keep).exists():
                Path(_keep).unlink(missing_ok=True)

        # THE JUDGE'S PER-DEPICTION GRADES GO BACK TO THE BRAIN — from the
        # FINAL verdict, i.e. the cut that shipped or held after repair. A
        # learning signal only: nothing above or below reads it to decide.
        try:
            from data_learning import viz_director as _vd
            _vd.grade_mechanics(sc, (verdict or {}).get("depictions"),
                                config_path=args.config)
        except Exception as _e:  # noqa: BLE001
            print(f"[{slug}] depiction grades skipped: {_e}", flush=True)

        if args.dry_run:
            print(f"[{slug}] dry-run: rendered, not uploading")
            results.append({"slug": slug, "ok": True,
                            "url": "(dry-run)" if not blocked
                                   else "(dry-run, showrunner BLOCK)"})
            posted += 1        # a preview fills its slot; nothing is uploaded
            continue

        if blocked:
            print(f"[{slug}] NOT POSTING — held by the review gate as not up to "
                  f"standard. See {out.name}.showrunner.json.", flush=True)
            results.append({"slug": slug, "ok": False,
                            "error": "showrunner_block"})
            continue

        # the look it ACTUALLY rendered in (a new-look story whose scenes
        # could not all be drawn renders in the current look) takes a slot
        # of THAT look — and waits for another day if those are full
        _arm_now = ctx.get("style_arm") or "current"
        if (_arm_quota and not args.force
                and _arm_done.get(_arm_now, 0) >= _arm_quota.get(_arm_now, 0)):
            print(f"[{slug}] passed, but it rendered in the {_arm_now} look and "
                  f"those slots are full today — not posting it today",
                  flush=True)
            results.append({"slug": slug, "ok": False, "error": "arm_quota_full"})
            continue

        if frozen:
            print(f"[{slug}] rendered + reviewed OK, but PUBLISH FROZEN — not "
                  f"uploading. Re-run with --publish to release.", flush=True)
            results.append({"slug": slug, "ok": True, "url": "(frozen)"})
            posted += 1        # it cleared every gate; publishing is frozen
            continue

        if uploader is None:                 # lazy import → clear error if deps
            from shared.uploaders import YouTubeUploader
            uploader = YouTubeUploader(channel=args.channel)
        # studio_render writes a title-aligned thumbnail next to the mp4.
        thumb = out.with_suffix(".jpg")
        # Localized titles/descriptions (best-effort; English always ships).
        try:
            from shared.localize import localize_meta
            localizations = localize_meta(
                sc.get("title", slug), _human_body(sc), _desc_suffix(sc, out))
        except Exception as e:  # noqa: BLE001 — never let i18n block a post
            print(f"[{slug}] localization skipped: {e}", flush=True)
            localizations = {}
        # Upload is the one step that legitimately fails mid-batch (YouTube's
        # daily upload cap, a transient 5xx, a single bad video). Don't let one
        # failure abort the rest — record it and move on. The one exception is
        # the daily upload-limit: once hit, EVERY remaining upload will fail the
        # same way, so stop early rather than burn render time on videos that
        # physically can't post until the cap resets.
        # CLAIM THE SLOT BEFORE UPLOADING.
        #
        # The record used to be written AFTER `upload()` returned. The video
        # is live on YouTube the moment the API accepts it, so every failure
        # mode in between — a read timeout on the response, a connection
        # reset, a retry inside the client, the runner being reclaimed —
        # leaves a video on the channel that NOTHING recorded. The next run
        # sees the slug as un-posted and uploads it again.
        #
        # That is what happened on 2026-09-07: two of the same video on the
        # data channel, one entry in the log. The old comment here closed the
        # window between one upload and the NEXT RENDER; it never closed the
        # window around the upload itself, which is the only one that matters.
        #
        # An orphan is strictly better than a duplicate: a claim with no URL
        # says "check this slug by hand", and a duplicate says nothing at all
        # until a person notices it on the channel. `run_third.py` has claimed
        # its slot this way since 2026-08; this brings the explainer in line.
        # ANOTHER RUN MAY HAVE POSTED IT while this one rendered: the
        # checkout is the dispatch commit, often an hour or more old.
        _refresh_from_origin(log, args.log)
        if not args.force and slug in log["posted"]:
            print(f"[{slug}] NOT POSTING — another run already posted or "
                  f"claimed it: {log['posted'][slug].get('url')}", flush=True)
            results.append({"slug": slug, "ok": False,
                            "error": "duplicate_hold",
                            "duplicate_of": log["posted"][slug].get("title"),
                            "repeat": "posted"})
            continue
        # THE GO-LIVE TIME IS PICKED HERE, against the log just refreshed
        # from main — not at run start, and never alone (operator,
        # 2026-10-14: "we can't drop 3 videos in 2 hours"). A run that
        # rendered past its own `when`, or a mailbox ship that went out
        # meanwhile, pushes this one to the next time the registry's gap
        # allows (shared/post_spacing).
        from shared import post_spacing
        publish_at = post_spacing.schedule(
            args.channel or "explainer", log, want=when if args.every_hours > 0 else None)
        if args.every_hours > 0:
            when = max(when, post_spacing.parse(publish_at)
                       or datetime.now(timezone.utc)) \
                + timedelta(hours=args.every_hours)
        print(f"[{slug}] uploading"
              + (f" (scheduled {publish_at})" if publish_at else " (public now)"),
              flush=True)
        _claim = {
            "claimed_at": datetime.now(timezone.utc).isoformat(),
            "title": sc.get("title"), "publish_at": publish_at,
            "url": None, "state": "uploading",
        }
        log["posted"][slug] = _claim
        log.setdefault("uploads", []).append(dict(_claim, slug=slug))
        _save_log(log, args.log)
        _prog.mark(slug, "upload")
        if not _persist_posted_log_now(args.log, slug, why="claim upload slot"):
            # A CLAIM NOBODY ELSE CAN SEE PROTECTS NOBODY. If it did not
            # reach main, a queued run would decide on a ledger without it
            # and post this story again — so this run does not post it at
            # all. Released locally; the next run retries it.
            log["posted"].pop(slug, None)
            log["uploads"] = [u for u in (log.get("uploads") or [])
                              if not (u.get("slug") == slug
                                      and u.get("url") is None)]
            _save_log(log, args.log)
            print(f"[{slug}] ClaimNotDurable: the upload claim could not be "
                  f"pushed to main — refusing to upload (a duplicate is worse "
                  f"than a gap); the next run retries it", flush=True)
            results.append({"slug": slug, "ok": False,
                            "error": "ClaimNotDurable: claim not pushed"})
            continue
        _absorb_persisted(log, args.log)
        try:
            res = uploader.upload(
                file_path=out,
                title=sc.get("title", slug)[:100],
                description=_description(sc, out),
                tags=_merged_tags(sc),
                publish_at=publish_at,
                thumbnail=thumb if thumb.exists() else None,
                localizations=localizations,
            )
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            limit_hit = ("uploadLimitExceeded" in msg
                         or "exceeded the number of videos" in msg)
            print(f"[{slug}] UPLOAD FAILED: {msg}", flush=True)
            # Release the claim ONLY for errors that cannot have put a video
            # on the channel. A timeout or a reset may well have — the upload
            # is accepted server-side before the response comes back — so
            # those keep the claim and the slug stays held until a person
            # looks. Refusing to post again is the safe side of this.
            _certain = ("uploadLimitExceeded" in msg
                        or "exceeded the number of videos" in msg
                        or "quotaExceeded" in msg
                        or "Unauthorized" in msg or "401" in msg
                        or "403" in msg)
            if _certain:
                log["posted"].pop(slug, None)
                log["uploads"] = [u for u in (log.get("uploads") or [])
                                  if not (u.get("slug") == slug
                                          and u.get("url") is None)]
                _save_log(log, args.log)
            else:
                print(f"[{slug}] the claim STAYS — this error can leave a "
                      f"video live, and a duplicate is worse than a gap. "
                      f"Check the channel for {slug!r}.", flush=True)
            results.append({"slug": slug, "ok": False, "error": msg})
            if limit_hit:
                print("[post_stories] YouTube daily upload cap reached — "
                      "stopping; remaining stories will retry next run.",
                      flush=True)
                break
            continue
        url = getattr(res, "url", None) or str(res)
        print(f"[{slug}] uploaded -> {url}", flush=True)
        log["posted"][slug] = {
            "url": url, "title": sc.get("title"),
            "at": datetime.now(timezone.utc).isoformat(),
            "publish_at": publish_at,
            "state": "posted",
            # WHAT IT WAS, not just that it happened — see _creative_facts.
            **_creative_facts(slug, sc, out, verdict),
        }
        # EVERY upload, append-only. `posted` is keyed by SLUG, so a second
        # upload of the same slug overwrites the first and the log cannot even
        # REPRESENT the duplicate — which is why 2026-09-07 read as one upload
        # while two were live. This list can, so a duplicate is detectable
        # instead of invisible.
        for _u in reversed(log.get("uploads") or []):
            if _u.get("slug") == slug and _u.get("url") is None:
                _u["url"] = url
                _u["state"] = "posted"
                _u["at"] = log["posted"][slug]["at"]
                break
        _save_log(log, args.log)
        # Durable BEFORE the next render starts — a reclaimed runner between
        # here and the end of the run would otherwise cost a duplicate upload.
        if _persist_posted_log_now(args.log, slug):
            _absorb_persisted(log, args.log)
        posted += 1                     # the slate counts THIS, not attempts
        _arm_done[_arm_now] = _arm_done.get(_arm_now, 0) + 1
        results.append({"slug": slug, "ok": True, "url": url})
        # Shipped (gate passed, YouTube took it): same cut to TikTok.
        from shared.crosspost import crosspost
        xposts = crosspost(args.channel, out, sc.get("title", slug)[:100],
                           _description(sc, out), _merged_tags(sc),
                           publish_at=publish_at)
        if xposts:
            results[-1]["crossposts"] = xposts

    # ------------------------------------------------------------------ #
    # HONEST OUTCOME. This used to be `0 if ok == len(results) else 1`, so a
    # run that uploaded three videos and had a fourth HELD BY THE GATE exited
    # red — identical, at a glance, to a run that crashed in the first minute.
    # Every explainer run was red for days; on 2026-09-04 a run genuinely died
    # (the GitHub runner was reclaimed mid-job) and nothing distinguished it
    # from the healthy ones.
    #
    # A gate hold is the system WORKING — it is the whole point of the
    # fail-closed review. It is not a fault and must not be reported as one.
    # The exit code now means "something is broken", nothing else. Whether the
    # channel actually posted today is a separate question, asked separately
    # (see the workflow's day-level check), because a quiet day and a broken
    # day need different reactions.
    # ------------------------------------------------------------------ #
    _prog_close()
    _prog.end()
    _b = classify_results(results)
    posted, held, faults, dry = (_b["posted"], _b["held"],
                                 _b["faults"], _b["dry"])

    # THE RE-AUTHOR LOOP, outbound: every story this run held for WORD
    # reasons, or the judge blocked, is filed for ChatGPT to rewrite —
    # with its data, the exact rules and the exact reasons. A held slot is
    # re-authored, not parked (the trending channel has had this since
    # `_backfill`; the explainer had nothing).
    if not args.dry_run:
        try:
            from shared import rewrite_mailbox as _rw
            _filed = _rw.file_for_run(results, stories)
            if _filed:
                print(f"[rewrites] {len(_filed)} rewrite request(s) filed for "
                      f"ChatGPT (exchange/rewrites/OPEN.json)", flush=True)
        except Exception as _e:  # noqa: BLE001
            print(f"[rewrites] filing skipped: {_e}", flush=True)

    try:
        record_run(_b, dry_run=args.dry_run)
    except Exception as _e:  # noqa: BLE001 — a record never fails a run
        print(f"[runs] record skipped: {_e}", flush=True)

    print(f"\ndone: {len(posted)} posted, {len(held)} held by the gate, "
          f"{len(faults)} faults"
          + (f", {len(dry)} dry-run/frozen" if dry else ""))
    for r in held:
        print(f"   held  {r['slug']}: {r.get('error')}")
    for r in faults:
        print(f"   FAULT {r['slug']}: {str(r.get('error'))[:160]}")

    # GitHub annotations + a run summary, so the Actions page tells the truth
    # without anyone opening the log.
    import os as _os
    if _os.environ.get("GITHUB_ACTIONS"):
        for r in faults:
            print(f"::error title=post-failed::{r['slug']}: "
                  f"{str(r.get('error'))[:200]}")
        if held and not posted:
            print("::warning title=all-held::the review gate held every story "
                  "this run — nothing published, nothing broken")
        summary = _os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as fh:
                fh.write(f"### explainer: {len(posted)} posted, {len(held)} "
                         f"held, {len(faults)} faults\n\n")
                for r in posted:
                    fh.write(f"- posted **{r['slug']}** — {r['url']}\n")
                for r in held:
                    fh.write(f"- held `{r['slug']}` ({r.get('error')})\n")
                for r in faults:
                    fh.write(f"- **FAULT** `{r['slug']}` — "
                             f"{str(r.get('error'))[:160]}\n")

    return exit_code_for(_b)


if __name__ == "__main__":
    sys.exit(main())
