"""THE STORY GATE: a 3D short's SCRIPT is judged as a story before a single shot is built (2026-11-23).

caaleb, 2026-11-23: "Ok but why do our scripts suck". Because they were written backwards: a topic, four striking facts,
one line each. A list, not a story; nothing caused the next beat and nothing built to a twist. Lightning shipped with a
payoff (car safety) that did not pay off its title (the ranger struck seven times), and the first honey draft was three
beats of honey trivia under a fake-honey hook. Every check we had looked at the PICTURE; the script was only counted
(pacing caps, a closing question), so a list of trivia passed every gate and was found out after hours of shot work.

Two parts, both binding on every story not grandfathered below:
  links    script.json "links": one word per line after the hook, "so" (it happens because of the line before) or
           "but" (it turns against it). "and" / "and then" is a list, refused. The Twitch channel's stories learned this
           first (validate_edl refuses "and then"); a 3D short is a story too.
  verdict  stories/<story>/story_verdict.json, written by `python story_gate.py judge STORY`: a brain that has never
           seen the topic reads the title and the lines cold, must RETELL the story in one sentence, NAME the twist,
           say whether the ending pays off the title, and name any beat that could be cut without losing the story
           (trivia), and name any line that can't be shown as one big physical event in a real place (caaleb
           2026-11-23, after honey's tests and prices became props on tables: a topic that can't be a spectacle
           never reaches the builder). It is keyed on a hash of the title, lines and links, so changing a word needs a new verdict.
  showable every number and named thing in a spoken line can be seen or counted in ONE phone frame (2026-11-25).
           The lava short failed seven storyboard rounds on lines the gate had passed: "erupted nine times", "a hundred
           diggers and trucks", "only about a hundred people moved back". The board judge grades every shot against its
           spoken line (NOT SHOWN: "every number must be seen as a count or a size"), and no still can show nine
           eruptions or count a hundred of anything, so the shot was lost before it was staged. A floor in code
           (showable_problems: a count above COUNTABLE, "N times", a rate, a percentage, a crowd by magnitude) and a
           question to the cold readers: name, per line, the ONE picture that shows it, or the line fails.
  grounded (operator, 2026-12-04: "did we forget this is supposed to be a data explainer channel ... there's no what,
           when, where, why, how, who ... men drove their pickup truck into a card shop. Okay, like, are they real men?
           When did this happen?"). A story picked from GROUNDED_SINCE on carries "context" {who, what, when, where, why}
           (each the words of the lines that say it: who, what, when and where in the first two lines, why anywhere)
           and "data" {finding, source} (the measured fact it teaches, its source one of the script's urls), and the cold
           readers must be able to say all five and what they LEARNED about the world from the lines alone.
  spoken   (operator, 2026-12-06, after the plastic-brain and wildfire scripts: "Our scripts suck"). Every gate judged
           WHAT a script said and none how it SOUNDS, and the links rule was being obeyed with the words themselves:
           "But it didn't start in anyone's head ... So those flakes ride ... So they pile up ... But it is growing",
           "So how? Near Bordeaux, in a heat wave, ...". The playbook (data_learning/STORY_FIRST_SCRIPT_PLAYBOOK.md §5,
           §8) says it plainly: use but/therefore causality "without repeating the words mechanically", and a line
           that "sounds written rather than spoken" is revised. A link is the LOGIC between two lines, never a word
           the line has to start with. A floor in code (voice_problems: at most one line opens on a connector, no
           throat-clearing like "So how?" or "Here's why") and a question to the cold readers: name every line a
           person would not say out loud that way (stiff), or the story fails.
problems(story, script) lists what fails; store/shots.py refuses to build a shot while it is not empty.
"""
import hashlib, json, os, re, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); from clock import looped   # the video loops (clock.py)

STORIES = Path(__file__).resolve().parents[1] / "stories"
NAME = "story_verdict.json"
PASS = 75
LINKS = {"so", "but"}
# made before the gate existed; never built again. Only shrinks.
GRANDFATHERED = {"checkout", "banana", "saffron", "helium", "cardrewards", "lightning"}

