"""A captioned re-edit is still refused, and its CLEAN ORIGINAL is cut.

2026-12-16: 7 of a posting run's 14 skipped Baller Bro posts were refused
as "someone else's edit: the footage already carries burned-in captions"
(a Jordan interview, Spoelstra and Bryce Young press conferences, a
Canales sideline highlight). The refusal is right and stays. What is new:
`funnel/clean_source.py` looks for the uncaptioned original, uses one only
when its transcript PROVES it is the same moment, and holds it to every
check the post had to pass; none found, the refusal is exactly as before.

    python -m unittest tests.test_a_captioned_re_edit_is_cut_from_its_clean_original -v
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.append(str(REPO / "scripts"))      # APPEND, never insert at 0

from funnel import clean_source as cs  # noqa: E402
from funnel import find_footage, hot_clips  # noqa: E402
import run_sports as rs  # noqa: E402
import sports_samples as ss  # noqa: E402


def words(text: str, at: float = 0.0, step: float = 0.4) -> list[dict]:
    return [{"w": w, "s": round(at + i * step, 2),
             "e": round(at + i * step + 0.3, 2)}
            for i, w in enumerate(text.split())]


SAID = ("I told the guys in the locker room that nobody is coming to save "
        "us and we have to go out there and take it ourselves every night")
BEFORE = ("thanks everybody for coming first question in the back go ahead "
          "yeah so about the injury report we will know more tomorrow morning")
AFTER = ("next question please coach what did you think of the bench "
         "tonight they gave us good minutes and that is all for today")


def presser(at: float = 0.0) -> list[dict]:
    """A press conference that holds SAID in its middle."""
    out = words(BEFORE, at)
    out += words(SAID, out[-1]["e"] + 0.5)
    out += words(AFTER, out[-1]["e"] + 0.5)
    return out


class TheSameMomentIsProvenByItsWords(unittest.TestCase):
    def test_the_posts_words_in_order_say_where_the_moment_is(self):
        cand = presser()
        m = cs.locate(words(SAID), cand)
        self.assertIsNotNone(m)
        first = next(w for w in cand if w["w"] == "I")
        last = [w for w in cand if w["w"] == "night"][-1]
        self.assertAlmostEqual(m["start"], first["s"], places=2)
        self.assertAlmostEqual(m["end"], last["e"], places=2)
        self.assertGreaterEqual(m["run"], cs.RUN)
        self.assertGreaterEqual(m["share"], cs.SHARE)

    def test_punctuation_case_and_a_misheard_word_do_not_hide_it(self):
        post = words(SAID.upper().replace("LOCKER", "LOCKER,")
                     .replace("SAVE", "SAFE"))
        self.assertIsNotNone(cs.locate(post, presser()))

    def test_another_video_about_the_same_man_is_not_the_moment(self):
        other = words("coach was asked about the trade deadline and said "
                      "the front office handles that he just coaches the "
                      "team he has and he likes this group a lot " * 3)
        self.assertIsNone(cs.locate(words(SAID), other))

    def test_the_same_words_out_of_order_are_not_the_moment(self):
        shuffled = SAID.split()
        shuffled = shuffled[::2] + shuffled[1::2]
        self.assertIsNone(cs.locate(words(SAID), words(" ".join(shuffled))))

    def test_a_short_shared_phrase_proves_nothing(self):
        cand = words(BEFORE + " nobody is coming to save us " + AFTER)
        self.assertIsNone(cs.locate(words(SAID), cand))

    def test_a_long_run_alone_is_not_enough_without_the_rest(self):
        # the first nine words match; the other two thirds of the post
        # are nowhere in the candidate
        head = " ".join(SAID.split()[:9])
        self.assertIsNone(cs.locate(words(SAID), words(
            BEFORE + " " + head + " " + AFTER)))

    def test_too_few_words_to_prove_anything(self):
        self.assertIsNone(cs.locate(words("what a play"), presser()))
        self.assertIsNone(cs.locate([], presser()))
        self.assertIsNone(cs.locate(words(SAID), []))

    def test_the_cut_keeps_a_lead_in_and_a_tail_inside_the_video(self):
        start, secs = cs.window({"start": 40.0, "end": 70.0}, 300.0)
        self.assertAlmostEqual(start, 40.0 - cs.LEAD_S)
        self.assertAlmostEqual(start + secs, 70.0 + cs.TAIL_S)
        start, secs = cs.window({"start": 3.0, "end": 28.0}, 30.0)
        self.assertEqual(start, 0.0)
        self.assertAlmostEqual(start + secs, 30.0)
        # never longer than the caller's longest source, moment kept whole
        start, secs = cs.window({"start": 100.0, "end": 275.0}, 900.0,
                                max_s=180)
        self.assertLessEqual(secs, 180.0)
        self.assertLessEqual(start, 100.0)
        self.assertGreaterEqual(start + secs, 275.0)


class TheSearch(unittest.TestCase):
    def test_the_title_is_searched_without_its_tag(self):
        qs = cs.queries("[Highlight] Erik Spoelstra press conference on "
                        "the loss", "Erik Spoelstra")
        self.assertTrue(qs[0].startswith("Erik Spoelstra press conference"))
        self.assertIn("Erik Spoelstra press conference", qs)
        self.assertEqual(cs.queries("", ""), [])

    def test_the_posts_own_address_and_edits_are_never_candidates(self):
        hits = [{"url": "u/post", "title": "Spo presser", "channel": "a"},
                {"url": "u/edit", "title": "Spo funny EDIT", "channel": "b"},
                {"url": "u/comp", "title": "Best of compilation",
                 "channel": "c"},
                {"url": "u/short", "title": "Spo goes off #shorts",
                 "channel": "d"},
                {"url": "u/real", "title": "Spoelstra postgame",
                 "channel": "Miami HEAT"}]
        with mock.patch.object(hot_clips, "youtube",
                               lambda q, **k: list(hits)):
            got = cs.candidates("Spo presser", "Erik Spoelstra",
                                avoid=["u/post", None])
        self.assertEqual([g["url"] for g in got], ["u/real"])

    def test_no_more_than_a_handful(self):
        hits = [{"url": f"u/{i}", "title": f"video {i}", "channel": ""}
                for i in range(30)]
        with mock.patch.object(hot_clips, "youtube",
                               lambda q, **k: list(hits)):
            self.assertEqual(len(cs.candidates("t", "w")), cs.CANDIDATES)


class Finding(unittest.TestCase):
    """`find` with the network, the downloads and ffmpeg mocked."""

    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, True)
        self.hits = [{"url": "https://yt/a", "title": "Full presser",
                      "channel": "Team"}]
        self.transcripts = {}
        self.downloaded = []

    def run_find(self, *, fit=None, portrait=False, picture="",
                 download=None, post=None, budget_s=cs.BUDGET_S):
        def dl(url, out):
            self.downloaded.append(url)
            Path(out).write_bytes(b"x")
            return Path(out)

        def cut(video, start, secs, out):
            Path(out).write_bytes(b"x")
            return Path(out)
        with mock.patch.object(hot_clips, "youtube",
                               lambda q, **k: list(self.hits)), \
                mock.patch.object(find_footage, "download", download or dl), \
                mock.patch.object(find_footage, "portrait",
                                  lambda p: portrait), \
                mock.patch.object(find_footage, "picture_problem",
                                  lambda p: picture), \
                mock.patch.object(find_footage, "_seconds", lambda p: 600.0), \
                mock.patch.object(find_footage, "PARALLEL", 1), \
                mock.patch.object(cs, "cut", cut):
            return cs.find(
                "Spo presser", "Erik Spoelstra",
                words(SAID) if post is None else post, self.work,
                transcribe=lambda p: self.transcripts.get(
                    Path(p).name, presser(at=60.0)),
                fit=fit, avoid=[], max_s=180, budget_s=budget_s)

    def test_a_proven_original_becomes_the_posts_video(self):
        got = self.run_find(fit=lambda info: "")
        self.assertIsNotNone(got)
        self.assertTrue(Path(got["path"]).exists())
        self.assertEqual(got["title"], "Spo presser")
        o = got["original"]
        self.assertEqual((o["url"], o["channel"]), ("https://yt/a", "Team"))
        moment = cs.locate(words(SAID), presser(at=60.0))
        self.assertAlmostEqual(o["start"], moment["start"] - cs.LEAD_S,
                               places=1)
        self.assertAlmostEqual(o["end"], moment["end"] + cs.TAIL_S, places=1)

    def test_a_candidate_that_is_not_the_moment_is_not_used(self):
        self.transcripts = None

        class Other(dict):
            def get(self, k, d=None):
                return words("a completely different video about nothing "
                             "the post says at all whatsoever " * 4)
        self.transcripts = Other()
        self.assertIsNone(self.run_find(fit=lambda info: ""))

    def test_a_candidate_with_captions_is_refused(self):
        asked = []

        def fit(info):
            asked.append(info["path"])
            return ss.THEIR_EDIT
        self.assertIsNone(self.run_find(fit=fit))
        self.assertEqual(len(asked), 1)

    def test_the_next_candidate_is_tried_when_one_is_refused(self):
        self.hits = [{"url": "https://yt/a", "title": "Captioned presser",
                      "channel": "Fan"},
                     {"url": "https://yt/b", "title": "Full presser",
                      "channel": "Team"}]
        seen = []

        def fit(info):
            seen.append(info["original"]["url"])
            return ss.THEIR_EDIT if len(seen) == 1 else ""
        got = self.run_find(fit=fit)
        self.assertEqual(got["original"]["url"], "https://yt/b")

    def test_a_phone_edit_or_a_letterboxed_picture_is_refused(self):
        self.assertIsNone(self.run_find(fit=lambda i: "", portrait=True))
        self.assertIsNone(self.run_find(fit=lambda i: "",
                                        picture="letterboxed"))

    def test_nothing_found_nothing_downloaded_nothing_raised(self):
        self.hits = []
        self.assertIsNone(self.run_find(fit=lambda i: ""))
        self.assertEqual(self.downloaded, [])

    def test_a_post_with_too_few_words_is_never_searched(self):
        self.assertIsNone(self.run_find(post=words("oh my"),
                                        fit=lambda i: ""))
        self.assertEqual(self.downloaded, [])

    def test_a_failed_download_and_a_crash_leave_the_refusal(self):
        self.assertIsNone(self.run_find(download=lambda u, o: None))

        def boom(info):
            raise RuntimeError("whisper fell over")
        self.assertIsNone(self.run_find(fit=boom))

    def test_out_of_time_starts_no_candidate(self):
        self.assertIsNone(self.run_find(fit=lambda i: "", budget_s=-1))

    def test_every_outcome_says_so_in_one_source_line(self):
        import contextlib
        import io
        for kw, want in (({"fit": lambda i: ""}, "clean original for"),
                         ({"fit": lambda i: ss.THEIR_EDIT},
                          "no clean original for")):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.run_find(**kw)
            lines = [ln for ln in buf.getvalue().splitlines()
                     if ln.startswith("[source]")]
            self.assertEqual(len(lines), 1, buf.getvalue())
            self.assertIn(want, lines[0])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "ffmpeg not installed")
class TheCutKeepsItsSound(unittest.TestCase):
    def test_picture_and_sound_for_the_seconds_asked(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        src = d / "src.mp4"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
             "testsrc=size=320x180:rate=15:duration=8", "-f", "lavfi", "-i",
             "sine=frequency=440:duration=8", "-shortest", "-pix_fmt",
             "yuv420p", str(src)], check=True, timeout=120)
        out = cs.cut(src, 2.0, 4.0, d / "cut.mp4")
        self.assertIsNotNone(out)
        self.assertTrue(ss._sound_and_picture(out))
        self.assertAlmostEqual(find_footage._seconds(out), 4.0, delta=0.5)
        self.assertIsNone(cs.cut(d / "missing.mp4", 0, 1, d / "no.mp4"))


class TheChannelsOwnChecksHoldTheOriginal(unittest.TestCase):
    """`sports_samples.clean_source`: the candidate passes what the post
    had to, and the caption check strictly."""

    def fit_of(self, **patches):
        caught = {}

        def find(title, who, post_words, work, **kw):
            caught.update(kw, title=title, who=who)
            return None
        with mock.patch.object(cs, "find", find), \
                mock.patch.object(ss.clip_edit, "transcribe_words",
                                  lambda p: words(SAID)):
            ss.clean_source({"post_title": "T", "who": "W", "url": "u",
                             "media": "m", "permalink": "p"},
                            {"path": "post.mp4"}, Path("."))
        return caught

    def check(self, *, unfit="", short="", lang="", caps=False):
        fit = self.fit_of()["fit"]

        def own(p, w):
            if isinstance(caps, Exception):
                raise caps
            return caps
        with mock.patch.object(ss, "unfit", lambda i: unfit), \
                mock.patch.object(ss, "too_short", lambda i: short), \
                mock.patch.object(ss, "not_english", lambda i: lang), \
                mock.patch.object(ss.clip_edit, "transcribe_words",
                                  lambda p: words(SAID)), \
                mock.patch.object(ss.clip_edit, "own_captions", own):
            return fit({"path": "cand.mp4"})

    def test_a_clean_candidate_passes(self):
        self.assertEqual(self.check(), "")

    def test_a_candidate_with_burned_in_captions_is_their_edit_too(self):
        self.assertEqual(self.check(caps=True), ss.THEIR_EDIT)

    def test_a_candidate_whose_captions_cannot_be_read_is_not_used(self):
        self.assertTrue(self.check(caps=RuntimeError("no ocr"))
                        .startswith("unread"))

    def test_no_sound_too_short_and_not_english_refuse_it(self):
        self.assertEqual(self.check(unfit="no sound"), "no sound")
        self.assertEqual(self.check(short="too short"), "too short")
        self.assertEqual(self.check(lang="not English"), "not English")

    def test_the_posts_own_addresses_are_avoided_and_its_length_capped(self):
        kw = self.fit_of()
        self.assertEqual(set(kw["avoid"]), {"u", "m", "p"})
        self.assertEqual(kw["max_s"], ss.MAX_SOURCE_S)
        self.assertTrue(callable(kw["transcribe"]))

    def test_found_it_is_recorded_on_the_post(self):
        c = {"post_title": "T", "who": "W", "url": "u"}
        got = {"path": "x.mp4", "title": "T",
               "original": {"url": "https://yt/a", "channel": "Team"}}
        with mock.patch.object(cs, "find", lambda *a, **k: got), \
                mock.patch.object(ss.clip_edit, "transcribe_words",
                                  lambda p: words(SAID)):
            self.assertIs(ss.clean_source(c, {"path": "p.mp4"}, Path(".")),
                          got)
        self.assertEqual(c["original"]["url"], "https://yt/a")

    def test_no_candidate_or_a_crash_leaves_the_post_as_it_was(self):
        c = {"post_title": "T", "who": "W", "url": "u"}
        with mock.patch.object(cs, "find", lambda *a, **k: None), \
                mock.patch.object(ss.clip_edit, "transcribe_words",
                                  lambda p: words(SAID)):
            self.assertIsNone(ss.clean_source(c, {"path": "p"}, Path(".")))

        def boom(p):
            raise RuntimeError("whisper")
        with mock.patch.object(ss.clip_edit, "transcribe_words", boom):
            self.assertIsNone(ss.clean_source(c, {"path": "p"}, Path(".")))
        self.assertNotIn("original", c)


class TheRun(unittest.TestCase):
    def main_src(self) -> str:
        src = (REPO / "scripts" / "run_sports.py").read_text()
        return src[src.index("def main()"):]

    def test_only_a_post_refused_as_their_edit_is_looked_up(self):
        main = self.main_src()
        self.assertIn("if short == ss.THEIR_EDIT:", main)
        self.assertEqual(main.count("ss.clean_source("), 1)
        self.assertLess(main.index("ss.their_edit(info)"),
                        main.index("if short == ss.THEIR_EDIT:"))
        self.assertLess(main.index("if short == ss.THEIR_EDIT:"),
                        main.index("ss.clean_source("))
        self.assertLess(main.index("ss.clean_source("),
                        main.index("ss.make(c, info, mp4)"))

    def test_with_no_original_the_refusal_is_the_same_skip_as_before(self):
        main = self.main_src()
        block = main[main.index("if short == ss.THEIR_EDIT:"):
                     main.index("slug = re.sub(")]
        # `short` is cleared only inside `if clean:`; the old skip follows
        self.assertIn("if clean:\n                info, short = clean, \"\"",
                      block)
        self.assertIn("if short:\n            row[\"skipped\"] = short\n"
                      "            continue", block)
        r = {}
        rs.note_refused(r, "k", ss.THEIR_EDIT)
        self.assertEqual(rs.never_again(r), {"k"})

    def test_the_render_still_refuses_an_edit_the_lookup_let_through(self):
        main = self.main_src()
        self.assertIn("someone_elses_edit(made.get(\"ledger\"))", main)
        self.assertEqual(rs.someone_elses_edit({"own_captions": True}),
                         ss.THEIR_EDIT)

    def test_the_reddit_post_stays_the_topic_and_the_original_is_named(self):
        c = {"sub": "nba", "post_title": "Spo presser",
             "permalink": "/r/nba/comments/abc/spo/",
             "url": "https://www.reddit.com/r/nba/comments/abc/spo/",
             "original": {"url": "https://www.youtube.com/watch?v=zzz",
                          "channel": "Miami HEAT"}}
        topic = rs.permalink_key(c)
        d = rs.description({"caption": "x"}, c)
        self.assertIn(f"Via r/nba: {topic}", d)
        self.assertIn("Footage: Miami HEAT: "
                      "https://www.youtube.com/watch?v=zzz", d)
        plain = rs.description({"caption": "x"},
                               {k: v for k, v in c.items()
                                if k != "original"})
        self.assertNotIn("Footage:", plain)
        main = self.main_src()
        self.assertIn('row["original"] = clean.get("original")', main)


if __name__ == "__main__":
    unittest.main()
