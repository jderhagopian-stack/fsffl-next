from datetime import UTC, datetime
from pathlib import Path
from threading import Event, Thread
from time import monotonic, sleep
from types import SimpleNamespace
import hashlib

from fastapi.testclient import TestClient

from fsffl.analytics.league import LeagueAnalyticsView, LeagueTeamAnalyticsRow
from fsffl.analytics.models import AnalyticsContext
from fsffl.product.runtime import PrivateBetaRuntimeStore
from fsffl.product.webapp import _runtime_capability_readiness, create_app
from fsffl.state.models import League, LeagueRules, LeagueState, Team, TeamState


def _league_view() -> LeagueAnalyticsView:
    context = AnalyticsContext(
        schema_version="1",
        league_id="l1",
        league_state_id="s1",
        as_of=datetime(2026, 9, 5, tzinfo=UTC),
        generated_at=datetime(2026, 9, 5, 1, tzinfo=UTC),
        lineage=(),
    )
    return LeagueAnalyticsView(
        context=context,
        teams=(
            LeagueTeamAnalyticsRow(
                team_id="a",
                display_name="Alpha",
                player_count=10,
                draft_pick_count=3,
                expected_wins=9.0,
            ),
            LeagueTeamAnalyticsRow(
                team_id="b",
                display_name="Beta",
                player_count=10,
                draft_pick_count=4,
                expected_wins=7.0,
            ),
        ),
    )


def _canonical_state() -> LeagueState:
    as_of = datetime(2026, 9, 5, tzinfo=UTC)
    league = League(
        league_id="sleeper:123",
        name="Beta League",
        season=2026,
        rules=LeagueRules(team_count=2, roster_size=1, lineup=(), scoring=()),
    )
    teams = (
        Team(team_id="a", league_id=league.league_id, display_name="Alpha"),
        Team(team_id="b", league_id=league.league_id, display_name="Beta"),
    )
    return LeagueState(
        league=league,
        as_of=as_of,
        teams=teams,
        team_states=(
            TeamState(team_id="a", roster=()),
            TeamState(team_id="b", roster=()),
        ),
        players=(),
        player_states=(),
    )


def _set_beta_auth(monkeypatch, password: str = "secret") -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "1")
    monkeypatch.setenv("FSFFL_BETA_USERNAME", "jimmy")
    monkeypatch.setenv(
        "FSFFL_BETA_PASSWORD_SHA256",
        hashlib.sha256(password.encode("utf-8")).hexdigest(),
    )


def test_health_is_available_without_beta_auth(monkeypatch) -> None:
    _set_beta_auth(monkeypatch)
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_private_shell_requires_credentials_when_enabled(monkeypatch) -> None:
    _set_beta_auth(monkeypatch)
    client = TestClient(create_app())
    assert client.get("/").status_code == 401
    assert client.get("/", auth=("jimmy", "wrong")).status_code == 401
    response = client.get("/", auth=("jimmy", "secret"))
    assert response.status_code == 200
    assert "FSFFL NEXT" in response.text


