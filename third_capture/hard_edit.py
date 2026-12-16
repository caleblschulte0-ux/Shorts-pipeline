"""A HARD EDIT of one moment: the joke kept whole, everything around it cut.

Operator, 2026-12-14: *"We need to change from a clip channel to an edit
channel."* Of a beat montage of shouts, 2026-12-15: *"Terrible"*. So the
opposite: ONE moment, in the order it happened, with the streamer's own
voice and no music over it, edited the way a streamer's own editor would:

  * the dead air and the stutters are cut out (`keep`: jump cuts);
  * the picture is a stack that fills the frame: what they are looking at
    on top, their faces below (`top`, `bottom`: source crops);
  * every word is on screen as it is said, big, at the seam, with the
    words that matter in the accent colour (`words`, `loud`);
  * a thing that is NAMED pops up as a picture the moment it is named
    (`popups`), with a pop;
  * the reaction gets a punch-in on the faces and a boom (`hits`);
  * one line of text for the whole video, bottom third (`line`).

Nothing changes the clip's speed. The plan is a dict (a brain writes it
from the transcript; `render` only draws it), every time in SOURCE
seconds:

    {"keep": [[0.8, 4.55], ...], "top": [x, y, w, h], "bottom": [...],
     "words": [{"w": "KFC,", "s": 1.92, "e": 2.68, "loud": true}, ...],
     "popups": [{"at": 2.0, "secs": 1.5, "image": "kfc.jpg"}],
     "hits": [{"at": 28.2, "sound": "vine_boom"}], "line": "..."}
"""
from __future__ import annotations

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
TOP_H = 900                     # what they are looking at
BOT_H = H - TOP_H               # their faces
FONT = "Anton"
FONT_DIR = REPO / "assets" / "fonts"
SFX = REPO / "assets" / "sfx"
WORD_SIZE = 132
LOUD_SIZE = 160
ACCENT = "&H0038E6FF&"          # ASS is BGR: a warm yellow
MAX_WORDS = 3                   # words on screen at once
HIT_ZOOM = 0.22                 # the punch-in on the faces
HIT_S = 1.3
POP_W = 400                     # a popup picture's width
WORD_ROOM = 110                 # the words' half height and a little air
FULL_WORDS_Y = 1240             # the words on a single picture: under the middle
LINE_TOP_Y = 230                # the line when the foot is the stream's own
LINE_Y = 1610                   # the one line: under the faces, never on them
VOICE_PEAK = "loudnorm=I=-14:TP=-1.5:LRA=11"


