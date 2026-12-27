from __future__ import annotations
from fsffl.state.settled_draft_order import pick_positions

from collections import defaultdict
from typing import Iterable

from fsffl.analytics.team import TeamAnalyticsView
from fsffl.analytics.dynasty_position_room import build_dynasty_position_rooms
from fsffl.state.matchups import completed_matchups, completed_through_week
from fsffl.state.models import LeagueState
from fsffl.state.postseason import verified_path
from fsffl.team_utility.simulation import resolved_playoff_rules_from_league_state

from .league_atlas_preseason import LeagueAtlasPreseasonBaseline
from .pick_location_runtime import build_next_season_pick_projections
from .runtime import UserRuntimeContext


LEAGUE_ATLAS_CONTRACT_VERSION = "phase3-league-atlas-v2:final-acceptance"


def _team_names(state: LeagueState) -> dict[str, str]:
    return {team.team_id: team.display_name for team in state.teams}


def _current_standings(state: LeagueState) -> tuple[dict[str, object], ...]:
    names = _team_names(state)
    team_states = {team_state.team_id: team_state for team_state in state.team_states}
    records: dict[str, dict[str, float | int]] = {
        team.team_id: {
            "wins": 0,
            "losses": 0,
            "ties": 0,
            "points_for": 0.0,
            "points_against": 0.0,
            "games": 0,
        }
        for team in state.teams
    }
    completed_weeks: set[int] = set()
    for matchup in completed_matchups(state):
        completed_weeks.add(matchup.week)
        a = records[matchup.team_a_id]
        b = records[matchup.team_b_id]
        a["games"] = int(a["games"]) + 1
        b["games"] = int(b["games"]) + 1
        a["points_for"] = float(a["points_for"]) + float(matchup.team_a_points)
        a["points_against"] = float(a["points_against"]) + float(matchup.team_b_points)
        b["points_for"] = float(b["points_for"]) + float(matchup.team_b_points)
        b["points_against"] = float(b["points_against"]) + float(matchup.team_a_points)
        if matchup.team_a_points > matchup.team_b_points:
            a["wins"] = int(a["wins"]) + 1
            b["losses"] = int(b["losses"]) + 1
        elif matchup.team_b_points > matchup.team_a_points:
            b["wins"] = int(b["wins"]) + 1
            a["losses"] = int(a["losses"]) + 1
        else:
            a["ties"] = int(a["ties"]) + 1
            b["ties"] = int(b["ties"]) + 1

    rows: list[dict[str, object]] = []
    for team in state.teams:
        raw = records[team.team_id]
        games = int(raw["games"])
        pct = (
            (int(raw["wins"]) + 0.5 * int(raw["ties"])) / games
            if games > 0
            else 0.0
        )
        rows.append(
            {
                "team_id": team.team_id,
                "team_name": names[team.team_id],
                "wins": int(raw["wins"]),
                "losses": int(raw["losses"]),
                "ties": int(raw["ties"]),
                "games": games,
                "win_percentage": pct,
                "points_for": float(raw["points_for"]),
                "points_against": float(raw["points_against"]),
                "max_points_for": (
                    team_states[team.team_id].max_points_for
                    if team.team_id in team_states
                    else None
                ),
                "max_points_for_provenance": (
                    team_states[team.team_id].max_points_for_provenance.model_dump(mode="json")
                    if team.team_id in team_states
                    and team_states[team.team_id].max_points_for_provenance is not None
                    else None
                ),
            }
        )
    rows.sort(
        key=lambda row: (
            -float(row["win_percentage"]),
            -float(row["points_for"]),
            str(row["team_name"]),
            str(row["team_id"]),
        )
    )
    return tuple({**row, "rank": rank} for rank, row in enumerate(rows, start=1))


