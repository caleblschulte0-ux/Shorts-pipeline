# System audit — 2026-08-01

Whole-repo review: what is wrong, what was fixed in the same change, and what
is deliberately left with the reason and the exact action needed.

Governed by **rule zero** (`CLAUDE.md`): a finding you could fix and didn't is
worse than no finding. Everything below is either FIXED or has a named blocker
and a command.

---

## The one that matters most

**76 videos. 354 total views. Median 2. One like. Zero comments.**

That is the trending channel's entire life to 2026-07-31. It is not a
slow-growth problem — the oldest videos (30 days) sit at 0–12 views and the
newest at 0–16. Nothing compounds.

The traffic breakdown says why:

| Source | Views |
|---|---|
| `YT_SEARCH` | 494 |
| `YT_CHANNEL` | 61 |
| **`SHORTS` (the feed)** | **56** |
| `EXT_URL` | 15 |
| `HASHTAGS` | 1 |

**A Shorts channel getting 56 feed views across 76 videos is not being
distributed.** 78% of views come from search — and the top search terms are
`ticket banana`, `land of natura wisconsin dells`, `mr baller`, `van wert
tornado 2002`. Those are people looking for something else who landed on us.
That is not an audience.

Three of the fixes below were actively suppressing distribution. None of them
were visible from a green pipeline, which is the point: **every workflow has
been passing this entire time.**

---

## FIXED in this change

### 1. Every hashtag on every video was being ignored — for the channel's entire life
`scripts/run_trending_daily.py`

YouTube discards **all** hashtags on a video that carries more than 15. Not
"ranks them lower" — discards the set. `_hashtag_list` defaulted to
`max_total=25`, and with 15 topical tags from the package plus a 10-tag
baseline, every upload shipped **21–22**. So the channel disabled its own
hashtags on all 76 videos, and `HASHTAGS: 1` in analytics read like "hashtags
don't work" rather than "we switched them off".

**Fixed:** hard cap `YT_HASHTAG_LIMIT = 15`, enforced even against a caller
passing a bigger `max_total`; baseline trimmed from 10 tags to 4 so topical
ones survive the cap. Pinned by `tests/test_upload_metadata.py`.

### 2. Four of every six videos uploaded with a description that was ONLY hashtags
`scripts/run_trending_daily.py`

`_description` started with `pkg["script"]`. `text_card` and `graph_race`
packages have no `script` field. So their description was literally
`"\n\n#tag #tag #tag …"` — a bare wall of 21 hashtags, no prose, no context,
no keywords. Verified against the real 2026-07-31 slate: 4 of 6.

The two `reddit_story` descriptions were the opposite failure — the full
narration verbatim, the same words the TTS is already speaking.

**Fixed:** every format now opens with the title, then the best prose the
package actually has (`script`, `text`, or a generated plain-language summary
of a chart: series names, year span, y-axis label), then the source line, then
≤15 hashtags. A `graph_race` that had `"\n\n#openai #anthropic…"` now reads
*"OpenAI vs Anthropic: Valuation By Year / OpenAI vs Anthropic, 2023 to 2026,
Valuation ($ billions). / Sources: …"*.

### 3. `shared/video_qa.py` was imported by nothing while CLAUDE.md said to run it
`scripts/run_trending_daily.py`

213 lines of finished-render QA — black frames, frozen frames, silence,
missing audio, loudness — built in a capability sprint and **never called by
any production code**. `CLAUDE.md` told every session "run it before uploads".
No caller ever did. A black or silent render went straight to YouTube.

Worse, the QA that *did* exist (Gemini vision) returns early for `text_card`
and `graph_race` — under the current graph-led ruling that is **4 of 6 videos
with no check at all**, and it needs an API key.

**Fixed:** `_technical_qa()` runs on every render, every format, before the
vision early-return. No API key needed. Fails **open** on analysis trouble (no
ffmpeg, timeout, unreadable file) so the QA tool can never become the outage
it exists to prevent — it only blocks on a defect it measured. Proven against
real ffmpeg-generated files: a healthy render passes, a black/silent one is
blocked with `black 99% of runtime; silent 100% of runtime; loudness -70.0
LUFS outside [-30.0, -8.0]`.

### 4. CI ran almost none of the test suite
`.github/workflows/auto-merge.yml`

477 tests in 16 files. The auto-merge gate ran **two of them** (both added an
hour earlier, in the registry work) plus a compile check — and `automerge`
needed only that job. **A PR breaking every other test merged itself.** The
punch-up guard, the package buffer, the split-worker checkpoints, levity, the
retro loop: never executed in CI, ever.

**Fixed:** a `tests` job runs the full suite, the split-worker dry run, and
the channel-contract acceptance run; `automerge` now needs `[sanity, tests]`.

### 5. `unittest discover` was BROKEN on main — and finding #4 would have shipped it
`tests/*.py`, `tests/test_retro.py`

Caught while verifying fix #4. `python -m unittest discover -s tests` **fails
on clean `main`**:

```
ImportError: 'test_exchange' module incorrectly imported from
'/home/user/Shorts-pipeline/scripts'. Expected '.../tests'.
```

`scripts/` holds **37 `test_*.py` files of its own** — an entire second test
suite nothing runs — and one of them, `scripts/test_exchange.py`, shadows
`tests/test_exchange.py`. Eleven test modules did
`sys.path.insert(0, ROOT/"scripts")`, putting the shadow ahead of the real
module, so discovery died the moment anything imported or byte-compiled the
`scripts` copy. It appeared to work only while `scripts/__pycache__` happened
to be absent.

Had I not caught it, gating CI on that exact command would have failed every
PR from the first merge.

**Fixed:** all eleven modules now `sys.path.append` for `scripts/`, never
insert at 0. Guarded by two new tests — one runs discovery in a subprocess and
asserts it exits clean, one greps for the banned insert.

**It also exposed a false-negative it had been hiding.**
`test_retro.py::test_no_workflow_applies_a_proposal_untriaged_or_unrecorded`
matched the bare word `proposals`, which also matches `curiosity-ci.yml`
running `scripts/test_learning_proposals.py` — an unrelated unit test. The
assertion had never actually run, because discovery crashed before reaching
it. Retightened to match the retro proposal path.

### 6. Three workflows ran with inherited write permissions
`.github/workflows/{curiosity-ci,third-smoke,verify_token}.yml`

No `permissions:` block, so they inherited the repo default. CI jobs that only
read and run tests were holding tokens that can push to `main`.

**Fixed:** `permissions: contents: read` on all three. All 24 workflows now
declare permissions explicitly.

### 7. `state/` grew ~800 KB/day forever, against its own storage rule
`scripts/fetch_analytics.py`

`docs/STORAGE_AUDIT.md` says `state/` is for small JSON only. Each channel
wrote a full analytics snapshot per day — 226–281 KB each — and kept every
one. 101 snapshots had accumulated: **11 MB of `state/`'s 14 MB**, growing
without bound.

**Fixed:** `prune_snapshots()` keeps the newest 30 dated files per channel
(`--keep-days`, `0` disables). `latest.json` is never touched, git history
keeps everything, and nothing reads past 30 days.

---

## Addendum, same day: Phase B was consuming the WRONG DAY'S BUNDLE

Found while checking whether the 2026-08-01 ChatGPT run behaved. Both workers
did their jobs perfectly — 17 verified checkpoints, `response.json` and `DONE`
as separate commits in the right order, 16/16 media pointers passing strict
validation with zero rejects. **And none of it was applied.**

Phase B fired on the `DONE` push at 12:04 UTC, ran for nine minutes, and
exited green — against **`D="20260730"`**.

The date came from:

```bash
git log -1 --name-only --pretty=format: | grep -oE '...DONE' | head -1
```