def test_chart_endpoint_requires_loaded_league_without_external_analytics(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    client = TestClient(create_app())
    response = client.get("/api/league/chart?metric=expected_wins")
    assert response.status_code == 409
    assert "No league is loaded" in response.json()["detail"]


def test_chart_endpoint_renders_next7_metric_view(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    view = _league_view()
    client = TestClient(create_app(league_view_provider=lambda: view))
    response = client.get("/api/league/chart?metric=expected_wins")
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "bar"
    assert [point["label"] for point in payload["series"][0]["points"]] == ["Alpha", "Beta"]
    assert [point["y"] for point in payload["series"][0]["points"]] == [9.0, 7.0]


def test_product_context_reflects_loaded_analytics_state(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    view = _league_view()
    client = TestClient(create_app(league_view_provider=lambda: view))
    payload = client.get("/api/product-context").json()
    assert payload["league_id"] == "l1"
    assert payload["state_id"] == "s1"


def test_connect_sleeper_loads_canonical_state_without_network(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    calls: list[str] = []

    def loader(league_id: str) -> LeagueState:
        calls.append(league_id)
        return _canonical_state()

    client = TestClient(create_app(state_loader=loader))
    response = client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    assert response.status_code == 200
    payload = response.json()
    assert calls == ["123"]
    assert payload["league_id"] == "sleeper:123"
    assert payload["league_name"] == "Beta League"
    assert [team["display_name"] for team in payload["teams"]] == ["Alpha", "Beta"]
    assert payload["state_id"]


def test_loaded_state_immediately_exposes_state_derived_league_chart(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    client = TestClient(create_app(state_loader=lambda _: _canonical_state()))
    client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    response = client.get("/api/league/chart?metric=draft_pick_count")
    assert response.status_code == 200
    payload = response.json()
    assert [point["label"] for point in payload["series"][0]["points"]] == ["Alpha", "Beta"]
    assert [point["y"] for point in payload["series"][0]["points"]] == [0.0, 0.0]
    assert "state" in payload["source_model_versions"] or payload["source_model_versions"]


def test_runtime_status_names_ready_and_waiting_stages(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    client = TestClient(create_app(state_loader=lambda _: _canonical_state()))
    assert client.get("/api/intelligence/status").status_code == 409
    client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    payload = client.get("/api/intelligence/status").json()
    readiness = {item["stage"]: item["readiness"] for item in payload["stages"]}
    assert readiness["state"] == "ready"
    assert readiness["analytics"] == "ready"
    assert readiness["forecast"] == "waiting_for_input"
    assert readiness["value"] == "waiting_for_input"
    assert readiness["team_utility"] == "waiting_for_input"


def test_select_team_requires_loaded_league_and_valid_team(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    client = TestClient(create_app(state_loader=lambda _: _canonical_state()))
    assert client.post("/api/select-team", json={"team_id": "a"}).status_code == 422
    client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    bad = client.post("/api/select-team", json={"team_id": "not-there"})
    assert bad.status_code == 422
    good = client.post("/api/select-team", json={"team_id": "a"})
    assert good.status_code == 200
    assert good.json()["team_id"] == "a"


def test_my_team_exposes_state_only_view_with_missing_evidence_warning(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    client = TestClient(create_app(state_loader=lambda _: _canonical_state()))
    client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    client.post("/api/select-team", json={"team_id": "a"})
    response = client.get("/api/my-team")
    assert response.status_code == 200
    payload = response.json()
    assert payload["team_id"] == "a"
    assert payload["display_name"] == "Alpha"
    assert payload["context"]["warnings"][0]["code"] == "team_runtime_not_enriched"


def test_managed_team_view_uses_state_only_during_initial_enrichment(monkeypatch) -> None:
    from fsffl.product.runtime import UserRuntimeContext
    from fsffl.product import webapp as product_webapp

    runtime = UserRuntimeContext(
        user_id="u1",
        league_state=_canonical_state(),
        selected_team_id="a",
        forecast_evidence=object(),  # type: ignore[arg-type]
    )

    def unexpected_forecast_rebuild(_runtime):
        raise AssertionError("foreground read rebuilt forecast-lineup analytics")

    monkeypatch.setattr(
        product_webapp,
        "_forecast_lineup_result",
        unexpected_forecast_rebuild,
    )
    payload = product_webapp._managed_team_view_payload(
        runtime,
        state_only_while_enriching=True,
    )
    assert payload["team_id"] == "a"
    assert payload["context"]["warnings"][0]["code"] == "team_runtime_not_enriched"


def test_home_and_franchise_use_lightweight_read_path_while_job_is_active() -> None:
    source = Path("src/fsffl/product/webapp.py").read_text()
    assert source.count("state_only_while_enriching=enrichment_running") >= 2
    assert 'current_job.status.value in {"queued", "running"}' in source


def test_failed_forecast_reports_exact_blocked_stage_and_keeps_state_usable(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")

    def failed_forecast(_state):
        raise RuntimeError("forecast source gate")

    client = TestClient(
        create_app(
            state_loader=lambda _: _canonical_state(),
            forecast_loader=failed_forecast,
        )
    )
    client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    client.post("/api/select-team", json={"team_id": "a"})
    started = client.post("/api/intelligence/jobs")
    assert started.status_code == 200

    deadline = monotonic() + 2
    status_payload = None
    while monotonic() < deadline:
        status_payload = client.get("/api/intelligence/status").json()
        if status_payload["job"]["status"] == "failed":
            break
        sleep(0.01)

    assert status_payload is not None
    assert status_payload["job"]["status"] == "failed"
    assert status_payload["job"]["failure_phase"] == "building_forecasts"
    assert status_payload["blocked_stage"] == "forecast"
    assert status_payload["served_state"]["league_id"] == "sleeper:123"
    assert status_payload["served_state"]["selected_team_id"] == "a"
    assert status_payload["served_state"]["roster_usable"] is True
    readiness = {item["stage"]: item for item in status_payload["stages"]}
    assert readiness["state"]["readiness"] == "ready"
    assert readiness["analytics"]["readiness"] == "ready"
    assert readiness["forecast"]["readiness"] == "blocked"
    assert "roster State remains usable" in readiness["forecast"]["message"]

    team = client.get("/api/my-team")
    assert team.status_code == 200
    assert team.json()["team_id"] == "a"



def test_partial_forecast_job_completes_without_simulation_and_keeps_forecast_visible(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    state = _canonical_state()
    observation = SimpleNamespace(as_of=state.as_of)
    family = SimpleNamespace(
        model_dump=lambda mode="json": {
            "family": "kicker",
            "status": "UNSUPPORTED",
            "supported_rule_stats": [],
            "provisional_rule_stats": [],
            "omitted_rule_stats": ["fgm_50p"],
            "reason_codes": ["separate_k_dst_forecast_authority_required"],
            "blocks_full_downstream_authority": True,
        }
    )
    runtime_result = SimpleNamespace(
        partial_fantasy_point_forecasts=(),
        family_coverage=(family,),
        simulation_authority_blockers=(
            "separate_k_dst_forecast_authority_required",
        ),
        simulation_material_partial_player_ids=(),
        model_version="fixture-shared-forecast-v1",
        evaluation_as_of=state.as_of,
    )
    evidence = SimpleNamespace(
        raw_forecasts=(observation,),
        league_scored_forecasts=(),
        successful_source_ids=("provider-a", "provider-b"),
        failed_sources=(),
        uncertainty_ready=False,
        runtime_result=runtime_result,
        evidence_basis="live_full_season",
        model_version="fixture-evidence-v1",
    )
    value = SimpleNamespace(
        league_state_id=state.state_id,
        estimates=(),
        successful_source_ids=(),
        coverage="unavailable",
        fsffl_cardinal_values=(),
        cardinal_player_coverage="unavailable",
    )
    simulation_calls = []

    def should_not_simulate(*args, **kwargs):
        simulation_calls.append((args, kwargs))
        raise AssertionError("partial Forecast must not be silently promoted to Simulation")

    client = TestClient(
        create_app(
            state_loader=lambda _: state,
            forecast_loader=lambda _state: evidence,
            simulation_loader=should_not_simulate,
            value_loader=lambda _state: value,
        )
    )
    client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    selected = client.post("/api/select-team", json={"team_id": "a"})
    assert selected.status_code == 200

    deadline = monotonic() + 2
    current = None
    while monotonic() < deadline:
        current = client.get("/api/intelligence/jobs/current").json()
        if current["status"] == "completed":
            break
        sleep(0.01)

    assert current is not None
    assert current["status"] == "completed"
    assert "Forecast and current Value evidence were atomically published" in current["message"]
    assert "Simulation remains unavailable" in current["message"]
    assert "separate_k_dst_forecast_authority_required" in current["message"]
    assert simulation_calls == []
    assert current["forecast_ready"] is True
    assert current["forecast_raw_observation_count"] == 1
    assert current["simulation_ready"] is False
    assert current["value_ready"] is False

    status_payload = client.get("/api/intelligence/status").json()
    assert status_payload["forecast_raw_observation_count"] == 1
    assert status_payload["forecast_simulation_blockers"] == [
        "separate_k_dst_forecast_authority_required"
    ]
    readiness = {
        item["stage"]: item
        for item in status_payload["stages"]
    }
    assert readiness["forecast"]["readiness"] == "ready"
    assert readiness["team_utility"]["readiness"] == "waiting_for_input"

    coverage = client.get("/api/forecast/current/coverage")
    assert coverage.status_code == 200
    payload = coverage.json()
    assert payload["raw_observation_count"] == 1
    assert payload["authoritative_scored_count"] == 0
    assert payload["simulation_authority_blockers"] == [
        "separate_k_dst_forecast_authority_required"
    ]



def _full_runtime_fixture(state: LeagueState):
    observation = SimpleNamespace(as_of=state.as_of)
    runtime_result = SimpleNamespace(
        partial_fantasy_point_forecasts=(),
        family_coverage=(),
        simulation_authority_blockers=(),
        simulation_material_partial_player_ids=(),
        evaluation_as_of=state.as_of,
    )
    evidence = SimpleNamespace(
        raw_forecasts=(observation,),
        league_scored_forecasts=(observation,),
        successful_source_ids=("provider-a", "provider-b"),
        failed_sources=(),
        uncertainty_ready=True,
        runtime_result=runtime_result,
        evidence_basis="live_full_season",
        model_version="fixture-full-evidence-v1",
    )
    simulation = SimpleNamespace(
        league_view=SimpleNamespace(
            context=SimpleNamespace(league_state_id=state.state_id)
        ),
        simulation_result=SimpleNamespace(simulation_count=50_000),
        team_views=(),
    )
    value = SimpleNamespace(
        league_state_id=state.state_id,
        estimates=(object(),),
        successful_source_ids=("market-a",),
        coverage=1.0,
        fsffl_cardinal_values=(),
        cardinal_player_coverage=0.0,
        pick_variant_market_values=(),
    )
    return evidence, simulation, value


def test_manual_refresh_syncs_state_before_any_intelligence_loader(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    initial = _canonical_state()
    synced = initial.model_copy(
        update={"as_of": datetime(2026, 9, 6, tzinfo=UTC)}
    )
    states = [synced]
    loader_states: list[tuple[str, str]] = []
    store = PrivateBetaRuntimeStore()
    store.set_league_state("local-beta-user", initial)
    store.select_team("local-beta-user", "a")

    def state_loader(_league_id: str) -> LeagueState:
        return states.pop(0)

    def forecast_loader(state: LeagueState):
        loader_states.append(("forecast", state.state_id))
        return _full_runtime_fixture(state)[0]

    def simulation_loader(state: LeagueState, _evidence):
        loader_states.append(("simulation", state.state_id))
        return _full_runtime_fixture(state)[1]

    def value_loader(state: LeagueState):
        loader_states.append(("value", state.state_id))
        return _full_runtime_fixture(state)[2]

    client = TestClient(
        create_app(
            runtime_store=store,
            state_loader=state_loader,
            forecast_loader=forecast_loader,
            simulation_loader=simulation_loader,
            value_loader=value_loader,
        )
    )
    assert client.get("/api/product-context").json()["state_id"] == initial.state_id

    started = client.post("/api/intelligence/jobs")
    assert started.status_code == 200

    deadline = monotonic() + 2
    current = None
    while monotonic() < deadline:
        current = client.get("/api/intelligence/jobs/current").json()
        if current["status"] == "completed":
            break
        sleep(0.01)

    assert current is not None
    assert current["status"] == "completed"
    assert current["state_id"] == synced.state_id
    assert loader_states == [
        ("forecast", synced.state_id),
        ("simulation", synced.state_id),
        ("value", synced.state_id),
    ]


def test_exact_state_reuse_skips_rebuild_loaders(monkeypatch) -> None:
    from fsffl.product.runtime import PrivateBetaRuntimeStore

    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    state = _canonical_state()
    evidence, simulation, value = _full_runtime_fixture(state)

    class ReuseStore(PrivateBetaRuntimeStore):
        def restore_exact_state_intelligence(self, user_id: str):
            current = self.get(user_id)
            assert current.league_state is not None
            assert current.league_state.state_id == state.state_id
            restored = self.set_intelligence_bundle(
                user_id,
                league_state=current.league_state,
                forecast_evidence=evidence,
                simulation_analytics=simulation,
                value_evidence=value,
            )
            return restored

    calls: list[str] = []
    product_calls: list[str] = []

    def reconcile_product(runtime):
        assert runtime.league_state is not None
        assert runtime.league_state.state_id == state.state_id
        product_calls.append(runtime.league_state.state_id)
        return {"status": "full", "reason": "fixture Intrinsic ready"}

    def fail_forecast(_state):
        calls.append("forecast")
        raise AssertionError("exact-state Forecast should be reused")

    def fail_simulation(_state, _evidence):
        calls.append("simulation")
        raise AssertionError("exact-state Simulation should be reused")

    def fail_value(_state):
        calls.append("value")
        raise AssertionError("exact-state Value should be reused")

    client = TestClient(
        create_app(
            runtime_store=ReuseStore(),
            state_loader=lambda _league_id: state,
            forecast_loader=fail_forecast,
            simulation_loader=fail_simulation,
            value_loader=fail_value,
            product_capability_reconciler=reconcile_product,
        )
    )
    client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    selected = client.post("/api/select-team", json={"team_id": "a"})
    assert selected.status_code == 200

    deadline = monotonic() + 2
    current = None
    while monotonic() < deadline:
        current = client.get("/api/intelligence/jobs/current").json()
        if current["status"] == "completed":
            break
        sleep(0.01)

    assert current is not None
    assert current["status"] == "completed"
    assert "compatible governed intelligence were atomically published" in current["message"]
    assert current["forecast_ready"] is True
    assert current["simulation_ready"] is True
    assert current["value_ready"] is True
    assert calls == []
    assert product_calls == [state.state_id]



def test_provider_outage_does_not_run_live_acquisition_after_compatible_replay(
    monkeypatch,
) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    state = _canonical_state()
    observation = SimpleNamespace(as_of=state.as_of)
    runtime_result = SimpleNamespace(
        partial_fantasy_point_forecasts=(),
        family_coverage=(),
        simulation_authority_blockers=("replayed_partial_authority",),
        simulation_material_partial_player_ids=(),
        evaluation_as_of=state.as_of,
    )
    replayed = SimpleNamespace(
        raw_forecasts=(observation,),
        league_scored_forecasts=(),
        successful_source_ids=("provider-a", "provider-b"),
        failed_sources=("live-provider-outage",),
        uncertainty_ready=False,
        runtime_result=runtime_result,
        evidence_basis="live_full_season",
        model_version="fixture-replayed-evidence-v1",
    )
    value = SimpleNamespace(
        league_state_id=state.state_id,
        estimates=(),
        successful_source_ids=(),
        coverage="unavailable",
        fsffl_cardinal_values=(),
        cardinal_player_coverage="unavailable",
        pick_variant_market_values=(),
    )

    class ReplayStore(PrivateBetaRuntimeStore):
        def restore_exact_state_intelligence(self, user_id: str):
            current = self.get(user_id)
            assert current.league_state is not None
            return self.set_forecast_evidence(
                user_id,
                replayed,
                refreshed_league_state=current.league_state,
            )

        def forecast_replay_decision(self, user_id: str):
            current = self.get(user_id)
            assert current.league_state is not None
            return {
                "selection": "raw_replay",
                "raw_compatibility": "compatible",
                "reason": "governed_raw_provider_ensemble_replayed",
                "target_state_id": current.league_state.state_id,
                "fresh_acquisition_required": False,
            }

    acquisition_calls: list[str] = []

    def unavailable_provider_acquisition(_state):
        acquisition_calls.append("forecast")
        raise AssertionError(
            "compatible replay must be attempted before live provider acquisition"
        )

    client = TestClient(
        create_app(
            runtime_store=ReplayStore(),
            state_loader=lambda _league_id: state,
            forecast_loader=unavailable_provider_acquisition,
            simulation_loader=lambda *_args, **_kwargs: (_ for _ in ()).throw(
                AssertionError("blocked replayed Simulation must not run")
            ),
            value_loader=lambda _state: value,
        )
    )
    assert client.post(
        "/api/connect/sleeper",
        json={"league_external_id": "123"},
    ).status_code == 200
    selected = client.post("/api/select-team", json={"team_id": "a"})
    assert selected.status_code == 200
    current = _wait_completed(client)

    assert current["status"] == "completed"
    assert acquisition_calls == []
    assert current["forecast_ready"] is True
    assert current["simulation_ready"] is False
    assert current["forecast_replay_decision"]["selection"] == "raw_replay"
    status = client.get("/api/intelligence/status").json()
    assert status["forecast_replay_decision"]["raw_compatibility"] == "compatible"
    assert status["forecast_replay_decision"]["fresh_acquisition_required"] is False


def _canonical_state_for(external_id: str, *, day: int = 5) -> LeagueState:
    as_of = datetime(2026, 9, day, tzinfo=UTC)
    league_id = f"sleeper:{external_id}"
    league = League(
        league_id=league_id,
        name=f"League {external_id}",
        season=2026,
        rules=LeagueRules(team_count=2, roster_size=1, lineup=(), scoring=()),
    )
    teams = (
        Team(team_id=f"{external_id}-a", league_id=league_id, display_name="Alpha"),
        Team(team_id=f"{external_id}-b", league_id=league_id, display_name="Beta"),
    )
    return LeagueState(
        league=league,
        as_of=as_of,
        teams=teams,
        team_states=(
            TeamState(team_id=teams[0].team_id, roster=()),
            TeamState(team_id=teams[1].team_id, roster=()),
        ),
        players=(),
        player_states=(),
    )


def _wait_completed(client: TestClient, *, timeout: float = 2.0) -> dict[str, object]:
    deadline = monotonic() + timeout
    payload = {}
    while monotonic() < deadline:
        payload = client.get("/api/intelligence/jobs/current").json()
        if payload.get("status") in {"completed", "failed", "interrupted"}:
            return payload
        sleep(0.01)
    return payload


def test_manual_refresh_reuses_exact_state_bundle_on_repeated_no_change_sync(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    current = _canonical_state_for("123")
    calls = {"state": 0, "forecast": 0, "simulation": 0, "value": 0}

    def state_loader(_league_id: str) -> LeagueState:
        calls["state"] += 1
        return current

    def forecast_loader(state: LeagueState):
        calls["forecast"] += 1
        return _full_runtime_fixture(state)[0]

    def simulation_loader(state: LeagueState, _evidence):
        calls["simulation"] += 1
        return _full_runtime_fixture(state)[1]

    def value_loader(state: LeagueState):
        calls["value"] += 1
        return _full_runtime_fixture(state)[2]

    store = PrivateBetaRuntimeStore()
    store.set_league_state("local-beta-user", current)
    store.select_team("local-beta-user", "123-a")
    client = TestClient(
        create_app(
            runtime_store=store,
            state_loader=state_loader,
            forecast_loader=forecast_loader,
            simulation_loader=simulation_loader,
            value_loader=value_loader,
        )
    )

    first = client.post("/api/intelligence/jobs")
    assert first.status_code == 200
    completed = _wait_completed(client)
    assert completed["status"] == "completed"
    assert calls == {"state": 1, "forecast": 1, "simulation": 1, "value": 1}

    second = client.post("/api/intelligence/jobs")
    assert second.status_code == 200
    reused = _wait_completed(client)
    assert reused["status"] == "completed"
    assert "verified current; no rebuild was required" in reused["message"]
    assert calls == {"state": 2, "forecast": 1, "simulation": 1, "value": 1}


def test_explicit_refresh_uses_working_promoter_for_pending_owned_seed(monkeypatch):
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    state = _canonical_state_for("123")
    owner = "local-beta-user"
    store = PrivateBetaRuntimeStore()
    store.set_league_state(owner, state)
    store.select_team(owner, "123-a")
    loads = []

    def forecast_loader(st):
        loads.append(st.state_id)
        return _full_runtime_fixture(st)[0]

    app = create_app(
        runtime_store=store, state_loader=lambda _: state, forecast_loader=forecast_loader,
        simulation_loader=lambda st, _: _full_runtime_fixture(st)[1],
        value_loader=lambda st: _full_runtime_fixture(st)[2],
    )
    client = TestClient(app)
    assert client.post("/api/intelligence/refresh-forecasts").status_code == 200
    assert _wait_completed(client)["status"] == "completed"
    promoted = []
    app.state.working_seed_pending = lambda published, synced: (
        published.user_id == owner and synced.state_id == state.state_id and not promoted
    )

    def promote(user, working):
        assert user == owner
        assert store.working_target_state_id(user) == working.league_state.state_id == state.state_id
        promoted.append(working.league_state.state_id)
        return SimpleNamespace(publication_generation_id="qualified-fixture")

    app.state.presentation_promoter = promote
    assert client.post("/api/intelligence/refresh-forecasts").status_code == 200
    completed = _wait_completed(client)
    assert completed["status"] == "completed", completed
    assert promoted == loads == [state.state_id]

    assert client.post("/api/intelligence/refresh-forecasts").status_code == 200
    assert "no rebuild was required" in _wait_completed(client)["message"]
    assert promoted == loads == [state.state_id]


def test_cross_league_switch_never_serves_old_league_intelligence(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    league_a = _canonical_state_for("123", day=5)
    league_b = _canonical_state_for("456", day=6)
    states = {"123": league_a, "456": league_b}
    loader_states: list[tuple[str, str]] = []

    def state_loader(external_id: str) -> LeagueState:
        return states[external_id]

    def forecast_loader(state: LeagueState):
        loader_states.append(("forecast", state.league.league_id))
        return _full_runtime_fixture(state)[0]

    def simulation_loader(state: LeagueState, _evidence):
        loader_states.append(("simulation", state.league.league_id))
        return _full_runtime_fixture(state)[1]

    def value_loader(state: LeagueState):
        loader_states.append(("value", state.league.league_id))
        return _full_runtime_fixture(state)[2]

    client = TestClient(
        create_app(
            state_loader=state_loader,
            forecast_loader=forecast_loader,
            simulation_loader=simulation_loader,
            value_loader=value_loader,
        )
    )

    assert client.post(
        "/api/connect/sleeper",
        json={"league_external_id": "123"},
    ).status_code == 200
    assert client.post("/api/select-team", json={"team_id": "123-a"}).status_code == 200
    assert _wait_completed(client)["status"] == "completed"
    before = client.get("/api/product-context").json()
    assert before["league_id"] == "sleeper:123"
    assert before["simulation_ready"] is True

    switched = client.post(
        "/api/connect/sleeper",
        json={"league_external_id": "456"},
    )
    assert switched.status_code == 200
    switched_payload = switched.json()
    assert switched_payload["league_id"] == "sleeper:456"
    assert switched_payload["state_id"] == league_b.state_id
    assert switched_payload["team_id"] is None
    # A tiny fixture can finish the new league's atomic generation before the
    # connect response is serialized. Either pre-publication or fully-published B
    # is valid; the prior A generation must never leak across the league boundary.
    if switched_payload["simulation_ready"]:
        assert switched_payload["value_ready"] is True
        assert switched_payload["publication_generation_id"] != before["publication_generation_id"]
    else:
        assert switched_payload["value_ready"] is False
        assert switched_payload["publication_generation_id"] is None

    selected_b = client.post("/api/select-team", json={"team_id": "456-a"})
    assert selected_b.status_code == 200
    completed = _wait_completed(client)
    assert completed["status"] == "completed"
    after = client.get("/api/product-context").json()
    assert after["league_id"] == "sleeper:456"
    assert after["state_id"] == league_b.state_id
    assert after["forecast_ready"] is True
    assert after["simulation_ready"] is True
    assert after["value_ready"] is True
    assert loader_states == [
        ("forecast", "sleeper:123"),
        ("simulation", "sleeper:123"),
        ("value", "sleeper:123"),
        ("forecast", "sleeper:456"),
        ("simulation", "sleeper:456"),
        ("value", "sleeper:456"),
    ]



def test_capability_readiness_does_not_globalize_non_material_partial_subject() -> None:
    partial = SimpleNamespace(
        player_id="free-agent-partial",
        omitted_rule_stats=("fum_lost",),
    )
    runtime_result = SimpleNamespace(
        partial_fantasy_point_forecasts=(partial,),
        fumbles_lost_non_material_partial_player_ids=("free-agent-partial",),
        simulation_material_partial_player_ids=(),
        simulation_authority_blockers=(),
    )
    evidence = SimpleNamespace(
        raw_forecasts=(object(),),
        league_scored_forecasts=(object(),),
        runtime_result=runtime_result,
    )
    runtime = SimpleNamespace(
        forecast_evidence=evidence,
        simulation_analytics=SimpleNamespace(),
        value_evidence=SimpleNamespace(
            estimates=(object(),),
            fsffl_cardinal_values=(),
            pick_variant_market_values=(),
        ),
    )

    readiness = _runtime_capability_readiness(runtime)

    assert readiness["forecast"]["status"] == "non_material_partial"
    assert readiness["forecast"]["partial_scored_count"] == 1
    assert readiness["forecast"]["material_partial_player_ids"] == []
    assert readiness["forecast"]["non_material_partial_scored_count"] == 1
    assert readiness["forecast"]["non_material_partial_player_ids"] == [
        "free-agent-partial"
    ]
    assert readiness["forecast"]["scoring_coverage_full"] is False
    assert readiness["forecast"]["consumer_usable"] is True
    assert "NON_MATERIAL_PARTIAL" in readiness["forecast"]["reason"]
    assert readiness["simulation"]["status"] == "full"
    assert readiness["overall_status"] == "full"


def test_capability_readiness_does_not_mislabel_other_nonblocking_partial_as_fumbles_authority() -> None:
    partial = SimpleNamespace(
        player_id="free-agent-partial",
        omitted_rule_stats=("mystery_bonus",),
    )
    runtime_result = SimpleNamespace(
        partial_fantasy_point_forecasts=(partial,),
        fumbles_lost_non_material_partial_player_ids=(),
        fumbles_lost_material_partial_player_ids=(),
        simulation_material_partial_player_ids=(),
        simulation_authority_blockers=(),
    )
    evidence = SimpleNamespace(
        raw_forecasts=(object(),),
        league_scored_forecasts=(object(),),
        runtime_result=runtime_result,
    )
    runtime = SimpleNamespace(
        forecast_evidence=evidence,
        simulation_analytics=SimpleNamespace(),
        value_evidence=SimpleNamespace(
            estimates=(object(),),
            fsffl_cardinal_values=(),
            pick_variant_market_values=(),
        ),
    )

    readiness = _runtime_capability_readiness(runtime)

    assert readiness["forecast"]["status"] == "partial_nonblocking"
    assert readiness["forecast"]["consumer_usable"] is True
    assert "NON_MATERIAL_PARTIAL" not in readiness["forecast"]["reason"]
    assert readiness["overall_status"] == "full"


def test_capability_readiness_keeps_material_partial_subject_provisional() -> None:
    partial = SimpleNamespace(player_id="active-partial")
    runtime_result = SimpleNamespace(
        partial_fantasy_point_forecasts=(partial,),
        simulation_material_partial_player_ids=("active-partial",),
        simulation_authority_blockers=("partial_player_scoring_coordinates_present",),
    )
    evidence = SimpleNamespace(
        raw_forecasts=(object(),),
        league_scored_forecasts=(object(),),
        runtime_result=runtime_result,
    )
    runtime = SimpleNamespace(
        forecast_evidence=evidence,
        simulation_analytics=None,
        value_evidence=SimpleNamespace(
            estimates=(object(),),
            fsffl_cardinal_values=(),
            pick_variant_market_values=(),
        ),
    )

    readiness = _runtime_capability_readiness(runtime)

    assert readiness["forecast"]["status"] == "partial_provisional"
    assert readiness["forecast"]["material_partial_player_ids"] == ["active-partial"]
    assert readiness["simulation"]["status"] == "unavailable"
    assert readiness["overall_status"] == "partial"



class _BlockingCheckpointRuntimeStore(PrivateBetaRuntimeStore):
    def __init__(self) -> None:
        super().__init__()
        self.checkpoint_started = Event()
        self.release_checkpoint = Event()
        self.wait_calls = 0

    def wait_for_checkpoint(self, user_id: str, *, timeout: float = 30.0) -> bool:
        self.wait_calls += 1
        self.checkpoint_started.set()
        return self.release_checkpoint.wait(timeout=2)


def test_intelligence_job_does_not_complete_before_final_durable_checkpoint() -> None:
    state = _canonical_state()
    store = _BlockingCheckpointRuntimeStore()
    store.set_league_state("u-durable", state)
    store.select_team("u-durable", "a")

    evidence = SimpleNamespace(
        raw_forecasts=(SimpleNamespace(as_of=state.as_of),),
        league_scored_forecasts=(),
        successful_source_ids=("provider-a", "provider-b"),
        failed_sources=(),
        uncertainty_ready=False,
        runtime_result=SimpleNamespace(
            partial_fantasy_point_forecasts=(),
            family_coverage=(),
            simulation_authority_blockers=("test_authority_blocker",),
            model_version="fixture-runtime-v1",
            evaluation_as_of=state.as_of,
        ),
        evidence_basis="fixture",
        model_version="fixture-evidence-v1",
    )
    value = SimpleNamespace(
        league_state_id=state.state_id,
        estimates=(),
        fsffl_cardinal_values=(),
        pick_variant_market_values=(),
        cardinal_player_coverage="unavailable",
        successful_source_ids=(),
        coverage="unavailable",
    )

    application = create_app(
        runtime_store=store,
        state_loader=lambda _external_id: state,
        forecast_loader=lambda _state: evidence,
        simulation_loader=lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("blocked Simulation must not run")
        ),
        value_loader=lambda _state: value,
    )

    started = application.state.start_intelligence_reconciliation("u-durable")
    assert started["job_id"]
    assert store.checkpoint_started.wait(timeout=1)

    running = application.state.intelligence_jobs.current("u-durable")
    assert running is not None
    assert running.status.value == "running"
    assert running.phase.value == "attaching_results"

    store.release_checkpoint.set()
    deadline = monotonic() + 2
    while monotonic() < deadline:
        current = application.state.intelligence_jobs.current("u-durable")
        if current is not None and current.status.value == "completed":
            break
        sleep(0.01)

    assert current is not None
    assert current.status.value == "completed"
    assert store.wait_calls == 1



def test_old_league_worker_cannot_mutate_or_abort_new_league_working_generation(
    monkeypatch,
) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    state_a = _canonical_state()
    league_b = state_a.league.model_copy(
        update={"league_id": "sleeper:456", "name": "Second League"}
    )
    state_b = state_a.model_copy(
        update={
            "league": league_b,
            "teams": tuple(
                team.model_copy(update={"league_id": league_b.league_id})
                for team in state_a.teams
            ),
        }
    )

    old_forecast_started = Event()
    release_old_forecast = Event()
    new_forecast_started = Event()
    release_new_forecast = Event()

    def state_loader(external_id: str) -> LeagueState:
        return state_a if external_id == "123" else state_b

    def forecast_loader(current: LeagueState):
        if current.league.league_id == state_a.league.league_id:
            old_forecast_started.set()
            assert release_old_forecast.wait(timeout=3)
        else:
            new_forecast_started.set()
            assert release_new_forecast.wait(timeout=3)
        return _full_runtime_fixture(current)[0]

    store = PrivateBetaRuntimeStore()
    application = create_app(
        runtime_store=store,
        state_loader=state_loader,
        forecast_loader=forecast_loader,
        simulation_loader=lambda current, _evidence: _full_runtime_fixture(current)[1],
        value_loader=lambda current: _full_runtime_fixture(current)[2],
    )
    client = TestClient(application)

    assert client.post(
        "/api/connect/sleeper",
        json={"league_external_id": "123"},
    ).status_code == 200
    selected_a = client.post("/api/select-team", json={"team_id": "a"})
    assert selected_a.status_code == 200
    old_job = application.state.intelligence_jobs.current("local-beta-user")
    assert old_job is not None
    old_job_id = old_job.job_id
    assert old_forecast_started.wait(timeout=2)

    # Switching leagues starts a new reconciliation while the old worker is still
    # blocked in Forecast construction.
    switched = client.post(
        "/api/connect/sleeper",
        json={"league_external_id": "456"},
    )
    assert switched.status_code == 200
    assert switched.json()["team_id"] is None
    selected_b = client.post("/api/select-team", json={"team_id": "a"})
    assert selected_b.status_code == 200
    replacement = application.state.intelligence_jobs.current("local-beta-user")
    assert replacement is not None
    assert replacement.job_id != old_job_id
    assert replacement.status.value == "queued"

    # The production coordinator intentionally has one intelligence worker, so B is
    # queued while A is still blocked. Let A return after the league identity has
    # changed; it must interrupt without attaching A's evidence to B.
    release_old_forecast.set()
    deadline = monotonic() + 2
    old_job = application.state.intelligence_jobs.get(old_job_id)
    while (
        old_job is not None
        and old_job.status.value not in {"interrupted", "failed", "completed"}
        and monotonic() < deadline
    ):
        sleep(0.01)
        old_job = application.state.intelligence_jobs.get(old_job_id)

    assert old_job is not None
    assert old_job.status.value == "interrupted"

    # Once A has relinquished the sole worker, the already-queued B reconciliation
    # starts and owns the new working generation. A's ownership-aware cleanup must
    # not have changed B's published league identity.
    assert new_forecast_started.wait(timeout=2)
    assert store.working_generation_active("local-beta-user")
    assert (
        store.working_context("local-beta-user").league_state.league.league_id
        == state_b.league.league_id
    )

    release_new_forecast.set()
    terminal = _wait_completed(client)
    assert terminal["status"] == "completed"
    final = store.get("local-beta-user")
    assert final.league_state is not None
    assert final.league_state.league.league_id == state_b.league.league_id


def test_custom_product_capability_reader_prevents_core_only_false_green(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    state = _canonical_state()
    store = PrivateBetaRuntimeStore()
    store.set_league_state("local-beta-user", state)
    evidence, simulation, value = _full_runtime_fixture(state)
    store.set_intelligence_bundle(
        "local-beta-user",
        league_state=state,
        forecast_evidence=evidence,
        simulation_analytics=simulation,
        value_evidence=value,
    )

    def hosted_readiness(runtime):
        base = _runtime_capability_readiness(runtime)
        base["intrinsic"] = {
            "status": "unavailable",
            "reason": "fixture Intrinsic unavailable",
        }
        base["overall_status"] = "partial"
        base["product_required_capabilities"] = [
            "forecast",
            "simulation",
            "current_value",
            "intrinsic",
        ]
        return base

    client = TestClient(
        create_app(
            runtime_store=store,
            capability_readiness_reader=hosted_readiness,
        )
    )
    context = client.get("/api/product-context").json()
    status = client.get("/api/intelligence/status").json()

    assert context["forecast_ready"] is True
    assert context["simulation_ready"] is True
    assert context["value_ready"] is True
    assert context["capability_readiness"]["overall_status"] == "partial"
    assert context["capability_readiness"]["intrinsic"]["status"] == "unavailable"
    assert context["capability_readiness"]["as_of"] == state.as_of.isoformat()
    assert status["capability_readiness"]["overall_status"] == "partial"


def test_product_capability_failure_phase_is_reported_separately_from_core_authority(monkeypatch) -> None:
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    state = _canonical_state()

    def reconcile_product(_runtime):
        raise RuntimeError("intrinsic fixture boom")

    client = TestClient(
        create_app(
            state_loader=lambda _league_id: state,
            forecast_loader=lambda current: _full_runtime_fixture(current)[0],
            simulation_loader=lambda current, _evidence: _full_runtime_fixture(current)[1],
            value_loader=lambda current: _full_runtime_fixture(current)[2],
            product_capability_reconciler=reconcile_product,
        )
    )
    client.post("/api/connect/sleeper", json={"league_external_id": "123"})
    selected = client.post("/api/select-team", json={"team_id": "a"})
    assert selected.status_code == 200
    terminal = _wait_completed(client)

    assert terminal["status"] == "failed"
    assert terminal["failure_phase"] == "building_intrinsic"
    status = client.get("/api/intelligence/status").json()
    assert status["blocked_stage"] == "intrinsic"
    # Core evidence may complete in the working generation, but a failed required
    # product capability must not expose that half-built generation.
    assert status["forecast_raw_observation_count"] == 0
    assert status["value_ready"] is False
    assert status["capability_readiness"]["publication"]["working_generation_active"] is False

def test_product_context_surface_resolution_reuses_one_reader_result() -> None:
    observed: dict[str, object] = {}
    surface_payload = {
        "league_id": "sleeper:123",
        "league_state_id": "state-current",
        "publication_generation_id": "generation-current",
        "intelligence_freshness": {
            "status": "current",
            "target_league_id": "sleeper:123",
            "target_state_id": "state-current",
            "publication_generation_id": "generation-current",
        },
    }

    def load_surface(user_id, runtime, surface):
        observed["loader"] = (user_id, runtime, surface)
        return surface_payload

    def readiness(
        runtime,
        *,
        presentation_payload=None,
        presentation_resolved=False,
    ):
        observed["readiness"] = (
            runtime,
            presentation_payload,
            presentation_resolved,
        )
        return {"overall_status": "full", "served_last_good": {"available": False}}

    client = TestClient(
        create_app(
            presentation_payload_loader=load_surface,
            capability_readiness_reader=readiness,
        )
    )
    response = client.get("/api/product-context?presentation_surface=home")
    assert response.status_code == 200
    payload = response.json()

    assert payload["presentation_payload"] == surface_payload
    assert observed["loader"][0] == "local-beta-user"
    assert observed["loader"][2] == "home"
    assert observed["readiness"][0] is observed["loader"][1]
    assert observed["readiness"][1] == surface_payload
    assert observed["readiness"][2] is True


def test_simulation_readiness_names_uncovered_player_and_injury():
    from fsffl.state.models import Player, PlayerState, Position, Provenance

    state = _canonical_state()
    src = Provenance(source="test", retrieved_at=state.as_of, effective_at=state.as_of)
    state = state.model_copy(update={
        "players": (Player(player_id="qb", full_name="Uncovered Quarterback", position=Position.QB),),
        "player_states": (PlayerState(player_id="qb", status="injured", as_of=state.as_of, provenance=src),),
    })
    evidence = SimpleNamespace(runtime_result=None, simulation_missing_player_ids=("qb",))
    runtime = SimpleNamespace(league_state=state, forecast_evidence=evidence,
                              simulation_analytics=None, value_evidence=None)
    readiness = _runtime_capability_readiness(runtime)
    assert readiness["simulation"]["status"] == "unavailable"
    assert "Uncovered Quarterback (injured, return date unverified)" in readiness["simulation"]["reason"]


def test_operator_shared_annual_launch_reuses_the_same_state_and_publishes_once(monkeypatch):
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    state = _canonical_state_for("123")
    owner = "local-beta-user"
    store = PrivateBetaRuntimeStore()
    store.set_league_state(owner, state)
    store.select_team(owner, "123-a")
    forecast, simulation, value = _full_runtime_fixture(state)
    store.set_intelligence_bundle(
        owner, league_state=state, forecast_evidence=forecast,
        simulation_analytics=simulation, value_evidence=value,
    )
    store.bind_publication_generation_id(owner, "preview")
    calls = []
    def forbidden(*args, **kwargs):
        raise AssertionError("Operator cutover must not fetch or rebuild core projections")
    def prepare(context):
        assert context.league_state.state_id == state.state_id
        assert context.forecast_evidence is forecast
        assert store.get(owner).publication_generation_id == "preview"
        staged = store.bind_working_annual_forecast(context, SimpleNamespace(mode="qualified"))
        store.complete_working_annual_values(staged, "current", "career", "career-storage")
        calls.append("prepare")
        return {"status": "full"}
    app = create_app(
        runtime_store=store, state_loader=forbidden, forecast_loader=forbidden,
        simulation_loader=forbidden, value_loader=forbidden, product_capability_reconciler=prepare,
    )
    def promote(user, working):
        assert user == owner
        observed = []
        reader = Thread(target=lambda: observed.append(store.get(owner).publication_generation_id))
        reader.start()
        reader.join(timeout=1)
        assert observed == ["preview"]
        assert working.working_annual_dependencies == ("current", "career", "career-storage")
        calls.append("publish")
        return SimpleNamespace(publication_generation_id="shared")
    app.state.shared_annual_cutover_pending = lambda ctx: ctx.publication_generation_id == "preview"
    app.state.presentation_promoter = promote
    with TestClient(app) as client:
        app.state.start_shared_annual_cutover(owner)
        first = _wait_completed(client)
        assert first["status"] == "completed", str(first)
        assert store.get(owner).publication_generation_id == "shared"
        app.state.start_shared_annual_cutover(owner)
        assert "No admitted" in _wait_completed(client)["message"]
    assert calls == ["prepare", "publish"]
