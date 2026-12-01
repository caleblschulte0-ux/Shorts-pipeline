"""The NPCF storybook, drawn in the explainer's B-look (data_learning.subject_scenes kit): Maya's story and the
foundation's facts, scene by scene, with Data in each. Scenes have the kit's contract: scene(cr, t, u, host)."""
from __future__ import annotations
import math, random
import cairo
from shared import look
from data_learning import illustrated as I
from data_learning.illustrated import W, H, clamp, ease, pop, seg, glow, text, _c
from data_learning.illustrated import solid, box, cylinder, disc, contact_shadow, haze, vignette
from data_learning.subject_scenes import vgrad, fit_readout, cast_shadow, P

INK = (24, 22, 34)
SKIN = (150, 96, 66)
SKIN_LIT = (184, 126, 92)
PJ = (96, 176, 128)
CAPE = (214, 46, 52)
BUNNY = (246, 242, 236)


# ------------------------------------------------------------------------------------------------ drawing helpers
def limb(cr, pts, w, rgb):
    """an outlined round-capped limb through pts"""
    cr.save(); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_join(cairo.LINE_JOIN_ROUND)
    for lw, col in ((w + 5, INK), (w, rgb)):
        cr.move_to(*pts[0])
        for p in pts[1:]: cr.line_to(*p)
        cr.set_line_width(lw); cr.set_source_rgba(*_c(col)); cr.stroke()
    cr.restore()


def blob(cr, pts, rgb, finish="matte", a=1.0):
    """a smooth closed shape through pts (Catmull-Rom), lit"""
    n = len(pts); cr.move_to(*pts[0])
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        cr.curve_to(*c1, *c2, *p2)
    cr.close_path(); solid(cr, rgb, finish=finish, a=a)


def star(cr, x, y, r, rgb, a=1.0):
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5; rr = r if i % 2 == 0 else r * 0.45
        (cr.move_to if i == 0 else cr.line_to)(x + rr * math.cos(ang), y + rr * math.sin(ang))
    cr.close_path(); cr.set_source_rgba(*_c(rgb, a)); cr.fill()


def face(cr, x, y, s, mood="smile", look_dx=0.0, blink=False):
    """eyes, brows, mouth on a head centred at (x, y) of radius 52*s"""
    ex = 19 * s; ey = y - 2 * s
    for sx in (-1, 1):
        cx = x + sx * ex + look_dx * 4 * s
        if blink or mood == "asleep":
            cr.set_line_width(3.5 * s); cr.set_source_rgba(*_c(INK)); cr.arc(cx, ey + 2 * s, 7 * s, 0.15 * math.pi, 0.85 * math.pi); cr.stroke()
        else:
            cr.save(); cr.translate(cx, ey); cr.scale(1, 1.25); cr.arc(0, 0, 7.5 * s, 0, 2 * math.pi); cr.restore()
            cr.set_source_rgba(*_c(INK)); cr.fill()
            cr.arc(cx + 2.5 * s, ey - 3.5 * s, 2.6 * s, 0, 2 * math.pi); cr.set_source_rgba(1, 1, 1, 0.95); cr.fill()
        # brows
        cr.set_line_width(3 * s); cr.set_source_rgba(*_c(INK, 0.8))
        tilt = {"sad": 0.5, "tired": 0.4, "worried": 0.45}.get(mood, 0.0)
        cr.move_to(cx - 8 * s, ey - 16 * s + sx * tilt * 6 * s * (-1)); cr.line_to(cx + 8 * s, ey - 16 * s - sx * tilt * 6 * s * (-1)); cr.stroke()
    glow(cr, x - 30 * s, y + 14 * s, 13 * s, (236, 110, 110), 0.45); glow(cr, x + 30 * s, y + 14 * s, 13 * s, (236, 110, 110), 0.45)
    cr.set_source_rgba(*_c(INK)); cr.set_line_width(3.5 * s)
    my = y + 22 * s
    if mood in ("smile", "grin", "joy"):
        r = 13 * s if mood != "joy" else 15 * s
        if mood == "joy":
            cr.arc(x, my - 6 * s, r, 0.05 * math.pi, 0.95 * math.pi); cr.close_path(); cr.set_source_rgba(*_c((120, 30, 40))); cr.fill_preserve()
            cr.set_source_rgba(*_c(INK)); cr.stroke()
        else:
            cr.arc(x, my - 10 * s, r, 0.2 * math.pi, 0.8 * math.pi); cr.stroke()
    elif mood in ("sad", "tired", "worried"):
        cr.arc(x, my + 10 * s, 10 * s, 1.2 * math.pi, 1.8 * math.pi); cr.stroke()
    elif mood == "asleep":
        cr.arc(x, my - 2 * s, 5 * s, 0.1 * math.pi, 0.9 * math.pi); cr.stroke()
    elif mood == "wonder":
        cr.save(); cr.translate(x, my); cr.scale(1, 1.3); cr.arc(0, 0, 5 * s, 0, 2 * math.pi); cr.restore(); cr.set_source_rgba(*_c((120, 30, 40))); cr.fill()


def head(cr, x, y, s, hair=False, mood="smile", look_dx=0.0, blink=False):
    for sx in (-1, 1): disc(cr, x + sx * 50 * s, y + 4 * s, 11 * s, SKIN)
    if hair:                                                   # short bouncy curls (Maya at ten)
        rnd = random.Random(3)
        for i in range(22):
            a = math.pi * (0.95 + 1.1 * i / 21); r = 52 * s + rnd.uniform(4, 12) * s
            disc(cr, x + r * math.cos(a), y + r * math.sin(a) * 0.95, rnd.uniform(15, 21) * s, (34, 24, 26))
    cr.arc(x, y, 52 * s, 0, 2 * math.pi); solid(cr, SKIN)
    if not hair:                                               # the bald crown catches the light
        glow(cr, x - 16 * s, y - 30 * s, 20 * s, (255, 220, 190), 0.35)
    else:
        for i in range(9):
            a = math.pi * (1.1 + 0.8 * i / 8); disc(cr, x + 46 * s * math.cos(a), y + 44 * s * math.sin(a), 15 * s, (34, 24, 26))
    face(cr, x, y, s, mood, look_dx, blink)


