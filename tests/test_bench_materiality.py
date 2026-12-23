"""Only baseline odds may proceed past an immaterial, verified omission."""
from dataclasses import replace
from datetime import timedelta
from time import monotonic, sleep
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from fsffl.forecast.in_season_orchestration import canonical_week_window
from fsffl.forecast.models import ForecastDistribution, ForecastMetric
from fsffl.forecast.season_comparison import build_season_comparison
from fsffl.persistence.runtime_cache import (
    encode_forecast_evidence, decode_forecast_evidence, encode_simulation, decode_simulation,
)
from fsffl.product.runtime import PrivateBetaRuntimeStore
from fsffl.product.season_comparison_runtime import SeasonComparisonService
from fsffl.product.simulation_forecasts import current_forecast_coordinates, require_forward_simulation_evidence
from fsffl.product.webapp import _build_default_simulation, _runtime_context_payload, create_app
from fsffl.providers.sleeper_weekly_stats import SleeperNflState, SleeperWeeklyStatLine
from fsffl.state.models import (
    LineupRequirement, PlayerStatus, PlayerWeekAvailability, Position, RosterSlot, ScoringRule,
    WeeklyAvailabilityStatus,
)
from tests.test_season_comparison import Store
from tests.test_simulation_ros_inputs import fixture, market

WEEK = 8
START = canonical_week_window(2027, WEEK + 1)[0]
NOW = START + timedelta(hours=6)


def league(slot=RosterSlot.TE):
    state, evidence = fixture()
    rules = state.league.rules.model_copy(update={
        "lineup": (LineupRequirement(slot=slot, count=1),),
        "scoring": (ScoringRule(stat="rec_yd", points=.1),),
    })
    state = state.model_copy(update={
        "league": state.league.model_copy(update={"season": 2027, "rules": rules}),
        "completed_through_week": WEEK, "as_of": START,
        "players": tuple(p.model_copy(update={"position": Position.TE}) for p in state.players),
        "player_states": tuple(s.model_copy(update={"status": PlayerStatus.ACTIVE, "as_of": START})
                               for s in state.player_states),
        "team_states": tuple(t.model_copy(update={"roster": tuple(
            e if e.slot == RosterSlot.BENCH else e.model_copy(update={"slot": slot})
            for e in t.roster)}) for t in state.team_states),
        "nfl_team_byes": tuple(b.model_copy(update={"season": 2027, "week": 5}) for b in state.nfl_team_byes),
        "matchups": tuple(m.model_copy(update={"week": m.week + 4}) for m in state.matchups),
    })
    return state, evidence


def comparison(monkeypatch, state, evidence, *, points=(2,) * WEEK, defect=None):
    source_ids = ("cbs", "razzball")
    rows = tuple(r.model_copy(update={
        "position": Position.TE, "period_start": START, "period_end": canonical_week_window(2027, 18)[1],
        "as_of": NOW, "source": "current", "distribution": ForecastDistribution(mean=100, stddev=10),
    }) for r in evidence.simulation_forward_forecasts if r.player_id != "bench" or defect == "returned")
    raw = []
    for source in source_ids:
        effective = NOW - timedelta(days=8 if source == "cbs" and defect == "stale" else 1)
        for i in range(31 if source == "cbs" and defect == "thin" else 32):
            for metric in (ForecastMetric.RECEPTIONS, ForecastMetric.REC_YARDS, ForecastMetric.REC_TD):
                raw.append(rows[0].model_copy(update={
                    "player_id": f"depth-{i}", "source": source, "metric": metric,
                    "provenance": rows[0].provenance.model_copy(update={
                        "source": source, "retrieved_at": NOW, "effective_at": effective,
                    }),
                }))
    if defect == "partial":
        raw.append(raw[0].model_copy(update={"player_id": "bench"}))
    runtime = SimpleNamespace(
        source_observations=tuple(raw), evaluation_as_of=NOW, fantasy_point_forecasts=rows,
        partial_fantasy_point_forecasts=(), ensemble_ready=True,
        failed_sources=("one",) if defect == "failure" else (), successful_source_ids=source_ids,
        coverage=SimpleNamespace(independent_source_ids=source_ids[:1] if defect == "aggregate" else source_ids),
    )

    class Stats:
        def fetch_nfl_state(self):
            return SleeperNflState(2027, WEEK + 1, "regular", NOW)

        def fetch_week(self, *, season, week):
            full = SleeperWeeklyStatLine("starter", season, week, {"rec_yd": 100}, NOW)
            if points[week - 1] is None:
                return (full,)
            line = SleeperWeeklyStatLine("bench", season, week,
                {"rec_yd": points[week - 1] * 10, "rec_tgt": 3}, NOW)
            return full, line

    monkeypatch.setattr("fsffl.forecast.season_comparison.build_in_season_forecasts", lambda *a, **k: runtime)
    monkeypatch.setattr("fsffl.forecast.season_comparison.complete_comparison_ros", lambda s, r, **k: r)
    return build_season_comparison(state, preseason_forecasts=(), stats_source=Stats(), clock=lambda: NOW)


