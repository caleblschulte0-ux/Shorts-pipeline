# One 3D explainer per day

Pilot target is one new, eligible short each day. Give production a three-hour budget from an approved script to a downloadable native 1080×1920 MP4 at 30 fps. Track publish confirmation separately from video delivery.

## What the runs showed

| Evidence | Finding |
| --- | --- |
| [Lava production notes](https://github.com/caleblschulte0-ux/Shorts-pipeline/blob/2eddf84246282a6c0be0ab80687ae87420811c10/tools/data3d/daily/README.md) and [shot-by-shot logs](https://github.com/caleblschulte0-ux/Shorts-pipeline/blob/2eddf84246282a6c0be0ab80687ae87420811c10/tools/data3d/stories/lava/judge_rounds.md) | The original episode spent about 90 hours without a cut. The draft branch now has a separate deadline render workflow. |
| [Strict render 46189542357](https://github.com/caleblschulte0-ux/Shorts-pipeline/actions/runs/46189542357) | 7h24m overall. The longest proof job alone took 2h52m before the final render could start. |
| [Deadline render 46160832172](https://github.com/caleblschulte0-ux/Shorts-pipeline/actions/runs/46160832172) and [46176064290](https://github.com/caleblschulte0-ux/Shorts-pipeline/actions/runs/46176064290) | Both attempts lost assembly after three frame jobs failed completeness checks. |
| [Deadline render 46238824554](https://github.com/caleblschulte0-ux/Shorts-pipeline/actions/runs/46238824554) and [Hailstone cut](https://github.com/caleblschulte0-ux/Shorts-pipeline/blob/preview-renders/data3d/hailstone/render.json) | 2h05m overall. The output is a 28.13s, native 30 fps MP4 with audio. Its preview score was 65 and the reviewer held it. |
| [Space Junk review](https://github.com/caleblschulte0-ux/Shorts-pipeline/blob/preview-renders/data3d/spacejunk/showrunner_preview.json) | 57. Several beats leave Data reacting beside the event, and the closing image fails to finish the story visually. |

Hailstone's reviewer said the can was absent in the scale-comparison beat. The actual crop has Data holding a black-and-green can and the stone together during that shot. The review was using evenly spaced images labeled `midN`; one such sample landed just before the comparison shot. Timed samples anchor reviews to the correct shot. The reviewed cut's payoff still lacks a readable measurement. The subsequent [Hailstone revision](https://github.com/caleblschulte0-ux/Shorts-pipeline/commit/c19e8c67ed4149ffafe0b135a818b176fc2f0956) stages the can and stone together with a phone and marks the estimate in the closing shot. Verify those beats against the next cut. NOAA's account provides the actual [measurement basis](https://www.ncei.noaa.gov/news/new-texas-hailstone-record-confirmed-noaa-and-partners).

The audit referenced in `store/director.py` is named `data-3d-audit-world-acts` in Claude's memory. This repository snapshot contains the daily writeup and judge logs. Its stand-alone memory entry, and the statistic about 280 verdicts, were unavailable for independent verification.

## Daily kickoff

Use Google Cloud Scheduler with an authenticated Cloud Run dispatcher as the candidate for the production clock. GitHub Actions can execute the render initially through an explicit workflow dispatch. GitHub documents that its scheduled runs can be delayed or dropped during heavy load. The render workflow currently starts through a branch trigger file; the default-branch dispatch entry point must be built and tested first. [GitHub scheduling behavior](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows) · [Cloud Scheduler delivery](https://docs.cloud.google.com/scheduler/docs/overview)

1. Run at 6:15 a.m. America/Chicago for the pilot, matching the existing producer's time. The dispatcher records a durable intent keyed by channel and production date and assigns a unique request ID. It uses a short-lived GitHub App installation token scoped to this repo with Actions write permission. Use the explicit dispatch response to record the run ID and link. [Workflow dispatch API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)
2. Recover by production date. Repeated scheduler calls share the same claim. If a dispatch response is lost, reconcile against GitHub using the request ID before issuing another dispatch. The worker also checks the claim before starting a render. A separate reconciliation call 15 minutes later checks for a queued or running job and reports the failure stage if there is no confirmed start. The scheduler returns after recording the handoff; the render runs independently.
3. Test a duplicate delivery, an intentionally missed kickoff, a lost dispatch response and a queued worker before the pilot. Each production date should have one effective render and a traceable final state. Escalate runner queue delays when the dispatch succeeded. If runner reliability misses the pilot target, move rendering to a dedicated worker behind the same dispatcher.

The existing Shorts Daily Producer runs in regular ChatGPT and has an exchange-specific scope. Keep that task on its existing contract. A regular ChatGPT task can report the daily receipt, if desired. Kickoff, recovery and rendering have no Work Mode dependency.

## Production stages and budgets

| Stage | What runs unattended | Budget and exit |
| --- | --- | --- |
| Prepare | A daily kickoff from outside GitHub claims one Central Time production date and selects a sourced, deduplicated story from a small queue. Produce a script with a visibly testable action and consequence for each beat. Use prebuilt 3D sets, the current Data rig, and a small library of proven verbs and prop placements. Commit or persist the story spec and pin its revision. | 20 minutes. If the new script has no visually achievable payoff, take the next distinct story from the queue. |
| Voice and proof | Voice the script once. Validate the narration identity and use its timings throughout. Use the new `data3d_look.yml` stills review as the starting point. Put shots on separate workers if the proof time exceeds budget. Run one visual review with the expected evidence for each beat, then allow one repair to a named shot. | 20 minutes. Simplify the failed action before full render. Record the proof, evidence and revision. |
| Render and assemble | Run the deadline workflow with pinned asset and story revisions. Retain successful frame shards and rerun failed shards once. Deliver the MP4 and metadata as soon as assembly finishes. | 130 minutes initially. Track queue delay, work minutes, tail shard and missing frame ranges. Reuse cached shots when possible. Run full-shot advisory measurements once per new shot, on its first shard, instead of repeating the same geometry checks on each worker. |
| Review | Check frame sequence, codec, audio, motion and output hash. Review the finished cut using actual narration windows. Store the verdict against the MP4 hash. A hold creates one evidenced repair item or selects a different, previously approved cut. | 10 minutes for QA and a verdict. A failed judge call retries once with the existing fallback. A held cut remains downloadable. |

Start with Hailstone and two distinct queued stories. Replay Hailstone's current MP4 against the timed review first. Then produce three consecutive new dry-run MP4s that finish within budget and receive an unattended pass. Compare the current CPU configuration, lower adaptive samples at full resolution, and a GPU Cycles worker on the same exterior and interior shots. Record frame time and cost alongside silhouette edges, noise, contacts and motion. Keep the current settings until a faster option preserves the approved look.

## Release

Build a checksummed package from the exact successful run, with an MP4, thumbnail, metadata, source URLs and the narration windows. Have a dry-run consumer verify the receipt and check the existing channel claim ledger. Pass the same narration windows to the upload gate as to preview review, and wire a default-branch dispatcher to the existing YouTube spacing and claim logic. It should claim by story slug before upload and persist the video ID before success. A claimed upload whose response was lost must be reconciled with YouTube before retrying. Count the day as posted when the platform confirms public visibility. Keep a small reserve of eligible, unpublished cuts for a missed production day.

Enable automatic YouTube publishing once the dry runs meet the acceptance criteria. Check TikTok separately against its current audit status and Direct Post consent requirements. Keep a distinct per-platform receipt, including scheduled, public, held, and failed states.
