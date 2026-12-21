"""Our line and our word captions never sit on the source's own graphics.

The judge, ten days of Baller Bro (2026-12-15), 95 notes of a thousand:
"our hook line is printed over the broadcast scoreboard, which hides the
clock the story is about", "our line sits straight on top of the
broadcast's 'HARRISON BUTKER' lower-third and the KC logo bar", "two
caption layers are stacked across his face, and our line covers his mouth
and chin", "word captions are garbled or double-drawn ... stacked on
another caption", "make sure only one word caption is on screen at a time
in the hook".

Why the old check let them through (`clip_edit.line_spot`):

  * it only knew WORDS tesseract trusts (3+ letters, two of them). A
    scorebug is "KC 21  BUF 17  2:13" on a plate, a logo bar is a logo:
    nothing to read, so the band was "free";
  * with no tesseract it checked nothing at all;
  * a band was taken only when a THIRD of the frames showed text, so a
    lower third up for a few seconds never counted;
  * `edit` never told it when people talk, so every sample could land in
    a pause, where a source's captions are down;
  * text in the bottom third moved the line and left our word captions
    stacked on the source's (the branch that dropped them could not run);
  * a source's captions that are not our English transcript in white
    (subtitles, another creator's commentary) were never looked for;
  * and nothing looked for a face;
  * two word captions were up at once whenever a short one's 0.35s floor
    ran past the start of the next: both pop at the same spot.

Every picture here is synthetic: a moving picture with a scorebug or a bar
DRAWN on it, and no tesseract (the sandbox has none), so what moves the
line is the measurement of what never moves.
"""
import ast
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from third_capture import caption_line as cl
from third_capture import clip_edit

PICTURE = "[0:v]scale=1080:1920[vout]"
DUR = 4.0


def _plate(y: int, x: int = 140, w: int = 800, h: int = 110) -> str:
    """A broadcast plate at (x, y) on the 1080x1920 picture: a dark box, a
    team-colour block, a white rule and the cells of a score."""
    k = 4                                   # the clip is made at 270x480
    x, y, w, h = x // k, y // k, w // k, h // k
    cells = "".join(
        f",drawbox=x={x + 6 + i * (w // 8)}:y={y + 5}:w={w // 16}:"
        f"h={h - 10}:color=white:t=fill" for i in range(8))
    return (f",drawbox=x={x}:y={y}:w={w}:h={h}:color=black:t=fill"
            f",drawbox=x={x}:y={y}:w={w // 5}:h={h}:color=red:t=fill"
            f"{cells}")


def _clip(d: Path, drawn: str = "", name: str = "src.mp4",
          sound: bool = False) -> Path:
    """A picture that MOVES (a zoom into the mandelbrot set), with `drawn`
    burned on top of it."""
    p = d / name
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
           f"mandelbrot=s=270x480:r=10:end_scale=0.05,format=yuv420p{drawn}"]
    if sound:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=330:sample_rate=44100"]
    cmd += ["-t", str(DUR), "-c:v", "libx264", "-preset", "ultrafast"]
    if sound:
        cmd += ["-c:a", "aac", "-shortest"]
    subprocess.run(cmd + [str(p)], check=True)
    return p


def _spot(drawn: str = "", ocr=None, faces=None, **kw):
    """line_spot on a synthetic picture, with NO tesseract unless `ocr`
    is given (then it answers per crop file name)."""
    with tempfile.TemporaryDirectory() as td:
        src = _clip(Path(td), drawn)
        which = mock.patch("shutil.which",
                           return_value="/usr/bin/x" if ocr else None)
        read = mock.patch.object(clip_edit, "_ocr_words",
                                 side_effect=ocr or (lambda img: []))
        seen = mock.patch.object(clip_edit, "_faces",
                                 side_effect=faces or (lambda img: []))
        with which, read, seen:
            return clip_edit.line_spot(src, PICTURE, DUR, 100, **kw)


