"""THE SCORE FOLLOWS THE SCENE (caaleb 2026-12-12: "maybe we should start having the music change if needed depending on
the scene"). One bed under a whole short plays the same mood over a threat, a wonder and a loss. A story may give each
spoken line a MOOD in script.json `score` (one per line; repeat a mood to keep the same cue playing, and the director
changes it only where the story turns). Each run of one mood plays its own cue, the cues crossfade at the turn, and the
whole thing is laid as the music bed under the voice by assemble.py. No `score`: the old single bed, unchanged.

Cues are Kevin MacLeod's (incompetech.com, CC BY 4.0), the same library the channel's bed already comes from.

usage: python score.py fetch DIR     (the ship run fetches the cues it needs once; missing ones fall back to the bed)
"""
import hashlib, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

BASE = "https://incompetech.com/music/royalty-free/mp3-royaltyfree"
# mood -> cues, each checked to exist at BASE on 2026-12-12. A mood is what the beat must make the viewer FEEL.
MOODS = {
    "dread":   ["Darkness Speaks", "Gathering Darkness", "Ossuary 6 - Air"],    # a threat arriving, slow and low
    "danger":  ["Volatile Reaction", "Clash Defiant", "Stormfront"],            # it is happening now, fast
    "mystery": ["Hidden Agenda", "Interloper", "Crypto"],                       # a question opens, a discovery
    "wonder":  ["Lightless Dawn", "Dreams Become Real", "Ice Flow"],            # scale, awe, a reveal
    "loss":    ["Heartbreaking", "Sad Trio", "Long Note Four"],                 # what it costs people
    "resolve": ["Inspired", "Rising Tide", "Echoes of Time"],                   # the fight back, the answer
    "epic":    ["Five Armies", "Truth of the Legend", "Impact Prelude"],        # the biggest thing in the story
}
XFADE = 1.0        # seconds the old cue and the new one overlap at a turn


def _file(d, title):
    return Path(d) / (title.lower().replace(" ", "-") + ".mp3")


def fetch(d, moods=None):
    d = Path(d); d.mkdir(parents=True, exist_ok=True)
    for mood, titles in MOODS.items():
        if moods and mood not in moods: continue
        for t in titles:
            f = _file(d, t)
            if f.exists() and f.stat().st_size > 100_000: continue
            try:
                url = f"{BASE}/{urllib.parse.quote(t)}.mp3"
                f.write_bytes(urllib.request.urlopen(url, timeout=60).read()); print(f"  cue {mood}: {t}")
            except Exception as e:                                        # a missing cue falls back to the bed
                print(f"  cue {mood}: {t} not fetched ({e})", file=sys.stderr)


def runs(score, windows, total):
    """[(mood, start, end)]: each run of one mood from its first line's start to the next run's start (the first from
    0, the last to the end of the video)"""
    out = []
    for i, m in enumerate(score[:len(windows)]):
        m = str(m or "").strip().lower()
        if out and out[-1][0] == m: continue
        out.append([m, 0.0 if not out else float(windows[i][0]), None])
    for k in range(len(out)): out[k][2] = out[k + 1][1] if k + 1 < len(out) else total
    return [tuple(r) for r in out]


def cue(d, mood, slug):
    """the cue this story plays for this mood: one of the mood's tracks, chosen by the story so videos vary"""
    have = [f for f in (_file(d, t) for t in MOODS.get(mood, [])) if f.exists()]
    if not have: return None
    return have[int(hashlib.md5(f"{slug}:{mood}".encode()).hexdigest(), 16) % len(have)]


def build(d, score, windows, total, out, slug=""):
    """the scored bed as one wav at `out`, or None (unknown mood, missing cue: the caller keeps its single bed)"""
    rr = runs(score, windows, total)
    if not rr or any(m not in MOODS for m, _a, _b in rr): return None
    files = [cue(d, m, slug) for m, _a, _b in rr]
    if any(f is None for f in files): return None
    work = Path(out).parent; parts = []
    for k, ((m, a, b), f) in enumerate(zip(rr, files)):
        ln = (b - a) + (XFADE if k + 1 < len(rr) else 1.0)
        p = work / f"score_{k}.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(f), "-t", f"{ln:.3f}",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,highpass=f=30,lowpass=f=14000,afade=t=in:d=0.4",
                        "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(p)], check=True)
        parts.append(p)
    if len(parts) == 1:
        Path(out).write_bytes(parts[0].read_bytes()); return Path(out)
    ins = sum((["-i", str(p)] for p in parts), []); chain = ""; last = "[0:a]"
    for k in range(1, len(parts)):
        lab = f"[x{k}]"; chain += f"{last}[{k}:a]acrossfade=d={XFADE}:c1=tri:c2=tri{lab};"; last = lab
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", chain.rstrip(";"), "-map", last,
                    "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(out)], check=True)
    return Path(out)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "fetch":
        fetch(sys.argv[2])
    else:
        sys.exit(__doc__)
