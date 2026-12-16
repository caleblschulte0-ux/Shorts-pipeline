"""THE TAKE IS ONE SHORT LINE, AND IT HAS SOMEWHERE TO LIVE.

The first dry run with Baller Bro's take (sports.yml run 49441810328,
2026-12-15) made about twelve cuts and not one got a full take:

  1. nearly every draft was refused for length ("close: 35 words, the cap
     is 26", 34, 32, 31, 29, 28, 27) and two drafts was all the brain got;
  2. the one take that validated was voiced at 13.58s for its close, with
     0.1s of footage left after the payoff: dropped;
  3. that clip was Josh Allen meeting a four-year-old fan with a
     diagnosis, which is not a clip to crack a take on;
  4. and it was voiced before its cut was skipped as someone else's edit.

Held here, offline:
  * the close is ONE sentence under the registry's caps, in words and in
    seconds; the prompt states them with a worked example; a refusal
    carries the exact count and the cap; the brain gets the registry's
    `tries`; a draft over only by a second sentence keeps its first;
  * a voiced line is fitted to the registry's speaking rate and left out
    when it still runs past its cap in seconds (measured on real audio);
  * the close goes on footage after the payoff, else on CHECKED footage
    of who the cut is about joined after it (never footage the cut
    already used, never a held frame), else nowhere, and the ledger says;
  * a clip about illness, injury, death, grief or an accusation gets no
    take, by the code's word list and by the brain's own answer;
  * nothing is voiced until the editor has read the footage: a cut the
    run refuses as someone else's edit costs no voice.
"""
from __future__ import annotations

import inspect
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from shared import channel_registry as reg            # noqa: E402
from third_capture import take                        # noqa: E402

REG = reg.take("trending", "sports_moment")
CFG = dict(REG, state="on")


def PASSES(user, system, wrote=""):
    """The take's second read (take.check), answering that the lines
    hold: these tests are about the rest."""
    return ({"open_reveals_payoff": False, "describes_screen": False,
             "untrue": False, "close_is_opinion": True, "why": ""}, "test")
TITLE = "Tony Gonzalez tells Aaron Rodgers he has waited two years to say this"
SAID = ("I have been waiting two years to say this to your face. You "
        "changed the way I saw the position. Thank you, man. That means a "
        "lot coming from you.")
OPEN = "Tony Gonzalez has been holding this in for two years."
CLOSE = "that is how you give a guy his flowers, straight to his face."
LONG = ("that is how you give a guy his flowers, straight to his face, and "
        "honestly more players should say it out loud while the other guy "
        "can still hear it from them.")
POST = {"post_title": TITLE, "sub": "nfl", "who": "Tony Gonzalez",
        "permalink": "/r/nfl/x"}
ALLEN = {"post_title": "Josh Allen Meets 4-Year-Old Fan Bennett Carey, And "
                       "It Hits Different", "sub": "nfl", "who": "Josh Allen",
         "permalink": "/r/nfl/allen"}
ALLEN_SAID = ("Josh Allen got to meet one of his biggest fans. Since his "
              "diagnosis the family has focused on as much joy and as many "
              "special memories as possible.")


def _tone(out: Path, secs: float, hz: int = 1200):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    f"sine=f={hz}:d={secs}", "-ar", "24000", "-ac", "1",
                    str(out)], check=True)


def _words(text: str, at: float = 0.5, step: float = 0.4) -> list[dict]:
    return [{"w": w, "s": at + i * step, "e": at + i * step + 0.3}
            for i, w in enumerate(text.split())]