def _simulation_rows(
    runtime: UserRuntimeContext,
    standings: tuple[dict[str, object], ...],
) -> tuple[dict[str, object], ...]:
    simulation = runtime.simulation_analytics
    if simulation is None:
        return ()
    current_rank = {str(row["team_id"]): int(row["rank"]) for row in standings}
    outcome_by_team = {
        row.team_id: row for row in simulation.simulation_result.outcomes
    }
    finish_by_team = {
        row.team_id: row for row in simulation.simulation_result.finish_distributions
    }
    state_by_team = {
        view.team_id: (
            view.utility.calculated_competitive_state.value
            if view.utility is not None
            else "unknown"
        )
        for view in simulation.team_views
    }

    fallback_order = sorted(
        outcome_by_team.values(),
        key=lambda row: (-row.expected_wins, row.team_id),
    )
    fallback_rank = {
        row.team_id: rank for rank, row in enumerate(fallback_order, start=1)
    }

    rows: list[dict[str, object]] = []
    for team_id, outcome in outcome_by_team.items():
        finish = finish_by_team.get(team_id)
        projected_rank = (
            float(finish.expected_finish)
            if finish is not None
            else float(fallback_rank[team_id])
        )
        current = current_rank.get(team_id)
        rows.append(
            {
                "team_id": team_id,
                "expected_wins": outcome.expected_wins,
                "wins_stddev": outcome.wins_stddev,
                "playoff_probability": outcome.playoff_probability,
                "playoff_seed_probabilities": (
                    list(seed_probabilities)
                    if (
                        seed_probabilities := getattr(
                            outcome, "playoff_seed_probabilities", None
                        )
                    )
                    is not None
                    else None
                ),
                "playoff_unavailability_reason": getattr(
                    outcome, "playoff_unavailability_reason", None
                ),
                "bye_probability": getattr(outcome, "bye_probability", None),
                "bye_unavailability_reason": getattr(
                    outcome, "bye_unavailability_reason", None
                ),
                "first_place_probability": outcome.first_place_probability,
                "championship_probability": outcome.championship_probability,
                "championship_unavailability_reason": getattr(
                    outcome, "championship_unavailability_reason", None
                ),
                "simulation_count": outcome.simulation_count,
                "simulation_model_version": outcome.simulation_model_version,
                "expected_finish": projected_rank,
                "median_finish": (
                    getattr(finish, "median_finish", None)
                    if finish is not None
                    else None
                ),
                "finish_rank_probabilities": (
                    list(rank_probabilities)
                    if (
                        finish is not None
                        and (
                            rank_probabilities := getattr(
                                finish, "rank_probabilities", None
                            )
                        )
                        is not None
                    )
                    else None
                ),
                "current_rank": current,
                "movement_vs_current_rank": (
                    float(current) - projected_rank if current is not None else None
                ),
                "competitive_state": state_by_team.get(team_id, "unknown"),
            }
        )
    rows.sort(
        key=lambda row: (
            float(row["expected_finish"]),
            row["playoff_probability"] is None,
            -float(row["playoff_probability"] or 0.0),
            str(row["team_id"]),
        )
    )
    return tuple(rows)


def _preseason_rows(
    state: LeagueState,
    team_views: Iterable[TeamAnalyticsView] | None,
) -> tuple[dict[str, object], ...]:
    if team_views is None:
        return ()
    names = _team_names(state)
    rows: list[dict[str, object]] = []
    for view in team_views:
        lineup = view.optimized_lineup
        if lineup is None:
            continue
        projected_points = sum(
            float(assignment.expected_points)
            for assignment in lineup.assignments
        )
        rows.append(
            {
                "team_id": view.team_id,
                "team_name": names.get(view.team_id, view.display_name),
                "projected_starter_points": projected_points,
                "starter_count": len(lineup.assignments),
                "lineup_model_version": lineup.model_version,
            }
        )
    rows.sort(
        key=lambda row: (
            -float(row["projected_starter_points"]),
            str(row["team_name"]),
            str(row["team_id"]),
        )
    )
    return tuple({**row, "rank": rank} for rank, row in enumerate(rows, start=1))



def _frozen_preseason_rows(
    state: LeagueState,
    baseline: LeagueAtlasPreseasonBaseline | None,
) -> tuple[dict[str, object], ...]:
    if baseline is None:
        return ()
    names = _team_names(state)
    return tuple(
        {
            "team_id": row.team_id,
            "team_name": names.get(row.team_id, row.team_id),
            "projected_starter_points": row.projected_starter_points,
            "rank": row.rank,
            "playoff_probability": row.playoff_probability,
            "playoff_unavailability_reason": row.playoff_unavailability_reason,
            "championship_probability": row.championship_probability,
            "championship_unavailability_reason": row.championship_unavailability_reason,
            "first_place_probability": row.first_place_probability,
            "expected_wins": row.expected_wins,
            "expected_finish": row.expected_finish,
        }
        for row in sorted(baseline.teams, key=lambda item: (item.rank, item.team_id))
    )

