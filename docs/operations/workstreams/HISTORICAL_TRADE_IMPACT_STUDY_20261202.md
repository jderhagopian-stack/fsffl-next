# Historical trade impact study — research checkpoint

## Verified pilot
PR #632, source head `603e62d0f70450bd3ff15c01692a7196b57d8776`, CI merge tree `d6a2f8e063f3641e468449ea93e5cb433a7df6f0`. Dedicated run 47011105939, job 143929012111: five tests passed; 50,000 trials per world; both regular and postseason common-world flags true for both participants. Artifact 15673847002 (expires 2027-01-02). Results below transcribed from job logs and scoring means calculated from the frozen fixture, not a decoded artifact.

| Team alias | Remaining regular-season mean before | After | Delta | Expected wins delta | Playoff delta (pp) | Title delta (pp) | Market net |
|---|---:|---:|---:|---:|---:|---:|---:|
| T5 | 1028.014957 | 982.586188 | -45.428769 | -0.5224 | -9.32 | -0.62 | +80 |
| T11 | 1191.423331 | 1226.686790 | +35.263460 | +0.3390 | +6.57 | +4.67 | -266 |

T5 released Hunter Henry; T11 did not. Frozen Market artifact 6644 precedes trade; future picks have generic unknown-slot quotes. Market is not Intrinsic. Original archived simulation predates #324 completed-week factual seeding; absolute wins differ by up to 1.03146 and are not parity targets. Current replay conditions on actual completed weeks. Neither paired modeled effects nor market marks establish realized causal effects.

## Expansion contract (research proposal)
1. Inventory all completed trades using existing historical ledger and canonical crosswalks. Report coverage by season, trade type, time and participant. For each trade separately record admission of exact ownership/active slots, effective lineup week, frozen Forecast, completed results, remaining schedule, league rules, mandatory cuts, Market and Intrinsic. Missing evidence is not zero; keep rejected rows with reasons. Keep contemporaneous and retrospective lanes distinct.
2. Extract reusable scenario admission and simulation logic from the pilot; remove hardcoded 12 teams, week 3, bracket, participant IDs and case-specific market checks from generic path. Retain case-specific golden regression. Validate roster changes against complete trade/cut receipts; score both worlds using identical frozen evidence and existing lineup authority. Do not substitute present-day forecasts. Respect lineup locks and actual effective week. Validate common-world coordinates independently for regular and postseason; preserve explicit aggregate-only comparisons where pairing fails.
3. For every admitted transaction emit both participants and all league competitive deltas, remaining regular-season projected points (sum of weekly lineup means), expected wins, playoff/title odds, baseline odds, weeks remaining, source/engine fingerprints, sampling uncertainty bounds and reason codes. Record market, 3-Year and Career separately only when historically admissible. Keep data private; no raw user/tenant records in repo. Run 50k per world offline, no new worker or production mutation.
4. Observational cohort: all trade events and franchise-season rows, including zero-trade teams; report regular-season wins, points per game, all-play, playoff and title outcomes. Separate preseason/in-season/offseason, count deal participation and distinct asset transfers consistently, control for baseline strength and week exposure, use only pre-event covariates, compare within season and franchise where feasible, report sensitivity excluding high-volume owners and leave-one-season-out. Small repeated league panel limits precision; no causal claim from association. No lookahead, no outcome-based cohort selection. Treat incomplete season separately.
5. Realized impact: use actual lineup receipts for observed scoring; optional optimized-lineup replay is a distinct hindsight scenario, never actual points. Censor or explicitly model subsequent moves and injuries; do not credit full player production to a franchise. Trade effects are conditional marginal effects at different states, not additive season-wide causal wins. Joint no-trade trajectories require explicit assumptions on later ownership, cuts and dependencies. Championship odds and wins redistribute league-wide; report participant strategy, not league-wide net gains.
6. Before broad execution, validate another independent trade with different roster/cut structure and a missing-evidence negative case. Publish coverage and results only after verified execution; no promotion, deployment or new infrastructure.


## 2026-12-03 — Management intent and live metadata audit

Roadmap clarification PR #633: reconstruct, evaluate, measure, learn, apply. First demonstration remains this study. No new historical authority. Reuse native historical trade-context coverage (`src/fsffl/state/historical_trade_context_coverage.py`), which explicitly distinguishes creation and completion clocks and reports unavailable historical active slot and position evidence; do not replace its membership reconstruction.