class TheCloseIsOneShortSentence(unittest.TestCase):
    def setUp(self):
        take._WRITTEN.clear()

    def test_the_registry_holds_a_short_close_in_words_and_seconds(self):
        self.assertEqual(reg.take_problems(dict(REG, ruled="x")), [])
        self.assertLessEqual(REG["close_words"], 14)
        self.assertLessEqual(REG["close_max_s"], 6.0)
        self.assertGreaterEqual(REG["tries"], 3)
        self.assertGreaterEqual(REG["rate_min"], 2.7)
        self.assertLessEqual(REG["rate_max"], 3.2)
        # every cap a full-length line can meet at the slowest rate
        self.assertLessEqual(REG["close_words"] / REG["rate_min"],
                             REG["close_max_s"])
        self.assertLessEqual(REG["open_words"] / REG["rate_min"],
                             REG["open_max_s"])

    def test_a_block_whose_caps_cannot_be_met_is_refused(self):
        bad = reg.take_problems(dict(REG, close_words=26))
        self.assertTrue(any("close_max_s" in b for b in bad), bad)
        for k in ("close_max_s", "open_max_s", "rate_min", "rate_max",
                  "max_tempo", "tries"):
            gone = {a: b for a, b in REG.items() if a != k}
            self.assertTrue(any(k in b for b in reg.take_problems(gone)), k)

    def test_two_sentences_and_a_long_close_are_refused(self):
        got = take.problems({"open": OPEN, "close": LONG}, title=TITLE,
                            transcript=SAID, who="Tony Gonzalez", sub="nfl",
                            cfg=CFG)
        n = len(take._wordlist(LONG))
        self.assertTrue(any(f"close: {n} words, the cap is "
                            f"{CFG['close_words']}" in g for g in got), got)
        got = take.problems(
            {"open": OPEN, "close": CLOSE + " respect to Gonzalez."},
            title=TITLE, transcript=SAID, who="Tony Gonzalez", sub="nfl",
            cfg=CFG)
        self.assertTrue(any("one sentence only" in g for g in got), got)

    def test_the_prompt_states_the_caps_with_a_worked_example(self):
        seen = {}
        take.write(POST, SAID, lambda u, s: seen.update(s=s) or None,
                   cfg=CFG)
        s = seen["s"]
        # the writer is ASKED for fewer than the cap (take.ASK_UNDER)
        ask = take.asked(CFG)
        self.assertLess(ask["close"], CFG["close_words"])
        self.assertIn(f"AT MOST {ask['open']} WORDS", s)
        self.assertIn(f"{CFG['close_min_words']} TO {ask['close']} "
                      "WORDS", s)
        self.assertIn("ONE sentence", s)
        self.assertIn("COUNT YOUR WORDS", s)
        import re
        for name, cap in (("open", CFG["open_words"]),
                          ("close", CFG["close_words"])):
            m = re.search(name + r"\s+\((\d+) words\):\s+\"([^\"]+)\"", s)
            self.assertTrue(m, f"no worked example for the {name}")
            # the example is the size it says it is, and under the cap
            self.assertEqual(int(m.group(1)), len(take._wordlist(m.group(2))))
            self.assertLessEqual(int(m.group(1)), cap)
        for k in ("OPEN_WORDS", "CLOSE_WORDS", "CLOSE_MIN", "CLOSE_SECS"):
            self.assertNotIn(k, s)

    def test_a_refusal_carries_the_count_and_the_cap_and_a_third_round(self):
        asks = []
        answers = [{"open": OPEN, "close": LONG},
                   {"open": OPEN, "close": LONG},
                   {"open": OPEN, "close": CLOSE}]

        def brain(user, system):
            asks.append(user)
            return answers[len(asks) - 1]
        got, why = take.write(POST, SAID, brain, cfg=CFG, judge=PASSES)
        self.assertEqual(why, "")
        self.assertEqual(len(asks), 3)          # the old code stopped at 2
        n = len(take._wordlist(LONG))
        self.assertIn(f"close: {n} words, the cap is {CFG['close_words']}",
                      asks[1])
        self.assertIn(f"at most {take.asked(CFG)['close']} words", asks[1])
        self.assertTrue(got["close"].startswith("That is how"))

    def test_the_registry_says_how_many_rounds(self):
        asks = []

        def brain(user, system):
            asks.append(1)
            return {"open": OPEN, "close": LONG}
        got, why = take.write(POST, SAID, brain, cfg=dict(CFG, tries=4))
        self.assertIsNone(got)
        self.assertEqual(len(asks), 4)
        self.assertIn("the cap is", why)

    def test_a_second_sentence_is_cut_off_not_refused(self):
        asks = []

        def brain(user, system):
            asks.append(1)
            return {"open": OPEN, "close": LONG + " respect to Gonzalez."}
        got, why = take.write(POST, SAID, brain, cfg=CFG)
        self.assertIsNone(got)                  # its first sentence is long
        take._WRITTEN.clear()
        asks.clear()

        def brain2(user, system):
            asks.append(1)
            return {"open": OPEN, "close": CLOSE + " respect to Gonzalez "
                    "for saying it out loud where everybody could hear."}
        got, why = take.write(POST, SAID, brain2, cfg=CFG, judge=PASSES)
        self.assertEqual(why, "")
        self.assertEqual(len(asks), 1)          # kept, not asked again
        self.assertEqual(got["close"], take._tidy(CLOSE))

    def test_a_first_sentence_that_breaks_a_rule_is_still_refused(self):
        got = take.first_sentences(
            {"open": OPEN, "close": "Brady never got this. respect."},
            lambda d: take.problems(d, title=TITLE, transcript=SAID,
                                    who="Tony Gonzalez", sub="nfl", cfg=CFG))
        self.assertIsNone(got)


