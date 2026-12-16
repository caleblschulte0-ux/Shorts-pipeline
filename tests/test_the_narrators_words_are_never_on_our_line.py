"""The narrator's words are never printed across our own line.

2026-12-16, a Donovan Mitchell cut: the line went to the upper third and
the narrator's words, moved off a taken speech band, landed on it — "the
hook line is printed over by the word captions for the first two seconds".
"""
import ast
import inspect
import unittest

from third_capture import caption_line as cl
from third_capture import clip_edit as ce
from third_capture import take


def clear(y, line_y, line_h):
    y = cl.SPEECH_Y if y is None else y
    return (y + take.CAPTION_SIZE <= line_y
            or y - take.CAPTION_SIZE >= line_y + line_h)


class NeverOnOurLine(unittest.TestCase):
    def test_every_zone_and_height_is_clear(self):
        for _, line_y in cl.ZONES:
            for line_h in (90, 170, 260):
                for taken in (False, True):
                    y = ce.take_y(taken, line_y, line_h)
                    self.assertTrue(clear(y, line_y, line_h),
                                    (taken, line_y, line_h, y))

    def test_the_case_that_shipped(self):
        # the line at UPPER_Y, two lines tall; the old answer was ALT_Y
        self.assertFalse(clear(take.ALT_Y, cl.UPPER_Y, 170))
        self.assertTrue(clear(ce.take_y(True, cl.UPPER_Y, 170),
                              cl.UPPER_Y, 170))

    def test_nothing_moves_when_nothing_is_in_the_way(self):
        self.assertIsNone(ce.take_y(False, cl.LINE_Y, 170))
        self.assertIsNone(ce.take_y(False, None, 0))
        self.assertEqual(ce.take_y(True, cl.LINE_Y, 170), take.ALT_Y)

    def test_the_editor_asks(self):
        tree = ast.parse(inspect.getsource(ce.edit))
        ys = [k.value for n in ast.walk(tree) if isinstance(n, ast.Call)
              for k in n.keywords if k.arg == "y"
              and "ALT_Y" in ast.dump(k.value)]
        self.assertEqual(ys, [], "a take placed without take_y")
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                 and getattr(n.func, "id", "") == "take_y"]
        self.assertGreaterEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
