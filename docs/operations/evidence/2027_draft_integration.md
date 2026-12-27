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
