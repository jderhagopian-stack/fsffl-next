from __future__ import annotations

from concurrent.futures import Future

import hashlib
import json
import logging
from time import perf_counter
from threading import RLock
from typing import Any, Callable

from fsffl.persistence.contracts import ArtifactKey, PersistenceStore, ReusableArtifactRecord, utc_now
from fsffl.memory_attribution import sample_rss_phase

from fsffl.forecast.future_contract import CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE, FutureForecastContract
from fsffl.forecast.i1_current_facts import CurrentI1FactsArtifact
from fsffl.forecast.models import ForecastHorizon, ForecastMetric, ForecastObservation
from fsffl.state.models import LeagueState, Position
from fsffl.value.live_intrinsic_calendar import (
    build_live_calendar_shapley_estimates,
    compose_live_intrinsic_calendar_from_forecast_contract,
)
from fsffl.value.private_beta_activation_data import (
    ACTIVATION_BUNDLE_SHA256,
    ACTIVATION_WORKFLOW_RUN_ID,
    activation_artifact_text,
)
from fsffl.value.shapley_intrinsic import (
    FROZEN_INTRINSIC_DISCOUNT,
    FROZEN_SHAPLEY_PERMUTATIONS,
    FROZEN_SHAPLEY_SEED,
    SHAPLEY_INTRINSIC_MODEL_VERSION,
)
from fsffl.value.shapley_intrinsic_contract import (
    SHAPLEY_INTRINSIC_CONTRACT_VERSION,
    CompletedSourceFactProvenance,
    ShapleyIntrinsicContract,
    build_shapley_intrinsic_contract,
    build_unavailable_shapley_intrinsic_contract,
)

from .qualified_y23_authority import SelectedAnnualForecast
from .resource_coordinator import release_unused_process_memory
from .runtime import LiveForecastEvidence, UserRuntimeContext

_SUPPORTED_POSITIONS = {Position.QB, Position.RB, Position.WR, Position.TE}
SHAPLEY_INTRINSIC_ARTIFACT_KIND = "shapley_intrinsic_contract"
SHAPLEY_INTRINSIC_SCOPE_KIND = "league_intrinsic_inputs"

YearOneAuthorityLoader = Callable[[LeagueState], LiveForecastEvidence]
FutureForecastBuilder = Callable[..., FutureForecastContract]
FutureForecastInputFingerprintResolver = Callable[..., str]
_logger = logging.getLogger("fsffl.product.performance")


def _json_artifact(name: str) -> dict[str, object]:
    raw = json.loads(activation_artifact_text(name))
    if not isinstance(raw, dict):
        raise ValueError(f"private-beta activation artifact must be a JSON object: {name}")
    return raw


# The legacy activation bundle remains metadata/coverage evidence only. It is not
# a Future Forecast producer.
_FACTS = CurrentI1FactsArtifact.from_dict(_json_artifact("current_i1_facts_2026.json"))
_REPORT = _json_artifact("private_beta_activation_build_report.json")
if _REPORT.get("status") != "PASS" or _REPORT.get("model_changes") is not False:
    raise ValueError("embedded private-beta activation bundle is not a governed PASS artifact")


def _year_one_forecasts(evidence: LiveForecastEvidence | None) -> tuple[ForecastObservation, ...]:
    if evidence is None:
        return ()
    return tuple(
        observation
        for observation in evidence.league_scored_forecasts
        if observation.metric == ForecastMetric.FANTASY_POINTS
        and observation.horizon == ForecastHorizon.SEASON
        and observation.position in _SUPPORTED_POSITIONS
    )


def qualified_year_one_evidence(context: UserRuntimeContext) -> LiveForecastEvidence:
    """Use the scored preseason rows already held by the same-State publication.

    Re-scoring the raw baseline would ask Sleeper for today's rolling fumbles
    supplement. It can no longer supply a prior week's exact coordinate.
    The admission receipt separately checks every consumed observation.
    """
    state, evidence = context.league_state, context.forecast_evidence
    if (state is None or evidence is None or evidence.evidence_basis != "preseason_baseline"
            or evidence.simulation_source_state_id != state.state_id):
        raise ValueError("Annual expansion needs the saved same-State preseason evidence")
    supplement_state = getattr(evidence.runtime_result, "fumbles_lost_supplement_league_state_id", None)
    if supplement_state is not None and supplement_state != state.state_id:
        raise ValueError("Saved preseason scoring supplement belongs to a different State")
    _preseason_source_ids(evidence)
    return evidence


