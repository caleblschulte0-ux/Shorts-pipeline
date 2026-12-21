#!/usr/bin/env python3
"""Sample videos for Baller Bro's new direction: SPORTS MOMENTS.

Operator, 2026-10-11, of the OG channel (registry `trending`, 439 posts
at ~3 views each): *"we need to turn that into something"*, then picked
"sports moments" — real people on camera, edited the way the Twitch
channel's clips are, instead of graph races.

This makes a handful of finished cuts for the operator to look at and
uploads NOTHING (no YouTube credentials reach the workflow that runs it).
The channel does not switch until the operator has seen them.

  1. what the internet upvoted this week on the sports subreddits
     (`funnel.hot_clips.top_videos`, the same routes as r/LivestreamFail)
  2. the brain picks the moments a stranger would watch: people, not
     plays (trash talk, a fan, a mic'd-up line, a reaction, a scuffle,
     a funny or emotional moment). Fan-filmed, athlete-posted and
     interview footage is preferred over a league's broadcast, which the
     leagues claim fast.
  3. each is downloaded (yt-dlp; a Reddit video falls back to v.redd.it
     through `funnel.reddit_video`), transcribed, authored by the Twitch
     channel's author with a sports brief, and cut by `clip_edit.edit`:
     the one line of text, the moves kit, the mood.

    python scripts/sports_samples.py --out sports --n 6
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from funnel import hot_clips, reddit_video  # noqa: E402
from third_capture import author, clip_edit  # noqa: E402

from shared import sports_flops, sports_scope  # noqa: E402

#: The subreddits read: the registry's scope (operator, 2026-11-11: American
#: sports plus soccer). shared/sports_scope holds the rest of that rule.
SUBS = tuple(sports_scope.policy()["sources"])
PER_SUB = 4
MAX_SOURCE_S = 180
#: The shortest post worth cutting. Operator, 2026-10-12, of four samples
#: that ran 5 to 14 seconds (each the WHOLE post, so the edit was not what
#: shortened them): "the clips are too short". A five-second highlight has
#: no setup and no reaction for the cut to keep.
MIN_SOURCE_S = 15.0

PICK_SYSTEM = """You run a sports Shorts channel called Baller Bro. Its
videos are MOMENTS WITH PEOPLE in them, cut like the big repost channels
cut Twitch clips: one line of text on screen, a zoom on the reaction.

You are given this week's most upvoted video posts from sports
subreddits: [i] r/sub, upvotes, platform, post title.

Pick the ones a stranger scrolling would stop for and watch to the end:
trash talk, a fan doing something wild, a mic'd-up line, a player's
reaction, a scuffle or a bench clearing, a celebration that goes wrong,
a funny interview or press conference answer, a kid meeting a hero, an
athlete posting something unexpected. The PERSON is the story.