on a `fetch-depth: 1` checkout. A shallow clone's single commit is **grafted**
— it has no parent — so git reports *every file in the tree* as added. The
grep matched all three bundles' `DONE` markers and `head -1` took the
**oldest**. Reproduced locally: a depth-1 clone lists `20260730`, `20260731`,
`20260801` and picks `20260730`.

It looked correct on 2026-07-30 only because the oldest bundle and the current
date were the same day. **The error grows by one day for every day the repo
keeps another DONE marker**, and it is completely silent — the run succeeds,
writes a report for the wrong date, and reports "ready to render".

Cost so far: today's 16 generated, uploaded, SHA-verified ChatGPT images were
never pinned. The five videos that posted on 2026-08-01 shipped without them.

**Fixed:** `fetch-depth: 2` (so a parent exists to diff against) plus
`git diff-tree --no-commit-id --name-only -r HEAD`, `sort -r` instead of
`head -1` on an unsorted list, and a hard check that the resolved date
actually has a `DONE` — a wrong-but-plausible date is exactly what made this
invisible. Two tests pin it.

Not back-applied: today's videos already posted, and re-running Phase B now
would only pin local cache paths that do not exist in CI. The fix takes effect
on the next `DONE`.

---

## Second pass, same day: the alarm, and the bug that would have eaten tomorrow

### The identity drift — this one would have broken tomorrow, silently

Chasing the wrong-bundle bug turned up a worse one right behind it.

Bundle identity was the **sha256 of `bundle.json`'s raw bytes**. Phase A fires
on every auto-merge and re-judges media each time — it rewrote that file **six
times on 2026-08-01**, the last one at 12:25 UTC, *five hours after* the 06:00
media worker finished at 07:04.

Every rewrite silently invalidated every checkpoint written before it. And
because a DONE run now **requires** checkpoints (fixed earlier today), the
next clean day would have refused all seventeen verified images and
stock-filled the whole slate. The strictness I added this morning would have
turned a cosmetic rewrite into a total media loss.

**Fixed two ways:**

1. Identity now hashes **the ask**, not the file — `ask_fingerprint()` over
   request ids, prompt hashes, agreed filenames and the registry snapshot. A
   re-judge that changes nothing a worker acts on leaves it untouched; a
   changed prompt or a new request moves it, which is exactly when a
   checkpoint should die.
2. It is published as a sidecar, `exchange/bundles/<date>/BUNDLE_ID`, that
   workers **copy** instead of computing. A worker that only copies a string
   cannot hash the wrong thing.

Plus: **Phase A now refuses to rewrite a bundle whose ask changed while
checkpoints exist.** Moving the goalposts under a running worker needs
`--rebuild-contract` and says so loudly.

Step 3.5 of `scripts/exchange_dry_run.py` reproduces the exact scenario — a
Phase A rewrite mid-flight — and asserts the checkpoint survives it.

### The alarm — so nothing is silent again

`scripts/daily_alarm.py` + `.github/workflows/alarm.yml`, 01:15 UTC daily.

Every failure this pipeline has had reported on the **steps** it ran, never on
the **outcome** it produced, and a step can succeed at the wrong thing. The
alarm checks outcomes against `config/channel_registry.json`: did each channel
ship its target, did the exchange actually land, was ChatGPT's media pinned,
did a retired format ship, is the reserve bank covered.

It comments on the tracking issue **only when something is wrong** — a daily
"all good" is how people stop reading — and fails the run so it is red in the
Actions tab.

Verified against both real incidents: it flags 2026-07-27 (`no_posts_*` ×4)
and 2026-08-01 (`done_but_no_report`, critical). 14 tests pin it, including
the false-alarm cases — it defers publishing checks mid-day, because an alarm
that cries wolf is one people learn to ignore.

### The scripts/ suite — 34 live tests nothing ran

Triaged rather than deleted, because triage found them alive: **34 of the 37
pass**. Two need a render environment (skipped by name in CI, honestly, not
quietly). One — `test_run_ledger.py` — had been failing since `overall_10`
became a required verdict field, and nobody knew because nothing ran it. The
fixture was stale, not the gate; fixed. All 35 now run in the auto-merge gate.

---

## Third pass, same day: everything in the old "NOT fixed" list

The operator's ruling on the list below was short: *"I don't give a shit —
push to solve it for me and get it all fucking fixed."* So A–H were worked
top to bottom. Seven of the eight are closed. The one that is not is not a
judgement call — it is mechanically blocked in this environment, and the
exact command is below.

### D (was: the 6/day channel has no showrunner) — FIXED

The taste gate now runs on trending. The decision logic — fail CLOSED on a
publish run, `SHOWRUNNER=off` refused on a publish run, a brain BLOCK is
sovereign — moved out of `scripts/post_stories.py`, where it protected one
channel, into **`shared/showrunner_gate.py`**, which both channels call.
Copying the block into trending would have been the wrong fix and is
forbidden ("never copy shared logic into a channel").

`decide()` is a pure function, so the fail-closed policy is testable without
rendering anything. 25 tests in `tests/test_showrunner_gate.py`, including a
sweep asserting that **no combination of inputs ships a BLOCK**, and an AST
check that `decide()` never reassigns `blocked` — the shape a bypass would
take.