def _pick_map(
    state: LeagueState,
    *,
    projected_picks: tuple[object, ...] = (),
    origin_aware_pick_values: tuple[object, ...] = (),
) -> dict[str, object]:
    names = _team_names(state)
    owner_by_pick = {
        ownership.pick_id: ownership.owner_team_id
        for ownership in state.pick_ownership
    }
    picks = {pick.pick_id: pick for pick in state.draft_picks}
    projection_by_pick = {
        getattr(item, "pick_id"): item for item in projected_picks
    }
    value_by_pick = {
        getattr(item, "pick_id"): item for item in origin_aware_pick_values
    }
    seasons = sorted({pick.season for pick in state.draft_picks})
    rounds = sorted({pick.round for pick in state.draft_picks})

    positions = pick_positions(state)
    owned_by_team: dict[str, list[dict[str, object]]] = defaultdict(list)
    traded_away_by_team: dict[str, list[dict[str, object]]] = defaultdict(list)
    for pick_id, pick in picks.items():
        owner_team_id = owner_by_pick.get(pick_id)
        if owner_team_id is None:
            continue
        status = "own" if owner_team_id == pick.original_team_id else "acquired"
        position = positions[pick.pick_id]
        projection = projection_by_pick.get(pick.pick_id) if position.status == "projected" else None
        pick_value = value_by_pick.get(pick.pick_id) if position.status == "projected" else None
        origin_estimate = (
            getattr(pick_value, "origin_aware_estimate", None)
            if pick_value is not None
            else None
        )
        fallback_estimate = (
            getattr(pick_value, "generic_fallback_estimate", None)
            if pick_value is not None
            else None
        )
        row = {
            **position.display(pick),
            "pick_id": pick.pick_id,
            "season": pick.season,
            "round": pick.round,
            "original_team_id": pick.original_team_id,
            "original_team_name": names.get(pick.original_team_id, pick.original_team_id),
            "owner_team_id": owner_team_id,
            "owner_team_name": names.get(owner_team_id, owner_team_id),
            "status": status,
            "projected_slot": (
                {
                    "expected_slot": projection.expected_slot,
                    "median_slot": projection.median_slot,
                    "expected_slot_percentile_from_earliest": (
                        projection.expected_slot_percentile_from_earliest
                    ),
                    "slot_probabilities": [
                        item.model_dump(mode="json")
                        for item in projection.slot_probabilities
                    ],
                    "early_probability": projection.early_probability,
                    "mid_probability": projection.mid_probability,
                    "late_probability": projection.late_probability,
                    "simulation_count": projection.simulation_count,
                    "simulation_model_version": projection.simulation_model_version,
                    "draft_order_policy_id": projection.draft_order_policy_id,
                    "draft_order_policy_version": (
                        projection.draft_order_policy_version
                    ),
                    "draft_order_policy_authority": (
                        projection.draft_order_policy_authority
                    ),
                    "draft_order_projection_model_version": (
                        projection.draft_order_projection_model_version
                    ),
                    "authority_status": projection.authority_status,
                    "broad_market_variant": (
                        {
                            "expected_value": projection.expected_variant_market_value,
                            "low_value": projection.low_variant_market_value,
                            "high_value": projection.high_variant_market_value,
                            "model_version": projection.market_variant_model_version,
                            "authority": (
                                "Broad Market early/mid/late variant composition; "
                                "presentation/market lens only, not FSFFL Intrinsic"
                            ),
                        }
                        if projection.expected_variant_market_value is not None
                        else None
                    ),
                }
                if projection is not None
                else None
            ),
            "fsffl_intrinsic_pick_value": (
                {
                    "status": getattr(pick_value, "status").value,
                    "authoritative": bool(getattr(pick_value, "authoritative")),
                    "origin_aware_estimate": (
                        origin_estimate.model_dump(mode="json")
                        if origin_estimate is not None
                        else None
                    ),
                    "generic_fallback_estimate": (
                        fallback_estimate.model_dump(mode="json")
                        if fallback_estimate is not None
                        else None
                    ),
                    "fallback_reason": getattr(pick_value, "fallback_reason", None),
                    "slot_value_curve_model_version": getattr(
                        pick_value, "slot_value_curve_model_version", None
                    ),
                    "slot_value_evidence_seasons": list(
                        getattr(pick_value, "slot_value_evidence_seasons", ())
                    ),
                    "slot_value_source_model_versions": list(
                        getattr(pick_value, "slot_value_source_model_versions", ())
                    ),
                    "missing_slots": list(getattr(pick_value, "missing_slots", ())),
                    "class_strength_status": getattr(
                        pick_value, "class_strength_status", None
                    ),
                    "class_strength_model_version": getattr(
                        pick_value, "class_strength_model_version", None
                    ),
                    "horizon_adjustment_status": getattr(
                        pick_value, "horizon_adjustment_status", None
                    ),
                    "horizon_adjustment_model_version": getattr(
                        pick_value, "horizon_adjustment_model_version", None
                    ),
                    "dependency_fingerprint": getattr(
                        pick_value, "dependency_fingerprint", None
                    ),
                    "provenance": list(getattr(pick_value, "provenance", ())),
                    "authority": (
                        "Value-owned origin-aware FSFFL Intrinsic when authoritative; "
                        "generic fallback remains explicitly non-origin-aware"
                    ),
                }
                if pick_value is not None
                else None
            ),
        }
        owned_by_team[owner_team_id].append(row)
        if owner_team_id != pick.original_team_id:
            traded_away_by_team[pick.original_team_id].append(
                {**row, "status": "traded_away"}
            )

    teams: list[dict[str, object]] = []
    for team in sorted(state.teams, key=lambda item: item.display_name):
        owned = sorted(
            owned_by_team.get(team.team_id, []),
            key=lambda row: (
                int(row["season"]),
                int(row["round"]),
                str(row["original_team_name"]),
            ),
        )
        traded = sorted(
            traded_away_by_team.get(team.team_id, []),
            key=lambda row: (
                int(row["season"]),
                int(row["round"]),
                str(row["owner_team_name"]),
            ),
        )
        by_year: list[dict[str, object]] = []
        for season in seasons:
            year_owned = [row for row in owned if int(row["season"]) == season]
            counts = {
                str(round_number): sum(
                    int(row["round"]) == round_number for row in year_owned
                )
                for round_number in rounds
            }
            by_year.append(
                {
                    "season": season,
                    "total_picks": len(year_owned),
                    "round_counts": counts,
                    "first_round_count": counts.get("1", 0),
                }
            )
        teams.append(
            {
                "team_id": team.team_id,
                "team_name": team.display_name,
                "total_owned_picks": len(owned),
                "first_round_count": sum(int(row["round"]) == 1 for row in owned),
                "owned": owned,
                "traded_away_original_picks": traded,
                "by_year": by_year,
            }
        )
    return {
        "complete_ownership": bool(picks) and all(owner_by_pick.get(key) in names for key in picks),
        "seasons": seasons,
        "rounds": rounds,
        "teams": teams,
        "ownership_semantics": (
            "canonical State draft_picks + pick_ownership; origin team determines "
            "slot economics while current owner determines portfolio attachment"
        ),
    }


