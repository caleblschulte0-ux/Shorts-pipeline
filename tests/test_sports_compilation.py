"""Long-form sports compilations (operator, 2026-12-02: "funniest sports
moments of 2026 ... biggest hits ... wildest moments")."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "scripts"))

from funnel import hot_clips  # noqa: E402


def _post(i, score, url="https://v.redd.it/abc%d" % 0):
    return {"title": f"Post {i}", "score": score, "ups": score,
            "url": url.replace("abc0", f"abc{i}"), "permalink": f"/r/nfl/{i}",
            "created_utc": 1767300000 + i, "num_comments": 3,
            "is_video": True, "domain": "v.redd.it"}


class YearTop(unittest.TestCase):
    def setUp(self):
        hot_clips._DEAD.clear()

    def test_pullpush_months_are_ranked_by_score(self):
        pages = iter([[_post(1, 50), _post(2, 900)], [_post(3, 400)]])

        def fetch(url, hdr):
            try:
                return json.dumps({"data": next(pages)}).encode()
            except StopIteration:
                return json.dumps({"data": []}).encode()
        with mock.patch.object(hot_clips, "_fetch", fetch), \
                mock.patch("time.sleep"):
            got = hot_clips.year_top("nfl", 1767225600, 1767225600 + 61 * 86400)
        self.assertEqual([c["upvotes"] for c in got][:3], [900, 400, 50])
        self.assertTrue(all(c["sub"] == "nfl" for c in got))

    def test_falls_to_arctic_when_pullpush_refuses(self):
        def fetch(url, hdr):
            if "pullpush" in url:
                raise OSError("refused")
            return json.dumps({"data": [_post(7, 77)]}).encode()
        with mock.patch.object(hot_clips, "_fetch", fetch), \
                mock.patch("time.sleep"):
            got = hot_clips.year_top("nfl", 1767225600, 1767225600 + 86400)
        self.assertTrue(got)
        self.assertEqual(got[0]["upvotes"], 77)


class Pick(unittest.TestCase):
    def test_the_brain_programs_it_and_labels_come_from_it(self):
        import sports_compilation as sc
        pool = [{"sub": "nfl", "upvotes": 10 * i, "post_title": f"t{i}",
                 "permalink": f"p{i}"} for i in range(5)]
        with mock.patch("sports_samples._brain",
                        return_value={"keep": [{"i": 0, "label": "A"},
                                               {"i": 0, "label": "dup"},
                                               {"i": 99, "label": "bad"},
                                               {"i": 2, "label": ""}]}):
            got = sc.pick(pool, sc.THEMES["funniest"], 5)
        # sorted by upvotes, so index 0 is the 40-vote post
        self.assertEqual([c["label"] for c in got], ["A"])

    def test_the_countdown_is_the_brains_score_not_its_list_order(self):
        import sports_compilation as sc
        pool = [{"sub": "nfl", "upvotes": 100 - i, "post_title": f"t{i}",
                 "permalink": f"p{i}"} for i in range(4)]
        keep = [{"i": 0, "score": 3, "label": "meh"},
                {"i": 1, "score": 9, "label": "best"},
                {"i": 2, "score": 6, "label": "mid"}]
        with mock.patch("sports_samples._brain", return_value={"keep": keep}):
            got = sc.pick(pool, sc.THEMES["funniest"], 5)
        self.assertEqual([c["label"] for c in got], ["meh", "mid", "best"])

    def test_politics_is_refused_whatever_the_brain_says(self):
        import sports_compilation as sc
        pool = [{"sub": "soccer", "upvotes": 9, "permalink": "a",
                 "post_title": "Australian fans chant about Trump"},
                {"sub": "nfl", "upvotes": 8, "permalink": "b",
                 "post_title": "'Leave Greenland Alone!' heckler at anthem"},
                {"sub": "hockey", "upvotes": 7, "permalink": "c",
                 "post_title": "Fan falls on the ice chasing a puck"}]
        keep = [{"i": i, "score": 5, "label": f"L{i}"} for i in range(3)]
        with mock.patch("sports_samples._brain", return_value={"keep": keep}):
            got = sc.pick(pool, sc.THEMES["funniest"], 5)
        self.assertEqual([c["permalink"] for c in got], ["c"])

    def test_a_compilation_takes_no_soccer(self):
        """2026-12-02: the Premier League blocked the first compilation
        worldwide over one Chelsea v Man City clip."""
        import sports_compilation as sc
        pool = [{"sub": "soccer" if i < 3 else "nba", "upvotes": 50 - i,
                 "post_title": f"t{i}", "permalink": f"p{i}"}
                for i in range(6)]
        keep = [{"i": i, "score": 9, "label": f"L{i}"} for i in range(6)]
        with mock.patch("sports_samples._brain", return_value={"keep": keep}):
            got = sc.pick(pool, sc.THEMES["funniest"], 6)
        self.assertEqual({c["sub"] for c in got}, {"nba"})

    def test_a_recut_keeps_the_order_and_drops_soccer(self):
        import sports_compilation as sc
        meta = {"clips": [
            {"rank": 1, "sub": "nba", "permalink": "a", "label": "best",
             "post_title": "x", "upvotes": 5},
            {"rank": 3, "sub": "nfl", "permalink": "c", "label": "worst",
             "post_title": "y", "upvotes": 5},
            {"rank": 2, "sub": "soccer", "permalink": "b", "label": "mid",
             "post_title": "z", "upvotes": 5}]}
        pool = [{"permalink": p, "url": f"u{p}", "media": f"m{p}"}
                for p in "abc"]
        got = sc.recut_picks(meta, pool)
        self.assertEqual([c["label"] for c in got], ["worst", "best"])
        self.assertEqual(got[0]["media"], "mc")

    def test_no_brain_programs_nothing(self):
        import sports_compilation as sc
        with mock.patch("sports_samples._brain", return_value=None):
            self.assertEqual(sc.pick([{"sub": "nfl", "upvotes": 1,
                                       "post_title": "x", "permalink": "p"}],
                                     sc.THEMES["funniest"], 5), [])

    def test_every_theme_has_its_words(self):
        import sports_compilation as sc
        for name, t in sc.THEMES.items():
            self.assertIn("{year}", t["title"], name)
            self.assertTrue(t["fit"], name)


class Moment(unittest.TestCase):
    def _run(self, dur, words, brain):
        import sports_compilation as sc
        with mock.patch.object(sc, "_dur", return_value=dur), \
                mock.patch("third_capture.clip_edit.transcribe_words",
                           return_value=words), \
                mock.patch("sports_samples._brain", return_value=brain):
            return sc.moment({"post_title": "t"}, Path("x.mp4"),
                             sc.THEMES["funniest"])

    def test_a_short_post_plays_whole(self):
        self.assertEqual(self._run(20.0, [], None), (0.0, 20.0))

    def test_a_long_post_is_cut_to_the_brains_window(self):
        words = [{"w": f"w{i}.", "s": i} for i in range(40)]
        self.assertEqual(self._run(90.0, words, {"start": 31, "end": 52}),
                         (31.0, 52.0))

    def test_a_window_out_of_bounds_falls_back(self):
        import sports_compilation as sc
        words = [{"w": f"w{i}.", "s": i} for i in range(40)]
        self.assertEqual(self._run(90.0, words, {"start": 10, "end": 12}),
                         (0.0, sc.MAX_CLIP_S))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class Render(unittest.TestCase):
    def test_a_vertical_clip_becomes_a_1080p_segment_with_sound(self):
        import tempfile
        import sports_compilation as sc
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            src = d / "v.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                            "-i", "testsrc=s=360x640:r=30:d=5",
                            "-c:v", "libx264", str(src)], check=True)
            seg = sc.segment(src, 3, "Fan does a thing", d / "s.mp4", d)
            self.assertIsNotNone(seg)
            out = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries",
                 "stream=codec_type,width,height", "-of", "json", str(seg)],
                text=True)
            streams = json.loads(out)["streams"]
            v = [s for s in streams if s["codec_type"] == "video"][0]
            self.assertEqual((v["width"], v["height"]), (1920, 1080))
            self.assertTrue(any(s["codec_type"] == "audio" for s in streams))


if __name__ == "__main__":
    unittest.main()
