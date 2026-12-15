# December 15 — Refresh Intelligence memory incident

Base: deployed main `6502f8923cd43980e77ee908d720a22a66f31a88`.
Keep this correction independent of the rookie draft settlement PR.

Two manual refresh jobs crossed the hosted 512 MiB service limit and the
service restarted. Forecast, Simulation and market Value completed; the
last stage visible on both attempts was repeated Current Intrinsic
compatibility resolution. The previous publication restored after restart.
The final allocation is unknown; the first application's process high-water
was about 511.6 MiB and Forecast comparison alone peaked about 488 MiB in the
second run. Provider-source fallback is a separate diagnostic, not this fix.

The reconciliation worker checks the lifecycle until the Intrinsic build ends.
Previously each wait iteration used request() which re-resolved governed
Forecast dependencies, rebuilding transient data while the Intrinsic worker
was active. An admitted waiter now observes only the exact existing attempt.
It still checks execution ownership, epoch, State and attempt identity, and
applies the same soft and hard budgets. It does not start a replacement or
restore any artifact from the polling loop. New requests still resolve fresh
authority; no model, fallback policy, storage, publication or hosting changes.

A blocked-worker regression fails on the original code (second fingerprint
resolution) and passes on the candidate (one resolution over three polls).
Ownership change, clear-user, same-key replacement and watchdog are covered.

Before live promotion, run the stable-head full suite and replay a full
representative refresh with overlapping status and product reads on a
512 MiB cap, including changed State and no-op reuse. Capture high-water
memory, the existing ~410 MiB operating margin, phase durations, one
coherent publication, and identical approved forecast/valuation outputs on
identical inputs. Verify that failed or superseded work preserves the previous
publication. A unit regression is not a full-scale memory acceptance result.
Do not start additional live refreshes or change the plan to test this branch.

Local validation: 220 focused tests passed. The HTTP harness also completed
changed-State, restart-resume, and separate manual refresh with concurrent
status/product reads through the real Intrinsic waiter and existing work lane.
Fixture process peak RSS: 190,181,376 bytes. This fixture substitutes small
Forecast/Simulation/Value inputs; its peak is not representative of FSFFL.

### Follow-up: release overlapping transport objects

The initial polling correction preserved all 320 Current and Career estimates
on saved 12-team input but barely changed the peak in that isolated valuation
replay. Further inspection found two unnecessary owners. Season Comparison
only needs the fallback scored rows, not the raw and typed evidence graph,
before loading the frozen baseline and invoking its builder. Career only
needs the validated typed prior contract and its small source receipt before
it reads the legacy coverage archive. Release those graphs before the next
allocation while preserving every authority and value check.

Both lifetime regressions fail on the previous revision and pass with the
follow-up. The 200-test focused selection passed. In three paired fresh-
process checks using byte-verified saved payloads, Season Comparison passed
the same 662 fallback rows and the controlled allocation probe's median
process peak fell about 10 MiB. Career returned identical decoded values and
the paired archive-read probe's median process peak fell about 3 MiB. These
phase measurements are separate, not additive, and are not a full refresh
or cgroup acceptance result. Keep the full isolated cap gate; record
container-level memory.peak/memory.events, not just process RSS.

### Private-beta trial after #691

The authorized single trial on `4f52d977dc8e1c99e651c1f7c927db36e1f8d392`
completed Forecast, Simulation and market Value. Career preflight overlapped
multiple Current compatibility checks. The app reported a roughly 534 MiB
process high-water; its guard stopped the attempt at
`career-before-contract-serialization`, before a new publication. No Render
restart was observed and the previously served generation was not replaced.
No extra instance was provisioned. This is still a failed refresh, not a
reason to weaken the guard or change a forecast.

For an admitted build with an already-selected annual Forecast, the Career
loader now derives its distinct freshness and durable identities using one
Current dependency resolution. It passes those existing identifiers through
lookup, verification and persistence. There is no cross-attempt cache. The
archive wrapper is dropped after its accepted rows are copied and before
release checks. Legacy/non-working reads, model logic, and publication
ownership are unchanged. The bounded rebase regression records four resolver
calls before this correction and one afterward, with identical fresh and
durable identifiers, a rejected rebase leaving the previous record intact,
and the next admitted attempt computing a fresh identity. The regression
tests that loader boundary, not the whole refresh or aggregate peak memory.

