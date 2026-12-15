"""The hit lands on the line, and the first two seconds are never dead.

The showrunner, over ten days of Baller Bro cuts (2026-12-15): "there are
no zooms or sound hits on the reaction" (47 notes), "the hook is a static
press-conference head with no motion" (60), "the hook spends 0-2.2s on
filler ('WE ARE,', 'YOU...')". The kit was there the whole time
(`third_capture/moves.py`); three things kept it off the sports cuts:

  * the author is told a move is OPTIONAL ("a clip with no such moment
    gets []") and the sports brief never asked for one, so most cuts
    carried none and nothing in code said a cut needs its hit;
  * the author names its seconds BEFORE the cut is chosen (`trim_front`,
    `whole_thought`, the setup splice and `hold_length` all move it
    afterwards). `moves.plan` drops a hit that falls before the cut and
    CLAMPS one that falls after it to a second before the end, so a hit
    either vanished or landed on nothing;
  * a second read off a transcript is a guess: nothing put it on the word.

This module is the floor, in code, with no model:

  `open_strong`  the cut starts on its first strong word: leading filler
                 ("Um,", "So,"), a false start ("We are, ... We're going")
                 and, on a talking cut, the silence before the first word
                 are trimmed off the front.
  `land`         every hit is snapped to the word it was meant for; one
                 outside the cut is dropped; a cut left with none gets a
                 punch-in on its payoff line, the last line of the cut the
                 cut-selection chose (`sports_samples.whole_thought`).

Neither changes the clip's speed, and neither adds a sound: the Vine boom
stays the author's ONE "whoa" (operator, 2026-10-11: "not on every zoom").
The fallback hit is the silent punch-in.
"""
from __future__ import annotations

import re

HITS = ("zoom", "whoa", "shake", "awkward")

#: said before anything is said: always trimmed from the front
HARD_FILLER = {"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "eh",
               "hmm", "mm", "mhm"}
#: a throat-clear only when it stands apart (a comma, a dash, a long
#: pause; slow speech alone is not one):
#: "So, ..." goes, "So what happened was" stays
SOFT_FILLER = {"so", "well", "yeah", "yep", "yes", "okay", "ok", "alright",
               "and", "but", "look", "listen", "man", "now", "i mean",
               "you know"}
#: a false start is made of these and nothing else: "We are,", "I, I",
#: "You...". A fragment with a real word in it ("Michael Jordan, ...") is
#: an opening, not a stumble
WEAK = {"i", "i'm", "we", "we're", "you", "you're", "he", "he's", "she",
        "she's", "they", "they're", "it", "it's", "this", "that", "that's",
        "the", "a", "an", "and", "but", "so", "if", "when", "what", "is",
        "are", "am", "was", "were", "to", "of", "in", "on", "for", "my",
        "our", "his", "her", "their", "just", "like", "there", "there's"}
APART_GAP_S = 0.25        # a trailed-off or repeated start, after this pause
FALSE_START_GAP_S = 0.5   # "We are," ... (this long) ... "We're going to"
FALSE_START_WORDS = 3
MAX_TRIM_S = 5.0          # never more than this off the front
LEAD_S = 0.15             # the cut opens this long before its first word
DEAD_AIR_S = 0.8          # a talking cut that waits this long opens late
KEEP_WORDS = 4            # never trim a cut down to fewer words than this

SNAP_S = 0.7              # a hit this near a word start is ON that word
EDGE_S = 0.3              # a hit this close to the cut's start is no hit
TAIL_S = 1.2              # ...and it needs this long before the cut ends
KEY_S = 1.6               # the punch-in lands on the last words of the line
KEY_MIN_WORDS = 3         # "Ha." after the line is the reaction, not the line


def _tok(w: dict) -> str:
    return re.sub(r"[^a-z0-9']", "", str(w.get("w", "")).lower())


def _trails(w: dict) -> str:
    """How the word ends: '.', ',', '…' (also for ... and a dash) or ''."""
    t = str(w.get("w", "")).strip()
    if t.endswith(("...", "…", "-", "—", "–")):
        return "…"
    return t[-1:] if t[-1:] in ".?!," else ""


