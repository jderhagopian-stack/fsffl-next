# FSFFL NEXT — Source Rights / Deployment-Stage Ledger

Assessed: 2026-09-25

Purpose: operational source-governance classification under `SOURCE_GOVERNANCE.md`. This is not a legal opinion. It records the current product interpretation of provider terms for the specific FSFFL use case and is deliberately conservative.

## Interpretation

FSFFL is provider-agnostic. The same canonical Forecast coordinate may be supplied by different providers over time.

Rights status is separate from analytical authority:
- a source can be permitted for beta but analytically insufficient;
- analytically strong but contractually unusable;
- acceptable for display but not as input to FSFFL's own Forecast;
- acceptable for private beta but require commercial re-review.

The intended K/DST use is not merely "show the provider's projection." It is generally: acquire provider projection evidence, normalize it into canonical coordinates, combine/evaluate it under FSFFL Forecast governance, persist permitted evidence/provenance, score it under arbitrary league rules, and expose derived downstream intelligence. Terms must permit that actual use.

## Current provider classifications

| Provider | Intended FSFFL Forecast-input status | Private-beta operational status | Commercial status | Key reason / next action |
|---|---|---|---|---|
| JerryGM Projections API | Potentially strong exact-coordinate candidate | **REVIEW_REQUIRED** | Commercial plan exists, but model-input use still requires clarification | API terms expressly allow output in one's own apps and Pro permits paid-product display, but prohibit using output to train or calibrate a competing projection product. FSFFL's ensemble/derived-Forecast use could fall within that restriction. Obtain written clarification specifically authorizing use as governed Forecast evidence/ensemble input, not merely display. |
| LineupExperts API | Exact current/ROS FUMBLES_LOST direct-provider candidate; K/DST candidate | **REVIEW_REQUIRED** | Recheck/contract review required | Premium In-Season public demo proves distinct exact lost-fumble field `FmblL`; Premium In-Season supports rest-of-season intervals. API terms contemplate use in declared sites/apps/forums, but persisted derived Forecast/model-input use is not explicit and API terms note some content may be third-party. Obtain written confirmation for FSFFL private-beta model-input/persistence use and that Premium NFL projection values are LineupExperts-generated rather than an aggregate/third-party feed. |
| SportsDataIO | Direct exact FUMBLES_LOST licensed fallback | **REVIEW_REQUIRED until a license covering hosted FSFFL model/analytics input is executed** | Commercial/model-input licenses available | NFL projection schemas expose exact `FumblesLost`, and SportsDataIO offers in-season/partial-season projection products. Discovery Lab/personal-use access is not sufficient for the hosted private-beta deployment. A suitable license can explicitly cover storage and model/analytics input and is the strongest fallback if the LineupExperts path fails. |
| Fantasy Nerds API | Exact-stat API candidate, but projection product is a weighted multi-site consensus | **PRIVATE_BETA_ALLOWED only through an active paid API package; analytical independence unresolved** | Commercial tier/terms must be re-audited for the actual launch posture | Current API terms permit API data in applications and provider guidance permits local caching, subject to plan/access and redistribution restrictions. This rights classification does not make Nerd Rank an independent Forecast vote: Fantasy Nerds documents a weighted aggregation of multiple projection sites, so underlying-source overlap with any other FSFFL provider must be resolved before it can count toward the two-source rule. |
| FantasyPros API | Aggregate/reference candidate; independence unresolved | **PROHIBITED for intended self-serve Forecast-input use absent written agreement** | Commercial agreement required for commercial apps | Premium permits personal/non-commercial production apps, but API terms also prohibit using the data to develop a product/service that competes with FantasyPros. FSFFL is sufficiently adjacent that Management should not rely on the personal-use grant. A negotiated agreement could supersede this. Aggregate source decomposition remains a separate analytical issue. |
| CBS Sports public fantasy/projection content | Historical/reference evidence; not a preferred adapter target | **PROHIBITED for deployment absent written permission/license** | Commercial permission/license required | Current CBS fantasy terms grant personal/non-commercial use and prohibit redistribution/commercial exploitation; CBS terms also restrict derivative/redistribution rights. Do not build automated production ingestion from public CBS pages without written permission. |
| RotoWire public/subscription content | Technically useful in places, but not current deployable source | **PROHIBITED absent written authorization/license** | Written authorization/license required | Terms prohibit automated accumulation into datasets and derived projections/analysis for use outside personal, non-commercial service use. |
| Razzball projections | Technically useful; current football model is independent/proprietary | **REVIEW_REQUIRED / do not deploy without explicit consent** | Recheck/permission required | Published Razzball projection-use guidance requires explicit consent to incorporate projections into published aggregations/models or resold tools. The football FAQ confirms proprietary projection output but does not grant separate model-input rights. Seek written consent before ingestion into FSFFL Forecast. |
| FFToday projections | Useful pre-opener K evidence; current rights unclear | **REVIEW_REQUIRED** | Recheck required | Public projection availability and paid Draft Buddy do not establish permission for automated ingestion/persistence/model incorporation. No sufficiently clear current source-use grant was located in this review. Seek written permission or use only as non-deployed research evidence. |
| FantasyPros D/ST aggregate (pre-opener historical evidence) | Research/reference only; not automatically independent | **RESEARCH_ONLY under current self-serve terms** | Commercial agreement required | Even apart from rights, aggregate composition prevents automatic treatment as an independent provider vote. |
| 2024 retained FantasySharks / ESPN / CBS K-DST corpus | Historical calibration/replay evidence | **RESEARCH_ONLY unless separately re-cleared for deployment** | Recheck before any commercial reuse | The corpus is valuable for PIT replay and uncertainty research. Its existence does not itself create a deployment license or make any provider a current production adapter. |

