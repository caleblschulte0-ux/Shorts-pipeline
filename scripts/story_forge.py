#!/usr/bin/env python3
"""STORY FORGE — the channel's permanent supply of REAL, citable stories.

The empty queue was never a rendering problem: it was a SOURCING problem. The
old `author_stories.py` kept the queue full by having an LLM invent numbers
(`officiality: illustrative`), which the editorial gate correctly refuses to
publish — so the queue looked full and the channel still shipped nothing.

This forge fixes the actual cause. It goes and GETS real data:

  * World Bank Open Data (WDI)  — ~1,500 official indicators, keyless API.
    Indicators are DISCOVERED from the live catalogue, not hand-listed, so the
    supply doesn't run out: every run draws indicators nobody has used yet.
  * Our World in Data (grapher CSV) — curated seed series for the topics the
    World Bank doesn't cover well (space, oceans, biodiversity, tech).

For every series it fetches it writes a dataset under `data_learning/data/`
with HONEST provenance (publisher, url, access_date, officiality=official /
secondary). A story is ONE indicator seen from several places — the world's
trend, the countries that lead, the leader's own climb, home, the countries
with the least (`fetch_story`) — never a theme anthology of unrelated
measurements: until 2026-11-30 a "health" story was Pol3 immunization, the
crude death rate, child anaemia and maternal deaths under one headline, and
the publish gate's thesis judge held every one of them, by construction. The
LLM only ever writes the WORDS (title / hook / narration); it never touches
a number — the numbers come from the source and only from the source.

Every candidate must then clear, before it is kept:
  1. THE PUBLISH GATE, the same one `post_stories` applies — data, premise,
     thesis, beats, pace, length and a narration that is a story, not a
     readout (`_judge`, `_passes_editorial`); the brain's draft is fed back
     with the gate's own reasons up to three times, and no brain answering
     is no story (`NoBrain`), never a deterministic stat sheet,
  2. it builds (each segment produces a real insight),
  3. topic dedupe against everything the channel has already covered.

  python scripts/story_forge.py --top-up 8      # keep >=8 POSTABLE stories
                                                # (un-posted, not held by
                                                #  the last posting run)
  python scripts/story_forge.py --count 3
  python scripts/story_forge.py --count 2 --dry-run
"""
from __future__ import annotations

import argparse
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
import time
import urllib.request
import urllib.error
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CONFIG = ROOT / "data_learning" / "niche.config.json"
DATA_DIR = ROOT / "data_learning" / "data"
POSTED_LOG = ROOT / "state" / "explainer_posted_log.json"
USED = ROOT / "state" / "forge_used.json"
LAST = ROOT / "state" / "forge_last.json"
RUNS = ROOT / "state" / "explainer_runs.json"   # what the last run HELD
CACHE = ROOT / "cache" / "forge"
UA = {"User-Agent": "Mozilla/5.0 (+data-minute-pipeline; contact via GitHub)"}
TODAY = date.today().isoformat()

WB = "https://api.worldbank.org/v2"
WB_SOURCE = {"name": "World Development Indicators",
             "publisher": "World Bank",
             "url": "https://data.worldbank.org",
             "officiality": "official"}
# THE WELL. WDI (source 2) alone ran dry on 2026-09-07: with 66 indicators
# used, the 32 on-doctrine indicators that remained all failed the series
# filters (too few points, flat, no spread), and every posting run from then
# to 2026-11-19 drew the SAME 32, forged nothing, printed "forged 0" and
# exited green — the explainer queue only shrank, and on 11-19 it posted
# nothing. Two cures, both here: the catalogue is read from every World Bank
# database that covers this channel's themes, not WDI alone, and an
# indicator whose series proved unusable is REMEMBERED (`unusable` in
# state/forge_used.json) instead of retried forever. The `updated` stamp in
# that file still means "the last day a story was kept" — daily_alarm reads
# it as the forge's heartbeat (`forge_silent`).
WB_SOURCES = {2: "World Development Indicators",
              16: "Health Nutrition and Population Statistics",
              12: "Education Statistics",
              75: "Environment, Social and Governance Data",
              # 2026-12-01: the four above ran dry a second time ten days
              # after they were opened (run 46573466782: "themes
              # available: learning(2)", 144 used + 67 unusable). These
              # three carry the doctrine's own subjects -- people, women,
              # the planet's goals -- under the same SP./SH./SE./EN. codes.
              14: "Gender Statistics",
              40: "Population estimates and projections",
              46: "Sustainable Development Goals"}
OWID_SOURCE = {"publisher": "Our World in Data",
               "officiality": "secondary"}

# Themes the channel actually wants (niche.config topic_doctrine): a candidate
# indicator has to look like ONE of these to be considered at all.
THEMES = {
    "energy": ["electricity", "energy", "renewable", "solar", "power",
               "fossil", "fuel", "nuclear"],
    "water": ["water", "freshwater", "sanitation", "drinking"],
    "health": ["life expectancy", "mortality", "immunization", "physicians",
               "hospital", "obesity", "smoking", "health expenditure",
               "birth rate", "fertility",
               # 2026-11-28: the body is the doctrine's own list ("the human
               # body") and the catalogue names it in words the themes never
               # used — 20 health indicators sat in-family with no theme.
               "tobacco", "alcohol", "overweight", "undernourish",
               "tuberculosis", "malaria", "nurses", "anemia", "anaemia",
               "stunting", "wasting", "birthweight", "maternal", "death rate",
               "suicide", "diabetes", "survival to", "newborn", "tetanus",
               "vitamin"],
    "population": ["population", "urban", "rural", "migration", "refugee",
                   "density", "age dependency",
                   "sex ratio", "birth registration", "asylum", "displaced",
                   "migrant", "surface area"],
    "tech": ["internet", "mobile", "broadband", "telephone", "research and",
             "patent", "high-technology", "scientific",
             "journal", "trademark", "servers", "researchers"],
    "food": ["cereal", "crop", "food", "agricultur", "livestock", "fertilizer"],
    "travel": ["tourism", "air transport", "rail", "roads", "passengers",
               "container", "port", "vehicles"],
    "learning": ["school", "literacy", "education", "teachers", "pupil"],
    "work": ["labor force", "unemployment", "employment", "wage", "child labor"],
    # 2026-11-21: the well ran down to THREE candidates (run 44833841540:
    # "themes available: population(3)"). Gender and society indicators had
    # no theme and no family, so a whole World Bank topic was never drawn.
    "society": ["women", "gender", "parliament", "seats held"],
    # 2026-11-28, measured against the live catalogue (1,695 indicators in
    # the four databases): the current filters kept 191, of which 90 were
    # used and 96 banked. The doctrine asks for "whoa" — nature, climate,
    # scale and superlatives — and these are the catalogue's own words for
    # it that no theme named: homicides and battle deaths, armies and arms,
    # heat and drought, tree cover and aquaculture.
    "nature": ["forest", "species", "biodiversity", "land area", "marine",
               "protected area", "arable", "fish", "threatened",
               "mammal", "bird", "plant species", "aquaculture", "tree cover",
               "coastal", "precipitation"],
    "climate": ["co2", "emissions", "greenhouse", "methane", "particulate",
                "air pollution", "temperature",
                "pm2.5", "cooling degree", "heating degree", "drought",
                "flood", "disaster", "heat"],
    "crime": ["homicide", "battle-related", "battle related"],
    "military": ["military", "armed forces", "arms "],
}
# Indicator names carrying these tokens are analyst plumbing, not a story.
_BORING = re.compile(
    r"\b(gni|ppp|constant|current us\$|balance of payments|deflator|"
    r"official exchange|net oda|dec alt|bop|imf|iso |wb |estimate, |"
    r"modeled ilo|lower bound|upper bound|standard error|broad money|"
    r"claims on|domestic credit|quasi|lcu|dod|debt service|"
    # an index or a score is an analyst's construct, not a thing a scene
    # can draw: "Liner shipping connectivity index", "Disaster risk
    # reduction progress score" (2026-11-28, while widening the themes)
    r"index|score)\b", re.I)
# Indicator FAMILIES worth a curiosity channel (World Bank topic prefixes):
# people, health, education, environment, energy, agriculture/land, tech,
# infrastructure, tourism, labour. Everything monetary/fiscal is excluded on
# purpose — the doctrine says this is not a finance channel.
# SM. (migration, refugees) and SG. (gender) were missing while THEMES named
# "migration" and "refugee" — a theme whose every indicator the family filter
# dropped, i.e. a name looked up with a silent default. Added 2026-11-21.
_FAMILIES = ("SP.", "SH.", "SE.", "EN.", "EG.", "AG.", "ER.", "IT.", "IS.",
             "ST.", "SL.", "SN.", "EP.", "MS.", "SM.", "SG.",
             # 2026-11-28: crime (homicides, battle deaths) and ideas
             # (patents, journal articles) — THEMES named "patent" and
             # "scientific" for years while IP. was dropped here.
             "VC.", "IP.")
# A token in capitals is a catalogue code, not a word a voice can say:
# "Immunization, DPT", "Prevalence of HIV". CO2 has a digit and is spoken.
# So is a word glued to a digit — "Pol3", "Hib3", "HepB3" — which the
# first run of the widened well put in a TITLE on 2026-11-28 ("Pol3
# immunization Is 4.6x Higher Than In 1980"); a chemical formula (CO2,
# PM2.5, N2O, CH4) is the one kind a person says.
_ACRONYM = re.compile(r"\b[A-Z]{2,}\b|\b(?!(?:CO2|PM2|H2O|N2O|CH4|SO2|NO2|O3)\b)"
                      r"[A-Za-z]+\d+\b")

_YEAR_MIN = 1972


