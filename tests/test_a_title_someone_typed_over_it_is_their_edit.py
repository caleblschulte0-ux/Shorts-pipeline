"""A post with another creator's title box burned into every frame is
their edit, and it is refused before the author and the render (the
judge, 2026-12-21: "a reupload of another account's finished edit, with
their caption box burned into every frame", after two renders)."""
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "scripts"))

from third_capture import clip_edit  # noqa: E402

TITLE = ["from", "open", "tryout", "nba", "debut"]


def _box(frames):
    return clip_edit.title_box(Path("x.mp4"), read=lambda k: frames[k],
                               grab=lambda k: k)


def test_one_sentence_there_the_whole_video_is_a_title_box():
    frames = [[TITLE + ["the"], ["espn"]] for _ in range(8)]
    assert set(_box(frames)) >= set(TITLE)


def test_it_survives_a_frame_or_two_the_reader_misses():
    frames = [[TITLE] for _ in range(8)]
    frames[3] = [["wizards"]]
    assert _box(frames)


def test_a_lower_third_that_changes_is_not_one():
    frames = [[["lebron", "james", "lakers", "forward"]] for _ in range(3)]
    frames += [[["magic", "playoff", "series", "odds"]] for _ in range(5)]
    assert _box(frames) == []


def test_a_wall_of_sponsor_logos_is_not_one():
    # the same words in every frame, but each its own block
    frames = [[["toyota"], ["lakers"], ["delta"], ["bibigo"], ["crypto"]]
              for _ in range(8)]
    assert _box(frames) == []


def test_a_short_logo_bar_is_not_one():
    frames = [[["monday", "night", "football"]] for _ in range(8)]
    assert _box(frames) == []


def test_frames_that_cannot_be_read_say_nothing():
    def read(k):
        raise OSError("no frame")
    assert clip_edit.title_box(Path("x.mp4"), read=read,
                               grab=lambda k: k) == []


def test_only_the_top_of_the_picture_is_read():
    assert clip_edit.TITLE_TOP <= 0.6


def test_the_post_is_refused_before_the_author_and_a_clean_original_too():
    import sports_samples as ss
    assert "clip_edit.title_box(" in inspect.getsource(ss.their_edit)
    assert "clip_edit.title_box(" in inspect.getsource(ss.clean_source)


def test_a_white_outlined_title_is_read_from_its_white_pixels():
    """Measured 2026-12-21 on a white, outlined line over footage: read as
    it is, nothing; read from its white pixels alone, every word."""
    plain = [[["espn"]] for _ in range(8)]
    whites = [[TITLE] for _ in range(8)]
    got = clip_edit.title_box(
        Path("x.mp4"), grab=lambda k: k,
        read=lambda f: whites[f[1]] if isinstance(f, tuple) else plain[f],
        white=lambda k: ("white", k))
    assert set(got) >= set(TITLE)


def test_the_real_reader_reads_both():
    src = inspect.getsource(clip_edit.title_box)
    assert "white = white or _white_only" in src
