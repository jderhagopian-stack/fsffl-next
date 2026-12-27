from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from fsffl.forecast.future_contract import (
    CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE, FutureForecastContract,
)
from fsffl.forecast.nflverse_weekly_workload import WorkloadCapture
from fsffl.product.qualified_y23_continuity import (
    FLAG, VERSION, QualifiedY23Receipt, publish_owned_y23, read_exact_owned_y23,
)
from fsffl.state.models import Position


def _case():
    at = datetime(2026, 12, 9, tzinfo=UTC)
    state = SimpleNamespace(
        state_id="state-a", completed_through_week=13, as_of=at,
        league=SimpleNamespace(league_id="league-a", season=2026,
                               rules=SimpleNamespace(model_dump=lambda **kw: {"catch": 0.5})),
        players=(SimpleNamespace(player_id="sleeper:player:123", position=Position.QB),),
    )
    rt = SimpleNamespace(user_id="beta", league_state=state, forecast_evidence=SimpleNamespace(
        model_version="untouched-y1", runtime_result=SimpleNamespace(evaluation_as_of=at)))
    capture = WorkloadCapture(2026, 13, "a" * 64, "b" * 64, 193, 4327, ())
    receipt = QualifiedY23Receipt("a" * 64, "b" * 64, "c" * 64, "f" * 64, "d" * 64, "e" * 64, at)
    points = CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE
    contract = FutureForecastContract(
        evaluation_season=2026, scoring_coordinate=points, forecast_model_version=VERSION,
        forecast_source="test", forecasts=tuple({
            "player_id": "sleeper:player:123", "position": "QB", "evaluation_season": 2026,
            "year_index": n, "target_season": 2025 + n, "central_expectation": 120.0,
            "scoring_coordinate": points, "model_version": VERSION, "source": "test",
        } for n in (2, 3)),
    )
    class Store:
        def __init__(self):
            self.rows = {}
        def get_reusable_artifact(self, key):
            return self.rows.get(key)
        def put_artifact(self, record):
            self.rows[record.key] = record
    return rt, capture, receipt, contract, Store()


def test_closed_by_default_then_owns_exact_receipt_and_reads_after_reopen(monkeypatch):
    rt, capture, receipt, contract, store = _case()
    kwargs = dict(capture=capture, receipt=receipt, candidate=contract,
                  owns_state=lambda candidate: candidate is rt)
    monkeypatch.setenv("FSFFL_BETA_USERNAME", "beta")
    monkeypatch.delenv(FLAG, raising=False)
    assert not publish_owned_y23(store, rt, **kwargs) and not store.rows
    monkeypatch.setenv(FLAG, "1")
    assert publish_owned_y23(store, rt, **kwargs)
    assert publish_owned_y23(store, rt, **kwargs)
    assert len(store.rows) == 1
    reopened = type(store)()
    reopened.rows = store.rows.copy()
    assert read_exact_owned_y23(reopened, rt) == contract
    rt.league_state.state_id = "state-b"
    assert read_exact_owned_y23(reopened, rt) is None
    rt.league_state.state_id = "state-a"
    rt.user_id = "other-user"
    assert read_exact_owned_y23(reopened, rt) is None


def test_correct_coordinate_and_immutable_evidence_are_required(monkeypatch):
    rt, capture, receipt, contract, store = _case()
    monkeypatch.setenv("FSFFL_BETA_USERNAME", "beta")
    monkeypatch.setenv(FLAG, "1")
    kwargs = dict(capture=capture, receipt=receipt, candidate=contract,
                  owns_state=lambda _: True)
    assert not publish_owned_y23(store, rt, **{**kwargs, "owns_state": lambda _: False})
    for changed in (
        {"capture": replace(capture, completed_week=12)},
        {"receipt": replace(receipt, workload_asset_sha256="f" * 64)},
        {"candidate": contract.model_copy(update={"forecasts": contract.forecasts[:1]})},
    ):
        with pytest.raises(ValueError):
            publish_owned_y23(store, rt, **{**kwargs, **changed})
    assert not store.rows
    assert publish_owned_y23(store, rt, **kwargs)
    with pytest.raises(ValueError):
        publish_owned_y23(store, rt, **{
            **kwargs, "receipt": replace(receipt, identity_sha256="7" * 64)})
    assert len(store.rows) == 1


def test_real_player_cache_uses_exact_saved_sidecar_without_inference(monkeypatch):
    from fsffl.product.player_intelligence import PlayerFutureForecastCache
    rt, capture, receipt, contract, store = _case()
    monkeypatch.setenv("FSFFL_BETA_USERNAME", "beta")
    monkeypatch.setenv(FLAG, "1")
    assert publish_owned_y23(store, rt, capture=capture, receipt=receipt,
                             candidate=contract, owns_state=lambda _: True)
    calls = []
    incumbent = contract.model_copy(update={"forecast_model_version": "test-incumbent"})
    rt.forecast_evidence.league_scored_forecasts = rt.forecast_evidence.raw_forecasts = ()

    def legacy(**kwargs):
        calls.append(kwargs)
        return incumbent

    reads = []
    original_get = store.get_reusable_artifact

    def counted_read(key):
        reads.append(key)
        return original_get(key)

    monkeypatch.setattr(store, "get_reusable_artifact", counted_read)
    cache = PlayerFutureForecastCache(future_forecast_builder=legacy, persistence_store=store)
    assert cache.resolve(rt) == (contract, "current")
    assert cache.resolve(rt) == (contract, "current")
    assert len(reads) == 1 and not calls
    rt.league_state.state_id = "state-b"
    assert cache.resolve(rt) == (incumbent, "current")
    assert len(reads) > 1 and len(calls) == 1
    rt.league_state.state_id = "state-a"
    assert cache.clear_user_cache("not-beta") == 0
    assert cache.clear_user_cache("beta") == 2
    reads.clear()
    calls.clear()
    assert cache.resolve(rt) == (contract, "current")
    assert len(reads) == 1 and not calls
    monkeypatch.setenv(FLAG, "0")
    assert cache.resolve(rt) == (incumbent, "current")
    assert len(calls) == 1


def test_missing_player_is_distinct_from_missing_edition_and_respects_scope(monkeypatch):
    from fsffl.product.qualified_y23_continuity import display_y23_source

    rt, _, _, contract, _ = _case()
    monkeypatch.setenv("FSFFL_BETA_USERNAME", "beta")
    monkeypatch.setenv(FLAG, "1")
    contract = contract.model_copy(update={"provenance": {"completed_week": 13}})
    def source(future, player="absent"):
        return display_y23_source(rt, future, player_id=player)

    assert "missing_seasons" not in source(None)
    assert source(contract)["missing_seasons"] == [2027, 2028]
    assert source(contract)["completed_week"] == 13
    assert source(contract, contract.forecasts[0].player_id)["status"] == "qualified"
    partial = contract.model_copy(update={"forecasts": contract.forecasts[:1]})
    assert source(partial, contract.forecasts[0].player_id)["missing_seasons"] == [2028]
    for changed in ({"evaluation_season": 2027}, {"scoring_coordinate": "other"},
                    {"forecast_model_version": "older"}):
        assert "missing_seasons" not in source(contract.model_copy(update=changed))
    rt.user_id = "different"
    assert source(contract) is None
