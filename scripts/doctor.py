#!/usr/bin/env python3
"""The DOCTOR — ChatGPT reads the repo; Claude decides; nothing is automatic.

Operator ruling, 2026-08-05: *"ChatGPT will read the main repo line by line,
and make a long-term plan, short-term plan, small fixes, bug fixes, whatever
it sees, and send that in a file somewhere in the repo that you'll go look at
and be like — we should do this, we are not gonna do this, this is still a
ways out, we're working on this."*

So the split is:

    ChatGPT   READS the code and the runtime evidence, and WRITES findings.
              It never edits code. It is the diagnostician.
    Claude    RULES on each finding, and builds the ones it accepts.
              A scheduled Claude session picks up the open work.
    Nothing   is ever applied automatically. There is no autonomous fix
              path here, by design — the first version of this had one and
              that was over-built past what was asked for.

THE ONE THING THAT MAKES THIS SURVIVE THREE MONTHS
--------------------------------------------------
A reviewer that re-reads the whole repo every day will re-suggest the thing
you already killed — and a file that repeats itself is a file you stop
opening. So verdicts are DURABLE and keyed to a STABLE SIGNATURE:

  * the signature keys on WHAT a finding touches (area + files + kind), not
    on how it was worded, so a thesaurus cannot smuggle a settled item back;
  * `doctor/verdicts.json` is the standing record of every ruling;
  * ChatGPT must read the verdicts BEFORE it writes, and this script REFUSES
    a report that re-files something settled unless it carries
    `new_evidence_since` naming what actually changed.

The vocabulary is the operator's own, verbatim:

    doing        "we should do this"          -> queued for a Claude session
    not_doing    "we are not gonna do this"   -> settled; needs new evidence
    later        "this is still a ways out"   -> parked with a revisit date
    in_progress  "we're working on this"      -> a session has it
    done         shipped                       -> closed, records the commit

    python scripts/doctor.py evidence            # write the pack for ChatGPT
    python scripts/doctor.py validate <report>   # schema + anti-repetition
    python scripts/doctor.py ingest <report>     # accept into the backlog
    python scripts/doctor.py backlog             # what is open, ranked
    python scripts/doctor.py next                # what a session should pick
    python scripts/doctor.py rule <sig> doing --because "..."
    python scripts/doctor.py show <sig>

Exit 0 unless a command genuinely failed; `validate` exits 1 on a bad report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DOCTOR_DIR = ROOT / "doctor"
REPORTS_DIR = DOCTOR_DIR / "reports"
VERDICTS = DOCTOR_DIR / "verdicts.json"
BACKLOG = DOCTOR_DIR / "backlog.json"
EVIDENCE = DOCTOR_DIR / "evidence.json"

SCHEMA = "shorts-doctor-report/v1"
BACKLOG_SCHEMA = "shorts-doctor-backlog/v1"

#: The operator's own words, in the order a finding travels.
VERDICTS_ALLOWED = ("doing", "not_doing", "later", "in_progress", "done")
#: A finding with no ruling yet.
UNRULED = "new"

#: What ChatGPT is asked to produce. `horizon` is the plan bucket.
#: `strategy` (added 2026-08-16, operator ruling: the doctor is the
#: MANAGING EDITOR, not only a code reader) is a channel-level direction
#: call argued from the PERFORMANCE evidence — format mix, cadence, topic
#: direction, kill/scale decisions — that the triage builds as registry or
#: doctrine changes through the normal PR path. The refusal list applies to
#: strategy findings exactly as to code ones: "post more by weakening a
#: gate" is refused no matter which bucket it arrives in.
HORIZONS = ("bug", "small_fix", "short_term", "long_term", "strategy")
SEVERITIES = ("critical", "high", "medium", "low")

REQUIRED_FIELDS = ("title", "horizon", "severity", "area", "observation",
                   "proposal", "evidence")

#: How long a `later` ruling parks something before it may resurface.
LATER_COOLDOWN_DAYS = 30
#: A `not_doing` is settled indefinitely — only `new_evidence_since` reopens it.


# ---------------------------------------------------------------------------
# Identity. The whole anti-repetition scheme rests on this being stable.
# ---------------------------------------------------------------------------
def signature(item: dict) -> str:
    """Stable identity for "the same finding again".

    Keyed on WHAT IT TOUCHES — the area, the files, the kind of change — and
    deliberately NOT on wording. "the reddit renderer drops shot images" and
    "shot illustrations are ignored by make_reddit_story" are the same
    finding; a dedupe keyed on title words loses to a thesaurus, which is
    exactly how a killed idea comes back wearing a hat.

    Files are the strongest signal, so when they are named they decide the
    identity. Title words are the fallback for a finding with no file yet
    (an architectural or planning item).
    """
    files = sorted({str(f).strip() for f in (item.get("files") or []) if f})
    parts = [str(item.get("area") or "").strip().lower(),
             str(item.get("horizon") or "").strip().lower()]
    if files:
        parts.append(",".join(files))
    else:
        words = sorted(set(re.findall(
            r"[a-z]{4,}", str(item.get("title") or "").lower())))
        parts.append(",".join(words[:8]))
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d")


def _load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:                                    # noqa: BLE001
        return default


def _save(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    from shared.fsutil import write_json_if_changed
    write_json_if_changed(path, obj)


# ---------------------------------------------------------------------------
# The standing record.
# ---------------------------------------------------------------------------
def load_verdicts() -> dict:
    """signature -> the current ruling, with its history."""
    return _load(VERDICTS, {}).get("verdicts", {}) if VERDICTS.exists() else {}


def save_verdicts(v: dict) -> None:
    _save(VERDICTS, {"schema": "shorts-doctor-verdicts/v1",
                     "updated": _today(), "verdicts": v})


def load_backlog() -> dict:
    """signature -> the finding itself (the latest text ChatGPT filed)."""
    return _load(BACKLOG, {}).get("items", {}) if BACKLOG.exists() else {}


def save_backlog(items: dict) -> None:
    _save(BACKLOG, {"schema": BACKLOG_SCHEMA, "updated": _today(),
                    "items": items})


def ruling_of(sig: str, verdicts: dict | None = None) -> str:
    v = (verdicts if verdicts is not None else load_verdicts()).get(sig)
    return (v or {}).get("verdict") or UNRULED


def revisit_due(entry: dict | None, today: str | None = None) -> bool:
    """A `later` ruling whose revisit date has passed.

    A park is a promise to look again, and until 2026-12-12 the only thing
    that could keep it was the REVIEWER re-filing the finding once the
    window closed. The reviewer went silent on 2026-09-08; three parks from
    08-23 and 09-18 — each ruled "revisit within 30 days" — then sat
    invisible to twelve triages in a row, because `backlog --state new`
    showed nothing and `next` had nothing. The triage reads its own ledger
    now: an expired park is listed with the unruled and needs a decision
    again. Nothing is applied; it only becomes visible."""
    if not entry or entry.get("verdict") != "later":
        return False
    until = str(entry.get("revisit_after") or "")
    return bool(until) and (today or _today()) >= until


# ---------------------------------------------------------------------------
# The refusal list. Inherited, not re-written — one list for every agent that
# suggests anything to this repo.
# ---------------------------------------------------------------------------
def _rp_reasons(item: dict) -> list[str]:
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import review_proposals as rp
        probe = {"title": item.get("title", ""),
                 "observation": item.get("observation", ""),
                 "proposal": item.get("proposal", ""),
                 "files": item.get("files") or []}
        return rp.check_forbidden(probe)
    except Exception:                                    # noqa: BLE001
        return []


def forbidden(item: dict) -> list[str]:
    """The "make the numbers go up by lowering the bar" class, refused.

    Reuses `review_proposals.check_forbidden` for the INTENT rules so the
    doctor and the retro reviewer cannot drift on what is unacceptable to
    ASK FOR. But the retro's file-touch refusals ("touches <protected>")
    are deliberately NOT applied here, because the two queues differ in
    what a submission IS: a retro proposal gets implemented by
    retro_decide, so touching a protected file is itself the danger; a
    doctor finding is a DIAGNOSIS that a Claude session rules on, and
    nothing is applied automatically.

    Day one proved why this matters: the doctor's first report contained a
    verified HIGH bug in the publish gate — malformed verdicts shipping —
    proposing to make the gate STRICTER, and the file-touch rule silently
    binned it along with two more showrunner findings. The area a finding
    points at is not a crime; what it asks for can be. Protected-area
    context is preserved as `protected_notes()` and stored on the backlog
    item, so the session ruling on it sees the constraint (fixes may only
    ever ADD blocks) instead of never seeing the finding at all.
    """
    return [r for r in _rp_reasons(item) if not r.startswith("touches ")]


def protected_notes(item: dict) -> list[str]:
    """The protected-area warnings for a finding — context for the ruling,
    not grounds for refusal. See `forbidden` for why these are split."""
    return [r for r in _rp_reasons(item) if r.startswith("touches ")]


# ---------------------------------------------------------------------------
# Validation. This is the gate on ChatGPT's report.
# ---------------------------------------------------------------------------
def validate_item(item: dict, verdicts: dict) -> list[str]:
    problems: list[str] = []
    if not isinstance(item, dict):
        return ["not an object"]

    for f in REQUIRED_FIELDS:
        if not str(item.get(f) or "").strip():
            problems.append(f"missing `{f}`")
    if item.get("horizon") not in HORIZONS:
        problems.append(f"horizon must be one of {list(HORIZONS)}")
    if item.get("severity") not in SEVERITIES:
        problems.append(f"severity must be one of {list(SEVERITIES)}")

    files = item.get("files") or []
    if not isinstance(files, list):
        problems.append("`files` must be a list")
    else:
        for f in files:
            if not (ROOT / str(f)).exists():
                problems.append(f"names a file that does not exist: {f}")

    # A finding must be anchored in something a reader can check.
    ev = str(item.get("evidence") or "")
    if len(ev) < 20:
        problems.append("`evidence` is too thin to check — cite the file, "
                        "the line, the log, or the run")

    problems.extend(forbidden(item))

    # THE ANTI-REPETITION RULE.
    sig = item.get("signature") or signature(item)
    prior = verdicts.get(sig)
    if prior:
        verdict = prior.get("verdict")
        fresh = str(item.get("new_evidence_since") or "").strip()
        if verdict == "not_doing" and not fresh:
            problems.append(
                f"already ruled `not_doing` on {prior.get('date')} "
                f"({str(prior.get('because') or '')[:80]}) — re-file only "
                f"with `new_evidence_since` naming what actually changed")
        elif verdict == "later" and not fresh:
            until = prior.get("revisit_after") or ""
            if until and _today() < str(until):
                problems.append(
                    f"parked as `later` until {until} — do not re-file "
                    f"before then without `new_evidence_since`")
        elif verdict == "done" and not fresh:
            problems.append(
                f"already shipped on {prior.get('date')} — if it did not "
                f"work, file that as a NEW finding with the evidence, not "
                f"as a repeat of the old one")
    return problems


def validate_report(report: dict) -> dict:
    """Returns {ok, accepted[], rejected[], counts}. Pure — no writes."""
    out = {"ok": False, "accepted": [], "rejected": [], "counts": {}}
    if not isinstance(report, dict):
        out["rejected"].append({"problems": ["report is not an object"]})
        return out
    if report.get("schema") != SCHEMA:
        out["rejected"].append(
            {"problems": [f"schema must be {SCHEMA!r}, got "
                          f"{report.get('schema')!r}"]})
        return out

    verdicts = load_verdicts()
    seen: set[str] = set()
    for item in report.get("findings") or []:
        sig = (item.get("signature") if isinstance(item, dict) else None) \
            or (signature(item) if isinstance(item, dict) else "?")
        problems = validate_item(item, verdicts)
        if sig in seen:
            problems.append("duplicate of another finding in this same "
                            "report")
        seen.add(sig)
        entry = {"signature": sig,
                 "title": (item or {}).get("title") if isinstance(item, dict)
                 else None}
        if problems:
            out["rejected"].append({**entry, "problems": problems})
        else:
            out["accepted"].append({**entry, "item": {**item,
                                                      "signature": sig}})
    # CRITICALS FIRST — enforced, not advised. From 08-15 to 08-18 the
    # evidence pack said `no_posts_explainer: critical` every single morning,
    # the cadence table showed the channel dead since 08-14, and the reviewer
    # filed its weekday reading rota instead: a Monday essay on the trending
    # media boundary, a Tuesday essay on the exchange protocol. The contract
    # SAID "a real failure beats a scheduled reading order" — but that was an
    # advisory sentence, and an advisory sentence loses to a routine every
    # time. The operator's question that produced this rule, verbatim: "why
    # did the doctor not flag that the explainer channel wasn't posting?"
    #
    # So a report is now REFUSED unless every critical alarm in the evidence
    # pack it was written against is either (a) addressed by a finding that
    # names the alarm code, or (b) explicitly acknowledged in a top-level
    # `alarm_ack` map — {code: why no new finding is needed}, e.g. "already
    # filed as 3f2a…, ruled in_progress". Acknowledging is always available,
    # so this never forces a duplicate re-file past the dedupe; what it
    # forbids is SILENCE about a channel that is down. The rejection message
    # doctor.yml comments back teaches the reviewer exactly what did not fly.
    out["unaddressed_criticals"] = []
    crits = [str(a.get("code") or "") for a in
             ((_load(EVIDENCE, {}) or {}).get("alarm") or {}).get("alarms", [])
             if isinstance(a, dict) and a.get("severity") == "critical"]
    if crits:
        blob = json.dumps(report.get("findings") or []).lower()
        acks = {}
        if isinstance(report.get("alarm_ack"), dict):
            acks = {str(k).lower(): str(v)
                    for k, v in report["alarm_ack"].items()}
        for code in crits:
            if code and code.lower() not in blob \
                    and code.lower() not in acks:
                out["unaddressed_criticals"].append(code)
        for code in out["unaddressed_criticals"]:
            out["rejected"].append({
                "signature": f"critical:{code}",
                "title": f"(unaddressed critical alarm: {code})",
                "problems": [
                    f"the evidence pack carries CRITICAL alarm `{code}` and "
                    f"this report neither contains a finding naming it nor "
                    f"acknowledges it in `alarm_ack`. A channel that is down "
                    f"outranks the weekday reading order — file the finding, "
                    f"or add alarm_ack: {{\"{code}\": \"<why it is already "
                    f"covered, naming the backlog signature>\"}}"]})
    out["counts"] = {"accepted": len(out["accepted"]),
                     "rejected": len(out["rejected"])}
    out["ok"] = bool(out["accepted"]) and not out["rejected"]
    return out


def ingest(report: dict, *, date: str | None = None) -> dict:
    """Fold a validated report into the standing backlog.

    Accepted findings land as `new` (awaiting a ruling). A finding that is
    already in the backlog has its TEXT refreshed but keeps its ruling —
    ChatGPT may sharpen the description of something Claude already decided;
    it may not launder a new decision through a rewrite.
    """
    date = date or _today()
    res = validate_report(report)
    items = load_backlog()
    verdicts = load_verdicts()
    added, refreshed = [], []
    for acc in res["accepted"]:
        sig, item = acc["signature"], acc["item"]
        notes = protected_notes(item)
        if notes:
            # Context the ruling session must see: this finding points at a
            # protected area, so whatever gets built may only ever ADD
            # blocks / strengthen the gate — never the reverse.
            item["protected"] = notes
        item["last_seen"] = date
        if sig in items:
            item["first_seen"] = items[sig].get("first_seen", date)
            items[sig] = item
            refreshed.append(sig)
        else:
            item["first_seen"] = date
            items[sig] = item
            added.append(sig)
    save_backlog(items)
    res["added"], res["refreshed"] = added, refreshed
    res["awaiting_ruling"] = [s for s in items
                              if ruling_of(s, verdicts) == UNRULED]
    return res


def report_level(res: dict) -> dict:
    """REPORT-level verdict over a validate/ingest result, for the intake
    plumbing (doctor.yml). Pure — no reads, no writes.

    The distinction it draws, which the workflow used to blur into one
    always-green outcome:

      * per-finding rejection alongside acceptances is the GATE WORKING
        (a re-file of something settled, a bar-lowering proposal, an
        imaginary file) — ``ok``, the day stays green;
      * the mandated empty report ("nothing new today") is ``ok`` too — a
        missing report is ambiguous, so filing one must never be punished;
      * findings were present and NONE survived (which also covers a wrong
        top-level schema and junk input) — ``failed``: the report as a
        whole produced nothing, and a green day here is how an unusable
        report sits committed on main contributing nothing, forever;
      * an unaddressed CRITICAL alarm — ``failed``, deliberately. This is
        the enforced editorial refusal (see validate_report): the reviewer
        walked past a channel that is down. It is a *refusal*, not an
        infra error, but the operator has to SEE it the same day, so it
        turns the run red — doctor.yml fails on it only AFTER the evidence
        pack and the teaching comment have gone out, so the loop keeps
        running while the day shows red.
    """
    why: list[str] = []
    if res.get("unaddressed_criticals"):
        why.append("unaddressed critical alarm(s): "
                   + ", ".join(res["unaddressed_criticals"]))
    counts = res.get("counts") or {}
    if not counts.get("accepted") and res.get("rejected"):
        why.append("findings were present but none were ingestible")
    return {"status": "failed" if why else "ok", "why": why}


# ---------------------------------------------------------------------------
# Ruling — Claude's half.
# ---------------------------------------------------------------------------
def rule(sig: str, verdict: str, *, because: str = "",
         revisit_after: str | None = None, commit: str = "") -> dict:
    if verdict not in VERDICTS_ALLOWED:
        raise ValueError(f"verdict must be one of {list(VERDICTS_ALLOWED)}")
    verdicts = load_verdicts()
    prior = verdicts.get(sig) or {}
    if verdict == "later" and not revisit_after:
        revisit_after = (datetime.now(timezone.utc)
                         + timedelta(days=LATER_COOLDOWN_DAYS)).strftime(
                             "%Y%m%d")
    entry = {"verdict": verdict, "date": _today(), "because": because,
             "history": (prior.get("history") or [])
             + ([{"verdict": prior["verdict"], "date": prior.get("date"),
                  "because": prior.get("because")}] if prior.get("verdict")
                else [])}
    if revisit_after:
        entry["revisit_after"] = revisit_after
    if commit:
        entry["commit"] = commit
    verdicts[sig] = entry
    save_verdicts(verdicts)
    return entry


# ---------------------------------------------------------------------------
# Reconcile — the ruling nobody is left to make.
# ---------------------------------------------------------------------------
# A build session rules a finding `in_progress`, opens its PR and ends. The
# PR auto-merges AFTER that session is gone, so the contract's last line —
# "once it is merged: rule <sig> done --commit <sha>" — had no one to run
# it. Triage 2026-12-05 found twelve of twelve pickups since 09-30 still
# `in_progress`, every one of them merged on main within a day of pickup
# (#492 #498 #501 #508 #511 #513 #523 #531 #547 #568 #589 #598): a ledger
# that said "working on it" for two months about finished work, and a
# `settled` list the reviewer reads that did not know they were settled.
#
# The merged commit names the signature — that IS the session's statement
# that the work landed — so the plumbing records it. This is bookkeeping
# on a ruling Claude already made, not an apply path: nothing here reads a
# finding or touches code, and a finding never ruled `in_progress` is never
# touched.

def _git_log_naming(sig: str, since: str) -> list[dict]:
    """Commits on the current branch whose message names `sig`, no older
    than `since` (YYYYMMDD, minus a day for timezone slack). Oldest first."""
    try:
        d = datetime.strptime(since, "%Y%m%d") - timedelta(days=1)
        out = subprocess.run(
            ["git", "log", "--reverse", "--format=%h%x09%ad%x09%s",
             "--date=short", f"--since={d:%Y-%m-%d}", f"--grep={sig}",
             "HEAD"],
            cwd=ROOT, capture_output=True, text=True, timeout=60)
    except Exception:                                    # noqa: BLE001
        return []
    rows = []
    for line in (out.stdout or "").splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3:
            rows.append({"commit": parts[0], "date": parts[1],
                         "subject": parts[2]})
    return rows


def oldest_pickup(verdicts: dict | None = None) -> str:
    """The earliest `in_progress` pickup date (YYYYMMDD), or '' when
    nothing is in progress — how far back the caller needs history."""
    v = verdicts if verdicts is not None else load_verdicts()
    dates = [str((e or {}).get("date") or "") for e in v.values()
             if (e or {}).get("verdict") == "in_progress"]
    dates = [d for d in dates if re.fullmatch(r"\d{8}", d)]
    return min(dates) if dates else ""


def reconcile(*, log=None, dry_run: bool = False) -> list[dict]:
    """Close every `in_progress` finding whose fix has landed.

    `log(sig, since) -> [{commit, date, subject}]` is injectable for tests;
    the default reads git. Returns what was (or would be) closed."""
    log = log or _git_log_naming
    verdicts = load_verdicts()
    closed = []
    for sig, entry in sorted(verdicts.items()):
        if (entry or {}).get("verdict") != "in_progress":
            continue
        since = str(entry.get("date") or "") or "19700101"
        landed = log(sig, since)
        if not landed:
            continue
        last = landed[-1]
        because = (f"Landed on main: {last['commit']} ({last['date']}) "
                   f"{last['subject']} — the merged commit names this "
                   f"finding. Picked up {since}; closed by "
                   f"`doctor.py reconcile`, because the session that opened "
                   f"the PR is gone by the time it merges.")
        closed.append({"signature": sig, "commit": last["commit"],
                       "date": last["date"], "subject": last["subject"],
                       "picked_up": since})
        if not dry_run:
            rule(sig, "done", because=because, commit=last["commit"])
    return closed


#: Ranking for what a session should pick up first.
_SEV_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
# Strategy sits between the quick wins and the long-term plan: a direction
# call backed by performance data usually beats speculative long_term work,
# and never beats a live bug.
_HOR_RANK = {"bug": 0, "small_fix": 1, "strategy": 2, "short_term": 3,
             "long_term": 4}


def backlog_view(state: str | None = None) -> list[dict]:
    items, verdicts = load_backlog(), load_verdicts()
    out = []
    for sig, item in items.items():
        v = verdicts.get(sig) or {}
        r = ruling_of(sig, verdicts)
        due = revisit_due(v)
        # An expired park needs a decision again, so it answers to `new`
        # as well as to `later`. Its ruling stays the truth: `later`.
        if state and r != state and not (state == UNRULED and due):
            continue
        row = {**item, "signature": sig, "ruling": r, "ruling_detail": v}
        if due:
            row["revisit_due"] = v.get("revisit_after")
        out.append(row)
    out.sort(key=lambda i: (_SEV_RANK.get(i.get("severity"), 9),
                            _HOR_RANK.get(i.get("horizon"), 9),
                            i.get("first_seen") or ""))
    return out


def next_up(limit: int = 5) -> list[dict]:
    """What a scheduled Claude session should work on: things ruled `doing`,
    then anything still unruled (which needs a decision before it needs
    code)."""
    return (backlog_view("doing") + backlog_view(UNRULED))[:limit]


# ---------------------------------------------------------------------------
# The evidence pack ChatGPT reads alongside the code.
# ---------------------------------------------------------------------------
def evidence_pack() -> dict:
    """Runtime truth, so the doctor reads the code AND what it actually did.

    Reading source alone produces plausible findings; reading source plus
    what broke produces checkable ones."""
    pack: dict = {"schema": "shorts-doctor-evidence/v1", "date": _today()}

    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime(
        "%Y%m%d")
    pack["judged_date"] = yesterday
    sys.path.insert(0, str(ROOT / "scripts"))
    daily_alarm = None
    try:
        import daily_alarm as _daily_alarm
        daily_alarm = _daily_alarm
        pack["alarm"] = daily_alarm.check(yesterday)
    except Exception as exc:                             # noqa: BLE001
        pack["alarm"] = {"error": f"{type(exc).__name__}: {exc}"}

    # Recent production outcomes — ChatGPT's own "DONE is not production
    # completion" contract, which is the strongest signal of a bad day.
    runs = []
    root = ROOT / "state" / "production_runs"
    if root.is_dir():
        for d in sorted(root.iterdir(), reverse=True)[:7]:
            for f in sorted(d.glob("*.json")):
                oc = _load(f, None)
                if isinstance(oc, dict):
                    runs.append(oc)
    pack["production_runs"] = runs[:20]

    # The taste gate's recent memory.
    ledger = ROOT / "state" / "showrunner_verdicts.jsonl"
    recent = []
    try:
        for line in ledger.read_text().splitlines()[-60:]:
            try:
                recent.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    except OSError:
        pass
    pack["showrunner_recent"] = recent
    # Recurrence census by failure fingerprint (ledger schema 2).
    census: dict = {}
    for r in recent:
        fp = r.get("fingerprint")
        if fp:
            c = census.setdefault(fp, {"count": 0, "days": set()})
            c["count"] += 1
            c["days"].add(str(r.get("ts", ""))[:10])
    pack["showrunner_recurrence"] = {
        fp: {"count": c["count"], "days": sorted(c["days"])}
        for fp, c in sorted(census.items(), key=lambda kv: -kv[1]["count"])}

    try:
        out = subprocess.run(
            ["git", "log", "--format=%h %ad %s", "--date=short", "-40"],
            cwd=ROOT, capture_output=True, text=True, timeout=30)
        pack["recent_commits"] = (out.stdout or "").strip().splitlines()
    except Exception:                                    # noqa: BLE001
        pack["recent_commits"] = []

    # ---- THE MANAGING EDITOR'S DESK (operator ruling 2026-08-16) --------
    # The doctor is not only a code reader: it is the channel's standing
    # manager/editor, expected to argue direction from PERFORMANCE — and it
    # cannot manage what it cannot see. Compact aggregates here; the full
    # per-video analytics and retro briefs live at the listed paths, and the
    # doctor reads the repo, so pointers are enough.
    perf: dict = {}
    cutoff = (datetime.now(timezone.utc) - timedelta(days=14)).strftime(
        "%Y-%m-%d")
    for cid, logname in (("trending", "posted_log.json"),
                         ("explainer", "explainer_posted_log.json"),
                         ("third", "third_posted_log.json")):
        log_path = ROOT / "state" / logname
        if daily_alarm is not None:
            # A POST IS A REAL UPLOAD, NOT A LOGGED ROW. third's log also
            # records the clips it REFUSED (`qa_rejected`, `rejected-*`
            # keys) and slot claims made before an upload finished — on
            # 2026-08-15 that was 6 refusals against 2 real uploads, and a
            # raw row count reported the desk a fabricated 8-post day while
            # the alarm already knew it was 2/6. Reuse the alarm's own
            # exclusion rules rather than a second copy that can drift.
            attempted, days = 0, {}
            for stamp, _e in daily_alarm.real_uploads(log_path):
                attempted += 1
                if stamp and stamp >= cutoff:
                    days[stamp] = days.get(stamp, 0) + 1
            items, _keyed = daily_alarm._posted_items(log_path)
            perf[cid] = {"posted_by_day_14d": dict(sorted(days.items())),
                         "total_posted": attempted,
                         "attempted": len(items),
                         "rejected_or_pending": len(items) - attempted}
        else:
            # daily_alarm unavailable — degrade to the raw row count rather
            # than lose the desk entirely, same as before this fix.
            posted = (_load(log_path, {}) or {}).get("posted")
            rows = (list(posted.values()) if isinstance(posted, dict)
                    else posted or [])
            days = {}
            for r in rows:
                if not isinstance(r, dict):
                    continue
                ts = str(r.get("at") or r.get("ts") or r.get("posted_at")
                        or "")
                if ts[:10] >= cutoff:
                    days[ts[:10]] = days.get(ts[:10], 0) + 1
            perf[cid] = {"posted_by_day_14d": dict(sorted(days.items())),
                         "total_posted": len(rows)}
    # EVERY channel's snapshot, trending's included. `state/analytics_*`
    # matches analytics_explainer and analytics_third and NOT the trending
    # channel's own unsuffixed `state/analytics`, so for four months the
    # desk ranked two channels and the managing editor argued trending's
    # direction with no trending numbers (doctor 2b0e2fafca9b — filed as
    # "the snapshot is frozen"; it was fresh every day and never read).
    adirs = {d for d in ROOT.glob("state/analytics_*") if d.is_dir()}
    adirs.add(ROOT / "state" / "analytics")
    for adir in sorted(adirs):
        latest = _load(adir / "latest.json", None)
        vids = (latest or {}).get("videos") or []
        if not vids:
            continue
        key = "analytics_trending" if adir.name == "analytics" else adir.name
        def _vph(v):
            # The producer (scripts/fetch_analytics.py) writes the
            # normalized metric as `views_per_hour`; `vph` was never its
            # field name, so reading it left every leaderboard 0.0 and
            # ranked in source order. Accept the legacy alias too, in case
            # an older snapshot on disk still uses it.
            try:
                return float(v.get("views_per_hour")
                            if v.get("views_per_hour") is not None
                            else (v.get("vph") or 0))
            except (TypeError, ValueError):
                return 0.0
        ranked = sorted((v for v in vids if isinstance(v, dict)),
                        key=_vph, reverse=True)
        perf[key] = {
            "videos": len(vids),
            "fetched_at": latest.get("fetched_at"),
            "top_by_vph": [{"title": str(v.get("title", ""))[:70],
                            "vph": _vph(v), "views": v.get("views")}
                           for v in ranked[:5]],
            "full_data": f"state/{adir.name}/latest.json"}
    # HOW OLD the numbers are, per enabled channel — the service level is
    # the alarm's (`daily_alarm.ANALYTICS_STALE_DAYS`), so the desk and the
    # alarm can never disagree on what "stale" means. A manager reading a
    # ten-day-old leaderboard as today's is worse off than one with none.
    if daily_alarm is not None:
        try:
            from shared import channel_registry as _reg
            perf["analytics_freshness"] = {
                cid: daily_alarm.analytics_age(cid, root=ROOT)
                for cid in _reg.channel_ids()}
        except Exception as exc:                         # noqa: BLE001
            perf["analytics_freshness"] = {
                "error": f"{type(exc).__name__}: {exc}"}
    retro_dirs = sorted(d.name for d in (ROOT / "retro").iterdir()
                        if d.is_dir() and d.name.isdigit()) \
        if (ROOT / "retro").is_dir() else []
    perf["retro_briefs"] = [f"retro/{d}/brief.json" for d in retro_dirs[-3:]]
    perf["format_scoreboard"] = "python scripts/format_scoreboard.py"

    # ---- LONG-FORM (operator ruling 2026-08-25) ------------------------
    # "I want long form videos to start posting." The doctor is the standing
    # managing editor, and long-form is now a publishing format — but it was
    # invisible in this pack, so the reviewer had no way to argue about it.
    # It is deliberately NOT folded into `channel_performance` above: those
    # entries are per-DAY shorts cadence, and long-form is weekly and long,
    # so averaging it into a daily table would misreport both.
    try:
        lf = _load(ROOT / "state" / "longform_log.json", {}) or {}
        posted = [e for e in (lf.get("posted") or []) if isinstance(e, dict)]
        perf["longform"] = {
            "total_posted": len(posted),
            "recent": [{"at": str(e.get("at", ""))[:10],
                        "title": str(e.get("title", ""))[:70],
                        "format": e.get("format", "legacy_vertical_concat"),
                        "duration_s": e.get("duration_s"),
                        "showrunner_score": e.get("showrunner_score"),
                        "url": e.get("url")}
                       for e in posted[-6:]],
            "renderer": "data_learning/longform_render.py (1920x1080 "
                        "watch-page, chapters + custom thumbnail)",
            "builder": "scripts/build_longform.py",
            "workflow": ".github/workflows/longform.yml (Sun 17:00 UTC)",
            "gate": "shared/showrunner_gate.run(), fail-closed before upload",
            "verdicts": "state/showrunner_verdicts.jsonl, slug 'longform:<slug>'",
            "note": "Publishing was re-enabled 2026-08-25 (16:9 watch-page + "
                    "fail-closed gate), reversing the 2026-08-05 hold. Every "
                    "entry before that date was the retired vertical "
                    "concatenation of six Shorts and is NOT comparable.",
        }
    except Exception as exc:                             # noqa: BLE001
        perf["longform"] = {"error": f"{type(exc).__name__}: {exc}"}

    pack["channel_performance"] = perf

    # What is already decided — so the doctor does not re-file it.
    pack["open_backlog"], pack["settled"] = open_and_settled()
    return pack


def open_and_settled() -> tuple[list[dict], list[dict]]:
    """The two lists the reviewer reads before filing anything. An expired
    park is OPEN again (the validator would accept its re-file), so it is
    listed there with its revisit date and not among the settled."""
    open_backlog = [
        {k: i.get(k) for k in ("signature", "title", "horizon", "severity",
                               "ruling", "revisit_due") if k in i}
        for i in backlog_view()
        if i["ruling"] in (UNRULED, "doing", "in_progress")
        or i.get("revisit_due")]
    settled = [
        {"signature": s, "verdict": v.get("verdict"), "date": v.get("date"),
         "because": v.get("because"), "revisit_after": v.get("revisit_after")}
        for s, v in load_verdicts().items()
        if v.get("verdict") in ("not_doing", "later", "done")
        and not revisit_due(v)]
    return open_backlog, settled


# ---------------------------------------------------------------------------
# Rendering.
# ---------------------------------------------------------------------------
_MARK = {"new": "🆕", "doing": "🔨", "in_progress": "⚙️", "later": "🅿️",
         "not_doing": "🚫", "done": "✅"}


def render_backlog(rows: list[dict]) -> str:
    if not rows:
        return "backlog is empty."
    lines = []
    for i in rows:
        mark = "⏰" if i.get("revisit_due") else _MARK.get(i["ruling"], "?")
        lines.append(
            f"{mark} [{i['signature']}] "
            f"{i.get('severity')}/{i.get('horizon')} — {i.get('title')}")
        if i.get("revisit_due"):
            lines.append(f"      ⏰ parked as `later` until {i['revisit_due']}"
                         f" — the park has expired; rule it again")
        if i["ruling_detail"].get("because"):
            lines.append(f"      ↳ {i['ruling_detail']['because'][:100]}")
    return "\n".join(lines)


def main() -> int:                                       # noqa: C901
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser("evidence", help="write doctor/evidence.json for ChatGPT")

    for name, helptext in (("validate", "check a report, write nothing"),
                           ("ingest", "validate then fold into the backlog")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("report", help="path to the report JSON, or - for stdin")
        p.add_argument("--json", action="store_true")

    b = sub.add_parser("backlog", help="everything, ranked")
    b.add_argument("--state", choices=(UNRULED,) + VERDICTS_ALLOWED)
    b.add_argument("--json", action="store_true")

    n = sub.add_parser("next", help="what a session should pick up")
    n.add_argument("--limit", type=int, default=5)
    n.add_argument("--json", action="store_true")

    r = sub.add_parser("rule", help="record a decision")
    r.add_argument("signature")
    r.add_argument("verdict", choices=VERDICTS_ALLOWED)
    r.add_argument("--because", default="")
    r.add_argument("--revisit-after", default=None)
    r.add_argument("--commit", default="")

    s = sub.add_parser("show", help="one finding in full")
    s.add_argument("signature")

    rc = sub.add_parser("reconcile", help="close in_progress findings whose "
                        "commit has landed on main (doctor.yml runs this)")
    rc.add_argument("--dry-run", action="store_true")
    rc.add_argument("--oldest-pickup", action="store_true",
                    help="print the earliest in_progress date as YYYY-MM-DD "
                         "(for `git fetch --shallow-since`) and exit")

    args = ap.parse_args()

    if args.cmd == "evidence":
        pack = evidence_pack()
        _save(EVIDENCE, pack)
        print(f"wrote {EVIDENCE.relative_to(ROOT)} "
              f"({len(pack.get('open_backlog') or [])} open, "
              f"{len(pack.get('settled') or [])} settled)")
        return 0

    if args.cmd in ("validate", "ingest"):
        text = sys.stdin.read() if args.report == "-" else \
            Path(args.report).read_text()
        try:
            report = json.loads(text)
        except ValueError as exc:
            # Unreadable JSON is the purest report-level failure there is —
            # it used to escape as a traceback, which doctor.yml's `set +e`
            # then reduced to an unread status output. Say it in the same
            # vocabulary the workflow now consumes.
            print(f"report-level: FAILED — unreadable JSON: {exc}")
            return 1
        res = ingest(report) if args.cmd == "ingest" else \
            validate_report(report)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            for rej in res["rejected"]:
                print(f"REJECTED [{rej.get('signature')}] "
                      f"{rej.get('title')}")
                for p in rej["problems"]:
                    print(f"    - {p}")
            print(f"{res['counts']['accepted']} accepted, "
                  f"{res['counts']['rejected']} rejected")
            if args.cmd == "ingest":
                print(f"{len(res['added'])} new, "
                      f"{len(res['refreshed'])} refreshed, "
                      f"{len(res['awaiting_ruling'])} awaiting your ruling")
        # Rejections are the gate doing its job on a partial report; the
        # exit code answers only the REPORT-level question — did this
        # report, as a whole, do its job? — so doctor.yml can stay green on
        # editorial trimming and go red on a report that produced nothing
        # usable or walked past a critical alarm. `report_level` documents
        # each case.
        lvl = report_level(res)
        print(f"report-level: {lvl['status'].upper()}"
              + (f" — {'; '.join(lvl['why'])}" if lvl["why"] else ""))
        return 0 if lvl["status"] == "ok" else 1

    if args.cmd == "backlog":
        rows = backlog_view(args.state)
        print(json.dumps(rows, indent=2) if args.json
              else render_backlog(rows))
        return 0

    if args.cmd == "next":
        rows = next_up(args.limit)
        print(json.dumps(rows, indent=2) if args.json
              else render_backlog(rows))
        return 0

    if args.cmd == "rule":
        e = rule(args.signature, args.verdict, because=args.because,
                 revisit_after=args.revisit_after, commit=args.commit)
        print(f"{args.signature}: {e['verdict']}"
              + (f" (revisit after {e['revisit_after']})"
                 if e.get("revisit_after") else ""))
        return 0

    if args.cmd == "reconcile":
        if args.oldest_pickup:
            d = oldest_pickup()
            print(f"{d[:4]}-{d[4:6]}-{d[6:]}" if d else "")
            return 0
        closed = reconcile(dry_run=args.dry_run)
        verb = "would close" if args.dry_run else "done"
        for c in closed:
            print(f"{c['signature']}: {verb} — {c['commit']} {c['date']} "
                  f"{c['subject']}")
        print(f"{len(closed)} in_progress finding(s) "
              f"{'would be ' if args.dry_run else ''}closed")
        return 0

    if args.cmd == "show":
        item = load_backlog().get(args.signature)
        if not item:
            print(f"no finding {args.signature!r}", file=sys.stderr)
            return 1
        print(json.dumps({**item, "ruling": ruling_of(args.signature),
                          "ruling_detail": load_verdicts().get(
                              args.signature, {})}, indent=2))
        return 0

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