STORIES FIRST (operator, 2026-10-21: "they're not tribute clips ...
They are stories ... anytime we can do anything like that, whether it's
a sad thing or a happy thing or a tribute or whatever it is, we should
do it"). Rank first the posts that are a STORY with something on the
field we can show after it: a player telling a story about a teammate,
a rival, a game or a record (Melo on LeBron saving him from drowning:
then LeBron and Melo playing together); a retirement, a farewell, a
tribute, a first game back, a parent watching their kid; the aftermath
of a big win or loss (a locker-room speech, a tearful postgame, a
celebration). But a moment that is complete on screen is a CLIP,
not a story (operator, 2026-10-22, of Verlander's daughter walking him
off and Josh Allen in tears: "that doesn't need to be a story. That's
just a singular clip"): `story` "" for those, they just play. A story
points at something bigger the clip never shows (a teammate who is gone,
a player who died, a broadcaster's decades in the booth). Anyone TALKING
about another player, a rival, a past game, a career or a record is a
STORY: show what they talk about (Dirk on first seeing Jalen Brunson ->
Brunson becoming a star). The montage is what makes this channel
(operator, 2026-11-12: "our clips by themselves aren't too bad, but like
what makes us is like intercutting, montages"). Only the moment that is
complete on screen and points at nothing else is a clip. For each STORY, `story` names what the ending shows:
the story's SUBJECT, the person or thing the moment is about, who is
often not the person on camera (Campbell giving the game ball to the
Lions' radio voice: "Dan Miller's famous Lions radio calls", never Lions
plays; whoever GIVES a ball, a
captaincy or an award, the subject is who RECEIVES it: Thornton naming
Celebrini captain is "Celebrini playing", never Thornton). Moments with no
story (a fan doing something wild, a funny quote) come after, `story`
"".

ONLY AMERICAN SPORTS AND SOCCER, IN ENGLISH (operator, 2026-11-11: "no
more videos that aren't English, and no more weird-ass sports ... No
sports from other countries, besides soccer"): the NFL, NBA, WNBA, MLB,
NHL, college sports, UFC, golf, NASCAR and the like, plus soccer from
anywhere when the people in it speak English. Skip cricket, rugby, sumo,
Formula 1 and every other sport from another country, and any clip where
the people talk in another language. Code refuses these too.

WHAT OUR VIEWERS WATCH (the channel's own numbers, 2026-12-03): rank
first a household-name NFL, NBA or MLB figure saying something candid or
spicy about another named star, on TV or a podcast (Tony Gonzalez
calling out Aaron Rodgers, Juszczyk on what Emmanwori said about his
wife, Barkley on Shaq): those are the videos that broke out. The same
talk from a niche player, a fighter or a hockey player rarely travels.
Next: a funny or quirky personality moment, and a live confrontation or
trash talk with a star. Skip a CEREMONY WITH NO LINE SAID: an anthem or
anyone singing, a jersey reveal, a first time in a new uniform, a warm
welcome, a standing ovation, a minute's applause, fans celebrating; those
sat at a few hundred views. Take one only when a household-name star
speaks or reacts on camera in it.

A PRESS CONFERENCE IS NOT A MOMENT BY ITSELF (the judge, 2026-12-04, held
nine pressers in one day: Baker Mayfield on the turf, a union boss on
MLB money, a coach on scheduling, each "a static talking head with no
moment"). Take a podium or postgame answer only when the line itself is
emotional, funny or spicy about a named star (Wemby on Castle: "I hope we
spend our careers together"). Skip one that explains tactics, injuries,
business, rules, the field or the schedule.

Skip: a plain highlight of a play with no human moment in it (a goal,
a dunk, a catch on its own), anything a viewer needs the game's context
to get, serious injuries, deaths, politics, gambling picks, and
anything sexual. Prefer footage that is NOT a league's TV broadcast
(fan-filmed, the athlete's own post, an interview, a podcast), because
league broadcasts get claimed; take a broadcast only when the human
moment is the whole point.

WHAT PASSES OUR OWN JUDGE (2026-12-15: about one cut in five reached
the bar, and the tries that never could went to the same few kinds of
post). Every pick gets a `shape`:
 "callout": a household-name star or coach saying something candid,
   spicy or funny ABOUT ANOTHER NAMED STAR, on TV, a podcast or a mic.
   Our two biggest videos (26k and 21k views) are this. Rank these first.
 "moment": something that HAPPENS on camera with a visible human
   reaction: trash talk, a scuffle, a mic'd-up exchange, a fan, a bench
   or a sideline going off, tears, a celebration. Rank these with the
   callouts.
 "story": a moment that points at something bigger we can show after it.
 "talk": any other talking: a podium, a postgame answer, a podcast take.
   These go LAST, and only when the line itself would make a stranger
   stop. A PREDICTION, a ranking, a power list, an analyst's opinion of a
   game to come, or an insider reading a report is not a moment: the
   judge held those as "a podcast-style talking-head prediction with no
   real moment". Leave those out.
Leave out too what can never be cut: a post that is plainly ANOTHER
CREATOR'S FINISHED EDIT (a title or a link that names an edit page, a
meme page, a TikTok or Instagram repost account, "edit by", a mashup, a
compilation, a hype video, a mixtape: their captions are burned into the
picture and ours cannot go on top), and a silent post (a GIF, a
no-sound replay, a photo slideshow).

Return STRICT JSON:
{"picks": [{"i": int, "who": str, "why": str, "story": str, "kind": str,
            "shape": str}, ...]}
`kind` is one of: KIND_LIST.
`shape` is one of: SHAPE_LIST.
`who` is the main person's name as fans search it (the athlete, coach
or team when no one person carries it), from the post title only.
`why` is one short sentence: what a stranger sees that makes them stay.
NOT A RESTREAM: skip a post that is someone else's stream or video
REACTING to the moment (a streamer's webcam in the corner, a chat column,
a video playing inside a video, "X reacts to"): it is cropped wrong and the
viewer sees the reaction, not the moment. And skip a post whose point is a
reference a stranger would not get from the clip alone (operator, of a
reaction-stream Jaylen Brown clip: "What the fuck are they even talking
about?").

LENGTH: the post must run long enough to tell the moment, at least 15-20
seconds with the build-up and the reaction: an interview answer, a mic'd
up exchange, a podcast bit, a fan's whole encounter. A post that is only
the five seconds of the play itself is too short; skip it.

Best first. RETURN N PICKS WHEN N POSTS COULD BE CUT (2026-12-09: asked
for thirty, the picker returned eleven of 192 posts, the judge passed
one and the day ended four videos short). The skips above are the only
filter; everything else is RANKED, not left out. A pick you are less
sure of goes lower in the list, it is not dropped: the run tries them
in order and stops when the day is full. At most PER_SUB from one
subreddit unless the caps below say otherwise."""
#: What a pick is, by how it does with the judge and the viewers; the
#: order a run tries its picks in (`by_shape`). A name the brain returns
#: that is not here sorts with "story", never first.
SHAPES = ("callout", "moment", "story", "talk")
SHAPE_RANK = {"callout": 0, "moment": 0, "story": 1, "talk": 2}
PICK_SYSTEM = (PICK_SYSTEM
               .replace("KIND_LIST", ", ".join(sports_flops.KINDS))
               .replace("SHAPE_LIST", ", ".join(SHAPES))
               .replace("PER_SUB", str(PER_SUB)))

SPORTS_BRIEF = (
    "This is a SPORTS clip for the Baller Bro channel, not a Twitch clip. "
    "The 'streamer' is the athlete, coach or team named; the 'original "
    "clip title' is the Reddit post title, the internet's own take; the "
    "'Twitch views' are its upvotes. Write the title and the one line of "
    "text for sports fans: the person's name first, the human moment "
    "(not the score), honest. Hashtags lead with the athlete and team "
    "names and the league, and end with 'sports' (never streamerclips). "
    "A clip that is only a play with no person reacting gets "
    "complete=false. EVERY cut gets its HIT (the judge, of 47 cuts in ten "
    "days: 'there are no zooms or sound hits on the reaction'): in `moves`, "
    "one 'whoa' on the exact second the key line lands (the call-out, the "
    "threat, the punchline, the name he drops) or the room reacts to it, "
    "and a 'zoom' on a second line or reaction when there is one. Only a "
    "sad or tender clip goes without the whoa; it still gets one 'zoom' on "
    "its emotional line. Time each from the transcript, on the word. "
    "The cut OPENS on the moment or the line that sets it "
    "up, with the person clear in the shot: never on a wide shot, a walk "
    "up a tunnel or a crowd before anything happens (the judge blocked "
    "'opens on a distant walk-away' and 'a static wide shot where he is "
    "barely visible'). It ENDS after the payoff line has been said in "
    "full and the reaction to it, never in the middle of a sentence. When "
    "the footage never shows the moment the post title promises, "
    "complete=false. Keep at least 15 seconds, more when the build-up "
    "and the reaction are there (the operator: 'the clips are too short'): "
    "keep the setup before the moment and the reaction after it, never "
    "only the moment itself. complete=false when the clip is a "
    "streamer or YouTuber reacting to the moment (someone talking over "
    "it, chat being read) rather than the moment itself, or when a "
    "stranger could not tell from the clip what they are talking about. "
    "Make it OUR OWN video, not a lifted moment (the operator: 'maybe "
    "that clip can spark a couple more clips ... making something of our "
    "own'): whenever the person refers to something not on screen (the "
    "play, the game, the player they are calling out, an old teammate, "
    "the record), broll real footage of it at that second: it plays "
    "over their voice, then cuts back to them. Anything else they name "
    "that a viewer needs to SEE (a post, a tweet, a headline, a stat, a "
    "person not in the shot, a trophy, a car) gets its real picture "
    "shown (the operator: 'it's the concept'). Only a STORY gets the "
    "outro (the clip plays as it is, then a song over footage of what it "
    "is about): something bigger than the clip that it never shows. A "
    "moment complete on screen (a tearful postgame, a family moment, a "
    "celebration) is a clip: outro null. The cut OPENS on the moment: "
    "never skating, warming up, walking or the crowd before it (the "
    "operator: 'they skate around the ice for 30 seconds ... I would "
    "swipe away'). Never name a "
    "team, a city, a year or a fact the post title and the transcript do "
    "not say (a title once put Case Keenum's Bears locker room in Dallas).")


BROLL_SYSTEM = (
    "You find the cut-ins for a sports clip. Someone is talking; whenever "
    "they talk about something that is not on screen, we cut to real "
    "footage of THAT THING for a few seconds while their voice carries "
    "on, then back to them. A cut-in shows the viewer WHAT IS BEING "
    "TALKED ABOUT (the operator, 2026-12-04, of Kevin Durant talking "
    "about Istanbul commentators and their show, cut in with Durant "
    "shooting a jumper: \"why are we showing him playing basketball when "
    "he's not talking about basketball ... these cut-ins are not just "
    "for clips of basketball ... They're to show the fans what we're "
    "talking about\"). So it is whatever they name: the play, the hit "
    "they got fined for, the game, the player they call out, the old "
    "teammate (the operator, 2026-10-28: \"that skattebo clip show the "
    "plays he got fined on\"), AND just as much a stream, a TV or YouTube "
    "show, a podcast, a commentator, a fan, a viral video, a hometown, an "
    "event, a car, a party. NEVER the speaker's own game highlights "
    "unless they are talking about that play or that game: a player "
    "talking about a fan, a show or his family gets that fan, show or "
    "family; when it cannot be found, footage of who it is about stands in (about). Their OWN plays count when they talk about "
    "them. Return STRICT JSON "
    "{\"broll\": [{\"who\": str, \"look\": str, \"at\": number, "
    "\"said\": str, \"game\": bool, \"one\": bool, \"about\": str, "
    "\"team\": str, "
    "\"sport\": str}], \"sport\": str, \"team\": str}: one = true "
    "when they are describing ONE particular play or moment (the catch "
    "they stayed down on, the hit they were fined for) so that only "
    "that play will do: another play of theirs under those words shows "
    "the viewer the wrong thing, and it is then that play or no cut-in; "
    "false for a player or team only named; the top-level "
    "sport and team are those of the person the clip is about (\"basketball\", "
    "\"New York Knicks\"; \"\" when they play for none, as a host or a "
    "reporter does); each cut-in's team and sport are those of who it "
    "shows, at the level they are talked about (college, pro), so footage "
    "of another sport, team or level is never taken for them; "
    "who = who or what it is, as a "
    "search finds them (a player, a team, the show's or channel's name, "
    "the commentator); look = what the footage must SHOW, in search words "
    "(\"Cam Skattebo lowers helmet run Giants\", \"Turkish basketball "
    "commentators Kevin Durant reaction stream\", \"Jimmy Butler sideline "
    "coach outfit Heat\"); about = the player or team "
    "it is most tied to, as a search finds them (when the thing itself "
    "cannot be found, game footage of them stands in); game = true only when it is a play or a player "
    "in action in a game (only then may any other game footage of them "
    "stand in for it), false for everything else; never a press "
    "conference or interview of the speaker; at = the second it is said, from the "
    "time-stamped transcript; said = the word or two of the transcript "
    "that name it there. 0-5, at least 3s apart; in a clip of someone "
    "talking, lean toward MORE: about one every 8-10 seconds, so the "
    "viewer is not just watching a face (the operator, 2026-12-08: \"more "
    "prone to showing clips, even if it's more B-roll\"); when they run through "
    "a LIST of people (the five centers better than them, their top "
    "three), every one of them gets one, on their name. THIS IS THE DEFAULT, "
    "NOT THE EXCEPTION (the operator, 2026-11-14: \"it's a cut-in. "
    "They're talking about something, it shows that something\"): "
    "whenever they name a player, a team, a game, a play, a moment or "
    "something someone did or wore that is not on screen, cut it in. A "
    "named person off screen is a cut-in of that person in action, or "
    "doing exactly what is described (Jimmy Butler's coach act = Butler "
    "on the sideline dressed as a coach). A player only NAMED (a list, a "
    "comparison, \"he was better than me\") needs no particular play: "
    "look = their name and team and \"playing\" (\"Patrick Ewing Knicks "
    "playing\"); any game footage of them is the cut-in. Name a "
    "particular play only when they describe it. [] only when the words name "
    "nothing at all; never a guess at what they do not name. "
    "A thing that is itself a VIDEO (a stream, a show, a broadcast, a "
    "podcast, a viral clip) is a cut-in (broll) of that video, and also "
    "a \"show\" picture of it, in case no footage of it is found. "
    "ALSO \"show\": the CONCEPT is that anything they mention which a "
    "viewer would need to SEE to get it goes on screen; a play is "
    "footage (broll), anything else is its real picture laid over the "
    "clip for a few seconds (the operator, 2026-10-28: \"is there any "
    "reason we can't get screenshots of their instagram and overlay "
    "them?\", then: \"it's not just post that's just the example I used "
    "it's the concept\"). So: a social media post or tweet (\"the NFL "
    "loves to post me\"), a headline, the fine letter, a stat line or a "
    "contract, a person who is not in the shot, a trophy, a ring, a "
    "car, a tattoo, a jersey, a magazine cover, a meme of them. Add "
    "{\"show\": [{\"thing\": str, \"look\": str, \"kind\": \"thing\", "
    "\"at\": number, \"said\": str, \"about\": str}]}: thing = its short "
    "name as a caption under it (\"The NFL's Instagram\"); about = who or "
    "what it is OF, as a search finds them (\"Cam Skattebo\"); look = what the picture "
    "must SHOW, in the words you would type into an image search "
    "(\"NFL Instagram post of Cam Skattebo screenshot\"); at and said as "
    "for broll. 0-2, never at the same second as a cut-in. [] when "
    "nothing they name needs seeing.")


def _fine_stamps(words: list[dict], n: int = 5) -> str:
    """The transcript in lines of `n` words, each with its start second:
    the author's lines run to eight seconds, wider than `cut_in.snap`
    looks for the word."""
    return "\n".join(
        f"[{float(words[i]['s']):.1f}] "
        + " ".join(str(w["w"]).strip() for w in words[i:i + n])
        for i in range(0, len(words), n))


TALK_LOOK = ("someone TALKING to a reporter, the camera or a room: a "
             "podium, a locker room, a press room, a studio desk, a sideline "
             "or postgame interview. NOT the game itself being played")


def talking(raw: Path, edit: dict, dur: float, work: Path) -> bool:
    """The cut is someone talking, not the game. A clip that IS the game
    (J.J. McCarthy's win, called by the broadcast) already shows its play;
    a cut-in there is another play over it and makes no sense. No brain:
    False, so nothing is added."""
    from funnel import find_footage
    from shared import shot_relevance
    cut = edit.get("cut") or {}
    lo, hi = float(cut.get("start") or 0.0), float(cut.get("end") or dur)
    work.mkdir(parents=True, exist_ok=True)
    panels = []
    for i, f in enumerate((0.25, 0.5, 0.75)):
        fr = find_footage._frame(raw, lo + (hi - lo) * f, work / f"talk{i}.png")
        if fr:
            panels.append((i, fr, TALK_LOOK))
    got = shot_relevance.judge_panels(panels, title="a sports clip") \
        if panels else None
    if not got:
        return False
    return sum(bool((got.get(i) or {}).get("depicts")) for i, *_ in panels) \
        * 2 > len(panels)


def broll(c: dict, words: list[dict], dur: float, edit: dict,
          raw: Path | None = None, work: Path | None = None,
          notes: str = "", carry: dict | None = None) -> dict:
    """SHOW WHAT THE CLIP TALKS ABOUT. The author is asked for `broll`
    among a dozen other things and, on the 10-28 batch, gave none on any
    clip: Skattebo talked about the fines and the plays never appeared.
    A clip of someone talking, with no cut-in, gets one question of its
    own."""
    lo, hi = _window(edit, dur)
    # A REPAIR KEEPS WHAT WORKED (2026-12-03: Shaq's second cut had Wilt
    # cut in; the judge asked for MORE centers, the repair re-asked from
    # nothing, and the posted cut showed none of them)
    for key, name in (("broll", "who"), ("show", "thing")):
        had = [r for r in (carry or {}).get(key) or []
               if isinstance(r, dict) and r.get(name)]
        if had:
            mine = [r for r in edit.get(key) or [] if isinstance(r, dict)]
            names = {str(r.get(name)).lower() for r in mine}
            edit[key] = mine + [r for r in had
                                if str(r.get(name)).lower() not in names]
    for key in ("broll", "show"):
        # the author's own picks too: one outside the cut is a cut-in the
        # render drops without a word
        if isinstance(edit.get(key), list):
            edit[key] = [r for r in edit[key] if isinstance(r, dict)
                         and _isnum(r.get("at"))
                         and lo <= float(r["at"]) <= hi - 1.0] or None
            if not edit[key]:
                edit.pop(key)
    if (edit.get("broll") and edit.get("show") and not notes) or not words:
        return edit
    if raw is not None:
        edit["_talking"] = talking(raw, edit, dur,
                                   work or raw.parent / "talk")
    if raw is not None and not edit["_talking"]:
        print("[cut-in] the clip is the game itself — nothing cut in",
              flush=True)
        return edit
    from third_capture import cut_in, show_it
    # ONLY what plays (2026-11-12 samples: Flagg's cut ran 13.7-44.2s and
    # the brain, shown the whole transcript, put its cut-in at 0.8s; Dirk's
    # ran 0.1-37.5s and got one at 40.5s; both dropped, and the clip
    # shipped with none)
    said = [w for w in words if lo - 0.05 <= float(w["s"]) <= hi]
    if not said:
        return edit
    user = (f"Who: {c.get('who')}\nThe post: {c.get('post_title')}\n"
            f"The clip plays {lo:.1f}-{hi:.1f}s. Every cut-in and picture "
            f"must land inside it.\n"
            f"Transcript, each line with the second it starts:\n"
            f"{_fine_stamps(said)[:3000]}")
    if notes:
        # THE JUDGE NAMES WHAT IS MISSING (2026-11-13: Kerr held at 66 for
        # "Butler's coach outfit is never shown", and the repair re-cut it
        # without asking this question with that in hand)
        user += ("\n\nTHE JUDGE WATCHED THE LAST CUT. Whatever it says is "
                 "talked about but never shown is a cut-in now, at the "
                 "second it is said:\n" + notes[:1500])
    try:
        ans = _brain(user, BROLL_SYSTEM) or {}
        got = [g for g in cut_in.parse(ans.get("broll"), dur)
               if lo <= float(g["at"]) <= hi - 1.0]
        # a picture lands on the word that names it, like a cut-in
        shows = show_it.parse(cut_in.snap(
            [dict(r, who=r.get("thing")) for r in ans.get("show") or []
             if isinstance(r, dict) and _isnum(r.get("at"))
             and lo <= float(r["at"]) <= hi - 1.0], words), dur)
    except Exception as e:  # noqa: BLE001
        print(f"[cut-in] no answer on what to show ({e})", flush=True)
        got, shows = [], []
    print(f"[cut-in] asked what the clip talks about: "
          f"{', '.join(g['look'] for g in got) or 'nothing showable'}"
          f"; pictures: {', '.join(s.get('look', s['thing']) for s in shows) or 'none'}",
          flush=True)
    if got:
        # the author's own first, then any the question adds, GAP apart
        keep = list(edit.get("broll") or [])
        for g in got:
            if len(keep) < cut_in.MAX_CUTS and all(
                    abs(float(g["at"]) - float(k["at"])) >= cut_in.GAP
                                     for k in keep if _isnum(k.get("at"))):
                keep.append(g)
        edit["broll"] = keep
    if shows and not edit.get("show"):
        edit["show"] = shows
    try:
        sport, team = (cut_in._text(ans.get("sport"), 40),
                       cut_in._text(ans.get("team"), 60))
    except Exception:  # noqa: BLE001
        sport, team = "", ""
    extra = [r for r in fill(c, said, edit.get("broll") or [], lo, hi,
                             sport=sport, team=team)
             if r.get("filler")]
    if extra:
        edit["fill"] = extra      # cut in with `broll` by clip_edit
    return edit


def fill(c: dict, said: list[dict], keep: list[dict], lo: float,
         hi: float, sport: str = "", team: str = "") -> list[dict]:
    """MORE PRONE TO B-ROLL (operator, 2026-12-08: "we need to be more
    prone to showing clips, even if it's more B-roll than what they're
    actually talking about. Just something to like make it so we're not
    just watching their face move and talk ... I didn't say this has to be
    forced"). A talking cut with a stretch of about FILL_EVERY seconds and
    nothing cut in gets footage of the person it is about in that stretch,
    on a word, when a game reel of them is found: never over a cut-in,
    never a picture, and a stretch with nothing found just plays. `sport`
    and `team` are theirs, as the brain named them: the footage is checked
    against both (`cut_in.verify`), so it is them or their team in their
    sport, or the stretch just plays."""
    from third_capture import cut_in
    who = str(c.get("who") or "").strip()
    if not who or not said:
        return keep
    marks = sorted(float(k["at"]) for k in keep if _isnum(k.get("at")))
    out = list(keep)
    t = lo + 2.0
    while t < hi - cut_in.FILL_EVERY / 2:
        nxt = t + cut_in.FILL_EVERY
        if not any(t <= m < nxt for m in marks):
            mid = t + cut_in.FILL_EVERY / 2
            w = min((w for w in said if t <= float(w["s"]) < nxt
                     and len(str(w.get("w") or "").strip(".,!?")) >= 3
                     and all(abs(float(w["s"]) - m) >= cut_in.FILL_GAP
                             for m in marks)),
                    key=lambda w: abs(float(w["s"]) - mid), default=None)
            if w is not None and len(out) < cut_in.MAX_CUTS:
                at = round(float(w["s"]), 2)
                out.append({"who": who, "look": PLAY_LOOK_REF(), "at": at,
                            "said": str(w["w"]).strip(), "filler": True,
                            **({"sport": sport} if sport else {}),
                            **({"team": team} if team else {})})
                marks.append(at)
        t = nxt
    added = len(out) - len(keep)
    if added:
        print(f"[cut-in] {added} b-roll of {who} where nothing else is "
              "cut in", flush=True)
    return sorted(out, key=lambda r: float(r["at"]))


def PLAY_LOOK_REF() -> str:
    from funnel import find_footage
    return find_footage.PLAY_LOOK


def worked(made: dict) -> dict:
    """The cut-ins and pictures a made cut actually showed (its ledger),
    as the author asked for them, for a repair to keep."""
    edit = ((made or {}).get("meta") or {}).get("edit") or {}
    led = (made or {}).get("ledger") or {}
    out = {}
    for key, lkey, name in (("broll", "cut_in", "who"),
                            ("show", "shown", "thing")):
        shown = {str(x).rsplit("@", 1)[0].lower() for x in led.get(lkey)
                 or []}
        got = [r for r in edit.get(key) or [] if isinstance(r, dict)
               and str(r.get(name) or "").lower() in shown]
        spans = (edit.get("spliced") or {}).get("spans")
        if spans:
            # back on the source's clock: the repair splices afresh
            from shared import setup_splice
            back = []
            for r in got:
                t = setup_splice.unmap(float(r.get("at") or 0), spans)
                if t is not None:
                    back.append(dict(r, at=round(t, 2)))
            got = back
        if got:
            out[key] = got
    return out


def _window(edit: dict, dur: float) -> tuple[float, float]:
    """The seconds of the source the cut plays (`whole_thought`'s
    `edit["cut"]`), or the whole clip."""
    cut = edit.get("cut") if isinstance(edit.get("cut"), dict) else {}
    try:
        lo = float(cut.get("start") or 0.0)
        hi = float(cut.get("end") or dur or 0.0)
    except (TypeError, ValueError):
        lo, hi = 0.0, float(dur or 0.0)
    if hi <= lo:
        lo, hi = 0.0, float(dur or 0.0)
    return lo, hi


def _isnum(v) -> bool:
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


#: Which backend answered the last `_brain` call ("claude", "groq",
#: "gemini", or "" when none did): the take is checked by a different one
#: when a fallback model wrote it (`_take_judge`).
_LAST_BRAIN: dict = {"by": ""}


def _brain(user: str, system: str) -> dict | None:
    _LAST_BRAIN["by"] = ""
    out = author._call_claude(user, system=system)
    if out is not None:
        _LAST_BRAIN["by"] = "claude"
        return out
    out = author._call_text_fallback(user, system=system, tag="sports")
    if out is not None:
        _LAST_BRAIN["by"] = author._LAST_FALLBACK.get("provider") or "fallback"
    return out


def _take_judge(user: str, system: str, wrote: str = ""
                ) -> tuple[dict | None, str]:
    """(verdict, backend): the take's SECOND READ (take.check), a call of
    its own. WHOEVER WRITES, THE SAME CHECKS APPLY (2026-12-16, sports.yml
    49483016611: the brain ran out mid-run, a fallback text model wrote
    "future greatness looming" and "stakes are massive", and nothing read
    them): the Claude brain reads when it answers; when it does not, a
    fallback model reads, and never the one that wrote the lines (one
    model proposes, a DIFFERENT model confirms). Nobody left to read
    means (None, ""), and the take is not spoken."""
    out = author._call_claude(user, system=system)
    if out is not None:
        return out, "claude"
    for name, fn in (("gemini", author._call_gemini),
                     ("groq", author._call_groq)):
        if name == wrote:
            continue
        try:
            out = fn(user, system=system)
        except Exception as e:  # noqa: BLE001
            print(f"::warning::[take] the second read on {name} failed "
                  f"({e})", flush=True)
            continue
        if out:
            return out, name
    return None, ""


def discover(period: str) -> list[dict]:
    pool = []
    for i, sub in enumerate(SUBS):
        got = []
        # The RSS route 429s quick reads, and one 429 marks the route dead
        # for the whole run (hot_clips._DEAD): the first samples got r/nfl's
        # 429 and then never asked r/soccer, r/MMA... at all. A rate limit
        # on one subreddit is not a dead route, so each sub gets it back,
        # after a pause, and one more try after a longer one.
        for wait in ((12 if i else 0), 30):
            time.sleep(wait)
            hot_clips._DEAD.discard("rss")
            got = hot_clips.top_videos(sub, period=period, limit=50)
            if got:
                break
        print(f"[sports] r/{sub}: {len(got)} video posts", flush=True)
        pool += got[:30]
    return remembered(pool, period)


#: The last pool Reddit answered with (2026-12-09: every route refused the
#: runner from 03:59 to 13:57 UTC — the API 403, Arctic Shift "slow down",
#: the RSS 429/404, PullPush timing out — and two runs found 0 posts and
#: posted nothing while the week's top posts had not changed). A week's
#: top posts stay the week's top posts for days.
POOL_FILE = ROOT / "state" / "sports_pool.json"
POOL_MAX_H = 72


def remembered(pool: list[dict], period: str = "week",
               path: Path | None = None,
               now: float | None = None) -> list[dict]:
    """`pool` saved when Reddit answered; the saved pool when it did not
    and it is under POOL_MAX_H old. Never raises."""
    path = path or POOL_FILE
    now = time.time() if now is None else now
    if pool:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"at": now, "period": period,
                                        "pool": pool}))
        except OSError:
            pass
        return pool
    try:
        d = json.loads(path.read_text())
    except (OSError, ValueError):
        return pool
    age_h = (now - float(d.get("at") or 0)) / 3600
    if d.get("period") != period or age_h > POOL_MAX_H:
        return pool
    print(f"::warning::[sports] Reddit answered nothing — the pool it "
          f"gave {age_h:.0f}h ago ({len(d.get('pool') or [])} posts)",
          flush=True)
    return list(d.get("pool") or [])


#: The channel's own numbers (operator, 2026-11-05, after the first
#: month's analytics: "we should start leaning towards the clips that we
#: know work"). The picker is shown which of OUR posts the feed carried and
#: which it dropped, so it leans toward the kind that works. Only posts old
#: enough to judge count; a lean, never a filter.
ANALYTICS = ROOT / "state" / "analytics" / "latest.json"
POSTED_LOG = ROOT / "state" / "posted_log.json"
JUDGE_AGE_H = 48
SHOW_N = 8
#: Only the newest judged posts: a channel the feed has just started
#: carrying would otherwise call every post from before that a flop.
RECENT_N = 40


def _sub_of(log_path: Path) -> dict[str, str]:
    """Posted title -> the subreddit its post came from (the trending
    posted log keeps the Reddit permalink as `topic`)."""
    try:
        log = json.loads(log_path.read_text())
    except (OSError, ValueError):
        return {}
    rows = log.get("posted") if isinstance(log, dict) else log
    out = {}
    for e in rows if isinstance(rows, list) else []:
        m = re.search(r"/r/(\w+)/", str((e or {}).get("topic") or "")) \
            if isinstance(e, dict) else None
        if m and e.get("title"):
            out[str(e["title"]).strip().lower()] = m.group(1)
    return out


#: A league needs this many judged posts before its median is shown.
LEAGUE_MIN_N = 3


def league_medians(judged: list[dict], subs: dict[str, str]
                   ) -> list[tuple[float, int, str]]:
    """(median views, posts, subreddit) per subreddit with LEAGUE_MIN_N
    judged posts, best first."""
    import statistics
    by: dict[str, list[int]] = {}
    for v in judged:
        sub = subs.get(str(v.get("title") or "").strip().lower())
        if sub:
            by.setdefault(sub, []).append(int(v.get("views") or 0))
    rows = [(statistics.median(x), len(x), s) for s, x in by.items()
            if len(x) >= LEAGUE_MIN_N]
    rows.sort(reverse=True)
    return rows


def league_lines(judged: list[dict], subs: dict[str, str]) -> list[str]:
    """Median views per subreddit, best first (operator, 2026-12-02: "we
    need to be taking into account what the analytics is telling us" --
    that day r/hockey posts had a median of 212 views against ~1,100 for
    the NFL, NBA and MLB, and the picker was never told)."""
    return [f"  r/{s}: median {int(m)} views over {n} posts"
            for m, n, s in league_medians(judged, subs)]


#: A subreddit whose median is under this share of the best one's gets
#: WEAK_PER_SUB picks a run, not PER_SUB. Telling the brain was not
#: enough: after 12-02's lean, r/hockey (median 156 at a day old against
#: ~1,030 for the NFL, NBA and MLB) still took slots, and the anthem that
#: flopped on 12-02 was one of them.
WEAK_SHARE = 0.4
WEAK_PER_SUB = 1
#: ...and one at or near the best gets STRONG_PER_SUB (2026-12-15: the
#: cap holds for the whole RUN, so r/nfl and r/nba, medians ~1,100 over 24
#: and 41 posts, got four tries each a run, the same as a league never
#: judged, while a run needs ~5 tries a slot at the judge's pass rate).
STRONG_SHARE = 0.8
STRONG_MIN_N = 10
STRONG_PER_SUB = 8


def _judged(path: Path = ANALYTICS) -> list[dict]:
    try:
        vids = json.loads(path.read_text()).get("videos") or []
    except (OSError, ValueError, AttributeError):
        return []
    # ...and only posts the feed was tested with: days the whole channel
    # was out of the feed say nothing about a kind or a league
    return sports_flops.lit(
        [v for v in vids if v.get("format") == "sports_moment"
         and float(v.get("age_hours") or 0) >= JUDGE_AGE_H
         and v.get("title")])


def sub_caps(path: Path = ANALYTICS,
             log_path: Path = POSTED_LOG) -> dict[str, int]:
    """Picks a run per subreddit, from our own numbers: WEAK_PER_SUB for
    one far below the best, PER_SUB otherwise (absent = PER_SUB)."""
    rows = league_medians(_judged(path), _sub_of(log_path))
    if len(rows) < 2:
        return {}
    best = rows[0][0]
    caps = {s: WEAK_PER_SUB for m, n, s in rows if m < WEAK_SHARE * best}
    caps.update({s: STRONG_PER_SUB for m, n, s in rows
                 if m >= STRONG_SHARE * best and n >= STRONG_MIN_N})
    # a league that keeps flopping is not picked at all (operator,
    # 2026-12-03, of hockey: "no one really gives a fuck")
    caps.update({s: 0 for s in sports_flops.dropped_subs(rows)})
    return caps


def dropped(path: Path = ANALYTICS, log_path: Path = POSTED_LOG,
            ask=None) -> tuple[dict[str, str], dict[str, str]]:
    """({kind: why}, {subreddit: why}) this channel's own numbers say to
    stop making (shared/sports_flops): every judged post is filed under a
    kind, once, and a kind or a league that keeps flopping is dropped."""
    judged = _judged(path)
    kinds = sports_flops.classify([v["title"] for v in judged],
                                  ask or _brain) if judged else {}
    return (sports_flops.dropped_kinds(judged, kinds),
            sports_flops.dropped_subs(
                league_medians(judged, _sub_of(log_path))))


def track_record(path: Path = ANALYTICS,
                 log_path: Path = POSTED_LOG) -> str:
    """Our best and worst sports moments by views, and how each league
    does, for the picker, or ''."""
    judged = _judged(path)
    ours = sorted(judged, key=lambda v: str(v.get("published_at") or ""))
    ours = ours[-RECENT_N:]
    if len(ours) < 2 * SHOW_N:
        return ""
    ours.sort(key=lambda v: -int(v.get("views") or 0))
    row = lambda v: f"  {int(v.get('views') or 0):>6} views  {v['title']}"
    leagues = league_lines(judged, _sub_of(log_path))
    return ("\n\nWHAT THIS CHANNEL'S VIEWERS WATCHED (our own posts, "
            "older than two days, newest only). Most watched:\n"
            + "\n".join(row(v) for v in ours[:SHOW_N])
            + "\nLeast watched:\n"
            + "\n".join(row(v) for v in ours[-SHOW_N:])
            + ("\nHow each subreddit's posts have done for us:\n"
               + "\n".join(leagues) if leagues else "")
            + "\nWork out what the most watched have in common (who is "
            "in them, what happens, which league) and what the least "
            "watched have in common, and pick more of the first kind and "
            "fewer of the second; a league far below the others needs a "
            "moment far above its usual to earn a slot. This is a lean, "
            "not a rule: every rule above still holds.")


def in_scope(pool: list[dict]) -> list[dict]:
    """The posts that are Baller Bro's kind of sport (shared/sports_scope:
    American sports plus soccer), with each refusal printed. Code, not a
    brain: it holds whichever model is running."""
    out = []
    for c in pool:
        why = sports_scope.out_of_scope(c.get("sub"), c.get("post_title"))
        # A post whose own length is under the floor is never a cut
        # (2026-11-25: 7 of 17 slots went to posts of 5-13s, downloaded
        # and refused one by one while the post said its length all along)
        secs = float(c.get("seconds") or 0)
        why = why or (sports_scope.too_short(secs) if secs else "")
        # ...and one over the ceiling is never downloaded (it came back
        # as "download failed", twice, before it was dropped)
        if not why and secs > MAX_SOURCE_S:
            why = (f"too long: the post runs {secs:.0f}s "
                   f"(> {MAX_SOURCE_S}s)")
        if not why and (c.get("video") or {}).get("has_audio") is False:
            why = "no sound: the post says its video has no audio"
        if why:
            print(f"[sports] out of scope: r/{c.get('sub')} "
                  f"{str(c.get('post_title'))[:60]!r}: {why}", flush=True)
        else:
            out.append(c)
    return out


def not_english(info: dict) -> str:
    """Why a downloaded post's speech is not English, or '' (operator,
    2026-11-11: "no more videos that aren't English")."""
    raw = Path(info["path"])
    return sports_scope.not_english(raw, clip_edit.transcribe_words(raw))


_NAME = re.compile(r"\b([A-Z][a-z'\u2019.\-]+(?:\s+[A-Z][a-z'\u2019.\-]+)+)")


def who_in(c: dict) -> str:
    """The person a post is about, from its own title, when no brain named
    one: the first run of two or more capitalised words ("Keyshawn
    Bryant", "Rick Carlisle"). Never the subreddit (2026-11-16/17: with
    the picker down, `who` fell back to "nba" and the author anchored it
    as "Nba: Keyshawn Bryant Jumps OVER..." on a posted title). "" when
    the title names no one; an empty `who` anchors nothing."""
    m = _NAME.search(str(c.get("post_title") or ""))
    return m.group(1).strip() if m else ""


def by_shape(picks: list[dict]) -> list[dict]:
    """The picks in the order a run tries them: callouts and moments
    first, plain talk last, the brain's own order inside each (a lean,
    never a ban: a "talk" pick is still tried when the rest are spent)."""
    return sorted(picks, key=lambda c: SHAPE_RANK.get(c.get("shape"), 1))


def caps_brief(caps: dict[str, int]) -> str:
    """The run's per-subreddit caps, said to the picker (it was told "at
    most 4" whatever the caps were, so its picks past a cap of 1 or 0
    were thrown away and its strongest leagues stopped at 4)."""
    if not caps:
        return ""
    return ("\n\nPICKS PER SUBREDDIT THIS RUN (from our own numbers): "
            + ", ".join(f"r/{s} at most {k}" for s, k in sorted(caps.items()))
            + f"; every other subreddit at most {PER_SUB}.")


#: How many times the picker is asked again, in one pick, for the posts
#: it left out, when it returned fewer than were asked for.
TOP_UPS = 1
MORE = ("\n\nSECOND PASS: the best of this week's posts are already "
        "picked; these are the ones left. The run still needs more tries, "
        "so rank the best of THESE by the same rules. The hard skips "
        "still hold; nothing else is a reason to return fewer than N.")


def pick(pool: list[dict], n: int) -> list[dict]:
    pool = in_scope(pool)
    no_kinds, no_subs = dropped()
    for k, why in no_kinds.items():
        print(f"[sports] dropped kind {k}: {why}", flush=True)
    for s_, why in no_subs.items():
        print(f"[sports] dropped r/{s_}: {why}", flush=True)
    caps = sub_caps()
    system = (PICK_SYSTEM + sports_flops.brief(no_kinds, no_subs)
              + caps_brief(caps) + track_record())
    out, per = [], {}
    left = list(pool)
    for round_ in range(TOP_UPS + 1):
        left = [c for c in left
                if per.get(c["sub"], 0) < caps.get(c["sub"], PER_SUB)
                and not any(o["url"] == c["url"] for o in out)]
        want = n - len(out)
        if want <= 0 or not left:
            break
        lines = [f"[{i}] r/{c['sub']} {c['upvotes']} {c['platform']} "
                 f"{c['post_title']}" for i, c in enumerate(left)]
        got = _brain(f"N = {want}\n\n" + "\n".join(lines),
                     system + (MORE if round_ else "")) or {}
        before = len(out)
        for p in got.get("picks") or []:
            try:
                c = dict(left[int(p["i"])])
            except (KeyError, ValueError, IndexError, TypeError):
                continue
            if per.get(c["sub"], 0) >= caps.get(c["sub"], PER_SUB) or \
                    any(o["url"] == c["url"] for o in out):
                continue
            kind = str(p.get("kind") or "").strip()
            if kind in no_kinds:
                print(f"[sports] refused {c['post_title'][:60]!r}: a "
                      f"{kind}, and those keep flopping ({no_kinds[kind]})",
                      flush=True)
                continue
            c["kind"] = kind
            shape = str(p.get("shape") or "").strip().lower()
            c["shape"] = shape if shape in SHAPE_RANK else ""
            per[c["sub"]] = per.get(c["sub"], 0) + 1
            c["who"] = str(p.get("who") or "").strip() or who_in(c)
            c["why"] = str(p.get("why") or "").strip()
            c["story"] = str(p.get("story") or "").strip()
            out.append(c)
        if len(out) == before:
            break               # no brain, or nothing more it would cut
        if len(out) < n:
            print(f"[sports] the picker returned {len(out)} of {n} asked",
                  flush=True)
    if not out:
        # no brain answered: the most upvoted, spread across subs
        for c in sorted(pool, key=lambda c: -c["upvotes"]):
            if per.get(c["sub"], 0) < min(1, caps.get(c["sub"], 1)):
                per[c["sub"]] = 1
                out.append({**c, "who": who_in(c), "why": "most upvoted"})
        return out[: n * 2]
    return by_shape(out)[: n * 2]         # spares for downloads that fail


def found(query: str, who: str, n: int) -> list[dict]:
    """Candidates for `--find`: YouTube videos for `query` (any age, clip
    length), shaped like a Reddit pick, so one moment the operator names
    ("when Russ is talking about KD") can be cut as a sample."""
    from funnel import hot_clips
    if re.match(r"https?://", query.strip()):
        # ONE SOURCE BY ITS ADDRESS: re-cutting a post that went out (a
        # search finds the same talk from another show)
        u = query.strip()
        return [{"sub": "youtube" if "youtu" in u else "reddit",
                 "credit": "the original uploader", "who": who or u,
                 "why": "named by the operator",
                 "post_title": who or u, "upvotes": 0, "url": u,
                 "media": u, "permalink": u}]
    # Reddit's own video posts first: v.redd.it serves them when YouTube
    # and the free converters refuse the runner (2026-10-21)
    reddit = [{"sub": r["sub"] or "reddit", "credit": f"r/{r['sub']}",
               "who": who or query, "why": "named by the operator",
               "post_title": r["post_title"], "upvotes": 0,
               "url": r["permalink"], "media": r["media"],
               "permalink": r["permalink"]}
              for r in hot_clips.reddit_videos(query, limit=25)
              # Reddit's search matches loosely ("Kobe 81 points" returned a
              # HistoryMemes post): the post must name who it is about
              if (who or query).split()[-1].lower() in r["post_title"].lower()
              ][:n]
    return reddit + [{"sub": "youtube", "credit": v.get("channel") or "YouTube",
             "who": who or query, "why": "named by the operator",
             "post_title": v["title"], "upvotes": 0, "url": v["url"],
             "permalink": v["url"]}
            for v in hot_clips.youtube(query, days=365 * 15, n=n,
                                       max_s=MAX_SOURCE_S)]


def _sound_and_picture(path: Path) -> bool:
    """ffprobe reads a picture AND a sound stream from `path`."""
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "quiet", "-show_entries", "stream=codec_type",
             "-of", "csv=p=0", str(path)], text=True, timeout=30)
    except Exception:  # noqa: BLE001
        return False
    kinds = set(out.split())
    return {"video", "audio"} <= kinds


def _saved_anyway(url: str, work: Path, title: str) -> dict | None:
    """The file yt-dlp DID save before `clip_edit.download` raised on the
    line of meta beside it (an X post whose title or uploader breaks the
    five tab-separated fields is a ValueError with the mp4 on disk), when
    it holds picture and sound and is clip length."""
    import hashlib
    raw = work / f"raw_{hashlib.sha1(url.encode()).hexdigest()[:10]}.mp4"
    if not raw.exists() or not _sound_and_picture(raw):
        return None
    secs = _dur(raw)
    if not 0 < secs <= MAX_SOURCE_S:
        return None
    return {"path": raw, "title": title, "duration": secs, "url": url}


def _reddit_direct(c: dict, work: Path, look_up: bool) -> dict | None:
    """A Reddit-hosted video straight from v.redd.it, from the post's own
    record (kept at discovery; asked for by permalink when `look_up`)."""
    rec = c.get("video") if isinstance(c.get("video"), dict) else {}
    media = c.get("media", "")
    if look_up and not rec:
        rec = reddit_video.lookup(c.get("permalink") or c.get("url") or "")
        if not rec:
            return None
    if not (rec or reddit_video.video_id(media)):
        return None
    stem = re.sub(r"\W+", "", media or rec.get("fallback") or
                  rec.get("hls") or "")[-16:]
    return reddit_video.fetch(media, work / f"rv_{stem}.mp4", rec=rec,
                              title=c["post_title"], max_s=MAX_SOURCE_S,
                              want_audio=True)


def fetch(c: dict, work: Path) -> dict | None:
    """The post's video, or None. DOWNLOADS THAT NEED NOBODY'S LEAVE
    (2026-12-15: "yt-dlp refused https://www.reddit.com/r/..." on most
    Reddit posts, on every Streamable and X post, 35 posts in the refused
    ledger for "download failed" alone): a Reddit video is read from
    v.redd.it by the addresses its own post gives, a Streamable from
    Streamable's public API, and yt-dlp is one route among them. Every
    direct route keeps a file only with picture AND sound."""
    if c.get("sub") == "youtube":
        # yt-dlp is refused from GitHub's runners; the converters are not
        from funnel import find_footage
        stem = re.sub(r"\W+", "", c["url"])[-12:]
        p = find_footage.download(c["url"], work / f"yt_{stem}.mp4")
        return {"path": str(p), "title": c["post_title"]} if p else None
    media = c.get("media", "")
    if isinstance(c.get("video"), dict) and c["video"]:
        # the post said where its files are: no reddit.com, no guessing
        got = _reddit_direct(c, work, look_up=False)
        if got:
            return got
    try:
        return clip_edit.download(c["url"], work, max_s=MAX_SOURCE_S)
    except Exception as e:  # noqa: BLE001
        print(f"[sports] yt-dlp refused {c['url']} ({type(e).__name__})",
              flush=True)
    got = _saved_anyway(c["url"], work, c["post_title"])
    if got:
        return got
    if "streamable.com" in media:
        from funnel import find_footage, streamable
        stem = re.sub(r"\W+", "", media)[-12:]
        got = streamable.fetch(media, work / f"sa_{stem}.mp4",
                               title=c["post_title"], max_s=MAX_SOURCE_S)
        if got:
            return got
        p = find_footage.download(media, work / f"st_{stem}.mp4")
        return {"path": str(p), "title": c["post_title"]} if p else None
    if c.get("video"):
        return None             # its own record was tried first, above
    if reddit_video.video_id(media):
        got = _reddit_direct(c, work, look_up=False)    # guessed names
        if got:
            return got
    if reddit_video.video_id(media) or "reddit.com/r/" in str(c.get("url")):
        # ask for the post's own record by its permalink
        return _reddit_direct(c, work, look_up=True)
    return None


THEIR_EDIT = ("someone else's edit: the footage already carries burned-in "
              "captions of what is said")     # or their title box


def their_edit(info: dict) -> str:
    """Why a downloaded post is another creator's finished edit, or ''.
    BEFORE the author and the render, not after (2026-12-15: 62 posts in
    the refused ledger for this one reason, each found only once the post
    had been authored, cut, b-rolled and rendered: minutes of a slot each,
    the largest single way a try was lost). The same reading the render
    did (`clip_edit.own_captions`: the frames show the words while they
    are said), on the downloaded post, with the transcript the language
    check already made."""
    raw = Path(info["path"])
    try:
        words = clip_edit.transcribe_words(raw)
        if clip_edit.own_captions(raw, words):
            return THEIR_EDIT
    except Exception:  # noqa: BLE001 — unread: the render reads it again
        pass
    # ...or a title someone typed over it, there from the first second to
    # the last (it says nothing that is spoken, so the reading above never
    # sees it; the judge refused two of those a run after two renders)
    return THEIR_EDIT if clip_edit.title_box(raw) else ""


def clean_source(c: dict, info: dict, work: Path) -> dict | None:
    """The CLEAN ORIGINAL of a post refused as `THEIR_EDIT`, as an `info`
    to cut in the post's place, or None (the refusal stands). 2026-12-16:
    7 of a run's 14 skipped posts were team and fan accounts' captioned
    re-edits of real press conferences and broadcasts (Jordan, Spoelstra,
    Bryce Young, Canales). `funnel/clean_source.py` searches for the
    original and uses one only when its own transcript PROVES it is the
    same moment; here it must also pass every check the post had to, and
    the caption check STRICTLY: a candidate whose frames cannot be read is
    not used (the post's own unread frames are left to the render). The
    original's address goes on `c["original"]`, for the description and
    the run's report. Never raises."""
    def fit(cand: dict) -> str:
        why = unfit(cand) or too_short(cand) or not_english(cand)
        if why:
            return why
        try:
            raw = Path(cand["path"])
            if (clip_edit.own_captions(raw, clip_edit.transcribe_words(raw))
                    or clip_edit.title_box(raw)):
                return THEIR_EDIT
        except Exception as e:  # noqa: BLE001
            return f"unread: its captions could not be checked ({type(e).__name__})"
        return ""
    try:
        from funnel import clean_source as cs
        got = cs.find(c.get("post_title") or "", c.get("who") or "",
                      clip_edit.transcribe_words(Path(info["path"])), work,
                      transcribe=clip_edit.transcribe_words, fit=fit,
                      avoid=[c.get("url"), c.get("media"),
                             c.get("permalink")],
                      max_s=MAX_SOURCE_S)
    except Exception as e:  # noqa: BLE001
        print(f"[source] no clean original for "
              f"{str(c.get('post_title'))[:60]!r}: {type(e).__name__}",
              flush=True)
        return None
    if got:
        c["original"] = got["original"]
    return got


def too_short(info: dict) -> str:
    """Why a downloaded post is too short to cut, or ''."""
    secs = _dur(Path(info["path"]))
    if 0 < secs < MIN_SOURCE_S:
        return f"too short: the post runs {secs:.1f}s (< {MIN_SOURCE_S:.0f}s)"
    return ""


# 2026-10-13: a Mike Evans post ended on a Marin Health sponsor card, a
# coloured wipe then a logo held for two seconds; the editor cut it in and
# the gate held the render as a freeze. A post that ENDS on a still
# stretch has its tail cut off, wipe and all.
TAIL_FREEZE_S = 1.0     # a still this long that runs to the end is a card
CARD_LEAD_S = 0.6       # the wipe that brings a card in (measured: 0.3-0.4s)


def unfit(info: dict) -> str:
    """Make a downloaded post fit to cut, or say why it never can be.
    Trims a frozen card off its end (`info["path"]` becomes the trimmed
    file) and refuses a post with no sound: the cut is captioned from what
    is said, and whisper cannot open a file with no audio track at all
    (a Ruben Dias post died in the render that way, 2026-10-13)."""
    path = Path(info["path"])
    if not _has_audio(path):
        return "no sound: the post has no audio track"
    end = _card_starts(path)
    if end:
        trimmed = path.with_name(path.stem + ".nocard" + path.suffix)
        try:
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(path), "-t",
                 f"{end:.2f}", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "18", "-c:a", "aac", str(trimmed)],
                check=True, timeout=300)
            info["path"] = str(trimmed)
            info["trimmed_card_at"] = round(end, 2)
        except Exception:  # noqa: BLE001 — untrimmed still goes to the gate
            pass
    return ""


def _has_audio(path: Path) -> bool:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "quiet", "-select_streams", "a",
             "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
            text=True, timeout=30)
    except Exception:  # noqa: BLE001 — unprobed: let the render decide
        return True
    return bool(out.strip())


def _card_starts(path: Path) -> float:
    """Where a still card that runs to the end of the post begins, backed
    up past the wipe that brings it in, or 0.0 when the post has none. A
    wipe over half the frame scores too low for scene detection to find,
    so the lead is a fixed margin: at worst the cut loses half a second
    of the post's end, never shows a logo."""
    dur = _dur(path)
    if dur <= 0:
        return 0.0
    try:
        log = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(path), "-an", "-vf",
             f"freezedetect=n=0.003:d={TAIL_FREEZE_S}", "-f", "null", "-"],
            capture_output=True, text=True, timeout=300).stderr
    except Exception:  # noqa: BLE001
        return 0.0
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", log)]
    if not starts:
        return 0.0
    at = starts[-1]
    if len(ends) >= len(starts) and ends[-1] < dur - 0.3:
        return 0.0              # the last still ended: the post moves again
    if at < dur * 0.5:
        return 0.0              # a long still post, not a card on its end
    return max(0.0, at - CARD_LEAD_S)


def _dur(path: Path) -> float:
    try:
        return float(subprocess.check_output(
            ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)], text=True, timeout=30).strip())
    except Exception:  # noqa: BLE001
        return 0.0


