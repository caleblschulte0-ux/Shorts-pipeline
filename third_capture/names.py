"""The name a streamer is KNOWN by, for anything a viewer reads or types.

The channel is a search channel (~89% of its views come from YouTube
search), and until 2026-12-15 every title was anchored on
`handle.title()`: "Kaicenat", "Ishowspeed", "Moistcr1Tikal", "Xqc",
"Joe_Bartolozzi". Nobody types those. Worse, when the author wrote the
real name, the anchor did not recognise it and put the mangled handle in
front: "Kaicenat: Kai Cenat Tries To Hang With The Avengers Cast", "Joe
Joe_Bartolozzi New Car Gets Instantly Destroyed" (both posted
2026-12-14).

`display(handle)` is the one answer: the table below for the roster, the
casing Twitch itself reports for anyone else (`remember`, fed by
discovery), and a tidy fallback last. A name that is already a name
("Jaylen Brown", "OG Anunoby": Baller Bro passes people, not handles)
comes back untouched.
"""
from __future__ import annotations

import re

#: handle -> the name people say, search and recognise.
DISPLAY = {
    "kaicenat": "Kai Cenat", "lacy": "Lacy", "silky": "Silky",
    "stableronaldo": "Stable Ronaldo", "jasontheween": "JasonTheWeen",
    "rayasianboy": "RayAsianBoy", "kaysan": "Kaysan",
    "plaqueboymax": "PlaqueBoyMax", "lospollostv": "LosPollosTV",
    "xqc": "xQc", "jynxzi": "Jynxzi", "caseoh_": "CaseOh",
    "zackrawrr": "Asmongold", "asmongold": "Asmongold",
    "hasanabi": "HasanAbi", "moistcr1tikal": "MoistCr1TiKaL",
    "clix": "Clix", "tarik": "tarik", "summit1g": "summit1g",
    "lirik": "LIRIK", "sodapoppin": "Sodapoppin", "loltyler1": "Tyler1",
    "ohnepixel": "ohnePixel", "emiru": "Emiru", "ironmouse": "Ironmouse",
    "agent00": "Agent00", "tpain": "T-Pain", "cinna": "Cinna",
    "deshaefrost": "Deshae Frost", "mizkif": "Mizkif", "nmplol": "Nmplol",
    "erobb221": "Erobb221", "trainwreckstv": "Trainwreckstv",
    "knut": "Knut", "esfandtv": "Esfand", "qtcinderella": "QTCinderella",
    "jinnytty": "Jinnytty", "extraemily": "ExtraEmily",
    "brucedropemoff": "BruceDropEmOff", "yourrage": "YourRAGE",
    "connoreatspants": "ConnorEatsPants", "atrioc": "Atrioc",
    "ludwig": "Ludwig", "northernlion": "Northernlion",
    "dougdoug": "DougDoug", "forsen": "Forsen", "nymn": "NymN",
    "cdawgva": "CDawgVA", "vedal987": "Vedal", "filian": "Filian",
    "shylily": "Shylily", "kyedae": "Kyedae", "tenz": "TenZ",
    "shroud": "Shroud", "timthetatman": "TimTheTatman",
    "nickmercs": "NICKMERCS", "sypherpk": "SypherPK", "buddha": "Buddha",
    "koil": "Koil", "ramee": "Ramee", "pokimane": "Pokimane",
    "sykkuno": "Sykkuno", "disguisedtoast": "Disguised Toast",
    "fuslie": "Fuslie", "alinity": "Alinity", "ishowspeed": "IShowSpeed",
    "marlon": "Marlon", "valkyrae": "Valkyrae", "squeex": "Squeex",
    "yugi": "Yugi", "joe_bartolozzi": "Joe Bartolozzi",
    "adinross": "Adin Ross", "illojuan": "IlloJuan", "rubius": "Rubius",
    "hachubby": "HAchubby", "caedrel": "Caedrel", "tfue": "Tfue",
    "ninja": "Ninja", "drdisrespect": "Dr Disrespect",
    "dukedennis": "Duke Dennis", "fanum": "Fanum", "ddg": "DDG",
    "sketch": "Sketch", "thesketchreal": "Sketch", "nadeshot": "Nadeshot",
    "aceu": "aceu", "s1mple": "s1mple", "stormfall33": "Stormfall33",
}

#: what fans call them for short. A title that OPENS on one of these means
#: the streamer ("Speed Shows Obama He Speaks Indonesian"), and the opening
#: word becomes the full name there rather than "IShowSpeed: Speed ...".
#: Only the first word of a title is ever read against this.
NICKS = {
    "ishowspeed": ("speed",), "kaicenat": ("kai",),
    "moistcr1tikal": ("charlie", "moist", "critikal", "cr1tikal",
                      "moistcritikal"),
    "zackrawrr": ("asmon",), "stableronaldo": ("stable", "ron", "ronaldo"),
    "jasontheween": ("jason",), "caseoh_": ("case",),
    "loltyler1": ("tyler",), "joe_bartolozzi": ("joe",),
    "hasanabi": ("hasan",), "extraemily": ("emily",),
    "ohnepixel": ("ohne",), "plaqueboymax": ("max",),
    "lospollostv": ("los", "pollos"), "rayasianboy": ("ray",),
    "brucedropemoff": ("bruce",), "trainwreckstv": ("train", "trainwreck"),
    "connoreatspants": ("connor",), "qtcinderella": ("qt",),
    "disguisedtoast": ("toast",), "timthetatman": ("tim",),
    "deshaefrost": ("deshae",), "adinross": ("adin",),
    "sodapoppin": ("soda",), "tpain": ("tpain",), "agent00": ("agent",),
    "valkyrae": ("rae",), "pokimane": ("poki",),
    "northernlion": ("nl",), "cdawgva": ("connor",),
}


def nick(handle: str, word: str) -> bool:
    """Is `word` what fans call `handle` for short?"""
    w = re.sub(r"[^a-z0-9]", "", str(word or "").lower())
    return bool(w) and w in NICKS.get(_key(handle), ())


#: what Twitch itself calls a channel we have no row for ("alanzoka",
#: "Kimmikichi"), learned while a run discovers clips. Never persisted.
_SEEN: dict[str, str] = {}


def _key(handle: str) -> str:
    return str(handle or "").strip().lower()


def remember(handle: str, shown: str) -> None:
    """Record the casing Twitch reports for a handle. Only when it IS the
    handle in another casing: a localised display name (Japanese, Korean)
    is not something an English title can carry. Never raises."""
    try:
        k, shown = _key(handle), str(shown or "").strip()
        if k and shown and shown.lower() == k and shown != k:
            _SEEN[k] = shown
    except Exception:  # noqa: BLE001
        pass


def display(handle: str) -> str:
    """The name to print for `handle`. A value that is already a name (it
    has a space or a capital) is returned as it is."""
    raw = str(handle or "").strip()
    k = raw.lower()
    if not raw:
        return ""
    if k in DISPLAY:
        return DISPLAY[k]
    if " " in raw or raw != k:
        return raw
    if k in _SEEN:
        return _SEEN[k]
    # a bare lowercase handle nobody has named: "some_guy" -> "Some Guy"
    parts = [p for p in re.split(r"_+", k) if p]
    return " ".join(p[:1].upper() + p[1:] for p in parts) or raw


def known(handle: str) -> bool:
    return _key(handle) in DISPLAY or _key(handle) in _SEEN
