#!/usr/bin/env python3
"""Proof Mode ("third" channel) orchestrator: capture -> compose -> upload.

Fully isolated from the shared trending/explainer pipelines
(THIRD_BRAIN.md §13): reads packages from state/third_packages/YYYYMMDD/,
logs to state/third_posted_log.json, uploads with channel="third" so the
uploader reads YOUTUBE_TOKEN_JSON_THIRD, and honors YOUTUBE_EXPECTED_CHANNEL.

Each package's `capture` block is EXECUTED for real (capture_cli) and the
resulting proof ledger drives every number the composer puts on screen.
If the capture fails (non-zero exit), the package is killed, not
improvised — THIRD_BRAIN.md §7.

Usage:
    python scripts/run_third.py --dry-run            # render only
    python scripts/run_third.py                      # render + upload
    python scripts/run_third.py --date 20260707
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from third_capture import capture_cli  # noqa: E402
from third_capture import compose as composer  # noqa: E402
from third_capture import author  # noqa: E402  (title safety choke)
from shared import channel_registry  # noqa: E402

PACKAGE_DIR = REPO / "state" / "third_packages"
LOG_PATH = REPO / "state" / "third_posted_log.json"
OUTPUT_DIR = REPO / "output"

# Run-level banger cache: {clip_url: (banger 0-1, why)}. The brain scores a
# clip's shareability once per process; later slots reuse it instead of
# paying another brain call on a shortlist that overlaps heavily with the
# previous slot's (same board minus what we just posted).
_BANGER_CACHE: dict = {}

# ------------------------------------------------------------- judges
# Several brains judge every slot — the banger ranker, the transcript-aware
# content gate, the story director, the vision critic, the render_qa engine
# — and until now their reasoning existed ONLY in the CI log, which expires
# and takes ~1200 lines to read. Answering "why was this clip rejected?" a
# day later meant log archaeology. These verdicts are recorded per slot and
# persisted into state/third_qa_stats.json, where `scripts/judges.py`
# renders them. Kept deliberately small (reasons truncated) — state/ is for
# small JSON only (docs/STORAGE_AUDIT.md).
_JUDGES: dict = {}


# ------------------------------------------------- source health
# A source that fails every run is silent lost supply: it costs an API
# call and a log line each time and contributes nothing. rumble:AdinLive
# has failed on BOTH url shapes every run for days and nobody could see it
# without reading the log. Recording per-source outcomes turns "is this
# allowlist any good?" into data — dead handles become prunable, and a
# widened allowlist can be judged on what it actually returns.
_SOURCE_HEALTH: dict = {}


def _source_health(platform: str, ch: str, *, ok: bool,
                   clips: int = 0, err: str = "") -> None:
    try:
        k = f"{platform}:{ch}"
        e = _SOURCE_HEALTH.setdefault(k, {"ok": 0, "fail": 0, "clips": 0})
        e["ok" if ok else "fail"] += 1
        e["clips"] += int(clips)
        if err:
            e["err"] = err[:60]
    except Exception:  # noqa: BLE001
        pass


def _any_judgment() -> bool:
    """Did ANY content judge actually evaluate this slot's clip?

    Reads the verdicts recorded for the current slot. True when at least
    one of the three content judges produced a real opinion:
      - the banger ranker scored it (not the blind can't-score default)
      - the content gate returned a transcript-aware score
      - the vision critic looked at the frames
    Mechanical checks (preflight, render_qa) deliberately do NOT count:
    they prove the file isn't broken, never that the clip is worth posting.
    """
    j = _JUDGES
    # A RESCUED CLIP NEEDS A *PASSING* JUDGMENT, NOT MERELY A JUDGMENT.
    # The rescue exists precisely because the only opinion so far was
    # NEGATIVE — the ranker scored it under the posting floor. Counting
    # that negative score as "someone judged it" let a clip the ranker
    # rated 0.30 ("vague emote reaction") ship unopposed whenever no
    # second judge could be reached. That is the inverse of this gate's
    # purpose: treating a rejection as evidence to publish.
    if j.get("selection", {}).get("verdict") == "rescue":
        return (j.get("content", {}).get("verdict") == "pass"
                or j.get("vision", {}).get("verdict") == "pass")
    if not j.get("banger", {}).get("blind", True):
        return True
    if j.get("content", {}).get("verdict") in ("pass", "reject"):
        return True
    if j.get("vision", {}).get("verdict") in ("pass", "reject"):
        return True
    return False


def _backtest_keep(label: str, rev: int, mp4: Path, edl: dict,
                   review: dict, sources: list[dict]) -> None:
    """Keep a rendered story cut for the BACKTEST (scripts/story_backtest.py).

    No-op unless STORY_BACKTEST_DIR is set. Every cut the critic sees —
    the first render and each repair, passed or failed — is copied out with
    its plan and the verdict, so the operator can WATCH what the story arm
    makes instead of waiting a day per attempt to find out (2026-10-05:
    "to test it you need to be back testing and showing me what it's coming
    up with"). Never raises: observability must not fail a story."""
    import os as _os
    root = _os.environ.get("STORY_BACKTEST_DIR")
    if not root:
        return
    try:
        import re as _re
        import shutil as _sh
        d = Path(root)
        d.mkdir(parents=True, exist_ok=True)
        stem = (_re.sub(r"[^a-z0-9]+", "-", str(label).lower()).strip("-")
                [:60] + f"__r{rev}")
        if Path(mp4).exists():
            _sh.copy2(mp4, d / f"{stem}.mp4")
        rec = {"label": label, "revision": rev, "review": review,
               "edl": {k: edl.get(k) for k in
                       ("title", "premise", "central_question", "structure",
                        "hook_overlay", "beats", "narration")},
               "sources": [{"url": r.get("source_id"),
                            "channel": r.get("channel"),
                            "date": r.get("date"),
                            "summary": r.get("summary")}
                           for r in sources]}
        (d / f"{stem}.json").write_text(json.dumps(rec, indent=1,
                                                   default=str))
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[backtest] keep failed ({e})", flush=True)


def _payoff_outro(out_mp4: Path, led: dict, cluster: dict,
                  work: Path) -> dict | None:
    """The outro for an extended clip, built onto `out_mp4` IN PLACE
    (`_PAYOFF_BRIEF`). None, leaving the clip as it was, when the author
    names no outro or fewer than `outro.MIN_SHOTS` shots check out.
    Never raises."""
    try:
        from third_capture import outro
        from third_capture import story as story_mod
        words = led.get("final_words") or []
        if not words:
            return None
        hot = cluster["clips"][0]
        net = hot.get("internet") or {}
        meta = author.author_package(
            hot.get("channel") or cluster.get("who") or "",
            net.get("post_title") or hot.get("title") or "",
            " ".join(str(w.get("w", "")) for w in words),
            int(hot.get("views") or 0), words=words,
            clip_dur=float(led.get("duration_s") or 0),
            guidance=_PAYOFF_BRIEF)
        item = outro.parse(((meta or {}).get("edit") or {}).get("outro"))
        if not item:
            print("[payoff] the author names nothing bigger to show — an "
                  "extended clip", flush=True)
            return None
        item["team"], item["numbers"] = "", []
        item["avoid"] = [x for x in (hot.get("source_url"),
                                     net.get("permalink"),
                                     net.get("post_title")) if x]
        return outro.build(out_mp4, item, Path(work) / "payoff",
                           w=story_mod.CANVAS_W, h=story_mod.CANVAS_H,
                           title=net.get("post_title")
                           or hot.get("title") or "")
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[payoff] failed ({type(e).__name__}: {e})",
              flush=True)
        return None


def _story_verdict(label: str, outcome: str, why: str) -> None:
    """One cluster's fate at the story director's hands. Appends (a slot
    considers several clusters), so the record shows the whole deliberation
    — critically, WHETHER a story failed because no arc existed or because
    the analysis was starved. Those look identical in the posted log today
    and mean completely different things."""
    try:
        _JUDGES.setdefault("story_director", {}).setdefault(
            "clusters", []).append(
                {"cluster": str(label)[:60], "outcome": outcome,
                 # 300: a critic's three named problems do not fit in 140
                 "why": str(why)[:300]})
    except Exception:  # noqa: BLE001
        pass


def _judge(name: str, **fields) -> None:
    """Record what one judge thought about the CURRENT slot. Merges, so a
    judge that speaks twice (e.g. a retry) keeps its latest verdict. Never
    raises — an observability path must not be able to fail a render."""
    try:
        clean = {}
        for k, v in fields.items():
            if v is None or v == "":
                continue
            # Coerce to JSON-SAFE primitives here, at the door. Storing a
            # raw object survives this function but detonates later at the
            # json.dumps on attach — and that call sits outside the render's
            # try block, so a bad verdict value would kill the whole slot.
            # An observability path must not be able to do that.
            if isinstance(v, str):
                v = v[:160]
            elif isinstance(v, bool) or isinstance(v, int):
                pass
            elif isinstance(v, float):
                v = round(v, 3)
            elif isinstance(v, (list, tuple)):
                v = [str(x)[:160] for x in list(v)[:5]]
            else:
                v = str(v)[:160]
            clean[k] = v
        if clean:
            _JUDGES.setdefault(name, {}).update(clean)
    except Exception:  # noqa: BLE001
        pass


ANALYTICS_LATEST = REPO / "state" / "analytics_third" / "latest.json"
EVENTS_FILE = REPO / "state" / "third_events.json"


class _SkipSlot(Exception):
    """Raised to abandon a slot on purpose (e.g. nothing clears the quality
    floor) — caught as a clean skip, never an error or a blocklist entry."""


def _audit_dupes(log: dict) -> list:
    """Permanent tripwire on the channel's core law: scan the posted log for
    any source clip that's been posted under more than one slug and surface
    it LOUDLY every run. The upload guard + log-freshness sync prevent new
    dupes; this makes any that slip through (or already exist) impossible to
    miss instead of silently living on the channel. Returns the dup groups."""
    from collections import defaultdict
    by_key = defaultdict(list)
    for slug, v in log.get("posted", {}).items():
        if slug.startswith("rejected-") or v.get("qa_rejected"):
            continue
        k = _clip_key(v.get("source_url", ""))
        if k:
            by_key[k].append(slug)
    dups = [(k, s) for k, s in by_key.items() if len(s) > 1]
    if dups:
        print(f"::warning::[dedupe] {len(dups)} DUPLICATE clip(s) live in the "
              "posted log (same source, multiple posts):", flush=True)
        for k, slugs in dups:
            print(f"::warning::[dedupe]   {k} -> {', '.join(sorted(slugs))}",
                  flush=True)
    else:
        print("[dedupe] audit clean — no duplicate clips in the posted log",
              flush=True)
    return dups

# Cache the learned prior for the whole run (the snapshot doesn't change
# mid-run). None = not yet computed; {} = computed, nothing usable.
_PRIOR_CACHE: dict | None = None
_STORY_POOL: list | None = None   # run-wide wide-sweep discovery cache
_CLIP_MEMORY: dict | None = None  # what this channel has watched (lazy)
_SAGA_TURN = 0                     # which lead streamer the next saga reads
# The streamers whose history the saga arm reads, one per attempt: the
# names the most-viewed story shorts in the clipper study were about.
SAGA_LEADS = ("kaicenat", "ishowspeed", "jynxzi", "lacy",
              "rayasianboy", "marlon", "stableronaldo", "plaqueboymax",
              "jasontheween", "xqc", "adinross")
# streamer -> story candidates examined THIS RUN, across every slot (see
# the per-streamer cap in _story_attempt)
_STREAMER_EXAMINED: dict = {}


def _memory() -> dict:
    """The run's clip memory (third_capture/clip_memory.py), loaded once."""
    global _CLIP_MEMORY
    if _CLIP_MEMORY is None:
        from third_capture import clip_memory
        _CLIP_MEMORY = clip_memory.load()
    return _CLIP_MEMORY


def _remember_clip(source_url: str, **fields) -> None:
    """Keep what a clip turned out to contain. Every clip the run downloads
    and transcribes is evidence the story scout can read tomorrow instead
    of a stranger's title; it used to die with the runner. Never raises."""
    try:
        from third_capture import clip_memory
        clip_memory.note_clip(_memory(), source_url, **fields)
        clip_memory.save(_memory())
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[clip-memory] {e}", flush=True)


_MOMENT_HYPOTHESIS = (
    "ONE MOMENT of one broadcast: the clip viewers made, the stream just "
    "BEFORE it and the stream just AFTER it, each a source. Clippers cut "
    "moments short of their setup and their payoff. A story here is the "
    "clip's moment with what caused it and what came of it; refuse it if "
    "neither the before nor the after holds either.")


# The audience arm's brief to the director (2026-10-21 first run: it
# padded both cuts to 90-104s and one dropped the clip people watched).
_AUDIENCE_CUT = (
    " The CLIP is the one viewers already made popular: it is the core of "
    "the story and is kept whole, late in the cut. Add only the setup a "
    "stranger needs before it (one or two lines that state the situation) "
    "and at most a few seconds of reaction after it. The whole cut runs "
    "25-60 seconds, opens on a line that states the situation, and ends on "
    "the clip's payoff or the reaction to it.")


# The one-stream story's brief to the director (2026-10-22). The audience
# arm's cuts were the popular clip with a little before it, and the
# operator called them extended clips, not stories. A story here has
# three parts, all in this one stream.
_MOMENT_STORY_CUT = (
    " This is a STORY, not an extended clip: three parts, all from this one "
    "stream. SETUP, from the stream before: the line where someone says "
    "what they want, believe or are about to do. TURN: the clip viewers made "
    "popular, kept whole. FALLOUT, from the stream after: what came of it, "
    "a reaction that changes something (an apology, a rule, revenge, a "
    "decision, a second attempt), not more laughing at it. Every beat's "
    "link is so or but. Where the footage never says who someone is or "
    "why this matters, a context_overlay says it the first time it "
    "matters. 35-75 seconds, opening on the setup line.")
# what a one-stream story may keep after the popular clip: its fallout
MOMENT_STORY_TAIL_S = 30.0


# BALLER BRO'S STORY SHAPE, ON TWITCH (operator, 2026-10-28: "Bro how are
# stories still broken"). Every way of building a story out of a stream
# failed for the same reason: most streams hold no setup, turn and fallout.
# Baller Bro's stories work because the story is not in the clip: the clip
# plays whole, then a song over a montage of the bigger thing it is about
# (third_capture/outro.py). So the extended clip that passes its measured
# checks is asked the same question every sports clip is, by the same
# author doctrine: is this moment part of something bigger a viewer could
# SEE? Yes, and it ends on that montage and is a story. No, and it stays
# an extended clip.
_PAYOFF_BRIEF = (
    "This is a TWITCH moment cut as a STORY slot. The clip plays as it is; "
    "decide only whether it gets the outro. A Twitch story points at "
    "something bigger than the clip that happened somewhere else or over "
    "time: the feud, the person they are talking about, the earlier stream "
    "or event it comes from, the history between two streamers. The "
    "'looks' are searches for clips of THAT on YouTube the way a clip of "
    "it is titled ('xQc Ethan Klein h3 podcast', 'Kai Cenat Disney trip "
    "stream'). Leave team and numbers empty. When the moment is complete "
    "on screen, or nothing showable is named, outro null.")


# The saga arm's brief to the director: the turns are months apart, so a
# stranger needs WHEN on screen.
_SAGA_CUT = (
    " This is a SAGA across streams months or years apart, in date order. "
    "Every beat after the first opens with a context_overlay saying when "
    "or how long after (\"A year later\", \"March 2024\"); the FIRST "
    "beat has none (an overlay on every beat is refused as decoration), "
    "and the hook "
    "names the people and the change, like the most-viewed story shorts "
    "do (\"When Kai met Tota\", \"Ray's origin story\"). Each beat is the "
    "line of that clip that carries its turn, not the whole clip. 30-75 "
    "seconds in all.")


def _moment_segments(clip: dict, work: Path, wmodel: str, spec: dict,
                     lost: list) -> list[dict]:
    """The BEFORE and AFTER of a moment candidate, each analysed as a
    source of its own (storyline.find_moments). [] when the VOD is gone,
    sub-only, or the download fails — the moment then has one source and
    is refused as "<2 analyzable sources", never padded."""
    from third_capture import clip_edit, scene_analysis
    vid, off = clip.get("video_id"), clip.get("vod_offset")
    if not vid or off is None:
        return []
    off, dur = float(off), float(clip.get("duration") or 30.0)
    before = float(spec.get("story_moment_before_s", 120.0))
    after = float(spec.get("story_moment_after_s", 150.0))
    out = []
    for tag, a, b in (("before", off - before, off),
                      ("after", off + dur, off + dur + after)):
        a = max(0.0, a)
        if b - a < 10:
            continue
        seg = clip_edit.maybe_vod_segment(vid, a, b, work)
        if not seg:
            lost.append(f"vod_{tag}:unavailable")
            continue
        c = {"source_url": f"vodmine://{vid}/{int(a)}-{int(b)}",
             "title": f"{clip.get('title', '')} ({tag} the clip)",
             "channel": clip.get("channel", ""),
             "date": clip.get("date", ""), "game": clip.get("game", ""),
             "video_id": vid, "vod_offset": a}
        rep = scene_analysis.analyze_source(seg, c, work,
                                            whisper_model=wmodel)
        if not rep:
            lost.append(f"vod_{tag}:analysis")
            continue
        rep.update({"date": c["date"], "vod_offset": a, "video_id": vid,
                    "broadcast_t0": a, "path": str(seg), "used_vod": True})
        out.append(rep)
    return out


def _remember_refused(member_urls: list[str], premise: str, why: str,
                      rendered: bool = False, near: bool = False) -> None:
    try:
        from third_capture import clip_memory
        clip_memory.note_story_tried(_memory(), member_urls,
                                     premise=premise, why=why,
                                     rendered=rendered, near=near)
        clip_memory.save(_memory())
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[clip-memory] {e}", flush=True)


def self_heal_differs(led: dict) -> bool:
    """Would the simple (auto=False) render look different from this one?
    Only when this one was reframed by the shot plan: the simple render IS
    the blur fill, so a cut that already fell back to it would be rendered
    again identical (third_capture/clip_edit: `reframe` is "blur" exactly
    when the shot plan returned no reframe)."""
    return str(led.get("reframe") or "blur") != "blur"


def _cm_keep_min() -> int:
    from third_capture import clip_memory
    return clip_memory.KEEP_MIN


def _keep_edit(edl: dict, score: int) -> None:
    try:
        from third_capture import clip_memory
        clip_memory.keep_edit(_memory(), edl, score)
        clip_memory.save(_memory())
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[clip-memory] {e}", flush=True)


def _learned_prior() -> dict:
    """Per-streamer performance multiplier learned from THIS channel's own
    YouTube results (state/analytics_third/latest.json, written by
    fetch_analytics.py --channel third). Velocity + banger judge a clip
    before we post it; this is the only signal that knows what actually
    RETAINED once it was a Short on our channel.

    Metric per posted video: retention (average_view_percentage) when the
    token carries the analytics scope, else views-per-hour — each expressed
    as a ratio to the channel baseline so 'good' means 'beat our own median'.
    Per streamer we average those ratios, shrink hard toward 1.0 by sample
    size (a lucky single clip barely moves it), and clamp to a GENTLE
    [0.70, 1.40] band: the prior breaks ties and buries a consistent flop,
    but can never by itself override a big fresh banger, and never starves a
    streamer we have too little data on. Returns {} (neutral) when there's
    no snapshot yet — the channel just runs on velocity+banger until data
    accrues. Never raises."""
    global _PRIOR_CACHE
    if _PRIOR_CACHE is not None:
        return _PRIOR_CACHE
    _PRIOR_CACHE = {}
    try:
        if not ANALYTICS_LATEST.exists():
            return _PRIOR_CACHE
        AVP_CAP = 200.0   # a looped 5-view clip reports 1500% — cap it
        MIN_PUBLIC_AGE = 24.0     # judge on 24h+ maturity, not 6h noise
        MIN_STREAMER_VIDS = 3     # 1-2 clips is not evidence about a streamer
        snap = json.loads(ANALYTICS_LATEST.read_text())
        # ELIGIBILITY: public, aged >=24h, and — for the retention signal —
        # enough views that AVP means something (usable_for_retention, the
        # views>=50 gate set in fetch_analytics). Scheduled/private videos
        # never carry usable_for_retention or is_public, so they're excluded
        # automatically.
        vids = [v for v in snap.get("videos", [])
                if v.get("streamer")
                and v.get("is_public", True)
                and (v.get("age_hours") or 0) >= MIN_PUBLIC_AGE
                # story compilations are a different FORMAT (60-120s multi
                # clip): their retention says nothing about how this
                # streamer's single clips perform — keep the prior clean
                and v.get("actual_structure") != "story"]
        if not vids:
            return _PRIOR_CACHE
        # ONE SCALE FOR EVERY VIDEO — percentile ranks, not ratios.
        #
        # This used to judge a clip with >=50 views on RETENTION (its AVP
        # over the channel's mean — ratios around 0.6-1.4) and every other
        # clip on VIEWS-PER-HOUR over the channel median. That median was
        # 0.03: nearly every Short we post gets ~no traffic, so a flop at
        # 0.08 vph scored a 2.7x "win" against it while a genuine hit
        # scored ~1.3x on retention. Streamers whose clips ALL flopped were
        # judged only on the inflating scale. Measured 2026-09-22 on this
        # channel's own analytics:
        #
        #     kaicenat  max boost 1.40  median 5 views   (n=9)
        #     buddha    max boost 1.40  median 8 views   (n=9)
        #     jynxzi          1.25     median 41 views, top video 1,355,
        #                               #1 search term on the channel
        #
        # Percentiles are scale-free and cannot blow up near zero: each
        # video contributes 2 * (its percentile) — the median video is
        # exactly 1.0, the best ~2.0, the worst ~0.0. Retention is kept, as
        # the original design intended — but as a MULTIPLIER on reach
        # (x0.75..x1.25), never an average with it. It can only be ranked
        # among the videos that HAVE a usable number, which are the hits;
        # averaging it in pulled every hit with ordinary retention halfway
        # back to 1.0 while a flop, with no retention data, kept its full
        # score. Having retention data became a penalty — the same
        # two-populations error in a smaller form, caught by
        # tests/test_third_streamer_prior.py before it shipped.
        def _pct_fn(values):
            vals = sorted(values)
            n_ = len(vals)

            def pct(x):
                lo = sum(1 for y in vals if y < x)
                eq = sum(1 for y in vals if y == x)
                return (lo + 0.5 * eq) / n_ if n_ else 0.5
            return pct

        # REACH IS TOTAL VIEWS, not views per hour. A Short collects most of
        # its views in its first days, so per-hour punishes age: a 472-hour
        # clip with 322 views scored below a 61-hour clip with 61, and on
        # 2026-09-26 lacy (median 11 views) out-ranked jasontheween (median
        # 44) — the direction test caught it. Every clip here is already
        # past MIN_PUBLIC_AGE, so their totals are comparable, and a
        # streamer's median percentile is then monotone in their median
        # views.
        vph_pct = _pct_fn(float(v.get("views") or 0.0) for v in vids)
        ret_vids = [v for v in vids if v.get("usable_for_retention")
                    and v.get("average_view_percentage") is not None]
        ret_pct = _pct_fn(min(float(v["average_view_percentage"]), AVP_CAP)
                          for v in ret_vids) if len(ret_vids) >= 3 else None

        def _ret(v):
            """The retention multiplier (x0.75..x1.25), or None when this
            video has no usable retention number."""
            if (ret_pct is not None and v.get("usable_for_retention")
                    and v.get("average_view_percentage") is not None):
                return 0.75 + 0.5 * ret_pct(
                    min(float(v["average_view_percentage"]), AVP_CAP))
            return None

        from collections import defaultdict
        buckets: dict = defaultdict(list)
        for v in vids:
            buckets[str(v["streamer"]).lower()].append(v)

        K = 4.0  # shrinkage strength: n/(n+K) weight on observed deviation
        import statistics as _st
        rows = []   # ((reach, mid_r), n, shrunk) per streamer with enough clips
        for streamer, vs in buckets.items():
            n = len(vs)
            if n < MIN_STREAMER_VIDS:   # too few clips to trust a prior
                continue
            # The MEDIAN clip, not the mean. The docstring promises "a lucky
            # single clip barely moves it", and a mean does not keep that
            # promise: on 2026-09-25 plaqueboymax (median 12 views, one clip
            # at 71) out-ranked jasontheween (median 44) because a single
            # lucky clip lifted the average while jasontheween's two brand-
            # new zeros dragged his down. The direction test caught it.
            #
            # And the percentile OF the median clip, not the median of the
            # percentiles. With an even number of clips those disagree: on
            # 2026-10-27 adinross (1,087 / 87 / 4 / 2 views, median 45.5)
            # sat below erobb221 (median 15) because the mean of 87's and
            # 4's percentiles is not the percentile of 45.5. Retention then
            # scales it by the streamer's median multiplier, kept apart
            # from reach as above.
            rets = [r for r in (_ret(v) for v in vs) if r is not None]
            reach = 2.0 * vph_pct(_st.median(
                float(v.get("views") or 0.0) for v in vs))
            mid_r = reach
            if rets:
                mid_r *= _st.median(rets)
            rows.append([streamer, (reach, mid_r), n,
                         1.0 + (mid_r - 1.0) * (n / (n + K))])
        # SHRINKAGE MAY DAMPEN AN ORDER, NEVER INVERT IT. On 2026-10-07
        # cinna (3 clips, median 96 views) sat at 1.296 below xqc (14 clips,
        # median 31) at 1.302: cinna's stronger median was pulled further
        # toward 1.0 only because there were fewer clips of it. Fewer clips
        # means less certainty about HOW MUCH better, not evidence that it
        # is worse. So the shrunk values are made monotone in the median
        # clip (pool-adjacent-violators, weighted by clip count): streamers
        # whose shrunk order disagrees with their medians are pooled to one
        # shared value — "we cannot tell these apart yet" — and every other
        # value is left exactly as shrinkage set it.
        #
        # RETENTION MAY DAMPEN A REACH ORDER, NEVER INVERT IT either. On
        # 2026-11-18 rayasianboy (median 78.5 views, clips that loop past
        # 100% AVP) sat at 1.40 above pokimane (median 283) at 1.336: the
        # x1.25 retention multiplier outweighed a 3.6x gap in views. So the
        # order the pooling enforces is REACH alone (the median clip's
        # percentile, retention breaking ties); retention still moves a
        # value, but where it would flip two streamers' reach order they
        # are pooled instead.
        rows.sort(key=lambda r: r[1])
        blocks = []   # [sum(w*val), sum(w), members]
        for streamer, mid_r, n, eff in rows:
            blocks.append([eff * n, float(n), [streamer]])
            while (len(blocks) > 1 and blocks[-2][0] / blocks[-2][1]
                    > blocks[-1][0] / blocks[-1][1]):
                top = blocks.pop()
                blocks[-1][0] += top[0]
                blocks[-1][1] += top[1]
                blocks[-1][2] += top[2]
        prior = {}
        for total, weight, members in blocks:
            mult = max(0.70, min(1.40, total / weight))
            if abs(mult - 1.0) >= 0.02:  # skip no-op entries
                for streamer in members:
                    prior[streamer] = round(mult, 3)
        _PRIOR_CACHE = prior
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[prior] learned prior unavailable ({e})",
              flush=True)
        _PRIOR_CACHE = {}
    return _PRIOR_CACHE


