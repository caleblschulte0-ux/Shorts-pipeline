"""Operator, 2026-12-03, of a Shaq Short that opened on "okay, I'm going
to go Wilt": "we can take that couple-second clip of him saying that and
then put that in front of our video. Just because their video didn't
continuously say that doesn't mean ours can't." And: "make sure that
we're not replaying clips like more than once"."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from shared import setup_splice as ss  # noqa: E402


def _words(lines):
    """[(start, "text")] -> words, half a second a word."""
    out = []
    for t, text in lines:
        for i, w in enumerate(text.split()):
            out.append({"w": w, "s": t + 0.5 * i, "e": t + 0.5 * i + 0.4})
    return out


SHAQ = [(1.0, "So these are my five centers better than me."),
        (10.0, "Okay I'm going to go Wilt."),
        (14.0, "Then Kareem then Hakeem."),
        (18.0, "Bill Russell then Ewing."),
        (24.0, "But I was the most dominant ever.")]


def _sentences(words):
    import sports_samples
    return sports_samples.sentences(words)


class TheBrainNamesTheSetup(unittest.TestCase):
    def test_a_setup_outside_the_cut_is_put_first(self):
        w = _words(SHAQ)
        p = ss.plan("Shaq names five centers", w, 9.8, 21.0,
                    lambda u, s: {"setup": [0, 0], "closer": [4, 4],
                                  "why": "opens mid-list"}, _sentences)
        self.assertAlmostEqual(p["setup"][0], 1.0)
        self.assertAlmostEqual(p["closer"][0], 24.0)
        spans = ss.pieces(p, 9.8, 21.0, 30.0)
        self.assertEqual(len(spans), 3)
        self.assertLess(spans[0][1], spans[1][0])

    def test_a_line_inside_the_cut_is_never_spliced_again(self):
        w = _words(SHAQ)
        p = ss.plan("t", w, 9.8, 21.0,
                    lambda u, s: {"setup": [1, 1], "closer": [2, 2]},
                    _sentences)
        self.assertNotIn("setup", p)
        self.assertNotIn("closer", p)

    def test_overlapping_pieces_never_play_twice(self):
        w = _words(SHAQ)
        p = ss.plan("t", w, 9.8, 21.0,
                    lambda u, s: {"setup": [4, 4], "closer": [4, 4]},
                    _sentences)
        self.assertIn("setup", p)
        self.assertNotIn("closer", p)

    def test_a_long_speech_is_not_a_setup(self):
        w = _words([(0.0, " ".join(["word"] * 30) + ".")] + SHAQ[1:])
        p = ss.plan("t", w, 9.8, 21.0,
                    lambda u, s: {"setup": [0, 0]}, _sentences)
        self.assertNotIn("setup", p)

    def test_no_brain_leaves_the_clip_alone(self):
        w = _words(SHAQ)
        edit = {"cut": {"start": 9.8, "end": 21.0}}
        raw, words, dur, out = ss.splice("t", Path("/nope.mp4"), w, 30.0,
                                         dict(edit), Path("/tmp"),
                                         lambda u, s: None, _sentences)
        self.assertEqual(str(raw), "/nope.mp4")
        self.assertEqual(out["cut"], edit["cut"])


class TheClockMoves(unittest.TestCase):
    SPANS = [(0.85, 5.6), (9.8, 21.0), (23.85, 27.0)]

    def test_remap_and_back(self):
        t = ss.remap(14.0, self.SPANS)
        self.assertAlmostEqual(t, 4.75 + 4.2, places=2)
        self.assertAlmostEqual(ss.unmap(t, self.SPANS), 14.0, places=2)
        self.assertIsNone(ss.remap(7.0, self.SPANS))

    def test_the_edit_follows_its_words(self):
        edit = {"cut": {"start": 9.8, "end": 21.0},
                "broll": [{"who": "Wilt", "at": 10.5},
                          {"who": "Gone", "at": 7.0}],
                "moves": [{"move": "zoom", "at": 18.0}], "mood_at": 0,
                "card_at": 21.0}
        new = sum(e - s for s, e in self.SPANS)
        out = ss.shift_edit(edit, self.SPANS, new)
        self.assertEqual([r["who"] for r in out["broll"]], ["Wilt"])
        self.assertAlmostEqual(out["broll"][0]["at"], 4.75 + 0.7, places=2)
        self.assertEqual(out["cut"], {"start": 0.0, "end": round(new, 2)})

    def test_words_land_in_play_order(self):
        w = ss.shift_words(_words(SHAQ), self.SPANS)
        self.assertEqual(w[0]["w"], "So")
        self.assertLess(w[0]["s"], 1.0)
        firsts = [x["w"] for x in w if x["w"] in ("So", "Okay", "But")]
        self.assertEqual(firsts, ["So", "Okay", "But"])
        self.assertEqual(sorted(x["s"] for x in w), [x["s"] for x in w])


class ItRenders(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")
    def test_the_spliced_source_is_as_long_as_its_pieces(self):
        work = Path(tempfile.mkdtemp())
        raw = work / "src.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc=s=320x240:d=30", "-f", "lavfi", "-i",
                        "sine=d=30", "-shortest", "-c:v", "libx264",
                        "-c:a", "aac", str(raw)], check=True)
        edit = {"cut": {"start": 9.8, "end": 21.0}}
        out, words, dur, e = ss.splice(
            "t", raw, _words(SHAQ), 30.0, edit, work,
            lambda u, s: {"setup": [0, 0], "why": "x"}, _sentences)
        self.assertNotEqual(out, raw)
        import sports_samples
        self.assertAlmostEqual(sports_samples._dur(out), dur, delta=0.25)
        self.assertEqual(e["cut"]["start"], 0.0)
        self.assertIn("spans", e["spliced"])


class TheRunUsesIt(unittest.TestCase):
    def test_make_splices_before_the_cut_ins(self):
        src = (ROOT / "scripts" / "sports_samples.py").read_text()
        body = src[src.index("def make("):]
        self.assertLess(body.index("setup_splice.splice("),
                        body.index("broll(c, words"))


class AShortStaysUnderAMinute(unittest.TestCase):
    def test_a_setup_that_would_run_past_a_minute_is_skipped(self):
        words = _words(SHAQ)
        called = []
        ask = lambda u, s: {"setup": [0, 0], "closer": None, "why": "x"}
        orig = ss.render
        ss.render = lambda *a, **k: called.append(1) or None
        try:
            out = ss.splice("t", Path("raw.mp4"), words, 120.0,
                            {"cut": {"start": 9.5, "end": 9.5 + ss.TOTAL_MAX_S}},
                            Path(tempfile.mkdtemp()), ask, _sentences)
        finally:
            ss.render = orig
        self.assertEqual(called, [])
        self.assertEqual(out[0], Path("raw.mp4"))


if __name__ == "__main__":
    unittest.main()


class ASampleCanBeCutFromItsAddress(unittest.TestCase):
    def test_a_url_is_the_one_source(self):
        import sports_samples
        got = sports_samples.found("https://streamable.com/5a6ijy",
                                   "Shaq names five centers", 3)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["media"], "https://streamable.com/5a6ijy")
