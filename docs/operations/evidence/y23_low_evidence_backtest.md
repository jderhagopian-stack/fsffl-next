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

Use the 45 original private input files listed in [the hash manifest](../../../scripts/y23_research_sources.json). The additional 2025 roster and 2026 stats are only needed for the later availability study. The offline command checks publisher SHA-256 before parsing. No network, database, roster export or model upload. Python 3.12.14, NumPy 2.5.3 and scikit-learn 1.9.1, one thread.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=src:.
python -m scripts.backtest_sparse_y23 "$PRIVATE_INPUTS" > "$PRIVATE_OUTPUT/results.json"
python -m scripts.backtest_sparse_y23 "$PRIVATE_INPUTS" --without-status > "$PRIVATE_OUTPUT/status-blind.json"
cmp "$PRIVATE_OUTPUT/results.json" docs/operations/evidence/y23_low_evidence_backtest.json
```

The primary run before adding draft diagnostics took about 27 seconds and peaked near 278 MiB process RSS in isolation. This is an offline study. No hosted memory or latency claim. The primary metrics stayed identical after adding draft diagnostics. Two complete runs with the extra diagnostic produced byte-identical JSON (SHA-256 `e8bc2266c55af171a5d01b49341155cd8a5b449440af15b105fbaaa36b5b09b8`). The status-blind output had SHA-256 `0f55807545a655c9e1215fde2279f0efaac0a8b67d144c4187e08affb9fdf75e`.

Data credit goes to nflverse / nflfastR and nflverse weekly rosters via NFL Shield v2, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). FSFFL recomputed points, population groups, estimates and diagnostics. [Source details and research restrictions](../SOURCE_RIGHTS_LEDGER.md#2026-12-28--low-evidence-years-23-retrospective-study).

## Does a player's history of inactive and reserve listings help?

**Do not adopt this change.** Extra weekly status counts improved the distribution score slightly in both full-season tests but increased point error. The independent partial-year test gave mixed support. There are too few early picks without recorded offense to judge them confidently.

### Comparable records

The first study used the Week 15 snapshot. The new fit adds counts of weeks with a usable status, active, inactive, reserve and development listings. Only unambiguous player-weeks through Week 15 count. Inactivity and reserve denote listings. The cause of absence is unknown. At least eight such weeks define each sustained-status diagnostic. No assumption about bye weeks or missing observations.

Earlier roster samples, including 2002, 2006, 2009, 2011 and 2018, lack comparable inactive reporting. Require all four major categories in the issue snapshot and use 2019 onward for the matched models. Require two settled training origins for each horizon. Y2 covers 2023 and 2024 issues, Y3 only 2023. For context the original method and peer distribution use all earlier eligible years starting in 2012. Only the last two columns isolate the effect of the added counts. All columns within a row use the same test subjects.

Each cell gives point error (RMSE) / distribution error (CRPS). Lower values are better.

| Outcome | Cases | Peer | Original | 2019 onward | 2019 onward with weekly counts |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full season Y2 | 521 | 17.188 / 4.563 | 14.866 / 3.975 | 15.184 / 4.059 | 15.253 / 4.053 |
| Full season Y3 | 255 | 13.749 / 3.920 | 12.188 / 3.611 | 11.851 / 3.540 | 11.875 / 3.523 |
| 2026 through Week 15, from 2025 | 267 | 17.284 / 4.298 | 13.962 / 3.428 | 13.737 / 3.405 | 13.634 / 3.379 |
| 2026 through Week 15, from 2024 | 266 | 13.067 / 3.216 | 11.483 / 2.958 | 12.163 / 3.039 | 12.098 / 3.034 |

The second test withheld all 2026 outcomes until both fits were made. Each training target also ends at Week 15. The independently verified 224-game receipt and the pinned weekly stats must match before any outcomes are scored. These two horizons share one outcome year and can include the same players. Do not combine them as independent seasons, grade full-year forecasts against partial totals or extrapolate the remaining games.

### Where it breaks

- Among players without a recorded week, adding the counts reduced full-season RMSE for sustained inactive listings from 16.82 to 16.36 (25 cases) and 11.67 to 10.77 (10). It increased RMSE for sustained reserve listings from 20.40 to 20.46 (77) and 7.19 to 7.48 (43).
- Top-100 drafted rookies with no recorded week numbered just three and one in the full-year tests. The additional 2026 test has only one and two. Even the direction of average error varies. There is no evidence for a blanket correction.
- The original model continued to beat peers for returners on both partial horizons. Y2 RMSE was 16.91 against 26.08 (30 cases) and Y3 was 10.55 against 16.98 (25). Added history lost to its matched control for returners in both full-season tests. A simple one-size-fits-all expansion would obscure these differences.

### Reproduce the second study

Use the same environment and the two additional hash-pinned assets. Keep the independently verified factual game list in `finals.json` in the private input directory. Its sorted normalized game keys must match the independently pinned digest. No provider fetches. All individual observations stay outside the repository. Group diagnostics overlap.

```sh
python -m scripts.check_sparse_availability "$PRIVATE_INPUTS" > "$PRIVATE_OUTPUT/availability.json"
sha256sum "$PRIVATE_OUTPUT/availability.json"
```

Two runs produced `4b22ef731d4377b3b93c7ca94039dbd5fb2d40174b7532fd741af73af8d2787d`. Replaying the original study after sharing its historical input reader still reproduced the checked-in aggregate JSON byte for byte. No forecast authority or live release changed.
