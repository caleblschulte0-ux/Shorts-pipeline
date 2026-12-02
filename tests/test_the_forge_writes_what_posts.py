"""THE FORGE WRITES WHAT POSTS.

2026-11-29..12-01: every brain credential answered (state/credentials.json,
all `ok`) and the explainer's illustrated arm posted NOTHING across twelve
straight runs — the same 82 stories held on every one (72 editorial, 6
story, 4 `not_current`), only the 3D arm posting. The forge, the queue's
one supply, had written nothing since 11-29 ("themes available:
learning(2)") and what it had written could not post:

  * its self-check (`_passes_editorial`) ran provenance and the premise
    judge and nothing else, while the posting run holds a story on its
    data, premise, distinct beats, on-screen numbers, thesis, pace,
    length, the hook floor and a narration readout. So the deterministic
    fallback's two-number lines ("1980: 18.3. 2024: 84.2 — 4.6 times
    higher") were banked and held `not_current` eight times a day, and
    the cross-theme anthologies the thesis judge holds ("Pakistan Has
    More Teachers Than America" over a military-spending beat) were
    banked and held on every run;
  * 22 of its 144 "used" indicators backed no story and no dataset —
    written down by the pre-11-28 bug — while the well was down to two
    usable series.

Held here:
  * a story the PUBLISH gate would hold is not banked: the forge runs the
    posting run's own verdict, hook floor and narration check on the
    datasets in hand, and gives the data back with a strike;
  * the brain is TOLD about a readout and a wandering beat and gets to fix
    them, and its verdicts travel with the story (`editorial`) so the run
    does not ask the judges again;
  * the deterministic filler line says ONE number; no brain answering is
    `NoBrain` -- nothing banked, nothing struck, said out loud -- never a
    deterministic stat sheet (2026-11-30, PR #788: a story is ONE indicator
    seen from several places, so every beat is about the headline's
    subject by construction);
  * an indicator written down as used that backs nothing goes back in
    the well; one whose dataset is on disk stays spent;
  * the catalogue reads Gender Statistics, Population estimates and the
    SDG database too.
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

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts import editorial_gate as eg                # noqa: E402
from scripts import story_forge as sf                   # noqa: E402
from shared import hook_doctrine, narration             # noqa: E402

LE = "SP.DYN.LE00.IN"
OB = "SH.STA.OBES.ZS"
BEDS = "SH.MED.BEDS.ZS"
MEAS = "SH.IMM.MEAS"
CATALOGUE = {
    2: [{"id": LE, "name": "Life expectancy at birth (years)"},
        {"id": OB, "name": "Obesity prevalence (% of adults)"},
        {"id": BEDS, "name": "Hospital beds (per 1,000 people)"},
        {"id": MEAS, "name": "Immunization, measles (% of children ages 12-23 months)"}],
}
RISING = [{"date": str(y), "value": 10.0 + (y - 2000)} for y in range(2000, 2013)]
NAMES = ["United States", "France", "Japan", "Brazil", "India", "Kenya",
         "Chile", "Norway", "Egypt", "Peru", "Spain", "Ghana", "Nepal",
         "Cuba"]
COUNTRIES = [{"id": f"C{i:02d}", "name": n, "region": {"value": "Earth"}}
             for i, n in enumerate(NAMES)]
RANK = [{"countryiso3code": f"C{i:02d}", "value": round(30.0 / (i + 1), 2),
         "date": "2020"} for i in range(len(NAMES))]

# Words that clear the publish gate: a concrete premise over five words,
# every beat's topic bridged to it by a keyword, a hook under the floor,
# one number a beat and that number in the beat's own data.
TITLE = "Life Expectancy Rose While Obesity Filled Hospital Beds"
HOOK = "Measles immunization quietly rewrote how long we live."


def _one_number(dss):
    return [f"{d['title']} now stands at {d['points'][0]['value']:g}, and "
            f"that changes what every family can expect."
            for d in dss]


def _readout(dss):
    return [f"In 2000 it was {d['points'][0]['value']:g}. By 2012 it was "
            f"{d['points'][-1]['value']:g}, more than before."
            for d in dss]


def _words(dss, says):
    return {"title": TITLE, "hook": HOOK,
            "closing": "Longer lives are the easy part. Paying for them is not.",
            "question": "", "hashtags": ["health"], "says": says(dss)}


class ForgeCase(unittest.TestCase):
    """The forge against a fake World Bank (four health indicators, all
    usable in both shapes) and a fake brain; every other function is
    REAL — compose, the gate, the build check."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="forge-"))
        self.urls: list[str] = []
        self.notes: list = []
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
        self._patches = [
            mock.patch.object(sf, "_get", self._wb),
            # no API brain: the premise and thesis judges fall to their
            # deterministic floors, and nothing is filed anywhere
            mock.patch("shared.script_generator._call_llm",
                       side_effect=RuntimeError("no brain in a test")),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in self._patches:
            p.stop()
        for k, v in self._saved.items():
            setattr(sf, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _wb(self, url, **kw):
        self.urls.append(url)
        if "/indicator?source=" in url:
            source = int(url.split("source=")[1].split("&")[0])
            return json.dumps([{"pages": 1}, CATALOGUE.get(source, [])]).encode()
        if "/country?format=json" in url:
            return json.dumps([{"pages": 1}, COUNTRIES]).encode()
        if "/country/all/indicator/" in url:
            return json.dumps([{}, RANK]).encode()
        if re.search(r"/country/[A-Z0-9]{3}/indicator/", url):
            # the world, the leader's own climb, home: one rising series
            return json.dumps([{}, RISING]).encode()
        raise AssertionError(f"unexpected URL {url}")

    def _brain(self, answers):
        """A fake writer: answers[i] is the i-th draft (a `says` builder or
        None for 'no brain'); the editor's note on each retry is kept."""
        def write(dss, reject_note=None, idea=None):
            self.notes.append(reject_note)
            n = min(len(self.notes) - 1, len(answers) - 1)
            return None if answers[n] is None else _words(dss, answers[n])
        return mock.patch.object(sf, "_brain_words", write)

    def _forge(self, n=1):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            made = sf.forge(n)
        return made, out.getvalue()

    def _cfg(self):
        return json.loads(sf.CONFIG.read_text())

    def _used(self):
        return json.loads(sf.USED.read_text())


class AReadoutIsNotBanked(ForgeCase):
    def test_a_story_the_posting_run_would_hold_is_not_kept(self):
        with self._brain([_readout]):
            made, log = self._forge(1)
        self.assertEqual(made, 0)
        self.assertEqual(self._cfg()["stories"], [])
        self.assertEqual(list(sf.DATA_DIR.iterdir()), [], "nothing written")
        self.assertIn("reads off 2 numbers", log)
        # the gate's refusal is said either way: three drafts refused in the
        # retry loop, or a composed story the final check holds
        self.assertTrue("no draft cleared the publish gate" in log
                        or "HELD by the publish gate" in log, log)

    def test_the_held_story_gives_its_data_back_with_a_strike(self):
        with self._brain([_readout]):
            self._forge(1)
        used = self._used()
        self.assertEqual(used["indicators"], [], "held on its words, not spent")
        self.assertEqual(set(used["held"]), {LE, OB, BEDS, MEAS})
        self.assertEqual(used.get("updated"), "", "nothing kept: no heartbeat")

    def test_no_brain_is_no_story_and_no_strike(self):
        # No brain at all: until 2026-11-30 the forge fell to deterministic
        # template words (an anthology under one headline the thesis floor
        # could not bridge, two numbers a beat) and BANKED them. Now no
        # brain is `NoBrain`: nothing is written, nothing is struck, the
        # run says so, and the data waits for a brain.
        with self._brain([None]):
            made, log = self._forge(1)
        self.assertEqual(made, 0)
        self.assertEqual(self._cfg()["stories"], [])
        self.assertEqual(list(sf.DATA_DIR.iterdir()), [], "nothing written")
        self.assertIn("NO BRAIN", log)
        self.assertNotIn("HELD by the publish gate", log)
        used = self._used() if sf.USED.exists() else {}
        self.assertEqual(used.get("held", {}), {}, "no strike for no verdict")
        self.assertEqual(used.get("indicators", []), [], "nothing spent")


class TheBrainIsToldAndTheVerdictTravels(ForgeCase):
    def test_the_editor_names_the_readout_and_the_second_draft_is_kept(self):
        with self._brain([_readout, _one_number]):
            made, log = self._forge(1)
        self.assertEqual(made, 1, log)
        self.assertEqual(len(self.notes), 2)
        self.assertIsNone(self.notes[0])
        self.assertIn("narration: beat 1 reads off 2 numbers", self.notes[1])
        story = self._cfg()["stories"][0]
        self.assertEqual(story["title"], TITLE)
        # one indicator, several views: the world, the top five, the
        # leader's own climb, home (the fake's bottom five have no spread)
        self.assertEqual(len(story["segments"]), 4)
        stems = {seg["key"].split("_trend")[0].split("_rank")[0]
                 for seg in story["segments"]}
        self.assertEqual(len(stems), 1, f"every beat is the same indicator: {stems}")
        self.assertEqual(narration.problems(story), [])

    def test_what_the_forge_keeps_the_posting_run_passes(self):
        with self._brain([_one_number]):
            made, log = self._forge(1)
        self.assertEqual(made, 1, log)
        story = self._cfg()["stories"][0]
        with mock.patch.object(eg, "DATA_DIR", sf.DATA_DIR):
            v = eg.pre_render_verdict(story, use_llm=False)
            self.assertTrue(v["ok"], v["reasons"])
            self.assertEqual(hook_doctrine.floor(story["hook"]), [])
            self.assertEqual(narration.problems(story), [])
        self.assertNotIn("editorial", story,
                         "a deterministic floor is never remembered")

    def test_a_brain_verdict_is_kept_on_the_story_and_not_asked_again(self):
        asked = {"premise": 0, "thesis": 0}
        real_p, real_t = eg.premise_ok, eg.beats_support_one_thesis

        def premise(sc, *, use_llm=True):
            asked["premise"] += 1
            v = real_p(sc, use_llm=False)
            return {**v, "judge": "llm-pass"} if v["ok"] else v

        def thesis(sc, *, use_llm=True):
            asked["thesis"] += 1
            return {"ok": True, "reasons": [], "judge": "llm"}

        with self._brain([_one_number]), \
                mock.patch.object(eg, "premise_ok", premise), \
                mock.patch.object(eg, "beats_support_one_thesis", thesis):
            made, log = self._forge(1)
            self.assertEqual(made, 1, log)
            story = self._cfg()["stories"][0]
            kept = story.get("editorial")
            self.assertIsInstance(kept, dict, "the brain's verdict travels")
            self.assertEqual(kept["fp"], eg.fingerprint(story))
            self.assertEqual(kept["judged"], eg.JUDGED)
            self.assertEqual(set(kept["brain"]), {"premise", "thesis"})
            self.assertTrue(kept["ok"])
            # the retry loop asked once each; the forge's own gate honoured
            # those answers instead of asking again
            self.assertEqual(asked, {"premise": 1, "thesis": 1})
            # ...and so does the posting run
            with mock.patch.object(eg, "DATA_DIR", sf.DATA_DIR):
                v = eg.judged(story, persist=False, log=lambda m: None)
            self.assertTrue(v["ok"], v["reasons"])
            self.assertEqual(v.get("remembered"), ["premise", "thesis"])
            self.assertEqual(asked, {"premise": 1, "thesis": 1})


class TheDeterministicLinesSayOneNumber(unittest.TestCase):
    TREND = {"key": "k_trend", "title": "Measles immunization", "unit": "%",
             "insight_type": "trend", "geography": "World",
             "points": [{"label": "1980", "value": 18.3},
                        {"label": "2000", "value": 60.0},
                        {"label": "2024", "value": 84.2}]}
    FALL = {**TREND, "points": [{"label": "1972", "value": 11.7},
                                {"label": "2024", "value": 7.55}]}
    RANK = {"key": "k_rank", "title": "Hospital beds", "unit": "per 1,000 people",
            "insight_type": "rank", "geography": "Top 5 countries",
            "points": [{"label": "Japan", "value": 12.6},
                       {"label": "Korea, Rep.", "value": 12.4},
                       {"label": "Germany", "value": 7.8},
                       {"label": "Austria", "value": 7.1},
                       {"label": "France", "value": 5.7}]}

    def test_say_reads_one_number(self):
        for ds in (self.TREND, self.FALL, self.RANK):
            line = sf._say(ds)
            self.assertLessEqual(len(narration._figures(line)),
                                 narration.MAX_NUMBERS, line)
            self.assertIn(sf._fmt(ds["points"][-1 if ds["insight_type"] == "trend" else 0]["value"]), line)

    def test_a_story_of_say_lines_is_not_a_readout(self):
        sc = {"segments": [{"say": sf._say(d)}
                           for d in (self.TREND, self.FALL, self.RANK)]}
        self.assertEqual(narration.problems(sc), [])


class TheWellIsRefilledFromWhatNothingHolds(ForgeCase):
    def test_a_used_indicator_that_backs_nothing_is_drawn_again(self):
        # MEAS was written down as used by a run whose story the gate
        # held (the pre-11-28 bug); LE's dataset is on disk and stays spent.
        (sf.DATA_DIR / f"{sf._snake(LE + '_trend')}.json").write_text("{}")
        sf.USED.write_text(json.dumps(
            {"indicators": [MEAS, LE], "unusable": [], "held": {},
             "updated": "2026-11-01"}))
        # a story is one indicator now, so the catalogue holds just these two
        two = {2: [i for i in CATALOGUE[2] if i["id"] in (LE, MEAS)]}
        with self._brain([_one_number]), mock.patch.dict(CATALOGUE, two, clear=True):
            made, log = self._forge(1)
        self.assertEqual(made, 1, log)
        self.assertIn("back in the well", log)
        self.assertIn(MEAS, log)
        drawn = [u for u in self.urls if "/indicator/" in u and "source=" not in u.split("/indicator/")[0]]
        self.assertTrue(any(f"/{MEAS}?" in u for u in drawn), drawn)
        self.assertFalse(any(f"/{LE}?" in u for u in drawn), "LE stays spent")
        used = self._used()
        self.assertIn(LE, used["indicators"])
        self.assertIn(MEAS, used["indicators"], "spent again, by a kept story")

    def test_the_catalogue_reads_gender_population_and_sdg(self):
        for source in (14, 40, 46):
            self.assertIn(source, sf.WB_SOURCES)
        sf.wb_indicators()
        asked = {int(u.split("source=")[1].split("&")[0])
                 for u in self.urls if "/indicator?source=" in u}
        self.assertTrue({14, 40, 46} <= asked, asked)


if __name__ == "__main__":
    unittest.main()
