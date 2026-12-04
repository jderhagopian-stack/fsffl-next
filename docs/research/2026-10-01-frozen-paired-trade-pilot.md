# FSFFL NEXT — first completed paired historical trade counterfactual

**Historical event:** October 1, 2026 · Bo Nix / Cam Ward / Jadarian Price / two picks  
**Research execution:** December 2, 2026 (GitHub Actions run `47010556518`, later rerun for market labeling)  
**Branch:** research/paired-historical-trade-bo-nix-20261202  
**Scope:** **research only**. No production grading, simulation or database mutation.

## Verdict: measurable conditional win-probability impact, not observed causal success

The current canonical NEXT-4 Simulation engine has now been executed **twice with exactly matched source evidence and 50,000 PCG64 trials per world**:

- No trade: preserve pretrade legal rosters.
- Actual executed trade: Drigs24 / Bing Bong Drigsy receives **Bo Nix**; Ball Knower receives **Cam Ward, Jadarian Price, a 2028 second-round pick, and a 2029 third-round pick**. Ball Knower releases **Hunter Henry** to remain under 18 active players.

The exact pretrade Forecast, canonical NFL schedule, Week 1–3 completed results, season settings, byes and starting-lineup optimizer are common across both worlds.

### Paired NEXT-4 competitive results (research, 50k worlds each)

| Historical team | No trade expected wins | Actual trade expected wins | Change in expected wins | Change in playoff probability | Change in championship probability |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bing Bong Drigsy | 8.23998 | 8.57896 | **+0.33898** | **+6.572 percentage points** | **+4.668 percentage points** |
| Ball Knower | 6.17832 | 5.65588 | **-0.52244** | **-9.318 percentage points** | **-0.616 percentage points** |

**The regular-season and postseason common-world coordinates BOTH passed NEXT-4's authoritative comparison checks** (regular `common_random_numbers`, championship `common_random_numbers`). Seed 20260905, PCG64 batches of 500, Python 3.12.10 and NumPy 2.5.3 were pinned.

Conservative, approximate 95% Monte Carlo error halfwidth *upper bounds*, based on the sum of each world's standard errors and therefore not requiring observed world-to-world covariance:
- Bing Bong: **±0.0259 expected wins**, **±0.674 percentage points** championship probability.
- Ball Knower: **±0.0270 expected wins**, **±0.143 percentage points** championship probability.

These represent *Monte Carlo sampling noise only*; uncertainty in player forecasts, injuries, model structure and historical input authority is much larger and is NOT quantified by these bounds.

### At-time FSFFL NEXT Market Value (separate authority)

Archived `current_market_value` artifact **#6644**, source quotes dated **October 1, 2026 13:01:17 UTC** (before trade execution), scale `fsffl-market-cardinal`; recorded `authoritative_market_cardinal` source rows:

| Asset | Cardinal market points |
| --- | ---: |
| Bo Nix | 2,978 |
| Cam Ward | 1,237 |
| Jadarian Price | 1,546 |
| 2028 2nd, original roster 11 | 307 |
| 2029 3rd, original roster 6 | 154 |
| Hunter Henry (released) | 186 |

- Ball Knower acquires **3,244 points**, surrenders Nix **2,978 points**, plus mandatory actual Henry release **186 points**: net **+80 market points after cut**.
- Bing Bong receives Nix **2,978**, surrenders assets valued **3,244**: net **-266 market points**.
- A released asset leaves the bilateral league-franchise portfolios: these two net changes need not sum to zero.
- **Caution:** Both future picks have `generic_unknown_slot` estimates, and these are at-time **Market** rather than genuine 3-Year/Career **Intrinsic** estimates. Market package prices do not certify realized future dynasty value, negotiation feasibility, or a trade winner.

This is an instructive two-objective trade: Bing Bong's model-predicted immediate competitive outlook improves even as its package market value declines; Ball Knower sacrifices immediate 2026 competitive outcomes for a *small* favorable gross market-value exchange after the actual roster cut. Whether the rebuild succeeds is an open prospective question.

