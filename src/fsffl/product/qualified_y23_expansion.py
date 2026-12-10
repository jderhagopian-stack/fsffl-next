"""Offline qualification of an additive coverage release for the existing Y2/Y3 model.

A coverage release can add players only. It cannot change any approved player's
identity, annual anchors, or workload. It does not read fantasy roster slots,
perform network acquisition, or publish an artifact.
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
    if (captured.season, captured.completed_week, captured.game_count) != (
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
    if (not additions or len(new_identities) != len(additions)
            or len(added_gsis) != len(new_identities)
            or prior_ids & additions or prior_gsis & added_gsis):
        raise ValueError("Expansion must use unique new player identities")
    if len(prior_ids) + len(additions) > 2000:
        raise ValueError("Coverage exceeds the bounded admitted player population")
    released = {(i.gsis_id, i.position) for i in parent.identities}
    before = {(x.gsis_id, x.position): x for x in prior.players if (x.gsis_id, x.position) in released}
    if set(before) != released or any(wk.get(k) != value for k, value in before.items()):
        raise ValueError("Expansion would change approved weekly football evidence")
    required = {(i.gsis_id, i.position) for i in new_identities}
    found = {(a.gsis_id, a.position, a.year_index) for a in new_anchors}
    expected = {(i.gsis_id, i.position, h) for i in new_identities for h in (2, 3)}
    if len(found) != len(new_anchors) or found != expected or not required.issubset(wk):
        raise ValueError("Every added identity requires its own workload and Y2/Y3 anchor pair")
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