PROMPT = """You are a sharp YouTube Shorts story editor. You have never seen this topic. Read the TITLE and the LINES of a
narrated short (each line is about six seconds on screen, an animated character acts out each one) exactly as a viewer
scrolling past would hear them, and judge it as a STORY, not as a list of facts.

TITLE: {title}
LINES:
{lines}

Answer honestly:
- retell: the story in ONE sentence, as you would tell a friend. If all you can say is "a few facts about X", say that.
- twist: the moment a viewer did not see coming (empty string if there is none).
- payoff: does the last beat pay off what the TITLE and the first line promised? Say how, or why not. {ending_note}
- chain: does every line follow from the one before (it happens BECAUSE of it, or it turns AGAINST it)? Name any line
  that is just "and here is another fact".
- cut: every line (by number) that could be cut without the story losing anything (trivia, a tangent).
- physical: every line (by number) whose fact can NOT be shown as one big physical event in a real place, seen at a
  glance on a phone with the sound off (a storm strike, a dam bursting, seven jars with three going red). A line that
  can only be a number on a sign, a chart, a lab readout or a prop on a table goes here.{grounded_note}
- pictures: for EVERY line, in order, the ONE picture that shows it: a single phone frame, sound off, in which every
  number in the line is seen as a count a viewer can count at a glance or as a size beside something familiar, and
  every named thing is recognisably that thing. Say what is in the frame. One entry per line.
- unshowable: every line (by number) no single frame can show that way: a count too big to count, something that
  happened "nine times", a rate, a share of a total nobody sees, a vague crowd, a fact only the voice can state.
- context: from the lines ALONE, who it is about (real, named or described people or place), what happened, when,
  where, and why it happened or why it matters. An empty string for any the lines do not say; do not guess.
- learned: the one true thing about how the world works a viewer now knows, with its number ("hailstones the size of
  grapefruit are three times as common as in 2000"). Empty if it is only a tale about some people.
- stiff: every line (by number) a person would NOT say out loud that way to a friend: report-speak or a press
  release ("..., scientists found in 2025" bolted on as a citation, "a study revealed"), a connector word opening the line as
  filler ("So ...", "But ...", "So how?"), clauses stacked into a list, a phrase nobody says, a word the ear trips
  on. Read each line aloud in your head. A line that sounds written rather than spoken goes here. Saying WHO found
  it and WHEN is required, not stiff: this channel explains real findings and a viewer is never left asking "who says?"
  ("Last year, doctors in Texas opened up..."). Judge only whether it is said the way a person tells news to a friend.
- score: 0-100 as a story that makes a stranger watch to the end. pass: true only if score >= {bar}, there is a twist,
  the payoff matches the title, nothing is in cut, physical, unshowable or stiff, all five of context are said and
  something is learned.
Return ONLY JSON: {{"retell": "...", "twist": "...", "payoff": "...", "chain": "...", "cut": [n, ...],
"physical": [n, ...], "pictures": ["line 1's picture", "..."], "unshowable": [n, ...], "stiff": [n, ...],
"context": {{"who": "...", "what": "...", "when": "...", "where": "...", "why": "..."}}, "learned": "...", "score": n,
"pass": true|false, "problems": ["..."]}}"""


GROUNDED_SINCE = "2026-12-05"      # a story picked on or after this date is an explainer with its five Ws (pick.py too)
W5 = ("who", "what", "when", "where", "why")
OPENING = ("who", "what", "when", "where")       # said in the first two lines: a viewer is never left asking


# the one way a FINDING is physical (operator 2026-12-04: the channel explains with data, "remain grounded in what the
# original goal was"): the 2D channel's own answer, the earlier size drawn ON the subject, at 200pt, never a chart
GROUNDED_NOTE = """
  This short EXPLAINS a measured finding. A line whose number is shown as the story's OWN thing at two sizes in one
  real place (then beside now: the same storm cloud, the same pile of the real stuff, one twice the other) IS physical;
  a chart, a sign, a readout, a screen or a number on a card is not. A line that explains HOW something works IS
  physical when the mechanism is made visible in the real place itself: smoke or dye showing air or water moving, a
  cutaway through the ground, the thing shaking, swelling or splitting. Arrows, labels, diagrams and timers are not."""


def grounded(script):
    return str((script.get("pick") or {}).get("date", "")) >= GROUNDED_SINCE