# --------------------------------------------------------------------------- #
# HTTP (best-effort: the forge never crashes a pipeline run)
# --------------------------------------------------------------------------- #
def _get(url: str, *, timeout: int = 40) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers=UA)
        return urllib.request.urlopen(req, timeout=timeout).read()
    except Exception as e:  # noqa: BLE001
        print(f"    [net] {type(e).__name__} {url[:90]}")
        return None


class Unreachable(Exception):
    """The World Bank gave NO ANSWER to judge — a timeout, a refusal, a
    gateway page that is not JSON. It says nothing about the series.

    Until 2026-11-28 this came back as None, the same None an empty or
    flat series returns, and the forge wrote the indicator down as
    UNUSABLE for good. `state/forge_used.json` held 96 of them on 11-28,
    among them life expectancy at birth, the fertility rate and primary
    enrollment — world series from 1972 that clear every shape test
    (fetched live that day: 58.8 -> 73.5 years, 4.55 -> 2.19 births,
    82 -> 102 percent). One timeout is visible in run 44873077455's log
    (`[net] TimeoutError ... SL.TLF.0714.ZS`); an HTML page from the
    edge was not even printed. The on-doctrine pool was 191; 90 used plus
    96 "unusable" left 6, and the forge printed "forged 0" for a week."""


RETRY_PAUSE_S = 2.0


def _get_json(url: str, **kw):
    """The answer as JSON. Raises Unreachable when there is nothing to
    judge; one retry after RETRY_PAUSE_S because a single dropped
    connection should not cost a whole run its candidates."""
    raw = _get(url, **kw)
    if raw is None:
        if RETRY_PAUSE_S > 0:
            time.sleep(RETRY_PAUSE_S)
        raw = _get(url, **kw)
    if raw is None:
        raise Unreachable(url)
    try:
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        print(f"    [net] unreadable answer (not JSON) {url[:90]}")
        raise Unreachable(url)


def _cached(name: str, loader):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / name
    if p.exists():
        try:
            return json.loads(p.read_text())
        except Exception:  # noqa: BLE001
            pass
    val = loader()
    if val:
        p.write_text(json.dumps(val))
    return val


# --------------------------------------------------------------------------- #
# Discovery — the live World Bank catalogue (this is why we don't run out)
# --------------------------------------------------------------------------- #
def wb_countries() -> dict:
    """iso3 -> name for REAL countries (aggregates like 'World' excluded)."""
    def load():
        out = {}
        for page in (1, 2):
            try:
                js = _get_json(f"{WB}/country?format=json&per_page=300&page={page}")
            except Unreachable:
                return {}            # no list is not a short list: the run stops
            if not js or len(js) < 2:
                break
            for c in js[1]:
                if (c.get("region") or {}).get("value") in (None, "Aggregates"):
                    continue
                out[c["id"]] = c["name"]
        return out
    return _cached("wb_countries.json", load) or {}


def wb_indicators() -> list[dict]:
    """Every indicator of every database in WB_SOURCES, straight from the
    live catalogue, each carrying the `source` it is fetched from. An id
    listed by several databases is kept once, from the first (WDI)."""
    def load():
        out, seen = [], set()
        for source in WB_SOURCES:
            page = 1
            while page <= 6:
                try:
                    js = _get_json(f"{WB}/indicator?source={source}&format=json"
                                   f"&per_page=500&page={page}")
                except Unreachable:
                    break            # this database is skipped this run
                if not js or len(js) < 2 or not js[1]:
                    break
                for i in js[1]:
                    if i.get("id") and i["id"] not in seen:
                        seen.add(i["id"])
                        out.append({"id": i["id"], "name": i.get("name", ""),
                                    "source": source})
                if page >= int(js[0].get("pages", 1)):
                    break
                page += 1
            # The run log says which databases ANSWERED and with how much
            # -- a source id that is wrong or down contributes nothing, and
            # that has to be visible, not a smaller "themes available".
            n = sum(1 for i in out if i["source"] == source)
            print(f"    [catalogue] {WB_SOURCES.get(source, source)}: "
                  f"{n} new indicator(s)")
        return out
    return _cached("wb_indicators_v3.json", load) or []


def _wb_q(spec: dict) -> str:
    """The `&source=` a non-WDI indicator needs on its data call (the API
    answers a WDI question by default and knows nothing else)."""
    source = int(spec.get("wb_source") or 2)
    return "" if source == 2 else f"&source={source}"


def _theme_of(name: str) -> str | None:
    """Whole-WORD match only — substring matching once themed 'Broad money' as
    'road' and put monetary plumbing on a nature channel."""
    low = f" {re.sub(r'[^a-z0-9 ]', ' ', name.lower())} "
    for theme, keys in THEMES.items():
        if any(f" {k} " in low or low.find(f" {k}") >= 0 and
               re.search(rf"\b{re.escape(k)}", low) for k in keys):
            return theme
    return None


