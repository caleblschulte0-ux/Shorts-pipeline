"""THE TAKE: Baller Bro's own voiced commentary on a sports cut.

Why it exists. On 2026-10-01 YouTube said its recommendation system will
"reduce the reach of channels that mainly aggregate or re-upload other
creators' clips without significant changes", that "VO descriptions of
what's happening on screen, minor technical edits, or template-based bulk
changes" do not count as original, and that commentary, analysis and
storytelling do. From 2026-12-09 every new Baller Bro Short got about zero
Shorts-feed views: the channel was a clip with one line of text on it.

What it is. Two voiced lines, written by the brain for THIS clip:

  * a COLD OPEN, one sentence over the cut's first seconds: the question
    or the stakes, in a fan's voice. NEVER the ending, never play-by-play;
  * the moment, with its own sound;
  * a TAKE, ONE short sentence after the payoff: a real opinion (a
    judgment, a comparison, a prediction, what it says about the person)
    a viewer could disagree with. It lives, in order (`CLOSE_HOMES`): on
    footage that goes on after the payoff; on seconds of the SAME video
    the cut does not show, measured (`own_footage`: never a frame the cut
    shows, never black, frozen or held), its own sound ducked under the
    voice; on CHECKED footage of the person the cut is about, joined
    after it (`tail`: the cut-in finder and the cut-in check, never a
    shot this cut already used); else there is no closing line. Never a
    held frame, never slow motion, never over the payoff.

Every draft is READ TWICE. Code holds its names, numbers and length
(`problems`); then a second call, never the writer's own, answers four
questions (`check`: does the open give the payoff away, does a line
describe the screen, is a line untrue to the clip, is the close an
opinion) and code decides from the answers. Whoever writes, the same
checks apply; lines a fallback model wrote are read by a different
backend; an unchecked take is not spoken.

The source is ducked under the voice, the narrator's words are captioned in
the channel's colour so a muted viewer reads them as OURS, and the clip
stays the star.

What it is never. A template. No brain, a draft the validator refuses
every time, or no voice engine means the cut is made WITHOUT a take and
the ledger says why (`skipped`). Every name and number in a take has to be
in the post title or the transcript (`problems`). And never a crack about
someone's worst day: a clip about illness, injury, death, a child's
diagnosis, grief or an accusation of a crime gets no take (`heavy`, and
the brain's own `no_take`).

When it is voiced. Last. The words are written before the edit (the cut's
length depends on them) but the voice is paid for inside the render,
after the editor has read whether the footage captions itself
(`voice`): a cut the run refuses as someone else's edit is never voiced.
A voiced line is fitted to the registry's speaking rate and refused over
its cap in seconds (`fit`).

Policy is the registry's (`trending.formats.sports_moment.take`, read by
`channel_registry.take`): the state, the voice per engine, the caps in
words and in seconds, the speaking rate, the drafts the brain gets, the
duck, the caption colour. `state: "sample"` makes a take on a dry run
only (`wanted`).
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import subprocess
import wave
from pathlib import Path

CHANNEL, FORMAT = "trending", "sports_moment"

#: Drafts the brain gets when the registry does not say (`tries`): one.
TRIES = 1
#: The cold open starts just after the first frame, never on it.
OPEN_AT = 0.15
#: The source comes back this long after the voice stops.
AFTER_S = 0.2
#: The take starts at least this long after the payoff's last word...
GAP_S = 0.4
#: ...and ends this long before the cut does.
END_PAD_S = 0.35
#: A line fitted to the slowest rate may land this much over its plan.
FIT_SLACK_S = 0.25
#: The duck's fade, each side.
FADE_S = 0.18
#: Longest cut a take may stretch to (a Short is under a minute).
MAX_CUT_S = 58.0
#: Voiced lines outside this many words a second are a bad read.
RATE_MIN, RATE_MAX = 1.3, 4.6
#: The narrator's captions: smaller than the athlete's, in our colour.
CAPTION_SIZE = 96
#: Where they go when the footage carries its own words in the speech band.
ALT_Y = 560

_PUBLISHING = True
_WRITTEN: dict[str, tuple] = {}
_VOICED: dict[str, dict] = {}


def set_run(*, publishing: bool) -> None:
    """Say what kind of run this is. Until someone says otherwise it is a
    publishing run, so a sample can never reach an upload by default."""
    global _PUBLISHING
    _PUBLISHING = bool(publishing)


def config(reg=None) -> dict:
    from shared import channel_registry
    return channel_registry.take(CHANNEL, FORMAT, reg)


def wanted(cfg: dict | None = None, publishing: bool | None = None) -> bool:
    """Whether this run makes takes: `on` always, `sample` on a dry run
    only, anything else never."""
    state = (config() if cfg is None else cfg).get("state")
    pub = _PUBLISHING if publishing is None else publishing
    return state == "on" or (state == "sample" and not pub)


# --------------------------------------------------------------------------
# The words: written by the brain, held to the post by code.
#: A WRITER ASKED FOR THE CAP WRITES ONE WORD OVER IT (run 49720318681:
#: eleven drafts thrown away as "15 words, the cap is 14", and three
#: clips lost their take to nothing else). The brain is asked for this
#: many fewer than the registry's cap; the cap a line is held to is the
#: registry's, unchanged.
ASK_UNDER = 2


def asked(cfg: dict) -> dict:
    """The word counts the writer is ASKED for: each registry cap less
    ASK_UNDER, never under the close's floor."""
    floor = int(cfg.get("close_min_words") or 0)
    return {"open": max(4, int(cfg.get("open_words") or 14) - ASK_UNDER),
            "close": max(floor + 1,
                         int(cfg.get("close_words") or 14) - ASK_UNDER)}


# --------------------------------------------------------------------------
SYSTEM = """You are Baller Bro, a sports Shorts channel. VOICE_LINE
You are adding YOUR OWN commentary to a clip: two short spoken lines that
are yours alone. The clip is the evidence; you are the fan with a take.
A voice that only says what the picture shows is worth nothing here: the
platform does not count it as original, and neither does a viewer.

Return JSON only:
{"open": "...", "close": "...", "sport": "...", "team": "...", "no_take": ""}

"open": ONE sentence, AT MOST OPEN_WORDS WORDS, spoken over the clip's
first seconds. Its ONE job: why should a stranger care for the next
fifteen seconds? It is the QUESTION or the STAKES, in a fan's voice: what
everybody believed, what was riding on this, what nobody expected.
IT NEVER GIVES AWAY THE ENDING. You are told THE PAYOFF below: the open
may not say it, hint at who wins, or name the thing that happens. And it
is never play-by-play of what is about to be seen.

"close": ONE sentence, CLOSE_MIN TO CLOSE_WORDS WORDS, never more, spoken
after the payoff in about CLOSE_SECS seconds. It is a REAL OPINION,
something a viewer could type "nah" under: a JUDGMENT (who was right, who
was not), a COMPARISON, a PREDICTION, or what this says ABOUT THE PERSON,
with its reason in the same breath. Take a side. One thought, not two.
A poster slogan is not an opinion: if nobody could disagree with it, it
is thrown away.

HOW THE GOOD ONES SOUND (the shape only; the words are never yours to
reuse, and yours must be true of THIS clip):
  open:  "everybody calls this team unstoppable and he just shut it down."
         (what everyone believed, turned; it does not say how it ends)
  close: "owning the loss instead of the hype is why he is respected."
         (a judgment about the person, with its reason)

HOW THE BAD ONES SOUND (each of these was thrown away):
  open:  "the team is on the brink, and his sack decides the game."
         GIVES AWAY THE ENDING. Nobody needs the clip after that.
  open:  "his ladder flip is about to crush the logo."  Same: the ending.
  open:  "a legend just crowned him the greatest, the stakes are massive."
         The ending, then filler. "The stakes are massive" says nothing.
  open:  "an old great sees a teenager crushing pitches, future greatness
         looming."  A DESCRIPTION OF THE PICTURE. The viewer has eyes.
  open:  "his cold streak could flip the game."  UNTRUE OF THE CLIP (he
         was hot). If you are not sure what happened, say less.
  open:  "the upset hinges on this celebration."  Nonsense: it sounds
         like stakes and means nothing.
  close: "he proved that defense can win championships."
  close: "paying it forward fuels team unity and gratitude."
         POSTER SLOGANS. No fan says these and nobody could argue.

COUNT YOUR WORDS BEFORE YOU ANSWER. A line over its cap is thrown away,
and so is a close with a second sentence. This is the SIZE (the words are
never yours to reuse):
  open  (8 words):  "he sat on this for two whole years."
  close (11 words): "saying it to his face is the only way that counts."

"sport" and "team": the sport, and the team of the person the clip is
about, ONLY as the title or the transcript says them; "" when they do
not.

"no_take": if the clip is about an illness, an injury, a death, a child's
diagnosis, grief, or an accusation of a crime, write no lines: return
"open": "", "close": "" and say which in "no_take" in a few words. A fan
with a hot take on someone's worst day is not this channel.

HARD RULES (a line that breaks one is thrown away):
- Opinion and context only. Every NAME, every NUMBER and every FACT you
  state must be in the post title or the transcript below. Nothing you
  remember about these people, their teams, their records or their past.
- No accusation the clip itself does not make.
- NEVER describe the picture. No "watch", "look at", "you can see", "in
  this clip", "here he". The viewer has eyes.
- Do not read the clip's own words back. Do not repeat your open in your
  close.
- Plain spoken English, the way a fan says it out loud. No hashtags, no
  emoji, no quotation marks, no "let me know in the comments", no
  "subscribe", no "follow".
- Capitalise ONLY names. Start a sentence in lower case unless its first
  word is a name ("that is two years of waiting", "Rodgers knew").
- If the clip gives you nothing true to say, return {"open": "", "close":
  ""}. No take is better than a generic one."""

#: THE SECOND READ (2026-12-16, sports.yml 49483016611: opens that gave
#: away the ending, a description of the picture, a line that was wrong
#: about the clip, closes that were poster slogans; all of them passed
#: every code check). A DIFFERENT call from the writer's is shown the
#: title, the transcript, the payoff and the two lines and answers four
#: questions. Code decides from its answers (`verdict_problems`).
CHECK_SYSTEM = """You check two lines a sports Shorts channel wants to
speak over a clip: an OPEN said over the clip's first seconds, before
anything has happened, and a CLOSE said after the payoff. You did not
write them. You are given the post title, the transcript of the cut and
THE PAYOFF (how the clip ends). Be strict: a line that fails is simply
not spoken, and a bad line spoken costs the channel.

Answer four questions, JSON only:
{"open_reveals_payoff": true/false,
 "describes_screen": true/false,
 "untrue": true/false,
 "close_is_opinion": true/false,
 "why": "one short sentence naming the line and what is wrong, or ''"}

"open_reveals_payoff": true when the OPEN tells or plainly hints how the
clip ends: who wins, what is said, the thing that happens. The open may
say what was believed or what is at stake; it may not say the result.
  "the team is on the brink, and his sack decides the game" -> true
  "everybody calls this team unstoppable and he just shut it down" ->
  false when the payoff is HOW he did it or what he said about it.

"describes_screen": true when EITHER line mostly says what the viewer is
about to see or has just seen (who is in the picture, what they do),
with no judgment of its own.
  "an old great sees a teenager crushing pitches" -> true

"untrue": true when EITHER line says something the title and the
transcript contradict or do not support, or means nothing at all.
  "his cold streak could flip the game", of a player who is hot -> true
  "the upset hinges on this celebration" -> true (it means nothing)

"close_is_opinion": true ONLY when the CLOSE is a judgment, a
comparison, a prediction, or says something about the person, that a
viewer could disagree with in the comments. A slogan nobody could argue
with is false.
  "owning the loss instead of the hype is why he is respected" -> true
  "he proved that defense can win championships" -> false
  "paying it forward fuels team unity and gratitude" -> false"""

