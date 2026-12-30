"""Assemble a weekly edition from the connected league's retained publication."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
from math import isfinite
from statistics import NormalDist, fmean
from types import SimpleNamespace

from fsffl.state.models import LeagueState
from fsffl.state.postseason import verified_path
from fsffl.state.settled_draft_order import pick_positions
from fsffl.team_utility.simulation import (
    regular_season_matchup_chances,
    resolved_playoff_rules_from_league_state,
)

from fsffl.providers.sleeper_live import SleeperLiveSource
from .periodical_stories import scorecard_story
from .report_storylines import lineup_changes, narrative_bank, render_story, trailing_wins
from .trade_edition_boxes import verified_lineups
from .weekly_edition_evidence import final_week_evidence, final_week_routes
from .weekly_final import final_evidence, final_offseason, offseason_rosters
from .weekly_offseason import semifinal_story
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
        parts = {
            "projection": 45 * projected_credit[team["id"]] / (len(teams) - 1),
            "season_form": 25 * team["all_play"],
            "recent_form": 20 * team["recent_credit"] / team["recent_opportunities"],
            "record": 10 * (wins + .5 * ties) / (wins + losses + ties),
        }
        team["power_rating"] = sum(parts.values())
        team["power_components"] = parts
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


def _playoff_label(weeks, week):
    if week == weeks[-1]:
        return "Championship"
    if week == weeks[-2]:
        return "Semifinals"
    return "Opening round"


def _playoff_edition(state, rules, completed, season_end):
    if completed is None or season_end is None or completed < season_end:
        return None, (), (), ()
    path = verified_path(state, rules)
    if not path:
        return None, (), (), ()
    weeks = rules.round_weeks
    next_week = next((week for week in weeks if week > completed), None)
    last_week = next((week for week in reversed(weeks) if week <= completed), None)
    byes = sorted({team for g in path if g.week == weeks[1]
                   for team, parent in ((g.left, g.left_from), (g.right, g.right_from))
                   if parent is None and team}) if len(weeks) > 1 else []
    games = tuple(SimpleNamespace(team_a_id=g.left, team_b_id=g.right)
                  for g in path if g.week == next_week and g.left and g.right)
    # A pending matchup must not be presented as a known pairing.
    if next_week and len(games) != sum(g.week == next_week for g in path):
        return None, (), (), ()
    recap = tuple({"a": g.left, "b": g.right, "a_points": g.left_points, "b_points": g.right_points}
                  for g in path if g.week == last_week)
    bracket_teams = {team for g in path for team in (g.left, g.right) if team}
    eliminated = sorted(set(t.team_id for t in state.teams) - bracket_teams |
                        {g.loser for g in path if g.week <= completed and g.loser})
    return ({
        "week": next_week or last_week,
        "round_label": _playoff_label(weeks, next_week) if next_week else "Championship review",
        "last_round_label": _playoff_label(weeks, last_week) if last_week else None,
        "last_week": last_week,
        "eliminated": eliminated,
        "knocked_out": sorted({g.loser for g in path if g.week <= completed and g.loser}),
        "champion": path[-1].winner if next_week is None else None,
        "byes": byes if next_week == weeks[0] else [],
        "rounds": [
            {"label": _playoff_label(weeks, week), "week": week,
             "games": [{"left": g.left, "right": g.right, "winner": g.winner,
                        "left_points": g.left_points, "right_points": g.right_points,
                        "left_from": g.left_from, "right_from": g.right_from, "game": g.game}
                       for g in path if g.week == week]}
            for week in weeks
        ],
    }, games, recap, eliminated)


def _title_race(simulation, outcomes, contenders):
    """Check published championship odds independently of lineup scenarios."""
    if not outcomes or not contenders:
        return None
    result = simulation.simulation_result
    count = getattr(result, "simulation_count", None)
    if not count or count < 1 or len(outcomes) != len(result.outcomes):
        return None
    total = 0
    for row in outcomes.values():
        chance = row.championship_probability
        if (row.championship_unavailability_reason or row.simulation_count != count
                or chance is None or not 0 <= chance <= 1
                or (row.team_id not in contenders and chance != 0)):
            return None
        total += chance
    if abs(total - 1) > 1e-8:
        return None
    warnings = getattr(simulation.league_view.context, "warnings", ())
    return {"simulations": count, "provisional": any(w.code == "provisional_bench_coverage" for w in warnings)}


def _last_meeting(game, slates):
    for week, games in reversed(slates.items()):
        for played in games:
            points = {played.team_a_id: played.team_a_points, played.team_b_id: played.team_b_points}
            if game["a"] in points and game["b"] in points:
                return {"week": week, "a_points": points[game["a"]], "b_points": points[game["b"]]}
    return None


def _draft_board(state, names, playoff_rules, by_id, recap_week):
    """Render independently verified ownership and State-backed positions."""
    season = state.league.season + 1
    rounds = state.league.rules.rookie_draft_rounds
    if rounds != 3:
        return None, {}, {}, {}
    pick_owners = {x.pick_id: x.owner_team_id for x in state.pick_ownership}
    unconfirmed = state.unconfirmed_pick_ids()
    groups = defaultdict(list)
    for pick in state.draft_picks:
        if pick.season == season and pick.round <= rounds and pick.original_team_id in names:
            groups[(pick.original_team_id, pick.round)].append(pick)
    if not groups:
        return None, {}, {}, {}
    positions = pick_positions(state)
    settled = {}
    rows = []
    by_origin = {}
    holdings = defaultdict(list)
    first_owners = {}
    for origin in sorted(names):
        picks = [group[0] if len(group := groups.get((origin, r), ())) == 1 else None
                 for r in range(1, rounds + 1)]
        owners = [pick_owners.get(p.pick_id) if p and p.pick_id not in unconfirmed else None for p in picks]
        if owners[0] in names:
            first_owners[origin] = owners[0]
        results = [positions[p.pick_id] for p in picks if p]
        slots = {item.slot for item in results if item.slot}
        conflict = len(slots) > 1 or any(item.status == "conflict" for item in results)
        complete = len(results) == rounds and all(item.slot for item in results)
        slot = next(iter(slots)) if complete and not conflict else None
        if slot:
            settled[origin] = slot
        status = ("conflict" if conflict else "official" if slot and all(
            item.status == "official" for item in results
        ) else "settled" if slot else "provisional" if any(
            item.status == "provisional" for item in results
        ) else "projected")
        rows.append({"origin": names[origin], "owners": [names.get(owner) for owner in owners],
                     "slot": slot, "status": status})
        by_origin[origin] = rows[-1]
        for number, owner in enumerate(owners, 1):
            if owner in names:
                # Preserve team identity through conflict resolution and board sorting.
                holdings[owner].append((number, rows[-1]))
    used = Counter(row["slot"] for row in rows if row["slot"] is not None)
    for row in rows:
        if row["slot"] is not None and used[row["slot"]] > 1:
            row.update(slot=None, status="conflict")
    rows.sort(key=lambda row: (row["slot"] is None, row["slot"] or 0, row["origin"].casefold()))
    board = {"season": season, "rows": rows}
    exits = [g.loser for g in state.winners_bracket if g.week == recap_week and g.loser]
    if len(exits) == 2 and all(t in settled and by_origin[t]["status"] == "settled" for t in exits):
        descriptions, records = [], []
        for team in sorted(exits, key=settled.get):
            wins, losses, ties = by_id[team]["record"]
            records.append(wins + ties / 2)
            record = f"{wins}–{losses}" + (f"–{ties}" if ties else "")
            pick = f"1.{settled[team]:02d}"
            holder = first_owners.get(team)
            if holder and holder != team:
                descriptions.append(f"The {pick} from {names[team]} ({record}) belongs to {names[holder]}.")
            else:
                descriptions.append(f"{names[team]} ({record}) landed at {pick}.")
        basis = "Regular-season records" if records[0] != records[1] else "League tiebreakers"
        board["settlement_note"] = " ".join([f"{basis} set the order.", *descriptions])
    return board, holdings, first_owners, by_origin


def _playoff_pick_watch(playoff, previews, first_owners):
    """Follow the rights still in the title race without projecting any draft slot."""
    if playoff["last_week"] is None or not previews:
        return {}
    origins = [g[side] for g in previews for side in ("a", "b")]
    if not all(origin in first_owners for origin in origins):
        return {}
    watch = defaultdict(list)
    for origin in origins:
        owner = first_owners[origin]
        if owner != origin:
            watch[owner].append(origin)
    field = {"Semifinals": "semifinalists", "Championship": "finalists"}.get(playoff["round_label"])
    if field and all(first_owners[t] in playoff["eliminated"] for t in origins):
        playoff["draft_story"] = (
            f"Every first-round pick from the {field} belongs to a team already out of the title race."
        )
    return watch


def _picks_in_hand(picks):
    return [{"round": number, "slot": row["slot"]}
            for number, row in sorted(picks, key=lambda p: (p[0], p[1]["slot"] is None, p[1]["slot"]))]


def _pick_story(team_id, origins, previews, names, picks, complete_board, semifinal):
    if not origins:
        return None
    if len(origins) == 2 and semifinal:
        a, b = origins
        if any({g["a"], g["b"]} == {a, b} for g in previews):
            return (f"{names[team_id]} holds the firsts from both {names[a]} and {names[b]}. "
                    "Whichever team advances, one of those picks will come from a finalist.")
        return (f"If {names[a]} and {names[b]} both advance, "
                f"{names[team_id]} will hold both finalists’ first-round picks.")
    if len(origins) == 1:
        source = names[origins[0]]
        locked = sorted(row["slot"] for number, row in picks if number == 1 and row["slot"] is not None)
        if complete_board and locked:
            numbers = [f"1.{slot:02d}" for slot in locked]
            listed = " and ".join([", ".join(numbers[:-1]), numbers[-1]]) if len(numbers) > 1 else numbers[0]
            return f"{names[team_id]} owns {listed}. The first-round pick from {source} is still in play, too."
        return (f"{names[team_id]} holds the first-round pick from {source}. "
                "A win this week would make it a finalist’s pick." if semifinal else
                f"{names[team_id]} owns the first-round pick from {source}, a team still playing for the title.")
    return f"{names[team_id]} holds firsts from {len(origins)} teams still playing for the title."


def _rank_by_results(teams):
    # Same observed components of the power index, normalized to 100.
    if len(teams) < 2 or any(team["recent_credit"] is None for team in teams):
        return False
    for team in teams:
        wins, losses, ties = team["record"]
        team["power_rating"] = (100 / 55) * (
            25 * team["all_play"] + 20 * team["recent_credit"] / team["recent_opportunities"]
            + 10 * (wins + .5 * ties) / (wins + losses + ties)
        )
    teams.sort(key=lambda team: (-team["power_rating"], team["id"]))
    for rank, team in enumerate(teams, 1):
        team["rank"] = rank
    return True


def build_weekly_report(
    state: LeagueState,
    simulation: LiveSimulationAnalyticsResult | None,
    *,
    franchise_names: dict[str, str] | None = None,
    lineup_loader=None,
    receipt_loader=None,
    forecast_evidence=None,
    value_evidence=None,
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
    # The opening issue carries the final ranking. Once a playoff week has
    # finished, the magazine is about the bracket, even if its feed is incomplete.
    ranking_phase = (
        "playoffs" if completed is not None and season_end is not None and completed > season_end
        else "final" if completed is not None and completed == season_end
        else "regular"
    )
    slates = _complete_slates(state, team_ids, cutoff)
    missing = sorted(set(range(1, cutoff + 1)) - slates.keys())
    preview_week = completed + 1 if completed is not None and (season_end is None or completed < season_end) else None
    preview_games = [game for game in state.matchups if game.week == preview_week]
    if any(game.team_a_points is not None for game in preview_games):
        preview_games = []
    playoff_rules = resolved_playoff_rules_from_league_state(state)
    playoff, postseason_games, postseason_recap, eliminated = _playoff_edition(
        state, playoff_rules, completed, season_end
    )
    if playoff:
        preview_week = playoff["week"] if postseason_games else None
        preview_games = postseason_games
    state_id = state.state_id
    exact = simulation is not None and simulation.league_view.context.league_state_id == state_id
    final = bool(playoff and playoff["round_label"] == "Championship" and len(preview_games) == 1
                 and playoff["last_round_label"] == "Semifinals" and not playoff["champion"])
    context = simulation.league_view.context if exact else None
    if final and context:
        exact = (getattr(context, "as_of", state.as_of) == state.as_of
                 and getattr(context, "league_id", state.league.league_id) == state.league.league_id)
    outcomes = {row.team_id: row for row in simulation.simulation_result.outcomes} if exact else {}
    if set(outcomes) != team_ids or any(not isfinite(row.expected_wins) for row in outcomes.values()):
        outcomes = {}
    preparation = simulation.scenario_preparation if exact else None
    preparation = preparation if preparation is not None and preparation.source_state_id == state_id else None
    weekly_scoring = tuple(
        row
        for row in preparation.forward_weekly_scoring if row.week == preview_week
    ) if preparation is not None and preview_week is not None else ()
    if final:
        counts = Counter(row.team_id for row in weekly_scoring)
        weekly_scoring = tuple(row for row in weekly_scoring if counts[row.team_id] == 1
                               and "explicit_unfilled_zero" not in row.model_version and _scoring_note(row))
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

    ranking_mode = None
    if ranking_phase != "playoffs" and not missing:
        _rank_by_weekly_power(teams, weekly_scoring)
        if teams and teams[0]["rank"] is not None:
            ranking_mode = "power"
        elif ranking_phase == "final" and _rank_by_results(teams):
            ranking_mode = "results"

    recap = [{
        "a": game.team_a_id, "b": game.team_b_id,
        "a_points": game.team_a_points, "b_points": game.team_b_points,
    } for game in slates.get(cutoff, ())]
    # The regular-season edition already has score and lineup receipts. Do not
    # acquire fresh playoff box-score inputs just to render the report.
    pairs = lineup_loader(slates, cutoff) if lineup_loader and recap and not postseason_recap else {}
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
    recap_week = cutoff if recap else None
    if ranking_phase == "playoffs":
        recap = list(postseason_recap)
        recap_week = playoff["last_week"] if postseason_recap and playoff else None
    draft_board, holdings, first_owners, by_origin = (
        _draft_board(state, names, playoff_rules, by_id, playoff["last_week"]) if playoff else (None, {}, {}, {})
    )
    offseason = []
    if playoff:
        opening_edition = ranking_phase == "final" and playoff["last_week"] is None
        contenders = {game[side] for game in previews for side in ("a", "b")}
        if not opening_edition and previews:
            playoff["title_race"] = _title_race(simulation, outcomes, contenders)
            if not missing:
                for game in previews:
                    game["last_meeting"] = _last_meeting(game, slates)
        if final:
            depth = offseason_rosters(state, simulation if exact else None, value_evidence)
            cutoff_at = getattr(context, "forecast_evaluation_as_of", None)
            if cutoff_at and getattr(forecast_evidence, "simulation_evaluation_as_of", None) != cutoff_at:
                forecast_evidence = None
            playoff["final"] = final_evidence(state, playoff_rules, playoff, teams, previews[0],
                                              slates, missing, preparation, forecast_evidence, week_points,
                                              simulation if exact and playoff.get("title_race") else None)
            if exact and context:
                playoff["final"]["weekly_bridge"] = any(
                    w.code == "weekly_mean_decomposition_provisional" for w in getattr(context, "warnings", ()))
            if exact and getattr(context, "generated_at", None):
                playoff["final"]["published_at"] = context.generated_at.isoformat()
        newest_losses = {g.loser: g for g in state.winners_bracket
                         if g.week == playoff["last_week"] and g.loser in eliminated}
        newest = sorted(newest_losses,
                        key=lambda t: (abs(newest_losses[t].left_points-newest_losses[t].right_points), t))
        older = sorted(set(eliminated)-set(newest), key=lambda t: (names[t].casefold(), t))
        if older:
            shift = 2 * (completed-season_end) % len(older)
            older = older[shift:] + older[:shift]
        watch = _playoff_pick_watch(playoff, previews, first_owners)
        older.sort(key=lambda t: -len(watch.get(t, ())))
        scorers = sorted((t for t in teams if t["points_per_game"] is not None),
                         key=lambda t: (-t["points_per_game"], t["id"]))
        scoring_order = {t["id"]: i for i, t in enumerate(scorers, 1)}
        seen_angles = set()
        known_board = draft_board and all(all(row["owners"]) for row in draft_board["rows"])
        known_firsts = len(first_owners) == len(team_ids)
        expanded = bool(newest) and (final or playoff["round_label"] == "Semifinals")
        opponents = {}
        if expanded and not missing:
            for week, games in slates.items():
                for game in games:
                    opponents[game.team_a_id, week] = game.team_b_id
                    opponents[game.team_b_id, week] = game.team_a_id
        for team_id in newest + older:
            if not opening_edition and not expanded and len(offseason) == 4:
                break
            team = by_id[team_id]
            name = names[team_id]
            loss = newest_losses.get(team_id)
            picks = holdings.get(team_id, ())
            count = sum(number == 1 for number, _ in picks) if known_firsts else None
            ppg = team["points_per_game"]
            notes = []
            options = []
            interest = _pick_story(team_id, watch.get(team_id), previews, names, picks, known_board,
                                   playoff["round_label"] == "Semifinals")
            if expanded:
                row = semifinal_story(team, names=names, opponents=opponents, field=contenders | set(newest) if final else contenders,
                                      exits=newest_losses, picks=picks, by_origin=by_origin if known_board else {},
                                      first_owners=first_owners, interest=interest)
                if known_board:
                    row["picks"] = _picks_in_hand(picks)
                if final:
                    final_offseason(row, state, team, loss, names, picks, known_board, not missing, depth.get(team_id),
                                    opening_week=playoff_rules.round_weeks[0])
                offseason.append(row)
                continue
            if interest:
                options.append(("watch_" + team_id, interest))
            if loss:
                margin = abs(loss.left_points-loss.right_points)
                notes.append(f"Lost to {names[loss.winner]} by {margin:.2f}")
                if count is not None and count > 1 and margin < 6:
                    options.append(("reload", f"With {count} firsts in hand, would you move one for a proven starter and still pick in Round 1?"))
                elif known_board and picks and all(number == 3 for number, _ in picks):
                    options.append(("thirds", f"{names[first_owners[team_id]]} owns this team’s first-round pick. "
                                    "As things stand, the wait for a rookie lasts until Round 3."))
                elif margin < 6:
                    options.append(("close", f"{name} was one scoring play from advancing. Is this a lineup to keep intact or to spend a pick improving?"))
                else:
                    options.append(("loss", f"After a {margin:.2f}-point exit, can {name} find another weekly starter without giving up long-term depth?"))
            if ppg is not None:
                notes.append(f"{ppg:.1f} regular-season PPG")
            if count is not None:
                notes.append(f"{count} upcoming {'first' if count == 1 else 'firsts'}")
            if scoring_order.get(team_id, len(scorers)+1) <= max(1, len(scorers)//3):
                options.append(("strong", f"{name} finished {scoring_order[team_id]} in scoring but is out. What’s worth changing on a roster that already puts up points?"))
            if count is not None and count > 1:
                options.append(("multiple", f"{name} has {count} firsts. Make every pick, or turn one into a starter who can help Week 1?"))
            elif count == 1:
                options.append(("one", f"What kind of starter would make it worth moving {name}’s only first?"))
            elif count == 0:
                options.append(("none", f"With no first, does {name} move a veteran to get back into Round 1 or shop for help with later picks?"))
            if known_board and len(picks) - count >= 2:
                options.append(("later", f"{name} holds {len(picks) - count} picks in Rounds 2 and 3. Keep the extra swings, or bundle some of them for one earlier pick?"))
            if team["listed_players"] and team["preview_mean"] is not None:
                anchor = team["listed_players"][0]["name"]
                options.append(("lineup", f"The saved lineup still gives {anchor} a prominent role. Where does {name} find the next starter around him?"))
            choice = next((candidate for candidate in options if candidate[0] not in seen_angles), None)
            if choice is None:
                if loss:
                    # Match the opponent and margin even when two exits share an angle.
                    choice = ("another_loss", f"After facing {names[loss.winner]}, where can {name} close that {margin:.2f}-point gap first?")
                elif opening_edition and team_id in scoring_order:
                    rank = scoring_order[team_id]
                    fix = ("Where can the lineup add points without giving up a future starter?"
                           if rank > len(scorers) / 2
                           else "Which position needs the depth to turn that scoring into a playoff spot?")
                    choice = ("scoring_" + team_id, f"{name} finished {rank} of {len(scorers)} in scoring. {fix}")
                elif opening_edition:
                    choice = ("reset_" + team_id, f"Which lineup spot should {name} address first before next season?")
                else:
                    continue
            angle, question = choice
            seen_angles.add(angle)
            offseason.append({"team": name, "note": " · ".join(notes), "question": question, "newly_out": bool(loss)})
            if known_board and not opening_edition:
                offseason[-1]["picks"] = _picks_in_hand(picks)
        # Give both paths to the championship equal billing.
        closest = min((g for g in previews if g["a_win_estimate"] is not None and g["b_win_estimate"] is not None),
                      key=lambda g: (abs(g["a_win_estimate"]-g["b_win_estimate"]), g["a"], g["b"]), default=None)
        if not previews and newest:
            loss = newest_losses[newest[0]]
            playoff["editorial"] = {"headline": f"{names[loss.winner]} takes the title",
                "deck": f"{names[loss.winner]} beat {names[loss.loser]} by {abs(loss.left_points-loss.right_points):.2f} in the final."}
        elif newest and playoff["round_label"] == "Semifinals" and len(previews) == 2:
            deck = f"The winners meet in Week {playoff_rules.round_weeks[-1]} for the championship."
            winners = {g.winner for g in newest_losses.values()}
            if len(newest) == 2 and all((g["a"] in winners) != (g["b"] in winners) for g in previews):
                margins = sorted(abs(g.left_points - g.right_points) for g in newest_losses.values())
                deck = (f"One team won by {margins[1]:.2f} points, the other by {margins[0]:.2f}. "
                        "Both now face opponents coming off a bye.")
            playoff["editorial"] = {"headline": "Four teams. Two spots in the final.", "deck": deck}
        elif newest and playoff["round_label"] == "Championship" and len(previews) == 1:
            playoff["editorial"] = {"headline": "One win from the title",
                "deck": f"{names[previews[0]['a']]} and {names[previews[0]['b']]} meet for the championship."}
        elif closest and abs(closest["a_win_estimate"]-closest["b_win_estimate"]) < .08:
            playoff["editorial"] = {"headline": "A game nobody gets to pencil in",
                "deck": f"{names[closest['a']]} and {names[closest['b']]} are less than eight percentage points apart in the saved forecast."}
        elif len(previews) == 2 and len(playoff["byes"]) == 2:
            waiting = " and ".join(names[t] for t in playoff["byes"])
            playoff["editorial"] = {"headline": "Two games. Two teams waiting.",
                                   "deck": f"{waiting} get the week off. Four teams have to earn the right to play them."}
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
        "season": state.league.season, "week": (playoff["week"] if playoff else completed if ranking_phase == "playoffs" else preview_week or cutoff or None),
        "recap_week": recap_week, "preview_week": preview_week,
        "playoff": playoff, "draft_board": draft_board, "offseason": offseason, "ranking_mode": ranking_mode, "ranking_phase": ranking_phase,
        "regular_season_left": left, "longest_shot": longest_shot, "late_race_story": late_story, "playoff_race_field": race_field,
        "playoff_routes": final_week_routes(teams, previews, rules.playoff_team_count, playoff_rules)
        if left == 1 and not missing else {},
        "ranking_scoring_basis": sorted({row.model_version.removesuffix(":explicit_unfilled_zero") for row in weekly_scoring}) if ranking_mode == "power" else [],
        "playoff_spots": rules.playoff_team_count, "missing_weeks": missing,
        "has_playoff_byes": bool(playoff_rules and playoff_rules.bye_seeds),
        "teams": teams, "features": features, "recap": recap, "matchups": previews,
    }
