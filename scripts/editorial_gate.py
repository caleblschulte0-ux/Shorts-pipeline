"""Editorial gate — the channel's fail-CLOSED publish control.

The pipeline historically failed OPEN everywhere: an infra hiccup shipped the
video anyway, an empty queue invented synthetic stories, a weak premise
rendered regardless. That optimises for uptime and volume, not taste. This
module inverts the default for the *publish* decision — a video uploads only
if it PROVES it deserves to. Anything unproven is HELD, never shipped.

Three hard rules, every one fail-closed:

  1. PUBLISH FREEZE — uploading requires an explicit opt-in
     (``PUBLISH_ENABLED=1`` in the env, or ``--publish`` on the CLI). Absent
     that, the pipeline still renders + reviews (so previews keep working) but
     never uploads. This is the in-repo kill-switch (there is no YAML cron to
     disable; the daily kickoff is an external Claude Routine, so the freeze
     has to live on the upload path itself).

  2. REAL DATA ONLY — every segment's data source must be real: officiality in
     {official, primary, secondary}, with a publisher and an access date.
     LLM-authored "illustrative" numbers can NEVER publish. (A data channel
     that authors its own numbers to keep the queue full is not a data
     channel.)

  3. PREMISE BAR — the title + hook must clear a taste bar: a genuine
     expectation-reversal and a consequential number, not a searchable noun
     phrase ("Tectonic Plates on the Move"). Weak premises die before render.

None of these raise; each returns a verdict dict ``{ok: bool, reasons: [...]}``
so the caller can log exactly why a video was held.
"""
from __future__ import annotations

import json

try:
    from shared.jsonreply import one_object  # noqa: E402
except ImportError:  # run as a script: the repo root is not on the path
    import os as _os
    import sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__))))
    from shared.jsonreply import one_object  # noqa: E402
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# Run as a SCRIPT (explainer.yml: `python3 scripts/editorial_gate.py`), only
# scripts/ is on the path, and the lazy `from shared import beat_match` below
# died with ModuleNotFoundError on every run — hidden by the step's `|| true`.
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
DATA_DIR = REPO / "data_learning" / "data"

# Officiality values that count as a REAL, citable source. Everything else —
# most importantly "illustrative" — is LLM-authored and may not publish.
REAL_OFFICIALITY = {"official", "primary", "secondary"}


# ---------------------------------------------------------------------------
# Rule 1 — publish freeze
# ---------------------------------------------------------------------------
def publish_enabled(cli_flag: bool = False) -> bool:
    """True only if publishing is explicitly opted into. Default: frozen."""
    if cli_flag:
        return True
    return os.environ.get("PUBLISH_ENABLED", "").strip().lower() in (
        "1", "true", "yes", "on")


# ---------------------------------------------------------------------------
# Rule 2 — real data only
# ---------------------------------------------------------------------------
def _seg_data_path(seg: dict) -> Path | None:
    """Resolve a segment's dataset file the same way story.build does."""
    fn = (seg.get("params") or {}).get("file") or f"{seg.get('key', '')}.json"
    if not fn or fn == ".json":
        return None
    p = DATA_DIR / fn
    return p if p.exists() else None


def _seg_dataset(sc: dict, seg: dict) -> tuple[str, dict | None, str | None]:
    """A segment's dataset as (name, data, problem).

    The story forge judges a story BEFORE its datasets are written (and on a
    dry run they never are), so a story may carry them in memory under
    `_datasets`, matched to the segment by `key`; the posting run's stories
    carry none and are read from disk exactly as before. `problem` names
    what stopped the read -- the wording `data_provenance` has always used.
    """
    key = seg.get("key")
    for d in (sc.get("_datasets") or []):
        if isinstance(d, dict) and key and d.get("key") == key:
            return f"{key}.json", d, None
    p = _seg_data_path(seg)
    if p is None:
        return "?", None, "no resolvable dataset file"
    try:
        return p.name, json.loads(p.read_text()), None
    except Exception as e:  # noqa: BLE001
        return p.name, None, f"unreadable dataset ({e})"


def data_provenance(sc: dict) -> dict:
    """Check every segment's data source is real (not illustrative). Fail-closed:
    an unresolved / undated / unofficial source counts as NOT real."""
    reasons, checked = [], 0
    for i, seg in enumerate(sc.get("segments", [])):
        name, data, problem = _seg_dataset(sc, seg)
        if data is None:
            if problem and problem.startswith("unreadable"):
                reasons.append(f"seg{i}: {problem}")
            else:
                reasons.append(f"seg{i} ({seg.get('key','?')}): "
                               f"{problem or 'no resolvable dataset file'}")
            continue
        checked += 1
        src = data.get("source") or {}
        off = str(src.get("officiality", "")).strip().lower()
        if off not in REAL_OFFICIALITY:
            reasons.append(
                f"seg{i} ({name}): source officiality={off or 'missing'!r} "
                f"— not a real source (needs {sorted(REAL_OFFICIALITY)})")
        if not str(src.get("publisher", "")).strip():
            reasons.append(f"seg{i} ({name}): no publisher")
        if not str(src.get("access_date", "")).strip():
            reasons.append(f"seg{i} ({name}): no access_date")
    if checked == 0 and not reasons:
        reasons.append("no data segments to verify")
    return {"ok": not reasons, "reasons": reasons}


