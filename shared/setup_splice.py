"""A clip that opens mid-story gets its SETUP spliced in front.

Operator, 2026-12-03, of a Shaq Short that opened on "okay, I'm going to
go Wilt": *"we have to read the caption to understand what it's talking
about ... I'm assuming there was some point in that Shaq video where he
mentioned, okay, so these are my 5 ... we can take that couple-second clip
of him saying that and then put that in front of our video. Just because
their video didn't continuously say that doesn't mean ours can't."* And
of the other end: *"some of our openings and closings can be a little
better"*, but *"if there's good clips, we should not [not] post them
because it's a little bit difficult to explain them"*.

So: the brain reads the WHOLE transcript with the cut marked and answers
two questions as a stranger scrolling past: does the first line say what
this is and why to care, and does the last line land? Where not, it may
name a short line from ELSEWHERE in the source (the setup before, the
payoff after) and that line is cut in front of / behind the clip. It
never invents a line, never holds a clip, and with no brain the clip is
cut as it was. `splice` writes the new source and returns its words and
the edit with every second moved onto the new clock.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

PIECE_MAX_S = 7.0       # a setup or a closer is a line or two, not a scene
PAD_S = 0.15
TOTAL_MAX_S = 59.0      # a Short with its setup and closer stays under a minute

SYSTEM = """You make sports clips for strangers scrolling Shorts. You get
the post's title, the numbered sentences [i] [start-end] of the WHOLE
source video, and the window [first..last] our cut plays.

Answer as a stranger who has never seen the source:
1. OPENING: do the first seconds of the window say what this is and why
   to care (the question being answered, "these are my five", "the worst
   call I ever saw")? Or does it start in the middle ("okay, I'm going
   Wilt") so the viewer has to read the caption to follow?
2. ENDING: does the last line land (the answer, the punchline, the
   reaction), or does it trail off?

Only when one fails AND the source has a sentence OUTSIDE the window that
fixes it, name it:
- setup: sentences before or after the window that set it up (the
  question asked, the premise said out loud), played FIRST, at most 7
  seconds.
- closer: sentences after the window that land it, played LAST, at most
  7 seconds.
A setup FRAMES what follows; it never starts a list or a story whose
middle the window skips ("here's my list. One would be Bill Russell"
in front of the fifth name is worse than no setup: end the setup before
the first item, or answer null). Never a sentence inside the window.
Never one that changes what the clip
says or puts words in a different context. A good clip that is a bit hard
to explain is still a good clip: answer null and it plays as it is.
Return ONLY JSON: {"setup": [first, last] or null, "closer": [first,
last] or null, "why": "<one line>"}"""


def _sents_within(sents, a: int, b: int) -> tuple[float, float] | None:
    if not (0 <= a <= b < len(sents)):
        return None
    s, e = sents[a]["s"], sents[b]["e"]
    if e - s > PIECE_MAX_S + 0.5:
        return None
    return s, e


def plan(title: str, words: list[dict], lo: float, hi: float,
         ask, sentences) -> dict:
    """{"setup": (s, e) | None, "closer": (s, e) | None, "why"} from the
    brain `ask(user, system)`; pieces inside the window, too long, or
    malformed are dropped."""
    sents = sentences(words)
    inside = [i for i, x in enumerate(sents)
              if x["e"] > lo + 0.2 and x["s"] < hi - 0.2]
    if len(sents) < 3 or not inside:
        return {}
    user = (f"TITLE: {title}\nTHE CUT PLAYS sentences [{inside[0]}.."
            f"{inside[-1]}] ({lo:.1f}-{hi:.1f}s)\n\n"
            + "\n".join(f"[{i}] [{x['s']:.1f}-{x['e']:.1f}] {x['text']}"
                        for i, x in enumerate(sents)))
    try:
        got = ask(user, SYSTEM) or {}
    except Exception:  # noqa: BLE001
        return {}
    out = {"why": str(got.get("why") or "")[:200]}
    for key in ("setup", "closer"):
        v = got.get(key)
        try:
            a, b = int(v[0]), int(v[1])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if any(inside[0] <= i <= inside[-1] for i in range(a, b + 1)):
            continue
        if key == "closer" and a <= inside[-1]:
            continue
        span = _sents_within(sents, a, b)
        if span:
            out[key] = span
    # NOTHING PLAYS TWICE (operator, same day: "make sure that we're not
    # replaying clips like more than once")
    if out.get("setup") and out.get("closer") and \
            out["setup"][0] < out["closer"][1] and \
            out["closer"][0] < out["setup"][1]:
        out.pop("closer")
    return out


def _has_audio(path: Path) -> bool:
    try:
        return bool(subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
            text=True, timeout=30).strip())
    except Exception:  # noqa: BLE001
        return False


def pieces(p: dict, lo: float, hi: float, dur: float
           ) -> list[tuple[float, float]]:
    """The source spans in play order: setup, the cut, closer."""
    out = []
    if p.get("setup"):
        s, e = p["setup"]
        out.append((max(0.0, s - PAD_S), min(dur, e + PAD_S)))
    out.append((lo, hi))
    if p.get("closer"):
        s, e = p["closer"]
        out.append((max(hi, s - PAD_S), min(dur, e + PAD_S)))
    return out


def remap(t: float, spans: list[tuple[float, float]]) -> float | None:
    """Source second `t` on the spliced clock, or None when no span plays
    it (the spans never overlap: `plan` refuses that)."""
    at = 0.0
    for s, e in spans:
        if s <= t <= e:
            return at + (t - s)
        at += e - s
    return None


def unmap(t: float, spans) -> float | None:
    """A second on the spliced clock back on the source's (a repair re-cuts
    from the source, `sports_samples.worked`)."""
    at = 0.0
    for s, e in spans or []:
        if at <= t <= at + (e - s):
            return s + (t - at)
        at += e - s
    return None


def shift_words(words: list[dict], spans) -> list[dict]:
    out, at = [], 0.0
    for s, e in spans:
        for w in words:
            if s - 0.01 <= float(w["s"]) and float(w["e"]) <= e + 0.01:
                out.append(dict(w, s=round(at + float(w["s"]) - s, 3),
                                e=round(at + float(w["e"]) - s, 3)))
        at += e - s
    return out


def shift_edit(edit: dict, spans, new_dur: float) -> dict:
    """Every second the edit names, on the spliced clock; a timed item
    whose second is not played is dropped."""
    def m(t):
        return remap(float(t), spans)

    for key in ("moves", "broll", "show"):
        items = edit.get(key)
        if isinstance(items, list):
            kept = []
            for r in items:
                if isinstance(r, dict) and r.get("at") is not None:
                    try:
                        nt = m(r["at"])
                    except (TypeError, ValueError):
                        nt = None
                    if nt is not None:
                        kept.append(dict(r, at=round(nt, 2)))
            edit[key] = kept
    for key in ("mood_at",):
        if edit.get(key):
            nt = m(edit[key])
            edit[key] = round(nt, 2) if nt is not None else 0.0
    l2 = edit.get("line2")
    if isinstance(l2, dict) and l2.get("at"):
        nt = m(l2["at"])
        if nt is None:
            edit["line2"] = {"text": "", "at": 0}
        else:
            l2["at"] = round(nt, 2)
    if edit.get("card_at") is not None:
        edit["card_at"] = round(new_dur, 2)
    edit["cut"] = {"start": 0.0, "end": round(new_dur, 2)}
    return edit


def render(raw: Path, spans, out: Path) -> Path | None:
    """`raw`'s spans joined, in order, into `out`; None on failure."""
    n = len(spans)
    audio = _has_audio(raw)
    f = []
    for i, (s, e) in enumerate(spans):
        f.append(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{i}]")
        if audio:
            f.append(f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d=0.04,afade=t=out:st={max(0, e - s - 0.06):.3f}:d=0.06[a{i}]")
    ins = "".join(f"[v{i}]" + (f"[a{i}]" if audio else "") for i in range(n))
    f.append(f"{ins}concat=n={n}:v=1:a={1 if audio else 0}[v]"
             + ("[a]" if audio else ""))
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-filter_complex",
           ";".join(f), "-map", "[v]"] + (["-map", "[a]"] if audio else []) \
        + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p"] + (["-c:a", "aac", "-b:a", "192k"]
                                     if audio else []) + [str(out)]
    try:
        subprocess.run(cmd, check=True, timeout=600)
        return out if out.exists() and out.stat().st_size > 0 else None
    except Exception as e:  # noqa: BLE001
        print(f"[setup] splice would not render ({e})", flush=True)
        return None


