#!/usr/bin/env python3
"""Shot-plan layer: analyze → classify layout → plan shots → execute.

Playbook §3-§8: the renderer executes an explicit, reasoned plan instead of
improvising a crop from raw detections. Flow per clip (runs on the Stage-1
program, so timestamps are output-timeline):

1. `analyze()` — sample frames ~6Hz, detect faces, cluster them into SUBJECT
   TRACKS (position, size, presence, talk activity from mouth motion,
   position stability). The largest face is NOT automatically the subject.
2. `classify()` — pick a LAYOUT CLASS with different logic per class:
     closeup           one persistent large face → it IS the content
     two_shot          two persistent faces that fit one deliberate wide crop
     split             two persistent faces too far apart → designed stacked
                       split-screen so BOTH stay visible (no midpoint, no
                       ping-pong cuts)
     facecam_gameplay  persistent small locked cam + screen content → designed
                       stacked layout: cam panel up top, FULL-WIDTH gameplay
                       below (the action is never cropped out), captions zone
                       at the bottom
     wide              no reliable subject → caller's blur-fill whole frame
3. `plan()` — emit Shot entries (mode, crop, subjects, REASON) and refuse any
   shot whose crop doesn't contain its subjects (midpoint-trap guard).
4. `render()` — execute the plan with static ffmpeg crops/stacks. The camera
   never moves inside a shot; this phase emits calm single-shot plans (the
   split/stacked layouts replace speaker-chasing entirely).

Contract: `build()` returns (rendered_1080x1920_path | None, summary_dict).
None → the caller uses the blur-fill whole-frame look. NEVER raises.
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MODELS_DIR = REPO / "assets" / "models"
CANVAS_W, CANVAS_H = 1080, 1920
FPS = 30
_T = 240

# classification thresholds (fractions of source frame height/width)
PERSIST_MIN = 0.45        # subject must appear in ≥45% of samples
CLOSEUP_H = 0.32          # median face height for "the face IS the content"
TWOSHOT_H = 0.16          # min face height to count as a conversation party
FACECAM_H_MIN = 0.08      # smaller than this = too mushy to blow up (Law 8)
FACECAM_JITTER = 0.05     # locked cam: center wanders < 5% of frame width
MAX_UPSCALE = 3.2         # never enlarge a cam region beyond this (Law 8)
# A facecam is a small box in a corner of the stream. A face whose cam
# panel would take more than this share of the frame IS the frame — an IRL
# camera — and stacking it put the same picture on screen twice (operator,
# 2026-10-11, of Alinity in her kitchen: "what the fuck was this video").
CAM_AREA_MAX = 0.15

# stacked facecam_gameplay layout (16:9-ish sources): THE FOOTAGE FILLS THE
# FRAME. Until 2026-12-15 this was a 560px cam, the whole 16:9 frame fitted
# under it at 608px, and 752px of blurred fill below: 39% of every stacked
# Short was blur, the action played at a third of the screen, and the
# facecam was on screen twice (once blown up, once in its corner of the
# game). Operator, 2026-12-15: "pimp it out". Now the cam is the top panel
# and the game is cropped to its motion and fills everything under it, the
# way every big clip channel frames a facecam stream.
CAM_PANEL_H = 800         # top: blown-up facecam
GAME_PANEL_H = CANVAS_H - CAM_PANEL_H   # below: the action, to the bottom
CAM_FACE_HEIGHTS = 3.0    # the cam crop is this many face heights tall
# the old geometry, kept for a source too square to crop (see _render_stacked)
FIT_CAM_PANEL_H = 560


# The blurred fill is made from the TOP of the frame: the bottom is where a
# stream burns its own captions, and blown up behind ours they read as ghost
# text (vision QA, 2026-10-09). clip_edit's own blur fill uses the same.
BG_TOP = 0.6


@dataclass
class Subject:
    cx: float = 0.0           # running-mean center x (source px)
    cy: float = 0.0
    n: int = 0                # samples seen
    hs: list = field(default_factory=list)    # face heights
    xs: list = field(default_factory=list)    # center-x history
    talk: float = 0.0         # summed mouth-motion score

    def med_h(self) -> float:
        s = sorted(self.hs)
        return s[len(s) // 2] if s else 0.0

    def jitter(self) -> float:
        if len(self.xs) < 2:
            return 0.0
        mean = sum(self.xs) / len(self.xs)
        return (sum((x - mean) ** 2 for x in self.xs) / len(self.xs)) ** 0.5


@dataclass
class Shot:
    mode: str                 # closeup | two_shot | split | stacked
    reason: str
    subjects: list            # participating Subject objects
    crop: tuple | None = None  # (w, h, x, y) for single-crop modes


# ONE CROP FOR A MULTI-CAMERA SOURCE CUTS SOMEBODY OFF (operator,
# 2026-11-03, of Wembanyama's sit-down interview: "The cutting sucks").
# The interviewer sat front-on right of centre; Wembanyama was shot in
# profile at the left edge. Every frontal face fell on the interviewer, so
# the one crop for the whole clip was his, and every shot of Wembanyama
# showed half a face, a jacket, then empty background. A camera cut is a
# new picture and gets its own framing, and a face in profile is a face.
try:
    import cv2 as _cv2
    PROFILE_CASCADE = str(Path(_cv2.data.haarcascades)
                          / "haarcascade_profileface.xml")
except Exception:  # noqa: BLE001
    PROFILE_CASCADE = ""
CUT_HIST = 0.30       # Bhattacharyya distance between frames = a new camera
CUT_DIFF = 8.0        # ...or a mean grey change on a 64x36 thumbnail this
CUT_RATIO = 5.0       # big AND this many times the clip's usual change
                      # (a dim sit-down cuts at 10-22 against a usual 0.5;
                      # a panning broadcast changes 10+ every frame)
MIN_SHOT_S = 0.6      # a "shot" shorter than this joins its neighbour
SHOT_PRESENCE = 0.4   # a face in this share of a shot's samples frames it
SHOT_FACE_H = 0.16    # ...and at least this tall (a party, not a player)


def _is_cut(a, b, usual: list | None = None) -> bool:
    """Is thumbnail `b` a different camera from thumbnail `a`? `usual`
    holds recent frame changes (this call appends to it)."""
    import cv2
    import numpy as np
    ha = cv2.calcHist([a], [0], None, [32], [0, 256])
    hb = cv2.calcHist([b], [0], None, [32], [0, 256])
    cv2.normalize(ha, ha)
    cv2.normalize(hb, hb)
    d = cv2.compareHist(ha, hb, cv2.HISTCMP_BHATTACHARYYA)
    diff = float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())
    base = sorted(usual)[len(usual) // 2] if usual else 0.0
    if usual is not None:
        usual.append(diff)
        del usual[:-30]
    # the ratio needs a clip's usual change to compare with; the first
    # frames only ever cut on a clear histogram change
    known = usual is not None and len(usual) > 5
    return d > CUT_HIST or (known and diff > CUT_DIFF
                            and diff > CUT_RATIO * max(base, 0.5))


def _profiles(cc, gray, sw: int, sh: int, t: float) -> list[tuple]:
    """Faces in profile, looking either way: (t, cx, cy, h, "profile").
    Run at half size (a profile face worth framing is a big one)."""
    import cv2
    half = cv2.resize(gray, (sw // 2, sh // 2))
    out = []
    for flip in (False, True):
        img = cv2.flip(half, 1) if flip else half
        for (fx, fy, fw, fh) in cc.detectMultiScale(
                img, 1.15, 6, minSize=(sh // 16, sh // 16)):
            cx = fx + fw / 2.0
            if flip:
                cx = sw / 2 - cx
            out.append((round(t, 3), cx * 2, (fy + fh / 2.0) * 2,
                        float(fh) * 2, "profile"))
    return out


def shots_of(an: dict) -> list[tuple]:
    """The source's camera shots as (t0, t1) seconds."""
    dur = float(an.get("dur") or 0)
    edges = [0.0] + [float(c) for c in an.get("cuts") or []
                     if MIN_SHOT_S <= c <= dur - MIN_SHOT_S] + [dur]
    return [(a, b) for a, b in zip(edges, edges[1:]) if b > a]


def _shot_faces(an: dict, t0: float, t1: float) -> list[dict]:
    """Every big face that holds shot [t0, t1) (presence >= SHOT_PRESENCE,
    height >= SHOT_FACE_H of the frame), most present first."""
    sw, sh = an["sw"], an["sh"]
    n = sum(1 for t in an.get("ts") or [] if t0 <= t < t1)
    if not n:
        return []
    groups: list[dict] = []
    for (t, cx, cy, h, _k) in an.get("dets") or []:
        if not (t0 <= t < t1):
            continue
        g = next((g for g in groups if abs(g["cx"] - cx) < sw * 0.12), None)
        if g is None:
            g = {"cx": cx, "cy": cy, "hs": [], "times": set()}
            groups.append(g)
        k = len(g["hs"])
        g["cx"] = (g["cx"] * k + cx) / (k + 1)
        g["cy"] = (g["cy"] * k + cy) / (k + 1)
        g["hs"].append(h)
        g["times"].add(t)
    out = []
    for g in groups:
        hs = sorted(g["hs"])
        g["h"] = hs[len(hs) // 2]
        g["presence"] = len(g["times"]) / n
        if g["presence"] >= SHOT_PRESENCE and g["h"] >= SHOT_FACE_H * sh:
            out.append(g)
    return sorted(out, key=lambda g: -len(g["times"]) * g["h"])


def _faces_crop(an: dict, faces: list[dict]) -> tuple | None:
    """A 9:16 crop holding every face in `faces`, or None when they are
    too far apart for one."""
    sw, sh = an["sw"], an["sh"]
    w = int(round(sh * 9 / 16))
    w -= w % 2
    if not faces or w >= sw:
        return None
    lo = min(f["cx"] - f["h"] / 2 for f in faces)
    hi = max(f["cx"] + f["h"] / 2 for f in faces)
    if hi - lo > w * 0.92:
        return None
    x = int(min(max((lo + hi) / 2 - w / 2, 0), sw - w))
    return (w, sh - sh % 2, x - x % 2, 0)


def _shot_face(an: dict, t0: float, t1: float) -> dict | None:
    """The face that frames shot [t0, t1): the most present big one."""
    sw, sh = an["sw"], an["sh"]
    n = sum(1 for t in an.get("ts") or [] if t0 <= t < t1)
    if not n:
        return None
    groups: list[dict] = []
    for (t, cx, cy, h, _k) in an.get("dets") or []:
        if not (t0 <= t < t1):
            continue
        g = next((g for g in groups if abs(g["cx"] - cx) < sw * 0.12), None)
        if g is None:
            g = {"cx": cx, "cy": cy, "hs": [], "times": set()}
            groups.append(g)
        k = len(g["hs"])
        g["cx"] = (g["cx"] * k + cx) / (k + 1)
        g["cy"] = (g["cy"] * k + cy) / (k + 1)
        g["hs"].append(h)
        g["times"].add(t)
    best = None
    for g in groups:
        hs = sorted(g["hs"])
        g["h"] = hs[len(hs) // 2]
        g["presence"] = len(g["times"]) / n
        if g["presence"] >= SHOT_PRESENCE and g["h"] >= SHOT_FACE_H * sh \
                and (best is None or len(g["times"]) * g["h"]
                     > len(best["times"]) * best["h"]):
            best = g
    return best


COLS = 10             # the framer's numbered columns
MAX_FRAMED_SHOTS = 8  # more shots than this: one look at each is too many


def crop_from_cols(sw: int, sh: int, a: int, b: int) -> tuple | None:
    """The window that keeps columns a..b: a 9:16 crop when they fit one,
    the 3:4 action window when they fit that, else None (the whole frame)."""
    cx = (a + b + 1) / 2 * sw / COLS
    span = (b - a + 1) * sw / COLS
    for aw, ah in ((9, 16), ACTION_CROP_ASPECT):
        w = int(round(sh * aw / ah))
        w -= w % 2
        if w >= sw:
            return None
        if span <= w * 1.02:
            x = int(min(max(cx - w / 2, 0), sw - w))
            return (w, sh - sh % 2, x - x % 2, 0)
    return None


def _column_frame(video: Path, t: float, sw: int, sh: int,
                  out: Path) -> Path | None:
    """One frame at `t` with COLS numbered columns drawn over it."""
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                        "-i", str(video), "-frames:v", "1", "-vf",
                        "scale=960:-2", str(out)],
                       check=True, timeout=60, capture_output=True)
        from PIL import Image, ImageDraw
        with Image.open(out) as im:
            im = im.convert("RGB")
            d = ImageDraw.Draw(im)
            try:
                from PIL import ImageFont
                font = ImageFont.load_default(size=22)
            except Exception:  # noqa: BLE001 — an old Pillow
                font = None
            cw = im.width / COLS
            for k in range(COLS):
                x = int(k * cw)
                if k:
                    d.line([(x, 0), (x, im.height)], fill=(255, 230, 0),
                           width=2)
                d.rectangle([x + 3, 3, x + 31, 33], fill=(0, 0, 0))
                d.text((x + 10, 6), str(k), fill=(255, 230, 0), font=font)
            im.save(out)
        return out
    except Exception:  # noqa: BLE001
        return None


