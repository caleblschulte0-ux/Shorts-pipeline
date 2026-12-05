"""Tests for the authoring takeover — ChatGPT as the brain for a dead day.

The takeover is only safe if three things hold: the brief asks for the right
thing (2+2+2, not six of one), the gate that accepts ChatGPT's work is the
same gate the renderers enforce, and a malformed package is quarantined
rather than promoted. Anything that reaches `state/trending_packages/` gets
rendered and uploaded, so "trust but verify" is the whole design.

    python -m unittest tests.test_authoring_takeover -v
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))   # APPEND: see note below

from shared import authoring_brief as brief          # noqa: E402
from shared import exchange_bundle as xb             # noqa: E402
from tests.test_package_schema import (               # noqa: E402
    graph_pkg, reddit_pkg, text_card_pkg)

import ingest_authored as ing                        # noqa: E402


# --------------------------------------------------------------------------
# These tests are about MECHANISM, not about today's operator ruling. They run
# against a fixture registry carrying the mix they were written for, so a
# future mix change in config/channel_registry.json breaks only the tests that
# are ABOUT the ruling (tests/test_channel_registry.py) instead of these.
# --------------------------------------------------------------------------
from tests.registry_fixture import LEGACY_MIX, registry   # noqa: E402

_FIXTURE = None


def setUpModule():
    global _FIXTURE
    _FIXTURE = registry(LEGACY_MIX)
    _FIXTURE.__enter__()


def tearDownModule():
    if _FIXTURE is not None:
        _FIXTURE.__exit__(None, None, None)


class TestBrief(unittest.TestCase):
    def test_empty_day_asks_for_the_full_222_slate(self):
        req = brief.build_request("20260801", "trending", have_packages=[],
                                  target=6)
        self.assertEqual(req["write"], 6)
        self.assertEqual(req["mix"], {"reddit_story": 2, "text_card": 2,
                                      "graph_race": 2})

    def test_partial_day_asks_only_for_the_shortfall(self):
        have = [reddit_pkg(slug="alpha-tale"), reddit_pkg(slug="bravo-tale"),
                text_card_pkg(slug="charlie-card")]
        req = brief.build_request("20260801", "trending", have_packages=have,
                                  target=6)
        self.assertEqual(req["write"], 3)
        self.assertEqual(req["mix"],
                         {"reddit_story": 0, "text_card": 1, "graph_race": 2})

    def test_brief_carries_the_full_spec_for_every_format(self):
        req = brief.build_request("20260801", "trending")
        for fmt in ("reddit_story", "text_card", "graph_race"):
            spec = req["formats"][fmt]
            self.assertTrue(spec["required"])
            self.assertTrue(spec["rules"])
            self.assertIn("renderer", spec)

    def test_brief_forbids_writing_straight_into_the_slate(self):
        req = brief.build_request("20260801", "trending")
        self.assertIn("state/trending_packages", req["where"]["never"])

    def test_brief_names_the_graph_drama_gate(self):
        """The renderer hard-refuses small numbers. If the brief doesn't say
        so, ChatGPT writes charts that are silently dropped.

        This used to pin the thresholds by VALUE ("1,000", "3x") — which is
        the disease, not the cure: the gate moved to 50 / 5.0x and both this
        test and the brief kept agreeing on the stale numbers. The 2026-08-06
        Routine had to go read the engine's code to learn the real bar. The
        rule is now GENERATED from the gate's constants; what this test pins
        is that the generation stays live."""
        from engines import chart_race as cr
        rules = " ".join(brief.FORMAT_SPECS["graph_race"]["rules"]).lower()
        self.assertIn(f"{cr.MIN_PEAK:g}", rules)
        self.assertIn(f"{cr.MIN_SWING:g}x", rules)
        self.assertIn(f"{cr.CROSSOVER_SWING:g}x", rules)
        self.assertIn("chart_race.assess", rules,
                      "the brief must point at the gate, not paraphrase it")

    def test_do_not_repeat_reads_real_recent_titles(self):
        req = brief.build_request("20260801", "trending")
        self.assertIsInstance(req["do_not_repeat"], list)

    def test_do_not_repeat_spans_the_data_channels_for_the_whole_window(self):
        """2026-10-02, "those landline videos": six days of one channel's
        package directories let the race ship four times."""
        req = brief.build_request("20260801", "trending")
        posted = json.loads((ROOT / "state/posted_log.json").read_text())["posted"]
        explainer = json.loads((ROOT / "state/explainer_posted_log.json").read_text())["posted"]
        recent_tr = [e["title"] for e in posted if e.get("posted_at", "") >= "2026-09-20"]
        recent_ex = [e["title"] for e in explainer.values() if e.get("at", "") >= "2026-09-20"]
        # The corpus strips a title (shared.near_duplicate.posted_corpus),
        # and the posted log is append-only, so a title a run once logged
        # with whitespace hanging off it (12-05, "...With Just The Four
        # Of ") is compared the way the corpus holds it.
        for t in recent_tr[-5:] + recent_ex[-5:]:
            self.assertIn(t.strip(), req["do_not_repeat"], t)
        rule = " ".join(req["hard_rules"])
        self.assertIn("NOT A STORY THE FAMILY OF CHANNELS HAS ALREADY TOLD", rule)
        self.assertIn("landline", rule)


class TestBundleMode(unittest.TestCase):
    def test_normal_day_is_punch_up_mode(self):
        b = xb.build_bundle("20260801", [], [])
        self.assertEqual(b["mode"], "punch_up")
        self.assertNotIn("authoring_request", b)

    def test_takeover_flips_mode_and_leads_with_the_authoring_job(self):
        req = brief.build_request("20260801", "trending")
        b = xb.build_bundle("20260801", [], [], req)
        self.assertEqual(b["mode"], "author")
        self.assertEqual(b["counts"]["to_author"], 6)
        first = b["instructions"]["two_jobs"][0]
        self.assertTrue(first.startswith("0. AUTHOR THE DAY"))

    def test_takeover_keeps_the_media_and_punchup_jobs(self):
        """A partial day still wants its existing packages punched up."""
        req = brief.build_request("20260801", "trending")
        b = xb.build_bundle("20260801", [], [], req)
        joined = " ".join(b["instructions"]["two_jobs"])
        self.assertIn("MEDIA", joined)
        self.assertIn("PUNCH-UP", joined)


class IngestTestCase(unittest.TestCase):
    """Redirect the bundle root and the package dir into a temp tree."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="takeover-"))
        self._saved_root = xb.BUNDLE_ROOT
        self._saved_dirs = dict(ing.PACKAGE_DIRS)
        self._saved_ing_root = ing.ROOT
        xb.BUNDLE_ROOT = self.tmp / "exchange" / "bundles"
        ing.ROOT = self.tmp
        ing.PACKAGE_DIRS["trending"] = "state/trending_packages"
        (self.tmp / "state" / "trending_packages").mkdir(parents=True)
        xb.bundle_dir("20260801").mkdir(parents=True)

    def tearDown(self):
        xb.BUNDLE_ROOT = self._saved_root
        ing.ROOT = self._saved_ing_root
        ing.PACKAGE_DIRS.clear()
        ing.PACKAGE_DIRS.update(self._saved_dirs)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_response(self, authored: list[dict], **extra) -> None:
        body = {"schema": "x", "authored": authored}
        body.update(extra)
        (xb.bundle_dir("20260801") / "response.json").write_text(
            json.dumps(body))

    def day_files(self) -> list[Path]:
        d = self.tmp / "state" / "trending_packages" / "20260801"
        return sorted(d.glob("*.json")) if d.is_dir() else []