## Immediate implications for K/DST

1. The prior phrase "commercial rights are required now" is superseded. The actual beta gate is **rights eligibility for the intended private-beta use**.
2. No current provider is automatically promoted by this correction.
3. The two most actionable clarification targets are:
   - **LineupExperts** — confirm that a subscribed API feed may be used as one input to a private, non-commercial fantasy projection/decision product, with the FSFFL application declared in the account.
   - **JerryGM** — confirm whether using API output as governed evidence in an FSFFL ensemble/derived Forecast is permitted despite the "train or calibrate a competing projection product" restriction.
4. FantasyPros self-serve access should not be treated as a safe workaround because its non-compete language is directly relevant.
5. CBS, RotoWire and Razzball should not be deployed without explicit permission/license for the intended use.
6. FFToday remains useful as historical/pre-opener evidence but does not currently have a clear deployable rights path from public terms alone.

## Required metadata for any promoted source

A source promoted to beta must persist:
- provider and product identity;
- acquisition method/API plan;
- governing terms/license URL;
- captured/review date;
- beta-use classification;
- `commercial_recheck_required`;
- attribution requirements;
- storage/retention restrictions;
- redistribution/display restrictions;
- derivative/model-input permission;
- source-health and semantic coverage;
- independence group;
- replacement/fallback provider mapping.

## Commercial transition

Before any paid/commercial launch, re-audit every deployed provider. Any source that cannot be upgraded to `COMMERCIAL_ALLOWED` must be licensed, replaced, or removed behind the same canonical provider-neutral contracts.


## FUMBLES_LOST-specific implication — 2026-09-26

The bounded FUMBLES_LOST recovery separates rights from analytical authority:
- Fantasy Nerds has a plausible private-beta API-use path under an active paid package, but its weighted-consensus construction is not automatically an independent provider vote;
- JerryGM remains `REVIEW_REQUIRED` for FSFFL ensemble/derived-Forecast input;
- LineupExperts remains `REVIEW_REQUIRED`; its Premium In-Season public demo now establishes exact `FmblL` semantics and its paid product supports ROS intervals, but live full-pool coverage, persisted model-input rights and endpoint ownership/independence still require paid access plus written confirmation;
- Razzball current ROS lost-fumble pages fail source-health checks and still require consent for model/aggregation use;
- retained 2024 CBS/FantasySharks exact lost-fumble evidence remains research-only and cannot substitute for 2026 deployment rights.

Detailed evidence and horizon analysis:
`artifacts/research/fumbles_lost_authority_recovery_20260926/SOURCE_AUTHORITY_LEDGER.md`


## Current-only FUMBLES_LOST certification rights result — 2026-09-26

The shortest technical two-source path is now **JerryGM + LineupExperts Premium In-Season**.