def context_problems(script):
    """the code floor of a grounded story: the five Ws named in the lines and the measured finding with its source"""
    if not grounded(script):
        return []
    lines = [str(l).lower() for l in script.get("lines") or []]
    ctx = script.get("context") if isinstance(script.get("context"), dict) else {}
    out = []
    for k in W5:
        said = str(ctx.get(k, "")).strip().lower()
        within = lines[:2] if k in OPENING else lines
        if not said:
            out.append(f"context: no {k!r}: give the words of the lines that say {k}")
        elif not any(said in l for l in within):
            out.append(f"context: {k} {said!r} is not said in {'the first two lines' if k in OPENING else 'the lines'}")
    d = script.get("data") if isinstance(script.get("data"), dict) else {}
    urls = {x.get("url") for x in script.get("sources") or [] if isinstance(x, dict)}
    if not str(d.get("finding", "")).strip():
        out.append("data: no `finding`: the measured fact about the world the video teaches, with its number")
    if d.get("source") not in urls:
        out.append("data: `source` must be the url of one of the script's sources")
    return out


# the words a line may not lean on to sound connected (a link is the logic between lines, not a word to start with)
CONNECTORS = ("so", "but", "and", "then", "because", "which means", "that's why", "that is why", "and then", "now")
THROAT = re.compile(r"^\s*(so how|so what|so why|here'?s (why|how|the thing)|turns out|it turns out|the answer)\b", re.I)
VOICE_SINCE = "2026-12-06"       # a story picked on or after this date is held to it; older ones are not re-judged


def opens_on_connector(line):
    w = re.sub(r"^[^a-z']+", "", str(line).lower())
    return next((c for c in CONNECTORS if re.match(rf"{re.escape(c)}\b", w)), None)


def voice_problems(script):
    """the code floor of how a script SOUNDS: the links are obeyed with the logic, not with the words"""
    if str((script.get("pick") or {}).get("date", "")) < VOICE_SINCE:
        return []
    lines = script.get("lines") or []
    out = [f"spoken: line {i + 1} clears its throat ({THROAT.match(str(l)).group(0).strip()!r}): start on the thing itself"
           for i, l in enumerate(lines) if THROAT.match(str(l))]
    opened = [(i + 1, c) for i, l in enumerate(lines) if (c := opens_on_connector(l))]
    if len(opened) > 1:
        out.append("spoken: " + ", ".join(f"line {n} opens on {c!r}" for n, c in opened) + ": a link is the logic between "
                   "two lines, not a word to start them with. At most one line may open on a connector; say the next "
                   "thing and let the picture and the cause carry it")
    return out


# operator, 2026-12-12, after jellyfish, pozzuoli and kipnuk, all built the same way (a headline, the headline again
# with a date, two facts, "Would you ...?"): "the scripts are still pretty weak". The repo's story-first playbook
# (data_learning/STORY_FIRST_SCRIPT_PLAYBOOK.md, sections 4-5 and 13) asks for what those three lacked: an IDEA BRIEF
# written before any line (what the viewer believes, what is really true, the ONE question the opening leaves open, the
# line that answers it, five different hooks with the best true one picked), and every line telling the viewer
# something they did not know a line ago. A story picked from STORY_SINCE is held to it; older ones are not re-judged.
STORY_SINCE = "2026-12-12"
BRIEF = ("belief", "surprise", "question", "payoff")
HOOKS_MIN = 5
_STOP = set("a an the of in on at to for from by with and or but so is are was were be been it its it's this that these "
            "those their there they them he she his her we you your our i as into than then now just still some all one "
            "two three four five six seven eight nine ten has have had do did does not no can could would will".split())


def storied(script):
    return str((script.get("pick") or {}).get("date", "")) >= STORY_SINCE


def _content(line):
    return {w for w in re.findall(r"[a-z']+", str(line).lower()) if w not in _STOP and len(w) > 2}


