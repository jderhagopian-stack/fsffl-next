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
