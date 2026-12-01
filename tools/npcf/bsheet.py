"""contact sheet of NPCF B-look scenes: python -m tools.npcf.bsheet out.jpg idx[,idx] [n]"""
import sys, types, cairo
from PIL import Image
from data_learning import illustrated as I, subject_scenes as S
from tools.npcf import bscenes as B
INS = types.SimpleNamespace(items=[types.SimpleNamespace(label="kids", value=43)], title="NPCF", topic="childhood cancer", unit="")
DUR = [6.6, 7.4, 7.0, 4.2, 3.5, 9.6, 5.9, 9.2, 5.1, 5.6, 9.5]

def frame(si, t, dur, clock):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, I.W, I.H); cr = cairo.Context(surf)
    f = int(t * 30)
    def host(role, x, fy, h, beat=0, **kw):
        S.place_host(cr, role, S.act_phase(clock, (role, int(beat)), f), INS, x, fy, h, t, False, **kw)
    with I.text_layer(cr):
        B.SCENES[si](cr, t, min(1, t / dur), host)
        I.finish(cr, I.FINISH)
    S.caption_scrim(cr); surf.flush()
    return Image.frombuffer("RGBA", (I.W, I.H), bytes(surf.get_data()), "raw", "BGRA", 0, 1).convert("RGB")

if __name__ == "__main__":
    out = sys.argv[1]; idxs = [int(x) for x in sys.argv[2].split(",")]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    tiles = []
    for si in idxs:
        d = DUR[si]; clock = {}
        # walk the clock forward frame by frame so act_phase is right
        want = [d * (k + 0.5) / n for k in range(n)]
        for f in range(int(d * 30)):
            t = f / 30
            if any(abs(t - w) < 1 / 60 for w in want): tiles.append(frame(si, t, d, clock))
    tw, th = 360, 640; cols = n
    sheet = Image.new("RGB", (tw * cols, th * ((len(tiles) + cols - 1) // cols)))
    for i, im in enumerate(tiles): sheet.paste(im.resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
    sheet.save(out, quality=85)