def story_problems(script):
    """the code floor of a STORY: the idea brief came first, the opening leaves one question open that a late line
    answers, and no line only says the one before it again"""
    if not storied(script):
        return []
    lines = script.get("lines") or []
    n = len(lines)
    b = script.get("brief") if isinstance(script.get("brief"), dict) else {}
    out = [f"brief: no {k!r}: write the idea brief before any line (belief: what a viewer assumes; surprise: what is "
           f"really true; question: the ONE thing the opening makes them wait to find out; payoff: the line that answers it)"
           for k in BRIEF if not str(b.get(k, "")).strip()]
    if looped(script) and lines:
        last = str(lines[-1]).strip()
        if last.endswith("?"):
            out.append("the video LOOPS: the last line may not end on a question to the viewer; leave it open so it runs "
                       "straight into line 1 (\"...and that is why\" + line 1, or whatever joins them into one sentence)")
    hooks = [str(h).strip() for h in b.get("hooks") or [] if str(h).strip()]
    if len({h.lower() for h in hooks}) < HOOKS_MIN:
        out.append(f"brief: {len(set(h.lower() for h in hooks))} hook concepts: write {HOOKS_MIN} DIFFERENT ones (a threat, a "
                   f"paradox, a before/after, a person's loss, a misconception) and keep the best TRUE one as line 1")
    pl = b.get("payoff_line")
    if not isinstance(pl, int) or not (n - 1 <= pl <= n):
        out.append(f"brief: payoff_line {pl!r}: the question the opening opens is answered in line {n - 1} or {n}, never "
                   f"sooner; a story that answers itself in line 1 or 2 has nothing left to watch for")
    learns = script.get("learns") if isinstance(script.get("learns"), list) else []
    if len(learns) != n or not all(str(x).strip() for x in learns):
        out.append(f"learns: one entry per line ({n}): what a viewer knows after that line that they did not know before it")
    elif len({str(x).strip().lower() for x in learns}) < n:
        out.append("learns: two lines teach the same thing: one of them is a repeat, cut it or make it move the story")
    if n >= 2:
        a, c = _content(lines[0]), _content(lines[1])
        if a and len(a & c) * 2 >= len(a):
            out.append(f"line 2 repeats the hook ({', '.join(sorted(a & c))}): line 1 already said it. Line 2 is the first "
                       f"thing the viewer does not know yet, not the headline again with a date on it")
    return out


ENDING_QUESTION = """The last line
  ENDS on a short question to the viewer: that is this channel's required comment prompt (the operator's rule), not
  a dodge. Judge the payoff on the words BEFORE that question, and never count the question itself against it."""
ENDING_LOOP = """The video
  LOOPS: the last line is left open on purpose and runs straight into line 1 when the video replays (for example it
  ends "...and that is why" and line 1 follows). That is the channel's ending (the operator's rule), not a dodge:
  judge the payoff on what the story has shown by then, and never count the open last sentence against it."""
LOOP_NOTE = """
- loops: read the LAST line and then line 1 straight after it, aloud, as one breath. true if they join into one
  natural sentence, so a viewer hears the video restart without a seam; false if the last line stops dead, asks a
  question, or line 1 does not follow from it."""

STORY_NOTE = """
- loop: the ONE question line 1 leaves a stranger waiting to have answered (not "what happens next" in general: the
  specific thing). Empty if line 1 leaves nothing open.
- answered_at: the number of the line that answers that question (0 if no line does).
- repeats: every line (by number) that only says again, in new words, what an earlier line said (a headline followed by
  the same headline with a date added is a repeat).
- generic_question: true if the closing question could end ANY video of this kind ("Would you go back?", "Would you
  swim in it?", "What do you think?"), false if only THIS story could ask it, because it makes the viewer take a side
  in this story's own dilemma."""


def held(story):
    return story not in GRANDFATHERED


def key(script):
    """the hash a verdict is valid for: the title, the lines and the links, nothing else"""
    s = json.dumps([script.get("title", ""), script.get("lines", []), script.get("links", [])], ensure_ascii=False)
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def link_problems(script):
    lines = script.get("lines") or []
    links = script.get("links")
    if not isinstance(links, list) or len(links) != max(0, len(lines) - 1):
        return [f"links: give one link per line after the hook ({max(0, len(lines) - 1)}), each \"so\" or \"but\""]
    return [f"links[{i}] (line {i + 2}): {l!r} is a list, not a story: the line must happen BECAUSE of the one before "
            f"(\"so\") or turn AGAINST it (\"but\")" for i, l in enumerate(links) if str(l).strip().lower() not in LINKS]


