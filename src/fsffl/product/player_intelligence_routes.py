from __future__ import annotations

from .intrinsic_presentation import intrinsic_magnitude_coordinate
from fsffl.analytics.dynasty_position_room import build_three_year_intrinsic_player_values
from .value_lens_evidence import percentile_ranks
from .career_presentation import career_lens_for_publication, career_reference_ids_from_current, career_value_horizons

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
import logging
from threading import RLock

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse

from fsffl.persistence.contracts import PersistenceStore
from fsffl.value.shapley_intrinsic_contract import ShapleyIntrinsicAvailability

from .intrinsic_background import IntrinsicBuildStatus, ShapleyIntrinsicBackgroundCoordinator
from .current_season_reads import present_player_season
from .player_intelligence import (
    PLAYER_INTELLIGENCE_CONTRACT_VERSION,
    HistoricalPlayerSeason,
    PlayerFutureForecastCache,
    PlayerHistoryService,
    build_player_intelligence_overview,
)
from .resource_coordinator import HeavyWorkCoordinator, HeavyWorkMemoryAdmissionError
from .runtime import PrivateBetaRuntimeStore, UserRuntimeContext


INVALID_PLAYER_IDS = {"", "null", "undefined", "none"}
_logger = logging.getLogger("uvicorn.error")


def _validated_player_id(player_id: str) -> str:
    cleaned = str(player_id or "").strip()
    if cleaned.lower() in INVALID_PLAYER_IDS:
        raise HTTPException(
            status_code=404,
            detail="Player Intelligence requires a valid player id",
        )
    return cleaned


class PlayerHistoryCapacityError(RuntimeError):
    """Bounded background history queue is busy; callers may retry later."""


class PlayerHistoryBuildStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CAPACITY_WAIT = "capacity_wait"


@dataclass(frozen=True)
class PlayerHistoryBuildRecord:
    user_id: str
    league_state_id: str
    player_id: str
    status: PlayerHistoryBuildStatus
    created_at: datetime
    updated_at: datetime
    seasons: tuple[HistoricalPlayerSeason, ...] = ()
    error: str | None = None


