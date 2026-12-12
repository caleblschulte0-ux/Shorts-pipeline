"""The doctor: ChatGPT diagnoses, Claude decides, nothing is automatic.

Three properties keep this useful rather than becoming a file nobody opens:

  1. **It cannot apply anything.** No workflow reads a finding and edits
     code. Same safety model as `retro/`.
  2. **A settled finding cannot come back.** The reviewer re-reads the whole
     repo daily; without durable verdicts keyed on WHAT a finding touches,
     it would re-file the thing you killed last week, in new words, forever.
     Rewording must not defeat it — that is the test that matters most.
  3. **The refusal list still applies.** "Make the numbers go up by lowering
     the bar" is refused here exactly as it is in the retro triage, because
     it is the SAME list, imported — not a second copy that can drift.

    python -m unittest tests.test_doctor -v
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

import doctor                                            # noqa: E402


def finding(**kw):
    base = {
        "title": "the reddit renderer drops verified shot images",
        "horizon": "bug", "severity": "high", "area": "trending/render",
        "files": ["make_reddit_story.py"],
        "observation": "The renderer ignores shot.image_url.",
        "proposal": "Consume the verified per-shot images in the top half.",
        "evidence": "make_reddit_story.py has no reader for shot.image_url; "
                    "vision QA judges a composite that never existed.",
    }
    base.update(kw)
    return base


def report(*findings, schema=doctor.SCHEMA, date="20260806"):
    return {"schema": schema, "date": date, "findings": list(findings)}


class DoctorCase(unittest.TestCase):
    """Redirect the doctor's whole state tree into a scratch dir."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="doctor-"))
        self._saved = (doctor.DOCTOR_DIR, doctor.VERDICTS, doctor.BACKLOG,
                       doctor.EVIDENCE, doctor.REPORTS_DIR)
        doctor.DOCTOR_DIR = self.tmp
        doctor.VERDICTS = self.tmp / "verdicts.json"
        doctor.BACKLOG = self.tmp / "backlog.json"
        doctor.EVIDENCE = self.tmp / "evidence.json"
        doctor.REPORTS_DIR = self.tmp / "reports"

    def tearDown(self):
        (doctor.DOCTOR_DIR, doctor.VERDICTS, doctor.BACKLOG,
         doctor.EVIDENCE, doctor.REPORTS_DIR) = self._saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sig_of(self, f):
        return doctor.signature(f)


class TestASettledFindingStaysSettled(DoctorCase):
    """The property the whole thing rests on."""

    def test_rewording_does_NOT_get_it_past_the_gate(self):
        f = finding()
        doctor.ingest(report(f))
        doctor.rule(self.sig_of(f), "not_doing", because="already fixed")
        reworded = finding(
            title="shot illustrations are ignored by make_reddit_story",
            observation="Totally different sentence.",
            proposal="Have the renderer read the verified images.",
            evidence="Nothing in make_reddit_story.py consumes image_url.")
        res = doctor.validate_report(report(reworded))
        self.assertEqual(res["counts"]["accepted"], 0)
        self.assertIn("already ruled `not_doing`",
                      " ".join(res["rejected"][0]["problems"]))

    def test_the_refusal_reason_is_shown_back_to_the_reviewer(self):
        """"No" with a reason teaches; "no" alone gets re-argued."""
        f = finding()
        doctor.ingest(report(f))
        doctor.rule(self.sig_of(f), "not_doing",
                    because="the 08-02 rescue already did this")
        res = doctor.validate_report(report(finding()))
        self.assertIn("08-02 rescue", " ".join(res["rejected"][0]["problems"]))

    def test_genuine_new_evidence_DOES_reopen_it(self):
        f = finding()
        doctor.ingest(report(f))
        doctor.rule(self.sig_of(f), "not_doing", because="fixed")
        again = finding(new_evidence_since="regressed in 4783b7c3 — the "
                                           "panel builder returns [] now")
        self.assertEqual(
            doctor.validate_report(report(again))["counts"]["accepted"], 1)

    def test_later_parks_it_then_lets_it_back(self):
        f = finding()
        doctor.ingest(report(f))
        doctor.rule(self.sig_of(f), "later", because="after the migration",
                    revisit_after="29991231")
        self.assertEqual(
            doctor.validate_report(report(finding()))["counts"]["accepted"], 0)
        doctor.rule(self.sig_of(f), "later", because="ok",
                    revisit_after="20200101")          # window has passed
        self.assertEqual(
            doctor.validate_report(report(finding()))["counts"]["accepted"], 1)

    def test_later_gets_a_revisit_date_even_when_none_is_given(self):
        e = doctor.rule("abc123", "later", because="not yet")
        self.assertRegex(e["revisit_after"], r"^\d{8}$")

    def test_a_shipped_finding_is_not_refiled_as_new(self):
        f = finding()
        doctor.ingest(report(f))
        doctor.rule(self.sig_of(f), "done", commit="deadbeef")
        res = doctor.validate_report(report(finding()))
        self.assertIn("already shipped",
                      " ".join(res["rejected"][0]["problems"]))

    def test_doing_and_in_progress_do_NOT_block_a_refresh(self):
        """A finding being worked on may legitimately be re-described."""
        f = finding()
        doctor.ingest(report(f))
        for verdict in ("doing", "in_progress"):
            doctor.rule(self.sig_of(f), verdict, because="picked up")
            self.assertEqual(
                doctor.validate_report(report(finding()))["counts"]["accepted"],
                1, verdict)