# ---------------------------------------------------------------- SHOWABLE LINES (2026-11-25)
COUNTABLE = 10     # the most things a phone frame has shown as a count on this channel: the checkout short's row of ten lanes
_ONES = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                 "seventeen eighteen nineteen".split(), range(20)))
_TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
_MULT = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9, "trillion": 10 ** 12}
_TOKEN = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?|[A-Za-z]+(?:'[a-z]+)?")   # a comma after a number is punctuation ("In May 2024, ...")
# a size is seen as a size (a wall three stories tall beside a house), never counted: a number in front of one of these
MEASURE = re.compile(r"\s*-?\s*(feet|foot|ft|inch(es)?|yards?|met(er|re)s?|kilomet(er|re)s?|miles?|stor(y|ies|eys?)|floors?|"
                     r"degrees?|tons?|tonnes?|pounds?|kilos?|kilograms?|gallons?|lit(er|re)s?|acres?)\b", re.I)
TIMES = re.compile(r"\s+(?:\w+\s+)?times\b", re.I)
RATE = re.compile(r"%|\bper\s?cent\b|\b(?:a|an|per|every|each)\s+(?:second|minute|hour|day|week|month|year)\b", re.I)
CROWD = re.compile(r"\b(dozens|scores|hundreds|thousands|millions|billions|trillions|countless|numerous|innumerable)\b", re.I)


def numbers(text):
    """every number in a line, said in digits or in words: [(value, the words, start, end)]. "a hundred" is 100,
    "half a million" 500000, "twenty-five" 25; a year in digits (1950, 2024) is a date, not a count, and is left out"""
    toks = [(m.group(0), m.start(), m.end()) for m in _TOKEN.finditer(text)]
    out, i = [], 0
    while i < len(toks):
        w = toks[i][0].lower(); j = i; val = None
        if w[0].isdigit():
            raw = w.replace(",", ""); val = float(raw) if "." in raw else int(raw); j = i + 1
            if "," not in w and "." not in w and 1000 <= val <= 2100:      # a year
                i += 1; continue
            if j < len(toks) and toks[j][0].lower() in _MULT and text[toks[j - 1][2]:toks[j][1]].strip() == "":
                val *= _MULT[toks[j][0].lower()]; j += 1
        else:
            lead = 1
            if w == "half" and i + 2 < len(toks) and toks[i + 1][0].lower() == "a" and toks[i + 2][0].lower() in _MULT:
                val = _MULT[toks[i + 2][0].lower()] // 2; j = i + 3
            elif w in ("a", "an") and i + 1 < len(toks) and toks[i + 1][0].lower() in _MULT:
                cur, total, j = 1, 0, i + 1
            elif w in _ONES or w in _TENS:
                cur, total = 0, 0
            else:
                i += 1; continue
            if val is None:
                seen = j > i
                while j < len(toks):
                    t = toks[j][0].lower()
                    if text[toks[j - 1][2]:toks[j][1]].strip(" -") != "" and j > i: break
                    if t in _ONES: cur += _ONES[t]
                    elif t in _TENS: cur += _TENS[t]
                    elif t == "hundred": cur = max(cur, 1) * 100
                    elif t in _MULT: total += max(cur, 1) * _MULT[t]; cur = 0
                    elif t == "and" and seen and j + 1 < len(toks) and (toks[j + 1][0].lower() in _ONES or toks[j + 1][0].lower() in _TENS): pass
                    else: break
                    seen = True; j += 1
                val = total + cur
        out.append((val, text[toks[i][1]:toks[j - 1][2]], toks[i][1], toks[j - 1][2]))
        i = j
    return out


def line_showable_problems(line):
    """what in ONE spoken line no single phone frame can show, as short sentences ([] when a frame can show it all)"""
    out = []
    for val, said, a, b in numbers(line):
        rest = line[b:]
        if TIMES.match(rest):
            if val > 2:
                out.append(f"'{said}{TIMES.match(rest).group(0)}': a still shows one moment, never something that happened or "
                           f"multiplied {said} times; say the one thing a viewer SEES (\"keeps erupting\", \"taller than a house\")")
        elif val > COUNTABLE and not MEASURE.match(rest):
            out.append(f"'{said}{re.match(r'(?: [A-Za-z-]+){0,2}', rest).group(0)}': {said} is more than a viewer can count "
                       f"in a phone frame (the limit is {COUNTABLE}); say it as one thing seen, or as a size beside something familiar")
    m = RATE.search(line)
    if m and (m.group(0) in "%" or "cent" in m.group(0).lower() or numbers(line)):
        out.append(f"'{m.group(0)}': a rate or a percentage is a number over time or of a total nobody sees; one frame cannot show it")
    for m in CROWD.finditer(line):
        out.append(f"'{m.group(0)}': a crowd by magnitude cannot be counted or recognised in a frame; say what one frame shows")
    return out


def showable_problems(script):
    """the SHOWABLE floor over every spoken line: ["line N: SHOWABLE: ..."]"""
    return [f"line {i}: SHOWABLE: {p}" for i, l in enumerate(script.get("lines") or [], 1) for p in line_showable_problems(str(l))]


def verdict(story):
    try:
        return json.loads((STORIES / story / NAME).read_text())
    except (OSError, ValueError):
        return None


def problems(story, script):
    if not held(story):
        return []
    out = link_problems(script) + showable_problems(script) + context_problems(script) + voice_problems(script) \
        + story_problems(script)
    v = verdict(story)
    if not v:
        out.append(f"no story verdict: run python tools/data3d/store/story_gate.py judge {story}")
    elif v.get("key") != key(script):
        out.append(f"the story verdict is for an older script: run python tools/data3d/store/story_gate.py judge {story}")
    elif not v.get("pass"):
        out.append(f"the story judge failed it ({v.get('score')}): {'; '.join(v.get('problems') or [])[:400]} "
                   f"cut: {v.get('cut')} not physical: {v.get('physical')} unshowable: {v.get('unshowable')} stiff: {v.get('stiff')} "
                   f"payoff: {str(v.get('payoff'))[:200]}")
    return out


def parse(text, lines=None, ground=False, story=False, loop=False):
    """a cold reader's answer, with the pass decided by code. `lines` is how many spoken lines it was asked about: when
    given, it must have named a picture for every one (a verdict written before 2026-11-25 has none; it stands for the
    script it is keyed to, and the next change to a word asks the question)"""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(0))
    except ValueError:
        return None
    v["pass"] = bool(v.get("pass")) and int(v.get("score") or 0) >= PASS and bool(str(v.get("twist") or "").strip()) \
        and not v.get("cut") and not v.get("physical") and not v.get("unshowable") and not v.get("stiff")
    if lines is not None:
        pics = v.get("pictures") if isinstance(v.get("pictures"), list) else []
        named = [bool(str(p or "").strip()) for p in pics[:lines]] + [False] * max(0, lines - len(pics))
        if not all(named):
            v["pass"] = False
            v["problems"] = list(v.get("problems") or []) + [f"no picture named for line {i + 1}: a line with no one frame "
                                                              f"that shows it fails" for i, ok in enumerate(named) if not ok]
    if ground:
        ctx = v.get("context") if isinstance(v.get("context"), dict) else {}
        miss = [k for k in W5 if not str(ctx.get(k, "")).strip()]
        if miss or not str(v.get("learned") or "").strip():
            v["pass"] = False
            v["problems"] = list(v.get("problems") or []) + ([f"a cold reader cannot say {', '.join(miss)} from the lines"] if miss else []) \
                + ([] if str(v.get("learned") or "").strip() else ["nothing true about the world is learned: a tale about some people, not an explainer"])
    if story and lines:
        why = []
        if not str(v.get("loop") or "").strip():
            why.append("line 1 leaves no question open: there is nothing to wait for")
        else:
            try:
                at = int(v.get("answered_at") or 0)
            except (TypeError, ValueError):
                at = 0
            if not (lines - 1 <= at <= lines):
                why.append(f"the opening's question ({str(v.get('loop'))[:120]}) is answered in line {at}, not in the last two: "
                           "the story gives its payoff away early or never pays it off")
        if v.get("repeats"):
            why.append(f"lines {v.get('repeats')} only say an earlier line again")
        if v.get("generic_question") is True and not loop:
            why.append("the closing question could end any video: ask the one only this story can ask")
        if loop and v.get("loops") is not True:
            why.append("the last line does not run into the first: read aloud, last line then line 1 must be one sentence (the video loops)")
        if why:
            v["pass"] = False
            v["problems"] = list(v.get("problems") or []) + why
    return v