class TheLineLeavesAScorebug(unittest.TestCase):
    def test_a_clean_picture_keeps_the_bottom_third(self):
        # the Twitch look is the default: nothing measured, nothing moved
        y, why, taken = _spot(speech=True)
        self.assertEqual((y, taken), (cl.LINE_Y, False), why)
        self.assertLess(max(clip_edit.LAST_SPOT["graphic"].values()),
                        clip_edit.GRAPHIC_MIN / 2)

    def test_a_scorebug_in_the_bottom_third_moves_the_line_up(self):
        y, why = _spot(_plate(cl.LINE_Y))
        self.assertEqual(y, cl.TOP_Y, why)
        self.assertIn("never moves", why)

    def test_a_logo_bar_on_top_as_well_sends_it_to_the_other_upper_zone(self):
        y, why = _spot(_plate(cl.LINE_Y) + _plate(cl.TOP_Y - 20, h=150))
        self.assertEqual(y, cl.UPPER_Y, why)

    def test_with_every_zone_taken_it_takes_the_least_covered(self):
        y, why = _spot(_plate(cl.LINE_Y, h=140)
                       + _plate(cl.TOP_Y - 20, h=150)
                       + _plate(cl.UPPER_Y + 30, h=44))
        self.assertEqual(y, cl.UPPER_Y, why)
        self.assertIn("every zone is taken", why)

    def test_a_locked_off_camera_is_not_a_graphic(self):
        # a press conference: the shirt, the mic and the backdrop never
        # move either. Nothing stands out, the line stays, the words stay.
        with tempfile.TemporaryDirectory() as td, \
                mock.patch("shutil.which", return_value=None), \
                mock.patch.object(clip_edit, "_faces", return_value=[]):
            p = Path(td) / "still.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                 "smptebars=s=270x480:r=10,format=yuv420p"
                 + "".join(_plate(y) for y in range(40, 1900, 150)),
                 "-t", str(DUR), "-c:v", "libx264", "-preset", "ultrafast",
                 str(p)], check=True)
            y, why, taken = clip_edit.line_spot(p, PICTURE, DUR, 100,
                                                speech=True)
        self.assertEqual((y, taken), (cl.LINE_Y, False), why)
        self.assertGreater(clip_edit.LAST_SPOT["still_frame"],
                           clip_edit.GRAPHIC_MIN)

    def test_a_corner_bug_the_line_never_reaches_is_not_a_collision(self):
        bug = _plate(cl.LINE_Y, x=900, w=160)
        self.assertEqual(_spot(bug, line_w=520)[0], cl.LINE_Y)
        # ...but a line drawn the whole width would hit it
        self.assertEqual(_spot(bug)[0], cl.TOP_Y)

    def test_a_scorebug_where_the_words_pop_drops_the_words(self):
        y, why, taken = _spot(_plate(cl.SPEECH_Y - 50), speech=True)
        self.assertTrue(taken, why)
        self.assertGreaterEqual(clip_edit.LAST_SPOT["graphic"]["speech"],
                                clip_edit.GRAPHIC_MIN)

    def test_the_picture_is_measured_after_the_crop(self):
        # the plate is in the source's bottom third, and the crop the
        # edit shows cuts it away: nothing to avoid
        crop = "[0:v]crop=iw:ih/2:0:0,scale=1080:1920[vout]"
        with tempfile.TemporaryDirectory() as td, \
                mock.patch("shutil.which", return_value=None), \
                mock.patch.object(clip_edit, "_faces", return_value=[]):
            src = _clip(Path(td), _plate(cl.LINE_Y))
            self.assertEqual(
                clip_edit.line_spot(src, crop, DUR, 100)[0], cl.LINE_Y)


class StaticGraphics(unittest.TestCase):
    def test_what_never_moves_is_a_graphic_and_what_moves_is_not(self):
        import numpy as np
        rng = np.random.default_rng(7)
        frames = []
        for _ in range(8):
            f = rng.integers(0, 255, (120, 68)).astype("uint8")
            f[90:100, 10:58] = 0
            f[92:98, 14:54:4] = 255          # the same cells every frame
            frames.append(f)
        got = clip_edit.static_graphics(
            frames, {"plate": (10, 90, 58, 100), "picture": (10, 20, 58, 60)})
        self.assertGreater(got["plate"], 0.3)
        self.assertLess(got["picture"], clip_edit.GRAPHIC_MIN)

    def test_too_few_frames_say_nothing(self):
        import numpy as np
        f = np.zeros((40, 40), "uint8")
        f[10:20, 10:20] = 255
        self.assertEqual(clip_edit.static_graphics(
            [f] * (clip_edit.GRAPHIC_FRAMES - 1), {"a": (0, 0, 40, 40)}),
            {"a": 0.0})


def _by_frame(band: str, frames, words=("harrison", "butker", "kicker")):
    """An OCR that reads `words` in `band` in the given sampled frames."""
    def ocr(img):
        m = re.match(r"p(\d+)_(\w+)$", Path(img).stem)
        k, name = int(m.group(1)), m.group(2)
        if name != band or k not in frames:
            return ["ee"]
        w = words(k) if callable(words) else words
        return list(w)
    return ocr