def bind(state, evidence, packet):
    context = SimpleNamespace(league_state=state)
    store = Store()
    service = SeasonComparisonService(builder=lambda *a, **kw: packet, persistence_store=store)
    service.prepare(context)
    return SeasonComparisonService(persistence_store=store).simulation_evidence(context, evidence)


@pytest.mark.parametrize("slot", [RosterSlot.TE, RosterSlot.FLEX, RosterSlot.SUPERFLEX])
def test_provisional_baseline_equals_full_simulation_at_stress_without_forecast_or_scenarios(monkeypatch, slot):
    state, prior = league(slot)
    packet = comparison(monkeypatch, state, prior)
    assert packet["players"]["bench"]["ros_points"] is None
    assert packet["players"]["bench"]["outlook_points"] is None
    evidence = bind(state, prior, packet)
    assert evidence.uncertainty_ready
    assert evidence.simulation_missing_player_ids == ("bench",)
    assert evidence.league_scored_forecasts == prior.league_scored_forecasts
    assert {r.player_id for r in evidence.simulation_forward_forecasts} == {"starter", "opp"}
    assert decode_forecast_evidence(encode_forecast_evidence(evidence)) == evidence
    provisional = _build_default_simulation(state, evidence, simulation_count=256)
    assert provisional.scenario_preparation is None
    assert provisional.simulation_result.future_pick_distributions == ()
    assert provisional.simulation_result.future_pick_unavailability_reason == "provisional_bench_coverage"
    assert decode_simulation(encode_simulation(provisional)) == provisional
    assert any(w.code == "provisional_bench_coverage" for w in provisional.league_view.context.warnings)
    assert next(v for v in provisional.team_views if v.team_id == "a").optimized_lineup is None
    with pytest.raises(ValueError, match="coverage is incomplete"):
        require_forward_simulation_evidence(state, evidence, provisional)
    with pytest.raises(ValueError, match="coverage is incomplete"):
        current_forecast_coordinates(state, evidence)
    stress = evidence.simulation_forward_forecasts[0].model_copy(update={
        "player_id": "bench", "distribution": ForecastDistribution(mean=40, stddev=15)})
    full = replace(evidence, simulation_missing_player_ids=(), simulation_bench_checks=(),
                   simulation_forward_forecasts=(*evidence.simulation_forward_forecasts, stress))
    control = _build_default_simulation(state, full, simulation_count=256)
    assert provisional.simulation_result.outcomes == control.simulation_result.outcomes
    returned = bind(state, evidence, comparison(monkeypatch, state, prior, defect="returned"))
    assert returned.uncertainty_ready and not returned.simulation_bench_checks
    assert not returned.simulation_missing_player_ids and "simulation_bench_checks" not in encode_forecast_evidence(returned)


@pytest.mark.parametrize("defect", ["thin", "failure", "stale", "aggregate", "partial"])
def test_feed_gap_is_not_an_omission(monkeypatch, defect):
    state, prior = league()
    packet = comparison(monkeypatch, state, prior, defect=defect)
    assert "omission_paces" not in packet
    assert not bind(state, prior, packet).uncertainty_ready


@pytest.mark.parametrize("points", [
    (None,) * 5 + (3,) * 3, (5,) * 8, (1,) * 4 + (6,) * 4, (10,) * 4 + (2,) * 4,
])
def test_little_evidence_tie_recent_breakout_or_high_season_pace_blocks(monkeypatch, points):
    state, prior = league(RosterSlot.SUPERFLEX)
    packet = comparison(monkeypatch, state, prior, points=points)
    assert not bind(state, prior, packet).uncertainty_ready


