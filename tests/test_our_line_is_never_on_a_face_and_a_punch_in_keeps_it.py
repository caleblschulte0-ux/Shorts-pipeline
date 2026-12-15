"""Our line is never on a face, a punch-in keeps the face in frame, no
caption is stuck on screen, and a shot is a square on a blur only when it
has to be.

The judge, on the sports dry run of 2026-12-15 (sports.yml run
49441810328), of cuts that would otherwise have passed the bar of 80:

  * "our text covers his eyes for most of the clip" (79) and "our top line
    sits across his eyes" (78): one Trent Williams press conference. The
    log said why: "the line goes on top: the bottom third has a graphic
    that never moves (2% of it)", "the line goes on top: the judge asked",
    and "every zone is taken: bottom a face 14/15 frames; top a face 13/15
    frames; upper a face 14/15 frames" (so: the top, by one frame).
  * "the punch-in at 8s crops the speaker's face out of frame" (it BLOCKED
    an 83): every zoom was on the centre of the frame, at full scale.
  * "A stuck 'THE' caption" over the opening of the one cut that shipped:
    one word the transcriber heard in a crowd and stretched across it.
  * "Crop to fill the vertical frame on Jordan instead of letterboxing
    over blur": the framer said "whole" of a shot whose subject it had put
    in four columns.

Everything here is synthetic and offline: the sandbox has no cv2 and no
tesseract, so the faces are given to the editor as boxes, exactly as its
face finder would hand them over.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from shared import shot_relevance
from third_capture import caption_line as cl
from third_capture import clip_edit, moves, shot_plan

PICTURE = "[0:v]scale=1080:1920[vout]"
DUR = 4.0
LINE_H = 100


def _plate(y: int, x: int = 140, w: int = 800, h: int = 110) -> str:
    """A broadcast plate drawn at (x, y) on the 1080x1920 picture."""
    k = 4
    x, y, w, h = x // k, y // k, w // k, h // k
    cells = "".join(
        f",drawbox=x={x + 6 + i * (w // 8)}:y={y + 5}:w={w // 16}:"
        f"h={h - 10}:color=white:t=fill" for i in range(8))
    return (f",drawbox=x={x}:y={y}:w={w}:h={h}:color=black:t=fill"
            f",drawbox=x={x}:y={y}:w={w // 5}:h={h}:color=red:t=fill"
            f"{cells}")


def _clip(d: Path, drawn: str = "", sound: bool = False,
          dur: float = DUR) -> Path:
    """A picture that moves, with `drawn` burned on it."""
    p = d / "src.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
           f"mandelbrot=s=270x480:r=10:end_scale=0.05,format=yuv420p{drawn}"]
    if sound:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=330:sample_rate=44100"]
    cmd += ["-t", str(dur), "-c:v", "libx264", "-preset", "ultrafast"]
    if sound:
        cmd += ["-c:a", "aac", "-shortest"]
    subprocess.run(cmd + [str(p)], check=True)
    return p


def _spot(drawn: str = "", faces=None, **kw):
    with tempfile.TemporaryDirectory() as td:
        src = _clip(Path(td), drawn)
        with mock.patch("shutil.which", return_value=None), \
                mock.patch.object(clip_edit, "_faces",
                                  side_effect=faces or (lambda img: [])):
            got = clip_edit.line_spot(src, PICTURE, DUR, LINE_H, **kw)
        return got, dict(clip_edit.LAST_SPOT)


def _on_a_face(y: int, faces: list, line_h: int = LINE_H) -> bool:
    """Does a line whose top is at y touch any of the face boxes?"""
    return any(y < fy + fh and y + line_h > fy for _fx, fy, _fw, fh in faces)


# the head of a tight talking head: brow at 180, chin at 980
HEAD = (140, 180, 800, 800)
# ...and a second face low in the frame (a two-shot, or what the finder
# takes for one), so that every zone has a face in it
LOW = (300, 1300, 400, 400)


class TheLineIsNeverOnAFace(unittest.TestCase):
    def test_a_line_across_the_eyes_is_a_line_on_a_face(self):
        # the eyes are in the top zone and the mouth is under it: the old
        # measure counted a face from a third of the way down, a quarter
        # of it covered, and called this zone clear
        eyes_only = (340, 200, 400, 480)      # eyes ~300-460, mouth ~560
        (y, why), spot = _spot(_plate(cl.LINE_Y),
                               faces=lambda img: [eyes_only])
        self.assertNotEqual(y, cl.TOP_Y, why)
        self.assertFalse(_on_a_face(y, [eyes_only]), (y, why))
        self.assertLessEqual(spot["face_under"], clip_edit.FACE_CLEAR)

    def test_with_a_face_in_every_zone_it_goes_where_it_covers_the_least(
            self):
        # "every zone is taken: bottom a face 14/15; top a face 13/15;
        # upper a face 14/15" -> the top, across his eyes
        both = [HEAD, LOW]
        (y, why), spot = _spot(faces=lambda img: both)
        self.assertNotIn(y, (cl.TOP_Y, cl.UPPER_Y, cl.LINE_Y), why)
        self.assertFalse(_on_a_face(y, both), (y, why))
        self.assertEqual(spot["face_under"], 0.0)
        self.assertTrue(spot["scanned"])
        self.assertIn("covers the least face", why)     # and says so
        # under the chin, as near the bottom third as it can be
        self.assertGreaterEqual(y, HEAD[1] + HEAD[3])

    def test_it_stays_off_the_words_and_above_the_apps_own_buttons(self):
        both = [HEAD, LOW]
        (y, _why, _taken), _ = _spot(faces=lambda img: both, speech=True)
        self.assertFalse(_on_a_face(y, both), y)
        self.assertFalse(cl.SPEECH_Y - clip_edit.SPEECH_HALF < y + LINE_H
                         and y < cl.SPEECH_Y + clip_edit.SPEECH_HALF, y)
        self.assertLessEqual(y + LINE_H, clip_edit.LINE_LOW)

    def test_a_small_graphic_does_not_send_it_onto_a_head(self):
        # "the bottom third has a graphic that never moves (2% of it)":
        # two thin rules low in the frame, the head above them
        thin = (",drawbox=x=40:y=358:w=190:h=2:color=white:t=fill"
                ",drawbox=x=40:y=368:w=190:h=2:color=white:t=fill")
        (y, why), spot = _spot(thin, faces=lambda img: [HEAD])
        self.assertGreaterEqual(spot["graphic"]["bottom"],
                                clip_edit.GRAPHIC_MIN, spot)
        self.assertNotIn(y, (cl.TOP_Y, cl.UPPER_Y), why)
        self.assertFalse(_on_a_face(y, [HEAD]), (y, why))
        # it stays low, and steps off the rules (at 1432-1480) if it can
        self.assertGreaterEqual(y, HEAD[1] + HEAD[3])
        self.assertFalse(y < 1480 and y + LINE_H > 1432, (y, why))

    def test_a_real_scorebug_still_moves_it_when_nobody_is_up_there(self):
        (y, why), _ = _spot(_plate(cl.LINE_Y))
        self.assertEqual(y, cl.TOP_Y, why)

    def test_a_talking_head_the_finder_cannot_see_still_has_a_head(self):
        # Trent Williams in a cap and glasses: no face in the shot plan
        # and none under the line, and the line went onto his eyes. The
        # caller says the cut is a talking head.
        (y, why), spot = _spot(_plate(cl.LINE_Y), head=True)
        self.assertTrue(spot["presumed_head"])
        self.assertNotIn(y, (cl.TOP_Y, cl.UPPER_Y), why)
        self.assertFalse(_on_a_face(y, [clip_edit.PRESUMED_HEAD]), y)
        # ...and without that word nothing is presumed (the Twitch look)
        (y2, _), spot2 = _spot(_plate(cl.LINE_Y))
        self.assertEqual(y2, cl.TOP_Y)
        self.assertFalse(spot2["presumed_head"])

    def test_the_judge_asking_for_the_top_is_measured_like_any_other(self):
        (y, why), spot = _spot(faces=lambda img: [HEAD],
                               avoid=("bottom",))
        self.assertNotIn(y, (cl.TOP_Y, cl.UPPER_Y), why)   # not his eyes
        self.assertFalse(_on_a_face(y, [HEAD]), y)
        # ...and not where the judge saw it on a graphic either
        self.assertFalse(y < cl.LINE_Y + LINE_H + 40
                         and y + LINE_H > cl.LINE_Y - 40, y)
        # with nobody up there the top is where it goes, as before
        (y2, _), _ = _spot(avoid=("bottom",))
        self.assertEqual(y2, cl.TOP_Y)

    def test_one_line_covers_less_of_a_face_than_two(self):
        with tempfile.TemporaryDirectory() as td:
            two = cl.render("Trent Williams is asked if they are "
                            "unstoppable", Path(td) / "two.png")
            one = cl.render("Trent Williams is asked if they are "
                            "unstoppable", Path(td) / "one.png", max_lines=1)
            from PIL import Image
            with Image.open(two) as a, Image.open(one) as b:
                self.assertLess(b.height, a.height * 0.7)
                self.assertLessEqual(b.getchannel("A").getbbox()[2],
                                     cl.CANVAS_W)
            # words that cannot be read on one line are not forced onto it
            self.assertIsNone(cl.render("word " * 30, Path(td) / "no.png",
                                        max_lines=1))

    def test_least_face_is_the_strip_under_the_chin(self):
        y, cover = clip_edit.least_face([[HEAD, (200, 1100, 700, 700)]],
                                        LINE_H, 800)
        self.assertEqual(cover, 0.0)
        self.assertGreaterEqual(y, HEAD[1] + HEAD[3])
        self.assertLessEqual(y + LINE_H, 1100)
        # a face over the whole frame: wherever the least of it is, and
        # never the eyes
        full = (0, 100, 1080, 1700)
        y, cover = clip_edit.least_face([[full]], LINE_H, 800)
        self.assertGreater(cover, 0)
        self.assertFalse(100 + 0.2 * 1700 < y + LINE_H
                         and y < 100 + 0.55 * 1700, y)


def _presser(d: Path) -> Path:
    """A 9:16 "talking head": a flat backdrop that drifts, a bright head
    high in the frame and a dark cap on it."""
    p = d / "head.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
         "testsrc2=s=270x480:r=30:d=10,format=yuv420p,"
         "drawbox=x=0:y=0:w=270:h=480:color=0x203040:t=fill,"
         # the head: brow at 180/4, chin at 780/4 of the canvas
         "drawbox=x=85:y=45:w=100:h=150:color=0xE0B090:t=fill,"
         "drawbox=x=85:y=30:w=100:h=20:color=white:t=fill",
         "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=44100",
         "-t", "10", "-c:v", "libx264", "-preset", "ultrafast",
         "-c:a", "aac", "-shortest", str(p)], check=True)
    return p


# the face finder's box for that head, on the 1080x1920 picture
PRESSER_FACE = (340, 180, 400, 600)
CAP_TOP = 120


def _frame(path: Path, t: float):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(path),
         "-frames:v", "1", "-vf", "scale=270:480", "-f", "rawvideo",
         "-pix_fmt", "rgb24", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(480, 270, 3).astype(int)


def _cap_rows(img) -> int:
    """Rows of the white cap visible in a frame (it is 20 rows tall at
    270x480, more when zoomed in on)."""
    white = (img[:150].min(axis=2) > 200).sum(axis=1)   # not our text
    return int((white > 30).sum())


class APunchInKeepsTheFaceInFrame(unittest.TestCase):
    def _plan(self):
        return moves.plan({"moves": [{"move": "whoa", "at": 8.0}]}, 20.0)

    def test_a_hit_is_aimed_at_the_face_and_holds_all_of_it(self):
        p = self._plan()
        said = moves.aim(p, lambda a, b: (340, 180, 740, 780), 1080, 1920)
        x, y, w, h = moves.window(p["hits"][0], 1080, 1920)
        room = moves.FACE_ROOM * 600
        self.assertLessEqual(x, 340 - room)
        self.assertGreaterEqual(x + w, 740 + room)
        self.assertLessEqual(y, max(0, 180 - room))
        self.assertGreaterEqual(y + h, 780 + room)
        self.assertGreater(moves.peak_of(p["hits"][0]), 0.2)   # still a hit
        self.assertIn("on the face", said[0])

    def test_the_old_zoom_cut_the_top_of_the_head_off(self):
        # 1.3x on the centre shows rows 221..1699 of 1920: the brow at 180
        # is out of frame
        k = {"move": "whoa", "at": 8.0}
        _x, y, _w, _h = moves.window(k, 1080, 1920)
        self.assertGreater(y, 180)

    def test_a_face_that_fills_the_frame_is_not_zoomed_through(self):
        p = self._plan()
        moves.aim(p, lambda a, b: (40, 200, 1040, 1500), 1080, 1920)
        k = p["hits"][0]
        self.assertEqual(moves.peak_of(k), 0.0)
        self.assertNotIn("zoompan", moves.camera(p, 1080, 1920))
        # its sound still lands
        _frag, files = moves.audio_graph(p, "0:a", 1, 20.0, "a")
        self.assertTrue(files)

    def test_two_people_are_both_kept(self):
        p = self._plan()
        moves.aim(p, lambda a, b: (80, 300, 1000, 700), 1080, 1920)
        x, _y, w, _h = moves.window(p["hits"][0], 1080, 1920)
        self.assertLessEqual(x, 80)
        self.assertGreaterEqual(x + w, 1000)

    def test_with_no_subject_measured_the_zoom_is_small_and_centred(self):
        p = self._plan()
        said = moves.aim(p, lambda a, b: None, 1080, 1920)
        k = p["hits"][0]
        self.assertLessEqual(moves.peak_of(k), moves.BLIND_PEAK)
        self.assertNotIn("focus", k)
        self.assertIn("no subject measured", said[0])

    def test_a_probe_that_fails_never_breaks_the_plan(self):
        p = self._plan()

        def boom(a, b):
            raise RuntimeError("no frame")
        moves.aim(p, boom, 1080, 1920)
        self.assertLessEqual(moves.peak_of(p["hits"][0]), moves.BLIND_PEAK)

    def test_the_subject_is_every_face_on_screen_at_that_second(self):
        seen = iter([[(300, 200, 200, 200)], [(360, 220, 200, 200),
                                              (700, 240, 180, 180),
                                              (20, 20, 40, 40)], []])
        with tempfile.TemporaryDirectory() as td:
            src = _clip(Path(td))
            with mock.patch.object(clip_edit, "_faces",
                                   side_effect=lambda img: next(seen)):
                box = clip_edit.subject_box(src, PICTURE, 1.0, 2.0)
            # the lean and the second person are in it; the speck is not
            self.assertEqual(box, (300, 200, 880, 420))
            with mock.patch.object(clip_edit, "_faces", return_value=[]):
                self.assertIsNone(clip_edit.subject_box(src, PICTURE, 1, 2))
                self.assertEqual(
                    clip_edit.subject_box(src, PICTURE, 1, 2, head=True)[:2],
                    clip_edit.PRESUMED_HEAD[:2])

    def test_the_push_holds_its_focus_still(self):
        # it grew from the top-left corner: a mark at the centre of the
        # frame slid right and down as it pushed in
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "dot.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                 "color=c=black:s=270x480:r=30:d=6,"
                 "drawbox=x=125:y=230:w=20:h=20:color=white:t=fill",
                 "-c:v", "libx264", "-preset", "ultrafast", str(src)],
                check=True)
            p = moves.plan({"push": True}, 9.0)
            out = Path(td) / "o.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(src),
                 "-filter_complex",
                 f"[0:v]{moves.camera(p, 270, 480)}[vout]",
                 "-map", "[vout]", "-c:v", "libx264", "-preset",
                 "ultrafast", str(out)], check=True)
            img = _frame(out, 4.4)
            ys, xs = np.nonzero(img.min(axis=2) > 200)
            self.assertGreater(len(xs), 300)
            self.assertLess(abs(xs.mean() - 134.5), 2.0, xs.mean())
            self.assertLess(abs(ys.mean() - 239.5), 2.0, ys.mean())

    def test_the_real_edit_keeps_the_head_in_frame_at_the_punch_in(self):
        # the whole editor, as the sports channel calls it: a talking head
        # high in the frame, a punch-in on the line
        words = [{"w": w, "s": 1.0 + i, "e": 1.5 + i} for i, w in
                 enumerate("No we lost to Atlanta last week".split())]
        with tempfile.TemporaryDirectory() as td:
            src = _presser(Path(td))
            out = Path(td) / "o.mp4"
            with mock.patch.object(clip_edit, "_opening_guard",
                                   side_effect=lambda r, a, b: (a, 0.0)), \
                    mock.patch.object(clip_edit, "_closing_guard",
                                      side_effect=lambda r, a, b: (b, 0.0)), \
                    mock.patch.object(
                        shot_plan, "build", side_effect=lambda *a, **k: (
                            None, {"layout": "closeup", "reason": "test"})), \
                    mock.patch.object(clip_edit, "_faces",
                                      return_value=[PRESSER_FACE]):
                led = clip_edit.edit(
                    src, out, credit="r/nfl", hook="He said it",
                    words=[dict(w) for w in words],
                    direct={"cut": {"start": 0.0, "end": 9.5},
                            "push": True, "music": False,
                            "moves": [{"move": "whoa", "at": 6.0}]})
                self.assertEqual(led["render_level"], "full",
                                 led.get("render_fallback"))
                self.assertEqual(led["moves"], ["push@0", "whoa@6.0"])
                self.assertTrue(any("on the face" in a for a in led["aim"]),
                                led["aim"])
                before, at = _frame(out, 5.5), _frame(out, 6.6)
            # the punch-in happened...
            self.assertGreater(np.abs(before - at).mean(), 4.0)
            # ...and the cap on his head is still all there, and bigger
            self.assertGreaterEqual(_cap_rows(before), 18)
            self.assertGreater(_cap_rows(at), _cap_rows(before))
            # the line is not on him
            self.assertFalse(_on_a_face(led["line_y"], [PRESSER_FACE], 110),
                             led["line_spot"])

    def test_the_judges_top_is_not_forced_in_the_real_edit(self):
        words = [{"w": w, "s": 1.0 + i, "e": 1.5 + i} for i, w in
                 enumerate("No we lost to Atlanta last week".split())]
        with tempfile.TemporaryDirectory() as td:
            src = _presser(Path(td))
            with mock.patch.object(clip_edit, "_opening_guard",
                                   side_effect=lambda r, a, b: (a, 0.0)), \
                    mock.patch.object(clip_edit, "_closing_guard",
                                      side_effect=lambda r, a, b: (b, 0.0)), \
                    mock.patch.object(
                        shot_plan, "build", side_effect=lambda *a, **k: (
                            None, {"layout": "closeup", "reason": "test"})), \
                    mock.patch.object(clip_edit, "_faces",
                                      return_value=[PRESSER_FACE]):
                led = clip_edit.edit(
                    src, Path(td) / "o.mp4", credit="r/nfl",
                    hook="He said it", words=[dict(w) for w in words],
                    direct={"cut": {"start": 0.0, "end": 9.5},
                            "line": "top", "music": False})
        self.assertNotIn(led["line_y"], (cl.TOP_Y, cl.UPPER_Y),
                         led["line_spot"])
        self.assertFalse(_on_a_face(led["line_y"], [PRESSER_FACE], 110),
                         led["line_spot"])
        self.assertIn("the judge asked", led["line_spot"]["why"])


def _events(ass: Path) -> list:
    out = []
    for ln in ass.read_text().splitlines():
        if ln.startswith("Dialogue: 1,"):
            _, s, e, _style, text = ln.split(",", 4)

            def sec(v):
                h, m, x = v.split(":")
                return int(h) * 3600 + int(m) * 60 + float(x)
            out.append((sec(s), sec(e), text.split("}")[-1]))
    return out


class NoCaptionIsStuckOnScreen(unittest.TestCase):
    def _ass(self, words):
        with tempfile.TemporaryDirectory() as td:
            return _events(clip_edit.build_ass(words, "r/nfl", 30.0,
                                               Path(td) / "c.ass"))

    def test_a_word_stretched_over_a_crowd_does_not_hang(self):
        # "A stray word caption 'THE' hangs over the hook from 0.3 to 2.2"
        ev = self._ass([{"w": "The", "s": 0.2, "e": 9.0}])
        for s, e, _ in ev:
            self.assertLessEqual(e - s, clip_edit.CAPTION_HOLD_S + 0.01)

    def test_a_caption_holds_no_longer_than_its_words_take(self):
        ev = self._ass([{"w": "It", "s": 1.0, "e": 1.2},
                        {"w": "is", "s": 1.2, "e": 1.4},
                        {"w": "over", "s": 1.4, "e": 11.0},
                        {"w": "Wow.", "s": 20.0, "e": 20.4}])
        self.assertEqual(len(ev), 2)
        self.assertLessEqual(ev[0][1] - ev[0][0],
                             3 * clip_edit.CAPTION_WORD_S + 0.01)
        # a word said at its own speed keeps its time
        self.assertAlmostEqual(ev[1][1] - ev[1][0], 0.4, places=1)

    def test_three_words_in_a_crowd_are_not_speech(self):
        self.assertEqual(clip_edit.said_words(
            [{"w": "The", "s": 0.3, "e": 0.6}]), [])
        self.assertEqual(clip_edit.said_words(None), [])
        talk = [{"w": w, "s": float(i), "e": i + 0.4}
                for i, w in enumerate("No we lost to Atlanta".split())]
        self.assertEqual(clip_edit.said_words(talk), talk)
        # the stretched word goes, the sentence around it stays
        noise = talk + [{"w": "the", "s": 6.0, "e": 14.0}]
        self.assertEqual(clip_edit.said_words(noise), talk)

    def test_the_real_edit_burns_no_caption_for_one_stray_word(self):
        seen = {}
        real = clip_edit.build_ass

        def spy(words, *a, **k):
            seen.setdefault("words", []).append(list(words))
            return real(words, *a, **k)
        with tempfile.TemporaryDirectory() as td:
            src = _clip(Path(td), sound=True)
            with mock.patch.object(clip_edit, "_opening_guard",
                                   side_effect=lambda r, a, b: (a, 0.0)), \
                    mock.patch.object(clip_edit, "_closing_guard",
                                      side_effect=lambda r, a, b: (b, 0.0)), \
                    mock.patch.object(clip_edit, "build_ass",
                                      side_effect=spy):
                led = clip_edit.edit(
                    src, Path(td) / "o.mp4", credit="r/nfl",
                    hook="Deion hugs Shedeur", start=0.0, end=DUR,
                    words=[{"w": "The", "s": 0.3, "e": 3.8}])
        self.assertEqual(led["render_level"], "full")
        self.assertTrue(seen["words"])
        self.assertTrue(all(w == [] for w in seen["words"]), seen)


def _an(sw=1280, sh=720, dur=6.0):
    return {"sw": sw, "sh": sh, "dur": dur, "ts": [0.5 * i for i in range(12)],
            "dets": [], "cuts": [], "subjects": [],
            "col_energy": [1.0] * sw}


class AShotIsASquareOnABlurOnlyWhenItHasToBe(unittest.TestCase):
    def _framed(self, answer):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(shot_relevance, "enabled",
                                  return_value=True), \
                mock.patch.object(shot_plan, "_column_frame",
                                  side_effect=lambda v, t, sw, sh, out: out), \
                mock.patch.object(shot_relevance, "frame_shots",
                                  return_value={0: answer}):
            return shot_plan.framed(_an(), Path(td) / "v.mp4", Path(td))

    def test_the_framers_columns_are_kept_beside_whole(self):
        got = shot_relevance.framing(
            {"shots": [{"index": 0, "first": 3, "last": 6, "whole": True,
                        "why": "Jordan's head, torso and the mic"}]}, [0])
        self.assertEqual(got[0]["cols"], (3, 6))
        self.assertTrue(got[0]["whole"])
        # a "whole" with no columns, or with nonsense, is still whole
        got = shot_relevance.framing(
            {"shots": [{"index": 0, "whole": True},
                       {"index": 1, "first": 9, "last": 2, "whole": True}]},
            [0, 1])
        self.assertEqual((got[0], got[1]), ({"whole": True, "why": ""},
                                            {"whole": True, "why": ""}))

    def test_one_man_at_a_microphone_is_a_tall_window_not_a_square(self):
        out = self._framed({"whole": True, "cols": (3, 6),
                            "why": "Jordan's head, torso and the mic"})
        w, h, x, _y = out[0]["crop"]
        self.assertAlmostEqual(w / h, 3 / 4, places=2)
        # his columns are inside it
        self.assertLessEqual(x, 3 * 128)
        self.assertGreaterEqual(x + w, 7 * 128)
        self.assertIn("overruled", out[0]["why"])

    def test_a_play_across_the_frame_is_still_shown_whole(self):
        out = self._framed({"whole": True, "cols": (1, 8),
                            "why": "the play runs sideline to sideline"})
        self.assertIsNone(out[0]["crop"])
        out = self._framed({"whole": True, "why": "a crowd"})
        self.assertIsNone(out[0]["crop"])


if __name__ == "__main__":
    unittest.main()