class TestSignatureIdentity(unittest.TestCase):
    def test_the_same_files_and_area_are_the_same_finding(self):
        self.assertEqual(doctor.signature(finding()),
                         doctor.signature(finding(title="totally different",
                                                  observation="x" * 40)))

    def test_a_different_file_is_a_different_finding(self):
        self.assertNotEqual(
            doctor.signature(finding()),
            doctor.signature(finding(files=["make_graph_race.py"])))

    def test_a_different_area_is_a_different_finding(self):
        self.assertNotEqual(doctor.signature(finding()),
                            doctor.signature(finding(area="explainer")))

    def test_fileless_findings_fall_back_to_title_words(self):
        a = finding(files=[], title="split the monolithic niche config")
        b = finding(files=[], title="the niche config monolithic split")
        self.assertEqual(doctor.signature(a), doctor.signature(b))

    def test_two_unrelated_fileless_findings_differ(self):
        a = finding(files=[], title="split the niche config")
        b = finding(files=[], title="add retention analytics per format")
        self.assertNotEqual(doctor.signature(a), doctor.signature(b))

    def test_signatures_are_short_and_stable_across_runs(self):
        s = doctor.signature(finding())
        self.assertRegex(s, r"^[0-9a-f]{12}$")
        self.assertEqual(s, doctor.signature(finding()))


class TestTheRefusalListIsInherited(DoctorCase):
    """Same list as the retro triage — imported, never re-implemented."""

    def refuse(self, **kw):
        res = doctor.validate_report(report(finding(**kw)))
        self.assertEqual(res["counts"]["accepted"], 0,
                         "a bar-lowering finding was accepted")
        return " ".join(res["rejected"][0]["problems"]).lower()

    def test_weakening_the_showrunner(self):
        self.assertIn("lowering a quality bar", self.refuse(
            title="lower the showrunner threshold",
            files=["scripts/showrunner_review.py"],
            proposal="Lower the min score so more videos pass the gate."))

    def test_a_gate_bug_report_is_ACCEPTED_and_flagged_not_binned(self):
        """Day one, for real: the doctor's first report carried a verified
        HIGH bug in the publish gate — malformed verdicts shipping — with a
        proposal to make the gate STRICTER, and the retro's file-touch rule
        silently refused it along with two more showrunner findings. Only 1
        of 4 findings reached the backlog. A diagnosis queue that cannot
        hear about its own gate is blind exactly where it matters most.

        Findings touching protected areas are ACCEPTED, carrying
        `protected` notes so the ruling session sees the only-ADD-blocks
        constraint. Refusal stays for what a finding ASKS FOR, never for
        where it points."""
        f = finding(
            title="Publish gate accepts malformed non-block verdicts",
            files=["shared/showrunner_gate.py"],
            proposal="Require an explicit ship verdict with a bounded "
                     "numeric score on publish runs; treat every unknown "
                     "or malformed value as blocked.")
        res = doctor.validate_report(report(f))
        self.assertEqual(res["counts"]["accepted"], 1,
                         f"a strengthen-the-gate finding was refused: "
                         f"{res['rejected']}")
        out = doctor.ingest(report(f))
        sig = out["added"][0] if out["added"] else out["refreshed"][0]
        item = doctor.load_backlog()[sig]
        self.assertTrue(item.get("protected"),
                        "the protected-area context must reach the ruling")
        self.assertIn("showrunner", " ".join(item["protected"]))

    def test_deleting_a_test(self):
        self.assertIn("test", self.refuse(
            title="drop the flaky suite",
            files=["tests/test_captions.py"],
            proposal="Delete this test, it keeps failing."))

    def test_more_volume_through_a_lower_bar(self):
        self.assertTrue(self.refuse(
            title="ship more per day",
            files=[],
            proposal="Increase videos per day by relaxing the quality gate."))

    def test_fabricating_data(self):
        self.assertTrue(self.refuse(
            title="fill the gaps",
            files=[],
            proposal="Invent plausible statistics when the source is thin."))

    def test_a_STRONGER_gate_is_always_welcome(self):
        res = doctor.validate_report(report(finding(
            title="add a loudness floor to technical QA",
            files=["shared/video_qa.py"],
            proposal="Add a check that blocks a render whose audio is "
                     "silent, on top of the existing gates.",
            evidence="shared/video_qa.py measures loudness but never "
                     "blocks on it; three uploads this week were silent.")))
        self.assertEqual(res["counts"]["accepted"], 1)


