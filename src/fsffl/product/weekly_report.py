"""Assemble a weekly edition from the connected league's retained publication."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
from math import isfinite
from statistics import NormalDist, fmean

from fsffl.state.models import LeagueState
from fsffl.team_utility.simulation import (
    regular_season_matchup_chances,
    resolved_playoff_rules_from_league_state,
)

from fsffl.providers.sleeper_live import SleeperLiveSource
from .periodical_stories import scorecard_story
from .report_storylines import lineup_changes, narrative_bank, render_story, trailing_wins
from .trade_edition_boxes import verified_lineups
from .weekly_edition_evidence import final_week_evidence, final_week_routes
from .weekly_story_expansion import late_race_story, player_recap_pitches, playoff_race_field
from .simulation_runtime import LiveSimulationAnalyticsResult


def _complete_slates(state, team_ids, completed):
    weeks = defaultdict(list)
    for matchup in state.matchups:
        if (matchup.week <= completed and matchup.team_a_points is not None
                and matchup.team_b_points is not None
                and isfinite(matchup.team_a_points) and isfinite(matchup.team_b_points)):
            weeks[matchup.week].append(matchup)
    return {
        week: games for week, games in sorted(weeks.items())
        if Counter(team for game in games for team in (game.team_a_id, game.team_b_id))
        == Counter(team_ids)
    }


def completed_score_histories(slates, names):
    histories = {team_id: [] for team_id in names}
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
                histories[team].append({"week": week, "points": points, "result": result, "credit": credit,
                                        "opponent": names[opponent], "opposingPoints": scores[opponent]})
    return histories


def _rank_by_weekly_power(teams, weekly_scoring):
    """Apply the Weekly prototype's editorial index to a complete league panel."""
    if len(teams) < 2 or any(team["recent_credit"] is None for team in teams):
        return
    if Counter(row.team_id for row in weekly_scoring) != Counter(team["id"] for team in teams):
        return
    projected_credit = Counter()
    for a, b in combinations(weekly_scoring, 2):
        chances = regular_season_matchup_chances(a, b)
        if chances is None:
            return
        projected_credit[a.team_id] += chances.home_win + .5 * chances.tie
        projected_credit[b.team_id] += chances.away_win + .5 * chances.tie
    for team in teams:
        wins, losses, ties = team["record"]
        team["power_rating"] = (
            45 * projected_credit[team["id"]] / (len(teams) - 1)
            + 25 * team["all_play"]
            + 20 * team["recent_credit"] / team["recent_opportunities"]
            + 10 * (wins + .5 * ties) / (wins + losses + ties)
        )
    teams.sort(key=lambda team: (-team["power_rating"], team["id"]))
    for rank, team in enumerate(teams, 1):
        team["rank"] = rank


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


@lru_cache(maxsize=8)
def _weekly_box(state_id, league_id, week, roster_pairs, score_pairs):
    rows = SleeperLiveSource(timeout_seconds=2).fetch_league_matchup_week(league_id, week)
    return verified_lineups(rows, dict(roster_pairs), dict(score_pairs))


def weekly_lineup_pair(state, league, rosters, slates, week):
    if week not in slates or week-1 not in slates or set(rosters.values()) != {team.team_id for team in state.teams} or len(rosters)!=len(state.teams):
        return {}
    pairs = []
    for number in (week-1, week):
        scores = {team: score for game in slates[number] for team, score in (
            (game.team_a_id, game.team_a_points), (game.team_b_id, game.team_b_points))}
        try:
            box = _weekly_box(state.state_id, league, number, tuple(sorted(rosters.items())), tuple(sorted(scores.items())))
        except (OSError, ValueError, TypeError, KeyError):
            return {}
        pairs.append({rid: lineup for rid, lineup in box.items()
                      if abs(sum(lineup.values()) - scores[rosters[rid]]) < .011})
    return {team: (pairs[0][rid], pairs[1][rid]) for rid, team in rosters.items()
            if rid in pairs[0] and rid in pairs[1]}