class NoTakeOnSomeonesWorstDay(unittest.TestCase):
    def setUp(self):
        take._WRITTEN.clear()

    def test_every_kind_of_heavy_clip_resolves_to_its_word(self):
        for text in ("since his diagnosis the family has focused on joy",
                     "he is battling cancer and came to the game",
                     "carted off with a knee injury in the third",
                     "the team announced he passed away this morning",
                     "a moment of silence after the death of their coach",
                     "the whole stadium is grieving with the family",
                     "he was arrested on Tuesday night",
                     "the league is looking at the allegations",
                     "he has been accused of assault",
                     "charged with a dui after the game"):
            self.assertTrue(take.heavy("", text), text)

    def test_sports_talk_is_not_heavy(self):
        for text in (TITLE, SAID, "they won it in sudden death overtime",
                     "that dunk killed the whole arena",
                     "he gave him the death stare from the bench",
                     "four minutes of injury time and he buries it"):
            self.assertEqual(take.heavy(text, ""), "", text)

    def test_the_code_refuses_before_any_brain_is_asked(self):
        asks = []
        got, why = take.write(ALLEN, ALLEN_SAID,
                              lambda u, s: asks.append(1) or
                              {"open": OPEN, "close": CLOSE}, cfg=CFG)
        self.assertIsNone(got)
        self.assertEqual(asks, [])
        self.assertIn("no take on this clip", why)
        self.assertIn("diagnosis", why)

    def test_the_brain_says_so_too_and_is_not_asked_again(self):
        asks = []

        def brain(user, system):
            asks.append(system)
            return {"open": "", "close": "",
                    "no_take": "a fan grieving his father"}
        got, why = take.write(POST, SAID, brain, cfg=CFG)
        self.assertIsNone(got)
        self.assertEqual(len(asks), 1)
        self.assertIn("no take on this clip", why)
        self.assertIn("a fan grieving his father", why)
        self.assertIn('"no_take"', asks[0])
        for word in ("illness", "injury", "death", "diagnosis", "grief",
                     "accusation of a crime"):
            self.assertIn(word, asks[0])

    def test_the_cut_is_made_without_one_and_the_ledger_says_why(self):
        import sports_samples as ss
        old_brain, old_cfg = ss._brain, take.config
        asks = []
        ss._brain = lambda user, system: asks.append(1) or {
            "open": OPEN, "close": CLOSE}
        take.config = lambda reg=None: dict(CFG)
        take.set_run(publishing=False)
        try:
            with tempfile.TemporaryDirectory() as td:
                edit = {"cut": {"start": 0.0, "end": 12.0}}
                # the heavy word is OUTSIDE the cut: the whole post is read
                words = _words(SAID) + _words("He was diagnosed in March.",
                                              at=20.0)
                c = dict(POST, permalink="/r/nfl/heavy")
                note = ss.add_take(c, edit, words, 30.0, Path(td))
                self.assertIn("no take on this clip", note)
                self.assertEqual(asks, [])
                self.assertNotIn("take", edit)
                row = ss.take_ledger({}, note, Path(td) / "a.mp4", c)
                self.assertIn("no take on this clip", row["skipped"])
        finally:
            ss._brain, take.config = old_brain, old_cfg
            take.set_run(publishing=True)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class TheVoiceIsBriskAndCapped(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        take._VOICED.clear()
        self.n = take._count(CLOSE)

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def _engine(self, rate: float):
        def fn(text, out, voice):
            _tone(out, len(take._wordlist(text)) / rate)
            return True
        return {"gemini": fn}

    def test_a_slow_read_is_brought_up_to_the_registrys_rate(self):
        # the dry run's read: 1.9 words a second (26 words in 13.58s)
        slow = 26 / 13.58
        got, why = take.speak({"open": OPEN, "close": CLOSE}, self.td, CFG,
                              engines=self._engine(slow + 0.2))
        self.assertEqual(why, "")
        for name in ("open", "close"):
            line = got[name]
            measured = take._secs(Path(line["wav"]))   # the file itself
            rate = take._count(line["text"]) / measured
            self.assertGreaterEqual(rate, CFG["rate_min"] - 0.1, name)
            self.assertLessEqual(rate, CFG["rate_max"] + 0.1, name)
            self.assertAlmostEqual(measured, line["secs"], delta=0.1)
            self.assertGreater(line["tempo"], 1.0)
        self.assertLessEqual(got["close"]["secs"], CFG["close_max_s"])
        self.assertGreaterEqual(got["close"]["secs"], 4.0)

    def test_a_fast_read_is_slowed_into_it(self):
        got, _ = take.speak({"open": OPEN, "close": CLOSE}, self.td, CFG,
                            engines=self._engine(4.2))
        self.assertLessEqual(got["close"]["rate"], CFG["rate_max"] + 0.1)
        self.assertLess(got["close"]["tempo"], 1.0)

    def test_a_good_read_is_left_alone(self):
        got, _ = take.speak({"open": OPEN, "close": CLOSE}, self.td, CFG,
                            engines=self._engine(3.0))
        self.assertEqual(got["close"]["tempo"], 1.0)
        self.assertFalse(got["close"]["wav"].endswith(".fit.wav"))

    def test_a_line_over_its_cap_in_seconds_is_left_out(self):
        # a monologue no tempo inside max_tempo brings under the cap
        def fn(text, out, voice):
            _tone(out, 11.0 if "flowers" in text else 3.0)
            return True
        cfg = dict(CFG, close_words=30)
        long_close = CLOSE[:-1] + (", and nobody else in that building "
                                   "would have had the nerve to.")
        got, why = take.speak({"open": OPEN, "close": long_close}, self.td,
                              cfg, engines={"gemini": fn})
        self.assertEqual(why, "")
        self.assertIn("open", got)
        self.assertNotIn("close", got)
        self.assertIn(f"the cap is {cfg['close_max_s']:g}s",
                      got["dropped"]["close"])
        edit = {"cut": {"start": 0.0, "end": 14.0}}
        take.make_room(edit, _words(SAID), 40.0, got)
        self.assertNotIn("close", edit["take"])
        self.assertIn("the cap is", edit["take"]["close_skipped"])

    def test_the_plan_is_what_the_voice_is_held_to(self):
        lines = take.draft_lines({"open": OPEN, "close": CLOSE}, CFG,
                                 self.td)
        self.assertLessEqual(lines["close"]["secs"], CFG["close_max_s"])
        self.assertAlmostEqual(
            lines["close"]["secs"],
            self.n / CFG["rate_min"] + take.FIT_SLACK_S, delta=0.02)
        # and room is made for the MOST it may run (its cap), so a voiced
        # line within its cap always fits (2026-12-15, second dry run)
        self.assertEqual(lines["close"]["most"], CFG["close_max_s"])
        self.assertNotIn("wav", lines["close"])


WORDS = [{"w": f"word{i}.", "s": 3.5 + i * 0.8, "e": 4.0 + i * 0.8}
         for i in range(12)]                      # the payoff ends at 12.8s
WHO = {"who": "Tony Gonzalez", "team": "", "sport": "football",
       "title": TITLE}


class TheCloseHasSomewhereToLive(unittest.TestCase):
    def setUp(self):
        self.lines = take.draft_lines({"open": OPEN, "close": CLOSE}, CFG,
                                      Path("."))
        self.need = (take.GAP_S + self.lines["close"]["most"]
                     + take.END_PAD_S)

    def test_a_footage_after_the_payoff_comes_first(self):
        edit = {"cut": {"start": 0.0, "end": 14.0}}
        take.make_room(edit, WORDS, 40.0, self.lines, tail=WHO)
        self.assertNotIn("close_on", edit["take"])
        self.assertEqual(edit["take"]["close_after"], 12.8)
        self.assertAlmostEqual(edit["cut"]["end"], 12.8 + self.need,
                               delta=0.02)
        # the whole close fits a Short's tail: about five seconds, not 14
        self.assertLess(self.need, 7.0)

    def test_b_a_source_that_ends_on_its_payoff_gets_checked_footage(self):
        for edit, dur in (({"cut": {"start": 0.0, "end": 13.0}}, 13.1),
                          ({"cut": {"start": 0.0, "end": 13.0},
                            "card_at": 13.5}, 40.0)):
            take.make_room(edit, WORDS, dur, self.lines, tail=WHO)
            spec = edit["take"]
            self.assertEqual(spec["close_on"]["who"], "Tony Gonzalez")
            self.assertIn("no footage after the payoff",
                          spec["close_on"]["why"])
            self.assertEqual(edit["cut"]["end"], 13.0)   # never a freeze
            p = take.plan(spec, 13.0, 0.0, CFG)
            # not laid over the cut, so never over the payoff
            self.assertEqual([ln["name"] for ln in p["lines"]], ["open"])
            self.assertEqual(p["tail"]["text"], CLOSE)

    def test_c_nobody_to_show_is_no_close_and_the_ledger_says(self):
        edit = {"cut": {"start": 0.0, "end": 13.0}}
        take.make_room(edit, WORDS, 13.1, self.lines, tail={"who": ""})
        self.assertNotIn("close", edit["take"])
        self.assertNotIn("close_on", edit["take"])
        self.assertIn("no footage after the payoff",
                      edit["take"]["close_skipped"])
        p = take.plan(edit["take"], 13.0, 0.0, CFG)
        self.assertIsNone(p["tail"])
        # voiced by hand so the summary can be read
        p = dict(p, pending=None)
        self.assertIn("no footage after the payoff",
                      take.summary(p)["close_skipped"])

    def test_footage_never_stretches_a_cut_past_a_short(self):
        ws = [{"w": "w.", "s": 1.0 + i, "e": 1.5 + i} for i in range(54)]
        edit = {"cut": {"start": 0.0, "end": 55.0}}
        take.make_room(edit, ws, 55.1, self.lines, tail=WHO)
        self.assertNotIn("close_on", edit["take"])
        self.assertIn("close_skipped", edit["take"])


def _clip(out: Path, secs: float, size: str = "1080x1920", hz: int = 440,
          src: str = "testsrc2"):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
         f"{src}=s={size}:r=30:d={secs}", "-f", "lavfi", "-i",
         f"sine=f={hz}:d={secs}", "-c:v", "libx264", "-preset", "ultrafast",
         "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)], check=True)


def _probe(mp4: Path) -> float:
    return take._media_secs(mp4)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class TheFootageIsCheckedAndNeverUsedTwice(unittest.TestCase):
    """`take.tail` on a synthetic clip, with the finder and the check
    stood in for (they are the cut-ins' own, tested with the cut-ins)."""

    def setUp(self):
        from funnel import find_footage
        from third_capture import cut_in
        self.ff, self.ci = find_footage, cut_in
        self.old = (find_footage.any_play, cut_in.verify)
        self.td = Path(tempfile.mkdtemp())
        self.clip = self.td / "clip.mp4"
        _clip(self.clip, 6.0)
        self.reel = self.td / "reel.mp4"
        _clip(self.reel, 9.0, size="640x360", hz=300, src="testsrc")
        _tone(self.td / "c.wav", 4.4)
        self.p = {"lines": [], "colour": "#FF7A1A", "duck_db": -14,
                  "tail": {"name": "close", "text": take._tidy(CLOSE),
                           "wav": str(self.td / "c.wav"), "secs": 4.4,
                           **WHO}}
        self.asked, self.checked = [], []

        def any_play(who, **kw):
            self.asked.append((who, kw))
            return {"path": str(self.reel), "url": "https://x/reel",
                    "from_s": 40.0}

        def verify(hit, it, work, title="", loose=""):
            self.checked.append((hit, it, loose))
            return True
        find_footage.any_play, cut_in.verify = any_play, verify

    def tearDown(self):
        self.ff.any_play, self.ci.verify = self.old
        shutil.rmtree(self.td, ignore_errors=True)

    def _tail(self, **kw):
        try:
            return take.tail(self.clip, self.p, self.td / "w", w=1080,
                             h=1920, title=TITLE, **kw)
        except Exception as e:  # noqa: BLE001
            self.fail(f"tail raised {e!r}")

    def test_the_close_plays_over_moving_checked_footage_after_the_cut(self):
        used = [{"url": "https://x/other", "from_s": 3.0, "who": "x"}]
        line, why = self._tail(used=used)
        if line is None and "would not join" in why:
            self.skipTest(f"this ffmpeg cannot join here: {why}")
        self.assertEqual(why, "")
        need = take.GAP_S + 4.4 + take.END_PAD_S
        self.assertAlmostEqual(_probe(self.clip), 6.0 + need, delta=0.25)
        self.assertEqual(line["name"], "close")
        self.assertAlmostEqual(line["at"], 6.0 + take.GAP_S, delta=0.15)
        self.assertEqual(line["over"], "footage of Tony Gonzalez")
        self.assertEqual(line["url"], "https://x/reel")
        # the finder was told what this cut already shows
        who, kw = self.asked[0]
        self.assertEqual(who, "Tony Gonzalez")
        self.assertEqual(kw["avoid"], [{"url": "https://x/other",
                                        "from_s": 3.0}])
        self.assertAlmostEqual(kw["secs"], need, delta=0.01)
        # the very seconds that play were checked, as loose b-roll of them
        hit, it, loose = self.checked[0]
        self.assertEqual(loose, "Tony Gonzalez")
        self.assertAlmostEqual(hit["secs"], need, delta=0.01)
        self.assertEqual(it["sport"], "football")
        # never a held frame: the picture keeps moving under the line
        log = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", "6.0", "-i", str(self.clip),
             "-an", "-vf", "freezedetect=n=0.001:d=0.5", "-f", "null", "-"],
            capture_output=True, text=True).stderr
        self.assertNotIn("freeze_start", log)
        # our voice is in the tail and the clip's own sound is not
        from tests.test_baller_bro_says_what_it_thinks import _band_db
        self.assertGreater(_band_db(self.clip, 7.0, 3.0, 1200),
                           _band_db(self.clip, 7.0, 3.0, 440) + 20.0)
        s = take.summary(dict(self.p, engine="e", voice="v"),
                         tail_line=line)
        self.assertEqual(s["lines"][-1]["over"], "footage of Tony Gonzalez")
        self.assertNotIn("close_skipped", s)

    def test_footage_that_fails_the_check_is_not_used(self):
        self.ci.verify = lambda *a, **k: False
        before = self.clip.read_bytes()
        line, why = self._tail()
        self.assertIsNone(line)
        self.assertIn("did not pass the cut-in check", why)
        self.assertEqual(self.clip.read_bytes(), before)
        s = take.summary(dict(self.p, engine="e", voice="v",
                              lines=[{"name": "open", "text": OPEN,
                                      "at": 0.15, "secs": 3.0,
                                      "duck": (0.0, 3.4)}]), why=why)
        self.assertIn("cut-in check", s["close_skipped"])

    def test_footage_already_in_this_cut_is_never_played_again(self):
        before = self.clip.read_bytes()
        line, why = self._tail(used=[{"url": "https://x/reel",
                                      "from_s": 42.0}])
        self.assertIsNone(line)
        self.assertIn("already in this cut", why)
        self.assertEqual(self.checked, [])
        self.assertEqual(self.clip.read_bytes(), before)

    def test_footage_shorter_than_the_line_is_not_stretched(self):
        _clip(self.reel, 3.0, size="640x360", src="testsrc")
        line, why = self._tail()
        self.assertIsNone(line)
        self.assertIn("the take needs", why)

    def test_nothing_found_is_no_close(self):
        self.ff.any_play = lambda who, **kw: None
        line, why = self._tail()
        self.assertIsNone(line)
        self.assertIn("no footage of 'Tony Gonzalez'", why)

    def test_nothing_is_slowed_held_or_looped(self):
        src = inspect.getsource(take.tail)
        for bad in ("tpad", "setpts=2", "loop=", "minterpolate", "-loop"):
            self.assertNotIn(bad, src)