def _split_unit(name: str) -> tuple[str, str]:
    """'Forest area (% of land area)' -> ('Forest area', '% of land area')."""
    m = re.match(r"^(.*?)\s*\(([^()]{2,40})\)\s*$", name.strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return name.strip(), ""


def _speakable(topic: str) -> str:
    """The World Bank names a measure 'Mortality rate, infant' and
    'Population, total'. A person says 'infant mortality rate' and 'total
    population'. One qualifier of at most two words after the comma is
    turned round; anything else keeps its comma and is refused by the
    caller. Until 2026-11-21 every comma was refused outright, which threw
    away most of the catalogue to catch 'Immunization, DPT' — whose real
    fault is the code, handled by `_ACRONYM`."""
    if topic.count(",") != 1:
        return topic
    head, tail = (p.strip() for p in topic.split(","))
    if not head or not tail or len(tail.split()) > 2:
        return topic
    if tail.lower().startswith("by "):
        # "Cause of death, by injury" would turn round into "by injury
        # cause of death"; the comma stays and the caller refuses it.
        return topic
    return f"{tail} {head[:1].lower()}{head[1:]}"


HOLD_STRIKES = 2     # a story held this often on its WORDS retires its data

#: What the brain has called each catalogue name it was asked about
#: (`subject_names`): {"names": {indicator id: {"name", "subject" | null,
#: "at"}}}. A refusal (null) is remembered too; a name is asked about once.
SUBJECTS = ROOT / "state" / "forge_subjects.json"
#: How many catalogue names one run asks the brain to name (one call).
NAME_BATCH = 40
#: A sub-split of a measurement is not a subject, whatever it is called:
#: the women's half, one age band, one wealth quintile, town or country.
#: Checked on the TOPIC (the catalogue name minus its unit), so "% of women
#: ages 20-24" in the unit does not refuse "Women who were first married by
#: age 18".
_SPLIT = re.compile(
    r"(?<![a-z0-9])(female|male|females|males|both sexes|ages? \d+|"
    r"\d{2}-\d{2}|\d+\+|q[1-5]|quintile|rural|urban|interpolated|"
    r"lower bound|upper bound|richest|poorest|resident|nonresident)(?![a-z])",
    re.I)
#: The base population a gender or health series is measured over, in its
#: unit: "(% of women ages 15-49)" is the whole, "(% of women ages 60-64)"
#: is one band of it -- a split, however it is named.
_WHOLE_BANDS = {"15-49", "15-64", "20-24", "15-24", "12-23", "25+", "15+", "18+"}


def _band_split(unit: str) -> bool:
    """An age band in the UNIT that is not one of the standard bases."""
    for band in re.findall(r"\d{2}-\d{2}|\d+\+", unit or ""):
        if band not in _WHOLE_BANDS:
            return True
    return False
#: Indicators a run draws at most; each costs up to five World Bank calls
#: (`fetch_story`), and a posting run has a render to get to.
MAX_TRIES = 40


def candidates(used: set[str], limit: int = 90, *,
               offset: int = 0) -> dict[str, list[dict]]:
    """Theme -> unused, on-doctrine indicator specs, newest catalogue first.

    `offset` moves the rotation on when nothing was used — a run whose
    every story was HELD would otherwise redraw the identical set."""
    by_theme: dict[str, list[dict]] = {}
    unnamed: list[tuple[str, dict]] = []
    for ind in wb_indicators():
        iid, name = ind["id"], ind["name"]
        if iid in used or _BORING.search(name):
            continue
        if not iid.startswith(_FAMILIES):
            continue
        theme = _theme_of(name)
        if not theme:
            continue
        topic, unit = _split_unit(name)
        topic = _speakable(topic)
        if not topic or re.match(r"^(male|female)\b", topic, re.I):
            continue
        # WATCHABLE SUBJECT ONLY. An indicator can be perfectly real and still
        # be unspeakable on a Short: "Male primary school age children
        # out-of-school" and "Immunization, DPT" are catalogue entries, not
        # topics. A short, ungendered subject with no catalogue code is its
        # own topic. Until 2026-12-02 everything else was REFUSED here, and
        # measured against the live catalogue that left 228 on-doctrine
        # indicators in all, 225 of them spent -- while "Land area where
        # elevation is below 5 meters", "Access to clean fuels and
        # technologies for cooking" and "International tourism, number of
        # arrivals" sat refused for being seven words, or a comma. The
        # catalogue's name is the analyst's; the SUBJECT a person says is the
        # brain's to write (`subject_names`), like every other word on this
        # channel. A sub-split (the female half, one age band, one quintile)
        # is refused before any brain sees it.
        spoken = not (len(topic.split()) > 5 or "," in topic
                      or _ACRONYM.search(topic) or len(name) > 95)
        if not spoken and (_SPLIT.search(topic) or _band_split(unit)):
            continue
        spec = {"src": "wb", "id": iid, "topic": topic, "unit": unit,
                "wb_source": int(ind.get("source") or 2)}
        if not spoken:
            spec["catalogue_name"] = name
            unnamed.append((theme, spec))
            continue
        by_theme.setdefault(theme, []).append(spec)
    if unnamed:
        named = subject_names([s for _, s in unnamed])
        for theme, spec in unnamed:
            subject = named.get(spec["id"])
            if subject:                       # None: refused; missing: waits
                spec["topic"] = subject
                by_theme.setdefault(theme, []).append(spec)
    # deterministic rotation so successive runs draw DIFFERENT indicators
    off = len(used) + offset
    for theme, lst in by_theme.items():
        lst.sort(key=lambda d: d["id"])
        k = off % max(1, len(lst))
        by_theme[theme] = (lst[k:] + lst[:k])[:limit]
    return by_theme


def _load_subjects() -> dict:
    try:
        got = json.loads(SUBJECTS.read_text())
    except Exception:  # noqa: BLE001
        got = {}
    if not isinstance(got, dict) or not isinstance(got.get("names"), dict):
        got = {"names": {}}
    return got


def _save_subjects(rec: dict) -> None:
    SUBJECTS.parent.mkdir(parents=True, exist_ok=True)
    from shared.fsutil import write_json_if_changed
    write_json_if_changed(SUBJECTS, {"names": dict(sorted(rec["names"].items())),
                                     "updated": TODAY})


def clean_subject(answer, catalogue_name: str) -> tuple[str, str | None]:
    """What the brain called a measurement, checked.

    Returns ("ok", subject), ("refused", None) for a null, or ("invalid",
    None) for an answer that is not a subject this channel can put on
    screen: over `rewrite_mailbox.MAX_TOPIC_WORDS` words (it is an
    on-screen label), a comma or a colon, a catalogue code, or a name that
    shares no word with the catalogue's own -- the number is the source's,
    so the subject has to be the source's measurement, not a brain's idea
    of a nearby one ("Beach erosion" is not "Land area where elevation is
    below 5 meters"). Invalid is not remembered: it is asked again."""
    from shared import rewrite_mailbox as rw
    if answer is None:
        return "refused", None
    subject = re.sub(r"\s+", " ", str(answer)).strip(" .")
    if not subject or len(subject.split()) > int(rw.MAX_TOPIC_WORDS):
        return "invalid", None
    if re.search(r"[,:;()\[\]{}\"/]", subject) or _ACRONYM.search(subject):
        return "invalid", None
    words = {w[:4] for w in re.findall(r"[a-z]{4,}", subject.lower())}
    theirs = {w[:4] for w in re.findall(r"[a-z]{4,}", catalogue_name.lower())}
    if not words & theirs:
        return "invalid", None
    return "ok", subject[:1].upper() + subject[1:]


def _ask_subjects(specs: list[dict]) -> dict | None:
    """ONE call for a batch of catalogue names: {id: subject | null}. None
    when no brain answered (the headless CLI first, the API chain after,
    like `_brain_words`)."""
    from shared import rewrite_mailbox as rw
    sysmsg = (
        "You name measurements for the on-screen label of a data Short. For "
        "each World Bank indicator name below, write the plain spoken SUBJECT "
        "a person would say -- what is being counted, not its unit -- in at "
        f"most {int(rw.MAX_TOPIC_WORDS)} words, no commas, no codes or "
        "acronyms, keeping the measurement's exact meaning ('Land area where "
        "elevation is below 5 meters' -> 'Land below 5 metres'; 'International "
        "tourism, number of arrivals' -> 'Tourist arrivals'). Answer null for "
        "a line that is analyst plumbing or a sub-measurement nobody would "
        "watch a Short about. Return STRICT JSON: {\"<id>\": \"<subject>\" or "
        "null, ...} with every id answered and nothing else.")
    user = "\n".join(f"{s['id']}: {s['catalogue_name']}" for s in specs)
    out = _claude_words(sysmsg, user)
    if not isinstance(out, dict) or not out:
        try:
            from shared.script_generator import _call_llm, _strip_fence
            raw = _strip_fence(_call_llm(sysmsg, user))
            m = re.search(r"\{.*\}", raw, re.S)
            out = one_object(m.group(0)) if m else None
        except Exception as e:  # noqa: BLE001
            print(f"    [subjects] no brain answered ({str(e)[:60]})")
            return None
    return out if isinstance(out, dict) else None


def subject_names(specs: list[dict]) -> dict[str, str | None]:
    """The brain's subject for each catalogue name it has been asked about:
    id -> subject, id -> None when it refused, and no entry for a name no
    brain has answered yet (it waits; nothing is remembered). Remembered in
    `SUBJECTS` by catalogue name, so a name is asked about once; at most
    `NAME_BATCH` new names a run, one call."""
    rec = _load_subjects()
    names = rec["names"]
    out: dict[str, str | None] = {}
    ask: list[dict] = []
    for s in specs:
        kept = names.get(s["id"])
        if isinstance(kept, dict) and kept.get("name") == s["catalogue_name"]:
            out[s["id"]] = kept.get("subject")
        else:
            ask.append(s)
    ask = sorted(ask, key=lambda s: s["id"])[:NAME_BATCH]
    if not ask:
        return out
    answers = _ask_subjects(ask)
    if answers is None:
        print(f"    [subjects] {len(ask)} catalogue name(s) wait for a brain "
              "to name them")
        return out
    named = refused = invalid = 0
    for s in ask:
        if s["id"] not in answers:
            continue                       # skipped: asked again next run
        state, subject = clean_subject(answers[s["id"]], s["catalogue_name"])
        if state == "invalid":
            invalid += 1
            continue                       # not a subject; asked again
        names[s["id"]] = {"name": s["catalogue_name"], "subject": subject,
                          "at": TODAY}
        out[s["id"]] = subject
        if subject:
            named += 1
            print(f"    [subjects] {s['id']}: {s['catalogue_name'][:60]!r} "
                  f"-> {subject!r}")
        else:
            refused += 1
    print(f"    [subjects] brain named {named} of {len(ask)} catalogue "
          f"name(s), refused {refused}, {invalid} answer(s) were not a subject")
    if named or refused:
        _save_subjects(rec)
    return out


# --------------------------------------------------------------------------- #
# Fetch — real numbers, real provenance
# --------------------------------------------------------------------------- #
def _round(v: float) -> float:
    a = abs(v)
    if a >= 1000:
        return round(v)
    if a >= 10:
        return round(v, 1)
    return round(v, 2)


def fetch_trend(spec: dict, *, geo: str = "WLD", place: str = "World") -> dict | None:
    """Time series for one indicator at one PLACE: the world by default, or a
    country by its iso3 code (the leader, or home)."""
    js = _get_json(f"{WB}/country/{geo}/indicator/{spec['id']}"
                   f"?format=json&per_page=200&date={_YEAR_MIN}:2026"
                   + _wb_q(spec))
    if not js or len(js) < 2 or not js[1]:
        return None
    rows = [(int(r["date"]), float(r["value"]))
            for r in js[1] if r.get("value") is not None]
    rows = sorted(rows)
    if len(rows) < 6:
        return None
    # 6 evenly spaced points across the covered span (first and last always in)
    idx = [round(i * (len(rows) - 1) / 5) for i in range(6)]
    pts = [{"label": str(rows[i][0]), "value": _round(rows[i][1]),
            "period": str(rows[i][0])} for i in sorted(set(idx))]
    if len({p["value"] for p in pts}) < 3:
        return None
    lo, hi = min(p["value"] for p in pts), max(p["value"] for p in pts)
    if lo == 0 or abs(hi - lo) / max(abs(lo), 1e-9) < 0.15:
        return None                      # a flat line is not a story
    return _dataset(spec, pts, "trend", place,
                    f"{pts[0]['label']}-{pts[-1]['label']}",
                    code=None if geo == "WLD" else geo)


def fetch_rank(spec: dict, countries: dict, *, least: bool = False) -> dict | None:
    """Top-5 countries on one indicator, most recent value each — or, with
    `least`, the five with the smallest value (who is left behind)."""
    js = _get_json(f"{WB}/country/all/indicator/{spec['id']}"
                   f"?format=json&per_page=400&mrnev=1" + _wb_q(spec))
    if not js or len(js) < 2 or not js[1]:
        return None
    rows = []
    years = []
    for r in js[1]:
        iso = r.get("countryiso3code")
        if iso not in countries or r.get("value") is None:
            continue
        try:
            rows.append((countries[iso], float(r["value"]), iso))
            years.append(str(r.get("date", "")))
        except (TypeError, ValueError):
            continue
    if len(rows) < 12:
        return None
    rows.sort(key=lambda t: t[1], reverse=not least)
    top = rows[:5]
    # A ZERO IN THE TAIL IS AN ABSENCE, NOT A SPREAD.
    #
    # This guard exists to refuse a flat ranking — five identical bars, no
    # "whoa" — and its own divide-by-zero guard INVERTED it. With `top[-1]`
    # at 0.0 the denominator falls back to 1e-9 and the ratio comes out at
    # 8.6e10, so the flattest possible data scored as the most spectacular
    # finding in the catalogue. The forge preferentially picks high spread, so
    # it did not merely allow this shape, it hunted for it.
    #
    # It shipped on 2026-09-09 as `oil-rich-algeria-runs-on-0-fossil-fuels-at-
    # home`: "Top 5 countries" on fossil fuel energy consumption, reading
    # Kosovo 86.1, then Albania, Algeria, Angola and Antigua at 0.0 — the
    # first four countries ALPHABETICALLY, which is what a tie among absent
    # values sorts to. Algeria does not run on 0% fossil fuels. The World Bank
    # has no row for it, and the title of the video was the missing number.
    #
    # In a ranking ordered by value, a 0 inside the top five means fewer than
    # five entities have a value at all. That is never a finding. The five
    # with the LEAST are held to the same bar: every value real and above
    # zero, and the five a real spread apart.
    lead, tail = max(v for _, v, _ in top), min(abs(v) for _, v, _ in top)
    if lead <= 0 or tail <= 0:
        return None
    if lead / tail < 2.0:
        return None      # no spread -> five identical bars, and no "whoa"
    pts = [{"label": n, "value": _round(v)} for n, v, _ in top]
    yr = max((y for y in years if y), default="")
    ds = _dataset(spec, pts, "rank",
                  "Bottom 5 countries" if least else "Top 5 countries", yr,
                  code="least" if least else None)
    # Who they are, for the story's next view (private: never written out).
    ds["_leaders"] = [(iso, n) for n, _, iso in top]
    return ds


#: Where the viewer lives. The story's yardstick view — what normal is, at
#: home — is this country's own series, skipped when it is the leader.
HOME = ("USA", "United States")


def fetch_story(spec: dict, countries: dict) -> list[dict]:
    """ONE indicator, seen from several places, in story order:

      1. the world's trend            (the move)
      2. the five countries that lead (who is doing it)
      3. the leader's own trend       (how it got there)
      4. home, the viewer's country   (where you stand — the yardstick)
      5. the five with the least      (who is left behind)

    Every beat is about the headline's subject BY CONSTRUCTION, so the
    publish gate's thesis judge has a chain to read — beat 2 happens because
    of beat 1, beat 3 explains beat 2, beat 4 turns against it — instead of
    "and another fact". A theme anthology could never give it one: the
    posting run of 2026-11-29 held `united-states-beats-everyone-on-military-
    expenditure` (secondary enrolment, military spending, fertility, old-age
    dependency) and every other forged story on exactly that.

    Views that are not a story (flat, thin, no spread) are left out; an
    indicator whose world trend and ranking are BOTH nothing is nothing, and
    costs no further call. Any view the World Bank does not answer raises
    `Unreachable` — no answer is not a verdict, the indicator is asked again
    next run. The caller keeps the first `BEATS` of what came back and
    needs `MIN_BEATS` of them."""
    world = fetch_trend(spec)
    rank = fetch_rank(spec, countries)
    if not world and not rank:
        return []
    dss = [d for d in (world, rank) if d]
    leader = (rank or {}).get("_leaders") or [None]
    leader = leader[0]
    if leader and leader[0] != HOME[0]:
        d = fetch_trend(spec, geo=leader[0], place=leader[1])
        if d:
            dss.append(d)
    home = fetch_trend(spec, geo=HOME[0], place=HOME[1])
    if home:
        dss.append(home)
    if rank:
        least = fetch_rank(spec, countries, least=True)
        if least:
            dss.append(least)
    return dss


def _dataset(spec: dict, points: list, itype: str, geo: str, cover: str,
             *, code: str | None = None) -> dict:
    src = dict(WB_SOURCE) if spec["src"] == "wb" else dict(spec["source"])
    src["access_date"] = TODAY
    if spec["src"] == "wb":
        src["url"] = f"https://data.worldbank.org/indicator/{spec['id']}"
        src["name"] = spec["topic"]
    # The world trend and the top-5 ranking keep the keys they have always
    # had; a further view of the same indicator carries where it looks.
    key = _snake(f"{spec['id']}_{itype}" + (f"_{code}" if code else ""))
    return {"key": key,
            "title": spec["topic"][:1].upper() + spec["topic"][1:],
            "unit": spec.get("unit", ""),
            "geography": geo,
            "time_coverage": cover,
            "insight_type": itype,
            "source": src,
            "notes": f"Fetched live from {src['publisher']} on {TODAY}. "
                     f"Values are the publisher's, unmodified.",
            "points": points,
            "_indicator": spec["id"]}


def _snake(s: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s.lower())).strip("_")


