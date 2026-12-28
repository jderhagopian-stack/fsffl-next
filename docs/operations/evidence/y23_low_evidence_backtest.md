# Can a player without normal workload history support a Years 2–3 forecast?

December 28, 2026 · [Workstream and decision](../workstreams/Y23_SHARED_FORECAST_AUTHORITY.md#december-28--low-evidence-challenger) · [Aggregate results](y23_low_evidence_backtest.json)

**Keep this method in research.** Historical comparisons support further work, especially for players returning after a gap. The largest risks include early draft picks with no recorded week and veterans with no recent history. A good average across many marginal roster spots does not establish reliable results for these groups. No production model, new feed, runtime fallback or private player results are included.

## What was measured

Reconstruct the Week 15 NFL roster in each issue season from 2012 through 2024. Require one dated eligible roster record per GSIS identity at QB, RB, WR or TE. Include reserves and practice squads. Exclude transaction-only records and ambiguous identities. Of the qualifying records, 43 lacked required metadata, leaving 8,712 player-seasons. A single player can contribute to multiple seasons. No selection by fantasy ownership, market price, later participation or future performance.

Use recorded weekly regular-season counting stats through Week 15 and the three preceding full seasons. Recompute the approved core scoring component. Match weekly and full-season aggregates for 2012–2025. Separate presence, volume, points and per-recorded-game rates. An observed zero has a presence flag and a real denominator. A missing observation has neither. Date age to September 1. Use prior facts about draft selection, position, experience and roster status. Exclude missing upstream priors for otherwise ordinary cases from the low-evidence route.

Y2 is the following regular season and Y3 is the season after that. Target realized core points with no credit for players absent from the supported positions in a verified complete target season, including exits. This zero applies only to realized outcomes. Changes of position, missing identity links and historical revisions can affect the result. These are reconstructed cutoffs using corrected releases, without proof of availability of every field on the original date. This study does not validate league-specific rare-event adjustments, valuation or trading.

Train independently for each horizon on all earlier eligible records with **target year strictly before issue year**. Test only low-evidence records. For instance the 2020 issue trains through target 2019, ending with the 2018 Y2 and 2017 Y3 origin seasons. In each fold compare the distribution from 96 randomized regression trees (seed 706, 85% of features, 12 observations per leaf minimum) with observed outcomes for the same position and evidence group. Each tree assigns equal mass across its leaf. Require the resulting mean to reproduce the fitted expectation. The last observed full season in the three-year history, defaulting to zero for this benchmark alone, and a constant zero are additional point controls. None of these are comparisons against an incumbent forecast for the missing players.

## Out-of-time results

| Test | Y2, 2020–24 issues | Y3, 2020–23 issues |
| --- | ---: | ---: |
| Cases | 1,346 | 1,080 |
| Mean realized points | 6.86 | 6.77 |
| Last observed / zero RMSE | 32.34 / 24.73 | 34.89 / 27.16 |
| Peer / model RMSE | 23.55 / 21.23 | 26.27 / 24.57 |
| Peer / model mean absolute error | 12.20 / 9.78 | 12.92 / 10.19 |
| Peer / model CRPS | 6.12 / 5.42 | 6.29 / 5.75 |
| Peer / model Brier score for positive points | .178 / .161 | .156 / .143 |
| Observed / modeled positive points frequency | 25.6% / 27.2% | 20.0% / 21.3% |
| Model 10th–90th percentile coverage | 90.5% | 91.0% |
| Mean interval width in points | 22.85 | 20.95 |

RMSE penalizes large misses. The continuous ranked probability score (CRPS) measures error across the full predictive distribution. Lower is better for both. The model improved both metrics over the position and evidence peer distribution in every test year at each horizon. The high concentration at zero makes the central interval conservative on average. Coverage alone cannot establish calibration. Overlapping player and season observations preclude treating these counts as independent trials.

| Evidence at issue | Y2 cases | Y2 peer / model RMSE | Y3 cases | Y3 peer / model RMSE |
| --- | ---: | ---: | ---: | ---: |
| Current record, gap last year, earlier history | 117 | 39.32 / 32.77 | 92 | 49.39 / 47.98 |
| Experienced with current record only | 116 | 29.72 / 19.88 | 96 | 39.03 / 33.90 |
| No recorded week, some prior history | 513 | 23.36 / 22.51 | 409 | 23.87 / 22.25 |
| No recorded week, drafted rookie | 63 | 45.70 / 43.90 | 50 | 43.77 / 40.13 |
| No recorded week, other rookie | 253 | 6.92 / 6.55 | 205 | 7.66 / 7.65 |
| No recorded week, experienced with no prior record | 284 | 11.82 / 12.30 | 228 | 12.21 / 12.32 |

### Reliability limits and sensitivities

- Removing practice squads from evaluation leaves 592 and 486 cases. Peer / model RMSE was 32.07 / 28.95 and 36.47 / 34.40. Omitting all three status indicators from fitting yielded 21.27 / 24.85 RMSE and 5.47 / 5.83 CRPS on the full samples. Do not assume a live source for these status fields.
- Y2 QB RMSE worsened from 35.93 to 36.23. The model also lost on RMSE for veterans with no records at both horizons. For players with no current week and a 100-point prior season, Y3 bias was −8.84 points across 40 cases.
- Drafted rookies without a recorded week were underestimated by 6.69 and 5.55 points. Modeled positive-scoring frequency was 30.9% against 47.6% for Y2 and 26.0% against 38.0% for Y3. Among top-100 picks the misses grew to 21.41 and 21.92 points with only nine and seven cases.
- **Exploratory follow-up** after seeing that miss used the closest 20 historical draft selections at the same position, including ties, with the same training cutoff. Including players who had produced as rookies overestimated the top-100 group by 84.24 and 51.76 points. Across all drafted cases this comparison had RMSE 54.36 and 42.86. No reweighting or blend was chosen from these results.

Before promotion, seek more dated evidence distinguishing loss of availability from depth-chart role, validate against independent seasons, check player-level calibration and downside for the affected groups, and qualify all inputs and the scoring transformation. Preserve existing valid forecasts. A missing frozen prior, missing identity or unverified feed requires source recovery.

## Reproduction

Use the 45 exact private input files listed in [the hash manifest](../../../scripts/y23_research_sources.json). The offline command checks publisher SHA-256 before parsing. No network, database, roster export or model upload. Python 3.12.14, NumPy 2.5.3 and scikit-learn 1.9.1, one thread.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src:.
python -m scripts.backtest_sparse_y23 "$PRIVATE_INPUTS" > "$PRIVATE_OUTPUT/results.json"
python -m scripts.backtest_sparse_y23 "$PRIVATE_INPUTS" --without-status > "$PRIVATE_OUTPUT/status-blind.json"
cmp "$PRIVATE_OUTPUT/results.json" docs/operations/evidence/y23_low_evidence_backtest.json
```

The primary run before adding draft diagnostics took about 27 seconds and peaked near 278 MiB process RSS in isolation. This is an offline study. No hosted memory or latency claim. The primary metrics stayed identical after adding draft diagnostics. Two complete runs with the extra diagnostic produced byte-identical JSON (SHA-256 `e8bc2266c55af171a5d01b49341155cd8a5b449440af15b105fbaaa36b5b09b8`). The status-blind output had SHA-256 `0f55807545a655c9e1215fde2279f0efaac0a8b67d144c4187e08affb9fdf75e`.

Data credit goes to nflverse / nflfastR and nflverse weekly rosters via NFL Shield v2, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). FSFFL recomputed points, population groups, estimates and diagnostics. [Source details and research restrictions](../SOURCE_RIGHTS_LEDGER.md#2026-12-28--low-evidence-years-23-retrospective-study).
