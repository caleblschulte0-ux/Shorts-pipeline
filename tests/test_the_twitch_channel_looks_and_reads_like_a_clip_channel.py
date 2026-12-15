"""Operator, 2026-12-15: "The Twitch channel, I don't know, pimp it out."

What was wrong with it, measured that day on its own posts:

* 39% of every facecam-over-game Short was blurred fill (a 560px cam, the
  whole 16:9 frame at 608px, 752px of blur), and the facecam was on screen
  twice. The stack now fills the frame: the cam's own box on top, the game
  cropped to where it moves underneath.
* Titles were anchored on the handle in title case: "Kaicenat: Kai Cenat
  Tries To Hang With The Avengers Cast", "Joe Joe_Bartolozzi New Car Gets
  Instantly Destroyed", "Ishowspeed", "Moistcr1Tikal", "Xqc". On a channel
  that is found through search.
* Titles leaned on phrases that name nothing ("After This Happens On
  Stream", "Reacts Loudly As The Crowd Goes Wild").
"""
import inspect
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from third_capture import author, names, shot_plan as sp   # noqa: E402


class TheStackFillsTheFrame(unittest.TestCase):
    def test_the_two_panels_are_the_whole_canvas(self):
        self.assertEqual(sp.CAM_PANEL_H + sp.GAME_PANEL_H, sp.CANVAS_H)
        self.assertGreaterEqual(sp.GAME_PANEL_H, sp.CANVAS_H // 2)

    def test_no_blur_in_the_stack(self):
        src = inspect.getsource(sp._render_stacked)
        self.assertNotIn("gblur", src)
        self.assertIn("vstack", src)

    def test_the_game_window_is_panel_shaped_and_leans_off_the_cam(self):
        sw, sh = 1920, 1080
        # motion everywhere, a little more on the left where the cam is
        col = [1.0] * sw
        for i in range(0, 340):
            col[i] = 9.0
        an = {"sw": sw, "sh": sh, "col_energy": col}
        w, h, x, y = sp.game_window(an, (335, 240, 5, 398))
        self.assertEqual((h, y), (sh, 0))
        self.assertAlmostEqual(w / h, sp.CANVAS_W / sp.GAME_PANEL_H,
                               delta=0.01)
        # with the cam's columns left out the window is not dragged left
        self.assertGreater(x, 340)

    def test_a_square_source_keeps_the_fitted_layout(self):
        an = {"sw": 1100, "sh": 1080, "col_energy": [1.0] * 1100}
        self.assertIsNone(sp.game_window(an, (200, 150, 0, 0)))

    def test_the_cam_crop_stays_inside_the_cams_own_box(self):
        class Cam:
            cx, cy = 128.0, 510.0

            def med_h(self):
                return 103.0
        rect = (5, 398, 340, 635)
        cw, ch, cx, cy = sp._cam_box(Cam(), 1920, 1080, sp.CAM_PANEL_H,
                                     sp.CAM_FACE_HEIGHTS, rect)
        self.assertGreaterEqual(cx, rect[0])
        self.assertGreaterEqual(cy, rect[1])
        self.assertLessEqual(cx + cw, rect[2])
        self.assertLessEqual(cy + ch, rect[3])
        self.assertAlmostEqual(cw / ch, sp.CANVAS_W / sp.CAM_PANEL_H,
                               delta=0.03)

    def test_the_cams_box_is_found_by_its_border(self):
        try:
            import cv2
            import numpy as np
        except ImportError:
            self.skipTest("no cv2")
        import tempfile
        rng = np.random.default_rng(7)
        with tempfile.TemporaryDirectory() as td:
            out = str(Path(td) / "v.avi")
            vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"MJPG"), 10,
                                 (640, 360))
            for _ in range(20):
                # a game that changes every frame, a dark cam box over it
                f = rng.integers(90, 255, (360, 640, 3), dtype=np.uint8)
                f = cv2.blur(f, (31, 31))
                f[200:320, 20:180] = 25
                cv2.circle(f, (100, 255), 22, (60, 60, 60), -1)
                vw.write(f)
            vw.release()

            class Cam:
                cx, cy = 100.0, 255.0

                def med_h(self):
                    return 44.0
            rect = sp.cam_rect(Path(out), Cam(), 640, 360, 2.0)
        self.assertIsNotNone(rect)
        x0, y0, x1, y1 = rect
        for got, want in ((x0, 20), (y0, 200), (x1, 180), (y1, 320)):
            self.assertLessEqual(abs(got - want), 8, rect)

    def test_the_line_moves_to_the_seam_not_the_face(self):
        from third_capture import clip_edit
        src = inspect.getsource(clip_edit.edit)
        self.assertIn('.get("seam")', src)
        self.assertIn("top_y=_alt_y", src)


