"""Every sports cut carries a hit ON its key line, and its first two
seconds are never dead.

The showrunner, 264 Baller Bro verdicts to 2026-12-15 (craft 1.5, pace
1.5, hook 2.1): "there are no zooms or sound hits on the reaction" (47
notes), "the hook is a static press-conference head with no motion" (60),
"the hook spends 0-2.2s on filler ('WE ARE,', 'YOU...')". The kit existed
(`third_capture/moves.py`); the sports path never required it, never
re-timed it after the cut moved, and never moved the opening picture.
Everything here runs offline; the renders are ffmpeg on a lavfi source.
"""
import shutil
import subprocess
from pathlib import Path

import inspect
import tempfile
import unittest

from third_capture import emphasis, moves


def _words(text, t0=0.0, step=0.4, said=0.3, gaps=None):
    """Word timestamps: one word every `step`; gaps={index: extra pause
    BEFORE that word}."""
    out, t = [], t0
    for i, w in enumerate(text.split()):
        t += (gaps or {}).get(i, 0.0)
        out.append({"w": w, "s": round(t, 2), "e": round(t + said, 2)})
        t += step
    return out


def _sentences(words):
    from scripts import sports_samples as ss
    return ss.sentences(words)


TALK = ("Look at what he did last week. He thinks nobody saw it. "
        "Once the contract is signed, I will take everything from him.")


# ------------------------------------------------------------- the hit --

def test_a_cut_with_no_move_gets_a_punch_in_on_its_payoff_line():
    words = _words(TALK, t0=2.0)
    edit = {"cut": {"start": 1.8, "end": words[-1]["e"] + 0.6}}
    emphasis.land(edit, words, 30.0, _sentences)
    hits = [m for m in edit["moves"] if m["move"] in emphasis.HITS]
    assert len(hits) == 1 and hits[0]["move"] == "zoom"
    # on a word, and that word is in the LAST line of the cut
    last = _sentences(words)[-1]
    assert hits[0]["at"] in [w["s"] for w in words]
    assert last["s"] <= hits[0]["at"] <= last["e"]
    # ...its last words: "take everything from him", not "Once the"
    assert hits[0]["at"] >= last["e"] - emphasis.KEY_S - 0.01


def test_a_one_word_reaction_after_the_line_is_not_the_payoff():
    words = _words(TALK + " Wow.", t0=2.0, gaps={21: 0.3})
    edit = {"cut": {"start": 1.8, "end": words[-1]["e"] + 1.5}}
    emphasis.land(edit, words, 30.0, _sentences)
    line = _sentences(words)[-2]
    assert line["s"] <= edit["moves"][0]["at"] <= line["e"]


def test_the_authors_second_is_moved_onto_the_word():
    words = _words(TALK, t0=2.0)
    key = next(w for w in words if w["w"] == "take")
    edit = {"cut": {"start": 1.8, "end": words[-1]["e"] + 1.5},
            "moves": [{"move": "whoa", "at": key["s"] + 0.12}]}
    emphasis.land(edit, words, 30.0, _sentences)
    assert edit["moves"] == [{"move": "whoa", "at": key["s"]}]


def test_a_hit_the_cut_no_longer_plays_is_replaced_not_misplaced():
    """The author names its seconds before the cut is chosen. `moves.plan`
    CLAMPS a hit past the cut's end to a second before the end, so it
    landed on nothing; one before the cut was dropped and the cut went
    out with no hit at all."""
    words = _words(TALK, t0=2.0)
    hi = words[-1]["e"] + 0.6
    edit = {"cut": {"start": 1.8, "end": hi},
            "moves": [{"move": "whoa", "at": 0.4},
                      {"move": "zoom", "at": hi + 6.0},
                      {"move": "hype", "at": 3.0}]}
    emphasis.land(edit, words, 40.0, _sentences)
    hits = [m for m in edit["moves"] if m["move"] in emphasis.HITS]
    assert [m.get("placed") for m in hits] == ["payoff"]
    assert {"move": "hype", "at": 3.0} in edit["moves"]   # a bed is kept
    # and it survives the renderer's own plan, on the same word
    lo = edit["cut"]["start"]
    p = moves.plan(edit, hi - lo, offset=lo)
    assert [(h["move"], h["at"]) for h in p["hits"]] == \
        [("zoom", round(hits[0]["at"] - lo, 2))]