@pytest.mark.parametrize("defect", ["bye", "injury", "playoff_absence", "starter", "unknown", "qb", "no_bye"])
def test_recompute_every_legal_week_after_state_changes(monkeypatch, defect):
    state, prior = league()
    old = bind(state, prior, comparison(monkeypatch, state, prior))
    if defect == "bye":
        state = state.model_copy(update={"nfl_team_byes": tuple(b.model_copy(update={"week": 10})
            if b.nfl_team == "KC" else b for b in state.nfl_team_byes)})
    if defect in {"injury", "playoff_absence"}:
        rules = state.league.rules.model_copy(update={"playoff_team_count": 2, "playoff_start_week": 15})
        fact = PlayerWeekAvailability(player_id="starter", week=15 if defect == "playoff_absence" else 9,
            status=WeeklyAvailabilityStatus.UNAVAILABLE, provenance=state.player_states[0].provenance)
        state = state.model_copy(update={"league": state.league.model_copy(update={"rules": rules}),
                                         "player_week_availability": (fact,)})
    if defect == "starter":
        team = state.team_states[0]
        roster = tuple(e.model_copy(update={"slot": RosterSlot.TE}) for e in team.roster)
        state = state.model_copy(update={"team_states": (team.model_copy(update={"roster": roster}),
                                                          state.team_states[1])})
    if defect == "unknown":
        state = state.model_copy(update={"player_states": tuple(p.model_copy(update={"status": PlayerStatus.UNKNOWN})
            if p.player_id == "bench" else p for p in state.player_states)})
    if defect == "qb":
        state = state.model_copy(update={"players": tuple(p.model_copy(update={"position": Position.QB})
            if p.player_id == "bench" else p for p in state.players)})
    if defect == "no_bye":
        state = state.model_copy(update={"nfl_team_byes": state.nfl_team_byes[1:]})
    new = bind(state, prior, comparison(monkeypatch, state, prior))
    assert not new.uncertainty_ready
    with pytest.raises(ValueError):
        _build_default_simulation(state, old, simulation_count=20)


def test_bench_receipt_cannot_cross_a_cohort_or_bypass_changed_points(monkeypatch):
    state, prior = league()
    packet = comparison(monkeypatch, state, prior)
    evidence = bind(state, prior, packet)
    for key, value in [("state_id", "different"), ("completed_week", 7),
                       ("as_of", (NOW - timedelta(seconds=1)).isoformat()), ("player_id", "someone-else")]:
        stale = {**packet, "omission_paces": [{**packet["omission_paces"][0], key: value}]}
        assert not bind(state, prior, stale).uncertainty_ready
    weakened = replace(evidence, simulation_forward_forecasts=tuple(r.model_copy(update={
        "distribution": ForecastDistribution(mean=30, stddev=0)}) for r in evidence.simulation_forward_forecasts))
    with pytest.raises(ValueError, match="coverage missing"):
        _build_default_simulation(state, weakened, simulation_count=20)


def test_flex_chain_can_displace_a_receiving_starter_even_if_direct_slot_is_stronger():
    from fsffl.team_utility.lineup import could_displace_starter
    assignments = [
        SimpleNamespace(slot=RosterSlot.TE, position=Position.TE, expected_points=12),
        SimpleNamespace(slot=RosterSlot.WR, position=Position.WR, expected_points=4),
        SimpleNamespace(slot=RosterSlot.FLEX, position=Position.WR, expected_points=10),
    ]
    lineup = SimpleNamespace(assignments=assignments, unfilled_slots=())
    assert could_displace_starter(lineup, Position.TE, 4)
    assert not could_displace_starter(lineup, Position.TE, 3.9)
    assert not could_displace_starter(lineup, Position.QB, 30)


@pytest.mark.parametrize("outage", [False, True])
def test_owned_refresh_publishes_once_or_preserves_the_dated_edition(monkeypatch, outage):
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    monkeypatch.setattr("fsffl.product.resource_coordinator.current_rss_bytes", lambda: 64 * 1024 * 1024)
    state, prior = league()
    changed = state.model_copy(update={"as_of": START + timedelta(minutes=1)})
    original = comparison(monkeypatch, state, prior, defect="returned")
    good = bind(state, prior, original)
    old_sim = _build_default_simulation(state, good, simulation_count=64)
    store, user = PrivateBetaRuntimeStore(), "local-beta-user"
    store.set_league_state(user, state)
    store.select_team(user, "a")
    store.set_intelligence_bundle(user, league_state=state, forecast_evidence=good,
                                  simulation_analytics=old_sim, value_evidence=market(state))
    new = comparison(monkeypatch, changed, prior)
    if outage:
        new = {**new, "evidence_basis": "preseason_remaining_prior", "forward_forecasts": []}
    disk, calls = Store(), []
    service = SeasonComparisonService(builder=lambda *a, **kw: new, persistence_store=disk)

    def prepare(context, evidence):
        service.prepare(context, force=True, already_admitted=True, previous_publication=store.get(user))
        return service.simulation_evidence(context, evidence)

    def simulate(s, evidence):
        calls.append(s.state_id)
        assert store.get(user).simulation_analytics == old_sim
        return _build_default_simulation(s, evidence, simulation_count=64)

    app = create_app(runtime_store=store, state_loader=lambda _: changed,
                     forecast_loader=lambda _: prior, simulation_forecast_preparer=prepare,
                     simulation_loader=simulate, value_loader=market)
    with TestClient(app) as client:
        for _ in range(1 if outage else 2):
            assert client.post("/api/intelligence/jobs", json={}).status_code == 200
            deadline = monotonic() + 6
            while monotonic() < deadline:
                progress = client.get("/api/intelligence/jobs/current").json()
                if progress["status"] in ("completed", "failed", "interrupted"):
                    break
                sleep(.01)
            published = store.get(user)
            if outage:
                assert progress["status"] == "failed", progress
                assert calls == [] and disk.writes == 0
                assert published.league_state == state and published.forecast_evidence == good
                assert published.simulation_analytics == old_sim
            else:
                assert progress["status"] == "completed", progress
                assert calls == [changed.state_id] and disk.writes == 1
                assert published.league_state == changed
                context = _runtime_context_payload(store, user)
                assert context["simulation_ready"] and context["simulation_provisional_bench"]
                assert context["simulation_checked_reserves"] == ["Bench"]