- **JerryGM:** exact `fumblesLost`, explicit current/ROS schema and provider-owned model; remains `REVIEW_REQUIRED` because the current license restricts using output to train/calibrate a competing projection product and does not unambiguously authorize FSFFL's narrow two-source derived-Forecast input pattern.
- **LineupExperts Premium:** exact `FmblL` is publicly demonstrated and Premium In-Season supports ROS; remains `REVIEW_REQUIRED` until FSFFL's declared private-beta application is authorized for minimal persistence/derived Forecast use and LineupExperts confirms the Premium NFL projection values are its own projection output rather than a third-party/aggregate feed.
- **Fantasy Nerds:** technically exact but remains analytically unsuitable as the preferred second independent vote because its projection product is a weighted multi-site consensus without source decomposition.
- **SportsDataIO:** strongest direct licensed fallback; exact `FumblesLost` exists, but a hosted/model-input-capable license is required. Discovery Lab/personal-use access is not enough for this deployment.

No provider is promoted by this rights review. Full certification still requires an authenticated current live capture from both accepted sources and per-player two-source coverage.

Durable Research package:
`artifacts/research/fumbles_lost_current_only_certification_20260926/`

## 2026-10-02 — Foundation 3 frozen exact-slot parameter artifact

Foundation 3 uses retained DynastyProcess 2QB point-in-time rows only as **research/calibration inputs** to derive a frozen 36-parameter FSFFL exact-slot curve (12 slots x 3 rookie rounds). This disposition does **not** promote the raw DynastyProcess source or its FantasyPros-consensus lineage to deployed source authority.

Operational classification for this specific artifact:
- raw source: `RESEARCH_ONLY` and remains so in `next3_market_source_registry_v1()`;
- deployed private-beta object: **frozen derived parameter curve only**;
- raw rows deployed/redistributed: **no**;
- live/runtime acquisition from DynastyProcess: **no**;
- exact source snapshots, draft-selection boundaries and model versions remain provenance;
- private-beta use follows the existing frozen-model/calibration precedent: derived model parameters may be exercised in beta while underlying research rows remain non-deployed, absent a known prohibition;
- `commercial_recheck_required=true`; no commercial-use clearance is asserted by this disposition.

The public DynastyProcess data repository currently carries a GPL-3.0 repository license, but FSFFL keeps the raw source classification conservative because the value series has FantasyPros consensus lineage. The repository license is therefore **not** treated as a blanket promotion of upstream-data rights.

Foundation-3 acceptance must additionally prove that the freshly rebuilt PIT exact-slot economics are byte-stably equivalent at the governed economic-parameter coordinate to the frozen live curve. A separately passing rebuild and live sanity are insufficient if those curves diverge.


## 2026-12-09 — FSFFL-owned Years 2–3 factual workload and anchor inputs

Disposition for the named products and fields only: **PRIVATE_BETA_ALLOWED** for the single authorized beta owner's isolated 2026 Years 2–3 factual feature use, subject to exact issue receipts and the product release gates. `commercial_recheck_required=true`. This does not clear other NFL data products, public redistribution of captures, commercial launch, or new Current/ROS projection sources.