def test_a_cut_with_no_words_gets_no_invented_payoff():
    edit = {"cut": {"start": 0.0, "end": 20.0}}
    emphasis.land(edit, [], 20.0, _sentences)
    assert "moves" not in edit


def test_every_hit_name_resolves_in_the_kit():
    """A name looked up with a silent default is a capability that does
    not exist."""
    assert set(emphasis.HITS) == moves.HITS
    for name in emphasis.HITS:
        assert name in moves._SHAPE
        p = moves.plan({"moves": [{"move": name, "at": 4.0}]}, 12.0)
        assert p["hits"] == [{"move": name, "at": 4.0}]
        assert "zoompan" in moves.camera(p, 1080, 1920)


# --------------------------------------------------------- the opening --

def test_filler_and_a_false_start_come_off_the_front():
    words = _words("Um, so, we are, We're going to take everything from "
                   "him tonight and he knows it.", t0=1.0, gaps={4: 0.7})
    start = emphasis.strong_start(words, 0.9, 12.0)
    first = next(w for w in words if w["w"] == "We're")
    assert first["s"] - 0.2 <= start < first["s"]
    # nothing said before it is inside the cut any more
    assert all(w["e"] <= start for w in words[:4])


def test_a_trailed_off_word_comes_off_the_front():
    words = _words("You… You have no idea what he told me after the game.",
                   t0=0.5, gaps={1: 1.4})
    start = emphasis.strong_start(words, 0.4, 9.0)
    assert words[0]["e"] <= start < words[1]["s"]


def test_a_strong_opening_is_left_alone():
    for text, gaps in (
            ("Michael Jordan, The greatest ever, told me to quit.", {2: 0.8}),
            ("So what happened was he walked right up to me.", None),
            ("We are, going to win this whole thing tonight.", {2: 0.7}),
            ("No, no, no, that is not what I said at all.", None),
            ("He thinks nobody saw what he did last week.", None)):
        words = _words(text, t0=1.0, gaps=gaps)
        assert emphasis.strong_start(words, 0.9, 12.0) == 0.9, text


def test_the_trim_never_breaks_the_length_floor_or_runs_away():
    words = _words("Um, we are going to take everything from him tonight.",
                   t0=1.0)
    hi = words[-1]["e"] + 0.5
    assert emphasis.strong_start(words, 0.9, hi, floor=hi - 0.9) == 0.9
    assert emphasis.strong_start(words, 0.9, hi) > 0.9
    late = _words("We are going to take everything from him tonight.",
                  t0=9.0)
    # dead air on a talking cut is trimmed, but not past MAX_TRIM_S
    assert emphasis.strong_start(late, 5.0, 20.0, talking=True) > 8.0
    assert emphasis.strong_start(late, 1.0, 20.0, talking=True) == 1.0
    # a cut that is not talk opens on its picture: left alone
    assert emphasis.strong_start(late, 5.0, 20.0, talking=False) == 5.0


def test_open_strong_moves_the_cut_and_what_was_timed_inside_the_trim():
    words = _words("Um, so, He thinks nobody saw what he did last week.",
                   t0=1.0)
    edit = {"cut": {"start": 0.9, "end": 12.0},
            "broll": [{"who": "x", "at": 1.1}, {"who": "y", "at": 6.0}]}
    emphasis.open_strong(edit, words, 12.0)
    lo = edit["cut"]["start"]
    assert words[1]["e"] <= lo < words[2]["s"]
    assert edit["cut"]["end"] == 12.0            # the end is never moved
    assert edit["broll"][0]["at"] >= lo and edit["broll"][1]["at"] == 6.0