#: Saying what is on screen: the thing YouTube names as not original.
_PICTURE = re.compile(
    r"\b(you can see|as you can see|we (?:can )?see|you(?:'ll| will) see|"
    r"watch (?:as|how|him|her|them|this|what|the|closely)|look at|"
    r"check out|in this (?:clip|video)|this (?:clip|video) shows|"
    r"on (?:the |your )?screen|the camera|is seen|are seen|shown here|"
    r"here (?:we|you) (?:see|have)|here (?:he|she|they) (?:is|are|comes?)|"
    r"this is the moment|in the (?:footage|background|frame))\b", re.I)
#: A call to action or a filler line any video could carry.
_GENERIC = re.compile(
    r"\b(in the comments|comment below|let (?:me|us) know|subscribe|"
    r"follow for more|like and|smash (?:that|the)|stay tuned|"
    r"what a (?:moment|play|game)\s*[.!]?$|you won'?t believe|"
    r"the stakes (?:are|were|could ?n[o']t be) (?:\w+ )?(?:massive|huge|"
    r"high|higher|enormous|sky[- ]high)|greatness (?:is )?looming)\b", re.I)
#: A charge against a person. Sayable only when the post or the clip says it.
_CHARGES = ("cheat", "fraud", "liar", "lied", "lying", "rigged", "steroid",
            "juiced", "doping", "racist", "abus", "assault", "criminal",
            "illegal", "bribe", "drunk", "arrest", "gambl", "fixed the",
            "threw the game", "on purpose", "dirty", "corrupt", "stole",
            "addict", "domestic")
#: NO TAKE ON SOMEONE'S WORST DAY (2026-12-15 dry run: the one take that
#: validated was a crack on Josh Allen meeting a four-year-old fan with a
#: diagnosis). Looked for in the post title and the transcript; found, the
#: cut is made without a take and the ledger names the word.
_HEAVY = re.compile(
    r"\b(diagnos\w*|cancer|tumou?r|leukemia|chemo\w*|hospice|terminal(?:ly)?"
    r" ill|make[- ]a[- ]wish|funeral|memorial|passed away|passing of|died|"
    r"dies|death|rest in peace|r\.i\.p\.?|mourn\w*|grie[fv]\w*|"
    r"condolences|tribute to|suicid\w*|overdos\w*|injur\w*|concuss\w*|"
    r"torn (?:acl|achilles|mcl|meniscus)|carted off|stretcher|paraly\w*|"
    r"seizure|cardiac|heart attack|hospital\w*|surgery|surgeries|"
    r"arrest\w*|charged with|indict\w*|accus\w*|alleg\w*|lawsuit|sued|"
    r"sexual(?:ly)? assault\w*|rape\w*|domestic violence|dui|murder\w*|"
    r"manslaughter|shooting victim|shot and killed|killed in)\b", re.I)
#: Sports talk that only sounds like it.
_NOT_HEAVY = re.compile(r"\b(sudden[- ]death|death (?:row|stare|grip)|"
                        r"group of death|injury time)\b", re.I)


def heavy(title: str, transcript: str = "") -> str:
    """The word that says this clip is about illness, injury, death, a
    child's diagnosis, grief or an accusation of a crime, or ''."""
    text = _NOT_HEAVY.sub(" ", f"{title or ''} . {transcript or ''}")
    m = _HEAVY.search(text)
    return m.group(0).lower() if m else ""


_NUMBER_WORDS = {
    "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11",
    "twelve": "12", "thirteen": "13", "fourteen": "14", "fifteen": "15",
    "sixteen": "16", "seventeen": "17", "eighteen": "18", "nineteen": "19",
    "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50",
    "sixty": "60", "seventy": "70", "eighty": "80", "ninety": "90",
    "hundred": "100", "thousand": "1000", "million": "1000000",
    "billion": "1000000000", "twice": "2", "double": "2", "triple": "3",
    "second": "2", "third": "3", "fourth": "4", "fifth": "5",
}
#: Ordinals a fan says without counting anything ("for a second").
_LOOSE = {"second", "double"}


#: Where one sentence stops and another starts ("Jr. said" does not).
_SENT_END = re.compile(r"(?<!\b(?:mr|ms|dr|st|jr|sr|vs))[.!?]+(?=\s+\S)",
                       re.I)