def prompt_for(script):
    """what a cold reader is asked about this script"""
    lines = "\n".join(f"{i + 1}. {l}" for i, l in enumerate(script["lines"]))
    lp = looped(script)
    prompt = PROMPT.format(title=script.get("title", ""), lines=lines, bar=PASS, ending_note=ENDING_LOOP if lp else ENDING_QUESTION,
                           grounded_note=(GROUNDED_NOTE if grounded(script) else "") + (STORY_NOTE if storied(script) else "")
                           + (LOOP_NOTE if lp else ""))
    if lp: prompt = prompt.replace('"score": n,', '"loops": true|false, "score": n,', 1)
    if storied(script):
        prompt = prompt.replace('"learned": "...", "score": n,', '"learned": "...", "loop": "...", "answered_at": n, '
                                '"repeats": [n, ...], "generic_question": true|false, "score": n,')
    return prompt


RUNS = 3


def judge(story, runs=RUNS):
    """a panel of cold readers; the story passes only if a majority pass it, and the verdict kept is the median one"""
    script = json.loads((STORIES / story / "script.json").read_text())
    prompt = prompt_for(script)
    cmd = ["claude", "-p", prompt, "--model", os.environ.get("STORY_GATE_MODEL", "opus"), "--output-format", "text"]
    procs = [subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(runs)]
    vs = [v for v in (parse(p.communicate(timeout=600)[0], lines=len(script["lines"]), ground=grounded(script),
                            story=storied(script), loop=looped(script)) for p in procs) if v]
    return settle(story, script, vs)


