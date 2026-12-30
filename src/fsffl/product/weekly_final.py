"""Read-only championship evidence for The Weekly."""
from math import isclose

from fsffl.forecast.models import ForecastHorizon
from fsffl.team_utility import optimize_team_lineup
from fsffl.team_utility.scoring import build_bye_aware_weekly_team_scoring_panel
from .simulation_forecasts import missing_active_ids, postseason_bench_gap_teams, require_forward_simulation_evidence
from .simulation_runtime import simulation_forecast_dependency_fingerprint


def starter_comparison(state, preparation, evidence, week, ids, panel, publication):
    """Inspect only the two legal WEEK lineups. Baseline assignments contain ROS totals."""
    if not evidence or not (preparation or publication):
        return None
    try:
        require_forward_simulation_evidence(state, evidence, league_odds=True)
        rows = evidence.simulation_forward_forecasts
        cutoff = evidence.simulation_evaluation_as_of
        if (not rows or evidence.simulation_basis != "current_rest_of_season"
                or cutoff < state.as_of or any(row.as_of > cutoff for row in rows)):
            return None
        if preparation:
            if (not all(team in panel for team in ids)
                    or preparation.forecast_fingerprint != simulation_forecast_dependency_fingerprint(
                        rows, forecast_model_version=evidence.model_version)):
                return None
        else:
            # A bench gap on an eliminated roster suppresses league-wide scenarios.
            # Require both complete published finalist lineups to match independently.
            context = publication.league_view.context
            missing = missing_active_ids(state, {row.player_id for row in rows})
            if missing != set(getattr(evidence, "simulation_missing_player_ids", ())):
                return None
            gaps = postseason_bench_gap_teams(state, missing)
            if (publication.scenario_preparation is not None or not gaps or gaps.intersection(ids)
                    or getattr(context, "forecast_evaluation_as_of", None) != cutoff
                    or not any(w.code == "postseason_bench_coverage" for w in getattr(context, "warnings", ()))):
                return None
            saved = {v.team_id: v.optimized_lineup for v in getattr(publication, "team_views", ()) if v.team_id in ids}
            for team in ids:
                if (not saved.get(team) or saved[team].unfilled_slots
                        or saved[team] != optimize_team_lineup(
                            state, rows, team_id=team, as_of=cutoff,
                            horizon=ForecastHorizon.REST_OF_SEASON, allow_unfilled_slots=True)):
                    return None
        lineups = {}
        computed = build_bye_aware_weekly_team_scoring_panel(
            state, rows, team_ids=ids, weeks=(week,), as_of=cutoff,
            horizon=ForecastHorizon.REST_OF_SEASON,
            inspect_lineup=lambda w, lineup: lineups.update({lineup.team_id: lineup}),
        )
        if not preparation:
            panel = {row.team_id: row for row in computed}
            if set(panel) != set(ids):
                return None
    except (ValueError, TypeError, KeyError):
        return None
    names = {p.player_id: p.full_name for p in state.players}
    slots = {}
    for i, team in enumerate(ids):
        lineup = lineups.get(team)
        if (not lineup or lineup.unfilled_slots or lineup.horizon != ForecastHorizon.WEEK
                or not isclose(sum(a.expected_points for a in lineup.assignments),
                               panel[team].mean_points, abs_tol=1e-6)):
            return None
        for a in lineup.assignments:
            sides = slots.setdefault(a.slot.value, [[], []])
            sides[i].append(dict(player=names[a.player_id], points=a.expected_points, position=a.position.value))
    return dict(as_of=cutoff.isoformat(), slots=slots) if slots else None