## Source reconstruction and acceptance

- **Immutable State**: October 1 2026 13:58:55.179278 UTC, source hash tied to original forecast artifact.
- **Pretrade Forecast**: artifact **#6642**, computed Oct 1 14:01:32 UTC, strictly before trade completed 14:21:35 UTC.
- **Pre/post simulation witness**: legacy artifacts **#6643** and **#6672**; verified real before/after transfer and Hunter Henry cut.
- **Factual schedule**: 12 teams, 84 season matchups; 18 are frozen completed Week 1–3 matchups, 66 future Week 4–14 matchups.
- **Scoring**: 168 team/week means and standard deviations for Weeks 4–17, deterministic reoptimization of the real nine slots against precise NFL byes, using 331 direct original season-forecast observations with published position-floor fallback.
- **Source parity**: all 12 pretrade *and* posttrade scoring-diagnostic means and weekly uncertainties match stored source artifacts within about **3.7e-13**; both affected franchises' actual optimum season-lineup totals match pre/post archives within floating-point precision.
- **RNG topology**: player identifiers and private owner names are excluded from the compact scoring fixture, but team ordering follows the historical canonical lexical order, preserving matrix draw ordering.

### Critical model-era correction — do not compare old absolute wins as source parity

The legacy Oct 1 14:01 UTC v8 simulation artifacts ran **before** PR #324 (commit `1e5e3ff982e0507b9dbf10fc35e07d0886996571`, Oct 1 22:08 UTC) implemented the corrected principle that *completed fantasy weeks must be seeded as factual and only future weeks simulated*.

Consequently old saved expected-wins outputs differ from today's current-season engine by as much as **1.03146 expected wins** across individual teams. This is **not a scoring reconstruction failure**—the original simulator replayed completed weeks, while the present one holds Weeks 1–3 fixed. Never present old #6643/#6672 absolute wins or their deltas as exact current-engine parity.

The new 50,000-trial paired outputs above correctly use the current NEXT-4 engine on frozen Oct 1 inputs.

## Alternatives and limits

- **Cut decision:** Ball Knower required an extra active-roster cut, but not specifically Hunter Henry. In the same frozen scoring estimates a nonstarter cut would result in **-3.2138 expected points per active NFL game**, versus **-4.1230** for the actual Henry release; the marginal **0.9091 PPG** loss is sourced. Legal roster-lock and downstream asset-value implications of another cut are NOT independently certified; no alternate-cut 50k world is reported here.
- Full **three-year and career intrinsic valuations** were **not** available from an accepted historical October 1 intrinsic artifact. At-time Market data are available and reported separately; do not substitute today's values.
- This is **one** historical trade and cannot support any conclusion about the aggregate causal effect of FSFFL trades. A cross-season causal study needs cohorts and position/age/forecast controls, stable model version and independent future outcome.
- The 50k pilot proves reproducible point-in-time **model** scenario comparison when inputs are admitted and corrected Simulation code is applied. It is not observed natural-experiment causation.

## Next bounded development

1. Generalize the **source-pinned historical evidence adapter** from this one numeric fixture into a tenant-fenced, immutable, read-first report artifact with actual State and Forecast authority; do not mix post-trade projections.
2. Add explicit actual-cut versus candidate-cut comparisons only when league roster legality and acquisition/lock rules are verified.
3. Re-run a *diverse* portfolio of trades across 2022–2026, with frozen model versions, completed-time receipts and correct draft-pick transitions. Separate individual immediate wins effects, dynasty market economics and realized performance.
4. For future review, produce a two-axis scatter of **expected-wins change** versus **historical market value gained** per side; the causal question remains long-run realized performance versus available alternatives.

GitHub Actions research run: https://github.com/jderhagopian-stack/fsffl-next/actions/runs/47010556518  
Result artifact (30-day retention): `fsffl-20261001-50k-paired-frozen-research`.  
This document is a research workstream record, not a league-facing publication.