**The dangerous part, caught before it shipped:** a fail-closed gate with no
judge holds *everything*. `daily.yml`'s render step did not carry
`CLAUDE_CODE_OAUTH_TOKEN` (explainer's did), so the first run under the new
gate would have rendered six shorts over ~40 minutes and published **none**
of them, with every step green. The token is now on the step, and the
preflight refuses the run outright when neither it nor `GEMINI_API_KEY`
exists — a check ADDED, never a way to skip the gate.

### C (was: five capabilities built and unwired) — FIXED

Not by writing five new callers, but by finding that four of them were
duplicates of code the channels had already grown privately.

**`shared/captions.py`** — the repo had **five** independent ASS caption
builders. It is now the single grouper for three of them
(`make_reddit_story`, `make_explainer_stacked`, `third_capture/clip_edit`),
each delegating with parameters that reproduce its old behaviour *exactly*.
That equivalence is the test: 1,500 generated word-streams compared against
the original implementations, copied verbatim into
`tests/test_captions.py` as oracles. The rule sets stay deliberately
different — explainer breaks on `:` and `;`, reddit does not — and a test
asserts they did not get "made consistent". `clip_edit`'s latent quirk
(a blank word broke a line, because `"" in ".?!,"` is `True` in Python) is
reproduced behind a flag named `blank_breaks`, so it can be fixed
deliberately rather than silently.

**`funnel/feeds.py`** — `scripts/discover_topic.py` had its own narrower RSS
parser and now delegates. Free side effect: Atom feeds used to yield zero
topics silently; they work now.

**`funnel/article_extract.py`** — a topic discovered from RSS arrived as a
headline and a link, and `topic.snippets` (the context argument
`script_generator.generate` already takes) was left empty, so the writer
invented the middle of the story. `_research()` now fills it with the real
article text before the script is written. Best-effort by contract: a
paywall, a timeout, no network, the module missing entirely — all leave the
run exactly as it was. Research must never cost the day; 20 tests hold that.

**`engines/svg_motion.py`** — demoted to `experimental` with a decision
date. It was built for animated cards and `text_card`, the card format it
would have served, was retired the next day. It has no consumer, and
`status: active` was the lie.

Which surfaced the **second-order bug**: the engine registry was wrong in
BOTH directions at once. `still_motion` said `consumers: []` while two
renderers called `maybe_kenburns` (so a session would have rebuilt it);
`svg_motion` claimed production status with no caller. Metadata drifts the
moment nothing checks it. `tests/test_engine_registry_honesty.py` now
checks the registry against the code: an engine that is `active` and not
`gated` must have a real consumer, every consumer it names must actually
import it, and `experimental` requires a decision date so "not yet" cannot
quietly become "forever".

### G (was: `shared/uploaders.py` untested) — FIXED

35 tests, no network. The last thing that runs before a video becomes
public, and it held the guard that stops the pipeline posting to the wrong
channel. Covered: secret hygiene (credentials arrive by phone paste and
arrive dirty), the wrong-channel guard — including an assertion that it runs
**before** `videos().insert()`, since a guard that fires after the video is
already public is decoration — every real API limit (title 100, description
5000, tags 30), the synthetic-media disclosure, and the rule that once
`insert()` returns, **nothing** may lose the video: a thumbnail 403, a
captions 403 and a translator failure are each proven not to.

### H (was: 25 legacy root shims) — FIXED

Only four real legacy imports were left; they now use the canonical package
paths, and all 18 shims are deleted. `tests/test_repo_layout.py` keeps the
root clean: an allow-list of what may live there, an AST scan for imports of
the retired names, and a check that each deleted shim's real module exists
in a package.

### E and F — already fixed earlier the same day

E (silent outage, no alert) is `scripts/daily_alarm.py` + `alarm.yml`.
F (37 tests in `scripts/` run by nothing) is triaged and wired into CI.

### Smaller things — FIXED

`data_learning/niche.config.json` (719 KB) was rewritten in full on every
explainer run whether anything changed or not. Two runs that both changed
nothing still produced two conflicting 719 KB diffs — which is why
`explainer.yml` carries an `--autostash -X ours` retry loop around its push.
All four writers now go through `shared.fsutil.write_json_if_changed`.

The file is **not** re-sharded, deliberately. Splitting 192 stories across
files touches five readers plus five inline-python blocks in workflows, on
the config of the one channel that demonstrably works (§B: a 1,063-view
video). That is a change to make on its own, with a preview render, not as
the tail of a long session the night before a run.

**`scripts/test_expressions.py` was failing, and the renderer was innocent.**
`render_test_clip` did `if out.exists(): return out`, so a render interrupted
mid-write (a timeout, a Ctrl-C) poisoned the cache *permanently* — every
later run reused the truncated file and failed the size check.
`housing_expr.mp4` sat at 69 KB against a ~300 KB expectation and the suite
reported a broken scene that renders perfectly. The cache is now validated
(size **and** duration) rather than trusted; the run went 5-passed-1-failed
to **6/6**, and it immediately caught a second corrupt artifact
(`transportation_baseline.mp4`, 1.90 s of an expected 2.50 s).

---

## STILL NOT FIXED — one item, and it is not a judgement call

### A. 1.21 GB of git history in 53 stale remote branches

**Blocker: branch deletion is refused by this environment, twice over.**

`main` itself is clean — the weight is entirely in the stale branches
(rendered mp4s: `output/curiosity_money-goes.mp4` at 89/85/34/25 MB across
revisions, `preview/*.mp4` at 21–23 MB each). Deleting the branches IS the
whole fix; no history rewrite of `main` is needed.

I could not do it. Two independent blocks:

1. the session's git proxy hangs up on a delete push (`fatal: the remote end
   hung up`), and
2. `git push --delete` is refused by this environment's command classifier
   before it even reaches the network.

I did not try to route around either, and the GitHub MCP surface available
here has no delete-branch tool.

Run from a normal clone. Note that `--merged` reports only ONE branch as
merged, because `auto-merge.yml` **squash**-merges, which breaks ancestry —
so judge by the PR, not by git:

```bash
# every branch whose PR was merged (squash-merge safe)
gh pr list --state merged --limit 300 --json headRefName \
  --jq '.[].headRefName' | sort -u > /tmp/merged.txt
git branch -r | sed 's|origin/||' | grep -E '^(claude|agent)/' \
  | grep -Fxf /tmp/merged.txt | xargs -n1 git push origin --delete
```

Branch tips are recoverable from GitHub for a period after deletion, and
every one of these branches has its content on `main` already.

---

## Verification (third pass)

| | |
|---|---|
| unit suite | 477 → 499 → 522 → **654 tests**, all passing |
| split-worker dry run | 9/9 |
| channel-contract acceptance | 7/7 |
| `scripts/` suite | 35 files; `test_expressions.py` now 6/6 |
| compile + import smoke | all 8 entrypoints import after the shim removal |

New this pass: `tests/test_showrunner_gate.py` (25),
`tests/test_uploaders.py` (35), `tests/test_captions.py` (25),
`tests/test_research_intake.py` (20), `tests/test_fsutil_writes.py` (12),
`tests/test_repo_layout.py` (5), `tests/test_engine_registry_honesty.py` (10).

---

## Fourth pass, 2026-08-05: the ChatGPT emergency edits, line-audited

Context: the Claude subscription lapsed ~2026-08-01. With the operator's
explicit authorization, ChatGPT edited production code on 08-02/08-03 to
finish the whole-pipeline takeover — a sanctioned one-off exception to the
"only Claude edits" ruling, now closed (see CLAUDE.md). It notated its work
well (`docs/CHATGPT_CHANGES_2026-08-02.md`,
`docs/CHATGPT_CHANNEL_SEPARATION_2026-08-03.md`), which made this audit
tractable. Every code file it touched was diffed and judged.

### RATIFIED — kept, they are real fixes

- **`pin_verified_media` (`scripts/exchange_phase_b.py`)** — Phase B used to
  commit `/home/runner/...` paths from its disposable VM into packages; the
  separate render runner could not read them and silently lost every ChatGPT
  image. Now the durable Drive URL + file_id + sha256 ride the package. The
  single best fix of the takeover work. Also kept: the idempotent takeover
  repair (a rerun reattaches response media to already-promoted packages).
- **Takeover identity (`shared/media_checkpoint.py`)** — a no-bundle
  takeover has no `BUNDLE_ID` to copy, and a late Phase A cron would mint a
  new identity and invalidate every takeover checkpoint (the wrong-bundle
  failure shape again). `takeover.json` now pins identity for a claimed
  date. Fails toward refusal, never acceptance.
- **The manifest-only renderer** — `--require-manifest` in
  `run_trending_daily.py`; daily.yml no longer authors (in-CI brain removed)
  or back-fills (reserve fill removed — it still runs in Phase A, the right
  place). The render job is deterministic; re-authoring at render time hid
  broken handoffs.
- **Channel separation** — Data is Explainer's mascot; trending renders
  without it (registry rev 3, `mascot_pose` gone from contracts,
  `tests/test_channel_mascot_separation.py`).
- **Format-aware showrunner directive** — the judge is told what a
  reddit_story/graph_race is supposed to demonstrate instead of blocking a
  narrative for lacking a chart. Gate stays sovereign; my 25 gate tests are
  untouched, ChatGPT only added.
- **The illustrated Reddit layout, layout-aware vision QA, the
  production-outcome file, `production_supervisor` in the registry.**

### REPAIRED — the damage

1. **The failure counter punished the gate.** The run going RED on any
   shortfall (right — visibility) also fed the auto-pause counter, so two
   days where the showrunner correctly held one video would pause the whole
   channel — mechanized "more output via a lower bar" pressure, against the
   old explicit ruling that a quarantine must not bump the counter. Fixed:
   RED on shortfall stays; the counter bumps only on a ZERO-upload day, read
   from the production outcome file. `tests/test_production_outcome.py` pins
   both halves.
2. **The two judges contradicted each other about the mascot.** The 08-02
   vision-QA text told the judge a mascot in a trending frame was
   "intentional"; the 08-03 separation made it a brand violation the
   showrunner must flag. ChatGPT fixed the showrunner side and missed its
   own vision-QA text. Fixed; tested.
3. **`registry_acceptance.py` was broken on main since 08-02** — step 6
   hardcoded `registry_revision == 1`; ChatGPT bumped the registry to rev
   2, then 3, and never saw the failure because **its pushes went straight
   to main, bypassing the auto-merge gate that runs this script**. Fixed to
   compare against the revision captured at freeze time. This is also the
   audit's sharpest lesson: the gate can only guard what goes through it.
4. **Doctrine drift** — CLAUDE.md still claimed the reserve fill runs in
   daily.yml; corrected. The who-may-edit ruling now records the exception
   as closed and re-asserts the line.
5. **The alarm now reads the production outcome** — `repair_required`
   sitting at end of day is a critical (`production_repair_<cid>`), which is
   ChatGPT's own "DONE is not production completion" contract, wired into
   the thing that shouts.

Suite: 666 (as found) → **680 tests**, dry run 9/9, acceptance 7/7 (was
6/7 on main).

---

## Fifth pass, 2026-08-11: the motion floor was eating both channels

Explainer had posted **nothing since 2026-07-30** (twelve days) and trending
had fallen from 5-6 videos a day to 1-2. Two channels, one defect, and it is
not a taste question — it is arithmetic.

### The finding: pixels per frame, not smoothness

The showrunner's temporal grade (`showrunner_review._temporal_evidence`)
measures the change between **consecutive** frames: 12x12 blocks of mean
grayscale on a 192px downscale, a frame counting as a duplicate when the
biggest block moves less than `BLOCK_MOTION_THRESH = 6.0`. So the honest
unit is **pixels per frame**, and the consequence is counterintuitive:

> Spreading a movement over MORE frames makes the measurement strictly
> WORSE. The same journey across a longer beat is a smaller step each frame.

Measured with the reviewer's own detector on a real explainer chart build:

| build frames | beat | effective fps | duplicate ratio |
|---|---|---|---|
| 60 | 2s | 3.1 | 0.87 |
| 240 | 8s | **0.0** | **1.00** |
| 600 | 20s | **0.0** | **1.00** |

`studio_render` sizes the build as `ceil(duration * 30)` and `segment_0`
carries the hook lead, so it is always the longest window in the video.
That is exactly what the 2026-08-11 run shows: `segment_0` measured
0.8-1.4 fps in every story while `segment_2` sat at 24.0. A comment in that
file had **raised the frame cap from 600 to 1200 to fix segment_0** — the
wrong direction, and the measurement above is why.

The same defect on trending: `graph_race` eases into its race, so its
opening seconds are near-still. Three of six videos that day were blocked
before vision review at 4.5 / 8.7 / 8.9 fps against an 11.0 floor.

No amount of re-pacing a build fixes this. A one-way move slow enough to
last 20 seconds is sub-pixel per frame *by definition*. **Only cyclic
motion holds its per-frame rate at any duration** — the same finding that
fixed the mascot idle (`+30*sin(6.0*t)`, 0.26 -> 6.0 px/frame) and the
reddit panels.

### The fix: `shared/camera_float.py`, one definition, both channels

A slow Lissajous drift of the visual layer — a breathing camera — that is
duration-independent. Calibrated, not chosen (static 1080x1920 chart held
20 seconds):

| amplitude | rad/s | px/frame | effective fps | dup |
|---|---|---|---|---|
| none | — | 0.00 | 0.0 | 1.000 |
| 8 | 3.0 | 0.80 | 11.1 | 0.536 |
| **20** | **4.6** | **3.07** | **22.3** | **0.071** |
| 26 | 4.0 | 3.47 | 22.8 | 0.050 |

Shipped at amplitude 20 — 1.9% of frame width, absorbed entirely by the
chart card's own ~31px transparent margin (no crop at all), and a 1.9% crop
on a full-frame layer, which is oversized first so the drift never exposes
background. End-to-end against the real gate, on the worst possible input:

    explainer card, 20s frozen hold   0.0 -> 22.2 fps   PASS
    graph_race, 20s identical frames  0.0 -> 23.1 fps   PASS

It lives in `shared/` because two channels use it, and
`tests/test_camera_float.py` fails if either grows its own copy of the
constants — the same second-source-of-truth failure that let trending ship
six months ungated.

### Three things found alongside it, all fixed

1. **The repair loop repaired the wrong scene, every time.** A temporal
   hard-fail happens *before* vision review, so there is no
   `weakest_scene` and no `segN` prose to parse, and `failing_scene` fell
   through to its last-segment default. All four stories on 08-11
   "repaired" segment 2 — passing at 24.0 fps — while segment 0 at 0.8 was
   never touched. Two renders and two showrunner reviews per story aimed at
   a scene that was fine. The evidence to aim correctly was already on disk:
   `_scene_metrics` writes a per-scene measured gate and **nothing read it**
   — rule zero's "capability nothing calls", found in the repair path
   itself. `tests/test_repair_targets_the_failure.py`.

2. **The scene proxy measured something that never ships.** It overlaid the
   build at a fixed `0:0`, so it graded the raw build rather than the
   composited scene — which is why candidate scoring reported `fps_score:
   1.0` for scenes that then shipped at 1.0 effective fps. Both the proxy
   and `scene_repair.score_candidate` now composite the float, so a short
   candidate proxy is honest about a long beat.

3. **A rate-limited backend was a total authoring outage.** `_call_llm`'s
   docstring promised to "fall back to whichever has a configured key"; the
   code only ever SELECTED one and re-raised its error. Groq 429'd all
   morning, so all four trending backfill attempts died — the re-authoring
   path the whole *"if something doesn't run properly, it goes through and
   tries again"* ruling rests on — with `GEMINI_API_KEY` present and idle
   the entire time. It now walks the configured backends until one answers;
   an explicit `backend=` stays exact. `tests/test_llm_falls_through.py`.

`state/failure_count.txt` reset to 0 in the same change: it reached 2 on two
zero-upload days caused by the defect above, and would have made trending
sit out 08-12 — the first day carrying the fix. That is clearing a backoff
whose cause is removed in the same commit, not weakening a gate.

### Not fixed here, deliberately

`make_reddit_story`'s panel drift (4.4 px/frame, measured 13.4 fps) is above
the 11.0 floor but thin against phase-2's 17.0, and it shipped only hours
earlier — it has not been observed in a single production render yet.
Raising it now would be guessing on top of guessing. Read tomorrow's
measured numbers first.

Suite: 830 → **860 tests**.

### Same day, second finding: the headline really was clipped

The showrunner's note on the hydropower story was, in its own words, *"a
headline clipped off the right edge"*. It was right, and the cause was a
comment asserting a property the code did not have:

```python
# ...auto-shrink so long titles never clip the right edge of the card.
size = (42 if len(title) <= 24 else 36 if len(title) <= 31
        else 30 if len(title) <= 40 else 26)
```

Character count is not width. Measured on that very card (right edge as a
fraction of figure width; the card's text margin is 0.915):

| title | before |
|---|---|
| "Urban growth just hit a 50-year low" | 0.929 |
| "World hydropower fell below its 1990 level" | **0.966** (shipped) |
| "Prevalence of undernourishment in the population" | 1.120 |
| "Agricultural land area as a share of total land area" | 1.352 |
| `"M" * 24` | 1.481 |

`engines/chart_race.py` had already solved this properly — it measures the
rendered extent with the canvas renderer and steps the size down, and its
docstring records the same production bug. So this is the CLAUDE.md case
exactly: **look for the duplicate before you write the caller.** The
measuring implementation moved to `shared/fit_title.py`, `chart_race`
delegates, and `charts._heading` now calls it. Every title above fits, and
short ones stopped being needlessly shrunk (the hydropower headline went
from size 26 *clipping* to size 24 *fitting*, and "People per sq km" from a
guessed 42 to a measured 42).

Two things the fix had to not break, both pinned:

* **A wrapped title must not land on the plot.** The tallest chart axes on
  this card top out at 0.85 and the subtitle sits at 0.845, so `_heading`
  shrinks to one line first and only wraps when it cannot — and a wrapped
  title is capped at 32pt, the largest two-line block that still fits above
  the subtitle. Nothing below it moves.
* **The consolidation must change nothing.** `tests/test_fit_title.py` keeps
  the pre-move `chart_race` implementation VERBATIM as an oracle and
  compares over generated input. It asserts identity wherever the original
  produced a fitting result and improvement where it did not — because the
  move deliberately added one behaviour: an unbreakable token (a long
  compound, a run of caps) is now ellipsized instead of returned untouched
  to run off the card, which is how a function whose docstring promised
  "NEVER runs off frame" shipped one that did. A blanket identity claim
  would have been false, and a loose one would have hidden real drift.

Suite: 860 → **874 tests**.

### Same day, third finding: the bubble scene was 8.7% ink

Three of the five stories carried showrunner notes about the same scene:

> "seg0 is a near-empty card with a flat bubble row"
> "tiny bubbles in a mostly empty frame"
> "equal-size blobs that only reveal numbers at the very end"

All three are literally true, and all three are measurable. `_story_bubbles`
packed every item into ONE row scaled to fit the **width**, inside a card
1.15x **taller** than it is wide. With five items the row is already 92% of
the width, so the bubbles cannot grow and the rest of the frame stays empty:

| items | ink coverage | frame height used | after |
|---|---|---|---|
| 5 (the macao seg0) | **8.7%** | **18.5%** | 20.1% / 50.8% |
| 5 near-identical | 7.9% | 13.4% | 26.3% / 54.9% |
| 4 | — | — | 37.5% / 77.4% |
| 3 | 16.9% | 31.4% | **unchanged** |
| 2 | 27.7% | 46.8% | **unchanged** |

Four or more items now pack into two staggered rows and scale to whichever
of width/height binds first. Two things that mattered while doing it:

* **Gaps do not scale.** Solving the scale by shrinking the whole block
  (circles + gaps together) silently under-sizes every bubble; the gaps have
  to come out of the budget first and only the circles divide what is left.
  Getting this wrong made 2- and 3-item scenes *worse* than before, which is
  how the "unchanged" column above became a test.
* **A second row puts the top row's labels where the bottom row's circles
  are.** Measured at 2.0 units of overlap on a 4-item scene at the in-row
  gap; rows are now separated by a dedicated label band. Trading an empty
  frame for a collided one is not an improvement.

And the numbers: `_lblalpha` holds every label at alpha 0 until 80% of the
build. That is right for a BAR — the label sits at the tip and lands as the
bar reaches it — but a bubble's number sits at the CENTRE of a circle drawn
from frame one, so there is nothing to land. On the hook beat, whose reveal
curve does not pass 0.8 until ~71% of a 20-second window, the values were
invisible for **fourteen seconds**. Bubbles now fade their labels with the
inflation, complete by a third of the way in. Bars are untouched.

What is NOT fixed, and cannot honestly be: five near-identical values still
render as near-identical circles (radius ∝ sqrt(value), so area ∝ value).
That encoding is correct and distorting it to exaggerate differences would
be fabricating the data's appearance. The honest answer to "these values are
too close for bubbles" is a different depiction, which is the scene-repair
router's decision — and it can now aim at the right scene.

Suite: 874 → **887 tests**.

### Same day, fourth finding: the hook was narrated over somebody else's chart

The showrunner's note on the macao story was:

> "Three unrelated datasets stapled together — the hook promises Macao's
> density but the first 14 seconds are a cropland bar race, and the closing
> line about 'the most crowded place' lands over a fertilizer line chart."

That reads like a bad script. It was not: it was a **desync**, and a
systematic one.

`scripts/story_forge.py` authors title / hook / `says[i]` / closing against
its datasets **in sequence**, and `studio_render` makes segment 0's chart
span the hook window (`lead_hook`). But `story.build` sorted **every**
segment to push `trend` (line) charts to the end — so any story whose
opening dataset is a time series had its hook narrated over a different
dataset's chart.

That is most of them. Of the six most recently authored stories, four open
on a trend, and every one of those hooks names the opening dataset:

| story | hook | seg0 |
|---|---|---|
| solo-living-overtakes-family | "1 in 3 homes now has just one person." | US one-person households (trend) |
| sand-mining-crisis | "We're mining sand faster than nature makes it." | sand extraction (trend) |
| boomerang-generation | "Living with your parents at 27?" | living with parents over time (trend) |
| chatgpt-fastest-adoption-ever | "This app broke every growth record." | ChatGPT users over time (trend) |

Two of those four were in the 2026-08-11 slate.

**Segment 0 is now pinned** — the hook is written about it, so it does not
move. Segments 1..n still sort, so a mid-video line chart still sinks. The
"never open on a line" rule is kept and applied to the DEPICTION instead of
the ORDER, which is exactly what the code already did one line below for the
all-trend case; `timeline` is the other time-shaped kind, renders full-frame,
and falls back to `trend` on its own if it cannot produce.

`tests/test_the_hook_gets_its_own_chart.py` pins both halves — the hook
keeps its chart AND the video still never opens on a line — plus the
renderer contract the whole argument rests on (`windows[0][0] if (i == 0 and
lead_hook)`), so the two files cannot drift apart silently.

Suite: 887 → **900 tests**.

---

## Sixth pass, 2026-08-12: three ChatGPT tasks fired and left nothing

All three ChatGPT scheduled tasks ran on time — media ~06:03 CT, finalizer
~07:03, doctor overnight — and committed **nothing**: no
`media-progress/STARTED.json`, no `response.json`, no `DONE`, no
`doctor/reports/20260812.json`.

### It was not the instructions, and it was not the bundle

Both were checked before anything was written:

* Today's `bundle.json` is **structurally identical** to yesterday's — same
  schema, `mode: "author"`, `status: "open"`, well-formed `requests[]` with
  every field (`prompt_verbatim`, `drive_filename`, `checkpoint_path`,
  `safe_request_id`, …).
* It was **present and populated when each worker fired**: 13 requests at
  06:03 CT, 12 at 07:03 CT.
* The same tasks committed normally the previous morning — a STARTED.json
  heartbeat at 06:03, sixteen checkpoints by 06:15, `response.json` 07:06,
  `DONE` 07:07.

### The decisive observation is STEP 0

The media worker's first instruction is a heartbeat: one small JSON file,
committed **before** any real work. It needs no Drive, no image generation,
no bundle parsing, no Phase A. It depends on exactly **one** capability —
the ability to write to the repo.

It did not land. Neither did the other two tasks' artifacts. On the same
day. The only thing all three share is that capability.

So the failing component is not the prompts, the contract, or the work: it
is **ChatGPT's ability to COMMIT from a scheduled session**, which worked at
08-11 07:07 and has not worked since. No repo change can grant it — a
stronger prompt cannot make a session write where it has no write path.

**What the repo CAN stop doing is depending on it silently**, and that is
where the real engineering defects were.

### Defect 1 — a no-show was indistinguishable from an idle day

`daily_alarm` runs at **01:15 UTC**. A 06:03 CT failure therefore went
unreported for nearly **twenty hours**, long past the point where re-firing
the task could still have saved the day. And even then the signals were
ambiguous by construction: an empty `media-progress/` reads the same whether
the worker failed or the day legitimately had no media requests, exactly as
an empty doctor backlog reads the same whether every finding was ruled or
nobody filed one.

Fixed with `scripts/chatgpt_watchdog.py` + `.github/workflows/
chatgpt_watchdog.yml` — the deterministic half of the boundary the operator
asked for. **ChatGPT supplies judgment and content; WE verify and record.**
It runs on paired, DST-gated crons shortly after each task's deadline,
decides on filesystem evidence, writes
`state/chatgpt_tasks/<date>/<task>.json`, and exits non-zero so the run goes
RED. Validated in both directions before shipping:

    20260812 (the failure)  media FAILED · finalizer FAILED · doctor FAILED
    20260811 (it worked)    media OK     · finalizer OK     · doctor FAILED
    a date with no bundle   not_required, exit 0 — it does not cry wolf

Care taken so the alarm keeps its credibility: a day with zero media
requests is `not_required`, not a failure; a `FAILED-<id>.json` note counts
as a **successful** heartbeat (the worker showed up and said what blocked
it — "silence is the one output that is never acceptable"); before the
deadline a task is `pending`, never failed; and the doctor's deadline is
23:00 CT because it files nightly, so it is judged the following morning
rather than reported failed every day of its life.

### Defect 2 — a missing verdict would have been silent the same way

The first cut had `daily_alarm` read only the recorded verdicts, which
recreates the blind spot one level up: a watchdog that never runs produces
no record, and no record produced no alarm. The alarm now **evaluates live**
for any task without a record, and says so in the fix text.

### Defect 3 — the bundle was not frozen while a worker was running

Phase A's primary trigger is `workflow_run: ["Auto-merge claude PRs"]`, so
**every merged PR rewrites the day's bundle.** It ran three times on 08-12,
the last at 07:02 CT — sixty seconds before the finalizer fired — changing
the ask from 13 requests to 12 and moving `BUNDLE_ID`.

A guard for this already existed but only engaged when verified
**checkpoints** were present, so the whole window between "worker announced
itself" and "first image verified" was unprotected — precisely the window
STEP 0 exists to mark. Any artifact in `media-progress/` now freezes the
ask. This did not cause today's failure (nothing was written to orphan) but
would silently destroy a *successful* run.

### What is still outside the repo

Nothing here can make a scheduled ChatGPT session able to write to GitHub.
If the connector's write path is unavailable to those tasks, they will keep
failing — but they will now fail **loudly, by name, within the hour**,
instead of looking idle until the next morning.

## Seventh pass, 2026-08-16: Rule 2's quirky bucket had nowhere left to land

The morning Routine tried to author today's trending slate straight from
`CLAUDE_ROUTINE_INSTRUCTIONS.md` Rule 2 ("at least 4 of 6 picks from the
Quirky/Animal/Disaster bucket") and it dead-ended on every attempt: the live
mix is 4x `graph_race` + 2x `reddit_story` (set 2026-07-31), and neither
format is a quirky-news pick. `graph_race` is a head-to-head numeric
comparison gated by `engines.chart_race.assess` (needs a real swing/
crossover across years of two comparable series) and `reddit_story` is an
original first-person narrative per `authoring_brief.py:FORMAT_SPECS`
(workplace/revenge/karma — no news subject at all). Four fresh disaster
candidates (a wildfire, a river-crest record, a tanker spill, a drought)
were tried and each failed `chart_race.assess` on swing size or on having
only 2-3 defensible year values. Rule 2 is exactly the old single-format
doctrine the 2026-07-31 ruling was supposed to retire everywhere, and it had
been landing in `daily.yml`'s prompt only — `CLAUDE_ROUTINE_INSTRUCTIONS.md`
itself still told every session to force-fit a bucket that structurally
cannot exist in either current format.

Separately, the same read surfaced Rule 1 telling authors to write literal
date-anchored language ("happened today / this morning / just announced")
into the package — which `shared/package_schema.py:staleness_problems`
mechanically refuses. The instructions were telling authors to write
exactly what the promotion gate quarantines.

**Fixed in the same change**: `CLAUDE_ROUTINE_INSTRUCTIONS.md` Rule 1 now
says to keep recency evidence out of the narrative text (title/script/hook/
punches) and into metadata instead; Rule 2 is marked as applying only if a
quirky-news-shaped format returns to the mix, with each live format's real
topic-selection gate named explicitly (chart-race swing/crossover for
`graph_race`, non-generic original narrative for `reddit_story`). Today's
slate was authored against the real gates, not the stale bucket rule — see
`state/trending_packages/20260816/`.

**Not fixed here, deliberately**: whether the trending slate should regain
some other topic-selection texture beyond "clears the format gate" (e.g. a
preference among otherwise-eligible `graph_race` topics, or a tone/subject
rule for `reddit_story`) is an editorial call the operator hasn't made for
the new formats yet. This pass only removed doctrine that contradicted the
code; it did not invent a replacement editorial policy.

Suite: 938 → **962 tests**.

## Finding, 2026-09-16 (morning routine): most of the explainer queue is stuck behind the two-rules gate, and nobody is clearing it

Not a fix — a plain flag, per rule zero, because it is not something a
daily authoring pass can safely clear in the same change.

While authoring today's 4 explainer stories, the pre-flight check
`CLAUDE_ROUTINE_INSTRUCTIONS.md` tells every session to run
(`editorial_gate.pre_render_verdict` over every un-posted story) showed:

    83 of 321 stories un-posted, and ALL 83 held by the gate — 0 clear

Breakdown of why: 63 fail `premise` (no digit in title/hook — this is
exactly the failure class the 2026-09-13 incident this file's routine
doc now documents added the rule for, but the 63 pre-existing stories
that predate the rule were never revisited); 73 fail `data` (source
`officiality: "illustrative"` on a figure attributed to a real
publisher — `chatgpt-fastest-adoption-ever` is one, citing OpenAI/app
data but marked illustrative); a smaller number fail `beats`/`thesis`.
Categories overlap (a story can fail more than one gate).

**Why not fixed here**: this is 83 stories' worth of individual editorial
judgment — inserting a digit into a title/hook only counts if the digit is
one that story's own data actually supports (rule zero is "fix it," not
"make the gate pass"), and re-sourcing 73 "illustrative" datasets to a real
`official`/`primary`/`secondary` source means finding and verifying an
actual citation per file. That is a dedicated remediation pass, not
something to rush inside a routine whose job today was 4 NEW stories on a
fixed clock (auto-merge → Phase A → ChatGPT → Phase B all wait on this PR).
Doing it carelessly here would either quietly launder illustrative numbers
into "real" ones without a real source, or bolt on unsupported digits just
to clear the gate — both are exactly the "lowering the bar to post more"
move `scripts/review_proposals.py` is written to refuse.

**What would actually fix it**: a session with the time budget to (a) list
the 83 with `python3 -c "..."` (the snippet already in
`CLAUDE_ROUTINE_INSTRUCTIONS.md` Part 2), (b) for each `premise` failure,
either find a real supporting digit in that story's own data files and
patch the title/hook, or retire the story if none exists, and (c) for each
`data` failure, replace the `illustrative` source with a verified
`official`/`primary`/`secondary` citation (`scripts/refresh_data.py --check`
is the existing tool for exactly this) or retire the story. Until that
happens, `explainer.yml mode=schedule` will keep posting only whatever
that day's fresh batch contributes — the backlog does not clear itself,
and a green `done: N posted, 0 faults` log with N equal to the day's fresh
count is currently indistinguishable from a healthy queue.

## Story first, 2026-11-18: the playbook's §13, built for the illustrated explainer

Operator, 2026-11-17: *"our scripts suck ... ChatGPT made some thing about
how we should improve our scripts, and it's in the GitHub, so go find that
and do it."* The thing is `data_learning/STORY_FIRST_SCRIPT_PLAYBOOK.md`.

**Built** (`shared/story_brief.py`, `tests/test_story_first.py`):

- An IDEA BRIEF before any words (`pitch`, called by
  `story_forge._words_that_clear_the_bar`). A weak pitch is refused there.
- The premise floor no longer demands a digit. It asks for a CONCRETE
  premise: the title or hook names the story's subject or a number, and a
  vague one still fails. The adversarial judge's prompt says the same.
- Beat continuity: with a brain, ONE call judges every beat (does it prove
  the headline, and follow from the beat before). With no usable answer the
  old keyword floor still decides, and it still fails closed.
- `author_stories` lost "EXACTLY 4 segments / TWO sentences". The beat count
  comes from the registry's `min_beats`, capped at `MAX_BEATS`.
- The comment question is optional for the illustrated explainer
  (`story.question_of`: `""` means none).
- A blind §11 scorecard before the render, in `post_stories`:
  - It runs after the deterministic gate.
  - There is one brain call per wording, and the card is cached on the story.
  - Below the registry's `story_gate` bands, the story is a `story_hold`. The
    rewrite mailbox picks it up with the weakest criterion named, or marked to
    be re-conceived.
  - No judge answering adds nothing, and the log says so.
- An EARS / EYES / EVIDENCE sidecar per scored story, written to
  `state/story_sidecars/<slug>.json`.

**Calibration** (`scripts/calibrate_story_gate.py`, recorded in
`data_learning/story_gate_calibration.json`). The run scored the 10 most- and
10 least-watched posted illustrated stories, blind and shuffled:

| | Scores | Mean |
|---|---|---|
| Strong | 46-66 | 56.8 |
| Weak | 36-68 | 54.2 |

- AUC is 0.565, so the total barely separates strong from weak.
- The fatal flags did separate: 3 of the 10 weak stories, none of the 10 strong.
- The playbook's own 85/70 bands would have held all 20 stories, the strong
  ones included. The bands are therefore set on this judge's own scale:
  - `pass_at` is 46, the lowest strong score.
  - `rewrite_at` is 40.
- Re-run the calibration before moving either band.

**Where the operator's rulings beat the playbook:**

- The hook is a tabloid threat with no number in it (`hook_doctrine`). The
  playbook prefers an honest, measured opener.
- One number a beat (`narration.MAX_NUMBERS`). The playbook allows two.
- "The experts", not the agency name.

**Not done here:**

- The 3D shorts' comment-question rule lives on the unmerged
  `claude/data3d-video2` branch (`tests/test_data3d_story.py`). The 3D
  pipeline keeps its question. Only the illustrated explainer's question
  became optional.

## Two dark channels, 2026-11-20 (doctor triage): the well was dry and the source was refused

The doctor's backlog had nothing new (the ChatGPT reviewer has filed nothing
since 09-08), so the triage run read the channels instead. Both data
channels were dark, each for a cause no alarm named.

**Explainer, 0/4 on 11-19 across eight runs.** `state/explainer_runs.json`:
74 queued stories, every one held — 63 `editorial_hold` (34 on
non-official data, 41 the brain's premise judge calls vague, 7 whose
segments do not continue the headline), 7 `not_current` (readouts), 3
repeats, 1 `story_hold`. That is the gate working on an old queue. The
cause was upstream: **the story forge had kept no story since 2026-09-07**.
`state/forge_used.json` (`updated`, stamped only when a story is kept) said
so the whole time. With 66 WDI indicators used, the 32 on-doctrine
indicators that remained all failed its series filters (too few points,
flat, no spread), every posting run drew the same 32, printed
`forged 0 real-data stories (written)` and exited 0 — the workflow's
warning fires only on a non-zero exit. Ten weeks, ~200 green runs, a queue
that only shrank.

Fixed in the same change (`scripts/story_forge.py`,
`tests/test_the_forge_does_not_retry_a_dry_well.py`):

- the catalogue is read from four World Bank databases (`WB_SOURCES`: WDI,
  Health Nutrition and Population, Education, ESG), deduplicated, and a
  non-WDI indicator's data call carries `&source=`;
- an indicator whose series proved unusable is remembered (`unusable` in
  `state/forge_used.json`) and never drawn again; `updated` still means
  "the last day a story was kept";
- a run that writes nothing prints a GitHub warning, and an exhausted
  catalogue says that rather than "network?".

What the forge then writes still goes through the idea brief, the gate and
the blind scorecard unchanged. Whether the wider well yields stories the
brain's premise judge accepts is for the next runs to show — the
`forge_silent` alarm below will say if it does not.

**Baller Bro (trending), 0/5 on 11-18 and 11-19, five failed runs.** Every
Reddit route — the API, PullPush, the RSS feed — returned an HTTP error to
the runner, so `run_sports` found 0 posts and exited; `sports_report.json`
said `pool: 0` both days while the morning alarm blamed the Groq key. The
authenticated path (`media_funnel._reddit_token`, app-only OAuth) is built
and `sports.yml` passes both secrets, but they are empty. **Operator
action:** create a "script" app at reddit.com/prefs/apps and set the
repository secrets `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET`. The
`hot_clips` warnings now carry the HTTP status, so 429 (wait) and 403
(authenticate) are no longer the same word in the log.

**Two alarms, so neither is silent again** (`scripts/daily_alarm.py`,
`tests/test_daily_alarm.py`): `forge_silent` (critical, three days without a
kept story, from the forge's own heartbeat) and `sports_source_dead`
(critical, the day's `sports_report.json` with an empty pool, naming the
secrets). The `no_posts_*` they explain cite them.

**Also found and fixed:** `shared/story_brief.write_sidecar` writes
`state/story_sidecars/<slug>.json` for every scored story, and
`explainer.yml`'s persist step did not name the directory, so every sidecar
died with the runner while CLAUDE.md promised them. It is persisted now.

**Deliberately not done:** nothing in any gate moved. The queue's 74 held
stories stay held; the rewrite mailbox (142 open) is the path for them.

## The forge wrote anthologies, 2026-11-30 (doctor triage): one indicator, one story, judged like the run

**Found.** The explainer posted 0 on 11-27, 11-28 and 11-29 (two 3D-arm
shorts landed early on 11-30); eight posting runs a day each held every one
of ~82 queued stories (`state/explainer_runs.json`). Every credential was
green and the forge's heartbeat moved on 11-29, so supply was being written
— and held by construction. Run 46321419537's log, story by story:

* Every story the forge had written that week was held by the THESIS judge
  ("seg1 ('Crude death rate') shares no keyword with the headline", "seg2
  ('Military expenditure') does not continue the story"). The forge composed
  a story from a THEME's next three-to-five indicators, and glued thin
  themes' leftovers into a "mixed" one: `united-states-beats-everyone-on-
  military-expenditure` was secondary enrolment, military spending, fertility
  and old-age dependency. No brain can write a causal chain across that, and
  the forge's own gate never asked — it checked provenance and the premise
  and nothing else, so the data was spent before the run said no.
* Five stories carried deterministic template words (`words_by:
  deterministic`, written when no brain answered): title "Pol3 immunization
  Is 4.6x Higher Than In 1980", beats "1980: 31. 2023: 84 — 4.6 times
  higher". `shared/narration` holds a beat to one number, so each was held
  `not_current` on every run, and `retell` skipped them as gate-held. The
  health check failed the workflow red on exactly these five for 6+ runs.

**Fixed** (`scripts/story_forge.py`, `scripts/editorial_gate.py`,
`tests/test_the_forge_writes_one_story_not_an_anthology.py`, 16 of 17 fail
on the old code):

* **One indicator, one story.** `fetch_story` builds the beats from one
  indicator seen from several places — the world's trend, the five countries
  that lead, the leader's own climb, home (the viewer's yardstick), the five
  with the least — so every beat is about the headline's subject and the
  thesis judge has a chain to read. The "mixed" cross-theme story and the
  leftover bank are gone; an indicator with fewer views than `min_beats` is
  remembered as unusable; a held story strikes its one indicator once.
* **The forge's gate is the publish gate.** `_judge` runs
  `editorial_gate.pre_render_verdict` (data, premise, beats, thesis, pace,
  length) plus the narration rule (`not_current`) and the hook floor on the
  assembled story while its datasets are still in memory
  (`editorial_gate._seg_dataset` reads `_datasets` before disk), feeds every
  reason back to the brain for three drafts, and `_passes_editorial`
  confirms with the brain's verdict remembered (no second call). The verdict
  travels with the kept story as `editorial` (fingerprint + `JUDGED`), so the
  posting run honours it instead of asking both judges again.
* **No brain is no story.** `NoBrain` stops the run without a strike and
  says so (`::warning::`); `_fallback_words` is deleted and the forge never
  records `words_by: deterministic` again. The one-number filler `_say`
  speaks one number. `shared/authoring_brief.py` still reads the mark on
  stories already in the queue.

**Deliberately not done:** nothing in any gate moved; the five template
stories and the anthologies already in the queue stay held — the rewrite
mailbox cannot fix a thesis hold (same segments, same order), so they will
be retired from the queue by a later session once the forge has refilled it
with postable stories. The forge was not exercised against the live World
Bank from this sandbox (api.worldbank.org is refused here); the first
`story_forge.yml` run after merge is the proof.

## The well is ~230 indicators, 2026-12-02 (doctor triage): PR #788 rebased onto #789

**Found.** #789 merged on 12-01 (self-check = publish gate, three more
World Bank databases) and the next forge run still wrote nothing
(run 46706991120: the catalogues answered 5,710 new indicators, `themes
available: energy(2)`, one usable series, banked). Measured offline against
the live catalogue (WDI 1,498, Education 3,200 of 8,450, Gender 1,411 —
fetched through the compact `sources/<id>/series` endpoint; the sandbox
cannot reach `api.worldbank.org` directly):

| filter in `candidates()` | dropped |
|---|---|
| `_FAMILIES` prefix (DHS / PER / BAR / SABER / Findex survey tables) | 2,758 |
| name longer than 95 characters | 1,296 |
| `_BORING` (GNI, PPP, deflators, an index or a score) | 778 |
| topic over five words | 362 |
| no theme | 185 |
| gendered topic | 111 |
| comma left after `_speakable` | 27 |
| **pass** | **228** |

Of the 228 that pass, 122 were used, 77 unusable and 46 retired on
strikes: **3 left** (expected years of schooling, two cooking-fuel series).
The on-doctrine well is structurally about 230 indicators, and a story
that is three to five of them under one headline spends it at three to
five a story — so every widening since 11-21 (themes, families, three
databases) bought days, not weeks. Of what the name filters drop, only
~170 are not a gender / age-band / quintile / rural-urban split (107 over
five words — the GHG sector series, "Land area where elevation is below 5
meters", "Access to clean fuels and technologies for cooking"; 44 with no
theme; 14 over 95 characters; 3 with a comma — "International tourism,
number of arrivals"), so a smarter name filter is worth at most ~100
more indicators. The multiplier is the story shape.

**Fixed.** PR #788 (2026-11-30: one indicator is one story, judged by the
publish gate, `NoBrain` instead of template words) sat `dirty` against
#789 — both rewrote `_say`, `_words_that_clear_the_bar`, `compose` and
`_passes_editorial`. Rebased here, keeping #788's design over the
overlapping regions and #789's additions around it: `WB_SOURCES` with
Gender / Population / SDG and the per-catalogue count in the log,
`_phantom_used` (a used indicator that backs nothing goes back in the
well), `editorial_gate.remember` for the verdict that travels with the
story, the `HELD by the publish gate (<words_by>)` line. #789's
`_datasets_on_disk` tempdir is gone — #788's `editorial_gate._seg_dataset`
reads `_datasets` in memory, one mechanism. `tests/test_the_forge_writes_
what_posts.py` (from #789) now describes the one-indicator forge: the fake
World Bank answers any country's own series, the ranking has a real
spread, no brain is `NoBrain` (nothing banked, nothing struck), the
fallback-hook test went with the fallback, and the phantom test's
catalogue holds just the spent and the phantom indicator. All 27 forge
tests from both PRs pass together.

**Deliberately not done:** the well itself is not widened in this change —
with one indicator a story, the 3 available become 3 stories and the 122
"used" are spent on anthologies that mostly never posted. The next slice
is to let the BRAIN name the on-screen subject for the ~170 unsplit
indicators the name filters refuse (the catalogue says "Land area where
elevation is below 5 meters (% of total land area)"; a person says "Land
below 5 metres"), with the deterministic filters kept for what they are
good at (families, plumbing, splits), and to retire the held anthologies
from the queue so `_phantom_used` releases their indicators. Both are
recorded on doctor finding aaeb12de3ebd.

## The subject is the brain's word, 2026-12-02 (doctor triage, second slice)

**Found.** With one indicator a story (above), the three indicators the
name filters still had available become three stories and the well is dry
again. Of the ~5,750 catalogue indicators, 2,758 are survey tables
(`_FAMILIES`), 778 analyst plumbing (`_BORING`) and ~760 gender / age-band
/ quintile / rural-urban splits — rightly refused — but the rest of what
`candidates()` dropped was dropped for the SHAPE of its name: over five
words, over 95 characters, or a comma `_speakable` could not turn round.
Real subjects with analyst names: "Land area where elevation is below 5
meters", "Access to clean fuels and technologies for cooking", "Total
greenhouse gas emissions excluding LULUCF", "International tourism, number
of arrivals", "Proportion of seats held by women in national parliaments",
"Women who were first married by age 18". The forge's rule has always been
that the brain writes the words and the source supplies the numbers; the
on-screen subject of a measurement is a word.

**Fixed** (`scripts/story_forge.py`, `tests/test_the_brain_names_the_subject.py`,
12 tests): a name that does not speak for itself goes to `subject_names`
— one brain call a run for up to `NAME_BATCH` (40) names, the headless CLI
first and the API chain after, like the writer — and the brain's subject
becomes the spec's `topic` (the dataset title, the on-screen label, the
writer's brief); the unit stays the catalogue's. `clean_subject` refuses
an answer over `rewrite_mailbox.MAX_TOPIC_WORDS`, with a comma, colon or
code, or sharing no word with the catalogue name (the number is the
source's, so the subject has to be the source's measurement). What the
brain said is remembered by catalogue name in `state/forge_subjects.json`
(persisted by `story_forge.yml` and `explainer.yml`): a refusal too, so a
name is asked about once; an answer the brain skipped or that was not a
subject is asked again; no brain at all remembers nothing and says the
names wait. A sub-split is refused before any brain sees it: `_SPLIT` on
the topic (female / male / both sexes / an age band / Q1-5 / rural / urban
/ bounds / resident) and `_band_split` on the unit (an age band other than
the standard bases 15-49, 15-64, 15+ …).

Measured against the same catalogue with the current `forge_used.json`:
**197 names would reach the brain** — society 69, population 24, energy
23, climate 21, health 18, learning 16, water 10, travel 7, food 4, work
3, nature 2 — beside the 3 speakable ones left. The brain will refuse some
(the "decision maker about …: mainly husband" category splits); every one
it names is a one-indicator story the well did not have.

**Deliberately not done:** no gate moved; the brain's subject still has to
carry a story through the publish gate like any other. The held
anthologies in the queue are still not retired (their indicators stay
"used" until a session does that).