def _wordlist(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", str(text or "").lower())


def _known(source: str) -> set[str]:
    """Every word the post says, as a name in a line may be written: a
    name is looked up whole AND by its parts (2026-12-16: "names 'hara',
    which neither the post title nor the transcript does", three drafts,
    of a post titled with Jamie O'Hara; `_wordlist` reads "o'hara" as one
    word and the name finder reads "Hara"). So O'Hara, D'Angelo and
    Gilgeous-Alexander are each known by every part, whichever
    apostrophe or dash the title used."""
    ws = set(_wordlist(re.sub(r"[\u2018\u2019\u02bc`]", "'",
                              str(source or ""))))
    ws |= {part for w in ws if "'" in w for part in w.split("'") if part}
    return ws | {w.rstrip("s") for w in ws}


def _numbers(text: str) -> set[str]:
    """Every number a text states, digits and number words alike."""
    from shared import punchup_guard
    out = {re.sub(r"[^0-9.]", "", k).rstrip(".")
           for k in punchup_guard.numeric_claims(text)}
    out |= {_NUMBER_WORDS[w] for w in _wordlist(text) if w in _NUMBER_WORDS}
    return {n for n in out if n}


def problems(take: dict, *, title: str, transcript: str, who: str = "",
             sub: str = "", cfg: dict | None = None) -> list[str]:
    """Everything wrong with a drafted take (empty = it may be voiced).
    Strict on purpose: a refused draft costs a video its take; an accepted
    invention is a false statement in our own voice."""
    from shared import punchup_guard, sports_scope
    cfg = config() if cfg is None else cfg
    out: list[str] = []
    if not isinstance(take, dict):
        return ["not an object"]
    opened = str(take.get("open") or "").strip()
    close = str(take.get("close") or "").strip()
    if not opened and not close:
        return ["the brain had nothing to say"]
    source = " ".join(str(x or "") for x in (title, transcript, who, sub))
    known = _known(source)
    known_nums = _numbers(source)
    caps = {"open": int(cfg.get("open_words") or 14),
            "close": int(cfg.get("close_words") or 26)}
    floor = int(cfg.get("close_min_words") or 8)
    said = _wordlist(transcript)
    for name, line in (("open", opened), ("close", close)):
        if not line:
            out.append(f"{name}: empty")
            continue
        words = _wordlist(line)
        if len(words) > caps[name]:
            out.append(f"{name}: {len(words)} words, the cap is {caps[name]}"
                       f" (cut {len(words) - caps[name]})")
        if name == "close" and len(words) < floor:
            out.append(f"close: {len(words)} words is not a take with a "
                       f"reason (at least {floor})")
        if name == "open" and len(_SENT_END.findall(line)) > 0:
            out.append("open: one sentence only")
        if name == "close" and len(_SENT_END.findall(line)) > 0:
            out.append("close: one sentence only")
        m = _PICTURE.search(line)
        if m:
            out.append(f"{name}: describes the picture ({m.group(0)!r}); "
                       "say what it means, not what is on screen")
        m = _GENERIC.search(line)
        if m:
            out.append(f"{name}: a line any video could carry "
                       f"({m.group(0)!r})")
        if re.search(r"[#@\"“”]|https?:|[\U0001F000-\U0001FAFF☀-➿]",
                     line):
            out.append(f"{name}: not plain spoken English (a tag, a quote "
                       "mark, a link or an emoji)")
        for noun in sorted(punchup_guard.proper_nouns(line)):
            bare = noun[:-2] if noun.endswith("'s") else noun
            if bare not in known and bare.rstrip("s") not in known \
                    and bare != "i":
                out.append(f"{name}: names {noun!r}, which neither the post "
                           "title nor the transcript does (capitalise only "
                           "names that are in them)")
        team = sports_scope.invented(line, source)
        if team:
            out.append(f"{name}: {team.replace('the title', 'it')}")
        for n in sorted(_numbers(line) - known_nums):
            loose = {w for w in words if _NUMBER_WORDS.get(w) == n} <= _LOOSE \
                and not re.search(r"\d", line)
            if not loose:
                out.append(f"{name}: states the number {n}, which neither "
                           "the post title nor the transcript does")
        low = line.lower()
        for charge in _CHARGES:
            if charge in low and charge not in source.lower():
                out.append(f"{name}: makes an accusation the clip does not "
                           f"({charge!r})")
        for i in range(len(words) - 6):
            run = words[i:i + 7]
            if any(said[j:j + 7] == run for j in range(len(said) - 6)):
                out.append(f"{name}: reads the clip's own words back "
                           f"({' '.join(run)!r})")
                break
    if opened and close and (opened.lower() == close.lower() or len(
            set(_wordlist(opened)) & set(_wordlist(close))) >= 0.8 * max(
            1, len(set(_wordlist(opened))))):
        out.append("close: says the open again")
    return out


def _tidy(line: str) -> str:
    """Sentence case for the caption and the voice (the brain was asked to
    capitalise only names, so the validator could tell which are)."""
    line = re.sub(r"\s+", " ", str(line or "")).strip()
    return re.sub(r"(^|[.!?]\s+)([a-z])",
                  lambda m: m.group(1) + m.group(2).upper(), line)


def _first_sentence(line: str) -> str:
    line = str(line or "").strip()
    m = _SENT_END.search(line)
    return line[:m.end()].strip() if m else line


def first_sentences(draft: dict, check) -> dict | None:
    """A draft that is over ONLY because a line runs on into a second
    sentence, cut back to each line's first: returned when `check` finds
    nothing wrong with that (the first sentence is the take; the second
    was the brain not stopping), else None."""
    if not isinstance(draft, dict):
        return None
    cut = dict(draft)
    for name in ("open", "close"):
        cut[name] = _first_sentence(draft.get(name))
    if all(cut[n] == str(draft.get(n) or "").strip()
           for n in ("open", "close")):
        return None
    return cut if not check(cut) else None


def _sized(text: str, known: set, n: int = 60) -> str:
    """The brain's `sport` or `team`, kept only when the post says every
    word of it: it steers a footage search, and a guessed team finds the
    wrong one."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:n]
    ws = _wordlist(text)
    return text if ws and all(w in known or w.rstrip("s") in known
                              for w in ws) else ""


#: The four answers the second read must give, and the one that passes.
VERDICT = (("open_reveals_payoff", False,
            "the open gives away the ending; say the question or the "
            "stakes, never how it ends"),
           ("describes_screen", False,
            "a line describes what is on screen; say what you think of "
            "it, not what it shows"),
           ("untrue", False,
            "a line is untrue to the clip or means nothing; say only "
            "what the title and the transcript support"),
           ("close_is_opinion", True,
            "the close is not an opinion anyone could disagree with; "
            "make a judgment, a comparison or a prediction and take a "
            "side"))
#: The brain whose own second call may check what it wrote. Any other
#: writer is checked by a DIFFERENT backend, or not spoken.
STRONG = "claude"


def verdict_problems(v) -> list[str] | None:
    """What the second read found wrong (empty = the lines pass), or None
    when it did not answer all four questions with a plain true or false:
    half an answer is no answer, and an unchecked take is not spoken."""
    if not isinstance(v, dict):
        return None
    if any(not isinstance(v.get(k), bool) for k, _want, _say in VERDICT):
        return None
    note = re.sub(r"\s+", " ", str(v.get("why") or "")).strip()[:160]
    bad = [say for k, want, say in VERDICT if v[k] is not want]
    if bad and note:
        bad[0] += f" (the reader: {note})"
    return bad


def check(c: dict, transcript: str, payoff: str, draft: dict, judge,
          wrote_by: str = "") -> tuple[list[str] | None, str]:
    """(problems, who checked). The SECOND READ of a draft the code
    checks let through: `judge(user, system, wrote_by)` is a different
    call from the writer's and returns its verdict, or (verdict, backend).
    None for problems means nobody checked it: no judge, no answer, half
    an answer, or the only backend left to check a fallback model's lines
    is the one that wrote them. Never raises."""
    if judge is None:
        return None, ""
    user = (f"POST TITLE: {c.get('post_title') or ''}\n"
            f"WHO: {c.get('who') or ''}\n"
            f"THE PAYOFF (how the clip ends): {payoff or '(not given)'}\n"
            f"\nTRANSCRIPT OF THE CUT:\n{transcript}\n"
            f"\nOPEN: {draft.get('open') or ''}\n"
            f"CLOSE: {draft.get('close') or ''}\n")
    try:
        got = judge(user, CHECK_SYSTEM, wrote_by)
    except Exception:  # noqa: BLE001
        return None, ""
    v, by = got if isinstance(got, tuple) and len(got) == 2 else (got, "")
    by = str(by or "")
    if wrote_by and by == wrote_by and by != STRONG:
        return None, by
    return verdict_problems(v), by


def write(c: dict, transcript: str, brain, *, payoff: str = "",
          cfg: dict | None = None, judge=None, by=None
          ) -> tuple[dict | None, str]:
    """(take, "") or (None, why). `brain(user, system)` is the sports
    author's own brain call; it gets the registry's `tries` drafts, each
    after the first with the last one's refusals (the exact count beside
    the cap). A draft over only by a second sentence keeps its first
    (`first_sentences`). A clip about someone's worst day is never asked
    about (`heavy`), and the brain may say so itself (`no_take`).

    A draft the code lets through is READ A SECOND TIME (`check`) by
    `judge`, a different call: does the open give away the payoff, does a
    line describe the screen, is a line untrue to the clip, is the close
    an opinion someone could disagree with. Its reasons go back to the
    writer for the drafts that remain. WHOEVER WRITES, THE SAME CHECKS
    APPLY: `by()` names the backend that answered the writer's last call,
    and lines a fallback model wrote are checked by a different backend
    or not spoken. No check, no take, and the why says so.

    Remembered per post and cut, so a repair that keeps its cut keeps its
    take."""
    cfg = config() if cfg is None else cfg
    title = str(c.get("post_title") or "")
    key = hashlib.sha256(json.dumps(
        [c.get("permalink") or c.get("url") or title, transcript, payoff],
        default=str).encode()).hexdigest()
    if key in _WRITTEN:
        return _WRITTEN[key]
    word = heavy(title, transcript)
    if word:
        _WRITTEN[key] = (None, f"no take on this clip: it is about "
                               f"{word!r} (illness, injury, death, grief "
                               "or an accusation)")
        return _WRITTEN[key]
    try:
        from shared import channel_registry
        voice = str((channel_registry.channel(CHANNEL).get("comments")
                     or {}).get("voice") or "")
    except Exception:  # noqa: BLE001
        voice = ""
    ask = asked(cfg)
    system = (SYSTEM.replace("VOICE_LINE", voice)
              .replace("OPEN_WORDS", str(ask["open"]))
              .replace("CLOSE_MIN", str(cfg.get("close_min_words")))
              .replace("CLOSE_WORDS", str(ask["close"]))
              .replace("CLOSE_SECS", f"{float(cfg.get('close_max_s') or 6):g}"))
    user = (f"POST TITLE: {title}\nSUBREDDIT: r/{c.get('sub') or ''}\n"
            f"WHO: {c.get('who') or ''}\n"
            + (f"THE PAYOFF (the open NEVER gives it away; never talk over "
               f"it, never repeat it): {payoff}\n" if payoff else "")
            + f"\nTRANSCRIPT OF THE CUT:\n{transcript}\n")
    who, sub = str(c.get("who") or ""), str(c.get("sub") or "")

    def code_check(d):
        return problems(d, title=title, transcript=transcript, who=who,
                        sub=sub, cfg=cfg)
    source = " ".join((title, transcript, who, sub))
    known = _known(source)
    why, got = "the brain did not answer", (None, "")
    for attempt in range(int(cfg.get("tries") or TRIES)):
        try:
            draft = brain(user, system)
        except Exception as e:  # noqa: BLE001
            draft, why = None, f"the brain failed ({type(e).__name__})"
        if not isinstance(draft, dict):
            break                              # no brain: no second ask
        try:
            wrote_by = str((by() if callable(by) else by) or "")
        except Exception:  # noqa: BLE001
            wrote_by = ""
        declined = re.sub(r"\s+", " ", str(draft.get("no_take") or "")).strip()
        if declined and declined.lower() not in ("no", "none", "false"):
            why = f"no take on this clip: the brain said {declined[:120]!r}"
            break                              # its call, not a bad draft
        bad = code_check(draft)
        if bad:
            kept = first_sentences(draft, code_check)
            if kept:
                print(f"[take] draft {attempt + 1} ran on; its first "
                      "sentences hold and are kept", flush=True)
                draft, bad = kept, []
        if bad:
            why = "refused: " + "; ".join(bad)[:400]
            print(f"[take] draft {attempt + 1} {why}", flush=True)
            user += ("\n\nYOUR LAST DRAFT WAS THROWN AWAY: " + "; ".join(bad)
                     + f"\nIt was: {json.dumps(draft)[:400]}\nWrite it "
                     f"again, SHORTER: the open at most "
                     f"{ask['open']} words, the close ONE "
                     f"sentence of at most {ask['close']} words. "
                     "Count them.")
            continue
        read, checked_by = check(c, transcript, payoff, draft, judge,
                                 wrote_by)
        if read is None:
            # NOBODY CHECKED IT: an unchecked take is not spoken, and a
            # second draft would be no better checked than the first
            why = ("not checked: " + (
                "no second brain was given to read it" if judge is None
                else f"the only brain left to read it ({checked_by}) is "
                     "the one that wrote it" if checked_by
                     and checked_by == wrote_by
                else "the second read did not answer")
                + (f" (written by {wrote_by})" if wrote_by else "")
                + "; an unchecked take is not spoken")
            print(f"[take] draft {attempt + 1} {why}", flush=True)
            break
        if not read:
            print(f"[take] draft {attempt + 1} passed the second read"
                  + (f" (written by {wrote_by}" if wrote_by else "")
                  + (f", read by {checked_by})" if wrote_by and checked_by
                     else ")" if wrote_by else ""), flush=True)
            got = ({"open": _tidy(draft["open"]),
                    "close": _tidy(draft["close"]),
                    "sport": _sized(draft.get("sport"), known, 40),
                    "team": _sized(draft.get("team"), known),
                    "by": {"wrote": wrote_by, "checked": checked_by}}, "")
            break
        why = "refused by the second read: " + "; ".join(read)[:400]
        print(f"[take] draft {attempt + 1} {why}", flush=True)
        user += ("\n\nA SECOND READER THREW YOUR LAST DRAFT AWAY: "
                 + "; ".join(read)
                 + f"\nIt was: {json.dumps(draft)[:400]}\nWrite BOTH lines "
                 "again, differently: the open is the question or the "
                 "stakes and never the ending; the close is an opinion "
                 "someone could argue with. Same caps. Count the words.")
    if got[0] is None:
        got = (None, why)
    _WRITTEN[key] = got
    return got


# --------------------------------------------------------------------------
# The voice: the explainer's engines, in the explainer's order, Baller
# Bro's own voice on each. An engine the registry does not name is not used.
# --------------------------------------------------------------------------
NOTE = """# AUDIO PROFILE: Baller Bro
A sports-radio caller in his twenties: quick, punchy, sure of himself. Bright, energetic voice.

## THE SCENE
Live on a sports talk show, ten seconds to get his take in before the host cuts him off.

### DIRECTOR'S NOTES
Quick and punchy, like sports talk radio: more than three words a second, start on the
first word, one breath, no pause before, inside or after the line, hit the word that matters.
Never slow, never dramatic, never a movie trailer, never a bedtime story.
Read only the transcript below, once, and stop.

#### TRANSCRIPT
"""
#: What a line is asked for again with, when its first read measured slow.
FASTER = """# AUDIO PROFILE: Baller Bro
A sports-radio caller in his twenties: fast, punchy, sure of himself. Bright, energetic voice.

## THE SCENE
Live on a sports talk show with FIVE seconds left before the break. He has to get it all in.

### DIRECTOR'S NOTES
FAST. The last read of this line was far too slow. Rapid-fire sports talk radio: four words
a second, no pause anywhere, no drawn-out word, no dramatic weight. Start on the first word.
Read only the transcript below, once, and stop.

