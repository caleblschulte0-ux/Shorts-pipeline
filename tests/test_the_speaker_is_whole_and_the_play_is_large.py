"""In the 9:16 frame the person speaking, or the play, is whole and large.

Baller Bro, the judge's own words across 264 verdicts to 2026-12-15:
"Locke is half a face at the left edge for the first 7 seconds", "the
speaker (right chair) is cut off at the frame edge, showing only legs and a
shoulder", "the source sits in a thin middle band (about 35% of the
frame)", "the bottom half of every presser frame is padding from the
blurred background", "the split layout leaves the bottom half as empty
backdrop", "boxed inside a dark frame ... dark blue bars".

The causes were in `third_capture/shot_plan.py`: a crop was centred on one
face's AVERAGE place and only its centre was checked; a shot no tall crop
served was laid whole (31.6% of the canvas); a press conference was laid
out like a streamer's facecam over gameplay; a logo the face finder took
for a face got half the screen; and bars of flat colour that were not the
same size on both sides were framed with the picture.

The sports channel asks for `broadcast` framing. The Twitch channel does
not, and every test here that shows the old behaviour shows it is still
what that channel gets.
"""
from __future__ import annotations

import ast
import inspect
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from third_capture import clip_edit
from third_capture import shot_plan as sp

SW, SH = 1920, 1080
TALL = 608                       # a 9:16 crop of a 1080-line frame
need_ffmpeg = unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")


def _subject(cx, h=420, talk=90.0, presence=0.9, n=30):
    s = sp.Subject(cx=cx, cy=440, n=n, hs=[h] * n, xs=[cx] * n, talk=talk)
    s.presence = presence
    return s


def _an(faces, subjects=(), cuts=(), dur=10.0):
    """`faces`: (t0, t1, cx0, cx1, h, share) — a face that moves from cx0
    to cx1 over its span and is found in `share` of the samples."""
    ts = [round(i / 6, 3) for i in range(int(dur * 6))]
    dets = []
    for (a, b, cx0, cx1, h, share) in faces:
        mine = [t for t in ts if a <= t < b]
        every = max(1, round(1 / share))
        for i, t in enumerate(mine):
            if i % every:
                continue
            cx = cx0 + (cx1 - cx0) * i / max(1, len(mine) - 1)
            dets.append((t, float(cx), 440.0, float(h), "front"))
    return {"sw": SW, "sh": SH, "dur": dur, "fps": 30.0, "cuts": list(cuts),
            "ts": ts, "dets": dets, "samples": len(ts),
            "subjects": list(subjects), "col_energy": [1.0] * SW,
            "row_energy": [1.0] * SH, "col_detail": [1.0] * SW}


def _sliced(crop, cx, h):
    """Does the edge of `crop` pass through the head at `cx`?"""
    w, _h, x, _y = crop
    lo, hi = cx - h * sp.HEAD_HALF, cx + h * sp.HEAD_HALF
    return lo < x + w and hi > x and (lo < x - 1 or hi > x + w + 1)


def _built(an, broadcast, looked=None):
    """What `build` would render: [(renderer, crop or cams)], summary."""
    seen = []

    def grab(name, pick):
        def f(*a, **k):
            seen.append((name, pick(a)))
            return Path("out.mp4")
        return f
    with mock.patch.object(sp, "burned_subtitles", return_value=False), \
            mock.patch.object(sp, "_probe_wh_dur",
                              return_value=(SW, SH, an["dur"])), \
            mock.patch.object(sp, "framed", return_value=looked), \
            mock.patch.object(sp, "_render_single_crop",
                              grab("tall", lambda a: tuple(a[1].crop))), \
            mock.patch.object(sp, "_render_action_crop",
                              grab("window", lambda a: tuple(a[1].crop))), \
            mock.patch.object(sp, "_render_cameras",
                              grab("cameras", lambda a: a[1])), \
            mock.patch.object(sp, "_render_split",
                              grab("split", lambda a: a[1].subjects)), \
            mock.patch.object(sp, "_render_stacked",
                              grab("stacked", lambda a: None)), \
            mock.patch.object(sp, "_render_face_content",
                              grab("face_content", lambda a: a[1])):
        _out, summary = sp.build(Path("x.mp4"), Path("w"), an=an,
                                 broadcast=broadcast)
    return seen, summary