class PlayerHistoryBackgroundCoordinator:
    """Bound external historical-stat acquisition away from mobile requests."""

    def __init__(
        self,
        service: PlayerHistoryService,
        *,
        max_workers: int = 1,
        max_pending: int = 2,
        max_records: int = 12,
        heavy_work_coordinator: HeavyWorkCoordinator | None = None,
        ownership_validator: Callable[[UserRuntimeContext], bool] | None = None,
    ) -> None:
        if max_pending < 1 or max_records < max_pending:
            raise ValueError("history queue bounds are invalid")
        self._service = service
        self._max_pending = int(max_pending)
        self._max_records = int(max_records)
        self._heavy_work_coordinator = heavy_work_coordinator
        self._ownership_validator = ownership_validator
        self._lock = RLock()
        self._records: dict[tuple[str, str, str], PlayerHistoryBuildRecord] = {}
        self._futures: dict[tuple[str, str, str], Future[None]] = {}
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="fsffl-player-history",
        )

    @staticmethod
    def _key(context: UserRuntimeContext, player_id: str) -> tuple[str, str, str]:
        if context.league_state is None:
            raise ValueError("Player Intelligence history requires canonical league state")
        return context.user_id, context.league_state.state_id, player_id

    def request(
        self,
        context: UserRuntimeContext,
        player_id: str,
    ) -> PlayerHistoryBuildRecord:
        if (
            self._ownership_validator is not None
            and not self._ownership_validator(context)
        ):
            raise PlayerHistoryCapacityError(
                "Player history context changed; retry against the current State."
            )
        key = self._key(context, player_id)
        now = datetime.now(UTC)
        with self._lock:
            if (
                self._ownership_validator is not None
                and not self._ownership_validator(context)
            ):
                raise PlayerHistoryCapacityError(
                    "Player history context changed; retry against the current State."
                )
            existing = self._records.get(key)
            if existing is not None:
                if (existing.status != PlayerHistoryBuildStatus.CAPACITY_WAIT
                        or (now - existing.updated_at).total_seconds() < 2.5):
                    return existing
                # Only admission failures retry, with one bounded/coalesced task
                # after the browser's backoff. Provider/model failures stay terminal.
                self._records.pop(key, None)
            active_count = sum(
                1
                for item in self._records.values()
                if item.status in {
                    PlayerHistoryBuildStatus.QUEUED,
                    PlayerHistoryBuildStatus.RUNNING,
                }
            )
            if active_count >= self._max_pending:
                raise PlayerHistoryCapacityError(
                    "Player history preparation is busy; retry after current work completes."
                )
            if len(self._records) >= self._max_records:
                terminal = sorted(
                    (
                        (record_key, item)
                        for record_key, item in self._records.items()
                        if item.status in {
                            PlayerHistoryBuildStatus.COMPLETED,
                            PlayerHistoryBuildStatus.FAILED,
                            PlayerHistoryBuildStatus.CAPACITY_WAIT,
                        }
                    ),
                    key=lambda pair: pair[1].updated_at,
                )
                while len(self._records) >= self._max_records and terminal:
                    stale_key, _ = terminal.pop(0)
                    self._records.pop(stale_key, None)
            record = PlayerHistoryBuildRecord(
                user_id=key[0],
                league_state_id=key[1],
                player_id=player_id,
                status=PlayerHistoryBuildStatus.QUEUED,
                created_at=now,
                updated_at=now,
            )
            self._records[key] = record
            future = self._executor.submit(self._run, key, context)
            self._futures[key] = future
            return record

    def _run(
        self,
        key: tuple[str, str, str],
        context: UserRuntimeContext,
    ) -> None:
        if not self._update(key, status=PlayerHistoryBuildStatus.RUNNING):
            return

        def build_and_attach_owned() -> None:
            with self._lock:
                if key not in self._records:
                    return
            seasons = self._service.player_history(context, key[2])
            # Attach or discard while still inside the heavy-work claim. If a State
            # transition cleared this key, _update returns False and the local
            # seasons tuple becomes unreachable before replacement heavy work starts.
            self._update(
                key,
                status=PlayerHistoryBuildStatus.COMPLETED,
                seasons=seasons,
            )

        try:
            if self._heavy_work_coordinator is None:
                build_and_attach_owned()
            else:
                with self._heavy_work_coordinator.claim(
                    kind="player_history",
                    key=f"{key[1]}:{key[2]}",
                ):
                    build_and_attach_owned()
        except HeavyWorkMemoryAdmissionError as exc:
            _logger.warning("FSFFL player history waiting for memory admission: %s", exc)
            self._update(key, status=PlayerHistoryBuildStatus.CAPACITY_WAIT, error=str(exc))
        except Exception as exc:
            _logger.exception("FSFFL player history build failed")
            self._update(
                key,
                status=PlayerHistoryBuildStatus.FAILED,
                error=f"{type(exc).__name__}: {exc}",
            )
            return

    def _update(
        self,
        key: tuple[str, str, str],
        *,
        status: PlayerHistoryBuildStatus,
        seasons: tuple[HistoricalPlayerSeason, ...] = (),
        error: str | None = None,
    ) -> bool:
        with self._lock:
            current = self._records.get(key)
            if current is None:
                return False
            self._records[key] = replace(
                current,
                status=status,
                seasons=seasons,
                error=error,
                updated_at=datetime.now(UTC),
            )
            if status in {
                PlayerHistoryBuildStatus.COMPLETED,
                PlayerHistoryBuildStatus.FAILED,
                PlayerHistoryBuildStatus.CAPACITY_WAIT,
            }:
                self._futures.pop(key, None)
            return True

    def clear_user(self, user_id: str) -> int:
        """Release user-scoped PI history result records; durable rows remain reusable."""

        with self._lock:
            keys = [key for key in self._records if key[0] == user_id]
            for key in keys:
                self._records.pop(key, None)
                future = self._futures.pop(key, None)
                if future is not None and not future.done():
                    future.cancel()
            return len(keys)