_SEARCH_SNAP: dict | None = None


def _search_guidance(streamer: str, known: list[str] | None = None) -> str:
    """How viewers actually FIND this channel, told to the title author.

    `fetch_analytics.py` has written the channel's top YouTube search
    queries into `state/analytics_third/latest.json` for weeks, and nothing
    read them — on a channel whose views are ~89% YouTube search (2026-09-22:
    3,956 of 4,442). The queries are specific and usable: "jynxzi" (497),
    "jasontheween news" (87), "lang buddha" (14) — people search Buddha as
    "lang buddha", which a title saying only "Buddha" does not match.

    Returns a directive listing the real queries that mention THIS streamer
    (by handle or a known alias), plus the channel's top event/game phrases
    that name no other streamer — so the author is never invited to
    name-drop someone who is not in the clip. Empty unless search is a
    genuine share of traffic and there are queries to show: a feed-driven
    channel should not be told to write for search. Never raises."""
    global _SEARCH_SNAP
    try:
        if _SEARCH_SNAP is None:
            _SEARCH_SNAP = (json.loads(ANALYTICS_LATEST.read_text())
                            if ANALYTICS_LATEST.exists() else {})
        snap = _SEARCH_SNAP
        terms = [t for t in (snap.get("search_terms") or [])
                 if isinstance(t, dict) and t.get("term")]
        ts = snap.get("traffic_sources") or {}
        total = sum(float(v) for v in ts.values()
                    if isinstance(v, (int, float)))
        share = float(ts.get("YT_SEARCH") or 0) / total if total else 0.0
        if share < 0.40 or not terms:
            return ""

        def _n(x: str) -> str:
            return re.sub(r"[^a-z0-9]", "", str(x).lower())

        handle = _n(streamer)
        if len(handle) < 3:
            return ""
        try:
            from third_capture.storyline import ALIASES
        except Exception:  # noqa: BLE001
            ALIASES = {}
        # Short aliases ("ron", "pain", "case") collide with ordinary words
        # in a query; only aliases of 4+ letters, matched as whole words.
        aliases = {a for a, canon in ALIASES.items()
                   if _n(canon) == handle and len(a) >= 4}
        others = {_n(k) for k in (known or []) if _n(k) and _n(k) != handle}
        # ...and their aliases: "jason and sakura" names jasontheween as
        # "jason", and offering it on a jynxzi clip is an invitation to
        # name-drop someone who is not in it.
        other_aliases = {a for a, canon in ALIASES.items()
                         if len(a) >= 4 and _n(canon) != handle}

        def _mentions_me(term: str) -> bool:
            if handle in _n(term):
                return True
            words = set(re.findall(r"[a-z0-9]+", term.lower()))
            return bool(words & aliases)

        mine = [t for t in terms if _mentions_me(t["term"])][:5]
        def _names_someone_else(term: str) -> bool:
            if any(o and o in _n(term) for o in others):
                return True
            return bool(set(re.findall(r"[a-z0-9]+", term.lower()))
                        & other_aliases)

        general = [t for t in terms
                   if not _mentions_me(t["term"])
                   and not _names_someone_else(t["term"])][:5]
        if not mine and not general:
            return ""

        def _fmt(ts_):
            return ", ".join(f'"{t["term"]}" ({int(t.get("views") or 0)})'
                             for t in ts_)
        parts = [f"About {round(share * 100)}% of this channel's views come "
                 f"from YouTube SEARCH, so the title must contain the words "
                 f"people actually type."]
        if mine:
            parts.append(f"Real queries that brought viewers to {streamer} "
                         f"clips: {_fmt(mine)}. Spell the name the way they "
                         f"search it.")
        if general:
            parts.append(f"Other top queries on the channel: {_fmt(general)}.")
        parts.append("Use a query's exact wording in the title and the first "
                     "hashtags ONLY when this clip genuinely involves it. "
                     "Never add a name, event or game the transcript and "
                     "original title do not support — a search match on a "
                     "false title is a viewer who leaves.")
        return " ".join(parts)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[search] guidance unavailable ({e})", flush=True)
        return ""


_GUIDANCE_CACHE: str | None = None


def _opening_guidance() -> str:
    """A directive for the director brain, learned from our own retention
    CURVES: if recent Shorts systematically bleed viewers in the first ~2s
    (the swipe-away happens in the hook, never the payoff), tell the brain to
    open tighter. Empty when openings are healthy or there's no curve data
    yet — so the brain's normal 'include the setup' rule stands unchanged
    until the channel proves it's losing people early. Never raises."""
    global _GUIDANCE_CACHE
    if _GUIDANCE_CACHE is not None:
        return _GUIDANCE_CACHE
    _GUIDANCE_CACHE = ""
    try:
        if not ANALYTICS_LATEST.exists():
            return _GUIDANCE_CACHE
        snap = json.loads(ANALYTICS_LATEST.read_text())
        op = (snap.get("summary") or {}).get("opening") or {}
        med = op.get("median_early_retention")
        n = op.get("videos_with_curve", 0)
        # Need a real sample and a real problem. 0.80 = a fifth of the
        # audience already gone before the moment even lands.
        if med is None or n < 3 or med >= 0.80:
            return _GUIDANCE_CACHE
        lost = round((1.0 - med) * 100)
        _GUIDANCE_CACHE = (
            f"Our recent Shorts lost ~{lost}% of viewers in the first 2 "
            "seconds. Open TIGHTER: set edit.cut.start at the first genuinely "
            "engaging beat — trim slow lead-in, dead air, and throat-clearing "
            "BEFORE the setup. Keep only the minimum context needed to "
            "understand the moment, then get to it fast. Make the hook land "
            "in the first second. Do NOT open on a calm/quiet ramp.")
        print(f"[guidance] opening steer active (median early retention "
              f"{med:.2f} over {n} clips): tighten openings", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[guidance] unavailable ({e})", flush=True)
        _GUIDANCE_CACHE = ""
    return _GUIDANCE_CACHE


def _feedback_status() -> dict:
    """Report whether the feedback-loop brains are ALIVE or DARK, and why —
    so we never silently build on a data source that isn't flowing. Reads the
    same snapshot selection reads and calls the same prior/guidance helpers,
    so the banner reflects exactly what this run will actually use. Three
    features hang off retention data (streamer prior, opening steer) or the
    posted log (banger); this surfaces which are live. Returns a compact dict
    (also stored in the learning-loop stats) and prints a banner. Never
    raises."""
    st: dict = {"snapshot": False, "prior_streamers": 0,
                "opening_steer": False, "retention_scope": False,
                "videos": 0, "with_retention": 0, "with_curve": 0}
    try:
        if ANALYTICS_LATEST.exists():
            snap = json.loads(ANALYTICS_LATEST.read_text())
            st["snapshot"] = True
            vids = snap.get("videos", [])
            summ = snap.get("summary") or {}
            st["videos"] = len(vids)
            st["with_retention"] = sum(
                1 for v in vids
                if v.get("average_view_percentage") is not None)
            st["with_curve"] = (summ.get("opening") or {}).get(
                "videos_with_curve", 0)
            st["retention_scope"] = st["with_retention"] > 0
            st["fetched_at"] = snap.get("fetched_at")
        # These reflect what selection will actually apply this run.
        st["prior_streamers"] = len(_learned_prior())
        st["opening_steer"] = bool(_opening_guidance())
    except Exception as e:  # noqa: BLE001 — status never fails a run
        st["error"] = f"{type(e).__name__}: {e}"

    def _mark(on): return "ACTIVE" if on else "dark"
    print("[feedback] velocity=ACTIVE (always) | "
          f"banger=ACTIVE (brain) | "
          f"streamer-prior={_mark(st['prior_streamers'])}"
          f"({st['prior_streamers']} streamers) | "
          f"opening-steer={_mark(st['opening_steer'])}", flush=True)
    if not st["snapshot"]:
        print("[feedback] ::warning:: no analytics_third snapshot yet — the "
              "retention brains are DARK; selection runs on velocity+banger "
              "only. Confirm the 'Fetch third analytics' workflow step ran.",
              flush=True)
    elif not st["retention_scope"]:
        print("[feedback] ::warning:: snapshot present but 0 videos carry "
              "retention — the token likely lacks the yt-analytics.readonly "
              "scope (or no post has enough watch data yet). Streamer-prior "
              "runs on views/hour; opening-steer stays DARK until curves "
              "arrive. Re-auth via setup_youtube.py on the third account to "
              "unlock retention.", flush=True)
    else:
        print(f"[feedback] retention scope ACTIVE — {st['with_retention']}/"
              f"{st['videos']} videos with retention, {st['with_curve']} with "
              "an opening curve.", flush=True)
    return st


def _clip_key(url: str) -> str:
    """Canonical clip identity for dedupe. Twitch serves one clip as both
    `clips.twitch.tv/SLUG` and `twitch.tv/<ch>/clip/SLUG`; both reduce to
    SLUG here, so the same clip can never post twice regardless of the URL
    form it was discovered under. Falls back to the trimmed URL."""
    if not url:
        return ""
    path = url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    # A VOD-MINED moment is `vodmine://<video_id>/<offset>`. Taking the
    # last segment would key it on the OFFSET alone, so two moments at the
    # same second of two different VODs would collide — in the posted log,
    # where a collision means a duplicate upload. Key on the whole
    # identity instead.
    if path.startswith("vodmine://"):
        return path.lower()
    # The other side of a feud arrives from YouTube and Reddit, where the
    # last segment is not the identity: every YouTube video is "watch" and
    # every Reddit post its title slug, so two of them would be one clip.
    low = url.lower()
    m = (re.search(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/)"
                   r"|youtu\.be/)([\w-]{6,})", url)
         if "youtu" in low else
         re.search(r"reddit\.com/r/[^/]+/comments/(\w+)", url)
         if "reddit.com" in low else None)
    if m:
        return ("yt:" if "youtu" in low else "rd:") + m.group(1).lower()
    seg = path.rsplit("/", 1)[-1]
    return seg.lower() or path.lower()


def _load_log() -> dict:
    if LOG_PATH.exists():
        try:
            log = json.loads(LOG_PATH.read_text())
        except json.JSONDecodeError as e:
            # FAIL CLOSED. This used to `pass` and return {"posted": {}} —
            # so an unparseable ledger (a truncated write, a mis-resolved
            # merge, a hand-edit) meant the run proceeded with ZERO dedupe
            # state: _audit_dupes prints "clean", posted_keys is empty,
            # every slot re-posts an already-published clip, and then
            # _save_log writes the 4-entry dict OVER 168 real entries and
            # ci_commit_state pushes it. merge_posted_log only runs on a
            # push race, so on a clean push the ledger is gone for good.
            # A missing file is a first run; a corrupt file is an
            # emergency, and the two must never be confused.
            raise SystemExit(
                f"FATAL: {LOG_PATH} is not valid JSON ({e}). Refusing to "
                f"run with no dedupe state — that re-posts the whole "
                f"catalogue and then overwrites the ledger. Restore it "
                f"from git history before running again.")
        if not isinstance(log, dict) or not isinstance(
                log.get("posted"), dict):
            raise SystemExit(
                f"FATAL: {LOG_PATH} parsed but is not a posted log "
                f"(expected {{'posted': {{...}}}}). Refusing to run.")
        return log
    return {"posted": {}}


def _save_log(log: dict) -> None:
    from shared.fsutil import atomic_write_json
    atomic_write_json(LOG_PATH, log)


def _blocklist(log: dict, key: str, entry: dict) -> None:
    """Record a rejected clip AND PERSIST IT IMMEDIATELY.

    Four paths write `rejected-*` entries (preflight, the content gate,
    director incompleteness, QA) and none of them used to hit disk: the
    only _save_log call site was inside the successful-upload branch, so a
    run that shipped nothing discarded every rejection it had paid for.
    2026-07-31 ran four times; runs 2-4 each re-downloaded, re-transcribed
    and re-judged the exact clips run 1 had already turned down hours
    earlier — ~9 wasted whisper passes per run, and the direct reason the
    reject reasons repeat verbatim across those runs."""
    log["posted"][key] = entry
    try:
        _save_log(log)
    except Exception as e:  # noqa: BLE001
        print(f"[blocklist] could not persist {key}: {e}", flush=True)


# Wall-clock budget for the whole run, well inside third.yml's
# timeout-minutes: 120. See _deadline_passed().
_BUDGET_MIN = float(os.environ.get("THIRD_BUDGET_MIN", "85"))
_T_START = time.time()


def elapsed_min() -> float:
    return (time.time() - _T_START) / 60.0


def _deadline_passed() -> bool:
    return elapsed_min() >= _BUDGET_MIN


_SWEEP_CACHE: dict = {}
# Games the operator wants more of. A clip of one (its Twitch category, or
# its title naming it) gets `favor_boost`, and the category's week of top
# clips joins the pool from any streamer. Spec key `favor_games` overrides.
FAVOR_GAMES = ("Grand Theft Auto VI",)
_FAVOR_WORDS = re.compile(r"\bgta\s*(?:6|vi)\b|grand theft auto\s*(?:6|vi)\b",
                          re.I)


# A CLIP EVERYONE HAS SEEN IS A CLIP EVERYONE HAS POSTED (2026-11-24,
# operator: "This channel sucks. Why?"). Velocity is views per hour, so it
# kept picking the most watched clips on Twitch, and once GTA 6 launched
# (11-19) the median pick went from 3.3k source views to 20k. Our clips of
# those got a median of 1 view and 16 of 36 got none at all: dozens of
# clipper channels had the same footage up first, and the feed serves one
# copy. Measured on our own posts: under 10k source views, median 12-16;
# over 20k, median 3 with 40% at zero. So past `saturated_views` the score
# stops growing with views: among saturated clips the freshest wins, and a
# 5k clip climbing fast beats a 30k one everyone already uploaded.
def _unsaturated(c, spec) -> float:
    sat = float(spec.get("saturated_views", 10000))
    views = float(c.get("views") or 0)
    return 1.0 if views <= sat or sat <= 0 else sat / views


def _favored(c: dict, ids: set) -> bool:
    return bool(c.get("favored")
                or (c.get("game_id") and str(c["game_id"]) in ids)
                or _FAVOR_WORDS.search(str(c.get("title") or "")))
_PROVEN_POOL: list | None = None


def _proven_pool(clip_edit, spec: dict) -> list:
    """Moments the internet already PROVED, from any streamer — ONCE a run.

    Operator, 2026-11-05, after Baller Bro went from ~3 views a video to a
    446 median on the week's most upvoted sports posts while this channel
    sat at 9: "what are we not doing here?" The answer in the numbers:
    Baller Bro gets ~90% of its views from the Shorts FEED, this channel
    ~1% (404 of 30 days' views), because it posted each followed
    streamer's own top clip of the day — what a fan clipped, not what
    strangers loved. r/LivestreamFail's most upvoted clips are the
    strangers' pick (the same thing Baller Bro starts from), and Twitch's
    category charts are the most watched moments of the week from anyone.
    Cached: Reddit's RSS answers once and refuses the second read."""
    global _PROVEN_POOL
    if _PROVEN_POOL is not None:
        return list(_PROVEN_POOL)
    out: list = []
    try:
        from funnel import hot_clips
        hot: dict = {}
        for period in ("week", "month"):     # the story arm's reads too
            for h in hot_clips.livestreamfail(period):
                hot.setdefault(h["slug"], h)
        for c in clip_edit.helix_clips(list(hot)[:100]):
            h = hot.get(c.get("slug")) or {}
            c["internet"] = {"upvotes": h.get("upvotes", 0),
                             "post_title": h.get("post_title", ""),
                             "permalink": h.get("permalink", "")}
            c["proven_by"] = "r/LivestreamFail"
            out.append(c)
        n_lsf = len(out)
        have = {c["url"] for c in out}
        for c in clip_edit.top_by_category(
                spec.get("story_categories"),
                days=2, top=int(spec.get("proven_category_n", 20))):
            if c["url"] not in have:
                c["proven_by"] = "Twitch category chart"
                out.append(c)
                have.add(c["url"])
        # FAVORED GAMES (operator, 2026-11-18: "Favor GTA 6 clips"): the
        # week's top clips in each favored category, from ANY streamer
        n_fav = 0
        for name in spec.get("favor_games", FAVOR_GAMES):
            gid = clip_edit.game_id(name)
            if not gid:
                print(f"[proven] favored game {name!r}: no Twitch id",
                      flush=True)
                continue
            for c in clip_edit.top_by_category(
                    [gid], days=2,
                    top=int(spec.get("favor_category_n", 40))):
                if c["url"] not in have:
                    c["proven_by"] = "favored game"
                    c["favored"] = name
                    out.append(c)
                    have.add(c["url"])
                    n_fav += 1
        print(f"[proven] {n_fav} favored-game clip(s)", flush=True)
        print(f"[proven] {n_lsf} r/LivestreamFail clip(s) + "
              f"{len(out) - n_lsf - n_fav} category-chart clip(s)",
              flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[proven] pool failed ({type(e).__name__}: {e})",
              flush=True)
    _PROVEN_POOL = out
    return list(out)
# Clips judged decent-but-not-great this run: {clip_key: content_score}.
# NOT the blocklist — these are eligible again tomorrow, and eligible again
# on this run's final attempt. Banning a 0.55 clip forever is how one thin
# day turns into a thinner one.
_RUN_EXCLUDE: dict = {}

# How many candidates a slot may try before giving up. Module-level because
# the content gate's graded floor keys off the attempt number too.
MAX_SLOT_ATTEMPTS = 3


def _sweep(clip_edit, sources: dict, window: str, top: int) -> list:
    """Discover across every allowlisted handle for one window — ONCE.

    This was inline in process(), so it re-ran from scratch on every slot
    and every retry: 67 handles x 2 windows x (4 slots x 3 attempts) is
    ~1,600 discovery calls per run, and third_qa_stats.json recorded the
    proof — every source's health entry read "ok": 18, i.e. eighteen hits
    per handle in one run. At ~1s each (helix) that is 20 minutes; on the
    yt-dlp path it is closer to an hour, and the job ceiling is 120
    minutes with a run already killed on that wall. The top-clip board for
    a channel does not change inside one 90-minute job, and every filter
    that makes a retry pick a DIFFERENT clip (posted_keys, the blocklist,
    the variety caps) runs downstream of this — so caching the pool costs
    nothing in selection freshness.

    Fanned out too: the calls are independent and each one's failure is
    already caught per-handle, so a serial loop over 67 handles was pure
    latency. The story arm already cached its own sweep (_STORY_POOL);
    the clip arm was the one paying full price."""
    key = (window, top, tuple(sorted(
        (p, tuple(c)) for p, c in sources.items())))
    if key in _SWEEP_CACHE:
        pool = _SWEEP_CACHE[key]
        print(f"[discover] window {window}: {len(pool)} clip(s) from cache "
              f"(swept once this run)", flush=True)
        return list(pool)

    from concurrent.futures import ThreadPoolExecutor
    jobs = [(p, ch) for p, chans in sources.items() for ch in chans]

    def _one(job):
        platform, ch = job
        try:
            got = clip_edit.discover(platform, ch, top=top, range_=window)
            _source_health(platform, ch, ok=True, clips=len(got))
            return got
        except Exception as e:  # noqa: BLE001
            # keep yt-dlp's own message: the exception TYPE alone made
            # rumble undiagnosable for days (see clip_edit's rumble
            # handler). It was computed, printed to the CI log — which
            # expires — and then NOT passed to _source_health, so the
            # durable record stored the bare class name, which is exactly
            # the thing that was undiagnosable.
            d = (getattr(e, "output", "") or "").strip()
            d = d.splitlines()[-1][:160] if d else ""
            _source_health(platform, ch, ok=False,
                           err=f"{type(e).__name__}: {d}" if d
                           else f"{type(e).__name__}")
            # collected, not printed: concurrent prints interleave
            # mid-line and the result is unreadable exactly when it
            # matters most
            errs.append(f"::warning::discover {platform}:{ch} failed "
                        f"({type(e).__name__}) {d} — skipped")
            return []

    errs: list[str] = []
    pool: list = []
    with ThreadPoolExecutor(max_workers=10) as ex:
        for got in ex.map(_one, jobs):
            pool += got
    for line in errs:
        print(line, flush=True)
    _SWEEP_CACHE[key] = list(pool)
    print(f"[discover] window {window}: {len(pool)} clip(s) across "
          f"{len(jobs)} handle(s)", flush=True)
    return pool