ONE_HEAD_COLS = 5     # a "head" wider than this many columns is no head


def tall_on(sw: int, sh: int, a: int, b: int) -> tuple | None:
    """The 9:16 crop centred on columns a..b, whatever they span; None
    when the source is no wider than that."""
    w = int(round(sh * 9 / 16))
    w -= w % 2
    if w >= sw:
        return None
    cx = (a + b + 1) / 2 * sw / COLS
    x = int(min(max(cx - w / 2, 0), sw - w))
    return (w, sh - sh % 2, x - x % 2, 0)


def framed(an: dict, video: Path, work: Path, title: str = "") -> list | None:
    """Per-shot crops a BRAIN chose by looking — [{"t0","t1","crop","why"}]
    — or None (no brain, no answer, too many shots): then the face and
    motion heuristics frame it as before."""
    from shared import shot_relevance
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    if sw <= sh or not shot_relevance.enabled():
        return None
    shots = shots_of(an)
    if not shots or len(shots) > MAX_FRAMED_SHOTS:
        return None
    work.mkdir(parents=True, exist_ok=True)
    imgs = []
    for i, (t0, t1) in enumerate(shots):
        p = _column_frame(video, (t0 + t1) / 2, sw, sh,
                          work / f"frame_cols{i}.png")
        if p is None:
            return None
        imgs.append((i, p))
    got = shot_relevance.frame_shots(imgs, title=title)
    if not got:
        return None
    out = []
    for i, (t0, t1) in enumerate(shots):
        g = got[i]
        crop = None if g.get("whole") else crop_from_cols(sw, sh, *g["cols"])
        # A SQUARE ON A BLUR ONLY WHEN THE SHOT NEEDS IT (the judge,
        # 2026-12-15, of Michael Jordan alone at a microphone: "crop to
        # fill the vertical frame on Jordan instead of letterboxing over
        # blur"). The framer said "whole" of a shot whose subject it put
        # in columns 3-6, and the shot went out as a square of the frame
        # with a blurred band over and under it. When the columns it names
        # fit a tall window, that window is the shot.
        # ONE PERSON TALKING FILLS THE PHONE (the judge, 2026-12-21: 49 of
        # a week's 125 verdicts named a band on a blur; D.J. Moore in a
        # hood "sits between blurred bands", Bucky Irving "runs as a
        # letterboxed band on a blur", both held at 62-79). A hood or a
        # leaning head a little wider than a tall window bought the 3:4
        # window, or a widening, and with it two blurred bands. The framer
        # says when a shot is one person and where their HEAD is; that
        # shot is the tall window on the head, and nothing widens it.
        one = bool(g.get("one")) and bool(g.get("cols")) and (
            g["cols"][1] - g["cols"][0] + 1 <= ONE_HEAD_COLS)
        if one:
            head = tall_on(sw, sh, *g["cols"])
            if head:
                g = dict(g, whole=False, why=(g.get("why") or "") + (
                    " — one person talking: the tall window on their head"))
                crop = head
            else:
                one = False
        if g.get("whole") and g.get("cols"):
            fits = crop_from_cols(sw, sh, *g["cols"])
            if fits:
                g = dict(g, whole=False, why=(g.get("why") or "") + (
                    " — overruled: what it names fits a tall window"))
                crop = fits
        # CODE CHECKS THE LOOK (operator, 2026-11-11: "I'm going to have
        # this run on a local model"): a framer that answers "whole frame"
        # when every face in the shot fits one tall crop, or names columns
        # that leave the shot's main face out, is overruled by the faces.
        # Whole frame stays only for faces too far apart, or no face.
        faces = _shot_faces(an, t0, t1)
        held = _faces_crop(an, faces)
        main = faces[0] if faces else None
        if held and (crop is None or not (
                crop[2] <= main["cx"] <= crop[2] + crop[0])):
            g = dict(g, why=(g.get("why") or "") + " — overruled: every face "
                     "in the shot fits a tall crop on them")
            crop = held
        f = _shot_face(an, t0, t1)
        if f is not None and (crop is None or not (
                crop[2] <= f["cx"] <= crop[2] + crop[0])):
            f = None                     # a band only for a face it shows
        out.append({"t0": t0, "t1": t1, "crop": crop, "face": f,
                    "one": bool(one and crop and abs(
                        crop[0] / crop[1] - 9 / 16) < 0.01),
                    "why": "the framer: " + (g.get("why") or "")
                    + (" (whole frame)" if crop is None else "")})
    return out


def _window(an: dict, layout: str, subs: list, reason: str) -> tuple | None:
    """The crop the one-crop plan would use for the whole clip."""
    if layout == "wide":
        return action_window(an)
    if layout in ("closeup", "two_shot"):
        got = plan(an, layout, subs, reason)
        if got and got[0].crop:
            return got[0].crop
    return None


def cameras(an: dict, layout: str, subs: list, reason: str) -> list | None:
    """A framing PER CAMERA SHOT — [{"t0","t1","crop","why"}] — when the
    one crop of `layout` cuts a shot's own face off; None when one crop
    serves every shot (then nothing changes). A shot's crop is a 9:16
    window on its face; a shot with no big face keeps the one-crop window,
    or the whole frame when there is none."""
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    if sw <= sh or layout not in ("closeup", "two_shot", "wide"):
        return None
    shots = shots_of(an)
    if len(shots) < 2:
        return None
    crop_w = int(round(sh * 9 / 16))
    crop_w -= crop_w % 2
    win = _window(an, layout, subs, reason)
    out, broken = [], False
    for (t0, t1) in shots:
        f = _shot_face(an, t0, t1)
        if f is None:
            out.append({"t0": t0, "t1": t1, "crop": win,
                        "why": "no face to frame — the clip's own window"
                        if win else "no face to frame — the whole frame"})
            continue
        if win is None or not (win[2] + win[0] * 0.08 <= f["cx"]
                               <= win[2] + win[0] * 0.92):
            broken = True
        x = int(min(max(f["cx"] - crop_w / 2, 0), sw - crop_w))
        out.append({"t0": t0, "t1": t1, "crop": (crop_w, sh, x - x % 2, 0),
                    "why": "framed on this shot's face", "face": f})
    return out if broken else None


def _probe_wh_dur(video: Path) -> tuple[int, int, float]:
    import json
    out = subprocess.check_output(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams",
         "-show_format", str(video)], text=True, timeout=_T)
    info = json.loads(out)
    w = h = 0
    for s in info["streams"]:
        if s.get("codec_type") == "video":
            w, h = int(s["width"]), int(s["height"])
    return w, h, float(info["format"].get("duration") or 0)


