from types import SimpleNamespace

from fastapi.testclient import TestClient

from fsffl.forecast.current_normalization import canonical_season_window
from fsffl.product.franchise_assessment import (
    SURFACE,
    VERSION,
    build_assessment,
    fixed_roster_windows,
    qualification_bounds,
    season_lineups,
)
from fsffl.product.runtime import PrivateBetaRuntimeStore, UserRuntimeContext
from fsffl.product.webapp import create_app, require_beta_user
from fsffl.state.models import LeagueMatchup, RosterSlot, Team
from fsffl.team_utility.competitive_state import (
    classify_calculated_competitive_state,
    derive_league_relative_competitive_state_policy,
)
from tests.test_team_utility_competitive_state import outcome
from tests.test_team_utility_lineup import AS_OF, PROVENANCE, forecasts, league_state


def test_candidate_race_policy_requires_positive_support_and_replays_incumbent_policy():
    field = tuple(outcome(0, 0, str(i)) for i in range(6)) + (
        outcome(0.5, 0),
        outcome(1, 1, "winner"),
    )
    candidate = derive_league_relative_competitive_state_policy(
        field, as_of=AS_OF, positive_support=True
    )
    incumbent = derive_league_relative_competitive_state_policy(field, as_of=AS_OF)
    classify = lambda row, policy: (
        classify_calculated_competitive_state(row, policy, as_of=AS_OF).value
    )
    assert classify(field[0], candidate) == "rebuilding"
    assert classify(field[-2], candidate) == "competitive"
    assert classify(field[-2], incumbent) == "contender"
    assert candidate.model_version != incumbent.model_version


def test_record_bounds_require_a_complete_schedule_and_strict_advantage():
    state = league_state()
    teams = tuple(
        Team(team_id=x, league_id=state.league.league_id, display_name=x)
        for x in "abcd"
    )
    rules = state.league.rules.model_copy(
        update=dict(
            team_count=4,
            playoff_team_count=2,
            playoff_start_week=3,
            fantasy_regular_season_end_week=2,
        )
    )

    def game(week, a, b, x, y):
        return LeagueMatchup(
            week=week,
            team_a_id=a,
            team_b_id=b,
            team_a_points=x,
            team_b_points=y,
            provenance=PROVENANCE,
        )

    matches = (
        game(1, "a", "c", 10, 0),
        game(1, "b", "d", 20, 0),
        game(2, "a", "d", 9, 0),
        game(2, "b", "c", 8, 0),
    )
    base = state.model_copy(
        update=dict(
            teams=teams,
            matchups=matches,
            completed_through_week=2,
            league=state.league.model_copy(update={"rules": rules}),
        )
    )
    assert qualification_bounds(base) == {
        "a": "qualified_by_record",
        "b": "qualified_by_record",
        "c": "eliminated_by_record",
        "d": "eliminated_by_record",
    }
    assert (
        qualification_bounds(base.model_copy(update={"completed_through_week": 1}))
        == {}
    )
    assert (
        qualification_bounds(base.model_copy(update={"matchups": matches[:-1]})) == {}
    )
    tied = (matches[0], matches[1], game(2, "a", "d", 0, 10), game(2, "b", "c", 0, 10))
    assert qualification_bounds(base.model_copy(update={"matchups": tied})) == {}


def test_feasible_rosters_use_only_covered_active_players_and_withhold_incomplete_ranks():
    state = league_state()
    roster = state.team_states[0]
    slots = tuple(
        entry.model_copy(update={"slot": RosterSlot.IR})
        if entry.player_id == "qb1"
        else entry
        for entry in roster.roster
    )
    state = state.model_copy(
        update={"team_states": (roster.model_copy(update={"roster": slots}),)}
    )
    means = {
        row.player_id: row.distribution.mean
        for row in forecasts()
        if row.player_id != "te1"
    }
    panel = season_lineups(state, means, dict.fromkeys(means, 2), 2027)
    first = panel["team:1"]
    assert len(set(first["starters"])) == 4 and "qb1" not in first["starters"]
    assert first["expected_points"] == 84 and first["sd_upper_bound"] == 8
    assert (
        first["status"] == "covered_players_only"
        and first["missing_roster_forecasts"] == 1
    )
    assert panel["team:2"]["status"] == "missing_roster" and "rank" not in first


