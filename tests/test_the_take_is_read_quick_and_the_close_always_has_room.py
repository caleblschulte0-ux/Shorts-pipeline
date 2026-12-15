"""THE TAKE IS READ QUICK, AND A CLOSE WITHIN ITS CAPS ALWAYS HAS ROOM.

The second dry run with Baller Bro's take (sports.yml run 49464918918,
2026-12-15) tried to voice about fourteen takes. One passing cut got a
cold open; none got a close:

  1. six died WHOLE on one line: "no take: no voice engine: gemini: the
     open came out at 1.2 words a second; speechify: the open came out at
     0.0 words a second". One slow read of one line threw away the other
     line and the engine, and "0.0 words a second" was a WAV whose header
     says its data runs 0xFFFFFFFF bytes, read as a 24-hour file;
  2. the ones that were voiced read at about 1.4 words a second and were
     stretched 1.4x ("close 5.59s at 1.97 words a second (tempo 1.4)");
  3. three closes were voiced longer than the room an ESTIMATE had left
     ("the close runs 5.6s voiced, the cut had room for 4.3s — left
     out"), three more lost their room to the pass that trims a cut to 3s
     after its last word ("the cut ends 3.0s after the payoff; the take
     needs 5.4s"), and one b-roll close was dropped because "the footage
     of 'Tristan da Silva' runs 5.5s, the take needs 6.2s".

Held here, offline:
  * a read is measured on its SAMPLES, its silence cut off and its long
    pauses squeezed, before its rate is judged;
  * a slow read is asked for again (the registry's `voice_tries`) with a
    faster direction, the quickest kept; a line that still fails is left
    out and the OTHER line plays, in the same voice;
  * an engine that fails says why (key, HTTP status and body, no audio);
  * room is made for the MOST the close may run, the ending pass leaves
    it alone, and the cut ends on the measured line;
  * b-roll is as long as the voiced line: a second checked moment, or a
    smaller margin, never a dropped line.
"""
from __future__ import annotations

import inspect
import io
import shutil
import struct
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
OPEN = "Tony Gonzalez has been holding this in for two years."
CLOSE = "that is how you give a guy his flowers, straight to his face."
TITLE = "Tony Gonzalez tells Aaron Rodgers he has waited two years"
WORDS = [{"w": f"word{i}.", "s": 3.5 + i * 0.8, "e": 4.0 + i * 0.8}
         for i in range(12)]                      # the payoff ends at 12.8s
WHO = {"who": "Tony Gonzalez", "team": "", "sport": "football",
       "title": TITLE}
FF = shutil.which("ffmpeg")


def _audio(out: Path, parts: list[tuple[str, float]]):
    """A WAV of tones ("t") and silences ("s"), in order."""
    ins, labels = [], ""
    for i, (kind, secs) in enumerate(parts):
        src = f"sine=f=900:d={secs}" if kind == "t" \
            else f"anullsrc=r=24000:cl=mono:d={secs}"
        ins += ["-f", "lavfi", "-t", f"{secs}", "-i", src]
        labels += f"[{i}:a]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex",
                    f"{labels}concat=n={len(parts)}:v=0:a=1[o]", "-map",
                    "[o]", "-ar", "24000", "-ac", "1", str(out)], check=True)


def _tone(out: Path, secs: float):
    _audio(out, [("t", secs)])


def _n(text: str) -> int:
    return take._count(text)