def _run(cmd, timeout=600):
    subprocess.run(cmd, check=True, timeout=timeout,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def out_time(keep: list, t: float) -> float | None:
    """Where source second `t` lands once only `keep` is left. None when
    it was cut."""
    at = 0.0
    for a, b in keep:
        if a <= t <= b:
            return at + (t - a)
        at += b - a
    return None


def captions(words: list, keep: list) -> list[dict]:
    """Group the kept words into captions of at most MAX_WORDS, never
    across a cut, a loud word always alone or last. [{s, e, words}] in
    OUTPUT seconds."""
    groups, cur, cur_seg = [], [], None
    for w in words:
        s, e = out_time(keep, w["s"]), out_time(keep, min(w["e"], w["s"] + 1.2))
        seg = next((i for i, (a, b) in enumerate(keep)
                    if a <= w["s"] <= b), None)
        if s is None or seg is None:
            continue
        e = e if e is not None else s + 0.3
        item = dict(w, s=s, e=max(e, s + 0.12))
        if cur and (seg != cur_seg or len(cur) >= MAX_WORDS
                    or cur[-1].get("loud") or item["s"] - cur[-1]["e"] > 0.5
                    or cur[-1]["w"][-1:] in ".?!"):
            groups.append(cur)
            cur = []
        cur.append(item)
        cur_seg = seg
    if cur:
        groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        end = g[-1]["e"] + 0.25
        if i + 1 < len(groups):
            end = min(end, groups[i + 1][0]["s"])
        out.append({"s": g[0]["s"], "e": max(end, g[0]["s"] + 0.2),
                    "words": g})
    return out


def _ts(t: float) -> str:
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


def ass(caps: list[dict], path: Path, y: int) -> Path:
    """The word captions: each caption pops in, and the word being said is
    the accent colour when it is a loud one."""
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: W,{FONT},{WORD_SIZE},&H00FFFFFF,&H00000000,&H80000000,0,1,9,4,5,60,60,0

[Events]
Format: Layer, Start, End, Style, Text
"""
    lines = []
    for c in caps:
        bits = []
        for w in c["words"]:
            word = w["w"].upper() if w.get("loud") else w["w"]
            if w.get("loud"):
                bits.append(f"{{\\c{ACCENT}\\fs{LOUD_SIZE}}}{word}"
                            f"{{\\c&HFFFFFF&\\fs{WORD_SIZE}}}")
            else:
                bits.append(word)
        text = (f"{{\\pos({W // 2},{y})\\fscx78\\fscy78"
                f"\\t(0,90,\\fscx104\\fscy104)\\t(90,150,\\fscx100\\fscy100)}}"
                + " ".join(bits))
        lines.append(f"Dialogue: 0,{_ts(c['s'])},{_ts(c['e'])},W,{text}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    return path


def _card(image: Path, out: Path) -> Path:
    """A popup picture: cropped to a card, white border, soft shadow."""
    from PIL import Image, ImageFilter, ImageOps
    im = Image.open(image).convert("RGB")
    im = ImageOps.fit(im, (POP_W, int(POP_W * 1.1)), Image.LANCZOS,
                      centering=(0.5, 0.3))
    im = ImageOps.expand(im, border=12, fill="white")
    pad = 30
    card = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2),
                     (0, 0, 0, 0))
    shadow = Image.new("RGBA", card.size, (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 150), (pad + 8, pad + 12,
                                  pad + 8 + im.width, pad + 12 + im.height))
    card = Image.alpha_composite(card, shadow.filter(
        ImageFilter.GaussianBlur(12)))
    card.paste(im, (pad, pad))
    card = card.rotate(-5, expand=True, resample=Image.BICUBIC)
    card.save(out)
    return out


def render(src: Path, plan: dict, out: Path, work: Path) -> dict:
    """Draw the plan. Returns the ledger."""
    from third_capture import caption_line
    work.mkdir(parents=True, exist_ok=True)
    keep = [[float(a), float(b)] for a, b in plan["keep"]]
    total = sum(b - a for a, b in keep)
    hits_z = "".join(
        f"+{HIT_ZOOM}*between(t,{h['at']:.2f},{h['at'] + HIT_S:.2f})"
        f"*exp(-2.2*(t-{h['at']:.2f}))" for h in plan.get("hits", []))
    z = "1" + hits_z
    if plan.get("full"):
        # ONE picture, the whole frame: no facecam to stack, never a
        # letterbox. The punch-in is on the whole picture, aimed where
        # the plan says the subject is.
        fx, fy, fw, fh = plan["full"]
        ax = min(max(float(plan.get("aim_x", 0.5)), 0.0), 1.0)
        stack = (f"[0:v]crop={fw}:{fh}:{fx}:{fy},"
                 f"scale=w='trunc({W}*({z})/2)*2':h='trunc({H}*({z})/2)*2'"
                 f":eval=frame,crop={W}:{H}:x='(iw-ow)*{ax:.3f}'"
                 f":y='(ih-oh)*0.35',setsar=1,fps={FPS}[v]")
        words_y = int(plan.get("words_y", FULL_WORDS_Y))
    else:
        # 1. the stack, on the source's own clock, the faces punching in
        tx, ty, tw, th = plan["top"]
        bx, by, bw, bh = plan["bottom"]
        TOP_H = int(plan.get("top_h", globals()["TOP_H"]))
        BOT_H = H - TOP_H
        stack = (f"[0:v]split[a][b];"
                 f"[a]crop={tw}:{th}:{tx}:{ty},scale={W}:{TOP_H},"
                 f"{plan.get('top_look', 'null')},setsar=1[top];"
                 f"[b]crop={bw}:{bh}:{bx}:{by},"
                 f"scale=w='trunc({W}*({z})/2)*2':"
                 f"h='trunc({BOT_H}*({z})/2)*2'"
                 f":eval=frame,crop={W}:{BOT_H},setsar=1[bot];"
                 f"[top][bot]vstack,fps={FPS}[v]")
        words_y = TOP_H
    stacked = work / "stacked.mp4"
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(src),
          "-filter_complex", stack, "-map", "[v]", "-map", "0:a",
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
          "-g", "1", "-c:a", "pcm_s16le", "-ar", "44100",
          str(stacked.with_suffix(".mkv"))])
    stacked = stacked.with_suffix(".mkv")

    # 2. the jump cuts
    n = len(keep)
    fc = "".join(
        f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}];"
        f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:d=0.015,afade=t=out:st={b - a - 0.02:.3f}:d=0.02[a{i}];"
        for i, (a, b) in enumerate(keep))
    fc += "".join(f"[v{i}][a{i}]" for i in range(n))
    fc += f"concat=n={n}:v=1:a=1[v][a]"
    cut = work / "cut.mkv"
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(stacked),
          "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
          "-c:a", "pcm_s16le", str(cut)])

    # 3. the words, the popups, the line, the sounds
    # never our words over the stream's own (operator, 2026-10-09)
    caps = ([] if plan.get("own_captions")
            else captions(plan.get("words", []), keep))
    sub = ass(caps, work / "words.ass", words_y)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(cut)]
    vf = (f"[0:v]subtitles={sub}:fontsdir={FONT_DIR}[v0]")
    last, k = "v0", 1
    mix, ledger_pops = ["[voice]"], []
    af = f"[0:a]{VOICE_PEAK},aresample=44100[voice]"
    for p in plan.get("popups", []):
        at = out_time(keep, p["at"])
        if at is None:
            continue
        card = _card(Path(p["image"]), work / f"card{k}.png")
        cmd += ["-loop", "1", "-t", f"{total:.2f}", "-i", str(card)]
        end = at + float(p.get("secs", 1.5))
        x = p.get("x", W - POP_W - 110)
        y = p.get("y", 90)
        # it drops in from above the frame and lands in 0.18s
        yy = (f"if(lt(t,{at + 0.18:.2f}),"
              f"{y}-(1-(t-{at:.2f})/0.18)*(1-(t-{at:.2f})/0.18)*700,{y})")
        vf += (f";[{last}][{k}:v]overlay=x={x}:y='{yy}':"
               f"enable='between(t,{at:.2f},{end:.2f})'[v{k}]")
        last = f"v{k}"
        ledger_pops.append({"at": round(at, 2), "image": Path(p["image"]).name})
        k += 1
        cmd += ["-i", str(SFX / "pop.wav")]
        af += (f";[{k}:a]aresample=44100,volume=1.4,"
               f"adelay={int(at * 1000)}:all=1[s{k}]")
        mix.append(f"[s{k}]")
        k += 1
    for h in plan.get("hits", []):
        at = out_time(keep, h["at"])
        if at is None:
            continue
        name = h.get("sound", "boom")
        snd = SFX / ("vine_boom.ogg" if name == "vine_boom"
                     else f"{name}.wav")
        cmd += ["-i", str(snd)]
        af += (f";[{k}:a]aresample=44100,volume={h.get('gain', 1.0)},"
               f"adelay={int(at * 1000)}:all=1[s{k}]")
        mix.append(f"[s{k}]")
        k += 1
    png = caption_line.render(plan["line"], work / "line.png") \
        if plan.get("line") else None
    if png:
        cmd += ["-i", str(png)]
        vf += f";[{last}][{k}:v]overlay=0:{int(plan.get('line_y', LINE_Y))}[vl]"
        last = "vl"
    af += (";" + "".join(mix) + f"amix=inputs={len(mix)}:normalize=0:"
           f"duration=first,alimiter=limit=0.95[aout]")
    cmd += ["-filter_complex", vf + ";" + af, "-map", f"[{last}]",
            "-map", "[aout]", "-t", f"{total:.2f}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(out)]
    _run(cmd)
    return {"secs": round(total, 2), "cuts": n, "captions": len(caps),
            "popups": ledger_pops,
            "source_secs_cut": round(keep[-1][1] - keep[0][0] - total, 2)}


# ---- the plan is a brain's, the rules are code's --------------------------
MIN_S, MAX_S = 8.0, 60.0        # a Twitch clip runs up to a minute
MAX_GAP = 0.45                  # silence longer than this is cut
PAD = 0.10                      # air kept round a kept word
MAX_LOUD_SHARE = 0.25           # more yellow than this and nothing is loud
MAX_POPUPS = 4
MAX_PLAN_HITS = 3
HIT_GAP = 2.0

PLAN_SYSTEM = """You are the editor of a streamer EDIT channel. You are \
given ONE clip's transcript, word by word with times. You do not post the \
clip: you edit it, the way a big streamer's own editor would. Keep the \
moment WHOLE and in order: the setup, the turn, the payoff. Cut what is \
not the joke: dead air, stutters, false starts, repeats, a tangent.

Answer with one JSON object:
{"fix": {"<index>": "<word>"},   // ONLY a word the transcript misheard (a
                                 // name, a brand); the index is the word's
 "drop": [[i, j], ...],          // word index ranges (inclusive) to CUT
 "loud": [i, ...],               // the few words that carry the joke
 "popups": [{"at": i, "thing": "<name>", "look": "<what the picture must
             show>"}],           // a real, named, picturable thing, at the
                                 // word that names it
 "hits": [i, ...],               // the word a reaction lands on (at most 3)
 "line": "<one line, sentence case, who + what happens, one emoji>"}

Rules: never reorder; never drop the first line of the setup or the last \
word of the payoff; never invent a word; a popup only for a thing that is \
SAID; no popup for the streamer themself; the line promises only what the \
clip shows."""


def gaps(words: list, drop: list | None = None, dur: float | None = None,
         max_gap: float = MAX_GAP, pad: float = PAD) -> list:
    """The `keep` segments: every word not dropped, joined across pauses
    shorter than `max_gap`, a little air either side. Pure."""
    gone = set()
    for a, b in drop or []:
        gone.update(range(int(a), int(b) + 1))
    keep: list = []
    for i, w in enumerate(words):
        if i in gone:
            continue
        s, e = max(0.0, w["s"] - pad), w["e"] + pad
        if dur:
            e = min(e, dur)
        prev_gone = (i - 1) in gone
        if keep and not prev_gone and s - keep[-1][1] <= max_gap:
            keep[-1][1] = max(keep[-1][1], e)
        elif keep and s < keep[-1][1]:
            # a dropped word sat between: cut hard at the new word
            keep.append([max(s, keep[-1][1]), e])
        else:
            keep.append([s, e])
    return [[round(a, 2), round(b, 2)] for a, b in keep if b - a >= 0.15]


MAX_CUT = 0.35                  # of what is kept: more is not dead air
GAP_STEPS = (MAX_GAP, 1.0, 2.0, 4.0, 1e9)


def keeps(words: list, drop: list | None = None,
          dur: float | None = None) -> list:
    """`gaps`, but a pause is only dead air when the clip is TALK. In a
    reaction to a cutscene the streamer is quiet because the thing they
    are watching is playing: cutting every pause took 34.5s out of a 46s
    GTA 6 ending and left 11.7s of it (dry run 49753518006). So the
    pause that counts as dead air grows until at most `MAX_CUT` of the
    moment is cut for silence."""
    whole = sum(b - a for a, b in gaps(words, drop, dur, max_gap=1e9))
    out = []
    for g in GAP_STEPS:
        out = gaps(words, drop, dur, max_gap=g)
        if sum(b - a for a, b in out) >= whole * (1 - MAX_CUT):
            break
    return out


def problems(answer: dict, words: list) -> list[str]:
    """Why a brain's plan cannot be drawn. Empty means it can."""
    n, out = len(words), []
    if not isinstance(answer, dict):
        return ["not an object"]

    def idx(v):
        try:
            return 0 <= int(v) < n
        except (TypeError, ValueError):
            return False

    drop = answer.get("drop") or []
    if any(not (isinstance(r, (list, tuple)) and len(r) == 2
                and idx(r[0]) and idx(r[1]) and int(r[0]) <= int(r[1]))
           for r in drop):
        out.append("a drop range is not two word indexes in order")
        drop = []
    gone = set()
    for a, b in drop:
        gone.update(range(int(a), int(b) + 1))
    if n and (0 in gone or n - 1 in gone) and len(gone) > n * 0.5:
        out.append("more than half the clip is dropped")
    if n and n - 1 in gone:
        out.append("the last word of the payoff is dropped")
    kept = n - len(gone)
    secs = sum(b - a for a, b in keeps(words, drop))
    if not MIN_S <= secs <= MAX_S:
        out.append(f"the edit would run {secs:.1f}s "
                   f"(it must be {MIN_S:.0f}-{MAX_S:.0f}s)")
    loud = answer.get("loud") or []
    if any(not idx(i) for i in loud):
        out.append("a loud word is not a word index")
    elif kept and len(loud) > max(2, kept * MAX_LOUD_SHARE):
        out.append("too many loud words: when everything is yellow "
                   "nothing is")
    for k, v in (answer.get("fix") or {}).items():
        if not idx(k) or not str(v).strip() or len(str(v).split()) != 1:
            out.append("a fix must be one word at a word index")
            break
    pops = answer.get("popups") or []
    if len(pops) > MAX_POPUPS:
        out.append(f"more than {MAX_POPUPS} popups")
    for p in pops:
        if not (isinstance(p, dict) and idx(p.get("at"))
                and str(p.get("thing") or "").strip()):
            out.append("a popup needs a word index and a thing")
            break
        if int(p["at"]) in gone:
            out.append("a popup sits on a dropped word")
            break
    hits = answer.get("hits") or []
    if len(hits) > MAX_PLAN_HITS or any(not idx(i) or int(i) in gone
                                        for i in hits):
        out.append(f"hits are at most {MAX_PLAN_HITS} kept word indexes")
    line = str(answer.get("line") or "").strip()
    if not line or len(line) > 70:
        out.append("the line is missing or over 70 characters")
    return out


def mend(answer: dict, words: list) -> dict:
    """The same answer without the parts that cannot be drawn: a popup,
    a hit, a loud word or a fix that is off the words is LEFT OUT, never
    a reason to throw the whole edit away (dry run 49738007327: two of
    four clips lost their edit with a brain answering and nothing said
    why). What it cannot mend, the cut itself and the line, `problems`
    still refuses."""
    if not isinstance(answer, dict):
        return answer
    n = len(words)

    def idx(v):
        try:
            return 0 <= int(v) < n
        except (TypeError, ValueError):
            return False

    out = dict(answer)
    drop = [[int(r[0]), int(r[1])] for r in answer.get("drop") or []
            if isinstance(r, (list, tuple)) and len(r) == 2
            and idx(r[0]) and idx(r[1]) and int(r[0]) <= int(r[1])
            and int(r[1]) != n - 1]
    gone = set()
    for a, b in drop:
        gone.update(range(a, b + 1))
    out["drop"] = drop
    kept = n - len(gone)
    loud = [int(i) for i in answer.get("loud") or []
            if idx(i) and int(i) not in gone]
    out["loud"] = loud[:int(max(2, kept * MAX_LOUD_SHARE))]
    out["fix"] = {k: v for k, v in (answer.get("fix") or {}).items()
                  if idx(k) and str(v).strip() and len(str(v).split()) == 1} \
        if isinstance(answer.get("fix"), dict) else {}
    out["popups"] = [p for p in answer.get("popups") or []
                     if isinstance(p, dict) and idx(p.get("at"))
                     and str(p.get("thing") or "").strip()
                     and int(p["at"]) not in gone][:MAX_POPUPS]
    out["hits"] = [int(i) for i in answer.get("hits") or []
                   if idx(i) and int(i) not in gone][:MAX_PLAN_HITS]
    line = str(answer.get("line") or "").strip()
    if len(line) > 70:
        line = line[:70].rsplit(" ", 1)[0]
    out["line"] = line
    return out


def to_plan(answer: dict, words: list, dur: float | None = None) -> dict:
    """A checked answer as the plan `render` draws (no crops, no images:
    those come from the picture, not the words)."""
    fix = {int(k): str(v).strip() for k, v in (answer.get("fix") or {}).items()}
    loud = {int(i) for i in answer.get("loud") or []}
    drop = [[int(a), int(b)] for a, b in answer.get("drop") or []]
    gone = set()
    for a, b in drop:
        gone.update(range(a, b + 1))
    out_words = [dict(w, w=fix.get(i, w["w"]), loud=i in loud)
                 for i, w in enumerate(words) if i not in gone]
    hits, last = [], -HIT_GAP
    for i in sorted(int(i) for i in answer.get("hits") or []):
        at = words[i]["s"]
        if at - last >= HIT_GAP:
            hits.append({"at": at, "sound": "boom", "gain": 0.8})
            last = at
    if hits:
        hits[-1].update(sound="vine_boom", gain=0.9)   # the payoff's
    return {"keep": keeps(words, drop, dur), "words": out_words,
            "popups": [{"at": words[int(p["at"])]["s"],
                        "thing": str(p["thing"]).strip(),
                        "look": str(p.get("look") or "").strip(),
                        "secs": 1.6} for p in answer.get("popups") or []],
            "hits": hits, "line": str(answer.get("line") or "").strip()}


def author_plan(streamer: str, title: str, words: list,
                dur: float | None = None, tries: int = 2) -> dict | None:
    """The brain's edit of this clip, checked; its own problems are fed
    back once. None when no brain answers or it cannot write one that
    draws: the clip is then cut the old way, never from a stock plan."""
    from third_capture import author
    listing = "\n".join(f"{i} [{w['s']:.2f}-{w['e']:.2f}] {w['w']}"
                        for i, w in enumerate(words))
    user = (f"Streamer: {_shown(streamer)}\nClip title: {title}\n\n"
            f"Words (index [start-end] word):\n{listing}")
    said = ""
    tries = max(1, tries)
    for go in range(tries):
        ans = author._call_claude(user + said, PLAN_SYSTEM) \
            or author._call_text_fallback(user + said, PLAN_SYSTEM,
                                          tag="hard_edit")
        if not ans:
            print("[hard_edit] no brain answered", flush=True)
            return None
        why = problems(ans, words)
        if not why:
            return to_plan(ans, words, dur)
        # told once what was wrong; on the last go what can be left
        # out is left out
        fixed = mend(ans, words)
        if go == tries - 1 and not problems(fixed, words):
            print("[hard_edit] plan mended: " + "; ".join(why), flush=True)
            return to_plan(fixed, words, dur)
        print("[hard_edit] plan refused: " + "; ".join(why), flush=True)
        said = ("\n\nYOUR LAST PLAN COULD NOT BE DRAWN: " + "; ".join(why)
                + ". Fix exactly that.")
    return None


# ---- the picture: faces below, what they are looking at on top ------------
FACE_PANEL = 2.4                # the faces' panel is this many face heights
EDGE = 0.05                     # the source's top overlays
FOOT = 0.12                     # its bottom bar: socials, its own captions
MAX_UP = 4.0                    # never blow a panel up past this
PRESENT = 0.35                  # a streamer who jumps about is still there
FACE_MIN = 0.08
NEAR = 3.0                      # face heights: sitting with the lead
GLIMPSED = 0.10                 # a seat-mate the finder caught now and then
STEADY = 2.0                    # as steady as the steadiest, give or take
SWAY_OK = 0.08                  # face heights: a locked-off camera's face
SWAY_SEAT = 0.35                # a seat-mate fidgets; a show's face roams
LIVE = 0.15                     # a live face talks this much of the most


def crops(an: dict | None) -> dict | None:
    """{"top": [x, y, w, h], "bottom": [...]} in source pixels, or None
    when this picture is not a face beside something worth seeing (the
    clip is then cut the old way). The bottom panel holds every face that
    stays; the top is the biggest window of the rest of the frame."""
    if not an:
        return None
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    # cuts in the picture are the GAME's (a face that stays through them
    # is a facecam); a source that cuts between cameras has no face that
    # stays
    if sw <= 0 or sh <= 0 or sw / sh < 1.3:
        return None
    faces = [s for s in an.get("subjects") or []
             if getattr(s, "presence", 0) >= PRESENT
             and s.med_h() >= FACE_MIN * sh]
    # A LIVE face talks. A face in the game or on a poster is found just
    # as well and never moves its mouth (the GTA 6 trailer, 2026-12-15:
    # two characters at presence 1.0, talk 11, beside the streamers at
    # 2,600): the panel is built round the ones that do.
    seen = [s for s in an.get("subjects") or []
            if getattr(s, "presence", 0) >= GLIMPSED
            and s.med_h() >= FACE_MIN * sh]
    most = max((f.talk for f in faces), default=0.0)
    faces = [f for f in faces if most > 0 and f.talk >= LIVE * most]
    if not faces:
        return None
    # THE STREAMER, NOT WHO THEY ARE WATCHING. A facecam is a locked-off
    # camera: its face holds its place. A face on the show they watch
    # moves with that show's camera and often talks the most (Cinna's
    # award-show watch-along, dry run 49718759384: the panel was built
    # round the winner at the microphone). So the lead is the one who
    # talks most AMONG THE STEADY; a second cam across the frame (a
    # call, a guest) is steady too and stays in the picture above
    def sway(f):
        return f.jitter() / max(f.med_h(), 1.0)
    least = min(sway(f) for f in faces)
    steady = [f for f in faces if sway(f) <= max(least * STEADY, SWAY_OK)]
    lead = max(steady, key=lambda f: f.talk)
    near = NEAR * lead.med_h()
    # whoever sits WITH them is in the panel, a friend the face finder
    # only caught now and then included (they talk:
    # a face in the game beside the cam never does)
    faces = [f for f in seen
             if f is lead or (f.talk >= LIVE * lead.talk
                              and sway(f) <= SWAY_SEAT
                              and abs(f.cx - lead.cx) <= near
                              and abs(f.cy - lead.cy) <= near)]
    asp_b, asp_t = W / BOT_H, W / TOP_H
    big = max(f.med_h() for f in faces)
    x0 = min(f.cx - f.med_h() * 0.6 for f in faces)
    x1 = max(f.cx + f.med_h() * 0.6 for f in faces)
    y0 = min(f.cy - f.med_h() * 0.75 for f in faces)
    y1 = max(f.cy + f.med_h() * 0.75 for f in faces)
    bh = max(big * FACE_PANEL, (y1 - y0) * 1.15, (x1 - x0) * 1.08 / asp_b)
    bh = min(bh, float(sh))
    bw = bh * asp_b
    if bw > sw * 0.62 or W / bw > MAX_UP:
        return None                 # the faces ARE the frame, or a speck
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + big * 0.15
    bx = min(max(cx - bw / 2, 0.0), sw - bw)
    by = min(max(cy - bh / 2, 0.0), sh - bh)
    # the rest of the frame: beside the faces, or above them
    top_y0, top_y1 = sh * EDGE, sh * (1 - FOOT)
    spans = [(bx + bw, float(sw), top_y0, top_y1),      # right of the faces
             (0.0, bx, top_y0, top_y1),                 # left of them
             (0.0, float(sw), top_y0, by)]              # above them
    best = None
    for a, b, c, d in spans:
        w, h = b - a, d - c
        if w <= 0 or h <= 0:
            continue
        tw = min(w, h * asp_t)
        th = tw / asp_t
        if best is None or tw * th > best[0]:
            best = (tw * th, a + (w - tw) / 2, c + (h - th) / 2, tw, th)
    if best is None or W / best[3] > MAX_UP:
        return None
    _, tx, ty, tw, th = best

    def box(x, y, w, h):
        w, h = int(w) // 2 * 2, int(h) // 2 * 2
        return [int(x), int(y), w, h]
    return {"top": box(tx, ty, tw, th), "bottom": box(bx, by, bw, bh),
            "lead": [float(lead.cx), float(lead.cy), float(lead.med_h())]}


MAX_TOP_H = 1200                # the faces' panel is never under 720 tall


def to_the_cam(cr: dict, rect: tuple | None) -> dict:
    """The same crops with the faces' panel ENDING WHERE THE FACECAM
    ENDS. A small cam in a corner is shorter than the panel built round
    its faces, and the panel then carried a strip of the show under it
    (Cinna, 2026-12-16). The panel is cut at the cam's own bottom edge,
    drawn as tall as that makes it, and the picture above gets the rest
    of the frame. Unchanged when no edge was found or it is not short."""
    if not rect or "bottom" not in cr or "lead" not in cr:
        return cr
    bx, by, bw, bh = cr["bottom"]
    cx, cy, fh = cr["lead"]
    floor = int(rect[3])
    if not (cy + fh * 0.8 <= floor < by + bh - 4):
        return cr
    nbh = (floor - by) // 2 * 2
    bot_h = int(W * nbh / bw) // 2 * 2
    top_h = H - bot_h
    if nbh <= 0 or top_h > MAX_TOP_H:
        return cr
    tx, ty, tw, th = cr["top"]
    ntw = min(tw, int(th * W / top_h)) // 2 * 2
    nth = min(th, int(ntw * top_h / W)) // 2 * 2
    return dict(cr, bottom=[bx, by, bw, nbh],
                top=[tx + (tw - ntw) // 2, ty + (th - nth) // 2, ntw, nth],
                top_h=top_h)


def full(an: dict | None) -> dict | None:
    """{"full": [x, y, w, h], "aim_x": 0..1} for a source with no facecam
    to stack: the tallest 9:16 window, over the face that talks most when
    there is one, else over the middle. None when the picture cannot be
    read at all."""
    if not an:
        return None
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    if sw <= 0 or sh <= 0:
        return None
    w = min(float(sw), sh * W / H)
    h = min(float(sh), w * H / W)
    faces = [s for s in an.get("subjects") or []
             if getattr(s, "presence", 0) >= PRESENT
             and s.med_h() >= FACE_MIN * sh]
    most = max((f.talk for f in faces), default=0.0)
    live = [f for f in faces if most > 0 and f.talk >= LIVE * most]
    cx = max(live, key=lambda f: f.talk).cx if live else sw / 2.0
    x = min(max(cx - w / 2, 0.0), sw - w)
    y = (sh - h) / 2
    aim = (cx - x) / w if w else 0.5
    out = {"full": [int(x), int(y), int(w) // 2 * 2, int(h) // 2 * 2],
           "aim_x": round(float(min(max(aim, 0.0), 1.0)), 3)}
    # THE WORDS ARE NEVER ON THE FACE: when the one who talks sits where
    # the words go, the words go above their head (or, with no room
    # there, under their chin)
    if live:
        f = max(live, key=lambda f: f.talk)
        k = H / h
        top, bot = (f.cy - y - f.med_h() * 0.7) * k, (f.cy - y + f.med_h() * 0.7) * k
        if top - WORD_ROOM < FULL_WORDS_Y < bot + WORD_ROOM:
            above = top - WORD_ROOM
            out["words_y"] = int(above if above >= 260
                                 else min(bot + WORD_ROOM, LINE_Y - 150))
    return out


def make(raw: Path, out: Path, *, streamer: str, title: str, words: list,
         credit: str, work: Path, start: float = 0.0, end: float = 0.0,
         an: dict | None = None) -> dict | None:
    """The whole hard edit of one clip: plan, picture, pictures of what is
    named, render. Returns a ledger shaped like `clip_edit.edit`'s, or None
    with the reason printed: the caller then cuts the clip the old way.
    NEVER raises."""
    try:
        from third_capture import shot_plan
        ws = [w for w in words or []
              if w["s"] >= start and (not end or w["e"] <= end)]
        if len(ws) < 12:
            print("[hard_edit] too few words to edit around", flush=True)
            return None
        an = an if an is not None else shot_plan.analyze(Path(raw))
        cr = crops(an)
        if cr is not None:
            try:
                cam = max(an["subjects"], key=lambda f: -abs(
                    f.cx - cr["lead"][0]) - abs(f.cy - cr["lead"][1]))
                cr = to_the_cam(cr, shot_plan.cam_rect(
                    Path(raw), cam, an["sw"], an["sh"],
                    float(an.get("dur") or end or 0)))
            except Exception:  # noqa: BLE001
                pass
        if cr is None:
            # no facecam to stack: the same edit on ONE full-frame
            # picture (the old cut letterboxed these, and the QA refused
            # them as "a thin 16:9 strip": dry run 49718759384)
            cr = full(an)
        if cr is None:
            print("[hard_edit] the picture could not be read", flush=True)
            return None
        plan = author_plan(streamer, title, ws, dur=end or None)
        if plan is None:
            return None
        plan.update(cr)
        try:
            from third_capture import clip_edit
            plan["own_captions"] = bool(clip_edit.own_captions(Path(raw), ws))
        except Exception:  # noqa: BLE001
            plan["own_captions"] = False
        if plan["own_captions"]:
            print("[hard_edit] the video captions itself: no word captions",
                  flush=True)
            if "full" in cr:
                # the stream's captions sit low in its own frame, and on
                # one full picture that is where our line goes: the line
                # moves to the top (the QA, dry run 49769092657: "the
                # hook line is drawn on top of the source video's own
                # burned-in captions"). A stack leaves the source's foot
                # out of both panels.
                plan["line_y"] = LINE_TOP_Y
        from third_capture import names
        shown_name = names.display(streamer)
        if shown_name and shown_name.lower() != str(streamer).lower() \
                or shown_name != streamer:
            import re as _re
            plan["line"] = _re.sub(_re.escape(str(streamer)), shown_name,
                                   plan["line"], flags=_re.I)
        shown = []
        for p in plan["popups"]:
            try:
                from funnel import find_image
                got = find_image.find(p["thing"], p.get("look") or "",
                                      work=work, title=title, about=streamer)
            except Exception as e:  # noqa: BLE001
                got = None
                print(f"[hard_edit] no picture of {p['thing']!r} "
                      f"({type(e).__name__})", flush=True)
            if got and got.get("path"):
                shown.append(dict(p, image=str(got["path"]),
                                  source=got.get("source")))
        plan["popups"] = shown
        led = render(Path(raw), plan, Path(out), Path(work) / "hard_edit")
        keep = plan["keep"]
        final = []
        for w in plan["words"]:
            s, e = out_time(keep, w["s"]), out_time(keep, w["e"])
            if s is not None:
                final.append({"w": w["w"], "s": round(s, 2),
                              "e": round(e if e is not None else s + 0.3, 2)})
        print(f"[hard_edit] {led['secs']}s, {led['cuts']} cuts, "
              f"{led['source_secs_cut']}s cut out, "
              f"{len(shown)} popups, {len(plan['hits'])} hits", flush=True)
        return {"kind": "twitch_clip", "credit": credit,
                "render_level": "hard_edit",
                "cut": [keep[0][0], keep[-1][1]],
                "duration_s": led["secs"], "opening_trim_s": 0.0,
                "closing_trim_s": 0.0, "caption_words": len(final),
                "hook": plan["line"],
                "reframe": ("hard_edit_full" if "full" in cr
                            else "hard_edit_stack"),
                "music": [], "auto_edit": True, "final_words": final,
                "hard_edit": {"keep": keep, **cr, **led,
                              "hits": [h["at"] for h in plan["hits"]],
                              "popups": [{"thing": p["thing"],
                                          "source": p.get("source")}
                                         for p in shown]}}
    except Exception as e:  # noqa: BLE001
        print(f"::warning::[hard_edit] failed ({type(e).__name__}: {e}) "
              f"- the clip is cut the old way", flush=True)
        return None


def _shown(streamer: str) -> str:
    from third_capture import names
    return names.display(streamer) or streamer
