"""THE BRAIN NAMES THE SUBJECT; THE CATALOGUE'S NAME IS THE ANALYST'S.

2026-12-02, measured against the live World Bank catalogue (5,751
indicators across WDI, Education Statistics and Gender Statistics): the
forge's name filters passed 228 on-doctrine indicators in all, and 225 of
them were already used, unusable or retired -- `themes available:
energy(2)` with every brain answering. Among what the filters refused for
being over five words, over 95 characters or carrying a comma were "Land
area where elevation is below 5 meters", "Access to clean fuels and
technologies for cooking", "Total greenhouse gas emissions excluding
LULUCF" and "International tourism, number of arrivals": real subjects
with analyst names. Every word on this channel is the brain's to write;
the on-screen subject of a measurement is one of them.

Held here (`story_forge.candidates` / `subject_names`):
  * a catalogue name that is a mouthful goes to the brain for its SUBJECT
    (at most `rewrite_mailbox.MAX_TOPIC_WORDS` words, one call a run for a
    batch), and that subject is the topic the forge writes with;
  * a sub-split (the female half, one age band, one quintile, town or
    country) is refused before any brain sees it;
  * the brain's refusal is remembered; a name it never answered waits
    (nothing remembered); no brain at all is no name and no memory;
  * an answer that is not a subject -- too long, a comma, a code, or one
    that shares no word with the catalogue's own -- is not used and not
    remembered;
  * a name that already speaks for itself asks nothing;
  * the workflows that run the forge persist `state/forge_subjects.json`.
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

from scripts import story_forge as sf                   # noqa: E402

EL5M = "AG.LND.EL5M.ZS"
COOK = "EG.CFT.ACCS.ZS"
ARRV = "ST.INT.ARVL"
GHG = "EN.GHG.ALL.MT.CE.AR5"
FOREST = "AG.LND.FRST.ZS"
# Real catalogue lines, as the forge reads them.
MOUTHFULS = {
    EL5M: "Land area where elevation is below 5 meters (% of total land area)",
    COOK: "Access to clean fuels and technologies for cooking (% of population)",
    ARRV: "International tourism, number of arrivals",
    GHG: "Total greenhouse gas emissions excluding LULUCF (Mt CO2e)",
}
SPLITS = {
    "AG.LND.EL5M.RU.ZS": "Rural land area where elevation is below 5 meters (% of total land area)",
    "EG.CFT.ACCS.UR.ZS": "Access to clean fuels and technologies for cooking, urban (% of urban population)",
    "SP.POP.1564.FE.ZS": "Population ages 15-64, female (% of female population)",
    "SH.STA.STNT.MA.ZS": "Prevalence of stunting, height for age, male (% of children under 5)",
}
SPEAKS = {FOREST: "Forest area (% of land area)"}


class ACatalogue(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="forge-names-"))
        self._saved = {k: getattr(sf, k) for k in ("CACHE", "SUBJECTS")}
        sf.CACHE = self.tmp / "cache"
        sf.SUBJECTS = self.tmp / "state" / "forge_subjects.json"
        self.asked: list[list[str]] = []
        self.catalogue = {**MOUTHFULS, **SPLITS, **SPEAKS}
        self._p = mock.patch.object(
            sf, "wb_indicators",
            lambda: [{"id": i, "name": n, "source": 2}
                     for i, n in sorted(self.catalogue.items())])
        self._p.start()

    def tearDown(self):
        self._p.stop()
        for k, v in self._saved.items():
            setattr(sf, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _brain(self, answer):
        """A fake namer: `answer` is the dict it returns, or None for no brain."""
        def ask(specs):
            self.asked.append([s["id"] for s in specs])
            return answer
        return mock.patch.object(sf, "_ask_subjects", ask)

    def _candidates(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            pool = sf.candidates(set())
        return pool, out.getvalue()

    def _topics(self, pool):
        return {s["id"]: s["topic"] for lst in pool.values() for s in lst}

    def _memory(self):
        return json.loads(sf.SUBJECTS.read_text())["names"] if sf.SUBJECTS.exists() else {}


class AMouthfulGoesToTheBrainForItsSubject(ACatalogue):
    def test_the_brains_subject_is_the_topic_and_is_remembered(self):
        with self._brain({EL5M: "Land below 5 metres", COOK: "Clean cooking fuel",
                          ARRV: "Tourist arrivals", GHG: "Greenhouse gas emissions"}):
            pool, log = self._candidates()
        topics = self._topics(pool)
        self.assertEqual(topics[EL5M], "Land below 5 metres")
        self.assertEqual(topics[COOK], "Clean cooking fuel")
        self.assertEqual(topics[ARRV], "Tourist arrivals")
        self.assertEqual(topics[GHG], "Greenhouse gas emissions")
        self.assertEqual(topics[FOREST], "Forest area", "a speakable name is its own topic")
        # the unit is still the catalogue's
        el5m = next(s for lst in pool.values() for s in lst if s["id"] == EL5M)
        self.assertEqual(el5m["unit"], "% of total land area")
        self.assertIn("brain named 4 of 4", log)
        mem = self._memory()
        self.assertEqual(mem[EL5M]["subject"], "Land below 5 metres")
        self.assertEqual(mem[EL5M]["name"], MOUTHFULS[EL5M])

    def test_a_remembered_name_is_not_asked_again(self):
        with self._brain({EL5M: "Land below 5 metres", COOK: "Clean cooking fuel",
                          ARRV: "Tourist arrivals", GHG: "Greenhouse gas emissions"}):
            self._candidates()
        with self._brain({}) as _, mock.patch.object(sf, "_ask_subjects") as ask:
            pool, _log = self._candidates()
        ask.assert_not_called()
        self.assertEqual(len(self._topics(pool)), 5)

    def test_a_split_is_never_sent_and_a_speakable_name_asks_nothing(self):
        with self._brain({i: None for i in MOUTHFULS}):
            pool, _log = self._candidates()
        sent = {i for batch in self.asked for i in batch}
        self.assertEqual(sent, set(MOUTHFULS))
        self.assertFalse(sent & set(SPLITS), "a sub-split is not a subject")
        self.assertNotIn(FOREST, sent, "a name that speaks for itself asks nothing")
        self.assertEqual(set(self._topics(pool)), {FOREST})

    def test_only_speakable_names_means_no_call_at_all(self):
        self.catalogue = dict(SPEAKS)
        with mock.patch.object(sf, "_ask_subjects") as ask:
            pool, _log = self._candidates()
        ask.assert_not_called()
        self.assertEqual(set(self._topics(pool)), {FOREST})


class RefusedIsRememberedAndUnansweredWaits(ACatalogue):
    def test_a_refusal_is_remembered_and_the_name_is_dropped(self):
        with self._brain({EL5M: None, COOK: "Clean cooking fuel", ARRV: None, GHG: None}):
            pool, log = self._candidates()
        self.assertEqual(set(self._topics(pool)), {FOREST, COOK})
        self.assertIsNone(self._memory()[EL5M]["subject"])
        self.assertIn("refused 3", log)
        with mock.patch.object(sf, "_ask_subjects") as ask:
            self._candidates()
        ask.assert_not_called()

    def test_a_name_the_brain_skipped_waits_and_is_asked_again(self):
        with self._brain({COOK: "Clean cooking fuel"}):
            pool, _log = self._candidates()
        self.assertEqual(set(self._topics(pool)), {FOREST, COOK})
        self.assertNotIn(EL5M, self._memory())
        with self._brain({EL5M: "Land below 5 metres"}):
            pool, _log = self._candidates()
        self.assertEqual(self.asked[-1], sorted([EL5M, ARRV, GHG]))
        self.assertEqual(set(self._topics(pool)), {FOREST, COOK, EL5M})

    def test_no_brain_is_no_name_and_no_memory(self):
        with self._brain(None):
            pool, log = self._candidates()
        self.assertEqual(set(self._topics(pool)), {FOREST})
        self.assertFalse(sf.SUBJECTS.exists(), "nothing remembered without a verdict")
        self.assertIn("wait for a brain", log)

    def test_a_batch_is_one_call_of_at_most_name_batch(self):
        many = {f"AG.LND.X{i:03d}.ZS": f"Land area where elevation is below {i} meters (sq. km)"
                for i in range(sf.NAME_BATCH + 7)}
        self.catalogue = {**SPEAKS, **many}
        with self._brain({}):
            self._candidates()
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(len(self.asked[0]), sf.NAME_BATCH)


class AnAnswerThatIsNotASubjectIsNotUsed(unittest.TestCase):
    NAME = MOUTHFULS[EL5M]

    def test_what_is_a_subject(self):
        self.assertEqual(sf.clean_subject("Land below 5 metres", self.NAME),
                         ("ok", "Land below 5 metres"))
        self.assertEqual(sf.clean_subject("  land  below five metres. ", self.NAME),
                         ("ok", "Land below five metres"))
        self.assertEqual(sf.clean_subject(None, self.NAME), ("refused", None))

    def test_what_is_not(self):
        from shared import rewrite_mailbox as rw
        too_long = " ".join(["land"] * (rw.MAX_TOPIC_WORDS + 1))
        for bad in (too_long, "Land, below 5 metres", "Land: low ground",
                    "LULUCF land", "Beach erosion", "", "   "):
            state, subject = sf.clean_subject(bad, self.NAME)
            self.assertEqual((state, subject), ("invalid", None), bad)

    def test_an_invalid_answer_is_not_remembered(self):
        tmp = Path(tempfile.mkdtemp(prefix="forge-names-"))
        saved = sf.SUBJECTS
        sf.SUBJECTS = tmp / "forge_subjects.json"
        try:
            spec = {"id": EL5M, "catalogue_name": self.NAME}
            with mock.patch.object(sf, "_ask_subjects",
                                   return_value={EL5M: "Beach erosion"}), \
                    contextlib.redirect_stdout(io.StringIO()):
                out = sf.subject_names([spec])
            self.assertEqual(out, {})
            self.assertFalse(sf.SUBJECTS.exists())
        finally:
            sf.SUBJECTS = saved
            shutil.rmtree(tmp, ignore_errors=True)


class TheWorkflowsPersistWhatTheBrainSaid(unittest.TestCase):
    def test_both_forge_workflows_commit_the_subjects_file(self):
        for wf in ("story_forge.yml", "explainer.yml"):
            text = (REPO / ".github" / "workflows" / wf).read_text(encoding="utf-8")
            self.assertIn("state/forge_subjects.json", text, wf)
            self.assertIn("state/forge_used.json", text, wf)


if __name__ == "__main__":
    unittest.main()
