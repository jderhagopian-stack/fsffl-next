from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS

import pytest

from fsffl.persistence.contracts import canonical_fingerprint
from fsffl.product import qualified_y23_coverage_seed as mod
from fsffl.product.qualified_y23_continuity import FLAG
from fsffl.product.qualified_y23_coverage_authority import verified_successor
from fsffl.product.qualified_y23_expansion import prepare_qualified_coverage_expansion
from fsffl.state.models import Position
from tests.test_qualified_y23_expansion import inputs


def test_bounded_coverage_transport_ties_to_parent_and_exact_owner_state(monkeypatch):
    parent, workload, new_ids, anchors, observed = inputs()
    now = datetime(2026,12,10,tzinfo=UTC)
    monkeypatch.setattr(mod,"utc_now",lambda:now)
    monkeypatch.setattr(mod,"offense_scoring_policy",lambda _:(parent.receipt.scoring_sha256,{}))
    monkeypatch.setenv(FLAG,"1")
    monkeypatch.setenv("FSFFL_BETA_USERNAME","owner")
    scope = dict(owner_fingerprint=canonical_fingerprint("owner"), league_id="league",state_id="state",
        season=2026,completed_week=13,scoring_sha256=parent.receipt.scoring_sha256,
        prior_forecast_fingerprint="f"*64, expires_at=(now+timedelta(hours=3)).isoformat())
    env, sha=mod.build_coverage_capsule(parent,workload,new_ids,anchors,
        verified_observed_at=observed, authorized_scope=scope, source_decision_sha256="1"*64)
    monkeypatch.setenv(mod.DELTA_ENV,env)
    monkeypatch.setenv(mod.DELTA_SHA_ENV,sha)
    state=NS(state_id="state",completed_through_week=13,league=NS(league_id="league",season=2026,rules={}))
    runtime=NS(user_id="owner",league_state=state)
    assert mod.read_coverage_capsule(runtime,"b"*64) is None
    runtime.user_id="other"
    assert mod.read_coverage_capsule(runtime,"f"*64) is None
    runtime.user_id="owner"
    state.state_id="other"
    assert mod.read_coverage_capsule(runtime,"f"*64) is None
    state.state_id="state"
    body=mod.read_coverage_capsule(runtime,"f"*64)
    assert mod.capsule_matches_issue(runtime, "f"*64, body, now)
    assert not mod.capsule_matches_issue(runtime, "f"*64, body, now+timedelta(hours=3))
    assert not mod.capsule_matches_issue(runtime, "f"*64, body, observed-timedelta(seconds=1))
    assert len(body["capture"]["players"])==1
    expected=prepare_qualified_coverage_expansion(parent,workload,new_ids,anchors,verified_observed_at=observed)
    assert mod.materialize_coverage_capsule(parent,body)==expected
    with pytest.raises(ValueError,match="immutable parent"):
        mod.materialize_coverage_capsule(parent,{**body,"parent_receipt":"a"*64})
    monkeypatch.setenv(mod.DELTA_SHA_ENV,"2"*64)
    with pytest.raises(ValueError,match="digest mismatch"):
        mod.read_coverage_capsule(runtime,"f"*64)
    monkeypatch.setenv(mod.DELTA_SHA_ENV,sha)
    monkeypatch.setattr(mod,"utc_now",lambda:now+timedelta(hours=4))
    assert mod.read_coverage_capsule(runtime,"f"*64) is None


