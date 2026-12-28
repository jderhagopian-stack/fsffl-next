# One selected Years 2–3 forecast for the private beta
**Dec 9, 2026 — active. Draft research/implementation bridge; not authorized as a live valuation result.**

Management directed that the new 2027/2028 forecast be used consistently across the site, including Intrinsic. This supersedes the prior display-only scope for this new workstream. Do not retune the hybrid, change Y1/ROS, rewrite Y4+ or historical reports, or substitute a market estimate. Use the existing FSFFL-owned licensed/private raw-input decisions; no new source, license, cost, or unattended ingestion is implied.

## Current boundary and first result

Base: main 647de25e16a9017ac0884a5601780da52501b478, with the qualified annual forecast already live in the existing private beta. The active owned state had identical 3-Year Intrinsic indices before and after the annual switch. Player Intelligence/Compare, Franchise annual points and Trade Evaluate annual points read the saved qualified model separately; the frozen Shapley builder, expanded Career and downstream rankings/decision reads still use incumbent forecasts for valuation. A caller change alone is unsafe: the released contract carries the modeled mean and quantiles, while the existing legacy calendar requires six named discrete states. Quantiles cannot uniquely recover the productive-role probabilities; do not fabricate six states or substitute the mean.

This draft adds a non-production numerical bridge. It keeps the qualified mixture's real inactive mass and every point from its three 81-node role distributions, with the existing positive-season residual applied exactly once. A bounded tail lookup computes the expected marginal gain over the same Shapley coalition baseline, rather than scoring all 244 outcomes on every permutation. The untouched callers continue through the existing legacy path. On the retained Week 13 research replay, all 412 modeled player-years reproduced their raw expected mean (maximum error 3.98e-13) and 13,596 weighted replacement calculations matched direct node integration (maximum error 4.69e-13). This does not prove current hosted promotion or a full valuation replay. Focused automated tests including legacy Shapley and the forecast-sidecar routes passed locally (37 tests).

## Required next stage, before publication

- Pin an approved exact owner/league/state/scoring/season fingerprint for the qualified workload already sealed in the private beta. Reconstruct the authenticated saved contract's native support from the retained qualified input, not a new external fetch and not from chart quantiles.
- Establish a single Forecast-owned snapshot selector. Every live Y2/Y3 consumer must get identical player/horizon rows and authority, including any explicit unavailable rows. A changed State must verify the published annual source or its qualified successor; never use an incumbent fallback for a player or consumer. No independent reader-side fitting or provider calls.
- Resolve selection before the first valuation compatibility/restore pass. Thread evidence identity through eligible Current/Shapley and expanded Career composition, persistence, hashes, promotion and cold restore. Keep the historical frozen reference and index ruler explicitly separate from live player inputs; keep Y1 and Y4+ components unchanged. Audit all reader surfaces, including league positional/asset values, Franchise and Dynasty Outlook, Players, Trade Evaluate and Trade Discover/Search where these derive from Y2/Y3. Preserve ownership and private beta scope.
- On matched real data with Y1/rules/roster/Y4+ pinned, compare eligible coverage and player-level 3-Year/Career Intrinsic, optimal legal lineups, league outlook, and representative trade recommendations under the current policy and qualified hybrid. Reject stale caches; assert identical source version per player/year across consumers. Recheck foreground no-reacquisition, fallback, missing identity, exact cold restore and resource budget. Do not enable a half-migrated live generation or silently reinterpret ranks/through-time baselines.

## Forecast and valuation release protocol

- Treat a charts-only switch as a preview. Name affected consumers still on the prior source; do not call the full rollout live.
- Test the actual private league before cutover. Compare, Intrinsic, Dynasty and both trade flows must agree on the source and every explicitly unavailable row. Include cold-start and legal lineup coverage, with Y1/ROS and Y4+ as controls.
- Prepare every artifact before switching the live publication pointer. Complete exact-commit CI and review; record the rollback target. Verify the running beta and product evidence after the cutover. Do not ask the owner to refresh unless required.

## Reader lifecycle checkpoint