def _clamp_publish_at(publish_at, lead_min: int = 15):
    """Never hand YouTube a publishAt that has already passed.

    Returns the original string when it is still comfortably in the
    future, otherwise now+lead_min. None passes through (no schedule)."""
    if not publish_at:
        return publish_at
    try:
        dt = datetime.fromisoformat(str(publish_at).replace("Z", "+00:00"))
    except ValueError:
        return publish_at
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    floor = datetime.now(timezone.utc) + timedelta(minutes=lead_min)
    if dt >= floor:
        return publish_at
    fixed = floor.strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"::warning::[schedule] publish_at {publish_at} is in the past by "
          f"the time this slot reached upload — clamped to {fixed}. The run "
          f"took longer than the 30-minute scheduling lead.", flush=True)
    return fixed


def _checkpoint_log(why: str) -> None:
    """Push the posted log to main MID-RUN, from CI only.

    The workflow commits state in its final step. A run killed at the
    120-minute wall (or by a hard runner death, as on 2026-07-25) never
    reaches it — so videos already live on YouTube have no entry anywhere
    in git, the next run's dedupe sync pulls a log that does not contain
    them, and it re-posts them. ci_commit_state.sh union-merges on a push
    race, so a checkpoint can only ever ADD entries, never lose one."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    import subprocess
    try:
        subprocess.run(
            ["bash", str(REPO / "scripts" / "ci_commit_state.sh"),
             f"third: checkpoint posted log ({why}) [skip ci]",
             # ALL the state this run mutates, not just the log. On a push
             # race ci_commit_state hard-resets to origin and restores only
             # the paths it was GIVEN — anything else this run had already
             # written would be silently reverted mid-flight.
             "state/third_posted_log.json", "state/third_events.json",
             "state/third_clip_memory.json"],
            cwd=str(REPO), timeout=120, check=False)
    except Exception as e:  # noqa: BLE001
        print(f"[checkpoint] {why}: {e}", flush=True)


def run_capture(pkg: dict, work: Path) -> Path:
    """Execute the package's real task and write the proof ledger."""
    spec = pkg["capture"]
    if spec["kind"] != "cli":
        raise RuntimeError(f"unsupported capture kind {spec['kind']!r}")
    if spec.get("fixture"):
        importlib.import_module(spec["fixture"]).main()
    inp = REPO / spec["input"]
    out = REPO / spec["output"]
    # Run from the fixture dir with basenames so the typed command and the
    # replayed output show the same short filenames (cosmetic only —
    # THIRD_BRAIN.md §7 allows path shortening, never command changes).
    argv = [a.format(input=inp.name, output=out.name)
            for a in spec["argv_template"]]
    cap = capture_cli.capture(argv, cwd=inp.parent,
                              shell_line=spec["shell_line"])
    if cap.exit_code != 0:
        raise RuntimeError(
            f"capture failed (exit {cap.exit_code}) — killing package, "
            "never improvising claims")
    capture_cli.record_file(cap, "input", inp)
    capture_cli.record_file(cap, "output", out)
    return capture_cli.save_ledger(cap, work / f"{pkg['slug']}.ledger.json")


def _fmt_from_ledger(led: dict) -> dict:
    if led.get("kind") in ("twitch_clip", "story"):
        # the authored title beats the raw clip title ("v", "W"...)
        return {"clip_title": led.get("authored_title") or led["clip_title"],
                "streamer": led["streamer"]}
    if led.get("kind") == "sim":
        return {"peak": f"{led['peak_multiplier']:.1f}"}
    n_in = led["files"]["input"]["rows"]
    n_out = led["files"]["output"]["rows"]
    return {"n_in": f"{n_in:,}", "n_out": f"{n_out:,}",
            "removed": f"{n_in - n_out:,}", "wall": f"{led['wall_time_s']:.2f}"}


def _hashtags(pkg: dict, led: dict) -> list[str]:
    """Description hashtags: the brain's relevant tags first, PADDED to a
    hard minimum of 5 (operator requirement) from an evergreen, streamer-
    aware fallback pool, capped at 7. Deduped, lowercase, alnum-only."""
    def _n(t: str) -> str:
        return re.sub(r"[^a-z0-9]", "", str(t).lower())

    tags = list(led.get("authored_tags") or []) or \
        list(pkg.get("hashtags") or [])
    seen, out = set(), []
    for t in tags:
        n = _n(t)
        if n and 2 <= len(n) <= 30 and n not in seen:
            seen.add(n)
            out.append(n)
    # pad to the 5-tag floor from an evergreen pool (streamer name variants
    # first for clip posts, then broad tags) so a thin/failed author never
    # drops us below the minimum.
    s = _n(led.get("streamer") or "")
    # "unknown"/"story" are internal taxonomy labels, not real hashtags --
    # never let an unclassified clip publish the literal tag "unknown".
    series_tag = _n(led.get("series") or "")
    if series_tag in ("unknown", "story", "extended"):
        series_tag = ""
    pool = ([s, f"{s}clips", f"{s}clip"] if s else []) + [
        series_tag, "streamerclips", "twitchclips",
        "clips", "gaming", "livestream", "shorts", "twitch"]
    for t in pool:
        if len(out) >= 5:
            break
        if t and 2 <= len(t) <= 30 and t not in seen:
            seen.add(t)
            out.append(t)
    return out[:7]


def _yt_tags(pkg: dict, led: dict) -> list[str]:
    """The tags FIELD (not hashtags): sparse, mostly name variants —
    YouTube says tags play a minimal role beyond misspellings."""
    if led.get("kind") == "story":
        s = led.get("streamer", "")
        return [*led.get("who", []), f"{s} clips", "streamer clips",
                *(["full clip", "extended clip"]
                  if led.get("series") == "extended"
                  else ["full story", "streamer drama"])][:10]
    if led.get("kind") != "twitch_clip":
        return list(pkg.get("hashtags") or [])[:10]
    s = led["streamer"]
    return [s, f"{s} clips", f"{s} stream", "streamer clips",
            *(led.get("authored_tags") or [])][:10]


def _crosspost(mp4: Path, title: str, description: str,
               tags: list[str], publish_at=None) -> dict:
    """Cross-post the SAME rendered clip to the feed-first platforms where a
    small channel can actually break out. Our own scrape of this exact niche
    shows sub-10k-follower accounts hitting MILLIONS on the TikTok FYP, while
    YouTube's Shorts feed structurally starves a cold channel (79% of our
    views are search, <10% is the feed). YouTube stays the primary upload;
    this is pure additive reach. Shared with every channel:
    shared/crosspost.py."""
    from shared.crosspost import crosspost
    return crosspost("third", mp4, title, description, tags,
                     publish_at=publish_at)


def _public_source(url: str) -> str:
    """A source URL a VIEWER CAN OPEN.

    VOD mining invents `vodmine://<video_id>/<offset>` so the pipeline can
    key and dedupe a moment no clipper cut. That scheme is internal — it
    was reaching the public YouTube description as
    `Source: vodmine://2412345678/4180` on a channel whose entire
    legitimacy rests on attribution. Render it as the real Twitch VOD
    deep-link with the timestamp, which is exactly where the moment is."""
    from funnel import vod_miner
    if not vod_miner.is_mined(url):
        return str(url or "")
    try:
        vid, off = str(url).split("://", 1)[1].rsplit("/", 1)
        s = int(float(off))
        h, m, sec = s // 3600, (s % 3600) // 60, s % 60
        return (f"https://www.twitch.tv/videos/{vid}"
                f"?t={h:02d}h{m:02d}m{sec:02d}s")
    except (ValueError, IndexError):
        return ""


def _other_side_clips(story: dict, members: list[dict],
                      spec: dict) -> list[dict]:
    """Clips of the people a scouted story names as its missing side, as
    story members (corpus shape), at most `story_other_side_n` in all."""
    from funnel import hot_clips
    from third_capture import storyline
    lead = next((c.get("channel") for c in members if c.get("channel")), "")
    versus = storyline.SEARCH_NAMES.get(str(lead).lower(), lead)
    have = {storyline.clip_key(c.get("source_url", "")) for c in members}
    room = max(0, min(int(spec.get("story_other_side_n", 3)),
                      6 - len(members)))
    out = []
    for person in story["other_side"]:
        try:
            found = hot_clips.other_side(person, versus)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::[other side] {person}: {e}", flush=True)
            found = []
        for v in found:
            if len(out) >= room:
                break
            ck = storyline.clip_key(v["url"])
            if ck in have:
                continue
            have.add(ck)
            out.append({"source_url": v["url"], "title": v["title"],
                        "channel": v.get("channel", ""),
                        "platform": v["platform"],
                        "date": (datetime.fromtimestamp(
                            v["created"], timezone.utc).strftime("%Y-%m-%d")
                            if v.get("created") else ""),
                        "posted": False,
                        **({"internet": v["internet"]}
                           if v.get("internet") else {})})
        print(f"[other side] {person} vs {versus}: {len(found)} found, "
              f"{len(out)} added", flush=True)
    return out


def _description(pkg: dict, led: dict) -> str:
    """The description, then the credit the music's licence asks for
    (funnel/songs.py: NCS instrumentals, credited in the description)."""
    music = [m["credit"] for m in (led or {}).get("music") or []
             if isinstance(m, dict) and m.get("credit")]
    return "\n\n".join([_description_text(pkg, led)] + music)


def _description_text(pkg: dict, led: dict) -> str:
    tags = " ".join(f"#{t}" for t in _hashtags(pkg, led))
    note = pkg.get("description_note", "")
    if led.get("kind") == "story":
        # multi-clip compilation: CTA up top (the feed promotes on
        # comments), one human line, then credit EVERY member source (each
        # beat is someone's clip — full attribution, always)
        lead = led.get("authored_caption") \
            or led.get("authored_title") or led.get("clip_title", "")
        cta = led.get("authored_cta", "")
        head = f"{cta}\n\n{lead}" if cta else lead
        srcs = "\n".join(
            f"Source: {u}" for u in
            (_public_source(b.get("source_url", ""))
             for b in led.get("beats", [])) if u)
        credit = ("Every moment belongs to the streamers — full credit.\n"
                  + srcs)
        return f"{head}\n\n{credit}\n\n{tags}"
    if led.get("kind") == "twitch_clip":
        # the public caption: one human sentence, credit, tags — never
        # internal pipeline jargon
        lead = led.get("authored_caption") \
            or led.get("authored_title") or led["clip_title"]
        # Comment-bait CTA leads the description (feed-engagement lever): the
        # Shorts feed promotes on comments, and our analytics show ~0 per
        # video. A take-provoking question up top is the cheapest way to
        # earn that signal. Falls away cleanly when the author omits it.
        cta = led.get("authored_cta", "")
        head = f"{cta}\n\n{lead}" if cta else lead
        src = _public_source(led.get("source_url", ""))
        credit = f"Clip from {led['credit']} — full credit to the streamer."
        if src:
            credit += f"\nSource: {src}"
        # "Clipped by vod-mined" is not a person to credit — this moment
        # was pulled straight from the streamer's own VOD, so the streamer
        # credit above is the whole of it.
        from funnel import vod_miner
        if led.get("clipper") and not vod_miner.is_mined(
                led.get("source_url", "")):
            credit += f"\nClipped by {led['clipper']}."
        if note:
            credit += f"\n{note}"
        return f"{head}\n\n{credit}\n\n{tags}"
    if led.get("kind") == "sim":
        detail = (f"Simulation: {led['theme']}, one continuous speed ramp "
                  f"to x{led['peak_multiplier']} — the on-screen speed "
                  "counter is the sim's actual clock multiplier.")
    else:
        detail = (f"Measured: {led['wall_time_s']:.2f}s wall time, "
                  f"{led['files']['input']['rows']} rows in, "
                  f"{led['files']['output']['rows']} rows out.")
    return f"{pkg['proof_plan']}\n\n{note}\n\n{detail}\n\n{tags}"


def _story_guidance() -> str:
    """Channel evidence for the story director (spec §22/Phase Three) —
    which structures/lengths actually retain ON OUR CHANNEL. Empty until
    the story arm has >=25 mature posts: creative decisions are never
    optimized before coherence is proven (§23). Never raises."""
    try:
        if not ANALYTICS_LATEST.exists():
            return ""
        snap = json.loads(ANALYTICS_LATEST.read_text())
        ss = (snap.get("summary") or {}).get("story_structures") or {}
        if not ss.get("enough_data"):
            return ""
        parts = []
        for st, x in sorted((ss.get("structures") or {}).items(),
                            key=lambda kv: -(kv[1].get("median_vph") or 0)):
            parts.append(
                f"{st}: n={x['n_mature']}, median_vph={x['median_vph']}"
                + (f", avg_retention={x['avg_retention']}%"
                   if x.get("avg_retention") is not None else ""))
        return ("structure performance on this channel (mature posts): "
                + "; ".join(parts)) if parts else ""
    except Exception:  # noqa: BLE001
        return ""


def _load_events() -> dict:
    """Event records (STORY_DIRECTOR_PLAYBOOK §5): a developing story
    survives between runs so new developments extend it instead of being
    rediscovered from scratch. Small JSON in state/, committed with the
    posted log."""
    try:
        if EVENTS_FILE.exists():
            return json.loads(EVENTS_FILE.read_text())
    except Exception:  # noqa: BLE001
        pass
    return {"events": {}}


_EVENT_STOP = set(
    "the a an and or but to of in on at is was are get gets got this that "
    "his her him them they he she it for with his was were be been being "
    "after before then now his her "
    # generic streamer/reaction vocabulary (reviewer #11): these are the
    # words that FALSELY merge unrelated same-people clips — every streamer
    # clip is a 'reaction' on 'stream' from a 'video'. Stored as STEMS
    # because tokens are stemmed before this lookup (react == reacts ==
    # reaction == reacting).
    "react stream clip live video watch chat guy today moment thing "
    "play game talk show tell said say make made take back time going "
    "know think want look come went".split())

# suffix stems, longest first, so react/reacts/reaction/reacting collapse to
# one token — this cuts the "same event, different wording" false SEPARATION
# the lexical approach suffers (reviewer #11). Conservative: never stems a
# token below 4 chars, so short words are left intact.
_STEM_SUF = ("ations", "ation", "ings", "ing", "ers", "ion", "ed", "es",
             "er", "s")


def _stem(w: str) -> str:
    for suf in _STEM_SUF:
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[:-len(suf)]
    return w


def _event_fingerprint(who: list[str], reports: list[dict]) -> tuple:
    """Semantic event identity (reviewer #2): people are ONE feature, not
    the whole key. Distinct incidents between the same pair in the same
    month (an argument on the 3rd, a gift on the 15th) must NOT collapse
    into one record. Fingerprint = sorted people + the salient ACTION
    tokens shared across the cluster's scene summaries + an ISO-week bucket,
    so a different incident (different actions and/or a different week) gets
    its own event id."""
    toks: dict[str, int] = {}
    for r in reports:
        text = (str(r.get("summary", "")) + " "
                + str(r.get("title", ""))).lower()
        for t in re.findall(r"[a-z]{4,}", text):
            t = _stem(t)
            if t not in _EVENT_STOP:
                toks[t] = toks.get(t, 0) + 1
    salient = sorted(sorted(toks), key=lambda t: -toks[t])[:4]
    # ISO week groups a developing incident's clips while separating a
    # fresh incident weeks later
    dates = sorted(str(r.get("date", "")) for r in reports if r.get("date"))
    wk = ""
    if dates and dates[-1][:10].count("-") == 2:
        try:
            y, m, d = (int(x) for x in dates[-1][:10].split("-"))
            wk = f"{y}w{datetime(y, m, d).isocalendar().week:02d}"
        except Exception:  # noqa: BLE001
            wk = dates[-1][:7]
    return (tuple(sorted(w.lower() for w in who)), tuple(sorted(salient)), wk)


def _upsert_event(events: dict, who: list[str], reports: list[dict],
                  urls: list[str]) -> dict:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    people, actions, wk = _event_fingerprint(who, reports)
    eid = ("-".join(people) + "-" + "-".join(actions[:2]) + "-" + wk).strip("-")
    eid = re.sub(r"[^a-z0-9-]", "", eid.lower()) or "event"
    ev = events["events"].setdefault(eid, {
        "event_id": eid, "people": sorted(who), "actions": list(actions),
        "event_type": "storyline", "first_seen": today,
        "known_claims": [], "candidate_sources": [],
        "published_versions": []})
    ev["last_updated"] = today
    seen = set(ev["candidate_sources"])
    ev["candidate_sources"] = (ev["candidate_sources"]
                               + [u for u in urls if u not in seen])[-40:]
    return ev


def _report_tokens(rep: dict) -> set:
    """The salient ACTION vocabulary of ONE source, from its own scene
    summary+title (stop-words removed, top 6). Per-source — unlike a whole-
    pile fingerprint it does NOT drift as other sources are added, which is
    what made the pile fingerprint unstable (reviewer #8)."""
    toks: dict[str, int] = {}
    text = (str(rep.get("summary", "")) + " "
            + str(rep.get("title", ""))).lower()
    for t in re.findall(r"[a-z]{4,}", text):
        t = _stem(t)                     # react == reacts == reaction
        if t not in _EVENT_STOP:
            toks[t] = toks.get(t, 0) + 1
    return set(sorted(sorted(toks), key=lambda t: -toks[t])[:6])


def _report_week(rep: dict):
    """A monotone ISO-week ordinal (year*53 + week) for one source, or None.
    Monotone so an incident straddling a Sun/Mon boundary is one week apart,
    not a wraparound of ~51."""
    d = str(rep.get("date", ""))[:10]
    if d.count("-") != 2:
        return None
    try:
        y, m, dd = (int(x) for x in d.split("-"))
        iso = datetime(y, m, dd).isocalendar()
        return iso[0] * 53 + iso[1]
    except Exception:  # noqa: BLE001
        return None


