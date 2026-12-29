from __future__ import annotations

from pathlib import Path

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import FastAPI

from fsffl.persistence.contracts import (
    ReusableArtifactMetadataRecord,
    ReusableArtifactReadBundle,
)
from fsffl.product.presentation_continuity import (
    PRESENTATION_MANIFEST_ARTIFACT_KIND,
    PRESENTATION_MODEL_VERSION,
    LEGACY_PRESENTATION_MODEL_VERSION,
    REQUIRED_PRESENTATION_SURFACES,
    HOME_SURFACE,
    FRANCHISE_SURFACE,
    LEAGUE_ATLAS_SURFACE,
    LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE,
    MARKET_VALUE_LENSES_ALL_SURFACE,
    MARKET_VALUE_LENSES_ROSTERED_SURFACE,
    PresentationContinuityStore,
)
from fsffl.product.intrinsic_background import IntrinsicBuildStatus
from fsffl.product import league_value_lens_routes
from fsffl.product.league_value_lens_routes import install_league_value_lens_routes
from fsffl.product.runtime import (
    PrivateBetaRuntimeStore,
    ServedIntelligenceSnapshot,
    UserRuntimeContext,
)
from fsffl.state.models import (
    League,
    LeagueRules,
    LeagueState,
    Team,
    TeamState,
)


class MemoryPersistence:
    def __init__(self) -> None:
        self.artifacts = []
        self.read_count = 0
        self.payload_read_count = 0
        self.metadata_read_count = 0
        self.manifest_read_count = 0
        self.bundle_read_count = 0

    def put_artifact(self, record) -> None:
        self.artifacts.append(record)

    def get_reusable_artifact(self, key):
        self.read_count += 1
        self.payload_read_count += 1
        if key.artifact_kind == PRESENTATION_MANIFEST_ARTIFACT_KIND:
            self.manifest_read_count += 1
        return next(
            (
                row
                for row in reversed(self.artifacts)
                if row.key == key and row.reusable
            ),
            None,
        )

    def get_reusable_artifact_read_bundle(
        self,
        *,
        manifest_key,
        metadata_keys,
        payload_key,
    ):
        self.read_count += 1
        self.payload_read_count += 1 if payload_key is None else 2
        self.manifest_read_count += 1
        self.metadata_read_count += 1

        def reusable(key):
            return next(
                (
                    row
                    for row in reversed(self.artifacts)
                    if row.key == key and row.reusable
                ),
                None,
            )

        manifest = reusable(manifest_key)
        requested_payload = reusable(payload_key)
        metadata = {}
        for key in dict.fromkeys((manifest_key, *metadata_keys, payload_key)):
            row = reusable(key)
            if row is not None:
                metadata[key] = ReusableArtifactMetadataRecord(
                    key=row.key,
                    computed_at=row.computed_at,
                    invalidated_at=row.invalidated_at,
                    invalidation_reason=row.invalidation_reason,
                )
        self.bundle_read_count += 1
        return ReusableArtifactReadBundle(
            manifest=manifest,
            requested_payload=requested_payload,
            metadata=metadata,
        )

    def get_reusable_artifact_metadata(self, key):
        self.metadata_read_count += 1
        row = next(
            (
                item
                for item in reversed(self.artifacts)
                if item.key == key and item.reusable
            ),
            None,
        )
        if row is None:
            return None
        return ReusableArtifactMetadataRecord(
            key=row.key,
            computed_at=row.computed_at,
            invalidated_at=row.invalidated_at,
            invalidation_reason=row.invalidation_reason,
        )

    def get_latest_reusable_artifact(
        self,
        *,
        artifact_kind,
        scope_kind,
        scope_id,
        model_version,
    ):
        rows = [
            row
            for row in self.artifacts
            if row.reusable
            and row.key.artifact_kind == artifact_kind
            and row.key.scope_kind == scope_kind
            and row.key.scope_id == scope_id
            and row.key.model_version == model_version
        ]
        return max(rows, key=lambda row: row.computed_at) if rows else None


def _state(as_of: datetime, *, league_id: str = "sleeper:123") -> LeagueState:
    return LeagueState(
        league=League(
            league_id=league_id,
            name="Continuity League",
            season=2026,
            rules=LeagueRules(
                team_count=2,
                roster_size=1,
                lineup=(),
                scoring=(),
            ),
        ),
        as_of=as_of,
        teams=(
            Team(team_id="a", league_id=league_id, display_name="Alpha"),
            Team(team_id="b", league_id=league_id, display_name="Beta"),
        ),
        team_states=(
            TeamState(team_id="a", roster=()),
            TeamState(team_id="b", roster=()),
        ),
        players=(),
        player_states=(),
    )


def _runtime(
    state: LeagueState,
    *,
    served: LeagueState | None = None,
    served_generation_id: str | None = None,
    selected_team_id: str = "a",
) -> UserRuntimeContext:
    return UserRuntimeContext(
        user_id="jimmy",
        league_state=state,
        selected_team_id=selected_team_id,
        served_intelligence=(
            ServedIntelligenceSnapshot(
                league_id=served.league.league_id,
                league_state_id=served.state_id,
                as_of=served.as_of,
                team_ids=tuple(sorted(team.team_id for team in served.teams)),
                publication_generation_id=served_generation_id,
            )
            if served is not None
            else None
        ),
    )


def _builders(prefix: str):
    return tuple(
        (
            surface,
            lambda surface=surface: {
                "status": "ready",
                "league_state_id": f"{prefix}-state",
                "surface": surface,
                "rows": [{"id": "x", "value": 1}],
            },
        )
        for surface in REQUIRED_PRESENTATION_SURFACES
    )


def test_promotion_stamps_nested_current_intrinsic_generation_without_relabelling_stale_evidence():
    state = _state(datetime(2026, 11, 8, tzinfo=UTC))
    runtime = _runtime(state)
    persistence = MemoryPersistence()
    store = PresentationContinuityStore(persistence)
    raw = {
        "league_state_id": state.state_id,
        "career_intrinsic": {"league_state_id": state.state_id, "publication_generation_id": "old"},
        "fsffl_intrinsic": {"source_state_id": "stale-state", "publication_generation_id": "stale"},
    }
    promotion = store.promote(user_id="jimmy", runtime=runtime,
                              builders=((MARKET_VALUE_LENSES_ALL_SURFACE, lambda: raw),))
    assert promotion is not None
    surface = next(row for row in persistence.artifacts if row.payload.get("surface") == MARKET_VALUE_LENSES_ALL_SURFACE)
    saved = surface.payload["payload"]
    assert saved["career_intrinsic"]["publication_generation_id"] == promotion.publication_generation_id
    assert saved["fsffl_intrinsic"]["publication_generation_id"] == "stale"
    assert raw["career_intrinsic"]["publication_generation_id"] == "old"


