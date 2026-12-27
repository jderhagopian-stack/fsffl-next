from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from fsffl.forecast.nflverse_weekly_workload import Workload, WorkloadCapture
from fsffl.product.qualified_y23_continuity import QualifiedY23Receipt
from fsffl.product.qualified_y23_expansion import prepare_qualified_coverage_expansion
from fsffl.product.qualified_y23_provider import (
    PACKAGE_FINGERPRINT, AnnualAnchor, QualifiedIdentity, QualifiedProviderInputs,
    _rows_fingerprint,
)


def inputs():
    first = QualifiedIdentity("00-0000001", "sleeper:player:1", "QB")
    second = QualifiedIdentity("00-0000002", "sleeper:player:2", "RB")
    as_of = datetime(2026, 12, 9, tzinfo=UTC)
    previous = Workload("00-0000001", "QB", 15000, 317, 13)
    additional = Workload("00-0000002", "RB", 10000, 175, 12)
    first_rows = tuple(AnnualAnchor(first.gsis_id, first.position, i, 2025, True, 23.5)
                       for i in (2, 3))
    second_rows = tuple(AnnualAnchor(second.gsis_id, second.position, i, 2025, True, 22.5)
                        for i in (2, 3))
    initial = WorkloadCapture(2026, 13, "a"*64, "b"*64, 193, 4327, (previous,))
    widened = replace(initial, asset_sha256="c"*64, final_games_receipt_sha256="d"*64,
                      players=(additional, previous))
    receipt = QualifiedY23Receipt(
        initial.asset_sha256,initial.final_games_receipt_sha256,
        _rows_fingerprint((first,), lambda x: x.player_id),
        _rows_fingerprint(first_rows, lambda x: (x.gsis_id,x.position,x.year_index)),
        "e"*64, PACKAGE_FINGERPRINT, as_of,
    )
    return (QualifiedProviderInputs(initial, receipt, (first,), first_rows),
            widened, (second,), second_rows, as_of+timedelta(hours=4))


def test_expand_coverage_does_not_depend_on_fantasy_roster_or_ownership():
    # The entire assembly interface is football evidence. There is no State,
    # fantasy league roster, ownership, or slot input to perturb.
    parent, workload, identities, anchors, observed = inputs()
    result = prepare_qualified_coverage_expansion(parent,workload,identities,anchors,
                                                 verified_observed_at=observed)
    assert result.identities == (*parent.identities,*identities)
    assert result.anchors == (*parent.anchors,*anchors)
    assert result.workload.players[0] == parent.workload.players[0]
    assert result.receipt.scoring_sha256 == parent.receipt.scoring_sha256
    assert result.receipt.captured_at == observed
    assert result.receipt.matches(workload)
    assert not result.receipt.matches(parent.workload)


@pytest.mark.parametrize("fault, message", [
    ("early","actual qualified observation"),
    ("wrong_week","weekly coordinate"),
    ("duplicate_identity","unique new player"),
    ("anchor_missing","own workload and Y2/Y3 anchor pair"),
    ("weekly_changed","change approved weekly"),
    ("tampered_parent","Parent intake receipt"),
])
def test_additive_coverage_rejects_input_replacement(fault,message):
    parent, work, ids, anchors, observed = inputs()
    if fault=="early":
        observed=parent.receipt.captured_at-timedelta(hours=1)
    elif fault=="wrong_week":
        work=replace(work,completed_week=14)
    elif fault=="duplicate_identity":
        ids=(*ids,*parent.identities)
    elif fault=="anchor_missing":
        anchors=anchors[:-1]
    elif fault=="weekly_changed":
        work=replace(work,players=(work.players[0],replace(work.players[1],opportunities=318)))
    elif fault=="tampered_parent":
        parent=replace(parent,anchors=parent.anchors[:-1])
    with pytest.raises(ValueError,match=message):
        prepare_qualified_coverage_expansion(parent,work,ids,anchors,verified_observed_at=observed)


def test_weekly_advance_keeps_frozen_anchors_and_cannot_drop_admitted_players():
    from fsffl.product.qualified_y23_expansion import prepare_qualified_weekly_successor
    parent, work, ids, anchors, observed = inputs()
    advanced = replace(work, completed_week=15, game_count=224, player_week_rows=5100)
    result = prepare_qualified_weekly_successor(parent, advanced, verified_observed_at=observed)
    assert result.anchors == parent.anchors
    assert result.identities == parent.identities
    assert result.workload.players == parent.workload.players
    assert result.receipt.matches(advanced)
    for invalid in (
        replace(advanced, asset_sha256=parent.workload.asset_sha256),
        replace(advanced, final_games_receipt_sha256=parent.workload.final_games_receipt_sha256),
        replace(advanced, completed_week=13), replace(advanced, completed_week=12),
        replace(advanced, game_count=193), replace(advanced, season=2027),
        replace(advanced, players=work.players[:1]),
        replace(advanced, players=(replace(work.players[1], recorded_weeks=5),)),
        replace(advanced, players=(replace(work.players[1], recorded_weeks=16),)),
        replace(advanced, players=(replace(work.players[1], opportunities=-1),)),
    ):
        with pytest.raises(ValueError):
            prepare_qualified_weekly_successor(parent, invalid, verified_observed_at=observed)
    with pytest.raises(ValueError):
        prepare_qualified_weekly_successor(parent, advanced, ids, anchors[:1], verified_observed_at=observed)