def _gap(words: list[dict], i: int) -> float:
    """The pause after word i (0 when it is the last)."""
    if i + 1 >= len(words):
        return 0.0
    return float(words[i + 1]["s"]) - float(words[i]["e"])


def _filler_len(words: list[dict]) -> int:
    """How many leading words are a filler: 0, 1 or 2."""
    if not words:
        return 0
    one = _tok(words[0])
    if one in HARD_FILLER:
        return 1
    two = f"{one} {_tok(words[1])}" if len(words) > 1 else ""
    for n, tok in ((2, two), (1, one)):
        if tok in SOFT_FILLER:
            last = n - 1
            if _trails(words[last]) in (",", "…") \
                    or _gap(words, last) >= FALSE_START_GAP_S:
                return n
    return 0


def _false_start_len(words: list[dict]) -> int:
    """How many leading words are a false start the speaker then restarts:
    a fragment trailing off ("You..."), one said again ("We are, we are
    going"), or one left hanging before a new sentence ("We are," then a
    pause, then a capital). A fragment the next words CONTINUE ("We are,
    [pause] going to win") is not one: cutting it would open mid-thought."""
    for n in range(1, min(FALSE_START_WORDS, len(words) - 1) + 1):
        last = words[n - 1]
        if _trails(last) in (".", "?", "!") or _tok(last) not in WEAK:
            return 0       # a whole sentence, or a real word: an opening
        nxt = words[n]
        again = _tok(nxt) == _tok(words[0]) or (
            # "We are," -> "We're": the same start, said again
            _tok(nxt)[:2] == _tok(words[0])[:2] and len(_tok(words[0])) >= 2
            and "'" in _tok(nxt))
        new = str(nxt.get("w", "")).strip()[:1].isupper() \
            and _tok(nxt) not in ("i", "i'm", "i've", "i'll", "i'd")
        if _trails(last) == "…" and (again or new
                                     or _gap(words, n - 1) >= APART_GAP_S):
            return n
        if again and (_trails(last) == "," or _gap(words, n - 1)
                      >= APART_GAP_S):
            return n
        if _gap(words, n - 1) >= FALSE_START_GAP_S and new:
            return n
    return 0


def strong_start(words: list[dict], lo: float, hi: float,
                 floor: float = 0.0, talking: bool = False) -> float:
    """Where the cut should start so its first word is a strong one: `lo`,
    or later. Never more than MAX_TRIM_S later, never leaving the cut
    shorter than `floor` seconds or KEEP_WORDS words."""
    inside = [w for w in words or []
              if float(w["s"]) >= lo - 0.05 and float(w["e"]) <= hi + 0.05]
    if len(inside) <= KEEP_WORDS:
        return lo
    opens_on_speech = float(inside[0]["s"]) - lo < DEAD_AIR_S
    if not (opens_on_speech or talking):
        return lo             # the picture carries the opening: leave it
    i = 0
    while len(inside) - i > KEEP_WORDS:
        n = _filler_len(inside[i:]) or _false_start_len(inside[i:])
        if not n:
            break
        i += n
    first = inside[i]
    if i == 0 and opens_on_speech:
        return lo
    new = float(first["s"]) - LEAD_S
    if i:
        new = max(new, min(float(inside[i - 1]["e"]) + 0.02,
                           float(first["s"]) - 0.03))
    new = max(lo, new)
    if new - lo > MAX_TRIM_S or (floor and hi - new < floor):
        return lo
    return round(new, 2)


def open_strong(edit: dict, words: list[dict], dur: float,
                floor: float = 0.0, talking: bool = False) -> dict:
    """`edit["cut"]` moved onto its first strong word (see `strong_start`).
    Anything timed inside what was trimmed moves to the new opening."""
    cut = edit.get("cut") if isinstance(edit.get("cut"), dict) else {}
    try:
        lo = float(cut.get("start") or 0.0)
        hi = float(cut.get("end") or dur or 0.0)
    except (TypeError, ValueError):
        return edit
    if hi <= lo:
        return edit
    new = strong_start(words, lo, hi, floor=floor, talking=talking)
    if new <= lo + 0.05:
        return edit
    said = " ".join(str(w["w"]).strip() for w in words or []
                    if lo - 0.05 <= float(w["s"]) < new)
    print(f"[cut] opens on filler or dead air ({said[:60]!r}) — starts at "
          f"{new:.2f}s, not {lo:.2f}s", flush=True)
    edit["cut"] = {"start": new, "end": round(hi, 2)}
    edit["opening_trim"] = round(new - lo, 2)
    for key in ("broll", "show", "fill"):
        for r in edit.get(key) or []:
            try:
                if isinstance(r, dict) and lo <= float(r.get("at")) < new:
                    r["at"] = round(new + EDGE_S, 2)
            except (TypeError, ValueError):
                continue
    return edit


