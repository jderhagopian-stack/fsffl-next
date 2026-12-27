# 2027 offseason and draft order

## MANAGEMENT GATE — 2027 offseason and draft integration

Repository `jderhagopian-stack/fsffl-next`, [PR #703](https://github.com/jderhagopian-stack/fsffl-next/pull/703), branch `feature/2027-offseason-integration`. Implementation commit `01bba9a5954e34f6b941869e5aaa27fc1b7c6f23`. The exact review head and Actions receipts belong on the PR after the checkpoint push. Main and the private beta were on `a41893a42c9c2e189be1ac221d2c468946c2f3eb` (#701, Render `dep-dcmk0mavcj2c739offgg`). No hosted refresh, production writes, deployment, new model, infrastructure or merge. Leave #690 and #702 untouched.

## What changed

- Reconciled #690 at `7fd214955de02a3d9dd02cb59cee40edaff17dd5` with #699's locked playoff board and subsequent main. State now owns the single observed order. Weekly, Trade Center, League, Franchise, Explore, Discovery and pick-location readers consume it. Historical trades keep their original evaluation context.
- Verify the saved account, year, league, effective scoring and lineup rules, cutoff and championship field. Confirm matching final Max PF only with a later scored leg. Corrections reopen the order. Use verified playoff exits and the saved tiebreaks. Leave unsupported rules and unresolved ties open. Preserve the placement-game path.
- Explicit same-slot carry is required for derived later rounds. The [accepted Weekly rule](../workstreams/WEEKLY_PLAYOFF_EDITION_20261215.md#approved-semifinal-standard) for the one existing edition is constrained by a one-way match on league, year, account and rule revision. A different revision needs its own confirmation. Never infer carry from another year's board. Validate the upcoming linear board from the existing Sleeper draft feed. A conflicting position blocks exact pricing.
- Preserve the three-class window and spent-pick exclusions. On renewal map original rosters through the direct predecessor and saved rule revision. Obtain current ownership from the new league. The existing 2026 release fails the 2027 evaluation calendar check as intended.
- Value uses published, compatible slot points independently on both horizons. The confirmed slot leaves the economic estimate preliminary. Unresolved supported simulations and later-year neutral priors retain their existing paths. Market Capital remains separate.
- No new provider call, simulation, job or per-pick database request. New States persist scoring receipts through the existing checkpoint. For a pre-upgrade close, stream at most four recent predecessor snapshots on activation using the existing history store. Stop at a correction or missing evidence. The private read-time witness never mutates an existing publication or enters shared history. GETs reuse the resolved State. Cached inventory overlays require matching State, league, generation, pick and owner.

## Evidence

| Check | Result |
| --- | --- |
| Saved private edition through Week 15 | Two distinct scored weeks matched. Repeated reads of the same scoring leg alone did not qualify. All 36 rights matched the previously approved issue across three rounds. 22 had changed holders. |
| Available positions | Six non-playoff and two playoff origins per round. 24 settled, including 14 transfers. 12 remain open pending playoff results. No official next-year board in that edition. |
| Native release | Prior next-year pricing was unavailable without a matching projection. All 48 new horizon references agreed with the bound released slot points without simulation. Unavailable cells stay empty. The named ledger and populated captures are private. |
| Controlled complete season | 12 origins across three rounds, 36/36 expected slots with the upcoming board withheld. Conflicting, partial, duplicate, foreign and unsupported boards tested. |
| Controlled trade | A transferred first changed from 110.67 Three-Year and 186.00 Career to 14.28 and 24.00 at 1.02 in synthetic units. Checked both sides, cut adjustment and final disposition. No saved league offer was submitted. |
| Cold restoration | Prior publication identity preserved. Repeated reads did not rescan history. Corrected totals, scope changes, missing releases, renewal and exercised picks covered. |
| Local checks | Python 3.11 focused selection passed 651, skipped 3. Both skipped Chromium cases passed when rerun with Playwright. The isolated PostgreSQL case was unavailable locally. The 50,000-run simulation digest passes under workflow Python 3.11. Local Python 3.12 differs on both base and candidate. No golden or model change. |
| Local presentation | Populated isolated Chromium at 320, 390, 430 and 1280 CSS pixels. Checked all rounds, current holder, Franchise details and Trade Center search by slot and origin. No hosted sign-in or physical iPhone verification. |

The key repeatable controls are in `tests/test_offseason_draft_integration.py`, `tests/test_settled_draft_order.py`, `tests/test_weekly_report.py` and `tests/test_atlas_edition_navigation.py`. Keep all real owner, league, and private release data outside source control and CI.

## Promotion conditions

The 6/6 and 12/12 independent historical comparisons were recorded on #611. The accessible saved snapshots covered 2026 only. The historical archive lacked the original 2025 final Max PF and scored bracket inputs. The provider request was blocked by the Cloud proxy. The controlled full-season replay cannot establish the missing historical result. Repeat using the original dated evidence with the official board withheld during inference, then compare slots and holders with the board.

Hold release pending the historical repeat, exact-head CI and Stable full suite, and explicit owner approval. Verify the signed-in beta only under a separately authorized release. The prior live commit remains the rollback reference.

## Exact head checks

This receipt supersedes the pending software checks above. [PR #703](https://github.com/jderhagopian-stack/fsffl-next/pull/703) at a690cc52738ca2c9d8720bd32b583ef308b30f17 remains open and unmerged. Main and Render are unchanged. The GitHub PR body carries the same validation results without moving the tested head.

## Candidate checks

Tested head `a690cc52738ca2c9d8720bd32b583ef308b30f17`, based on `a41893a42c9c2e189be1ac221d2c468946c2f3eb`. [CI / test](https://github.com/jderhagopian-stack/fsffl-next/actions/runs/52122958449), [Stable full suite / full-suite](https://github.com/jderhagopian-stack/fsffl-next/actions/runs/52122973127) and [Weekly PDF](https://github.com/jderhagopian-stack/fsffl-next/actions/runs/52122958436) passed. Both Stable head checks passed. Ten workflows succeeded on this SHA. The earlier skipped draft job is excluded.

- The exact-head Python 3.11 focused rerun passed **654 tests with zero skipped**, including Playwright and an isolated local PostgreSQL 16 test cluster that was shut down after testing. This supersedes the earlier local skips in the [implementation checkpoint](https://github.com/jderhagopian-stack/fsffl-next/blob/a690cc52738ca2c9d8720bd32b583ef308b30f17/docs/operations/evidence/2027_draft_integration.md). The separate local Python 3.12 simulation baseline difference reproduces on main.
- Populated local Chromium at 320, 390, 430 and 1280 CSS pixels. The saved publication matched the accepted Weekly, including the origin and holder in every round. The immediately preceding same-leg retrieval failed to confirm on its own. The prior distinct scored leg confirmed the close. Checked all rights in Owner and Discovery, with both horizon values where supported. A local pick-only comparison used saved positions, the bound release and matching scale metadata. Both parties' sent and received references agreed, with no mandatory cuts. The final recommendation pathway was exercised on controlled inputs. No signed-in candidate or physical iPhone check.
- No hosted refresh or writes. Local medians across 24 in-memory repetitions were 0.7 ms for resolving 108 rights and 1.7 ms for native pricing. These timings exclude database and network time.

**Recommendation • Hold release** until the original 2025 closeout can be replayed against the withheld board and the owner approves. Keep main and the beta on the reviewed prior release.

## Owner decision on the historical repeat

The owner removed the historical replay as a release prerequisite for #703. The independent 2025 comparison remains unverified on this candidate. The recommendation is GO for private beta on explicit merge and deployment authorization. This supersedes the earlier hold. No scoring, model, evidence or pricing requirement changes.

Rechecked candidate `a690cc52738ca2c9d8720bd32b583ef308b30f17` against unchanged base and live #701 `a41893a42c9c2e189be1ac221d2c468946c2f3eb` (Render `dep-dcmk0mavcj2c739offgg`). All ten executed GitHub workflows succeeded. Both head checks passed on Stable 52122973127. No merge, deployment, forced refresh or data changes.

After the next normal publications, check the two semifinal exits for 09 and 10 under the applicable tiebreaks. After the verified final, check the runner-up at 11 and the champion at 12. For each, verify the original position and the current holder separately in all three rounds against the saved evidence. Keep disputed positions and incompatible prices withheld.

## December 27 · Private beta release

The owner authorized release after waiving the independent 2025 historical repeat. The waiver covers the historical replay only. The original archived comparison still belongs to #611. All evidence, pricing and trading guards remain in force.

- [PR #703](https://github.com/jderhagopian-stack/fsffl-next/pull/703) on `feature/2027-offseason-integration` passed 654 local focused tests, [CI](https://github.com/jderhagopian-stack/fsffl-next/actions/runs/52122958449) and [Stable full suite](https://github.com/jderhagopian-stack/fsffl-next/actions/runs/52122973127) on `a690cc52738ca2c9d8720bd32b583ef308b30f17`. GitHub verified the exact head before and after testing. All ten executed workflows passed. The skipped draft run is excluded.
- Merged as [`a47c70a7c03a87cddc3a5f609f04b0425ee832fe`](https://github.com/jderhagopian-stack/fsffl-next/commit/a47c70a7c03a87cddc3a5f609f04b0425ee832fe) with an identical tree to the tested head. [Render deployment `dep-dcoil956e07s73auhb2g`](https://dashboard.render.com/web/srv-dae6k7vqj5pc73af7bt0/deploys/dep-dcoil956e07s73auhb2g) reported that commit live at 2026-12-27T15:12:45.801491Z. Rollback reference is #701 `a41893a42c9c2e189be1ac221d2c468946c2f3eb`, Render `dep-dcmk0mavcj2c739offgg`.
- On the [existing private beta](https://fsffl-next-private-beta.onrender.com/), health returned HTTP 200 and the four hosted League, Franchise, Trade Center and Settings scripts matched the release byte for byte. The unauthenticated home page returned 401. Signed-in behavior and physical iPhone Safari remain unverified on this deployment. No manual refresh, database operation, model release or infrastructure change.
- Follow positions 09 and 10 after verified semifinal exits and 11 and 12 after the verified final. Compare the original franchise, holder and exact status in every round against each normal publication. Preserve missing or conflicting evidence.

### Charter review

State owns position evidence. Value reads released, compatible slot estimates separately for Three-Year and Career. The product keeps market values, native estimates and bilateral Decision distinct. Position evidence never upgrades the preliminary economics label. The rules preserve historical information boundaries, account scope and the annual compatibility check. The release adds no provider calls or new simulation for known slots. Earlier tests covered restored editions, corrections, identity, transfers, partial and conflicting boards, rollover and exercised rights.

One temporary exception to fully league-independent configuration remains in `src/fsffl/state/closing_draft_order.py`. The accepted same-slot rule for a pre-upgrade saved edition has a narrow code exception scoped to one league, account, season and revision. Explicit settings take precedence. Do not extend that exception to another league or year. Move the evidence into the normal saved setting on the next approved rules update and verify another league with different rules. Never silently edit a saved league.

For subsequent releases record the controlling source, point-in-time and uncertainty checks, league portability, resource effect, and consumer and regression evidence alongside any exception. The first follow-up is to reconcile the separate #702 player drill-down with the released asset versions and preserve navigation state. The next analytical priority is explaining which uncovered players can actually change projected lineups, dynasty ranks or trade advice.
