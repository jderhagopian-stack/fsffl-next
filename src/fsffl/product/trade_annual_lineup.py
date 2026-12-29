"""Read-only Trade Evaluation evidence. Never a ranking or disposition input."""
from math import isclose, isfinite

from fsffl.forecast.future_contract import CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE
from fsffl.forecast.models import ForecastHorizon
from fsffl.team_utility.lineup import _STARTER_ELIGIBILITY

from .franchise_profile_lineup import optimize_roster_expectations


def _invariant_change(before, after, unknown_positions, slot_types):
    """Prove a constant change without assigning any points to unknown players.

    Fix a legal placement of any subset of the shared unknowns. Their score
    cancels, leaving each side's best score for the complementary slots.
    A constant difference over all placements survives maximizing over them,
    even if the optimal starters change with the unknowns' actual forecasts.
    """
    occupied = {0}
    for position in unknown_positions:
        choices = [1 << i for i, slot in enumerate(slot_types)
                   if position in _STARTER_ELIGIBILITY[slot]]
        occupied |= {mask | bit for mask in occupied for bit in choices if not mask & bit}
    full = (1 << len(slot_types)) - 1
    change = after[full] - before[full]
    for mask in occupied:
        rest = full ^ mask
        if (rest not in before or rest not in after
                or not isclose(after[rest] - before[rest], change, rel_tol=0, abs_tol=1e-9)):
            return None
    return change


def annual_trade_lineups(before, legal_after, future, team_ids):
    """Optimize both sides of the exact deal using one connected forecast vintage."""
    season = before.league.season
    missing = {
        team_id: [{"year": season+i, "before": None, "after": None,
                   "delta": None, "reason": "forecast_unavailable"} for i in (1, 2)]
        for team_id in team_ids
    }
    if (future is None or future.evaluation_season != season
            or future.scoring_coordinate != CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE):
        return missing
    players = {p.player_id: p for p in before.players}
    lineup = before.league.rules.lineup
    slots = sum(r.count for r in lineup if r.slot in _STARTER_ELIGIBILITY)
    if (before.league.rules.lineup != legal_after.league.rules.lineup
            or before.league.season != legal_after.league.season
            or any(p.player_id in players and players[p.player_id].position != p.position
                   for p in legal_after.players)):
        return missing
    entries = sum(len(t.roster) for state in (before, legal_after)
                  for t in state.team_states if t.team_id in team_ids)
    # Match the bounded read-only profile solver. Do not run any additional simulation.
    if not (0 < slots <= 12 and 2 * slots * (1 << slots) * entries <= 8_000_000):
        return missing

    slot_types = tuple(r.slot for r in lineup if r.slot in _STARTER_ELIGIBILITY for _ in range(r.count))
    eligible = set().union(*(_STARTER_ELIGIBILITY[s] for s in slot_types))

    def gaps(state, team_id, points):
        roster = next((t for t in state.team_states if t.team_id == team_id), None)
        if roster is None:
            return None
        active = [e.player_id for e in roster.roster if e.slot.value not in ("IR", "TAXI")]
        if len(active) != len(set(active)) or any(pid not in players for pid in active):
            return None
        return {pid for pid in active if players[pid].position in eligible and pid not in points}

    def score(state, team_id, points, unknown, scores):
        if unknown is None or (unknown and scores is None):
            return None
        try:
            line = optimize_roster_expectations(
                state, points, team_id=team_id, as_of=before.as_of,
                horizon=ForecastHorizon.MULTI_YEAR, scores_by_slot_mask=scores)
        except ValueError:
            return None
        return line.expected_points if len(line.assignments) == slots and isfinite(line.expected_points) else None

    result = {team_id: [] for team_id in team_ids}
    for idx in (2, 3):
        points = {f.player_id: f.central_expectation for f in future.forecasts
                  if f.year_index == idx and f.player_id in players
                  and f.position == players[f.player_id].position
                  and isfinite(f.central_expectation)}
        for team_id in team_ids:
            left, right = (gaps(s, team_id, points) for s in (before, legal_after))
            shared = bool(left) and left == right
            pre, post = ({}, {}) if shared else (None, None)
            a = score(before, team_id, points, left, pre)
            b = score(legal_after, team_id, points, right, post)
            delta = None
            if a is not None and b is not None:
                delta = (_invariant_change(pre, post, (players[i].position for i in left), slot_types)
                         if shared else b - a)
            result[team_id].append({
                "year": season+idx-1, "before": None if left else a, "after": None if right else b,
                "delta": delta, "reason": None if delta is not None else "lineup_coverage_incomplete",
                **({"change_only": True} if shared and delta is not None else {}),
            })
    return result