class NoFaceIsCutByTheFrameEdge(unittest.TestCase):

    def _two_at_a_desk(self):
        # the host is found in every frame; Locke, beside him, in a third
        # of them — too few to be "a subject", there the whole time
        host, locke = 1100, 830
        an = _an([(0, 10, host, host, 260, 1.0),
                  (0, 10, locke, locke, 260, 0.34)],
                 subjects=[_subject(host, h=360)])
        return an, host, locke

    def test_the_old_crop_cut_the_second_man_in_half(self):
        an, host, locke = self._two_at_a_desk()
        seen, _ = _built(an, broadcast=False)
        self.assertEqual(seen[0][0], "tall")
        self.assertTrue(_sliced(seen[0][1], locke, 260),
                        "the stream channel's crop is as it was")

    def test_a_broadcast_crop_is_moved_to_hold_them_both(self):
        an, host, locke = self._two_at_a_desk()
        seen, summary = _built(an, broadcast=True)
        name, crop = seen[0]
        self.assertFalse(_sliced(crop, locke, 260), crop)
        self.assertFalse(_sliced(crop, host, 260), crop)
        self.assertEqual(name, "tall", "they fit one tall crop: it moved")
        self.assertEqual(crop[0], TALL)
        self.assertIn("no face is cut", summary["reason"])

    def test_faces_too_far_apart_for_a_tall_crop_get_a_wider_window(self):
        host, guest = 1100, 640
        an = _an([(0, 10, host, host, 300, 1.0),
                  (0, 10, guest, guest, 300, 0.34)],
                 subjects=[_subject(host, h=360)])
        old, _ = _built(an, broadcast=False)
        self.assertTrue(_sliced(old[0][1], guest, 300))
        seen, _ = _built(an, broadcast=True)
        name, crop = seen[0]
        self.assertEqual(name, "window",
                         "a window that is not 9:16 is never stretched")
        self.assertFalse(_sliced(crop, guest, 300), crop)
        self.assertFalse(_sliced(crop, host, 300), crop)
        self.assertLess(crop[0], SW * 0.6, "taller than the whole frame")

    def test_a_face_is_as_wide_as_where_it_went(self):
        # he leans from 880 to 1180 across the cut; his average place is
        # the middle, and a crop on the average slices him at both ends
        an = _an([(0, 10, 880, 1180, 300, 1.0)],
                 subjects=[_subject(1030, h=360)])
        old, _ = _built(an, broadcast=False)
        self.assertTrue(_sliced(old[0][1], 1180, 300))
        seen, _ = _built(an, broadcast=True)
        crop = seen[0][1]
        (lo, hi), = sp.face_extents(an)
        self.assertLessEqual(crop[2], lo + 1)
        self.assertGreaterEqual(crop[2] + crop[0], hi - 1)

    def test_a_crop_that_cuts_nobody_is_left_alone(self):
        an = _an([(0, 10, 960, 960, 300, 1.0)],
                 subjects=[_subject(960, h=360)])
        old, _ = _built(an, broadcast=False)
        new, _ = _built(an, broadcast=True)
        self.assertEqual(old, new)

    def test_every_camera_shot_is_checked_on_its_own(self):
        # shot one: the listener front-on, the speaker beside him found in
        # a third of its samples. Shot two: another camera, one face.
        an = _an([(0, 5, 1300, 1300, 300, 1.0),
                  (0, 5, 980, 980, 300, 0.34),
                  (5, 10, 300, 300, 420, 1.0)],
                 subjects=[_subject(1300, h=360)], cuts=[5.0])
        old, _ = _built(an, broadcast=False)
        self.assertEqual(old[0][0], "cameras")
        self.assertTrue(_sliced(old[0][1][0]["crop"], 980, 300),
                        "the speaker was cut off at the edge")
        seen, _ = _built(an, broadcast=True)
        cams = seen[0][1]
        self.assertFalse(_sliced(cams[0]["crop"], 980, 300))
        self.assertFalse(_sliced(cams[0]["crop"], 1300, 300))
        self.assertFalse(_sliced(cams[1]["crop"], 300, 420))