def maya(cr, x, fy, s, t, pose="stand", cape=True, hair=False, mood="smile", flutter=1.0, arm_l=None, arm_r=None,
         run=0.0, bunny=False, look_dx=0.0, bob=0.0):
    """Maya, feet at (x, fy), about 310*s tall. pose: stand | run. arm_l/arm_r: hand points (absolute) or None."""
    sw = math.sin(t * 2 * math.pi * 2.2) if pose == "run" else 0.0
    fy = fy - abs(sw) * 10 * s * run - bob
    hip = (x, fy - 112 * s); sh_y = fy - 205 * s; hy = fy - 262 * s
    contact_shadow(cr, x, fy + abs(sw) * 10 * s * run + bob, 110 * s, a=0.35)
    # the cape, behind everything: from the shoulders, out behind her
    if cape:
        wave = math.sin(t * 6.0) * 14 * s * flutter
        back = -1 if pose == "run" else 1
        tail = 150 * s * (0.5 + 0.5 * flutter)
        pts = [(x - 40 * s, sh_y + 4 * s), (x + 40 * s, sh_y + 4 * s), (x + 52 * s + back * 20 * s, fy - 60 * s + wave),
               (x - back * tail - 10 * s, fy - 40 * s - tail * 0.35 + wave * 1.4), (x - back * tail * 0.6 - 50 * s, fy - 120 * s + wave)]
        if pose == "run":
            pts = [(x + 30 * s, sh_y + 6 * s), (x - 30 * s, sh_y + 2 * s), (x - 90 * s, sh_y + 20 * s + wave),
                   (x - 210 * s, sh_y + 40 * s + wave * 1.6), (x - 190 * s, fy - 80 * s - wave), (x - 60 * s, fy - 90 * s)]
        blob(cr, pts, CAPE)
    # legs
    if pose == "run":
        for k, ph in ((0, sw), (1, -sw)):
            kx = x + ph * 40 * s; ky = fy - 55 * s; fx = x + ph * 70 * s - (10 * s if ph < 0 else 0); fyy = fy - (20 * s if ph < 0 else 0)
            limb(cr, [(x + (k - 0.5) * 22 * s, hip[1]), (kx, ky), (fx, fyy)], 26 * s, PJ)
            disc(cr, fx + 8 * s, fyy + 4 * s, 13 * s, (238, 238, 240))
    else:
        for sx in (-1, 1):
            limb(cr, [(x + sx * 18 * s, hip[1]), (x + sx * 20 * s, fy - 10 * s)], 28 * s, PJ)
            disc(cr, x + sx * 22 * s, fy - 4 * s, 14 * s, (238, 238, 240))
    # body: pajama top with little stars
    blob(cr, [(x - 44 * s, sh_y), (x + 44 * s, sh_y), (x + 50 * s, hip[1] + 8 * s), (x, hip[1] + 14 * s), (x - 50 * s, hip[1] + 8 * s)], PJ)
    for (dx, dy) in ((-20, -70), (18, -50), (-4, -28), (24, -88), (-28, -38)):
        star(cr, x + dx * s, fy + (dy - 100) * s, 6 * s, (255, 226, 120), 0.95)
    if cape:                                                   # the knot at her neck
        disc(cr, x, sh_y + 6 * s, 12 * s, CAPE)
    # arms
    for side, hand in ((-1, arm_l), (1, arm_r)):
        shp = (x + side * 40 * s, sh_y + 12 * s)
        if hand is None:
            sws = (sw * side) if pose == "run" else 0.0
            hand = (shp[0] + side * 12 * s + sws * 50 * s, shp[1] + 80 * s - abs(sws) * 20 * s)
        el = ((shp[0] + hand[0]) / 2 + side * 12 * s, (shp[1] + hand[1]) / 2 + 6 * s)
        limb(cr, [shp, el, hand], 22 * s, PJ)
        disc(cr, hand[0], hand[1], 12 * s, SKIN)
    if bunny:
        bunny_toy(cr, x + 8 * s, sh_y + 60 * s, s * 0.9)
    head(cr, x, hy, s, hair=hair, mood=mood, look_dx=look_dx, blink=(int(t * 10) % 37 == 0))
    return dict(hip=hip, shoulder_y=sh_y, head=(x, hy))


def bunny_toy(cr, x, y, s):
    for sx in (-1, 1):
        blob(cr, [(x + sx * 10 * s, y - 40 * s), (x + sx * 22 * s, y - 95 * s), (x + sx * 30 * s, y - 92 * s), (x + sx * 24 * s, y - 38 * s)], BUNNY)
    cr.arc(x, y - 30 * s, 26 * s, 0, 2 * math.pi); solid(cr, BUNNY)
    cr.arc(x, y + 14 * s, 30 * s, 0, 2 * math.pi); solid(cr, BUNNY)
    for sx in (-1, 1): disc(cr, x + sx * 9 * s, y - 32 * s, 3.5 * s, INK)
    disc(cr, x, y - 24 * s, 3 * s, (236, 130, 150))


def person(cr, x, fy, s, scrub=(90, 150, 200), skin=(222, 178, 140), arms_up=0.0, hair=(70, 50, 40), t=0.0,
           hands=None, long_hair=False, coat=False, mood="smile", pants=None, look_dx=0.0):
    """a grown-up drawn like Maya (a nurse, her mom, a scientist), feet at (x, fy), about 400*s tall.
    hands: two canvas points the hands hold (a pole, a blanket hem, a beaker), else arms_up 0..1 cheers."""
    contact_shadow(cr, x, fy, 120 * s, a=0.3)
    legc = pants or _mix(scrub, (40, 40, 50), 0.35)
    for sx in (-1, 1):
        limb(cr, [(x + sx * 18 * s, fy - 160 * s), (x + sx * 20 * s, fy - 10 * s)], 30 * s, legc)
        disc(cr, x + sx * 24 * s, fy - 4 * s, 15 * s, (60, 56, 64))
    if long_hair:
        blob(cr, [(x - 56 * s, fy - 380 * s), (x + 56 * s, fy - 380 * s), (x + 62 * s, fy - 260 * s), (x - 62 * s, fy - 260 * s)], hair)
    body = (240, 242, 246) if coat else scrub
    blob(cr, [(x - 52 * s, fy - 300 * s), (x + 52 * s, fy - 300 * s), (x + 60 * s, fy - 130 * s), (x, fy - 120 * s), (x - 60 * s, fy - 130 * s)], body)
    if coat:
        cr.set_source_rgba(*_c(scrub)); cr.move_to(x - 16 * s, fy - 300 * s); cr.line_to(x, fy - 250 * s); cr.line_to(x + 16 * s, fy - 300 * s); cr.close_path(); cr.fill()
        cr.set_source_rgba(*_c((190, 196, 206))); cr.set_line_width(3 * s); cr.move_to(x, fy - 250 * s); cr.line_to(x, fy - 125 * s); cr.stroke()
    for k, sx in enumerate((-1, 1)):
        sh = (x + sx * 46 * s, fy - 285 * s)
        if hands:
            hx, hy = hands[k]
            d = math.hypot(hx - sh[0], hy - sh[1]); sag = max(0.0, 230 * s - d) * 0.35
            el = ((sh[0] + hx) / 2 + sx * sag * 0.6, (sh[1] + hy) / 2 + sag)
        else:
            wav = math.sin(t * 8 + sx) * 0.15 * arms_up
            hx = x + sx * (70 + 20 * arms_up) * s; hy = fy - (170 + 220 * arms_up) * s + wav * 60 * s
            el = (x + sx * (62 + 10 * arms_up) * s, fy - (230 + 110 * arms_up) * s)
        limb(cr, [sh, el, (hx, hy)], 24 * s, body)
        disc(cr, hx, hy, 14 * s, skin)
    disc(cr, x - 46 * s, fy - 350 * s, 10 * s, skin); disc(cr, x + 46 * s, fy - 350 * s, 10 * s, skin)
    cr.arc(x, fy - 352 * s, 47 * s, 0, 2 * math.pi); solid(cr, skin)
    cr.arc(x, fy - 360 * s, 49 * s, math.pi * 1.02, math.pi * 1.98); cr.close_path(); cr.set_source_rgba(*_c(hair)); cr.fill()
    if long_hair: disc(cr, x, fy - 410 * s, 24 * s, hair)
    face(cr, x, fy - 345 * s, 0.85 * s, mood, look_dx, blink=(int(t * 10 + x) % 41 == 0))


