"""A cut-in is THEM, it is short, and our line stays when there is room.

Ten days of Baller Bro holds, 2026-12-05..15, in the judge's words:
"about 7 seconds of unrelated soccer footage cut into a Max Kellerman
interview", "mid0 cuts to an unrelated college game that shows neither
Hart nor Brunson", "the cut-ins at mid0 and mid1 are generic Suns
highlights", "about 8s of blurry, letterboxed GTA gameplay", "Over half
the runtime is unrelated college football footage", "the inserted clip's
own caption is cut off at both frame edges", "Our on-screen line
disappears for the whole B-roll".

Why it passed: the filler b-roll (`sports_samples.fill`) carried
`find_footage.PLAY_LOOK`, and `cut_in.ready` handed that to
`find_footage.find` — searched as "<who> highlights" with no title rule,
its frames judged only as "a play in a real game". `any_play` judged the
same sentence. Nothing looked at the seconds actually cut, nothing capped
how long five cut-ins of up to ten seconds ran, and the line was turned
off on every cut-in whether or not anything was in its way.

Everything here is offline: the brain and the searches are mocked, the
footage is synthesised with ffmpeg lavfi.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from funnel import find_footage as ff  # noqa: E402
from third_capture import cut_in  # noqa: E402

W, H = 1080, 1920


def _lavfi(out: Path, src: str, secs: float = 3.0, vf: str = "") -> Path:
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", f"{secs}",
           "-i", src]
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt",
            "yuv420p", str(out)]
    subprocess.run(cmd, check=True, timeout=180)
    return out


class Footage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.wide = _lavfi(cls.tmp / "wide.mp4", "testsrc2=s=1280x720:r=10")
        cls.hit = {"path": str(cls.wide), "url": "u", "from_s": 5.0,
                   "secs": 3.0}

    def yes(self, panels, title=""):
        self.asked = [line for _i, _p, line in panels]
        return {i: {"depicts": True, "why": "it is them"}
                for i, _p, _l in panels}

    def no(self, panels, title=""):
        self.asked = [line for _i, _p, line in panels]
        return {i: {"depicts": False, "why": "a soccer match, not him"}
                for i, _p, _l in panels}


FILLER = {"who": "Josh Hart", "look": ff.PLAY_LOOK, "at": 9.0, "secs": 3.5,
          "said": "really", "filler": True, "team": "New York Knicks",
          "sport": "basketball"}


class EveryCutInIsCheckedByName(Footage):
    def ready(self, item, judge, find=None, play=None):
        with mock.patch("funnel.find_footage.find",
                        return_value=find) as f, \
                mock.patch("funnel.find_footage.any_play",
                           return_value=play) as ap, \
                mock.patch("shared.shot_relevance.judge_panels",
                           side_effect=judge), \
                mock.patch("third_capture.shot_plan.fill_crop",
                           return_value=None), \
                mock.patch("third_capture.cut_in.still",
                           return_value=None):
            got = cut_in.ready([dict(item)], self.tmp)
        return got, f, ap

    def test_filler_never_goes_through_the_unnamed_search(self):
        # the old path: find(who, PLAY_LOOK) took any reel a search for
        # "<who> highlights" returned and asked only "is this a game"
        got, f, ap = self.ready(FILLER, self.yes, find=self.hit,
                                play=self.hit)
        f.assert_not_called()
        self.assertEqual(ap.call_args[0][0], "Josh Hart")
        self.assertEqual(ap.call_args[1]["team"], "New York Knicks")
        self.assertEqual(ap.call_args[1]["sport"], "basketball")
        self.assertEqual(len(got), 1)

    def test_the_check_names_the_person_the_team_and_the_sport(self):
        self.ready(FILLER, self.yes, play=self.hit)
        line = self.asked[0]
        for must in ("Josh Hart", "New York Knicks", "basketball",
                     "NOT a different sport", "NOT a different level",
                     "NOT a video game", "NOT letterboxed",
                     "NO caption"):
            self.assertIn(must, line)

    def test_filler_that_is_not_them_is_dropped(self):
        got, _f, _ap = self.ready(FILLER, self.no, play=self.hit)
        self.assertEqual(got, [])

    def test_no_brain_is_no_cut_in(self):
        got, _f, _ap = self.ready(FILLER, lambda *a, **k: None,
                                  play=self.hit)
        self.assertEqual(got, [])

    def test_one_bad_frame_drops_loose_b_roll(self):
        def one_off(panels, title=""):
            return {i: {"depicts": i != 1, "why": "another team"}
                    for i, _p, _l in panels}
        got, _f, _ap = self.ready(FILLER, one_off, play=self.hit)
        self.assertEqual(got, [])

    def test_b_roll_of_who_it_is_about_is_checked_as_them(self):
        item = {"who": "Istanbul commentators", "look": "Turkish stream",
                "at": 6.0, "secs": 4.0, "game": False,
                "about": "Kevin Durant", "sport": "basketball"}
        got, _f, ap = self.ready(item, self.no, play=self.hit)
        self.assertEqual(ap.call_args[0][0], "Kevin Durant")
        self.assertIn("Kevin Durant", self.asked[0])
        self.assertEqual(got, [])

    def test_the_named_thing_is_checked_too_and_comes_first(self):
        item = {"who": "Cam Skattebo", "at": 6.0, "secs": 4.0,
                "look": "Cam Skattebo lowers helmet run Giants"}
        got, f, ap = self.ready(item, self.yes, find=self.hit,
                                play=self.hit)
        f.assert_called_once()
        ap.assert_not_called()                # specific first, never instead
        self.assertIn("lowers helmet", self.asked[0])
        self.assertIn("NO caption", self.asked[0])
        self.assertEqual(len(got), 1)
        self.assertNotIn("loose", got[0])

    def test_a_named_thing_that_does_not_hold_up_is_not_cut_in(self):
        item = {"who": "Cam Skattebo", "at": 6.0, "secs": 4.0,
                "look": "Cam Skattebo lowers helmet run Giants",
                "game": False}
        got, _f, _ap = self.ready(item, self.no, find=self.hit)
        self.assertEqual(got, [])

    def test_loose_b_roll_is_short(self):
        long = dict(self.hit, secs=9.0)
        got, _f, ap = self.ready(dict(FILLER, secs=8.0), self.yes,
                                 play=long)
        self.assertLessEqual(ap.call_args[1]["secs"], cut_in.LOOSE_S)
        self.assertLessEqual(got[0]["secs"], cut_in.LOOSE_S)
        self.assertEqual(got[0]["loose"], "Josh Hart")


class AnyPlayIsStillThem(unittest.TestCase):
    def test_the_look_names_them_their_team_and_their_sport(self):
        with mock.patch.object(ff, "find", return_value=None) as f:
            ff.any_play("Josh Hart", team="New York Knicks",
                        sport="basketball", work="/tmp")
        look = f.call_args[0][1]
        self.assertNotEqual(look, ff.PLAY_LOOK)
        for must in ("Josh Hart", "New York Knicks", "basketball",
                     "NOT a different sport", "college"):
            self.assertIn(must, look)
        self.assertEqual(f.call_args[1]["titled_with"], ["Hart"])
        self.assertEqual(f.call_args[1]["loose"],
                         ("New York Knicks", "basketball"))

    def test_another_level_or_a_video_game_is_never_downloaded(self):
        reels = [{"url": "a", "title": "Josh Hart Villanova college "
                                       "highlights"},
                 {"url": "b", "title": "Josh Hart NBA 2K25 gameplay"},
                 {"url": "c", "title": "Josh Hart GTA 6 stream"},
                 {"url": "d", "title": "Josh Hart 30 points vs Celtics"}]
        with mock.patch("funnel.hot_clips.youtube", return_value=reels), \
                mock.patch.object(ff, "_downloads",
                                  return_value=iter(())) as dl:
            ff.any_play("Josh Hart", team="New York Knicks",
                        sport="basketball", work="/tmp")
        self.assertEqual([v["url"] for v in dl.call_args[0][0]], ["d"])

    def test_a_level_they_are_asked_at_is_kept(self):
        self.assertFalse(ff.off_level("Arch Manning college highlights",
                                      "Arch Manning Texas college football"))
        self.assertTrue(ff.off_level("Josh Hart college highlights",
                                     "Josh Hart New York Knicks"))

    def test_the_team_and_sport_are_searched_first(self):
        qs = ff.loose_queries("Josh Hart", "New York Knicks", "basketball")
        self.assertEqual(qs[0], "Josh Hart New York Knicks highlights")
        self.assertIn("Josh Hart highlights", qs)


class ThePictureIsMeasured(Footage):
    def test_low_resolution_is_refused(self):
        small = _lavfi(self.tmp / "small.mp4", "testsrc2=s=320x180:r=10")
        self.assertIn("low resolution", ff.picture_problem(small))

    def test_a_letterboxed_repost_is_refused(self):
        boxed = _lavfi(self.tmp / "boxed.mp4", "testsrc2=s=720x400:r=10",
                       vf="pad=720:1280:0:440:black")
        self.assertIn("letterboxed", ff.picture_problem(boxed))

    def test_the_broadcast_itself_is_fine(self):
        self.assertEqual(ff.picture_problem(self.wide), "")

    def test_find_asks_before_it_judges(self):
        import inspect
        src = inspect.getsource(ff.find)
        self.assertLess(src.index("picture_problem(video)"),
                        src.index("judge(frames, look, title)"))


class CutInsAreShortAndNeverDominate(unittest.TestCase):
    def test_no_cut_in_runs_long_and_together_they_stay_under_a_third(self):
        items = [{"who": n, "at": a} for n, a in
                 (("a", 4), ("b", 14), ("c", 24), ("d", 34), ("e", 44))]
        got = cut_in.plan(items, 60.0)
        self.assertEqual(len(got), 5)
        self.assertTrue(all(g["secs"] <= cut_in.MAX_CUT_S for g in got))
        # the old plan gave each of these 9.7-10s: 49 of 60 seconds
        self.assertLessEqual(sum(g["secs"] for g in got),
                             60.0 * cut_in.MAX_SHARE + 0.05)

    def test_filler_goes_before_what_they_talk_about(self):
        items = [{"who": "Shaq", "at": 5.0}, {"who": "Wilt", "at": 9.0},
                 {"who": "KD", "at": 15.0, "filler": True},
                 {"who": "KD", "at": 22.0, "filler": True}]
        got = cut_in.plan(items, 30.0)
        self.assertLessEqual(sum(g["secs"] for g in got), 10.05)
        self.assertEqual([g["who"] for g in got if not g.get("filler")],
                         ["Shaq", "Wilt"])
        self.assertTrue(all(g["secs"] <= cut_in.LOOSE_S
                            for g in got if g.get("filler")))

    def test_a_list_of_five_names_keeps_all_five(self):
        items = [{"who": n, "at": 3 + 3.5 * i} for i, n in enumerate(
            ["Kareem", "Wilt", "Hakeem", "Ewing", "Robinson"])]
        got = cut_in.plan(items, 40.0)
        self.assertEqual(len(got), 5)
        self.assertLessEqual(sum(g["secs"] for g in got), 40 / 3 + 0.05)
        self.assertTrue(all(g["secs"] >= ff.MIN_MOMENT for g in got))

    def test_never_in_the_first_two_seconds(self):
        got = cut_in.plan([{"who": "a", "at": 1.5}, {"who": "b", "at": 8}],
                          30.0)
        self.assertEqual([g["who"] for g in got], ["b"])
        self.assertGreaterEqual(cut_in.OPEN_S, 2.0)

    def test_never_over_the_payoff(self):
        got = cut_in.plan([{"who": "a", "at": 8}, {"who": "b", "at": 24.0},
                           {"who": "c", "at": 28.5}], 30.0)
        self.assertNotIn("c", [g["who"] for g in got])
        for g in got:
            self.assertLessEqual(g["at"] + g["secs"],
                                 30.0 - cut_in.PAYOFF_S + 0.01)

    def test_never_over_the_zoom_on_the_reaction(self):
        got = cut_in.plan([{"who": "a", "at": 8.0}, {"who": "b", "at": 15.8}],
                          40.0, clear=[11.0, 16.0])
        self.assertEqual([g["who"] for g in got], ["a"])
        self.assertLessEqual(got[0]["at"] + got[0]["secs"], 11.0)

    def test_the_renderer_hands_the_plan_its_reaction(self):
        src = (ROOT / "third_capture" / "clip_edit.py").read_text()
        self.assertIn('clear=[float(k["at"]) for k in mv["hits"]]', src)


class OurLineStaysWhenItsBandIsClear(Footage):
    """PR 821 turned the line off on every cut-in; the judge then held
    cuts because it vanished. It steps off only on a collision."""
    Y, BAND = 1400, 150

    def test_a_wide_broadcast_leaves_the_band_clear(self):
        # 16:9 laid across a 9:16 frame: the line's band is the blur
        cuts = cut_in.line_room([{"who": "a", "at": 5.0, "secs": 3.0,
                                  "mp4": str(self.wide), "crop": None}],
                                self.Y, self.BAND, W, H)
        self.assertTrue(cuts[0]["line_clear"])
        self.assertEqual(cut_in.off_expr(cuts), "")

    def test_a_scorebug_in_the_band_takes_the_line_off(self):
        tall = _lavfi(
            self.tmp / "tall.mp4", "color=c=0x305030:s=360x640:r=10",
            vf=("drawbox=x=20:y=470:w=320:h=44:color=white:t=fill,"
                + ",".join(f"drawbox=x={30 + 26 * i}:y=478:w=14:h=28:"
                           "color=black:t=fill" for i in range(11))))
        cuts = cut_in.line_room([{"who": "a", "at": 5.0, "secs": 3.0,
                                  "mp4": str(tall), "crop": None}],
                                self.Y, self.BAND, W, H)
        self.assertFalse(cuts[0]["line_clear"])
        self.assertIn("not(between(t,5.00,8.00))", cut_in.off_expr(cuts))

    def test_plain_footage_filling_the_frame_keeps_the_line(self):
        tall = _lavfi(self.tmp / "plain.mp4",
                      "color=c=0x305030:s=360x640:r=10")
        cuts = cut_in.line_room([{"who": "a", "at": 5.0, "secs": 3.0,
                                  "mp4": str(tall), "crop": None}],
                                self.Y, self.BAND, W, H)
        self.assertTrue(cuts[0]["line_clear"])

    def test_unmeasured_is_not_clear(self):
        cuts = cut_in.line_room([{"who": "a", "at": 5.0, "secs": 3.0,
                                  "mp4": "/nonexistent.mp4", "crop": None}],
                                self.Y, self.BAND, W, H)
        self.assertFalse(cuts[0]["line_clear"])
        self.assertIn("between(t,5.00,8.00)", cut_in.off_expr(cuts))

    def test_the_renderer_measures_before_it_hides(self):
        src = (ROOT / "third_capture" / "clip_edit.py").read_text()
        self.assertIn("cut_in.line_room(cuts, line_y,", src)
        self.assertLess(src.index("cut_in.line_room(cuts, line_y,"),
                        src.index("cut_in.off_expr(cuts)"))

    def test_the_overlay_and_the_measure_lay_it_the_same_way(self):
        frag = cut_in.overlay("base", 2, {"at": 5.0, "secs": 3.0,
                                          "crop": None}, W, H, "cb0")
        self.assertIn(cut_in._lay("cicb0", W, H), frag)


class TheQuestionAsksWhoseTeamAndSport(unittest.TestCase):
    def test_the_brain_is_asked(self):
        import sports_samples as ss
        self.assertIn('\"team\": str', ss.BROLL_SYSTEM)
        self.assertIn('\"sport\": str', ss.BROLL_SYSTEM)
        self.assertIn("another sport, team or level", ss.BROLL_SYSTEM)
        # the operator's first ruling stands
        self.assertIn("WHAT IS BEING TALKED ABOUT", ss.BROLL_SYSTEM)

    def test_parse_and_fill_carry_them(self):
        import sports_samples as ss
        got = cut_in.parse([{"who": "Jalen Brunson", "at": 5,
                             "team": "New York Knicks",
                             "sport": "basketball"}])
        self.assertEqual(got[0]["team"], "New York Knicks")
        self.assertEqual(got[0]["sport"], "basketball")
        words = [{"w": f"word{i}", "s": i * 0.5, "e": i * 0.5 + 0.4}
                 for i in range(80)]
        fill = [g for g in ss.fill({"who": "Josh Hart"}, words, [], 0.0,
                                   40.0, sport="basketball",
                                   team="New York Knicks")
                if g.get("filler")]
        self.assertTrue(fill)
        self.assertTrue(all(g["sport"] == "basketball"
                            and g["team"] == "New York Knicks"
                            for g in fill))


if __name__ == "__main__":
    unittest.main()
