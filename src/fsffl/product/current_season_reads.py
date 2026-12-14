"""Presentation reads of published season totals and the lineup assigned from them."""
from collections import Counter, defaultdict
from math import isfinite

from .almanac_features import weighted_starter_age


def season_measure(row):
    points = row.get("outlook_points")
    ready = row.get("status") == "ready" and isinstance(points, (int, float)) and isfinite(points)
    if not ready:
        return None, "Season outlook unavailable"
    if row.get("completed_through_week") == 18:
        return points, "Final season actuals"
    if row.get("participation_assumption") or "no-nfl-team" in (row.get("ros_basis") or ""):
        return points, "Actuals + ROS · no additional production assumed"
    if "prior" in (row.get("ros_basis") or "").lower():
        return points, "Actuals + prior-based estimate of remaining points"
    if row.get("ros_points") == 0:
        return points, "Actuals + published ROS of zero"
    return points, "Actuals + rest-of-season forecast"


def current_team_views(surface, *, preparing=False):
    """Join within one publication; the depth optimizer already owns slot eligibility."""
    depth = surface.get("current_position_depth") or {}
    generation = surface.get("publication_generation_id")
    state_id = surface.get("league_state_id")
    teams = defaultdict(dict)
    if ((generation or preparing) and state_id and depth.get("league_state_id") == state_id
            and depth.get("publication_generation_id", generation) == generation):
        for row in depth.get("players", ()):
            teams[row["team_id"]][row["player_id"]] = row
    views = []
    for view in surface.get("team_views", ()):
        if not isinstance(view, dict):
            continue
        context = view.get("context") or {}
        team_id = view["team_id"]
        matches = (context.get("league_state_id") == state_id and depth.get("league_id")
                   and context.get("league_id") == depth["league_id"]
                   and view.get("publication_generation_id", generation) == generation)
        evidence = teams.get(team_id, {}) if matches else {}
        players = []
        for player in view.get("players", ()):
            row = evidence.get(player["player_id"], {})
            if row.get("position", player.get("position")) != player.get("position"):
                row = {}
            points = row.get("season_outlook_points")
            slot = row.get("assigned_slot") if points is not None else None
            players.append({**player, "season_fantasy_points_projection": points,
                            "current_season_basis": (row.get("ros_basis") or depth.get("evidence_basis")) if points is not None else None,
                            "projected_lineup_slot": slot, "projected_starter": bool(slot)})
        starters = [player for player in players if player["projected_starter"]]
        configured = {slot["slot"]: slot["configured_count"] for slot in depth.get("slots", ())}
        complete = bool(evidence and configured and
                        Counter(p["projected_lineup_slot"] for p in starters) == configured)
        note = None
        if any("prior" in (p["current_season_basis"] or "").lower() for p in starters):
            note = "Includes prior-based estimates for remaining production"
        elif depth.get("completed_through_week") == 18:
            note = "Final season actuals"
        total = sum(p["season_fantasy_points_projection"] for p in starters) if complete else None
        ages = [p["age_years"] for p in starters if p.get("age_years") is not None]
        views.append({**view, "players": players, "current_lineup_complete": complete, "current_lineup_points": total,
                      "current_lineup_note": note if complete else None,
                      "known_starter_age_count": len(ages),
                      "starter_average_age": sum(ages) / len(ages) if complete and len(ages) == len(starters) else None,
                      "projected_points_age": weighted_starter_age(
                          (p.get("age_years"), p["season_fantasy_points_projection"]) for p in starters
                      ) if complete else None})
    return views


def present_player_season(forecast, comparison):
    """Replace the displayed current year only. Career continues to use its own inputs."""
    points, label = season_measure(comparison)
    rows = [r for r in forecast.get("rows", ()) if r["year_index"] != 1]
    ppg = points / 17 if points is not None else None
    distribution = comparison.get("outlook_distribution") or {}
    uncertainty = ({k: distribution[k] for k in ("p10", "p25", "p50", "p75", "p90", "stddev")
                    if distribution.get(k) is not None} if distribution.get("mean") == points else {})
    if points is not None:
        rows.insert(0, dict(year_index=1, target_season=comparison["season"], fantasy_points=points,
                            fantasy_ppg=ppg, ppg_basis="Season points per 17 scheduled games",
                            projected_games=None, uncertainty=uncertainty, evidence_basis=label,
                            as_of=comparison.get("as_of"), source=label, model_version=comparison.get("outlook_model_version")))
    stats = dict(season=comparison.get("season"), label=label, stats={}, fantasy_points=points, fantasy_ppg=ppg,
                 games_played=None, games_played_basis=None, evidence_basis=label, source_ids=[], model_versions=[],
                 field_provenance={})
    return {**forecast, "rows": rows, "status": "ready" if rows else "unavailable",
            "current_projected_stats": stats, "current_evidence_basis": label, "current_as_of": comparison.get("as_of"),
            "current_model_version": comparison.get("outlook_model_version"), "successful_source_ids": []}


def attach_season_measures(payload, comparison):
    rows = []
    evidence = comparison.get("players", {}) if comparison else {}
    covered = 0
    for player in payload.get("players", ()):
        row = evidence.get(player["player_id"], {})
        points, label = season_measure(row)
        observation = (comparison or {}).get("season_observations", {}).get(player["player_id"], {})
        distribution = observation.get("distribution") or {}
        covered += points is not None
        rows.append({**player, "season_fantasy_points_projection": points,
                     "season_ppg_17": points / 17 if points is not None else None,
                     "season_forecast_reason": label, "season_forecast_stddev": (distribution.get("stddev")
                         if points is not None and distribution.get("mean") == points else None),
                     "season_forecast_model_version": comparison["version"] if points is not None else None,
                     "season_forecast_as_of": comparison["as_of"] if points is not None else None,
                     "season_forecast_status": "ready" if points is not None else "unavailable",
                     "preseason_points": row.get("preseason_points")})
    summary = {**(payload.get("all_player_forecast") or {}), "covered_players": covered,
               "requested_players": len(rows), "evidence_basis": (comparison or {}).get("evidence_basis"),
               "source": "published_season_comparison" if comparison else None,
               "status": "ready" if covered and covered == len(rows) else "degraded" if covered else "unavailable",
               "reason": None if covered else "Published season outlook unavailable"}
    result = {**payload, "players": rows, "all_player_forecast": summary}
    readiness = payload.get("surface_readiness")
    if readiness and rows:
        missing = [item for item in readiness.get("missing_optional", ())
                   if item != "all_player_season_forecast_partial"]
        if covered < len(rows):
            missing.append("all_player_season_forecast_partial")
        status = readiness.get("status")
        if status in ("ready", "degraded"):
            status = "degraded" if missing else "ready"
        result["surface_readiness"] = {**readiness, "status": status, "missing_optional": missing}
    return result