def test_cold_surface_read_reuses_manifest_during_snapshot_validation() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    result = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(state),
        builders=_builders("current"),
    )
    assert result is not None

    # Simulate a cold process-local hint while retaining the exact runtime
    # publication identity that the reader must serve.
    continuity.clear_user_validation_hints("jimmy")
    runtime = replace(
        _runtime(state),
        publication_generation_id=result.publication_generation_id,
    )
    before_manifest_reads = persistence.manifest_read_count

    payload = continuity.load_for_runtime(
        user_id="jimmy",
        runtime=runtime,
        surface=HOME_SURFACE,
    )

    assert payload is not None
    assert payload["publication_generation_id"] == result.publication_generation_id
    assert persistence.manifest_read_count - before_manifest_reads == 1
    assert persistence.metadata_read_count == 1


def test_manifest_last_promotion_and_stale_read_are_truthful() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    old = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    result = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(old),
        builders=_builders("old"),
    )

    assert result is not None
    assert result.league_state_id == old.state_id
    assert continuity.has_snapshot(
        user_id="jimmy",
        league_id=old.league.league_id,
        league_state_id=old.state_id,
    )
    assert persistence.artifacts[-1].key.artifact_kind == PRESENTATION_MANIFEST_ARTIFACT_KIND
    assert persistence.artifacts[-1].key.model_version == PRESENTATION_MODEL_VERSION

    current = _state(old.as_of + timedelta(minutes=5))
    payload = continuity.load_for_runtime(
        user_id="jimmy",
        runtime=_runtime(
            current,
            served=old,
            served_generation_id=result.publication_generation_id,
        ),
        surface=HOME_SURFACE,
    )
    assert payload is not None
    assert payload["surface"] == HOME_SURFACE
    assert payload["intelligence_freshness"]["status"] == "stale_last_good"
    assert payload["league_id"] == old.league.league_id
    assert payload["intelligence_freshness"]["target_state_id"] == current.state_id
    assert payload["intelligence_freshness"]["served_state_id"] == old.state_id
    assert payload["intelligence_freshness"]["target_league_id"] == current.league.league_id
    assert payload["intelligence_freshness"]["served_league_id"] == old.league.league_id
    continuity_meta = payload["presentation_continuity"]
    assert continuity_meta["mode"] == "stale_last_good"
    assert continuity_meta["target_league_id"] == current.league.league_id
    assert continuity_meta["served_league_id"] == old.league.league_id
    assert continuity_meta["target_league_state_id"] == current.state_id
    assert continuity_meta["served_league_state_id"] == old.state_id
    assert continuity_meta["served_as_of"] == old.as_of.isoformat()
    assert continuity_meta["promotion_id"]
    franchise = continuity.load_for_runtime(
        user_id="jimmy",
        runtime=_runtime(
            current,
            served=old,
            served_generation_id=result.publication_generation_id,
        ),
        surface=FRANCHISE_SURFACE,
    )
    assert franchise is not None
    assert franchise["intelligence_freshness"]["status"] == "stale_last_good"
    assert franchise["publication_generation_id"] == payload["publication_generation_id"]
    assert franchise["presentation_continuity"]["served_league_state_id"] == old.state_id


def test_published_surface_reads_validate_only_requested_payload_after_promotion() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 9, 30, 12, 0, tzinfo=UTC))
    result = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(state),
        builders=_builders("current"),
    )
    assert result is not None
    published = replace(
        _runtime(state),
        publication_generation_id=result.publication_generation_id,
    )

    before = persistence.read_count
    first = continuity.load_for_runtime(
        user_id="jimmy", runtime=published, surface=HOME_SURFACE
    )
    first_reads = persistence.read_count - before
    before = persistence.read_count
    second = continuity.load_for_runtime(
        user_id="jimmy", runtime=published, surface=HOME_SURFACE
    )
    second_reads = persistence.read_count - before

    assert first is not None and second is not None
    assert first_reads == second_reads == 1  # one coherent bundle read
    assert second["publication_generation_id"] == result.publication_generation_id

    surface_record = next(
        row
        for row in persistence.artifacts
        if row.key.artifact_kind == "runtime_presentation_surface"
        and row.payload.get("surface") == HOME_SURFACE
    )
    surface_record.payload["payload"]["surface"] = "tampered"
    assert continuity.load_for_runtime(
        user_id="jimmy", runtime=published, surface=HOME_SURFACE
    ) is None


def test_working_generation_promotion_cannot_freeze_staged_value_lenses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _state(datetime(2026, 9, 30, 12, 0, tzinfo=UTC))
    runtime = PrivateBetaRuntimeStore()
    runtime.set_league_state("jimmy", state)
    runtime.select_team("jimmy", state.teams[0].team_id)
    runtime.begin_working_generation("jimmy", league_state=state)
    working = replace(
        runtime.working_context("jimmy"),
        forecast_evidence=object(),
    )
    runtime._working_contexts["jimmy"] = working
    assert runtime.working_generation_active("jimmy")

    record = SimpleNamespace(
        status=IntrinsicBuildStatus.COMPLETED,
        contract=object(),
        league_state_id=state.state_id,
        forecast_coordinate="forecast-v1",
        response_budget_exceeded=False,
        created_at=state.as_of,
        updated_at=state.as_of,
        error=None,
    )

    class ReadyIntrinsicCoordinator:
        def current(self, _context):
            return record

        def request(self, _context):
            raise AssertionError("completed Intrinsic must be reused during promotion")

    monkeypatch.setattr(
        league_value_lens_routes,
        "build_league_value_lenses",
        lambda _context, _intrinsic, **_kwargs: {
            "status": "ready",
            "contract_version": "fixture",
            "league_state_id": state.state_id,
            "broad_market": {"status": "ready"},
            "fsffl_intrinsic": {"status": "full", "player_count": 1},
            "all_player_forecast": {"status": "ready"},
            "players": [
                {
                    "player_id": "dak",
                    "broad_market_percentile": 0.73,
                    "intrinsic_percentile": 0.82,
                    "comparison_available": True,
                }
            ],
        },
    )

    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    app = FastAPI()
    install_league_value_lens_routes(
        app,
        runtime_store=runtime,
        contract_loader=lambda _context: (_ for _ in ()).throw(
            AssertionError("the ready background contract must be reused")
        ),
        require_user=lambda: "jimmy",
        background_coordinator=ReadyIntrinsicCoordinator(),  # type: ignore[arg-type]
        presentation_payload_loader=lambda user_id, context, surface: continuity.load_for_runtime(
            user_id=user_id,
            runtime=context,
            surface=surface,
        ),
    )
    endpoint = next(
        route.endpoint
        for route in app.routes
        if getattr(route, "path", None) == "/api/league/value-lenses"
    )

    def build_surface(surface: str):
        if surface == MARKET_VALUE_LENSES_ROSTERED_SURFACE:
            return endpoint(user_id="jimmy", universe="rostered")
        if surface == MARKET_VALUE_LENSES_ALL_SURFACE:
            return endpoint(user_id="jimmy", universe="all")
        return {"status": "ready", "surface": surface}

    with runtime.read_context("jimmy", working):
        promoted = continuity.promote(
            user_id="jimmy",
            runtime=working,
            builders=tuple(
                (surface, lambda surface=surface: build_surface(surface))
                for surface in REQUIRED_PRESENTATION_SURFACES
            ),
        )
    assert promoted is not None
    published = replace(
        working,
        publication_generation_id=promoted.publication_generation_id,
    )

    loaded = {
        surface: continuity.load_for_runtime(
            user_id="jimmy",
            runtime=published,
            surface=surface,
        )
        for surface in REQUIRED_PRESENTATION_SURFACES
    }
    assert all(payload is not None for payload in loaded.values())
    generations = {
        payload["publication_generation_id"]
        for payload in loaded.values()
        if payload is not None
    }
    assert generations == {promoted.publication_generation_id}
    for surface in (
        MARKET_VALUE_LENSES_ROSTERED_SURFACE,
        MARKET_VALUE_LENSES_ALL_SURFACE,
    ):
        payload = loaded[surface]
        assert payload is not None
        assert payload["status"] == "degraded"
        assert payload["surface_readiness"]["status"] == "degraded"
        assert payload["fsffl_intrinsic"]["status"] == "unavailable"
        assert payload["players"][0]["broad_market_percentile"] == 0.73
        assert payload["players"][0]["intrinsic_percentile"] is None
    assert loaded[HOME_SURFACE] is not None
    assert loaded[FRANCHISE_SURFACE] is not None
    assert loaded[LEAGUE_ATLAS_SURFACE] is not None