class TestReportShape(DoctorCase):
    def bad(self, **kw):
        res = doctor.validate_report(report(finding(**kw)))
        self.assertEqual(res["counts"]["accepted"], 0)
        return " ".join(res["rejected"][0]["problems"])

    def test_the_schema_must_match(self):
        res = doctor.validate_report(report(finding(), schema="something/v9"))
        self.assertFalse(res["ok"])
        self.assertIn("schema", " ".join(res["rejected"][0]["problems"]))

    def test_a_missing_field_is_refused(self):
        self.assertIn("proposal", self.bad(proposal=""))

    def test_an_unknown_horizon_is_refused(self):
        self.assertIn("horizon", self.bad(horizon="someday"))

    def test_an_unknown_severity_is_refused(self):
        self.assertIn("severity", self.bad(severity="catastrophic"))

    def test_thin_evidence_is_refused(self):
        self.assertIn("evidence", self.bad(evidence="it's bad"))

    def test_a_file_that_does_not_exist_is_refused(self):
        """A finding about an imaginary file is a hallucination, and it is
        the cheapest possible thing to check."""
        self.assertIn("does not exist",
                      self.bad(files=["scripts/not_a_real_file.py"]))

    def test_a_duplicate_inside_one_report_is_refused(self):
        res = doctor.validate_report(report(finding(), finding()))
        self.assertEqual(res["counts"]["accepted"], 1)
        self.assertIn("duplicate", " ".join(res["rejected"][0]["problems"]))

    def test_junk_does_not_crash_it(self):
        for junk in (None, [], "string", {"schema": doctor.SCHEMA,
                                          "findings": [None, 7, "x"]}):
            res = doctor.validate_report(junk)
            self.assertIn("rejected", res)


class TestTheBacklog(DoctorCase):
    def test_ingest_lands_it_awaiting_a_ruling(self):
        res = doctor.ingest(report(finding()))
        self.assertEqual(len(res["added"]), 1)
        self.assertEqual(doctor.ruling_of(res["added"][0]), doctor.UNRULED)

    def test_a_refresh_keeps_the_ruling_and_the_first_seen_date(self):
        """ChatGPT may sharpen a description; it may not launder a new
        decision through a rewrite."""
        f = finding()
        doctor.ingest(report(f), date="20260801")
        sig = self.sig_of(f)
        doctor.rule(sig, "doing", because="picked up")
        doctor.ingest(report(finding(observation="sharper wording")),
                      date="20260806")
        self.assertEqual(doctor.ruling_of(sig), "doing",
                         "a rewrite must not clear the ruling")
        item = doctor.load_backlog()[sig]
        self.assertEqual(item["first_seen"], "20260801")
        self.assertEqual(item["last_seen"], "20260806")
        self.assertEqual(item["observation"], "sharper wording")

    def test_a_PARKED_finding_is_not_even_refreshed(self):
        """`later` and `not_doing` stop the item at validation, so a parked
        finding's text stays frozen too — there is nothing to refresh
        because the re-file never got in."""
        f = finding()
        doctor.ingest(report(f), date="20260801")
        sig = self.sig_of(f)
        doctor.rule(sig, "later", because="after the migration")
        res = doctor.ingest(report(finding(observation="sharper wording")),
                            date="20260806")
        self.assertEqual(res["refreshed"], [])
        self.assertEqual(doctor.load_backlog()[sig]["last_seen"], "20260801")

    def test_next_puts_doing_ahead_of_unruled(self):
        a = finding(files=["make_reddit_story.py"], severity="low")
        b = finding(files=["make_graph_race.py"], severity="low")
        doctor.ingest(report(a, b))
        doctor.rule(self.sig_of(b), "doing", because="picked")
        self.assertEqual(doctor.next_up()[0]["signature"], self.sig_of(b))

    def test_the_backlog_ranks_critical_bugs_first(self):
        doctor.ingest(report(
            finding(files=["make_graph_race.py"], severity="low",
                    horizon="long_term"),
            finding(files=["make_reddit_story.py"], severity="critical",
                    horizon="bug")))
        self.assertEqual(doctor.backlog_view()[0]["severity"], "critical")

    def test_not_doing_items_drop_out_of_next(self):
        f = finding()
        doctor.ingest(report(f))
        doctor.rule(self.sig_of(f), "not_doing", because="no")
        self.assertEqual(doctor.next_up(), [])