Read-only Supabase metadata audit of the linked Sleeper family: group trade-kind behavioral rows by source league and transaction component of validated event namespace `sleeper:<league>:<transaction>:roster:<roster>`. No raw owner IDs or payloads exported. Join existing state_snapshot_history to derived_artifact on exact state hash, scope_kind=league_state and artifact_kind=current_forecast_evidence. Require both State as_of and Forecast computed_at strictly before minimum behavioral occurred_at. This is a conservative **behavior-event-clock candidate search**, NOT exact completion-time replay admission. The known pilot shows occurred_at was creation, so a later pre-completion Forecast can legitimately exist. Do not interpret a failed candidate search as absence of all historical evidence.

| Season | Distinct transaction IDs | Owner-side rows | Earlier State candidate | Earlier attached Forecast candidate |
|---|---:|---:|---:|---:|
| 2022 | 14 | 28 | 0 | 0 |
| 2023 | 48 | 97 | 0 | 0 |
| 2024 | 26 | 52 | 0 | 0 |
| 2025 | 34 | 68 | 0 | 0 |
| 2026 | 36 | 74 | 13 | 13 |
| Total | 158 | 319 | 13 | 13 |

All grouped rows agree on behavioral event clocks; these are not independently certified completion times. 2026 behavior_season completeness marker is absent, so do not assert complete lifetime population. 2022 startup nomination transactions need classification. Earlier pinned historical archive coverage (144 trades) and this ledger count are different inventories; reconcile before claiming completeness. 435 State captures for the 2026 league between Sep 10 and Dec 1. Thirteen candidates have varying State staleness (25.2 to 11258.1 minutes before event); nearest nonpilot candidate Sept 29 has Forecast 18.8 minutes before behavioral event and next State 4.3 minutes after. Exact completion and transfer/cut/lineup clocks, ownership and forecast provenance must still be joined before executing; proximity alone is insufficient. The study has one admitted real case, not thirteen. No DB writes or paid infrastructure.

Implementation through ecda833: shared all-franchise comparison with projected remaining points and playoff uncertainty bound; research workflow 47037784618, general CI and focused corrective regression succeeded, stable full suite skipped for draft. Further request-builder extraction through 3ede4d6 supports existing standard 2/4/6/8-team brackets only, complete single-matchup schedule and scoring panel, factual boundary and future-score rejection. Case-specific admission remains in pilot; alternative-bracket test is synthetic. Unsupported formats must fail closed; no new general scoring model. Latest tests pending. Next: independently reconcile one additional real candidate against canonical completion receipts and exact posttrade ownership; only then build its private scoring panel and execute. Full historical outcome study remains separate from the model-eligible subset.


## 2026-12-03 — Second candidate evidence and executable inventory

Previous head ece92b8: dedicated historical simulation 47046325209, CI 47046325140 and corrective regression 47046325133 all succeeded; stable full suite skipped for draft. Reusable request-builder regressions now verified.

New private read-only investigation: Sept 29 Hampton/Stevenson transaction. Behavioral event clock 17:08:17 UTC; pre-event canonical State 16:43:06 and attached Forecast computed 16:49:27. States at 17:12:34 and 17:20:11 still have pretrade player ownership. First witnessed changed ownership at 20:19:21. Do not mistake the behavioral event clock for completion or infer exact completion from first capture. Direct provider transaction endpoint could not be retrieved in this session. Between latest unchanged and first changed States, both player transfers and all three pick transfers exactly match behavioral side receipts; FAAB increases/decreases by 33 on corresponding sides; each roster stays at 21. No additional player membership changes, but participant and nonparticipant lineup slot changes exist. Do not import unrelated lineup changes into frozen counterfactual. Full active-slot legality and exact completion receipt remain open.

Pre-event and later posttrade Forecast artifacts compared on unique player/horizon distribution keys: 662 matched, 656 changed, four after-only and two before-only; zero ambiguous/invalid keys. Their simulations must NOT be used as frozen causal comparisons. Self-comparison negative-control diagnostic: 664 matched, zero changes or missing keys. This second trade is roster-reconciled, not yet admitted or simulated. Next: obtain exact completion receipt and run existing canonical scorer on both reconstructed worlds using strictly pre-event Forecast and football evidence; check scoring against frozen baseline; only then use paired simulation runner. Historical Intrinsic still separate.

Executable, parameterized read-only SQL research diagnostics: `scripts/research/historical_trade_candidate_inventory.sql` (55b8a6f; verified live counts unchanged: 158 distinct IDs, 319 side rows, 13 pre-event State/Forecast candidates, zero malformed namespaces or inconsistent clocks); `scripts/research/historical_trade_forecast_drift.sql` (f1a863c; verified on changed pair and identical artifact). These are administrative private research queries, not API endpoints, schema changes or model authority. No user identifiers or raw data in scripts. Prior evidence caveats remain. Roadmap #633 remains open.