def weekly_features(histories, names, week, pairs, player_names, seed):
    bank = narrative_bank()
    runs, changes, turns, recaps = [], [], [], []
    for team in sorted(histories):
        games = histories[team]
        if not games or games[-1]["week"] != week:
            continue
        latest = games[-1]
        run = trailing_wins(games)
        if len(run) >= 3:
            mean = fmean(game["points"] for game in run)
            margin = round(latest["points"] - latest["opposingPoints"], 2)
            line = f"{names[team]} have won {len(run)} straight, averaging {mean:.1f} points in that stretch."
            if 0 < margin <= 7:
                line = (f"{names[team]} made it {len(run)} straight with a {margin:.2f}-point win "
                        f"over {latest['opponent']}.")
            runs.append((len(run), team, {"headline": "Still rolling", "body": line}))
        recap = scorecard_story(bank,(seed,team),names[team],games)
        if recap:
            recaps.append((abs(latest["points"]-latest["opposingPoints"]),team,recap))
        if len(games)<2 or games[-2]["week"] != week-1:
            continue
        previous = games[-2]
        for change in lineup_changes(*pairs[team], player_names) if team in pairs else []:
            angle = "weeklyStarterChange" if change["changes"] == 1 else "weeklyLineupShuffle"
            story = render_story(bank, angle, (seed,team), team=names[team],
                                 opponent=latest["opponent"], **change)
            if story:
                changes.append((float(change["points"]), team, story))
        gain = latest["points"] - previous["points"]
        if gain > 0 and latest["result"]=="W" and previous["result"]=="L":
            story = render_story(bank, "weeklyTurnaround", (seed,team), team=names[team],
                opponent=latest["opponent"], points=f"{latest['points']:.2f}", previous=f"{previous['points']:.2f}",
                margin=f"{latest['points']-latest['opposingPoints']:.2f}")
            if story:
                turns.append((gain, team, story))
    best_run = max(runs, default=None)
    choices = [row for row in changes if not best_run or row[1]!=best_run[1]]
    choices = choices or [row for row in turns if not best_run or row[1]!=best_run[1]]
    if not choices:
        eligible = [r for r in recaps if not best_run or r[1]!=best_run[1]]
        choices = sorted(eligible,key=lambda r:(r[0],r[1]))[:1]
    change = max(choices, key=lambda row: row[:2], default=None)
    return {"run": best_run[2] if best_run else None, "change": change[2] if change else None}