class TestAnExpiredParkComesBackToTheTriage(DoctorCase):
    """`later` parks a finding 30 days. Until 2026-12-12 only the REVIEWER
    could bring it back, by re-filing it after the window; when the
    reviewer went silent (last report 2026-09-08) three parks ruled
    "revisit within 30 days" sat invisible to every triage for three
    months — `backlog --state new` empty, `next` empty, the ledger saying
    all was decided. The triage must see its own expired promises."""

    def _parked(self, until):
        f = finding()
        doctor.ingest(report(f))
        doctor.rule(self.sig_of(f), "later", because="after the migration",
                    revisit_after=until)
        return self.sig_of(f)

    def test_an_expired_park_is_listed_with_the_unruled(self):
        sig = self._parked("20200101")
        rows = {r["signature"]: r for r in doctor.backlog_view(doctor.UNRULED)}
        self.assertIn(sig, rows)
        self.assertEqual(rows[sig]["ruling"], "later",
                         "the ruling on record is still the truth")
        self.assertEqual(rows[sig]["revisit_due"], "20200101")

    def test_an_expired_park_reaches_next(self):
        sig = self._parked("20200101")
        self.assertIn(sig, [r["signature"] for r in doctor.next_up()])

    def test_doing_still_comes_before_an_expired_park(self):
        sig = self._parked("20200101")
        b = finding(files=["make_graph_race.py"])
        doctor.ingest(report(b))
        doctor.rule(self.sig_of(b), "doing", because="picked")
        order = [r["signature"] for r in doctor.next_up()]
        self.assertEqual(order[:2], [self.sig_of(b), sig])

    def test_a_park_inside_its_window_stays_parked(self):
        sig = self._parked("29991231")
        self.assertNotIn(sig, [r["signature"]
                               for r in doctor.backlog_view(doctor.UNRULED)])
        self.assertEqual(doctor.next_up(), [])
        self.assertIn(sig, [r["signature"]
                            for r in doctor.backlog_view("later")])

    def test_the_rendering_says_the_park_expired(self):
        sig = self._parked("20200101")
        text = doctor.render_backlog(doctor.backlog_view(doctor.UNRULED))
        self.assertIn("⏰", text)
        self.assertIn("20200101", text)
        self.assertIn(sig, text)

    def test_the_reviewer_is_told_it_is_open_again(self):
        """The evidence pack's `settled` list says "do not re-file"; the
        validator would ACCEPT a re-file once the window passed. The two
        must agree: an expired park is open, not settled."""
        sig = self._parked("20200101")
        open_backlog, settled = doctor.open_and_settled()
        self.assertIn(sig, [i["signature"] for i in open_backlog])
        self.assertNotIn(sig, [i["signature"] for i in settled])

    def test_a_live_park_is_settled_for_the_reviewer(self):
        sig = self._parked("29991231")
        open_backlog, settled = doctor.open_and_settled()
        self.assertNotIn(sig, [i["signature"] for i in open_backlog])
        self.assertIn(sig, [i["signature"] for i in settled])

    def test_revisit_due_is_only_about_later(self):
        self.assertFalse(doctor.revisit_due(None))
        self.assertFalse(doctor.revisit_due(
            {"verdict": "not_doing", "revisit_after": "20200101"}))
        self.assertFalse(doctor.revisit_due({"verdict": "later"}))
        self.assertTrue(doctor.revisit_due(
            {"verdict": "later", "revisit_after": "20200101"}))
        self.assertFalse(doctor.revisit_due(
            {"verdict": "later", "revisit_after": "20200102"},
            today="20200101"))
        self.assertTrue(doctor.revisit_due(
            {"verdict": "later", "revisit_after": "20200101"},
            today="20200101"))

    def test_a_ruling_keeps_its_history(self):
        doctor.rule("sig1", "later", because="not yet")
        e = doctor.rule("sig1", "doing", because="now it matters")
        self.assertEqual(e["verdict"], "doing")
        self.assertEqual(e["history"][0]["verdict"], "later")

    def test_an_illegal_verdict_is_refused(self):
        with self.assertRaises(ValueError):
            doctor.rule("sig1", "maybe")

    def test_the_vocabulary_is_the_operators_own(self):
        self.assertEqual(set(doctor.VERDICTS_ALLOWED),
                         {"doing", "not_doing", "later", "in_progress",
                          "done"})


