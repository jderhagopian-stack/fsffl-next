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
    slots, decisions = {}, {}
    for i, team in enumerate(ids):
        lineup = lineups.get(team)
        if (not lineup or lineup.unfilled_slots or lineup.horizon != ForecastHorizon.WEEK
                or not isclose(sum(a.expected_points for a in lineup.assignments),
                               panel[team].mean_points, abs_tol=1e-6)):
            return None
        # A saved depth chart and an optimized Week lineup are distinct. Compare
        # personnel, ignoring permutations of RB/FLEX or QB/SUPERFLEX slots.
        roster = next((t.roster for t in state.team_states if t.team_id == team), ())
        starting = {r.player_id for r in roster if r.slot.value not in ("IR", "BENCH", "TAXI")}
        bench = {r.player_id for r in roster if r.slot.value == "BENCH"}
        projected = {a.player_id for a in lineup.assignments}
        incoming = sorted((a for a in lineup.assignments if a.player_id in bench),
                          key=lambda a: -a.expected_points)
        outgoing = sorted(starting - projected)
        if (incoming and len(incoming) == len(outgoing) <= 2 and starting.isdisjoint(bench)
                and len(starting) == len(projected) and all(pid in names for pid in outgoing)):
            decisions[team] = dict(incoming=[names[a.player_id] for a in incoming],
                                   outgoing=[names[pid] for pid in outgoing])
        for a in lineup.assignments:
            sides = slots.setdefault(a.slot.value, [[], []])
            sides[i].append(dict(player=names[a.player_id], points=a.expected_points, position=a.position.value))
    return dict(as_of=cutoff.isoformat(), slots=slots, decisions=decisions) if slots else None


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
    """Use the saved roster as a planning snapshot, never as a historical box score."""
    tid = team["id"]
    games = team["history"] if complete else []
    players = {p.player_id: p for p in state.players}
    ages = {p.player_id: p.age_years for p in state.player_states}
    roster = next((r.roster for r in state.team_states if r.team_id == tid), ())
    active = [(players[r.player_id], int(ages[r.player_id])) for r in roster
              if r.slot.value not in ("BENCH", "IR", "TAXI") and r.player_id in players
              and ages.get(r.player_id) and 18 <= ages[r.player_id] <= 60]
    active.sort(key=lambda pair: (-pair[1], pair[0].full_name))
    qbs = [(p.full_name, age) for p, age in active if p.position.value == "QB"]
    firsts = [pick for rnd, pick in picks if rnd == 1]
    seconds = sum(rnd == 2 for rnd, _ in picks)
    if loss:
        prior = next((g for g in state.winners_bracket if g.winner == tid), None)
        score = loss.left_points if loss.left == tid else loss.right_points
        margin = abs(loss.left_points - loss.right_points)
        if games:
            average = team["points_per_game"]
            higher = sum(g["points"] > score + margin for g in games)
            if prior:
                row["analysis"] = (f"The {abs(prior.left_points-prior.right_points):.2f}-point win against "
                                   f"{names[prior.loser]} bought one more week. A {score:.2f} semifinal "
                                   f"left the offense {abs(average-score):.1f} points "
                                   f"{'below' if average > score else 'above'} its regular-season average.")
            else:
                row["analysis"] = (f"After the bye, {score:.2f} left a {margin:.2f}-point deficit. "
                                   f"In {higher} of {len(games)} regular-season weeks this team scored "
                                   f"more than the {score+margin:.2f} it faced in the semifinal.")
    if not known_board or not active:
        if games:
            low = min(games, key=lambda g: g["points"])
            high = max(games, key=lambda g: g["points"])
            row["question"] = (f"Compare the starters from Week {low['week']} ({low['points']:.1f}) "
                               f"and Week {high['week']} ({high['points']:.1f}) before committing to a new starter.")
        return
    oldest, age = active[0]
    name = oldest.full_name
    pos = oldest.position.value
    young = [p.full_name for p, a in active if a <= 25 and p.position.value == "WR"]
    backs = [(p.full_name, a) for p, a in active if p.position.value == "RB" and a >= 30]
    if not picks and len(backs) >= 2 and loss:
        plan = (f"{backs[0][0]} ({backs[0][1]}) and {backs[1][0]} ({backs[1][1]}) share the backfield. "
                "With no rookie picks, look for a waiver back with a clear route to carries. "
                f"That leaves trade flexibility for cover behind {name} at {pos}.")
    elif not picks:
        plan = (f"{name} is {age}. Start with a succession plan at {pos}. With no rookie picks, "
                "compare the best waiver option with the cost of a younger backup before an opening forces a deal.")
        if age < 30:
            plan = f"Check the waiver pool for cover behind {name} at {pos}. There are no incoming rookie picks to fill a vacancy."
        elif loss and len(active) > 1 and active[1][1] >= 30:
            plan += f" The next decision is cover for {active[1][0].full_name}, now {active[1][1]}."
    elif not firsts and seconds and len(qbs) >= 2 and qbs[1][1] >= 30:
        plan = (f"{qbs[0][0]} ({qbs[0][1]}) and {qbs[1][0]} ({qbs[1][1]}) fill the two QB roles. "
                "Price a younger passer against the cost of moving up from Round 2.")
        if loss and seconds > 1:
            plan += " Keep the other second available for a player who can start right away."
    elif not firsts and not seconds:
        plan = (f"{name} is {age}. Scout developmental {pos} options now so a third-round flyer "
                "has time to earn a role.")
    elif len(firsts) >= 3 and young:
        plan = (f"{young[0]} is one of {len(young)} receivers aged 25 or younger in the lineup. "
                "Use the early haul to build around that group before adding another wideout.")
    elif len(firsts) > 1 and len(qbs) >= 2 and seconds and age >= 30 and pos == "QB":
        plan = (f"With {qbs[0][0]} and {qbs[1][0]} in the QB slots, "
                "shop a second for flex depth before committing a first to another passer.")
    elif len(firsts) > 1 and all(p["slot"] is not None for p in firsts) and games:
        recent = [g["points"] for g in games[-4:]]
        plan = (f"The closing stretch ranged from {min(recent):.1f} to {max(recent):.1f}. "
                f"Price a steady {pos} alongside {name} with the later first.")
    elif len(firsts) == 2 and age >= 30 and pos == "RB":
        plan = (f"{name} is {age}. Compare the cost of moving up for a lead back with drafting two "
                "runners who have different paths to carries.")
    elif len(firsts) > 1:
        plan = (f"{name} is {age}. With multiple firsts, weigh a move up for a long-term {pos} against taking two shots at the position."
                if age >= 30 else f"Compare rookie {pos} options with {name} before bundling firsts for one starter.")
    elif not firsts:
        plan = f"Line up a potential successor to {name} ({age}) at {pos} before deciding whether to move up from Round 2."
    elif len(picks) == 1:
        plan = f"Before trading down, flag the last rookie who could eventually replace {name} ({age}) at {pos}."
    elif len(young) >= 2 and len(picks) >= 5:
        plan = (f"Build around {young[0]} and {young[1]} at WR. Test the market for a starting {pos} "
                "with later picks before spending the first.")
    elif games and max(g["points"] for g in games[-4:]) - min(g["points"] for g in games[-4:]) > 60:
        run = [g["points"] for g in games[-4:]]
        plan = (f"The last four ranged from {min(run):.1f} to {max(run):.1f}. "
                f"Check the cost of a reliable {pos} behind {name} before chasing another big week.")
    elif age >= 30:
        plan = f"At {age}, {name} needs a succession plan. Compare a rookie {pos} with a short-term backup and save the first for upside."
    else:
        plan = f"Test whether a later pick buys competition for {name} at {pos}. Keep the first free for the best rookie available."
    row["question"] = plan
