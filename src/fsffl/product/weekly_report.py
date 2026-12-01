"""Assemble a weekly edition from the connected league's retained publication."""

from collections import Counter, defaultdict
from math import isfinite
from statistics import NormalDist, fmean

from fsffl.state.models import LeagueState
from fsffl.team_utility.simulation import regular_season_matchup_chances

from .simulation_runtime import LiveSimulationAnalyticsResult


def _complete_slates(state, team_ids, completed):
    weeks = defaultdict(list)
    for matchup in state.matchups:
        if (matchup.week <= completed and matchup.team_a_points is not None
                and isfinite(matchup.team_a_points) and isfinite(matchup.team_b_points)):
            weeks[matchup.week].append(matchup)
    return {
        week: games for week, games in sorted(weeks.items())
        if Counter(team for game in games for team in (game.team_a_id, game.team_b_id))
        == Counter(team_ids)
    }


def _scoring_note(row):
    if row is None or row.distribution_kind != "normal":
        return None
    mean, spread = row.mean_points, row.stddev_points
    if not isfinite(mean) or not isfinite(spread):
        return None
    if spread == 0:
        return {"mean": mean, "stddev": spread, "low": mean, "high": mean}
    scores = NormalDist(mean, spread)
    return {"mean": mean, "stddev": spread, "low": max(0, scores.inv_cdf(.1)), "high": max(0, scores.inv_cdf(.9))}


def _preview_game(game, week_points):
    a = week_points.get(game.team_a_id)
    b = week_points.get(game.team_b_id)
    chances = regular_season_matchup_chances(a, b) if a is not None and b is not None else None
    return {
        "a": game.team_a_id, "b": game.team_b_id,
        "a_scoring": _scoring_note(a), "b_scoring": _scoring_note(b),
        "a_win_estimate": chances.home_win if chances else None,
        "b_win_estimate": chances.away_win if chances else None,
        "tie_estimate": chances.tie if chances else None,
    }


def _listed_players(state, lineups, week):
    if week is None:
        return {}
    names = {player.player_id: player.full_name for player in state.players}
    byes = {bye.nfl_team for bye in state.nfl_team_byes if bye.week == week and bye.season == state.league.season}
    blocked = {row.player_id for row in state.player_states if row.nfl_injured_reserve or row.nfl_team in byes}
    blocked.update(row.player_id for row in state.player_week_availability
                   if row.week == week and row.status == "unavailable")
    return {
        lineup.team_id: [
            {"name": names[row.player_id], "position": row.position.value}
            for row in sorted(lineup.assignments, key=lambda item: -item.expected_points)
            if row.player_id in names and row.player_id not in blocked
        ]
        for lineup in lineups
    }


def build_weekly_report(
    state: LeagueState,
    simulation: LiveSimulationAnalyticsResult | None,
    *,
    franchise_names: dict[str, str] | None = None,
) -> dict:
    aliases = franchise_names or {}
    names = {team.team_id: aliases.get(team.team_id, team.display_name) for team in state.teams}
    team_ids = set(names)
    rules = state.league.rules
    season_end = rules.fantasy_regular_season_end_week
    completed = state.completed_through_week
    cutoff = min(completed, season_end) if completed is not None and season_end is not None else completed or 0
    slates = _complete_slates(state, team_ids, cutoff)
    missing = sorted(set(range(1, cutoff + 1)) - slates.keys())
    preview_week = completed + 1 if completed is not None and (season_end is None or completed < season_end) else None
    preview_games = [game for game in state.matchups if game.week == preview_week]
    if any(game.team_a_points is not None for game in preview_games):
        preview_games = []
    state_id = state.state_id
    exact = simulation is not None and simulation.league_view.context.league_state_id == state_id
    outcomes = {row.team_id: row for row in simulation.simulation_result.outcomes} if exact else {}
    if set(outcomes) != team_ids or any(not isfinite(row.expected_wins) for row in outcomes.values()):
        outcomes = {}
    preparation = simulation.scenario_preparation if exact else None
    preparation = preparation if preparation is not None and preparation.source_state_id == state_id else None
    week_points = ({
        row.team_id: row
        for row in preparation.forward_weekly_scoring if row.week == preview_week
    } if preparation is not None else {})
    listed = _listed_players(state, preparation.lineups, preview_week) if preparation is not None else {}

    histories = {team_id: [] for team_id in team_ids}
    for week, games in slates.items():
        scores = {}
        for game in games:
            scores[game.team_a_id] = game.team_a_points
            scores[game.team_b_id] = game.team_b_points
        for game in games:
            for team, opponent in ((game.team_a_id, game.team_b_id), (game.team_b_id, game.team_a_id)):
                points = scores[team]
                result = "W" if points > scores[opponent] else "L" if points < scores[opponent] else "T"
                credit = sum(1 if points > other else .5 if points == other else 0
                             for other_id, other in scores.items() if other_id != team)
                histories[team].append({"week": week, "points": points, "result": result, "credit": credit})

    teams = []
    for team_id in sorted(team_ids, key=lambda team: (-outcomes[team].expected_wins if outcomes else 0, team)):
        history = histories[team_id]
        record = Counter(game["result"] for game in history)
        credit = sum(game["credit"] for game in history)
        opportunities = len(history) * (len(team_ids) - 1)
        recent = history[-3:] if len(history) >= 3 and [g["week"] for g in history[-3:]] == list(range(cutoff - 2, cutoff + 1)) else []
        outcome = outcomes.get(team_id)
        teams.append({
            "id": team_id, "name": names[team_id], "rank": len(teams) + 1 if outcomes else None,
            "record": [record["W"], record["L"], record["T"]] if history else None,
            "points_per_game": fmean(game["points"] for game in history) if history else None,
            "all_play": credit / opportunities if opportunities else None,
            "recent_credit": sum(game["credit"] for game in recent) if recent else None,
            "recent_opportunities": len(recent) * (len(team_ids) - 1),
            "schedule_effect": record["W"] + record["T"] * .5 - credit / (len(team_ids) - 1) if opportunities else None,
            "expected_wins": outcome.expected_wins if outcome else None,
            "playoff_odds": outcome.playoff_probability if outcome and not outcome.playoff_unavailability_reason else None,
            "listed_players": listed.get(team_id, []),
            "preview_mean": scoring["mean"] if (scoring := _scoring_note(week_points.get(team_id))) else None,
            "history": history,
        })

    recap = [{
        "a": game.team_a_id, "b": game.team_b_id,
        "a_points": game.team_a_points, "b_points": game.team_b_points,
    } for game in slates.get(cutoff, ())]
    previews = [_preview_game(game, week_points) for game in preview_games]
    by_id = {team["id"]: team for team in teams}
    if outcomes and previews:
        previews.sort(key=lambda game: max(by_id[game["a"]]["rank"], by_id[game["b"]]["rank"]))
        headline = max(previews, key=lambda game: outcomes[game["a"]].expected_wins + outcomes[game["b"]].expected_wins)
        previews.remove(headline)
        previews.insert(0, headline)
    return {
        "league": state.league.name, "state_id": state_id, "as_of": state.as_of.isoformat(),
        "season": state.league.season, "week": preview_week or cutoff or None,
        "recap_week": cutoff if recap else None, "preview_week": preview_week,
        "regular_season_left": max(0, season_end - completed) if season_end is not None and completed is not None else None,
        "playoff_spots": rules.playoff_team_count, "missing_weeks": missing,
        "teams": teams, "recap": recap, "matchups": previews,
    }