#### TRANSCRIPT
"""


@contextlib.contextmanager
def _env(**kv):
    old = {k: os.environ.get(k) for k in kv}
    os.environ.update({k: str(v) for k, v in kv.items()})
    try:
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _gemini(text: str, out: Path, voice: str, attempt: int = 0):
    """(ok, why not). A line read slow is asked for again with `FASTER`."""
    from shared import gemini_voice as gv
    if not gv._key():
        return False, "no GEMINI_API_KEY in this run"
    if not gv.available():
        return False, "every model is off for this run (" + "; ".join(
            gv._DEAD.values())[:200] + ")"
    # untrimmed: `tighten` measures the silence the model put round the
    # line and says so in the log
    ok, why = gv.voice_line(text, out, name=voice, trim=False,
                            note=FASTER if attempt else NOTE)
    return ok, ("" if ok else why)


def _speechify(text: str, out: Path, voice: str, attempt: int = 0):
    """(ok, why not): the HTTP status and body, a missing key or an answer
    with no audio in it, never just False."""
    from shared import speechify_voice
    ok = speechify_voice.wav(text, out, voice)
    return ok, ("" if ok else speechify_voice.LAST_FAILURE or "no audio")


#: The explainer's order (`studio_render.synth_narration`), less the engines
#: that are not Baller Bro's voice: ElevenLabs is out of credits, the
#: Chatterbox clone IS the explainer's narrator, and Kokoro measured worse
#: retention. A registry voice has to name one of these (tests hold that it
#: resolves).
ENGINES = {"gemini": _gemini, "speechify": _speechify}
#: Engines that read the same words differently when asked again, so a
#: slow read is worth another ask (the registry's `voice_tries`). A plain
#: TTS returns the same audio twice. Tests hold that each resolves.
REREAD = ("gemini",)

#: SILENCE, MEASURED ON THE AUDIO (ffmpeg silencedetect). Quieter than
#: this for at least this long is not speech...
SILENCE_DB, SILENCE_MIN_S = -38, 0.12
#: ...a pause inside a line longer than this is squeezed to PAUSE_KEEP_S...
PAUSE_MAX_S, PAUSE_KEEP_S = 0.28, 0.14
#: ...and this much is kept outside the first and last sound.
EDGE_KEEP_S = 0.04


def _secs(wav: Path) -> float:
    """Seconds of audio in `wav`. Never the header's word alone: a
    streamed WAV says its data runs 0xFFFFFFFF bytes, which Python reads
    as a 24-hour file (and thirteen words in it as "0.0 words a second",
    the reason every Speechify read was refused on 2026-12-15), so the
    frames counted are never more than the file holds."""
    try:
        with wave.open(str(wav), "rb") as w:
            frames, rate = w.getnframes(), float(w.getframerate())
            held = Path(wav).stat().st_size // max(
                1, w.getsampwidth() * w.getnchannels())
            return min(frames, held) / rate
    except Exception:  # noqa: BLE001
        try:
            return float(subprocess.run(
                ["ffprobe", "-v", "quiet", "-show_entries",
                 "format=duration", "-of", "csv=p=0", str(wav)],
                capture_output=True, text=True, timeout=30).stdout.strip())
        except Exception:  # noqa: BLE001
            return 0.0


def silences(wav: Path, total: float) -> list[tuple[float, float]]:
    """Every stretch of `wav` with no sound in it, in seconds."""
    log = subprocess.run(
        ["ffmpeg", "-v", "info", "-nostats", "-i", str(wav), "-af",
         f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_MIN_S}", "-f",
         "null", "-"], capture_output=True, text=True, timeout=120).stderr
    out, start = [], None
    for kind, t in re.findall(r"silence_(start|end):\s*(-?[\d.]+)", log):
        if kind == "start":
            start = max(0.0, float(t))
        elif start is not None:
            out.append((start, min(total, float(t))))
            start = None
    if start is not None:                # silent to the end of the file
        out.append((start, total))
    return [(a, b) for a, b in out if b - a >= SILENCE_MIN_S - 0.01]


def tighten(raw: Path, out: Path) -> tuple[dict | None, str]:
    """An engine's read as the mix gets it: decoded to 24 kHz mono (so its
    length is counted from its samples, whatever its header says), the
    silence before and after it cut off, and every pause inside it longer
    than PAUSE_MAX_S squeezed to PAUSE_KEEP_S. ({"secs", "raw_s",
    "lead_s", "trail_s", "pauses_s"}, "") with the result in `out`, or
    (None, why). Nothing is sped up here: only silence goes."""
    raw, out = Path(raw), Path(out)
    size = raw.stat().st_size if raw.exists() else 0
    norm = out.with_name(out.stem + ".dec.wav")
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-vn", "-ar",
         "24000", "-ac", "1", "-c:a", "pcm_s16le", str(norm)],
        capture_output=True, text=True, timeout=120)
    total = _secs(norm) if r.returncode == 0 and norm.exists() else 0.0
    if total < 0.2:
        err = " | ".join((r.stderr or "").strip().splitlines()[-1:])[:120]
        norm.unlink(missing_ok=True)
        return None, (f"the file is not audio ({size} bytes"
                      + (f": {err}" if err else "") + ")")
    try:
        quiet = silences(norm, total)
    except Exception:  # noqa: BLE001 — unmeasured: kept whole
        quiet = []
    info = {"raw_s": round(total, 2), "lead_s": 0.0, "trail_s": 0.0,
            "pauses_s": 0.0}
    keep, at = [], 0.0
    for a, b in quiet:
        if a <= 0.02:                              # before the first sound
            info["lead_s"] = round(b, 2)
            at = max(0.0, b - EDGE_KEEP_S)
        elif b >= total - 0.02:                    # after the last
            info["trail_s"] = round(total - a, 2)
            total_end = min(total, a + EDGE_KEEP_S)
            keep.append((at, total_end))
            at = None
            break
        elif b - a > PAUSE_MAX_S:                  # a pause inside the line
            info["pauses_s"] = round(info["pauses_s"] + (b - a)
                                     - PAUSE_KEEP_S, 2)
            keep.append((at, a + PAUSE_KEEP_S / 2))
            at = b - PAUSE_KEEP_S / 2
    if at is not None:
        keep.append((at, total))
    keep = [(a, b) for a, b in keep if b - a > 0.02]
    cut = info["lead_s"] + info["trail_s"] + info["pauses_s"]
    if not keep or cut < 0.05:                     # nothing to take out
        norm.replace(out)
        return dict(info, secs=round(total, 2)), ""
    graph = "".join(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=N/SR/TB[s{i}];"
                    for i, (a, b) in enumerate(keep))
    graph += "".join(f"[s{i}]" for i in range(len(keep))) + (
        f"concat=n={len(keep)}:v=0:a=1[o]")
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(norm), "-filter_complex",
         graph, "-map", "[o]", "-ar", "24000", "-ac", "1", "-c:a",
         "pcm_s16le", str(out)], capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or _secs(out) < 0.2:
        norm.replace(out)                          # untrimmed is still a read
        return dict(info, secs=round(total, 2), lead_s=0.0, trail_s=0.0,
                    pauses_s=0.0), ""
    norm.unlink(missing_ok=True)
    return dict(info, secs=round(_secs(out), 2)), ""


def _ask(fn, text: str, out: Path, voice: str, attempt: int
         ) -> tuple[bool, str]:
    """One read from an engine: (ok, why not). An engine may answer True /
    False or (ok, why), and may take which `attempt` this is."""
    import inspect
    try:
        takes = "attempt" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        takes = False
    got = fn(text, out, voice, attempt=attempt) if takes \
        else fn(text, out, voice)
    ok, why = got if isinstance(got, tuple) else (got, "")
    return bool(ok), str(why or "")


def _count(text: str) -> int:
    """How many words the voice is handed for `text`."""
    from shared import spoken
    return len(_wordlist(spoken.say(str(text or "").strip())))


def cap_s(name: str, cfg: dict) -> float:
    """The most seconds a voiced line may run (the registry's
    `open_max_s` / `close_max_s`); 0 when it names none."""
    return float(cfg.get(f"{name}_max_s") or 0.0)


def budget_s(text: str, name: str, cfg: dict) -> float:
    """The seconds a line is PLANNED at before it is voiced: its words at
    the registry's slowest rate, never over its cap. `fit` holds the
    voiced line to it."""
    secs = _count(text) / float(cfg["rate_min"]) + FIT_SLACK_S
    cap = cap_s(name, cfg)
    return round(min(secs, cap) if cap else secs, 2)


def fit(wav: Path, n_words: int, cfg: dict) -> tuple[Path, float, float]:
    """(wav, seconds, tempo): a voiced line brought inside the registry's
    speaking rate (`rate_min`..`rate_max`, words a second) by changing its
    tempo, pitch kept, by at most `max_tempo` either way. The 2026-12-15
    dry run's one take read 26 words in 13.6s, 1.9 words a second: a
    monologue. A registry that names no rate fits nothing."""
    secs = _secs(wav)
    lo, hi = float(cfg.get("rate_min") or 0), float(cfg.get("rate_max") or 0)
    most = float(cfg.get("max_tempo") or 1.0)
    if secs <= 0 or not n_words or not lo or not hi or most <= 1.0:
        return wav, secs, 1.0
    rate, tempo = n_words / secs, 1.0
    if rate < lo:
        tempo = min(most, lo / rate)
    elif rate > hi:
        tempo = max(1.0 / most, hi / rate)
    if abs(tempo - 1.0) < 0.02:
        return wav, secs, 1.0
    out = wav.with_name(wav.stem + ".fit.wav")
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav),
                        "-af", f"atempo={tempo:.4f}", "-ar", "24000",
                        "-ac", "1", "-c:a", "pcm_s16le", str(out)],
                       check=True, capture_output=True, timeout=120)
        got = _secs(out)
        if got > 0:
            return out, got, round(tempo, 3)
    except Exception:  # noqa: BLE001 — unfitted: the cap below still holds
        pass
    return wav, secs, 1.0


def speak(take: dict, work: Path, cfg: dict | None = None,
          engines: dict | None = None) -> tuple[dict | None, str]:
    """Voice the take's lines with ONE engine (the voice never changes
    inside a video): ({"engine", "voice", "open": {"text","wav","secs",
    "rate","tempo","read"}, "close": {...}, "dropped": {name: why}}, "")
    or (None, why). Every line goes through `spoken.say` first. Each read
    is MEASURED (`tighten`: decoded, its silence cut off and its long
    pauses squeezed, the seconds counted from the samples) and the log
    says what was found. A read that would need more than the registry's
    `reread_tempo` to reach `rate_min` is ASKED FOR AGAIN, up to the
    registry's `voice_tries` reads on an engine that reads differently
    each time (`REREAD`), and the quickest is kept. Then the line is
    fitted (`fit`) and DROPPED when it still runs past its cap in seconds
    or was never a usable read: the OTHER line still plays, in the same
    voice (2026-12-15: six takes of fourteen died whole because one line
    of one engine read slow). An engine that hands back NO audio is down,
    and the next engine voices the whole take. No engine reachable is no
    take, never a stand-in."""
    from shared import spoken
    cfg = config() if cfg is None else cfg
    engines = ENGINES if engines is None else engines
    voices = cfg.get("voice") or {}
    work.mkdir(parents=True, exist_ok=True)
    names = [n for n in ("open", "close")
             if str(take.get(n) or "").strip()]
    lo = float(cfg.get("rate_min") or 0)
    # a read that needs more stretch than the registry's `reread_tempo`
    # is asked for again: a quicker read beats a bigger stretch
    easy = max(1.0, float(cfg.get("reread_tempo")
                          or cfg.get("max_tempo") or 1.0))
    enough = max(RATE_MIN, lo / easy) if lo else RATE_MIN
    why, heard = [], False
    for eng, fn in engines.items():
        voice = voices.get(eng)
        if not voice or not names:
            continue
        reads = max(1, int(cfg.get("voice_tries") or 1)) \
            if eng in REREAD else 1
        got = {"engine": eng, "voice": voice, "dropped": {}}
        for name in names:
            text = str(take.get(name) or "").strip()
            said = spoken.say(text)
            n = len(_wordlist(said))
            key = hashlib.sha256(f"{eng}\0{voice}\0{said}".encode()
                                 ).hexdigest()[:16]
            best, bad = _VOICED.get(key), []
            if not (best and Path(best["wav"]).exists()):
                best = None
                for k in range(reads):
                    raw = work / f"take_{name}_{eng}_{key}_{k}.raw.wav"
                    try:
                        ok, note = _ask(fn, said, raw, voice, k)
                    except Exception as e:  # noqa: BLE001
                        ok, note = False, type(e).__name__
                    if not ok or not raw.exists():
                        bad.append("no audio for the " + name
                                   + (f" ({note})" if note else ""))
                        got = None if best is None else got
                        break
                    m, note = tighten(
                        raw, work / f"take_{name}_{eng}_{key}_{k}.wav")
                    if not m:
                        bad.append(f"the {name}: {note}")
                        continue
                    heard = True
                    rate = n / max(m["secs"], 0.01)
                    print(f"[take] {eng} read {k + 1} of the {name}: "
                          f"{m['raw_s']}s as it came ({m['lead_s']}s "
                          f"silent before, {m['trail_s']}s after, "
                          f"{m['pauses_s']}s of pauses taken out), "
                          f"{m['secs']}s of speech, {rate:.2f} words a "
                          "second", flush=True)
                    if not RATE_MIN <= rate <= RATE_MAX:
                        bad.append(f"the {name} came out at {rate:.1f} "
                                   f"words a second ({n} words in "
                                   f"{m['secs']}s; {m['raw_s']}s as it "
                                   "came)")
                    elif best is None or rate > best["rate"]:
                        best = {"wav": str(work / f"take_{name}_{eng}_"
                                           f"{key}_{k}.wav"),
                                "rate": rate, "read": k + 1}
                    if best and best["rate"] >= enough:
                        break
                    if k + 1 < reads:
                        print(f"[take] the {name} read slow (it needs "
                              f"{enough:.2f} words a second before any "
                              "tempo): asked for again, faster",
                              flush=True)
                if got is None:
                    why.append(f"{eng}: " + "; ".join(bad)[:260])
                    break
                if best is None:
                    got["dropped"][name] = "; ".join(bad)[:300] \
                        or f"the {name} was not voiced"
                    print(f"[take] {eng}: {got['dropped'][name]} — the "
                          f"{name} is left out", flush=True)
                    continue
                _VOICED[key] = best
            wav = Path(best["wav"])
            fitted, secs, tempo = fit(wav, n, cfg)
            cap = cap_s(name, cfg)
            if cap and secs > cap + 0.05:
                got["dropped"][name] = (
                    f"the {name} runs {secs:.1f}s voiced ({n} words), the "
                    f"cap is {cap:g}s")
                print(f"[take] {got['dropped'][name]} — left out",
                      flush=True)
                continue
            got[name] = {"text": text, "wav": str(fitted),
                         "secs": round(secs, 2),
                         "rate": round(n / max(secs, 0.01), 2),
                         "tempo": tempo, "read": best.get("read", 1)}
        if got and not any(n in got for n in names):
            why.append(f"{eng}: " + "; ".join(got["dropped"].values()))
            continue
        if got:
            print(f"[take] voiced by {eng} ({voice}): " + ", ".join(
                f"{n} {got[n]['secs']}s at {got[n]['rate']} words a second"
                + (f" (tempo {got[n]['tempo']})"
                   if got[n]["tempo"] != 1.0 else "")
                for n in names if n in got), flush=True)
            return got, ""
    if not why:
        return None, "no voice engine is set up for this run"
    return None, ("no line could be voiced: " if heard
                  else "no voice engine: ") + "; ".join(why)[:600]


# --------------------------------------------------------------------------
# Room: the take goes AFTER the payoff, over footage that is still moving.
# --------------------------------------------------------------------------
def draft_lines(wrote: dict, cfg: dict, work: Path, *,
                unless_captioned: bool = False) -> dict:
    """A written take as `make_room` takes it, NOT YET VOICED: each line
    with the seconds it is expected to run (`secs`, `budget_s`) and the
    MOST it may (`most`, its cap in seconds). Room is made for `most`: a
    voiced line within its cap always fits, and `voice` hands back what
    the measured line did not need. `voice` pays for the audio inside the
    render, and not at all for a cut whose footage turns out to caption
    itself when `unless_captioned` (the sports run refuses that cut as
    someone else's edit)."""
    out = {"pending": {"work": str(work),
                       "unless_captioned": bool(unless_captioned)}}
    if isinstance(wrote.get("by"), dict):
        out["by"] = dict(wrote["by"])
    for name in ("open", "close"):
        text = str(wrote.get(name) or "").strip()
        if text:
            secs = budget_s(text, name, cfg)
            out[name] = {"text": text, "secs": secs,
                         "most": max(secs, cap_s(name, cfg))}
    return out


def make_room(edit: dict, words: list[dict], dur: float,
              voiced: dict, tail: dict | None = None) -> dict:
    """Find the closing line somewhere to live and write the spec the
    editor reads into `edit["take"]`. In order: (a) footage that goes on
    after the payoff's last word: the cut's end is carried far enough for
    the line; (b) the source ends on its payoff: the line is joined after
    the cut (`tail`, at render time), over seconds of this same video the
    cut does not show (`close_on["own"]`: there are some) and, failing
    that, over checked footage of who `tail` names ({"who", "team",
    "sport", "title"}); (c) neither: the closing line is dropped and the
    spec says so. Never over the payoff, never over a held frame. Clock:
    the source's."""
    cut = edit.get("cut") or {"start": 0.0, "end": dur}
    lo = float(cut.get("start") or 0.0)
    hi = float(cut.get("end") or dur)
    spec = {"engine": voiced.get("engine"), "voice": voiced.get("voice")}
    if isinstance(voiced.get("by"), dict):
        spec["by"] = dict(voiced["by"])
    if voiced.get("pending"):
        spec["pending"] = dict(voiced["pending"])
    if voiced.get("open"):
        spec["open"] = dict(voiced["open"])
    edit["take"] = spec
    if not voiced.get("close"):
        spec["close_skipped"] = (voiced.get("dropped") or {}).get(
            "close") or "no closing line was written"
        return edit
    last = max((float(w["e"]) for w in words or []
                if lo <= float(w["s"]) and float(w["e"]) <= hi + 0.05),
               default=lo)
    # ROOM IS MADE FOR THE MOST THE LINE MAY RUN, never for a guess the
    # voice then misses (2026-12-15: "the close runs 5.6s voiced, the cut
    # had room for 4.3s — left out", three closes of five). What the
    # measured line does not need is handed back by `voice`.
    close = voiced["close"]
    least = GAP_S + float(close["secs"]) + END_PAD_S
    need = GAP_S + float(close.get("most") or close["secs"]) + END_PAD_S
    cap = min(dur, float(edit.get("card_at") or dur), lo + MAX_CUT_S)
    who = str((tail or {}).get("who") or "").strip()
    # SOMEWHERE RELIABLE (2026-12-16, sports.yml 49483016611: nine of
    # about sixteen closes dropped on "no footage of X was found"; the
    # finder's converters time out from the runner and its check needs a
    # brain that had run out). Before the finder is asked, the closing
    # line may live on seconds of THIS video the cut does not show
    # (`own_footage`, measured at render time on the cut as it then is).
    end = max(hi, min(cap, last + need))
    shown = (edit.get("spliced") or {}).get("spans") or [[lo, end]]
    spliced = bool((edit.get("spliced") or {}).get("spans"))
    own = any(b - a >= OWN_LEAST_S for a, b in own_gaps(
        shown, None if spliced else dur,
        None if spliced else edit.get("card_at")))
    on = {"who": who, "team": str((tail or {}).get("team") or ""),
          "sport": str((tail or {}).get("sport") or ""),
          "title": str((tail or {}).get("title") or ""), "own": own} \
        if (who or own) and (hi - lo) + need <= MAX_CUT_S else None
    where = " or ".join(x for x in (
        "seconds of this video the cut does not show" if own else "",
        f"checked footage of {who!r}" if who else "") if x)
    if last + least <= end + 0.01:
        spec["close"] = dict(close)
        spec["close_after"] = round(last, 2)
        if end > hi + 0.01:
            print(f"[take] the cut runs up to {end - hi:.1f}s longer so the "
                  "take lands after the payoff", flush=True)
            edit["cut"] = {"start": round(lo, 2), "end": round(end, 2)}
            spec["close_added"] = round(end - hi, 2)
        if on and last + need > end + 0.01:
            # room for the line as expected, not for the most it may run:
            # a line that comes out longer goes over checked footage
            spec["close_else"] = dict(on, why=(
                f"{end - last:.1f}s of footage after the payoff"))
        return edit
    short = (f"no footage after the payoff ({cap - last:.1f}s left, the take "
             f"needs {least:.1f}s)")
    if on:
        spec["close"] = dict(close)
        spec["close_on"] = dict(on, why=short)
        print(f"[take] {short}: the closing line goes over {where}, "
              "after the cut", flush=True)
        return edit
    spec["close_skipped"] = short
    print(f"[take] closing line dropped: {short}", flush=True)
    return edit


# --------------------------------------------------------------------------
# The editor's side (third_capture/clip_edit.edit): windows, words, mix.
# --------------------------------------------------------------------------
def _line_ok(ln, pending: bool) -> bool:
    return isinstance(ln, dict) and bool(ln.get("text")) and (
        pending or bool(ln.get("wav") and Path(ln["wav"]).exists()))


def plan(spec: dict | None, dur: float, t0: float = 0.0,
         cfg: dict | None = None) -> dict | None:
    """The take on the CUT's clock, or None. `lines` each carry `at` (the
    voice starts), `secs`, and the `duck` window the source is held under;
    `tail` is a closing line that goes over footage joined after the cut
    (`close_on`). A closing line that would start before the payoff's
    last word has finished is dropped here too: the guards that trim a
    dead tail run after `make_room`. A `pending` spec is planned at its
    budgeted seconds and voiced later (`voice`)."""
    if not isinstance(spec, dict):
        return None
    cfg = config() if cfg is None else cfg
    pending = spec.get("pending") if isinstance(spec.get("pending"), dict) \
        else None
    lines, dropped, tail_ = [], spec.get("close_skipped") or "", None
    o, c = spec.get("open"), spec.get("close")
    if _line_ok(o, bool(pending)):
        secs = float(o["secs"])
        if OPEN_AT + secs + AFTER_S < dur - 1.0:
            lines.append({"name": "open", "text": o["text"],
                          "wav": o.get("wav"), "at": OPEN_AT, "secs": secs,
                          "duck": (0.0, round(OPEN_AT + secs + AFTER_S, 2))})
    if _line_ok(c, bool(pending)) and isinstance(spec.get("close_on"), dict):
        tail_ = {"name": "close", "text": c["text"], "wav": c.get("wav"),
                 "secs": float(c["secs"]), **spec["close_on"]}
    elif _line_ok(c, bool(pending)) and pending:
        # NOT VOICED YET: it starts when the payoff has finished and may
        # run to the end of the cut. `voice` holds the measured line to
        # that room and ends the cut on it. Dropped here only when the
        # quickest read the registry allows could not fit.
        after = float(spec.get("close_after") or 0.0) - float(t0 or 0.0)
        busy = lines[-1]["duck"][1] if lines else 0.0
        at = max(after + GAP_S, busy + 1.0)
        room = dur - END_PAD_S - at
        quick = _count(c["text"]) / float(cfg.get("rate_max") or RATE_MAX)
        if room + 0.05 >= quick:
            lines.append({"name": "close", "text": c["text"], "wav": None,
                          "at": round(at, 2),
                          "secs": round(min(float(c["secs"]), room), 2),
                          "room": round(room, 2),
                          "duck": (round(max(0.0, at - AFTER_S), 2),
                                   round(dur, 2))})
        elif isinstance(spec.get("close_else"), dict):
            tail_ = {"name": "close", "text": c["text"], "wav": None,
                     "secs": float(c["secs"]), **spec["close_else"]}
        else:
            dropped = (f"the cut ends {dur - after:.1f}s after the payoff; "
                       f"the take needs at least "
                       f"{quick + GAP_S + END_PAD_S:.1f}s")
            print(f"[take] closing line dropped: {dropped}", flush=True)
    elif _line_ok(c, bool(pending)):
        secs = float(c["secs"])
        at = dur - END_PAD_S - secs
        after = float(spec.get("close_after") or 0.0) - float(t0 or 0.0)
        busy = lines[-1]["duck"][1] if lines else 0.0
        if at >= after + GAP_S - 0.15 and at >= busy + 1.0:
            lines.append({"name": "close", "text": c["text"],
                          "wav": c.get("wav"), "at": round(at, 2),
                          "secs": secs,
                          "duck": (round(max(0.0, at - AFTER_S), 2),
                                   round(dur, 2))})
        else:
            dropped = (f"the cut ends {dur - after:.1f}s after the payoff; "
                       f"the take needs {secs + GAP_S + END_PAD_S:.1f}s")
            print(f"[take] closing line dropped: {dropped}", flush=True)
    if not lines and not tail_:
        return None
    return {"lines": lines, "tail": tail_, "pending": pending,
            "dur": round(float(dur), 2),
            # what `voice` needs to end the cut on the measured line
            "close_added": float(spec.get("close_added") or 0.0),
            "close_after": round(float(spec.get("close_after") or 0.0)
                                 - float(t0 or 0.0), 2),
            "close_else": (dict(spec["close_else"]) if isinstance(
                spec.get("close_else"), dict) else None),
            "engine": spec.get("engine"), "by": spec.get("by"),
            "voice": spec.get("voice"), "close_skipped": dropped,
            "duck_db": float(cfg.get("duck_db") or -14),
            "colour": str(cfg.get("caption_colour") or "#FF7A1A")}


#: Why a cut the run is about to refuse was not voiced.
NOT_VOICED = ("not voiced: the footage captions itself, and the run "
              "refuses that cut as someone else's edit")


def voice(p: dict | None, *, captioned: bool = False,
          cfg: dict | None = None, engines: dict | None = None
          ) -> tuple[dict | None, str]:
    """(plan, "") with every line voiced, or (None, why). THE VOICE IS
    PAID FOR LAST (2026-12-15 dry run: the one take that validated was
    voiced, then its cut was skipped as someone else's edit): the editor
    calls this once it has read whether the footage captions itself, and
    a `pending` take marked `unless_captioned` is not voiced when it
    does. A plan made from lines voiced beforehand passes straight
    through. A line that comes out longer than it was planned at, or over
    its cap, is left out; the closing line is re-timed to END with the
    cut."""
    if not p:
        return None, ""
    pend = p.get("pending")
    if not pend:
        return p, ""
    if pend.get("unless_captioned") and captioned:
        print(f"[take] {NOT_VOICED}", flush=True)
        return None, NOT_VOICED
    cfg = config() if cfg is None else cfg
    want = {ln["name"]: ln["text"] for ln in p["lines"]}
    if p.get("tail"):
        want["close"] = p["tail"]["text"]
    got, why = speak(want, Path(pend.get("work") or "."), cfg, engines)
    if not got:
        print(f"[take] no take: {why}", flush=True)
        return None, why
    out = dict(p, pending=None, engine=got["engine"], voice=got["voice"],
               lines=[], tail=None)
    dur = float(p.get("dur") or 0.0)
    placed = False
    for ln in p["lines"]:
        v, name = got.get(ln["name"]), ln["name"]
        room = float(ln.get("room") or ln["secs"])
        if v and name == "close" and v["secs"] > room + 0.05:
            short = (f"the close runs {v['secs']:.1f}s voiced, the cut had "
                     f"room for {room:.1f}s")
            if p.get("close_else"):
                # the footage after the payoff ran out: the line goes over
                # checked footage of who the cut is about instead
                out["tail"] = {"name": "close", "text": ln["text"],
                               "wav": v["wav"], "secs": float(v["secs"]),
                               **dict(p["close_else"], why=short)}
                print(f"[take] {short}: it goes over other footage, "
                      "after the cut", flush=True)
            else:
                got["dropped"]["close"] = short
                print(f"[take] {short} — left out", flush=True)
            v = None
        if not v:
            continue
        ln = dict(ln, wav=v["wav"], secs=float(v["secs"]))
        ln.pop("room", None)
        if name == "open":
            ln["duck"] = (0.0, round(OPEN_AT + ln["secs"] + AFTER_S, 2))
        else:
            # THE CUT ENDS ON OUR SENTENCE: what the cut was carried for
            # the line and the line did not need is handed back; a cut
            # that ran on by itself keeps its end and the line ends with it
            at = float(ln["at"])
            spare = max(0.0, dur - END_PAD_S - ln["secs"] - at)
            back = min(spare, float(p.get("close_added") or 0.0))
            dur -= back
            at += spare - back
            ln.update(at=round(at, 2),
                      duck=(round(max(0.0, at - AFTER_S), 2),
                            round(dur, 2)))
            placed = True
        out["lines"].append(ln)
    if not placed:
        dur -= unneeded_s(p)
    out["dur"] = round(dur, 2)
    if p.get("tail") and got.get("close"):
        out["tail"] = dict(p["tail"], wav=got["close"]["wav"],
                           secs=float(got["close"]["secs"]))
    if got["dropped"].get("close"):
        out["close_skipped"] = got["dropped"]["close"]
    if not out["lines"] and not out["tail"]:
        return None, "; ".join(got["dropped"].values()) or "no line fits"
    return out, ""


#: A cut that gets no closing line after all keeps this long after its
#: payoff's last word.
HOLD_S = 0.6


def unneeded_s(p: dict | None) -> float:
    """The seconds `make_room` carried a cut's end for a closing line that
    is not on it after all (not voiced, too long, gone to b-roll): the
    footage after the payoff that nothing is said over. Never into the
    payoff."""
    if not p:
        return 0.0
    dur = float(p.get("dur") or 0.0)
    after = float(p.get("close_after") or 0.0)
    return round(max(0.0, min(float(p.get("close_added") or 0.0),
                              dur - (after + HOLD_S))), 2)


def handed_back(before: dict | None, after: dict | None) -> float:
    """How much shorter the cut is now the take is voiced (`after`) than
    when it was planned (`before`): the editor ends the render there."""
    if not before or not before.get("pending"):
        return 0.0
    if not after:
        return unneeded_s(before)
    return round(max(0.0, float(before.get("dur") or 0.0)
                     - float(after.get("dur") or 0.0)), 2)


# --------------------------------------------------------------------------
# The closing line over footage of who the cut is about, joined AFTER a
# source that ends on its payoff. The cut-in finder, the cut-in check.
# --------------------------------------------------------------------------
#: SECONDS OF THIS VIDEO THE CUT DOES NOT SHOW (`own_footage`): kept this
#: clear of anything the cut shows, so no frame plays twice...
OWN_MARGIN_S = 0.5
#: ...none shorter than this is worth asking for (`make_room`)...
OWN_LEAST_S = 3.0
#: ...looked for this close to the cut (the nearest seconds are the same
#: scene and the same people)...
OWN_SCAN_S = 40.0
#: ...and of its frames at least this share must differ from the one
#: before: fewer is a held frame, a card or a replay slowed by repeating
#: frames.
OWN_MOVING = 0.6
#: A stretch this dark, this still or this quiet is dead.
OWN_BLACK, OWN_FREEZE, OWN_QUIET = (
    "blackdetect=d=0.1:pic_th=0.90", "freezedetect=n=-50dB:d=0.4",
    "silencedetect=n=-45dB:d=0.5")


def own_gaps(shown, src_dur: float | None = None,
             card_at: float | None = None) -> list[tuple[float, float]]:
    """The spans of a source its cut does NOT show, nearest the end of
    the cut first: after the last shown span (never past `card_at`, the
    broadcast's own card; only when `src_dur` is known), before the
    first, between two. Each is OWN_MARGIN_S clear of what is shown
    (operator: "never replay the same footage twice in a clip")."""
    spans = sorted((float(a), float(b)) for a, b in shown or [] if b > a)
    if not spans:
        return []
    out = []
    if src_dur:
        stop = min(float(src_dur), float(card_at or src_dur))
        out.append((spans[-1][1] + OWN_MARGIN_S, stop))
    out.append((0.0, spans[0][0] - OWN_MARGIN_S))
    out += [(a[1] + OWN_MARGIN_S, b[0] - OWN_MARGIN_S)
            for a, b in zip(spans, spans[1:])][::-1]
    return [(round(a, 2), round(b, 2)) for a, b in out if b - a > 0.05]


def _runs(err: str, start: str, end: str, total: float
          ) -> list[tuple[float, float]]:
    """(from, to) of every run an ffmpeg detector logged; one still open
    when the probe ended runs to `total`."""
    out, open_at = [], None
    for m in re.finditer(rf"({start}|{end}):\s*(-?[\d.]+)", err):
        if m.group(1) == start:
            open_at = float(m.group(2))
        elif open_at is not None:
            out.append((open_at, float(m.group(2))))
            open_at = None
    if open_at is not None:
        out.append((open_at, total))
    return out


def _dead(path: Path, a: float, secs: float) -> dict | None:
    """What is dead in `secs` of `path` from `a`, on that stretch's own
    clock: {"black", "frozen", "quiet"} runs, or None when it could not
    be read (then it is not used: nothing unmeasured is joined on)."""
    try:
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-v", "info", "-ss", f"{a:.2f}",
             "-t", f"{secs:.2f}", "-i", str(path), "-vf",
             f"{OWN_BLACK},{OWN_FREEZE}", "-af", OWN_QUIET,
             "-f", "null", "-"],
            capture_output=True, text=True, timeout=180)
    except Exception:  # noqa: BLE001
        return None
    err = r.stderr or ""
    if r.returncode != 0:
        # a source with no sound: the picture is still measured, and the
        # whole of it counts as quiet
        try:
            r = subprocess.run(
                ["ffmpeg", "-hide_banner", "-v", "info", "-ss", f"{a:.2f}",
                 "-t", f"{secs:.2f}", "-i", str(path), "-an", "-vf",
                 f"{OWN_BLACK},{OWN_FREEZE}", "-f", "null", "-"],
                capture_output=True, text=True, timeout=180)
        except Exception:  # noqa: BLE001
            return None
        if r.returncode != 0:
            return None
        err = (r.stderr or "") + f"\nsilence_start: 0\nsilence_end: {secs}"
    return {"black": _runs(err, "black_start", "black_end", secs),
            "frozen": _runs(err, "freeze_start", "freeze_end", secs),
            "quiet": _runs(err, "silence_start", "silence_end", secs)}


