"""More of a Baller Bro run's tries go to posts that can pass, and far
fewer die at download (2026-12-15).

What the refused ledger and the run logs showed:

- 35 posts refused for "download failed" alone: "yt-dlp refused
  https://www.reddit.com/r/..." on most Reddit posts (the fallback guessed
  v.redd.it file names, never read the post's own), on every Streamable,
  and on X posts whose mp4 was on disk when the meta line broke.
- A Reddit fallback that found the picture and not the sound handed back a
  SILENT file, and "no sound" is refused for good.
- 62 posts refused as "someone else's edit", each only after the author,
  the b-roll and the render had been spent on it.
- The picker, asked for thirty, returned eleven of 192 posts; it was told
  "at most 4 from one subreddit" whatever the run's caps were; r/nfl and
  r/nba, the channel's best leagues, got four tries a run.

Offline: every network answer is a recorded-shape fixture written here and
every media file is synthesized with ffmpeg lavfi.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from funnel import hot_clips, reddit_video, streamable
from scripts import run_sports as rs
from scripts import sports_samples as ss
from shared import channel_registry, sports_scope

REPO = Path(__file__).resolve().parents[1]

# --- recorded shapes ---------------------------------------------------------

RV = {"bitrate_kbps": 2400,
      "fallback_url": "https://v.redd.it/abc123xyz/CMAF_720.mp4?source=fallback",
      "has_audio": True, "height": 720, "width": 1280,
      "dash_url": "https://v.redd.it/abc123xyz/DASHPlaylist.mpd?a=1&amp;v=1&amp;f=sd",
      "hls_url": "https://v.redd.it/abc123xyz/HLSPlaylist.m3u8?a=1&amp;v=1&amp;f=sd",
      "duration": 42, "is_gif": False}
POST = {"title": "[Highlight] Star calls out another star", "ups": 900,
        "permalink": "/r/nfl/comments/1abcde/highlight_star/",
        "url": "https://v.redd.it/abc123xyz", "is_video": True,
        "secure_media": {"reddit_video": RV}, "media": {"reddit_video": RV}}
#: `<permalink>.json`: [the post's listing, the comments' listing]
PERMALINK_JSON = [{"kind": "Listing", "data": {"children": [
    {"kind": "t3", "data": POST}]}},
    {"kind": "Listing", "data": {"children": []}}]
#: PullPush / Arctic Shift: {"data": [post, ...]}
ARCHIVE_JSON = {"data": [POST]}
CROSSPOST = {"title": "x-post", "url": "https://v.redd.it/abc123xyz",
             "secure_media": None, "media": None,
             "crosspost_parent_list": [POST]}

STREAMABLE_JSON = {
    "status": 2, "title": "Bench clears", "percent": 100,
    "files": {
        "mp4": {"status": 2, "width": 1280, "height": 720, "bitrate": 2e6,
                "duration": 31.5, "framerate": 30,
                "url": "//cdn-cf-east.streamable.com/video/mp4/924uoe.mp4"
                       "?Expires=1&Signature=abc&Key-Pair-Id=K"},
        "mp4-mobile": {"status": 2, "width": 640, "height": 360,
                       "duration": 31.5,
                       "url": "https://cdn-cf-east.streamable.com/video/"
                              "mp4-mobile/924uoe.mp4?Expires=1"},
        "original": {"width": 3840, "height": 2160, "duration": 31.5,
                     "url": "https://evil.example.com/x.mov"}}}


def _clip(path: Path, sound: bool, secs: float = 2.0) -> Path:
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
           f"testsrc=size=160x90:rate=10:duration={secs}"]
    if sound:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}",
                "-c:a", "aac", "-shortest"]
    subprocess.run(cmd + ["-c:v", "libx264", "-pix_fmt", "yuv420p",
                          str(path)], check=True, timeout=120)
    return path


class Media(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = Path(tempfile.mkdtemp())
        cls.loud = _clip(cls.td / "loud.mp4", True)
        cls.mute = _clip(cls.td / "mute.mp4", False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.td, ignore_errors=True)

    def cdn(self, serves: dict):
        """A v.redd.it that serves `serves`: {a substring every input must
        match, in order: the file to hand back}. Records what was asked."""
        asked = []

        def fake(args):
            ins = [args[i + 1] for i, a in enumerate(args) if a == "-i"]
            asked.append(ins)
            for keys, src in serves.items():
                if len(keys) == len(ins) and all(k in u for k, u
                                                 in zip(keys, ins)):
                    shutil.copy(src, args[-1])
                    return True
            return False
        return fake, asked


# --- 1. downloads ------------------------------------------------------------

class ThePostSaysWhereItsVideoIs(unittest.TestCase):
    def test_every_shape_reddit_and_its_archives_answer_with(self):
        for shape in (POST, PERMALINK_JSON, ARCHIVE_JSON, CROSSPOST,
                      {"data": {"children": [{"data": POST}]}}):
            rec = reddit_video.record(shape)
            self.assertEqual(
                rec["fallback"],
                "https://v.redd.it/abc123xyz/CMAF_720.mp4?source=fallback")
            # &amp; is how a listing without raw_json=1 spells &
            self.assertEqual(rec["hls"], "https://v.redd.it/abc123xyz/"
                                         "HLSPlaylist.m3u8?a=1&v=1&f=sd")
            self.assertTrue(rec["dash"].endswith("DASHPlaylist.mpd?a=1&v=1&f=sd"))
            self.assertIs(rec["has_audio"], True)
            self.assertEqual(rec["seconds"], 42.0)

    def test_a_post_with_no_reddit_video_has_no_record(self):
        for shape in ({}, None, [], {"title": "a link", "media": None},
                      {"title": "yt", "media": {"oembed": {}}}):
            self.assertEqual(reddit_video.record(shape), {})

    def test_only_reddits_own_cdn_is_ever_handed_to_ffmpeg(self):
        bad = dict(RV, fallback_url="https://evil.example.com/DASH_720.mp4",
                   hls_url="file:///etc/passwd",
                   dash_url="https://v.redd.it.evil.com/a/DASHPlaylist.mpd")
        self.assertEqual(reddit_video.record(
            {"title": "t", "secure_media": {"reddit_video": bad}}), {})

    def test_the_sound_is_the_track_beside_the_picture(self):
        got = reddit_video.audio_for(RV["fallback_url"])
        self.assertEqual(got[0],
                         "https://v.redd.it/abc123xyz/CMAF_AUDIO_128.mp4")
        self.assertIn("https://v.redd.it/abc123xyz/DASH_AUDIO_128.mp4", got)
        old = reddit_video.audio_for("https://v.redd.it/q/DASH_480.mp4")
        self.assertEqual(old[0], "https://v.redd.it/q/DASH_AUDIO_128.mp4")
        self.assertEqual(reddit_video.audio_for(""), [])

    def test_the_record_is_asked_for_by_permalink_then_from_the_archives(self):
        asked = []

        def archive(url, headers):
            asked.append(url)
            if "pullpush" in url:
                return json.dumps(ARCHIVE_JSON).encode()
            raise OSError("slow down")
        # reddit.com answers
        rec = reddit_video.lookup(
            "https://www.reddit.com/r/nfl/comments/1abcde/highlight_star/",
            get=lambda path: PERMALINK_JSON, fetch_=archive)
        self.assertTrue(rec["fallback"])
        self.assertEqual(asked, [])
        # reddit.com refuses the runner: the archives, by the post's id
        rec = reddit_video.lookup("/r/nfl/comments/1abcde/highlight_star/",
                                  get=lambda path: None, fetch_=archive)
        self.assertTrue(rec["fallback"])
        self.assertTrue(all("ids=1abcde" in u for u in asked))
        self.assertEqual(len(asked), 2)
        self.assertEqual(reddit_video.lookup("https://x.com/a/status/1"), {})


class ARedditVideoIsReadFromItsOwnAddresses(Media):
    def test_picture_and_sound_are_muxed_from_the_posts_own_files(self):
        rec = reddit_video.record(POST)
        fake, asked = self.cdn({("CMAF_720.mp4", "CMAF_AUDIO_128.mp4"):
                                self.loud, ("CMAF_720.mp4",): self.mute})
        with mock.patch.object(reddit_video, "_ffmpeg", fake):
            got = reddit_video.fetch("https://v.redd.it/abc123xyz",
                                     self.td / "o1.mp4", rec=rec,
                                     want_audio=True)
        self.assertTrue(got and got["audio"])
        self.assertTrue(ss._sound_and_picture(Path(got["path"])))
        # the post's own playlist was asked first, then its own files
        self.assertEqual(asked[0], [rec["hls"]])
        self.assertIn([rec["fallback"],
                       "https://v.redd.it/abc123xyz/CMAF_AUDIO_128.mp4"],
                      asked)

    def test_a_file_with_no_sound_is_not_kept(self):
        # the old fallback handed back the picture alone, and "no sound"
        # is refused FOR GOOD: a post lost to one missing file name
        rec = reddit_video.record(POST)
        hls_mute = {("HLSPlaylist",): self.mute, ("CMAF_720.mp4",): self.mute}
        fake, _ = self.cdn(hls_mute)
        with mock.patch.object(reddit_video, "_ffmpeg", fake):
            got = reddit_video.fetch("https://v.redd.it/abc123xyz",
                                     self.td / "o2.mp4", rec=rec,
                                     want_audio=True)
        self.assertIsNone(got)
        self.assertFalse((self.td / "o2.mp4").exists())

    def test_a_video_the_post_says_is_silent_is_handed_back_as_it_is(self):
        rec = dict(reddit_video.record(POST), has_audio=False)
        fake, _ = self.cdn({("HLSPlaylist",): self.mute})
        with mock.patch.object(reddit_video, "_ffmpeg", fake):
            got = reddit_video.fetch("https://v.redd.it/abc123xyz",
                                     self.td / "o3.mp4", rec=rec,
                                     want_audio=True)
        self.assertTrue(got)
        self.assertFalse(got["audio"])

    def test_the_2024_file_names_are_guessed_when_no_record_came(self):
        fake, _ = self.cdn({("CMAF_480.mp4", "CMAF_AUDIO_64.mp4"): self.loud})
        with mock.patch.object(reddit_video, "_ffmpeg", fake):
            got = reddit_video.fetch("https://v.redd.it/abc123xyz",
                                     self.td / "o4.mp4", want_audio=True)
        self.assertTrue(got and got["audio"])

    def test_a_post_over_the_ceiling_is_never_fetched(self):
        fake, asked = self.cdn({})
        with mock.patch.object(reddit_video, "_ffmpeg", fake):
            got = reddit_video.fetch("https://v.redd.it/abc123xyz",
                                     self.td / "o5.mp4",
                                     rec=reddit_video.record(POST), max_s=30)
        self.assertIsNone(got)
        self.assertEqual(asked, [])

    def test_a_caller_that_needs_no_sound_still_gets_the_picture(self):
        # find_footage's b-roll: the old behaviour, unchanged
        fake, _ = self.cdn({("DASH_720.mp4",): self.mute})
        with mock.patch.object(reddit_video, "_ffmpeg", fake):
            got = reddit_video.fetch("https://v.redd.it/abc123xyz",
                                     self.td / "o6.mp4")
        self.assertTrue(got)


class AStreamableIsReadFromItsOwnApi(Media):
    def test_the_address_names_the_video(self):
        for u in ("https://streamable.com/924uoe",
                  "https://streamable.com/e/924uoe?autoplay=1",
                  "http://www.streamable.com/924uoe/"):
            self.assertEqual(streamable.video_id(u), "924uoe")
        self.assertIsNone(streamable.video_id("https://x.com/a/status/1"))

    def test_the_files_are_direct_https_on_streamables_hosts(self):
        got = streamable.files(STREAMABLE_JSON)
        self.assertEqual([f["height"] for f in got], [720, 360])
        self.assertTrue(got[0]["url"].startswith(
            "https://cdn-cf-east.streamable.com/video/mp4/924uoe.mp4?"))
        self.assertEqual(got[0]["seconds"], 31.5)
        for junk in (None, {}, {"files": None}, {"files": {"mp4": None}},
                     {"files": {"mp4": {"url": ""}}}, []):
            self.assertEqual(streamable.files(junk), [])

    def test_a_file_is_kept_only_with_picture_and_sound(self):
        saved = []

        def save(url, out, src=None):
            saved.append(url)
            shutil.copy(self.mute if "/mp4/" in url else self.loud, out)
            return True
        got = streamable.fetch("https://streamable.com/924uoe",
                               self.td / "s1.mp4",
                               api=lambda vid: STREAMABLE_JSON, save=save)
        # the 720 file came back silent, the mobile one has both
        self.assertEqual(len(saved), 2)
        self.assertTrue(got)
        self.assertTrue(ss._sound_and_picture(Path(got["path"])))
        self.assertEqual(got["title"], "Bench clears")

    def test_it_never_raises(self):
        def down(vid):
            raise OSError("403")
        self.assertIsNone(streamable.fetch("https://streamable.com/924uoe",
                                           self.td / "s2.mp4", api=down))
        self.assertIsNone(streamable.fetch(
            "https://streamable.com/924uoe", self.td / "s3.mp4",
            api=lambda v: STREAMABLE_JSON, save=lambda u, o: False))
        self.assertIsNone(streamable.fetch("https://x.com/a", self.td / "s"))

    def test_a_video_over_the_ceiling_is_not_downloaded(self):
        saved = []
        self.assertIsNone(streamable.fetch(
            "https://streamable.com/924uoe", self.td / "s4.mp4", max_s=20,
            api=lambda v: STREAMABLE_JSON,
            save=lambda u, o: saved.append(u) or True))
        self.assertEqual(saved, [])


class TheSportsFetchUsesThem(Media):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp(dir=self.td))

    def refused(self, kind=subprocess.CalledProcessError):
        def download(url, work, max_s=None):
            raise kind(1, "yt-dlp") if kind is subprocess.CalledProcessError \
                else kind("bad meta")
        return download

    def test_a_reddit_post_with_its_record_never_asks_reddit_dot_com(self):
        c = {"sub": "nfl", "post_title": "t", "platform": "reddit",
             "url": "https://www.reddit.com/r/nfl/comments/1abcde/t/",
             "permalink": "https://www.reddit.com/r/nfl/comments/1abcde/t/",
             "media": "https://v.redd.it/abc123xyz",
             "video": reddit_video.record(POST)}
        fake, _ = self.cdn({("HLSPlaylist",): self.loud})
        ytdlp = mock.Mock(side_effect=AssertionError("yt-dlp was asked"))
        with mock.patch.object(reddit_video, "_ffmpeg", fake), \
                mock.patch.object(ss.clip_edit, "download", ytdlp), \
                mock.patch.object(reddit_video, "lookup", ytdlp):
            info = ss.fetch(c, self.work)
        self.assertTrue(info)
        self.assertTrue(ss._sound_and_picture(Path(info["path"])))

    def test_a_reddit_post_with_no_record_has_it_looked_up(self):
        # the RSS route carries no media record, and a crosspost's own
        # address is not v.redd.it at all
        c = {"sub": "nfl", "post_title": "t", "platform": "reddit",
             "url": "https://www.reddit.com/r/nfl/comments/1abcde/t/",
             "permalink": "https://www.reddit.com/r/nfl/comments/1abcde/t/",
             "media": "https://www.reddit.com/r/nfl/comments/1abcde/t/"}
        fake, _ = self.cdn({("CMAF_720.mp4", "CMAF_AUDIO_128.mp4"):
                            self.loud})
        with mock.patch.object(reddit_video, "_ffmpeg", fake), \
                mock.patch.object(ss.clip_edit, "download", self.refused()), \
                mock.patch.object(reddit_video, "lookup",
                                  lambda p: reddit_video.record(POST)):
            info = ss.fetch(c, self.work)
        self.assertTrue(info)

    def test_a_reddit_file_with_no_sound_is_a_failed_download(self):
        # ...a strike that gets a second run, never "no sound" for good
        c = {"sub": "nfl", "post_title": "t", "url": "https://www.reddit.com"
             "/r/nfl/comments/1abcde/t/", "media": "https://v.redd.it/abc123xyz",
             "video": reddit_video.record(POST)}
        fake, _ = self.cdn({("HLSPlaylist",): self.mute,
                            ("CMAF_720.mp4",): self.mute,
                            ("DASH_720.mp4",): self.mute})
        with mock.patch.object(reddit_video, "_ffmpeg", fake), \
                mock.patch.object(ss.clip_edit, "download", self.refused()):
            self.assertIsNone(ss.fetch(c, self.work))

    def test_a_streamable_yt_dlp_refused_comes_from_the_api(self):
        c = {"sub": "nba", "post_title": "t", "platform": "streamable",
             "url": "https://streamable.com/924uoe",
             "media": "https://streamable.com/924uoe"}

        def from_api(url, out, **kw):
            shutil.copy(self.loud, out)
            return {"path": Path(out), "title": kw.get("title"), "url": url}
        with mock.patch.object(ss.clip_edit, "download", self.refused()), \
                mock.patch.object(streamable, "fetch", from_api):
            info = ss.fetch(c, self.work)
        self.assertTrue(info and Path(info["path"]).exists())

    def test_a_file_yt_dlp_saved_is_not_thrown_away_over_its_meta_line(self):
        url = "https://x.com/FOS/status/2130389290693620163"
        c = {"sub": "nfl", "post_title": "t", "platform": "x", "url": url,
             "media": url}
        raw = self.work / f"raw_{hashlib.sha1(url.encode()).hexdigest()[:10]}.mp4"
        shutil.copy(self.loud, raw)
        with mock.patch.object(ss.clip_edit, "download",
                               self.refused(ValueError)):
            info = ss.fetch(c, self.work)
        self.assertEqual(Path(info["path"]), raw)
        # ...but a silent or missing one is still a failed download
        shutil.copy(self.mute, raw)
        with mock.patch.object(ss.clip_edit, "download",
                               self.refused(ValueError)):
            self.assertIsNone(ss.fetch(c, self.work))

    def test_the_name_is_the_one_clip_edit_saves_under(self):
        import inspect
        self.assertIn('f"raw_{hashlib.sha1(url.encode()).hexdigest()[:10]}"',
                      inspect.getsource(ss.clip_edit.download))


class DiscoveryKeepsWhatThePostSaid(unittest.TestCase):
    def test_the_pool_carries_the_record(self):
        listing = {"data": {"children": [{"data": POST}, {"data": {
            "title": "a streamable", "permalink": "/r/nfl/comments/2/x/",
            "url": "https://streamable.com/924uoe"}}]}}
        with mock.patch.object(hot_clips, "_first", lambda *a, **k: listing):
            pool = hot_clips.top_videos("nfl")
        self.assertEqual(pool[0]["video"], reddit_video.record(POST))
        self.assertNotIn("video", pool[1])
        self.assertEqual(hot_clips._as_videos([POST], "nfl")[0]["video"],
                         reddit_video.record(POST))
        json.dumps(pool)                      # the pool is saved as JSON

    def test_a_post_that_says_it_cannot_be_cut_is_not_a_try(self):
        base = {"sub": "nfl", "upvotes": 5, "platform": "reddit"}
        pool = [dict(base, post_title="Fine", url="a", seconds=40.0,
                     video={"has_audio": True}),
                dict(base, post_title="Silent replay", url="b", seconds=40.0,
                     video={"has_audio": False}),
                dict(base, post_title="A whole presser", url="c",
                     seconds=ss.MAX_SOURCE_S + 60.0),
                dict(base, post_title="Unknown", url="d", seconds=0.0)]
        self.assertEqual([c["url"] for c in ss.in_scope(pool)], ["a", "d"])


# --- 2. the pre-flight -------------------------------------------------------

class SomeoneElsesEditIsFoundBeforeTheRender(unittest.TestCase):
    def test_the_downloaded_post_is_read_for_its_own_captions(self):
        info = {"path": "/nonexistent/raw.mp4"}
        words = [{"w": "watch", "s": 0.0, "e": 0.3}]
        with mock.patch.object(ss.clip_edit, "transcribe_words",
                               lambda p: words), \
                mock.patch.object(ss.clip_edit, "own_captions",
                                  lambda p, w: w is words):
            why = ss.their_edit(info)
        self.assertTrue(why.startswith("someone else's edit"))
        with mock.patch.object(ss.clip_edit, "transcribe_words",
                               lambda p: words), \
                mock.patch.object(ss.clip_edit, "own_captions",
                                  lambda p, w: False):
            self.assertEqual(ss.their_edit(info), "")

    def test_an_unreadable_post_is_left_to_the_render(self):
        def boom(p):
            raise RuntimeError("whisper")
        with mock.patch.object(ss.clip_edit, "transcribe_words", boom):
            self.assertEqual(ss.their_edit({"path": "x.mp4"}), "")

    def test_it_is_refused_for_good_in_the_same_words_as_before(self):
        r = {}
        rs.note_refused(r, "k", ss.THEIR_EDIT)
        self.assertEqual(rs.never_again(r), {"k"})
        self.assertEqual(rs.someone_elses_edit({"own_captions": True}),
                         ss.THEIR_EDIT)

    def test_the_run_asks_before_it_authors_or_cuts(self):
        src = (REPO / "scripts" / "run_sports.py").read_text()
        main = src[src.index("def main()"):]
        self.assertIn("ss.their_edit(info)", main)
        self.assertLess(main.index("ss.their_edit(info)"),
                        main.index("ss.make(c, info, mp4)"))


# --- 3. the pick -------------------------------------------------------------

def _pool(n_per=12, subs=("nfl", "nba", "CFB")):
    return [{"sub": s, "upvotes": 1000 - i, "platform": "reddit",
             "post_title": f"{s} Player{i} Said A Thing", "url": f"{s}{i}",
             "seconds": 40.0} for s in subs for i in range(n_per)]


class ThePickReturnsEnoughAndLeansTowardWhatPasses(unittest.TestCase):
    def pick(self, answers, n=12, caps=None, pool=None):
        calls = []

        def brain(user, system):
            calls.append((user, system))
            return answers.pop(0) if answers else None
        with mock.patch.object(ss, "_brain", brain), \
                mock.patch.object(ss, "dropped", lambda: ({}, {})), \
                mock.patch.object(ss, "track_record", lambda: ""), \
                mock.patch.object(ss, "sub_caps", lambda: caps or {}):
            return ss.pick(pool or _pool(), n), calls

    def test_a_short_answer_is_asked_again_for_the_posts_left(self):
        first = {"picks": [{"i": 0, "who": "A"}, {"i": 12, "who": "B"}]}
        second = {"picks": [{"i": 0, "who": "C"}, {"i": 1, "who": "D"}]}
        got, calls = self.pick([first, second], n=12)
        self.assertEqual(len(calls), 2)
        self.assertEqual([c["url"] for c in got],
                         ["nfl0", "nba0", "nfl1", "nfl2"])
        # the second ask lists only what was not picked, and says so
        self.assertNotIn("nfl Player0 ", calls[1][0])
        self.assertIn("N = 10", calls[1][0])
        self.assertIn("SECOND PASS", calls[1][1])
        self.assertNotIn("SECOND PASS", calls[0][1])

    def test_a_full_answer_is_asked_once(self):
        full = {"picks": [{"i": i, "who": "A"} for i in (0, 1, 12, 13)]}
        got, calls = self.pick([full], n=4)
        self.assertEqual((len(got), len(calls)), (4, 1))

    def test_no_brain_is_still_the_most_upvoted(self):
        got, calls = self.pick([], n=6)
        self.assertEqual(len(calls), 1)
        self.assertEqual(sorted(c["sub"] for c in got), ["CFB", "nba", "nfl"])

    def test_callouts_and_moments_are_tried_before_plain_talk(self):
        ans = {"picks": [{"i": 0, "shape": "talk"}, {"i": 1, "shape": "story"},
                         {"i": 12, "shape": "callout"},
                         {"i": 13, "shape": "moment"},
                         {"i": 24, "shape": "made-up"}]}
        got, _ = self.pick([ans], n=5)
        self.assertEqual([c["url"] for c in got],
                         ["nba0", "nba1", "nfl1", "CFB0", "nfl0"])
        # a lean, never a ban: the talk pick is still there, last
        self.assertEqual(got[-1]["shape"], "talk")
        self.assertEqual(got[3]["shape"], "")     # an unknown name is no shape

    def test_every_shape_the_picker_is_told_resolves(self):
        for s in ss.SHAPES:
            self.assertIn(s, ss.SHAPE_RANK)
            self.assertIn(f'"{s}":', ss.PICK_SYSTEM)
        self.assertNotIn("SHAPE_LIST", ss.PICK_SYSTEM)
        self.assertNotIn("PER_SUB", ss.PICK_SYSTEM)
        self.assertNotIn("KIND_LIST", ss.PICK_SYSTEM)

    def test_the_picker_is_told_what_never_passes_the_judge(self):
        p = ss.PICK_SYSTEM
        self.assertIn("ABOUT ANOTHER NAMED STAR", p)
        self.assertIn("PREDICTION", p)
        self.assertIn("ANOTHER\nCREATOR'S FINISHED EDIT", p)
        self.assertIn("RETURN N PICKS", p)

    def test_the_picker_is_told_the_runs_own_caps(self):
        caps = {"nfl": 8, "CFB": 1}
        ans = {"picks": [{"i": i} for i in range(36)]}
        got, calls = self.pick([ans, None], n=30, caps=caps)
        self.assertIn("r/nfl at most 8", calls[0][1])
        self.assertIn("r/CFB at most 1", calls[0][1])
        per = {s: sum(c["sub"] == s for c in got) for s in ("nfl", "nba", "CFB")}
        self.assertEqual(per, {"nfl": 8, "nba": ss.PER_SUB, "CFB": 1})
        self.assertEqual(ss.caps_brief({}), "")


class TheBestLeaguesGetMoreTries(unittest.TestCase):
    def caps(self, medians: dict[str, tuple[int, int]]) -> dict:
        td = Path(tempfile.mkdtemp())
        vids, posted = [], []
        for sub, (views, n) in medians.items():
            for i in range(n):
                t = f"{sub} video {i}"
                vids.append({"format": "sports_moment", "age_hours": 99,
                             "title": t, "views": views})
                posted.append({"title": t, "topic":
                               f"https://www.reddit.com/r/{sub}/comments/x{i}/"})
        (td / "a.json").write_text(json.dumps({"videos": vids}))
        (td / "p.json").write_text(json.dumps({"posted": posted}))
        try:
            return ss.sub_caps(td / "a.json", td / "p.json")
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_a_proven_league_gets_more_than_an_unjudged_one(self):
        caps = self.caps({"nfl": (1100, 24), "nba": (1060, 41),
                          "MMA": (640, 8), "baseball": (400, 17)})
        self.assertEqual(caps.get("nfl"), ss.STRONG_PER_SUB)
        self.assertEqual(caps.get("nba"), ss.STRONG_PER_SUB)
        self.assertGreater(ss.STRONG_PER_SUB, ss.PER_SUB)
        self.assertNotIn("MMA", caps)                 # the plain PER_SUB
        self.assertEqual(caps.get("baseball"), ss.WEAK_PER_SUB)

    def test_three_lucky_posts_are_not_a_proven_league(self):
        caps = self.caps({"wnba": (5000, 3), "nfl": (1100, 24)})
        self.assertNotIn("wnba", caps)

    def test_on_the_channels_own_numbers_today(self):
        caps = ss.sub_caps()
        if caps:                                       # the committed state
            self.assertTrue(all(v <= ss.STRONG_PER_SUB for v in caps.values()))


class MoreAmericanSportsAreRead(unittest.TestCase):
    NEW = ("NFLv2", "NBATalk", "wnba")

    def test_the_registry_names_them_and_code_reads_the_registry(self):
        scope = channel_registry.format_spec(
            "trending", "sports_moment")["scope"]
        for s in self.NEW:
            self.assertIn(s, scope["sources"])
            self.assertIn(s, ss.SUBS)
        self.assertEqual(tuple(scope["sources"]), ss.SUBS)

    def test_every_source_resolves_to_a_scope_rule(self):
        # a source the scope does not know falls through to the catch-all
        # title rule and loses most of its posts without a word
        for s in ss.SUBS:
            self.assertTrue(s.lower() in sports_scope.AMERICAN_SUBS
                            or s.lower() in sports_scope.SOCCER_SUBS
                            or s.lower() == "sports", s)
        for s in self.NEW:
            self.assertEqual(sports_scope.out_of_scope(
                s, "He said WHAT about his old teammate"), "", s)
            self.assertTrue(sports_scope.out_of_scope(s, "A cricket wicket"))

    def test_no_soccer_was_added(self):
        soccer = [s for s in ss.SUBS if s.lower() in sports_scope.SOCCER_SUBS]
        self.assertEqual(soccer, ["soccer"])


if __name__ == "__main__":
    unittest.main()