def build_weekly_report(
    state: LeagueState,
    simulation: LiveSimulationAnalyticsResult | None,
    *,
    franchise_names: dict[str, str] | None = None,
    lineup_loader=None,
    receipt_loader=None,
) -> dict:
    aliases = franchise_names or {}
    # Resolve one set of labels before any story is built. Sleeper State's display name
    # can be an owner's account handle; it is not a safe league publication fallback.
    def label(team):
        prefix, _, roster = team.team_id.rpartition(":team:")
        fallback = f"Team {roster}" if prefix.startswith("sleeper:") and roster.isdecimal() else team.display_name
        return aliases.get(team.team_id) or fallback

    names = {team.team_id: label(team) for team in state.teams}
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
    weekly_scoring = tuple(
        row
        for row in preparation.forward_weekly_scoring if row.week == preview_week
    ) if preparation is not None and preview_week is not None else ()
    week_points = {row.team_id: row for row in weekly_scoring}
    listed = _listed_players(state, preparation.lineups, preview_week) if preparation is not None else {}

    histories = completed_score_histories(slates, names)

    teams = []
    for team_id in sorted(team_ids):
        history = histories[team_id]
        record = Counter(game["result"] for game in history)
        credit = sum(game["credit"] for game in history)
        opportunities = len(history) * (len(team_ids) - 1)
        recent = history[-3:] if len(history) >= 3 and [g["week"] for g in history[-3:]] == list(range(cutoff - 2, cutoff + 1)) else []
        outcome = outcomes.get(team_id)
        teams.append({
            "id": team_id, "name": names[team_id], "rank": None, "power_rating": None,
            "record": [record["W"], record["L"], record["T"]] if history else None,
            "points_per_game": fmean(game["points"] for game in history) if history else None,
            "all_play": credit / opportunities if opportunities else None,
            "recent_credit": sum(game["credit"] for game in recent) if recent else None,
            "recent_opportunities": len(recent) * (len(team_ids) - 1),
            "schedule_effect": record["W"] + record["T"] * .5 - credit / (len(team_ids) - 1) if opportunities else None,
            "expected_wins": outcome.expected_wins if outcome else None,
            "playoff_odds": outcome.playoff_probability if outcome and not outcome.playoff_unavailability_reason else None,
            "bye_odds": outcome.bye_probability if outcome and not outcome.bye_unavailability_reason else None,
            "title_odds": outcome.championship_probability if outcome and not outcome.championship_unavailability_reason else None,
            "listed_players": listed.get(team_id, []),
            "preview_mean": scoring["mean"] if (scoring := _scoring_note(week_points.get(team_id))) else None,
            "history": history,
        })

    if not missing:
        _rank_by_weekly_power(teams, weekly_scoring)

    recap = [{
        "a": game.team_a_id, "b": game.team_b_id,
        "a_points": game.team_a_points, "b_points": game.team_b_points,
    } for game in slates.get(cutoff, ())]
    pairs = lineup_loader(slates, cutoff) if lineup_loader and recap else {}
    player_names = {p.player_id: p.full_name for p in state.players}
    features = weekly_features(histories, names, cutoff, pairs, player_names, (state_id,cutoff))
    if pairs and receipt_loader:
        pitches = player_recap_pitches(recap, {team: pair[1] for team, pair in pairs.items()},
                                      receipt_loader(cutoff), player_names)
        for game in recap:
            if findings := pitches.get((game["a"], game["b"])):
                game["story_pitches"] = findings
    previews = [_preview_game(game, week_points) for game in preview_games]
    by_id = {team["id"]: team for team in teams}
    if teams and teams[0]["rank"] is not None and previews:
        previews.sort(key=lambda game: max(by_id[game["a"]]["rank"], by_id[game["b"]]["rank"]))
    playoff_rules = resolved_playoff_rules_from_league_state(state)
    left = max(0, season_end - completed) if season_end is not None and completed is not None else None
    late_story = None
    race_field = None
    if left in (1, 2, 3) and not missing:
        remaining = {number: [] for number in range(cutoff + 1, season_end + 1)}
        for game in state.matchups:
            if game.week in remaining and game.team_a_points is None and game.team_b_points is None:
                remaining[game.week].append((game.team_a_id, game.team_b_id))
        schedule = list(remaining.values())
        late_story = late_race_story(teams, schedule, left, rules.playoff_team_count, playoff_rules)
        race_field = playoff_race_field(teams, schedule, cutoff+1, rules.playoff_team_count, playoff_rules)
    longest_shot = final_week_evidence(teams, previews, cutoff, rules.playoff_team_count, playoff_rules) if (
        left == 1 and not missing and outcomes and preparation is not None
    ) else None
    return {
        "league": state.league.name, "state_id": state_id, "as_of": state.as_of.isoformat(),
        "season": state.league.season, "week": preview_week or cutoff or None,
        "recap_week": cutoff if recap else None, "preview_week": preview_week,
        "regular_season_left": left, "longest_shot": longest_shot, "late_race_story": late_story, "playoff_race_field": race_field,
        "playoff_routes": final_week_routes(teams, previews, rules.playoff_team_count, playoff_rules)
        if left == 1 and not missing else {},
        "ranking_scoring_basis": sorted({row.model_version.removesuffix(":explicit_unfilled_zero") for row in weekly_scoring}),
        "playoff_spots": rules.playoff_team_count, "missing_weeks": missing,
        "has_playoff_byes": bool(playoff_rules and playoff_rules.bye_seeds),
        "teams": teams, "features": features, "recap": recap, "matchups": previews,
    }