def _preseason_source_ids(year_one_evidence: LiveForecastEvidence) -> tuple[str, ...]:
    source_ids = tuple(sorted(set(year_one_evidence.successful_source_ids)))
    if len(source_ids) < 2:
        raise ValueError(
            "preserved preseason Year-1 authority requires at least two independent source ids"
        )
    coverage = getattr(year_one_evidence.runtime_result, "coverage", None)
    if coverage is None:
        raise ValueError("preserved preseason Year-1 authority lacks source-coverage lineage")
    independent = tuple(sorted(set(coverage.independent_source_ids)))
    if independent != source_ids:
        raise ValueError(
            "preserved preseason Year-1 source ids do not match governed independent-source coverage"
        )
    if int(coverage.minimum_independent_sources) < 2:
        raise ValueError("preserved preseason Year-1 coverage weakens the two-source authority")
    if not year_one_evidence.raw_forecasts:
        raise ValueError("preserved preseason Year-1 authority has no frozen raw stat ensemble")
    return source_ids


def _provenance(
    year_one_evidence: LiveForecastEvidence,
    future_contract: FutureForecastContract,
) -> CompletedSourceFactProvenance:
    coverage = _FACTS.metadata.get("coverage_policy", {})
    fact_coverage: dict[str, bool | float | int | str | None] = {}
    if isinstance(coverage, dict):
        fact_coverage.update(
            {
                str(key): value
                for key, value in coverage.items()
                if isinstance(value, (bool, float, int, str)) or value is None
            }
        )
    source_ids = _preseason_source_ids(year_one_evidence)
    fact_coverage.update(
        {
            "rights_classification": str(
                _FACTS.metadata.get("rights_classification", "unclassified")
            ),
            "activation_bundle_sha256": ACTIVATION_BUNDLE_SHA256,
            "activation_workflow_run_id": ACTIVATION_WORKFLOW_RUN_ID,
            "future_forecast_contract_version": future_contract.contract_version,
            "future_forecast_scoring_coordinate": future_contract.scoring_coordinate,
            "year1_forecast_evidence_basis": year_one_evidence.evidence_basis,
            "year1_forecast_evaluation_as_of": (
                year_one_evidence.runtime_result.evaluation_as_of.isoformat()
            ),
            "year1_forecast_runtime_model_version": year_one_evidence.runtime_result.model_version,
            "year1_forecast_source_ids": ",".join(source_ids),
            "year1_forecast_source_count": len(source_ids),
        }
    )
    fact_coverage.update(future_contract.provenance)
    return CompletedSourceFactProvenance(
        source_version=future_contract.forecast_model_version,
        schema_version=future_contract.contract_version,
        providers=source_ids,
        fact_family_coverage=fact_coverage,
    )

def _legacy_provenance_gaps() -> tuple[str, ...]:
    """Optional activation-bundle coverage gaps retained for diagnostics only."""

    coverage = _FACTS.metadata.get("coverage_policy", {})
    if not isinstance(coverage, dict):
        return ("completed_source_coverage_metadata",)
    families = (
        ("roster_continuity", "roster_continuity"),
        ("injury_practice", "injury_practice"),
        ("participation_snaps", "participation_snaps"),
        ("role_opportunity", "role_opportunity"),
    )
    return tuple(sorted(name for key, name in families if coverage.get(key) is not True))


def _intrinsic_rules_payload(league_state: LeagueState) -> dict[str, object]:
    """Only league-rule inputs consumed by vNext scoring + Shapley economics."""

    rules = league_state.league.rules
    return {
        "team_count": rules.team_count,
        "lineup": [
            {"slot": item.slot.value, "count": item.count}
            for item in rules.lineup
        ],
        "scoring": [
            {"stat": item.stat, "points": item.points}
            for item in rules.scoring
        ],
    }


