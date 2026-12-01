"""Render the NPCF B-look video: python -m tools.npcf.brender plan.json out.mp4"""
import json, subprocess, sys, types, os
from multiprocessing import Pool
import cairo
from PIL import Image, ImageDraw, ImageFont
from data_learning import illustrated as I, subject_scenes as S
from tools.npcf import bscenes as B
W, H, FPS, XF = 1080, 1920, 30, 0.3
INS = types.SimpleNamespace(items=[types.SimpleNamespace(label="kids", value=43)], title="NPCF", topic="childhood cancer", unit="")
CAPF = ImageFont.truetype("/home/user/shorts-pipeline/assets/fonts/Inter-Bold.ttf", 66)
plan = json.load(open(sys.argv[1])); OUT = sys.argv[2]; TMP = OUT + ".parts"; os.makedirs(TMP, exist_ok=True)
CAP_STOP = plan["shots"][-1]["start"] + 0.7


def wrap(txt, d):
    words, lines, cur = txt.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=CAPF) <= W - 180: cur = t
        else: lines.append(cur); cur = w
    return lines + ([cur] if cur else [])


def caption(im, T):
    if T >= CAP_STOP: return im
    for c in plan["captions"]:
        if c["start"] <= T < c["end"]:
            al = min(1, (T - c["start"]) / 0.1, (c["end"] - T) / 0.1)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
            ls = wrap(c["text"], d); y = 1660 - (len(ls) - 1) * 42
            for ln in ls:
                d.text((W // 2, y), ln, font=CAPF, fill=(255, 255, 255, int(255 * al)), stroke_width=7, stroke_fill=(0, 0, 0, int(230 * al)), anchor="mm"); y += 84
            im = Image.alpha_composite(im, lay)
    return im


def shot(k):
    s = plan["shots"][k]; last = k == len(plan["shots"]) - 1
    dur = s["end"] - s["start"] + (0 if last else XF); n = int(round(dur * FPS))
    path = f"{TMP}/{k:02d}.mp4"
    pr = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    clock = {}; body = s["end"] - s["start"]
    for f in range(n):
        t = f / FPS; T = s["start"] + t
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); cr = cairo.Context(surf)
        def host(role, x, fy, h, beat=0, _cr=cr, _f=f, _t=t, **kw):
            S.place_host(_cr, role, S.act_phase(clock, (role, int(beat)), _f), INS, x, fy, h, _t, False, **kw)
        with I.text_layer(cr):
            B.SCENES[k](cr, t, min(1.0, t / body), host)
            I.finish(cr, I.FINISH)
        if k < len(plan["shots"]) - 1: S.caption_scrim(cr)
        surf.flush()
        im = Image.frombuffer("RGBA", (W, H), bytes(surf.get_data()), "raw", "BGRA", 0, 1).copy()
        im = caption(im, T)
        if T < 0.4: im = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), im, T / 0.4)
        pr.stdin.write(im.tobytes())
    pr.stdin.close(); pr.wait(); return path


if __name__ == "__main__":
    ks = list(range(len(plan["shots"])))
    with Pool(min(8, os.cpu_count())) as p: parts = p.map(shot, ks)
    args = []; [args.extend(["-i", x]) for x in parts]
    fc = []; prev = "[0:v]"
    for k in range(1, len(parts)):
        o = f"[x{k}]"; fc.append(f"{prev}[{k}:v]xfade=transition=fade:duration={XF}:offset={plan['shots'][k]['start']:.3f}{o}"); prev = o
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, "-filter_complex", ";".join(fc), "-map", prev, "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30", OUT + ".silent.mp4"], check=True)
    total = plan["total"]; m = plan["music"]; vo = int(plan["voice_offset"] * 1000)
    af = (f"[1:a]atrim=start={m.get('offset', 0)},asetpts=PTS-STARTPTS,volume={m['vol']},afade=t=in:d=1.5,afade=t=out:st={total - 2.5}:d=2.5[m];"
          f"[0:a]adelay={vo}|{vo},apad,asplit[v][vs];[m][vs]sidechaincompress=threshold=0.04:ratio=3:attack=40:release=500[md];"
          f"[v][md]amix=inputs=2:duration=longest:normalize=0,atrim=0:{total},loudnorm=I=-15:TP=-1.5:LRA=11[a]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", plan["audio"], "-i", m["file"], "-i", OUT + ".silent.mp4", "-filter_complex", af,
                    "-map", "2:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", OUT], check=True)
    print("done", OUT)
