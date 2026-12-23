"""A missing bench forecast cannot score in a bracket its owner has exited."""
from dataclasses import replace
from time import monotonic, sleep
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from fsffl.forecast.in_season_orchestration import canonical_week_window
from fsffl.forecast.models import ForecastHorizon
from fsffl.forecast.season_comparison import SEASON_COMPARISON_VERSION
from fsffl.persistence.runtime_cache import (
    decode_forecast_evidence, decode_simulation, encode_forecast_evidence, encode_simulation,
)
from fsffl.product.franchise_profile import build_profile
from fsffl.product.league_atlas import build_league_atlas_payload
from fsffl.product.runtime import PrivateBetaRuntimeStore, UserRuntimeContext
from fsffl.product.season_comparison_runtime import SeasonComparisonService
from fsffl.product.simulation_forecasts import (
    current_forecast_coordinates, require_forward_simulation_evidence, saved_postseason_ready,
)
from fsffl.product.webapp import _build_default_simulation, _runtime_capability_readiness, create_app
from fsffl.state.models import RosterEntry, RosterSlot
from tests.test_bye_aware_weekly_simulation import _forecast, _state
from tests.test_postseason_continuity import rounds, saved_state
from tests.test_product_forecast_refresh import _evidence
from tests.test_simulation_ros_inputs import market


def fixture(owner=3, week=15, bracket=None, slot=RosterSlot.BENCH, basis="current_rest_of_season"):
    state = saved_state(week, rounds() if bracket is None else bracket)
    pid = "reserve"
    start, end = state.as_of, canonical_week_window(2025, 18)[1]
    prov = state.player_states[0].provenance
    team = next(t for t in state.team_states if t.team_id.endswith(f":{owner}"))
    bench = RosterEntry(player_id=pid, slot=slot)
    state = state.model_copy(update={
        "nfl_team_byes": tuple(b.model_copy(update={"season": 2025, "provenance": prov})
                               for b in _state().nfl_team_byes),
        "players": (*state.players, state.players[0].model_copy(update={
            "player_id": pid, "provider_refs": (), "full_name": "Reserve"})),
        "player_states": (*state.player_states, state.player_states[0].model_copy(update={"player_id": pid})),
        "team_states": tuple(t.model_copy(update={"roster": (*t.roster, bench)}) if t == team else t
                             for t in state.team_states),
    })
    rows = tuple(_forecast(p.player_id, 100, 12).model_copy(update={
        "provenance": prov, "as_of": start, "period_start": start, "period_end": end,
        "horizon": ForecastHorizon.REST_OF_SEASON,
    }) for p in state.players if p.player_id != pid)
    service = SeasonComparisonService(builder=lambda s, **kw: {
        "version": SEASON_COMPARISON_VERSION, "league_state_id": s.state_id, "season": 2025,
        "as_of": start.isoformat(), "completed_through_week": week, "evidence_basis": basis,
        "players": {}, "forward_forecasts": [r.model_dump(mode="json") for r in rows],
    })
    context = SimpleNamespace(league_state=state)
    service.prepare(context)
    base = _evidence()
    prior = base.league_scored_forecasts[0].model_copy(update={"as_of": start, "provenance": prov})
    base = replace(base, evidence_basis="preseason_baseline", league_scored_forecasts=(prior,),
                   runtime_result=base.runtime_result.model_copy(update={
                       "evaluation_as_of": start, "fantasy_point_forecasts": (prior,)}))
    return state, service.simulation_evidence(context, base), team.team_id


@pytest.mark.parametrize("owner", [3, 9])  # Outside the field, or lost in the opener.
def test_no_remaining_matchup_does_not_depend_on_bench_forecast(owner):
    state, evidence, tid = fixture(owner)
    assert evidence.uncertainty_ready and evidence.simulation_missing_player_ids == ("reserve",)
    assert not any(f.player_id == "reserve" for f in evidence.simulation_forward_forecasts)
    result = _build_default_simulation(state, evidence, simulation_count=256)
    assert decode_simulation(encode_simulation(result)) == result
    assert result.scenario_preparation is result.scoring_dispersion_diagnostic is None
    assert any(w.code == "postseason_bench_coverage" for w in result.league_view.context.warnings)
    affected = next(v for v in result.team_views if v.team_id == tid)
    assert affected.optimized_lineup is affected.utility.roster_resilience is None
    assert all(not v.position_strengths for v in result.team_views)
    assert all(v.optimized_lineup for v in result.team_views if v.team_id != tid)
    context = UserRuntimeContext("user", state, tid, simulation_analytics=result,
                                 forecast_evidence=evidence, publication_generation_id="matching")
    atlas = build_league_atlas_payload(context)["simulation"]
    profile = build_profile(context)
    assert atlas["status"] == "ready" and len(atlas["teams"]) == 12
    titles = {row["team_id"]: row["championship_probability"] for row in atlas["teams"]}
    assert sum(titles.values()) == pytest.approx(1)
    assert {t["team_id"]: t["current"]["title"] for t in profile["teams"]} == titles
    # A reserve strong enough to displace a starter still cannot affect any playoff draw.
    star = evidence.simulation_forward_forecasts[0].model_copy(update={
        "player_id": "reserve", "distribution": _forecast("reserve", 900, 12).distribution})
    complete = replace(evidence, simulation_missing_player_ids=(),
                       simulation_forward_forecasts=(*evidence.simulation_forward_forecasts, star))
    control = _build_default_simulation(state, complete, simulation_count=256)
    assert result.simulation_result.outcomes == control.simulation_result.outcomes
    with pytest.raises(ValueError, match="coverage is incomplete"):
        current_forecast_coordinates(state, evidence)
    with pytest.raises(ValueError, match="coverage is incomplete"):
        require_forward_simulation_evidence(state, evidence, result)