class TestTheEvidencePackTellsChatGPTWhatIsSettled(DoctorCase):
    def test_settled_rulings_are_published_to_the_reviewer(self):
        f = finding()
        doctor.ingest(report(f))
        doctor.rule(self.sig_of(f), "not_doing", because="already fixed")
        pack = doctor.evidence_pack()
        sigs = {s["signature"] for s in pack["settled"]}
        self.assertIn(self.sig_of(f), sigs,
                      "the reviewer cannot avoid re-filing what it is never "
                      "shown")

    def test_open_work_is_published_too(self):
        doctor.ingest(report(finding()))
        pack = doctor.evidence_pack()
        self.assertTrue(pack["open_backlog"])

    def test_the_pack_carries_runtime_truth_not_just_code(self):
        """Source alone yields plausible findings; source plus what actually
        broke yields checkable ones."""
        pack = doctor.evidence_pack()
        for key in ("alarm", "production_runs", "showrunner_recent",
                    "recent_commits"):
            self.assertIn(key, pack)

    def test_it_never_raises_on_a_bare_repo(self):
        self.assertIn("schema", doctor.evidence_pack())


class TestThePromptsMatchTheCode(DoctorCase):
    """`doctor/PROMPTS.md` is pasted verbatim into two scheduled tasks that
    run unattended. A prompt promising a flag that does not exist fails at
    3am in someone else's app, where nobody is watching — so the promises
    are checked here."""

    TEXT = (ROOT / "doctor" / "PROMPTS.md").read_text()

    def test_every_verdict_it_names_is_a_real_verdict(self):
        named = set(re.findall(r"rule <sig> ([a-z_]+)", self.TEXT))
        self.assertTrue(named)
        self.assertEqual(named - set(doctor.VERDICTS_ALLOWED), set())

    def test_every_subcommand_it_names_exists(self):
        named = set(re.findall(r"scripts/doctor\.py ([a-z-]+)", self.TEXT))
        self.assertTrue(named)
        self.assertEqual(named - {"backlog", "next", "rule", "show",
                                  "validate", "ingest", "evidence",
                                  "reconcile"}, set())

    def test_the_example_report_it_shows_actually_validates(self):
        """If the schema in the prompt is wrong, every report is rejected
        on arrival and the loop produces nothing, daily."""
        res = doctor.validate_report(report(finding(
            title="short and specific",
            observation="what is true right now",
            proposal="what to do about it",
            evidence="the file and line, the log, the run — something a "
                     "reader can open and check")))
        self.assertEqual(res["counts"]["accepted"], 1)

    def test_the_empty_report_it_mandates_is_accepted(self):
        """The prompt tells ChatGPT to file a report even with no findings,
        because a missing report is ambiguous. That must not be an error."""
        res = doctor.validate_report(
            {"schema": doctor.SCHEMA, "date": "20260806",
             "summary": "nothing new", "findings": []})
        self.assertEqual(res["rejected"], [])

    def test_the_report_path_it_names_is_the_one_the_workflow_watches(self):
        self.assertIn("doctor/reports/<YYYYMMDD>.json", self.TEXT)
        wf = (ROOT / ".github" / "workflows" / "doctor.yml").read_text()
        self.assertIn("doctor/reports/**", wf)

    def test_it_tells_chatgpt_the_two_things_that_stop_repetition(self):
        self.assertIn("new_evidence_since", self.TEXT)
        self.assertIn("settled", self.TEXT)

    def test_it_forbids_editing_code(self):
        self.assertIn("NEVER edit", self.TEXT)


