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
    tx, ty, tw, th = plan["top"]
    bx, by, bw, bh = plan["bottom"]

    # 1. the stack, on the source's own clock, the faces punching in
    z = "1" + "".join(
        f"+{HIT_ZOOM}*between(t,{h['at']:.2f},{h['at'] + HIT_S:.2f})"
        f"*exp(-2.2*(t-{h['at']:.2f}))" for h in plan.get("hits", []))
    stack = (f"[0:v]split[a][b];"
             f"[a]crop={tw}:{th}:{tx}:{ty},scale={W}:{TOP_H},{plan.get('top_look', 'null')},setsar=1[top];"
             f"[b]crop={bw}:{bh}:{bx}:{by},"
             f"scale=w='trunc({W}*({z})/2)*2':h='trunc({BOT_H}*({z})/2)*2'"
             f":eval=frame,crop={W}:{BOT_H},setsar=1[bot];"
             f"[top][bot]vstack,fps={FPS}[v]")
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
    caps = captions(plan.get("words", []), keep)
    sub = ass(caps, work / "words.ass", TOP_H)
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