def test_stale_read_is_pinned_to_served_publication_generation() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    old = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(old),
        builders=_builders("old"),
    )
    assert promoted is not None

    current = _state(old.as_of + timedelta(minutes=5))
    payload = continuity.load_for_runtime(
        user_id="jimmy",
        runtime=_runtime(
            current,
            served=old,
            served_generation_id=promoted.publication_generation_id,
        ),
        surface=HOME_SURFACE,
    )
    assert payload is not None
    assert payload["publication_generation_id"] == promoted.publication_generation_id

    assert continuity.load_for_runtime(
        user_id="jimmy",
        runtime=_runtime(
            current,
            served=old,
            served_generation_id="different-generation",
        ),
        surface=HOME_SURFACE,
    ) is None



def test_unproven_current_publication_falls_back_to_proven_served_generation() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    old = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(old),
        builders=_builders("old"),
    )
    assert promoted is not None

    current = _state(old.as_of + timedelta(minutes=5))
    transitional = replace(
        _runtime(
            current,
            served=old,
            served_generation_id=promoted.publication_generation_id,
        ),
        # Restart/revalidation can temporarily expose a runtime/core publication
        # identity before an exact current-State presentation manifest is provable.
        publication_generation_id="unproven-current-generation",
    )

    loaded = {
        surface: continuity.load_for_runtime(
            user_id="jimmy",
            runtime=transitional,
            surface=surface,
        )
        for surface in REQUIRED_PRESENTATION_SURFACES
    }

    assert all(payload is not None for payload in loaded.values())
    assert {
        payload["publication_generation_id"]
        for payload in loaded.values()
        if payload is not None
    } == {promoted.publication_generation_id}
    assert {
        payload["presentation_continuity"]["mode"]
        for payload in loaded.values()
        if payload is not None
    } == {"stale_last_good"}
    assert {
        payload["intelligence_freshness"]["served_state_id"]
        for payload in loaded.values()
        if payload is not None
    } == {old.state_id}
    assert {
        payload["intelligence_freshness"]["target_state_id"]
        for payload in loaded.values()
        if payload is not None
    } == {current.state_id}


def test_proven_current_publication_wins_after_atomic_promotion() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    old = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    old_promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(old),
        builders=_builders("old"),
    )
    assert old_promoted is not None

    current = _state(old.as_of + timedelta(minutes=5))
    current_runtime = _runtime(
        current,
        served=old,
        served_generation_id=old_promoted.publication_generation_id,
    )
    current_promoted = continuity.promote(
        user_id="jimmy",
        runtime=current_runtime,
        builders=_builders("current"),
    )
    assert current_promoted is not None

    published = replace(
        current_runtime,
        publication_generation_id=current_promoted.publication_generation_id,
    )
    loaded = continuity.load_for_runtime(
        user_id="jimmy",
        runtime=published,
        surface=FRANCHISE_SURFACE,
    )

    assert loaded is not None
    assert loaded["publication_generation_id"] == current_promoted.publication_generation_id
    assert loaded["presentation_continuity"]["mode"] == "published"
    assert loaded["intelligence_freshness"]["status"] == "current"


def test_interrupted_promotion_never_exposes_partial_manifest() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))

    def fail():
        raise RuntimeError("surface builder failed")

    builders = (
        ("home", lambda: {"status": "ready"}),
        ("franchise", fail),
    )
    with pytest.raises(RuntimeError, match="surface builder failed"):
        continuity.promote(
            user_id="jimmy",
            runtime=_runtime(state),
            builders=builders,
        )

    assert not continuity.has_snapshot(
        user_id="jimmy",
        league_id=state.league.league_id,
        league_state_id=state.state_id,
        required_surfaces=("home", "franchise"),
    )
    assert all(
        row.key.artifact_kind != PRESENTATION_MANIFEST_ARTIFACT_KIND
        for row in persistence.artifacts
    )


def test_promotion_builders_cannot_recursively_read_old_stale_snapshot() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    old = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(old),
        builders=_builders("old"),
    )
    assert promoted is not None
    current = _state(old.as_of + timedelta(minutes=5))
    rebuilding = _runtime(
        current,
        served=old,
        served_generation_id=promoted.publication_generation_id,
    )
    recursive_results = []

    def builder(surface: str):
        recursive_results.append(
            continuity.load_for_runtime(
                user_id="jimmy",
                runtime=rebuilding,
                surface=surface,
            )
        )
        return {
            "status": "ready",
            "league_state_id": current.state_id,
            "surface": surface,
        }

    continuity.promote(
        user_id="jimmy",
        runtime=rebuilding,
        builders=tuple(
            (surface, lambda surface=surface: builder(surface))
            for surface in REQUIRED_PRESENTATION_SURFACES
        ),
    )

    assert recursive_results
    assert all(item is None for item in recursive_results)
    assert continuity.has_snapshot(
        user_id="jimmy",
        league_id=current.league.league_id,
        league_state_id=current.state_id,
    )