def test_successor_rehearsal_checks_both_registries_and_cold_restore(monkeypatch):
    base, workload, new_ids, anchors, observed = inputs()
    parent = prepare_qualified_coverage_expansion(
        base, workload, new_ids, anchors, verified_observed_at=observed,
    )
    identity = replace(new_ids[0], gsis_id="00-0000003", player_id="sleeper:player:3")
    added = tuple(replace(row, gsis_id=identity.gsis_id) for row in anchors)
    later = replace(workload, completed_week=15, game_count=224, player_week_rows=5000,
                    asset_sha256="5"*64, final_games_receipt_sha256="6"*64,
                    players=(*workload.players, replace(workload.players[0], gsis_id=identity.gsis_id)))
    checked = observed + timedelta(days=14)
    monkeypatch.setattr(mod, "utc_now", lambda: checked)
    scope = dict(owner_fingerprint=canonical_fingerprint("owner"), league_id="league", state_id="state",
                 season=2026, completed_week=15, scoring_sha256=parent.receipt.scoring_sha256,
                 prior_forecast_fingerprint="f"*64, expires_at=(checked+timedelta(hours=1)).isoformat())
    body = mod._decode(*mod.build_coverage_capsule(
        parent, later, (identity,), added, verified_observed_at=checked, authorized_scope=scope,
        source_decision_sha256="7"*64,
    ))
    state = NS(players=())
    ctx = NS(league_state=state)

    def rehearse():
        return verified_successor(ctx, {"original": True}, base, parent, body)

    with pytest.raises(ValueError, match="registry"):
        rehearse()
    state.players = (NS(player_id=identity.player_id, position=Position.QB),)
    with pytest.raises(ValueError, match="registry"):
        rehearse()
    valid = NS(player_id=identity.player_id, position=Position.RB)
    state.players = (valid, NS(player_id=new_ids[0].player_id, position=Position.WR))
    with pytest.raises(ValueError, match="registry"):
        rehearse()
    # An established player may leave the connected registry without losing coverage.
    state.players = (valid,)
    locator, rebuilt = rehearse()
    assert rebuilt == mod.materialize_coverage_capsule(parent, body)
    assert rebuilt == mod.materialize_coverage_capsule(base, locator["coverage"])
    assert len(rebuilt.identities) == 3


def test_coverage_source_observation_cannot_be_future_dated(monkeypatch):
    parent, workload, new_ids, anchors, observed = inputs()
    monkeypatch.setattr(mod,"utc_now",lambda:observed-timedelta(minutes=1))
    scope=dict(owner_fingerprint=canonical_fingerprint("owner"),league_id="league",state_id="state",
        season=2026,completed_week=13,scoring_sha256=parent.receipt.scoring_sha256,
        prior_forecast_fingerprint="f"*64,expires_at=(observed+timedelta(hours=1)).isoformat())
    with pytest.raises(ValueError,match="Future-dated"):
        mod.build_coverage_capsule(parent,workload,new_ids,anchors,verified_observed_at=observed,
            authorized_scope=scope,source_decision_sha256="1"*64)


def test_direct_seed_may_have_workload_for_an_unmodeled_player(monkeypatch):
    parent, workload, new_ids, anchors, observed = inputs()
    monkeypatch.setattr(mod, "utc_now", lambda: observed)
    keys = {(x.gsis_id, x.position) for x in new_ids}
    extras = tuple(w for w in workload.players if (w.gsis_id, w.position) in keys)
    direct = replace(parent, workload=replace(
        parent.workload, players=(*parent.workload.players, *extras)
    ))
    scope = dict(owner_fingerprint=canonical_fingerprint("owner"), league_id="league", state_id="state",
        season=2026, completed_week=13, scoring_sha256=parent.receipt.scoring_sha256,
        prior_forecast_fingerprint="f"*64, expires_at=(observed+timedelta(hours=1)).isoformat())
    env, sha = mod.build_coverage_capsule(direct, workload, new_ids, anchors,
        verified_observed_at=observed, authorized_scope=scope, source_decision_sha256="1"*64)
    body = mod._decode(env, sha)
    expected = prepare_qualified_coverage_expansion(
        direct, workload, new_ids, anchors, verified_observed_at=observed)
    assert mod.materialize_coverage_capsule(direct, body) == expected
    actual_approved_row = next(iter(parent.workload.players))
    body["capture"]["players"][0].update(
        gsis_id=actual_approved_row.gsis_id, position=actual_approved_row.position)
    with pytest.raises(ValueError, match="approved workload row"):
        mod.materialize_coverage_capsule(direct, body)