class TextThatComesAndGoes(unittest.TestCase):
    def test_a_lower_third_up_for_a_few_seconds_still_moves_the_line(self):
        # 2 of 12 frames: under the old one-third rule the band was free
        y, why = _spot(ocr=_by_frame("bottom", {4, 5}), samples=12)
        self.assertEqual(y, cl.TOP_Y, why)

    def test_one_stray_read_moves_nothing(self):
        self.assertEqual(_spot(ocr=_by_frame("bottom", {4}), samples=12)[0],
                         cl.LINE_Y)

    def test_the_cut_is_read_while_people_talk_and_across_all_of_it(self):
        times = clip_edit._spot_times(30.0, 8, [10.0, 10.4, 11.0, 11.5])
        self.assertTrue(any(10.0 < t < 12.0 for t in times))
        self.assertLess(min(times), 3.0)
        self.assertGreater(max(times), 27.0)
        self.assertEqual(times, sorted(times))


class NoCaptionsOnASourceThatCaptionsItself(unittest.TestCase):
    def test_words_that_change_mid_frame_are_the_sources_captions(self):
        # French subtitles, another creator's commentary: not our
        # transcript, so own_captions never matched them
        said = ["thought about the", "get the whistle", "nature does not",
                "these two guys", "pour cette ville", "welcome to texas",
                "talking about", "west coast offense"]
        ocr = _by_frame("middle", set(range(8)),
                        words=lambda k: said[k].split())
        y, why, taken = _spot(ocr=ocr, speech=True)
        self.assertTrue(taken, why)
        self.assertEqual(y, cl.LINE_Y)
        self.assertEqual(clip_edit.LAST_SPOT["captioned"], ["middle"])

    def test_a_sponsor_wall_read_badly_is_one_sign_not_captions(self):
        # Bucky Irving, 2026-12-21: a hand-held close-up in front of a
        # sponsor wall, read a little differently in every frame
        wall = ["adventhealth", "advent health", "dventhealth ad",
                "adventheal th", "health advent", "adventhealth",
                "tadventhealth", "adven health"]
        ocr = _by_frame("middle", set(range(8)),
                        words=lambda k: wall[k].split())
        y, why, taken = _spot(ocr=ocr, speech=True)
        self.assertFalse(taken, why)
        self.assertEqual(clip_edit.LAST_SPOT["captioned"], [])
        self.assertEqual(clip_edit.changing_words(
            [frozenset(w.split()) for w in wall]), 1)

    def test_captions_that_share_one_common_word_are_still_captions(self):
        reads = [frozenset(x.split()) for x in (
            "thought about the game", "talking about nothing here",
            "what about those three guys", "never about money")]
        self.assertEqual(clip_edit.changing_words(reads), 4)

    def test_a_sign_that_says_the_same_thing_all_video_is_not_captions(self):
        ocr = _by_frame("middle", set(range(8)), words=("gatorade", "zero"))
        self.assertFalse(_spot(ocr=ocr, speech=True)[2])

    def test_text_in_the_bottom_third_drops_our_words_too(self):
        # the line moves up; our words at SPEECH_Y would sit right on top
        # of the repost's own ("three text layers")
        y, why, taken = _spot(ocr=_by_frame("bottom", set(range(8))),
                              speech=True)
        self.assertEqual(y, cl.TOP_Y, why)
        self.assertTrue(taken)


class TheLineStaysOffFaces(unittest.TestCase):
    FACE_LOW = [(400, cl.LINE_Y - 150, 280, 280)]     # chin in the bottom zone
    FACE_HIGH = [(400, cl.TOP_Y - 120, 280, 280)]

    def test_a_face_where_the_line_goes_moves_the_line(self):
        y, why = _spot(faces=lambda img: self.FACE_LOW)
        self.assertEqual(y, cl.TOP_Y, why)
        self.assertIn("face", why)

    def test_it_does_not_move_onto_a_face_either(self):
        y, why = _spot(_plate(cl.LINE_Y), faces=lambda img: self.FACE_HIGH)
        self.assertEqual(y, cl.UPPER_Y, why)

    def test_a_forehead_is_not_a_mouth(self):
        # only the top of the head reaches the zone
        brow = [(400, cl.LINE_Y + 150, 280, 280)]
        self.assertEqual(_spot(faces=lambda img: brow)[0], cl.LINE_Y)

    def test_no_cv2_finds_no_faces_and_never_raises(self):
        self.assertEqual(clip_edit._faces(Path("nope.png")), [])