## December 3 offline execution and independent second case

Reconciled main b99adbb459c022d5b8fe5d860a718211b5513803, draft #632 at
716ab59e5a2870b1c8d4cc57f75cbbb64797510b and the separate priorities edit
in #633. #574 is merged; #575 and #576 are open research branches. These
results are private offline research, with no production model promotion.

* A new offline outcome-panel runner uses the existing native transaction normalizer, declared fixture franchise bindings and rookie allotment authority. Reconciled 158 identities across 319 sides. Final weekly points and wins matched the independent standings fields for all 48 completed franchise-seasons. Preserved 12 partial seasons separately. The 2023 accepted date-only supplement provided usable membership for 38/48 transactions in that season and 127/144 in the pinned population. It does not supply historical legal slots.
* Observed 926 actual starts across 1,649 roster-weeks following acquisitions. Five completed franchise-seasons had zero trades. The within-season association per additional trade was −0.14 percentage points in win percentage and +0.36 points per game. Within-franchise estimates were +0.22 percentage points and −0.16 PPG. Year omission and high-volume-owner exclusions change interpretation. No policy change follows. Across 159 unique traded rights, 80 moved again and 99 matched selection and final holder. The 2022 nomination draft was excluded from rookie allotments.
* Recovered the second transaction's exact signed completion receipt. Rebuilt the vintage weekly scoring panel from the pre-completion State and Forecast using the September scorer at 5d8daf7a. All 48 archived regular-season team summary checks agreed within 1.5e-14. Earlier State lacks explicit playoff start week; restored it for this separately identified replay using the pre-kickoff same-league settings. Frozen means and dispersions passed the independent canonical weekly parity gate. Every roster passed transition and slot checks. Paired 50,000-trial worlds for all 12 teams reproduced. Buyer +0.327 wins, +6.002 playoff and +3.122 title percentage points. Counterparty −0.387 wins, −10.670 playoff and −1.962 title percentage points. Standard settings-derived bracket conditioning applies. Five player/pick market marks are contemporaneous; bilateral cash and Intrinsic pricing remain open.
* Reproduced Bo Nix and retained the roster cut. Added weekly points, expected remaining wins, first-place and bye probabilities to the all-franchise summary. No new scoring model. Of 13 earlier-Forecast candidates, 11 had an initial roster witness within 48 hours. Two matched all expected player changes. A third experiment could not pass admission simply from player membership: an October player-for-pick case carries an over-cap witness and crosses a factual-week boundary. The pilot uses its separately verified closer input. Remaining cases require independent completion-boundary investigation.
* Executed a separate September 4 research vintage from #576's pinned source and unchanged P0/Shapley scoring functions, without the later journal or September 9 overrides. 231/243 subjects received Y1–Y3 and raw 3-Year research estimates; cohort-dependent, private-personal source, no published Career board. A September 9 local rerun could recover only 13/21 required journal IDs with completion evidence from current owner profiles. That is distinct from the previously successful CI backcast. Earlier seasons still require leakage-safe model release construction.
* Local measured second-case replay: 4.32–4.49 s, about 4.55 CPU seconds and 75.6 MiB peak RSS, 16,213-byte all-franchise summary. Fixed seed, PYTHONHASHSEED=0 and pinned environment yielded identical bytes in two independent processes. Under randomized hash seeds scoring sums varied at floating-point roundoff. The second-case summary SHA-256 is 9633431750e3a6688d8887add6da744d0a2fa51262f04f57947e764a6298288f. The separate versioned outcome panel reproduced SHA-256 f3a6e7c4e2d8252f4517e11b77f7971f47398a6326fa70b99cb0cc369e385e79. Both artifacts remain private.
* The owner research exhibit contrasts an acquisition's actual submitted production with the traded right's eventual selected player and makes both sides of the second paired case reviewable. This is a private publication demonstration. No production UI acceptance or database persistence is claimed. Open gates include causal alternatives after subsequent transactions, pre-app Career, injury exposure, strategy cohorts and chronological promotion tests. Keep raw receipts and replay bundles private.

Additional verification: 48 franchise-season outcome rows reconciled to
source-digested owner-resume wins, points and four championship flags. The
champions participated in 3, 12, 0 and 15 trades. A 2025 player-for-first
case joined actual submitted starts, the right's prior transfer and its rookie
selection. A separately labeled hindsight scenario held that selection and
the submitted slots fixed, swapping only the two RBs in those slots. Three
regular-season outcomes changed. This is conditional on eligibility and the
same subsequent choices; it is neither an optimized-lineup reconstruction
nor an original decision grade. The offline owner exhibit reads the compact
outcome artifact, and a 390px Chromium check opened all five season rows for
a franchise without page overflow. No historical computations run on read.
A separate check compared September 8 expected-wins ordering with Week 11
wins: 48 concordant, 15 discordant and three tied pairs, within one league.
Incomplete-season rank agreement cannot establish probability calibration.