# How long the clip itself may run before what follows it (operator,
# 2026-10-22: "they skate around the ice for 30 seconds ... I would swipe
# away, I wouldn't even get to make it to the tribute part. So shorten
# some of those beginning clips up"). A story's song and montage come
# after FRONT_MAX_S; a clip on its own runs at most CLIP_MAX_S. What goes
# is the START: the payoff and its reaction are at the end.
FRONT_MAX_S = 25.0
CLIP_MAX_S = 40.0
# ...unless the clip IS a list or a story that only makes sense whole
# (operator, 2026-12-03, of Shaq naming his five centers: the 52-second
# list was refused for running past CLIP_MAX_S, the author's window kept
# only the last two names, and the clip opened on "One would be Bill
# Russell" and jumped to the fifth). The brain says so (`whole`); a clip
# with no montage after it may then run to WHOLE_MAX_S.
WHOLE_MAX_S = 55.0
# a sentence start this far past the cap is still taken; one later than
# that would cut most of the clip away (a cheer with no words for 17s left
# Gaudreau's kids 8 seconds), so the cut starts at the cap instead
SNAP_S = 5.0


def trim_front(edit: dict, words: list[dict], dur: float) -> dict:
    """Move the cut's start forward until the clip fits its cap, onto the
    first sentence that begins within SNAP_S of it (a word after a pause
    or after . ? !), so it never opens mid-sentence. The end is never
    moved, and the clip keeps at least FRONT/CLIP_MAX_S - SNAP_S."""
    cut = edit.get("cut") or {"start": 0.0, "end": dur}
    lo, hi = float(cut.get("start") or 0.0), float(cut.get("end") or dur)
    cap = FRONT_MAX_S if edit.get("outro") else CLIP_MAX_S
    if hi - lo <= cap:
        return edit
    want = hi - cap
    starts = [w["s"] for i, w in enumerate(words or [])
              if want + 0.3 <= w["s"] <= want + SNAP_S
              and (i == 0 or w["s"] - words[i - 1]["e"] >= 0.5
                   or str(words[i - 1]["w"]).rstrip()[-1:] in ".?!")]
    new = max(lo, starts[0] - 0.3) if starts else want
    edit["cut"] = {"start": round(new, 2), "end": round(hi, 2)}
    return edit