def data_is_a_finding(sc: dict) -> dict:
    """A RANKING WHOSE TAIL IS ZERO IS MISSING DATA WEARING A FINDING'S CLOTHES.

    `data_provenance` above checks that a source is real, dated and official.
    It never looks at the NUMBERS, so a dataset can carry a perfect World Bank
    citation and still say something that is not true.

    On 2026-09-09 this channel authored, rendered and titled a video
    `oil-rich-algeria-runs-on-0-fossil-fuels-at-home` from a "Top 5 countries"
    ranking that read:

        Kosovo 86.1, Albania 0.0, Algeria 0.0, Angola 0.0, Antigua 0.0

    — the first four countries ALPHABETICALLY, which is what a tie among
    ABSENT values sorts to. Algeria does not run on 0% fossil fuels; the
    publisher has no row for it. The forge's spread guard had been inverted by
    its own divide-by-zero fallback (`max(abs(tail), 1e-9)`), so the flattest
    possible data scored as the biggest finding in the catalogue and got
    picked twice in one evening.

    The forge is fixed, but the forge is not the only producer: a ChatGPT
    takeover authors datasets, and 1,116 of these files already sit on disk.
    So the READER refuses it too, and this is the half that holds.

    Deliberately narrow. It fires ONLY on a ranking, because a ranking is
    ordered by value — a 0 inside the top five means fewer than five entities
    have a value at all. A trend or a comparison reaches zero honestly all the
    time ("Moon landings since 1972: zero" is a real beat this channel has
    run), and nothing here touches those.
    """
    reasons = []
    for i, seg in enumerate(sc.get("segments", [])):
        name, d, _problem = _seg_dataset(sc, seg)
        if d is None:                 # data_provenance reports this
            continue
        pts = [x for x in (d.get("points") or [])
               if isinstance(x, dict) and x.get("value") is not None]
        # THE SAME ROW TWICE IS ONE NUMBER, NOT A COMPARISON. 2026-10-12
        # posted "One Tournament's Prize Pool Grew 25x" whose third beat was
        # meant to be the drop after the funding change; its dataset read
        # "2021 peak 40, 2021 peak 40", so the beat restated the peak and the
        # story lost its turn. Any insight type, never a single real point.
        if len(pts) >= 2 and len({(str(x.get("label")), x.get("value"))
                                  for x in pts}) == 1:
            reasons.append(
                f"seg{i} ({name}): every point is the same row "
                f"({pts[0].get('label')!r} = {pts[0].get('value')}) — the "
                f"comparison this beat is about is missing from its data")
            continue
        if str(d.get("insight_type", "")).strip().lower() != "rank":
            continue
        if len(pts) < 2:
            continue
        try:
            vals = [float(x["value"]) for x in pts]
        except (TypeError, ValueError):
            continue
        zeros = [str(x.get("label", "?"))
                 for x, v in zip(pts, vals) if v == 0.0]
        if zeros and max(vals) != 0.0:
            reasons.append(
                f"seg{i} ({name}): a RANKING with {len(zeros)} of "
                f"{len(vals)} entries at exactly 0 "
                f"({', '.join(zeros[:4])}) — in a list ordered by value that "
                f"is missing data, not a result")
        elif vals and max(vals) == 0.0:
            reasons.append(
                f"seg{i} ({name}): a RANKING where every entry is 0 — "
                f"there is no finding here")
    return {"ok": not reasons, "reasons": reasons}


#: How far a spoken headline may be from anything the picture can show before
#: it stops being a rounding and becomes a number from another universe.
#:
#: `shared/beat_match` already answers "is this number derivable from this
#: beat's data", generously — a difference, a percentage change, a share, a
#: unit rescale all pass. Measured over the 957 configured beats that speak a
#: quantity, 131 fail it. Refusing all of them would hold a third of the
#: queue, and most are a writer's aside ("on a 50 thousand dollar car") rather
#: than a lie.
#:
#: But the tail is not that. 33 beats are a THOUSAND times or more away from
#: everything on screen — "About 117 billion people have ever been born" over
#: a chart whose largest value is in the thousands. A viewer hearing that
#: looks for it, finds nothing remotely like it, and stops trusting the
#: picture. That is the class this refuses; 28 of 305 stories, and every one
#: of them is genuinely broken.
#:
#: The rest are REPORTED, not refused — they are in `reasons` where the run
#: log and the repair loop can see them, and they do not fail the story.
WILD_NUMBER = 1000.0