def with_playoff_path(payload: dict, state: LeagueState) -> dict:
    """Annotate the response only. Saved Atlas editions may predate the path flag."""
    games = payload.get("winners_bracket")
    if not games:
        return payload
    matches = (
        payload.get("league_state_id") == state.state_id
        and payload.get("league_id") == state.league.league_id
        and games == [g.model_dump(mode="json") for g in state.winners_bracket]
    )
    verified = matches and bool(verified_path(state, resolved_playoff_rules_from_league_state(state)))
    return {**payload, "playoff_path_verified": verified}


def build_league_atlas_payload(
    runtime: UserRuntimeContext,
    *,
    preseason_team_views: Iterable[TeamAnalyticsView] | None = None,
    preseason_as_of: str | None = None,
    preseason_reason: str | None = None,
    preseason_baseline: LeagueAtlasPreseasonBaseline | None = None,
    origin_aware_pick_values: tuple[object, ...] = (),
) -> dict[str, object]:
    state = runtime.league_state
    if state is None:
        raise ValueError("League Atlas requires canonical LeagueState")

    standings = _current_standings(state)
    simulation_rows = _simulation_rows(runtime, standings)
    frozen_preseason_rows = _frozen_preseason_rows(state, preseason_baseline)
    preseason_rows = (
        frozen_preseason_rows
        if frozen_preseason_rows
        else _preseason_rows(state, preseason_team_views)
    )
    if frozen_preseason_rows and preseason_baseline is not None:
        preseason = {
            "status": "ready",
            "baseline_status": preseason_baseline.status,
            "as_of": preseason_baseline.state_as_of.isoformat(),
            "opener_date": preseason_baseline.opener_date,
            "basis": (
                "frozen pre-opener canonical State + contemporaneous governed Forecast "
                "+ matching 50,000-run governed Simulation"
            ),
            "simulation_count": preseason_baseline.simulation_count,
            "simulation_model_version": preseason_baseline.simulation_model_version,
            "forecast_model_version": preseason_baseline.forecast_model_version,
            "teams": list(preseason_rows),
        }
    elif preseason_rows:
        preseason = {
            "status": "lineup_only",
            "baseline_status": "legacy_lineup_only",
            "as_of": preseason_as_of,
            "basis": (
                "preserved preseason full-season Forecast joined to a compatible "
                "point-in-time preseason State snapshot; no frozen 50,000-run preseason "
                "Simulation baseline is available, so probability comparison is unavailable"
            ),
            "teams": list(preseason_rows),
        }
    else:
        preseason = {
            "status": "unavailable",
            "as_of": preseason_as_of,
            "basis": None,
            "reason": (
                preseason_reason
                or "A compatible frozen preseason team-State expectation is unavailable."
            ),
            "teams": [],
        }

    simulation = runtime.simulation_analytics
    projected_picks = (
        build_next_season_pick_projections(
            state,
            simulation.simulation_result,
        )
        if simulation is not None
        else ()
    )
    return {
        "status": "ready",
        "contract_version": LEAGUE_ATLAS_CONTRACT_VERSION,
        "league_state_id": state.state_id,
        "league_id": state.league.league_id,
        "league_name": state.league.name,
        "season": state.league.season,
        "as_of": state.as_of.isoformat(),
        "last_completed_week": completed_through_week(state),
        "winners_bracket": [g.model_dump(mode="json") for g in state.winners_bracket],
        "bracket_team_names": {t.team_id: t.display_name for t in state.teams} if state.winners_bracket else {},
        "managed_team_id": runtime.selected_team_id,
        "dynasty_position_breadth": [
            row.model_dump(mode="json")
            for row in build_dynasty_position_rooms(state)
        ],
        "standings": list(standings),
        "simulation": {
            "status": "ready" if simulation_rows else "unavailable",
            "teams": list(simulation_rows),
            "simulation_count": (
                simulation.simulation_result.simulation_count
                if simulation is not None
                else None
            ),
            "model_version": (
                simulation.simulation_result.model_version
                if simulation is not None
                else None
            ),
            "multiverse": (
                {
                    "status": (
                        "ready"
                        if getattr(simulation.simulation_result, "multiverse_worlds", ())
                        else "unavailable"
                    ),
                    "model_version": (
                        getattr(simulation.simulation_result, "multiverse_model_version", None)
                    ),
                    "worlds": [
                        world.model_dump(mode="json")
                        for world in getattr(simulation.simulation_result, "multiverse_worlds", ())
                    ],
                    "reason": (
                        None
                        if getattr(simulation.simulation_result, "multiverse_worlds", ())
                        else (
                            "Representative worlds are unavailable for this "
                            "Simulation generation."
                        )
                    ),
                }
                if simulation is not None
                else {
                    "status": "unavailable",
                    "model_version": None,
                    "worlds": [],
                    "reason": "Matching governed Simulation evidence is not yet available.",
                }
            ),
            "reason": (
                None
                if simulation_rows
                else "Matching governed Simulation evidence is not yet available."
            ),
        },
        "preseason_expectation": preseason,
        "pick_map": _pick_map(
            state,
            projected_picks=projected_picks,
            origin_aware_pick_values=origin_aware_pick_values,
        ),
        "authority": {
            "state": "canonical point-in-time LeagueState",
            "max_points_for": "canonical State provider potential-points evidence when available",
            "preseason": "frozen pre-opener State + governed Forecast + matching 50,000-run Simulation when available",
            "simulation": "governed 50,000-run Simulation when already available",
            "multiverse": (
                "bounded representative worlds selected from the same governed "
                "Simulation; explanation only, with replay identity and empirical rarity"
            ),
            "competitive_state": "existing Team Utility calculated competitive state",
            "pick_ownership": "canonical State",
            "pick_location": (
                "Official board or confirmed original-franchise finish, otherwise "
                "governed NEXT-4 Simulation team-of-origin exact slot distribution "
                "for the next draft season only"
            ),
            "pick_intrinsic": (
                "Value-owned exact probability mixture over governed exact-slot "
                "economic evidence; Broad Market and generic fallback remain separate"
            ),
            "presentation_creates_model_truth": False,
            "team_intrinsic_total_created": False,
            "summed_market_percentiles_created": False,
            "league_market_value_available": False,
            "power_score_created": False,
            "recommendation_strength_created": False,
            "acceptance_probability_created": False,
        },
    }