def sentences(words: list[dict]) -> list[dict]:
    """The transcript as sentences: a break after . ? ! or a pause of
    PAUSE_S. Each is {"s", "e", "text"}."""
    out, cur = [], []
    for i, w in enumerate(words or []):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        end = str(w["w"]).rstrip()[-1:] in ".?!"
        gap = nxt is not None and float(nxt["s"]) - float(w["e"]) >= PAUSE_S
        if end or gap or nxt is None:
            out.append({"s": float(cur[0]["s"]), "e": float(cur[-1]["e"]),
                        "text": " ".join(str(x["w"]).strip() for x in cur)})
            cur = []
    return out


PAUSE_S = 0.6
THOUGHT_SYSTEM = """You choose where a sports clip STARTS and ENDS, from its
transcript, so it is one whole thought. The operator, of a tribute that
ended on "one of my great mentors was Joe Morgan" and cut to the montage:
"why didn't we cut it before he gets to talking about this Joe Morgan
guy?" A clip that ends by starting something new (a new story, a name it
never explains, "let me tell you...", half an anecdote) feels broken.

You get the numbered sentences [i] [start-end] of the WHOLE source, the
post's title, and what plays AFTER the clip (the montage, or nothing).
Pick the FIRST and LAST sentence to keep:
- FIRST opens a thought a stranger can follow: the question, the setup,
  the start of what they are saying. Never mid-sentence, never mid-story.
  Never a throat-clear, a greeting, a thank-you or a pleasantry ("Well,
  you know", "I have so much respect for"): when the thought opens with
  one, FIRST is the next sentence a stranger can follow, so the first two
  seconds already say something. A long preamble before the line the clip
  exists for is left out when the line stands without it.
- LAST closes a thought: the line that lands (the payoff, the emotional
  line, the joke, the answer) and its reaction. NEVER a sentence that
  begins a new story, tangent or name that the clip then does not finish.
  When what follows is a montage of the subject, end on the strongest
  line ABOUT that subject, so the cut into the montage feels earned.
- Everything between them is kept, and it must run at most CAP seconds
  (last end - first start). Prefer a shorter, complete thought to a
  longer one with a loose end.
- A LIST ("my top five", "three reasons") or a story is kept WHOLE: never
  start partway through it, never skip its middle. When it only fits in
  more than CAP seconds, set "whole": true and it may run to WHOLE
  seconds; never cut a list down to its last items.
- Name the PAYOFF: the one sentence the whole clip exists for (the
  quote in the title, the punchline, the answer, the line people will
  repeat). The clip ENDS ON IT: LAST is the payoff, or at most one short
  line of reaction straight after it (the laugh, "that's it", the room).
  Never explanation, a reporter's next question, a wrap-up or a new
  topic after it (the judge, over and over: "the ending runs past the
  punchline into a reporter question", "about 25s of ordinary teammate
  praise after the payoff dilutes it", "end on 'I mean that
  respectfully' and trim the trailing 'go'"). LAST is always a FINISHED
  sentence: never one that stops on "but", "and", "because" or a comma.
- "hold" is how many seconds to stay on them after LAST, 0.5 to 2.5:
  longer only when there is a real reaction to see or hear (a laugh, a
  stunned room), short when they simply stop talking.
- When THE JUDGE ON THE LAST CUT is given, that cut was refused: where it
  says how the clip should end, end it there.
Return ONLY JSON: {"first": <int>, "last": <int>, "payoff": <int>,
"hold": <number>, "whole": <bool>, "why": "<one line>"}"""