def splice(title: str, raw: Path, words: list[dict], dur: float,
           edit: dict, work: Path, ask, sentences):
    """(raw, words, dur, edit) with the setup in front and the closer
    behind, when the brain names them; else what it was given."""
    cut = edit.get("cut") or {}
    try:
        lo = float(cut.get("start") or 0.0)
        hi = float(cut.get("end") or dur)
    except (TypeError, ValueError):
        return raw, words, dur, edit
    if hi <= lo:
        return raw, words, dur, edit
    p = plan(title, words, lo, hi, ask, sentences)
    if not p.get("setup") and not p.get("closer"):
        if p:
            print(f"[setup] opens and ends fine ({p.get('why', '')[:90]})",
                  flush=True)
        return raw, words, dur, edit
    spans = pieces(p, lo, hi, dur)
    if sum(e - s for s, e in spans) > TOTAL_MAX_S:
        print(f"[setup] skipped: the cut with its setup would run past "
              f"{TOTAL_MAX_S:.0f}s", flush=True)
        return raw, words, dur, edit
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    out = render(raw, spans, work / f"{Path(raw).stem}_spliced.mp4")
    if not out:
        return raw, words, dur, edit
    new_dur = sum(e - s for s, e in spans)
    said = {k: " ".join(w["w"] for w in words
                        if p[k][0] - 0.01 <= w["s"] and w["e"] <= p[k][1] + 0.01)
            for k in ("setup", "closer") if p.get(k)}
    print(f"[setup] spliced {', '.join(f'{k}: {v[:70]!r}' for k, v in said.items())}"
          f" ({p.get('why', '')[:90]})", flush=True)
    edit = shift_edit(dict(edit), spans, new_dur)
    edit["spliced"] = {k: [round(x, 2) for x in p[k]]
                       for k in ("setup", "closer") if p.get(k)}
    edit["spliced"]["spans"] = [[round(a, 3), round(b, 3)] for a, b in spans]
    # the video the spans were taken from: what lies between them is not
    # in the cut (third_capture/take.py may play a closing line over it)
    edit["spliced"]["source"] = str(raw)
    return out, shift_words(words, spans), new_dur, edit