def analyze(video: Path) -> dict | None:
    """Subject tracks + frame geometry. None when analysis is impossible."""
    try:
        import cv2
        import numpy as np
        cc = cv2.CascadeClassifier(
            str(MODELS_DIR / "haarcascade_frontalface_default.xml"))
        if cc.empty():
            return None
        cap = cv2.VideoCapture(str(video))
        sw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        sh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS) or FPS
        if sw == 0 or sh == 0:
            cap.release()
            return None
        step = max(1, int(round(fps / 6)))
        subjects: list[Subject] = []
        prev_gray, idx, samples = None, 0, 0
        # EVERY CAMERA, not one average of them: per-frame cut detection and
        # per-sample faces (front-on AND in profile) with their times, so
        # `cameras()` can frame each shot of a multi-camera source on its
        # own. The tracks above stay frontal-only, exactly as they were.
        prof = cv2.CascadeClassifier(PROFILE_CASCADE) \
            if Path(PROFILE_CASCADE).exists() else None
        if prof is not None and prof.empty():
            prof = None
        cuts: list[float] = []
        dets: list[tuple] = []
        ts: list[float] = []
        prev_small, usual = None, []
        col_energy = np.zeros(sw, dtype=np.float64)
        row_energy = np.zeros(sh, dtype=np.float64)
        col_detail = np.zeros(sw, dtype=np.float64)
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY),
                               (64, 36), interpolation=cv2.INTER_AREA)
            if prev_small is not None and _is_cut(prev_small, small, usual):
                t = idx / fps
                if not cuts or t - cuts[-1] >= MIN_SHOT_S:
                    cuts.append(round(t, 3))
            prev_small = small
            if idx % step == 0:
                samples += 1
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                t = idx / fps
                ts.append(round(t, 3))
                faces = cc.detectMultiScale(gray, 1.15, 5,
                                            minSize=(sh // 12, sh // 12))
                for (fx, fy, fw, fh) in faces:
                    dets.append((round(t, 3), fx + fw / 2.0, fy + fh / 2.0,
                                 float(fh), "front"))
                if prof is not None:
                    dets += _profiles(prof, gray, sw, sh, t)
                for (fx, fy, fw, fh) in faces:
                    cxf, cyf = fx + fw / 2.0, fy + fh / 2.0
                    m = 0.0
                    if prev_gray is not None:
                        my0, my1 = fy + int(fh * 0.55), min(fy + fh, sh)
                        mx0, mx1 = max(fx, 0), min(fx + fw, sw)
                        if my1 > my0 and mx1 > mx0:
                            a = gray[my0:my1, mx0:mx1].astype(np.int16)
                            b = prev_gray[my0:my1, mx0:mx1].astype(np.int16)
                            if a.shape == b.shape and a.size:
                                m = float(np.abs(a - b).mean())
                    # nearest existing track within 12% of width, else new
                    best, bd = None, sw * 0.12
                    for s in subjects:
                        d = ((s.cx - cxf) ** 2 + (s.cy - cyf) ** 2) ** 0.5
                        if d < bd:
                            best, bd = s, d
                    if best is None:
                        best = Subject(cx=cxf, cy=cyf)
                        subjects.append(best)
                    best.cx = (best.cx * best.n + cxf) / (best.n + 1)
                    best.cy = (best.cy * best.n + cyf) / (best.n + 1)
                    best.n += 1
                    best.hs.append(float(fh))
                    best.xs.append(cxf)
                    best.talk += m
                # WHERE the action is, horizontally. The face cascade only
                # answers "is there a trackable face"; on a clips channel
                # the answer is usually no (gameplay, IRL, moving camera),
                # and the whole frame was then shown at 31.6% of a 9:16
                # canvas. A column-wise frame-difference profile costs one
                # extra mean() on arrays we have already decoded and tells
                # us where to point the camera when no face does.
                if prev_gray is not None and prev_gray.shape == gray.shape:
                    d = np.abs(gray.astype(np.int16)
                               - prev_gray.astype(np.int16))
                    col_energy += d.mean(axis=0)
                    row_energy += d.mean(axis=1)
                # WHERE there is something to SEE, still or not: a texted
                # screenshot or a call log beside a commentator does not
                # move, so the motion profile above cannot find it.
                g16 = gray.astype(np.int16)
                col_detail[1:] += np.abs(np.diff(g16, axis=1)).mean(axis=0)
                prev_gray = gray
            idx += 1
        cap.release()
        if samples == 0:
            return None
        for s in subjects:
            s.presence = s.n / samples  # type: ignore[attr-defined]
        return {"sw": sw, "sh": sh, "samples": samples,
                "subjects": subjects, "fps": fps,
                "dur": idx / fps, "cuts": cuts, "dets": dets, "ts": ts,
                "col_energy": col_energy.tolist(),
                "row_energy": row_energy.tolist(),
                "col_detail": col_detail.tolist()}
    except Exception:  # noqa: BLE001
        return None


def _cam_area(s: "Subject", sw: float, sh: float) -> float:
    """Share of the frame the stacked layout's cam panel would crop —
    the same rectangle `_render_stacked` takes."""
    ch = s.med_h() * CAM_FACE_HEIGHTS
    cw = ch * (CANVAS_W / CAM_PANEL_H)
    return (min(cw, sw) * min(ch, sh)) / float(sw * sh)


def classify(an: dict) -> tuple[str, list, str]:
    """(layout, ranked_subjects, reason). Ranked by subject SCORE — presence
    + talk activity + size — never just the biggest face (§4)."""
    sw, sh = an["sw"], an["sh"]
    persistent = [s for s in an["subjects"]
                  if getattr(s, "presence", 0) >= PERSIST_MIN
                  and s.med_h() >= FACECAM_H_MIN * sh]
    if not persistent:
        return "wide", [], "no persistent subject — show the whole frame"
    max_talk = max(s.talk for s in persistent) or 1.0
    for s in persistent:
        s.score = (0.5 * getattr(s, "presence", 0)          # type: ignore
                   + 0.3 * (s.talk / max_talk)
                   + 0.2 * min(1.0, s.med_h() / (CLOSEUP_H * sh)))
    ranked = sorted(persistent, key=lambda s: -s.score)     # type: ignore

    big = [s for s in ranked if s.med_h() >= TWOSHOT_H * sh]
    crop_w = sh * 9 / 16
    if len(big) >= 2:
        a, b = big[0], big[1]
        span = abs(a.cx - b.cx) + (a.med_h() + b.med_h()) / 2
        if span <= crop_w * 0.92:
            return ("two_shot", [a, b],
                    "two conversation faces fit one deliberate wide crop")
        return ("split", [a, b],
                "two faces too far apart for one crop — stacked split keeps "
                "both visible (no midpoint, no ping-pong)")
    top = ranked[0]
    if top.med_h() >= CLOSEUP_H * sh:
        return ("closeup", [top],
                "one large persistent face — the face is the content")
    if _cam_area(top, sw, sh) > CAM_AREA_MAX:
        return ("wide", [top], "face too big for a facecam — the camera IS "
                "the content, show the whole frame")
    if top.jitter() <= FACECAM_JITTER * sw:
        return ("facecam_gameplay", [top],
                "small locked facecam + screen content — stacked layout "
                "keeps the full-width action AND the reaction visible")
    return "wide", [top], "small moving subject — whole frame is safest"


def plan(an: dict, layout: str, subs: list, reason: str) -> list[Shot] | None:
    """Explicit shots with midpoint-trap guard: every single-crop shot must
    contain its subjects' centers, or the plan is refused (→ wide)."""
    sw, sh = an["sw"], an["sh"]
    crop_w = int(round(sh * 9 / 16))
    if crop_w >= sw:
        return None                       # already portrait — nothing to plan

    def guarded(cx: float, members: list) -> tuple | None:
        x = min(max(cx - crop_w / 2, 0), sw - crop_w)
        for s in members:
            if not (x + crop_w * 0.08 <= s.cx <= x + crop_w * 0.92):
                return None               # MIDPOINT_TRAP / subject outside
        return (crop_w, sh, int(x), 0)

    def _split_or_one(why: str) -> list[Shot] | None:
        if split_boxes(sw, sh, subs) is not None:
            return [Shot("split", why, subs)]
        # two halves that would be the same picture: the one who leads
        # (talk, presence, size) gets the frame alone
        crop = guarded(subs[0].cx, subs[:1])
        return [Shot("closeup", why + " — the two halves would show the "
                     "same picture twice, so the frame is the one who "
                     "leads", subs[:1], crop)] if crop else None

    if layout == "closeup":
        crop = guarded(subs[0].cx, subs)
        return [Shot("closeup", reason, subs, crop)] if crop else None
    if layout == "two_shot":
        pair_cx = (subs[0].cx + subs[1].cx) / 2
        crop = guarded(pair_cx, subs)
        if crop:
            return [Shot("two_shot", reason, subs, crop)]
        return _split_or_one(reason + " (pair crop failed the subject-"
                             "containment guard)")
    if layout == "split":
        return _split_or_one(reason)
    if layout == "facecam_gameplay":
        return [Shot("stacked", reason, subs)]
    return None


# How much of the 9:16 canvas the sharp picture should fill when no face
# is trackable. A 16:9 source fitted whole into 1080x1920 is 1080x607 —
# 31.6% BY CONSTRUCTION, with two thirds of the frame blurred padding. That
# is the single loudest "reposted clip" signal a Short can carry, and it was
# the default on 52 of the last 97 posted videos. Cropping to 3:4 of the
# source lifts the sharp area to ~75% while still leaving a soft band for
# the hook card and captions. Full 9:16 would fill it completely but throws
# away 68% of the width, which loses the HUD/second person too often.
ACTION_CROP_ASPECT = (3, 4)
MIN_ACTION_GAIN = 1.25       # don't bother re-encoding for a tiny win


def action_window(an: dict, aspect: tuple = ACTION_CROP_ASPECT) -> tuple | None:
    """(w, h, x, y): the `aspect` window over the busiest part of the frame.

    Used when classify() says "wide" — i.e. no persistent face. The choice
    is not arbitrary: it is the window maximising summed frame-difference
    energy, so the crop points at whatever is actually MOVING. Returns None
    when the source is already tall enough that cropping buys nothing."""
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    if sw <= 0 or sh <= 0:
        return None
    aw, ah = aspect
    want_w = int(round(min(sw, sh * aw / ah)))
    if want_w >= sw * 0.98:
        return None                      # already >= this tall; nothing to do
    # sharp-area gain vs fitting the whole frame; skip a re-encode for <25%
    if (sw / want_w) < MIN_ACTION_GAIN:
        return None
    col = [float(v) for v in (an.get("col_energy") or [])]
    if len(col) != sw or sum(col) <= 0:
        x = (sw - want_w) / 2.0
    else:
        total = sum(col)
        # CENTRE ON THE ACTION, don't just contain it. Maximising summed
        # energy alone ties across every window that holds the busy region,
        # and argmax then returns the LEFTMOST of them — putting the subject
        # against the edge of frame. The energy centroid is where a camera
        # operator would point.
        centroid = sum(i * v for i, v in enumerate(col)) / total
        # A FLAT profile means motion is everywhere (a panning camera, a
        # busy scene). Its centroid is meaningless, so say so and centre.
        even = total / sw
        peaky = sum(abs(v - even) for v in col) / total
        x = (centroid - want_w / 2.0) if peaky > 0.25 else (sw - want_w) / 2.0
    x = max(0, min(int(x), sw - want_w))
    # even dimensions keep libx264 happy
    return (want_w - want_w % 2, sh - sh % 2, x - x % 2, 0)


# FOOTAGE FILLS THE FRAME, cut-ins and montage shots too (2026-11-13:
# every Baller Bro post with a montage was held, "the highlights play tiny
# in a letterbox", "a tiny inset ... over blurred filler"). The main clip
# has been cropped to its action since the 31.6% fix above; the footage cut
# in over it and the montage after it were still the whole 16:9 frame
# shrunk into the middle of a blur, and a reel's own black bars made it
# smaller still. A shot gets the same treatment as the clip: its bars
# trimmed off, then the 3:4 window over its motion.
BAR_ENERGY = 0.04            # a row this still, vs the frame, is a bar
BAR_MIN = 0.04               # ...and a band this thick is worth trimming


def fill_crop(video: Path) -> tuple | None:
    """(w, h, x, y) to crop `video` to before it is laid on the canvas, or
    None to lay it whole. Never raises."""
    try:
        an = analyze(Path(video))
        if an is None:
            return None
        sw, sh = int(an["sw"]), int(an["sh"])
        rows = [float(v) for v in an.get("row_energy") or []]
        y0, y1 = 0, sh
        if len(rows) == sh and sum(rows) > 0:
            floor = BAR_ENERGY * sum(rows) / sh
            while y0 < sh // 3 and rows[y0] < floor:
                y0 += 1
            while y1 > sh - sh // 3 and rows[y1 - 1] < floor:
                y1 -= 1
            if y0 < BAR_MIN * sh:
                y0 = 0
            if sh - y1 < BAR_MIN * sh:
                y1 = sh
        h = y1 - y0
        win = action_window({**an, "sh": h})
        if win is None:
            if h == sh:
                return None
            return (sw - sw % 2, h - h % 2, 0, y0 - y0 % 2)
        w, wh, x, _ = win
        # ...AND NOBODY IN IT IS CUT BY ITS EDGE (the judge, 2026-12-16,
        # of a news clip cut in under Dan Hurley: "cropped onto an empty
        # red wall with a head and a news chyron cut off at the edge").
        # The window was put on the motion alone; the clip's own framing
        # has kept faces whole since 2026-12-15 (`keep_faces`).
        live = live_subjects(an)
        faces = face_extents(live)
        if faces:
            together = faces[-1][1] - faces[0][0] <= WIDE_SPAN * sw
            kw, _kh, kx, _ky = keep_faces(
                {**live, "sh": h}, (w, wh, x, 0),
                must=faces if together else None)
            if kw >= sw * 0.98:
                return None if h == sh else (
                    sw - sw % 2, h - h % 2, 0, y0 - y0 % 2)
            w, x = kw, kx
        return (w, wh, x, y0 - y0 % 2)
    except Exception:  # noqa: BLE001
        return None


# THE POST'S OWN PICTURE, NOT ITS PADDING (2026-11-14 audit of 68 sports
# holds: "a small letterboxed strip", "a postage-stamp split-screen inside
# two thirds of blur", "65% of the frame is blurred filler"). A Reddit post
# is often already a repost: the broadcast laid into a phone frame on black
# or a blur of itself, sometimes under someone's caption. Everything below
# then framed the PADDING with it. The padding is measured, not guessed: a
# band with next to no sharp detail on BOTH sides of the picture.
FILL_DETAIL = 0.22        # a line this soft, vs the sharpest lines, is fill
FILL_MIN = 0.06           # each side's band at least this share of the frame
PICTURE_MAX = 0.88        # crop only when the picture is under this share
SIDES_EVEN = 0.4          # the smaller pad is at least this share of the larger
PICTURE_WIDE = 1.2        # a padded-in picture is at least this wide for tall
BLACK_MAX = 18            # mean grey level under which a side band is black
# A DARK ROOM IS NOT PADDING (the judge, 2026-12-21, of Erik Spoelstra in
# close-up at a podium: "a band on a blur that cuts Spoelstra's eyes off").
# A dark backdrop over his head and a black shirt under his chin were soft
# on both sides, so a 1280x720 presser was "padded" and cut to a 1280x232
# strip of his nose and mouth. Padding is laid in with a ruler: where it
# meets the picture there is one straight seam across the frame in every
# sample, or the band is flat black. And no broadcast is a ribbon.
SEAM_STEP = 10            # a grey step this big between two lines is an edge
SEAM_SHARE = 0.45         # ...across this share of the width, every sample
SEAM_REACH = 0.06         # look this far (share of height) round a band's end
PAD_FLAT_STD = 3.0        # a black band this even has no picture in it
RIBBON = 2.7              # a picture wider than this for its height is not one


def _bands(prof, frac: float = FILL_DETAIL) -> tuple[int, int] | None:
    """(first, last+1) of the longest run of sharp lines in `prof`, with
    gaps of up to 2% bridged; None when nothing is sharp."""
    import numpy as np
    prof = np.asarray(prof, dtype=float)
    if not len(prof) or prof.max() <= 0:
        return None
    sharp = prof >= frac * float(np.percentile(prof, 90))
    gap = max(1, int(len(prof) * 0.02))
    best, run0, last = (0, 0), None, -10 ** 9
    for i, v in enumerate(sharp):
        if not v:
            continue
        if run0 is None or i - last > gap + 1:
            run0 = i
        last = i
        if last + 1 - run0 > best[1] - best[0]:
            best = (run0, last + 1)
    return best if best[1] > best[0] else None


def _seam(frames: list, y: int, x0: int, x1: int) -> float:
    """How straight an edge runs near line `y`: the best share of columns
    x0..x1, averaged over every sample, that step by SEAM_STEP there."""
    import numpy as np
    if not frames:
        return 0.0
    sh = frames[0].shape[0]
    reach = max(2, int(sh * SEAM_REACH))
    best = 0.0
    for r in range(max(1, y - reach), min(sh - 1, y + reach + 1)):
        share = float(np.mean([
            (np.abs(g[r + 1 if r + 1 < sh else r, x0:x1]
                    - g[r - 1, x0:x1]) >= SEAM_STEP).mean()
            for g in frames]))
        best = max(best, share)
    return best


def _flat_black(frames: list, ya: int, yb: int) -> bool:
    """Lines ya..yb are the same flat black in every sample."""
    import numpy as np
    if yb <= ya or not frames:
        return False
    return all(float(g[ya:yb].mean()) <= BLACK_MAX
               and float(g[ya:yb].std()) <= PAD_FLAT_STD for g in frames)


def laid_in(frames: list, y0: int, y1: int, x0: int, x1: int) -> bool:
    """The bands over line y0 and under line y1 were laid in round a
    picture: each meets it at a straight seam, or is flat black."""
    if not frames:
        return False
    sh = frames[0].shape[0]
    top = _flat_black(frames, 0, max(0, y0 - 1)) \
        or _seam(frames, y0, x0, x1) >= SEAM_SHARE
    bot = _flat_black(frames, min(sh, y1 + 1), sh) \
        or _seam(frames, y1, x0, x1) >= SEAM_SHARE
    return top and bot


def picture_area(video: Path, samples: int = 8) -> tuple | None:
    """(w, h, x, y) of the sharp picture inside a padded post, or None when
    the post is its own picture. Never raises."""
    try:
        import numpy as np
        w0, h0, dur = _probe_wh_dur(Path(video))
        if w0 <= 0 or h0 <= 0 or dur <= 0:
            return None
        sw = 320
        sh = max(2, int(round(h0 * sw / w0)))
        rows = np.zeros(sh)
        cols = np.zeros(sw)
        lum = np.zeros(sw)
        frames = []
        for k in range(samples):
            t = dur * (k + 0.5) / samples
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i",
                 str(video), "-frames:v", "1", "-vf",
                 f"scale={sw}:{sh},format=gray", "-f", "rawvideo", "-"],
                capture_output=True, timeout=60).stdout
            if len(raw) != sw * sh:
                continue
            g = np.frombuffer(raw, dtype=np.uint8).reshape(sh, sw)
            g = g.astype(np.int16)
            frames.append(g)
            dx = np.abs(np.diff(g, axis=1))
            dy = np.abs(np.diff(g, axis=0))
            rows += dx.mean(axis=1)
            rows[1:] += dy.mean(axis=1)
            cols[1:] += dx.mean(axis=0)
            cols += dy.mean(axis=0)
            lum += g.mean(axis=0)
        r = _bands(rows)
        if r is None:
            return None
        c = _bands(cols)
        if c is None:
            return None
        y0, y1 = r
        x0, x1 = c
        top, bot = y0 / sh, (sh - y1) / sh
        left, right = x0 / sw, (sw - x1) / sw
        # padding is laid round the picture, so its two sides match; a
        # flat sky or wall on one side of a real shot does not
        def even(a, b):
            return min(a, b) >= FILL_MIN and min(a, b) >= SIDES_EVEN * max(a, b)
        # Above and below: the picture inside must be a WIDE one, the shape
        # a broadcast laid into a phone frame has. Either side: only black
        # (a pillarbox) — a face against a dark backdrop has soft sides too
        # (2026-11-14: Mendoza's close-up measured as 84px of padding a side)
        n = max(1, samples)
        black = (lum[:x0].mean() / n if x0 else 255) <= BLACK_MAX and \
            (lum[x1:].mean() / n if x1 < sw else 255) <= BLACK_MAX
        horiz = even(left, right) and black
        if not horiz:
            x0, x1 = 0, sw
        vert = even(top, bot) and (x1 - x0) * w0 / sw >= \
            PICTURE_WIDE * (y1 - y0) * h0 / sh
        if vert:
            pic = (x1 - x0) * w0 / sw / max(1.0, (y1 - y0) * h0 / sh)
            vert = pic <= RIBBON and laid_in(frames, y0, y1, x0, x1)
        if not vert:
            y0, y1 = 0, sh
        if not (vert or horiz):
            return None
        if (x1 - x0) * (y1 - y0) > PICTURE_MAX * sw * sh:
            return None
        if (x1 - x0) < 0.25 * sw or (y1 - y0) < 0.15 * sh:
            return None
        fx, fy = w0 / sw, h0 / sh

        def ev(v):
            v = int(v)
            return v - v % 2
        return (ev((x1 - x0) * fx), ev((y1 - y0) * fy),
                ev(x0 * fx), ev(y0 * fy))
    except Exception:  # noqa: BLE001
        return None