class TestIngest(IngestTestCase):
    def test_promotes_a_clean_slate_from_response_json(self):
        self.write_response([reddit_pkg(slug="alpha-tale"), reddit_pkg(slug="bravo-tale"),
                             text_card_pkg(slug="charlie-card"), text_card_pkg(slug="delta-card"),
                             graph_pkg(slug="echo-chart"), graph_pkg(slug="foxtrot-chart")])
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(len(report["promoted"]), 6)
        self.assertEqual(report["rejected"], [])
        self.assertEqual(len(self.day_files()), 6)

    def test_promoted_packages_are_marked_as_chatgpt_authored(self):
        self.write_response([reddit_pkg(slug="alpha-tale")])
        ing.ingest("20260801", "trending", target=6)
        pkg = json.loads(self.day_files()[0].read_text())
        self.assertEqual(pkg["_authored_by"], "chatgpt-takeover")

    def test_loose_files_are_also_read(self):
        d = xb.bundle_dir("20260801") / "authored"
        d.mkdir(parents=True)
        (d / "01_loose.json").write_text(json.dumps(reddit_pkg(slug="loose")))
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(len(report["promoted"]), 1)

    def test_broken_substring_is_quarantined_not_promoted(self):
        bad = reddit_pkg(slug="bad")
        bad["shots"][0]["phrase"] = "this phrase is nowhere in the script"
        self.write_response([bad, reddit_pkg(slug="good")])
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(len(report["promoted"]), 1)
        self.assertEqual(len(report["rejected"]), 1)
        self.assertIn("shot.phrase",
                      " ".join(report["rejected"][0]["problems"]))
        self.assertEqual(len(self.day_files()), 1,
                         "a package that fails validation reached the slate")

    def test_graph_with_mismatched_series_is_quarantined(self):
        bad = graph_pkg(slug="bad-graph")
        bad["series"][0]["values"] = bad["series"][0]["values"][:-2]
        self.write_response([bad])
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(report["promoted"], [])
        self.assertIn("values for", " ".join(report["rejected"][0]["problems"]))

    def test_unknown_format_is_quarantined(self):
        self.write_response([{"slug": "mystery", "title": "T",
                              "script": "words " * 200, "shots": []}])
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(report["promoted"], [])
        self.assertIn("not registered",
                      " ".join(report["rejected"][0]["problems"]))

    def test_a_title_already_posted_on_the_channel_is_not_promoted(self):
        """2026-09-29: four takeover graph_race packages repeated August
        titles. known_titles only saw the last few package DIRECTORIES, so
        they were promoted, and the renderer then refused to re-upload them
        — four empty slots. The posted log is what knows."""
        old = graph_pkg(slug="old-chart")
        (self.tmp / "state" / "posted_log.json").write_text(json.dumps(
            {"posted": [{"title": old["title"].upper(),
                         "posted_at": "2026-08-17T09:53:19Z",
                         "video_url": "https://youtube.com/shorts/U2J2nQdOo-c"}]}))
        self.write_response([old, reddit_pkg(slug="new-tale")])
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(len(report["promoted"]), 1)
        problems = " ".join(report["rejected"][0]["problems"])
        self.assertIn("already POSTED", problems)
        self.assertIn("U2J2nQdOo-c", problems)

    def test_the_same_story_under_a_new_title_is_not_promoted(self):
        """The landline race, fourth telling: a different title, a sibling
        ITU series — refused at promotion because a data channel already
        told it inside the window."""
        new = graph_pkg(slug="cord-lost")
        new["title"] = "The Cord Lost The World"
        new["hook"] = "Mobile lines buried landlines."
        new["series"][0]["name"] = "Mobile cellular"
        new["series"][1]["name"] = "Fixed telephone"
        (self.tmp / "state" / "explainer_posted_log.json").write_text(json.dumps(
            {"posted": {"mobile-broadband": {
                "title": "Mobile Broadband Left Fixed Lines Behind",
                "at": "2026-09-26T12:59:32+00:00", "state": "posted",
                "url": "https://youtube.com/shorts/MljwI_YJqj8"}}}))
        self.write_response([new, reddit_pkg(slug="new-tale")])
        from datetime import datetime, timezone
        from shared import near_duplicate as nd
        real = nd.posted_corpus
        with unittest.mock.patch.object(
                nd, "posted_corpus",
                lambda **kw: real(**dict(kw, now=datetime(2026, 10, 2, tzinfo=timezone.utc)))), \
                unittest.mock.patch("shared.script_generator._call_llm", return_value="NONE"):
            report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual([p for p in report["promoted"]].__len__(), 1)
        problems = " ".join(report["rejected"][0]["problems"])
        self.assertIn("same story", problems)
        self.assertIn("Mobile Broadband Left Fixed Lines Behind", problems)

    def test_duplicate_slug_within_one_response_is_caught(self):
        self.write_response([reddit_pkg(slug="same-slug-twice"), reddit_pkg(slug="same-slug-twice")])
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(len(report["promoted"]), 1)
        self.assertEqual(len(report["rejected"]), 1)

    def test_does_not_overflow_the_slate(self):
        existing = self.tmp / "state" / "trending_packages" / "20260801"
        existing.mkdir(parents=True, exist_ok=True)
        for i in range(5):
            (existing / f"0{i + 1}_have.json").write_text(
                json.dumps(reddit_pkg(slug=f"have-{i}")))
        self.write_response([reddit_pkg(slug=f"newcomer-{i}") for i in range(4)])
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(len(report["promoted"]), 1)
        self.assertEqual(len(report["rejected"]), 3)
        self.assertEqual(len(self.day_files()), 6)

    def test_promotion_never_clobbers_an_existing_package(self):
        existing = self.tmp / "state" / "trending_packages" / "20260801"
        existing.mkdir(parents=True, exist_ok=True)
        (existing / "01_have.json").write_text(json.dumps(
            reddit_pkg(slug="have")))
        self.write_response([reddit_pkg(slug="new-one")])
        ing.ingest("20260801", "trending", target=6)
        names = [p.name for p in self.day_files()]
        self.assertIn("01_have.json", names)
        self.assertEqual(len(names), 2)

    def test_path_traversal_slug_cannot_escape_the_day_directory(self):
        evil = reddit_pkg(slug="../../../../etc/passwd")
        self.write_response([evil])
        ing.ingest("20260801", "trending", target=6)
        for p in self.day_files():
            self.assertTrue(
                str(p).startswith(str(self.tmp)),
                f"authored package escaped the tree: {p}")

    def test_six_of_one_format_is_flagged(self):
        self.write_response([reddit_pkg(slug=f"revenge-story-{i}") for i in range(6)])
        report = ing.ingest("20260801", "trending", target=6)
        self.assertTrue(any("one format" in g
                            for g in report["slate_problems"]),
                        "the 6-of-one regression was not flagged")

    def test_no_authored_packages_is_a_clean_no_op(self):
        report = ing.ingest("20260801", "trending", target=6)
        self.assertEqual(report["offered"], 0)
        self.assertEqual(report["promoted"], [])
        self.assertEqual(self.day_files(), [])

    def test_dry_run_writes_nothing(self):
        self.write_response([reddit_pkg(slug="alpha-tale")])
        report = ing.ingest("20260801", "trending", target=6, dry_run=True)
        self.assertEqual(report["promoted"], ["alpha-tale"])
        self.assertEqual(self.day_files(), [])