def beat_numbers_are_on_screen(sc: dict) -> dict:
    """Does each beat SAY a number its own picture can show?

    An authoring fault, and the standing rule it breaks is this repo's oldest:
    the brain writes only the words, every number comes from the source. The
    forge checks this inside its retry loop when IT writes a story — but the
    forge is not the only author, it gives up after three attempts and ships
    anyway, and 305 stories were written before the check existed. Nothing
    downstream looked.

    The showrunner reads the result off the screen:

        "seg1 shows 2000-vs-2012 at 33% while the voice says 92% by 2023"
        "the scale's numbers never reach the narrated 3.5M / 3.0M"
                                self-checkout-cashier-jobs, 2026-09-09
    """
    from shared import beat_match as bm
    reasons, notes = [], []
    for i, seg in enumerate(sc.get("segments", [])):
        _name, d, _problem = _seg_dataset(sc, seg)
        say = str(seg.get("say") or "").strip()
        if d is None or not say:
            continue
        try:
            vals = [float(x["value"]) for x in (d.get("points") or [])
                    if isinstance(x, dict) and x.get("value") is not None]
        except Exception:  # noqa: BLE001 — data_provenance reports this
            continue
        if not vals:
            continue
        m = bm.check(say, vals, d.get("unit", ""))
        if m["ok"]:
            continue
        head = abs(float(m.get("headline") or 0.0))
        on = [abs(v) for v in bm.sayable(vals, d.get("unit", "")) if v]
        if not on or head == 0.0:
            continue
        off = min(max(head / v, v / head) for v in on)
        line = (f"seg{i}: the line's headline number ({head:,.6g}) is "
                f"{off:,.0f}x away from anything this beat's picture can "
                f"show — say a number the picture shows")
        (reasons if off >= WILD_NUMBER else notes).append(line)
    return {"ok": not reasons, "reasons": reasons, "notes": notes}


# ---------------------------------------------------------------------------
# Rule 3 — premise bar
# ---------------------------------------------------------------------------
_NUM_RE = re.compile(r"\d")
# Bare-noun "middle-school PowerPoint" title smell: a short Title Case phrase
# with no verb, number, or tension. We can't fully parse English cheaply, so we
# flag the common failure shape and let the adversarial LLM judge the rest.
_TENSION = re.compile(
    r"\b(fake|wrong|lie|lied|myth|actually|really|secret|hidden|isn't|aren't|"
    r"won't|can't|never|no one|nobody|more than|less than|fewer|worse|beat|"
    r"beats|lost|losing|winning|wins|costs?|costing|vanish|disappear|collaps|"
    r"than|but|why|how|what)\b", re.I)


def _subject_words(sc: dict) -> set:
    """What the story is ABOUT, by its own labels: segment topics and the
    titles of the datasets they cite."""
    texts = []
    for seg in sc.get("segments") or []:
        texts.append(seg.get("topic") or "")
        p = _seg_data_path(seg)
        if p is not None:
            try:
                texts.append(str(json.loads(p.read_text()).get("title") or ""))
            except Exception:  # noqa: BLE001 — data_provenance reports this
                pass
    return _thesis_tokens(*texts)


def premise_brief(sc: dict) -> str:
    """What the premise judge is shown BESIDES the title and hook: the beats
    it promises and the sources every number was checked against.

    Until 2026-11-22 the judge saw two lines -- TITLE and HOOK -- and was told
    to pass only a premise that was "CONCRETE and TRUE". With nothing to
    check truth against it checked it anyway: 62 of the 103 premise holds
    open in the rewrite mailbox that morning were truth objections ("not a
    verifiable fact", "appears inaccurate", "lacks verifiable evidence")
    about World Bank, FAA and CDC numbers that `data_provenance` had already
    verified and `hook_doctrine.problems` had already matched to the data.
    ChatGPT rewrote the words, the judge refused the rewrite for the same
    reason, and the explainer posted one video in three days. Truth is held
    by code, against the source; the judge is handed the source and asked
    about the PITCH.
    """
    lines = []
    for i, seg in enumerate(sc.get("segments") or []):
        topic = str(seg.get("topic") or "").strip()
        say = " ".join(str(seg.get("say") or "").split())[:160]
        lines.append(f"  beat {i + 1}: {topic or '(untitled)'}"
                     + (f" -- {say}" if say else ""))
    sources = []
    for seg in sc.get("segments") or []:
        p = _seg_data_path(seg)
        if p is None:
            continue
        try:
            data = json.loads(p.read_text())
        except Exception:  # noqa: BLE001 — data_provenance reports this
            continue
        src = data.get("source") or {}
        pub = str(src.get("publisher") or "").strip()
        off = str(src.get("officiality") or "").strip()
        title = str(data.get("title") or src.get("name") or p.stem).strip()
        if pub or title:
            line = f"  {title}"
            if pub:
                line += f" -- {pub}"
            if off:
                line += f" ({off})"
            if line not in sources:
                sources.append(line)
    out = []
    if lines:
        out.append("BEATS (what the video will say, in order):\n"
                   + "\n".join(lines))
    if sources:
        out.append("SOURCES (every number above was checked against these "
                   "by code; you are not the fact-checker):\n"
                   + "\n".join(sources))
    return "\n\n".join(out)