# the beat after the line that lands, when the brain names none
END_HOLD_S = 0.6
HOLD_MAX_S = 2.5
# how much may still be said after the payoff line: its reaction, not
# another thought
AFTER_PAYOFF_S = 4.0
# how far an end may move later to finish the sentence it is in
FINISH_S = 5.0
END_SLOP_S = 0.4         # a word "ends" this far past the file: timing error
# wordless footage a talking cut keeps after its last word or its last hit
TAIL_MAX_S = 3.0
# a cut with fewer words than this is not someone talking: its payoff is
# in the picture, and words cannot say where it ends
TALK_WORDS = 8
_ENDING = re.compile(
    r"\bend(s|ed|ing)?\b|\btrail|\btail\b|mid-?\s?sentence|after the peak"
    r"|\bpayoff\b|cut(s)? off|fizzle|fade(s)? out", re.I)


def ending_notes(notes: str) -> str:
    """The lines of a refused cut's verdict that are about how it ENDS."""
    return "\n".join(x.strip() for x in str(notes or "").splitlines()
                     if x.strip().startswith(("Problem:", "Fix:", "Verdict:"))
                     and _ENDING.search(x))


def whole_thought(c: dict, edit: dict, words: list[dict], dur: float,
                  notes: str = "") -> dict:
    """The cut STARTS and ENDS on a whole thought, read by the brain from
    the transcript; the author's window and trim_front only cut by seconds.
    No brain or an answer that breaks the cap: the cut stays as it was.

    The brain names the PAYOFF line and the cut ends on it: what it keeps
    after the payoff is held to AFTER_PAYOFF_S in code. `notes` is a
    refused cut's verdict; what the judge said of the ending reaches the
    brain that decides the ending (it used to reach only the author, whose
    end this pass then overwrote from the transcript alone)."""
    sents = sentences(words)
    if len(sents) < 2:
        return edit
    cap = FRONT_MAX_S if edit.get("outro") else CLIP_MAX_S
    big = cap if edit.get("outro") else WHOLE_MAX_S
    o = edit.get("outro") or {}
    after = (f"a montage of {o.get('shows') or o.get('who')}" if o
             else "nothing (the clip is the whole video)")
    cut = edit.get("cut") or {}
    user = (f"TITLE: {c.get('post_title')}\nAFTER THE CLIP: {after}\n"
            f"CAP: {cap:.0f} seconds\nWHOLE: {big:.0f} seconds\n"
            f"THE AUTHOR'S WINDOW: "
            f"{float(cut.get('start') or 0):.1f}-"
            f"{float(cut.get('end') or dur):.1f}s\n"
            + (f"THE JUDGE ON THE LAST CUT (refused):\n{said}\n"
               if (said := ending_notes(notes)) else "")
            + "\n"
            + "\n".join(f"[{i}] [{x['s']:.1f}-{x['e']:.1f}] {x['text']}"
                        for i, x in enumerate(sents)))
    got, a, b = {}, -1, -1
    for _ in range(2):
        # an answer past its cap is sent back once with its own length,
        # instead of silently keeping the author's window
        got = _brain(user, THOUGHT_SYSTEM) or {}
        try:
            a, b = int(got["first"]), int(got["last"])
        except (KeyError, TypeError, ValueError):
            return edit
        limit = big if got.get("whole") is True else cap
        if 0 <= a <= b < len(sents) and \
                sents[b]["e"] - sents[a]["s"] <= limit + 1.0:
            break
        print(f"[cut] whole thought refused: {got}", flush=True)
        if not (0 <= a <= b < len(sents)):
            return edit
        user += (f"\n\nYOUR ANSWER [{a}]-[{b}] RUNS "
                 f"{sents[b]['e'] - sents[a]['s']:.0f}s, over "
                 f"{limit:.0f}s. Answer again within the limit.")
    else:
        return edit
    lo = max(0.0, sents[a]["s"] - 0.25)
    if a:
        lo = max(lo, sents[a - 1]["e"])
    # NOTHING FLAT AFTER THE PEAK: the cut ends on the payoff the brain
    # named, with at most a line of reaction after it
    try:
        pay = min(b, max(a, int(got.get("payoff"))))
    except (TypeError, ValueError):
        pay = b
    floor = float(sports_scope.policy().get("min_cut_s") or 0)
    if sents[b]["e"] - sents[pay]["e"] > AFTER_PAYOFF_S:
        keep = max(j for j in range(pay, b + 1)
                   if sents[j]["e"] - sents[pay]["e"] <= AFTER_PAYOFF_S)
        if sents[keep]["e"] + END_HOLD_S - lo >= floor:
            print(f"[cut] {sents[b]['e'] - sents[pay]['e']:.1f}s ran on "
                  f"after the payoff \"{sents[pay]['text'][-40:]}\" — "
                  f"the cut ends at [{keep}]", flush=True)
            b = keep
    try:
        hold = min(HOLD_MAX_S, max(0.5, float(got.get("hold"))))
    except (TypeError, ValueError):
        hold = END_HOLD_S
    hi = min(dur, sents[b]["e"] + hold)
    if b + 1 < len(sents):
        # short of the next line, so the render does not hear someone
        # "still talking" at the end and carry the cut into it
        hi = min(hi, max(sents[b]["e"] + 0.05, sents[b + 1]["s"] - 0.3))
    edit["cut"] = {"start": round(lo, 2), "end": round(hi, 2)}
    print(f"[cut] whole thought {lo:.1f}-{hi:.1f}s: \"{sents[a]['text'][:40]}"
          f"\" ... \"{sents[b]['text'][-50:]}\" ({got.get('why', '')})",
          flush=True)
    return edit


