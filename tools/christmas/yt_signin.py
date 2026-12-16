"""One-time Google sign-in for the Christmas channel, run ON caaleb's PC by christmas_yt_signin.yml.

caaleb 2026-12-16: "How can I set you up to post them for me", then his tap on "Yes, set it up". The Shorts channels
post through one Google OAuth app and one refresh token per channel (shared/uploaders.py); this mints the token for one
more channel of his, OpenRangeAmbiance, and keeps it on the PC, where the 25-55 GB videos are. Nothing here uploads.

The client file comes from the repo secret in the environment and is written only under ~/.yt on the PC; the token
never leaves the PC. Nothing secret is printed: the log says what happened, never what a value is.
"""
import json
import os
import sys
import time
import webbrowser
from pathlib import Path

EXPECTED = os.environ.get("YT_EXPECTED_CHANNEL", "OpenRangeAmbiance").strip()
HOME = Path(os.path.expanduser("~")) / ".yt"
CLIENT = HOME / "client.json"
TOKEN = HOME / "token_christmas.json"
# Upload and thumbnails, plus read-only to check WHICH channel he picked. Not the full-management scope.
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
# The device flow (TV-type clients) is not allowed youtube.upload; `youtube` is the narrowest scope it may ask for.
DEVICE_SCOPES = ["https://www.googleapis.com/auth/youtube"]
WAIT_S = 480
MODE = os.environ.get("YT_SIGNIN_MODE", "browser").strip().lower() or "browser"


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    return o.strip().strip("<>").strip() if isinstance(o, str) else o


def place_client():
    raw = os.environ.get("YT_CLIENT_JSON", "")
    if not raw.strip():
        sys.exit("no client secret reached this job (YOUTUBE_CLIENT_SECRETS_JSON is empty here)")
    data = _clean(json.loads(raw))
    kind = next((k for k in ("installed", "web") if k in data), None)
    if not kind:
        sys.exit(f"client file has neither 'installed' nor 'web' (top-level keys: {sorted(data)})")
    HOME.mkdir(parents=True, exist_ok=True)
    CLIENT.write_text(json.dumps(data), encoding="utf-8")
    print(f"client file placed ({kind} client, redirect uris: {len(data[kind].get('redirect_uris', []))})")
    return data[kind]


def browser_flow():
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT), SCOPES)
    print("opening the Google sign-in page on the PC; waiting up to 8 minutes for Allow")
    return flow.run_local_server(port=0, open_browser=True, timeout_seconds=WAIT_S, access_type="offline",
                                 prompt="consent", authorization_prompt_message="",
                                 success_message="Done. You can close this tab.")


def probe(client):
    """Can this app sign in with a code typed on a phone? Ask Google for one and throw it away: nothing is shown,
    nothing is saved, and the code is never printed."""
    import requests
    r = requests.post("https://oauth2.googleapis.com/device/code",
                      data={"client_id": client["client_id"], "scope": " ".join(DEVICE_SCOPES)}, timeout=30)
    try:
        err = r.json().get("error", "")
    except Exception:
        err = "not json"
    print(f"PROBE device sign-in: {'available' if r.status_code == 200 else 'refused'} "
          f"(http {r.status_code}{', ' + str(err) if err else ''})")


def device_flow(client):
    import requests
    from google.oauth2.credentials import Credentials
    r = requests.post("https://oauth2.googleapis.com/device/code",
                      data={"client_id": client["client_id"], "scope": " ".join(DEVICE_SCOPES)}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"device flow refused ({r.status_code}: {r.json().get('error', '?')})")
    d = r.json()
    if MODE == "phone":
        # He is away from the PC: the code waits in ~/.yt for the session on the PC to hand to him, he types it at
        # google.com/device on his phone. Nothing opens on the PC and the code is never in this (public) log.
        (HOME / "phone_code.txt").write_text(f"{d['user_code']}\n{d['verification_url']}\n", encoding="utf-8")
        print("phone sign-in started: the code is in ~/.yt/phone_code.txt on the PC, not in this log")
        return _wait_for_device(requests, Credentials, client, d, HOME / "phone_code.txt")
    note = HOME / "Christmas sign-in code.txt"   # his Desktop is in OneDrive; ~/.yt is his alone
    try:
        note.write_text("Type this code on the Google page that just opened, then pick OpenRangeAmbiance and Allow:\n\n"
                        f"    {d['user_code']}\n", encoding="utf-8")
        os.startfile(str(note))  # noqa: the PC is Windows
    except Exception as e:
        print(f"could not show the code file ({type(e).__name__})")
    webbrowser.open(d["verification_url"])
    print("device sign-in started: the code is in a text file opened on his screen, not in this log")
    return _wait_for_device(requests, Credentials, client, d, note)


def _wait_for_device(requests, Credentials, client, d, note):
    # On the phone the code has to travel to him first: give it most of the code's own life.
    wait = 1500 if MODE == "phone" else WAIT_S
    end = time.time() + min(wait, int(d.get("expires_in", wait)))
    while time.time() < end:
        time.sleep(int(d.get("interval", 5)))
        t = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
            "client_id": client["client_id"], "client_secret": client["client_secret"],
            "device_code": d["device_code"], "grant_type": "urn:ietf:params:oauth:grant-type:device_code"}).json()
        if "access_token" in t:
            note.unlink(missing_ok=True)
            return Credentials(t["access_token"], refresh_token=t.get("refresh_token"),
                               token_uri="https://oauth2.googleapis.com/token", client_id=client["client_id"],
                               client_secret=client["client_secret"], scopes=DEVICE_SCOPES)
        if t.get("error") not in ("authorization_pending", "slow_down"):
            note.unlink(missing_ok=True)
            sys.exit(f"device sign-in ended: {t.get('error', '?')}")
    note.unlink(missing_ok=True)
    sys.exit("nobody finished the sign-in in time; nothing was saved")


def channel_of(creds):
    from googleapiclient.discovery import build
    items = build("youtube", "v3", credentials=creds, cache_discovery=False).channels().list(
        part="snippet", mine=True).execute().get("items", [])
    return (items[0]["snippet"]["title"].strip() if items else "")


def main():
    client = place_client()
    # One page, one way, per run. The browser page is the default; `mode=device` in the trigger file is the
    # code-on-screen sign-in, for when Google's page refuses this app's browser sign-in.
    if MODE == "probe":
        probe(client)
        CLIENT.unlink(missing_ok=True)   # a probe leaves nothing on the PC
        return
    if MODE in ("device", "phone"):
        creds = device_flow(client)
    else:
        try:
            creds = browser_flow()
        except SystemExit:
            raise
        except Exception as e:
            sys.exit(f"the browser sign-in did not finish ({type(e).__name__}); nothing was saved. If Google showed "
                     "an error page, run again with mode=device.")
    if not creds.refresh_token:
        sys.exit("Google returned no refresh token; nothing was saved")
    title = channel_of(creds)
    if title.lower() != EXPECTED.lower():
        sys.exit(f"the channel picked was '{title or 'none'}', not {EXPECTED}; nothing was saved. Run it again and "
                 f"pick {EXPECTED}.")
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    print(f"signed in to {title}; the token is saved on the PC (scopes: {len(creds.scopes or [])})")


if __name__ == "__main__":
    main()