def premise_ok(sc: dict, *, use_llm: bool = True) -> dict:
    """Grade the PREMISE (title + hook) before we spend a render on it.

    Deterministic hard floor (fail-closed): the premise must be CONCRETE —
    the title or hook names the story's own subject (a word its segments or
    datasets are labelled with) or a number — and the title must not be a
    bare noun phrase. When a brain is reachable, an ADVERSARIAL judge has the
    final say; when it isn't, the deterministic floor stands.

    The floor used to demand a DIGIT in the title or hook. That rule taught
    the writer to open on a number, and the operator's later rulings say the
    opposite: the hook is the threat with no number in it
    (`hook_doctrine`), and it names the thing ("Cow burps are cooking the
    planet"). The story-first playbook (data_learning/
    STORY_FIRST_SCRIPT_PLAYBOOK.md §13, ordered 2026-11-17) replaces the
    mandatory digit with a concrete-premise rule. A vague premise still
    fails here: "A Quiet Thing Happened" / "No numbers here." names nothing.
    """
    title = (sc.get("title") or "").strip()
    hook = (sc.get("hook") or "").strip()
    reasons = []

    subject = _subject_words(sc)
    said = _thesis_tokens(title, hook)
    concrete = bool(_NUM_RE.search(hook) or _NUM_RE.search(title)
                    or (subject and said & subject))
    if not concrete:
        reasons.append(
            "the premise is not concrete: the title and hook name neither "
            "the story's subject nor a number")
    # Bare-noun title: <=5 words, Title Case-ish, no number, no tension word.
    words = title.split()
    if (len(words) <= 5 and not _NUM_RE.search(title)
            and not _TENSION.search(title) and "?" not in title):
        reasons.append(
            f"title reads as a searchable noun phrase, not a premise: {title!r}")

    verdict = {"ok": not reasons, "reasons": reasons, "judge": "deterministic"}
    if reasons or not use_llm:
        return verdict

    # Adversarial LLM judge — argue AGAINST publishing; approve only a genuine
    # expectation-reversal. Best-effort: if the brain is down, the deterministic
    # floor above already governs.
    try:
        import sys
        if str(REPO) not in sys.path:
            sys.path.insert(0, str(REPO))
        from shared.script_generator import _call_llm  # type: ignore
        # The judge grades the PITCH. It is NOT the fact-checker: every
        # number was verified against its source by `data_provenance` and
        # matched to the data by `hook_doctrine.problems` before this call,
        # and the judge is shown those sources (`premise_brief`). Asked about
        # truth with nothing to check it against, it refused 62 of 103
        # sourced stories as "unverified" (2026-11-22).
        sysmsg = (
            "You are a ruthless YouTube Shorts editor. Your ONLY job is to "
            "REJECT weak PITCHES. You are NOT the fact-checker: every number "
            "in this story comes from the SOURCES listed and code has already "
            "checked each figure against them, so a doubt about whether a "
            "claim is true, verified or accurate is NOT a reason you may "
            "give. A pitch passes ONLY if it is CONCRETE: it names the "
            "subject plainly and promises a specific surprise, threat, "
            "contradiction or scale the viewer can picture -- something they "
            "believe that the beats will turn over. It does not need a number "
            "(the video says the number; the hook says what it means). A "
            "searchable noun phrase ('Oldest Written Languages', 'Tectonic "
            "Plates on the Move') is an automatic REJECT, and so is a flat "
            "fun fact with no stake for the viewer. Default to REJECT when "
            "the PITCH is weak.")
        brief = premise_brief(sc)
        user = (
            f"TITLE: {title}\nHOOK: {hook}\n\n"
            + (brief + "\n\n" if brief else "")
            + "Return STRICT JSON: {\"verdict\":\"PASS\"|\"REJECT\","
            "\"reason\":\"<one sentence about the PITCH>\"}.")
        raw = _call_llm(sysmsg, user)
        m = re.search(r"\{.*\}", raw, re.S)
        data = one_object(m.group(0)) if m else {}
        # ONLY the two exact tokens the prompt asked for count as evidence.
        # This used to be `if verdict == REJECT ... else: llm-pass`, which
        # turned every malformed answer — `{}`, a misspelled verdict, a
        # non-string, an unrelated JSON object — into an affirmative
        # "the brain approved this" label (doctor finding ec1665fbf9fa,
        # 2026-08-15). A judge told to default to REJECT when unsure must
        # never have its garbage read as a PASS. Anything that is not an
        # exact PASS/REJECT is UNAVAILABLE evidence: the deterministic floor
        # above already passed (we only reach here when `reasons` is empty),
        # so it stands, exactly as it does when no brain is reachable — but
        # labeled honestly, never as an LLM pass.
        v = data.get("verdict") if isinstance(data, dict) else None
        v = v.strip().upper() if isinstance(v, str) else None
        if v == "REJECT":
            reasons.append("brain: " + str(data.get("reason", "weak premise")))
            verdict = {"ok": False, "reasons": reasons, "judge": "llm"}
        elif v == "PASS":
            verdict["judge"] = "llm-pass"
        else:
            verdict["judge"] = ("deterministic (llm verdict unusable: "
                                f"{str(data)[:60]!r})")
    except Exception as e:  # noqa: BLE001 — brain optional; floor already held
        verdict["judge"] = f"deterministic (llm unavailable: {str(e)[:80]})"
    return verdict