class ATitleSaysTheNamePeopleType(unittest.TestCase):
    def test_the_roster_has_a_name(self):
        import json
        base = json.loads((ROOT / "state" / "third_packages"
                           / "default_clip.json").read_text())
        for chans in base["capture"]["sources"].values():
            for ch in chans:
                self.assertIn(ch, names.DISPLAY, ch)

    def test_what_was_posted_on_2026_12_14(self):
        a = author.anchor_streamer
        self.assertEqual(
            a("Kai Cenat Tries To Hang With The Avengers Cast", "kaicenat"),
            "Kai Cenat Tries To Hang With The Avengers Cast")
        self.assertEqual(
            a("Joe Bartolozzi New Car Gets Instantly Destroyed",
              "joe_bartolozzi"),
            "Joe Bartolozzi New Car Gets Instantly Destroyed")

    def test_the_handle_becomes_the_name(self):
        a = author.anchor_streamer
        self.assertEqual(a("Ishowspeed Dies On Slow Core", "ishowspeed"),
                         "IShowSpeed Dies On Slow Core")
        self.assertEqual(a("xqc's Chat Turns On Him", "xqc"),
                         "xQc's Chat Turns On Him")
        self.assertEqual(a("Moistcritikal Says No", "moistcr1tikal"),
                         "MoistCr1TiKaL Says No")

    def test_a_nickname_opening_is_the_streamer(self):
        a = author.anchor_streamer
        self.assertEqual(a("Speed Shows Obama He Speaks Indonesian",
                           "ishowspeed"),
                         "IShowSpeed Shows Obama He Speaks Indonesian")
        self.assertEqual(a("Kai's Mom Walks In On Stream", "kaicenat"),
                         "Kai Cenat's Mom Walks In On Stream")

    def test_a_person_is_not_a_handle(self):
        # Baller Bro passes names; they come back as they are
        self.assertEqual(names.display("Jaylen Brown"), "Jaylen Brown")
        self.assertEqual(names.display("OG Anunoby"), "OG Anunoby")

    def test_twitchs_own_casing_for_a_stranger(self):
        names.remember("somenewguy", "SomeNewGuy")
        self.assertEqual(names.display("somenewguy"), "SomeNewGuy")
        names.remember("otherone", "テスト")
        self.assertEqual(names.display("otherone"), "Otherone")
        self.assertEqual(names.display("two_words"), "Two Words")

    def test_the_author_is_given_the_name(self):
        p = author._build_user_prompt("kaicenat", "x", "a b c d e f g h i",
                                      10)
        self.assertIn("Streamer: Kai Cenat (handle: kaicenat)", p)


