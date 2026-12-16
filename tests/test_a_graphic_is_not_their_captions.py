"""A graphic where our words go is not somebody's captions.

2026-12-16, sample run 49828434709: Paul George, De'Aaron Fox, Joe
Mazzulla, Yaxel Lendeborg and Dan Hurley, five real interviews with a name
bar, a ticker or a sponsor wall in the picture and no caption on any of
them, were refused for good as "someone else's edit". The editor had found
text where our word captions pop, taken our words off (right), and written
that down as the footage captioning itself (wrong). The read of the words
on screen while they are said (`clip_edit.own_captions`) had said no, 0 of
8 frames, on every one.
"""
import ast
import inspect
import sys
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from third_capture import clip_edit  # noqa: E402


def _edit():
    return ast.parse(textwrap.dedent(inspect.getsource(clip_edit.edit)))


def _assigned(tree, name):
    """Every value `name` is assigned in the function, as source."""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in n.targets):
            out.append(ast.unparse(n.value))
    return out


class AGraphicIsNotTheirCaptions(unittest.TestCase):
    def test_only_a_read_or_a_repair_says_the_footage_captions_itself(self):
        got = _assigned(_edit(), "own_subs")
        self.assertTrue(any("own_captions(cut, words)" in g for g in got))
        # the one other way: a repair the judge asked to drop our words on
        self.assertLessEqual(got.count("True"), 1, got)
        for n in ast.walk(_edit()):
            if isinstance(n, ast.If) and "_speech_taken" in ast.unparse(n.test):
                body = "\n".join(ast.unparse(b) for b in n.body)
                self.assertNotIn("own_subs = True", body)
                self.assertIn("band_taken = True", body)
                break
        else:
            self.fail("the editor no longer reads the speech band")

    def test_a_taken_band_still_takes_our_words_off(self):
        src = ast.unparse(_edit())
        self.assertIn("build_ass([], credit, dur", src)
        self.assertIn("not (own_subs or band_taken)", src)
        self.assertIn("ALT_Y if own_subs or band_taken", src)

    def test_the_ledger_says_which_it_was(self):
        src = ast.unparse(_edit())
        self.assertIn("ledger_ae['own_captions'] = own_subs", src)
        self.assertIn("ledger_ae['band_taken'] = band_taken", src)

    def test_the_run_refuses_captions_not_a_taken_band(self):
        import run_sports as rs
        self.assertEqual(rs.someone_elses_edit(
            {"own_captions": False, "band_taken": True}), "")
        self.assertTrue(rs.someone_elses_edit({"own_captions": True}))

    def test_a_cut_with_a_taken_band_is_still_voiced(self):
        # the take is held back only from a cut the run will refuse
        for n in ast.walk(_edit()):
            if isinstance(n, ast.Call) and \
                    ast.unparse(n.func) == "take_mod.voice":
                kw = {k.arg: ast.unparse(k.value) for k in n.keywords}
                self.assertIn("own_subs", kw["captioned"])
                self.assertNotIn("band_taken", kw["captioned"])
                return
        self.fail("the editor no longer voices the take")


if __name__ == "__main__":
    unittest.main()
