"""Read-only championship evidence for The Weekly."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import isclose, isfinite

from fsffl.forecast.models import ForecastHorizon
from fsffl.state.models import RosterSlot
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


@dataclass(frozen=True)
class _DepthPlayer:
    name: str
    position: str
    slot: str
    age: float | None
    active: bool
    market: float | None
    projected_slot: str | None


def _published_slots(state, view, roster, state_id):
    """Use only the complete saved ROS optimization for this exact roster."""
    if not getattr(view, "context", None) or not getattr(view, "optimized_lineup", None):
        return {}
    line, context = view.optimized_lineup, view.context
    if (context.league_state_id != state_id or context.as_of != state.as_of
            or context.league_id != state.league.league_id or line.team_id != view.team_id
            or line.as_of != context.forecast_evaluation_as_of or line.as_of < state.as_of
            or line.horizon != ForecastHorizon.REST_OF_SEASON or line.unfilled_slots
            or {(r.player_id, r.roster_slot) for r in view.players} != {(r.player_id, r.slot) for r in roster}):
        return {}
    playable = {r.player_id for r in roster if r.slot not in (RosterSlot.TAXI, RosterSlot.IR)}
    slots = {a.player_id: a.slot.value for a in line.assignments}
    return slots if slots.keys() <= playable and len(slots) == len(line.assignments) else {}


def offseason_rosters(state, simulation, values):
    """Keep every development and reserve slot. A missing forecast never erases a player."""
    players = {p.player_id: p for p in state.players}
    statuses = {p.player_id: p for p in state.player_states if p.as_of <= state.as_of}
    owners = Counter(r.player_id for t in state.team_states for r in t.roster)
    state_id = state.state_id
    views = {v.team_id: v for v in getattr(simulation, "team_views", ())}
    market = {}
    if values and getattr(values, "league_state_id", None) == state_id:
        for r in getattr(values, "fsffl_cardinal_values", ()):
            if (r.asset_kind == "player" and r.authority_status == "authoritative_market_cardinal"
                    and r.market_context_id == values.market_context_id and r.as_of <= state.as_of
                    and isfinite(r.score)):
                market[r.asset_id] = r.score
    blocked = {p.player_id for p in state.player_week_availability
               if p.week == state.completed_through_week + 1 and p.status == "unavailable"}
    result = {}
    for team in state.team_states:
        if not team.roster or any(r.player_id not in players or r.player_id not in statuses
                                  or owners[r.player_id] != 1 for r in team.roster):
            continue
        slots = _published_slots(state, views.get(team.team_id), team.roster, state_id)
        rooms = defaultdict(list)
        for entry in team.roster:
            pid = entry.player_id
            player, status = players[pid], statuses[pid]
            active = bool(status.status == "active" and not status.nfl_injured_reserve
                          and pid not in blocked and entry.slot not in (RosterSlot.IR, RosterSlot.TAXI))
            rooms[player.position.value].append(_DepthPlayer(
                player.full_name, player.position.value, entry.slot.value, status.age_years,
                active, market.get(pid), slots.get(pid)))
        result[team.team_id] = dict(rooms)
    return result


def _market_leader(room):
    """Only compare complete rooms, on a common exchange scale, never as intrinsic value."""
    if len(room) < 2 or any(p.market is None for p in room):
        return None
    top, second = sorted(room, key=lambda p: -p.market)[:2]
    return top if top.market > second.market else None


def _roster_angle(rooms, rules, picks, exit_game, games):
    required = {r.slot.value: r.count for r in rules.lineup}
    qbs, backs, receivers, ends = (rooms.get(pos, []) for pos in ("QB", "RB", "WR", "TE"))
    firsts, seconds, thirds = (sum(r == rnd for r, _ in picks) for rnd in (1, 2, 3))
    superflex = required.get("SUPERFLEX")
    reserve = [p for p in qbs if p.slot == "IR"]
    bench = [p for p in qbs if p.slot == "BENCH"]
    prospects = [p for p in qbs if p.slot == "TAXI"]
    qb_lead = _market_leader(qbs)
    te_lead = _market_leader(ends)
    # Reserve status and active depth answer different questions. Do not price
    # a succession move from the selected starters' ages.
    if exit_game and reserve and bench:
        backup = qb_lead if qb_lead in bench else bench[0]
        held = qb_lead if qb_lead in reserve else reserve[0]
        if not picks:
            core = min((p for p in backs if p.active and p.age), key=lambda p: p.age, default=None)
            if core and core.projected_slot == "RB":
                held_names = " and ".join(p.name for p in reserve[:2])
                return (f"{backup.name} is on the bench, with {held_names} on IR. "
                        f"With no rookie picks, start by testing a larger role for {core.name}, "
                        "already in the projected backfield.")
        if seconds:
            line = f"{held.name} on IR and {backup.name} on the bench bring the QB count to {len(qbs)}. "
            if te_lead and te_lead.slot == "BENCH" and te_lead.active and required.get("TE"):
                return (line + f"{te_lead.name} leads the roster’s tight ends in trade value. "
                        "Would a Round 2 rookie improve on him enough to justify the pick?")
            return line + "Revisit availability before spending a second on a passer."
    if (qb_lead and qb_lead.slot in ("IR", "BENCH", "TAXI") and required.get("QB")
            and any(p.slot in ("QB", "SUPERFLEX") and p.age and qb_lead.age and p.age > qb_lead.age
                    for p in qbs)):
        location = {"IR": "on IR", "BENCH": "on the bench", "TAXI": "on the taxi squad"}[qb_lead.slot]
        return (f"{qb_lead.name} is {location} and leads the team’s QBs in trade value. "
                "Check his availability before paying for another passer.")
    if required.get("TE") == 1 and len(ends) == 1 and (seconds or thirds):
        if superflex and firsts and seconds and qb_lead:
            spare = [p for p in bench if p.active and p.market is not None]
            if spare and sum(p.projected_slot in ("QB", "SUPERFLEX") for p in qbs) >= 2:
                third = max(spare, key=lambda p: p.market)
                return (f"{third.name} adds QB depth, but {ends[0].name} is the only TE. "
                        "Look for his backup in Round 2 and keep the firsts for starters.")
        if required.get("RB") and len(backs) >= 2 * required["RB"] and firsts >= 2:
            return (f"{ends[0].name} is the lone TE on a roster with {len(backs)} backs. "
                    "Could a reserve RB bring back TE depth without spending a first?")
        return (f"{ends[0].name} is the only rostered TE. Compare a rookie backup with the waiver pool.")
    if superflex and firsts:
        flex = next((p for group in rooms.values() for p in group
                     if p.projected_slot == "SUPERFLEX" and p.position != "QB"), None)
        lead = next((p for p in qbs if p.projected_slot == "QB"), None)
        if flex and lead:
            return (f"The rest-of-season projection uses {flex.name} at superflex. "
                    f"Check QB availability behind {lead.name} before using a first on a passer.")
        if prospects and len(qbs) == required.get("QB", 0) + superflex + len(prospects):
            return (f"{prospects[0].name} is on the taxi squad. Check his path to snaps before "
                    "using a first on another developmental QB.")
    if required.get("TE") and len(ends) == 2:
        reserve_end = next((p for p in ends if p.slot == "IR"), None)
        listed = next((p for p in ends if p.slot == "TE"), None)
        if reserve_end and listed and thirds and not firsts and not seconds:
            return (f"{reserve_end.name} is on IR behind {listed.name}. "
                    "Check his availability before using a third on another TE.")
        if listed and te_lead and te_lead.slot == "BENCH" and te_lead.projected_slot == "TE" and seconds:
            return (f"The rest-of-season model starts {te_lead.name} over {listed.name}. "
                    "Set a high bar for spending a second on a third TE.")
    if firsts >= 2 and required.get("RB") and required.get("WR"):
        ir_back = next((p for p in backs if p.slot == "IR"), None)
        young = [p for p in receivers if p.age and p.age <= 25]
        if ir_back and young and games and sum(g["result"] == "L" for g in games) > len(games)/2:
            return (f"{ir_back.name} is on IR and {len(young)} receivers are 25 or younger. "
                    "Keep the firsts spread across positions while those roles develop.")
    if firsts and seconds and required.get("RB"):
        depth = [p for p in backs if p.slot == "BENCH" and p.active]
        if len(depth) == 1:
            return (f"{depth[0].name} is the only bench RB listed active. "
                    "Compare the backs available in Round 2 before paying a first for depth.")
    return None


def final_offseason(row, state, team, loss, names, picks, known_board, complete, rooms, *, opening_week):
    """Use the saved roster as a planning snapshot, never as a historical box score."""
    tid = team["id"]
    games = team["history"] if complete else []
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
                parent = loss.left_from if loss.left == tid else loss.right_from
                lead = "After the bye" if parent is None and loss.week > opening_week else "In the semifinal"
                row["analysis"] = (f"{lead}, {score:.2f} left a {margin:.2f}-point deficit. "
                                   f"In {higher} of {len(games)} regular-season weeks this team scored "
                                   f"more than the {score+margin:.2f} it faced in the semifinal.")
    angle = _roster_angle(rooms, state.league.rules, picks, loss, games) if rooms and known_board else None
    if angle:
        row["question"] = angle
    elif games:
        low = min(games, key=lambda g: g["points"])
        high = max(games, key=lambda g: g["points"])
        row["question"] = (f"Compare Week {low['week']} ({low['points']:.1f}) with Week {high['week']} "
                           f"({high['points']:.1f}) before committing to a new starter.")
    else:
        row["question"] = ("Check the roster and player availability before committing draft capital."
                           if known_board and picks else
                           "Full season results are incomplete. Recheck depth before making a roster move.")