def test_partial_year_forecasts_cannot_fill_an_annual_window():
    state = league_state()
    evidence = SimpleNamespace(
        league_scored_forecasts=forecasts(),
        runtime_result=SimpleNamespace(evaluation_as_of=AS_OF),
    )
    rt = UserRuntimeContext("user", state, "team:1", forecast_evidence=evidence)
    assert fixed_roster_windows(rt, None) == {}
    start, end = canonical_season_window(2026)
    evidence.league_scored_forecasts = tuple(
        r.model_copy(update=dict(period_start=start, period_end=end))
        for r in forecasts()
    )
    panel = fixed_roster_windows(rt, None)
    assert set(panel) == {2026}
    assert panel[2026]["team:1"]["expected_points"] == 99


def test_published_reader_fences_user_state_and_generation_without_recomposing():
    state = league_state()
    store = PrivateBetaRuntimeStore()
    user = "managed"
    runtime = UserRuntimeContext(
        user, state, "team:1", publication_generation_id="generation"
    )
    store._contexts[user] = runtime
    payload = {**build_assessment(runtime), "publication_generation_id": "generation"}
    calls = []

    def read(user_id, context, surface):
        calls.append((user_id, context.selected_team_id, surface))
        return payload

    app = create_app(runtime_store=store, presentation_payload_loader=read)
    app.dependency_overrides[require_beta_user] = lambda: user
    params = dict(state_id=state.state_id, publication_generation_id="generation")
    with TestClient(app) as client:
        route = "/api/franchise-intelligence"
        assert (
            client.get(
                route, params={**params, "publication_generation_id": "old"}
            ).status_code
            == 409
        )
        assert calls == []
        result = client.get(route, params=params).json()
        assert result["status"] == "ready" and result["assessment_version"] == VERSION
        assert all(
            t["race"] == "unavailable" and t["declared_posture"] is None
            for t in result["teams"]
        )
        assert calls == [(user, "team:1", SURFACE)]
        for key, value in (
            ("league_id", "other"),
            ("league_state_id", "stale"),
            ("publication_generation_id", "other"),
        ):
            original = payload[key]
            payload[key] = value
            assert client.get(route, params=params).json()["status"] == "unavailable"
            payload[key] = original
        app.dependency_overrides[require_beta_user] = lambda: "separate-account"
        assert client.get(route, params=params).status_code == 409


def test_native_future_points_reoptimize_each_year_and_withhold_foreign_scoring():
    from fsffl.forecast.future_contract import (
        CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE,
        FutureForecastContract,
        FuturePlayerHorizonForecast,
    )

    state = league_state()
    evidence = SimpleNamespace(
        league_scored_forecasts=(),
        runtime_result=SimpleNamespace(evaluation_as_of=AS_OF),
    )
    runtime = UserRuntimeContext("test", state, "team:1", forecast_evidence=evidence)
    coordinate = CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE
    rows = []
    for horizon in (2, 3):
        for projection in forecasts():
            mean = (
                60
                if horizon == 3 and projection.player_id == "wr2"
                else projection.distribution.mean
            )
            rows.append(
                FuturePlayerHorizonForecast(
                    player_id=projection.player_id,
                    position=projection.position,
                    evaluation_season=2026,
                    year_index=horizon,
                    target_season=2025 + horizon,
                    central_expectation=mean,
                    scoring_coordinate=coordinate,
                    model_version="forecast-test",
                    source="test",
                    stddev=3,
                )
            )
    future = FutureForecastContract(
        evaluation_season=2026,
        scoring_coordinate=coordinate,
        forecast_model_version="forecast-test",
        forecast_source="test",
        forecasts=tuple(rows),
    )
    track = fixed_roster_windows(runtime, future)
    assert set(track) == {2027, 2028}
    assert track[2027]["team:1"]["expected_points"] == 99
    assert track[2028]["team:1"]["expected_points"] == 139
    assert (
        "wr2" not in track[2027]["team:1"]["starters"]
        and "wr2" in track[2028]["team:1"]["starters"]
    )
    assert sum(a["points"] for a in track[2028]["team:1"]["assignments"]) == 139
    assert (
        fixed_roster_windows(
            runtime, future.model_copy(update={"scoring_coordinate": "different"})
        )
        == {}
    )