class ATitleNamesAThing(unittest.TestCase):
    def test_the_dead_titles_are_vague(self):
        for t in ("Jcbackfire Reacts With 'Oh Okay' After This Happens On "
                  "Stream",
                  "Ishowspeed Reacts Loudly As The Crowd Goes Wild",
                  "Alanzoka Reacts To Mandy And Can't Believe What He "
                  "Just Saw"):
            self.assertTrue(author.title_is_vague(t), t)

    def test_a_specific_title_is_not(self):
        for t in ("Kai Cenat Gets Robert Downey Jr To End His Stream",
                  "Rubius Reacts As Niko Bellic Begs For One More Chance "
                  "In GTA 6",
                  "Pokimane Tears Up Talking About Her Cat"):
            self.assertFalse(author.title_is_vague(t), t)

    def test_the_brief_asks_for_the_thing(self):
        self.assertIn("CONCRETE searchable thing", author.SYSTEM)
        self.assertNotIn("exactly one curiosity\n  gap", author.SYSTEM)

    def test_a_vague_title_is_asked_again_and_never_blocks(self):
        calls = []

        def fake(user, *a, **k):
            calls.append(user)
            if len(calls) == 1:
                return {"title": "Jynxzi Loses It After This Happens",
                        "hook": "Jynxzi finally hits champ", "series": "win"}
            return {"title": "Jynxzi Hits Champion In Rainbow Six",
                    "hook": "Jynxzi finally hits champ", "series": "win"}
        old = author._call_claude
        author._call_claude = fake
        try:
            meta = author.author_package("jynxzi", "champ", "we hit champ "
                                         "finally after three years", 100)
        finally:
            author._call_claude = old
        self.assertEqual(len(calls), 2)
        self.assertIn("names nothing", calls[1])
        self.assertEqual(meta["title"], "Jynxzi Hits Champion In Rainbow Six")


class TheDayIsPickedInTwoWaves(unittest.TestCase):
    """A clip picked at 11:10 UTC went live up to 13 hours later. The
    morning run fills half the day, the 19:10 UTC run the rest."""

    def test_the_registry_says_so_and_the_cap_follows_the_clock(self):
        from datetime import datetime, timezone
        from shared import channel_registry as reg
        n = reg.target_count("third")
        am = reg.wave_cap("third", datetime(2026, 12, 15, 11, 10,
                                            tzinfo=timezone.utc))
        pm = reg.wave_cap("third", datetime(2026, 12, 15, 19, 10,
                                            tzinfo=timezone.utc))
        self.assertIsNotNone(am)
        self.assertTrue(0 < am < n)
        self.assertIsNone(pm)
        # a channel with no waves owes its whole day at any hour
        self.assertIsNone(reg.wave_cap("trending", datetime(
            2026, 12, 15, 11, tzinfo=timezone.utc)))

    def test_there_is_a_run_for_the_second_wave(self):
        import json
        import re
        reg = json.loads((ROOT / "config" / "channel_registry.json")
                         .read_text())
        waves = reg["channels"]["third"]["cadence"]["waves"]
        hour = max(int(w["until_utc_hour"]) for w in waves)
        wf = (ROOT / ".github" / "workflows" / "third.yml").read_text()
        hours = [int(h) for h in re.findall(
            r"cron: '\d+ (\d+) \* \* \*'", wf)]
        self.assertTrue(any(h < hour for h in hours), hours)
        self.assertTrue(any(h >= hour for h in hours), hours)

    def test_the_run_stops_at_the_cap_and_a_dry_run_does_not(self):
        src = (ROOT / "scripts" / "run_third.py").read_text()
        self.assertIn('channel_registry.wave_cap("third")', src)
        self.assertIn("None if args.dry_run else", src)
        self.assertIn('"skipped": "next wave"', src)

    def test_the_dead_man_does_not_fire_for_the_second_wave_early(self):
        from datetime import datetime, timezone
        from scripts import deadman
        rows = {r["channel"]: r for r in deadman.assess(
            date="20991231",
            now=datetime(2099, 12, 31, 13, 5, tzinfo=timezone.utc)
        )["channels"]}
        late = {r["channel"]: r for r in deadman.assess(
            date="20991231",
            now=datetime(2099, 12, 31, 21, 5, tzinfo=timezone.utc)
        )["channels"]}
        self.assertLess(rows["third"]["expected"],
                        late["third"]["expected"])


if __name__ == "__main__":
    unittest.main()