# ---------------------------------------------------------------------------
# Combined pre-render editorial verdict (no video needed)
# ---------------------------------------------------------------------------
def beats_are_distinct(sc: dict) -> dict:
    """Does this story say more than ONE thing?

    Operator, 2026-09-08: *"we would say the same thing in 3 different beats
    just show it a different way that's dumb af."* The renderer already
    prunes a restated beat (`data_learning.beat_claims`), but pruning is a
    salvage: it makes a repetitive story into its least repetitive cut. It
    cannot invent a second fact.

    HERE is where refusing is the right answer, because here there is another
    story in the queue to render instead. `driving-side-of-the-road` prunes
    all the way down to one beat — 30% of people, 76 countries, 25% of road
    miles are one claim measured three ways — and one fact is not a video.

    Offline and deterministic: it reads the same dataset files
    `data_provenance` reads, and judges nothing it cannot load. A story whose
    segments are not resolvable here is not accused of anything.
    """
    from data_learning import beat_claims
    from data_learning.insights import Insight
    from data_learning.sources.base import DataPoint, Source

    beats = []
    for seg in sc.get("segments", []):
        _name, d, _problem = _seg_dataset(sc, seg)
        if d is None:
            continue
        try:
            pts = [DataPoint(label=str(x["label"]), value=float(x["value"]))
                   for x in d.get("points", []) if x.get("value") is not None]
        except Exception:  # noqa: BLE001 — data_provenance reports this
            continue
        if len(pts) < 2:
            continue
        src = d.get("source") or {}
        beats.append(Insight(
            kind=seg.get("insight_type", "auto"), topic=seg.get("topic", ""),
            main_insight=seg.get("say", ""), items=pts,
            source=Source(name=str(src.get("name", "")),
                          publisher=str(src.get("publisher", "")),
                          url=str(src.get("url", "")),
                          access_date=str(src.get("access_date", ""))),
            unit=d.get("unit", ""), highlight_label=str(pts[0].label)))
    if len(beats) < 2:
        return {"ok": True, "reasons": []}      # nothing to judge
    if not beat_claims.one_fact_stretched(beats):
        return {"ok": True, "reasons": []}
    kept, dropped = beat_claims.prune_restatements(beats)
    return {"ok": False, "reasons": [
        f"one fact stretched over {len(beats)} beats — "
        f"{len(dropped)} restate the first "
        f"({', '.join(str(d.topic) for d in dropped) or 'unnamed'}); "
        f"only {len(kept)} distinct claim(s)"]}


# ---------------------------------------------------------------------------
# Rule 4 — story coherence: every segment advances the SAME thesis
# ---------------------------------------------------------------------------
_THESIS_STOP = frozenset("""
the a an of in on at by for to from and or vs versus with per each every
is are was were be been that this those these it its their our your his her
than then all any some most more less least much many number total share
percent percentage rate count average mean median world still only after
two three four five six seven eight nine ten years ago barely took off had
has have did does do you youd think would could should
""".split())
# Letters only, deliberately never digits: a shared YEAR or measurement
# ("2023", "148") between a headline and an unrelated segment's narration is
# the single biggest source of false bridges here — the land-area story's
# health-spending segment shares no subject with "land" at all, but its
# `say` field happens to hit 2023 too, the exact year the hook names.
_THESIS_WORD = re.compile(r"[a-z]+")


def _thesis_tokens(*texts: str) -> set:
    out: set = set()
    for t in texts:
        out |= {w for w in _THESIS_WORD.findall(str(t or "").lower())
                if len(w) >= 3 and w not in _THESIS_STOP}
    return out