def test_stale_snapshot_is_rejected_after_managed_team_changes() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    old = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(old, selected_team_id="a"),
        builders=_builders("old"),
    )
    assert promoted is not None
    current = _state(old.as_of + timedelta(minutes=5))

    assert continuity.load_for_runtime(
        user_id="jimmy",
        runtime=_runtime(
            current,
            served=old,
            served_generation_id=promoted.publication_generation_id,
            selected_team_id="b",
        ),
        surface=HOME_SURFACE,
    ) is None
    assert not continuity.has_snapshot(
        user_id="jimmy",
        league_id=old.league.league_id,
        league_state_id=old.state_id,
        selected_team_id="b",
    )


def test_failed_repromotion_of_same_state_keeps_prior_generation_atomic() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    old = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(old),
        builders=_builders("old"),
    )
    assert promoted is not None

    def fail():
        raise RuntimeError("replacement failed")

    with pytest.raises(RuntimeError, match="replacement failed"):
        continuity.promote(
            user_id="jimmy",
            runtime=_runtime(old),
            builders=(
                (REQUIRED_PRESENTATION_SURFACES[0], lambda: {"surface": "new-home"}),
                (REQUIRED_PRESENTATION_SURFACES[1], fail),
            ),
        )

    current = _state(old.as_of + timedelta(minutes=5))
    payload = continuity.load_for_runtime(
        user_id="jimmy",
        runtime=_runtime(
            current,
            served=old,
            served_generation_id=promoted.publication_generation_id,
        ),
        surface=HOME_SURFACE,
    )
    assert payload is not None
    assert payload["surface"] == HOME_SURFACE


def test_snapshot_integrity_rejects_payload_mutation_when_surface_is_consumed() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    old = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(old),
        builders=_builders("old"),
    )
    assert promoted is not None
    surface_record = next(
        row
        for row in persistence.artifacts
        if row.key.artifact_kind == "runtime_presentation_surface"
        and row.payload["surface"] == HOME_SURFACE
    )
    surface_record.payload["payload"]["surface"] = "tampered"

    # Metadata proves the manifest and artifact rows exist; it does not claim
    # payload integrity. The exact surface is rejected before it can be served.
    assert continuity.has_snapshot(
        user_id="jimmy",
        league_id=old.league.league_id,
        league_state_id=old.state_id,
        selected_team_id="a",
    )
    published = replace(
        _runtime(old),
        publication_generation_id=promoted.publication_generation_id,
    )
    assert continuity.load_for_runtime(
        user_id="jimmy",
        runtime=published,
        surface=HOME_SURFACE,
    ) is None


def test_cold_snapshot_presence_checks_surface_metadata_without_payload_reads() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    result = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(state),
        builders=_builders("current"),
    )
    assert result is not None

    cold = PresentationContinuityStore(persistence)
    assert cold.has_snapshot(
        user_id="jimmy",
        league_id=state.league.league_id,
        league_state_id=state.state_id,
        selected_team_id="a",
        expected_generation_id=result.publication_generation_id,
    )
    assert persistence.bundle_read_count == 1
    assert persistence.payload_read_count == 1  # the small manifest only
    assert persistence.metadata_read_count == 1



def test_fast_snapshot_hint_is_warmed_only_after_strict_validation() -> None:
    persistence = MemoryPersistence()
    state = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    continuity = PresentationContinuityStore(persistence)
    continuity.promote(
        user_id="jimmy",
        runtime=_runtime(state),
        builders=_builders("current"),
    )

    assert continuity.known_snapshot_available(
        user_id="jimmy",
        league_id=state.league.league_id,
        league_state_id=state.state_id,
        selected_team_id="a",
    )

    # A fresh process/store object has no in-memory hint until the durable
    # manifest and required artifact identities are found. Payload integrity is
    # verified only when a surface is consumed.
    cold = PresentationContinuityStore(persistence)
    assert not cold.known_snapshot_available(
        user_id="jimmy",
        league_id=state.league.league_id,
        league_state_id=state.state_id,
        selected_team_id="a",
    )
    assert cold.has_snapshot(
        user_id="jimmy",
        league_id=state.league.league_id,
        league_state_id=state.state_id,
        selected_team_id="a",
    )
    assert cold.known_snapshot_available(
        user_id="jimmy",
        league_id=state.league.league_id,
        league_state_id=state.state_id,
        selected_team_id="a",
    )


def test_dynasty_position_rooms_are_required_in_atomic_presentation_publication() -> None:
    assert LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE in REQUIRED_PRESENTATION_SURFACES


def test_dynasty_publication_bumps_cache_version_and_keeps_legacy_migration_contract() -> None:
    assert PRESENTATION_MODEL_VERSION == "runtime-presentation-continuity-v2"
    assert LEGACY_PRESENTATION_MODEL_VERSION == "runtime-presentation-continuity-v1"


def test_dynasty_preparation_is_decoupled_from_core_publication() -> None:
    source = Path("src/fsffl/product/persistent_webapp.py").read_text(encoding="utf-8")
    prepare = source[source.index("def _prepare_presentation_for_user"):source.index("def _promote_presentation_for_user")]
    assert "wait_for_terminal" not in prepare
    assert "_career_intrinsic_coordinator.request(context)" in prepare
    assert "add_terminal_callback" in prepare
    assert "_publish_dynasty_presentation_followup" in source
    assert "bind_publication_generation_id" in source
    assert "dynasty_last_good" in source
    assert '"status": "preparing" if preparing else "unavailable"' in source
    startup = source.split("def _run_lightweight_startup_restore", 1)[1].split("def _start_lightweight_startup_restore", 1)[0]
    assert "_prepare_presentation_for_user(" not in startup
    assert "_presentation_continuity.has_snapshot(" in startup
    assert "if career_ready and not has_presentation:" in startup
    assert "_shapley_intrinsic_coordinator.current(context)" not in startup
    assert "expected_generation_id=context.publication_generation_id" in startup


def test_dynasty_followup_is_presentation_only_and_generation_fenced() -> None:
    source = Path("src/fsffl/product/persistent_webapp.py").read_text(encoding="utf-8")
    followup = source[
        source.index("def _publish_dynasty_presentation_followup"):
        source.index("app.state.presentation_preparer")
    ]
    assert "_runtime_store.publication_sequence(user_id)" in followup
    assert "context.league_state.state_id != expected_state_id" in followup
    assert "_compose_presentation_for_user(user_id, context)" in followup
    assert followup.index("_heavy_work_coordinator.claim(") < followup.index("_runtime_store.publication_sequence(user_id)")
    assert "start_intelligence_reconciliation" not in followup
    assert "state_loader" not in followup
    assert "simulation" not in followup.lower()


def test_last_good_dynasty_rebase_uses_shared_provenance_helper() -> None:
    source = Path("src/fsffl/product/persistent_webapp.py").read_text(encoding="utf-8")
    assert "from .foundation4_shadow_routes import _carry_dynasty_last_good" in source
    assert "dynasty_last_good = _carry_dynasty_last_good(" in source
    assert "candidate, state_id=context.league_state.state_id" in source

