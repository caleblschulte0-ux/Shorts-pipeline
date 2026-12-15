"""Speechify, one line at a time, for any channel.

`try_once` is the single request, moved here verbatim from the explainer's
`studio_render` (which still calls it under its old name). `wav` is the
small caller a channel without the explainer's line cache uses: the asked
model, then the API's other models, False when none answers.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

MODELS = ("simba-3.2", "simba-english", "simba-multilingual", "simba-turbo")
_DEAD = False            # a 401/403/429 will not fix itself this run


def try_once(text: str, out_wav: Path, key: str, voice: str, model: str):
    """One request. Returns (True, None) on success or (False, err_detail)."""
    import base64
    import urllib.error
    import urllib.request
    body = json.dumps({"input": text, "voice_id": voice,
                       "audio_format": "wav", "model": model}).encode()
    req = urllib.request.Request(
        "https://api.speechify.ai/v1/audio/speech", data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        out_wav.write_bytes(base64.b64decode(data["audio_data"]))
        return (out_wav.exists() and out_wav.stat().st_size > 1000), None
    except urllib.error.HTTPError as he:
        detail = ""
        try:
            detail = he.read().decode()[:220]
        except Exception:  # noqa: BLE001
            pass
        return False, f"HTTP {he.code}: {detail}"
    except Exception as e:  # noqa: BLE001
        return False, str(e)[:180]


def wav(text: str, out_wav: Path, voice: str = "henry") -> bool:
    """One line in `voice` -> WAV. Never raises."""
    global _DEAD
    key = os.environ.get("SPEECHIFY_API_KEY", "").strip()
    if not key or _DEAD:
        return False
    order = []
    for m in (os.environ.get("SPEECHIFY_MODEL", "").strip(), *MODELS):
        if m and m not in order:
            order.append(m)
    last = None
    for model in order:
        ok, err = try_once(text, Path(out_wav), key, voice, model)
        if ok:
            return True
        last = err
        if err and any(c in err for c in ("HTTP 429", "HTTP 401", "HTTP 403")):
            _DEAD = True
            break
    print(f"[tts] speechify unavailable ({last})", file=sys.stderr)
    return False
