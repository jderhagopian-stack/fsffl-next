"""Offline refresh through real HTTP jobs, persistence and restart selection."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Event
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from fsffl.forecast.models import ForecastMetric
from fsffl.persistence.runtime_cache import FORECAST_ARTIFACT_KIND, SIMULATION_ARTIFACT_KIND, VALUE_ARTIFACT_KIND
from fsffl.persistence.session import PUBLISHED_GENERATION_ARTIFACT_KIND, persist_runtime_snapshot
from fsffl.product.persistent_runtime import PersistentPrivateBetaRuntimeStore
from fsffl.product.runtime import league_material_fingerprint
from fsffl.product.simulation_runtime import build_live_simulation_analytics
from fsffl.product.webapp import create_app
from fsffl.state.models import RookiePickWindow, ScoringRule
from tests.test_persistent_runtime_restore import MemoryPersistence
from tests.test_phase2_derived_artifact_lifecycle import AS_OF, PROVENANCE, _complete_bundle, _state
from tests.test_postseason_continuity import rounds, saved_state
from tests.test_product_webapp import _wait_completed

USER = "local-beta-user"


class Ledger(MemoryPersistence):
    def __init__(self):
        super().__init__()
        self.writes = Counter()
        self.reads = Counter()

    def get_latest_reusable_artifact(self, **kwargs):
        self.reads[kwargs["artifact_kind"], kwargs["scope_id"]] += 1
        return super().get_latest_reusable_artifact(**kwargs)

    def put_artifact(self, record):
        self.writes[record.key.artifact_kind] += 1
        self.artifacts[:] = [r for r in self.artifacts if r.key != record.key]
        super().put_artifact(record)

    def put_user_runtime_context(self, record):
        self.writes["pointer"] += 1
        super().put_user_runtime_context(record)


def capture(minutes, total):
    base = _state()
    at = AS_OF + timedelta(minutes=minutes)
    provenance = PROVENANCE.model_copy(update={"retrieved_at": at, "effective_at": at})
    rules = base.league.rules.model_copy(update={"scoring": (ScoringRule(stat="pass_yd", points=.04),)})
    return base.model_copy(update={
        "league": base.league.model_copy(update={"rules": rules}),
        "as_of": at,
        "team_states": tuple(t.model_copy(update={
            "max_points_for": total + i, "max_points_for_provenance": provenance,
        }) for i, t in enumerate(base.team_states)),
    })


def seed(db, state):
    forecast, simulation, market = _complete_bundle(state)
    raw = tuple(row.model_copy(update={
        "metric": ForecastMetric.PASS_YARDS,
        "distribution": row.distribution.model_copy(update={
            "mean": row.distribution.mean * 25, "stddev": row.distribution.stddev * 25,
        }),
    }) for row in forecast.raw_forecasts)
    forecast = replace(forecast, raw_forecasts=raw,
                       runtime_result=forecast.runtime_result.model_copy(update={"raw_ensemble": raw}))
    persist_runtime_snapshot(db, user_id=USER, league_state=state, selected_team_id="a",
                             forecast_evidence=forecast, simulation_analytics=simulation,
                             value_evidence=market, publication_generation_id="before")
    return market


def test_refresh_verified_unchanged_then_corrected_then_interrupted(monkeypatch):
    monkeypatch.setenv("FSFFL_BETA_AUTH", "0")
    db = Ledger()
    initial = capture(0, 110)
    market = seed(db, initial)
    store = PersistentPrivateBetaRuntimeStore(db)
    before = store.restore_user(USER)
    assert before.publication_generation_id == "before"
    db.writes.clear()
    db.reads.clear()
    calls = Counter()
    waiting, resume = Event(), Event()

    def load(_):
        calls["sync"] += 1
        return target

    def simulate(state, evidence):
        calls["sim"] += 1
        return build_live_simulation_analytics(
            state, forecasts=evidence.league_scored_forecasts,
            forecast_model_version=evidence.model_version, simulation_count=500, seed=7,
            generated_at=state.as_of,
        )

    def value(state):
        calls["value"] += 1
        return replace(market, league_state_id=state.state_id)

    def reconcile(ctx):
        calls["intrinsic"] += 1
        assert ctx.league_state.state_id == target.state_id
        waiting.set()
        assert resume.wait(10)
        return {"status": "full"}

    def promote(user_id, working):
        calls["presentation"] += 1
        assert working.league_state.state_id == target.state_id
        if fail:
            raise RuntimeError("interrupted after working checkpoint")
        return SimpleNamespace(publication_generation_id="after")

    app = create_app(
        runtime_store=store, state_loader=load, forecast_loader=lambda _: pytest.fail("fresh provider call"),
        simulation_loader=simulate, value_loader=value, product_capability_reconciler=reconcile,
    )
    app.state.presentation_promoter = promote
    client = TestClient(app)
    target = capture(1, 110)
    fail = False
    assert initial.state_id != target.state_id
    assert client.post("/api/intelligence/jobs").status_code == 200
    assert _wait_completed(client, timeout=6)["status"] == "completed"
    assert store.get(USER) is before
    assert calls == {"sync": 1} and not db.writes and not db.reads

    target = capture(2, 112)
    assert client.post("/api/intelligence/jobs").status_code == 200
    try:
        assert waiting.wait(6)
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(client.get, [
                "/api/intelligence/jobs/current", "/api/intelligence/status",
                "/api/product-context", "/api/product-context",
            ]))
        assert all(r.status_code == 200 for r in responses)
        assert store.get(USER) is before and db.user.state_hash == initial.state_id
    finally:
        resume.set()
    assert _wait_completed(client, timeout=6)["status"] == "completed"
    after = store.get(USER)
    assert after.league_state.state_id == target.state_id
    assert after.publication_generation_id == "after"
    assert calls == {"sync": 2, "sim": 1, "value": 1, "intrinsic": 1, "presentation": 1}
    assert db.reads[FORECAST_ARTIFACT_KIND, target.state_id] == 1
    for key in (
        FORECAST_ARTIFACT_KIND, SIMULATION_ARTIFACT_KIND, VALUE_ARTIFACT_KIND,
        PUBLISHED_GENERATION_ARTIFACT_KIND, "pointer",
    ):
        assert db.writes[key] == 1

    # No value equality or State-only shortcut can admit a replaced source.
    assert len(store._reusable_keys(USER, after)) == 3
    assert not store._reusable_keys(USER, replace(
        after, forecast_evidence=replace(after.forecast_evidence),
        simulation_analytics=after.simulation_analytics.model_copy(), value_evidence=replace(after.value_evidence),
    ))

    fail = True
    target = capture(3, 113)
    assert client.post("/api/intelligence/jobs").status_code == 200
    assert _wait_completed(client, timeout=6)["status"] == "failed"
    assert db.writes["pointer"] == db.writes[PUBLISHED_GENERATION_ARTIFACT_KIND] == 1
    assert store.get(USER) is after
    restarted = PersistentPrivateBetaRuntimeStore(db)
    restored = restarted.restore_user(USER)
    assert restored.publication_generation_id == "after"
    assert restored.league_state == after.league_state
    assert restored.forecast_evidence == after.forecast_evidence
    assert restored.simulation_analytics == after.simulation_analytics
    assert restored.value_evidence == after.value_evidence


def test_only_retrieval_times_are_ignored():
    state = capture(0, 110)
    same = capture(1, 110)
    fingerprint = league_material_fingerprint
    assert fingerprint(state) == fingerprint(same)
    first, second = same.team_states
    revision = first.max_points_for_provenance.model_copy(update={"source_version": "replacement"})
    updated = first.model_copy(update={"max_points_for_provenance": revision})
    assert fingerprint(state) != fingerprint(same.model_copy(update={"team_states": (updated, second)}))
    assert fingerprint(state) != fingerprint(capture(1, 111))
    window = RookiePickWindow(status="retained", first_year=2027)
    assert fingerprint(state) != fingerprint(state.model_copy(update={"rookie_pick_window": window}))
    playoff = saved_state(16, rounds())
    assert fingerprint(playoff) != fingerprint(playoff.model_copy(update={"winners_bracket": ()}))