# THE PERSON SPEAKING OR THE PLAY IS WHOLE AND LARGE (Baller Bro, 264
# verdicts to 2026-12-15: "Locke is half a face at the left edge for the
# first 7 seconds", "the speaker (right chair) is cut off at the frame
# edge", "the source sits in a thin middle band (about 35% of the frame)",
# "the bottom half of every presser frame is padding", "boxed inside a dark
# frame"). Four causes, all in this file, all fixed for a BROADCAST source
# (`build(..., broadcast=True)`, which the sports channel asks for; the
# Twitch channel's layouts are as they were):
#   1. a crop was centred on ONE face's average place and checked only
#      that its CENTRE was inside — a second face, or the same face a step
#      to the side, was sliced by the edge (`keep_faces`);
#   2. a shot nobody could crop was laid WHOLE, 31.6% of the canvas
#      (`wide_window`: the narrowest window that holds its faces);
#   3. a press conference was laid out as a streamer's facecam over
#      gameplay, or as a face beside "content" that was a sponsor wall,
#      and a logo the face finder took for a face got half the screen
#      (`live_subjects`; no stacked or face-and-content layout);
#   4. a post boxed in flat colour bars of uneven size was framed bars and
#      all (`dead_borders`).
KEEP_PRESENCE = 0.25      # a face in this share of a shot's samples is kept whole
KEEP_FACE_H = 0.10        # ...when at least this tall (share of frame height)
HEAD_HALF = 0.6           # half a head's width, in face heights
WIDE_SPAN = 0.8           # faces spread wider than this share: not one window
WHOLE_ASPECT = (1, 1)     # a shot a look said to show whole: a square of it
STILL_TALK = 0.6          # mean mouth change a sample under which a "face"
STILL_SHARE = 0.2         # ...this far under the liveliest one is a still
ALONE_PRESENCE = 0.8      # a face in this share of the clip holds it alone
ALONE_H = 0.10            # ...when at least this tall: a podium shot from the
#                           back of the room (a Fox presser at 0.15 of the
#                           frame was laid as a box on a blur, judged "keeps
#                           his face small", sports.yml 49914996067)
STILL_NEAR = 0.12         # a detection this near a still (share of width) is it
FLAT_STD = 2.5            # a line this even, in every sample, is a flat bar
FLAT_DRIFT = 4.0          # ...whose level never moves
BORDER_MIN = 0.04         # a bar at least this share of the frame is trimmed
BACKGROUND_SHARE = 0.4    # a face under this share of the biggest one's height
                          # is behind it: a wall logo, a fan, a photographer


def _even_crop(w: float, h: float, x: float, y: float) -> tuple:
    w, h, x, y = int(w), int(h), int(x), int(y)
    return (w - w % 2, h - h % 2, x - x % 2, y - y % 2)


