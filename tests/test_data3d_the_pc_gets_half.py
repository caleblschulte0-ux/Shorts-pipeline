"""caaleb, 2026-12-12: "This is getting half the PC, all right? 50% ... If it needs like some extra on the graphics
cards when it's rendering a final 3D thing, fine". Renders on his PC use half the cores at below-normal priority and
rest the card as long as each frame took; a final (final=1, 512 spp) does not rest the card."""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WF = (ROOT / ".github/workflows/data3d_ship.yml").read_text()


def test_the_pc_job_runs_at_half():
    job = WF[WF.index("frames_pc:"):WF.index("  assemble:")]
    assert "PC_SHARE: '0.5'" in job
    assert 'export PC_GPU_FULL=1' in job and '[ "$FIN" = 1 ]' in job
    assert "SPP=${SPP:-128}" in job


def test_the_card_rests_except_on_a_final(monkeypatch):
    sys.path.insert(0, str(ROOT / "tools/data3d/store"))
    import importlib
    try:
        style = importlib.import_module("style")
    except ImportError:          # style needs bpy's mathutils; the job above is still held
        import pytest; pytest.skip("no mathutils")
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setenv("PC_SHARE", "0.5"); monkeypatch.delenv("PC_GPU_FULL", raising=False)
    assert abs(style.share_rest(4.0) - 4.0) < 1e-9
    monkeypatch.setenv("PC_GPU_FULL", "1")
    assert style.share_rest(4.0) == 0.0
    monkeypatch.delenv("PC_SHARE")
    assert style.share_rest(4.0) == 0.0
