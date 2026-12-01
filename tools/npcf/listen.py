"""Transcribe every take with word timestamps (openai-whisper small.en) -> words.json"""
import json, sys, whisper
from pathlib import Path
m = whisper.load_model("small.en"); d = Path(sys.argv[1]); out = {}
for f in sorted(d.glob("*.wav")):
    g = m.transcribe(str(f), language="en", fp16=False, temperature=0.0, word_timestamps=True)
    out[f.name] = {"text": g["text"], "words": [(w["word"], round(w["start"], 3), round(w["end"], 3)) for s in g["segments"] for w in s.get("words", [])]}
    print(f.name, g["text"], flush=True)
Path(sys.argv[2]).write_text(json.dumps(out, indent=0))
