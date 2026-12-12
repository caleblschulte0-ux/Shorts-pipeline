"""2026-12-10/11 Baller Bro titles went out as "Justin Tucker'S: Justin
Tucker Misses..." and "Penei Sewell Suffers: Penei Sewell Goes Down...":
the person's name came back possessive or with a verb on it, so the
title that already named them got the name again in front."""
from third_capture.author import anchor_streamer


def test_a_possessive_name_is_not_prefixed():
    t = "Justin Tucker Misses Wide Right In His Chiefs Debut"
    assert anchor_streamer(t, "Justin Tucker's") == t


def test_a_name_with_a_verb_on_it_is_not_prefixed():
    t = "Penei Sewell Goes Down In Pain"
    assert anchor_streamer(t, "Penei Sewell Suffers") == t


def test_a_title_without_the_name_still_gets_it():
    assert anchor_streamer("Fans Go Wild", "Tom Brady") == \
        "Tom Brady: Fans Go Wild"