The warm-release Current reader must reconstruct only the manifest-pinned durable artifact if Career released the strong reference. The Atlas cohort-only reader remains memory-only, including when the shared path is off. Successful annual displays reuse a two-entry cache keyed by owner, league, team, State, generation, and verified manifest fingerprint; absence is never cached. Tested the expired weak-reference handoff, supersession mid-restore, and generation-bound annual cache. Held for the previously defined real-league/hosted acceptance; this is not live. At 9735a90, Stable and ordinary CI succeeded. The separate frozen oracle job failed at GitHub artifact 10318004415 (404) before the parity comparison; a frozen artifact availability failure is not accuracy evidence or permission to replace the oracle.

## Canonical policy, Dec 10

Management confirmed that the predecessor Y2/Y3 must be inactive for every consumer. A missing canonical player-year is unavailable, never zero or a predecessor estimate. All consumer-facing economics depend on the single canonical published version and must regenerate automatically; do not ship per-surface model switches. Y1/ROS and later-year Forecast policies stay out of the release. A draft default cannot be activated until real installed consumer paths and durable restore prove they agree; ordinary CI alone is not deployment evidence.

Strict selector and Current source entry no longer require calling the predecessor. On the saved owner league, 206 of 215 active supported roster subjects have a modeled pair. Five teams have full roster coverage without the predecessor, compared with nine in the prior fallback rehearsal. A fully roster-complete lineup return is not applicable to the other teams; explain missing coverage without fabricating points. The pre-change two-team rehearsal does not verify this new policy. Keep staging isolated and preserve the live app until the whole canonical switch can be verified.

### Independent release and refresh criterion

Switch the forecast once, after every dependent calculation is prepared against the
same version. A successful charts preview is not a model rollout. Preserve one
complete prior publication until that switch, rather than exposing mixed versions.
An ordinary roster/weekly refresh keeps its own clock: it may reuse the same
verified dated annual source, with unchanged outlook and exact scoring, without
requiring a new 2027–28 model run or activating the old model. Preserve Y4+
components independently. Verify successive State refreshes, durable restart and
a same-version read across channels before marking the model live. Keep the
predecessor only for explicit coherent rollback. Launch flags admit a new
cutover; they cannot turn off a published authority for reads or for the next
scored State. The final promotion fence checks the served same-league pointer
even while its own builders are reading an unpublished State.

### Review regressions

Keep every already-valued roster player for whom the canonical annual pair and
approved later components exist. Build the same full Current game using preserved
preseason evidence plus only the governed expanded Year-1 rows where needed.
Do not invoke P0 for old Y2/Y3 or replace the already-approved later inputs.
An acquisition failure must not publish a thinner version. Reuse expanded Year-1
evidence on the same State across managed teams. Team-specific presentation must
still invalidate on selection, but the next owned reconciliation may recover the
already-published league Forecast using its exact source team's verified manifest.


## Live release and coverage correction, Dec 10
PR #678 is live at `621b66d1cce7f2a850da85bb43738e3a255a0f0a`. The verified private-beta publication had one Y2/Y3 model, 206 paired players, matching Current and Career dependencies, and unchanged current-season and simulation inputs.