## December 15 follow-up · Refresh through restart

**Hold deployment.** The patch eliminates reproducible duplicate work. Even
the deployed code stayed below the cap on these isolated fixtures. They
cannot establish that the failing hosted workload will fit.

* GitHub main and the Render private beta both resolved to #691,
  `4f52d977dc8e1c99e651c1f7c927db36e1f8d392`. The live deploy was
  `dep-dcgk7mgn74is73f354hg` at 13:44 UTC. This supersedes the older
  release entry in Current Operations.
* Read-only persistence metadata for the Dec 15 attempt shows a rejection
  for changed player identity or NFL team mapping, fresh Forecast acquisition,
  in-season Season Comparison and a newer Current artifact. The presentation
  manifest still points to the earlier publication. That real change differs
  from the timestamp-only defect below. An unpromoted Current row cannot
  establish a new successful publication.
* [PR #692](https://github.com/jderhagopian-stack/fsffl-next/pull/692)
  on `fix/refresh-career-preflight-20261215` continues
  `c25318bf98a9876b2ff3eb94ed385a743b46b388` directly. The follow-up
  executable head is `110e39403654116b0291880b9aa9569a3014dbb1`.
  No #690 changes, hosted refresh, migration, deployment or model release.

### Execution and ownership

| Entry or stage | Admission and reuse | Resident data and handoff |
| --- | --- | --- |
| Saved session | `mobile_safari_recovery.js` reads context, asks `hosted_connect.py` for background freshness and checks context again. A saved cursor and Sleeper probe compare league, rosters, users, picks, NFL week and recent matchups. It can report changes or join an active job. Unknown freshness keeps the session usable. | Only cursor and probe evidence are needed to signal stale. The browser does not originate full acquisition on that signal. Old corrections and global player status can escape this bounded probe. |
| Explicit background sync | The separate background refresh POST checks the cursor and probe again. A recent match reuses State and can reconcile missing work. A miss, error or due full sync takes the authoritative path. | The probe and a full acquisition can read overlapping provider inputs. No probe payload is promoted into complete State. Ownership and generation are rechecked before activation. |
| Manual tap | `forecast_refresh.js` → `POST /api/intelligence/jobs` in `webapp.py`. Join active sync, coalesce or serialize stronger intent, otherwise acquire full Sleeper State with account rules. Compare material facts against the active league inside its lifecycle lock. | A complete matching generation with no pending seed stays live, including its original timestamps, values and source identities. Optional missing presentation/Career can retry. On change, retain the serving generation while the working State owns replacement work. Behavioral preparation can run on State change. |
| Forecast | `persistent_runtime.py` and `persistence/session.py` read one exact candidate. Check scoring supplement eligibility separately from raw source sufficiency. On a miss try last good and bounded history, rescore compatible raw observations or acquire fresh for incompatible inputs. | One decode for both decisions. The replay decision is recorded. Keep the accepted evidence, scored rows and uncertainty. The temporary prior transport can go. No second Market read for a discarded bundle. |
| Season Comparison and Simulation | Reject stale forward evidence. Prepare actuals plus ROS in season, final actuals on completion. Require the existing uncertainty and authority gates. Reuse only compatible State, Forecast, views and RNG identity. | Working evidence and Simulation results stay resident. Only scored fallback rows are needed while loading the comparison baseline. Missing authority remains unavailable. |
| Market Value | Reuse the working exact-State result, otherwise invoke the existing loader once under the heavy work coordinator. | The typed result stays with the bundle. Publish governed market history only at the publication boundary. |
| Current | `persistent_webapp.py` pins one approved annual selection. Current uses its established Year 1 authority and that selection's Y2/Y3. Verify the artifact or build in the owned lane. | The selection, native support and Current result are live. The waiter drops its record. Only the completed Current input key crosses on a private copy of the working context. |
| Career | #692 retains separate fresh and storage identities. Consume the completed Current result only under the same user, league, State, managed team, Forecast and annual selection. Validate the prior publication for later years. Legacy reads still resolve independently. | Copy governed contributions, omit a discarded full dump of prior estimates, drop the archive wrapper and release Current owners before the unchanged serialization guard. Coordinator retains a weak handle and player summary. No cross-job receipt cache. |
| Publication | Under the publication lock, recheck ownership, checkpoint the working bundle without advancing the pointer, compose presentation, commit the exact manifest then pointer and swap in memory. | A matching prior team manifest and durable pointer need only fallback State protection. Bootstrap and team-change paths retain their guards. Reuse already-written Forecast, Simulation and Market keys only for the same live objects and State with compatible key versions. Bounded weak references do not own payloads. State snapshots, supplements when applicable and last-good metadata keep their existing responsibilities. |
| Polls and pages | Jobs/current joins existing work and can resume interrupted work. Readiness consumes producer records. Presentation reads may check persisted manifest identity. A supplied resolved payload avoids repeat discovery. | Ordinary reads retain the previous generation during a build. The heavy lane prevents opportunistic restoration of a released Current graph during competing work. |
| Cold startup | `_run_lightweight_startup_restore` reads the saved pointer, exact State or fallback, generation and named artifacts. Annual restore registers the bound Current and Career. Older sessions have compatibility reads. | The last published bundle and bounded ownership records are installed. Missing bound annual data fails closed. A deployment alone does not schedule a rebuild. Explicitly enabled, eligible same-State annual cutover, presentation repair and interrupted-job recovery are separate paths. |

### Before and after

The false rebuild reproduced on both starting revisions. Sleeper sets two
timestamps on Max PF at capture. Only those nested timestamps are now omitted
from the material comparison. The exact State hash is untouched. Totals,
provider and source revision still count, as do corrections to the winners
bracket and rookie inventory window. The corrected fixture changes Max PF,
replays raw evidence and publishes exactly once. A later forced failure
after checkpoint leaves that generation authoritative across restart.

Three fresh processes per revision per workload in isolated Python 3.12
containers with networking disabled, 512 MiB memory and swap total,
`memory.max=536870912`. Every run reported zero max, OOM and kill events.
Metrics are medians unless marked maximum. Cgroup charges and process RSS
account for shared file pages differently. Each is measured separately.
Timings include scheduling noise. The separate phases cannot be added to
estimate aggregate hosted peak.

**Annual valuation replay.** The sanitized frozen 335-player numeric
reference from Stable generated the prior Career contract outside the timed
run. Synthetic 12-team State, 216 roster slots, 1,675 typed raw observations,
335 scored observations and 670 Y2/Y3 rows exercised the hosted reconciliation
functions, coordinators, persisted Current restore, prior Career rebase,
guard and serialization. The test supplied a selected annual contract,
fixture Year 1 decoder, prior archive reader and counting persistence double.
It did not fit Current, evaluate native support arrays or run provider I/O.
All nine sorted Career payloads including the three dependency keys hashed to
`ac34012bbc56e10c2d66edb7b626e8a14dd74178933d707435718e860f839966`.

| Measurement | #691 | Original #692 | Follow-up |
| --- | ---: | ---: | ---: |
| Through Current, cumulative ms / process peak MiB | 347 / 207.1 | 400 / 207.0 | 470 / 207.2 |
| To archive request, cumulative ms / process peak MiB | 888 / 211.8 | 748 / 211.5 | 540 / 207.2 |
| To guard entry, cumulative ms / process peak MiB | 1124 / 233.6 | 1068 / 231.8 | 678 / 225.9 |
| Current RSS entering guard → after reclaim, MiB | 217.9 → 216.9 | 218.0 → 217.9 | 226.2 → 214.3 |
| Through persistence and final dependency, ms / process peak MiB | 1542 / 233.6 | 1398 / 231.8 | 897 / 225.9 |
| Cgroup peak MiB, median / max | 199.3 / 199.4 | 197.3 / 197.7 | 191.5 / 191.8 |
| Current compatibility checks / Year 1 loader calls | 9 / 10 | 6 / 7 | 2 / 2 |

Current used one artifact read and two compatibility resolutions through
admission and restore on all revisions. Career used two artifact reads
(canonical and migration miss), one prior archive load and one write.
The additional Year 1 invocations were resolver work. Hosted baseline
read-through and rescoring mean these cannot be counted as SQL requests.
RSS just before reclaim increased, while the post-reclaim change was only
a few MiB. This is limited evidence of headroom at the failing boundary.

**HTTP workflow.** TestClient, two-team typed State, pass-yard replay,
500 Simulation draws, controlled Market, Intrinsic and presentation, and
in-memory persistence. The table gives elapsed ms, cumulative process high
water in MiB and counted persistence API reads/writes by phase. It excludes
fixture seeding. These are application operations, not physical SQL or
provider requests. Job completion includes up to 10 ms polling quantization.

| Phase | #691 | Original #692 | Follow-up |
| --- | ---: | ---: | ---: |
| Initial cold restore | 4.7 / 191.0 / 8:1 | 4.0 / 191.1 / 8:1 | 4.0 / 191.1 / 8:1 |
| Unchanged tap, total | 72.9 / 194.4 / 7:29 | 86.2 / 194.2 / 7:29 | 26.1 / 192.0 / 0:0 |
| Correction, sync and raw replay | 8.1 / 194.6 / 6:1 | 11.7 / 195.1 / 6:1 | 9.2 / 192.8 / 4:1 |
| Simulation | 18.4 / 195.9 / 0:0 | 17.5 / 195.4 / 0:0 | 9.9 / 192.8 / 0:0 |
| Market handoff | 0.9 / 195.9 / 0:0 | 1.6 / 195.5 / 0:0 | 0.7 / 192.8 / 0:0 |
| Intrinsic stub through checkpoint | 6.6 / 195.9 / 1:17 | 12.9 / 196.3 / 1:17 | 8.7 / 193.8 / 2:7 |
| Promote and commit | 13.2 / 198.7 / 0:11 | 14.6 / 199.3 / 0:11 | 12.8 / 194.1 / 0:8 |
| Correction total including tap | 79.0 / 198.7 / 7:29 | 72.9 / 199.3 / 7:29 | 45.2 / 194.1 / 6:16 |
| Interrupted attempt, total | 40.3 / 199.6 / 7:18 | 38.7 / 200.0 / 7:18 | 73.4 / 196.0 / 6:8 |
| Cold restore after interruption | 8.1 / 199.6 / 11:1 | 4.5 / 200.0 / 11:1 | 25.9 / 199.6 / 11:1 |
| Cgroup peak MiB, median / max | 164.2 / 165.1 | 164.3 / 164.8 | 165.5 / 165.7 |

The extra checkpoint read validates the pointer. Cold restore still writes
league fallback metadata. Restart and interruption were slower in these small
runs. No general latency or HTTP memory improvement is inferred. The
unchanged case still performs one explicit full State acquisition. Hosted
session, history, seed, presentation, provider and optional recovery work can
add reads and writes outside this fixture.

### Tests and release gate

422 focused tests passed, including saved-session freshness, overlap,
restart, supplements, actuals + ROS, qualified Y2/Y3, guard rejection and
publication. The earlier broader 398-test run included the full frozen
Career tests before the final persistence edits. Counts overlap.
The separate capped run of `test_browser_memory_acceptance.py` and
`test_refresh_publication_workflow.py` passed all three tests with
184.2 MiB aggregate peak and no OOM events. The HTTP tests hold a worker
while status and product reads overlap, verify the original serving
identity, count artifact writes and reload after a forced failure.
See #692 for the final documentation head and GitHub gate results.

The remaining acceptance test needs the complete resident publication,
fresh acquisition, full native evidence, Simulation, Market, Current,
prior archive, Career serialization, presentation, concurrent reads and
cold restore in the same service-sized process. Run only in an approved
isolated replay or a separately authorized hosted trial. No live trial was
authorized here. If that still fails, attribute retained graphs at the guard
before considering a larger change to lifetime or storage. Keep the existing
memory ceiling and publication fencing.
