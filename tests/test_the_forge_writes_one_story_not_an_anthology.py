"""THE FORGE WRITES ONE STORY, NOT AN ANTHOLOGY — AND JUDGES IT LIKE THE RUN.

Explainer runs of 2026-11-27..29 (state/explainer_runs.json): zero posted,
every one of ~82 queued stories held, eight runs a day. Among the holds were
EVERY story the forge had written that week, each held by construction:

  * `united-states-beats-everyone-on-military-expenditure` was secondary
    enrolment, military spending, fertility and old-age dependency under one
    headline; `pakistan-has-more-teachers-than-america` ran teachers,
    teachers, military expenditure. The forge composed a story from a
    THEME's next three-to-five indicators (and glued thin themes' leftovers
    into a "mixed" one), so no beat followed from the one before, and the
    publish gate's thesis judge held them all — AFTER the data was spent.
  * `pol3-immunization-is-4-6x-higher-than-in-1980` and four more carried
    deterministic template words ("1980: 31. 2023: 84 — 4.6 times higher")
    because no brain answered; the forge BANKED them, the run held each
    `not_current` ("beat 1 reads off 5 numbers") on every run of 11-28/29,
    and the retell skipped them as gate-held.
  * the forge's own gate checked PROVENANCE and the PREMISE, nothing else,
    so a story passed the forge and was held at publish on thesis, pace,
    length or narration — the exact checks `post_stories` applies.

Held here:
  * a story is ONE indicator seen from several places (`fetch_story`):
    the world, the leaders, the leader's own climb, home, the least — every
    beat about the headline's subject by construction; the forge never
    glues indicators or themes together;
  * the forge judges a candidate by THE PUBLISH GATE (`_judge`,
    `_passes_editorial`: editorial_gate.pre_render_verdict + the narration
    rule + the hook floor), on datasets still in memory, and feeds the
    gate's reasons back to the brain;
  * no brain answering is `NoBrain` — no story, no strike, said out loud —
    never a deterministic stat sheet (`_fallback_words` is gone);
  * the one-number filler `_say` reads one number;
  * the forge's brain verdict travels with the story (`editorial`) so the
    posting run honours it instead of asking again.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts import editorial_gate as eg                # noqa: E402
from scripts import story_forge as sf                   # noqa: E402

SRC = (REPO / "scripts" / "story_forge.py").read_text(encoding="utf-8")

LE = "SP.DYN.LE00.IN"
OB = "SH.STA.OBES.ZS"
CATALOGUE = {
    2: [{"id": LE, "name": "Life expectancy at birth (years)"},
        {"id": OB, "name": "Obesity prevalence (% of adults)"}],
    16: [], 12: [], 75: [],
}
RISING = [{"date": str(y), "value": 10.0 + (y - 2000)} for y in range(2000, 2013)]
COUNTRIES = [{"id": "USA", "name": "United States",
              "region": {"value": "North America"}},
             {"id": "FRA", "name": "France", "region": {"value": "Europe"}}] + [
    {"id": f"C{i:02d}", "name": f"Country {i}", "region": {"value": "Europe"}}
    for i in range(12)]
RANKED = [{"countryiso3code": "FRA", "value": 40.0, "date": "2020"},
          {"countryiso3code": "USA", "value": 9.0, "date": "2020"}] + [
    {"countryiso3code": f"C{i:02d}", "value": 1.0 + i, "date": "2020"}
    for i in range(12)]
SRC_OK = {"publisher": "World Bank", "officiality": "official",
          "access_date": "2026-11-30", "url": "https://x", "name": "x"}
YEARS = ("1990", "1996", "2003", "2009", "2016", "2022")
SERIES = {"World": (61.0, 63.0, 66.0, 69.0, 71.0, 73.0),
          "France": (77.0, 78.0, 79.0, 81.0, 82.0, 83.0),
          "United States": (75.0, 76.0, 77.0, 78.0, 79.0, 79.0)}


def _views(topics=("Life expectancy",) * 3):
    """Three real-shaped views of one indicator: the world, the leader, home."""
    return [{"key": f"k{i}", "title": topics[i], "unit": "years",
             "insight_type": "trend", "geography": g, "source": dict(SRC_OK),
             "points": [{"label": y, "value": v}
                        for y, v in zip(YEARS, SERIES[g])]}
            for i, g in enumerate(("World", "France", "United States"))]


GOOD_SAYS = ["By 2022 the world reached 73 years, up by a fifth.",
             "France got there first and sits at 83 years.",
             "America stalled at 79 years and stopped climbing."]


def _spec(iid=LE, topic="Life expectancy at birth"):
    return {"src": "wb", "id": iid, "topic": topic, "unit": "years",
            "wb_source": 2}


class FakeWorldBank(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="forge-one-"))
        self.urls: list[str] = []
        self.answers: dict[str, object] = {}
        self._saved = {k: getattr(sf, k) for k in
                       ("CACHE", "USED", "CONFIG", "LAST", "DATA_DIR",
                        "POSTED_LOG", "RETRY_PAUSE_S")}
        sf.CACHE = self.tmp / "cache"
        sf.USED = self.tmp / "state" / "forge_used.json"
        sf.LAST = self.tmp / "state" / "forge_last.json"
        sf.CONFIG = self.tmp / "niche.config.json"
        sf.DATA_DIR = self.tmp / "data"
        sf.DATA_DIR.mkdir()
        sf.POSTED_LOG = self.tmp / "state" / "posted.json"
        sf.RETRY_PAUSE_S = 0
        sf.CONFIG.write_text(json.dumps({"stories": []}))
        sf.USED.parent.mkdir(parents=True)
        self._p = mock.patch.object(sf, "_get", self._wb)
        self._p.start()

    def tearDown(self):
        self._p.stop()
        for k, v in self._saved.items():
            setattr(sf, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _wb(self, url, **kw):
        self.urls.append(url)
        for needle, raw in self.answers.items():
            if needle in url:
                return raw
        if "/indicator?source=" in url:
            source = int(url.split("source=")[1].split("&")[0])
            return json.dumps([{"pages": 1}, CATALOGUE.get(source, [])]).encode()
        if "/country?format=json" in url:
            return json.dumps([{"pages": 1}, COUNTRIES]).encode()
        if "/country/all/indicator/" in url:
            return json.dumps([{}, RANKED]).encode()
        if "/country/WLD/indicator/" in url:
            return json.dumps([{}, RISING]).encode()
        if "/country/FRA/indicator/" in url or "/country/USA/indicator/" in url:
            return json.dumps([{}, RISING]).encode()
        raise AssertionError(f"unexpected URL {url}")

    def _countries(self):
        return sf.wb_countries()


class AStoryIsOneIndicatorSeenFromSeveralPlaces(FakeWorldBank):
    def test_every_view_is_the_same_indicator_in_story_order(self):
        dss = sf.fetch_story(_spec(), self._countries())
        self.assertEqual({d["_indicator"] for d in dss}, {LE})
        self.assertEqual([d["geography"] for d in dss],
                         ["World", "Top 5 countries", "France",
                          "United States", "Bottom 5 countries"])
        self.assertEqual([d["insight_type"] for d in dss],
                         ["trend", "rank", "trend", "trend", "rank"])
        self.assertEqual(len({d["key"] for d in dss}), 5, "five distinct keys")
        # the world trend and the top-5 keep the keys they have always had
        self.assertEqual(dss[0]["key"], sf._snake(f"{LE}_trend"))
        self.assertEqual(dss[1]["key"], sf._snake(f"{LE}_rank"))
        self.assertEqual(dss[2]["key"], sf._snake(f"{LE}_trend_FRA"))
        self.assertEqual(dss[4]["key"], sf._snake(f"{LE}_rank_least"))
        # every beat's TOPIC is the subject, so the thesis floor has a bridge
        self.assertEqual({d["title"] for d in dss}, {"Life expectancy at birth"})

    def test_the_least_are_real_and_spread(self):
        least = sf.fetch_rank(_spec(), self._countries(), least=True)
        self.assertEqual([p["value"] for p in least["points"]],
                         [1.0, 2.0, 3.0, 4.0, 5.0])
        self.assertNotIn("_leaders", json.dumps(
            {k: v for k, v in least.items() if not k.startswith("_")}))

    def test_the_leader_at_home_is_not_asked_twice(self):
        ranked = [{"countryiso3code": "USA", "value": 40.0, "date": "2020"},
                  {"countryiso3code": "FRA", "value": 9.0, "date": "2020"}] + [
            {"countryiso3code": f"C{i:02d}", "value": 1.0 + i, "date": "2020"}
            for i in range(12)]
        self.answers["/country/all/indicator/"] = json.dumps([{}, ranked]).encode()
        dss = sf.fetch_story(_spec(), self._countries())
        self.assertEqual([d["geography"] for d in dss],
                         ["World", "Top 5 countries", "United States",
                          "Bottom 5 countries"])
        self.assertEqual(sum("/country/USA/indicator/" in u for u in self.urls), 1)

    def test_nothing_at_the_world_and_nothing_to_rank_is_nothing_and_costs_no_more(self):
        flat = [{"date": str(y), "value": 5.0} for y in range(2000, 2013)]
        self.answers["/country/WLD/indicator/"] = json.dumps([{}, flat]).encode()
        self.answers["/country/all/indicator/"] = json.dumps(
            [{}, [{"countryiso3code": "USA", "value": 3.0, "date": "2020"}]]).encode()
        self.assertEqual(sf.fetch_story(_spec(), self._countries()), [])
        self.assertFalse([u for u in self.urls if "/country/USA/" in u])

    def test_no_answer_on_any_view_is_no_verdict(self):
        self.answers["/country/FRA/indicator/"] = None
        with self.assertRaises(sf.Unreachable):
            sf.fetch_story(_spec(), self._countries())


class TheForgeNeverGluesIndicatorsTogether(FakeWorldBank):
    def _story(self, dss):
        return {"slug": f"s-{dss[0]['_indicator'].lower()}", "title": "A Story",
                "hook": "h", "closing": "c", "hashtags": ["data"], "question": "",
                "segments": [{"key": d["key"], "insight_type": d["insight_type"],
                              "topic": d["title"], "say": "x"} for d in dss],
                "_datasets": dss, "words_by": "test"}

    def test_each_kept_story_is_one_indicator(self):
        out = io.StringIO()
        with mock.patch.object(sf, "compose", lambda dss, used: self._story(dss)), \
                mock.patch.object(sf, "_passes_editorial", lambda s: (True, [])), \
                mock.patch.object(sf, "_builds", lambda s: True), \
                mock.patch.object(sf, "_too_similar", lambda s, c: None), \
                contextlib.redirect_stdout(out):
            made = sf.forge(2)
        self.assertEqual(made, 2, out.getvalue())
        cfg = json.loads(sf.CONFIG.read_text())
        self.assertEqual(len(cfg["stories"]), 2)
        for st in cfg["stories"]:
            stems = {seg["key"].split("_trend")[0].split("_rank")[0]
                     for seg in st["segments"]}
            self.assertEqual(len(stems), 1, f"{st['slug']} mixes {stems}")
            self.assertGreaterEqual(len(st["segments"]), sf.MIN_BEATS)
            self.assertLessEqual(len(st["segments"]), max(sf.BEATS))
        self.assertNotIn("mixed", out.getvalue())

    def test_the_mixed_story_and_the_leftover_bank_are_gone(self):
        """Read as CODE (names and string constants), never the prose that
        records what was retired."""
        import ast
        tree = ast.parse(SRC)
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        strings = {n.value for n in ast.walk(tree)
                   if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        for name in ("leftovers", "seen_fam", "n_mix"):
            self.assertNotIn(name, names, name)
        self.assertNotIn("_fallback_words", funcs)
        self.assertNotIn("mixed", strings, "no cross-theme story")
        self.assertNotIn("deterministic", strings,
                         "the forge never records words no brain wrote")

    def test_too_few_views_is_remembered_not_redrawn(self):
        self.answers["/country/FRA/indicator/"] = json.dumps([{}, []]).encode()
        self.answers["/country/USA/indicator/"] = json.dumps([{}, []]).encode()
        self.answers["/country/WLD/indicator/"] = json.dumps([{}, []]).encode()
        ranked = [{"countryiso3code": "FRA", "value": 40.0, "date": "2020"}] + [
            {"countryiso3code": f"C{i:02d}", "value": 5.0, "date": "2020"}
            for i in range(12)]
        self.answers["/country/all/indicator/"] = json.dumps([{}, ranked]).encode()
        out = io.StringIO()
        with mock.patch.object(sf, "compose", lambda dss, used: self._story(dss)), \
                mock.patch.object(sf, "_passes_editorial", lambda s: (True, [])), \
                mock.patch.object(sf, "_builds", lambda s: True), \
                mock.patch.object(sf, "_too_similar", lambda s, c: None), \
                contextlib.redirect_stdout(out):
            made = sf.forge(1)
        self.assertEqual(made, 0)
        self.assertIn("unusable", out.getvalue())
        self.assertEqual(sorted(json.loads(sf.USED.read_text())["unusable"]),
                         sorted([LE, OB]))


class NoBrainIsNoStoryAndNoStrike(FakeWorldBank):
    def test_the_words_loop_raises_when_no_brain_answers(self):
        dss = sf.fetch_story(_spec(), self._countries())
        with mock.patch("shared.story_brief.pitch", return_value=None), \
                mock.patch.object(sf, "_brain_words", return_value=None), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(sf.NoBrain):
                sf._words_that_clear_the_bar(dss)

    def test_the_run_stops_spends_nothing_and_says_so(self):
        def no_brain(dss, used):
            raise sf.NoBrain("down")
        out = io.StringIO()
        with mock.patch.object(sf, "compose", no_brain), \
                contextlib.redirect_stdout(out):
            made = sf.forge(2)
        self.assertEqual(made, 0)
        log = out.getvalue()
        self.assertIn("NO BRAIN", log)
        self.assertIn("not spent", log)
        used = json.loads(sf.USED.read_text()) if sf.USED.exists() else {}
        self.assertEqual(used.get("held", {}), {}, "no strike for no verdict")
        self.assertEqual(used.get("indicators", []), [])
        # one indicator was drawn, then the run stopped asking the World Bank
        self.assertEqual(len([u for u in self.urls if "/country/WLD/" in u]), 1)

    def test_three_refused_drafts_is_a_hold_with_the_gates_reason(self):
        dss = sf.fetch_story(_spec(), self._countries())
        draft = {"title": "Life Expectancy Is A Lie", "hook": "You will not live this long.",
                 "closing": "c", "question": "", "hashtags": ["data"],
                 "says": ["In 2000 it was 10 years and in 2012 it was 22 years."] * 5}
        with mock.patch("shared.story_brief.pitch", return_value=None), \
                mock.patch.object(sf, "_brain_words", return_value=draft), \
                mock.patch("shared.script_generator._call_llm",
                           side_effect=RuntimeError("no brain")), \
                contextlib.redirect_stdout(io.StringIO()):
            w, by = sf._words_that_clear_the_bar(dss)
        self.assertIsNone(w)
        self.assertIn("rejected:", by)
        self.assertIn("narration: beat 1 reads off 2 numbers", by)


class TheForgeJudgesLikeTheRun(unittest.TestCase):
    """`_passes_editorial` is the publish gate on datasets still in memory.
    Both stories below passed the old forge (official data, a concrete
    premise with a number) and were held by the run."""

    def _story(self, says, topics=None):
        dss = _views(topics or ("Life expectancy",) * 3)
        return {"slug": "s", "title": "Why Life Expectancy Stalled In America",
                "hook": "Life expectancy stopped climbing here first.", "closing": "c",
                "question": "", "hashtags": ["data"],
                "segments": [{"key": d["key"], "insight_type": "trend",
                              "topic": d["title"], "say": says[i],
                              "params": {"file": f"{d['key']}.json"}}
                             for i, d in enumerate(dss)],
                "_datasets": dss}

    def setUp(self):
        self._p = mock.patch("shared.script_generator._call_llm",
                             side_effect=RuntimeError("no brain"))
        self._p.start()

    def tearDown(self):
        self._p.stop()

    def test_a_readout_is_refused_before_it_is_written(self):
        sc = self._story(["By 2022 it was 73 years, up from 61 years.",
                          "France went from 77 to 83 years.",
                          "America went from 75 to 79 years."])
        ok, why = sf._passes_editorial(sc)
        self.assertFalse(ok)
        self.assertTrue(any(r.startswith("narration:") for r in why), why)

    def test_a_beat_off_the_thesis_is_refused_before_it_is_written(self):
        sc = self._story(GOOD_SAYS,
                         topics=("Life expectancy", "Crude death rate", "Life expectancy"))
        ok, why = sf._passes_editorial(sc)
        self.assertFalse(ok)
        self.assertTrue(any(r.startswith("thesis:") and "Crude death rate" in r
                            for r in why), why)

    def test_a_story_the_run_would_post_passes(self):
        sc = self._story(GOOD_SAYS)
        ok, why = sf._passes_editorial(sc)
        self.assertTrue(ok, why)

    def test_the_gate_reads_the_dataset_in_memory_and_from_disk_alike(self):
        sc = self._story(["x"] * 3)
        self.assertTrue(eg.data_provenance(sc)["ok"])
        sc["_datasets"][1]["source"] = {**SRC_OK, "officiality": "illustrative"}
        v = eg.data_provenance(sc)
        self.assertFalse(v["ok"])
        self.assertIn("seg1 (k1.json)", v["reasons"][0])
        # and from disk, exactly as before, when nothing is in memory
        tmp = Path(tempfile.mkdtemp(prefix="gate-"))
        try:
            for d in sc["_datasets"]:
                (tmp / f"{d['key']}.json").write_text(json.dumps(d))
            del sc["_datasets"]
            with mock.patch.object(eg, "DATA_DIR", tmp):
                v = eg.data_provenance(sc)
            self.assertFalse(v["ok"])
            self.assertIn("seg1 (k1.json)", v["reasons"][0])
            (tmp / "k1.json").unlink()
            with mock.patch.object(eg, "DATA_DIR", tmp):
                v = eg.data_provenance(sc)
            self.assertIn("no resolvable dataset file", v["reasons"][0])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TheBrainsVerdictTravelsWithTheStory(unittest.TestCase):
    def test_compose_stamps_the_verdict_the_run_honours(self):
        dss = _views()
        draft = {"title": "Why Life Expectancy Stalled In America",
                 "hook": "Life expectancy stopped climbing here first.",
                 "closing": "c", "question": "", "hashtags": ["data"],
                 "says": list(GOOD_SAYS)}
        llm = {"ok": True, "reasons": [], "judge": "llm-pass"}
        with mock.patch("shared.story_brief.pitch", return_value=None), \
                mock.patch.object(sf, "_brain_words", return_value=draft), \
                mock.patch.object(eg, "premise_ok", return_value=dict(llm)), \
                mock.patch.object(eg, "beats_support_one_thesis",
                                  return_value={**llm, "judge": "llm"}), \
                contextlib.redirect_stdout(io.StringIO()):
            story = sf.compose(dss, set())
        self.assertEqual(story["words_by"], "brain(attempt 1)")
        entry = {k: v for k, v in story.items() if not k.startswith("_")}
        self.assertEqual(entry["editorial"]["fp"], eg.fingerprint(entry))
        self.assertEqual(entry["editorial"]["judged"], eg.JUDGED)
        self.assertEqual(set(entry["editorial"]["brain"]), {"premise", "thesis"})
        # the confirmation spends no second call: the memo is honoured
        with mock.patch.object(eg, "premise_ok") as pm, \
                mock.patch.object(eg, "beats_support_one_thesis") as th:
            ok, why = sf._passes_editorial(story)
        self.assertTrue(ok, why)
        pm.assert_not_called()
        th.assert_not_called()


class TheFillerReadsOneNumber(unittest.TestCase):
    def test_trend_rank_and_least(self):
        from shared import narration
        trend = {"title": "x", "unit": "years", "insight_type": "trend",
                 "points": [{"label": "1980", "value": 20.0}, {"label": "2023", "value": 84.0}]}
        rank = {"title": "x", "unit": "", "insight_type": "rank", "geography": "Top 5 countries",
                "points": [{"label": "France", "value": 40.0}, {"label": "Chad", "value": 2.0}]}
        least = {**rank, "geography": "Bottom 5 countries"}
        for ds in (trend, rank, least):
            self.assertEqual(narration.problems({"segments": [{"say": sf._say(ds)}]}), [],
                             sf._say(ds))
        self.assertIn("more than tripled", sf._say(trend))
        self.assertIn("has the least", sf._say(least))


if __name__ == "__main__":
    unittest.main()