def _slugify(s: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-")[:60]


# --------------------------------------------------------------------------- #
# Compose — the LLM writes WORDS around numbers it may not touch
# --------------------------------------------------------------------------- #
def _fmt(v: float) -> str:
    if abs(v) >= 1_000_000:
        return f"{v/1_000_000:.1f} million"
    if abs(v) >= 1000:
        return f"{v:,.0f}"
    return f"{v:g}"


def _move_words(x: float) -> str:
    """A change said in WORDS around the one number that matters (operator,
    2026-10-09: "it nearly doubled", never "from 3,300 to 4,900")."""
    if x >= 3.5:
        return "more than tripled"
    if x >= 1.9:
        return "roughly doubled"
    if x >= 1.4:
        return "up by about half"
    if x >= 1.15:
        return "up"
    if x <= 0.5:
        return "down by more than half"
    if x <= 0.87:
        return "down"
    return "barely moved"


def _say(ds: dict) -> str:
    """The filler a beat gets when the brain left its `say` blank. ONE number
    (`shared/narration.MAX_NUMBERS`): the draft is judged whole by the
    publish gate, and a filler that read two numbers was a `not_current`
    hold waiting to happen — five forged stories sat on exactly that for
    every run of 2026-11-28/29 ("beat 1 reads off 5 numbers")."""
    p, u = ds["points"], (ds["unit"] or "").strip()
    # a unit with a digit in it ("per 1,000 people") is read as a second
    # number by `narration.problems`, so the line says the value alone
    u = f" {u}" if u and len(u) < 22 and not re.search(r"\d", u) else ""
    if ds["insight_type"] == "trend":
        a, b = p[0], p[-1]
        if a["value"] and b["value"]:
            x = b["value"] / a["value"]
            # inside the pace budget (shared/pacing.py): one sentence, one
            # number, the move in words
            return (f"By {b['label']} it was {_fmt(b['value'])}{u}, "
                    f"{_move_words(x)} since {a['label']}.")
    if str(ds.get("geography", "")).startswith("Bottom"):
        return (f"{p[0]['label']} has the least, {_fmt(p[0]['value'])}{u}, "
                f"with {p[-1]['label']} not far above.")
    return (f"{p[0]['label']} leads at {_fmt(p[0]['value'])}{u}, far ahead "
            f"of {p[-1]['label']}.")


class NoBrain(Exception):
    """No brain answered for the WORDS. Like `Unreachable`, it is not a
    verdict: the data is not spent, nothing is struck, the next run asks
    again. Until 2026-11-30 this fell to `_fallback_words`, a deterministic
    template — "Pol3 immunization Is 4.6x Higher Than In 1980" over beats
    that read two numbers each — and the forge BANKED it: five such stories
    were held `not_current` on every run of 11-28/29 and the retell skipped
    them as gate-held. A story no brain wrote is not supply."""


def _claude_words(sysmsg: str, user: str) -> dict | None:
    """The HEADLESS BRAIN (claude CLI on CLAUDE_CODE_OAUTH_TOKEN) — the same
    credential the showrunner judges on. The free-tier API keys 429 in CI,
    which is how a whole run shipped deterministic fallback titles like
    'Congo, Dem. Rep. Beats Everyone On Male primary school age children
    out-of-school'. This path is the reliable one; the API keys stay as
    backup below it."""
    import shutil
    import subprocess
    if not shutil.which("claude") or not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return None
    try:
        proc = subprocess.run(
            ["claude", "-p", f"{sysmsg}\n\n{user}", "--model",
             os.environ.get("FORGE_MODEL", "sonnet"),
             "--output-format", "text"],
            capture_output=True, text=True, timeout=180)
        if proc.returncode != 0:
            return None
        m = re.search(r"\{.*\}", proc.stdout or "", re.S)
        return one_object(m.group(0)) if m else None
    except Exception:  # noqa: BLE001
        return None


def _hook_doctrine() -> str:
    try:
        from shared import hook_doctrine as _hd
        return _hd.DOCTRINE
    except Exception:  # noqa: BLE001
        return "The hook is one spoken line that makes scrolling stop."


# One doctrine for every hook, new or re-hooked (shared/hook_doctrine.py).
_HOOK_DOCTRINE = _hook_doctrine()


from shared import pacing as _pace  # noqa: E402 — the beat budget, from the registry
from shared import narration as _narration  # noqa: E402 — a story, not a readout

#: How many beats a forged story gets, by stable hash (see HOW MANY BEATS
#: below), and the fewest it may have: the registry's `pacing.min_beats`,
#: which the editorial gate also holds a story to.
BEATS = (4, 4, 4, 5)
MIN_BEATS = int(_pace.budget().get("min_beats") or 3)


def _brain_words(dss: list[dict], reject_note: str | None = None,
                 idea: dict | None = None) -> dict | None:
    brief = []
    for d in dss:
        pts = ", ".join(f"{p['label']}={p['value']}" for p in d["points"])
        brief.append(f"- {d['title']} ({d['unit'] or 'units'}), "
                     f"{d['insight_type']}, {d['geography']}: {pts}")
    # These are the EXACT criteria the adversarial publish-time judge applies
    # (scripts/editorial_gate.premise_ok). Writing to a softer bar is why the
    # forge kept banking stories that passed here and were held at publish:
    # "India's 153,868,700 hectares beat America's farmland" is a geography
    # comparison, not a reversal, and the judge said so.
    sysmsg = (
        "You write YouTube Shorts data explainers. HARD RULE: every number you "
        "write must appear VERBATIM in the data given to you — you may never "
        "invent, round differently, or extrapolate a number. Say it in the "
        "UNIT the data gives, never converted to another: 54,077 Mt CO2e is "
        "'fifty-four thousand megatonnes', not '54 billion tonnes' — the "
        "picture shows the data's own figure, and a converted one cannot be "
        "on screen when it is spoken. Your job is the WORDS.\n"
        "The TITLE must be a CONCRETE premise: it names the subject plainly "
        "and reverses a specific expectation the viewer already holds -- a "
        "surprise, a threat, a contradiction or a scale they can picture. "
        "It needs no number; the beats carry the numbers. A ruthless editor "
        "will REJECT it otherwise. Automatic rejects:\n"
        "  - a bare noun phrase ('Forest Area By Country')\n"
        "  - a league table or geography comparison ('India Beats America On "
        "Farmland', 'Russia Has The Most Forest') — being biggest is not "
        "surprising\n"
        "  - a fact with no belief attached to it\n"
        "What passes: the viewer believes X, the data says NOT-X ('Landlines "
        "Fell Below Their 1993 Level', 'Cow Burps Are Cooking The Planet'). "
        "Ask yourself what the viewer would have guessed, then write the "
        "title that corrects them.\n"
        "THE STORY IS ONE ARC, not a row of facts: the hook makes a promise, "
        "each beat happens BECAUSE of the one before it or turns AGAINST it, "
        "and the closing pays off the promise and says why the viewer should "
        "care. The datasets are VIEWS OF ONE MEASUREMENT, in story order -- "
        "the world's move, who leads, how the leader got there, where the "
        "viewer's own country stands, who is left behind -- so write the "
        "beats as that chain: the ranking happens because of the world's "
        "move, the leader's climb explains the ranking, home turns against "
        "it. The comment question is optional: leave it \"\" unless a real "
        "question follows naturally from the payoff.\n"
        "\n" + _HOOK_DOCTRINE)
    kit = ("  object      — a drawable SUBJECT cut-out sized by its value. "
           "region 'ground-row' for a row of 2-5 of them. needs subject + "
           "data.value_from ('item:0','item:1',... or 'star').\n"
           "  stack       — N copies of a subject stacked to show a magnitude. "
           "needs subject + data.value_from + data.per_value.\n"
           "  fill_object — a subject silhouette filled bottom-up to a share. "
           "needs subject + data.value_from.\n"
           "  timeline_axis / orbit_group — region 'full', for time or "
           "distances.\n"
           # THE OFFLINE FORMS. These need no generated imagery — they draw
           # from the icon library or from primitives — so they always render,
           # in a fraction of a second, and cost nothing if the image provider
           # is down. They were added to the kit and NOT to this prompt, which
           # meant the brain could not compose with the only elements that
           # reliably work.
           "  unit_figures — N copies of one icon in a block; COUNTING them is "
           "the number ('22 houses, each $20K'). USE VERY SPARINGLY: at most "
           "ONE unit_figures OR dot_field in the whole story, and only when "
           "counting copies is the point - a field of one thing repeated is "
           "not a picture of the subject. needs subject + "
           "data.value_from + data.per_value (a rough guess; it is rescaled "
           "to a round unit).\n"
           "  balance     — two values on a set of scales, heavier side down. "
           "The clearest way to say 'this one is bigger' without an axis. "
           "needs data.value_from AND data.vs_from, naming two DIFFERENT "
           "items.\n"
           "  dot_field   — a share of a population as 'k in n' figures, some "
           "lit. ONLY for a percentage that is a share of something you could "
           "count out (prevalence, ownership, turnout). NEVER for an interest "
           "rate, a growth rate or a yield — those are not a proportion of "
           "anything. needs subject + data.value_from.\n"
           "  race_track  — 3-8 items as a RACE: rank becomes position and the "
           "gap between them becomes literal distance. Every runner is Data. "
           "region 'full', no other fields — it reads the whole insight. Two "
           "items is a duel (use balance), one is not a race.\n"
           # THE TIME MACHINES. Each reads the whole insight and takes no
           # parameters — the relationship decides them, so there is nothing
           # left for the writer to choose but WHICH.
           "  staircase   — a rising series as steps Data CLIMBS. Progress "
           "becomes height. region 'full'. Use when the numbers go up.\n"
           "  elevator    — a falling series as a lift descending past "
           "labelled floors. The value is a floor. region 'full'. Use when "
           "the numbers go down.\n"
           "  burden      — a cost as WEIGHT: a slab stack he holds over his "
           "head, growing until he buckles. region 'full'. Use for money "
           "going up, where the point is what it costs someone.\n"
           "  gauge       — a rate as a NEEDLE sweeping toward a red zone. "
           "region 'full'. Use for a speed or a per-unit figure, not a "
           "quantity.\n"
           "  skyline     — one item dwarfing the rest as a TOWER, with Data "
           "tiny at its foot so the height has a human unit. region 'full'. "
           "Use when one number is several times every other.\n"
           "  tower       — an accumulated total as a stack of blocks, Data on "
           "top, with a legend saying what one block is worth. region 'full'.\n"
           "  hurdle      — a value against a LINE it has to clear (the "
           "insight's baseline: a national average, a target, a record). "
           "region 'full'. Only when a baseline exists.\n"
           "  funnel      — named STAGES each smaller than the last, narrowing, "
           "with the share that survives to the end. region 'full'. Only for "
           "real stages — five cities sorted by size are a ranking, not a "
           "funnel.\n"
           "  conveyor    — a count PER UNIT OF TIME as things arriving on a "
           "belt. region 'full'. Only when the number really is a rate of "
           "arrival (per day, per year), never a total.\n"
           "  pipes       — one flow splitting, each branch as wide as its "
           "share. region 'full'. Only for a real composition, where the parts "
           "make up the whole.\n"
           "  spotlight   — the RANGE a number moved in, claiming no "
           "direction. region 'full'. For a series that zig-zags: every other "
           "machine asserts a direction and a swinging series has none.\n"
           "  road        — a series that BARELY MOVED, as a flat road Data "
           "cruises. region 'full'. Use when the story is that nothing "
           "changed — a flat line makes that look like nothing happened.\n"
           "  tape         — the SIZE of a change, as a measuring tape pulled "
           "between a then and a now. region 'full'.\n"
           "  bridge      — how far SHORT of a line it falls, as a bridge that "
           "does not reach. region 'full'. Needs a baseline.\n"
           "  centre      — items lined up shortest to tallest with Data "
           "walking to the middle one. region 'full'. For an average or a "
           "median, acted out rather than asserted.\n"
           "  coaster     — a zig-zag series as a rollercoaster track Data "
           "rides. region 'full'. Like the spotlight it claims no direction.\n"
           "  thermometer — a value climbing toward a limit, with the red zone "
           "shown. region 'full'. Use when the point is that it is getting "
           "CLOSE, not whether it cleared.\n"
           "  wheel       — a REPEATING series as a ferris wheel turning, one "
           "car per point. region 'full'. Only when the movement genuinely "
           "recurs — a crash and a recovery is not a season.\n"
           "  darts       — values on a dartboard, tight or scattered, for "
           "when the finding is that they are all nearly the SAME. region "
           "'full'. A sorted bar chart hides exactly this.\n"
           "  queue       — a backlog as a line of people growing behind Data. "
           "region 'full'. For a rising number of things WAITING, which is a "
           "different feeling from a rising number.\n"
           # THE FLOW MACHINES. Each is a different CLAIM about the same
           # numbers, so the words decide them: parts of a whole is a pipe
           # split, where it WENT is a sorter, what is LEFT is a leaky bucket.
           "  bottleneck  — stages as a pipe that PINCHES at the one step "
           "doing the damage, marked 'here'. region 'full'. Use when a single "
           "stage is the problem; a funnel says they leak away all the way "
           "down, this names the culprit.\n"
           "  leaky       — a bucket with a hole: how many were kept out of "
           "how many started, with the rest running out. region 'full'. For "
           "RETENTION — enrolled vs finished, signed up vs still there.\n"
           "  inout       — two pipes, one filling and one draining a tank, "
           "and the LEVEL is the consequence. region 'full'. For an income "
           "against an outgoing, an intake against a discharge. Only when the "
           "two numbers really are a flow in and a flow out.\n"
           "  sorter      — one stream arriving and dropped into labelled "
           "bins, each as full as its share. region 'full'. For where "
           "something WENT (spending by department, waste by destination) — a "
           "decision somebody made, not what a thing is made of.\n"
           "  chain       — named steps as chain links, thickness by value, "
           "the weakest drawn as a thread and marked 'it breaks here'. region "
           "'full'. For a dependency where every step must hold and the worst "
           "one sets the pace.\n"
           # THE UNCERTAINTY MACHINES. All four are the same numbers as
           # something else and a different CLAIM, so only use one when the
           # claim really is that: a chance is not a share, a projection is
           # not a measurement.
           "  spinner     — a CHANCE as a wheel with one slice lit, spinning. "
           "region 'full'. For the probability of one event ('a 23% chance'), "
           "NEVER for a share of a population — that is dot_field. It never "
           "lands, because landing would show an outcome nobody measured.\n"
           "  doors       — the same chance told long: a wall of n doors "
           "opened one at a time, all empty but one. region 'full'. Only for "
           "a genuine '1 in n' with n up to 50.\n"
           "  fan         — measured points solid, then a widening cone to a "
           "PROJECTED point, with the line where the data stops drawn and "
           "labelled. region 'full'. Only when the last point really is a "
           "projection dated well past the measured ones.\n"
           "  gears       — two meshed gears turning together, sized by their "
           "values. region 'full'. For two quantities that MOVE TOGETHER. Say "
           "'move together', never 'drives': it is a correlation.\n"
           "  slider      — one track, two ends, one handle: every unit of "
           "one is a unit of the other you did not get. region 'full'. For a "
           "real trade-off, not for any two numbers.\n"
           # PHYSICAL COMPARISONS. Each needs the claim to say so — every one
           # of them is a plain ranking by the numbers alone.
           "  density     — the SAME square twice, packed differently. region "
           "'full'. For a per-square-km / per-acre figure. The box never "
           "changes size: only the crowd inside it does.\n"
           "  nest        — the small thing tiled inside the big thing until "
           "it fills it, with the count. region 'full'. For 'X times bigger', "
           "when the ratio is between about 2 and 150.\n"
           "  hole        — the subject itself with the piece that was LOST "
           "cracking off it and falling away, the loss written in the gap. "
           "region 'full'. For a cut between two numbers ('from 45M to "
           "34M'), when the words say cut/drop/shrink.\n"
           "  copies      — the subject counted out: one THEN, and copies "
           "of it until it is NOW (2.2 = two and a sliver). region 'full'. "
           "For 'doubled' / 'three times', a ratio between 1.5 and 5.\n"
           "  chairs      — more people than seats, with the ones left "
           "standing. region 'full'. For a shortage: applicants per opening, "
           "families per home.\n"
           "  hourglass   — a LENGTH OF TIME as sand, one glass per item, the "
           "pile left at the bottom being the number. region 'full'. Only "
           "when the unit really is time.\n"
           "  trophies    — a tally where the objects are the point: one cup, "
           "one title. region 'full'. For titles / medals / championships, up "
           "to about 30.\n"
           "  basket      — what the same money actually BUYS, as two baskets "
           "filled from one note. region 'full'. For cost of living and "
           "purchasing power, where the price is not the story.\n"
           "  caption     — a short text line (needs text).")
    user = ("DATA (the only numbers you may use):\n" + "\n".join(brief) +
            "\n\nEach scene must DEMONSTRATE its number with a drawable "
            "object, not label it: a chart build with a caption is an "
            "automatic reject. Pick a concrete, everyday subject that stands "
            "for the quantity (rural population -> a house; fish catch -> a "
            "fish; health spending -> a pill bottle) and let its size, count "
            "or fill carry the value.\n\nELEMENT KIT:\n" + kit +
            "\n\nReturn STRICT JSON: {\"title\":str,\"hook\":str,"
            "\"closing\":str,\"question\":str (may be \"\"),\"hashtags\":[str],"
            "\"says\":[str],\"scenes\":[{\"title\":true,\"elements\":"
            "[{...}]}]} where says AND scenes each have exactly "
            f"{len(dss)} entries, one per dataset in order. Each say tells "
            "that dataset's part of the story with ONE of its actual "
            "numbers, in spoken English.\n\n"
            + _pace.rule() + "\n\n" + _narration.DOCTRINE + "\n"
            "SAY THE NUMBER THE PICTURE SHOWS. Each say line is spoken OVER "
            "its own beat's chart, so the LOUDEST number in it must be one "
            "that chart can show: a value from that dataset, a difference "
            "between two of them, a percentage change, or a share of the "
            "total. Do NOT convert a rate into a headcount or a price — "
            "\"34 percent, 2.6 billion people\" over a chart of percentages "
            "makes the viewer hunt for a number that is not on screen. Say "
            "\"34 percent, up from 22\" instead.")
    if idea:
        from shared import story_brief as _sb
        user = _sb.brief_for_writer(idea) + "\n\n" + user
    if reject_note:
        user += ("\n\nYour previous title was REJECTED by the editor for this "
                 f"reason — fix exactly this:\n{reject_note}")
    out = _claude_words(sysmsg, user)
    if out and out.get("title") and out.get("hook"):
        return out
    try:
        from shared.script_generator import _call_llm, _strip_fence
        raw = _strip_fence(_call_llm(sysmsg, user))
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            # Run 44873077455 printed "[brain] unavailable ('NoneType' object
            # has no attribute 'group')" for this — a brain that ANSWERED,
            # in prose, read as a brain that was down.
            print(f"    [brain] answered with no JSON object — deterministic "
                  f"words ({(raw or '')[:60]!r})")
            return None
        out = one_object(m.group(0))
        if not out.get("title") or not out.get("hook"):
            return None
        return out
    except Exception as e:  # noqa: BLE001
        print(f"    [brain] unavailable ({str(e)[:60]}) — deterministic words")
        return None


# NO authored viz. Hardcoding a kind per insight_type fought the viz director
# and lost: a forced 'pictorial_race' fell back to a static 'pictograph' and
# the scene measured 0.8 effective fps. Leaving viz unset lets the director
# best-fit the depiction by SHAPE and couple Data to it mechanically — the
# path the benchmark suite actually validates.


def _digest(dss: list[dict]) -> str:
    """The datasets as the brief-writer reads them: title, unit, shape,
    place, points — the same lines the word-writer is given."""
    return "\n".join(
        f"- {d['title']} ({d['unit'] or 'units'}), {d['insight_type']}, "
        f"{d['geography']}: "
        + ", ".join(f"{p['label']}={p['value']}" for p in d["points"])
        for d in dss)


#: What a view is called on screen, after the subject ("Life expectancy:
#: top five"). A country keeps its name.
_PLACE_LABEL = {"World": "worldwide", "Top 5 countries": "top five",
                "Bottom 5 countries": "bottom five"}


def _topic(ds: dict) -> str:
    """The beat's ON-SCREEN label: the subject's first words, then where this
    view looks — within `rewrite_mailbox.MAX_TOPIC_WORDS` for a one-word
    place, and different on every beat (five beats all labelled "Life
    expectancy at birth" told the viewer nothing). The subject stays in it
    so the thesis floor has its keyword bridge with no brain."""
    from shared import rewrite_mailbox as rw
    place = str(ds.get("geography") or "").strip()
    place = _PLACE_LABEL.get(place, place)
    room = max(1, int(rw.MAX_TOPIC_WORDS) - max(1, len(place.split())))
    head = str(ds.get("title") or "").split()[:room]
    while len(head) > 1 and head[-1].lower() in _TRAILING:
        head.pop()                   # "Life expectancy at" -> "Life expectancy"
    subject = " ".join(head)
    return f"{subject}: {place}"[:40] if place else str(ds.get("title") or "")[:40]


#: A label never ends on one of these.
_TRAILING = {"at", "of", "in", "per", "by", "the", "and", "for", "to", "on",
             "with", "from"}


def _assemble(words: dict, dss: list[dict], used_slugs: set[str]) -> dict:
    """The story as the queue will hold it, from the brain's words and the
    datasets in hand (`_datasets`, private, so the publish gate can read
    them before they are written)."""
    title = str(words.get("title", "")).strip()
    slug = _slugify(title)
    if not slug or slug in used_slugs:
        slug = f"{slug}-{len(used_slugs)}"[:60]
    says = words.get("says") or []
    scenes = words.get("scenes") or []
    segs = []
    for i, d in enumerate(dss):
        say = str(says[i]).strip() if i < len(says) and says[i] else _say(d)
        seg = {"source": "offline", "key": d.get("key"),
               "params": {"file": f"{d.get('key')}.json"},
               "insight_type": d["insight_type"],
               "role": f"{i+1} · {d['title'].upper()[:18]}",
               "topic": _topic(d),
               "say": say}
        # A SCENE, not a chart. The gate blocks "the data is stated, not
        # demonstrated" — a scene sizes/stacks/fills a drawable subject by the
        # value, which is what the videos that actually ship do. Validated
        # against the element kit; an invalid scene is dropped, never shipped.
        if i < len(scenes):
            try:
                from scripts.author_stories import _clean_scene
                sc = _clean_scene({"scene": scenes[i]}, d["points"])
                if sc:
                    seg["scene"] = sc
            except Exception:  # noqa: BLE001
                pass
        segs.append(seg)
    tags = [re.sub(r"[^a-z0-9]", "", str(t).lower())
            for t in (words.get("hashtags") or [])]
    return {"slug": slug, "title": title,
            "hook": str(words.get("hook", "")).strip(),
            "closing": str(words.get("closing") or
                           "The numbers were public the whole time.").strip(),
            "hashtags": [t for t in tags if t][:12] or ["data", "facts", "shorts"],
            # Optional (playbook §9): "" closes on the payoff, no CTA.
            "question": str(words.get("question") or "").strip(),
            "segments": segs, "_datasets": dss}


def _judge(story: dict, *, memo: dict | None = None) -> dict:
    """THE PUBLISH GATE, on a story that is not written yet.

    Exactly what `post_stories` holds a story on before a render —
    `editorial_gate.pre_render_verdict` (data, premise, beats, thesis, pace,
    length) plus the two word checks the run applies around it: a narration
    that is a story, not a readout (`narration.problems`, the `not_current`
    hold) and a hook over the floor. Until 2026-11-30 the forge judged the
    PREMISE alone, so it kept stories the run held by construction: the
    thesis judge's "seg1 ('Crude death rate') shares no keyword with the
    headline" and "beat 1 reads off 5 numbers" were waiting for every one
    of them. `memo` is what a brain already said about these words."""
    from scripts import editorial_gate as eg
    from shared import beat_match as bm
    v = eg.pre_render_verdict(story, use_llm=True, memo=memo)
    # Reported, not refused, by the gate itself (`WILD_NUMBER`).
    reasons = [r for r in v["reasons"] if not r.startswith("beats (noted)")]
    # BEAT MATCHING. Every `say` line is spoken OVER its own beat's picture,
    # so the loudest number in it has to be one that picture can show.
    # Measured over the 858 configured beats that speak a quantity, 15.5%
    # failed this — and always the same way: the writer converts the measured
    # figure into a bigger one the data does not contain ("34 percent — 2.6
    # billion people"). The gate refuses only the wild ones; the forge feeds
    # every miss back, because here the SENTENCE is still fixable.
    # (`_assemble` put the writer's w.get("says") on the segments; a beat
    # the writer left blank carries the one-number filler `_say`.)
    for i, (ds, seg) in enumerate(zip(story.get("_datasets") or [],
                                      story.get("segments") or [])):
        vals = [p.get("value") for p in (ds.get("points") or [])
                if isinstance(p, dict) and p.get("value") is not None]
        m = bm.check(str(seg.get("say") or ""), vals, ds.get("unit", ""))
        if not m["ok"]:
            reasons.append(f"say[{i}]: {m['why']}")
    reasons += [f"narration: {r}" for r in _narration.problems(story)]
    # THE HOOK HAS TO HIT (operator, 2026-09-25) and sound like a person
    # said it (2026-10-08: "our word hooks are trash"). Only what code can
    # see is refused here — a quiz, a hedge, a vague size, a formula tag;
    # whether it would stop a thumb is the listener's call at render time
    # (`hook_doctrine.sharpen`). This used to refuse any hook a keyword
    # score put under 7, which is what taught the forge to staple "your"
    # and "vanished" onto everything.
    try:
        from shared import hook_doctrine as _hd
        _why = _hd.floor(story.get("hook", ""))
        if _why:
            reasons.append(f"hook: {'; '.join(_why)} — say the most "
                           "surprising true fact in this story the way "
                           "a person would say it to a friend")
    except Exception:  # noqa: BLE001
        pass
    return {"ok": bool(v["ok"]) and not reasons, "reasons": reasons,
            "brain": dict(v.get("brain") or {})}


def _words_that_clear_the_bar(dss: list[dict], used_slugs: set[str] | None = None
                              ) -> tuple[dict | None, str]:
    """Ask the brain for words until THE PUBLISH GATE accepts the whole story
    they make (up to 3 tries), feeding each refusal back in. Returns
    (words, how) — (None, why) when a weak pitch or three refused drafts
    ended it — and raises `NoBrain` when no brain answered at all."""
    # THE IDEA BRIEF COMES FIRST (story-first playbook §3/§13, operator
    # 2026-11-17). Before a word of narration: what the viewer believes,
    # what the data says instead, the stakes, the one picture that proves
    # it, the promise and the payoff, and five different hook concepts the
    # brain picks the best TRUE one from. A dataset whose only pitch is "here
    # are some statistics" is refused here, before any words are written.
    # No brain answering is no brief: the words are written as before, and
    # the run says so.
    from shared import story_brief as _sb
    idea = _sb.pitch(_digest(dss))
    if idea is None:
        print("    [brief] no idea brief (no brain answered) — writing "
              "without one")
    elif idea["weak"]:
        print(f"    [brief] WEAK PITCH, not written: "
              f"{(idea['why_weak'] or 'only statistics')[:120]}")
        return None, "weak-pitch"
    else:
        print(f"    [brief] {idea['angle'] or 'hook'}: {idea['hook'][:90]}")
    last, answered = None, False
    for attempt in range(3):
        w = _brain_words(dss, reject_note=last,
                         **({"idea": idea} if idea else {}))
        if not w:
            break
        answered = True
        v = _judge(_assemble(w, dss, set(used_slugs or ())))
        if v["ok"]:
            if idea:
                w["_idea"] = {k: idea[k] for k in (
                    "belief", "surprise", "stakes", "visual_proof", "promise",
                    "payoff", "hook", "angle", "hooks")}
            w["_verdict"] = v
            return w, f"brain(attempt {attempt + 1})"
        last = "; ".join(v["reasons"])[:300]
        print(f"    [words] rejected: {last[:140]}")
    if not answered:
        raise NoBrain("no brain answered for the words")
    return None, f"rejected: {last}"


def compose(dss: list[dict], used_slugs: set[str]) -> dict | None:
    """The story, or None when nothing the brain wrote cleared the publish
    gate. Raises `NoBrain` when no brain answered: that is not a verdict.

    Until 2026-11-30 a brain outage fell to deterministic template words
    here, recorded as `words_by: deterministic` so the exchange could hand
    the words to ChatGPT (shared/authoring_brief.py still reads that mark
    on stories already in the queue). It never worked as supply: the
    template's beats read two numbers each, so the run held every one of
    them `not_current`, and the retell skipped them as gate-held."""
    words, words_by = _words_that_clear_the_bar(dss, used_slugs)
    if words is None:
        if words_by != "weak-pitch":
            print(f"    [words] no draft cleared the publish gate — "
                  f"{words_by[:160]}")
        return None
    story = _assemble(words, dss, used_slugs)
    if words.get("_idea"):
        story["brief"] = words["_idea"]
    story["words_by"] = words_by
    v = words.get("_verdict") or {}
    story["_verdict"] = v
    if v.get("brain"):
        # The brain's verdict on these exact words travels with the story
        # (`editorial_gate.judged` reads it by fingerprint), so the posting
        # run honours what the forge's judges said instead of asking both
        # again on the budget they 429 on.
        from datetime import datetime, timezone
        from scripts import editorial_gate as eg
        story["editorial"] = {
            "fp": eg.fingerprint(story), "judged": eg.JUDGED, "ok": True,
            "reasons": [], "brain": v["brain"],
            "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    return story


# --------------------------------------------------------------------------- #
# Gates
# --------------------------------------------------------------------------- #
def _builds(story: dict) -> bool:
    from data_learning import insights
    from data_learning.sources.offline import dataset_from_dict
    for seg, ds in zip(story["segments"], story["_datasets"]):
        try:
            insights.build(dataset_from_dict(ds),
                           insight_type=seg.get("insight_type", "auto"))
        except Exception as e:  # noqa: BLE001
            print(f"    [skip] {ds['key']} won't build: {str(e)[:70]}")
            return False
    return True


def _passes_editorial(story: dict) -> tuple[bool, list[str]]:
    """THE PUBLISH GATE, before the story is written: provenance is checked
    against the datasets IN HAND (they aren't on disk yet, and on a dry run
    never are), then `_judge` — the same verdict `post_stories` takes —
    with whatever a brain already said about these words remembered, so
    the confirmation costs no second call."""
    from scripts import editorial_gate as eg
    bad = []
    for ds in story["_datasets"]:
        s = ds.get("source") or {}
        if str(s.get("officiality", "")).lower() not in eg.REAL_OFFICIALITY:
            bad.append(f"{ds['key']}: officiality={s.get('officiality')}")
        if not s.get("publisher") or not s.get("access_date"):
            bad.append(f"{ds['key']}: incomplete provenance")
    memo = {k: v for k, v in ((story.get("_verdict") or {}).get("brain")
                              or {}).items() if eg._brain_said(v)}
    v = _judge(story, memo=memo or None)
    return (not bad and v["ok"]), bad + list(v["reasons"])


def _too_similar(story: dict, cfg: dict) -> str | None:
    from scripts.topic_guard import _kw, _story_keywords
    cand = _kw(story.get("title", ""), story.get("hook", ""),
               " ".join(s.get("topic", "") for s in story["segments"]))
    if not cand:
        return None
    for s in cfg.get("stories", []):
        shared = cand & _story_keywords(s)
        if len(shared) / max(1, len(cand)) >= 0.45:
            return s["slug"]
    return None


# --------------------------------------------------------------------------- #
# Run
# --------------------------------------------------------------------------- #
def _load_used() -> dict:
    try:
        got = json.loads(USED.read_text())
    except Exception:  # noqa: BLE001
        got = {}
    if not isinstance(got, dict):
        got = {}
    got.setdefault("indicators", [])
    got.setdefault("unusable", [])
    # `held`: indicator -> how many composed stories on it the editorial
    # gate HELD (words, not data). Its data was fine; after HOLD_STRIKES
    # the forge stops drawing it. Until 2026-11-28 a held story's
    # indicators were written down as USED — run 44873077455 composed
    # four stories, kept one, and the three the premise judge held took
    # ~12 good series out of the well with them.
    got.setdefault("held", {})
    if not isinstance(got["held"], dict):
        got["held"] = {}
    return got


def _save_used(used_inds: set, unusable: set, updated: str,
               held: dict | None = None) -> None:
    """`updated` is the last day a story was KEPT — the heartbeat
    daily_alarm reads. Remembering an unusable indicator is not a beat."""
    USED.parent.mkdir(parents=True, exist_ok=True)
    USED.write_text(json.dumps(
        {"indicators": sorted(used_inds), "unusable": sorted(unusable),
         "held": dict(sorted((held or {}).items())),
         "updated": updated}, indent=1))


def _phantom_used(used_inds: set, used_keys: set) -> set:
    """Indicators in `used` whose data is in NO story and NO dataset file.

    `used` means "its data is in a story". Until 2026-11-28 a story the
    gate held wrote its indicators down as used too, and on 2026-12-01
    twenty-two of the 144 used indicators backed nothing on disk while the
    catalogue was down to two usable series. A series no story holds is
    not spent; it goes back in the well."""
    out = set()
    for iid in used_inds:
        keys = {_snake(f"{iid}_trend"), _snake(f"{iid}_rank")}
        if keys & used_keys:
            continue
        if any((DATA_DIR / f"{k}.json").exists() for k in keys):
            continue
        out.add(iid)
    return out


def _stable_hash(text: str) -> int:
    """A deterministic small integer for a string.

    `hash()` is salted per process in Python 3, so using it here would give the
    same theme a different shape on every run — which is worse than a fixed
    template, because a story that re-forges would silently change length.
    """
    import hashlib
    return int(hashlib.sha1((text or "").encode()).hexdigest()[:8], 16)


def _unposted(cfg: dict) -> int:
    """Raw stock: every story the posted log does not name. NOT the number
    a top-up compares to its target — see `_postable`."""
    from shared import queue_supply
    return len(queue_supply.unposted_slugs(cfg, POSTED_LOG))


def _postable(cfg: dict) -> dict:
    """The queue's SUPPLY: un-posted stories minus the ones the last posting
    run held (`state/explainer_runs.json`).

    2026-09-07..11-20 the top-up read the raw un-posted count — 73 — against
    a target of 10 and printed "queue already full — nothing to forge" twice
    a day, while the posting run held all 73 (34 on non-official data, the
    rest on premise, currency or repetition) and the channel posted nothing.
    A held story is the rewrite mailbox's to fix; it is not supply, and it
    must never make the forge stand down.
    """
    from shared import queue_supply
    return queue_supply.postable(cfg, posted_log=POSTED_LOG, runs_path=RUNS)


def forge(count: int, dry_run: bool = False) -> int:
    cfg = json.loads(CONFIG.read_text())
    used_state = _load_used()
    used_inds = set(used_state.get("indicators", []))
    unusable = set(used_state.get("unusable", []))
    held: dict[str, int] = {k: int(v) for k, v in
                            (used_state.get("held") or {}).items()}
    retired = {k for k, n in held.items() if n >= HOLD_STRIKES}
    last_kept = str(used_state.get("updated") or "")
    used_keys = {seg.get("key") for s in cfg.get("stories", [])
                 for seg in s.get("segments", [])}
    used_slugs = {s["slug"] for s in cfg.get("stories", [])}
    phantom = _phantom_used(used_inds, used_keys)
    if phantom:
        print(f"[forge] {len(phantom)} indicator(s) were written down as used "
              f"but back no story and no dataset — back in the well: "
              f"{', '.join(sorted(phantom)[:6])}"
              f"{'…' if len(phantom) > 6 else ''}")
        used_inds -= phantom
    countries = wb_countries()
    if not countries:
        # No country list means the World Bank is not answering. Nothing
        # fetched now would be a verdict on any series, so nothing is
        # judged and nothing is remembered — the next run draws it all.
        print("::warning::[forge] the World Bank did not answer (country "
              "list) — nothing forged, nothing remembered; the next run "
              "draws the same candidates")
        return 0
    pool = candidates(used_inds | unusable | retired,
                      offset=sum(held.values()))
    if not pool:
        if wb_indicators():
            print("::warning::[forge] the catalogue is EXHAUSTED: every "
                  f"on-doctrine indicator is used ({len(used_inds)}) or "
                  f"proved unusable ({len(unusable)}) — widen WB_SOURCES or "
                  "the themes; the queue only shrinks until then")
        else:
            print("no fresh indicators reachable (network?) — nothing forged")
        return 0
    print(f"themes available: {', '.join(f'{t}({len(v)})' for t, v in pool.items())}")

    made, unreachable, tried = 0, 0, 0
    brain_down = False

    def release(dss: list) -> None:
        """A story that was NOT kept gives its data back: one strike per
        indicator (a story is several views of ONE, so one strike),
        retired after HOLD_STRIKES. The numbers were fine; the words
        were not — different words next time may clear."""
        for iid in {d.get("_indicator") for d in dss}:
            if iid:
                held[iid] = held.get(iid, 0) + 1

    def keep(dss: list, label: str) -> bool:
        """Compose + gate + persist one story. Returns True if it was kept.
        Raises `NoBrain` (no strike: nothing was judged)."""
        nonlocal made
        story = compose(dss, used_slugs)
        if not story:
            release(dss)
            return False
        ok, why = _passes_editorial(story)
        if not ok:
            # The gate that would hold it at publish holds it here, and the
            # log says whose words these were: a run whose every story
            # falls to "deterministic" has no brain, and that is the fault.
            print(f"[{label}] HELD by the publish gate "
                  f"({story.get('words_by')}): {why[:2]}")
            release(dss)
            return False
        if not _builds(story):
            release(dss)
            return False
        dup = _too_similar(story, cfg)
        if dup:
            print(f"[{label}] duplicate of {dup} — skipped")
            release(dss)
            return False
        # KEPT: only now is the data spent.
        for d in dss:
            if d.get("_indicator"):
                used_inds.add(d["_indicator"])
                held.pop(d["_indicator"], None)
        print(f"[{label}] FORGED {story['slug']}: {story['title']}")
        for d in dss:
            print(f"    {d['key']}  {d['insight_type']}  "
                  f"{len(d['points'])}pts  src={d['source']['publisher']}")
        if not dry_run:
            for d in dss:
                out = {k: v for k, v in d.items() if not k.startswith("_")}
                (DATA_DIR / f"{d['key']}.json").write_text(
                    json.dumps(out, indent=2))
            # What the brain said about these words goes with them, so the
            # posting run's `judged()` honours it instead of asking again.
            from scripts import editorial_gate as _eg
            _eg.remember(story, story.get("_verdict") or {})
            entry = {k: v for k, v in story.items() if not k.startswith("_")}
            cfg.setdefault("stories", []).append(entry)
            from shared.fsutil import write_json_if_changed
            write_json_if_changed(CONFIG, cfg)
            _save_used(used_inds, unusable, TODAY, held)
        used_slugs.add(story["slug"])
        made += 1
        if not dry_run:
            # What this run created, so the posting step can target exactly
            # these instead of re-rendering older stories the gate already
            # rejected.
            try:
                prev = json.loads(LAST.read_text()).get("slugs", []) \
                    if LAST.exists() else []
            except Exception:  # noqa: BLE001
                prev = []
            LAST.write_text(json.dumps(
                {"slugs": prev + [story["slug"]], "at": TODAY}, indent=1))
        return True

    # ONE INDICATOR, ONE STORY. Themes take turns so a run's stories spread
    # across the doctrine, and within a theme the rotation in `candidates`
    # decides which indicator is drawn. Until 2026-11-30 a story was the
    # theme's next three-to-five indicators under one headline (and the
    # leftovers of thin themes were glued into a "mixed" story): real data,
    # real premise, and an anthology — `pakistan-has-more-teachers-than-
    # america` ran teachers, teachers, military expenditure — which the
    # publish gate's thesis judge held every time, after the forge had
    # already spent the data. See `fetch_story` for what a story is now.
    #
    # HOW MANY BEATS THIS STORY GETS.
    #
    # Every video this channel had posted was exactly three. Combined with a
    # fixed "(3 Charts)" title suffix and four uploads a day, that is a
    # template, and a template at volume is what YouTube's repetitious-
    # content policy is written about. Keyed on the theme AND the indicator,
    # so it is stable for a given story (one that re-forges keeps its shape)
    # while still varying WITHIN a theme. Four or five since 2026-10-14
    # ("Why are they coming out so short", of an 18-second two-beat video);
    # three is the floor a story must reach to render (registry
    # `pacing.min_beats`) — a story with fewer views of its subject than
    # that is a fact and a footnote, and the indicator is remembered as
    # unusable rather than drawn again.
    themes = sorted(pool, key=lambda t: -len(pool[t]))
    while (made < count and tried < MAX_TRIES and not brain_down
           and any(pool[t] for t in themes)):
        for theme in themes:
            if (made >= count or tried >= MAX_TRIES or brain_down
                    or not pool[theme]):
                continue
            spec = pool[theme].pop(0)
            tried += 1
            try:
                dss = fetch_story(spec, countries)
            except Unreachable:
                # No answer is not a verdict. Not used, not unusable:
                # the next run asks again.
                unreachable += 1
                continue
            if any(d["key"] in used_keys for d in dss):
                # Its data is already in a story — that IS used. Until
                # 2026-11-28 it was neither used nor unusable, so the same
                # six indicators were drawn, fetched and dropped by every
                # run for a week ("themes available: energy(1),
                # population(3), health(1), work(1)", 0 usable).
                used_inds.add(spec["id"])
                continue
            if len(dss) < MIN_BEATS:
                # Fetched and judged: fewer views of this measurement are a
                # story than a video needs. Remember that, or the next run
                # draws it again — and the one after.
                print(f"[{theme}] {spec['topic']}: {len(dss)} view(s) of it "
                      f"are a story, {MIN_BEATS} needed — unusable")
                unusable.add(spec["id"])
                continue
            for d in dss:
                used_keys.add(d["key"])
            target = BEATS[_stable_hash(theme + spec["id"]) % 4]
            try:
                keep(dss[:target], theme)
            except NoBrain:
                brain_down = True
    print(f"\nforged {made} real-data stor{'y' if made == 1 else 'ies'} "
          f"({'dry run' if dry_run else 'written'})")
    if unreachable:
        print(f"::warning::[forge] {unreachable} fetch(es) got NO ANSWER "
              "from the World Bank — those indicators were not judged and "
              "will be drawn again")
    if brain_down:
        print("::warning::[forge] NO BRAIN answered for the words — nothing "
              "more was forged this run; the data is not spent and the next "
              "run asks again (a story no brain wrote is not supply)")
    changed = (unusable != set(used_state.get("unusable", []))
               or used_inds != set(used_state.get("indicators", []))
               or held != {k: int(v) for k, v in
                           (used_state.get("held") or {}).items()})
    if not dry_run and changed:
        _save_used(used_inds, unusable, TODAY if made else last_kept, held)
    if not made:
        print("::warning::[forge] wrote NOTHING this run — "
              f"{len(unusable)} indicator(s) are now remembered as unusable "
              f"(last story kept {last_kept or 'never'}); the queue only "
              "shrinks until the forge writes again")
    return made


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=0)
    ap.add_argument("--top-up", type=int, default=0,
                    help="forge until at least N POSTABLE stories exist — "
                         "un-posted and not held by the last posting run")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = json.loads(CONFIG.read_text())
    n = a.count
    if a.top_up:
        from shared import queue_supply
        supply = _postable(cfg)
        n = max(n, a.top_up - len(supply["postable"]))
        print(f"{queue_supply.describe(supply, a.top_up)}; forging {n}")
    if n <= 0:
        print("queue already full of POSTABLE stories — nothing to forge")
        return 0
    forge(n, dry_run=a.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
