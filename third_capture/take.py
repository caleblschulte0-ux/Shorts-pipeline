"""THE TAKE: Baller Bro's own voiced commentary on a sports cut.

Why it exists. On 2026-10-01 YouTube said its recommendation system will
"reduce the reach of channels that mainly aggregate or re-upload other
creators' clips without significant changes", that "VO descriptions of
what's happening on screen, minor technical edits, or template-based bulk
changes" do not count as original, and that commentary, analysis and
storytelling do. From 2026-12-09 every new Baller Bro Short got about zero
Shorts-feed views: the channel was a clip with one line of text on it.

What it is. Two voiced lines, written by the brain for THIS clip:

  * a COLD OPEN, one sentence over the cut's first seconds, saying the
    stakes or the claim;
  * the moment, with its own sound;
  * a TAKE, one or two sentences after the payoff: an opinion with a
    reason, over the tail of the footage.

The source is ducked under the voice, the narrator's words are captioned in
the channel's colour so a muted viewer reads them as OURS, and the clip
stays the star.

What it is never. A template. No brain, a draft the validator refuses
twice, or no voice engine means the cut is made WITHOUT a take and the
ledger says why (`skipped`). Every name and number in a take has to be in
the post title or the transcript (`problems`).

Policy is the registry's (`trending.formats.sports_moment.take`, read by
`channel_registry.take`): the state, the voice per engine, the word caps,
the duck, the caption colour. `state: "sample"` makes a take on a dry run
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

#: How many drafts the brain gets. A second refusal is no take.
TRIES = 2
#: The cold open starts just after the first frame, never on it.
OPEN_AT = 0.15
#: The source comes back this long after the voice stops.
AFTER_S = 0.2
#: The take starts at least this long after the payoff's last word...
GAP_S = 0.4
#: ...and ends this long before the cut does.
END_PAD_S = 0.35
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
_VOICED: dict[str, Path] = {}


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
# --------------------------------------------------------------------------
SYSTEM = """You are Baller Bro, a sports Shorts channel. VOICE_LINE
You are adding YOUR OWN commentary to a clip: two short spoken lines that
are yours alone. The clip is the evidence; you are the fan with a take.

Return JSON only: {"open": "...", "close": "..."}

"open": ONE sentence, at most OPEN_WORDS words, spoken over the clip's
first seconds. It says the STAKES or the CLAIM: why this moment matters,
what was riding on it, what is about to be said. It makes a stranger need
the next ten seconds.

"close": ONE or TWO sentences, CLOSE_MIN to CLOSE_WORDS words, spoken
after the payoff. It is an OPINION or a piece of ANALYSIS, with its
REASON: who was right, what it means, why it lands. Take a side. End on a
question to the viewer only when one comes naturally.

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
    r"what a (?:moment|play|game)\s*[.!]?$|you won'?t believe)\b", re.I)
#: A charge against a person. Sayable only when the post or the clip says it.
_CHARGES = ("cheat", "fraud", "liar", "lied", "lying", "rigged", "steroid",
            "juiced", "doping", "racist", "abus", "assault", "criminal",
            "illegal", "bribe", "drunk", "arrest", "gambl", "fixed the",
            "threw the game", "on purpose", "dirty", "corrupt", "stole",
            "addict", "domestic")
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