def _mix(a, b, k): return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def iv_pole(cr, x, fy, s, bag=(150, 210, 240)):
    cr.set_source_rgba(*_c((150, 156, 166))); cr.set_line_width(7 * s)
    cr.move_to(x, fy - 6 * s); cr.line_to(x, fy - 420 * s); cr.stroke()
    cr.move_to(x - 40 * s, fy - 400 * s); cr.line_to(x + 40 * s, fy - 400 * s); cr.stroke()
    for dx in (-40, 0, 40): disc(cr, x + dx * s, fy, 8 * s, (60, 62, 70))
    blob(cr, [(x - 30 * s, fy - 395 * s), (x + 4 * s, fy - 395 * s), (x + 8 * s, fy - 320 * s), (x - 12 * s, fy - 300 * s), (x - 34 * s, fy - 320 * s)], bag, finish="glass")
    cr.set_source_rgba(*_c((200, 220, 235), 0.8)); cr.set_line_width(3 * s)
    cr.move_to(x - 12 * s, fy - 300 * s); cr.curve_to(x - 20 * s, fy - 200 * s, x + 40 * s, fy - 200 * s, x + 60 * s, fy - 190 * s); cr.stroke()


def hospital_bed(cr, x, y, w, s, sheet=(232, 238, 244), blanket=PJ):
    """a hospital bed seen three-quarter: frame, mattress, pillow; returns the mattress top y"""
    contact_shadow(cr, x + w / 2, y, w * 1.1, a=0.35)
    for dx in (12, w - 24):
        cr.rectangle(x + dx * 1.0, y - 120 * s, 10 * s, 120 * s); solid(cr, (170, 176, 188), finish="metal")
    box(cr, x, y - 110 * s, w, 50 * s, (186, 192, 204), depth=60 * s, finish="metal")
    box(cr, x + 6 * s, y - 160 * s, w - 12 * s, 50 * s, sheet, depth=56 * s)
    cr.rectangle(x - 8 * s, y - 300 * s, 16 * s, 300 * s); solid(cr, (170, 176, 188), finish="metal")     # head rail
    return y - 160 * s


def window(cr, x, y, w, h, sky, night=False, t=0.0):
    cr.rectangle(x - 14, y - 14, w + 28, h + 28); solid(cr, (236, 232, 224))
    cr.save(); cr.rectangle(x, y, w, h); cr.clip()
    vgrad(cr, sky, y, y + h, x, x + w)
    if night:
        rnd = random.Random(7)
        for i in range(40):
            sx_, sy_ = x + rnd.uniform(0, w), y + rnd.uniform(0, h * 0.8)
            disc(cr, sx_, sy_, rnd.uniform(1.2, 2.8), (255, 250, 220)) if (int(t * 3 + i) % 9) else None
        disc(cr, x + w * 0.72, y + h * 0.28, 46, (250, 244, 214)); glow(cr, x + w * 0.72, y + h * 0.28, 120, (220, 230, 255), 0.35)
    cr.restore()
    cr.set_source_rgba(*_c((236, 232, 224))); cr.set_line_width(12)
    cr.move_to(x + w / 2, y); cr.line_to(x + w / 2, y + h); cr.move_to(x, y + h / 2); cr.line_to(x + w, y + h / 2); cr.stroke()


def room(cr, wall=((0.0, (196, 220, 214)), (1.0, (150, 186, 180))), floor=((0.0, (196, 188, 172)), (1.0, (120, 112, 100))), fy=1300):
    vgrad(cr, list(wall), 0, fy)
    vgrad(cr, list(floor), fy, H)
    cr.rectangle(0, fy - 26, W, 26); solid(cr, (230, 226, 214))
    cr.save(); cr.rectangle(0, fy, W, H - fy); cr.clip(); cr.set_source_rgba(0, 0, 0, 0.06); cr.set_line_width(3)
    for i in range(16): cr.move_to(540 + (i - 8) * 60, fy); cr.line_to(540 + (i - 8) * 260, H)
    cr.stroke(); cr.restore()


def confetti(cr, t, t0, x, y, n=70, seed=1):
    if t < t0: return
    rnd = random.Random(seed); dt = t - t0
    cols = [(255, 209, 102), (124, 240, 255), (240, 90, 110), (130, 220, 140), (255, 255, 255)]
    for i in range(n):
        vx = rnd.uniform(-420, 420); vy = rnd.uniform(-900, -350); sp = rnd.uniform(-8, 8)
        px = x + vx * dt; py = y + vy * dt + 700 * dt * dt
        if py > H: continue
        cr.save(); cr.translate(px, py); cr.rotate(sp * dt + i); cr.rectangle(-8, -4, 16, 8); cr.set_source_rgba(*_c(cols[i % 5])); cr.fill(); cr.restore()


def readout(cr, big, small, u, at=0.0, y=330):
    fit_readout(cr, big, small, 70, y, a=ease(seg(u, at, at + 0.06)), size=150)


# ------------------------------------------------------------------------------------------------ the scenes
FLOOR = 1440            # the ground line of the story scenes; captions sit under it in the scrim


