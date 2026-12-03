"""The alarm must fire on the failures that were previously silent.

Every one of these is a real incident this pipeline had while every workflow
stayed green. If any of these tests stops failing-when-it-should, the alarm
has gone deaf and we are back to finding out days later.

    python -m unittest tests.test_daily_alarm -v
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

import daily_alarm as alarm                          # noqa: E402
from shared import channel_registry as reg           # noqa: E402

DATE = "29991215"
LATE = datetime(2999, 12, 16, 12, 0, tzinfo=timezone.utc)   # the day after


class AlarmCase(unittest.TestCase):
    """Redirect the repo paths the alarm reads into a scratch tree."""

    def setUp(self):
        # These are about the ALARM's mechanism, so they run with the
        # explainer's daily format ON whatever today's ruling is (it was
        # switched off on 2026-12-03, "No more 2D videos"; what the alarm
        # does about an off format is tests/test_no_more_2d_videos.py).
        import copy
        from unittest import mock
        real = reg.load

        def _on(*a, **k):           # a registry that will not load still raises
            live = copy.deepcopy(real(*a, **k))
            ex = live["channels"]["explainer"]
            ex["formats"]["data_story"].update(state="active", target=4)
            ex["target_count"] = 4
            return live
        p = mock.patch.object(reg, "load", _on)
        p.start()
        self.addCleanup(p.stop)
        self.tmp = Path(tempfile.mkdtemp(prefix="alarm-"))
        self._root = alarm.ROOT
        alarm.ROOT = self.tmp
        (self.tmp / "state").mkdir(parents=True)
        (self.tmp / "exchange" / "bundles" / DATE).mkdir(parents=True)
        # A full slate for every channel, so a clean day really is clean.
        for cid in reg.channel_ids():
            log = reg.paths(cid).get("posted_log")
            if not log:
                continue
            n = reg.target_count(cid)
            self._write_log(log, n)

    def tearDown(self):
        alarm.ROOT = self._root
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_log(self, rel, n):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        stamp = f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:8]}T12:00:00Z"
        p.write_text(json.dumps(
            {"posted": [{"title": f"v{i}", "posted_at": stamp}
                        for i in range(n)]}))

    def _bundle(self, **files):
        d = self.tmp / "exchange" / "bundles" / DATE
        for name, obj in files.items():
            name = {"bundle": "bundle.json", "response": "response.json",
                    "report": "phase_b_report.json", "done": "DONE"}[name]
            (d / name).write_text(obj if isinstance(obj, str)
                                  else json.dumps(obj))

    def codes(self, result):
        return {a["code"] for a in result["alarms"]}

    def criticals(self, result):
        return {a["code"] for a in result["alarms"]
                if a["severity"] == "critical"}


class TestChatGPTSilenceIsPaged(AlarmCase):
    """The 08-04..08-07 hole: Phase A published 10-12 image requests every
    morning, ChatGPT returned nothing, and every exchange alarm stayed
    quiet because they all key off a response that exists. Four days of
    weak self-fill stock — the exact media the showrunner kept blocking —
    with no page. Silence must page."""

    def _requests_bundle(self, n=10):
        self._bundle(bundle={"media_requests": [{"request_id": f"r{i}"}
                                                for i in range(n)]})

    def test_requests_out_nothing_back_is_an_alarm(self):
        self._requests_bundle()
        r = alarm.check(DATE, now=LATE)
        self.assertIn("chatgpt_exchange_silent", self.codes(r))

    def test_two_silent_days_escalate_to_critical(self):
        self._requests_bundle()
        import json as _json
        prev = self.tmp / "exchange" / "bundles" / "29991214"
        prev.mkdir(parents=True)
        (prev / "bundle.json").write_text(_json.dumps(
            {"media_requests": [{"request_id": "x"}]}))
        r = alarm.check(DATE, now=LATE)
        self.assertIn("chatgpt_exchange_silent", self.criticals(r))

    def test_a_single_checkpoint_counts_as_alive(self):
        """The STARTED/checkpoint heartbeat is exactly what distinguishes
        'ran and died' (visible, debuggable) from 'never ran' (this
        alarm)."""
        self._requests_bundle()
        mp = self.tmp / "exchange" / "bundles" / DATE / "media-progress"
        mp.mkdir()
        (mp / "STARTED.json").write_text("{}")
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("chatgpt_exchange_silent", self.codes(r))

    def test_a_response_counts_as_alive(self):
        self._requests_bundle()
        self._bundle(response={"media": []})
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("chatgpt_exchange_silent", self.codes(r))

    def test_a_day_with_no_requests_stays_quiet(self):
        self._bundle(bundle={"media_requests": []})
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("chatgpt_exchange_silent", self.codes(r))


class TestSilentOutage(AlarmCase):
    """2026-07-26..28: three days, zero videos, nothing alerted."""

    def test_a_day_that_shipped_nothing_is_CRITICAL(self):
        for cid in reg.channel_ids():
            log = reg.paths(cid).get("posted_log")
            if log:
                self._write_log(log, 0)
        r = alarm.check(DATE, now=LATE)
        self.assertFalse(r["ok"])
        self.assertIn("no_posts_trending", self.criticals(r))
        self.assertIn("no_posts_explainer", self.criticals(r))

    def test_a_short_slate_is_a_warning_not_a_crisis(self):
        self._write_log(reg.paths("trending")["posted_log"], 2)
        r = alarm.check(DATE, now=LATE)
        self.assertIn("short_slate_trending", self.codes(r))
        self.assertNotIn("short_slate_trending", self.criticals(r))

    def test_a_full_day_raises_nothing_about_posting(self):
        r = alarm.check(DATE, now=LATE)
        self.assertFalse({c for c in self.codes(r)
                          if c.startswith(("no_posts", "short_slate"))})


class TestTheWrongBundleBug(AlarmCase):
    """2026-08-01: ChatGPT finished, Phase B applied a two-day-old bundle,
    the run went green, 16 verified images were discarded."""

    def test_DONE_without_a_report_for_that_date_is_CRITICAL(self):
        self._bundle(bundle={"date": DATE}, done='{"date": "%s"}' % DATE,
                     response={"media": [{"request_id": "r1"}]})
        r = alarm.check(DATE, now=LATE)
        self.assertIn("done_but_no_report", self.criticals(r))

    def test_chatgpt_media_delivered_but_none_pinned_is_CRITICAL(self):
        self._bundle(bundle={"date": DATE}, done='{"date": "%s"}' % DATE,
                     response={"media": [{"request_id": f"r{i}"}
                                         for i in range(16)]},
                     report={"date": DATE,
                             "media": {"fulfilled": 0, "self_filled": 16}})
        r = alarm.check(DATE, now=LATE)
        self.assertIn("chatgpt_media_dropped", self.criticals(r))

    def test_a_partial_pin_is_only_a_warning(self):
        self._bundle(bundle={"date": DATE}, done='{"date": "%s"}' % DATE,
                     response={"media": [{"request_id": f"r{i}"}
                                         for i in range(16)]},
                     report={"date": DATE,
                             "media": {"fulfilled": 12, "refused": 4}})
        r = alarm.check(DATE, now=LATE)
        self.assertIn("chatgpt_media_partial", self.codes(r))
        self.assertNotIn("chatgpt_media_partial", self.criticals(r))

    def test_a_report_filed_under_the_wrong_date_is_CRITICAL(self):
        self._bundle(bundle={"date": DATE}, done='{"date": "%s"}' % DATE,
                     response={"media": []},
                     report={"date": "20260730", "media": {"fulfilled": 0}})
        r = alarm.check(DATE, now=LATE)
        self.assertIn("report_wrong_date", self.criticals(r))

    def test_a_healthy_exchange_says_nothing(self):
        self._bundle(bundle={"date": DATE}, done='{"date": "%s"}' % DATE,
                     response={"media": [{"request_id": f"r{i}"}
                                         for i in range(16)]},
                     report={"date": DATE, "media": {"fulfilled": 16}})
        r = alarm.check(DATE, now=LATE)
        self.assertFalse({c for c in self.codes(r) if "chatgpt" in c
                          or "report" in c or "done_but" in c})


class TestItDoesNotCryWolf(AlarmCase):
    """A false alarm teaches people to ignore the real one."""

    def test_mid_day_defers_the_publishing_checks(self):
        for cid in reg.channel_ids():
            log = reg.paths(cid).get("posted_log")
            if log:
                self._write_log(log, 0)
        noon = datetime(2999, 12, 15, 15, 0, tzinfo=timezone.utc)  # 9am CST
        r = alarm.check(DATE, now=noon)
        self.assertTrue(r["deferred"])
        self.assertFalse({c for c in self.codes(r)
                          if c.startswith("no_posts")})

    def test_a_clean_finished_day_exits_zero(self):
        self._bundle(bundle={"date": DATE}, done='{"date": "%s"}' % DATE,
                     response={"media": []}, report={"date": DATE,
                                                     "media": {}})
        r = alarm.check(DATE, now=LATE)
        self.assertTrue(r["ok"], [a["code"] for a in r["alarms"]])

    def test_it_never_raises_on_missing_or_junk_state(self):
        shutil.rmtree(self.tmp / "state", ignore_errors=True)
        (self.tmp / "exchange" / "bundles" / DATE / "bundle.json").write_text(
            "{not json")
        r = alarm.check(DATE, now=LATE)
        self.assertIn("alarms", r)

    def test_markdown_renders_without_blowing_up(self):
        r = alarm.check(DATE, now=LATE)
        self.assertIn(DATE, alarm.render(r))


class TestItCanActuallyREADEveryChannelsLog(AlarmCase):
    """The posted logs are not all the same shape, and assuming they were
    made the alarm blind to a whole channel.

        trending / explainer   {"posted": [ {...} ]}                 LIST
        third                  {"posted": {"clip-...": {...}}}       DICT

    Iterating a dict yields KEYS — strings — which the old loop skipped, so
    `no_posts_third` fired as CRITICAL on days third had posted its full
    slate. A false critical every morning is how people learn to ignore the
    real one, which is the exact failure this alarm exists to avoid."""

    def test_a_DICT_keyed_log_is_counted(self):
        p = self.tmp / "state" / "third_posted_log.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"posted": {
            f"clip-{DATE}-{i}": {"url": f"https://y/{i}", "title": f"t{i}",
                                 "ts": f"{DATE[:4]}-{DATE[4:6]}-"
                                       f"{DATE[6:8]}T12:00:00Z"}
            for i in range(3)}}))
        self.assertEqual(len(alarm._posted_on(p, DATE)), 3)

    def test_a_LIST_log_still_works(self):
        p = self.tmp / "state" / "posted_log.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        stamp = f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:8]}T12:00:00Z"
        p.write_text(json.dumps({"posted": [{"title": "a",
                                             "posted_at": stamp}]}))
        self.assertEqual(len(alarm._posted_on(p, DATE)), 1)

    def test_refusals_and_claims_are_not_counted_as_posts(self):
        """third's log records what it REFUSED and slots it CLAIMED as well
        as what it shipped. On 2026-08-05 that was 5 refusals against 3 real
        uploads — counting rows would report a full slate on a short day.
        Overcounting hides an outage as effectively as undercounting
        invents one."""
        p = self.tmp / "state" / "third_posted_log.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        stamp = f"{DATE[:4]}-{DATE[4:6]}-{DATE[6:8]}T12:00:00Z"
        p.write_text(json.dumps({"posted": {
            "clip-1": {"url": "https://y/1", "ts": stamp},
            # a refusal, marked the way the real log marks them: by key
            # prefix and `qa_rejected` — there is no `status` field
            "rejected-abc": {"source_url": "https://t/x", "ts": stamp,
                             "qa_rejected": True, "streamer": "x"},
            # a claimed slot whose upload never completed
            "clip-2": {"ts": stamp, "title": "claimed but never uploaded"}}}))
        self.assertEqual(len(alarm._posted_on(p, DATE)), 1)

    def test_the_real_log_gives_the_number_a_human_would_count(self):
        real = ROOT / "state" / "third_posted_log.json"
        if not real.exists():
            self.skipTest("no third log in this checkout")
        posted = json.loads(real.read_text()).get("posted") or {}
        by_hand = sum(
            1 for k, v in posted.items()
            if isinstance(v, dict) and v.get("url")
            and str(v.get("ts", "")).startswith("2026-08-05"))
        self.assertEqual(len(alarm._posted_on(real, "20260805")), by_hand)

    def test_another_days_entries_are_excluded(self):
        p = self.tmp / "state" / "third_posted_log.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"posted": {
            "clip-1": {"url": "https://y/1", "ts": "2020-01-01T00:00:00Z"}}}))
        self.assertEqual(alarm._posted_on(p, DATE), [])

    def test_the_real_third_log_shape_parses(self):
        """Against the actual file on disk, not a fixture — the fixture is
        what was wrong last time."""
        real = ROOT / "state" / "third_posted_log.json"
        if not real.exists():
            self.skipTest("no third log in this checkout")
        entries = json.loads(real.read_text()).get("posted")
        self.assertIsInstance(entries, dict,
                              "third's log changed shape — re-check the "
                              "alarm's reader")


class TestAPausedChannelSaysSo(AlarmCase):
    """2026-08-03..05: trending posted nothing for three days because the
    auto-pause counter was stuck at 2, and every run reported success. The
    alarm said `no_posts_trending` each morning — true, and useless. It named
    the symptom while the cause sat in a one-byte file.

    A pause explains every other symptom; nothing else explains a pause. So
    it is checked first and it names the exact command that clears it."""

    def _counter(self, n):
        p = self.tmp / "state" / "failure_count.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"{n}\n")

    def test_the_auto_pause_is_CRITICAL_and_names_itself(self):
        self._counter(2)
        r = alarm.check(DATE, now=LATE)
        self.assertIn("channel_auto_paused", self.criticals(r))

    def test_it_says_the_counter_cannot_clear_itself(self):
        self._counter(3)
        r = alarm.check(DATE, now=LATE)
        a = next(x for x in r["alarms"] if x["code"] == "channel_auto_paused")
        self.assertIn("CANNOT clear itself", a["fix"])
        self.assertIn("failure_count.txt", a["fix"])

    def test_one_failure_is_a_warning_not_a_pause(self):
        self._counter(1)
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("channel_auto_paused", self.codes(r))
        self.assertTrue(any("one more failing day" in n for n in r["notes"]))

    def test_a_healthy_counter_says_nothing(self):
        self._counter(0)
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("channel_auto_paused", self.codes(r))

    def test_a_missing_counter_is_not_a_pause(self):
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("channel_auto_paused", self.codes(r))

    def test_a_corrupt_counter_is_not_a_pause(self):
        p = self.tmp / "state" / "failure_count.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("not a number")
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("channel_auto_paused", self.codes(r))

    def test_the_kill_switch_files_are_reported_too(self):
        for switch, code in (("PAUSED", "paused_paused"),
                             ("PAUSED_DAILY", "paused_paused_daily")):
            (self.tmp / switch).write_text("")
            r = alarm.check(DATE, now=LATE)
            self.assertIn(code, self.criticals(r))
            (self.tmp / switch).unlink()

    def test_a_pause_is_shouted_even_mid_day(self):
        """Publishing checks defer until evening, but a pause is knowable at
        any hour and wastes the whole day if you learn it at 18:00."""
        self._counter(2)
        noon = datetime(2999, 12, 15, 15, 0, tzinfo=timezone.utc)
        r = alarm.check(DATE, now=noon)
        self.assertIn("channel_auto_paused", self.criticals(r))


class TestSlotFillReportIsDateScoped(AlarmCase):
    """Doctor finding 06e600e3ecaa: daily_report.json is one root file the
    render run overwrites daily, with no report_date. The slot-fill section
    used to read it unscoped, so check('20260811') built
    trending_short_after_retries from August 12's rows while the dated
    production outcome in the same result correctly said 0/6 — a
    contradictory evidence pack pointing repair work at the wrong day.
    Rows are now dated from their own package_path/publish_at, and a report
    whose rows all belong to another date is treated as absent."""

    OTHER = "29991216"      # the day AFTER the DATE the alarm is judging

    def _report(self, rows):
        (self.tmp / "daily_report.json").write_text(json.dumps(rows))

    def _row(self, date, ok=False, backfill=False, via="package_path"):
        r = {"title": "t", "ok": ok, "backfill": backfill}
        if via in ("package_path", "both"):
            r["package_path"] = (f"state/trending_packages/{date}/"
                                 f"01_pkg.json")
        if via in ("publish_at", "both"):
            r["publish_at"] = (f"{date[:4]}-{date[4:6]}-{date[6:8]}"
                               f"T13:00:00Z")
        return r

    def test_another_days_rows_cannot_raise_this_days_alarm(self):
        # The literal incident: the file holds only the NEXT day's short
        # slate; judging the previous day must not inherit it.
        self._report([self._row(self.OTHER, ok=(i < 2), backfill=(i >= 2),
                                via="both") for i in range(6)])
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("trending_short_after_retries", self.codes(r))
        self.assertTrue(any("none belong to" in n for n in r["notes"]),
                        r["notes"])

    def test_matching_rows_still_raise_the_alarm(self):
        self._report([self._row(DATE, ok=(i < 2), backfill=(i >= 2))
                      for i in range(6)])
        r = alarm.check(DATE, now=LATE)
        self.assertIn("trending_short_after_retries", self.codes(r))
        a = next(x for x in r["alarms"]
                 if x["code"] == "trending_short_after_retries")
        from shared import channel_registry as _reg
        self.assertIn(f"2/{_reg.target_count('trending')}", a["detail"])

    def test_mixed_dates_count_only_the_requested_day(self):
        # 2 shipped rows for DATE + 6 shipped rows for the other day: only
        # DATE's own rows may be counted, so the day still reads short.
        rows = ([self._row(DATE, ok=True) for _ in range(2)]
                + [self._row(self.OTHER, ok=True) for _ in range(6)])
        self._report(rows)
        r = alarm.check(DATE, now=LATE)
        a = next(x for x in r["alarms"]
                 if x["code"] == "trending_short_after_retries")
        from shared import channel_registry as _reg
        self.assertIn(f"2/{_reg.target_count('trending')}", a["detail"])

    def test_publish_at_alone_is_enough_to_date_a_row(self):
        self._report([self._row(DATE, ok=False, via="publish_at")
                      for _ in range(6)])
        r = alarm.check(DATE, now=LATE)
        self.assertIn("trending_short_after_retries", self.codes(r))

    def test_undatable_rows_are_not_evidence(self):
        # No package_path, no publish_at: the row cannot be attributed to
        # any date, so it must never be counted for THIS one.
        self._report([{"title": "t", "ok": False} for _ in range(6)])
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("trending_short_after_retries", self.codes(r))

    def test_a_full_matching_day_stays_quiet(self):
        self._report([self._row(DATE, ok=True) for _ in range(6)])
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("trending_short_after_retries", self.codes(r))


class TestAnUnusableRegistryIsTheLoudestThing(AlarmCase):
    def test_it_reports_and_stops(self):
        from tests.registry_fixture import broken_registry
        with broken_registry():
            r = alarm.check(DATE, now=LATE)
        self.assertFalse(r["ok"])
        self.assertEqual(self.criticals(r), {"registry_unusable"})


class TestTheAlarmIsActuallyScheduled(unittest.TestCase):
    def test_a_workflow_runs_it_and_goes_red(self):
        wf = (ROOT / ".github" / "workflows" / "alarm.yml")
        self.assertTrue(wf.exists(), "the alarm is not wired to anything")
        text = wf.read_text()
        self.assertIn("scripts/daily_alarm.py", text)
        self.assertIn("gh issue comment", text)
        self.assertIn("exit 1", text)
        import yaml
        on = yaml.safe_load(text)[True]     # PyYAML parses bare `on:` as True
        self.assertIn("schedule", on)


if __name__ == "__main__":
    unittest.main()


class TestADeadBrainSaysSo(AlarmCase):
    """2026-11-08..10: the explainer posted nothing for three days. The Groq
    key was refused (HTTP 403), the Claude subscription had hit its weekly
    limit, Gemini was 429 by the second story — no scene could be drawn or
    verified, the judge could not watch, the gate held everything. The
    credential heartbeat had all of it in `state/credentials.json`, and the
    alarm said `no_posts_explainer` every morning without reading it.

    A dead credential explains every dark channel downstream of it, so the
    alarm names it, says what to replace, and the no_posts it explains cite
    it — the 08-03 auto-pause lesson, applied one layer up."""

    def _creds(self, *rows, checked_at="2999-12-15T13:10:00+00:00"):
        base = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY",
                "anthropic": "ANTHROPIC_API_KEY",
                "claude-subscription": "CLAUDE_CODE_OAUTH_TOKEN",
                "youtube:explainer": "YOUTUBE_TOKEN_JSON_EXPLAINER"}
        got = {r["name"]: r for r in rows}
        creds = []
        for name, env in base.items():
            r = got.get(name, {"name": name, "status": "ok", "detail": "HTTP 200"})
            creds.append({"name": name, "env": env, **r})
        (self.tmp / "state" / "credentials.json").write_text(json.dumps(
            {"checked_at": checked_at, "credentials": creds, "newly_dead": []}))

    def _dark(self):
        for cid in reg.channel_ids():
            log = reg.paths(cid).get("posted_log")
            if log:
                self._write_log(log, 0)

    def test_a_dead_key_is_CRITICAL_and_says_which_secret(self):
        self._creds({"name": "groq", "status": "dead",
                     "detail": "HTTP 403 — the credential was refused"})
        r = alarm.check(DATE, now=LATE)
        self.assertIn("credential_dead_groq", self.criticals(r))
        a = next(x for x in r["alarms"] if x["code"] == "credential_dead_groq")
        self.assertIn("GROQ_API_KEY", a["fix"])
        self.assertIn("HTTP 403", a["detail"])

    def test_a_dark_channel_names_the_dead_brains(self):
        self._dark()
        self._creds({"name": "groq", "status": "dead",
                     "detail": "HTTP 403 — the credential was refused"},
                    {"name": "claude-subscription", "status": "limited",
                     "detail": "the subscription window is spent: you've hit "
                               "your weekly limit · resets 12am (utc)"})
        r = alarm.check(DATE, now=LATE)
        a = next(x for x in r["alarms"] if x["code"] == "no_posts_explainer")
        self.assertIn("groq DEAD", a["detail"])
        self.assertIn("claude-subscription LIMITED", a["detail"])
        self.assertIn("resets 12am", a["detail"])
        self.assertTrue(a["fix"].startswith("Fix the credential FIRST"))

    def test_a_spent_window_is_a_warning_that_asks_for_no_rotation(self):
        self._creds({"name": "claude-subscription", "status": "limited",
                     "detail": "the subscription window is spent: weekly limit"})
        r = alarm.check(DATE, now=LATE)
        self.assertIn("credential_limited_claude_subscription", self.codes(r))
        self.assertNotIn("credential_limited_claude_subscription",
                         self.criticals(r))
        a = next(x for x in r["alarms"]
                 if x["code"] == "credential_limited_claude_subscription")
        self.assertIn("nothing to rotate", a["fix"])

    def test_a_throttled_groq_key_is_not_told_to_mint_a_new_one(self):
        """2026-11-10..26: the heartbeat read Cloudflare's 403 on its bare
        user agent as a dead Groq key and this alarm said "mint a new key"
        every morning, while the runs were being answered 429 on the same key
        — accepted, throttled, free tier. A spent window is a budget problem;
        the fix text has to say so, or the operator rotates a key that was
        never the problem (the exact afternoon credential_check exists to
        prevent)."""
        self._creds({"name": "groq", "status": "limited",
                     "detail": "HTTP 429 — rate limited or out of quota"})
        r = alarm.check(DATE, now=LATE)
        self.assertIn("credential_limited_groq", self.codes(r))
        self.assertNotIn("credential_limited_groq", self.criticals(r))
        a = next(x for x in r["alarms"] if x["code"] == "credential_limited_groq")
        self.assertNotIn("Mint a new key", a["fix"])
        self.assertIn("Nothing to rotate", a["fix"])
        self.assertIn("tier", a["fix"])
        # a DEAD groq still says which secret to replace
        self._creds({"name": "groq", "status": "dead",
                     "detail": 'HTTP 401 — the credential was refused: '
                               '{"error":{"message":"Invalid API Key"}}'})
        r = alarm.check(DATE, now=LATE)
        a = next(x for x in r["alarms"] if x["code"] == "credential_dead_groq")
        self.assertIn("GROQ_API_KEY", a["fix"])

    def test_a_dead_upload_token_is_cited_only_by_its_own_channel(self):
        self._dark()
        self._creds({"name": "youtube:explainer", "status": "dead",
                     "detail": "HTTP 401 — the credential was refused"})
        r = alarm.check(DATE, now=LATE)
        self.assertIn("credential_dead_youtube_explainer", self.criticals(r))
        ex = next(x for x in r["alarms"] if x["code"] == "no_posts_explainer")
        tr = next(x for x in r["alarms"] if x["code"] == "no_posts_trending")
        self.assertIn("youtube:explainer DEAD", ex["detail"])
        self.assertNotIn("youtube:explainer", tr["detail"])
        self.assertIn("YOUTUBE_TOKEN_JSON_EXPLAINER",
                      next(x for x in r["alarms"]
                           if x["code"] == "credential_dead_youtube_explainer")["fix"])

    def test_a_healthy_probe_raises_nothing_and_blames_nothing(self):
        self._dark()
        self._creds()
        r = alarm.check(DATE, now=LATE)
        self.assertFalse({c for c in self.codes(r) if c.startswith("credential_")})
        a = next(x for x in r["alarms"] if x["code"] == "no_posts_explainer")
        self.assertNotIn("credential probe", a["detail"])
        self.assertFalse(a["fix"].startswith("Fix the credential"))

    def test_no_record_or_a_junk_record_is_not_evidence(self):
        self._dark()
        r = alarm.check(DATE, now=LATE)
        self.assertFalse({c for c in self.codes(r) if c.startswith("credential_")})
        (self.tmp / "state" / "credentials.json").write_text("{not json")
        r = alarm.check(DATE, now=LATE)
        self.assertFalse({c for c in self.codes(r) if c.startswith("credential_")})
        (self.tmp / "state" / "credentials.json").write_text(
            json.dumps({"credentials": ["junk", {"status": "dead"},
                                        {"name": "groq", "status": "dead"}]}))
        r = alarm.check(DATE, now=LATE)          # must not raise
        self.assertIn("credential_dead_groq", self.codes(r))

    def test_every_text_brain_has_a_fix_that_names_its_secret(self):
        for name in alarm.TEXT_BRAINS:
            self.assertIn(name, alarm._CREDENTIAL_FIXES, name)
        self.assertIn("GROQ_API_KEY", alarm._CREDENTIAL_FIXES["groq"])
        self.assertIn("GEMINI_API_KEY", alarm._CREDENTIAL_FIXES["gemini"])
        self.assertIn("CLAUDE_CODE_OAUTH_TOKEN",
                      alarm._CREDENTIAL_FIXES["claude-subscription"])


class TestASilentForgeSaysSo(AlarmCase):
    """2026-09-07..11-19: the story forge kept no story for ten weeks. With
    66 World Bank indicators used, the 32 that remained all failed its
    series filters, every posting run drew the SAME 32, printed 'forged 0'
    and exited green — until the queue it was meant to fill ran out and the
    explainer posted nothing on 11-19 (eight runs, 74 holds). Its heartbeat
    (`state/forge_used.json` `updated`, stamped only when a story is kept)
    had the date the whole time. The alarm reads it."""

    def _forge(self, updated, unusable=0):
        (self.tmp / "state" / "forge_used.json").write_text(json.dumps(
            {"indicators": [f"I{i}" for i in range(66)],
             "unusable": [f"U{i}" for i in range(unusable)],
             "updated": updated}))

    def test_a_forge_that_kept_nothing_for_days_is_CRITICAL(self):
        self._forge("2999-11-20", unusable=32)
        r = alarm.check(DATE, now=LATE)
        self.assertIn("forge_silent", self.criticals(r))
        a = next(x for x in r["alarms"] if x["code"] == "forge_silent")
        self.assertIn("2999-11-20", a["detail"])
        self.assertIn("25 days", a["detail"])
        self.assertIn("32 remembered as unusable", a["detail"])
        self.assertIn("scripts/story_forge.py", a["fix"])
        self.assertIn("gate stays", a["fix"])

    def test_a_dark_explainer_cites_the_silent_forge(self):
        self._forge("2999-09-07")
        self._write_log(reg.paths("explainer")["posted_log"], 0)
        r = alarm.check(DATE, now=LATE)
        a = next(x for x in r["alarms"] if x["code"] == "no_posts_explainer")
        self.assertIn("forge_silent", a["detail"])
        self.assertIn("2999-09-07", a["detail"])

    def test_a_forge_that_wrote_this_week_is_quiet(self):
        self._forge("2999-12-13")                      # two days before DATE
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("forge_silent", self.codes(r))

    def test_no_heartbeat_is_not_evidence(self):
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("forge_silent", self.codes(r))
        (self.tmp / "state" / "forge_used.json").write_text("not json")
        r = alarm.check(DATE, now=LATE)
        self.assertNotIn("forge_silent", self.codes(r))


class TestADeadSportsSourceSaysSo(AlarmCase):
    """2026-11-18/19: every Reddit route (API, PullPush, RSS) refused the
    sports run, five runs found 0 posts and exited, Baller Bro posted
    nothing for two days — and the morning alarm blamed the Groq key. The
    run's own `sports_report.json` said `pool: 0` both days. The alarm
    reads it and names the fix: the Reddit app secrets."""

    def _report(self, date, pool):
        (self.tmp / "sports_report.json").write_text(json.dumps(
            {"date": f"{date[:4]}-{date[4:6]}-{date[6:8]}", "want": 5,
             "pool": pool, "slots": []}))

    def _captured(self):
        caps = [c for c in reg.channel_ids() if reg.captured(c)]
        self.assertTrue(caps, "the registry has a captured (sports) channel")
        return caps[0]

    def test_an_empty_pool_today_is_CRITICAL_and_names_the_secrets(self):
        self._report(DATE, 0)
        r = alarm.check(DATE, now=LATE)
        self.assertIn("sports_source_dead", self.criticals(r))
        a = next(x for x in r["alarms"] if x["code"] == "sports_source_dead")
        self.assertIn("REDDIT_CLIENT_ID", a["fix"])
        self.assertIn("REDDIT_CLIENT_SECRET", a["fix"])
        self.assertIn("pool=0", a["detail"])

    def test_the_dark_channel_blames_the_source_not_a_key(self):
        cid = self._captured()
        self._report(DATE, 0)
        self._write_log(reg.paths(cid)["posted_log"], 0)
        r = alarm.check(DATE, now=LATE)
        a = next(x for x in r["alarms"] if x["code"] == f"no_posts_{cid}")
        self.assertIn("sports_source_dead", a["detail"])
        self.assertTrue(a["fix"].startswith("Fix the SOURCE first"))

    def test_a_pool_with_posts_or_another_day_is_quiet(self):
        self._report(DATE, 40)
        self.assertNotIn("sports_source_dead",
                         self.codes(alarm.check(DATE, now=LATE)))
        self._report("29991201", 0)
        self.assertNotIn("sports_source_dead",
                         self.codes(alarm.check(DATE, now=LATE)))