| Product and transport | Permitted private-beta use | Evidence, restrictions, and independence |
|---|---|---|
| [nflverse player statistics](https://github.com/nflverse/nflverse-data/releases/tag/stats_player), exact downloaded release assets `stats_player_week_2026.csv.gz` and `stats_player_reg_2009.csv.gz` through `stats_player_reg_2025.csv.gz` | Completed REG counting facts needed for FSFFL's own offense points, snap-independent volume and observed-game/role counts. Preserve only qualified compact workload/anchor inputs in tenant-scoped persistence. | [nflverse licensing statement](https://github.com/nflverse#licensing) checked December 9, 2026; releases generally CC BY 4.0, with exclusions including FTN. The named stats release documents its nflfastR-generated player statistics, not FTN, provider projections or advanced vendor fields. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) attribution and changes disclosure apply. Check exact release identifier and publisher SHA before each new issue; support withdrawal/fallback. |
| [nflverse players](https://github.com/nflverse/nflverse-data/releases/tag/players), pinned `players.csv.gz` | Only GSIS IDs, position, DOB and factual draft pick for identity/normalized annual anchor verification. Keep the derived age, not the full catalog, in the qualified bundle. | Same exact-release check and CC BY attribution for specifically used fields. Other proprietary identifiers/metrics/image assets are not copied or used. Resolve material DOB/position conflicts from athlete-team/league first-party evidence, document source/correction, or retain a labeled incumbent row. |
| [Sleeper official public NFL player catalog](https://docs.sleeper.com/#fetch-all-players), `GET /v1/players/nfl` | Non-commercial private-beta identification only: provider-owned canonical Sleeper ID and factual identity verification against qualified GSIS identity. | Existing documented API transport and provider cadence. Prefer direct GSIS; otherwise require unique normalized name, DOB and position with corroboration for material conflicts. No dependency on third-party DynastyProcess lists, market values or projections. This is a joined identity check, not a second stats authorization. |
| [NFL official scoreboard](https://www.nfl.com/scores/) | One-time independent factual corroboration that the exact games in the admitted horizon were final and unique. | No new recurring NFL page acquisition, bulk raw scoreboard republication, or model features. A source receipt must name each exact completed game and time. The same nflverse stat rows may not corroborate their own finality. |

Use actual completed-week raw count columns only. Do not import provider-computed fantasy points, betting, betting-derived lines, projections, grades, rates based on proprietary models, play descriptions or raw catalog files. Model coefficients and the frozen, target-masked Phase III prior `p/μ` are FSFFL-owned numerical derivatives; only code and approved compact coefficients are deployed from Git, never public player-specific anchor or roster files. Raw release bytes used to make receipts stay in separately controlled validation storage; the beta uses only immutable compact normalized evidence and derived model output. Credit “nflverse / nflfastR, CC BY 4.0; FSFFL recomputed workload and points and produced its own forecasts” near source reporting. Verify underlying upstream restrictions before commercial use or expansion.

For this verified Week 13 preflight, the December 9 source and independently reconciled NFL final-game receipts matched 193 games and 4,327 offensive player-weeks. Prior-history annual data, births, draft and historical role counts have exact roster-candidate parity on the approved subset, apart from factual corrections documented in the private issue receipt. Data-model accuracy and scope acceptance are independent of this disposition. This source ledger does not itself enable a provider or accept a new State; release qualification still binds exact evidence, applicant, State/rules, approved identities, and retained incumbent fallback.

## 2026-12-28 · Low-evidence Years 2–3 retrospective study

**RESEARCH_ONLY** for this study. Use the public [nflverse stats_player release](https://github.com/nflverse/nflverse-data/releases/tag/stats_player) (nflfastR counting facts, regular-season and weekly 2009–2025) and [players](https://github.com/nflverse/nflverse-data/releases/tag/players) (GSIS, position, birth date, draft year and selection). The [licensing statement](https://github.com/nflverse#licensing) and release descriptions checked December 28 identify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for these data. No FTN fields, provider fantasy scores, projections, images or advanced statistics. FSFFL recomputes points, historical groups and model results. Verify each release asset against its publisher SHA-256. Keep inputs private and report aggregate results. Historical counts are retrospective research evidence only. They cannot attest to the finality of any live game. No expansion of the December 9 beta grant. No deployment, recurring feed or commercial clearance. Recheck rights before any such use.

The same **RESEARCH_ONLY** study uses the [historical weekly_rosters release](https://github.com/nflverse/nflverse-data/releases/tag/weekly_rosters), nflverse via NFL Shield v2, 2012–2024, under the same dated licensing statement and checks. Limit to factual week, season, position, GSIS and dated NFL roster presence, status and experience for historical risk sets and diagnostics. No API access to NFL Shield, fantasy roster filtering, raw redistribution, live ingestion or runtime dependency. The historical population cannot be substituted for current evidence.

A separate **RESEARCH_ONLY** generalization check uses the same restricted columns of the [weekly_rosters](https://github.com/nflverse/nflverse-data/releases/tag/weekly_rosters) December 2026 release at the exact Week 15 cutoff. Compare input availability and case mix with historical tests only. Its rows and estimates are outside the approved annual release. No fantasy roster is an input to training or scoring. The single NFL scoreboard check and identity corroboration remain under the December 9 rules.

The **RESEARCH_ONLY** availability sensitivity extends these dated status counts to Weeks 1–15 in the historical files, the 2025 origin and an earlier roster comparability check. Use the same restricted columns and pinned source releases. The separately corroborated December 2026 weekly counts through Week 15 may be used as partial research outcomes under the same limits. No future weeks, injury inference, third-party rankings, or new live input. Preserve the evidence of completion independently of the historical research.