def tag(cr, big, small, u, at=0.0, y=250):
    """the fact scenes' headline: big gold display line + one small line"""
    a = ease(seg(u, at, at + 0.08))
    if a > 0: fit_readout(cr, big, small, W // 2, y, anchor="center", a=a, size=170, max_w=W - 120)


def ward(cr, t, night=False):
    """the children's ward: a painted wall with kids' drawings, a rail, a tiled floor"""
    if night:
        vgrad(cr, [(0, (44, 56, 98)), (1, (30, 38, 70))], 0, FLOOR)
        vgrad(cr, [(0, (54, 56, 80)), (1, (18, 18, 30))], FLOOR, H)
    else:
        vgrad(cr, [(0, (206, 232, 226)), (1, (168, 206, 198))], 0, FLOOR)
        vgrad(cr, [(0, (214, 204, 186)), (1, (128, 120, 108))], FLOOR, H)
    cr.rectangle(0, FLOOR - 30, W, 30); solid(cr, (226, 222, 210) if not night else (70, 74, 100))
    cr.save(); cr.rectangle(0, FLOOR, W, H - FLOOR); cr.clip(); cr.set_source_rgba(0, 0, 0, 0.07); cr.set_line_width(3)
    for i in range(18): cr.move_to(540 + (i - 9) * 70, FLOOR); cr.line_to(540 + (i - 9) * 300, H)
    cr.stroke(); cr.restore()


def drawing(cr, x, y, w, h, kind, seed):
    """a child's crayon drawing taped to the wall"""
    cr.save(); cr.translate(x, y); cr.rotate((seed % 5 - 2) * 0.03)
    cr.rectangle(-w / 2, -h / 2, w, h); solid(cr, (252, 250, 244))
    cr.set_line_width(5); cr.set_line_cap(cairo.LINE_CAP_ROUND)
    if kind == "sun":
        cr.set_source_rgba(*_c((250, 190, 40))); cr.arc(0, -h * 0.1, h * 0.18, 0, 2 * math.pi); cr.fill()
        for i in range(8):
            a = i * math.pi / 4; cr.move_to(h * 0.24 * math.cos(a), -h * 0.1 + h * 0.24 * math.sin(a)); cr.line_to(h * 0.34 * math.cos(a), -h * 0.1 + h * 0.34 * math.sin(a))
        cr.stroke()
        cr.set_source_rgba(*_c((80, 170, 90))); cr.move_to(-w * 0.45, h * 0.35); cr.line_to(w * 0.45, h * 0.32); cr.stroke()
    elif kind == "house":
        cr.set_source_rgba(*_c((220, 70, 70))); cr.move_to(-w * 0.3, 0); cr.line_to(0, -h * 0.32); cr.line_to(w * 0.3, 0); cr.stroke()
        cr.set_source_rgba(*_c((60, 110, 200))); cr.rectangle(-w * 0.24, 0, w * 0.48, h * 0.34); cr.stroke()
    else:
        star(cr, 0, 0, h * 0.3, (214, 46, 52)); star(cr, 0, 0, h * 0.16, (255, 209, 102))
    cr.set_source_rgba(1, 1, 1, 0.7); cr.rectangle(-14, -h / 2 - 8, 28, 16); cr.fill()
    cr.restore()


def s1_chemo(cr, t, u, host):
    """the ward, morning: Maya, six, hugs her bunny while Data shows her the word on his clipboard; in her head the
    word CHEMO becomes a superhero's badge"""
    ward(cr, t)
    window(cr, 640, 360, 340, 420, [(0.0, (140, 196, 240)), (1.0, (226, 240, 250))])
    glow(cr, 810, 560, 480, (255, 244, 210), 0.28)
    drawing(cr, 150, 520, 170, 140, "sun", 1); drawing(cr, 330, 470, 140, 120, "house", 2)
    # the bed behind her
    top = hospital_bed(cr, -60, FLOOR + 40, 560, 1.35)
    blob(cr, [(-40, top - 40), (150, top - 64), (176, top + 4), (-40, top + 14)], (244, 246, 250))
    blob(cr, [(160, top + 10), (500, top + 2), (520, top + 70), (150, top + 78)], (120, 170, 210))
    iv_pole(cr, 980, FLOOR + 10, 1.25)
    m = maya(cr, 420, FLOOR + 60, 1.9, t, cape=False, mood="wonder" if u < 0.5 else "grin", bunny=True,
             look_dx=0.6 if u < 0.5 else 0.0)
    person(cr, 830, FLOOR + 120, 1.75, scrub=(196, 120, 150), skin=SKIN, hair=(34, 24, 26), long_hair=True, pants=(60, 70, 110), t=t, look_dx=-0.6, hands=[(560, FLOOR - 420), (700, FLOOR - 300)] if u < 0.45 else None, arms_up=0.15, mood="smile")
    # her idea: a thought bubble where CHEMO becomes a hero's badge
    k = pop(seg(u, 0.12, 0.26)); bx, by = 470, 330
    if k > 0:
        for (dx, dy, r) in ((-60, 380, 16), (-40, 310, 26)):
            disc(cr, bx + dx, by + dy, r * k, (255, 255, 255))
        cr.save(); cr.translate(bx, by); cr.scale(k, k)
        blob(cr, [(-300, -30), (-200, -170), (0, -190), (220, -160), (310, -20), (210, 140), (0, 170), (-210, 140)], (255, 255, 255))
        flip = ease(seg(u, 0.45, 0.6))
        if flip < 1:
            cr.save(); cr.scale(1, 1 - flip); text(cr, "CHEMO", 0, 40, 130, INK, face="display", anchor="center"); cr.restore()
        if flip > 0:
            spin = (1 - flip) * 2.5
            cr.save(); cr.rotate(spin)
            star(cr, 0, -20, 130 * flip, (255, 209, 102)); star(cr, 0, -20, 88 * flip, (214, 46, 52))
            cr.restore()
            text(cr, "SUPER CHEMO!", 0, 140, 56, INK, face="display", anchor="center", alpha=flip)
            for i in range(6):
                a = i * math.pi / 3 + t; r = 175 + 10 * math.sin(t * 6 + i)
                star(cr, r * math.cos(a), -20 + r * 0.6 * math.sin(a), 14 * flip, (255, 209, 102), 0.9)
        cr.restore()


def hall_scroll(cr, t, speed=330.0):
    """a side-on hospital corridor sliding past: doors, kids' drawings, a handrail, ceiling lights"""
    ward(cr, t)
    off = (t * speed)
    cr.rectangle(0, 0, W, 120); solid(cr, (236, 240, 236))
    for i in range(-1, 5):                                   # ceiling lights
        x = (i * 380 - off * 1.0) % (W + 380) - 190
        cr.rectangle(x - 90, 100, 180, 22); cr.set_source_rgba(1, 1, 0.92, 1); cr.fill(); glow(cr, x, 160, 200, (255, 250, 220), 0.25)
    period = 760
    for i in range(3):
        x = (i * period - off) % (period * 3) - period / 2
        cr.rectangle(x - 120, FLOOR - 560, 240, 530); solid(cr, (120, 170, 210) if i % 2 else (236, 196, 120))   # a door
        cr.rectangle(x - 132, FLOOR - 572, 264, 14); solid(cr, (236, 232, 224))
        cr.rectangle(x - 70, FLOOR - 500, 140, 110); solid(cr, (200, 230, 246), finish="glass")
        disc(cr, x + 86, FLOOR - 290, 12, (200, 200, 206), finish="metal")
        drawing(cr, x + 300, FLOOR - 470, 150, 120, ("sun", "house", "star")[i % 3], i)
        text(cr, str(200 + (i % 9) * 2), x, FLOOR - 610, 40, (60, 90, 100), face="bold", anchor="center")
    cr.rectangle(0, FLOOR - 250, W, 16); solid(cr, (180, 186, 196), finish="metal")   # handrail


def s2_hallway(cr, t, u, host):
    """every Tuesday: Maya, in her blanket cape, flies down the ward's hallway with one fist up; Data runs her IV pole
    behind her; the nurses cheer as she passes"""
    hall_scroll(cr, t)
    # a nurse at a door, cheering as she passes (slides by with the wall)
    nx = (900 - t * 330) % 2400 - 300
    person(cr, nx, FLOOR + 20, 1.35, scrub=(90, 150, 200), arms_up=0.8 + 0.2 * math.sin(t * 5), t=t)
    nx2 = (1900 - t * 330) % 2400 - 300
    person(cr, nx2, FLOOR + 20, 1.3, scrub=(120, 180, 160), skin=(150, 100, 76), hair=(30, 22, 20), arms_up=0.9, t=t + 1)
    bob = abs(math.sin(t * 2 * math.pi * 2.2)) * 10
    px, pfy = 300, FLOOR + 90
    iv_pole(cr, px, pfy - bob * 0.3, 1.35)
    person(cr, 160, FLOOR + 110 - bob, 1.6, scrub=(90, 150, 200), skin=(232, 190, 160), hair=(120, 80, 50), t=t, hands=[(px - 4, pfy - 360 - bob), (px - 4, pfy - 270 - bob)], mood="grin")
    maya(cr, 640, FLOOR + 80, 1.85, t, pose="run", run=1.0, mood="joy", flutter=1.0, arm_r=(760, FLOOR - 560))
    # speed lines
    cr.set_source_rgba(1, 1, 1, 0.55); cr.set_line_width(6); cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(5):
        y = FLOOR - 520 + i * 90; x = (i * 130 - t * 900) % 300
        cr.move_to(420 - x, y); cr.line_to(330 - x, y); cr.stroke()


def s3_tired(cr, t, u, host):
    """night: Maya, worn out, asleep under the ward's blue light; her cape hangs off the bedpost; Data draws the
    blanket up to her chin"""
    ward(cr, t, night=True)
    window(cr, 600, 280, 380, 460, [(0.0, (16, 22, 60)), (1.0, (50, 60, 120))], night=True, t=t)
    glow(cr, 790, 520, 560, (150, 170, 255), 0.18)
    # monitor with a slow heartbeat trace
    box(cr, 120, 640, 220, 160, (52, 56, 70), depth=30)
    cr.rectangle(136, 656, 188, 128); cr.set_source_rgba(*_c((12, 22, 26))); cr.fill()
    cr.set_source_rgba(*_c((80, 255, 170))); cr.set_line_width(4); cr.move_to(140, 720)
    for i in range(46):
        xx = 140 + i * 4; ph = (i / 46 + t * 0.5) % 1
        yy = 720 - (40 if 0.48 < ph < 0.52 else (-16 if 0.52 <= ph < 0.56 else 0)); cr.line_to(xx, yy)
    cr.stroke()
    cov = ease(seg(u, 0.2, 0.6)); hem = 700 - 330 * cov
    top0 = FLOOR + 80 - 160 * 1.5
    person(cr, hem + 150, FLOOR + 40, 1.75, scrub=(196, 120, 150), skin=SKIN, hair=(34, 24, 26), long_hair=True, pants=(60, 70, 110), t=t, hands=[(hem + 6, top0 - 30), (hem + 46, top0 - 14)], mood="sad", look_dx=-0.8)
    top = hospital_bed(cr, 40, FLOOR + 80, 1000, 1.5, sheet=(190, 200, 226))
    blob(cr, [(60, top - 60), (300, top - 90), (330, top + 4), (60, top + 16)], (206, 214, 236))
    head(cr, 230, top - 52, 1.6, mood="asleep")
    bunny_toy(cr, 380, top - 10, 0.8)
    blob(cr, [(hem, top - 30 - 10 * cov), (1010, top - 40), (1030, top + 60), (hem - 20, top + 64)], (120, 170, 210))
    cr.set_source_rgba(*_c((90, 140, 186))); cr.set_line_width(10); cr.move_to(hem + 6, top - 26); cr.line_to(hem - 10, top + 60); cr.stroke()
    # the cape over the bed's foot rail
    cr.move_to(985, top - 150); cr.line_to(1075, top - 150); cr.line_to(1080, top + 150)
    for i in range(5): cr.line_to(1080 - (i + 1) * 20, top + 150 + (16 if i % 2 == 0 else 0))
    cr.close_path(); solid(cr, CAPE)
    cr.rectangle(975, top - 168, 110, 30); solid(cr, (170, 176, 188), finish="metal")
    for i in range(3):
        k = (t * 0.45 + i / 3) % 1
        text(cr, "z", 300 + 50 * k + 30 * i, top - 200 - 200 * k, int(50 + 24 * i), (220, 230, 255), face="display", alpha=(1 - k) * 0.85)


def s4_bell(cr, t, u, host):
    """her last day: Maya rings the brass bell on the ward wall; confetti; the nurses and Data cheer"""
    ward(cr, t)
    glow(cr, 540, 600, 600, (255, 236, 190), 0.35)
    # the plaque and the bell
    cr.rectangle(300, 330, 480, 120); solid(cr, (120, 80, 50)); text(cr, "RING THE BELL", 540, 410, 56, (255, 230, 170), face="display", anchor="center")
    swing = math.sin(max(0, t - 0.5) * 9) * 0.35 * math.exp(-max(0, t - 0.5) * 0.4) if t > 0.5 else 0
    cr.save(); cr.translate(540, 520); cr.rotate(swing)
    cr.move_to(-80, 170); cr.curve_to(-70, 40, -50, 0, 0, 0); cr.curve_to(50, 0, 70, 40, 80, 170); cr.close_path(); solid(cr, (214, 166, 60), finish="metal")
    disc(cr, 0, 186, 20, (150, 110, 40), finish="metal"); cr.restore()
    cr.rectangle(520, 470, 40, 50); solid(cr, (120, 80, 50))
    # the rope down to her hand
    rx, ry = 540 + math.sin(swing) * 186, 520 + 186
    hand = (rx + 20, FLOOR - 330 + 20 * math.sin(t * 9))
    cr.set_source_rgba(*_c((236, 220, 180))); cr.set_line_width(8); cr.move_to(rx, ry); cr.line_to(*hand); cr.stroke()
    if t > 0.6:
        for i in range(3):
            k = ((t - 0.6) * 1.4 + i / 3) % 1
            cr.set_source_rgba(1, 0.9, 0.6, 1 - k); cr.set_line_width(6)
            cr.arc(540, 640, 120 + 160 * k, -2.6, -0.5); cr.stroke()
    person(cr, 120, FLOOR + 60, 1.35, scrub=(90, 150, 200), arms_up=1.0, t=t)
    person(cr, 960, FLOOR + 40, 1.3, scrub=(200, 120, 150), skin=(150, 100, 76), hair=(30, 22, 20), arms_up=1.0, t=t + 1)
    maya(cr, 470, FLOOR + 90, 1.85, t, mood="joy", flutter=0.5, arm_r=hand, arm_l=(400, FLOOR - 330), bob=abs(math.sin(t * 7)) * 18)
    person(cr, 790, FLOOR + 140, 1.7, scrub=(196, 120, 150), skin=SKIN, hair=(34, 24, 26), long_hair=True, pants=(60, 70, 110), t=t, arms_up=1.0, mood="joy")
    confetti(cr, t, 0.55, 540, 700, n=110, seed=4)


def s4b_road(cr, t, u, host):
    """outside the hospital doors: Maya and Data look down a long road that runs over the hills to the horizon"""
    vgrad(cr, [(0, (250, 196, 140)), (0.6, (255, 226, 180)), (1, (250, 236, 210))], 0, 1000)
    glow(cr, 540, 960, 600, (255, 220, 150), 0.6); disc(cr, 540, 980, 70, (255, 240, 200))
    for i, (yy, col) in enumerate(((980, (186, 170, 160)), (1060, (150, 160, 130)), (1160, (110, 150, 100)), (1290, (90, 140, 84)))):
        cr.move_to(0, yy)
        for x in range(0, W + 60, 60): cr.line_to(x, yy - 40 * math.sin(x / 210 + i * 1.7))
        cr.line_to(W, H); cr.line_to(0, H); cr.close_path(); solid(cr, col)
    # the road: from the bottom of the frame over the hills to the sun
    cr.move_to(180, H); cr.curve_to(420, 1500, 470, 1200, 532, 990); cr.line_to(548, 990); cr.curve_to(610, 1200, 760, 1500, 1000, H); cr.close_path()
    solid(cr, (120, 110, 104))
    cr.set_source_rgba(1, 0.95, 0.7, 0.85); cr.set_line_width(7); cr.set_dash([34, 30], -t * 80)
    cr.move_to(590, H); cr.curve_to(560, 1500, 545, 1200, 540, 995); cr.stroke(); cr.set_dash([])
    # the hospital doorway they just came out of, at left
    cr.rectangle(-20, 300, 300, 1180); solid(cr, (230, 228, 220)); cr.rectangle(40, 700, 200, 780); solid(cr, (170, 210, 226), finish="glass")
    text(cr, "EXIT", 140, 650, 44, (40, 140, 80), face="display", anchor="center")
    maya(cr, 430, FLOOR + 120, 1.6, t, mood="smile", flutter=0.8, look_dx=0.5, arm_r=(560, FLOOR - 200))
    person(cr, 700, FLOOR + 150, 1.7, scrub=(196, 120, 150), skin=SKIN, hair=(34, 24, 26), long_hair=True, pants=(60, 70, 110), t=t, hands=[(568, FLOOR - 198), (790, FLOOR - 230)], mood="smile", look_dx=0.4)


def kid_icon(cr, x, y, s, rgb, cape=False, a=1.0):
    if cape: blob(cr, [(x - 12 * s, y - 30 * s), (x + 12 * s, y - 30 * s), (x + 26 * s, y + 18 * s), (x - 26 * s, y + 18 * s)], CAPE, a=a)
    cr.move_to(x - 20 * s, y + 24 * s); cr.curve_to(x - 20 * s, y - 24 * s, x + 20 * s, y - 24 * s, x + 20 * s, y + 24 * s); cr.close_path(); solid(cr, rgb, a=a)
    cr.arc(x, y - 36 * s, 15 * s, 0, 2 * math.pi); solid(cr, rgb, a=a)


def s5_ninetyfive(cr, t, u, host):
    """100 survivors grow up; by forty-five, 95 of them carry a serious health problem from the treatment that saved
    them (amber, with a bandage); Data holds up the five who don't"""
    vgrad(cr, [(0, (30, 36, 64)), (1, (16, 18, 34))], 0, H)
    glow(cr, 540, 900, 700, (90, 110, 200), 0.25)
    grow = ease(seg(u, 0.28, 0.55)); hit = seg(u, 0.55, 0.85)
    cell = 86; x0 = 540 - 4.5 * cell; y0 = 560
    order = random.Random(9).sample(range(100), 100); spared = set(order[:5])
    for i in range(100):
        r, c = divmod(i, 10)
        x = x0 + c * cell; y = y0 + r * cell
        k = pop(seg(u, 0.02 + r * 0.02, 0.1 + r * 0.02))
        if k <= 0: continue
        s = (0.75 + 0.45 * grow) * k
        rank = order.index(i)
        sick = (i not in spared) and hit * 95 > rank - 5
        rgb = (236, 168, 70) if sick else (210, 236, 246)
        kid_icon(cr, x, y + 20, s, rgb, cape=grow < 0.5)
        if sick:
            cr.save(); cr.translate(x + 10 * s, y - 2); cr.rotate(-0.6); cr.rectangle(-14 * s, -5 * s, 28 * s, 10 * s); cr.set_source_rgba(1, 1, 1, 0.9); cr.fill(); cr.restore()
    age = int(6 + 39 * grow)
    if u < 0.55: tag(cr, f"Age {age}", "every child here survived cancer", u, 0.05)
    else:
        tag(cr, f"{min(95, int(hit * 110))} in 100", "face serious health problems by 45", u, 0.55)


def s6_fourcents(cr, t, u, host):
    """a giant dollar of federal cancer research money: Data tears off the four-cent strip that goes to kids"""
    vgrad(cr, [(0, (22, 44, 46)), (1, (10, 22, 26))], 0, H)
    glow(cr, 540, 860, 700, (90, 160, 120), 0.25)
    bx, by, bw, bh = 30, 600, 820, 440
    tear = ease(seg(u, 0.35, 0.6)); strip = bw * 0.04
    # the 96%
    cr.rectangle(bx, by, bw - strip, bh); solid(cr, (154, 196, 140))
    cr.rectangle(bx + 24, by + 24, bw - strip - 48, bh - 48); cr.set_source_rgba(*_c((70, 110, 70), 0.6)); cr.set_line_width(5); cr.stroke()
    cr.arc(bx + (bw - strip) / 2, by + bh / 2, 110, 0, 2 * math.pi); solid(cr, (176, 214, 160))
    text(cr, "$", bx + (bw - strip) / 2, by + bh / 2 + 50, 160, (60, 100, 60), face="display", anchor="center")
    for cx_, cy_ in ((bx + 80, by + 90), (bx + 80, by + bh - 70), (bx + bw - strip - 90, by + 90)):
        text(cr, "1", cx_, cy_ + 20, 80, (60, 100, 60), face="display", anchor="center")
    # the 4% strip, torn off and carried down
    sx = bx + bw - strip + 30 * tear; sy = by + 240 * tear
    cr.save(); cr.translate(sx, sy); cr.rotate(0.25 * tear)
    cr.move_to(0, 0)
    for i in range(12): cr.line_to(6 * (i % 2), bh * i / 11)
    cr.line_to(strip, bh); cr.line_to(strip, 0); cr.close_path(); solid(cr, (255, 209, 102))
    cr.restore()
    person(cr, sx + 120, by + bh + 520 + 120 * tear, 1.5, scrub=(70, 120, 200), skin=(232, 190, 160), hair=(120, 80, 50), coat=True, pants=(60, 64, 80), t=t, hands=[(sx + 10, sy + 160), (sx + 20, sy + 280)], mood="worried")
    tag(cr, "4¢ of every $1", "of federal cancer research money goes to kids", u, 0.1)


def lab_hospital(cr, x, y, s, lit, rgb=(232, 226, 214)):
    cr.rectangle(x - 50 * s, y - 120 * s, 100 * s, 120 * s); solid(cr, rgb)
    cr.rectangle(x - 18 * s, y - 150 * s, 36 * s, 30 * s); solid(cr, rgb)
    for r in range(3):
        for c in range(3):
            cr.rectangle(x - 38 * s + c * 28 * s, y - 108 * s + r * 32 * s, 18 * s, 18 * s)
            cr.set_source_rgba(*_c((255, 214, 110) if lit else (90, 100, 130))); cr.fill()
    if lit:
        glow(cr, x, y - 70 * s, 110 * s, (255, 210, 120), 0.35 * lit)
        star(cr, x, y - 170 * s, 14 * s, (255, 209, 102))


def s7_research(cr, t, u, host):
    """dusk over a country of children's hospitals: one by one, 40-plus light up as the foundation funds them; in
    front, Data pours a gentle blue treatment into a flask"""
    vgrad(cr, [(0, (40, 46, 96)), (0.6, (120, 100, 160)), (1, (240, 170, 140))], 0, 1100)
    vgrad(cr, [(0, (70, 90, 90)), (1, (24, 30, 40))], 1100, H)
    rnd = random.Random(5); spots = []
    for row, (yy, s, n) in enumerate(((820, 0.55, 16), (960, 0.8, 14), (1130, 1.05, 12))):
        cr.move_to(0, yy - 30)
        for x in range(0, W + 60, 60): cr.line_to(x, yy - 30 - 22 * math.sin(x / 170 + row))
        cr.line_to(W, H); cr.line_to(0, H); cr.close_path(); solid(cr, _mix((60, 90, 90), (30, 50, 50), row / 2))
        for i in range(n):
            spots.append((40 + (i + 0.5) * (1000 / n) + rnd.uniform(-14, 14), yy, s))
    order = random.Random(2).sample(range(len(spots)), len(spots))
    lit_n = int(len(spots) * ease(seg(u, 0.12, 0.7)))
    for i, (x, y, s) in enumerate(spots):
        lab_hospital(cr, x, y, s, 1.0 if order.index(i) < lit_n else 0.0)
    # the bench in front
    cr.rectangle(0, 1330, W, 60); solid(cr, (220, 224, 230)); cr.rectangle(0, 1390, W, 600); solid(cr, (70, 80, 96))
    fx = 640
    cr.move_to(fx - 40, 1180); cr.line_to(fx - 40, 1240); cr.line_to(fx - 110, 1330); cr.line_to(fx + 110, 1330); cr.line_to(fx + 40, 1240); cr.line_to(fx + 40, 1180); cr.close_path()
    solid(cr, (220, 236, 246), finish="glass", a=0.9)
    fill = ease(seg(u, 0.2, 0.8))
    cr.move_to(fx - 110 + 50 * (1 - fill) * 0.8, 1330 - 80 * fill); cr.line_to(fx + 110 - 50 * (1 - fill) * 0.8, 1330 - 80 * fill); cr.line_to(fx + 110, 1330); cr.line_to(fx - 110, 1330); cr.close_path()
    cr.set_source_rgba(*_c((110, 200, 255), 0.85)); cr.fill(); glow(cr, fx, 1290, 140, (110, 200, 255), 0.35)
    # the beaker in Data's hands, tipped over the flask
    tip = 0.9 * ease(seg(u, 0.1, 0.22))
    bxx, byy = fx - 130, 1060
    cr.save(); cr.translate(bxx, byy); cr.rotate(tip)
    cr.rectangle(-45, -70, 90, 140); solid(cr, (220, 236, 246), finish="glass", a=0.9)
    cr.rectangle(-45, 0, 90, 70); cr.set_source_rgba(*_c((110, 200, 255), 0.85)); cr.fill()
    cr.restore()
    if 0.18 < u < 0.82:
        lip = (bxx + 70 * math.cos(tip) - (-70) * math.sin(tip) * 0, byy - 70 * math.cos(tip) + 45 * math.sin(tip))
        cr.set_source_rgba(*_c((110, 200, 255), 0.85)); cr.set_line_width(12)
        cr.move_to(bxx + 60, byy - 30); cr.curve_to(fx - 20, byy - 20, fx, 1120, fx, 1260); cr.stroke()
    person(cr, bxx - 160, 1700, 1.7, scrub=(70, 120, 200), skin=(232, 190, 160), hair=(120, 80, 50), coat=True, pants=(60, 64, 80), t=t, hands=[(bxx - 50, byy), (bxx + 30, byy + 70)], mood="smile", look_dx=0.6)
    n = max(1, min(40, int(42 * ease(seg(u, 0.12, 0.7)))))
    tag(cr, f"{n}+" if n >= 40 else str(n), "children's hospitals, one research team", u, 0.12, y=250)


def kite(cr, x, y, t):
    cr.save(); cr.translate(x, y); cr.rotate(0.15 * math.sin(t * 2))
    cr.move_to(0, -90); cr.line_to(60, 0); cr.line_to(0, 110); cr.line_to(-60, 0); cr.close_path(); solid(cr, (255, 209, 102))
    cr.move_to(0, -90); cr.line_to(60, 0); cr.line_to(0, 0); cr.close_path(); cr.set_source_rgba(*_c(CAPE)); cr.fill()
    cr.move_to(0, 0); cr.line_to(-60, 0); cr.line_to(0, 110); cr.close_path(); cr.set_source_rgba(*_c(CAPE)); cr.fill()
    cr.set_source_rgba(*_c(INK, 0.7)); cr.set_line_width(3); cr.move_to(0, 110)
    for i in range(6): cr.line_to(16 * math.sin(t * 5 + i), 110 + 40 * (i + 1))
    cr.stroke(); cr.restore()


def s8_park(cr, t, u, host):
    """a sunny park, years later: Maya, ten, hair grown back, cape still on, runs with a kite; Data runs beside her"""
    vgrad(cr, [(0, (120, 190, 240)), (1, (214, 236, 250))], 0, 1100)
    disc(cr, 860, 300, 80, (255, 240, 180)); glow(cr, 860, 300, 260, (255, 236, 170), 0.5)
    off = t * 300
    for i, (yy, col, sp) in enumerate(((1050, (150, 200, 140), 0.2), (1180, (120, 190, 110), 0.45), (1300, (96, 176, 90), 0.8))):
        cr.move_to(0, yy)
        for x in range(0, W + 40, 40): cr.line_to(x, yy - 30 * math.sin((x + off * sp) / 180 + i * 2))
        cr.line_to(W, H); cr.line_to(0, H); cr.close_path(); solid(cr, col)
        if i == 1:
            for k in range(-1, 5):
                tx = (k * 330 - off * sp) % (W + 330) - 160
                cr.rectangle(tx - 10, yy - 160, 20, 140); solid(cr, (120, 84, 60))
                disc(cr, tx, yy - 190, 80, (70, 150, 80)); disc(cr, tx - 40, yy - 150, 56, (80, 160, 86)); disc(cr, tx + 44, yy - 150, 56, (64, 140, 74))
    vgrad(cr, [(0, (96, 176, 90)), (1, (60, 130, 66))], 1300, H)
    for k in range(40):                                   # grass tufts going by
        gx = (k * 97 - off) % (W + 100) - 50; gy = 1350 + (k * 53) % 500
        cr.set_source_rgba(*_c((70, 140, 64))); cr.set_line_width(5); cr.move_to(gx, gy); cr.line_to(gx - 8, gy - 26); cr.move_to(gx, gy); cr.line_to(gx + 8, gy - 24); cr.stroke()
    from data_learning.subject_scenes import birds
    birds(cr, t, y0=420, n=4)
    kx, ky = 300 + 30 * math.sin(t * 1.3), 420 + 26 * math.sin(t * 1.9)
    hand = (720, FLOOR - 420)
    cr.set_source_rgba(1, 1, 1, 0.9); cr.set_line_width(3); cr.move_to(*hand); cr.curve_to(600, 700, 420, 640, kx, ky + 110); cr.stroke()
    kite(cr, kx, ky, t)
    maya(cr, 640, FLOOR + 90, 1.9, t, pose="run", run=1.0, mood="joy", hair=True, flutter=1.0, arm_r=hand)


def s9_fortythree(cr, t, u, host):
    """night over a town: one by one, 43 windows light up, one for each child who hears the word today; Data, in
    the street, stops and looks up"""
    vgrad(cr, [(0, (14, 18, 44)), (1, (44, 50, 96))], 0, 1300)
    rnd = random.Random(11)
    for i in range(60): disc(cr, rnd.uniform(0, W), rnd.uniform(0, 600), rnd.uniform(1.2, 2.6), (255, 250, 220))
    disc(cr, 860, 230, 50, (250, 244, 214)); glow(cr, 860, 230, 160, (200, 210, 255), 0.3)
    # rows of houses
    wins = []
    for row, (base, s) in enumerate(((900, 0.7), (1140, 0.9), (1400, 1.1))):
        x = -40 + row * 30
        while x < W + 40:
            w = rnd.uniform(150, 230) * s; h = rnd.uniform(160, 260) * s
            col = _mix((40, 46, 80), (60, 64, 100), row / 2)
            cr.rectangle(x, base - h, w, h); solid(cr, col)
            cr.move_to(x - 10, base - h); cr.line_to(x + w / 2, base - h - 70 * s); cr.line_to(x + w + 10, base - h); cr.close_path(); solid(cr, _mix(col, (20, 20, 40), 0.4))
            for r in range(int(h / (70 * s))):
                for c in range(int(w / (60 * s))):
                    wins.append((x + 18 * s + c * 60 * s, base - h + 20 * s + r * 70 * s, 34 * s, 40 * s))
            x += w + rnd.uniform(10, 30) * s
    order = random.Random(3).sample(range(len(wins)), 43)
    nlit = int(43 * ease(seg(u, 0.1, 0.8)))
    for i, (x, y, w, h) in enumerate(wins):
        cr.rectangle(x, y, w, h); cr.set_source_rgba(*_c((30, 34, 60))); cr.fill()
    for j in order[:nlit]:
        x, y, w, h = wins[j]
        cr.rectangle(x, y, w, h); cr.set_source_rgba(*_c((255, 214, 120))); cr.fill(); glow(cr, x + w / 2, y + h / 2, 50, (255, 200, 110), 0.4)
    vgrad(cr, [(0, (40, 44, 62)), (1, (14, 14, 24))], 1400, H)
    tag(cr, str(max(1, nlit)) if nlit < 43 else "43 kids", "hear the word every day in America", u, 0.05)


def ribbon(cr, cx, cy, s, rgb):
    cr.save(); cr.set_line_cap(cairo.LINE_CAP_BUTT); cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgba(*_c(rgb)); cr.set_line_width(26 * s)
    rx, ry, ecx, ecy = 44 * s, 66 * s, cx, cy - 52 * s
    pts = [(ecx + rx * math.cos(math.radians(a)), ecy + ry * math.sin(math.radians(a))) for a in range(125, 416, 5)]
    cr.move_to(*pts[0])
    for p in pts[1:]: cr.line_to(*p)
    cr.stroke()
    L, R = pts[0], pts[-1]
    cr.move_to(*R); cr.line_to(cx - 62 * s, cy + 130 * s); cr.stroke()
    cr.move_to(*L); cr.line_to(cx + 62 * s, cy + 130 * s); cr.stroke()
    cr.restore()


FINE = ["Maya's story is an illustration. Facts: nationalpcf.org", "Music: Touching Moments Two - Higher, Kevin MacLeod", "incompetech.com, licensed CC BY 4.0"]


def s10_vote(cr, t, u, host):
    """sunrise: the gold ribbon; Maya, grown, and Data together; the ask"""
    vgrad(cr, [(0, (40, 26, 52)), (0.6, (90, 50, 80)), (0.8, (200, 110, 90)), (1, (255, 200, 140))], 0, H)
    glow(cr, 540, 1500, 900, (255, 210, 150), 0.5)
    k = pop(seg(u, 0.0, 0.12))
    if k > 0:
        cr.save(); cr.translate(540, 360); cr.scale(k, k); ribbon(cr, 0, 0, 1.5, (240, 186, 60)); cr.restore()
    a = ease(seg(u, 0.08, 0.2))
    text(cr, "Please vote for the", 540, 700, 64, (255, 244, 230), face="bold", anchor="center", alpha=a)
    for i, ln in enumerate(("National Pediatric", "Cancer Foundation")):
        text(cr, ln, 540, 820 + i * 112, 104, (255, 214, 120), face="display", anchor="center", alpha=a)
    b = ease(seg(u, 0.22, 0.34))
    text(cr, "Gentler, better treatments for kids", 540, 1090, 48, (255, 244, 230), face="bold", anchor="center", alpha=b)
    text(cr, "nationalpcf.org", 540, 1170, 56, (255, 214, 120), face="display", anchor="center", alpha=b)
    cr.move_to(0, 1560)
    for x in range(0, W + 40, 40): cr.line_to(x, 1560 - 30 * math.sin(x / 200))
    cr.line_to(W, H); cr.line_to(0, H); cr.close_path(); solid(cr, (70, 110, 70))
    c = ease(seg(u, 0.3, 0.42))
    for i, ln in enumerate(FINE):
        text(cr, ln, 540, 1770 + i * 40, 28, (235, 230, 220), face="text", anchor="center", alpha=c * 0.85)
    maya(cr, 400, 1620, 1.1, t, mood="smile", hair=True, flutter=0.6, arm_r=(480, 1400))
    person(cr, 630, 1650, 1.15, scrub=(196, 120, 150), skin=SKIN, hair=(34, 24, 26), long_hair=True, pants=(60, 70, 110), t=t, hands=[(492, 1400), (720, 1440)], mood="smile", look_dx=-0.4)


SCENES = [s1_chemo, s2_hallway, s3_tired, s4_bell, s4b_road, s5_ninetyfive, s6_fourcents, s7_research, s8_park,
          s9_fortythree, s10_vote]