class TestGateIsTheSameEverywhere(unittest.TestCase):
    """The brief, the validator, and the ingest must agree on validity —
    if they drift, we ask for one thing and accept another."""

    def test_validate_authored_uses_the_shared_structural_gate(self):
        from shared import package_schema as buf
        bad = text_card_pkg(slug="xray-card")
        bad["highlights"].append("not in the text")
        self.assertEqual(brief.validate_authored(bad),
                         buf.structural_problems(bad))

    def test_takeover_allows_todays_language_the_staleness_gate_refuses(self):
        """The staleness gate wants language that keeps; a takeover slate is
        FOR today, so 'this morning' is correct there and promotion must not
        reject it. Two gates, deliberately different, on purpose."""
        from shared import package_schema as buf
        pkg = text_card_pkg(slug="breaking-thing")
        pkg["text"] = "It happened this morning.\n\n" + pkg["text"]
        self.assertFalse(buf.eligible(pkg)[0])          # staleness: refused
        self.assertEqual(brief.validate_authored(pkg), [])  # takeover: fine


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestSubscriptionIsFullyDead(unittest.TestCase):
    """The scenario the takeover actually exists for: no Claude Routine, no
    in-CI brain — and, in the worst case, no Phase A either, so no bundle.
    ChatGPT is the only thing still running.

    Runs the REAL scripts as subprocesses against a scratch date, because
    what matters here is the process exit path, not a mocked function."""

    DATE = "29991228"

    def setUp(self):
        self.bundle = ROOT / "exchange" / "bundles" / self.DATE
        self.day = ROOT / "state" / "trending_packages" / self.DATE
        self._clean()
        self.bundle.mkdir(parents=True)

    def tearDown(self):
        self._clean()

    def _clean(self):
        shutil.rmtree(self.bundle, ignore_errors=True)
        shutil.rmtree(self.day, ignore_errors=True)

    def _phase_b(self):
        import subprocess
        return subprocess.run(
            [sys.executable, "scripts/exchange_phase_b.py", "--date",
             self.DATE, "--no-self-fill", "--no-punchup"],
            cwd=ROOT, capture_output=True, text=True)

    def test_no_bundle_and_nothing_authored_is_a_clean_refusal(self):
        """The rescue must not turn 'genuinely nothing happened' into a
        pretend success."""
        out = self._phase_b()
        self.assertEqual(out.returncode, 2, out.stdout)
        self.assertIn("nothing to apply", out.stdout)
        self.assertFalse(self.day.exists())

    def test_no_bundle_but_chatgpt_authored_still_ships_the_day(self):
        """Phase A never ran, so there is no bundle. ChatGPT authored the
        slate anyway (its instructions say to). Phase B used to exit 2 here
        and throw the whole day away."""
        # This runs against the REAL posted logs (cwd=ROOT), and the
        # fixture's "Streaming Overtook Cable" IS a story the channel has
        # posted — the subject guard refuses it, correctly. A race nobody
        # has told stands in for it.
        race = graph_pkg(slug="rescued-lamps", title="Lamps Overtook Candles At Home")
        race["series"][0]["name"], race["series"][1]["name"] = "Lamps", "Candles"
        (self.bundle / "response.json").write_text(json.dumps(
            {"authored": [reddit_pkg(slug="rescued-lunch-thief"),
                          text_card_pkg(slug="rescued-shrinkflation"),
                          race]}))
        out = self._phase_b()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("NO BUNDLE", out.stdout)
        self.assertIn("Rescuing:", out.stdout)
        promoted = sorted(p.name for p in self.day.glob("*.json"))
        self.assertEqual(len(promoted), 3, promoted)

    def test_claude_packages_with_no_bundle_are_still_covered(self):
        """The remaining edge: all six packages exist but Phase A died, so
        nothing ever searched for their media. Bailing would render a full
        Claude-authored slate on bare keyword stock. There is nothing for
        ChatGPT to author here — the day just needs its media pass."""
        self.day.mkdir(parents=True, exist_ok=True)
        for i in range(2):
            (self.day / f"0{i + 1}_claude.json").write_text(
                json.dumps(reddit_pkg(slug=f"claude-wrote-{i}")))
        out = self._phase_b()
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("NO BUNDLE", out.stdout)
        self.assertIn("2 already on disk", out.stdout)
        self.assertIn("shots have media", out.stdout,
                      "the existing slate never went through the media pass")

    def test_the_rescue_still_validates(self):
        """Skipping Phase A must not also skip the gate."""
        bad = graph_pkg(slug="rescued-broken")
        bad["series"][0]["values"] = bad["series"][0]["values"][:2]
        (self.bundle / "response.json").write_text(json.dumps(
            {"authored": [reddit_pkg(slug="rescued-good"), bad]}))
        out = self._phase_b()
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertEqual(len(list(self.day.glob("*.json"))), 1,
                         "an invalid package survived the rescue path")


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestChatGPTSuppliesItsOwnMedia(unittest.TestCase):
    """On a takeover day ChatGPT writes the script AND generates the
    pictures in the same pass — nothing downstream gets a second chance to
    ask it for anything. The bundle used to tell it the opposite."""

    def test_brief_carries_the_media_contract(self):
        req = brief.build_request("20260801", "trending")
        mc = req["media_contract"]
        self.assertIn("Every shot", mc["rule"])
        self.assertIn("media", mc["shape"]["shots"][0])
        self.assertTrue(any("SUPPLY THE MEDIA" in r for r in req["hard_rules"]))

    def test_takeover_note_asks_for_media_not_the_opposite(self):
        """Regression: the note used to read 'you do not need to source
        images for them', which is exactly the job we want done."""
        b = xb.build_bundle("20260801", [], [],
                            brief.build_request("20260801", "trending"))
        note = b["instructions"]["takeover_note"]
        self.assertNotIn("do not need to source", note)
        self.assertIn("supply the media", note.lower())

    def test_contract_exempts_the_formats_with_no_shots(self):
        mc = brief.MEDIA_CONTRACT
        self.assertIn("no `shots`", mc["text_card_and_graph_race"])

    def test_contract_is_honest_about_failing(self):
        self.assertIn("honest", brief.MEDIA_CONTRACT["if_you_cannot"])