def test_reader_restores_optional_surface_across_cold_publications_without_crossing_scope():
    from dataclasses import replace
    from fsffl.product.presentation_continuity import PresentationContinuityStore
    from tests.test_presentation_continuity import MemoryPersistence, _builders

    state = league_state()
    runtime = UserRuntimeContext("first-account", state, "team:1")
    persistence = MemoryPersistence()
    store = PresentationContinuityStore(persistence)

    def read(reader, context):
        return reader.load_for_runtime(
            user_id=context.user_id, runtime=context, surface=SURFACE
        )

    old = store.promote(
        user_id=runtime.user_id, runtime=runtime, builders=_builders("older")
    )
    assert (
        read(
            store,
            replace(runtime, publication_generation_id=old.publication_generation_id),
        )
        is None
    )
    new = store.promote(
        user_id=runtime.user_id,
        runtime=runtime,
        builders=(*_builders("newer"), (SURFACE, lambda: build_assessment(runtime))),
    )
    current = replace(runtime, publication_generation_id=new.publication_generation_id)
    cold = PresentationContinuityStore(persistence)
    payload = read(cold, current)
    assert (
        payload["league_state_id"] == state.state_id
        and payload["publication_generation_id"] == new.publication_generation_id
    )
    assert read(cold, replace(current, user_id="second-account")) is None
    assert read(cold, replace(current, selected_team_id="team:2")) is None
    assert (
        read(
            cold,
            replace(current, publication_generation_id=old.publication_generation_id),
        )
        is None
    )


def test_runtime_fingerprint_is_reused_and_replaced_with_a_new_state(monkeypatch):
    from dataclasses import replace
    from datetime import timedelta
    from fsffl.state import serialization

    state = league_state()
    runtime = UserRuntimeContext("user", state, "team:1")
    observed = []
    derive = serialization.deterministic_state_id

    def counted(state):
        observed.append(state.as_of)
        return derive(state)

    monkeypatch.setattr(serialization, "deterministic_state_id", counted)
    original = runtime.league_state_id
    assert runtime.league_state_id == original and observed == [state.as_of]
    later = state.model_copy(update={"as_of": state.as_of + timedelta(hours=1)})
    assert replace(runtime, league_state=later).league_state_id != original
    assert observed == [state.as_of, later.as_of]


def test_studio_reads_annual_points_only_from_complete_exact_edition_lineups():
    state = league_state()
    runtime = UserRuntimeContext(
        "test", state, "team:1", publication_generation_id="edition"
    )
    panel = {
        **build_assessment(runtime),
        "publication_generation_id": "edition",
        "future_model": "test-forecast",
    }
    panel["teams"][0]["fixed_roster"] = [
        {"season": 2027, "status": "complete", "expected_points": 99}
    ]
    panel["teams"][1]["fixed_roster"] = [
        {"season": 2027, "status": "covered_players_only", "expected_points": 82}
    ]
    store = PrivateBetaRuntimeStore()
    store._contexts["test"] = runtime

    def read(user, ctx, surface):
        return panel if surface == SURFACE else None

    app = create_app(runtime_store=store, presentation_payload_loader=read)
    app.dependency_overrides[require_beta_user] = lambda: "test"
    with TestClient(app) as client:

        def load():
            r = client.get("/api/analytics/studio", params={"state_id": state.state_id})
            r.raise_for_status()
            return r.json()

        result = load()
        assert (
            result["metrics"]["nextLineup"]["label"]
            == "2027 fixed-roster starter points"
        )
        assert result["teams"][0]["annualLineups"] == {"nextLineup": 99}
        assert "annualLineups" not in result["teams"][1]
        panel["publication_generation_id"] = "other"
        assert "nextLineup" not in load()["metrics"]
