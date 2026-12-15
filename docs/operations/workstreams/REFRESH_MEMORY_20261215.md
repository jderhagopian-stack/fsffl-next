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
