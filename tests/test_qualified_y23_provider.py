from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS

import pytest

from fsffl.forecast.nflverse_weekly_workload import Workload, WorkloadCapture
from fsffl.product.qualified_y23_continuity import FLAG, QualifiedY23Receipt
from fsffl.product.qualified_y23_provider import (
    _CORE, _RARE_WEIGHTS, PACKAGE_FINGERPRINT, AnnualAnchor, QualifiedIdentity,
    QualifiedProviderInputs, QualifiedY23Provider, _rows_fingerprint,
    _support_quantiles, offense_scoring_policy,
    load_prequalified_y23_input, publish_prequalified_y23_input,
)
from fsffl.state.models import Position


def _rules(**overrides):
    settings = {**_CORE, **_RARE_WEIGHTS, **overrides}
    return NS(scoring=[NS(stat=k, points=v) for k, v in settings.items()], lineup=(),
              model_dump=lambda **_: {'scoring': settings})


def test_exact_core_includes_two_point_and_special_teams_touchdown_once():
    _, residual = offense_scoring_policy(_rules())
    assert residual[Position.QB] == pytest.approx(.078)
    assert residual[Position.RB] == pytest.approx(.088)
    assert residual[Position.WR] == pytest.approx(.088)
    assert residual[Position.TE] == pytest.approx(.088)


@pytest.mark.parametrize("override", [{"pass_td": 6}, {"bonus_rec_yd_100": 2},
                                    {"st_td": 0}, {"fum_rec_td": 10}])
def test_rejects_scoring_variations_instead_of_running_untranslated(override):
    with pytest.raises(ValueError):
        offense_scoring_policy(_rules(**override))


def test_provisional_residual_does_not_award_points_to_zero_outcome():
    assert _support_quantiles([.4, 0., 0.], [10., 0., 0.],
                              [[1.], [1.], [1.]], .088) == [0., 0., 0., 10.088, 10.088]


def test_fixed_package_writes_both_horizons_only_for_admitted_inputs(monkeypatch):
    monkeypatch.setenv("FSFFL_BETA_USERNAME", "beta")
    monkeypatch.setenv(FLAG, "1")
    at = datetime(2026, 12, 9, tzinfo=UTC)
    rules = _rules()
    player = "sleeper:player:123"
    gsis = "00-0000001"
    state = NS(state_id='private-state', as_of=at, league=NS(season=2026, rules=rules, league_id='league'), completed_through_week=13,
               players=(NS(player_id=player, position=Position.QB),),
               team_states=(NS(team_id="first", roster=(NS(player_id=player),)),))
    rt = NS(user_id="beta", league_state=state, forecast_evidence=NS(
        model_version="untouched-y1", runtime_result=NS(evaluation_as_of=at)))
    identities = (QualifiedIdentity(gsis, player, "QB"),)
    anchors = tuple(AnnualAnchor(gsis, "QB", y, 2025, True, 23., pick=77.) for y in (2,3))
    capture = WorkloadCapture(2026, 13, "a"*64, "b"*64, 193, 4327,
                              (Workload(gsis, "QB", 18700, 220, 8),))
    receipt = QualifiedY23Receipt(
        "a"*64, "b"*64, _rows_fingerprint(identities, lambda r: r.player_id),
        _rows_fingerprint(anchors, lambda r:(r.gsis_id, r.position, r.year_index)),
        offense_scoring_policy(rules)[0], PACKAGE_FINGERPRINT, at,
    )
    material = QualifiedProviderInputs(capture, receipt, identities, anchors)
    saved = {}
    storage = NS(get_reusable_artifact=saved.get,
                 put_artifact=lambda artifact: saved.__setitem__(artifact.key, artifact))
    assert publish_prequalified_y23_input(storage, rt, material, owns_state=lambda x: x is rt)
    assert load_prequalified_y23_input(storage, rt) == material
    provider = QualifiedY23Provider(lambda runtime: load_prequalified_y23_input(storage, runtime),
                                   lambda runtime: None)
    _, _, result = provider(rt)
    assert [row.year_index for row in result.forecasts] == [2, 3]
    assert all(row.central_expectation > 0 and row.p90 >= row.p10 for row in result.forecasts)
    assert result.provenance["rare_scoring_residual_provisional"] is True
    with pytest.raises(ValueError, match="artifact digest mismatch"):
        QualifiedY23Provider(
            lambda runtime: replace(material, anchors=anchors[:1]), lambda runtime: None,
        )(rt)
    # Hosted env transport is one-shot, owner-only and bound to exact scope.
    from fsffl.persistence.contracts import canonical_fingerprint, utc_now
    from fsffl.product.qualified_y23_seed_env import (
        CAPSULE_ENV, CAPSULE_SHA_ENV, build_seed_capsule, compatible_seed_pending, roster_fingerprint,
        stage_seed_capsule_from_env,
    )
    cap_rows = {}
    cap_store = NS(get_reusable_artifact=cap_rows.get,
                   put_artifact=lambda artifact: cap_rows.__setitem__(artifact.key, artifact))
    scope = dict(owner_fingerprint=canonical_fingerprint(rt.user_id), league_id=state.league.league_id,
                 binding_policy="first_compatible_owned_state", expected_state_id=None,
                 scoring_sha256=receipt.scoring_sha256, roster_fingerprint=roster_fingerprint(state),
                 expires_at=(utc_now()+timedelta(hours=4)).isoformat())
    b64, sha = build_seed_capsule(material, authorized_scope=scope, source_decision_sha256="0"*64)
    monkeypatch.setenv(CAPSULE_ENV, b64)
    monkeypatch.setenv(CAPSULE_SHA_ENV, "f"*64)
    assert not compatible_seed_pending(cap_store, rt, state)
    with pytest.raises(ValueError, match="capsule SHA mismatch"):
        stage_seed_capsule_from_env(cap_store, rt, owns_state=lambda _: True)
    assert not cap_rows
    monkeypatch.setenv(CAPSULE_SHA_ENV, sha)
    assert compatible_seed_pending(cap_store, rt, state)
    assert not cap_rows
    assert not compatible_seed_pending(cap_store, NS(user_id="other"), state)
    assert stage_seed_capsule_from_env(cap_store, rt, owns_state=lambda _: False) is None
    assert stage_seed_capsule_from_env(cap_store, rt, owns_state=lambda _: True) == material
    assert len(cap_rows) == 2 and load_prequalified_y23_input(cap_store, rt) == material
    state.state_id = "new-state"
    assert not compatible_seed_pending(cap_store, rt, state)
    assert load_prequalified_y23_input(cap_store, rt) is None
    assert stage_seed_capsule_from_env(cap_store, rt, owns_state=lambda _: True) is None
    state.state_id = "private-state"
    monkeypatch.delenv(CAPSULE_ENV)
    assert load_prequalified_y23_input(cap_store, rt) == material
    rt.user_id = "not-beta"
    assert provider(rt) is None
    rt.user_id = "beta"
    row = next(iter(saved.values()))
    row.payload["validated_content"]["capture"]["players"][0]["core_hundredths"] += 1
    with pytest.raises(ValueError, match="package content changed"):
        provider(rt)