def _wordlist(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", str(text or "").lower())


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
    known = set(_wordlist(source)) | {w.rstrip("s") for w in _wordlist(source)}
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
            out.append(f"{name}: {len(words)} words, the cap is {caps[name]}")
        if name == "close" and len(words) < floor:
            out.append(f"close: {len(words)} words is not a take with a "
                       f"reason (at least {floor})")
        if name == "open" and len(re.findall(r"[.!?]+(?=\s+\S)", line)) > 0:
            out.append("open: one sentence only")
        if name == "close" and len(re.findall(r"[.!?]+(?=\s+\S)", line)) > 1:
            out.append("close: two sentences at most")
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


def write(c: dict, transcript: str, brain, *, payoff: str = "",
          cfg: dict | None = None) -> tuple[dict | None, str]:
    """(take, "") or (None, why). `brain(user, system)` is the sports
    author's own brain call; it gets TRIES drafts, the second with the
    first's refusals. Remembered per post and cut, so a repair that keeps
    its cut keeps its take."""
    cfg = config() if cfg is None else cfg
    title = str(c.get("post_title") or "")
    key = hashlib.sha256(json.dumps(
        [c.get("permalink") or c.get("url") or title, transcript, payoff],
        default=str).encode()).hexdigest()
    if key in _WRITTEN:
        return _WRITTEN[key]
    try:
        from shared import channel_registry
        voice = str((channel_registry.channel(CHANNEL).get("comments")
                     or {}).get("voice") or "")
    except Exception:  # noqa: BLE001
        voice = ""
    system = (SYSTEM.replace("VOICE_LINE", voice)
              .replace("OPEN_WORDS", str(cfg.get("open_words")))
              .replace("CLOSE_MIN", str(cfg.get("close_min_words")))
              .replace("CLOSE_WORDS", str(cfg.get("close_words"))))
    user = (f"POST TITLE: {title}\nSUBREDDIT: r/{c.get('sub') or ''}\n"
            f"WHO: {c.get('who') or ''}\n"
            + (f"THE PAYOFF (never talk over it, never repeat it): {payoff}\n"
               if payoff else "")
            + f"\nTRANSCRIPT OF THE CUT:\n{transcript}\n")
    why, got = "the brain did not answer", (None, "")
    for attempt in range(TRIES):
        try:
            draft = brain(user, system)
        except Exception as e:  # noqa: BLE001
            draft, why = None, f"the brain failed ({type(e).__name__})"
        if not isinstance(draft, dict):
            break                              # no brain: no second ask
        bad = problems(draft, title=title, transcript=transcript,
                       who=str(c.get("who") or ""),
                       sub=str(c.get("sub") or ""), cfg=cfg)
        if not bad:
            got = ({"open": _tidy(draft["open"]),
                    "close": _tidy(draft["close"])}, "")
            break
        why = "refused: " + "; ".join(bad)[:400]
        print(f"[take] draft {attempt + 1} {why}", flush=True)
        user += ("\n\nYOUR LAST DRAFT WAS THROWN AWAY: " + "; ".join(bad)
                 + f"\nIt was: {json.dumps(draft)[:400]}\nWrite it again.")
    if got[0] is None:
        got = (None, why)
    _WRITTEN[key] = got
    return got


# --------------------------------------------------------------------------
# The voice: the explainer's engines, in the explainer's order, Baller
# Bro's own voice on each. An engine the registry does not name is not used.
# --------------------------------------------------------------------------
NOTE = """# AUDIO PROFILE: Baller Bro
A sports fan in his twenties, quick and loud in the group chat. Bright, energetic voice.

## THE SCENE
He just saw this clip and is telling his boys what he thinks about it. Hyped, sure of himself.

### DIRECTOR'S NOTES
Talk, don't announce. Fast natural American rhythm, a punch on the word that matters.
Not a broadcaster, not a radio voice, not a movie trailer. Read only the transcript below.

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


def _gemini(text: str, out: Path, voice: str) -> bool:
    from shared import gemini_voice as gv
    if not gv.available():
        return False
    ok, _ = gv.voice_line(text, out, name=voice, note=NOTE)
    return ok


def _elevenlabs(text: str, out: Path, voice: str) -> bool:
    from data_learning import studio_render as sr
    with _env(ELEVENLABS_VOICE_ID=voice):
        return bool(sr._elevenlabs_wav(text, out))


def _speechify(text: str, out: Path, voice: str) -> bool:
    from data_learning import studio_render as sr
    with _env(SPEECHIFY_VOICE=voice):
        return bool(sr._speechify_wav(text, out))


#: The explainer's order (`studio_render.synth_narration`), less the two
#: engines that are not Baller Bro's voice: the Chatterbox clone IS the
#: explainer's narrator, and Kokoro measured worse retention. A registry
#: voice has to name one of these (tests hold that it resolves).
ENGINES = {"gemini": _gemini, "elevenlabs": _elevenlabs,
           "speechify": _speechify}


def _secs(wav: Path) -> float:
    try:
        with wave.open(str(wav), "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:  # noqa: BLE001
        try:
            return float(subprocess.run(
                ["ffprobe", "-v", "quiet", "-show_entries",
                 "format=duration", "-of", "csv=p=0", str(wav)],
                capture_output=True, text=True, timeout=30).stdout.strip())
        except Exception:  # noqa: BLE001
            return 0.0


def speak(take: dict, work: Path, cfg: dict | None = None,
          engines: dict | None = None) -> tuple[dict | None, str]:
    """Voice both lines with ONE engine (the voice never changes inside a
    video): ({"engine", "voice", "open": {"text","wav","secs"}, "close":
    {...}}, "") or (None, why). Every line goes through `spoken.say`
    first. No engine reachable is no take, never a stand-in."""
    from shared import spoken
    cfg = config() if cfg is None else cfg
    engines = ENGINES if engines is None else engines
    voices = cfg.get("voice") or {}
    work.mkdir(parents=True, exist_ok=True)
    why = []
    for eng, fn in engines.items():
        voice = voices.get(eng)
        if not voice:
            continue
        got = {"engine": eng, "voice": voice}
        for name in ("open", "close"):
            text = str(take.get(name) or "").strip()
            said = spoken.say(text)
            key = hashlib.sha256(f"{eng}\0{voice}\0{said}".encode()
                                 ).hexdigest()[:16]
            wav = _VOICED.get(key)
            if not (wav and wav.exists()):
                wav = work / f"take_{name}_{eng}_{key}.wav"
                try:
                    ok = fn(said, wav, voice)
                except Exception as e:  # noqa: BLE001
                    ok = False
                    why.append(f"{eng}: {type(e).__name__}")
                if not ok or not wav.exists():
                    why.append(f"{eng}: no audio for the {name}")
                    got = None
                    break
            secs = _secs(wav)
            rate = len(_wordlist(said)) / max(secs, 0.01)
            if not RATE_MIN <= rate <= RATE_MAX:
                why.append(f"{eng}: the {name} came out at {rate:.1f} "
                           "words a second")
                got = None
                break
            _VOICED[key] = wav
            got[name] = {"text": text, "wav": str(wav),
                         "secs": round(secs, 2)}
        if got:
            print(f"[take] voiced by {eng} ({voice}): open "
                  f"{got['open']['secs']}s, close {got['close']['secs']}s",
                  flush=True)
            return got, ""
    return None, ("no voice engine: " + "; ".join(why)[:300]) if why else \
        "no voice engine is set up for this run"


# --------------------------------------------------------------------------
# Room: the take goes AFTER the payoff, over footage that is still moving.
# --------------------------------------------------------------------------
def make_room(edit: dict, words: list[dict], dur: float,
              voiced: dict) -> dict:
    """Carry the cut's end far enough past the payoff's last word for the
    closing line, and write the spec the editor reads into
    `edit["take"]`. With no footage left after the payoff the closing line
    is dropped (never laid over the payoff, never over a held frame) and
    the spec says so. Clock: the source's."""
    cut = edit.get("cut") or {"start": 0.0, "end": dur}
    lo = float(cut.get("start") or 0.0)
    hi = float(cut.get("end") or dur)
    spec = {"engine": voiced["engine"], "voice": voiced["voice"],
            "open": dict(voiced["open"])}
    last = max((float(w["e"]) for w in words or []
                if lo <= float(w["s"]) and float(w["e"]) <= hi + 0.05),
               default=lo)
    need = GAP_S + float(voiced["close"]["secs"]) + END_PAD_S
    cap = min(dur, float(edit.get("card_at") or dur), lo + MAX_CUT_S)
    end = max(hi, last + need)
    if end <= cap + 0.01:
        spec["close"] = dict(voiced["close"])
        spec["close_after"] = round(last, 2)
        if end > hi + 0.01:
            print(f"[take] the cut runs {end - hi:.1f}s longer so the take "
                  "lands after the payoff", flush=True)
            edit["cut"] = {"start": round(lo, 2), "end": round(end, 2)}
    else:
        spec["close_skipped"] = (
            f"no footage after the payoff ({cap - last:.1f}s left, the take "
            f"needs {need:.1f}s)")
        print(f"[take] closing line dropped: {spec['close_skipped']}",
              flush=True)
    edit["take"] = spec
    return edit


# --------------------------------------------------------------------------
# The editor's side (third_capture/clip_edit.edit): windows, words, mix.
# --------------------------------------------------------------------------
def plan(spec: dict | None, dur: float, t0: float = 0.0,
         cfg: dict | None = None) -> dict | None:
    """The take on the CUT's clock, or None. `lines` each carry `at` (the
    voice starts), `secs`, and the `duck` window the source is held under.
    A closing line that would start before the payoff's last word has
    finished is dropped here too: the guards that trim a dead tail run
    after `make_room`."""
    if not isinstance(spec, dict):
        return None
    cfg = config() if cfg is None else cfg
    lines, dropped = [], spec.get("close_skipped") or ""
    o, c = spec.get("open"), spec.get("close")
    if isinstance(o, dict) and o.get("wav") and Path(o["wav"]).exists():
        secs = float(o["secs"])
        if OPEN_AT + secs + AFTER_S < dur - 1.0:
            lines.append({"name": "open", "text": o["text"], "wav": o["wav"],
                          "at": OPEN_AT, "secs": secs,
                          "duck": (0.0, round(OPEN_AT + secs + AFTER_S, 2))})
    if isinstance(c, dict) and c.get("wav") and Path(c["wav"]).exists():
        secs = float(c["secs"])
        at = dur - END_PAD_S - secs
        after = float(spec.get("close_after") or 0.0) - float(t0 or 0.0)
        busy = lines[-1]["duck"][1] if lines else 0.0
        if at >= after + GAP_S - 0.15 and at >= busy + 1.0:
            lines.append({"name": "close", "text": c["text"], "wav": c["wav"],
                          "at": round(at, 2), "secs": secs,
                          "duck": (round(max(0.0, at - AFTER_S), 2),
                                   round(dur, 2))})
        else:
            dropped = (f"the cut ends {dur - after:.1f}s after the payoff; "
                       f"the take needs {secs + GAP_S + END_PAD_S:.1f}s")
            print(f"[take] closing line dropped: {dropped}", flush=True)
    if not lines:
        return None
    return {"lines": lines, "engine": spec.get("engine"),
            "voice": spec.get("voice"), "close_skipped": dropped,
            "duck_db": float(cfg.get("duck_db") or -14),
            "colour": str(cfg.get("caption_colour") or "#FF7A1A")}


def clear_of(words: list[dict], p: dict | None) -> list[dict]:
    """The clip's own spoken words outside the take: while our voice is up
    the source is ducked, and its captions under ours are two sets of
    words on one frame."""
    if not p:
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


def summary(p: dict | None, spec: dict | None = None) -> dict | None:
    """What went into the video, for the ledger, the report row and the
    sidecar: each line's words and seconds, the engine and the voice."""
    if not p:
        return None
    return {"engine": p.get("engine"), "voice": p.get("voice"),
            "duck_db": p.get("duck_db"),
            "lines": [{"name": ln["name"], "text": ln["text"],
                       "at": ln["at"], "secs": ln["secs"],
                       "duck": list(ln["duck"])} for ln in p["lines"]],
            **({"close_skipped": p["close_skipped"]}
               if p.get("close_skipped") else {})}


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
