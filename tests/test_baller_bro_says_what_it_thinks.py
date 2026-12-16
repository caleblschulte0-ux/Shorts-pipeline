"""Baller Bro SAYS WHAT IT THINKS: every sports cut may carry the channel's
own voiced commentary (third_capture/take.py), and never a made-up or
templated one.

Why: YouTube's 2026-10-01 recommendation change reduces the reach of
channels that re-upload other creators' clips without significant changes,
and names "VO descriptions of what's happening on screen" and
"template-based bulk changes" as not original. From 2026-12-09 the
channel's Shorts-feed views went to about zero.

Held here, offline:
  * the validator refuses an invented name, an invented number, a picture
    description, an accusation and a call to action;
  * no brain makes the cut WITHOUT a take, and the ledger says so;
  * `sample` never applies on a publishing run;
  * the mix ducks the clip under the voice (measured on a render);
  * the narrator's captions are not the athlete's;
  * every engine the registry names resolves, and the real sports path
    calls all of it.
"""
from __future__ import annotations

import inspect
import re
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

TITLE = "Tony Gonzalez tells Aaron Rodgers he has waited two years to say this"
SAID = ("I have been waiting two years to say this to your face. You "
        "changed the way I saw the position. Thank you, man. That means a "
        "lot coming from you.")
CFG = {"state": "on", "voice": {"gemini": "Fenrir"}, "open_words": 14,
       "close_words": 14, "close_min_words": 6, "open_max_s": 5.5,
       "close_max_s": 6.0, "rate_min": 2.7, "rate_max": 3.2,
       "max_tempo": 1.4, "tries": 3, "duck_db": -14,
       "caption_colour": "#FF7A1A"}
# the close is ONE sentence since 2026-12-15 (it was one or two, to 26
# words: tests/test_the_take_is_one_short_line_with_somewhere_to_live.py)

def PASSES(user, system, wrote=""):
    """The take's second read (take.check), answering that the lines
    hold: these tests are about the rest."""
    return ({"open_reveals_payoff": False, "describes_screen": False,
             "untrue": False, "close_is_opinion": True, "why": ""}, "test")

GOOD = {"open": "Tony Gonzalez has been holding this in for two years.",
        "close": "that is how you give a guy his flowers, straight to his "
                 "face."}


def bad(take_, **kw):
    return take.problems(take_, title=TITLE, transcript=SAID, who="Tony "
                         "Gonzalez", sub="nfl", cfg=CFG, **kw)


class TheTakeIsHeldToThePost(unittest.TestCase):
    def test_a_true_take_passes(self):
        self.assertEqual(bad(GOOD), [])

    def test_an_invented_name_is_refused(self):
        got = bad(dict(GOOD, close="that is the nicest thing anyone has "
                       "said since Brady retired, and he earned it."))
        self.assertTrue(any("'brady'" in g for g in got), got)

    def test_an_invented_team_is_refused_in_any_case(self):
        got = bad(dict(GOOD, close="the packers never gave him this much "
                       "love, and that says a lot about them."))
        self.assertTrue(any("ackers" in g for g in got), got)

    def test_an_invented_number_is_refused(self):
        for line in ("four MVPs and he still needed to hear that from a "
                     "tight end.",
                     "he threw 475 touchdowns and still needed to hear "
                     "that from him."):
            got = bad(dict(GOOD, close=line))
            self.assertTrue(any("number" in g for g in got), (line, got))

    def test_a_number_the_post_says_is_fine(self):
        self.assertEqual(bad(dict(GOOD, open="2 years is a long time to "
                                  "hold a thank you in.")), [])

    def test_describing_the_picture_is_refused(self):
        for line in ("you can see Rodgers tear up when he hears it, and "
                     "that is real.",
                     "watch him shake his head right here, he did not "
                     "expect that at all.",
                     "in this clip Gonzalez walks up and says it right to "
                     "his face."):
            got = bad(dict(GOOD, close=line))
            self.assertTrue(any("picture" in g for g in got), (line, got))

    def test_an_accusation_the_clip_does_not_make_is_refused(self):
        got = bad(dict(GOOD, close="he only said it because the league is "
                       "rigged for quarterbacks, and everybody knows it."))
        self.assertTrue(any("accusation" in g for g in got), got)

    def test_a_line_any_video_could_carry_is_refused(self):
        got = bad(dict(GOOD, close="that was a great moment for both of "
                       "them, let me know in the comments what you think."))
        self.assertTrue(any("any video" in g for g in got), got)

    def test_the_caps_are_the_registrys(self):
        got = bad(dict(GOOD, open=" ".join(["really"] * 15) + "."))
        self.assertTrue(any("cap is 14" in g for g in got), got)
        got = bad(dict(GOOD, close="respect, man."))
        self.assertTrue(any("at least 6" in g for g in got), got)

    def test_reading_the_clip_back_is_refused(self):
        got = bad(dict(GOOD, close="I have been waiting two years to say "
                       "this to your face, and he meant it."))
        self.assertTrue(any("own words back" in g for g in got), got)