def _frames(path: Path, vf: str = "") -> int:
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-v", "info", "-i", str(path), "-an",
         "-vf", (vf + "," if vf else "") + "showinfo", "-f", "null", "-"],
        capture_output=True, text=True, timeout=180)
    return len(re.findall(r"pts_time:", r.stderr or "")) \
        if r.returncode == 0 else 0


def moving(path: Path) -> float:
    """The share of a piece's frames that differ from the frame before
    (0..1; 0 when it could not be read). A held frame, a card and a
    replay slowed by repeating frames all come out low."""
    try:
        n = _frames(Path(path))
        return round(_frames(Path(path), "mpdecimate") / n, 3) if n else 0.0
    except Exception:  # noqa: BLE001
        return 0.0


def _overlap(runs, a: float, b: float) -> float:
    return sum(max(0.0, min(b, y) - max(a, x)) for x, y in runs)


def own_footage(source: dict | None, need: float, least: float, work: Path
                ) -> tuple[dict | None, str]:
    """Seconds of THIS video that its cut does not show, for the closing
    line to play over: ({"path", "secs", "from_s", "sound"}, "") or
    (None, why). `source` is {"path", "shown": [(from, to), ...]} on the
    source's own clock, with "dur" and "card_at" when known and "after":
    False when nothing after the last shown span may be used. A window is
    taken from an `own_gaps` span, as long as the voiced line needs
    (`need`, never under `least`), and it is MEASURED before it is used:
    no black, no frozen frame anywhere in it (a card, a still, a paused
    stream), then the least silence (the crowd or someone talking, not
    dead air), then the nearest to where the cut ends; and the piece as
    cut must move (`moving`: a held frame or frame-repeated slow motion
    is refused). It plays once, at its own speed, with its own sound.
    Never raises."""
    try:
        if not source or not source.get("path"):
            return None, "no source to look in"
        path = Path(source["path"])
        # "after": False when what follows the last shown span is not
        # known to be clear of the broadcast's own card (a spliced cut)
        dur = (float(source.get("dur") or 0.0) or _media_secs(path)) \
            if source.get("after", True) else None
        gaps = [g for g in own_gaps(source.get("shown"), dur,
                                    source.get("card_at"))
                if g[1] - g[0] + 0.05 >= least]
        if not gaps:
            return None, (f"the cut leaves no {least:.1f}s of its own "
                          "video unshown")
        ends = [float(b) for _a, b in source.get("shown") or []]
        cut_end = max(ends) if ends else 0.0
        work = Path(work)
        work.mkdir(parents=True, exist_ok=True)
        why, picks = "", []
        for a, b in gaps:
            # the OWN_SCAN_S of the gap nearest the cut
            if b - a > OWN_SCAN_S:
                a, b = (a, a + OWN_SCAN_S) if a >= cut_end \
                    else (b - OWN_SCAN_S, b)
            dead = _dead(path, a, b - a)
            if dead is None:
                why = why or "its own video could not be measured"
                continue
            want = min(need, b - a)
            k, found = 0.0, False
            while k + want <= (b - a) + 0.01:
                if _overlap(dead["black"] + dead["frozen"], k, k + want) \
                        < 0.05:
                    at = a + k
                    picks.append((round(_overlap(dead["quiet"], k,
                                                 k + want), 1),
                                  round(abs((at if at >= cut_end
                                             else at + want) - cut_end), 1),
                                  at, want))
                    found = True
                k += 0.5
            if not found:
                why = why or ("what the cut does not show of its own video "
                              "is black or a frozen frame")
        for n, (_quiet, _far, at, want) in enumerate(sorted(picks)[:3]):
            out = work / f"own{n}.mp4"
            r = subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-t",
                 f"{want:.2f}", "-i", str(path), "-c:v", "libx264",
                 "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "160k", str(out)],
                capture_output=True, text=True, timeout=300)
            got = _media_secs(out) if r.returncode == 0 else 0.0
            if got + 0.15 < least:
                why = why or "its own video would not cut"
                continue
            share = moving(out)
            if share < OWN_MOVING:
                why = why or (f"what the cut does not show of its own video "
                              f"is held or slowed ({share:.0%} of its "
                              "frames move)")
                continue
            sound = "audio" in subprocess.run(
                ["ffprobe", "-v", "quiet", "-select_streams", "a",
                 "-show_entries", "stream=codec_type", "-of", "csv=p=0",
                 str(out)], capture_output=True, text=True,
                timeout=30).stdout
            return ({"path": str(out), "secs": round(min(got, want), 2),
                     "from_s": round(at, 2), "sound": sound, "own": True},
                    "")
        return None, why or "nothing its cut does not show could be used"
    except Exception as e:  # noqa: BLE001
        return None, f"its own video could not be used ({type(e).__name__})"