#: Words a speaker starts on before saying anything: "Like I say, man,",
#: "Yeah, I mean, you know,", "Well, look,".
FILLER = frozenset("""like i say said mean man you know well look so yeah
yes no oh okay ok right see hey listen honestly bro dude uh um and but as
again just""".split())
FILLER_WORDS = 5          # more than this is a clause, not a warm-up
FILLER_S = 2.0


def throat_clearing(words: list[dict], s0: float, lo: float) -> bool:
    """Is everything a sentence says between its start `s0` and `lo` a
    warm-up (the judge, 2026-12-21, of Bucky Irving: "the hook is filler
    ('like I say, man')"; the pass that chose the cut had opened on "I
    live and breathe football" and the mid-sentence rule moved it back)?
    Only filler words, few of them, quick, and ending on a comma."""
    head = [w for w in words or []
            if s0 - 0.05 <= float(w["s"]) and float(w["e"]) <= lo + 0.15]
    if not head or len(head) > FILLER_WORDS \
            or float(head[-1]["e"]) - float(head[0]["s"]) > FILLER_S:
        return False
    if not str(head[-1]["w"]).rstrip().endswith(","):
        return False
    return all(re.sub(r"[^a-z]", "", str(w["w"]).lower()) in FILLER
               for w in head)


def hold_length(edit: dict, words: list[dict], dur: float,
                min_s: float | None = None) -> dict:
    """The cut runs at least the registry's `min_cut_s` (operator,
    2026-11-11: "some clips were like 2 seconds long. Some clips cut out
    the best part"). A fallback model picked Tomlin's 1.9 seconds out of a
    44-second answer and nothing in code said no. Whatever window the
    author and the whole-thought pass chose, a short one is widened: its
    start moves back to earlier sentence starts (the setup), then its end
    forward (never past a broadcast card), until it is long enough. The
    end the brain chose stays inside the cut, so a payoff is never lost."""
    floor = float(sports_scope.policy().get("min_cut_s") or 0) \
        if min_s is None else float(min_s)
    cut = edit.get("cut") or {"start": 0.0, "end": dur}
    lo = float(cut.get("start") or 0.0)
    hi = float(cut.get("end") or dur)
    # never open mid-sentence: a start inside a sentence moves back to the
    # start of that sentence (Brisker opened on "baby in the quarterback",
    # Dan Campbell on "we don't know anything else")
    for sent in sentences(words):
        if sent["s"] + 0.2 < lo < sent["e"]:
            if throat_clearing(words, sent["s"], lo):
                print("[cut] opens after the speaker's throat-clearing — "
                      f"left at {lo:.1f}s", flush=True)
                break
            lo = max(0.0, sent["s"] - 0.25)
            print(f"[cut] opened mid-sentence — moved back to {lo:.1f}s",
                  flush=True)
            edit["cut"] = cut = {"start": round(lo, 2), "end": round(hi, 2)}
            break
    if hi - lo >= floor or dur <= 0:
        return edit
    cap = min(dur, float(edit.get("card_at") or dur))
    for sent in reversed(sentences(words)):
        if hi - lo >= floor:
            break
        if sent["s"] < lo - 0.1:
            lo = max(0.0, sent["s"] - 0.25)
    if hi - lo < floor:
        lo = max(0.0, hi - floor)
    if hi - lo < floor:
        later = [x["e"] for x in sentences(words)
                 if x["e"] > hi and x["e"] + 0.6 <= cap
                 and x["e"] + 0.6 - lo >= floor]
        hi = min(cap, later[0] + 0.6) if later else min(cap, lo + floor)
    print(f"[cut] too short ({float(cut.get('end') or dur) - float(cut.get('start') or 0):.1f}s)"
          f" — widened to {lo:.1f}-{hi:.1f}s", flush=True)
    edit["cut"] = {"start": round(lo, 2), "end": round(hi, 2)}
    return edit


