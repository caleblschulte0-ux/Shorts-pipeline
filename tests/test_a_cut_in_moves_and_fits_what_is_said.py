"""A cut-in MOVES, is of the thing as it is NOW, and a stand-in fits the
words it plays over (sample run 49720318681, 2026-12-16: the gate held two
renders as "a frozen stretch" under a still picture and under found
footage that was one product shot held; the judge blocked "an archival
stock photo of tenements that pretends to be his neighborhood" and "a
random game cutaway at 12s"; eleven take drafts died one word over the
cap)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "scripts"))

from third_capture import cut_in, take  # noqa: E402

FF = shutil.which("ffmpeg") and shutil.which("ffprobe")


def _picture(d: Path) -> Path:
    out = d / "p.png"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         "testsrc2=s=700x900:d=1", "-frames:v", "1", str(out)], check=True)
    return out


@unittest.skipUnless(FF, "needs ffmpeg")
class AStillMoves(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.pic = _picture(self.d)

    def _clip(self, vf: str) -> Path:
        out = self.d / "o.mp4"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30",
             "-t", f"{cut_in.STILL_S}", "-i", str(self.pic), "-vf", vf,
             "-c:v", "libx264", "-an", str(out)], check=True)
        return out

    def test_the_old_still_measures_as_frozen(self):
        held = cut_in.frozen_s(self._clip("format=yuv420p"), cut_in.STILL_S)
        self.assertGreater(held, cut_in.FROZEN_MAX_S)

    def test_the_push_in_never_holds_a_frame_and_keeps_its_shape(self):
        w, h = cut_in._size(self.pic)
        self.assertEqual((w, h), (700, 900))
        out = self._clip(cut_in.push_in(cut_in.STILL_S, w, h))
        self.assertLessEqual(cut_in.frozen_s(out, cut_in.STILL_S), 0.2)
        self.assertEqual(cut_in._size(out), (700, 900))

    def test_the_gate_reads_it_as_moving_too(self):
        import showrunner_review as sr
        w, h = cut_in._size(self.pic)
        out = self._clip(cut_in.push_in(cut_in.STILL_S, w, h))
        ev = sr._temporal_evidence(out, self.d)
        self.assertTrue(ev["measured"])
        self.assertLess(ev["max_frozen_run"], 12)

    def test_still_asks_for_the_thing_as_it_is_today(self):
        seen = {}

        def find(who, look, **kw):
            seen["look"] = look
            return {"path": str(self.pic), "url": "u"}
        with mock.patch("funnel.find_image.find", find):
            hit = cut_in.still({"who": "Chicago neighborhood", "at": 8.2,
                                "secs": 3.0}, self.d)
        self.assertIn(cut_in.TODAY, seen["look"])
        self.assertIn("archival", cut_in.TODAY)
        self.assertTrue(hit and hit["still"])
        self.assertLessEqual(cut_in.frozen_s(hit["path"], hit["secs"]), 0.2)

    def test_found_footage_that_holds_one_frame_is_not_cut_in(self):
        frozen = self._clip("format=yuv420p")
        it = {"who": "Off-White Air Jordan 4 Sail", "look": "the sneakers",
              "at": 8.46, "secs": cut_in.STILL_S}
        judged = []
        with mock.patch("shared.shot_relevance.judge_panels",
                        lambda panels, **kw: judged.append(1) or {
                            i: {"depicts": True} for i, _p, _l in panels}):
            ok = cut_in.verify({"path": str(frozen), "secs": cut_in.STILL_S},
                               it, self.d)
        self.assertFalse(ok)
        self.assertEqual(judged, [], "refused before any brain is paid for")


class AStandInFitsWhatIsSaid(unittest.TestCase):
    IT = {"who": "Off-White Air Jordan 4 Sail", "look": "the sneakers",
          "about": "Bryce Young", "game": False,
          "said": "these are my favorite pair I have been waiting to wear"}

    def test_a_stand_in_for_a_thing_is_held_to_the_words(self):
        look = cut_in.must_show(self.IT, loose="Bryce Young")
        self.assertIn("favorite pair", look)
        self.assertIn("must fit those words", look)

    def test_loose_b_roll_of_a_play_is_asked_as_before(self):
        from funnel import find_footage
        it = {**self.IT, "game": True}
        self.assertEqual(cut_in.must_show(it, loose="Bryce Young"),
                         find_footage.play_look("Bryce Young", "", ""))


class TheWriterIsAskedForFewerWordsThanTheCap(unittest.TestCase):
    CFG = {"open_words": 14, "close_words": 14, "close_min_words": 6}

    def test_asked_under_the_cap(self):
        self.assertEqual(take.asked(self.CFG), {"open": 12, "close": 12})

    def test_the_cap_a_line_is_held_to_did_not_move(self):
        from shared import channel_registry
        cfg = channel_registry.channel("trending")["formats"][
            "sports_moment"]["take"]
        self.assertEqual(int(cfg["close_words"]), 14)
        self.assertGreater(take.asked(cfg)["close"],
                           int(cfg["close_min_words"]))


if __name__ == "__main__":
    unittest.main()
