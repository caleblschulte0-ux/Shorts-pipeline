"""THE LOOK OF THE PICTURE (caaleb 2026-12-12: "can we start testing some new looks"). A finished frame is graded the
way a film is: a tone curve, split toning (the colour of the shadows against the highlights), saturation, a bloom of
the bright parts, a vignette and a fine grain. A story picks its look in script.json `grade` (one name from LOOKS);
assemble.py grades every frame with it before the encode. No `grade`: the frames as rendered, unchanged.

usage: python grade.py sheet IN.png OUT.png      the frame in every look, side by side, named
       python grade.py one LOOK IN.png OUT.png
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

LOOKS = {
    # name: contrast (S-curve strength), saturation, shadow tint, highlight tint, bloom, vignette, grain, exposure
    "as rendered": dict(),
    "film":    dict(curve=0.35, sat=0.95, shadow=(-0.015, 0.01, 0.03), high=(0.03, 0.012, -0.02), bloom=0.18, vig=0.28, grain=0.018, exp=1.0),
    "feature": dict(curve=0.25, sat=1.18, shadow=(0.02, 0.0, 0.03), high=(0.03, 0.02, 0.0), bloom=0.28, vig=0.16, grain=0.0, exp=1.05),
    "moody":   dict(curve=0.55, sat=0.72, shadow=(-0.02, 0.0, 0.035), high=(0.0, 0.01, 0.02), bloom=0.1, vig=0.42, grain=0.022, exp=0.92),
    "golden":  dict(curve=0.3, sat=1.08, shadow=(0.01, -0.005, 0.02), high=(0.07, 0.03, -0.04), bloom=0.3, vig=0.25, grain=0.012, exp=1.03),
}


def grade(img, look, seed=0):
    """`img` a PIL RGB image; returns it graded in `look`"""
    p = LOOKS[look]
    if not p: return img
    a = np.asarray(img).astype(np.float32) / 255.0
    a = np.clip(a * p.get("exp", 1.0), 0, 1)
    if p.get("bloom"):                                     # the bright parts glow into their surroundings
        hi = np.clip((a - 0.7) / 0.3, 0, 1) * a
        h = Image.fromarray((hi * 255).astype(np.uint8)); r = max(4, img.width // 40)
        b = np.asarray(h.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255.0
        a = 1 - (1 - a) * (1 - b * p["bloom"] * 2.2)          # screen
    c = p.get("curve", 0.0)                                # an S-curve around mid grey
    if c: a = a + c * (a - a * a) * (2 * a - 1) * 2.0
    lum = (a * np.array([0.2126, 0.7152, 0.0722])).sum(-1, keepdims=True)
    a = lum + (a - lum) * p.get("sat", 1.0)
    sh = np.array(p.get("shadow", (0, 0, 0))); hg = np.array(p.get("high", (0, 0, 0)))
    a = a + sh * (1 - lum) ** 2 + hg * lum ** 2
    if p.get("vig"):
        h_, w_ = a.shape[:2]; yy, xx = np.mgrid[0:h_, 0:w_]
        d = np.sqrt(((xx - w_ / 2) / (w_ / 2)) ** 2 * 0.8 + ((yy - h_ / 2) / (h_ / 2)) ** 2)
        a = a * (1 - p["vig"] * np.clip(d - 0.35, 0, 1) ** 1.6)[..., None]
    if p.get("grain"):
        a = a + np.random.default_rng(seed).normal(0, p["grain"], a.shape[:2])[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def sheet(src, out):
    im = Image.open(src).convert("RGB"); names = list(LOOKS)
    w, h = im.size; S = Image.new("RGB", (w * len(names) + 10 * (len(names) - 1), h + 70), (18, 18, 18))
    try: f = ImageFont.truetype("DejaVuSans-Bold.ttf", max(20, w // 16))
    except OSError: f = ImageFont.load_default()
    for k, n in enumerate(names):
        S.paste(grade(im, n), (k * (w + 10), 70))
        ImageDraw.Draw(S).text((k * (w + 10) + 12, 14), f"{k + 1}. {n}", fill=(240, 240, 240), font=f)
    S.save(out)


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "sheet": sheet(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 5 and sys.argv[1] == "one": grade(Image.open(sys.argv[3]).convert("RGB"), sys.argv[2]).save(sys.argv[4])
    else: sys.exit(__doc__)