def test_eliminated_and_remaining_reserves_are_checked_independently():
    from fsffl.forecast.omission import OmissionPace
    from fsffl.forecast.season_comparison import SEASON_COMPARISON_VERSION
    from fsffl.state.models import RosterEntry
    from tests.test_postseason_bench_coverage import fixture as postseason

    original, prior, out = postseason(owner=3)
    alive = next(t for t in original.team_states if t.team_id.endswith(":5"))
    start = canonical_week_window(2027, 16)[0]
    candidate = original.players[0].model_copy(update={
        "player_id": "active-reserve", "position": Position.TE, "provider_refs": ()})
    status = original.player_states[0].model_copy(update={
        "player_id": candidate.player_id, "status": PlayerStatus.ACTIVE, "nfl_team": "KC", "as_of": start})
    roster = (*alive.roster, RosterEntry(player_id=candidate.player_id, slot=RosterSlot.BENCH))
    rules = original.league.rules.model_copy(update={
        "lineup": (LineupRequirement(slot=RosterSlot.SUPERFLEX, count=1),)})
    state = original.model_copy(update={
        "league": original.league.model_copy(update={"season": 2027, "rules": rules}), "as_of": start,
        "nfl_team_byes": tuple(b.model_copy(update={"season": 2027}) for b in original.nfl_team_byes),
        "players": (*original.players, candidate), "player_states": (*original.player_states, status),
        "team_states": tuple(t.model_copy(update={"roster": roster}) if t == alive else t
                             for t in original.team_states),
    })
    rows = tuple(r.model_copy(update={"as_of": start, "period_start": start,
                  "period_end": canonical_week_window(2027, 18)[1]}) for r in prior.simulation_forward_forecasts)
    pace = OmissionPace(state_id=state.state_id, player_id=candidate.player_id, position=candidate.position,
                        completed_week=15, as_of=start, providers=("a", "b"), observed_weeks=6,
                        season_pace=1, recent_pace=2)
    packet = {"version": SEASON_COMPARISON_VERSION, "season": 2027, "league_state_id": state.state_id,
              "as_of": start.isoformat(), "completed_through_week": 15, "evidence_basis": "current_rest_of_season",
              "players": {}, "forward_forecasts": [r.model_dump(mode="json") for r in rows],
              "omission_paces": [pace.model_dump(mode="json")]}
    evidence = bind(state, prior, packet)
    assert evidence.simulation_bench_checks == (pace,)
    assert set(evidence.simulation_missing_player_ids) == {"active-reserve", "reserve"}
    sim = _build_default_simulation(state, evidence, simulation_count=64)
    assert {t.team_id for t in sim.team_views if not t.optimized_lineup} == {out, alive.team_id}
    assert not bind(state, prior, {**packet, "omission_paces": []}).uncertainty_ready


def test_provisional_publication_survives_cold_restore_without_repricing_or_new_writes(monkeypatch):
    from fsffl.persistence.session import persist_runtime_snapshot, restore_runtime_snapshot
    from tests.test_persistent_runtime_restore import MemoryPersistence

    state, base = league()
    evidence = bind(state, base, comparison(monkeypatch, state, base))
    sim = _build_default_simulation(state, evidence, simulation_count=50_000)
    disk = MemoryPersistence()
    values = market(state)
    persist_runtime_snapshot(disk, user_id="user", league_state=state, selected_team_id="a",
                             forecast_evidence=evidence, simulation_analytics=sim,
                             value_evidence=values, publication_generation_id="published")
    count = len(disk.artifacts)
    restored = restore_runtime_snapshot(disk, user_id="user")
    assert restored.forecast_evidence == evidence and restored.simulation_analytics == sim
    assert restored.value_evidence == values and len(disk.artifacts) == count
    corrupted = encode_forecast_evidence(evidence)
    corrupted["simulation_bench_checks"][0]["state_id"] = "old"
    with pytest.raises(ValueError, match="stored bench check"):
        decode_forecast_evidence(corrupted)