def test_the_talking_head_pushes_in_from_frame_one():
    assert moves.plan({}, 20.0)["push"] is None
    assert moves.plan({"push": "face"}, 20.0)["push"] is None  # unresolved
    p = moves.plan({"push": True}, 20.0)
    assert p["push"]["at"] == 0.0
    assert moves.summary(p) == ["push@0"]
    cam = moves.camera(p, 1080, 1920)
    # (it was `crop=1080:1920`: that crop never centred, the push grew
    # from the top-left corner; the scaled picture is now laid back over
    # the frame on its focus — tests/test_our_line_is_never_on_a_face...)
    assert "eval=frame" in cam and "overlay" in cam
    assert "zoompan" not in cam          # a camera, not a hit
    assert "setpts" not in cam           # and never a speed change
    both = moves.plan({"push": True,
                       "moves": [{"move": "zoom", "at": 9.0}]}, 20.0)
    assert moves.camera(both, 1080, 1920).index("eval=frame") < \
        moves.camera(both, 1080, 1920).index("zoompan")
    assert moves.plan({"push": True}, 4.0)["push"] is None   # too short


# ------------------------------------------------- the real sports path --

def _make(monkeypatch, tmp_path, author_edit, words, dur, talk):
    """`sports_samples.make` with every brain, download and render stubbed;
    returns the `direct` the renderer was handed."""
    from scripts import sports_samples as ss
    from shared import setup_splice
    seen = {}
    monkeypatch.setattr(ss.clip_edit, "transcribe_words", lambda raw: words)
    monkeypatch.setattr(ss, "_dur", lambda raw: dur)
    monkeypatch.setattr(ss.author, "author_package",
                        lambda *a, **k: {"title": "T", "hook": "H",
                                         "edit": dict(author_edit)})
    monkeypatch.setattr(ss, "_brain", lambda *a, **k: None)
    monkeypatch.setattr(setup_splice, "splice",
                        lambda title, raw, w, d, e, *a, **k: (raw, w, d, e))

    def broll(c, w, d, edit, *a, **k):
        edit["_talking"] = talk
        return edit
    monkeypatch.setattr(ss, "broll", broll)
    monkeypatch.setattr(ss, "end_card", lambda raw, edit, work: edit)

    def edit(raw, out, **kw):
        seen.update(kw["direct"])
        return {"duration": dur, "moves": []}
    monkeypatch.setattr(ss.clip_edit, "edit", edit)
    ss.make({"who": "Josh Hokit", "post_title": "Hokit on the contract",
             "upvotes": 900, "sub": "MMA"},
            {"path": str(tmp_path / "raw.mp4")}, tmp_path / "out.mp4")
    return seen


def test_the_sports_path_gives_every_cut_its_hit_and_a_live_opening(
        monkeypatch, tmp_path):
    words = _words("Um, so, " + TALK, t0=1.0, step=0.9, said=0.6)
    dur = words[-1]["e"] + 2.0
    direct = _make(monkeypatch, tmp_path,
                   {"complete": True, "cut": {"start": 0.8, "end": dur},
                    "moves": []}, words, dur, talk=True)
    hits = [m for m in direct.get("moves") or []
            if m["move"] in emphasis.HITS]
    assert len(hits) == 1, "a sports cut went to the renderer with no hit"
    last = _sentences(words)[-1]
    assert last["s"] <= hits[0]["at"] <= last["e"]
    assert direct["push"] is True
    look = next(w for w in words if w["w"] == "Look")
    assert words[1]["e"] <= direct["cut"]["start"] < look["s"]
    # and the renderer's plan keeps all of it
    lo, hi = direct["cut"]["start"], direct["cut"]["end"]
    p = moves.plan(direct, hi - lo, offset=lo)
    assert p["push"] and len(p["hits"]) == 1


def test_when_nobody_said_it_is_a_talking_head_the_shot_plan_decides(
        monkeypatch, tmp_path):
    words = _words(TALK, t0=1.0, step=0.9, said=0.6)
    dur = words[-1]["e"] + 2.0
    direct = _make(monkeypatch, tmp_path,
                   {"complete": True, "cut": {"start": 0.8, "end": dur}},
                   words, dur, talk=None)
    assert direct["push"] == "face"
    assert set(moves.FACE_LAYOUTS) == {"closeup", "two_shot"}


def test_the_author_is_asked_for_the_hit_and_the_cut_for_a_strong_first_line():
    from scripts import sports_samples as ss
    assert "EVERY cut gets its HIT" in ss.SPORTS_BRIEF
    assert "'whoa'" in ss.SPORTS_BRIEF and "on the word" in ss.SPORTS_BRIEF
    assert "Never a throat-clear" in ss.THOUGHT_SYSTEM