The launch inputs inherited a research filter for the active fantasy roster. It excluded all 22 fantasy IR and 18 taxi players in the beta league, regardless of NFL evidence. The [Forecast authority rule](../../architecture/authority-boundaries.md#player-forecast-eligibility) supersedes that restriction. Repair intake using the same model and qualified sources: evaluate supported NFL players independently of fantasy ownership, show coverage for active, IR, taxi and unrostered players, and test that fantasy assignment alone cannot change a player forecast. Leave lineup eligibility separate. Document genuine sparse-history gaps and require a qualified path before filling them. This documents the rule and the known gap; it does not change the live coverage.

## December 27 · Recovering annual coverage

Leave #705 in draft. Correct the qualified successor path and investigate the inputs missing from annual Forecast and both Intrinsic horizons. Preserve the one published authority, frozen anchors, source qualification, and legal lineup rules. Recover a trade's starter-point change only where the unknowns provably cannot affect that change. Keep unknown totals unavailable. No model changes, new feeds, hosted refresh, publication or deployment.

[Draft #706](https://github.com/jderhagopian-stack/fsffl-next/pull/706) on `fix/annual-forecast-recovery`, code commit `701f18cdfa331d367c44c87de58a9f745df1f384` from `268ca64145b825965864242c39ca1413230cd332`.

### Successor and trade evidence

A published expansion used to end selection before an operator could present another qualified source. Selection now verifies the served fingerprint before admitting a successor scoped to that owner, league, rules, exact State, completed week and parent. A same-week addition keeps every prior workload. A later week supplies a fresh full capture and independent final-game evidence, retaining every frozen identity and anchor. Missing players, changed positions, regressed weeks or an incomplete native pair stop admission. Store a single normalized delta relative to the original intake in the existing private locator. Restore needs two reads regardless of how many updates have occurred. No recursive replay, new provider, storage system, public endpoint or background job. No new automatic weekly ingestion. Publication logs include only counts and week coordinates for this diagnostic.

Use the existing private operator intake with the fully approved ledgers, weekly release, official finals and source decision. For an already expanded publication, add `--successor-from <original-intake-payload.json> <served-locator-payload.json> --validate-only`. Both files are private, read-only payloads selected by the verified publication. Supply the exact served forecast fingerprint and new State through the decision's capsule scope. Only after independent source approval can the operator use `--emit-capsule-dir` in a private non-repository directory. The successor path cannot perform a direct hosted write. Normal refresh without a successor retains the dated forecast. Keep the original release available for rollback.

Trade Evaluation can show a change with unknown totals only when the same eligible unknowns remain, both sides can fill every required slot, and the best score difference is identical for every feasible set of slots occupied by unknowns. Their points then cancel for each assignment and also after maximization. Reuse the existing bounded optimizer's partial scores. Withhold ambiguous changes. No guessed scores, reserve eligibility changes, new simulations, model, pricing, ranking or decision changes.

Local checks before Cloud disconnected included 50 passing focused tests, a private Python 3.12 replay matching every published annual mean and fingerprint, and isolated bilateral trades. All existing complete changes matched. Some gaps remained sensitive to missing forecasts. The sampled read grew from 26 to 66 ms on average. Chromium emulation had no overflow at 320, 390, 430 and 1280 px. No physical phone or hosted workflow check. Python 3.11 replay differed at floating point precision and did not reproduce the persisted fingerprint. Preserve strict equality and use the matching runtime for release qualification.

The final branch was reconstructed via GitHub, including the offline intake and aggregate counts. Recheck all focused tests on the exact head. No approved later-week issue has been published. The NFL scoreboard and Sleeper catalog were inaccessible here. No use of unverified stats as finals, unmatched identities, substitute annual priors or earlier incompatible Career snapshots. The qualified later-year evidence and annual intake gaps remain open. Inspect the existing source rights ledger before a new issue. The actual workload and points transformation uses nflverse / nflfastR, CC BY 4.0, with FSFFL's own forecasts. No private files belong in Git.

## December 28 · Release prerequisites

The owner requires closing 23 unpaired roster forecasts, two additional Intrinsic gaps and the completed-week lag before releasing #706. Use only accepted identity, anchor, completed-game and forecast evidence. Investigate the approved full-cohort dynamic Career materializer for newly paired players absent from the saved later-year contract. Preserve incumbent inputs and verify actual publication parity before expanding. Keep this private replay separate from the web refresh budget. Do not manufacture priors, treat missing observations as zeros or date an older issue forward.

### Private qualification and limits

Code `05e7422266de948207abaec19a29411c2f5be679` on `fix/annual-forecast-recovery` in draft [#706](https://github.com/jderhagopian-stack/fsffl-next/pull/706). Verified main and the existing Render beta at #704, `268ca64145b825965864242c39ca1413230cd332`, deploy `dep-dcolnkvlk1mc73fakq30`. No change to the beta. Do not promote.

The shared cutover preserves already published Career components. A player outside the reference population can consequently have a valid annual pair but no prior later-year contract, preventing entry to **both** valuation horizons. A previous publication from a different State cannot fill that gap. A second issue is that the displayed season forecast often differs from the Year 1 input of an already accepted valuation. Keep those earlier inputs intact.

The private qualification function `replay_annual_value_expansion` in `src/fsffl/product/qualified_y23_coverage_replay.py` uses the following process.

1. On the matching Python 3.12 runtime, supply the saved runtime context, read-only original annual intake and Season Comparison records, served locator, presentation manifest and its Career artifact. Pin the saved raw Three-Year map to the same publication. Use the preserved preseason league season observations and the previously admitted expanded Year 1 observations. Supply the evaluation cutoff. An optional successor is the existing operator's qualified envelope and checksum. Do not pass point totals as new player forecasts.
2. Require the prior annual fingerprint, authenticated Career dependency and exact prior Three-Year and undiscounted Career Current amounts. Use the typed, State-scoped actuals plus ROS for new rostered subjects without a preserved row. The accepted in-season roll-forward and full-cohort rules are described in [the Career evidence record](CAREER_COVERAGE_PR2_20261011.md#2026-10-12--year-1-actuals-plus-ros-input-path-and-player-isolation). No predecessor annual model, cross-league substitution or new market input.
3. Use the accepted Foundation 4 bundle at `be2541a496227b33c12c755f576843dc4ab5a0bb` via the verified private manifest. Match qualified GSIS, position and experience. Materialize the complete dynamic cohort, including the previously valued dynamic players. Share the existing expanded Career game. Append only the new subjects and use the canonical Current rebase for everyone. Recomputing the full cooperative game reallocates existing Current values. Keep all prior later-year values.
4. On the retained issue two independent process runs produced identical serialized Current and Career results. All saved prior Current and Career first-three-year values reproduced exactly. Every previously approved Year 4–7 and terminal amount was retained. Direct local invocation of the installed League value-lenses handler with isolated candidate records showed both horizons for every rostered player with an annual pair. The remaining missing pairs still have explicit failures. No signed-in or hosted publication verification.
5. Repeat took 135 seconds and about 362 MiB peak process RSS in isolation. This excludes a live web process and does not prove aggregate host headroom. No new page read, cache, provider, job, persistence or production cost. Keep the materializer outside the web process. The qualification result is private and unpromoted. There is no automatic transfer of replayed economics into the app. Before release, the coordinated working publisher still needs approved, exact new later-year evidence and matching Year 1 rows, then consumer verification and cold restore. Do not add an unrestricted value import.

### Annual coverage still held

The newly inspected nflverse assets match publisher digests. The weekly counts through the saved State retained every previously admitted identity without a week-count regression. That observation cannot certify NFL finals. The saved annual forecast is Week 13 while State is through Week 15. An in-progress later week must stay outside the cutoff. No new authorized weekly issue has been produced.

The private per-player ledger separates missing identity evidence, missing frozen Phase III probability and conditional-mean inputs, no previous-season record and no current recorded offensive week. No name-only matches were admitted. No raw or player-level data in Git or CI. Official NFL scoreboard and public Sleeper catalog access were denied by the Cloud network. Obtain authoritative identities, a complete independent final-game receipt and original frozen inputs, then use the existing private successor intake. Recheck the current saved State before issuing. A verified zero-observation case needs new evidence or separately approved and validated low-evidence model work. No authority to use zero weeks in a per-week calculation or treat a returning veteran as a rookie.

Source credit for the factual checks is nflverse / nflfastR, CC BY 4.0. FSFFL checked recorded weeks and prior games and generated its own model results. See the [source rights ledger](../SOURCE_RIGHTS_LEDGER.md) for the separate evidence restrictions.

### Validation checkpoint

The initial 92-test focused set passed on Python 3.11 and 3.12 at the incoming head. All 21 new replay regressions passed on both runtimes on the code above. They include stale, duplicate, mismatched and incomplete evidence, full-game append and rebase, and unchanged-prior parity enforcement. See the draft PR for the broader regression run and exact head CI. The normal Stable full suite remains a later non-draft gate.