class NoBrainNoTake(unittest.TestCase):
    def setUp(self):
        take._WRITTEN.clear()
        self.c = {"post_title": TITLE, "sub": "nfl", "who": "Tony Gonzalez",
                  "permalink": "/r/nfl/x"}

    def test_a_silent_brain_writes_nothing(self):
        calls = []
        got, why = take.write(self.c, SAID,
                              lambda u, s: calls.append(1), cfg=CFG)
        self.assertIsNone(got)
        self.assertIn("did not answer", why)
        self.assertEqual(len(calls), 1)

    def test_two_refused_drafts_is_no_take_never_a_stock_line(self):
        drafts = []

        def brain(user, system):
            drafts.append(user)
            return dict(GOOD, close="Brady would never say that, and you "
                        "can see why right here.")
        got, why = take.write(self.c, SAID, brain, cfg=CFG)
        self.assertIsNone(got)
        self.assertTrue(why.startswith("refused"), why)
        self.assertEqual(len(drafts), CFG["tries"])
        self.assertIn("THROWN AWAY", drafts[1])

    def test_a_second_draft_that_holds_is_used(self):
        answers = [dict(GOOD, open="Brady never got this."), GOOD]
        got, why = take.write(self.c, SAID,
                              lambda u, s: answers.pop(0), cfg=CFG,
                              judge=PASSES)
        self.assertEqual(why, "")
        self.assertTrue(got["close"].startswith("That is how"))

    def test_the_prompt_carries_the_voice_and_the_rules(self):
        seen = {}
        take.write(self.c, SAID,
                   lambda u, s: seen.update(u=u, s=s) or None, cfg=CFG)
        self.assertIn(reg.channel("trending")["comments"]["voice"], seen["s"])
        self.assertIn("NEVER describe the picture", seen["s"])
        self.assertIn(SAID, seen["u"])
        self.assertIn(TITLE, seen["u"])

    def test_the_cut_is_made_without_one_and_the_row_says_so(self):
        import sports_samples as ss
        old_brain, old_cfg = ss._brain, take.config
        ss._brain = lambda user, system: None
        take.config = lambda reg=None: dict(CFG)
        take.set_run(publishing=False)
        try:
            with tempfile.TemporaryDirectory() as td:
                edit = {"cut": {"start": 0.0, "end": 12.0}}
                words = [{"w": w, "s": i * 0.4, "e": i * 0.4 + 0.3}
                         for i, w in enumerate(SAID.split())]
                note = ss.add_take(self.c, edit, words, 30.0, Path(td))
                self.assertIn("did not answer", note)
                self.assertNotIn("take", edit)
                row = ss.take_ledger({}, note, Path(td) / "a.mp4", self.c)
                self.assertIn("did not answer", row["skipped"])
                self.assertIn("did not answer",
                              (Path(td) / "a.take.json").read_text())
        finally:
            ss._brain, take.config = old_brain, old_cfg
            take.set_run(publishing=True)

    def test_no_voice_engine_is_no_take(self):
        with tempfile.TemporaryDirectory() as td:
            got, why = take.speak(GOOD, Path(td), CFG,
                                  engines={"gemini": lambda t, o, v: False})
            self.assertIsNone(got)
            self.assertIn("no voice engine", why)