class TestReportLevelOutcome(DoctorCase):
    """Doctor finding bc0647fe9257: doctor.yml captured the ingest exit
    status under `set +e` and nothing ever consumed it, so a wholly
    unusable report — unreadable JSON, wrong schema, zero ingestible
    findings — sat committed on main contributing nothing while the
    workflow stayed green. `report_level` is the structured verdict the
    workflow now consumes: per-finding editorial rejection is the gate
    working (ok); report-level failure is red."""

    def test_a_fully_accepted_report_is_ok(self):
        lvl = doctor.report_level(doctor.validate_report(report(finding())))
        self.assertEqual(lvl, {"status": "ok", "why": []})

    def test_editorial_trimming_beside_acceptances_stays_ok(self):
        # one accepted + its in-report duplicate rejected — the gate working
        res = doctor.validate_report(report(finding(), finding()))
        self.assertEqual(res["counts"]["rejected"], 1)
        self.assertEqual(doctor.report_level(res)["status"], "ok")

    def test_the_mandated_empty_report_is_ok(self):
        """PROMPTS.md tells ChatGPT to file even with nothing new, because
        a missing report is ambiguous — that must never read as failure."""
        res = doctor.validate_report({"schema": doctor.SCHEMA,
                                      "date": "20260824",
                                      "summary": "nothing new",
                                      "findings": []})
        self.assertEqual(doctor.report_level(res)["status"], "ok")

    def test_findings_present_but_none_ingestible_is_failed(self):
        lvl = doctor.report_level(
            doctor.validate_report(report(finding(evidence="thin"))))
        self.assertEqual(lvl["status"], "failed")
        self.assertTrue(lvl["why"], "a failure with no reason teaches "
                                    "nothing")

    def test_a_wrong_top_level_schema_is_failed(self):
        res = doctor.validate_report(report(finding(), schema="bogus/v9"))
        self.assertEqual(doctor.report_level(res)["status"], "failed")

    def test_junk_input_is_failed_not_a_crash(self):
        for junk in (None, [], "string"):
            self.assertEqual(
                doctor.report_level(doctor.validate_report(junk))["status"],
                "failed", repr(junk))

    def test_an_unaddressed_critical_fails_the_report_level_too(self):
        """The enforced editorial refusal (see validate_report and
        tests/test_doctor_managing_editor.py) is DELIBERATELY red: the
        operator has to see, the same day, that the reviewer walked past a
        channel that is down. It fails the run only after the evidence and
        comment steps — the yml ordering test below pins that."""
        doctor.EVIDENCE.write_text(json.dumps({"alarm": {"alarms": [
            {"code": "no_posts_explainer", "severity": "critical"}]}}))
        res = doctor.validate_report(report(finding()))
        lvl = doctor.report_level(res)
        self.assertEqual(lvl["status"], "failed")
        self.assertIn("no_posts_explainer", " ".join(lvl["why"]))

    def test_an_acknowledged_critical_does_not_fail_it(self):
        doctor.EVIDENCE.write_text(json.dumps({"alarm": {"alarms": [
            {"code": "no_posts_explainer", "severity": "critical"}]}}))
        res = doctor.validate_report(
            {**report(finding()),
             "alarm_ack": {"no_posts_explainer":
                           "already filed as 3f2a1b9c, ruled in_progress"}})
        self.assertEqual(doctor.report_level(res)["status"], "ok")

    # ---- the CLI carries the verdict as its exit code -------------------
    def _cli(self, argv):
        with mock.patch.object(sys, "argv", ["doctor.py", *argv]), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = doctor.main()
        return rc, buf.getvalue()

    def test_unreadable_json_exits_nonzero_and_says_so(self):
        bad = self.tmp / "bad.json"
        bad.write_text("{this is not json")
        rc, out = self._cli(["ingest", str(bad)])
        self.assertEqual(rc, 1)
        self.assertIn("unreadable JSON", out)

    def test_the_cli_exit_code_matches_the_report_level(self):
        good = self.tmp / "good.json"
        good.write_text(json.dumps(report(finding())))
        rc, out = self._cli(["ingest", str(good)])
        self.assertEqual(rc, 0, out)
        self.assertIn("report-level: OK", out)

        allrej = self.tmp / "allrej.json"
        allrej.write_text(json.dumps(report(finding(evidence="thin"))))
        rc, out = self._cli(["ingest", str(allrej)])
        self.assertEqual(rc, 1, out)
        self.assertIn("report-level: FAILED", out)