def face_extents(an: dict, t0: float = 0.0, t1: float | None = None) -> list:
    """(lo, hi) source columns each face seen in [t0, t1) covers — over
    EVERY sample of the span, front-on or in profile, not its average
    place: a head that leans or steps is as wide as where it went."""
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    if t1 is None:
        t1 = float(an.get("dur") or 0) + 1e9
    n = sum(1 for t in an.get("ts") or [] if t0 <= t < t1)
    if not n or not sw:
        return []
    groups: list[dict] = []
    for (t, cx, _cy, h, _k) in an.get("dets") or []:
        if not (t0 <= t < t1):
            continue
        g = next((g for g in groups if abs(g["cx"] - cx) < sw * 0.12), None)
        if g is None:
            g = {"cx": cx, "hs": [], "los": [], "his": [], "times": set()}
            groups.append(g)
        k = len(g["hs"])
        g["cx"] = (g["cx"] * k + cx) / (k + 1)
        g["hs"].append(h)
        g["los"].append(cx - h * HEAD_HALF)
        g["his"].append(cx + h * HEAD_HALF)
        g["times"].add(t)
    kept = []
    for g in groups:
        hs = sorted(g["hs"])
        g["h"] = hs[len(hs) // 2]
        if len(g["times"]) / n < KEEP_PRESENCE or g["h"] < KEEP_FACE_H * sh:
            continue
        kept.append(g)
    # WHAT IS BEHIND THE PERSON IS NOT A PARTY TO THE SHOT (the judge,
    # 2026-12-21, four times of Bucky Irving in a close-up between two
    # team logos: "a thin band over a dark blur ... crop tighter on his
    # face"). `live_subjects` drops a logo only when it never moves, and a
    # hand-held camera moves everything; the tall crop the framer chose was
    # widened to 1020 of 1280 columns to keep a logo "whole". A face well
    # under the size of the biggest one in the same span sits behind it.
    top = max((g["h"] for g in kept), default=0.0)
    out = []
    for g in kept:
        if g["h"] < BACKGROUND_SHARE * top:
            continue
        los, his = sorted(g["los"]), sorted(g["his"])
        k = len(los) // 10                    # drop a stray tenth each side
        out.append((max(0.0, los[k]), min(float(sw), his[len(his) - 1 - k])))
    return sorted(out)


def clipped(crop: tuple, faces: list) -> list:
    """The faces the edges of `crop` cut through."""
    w, _h, x, _y = crop
    return [(lo, hi) for (lo, hi) in faces
            if lo < x + w and hi > x and (lo < x - 1 or hi > x + w + 1)]


def keep_faces(an: dict, crop: tuple | None, t0: float = 0.0,
               t1: float | None = None, must: list | None = None,
               widen: bool = True) -> tuple | None:
    """`crop` moved, or widened, until its edges cut through no face seen
    in [t0, t1) and it holds every extent in `must`. A window that is no
    longer 9:16 is laid full width on a blur (taller than the whole frame
    would be); at the full width it is the whole frame. None stays None."""
    if not crop:
        return crop
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    faces = face_extents(an, t0, t1)
    w, h, x, y = (float(v) for v in crop)
    must = [m for m in (must or []) if m[1] - m[0] <= sw]
    w34 = min(float(sw), h * ACTION_CROP_ASPECT[0] / ACTION_CROP_ASPECT[1])
    for _ in range(8):
        cut = clipped((w, h, x, y), faces)
        out = [m for m in must if m[0] < x - 1 or m[1] > x + w + 1]
        if not cut and not out:
            break
        hold = cut + out + [f for f in faces if x <= f[0] and f[1] <= x + w]
        lo, hi = min(f[0] for f in hold), max(f[1] for f in hold)
        if hi - lo > w and not widen:
            break                 # one person: the window stays tall
        if hi - lo > w:
            # WIDEN: first to the action window, then to what they span
            w = w34 if (w < w34 - 2 and hi - lo <= w34) \
                else min(float(sw), (hi - lo) * 1.06)
            x = (lo + hi) / 2 - w / 2
        else:
            x = min(max(x, hi - w), lo)       # RE-CENTRE, as little as needed
        x = min(max(x, 0.0), sw - w)
        if w >= sw - 2:
            break
    if w >= sw * 0.98:
        return _even_crop(sw, sh, 0, 0)
    return _even_crop(w, h, x, y)


def wide_window(an: dict, t0: float = 0.0, t1: float | None = None,
                aspect: tuple = ACTION_CROP_ASPECT) -> tuple | None:
    """What to show of a shot no tall crop serves, in place of the whole
    frame in a thin band: the `aspect` window on its motion, moved or
    widened to keep every face in it whole (all of them, when they sit
    within WIDE_SPAN of the width). None: the source is no wider than
    that window already."""
    base = action_window(an, aspect)
    if base is None:
        return None
    sw = int(an.get("sw") or 0)
    faces = face_extents(an, t0, t1)
    together = faces and faces[-1][1] - faces[0][0] <= WIDE_SPAN * sw
    return keep_faces(an, base, t0, t1, must=faces if together else None)


def live_subjects(an: dict) -> dict:
    """`an` without the "faces" that never move: a logo on a sponsor wall,
    a photo in a repost's lower half. The face finder takes them for faces
    and, being there in every frame, they outrank the person talking. A
    face is a still only beside a livelier one; one face alone is kept."""
    subs = list(an.get("subjects") or [])
    rate = [s.talk / max(1, s.n) for s in subs]
    top = max(rate, default=0.0)
    live = [s for s, r in zip(subs, rate)
            if not (r < STILL_TALK and r < STILL_SHARE * top)]
    if len(live) == len(subs):
        return an
    # ...AND ITS DETECTIONS GO WITH IT (the judge, 2026-12-16, three times
    # of Bucky Irving alone at a podium: "a letterboxed strip ... crop to
    # fill the 9:16 frame on his face"). The team logo either side of him
    # was dropped here as a subject, but `keep_faces` reads the raw
    # detections: the tall crop on his face was widened until both logos
    # were "whole", and the presser went out as a band over blur.
    sw = float(an.get("sw") or 0)
    stills = [s for s in subs if all(s is not v for v in live)]
    near = sw * STILL_NEAR

    def of_a_still(d) -> bool:
        return any(abs(d[1] - s.cx) < near and abs(d[2] - s.cy) < near
                   for s in stills) and not any(
            abs(d[1] - s.cx) < near and abs(d[2] - s.cy) < near
            for s in live)

    dets = [d for d in an.get("dets") or [] if not of_a_still(d)]
    return {**an, "subjects": live, "dets": dets}


def alone_at_a_mic(an: dict, subs: list) -> bool:
    """One party-sized face holds the clip (ALONE_PRESENCE of its samples)
    and every face seen fits a 9:16 crop: a presser, a sit-down, a locker
    room answer. The face is smaller than a close-up's, and `classify`
    calls that "wide"; on a broadcast it is the whole point of the shot."""
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    if not subs or sw <= sh:
        return False
    top = subs[0]
    if getattr(top, "presence", 0) < ALONE_PRESENCE \
            or top.med_h() < ALONE_H * sh:
        return False
    faces = face_extents(an)
    if not faces or not any(lo <= top.cx <= hi for lo, hi in faces):
        return False
    return faces[-1][1] - faces[0][0] <= sh * 9 / 16 * 0.92


def dead_borders(video: Path, samples: int = 8) -> tuple | None:
    """(w, h, x, y) of the live picture inside FLAT bars — black, dark
    blue, any one colour, of any thickness on any side — or None. A bar is
    a run of edge lines each one even colour in every sampled frame and
    the same colour in all of them; `picture_area` only knows padding that
    is the same size on both sides. Never raises."""
    try:
        import numpy as np
        w0, h0, dur = _probe_wh_dur(Path(video))
        if w0 <= 0 or h0 <= 0 or dur <= 0:
            return None
        sw = 320
        sh = max(2, int(round(h0 * sw / w0)))
        frames = []
        for k in range(samples):
            t = dur * (k + 0.5) / samples
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i",
                 str(video), "-frames:v", "1", "-vf",
                 f"scale={sw}:{sh},format=gray", "-f", "rawvideo", "-"],
                capture_output=True, timeout=60).stdout
            if len(raw) == sw * sh:
                frames.append(np.frombuffer(raw, dtype=np.uint8)
                              .reshape(sh, sw).astype(np.float32))
        if len(frames) < 3:
            return None
        g = np.stack(frames)                         # (n, sh, sw)
        y0, y1, x0, x1 = 0, sh, 0, sw

        def dead(lines):                             # (n, lines, across)
            flat = lines.std(axis=2).max(axis=0) <= FLAT_STD
            level = lines.mean(axis=2)
            return flat & ((level.max(axis=0) - level.min(axis=0))
                           <= FLAT_DRIFT)

        for _ in range(3):
            rows = dead(g[:, :, x0:x1])
            while y0 < sh // 2 and rows[y0]:
                y0 += 1
            while y1 > sh // 2 + 1 and rows[y1 - 1]:
                y1 -= 1
            cols = dead(g[:, y0:y1, :].transpose(0, 2, 1))
            while x0 < sw // 2 and cols[x0]:
                x0 += 1
            while x1 > sw // 2 + 1 and cols[x1 - 1]:
                x1 -= 1
        if y0 < BORDER_MIN * sh:
            y0 = 0
        if sh - y1 < BORDER_MIN * sh:
            y1 = sh
        if x0 < BORDER_MIN * sw:
            x0 = 0
        if sw - x1 < BORDER_MIN * sw:
            x1 = sw
        share = (x1 - x0) * (y1 - y0) / float(sw * sh)
        if not (0.25 <= share <= 0.92):
            return None
        fx, fy = w0 / sw, h0 / sh
        return _even_crop((x1 - x0) * fx, (y1 - y0) * fy, x0 * fx, y0 * fy)
    except Exception:  # noqa: BLE001
        return None


def crop_vf(crop) -> str:
    """The ffmpeg filter for `fill_crop`'s answer, with its comma, or ''."""
    if not crop:
        return ""
    w, h, x, y = (int(v) for v in crop)
    return f"crop={w}:{h}:{x}:{y},"


# A FACE BESIDE WHAT IT IS TALKING ABOUT (operator, 2026-10-13, of a
# Kai/Reggie cut: a commentator on one side of the frame and the texts he
# was reading on the other, and one crop "split the difference and ended
# up catching nothing"). When a persistent face sits to one side and the
# rest of the frame has something on it, show both: what is shown on top,
# the face below, each its own half of the canvas. Nothing overlaps, so
# nothing is on screen twice.
SIDE_FACE = 0.40          # face centre outside the middle 20% of the width
CONTENT_MIN_W = 0.30      # the other side is at least this share of width
CONTENT_DETAIL = 0.6      # ...and at least this busy, relative to the frame
FACE_PANEL = 2.8          # face panel height, in face heights
PANEL_H = CANVAS_H // 2
PANEL_ASPECT = CANVAS_W / PANEL_H          # 9:8