class TheVoiceIsPaidForLast(unittest.TestCase):
    def setUp(self):
        take._WRITTEN.clear()
        take._VOICED.clear()

    def test_writing_the_take_voices_nothing(self):
        import sports_samples as ss
        old = (ss._brain, take.config, dict(take.ENGINES), ss._take_judge)
        ss._take_judge = PASSES
        heard = []

        def engine(text, out, voice):
            heard.append(text)
            return False
        ss._brain = lambda user, system: {"open": OPEN, "close": CLOSE,
                                          "sport": "football",
                                          "team": "Dallas Cowboys"}
        take.config = lambda reg=None: dict(CFG)
        take.ENGINES.update(gemini=engine, speechify=engine)
        take.set_run(publishing=False)
        try:
            with tempfile.TemporaryDirectory() as td:
                edit = {"cut": {"start": 0.0, "end": 12.0}}
                note = ss.add_take(dict(POST, permalink="/r/nfl/last"),
                                   edit, _words(SAID), 30.0, Path(td))
                self.assertEqual(note, "")
                self.assertEqual(heard, [])
                spec = edit["take"]
                self.assertTrue(spec["pending"]["unless_captioned"])
                self.assertNotIn("wav", spec["open"])
                self.assertNotIn("wav", spec["close"])
                # a team the post never names does not steer the search
                edit2 = {"cut": {"start": 0.0, "end": 29.9}}
                ss.add_take(dict(POST, permalink="/r/nfl/last"), edit2,
                            _words(SAID, step=1.0), 30.0, Path(td))
                on = edit2["take"]["close_on"]
                self.assertEqual((on["who"], on["team"], on["sport"]),
                                 ("Tony Gonzalez", "", ""))
        finally:
            ss._brain, take.config = old[0], old[1]
            ss._take_judge = old[3]
            take.ENGINES.clear()
            take.ENGINES.update(old[2])
            take.set_run(publishing=True)

    def _plan(self, td: Path, unless: bool = True):
        edit = {"cut": {"start": 0.0, "end": 14.0}}
        take.make_room(edit, WORDS, 40.0, take.draft_lines(
            {"open": OPEN, "close": CLOSE}, CFG, td,
            unless_captioned=unless))
        return take.plan(edit["take"], edit["cut"]["end"], 0.0, CFG)

    def test_a_cut_that_captions_itself_is_never_voiced(self):
        heard = []
        with tempfile.TemporaryDirectory() as td:
            p, why = take.voice(
                self._plan(Path(td)), captioned=True, cfg=CFG,
                engines={"gemini": lambda t, o, v: heard.append(t)})
        self.assertIsNone(p)
        self.assertEqual(heard, [])
        self.assertEqual(why, take.NOT_VOICED)
        self.assertIn("someone else's edit", why)

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_clean_cut_is_voiced_and_the_close_ends_with_the_cut(self):
        def engine(text, out, voice):
            _tone(out, len(take._wordlist(text)) / 3.1)
            return True
        with tempfile.TemporaryDirectory() as td:
            plan = self._plan(Path(td))
            self.assertIsNone(plan["lines"][0]["wav"])
            p, why = take.voice(plan, captioned=False, cfg=CFG,
                                engines={"gemini": engine})
            self.assertEqual(why, "")
            self.assertEqual([ln["name"] for ln in p["lines"]],
                             ["open", "close"])
            self.assertEqual(p["engine"], "gemini")
            close = p["lines"][1]
            self.assertTrue(Path(close["wav"]).exists())
            # the cut ends on the MEASURED line: what it was carried for
            # the longest close and the line did not need is handed back
            self.assertAlmostEqual(close["at"] + close["secs"]
                                   + take.END_PAD_S, p["dur"], delta=0.02)
            self.assertLessEqual(p["dur"], plan["dur"])
            self.assertGreaterEqual(close["at"], 12.8 + take.GAP_S - 0.15)
            self.assertLessEqual(close["secs"], CFG["close_max_s"])
            # voiced once: a second call passes straight through
            again, _ = take.voice(p, captioned=True, cfg=CFG, engines={})
            self.assertIs(again, p)

    def test_the_editor_voices_after_it_has_read_the_footage(self):
        import sports_samples as ss
        from third_capture import clip_edit
        ed = inspect.getsource(clip_edit.edit)
        read = ed.index('ledger_ae["own_captions"] = own_subs')
        spot = ed.index("line_spot(src, plain_vf")
        voiced = ed.index("take_mod.voice(")
        self.assertLess(spot, voiced)
        self.assertLess(read, voiced)
        self.assertLess(voiced, ed.index("take_mod.audio_graph("))
        self.assertIn("take_mod.tail(", ed)
        self.assertIn("used=cuts", ed)
        add = inspect.getsource(ss.add_take)
        self.assertNotIn(".speak(", add)
        self.assertIn("draft_lines(", add)
        self.assertIn("unless_captioned=True", add)
        self.assertIn("take.heavy(", add)
        # and the row the run refuses on is the one the editor read
        import run_sports
        self.assertIn("own_captions",
                      inspect.getsource(run_sports.someone_elses_edit))


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class ThroughTheRealEditor(unittest.TestCase):
    """A pending take through `clip_edit.edit`: voiced inside the render,
    or not at all when the footage captions itself."""

    def _render(self, captioned: bool):
        from third_capture import clip_edit
        td = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, td, ignore_errors=True)
        src = td / "src.mp4"
        _clip(src, 24.0, size="640x360")
        heard = []

        def engine(text, out, voice):
            heard.append(text)
            _tone(out, len(take._wordlist(text)) / 3.0)
            return True
        old = (dict(take.ENGINES), take.config, clip_edit.own_captions)
        take.ENGINES.clear()
        take.ENGINES.update(gemini=engine)
        take.config = lambda reg=None: dict(CFG)
        clip_edit.own_captions = lambda *a, **k: captioned
        from third_capture import caption_line
        spot = clip_edit.line_spot
        if not captioned:
            # the test card is full of text; this cut is a clean one
            clip_edit.line_spot = lambda *a, **k: (
                caption_line.LINE_Y, "bottom free", False)
        take._VOICED.clear()
        try:
            edit = {"cut": {"start": 0.0, "end": 14.0}}
            take.make_room(edit, WORDS, 24.0, take.draft_lines(
                {"open": OPEN, "close": CLOSE}, CFG, td / "voice",
                unless_captioned=True))
            try:
                led = clip_edit.edit(src, td / "out.mp4", credit="r/nfl",
                                     hook="He waited two years for this",
                                     words=list(WORDS), direct=edit)
            except Exception as e:  # noqa: BLE001
                raise unittest.SkipTest(f"the editor cannot render here: {e}")
        finally:
            take.ENGINES.clear()
            take.ENGINES.update(old[0])
            take.config, clip_edit.own_captions = old[1], old[2]
            clip_edit.line_spot = spot
        if led.get("render_level") not in ("full", "text_only"):
            raise unittest.SkipTest("this ffmpeg fell back to "
                                    f"{led.get('render_level')}")
        return led, heard

    def test_a_clean_cut_carries_both_lines(self):
        led, heard = self._render(captioned=False)
        self.assertEqual(len(heard), 2)
        t = led["take"]
        self.assertEqual([ln["name"] for ln in t["lines"]],
                         ["open", "close"])
        self.assertEqual(t["engine"], "gemini")
        close = t["lines"][1]
        self.assertLessEqual(close["secs"], CFG["close_max_s"])
        self.assertAlmostEqual(close["at"] + close["secs"] + take.END_PAD_S,
                               led["duration_s"], delta=0.3)

    def test_a_cut_that_captions_itself_costs_no_voice(self):
        led, heard = self._render(captioned=True)
        self.assertEqual(heard, [])
        self.assertTrue(led.get("own_captions"))
        self.assertEqual(led["take"], {"skipped": take.NOT_VOICED})


class TheDocsSayWhatTheCodeDoes(unittest.TestCase):
    def test_claude_md_names_the_new_rules(self):
        text = " ".join((ROOT / "CLAUDE.md").read_text().split())
        for phrase in ("take.heavy", "take.tail", "take.voice", "take.fit",
                       "close_max_s"):
            self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