def _semantic_subclusters(reports: list[dict]) -> list[list[dict]]:
    """Split a PEOPLE cluster into ACTUAL events (reviewer #8).

    storyline.find_clusters() groups clips by shared people, so an argument
    on the 3rd and a reconciliation on the 15th between the same streamers
    land in ONE pile. Naming that pile with a fingerprint does not split it.
    Now that every source has a scene report, we can: single-linkage group
    sources that share >=2 salient action tokens AND fall within the same
    ISO week (+-1 week, so a boundary-crossing incident stays whole). Each
    component is one semantic event → one event record → one director call.

    Deliberately split-happy: sources with no shared action vocabulary form
    separate components (dropped if <2), because compiling two unrelated
    same-people clips into a fake 'story' is the worse error (spec §21)."""
    n = len(reports)
    if n <= 1:
        return [list(reports)] if reports else []
    toks = [_report_tokens(r) for r in reports]
    weeks = [_report_week(r) for r in reports]
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(n):
        for j in range(i + 1, n):
            wi, wj = weeks[i], weeks[j]
            week_ok = wi is None or wj is None or abs(wi - wj) <= 1
            shared = len(toks[i] & toks[j])
            if week_ok and shared >= 2:
                parent[find(j)] = find(i)

    groups: dict[int, list[dict]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(reports[i])
    # largest event first, ties broken by earliest date (deterministic)
    return sorted(groups.values(),
                  key=lambda g: (-len(g),
                                 min(str(r.get("date", "")) for r in g)))


PROVEN_STORIES = REPO / "state" / "third_proven_stories.json"


def _proven_clusters() -> list[dict]:
    """Stories a backtest PASSED, as candidates that go first.

    A backtest uploads nothing (scripts/story_backtest.py), so search
    31's 88 (Pikaboo and Payo, 2026-10-13) had no way onto the channel;
    `backtest-preview.yml` now records each passing story's plan and
    sources in `PROVEN_STORIES`. Each comes back here as a scouted
    candidate carrying its plan: the sources are downloaded and analysed
    again, the plan is put back through `revalidate`, rendered and judged
    by the same critic at the same `story_min_score`. Shipped or refused
    stories drop out through the same story_key and clip-memory checks as
    every other candidate. Not in a backtest: there they would only
    re-render what already passed."""
    if os.environ.get("STORY_BACKTEST_DIR"):
        return []
    try:
        data = json.loads(PROVEN_STORIES.read_text())
    except (OSError, ValueError):
        return []
    out = []
    for st in data.get("stories") or []:
        edl = st.get("edl") or {}
        meta = {str(x.get("url")): x for x in st.get("sources") or []}
        urls = st.get("source_urls") or []
        if len(urls) < 2 or not edl.get("beats"):
            continue
        clips = [{"source_url": u,
                  "channel": (meta.get(u) or {}).get("channel") or "",
                  "date": (meta.get(u) or {}).get("date") or "",
                  "title": (meta.get(u) or {}).get("summary") or ""}
                 for u in urls]
        clips.sort(key=lambda c: str(c.get("date", "")))
        out.append({
            "who": sorted({c["channel"].lower() for c in clips
                           if c["channel"]}) or ["proven"],
            "clips": clips, "score": 2e12, "kind": "scouted",
            "premise": edl.get("premise") or edl.get("title") or "",
            "why_connected": "a story a backtest passed at "
                             f"{st.get('score')}",
            "shape": "proven",
            "proven_edl": edl, "proven_score": st.get("score")})
    if out:
        print(f"[story] {len(out)} story(ies) a backtest passed go first",
              flush=True)
    return out


def _story_attempt(pkg: dict, log: dict, work: Path, out_mp4: Path,
                   slug: str) -> dict | None:
    """STORY DIRECTOR pipeline (STORY_DIRECTOR_PLAYBOOK §4):

    discovery/cluster -> event record -> multimodal scene analysis (full
    transcripts + frames, with VOD context expansion for incomplete
    sources) -> eligibility + structure + story EDL (the director owns the
    timeline) -> dedicated rough-cut render (no cards, overlays on
    footage) -> narrative review -> ONE revision -> mechanical QA.

    Returns a ledger dict, or None on ANY miss so the slot falls back to a
    normal clip. A good standalone clip beats a fake narrative (§21).
    Never raises."""
    try:
        from third_capture import clip_edit, clip_qa, storyline
        from third_capture import scene_analysis, story_director
        from third_capture import story as story_mod
        from shared.fsutil import atomic_write_json
        spec = pkg["capture"]
        # THE AUDIENCE PICKS, THE BRAIN CUTS (2026-10-21). Both critic
        # rubrics ran slightly AGAINST real views over 26 clips with known
        # counts (third_capture/structure_check.py), so this arm takes only
        # the moments the audience already proved, cuts each, and holds the
        # cut to measured checks instead of a critic's score. Backtest only
        # for now (scripts/story_backtest.py --audience).
        _audience = spec.get("story_pick") == "audience"
        # THE SAGA ARM (2026-10-21, "those weren't stories"): one
        # streamer's history across years, the scout told to find an
        # origin, a history, a betrayal, a rise or a fall in it, each turn
        # a different stream (story_director._SAGA_SCOUT). Judged like any
        # story, at story_min_score.
        _saga = spec.get("story_pick") == "saga"
        # ONE STREAM, TOLD AS A STORY (operator, 2026-10-22, of the saga
        # cuts: "that clip made no fucking sense"; of the audience arm's
        # extended clips: fine, "but those weren't stories"). The moment
        # viewers already made popular is the turn; the stream before it
        # holds the setup and the stream after it the fallout. It is held
        # to the measured checks first, then judged as a story at
        # story_min_score.
        _mstory = spec.get("story_pick") == "moment_story"
        # A RUN OF CLIPS THAT MAKE SENSE (operator, 2026-10-28: "we ain't
        # Dan Harmon ... interesting clips that make sense to put in the
        # order we put them in"). The ordinary candidates, every director,
        # scout and critic call held to the looser bar
        # (story_director._LOOSE_RULE); same 80, same checks that a
        # stranger can follow it.
        story_director.loose(spec.get("story_pick") == "compilation")
        # STORY TIME CAP. Every slot is a story slot now (operator,
        # 2026-10-07: "this channel needs to be stories and edits not just
        # raw clips"), and a story search costs 10-20 minutes. Past
        # `story_budget_min` into the run the remaining slots go straight
        # to the clip arm, so six story searches can never spend the 85
        # minutes the day's clips need. Same once the brain has hit its
        # usage limit: every director call after that is a guaranteed miss.
        _story_cap = float(spec.get("story_budget_min", _BUDGET_MIN))
        if elapsed_min() >= _story_cap:
            print(f"[story] {elapsed_min():.0f} min in, past the "
                  f"{_story_cap:.0f}-minute story budget — clip arm",
                  flush=True)
            _story_verdict(slug, "story_budget", "run past story_budget_min")
            return None
        if author.brain_limited().get("at"):
            print("[story] brain usage limit reached — clip arm",
                  flush=True)
            _story_verdict(slug, "brain_limited", "usage limit this run")
            return None
        sources_cfg = spec.get("sources") or \
            {"twitch": spec.get("channels", [])}
        known = [ch for chans in sources_cfg.values() for ch in chans]
        corpus = storyline.corpus_from_log(
            log, days=int(spec.get("story_lookback_days", 30)))
        global _STORY_POOL
        if _STORY_POOL is None:
            pool: list[dict] = []
            # The 7d window is where VOD arcs live, and an arc needs several
            # clips from ONE broadcast — the top 6 of a week rarely hold two
            # from the same stream. Helix pages up to 100, so asking for 20
            # costs the same number of calls as asking for 6.
            # 90d (operator, 2026-10-07: "make it able to pull from further
            # back"): a saga's first chapter is often weeks old, and the
            # scout can only connect what the catalogue holds. Twitch only:
            # Kick's clips API has no window longer than a month.
            _tops = {"7d": int(spec.get("story_top_vod", 20)),
                     "30d": int(spec.get("story_top", 6)),
                     "90d": int(spec.get("story_top_90d", 0))}
            for window in ("7d", "30d", "90d"):
                if not _tops[window]:
                    continue
                for platform, chans in sources_cfg.items():
                    if window == "90d" and platform != "twitch":
                        continue
                    for ch in chans:
                        try:
                            pool += clip_edit.discover(
                                platform, ch,
                                top=_tops[window],
                                range_=window)
                        except Exception as e:  # noqa: BLE001
                            print(f"::warning::[story] discover "
                                  f"{platform}:{ch} {window} failed "
                                  f"({type(e).__name__})", flush=True)
            # WHAT THE INTERNET FOUND ENTERTAINING (operator, 2026-10-10,
            # of backtest 18: "None of them are entertaining is the
            # issue"). A streamer's own top clip of the week is often just
            # their least boring minute; r/LivestreamFail's top posts are
            # the clips strangers upvoted, with a title saying what
            # happens. They join the pool with their VOD coordinates and
            # go first among the moments (storyline.find_moments).
            if spec.get("story_internet", True):
                from funnel import hot_clips
                _hot = {}
                for _period in ("week", "month"):
                    for h in hot_clips.livestreamfail(_period):
                        _hot.setdefault(h["slug"], h)
                _picked = clip_edit.helix_clips(list(_hot)[:100])
                _have = {c.get("url") for c in pool}
                for c in _picked:
                    h = _hot.get(c.get("slug")) or {}
                    c["internet"] = {"upvotes": h.get("upvotes", 0),
                                     "comments": h.get("comments", 0),
                                     "post_title": h.get("post_title", ""),
                                     "permalink": h.get("permalink", "")}
                    if c["url"] not in _have:
                        pool.append(c)
                print(f"[story] r/LivestreamFail: {len(_hot)} clip post(s), "
                      f"{len(_picked)} resolved on Twitch", flush=True)
            # THE WEEK'S MOST-WATCHED MOMENTS on Twitch, from any streamer
            # (operator, 2026-10-13: "the clips are trash ... its the clips
            # at their raw"). Reddit refuses the runner most days, so the
            # internet's picks are one week's feed at best; Twitch's own
            # category charts always answer.
            if spec.get("story_category_top", True):
                _have = {c.get("url") for c in pool}
                _cat = [c for c in clip_edit.top_by_category(
                            spec.get("story_categories"),
                            top=int(spec.get("story_category_n", 40)))
                        if c["url"] not in _have]
                pool += _cat
                print(f"[story] Twitch category charts: {len(_cat)} "
                      "clip(s)", flush=True)
            # THE OTHER SIDE (operator, 2026-10-10, of the Kai Cenat /
            # Reggie saga: "take whoever made those allegations originally,
            # that stream, take a clip from there, and then go to Kai's
            # stream ... that's a story"). Discovery only ever reached the
            # Twitch clips of the streamers this channel follows, so it held
            # Kai's half of that feud for weeks and never the accuser's:
            # Reggie's videos are not on Twitch. Everything r/LivestreamFail
            # posted ABOUT each followed streamer this month, on any platform
            # yt-dlp downloads, joins the pool with its post title; the
            # scout sees both sides of a back-and-forth and the director
            # cuts it in the order it was said.
            if spec.get("story_other_side", True):
                from funnel import hot_clips
                from funnel import media_funnel
                _names = list(dict.fromkeys(
                    storyline.SEARCH_NAMES.get(ch.lower(), ch)
                    for chans in sources_cfg.values() for ch in chans))
                # Reddit lets an app ~60 searches a minute and an anonymous
                # caller ~10: without the app token only the first names
                # (the list is ordered by priority) are searched.
                if not media_funnel._reddit_token():
                    _names = _names[:int(spec.get(
                        "story_other_side_anon", 8))]
                _have = {c.get("url") for c in pool}
                _twitch, _added = {}, 0
                _t_side = time.time()
                for _name in _names:
                    if time.time() - _t_side > float(spec.get(
                            "story_other_side_budget_s", 180)):
                        print("::warning::[story] the other side: out of "
                              "search time", flush=True)
                        break
                    time.sleep(0.8)
                    for h in hot_clips.about(
                            _name, spec.get("story_other_side_period",
                                            "month")):
                        if h["url"] in _have:
                            continue
                        net = {"upvotes": h["upvotes"],
                               "comments": h["comments"],
                               "post_title": h["post_title"],
                               "permalink": h["permalink"]}
                        if h["platform"] == "twitch" and h.get("slug"):
                            _twitch.setdefault(h["slug"], net)
                            continue
                        _have.add(h["url"])
                        pool.append({
                            "url": h["url"], "platform": h["platform"],
                            "channel": "",
                            "title": h["post_title"], "views": 0,
                            "age_h": max(0.0, (time.time() - h["created"])
                                         / 3600.0) if h["created"] else None,
                            "internet": net})
                        _added += 1
                for c in clip_edit.helix_clips(list(_twitch)[:100]):
                    if c["url"] in _have:
                        continue
                    _have.add(c["url"])
                    c["internet"] = _twitch.get(c.get("slug")) or {}
                    pool.append(c)
                    _added += 1
                print(f"[story] the other side: {_added} clip(s) posted "
                      f"about {len(_names)} streamer(s), any platform",
                      flush=True)
            # name each clip's game (Twitch's category): the critic's
            # commonest refusal is a stranger not knowing what this is
            _names = clip_edit.helix_game_names(
                [c.get("game_id") for c in pool])
            for c in pool:
                c["game"] = _names.get(str(c.get("game_id") or ""), "")
            _STORY_POOL = pool
        pool_by_url = {c.get("url"): c for c in _STORY_POOL}
        _saga_lines = None
        if _saga:
            global _SAGA_TURN
            _leads = list(spec.get("saga_streamers") or SAGA_LEADS)
            lead = _leads[_SAGA_TURN % len(_leads)]
            _SAGA_TURN += 1
            _hist = clip_edit.history(
                lead, years=float(spec.get("saga_years", 3)),
                top=int(spec.get("saga_per_quarter", 12)))
            _gn = clip_edit.helix_game_names([c.get("game_id")
                                              for c in _hist])
            for c in _hist:
                c["game"] = _gn.get(str(c.get("game_id") or ""), "")
                pool_by_url.setdefault(c["url"], c)
            _saga_lines, _saga_ids = storyline.build_catalogue(
                storyline.from_discovery(_hist), max_fresh=400,
                memory=_memory())
            print(f"[saga] {lead}: {len(_hist)} clip(s) across "
                  f"{spec.get('saga_years', 3)} years", flush=True)
        corpus += storyline.from_discovery(_STORY_POOL)
        # VOD ARCS: clips cut from one broadcast minutes apart are one
        # incident by construction — Twitch's own coordinates say so. They
        # are offered after the scout's proposals (below) and before the
        # people clusters, which across 2026-09-16..22 produced 21
        # deliberations and no render, 11 with no two clips sharing any
        # event at all. A one-stream story the scout also spots is analysed
        # once — the dedupe below keeps the first.
        vod_arcs = storyline.find_vod_arcs(
            _STORY_POOL,
            gap_s=float(spec.get("story_vod_gap_s", 900.0)),
            max_members=6)

        # THE SCOUT GOES FIRST — the brain reads the whole month.
        #
        # Operator, 2026-09-22: "Twitch isn't gonna hand them to you on a
        # silver platter ... these are gonna have to be from over extended
        # periods of time, more than one stream sometimes. Sometimes they'll
        # be from one stream. The thing needs to use its brain."
        #
        # Every mechanical grouping here matches WORDS: people clusters on
        # shared names, subclusters on shared action tokens within a week,
        # VOD arcs on one broadcast. A story is "picks his squad" on the
        # 19th, "defends his teammate's pick" on the 18th and "accused of
        # cheating in the tournament" on the 22nd — three streams, no words
        # in common, one week of one saga. Only something that knows what
        # happened can see that. So the scout reads a catalogue of the whole
        # lookback window — every clip posted, the discovery sweep, one line
        # each — and proposes stories. It proposes; `plan_story` decides,
        # with the transcripts and frames in front of it and §8 unchanged.
        # The catalogue carries what the footage SHOWED for every clip this
        # channel has already watched, and the scout is told which stories
        # the director has already refused and why (clip_memory.py) — on
        # 2026-10-01 it proposed three stories from titles, all three were
        # refused because the footage said otherwise, and nothing stopped it
        # proposing the same three the next day.
        from third_capture import clip_memory
        cat_lines, cat_ids = (_saga_lines, _saga_ids) if _saga else \
            storyline.build_catalogue(corpus, memory=_memory())
        _refused = clip_memory.tried_lines(
            _memory(), {storyline.clip_key(c["source_url"]): cid
                        for cid, c in cat_ids.items()})
        scouted = []
        for st in ([] if _audience else story_director.scout_stories(
                cat_lines, set(cat_ids), tried=_refused, saga=_saga)):
            members = [cat_ids[m] for m in st["members"]]
            # THE OTHER SIDE, by name (operator, 2026-10-10, of Kai Cenat
            # and Reggie: "take whoever made those allegations originally,
            # that stream, take a clip from there"). Backtests 7-20 proposed
            # Kai's half of that feud again and again and the director
            # refused it every time: the accuser's own footage was never
            # in the catalogue. The scout names whose side is missing; their
            # clips are searched for and join the story.
            if st.get("other_side") and spec.get("story_other_side", True):
                members += _other_side_clips(st, members, spec)
            # story order as the scout gave it, stable across a date
            members = sorted(members, key=lambda c: str(c.get("date", "")))
            scouted.append({
                "who": sorted({storyline._norm_ent(c.get("channel", ""))
                               for c in members if c.get("channel")}),
                "clips": members, "score": 1e12, "kind": "scouted",
                "premise": st["premise"],
                "why_connected": st["why_connected"],
                "shape": st["shape"]})
            print(f"[scout] {st['shape'] or '?'}: {st['premise'][:90]!r} "
                  f"({len(members)} clips)", flush=True)

        # MOMENTS: one hot clip plus the stream before and after it
        # (storyline.find_moments) — never a clip this channel already
        # posted, alone or inside a story.
        _used = set()
        for v in (log.get("posted") or {}).values():
            if v.get("source_url"):
                _used.add(storyline.clip_key(v["source_url"]))
            _used.update(v.get("member_keys") or [])
        moments = storyline.find_moments(
            _STORY_POOL, exclude_keys=_used,
            n=int(spec.get("story_moments", 20)))

        # TAKE TURNS. The scout's proposals and the same-broadcast arcs are
        # different bets — the scout guesses long arcs from titles, a VOD arc
        # is one incident Twitch vouches for — and on 2026-09-23 the scout's
        # three took all three candidate slots while 174 VOD arcs went
        # unexamined. Alternate them, best first, then people clusters.
        # Moments take a turn too, ahead of the arcs: in four backtests
        # on 2026-10-07 the director refused almost every arc as two
        # unrelated moments of one stream.
        _mixed = []
        for i in range(max(len(scouted), len(vod_arcs), len(moments))):
            if i < len(scouted):
                _mixed.append(scouted[i])
            if i < len(moments):
                _mixed.append(moments[i])
            if i < len(vod_arcs):
                _mixed.append(vod_arcs[i])
        clusters = _mixed + storyline.find_clusters(corpus, known)
        # One candidate per story. The scout and the VOD grouping will often
        # find the same broadcast; analysing it twice is minutes of whisper
        # and vision spent on nothing.
        _deduped, _members_seen = [], []
        for cl in clusters:
            urls_ = [c["source_url"] for c in cl["clips"]]
            if storyline.near_dup(urls_, _members_seen):
                continue
            _members_seen.append(urls_)
            _deduped.append(cl)
        clusters = _deduped
        # A STORY A BACKTEST ALREADY PASSED goes first (operator,
        # 2026-10-16: "Go"). It is re-analysed, re-rendered from its own
        # plan and judged again at the same bar; nothing about it is
        # trusted except where to start (`_proven_clusters`).
        clusters = _proven_clusters() + clusters
        if _audience or _mstory:
            clusters = moments      # upvotes first, then views
        if _saga:
            clusters = scouted      # the saga's turns, nothing else
        print(f"[story] {len(scouted)} scouted + {len(moments)} moment(s) + "
              f"{len(vod_arcs)} VOD arc(s) + people clusters = "
              f"{len(clusters)} candidate(s) after dedupe", flush=True)
        # DURABLE, not just printed: whether single-broadcast arcs exist at
        # useful volume is the open question this design rests on, and it
        # could not be measured from the session that built it (no Twitch
        # credentials there). Every story slot now answers it in
        # state/third_qa_stats.json.
        try:
            _JUDGES.setdefault("story_director", {})["supply"] = {
                "catalogue": len(cat_lines),
                # how much of what the scout read was evidence, not titles
                "catalogue_watched": sum(1 for ln in cat_lines
                                         if "| saw: " in ln
                                         or '| said: "' in ln),
                "refused_shown": len(_refused),
                "scouted": [{"premise": x["premise"][:120],
                             "shape": x["shape"], "n": len(x["clips"])}
                            for x in scouted],
                "vod_arcs": len(vod_arcs),
                "moments": len(moments),
                "candidates": len(clusters),
                "pool": len(_STORY_POOL),
                "pool_with_vod": sum(1 for c in _STORY_POOL
                                     if c.get("video_id")),
                "arc_sizes": [len(a["clips"]) for a in vod_arcs[:10]],
            }
        except Exception:  # noqa: BLE001
            pass
        if not clusters:
            print("[story] no candidate storylines in the corpus",
                  flush=True)
            return None
        shipped = {v.get("story_key") for v in log["posted"].values()
                   if v.get("story_key")}
        shipped_members = [v.get("member_keys") or []
                           for v in log["posted"].values()
                           if v.get("story_key")]
        wmodel = spec.get("whisper_model", "small")
        events = _load_events()
        s_min = float(spec.get("story_dur_min", 25.0))
        s_max = float(spec.get("story_dur_max", 90.0))

        vod_expansions = 0
        max_vod = int(spec.get("story_max_vod_expansions", 2))
        # 6, not 3: three candidates cost 16 minutes on 2026-09-23 inside an
        # 85-minute budget the whole run used 28 of. `_deadline_passed()`
        # below still stops between candidates, and retries no longer re-run
        # the story, so the cap cannot cost the day its other clips.
        # THE BUDGET COUNTS CANDIDATES EXAMINED, NOT SKIPPED. Slicing the
        # list let an already-refused candidate — skipped in a millisecond —
        # use up one of the six: in the 2026-10-05 story backtest attempts
        # 3 and 4 examined almost nothing new because the six were spent on
        # skips. `_examined` counts the ones that reach scene analysis.
        _max_examined = int(spec.get("story_max_clusters", 6))
        _examined = 0
        _per_streamer = _STREAMER_EXAMINED
        _per_streamer_max = int(spec.get("story_max_per_streamer", 2))
        for cluster in clusters:
            if _examined >= _max_examined:
                break
            # THE STORY ARM IS THE RUN'S UNBOUNDED TAIL. Worst case it is
            # 3 clusters x 6 sources x 2 scene analyses = 36 whisper passes
            # and 36 Claude vision calls in ONE slot, each VOD expansion
            # adding a ~3-minute whisper on top — and _story_attempt is
            # called from inside process(), so all of it repeats on every
            # slot retry. That is the shape of the 113-minute run and of
            # the 2026-07-25 job that died on the wall. Stop between
            # clusters when the budget is gone; a clean fallback to the
            # clip arm is a video, a cancelled job is nothing.
            if _deadline_passed() or elapsed_min() >= _story_cap:
                print(f"::warning::[story] out of run budget after "
                      f"{elapsed_min():.0f} min — falling back to the clip "
                      f"arm", flush=True)
                return None
            who = "+".join(cluster["who"])
            is_vod_arc = cluster.get("kind") == "vod_arc"
            is_scouted = cluster.get("kind") == "scouted"
            is_moment = cluster.get("kind") == "moment"
            if is_vod_arc:
                who = f"{who}@vod{cluster.get('video_id')}"
            elif is_moment:
                who = (f"{who}@moment"
                       f"{storyline.clip_key(cluster['clips'][0]['source_url'])}")
            elif is_scouted:
                who = f"scout:{who}"
            urls = [c["source_url"] for c in cluster["clips"]]
            if storyline.story_key(urls) in shipped:
                continue
            if storyline.near_dup(urls, shipped_members):
                print(f"[story] {who}: near-duplicate of a shipped story"
                      " — skipped", flush=True)
                continue
            # The director already watched this and said no. Re-analysing it
            # costs minutes of downloads, whisper and vision to hear the same
            # answer. A candidate holding a clip the refused one did not is
            # a new hypothesis and goes ahead (already_tried says so).
            _was = clip_memory.already_tried(_memory(), urls)
            if _was and cluster.get("proven_edl"):
                # the operator watched THIS edit and said post it; an older
                # refusal of its footage does not outrank them (2026-10-30:
                # xQc vs the NoPixel cops was skipped on a 10-16 refusal).
                # A mechanical refusal of the approved edit itself does:
                # the same cut renders to the same 21s every run.
                if not clip_memory.settles_approved(_was):
                    _was = None
            if _was:
                print(f"[story] {who}: refused on {_was.get('d', '?')} — "
                      f"{_was.get('why', '')[:80]} — skipped", flush=True)
                _story_verdict(who, "already_refused",
                               f"{_was.get('d', '?')}: {_was.get('why', '')}")
                continue

            # NO MORE THAN `story_max_per_streamer` CANDIDATES FROM ONE
            # STREAMER. Kai Cenat was 6 of backtest 13's 8 rendered stories
            # (his month of posts dominates the catalogue and the pool), and
            # a run that spends its examinations on one streamer's weakest
            # moments — apologising for rain, a dean bit — never reaches the
            # better material behind them. The count is RUN-WIDE: per
            # attempt, backtest 14 still gave Kai 3 of its 6 cuts, two
            # each from four attempts.
            _lead = str((cluster.get("who") or ["?"])[0]).lower()
            # a saga attempt reads ONE streamer's history by design; the
            # cap above cut Kai's 431-deaths Malenia saga unread (2026-10-21)
            if not _saga and \
                    _per_streamer.get(_lead, 0) >= _per_streamer_max:
                print(f"[story] {who}: {_per_streamer_max} {_lead} "
                      f"candidate(s) already examined — skipped for "
                      f"another streamer", flush=True)
                continue
            _per_streamer[_lead] = _per_streamer.get(_lead, 0) + 1
            _examined += 1
            # ---- multimodal scene analysis (§7), with VOD context
            # expansion (§6) for sources the analysis marks incomplete
            snip_dir = work / "story_scenes"
            reports = []
            # WHY each source could not be read. "starved" was 48 of the 59
            # verdicts recorded through 2026-10-02 and said only "<2
            # analyzable sources (0)" — the same sodapoppin broadcast starved
            # on 09-29 and again on 10-02 and nothing could say whether the
            # clips were gone, too short, or the analyst was down.
            _lost: list[str] = []
            for c in cluster["clips"][:6]:
                try:
                    info = clip_edit.download(
                        c["source_url"], snip_dir,
                        max_s=float(spec.get("story_source_max_s", 600)))
                except Exception as e:  # noqa: BLE001
                    # yt-dlp's own last line says WHY (backtest 21: every
                    # YouTube source of the Reggie side failed and the log
                    # said only "CalledProcessError")
                    _why = str(getattr(e, "output", "") or e).strip()
                    _why = _why.splitlines()[-1][:160] if _why else ""
                    print(f"::warning::[story] download failed "
                          f"{c.get('title', '?')[:40]!r} "
                          f"({type(e).__name__}: {_why})", flush=True)
                    _lost.append(f"download:{type(e).__name__}")
                    continue
                src = Path(info["path"])
                if not src.is_absolute():
                    src = REPO / src
                _pf = clip_qa.preflight(src)
                if _pf:
                    _lost.append("preflight:" + "; ".join(_pf)[:60])
                    continue
                rep = scene_analysis.analyze_source(
                    src, {**c, "source_url": c["source_url"]},
                    snip_dir, whisper_model=wmodel)
                if not rep:
                    _lost.append("analysis:none")
                    continue
                # remember the CLIP's own report, before any VOD expansion
                # widens it to minutes the clip does not contain
                _remember_clip(c["source_url"], day=c.get("date", ""),
                               channel=c.get("channel", ""),
                               saw=rep.get("summary", ""),
                               said=clip_memory.said_from_words(
                                   rep.get("words")),
                               people=rep.get("people") or ())
                # §6 expansion triggers: mid-sentence start, missing
                # payoff, or flagged missing context — and helix gave us
                # the VOD coordinates
                helix = pool_by_url.get(c["source_url"], {})
                # Each expansion is a ~390s re-encoded download plus a
                # whisper pass over three minutes plus another vision call
                # — 4-7 minutes apiece, with nothing capping how many fire.
                # (a moment fetches its before and after below instead)
                if (rep.get("opens_mid_sentence")
                        or not rep.get("payoff_shown")
                        or rep.get("missing_context")) and \
                        not is_moment and helix.get("video_id") \
                        and vod_expansions < max_vod \
                        and not _deadline_passed():
                    vod_expansions += 1
                    vod = clip_edit.maybe_vod_window(
                        {**helix, "duration": rep["duration_s"]},
                        snip_dir)
                    if vod:
                        rep2 = scene_analysis.analyze_source(
                            Path(vod["path"]),
                            {**c, "source_url": c["source_url"]},
                            snip_dir, whisper_model=wmodel)
                        if rep2:
                            rep = rep2
                            rep["path"] = vod["path"]
                            rep["used_vod"] = True     # per-SOURCE, not per-pile
                            # this file's second 0 is the WINDOW start
                            rep["broadcast_t0"] = vod.get("vod_start_s")
                rep["date"] = c.get("date", "")
                if c.get("internet"):
                    rep["internet"] = c["internet"]
                if c.get("platform"):
                    rep["platform"] = c["platform"]
                rep["vod_offset"] = c.get("vod_offset")
                rep["video_id"] = c.get("video_id")
                # where this source's second 0 sits in the broadcast, so the
                # director's plan never plays the same seconds twice when two
                # clips of one stream overlap (story_director._positions)
                rep.setdefault("broadcast_t0", c.get("vod_offset"))
                reports.append(rep)
            if is_moment and reports and not _deadline_passed():
                reports += _moment_segments(cluster["clips"][0], snip_dir,
                                            wmodel, spec, _lost)
            if len(reports) < 2:
                print(f"[story] {who}: <2 analyzable sources", flush=True)
                _story_verdict(who, "starved",
                               f"<2 analyzable sources ({len(reports)}) — "
                               + ("; ".join(_lost)[:110] or
                                  "scene analysis could not read the clips"))
                # Clips that FAIL PREFLIGHT fail it tomorrow too (too short,
                # no audio, wrong shape) — remember the candidate so it stops
                # costing a slot every day. A download or analysis failure
                # may be transient and is retried.
                # A moment whose VOD is gone (deleted, sub-only) is gone
                # tomorrow too.
                if _lost and (all(x.startswith("preflight:") for x in _lost)
                              or (is_moment and "vod_before:unavailable"
                                  in _lost and "vod_after:unavailable"
                                  in _lost)):
                    _remember_refused(urls, cluster.get("premise") or who,
                                      ("its VOD is unavailable: "
                                       if is_moment else
                                       "sources fail preflight: ")
                                      + "; ".join(_lost)[:120])
                continue

            # ---- semantic subclustering (reviewer #8): the people cluster
            # may hold several DISTINCT events. Split it into real events and
            # try each independently — one event record + one director call
            # per event, not one call over a mixed pile.
            # A VOD ARC IS ALREADY ONE EVENT. Token-overlap subclustering
            # exists to split a PEOPLE pile into events; run over an arc it
            # would re-split the setup from its own payoff, because an
            # accusation and the reply to it rarely share two action words.
            # Tell it in broadcast order instead.
            # the streamer's own title for each broadcast (helix): context
            # a stranger needs that nobody says on stream
            try:
                _tt = clip_edit.helix_video_titles(
                    [r.get("video_id") for r in reports])
                for r in reports:
                    if _tt.get(str(r.get("video_id") or "")):
                        r["stream_title"] = _tt[str(r["video_id"])]
            except Exception:  # noqa: BLE001
                pass
            # who the people the footage never introduces ARE, checked by
            # a second model — the line of text on screen may say it
            try:
                _who = story_director.known_people(
                    story_director.lead_streamer(reports, cluster.get("who")),
                    sorted({str(p) for r in reports
                            for p in r.get("people") or []}
                           | set(story_director.premise_names(
                               cluster.get("premise") or ""))))
                for r in reports:
                    if _who:
                        r["known_people"] = _who
            except Exception:  # noqa: BLE001
                pass
            if is_vod_arc or is_moment:
                _subs = [sorted(reports,
                                key=lambda r: float(r.get("vod_offset")
                                                    or 0.0))]
            elif is_scouted:
                # The scout's grouping IS the hypothesis under test — the
                # ±1-week token rule would split a three-week saga into
                # three singletons before the director ever saw it. The
                # director is the check, not the week window.
                _subs = [list(reports)]
            else:
                _subs = _semantic_subclusters(reports)
            # RECORD THE SHAPE, ALWAYS. When every subcluster is a
            # singleton the loop below simply `continue`s and the run
            # recorded NOTHING for this cluster — the arm looked idle when
            # it had actually done all the expensive work and found no two
            # sources that belong to one event. That is the single most
            # useful number for judging whether the story arm is starved,
            # mis-clustered, or genuinely looking at unrelated clips.
            _shape = (f"{len(reports)} analysed -> subclusters "
                      f"{sorted((len(x) for x in _subs), reverse=True)}"
                      f" over {len(set(r.get('date') for r in reports))} "
                      f"date(s)")
            print(f"[story] {who}: {_shape}", flush=True)
            if not any(len(x) >= 2 for x in _subs):
                _story_verdict(who, "no_shared_event",
                               f"{_shape} — no two sources share an event, "
                               f"so no director call was made")
                continue
            for sub in _subs:
                if len(sub) < 2:
                    continue      # a lone source is not a story
                sub_urls = [r["source_id"] for r in sub]
                # What a refusal covers. When the whole candidate went to the
                # director as ONE event, the refusal is of the candidate —
                # including the clip that could not be read. Remembering only
                # the analysed ones made a three-clip arc with one dead clip
                # look like a "new hypothesis" to the next slot: on
                # 2026-10-03 the same brucedropemoff pair was downloaded,
                # analysed and refused in both story slots.
                _refuse_urls = urls if len(_subs) == 1 else sub_urls
                # event record keyed on a SEMANTIC fingerprint (people +
                # actions + week) of THIS event's sources only
                event = _upsert_event(events, cluster["who"], sub, sub_urls)
                elbl = f"{who}/{event['event_id']}"

                # ---- a near-miss keeps its edit (clip_memory.keep_edit):
                # repair the cut the critic rated near the bar instead of
                # asking the director again from scratch
                edl = None
                try:
                    from third_capture import clip_memory as _cm
                    _kept = (
                        {"edl": cluster["proven_edl"],
                         "score": cluster.get("proven_score")}
                        if cluster.get("proven_edl") else
                        _cm.kept_edit(
                            _memory(), [r["source_id"] for r in sub]))
                    if _kept:
                        edl = story_director.revalidate(_kept["edl"], sub)
                        if edl:
                            print(f"[story] {elbl}: starting from the kept "
                                  f"edit the critic scored {_kept['score']}",
                                  flush=True)
                except Exception as e:  # noqa: BLE001
                    print(f"::warning::[story] kept edit: {e}", flush=True)
                    edl = None
                # approved means THE EDIT the operator watched still holds;
                # a fresh plan from the same footage is judged like any other
                _approved = bool(cluster.get("proven_edl")) and edl is not None
                # ---- eligibility + structure + story EDL (§8-10)
                edl = edl or story_director.plan_story(
                    sub, event, guidance=_story_guidance(),
                    hypothesis=(f"{cluster.get('premise', '')} — "
                                f"{cluster.get('why_connected', '')}"
                                + (_SAGA_CUT if _saga else "")
                                if is_scouted else ""),
                    moment=(_MOMENT_HYPOTHESIS
                            + (_AUDIENCE_CUT if _audience else "")
                            + (_MOMENT_STORY_CUT if _mstory else "")
                            if is_moment else ""),
                    takes=int(spec.get("story_takes", 3)))
                if not edl:
                    # NAME THE GATE. plan_story returns None for an
                    # editorial "not a story" AND for ten different
                    # structural violations, and this logged all of them
                    # identically. Across 2026-08-10..09-08 that catch-all
                    # was recorded 22 times on healthy-brain runs with zero
                    # stories shipped, and nothing in the durable record
                    # could say whether the director declined or produced a
                    # plan that tripped a validator rule — i.e. whether the
                    # story arm was working correctly or silently broken.
                    rej = story_director.last_rejection()
                    why = rej.get("why") or "director found no genuine arc"
                    print(f"[story] {elbl}: no arc — {why}", flush=True)
                    _story_verdict(elbl,
                                   "not_a_story" if rej.get("editorial")
                                   else "plan_rejected", why)
                    if rej.get("editorial"):
                        # only the director's "no" — a malformed plan says
                        # nothing about whether the story is there
                        _remember_refused(_refuse_urls,
                                          cluster.get("premise") or who,
                                          why)
                    continue
                plan_urls = [b["source_id"] for b in edl["beats"]]
                if storyline.story_key(plan_urls) in shipped or \
                        storyline.near_dup(plan_urls, shipped_members):
                    print(f"[story] {elbl}: planned arc already shipped/"
                          "near-dup — skipped", flush=True)
                    continue

                src_map = {r["source_id"]: r for r in sub}
                _floor = int(spec.get("story_min_score", 80))

                # ---- TABLE READ: the plan is judged and repaired ON PAPER
                # before a frame is cut. Backtest 7 (2026-10-08) spent its
                # whole render budget on six plans that opened at 48-72 and
                # never climbed: three renders and two vision reviews each,
                # for stories whose transcript already said "who is Reggie?"
                # and "the payoff is never shown". The same critic reads the
                # words the cut WOULD hold (`story.plan_ledger`), the
                # director repairs what it names, and only a plan that
                # reads at `story_table_read_min` is rendered. This can only
                # ADD a block: the render is still judged by the full critic
                # with frames at `story_min_score`, unchanged.
                #
                # The words alone read LOWER than the cut: backtest 8 put
                # nearly every plan at exactly 58 on paper, and the same
                # Buddha story had rendered at 72-74 the run before (the
                # critic sees frames the words leave out). At 65 the read
                # blocked all but one render, so it screens only what reads
                # as no story at all (`story_table_read_min`).
                # an approved story renders the edit the operator watched
                _tr_n = 0 if (_audience or _mstory or _approved) else int(
                    spec.get("story_table_reads", 2))

                def _read(e):
                    pl = story_mod.plan_ledger(e, src_map)
                    tr = story_director.review_rough_cut(
                        e, scene_analysis._dialogue_lines(
                            pl["final_words"]),
                        None, pl["duration_s"], pl["on_screen"])
                    if int(tr["story_score"]) < 0:
                        return None      # no brain: the render decides
                    return (tr["story_score"], e, tr, pl)

                # every TAKE the director wrote is read once; the best one
                # is repaired on paper and rendered (story_takes)
                _alts = story_director.last_takes()
                _takes = ([edl] + [t for t in _alts if t is not edl]
                          if any(t is edl for t in _alts) else [edl])
                if _tr_n <= 0:
                    _takes = []          # no table read: render the plan
                _tr_best = None
                for _k, _e in enumerate(_takes):
                    if _deadline_passed():
                        break
                    _r = _read(_e)
                    if _r is None:
                        break
                    print(f"[story] {elbl}: table read take {_k}: "
                          f"{_r[0]}", flush=True)
                    if _tr_best is None or _r[0] > _tr_best[0]:
                        _tr_best = _r
                for _tr_i in range(1, _tr_n):
                    if (_tr_best is None or _deadline_passed()
                            or _tr_best[0] >= _floor
                            or not _tr_best[2]["problems"]):
                        break
                    _edl2 = story_director.revise_edl(
                        _tr_best[1], _tr_best[2]["problems"], sub,
                        cut=_tr_best[3])
                    if not _edl2:
                        break
                    _r = _read(_edl2)
                    if _r is None:
                        break
                    print(f"[story] {elbl}: table read repair {_tr_i}: "
                          f"{_r[0]}", flush=True)
                    if _r[0] > _tr_best[0]:
                        _tr_best = _r
                if _tr_best is not None:
                    edl = _tr_best[1]
                    _tr_min = int(spec.get("story_table_read_min", 50))
                    if _tr_best[0] < _tr_min:
                        _crit = "; ".join(
                            f"{p['type']}: {p['fix']}"
                            for p in _tr_best[2]["problems"][:3])
                        why = (f"table read {_tr_best[0]} < {_tr_min} — "
                               f"not rendered; {_crit}")[:400]
                        print(f"[story] {elbl}: {why}", flush=True)
                        _story_verdict(elbl, "table_read_failed", why)
                        # about the EDIT, not the footage: a better editor
                        # (EDIT_VERSION) gets to read it again
                        _remember_refused(_refuse_urls,
                                          edl.get("premise") or who, why,
                                          rendered=True)
                        continue

                # ---- rough cut via the dedicated renderer (§11)
                story_work = work / f"story_{slug}"
                revision_count = 0
                try:
                    led = story_mod.render_story(edl, src_map, out_mp4,
                                                 story_work)
                except Exception as e:  # noqa: BLE001
                    print(f"::warning::[story] {elbl}: render failed ({e})"
                          " — next event", flush=True)
                    # ON THE RECORD: this `continue` wrote nothing, so a
                    # story renderer crashing on every cut looked, in
                    # third_qa_stats, exactly like a quiet day
                    _story_verdict(elbl, "render_failed",
                                   f"{type(e).__name__}: {e}")
                    continue

                # ---- narrative review + ONE revision (§18-19)
                sheet = story_work / "rough.qa.jpg"
                sheet_ok = clip_qa.contact_sheet(out_mp4, sheet) is not None
                if _audience or _mstory:
                    # measured checks, repaired by the director from what
                    # they name; never a critic's score (structure_check)
                    from third_capture import structure_check
                    _hot = cluster["clips"][0]
                    _net = _hot.get("internet") or {}
                    for _rev in range(int(spec.get("story_revisions", 2))
                                      + 1):
                        _probs = structure_check.problems(
                            led, _hot["source_url"],
                            structure_check.motion(out_mp4),
                            tail_s=MOMENT_STORY_TAIL_S if _mstory
                            else structure_check.TAIL_AFTER_PROVEN_S)
                        print(f"[story] {elbl}: structure r{_rev} "
                              + ("ok" if not _probs else "; ".join(
                                  p["what"] for p in _probs)), flush=True)
                        _backtest_keep(elbl, _rev, out_mp4, edl, {
                            "gate": "structure", "publish": False,
                            "story_score": 0, "structure_ok": not _probs,
                            "problems": _probs,
                            "opening_line":
                                structure_check.opening_line(led),
                            "duration_s": led.get("duration_s"),
                            "audience": {
                                "views": _hot.get("views", 0),
                                "upvotes": _net.get("upvotes", 0),
                                "post_title": _net.get("post_title", "")},
                            "stranger_summary": edl.get("premise", "")}, sub)
                        if not _probs or _deadline_passed() or \
                                _rev >= int(spec.get("story_revisions", 2)):
                            break
                        _edl2 = story_director.revise_edl(
                            edl, _probs, sub,
                            cut=story_mod.plan_ledger(edl, src_map))
                        if not _edl2:
                            break
                        try:
                            led = story_mod.render_story(
                                _edl2, src_map, out_mp4, story_work)
                        except Exception as e:  # noqa: BLE001
                            print(f"::warning::[story] {elbl}: repair "
                                  f"render failed ({e})", flush=True)
                            break
                        edl = _edl2
                    _story_verdict(elbl, "structure_ok" if not _probs
                                   else "structure_failed",
                                   "; ".join(p["what"] for p in _probs)[:300]
                                   or "kept")
                _payoff = None
                if _audience and spec.get("story_payoff") and not _probs:
                    _payoff = _payoff_outro(out_mp4, led, cluster,
                                            story_work)
                    if _payoff:
                        _backtest_keep(elbl, 9, out_mp4, edl, {
                            "gate": "structure", "publish": False,
                            "story_score": 0, "structure_ok": True,
                            "problems": [], "payoff": _payoff,
                            "duration_s": round(float(
                                led.get("duration_s") or 0)
                                + _payoff["secs"], 2),
                            "stranger_summary": edl.get("premise", "")},
                            sub)
                if _mstory:
                    # a one-stream story that fails the measured checks is
                    # not shown to the critic; one that passes is judged as
                    # a story, like any other, below
                    if _probs:
                        continue
                    _extended = False
                elif _audience:
                    # AN EXTENDED CLIP (operator, 2026-10-21: "those were
                    # good extended clips ... add what you just did as a
                    # secondary in-between clip and story type"): outside a
                    # backtest a cut that passes every measured check goes
                    # on to the same dedupe, duration and QA below, and
                    # then to the showrunner gate every upload meets. It is
                    # not a story and never says it is.
                    if _probs and not os.environ.get("STORY_BACKTEST_DIR"):
                        # the same moment is not cut again tomorrow
                        _remember_refused(
                            urls, edl.get("premise") or who,
                            "extended clip failed its checks: "
                            + "; ".join(p["what"] for p in _probs)[:200],
                            rendered=True)
                    if _probs or os.environ.get("STORY_BACKTEST_DIR"):
                        continue
                    review = {"story_score": 0, "publish": True,
                              "problems": [],
                              "stranger_summary": edl.get("premise", "")}
                    revision_count, _crit = _rev, ""
                    # with its outro it is a story, told the way Baller
                    # Bro's are; without one it is an extended clip
                    _extended = not _payoff
                    if _payoff:
                        led["duration_s"] = round(float(
                            led.get("duration_s") or 0)
                            + _payoff["secs"], 2)
                        led["outro"] = _payoff
                else:
                    _extended = False
                if not _extended:
                    tlines = scene_analysis._dialogue_lines(led["final_words"])
                    review = story_director.review_rough_cut(
                        edl, tlines, str(sheet) if sheet_ok else None,
                        led["duration_s"], led.get("on_screen"))
                    _backtest_keep(elbl, 0, out_mp4, edl, review, sub)
                    # REPAIR, THEN RE-JUDGE — up to `story_revisions` times.
                    # The playbook allowed ONE revision. On 2026-10-01 and 10-02
                    # the only two stories the director accepted were rendered,
                    # revised once, scored 54 and 52, and thrown away — and the
                    # critic's problems were never even recorded. Operator,
                    # 2026-10-03: "Post a story." Same answer the explainer got
                    # ("make a system that makes better videos"): keep repairing
                    # what the critic names, same critic, same `publish` bar.
                    # Nothing here can ship a cut the critic did not pass.
                    #
                    # AND THE CRITIC'S "PUBLISH" IS NOT THE BAR (operator,
                    # 2026-10-05, of the first story in eleven days: "this needs
                    # to be better ... it's also the story"). It had passed every
                    # story it was ever shown — 66, 73, 74, 79, 80 — and the one
                    # that held viewers (98.7% viewed) was the 80. A story ships
                    # at `story_min_score` or above; below it, it is repaired
                    # toward the bar, never shipped. Code may only ADD blocks.
                    # AN APPROVED STORY IS NOT RE-LITIGATED (operator,
                    # 2026-10-29, of three backtest passes: "yeah, whatever.
                    # Seems like you get the basic idea"). He watched those
                    # edits; the next morning the same critic scored the
                    # same xQc edit 79 where it had said 82, and repairs
                    # chasing that took Ohnepixel from 74 to 58 — the
                    # brain never answers twice the same way. The critic
                    # still reads it and is recorded; the operator is the
                    # bar. Every mechanical check below still applies.
                    def _passes(rv):
                        if _approved:
                            return True
                        return bool(rv["publish"]) and \
                            int(rv["story_score"]) >= _floor
                    if _approved:
                        print(f"[story] {elbl}: the operator approved this "
                              f"story; the critic's {review['story_score']} "
                              "is recorded, not the bar", flush=True)
                    _scores = [review["story_score"]]
                    _render_failed = False
                    max_rev = int(spec.get("story_revisions", 2))
                    # REPAIR FROM THE BEST CUT, NOT THE LATEST. In the third
                    # story backtest (2026-10-06) every repair chain that did
                    # not pass got WORSE as it went — CaseOh 70 -> 66 -> 58,
                    # Kai 58 -> 55 — because each repair rewrote the previous
                    # repair. A repair that scores lower is discarded as the
                    # base; the next one starts again from the best cut and its
                    # own critique. Shipping is unchanged: only a cut the
                    # critic passes at the floor ships.
                    _best = (review["story_score"], edl, review, led)
                    while (not _passes(review) and _best[2]["problems"]
                           and revision_count < max_rev
                           and not _deadline_passed()):
                        edl2 = story_director.revise_edl(
                            _best[1], _best[2]["problems"], sub,
                            cut=_best[3])
                        if not edl2:
                            break
                        revision_count += 1
                        try:
                            led = story_mod.render_story(
                                edl2, src_map, out_mp4, story_work)
                            edl = edl2
                            tlines = scene_analysis._dialogue_lines(
                                led["final_words"])
                            sheet_ok = clip_qa.contact_sheet(
                                out_mp4, sheet) is not None
                            review = story_director.review_rough_cut(
                                edl, tlines,
                                str(sheet) if sheet_ok else None,
                                led["duration_s"], led.get("on_screen"))
                            _scores.append(review["story_score"])
                            _backtest_keep(elbl, revision_count, out_mp4, edl,
                                           review, sub)
                            if review["story_score"] > _best[0]:
                                _best = (review["story_score"], edl, review,
                                         led)
                        except Exception as e:  # noqa: BLE001
                            print(f"::warning::[story] {elbl}: revision "
                                  f"render failed ({e})", flush=True)
                            _render_failed = True
                            break
                    _crit = "; ".join(
                        f"@{p['at']:.0f}s {p['type']}: {p['fix']}"
                        for p in review["problems"][:3])
                    if _render_failed or not _passes(review):
                        if review["publish"] and not _render_failed:
                            _crit = (f"critic passed it at {_scores[-1]}, under "
                                     f"the {_floor} floor"
                                     + (f"; {_crit}" if _crit else ""))
                        print(f"[story] {elbl}: narrative review failed after "
                              f"{revision_count} revision(s) "
                              f"(scores={_scores}) — abandoned"
                              + (f" — {_crit}" if _crit else ""), flush=True)
                        # RECORD WHAT THE CRITIC SAID. Both of the 2026-10-0x
                        # renders died here with nothing in the durable record —
                        # not the score, not one of the problems it named.
                        _story_verdict(elbl, "narrative_failed",
                                       f"scores {_scores} after "
                                       f"{revision_count} revision(s)"
                                       + (" (revision render failed)"
                                          if _render_failed else "")
                                       + (f" — {_crit}" if _crit else ""))
                        _keep_edit(_best[1], _best[0])
                        _remember_refused(
                            _refuse_urls, edl.get("premise") or who,
                            f"rendered; critic scored {_scores[-1]} after "
                            f"{revision_count} revision(s)"
                            + (f" — {_crit}" if _crit else ""),
                            rendered=True,
                            near=_best[0] >= _cm_keep_min())
                        continue

                # ---- dedupe on the ACTUAL rendered members + duration band
                skey = storyline.story_key(led["member_keys"])
                if skey in shipped or \
                        storyline.near_dup(led["member_keys"],
                                           shipped_members):
                    _story_verdict(elbl, "already_shipped",
                                   "rendered cut retells a shipped story")
                    continue
                if not (s_min <= led["duration_s"] <= s_max):
                    print(f"::warning::[story] {elbl}: "
                          f"{led['duration_s']:.0f}s outside "
                          f"{s_min:.0f}-{s_max:.0f}s — next event",
                          flush=True)
                    _story_verdict(elbl, "duration",
                                   f"{led['duration_s']:.0f}s outside "
                                   f"{s_min:.0f}-{s_max:.0f}s")
                    # REMEMBERED, like every other refusal of a rendered
                    # cut. It was not: the same 21s ohnepixel cut was
                    # scouted, analysed, planned, rendered, read by the
                    # critic and dropped here in five runs running
                    # (2026-11-11..13), the answer never once different.
                    _remember_refused(
                        _refuse_urls, edl.get("premise") or who,
                        (clip_memory.MECHANICAL if _approved else "")
                        + f"rendered {led['duration_s']:.0f}s, outside the "
                        f"{s_min:.0f}-{s_max:.0f}s story band",
                        rendered=True)
                    continue

                # ---- mechanical QA (§20 floor; coherence judged above)
                qa = clip_qa.review(out_mp4, {
                    "authored_title": edl["title"],
                    "hook": edl["hook_overlay"], "series": "story"}, work)
                hard = [p for p in qa["problems"] if "duration" not in p]
                # A FRAMING FAILURE IS RE-FRAMED, NOT THE STORY DROPPED.
                # The first story a backtest critic ever passed (82,
                # 2026-10-08) died here: "the same streamer appears twice in
                # the same frame, once as a close crop and once as a wide
                # shot" — the shot plan's stacked layout / the blur-fill's
                # copy behind the picture. Re-render the SAME edit as one
                # subject-centred picture per beat; it ships only if the
                # critic passes it again at the floor AND the QA passes it.
                if qa["verdict"] == "fail" and hard \
                        and not _extended and not _deadline_passed():
                    print(f"[story] {elbl}: QA failed "
                          f"({'; '.join(hard)[:100]}) — re-framing as one "
                          f"picture per beat", flush=True)
                    try:
                        led2 = story_mod.render_story(
                            edl, src_map, out_mp4, story_work,
                            safe_framing=True)
                        sheet_ok = clip_qa.contact_sheet(
                            out_mp4, sheet) is not None
                        review2 = story_director.review_rough_cut(
                            edl, scene_analysis._dialogue_lines(
                                led2["final_words"]),
                            str(sheet) if sheet_ok else None,
                            led2["duration_s"], led2.get("on_screen"))
                        _backtest_keep(f"{elbl} reframed",
                                       revision_count, out_mp4, edl,
                                       review2, sub)
                        qa = clip_qa.review(out_mp4, {
                            "authored_title": edl["title"],
                            "hook": edl["hook_overlay"],
                            "series": "story"}, work)
                        hard = [p for p in qa["problems"]
                                if "duration" not in p]
                        if not _passes(review2):
                            hard = hard or [
                                f"re-framed cut scored "
                                f"{review2['story_score']}"]
                            qa["verdict"] = "fail"
                        else:
                            led, review = led2, review2
                    except Exception as e:  # noqa: BLE001
                        print(f"::warning::[story] {elbl}: re-frame "
                              f"failed ({e})", flush=True)
                if qa["verdict"] == "fail" and hard:
                    print(f"::warning::[story] {elbl}: QA failed "
                          f"({'; '.join(hard)[:140]}) — next event",
                          flush=True)
                    _story_verdict(elbl, "qa_failed",
                                   "; ".join(hard)[:140])
                    _keep_edit(edl, review["story_score"])
                    continue

                lead = led["beats"][0].get("streamer") or cluster["who"][0]
                # NAME THE STREAMER. The director writes a story title
                # ("Her Stalker Bought a New PC Just to Keep Harassing Her")
                # and every story through 2026-10-01 shipped without the
                # name people type — on a channel ~89% YouTube search. That
                # one held 98.7% of the people who found it, and 5 found it.
                # Same rule the clip titles use, from the same function.
                _st = author.anchor_streamer(
                    edl["title"] or f"The Full {who.title()} Story", lead)
                led.update({
                    "authored_title": _st,
                    "clip_title": _st,
                    "authored_caption": author.scrub_text(
                        edl["premise"] if _extended else
                        f"The full story, beginning to end: "
                        f"{edl['premise']}"),
                    "authored_cta": ("Would you have stayed calm?"
                                     if _extended else "Rate this arc 1-10"),
                    "streamer": lead,
                    "series": "extended" if _extended else "story",
                    "who": cluster["who"], "event_id": event["event_id"],
                    "story_key": skey,
                    "experiment_arm": "extended" if _extended else "story",
                    "structure": "extended" if _extended else "story",
                    "self_healed": False,
                    # per-SUBCLUSTER (reviewer #11): only True when a source in
                    # THIS event was VOD-expanded, not when some unrelated
                    # source elsewhere in the original people-pile was
                    "used_vod_expansion": any(r.get("used_vod") for r in sub),
                    "revision_count": revision_count,
                    "narrative_score": review["story_score"],
                    # what the critic thought of what SHIPPED — on
                    # 2026-10-05 a 74 left no trace of why it passed
                    "narrative_summary": review.get("stranger_summary", ""),
                    "narrative_problems": _crit,
                    "qa": {k: qa[k] for k in ("verdict", "problems",
                                              "vision")},
                })
                event["published_versions"].append(skey)
                try:
                    atomic_write_json(EVENTS_FILE, events)
                except Exception:  # noqa: BLE001
                    pass
                print(f"[story] built {elbl} {edl['structure']} story: "
                      f"{led['n_beats']} beats, {led['duration_s']}s, "
                      f"narrative={review['story_score']} — "
                      f"{edl['title']!r}", flush=True)
                return led
        print("[story] no cluster passed the director", flush=True)
        try:
            atomic_write_json(EVENTS_FILE, events)
        except Exception:  # noqa: BLE001
            pass
        return None
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[story] attempt failed ({type(e).__name__}: {e})"
              " — clip fallback", flush=True)
        return None