def face_and_content(an: dict) -> dict | None:
    """{"face": (w,h,x,y), "content": (w,h,x,y), "side": "left"|"right"}
    for a landscape source whose persistent face sits to one side of
    something worth seeing; None otherwise."""
    sw, sh = int(an.get("sw") or 0), int(an.get("sh") or 0)
    if sw <= 0 or sh <= 0 or sw / sh < 1.5:
        return None
    # ONE CAMERA ONLY (2026-11-13: Dirk's podcast cut between three
    # cameras, and the one crop made for the camera on Dirk showed "an
    # empty table and an arm for 25 seconds" on the others; held at 62 and
    # 70). A source that cuts between cameras gets every camera framed on
    # its own (`framed` / `cameras`), never one pair of boxes for all.
    if an.get("cuts"):
        return None
    faces = [s for s in an.get("subjects") or []
             if getattr(s, "presence", 0) >= PERSIST_MIN
             and s.med_h() >= FACECAM_H_MIN * sh]
    if len(faces) != 1:
        return None                      # two faces are the split's job
    f = faces[0]
    if SIDE_FACE * sw <= f.cx <= (1 - SIDE_FACE) * sw:
        return None
    fh = min(float(sh), f.med_h() * FACE_PANEL)
    fw = fh * PANEL_ASPECT
    if fw > sw * 0.6 or CANVAS_W / fw > MAX_UPSCALE:
        return None
    fx = min(max(f.cx - fw / 2, 0.0), sw - fw)
    fy = min(max(f.cy - fh / 2, 0.0), sh - fh)
    right = f.cx > sw / 2
    c0, c1 = (0.0, fx) if right else (fx + fw, float(sw))
    cw = c1 - c0
    if cw < CONTENT_MIN_W * sw or CANVAS_W / cw > MAX_UPSCALE:
        return None
    det = [float(v) for v in an.get("col_detail") or []]
    if len(det) != sw or sum(det) <= 0:
        return None
    side = det[int(c0):int(c1)]
    if sum(side) / len(side) < CONTENT_DETAIL * sum(det) / sw:
        return None                      # a blank wall beside him
    ch = min(float(sh), cw / PANEL_ASPECT)
    cw = ch * PANEL_ASPECT
    cx = c1 - cw if right else c0        # keep the edge next to the face
    cy = (sh - ch) / 2

    def ev(*v):
        return tuple(int(x) - int(x) % 2 for x in v)
    return {"face": ev(fw, fh, fx, fy), "content": ev(cw, ch, cx, cy),
            "side": "right" if right else "left"}


def _render_face_content(video: Path, boxes: dict, out: Path) -> Path | None:
    """What is shown on top, the face below: two 1080x960 halves."""
    cw, ch, cx, cy = boxes["content"]
    fw, fh, fx, fy = boxes["face"]
    fc = (f"[0:v]split=2[a][b];"
          f"[a]crop={cw}:{ch}:{cx}:{cy},scale={CANVAS_W}:{PANEL_H}[top];"
          f"[b]crop={fw}:{fh}:{fx}:{fy},scale={CANVAS_W}:{PANEL_H}[bot];"
          f"[top][bot]vstack=inputs=2[vout]")
    return _ff_complex(video, fc, out)


def _render_single_crop(video: Path, shot: Shot, out: Path) -> Path | None:
    w, h, x, y = shot.crop
    vf = f"crop={w}:{h}:{x}:{y},scale={CANVAS_W}:{CANVAS_H}"
    return _ff(video, vf, out)


def _render_action_crop(video: Path, shot: Shot, out: Path) -> Path | None:
    """Action crop -> full-width sharp picture, blur-filled to the canvas.

    NOT _render_single_crop: that force-scales the crop to 1080x1920, which
    is only correct because every other crop mode computes a 9:16 rectangle
    (crop_w = sh*9/16). A 3:4 action window pushed through it would be
    STRETCHED — everyone in frame 30% too wide. Preserve the aspect: scale
    to fill the width, then blur-fill the remaining band exactly the way the
    house layout does, so captions and the hook card still have somewhere to
    sit."""
    w, h, x, y = shot.crop
    fc = (f"[0:v]crop={w}:{h}:{x}:{y},split=2[c0][c1];"
          f"[c0]crop=iw:ih*{BG_TOP}:0:0,scale={CANVAS_W}:{CANVAS_H}:"
          f"force_original_aspect_ratio=increase,"
          f"crop={CANVAS_W}:{CANVAS_H},gblur=sigma=28,"
          f"eq=brightness=-0.03[bg];"
          f"[c1]scale={CANVAS_W}:{CANVAS_H}:"
          f"force_original_aspect_ratio=decrease[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2[vout]")
    return _ff_complex(video, fc, out)


# THE TWO HALVES OF A SPLIT ARE TWO PICTURES (2026-12-16: a Donovan
# Mitchell presser and a Dan Hurley presser were each "stacked twice" —
# the judge: "use one full-frame angle of the presser instead of the
# duplicated stack"). A half was always the full height of the source and
# 9:8 wide, so two faces half a frame-height apart got two halves that
# each showed both of them. A half that would hold the OTHER face too is
# made tighter, round its own face; when it cannot be (its face would not
# fit, or the picture would be blown up past MAX_UPSCALE) there is no
# split.
SPLIT_REACH = 0.8             # a tight half reaches this far to the other
SPLIT_FACE_MIN = 2.0          # a half is at least this many face heights


def split_boxes(sw: float, sh: float, subs: list) -> list | None:
    """[(w, h, x, y), (w, h, x, y)] left to right for a split's two
    halves, or None when they would be the same picture twice."""
    pair = sorted(subs[:2], key=lambda s: s.cx)
    if len(pair) < 2:
        return None
    aspect = CANVAS_W / (CANVAS_H // 2)
    dx = pair[1].cx - pair[0].cx

    def xs(w):
        return [min(max(s.cx - w / 2, 0.0), sw - w) for s in pair]

    def both(w):
        """Does either half hold the other one's face as well?"""
        x0, x1 = xs(w)
        return (x0 < pair[1].cx < x0 + w) or (x1 < pair[0].cx < x1 + w)

    pw, ph = min(float(sw), sh * aspect), float(sh)
    if both(pw):
        pw = 2 * SPLIT_REACH * dx
        ph = pw / aspect
        tallest = max(s.med_h() for s in pair)
        if (pw <= 0 or ph > sh or ph < SPLIT_FACE_MIN * tallest
                or CANVAS_W / pw > MAX_UPSCALE or both(pw)):
            return None
    out = []
    for s, x in zip(pair, xs(pw)):
        y = min(max(s.cy - ph / 2, 0.0), sh - ph)
        out.append(tuple(int(v) - int(v) % 2 for v in (pw, ph, x, y)))
    return out


def _render_split(video: Path, shot: Shot, an: dict, out: Path) -> Path | None:
    """Designed stacked split-screen: two 1080x960 panels, one per subject."""
    sw, sh = an["sw"], an["sh"]
    boxes = split_boxes(sw, sh, shot.subjects)
    if boxes is None:
        return None
    parts, labels = [], []
    for i, (pw, ph, x, y) in enumerate(boxes):
        parts.append(f"[v{i}]crop={pw}:{ph}:{x}:{y},"
                     f"scale={CANVAS_W}:{CANVAS_H // 2}[p{i}]")
        labels.append(f"[p{i}]")
    fc = (f"[0:v]split=2[v0][v1];{parts[0]};{parts[1]};"
          f"{labels[0]}{labels[1]}vstack=inputs=2[vout]")
    return _ff_complex(video, fc, out)


CAM_EDGE = 16.0           # a grey step this big, in most sampled frames
CAM_EDGE_RUN = 0.80       # ...along this share of the face's band is a border
CAM_REACH = 4.0           # look this many face heights out from the face
# A cam whose own box is known may be blown up a little further than a
# guessed one: soft and whole beats sharp with a frame of the game round it.
CAM_RECT_UPSCALE = 4.0
CAM_MIN = 1.5             # a cam is at least this many face heights each way


def cam_rect(video: Path, cam, sw: int, sh: int, dur: float,
             samples: int = 8) -> tuple | None:
    """(x0, y0, x1, y1): the facecam's OWN rectangle, found by its border.

    A facecam is a box laid over the game, and its border is the one
    straight edge that is there in every frame while the game behind it
    moves. A crop sized off the face alone took a slice of the game with
    it whenever the cam was smaller than the guess (Ludwig, 2026-12-13:
    the top panel showed his cam floating in a frame of GTA). So: the
    gradient that PERSISTS across `samples` frames, and on each side of
    the face the nearest line of it that runs most of the face's band. A
    side with no line is the frame edge when that is in reach, else None
    for the whole thing and the caller sizes the crop off the face as
    before (an IRL camera has no border to find). Never raises."""
    try:
        import cv2
        import numpy as np
        h = float(cam.med_h())
        if h <= 0 or dur <= 0:
            return None
        cap = cv2.VideoCapture(str(video))
        xs, ys = [], []
        for k in range(samples):
            cap.set(cv2.CAP_PROP_POS_MSEC, 1000.0 * dur * (k + 0.5) / samples)
            ok, frame = cap.read()
            if not ok:
                continue
            g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.int16)
            # across 3 pixels: a compressed border is a ramp, not a step
            xs.append(np.abs(g[:, 3:] - g[:, :-3]))
            ys.append(np.abs(g[3:, :] - g[:-3, :]))
        cap.release()
        if len(xs) < 4:
            return None
        # the MEDIAN over time: there in most frames, whatever the game did
        gx = np.median(np.stack(xs), axis=0)
        gy = np.median(np.stack(ys), axis=0)
        reach = CAM_REACH * h
        bx0, bx1 = int(max(0, cam.cx - h)), int(min(sw - 1, cam.cx + h))
        by0, by1 = int(max(0, cam.cy - h)), int(min(sh - 1, cam.cy + h))
        col_run = (gx[by0:by1, :] >= CAM_EDGE).mean(axis=0)   # per column
        row_run = (gy[:, bx0:bx1] >= CAM_EDGE).mean(axis=1)   # per row

        def nearest(run, start, step, limit, edge):
            i = int(start)
            while 0 <= i < len(run) and abs(i - start) <= reach:
                if run[i] >= CAM_EDGE_RUN:
                    return i
                i += step
            return edge if abs(edge - start) <= reach else None

        x0 = nearest(col_run, cam.cx - h * 0.7, -1, sw, 0)
        x1 = nearest(col_run, cam.cx + h * 0.7, 1, sw, sw - 1)
        y0 = nearest(row_run, cam.cy - h * 0.8, -1, sh, 0)
        y1 = nearest(row_run, cam.cy + h * 0.8, 1, sh, sh - 1)
        if None in (x0, x1, y0, y1):
            return None
        if x1 - x0 < CAM_MIN * h or y1 - y0 < CAM_MIN * h:
            return None
        return int(x0) + 5, int(y0) + 5, int(x1) - 2, int(y1) - 2
    except Exception:  # noqa: BLE001
        return None


