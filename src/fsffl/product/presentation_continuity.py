from __future__ import annotations

from .intrinsic_presentation import reproject_published_intrinsic

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
import json
import logging
from threading import RLock, local

from fsffl.forecast.future_contract import FutureForecastContract
from fsffl.persistence.contracts import (
    ArtifactKey,
    PersistenceStore,
    ReusableArtifactMetadataRecord,
    ReusableArtifactRecord,
    canonical_fingerprint,
    utc_now,
)

from .runtime import UserRuntimeContext
from .qualified_y23_authority import SelectedAnnualForecast, annual_coverage_counts, annual_owner_scope
from collections import OrderedDict
from fsffl.value.native_pick_prior import packaged_native_pick_reference
from fsffl.persistence.native_pick_prior import restore_native_pick_release
from fsffl.forecast.future_pick_position_prior import FUTURE_PICK_POSITION_POLICY, FUTURE_PICK_POSITION_AVAILABLE_AT


_logger = logging.getLogger("fsffl.product.persistence")

PRESENTATION_SURFACE_ARTIFACT_KIND = "runtime_presentation_surface"
PRESENTATION_MANIFEST_ARTIFACT_KIND = "runtime_presentation_manifest"
PRESENTATION_SCOPE_KIND = "user_league_presentation"
PRESENTATION_MODEL_VERSION = "runtime-presentation-continuity-v2"
LEGACY_PRESENTATION_MODEL_VERSION = "runtime-presentation-continuity-v1"

HOME_SURFACE = "home"
FRANCHISE_SURFACE = "franchise"
LEAGUE_ATLAS_SURFACE = "league_atlas"
LEAGUE_TEAM_VIEWS_SURFACE = "league_team_views"
LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE = "league_dynasty_position_rooms"
MARKET_WORKSPACE_SURFACE = "market_workspace"
MARKET_VALUE_LENSES_ROSTERED_SURFACE = "market_value_lenses_rostered"
MARKET_VALUE_LENSES_ALL_SURFACE = "market_value_lenses_all"
ANNUAL_FORECAST_SURFACE = "selected_annual_forecast"
ANNUAL_FORECAST_PRESENTATION_VERSION = "owned-annual-forecast-presentation-v1"

REQUIRED_PRESENTATION_SURFACES = (
    HOME_SURFACE,
    FRANCHISE_SURFACE,
    LEAGUE_ATLAS_SURFACE,
    LEAGUE_TEAM_VIEWS_SURFACE,
    LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE,
    MARKET_WORKSPACE_SURFACE,
    MARKET_VALUE_LENSES_ROSTERED_SURFACE,
    MARKET_VALUE_LENSES_ALL_SURFACE,
)


SurfaceBuilder = Callable[[], Mapping[str, object]]


@dataclass(frozen=True)
class AnnualForecastRelease:
    """Ready working-generation evidence supplied by the background owner."""

    selection: SelectedAnnualForecast
    current_input_fingerprint: str
    career_input_fingerprint: str
    owns_state: Callable[[UserRuntimeContext], bool]
    career_storage_fingerprint: str

    def as_surface(self) -> dict[str, object]:
        if not self.current_input_fingerprint.strip() or not self.career_input_fingerprint.strip():
            raise ValueError("Annual publication requires both exact valuation dependencies")
        if not self.career_storage_fingerprint.strip():
            raise ValueError("Annual publication requires the durable Career locator")
        if not self.selection.fingerprint.strip():
            raise ValueError("Annual publication requires one selected forecast identity")
        return {
            "version": ANNUAL_FORECAST_PRESENTATION_VERSION,
            "mode": self.selection.mode,
            "forecast_fingerprint": self.selection.fingerprint,
            "current_input_fingerprint": self.current_input_fingerprint,
            "career_input_fingerprint": self.career_input_fingerprint,
            "career_storage_fingerprint": self.career_storage_fingerprint,
            # Consumers only need scored annual rows. Do not serialize the input
            # receipt, native support, or any earlier / later horizon.
            "forecast": self.selection.contract.model_dump(
                mode="json", exclude={"forecasts", "provenance"},
            ) | {"provenance": {
                key: value for key, value in self.selection.contract.provenance.items()
                if key in {"completed_week", "workload_observed_at"}
            }, "forecasts": [
                row.model_dump(mode="json") for row in self.selection.contract.forecasts
                if row.year_index in (2, 3)
            ]},
        }


@dataclass(frozen=True)
class PublishedAnnualForecast:
    contract: FutureForecastContract
    mode: str
    forecast_fingerprint: str
    current_input_fingerprint: str
    career_input_fingerprint: str
    publication_generation_id: str
    career_storage_fingerprint: str


@dataclass(frozen=True)
class PresentationPromotionResult:
    league_id: str
    league_state_id: str
    publication_generation_id: str
    as_of: datetime
    surfaces: tuple[str, ...]
    total_payload_bytes: int


def _scope_id(user_id: str, league_id: str) -> str:
    if not user_id.strip() or not league_id.strip():
        raise ValueError("presentation continuity scope requires user and league")
    return f"{user_id}:{league_id}"


def _surface_scope_id(user_id: str, league_id: str, surface: str) -> str:
    if not surface.strip():
        raise ValueError("presentation continuity surface cannot be blank")
    return f"{_scope_id(user_id, league_id)}:{surface}"


