"""Offline qualification of successor inputs for the existing Y2/Y3 model.

A coverage release can add players only. A new completed week replaces workload
for the whole cohort and retains all frozen anchors. Neither path reads roster
slots, performs network acquisition or publishes an artifact.
"""
from dataclasses import replace

from fsffl.forecast.nflverse_weekly_workload import WorkloadCapture
from .qualified_y23_continuity import QualifiedY23Receipt
from .qualified_y23_provider import (
    PACKAGE_FINGERPRINT, AnnualAnchor, QualifiedIdentity, QualifiedProviderInputs,
    _rows_fingerprint,
)


def prepare_qualified_coverage_expansion(
    parent: QualifiedProviderInputs,
    captured: WorkloadCapture,
    new_identities: tuple[QualifiedIdentity, ...],
    new_anchors: tuple[AnnualAnchor, ...],
    *,
    verified_observed_at,
) -> QualifiedProviderInputs:
    """Build a dated superset from qualified inputs; no fitting, provider, or State logic.

    The acquisition operator independently qualifies the supplied asset and game
    receipt before calling. This wrapper checks both captures' comparable horizon
    coordinates and proves that the new complete source agrees for every player
    the parent package covered. Caller must attach exact source qualification
    and official identity evidence when staging the returned package.
    """
    return _successor(parent, captured, new_identities, new_anchors, verified_observed_at, advance=False)


def prepare_qualified_weekly_successor(
    parent: QualifiedProviderInputs, captured: WorkloadCapture,
    new_identities=(), new_anchors=(), *, verified_observed_at,
) -> QualifiedProviderInputs:
    """Require a fresh independently qualified full capture, never splice weekly totals."""
    return _successor(parent, captured, new_identities, new_anchors, verified_observed_at, advance=True)


def _successor(parent, captured, new_identities, new_anchors, verified_observed_at, *, advance):
    prior = parent.workload
    if (not parent.receipt.matches(prior)
            or parent.receipt.owned_package_sha256 != PACKAGE_FINGERPRINT
            or parent.receipt.identity_sha256 != _rows_fingerprint(
                parent.identities, lambda x: x.player_id,
            )
            or parent.receipt.annual_anchor_sha256 != _rows_fingerprint(
                parent.anchors, lambda x: (x.gsis_id, x.position, x.year_index),
            )):
        raise ValueError("Parent intake receipt is invalid for this model")
    if (verified_observed_at.tzinfo is None
            or verified_observed_at.utcoffset() is None
            or verified_observed_at < parent.receipt.captured_at):
        raise ValueError("New coverage must use the actual qualified observation time")
    if advance:
        if (captured.season != prior.season
                or type(captured.completed_week) is not int
                or not prior.completed_week < captured.completed_week <= 18
                or verified_observed_at <= parent.receipt.captured_at
                or captured.asset_sha256 == prior.asset_sha256
                or captured.final_games_receipt_sha256 == prior.final_games_receipt_sha256
                or type(captured.game_count) is not int or captured.game_count <= prior.game_count
                or type(captured.player_week_rows) is not int
                or captured.player_week_rows <= prior.player_week_rows):
            raise ValueError("A later week requires fresh full-season workload and final game receipts")
    elif (captured.season, captured.completed_week, captured.game_count) != (
        prior.season, prior.completed_week, prior.game_count,
    ):
        raise ValueError("Coverage expansion does not advance the weekly coordinate")
    wk = {(x.gsis_id, x.position): x for x in captured.players}
    if len(wk) != len(captured.players) or len(captured.players) > 2000:
        raise ValueError("Duplicate or excessive weekly evidence")
    prior_ids = {x.player_id for x in parent.identities}
    prior_gsis = {x.gsis_id for x in parent.identities}
    additions = {x.player_id for x in new_identities}
    added_gsis = {x.gsis_id for x in new_identities}
    if ((not advance and not additions) or len(new_identities) != len(additions)
            or len(added_gsis) != len(new_identities)
            or prior_ids & additions or prior_gsis & added_gsis):
        raise ValueError("Expansion must use unique new player identities")
    if len(prior_ids) + len(additions) > 2000:
        raise ValueError("Coverage exceeds the bounded admitted player population")
    released = {(i.gsis_id, i.position) for i in parent.identities}
    before = {(x.gsis_id, x.position): x for x in prior.players if (x.gsis_id, x.position) in released}
    if set(before) != released or not released.issubset(wk):
        raise ValueError("Missing previously admitted weekly evidence")
    if advance:
        for key, old in before.items():
            row = wk[key]
            if (type(row.recorded_weeks) is not int or row.recorded_weeks < old.recorded_weeks
                    or row.recorded_weeks - old.recorded_weeks > captured.completed_week - prior.completed_week):
                raise ValueError("Inconsistent weekly history for an admitted player")
    elif any(wk.get(k) != value for k, value in before.items()):
        raise ValueError("Expansion would change approved weekly football evidence")
    required = {(i.gsis_id, i.position) for i in new_identities}
    found = {(a.gsis_id, a.position, a.year_index) for a in new_anchors}
    expected = {(i.gsis_id, i.position, h) for i in new_identities for h in (2, 3)}
    if len(found) != len(new_anchors) or found != expected or not required.issubset(wk):
        raise ValueError("Every added identity requires its own workload and Y2/Y3 anchor pair")
    if advance and any(
        type(row.core_hundredths) is not int or type(row.opportunities) is not int
        or row.opportunities < 0 or type(row.recorded_weeks) is not int
        or not 1 <= row.recorded_weeks <= captured.completed_week
        for row in captured.players
    ):
        raise ValueError("Invalid completed-week workload")
    identities = tuple(sorted((*parent.identities, *new_identities), key=lambda x: x.player_id))
    anchors = tuple(sorted((*parent.anchors, *new_anchors),
                           key=lambda x: (x.gsis_id, x.position, x.year_index)))
    workload = replace(captured, players=tuple(wk[k] for k in sorted(released | required)))
    receipt = QualifiedY23Receipt(
        workload.asset_sha256, workload.final_games_receipt_sha256,
        _rows_fingerprint(identities, lambda x: x.player_id),
        _rows_fingerprint(anchors, lambda x: (x.gsis_id, x.position, x.year_index)),
        parent.receipt.scoring_sha256, PACKAGE_FINGERPRINT, verified_observed_at,
    )
    return QualifiedProviderInputs(workload, receipt, identities, anchors)