def _closes(ws: list[dict], i: int) -> bool:
    """Word `i` is somewhere a line can land: it carries . ? ! or it is
    followed by a pause (or the end of the source) and is not a word a
    sentence cannot end on."""
    if clip_edit.ends_sentence(ws[i]):
        return True
    if clip_edit.dangles(ws[i]):
        return False
    return i + 1 >= len(ws) or \
        float(ws[i + 1]["s"]) - float(ws[i]["e"]) >= PAUSE_S


def land_ending(edit: dict, words: list[dict], dur: float,
                min_s: float | None = None) -> dict:
    """The cut ENDS ON ITS PAYOFF, whoever chose the end (2026-12-15: the
    judge's `payoff` averaged 1.0 of 3 over 264 sports cuts, its notes
    "ends on 'It's frustrating, but' instead of landing the quote", "ends
    mid-sentence on 'YOU KNOW WHAT'", "it ends on about 5s of security
    standing on an empty court"). The whole-thought pass ends on a
    sentence only when a brain answers within its cap; the author's
    window, `hold_length`'s widening and a card's edge all end a cut by
    the second. So, last of all and in code:

    - an end inside a sentence, or on a word a line cannot land on ("but",
      a comma), moves LATER to the end of that sentence when it comes
      within FINISH_S (never past a broadcast card or the length a clip
      may run), else BACK to the last sentence that finished;
    - a talking cut that runs on with nobody speaking keeps TAIL_MAX_S
      after its last word or its last hit, no more;
    - the beat after the last line is END_HOLD_S, never the start of the
      next one.
    It never leaves a cut shorter than the registry's `min_cut_s`."""
    tk = edit.get("take")
    if isinstance(tk, dict) and tk.get("close") and not tk.get("close_on"):
        # THE CUT ENDS ON OUR SENTENCE: `take.make_room` carried its end
        # past the (already landed) payoff for the closing line, with the
        # source ducked under it. Trimming that back to TAIL_MAX_S after
        # the last word is what left "the cut ends 3.0s after the payoff;
        # the take needs 5.4s" (2026-12-15, three closes). The editor
        # hands back whatever the voiced line does not use.
        return edit
    floor = float(sports_scope.policy().get("min_cut_s") or 0) \
        if min_s is None else float(min_s)
    cut = edit.get("cut") or {"start": 0.0, "end": dur}
    lo = float(cut.get("start") or 0.0)
    hi = float(cut.get("end") or dur)
    ws = sorted((w for w in words or []
                 if float(w.get("e", 0)) > float(w.get("s", 0))),
                key=lambda w: w["s"])
    inside = [i for i, w in enumerate(ws)
              if w["s"] < hi - 0.05 and w["e"] > lo]
    if not inside:
        return edit
    cap = min(dur, float(edit.get("card_at") or dur))
    longest = (FRONT_MAX_S + FINISH_S) if edit.get("outro") else WHOLE_MAX_S

    def after(i: int) -> float:
        e = ws[i]["e"] + END_HOLD_S
        if i + 1 < len(ws):
            e = min(e, max(ws[i]["e"] + 0.05, ws[i + 1]["s"] - 0.3))
        return min(cap, e)

    k, new = inside[-1], hi
    if ws[k]["e"] > hi + 0.05 or not _closes(ws, k):
        fwd = next((i for i in range(k, len(ws))
                    if _closes(ws, i) or ws[i]["e"] > hi + FINISH_S), None)
        # THE LAST WORD OF THE VIDEO IS NOT PAST ITS END (2026-12-16,
        # Bucky Irving: the quote the post is named for ended on "...each
        # and every day." 0.1s after the file did by the transcript's
        # clock, so the sentence "could not be finished" and the cut went
        # BACK 5.7s to "man."; the judge, three times: "ends ... instead
        # of the walk-away quote it promises"). A word's end is the
        # transcript's guess to within END_SLOP_S.
        if fwd is not None and (ws[fwd]["e"] > hi + FINISH_S
                                or ws[fwd]["e"] > cap + END_SLOP_S
                                or after(fwd) - lo > longest):
            fwd = None
        back = next((i for i in range(k - 1, inside[0] - 1, -1)
                     if _closes(ws, i) and after(i) - lo >= floor), None)
        to = fwd if fwd is not None else back
        if to is None:
            print(f"[cut] ends mid-sentence on \"{ws[k]['w']}\" and no "
                  f"sentence ends near it — left at {hi:.1f}s", flush=True)
        else:
            new, k = after(to), to
            print(f"[cut] ended mid-sentence at {hi:.1f}s — now "
                  f"{new:.1f}s, on \"{ws[to]['w']}\"", flush=True)
    hits = [float(m.get("at") or 0) for m in edit.get("moves") or []
            if isinstance(m, dict)]
    last = max([ws[k]["e"]] + [t for t in hits if lo <= t <= new])
    if len(inside) >= TALK_WORDS and new - last > TAIL_MAX_S:
        trimmed = max(last + TAIL_MAX_S, lo + floor)
        if trimmed < new - 0.05:
            print(f"[cut] {new - last:.1f}s ran on after the last line — "
                  f"it ends at {trimmed:.1f}s", flush=True)
            new = trimmed
    if abs(new - hi) > 0.01:
        edit["cut"] = {"start": round(lo, 2), "end": round(new, 2)}
    return edit


TAIL_S = 8.0              # how far back from the end to look for a card
CARD_LOOK = ("the moment itself: people, players, coaches, a broadcast "
             "studio, the crowd, the game. NOT a network logo, a show's "
             "bumper or title card, a sponsor card, a graphic or an end "
             "screen")


def _cuts_in(raw: Path, lo: float, hi: float) -> list[float]:
    """Scene changes between lo and hi seconds of `raw`."""
    from funnel.find_footage import SCENE
    try:
        log = subprocess.run(
            ["ffmpeg", "-v", "info", "-ss", f"{lo:.2f}", "-t",
             f"{hi - lo:.2f}", "-i", str(raw), "-an", "-vf",
             f"scale=320:-2,select='gt(scene,{SCENE})',showinfo",
             "-f", "null", "-"],
            capture_output=True, text=True, timeout=120).stderr
    except Exception:  # noqa: BLE001
        return []
    return sorted(lo + float(x) for x in re.findall(r"pts_time:([\d.]+)",
                                                    log))


def end_card(raw: Path, edit: dict, work: Path) -> dict:
    """The cut never ENDS on the broadcast's own card (operator,
    2026-10-28: "we won't play clips that don't make sense"; the sample
    of Charles Barkley and Shaq ran four seconds into ESPN's logo and the
    "Tip-Off presented by Lilly" bumper). Each shot in the last TAIL_S
    seconds is shown to the brain; the cut ends where the first one that
    is a logo, bumper or card begins. No brain: as it was."""
    from funnel import find_footage
    cut = edit.get("cut") or {}
    try:
        lo, hi = float(cut["start"]), float(cut["end"])
    except (KeyError, TypeError, ValueError):
        return edit
    starts = [t for t in _cuts_in(raw, max(lo, hi - TAIL_S), hi)
              if t - lo >= 10.0 and hi - t >= 0.5]
    if not starts:
        return edit
    work.mkdir(parents=True, exist_ok=True)
    panels = []
    for i, (a, b) in enumerate(zip(starts, starts[1:] + [hi])):
        fr = find_footage._frame(raw, (a + b) / 2, work / f"tail{i}.png")
        if fr:
            panels.append((i, fr))
    from shared import shot_relevance
    got = shot_relevance.judge_panels([(i, p, CARD_LOOK) for i, p in panels],
                                      title="the last seconds of a clip")
    if not got:
        return edit
    for i, a in enumerate(starts):
        if i in got and not got[i].get("depicts", True):
            print(f"[sports] the cut ran into a card at {a:.1f}s "
                  f"({got[i].get('why', '')[:80]}) — it ends there",
                  flush=True)
            edit["cut"] = {"start": round(lo, 2), "end": round(a - 0.05, 2)}
            edit["card_at"] = round(a, 2)
            break
    return edit


# THE CAPTION SAYS THE WORD THAT WAS SAID (the judge, 2026-12-16, four
# times of Damian Lillard on a blood clot he does not have: "the payoff
# caption says 'CLOCK' instead of 'clot'"). The transcript is a machine's,
# and what it mishears is what the clip is ABOUT: a name, a team, the
# title's own word. The title is read beside it once a post, and a phrase
# is respelled only where code agrees it is the same sounds.
HEARD_SYSTEM = """You proofread the MACHINE transcript of a sports clip
against the post's title. Speech-to-text mishears names (players, coaches,
teams, places) and the words the story turns on ("blood clock" for "blood
clot"). Find ONLY those: a word you are sure was misheard, from the title
or from who and what the clip is about.
- "heard": two to four words copied EXACTLY from the transcript, the wrong
  word among them. "right": the same words with only the misheard word
  respelled. The same number of words.
- Never rephrase, never fix grammar, slang, filler or a swear word, never
  add or drop a word. A word that is merely odd stays.
- Nothing misheard: an empty list. That is the usual answer.
Return ONLY JSON: {"fixes": [{"heard": "...", "right": "..."}]}"""
HEARD_MAX = 6            # more respellings than this is a rewrite
HEARD_ALIKE = 0.5        # how alike the two spellings sound, 0-1
_BARE = re.compile(r"[^a-z0-9']+")


def _bare(w) -> str:
    return _BARE.sub("", str(w).lower())


def respell(words: list[dict], fixes) -> tuple[list[dict], list]:
    """`words` with each checked fix applied wherever its phrase is said,
    and what was changed [(heard, right)]. A fix is kept only when it is
    2-4 words, the same count both sides, and every word it changes is
    spelled like the one it replaces (HEARD_ALIKE): a respelling of what
    was heard, never a new word."""
    import difflib
    out = [dict(w) for w in words or []]
    bare = [_bare(w["w"]) for w in out]
    done = []
    for f in (fixes if isinstance(fixes, list) else [])[:HEARD_MAX]:
        if not isinstance(f, dict):
            continue
        h = [_bare(x) for x in str(f.get("heard") or "").split()]
        r = [x.strip(" .,!?;:\"") for x in str(f.get("right") or "").split()]
        if not (2 <= len(h) == len(r) <= 4) or not all(h) or not all(r):
            continue
        diff = [(a, b) for a, b in zip(h, r) if a != _bare(b)]
        if not diff or any(difflib.SequenceMatcher(
                None, a, _bare(b)).ratio() < HEARD_ALIKE for a, b in diff):
            continue
        hit = False
        for i in range(len(bare) - len(h) + 1):
            if bare[i:i + len(h)] != h:
                continue
            for j, new in enumerate(r):
                if bare[i + j] == _bare(new):
                    continue
                old = str(out[i + j]["w"])
                lead = old[:len(old) - len(old.lstrip())]
                core = old.strip()
                tail = core[len(core.rstrip(".,!?;:\"")):]
                out[i + j]["w"] = lead + new + tail
                bare[i + j] = _bare(new)
            hit = True
        if hit:
            done.append((" ".join(h), " ".join(r)))
    return out, done


def heard_right(c: dict, words: list[dict]) -> list[dict]:
    """The transcript with what it misheard respelled, asked once a post
    (the answer rides on the post). No brain, no answer: as it was."""
    if not words:
        return words
    if "_heard" not in c:
        got = _brain(f"TITLE: {c.get('post_title')}\nWHO: {c.get('who')}\n\n"
                     "TRANSCRIPT:\n" + " ".join(
                         str(w["w"]).strip() for w in words), HEARD_SYSTEM)
        c["_heard"] = (got or {}).get("fixes") if isinstance(got, dict) \
            else None
    fixed, done = respell(words, c.get("_heard"))
    for a, b in done:
        print(f"[heard] \"{a}\" is \"{b}\"", flush=True)
    return fixed