def beats_support_one_thesis(sc: dict, *, use_llm: bool = True) -> dict:
    """Does every segment actually advance the HEADLINE's claim?

    Doctor finding 8d1b5d1e1f69 (2026-08-25): the gate proved each segment's
    *source* and graded the title+hook, but nothing ever checked that the
    segments themselves were about the same story. Three real examples sat
    in the queue: `world-renewable-power-was-still-only-19-7-after-two-
    decades` opened on agricultural irrigation and closed on broadband
    subscriptions, with renewable electricity as one segment out of three;
    `the-us-still-has-148-553-km-of-rail-more-than-china` opened on mobile
    subscriptions and farm methane before ever reaching rail; `the-world-
    has-less-land-than-it-did-in-2013` wandered into health spending and
    crop production. Each is a real-data, real-premise anthology wearing a
    single headline — exactly the class the August 24 showrunner reviews
    blocked for "opening on the wrong subject" and "repeating unrelated
    charts", at the cost of a full render each time.

    Two-stage check, because a bare word match is far too blunt on its own:
    a title's exact wording ("Grocery Bill") and a segment about "price jump
    since 2020" are the SAME story in different words, and a literal-overlap
    floor alone would hold hundreds of perfectly coherent stories.

      1. DETERMINISTIC FLOOR — segments whose TOPIC (not narration: a
         segment's `say` routinely names the other side of a comparison —
         "China" in a mobile-subscriptions segment of a rail story — which
         reads as a bridge to a headline that also names China and is not
         one) shares a keyword with the title or hook need no further check;
         they have a checkable bridge already.
      2. Segments with NO keyword overlap are not rejected outright — they
         are the AMBIGUOUS set the finding asks for a semantic judge on. An
         adversarial brain, reachable, answers per segment whether it
         genuinely supports the same claim; default is NO when unsure, and a
         brain that returns anything but an exact boolean per index counts as
         no answer at all (the ec1665fbf9fa mistake — garbage read as a
         pass — must not repeat here).
      3. No brain reachable, or its answer is unusable: the segment stays
         unproven, and unproven fails closed, exactly like the other three
         rules in this file.

    Offline and deterministic when there is nothing ambiguous to ask about:
    a story where every segment shares a keyword with its own headline never
    touches the network.
    """
    title = (sc.get("title") or "").strip()
    hook = (sc.get("hook") or "").strip()
    segments = sc.get("segments") or []
    subject = _thesis_tokens(title, hook)
    if len(segments) < 2 or not subject:
        return {"ok": True, "reasons": [], "judge": "deterministic"}

    # `topic` only, deliberately not `say`: the narration is free prose that
    # routinely names the OTHER side of a comparison (a rail story's mobile-
    # subscriptions segment says "China" because it is comparing country
    # totals, not because it is about rail) — that reads as a bridge to a
    # headline that also names China, and is not one. `topic` is the
    # deliberate short label of what the segment is actually about.
    candidates = []
    for i, seg in enumerate(segments):
        topic = (seg.get("topic") or "").strip()
        if not (_thesis_tokens(topic) & subject):
            candidates.append((i, topic))

    def _floor_reasons(extra: str) -> list:
        return [
            f"seg{i} ({topic!r}) shares no keyword with the headline "
            f"({title!r}) — {extra}"
            for i, topic in candidates]

    def _floor(extra: str, judge: str) -> dict:
        return {"ok": not candidates, "reasons": _floor_reasons(extra),
                "judge": judge}

    if not use_llm:
        return _floor("no checkable bridge to the thesis", "deterministic")

    # SEMANTIC CONTINUITY (story-first playbook §13, 2026-11-17). With a
    # brain, a shared keyword is no longer the test: ONE call reads every
    # beat in order and says whether it advances the headline AND follows
    # from the beat before it (it happens BECAUSE of it, or turns AGAINST
    # it) — a keyword-matched beat can still be "and then". Without a usable
    # answer the keyword floor above governs, fail-closed as before: this
    # never lets through a story the old rule held.
    try:
        import sys
        if str(REPO) not in sys.path:
            sys.path.insert(0, str(REPO))
        from shared.script_generator import _call_llm  # type: ignore
        sysmsg = (
            "You are a ruthless YouTube Shorts editor checking that a data "
            "video is ONE story told in order. For each beat, decide whether "
            "it (a) genuinely helps prove or explain the SAME headline claim "
            "-- not just a shared category -- and (b) follows from the beat "
            "before it: it happens because of it, or turns against it, never "
            "'and another fact'. Beat 0 only needs (a). Default to false "
            "when unsure.")
        listing = "\n".join(
            f"{i}: {(seg.get('topic') or '').strip()!r} -- "
            f"{(seg.get('say') or '').strip()[:220]}"
            for i, seg in enumerate(segments))
        user = (
            f"HEADLINE TITLE: {title}\nHOOK: {hook}\n\n"
            f"BEATS IN ORDER (index: topic -- narration):\n{listing}\n\n"
            "Return STRICT JSON: {\"bridges\": {\"<index>\": true|false}, "
            "\"why\": {\"<index>\": \"<short reason when false>\"}} with "
            "one bridges entry per beat index above.")
        raw = _call_llm(sysmsg, user)
        m = re.search(r"\{.*\}", raw, re.S)
        data = one_object(m.group(0)) if m else {}
        bridges = data.get("bridges") if isinstance(data, dict) else None
        if not isinstance(bridges, dict):
            return _floor("and the semantic judge returned no usable verdict",
                          f"deterministic (llm unusable: {str(data)[:60]!r})")
        why = data.get("why") if isinstance(data.get("why"), dict) else {}
        if not all(isinstance(bridges.get(str(i)), bool)
                   for i in range(len(segments))):
            # A partial answer is no answer: the beats it skipped are judged
            # by the keyword floor, exactly as with no brain.
            flagged = [i for i, _ in candidates
                       if bridges.get(str(i)) is not True]
            reasons = [r for (i, _), r in zip(candidates, _floor_reasons(
                "and the judge gave no verdict for it")) if i in flagged]
            reasons += [
                f"seg{i} does not follow the story — brain: "
                f"{str(why.get(str(i)) or 'no bridge')[:120]}"
                for i in range(len(segments))
                if bridges.get(str(i)) is False
                and i not in {c for c, _ in candidates}]
            return {"ok": not reasons, "reasons": reasons,
                    "judge": "llm (partial; keyword floor for the rest)"}
        reasons = [
            f"seg{i} ({(segments[i].get('topic') or '').strip()!r}) does not "
            f"continue the story of the headline ({title!r}) — brain: "
            f"{str(why.get(str(i)) or 'no genuine bridge')[:120]}"
            # Only an exact True is a bridge (every entry is a bool here).
            for i in range(len(segments)) if not bridges.get(str(i)) is True]
        return {"ok": not reasons, "reasons": reasons, "judge": "llm"}
    except Exception as e:  # noqa: BLE001 — brain optional; floor stands
        return _floor(
            f"and the semantic judge is unavailable ({str(e)[:60]})",
            "deterministic (llm unavailable)")