class TestAuthoredMediaSurvivesIngest(IngestTestCase):
    def test_shot_media_pointers_reach_the_promoted_package(self):
        pkg = reddit_pkg(slug="with-pictures")
        pkg["shots"][0]["media"] = {
            "status": "fulfilled",
            "drive": {"file_id": "abc"},
            "image": {"sha256": "0" * 64, "format": "png"}}
        self.write_response([pkg])
        ing.ingest("20260801", "trending", target=6)
        on_disk = json.loads(self.day_files()[0].read_text())
        self.assertEqual(on_disk["shots"][0]["media"]["drive"]["file_id"],
                         "abc", "ChatGPT's own image pointer was dropped")


class TestAuthoredMediaVerification(unittest.TestCase):
    """Exercises the REAL download+verify path over file:// URLs, so the
    hash / decode / placeholder gates are genuinely run — no network, no
    mocks standing in for the thing under test."""

    def setUp(self):
        import exchange_phase_b as pb
        self.pb = pb
        self.tmp = Path(tempfile.mkdtemp(prefix="authmedia-"))
        self._saved_cache = pb.MEDIA_CACHE
        pb.MEDIA_CACHE = self.tmp / "cache"

    def tearDown(self):
        self.pb.MEDIA_CACHE = self._saved_cache
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _png(self, name: str, colorful: bool = True) -> tuple[str, str]:
        """Write a PNG, return (file:// url, sha256)."""
        import hashlib
        from PIL import Image
        im = Image.new("RGB", (64, 64))
        if colorful:
            im.putdata([(x * 3 % 256, y * 5 % 256, (x + y) % 256)
                        for y in range(64) for x in range(64)])
        path = self.tmp / name
        im.save(path)
        blob = path.read_bytes()
        return f"file://{path}", hashlib.sha256(blob).hexdigest()

    def _pointer(self, url: str, sha: str) -> dict:
        return {"status": "fulfilled", "drive": {"download_url": url},
                "image": {"sha256": sha, "format": "png"}}

    def _cover(self, pkg: dict) -> dict:
        report = {"media": {"fulfilled": 0, "self_filled": 0, "unfilled": 0}}
        self.pb.cover_authored(pkg, report, no_self_fill=True)
        return report

    def test_a_verified_pointer_is_pinned_to_the_shot(self):
        url, sha = self._png("good.png")
        pkg = reddit_pkg(slug="verified")
        pkg["shots"][0]["media"] = self._pointer(url, sha)
        report = self._cover(pkg)
        self.assertEqual(report["media"]["fulfilled"], 1)
        self.assertEqual(pkg["shots"][0]["media_origin"], "chatgpt_authored")
        self.assertEqual(pkg["shots"][0]["image_url"], url)
        self.assertEqual(pkg["shots"][0]["media_sha256"], sha)
        self.assertNotIn("/home/runner/", pkg["shots"][0]["image_url"],
                         "a disposable Phase B runner path reached the "
                         "renderer package")

    def test_a_wrong_hash_is_refused(self):
        url, _ = self._png("tampered.png")
        pkg = reddit_pkg(slug="tampered")
        pkg["shots"][0]["media"] = self._pointer(url, "f" * 64)
        report = self._cover(pkg)
        self.assertEqual(report["media"]["fulfilled"], 0)
        self.assertIsNone(pkg["shots"][0].get("image_url"))

    def test_a_flat_placeholder_is_refused(self):
        url, sha = self._png("flat.png", colorful=False)
        pkg = reddit_pkg(slug="flat")
        pkg["shots"][0]["media"] = self._pointer(url, sha)
        self.assertEqual(self._cover(pkg)["media"]["fulfilled"], 0)

    def test_the_pointer_is_consumed_not_left_on_the_package(self):
        """`media` is a transport field — it must not reach the renderer."""
        url, sha = self._png("consumed.png")
        pkg = reddit_pkg(slug="consumed")
        pkg["shots"][0]["media"] = self._pointer(url, sha)
        self._cover(pkg)
        self.assertNotIn("media", pkg["shots"][0])

    def test_shots_without_a_pointer_are_left_for_self_fill(self):
        url, sha = self._png("one.png")
        pkg = reddit_pkg(slug="partial")
        pkg["shots"][0]["media"] = self._pointer(url, sha)
        report = self._cover(pkg)
        self.assertEqual(report["media"]["fulfilled"], 1)
        self.assertEqual(report["media"]["unfilled"], len(pkg["shots"]) - 1)

    def test_entity_resolution_cannot_erase_chatgpt_media(self):
        """`enrich_package` writes `image_url: None` onto shots it cannot
        resolve. Run it AFTER pinning and it silently erases verified
        ChatGPT images — the 2026-07-30 failure shape, where 23 good images
        were discarded with every workflow green."""
        url, sha = self._png("order.png")
        pkg = reddit_pkg(slug="ordering")
        for shot in pkg["shots"]:
            shot["media"] = self._pointer(url, sha)
        report = self._cover(pkg)
        self.assertEqual(report["media"]["fulfilled"], len(pkg["shots"]))
        for shot in pkg["shots"]:
            self.assertTrue(shot.get("image_url"),
                            "a verified ChatGPT image was erased")


