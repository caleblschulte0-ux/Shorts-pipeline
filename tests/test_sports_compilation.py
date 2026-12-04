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
        keep = [{"i": 0, "score": 5, "label": "meh"},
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

    def test_a_wordless_post_is_a_short_gag(self):
        import sports_compilation as sc
        self.assertEqual(self._run(53.0, [], None), (0.0, sc.SILENT_MAX_S))

    def test_a_long_window_keeps_its_payoff_end(self):
        import sports_compilation as sc
        words = [{"w": f"w{i}.", "s": i} for i in range(40)]
        a, b = self._run(90.0, words, {"start": 10, "end": 70})
        self.assertEqual(b, 70.0)
        self.assertEqual(b - a, sc.MAX_CLIP_S)


class BetterCut(unittest.TestCase):
    """Operator, 2026-12-03, of the first compilation: "a lot of things we
    could have done better". It opened on 45s of a far-off kids' hockey
    scrum, held talking heads uncaptioned, played reposts as a sliver
    inside black bars, had no hook and simply stopped."""

    def test_no_moment_runs_long(self):
        import sports_compilation as sc
        self.assertLessEqual(sc.MAX_CLIP_S, 25)

    def test_filler_is_dropped_and_labels_do_not_pad_the_year(self):
        import sports_compilation as sc
        pool = [{"sub": "nfl", "upvotes": 9 - i, "post_title": f"t{i}",
                 "permalink": f"p{i}"} for i in range(3)]
        keep = [{"i": 0, "score": 8, "label": "Girlfriend cheers up fan in 2026"},
                {"i": 1, "score": 2, "label": "Duck in a jersey"},
                {"i": 2, "score": 6, "label": "Mayor blames star for prices"}]
        with mock.patch("sports_samples._brain", return_value={"keep": keep}):
            got = sc.pick(pool, sc.THEMES["funniest"], 5)
        self.assertEqual([c["label"] for c in got],
                         ["Girlfriend cheers up fan"])

    def test_the_cold_open_is_the_top_three_before_their_payoff(self):
        import sports_compilation as sc
        got = [{"label": f"c{i}", "start": 0.0, "end": 20.0} for i in range(6)]
        t = sc.teasers(got)
        self.assertEqual([c["label"] for c in t], ["c3", "c4", "c5"])
        for c in t:
            self.assertLess(c["end"], 20.0)
            self.assertAlmostEqual(c["end"] - c["start"], sc.TEASE_S)

    def test_short_chapters_share_a_line(self):
        import sports_compilation as sc
        marks = [(0, "Coming up"), (11, "#3 a"), (30, "#2 b"),
                 (36, "#1 c")]
        lines = sc.chapter_lines(marks, 60)
        self.assertEqual(lines, ["0:00 Coming up", "0:11 #3 a",
                                 "0:30 #2 b / #1 c"])

    def test_captions_group_what_is_said(self):
        import tempfile
        import sports_compilation as sc
        words = [{"w": w, "s": 10 + i * 0.3, "e": 10.25 + i * 0.3}
                 for i, w in enumerate("he said what. no way man".split())]
        with tempfile.TemporaryDirectory() as td:
            ass = sc.captions_ass(words, 9.0, 20.0, Path(td) / "c.ass")
            text = ass.read_text()
        self.assertIn("HE SAID WHAT.", text)
        self.assertIn("NO WAY MAN", text)
        self.assertIn("0:00:01.00", text)   # shifted to the cut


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

    def test_black_bars_are_cut_and_captions_burn(self):
        import tempfile
        import sports_compilation as sc
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            src = d / "bars.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                            "-i", "testsrc=s=640x360:r=30:d=6",
                            "-vf", "pad=640:1136:0:388:black",
                            "-c:v", "libx264", str(src)], check=True)
            crop = sc.bars(src)
            self.assertRegex(crop, r"^crop=\d+:36\d:\d+:38\d,$")
            words = [{"w": "hello", "s": 1.0, "e": 1.4},
                     {"w": "there", "s": 1.5, "e": 1.9},
                     {"w": "friend", "s": 2.0, "e": 2.5}]
            seg = sc.segment(src, 2, "A thing", d / "s.mp4", d, words=words)
            self.assertIsNotNone(seg, sc.LAST_ERROR)
            t = sc.segment(src, 901, "", d / "t.mp4", d, start=1, end=4.6,
                           tease=True)
            self.assertIsNotNone(t, sc.LAST_ERROR)   # ffmpeg's words, not a None
            self.assertTrue(sc.end_card(src, 3.0, d / "e.mp4", d), sc.LAST_ERROR)


if __name__ == "__main__":
    unittest.main()


class OnePlayOnce(unittest.TestCase):
    """2026-12-03's Wildest cut showed Jo Adell's robberies at #10 and #8,
    LeBron's steal-and-three at #22 and #5, and the Knicks' comeback at #1
    with its own winning tip at #15."""

    DAY = 86400

    def _c(self, title, t, score=5, link=""):
        return {"post_title": title, "created": t, "score": score,
                "upvotes": 100, "permalink": link or f"/r/x/comments/{title}"}

    def test_the_same_play_is_shown_once(self):
        import sports_compilation as sc
        picks = [
            self._c("[Highlight] Jo Adell robs THREE home runs in a 1-0 win",
                    1000, 6),
            self._c("[Highlight] Jo Adell robs his third home run of the "
                    "night??", 1200, 8),
            self._c("[NBA] Slow-motion sequence of LeBron James stealing "
                    "the ball", 5 * self.DAY, 4),
            self._c("[Highlight] LeBron gets the steal and hits a 3 to tie "
                    "the game", 5 * self.DAY - 3000, 9),
            self._c("[Highlight] OG Anunoby tips the ball in to give the "
                    "Knicks the lead", 9 * self.DAY, 6),
            self._c("[Highlight] Knicks complete 29-point comeback",
                    9 * self.DAY + 60, 10),
        ]
        kept = [c["post_title"] for c in sc.one_per_event(picks)]
        self.assertEqual(len(kept), 3, kept)
        self.assertIn("[Highlight] Jo Adell robs his third home run of the "
                      "night??", kept)
        self.assertIn("[Highlight] Knicks complete 29-point comeback", kept)
        self.assertTrue(any("LeBron gets" in k for k in kept))

    def test_two_plays_by_one_star_on_different_days_both_stay(self):
        import sports_compilation as sc
        picks = [self._c("[Highlight] Wemby ties the game from WAY deep", 0),
                 self._c("[Highlight] Wemby with a half-court buzzer beater",
                         9 * self.DAY)]
        self.assertEqual(len(sc.one_per_event(picks)), 2)

    def test_without_a_date_the_post_ids_say_how_close(self):
        import sports_compilation as sc
        a = self._c("Jo Adell robs his third", 0,
                    link="https://www.reddit.com/r/baseball/comments/1sctpq2/a")
        b = self._c("Jo Adell robs THREE", 0,
                    link="https://www.reddit.com/r/baseball/comments/1sctzya/b")
        c = self._c("Jo Adell robs again", 0,
                    link="https://www.reddit.com/r/baseball/comments/1u2ntpu/c")
        self.assertTrue(sc.same_event(a, b))
        self.assertFalse(sc.same_event(a, c))

    def test_the_workflow_does_not_cap_the_length(self):
        wf = (ROOT / ".github/workflows/sports-compilation.yml").read_text()
        self.assertNotIn("${N:-", wf)
        self.assertNotRegex(wf, r"n:\n(?:.*\n){2}\s*default: '\d+'")