def pre_render_verdict(sc: dict, *, use_llm: bool = True,
                       memo: dict | None = None) -> dict:
    """Real-data + premise checks, combined. Run BEFORE rendering so a story
    that can never publish doesn't burn a render.

    `memo` is what a BRAIN already said about these exact words — the
    `premise` / `thesis` verdicts `judged()` keeps on the story — and is used
    in place of asking again. Every deterministic check still runs fresh (a
    data file can change under unchanged words); only the brain's answers
    are remembered, and only by `judged()`, which checks the fingerprint."""
    prov = data_provenance(sc)
    # The numbers themselves, not just the citation over them.
    finding = data_is_a_finding(sc)
    # And the numbers the VOICE says, against the picture it says them over.
    spoken = beat_numbers_are_on_screen(sc)
    # A story held for its DATA is unpostable: the rewrite mailbox retires
    # every ask for it (`rewrite_mailbox.unpostable`) and no one ever reads a
    # premise reason written for it. So the premise JUDGE -- one Groq/Gemini
    # call -- is not spent on it; the deterministic floor still runs. Run
    # 45732523272 (2026-11-26): 36 of 61 holds were on their data and 18 of
    # them still carried `premise: brain:` while both brains sat 429-benched
    # and every postable story waited on the same budget. The thesis judge
    # below has honoured this since the budget comment was written.
    data_ok = prov["ok"] and finding["ok"]
    prem = (memo or {}).get("premise") if use_llm else None
    if not _brain_said(prem):
        prem = premise_ok(sc, use_llm=use_llm and data_ok)
    # A story that says one thing three times can never be a good video, and
    # finding that out costs one file read rather than a render.
    dist = beats_are_distinct(sc)
    # The thesis check is the one LLM call in this function that is not
    # already required by `prem` above (when `prem` needed one at all), so it
    # only runs once every other check has already cleared -- a story that is
    # getting held on data or premise grounds regardless gets no extra call
    # spent on it, protecting the same rate-limit budget post_stories.py
    # documents at its own call site.
    other_ok = (prov["ok"] and finding["ok"] and spoken["ok"] and prem["ok"]
                and dist["ok"])
    thesis = (memo or {}).get("thesis") if use_llm else None
    if not other_ok:
        thesis = {"ok": True, "reasons": [], "judge": "skipped"}
    elif not _brain_said(thesis):
        thesis = beats_support_one_thesis(sc, use_llm=use_llm)
    # PACE (operator, 2026-10-05: "15 seconds per beat is far too long"). A
    # word reason: the mailbox asks for a rewrite, and post_stories has the
    # brain tighten the story before this verdict is taken.
    from shared import pacing as _pacing
    pace = _pacing.problems(sc)
    # LENGTH (operator, 2026-10-14: "Why are they coming out so short"). Not
    # a word reason: a rewrite keeps the beat count, so the mailbox cannot
    # fix it; the story waits for the forge to give it more beats.
    few = _pacing.too_few_beats(sc)
    reasons = ([f"data: {r}" for r in prov["reasons"]]
               + [f"data: {r}" for r in finding["reasons"]]
               + [f"premise: {r}" for r in prem["reasons"]]
               + [f"beats: {r}" for r in dist["reasons"]]
               + [f"beats: {r}" for r in spoken["reasons"]]
               + [f"thesis: {r}" for r in thesis["reasons"]]
               + [f"pace: {r}" for r in pace]
               + ([f"length: {few}"] if few else [])
               # Reported, not refused — see `WILD_NUMBER`.
               + [f"beats (noted): {r}" for r in spoken["notes"]])
    return {"ok": other_ok and thesis["ok"] and not pace and not few,
            "reasons": reasons,
            "data_ok": data_ok,
            "premise_ok": prem["ok"],
            "beats_ok": dist["ok"] and spoken["ok"],
            "thesis_ok": thesis["ok"],
            "pace_ok": not pace,
            "length_ok": not few,
            # What a brain said, if one did — `judged()` keeps these on the
            # story so the same words are not judged twice.
            "brain": {k: v for k, v in (("premise", prem), ("thesis", thesis))
                      if _brain_said(v)}}


# ---------------------------------------------------------------------------
# One brain verdict per wording — kept on the story
# ---------------------------------------------------------------------------
#: Bumped whenever a rule the brain judges above depend on changes (their
#: prompts, what counts as a bridge, the premise bar). A verdict kept on a
#: story under an older stamp is judged again.
JUDGED = "editorial/v1"


