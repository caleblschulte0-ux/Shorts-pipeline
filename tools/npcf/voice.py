"""Voice the NPCF charity storybook: one Gemini voice (caaleb's pick, Charon), directed as a warm storyteller.
Per-line takes (two each) plus one whole take, so the best read can be chosen. Never blends voices."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from shared import gemini_voice as G

G.NOTE = """# AUDIO PROFILE: Sam
A warm, grounded man in his thirties. Low, gentle, sincere voice. A dad reading a true bedtime story that matters to him.

## THE SCENE
A quiet room. He is telling the story of a brave little girl to people he wants to care about her. He means every word.

### DIRECTOR'S NOTES
Speak slowly and softly, with real feeling. A small smile in the voice on the playful superhero parts, a catch of emotion
on the hard parts, quiet conviction on the facts, and hope at the end. Natural pauses. Not an announcer, not a trailer voice.
Read only the transcript below.

#### TRANSCRIPT
"""
cfg = json.load(open(Path(__file__).with_name("lines.json"))); out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
name = cfg["voice"]

def get(text, dst):
    for model in G.MODELS:
        for _ in range(3):
            pcm, err = G._post(model, text, name)
            if pcm: G._write(pcm, dst); print("ok", dst.name, model, flush=True); return True
            print("fail", dst.name, model, err and err[0], (err[1] if err else "")[:300], flush=True)
            if err and err[0] == 429 and not G._per_day(err[1]): time.sleep(min(70, G._retry_s(err[1]) or 30)); continue
            break
    return False

get(" ".join(cfg["lines"]), out / "full_a.wav")
for i, ln in enumerate(cfg["lines"], 1):
    for take in "ab":
        get(ln, out / f"line{i:02d}_{take}.wav")