def make(c: dict, info: dict, out_mp4: Path, notes: str = "",
         line_top: bool = False, used_songs: list | None = None,
         no_words: bool = False, carry: dict | None = None) -> dict:
    """Author and cut one post. `notes` is a refused cut's verdict for the
    author to repair from; `line_top` puts our line at the top because
    the judge saw it over the footage's own graphic."""
    raw = Path(info["path"])
    words = heard_right(c, clip_edit.transcribe_words(raw))
    dur = _dur(raw)
    story = (f"\n\nTHE STORY'S ENDING: the picker saw a story here whose "
             f"ending shows \"{c['story']}\". Give the outro for it unless "
             f"the clip itself says otherwise.") if c.get("story") else ""
    if used_songs:
        story += ("\n\nSONGS ALREADY USED in this batch: "
                  + ", ".join(used_songs) + ". Pick another song that fits "
                  "this story's own mood; the same song on every video "
                  "makes the channel sound like one video.")
    meta = author.author_package(
        c["who"], c["post_title"], " ".join(w["w"] for w in words),
        c["upvotes"], words=words, clip_dur=dur,
        guidance=SPORTS_BRIEF + story + (f"\n\n{notes}" if notes else ""))
    if meta and (meta.get("edit") or {}).get("complete") is False:
        return {"skipped": "author: no setup or no payoff in the clip",
                "meta": meta}
    talk, take_note = None, None
    if meta and isinstance(meta.get("edit"), dict):
        trim_front(meta["edit"], words, dur)
        whole_thought(c, meta["edit"], words, dur, notes=notes)
        # THE SETUP IN FRONT, THE PAYOFF BEHIND (shared/setup_splice.py)
        from shared import setup_splice
        raw, words, dur, meta["edit"] = setup_splice.splice(
            c.get("post_title") or "", raw, words, dur, meta["edit"],
            out_mp4.parent / "work" / out_mp4.stem, _brain, sentences)
        spans = (meta["edit"].get("spliced") or {}).get("spans")
        if carry and spans:
            # what worked last round is on the source's clock
            carry = {k: [dict(r, at=round(t, 2)) for r in v
                         if (t := setup_splice.remap(float(r.get("at") or 0),
                                                     spans)) is not None]
                     for k, v in carry.items()}
        # THE TAKE (third_capture/take.py): Baller Bro's own voiced
        # commentary, written for this cut and held to the post's own
        # names and numbers. No brain, a refused draft or no voice: the
        # cut is made without one and the ledger says why. Only the WORDS
        # are written here, after every check above that can skip the cut
        # (the author's `complete`, and `their_edit` before `make`); the
        # voice is paid for inside the render, once the editor has read
        # whether the footage captions itself (`take.voice`): the run
        # refuses that cut as someone else's edit (2026-12-15: the one
        # take that validated was voiced, then its cut was skipped).
        take_note = add_take(c, meta["edit"], words, dur,
                             out_mp4.parent / "work" / out_mp4.stem)
        broll(c, words, dur, meta["edit"], raw,
              out_mp4.parent / "work" / out_mp4.stem, notes=notes,
              carry=carry)
        talk = meta["edit"].pop("_talking", None)
        end_card(raw, meta["edit"], out_mp4.parent / "work" / out_mp4.stem)
        hold_length(meta["edit"], words, dur)
        # THE FIRST TWO SECONDS ARE NEVER DEAD, AND THE HIT LANDS ON THE
        # LINE (the judge, 264 verdicts to 2026-12-15: "the hook spends
        # 0-2.2s on filler ('WE ARE,', 'YOU...')", "a static
        # press-conference head with no motion", "no zooms or sound hits
        # on the reaction"). Last, because every pass above moves the cut:
        # the author named its seconds before any of them ran.
        from third_capture import emphasis
        emphasis.open_strong(
            meta["edit"], words, dur, talking=bool(talk),
            floor=float(sports_scope.policy().get("min_cut_s") or 0))
        # the end is on a finished line, with nothing flat after it,
        # whichever pass above chose it; then the hit is placed on the
        # cut as it will really run
        land_ending(meta["edit"], words, dur)
        emphasis.land(meta["edit"], words, dur, sentences)
        # a talking head pushes in from frame one; when nobody could say
        # whether it is one, the shot plan's own framing decides
        meta["edit"]["push"] = True if talk else "face"
        # NO MUSIC UNDER THE CLIP (operator, 2026-10-28: "It played loud
        # music over the guy talking the whole time ... so annoying"). A
        # sports clip is someone talking; the sad song or hype beat the
        # author asks for keeps its look and loses its sound. A song plays
        # only AFTER the clip, over the montage (third_capture/outro.py).
        meta["edit"]["music"] = False
    o = ((meta or {}).get("edit") or {}).get("outro")
    if isinstance(o, dict):
        perm = str(c.get("permalink") or "")
        o["avoid"] = [x for x in (c.get("url"), c.get("media"), perm,
                                  re.sub(r"^https?://[^/]+", "", perm),
                                  c.get("post_title"),
                                  # the clean original the cut is made from
                                  (c.get("original") or {}).get("url"))
                      if x]
    hook = (meta or {}).get("hook") or c["post_title"][:60]
    led = clip_edit.edit(raw, out_mp4, credit=c.get("credit")
                         or f"r/{c['sub']}", hook=hook,
                         words=words, series=(meta or {}).get("series",
                                                              "unknown"),
                         direct=dict((meta or {}).get("edit") or {},
                                     # television, not a stream: no face
                                     # cut by the crop, no thin band
                                     framing="broadcast",
                                     **({"line": "top"} if line_top else {}),
                                     **({"speech": "off"} if no_words
                                        else {})))
    return {"meta": meta, "hook": hook,
            "ledger": {k: led.get(k) for k in ("duration", "moves", "mood",
                                               "shot_plan", "outro",
                                               "cut_in", "cut_in_s", "shown",
                                               "music", "own_captions")
                       if k in led} | {"talking": talk}
            | {"take": take_ledger(led, take_note, out_mp4, c)},
            "songs": songs_in(led)}


def add_take(c: dict, edit: dict, words: list[dict], dur: float,
             work: Path) -> str:
    """Write Baller Bro's take on this cut and find it room
    (`edit["take"]`, read by clip_edit.edit, which voices it). '' when it
    is in, 'off' when this run makes none, otherwise why this cut has
    none. NOT VOICED HERE: `take.draft_lines` plans each line at the
    registry's rate and the editor pays for the voice last, never for a
    cut whose footage captions itself."""
    from third_capture import take
    cfg = take.config()
    if not take.wanted(cfg):
        return "off"
    # no take on someone's worst day: the whole post is read, not the cut
    word = take.heavy(str(c.get("post_title") or ""),
                      " ".join(str(w["w"]) for w in words))
    if word:
        why = (f"no take on this clip: it is about {word!r} (illness, "
               "injury, death, grief or an accusation)")
        print(f"[take] {why}", flush=True)
        return why
    # the payoff the take follows is where the cut really ENDS: brought
    # to its least length and landed here, before room is made after it
    # (land_ending then leaves a cut carried for a closing line alone,
    # and a cut that gets no closing line after all goes back to this end)
    hold_length(edit, words, dur)
    land_ending(edit, words, dur)
    lo, hi = _window(edit, dur)
    said = [w for w in words if lo <= float(w["s"]) and float(w["e"]) <= hi]
    sents = sentences(said)
    payoff = str(c.get("story") or "") or (
        " ".join(str(w["w"]) for w in said
                 if sents and float(w["s"]) >= sents[-1]["s"] - 0.01))
    # written by the brain, then READ A SECOND TIME by a different call
    # (does the open give the payoff away, is a line a description of the
    # screen or untrue, is the close an opinion): no second read, no take
    wrote, why = take.write(c, " ".join(str(w["w"]) for w in said), _brain,
                            payoff=payoff, cfg=cfg, judge=_take_judge,
                            by=lambda: _LAST_BRAIN["by"])
    if not wrote:
        print(f"[take] no take: {why}", flush=True)
        return why or "no take"
    take.make_room(
        edit, words, dur,
        take.draft_lines(wrote, cfg, work, unless_captioned=True),
        # a source that ends on its payoff: the closing line goes over
        # checked footage of who the cut is about (take.tail)
        tail={"who": c.get("who") or "", "team": wrote.get("team") or "",
              "sport": wrote.get("sport") or "",
              "title": c.get("post_title") or ""})
    return ""


def take_ledger(led: dict, note: str | None, mp4: Path, c: dict):
    """The take as it went into the render (text, timings, voice) or why
    there is none, written beside the render too. None when this run
    makes no takes."""
    from third_capture import take
    if note in (None, "off"):
        return None
    got = led.get("take") if not note else {"skipped": note}
    got = got or {"skipped": "the editor laid none"}
    try:
        take.sidecar(mp4, got, c)
    except OSError:
        pass
    return got


def songs_in(led: dict) -> list[str]:
    """Every shelf song a render plays, so a song that gets a video
    blocked can come off the shelf (funnel/songs.py `blocked`)."""
    out = [((led or {}).get("outro") or {}).get("song")]
    out += [re.sub(r".*\((\w+)\).*", r"\1", m) for m in
            (led or {}).get("moves") or [] if "(" in m and "silent" not in m]
    out += [m.get("track") for m in (led or {}).get("music") or []
            if isinstance(m, dict)]
    return [s for s in dict.fromkeys(out) if s]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="sports")
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--period", default="week")
    ap.add_argument("--find", default="",
                    help="cut a named moment from YouTube instead of Reddit")
    ap.add_argument("--who", default="")
    a = ap.parse_args()
    out = Path(a.out)
    work = out / "work"
    from third_capture import take
    take.set_run(publishing=False)        # samples are never uploaded
    out.mkdir(parents=True, exist_ok=True)

    pool = (found(a.find, a.who, max(3, a.n * 2)) if a.find
            else discover(a.period))
    (out / "pool.json").write_text(json.dumps(pool, indent=1))
    if not pool:
        print("::error::no sports video posts reached the runner", flush=True)
        return 1
    picks = pool if a.find else pick(pool, a.n)
    index, made, songs_used = [], 0, []
    for c in picks:
        if made >= a.n:
            break
        row = {k: c.get(k) for k in ("sub", "who", "why", "post_title",
                                     "upvotes", "url", "permalink")}
        info = fetch(c, work)
        if not info:
            row["skipped"] = "download failed"
            index.append(row)
            continue
        why = unfit(info) or too_short(info) or not_english(info)
        if why:
            row["skipped"] = why
            index.append(row)
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", c["who"].lower()).strip("-")[:40]
        mp4 = out / f"{made + 1:02d}_{slug or 'clip'}.mp4"
        try:
            row.update(make(c, info, mp4, used_songs=songs_used))
        except Exception as e:  # noqa: BLE001
            row["skipped"] = f"render failed: {type(e).__name__}: {e}"[:300]
        if mp4.exists() and not row.get("skipped"):
            row["file"] = mp4.name
            made += 1
            m = row.get("meta") or {}
            song = (((m.get("edit") or {}).get("outro") or {}).get("song")
                    or (m.get("edit") or {}).get("song"))
            if song and song not in songs_used:
                songs_used.append(song)
            print(f"[sports] made {mp4.name}: {m.get('title')!r} / "
                  f"{row.get('hook')!r}", flush=True)
        index.append(row)
    (out / "index.json").write_text(json.dumps(index, indent=1,
                                               default=str))
    print(f"[sports] {made} sample(s) of {len(picks)} picks", flush=True)
    for r in index:
        print(f"  {r.get('file') or 'SKIP'}  r/{r['sub']}  {r['who']}  "
              f"{r.get('skipped') or ''}", flush=True)
    return 0 if made else 1


if __name__ == "__main__":
    sys.exit(main())