def settle(story, script, vs):
    """the panel's answers become the verdict: majority to pass, the median reader's words kept"""
    if not vs:
        raise SystemExit("STORY GATE: no judge answered: nothing written, the gate stays shut")
    vs.sort(key=lambda v: int(v.get("score") or 0))
    v = dict(vs[len(vs) // 2])
    v["pass"] = sum(1 for x in vs if x["pass"]) * 2 > len(vs)
    v["scores"] = [int(x.get("score") or 0) for x in vs]
    # every reader's lists, not just the median's: a writer has to tell a line ALL readers flag from one reader's flag
    v["panel"] = [{k: x.get(k) for k in ("score", "pass", "cut", "physical", "unshowable", "stiff", "loop", "answered_at",
                                         "repeats", "generic_question", "loops")} for x in vs]
    v["key"] = key(script)
    (STORIES / story / NAME).write_text(json.dumps(v, indent=1, ensure_ascii=False) + "\n")
    return v


def record(story, files):
    """the same verdict from readers run OUTSIDE this process (a session whose `claude` CLI is not signed in hands
    prompt_for() to cold readers itself): each file is one reader's raw answer, parsed and settled by the same code.
    RUNS readers at least, or nothing is written."""
    script = json.loads((STORIES / story / "script.json").read_text())
    vs = [v for v in (parse(Path(f).read_text(), lines=len(script["lines"]), ground=grounded(script), story=storied(script), loop=looped(script))
                      for f in files) if v]
    if len(vs) < RUNS:
        raise SystemExit(f"STORY GATE: {len(vs)} readable answers, {RUNS} needed: nothing written")
    return settle(story, script, vs)


def main(argv):
    if len(argv) == 3 and argv[1] == "prompt":
        print(prompt_for(json.loads((STORIES / argv[2] / "script.json").read_text()))); return 0
    if (len(argv) == 3 and argv[1] == "judge") or (len(argv) > 3 and argv[1] == "record"):
        v = judge(argv[2]) if argv[1] == "judge" else record(argv[2], argv[3:])
        print(f"STORY GATE {argv[2]}: {'PASS' if v['pass'] else 'FAIL'} {v['scores']}\n  retell: {v.get('retell')}\n"
              f"  twist: {v.get('twist')}\n  payoff: {v.get('payoff')}\n  cut: {v.get('cut')}  physical: {v.get('physical')}  unshowable: {v.get('unshowable')}  stiff: {v.get('stiff')}\n  problems: {v.get('problems')}")
        for r in v.get("panel") or []:
            print(f"  reader {r['score']} {'pass' if r['pass'] else 'fail'}: cut {r['cut']} physical {r['physical']} unshowable {r['unshowable']} stiff {r['stiff']}")
        return 0 if v["pass"] else 1
    if len(argv) == 3 and argv[1] == "check":
        script = json.loads((STORIES / argv[2] / "script.json").read_text())
        ps = problems(argv[2], script)
        print("\n".join(ps) or "STORY GATE: ok"); return 1 if ps else 0
    print("usage: story_gate.py judge STORY | prompt STORY | record STORY ANSWER.json ANSWER.json ANSWER.json | check STORY"); return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