def tail(clip: Path, p: dict, work: Path, *, w: int, h: int,
         used: list[dict] | None = None, title: str = "",
         y: int | None = None, source: dict | None = None
         ) -> tuple[dict | None, str]:
    """Join the closing line to `clip` IN PLACE, spoken over footage that
    is not in the cut: ({"name", "text", "at", "secs", "over", "home",
    "url"}, "") or (None, leaving `clip` as it was, why). In order:

    OWN FOOTAGE (`home: "own_footage"`): seconds of the SAME source video
    the cut does not show (`own_footage` over `source`), measured, with
    the source's own sound ducked under the voice as the cold open's is.
    It needs no finder, no converter and no brain.

    B-ROLL (`home: "broll"`): footage of the person the cut is about.
    `find_footage.any_play` (a reel titled with their name), then
    `cut_in.verify` on the very seconds that play, every frame: the same
    two checks a loose cut-in passes. It is asked for at the VOICED
    line's length plus margin, and a second checked moment makes up what
    the first leaves short (`TAIL_PIECES`). `used` are the cut-ins this
    video already shows ({"url", "from_s"}): never the same footage twice
    in a clip.

    Either plays at its own speed for its own length; nothing is held,
    slowed or looped. Never raises."""
    from third_capture.shot_plan import crop_vf, fill_crop
    t = (p or {}).get("tail")
    if not t or not t.get("wav"):
        return None, "no closing line to place"
    try:
        from third_capture import cut_in
        work = Path(work)
        work.mkdir(parents=True, exist_ok=True)
        voiced = float(t["secs"])
        need = round(GAP_S + voiced + END_PAD_S, 2)
        least = round(TAIL_LEAD_S + voiced + TAIL_OUT_S, 2)
        clip_s = _media_secs(clip)
        if clip_s <= 0 or clip_s + need > MAX_CUT_S + 1.0:
            return None, (f"the cut runs {clip_s:.1f}s; {need:.1f}s more "
                          "is past a Short")
        who = str(t.get("who") or "").strip()
        pieces, have, why, own = [], 0.0, "", None
        if t.get("own", True) and source:
            own, why = own_footage(source, need, least, work / "own")
            if own:
                pieces, have = [(own, float(own["secs"]))], float(own["secs"])
            else:
                print(f"[take] no seconds of its own video for the closing "
                      f"line: {why}", flush=True)
        if not pieces and not who:
            return None, why or "nobody to find footage of"
        if not pieces:
            pieces, have, why = _broll(t, need, least, work, used, title)
        if not pieces:
            return None, why
        if have + 0.05 < least:
            return None, (f"the footage of {who!r} runs {have:.1f}s, "
                          f"the take needs {least:.1f}s")
        total = round(min(have, need), 2)
        # less footage than asked: the margin shrinks, the line does not
        gap = GAP_S if total + 0.05 >= need else round(max(
            TAIL_LEAD_S, (total - voiced) * GAP_S / (GAP_S + END_PAD_S)), 2)
        line = dict(t, at=gap, duck=(0.0, total))
        ass = build_ass({"lines": [line], "colour": p["colour"]},
                        work / "take_tail.ass", y=y)
        from third_capture import clip_edit
        out = work / "with_take.mp4"
        ms = int(round(gap * 1000))
        graph, n = "", len(pieces)
        for i, (hit, got) in enumerate(pieces, start=1):
            graph += (
                f"[{i}:v]{crop_vf(fill_crop(Path(hit['path'])))}"
                f"trim=0:{got:.2f},setpts=PTS-STARTPTS,fps=30,setsar=1,"
                f"{cut_in._lay(f'tk{i}', w, h)};"
                f"[tk{i}]fps=30,format=yuv420p,setsar=1,settb=1/30[tq{i}];")
        voice_in = "ta" if not (own and own.get("sound")) else "tvo"
        graph += "".join(f"[tq{i}]" for i in range(1, n + 1)) + (
            f"concat=n={n}:v=1:a=0[tk];"
            f"[tk]ass={ass}:fontsdir={clip_edit.FONTS_DIR},fps=30,"
            f"format=yuv420p,setsar=1,settb=1/30[tv];"
            f"[0:v]fps=30,format=yuv420p,setsar=1,settb=1/30[cv];"
            f"[cv][tv]concat=n=2:v=1:a=0[vout];"
            f"[{n + 1}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"loudnorm=I=-14:TP=-1.5:LRA=7,aresample=48000,"
            f"afade=t=in:d=0.03,adelay={ms}:all=1,"
            f"apad=whole_dur={total:.2f},atrim=0:{total:.2f}[{voice_in}];")
        if voice_in == "tvo":
            # ITS OWN SOUND, DUCKED UNDER OUR VOICE, as the cold open's is:
            # the crowd stays in the room, it does not go silent
            g = 10 ** (float(p.get("duck_db") or -14) / 20.0)
            graph += (
                f"[1:a]aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=0:{total:.2f},asetpts=PTS-STARTPTS,"
                f"volume={g:.4f},afade=t=in:d={FADE_S},"
                f"afade=t=out:st={max(0.0, total - FADE_S):.2f}:d={FADE_S},"
                f"apad=whole_dur={total:.2f},atrim=0:{total:.2f}[tso];"
                f"[tso][tvo]amix=inputs=2:normalize=0:dropout_transition=0"
                f":duration=first[ta];")
        graph += (
            f"[0:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"atrim=0:{clip_s:.3f},apad=whole_dur={clip_s:.3f}[ca];"
            f"[ca][ta]concat=n=2:v=0:a=1[aout]")
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(clip)]
        for hit, _got in pieces:
            cmd += ["-i", str(hit["path"])]
        r = subprocess.run(
            cmd + ["-i", str(t["wav"]), "-filter_complex",
                   graph, "-map", "[vout]", "-map", "[aout]", "-t",
                   f"{clip_s + total:.3f}", "-c:v", "libx264", "-preset",
                   "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30",
                   "-c:a", "aac", "-b:a", "160k", str(out)],
            capture_output=True, text=True, timeout=600)
        if r.returncode != 0 or _media_secs(out) < clip_s + total - 0.5:
            err = " | ".join((r.stderr or "").strip().splitlines()[-2:])
            return None, f"the footage would not join ({err[:160]})"
        out.replace(clip)
        over = ("seconds of this video the cut does not show" if own
                else f"footage of {who}")
        print(f"[take] the closing line plays over {total:.1f}s of "
              + (over if own else f"checked footage of {who!r}")
              + (f" ({n} moments)" if n > 1 else "") + ", after the cut",
              flush=True)
        hit = pieces[0][0]
        return ({"name": "close", "text": t["text"],
                 "at": round(clip_s + gap, 2), "secs": voiced,
                 "duck": [round(clip_s, 2), round(clip_s + total, 2)],
                 "over": over, "home": "own_footage" if own else "broll",
                 "url": hit.get("url"),
                 "from_s": hit.get("from_s"), "pieces": n}, "")
    except Exception as e:  # noqa: BLE001
        return None, f"the footage could not be joined ({type(e).__name__})"