def process(pkg: dict, pkg_path: Path | None, *,
            dry_run: bool, publish_at, log: dict,
            attempt: int = 1) -> dict:
    slug = pkg["slug"]
    result = {"slug": slug, "ok": False}
    # Verdicts are per-slot — but a RETRY is the same slot. The story runs on
    # attempt 1 only, so clearing everything on attempt 2 erased the whole
    # story deliberation whenever the fallback clip then failed: on
    # 2026-10-01 the arm ran 24 minutes, tried six candidates, rendered one,
    # and state/third_qa_stats.json recorded none of it.
    _story_record = _JUDGES.get("story_director") if attempt > 1 else None
    _JUDGES.clear()
    if _story_record:
        _JUDGES["story_director"] = _story_record
    if slug in log["posted"]:
        result.update(ok=True, skipped="already posted")
        return result
    work = OUTPUT_DIR / "third"
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    # SCOPING LAW (live incident 2026-07-23): `author` is the MODULE-LEVEL
    # import — never re-import it inside this function. A function-local
    # `from ... import author` anywhere in the body makes the name local to
    # the WHOLE function, so any path that skips that statement (the story
    # branch did) dies with UnboundLocalError at the final safe_title choke.
    try:
        out_mp4 = work / f"third_{slug}.mp4"
        # STORY ARM: a story slot tries to compile a detected narrative arc.
        # The walrus makes fallback automatic — when no genuine story exists
        # (or the build/QA misses), _story_attempt returns None and this
        # branch doesn't take, so the slot flows into the normal single-clip
        # path below. Event-driven and quality-gated by design: a forced
        # story on thin material is worse than a good clip.
        # FIRST ATTEMPT ONLY. `main` retries a failed slot up to
        # MAX_SLOT_ATTEMPTS times, and every retry re-entered this branch —
        # so a story slot whose clip fallback failed paid for the whole story
        # search again (16 minutes for three candidates on 2026-09-23). The
        # story had its turn; a retry exists to find a clip.
        if pkg["capture"]["kind"] == "twitch_clip" and pkg.get("story_mode") \
                and attempt == 1 \
                and (led := _story_attempt(pkg, log, work, out_mp4,
                                           slug)) is not None:
            ledger_path = work / f"{slug}.ledger.json"
            ledger_path.write_text(json.dumps(led, indent=2) + "\n")
            result["experiment_arm"] = result["structure"] = \
                led.get("series") or "story"
            result["n_beats"] = led.get("n_beats")
        elif pkg["capture"]["kind"] == "twitch_clip":
            from third_capture import clip_edit
            spec = pkg["capture"]
            if spec.get("clip_url"):
                # An explicitly-authored package: a human (or the Routine)
                # picked this exact clip, so it never meets the ranker. That
                # IS a judgment — record it, or the unjudged gate below
                # would skip a deliberately-chosen clip.
                _judge("banger", source="operator-specified", blind=False)
                info = clip_edit.download(spec["clip_url"], work)
                platform = spec.get("platform", "twitch")
                streamer = spec["credit"]
            else:
                # Dedupe on a CANONICAL clip key (the slug), not the raw
                # URL: Twitch serves the same clip as both
                # clips.twitch.tv/SLUG and twitch.tv/<ch>/clip/SLUG, so
                # string-comparing URLs can miss a repeat. _clip_key
                # normalizes any form to the slug so the same clip is
                # never posted twice, even across a ledger hiccup.
                posted_keys = {_clip_key(v.get("source_url", ""))
                               for v in log["posted"].values()}
                # Clips passed over EARLIER THIS RUN for missing a higher
                # attempt's bar (never for being bad — those are in the
                # blocklist above). On the final attempt the bar is already
                # at the auto-reject line, so the best of them comes back
                # rather than the slot ending empty.
                if attempt < MAX_SLOT_ATTEMPTS:
                    posted_keys |= set(_RUN_EXCLUDE)
                elif _RUN_EXCLUDE:
                    print(f"[content] final attempt — reconsidering "
                          f"{len(_RUN_EXCLUDE)} clip(s) passed over earlier "
                          f"(best {max(_RUN_EXCLUDE.values()):.2f})",
                          flush=True)
                # sources: {"twitch": [...], "kick": [...], "rumble": [...]}
                # (legacy "channels" list = twitch). A platform that's
                # blocked/unreachable logs a warning and never kills the
                # run — the other platforms carry the day.
                sources = spec.get("sources") \
                    or {"twitch": spec.get("channels", [])}
                # SUPPLY LADDER: try the hot window first, then widen to 7
                # days. The spec's range is the FIRST RUNG, never a pin —
                # and the ladder widens when the FULLY-FILTERED pool comes
                # up empty (dedupe + variety + views), not merely when the
                # window has unposted dregs: a batch of never-posted 300-view
                # clips must not block reaching a 50k clip from 3 days ago.
                # The never-repeat law lives in posted_keys, window-agnostic.

                # VARIETY (operator law): cap clips PER STREAMER per day
                # (default 2) and hard-limit 1 clip of the same EVENT per
                # day, so one hot moment can't flood the channel.
                per_streamer = spec.get("max_per_streamer", 2)
                today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                # ONLY THINGS THAT ACTUALLY SHIPPED count against the
                # variety caps. This used to include blocklist entries,
                # which carry both `ts` and `streamer` — so with
                # max_per_streamer=2, two REJECTIONS of one streamer today
                # banned that streamer from the whole candidate pool even
                # though nothing shipped. The streamer producing the day's
                # best material is exactly the one the gate rejects from
                # most, so this starved supply hardest on the days it
                # mattered most. _same_event had the same bug: a rejected
                # clip's title blocked every clip that shared two tokens
                # with it.
                posted_today = [v for k, v in log["posted"].items()
                                if str(v.get("ts", "")).startswith(today)
                                and not k.startswith("rejected-")
                                and not v.get("qa_rejected")]
                from collections import Counter
                streamer_counts = Counter(v.get("streamer")
                                          for v in posted_today)
                used_titles = [str(v.get("title", "")).lower()
                               for v in posted_today]

                def _same_event(title: str) -> bool:
                    toks = {t for t in re.findall(r"[a-z]{5,}",
                                                  title.lower())}
                    return any(len(toks & set(re.findall(r"[a-z]{5,}", u)))
                               >= 2 for u in used_titles)

                min_v = spec.get("min_views", 2500)
                floor = spec.get("min_views_floor", 800)
                windows = []
                for w in (spec.get("range") or "24hr", "7d"):
                    if w not in windows:
                        windows.append(w)
                # widen not just when the window is EMPTY but when it's THIN:
                # a handful of low-view 24h clips must not block reaching the
                # fuller 7d board (the thin-Twitch day that starved the slate
                # on 2026-07-13 and forced b=0.20 duds through). Keep the
                # LARGEST pool seen so a failing wider window never regresses
                # a good narrower one.
                min_pool = spec.get("min_pool", 8)
                cands = []
                best = []
                for window in windows:
                    pool = _sweep(clip_edit, sources, window,
                                  int(spec.get("top", 8)))
                    fresh = [c for c in pool
                             if _clip_key(c["url"]) not in posted_keys]
                    varied = [c for c in fresh
                              if streamer_counts[c["channel"]] < per_streamer
                              and not _same_event(c["title"])]
                    if varied:
                        fresh = varied
                    elif fresh:
                        print("::warning::variety rules exhausted the pool "
                              "— allowing repeats", flush=True)
                    cands = [c for c in fresh
                             if c["views"] == 0 or c["views"] >= min_v]
                    if not cands:
                        cands = [c for c in fresh if c["views"] >= floor]
                        if cands:
                            print(f"::warning::thin day — relaxed min_views "
                                  f"{min_v} -> floor {floor}", flush=True)
                    if len(cands) > len(best):
                        best = cands
                    if len(best) >= min_pool or window == windows[-1]:
                        break
                    print(f"::warning::window {window}: only {len(best)} "
                          f"postable clip(s) (<{min_pool}) — widening",
                          flush=True)
                cands = best
                # THE INTERNET'S PICKS JOIN THE POOL, any streamer
                # (`_proven_pool`). Same never-repeat and variety rules; no
                # view floor (a clip strangers upvoted has proved more than
                # a view count can).
                if spec.get("proven_pool", True):
                    _have = {c["url"] for c in cands}
                    # a chart clip from a streamer nobody searches for is
                    # dead on a SEARCH channel (11-06..11-10: Divvity,
                    # Maya, Jakenbake, Stableronaldo 0-3 views each), so a
                    # category chart only adds streamers we follow
                    _followed = {str(h).lower() for hs in sources.values()
                                 for h in (hs or [])}
                    for c in _proven_pool(clip_edit, spec):
                        if (c.get("proven_by") not in
                                ("r/LivestreamFail", "favored game")
                                and str(c["channel"]).lower()
                                not in _followed):
                            continue
                        if (c["url"] not in _have
                                and _clip_key(c["url"]) not in posted_keys
                                and streamer_counts[c["channel"]]
                                < per_streamer
                                and not _same_event(c["title"])):
                            cands.append(c)
                            _have.add(c["url"])
                cands.sort(key=lambda c: -c["views"])
                if not cands:
                    raise RuntimeError("no fresh clip across the allowlist")
                # THIN-DAY VOD MINING (2026-07-31): clip discovery only
                # ever sees what a human chose to clip. When even the
                # widened window comes up short, mine the VOD NEIGHBOURHOOD
                # of the anchors we do have — the moment a clipper missed
                # is very often 90s after the one they caught. One bounded
                # extra download per anchor; each mined moment is extracted
                # as a short mp4 so whisper, the content gate, render and
                # QA all treat it exactly like a normal clip. It earns its
                # slot on the same transcript bar as anything else.
                if len(cands) < min_pool:
                    try:
                        from funnel import vod_miner
                        anchors = [c for c in cands[:3]
                                   if c.get("video_id")
                                   and c.get("vod_offset") is not None]
                        mined = []
                        for a in anchors:
                            mined += vod_miner.maybe_mine(a, work)
                            if len(cands) + len(mined) >= min_pool:
                                break
                        if mined:
                            print(f"::warning::[vodmine] thin pool "
                                  f"({len(cands)}<{min_pool}) — mined "
                                  f"{len(mined)} unclipped moment(s) from "
                                  f"{len(anchors)} anchor(s)", flush=True)
                            cands += mined
                        else:
                            print(f"[vodmine] thin pool ({len(cands)}<"
                                  f"{min_pool}) but mining returned nothing "
                                  f"from {len(anchors)} anchor(s)",
                                  flush=True)
                    except ImportError:
                        pass
                else:
                    # say so explicitly: "did mining run?" was otherwise
                    # unanswerable from the log, and a supply feature that
                    # silently never fires looks identical to one that
                    # fires and finds nothing.
                    print(f"[vodmine] pool is healthy ({len(cands)}>="
                          f"{min_pool}) — not mining", flush=True)
                # VELOCITY-FIRST SHORTLIST (diagnosis #4): the viral/feed
                # signal is views/HOUR, not raw views. The old code shortlisted
                # the top 8 by raw views and only THEN measured velocity within
                # them — so a clip climbing fast from a lower view count (the
                # exact thing the Shorts feed rewards) was buried before it
                # could compete. Now probe age across a WIDE pool (top
                # `age_probe` by views: helix carries age for free, yt-dlp costs
                # one metadata call each so it's capped), score everything by
                # velocity, and only then take the top 8 into banger scoring.
                core = set(spec.get("core", []))
                # softened from the old hard 0.45: a non-core streamer's clip
                # is a mild deprioritization, not a near-veto — feed reach comes
                # from broad-appeal MOMENTS, not just our proven search names.
                non_core = float(spec.get("non_core_penalty", 0.75))
                age_probe = int(spec.get("age_probe", 20))

                # a moment the internet upvoted goes ahead of one a fan
                # clipped: the feed rewards what strangers already loved
                proven_boost = float(spec.get("proven_boost", 4.0))

                favor_boost = float(spec.get("favor_boost", 3.0))
                _fav_ids = {clip_edit.game_id(n) for n in
                            spec.get("favor_games", FAVOR_GAMES)} - {None}

                def _fit(ch, c=None):
                    if c is not None and _favored(c, _fav_ids):
                        boost = favor_boost
                        if c.get("proven_by") == "r/LivestreamFail":
                            boost *= proven_boost
                        return boost
                    if c is not None and c.get("proven_by"):
                        if c["proven_by"] == "r/LivestreamFail":
                            return proven_boost
                    return 1.0 if not core or ch in core else non_core
                for c in cands[:age_probe]:
                    # helix candidates carry exact age; yt-dlp ones probe
                    age = c.get("age_h") or clip_edit.fetch_age_hours(c["url"])
                    c["age_true_h"] = age
                    if c.get("proven_by") == "r/LivestreamFail":
                        # an upvoted clip is days or weeks old by the time
                        # Reddit has voted on it; dividing its views by that
                        # age buried every one of them under today's chart
                        # (11-06: 22 in the pool, none in the top 5). Its
                        # proof is the vote, so it is measured as if a day old
                        age = min(age or 24.0, 24.0)
                    c["vph"] = c["views"] / max(age, 0.5) if age else \
                        c["views"] / 24.0
                    c["score"] = c["vph"] * _fit(c["channel"], c)
                    # POST IT FIRST (operator, 2026-11-14: "the sports clips
                    # have to be the same everybody else is posting, why do
                    # those get views and these don't?"). Retention is the
                    # same on both channels (68% vs 74%), so viewers who see
                    # our clips watch them; YouTube just rarely shows them in
                    # the feed. A Twitch clip days old has already been
                    # uploaded by dozens of clipper channels and the feed
                    # serves the first copy; a sports post is days ahead of
                    # YouTube. So a clip older than `fresh_h` ranks far down.
                    _true = c["age_true_h"]
                    if _true and _true > float(spec.get("fresh_h", 48)):
                        c["score"] *= float(spec.get("stale_factor", 0.3))
                    c["score"] *= _unsaturated(c, spec)
                # candidates past the probe window keep a raw-view proxy (age
                # unknown -> assume ~24h) so a thin day can still surface them,
                # but a measured fast-climber always outranks the proxy.
                for c in cands[age_probe:]:
                    c["vph"] = c["views"] / 24.0
                    c["score"] = c["vph"] * _fit(c["channel"], c)
                    c["score"] *= _unsaturated(c, spec)
                cands.sort(key=lambda c: -c["score"])
                shortlist = cands[:8]
                # BANGER PRE-SCORER (playbook §banger): velocity says a clip
                # is spreading, not that a stranger will watch it to the end.
                # The brain reads the titles and rates shareability 0-1; we
                # blend it multiplicatively so a genuinely funny/shocking clip
                # can beat a boring viral one, obvious duds (giveaway/subathon
                # spam, sponsor reads, "just chatting") get buried, and an
                # unknown/garbage title stays neutral (0.5) instead of killed.
                # Cached run-wide; pure-velocity fallback when the brain is
                # unreachable (returns {}), so a token outage never blocks a
                # post.
                to_score = [c for c in shortlist
                            if c["url"] not in _BANGER_CACHE]
                if to_score:
                    try:
                        _BANGER_CACHE.update(author.rank_clips(to_score))
                    except Exception as e:  # noqa: BLE001
                        print(f"::warning::[banger] rank failed ({e}) — "
                              "velocity only", flush=True)
                # LEARNED PRIOR (feedback loop): nudge by how this streamer's
                # clips have actually retained on OUR channel, not just how
                # they spread on Twitch. Neutral (1.0) until analytics_third
                # accrues data, so a cold start runs pure velocity+banger.
                prior = _learned_prior()
                for c in shortlist:
                    c["banger"], c["banger_why"] = \
                        _BANGER_CACHE.get(c["url"], (0.5, ""))
                    if c.get("mined"):
                        # A MINED MOMENT HAS NO TITLE — nobody wrote one,
                        # that is the whole point. Handing `title=''` to a
                        # title judge puts it in the low band by
                        # construction, so the candidates we mine precisely
                        # BECAUSE the day is thin were structurally
                        # disadvantaged by a judge with nothing to read.
                        # Park them at neutral and let the transcript +
                        # vision gate downstream — which CAN see them — be
                        # the one that decides.
                        c["banger"] = max(c["banger"], 0.5)
                        c["banger_why"] = "mined moment — no title to judge"
                    # 0.25 floor: even a low-banger clip keeps a quarter of its
                    # velocity weight, so the brain deprioritizes but never
                    # single-handedly vetoes a hugely viral clip.
                    c["score"] = c["score"] * (0.25 + 0.75 * c["banger"])
                    c["prior"] = prior.get(str(c["channel"]).lower(), 1.0)
                    c["score"] = c["score"] * c["prior"]
                shortlist.sort(key=lambda c: -c["score"])
                for c in shortlist[:5]:
                    print(f"[pick] {c['channel']:>14} {c['views']:>7}v "
                          f"{c['vph']:>8.0f}v/h b={c['banger']:.2f} "
                          f"p={c['prior']:.2f} score={c['score']:>7.0f} "
                          f"{c['title'][:38]!r} {c.get('banger_why','')!r}"
                          f"{' [' + c['proven_by'] + ']' if c.get('proven_by') else ''}",
                          flush=True)
                # QUALITY FLOOR (post fewer > post duds): the banger scorer
                # explicitly buckets giveaway / subathon / sponsor / insider /
                # "just chatting" clips into the LOW band (<0.35). On a starved
                # day those can be all that's left — but a b=0.20 "insider WoW"
                # clip should never ship (live incident 2026-07-13). Skip the
                # slot: three good clips beat five with two duds, and an empty
                # slot beats a bad upload. Unknown/garbage titles sit at 0.5
                # and still pass — a bad title often hides a great clip.
                min_banger = spec.get("min_banger", 0.50)
                postable = [c for c in shortlist if c["banger"] >= min_banger]
                if not postable:
                    best_b = max((c["banger"] for c in shortlist), default=0.0)
                    # ESCALATE, DON'T GIVE UP (2026-07-31). An empty slot is
                    # a failure this used to report as success. Worse, the
                    # banger score judges the clipper's TWITCH TITLE, not the
                    # clip — the day's rejects read 'sadge' -> "vague emote
                    # reaction" and 'foams' -> "vague title, no discernible
                    # payoff". Those are verdicts on a one-word title, and we
                    # were binning the clip without ever downloading or
                    # transcribing it.
                    #
                    # A STRICTER judge already sits downstream: the content
                    # gate re-scores on the real transcript at 0.70. So when
                    # nothing clears the title floor, hand the best material
                    # to that judge instead of skipping. If it rejects, the
                    # slot's existing retry blocklists the clip and tries the
                    # next candidate. The bar goes UP (0.70 transcript vs
                    # 0.50 title) and the evidence gets better — this is more
                    # work, not a weaker gate.
                    rescue_floor = float(spec.get("rescue_floor", 0.25))
                    rescue = [c for c in shortlist
                              if c["banger"] >= rescue_floor]
                    if not rescue:
                        # everything is transparent spam (giveaway/subathon/
                        # sponsor bait sits <0.25) — a transcript pass on
                        # that is wasted runner time, not a missed video.
                        _judge("selection", verdict="skip",
                               why=f"best title score {best_b:.2f} < hard "
                                   f"floor {rescue_floor} across "
                                   f"{len(shortlist)} candidates")
                        raise _SkipSlot(
                            f"quality floor: best banger {best_b:.2f} < "
                            f"{rescue_floor} (hard floor) across "
                            f"{len(shortlist)} candidates — nothing worth "
                            "transcribing")
                    print(f"::warning::[rescue] nothing clears the title "
                          f"floor ({best_b:.2f} < {min_banger}) — escalating "
                          f"{len(rescue)} candidate(s) to the TRANSCRIPT "
                          f"judge rather than skipping the slot", flush=True)
                    _judge("selection", verdict="rescue",
                           why=f"best title score {best_b:.2f} < "
                               f"{min_banger}; escalated to the transcript "
                               f"judge (bar 0.70) instead of skipping")
                    postable = rescue
                pick = postable[0]
                # FINAL DEDUPE GUARD (never post the same clip twice): the
                # shortlist was already filtered by posted_keys, so this only
                # fires if a future refactor lets a posted clip slip through —
                # a loud, cheap backstop on the channel's core law.
                if _clip_key(pick["url"]) in posted_keys:
                    raise _SkipSlot(
                        f"dedupe guard: {_clip_key(pick['url'])} already "
                        "posted — refusing a duplicate")
                # what the ranking brain thought of the clip we CHOSE. A
                # 0.5 with no reason is the can't-score default — i.e. the
                # pick was made on raw velocity, blind. Recording it makes
                # a blindly-ranked slate visible after the fact.
                _judge("banger", score=pick.get("banger"),
                       why=pick.get("banger_why"),
                       blind=(not pick.get("banger_why")
                              and pick.get("banger") == 0.5))
                if pick.get("mined"):
                    # already extracted by the miner — no download, and no
                    # clipper title (the brain authors one from what's said)
                    info = {"path": pick["path"], "url": pick["url"],
                            "views": pick.get("views", 0),
                            "title": pick.get("title", ""),
                            "clipper": pick.get("clipper", "vod-mined")}
                else:
                    info = clip_edit.download(pick["url"], work)
                platform, streamer = pick["platform"], pick["channel"]

            # PRE-FLIGHT (§16, cheap end): validate the source in ~2s before
            # whisper/author/render spend 100s+ on it. A bad source is
            # blocklisted exactly like a QA rejection so it can't re-eat
            # slots this run or any future run.
            from third_capture import clip_qa
            pf = clip_qa.preflight(Path(REPO / info["path"])
                                   if not Path(info["path"]).is_absolute()
                                   else Path(info["path"]))
            if pf:
                # blocklist by CLIP KEY (not slug) so a slot's retries each
                # exclude a distinct failed clip instead of overwriting.
                _blocklist(log, f"rejected-{_clip_key(info['url']) or slug}", {
                    "source_url": info["url"], "streamer": streamer,
                    "title": info["title"], "qa_rejected": True,
                    "rejected_by": "preflight",
                    "rejected_why": "; ".join(pf)[:300],
                    "ts": datetime.now(timezone.utc).isoformat(),
                })
                raise RuntimeError("preflight: " + "; ".join(pf)[:180])

            # transcribe once, then let the Groq author write the
            # packaging from what's actually said in the clip
            wmodel = spec.get("whisper_model", "small")
            has_cut = spec.get("start") or spec.get("end")
            words = None if has_cut else \
                clip_edit.transcribe_words(info["path"], wmodel)
            if words is not None:
                from third_capture import clip_memory
                _remember_clip(info["url"], channel=streamer,
                               said=clip_memory.said_from_words(words))
            meta = None
            if words is not None:
                try:
                    clip_dur = float(subprocess.check_output(
                        ["ffprobe", "-v", "quiet", "-show_entries",
                         "format=duration", "-of", "csv=p=0",
                         str(info["path"])], text=True, timeout=30).strip())
                except Exception:  # noqa: BLE001
                    clip_dur = words[-1]["e"] if words else 0.0
                _cap = pkg.get("capture") or {}
                _known = [ch for chans in (_cap.get("sources") or {
                    "twitch": _cap.get("channels", [])}).values()
                    for ch in chans]
                _search = _search_guidance(streamer, _known)
                # Doctor 0aa9d12e55a8: tag the title arm so 72h search
                # views can be compared -- "search" = the author was told
                # the real queries, "control" = it was not (no queries for
                # this streamer / search share too low).
                title_arm = "search" if _search else "control"
                meta = author.author_package(
                    streamer, info["title"],
                    " ".join(w["w"] for w in words), info["views"],
                    words=words, clip_dur=clip_dur,
                    guidance=_opening_guidance(),
                    search=_search)
            hook = (meta or {}).get("hook") or pkg.get("hook", "")
            # "unknown", never "chaos" -- a failed/absent author call is not
            # a confirmed chaos classification (doctor finding 2127c6395c2c).
            series = (meta or {}).get("series", "unknown")

            # CONTENT-AWARE QUALITY GATE (reviewer rail #5, second stage):
            # the shortlist floor judged a TITLE; now the transcript exists,
            # re-score with what's actually said — a lying title gets
            # caught here, a great clip behind a garbage title gets
            # confirmed. Playbook-aligned floor (post at ~0.70+). Fails
            # OPEN: no transcript, no brain, or no score for this clip
            # never blocks a post — this gate only acts on real evidence.
            # `words is not None` — NOT `if words`. transcribe_words drops
            # segments over no_speech_prob 0.66 and words under 0.35
            # confidence, so a clip that is music, crowd noise, screaming
            # or pure physical comedy returns [] — falsy — and the ENTIRE
            # gate, contact sheet included, was skipped. The vision judge
            # built specifically to stop the transcript-only bias against
            # visual clips was itself gated behind having a transcript.
            # Worse, the clip then shipped with no content judgment at all
            # and _any_judgment() was satisfied by the title-based banger
            # score, so the unjudged backstop did not fire either. A
            # speechless clip is precisely the one that needs eyes.
            if words is not None:
                snip = " ".join(w["w"] for w in words[:40])
                # GIVE THE GATE EYES (2026-07-31). It judged `words[:40]`
                # and nothing else, and every rejection all day was about
                # TALK — "rambling chat talk", "vague ramble", "routine
                # gameplay narration". None mentioned anything visual,
                # because it could not see. On a clips channel that is a
                # systematic bias against the content that travels: a fail,
                # a reaction face, physical comedy all read as "rambling
                # chat" from the transcript alone. A contact sheet of the
                # SOURCE costs a couple of ffmpeg seconds and lets the same
                # rubric judge what actually happens.
                sheet = work / f"{slug}.content.jpg"
                try:
                    have_sheet = clip_qa.contact_sheet(
                        Path(info["path"]), sheet) is not None
                except Exception:  # noqa: BLE001
                    have_sheet = False
                cb, cwhy, saw = author.judge_content(
                    streamer, info["title"], snip,
                    sheet=str(sheet) if have_sheet else "",
                    views=info.get("views", 0))
                # ---- THE FLOOR IS GRADED, NOT A CLIFF -----------------
                # 2026-08-01: this gate rejected 17 of 17 clips and the
                # channel shipped one video, for the second day running.
                # The cause was arithmetic, not luck. The rubric anchors
                # HIGH at 0.8-1.0 and MEDIUM at 0.4-0.6 — it has NO anchor
                # between 0.6 and 0.8, so it never emits a score there.
                # min_banger_content was 0.70: parked in a dead zone of its
                # own scale. Across every score ever recorded (n=18) the
                # maximum was 0.55 and the median 0.20. A threshold above
                # the judge's entire achievable range is not a quality bar,
                # it is an off switch, and it had been off since the gate
                # went in.
                #
                # The answer is NOT to drop the bar to whatever ships (that
                # is how you post garbage). It is to keep REACHING for a
                # great clip and stop letting the slot die empty when a
                # decent one was right there. So:
                #   attempt 1  -> the full aspirational bar
                #   attempt 2  -> the middle of the rubric's MEDIUM band
                #   final      -> the hard floor: the rubric's own
                #                 AUTOMATIC-REJECT line and nothing lower
                # Below the hard floor is the stuff the rubric itself names
                # as auto-reject — sponsor reads, menu/setup talk, routine
                # gameplay, insider chat. Those are refused on EVERY
                # attempt and always will be. Today that line alone would
                # have refused 11 of 17 while letting 4 real clips post.
                content_floor = float(spec.get("min_banger_content", 0.70))
                hard = float(spec.get("content_hard_floor", 0.35))
                hard = min(hard, content_floor)
                ladder = [content_floor,
                          (content_floor + hard) / 2.0,
                          hard]
                eff_floor = ladder[min(attempt, len(ladder)) - 1]
                if eff_floor < content_floor:
                    print(f"[content] attempt {attempt}: bar relaxed "
                          f"{content_floor:.2f} -> {eff_floor:.2f} (never "
                          f"below the auto-reject line {hard:.2f}) — an "
                          f"empty slot is not better than a decent clip",
                          flush=True)
                _judge("content", score=cb, why=cwhy, floor=eff_floor,
                       aspirational=content_floor, attempt=attempt,
                       saw_frames=saw,
                       verdict=("unavailable" if cb is None else
                                "reject" if cb < eff_floor else "pass"))
                if cb is not None and cb < eff_floor:
                    # Only a clip under the HARD floor earns a permanent
                    # blocklist entry — that list is for genuinely bad
                    # clips. One that merely missed today's higher bar is
                    # passed over for this run and stays eligible later;
                    # banning it forever is how a thin day compounds.
                    if cb < hard:
                        _blocklist(
                            log,
                            f"rejected-{_clip_key(info['url']) or slug}", {
                                "source_url": info["url"],
                                "streamer": streamer,
                                "title": info["title"], "qa_rejected": True,
                                # WHY it was rejected, not just THAT it was
                                # — the blocklist entry is the durable
                                # record a human or a later brain reads.
                                "rejected_by": "content gate",
                                "rejected_why":
                                    f"{cb:.2f} < {hard} "
                                    f"({cwhy or 'no reason given'})"[:180],
                                "ts": datetime.now(timezone.utc).isoformat(),
                            })
                    else:
                        _RUN_EXCLUDE[_clip_key(info["url"])] = cb
                        print(f"[content] {cb:.2f} clears the auto-reject "
                              f"line but misses this attempt's "
                              f"{eff_floor:.2f} — passed over for this run, "
                              f"NOT blocklisted", flush=True)
                    raise RuntimeError(
                        f"content gate: transcript-aware score {cb:.2f} < "
                        f"{eff_floor} ({cwhy or 'no reason'})")
                # A RESCUED clip (one that failed the title floor and was
                # escalated here) fails CLOSED. Normally this gate fails
                # open so a flaky brain never costs a good clip — but a
                # rescue has ALREADY been judged weak once, so an
                # unavailable transcript judge means nothing credible has
                # vouched for it. Shipping then is exactly the "post shit"
                # outcome the escalation exists to avoid. Retry the slot:
                # the next candidate may score, or the brain may recover.
                if cb is None and _JUDGES.get(
                        "selection", {}).get("verdict") == "rescue":
                    # BLOCKLIST BEFORE RAISING. The escalation's own
                    # promise is "the slot's existing retry blocklists the
                    # clip and tries the next candidate" — the score-too-low
                    # branch above does that; this one did not. So the
                    # retry re-entered process(), found posted_keys and the
                    # run-wide _BANGER_CACHE unchanged and the shortlist
                    # sort deterministic, and picked THE SAME CLIP: same
                    # download, same whisper pass, same two 240s CLI
                    # timeouts, three times over, and the slot ended empty
                    # anyway. Exactly when the brain is already unreachable
                    # and time is scarcest.
                    _blocklist(log,
                               f"rejected-{_clip_key(info['url']) or slug}", {
                                   "source_url": info["url"],
                                   "streamer": streamer,
                                   "title": info["title"],
                                   "qa_rejected": True,
                                   "rejected_by": "rescue fail-closed",
                                   "rejected_why":
                                       "weak title + no transcript judge "
                                       "reachable — nothing vouched for it",
                                   "ts": datetime.now(
                                       timezone.utc).isoformat(),
                               })
                    raise RuntimeError(
                        "rescue needs the transcript judge and it is "
                        "unavailable — a weak-title clip must EARN its slot, "
                        "retrying with another candidate")

            # DIRECTOR COMPLETENESS GATE (§9): if the brain judges the clip
            # starts mid-action with no context OR its payoff is cut off,
            # skip it — a confusing clip is worse than a lost slot. Blocklist
            # so it can't be re-picked (same as a QA rejection).
            _dangling = author.cut_off_mid_sentence(
                words, ((meta or {}).get("edit", {}).get("cut") or {})
                .get("end"), clip_dur) if words else None
            if _dangling or (meta
                             and meta.get("edit", {}).get("complete") is False):
                _why = _dangling or "clip incomplete (no setup / payoff cut off)"
                _blocklist(log, f"rejected-{_clip_key(info['url']) or slug}", {
                    "source_url": info["url"], "streamer": streamer,
                    "title": info["title"], "qa_rejected": True,
                    "rejected_by": "director",
                    "rejected_why": _why,
                    "ts": datetime.now(timezone.utc).isoformat(),
                })
                raise RuntimeError(f"director: {_why}")

            # Render + QA gate (playbook §16-18), with SELF-HEAL: if the
            # full auto-edit fails QA, re-render once as the plain simple
            # look and re-inspect — "a clean basic clip is better than an
            # ambitious broken clip" (§18). Only after the clean retry also
            # fails is the clip rejected (slug stays unposted; a different
            # clip competes next run).
            from third_capture import clip_qa
            auto_first = spec.get("auto_edit", True)
            # A/B arm for this slot: the montage "edit" render vs the current
            # "clip" render. Selection + packaging are identical either way.
            edit_mode = bool(pkg.get("edit_mode"))
            attempts = [True, False] if auto_first else [False]
            for auto_flag in attempts:
                # THE HARD EDIT (operator, 2026-12-14: "change from a clip
                # channel to an edit channel"): one moment kept whole,
                # edited around the joke. The registry says whether this
                # run makes them; when it cannot be made (no brain, no
                # face beside something to look at) the clip is cut as
                # ever, and the row says which it got.
                led = None
                if auto_flag and channel_registry.hard_edit_now(
                        "third", dry_run):
                    from third_capture import hard_edit
                    led = hard_edit.make(
                        info["path"], out_mp4, streamer=streamer,
                        title=info.get("title") or "", words=words or [],
                        credit=clip_edit.credit_label(platform, streamer),
                        work=Path(out_mp4).parent,
                        start=float(spec.get("start", 0.0) or 0.0),
                        end=float(spec.get("end", 0.0) or 0.0))
                if led is None:
                  led = clip_edit.edit(
                    info["path"], out_mp4,
                    credit=clip_edit.credit_label(platform, streamer),
                    hook=hook, words=words,
                    start=spec.get("start", 0.0), end=spec.get("end", 0.0),
                    whisper_model=wmodel,
                    auto=auto_flag, series=series,
                    direct=(meta or {}).get("edit"),
                    edit_mode=edit_mode,
                    when=(time.time() - float(pick["age_h"]) * 3600
                          if pick.get("age_h") else None))
                if meta:
                    _judge("title", source="authored", title=meta["title"])
                    led["authored_title"] = meta["title"]
                    led["authored_tags"] = meta["hashtags"]
                    led["authored_caption"] = author.scrub_text(
                        meta.get("caption", ""))
                    led["authored_cta"] = author.scrub_text(
                        meta.get("cta", ""))
                    led["series"] = meta.get("series", "unknown")
                led["source_url"] = info["url"]
                led["source_views"] = info["views"]
                # The raw Twitch clip title is the fallback the public title,
                # description, and posted-log all reach for when authoring is
                # rejected — and it's streamer-authored text we don't control.
                # Sanitise it HERE, at the one place it enters the ledger, so
                # an unsafe raw title can NEVER reach any public surface (live
                # incident: "Silky Calls Him Gay" shipped via this path).
                # safe_title alone only blocks UNSAFE text — it happily passed
                # "WWWW" and "w max" through as public titles on 2026-07-29.
                # fallback_title adds the quality floor, using the transcript
                # (what was actually said) when the clipper's title is noise.
                led["clip_title"] = author.fallback_title(
                    streamer, info["title"],
                    " ".join(w["w"] for w in (words or [])))
                if not (meta or {}).get("title"):
                    # authoring produced nothing — say which floor tier the
                    # public title came from, so a generic batch is legible
                    # in the record instead of looking intentional
                    _judge("title", source="floor",
                           title=led["clip_title"], raw=info["title"],
                           kept_raw=(led["clip_title"] == author.safe_title(
                               info["title"], streamer)))
                led["clipper"] = info["clipper"]
                led["streamer"] = streamer
                led["platform"] = platform
                led["self_healed"] = (auto_first and not auto_flag)
                # A/B tag — ASSIGNMENT vs ACTUAL OUTPUT. `experiment_arm` is
                # what the slot was assigned; `structure` is what actually
                # rendered. A self-healed slot ships the SIMPLE render even
                # though edit_mode was on — labelling that "edit" corrupts the
                # comparison, so it becomes "simple_fallback".
                led["experiment_arm"] = "edit" if edit_mode else "clip"
                led["title_arm"] = locals().get("title_arm") or "control"
                led["structure"] = (
                    "simple_fallback" if led["self_healed"]
                    else "edit" if (edit_mode and led.get("auto_edit"))
                    else "clip")
                qa = clip_qa.review(out_mp4, led, work)
                led["qa"] = {k: qa[k] for k in
                             ("verdict", "problems", "vision")}
                # Split the two critics apart: the free mechanical engine
                # and the paid vision judge fail for very different reasons
                # and deserve separate verdicts in the record.
                _judge("render_qa", verdict=qa["verdict"],
                       problems=[p for p in qa["problems"]
                                 if not p.startswith("vision:")])
                _vis = qa.get("vision")
                _judge("vision",
                       verdict=("unavailable" if not _vis else
                                "pass" if _vis.get("publish") else "reject"),
                       confidence=(_vis or {}).get("confidence"),
                       problems=(_vis or {}).get("problems"))
                ledger_path = work / f"{slug}.ledger.json"
                ledger_path.write_text(json.dumps(led, indent=2) + "\n")
                if qa["verdict"] != "fail":
                    break
                if auto_flag and not self_heal_differs(led):
                    # THE SIMPLE RENDER IS THIS SAME PICTURE (2026-11-11..13:
                    # 12 self-heals, 10 rejected again for the thin strip
                    # the first render was rejected for). auto=False only
                    # turns the shot plan off; when the shot plan had
                    # already fallen back to the blur fill there is nothing
                    # to turn off, and a second render is minutes of ffmpeg
                    # and a second vision call to ask the same judge the
                    # same question until it says yes. The clip is refused
                    # on the first verdict, and the record says why.
                    _judge("self_heal", verdict="skipped",
                           why="the first render was already the blur "
                               "fill; the simple render is the same "
                               "picture")
                    print(f"::warning::[qa] {slug} failed "
                          f"({'; '.join(qa['problems'])[:140]}) — not "
                          "self-healing: the simple render is the same "
                          "blur fill", flush=True)
                    break
                if auto_flag:
                    # keep the edit render's verdict: the self-heal's
                    # overwrites render_qa/vision, and without this the
                    # record never said why the shot-planned cut failed
                    _judge("first_render",
                           reframe=led.get("reframe"),
                           layout=(led.get("shot_plan") or {}).get("layout"),
                           problems=qa["problems"])
                    print(f"::warning::[qa] {slug} failed "
                          f"({'; '.join(qa['problems'])[:140]}) — "
                          "self-healing with the simple render", flush=True)
            result["render_level"] = led.get("render_level")
            result["layout"] = (led.get("shot_plan") or {}).get("layout")
            result["self_healed"] = led["self_healed"]
            result["experiment_arm"] = led.get("experiment_arm", "clip")
            result["structure"] = led.get("structure", "clip")
            if qa["verdict"] == "fail":
                result["qa"] = led["qa"]
                result["video_path"] = str(out_mp4.relative_to(REPO))
                result["ledger"] = str(ledger_path.relative_to(REPO))
                # BLOCKLIST the broken clip: without this, the next slot
                # re-picks the exact same clip and breaks the same way
                # (live incident: one 2s clip ate four slots back to back).
                # Rides log["posted"] so posted_keys excludes it for the
                # rest of this run and — once any later slot saves the log
                # — for every future run too.
                _blocklist(log, f"rejected-{_clip_key(led['source_url']) or slug}", {
                    "source_url": led["source_url"],
                    "streamer": led["streamer"],
                    "title": (led.get("authored_title")
                              or led["clip_title"]),
                    "qa_rejected": True,
                    "rejected_by": "qa",
                    "rejected_why": "; ".join(qa["problems"])[:300],
                    "ts": datetime.now(timezone.utc).isoformat(),
                })
                raise RuntimeError(
                    "qa_rejected: " + "; ".join(qa["problems"])[:200])
        elif pkg["capture"]["kind"] == "sim":
            from third_capture import sim_video
            led = sim_video.compose_sim(pkg, out_mp4)
            ledger_path = work / f"{slug}.ledger.json"
            ledger_path.write_text(json.dumps(led, indent=2) + "\n")
        else:
            ledger_path = run_capture(pkg, work)
            led = json.loads(ledger_path.read_text())
            if pkg_path is None:
                raise RuntimeError("cli/sim packages must exist on disk")
            composer.compose(pkg_path, ledger_path, out_mp4)
        result["video_path"] = str(out_mp4.relative_to(REPO))
        result["ledger"] = str(ledger_path.relative_to(REPO))
        # UNJUDGED GATE (2026-07-30): every CONTENT quality gate in this
        # pipeline fails OPEN when its judge is unreachable, and on that
        # date all three were down at once, so three clips shipped that
        # nothing had judged:
        #   1. selection floor — the can't-score default is 0.5 and
        #      min_banger is 0.5, so `banger >= min_banger` is True by
        #      exactly zero margin: a blind run always clears the floor.
        #   2. content gate — `if cb is not None and cb < floor` skips
        #      entirely when the brain returns nothing.
        #   3. vision critic — `bool(vision and not vision["publish"])` is
        #      False when vision is None.
        # Each fail-open is defensible alone (never lose a good clip to a
        # flaky brain). Together they mean a clip can reach the channel
        # with ZERO content judgment behind it. This is the backstop: if
        # not one judge could evaluate it, don't publish it. A single
        # working judge is enough to ship — this only fires when the slate
        # would otherwise be chosen on raw view count alone.
        # Skip (not error): retrying would just fetch another unjudged clip.
        if led.get("kind") == "twitch_clip" and not _any_judgment():
            raise _SkipSlot(
                "unjudged: no content judge could evaluate this clip "
                "(ranker blind, content gate and vision both unavailable) "
                "— refusing to publish on view count alone")
        # Final safety choke: no matter which path produced it (authored,
        # raw fallback, sim/cli template), the public title is scrubbed one
        # last time before it can reach an uploader.
        title = author.safe_title(
            pkg["title"].format(**_fmt_from_ledger(led)),
            led.get("streamer", ""))[:100]
        result["title"] = title
        if dry_run:
            result.update(ok=True, video_url="(dry-run)")
            if led.get("kind") == "twitch_clip":
                # in-memory only (never saved): keeps the next package in
                # this run from re-picking the clip, streamer, or event
                log["posted"][slug] = {
                    "source_url": led["source_url"],
                    "streamer": led["streamer"],
                    "title": led.get("authored_title") or led["clip_title"],
                    "ts": datetime.now(timezone.utc).isoformat(),
                }
            elif led.get("kind") == "story":
                # same in-memory guard for stories: a second story slot in
                # this run must not rebuild the exact same arc
                log["posted"][slug] = {
                    "story_key": led.get("story_key"),
                    "streamer": led.get("streamer"),
                    "title": led.get("authored_title", ""),
                    "ts": datetime.now(timezone.utc).isoformat(),
                }
        else:
            from shared.uploaders import YouTubeUploader
            description = _description(pkg, led)
            # every language: extended locale set (clipper content is
            # visual-first, so localized metadata travels worldwide)
            localizations = None
            try:
                from shared.localize import translate_metadata, ALL_LANGS
                localizations = translate_metadata(title, description,
                                                   langs=ALL_LANGS)
            except Exception as e:  # noqa: BLE001
                print(f"[localize] extended set skipped: {e}", flush=True)
            # ---- CLAIM THE SLOT BEFORE SENDING BYTES ------------------
            # The resumable upload can commit on YouTube's side and THEN
            # fail (dropped connection, transient 5xx on the last chunk).
            # The exception used to unwind past log["posted"][slug] and
            # _save_log, so the video existed and NOTHING recorded it —
            # and main() then retried the slot, re-ranked the identical
            # candidate board, and uploaded the same clip a second time to
            # the same publish_at. The FINAL DEDUPE GUARD could not help:
            # it reads posted_keys, which never learned about upload #1.
            #
            # So persist an in-flight claim FIRST. If the upload dies for
            # any reason the claim survives, posted_keys excludes the clip
            # key, and the retry picks something else. Worst case we lose
            # one clip; the alternative is two videos on the channel from
            # one slot, which is the one failure this log exists to stop.
            _claim = {
                "pending": True,
                "source_url": led.get("source_url", ""),
                "story_key": led.get("story_key"),
                "streamer": led.get("streamer", ""),
                "title": title,
                "kind": led.get("kind", "cli"),
                "ts": datetime.now(timezone.utc).isoformat(),
                "note": "upload started; entry is upgraded on success and "
                        "left pending if the upload died mid-flight",
            }
            log["posted"][slug] = _claim
            _save_log(log)
            _checkpoint_log("claim upload slot")
            # publish_at was computed at run START with only a 30-minute
            # lead on slot 0, then frozen. Everything between then and here
            # — discovery over 66 handles, VOD mining, download, whisper,
            # authoring, the vision gate, the render, QA, up to 3 retries,
            # and on a story slot six more downloads and whisper passes —
            # can easily eat 30 minutes. A past publishAt with
            # privacyStatus=private is either a hard API rejection after
            # the full render is paid for, or a video that sits private
            # and NEVER GOES LIVE while the posted log records a URL that
            # says it shipped. Both are invisible. Clamp at send time.
            publish_at = _clamp_publish_at(publish_at)
            try:
                up = YouTubeUploader(channel="third").upload(
                    file_path=out_mp4, title=title,
                    description=description,
                    tags=_yt_tags(pkg, led),
                    publish_at=publish_at,
                    localizations=localizations,
                    # Real Twitch footage, no AI voice or imagery: no label.
                    synthetic_media=False,
                )
            except Exception:
                print(f"::warning::[upload] {slug} failed mid-flight — the "
                      f"pending claim STAYS in the posted log. If the video "
                      f"did land on YouTube it is now deduped; if it did "
                      f"not, this clip is retired rather than risked twice.",
                      flush=True)
                raise
            result.update(ok=True, video_url=getattr(up, "url", str(up)))
            # ADDITIVE REACH: same clip → TikTok FYP (+ Reels if configured),
            # where a small channel can actually get distributed. Never breaks
            # the YouTube post.
            xposts = _crosspost(out_mp4, title, description,
                                _hashtags(pkg, led), publish_at=publish_at)
            if xposts:
                result["crossposts"] = xposts
            entry = {
                "url": result["video_url"], "title": title,
                "kind": led.get("kind", "cli"),
                "ts": datetime.now(timezone.utc).isoformat(),
                # SCHEDULED-ANALYTICS FIX: record BOTH the upload moment and
                # the scheduled go-live. fetch_analytics ages a video from its
                # real public publish time, never the upload stamp, so a clip
                # scheduled hours out is not mistaken for an old zero-view flop.
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "publish_at": publish_at,
            }
            if xposts:
                entry["crossposts"] = xposts
            if led.get("kind") == "twitch_clip":
                entry["source_url"] = led["source_url"]
                entry["streamer"] = led["streamer"]
                # Instrumentation for the retention feedback loop: record the
                # editorial choices so a later run can correlate opening style
                # against this video's measured early-retention curve.
                entry["series"] = led.get("series") or series
                entry["hook"] = hook
                # A/B: assigned arm + what ACTUALLY rendered (self-heal ships
                # the simple clip even under edit_mode → "simple_fallback").
                entry["experiment_arm"] = led.get("experiment_arm", "clip")
                entry["title_arm"] = led.get("title_arm", "control")
                entry["structure"] = led.get("structure", "clip")
                entry["actual_structure"] = led.get("structure", "clip")
                entry["self_healed"] = led.get("self_healed", False)
                entry["source_views"] = led.get("source_views")
                entry["banger"] = (locals().get("pick") or {}).get("banger")
                _cut = (meta or {}).get("edit", {}).get("cut")
                if _cut:
                    entry["cut"] = _cut
                    entry["director_cut"] = True
            elif led.get("kind") == "story":
                # NOTE: no `source_url` on a story entry — that's what keeps
                # member clips out of posted_keys, so a clip inside a
                # compilation stays legal for single-slot use (and vice
                # versa). The story's own never-repeat law rides story_key.
                entry["story_key"] = led.get("story_key")
                entry["member_keys"] = led.get("member_keys")
                entry["streamer"] = led.get("streamer")
                entry["who"] = led.get("who")
                # an extended clip rides the story ledger but is its own
                # format in the log and the analytics
                _fmt = led.get("series") or "story"
                entry["series"] = _fmt
                entry["experiment_arm"] = _fmt
                entry["structure"] = _fmt
                entry["actual_structure"] = _fmt
                entry["n_beats"] = led.get("n_beats")
                entry["story_structure"] = led.get("story_structure")
                entry["duration_s"] = led.get("duration_s")
                entry["narrative_score"] = led.get("narrative_score")
                entry["narrative_summary"] = led.get("narrative_summary")
                entry["revision_count"] = led.get("revision_count")
                entry["used_vod_expansion"] = led.get("used_vod_expansion")
                entry["used_narration"] = led.get("used_narration")
                entry["context_overlay_count"] = \
                    led.get("context_overlay_count")
                entry["replay_count"] = led.get("replay_count")
            elif "files" in led:
                entry["ledger_sha_input"] = \
                    led["files"]["input"]["sha256"][:16]
            log["posted"][slug] = entry
            _save_log(log)
    except _SkipSlot as e:
        # a deliberate "post nothing here" — NOT a failure and NOT a
        # blocklist (no specific bad clip; the whole slate was too weak).
        result.update(ok=False, skipped=str(e))
        print(f"[skip] {slug}: {e}", flush=True)
    except Exception as e:  # noqa: BLE001
        result["error"] = f"{type(e).__name__}: {e}"
    # Attach on BOTH paths: a rejected clip's verdicts are the interesting
    # ones, and they used to die with the CI log. Belt-and-braces — _judge
    # already coerces to JSON-safe primitives, and this runs OUTSIDE the
    # render's try, so it must not be able to raise either.
    try:
        if _JUDGES:
            result["judges"] = json.loads(json.dumps(_JUDGES, default=str))
    except Exception as e:  # noqa: BLE001
        print(f"[judges] not recorded for {slug}: {e}", flush=True)
    result["took_s"] = round(time.time() - t0, 1)
    return result


