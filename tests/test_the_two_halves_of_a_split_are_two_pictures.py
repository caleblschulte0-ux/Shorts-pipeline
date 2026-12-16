"""A split's two halves are two pictures, never one picture twice.

2026-12-16: a Donovan Mitchell presser and a Dan Hurley presser were each
stacked on themselves (the judge: "use one full-frame angle of the presser
instead of the duplicated stack"). Each half was the full height of the
source and 9:8 wide, so two faces close together were both in both halves.
"""
import unittest

from third_capture import shot_plan as sp


def sub(cx, cy, h, talk=1.0):
    s = sp.Subject(cx=cx, cy=cy, n=10, hs=[h] * 10, xs=[cx] * 10, talk=talk)
    s.presence = 1.0
    return s


def holds(box, s):
    w, h, x, y = box
    return x < s.cx < x + w


class TwoHalvesTwoPictures(unittest.TestCase):
    def test_far_apart_faces_keep_the_full_height_split(self):
        a, b = sub(300, 500, 260), sub(1620, 500, 260)
        boxes = sp.split_boxes(1920, 1080, [a, b])
        self.assertEqual([bx[1] for bx in boxes], [1080, 1080])
        self.assertFalse(holds(boxes[0], b) or holds(boxes[1], a))

    def test_close_faces_get_a_half_each_with_one_face_in_it(self):
        # the old halves: 1215 wide, both faces in both
        a, b = sub(600, 420, 200), sub(1250, 480, 200)
        boxes = sp.split_boxes(1920, 1080, [a, b])
        self.assertIsNotNone(boxes)
        self.assertTrue(holds(boxes[0], a) and holds(boxes[1], b))
        self.assertFalse(holds(boxes[0], b) or holds(boxes[1], a))
        for w, h, x, y in boxes:
            self.assertAlmostEqual(w / h, 1080 / 960, delta=0.02)
            self.assertTrue(0 <= x and x + w <= 1920 and 0 <= y and y + h <= 1080)

    def test_faces_too_close_for_two_pictures_are_not_split(self):
        a, b = sub(800, 400, 330), sub(1130, 430, 330)
        self.assertIsNone(sp.split_boxes(1920, 1080, [a, b]))

    def test_the_plan_gives_the_leader_the_frame_instead(self):
        a, b = sub(800, 400, 330, talk=9.0), sub(1130, 430, 330, talk=1.0)
        shots = sp.plan({"sw": 1920, "sh": 1080}, "split", [a, b], "why")
        self.assertEqual([s.mode for s in shots], ["closeup"])
        self.assertEqual(shots[0].subjects, [a])
        w, h, x, y = shots[0].crop
        self.assertTrue(x < a.cx < x + w)

    def test_the_render_cuts_the_boxes_it_was_planned_with(self):
        import inspect
        src = inspect.getsource(sp._render_split)
        self.assertIn("split_boxes(", src)
        self.assertNotIn(":0,", src)       # no fixed full-height crop


if __name__ == "__main__":
    unittest.main()