def test_same_state_republish_is_fresh_and_rejects_prior_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    times = iter((state.as_of, state.as_of + timedelta(seconds=1)))
    monkeypatch.setattr(
        "fsffl.product.presentation_continuity.utc_now",
        lambda: next(times),
    )
    first = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(state),
        builders=_builders("first"),
    )
    assert first is not None
    old_runtime = replace(
        _runtime(state),
        publication_generation_id=first.publication_generation_id,
    )

    second = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(state),
        builders=_builders("republished"),
    )
    assert second is not None
    assert second.publication_generation_id != first.publication_generation_id

    # The manifest key is unchanged for same-State republishing. A request holding
    # the prior generation must therefore re-read the mutable head and fail closed.
    before = persistence.manifest_read_count
    assert continuity.load_for_runtime(
        user_id="jimmy",
        runtime=old_runtime,
        surface=HOME_SURFACE,
    ) is None
    assert persistence.manifest_read_count == before + 1

    fresh_runtime = replace(
        _runtime(state),
        publication_generation_id=second.publication_generation_id,
    )
    current = continuity.load_for_runtime(
        user_id="jimmy",
        runtime=fresh_runtime,
        surface=HOME_SURFACE,
    )
    assert current is not None
    assert current["publication_generation_id"] == second.publication_generation_id
    assert current["league_state_id"] == "republished-state"


def test_reader_rejects_incomplete_required_surface_set_even_with_warm_hint() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(state),
        builders=_builders("current"),
    )
    assert promoted is not None
    current = replace(
        _runtime(state),
        publication_generation_id=promoted.publication_generation_id,
    )
    missing_surface = REQUIRED_PRESENTATION_SURFACES[-1]
    persistence.artifacts[:] = [
        row
        for row in persistence.artifacts
        if not (
            row.key.artifact_kind == "runtime_presentation_surface"
            and row.payload.get("surface") == missing_surface
        )
    ]

    before_metadata = persistence.metadata_read_count
    assert continuity.load_for_runtime(
        user_id="jimmy",
        runtime=current,
        surface=HOME_SURFACE,
    ) is None
    assert persistence.metadata_read_count - before_metadata == 1


def test_presentation_read_contract_is_tenant_scoped() -> None:
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 9, 27, 12, 0, tzinfo=UTC))
    promoted = continuity.promote(
        user_id="jimmy",
        runtime=_runtime(state),
        builders=_builders("current"),
    )
    assert promoted is not None

    foreign_tenant_runtime = replace(
        _runtime(state),
        user_id="other-tenant",
        publication_generation_id=promoted.publication_generation_id,
    )
    before = persistence.manifest_read_count
    assert continuity.load_for_runtime(
        user_id="other-tenant",
        runtime=foreign_tenant_runtime,
        surface=HOME_SURFACE,
    ) is None
    assert persistence.manifest_read_count == before + 1


def test_career_dependency_is_bound_by_compact_manifest_across_restart():
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 10, 16, tzinfo=UTC))
    runtime = _runtime(state)
    record = SimpleNamespace(league_state_id=state.state_id, intrinsic_input_fingerprint='career-fp')
    raw = {'status': 'preparing', 'league_state_id': state.state_id}
    def promote():
        result = continuity.promote(user_id=runtime.user_id, runtime=runtime,
            builders=((LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE, lambda:dict(raw)),))
        return replace(runtime, publication_generation_id=result.publication_generation_id)
    old = promote()
    assert not continuity.career_publication_matches(old, record)
    raw.update(status='ready', input_fingerprint='career-fp')
    promoted = promote()
    assert not continuity.career_publication_matches(old, record)  # Manifest-first is not runtime binding.
    assert continuity.career_publication_matches(promoted, record)
    restarted = PresentationContinuityStore(persistence)
    before = persistence.read_count
    assert restarted.career_publication_matches(promoted, record)
    assert persistence.read_count == before + 1
    assert persistence.manifest_read_count == persistence.read_count  # No surface/Career graph reads.
    assert not restarted.career_publication_matches(replace(promoted, selected_team_id='other'), record)
    assert not restarted.career_publication_matches(promoted,
        SimpleNamespace(league_state_id=state.state_id, intrinsic_input_fingerprint='corrected-fp'))
    raw['dynasty_evidence_status'] = 'last_good'
    assert not continuity.career_publication_matches(promote(), record)
    assert PresentationContinuityStore(None).career_publication_matches(runtime, record)


def test_three_year_uses_the_same_published_career_owner():
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    state = _state(datetime(2026, 10, 16, tzinfo=UTC))
    runtime = _runtime(state)
    dynasty = {
        'status': 'ready',
        'league_state_id': state.state_id,
        'dynasty_evidence_status': 'current',
        'input_fingerprint': 'career-fp',
    }
    result = continuity.promote(
        user_id=runtime.user_id,
        runtime=runtime,
        builders=((LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE, lambda: dynasty),),
    )
    assert result is not None
    published = replace(runtime, publication_generation_id=result.publication_generation_id)
    career = SimpleNamespace(
        league_state_id=state.state_id, intrinsic_input_fingerprint='career-fp',
    )
    before = persistence.read_count
    assert continuity.career_generation_hint_matches(published, career)
    assert persistence.read_count == before  # GET validation stays process-memory only.
    assert not continuity.career_generation_hint_matches(
        replace(published, publication_generation_id='older-generation'), career,
    )
    assert not continuity.career_generation_hint_matches(
        published, SimpleNamespace(
            league_state_id=state.state_id,
            intrinsic_input_fingerprint='newer-career-fp',
        ),
    )

    # A restarted process must validate the durable manifest before it can use
    # the process-local binding hint.
    restarted = PresentationContinuityStore(persistence)
    assert not restarted.career_generation_hint_matches(published, career)
    assert restarted.has_snapshot(
        user_id=runtime.user_id,
        league_id=state.league.league_id,
        league_state_id=state.state_id,
        required_surfaces=(LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE,),
        selected_team_id=runtime.selected_team_id,
        expected_generation_id=result.publication_generation_id,
    )
    assert restarted.career_generation_hint_matches(published, career)
    manifest = persistence.artifacts[-1].payload
    assert 'current_intrinsic_input_fingerprint' not in manifest


def test_promotion_releases_previous_raw_graph_before_composing_next_surface():
    import weakref
    class DisposablePayload(dict):
        pass
    persistence = MemoryPersistence()
    continuity = PresentationContinuityStore(persistence)
    runtime = _runtime(_state(datetime(2026, 10, 16, tzinfo=UTC)))
    reference = []
    def first():
        raw = DisposablePayload(players=[{'value':n} for n in range(876)])
        reference.append(weakref.ref(raw))
        return raw
    def second():
        assert reference[0]() is None
        return {'status':'ready'}
    promotion = continuity.promote(user_id=runtime.user_id,runtime=runtime,
        builders=((HOME_SURFACE,first),(FRANCHISE_SURFACE,second)))
    assert promotion is not None


