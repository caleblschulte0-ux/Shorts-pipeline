"""The every-Nth-frame test pass is made by contact_sheet.py, and this proves it on a synthetic clip.

Runs under pytest (`python -m pytest tools/data3d/qa/test_contact_sheet.py`) or on its own
(`python tools/data3d/qa/test_contact_sheet.py`). Needs ffmpeg/ffprobe on PATH and Pillow, nothing else.

A 3-second testsrc clip at 30 fps is 90 frames; every 10th frame is frames 0, 10, ..., 80: nine tiles. The grid is
4 wide, so that is three rows. A label is proven present by reading the sheet back: the band under every tile is
black with white text, so a band with no bright pixels has no label.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import contact_sheet as cs  # noqa: E402

FPS = 30
SECONDS = 3
W, H = 320, 240
TOTAL = FPS * SECONDS                      # 90
EVERY = 10
EXPECT_TILES = -(-TOTAL // EVERY)          # ceil(90/10) = 9: frames 0,10,...,80


def _need_ffmpeg() -> None:
    for t in ("ffmpeg", "ffprobe"):
        if not shutil.which(t):
            raise RuntimeError(f"{t} is not on PATH; the contact sheet cannot be tested without it")


def make_clip(path: Path) -> None:
    """3 s of ffmpeg's testsrc (a moving counter and colour bars) at 30 fps, constant frame rate."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size={W}x{H}:rate={FPS}",
           "-t", str(SECONDS), "-r", str(FPS), "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
           str(path)]
    subprocess.run(cmd, check=True)


def _band_has_text(sheet: Image.Image, box: tuple[int, int, int, int]) -> bool:
    """A label band is black with white text: present when it holds bright pixels AND dark pixels."""
    crop = sheet.crop(box).convert("L")
    hist = crop.histogram()
    bright = sum(hist[200:])
    dark = sum(hist[:60])
    return bright > 20 and dark > bright


def test_every_tenth_frame_from_mp4(tmp_path: Path | None = None) -> None:
    _need_ffmpeg()
    tmp = Path(tmp_path) if tmp_path else Path(tempfile.mkdtemp(prefix="sheet_test_"))
    clip = tmp / "clip.mp4"
    make_clip(clip)
    res = cs.make(clip, every=EVERY, out=tmp / "sheet")

    assert res.total_frames == TOTAL, f"source frame count {res.total_frames} != {TOTAL}"
    assert len(res.tiles) == EXPECT_TILES, f"{len(res.tiles)} tiles, expected {EXPECT_TILES}"
    assert [t.frame for t in res.tiles] == list(range(0, TOTAL, EVERY))
    assert abs(res.fps - FPS) < 0.01
    assert "frames=90 every=10 tiles=9" in res.summary()

    # every tile is a PNG at FULL source resolution
    for t in res.tiles:
        assert t.path.exists(), f"missing tile {t.path}"
        with Image.open(t.path) as im:
            assert im.size == (W, H), f"{t.path.name} is {im.size}, not source size {(W, H)}"

    # one sheet, 4 wide, three rows for nine tiles, every band labelled
    assert len(res.sheets) == 1
    sheet = Image.open(res.sheets[0]).convert("RGB")
    boxes = cs.tile_boxes(len(res.tiles), W, H)
    cols = cs.COLS
    rows = -(-EXPECT_TILES // cols)
    assert rows == 3
    expect_w = cols * cs.TILE_W + (cols + 1) * max(4, cs.TILE_W // 60)
    assert sheet.width == expect_w, f"sheet is {sheet.width} wide, expected {expect_w} for a {cols}-wide grid"
    for i, box in enumerate(boxes):
        assert _band_has_text(sheet, box), f"tile {i} (frame {res.tiles[i].frame}) has no burned-in label"
    # the empty slots of the last row carry no band: nothing is labelled that is not a frame
    for i in range(EXPECT_TILES, rows * cols):
        box = cs.tile_boxes(i + 1, W, H)[i]
        assert not _band_has_text(sheet, box), f"slot {i} is labelled but holds no frame"

    # the labels name the frames
    labels = [cs.label_for(t, res.fps) for t in res.tiles]
    assert labels[0].startswith("f000000") and labels[-1].startswith("f000080"), labels
    assert "2.67s" in labels[-1], labels[-1]


def test_every_nth_frame_from_folder(tmp_path: Path | None = None) -> None:
    """A renderer's frame folder (f000000.png ...) works the same way, and the frame number comes from the name."""
    tmp = Path(tmp_path) if tmp_path else Path(tempfile.mkdtemp(prefix="sheet_test_"))
    frames = tmp / "frames"
    frames.mkdir()
    for i in range(25):
        Image.new("RGB", (64, 48), (i * 10 % 256, 80, 200)).save(frames / f"f{i:06d}.png")
    res = cs.make(frames, every=10, out=tmp / "sheet")
    assert res.total_frames == 25
    assert [t.frame for t in res.tiles] == [0, 10, 20]
    assert len(res.sheets) == 1 and res.sheets[0].exists()
    sheet = Image.open(res.sheets[0]).convert("RGB")
    for i, box in enumerate(cs.tile_boxes(3, 64, 48)):
        assert _band_has_text(sheet, box), f"tile {i} has no label"


def test_cli_prints_the_count(tmp_path: Path | None = None) -> None:
    _need_ffmpeg()
    tmp = Path(tmp_path) if tmp_path else Path(tempfile.mkdtemp(prefix="sheet_test_"))
    clip = tmp / "clip.mp4"
    make_clip(clip)
    out = subprocess.run([sys.executable, str(HERE / "contact_sheet.py"), str(clip), "--out", str(tmp / "cli")],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().startswith("frames=90 every=10 tiles=9 sheet="), out.stdout
    assert (tmp / "cli" / "sheet.png").exists()


if __name__ == "__main__":
    for fn in (test_every_tenth_frame_from_mp4, test_every_nth_frame_from_folder, test_cli_prints_the_count):
        fn()
        print(f"ok  {fn.__name__}")
    print("ALL OK")