def _broll(t: dict, need: float, least: float, work: Path,
           used: list[dict] | None, title: str
           ) -> tuple[list, float, str]:
    """(pieces, seconds, why): checked footage of who the cut is about,
    for `tail`. THE FOOTAGE IS AS LONG AS THE VOICED LINE (2026-12-15:
    "the footage of 'Tristan da Silva' runs 5.5s, the take needs 6.2s"
    dropped a 5.5s line): the finder is asked for the measured line plus
    its margin; a watched moment that ends sooner is kept and a SECOND
    checked moment makes up the length; and footage that covers the line
    with less margin than asked still carries it. Each piece plays once,
    at its own speed."""
    from funnel import find_footage
    from third_capture import cut_in
    avoid = [{"url": u["url"], "from_s": u.get("from_s")}
             for u in used or [] if u.get("url")]
    pieces, have, why = [], 0.0, ""
    for k in range(TAIL_PIECES):
        want = round(need - have, 2)
        hit = find_footage.any_play(
            t["who"], team=t.get("team") or "",
            sport=t.get("sport") or "", secs=max(want, TAIL_PIECE_S),
            work=work if not k else work / f"more{k}",
            title=title or t.get("title") or "", context=t["text"],
            avoid=list(avoid))
        if not hit:
            why = why or f"no footage of {t['who']!r} was found"
            break
        if any(hit.get("url") == a["url"]
               and (a.get("from_s") is None or hit.get("from_s") is None
                    or abs(float(hit["from_s"]) - float(a["from_s"]))
                    < need + cut_in.MAX_CUT_S) for a in avoid):
            why = why or "the footage found is already in this cut"
            break
        got = min(_media_secs(Path(hit["path"])), want)
        if got < TAIL_PIECE_S:
            why = why or (f"the footage of {t['who']!r} runs "
                          f"{got:.1f}s, the take needs {least:.1f}s")
            break
        it = {"who": t["who"], "look": find_footage.PLAY_LOOK,
              "at": 0.0, "secs": got, "team": t.get("team") or "",
              "sport": t.get("sport") or ""}
        if not cut_in.verify(dict(hit, secs=got), it,
                             work if not k else work / f"more{k}",
                             title or t.get("title") or "",
                             loose=t["who"]):
            why = why or (f"the footage of {t['who']!r} did not pass "
                          "the cut-in check")
            break
        pieces.append((hit, got))
        have = round(have + got, 2)
        avoid.append({"url": hit.get("url"), "from_s": hit.get("from_s")})
        if have + 0.05 >= need:
            break
    return pieces, have, why