def _synthesize_fallback_packages(date: str) -> list[tuple[dict, None]]:
    """Build the day's slate when nothing was authored, sized from the
    registry's target_count('third') -- never from the template's own
    `count` field, which is stale drift, not a second authority (the
    2026-08-15 finding: template said 4, registry says 6, so a flawless
    fallback day topped out at 4/6 before a single quality rejection).

    Returns an empty list if there is no template to synthesize from.
    Raises channel_registry.RegistryError if the registry itself cannot be
    resolved -- refusing to guess a count is the fail-closed behavior this
    pipeline uses everywhere else the registry is the only authority.
    """
    template = PACKAGE_DIR / "default_clip.json"
    if not template.exists():
        return []
    base = json.loads(template.read_text())
    template_count = base.pop("count", None)
    n = channel_registry.target_count("third")
    if not n:
        raise channel_registry.RegistryError(
            "channel_registry target_count('third') resolved to 0 -- "
            "refusing to synthesize a fallback slate of size 0")
    if template_count is not None and int(template_count) != n:
        print(f"default_clip.json count={template_count} disagrees with "
              f"registry target_count('third')={n} -- registry wins, "
              f"template count is stale drift, not a second authority",
              flush=True)
    # A/B STRUCTURE SPLIT: `story_count` of the n daily slots try the
    # multi-clip STORY arm (auto-detected narrative arcs — the format
    # the deep dive says the feed actually rewards); the rest stay the
    # "clip" structure. A story slot that finds no genuine arc falls
    # back to a normal clip (event-driven, quality-gated — a forced
    # story on thin material is worse than none). Slots are chosen by
    # a DATE-SEEDED shuffle so the story arm isn't permanently
    # correlated with the same posting times (arm vs daypart
    # confound). `story_count` supersedes the earlier `edit_count`
    # montage arm, per the operator's call to replace it.
    import random as _rnd
    story_count = min(int(base.pop("story_count",
                                   base.pop("edit_count", 0))), n)
    if os.environ.get("THIRD_STORY_COUNT", "").strip().isdigit():
        # a look-preview dry run renders clips only (third.yml clips_only)
        story_count = min(int(os.environ["THIRD_STORY_COUNT"]), n)
    base.pop("edit_count", None)
    slots = list(range(1, n + 1))
    _rnd.Random(f"third-ab-{date}").shuffle(slots)
    story_slots = set(slots[:story_count])
    # EXTENDED CLIPS (operator, 2026-10-21): one popular moment with the
    # stream around it, cut by the director and held to measured checks
    # (`story_pick: audience`, third_capture/structure_check). Its own
    # slots after the story slots; a miss falls back to a clip like a
    # story slot does.
    extended_count = min(int(base.pop("extended_count", 0)),
                         n - len(story_slots))
    extended_slots = set(slots[story_count:story_count + extended_count])
    packages: list[tuple[dict, None]] = []
    for i in range(1, n + 1):
        pkg = json.loads(json.dumps(base))
        pkg["slug"] = f"clip-{date}-{i}"
        pkg["story_mode"] = i in story_slots or i in extended_slots
        if i in extended_slots:
            pkg["capture"]["story_pick"] = "audience"
        packages.append((pkg, None))
    print(f"no authored packages — synthesized {n} from registry target "
          f"({story_count} story-arm slots: "
          f"{sorted(s for s in story_slots if s <= n)}; "
          f"{extended_count} extended-clip slot(s): "
          f"{sorted(extended_slots)})")
    return packages