def test_annual_forecast_and_values_are_read_from_one_ready_manifest():
    from fsffl.forecast.future_contract import (
        CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE as points,
        FutureForecastContract, FuturePlayerHorizonForecast,
    )
    from fsffl.product.presentation_continuity import ANNUAL_FORECAST_SURFACE, AnnualForecastRelease
    from fsffl.product.qualified_y23_authority import VERSION, annual_owner_scope, select_annual_forecast
    from fsffl.forecast.native_y23_distribution import NativeY23Distribution

    state = _state(datetime(2026, 11, 8, tzinfo=UTC))
    runtime = _runtime(state)
    persistence = MemoryPersistence()
    owner = PresentationContinuityStore(persistence)
    prior = owner.promote(user_id=runtime.user_id, runtime=runtime, builders=_builders("prior"))
    row = lambda year: FuturePlayerHorizonForecast(
        player_id="p", position="QB", evaluation_season=2026, year_index=year,
        target_season=2025+year, central_expectation=float(year*40),
        scoring_coordinate=points, model_version="fixture", source="fixture",
    )
    incumbent = FutureForecastContract(
        evaluation_season=2026, scoring_coordinate=points,
        forecast_model_version="fixture", forecast_source="fixture",
        forecasts=tuple(row(y) for y in (2, 3, 4)),
        provenance={"raw_private_receipt": "must not be emitted"},
    )
    candidate_rows = tuple(row(y).model_copy(update={"model_version": VERSION}) for y in (2, 3))
    candidate = incumbent.model_copy(update={"forecast_model_version": VERSION, "forecasts": candidate_rows})
    selected = replace(select_annual_forecast(
        incumbent, candidate,
        native_support={("p", r.year_index): NativeY23Distribution((r.central_expectation,), (1.0,), r.central_expectation)
                        for r in candidate_rows},
        exact_source_identity="fixture-owned",
    ), owner_scope=annual_owner_scope(runtime))
    release = AnnualForecastRelease(selected, "current-fp", "career-fp", lambda _: True, "career-store-fp")

    def values(surface, fingerprint):
        out = {"status": "ready", "league_state_id": state.state_id}
        if surface == LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE:
            out["input_fingerprint"] = "career-fp"
        if surface in (MARKET_VALUE_LENSES_ALL_SURFACE, MARKET_VALUE_LENSES_ROSTERED_SURFACE):
            out["fsffl_intrinsic"] = {
                "status": "ready", "source_state_id": state.state_id,
                "source_input_fingerprint": fingerprint,
            }
        return out

    def builders(fingerprint):
        return tuple((surface, lambda surface=surface: values(surface, fingerprint))
                     for surface in REQUIRED_PRESENTATION_SURFACES)

    prior_runtime = replace(runtime, publication_generation_id=prior.publication_generation_id)
    assert owner.load_annual_forecast_for_runtime(prior_runtime) is None
    with pytest.raises(ValueError, match="working-generation scope"):
        owner.promote(user_id=runtime.user_id, runtime=replace(runtime, selected_team_id="b"),
                      builders=builders("career-fp"), annual_release=release)
    with pytest.raises(ValueError, match="whole presentation"):
        owner.promote(user_id=runtime.user_id, runtime=runtime,
                      builders=builders("career-fp")[:1], annual_release=release)
    with pytest.raises(ValueError, match="player values"):
        owner.promote(user_id=runtime.user_id, runtime=runtime,
                      builders=builders("stale-fp"), annual_release=release)
    incomplete = replace(selected, coverage_inputs={"rostered": "f" * 64})
    with pytest.raises(ValueError, match="coverage"):
        owner.promote(user_id=runtime.user_id, runtime=runtime,
                      builders=builders("career-fp"), annual_release=replace(release, selection=incomplete))
    assert owner.load_for_runtime(user_id=runtime.user_id, runtime=prior_runtime, surface=FRANCHISE_SURFACE)
    assert owner.load_annual_forecast_for_runtime(prior_runtime) is None
    checks = iter((True, True, False))
    assert owner.promote(user_id=runtime.user_id, runtime=runtime, builders=builders("career-fp"),
                         annual_release=replace(release, owns_state=lambda _: next(checks))) is None
    assert owner.load_for_runtime(user_id=runtime.user_id, runtime=prior_runtime, surface=FRANCHISE_SURFACE)

    ready = owner.promote(user_id=runtime.user_id, runtime=runtime,
                          builders=builders("career-fp"), annual_release=release)
    assert ANNUAL_FORECAST_SURFACE in ready.surfaces
    context = replace(runtime, publication_generation_id=ready.publication_generation_id)
    cold = PresentationContinuityStore(persistence)
    observed = cold.load_annual_forecast_for_runtime(context)
    assert observed is not None
    assert cold.load_annual_forecast_for_runtime(context) is observed
    assert cold.load_annual_forecast_for_runtime(
        replace(context, publication_generation_id="unpublished-generation")
    ) is None
    assert cold.load_annual_forecast_for_runtime(context) is observed
    assert observed.forecast_fingerprint == selected.fingerprint
    assert observed.current_input_fingerprint == "current-fp"
    assert observed.career_input_fingerprint == "career-fp"
    assert observed.career_storage_fingerprint == "career-store-fp"
    assert observed.contract.forecasts == candidate_rows
    assert not observed.contract.provenance
    assert cold.load_annual_forecast_for_runtime(prior_runtime) is None
    assert cold.load_annual_forecast_for_runtime(replace(context, selected_team_id="b")) is None
    # Team navigation must invalidate the old screens, not the annual producer.
    switch = PrivateBetaRuntimeStore()
    switch.set_league_state(runtime.user_id, state)
    switch.select_team(runtime.user_id, runtime.selected_team_id)
    switch.bind_publication_generation_id(runtime.user_id, ready.publication_generation_id)
    changed = switch.select_team(runtime.user_id, "b")
    assert changed.publication_generation_id is None
    assert cold.load_for_runtime(user_id=runtime.user_id, runtime=changed, surface=FRANCHISE_SURFACE) is None
    cold_after_team_switch = PresentationContinuityStore(persistence)
    predecessor = cold_after_team_switch.same_league_annual_source_context(changed)
    assert predecessor.selected_team_id == runtime.selected_team_id
    assert predecessor.publication_generation_id == ready.publication_generation_id
    assert cold_after_team_switch.load_annual_forecast_for_runtime(predecessor) == observed
    outsider = replace(changed, user_id="other-user")
    assert cold_after_team_switch.same_league_annual_source_context(outsider) is outsider
    later = _runtime(_state(datetime(2026, 11, 10, tzinfo=UTC)), served=state,
                     served_generation_id=ready.publication_generation_id)
    assert cold.load_annual_forecast_for_runtime(later) is None
    assert cold.load_for_runtime(user_id=runtime.user_id, runtime=later, surface=FRANCHISE_SURFACE)


    from fsffl.product.player_intelligence import PlayerFutureForecastCache
    def forbidden(*args, **kwargs):
        raise AssertionError("Published forecast must not run the independent provider")
    cold = PresentationContinuityStore(persistence)
    cache = PlayerFutureForecastCache(
        future_forecast_builder=forbidden, published_annual_lookup=cold.resolve_annual_display,
    )
    assert cache.resolve(context) == (observed.contract, "current")
    assert cold.annual_publication_hint(context) == (selected.fingerprint, "current-fp", "career-fp")
    persistence.artifacts[:] = [
        row for row in persistence.artifacts
        if row.payload.get("surface") != ANNUAL_FORECAST_SURFACE
    ]
    cold = PresentationContinuityStore(persistence)
    cache = PlayerFutureForecastCache(
        future_forecast_builder=forbidden, published_annual_lookup=cold.resolve_annual_display,
    )
    assert cache.resolve(context) == (None, "unavailable")
    assert cold.annual_publication_hint(context) == (selected.fingerprint, "current-fp", "career-fp")
    cold_after_team_switch = PresentationContinuityStore(persistence)
    predecessor = cold_after_team_switch.same_league_annual_source_context(changed)
    assert predecessor.publication_generation_id == context.publication_generation_id
    assert predecessor.selected_team_id == context.selected_team_id
    assert cold_after_team_switch.resolve_annual_display(predecessor) == (True, None)