def _cam_box(cam, sw: int, sh: int, panel_h: int,
             face_heights: float, rect: tuple | None = None) -> tuple | None:
    """(w, h, x, y) of the facecam crop for a `panel_h` tall panel, or None
    when it would have to be blown up to mush (Law 8)."""
    aspect = CANVAS_W / panel_h
    if rect is not None:
        # the cam's own box: the largest panel-shaped window inside it,
        # over the face
        rx0, ry0, rx1, ry1 = rect
        rw, rh = rx1 - rx0, ry1 - ry0
        ch = min(rh, rw / aspect)
        cw = ch * aspect
        if cw > 0 and CANVAS_W / cw <= CAM_RECT_UPSCALE:
            cx = min(max(cam.cx - cw / 2, rx0), rx1 - cw)
            cy = min(max(cam.cy - ch * 0.45, ry0), ry1 - ch)
            return (int(cw) - int(cw) % 2, int(ch) - int(ch) % 2,
                    int(cx), int(cy))
    ch = cam.med_h() * face_heights
    cw = ch * aspect
    if cw > sw or ch > sh or CANVAS_W / cw > MAX_UPSCALE:
        return None
    cx = min(max(cam.cx - cw / 2, 0), sw - cw)
    cy = min(max(cam.cy - ch / 2, 0), sh - ch)
    return int(cw) - int(cw) % 2, int(ch) - int(ch) % 2, int(cx), int(cy)


def game_window(an: dict, cam_box: tuple) -> tuple | None:
    """(w, h, x, y): the part of the stream that fills the panel under the
    cam: a GAME_PANEL-shaped window over where the picture MOVES, with the
    facecam's own columns left out of the count so the window leans away
    from the corner the cam sits in (the face is already the top panel;
    showing it twice was half of what made the old layout read as a
    repost). None when the source is too square for the crop to buy
    anything; the caller then fits the whole frame as before."""
    sw = int(an.get("sw") or 0)
    col = [float(v) for v in (an.get("col_energy") or [])]
    if len(col) == sw and sw:
        cw, _ch, cx, _cy = cam_box
        for i in range(max(0, int(cx)), min(sw, int(cx + cw))):
            col[i] = 0.0
    return action_window(dict(an, col_energy=col),
                         aspect=(CANVAS_W, GAME_PANEL_H))


def _render_stacked(video: Path, shot: Shot, an: dict,
                    out: Path, summary: dict | None = None) -> Path | None:
    """Facecam panel on top, the GAME filling everything under it, cropped
    to where it moves. No blurred fill anywhere in the frame. A source too
    square to crop keeps the old fitted layout (`_render_stacked_fit`)."""
    sw, sh = an["sw"], an["sh"]
    cam = shot.subjects[0]
    rect = cam_rect(video, cam, sw, sh, float(an.get("dur") or 0))
    box = _cam_box(cam, sw, sh, CAM_PANEL_H, CAM_FACE_HEIGHTS, rect)
    # the game window leans away from the whole cam, not just our crop of it
    away = ((rect[2] - rect[0], rect[3] - rect[1], rect[0], rect[1])
            if rect else box)
    win = game_window(an, away) if box else None
    if box is None or win is None:
        return _render_stacked_fit(video, shot, an, out, summary)
    cw, ch, cx, cy = box
    gw, gh, gx, gy = win
    fc = (
        f"[0:v]split=2[c][g];"
        f"[c]crop={cw}:{ch}:{cx}:{cy},"
        f"scale={CANVAS_W}:{CAM_PANEL_H}:flags=lanczos,setsar=1[cam];"
        f"[g]crop={gw}:{gh}:{gx}:{gy},"
        f"scale={CANVAS_W}:{GAME_PANEL_H}:flags=lanczos,setsar=1[game];"
        f"[cam][game]vstack=inputs=2[vout]"
    )
    if summary is not None:
        summary.update(seam=CAM_PANEL_H, fill="full",
                       cam_rect=list(rect) if rect else None,
                       cam_box=[cw, ch, cx, cy], game_box=[gw, gh, gx, gy])
    return _ff_complex(video, fc, out)


def _render_stacked_fit(video: Path, shot: Shot, an: dict, out: Path,
                        summary: dict | None = None) -> Path | None:
    """The layout before 2026-12-15: cam on top, the WHOLE frame fitted
    under it, blurred fill below. Only for a source the full-frame layout
    cannot take (too square to crop, or a cam too small for the tall
    panel)."""
    sw, sh = an["sw"], an["sh"]
    cam = shot.subjects[0]
    box = _cam_box(cam, sw, sh, FIT_CAM_PANEL_H, 2.4)
    if box is None:
        return None
    cw, ch, cx, cy = box
    game_h = int(round(sh * CANVAS_W / sw))         # fit full width
    game_h -= game_h % 2
    fc = (
        f"[0:v]split=3[c][g][b];"
        f"[c]crop={cw}:{ch}:{cx}:{cy},"
        f"scale={CANVAS_W}:{FIT_CAM_PANEL_H}[cam];"
        f"[g]scale={CANVAS_W}:{game_h}[game];"
        f"[b]crop=iw:ih*{BG_TOP}:0:0,"
        f"scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio="
        f"increase,crop={CANVAS_W}:{CANVAS_H},gblur=sigma=24,"
        f"eq=brightness=-0.12:saturation=1.15[bg];"
        f"[bg][cam]overlay=0:0[t1];"
        f"[t1][game]overlay=0:{FIT_CAM_PANEL_H}[vout]"
    )
    if summary is not None:
        summary.update(seam=FIT_CAM_PANEL_H, fill="fit")
    return _ff_complex(video, fc, out)


def _render_cameras(video: Path, cams: list, an: dict,
                    out: Path) -> Path | None:
    """Each camera shot cut out and framed on its own, joined back in
    order. A 9:16 crop fills the canvas; any other window (the action crop,
    or the whole frame) is blur-filled the way _render_action_crop does."""
    sw, sh = an["sw"], an["sh"]
    k = len(cams)
    parts = [f"[0:v]split={k}" + "".join(f"[v{i}]" for i in range(k))]
    for i, c in enumerate(cams):
        end = "" if i == k - 1 else f":end={c['t1']:.3f}"
        head = (f"[v{i}]trim=start={c['t0']:.3f}{end},setpts=PTS-STARTPTS")
        w, h, x, y = c["crop"] or (sw - sw % 2, sh - sh % 2, 0, 0)
        if abs(w / h - 9 / 16) < 0.01:
            parts.append(f"{head},crop={w}:{h}:{x}:{y},"
                         f"scale={CANVAS_W}:{CANVAS_H},setsar=1[s{i}]")
        else:
            parts.append(
                f"{head},crop={w}:{h}:{x}:{y},split=2[b{i}][f{i}];"
                f"[b{i}]crop=iw:ih*{BG_TOP}:0:0,scale={CANVAS_W}:{CANVAS_H}:"
                f"force_original_aspect_ratio=increase,"
                f"crop={CANVAS_W}:{CANVAS_H},gblur=sigma=28,"
                f"eq=brightness=-0.03[g{i}];"
                f"[f{i}]scale={CANVAS_W}:{CANVAS_H}:"
                f"force_original_aspect_ratio=decrease[h{i}];"
                f"[g{i}][h{i}]overlay=(W-w)/2:(H-h)/2,setsar=1[s{i}]")
    parts.append("".join(f"[s{i}]" for i in range(k))
                 + f"concat=n={k}:v=1:a=0[vout]")
    return _ff_complex(video, ";".join(parts), out)


def _camera_bands(cams: list, an: dict) -> list:
    """Face bands of every framed shot (the overlay layer avoids them all)."""
    sh = an["sh"]
    bands = []
    for c in cams:
        f = c.get("face")
        if f and c.get("crop") and abs(c["crop"][0] / c["crop"][1]
                                       - 9 / 16) < 0.01:
            band = [round(max(0.0, (f["cy"] - f["h"]) / sh), 3),
                    round(min(1.0, (f["cy"] + f["h"]) / sh), 3)]
            if band not in bands:
                bands.append(band)
    return bands


def _face_bands(shot: Shot, an: dict) -> list:
    """Vertical [y0, y1] bands (fractions of the 1920 output height) that
    contain faces — the overlay layer must not place graphics there (§15).
    Bands are generous (±1 face height around the center)."""
    sh = an["sh"]
    bands = []
    if shot.mode in ("closeup", "two_shot"):
        # full-height crop scaled to 1920: y fractions carry over directly
        for s in shot.subjects:
            h = s.med_h()
            bands.append([max(0.0, (s.cy - h) / sh),
                          min(1.0, (s.cy + h) / sh)])
    elif shot.mode == "split":
        subs = sorted(shot.subjects[:2], key=lambda s: s.cx)
        boxes = split_boxes(an["sw"], sh, subs) or [(0, sh, 0, 0)] * 2
        for i, s in enumerate(subs):
            h = s.med_h()
            _, bh, _, by = boxes[i]
            y0 = min(1.0, max(0.0, (s.cy - h - by) / bh)) * 0.5 + i * 0.5
            y1 = min(1.0, max(0.0, (s.cy + h - by) / bh)) * 0.5 + i * 0.5
            bands.append([y0, y1])
    elif shot.mode == "stacked":
        bands.append([0.0, CAM_PANEL_H / CANVAS_H])   # whole cam panel
    return [[round(a, 3), round(b, 3)] for a, b in bands]


def _ff(video: Path, vf: str, out: Path) -> Path | None:
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf", vf,
             "-r", str(FPS), "-c:v", "libx264", "-preset", "medium",
             "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)],
            check=True, timeout=_T)
        return out if out.exists() else None
    except Exception:  # noqa: BLE001
        return None


def _ff_complex(video: Path, fc: str, out: Path) -> Path | None:
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(video),
             "-filter_complex", fc, "-map", "[vout]", "-map", "0:a?",
             "-r", str(FPS), "-c:v", "libx264", "-preset", "medium",
             "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)],
            check=True, timeout=_T)
        return out if out.exists() else None
    except Exception:  # noqa: BLE001
        return None


def whole_faces(an: dict, cams: list, aspect: tuple) -> list:
    """Every camera shot's framing with no face cut by its edge, and a
    whole-frame shot given the `aspect` window that holds its faces."""
    out = []
    for c in cams:
        crop = c.get("crop")
        new = keep_faces(an, crop, c["t0"], c["t1"],
                         widen=not c.get("one")) if crop \
            else wide_window(an, c["t0"], c["t1"], aspect)
        if new and (not crop or tuple(new) != tuple(crop)):
            c = dict(c, crop=new, why=(c.get("why") or "") + (
                " — moved or widened so no face is cut by the frame edge"
                if crop else " — its faces and its motion, not the whole "
                "frame in a band"))
        out.append(c)
    return out


def _wide_fallback(video: Path, work: Path, an: dict,
                   summary: dict) -> tuple[Path | None, dict]:
    """A broadcast no plan could frame: the wide window, not the whole
    frame in a thin band."""
    win = wide_window(an)
    if win is None:
        return None, summary
    why = summary.get("reason", "") + (" — the window on its faces and "
                                       "motion instead of the whole frame")
    shot = Shot(mode="action", reason=why, subjects=[], crop=win)
    rendered = _render_action_crop(video, shot, work / "shotplan.mp4")
    if rendered is not None:
        summary.update(layout="action", reason=why, crop=list(win),
                       shots=[{"mode": "action", "reason": why}])
    return rendered, summary