@pytest.mark.parametrize("kwargs", [
    {"owner": 5}, {"owner": 8, "week": 14}, {"week": 13}, {"bracket": []},
    {"slot": RosterSlot.QB}, {"basis": "preseason_remaining_prior"},
])
def test_material_or_unverified_gaps_still_block(kwargs):
    state, evidence, _ = fixture(**kwargs)
    assert not evidence.uncertainty_ready
    assert not saved_postseason_ready(state, evidence)
    with pytest.raises(ValueError):
        _build_default_simulation(state, evidence, simulation_count=32)


def test_scoped_odds_cannot_hide_mixed_coverage_or_move_to_another_state():
    state, evidence, _ = fixture()
    contender = next(t for t in state.team_states if t.team_id.endswith(":5"))
    rows = tuple(r for r in evidence.simulation_forward_forecasts if r.player_id != contender.roster[0].player_id)
    with pytest.raises(ValueError, match="coverage missing"):
        _build_default_simulation(state, replace(evidence, simulation_forward_forecasts=rows), simulation_count=32)
    with pytest.raises(ValueError, match="coverage is incomplete"):
        _build_default_simulation(state, replace(evidence, simulation_source_state_id="other"), simulation_count=32)
    with pytest.raises(ValueError, match="coverage is incomplete"):
        _build_default_simulation(state, evidence, simulation_count=32, affected_team_ids={contender.team_id})
    bad = rounds()
    bad[0].update(w=9, l=5)
    conflict, withheld, _ = fixture(bracket=bad)
    assert not withheld.uncertainty_ready
    with pytest.raises(ValueError, match="factual completed-bracket"):
        _build_default_simulation(conflict, withheld, simulation_count=32)


@pytest.mark.parametrize("interrupt", [False, True])
def test_legacy_refresh_recovers_only_the_verified_publication(monkeypatch, interrupt):
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    monkeypatch.setattr("fsffl.product.resource_coordinator.current_rss_bytes", lambda: 64 * 1024 * 1024)
    state, evidence, tid = fixture()
    old = decode_forecast_evidence(encode_forecast_evidence(replace(evidence, uncertainty_ready=False)))
    assert saved_postseason_ready(state, old)
    assert not saved_postseason_ready(state, replace(old, simulation_source_state_id="other"))
    assert not saved_postseason_ready(state, replace(old, simulation_forward_forecasts=old.simulation_forward_forecasts[:-1]))
    assert not saved_postseason_ready(state, replace(old, runtime_result=old.runtime_result.model_copy(
        update={"simulation_authority_blockers": ("blocked",)})))
    store, user, calls = PrivateBetaRuntimeStore(), "local-beta-user", []
    store.set_league_state(user, state)
    store.select_team(user, tid)
    values = market(state)
    store.set_intelligence_bundle(user, league_state=state, forecast_evidence=old,
                                  simulation_analytics=None, value_evidence=values)

    def simulate(s, bound):
        calls.append(s.state_id)
        assert store.get(user).simulation_analytics is None
        assert bound == evidence
        if interrupt:
            raise ValueError("interrupted before publication")
        return _build_default_simulation(s, bound, simulation_count=128)

    def unexpected(*args, **kwargs):
        raise AssertionError("must reuse exact saved evidence")

    app = create_app(runtime_store=store, state_loader=lambda _: state, forecast_loader=unexpected,
                     simulation_forecast_preparer=unexpected, simulation_loader=simulate, value_loader=unexpected)
    with TestClient(app) as client:
        for _ in range(2):
            job = client.post("/api/intelligence/jobs", json={})
            assert job.status_code == 200, job.text
            deadline = monotonic() + 6
            while monotonic() < deadline:
                progress = client.get("/api/intelligence/jobs/current").json()
                if progress["status"] in ("completed", "failed", "interrupted"):
                    break
                sleep(.01)
            if interrupt:
                assert progress["status"] == "failed", progress
                assert calls == [state.state_id]
                assert store.get(user).forecast_evidence == old
                assert store.get(user).simulation_analytics is None
                assert store.get(user).value_evidence == values
                return
            assert progress["status"] == "completed", progress
            assert calls == [state.state_id]
            published = store.get(user)
            assert published.simulation_analytics is not None
            assert published.value_evidence == values
            assert published.forecast_evidence == evidence
            assert "bench" in _runtime_capability_readiness(published)["simulation"]["reason"]