def confirmed_seeds(teams, rules, playoff):
    """Qualify standings against observed entrants and byes. Never infer seed from bracket side."""
    if (rules.seeding_policy != "overall_standings"
            or rules.standings_tiebreak_policy != "wins_then_points_for_then_team_id_v1"
            or any(not t["record"] for t in teams)):
        return {}
    def key(t):
        return t["record"][0] + t["record"][2] / 2, round(sum(g["points"] for g in t["history"]), 2)

    ordered = sorted(teams, key=key, reverse=True)
    field = {t["id"] for t in ordered[:rules.playoff_team_count]}
    if (field != set(playoff["knocked_out"]) | {g[k] for g in playoff["rounds"][-1]["games"]
                                              for k in ("left", "right")}
            or len({key(t) for t in ordered}) != len(ordered)):
        return {}
    byes = {g[k] for g in playoff["rounds"][1]["games"] for k in ("left", "right")
            if g[k + "_from"] is None}
    if byes != {ordered[i-1]["id"] for i in rules.bye_seeds}:
        return {}
    return {t["id"]: i for i, t in enumerate(ordered, 1) if t["id"] in field}


def final_evidence(state, rules, playoff, teams, game, slates, missing, prep, evidence, panel, publication):
    ids = game["a"], game["b"]
    meetings = []
    for week, games in slates.items():
        for g in games:
            if {g.team_a_id, g.team_b_id} == set(ids):
                scores = {g.team_a_id: g.team_a_points, g.team_b_id: g.team_b_points}
                meetings.append(dict(week=week, scores=[scores[t] for t in ids]))
    records = {}
    if not missing:
        for team in ids:
            comparisons = []
            for games in slates.values():
                scores = {k: v for g in games for k, v in (
                    (g.team_a_id, g.team_a_points), (g.team_b_id, g.team_b_points))}
                comparisons.extend((scores[team] > x) - (scores[team] < x) for k, x in scores.items() if k != team)
            records[team] = [comparisons.count(x) for x in (1, -1, 0)]
    return dict(meetings=meetings, all_play=records,
                seeds=confirmed_seeds(teams, rules, playoff) if not missing else {},
                starters=starter_comparison(state, prep, evidence, playoff["week"], ids, panel, publication))


def final_offseason(row, state, team, loss, names, picks, known_board, complete, interest):
    """Pair the exit with the specific decision the verified inventory allows."""
    team_id = team["id"]
    games = team["history"] if complete else []
    if not loss:
        if games and not interest and row["question"].endswith("against the rest of the league."):
            losses = [g for g in games if g["result"] == "L"]
            close = [g for g in losses if g["opposingPoints"] - g["points"] < 6]
            if close:
                g = min(close, key=lambda g: g["opposingPoints"] - g["points"])
                row["question"] = (f"{len(close)} of {len(losses)} losses came by under six points. "
                                   f"The closest was {g['opposingPoints']-g['points']:.2f} against {g['opponent']}.")
            elif losses:
                g = max(losses, key=lambda g: g["points"])
                row["question"] = (f"Even {g['points']:.2f} in Week {g['week']} fell short. "
                                   f"{g['opponent']} scored {g['opposingPoints']:.2f}.")
        return
    prior = next((g for g in state.winners_bracket if g.winner == team_id), None)
    if prior:
        row["analysis"] = (f"After beating {names[prior.loser]} by "
                           f"{abs(prior.left_points-prior.right_points):.2f} in Week {prior.week}, "
                           f"{team['name']} fell one win short of the final. " + row["analysis"])
    if not known_board or "?" in row["question"]:
        return
    firsts = [p for r, p in picks if r == 1]
    if not firsts:
        choice = "Is it worth moving a veteran to get back into Round 1?"
    elif len(picks) - len(firsts) > 2:
        choice = (f"With {len(picks)-len(firsts)} picks after Round 1, can {team['name']} "
                  "package two to move up without spending a first?")
    else:
        slot = firsts[0]["slot"]
        asset = f"1.{slot:02d}" if slot else "a first-round pick"
        choice = f"Would you trade {asset} for a starter or use it to add a rookie?"
    scored = loss.left_points if loss.left == team_id else loss.right_points
    conceded = loss.right_points if loss.left == team_id else loss.left_points
    if games and row.get("records") and not interest:
        high = max(g["points"] for g in games)
        if conceded > high:
            row["question"] = f"Even a repeat of the regular-season high would have left a {conceded-high:.2f}-point gap."
        elif scored < team["points_per_game"]:
            row["question"] = f"The offense fell {team['points_per_game']-scored:.2f} points below its regular-season average."
    row["question"] += " " + choice