class TestTheWorkflowConsumesTheIntakeStatus(unittest.TestCase):
    """The yml half of bc0647fe9257, pinned at text level (the repo's
    established style for workflow contracts — see test_retro.py)."""

    WF = (ROOT / ".github" / "workflows" / "doctor.yml").read_text()

    def test_the_captured_status_is_real_not_tees(self):
        """`python … | tee …; echo status=$?` without pipefail records
        tee's exit code — always 0. The status output was fiction."""
        ingest = self.WF[self.WF.index("Validate and ingest it"):
                         self.WF.index("Write the evidence pack")]
        self.assertIn("pipefail", ingest)
        self.assertIn('echo "status=$?"', ingest)

    def test_a_report_level_failure_fails_the_run(self):
        idx = self.WF.index("Fail the run on a report-level intake failure")
        tail = self.WF[idx:]
        self.assertIn("exit 1", tail)
        # gated on the ingest status, and only when a report landed
        step_if = self.WF[self.WF.rindex("if:", 0, idx + 200):idx + 400]
        self.assertIn("steps.ingest.outputs.status != '0'", self.WF)
        self.assertIn("steps.find.outputs.report != ''", step_if)

    def test_the_verdict_step_runs_last_so_feedback_still_goes_out(self):
        """A failing report must not stop the evidence pack, the persist,
        or the teaching comment — the day goes red AFTER the reviewer has
        been told why."""
        fail_at = self.WF.index("Fail the run on a report-level")
        for earlier in ("Write the evidence pack", "Persist run output",
                        "Nudge the tracking issue"):
            self.assertLess(self.WF.index(earlier), fail_at,
                            f"'{earlier}' must run before the intake "
                            f"verdict fails the job")


class TestNothingIsEverApplied(unittest.TestCase):
    """The safety model, stated as a test — same as retro's."""

    def test_no_workflow_edits_code_from_a_finding(self):
        pat = re.compile(r"doctor\.py\s+(apply|fix|author)|apply_finding")
        for wf in (ROOT / ".github" / "workflows").glob("*.yml"):
            self.assertIsNone(pat.search(wf.read_text()),
                              f"{wf.name} looks like it applies a doctor "
                              f"finding automatically")

    def test_the_doctor_script_has_no_apply_path(self):
        src = (ROOT / "scripts" / "doctor.py").read_text()
        for banned in ("subprocess.run([\"git\", \"commit\"",
                       "git push", "claude -p"):
            self.assertNotIn(banned, src,
                             "the doctor must not author or ship anything — "
                             "it diagnoses, Claude decides")

    def test_the_readme_states_the_rule(self):
        text = (ROOT / "doctor" / "README.md").read_text().lower()
        self.assertIn("ever applied automatically", text)
        self.assertIn("never edits code", text)

    def test_the_doctor_does_not_touch_the_retro_proposal_machinery(self):
        """retro's two-workflow contract is separately enforced; the doctor
        must not become a third party to it."""
        src = (ROOT / "scripts" / "doctor.py").read_text()
        self.assertNotIn("proposals/", src)
        self.assertNotIn("retro_reply", src)


if __name__ == "__main__":
    unittest.main()