def _brain_said(v) -> bool:
    """True when `v` is a verdict a BRAIN actually gave: `premise_ok` labels
    those `llm` / `llm-pass`, `beats_support_one_thesis` `llm` / `llm
    (partial ...)`. A `deterministic (llm unavailable ...)` floor is not one,
    and is never remembered — the next run asks again."""
    return isinstance(v, dict) and str(v.get("judge") or "").startswith("llm")


def fingerprint(sc: dict) -> str:
    """The words the brain judged: title, hook and every beat's topic and
    narration. The same fields the rewrite mailbox hashes a request on."""
    import hashlib
    words = {"title": sc.get("title") or "", "hook": sc.get("hook") or "",
             "segments": [{"topic": (s or {}).get("topic") or "",
                           "say": (s or {}).get("say") or ""}
                          for s in sc.get("segments") or []]}
    return hashlib.sha1(json.dumps(words, sort_keys=True).encode()).hexdigest()[:12]


def _persist_verdict(slug: str, kept: dict, config_path) -> None:
    path = Path(config_path or REPO / "data_learning" / "niche.config.json")
    cfg = json.loads(path.read_text())
    for s in cfg.get("stories") or []:
        if s.get("slug") == slug:
            if s.get("editorial") == kept:
                return
            s["editorial"] = kept
            from shared.fsutil import write_json_if_changed
            write_json_if_changed(path, cfg, ensure_ascii=False)
            return


def remember(sc: dict, v: dict) -> dict | None:
    """Keep what a BRAIN said about these exact words ON the story
    (`editorial`: fingerprint, stamp, the premise and thesis answers), so
    no later run asks again until the words change. The forge calls this
    when it banks a story it has judged (`story_forge._passes_editorial`)
    and `judged()` when the posting run or the mailbox judges one: one
    record, one shape. Returns the record kept, or None when no brain said
    anything -- nothing deterministic is ever remembered."""
    brain = v.get("brain") or {}
    if not brain:
        return None
    from datetime import datetime, timezone
    sc["editorial"] = {
        "fp": fingerprint(sc), "judged": JUDGED, "ok": bool(v["ok"]),
        "reasons": [str(r) for r in v["reasons"]][:12],
        "brain": brain,
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    return sc["editorial"]


def judged(sc: dict, *, config_path=None, persist: bool = True,
           log=print) -> dict:
    """`pre_render_verdict` with the brain, remembered per wording.

    Every judge here is a brain that never answers twice the same way, and
    until 2026-11-29 nothing remembered what it said: the posting run asked
    the premise judge and the thesis judge about every queued story on
    every run (eight runs a day, 34 brain-held stories — the budget both
    brains kept 429-ing on), and the rewrite mailbox validated ChatGPT's
    answer against the DETERMINISTIC gate alone, so a rewrite it APPLIED at
    13:03 was held by the thesis brain at 18:26 and filed again (back-to-
    sleep, 2026-11-28; 42 requests open, 0 posted). Now the mailbox and the
    run call this: the brain's verdict on a wording is kept on the story
    (`editorial`: fingerprint, stamp, the premise and thesis answers) and
    honoured until the words — or `JUDGED` — change. A pass travels with the
    rewrite that earned it; a hold is not re-asked, the mailbox already has
    it. Nothing deterministic is remembered, and no verdict is invented: with
    no brain the floor governs, unremembered, exactly as before."""
    fp = fingerprint(sc)
    kept = sc.get("editorial") if isinstance(sc.get("editorial"), dict) else None
    memo = None
    if kept and kept.get("fp") == fp and kept.get("judged") == JUDGED:
        memo = {k: v for k, v in (kept.get("brain") or {}).items()
                if k in ("premise", "thesis") and _brain_said(v)}
    v = pre_render_verdict(sc, use_llm=True, memo=memo)
    brain = v.get("brain") or {}
    if brain and brain != (memo or {}):
        remember(sc, v)
        if persist:
            try:
                _persist_verdict(sc.get("slug"), sc["editorial"], config_path)
            except Exception as e:  # noqa: BLE001
                log(f"[editorial] verdict persist skipped: {e}")
    elif memo:
        v["remembered"] = sorted(memo)
    return v


if __name__ == "__main__":
    import sys
    cfg = json.loads((REPO / "data_learning" / "niche.config.json").read_text())
    stories = {s["slug"]: s for s in cfg.get("stories", [])}
    sel = sys.argv[1:] or list(stories)
    npass = 0
    for slug in sel:
        sc = stories.get(slug)
        if not sc:
            print(f"{slug}: (unknown)")
            continue
        v = pre_render_verdict(sc, use_llm=False)
        npass += v["ok"]
        print(f"{'PASS' if v['ok'] else 'HOLD'}  {slug}")
        for r in v["reasons"][:6]:
            print(f"        - {r}")
    print(f"\n{npass}/{len(sel)} would pass the pre-render editorial gate "
          f"(data + premise + thesis, deterministic only).")
