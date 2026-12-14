from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import Depends, FastAPI, HTTPException

from fsffl.analytics.dynasty_position_room import build_three_year_intrinsic_player_values
from fsffl.value.shapley_intrinsic_contract import ShapleyIntrinsicContract

from .intrinsic_background import ShapleyIntrinsicBackgroundCoordinator
from .league_value_lenses import (
    BROAD_MARKET_SCALE_ID,
    INTRINSIC_PRESENTATION_COORDINATE,
    LEAGUE_VALUE_LENS_CONTRACT_VERSION,
    build_league_value_lenses,
)
from .current_season_reads import attach_season_measures
from .runtime import PrivateBetaRuntimeStore, UserRuntimeContext
from .career_presentation import attach_career_player_lenses, career_reference_player_ids
from .value_lens_evidence import percentile_ranks
from .value_presentation import build_value_presentation_coordinate
from .intrinsic_presentation import intrinsic_magnitude_coordinate, reproject_published_intrinsic


IntrinsicContractLoader = Callable[[UserRuntimeContext], ShapleyIntrinsicContract]
PresentationPayloadLoader = Callable[[str, UserRuntimeContext, str], dict[str, object] | None]
_logger = logging.getLogger("uvicorn.error")


def install_league_value_lens_routes(
    app: FastAPI,
    *,
    runtime_store: PrivateBetaRuntimeStore,
    contract_loader: IntrinsicContractLoader,
    require_user,
    background_coordinator: ShapleyIntrinsicBackgroundCoordinator | None = None,
    presentation_payload_loader: PresentationPayloadLoader | None = None,
    career_record_loader: Callable | None = None,
    current_player_ids_loader: Callable | None = None,
    career_publication_validator: Callable | None = None,
    season_comparison_service=None,
    preparing_publication=None,
) -> None:
    """Expose Atlas-ready player lenses without creating team value authority."""

    def with_career(payload, runtime, *, persisted=False):
        served = (payload.get("presentation_continuity") or {}).get("served_league_state_id") or payload.get("league_state_id")
        rules = getattr(getattr(runtime.league_state, "league", None), "rules", None)
        generation = payload.get("publication_generation_id")
        generation_matches = ((generation is not None and generation == runtime.publication_generation_id)
                              or (generation is None and not persisted))
        can_read = (generation_matches and career_record_loader is not None
                    and (runtime.publication_generation_id is not None
                         or getattr(runtime, "working_annual_dependencies", None) is not None)
                    and runtime.forecast_evidence is not None
                    and served == runtime.league_state.state_id)
        # Read the Current-owned active cohort from the coordinator's small,
        # bounded identity summary. Do not restore or rebuild the Current contract
        # just to recover its reference IDs. Missing cohort evidence fails closed.
        if can_read and current_player_ids_loader is not None:
            current_player_ids = current_player_ids_loader(runtime)
        else:
            current_player_ids = (
                background_coordinator.completed_player_ids_for_state(runtime)
                if can_read and background_coordinator is not None else None
            )
        reference_ids = (
            career_reference_player_ids() & current_player_ids
            if current_player_ids is not None else frozenset()
        )
        career_record = career_record_loader(runtime) if can_read else None
        if (career_record is not None and career_publication_validator is not None
                and not career_publication_validator(runtime, career_record)):
            career_record = None
        three_year_rows = {}
        three_year_reason = None
        career_state_id = getattr(career_record, "league_state_id", None)
        career_contract = getattr(career_record, "contract", None)
        if career_record is not None and career_state_id == served and career_contract is not None:
            player_values = build_three_year_intrinsic_player_values(
                runtime.league_state,
                career_forward=career_contract,
                career_evidence_state_id=career_state_id,
            )
            if player_values:
                ranks = percentile_ranks(
                    (row.player_id, row.raw_intrinsic_value) for row in player_values
                )
                magnitude = intrinsic_magnitude_coordinate(rules, "three_year")
                coordinate = None
                try:
                    evidence = getattr(runtime, "value_evidence", None)
                    if evidence is not None and magnitude is None:
                        coordinate = build_value_presentation_coordinate(
                            evidence.native_magnitude_observations
                        )
                except ValueError:
                    # Percentile evidence remains valid when the optional shared
                    # display coordinate cannot be built.
                    coordinate = None
                market_rows = {
                    row["player_id"]: row for row in payload.get("players", ())
                }
                for value in player_values:
                    percentile = ranks[value.player_id]
                    market_row = market_rows.get(value.player_id, {})
                    market_percentile = market_row.get("broad_market_percentile")
                    intrinsic_index = (
                        magnitude.index(value.raw_intrinsic_value) if magnitude is not None else
                        coordinate.index_for_percentile(percentile)
                        if coordinate is not None else None
                    )
                    market_index = market_row.get("broad_market_value_index")
                    three_year_rows[value.player_id] = {
                        "raw_intrinsic_value": value.raw_intrinsic_value,
                        "intrinsic_percentile": percentile,
                        "intrinsic_value_index": intrinsic_index,
                        "value_index_gap": (
                            intrinsic_index - market_index
                            if magnitude is None and intrinsic_index is not None and market_index is not None else None
                        ),
                        "percentile_gap": (
                            percentile - market_percentile
                            if market_percentile is not None else None
                        ),
                        "comparison_available": market_percentile is not None,
                    }
            else:
                three_year_reason = (
                    "Career Current Y1-Y3 evidence does not meet the accepted exact-State coverage contract."
                )
        else:
            three_year_reason = (
                "Matching Career evidence is unavailable for the active publication generation."
            )
        result = attach_career_player_lenses(
            payload,
            record=career_record,
            current_state_id=runtime.league_state.state_id,
            current_generation_id=runtime.publication_generation_id,
            reference_ids=reference_ids,
            three_year_rows=three_year_rows,
            three_year_reason=three_year_reason,
            rules=rules,
        )
        if served == runtime.league_state.state_id:
            result = reproject_published_intrinsic(result, rules)
        readiness = result.get("surface_readiness")
        if isinstance(readiness, dict):
            missing = list(readiness.get("missing_optional") or ())
            missing = [item for item in missing if item != "fsffl_intrinsic_all_player"]
            if not three_year_rows:
                missing.insert(0, "fsffl_intrinsic_all_player")
            readiness["missing_optional"] = missing
            if readiness.get("status") in {"ready", "degraded"}:
                readiness["status"] = "ready" if not missing else "degraded"
            result["surface_readiness"] = readiness
        if result.get("broad_market", {}).get("status") == "ready":
            coordinate_ready = result.get("value_presentation", {}).get("status") == "ready"
            result["status"] = "ready" if three_year_rows and coordinate_ready else "degraded"
        execution = result.get("intrinsic_execution")
        if isinstance(execution, dict) and execution.get("status") != "staged":
            execution.update({
                "status": "career_artifact_read" if three_year_rows else "career_unavailable",
                "league_state_id": runtime.league_state.state_id,
                "forecast_coordinate": None,
                "response_budget_exceeded": False,
                "started_at": None,
                "updated_at": None,
                "error": None if three_year_rows else three_year_reason,
                "source_input_fingerprint": (
                    career_record.intrinsic_input_fingerprint
                    if three_year_rows and career_record is not None else None
                ),
            })
            result["intrinsic_execution"] = execution
        if served == runtime.league_state.state_id and generation is None and not persisted:
            result["publication_generation_id"] = runtime.publication_generation_id
        return result

    def present(payload, runtime, *, persisted=False):
        result = with_career(payload, runtime, persisted=persisted)
        summary = result.get("all_player_forecast") or {}
        if persisted and summary.get("source") == "published_season_comparison":
            return result
        served = (result.get("presentation_continuity") or {}).get("served_league_state_id", result.get("league_state_id"))
        generation = result.get("publication_generation_id")
        preparing = bool(preparing_publication and preparing_publication())
        comparison = None
        if (season_comparison_service and served == result.get("league_state_id") == runtime.league_state.state_id
                and (preparing or generation and generation == runtime.publication_generation_id)):
            comparison = season_comparison_service.published_comparison(runtime, preparing=preparing)
        return attach_season_measures(result, comparison)

    @app.get("/api/league/value-lenses")
    def league_value_lenses(
        universe: str = "rostered",
        user_id: str = Depends(require_user),
    ) -> dict[str, object]:
        runtime = runtime_store.get(user_id)
        if universe not in {"rostered", "all"}:
            raise HTTPException(
                status_code=422,
                detail="universe must be rostered or all",
            )
        if runtime.league_state is None:
            raise HTTPException(
                status_code=409,
                detail="Connect a league before requesting League value lenses",
            )
        if presentation_payload_loader is not None:
            surface = (
                "market_value_lenses_all"
                if universe == "all"
                else "market_value_lenses_rostered"
            )
            stale = presentation_payload_loader(user_id, runtime, surface)
            if stale is not None:
                return present(stale, runtime, persisted=True)

        first_load_staging = bool(
            runtime.publication_generation_id is None
            and (runtime.selected_team_id is None or runtime.forecast_evidence is None)
        )
        if first_load_staging:
            state = runtime.league_state
            player_universe = "all_players" if universe == "all" else "rostered_players"
            payload = {
                "status": "loading",
                "contract_version": LEAGUE_VALUE_LENS_CONTRACT_VERSION,
                "league_state_id": state.state_id,
                "broad_market": {
                    "status": "building", "scale_id": BROAD_MARKET_SCALE_ID,
                    "player_count": 0, "universe": player_universe,
                    "team_total_authority": False,
                },
                "fsffl_intrinsic": {
                    "authority_family": "canonical_shapley_intrinsic",
                    "status": "building", "display_coordinate": INTRINSIC_PRESENTATION_COORDINATE,
                    "player_count": 0, "team_total_authority": False,
                    "reason": (
                        "Governed 3-Year Intrinsic waits for the current Career artifact."
                    ),
                    "retry_after_ms": 1500, "build_status": "staged",
                },
                "value_presentation": {
                    "status": "building",
                    "reason": "Value presentation is staged behind current core enrichment.",
                    "presentation_only": True,
                },
                "players": [], "player_universe": player_universe,
                "all_player_forecast": {
                    "status": "building", "horizon": "season",
                    "metric": "fantasy_points", "covered_players": 0,
                    "requested_players": 0, "evidence_basis": None,
                    "reason": "Current governed Forecast enrichment is still running.",
                },
                "teams": [
                    {
                        "team_id": team.team_id,
                        "team_name": team.display_name,
                        "rostered_player_count": 0,
                        "broad_market_covered_players": 0,
                        "intrinsic_covered_players": 0,
                        "comparable_players": 0,
                        "player_ids": [],
                    }
                    for team in sorted(state.teams, key=lambda item: item.team_id)
                ],
                "authority": {
                    "canonical_fsffl_intrinsic_authority": "shapley_intrinsic",
                    "broad_market_and_intrinsic_are_distinct_lenses": True,
                    "comparison_coordinate": INTRINSIC_PRESENTATION_COORDINATE,
                    "shared_value_index_presentation_only": False,
                    "raw_value_subtraction_used": False,
                    "display_value_index_subtraction_allowed": False,
                    "team_value_total_created": False,
                    "team_value_rank_created": False,
                    "league_market_value_available": False,
                    "team_utility_included": False,
                    "fsffl_cardinal_value_included": False,
                    "recommendation_authority": False,
                    "acceptance_probability": None,
                },
                "surface_readiness": {
                    "surface": "player_board", "status": "building_optional",
                    "required_dependencies": ["canonical_state", "broad_market_value"],
                    "optional_dependencies": [
                        "fsffl_intrinsic_all_player", "all_player_season_forecast",
                    ],
                    "blockers": [],
                    "missing_optional": [
                        "fsffl_intrinsic_all_player", "all_player_season_forecast_partial",
                    ],
                    "league_state_id": state.state_id, "retry_after_ms": 1500,
                },
                "intrinsic_execution": {
                    "status": "staged", "league_state_id": state.state_id,
                    "forecast_coordinate": None, "response_budget_exceeded": False,
                    "started_at": None, "updated_at": None, "error": None,
                },
            }
            return with_career(payload, runtime)

        # This endpoint presents 3-Year Intrinsic. Career's published artifact
        # already owns its Current Y1-Y3 inputs, so reading the lens must not
        # start a competing Current Shapley build or contract restore.
        payload = build_league_value_lenses(
            runtime,
            None,
            include_unrostered=universe == "all",
        )
        broad_ready = payload.get("broad_market", {}).get("status") == "ready"
        intrinsic_ready = (
            payload.get("fsffl_intrinsic", {}).get("status") != "unavailable"
        )
        forecast_status = str(
            (payload.get("all_player_forecast") or {}).get("status")
            or "unavailable"
        )
        payload["surface_readiness"] = {
            "surface": "player_board",
            "status": (
                "ready"
                if broad_ready and intrinsic_ready and forecast_status == "ready"
                else ("degraded" if broad_ready else "blocked")
            ),
            "required_dependencies": ["canonical_state", "broad_market_value"],
            "optional_dependencies": [
                "fsffl_intrinsic_all_player",
                "all_player_season_forecast",
            ],
            "blockers": [] if broad_ready else ["broad_market_value"],
            "missing_optional": [
                *([] if intrinsic_ready else ["fsffl_intrinsic_all_player"]),
                *(
                    []
                    if forecast_status == "ready"
                    else ["all_player_season_forecast_partial"]
                ),
            ],
            "league_state_id": runtime.league_state.state_id,
            "retry_after_ms": None,
        }
        payload["intrinsic_execution"] = {
            "status": "career_artifact_read",
            "league_state_id": runtime.league_state.state_id,
            "forecast_coordinate": None,
            "response_budget_exceeded": False,
            "started_at": None,
            "updated_at": None,
            "error": None,
        }
        _logger.info(
            "FSFFL Market value lenses universe=%s state=%s forecast_status=%s "
            "forecast_covered=%s/%s intrinsic_status=%s intrinsic_build=%s coordinate=%s reason=%s",
            universe,
            runtime.league_state.state_id,
            forecast_status,
            (payload.get("all_player_forecast") or {}).get("covered_players"),
            (payload.get("all_player_forecast") or {}).get("requested_players"),
            (payload.get("fsffl_intrinsic") or {}).get("status"),
            (payload.get("intrinsic_execution") or {}).get("status"),
            (payload.get("intrinsic_execution") or {}).get("forecast_coordinate"),
            (payload.get("fsffl_intrinsic") or {}).get("reason"),
        )
        return present(payload, runtime)