def _events(ass: Path) -> list[tuple]:
    def secs(ts):
        h, m, s = ts.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    out = []
    for ln in ass.read_text().splitlines():
        if ln.startswith("Dialogue: 1,"):
            _, a, b, _rest = ln.split(",", 3)
            out.append((secs(a), secs(b)))
    return out


class OneWordCaptionAtATime(unittest.TestCase):
    def _ass(self, words):
        with tempfile.TemporaryDirectory() as td:
            return _events(clip_edit.build_ass(words, "x", 10.0,
                                               Path(td) / "c.ass"))

    def _never_two(self, ev):
        self.assertTrue(ev)
        for (a0, a1), (b0, b1) in zip(ev, ev[1:]):
            self.assertLessEqual(a1, b0, f"{(a0, a1)} runs into {(b0, b1)}")
            self.assertLess(a0, a1)

    def test_quick_first_words_do_not_stack(self):
        # "HEY," is up 0.35s at least; "T." starts 0.1s after it
        self._never_two(self._ass([
            {"w": "Hey,", "s": 0.00, "e": 0.12},
            {"w": "T.", "s": 0.22, "e": 0.40},
            {"w": "All", "s": 0.50, "e": 0.62},
            {"w": "right.", "s": 0.62, "e": 0.90}]))

    def test_word_times_that_run_into_each_other_do_not_stack(self):
        self._never_two(self._ass([
            {"w": "He's", "s": 1.0, "e": 1.9},
            {"w": "had", "s": 1.2, "e": 2.2},
            {"w": "a.", "s": 1.4, "e": 2.4},
            {"w": "Cashman's", "s": 2.0, "e": 2.6},
            {"w": "time.", "s": 2.5, "e": 3.0}]))

    def test_words_spoken_apart_keep_their_times(self):
        ev = self._ass([{"w": "No.", "s": 1.0, "e": 1.5},
                        {"w": "Way.", "s": 3.0, "e": 3.6}])
        self.assertEqual(ev, [(1.0, 1.5), (3.0, 3.6)])


class Wired(unittest.TestCase):
    def test_every_zone_is_a_place_on_the_frame_clear_of_the_words(self):
        names = [n for n, _ in cl.ZONES]
        self.assertEqual(names[0], "bottom")         # the look comes first
        self.assertEqual(dict(cl.ZONES)["bottom"], cl.LINE_Y)
        self.assertEqual(len(set(names)), len(names))
        for name, y in cl.ZONES:
            self.assertTrue(0 < y < 1920 - 300, name)
            # never where our own word captions pop
            self.assertFalse(cl.SPEECH_Y - 120 < y < cl.SPEECH_Y + 120, name)
            if name != "bottom":
                self.assertLess(y + 300, cl.SPEECH_Y, name)

    def test_the_edit_measures_under_the_line_while_people_talk(self):
        tree = ast.parse(Path(clip_edit.__file__).read_text())
        edit = next(n for n in ast.walk(tree)
                    if isinstance(n, ast.FunctionDef) and n.name == "edit")
        call = next(n for n in ast.walk(edit) if isinstance(n, ast.Call)
                    and getattr(n.func, "id", "") == "line_spot")
        kws = {k.arg for k in call.keywords}
        self.assertLessEqual({"speech", "said_at", "line_w"}, kws)
        self.assertEqual(ast.unparse(call.args[1]), "plain_vf")

    def test_the_sports_edit_puts_the_line_off_a_drawn_scorebug(self):
        # the real render (scripts/sports_samples.make calls this edit):
        # a 9:16 post with a scorebug in the bottom third
        words = [{"w": "What", "s": 0.5, "e": 0.8},
                 {"w": "a", "s": 0.8, "e": 0.9},
                 {"w": "kick.", "s": 0.9, "e": 1.4},
                 {"w": "Unreal.", "s": 2.2, "e": 2.9}]
        with tempfile.TemporaryDirectory() as td:
            src = _clip(Path(td), _plate(cl.LINE_Y), sound=True)
            with mock.patch.object(clip_edit, "_opening_guard",
                                   side_effect=lambda r, a, b: (a, 0.0)), \
                    mock.patch.object(clip_edit, "_closing_guard",
                                      side_effect=lambda r, a, b: (b, 0.0)):
                led = clip_edit.edit(src, Path(td) / "o.mp4", credit="r/nfl",
                                     hook="Butker from 60 yards",
                                     start=0.0, end=DUR, words=list(words))
        self.assertEqual(led["line_y"], cl.TOP_Y, led.get("line_spot"))
        self.assertGreaterEqual(led["line_spot"]["graphic"]["bottom"],
                                clip_edit.GRAPHIC_MIN)

if __name__ == "__main__":
    unittest.main()
