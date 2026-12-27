"""contact_sheet.py: the every-Nth-frame test pass as files.

Director rule (tools/data3d/README.md): "a fast every-10th-frame test pass viewed at full size before any full
render". This makes that pass from an mp4 OR a folder of rendered frames (`f*.png`, the renderer's layout):

  python tools/data3d/qa/contact_sheet.py out/story.mp4                 # every 10th frame
  python tools/data3d/qa/contact_sheet.py out/frames --every 5 --out qa/frames_sheet

It writes
  <out>/frames/f000000.png, f000010.png, ...   every Nth frame at FULL source resolution (view these at full size)
  <out>/sheet.png                                a 4-wide grid of those tiles, the source frame number and timecode
                                                 burned into a band under each tile (never over the picture)
and prints one line: frames=<total in the source> every=<N> tiles=<k> sheet=<path>.

A long clip is split into several sheets (`sheet_01.png`, `sheet_02.png`, ...) of at most `--per-sheet` tiles so each
one still opens at a size a viewer can read. The tiles themselves are never downscaled: the grid is the overview, the
tile PNGs are the test pass.

Only ffmpeg/ffprobe and Pillow are needed; nothing here imports Blender or the pipeline.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

COLS = 4            # the grid is 4 wide, always (the README's "every-10th-frame test pass" is read 4 across)
TILE_W = 540        # grid tile width in px: 1080-wide frames land at half size, four to a 2160 px row
PER_SHEET = 40      # tiles per sheet PNG before a second sheet is started
BAND_FRAC = 0.09    # label band height as a fraction of the tile width
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
_DIGITS = re.compile(r"(\d+)(?!.*\d)")


class ContactSheetError(RuntimeError):
    pass


@dataclass
class Tile:
    frame: int          # source frame number (0-based)
    path: Path          # the full-resolution PNG
    seconds: float      # frame / fps, 0.0 when the fps is unknown


@dataclass
class Result:
    source: Path
    total_frames: int
    every: int
    fps: float
    tiles: list[Tile] = field(default_factory=list)
    sheets: list[Path] = field(default_factory=list)

    def summary(self) -> str:
        sheet = ",".join(str(p) for p in self.sheets) if self.sheets else "-"
        return f"frames={self.total_frames} every={self.every} tiles={len(self.tiles)} sheet={sheet}"


# ----------------------------------------------------------------------------------------------- ffmpeg

def _tool(name: str) -> str:
    exe = shutil.which(name)
    if not exe:
        raise ContactSheetError(f"{name} not on PATH")
    return exe


def probe(mp4: Path) -> tuple[int, float, int, int]:
    """(frame count, fps, width, height) of the first video stream. Counts decoded frames: nb_frames in the header is
    missing or wrong for a vfr or fragmented file, and a test pass must label the frame it really shows."""
    cmd = [_tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_frames",
           "-show_entries", "stream=nb_read_frames,nb_frames,r_frame_rate,avg_frame_rate,width,height",
           "-of", "json", str(mp4)]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise ContactSheetError(f"ffprobe failed on {mp4}: {out.stderr.strip()}")
    streams = json.loads(out.stdout or "{}").get("streams") or []
    if not streams:
        raise ContactSheetError(f"no video stream in {mp4}")
    s = streams[0]
    n = s.get("nb_read_frames") or s.get("nb_frames") or "0"
    rate = s.get("avg_frame_rate") or s.get("r_frame_rate") or "0/1"
    try:
        fps = float(Fraction(rate))
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    return int(n), fps, int(s.get("width", 0)), int(s.get("height", 0))


def extract_every(mp4: Path, every: int, dest: Path) -> tuple[list[Tile], int, float]:
    """Decode the mp4 once and write frame 0, N, 2N, ... as f<frame>.png at source resolution.
    Returns (tiles, total frames in the source, fps)."""
    dest.mkdir(parents=True, exist_ok=True)
    total, fps, _, _ = probe(mp4)
    with tempfile.TemporaryDirectory(prefix="sheet_", dir=str(dest)) as tmp:
        pattern = str(Path(tmp) / "x%08d.png")
        cmd = [_tool("ffmpeg"), "-y", "-loglevel", "error", "-i", str(mp4),
               "-vf", f"select='not(mod(n\\,{every}))'", "-fps_mode", "vfr", pattern]
        out = subprocess.run(cmd, capture_output=True, text=True)
        if out.returncode != 0:
            raise ContactSheetError(f"ffmpeg failed on {mp4}: {out.stderr.strip()}")
        raw = sorted(Path(tmp).glob("x*.png"))
        tiles: list[Tile] = []
        for i, p in enumerate(raw):
            frame = i * every
            final = dest / f"f{frame:06d}.png"
            if final.exists():
                final.unlink()
            p.replace(final)
            tiles.append(Tile(frame=frame, path=final, seconds=(frame / fps) if fps else 0.0))
    if not tiles:
        raise ContactSheetError(f"ffmpeg decoded no frames from {mp4}")
    if total <= 0:
        # a header with no count: the decode tells us at least how far the selection reached
        total = (tiles[-1].frame + 1)
    return tiles, total, fps


# ----------------------------------------------------------------------------------------------- frame folders

def _frame_number(path: Path, index: int) -> int:
    m = _DIGITS.search(path.stem)
    return int(m.group(1)) if m else index


def list_frames(folder: Path) -> list[Path]:
    frames = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT]
    # numeric order by the trailing digits, then by name, so f10 sorts after f9
    frames.sort(key=lambda p: (_frame_number(p, 1 << 30), p.name))
    return frames


def pick_every(folder: Path, every: int, dest: Path, fps: float) -> tuple[list[Tile], int]:
    frames = list_frames(folder)
    if not frames:
        raise ContactSheetError(f"no frames (png/jpg) in {folder}")
    dest.mkdir(parents=True, exist_ok=True)
    tiles: list[Tile] = []
    for i, p in enumerate(frames):
        if i % every:
            continue
        frame = _frame_number(p, i)
        final = dest / f"f{frame:06d}.png"
        if p.suffix.lower() == ".png":
            shutil.copyfile(p, final)
        else:
            Image.open(p).convert("RGB").save(final)
        tiles.append(Tile(frame=frame, path=final, seconds=(frame / fps) if fps else 0.0))
    return tiles, len(frames)


# ----------------------------------------------------------------------------------------------- the grid

def _font(size: int) -> ImageFont.ImageFont:
    for name in ("DejaVuSansMono-Bold.ttf", "DejaVuSansMono.ttf", "consolab.ttf", "consola.ttf", "arialbd.ttf",
                 "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def label_for(tile: Tile, fps: float) -> str:
    if fps:
        return f"f{tile.frame:06d}  {tile.seconds:6.2f}s"
    return f"f{tile.frame:06d}"


def band_height(tile_w: int) -> int:
    return max(24, int(round(tile_w * BAND_FRAC)))


def build_sheet(tiles: list[Tile], out: Path, fps: float, cols: int = COLS, tile_w: int = TILE_W) -> Path:
    """One grid PNG: every tile scaled to `tile_w` wide (aspect kept), a dark band under each carrying the frame
    number and timecode in white. The band sits OUTSIDE the picture so no label ever hides a defect."""
    if not tiles:
        raise ContactSheetError("no tiles for a sheet")
    with Image.open(tiles[0].path) as first:
        w0, h0 = first.size
    tile_h = max(1, int(round(h0 * tile_w / w0)))
    band = band_height(tile_w)
    gutter = max(4, tile_w // 60)
    rows = math.ceil(len(tiles) / cols)
    W = cols * tile_w + (cols + 1) * gutter
    H = rows * (tile_h + band) + (rows + 1) * gutter
    sheet = Image.new("RGB", (W, H), (28, 28, 30))
    draw = ImageDraw.Draw(sheet)
    font = _font(max(12, int(band * 0.62)))
    font_px = getattr(font, "size", 12)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        x = gutter + c * (tile_w + gutter)
        y = gutter + r * (tile_h + band + gutter)
        with Image.open(t.path) as im:
            im = im.convert("RGB")
            if im.size != (w0, h0):
                im = im.resize((w0, h0), Image.LANCZOS)
            im = im.resize((tile_w, tile_h), Image.LANCZOS)
            sheet.paste(im, (x, y))
        by = y + tile_h
        draw.rectangle([x, by, x + tile_w - 1, by + band - 1], fill=(0, 0, 0))
        draw.text((x + gutter, by + (band - font_px) // 2 - 1), label_for(t, fps), fill=(255, 255, 255), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=False)
    return out


def tile_boxes(n: int, w0: int, h0: int, cols: int = COLS, tile_w: int = TILE_W) -> list[tuple[int, int, int, int]]:
    """Where tile i's LABEL BAND sits on the sheet (x0, y0, x1, y1), in the same arithmetic build_sheet uses. The test
    reads these to prove a label was burned in; a reviewer can use them to crop a band."""
    tile_h = max(1, int(round(h0 * tile_w / w0)))
    band = band_height(tile_w)
    gutter = max(4, tile_w // 60)
    boxes = []
    for i in range(n):
        r, c = divmod(i, cols)
        x = gutter + c * (tile_w + gutter)
        y = gutter + r * (tile_h + band + gutter) + tile_h
        boxes.append((x, y, x + tile_w, y + band))
    return boxes


# ----------------------------------------------------------------------------------------------- entry

def make(source: Path, every: int = 10, out: Path | None = None, cols: int = COLS, tile_w: int = TILE_W,
         per_sheet: int = PER_SHEET, fps: float = 0.0) -> Result:
    source = Path(source)
    if every < 1:
        raise ContactSheetError("--every must be 1 or more")
    if out is None:
        out = source.with_name(f"{source.stem}_sheet") if source.is_file() else source.parent / f"{source.name}_sheet"
    out = Path(out)
    frames_dir = out / "frames"
    if source.is_dir():
        tiles, total = pick_every(source, every, frames_dir, fps)
    elif source.is_file():
        tiles, total, fps = extract_every(source, every, frames_dir)
    else:
        raise ContactSheetError(f"{source} is neither a file nor a folder")
    res = Result(source=source, total_frames=total, every=every, fps=fps, tiles=tiles)
    chunks = [tiles[i:i + per_sheet] for i in range(0, len(tiles), per_sheet)] if per_sheet > 0 else [tiles]
    for k, chunk in enumerate(chunks, 1):
        name = "sheet.png" if len(chunks) == 1 else f"sheet_{k:02d}.png"
        res.sheets.append(build_sheet(chunk, out / name, fps, cols=cols, tile_w=tile_w))
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("source", help="an mp4, or a folder of frames (f*.png)")
    ap.add_argument("--every", "-n", type=int, default=10, help="keep every Nth frame (default 10)")
    ap.add_argument("--out", help="output folder (default: <source>_sheet beside the source)")
    ap.add_argument("--cols", type=int, default=COLS, help=f"grid columns (default {COLS})")
    ap.add_argument("--tile-width", type=int, default=TILE_W, help=f"grid tile width in px (default {TILE_W})")
    ap.add_argument("--per-sheet", type=int, default=PER_SHEET, help=f"tiles per sheet PNG (default {PER_SHEET})")
    ap.add_argument("--fps", type=float, default=0.0, help="fps for timecodes when the source is a frame folder")
    a = ap.parse_args(argv)
    try:
        res = make(Path(a.source), a.every, Path(a.out) if a.out else None, cols=a.cols, tile_w=a.tile_width,
                   per_sheet=a.per_sheet, fps=a.fps)
    except ContactSheetError as e:
        print(f"contact_sheet: {e}", file=sys.stderr)
        return 2
    print(res.summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