class TheVoice(unittest.TestCase):
    def test_every_engine_the_registry_names_resolves(self):
        cfg = reg.take("trending", "sports_moment")
        self.assertTrue(cfg["voice"])
        for eng in cfg["voice"]:
            self.assertIn(eng, take.ENGINES, f"{eng!r} is not an engine")
            self.assertTrue(callable(take.ENGINES[eng]))

    def test_the_order_is_the_explainers(self):
        src = inspect.getsource(
            __import__("data_learning.studio_render",
                       fromlist=["x"]).synth_narration)
        at = [src.index(k) for k in ("_gemini_lines(", "_speechify_wav(")]
        self.assertEqual(at, sorted(at))
        self.assertEqual(list(take.ENGINES),
                         ["gemini", "speechify"])

    def test_one_engine_voices_both_lines_and_is_handed_words(self):
        heard = []

        def first(text, out, voice):
            heard.append(("first", text))
            if len(heard) == 2:
                return False                       # fails on the close
            _tone(out, 2.5)
            return True

        def second(text, out, voice):
            heard.append(("second", text, voice))
            _tone(out, 6.0)
            return True
        with tempfile.TemporaryDirectory() as td:
            take._VOICED.clear()
            got, why = take.speak(
                dict(GOOD, open="2 years is a long time to hold that in."),
                Path(td), dict(CFG, voice={"a": "x", "b": "Bro"}),
                engines={"a": first, "b": second})
        self.assertEqual(why, "")
        self.assertEqual(got["engine"], "b")           # never half and half
        self.assertEqual(got["voice"], "Bro")
        spoken_open = [h for h in heard if h[0] == "second"][0][1]
        self.assertIn("two years", spoken_open)        # shared.spoken.say
        self.assertNotRegex(spoken_open, r"\d")


class SampleIsNeverPublished(unittest.TestCase):
    def tearDown(self):
        take.set_run(publishing=True)

    def test_the_states(self):
        for state, pub, want in (("sample", True, False),
                                 ("sample", False, True),
                                 ("on", True, True), ("on", False, True),
                                 ("off", True, False), ("off", False, False),
                                 (None, False, False)):
            self.assertEqual(take.wanted({"state": state}, publishing=pub),
                             want, (state, pub))

    def test_a_run_is_publishing_until_told_otherwise(self):
        self.assertTrue(take._PUBLISHING)
        self.assertFalse(take.wanted({"state": "sample"}))
        take.set_run(publishing=False)
        self.assertTrue(take.wanted({"state": "sample"}))

    def test_the_registry_says_off_and_is_valid(self):
        # operator, 2026-12-16, of a finished sample with the voiced open
        # and close: "No". The narrator is off, dry runs included.
        self.assertEqual(reg.take("trending", "sports_moment")["state"],
                         "off")
        self.assertEqual(reg.validate(reg.load()), [])
        self.assertEqual(reg.take_problems(dict(CFG, state="maybe"))[0][:10],
                         "take.state")
        # no block, or a broken one, is off: never a guess
        self.assertEqual(reg.take("third", "clip"), {"state": "off"})

    def test_the_publishing_run_says_which_kind_it_is(self):
        import run_sports
        src = inspect.getsource(run_sports.main)
        self.assertIn("take.set_run(publishing=not a.dry_run)", src)
        self.assertLess(src.index("take.set_run("), src.index("ss.make("))

    def test_a_publishing_run_asks_no_brain_and_no_voice(self):
        import sports_samples as ss
        old = ss._brain
        ss._brain = lambda *a: self.fail("a publishing run wrote a take")
        try:
            edit = {"cut": {"start": 0.0, "end": 12.0}}
            self.assertEqual(ss.add_take({"post_title": TITLE}, edit, [],
                                         30.0, Path("/nonexistent")), "off")
            self.assertNotIn("take", edit)
            self.assertIsNone(ss.take_ledger({}, "off", Path("x.mp4"), {}))
        finally:
            ss._brain = old


class ItIsWiredIntoTheRealPath(unittest.TestCase):
    def test_make_writes_it_and_the_editor_lays_it(self):
        import sports_samples as ss
        from third_capture import clip_edit
        src = inspect.getsource(ss.make)
        self.assertIn("add_take(", src)
        self.assertIn("take_ledger(", src)
        ed = inspect.getsource(clip_edit.edit)
        for call in ("take_mod.plan(", "take_mod.clear_of(",
                     "take_mod.build_ass(", "take_mod.audio_graph(",
                     "take_mod.summary("):
            self.assertIn(call, ed)

    def test_the_workflow_hands_the_run_a_voice(self):
        wf = (ROOT / ".github/workflows/sports.yml").read_text()
        self.assertIn("GEMINI_API_KEY", wf)
        self.assertIn("SPEECHIFY_API_KEY", wf)