# ------------------------------------------------------------ rendered --

def _frame(mp4, t):
    import numpy as np
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(mp4),
         "-frames:v", "1", "-vf", "scale=108:192,format=gray",
         "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).astype(float)


def test_the_renderer_moves_a_static_talking_head_from_the_first_frame(
        tmp_path, monkeypatch):
    """The real `clip_edit.edit` on a picture that never moves (a podium
    shot, to the encoder): with the push the first second and a half
    already differ; the punch-in still lands on its second; without the
    push the opening is the same frame held."""
    if shutil.which("ffmpeg") is None:
        raise unittest.SkipTest("no ffmpeg")
    import numpy as np
    from third_capture import clip_edit, shot_plan
    src = tmp_path / "still.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
         "smptebars=s=640x360:r=30:d=9,drawgrid=w=40:h=40:t=2:c=white",
         "-f", "lavfi", "-i", "sine=f=300:r=44100:d=9", "-t", "9",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2",
         str(src)], check=True)
    # no frozen-tail trim: a lavfi still is "frozen" from end to end
    monkeypatch.setattr(clip_edit, "_closing_guard",
                        lambda raw, t0, t1: (t1, 0.0))
    monkeypatch.setattr(clip_edit, "_opening_guard",
                        lambda raw, t0, t1: (t0, 0.0))
    layout = {"v": "closeup"}
    monkeypatch.setattr(
        shot_plan, "build",
        lambda *a, **k: (None, {"layout": layout["v"], "reason": "test"}))
    words = [{"w": w, "s": 1.0 + i, "e": 1.6 + i}
             for i, w in enumerate("I will take everything from him".split())]

    def render(name, push):
        out = tmp_path / name
        led = clip_edit.edit(
            src, out, credit="r/nfl", hook="He said it",
            words=[dict(w) for w in words],
            direct={"cut": {"start": 0.0, "end": 8.5}, "push": push,
                    "moves": [{"move": "zoom", "at": 6.0}], "music": False})
        return out, led

    out, led = render("face.mp4", "face")
    assert led["render_level"] == "full", led.get("render_fallback")
    assert led["moves"] == ["push@0", "zoom@6.0"]
    opening = np.abs(_frame(out, 0.1) - _frame(out, 1.5)).mean()
    assert opening > 3.0, "the opening picture is not moving"
    assert np.abs(_frame(out, 5.7) - _frame(out, 6.5)).mean() > 8.0

    layout["v"] = "wide"                 # not a face: no push asked for
    out2, led2 = render("wide.mp4", "face")
    assert led2["moves"] == ["zoom@6.0"]
    assert np.abs(_frame(out2, 0.1) - _frame(out2, 1.5)).mean() < 1.0
    assert np.abs(_frame(out2, 5.7) - _frame(out2, 6.5)).mean() > 8.0


# The suite runs under `unittest discover`, which collects no module-level
# function and has no pytest to import: for a day none of the tests above
# ran in CI and the import alone turned the suite red. Each one is run
# here with the two fixtures it may ask for; pytest still collects the
# functions themselves.
class _Patch:
    def __init__(self):
        self._undo = []

    def setattr(self, obj, name, value):
        self._undo.append((obj, name, getattr(obj, name)))
        setattr(obj, name, value)

    def undo(self):
        for obj, name, old in reversed(self._undo):
            setattr(obj, name, old)


def _case(fn):
    def run(self):
        want = inspect.signature(fn).parameters
        patch = _Patch()
        with tempfile.TemporaryDirectory() as td:
            kw = {}
            if "tmp_path" in want:
                kw["tmp_path"] = Path(td)
            if "monkeypatch" in want:
                kw["monkeypatch"] = patch
            try:
                fn(**kw)
            finally:
                patch.undo()
    run.__doc__ = fn.__doc__
    return run


class TheHitLandsOnTheLine(unittest.TestCase):
    __test__ = False            # pytest runs the functions themselves


for _name, _fn in list(globals().items()):
    if _name.startswith("test_") and inspect.isfunction(_fn):
        setattr(TheHitLandsOnTheLine, _name, _case(_fn))