Economic comparison used identical vendor, source scale, scoring context,
cardinal scale/version and pick-slot basis across the pre-creation candidate
marks and a later November vintage. Twelve of thirteen candidate transactions
had complete player/pick quote pairs. Four changed the sign of the package
spread; three of the twelve included separately unpriced cash. These are marks
on the original package; they do not measure the acquiring owner's profit if
an asset moved again. A pre-app exploratory validation joined 113/121 distinct
2022–24 traded player-seasons by unique name and birth date to a previously
retained research forecast board. Year 2 MAE was 67.92 versus 73.89 for flat
carry-forward (113 rows); Year 3 was 67.22 versus 83.10 (81 rows). The
research benchmark uses core scoring, previously inspected years, and a
cohort selected by subsequent trading. This is not a production Forecast
release, an Intrinsic validation or a warrant to promote the candidate.

Private replay resource measurements: Hampton extracts approximately 1.64 MB
serialized, never published. Warm local JSON reads of the cohort, matrix and
second simulation summary were respectively 1.64, 0.32 and 0.10 ms median.
No hosted read-latency or wire-byte measurement. At two such simulations per
league, measured CPU extrapolates to about 0.25, 2.53, 253 and 2,528 hours
for 100/1,000/100,000/1,000,000 comparable leagues. Compact league result
plus matrix and two summaries extrapolate to 42 MB/421 MB/42 GB/421 GB;
source retention and model training excluded. No provisioned services.

Pre-app terminal component executed offline from the exact governed Foundation
4 source ZIP (10899387479, digest verified). For each 2022–25 opening the
research runner uses prior year-end features, truncates labels and recalculates
right censoring before fitting the existing two candidate families. Four boards
cover 648/619/587/597 prior-season players respectively. These are Y8+ terminal
components in the historical training coordinate. They do not include rookies
without prior-season evidence or supply full Career, Y4–Y7, or native pick
Intrinsic. The fixed modern research design and retrospective source revisions
prevent claiming that these are original publications or historically independent
validation of modeling choices. Altering every later scoring value and annual
Shapley label in the 2022 check left the entire 2022 component unchanged.
Verified byte-identical cold/warm boards. 75.51 s cold, 1.39 s warm, peak
RSS 227.8/209.9 MiB; the four boards plus reusable annual intermediates occupy
under 0.7 MB. No hosted work. The original tail research default is preserved.

Five date-pinned pre-app DynastyProcess releases normalized through the
existing research-only vendor adapter and same-commit crosswalk. Among 96
player-containing trades with a preceding release, 91 covered every player,
but only seven such snapshot ages were at most seven elapsed days. These are
dated reference marks, not cash-inclusive current trade prices. Separately,
three historical seasons yielded 1,169 verified roster-week NFL ID joins, 867
box-score appearances, and 42 listed-Out weeks with zero submitted starts.
A matched-window analysis found only nine isolated owner participations from
eight trades with both four-week windows and a comparison franchise. Mean change
versus a prior-PPG matched peer was +7.17 PPG, but omitting 2023 reversed
the sign. Do not promote a trading policy. Verified the real second case using
the existing immutable report identity and read-only historical analytics
service, including duplicate put, schema round-trip and other-league miss.

## 2025 private season replay, December 3 follow-through

On main `b99adbb459c022d5b8fe5d860a718211b5513803` and draft #632 base `009c0c279e4e6bb0a23afcb89f968909e189cd99`, executed a dated economic and preseason football comparison across the complete 34-receipt season. Each owner leg, asset, creation and completion clock matched the pinned raw archive. No second real league is available. No live execution or model promotion.

