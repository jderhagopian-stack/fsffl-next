# FSFFL 2027 rookie rights • read-only readiness check

The saved provider snapshot is from December 9, 2026 at 22:01 UTC. The December 14 saved session still used that snapshot. The latest matching publication checked was December 12, with State prefix `4e11a0ff9326`. This is a snapshot assessment. No live refresh or write was performed.

All 36 rights are in the verified 108-pick inventory. **22 are held by another franchise.** Numbers identify original and holding Sleeper roster IDs within FSFFL. Each row is keyed by draft year, round and original roster. A dash means unavailable, never zero. Intrinsic columns are Three-Year / Career.

**W13** applies to every row. Week 13 is the last completed week available, the configured cutoff is 14, the championship field is absent and the saved inventory has no official 2027 slots. The account uses Max PF, record / head-to-head / points for, and playoff elimination. There are no matching simulated position distributions. Both before and after, native pricing is unavailable. Market Capital is separate. The saved custom policy does not explicitly confirm identical slots across rounds. For rounds two and three, that also requires the linear-order setting or validated 2027 linear board evidence.

| Origin | Round | Holder | Slot | Status | Basis | Previous 3Y / Career | Revised 3Y / Career |
|---:|---:|---:|---|---|---|---|---|
| 1 | 1 | 1 | — | Pending | W13 | — / — | — / — |
| 1 | 2 | 1 | — | Pending | W13 | — / — | — / — |
| 1 | 3 | 4 | — | Pending | W13 | — / — | — / — |
| 2 | 1 | 5 | — | Pending | W13 | — / — | — / — |
| 2 | 2 | 2 | — | Pending | W13 | — / — | — / — |
| 2 | 3 | 2 | — | Pending | W13 | — / — | — / — |
| 3 | 1 | 3 | — | Pending | W13 | — / — | — / — |
| 3 | 2 | 3 | — | Pending | W13 | — / — | — / — |
| 3 | 3 | 4 | — | Pending | W13 | — / — | — / — |
| 4 | 1 | 1 | — | Pending | W13 | — / — | — / — |
| 4 | 2 | 4 | — | Pending | W13 | — / — | — / — |
| 4 | 3 | 4 | — | Pending | W13 | — / — | — / — |
| 5 | 1 | 7 | — | Pending | W13 | — / — | — / — |
| 5 | 2 | 9 | — | Pending | W13 | — / — | — / — |
| 5 | 3 | 7 | — | Pending | W13 | — / — | — / — |
| 6 | 1 | 10 | — | Pending | W13 | — / — | — / — |
| 6 | 2 | 3 | — | Pending | W13 | — / — | — / — |
| 6 | 3 | 3 | — | Pending | W13 | — / — | — / — |
| 7 | 1 | 7 | — | Pending | W13 | — / — | — / — |
| 7 | 2 | 7 | — | Pending | W13 | — / — | — / — |
| 7 | 3 | 6 | — | Pending | W13 | — / — | — / — |
| 8 | 1 | 3 | — | Pending | W13 | — / — | — / — |
| 8 | 2 | 7 | — | Pending | W13 | — / — | — / — |
| 8 | 3 | 9 | — | Pending | W13 | — / — | — / — |
| 9 | 1 | 1 | — | Pending | W13 | — / — | — / — |
| 9 | 2 | 9 | — | Pending | W13 | — / — | — / — |
| 9 | 3 | 9 | — | Pending | W13 | — / — | — / — |
| 10 | 1 | 1 | — | Pending | W13 | — / — | — / — |
| 10 | 2 | 4 | — | Pending | W13 | — / — | — / — |
| 10 | 3 | 6 | — | Pending | W13 | — / — | — / — |
| 11 | 1 | 5 | — | Pending | W13 | — / — | — / — |
| 11 | 2 | 5 | — | Pending | W13 | — / — | — / — |
| 11 | 3 | 5 | — | Pending | W13 | — / — | — / — |
| 12 | 1 | 4 | — | Pending | W13 | — / — | — / — |
| 12 | 2 | 12 | — | Pending | W13 | — / — | — / — |
| 12 | 3 | 12 | — | Pending | W13 | — / — | — / — |

## Evidence and controls

* The private bounded-provisional release `502f20df1bbe` matched the pinned identity, scope, release time and effective 2026 league format and scoring. The 2027 draft is covered for **2026 evaluation**. On rollover, a 2027 evaluation cannot use this release. A confirmed position may remain visible without a compatible price.
* An isolated control used the saved holder map and effective rules with synthetic finishes and explicit linear carry. All 36 holder checks and 72 direct comparisons to the private release's slot points passed without simulation. The control values are deliberately excluded from the ledger.
* In the two-team regression, the beta-origin first has 75% weight on slot one and 25% on slot two. Its projected 110.67 / 186.00 becomes 14.28 / 24.00 at official 1.02. Alpha holds and sends that right to beta for b1. The same amount appears on both ledgers, alpha's mandatory a1 cut reduces the adjusted delta and native completion reaches final disposition. A separate four-team case completes a two-way exchange of transferred rule-settled picks without position simulations. These are test prices, not FSFFL forecasts.
* [PR #611](https://github.com/jderhagopian-stack/fsffl-next/pull/611) reported six of six non-playoff and twelve of twelve full-field matches with the board withheld. Its [checkpoint](https://github.com/jderhagopian-stack/fsffl-next/blob/ea0705e1b32323c6c7898ce74828194a9ea3752d/docs/operations/workstreams/MARKET_DISCOVERY.md) describes the original test. This run recovered the 2026 board and 2025 season records. With that board withheld and the repository's controlled playoff tree and scores, origins 9, 2, 1, 5, 12 and 8 resolved to 7–12 respectively, all matching the board. All six non-playoff slots stayed unavailable with no Max PF. This is a partial control only. The prior raw final Max PF, bracket and score archive was absent from accessible snapshots, and direct Sleeper reads returned HTTP 403. The independent full historical repeat remains open. Do not derive Max PF from board order.
* The new 12-team control in `tests/test_settled_draft_order.py` exercises all 36 slots, withholding without carry, the subsequent board and contradictory evidence. The real Trade Center picker was rendered in Chromium with the controlled browser payload and product styles. At 375, 390 and 430 CSS pixels the transferred second showed 2027 2.01 and Team 3 as origin. Before confirmation it showed Round 2 and provisional 2.01 with the reason. Neither row overflowed horizontally. Physical-device and hosted checks are outside this local test.

**Recommendation** — Hold release pending the original historical replay, stable-head checks and owner review. Confirm the carries-across-rounds rule before relying on later-round settlement without a board. No production or model changes were applied.