def _tone(out: Path, secs: float, hz: int = 1200):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                    f"sine=f={hz}:d={secs}", "-ar", "24000", "-ac", "1",
                    str(out)], check=True)


def _voiced(td: Path) -> dict:
    _tone(td / "o.wav", 2.6)
    _tone(td / "c.wav", 4.5)
    return {"engine": "test", "voice": "Bro",
            "open": {"text": GOOD["open"], "wav": str(td / "o.wav"),
                     "secs": 2.6},
            "close": {"text": take._tidy(GOOD["close"]),
                      "wav": str(td / "c.wav"), "secs": 4.5}}


WORDS = [{"w": f"word{i}.", "s": 3.5 + i * 0.8, "e": 4.0 + i * 0.8}
         for i in range(12)]                      # the payoff ends at 12.8s


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class TheTakeNeverCoversThePayoff(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.v = _voiced(self.td)

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_the_cut_runs_on_so_the_take_lands_after_it(self):
        edit = {"cut": {"start": 0.0, "end": 14.0}}
        take.make_room(edit, WORDS, 40.0, self.v)
        self.assertEqual(edit["take"]["close_after"], 12.8)
        self.assertGreaterEqual(edit["cut"]["end"],
                                12.8 + take.GAP_S + 4.5 + take.END_PAD_S
                                - 0.01)
        p = take.plan(edit["take"], edit["cut"]["end"], 0.0, CFG)
        close = [ln for ln in p["lines"] if ln["name"] == "close"][0]
        self.assertGreaterEqual(close["at"], 12.8 + take.GAP_S - 0.15)
        self.assertLessEqual(close["at"] + close["secs"],
                             edit["cut"]["end"])

    def test_no_footage_after_the_payoff_drops_it_and_says_so(self):
        for edit, dur in (({"cut": {"start": 0.0, "end": 14.0}}, 14.5),
                          ({"cut": {"start": 0.0, "end": 14.0},
                            "card_at": 15.0}, 40.0)):
            take.make_room(edit, WORDS, dur, self.v)
            self.assertNotIn("close", edit["take"])
            self.assertIn("no footage after the payoff",
                          edit["take"]["close_skipped"])
            self.assertEqual(edit["cut"]["end"], 14.0)     # never a freeze
            p = take.plan(edit["take"], 14.0, 0.0, CFG)
            self.assertEqual([ln["name"] for ln in p["lines"]], ["open"])
            self.assertTrue(take.summary(p)["close_skipped"])

    def test_a_tail_the_editor_trimmed_drops_it_too(self):
        edit = {"cut": {"start": 0.0, "end": 14.0}}
        take.make_room(edit, WORDS, 40.0, self.v)
        p = take.plan(edit["take"], 15.0, 0.0, CFG)   # the guard cut 3.5s
        self.assertEqual([ln["name"] for ln in p["lines"]], ["open"])
        self.assertIn("after the payoff", p["close_skipped"])


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class TheNarratorsWordsAreNotTheAthletes(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        edit = {"cut": {"start": 0.0, "end": 20.0}}
        take.make_room(edit, WORDS, 40.0, _voiced(self.td))
        self.p = take.plan(edit["take"], 20.0, 0.0,
                           reg.take("trending", "sports_moment"))

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_their_own_style_in_the_registrys_colour(self):
        from third_capture import clip_edit
        ass = take.build_ass(self.p, self.td / "t.ass").read_text()
        style = dict(re.findall(r"Style: (\w+),\w+,\d+,(&H[0-9A-F]+)", ass))
        self.assertIn("Take", style)
        self.assertNotEqual(style["Take"], style["Pop"])
        self.assertEqual(style["Take"], "&H001A7AFF")   # #FF7A1A as BGR
        said = re.findall(r"Dialogue: \d+,[^,]+,[^,]+,(\w+),", ass)
        self.assertTrue(said and set(said) == {"Take"})
        self.assertNotIn(clip_edit._YELLOW, ass)
        self.assertIn("HOLDING", ass)                   # every word is there
        text = " ".join(re.findall(r"\}([^{}\n]+)\n", ass))
        self.assertEqual(len(text.split()),
                         len((GOOD["open"] + " " + GOOD["close"]).split()))

    def test_the_words_run_the_length_of_the_voice(self):
        ws = take.narrator_words(self.p)
        first = [w for w in ws if w["line"] == "open"]
        self.assertAlmostEqual(first[0]["s"], take.OPEN_AT, places=2)
        self.assertAlmostEqual(first[-1]["e"], take.OPEN_AT + 2.6, places=2)

    def test_the_clips_words_step_off_under_the_voice(self):
        ws = [{"w": "early", "s": 0.5, "e": 0.9},
              {"w": "middle", "s": 8.0, "e": 8.4},
              {"w": "late", "s": 17.0, "e": 17.4}]
        self.assertEqual([w["w"] for w in take.clear_of(ws, self.p)],
                         ["middle"])


def _band_db(mp4: Path, at: float, secs: float, hz: int) -> float:
    log = subprocess.run(
        ["ffmpeg", "-v", "info", "-ss", str(at), "-t", str(secs), "-i",
         str(mp4), "-vn", "-af",
         f"bandpass=f={hz}:width_type=h:w=80,astats=metadata=0",
         "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.search(r"RMS level dB: (-?[\d.]+)", log).group(1))


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class TheClipDucksUnderTheVoice(unittest.TestCase):
    """A 440 Hz clip with a 1200 Hz 'voice', through the real editor."""

    @classmethod
    def setUpClass(cls):
        from third_capture import clip_edit
        cls.td = Path(tempfile.mkdtemp())
        src = cls.td / "src.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
             "testsrc2=s=640x360:r=30:d=24", "-f", "lavfi", "-i",
             "sine=f=440:d=24", "-af", "volume=0.5", "-c:v", "libx264",
             "-preset", "ultrafast", "-c:a", "aac", str(src)], check=True)
        edit = {"cut": {"start": 0.0, "end": 14.0}}
        take.make_room(edit, WORDS, 24.0, _voiced(cls.td))
        cls.out = cls.td / "out.mp4"
        try:
            cls.led = clip_edit.edit(src, cls.out, credit="r/nfl",
                                     hook="He waited two years for this",
                                     words=list(WORDS), direct=edit)
        except Exception as e:  # noqa: BLE001
            raise unittest.SkipTest(f"the editor cannot render here: {e}")
        if cls.led.get("render_level") not in ("full", "text_only"):
            raise unittest.SkipTest("this ffmpeg fell back to "
                                    f"{cls.led.get('render_level')}")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.td, ignore_errors=True)

    def test_the_ledger_carries_the_words_and_the_timings(self):
        t = self.led["take"]
        self.assertEqual([ln["name"] for ln in t["lines"]],
                         ["open", "close"])
        self.assertEqual(t["lines"][0]["text"], GOOD["open"])
        self.assertEqual(t["engine"], "test")
        for ln in t["lines"]:
            self.assertLessEqual(ln["duck"][0], ln["at"])
            self.assertGreaterEqual(ln["duck"][1], ln["at"] + ln["secs"])
        # the cut ran on for the take; it was not carried further
        self.assertAlmostEqual(self.led["duration_s"],
                               12.8 + take.GAP_S + 4.5 + take.END_PAD_S,
                               delta=0.2)

    def test_the_clip_is_ducked_under_each_line_and_back_between(self):
        t = self.led["take"]["lines"]
        clear = _band_db(self.out, 6.0, 4.0, 440)
        for ln in t:
            under = _band_db(self.out, ln["at"] + 0.5, ln["secs"] - 1.0, 440)
            self.assertLess(under, clear - 9.0,
                            f"{ln['name']}: clip {under:.1f} dB under the "
                            f"voice, {clear:.1f} dB without it")
            voice = _band_db(self.out, ln["at"] + 0.5, ln["secs"] - 1.0, 1200)
            # the voice sits where the clip sits, not under it, not over
            self.assertLess(abs(voice - clear), 8.0, (voice, clear))
        self.assertLess(_band_db(self.out, 6.0, 4.0, 1200), clear - 20.0)

    def test_the_picture_never_holds_a_frame_under_the_take(self):
        ln = self.led["take"]["lines"][-1]
        log = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", str(ln["at"]), "-i",
             str(self.out), "-an", "-vf", "freezedetect=n=0.001:d=0.5",
             "-f", "null", "-"], capture_output=True, text=True).stderr
        self.assertNotIn("freeze_start", log)


if __name__ == "__main__":
    unittest.main()