def on_the_word(at: float, words: list[dict]) -> float:
    """`at` moved to the start of the nearest word within SNAP_S, so a
    punch-in lands as the word is said, not somewhere in the sentence."""
    near = [float(w["s"]) for w in words or []
            if abs(float(w["s"]) - at) <= SNAP_S]
    return round(min(near, key=lambda s: abs(s - at)), 2) if near else \
        round(at, 2)


def payoff_at(words: list[dict], lo: float, hi: float,
              sentences) -> float | None:
    """The second the cut's payoff line lands: the last words of the last
    line the cut plays (the cut-selection ends a cut on "the line that
    lands ... and its reaction", so a one- or two-word tail after it is
    the reaction and the line before it is the payoff). None when the cut
    has no words to land on."""
    inside = [w for w in words or []
              if float(w["s"]) >= lo and float(w["e"]) <= hi + 0.05]
    if len(inside) < KEY_MIN_WORDS:
        return None
    sents = list(sentences(inside))
    if not sents:
        return None
    key = sents[-1]
    if len(sents) > 1 and len(key["text"].split()) < KEY_MIN_WORDS:
        key = sents[-2]
    ok = [w for w in inside
          if lo + EDGE_S <= float(w["s"]) <= hi - TAIL_S]
    line = [w for w in ok if key["s"] - 0.01 <= float(w["s"])
            <= key["e"] + 0.01]
    late = [w for w in line if float(w["s"]) >= key["e"] - KEY_S]
    if late:
        return round(float(late[0]["s"]), 2)
    # the line's last words are too near the end of the cut for a hit to
    # play out: the latest word that still leaves it room
    pick = line[-1:] or ok[-1:]
    return round(float(pick[0]["s"]), 2) if pick else None


def land(edit: dict, words: list[dict], dur: float, sentences) -> dict:
    """Every hit in `edit["moves"]` on its word and inside the cut; a cut
    with none gets a punch-in on its payoff line. Seconds are SOURCE time,
    as the author writes them (`moves.plan` rebases them onto the cut)."""
    cut = edit.get("cut") if isinstance(edit.get("cut"), dict) else {}
    try:
        lo = float(cut.get("start") or 0.0)
        hi = float(cut.get("end") or dur or 0.0)
    except (TypeError, ValueError):
        lo, hi = 0.0, float(dur or 0.0)
    if hi <= lo:
        lo, hi = 0.0, float(dur or 0.0)
    kept, lost = [], []
    for r in edit.get("moves") or []:
        if not isinstance(r, dict):
            continue
        name = str(r.get("move", "")).strip().lower()
        if name not in HITS:
            kept.append(r)                # a bed: its second is a turn
            continue
        try:
            at = on_the_word(float(r.get("at")), words)
        except (TypeError, ValueError):
            continue
        if lo + EDGE_S <= at <= hi - TAIL_S:
            kept.append(dict(r, move=name, at=at))
        else:
            lost.append(f"{name}@{at}")
    if lost:
        print(f"[moves] outside the cut {lo:.1f}-{hi:.1f}s, dropped: "
              f"{', '.join(lost)}", flush=True)
    if not any(str(r.get("move")) in HITS for r in kept):
        at = payoff_at(words, lo, hi, sentences)
        if at is not None:
            kept.append({"move": "zoom", "at": at, "placed": "payoff"})
            print(f"[moves] no hit on this cut — a punch-in on the payoff "
                  f"line at {at:.2f}s", flush=True)
        else:
            print("[moves] no hit and no line to land one on", flush=True)
    if kept:
        edit["moves"] = kept
    else:
        edit.pop("moves", None)
    return edit