@unittest.skipUnless(FF, "needs ffmpeg")
class AReadIsMeasuredOnItsSamples(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        take._VOICED.clear()

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_a_streamed_header_is_not_a_24_hour_file(self):
        """What "speechify: the open came out at 0.0 words a second" was."""
        def streamed(text, out, voice):
            _tone(out, _n(text) / 3.0)
            b = bytearray(Path(out).read_bytes())
            i = b.find(b"data")
            b[i + 4:i + 8] = struct.pack("<I", 0xFFFFFFFF)
            b[4:8] = struct.pack("<I", 0xFFFFFFFF)
            Path(out).write_bytes(b)
            return True
        probe = self.td / "probe.wav"
        streamed(OPEN, probe, "v")
        self.assertAlmostEqual(take._secs(probe), _n(OPEN) / 3.0, delta=0.1)
        got, why = take.speak({"open": OPEN, "close": CLOSE}, self.td, CFG,
                              engines={"speechify": streamed})
        self.assertEqual(why, "")
        for name in ("open", "close"):
            self.assertAlmostEqual(got[name]["rate"], 3.0, delta=0.15)

    def test_silence_round_and_inside_a_read_is_taken_out_not_sped_up(self):
        n = _n(CLOSE)
        half = n / 3.0 / 2
        raw = self.td / "raw.wav"
        _audio(raw, [("s", 1.0), ("t", half), ("s", 1.2), ("t", half),
                     ("s", 3.0)])
        m, why = take.tighten(raw, self.td / "tight.wav")
        self.assertEqual(why, "")
        self.assertAlmostEqual(m["raw_s"], 2 * half + 5.2, delta=0.1)
        self.assertAlmostEqual(m["lead_s"], 1.0, delta=0.1)
        self.assertAlmostEqual(m["trail_s"], 3.0, delta=0.1)
        self.assertAlmostEqual(m["pauses_s"], 1.2 - take.PAUSE_KEEP_S,
                               delta=0.1)
        self.assertAlmostEqual(m["secs"], 2 * half + take.PAUSE_KEEP_S
                               + 2 * take.EDGE_KEEP_S, delta=0.15)
        self.assertAlmostEqual(take._secs(self.td / "tight.wav"), m["secs"],
                               delta=0.02)

        # and through `speak`: a 1.3-words-a-second file that is a brisk
        # read in silence is voiced at its own speed, no tempo
        def padded(text, out, voice):
            h = _n(text) / 3.0 / 2
            _audio(out, [("s", 1.0), ("t", h), ("s", 1.2), ("t", h),
                         ("s", 3.0)])
            return True
        got, why = take.speak({"close": CLOSE}, self.td, CFG,
                              engines={"gemini": padded})
        self.assertEqual(why, "")
        self.assertEqual(got["close"]["tempo"], 1.0)
        self.assertGreaterEqual(got["close"]["rate"], CFG["rate_min"])

    def test_a_short_pause_is_a_breath_and_is_left_alone(self):
        raw = self.td / "raw.wav"
        _audio(raw, [("t", 2.0), ("s", 0.2), ("t", 2.0)])
        m, _ = take.tighten(raw, self.td / "t.wav")
        self.assertEqual(m["pauses_s"], 0.0)
        self.assertAlmostEqual(m["secs"], 4.2, delta=0.05)

    def test_a_file_that_is_not_audio_says_so(self):
        raw = self.td / "raw.wav"
        raw.write_bytes(b"<html>quota</html>" * 100)
        m, why = take.tighten(raw, self.td / "t.wav")
        self.assertIsNone(m)
        self.assertIn("not audio", why)
        self.assertIn("1800 bytes", why)


@unittest.skipUnless(FF, "needs ffmpeg")
class ASlowReadIsAskedForAgain(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        take._VOICED.clear()

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def test_the_second_read_is_asked_faster_and_the_quickest_is_kept(self):
        asked = []

        def gemini(text, out, voice, attempt=0):
            asked.append((text, attempt))
            # the dry run's read: about 1.4 words a second; then a brisk one
            _tone(out, _n(text) / (1.4 if attempt == 0 else 3.0))
            return True
        got, why = take.speak({"open": OPEN, "close": CLOSE}, self.td, CFG,
                              engines={"gemini": gemini})
        self.assertEqual(why, "")
        self.assertEqual([a for _t, a in asked], [0, 1, 0, 1])
        for name in ("open", "close"):
            self.assertEqual(got[name]["read"], 2)
            self.assertEqual(got[name]["tempo"], 1.0)
            self.assertAlmostEqual(got[name]["rate"], 3.0, delta=0.15)

    def test_the_asks_are_bounded_by_the_registry(self):
        asked = []

        def gemini(text, out, voice, attempt=0):
            asked.append(attempt)
            _tone(out, _n(text) / 1.8)
            return True
        got, _ = take.speak({"close": CLOSE}, self.td, CFG,
                            engines={"gemini": gemini})
        self.assertEqual(asked, list(range(CFG["voice_tries"])))
        self.assertLessEqual(CFG["voice_tries"], 3)
        # the best of them is still fitted, by no more than max_tempo
        self.assertLessEqual(got["close"]["tempo"], CFG["max_tempo"] + 0.001)

    def test_an_engine_that_reads_the_same_twice_is_asked_once(self):
        asked = []

        def plain(text, out, voice):
            asked.append(text)
            _tone(out, _n(text) / 1.6)
            return True
        take.speak({"close": CLOSE}, self.td, CFG,
                   engines={"speechify": plain})
        self.assertEqual(len(asked), 1)
        for eng in take.REREAD:
            self.assertIn(eng, take.ENGINES, f"{eng!r} is not an engine")

    def test_one_slow_line_costs_that_line_not_the_take_or_the_engine(self):
        """"gemini: the open came out at 1.2 words a second" killed six
        takes whole, close included."""
        other = []

        def gemini(text, out, voice, attempt=0):
            slow = "holding" in text                  # the open, every time
            _tone(out, _n(text) / (1.1 if slow else 3.0))
            return True

        def speechify(text, out, voice):
            other.append(text)
            return False
        got, why = take.speak({"open": OPEN, "close": CLOSE}, self.td, CFG,
                              engines={"gemini": gemini,
                                       "speechify": speechify})
        self.assertEqual(why, "")
        self.assertEqual(got["engine"], "gemini")
        self.assertIn("close", got)
        self.assertNotIn("open", got)
        self.assertIn("1.1 words a second", got["dropped"]["open"])
        self.assertEqual(other, [])                  # never a second voice

    def test_the_direction_asks_for_a_quick_sports_radio_read(self):
        note = take.NOTE.lower()
        self.assertIn("sports", note)
        self.assertIn("radio", note)
        self.assertIn("quick", note)
        self.assertIn("punchy", note)
        self.assertNotIn("not a radio voice", note)
        for n in (take.NOTE, take.FASTER):
            self.assertTrue(n.rstrip().endswith("#### TRANSCRIPT"))
        self.assertIn("too slow", take.FASTER)

    def test_gemini_is_handed_the_faster_note_and_measured_untrimmed(self):
        from shared import gemini_voice as gv
        seen = []
        old = (gv.voice_line, gv._key, gv.available)

        def voice_line(text, out, *, name=None, note=None, trim=True):
            seen.append((note, trim, name))
            return True, "m"
        gv.voice_line, gv._key, gv.available = (
            voice_line, lambda: "k", lambda: True)
        try:
            self.assertEqual(take._gemini("x", self.td / "a.wav", "Fenrir"),
                             (True, ""))
            take._gemini("x", self.td / "a.wav", "Fenrir", attempt=1)
        finally:
            gv.voice_line, gv._key, gv.available = old
        self.assertEqual(seen[0], (take.NOTE, False, "Fenrir"))
        self.assertEqual(seen[1][0], take.FASTER)
        self.assertIn("trim", inspect.signature(gv.voice_line).parameters)


class AnEngineThatFailsSaysWhy(unittest.TestCase):
    def setUp(self):
        import os
        from shared import speechify_voice as sv
        self.sv, self.os = sv, os
        self.old = (sv._DEAD, os.environ.get("SPEECHIFY_API_KEY"))
        sv._DEAD = False
        take._VOICED.clear()

    def tearDown(self):
        self.sv._DEAD = self.old[0]
        if self.old[1] is None:
            self.os.environ.pop("SPEECHIFY_API_KEY", None)
        else:
            self.os.environ["SPEECHIFY_API_KEY"] = self.old[1]

    def _speak(self):
        with tempfile.TemporaryDirectory() as td:
            return take.speak({"open": OPEN}, Path(td), CFG,
                              engines={"speechify": take._speechify})

    def test_a_missing_key_is_named(self):
        self.os.environ.pop("SPEECHIFY_API_KEY", None)
        got, why = self._speak()
        self.assertIsNone(got)
        self.assertIn("no SPEECHIFY_API_KEY", why)
        self.assertNotIn("words a second", why)

    def test_the_http_status_and_body_reach_the_reason(self):
        import urllib.error
        import urllib.request
        self.os.environ["SPEECHIFY_API_KEY"] = "k"
        old = urllib.request.urlopen

        def refuse(req, timeout=0):
            raise urllib.error.HTTPError(
                req.full_url, 402, "Payment Required", {},
                io.BytesIO(b'{"message":"out of credits"}'))
        urllib.request.urlopen = refuse
        try:
            got, why = self._speak()
        finally:
            urllib.request.urlopen = old
        self.assertIsNone(got)
        self.assertIn("HTTP 402", why)
        self.assertIn("out of credits", why)
        self.assertIn("henry", why)                    # the voice asked for

    def test_an_answer_with_no_audio_in_it_is_named(self):
        import urllib.request
        self.os.environ["SPEECHIFY_API_KEY"] = "k"
        old = urllib.request.urlopen

        class Answer(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        urllib.request.urlopen = lambda req, timeout=0: Answer(
            b'{"billable_characters_count": 12}')
        try:
            got, why = self._speak()
        finally:
            urllib.request.urlopen = old
        self.assertIsNone(got)
        self.assertIn("no audio_data", why)

    def test_gemini_without_a_key_is_named(self):
        import os
        old = os.environ.pop("GEMINI_API_KEY", None)
        try:
            with tempfile.TemporaryDirectory() as td:
                ok, why = take._gemini("x", Path(td) / "a.wav", "Fenrir")
        finally:
            if old is not None:
                os.environ["GEMINI_API_KEY"] = old
        self.assertFalse(ok)
        self.assertIn("no GEMINI_API_KEY", why)


class TheRegistrySaysHowManyReadsAndHowMuchStretch(unittest.TestCase):
    def test_the_block_names_them(self):
        self.assertIn(REG["voice_tries"], (2, 3))
        # a slow dramatic read played 1.4x is still a slow dramatic read:
        # a read is asked for again long before it is stretched that far
        self.assertLess(REG["max_tempo"], 1.4)
        self.assertLessEqual(REG["reread_tempo"], 1.2)
        self.assertLessEqual(REG["reread_tempo"], REG["max_tempo"])
        self.assertEqual(REG["state"], "sample")

    def test_a_block_without_voice_tries_is_refused(self):
        raw = reg.format_spec("trending", "sports_moment")["take"]
        bad = reg.take_problems({k: v for k, v in raw.items()
                                 if k != "voice_tries"})
        self.assertTrue(any("voice_tries" in b for b in bad), bad)
        bad = reg.take_problems(dict(raw, reread_tempo=raw["max_tempo"] + .1))
        self.assertTrue(any("reread_tempo" in b for b in bad), bad)
        self.assertEqual(reg.take_problems(raw), [])


@unittest.skipUnless(FF, "needs ffmpeg")
class ACloseWithinItsCapsAlwaysHasRoom(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        take._VOICED.clear()

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def _plan(self, end=14.0, dur=40.0, tail=None):
        edit = {"cut": {"start": 0.0, "end": end}}
        take.make_room(edit, WORDS, dur, take.draft_lines(
            {"open": OPEN, "close": CLOSE}, CFG, self.td), tail=tail)
        return edit, take.plan(edit["take"], edit["cut"]["end"], 0.0, CFG)

    def _engine(self, close_s: float):
        def fn(text, out, voice):
            _tone(out, close_s if "flowers" in text else _n(text) / 3.0)
            return True
        return {"speechify": fn}

    def test_the_cut_is_carried_for_the_most_the_close_may_run(self):
        edit, plan = self._plan()
        most = take.GAP_S + CFG["close_max_s"] + take.END_PAD_S
        self.assertAlmostEqual(edit["cut"]["end"], 12.8 + most, delta=0.02)
        self.assertAlmostEqual(edit["take"]["close_added"],
                               12.8 + most - 14.0, delta=0.02)

    def test_a_close_voiced_right_up_to_its_cap_is_kept(self):
        """"the close runs 5.6s voiced, the cut had room for 4.3s"."""
        for secs in (5.59, CFG["close_max_s"] - 0.05):
            take._VOICED.clear()
            _edit, plan = self._plan()
            p, why = take.voice(plan, cfg=dict(CFG, max_tempo=1.0),
                                engines=self._engine(secs))
            self.assertEqual(why, "")
            self.assertEqual([ln["name"] for ln in p["lines"]],
                             ["open", "close"], secs)
            self.assertNotIn("close_skipped",
                             {k: v for k, v in p.items() if v})

    def test_the_cut_ends_on_the_measured_line(self):
        _edit, plan = self._plan()
        p, _ = take.voice(plan, cfg=CFG, engines=self._engine(4.2))
        close = p["lines"][1]
        # it starts when the payoff has finished, not seconds later
        self.assertAlmostEqual(close["at"], 12.8 + take.GAP_S, delta=0.05)
        self.assertAlmostEqual(close["at"] + close["secs"] + take.END_PAD_S,
                               p["dur"], delta=0.03)
        back = take.handed_back(plan, p)
        self.assertAlmostEqual(back, CFG["close_max_s"] - close["secs"],
                               delta=0.1)
        self.assertEqual(close["duck"][1], p["dur"])

    def test_a_cut_that_ran_on_by_itself_keeps_its_end(self):
        _edit, plan = self._plan(end=30.0)
        p, _ = take.voice(plan, cfg=CFG, engines=self._engine(4.2))
        close = p["lines"][1]
        self.assertEqual(take.handed_back(plan, p), 0.0)
        self.assertAlmostEqual(close["at"] + close["secs"] + take.END_PAD_S,
                               30.0, delta=0.03)

    def test_no_close_after_all_gives_the_footage_back(self):
        _edit, plan = self._plan()

        def fn(text, out, voice):
            if "flowers" in text:
                _tone(out, 0.9 * _n(text))           # hopeless: left out
            else:
                _tone(out, _n(text) / 3.0)
            return True
        p, why = take.voice(plan, cfg=CFG, engines={"speechify": fn})
        self.assertEqual([ln["name"] for ln in p["lines"]], ["open"])
        self.assertAlmostEqual(take.handed_back(plan, p),
                               plan["close_added"], delta=0.02)
        # and when no voice came at all
        take._VOICED.clear()
        none, _ = take.voice(plan, cfg=CFG,
                             engines={"speechify": lambda t, o, v: False})
        self.assertIsNone(none)
        self.assertAlmostEqual(take.handed_back(plan, None),
                               plan["close_added"], delta=0.02)
        # never into the payoff
        self.assertGreaterEqual(plan["dur"] - take.handed_back(plan, None),
                                12.8 + take.HOLD_S - 0.01)

    def test_footage_that_runs_out_sends_a_long_line_to_checked_footage(self):
        # 6.0s of source after the payoff: room for the line as expected,
        # not for the most it may run
        edit, plan = self._plan(end=14.0, dur=18.8, tail=WHO)
        self.assertEqual(edit["cut"]["end"], 18.8)
        self.assertEqual(edit["take"]["close_else"]["who"], "Tony Gonzalez")
        p, _ = take.voice(plan, cfg=dict(CFG, max_tempo=1.0),
                          engines=self._engine(5.8))
        self.assertEqual([ln["name"] for ln in p["lines"]], ["open"])
        self.assertEqual(p["tail"]["who"], "Tony Gonzalez")
        self.assertAlmostEqual(p["tail"]["secs"], 5.8, delta=0.05)
        self.assertTrue(Path(p["tail"]["wav"]).exists())
        self.assertFalse(p.get("close_skipped"))
        # a line that fits stays on the cut
        take._VOICED.clear()
        _e, plan = self._plan(end=14.0, dur=18.8, tail=WHO)
        p, _ = take.voice(plan, cfg=CFG, engines=self._engine(4.2))
        self.assertEqual([ln["name"] for ln in p["lines"]],
                         ["open", "close"])
        self.assertIsNone(p["tail"])

    def test_the_editor_ends_the_render_where_the_voice_did(self):
        from third_capture import clip_edit
        ed = inspect.getsource(clip_edit.edit)
        voiced = ed.index("take_mod.voice(")
        back = ed.index("take_mod.handed_back(")
        self.assertLess(voiced, back)
        self.assertLess(back, ed.index("afade=t=out:st="))
        self.assertIn("dur -= _back", ed)


class TheEndingPassLeavesTheClosesRoomAlone(unittest.TestCase):
    """"the cut ends 3.0s after the payoff; the take needs 5.4s"."""

    def setUp(self):
        import sports_samples as ss
        self.ss = ss
        self.words = [{"w": f"word{i}" + ("." if i % 6 == 5 else ""),
                       "s": 1.0 + i * 0.5, "e": 1.4 + i * 0.5}
                      for i in range(24)]            # talk, ends at 12.9s

    def test_a_cut_carried_for_a_close_is_not_trimmed_back(self):
        ss = self.ss
        edit = {"cut": {"start": 0.0, "end": 13.4}}
        ss.land_ending(edit, self.words, 40.0, min_s=5.0)
        landed = edit["cut"]["end"]
        take.make_room(edit, self.words, 40.0, take.draft_lines(
            {"open": OPEN, "close": CLOSE}, CFG, Path(".")))
        carried = edit["cut"]["end"]
        self.assertGreater(carried, landed + ss.TAIL_MAX_S)
        ss.land_ending(edit, self.words, 40.0, min_s=5.0)
        self.assertEqual(edit["cut"]["end"], carried)
        p = take.plan(edit["take"], carried, 0.0, CFG)
        self.assertEqual([ln["name"] for ln in p["lines"]],
                         ["open", "close"])
        self.assertGreaterEqual(p["lines"][1]["room"], CFG["close_max_s"]
                                - 0.05)

    def test_a_close_over_joined_footage_does_not_stop_the_pass(self):
        ss = self.ss
        edit = {"cut": {"start": 0.0, "end": 20.0},
                "take": {"close": {"text": CLOSE, "secs": 5.0},
                         "close_on": dict(WHO)}}
        ss.land_ending(edit, self.words, 40.0, min_s=5.0)
        self.assertLess(edit["cut"]["end"], 20.0)

    def test_the_ending_is_landed_before_room_is_made(self):
        add = inspect.getsource(self.ss.add_take)
        self.assertLess(add.index("hold_length("), add.index("land_ending("))
        self.assertLess(add.index("land_ending("), add.index("make_room("))


def _clip(out: Path, secs: float, size: str = "1080x1920", hz: int = 440,
          src: str = "testsrc2"):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
         f"{src}=s={size}:r=30:d={secs}", "-f", "lavfi", "-i",
         f"sine=f={hz}:d={secs}", "-c:v", "libx264", "-preset", "ultrafast",
         "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)], check=True)


@unittest.skipUnless(FF, "needs ffmpeg")
class TheFootageIsAsLongAsTheVoicedLine(unittest.TestCase):
    """"the footage of 'Tristan da Silva' runs 5.5s, the take needs
    6.2s": a 5.45s line, dropped for 0.7s of margin."""

    def setUp(self):
        from funnel import find_footage
        from third_capture import cut_in
        self.ff, self.ci = find_footage, cut_in
        self.old = (find_footage.any_play, cut_in.verify)
        self.td = Path(tempfile.mkdtemp())
        self.clip = self.td / "clip.mp4"
        _clip(self.clip, 6.0)
        _tone(self.td / "c.wav", 5.45)
        self.p = {"lines": [], "colour": "#FF7A1A", "duck_db": -14,
                  "tail": {"name": "close", "text": take._tidy(CLOSE),
                           "wav": str(self.td / "c.wav"), "secs": 5.45,
                           **WHO}}
        self.need = take.GAP_S + 5.45 + take.END_PAD_S
        self.asked, self.checked = [], []
        cut_in.verify = lambda hit, it, work, title="", loose="": (
            self.checked.append((hit["url"], hit["secs"])) or True)

    def tearDown(self):
        self.ff.any_play, self.ci.verify = self.old
        shutil.rmtree(self.td, ignore_errors=True)

    def _reels(self, *secs):
        reels = []
        for i, s in enumerate(secs):
            r = self.td / f"reel{i}.mp4"
            _clip(r, s, size="640x360", hz=300, src="testsrc")
            reels.append({"path": str(r), "url": f"https://x/reel{i}",
                          "from_s": 40.0 + 100 * i})

        def any_play(who, **kw):
            self.asked.append(kw)
            return reels[len(self.asked) - 1] \
                if len(self.asked) <= len(reels) else None
        self.ff.any_play = any_play

    def _tail(self):
        line, why = take.tail(self.clip, self.p, self.td / "w", w=1080,
                              h=1920, title=TITLE)
        if line is None and "would not join" in why:
            self.skipTest(f"this ffmpeg cannot join here: {why}")
        return line, why

    def test_the_finder_is_asked_for_the_voiced_line_plus_margin(self):
        self._reels(9.0)
        line, why = self._tail()
        self.assertEqual(why, "")
        self.assertAlmostEqual(self.asked[0]["secs"], self.need, delta=0.01)
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(line["pieces"], 1)

    def test_a_moment_a_little_short_still_carries_the_line(self):
        self._reels(5.7)                    # the run's 5.5s for a 5.45s line
        line, why = self._tail()
        self.assertEqual(why, "")
        self.assertAlmostEqual(take._media_secs(self.clip), 6.0 + 5.7,
                               delta=0.25)
        # the whole line is inside the footage
        self.assertGreaterEqual(line["at"], 6.0 + take.TAIL_LEAD_S - 0.01)
        self.assertLessEqual(line["at"] + line["secs"],
                             line["duck"][1] + 0.01)

    def test_a_second_checked_moment_makes_up_the_length(self):
        self._reels(3.0, 9.0)
        line, why = self._tail()
        self.assertEqual(why, "")
        self.assertEqual(line["pieces"], 2)
        self.assertAlmostEqual(take._media_secs(self.clip), 6.0 + self.need,
                               delta=0.25)
        # the second ask is for what is missing, and never the first again
        self.assertAlmostEqual(self.asked[1]["secs"], self.need - 3.0,
                               delta=0.02)
        self.assertIn({"url": "https://x/reel0", "from_s": 40.0},
                      self.asked[1]["avoid"])
        # each piece was checked on the seconds of it that play
        self.assertEqual([u for u, _s in self.checked],
                         ["https://x/reel0", "https://x/reel1"])
        self.assertAlmostEqual(sum(s for _u, s in self.checked), self.need,
                               delta=0.05)
        # and nothing is held: the picture moves to the end
        log = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", "6.0", "-i", str(self.clip),
             "-an", "-vf", "freezedetect=n=0.001:d=0.5", "-f", "null", "-"],
            capture_output=True, text=True).stderr
        self.assertNotIn("freeze_start", log)

    def test_too_little_footage_is_still_no_close(self):
        self._reels(3.0)
        before = self.clip.read_bytes()
        line, why = self._tail()
        self.assertIsNone(line)
        self.assertIn("the take needs", why)
        self.assertEqual(self.clip.read_bytes(), before)

    def test_nothing_is_slowed_held_or_looped(self):
        for fn in (take.tail, take.tighten):
            src = inspect.getsource(fn)
            for bad in ("tpad", "setpts=2", "loop=", "minterpolate",
                        "-loop", "atempo"):
                self.assertNotIn(bad, src)


class TheDocsSayWhatTheCodeDoes(unittest.TestCase):
    def test_claude_md_names_the_new_rules(self):
        text = " ".join((ROOT / "CLAUDE.md").read_text().split())
        for phrase in ("take.tighten", "voice_tries", "take.handed_back",
                       "test_the_take_is_read_quick_and_the_close_always_"
                       "has_room.py"):
            self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