def _manifest_key(
    *,
    user_id: str,
    league_id: str,
    league_state_id: str,
    model_version: str = PRESENTATION_MODEL_VERSION,
) -> ArtifactKey:
    return ArtifactKey(
        artifact_kind=PRESENTATION_MANIFEST_ARTIFACT_KIND,
        scope_kind=PRESENTATION_SCOPE_KIND,
        scope_id=_scope_id(user_id, league_id),
        input_fingerprint=league_state_id,
        model_version=model_version,
    )


def _surface_key(
    *,
    user_id: str,
    league_id: str,
    promotion_id: str,
    surface: str,
    model_version: str = PRESENTATION_MODEL_VERSION,
) -> ArtifactKey:
    return ArtifactKey(
        artifact_kind=PRESENTATION_SURFACE_ARTIFACT_KIND,
        scope_kind=PRESENTATION_SCOPE_KIND,
        scope_id=_surface_scope_id(user_id, league_id, surface),
        input_fingerprint=promotion_id,
        model_version=model_version,
    )


def _json_round_trip(value: Mapping[str, object]) -> dict[str, object]:
    return json.loads(
        json.dumps(
            dict(value),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        )
    )


class PresentationContinuityStore:
    """Durable compact read-model continuity for primary product surfaces.

    This cache never owns State, Forecast, Simulation, Value, Decision, or Search
    authority. It stores only already-composed presentation payloads from a terminal
    governed runtime. Heavy model objects are never restored to serve stale presentation.

    Promotion is manifest-last. Individual surface writes from an interrupted promotion
    are unreachable because readers require an exact matching manifest first.
    """

    def __init__(self, persistence_store: PersistenceStore | None) -> None:
        self._persistence = persistence_store
        self._local = local()
        self._validation_lock = RLock()
        self._known_snapshot_manifests: dict[
            tuple[str, str, str, str | None],
            tuple[str, str | None, str | None],
        ] = {}
        # Compact immutable annual Value releases are shared across manifests;
        # request handlers only consume these already-restored references.
        self._pick_release_cache = OrderedDict()
        self._known_pick_sources = {}
        self._annual_display_cache = OrderedDict()
        self._known_annual_sources: dict[
            tuple[str, str, str, str | None], tuple[str, str, str, str]
        ] = {}

    @property
    def enabled(self) -> bool:
        return self._persistence is not None

    def preparing_publication(self) -> bool:
        return getattr(self._local, "promoting", False)

    def promote(
        self,
        *,
        user_id: str,
        runtime: UserRuntimeContext,
        builders: Sequence[tuple[str, SurfaceBuilder]],
        annual_release: AnnualForecastRelease | None = None,
    ) -> PresentationPromotionResult | None:
        if self._persistence is None or runtime.league_state is None:
            return None
        state = runtime.league_state
        if not builders:
            raise ValueError("presentation promotion requires at least one surface")
        surfaces = tuple(surface for surface, _ in builders)
        if len(set(surfaces)) != len(surfaces):
            raise ValueError("presentation promotion surfaces must be unique")

        if ANNUAL_FORECAST_SURFACE in surfaces:
            raise ValueError("Annual forecast must be supplied with valuation evidence")
        if annual_release is not None:
            if user_id != runtime.user_id or not annual_release.owns_state(runtime):
                return None
            if not annual_release.selection.owner_scope or (
                annual_release.selection.owner_scope != annual_owner_scope(runtime)
            ):
                raise ValueError("Annual forecast is outside this working-generation scope")
            if set(surfaces) != set(REQUIRED_PRESENTATION_SURFACES):
                raise ValueError("Annual forecast requires a whole presentation generation")
            if annual_release.selection.contract.evaluation_season != state.league.season:
                raise ValueError("Annual forecast season does not match this generation")
            # Append the light display contract to the same atomic manifest; the
            # existing reader will authenticate it exactly like the other surfaces.
            builders = (*builders, (ANNUAL_FORECAST_SURFACE, annual_release.as_surface))
            surfaces = (*surfaces, ANNUAL_FORECAST_SURFACE)

        now = utc_now()
        promotion_id = canonical_fingerprint(
            state.state_id,
            now.isoformat(),
            surfaces,
        )
        total_bytes = 0
        surface_hashes: list[tuple[str, str, int]] = []
        career_input_fingerprint = None
        annual_value_lenses = {}
        coverage = None
        self._local.promoting = True
        try:
            for surface, builder in builders:
                raw = builder()
                if (surface == LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE
                        and raw.get("status") == "ready"
                        and raw.get("league_state_id") == state.state_id
                        and raw.get("dynasty_evidence_status") != "last_good"):
                    career_input_fingerprint = raw.get("input_fingerprint")
                if annual_release is not None and surface in (
                    MARKET_VALUE_LENSES_ROSTERED_SURFACE, MARKET_VALUE_LENSES_ALL_SURFACE,
                ):
                    intrinsic = raw.get("fsffl_intrinsic")
                    if (isinstance(intrinsic, Mapping) and intrinsic.get("status") == "ready"
                            and intrinsic.get("source_state_id") == state.state_id):
                        annual_value_lenses[surface] = intrinsic.get("source_input_fingerprint")
                        proof = getattr(annual_release.selection, "coverage_inputs", None)
                        if proof is not None:
                            from .qualified_y23_value_inputs import check_rostered_values

                            check_rostered_values(proof, state, raw.get("players") or ())
                        if surface == MARKET_VALUE_LENSES_ROSTERED_SURFACE:
                            coverage = annual_coverage_counts(
                                state, annual_release.selection.contract, raw.get("players") or (),
                            )
                payload = _json_round_trip(raw)
                del raw  # The isolated JSON copy owns this surface from here.
                payload["publication_generation_id"] = promotion_id
                for key, state_key in (("career_intrinsic", "league_state_id"),
                                       ("fsffl_intrinsic", "source_state_id")):
                    lens = payload.get(key)
                    if isinstance(lens, dict) and lens.get(state_key) == state.state_id:
                        lens["publication_generation_id"] = promotion_id
                encoded = json.dumps(
                    payload,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
                payload_hash = canonical_fingerprint(payload)
                size = len(encoded)
                total_bytes += size
                self._persistence.put_artifact(
                    ReusableArtifactRecord(
                        key=_surface_key(
                            user_id=user_id,
                            league_id=state.league.league_id,
                            promotion_id=promotion_id,
                            surface=surface,
                        ),
                        payload={
                            "contract": PRESENTATION_MODEL_VERSION,
                            "surface": surface,
                            "league_id": state.league.league_id,
                            "league_state_id": state.state_id,
                            "promotion_id": promotion_id,
                            "as_of": state.as_of.isoformat(),
                            "selected_team_id": runtime.selected_team_id,
                            "payload_hash": payload_hash,
                            "payload_size_bytes": size,
                            "payload": payload,
                        },
                        computed_at=now,
                    )
                )
                surface_hashes.append((surface, payload_hash, size))
                del payload, encoded
        finally:
            self._local.promoting = False

        if annual_release is not None:
            if career_input_fingerprint != annual_release.career_input_fingerprint:
                raise ValueError("Annual forecast and Dynasty must publish the same Career dependency")
            if annual_value_lenses != {
                MARKET_VALUE_LENSES_ROSTERED_SURFACE: career_input_fingerprint,
                MARKET_VALUE_LENSES_ALL_SURFACE: career_input_fingerprint,
            }:
                raise ValueError("Annual forecast and player values must publish the same Career dependency")
            if not annual_release.owns_state(runtime):
                return None

        pick_reference = None
        simulation_fingerprint = None
        try:
            reference = packaged_native_pick_reference()
            release = None
            if (state.league.season == reference.evaluation_season
                and state.league.rules.team_count == reference.team_count
                and state.as_of >= reference.released_at):
                release = restore_native_pick_release(self._persistence, scope_key=reference.scope_key, release_id=reference.release_id)
                if release is None:
                    with self._validation_lock:
                        self._pick_release_cache.pop((reference.scope_key, reference.release_id), None)
            analytics = runtime.simulation_analytics
            if release is not None and release.supports(state.league.rules, season=state.league.season, as_of=state.as_of):
                with self._validation_lock:
                    self._pick_release_cache[(release.economic_scope_key, release.release_id)] = release
                    while len(self._pick_release_cache) > 4:
                        self._pick_release_cache.popitem(last=False)
                pick_reference = {"scope_key": release.economic_scope_key, "release_id": release.release_id}
                if analytics is not None and analytics.league_view.context.league_state_id == state.state_id:
                    simulation_fingerprint = analytics.simulation_result.simulation_input_fingerprint
        except Exception:
            # Optional new Value evidence must not interrupt the existing core
            # publication. Never fall back to a missing/revoked packaged prior.
            _logger.exception("Annual native pick release unavailable during publication")

        manifest_payload = {
            "contract": PRESENTATION_MODEL_VERSION,
            "league_id": state.league.league_id,
            "league_state_id": state.state_id,
            "promotion_id": promotion_id,
            "as_of": state.as_of.isoformat(),
            "selected_team_id": runtime.selected_team_id,
            "surfaces": list(surfaces),
            "surface_hashes": [
                {
                    "surface": surface,
                    "payload_hash": payload_hash,
                    "payload_size_bytes": size,
                }
                for surface, payload_hash, size in surface_hashes
            ],
            "total_payload_bytes": total_bytes,
            "career_input_fingerprint": career_input_fingerprint,
            "native_pick_prior_reference": pick_reference,
            "native_pick_simulation_fingerprint": simulation_fingerprint,
            "native_pick_projection_policy": (FUTURE_PICK_POSITION_POLICY
                if pick_reference is not None and state.as_of >= FUTURE_PICK_POSITION_AVAILABLE_AT else None),
        }
        if annual_release is not None:
            if not annual_release.owns_state(runtime):
                return None
            manifest_payload["annual_forecast_fingerprint"] = annual_release.selection.fingerprint
            manifest_payload["annual_current_input_fingerprint"] = annual_release.current_input_fingerprint
            manifest_payload["annual_career_storage_fingerprint"] = annual_release.career_storage_fingerprint
        self._persistence.put_artifact(
            ReusableArtifactRecord(
                key=_manifest_key(
                    user_id=user_id,
                    league_id=state.league.league_id,
                    league_state_id=state.state_id,
                ),
                payload=manifest_payload,
                computed_at=now,
            )
        )
        if coverage is not None:
            _logger.info("FSFFL annual publication coverage %s", coverage)
        self._remember_snapshot_manifest(
            user_id=user_id,
            league_id=state.league.league_id,
            league_state_id=state.state_id,
            selected_team_id=runtime.selected_team_id,
            manifest_payload=manifest_payload,
        )
        _logger.info(
            "FSFFL presentation continuity promoted user=%s league=%s state=%s surfaces=%s bytes=%s",
            user_id,
            state.league.league_id,
            state.state_id,
            len(surfaces),
            total_bytes,
        )
        return PresentationPromotionResult(
            league_id=state.league.league_id,
            league_state_id=state.state_id,
            publication_generation_id=promotion_id,
            as_of=state.as_of,
            surfaces=surfaces,
            total_payload_bytes=total_bytes,
        )

    def career_publication_matches(self, runtime: UserRuntimeContext, record) -> bool:
        """Check compact publication metadata before overlaying completed Career.

        Composition itself can consume completed authority; external readers must
        wait for the manifest and runtime binding to expose that exact dependency.
        No large Career or surface artifact is loaded by this check.
        """
        if self._persistence is None or getattr(self._local, "promoting", False):
            return True
        if runtime.league_state is None or not runtime.publication_generation_id:
            return False
        state = runtime.league_state
        key = _manifest_key(user_id=runtime.user_id, league_id=state.league.league_id,
                            league_state_id=state.state_id)
        manifest = self._persistence.get_reusable_artifact(key)
        if manifest is None or manifest.key != key or not manifest.reusable:
            return False
        payload = manifest.payload
        return bool(
            payload.get("contract") == PRESENTATION_MODEL_VERSION
            and payload.get("league_id") == state.league.league_id
            and payload.get("league_state_id") == state.state_id
            and payload.get("selected_team_id") == runtime.selected_team_id
            and payload.get("promotion_id") == runtime.publication_generation_id
            and record.league_state_id == state.state_id
            and payload.get("career_input_fingerprint") == record.intrinsic_input_fingerprint
        )

    def career_generation_hint_matches(
        self, runtime: UserRuntimeContext, record
    ) -> bool:
        """Memory-only source/generation fence for Career-derived 3-Year reads."""
        state = runtime.league_state
        if (
            state is None
            or not runtime.publication_generation_id
            or record is None
            or record.league_state_id != state.state_id
        ):
            return False
        key = self._snapshot_key(
            runtime.user_id,
            state.league.league_id,
            state.state_id,
            runtime.selected_team_id,
        )
        with self._validation_lock:
            metadata = self._known_snapshot_manifests.get(key)
        if metadata is None:
            return False
        _, promotion_id, career_fingerprint = metadata
        return bool(
            promotion_id == runtime.publication_generation_id
            and career_fingerprint == record.intrinsic_input_fingerprint
        )

    def clear_user_validation_hints(self, user_id: str) -> int:
        """Drop process-local validation hints; durable presentation stays intact."""

        with self._validation_lock:
            stale = [item for item in self._known_snapshot_manifests if item[0] == user_id]
            for item in stale:
                self._known_snapshot_manifests.pop(item, None)
                self._known_pick_sources.pop(item, None)
                self._known_annual_sources.pop(item, None)
            for cache_key in tuple(self._annual_display_cache):
                if cache_key[0][0] == user_id:
                    self._annual_display_cache.pop(cache_key)
            return len(stale)

    @staticmethod
    def _snapshot_key(
        user_id: str,
        league_id: str,
        league_state_id: str,
        selected_team_id: str | None,
    ) -> tuple[str, str, str, str | None]:
        return user_id, league_id, league_state_id, selected_team_id

    def _remember_snapshot_manifest(
        self,
        *,
        user_id: str,
        league_id: str,
        league_state_id: str,
        selected_team_id: str | None,
        manifest_payload: Mapping[str, object],
    ) -> None:
        key = self._snapshot_key(
            user_id,
            league_id,
            league_state_id,
            selected_team_id,
        )
        reference = manifest_payload.get("native_pick_prior_reference")
        release_key = None
        if isinstance(reference, Mapping):
            scope, identity = reference.get("scope_key"), reference.get("release_id")
            if isinstance(scope, str) and isinstance(identity, str):
                release_key = (scope, identity)
                with self._validation_lock:
                    cached = release_key in self._pick_release_cache
                if not cached and self._persistence is not None:
                    try:
                        release = restore_native_pick_release(self._persistence, scope_key=scope, release_id=identity)
                    except Exception:
                        _logger.exception("Pinned annual native pick release unavailable on restore")
                        release = None
                    with self._validation_lock:
                        self._pick_release_cache[release_key] = release
                        while len(self._pick_release_cache) > 4:
                            self._pick_release_cache.popitem(last=False)
        with self._validation_lock:
            self._known_snapshot_manifests[key] = (
                canonical_fingerprint(manifest_payload),
                str(manifest_payload.get("promotion_id") or "") or None,
                str(manifest_payload.get("career_input_fingerprint") or "") or None,
            )
            names = ("promotion_id", "annual_forecast_fingerprint",
                     "annual_current_input_fingerprint", "career_input_fingerprint")
            annual = tuple(manifest_payload.get(name) for name in names)
            if all(isinstance(value, str) and value.strip() for value in annual):
                self._known_annual_sources[key] = annual
            else:
                self._known_annual_sources.pop(key, None)
            self._known_pick_sources[key] = (
                str(manifest_payload.get("promotion_id") or ""), release_key,
                manifest_payload.get("native_pick_simulation_fingerprint"),
                manifest_payload.get("native_pick_projection_policy"),
            )

    def native_pick_generation_hint(self, runtime: UserRuntimeContext):
        """Memory-only exact-generation release selection; no read or fallback."""
        release, simulation, _ = self.native_pick_generation_binding(runtime)
        return release, simulation

    def native_pick_generation_binding(self, runtime: UserRuntimeContext):
        """Include the pinned projection policy without upgrading old manifests."""
        state = runtime.league_state
        if state is None or not runtime.publication_generation_id:
            return None, None, None
        key = self._snapshot_key(runtime.user_id, state.league.league_id, state.state_id, runtime.selected_team_id)
        with self._validation_lock:
            source = self._known_pick_sources.get(key)
            if source is None or source[0] != runtime.publication_generation_id:
                return None, None, None
            return self._pick_release_cache.get(source[1]), source[2], source[3]

    def known_snapshot_available(
        self,
        *,
        user_id: str,
        league_id: str,
        league_state_id: str,
        selected_team_id: str | None = None,
    ) -> bool:
        """Fast process-local hint that this manifest was seen or written.

        This hint is not payload-integrity proof. Each surface is hash-checked when
        its payload is actually consumed.
        """

        key = self._snapshot_key(
            user_id,
            league_id,
            league_state_id,
            selected_team_id,
        )
        with self._validation_lock:
            return key in self._known_snapshot_manifests

    def legacy_snapshot_available(
        self,
        *,
        user_id: str,
        league_id: str,
        league_state_id: str,
        selected_team_id: str | None = None,
    ) -> bool:
        """Validate the pre-Dynasty publication so startup can migrate it safely."""
        if self._persistence is None:
            return False
        manifest = self._persistence.get_reusable_artifact(
            _manifest_key(
                user_id=user_id,
                league_id=league_id,
                league_state_id=league_state_id,
                model_version=LEGACY_PRESENTATION_MODEL_VERSION,
            )
        )
        if manifest is None or manifest.payload.get("selected_team_id") != selected_team_id:
            return False
        legacy_surfaces = tuple(
            surface
            for surface in REQUIRED_PRESENTATION_SURFACES
            if surface != LEAGUE_DYNASTY_POSITION_ROOMS_SURFACE
        )
        available = set(manifest.payload.get("surfaces") or ())
        if not set(legacy_surfaces).issubset(available):
            return False
        promotion_id = str(manifest.payload.get("promotion_id") or "").strip()
        expected_hashes = {
            str(item.get("surface")): item
            for item in (manifest.payload.get("surface_hashes") or ())
            if isinstance(item, Mapping)
        }
        if not promotion_id:
            return False
        for surface in legacy_surfaces:
            record = self._persistence.get_reusable_artifact(
                _surface_key(
                    user_id=user_id,
                    league_id=league_id,
                    promotion_id=promotion_id,
                    surface=surface,
                    model_version=LEGACY_PRESENTATION_MODEL_VERSION,
                )
            )
            expected = expected_hashes.get(surface)
            if record is None or expected is None:
                return False
            wrapper = record.payload
            raw = wrapper.get("payload")
            if (
                wrapper.get("promotion_id") != promotion_id
                or wrapper.get("league_state_id") != league_state_id
                or wrapper.get("surface") != surface
                or wrapper.get("selected_team_id") != selected_team_id
                or not isinstance(raw, Mapping)
                or wrapper.get("payload_hash") != expected.get("payload_hash")
                or canonical_fingerprint(_json_round_trip(raw)) != expected.get("payload_hash")
            ):
                return False
        return True

    def has_snapshot(
        self,
        *,
        user_id: str,
        league_id: str,
        league_state_id: str,
        required_surfaces: Sequence[str] = REQUIRED_PRESENTATION_SURFACES,
        selected_team_id: str | None = None,
        expected_generation_id: str | None = None,
        manifest_record: ReusableArtifactRecord | None = None,
        metadata_records: Mapping[ArtifactKey, ReusableArtifactMetadataRecord] | None = None,
    ) -> bool:
        """Check manifest identity and required artifact presence without payload reads.

        Integrity of the requested surface is verified against the manifest hash by
        load_for_runtime before any surface is returned to a caller.
        """
        if self._persistence is None:
            return False
        manifest_key = _manifest_key(
            user_id=user_id,
            league_id=league_id,
            league_state_id=league_state_id,
        )
        manifest = manifest_record
        if manifest is None and metadata_records is None and expected_generation_id:
            bundle_reader = getattr(
                self._persistence, "get_reusable_artifact_read_bundle", None
            )
            if callable(bundle_reader):
                metadata_keys = tuple(
                    _surface_key(
                        user_id=user_id,
                        league_id=league_id,
                        promotion_id=expected_generation_id,
                        surface=surface,
                    )
                    for surface in required_surfaces
                )
                bundle = bundle_reader(
                    manifest_key=manifest_key,
                    metadata_keys=metadata_keys,
                    payload_key=None,
                )
                manifest = bundle.manifest
                metadata_records = bundle.metadata
        if manifest is None:
            manifest = self._persistence.get_reusable_artifact(manifest_key)
        if (
            manifest is None
            or manifest.key != manifest_key
            or not manifest.reusable
        ):
            return False
        if (
            manifest.payload.get("contract") != PRESENTATION_MODEL_VERSION
            or manifest.payload.get("league_id") != league_id
            or manifest.payload.get("league_state_id") != league_state_id
        ):
            return False
        available = set(manifest.payload.get("surfaces") or ())
        if not set(required_surfaces).issubset(available):
            return False
        if (
            selected_team_id is not None
            and manifest.payload.get("selected_team_id") != selected_team_id
        ):
            return False
        promotion_id = str(manifest.payload.get("promotion_id") or "").strip()
        if (
            not promotion_id
            or (
                expected_generation_id is not None
                and promotion_id != expected_generation_id
            )
        ):
            return False
        expected_hashes = {
            str(item.get("surface")): item
            for item in (manifest.payload.get("surface_hashes") or ())
            if isinstance(item, Mapping)
        }
        for surface in required_surfaces:
            key = _surface_key(
                user_id=user_id,
                league_id=league_id,
                promotion_id=promotion_id,
                surface=surface,
            )
            if metadata_records is not None:
                metadata = metadata_records.get(key)
            else:
                metadata_reader = getattr(
                    self._persistence, "get_reusable_artifact_metadata", None
                )
                if callable(metadata_reader):
                    metadata = metadata_reader(key)
                else:
                    # Compatibility for lightweight legacy/test adapters only.
                    # Production persistence uses the coherent metadata bundle above.
                    legacy_record = self._persistence.get_reusable_artifact(key)
                    metadata = (
                        ReusableArtifactMetadataRecord(
                            key=legacy_record.key,
                            computed_at=legacy_record.computed_at,
                            invalidated_at=legacy_record.invalidated_at,
                            invalidation_reason=legacy_record.invalidation_reason,
                        )
                        if legacy_record is not None
                        else None
                    )
            expected = expected_hashes.get(surface)
            if (
                metadata is None
                or expected is None
                or not metadata.reusable
                or metadata.key != key
                or not str(expected.get("payload_hash") or "").strip()
                or int(expected.get("payload_size_bytes") or -1) < 0
            ):
                return False
        self._remember_snapshot_manifest(
            user_id=user_id,
            league_id=league_id,
            league_state_id=league_state_id,
            selected_team_id=selected_team_id,
            manifest_payload=manifest.payload,
        )
        return True

    def published_career_input_hint(self, runtime: UserRuntimeContext) -> str | None:
        """Return the bound Career identity even on a pre-cutover generation."""
        state = runtime.league_state
        if state is None or not runtime.publication_generation_id:
            return None
        key = self._snapshot_key(runtime.user_id, state.league.league_id,
                                 state.state_id, runtime.selected_team_id)
        with self._validation_lock:
            metadata = self._known_snapshot_manifests.get(key)
        if metadata is None or metadata[1] != runtime.publication_generation_id:
            return None
        return metadata[2]

    def same_league_annual_source_context(self, runtime: UserRuntimeContext):
        """Recover the exact-State annual producer after a team-only switch.

        Never use this for serving team screens. A publication carries an exact
        team-bound presentation but its Forecast and Value inputs belong to the
        owner and league. The normal annual read still verifies the entire manifest
        and the hashed surface under the original team.
        """
        if runtime.publication_generation_id or self._persistence is None:
            return runtime
        state = runtime.league_state
        if state is None:
            return runtime
        key = _manifest_key(user_id=runtime.user_id, league_id=state.league.league_id,
                            league_state_id=state.state_id)
        manifest = self._persistence.get_reusable_artifact(key)
        if (manifest is None or manifest.key != key or not manifest.reusable
                or manifest.payload.get("contract") != PRESENTATION_MODEL_VERSION
                or manifest.payload.get("league_id") != state.league.league_id
                or manifest.payload.get("league_state_id") != state.state_id
                or ANNUAL_FORECAST_SURFACE not in (manifest.payload.get("surfaces") or ())):
            return runtime
        team = manifest.payload.get("selected_team_id")
        generation = manifest.payload.get("promotion_id")
        if (not isinstance(generation, str) or not generation.strip()
                or team not in {row.team_id for row in state.teams}):
            return runtime
        predecessor = replace(runtime, selected_team_id=team, publication_generation_id=generation)
        # Verify and remember the binding even when its forecast payload is
        # missing. It is still canonical; loss of an artifact is not rollback.
        self.load_annual_forecast_for_runtime(predecessor)
        return predecessor if self.annual_publication_hint(predecessor) is not None else runtime

    def annual_publication_hint(self, runtime: UserRuntimeContext) -> tuple[str, str, str] | None:
        """Memory-only guard for published decision readers; no large record reads."""
        state = runtime.league_state
        if state is None or not runtime.publication_generation_id:
            return None
        key = self._snapshot_key(runtime.user_id, state.league.league_id,
                                 state.state_id, runtime.selected_team_id)
        with self._validation_lock:
            hint = self._known_annual_sources.get(key)
        if hint is None or hint[0] != runtime.publication_generation_id:
            return None
        return hint[1:]

    def resolve_annual_display(
        self, runtime: UserRuntimeContext,
    ) -> tuple[bool, FutureForecastContract | None]:
        """Distinguish a legacy generation from a broken shared publication."""
        state = runtime.league_state
        if state is None or not runtime.publication_generation_id:
            return False, None
        key = self._snapshot_key(runtime.user_id, state.league.league_id,
                                 state.state_id, runtime.selected_team_id)
        with self._validation_lock:
            verified = self._known_snapshot_manifests.get(key)
            is_known_legacy = (verified is not None
                               and verified[1] == runtime.publication_generation_id
                               and key not in self._known_annual_sources)
        if is_known_legacy:
            return False, None
        # On cold start the exact saved manifest can populate the in-memory
        # hint even if the selected surface payload is missing or invalid.
        published = self.load_annual_forecast_for_runtime(runtime)
        hint = self.annual_publication_hint(runtime)
        if hint is None:
            return False, None
        if published is None or (
            published.forecast_fingerprint, published.current_input_fingerprint,
            published.career_input_fingerprint,
        ) != hint:
            return True, None
        return True, published.contract

    def load_annual_forecast_for_runtime(
        self, runtime: UserRuntimeContext,
    ) -> PublishedAnnualForecast | None:
        """Read only the verified current generation; never run forecasts here."""
        state = runtime.league_state
        generation = runtime.publication_generation_id
        if state is None or not generation or getattr(self._local, "promoting", False):
            return None
        scope = self._snapshot_key(runtime.user_id, state.league.league_id,
                                   state.state_id, runtime.selected_team_id)
        with self._validation_lock:
            known = self._known_snapshot_manifests.get(scope)
            cache_key = (scope, generation, known[0]) if known and known[1] == generation else None
            cached = self._annual_display_cache.get(cache_key)
            if cached is not None:
                self._annual_display_cache.move_to_end(cache_key)
                return cached
        raw = self.load_for_runtime(
            user_id=runtime.user_id, runtime=runtime,
            surface=ANNUAL_FORECAST_SURFACE, exact_only=True,
        )
        if not raw or raw.get("version") != ANNUAL_FORECAST_PRESENTATION_VERSION:
            return None
        identity = tuple(raw.get(key) for key in (
            "forecast_fingerprint", "current_input_fingerprint", "career_input_fingerprint",
        ))
        if any(not isinstance(value, str) or not value.strip() for value in identity):
            return None
        mode = raw.get("mode")
        if mode != "qualified":
            return None
        try:
            contract = FutureForecastContract.model_validate(raw.get("forecast"))
        except (ValueError, TypeError):
            return None
        if (contract.evaluation_season != runtime.league_state.league.season
                or any(row.year_index not in (2, 3)
                       or row.model_version != contract.forecast_model_version
                       for row in contract.forecasts)):
            return None
        storage = raw.get("career_storage_fingerprint")
        if not isinstance(storage, str) or not storage.strip():
            return None
        with self._validation_lock:
            known = self._known_snapshot_manifests.get(scope)
            if (known is None or known[1] != generation
                    or self._known_annual_sources.get(scope) != (generation, *identity)
                    or (cache_key is not None and cache_key[2] != known[0])):
                return None
            key = (scope, generation, known[0])
            # Successful immutable manifests only. A missing or failed read
            # must not mask a subsequent exact artifact restore.
            existing = self._annual_display_cache.get(key)
            if existing is not None:
                return existing
            result = PublishedAnnualForecast(contract, mode, *identity, generation, storage)
            self._annual_display_cache[key] = result
            while len(self._annual_display_cache) > 2:
                self._annual_display_cache.popitem(last=False)
            return result

    def load_for_runtime(
        self,
        *,
        user_id: str,
        runtime: UserRuntimeContext,
        surface: str,
        exact_only: bool = False,
    ) -> dict[str, object] | None:
        """Load a proven current publication, else the proven same-league last-good.

        A non-null runtime publication id is not sufficient presentation proof by
        itself. During restart/revalidation, durable runtime/core identity can become
        visible before the exact presentation manifest is available in this process.
        In that transition, ordinary reads must remain pinned to the prior proven
        served generation instead of falling through to incomplete live composition.
        """

        if (
            self._persistence is None
            or runtime.league_state is None
            or getattr(self._local, "promoting", False)
        ):
            return None

        current = runtime.league_state
        publication_id = str(
            getattr(runtime, "publication_generation_id", None) or ""
        ).strip()
        served = runtime.served_intelligence
        served_publication_id = str(
            getattr(served, "publication_generation_id", None) or ""
        ).strip()

        candidates: list[tuple[str, str, str, datetime, str]] = []
        if publication_id:
            candidates.append(
                (
                    "published",
                    current.league.league_id,
                    current.state_id,
                    current.as_of,
                    publication_id,
                )
            )
        if (
            not exact_only
            and served is not None
            and served.league_id == current.league.league_id
            and served.league_state_id != current.state_id
            and served_publication_id
        ):
            candidates.append(
                (
                    "stale_last_good",
                    served.league_id,
                    served.league_state_id,
                    served.as_of,
                    served_publication_id,
                )
            )
        if not candidates:
            return None

        def load_candidate(
            *,
            mode: str,
            served_league_id: str,
            served_state_id: str,
            served_as_of: datetime,
            expected_generation_id: str,
        ) -> dict[str, object] | None:
            manifest_key = _manifest_key(
                user_id=user_id,
                league_id=served_league_id,
                league_state_id=served_state_id,
            )
            payload_key = _surface_key(
                user_id=user_id,
                league_id=served_league_id,
                promotion_id=expected_generation_id,
                surface=surface,
            )
            required_keys = tuple(
                _surface_key(
                    user_id=user_id,
                    league_id=served_league_id,
                    promotion_id=expected_generation_id,
                    surface=required_surface,
                )
                for required_surface in REQUIRED_PRESENTATION_SURFACES
            )
            bundle_reader = getattr(
                self._persistence,
                "get_reusable_artifact_read_bundle",
                None,
            )
            bundle = (
                bundle_reader(
                    manifest_key=manifest_key,
                    metadata_keys=required_keys,
                    payload_key=payload_key,
                )
                if callable(bundle_reader)
                else None
            )
            if bundle is None:
                manifest = self._persistence.get_reusable_artifact(manifest_key)
                record = None
            else:
                manifest = bundle.manifest
                record = bundle.requested_payload
            if manifest is None:
                return None

            # The production bundle is one SQL statement snapshot: manifest
            # authority, required-surface identities and consumed payload all come
            # from the same committed view. The fallback supports older test/store
            # adapters without changing the stricter identity and hash fences.
            if not self.has_snapshot(
                user_id=user_id,
                league_id=served_league_id,
                league_state_id=served_state_id,
                selected_team_id=runtime.selected_team_id,
                manifest_record=manifest,
                metadata_records=(bundle.metadata if bundle is not None else None),
            ):
                return None

            promotion_id = str(manifest.payload.get("promotion_id") or "").strip()
            if (
                not promotion_id
                or promotion_id != expected_generation_id
                or manifest.payload.get("selected_team_id")
                != runtime.selected_team_id
            ):
                return None

            if bundle is None:
                record = self._persistence.get_reusable_artifact(payload_key)
            if record is None:
                return None
            if surface == ANNUAL_FORECAST_SURFACE and (record.key != payload_key or not record.reusable):
                return None
            wrapper = dict(record.payload)
            if (
                wrapper.get("league_id") != served_league_id
                or wrapper.get("league_state_id") != served_state_id
                or wrapper.get("promotion_id") != promotion_id
                or wrapper.get("surface") != surface
                or wrapper.get("selected_team_id") != runtime.selected_team_id
            ):
                return None
            raw = wrapper.get("payload")
            expected = next(
                (
                    item
                    for item in (manifest.payload.get("surface_hashes") or ())
                    if isinstance(item, Mapping) and item.get("surface") == surface
                ),
                None,
            )
            if not isinstance(raw, Mapping):
                return None
            if surface == ANNUAL_FORECAST_SURFACE and (
                not manifest.payload.get("annual_forecast_fingerprint")
                or raw.get("forecast_fingerprint") != manifest.payload.get("annual_forecast_fingerprint")
                or raw.get("current_input_fingerprint") != manifest.payload.get("annual_current_input_fingerprint")
                or raw.get("career_storage_fingerprint") != manifest.payload.get("annual_career_storage_fingerprint")
                or not manifest.payload.get("career_input_fingerprint")
                or raw.get("career_input_fingerprint") != manifest.payload.get("career_input_fingerprint")
            ):
                return None
            if (
                expected is None
                or wrapper.get("payload_hash") != expected.get("payload_hash")
                or int(wrapper.get("payload_size_bytes") or -1)
                != int(expected.get("payload_size_bytes") or -2)
                or canonical_fingerprint(_json_round_trip(raw))
                != expected.get("payload_hash")
            ):
                return None

            payload = _json_round_trip(raw)
            payload["league_id"] = served_league_id
            payload["publication_generation_id"] = promotion_id
            if mode == "published":
                payload = reproject_published_intrinsic(payload, current.league.rules)
                payload["intelligence_freshness"] = {
                    "status": "current",
                    "stale": False,
                    "target_state_id": current.state_id,
                    "target_league_id": current.league.league_id,
                    "target_as_of": current.as_of.isoformat(),
                    "served_state_id": served_state_id,
                    "served_league_id": served_league_id,
                    "served_as_of": served_as_of.isoformat(),
                    "publication_generation_id": promotion_id,
                    "presentation_contract": PRESENTATION_MODEL_VERSION,
                }
                payload["presentation_continuity"] = {
                    "mode": "published",
                    "target_league_id": current.league.league_id,
                    "served_league_id": served_league_id,
                    "target_league_state_id": current.state_id,
                    "served_league_state_id": served_state_id,
                    "served_as_of": served_as_of.isoformat(),
                    "promotion_id": promotion_id,
                    "publication_generation_id": promotion_id,
                }
                return payload

            payload["intelligence_freshness"] = {
                "status": "stale_last_good",
                "stale": True,
                "target_state_id": current.state_id,
                "target_league_id": current.league.league_id,
                "target_as_of": current.as_of.isoformat(),
                "served_state_id": served_state_id,
                "served_league_id": served_league_id,
                "served_as_of": served_as_of.isoformat(),
                "publication_generation_id": promotion_id,
                "message": (
                    "Canonical State is current. This view remains available from the "
                    "last-good governed presentation while exact-State intelligence rebuilds."
                ),
                "presentation_contract": PRESENTATION_MODEL_VERSION,
            }
            payload["presentation_continuity"] = {
                "mode": "stale_last_good",
                "target_league_id": current.league.league_id,
                "served_league_id": served_league_id,
                "target_league_state_id": current.state_id,
                "served_league_state_id": served_state_id,
                "served_as_of": served_as_of.isoformat(),
                "promotion_id": promotion_id,
                "publication_generation_id": promotion_id,
            }
            return payload

        # Prefer an exact proven current publication. If its manifest/surface cannot
        # be proven, keep every eligible surface on the same proven served generation.
        # Never use an invalid current presentation identity as permission to compose
        # derived fields from an incomplete replacement runtime.
        for (
            mode,
            served_league_id,
            served_state_id,
            served_as_of,
            expected_generation_id,
        ) in candidates:
            payload = load_candidate(
                mode=mode,
                served_league_id=served_league_id,
                served_state_id=served_state_id,
                served_as_of=served_as_of,
                expected_generation_id=expected_generation_id,
            )
            if payload is not None:
                return payload
        return None