def _roundup_sample(pkg: dict, date: str, log: dict) -> dict | None:
    """One ROUNDUP from this week's clips, rendered beside the run's
    previews (`output/third/third_roundup-<date>.mp4`, which a dry run
    publishes to preview-renders). The registry's `roundup.state` is
    "sample": nothing here uploads, claims or touches the posted log.
    Never raises: a roundup that cannot be made costs the run nothing."""
    try:
        import time as _time

        from third_capture import clip_edit, roundup
        spec = pkg.get("capture") or {}
        sources = spec.get("sources") or {}
        pool = _sweep(clip_edit, sources, "7d", int(spec.get("top", 8)))
        posted = {_clip_key(v.get("source_url") or "")
                  for v in log.get("posted", {}).values()}
        now = _time.time()
        try:
            names = clip_edit.helix_game_names(
                [c.get("game_id") for c in pool])
        except Exception:  # noqa: BLE001
            names = {}
        try:
            from third_capture import clip_memory
            mem = clip_memory.load()
        except Exception:  # noqa: BLE001
            clip_memory, mem = None, {}
        seen, rows = set(), []
        for c in sorted(pool, key=lambda c: -int(c.get("views") or 0)):
            key = _clip_key(c["url"])
            if key in seen or key in posted:
                continue
            seen.add(key)
            rows.append({"url": c["url"], "streamer": c.get("channel"),
                         "title": c.get("title"), "views": c.get("views"),
                         "game": names.get(str(c.get("game_id") or ""), ""),
                         "evidence": (clip_memory.evidence(mem, c["url"])
                                      if clip_memory else ""),
                         "created": now - float(c.get("age_h") or 0) * 3600})
        rows = rows[:roundup.CATALOGUE_MAX]
        deep = None
        if clip_edit._helix_creds():
            have = {r["url"] for r in rows}
            more = [c for c in _sweep(clip_edit, sources, "7d",
                                      roundup.DEEP_TOP)
                    if c["url"] not in have
                    and _clip_key(c["url"]) not in posted]
            try:
                gn = clip_edit.helix_game_names(
                    [c.get("game_id") for c in more])
            except Exception:  # noqa: BLE001
                gn = {}
            deep = list(rows) + [
                {"url": c["url"], "streamer": c.get("channel"),
                 "title": c.get("title"), "views": c.get("views"),
                 "game": gn.get(str(c.get("game_id") or ""), ""),
                 "created": now - float(c.get("age_h") or 0) * 3600}
                for c in more]
            print(f"[roundup] {len(deep)} clips to widen an event from",
                  flush=True)
        events = roundup.find(rows, now, deep)
        print(f"[roundup] {len(rows)} clips read, {len(events)} event(s) "
              f"proposed", flush=True)
        work = OUTPUT_DIR / "third" / "_roundup"

        def _fetch(clip, path):
            try:
                return clip_edit.download(clip["url"], work / "src",
                                          max_s=90)["path"]
            except Exception as e:  # noqa: BLE001
                print(f"[roundup] {clip['url']}: {type(e).__name__}",
                      flush=True)
                return None

        # A dry run makes up to `SAMPLES` roundups, each of a different
        # event (run 50788237459 made one, of a game the operator will
        # not watch a sample of, and there was nothing else to show).
        made = []
        for ev in events:
            tail = "" if not made else f"-{len(made) + 1}"
            out = OUTPUT_DIR / "third" / f"third_roundup-{date}{tail}.mp4"
            out.parent.mkdir(parents=True, exist_ok=True)
            led = roundup.make(ev, out, work / f"e{len(made) + 1}",
                               fetch=_fetch,
                               transcribe=clip_edit.transcribe_words)
            if led:
                (out.parent / f"roundup-{date}{tail}.ledger.json"
                 ).write_text(json.dumps(led, indent=2))
                made.append(led)
                if len(made) >= roundup.SAMPLES:
                    break
        return made[0] if made else None
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[roundup] sample failed ({type(e).__name__}: "
              f"{e})", flush=True)
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.now(timezone.utc)
                    .strftime("%Y%m%d"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-schedule", action="store_true",
                    help="publish immediately instead of next 17:00 UTC slot")
    args = ap.parse_args()

    # Loop health FIRST: say plainly whether each selection brain is alive or
    # dark before a single clip is picked, so a silently-dead data source is
    # impossible to miss in the run log.
    feedback = _feedback_status()

    day_dir = PACKAGE_DIR / args.date
    paths = sorted(day_dir.glob("*.json")) if day_dir.is_dir() else []
    packages: list[tuple[dict, Path | None]] = \
        [(json.loads(p.read_text()), p) for p in paths]
    if not packages:
        # self-sufficient cron: synthesize the day's slate from the
        # default template so no one has to author packages daily
        try:
            packages = _synthesize_fallback_packages(args.date)
        except channel_registry.RegistryError as exc:
            print(f"registry unusable, refusing to synthesize a fallback "
                  f"slate: {exc}", flush=True)
            return 1
        if not packages:
            print(f"no packages under {day_dir}")
            return 0
    # Slot cadence: with a higher daily count we tighten spacing so the extra
    # volume concentrates in US prime time (17:00 UTC = 1pm ET) instead of
    # spilling into dead overnight hours. 90 min × 8 slots ≈ 17:00→03:30 UTC.
    # The spacing is the registry's cadence.min_gap_hours (1.5h) — the same
    # gap every channel's uploads are held to (shared/post_spacing).
    from shared import post_spacing
    slot_gap = post_spacing.min_gap("third")
    log = _load_log()
    publish_base = None
    if not args.no_schedule and not args.dry_run:
        now = datetime.now(timezone.utc)
        publish_base = now.replace(hour=17, minute=0, second=0,
                                   microsecond=0)
        # start at least 30 min out (roll forward a slot at a time if late)
        while publish_base < now + timedelta(minutes=30):
            publish_base += slot_gap
        # ...AND PAST EVERYTHING TODAY ALREADY CLAIMS.
        # `slot` restarts at 0 every run while publish_base is recomputed
        # from THIS run's clock, and an already-posted slug does not
        # advance `slot` — so the first UNPOSTED slot always got
        # publish_base + 0. Live example: the 13:01 run posts slot 1 at
        # 17:00Z; the 14:19 run recomputes publish_base = 17:00 (still
        # >= 14:49, no roll), skips the posted slot 1 without advancing,
        # and hands slot 2 publish_at = 17:00Z — an exact collision, two
        # Shorts live in the same minute. The workflow fires up to 4x a
        # day, so this is the normal configuration, not an edge case.
        _claimed = []
        for _v in log.get("posted", {}).values():
            _p = str(_v.get("publish_at") or "")
            if not _p:
                continue
            try:
                _dt = datetime.fromisoformat(_p.replace("Z", "+00:00"))
            except ValueError:
                continue
            if _dt.tzinfo is None:
                _dt = _dt.replace(tzinfo=timezone.utc)
            if _dt > now - timedelta(hours=6):
                _claimed.append(_dt)
        if _claimed:
            _hi = max(_claimed)
            while publish_base <= _hi:
                publish_base += slot_gap
            print(f"[schedule] a prior run already claimed up to "
                  f"{_hi.isoformat()} — this run starts at "
                  f"{publish_base.isoformat()}", flush=True)

    _audit_dupes(log)   # loud tripwire — surfaces any dup every run
    # uploaders.upload wants publish_at as an RFC3339 string, not datetime.
    # Slot index only advances for packages that will actually post, so
    # already-posted slugs don't leave gaps in the schedule.
    results, slot = [], 0
    # RESILIENCE: one bad clip must NEVER kill a slot. When a candidate fails
    # (preflight / render / QA), it's blocklisted (by clip key, so it can't be
    # re-picked) and the slot RETRIES — re-selecting the next-best fresh clip —
    # until one ships or we run dry. A deliberate skip (quality floor / dedupe
    # guard) is not a failure and does not retry. Failures fail fast (the dark
    # gate + preflight reject bad sources in ~2s), so retries are cheap.
    # 3 attempts now buy MORE than they used to: a slot whose shortlist
    # fails the title floor no longer skips instantly — it escalates each
    # candidate to the transcript judge, so these attempts get spent on
    # real inspection instead of going unused. Held at 3 deliberately: each
    # attempt costs a download + whisper pass (~90s) and the job's ceiling
    # is 120 min (a run died on that wall on 2026-07-25).
    # THE DAY IS PICKED IN TWO WAVES (registry cadence.waves, 2026-12-15).
    # One 11:10 UTC run picked all six and the last went live 13 hours
    # later: a clip from the night before, on a channel whose whole edge
    # is being early. The morning run fills its share; the 19:10 UTC run
    # picks the rest from that afternoon's streams. A dry run and a run
    # after the hour are not capped.
    wave_cap = None if args.dry_run else channel_registry.wave_cap("third")
    _day_slugs = {p["slug"] for p, _ in packages}

    def _posted_today() -> int:
        return sum(1 for s in _day_slugs if s in log["posted"])

    if channel_registry.roundup_now("third", args.dry_run):
        _roundup_sample(packages[0][0], args.date, log)

    for pkg, path in packages:
        if wave_cap is not None and pkg["slug"] not in log["posted"] \
                and _posted_today() >= wave_cap:
            print(f"[waves] {pkg['slug']} waits for the next wave "
                  f"({_posted_today()}/{wave_cap} of this wave posted)",
                  flush=True)
            results.append({"slug": pkg["slug"], "ok": False,
                            "skipped": "next wave"})
            continue
        # WALL-CLOCK DEADLINE. third.yml's ceiling is 120 minutes and a run
        # was killed on it (2026-07-25) — with three videos already live on
        # YouTube and the commit step never reached, so nothing in git knew
        # they existed. A cancelled job is the worst outcome available: no
        # stats, no verdicts, and a dedupe log that has to be reconstructed
        # from the channel. Stopping cleanly with three slots filled beats
        # being killed with three-and-a-bit. Skips, not errors, so the run
        # still exits 0 and the workflow still commits.
        if _deadline_passed():
            print(f"::warning::[budget] {_BUDGET_MIN} min elapsed — stopping "
                  f"before {pkg['slug']} so the run finishes cleanly instead "
                  f"of being killed at the job's 120-minute wall. Remaining "
                  f"slots go to the next run.", flush=True)
            results.append({"slug": pkg["slug"], "ok": False,
                            "skipped": "run budget reached"})
            continue
        # BRAIN-HEALTH GATE: on 2026-07-29 every rank/author/scene call
        # failed for ~90 min and the run still shipped 4 clips — picked by
        # raw view count (banger pinned at 0.5), no scene analysis, fallback
        # titles. Each per-call fallback degraded "gracefully"; nothing saw
        # the pattern. Once the brain is provably down (3+ tasks, zero
        # successes), stop filling slots: the remaining slugs stay unposted
        # and the next run (cron/chain) retries them when the brain is back.
        # Slots already shipped this run stay shipped and get committed.
        if author.brain_down() and not os.environ.get("THIRD_ALLOW_BLIND"):
            h = author.brain_health()
            print(f"::error::[brain] DOWN ({h['fail']} failed brain tasks, "
                  f"0 ok) — refusing to publish a blind slate. Remaining "
                  f"slots left for the next run. Set THIRD_ALLOW_BLIND=1 "
                  f"to override.", flush=True)
            results.append({"slug": pkg["slug"], "ok": False,
                            "skipped": "brain down — blind-slate gate"})
            continue
        publish_at = None
        if publish_base and pkg["slug"] not in log["posted"]:
            publish_at = (publish_base + slot_gap * slot) \
                .strftime("%Y-%m-%dT%H:%M:%SZ")
            slot += 1
        r = None
        for attempt in range(1, MAX_SLOT_ATTEMPTS + 1):
            r = process(pkg, path, dry_run=args.dry_run,
                        publish_at=publish_at, log=log, attempt=attempt)
            if r.get("ok") or r.get("skipped"):
                break
            r["attempts"] = attempt
            if _deadline_passed():
                print(f"::warning::[budget] out of time after attempt "
                      f"{attempt} on {pkg['slug']} — not retrying",
                      flush=True)
                break
            if attempt < MAX_SLOT_ATTEMPTS:
                print(f"::warning::[slot] {pkg['slug']} attempt {attempt} "
                      f"failed ({str(r.get('error',''))[:70]}) — retrying "
                      "with a fresh clip", flush=True)
        results.append(r)
    print(json.dumps(results, indent=2))

    # Learning loop (playbook §20): persist a compact per-run record —
    # layouts chosen, render levels, QA verdicts, self-heals — so recurring
    # failure categories are visible across batches and turn into rules,
    # not one-off fixes. Kept small (last 30 runs) per storage doctrine.
    try:
        stats_path = REPO / "state" / "third_qa_stats.json"
        hist = []
        if stats_path.exists():
            hist = json.loads(stats_path.read_text()).get("runs", [])
        hist.append({
            "date": args.date, "dry_run": args.dry_run,
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "feedback": feedback,
            # How the brains actually fared this run. A run where every
            # brain task failed picked its clips on raw view count; one
            # where they half-failed picked SOME blind. Neither was
            # legible before — `ok`/`fail` counts make it a one-line read.
            "brain": author.brain_health(),
            # Only the sources that PRODUCED NOTHING are worth keeping —
            # a healthy source is uninteresting and 60+ entries would bloat
            # state/ (small-JSON rule, docs/STORAGE_AUDIT.md). This is the
            # prune list: handles that cost an API call and returned zero.
            "dead_sources": {k: v for k, v in _SOURCE_HEALTH.items()
                             if v.get("clips", 0) == 0},
            "clips": [{k: r.get(k) for k in
                       ("slug", "ok", "skipped", "render_level", "layout",
                        "self_healed", "error", "judges", "took_s")
                       if r.get(k) is not None}
                      for r in results],
        })
        from shared.fsutil import atomic_write_json
        atomic_write_json(stats_path, {"runs": hist[-30:]})
    except Exception as e:  # noqa: BLE001 — stats never fail the run
        print(f"[stats] skipped: {e}", flush=True)
    # Whatever else happened, the blocklist and any pending upload claims
    # must reach disk — those are what stop the next run re-judging clips
    # this one already rejected, and re-uploading a video this one may
    # already have published. The workflow's commit step reads the file.
    try:
        _save_log(log)
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[log] final save failed: {e}", flush=True)

    # SAY WHETHER THE CHANNEL ACTUALLY PRODUCED ANYTHING.
    # An already-posted slug counts as ok=True (the slot is legitimately
    # satisfied), so a run that shipped ZERO new videos exited 0 with a
    # green checkmark. On 2026-07-31 the 14:19, 16:18 and 22:27 runs each
    # produced nothing and each looked fine in the Actions tab, because
    # slot 1 was already posted from the morning. Partial success is still
    # success — but "shipped nothing new" has to be legible.
    shipped = [r for r in results
               if r.get("ok") and not r.get("skipped")]
    if not shipped:
        print(f"::warning::[run] NO NEW VIDEOS. {len(results)} slot(s): "
              + "; ".join(f"{r.get('slug')}="
                          + str(r.get('skipped') or r.get('error')
                                or 'ok')[:60] for r in results),
              flush=True)
    else:
        print(f"[run] shipped {len(shipped)} new video(s): "
              + ", ".join(str(r.get("slug")) for r in shipped), flush=True)
    # partial success is success: a late-day slot finding no fresh clip
    # must not fail the run (that skips the posted-log commit and desyncs
    # dedupe state). Fail only when NOTHING succeeded.
    return 0 if any(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