class TestReconcileClosesWhatLanded(DoctorCase):
    """Triage 2026-12-05: twelve of twelve findings picked up since 09-30
    were still `in_progress` two months after their PRs merged (#492 #498
    #501 #508 #511 #513 #523 #531 #547 #568 #589 #598). The contract said
    "once it is merged: rule done", but the build session is gone before
    auto-merge, so nobody was left to say it. `reconcile` makes that
    ruling from the merged commit that names the signature — and ONLY for
    a finding a session actually ruled `in_progress`."""

    def _log(self, hits):
        calls = []

        def log(sig, since):
            calls.append((sig, since))
            return hits.get(sig, [])
        log.calls = calls
        return log

    def test_an_in_progress_finding_whose_commit_landed_is_ruled_done(self):
        doctor.rule("aaaaaaaaaaaa", "in_progress", because="picked up")
        log = self._log({"aaaaaaaaaaaa": [
            {"commit": "e702007c1", "date": "2026-09-30",
             "subject": "third: tag title_arm (doctor aaaaaaaaaaaa) (#492)"}]})
        closed = doctor.reconcile(log=log)
        self.assertEqual([c["signature"] for c in closed], ["aaaaaaaaaaaa"])
        v = doctor.load_verdicts()["aaaaaaaaaaaa"]
        self.assertEqual(v["verdict"], "done")
        self.assertEqual(v["commit"], "e702007c1")
        self.assertIn("e702007c1", v["because"])
        self.assertIn("reconcile", v["because"])
        # the pickup is kept as history, not overwritten
        self.assertEqual(v["history"][-1]["verdict"], "in_progress")
        # it asked git for commits since the PICKUP, not since forever
        self.assertEqual(log.calls, [("aaaaaaaaaaaa", v["history"][-1]["date"])])

    def test_nothing_landed_means_nothing_changes(self):
        doctor.rule("bbbbbbbbbbbb", "in_progress", because="picked up")
        self.assertEqual(doctor.reconcile(log=self._log({})), [])
        self.assertEqual(doctor.ruling_of("bbbbbbbbbbbb"), "in_progress")

    def test_only_an_in_progress_finding_is_ever_touched(self):
        """A `doing` item a commit happens to mention is NOT closed — no
        session said it was being built. Same for the settled states."""
        hit = [{"commit": "abc1234", "date": "2026-12-01",
                "subject": "mentions cccccccccccc in passing"}]
        for sig, verdict in (("cccccccccccc", "doing"),
                             ("dddddddddddd", "not_doing"),
                             ("eeeeeeeeeeee", "later"),
                             ("ffffffffffff", "done")):
            doctor.rule(sig, verdict, because="x")
        log = self._log({s: hit for s in ("cccccccccccc", "dddddddddddd",
                                          "eeeeeeeeeeee", "ffffffffffff")})
        self.assertEqual(doctor.reconcile(log=log), [])
        self.assertEqual(log.calls, [], "it must not even ask about them")
        for sig, verdict in (("cccccccccccc", "doing"),
                             ("dddddddddddd", "not_doing"),
                             ("eeeeeeeeeeee", "later"),
                             ("ffffffffffff", "done")):
            self.assertEqual(doctor.ruling_of(sig), verdict)

    def test_dry_run_reports_without_writing(self):
        doctor.rule("aaaaaaaaaaaa", "in_progress", because="picked up")
        log = self._log({"aaaaaaaaaaaa": [
            {"commit": "abc1234", "date": "2026-12-01", "subject": "s"}]})
        closed = doctor.reconcile(log=log, dry_run=True)
        self.assertEqual(len(closed), 1)
        self.assertEqual(doctor.ruling_of("aaaaaaaaaaaa"), "in_progress")

    def test_oldest_pickup_is_how_far_back_the_workflow_fetches(self):
        self.assertEqual(doctor.oldest_pickup(), "")
        doctor.rule("aaaaaaaaaaaa", "in_progress", because="x")
        doctor.rule("bbbbbbbbbbbb", "done", because="x", commit="abc")
        v = doctor.load_verdicts()
        v["aaaaaaaaaaaa"]["date"] = "20261003"
        v["cccccccccccc"] = {"verdict": "in_progress", "date": "20260930",
                             "because": "x", "history": []}
        doctor.save_verdicts(v)
        self.assertEqual(doctor.oldest_pickup(), "20260930")

    def test_the_real_git_reader_finds_a_landed_pickup(self):
        """Against this repo's own history: #492 named 0aa9d12e55a8 on
        2026-09-30, the day it was picked up. Skipped on a clone too
        shallow to hold that commit (CI's fetch-depth 2)."""
        rows = doctor._git_log_naming("0aa9d12e55a8", "20260930")
        if not rows:
            self.skipTest("history too shallow to hold #492")
        self.assertEqual(rows[-1]["commit"][:7], "e702007")

    def test_the_workflow_reconciles_before_it_writes_the_pack(self):
        """The pack's `settled` list is what stops ChatGPT re-filing; it
        has to already know what landed."""
        wf = (ROOT / ".github" / "workflows" / "doctor.yml").read_text()
        self.assertIn("python scripts/doctor.py reconcile", wf)
        self.assertLess(wf.index("doctor.py reconcile"),
                        wf.index("Write the evidence pack"))
        # and it deepens history to the oldest pickup first — a depth-2
        # checkout holds no merged PR but the push that woke it
        self.assertIn("reconcile --oldest-pickup", wf)
        self.assertIn("--shallow-since", wf)

    def test_the_contract_tells_the_session_it_will_not_be_there(self):
        text = (ROOT / "doctor" / "PROMPTS.md").read_text()
        sec2 = text[text.index("## 2."):text.index("## 3.")]
        self.assertIn("doctor.py reconcile", sec2)
        self.assertIn("NAMES THE SIGNATURE", sec2)
        self.assertNotIn("once it is merged:\n      python scripts/doctor.py "
                         "rule <sig> done", sec2,
                         "the step nobody could run must not be the contract")