class TestPhaseBPersistFailuresAreLoud(unittest.TestCase):
    """Doctor finding 5a7b4694a767, ruled `doing`: Phase B's exit 0 IS the
    "ready to render" signal (module docstring), yet a per-package
    `atomic_write_json` failure was a ::warning:: and a lost
    phase_b_report.json was silently discarded — so daily.yml rendered the
    STALE pre-Phase-B packages with no audit record and everything green.
    These are fault-injection tests: the write layer is made to fail and
    the exit code has to tell the truth.

    Same real-subprocess-shaped setup as TestSubscriptionIsFullyDead (the
    no-bundle rescue path), but run in-process so `atomic_write_json` can
    be monkeypatched per test."""

    DATE = "29991229"

    def setUp(self):
        import exchange_phase_b as pb
        self.pb = pb
        self.bundle = ROOT / "exchange" / "bundles" / self.DATE
        self.day = ROOT / "state" / "trending_packages" / self.DATE
        self._clean()
        self.bundle.mkdir(parents=True)
        (self.bundle / "response.json").write_text(json.dumps(
            {"authored": [reddit_pkg(slug="persist-alpha"),
                          text_card_pkg(slug="persist-bravo")]}))

    def tearDown(self):
        self._clean()

    def _clean(self):
        shutil.rmtree(self.bundle, ignore_errors=True)
        shutil.rmtree(self.day, ignore_errors=True)

    def _run(self, fail_when=None):
        """Run Phase B in-process. `fail_when(Path) -> bool` injects an
        OSError into exactly the writes it matches; everything else uses
        the real atomic_write_json."""
        import contextlib
        import io
        from unittest import mock
        real = self.pb.atomic_write_json

        def wrapped(path, obj):
            if fail_when is not None and fail_when(Path(path)):
                raise OSError("disk full (injected by test)")
            return real(path, obj)

        argv = ["exchange_phase_b.py", "--date", self.DATE,
                "--no-self-fill", "--no-punchup"]
        with mock.patch.object(self.pb, "atomic_write_json", wrapped), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = self.pb.main()
        return rc, buf.getvalue()

    def test_all_writes_landing_is_exit_zero_and_ready(self):
        rc, out = self._run()
        self.assertEqual(rc, 0, out)
        self.assertIn("— ready to render", out)
        self.assertTrue((self.bundle / "phase_b_report.json").exists(),
                        "the audit record must exist on a green exit")

    def test_one_failed_package_write_is_nonzero_and_names_the_path(self):
        rc, out = self._run(fail_when=lambda p: "persist-alpha" in p.name)
        self.assertNotEqual(rc, 0, "a lost package write exited green")
        self.assertIn("persist-alpha", out,
                      "the failed path must be named, not summarized")
        self.assertIn("NOT ready to render", out)
        self.assertNotIn("— ready to render", out,
                         "the success banner printed on a failed persist")

    def test_a_lost_audit_record_is_nonzero(self):
        rc, out = self._run(
            fail_when=lambda p: p.name == "phase_b_report.json")
        self.assertNotEqual(rc, 0, "a lost phase_b_report.json exited green")
        self.assertIn("phase_b_report.json", out)
        self.assertIn("NOT ready to render", out)