def _year_one_intrinsic_semantic_payload(
    year_one: tuple[ForecastObservation, ...],
) -> list[dict[str, object]]:
    """Return only Year-1 semantics that can change frozen Intrinsic math.

    Point-in-time timestamps, retrieval/effective provenance and distribution
    spread remain on the source artifacts for audit. The current Intrinsic
    adapter consumes only the season fantasy-point mean plus subject/position
    identity; stable source/model identifiers are retained as authority identity.
    """

    return [
        {
            "player_id": item.player_id,
            "position": item.position.value,
            "metric": item.metric.value,
            "horizon": item.horizon.value,
            "mean": float(item.distribution.mean),
            "source": item.source,
            "model_version": item.model_version,
        }
        for item in sorted(
            year_one,
            key=lambda observation: (
                observation.player_id,
                observation.position.value,
            ),
        )
    ]


def _future_intrinsic_semantic_payload(
    future_contract: FutureForecastContract,
) -> dict[str, object]:
    """Return the Future Forecast semantics consumed by the Shapley adapter.

    Contract/Forecast model/source identities are authority inputs. Volatile
    provenance dictionaries, evidence-path labels, retrieval/evaluation metadata,
    and unused distribution fields are audit/presentation metadata and therefore
    intentionally excluded from compatibility identity.
    """

    return {
        "contract_version": future_contract.contract_version,
        "evaluation_season": future_contract.evaluation_season,
        "scoring_coordinate": future_contract.scoring_coordinate,
        "forecast_model_version": future_contract.forecast_model_version,
        "forecast_source": future_contract.forecast_source,
        "forecasts": [
            {
                "player_id": row.player_id,
                "position": row.position.value,
                "year_index": row.year_index,
                "target_season": row.target_season,
                "central_expectation": float(row.central_expectation),
                "scoring_coordinate": row.scoring_coordinate,
                "model_version": row.model_version,
                "source": row.source,
                "uncertainty_kind": row.uncertainty_kind.value,
                "scenarios": [
                    {
                        "scenario_id": scenario.scenario_id,
                        "probability": float(scenario.probability),
                        "fantasy_points": float(scenario.fantasy_points),
                    }
                    for scenario in sorted(
                        row.scenarios,
                        key=lambda item: item.scenario_id,
                    )
                ],
            }
            for row in sorted(
                future_contract.forecasts,
                key=lambda item: (item.player_id, item.year_index),
            )
        ],
    }