class NoThinBand(unittest.TestCase):

    def _share(self, crop):
        """How much of the 1080x1920 canvas the sharp picture fills."""
        w, h = (SW, SH) if crop is None else crop[:2]
        return min(1.0, (1080 * h / w) / 1920)

    def test_a_shot_shown_whole_was_a_third_of_the_canvas(self):
        self.assertAlmostEqual(self._share(None), 0.316, places=2)

    def test_a_shot_a_look_said_to_show_whole_is_a_taller_window(self):
        an = _an([], cuts=[5.0])
        looked = [{"t0": 0.0, "t1": 5.0, "crop": (TALL, SH, 600, 0),
                   "face": None, "why": "the framer: him"},
                  {"t0": 5.0, "t1": 10.0, "crop": None, "face": None,
                   "why": "the framer: the play (whole frame)"}]
        old, _ = _built(an, broadcast=False, looked=looked)
        self.assertIsNone(old[0][1][1]["crop"])
        seen, summary = _built(an, broadcast=True, looked=looked)
        crop = seen[0][1][1]["crop"]
        self.assertIsNotNone(crop)
        self.assertGreaterEqual(self._share(crop), 0.5)
        self.assertEqual(seen[0][1][0]["crop"], (TALL, SH, 600, 0))
        self.assertIsNotNone(summary["shots"][1]["crop"])

    def test_two_people_across_a_table_are_both_in_the_window(self):
        an = _an([(0, 10, 500, 500, 280, 1.0), (0, 10, 1400, 1400, 280, 1.0)])
        win = sp.wide_window(an, 0, 10)
        self.assertFalse(_sliced(win, 500, 280))
        self.assertFalse(_sliced(win, 1400, 280))
        self.assertLessEqual(win[2], 500 - 280 * sp.HEAD_HALF + 1)
        self.assertGreater(self._share(win), 0.4)
        self.assertLess(win[0], SW)

    def test_a_plan_that_is_refused_is_not_the_whole_frame(self):
        an = _an([(0, 10, 960, 960, 300, 1.0)],
                 subjects=[_subject(960, h=360)])
        with mock.patch.object(sp, "plan", return_value=None):
            old, _ = _built(an, broadcast=False)
            seen, summary = _built(an, broadcast=True)
        self.assertEqual(old, [], "the caller then shrank the whole frame")
        self.assertEqual(seen[0][0], "window")
        self.assertGreaterEqual(self._share(seen[0][1]), 0.7)
        self.assertEqual(summary["layout"], "action")