class TestAuthoredShotCheckpointRecovery(unittest.TestCase):
    """Doctor finding ee3bb63e4024, ruled `doing`: the media worker
    checkpoints a verified image for a shot inside a package ChatGPT
    authored, and the finalizer's response then omits that shot's `media`
    pointer. The old recovery rebuilt the pointer into idx["media"] — a map
    only the bundle.requests loop reads, where an authored shot never
    appears — so the verified image was ignored and the shot fell to stock
    self-fill. End-to-end, through the real Phase B main(): the checkpoint
    alone must be enough to fill the shot, through the identical byte-level
    fetch, and the audit trail must say it came from recovery.

    Same in-process shape as TestPhaseBPersistFailuresAreLoud, plus a real
    PNG served over file:// so the sha256/decode/placeholder gates
    genuinely run."""

    DATE = "29991230"
    SLUG = "recovered-lunch-thief"
    IDENTITY = "ab" * 32          # the BUNDLE_ID sidecar Phase A would write

    def setUp(self):
        import exchange_phase_b as pb
        from shared import media_checkpoint as mc
        self.pb, self.mc = pb, mc
        self.bundle = ROOT / "exchange" / "bundles" / self.DATE
        self.day = ROOT / "state" / "trending_packages" / self.DATE
        self.tmp = Path(tempfile.mkdtemp(prefix="authrec-"))
        self._saved_cache = pb.MEDIA_CACHE
        pb.MEDIA_CACHE = self.tmp / "cache"
        self._clean()
        (self.bundle / "media-progress").mkdir(parents=True)
        # A minimal bundle + its identity sidecar: recovery must be held to
        # the current bundle identity, so the fixture provides one.
        (self.bundle / "bundle.json").write_text(json.dumps(
            {"schema": "x", "date": self.DATE, "mode": "author",
             "packages": [], "requests": []}))
        (self.bundle / "BUNDLE_ID").write_text(self.IDENTITY + "\n")
        # The finalizer authored the package but OMITTED shot.media — the
        # exact silence this recovery exists for.
        (self.bundle / "response.json").write_text(json.dumps(
            {"authored": [reddit_pkg(slug=self.SLUG)]}))

    def tearDown(self):
        self.pb.MEDIA_CACHE = self._saved_cache
        self._clean()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _clean(self):
        shutil.rmtree(self.bundle, ignore_errors=True)
        shutil.rmtree(self.day, ignore_errors=True)

    def _png(self) -> tuple[str, str, int]:
        """A real, colorful PNG on disk: (file:// url, sha256, bytes)."""
        import hashlib
        from PIL import Image
        im = Image.new("RGB", (64, 64))
        im.putdata([(x * 3 % 256, y * 5 % 256, (x + y) % 256)
                    for y in range(64) for x in range(64)])
        path = self.tmp / "recovered.png"
        im.save(path)
        blob = path.read_bytes()
        return f"file://{path}", hashlib.sha256(blob).hexdigest(), len(blob)

    def _write_checkpoint(self, shot_index=0, **over):
        mc = self.mc
        url, sha, nbytes = self._png()
        rid = mc.authored_shot_request_id(self.SLUG, shot_index)
        cp = {
            "schema": mc.SCHEMA, "schema_version": mc.SCHEMA_VERSION,
            "date": self.DATE, "bundle": {"identity": self.IDENTITY},
            "request_id": rid, "safe_request_id": mc.safe_request_id(rid),
            "request_kind": "authored_shot", "package_id": self.SLUG,
            "shot_index": shot_index, "status": "verified",
            "drive": {"file_id": "1recoveredFILE", "folder_id": "1folder",
                      "filename": mc.deterministic_filename(self.DATE, rid),
                      "download_url": url, "sharing": "anyone_with_link"},
            "image": {"sha256": sha, "bytes": nbytes, "format": "png",
                      "width": 64, "height": 64},
        }
        cp.update(over)
        (self.bundle / "media-progress"
         / f"{mc.safe_request_id(rid)}.json").write_text(json.dumps(cp))
        return url, sha

    def _run(self):
        import contextlib
        import io
        from unittest import mock
        argv = ["exchange_phase_b.py", "--date", self.DATE,
                "--no-self-fill", "--no-punchup"]
        with mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = self.pb.main()
        return rc, buf.getvalue()

    def _promoted(self) -> dict:
        files = sorted(self.day.glob("*.json"))
        self.assertEqual(len(files), 1, files)
        return json.loads(files[0].read_text())

    def test_a_checkpoint_alone_fills_the_shot_the_response_left_bare(self):
        url, sha = self._write_checkpoint()
        rc, out = self._run()
        self.assertEqual(rc, 0, out)
        self.assertIn("recovered 1 authored-shot pointer(s)", out)
        shot = self._promoted()["shots"][0]
        self.assertEqual(shot.get("image_url"), url,
                         "the verified image never reached the shot — "
                         "recovered into a map no consumer reads")
        self.assertEqual(shot.get("media_sha256"), sha)
        self.assertEqual(shot.get("media_origin"),
                         "chatgpt_authored_recovered",
                         "the audit trail must say this came from "
                         "checkpoint recovery, not from the response")
        self.assertNotIn("media", shot,
                         "the transport pointer must be consumed, exactly "
                         "as an explicit one is")

    def test_a_package_or_shot_identity_mismatch_never_attaches(self):
        """A checkpoint claiming the wrong package is a refusal, not a
        guess — the shot stays bare rather than wearing someone else's
        picture."""
        _, sha = self._write_checkpoint(package_id="a-different-package")
        rc, out = self._run()
        self.assertEqual(rc, 0, out)
        self.assertIn("REFUSED recovered authored-shot checkpoint", out)
        shot = self._promoted()["shots"][0]
        self.assertNotEqual(shot.get("media_sha256"), sha,
                            "mismatched-identity media reached the shot")
        self.assertNotEqual(shot.get("media_origin"),
                            "chatgpt_authored_recovered")

    def test_a_response_pointer_is_never_overridden_by_a_checkpoint(self):
        """Recovery fills silence only. Where the finalizer DID answer, its
        pointer is the one consumed — even when a checkpoint also exists."""
        url, sha = self._write_checkpoint()
        pkg = reddit_pkg(slug=self.SLUG)
        pkg["shots"][0]["media"] = {
            "status": "fulfilled",
            "drive": {"file_id": "1recoveredFILE", "folder_id": "1folder",
                      "filename": self.mc.deterministic_filename(
                          self.DATE,
                          self.mc.authored_shot_request_id(self.SLUG, 0)),
                      "download_url": url, "sharing": "anyone_with_link"},
            "image": {"sha256": sha, "bytes": (self.tmp / "recovered.png"
                                               ).stat().st_size,
                      "format": "png", "width": 64, "height": 64}}
        (self.bundle / "response.json").write_text(json.dumps(
            {"authored": [pkg]}))
        rc, out = self._run()
        self.assertEqual(rc, 0, out)
        self.assertIn("recovered 0 authored-shot pointer(s)", out,
                      "recovery attached over a shot the response answered")
        shot = self._promoted()["shots"][0]
        self.assertEqual(shot.get("media_origin"), "chatgpt_authored",
                         "the response's own pointer must win, and be "
                         "labelled as declared, not recovered")
