# Franchise Intelligence

The private beta baseline is PR #654, commit `90e930f21b734a7cbc16e7132b2e882c2abc4002`. The development branch adds the optional `franchise_intelligence` surface to the existing account-scoped atomic presentation publication. Managed team, league, State, generation and schema version determine which edition a reader can open. An older publication can still restore its existing surfaces. A missing assessment yields an explicit unavailable response. Reading the assessment loads one published artifact and starts zero Forecast, Simulation or Search jobs.

## Race, lineup and strategy

The publication carries separate qualification, championship and regular-season first-place probabilities from matching Simulation. Record bounds use completed head-to-head games, strict inequalities, half-credit for ties and a complete schedule. When only a settings-derived postseason format exists, the product labels the rule assumption. A zero-frequency simulation outcome alone cannot prove elimination.

A versioned alternative to the existing quartile policy requires positive qualification support and positive first-place support for its upper race band. Incumbent Search and Decision retain their existing classifier version, available lanes and explicit instructions. Team Utility owns both policy versions. A race band describes this season. It has no authority over an owner's intent. The assessment records a declared posture only for the managed franchise when supplied. The current version makes no behavioral inference.

Annual projections use the existing optimizer on the actual roster and league slots. Year one accepts only a matching canonical full-season window in connected-league points. Years two and three use the matching Forecast contract's annual points, independently reoptimizing the lineup each year. Consumed player forecasts, source vintage, unavailable starters and uncovered active reserves accompany the estimates. Required slots, flex eligibility, IR and taxi availability all follow Team Utility. Users can inspect the players and points behind each year. Where all selected players have dispersion evidence, the sum of marginal standard deviations bounds the possible lineup standard deviation. Forecast does not supply the joint player-outcome distribution required for a calibrated lineup prediction interval.

Every baseline holds the roster fixed. Confirmed pick rights are an inventory, with no speculative points attached. Transaction simulations still own conditional current-season outcomes. Three-year and Career marginal contributions retain their independent Value scales. Historical outcomes come from the existing [Historical Intelligence workstream](HISTORICAL_INTELLIGENCE_FOUNDATION_20261101.md) and its [provider-neutral replay](HISTORICAL_PROVIDER_NEUTRAL_REPLAY_20261103.md).

## Populated evidence

The retained November 26 private edition has 12 superflex teams, nine starting slots and 333 covered players in each of the two future Forecast years. All 36 annual team lineups filled their slots. Four teams had coverage for every active roster player in each year. Eight had uncovered reserves, so a complete-field rank was withheld. Three teams could be eliminated by record under the league's settings-derived postseason rules. The original three-year panel took approximately 0.16 seconds to compose on the local replay machine. Large formats have a bounded background computation allowance. These timings describe this fixture and environment.

For one managed franchise, current probabilities were 97.13% for qualification, 19.38% for a title and 3.03% for finishing first in the regular season. Its fixed-roster annual lineup projections were 1,997, 1,652 and 1,365 points. The current year's source was the preserved preseason baseline. Those numbers describe the existing roster's projected production. Open-market acquisitions and future draft outcomes can change the trajectory.

### Historical controls

The existing historical scoring-rank publication supplied linked seasons with matching scoring-basis fingerprints. Prior slot scoring rank had mean absolute error of 3.50 ranks in 2023 and 3.83 in 2025. The field midpoint scored 3.00 in both 12-team cohorts. The change of rules between 2023 and 2024 excluded that transition. The comparison is at the franchise slot level.

The November edition also supports an out-of-sample week-12 check against the subsequent, separately observed State. Across six matchups the governed weekly win probability had Brier score 0.203, compared with 0.250 for an even chance. Across 12 teams the weekly scoring forecast had mean absolute error 17.66 points, compared with 17.33 for each team's prior scoring average. Neither benchmark validates future annual lineup accuracy. The retained editions do not pair earlier annual player projections, legal rosters and scoring rules with two or three subsequently completed target seasons. Future title probabilities and unified dynasty power rankings have no validated basis here.

### Paired Search results

Each native first-slice query used an 80-candidate limit, eight screens, one exact confirmation, the same frozen league edition, owner direction and existing model budgets. The alternative interleaved incumbent lanes with partner investigations suggested by the assessment while preserving all lanes. Both policies returned the following results, with displayed medians rounded.

| Requested position and objective | Shortlisted | Distinct incoming player groups | Partners | Median starter delta | Median 3-year cut | Median 3-year net | Median Career net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| WR, three years | 4 | 6 | 5 | −1.26 | 79.2 | +112.9 | −459.1 |
| RB, Career | 2 | 4 | 4 | −1.13 | 0 | +22.1 | +90.4 |
| QB, current | 0 | 8 | 6 | +0.94 | 0 | −211.6 | −106.1 |

All three pairs returned zero confirmed mutual benefits. Net contribution includes obligatory cuts on its own horizon. These three queries demonstrate no improvement from partner prioritization. They do not test all proposed strategic objectives. The alternative runs only in the [offline benchmark](../../../scripts/benchmark_franchise_assessment.py). Promotion requires stronger evidence of decision usefulness and independent league coverage. Historical calibration, conditional draft scenarios, multi-season title estimates and explicit validation of additional strategic rules remain open.

## Development acceptance

Draft [#656](https://github.com/jderhagopian-stack/fsffl-next/pull/656) contains the executable milestone at `aaae32f899747d19a274eac66460a10122eab87f` on `feature/franchise-intelligence`. The final regression selection passed 538 tests covering the altered consumers, Team Utility, post-trade Simulation, Atlas, reports, private publication continuity, Search and Studio. A cold-store test restored the optional surface and rejected a changed account, managed team and generation. On the populated November edition, the finished panel occupied 68,219 compact JSON bytes and took about 0.17 seconds to compose locally. State identity is fingerprinted once per immutable runtime context.

At 390 and 1,440 CSS pixels, Chromium opened the same nine selected starters per annual lineup from HQ, Trade Explorer and Atlas with one assessment request across the three screens. The completed trade flow preserved both rosters, independently reconciled required cuts on both valuation horizons, and opened both participants’ pre-trade assessments. The Atlas race map and draft-capital drawer inspect a selected franchise. Player Intelligence and the pre-drop reader expose the selected player’s role each year. Changing or clearing the selected drop updates the reader. Studio's two prospective axes accept only complete rosters for the requested year. The replay opened a four-franchise scatterplot of 2027 and 2028 points. Current team reports, What If and linked owner dossiers use the shared edition. Older championships and historical publications retain their original evidence.

Two synthetic configuration checks independently reconciled every selected starter and lineup total across eight single-QB and fourteen superflex franchises. The real populated research is from one league. The separately referenced Franchise Intelligence Development Handoff was unavailable in the workspace at this checkpoint. Reconciliation to its additional requirements remains open. Signed-in hosted continuity, an independent real league and physical Safari also remain open. This branch has no deployment approval.

The populated team-report check also verified that the assessment binds to the nested Analytics context in the published team view. The original report generation and State must both match before its annual lineups appear.