class APressConferenceIsNotAStream(unittest.TestCase):

    def test_a_small_face_is_not_a_facecam_over_gameplay(self):
        # a coach at a podium, a small locked face left of centre
        coach = _subject(700, h=130)
        an = _an([(0, 10, 700, 700, 130, 1.0)], subjects=[coach])
        old, _ = _built(an, broadcast=False)
        self.assertEqual(old[0][0], "stacked",
                         "cam panel, the whole frame in a band, then blur")
        seen, summary = _built(an, broadcast=True)
        name, crop = seen[0]
        # a window on him until 2026-12-16; alone for the whole clip he
        # now gets the tall crop (ALONE_H), still never a facecam layout
        self.assertEqual(name, "tall")
        self.assertFalse(_sliced(crop, 700, 130))
        self.assertTrue(crop[2] < 700 < crop[2] + crop[0])
        self.assertNotIn("facecam +", summary["reason"])

    def test_a_sponsor_wall_is_not_content_beside_a_face(self):
        coach = _subject(1500, h=200)
        an = _an([(0, 10, 1500, 1500, 200, 1.0)], subjects=[coach])
        self.assertIsNotNone(sp.face_and_content(an))
        seen, _ = _built(an, broadcast=True)
        self.assertNotEqual(seen[0][0], "face_content")
        self.assertFalse(_sliced(seen[0][1], 1500, 200))

    def test_a_logo_taken_for_a_face_does_not_get_half_the_screen(self):
        coach = _subject(600, h=380, talk=120.0)
        logo = _subject(1500, h=380, talk=3.0)        # never moves
        an = _an([(0, 10, 600, 600, 300, 1.0)], subjects=[coach, logo])
        old, _ = _built(an, broadcast=False)
        self.assertEqual(old[0][0], "split")
        seen, _ = _built(an, broadcast=True)
        self.assertEqual(seen[0][0], "tall")
        self.assertTrue(seen[0][1][2] < 600 < seen[0][1][2] + TALL)

    def _podium(self, logos=True):
        """Bucky Irving, 2026-12-16: a medium face at a podium, the team
        logo on the wall either side of him found as a face in every
        sample."""
        him = _subject(940, h=250, talk=120.0, presence=1.0)
        walls = [_subject(420, h=220, talk=2.0, presence=1.0),
                 _subject(1460, h=220, talk=2.0, presence=1.0)]
        faces = [(0, 10, 940, 940, 250, 1.0)]
        if logos:
            faces += [(0, 10, 420, 420, 220, 1.0),
                      (0, 10, 1460, 1460, 220, 1.0)]
        return _an(faces, subjects=[him] + (walls if logos else []))

    def test_a_still_logo_does_not_widen_the_window_on_the_speaker(self):
        an = self._podium()
        live = sp.live_subjects(an)
        self.assertEqual(len(live["subjects"]), 1)
        (lo, hi), = sp.face_extents(live)
        self.assertTrue(lo < 940 < hi)
        self.assertEqual(len(sp.face_extents(an)), 3, "the raw detections")
        w34 = SH * 3 // 4
        self.assertEqual(sp.wide_window(live)[0], w34)
        self.assertGreater(sp.wide_window(an)[0], SH,
                           "with the logos' detections: a band on a blur")

    def test_a_live_face_keeps_its_detections_beside_a_still(self):
        a = _subject(600, h=300, talk=120.0)
        logo = _subject(700, h=300, talk=1.0)       # behind his shoulder
        an = _an([(0, 10, 600, 600, 300, 1.0)], subjects=[a, logo])
        self.assertEqual(len(sp.live_subjects(an)["dets"]), len(an["dets"]))

    def test_one_person_at_a_podium_fills_the_frame(self):
        for logos in (True, False):
            an = self._podium(logos)
            self.assertEqual(sp.classify(sp.live_subjects(an))[0], "wide")
            old, _ = _built(an, broadcast=False)
            self.assertNotEqual(old[0][0], "tall", "Twitch: as it was")
            seen, summary = _built(an, broadcast=True)
            name, crop = seen[0]
            self.assertEqual(name, "tall", summary["reason"])
            self.assertEqual(crop[0], TALL)
            self.assertTrue(crop[2] < 940 < crop[2] + TALL)
            self.assertFalse(_sliced(crop, 940, 250))

    def test_a_podium_filmed_from_the_back_of_the_room_fills_it_too(self):
        # sports.yml 49914996067: De'Aaron Fox alone at the podium, his
        # face 0.15 of the frame, laid as a 16:9 box on a blur ("keeps his
        # face small"); under TWOSHOT_H he was nobody's close-up
        h = int(SH * 0.14)
        self.assertLess(h, sp.TWOSHOT_H * SH)
        him = _subject(940, h=h, talk=120.0, presence=1.0)
        an = _an([(0, 10, 940, 940, h, 1.0)], subjects=[him])
        self.assertTrue(sp.alone_at_a_mic(an, [him]))
        seen, summary = _built(an, broadcast=True)
        name, crop = seen[0]
        self.assertEqual(name, "tall", summary["reason"])
        self.assertTrue(crop[2] < 940 < crop[2] + TALL)
        old, _ = _built(an, broadcast=False)
        self.assertNotEqual(old[0][0], "tall", "Twitch: as it was")
        speck = _subject(940, h=int(SH * 0.06), talk=120.0, presence=1.0)
        an = _an([(0, 10, 940, 940, int(SH * 0.06), 1.0)], subjects=[speck])
        self.assertFalse(sp.alone_at_a_mic(an, [speck]),
                         "a face in a crowd shot is not a talker")

    def test_a_face_there_for_half_the_clip_does_not_take_the_frame(self):
        him = _subject(940, h=250, talk=120.0, presence=0.5)
        an = _an([(0, 5, 940, 940, 250, 1.0)], subjects=[him])
        self.assertFalse(sp.alone_at_a_mic(an, [him]))
        seen, _ = _built(an, broadcast=True)
        self.assertEqual(seen[0][0], "window")

    def test_two_people_talking_are_not_one_at_a_mic(self):
        a = _subject(500, h=250, talk=120.0, presence=1.0)
        an = _an([(0, 10, 500, 500, 250, 1.0), (0, 10, 1400, 1400, 250, 1.0)],
                 subjects=[a, _subject(1400, h=250, talk=90.0, presence=1.0)])
        self.assertFalse(sp.alone_at_a_mic(an, [a]))

    def test_footage_cut_in_keeps_the_face_in_it_whole(self):
        # a news clip: the motion is a ticker on the left, the anchor sits
        # right of it, and the window on the motion ran through her head
        anchor = _subject(900, h=300, talk=90.0, presence=1.0)
        an = _an([(0, 10, 900, 900, 300, 1.0)], subjects=[anchor])
        an["col_energy"] = [9.0] * 700 + [0.1] * (SW - 700)
        on_motion = sp.action_window(an)
        self.assertTrue(_sliced(on_motion, 900, 300), on_motion)
        with mock.patch.object(sp, "analyze", return_value=an):
            crop = sp.fill_crop(Path("news.mp4"))
        self.assertFalse(_sliced(crop, 900, 300), crop)
        self.assertLess(crop[0], SW * 0.6, "still a tall window")
        an["dets"], an["subjects"] = [], []
        with mock.patch.object(sp, "analyze", return_value=an):
            self.assertEqual(sp.fill_crop(Path("news.mp4"))[:3],
                             on_motion[:3], "no face: as it was")

    def test_two_people_who_both_move_are_both_kept(self):
        a, b = _subject(600, talk=120.0), _subject(1500, talk=40.0)
        an = _an([], subjects=[a, b])
        self.assertEqual(len(sp.live_subjects(an)["subjects"]), 2)

    def test_one_still_face_alone_is_kept(self):
        an = _an([], subjects=[_subject(600, talk=0.0)])
        self.assertEqual(len(sp.live_subjects(an)["subjects"]), 1)