SUB_BAND = 0.35        # the bottom of the source subtitles sit in
SUB_SPAN = 0.6         # text across this much of the width is a subtitle
SUB_FRAMES = 2         # ... in this many sampled frames


def _text_span(img: Path) -> float:
    """How much of the picture's width confident words (tesseract, >= 70,
    3+ letters) run across, 0..1. 0 without tesseract."""
    import re as _re
    import subprocess as _sp
    try:
        r = _sp.run(["tesseract", str(img), "-", "--psm", "11", "tsv"],
                    capture_output=True, text=True, timeout=60)
        from PIL import Image
        with Image.open(img) as im:
            width = im.width
    except Exception:  # noqa: BLE001
        return 0.0
    xs = []
    for row in (r.stdout or "").splitlines()[1:]:
        c = row.split("\t")
        if len(c) < 12:
            continue
        try:
            conf, left, w = float(c[10]), int(c[6]), int(c[8])
        except ValueError:
            continue
        if conf >= 70 and len(_re.sub(r"[^A-Za-z]", "", c[11])) >= 3:
            xs += [left, left + w]
    return (max(xs) - min(xs)) / width if xs and width else 0.0


def subtitle_spans(video: Path, dur: float, samples: int = 5) -> list:
    """How wide the words in the bottom band run, per sampled frame (0..1)."""
    import subprocess as _sp
    import tempfile as _tf
    spans = []
    try:
        with _tf.TemporaryDirectory() as td:
            for k in range(samples):
                t = dur * (k + 0.5) / samples
                fr = Path(td) / f"s{k}.png"
                _sp.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}",
                         "-i", str(video), "-frames:v", "1", "-vf",
                         f"crop=iw:ih*{SUB_BAND}:0:ih*{1 - SUB_BAND},"
                         "scale=iw*2:-2,format=gray", str(fr)],
                        check=True, timeout=60, capture_output=True)
                spans.append(round(_text_span(fr), 3))
    except Exception:  # noqa: BLE001
        return spans
    return spans


def burned_subtitles(video: Path, dur: float, samples: int = 5) -> bool:
    """Does a landscape source carry subtitles burned into its bottom,
    running wider than any 9:16 crop could keep? Cropping them cuts every
    line off at both ends (Yaxel Lendeborg on Luka, posted 2026-10-23:
    a press conference whose own subtitles read "atching all the whining
    ar..."), so such a source is shown whole. Never raises."""
    spans = subtitle_spans(video, dur, samples)
    LAST_SPANS[:] = spans
    return sum(1 for x in spans if x >= SUB_SPAN) >= SUB_FRAMES


LAST_SPANS: list = []     # the last burned_subtitles() read, for the ledger


def build(video: Path, work: Path,
          analyze_on: Path | None = None,
          an: dict | None = None, title: str = "",
          broadcast: bool = False,
          captioned: bool | None = None) -> tuple[Path | None, dict]:
    """Analyze → classify → plan → render. (path|None, summary). NEVER
    raises; None → caller's blur-fill whole-frame fallback.

    `analyze_on` (playbook §3): analysis belongs to the SOURCE — pass the
    unretimed cut here when `video` is the Stage-1 program, whose zooms and
    replays scatter a face across position clusters and dilute presence.
    Both share the same frame geometry, so the plan's crops apply to both.

    `an` is an ALREADY-COMPUTED analysis of `analyze_on`. clip_edit runs
    analyze(cut) up front to decide the calm treatment and then called this
    with analyze_on=cut, so the identical full cv2 decode + Haar pass ran
    twice per render for the same answer. Pass it through instead.

    `broadcast` is a source that is television, not a stream (the sports
    channel): no facecam-over-gameplay or face-beside-content layout, a
    still "face" frames nothing, no crop cuts through a face, and a shot
    no tall crop serves is a taller window, never the whole frame shrunk
    to a band (see `keep_faces`).

    `captioned` is what a caller that READ the screen against what is said
    knows: False, the words on screen are not what is being said (a name
    bar, a ticker, a headline strap), so they are no reason to show the
    whole frame; None, nobody read it and wide words in the bottom band
    are taken for subtitles as before."""
    summary = {"layout": "wide", "reason": "analysis unavailable",
               "shots": []}
    try:
        if an is None:
            an = analyze(analyze_on or video)
        if an is None:
            return None, summary
        if broadcast:
            an = live_subjects(an)
        # NOT A CROP THAT CUTS THE FOOTAGE'S OWN SUBTITLES OFF: the whole
        # frame instead (operator, 2026-10-28: "we won't play clips that
        # don't make sense")
        subbed = an["sw"] > an["sh"] and burned_subtitles(
            analyze_on or video, _probe_wh_dur(analyze_on or video)[2])
        if an["sw"] > an["sh"]:
            summary["subtitle_spans"] = list(LAST_SPANS)
        if subbed and captioned is False:
            # A TICKER IS NOT A SUBTITLE (the judge, 2026-12-21, of Paul
            # Skenes on a talk show with a name bar and a scrolling ticker
            # under him: "a small letterboxed strip"). Words ran across
            # the bottom band, so the whole frame went out in a band on a
            # blur, while the read of those words against the transcript
            # had already said they were not what he was saying.
            summary["graphics_not_subtitles"] = True
            subbed = False
        if subbed:
            summary["reason"] = ("the footage has its own subtitles across "
                                 "the frame — shown whole, not cropped")
            return None, summary
        if analyze_on is not None:
            vw, vh, _ = _probe_wh_dur(video)
            if (vw, vh) != (an["sw"], an["sh"]):
                summary["reason"] = ("source/program geometry mismatch "
                                     f"({an['sw']}x{an['sh']} vs {vw}x{vh})")
                return None, summary
        layout, subs, reason = classify(an)
        if broadcast and layout == "facecam_gameplay":
            layout = "wide"
            reason = ("a small face in a broadcast is a person in the "
                      "shot, not a facecam — one window that keeps them")
        if broadcast and layout == "wide" and alone_at_a_mic(an, subs):
            layout = "closeup"
            reason = ("one person talking for the whole clip and nobody "
                      "else in the shot — a tall window on them, not a "
                      "band of the frame on a blur")
        summary.update(layout=layout, reason=reason,
                       n_subjects=len([s for s in an["subjects"]
                                       if getattr(s, "presence", 0)
                                       >= PERSIST_MIN]))
        if layout in ("wide", "closeup") and not broadcast:
            boxes = face_and_content(an)
            if boxes is not None:
                out = work / "shotplan.mp4"
                rendered = _render_face_content(video, boxes, out)
                if rendered is not None:
                    why = (f"face on the {boxes['side']} beside what it is "
                           "showing — that on top, the face below")
                    summary.update(layout="face_content", reason=why,
                                   shots=[{"mode": "face_content",
                                           "reason": why}],
                                   face_bands=[[0.5, 1.0]])
                    return rendered, summary
        # EVERY CAMERA GETS ITS OWN FRAMING when one crop would cut a
        # shot's face off; otherwise the one-crop plans below, unchanged
        same = analyze_on is None or abs(
            _probe_wh_dur(video)[2] - float(an.get("dur") or 0)) <= 0.25
        looked = framed(an, video, work, title) if same and layout in (
            "closeup", "two_shot", "wide") else None
        cams = looked or (cameras(an, layout, subs, reason) if same
                          else None)
        if cams and broadcast:
            cams = whole_faces(an, cams, WHOLE_ASPECT if looked
                               else ACTION_CROP_ASPECT)
        if cams:
            rendered = _render_cameras(video, cams, an, work / "shotplan.mp4")
            if rendered is not None:
                why = (f"{len(cams)} camera shot(s), each framed by a look "
                       "at it" if looked else
                       f"{len(cams)} camera shots, each framed on its own — "
                       f"one crop ({layout}) cut a face off")
                summary.update(
                    layout="cameras", reason=why,
                    shots=[{"mode": "camera", "t0": round(c["t0"], 2),
                            "t1": round(c["t1"], 2), "reason": c["why"],
                            "crop": list(c["crop"]) if c["crop"] else None}
                           for c in cams],
                    face_bands=_camera_bands(cams, an))
                return rendered, summary
        if layout == "wide":
            # NO TRACKABLE FACE IS NOT A REASON TO GIVE UP ON FRAMING.
            # This returned None, and the caller then blur-filled the whole
            # 16:9 frame into 9:16 — a 31.6% sharp band. Point the camera at
            # the motion instead; the footage fills three quarters of the
            # canvas and the clip stops looking like a repost.
            win = action_window(an)
            if broadcast:
                win = wide_window(an)
            if win is not None:
                shot = Shot(mode="action", reason=reason + " — cropped to "
                            "the motion instead of shrinking the whole frame",
                            subjects=[], crop=win)
                out = work / "shotplan.mp4"
                rendered = _render_action_crop(video, shot, out)
                if rendered is not None:
                    summary.update(layout="action",
                                   reason=shot.reason,
                                   shots=[{"mode": "action",
                                           "reason": shot.reason}],
                                   crop=list(win))
                    return rendered, summary
            return None, summary
        shots = plan(an, layout, subs, reason)
        if not shots:
            summary["reason"] += " (plan refused: containment guard)"
            return _wide_fallback(video, work, an, summary) if broadcast \
                else (None, summary)
        summary["shots"] = [{"mode": s.mode, "reason": s.reason}
                            for s in shots]
        shot = shots[0]                    # calm single-shot plans this phase
        out = work / "shotplan.mp4"
        widened = False
        if broadcast and shot.crop and shot.mode in ("closeup", "two_shot"):
            kept = keep_faces(an, shot.crop)
            widened = abs(kept[0] / kept[1] - 9 / 16) >= 0.01
            if kept != tuple(shot.crop):
                shot.crop = kept
                summary["reason"] += (" — moved or widened so no face is "
                                      "cut by the frame edge")
                summary["crop"] = list(kept)
        if widened:
            rendered = _render_action_crop(video, shot, out)
        elif shot.mode in ("closeup", "two_shot"):
            rendered = _render_single_crop(video, shot, out)
        elif shot.mode == "split":
            rendered = _render_split(video, shot, an, out)
        elif shot.mode == "stacked":
            rendered = _render_stacked(video, shot, an, out, summary)
        else:
            rendered = None
        if rendered is None:
            summary["shots"] = []
            summary["reason"] += " (render fell back to whole frame)"
            if broadcast:
                return _wide_fallback(video, work, an, summary)
        elif not widened:
            summary["face_bands"] = _face_bands(shot, an)
            if shot.mode == "stacked" and summary.get("seam"):
                summary["face_bands"] = [
                    [0.0, round(summary["seam"] / CANVAS_H, 3)]]
        return rendered, summary
    except Exception as e:  # noqa: BLE001
        summary["reason"] = f"shot_plan error (fell back): " \
                            f"{type(e).__name__}"
        return None, summary