def test_published_intrinsic_input_distinguishes_same_state_prospective_record():
    from fsffl.product.intrinsic_background import IntrinsicBuildRecord, ShapleyIntrinsicBackgroundCoordinator
    context = _runtime(_state(datetime(2026, 11, 8, tzinfo=UTC)))

    def forbidden(*args, **kwargs):
        raise AssertionError("Published value must not recalculate compatibility")
    coordinator = ShapleyIntrinsicBackgroundCoordinator(
        forbidden, intrinsic_input_fingerprint_resolver=forbidden,
    )
    state = context.league_state
    old = IntrinsicBuildRecord(
        context.user_id, state.state_id, "previous", "old-value", IntrinsicBuildStatus.COMPLETED,
        state.as_of, state.as_of,
    )
    new = replace(old, forecast_coordinate="qualified", intrinsic_input_fingerprint="new-value")
    with coordinator._lock:
        coordinator._records[(context.user_id, state.league.league_id, "old-value")] = old
        coordinator._records[(context.user_id, state.league.league_id, "new-value")] = new
    assert coordinator.readiness_record_for_state(context) is None
    assert coordinator.published_record_for_input(context, "old-value") is old
    assert coordinator.published_record_for_input(context, "new-value") is new
    assert coordinator.published_record_for_input(context, "unpublished") is None
    assert coordinator.published_record_for_input(replace(context, user_id="other"), "new-value") is None


def test_prospective_forecast_is_never_exposed_by_published_runtime():
    state = _state(datetime(2026, 11, 8, tzinfo=UTC))
    runtime = PrivateBetaRuntimeStore()
    runtime.set_league_state("jimmy", state)
    runtime.select_team("jimmy", "a")
    working = runtime.begin_working_generation("jimmy")
    prospective = object()
    staged = runtime.bind_working_annual_forecast(working, prospective)
    with pytest.raises(ValueError, match="lost generation ownership"):
        runtime.bind_working_annual_forecast(working, object())
    assert runtime.get("jimmy").working_annual_forecast is None
    assert runtime.get("jimmy").working_annual_dependencies is None
    sealed = runtime.complete_working_annual_values(staged, "current", "career", "career-store")
    assert sealed.working_annual_dependencies == ("current", "career", "career-store")
    assert runtime.get("jimmy").working_annual_dependencies is None
    with runtime.read_context("jimmy", sealed):
        assert runtime.get("jimmy").working_annual_forecast is prospective
    assert runtime.get("jimmy").working_annual_forecast is None
    runtime.abort_working_generation("jimmy")
    assert runtime.get("jimmy").working_annual_forecast is None


def test_staging_does_not_evict_or_expose_unpublished_same_state_valuation():
    from fsffl.product.intrinsic_background import ShapleyIntrinsicBackgroundCoordinator
    runtime = _runtime(_state(datetime(2026, 11, 8, tzinfo=UTC)))
    coordinator = ShapleyIntrinsicBackgroundCoordinator(
        lambda _: None, max_records=2,
        intrinsic_input_fingerprint_resolver=lambda context: (
            "prospective" if context.working_annual_forecast is not None else "live"
        ),
    )
    previous = coordinator.wait_for_terminal(runtime)
    working = replace(runtime, working_annual_forecast=object())
    candidate = coordinator.wait_for_terminal(working)
    assert not previous.prospective_annual
    assert candidate.prospective_annual
    assert coordinator.readiness_record_for_state(runtime) == previous
    assert coordinator.published_record_for_input(runtime, "prospective") == candidate
    assert not coordinator.adopt_published_annual_input(runtime, "prospective")
    assert coordinator.readiness_record_for_state(runtime) == previous
    published = replace(runtime, publication_generation_id="new-manifest")
    assert coordinator.adopt_published_annual_input(published, "prospective")
    assert coordinator.readiness_record_for_state(published).intrinsic_input_fingerprint == "prospective"
    assert coordinator.published_record_for_input(published, "live") is None