def _ff(out: Path, *args: str) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-pix_fmt",
                    "yuv420p", str(out)], check=True)
    return out


@need_ffmpeg
class TheLivePictureNotItsBox(unittest.TestCase):

    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.tmp = Path(self._d.name)
        self.live = _ff(self.tmp / "b.mp4", "-f", "lavfi", "-i",
                        "testsrc2=s=640x360:r=25", "-t", "3")

    def tearDown(self):
        self._d.cleanup()

    def _boxed(self, color, w=800, h=640, x=100, y=40):
        return _ff(self.tmp / f"p_{color}.mp4", "-i", str(self.live),
                   "-vf", f"pad={w}:{h}:{x}:{y}:color={color}")

    def _is_the_picture(self, area, x=100, y=40):
        self.assertIsNotNone(area)
        w, h, ax, ay = area
        self.assertLessEqual(abs(w - 640), 12)
        self.assertLessEqual(abs(h - 360), 12)
        self.assertLessEqual(abs(ax - x), 8)
        self.assertLessEqual(abs(ay - y), 8)

    def test_a_broadcast_boxed_in_uneven_dark_blue(self):
        post = self._boxed("0x0a1a3c")
        self.assertIsNone(sp.picture_area(post),
                          "the padding finder wants even sides")
        self._is_the_picture(sp.dead_borders(post))

    def test_a_broadcast_boxed_in_uneven_black(self):
        self._is_the_picture(sp.dead_borders(self._boxed("black")))

    def test_a_picture_that_fills_its_frame_is_left_whole(self):
        self.assertIsNone(sp.dead_borders(self.live))

    def test_the_boxed_post_renders_as_its_picture(self):
        post = self._boxed("0x0a1a3c")
        seen = {}

        def build(video, work, **kw):
            seen["wh"] = sp._probe_wh_dur(video)[:2]
            seen["broadcast"] = kw.get("broadcast")
            return None, {"layout": "wide", "reason": "", "shots": []}
        with mock.patch.object(sp, "build", side_effect=build), \
                mock.patch.object(clip_edit, "own_captions",
                                  return_value=False):
            clip_edit.edit(post, self.tmp / "out.mp4", credit="r/nba",
                           words=[], direct={"framing": "broadcast"})
        self.assertTrue(seen["broadcast"])
        self.assertLessEqual(abs(seen["wh"][0] - 640), 12)
        self.assertLessEqual(abs(seen["wh"][1] - 360), 12)

    def test_the_stream_channel_is_framed_as_it_was(self):
        post = self._boxed("0x0a1a3c")
        seen = {}

        def build(video, work, **kw):
            seen["wh"] = sp._probe_wh_dur(video)[:2]
            seen["broadcast"] = kw.get("broadcast")
            return None, {"layout": "wide", "reason": "", "shots": []}
        with mock.patch.object(sp, "build", side_effect=build), \
                mock.patch.object(clip_edit, "own_captions",
                                  return_value=False):
            clip_edit.edit(post, self.tmp / "out.mp4", credit="twitch.tv/x",
                           words=[])
        self.assertFalse(seen["broadcast"])
        self.assertEqual(seen["wh"], (800, 640))

    def test_a_widened_window_renders_a_full_canvas(self):
        src = _ff(self.tmp / "wide.mp4", "-f", "lavfi", "-i",
                  f"testsrc2=s={SW}x{SH}:r=30", "-t", "2")
        an = _an([(0, 2, 1200, 1200, 300, 1.0), (0, 2, 700, 700, 300, 0.34)],
                 subjects=[_subject(1200, h=360)], dur=2.0)
        with mock.patch.object(sp, "burned_subtitles", return_value=False):
            out, summary = sp.build(src, self.tmp, an=an, broadcast=True)
        self.assertIsNotNone(out, summary)
        got = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0",
             str(out)], text=True).strip()
        self.assertEqual(got, "1080,1920")


class TheSportsChannelAsksForIt(unittest.TestCase):

    def test_the_sports_cut_is_framed_as_a_broadcast(self):
        from scripts import sports_samples
        tree = ast.parse(inspect.getsource(sports_samples))
        asked = [kw.value.value for n in ast.walk(tree)
                 if isinstance(n, ast.Call)
                 for kw in n.keywords
                 if kw.arg == "framing" and isinstance(kw.value, ast.Constant)]
        self.assertEqual(asked, ["broadcast"])

    def test_the_twitch_channel_does_not(self):
        root = Path(sp.__file__).resolve().parent.parent
        for rel in ("scripts/run_third.py", "third_capture/story.py"):
            self.assertFalse('"broadcast"' in (root / rel).read_text(), rel)


if __name__ == "__main__":
    unittest.main()
