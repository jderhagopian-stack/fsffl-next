# One selected Years 2–3 forecast for the private beta

## December 27 · Forecast coverage and dynasty confidence

Management directed this work after the private release of #702. [Draft #705](https://github.com/jderhagopian-stack/fsffl-next/pull/705) in `jderhagopian-stack/fsffl-next`, branch `feature/forecast-coverage-dynasty`, has tested implementation commit `06a33b165cdcc783062034282e3f49ade1fe7c23` on `5d4bcf76c673fb5a3e061277820125a33993bbdd`. The combined head also includes the independently released #704 dashboard repair. The [PR check history](https://github.com/jderhagopian-stack/fsffl-next/pull/705/checks) tracks the current review head. The live deployment and rollback are recorded [here](PRODUCT_EXPERIENCE_VISUAL_INTELLIGENCE.md#december-27--trade-map-player-links-live).

**Evidence boundary.** The private read-only reconciliation matched the saved State, generation, selected annual forecast, Current and Career bindings, published roster lenses and the franchise profile. Reconcile both the original intake and its bound additive release before diagnosing missing players. The missing roster pairs were outside the admitted identity list. No covered rows disappeared in presentation. Other missing Intrinsic values had both annual forecasts but lacked corresponding published Current and later-year evidence. Missing membership alone cannot establish why a player was excluded upstream. The private ledger separates these groups and records the slot, current-season availability and joint lineup test. Keep it and the source data outside Git and CI.

**What changed.** HQ and Atlas explain the already computed upper-quartile coverage test. Each club tests its missing players together using rostered forecasts at the position, with at least four peers in the pool. The two rank endpoints test this club alone and the other clubs alone. Each is a comparison against the published baseline. The existing dynasty rule checks combinations of ranks across the two seasons. These scenarios assign no player a new forecast, price, probability or individual credit. Missing benchmarks and incomplete lineups stay explicit. Atlas counts matched annual pairs by saved fantasy assignment only after matching the forecast. Unrostered counts use the connected State player pool. The managed and rival player links preserve their own team contexts.

Player Intelligence distinguishes missing future seasons from an absent or stale edition and a missing value. Trade Center explains the existing eligibility difference. Dynasty Outlook includes owned reserves. The annual trade comparison requires all eligible active players including the bench, excludes fantasy IR and taxi, and checks the legal roster after required cuts. It names gaps separately before and after. Native terms and required cut gaps use the existing horizon and team evidence. No change to trade eligibility, economics, recommendations or Simulation.

**Charter and validation.** Forecast retains the single selected annual release. No change to the current season, forecast models, valuation scales, provider intake, storage keys, background work or infrastructure. Reuse existing profile publication and restore. Older profiles render without the new fields. The browser shares one exact-context profile read. No extra optimization calls. On six alternating local builds per version, median profile times were 608 ms before and 560 ms after. Payloads grew by about 9 KiB in the populated case. This is a local cost check, with no hosted speed claim.

292 focused Python and Node-backed regressions passed including isolated PostgreSQL. The integrated branch passed 293 including the settled dashboard regression. The three edited scripts passed syntax checks. A private replay matched all team-year totals, ranks, sensitivity endpoints, labels, depth and lineup fields. An independent trace matched the tested starters and roster counts. Two local exchanges on copied State verified before-only, after-only and shared omissions, and the complete side retained its delta. Chromium at 320, 390, 430 and 1280 CSS pixels checked HQ, Atlas, player links, return focus and scroll, rival targeting, the forecast coverage chart and both trade impact cards. These were local components with saved evidence and isolated cases. No live refresh, hosted evaluation, signed-in acceptance or physical iPhone test.

**Separate Franchise Home incident.** [#704](https://github.com/jderhagopian-stack/fsffl-next/pull/704) addresses an initialization error introduced with the settled draft card in #703. The full overview fixture failed on the #702 dashboard for a club with a known selection. In isolation it passed using the dashboard from `b542b6e68e73fb9bebfc921d4142b2205e00162c`. Local Chromium also opened the saved draft card alongside the new profile and reached Assets & Picks at all four widths with that dashboard. The harness used the matching saved draft rights and annual profile, without a full live session. The independent repair passed its [Stable full suite](https://github.com/jderhagopian-stack/fsffl-next/actions/runs/52152258582) and subsequently shipped at `268ca64145b825965864242c39ca1413230cd332` via Render `dep-dcolnkvlk1mc73fakq30`. The draft incorporated that main and verified the only four shell token differences are the two profile assets and the player and trade scripts. Repeated the dashboard, saved rights and navigation check against the integrated files.

**Next gate.** Review the draft. Obtain verified identity and position, matching completed-week NFL workload and both dated annual anchors through the governed coverage path before trying to extend a forecast. Check Current and later-year eligibility separately. No predecessor substitution or estimated zero. Stable full suite on the final proposed merge head and explicit release authorization remain outstanding.

## Original direction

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