def install_player_intelligence_routes(
    app: FastAPI,
    *,
    runtime_store: PrivateBetaRuntimeStore,
    require_user,
    intrinsic_coordinator: ShapleyIntrinsicBackgroundCoordinator,
    future_cache: PlayerFutureForecastCache | None = None,
    history_coordinator: PlayerHistoryBackgroundCoordinator | None = None,
    persistence_store: PersistenceStore | None = None,
    heavy_work_coordinator: HeavyWorkCoordinator | None = None,
    career_record_loader=None,
    current_record_loader=None,
    career_publication_validator=None,
    season_comparison_service=None,
) -> None:
    future_forecasts = future_cache or PlayerFutureForecastCache()

    def history_context_owned(context: UserRuntimeContext) -> bool:
        state = context.league_state
        if state is None:
            return False
        if runtime_store.working_generation_active(context.user_id):
            return runtime_store.working_target_state_id(context.user_id) == state.state_id
        current = runtime_store.get(context.user_id)
        return bool(
            current.league_state is not None
            and current.league_state.state_id == state.state_id
        )

    history = history_coordinator or PlayerHistoryBackgroundCoordinator(
        PlayerHistoryService(persistence_store=persistence_store),
        max_workers=1,
        max_pending=2,
        max_records=12,
        heavy_work_coordinator=heavy_work_coordinator,
        ownership_validator=history_context_owned,
    )

    # Acceptance/observability may inspect the exact same bounded coordinator
    # used by the live route. This does not create a second history cache or worker.
    app.state.player_history_coordinator = history

    @app.get("/api/player-intelligence/{player_id}")
    def player_intelligence(
        player_id: str,
        user_id: str = Depends(require_user),
    ):
        player_id = _validated_player_id(player_id)
        runtime = runtime_store.get(user_id)
        if runtime.league_state is None:
            raise HTTPException(
                status_code=409,
                detail="Connect a league before requesting Player Intelligence",
            )
        try:
            intrinsic_record = (current_record_loader(runtime) if current_record_loader is not None
                                else intrinsic_coordinator.current(runtime))
            intrinsic = (
                intrinsic_record.contract
                if (intrinsic_record is not None
                    and intrinsic_record.status == IntrinsicBuildStatus.COMPLETED)
                else None
            )
            payload = build_player_intelligence_overview(
                runtime,
                player_id,
                intrinsic=intrinsic,
                future_cache=future_forecasts,
            )
            payload["season_comparison"] = (
                season_comparison_service.player(runtime, player_id)
                if season_comparison_service is not None
                else {"status": "needs_refresh"}
            )
            payload["forecast"] = present_player_season(payload.get("forecast", {}), payload["season_comparison"])
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        rules = getattr(getattr(runtime.league_state, "league", None), "rules", None)
        value = dict(payload["value"])
        career_record = career_record_loader(runtime) if career_record_loader is not None else None
        if (career_record is not None and career_publication_validator is not None
                and not career_publication_validator(runtime, career_record)):
            career_record = None
        career_summary, career_rows = career_lens_for_publication(
            career_record,
            served_state_id=runtime.league_state.state_id,
            reference_ids=career_reference_ids_from_current(intrinsic_record),
            rules=rules,
        )
        value.update(career_rows.get(player_id, {
            "career_intrinsic_index": None, "raw_career_forward_reference": None,
            "career_status": "unavailable",
        }))
        if career_summary["status"] == "ready" and player_id in career_rows:
            estimate = next(row for row in career_record.contract.estimates if row.player_id == player_id)
            if getattr(estimate, "uncertainty", None) is not None:
                value["career_horizons"] = career_value_horizons(estimate)
        value["career_presentation"] = career_summary
        value["intrinsic_label"] = "3-Year Intrinsic"
        lifecycle_status = intrinsic_record.status if intrinsic_record is not None else None
        released_current = bool(
            lifecycle_status == IntrinsicBuildStatus.COMPLETED
            and intrinsic is None
            and intrinsic_record.contract_ref is not None
        )
        value["intrinsic_lifecycle_status"] = (
            lifecycle_status.value if lifecycle_status is not None else "not_prepared"
        )
        if intrinsic_record is None:
            value["intrinsic_status"] = "refresh_required"
            value["intrinsic_error"] = (
                "Refresh league intelligence to prepare governed 3-Year Intrinsic."
            )
        elif released_current:
            # Preserve the existing client polling states while Career owns the
            # memory lane. The completed lifecycle is not a new running build.
            value["intrinsic_status"] = "running"
            value["intrinsic_build_status"] = "waiting_for_retained_contract"
            value["intrinsic_error"] = (
                "Governed 3-Year Intrinsic is temporarily waiting for model work to finish."
            )
        elif lifecycle_status in {
            IntrinsicBuildStatus.QUEUED,
            IntrinsicBuildStatus.RUNNING,
        }:
            value["intrinsic_status"] = intrinsic_record.status.value
        elif intrinsic_record.status == IntrinsicBuildStatus.FAILED:
            value["intrinsic_status"] = "unavailable"
            value["intrinsic_error"] = (
                intrinsic_record.error
                or "Governed FSFFL Intrinsic background preparation failed."
            )
        elif intrinsic is None:
            value["intrinsic_status"] = "unavailable"
            value["intrinsic_error"] = (
                "Governed FSFFL Intrinsic lifecycle completed without a contract."
            )
        elif (
            intrinsic.status == ShapleyIntrinsicAvailability.UNAVAILABLE
            or not intrinsic.estimates
        ):
            value["intrinsic_status"] = "unavailable"
            value["intrinsic_contract_status"] = intrinsic.status.value
            value["intrinsic_error"] = (
                intrinsic.status_reason
                or "Governed FSFFL Intrinsic contract is explicitly unavailable."
            )
        elif value.get("raw_shapley_marginal_points") is None:
            value["intrinsic_status"] = "unavailable"
            value["intrinsic_contract_status"] = intrinsic.status.value
            value["intrinsic_error"] = (
                "This player is outside the governed H3/Future-I1 subject cohort "
                "or lacks compatible preserved Year-1 evidence."
            )
        else:
            value["intrinsic_status"] = "ready"
            value["intrinsic_contract_status"] = intrinsic.status.value
            value["intrinsic_status_reason"] = intrinsic.status_reason
        magnitude = intrinsic_magnitude_coordinate(rules, "three_year")
        if (magnitude is not None and career_record is not None
                and career_record.status == IntrinsicBuildStatus.COMPLETED
                and career_record.contract is not None):
            accepted = build_three_year_intrinsic_player_values(
                runtime.league_state, career_forward=career_record.contract,
                career_evidence_state_id=career_record.league_state_id,
            )
            raw = {row.player_id: row.raw_intrinsic_value for row in accepted}
            if player_id in raw:
                value.update({
                    "intrinsic_value_index": magnitude.index(raw[player_id]),
                    "three_year_raw_intrinsic_value": raw[player_id],
                    "raw_shapley_marginal_points": raw[player_id],
                    "intrinsic_percentile": percentile_ranks(raw.items())[player_id],
                    "intrinsic_index_overflow": magnitude.overflow(raw[player_id]),
                    "intrinsic_presentation": magnitude.summary(),
                    "intrinsic_status": "ready", "intrinsic_error": None,
                    "three_year_source": "career_current_y1_y3_components",
                })
        payload["value"] = value
        payload["publication_generation_id"] = getattr(
            runtime,
            "publication_generation_id",
            None,
        )
        if released_current or lifecycle_status in {
            IntrinsicBuildStatus.QUEUED,
            IntrinsicBuildStatus.RUNNING,
        }:
            payload["retry_after_ms"] = 1500
        forecast_years = [
            item.get("year_index")
            for item in payload.get("forecast", {}).get("rows", [])
            if item.get("year_index") is not None
        ]
        _logger.info(
            "FSFFL Player Intelligence served state=%s intrinsic=%s lifecycle=%s forecast_years=%s future_error=%s",
            runtime.league_state.state_id,
            value.get("intrinsic_status"),
            value.get("intrinsic_lifecycle_status"),
            forecast_years,
            bool(payload.get("forecast", {}).get("future_error")),
        )
        return payload

    @app.get("/api/player-intelligence/{player_id}/history")
    def player_intelligence_history(
        player_id: str,
        user_id: str = Depends(require_user),
    ):
        player_id = _validated_player_id(player_id)
        runtime = runtime_store.get(user_id)
        if runtime.league_state is None:
            raise HTTPException(
                status_code=409,
                detail="Connect a league before requesting Player Intelligence history",
            )
        try:
            record = history.request(runtime, player_id)
        except PlayerHistoryCapacityError as exc:
            # Capacity is a bounded admission wait, not a terminal availability
            # failure. Keep the response successful so the existing browser
            # loading/polling contract honors retry_after_ms.
            return JSONResponse(
                status_code=200,
                content={
                    "status": "loading",
                    "contract_version": PLAYER_INTELLIGENCE_CONTRACT_VERSION,
                    "league_state_id": runtime.league_state.state_id,
                    "publication_generation_id": getattr(
                        runtime,
                        "publication_generation_id",
                        None,
                    ),
                    "player_id": player_id,
                    "build_status": "capacity_wait",
                    "retry_after_ms": 2500,
                    "message": str(exc),
                },
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        if record.status in {
            PlayerHistoryBuildStatus.QUEUED,
            PlayerHistoryBuildStatus.RUNNING,
            PlayerHistoryBuildStatus.CAPACITY_WAIT,
        }:
            return JSONResponse(
                status_code=202,
                content={
                    "status": "loading",
                    "contract_version": PLAYER_INTELLIGENCE_CONTRACT_VERSION,
                    "league_state_id": record.league_state_id,
                    "publication_generation_id": getattr(
                        runtime,
                        "publication_generation_id",
                        None,
                    ),
                    "player_id": player_id,
                    "build_status": record.status.value,
                    "retry_after_ms": 2500,
                    "message": "Historical NFL actuals are being prepared server-side.",
                },
            )
        if record.status == PlayerHistoryBuildStatus.FAILED:
            return JSONResponse(
                status_code=503,
                content={
                    "status": "unavailable",
                    "contract_version": PLAYER_INTELLIGENCE_CONTRACT_VERSION,
                    "league_state_id": record.league_state_id,
                    "publication_generation_id": getattr(
                        runtime,
                        "publication_generation_id",
                        None,
                    ),
                    "player_id": player_id,
                    "build_status": record.status.value,
                    "retry_after_ms": None,
                    "message": record.error or "Historical NFL actuals are unavailable.",
                },
            )
        return {
            "status": "ready",
            "contract_version": PLAYER_INTELLIGENCE_CONTRACT_VERSION,
            "league_state_id": record.league_state_id,
            "player_id": player_id,
            "scoring_basis": "scored under current league rules",
            "history_boundary": {
                "minimum_season": 2010,
                "current_season_included": False,
                "basis": (
                    "Sleeper detailed regular-season stats provider-supported "
                    "2010+ range; only seasons with selected-player evidence returned"
                ),
            },
            "seasons": [
                {
                    "season": row.season,
                    "games_played": row.games_played,
                    "fantasy_points": row.fantasy_points,
                    "fantasy_ppg": row.fantasy_ppg,
                    "position_rank": row.position_rank,
                    "position_rank_population": row.position_rank_population,
                    "rank_basis": row.rank_basis,
                    "stats": row.stats,
                    "more_stats": row.more_stats,
                    "games_played_basis": row.games_played_basis,
                    "scoring_basis": row.scoring_basis,
                    "source": row.source,
                    "source_version": row.source_version,
                    "retrieved_at": row.retrieved_at,
                }
                for row in record.seasons
            ],
        }