- Archived FantasyPros positional exports at upstream commit `4f74d2ee3945bb8251f7d8a717addcee2a8059ea` were available August 18 at 17:25:45 UTC. Raw coordinates went through the FantasyPros snapshot adapter and canonical league scoring. Same-vintage-or-earlier, unique player crosswalks linked 661 of 677 subjects. Sixteen unresolved names were excluded. This is single-source preseason evidence for private research. Other public preseason candidates inspected supplied point totals on different or unspecified scoring coordinates and did not establish a second independent raw-stat source.
- Three trades occurred between publication and first kickoff, 25 occurred earlier and six needed an in-season source. Frozen means and exact witnessed changes in membership were passed to the existing lineup optimizer under the season's rules. Sensitivity sums use the same lineup over a player season, conditioned on activity. They cannot establish optimized weekly effects, actual reserve placement, cuts, win odds, or a complete decision grade. Missing player prices and uncovered roster members stay visible.
- Fifteen vendor releases selected strictly before offer creation yielded seven complete single-spread packages, 11 complete slot-sensitive packages and 16 with unpriced assets. Source-native generic rounds and full compatible slot grids are distinct. FAAB stays denominated in dollars. Multi-pick interval endpoints are conservative and do not imply joint slot probabilities.
- On the independent settings control, a buyer's projected fixed-lineup improvement was +99.718 at half-PPR/Superflex, +37.228 at half-PPR/one QB, +61.668 at full-PPR/Superflex and +21.628 at full-PPR/one QB (two-decimal comparisons in owner evidence). A separate synthetic roster test changes the number of teams, players, scoring, lineup and supported draft rounds. Rule variation is validated under controls only.
- A separate offline rerun replaced subsequent observed scoring, franchise results and recorded eventual selection/slot entries. All 34 decision records reproduced identically (canonical JSON SHA-256 `460a5fabc62e124654dcf45c605adf96def4dfd4afded693bdbc0b2602e48a87`). Two identical-input season runs together took 4.94 s wall, 4.85 s CPU, 176.4 MiB peak RSS including imports, identity/price parsing and source replay. The private results include the 34-row ledger, owner exhibit, source/version/hash manifests, and separate outcomes.
- No admitted dated in-season ROS ensemble or complete 2025 Three-Year/Career release. Exact production future authority is A2/Burr, with dated 2026 reference subjects and state-conditional means. P0 and the previously refitted year-end terminal component alone cannot supply the missing production-method release. Historical Y2/Y3 requires recovering or recreating the governed fit with chronologically screened training, selection and state features. Project-wide release remains research only.

111 focused tests passed locally. The ordinary draft checks run on the new head. An external league and hosted UI remain untested. All private source bytes, crosswalks and actual case outputs stay outside version control.

## October 2025 in-season source recovery

Follow-through from draft #632 `b8fe2e3f5ec9842e83301b9cdf9a808efa01cabb`, with main still at `b99adbb459c022d5b8fe5d860a718211b5513803`. Replayed the six in-season receipts offline. Four immutable ESPN-derived PPR weekly exports from October 9–24 preceded five offers. Three packages had a positive scheduled-game estimate or an independently verified bye for every transferred player in every remaining full FSFFL regular-season week. Two packages had unknown scheduled-game cells. A September scalar file was extant but lacked separable prospective weekly evidence. Coverage of complete exact-league ROS scoring remains 0/6. Archive discovery does not promote source rights or analytical authority.

The complete player-only example used upstream source `MizunoPK/FantasyFootballHelperScripts@2e38287721b7948845e16c5d9785014130e09c9d`, committed October 12 at 23:20:31 UTC. Matched 601 offensive subjects from 679 rows using the prior ESPN/Sleeper crosswalk and position. Compared both sides of the witnessed trade with the canonical weekly lineup optimizer in weeks 7–14 under the archived point scale and reconstructed league lineup requirements. The recipient of two players gained 8.65 projected PPR lineup points across eight weeks, but one partial baseline lineup accounted for 10.18 of the gain. Excluding that week changed the result to −1.53. The other side's eight-week change was −6.69. These are conditional research comparisons. The source supplied no raw receiving/scoring projections for that window. Reserve eligibility and required cuts could not be certified.

The research input filter requires evidence strictly before offer creation and whole weeks beginning after completion. It disregards the export's mixed actual/projection total, rejects unmatched identities, and withholds scheduled-game zeros because the exporter also returned zero for missing source data. Availability control uses the NFL schedule independently of the source bye marker. No transaction-wide estimate is reported when a traded player has unverified weeks.

98 focused tests passed locally. Repeated baseline and poisoned-history replays agreed across all six records (private output SHA-256 `b6700495419662673d7be3866583f1815dad51baaee7bc4ae180ea39a67b3909`). A fresh full replay plus imports used 2.36 s wall, 2.38 s CPU, 174 MiB peak RSS and 61,922 bytes of detailed private output. No production database traffic or hosted computation. Private receipts, the owner comparison and its separate realized outcomes are retained in the offline season study. Next evidence dependency is a pre-offer weekly stat-line release that can reproduce the actual league scoring; as-of reserve slot evidence is an independent gate for an unconditional lineup assessment.