#: The closing line over joined footage: the least footage outside the
#: voice a short moment may leave (before, after)...
TAIL_LEAD_S, TAIL_OUT_S = 0.15, 0.1
#: ...how many checked moments may make up its length, none shorter than
#: this (a shot under it is a flash).
TAIL_PIECES, TAIL_PIECE_S = 2, 1.5


def _media_secs(path: Path) -> float:
    try:
        return float(subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30).stdout.strip())
    except Exception:  # noqa: BLE001
        return 0.0


def clear_of(words: list[dict], p: dict | None) -> list[dict]:
    """The clip's own spoken words outside the take: while our voice is up
    the source is ducked, and its captions under ours are two sets of
    words on one frame."""
    if not p or not p["lines"]:
        return words
    spans = [ln["duck"] for ln in p["lines"]]
    return [w for w in words or []
            if not any(float(w["s"]) < b and float(w["e"]) > a
                       for a, b in spans)]


def narrator_words(p: dict) -> list[dict]:
    """The narrator's words with times on the cut's clock, each word given
    its share of the line by its length (no listener needed)."""
    out = []
    for ln in p["lines"]:
        toks = ln["text"].split()
        weights = [len(re.sub(r"\W", "", t)) + 1.5 for t in toks]
        total, t = sum(weights) or 1.0, float(ln["at"])
        for tok, w in zip(toks, weights):
            d = float(ln["secs"]) * w / total
            out.append({"w": tok, "s": round(t, 3), "e": round(t + d, 3),
                        "line": ln["name"]})
            t += d
    return out


def _ass_colour(hex_colour: str) -> str:
    h = hex_colour.lstrip("#")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def build_ass(p: dict, out: Path, *, y: int | None = None) -> Path:
    """The narrator's captions as their own subtitle file: the clip's
    word-pop look in OUR colour and a size down, so a muted viewer reads
    them and knows they are Baller Bro's, not the athlete's."""
    from shared import captions
    from third_capture import clip_edit
    from third_capture.caption_line import SPEECH_Y
    y = SPEECH_Y if y is None else y
    head = clip_edit._ASS_HEADER.replace(
        "\n[Events]",
        f"Style: Take,Anton,{CAPTION_SIZE},{_ass_colour(p['colour'])},"
        f"{_ass_colour(p['colour'])},&H00000000,&H00000000,0,0,0,0,100,100,"
        "1,0,1,9,2,5,60,60,0,1\n\n[Events]", 1).replace("\n\n\n", "\n\n")
    fx = (r"{\pos(540," + str(y) + r")\shad3\4c&H000000&\fscx60\fscy60"
          r"\t(0,80,\fscx108\fscy108)\t(80,150,\fscx100\fscy100)}")
    lines = [head]
    for name in dict.fromkeys(ln["name"] for ln in p["lines"]):
        ws = [w for w in narrator_words(p) if w["line"] == name]
        for grp in captions.group_words(
                ws, max_words=3, max_gap=0.6, max_span=float("inf"),
                break_on_punct=True, break_chars=".?!,", drop_empty=True):
            toks = " ".join(clip_edit._clean(g["w"]) for g in grp)
            if not toks.strip() or clip_edit._CAPTION_BLOCKLIST.search(toks):
                continue
            s, e = grp[0]["s"], max(grp[-1]["e"], grp[0]["s"] + 0.35)
            lines.append(f"Dialogue: 2,{clip_edit._ts(s)},"
                         f"{clip_edit._ts(e)},Take,{fx}{toks}\n")
    out.write_text("".join(lines))
    return out


def duck_expr(p: dict) -> str:
    """The source's gain over time: 1 outside the take, `duck_db` under the
    voice, a FADE_S ramp each side."""
    g = 10 ** (float(p["duck_db"]) / 20.0)
    env = [f"clip((t-{a - FADE_S:.3f})/{FADE_S},0,1)"
           f"*clip(({b + FADE_S:.3f}-t)/{FADE_S},0,1)"
           for a, b in (ln["duck"] for ln in p["lines"])]
    peak = env[0]
    for e in env[1:]:
        peak = f"max({peak},{e})"
    return f"1-{1 - g:.4f}*{peak}"


def audio_graph(p: dict, voice_in: str, first_input: int,
                out: str) -> tuple[str, list[Path]]:
    """(filter fragment, extra input files). `[voice_in]` is the clip's
    sound; the fragment ducks it under each line, brings each line in at
    the clip's own loudness, and leaves the mix in `[out]`."""
    frags = [f"[{voice_in}]aresample=48000,volume='{duck_expr(p)}'"
             f":eval=frame[{out}d]"]
    files, tags = [], [f"[{out}d]"]
    for i, ln in enumerate(p["lines"]):
        files.append(Path(ln["wav"]))
        ms = int(round(float(ln["at"]) * 1000))
        frags.append(
            f"[{first_input + i}:a]aresample=48000,"
            "aformat=channel_layouts=stereo,loudnorm=I=-14:TP=-1.5:LRA=7,"
            f"aresample=48000,afade=t=in:d=0.03,adelay={ms}:all=1[{out}v{i}]")
        tags.append(f"[{out}v{i}]")
    frags.append(f"{''.join(tags)}amix=inputs={len(tags)}:normalize=0"
                 f":dropout_transition=0:duration=first[{out}]")
    return ";".join(frags), files


def summary(p: dict | None, spec: dict | None = None,
            tail_line: dict | None = None, why: str = "") -> dict | None:
    """What went into the video, for the ledger, the report row and the
    sidecar: each line's words and seconds (and what footage a closing
    line plays over), the engine and the voice; `close_skipped` says why
    a take has no closing line."""
    if not p or not (p.get("lines") or tail_line):
        return None
    lines = [{"name": ln["name"], "text": ln["text"],
              "at": ln["at"], "secs": ln["secs"],
              "duck": list(ln["duck"])} for ln in p["lines"]]
    if tail_line:
        lines.append(dict(tail_line))
    skipped = p.get("close_skipped") or (why if not any(
        ln["name"] == "close" for ln in lines) else "")
    close = next((ln for ln in lines if ln["name"] == "close"), None)
    return {"engine": p.get("engine"), "voice": p.get("voice"),
            "duck_db": p.get("duck_db"), "lines": lines,
            # where the closing line lives: one of CLOSE_HOMES
            "close_home": (close.get("home") or CLOSE_HOMES[0]) if close
            else CLOSE_HOMES[-1],
            **({"by": dict(p["by"])} if isinstance(p.get("by"), dict)
               else {}),
            **({"close_skipped": skipped} if skipped else {})}


#: Where a closing line may live, in the order they are tried.
CLOSE_HOMES = ("after_payoff", "own_footage", "broll", "none")


def sidecar(mp4: Path, ledger_take: dict | None, post: dict | None = None,
            ) -> Path:
    """The take's audit record beside the render: what Baller Bro said
    over which post, when, in whose voice — or why it said nothing."""
    out = Path(mp4).with_suffix(".take.json")
    out.write_text(json.dumps(
        {"post_title": (post or {}).get("post_title"),
         "permalink": (post or {}).get("permalink"),
         "take": ledger_take}, indent=1, default=str))
    return out