def test_successive_releases_use_served_parent_and_restore_without_recursive_reads(monkeypatch):
    import json
    from types import SimpleNamespace as NS
    from fsffl.forecast.future_contract import FutureForecastContract
    from fsffl.persistence.contracts import canonical_fingerprint, utc_now
    from fsffl.forecast.nflverse_weekly_workload import Workload
    from fsffl.product.presentation_continuity import AnnualForecastRelease
    from fsffl.product.qualified_y23_authority import prepare_admitted_annual_forecast, annual_coverage_counts
    from fsffl.product.qualified_y23_continuity import FLAG
    from fsffl.product.qualified_y23_coverage_seed import DELTA_ENV, DELTA_SHA_ENV, build_coverage_capsule
    from fsffl.product.qualified_y23_provider import AnnualAnchor, QualifiedIdentity, load_prequalified_y23_input
    from fsffl.product.trade_annual_lineup import annual_trade_lineups
    from fsffl.team_utility.lineup import Position, RosterSlot
    from scripts.seed_qualified_y23_beta import qualify_successor
    from tests.test_qualified_y23_native_support import TestQualifiedNativeY23Support as NativeFixture
    from fsffl.product.qualified_y23_authority import _source_locator_key
    from fsffl.product.qualified_y23_coverage_seed import materialize_coverage_capsule

    fixture = NativeFixture()
    fixture.setUp()
    try:
        store, rt, records, _, known, _ = fixture.build()
        store.put_artifact = lambda record: records.__setitem__(record.key, record)
        initial = prepare_admitted_annual_forecast(store, rt, None, owns_state=lambda _: True)
        base = load_prequalified_y23_input(store, rt)
        now = utc_now()
        state = rt.league_state

        def select(parent):
            return prepare_admitted_annual_forecast(
                store, rt, None, owns_state=lambda _: True, prior_published_fingerprint=parent.fingerprint,
            )

        def stage(parent, inputs, work, *additions):
            anchors = tuple(AnnualAnchor(i.gsis_id, i.position, h, 2025, True, 21.3, 104.)
                            for i in additions for h in (2, 3))
            scope = dict(owner_fingerprint=canonical_fingerprint(rt.user_id),
                         league_id=state.league.league_id, state_id=state.state_id,
                         season=2026, completed_week=work.completed_week,
                         scoring_sha256=base.receipt.scoring_sha256,
                         prior_forecast_fingerprint=parent.fingerprint,
                         expires_at=(now + timedelta(hours=1)).isoformat())
            if additions:
                envelope, sha = build_coverage_capsule(
                    inputs, work, additions, anchors, verified_observed_at=now,
                    authorized_scope=scope, source_decision_sha256="e"*64,
                )
            else:
                # The operator submits the approved full ledger for a later week.
                intake = next(r.payload for r in records.values() if "validated_content" in r.payload)
                locator = records[_source_locator_key(rt, parent.fingerprint)].payload
                approval = json.dumps(dict(capsule_scope=scope, expected_state=scope["state_id"],
                                           expected_league=scope["league_id"])).encode()
                with pytest.raises(ValueError, match="preserve every"):
                    qualify_successor(intake, locator, work, inputs.identities, inputs.anchors[:-1], now, approval)
                envelope, sha = qualify_successor(
                    intake, locator, work, inputs.identities, inputs.anchors, now, approval,
                )
            monkeypatch.setenv(DELTA_ENV, envelope)
            monkeypatch.setenv(DELTA_SHA_ENV, sha)

        def restore_inputs(selection):
            locator = records[_source_locator_key(rt, selection.fingerprint)].payload
            return materialize_coverage_capsule(base, locator["coverage"])

        def widen(parent, inputs, index):
            player = QualifiedIdentity(f"00-000000{index}", f"sleeper:player:{index}", "WR")
            state.players += (NS(player_id=player.player_id, position=Position.WR),)
            capture = replace(inputs.workload, players=(*inputs.workload.players,
                              Workload(player.gsis_id, "WR", 9820, 88, 11)))
            stage(parent, inputs, capture, player)
            return select(parent)

        first = widen(initial, base, 3)
        second = widen(first, restore_inputs(first), 4)
        assert len(second.native_support) == 6
        assert second.contract.rows_for_player(known) == initial.contract.rows_for_player(known)
        assert second.fingerprint != first.fingerprint
        assert select(second).fingerprint == second.fingerprint  # stale capsule
        current = restore_inputs(second)
        state.state_id, state.completed_through_week = "later", 15
        now += timedelta(microseconds=1)
        later = replace(current.workload, completed_week=15, asset_sha256="c"*64,
                        final_games_receipt_sha256="d"*64, game_count=224, player_week_rows=5100,
                        players=tuple(replace(w, core_hundredths=w.core_hundredths+900, recorded_weeks=w.recorded_weeks+1)
                                      for w in current.workload.players))
        stage(second, current, later)
        state.state_id = "wrong"
        assert select(second).fingerprint == second.fingerprint
        state.state_id = "later"
        state.players[-1].position = Position.RB
        with pytest.raises(ValueError, match="position"):
            select(second)
        state.players[-1].position = Position.WR
        advanced = select(second)
        assert advanced.fingerprint != second.fingerprint
        assert advanced.contract.provenance["completed_week"] == 15
        assert advanced.contract.rows_for_player(known) != second.contract.rows_for_player(known)
        assert advanced.native_support[known, 2].expected_points == advanced.contract.rows_for_player(known)[0].central_expectation
        assert restore_inputs(advanced).anchors == current.anchors
        release = AnnualForecastRelease(advanced, "current", "career", lambda _: True, "storage")
        surface = release.as_surface()
        assert surface["forecast_fingerprint"] == advanced.fingerprint
        forecast = FutureForecastContract.model_validate(surface["forecast"])
        assert set(forecast.provenance) == {"completed_week", "workload_observed_at"}
        assert forecast.provenance["completed_week"] == 15
        assert forecast.forecasts == advanced.contract.forecasts

        # Use the published rows in a QB + WR lineup. An uncovered backup QB
        # can change the total, but cannot affect the difference between WRs.
        def side(receiver):
            rules = NS(lineup=[NS(slot=s, count=1) for s in (RosterSlot.QB, RosterSlot.WR)])
            team = NS(team_id="team", roster=[
                NS(player_id=i, slot=RosterSlot.BENCH)
                for i in (known, state.players[1].player_id, receiver)
            ])
            return NS(players=state.players, team_states=(team,), league=NS(season=2026, rules=rules),
                      as_of=state.as_of, completed_through_week=15)

        left, right = (side(p.player_id) for p in state.players[-2:])
        counts = annual_coverage_counts(left, forecast, [])
        assert counts["missing_pair"] == 1 and counts["paired_missing_career"] == 2
        impact = annual_trade_lineups(left, right, forecast, ("team",))["team"]
        for index, row in enumerate(impact):
            assert row["change_only"] and row["before"] is row["after"] is None
            old, new = (forecast.rows_for_player(p.player_id)[index] for p in state.players[-2:])
            assert row["delta"] == pytest.approx(new.central_expectation - old.central_expectation)

        third = widen(advanced, restore_inputs(advanced), 5)
        assert len(third.native_support) == 8
        assert third.contract.rows_for_player(known) == advanced.contract.rows_for_player(known)
        monkeypatch.setenv(FLAG, "0")
        reads = []
        store.get_reusable_artifact = lambda k: reads.append(k) or records.get(k)
        store.put_artifact = lambda _: fixture.fail("replay must be read-only")
        for release in (first, second, advanced, third):
            reads.clear()
            assert select(release).fingerprint == release.fingerprint
            assert len(reads) == 2
        key = _source_locator_key(rt, third.fingerprint)
        records[key].payload["coverage"]["capture"]["players"][0]["core_hundredths"] += 1
        with pytest.raises(ValueError, match="changed after publication"):
            select(third)
    finally:
        fixture.doCleanups()
