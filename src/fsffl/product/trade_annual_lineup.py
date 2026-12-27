"""Read-only Trade Evaluation evidence. Never a ranking or disposition input."""
from math import isfinite

from fsffl.forecast.future_contract import CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE
from fsffl.forecast.models import ForecastHorizon
from fsffl.team_utility.lineup import _STARTER_ELIGIBILITY

from .franchise_profile_lineup import optimize_roster_expectations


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
    eligible = set().union(*(_STARTER_ELIGIBILITY.get(r.slot, ()) for r in lineup))
    slots = sum(r.count for r in lineup if r.slot in _STARTER_ELIGIBILITY)
    entries = sum(len(t.roster) for state in (before, legal_after)
                  for t in state.team_states if t.team_id in team_ids)
    # Match the bounded read-only profile solver. Do not run any additional simulation.
    if not (0 < slots <= 12 and 2 * slots * (1 << slots) * entries <= 8_000_000):
        return missing

    def score(state, team_id, points):
        roster = next((t for t in state.team_states if t.team_id == team_id), None)
        if roster is None:
            return None, set()
        gaps = set()
        for entry in roster.roster:
            p = players.get(entry.player_id)
            if entry.slot.value not in ("IR", "TAXI") and (
                    p is None or (p.position in eligible and p.player_id not in points)):
                gaps.add(entry.player_id)
        if gaps:
            return None, gaps
        try:
            line = optimize_roster_expectations(
                state, points, team_id=team_id, as_of=before.as_of,
                horizon=ForecastHorizon.MULTI_YEAR)
        except ValueError:
            return None, gaps
        complete = len(line.assignments) == slots and isfinite(line.expected_points)
        return (line.expected_points if complete else None), gaps

    result = {team_id: [] for team_id in team_ids}
    for idx in (2, 3):
        points = {f.player_id: f.central_expectation for f in future.forecasts
                  if f.year_index == idx and f.player_id in players
                  and f.position == players[f.player_id].position
                  and isfinite(f.central_expectation)}
        for team_id in team_ids:
            a, before_gaps = score(before, team_id, points)
            b, after_gaps = score(legal_after, team_id, points)
            row = {
                "year": season+idx-1, "before": a, "after": b,
                "delta": b-a if a is not None and b is not None else None,
                "reason": None if a is not None and b is not None else "lineup_coverage_incomplete",
            }
            if before_gaps or after_gaps:
                row["missing_forecasts"] = [
                    dict(player_id=pid, name=getattr(players.get(pid), "full_name", None),
                         before=pid in before_gaps, after=pid in after_gaps)
                    for pid in sorted(before_gaps | after_gaps)
                ]
            result[team_id].append(row)
    return result
