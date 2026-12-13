"""MEASUREMENT MUST NOT DEPEND ON A PERFECT PRODUCTION DAY (doctor 2b0e2fafca9b).

Filed 2026-08-23 as "trending analytics are frozen because daily.yml fetches
them only when its orchestrator succeeds". Read against main's history on
2026-12-13 the snapshot had been committed every day for a month — and the
managing editor still had no trending numbers, because the evidence pack
globbed `state/analytics_*`, which does not match the trending channel's
own `state/analytics`. Meanwhile the explainer's snapshot was ten days old
(its posting job stops at the format_off gate; the 3D posts fetch nothing)
and no alarm, brief or pack said so. Held here:

  1. the ONE path convention — `fetch_analytics.snapshot_dir` — is what the
     writer writes by and what the alarm and the desk read by;
  2. the doctor's desk carries every channel's snapshot, trending's
     included, and how old each one is;
  3. the morning alarm raises `analytics_stale_<channel>` for a channel
     that uploads but whose snapshot is old or missing, at any hour, and
     stays quiet for a fresh one or a channel with nothing to measure;
  4. an independent daily collector exists (`analytics.yml`), covered by
     the clock, fetching trending and explainer with their own tokens,
     uploading nothing and conditioned on no production outcome — and
     daily.yml's own fetch no longer needs its orchestrator to succeed.

    python -m unittest tests.test_measurement_does_not_need_a_perfect_day -v
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

import daily_alarm as alarm                          # noqa: E402
import doctor                                        # noqa: E402
import fetch_analytics as fa                         # noqa: E402
from scripts import clock as C                       # noqa: E402
from shared import channel_registry as reg           # noqa: E402

WF = ROOT / ".github" / "workflows"
DATE = "29991215"
LATE = datetime(2999, 12, 16, 12, 0, tzinfo=timezone.utc)   # the day after
NOON = datetime(2999, 12, 15, 17, 0, tzinfo=timezone.utc)   # 11:00 Central


def _snapshot(path: Path, fetched: datetime, n: int = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "fetched_at": fetched.isoformat(),
        "videos": [{"title": f"v{i}", "views_per_hour": 1.0 + i,
                    "views": 10 * (i + 1)} for i in range(n)],
        "summary": {}}))


def _log(path: Path, stamps: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"posted": [
        {"title": f"t{i}", "posted_at": s, "video_url": f"u{i}"}
        for i, s in enumerate(stamps)]}))


class ThereIsOnePathConvention(unittest.TestCase):

    def test_trending_is_the_unsuffixed_original(self):
        self.assertEqual(fa.snapshot_dir(""), ROOT / "state" / "analytics")
        self.assertEqual(fa.snapshot_dir("trending"),
                         ROOT / "state" / "analytics")
        self.assertEqual(fa.posted_log_for("trending"),
                         ROOT / "state" / "posted_log.json")

    def test_every_other_channel_is_suffixed(self):
        self.assertEqual(fa.snapshot_dir("explainer"),
                         ROOT / "state" / "analytics_explainer")
        self.assertEqual(fa.posted_log_for("third"),
                         ROOT / "state" / "third_posted_log.json")

    def test_the_writer_writes_by_it(self):
        import inspect
        src = inspect.getsource(fa.main)
        self.assertIn("snapshot_dir(args.channel)", src)
        self.assertIn("posted_log_for(args.channel)", src)
        self.assertNotIn('f"analytics_{args.channel}"', src)

    def test_the_alarm_reads_by_it(self):
        tmp = Path(tempfile.mkdtemp(prefix="conv-"))
        try:
            for cid in reg.channel_ids():
                age = alarm.analytics_age(cid, root=tmp)
                self.assertEqual(
                    tmp / age["path"],
                    fa.snapshot_dir(cid, root=tmp) / "latest.json", cid)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TheDeskSeesEveryChannelAndHowFresh(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="desk-"))
        self._root = doctor.ROOT
        doctor.ROOT = self.tmp
        (self.tmp / "state").mkdir()
        for name in ("posted_log.json", "explainer_posted_log.json",
                     "third_posted_log.json"):
            (self.tmp / "state" / name).write_text(json.dumps({"posted": []}))
        now = datetime.now(timezone.utc)
        _snapshot(self.tmp / "state" / "analytics" / "latest.json",
                  now - timedelta(hours=3), n=3)
        _snapshot(self.tmp / "state" / "analytics_explainer" / "latest.json",
                  now - timedelta(days=10), n=2)
        # third: no snapshot at all

    def tearDown(self):
        doctor.ROOT = self._root
        shutil.rmtree(self.tmp, ignore_errors=True)

    def perf(self):
        return doctor.evidence_pack()["channel_performance"]

    def test_trending_is_on_the_desk(self):
        perf = self.perf()
        self.assertIn("analytics_trending", perf,
                      "state/analytics is the trending snapshot and the "
                      "desk never read it")
        self.assertEqual(perf["analytics_trending"]["videos"], 3)
        self.assertEqual(perf["analytics_trending"]["top_by_vph"][0]["vph"],
                         3.0)
        self.assertEqual(perf["analytics_trending"]["full_data"],
                         "state/analytics/latest.json")

    def test_the_other_channels_still_read_as_before(self):
        self.assertEqual(self.perf()["analytics_explainer"]["videos"], 2)

    def test_every_snapshot_says_when_it_was_fetched(self):
        perf = self.perf()
        self.assertTrue(perf["analytics_trending"]["fetched_at"])
        self.assertTrue(perf["analytics_explainer"]["fetched_at"])

    def test_freshness_is_measured_per_channel_on_the_alarms_bar(self):
        fresh = self.perf()["analytics_freshness"]
        self.assertFalse(fresh["trending"]["stale"])
        self.assertTrue(fresh["explainer"]["stale"])
        self.assertAlmostEqual(fresh["explainer"]["age_hours"], 240, delta=1)
        self.assertTrue(fresh["third"]["missing"])
        self.assertTrue(fresh["third"]["stale"])
        for cid in fresh:
            self.assertEqual(fresh[cid]["stale_after_days"],
                             alarm.ANALYTICS_STALE_DAYS)

    def test_a_bare_repo_still_builds_the_desk(self):
        shutil.rmtree(self.tmp / "state")
        (self.tmp / "state").mkdir()
        perf = self.perf()
        self.assertNotIn("analytics_trending", perf)
        self.assertTrue(all(v["missing"]
                            for v in perf["analytics_freshness"].values()))


class TheAlarmHearsAStaleSnapshot(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="stale-"))
        self._root = alarm.ROOT
        alarm.ROOT = self.tmp
        (self.tmp / "state").mkdir()
        (self.tmp / "exchange" / "bundles" / DATE).mkdir(parents=True)
        stamp = f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:8]}T12:00:00Z"
        for cid in reg.channel_ids():
            _log(self.tmp / reg.paths(cid)["posted_log"], [stamp] * 2)

    def tearDown(self):
        alarm.ROOT = self._root
        shutil.rmtree(self.tmp, ignore_errors=True)

    def codes(self, r):
        return {a["code"]: a for a in r["alarms"]}

    def test_an_old_snapshot_is_named_with_its_age_and_its_collector(self):
        _snapshot(self.tmp / "state" / "analytics_explainer" / "latest.json",
                  LATE - timedelta(days=10))
        a = self.codes(alarm.check(DATE, now=LATE))["analytics_stale_explainer"]
        self.assertEqual(a["severity"], "warning")
        self.assertIn("10.0 days old", a["detail"])
        self.assertIn("state/analytics_explainer/latest.json", a["detail"])
        self.assertIn("analytics.yml", a["fix"])

    def test_a_missing_snapshot_for_a_channel_that_uploads_is_the_same_blind_spot(self):
        a = self.codes(alarm.check(DATE, now=LATE))["analytics_stale_third"]
        self.assertIn("NO analytics snapshot", a["detail"])
        self.assertIn("third-analytics.yml", a["fix"])

    def test_a_fresh_snapshot_is_a_note_not_an_alarm(self):
        _snapshot(self.tmp / "state" / "analytics" / "latest.json",
                  LATE - timedelta(hours=5), n=4)
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("analytics_stale_trending", self.codes(r))
        self.assertTrue(any("trending: analytics 5.0h old (4 videos)" in n
                            for n in r["notes"]), r["notes"])

    def test_the_bar_is_the_constant(self):
        just_under = LATE - timedelta(days=alarm.ANALYTICS_STALE_DAYS,
                                      hours=-1)
        just_over = LATE - timedelta(days=alarm.ANALYTICS_STALE_DAYS, hours=1)
        _snapshot(self.tmp / "state" / "analytics" / "latest.json", just_under)
        self.assertNotIn("analytics_stale_trending",
                         self.codes(alarm.check(DATE, now=LATE)))
        _snapshot(self.tmp / "state" / "analytics" / "latest.json", just_over)
        self.assertIn("analytics_stale_trending",
                      self.codes(alarm.check(DATE, now=LATE)))

    def test_a_channel_with_nothing_to_measure_raises_nothing(self):
        _log(self.tmp / reg.paths("trending")["posted_log"],
             ["2990-01-01T12:00:00Z"])          # outside the 30-day window
        self.assertNotIn("analytics_stale_trending",
                         self.codes(alarm.check(DATE, now=LATE)))

    def test_it_is_not_deferred_until_evening(self):
        """A snapshot's age is settled at any hour — unlike a slate, which
        is still filling at noon."""
        r = alarm.check(DATE, now=NOON)
        self.assertTrue(r["deferred"])
        self.assertIn("analytics_stale_explainer", self.codes(r))

    def test_it_is_a_warning_so_a_posted_day_stays_ok(self):
        r = alarm.check(DATE, now=LATE)
        self.assertIn("analytics_stale_explainer", self.codes(r))
        self.assertTrue(r["ok"], [a["code"] for a in r["alarms"]
                                  if a["severity"] == "critical"])

    def test_a_junk_snapshot_reads_as_missing_not_a_crash(self):
        p = self.tmp / "state" / "analytics" / "latest.json"
        p.parent.mkdir()
        p.write_text("{not json")
        age = alarm.analytics_age("trending", now=LATE, root=self.tmp)
        self.assertTrue(age["missing"] and age["stale"])
        p.write_text(json.dumps({"fetched_at": "yesterday-ish", "videos": []}))
        self.assertTrue(alarm.analytics_age("trending", now=LATE,
                                            root=self.tmp)["missing"])


class TheCollectorIsIndependentOfProduction(unittest.TestCase):
    SRC = (WF / "analytics.yml").read_text() if (WF / "analytics.yml").exists() else ""

    def test_there_is_an_independent_collector_and_the_clock_covers_it(self):
        self.assertTrue(self.SRC, "no .github/workflows/analytics.yml")
        self.assertIn("analytics.yml", C.schedule(),
                      "a cron the clock neither covers nor excuses")

    def test_it_fetches_trending_and_explainer_with_their_own_tokens(self):
        fetches = re.findall(r"fetch_analytics\.py([^\n\\]*)", self.SRC)
        args = [f.strip() for f in fetches]
        self.assertTrue(any("--channel" not in a for a in args),
                        "no trending fetch (the unsuffixed channel)")
        self.assertTrue(any("--channel explainer" in a for a in args))
        self.assertIn("YOUTUBE_TOKEN_JSON: ${{ secrets.YOUTUBE_TOKEN_JSON }}",
                      self.SRC)
        self.assertIn("YOUTUBE_TOKEN_JSON_EXPLAINER: "
                      "${{ secrets.YOUTUBE_TOKEN_JSON_EXPLAINER }}", self.SRC)

    def test_it_commits_both_snapshot_dirs_through_the_one_persist_path(self):
        self.assertIn("scripts/ci_commit_state.sh", self.SRC)
        i = self.SRC.index("ci_commit_state.sh")
        tail = self.SRC[i:i + 300]
        self.assertIn("state/analytics ", tail)
        self.assertIn("state/analytics_explainer", tail)

    def test_it_is_conditioned_on_no_production_outcome_and_publishes_nothing(self):
        self.assertNotIn("steps.run.outcome", self.SRC)
        for forbidden in ("run_sports", "run_trending_daily", "post_stories",
                          "post_data3d", ".upload(", "SHOWRUNNER", "posted_log"):
            self.assertNotIn(forbidden, self.SRC, forbidden)

    def test_a_dead_token_fails_the_run_after_the_commit(self):
        import yaml
        doc = yaml.safe_load(self.SRC)
        steps = doc["jobs"]["analytics"]["steps"]
        names = [s.get("name", "") for s in steps]
        fetch = [s for s in steps if "fetch_analytics.py" in str(s.get("run"))]
        self.assertEqual(len(fetch), 2)
        for s in fetch:
            self.assertTrue(s.get("continue-on-error"),
                            "one dead token must not cost the other channel")
        commit = names.index("Commit analytics")
        fail = [i for i, s in enumerate(steps)
                if "outcome != 'success'" in str(s.get("if", ""))]
        self.assertTrue(fail and fail[0] > commit,
                        "the red step comes AFTER the commit")

    def test_every_collector_the_alarm_names_exists_and_fetches_that_channel(self):
        for cid, wf in alarm.ANALYTICS_COLLECTORS.items():
            src = (WF / wf).read_text()
            want = fa.channel_arg(cid)
            fetches = [f.strip() for f in
                       re.findall(r"fetch_analytics\.py([^\n\\]*)", src)]
            if want:
                self.assertTrue(any(f"--channel {want}" in f for f in fetches),
                                f"{wf} does not fetch {cid}")
            else:
                self.assertTrue(any("--channel" not in f for f in fetches),
                                f"{wf} does not fetch {cid}")

    def test_dailys_own_fetch_no_longer_needs_a_perfect_day(self):
        src = (WF / "daily.yml").read_text()
        i = src.index("name: Fetch analytics snapshot")
        step = src[i:src.index("- name:", i + 10)]
        cond = re.search(r"^\s*if:(.*)$", step, re.M).group(1)
        self.assertNotIn("steps.run.outcome", cond)
        self.assertIn("always()", cond)
        self.assertIn("steps.preflight.outputs.skip == ''", cond)


class TheReviewerIsToldWhatTheDeskCarries(unittest.TestCase):

    def test_prompts_name_trending_and_freshness(self):
        text = (ROOT / "doctor" / "PROMPTS.md").read_text()
        self.assertIn("analytics_trending", text)
        self.assertIn("analytics_freshness", text)
        self.assertIn("analytics_stale_<channel>", text)


if __name__ == "__main__":
    unittest.main()