def intrinsic_input_fingerprint(
    context: UserRuntimeContext,
    year_one: tuple[ForecastObservation, ...],
    future_contract: FutureForecastContract,
    source_ids: tuple[str, ...],
    *,
    year_one_evidence: LiveForecastEvidence,
    owned_annual_fingerprint: str | None = None,
) -> str:
    """Fingerprint semantic/numerical inputs consumed by production Intrinsic.

    PIT timestamps and provenance remain attached to Forecast/Intrinsic artifacts
    for audit, but do not invalidate a mathematically identical Shapley contract.
    """

    assert context.league_state is not None
    payload = {
        "evaluation_season": context.league_state.league.season,
        "league_rules": _intrinsic_rules_payload(context.league_state),
        "year_one": _year_one_intrinsic_semantic_payload(year_one),
        "year_one_authority": {
            "evidence_basis": year_one_evidence.evidence_basis,
            "source_ids": tuple(sorted(set(source_ids))),
            "runtime_model_version": year_one_evidence.runtime_result.model_version,
        },
        "future_forecast_contract": _future_intrinsic_semantic_payload(
            future_contract
        ),
        "intrinsic_contract": {
            "contract_version": SHAPLEY_INTRINSIC_CONTRACT_VERSION,
            "model_version": SHAPLEY_INTRINSIC_MODEL_VERSION,
            "discount": FROZEN_INTRINSIC_DISCOUNT,
            "permutations": FROZEN_SHAPLEY_PERMUTATIONS,
            "seed": FROZEN_SHAPLEY_SEED,
        },
    }
    # A native distribution can change while the central expectation and
    # displayed contract remain the same. Bind the Forecast owner's support
    # identity without copying the entire distribution into a hash payload.
    if owned_annual_fingerprint is not None:
        if not owned_annual_fingerprint.strip():
            raise ValueError("Owned annual Forecast fingerprint is blank")
        payload["owned_annual_fingerprint"] = owned_annual_fingerprint
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class PrivateBetaShapleyContractLoader:
    """Compose governed Year 1 -> versioned future Forecast -> frozen Shapley.

    The concrete Future Forecast provider is injected by hosted composition.
    This downstream loader consumes only the model-neutral Forecast contract and
    never imports model-specific production internals.
    """

    def __init__(
        self,
        *,
        year_one_loader: YearOneAuthorityLoader | None = None,
        persistence_store: PersistenceStore | None = None,
        future_forecast_builder: FutureForecastBuilder | None = None,
        future_forecast_model_version: str = "future-forecast-provider:unconfigured",
        future_missing_fact_family: str = "future_forecast_coordinate",
        future_forecast_input_fingerprint_resolver: (
            FutureForecastInputFingerprintResolver | None
        ) = None,
        selected_annual_forecast_reader: (
            Callable[[UserRuntimeContext], SelectedAnnualForecast | None] | None
        ) = None,
        reference_player_ids_loader: Callable[[], frozenset[str]] | None = None,
    ) -> None:
        self._lock = RLock()
        self._year_one_loader = year_one_loader
        self._persistence_store = persistence_store
        self._future_forecast_builder = future_forecast_builder
        self._future_forecast_model_version = str(future_forecast_model_version)
        self._future_missing_fact_family = str(future_missing_fact_family)
        self._future_forecast_input_fingerprint_resolver = (
            future_forecast_input_fingerprint_resolver
        )
        # This reader may only expose a previously selected owned snapshot.
        # It must never hydrate native support or access providers on request.
        self._selected_annual_forecast_reader = selected_annual_forecast_reader
        self._reference_player_ids_loader = reference_player_ids_loader
        self._future_contract_lock = RLock()
        self._future_contract_cache_key: str | None = None
        self._future_contract_cache: FutureForecastContract | None = None
        self._cached_key: str | None = None
        self._cached_contract: ShapleyIntrinsicContract | None = None
        self._cached_user_id: str | None = None
        self._user_cache_epochs: dict[str, int] = {}
        self._compatibility_lock = RLock()
        self._compatibility_workspace_lock = RLock()
        self._compatibility_pending = None

    @property
    def forecast_model_version(self) -> str:
        """Forecast coordinate used by background lifecycle coalescing."""

        return self._future_forecast_model_version

    def _artifact_key(
        self,
        context: UserRuntimeContext,
        *,
        input_fingerprint: str,
        forecast_model_version: str,
    ) -> ArtifactKey:
        assert context.league_state is not None
        return ArtifactKey(
            artifact_kind=SHAPLEY_INTRINSIC_ARTIFACT_KIND,
            scope_kind=SHAPLEY_INTRINSIC_SCOPE_KIND,
            scope_id=context.league_state.league.league_id,
            input_fingerprint=input_fingerprint,
            model_version=(
                f"{SHAPLEY_INTRINSIC_CONTRACT_VERSION}"
                f"|forecast={forecast_model_version}"
            ),
        )

    def _restore_persisted(
        self,
        context: UserRuntimeContext,
        *,
        input_fingerprint: str,
        forecast_model_version: str,
    ) -> ShapleyIntrinsicContract | None:
        if self._persistence_store is None:
            return None
        record = self._persistence_store.get_reusable_artifact(
            self._artifact_key(
                context,
                input_fingerprint=input_fingerprint,
                forecast_model_version=forecast_model_version,
            )
        )
        if record is None:
            return None
        try:
            contract = ShapleyIntrinsicContract.model_validate(dict(record.payload))
        except (TypeError, ValueError):
            return None
        if contract.contract_version != SHAPLEY_INTRINSIC_CONTRACT_VERSION:
            return None
        if contract.forecast_model_version != forecast_model_version:
            return None
        return contract

    def _persist(
        self,
        context: UserRuntimeContext,
        *,
        input_fingerprint: str,
        forecast_model_version: str,
        contract: ShapleyIntrinsicContract,
    ) -> None:
        if self._persistence_store is None:
            return
        self._persistence_store.put_artifact(
            ReusableArtifactRecord(
                key=self._artifact_key(
                    context,
                    input_fingerprint=input_fingerprint,
                    forecast_model_version=forecast_model_version,
                ),
                payload=contract.model_dump(mode="json"),
                computed_at=utc_now(),
            )
        )

    def _resolve_future_contract(
        self,
        *,
        league_state: LeagueState,
        raw_forecasts: tuple[ForecastObservation, ...],
        year_one: tuple[ForecastObservation, ...],
    ) -> FutureForecastContract:
        """Materialize Future Forecast once per provider-owned semantic identity."""

        if self._future_forecast_builder is None:
            raise ValueError("Future Forecast provider is not configured")

        cache_key: str | None = None
        resolver = self._future_forecast_input_fingerprint_resolver
        if resolver is not None:
            cache_key = str(
                resolver(
                    league_state=league_state,
                    raw_forecasts=raw_forecasts,
                    league_year_one=year_one,
                )
            ).strip()
            if not cache_key:
                raise ValueError("Future Forecast semantic input fingerprint is blank")

        phase_started = perf_counter()
        with self._future_contract_lock:
            if (
                cache_key is not None
                and cache_key == self._future_contract_cache_key
                and self._future_contract_cache is not None
            ):
                contract = self._future_contract_cache
                _logger.info(
                    "FSFFL Intrinsic phase future-contract forecast=%s players=%s "
                    "elapsed=%.3fs cache_hit=true",
                    contract.forecast_model_version,
                    len(contract.player_ids),
                    perf_counter() - phase_started,
                )
                return contract

            contract = self._future_forecast_builder(
                league_state=league_state,
                raw_forecasts=raw_forecasts,
                league_year_one=year_one,
            )
            if not isinstance(contract, FutureForecastContract):
                raise ValueError(
                    "Future Forecast provider must return FutureForecastContract"
                )
            if cache_key is not None:
                self._future_contract_cache_key = cache_key
                self._future_contract_cache = contract

        _logger.info(
            "FSFFL Intrinsic phase future-contract forecast=%s players=%s "
            "elapsed=%.3fs cache_hit=false",
            contract.forecast_model_version,
            len(contract.player_ids),
            perf_counter() - phase_started,
        )
        return contract


    def selected_annual_forecast(self, context: UserRuntimeContext) -> SelectedAnnualForecast | None:
        """Read the same pinned Forecast snapshot for both valuation cohorts."""
        reader = self._selected_annual_forecast_reader
        return reader(context) if reader is not None else None

    def _year_one_evidence(self, context):
        if getattr(self.selected_annual_forecast(context), "coverage_inputs", None) is not None:
            return qualified_year_one_evidence(context)
        return self._year_one_loader(context.league_state)

    def _governed_year_one_rows(self, context, evidence):
        preserved = _year_one_forecasts(evidence)
        selected = self.selected_annual_forecast(context)
        if selected is None:
            return preserved
        known = {row.player_id for row in preserved}
        return preserved + tuple(row for row in selected.approved_expanded_year_one
                                 if row.player_id not in known)

    def _annual_value_inputs(self, context, evidence, year_one):
        selection = self.selected_annual_forecast(context)
        if selection is None:
            return self._resolve_future_contract(
                league_state=context.league_state, raw_forecasts=evidence.raw_forecasts,
                year_one=year_one,
            ), None, None
        if (selection.contract.evaluation_season != context.league_state.league.season
                or selection.contract.scoring_coordinate != CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE):
            raise ValueError("Owned annual Forecast is outside the valuation coordinate")
        reference_ids = frozenset(row.player_id for row in year_one)
        if self._reference_player_ids_loader is not None:
            eligible_ids = self._reference_player_ids_loader() | frozenset(
                row.player_id for row in selection.approved_expanded_year_one
            )
            reference_ids &= eligible_ids
        scoped = selection.for_valuation(reference_ids)
        return scoped.contract, scoped.native_support, scoped.fingerprint

    def _compatibility_identity(
        self,
        context: UserRuntimeContext,
    ) -> tuple[str, str]:
        """Share concurrent exact-input reads, without caching source freshness.

        Product readers often arrive together. Replaying the preserved authority
        separately for each reader overlaps full scoring/JSON graphs with Career.
        Share only an in-flight result for the same immutable inputs and epoch;
        the next non-overlapping call still rechecks the producer's authority.
        """
        with self._lock:
            epoch = self._user_cache_epochs.get(context.user_id, 0)
        with self._compatibility_lock:
            pending = self._compatibility_pending
            if (pending is not None
                    and pending[0] == context.user_id and pending[1] == epoch
                    and pending[2] is context.league_state
                    and pending[3] is context.forecast_evidence
                    and pending[4] == context.career_fingerprint_evaluation_as_of
                    and (self._selected_annual_forecast_reader is None or pending[6] is context)):
                future = pending[5]
                owner = False
            else:
                future = Future()
                pending = (context.user_id, epoch, context.league_state,
                           context.forecast_evidence,
                           context.career_fingerprint_evaluation_as_of, future, context)
                self._compatibility_pending = pending
                owner = True
        if not owner:
            return future.result()
        try:
            # Different immutable contexts must recheck independently, but their
            # scoring/JSON workspaces must not overlap on the small web instance.
            with self._compatibility_workspace_lock:
                try:
                    with sample_rss_phase("intrinsic.compatibility_identity"):
                        result = self._resolve_compatibility_identity(context)
                finally:
                    # The resolver frame is gone; release its transient arenas
                    # before admitting the next reader. No authority cache changes.
                    release_unused_process_memory(label="intrinsic-compatibility-read")
            future.set_result(result)
            return result
        except BaseException as exc:
            future.set_exception(exc)
            raise
        finally:
            with self._compatibility_lock:
                if self._compatibility_pending is pending:
                    self._compatibility_pending = None

    def _resolve_compatibility_identity(
        self,
        context: UserRuntimeContext,
    ) -> tuple[str, str]:
        """Resolve semantic compatibility fingerprint plus actual Forecast model id."""

        league_state = context.league_state
        if league_state is None:
            raise ValueError("Shapley Intrinsic requires canonical league state")
        if self._future_forecast_builder is None or self._year_one_loader is None:
            unavailable = {
                "league_id": league_state.league.league_id,
                "season": league_state.league.season,
                "rules": _intrinsic_rules_payload(league_state),
                "forecast_model_version": self._future_forecast_model_version,
                "configured": False,
            }
            encoded = json.dumps(
                unavailable,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            return (
                hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
                self._future_forecast_model_version,
            )

        try:
            evidence = self._year_one_evidence(context)
            if evidence.evidence_basis != "preseason_baseline":
                raise ValueError(
                    "Frozen Year-1 Intrinsic compatibility requires preseason_baseline evidence"
                )
            year_one = self._governed_year_one_rows(context, evidence)
            if not year_one:
                raise ValueError("Preserved preseason Year-1 Forecast evidence is empty")
            source_ids = _preseason_source_ids(evidence)
            future_contract, _, annual_identity = self._annual_value_inputs(context, evidence, year_one)
            h3_player_ids = set(future_contract.player_ids)
            h3_year_one = tuple(
                item for item in year_one if item.player_id in h3_player_ids
            )
            if len(h3_year_one) != len(h3_player_ids):
                raise ValueError(
                    "Governed H3 subjects are missing preserved Year-1 Forecast evidence"
                )
            fingerprint = intrinsic_input_fingerprint(
                context,
                h3_year_one,
                future_contract,
                source_ids,
                year_one_evidence=evidence,
                owned_annual_fingerprint=annual_identity,
            )
            return fingerprint, future_contract.forecast_model_version
        except Exception as exc:
            # Lifecycle coalescing must remain fail-closed without turning a
            # required-input problem into a pre-background HTTP exception.
            unavailable = {
                "league_id": league_state.league.league_id,
                "season": league_state.league.season,
                "rules": _intrinsic_rules_payload(league_state),
                "forecast_model_version": self._future_forecast_model_version,
                "availability_error": f"{type(exc).__name__}:{exc}",
            }
            encoded = json.dumps(
                unavailable,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            return (
                hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
                self._future_forecast_model_version,
            )

    def intrinsic_input_fingerprint(self, context: UserRuntimeContext) -> str:
        """Resolve the dependency-scoped compatibility identity without Shapley."""

        return self._compatibility_identity(context)[0]

    def restore_compatible(
        self,
        context: UserRuntimeContext,
    ) -> ShapleyIntrinsicContract | None:
        """Restore an already-built dependency-compatible Intrinsic contract.

        The future Forecast contract is resolved to identify semantic/model
        compatibility, but the expensive Shapley calculation is never run.
        """

        if context.league_state is None:
            return None
        with self._lock:
            expected_epoch = self._user_cache_epochs.get(context.user_id, 0)
        fingerprint, forecast_model_version = self._compatibility_identity(context)
        contract = self._restore_persisted(
            context,
            input_fingerprint=fingerprint,
            forecast_model_version=forecast_model_version,
        )
        if contract is None:
            return None
        with self._lock:
            if self._user_cache_epochs.get(context.user_id, 0) != expected_epoch:
                return None
            self._cached_key = fingerprint
            self._cached_contract = contract
            self._cached_user_id = context.user_id
        return contract


    def release_future_forecast_cache(self) -> None:
        """Release the single derivable forecast graph after Career consumes it."""
        with self._future_contract_lock:
            self._future_contract_cache = None
            self._future_contract_cache_key = None

    def clear_user_cache(self, user_id: str) -> int:
        """Release only this user's process-local contract copy."""

        with self._lock:
            self._user_cache_epochs[user_id] = (
                self._user_cache_epochs.get(user_id, 0) + 1
            )
            if self._cached_user_id != user_id or self._cached_contract is None:
                return 0
            self._cached_key = None
            self._cached_contract = None
            self._cached_user_id = None
            return 1

    def __call__(self, context: UserRuntimeContext) -> ShapleyIntrinsicContract:
        league_state = context.league_state
        if league_state is None:
            raise ValueError("Shapley Intrinsic requires canonical league state")
        if self._future_forecast_builder is None:
            return build_unavailable_shapley_intrinsic_contract(
                evaluation_season=league_state.league.season,
                reason=(
                    "A governed Future Forecast provider is not configured for "
                    "the product runtime."
                ),
                missing_required_fact_families=(self._future_missing_fact_family,),
                forecast_model_version=self._future_forecast_model_version,
            )
        if self._year_one_loader is None:
            return build_unavailable_shapley_intrinsic_contract(
                evaluation_season=league_state.league.season,
                reason="Preserved preseason Year-1 authority loader is not configured.",
                missing_required_fact_families=("preseason_year1_forecast",),
                forecast_model_version=self._future_forecast_model_version,
            )
        try:
            evidence = self._year_one_evidence(context)
        except Exception as exc:
            return build_unavailable_shapley_intrinsic_contract(
                evaluation_season=league_state.league.season,
                reason=(
                    "Preserved preseason Year-1 authority is unavailable: "
                    f"{type(exc).__name__}: {exc}"
                ),
                missing_required_fact_families=("preseason_year1_forecast",),
                forecast_model_version=self._future_forecast_model_version,
            )
        if evidence.evidence_basis != "preseason_baseline":
            return build_unavailable_shapley_intrinsic_contract(
                evaluation_season=league_state.league.season,
                reason=(
                    "Frozen Year-1 Intrinsic requires preseason_baseline evidence; "
                    f"received {evidence.evidence_basis}."
                ),
                missing_required_fact_families=("preseason_year1_forecast",),
                forecast_model_version=self._future_forecast_model_version,
            )
        year_one = self._governed_year_one_rows(context, evidence)
        if not year_one:
            return build_unavailable_shapley_intrinsic_contract(
                evaluation_season=league_state.league.season,
                reason="Preserved preseason Year-1 Forecast evidence is empty.",
                missing_required_fact_families=("preseason_year1_forecast",),
                forecast_model_version=self._future_forecast_model_version,
            )

        try:
            source_ids = _preseason_source_ids(evidence)
        except ValueError as exc:
            return build_unavailable_shapley_intrinsic_contract(
                evaluation_season=league_state.league.season,
                reason=f"Preserved preseason Year-1 source lineage unavailable: {exc}",
                missing_required_fact_families=("preseason_year1_source_lineage",),
                forecast_model_version=self._future_forecast_model_version,
            )

        try:
            future_contract, native, annual_identity = self._annual_value_inputs(context, evidence, year_one)
        except ValueError as exc:
            return build_unavailable_shapley_intrinsic_contract(
                evaluation_season=league_state.league.season,
                reason=f"Authoritative future Forecast contract unavailable: {exc}",
                # Preserve the configured missing-evidence classification. The
                # stable Forecast contract is the transport boundary; provider
                # implementation details never escape this loader.
                missing_required_fact_families=(self._future_missing_fact_family,),
                forecast_model_version=self._future_forecast_model_version,
            )

        h3_player_ids = set(future_contract.player_ids)
        h3_year_one = tuple(
            item for item in year_one if item.player_id in h3_player_ids
        )
        if len(h3_year_one) != len(h3_player_ids):
            missing_year_one = sorted(
                h3_player_ids - {item.player_id for item in h3_year_one}
            )
            return build_unavailable_shapley_intrinsic_contract(
                evaluation_season=league_state.league.season,
                reason=(
                    "Governed H3 subjects are missing preserved Year-1 Forecast evidence: "
                    f"{missing_year_one}"
                ),
                missing_required_fact_families=("preseason_year1_forecast",),
                forecast_model_version=future_contract.forecast_model_version,
            )

        key = intrinsic_input_fingerprint(
            context,
            h3_year_one,
            future_contract,
            source_ids,
            year_one_evidence=evidence,
            owned_annual_fingerprint=annual_identity,
        )
        with self._lock:
            if (
                key == self._cached_key
                and self._cached_contract is not None
                and self._cached_user_id == context.user_id
            ):
                return self._cached_contract

            persisted = self._restore_persisted(
                context,
                input_fingerprint=key,
                forecast_model_version=future_contract.forecast_model_version,
            )
            if persisted is not None:
                self._cached_key = key
                self._cached_contract = persisted
                self._cached_user_id = context.user_id
                return persisted

            # Hold the loader lock through the expensive build. The HTTP layer runs
            # this work in a server-side background coordinator, so concurrent
            # browser requests never duplicate the same cold Shapley calculation.
            try:
                phase_started = perf_counter()
                calendar = compose_live_intrinsic_calendar_from_forecast_contract(
                    live_year_one_forecasts=h3_year_one,
                    future_contract=future_contract,
                    owned_native_support=native,
                )
                _logger.info(
                    "FSFFL Intrinsic phase value-adapter forecast=%s players=%s elapsed=%.3fs",
                    future_contract.forecast_model_version,
                    calendar.player_count,
                    perf_counter() - phase_started,
                )
            except ValueError as exc:
                return build_unavailable_shapley_intrinsic_contract(
                    evaluation_season=league_state.league.season,
                    reason=f"Future Forecast contract is not consumable by current Value: {exc}",
                    missing_required_fact_families=("future_forecast_value_adapter",),
                    forecast_model_version=future_contract.forecast_model_version,
                )
            phase_started = perf_counter()
            result = build_live_calendar_shapley_estimates(
                calendar,
                rules=league_state.league.rules,
            )
            _logger.info(
                "FSFFL Intrinsic phase shapley forecast=%s players=%s permutations=%s elapsed=%.3fs",
                future_contract.forecast_model_version,
                calendar.player_count,
                result.permutations,
                perf_counter() - phase_started,
            )
            contract = build_shapley_intrinsic_contract(
                result,
                completed_source_provenance=_provenance(evidence, future_contract),
                # Legacy activation coverage flags remain visible in completed-source
                # provenance but are not required inputs to the authorized vNext path.
                missing_required_fact_families=(),
                forecast_model_version=future_contract.forecast_model_version,
            )
            self._persist(
                context,
                input_fingerprint=key,
                forecast_model_version=future_contract.forecast_model_version,
                contract=contract,
            )
            self._cached_key = key
            self._cached_contract = contract
            self._cached_user_id = context.user_id
            return contract
