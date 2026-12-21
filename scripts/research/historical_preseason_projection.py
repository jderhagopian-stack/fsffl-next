"""Decode dated FantasyPros positional exports for private historical research."""
from __future__ import annotations

import csv
import math
from datetime import datetime
from io import StringIO

from fsffl.forecast.adapters.fantasypros import FantasyProsProjectionRow, snapshots_from_fantasypros_rows
from fsffl.forecast.models import ForecastMetric as M
from fsffl.state.models import Position


# Repeated column labels have different meanings depending on the position.
_SCHEMAS = {
    Position.QB: ("ATT CMP YDS TDS INTS ATT YDS TDS FL".split(),
                  (None, None, M.PASS_YARDS, M.PASS_TD, M.INTERCEPTIONS, None,
                   M.RUSH_YARDS, M.RUSH_TD, M.FUMBLES_LOST)),
    Position.RB: ("ATT YDS TDS REC YDS TDS FL".split(),
                  (None, M.RUSH_YARDS, M.RUSH_TD, M.RECEPTIONS, M.REC_YARDS, M.REC_TD, M.FUMBLES_LOST)),
    Position.WR: ("REC YDS TDS ATT YDS TDS FL".split(),
                  (M.RECEPTIONS, M.REC_YARDS, M.REC_TD, None, M.RUSH_YARDS, M.RUSH_TD, M.FUMBLES_LOST)),
    Position.TE: ("REC YDS TDS FL".split(), (M.RECEPTIONS, M.REC_YARDS, M.REC_TD, M.FUMBLES_LOST)),
}


def positional_snapshots(csv_text, position, *, identities, available_at, retrieved_at,
                         period_start, period_end, version):
    """identities maps a unique contemporaneous (printed name, position) to player ID."""
    if not available_at < period_start < period_end or available_at > retrieved_at:
        raise ValueError("invalid preseason release chronology")
    labels, metrics = _SCHEMAS[position]
    reader = csv.reader(StringIO(csv_text))
    if next(reader, None) != ["Player", "Team", *labels, "FPTS"]:
        raise ValueError("unrecognized positional projection header")
    rows, unmapped, seen = [], [], set()
    for row in reader:
        if not row or not row[0].strip():
            continue
        if len(row) != len(labels) + 3:
            raise ValueError("truncated projection row")
        name = row[0].strip()
        pid = identities.get((name, position))
        if not pid:
            unmapped.append(name)
            continue
        if pid in seen:
            raise ValueError("duplicate projection subject")
        seen.add(pid)
        stats = {metric: float(raw.replace(",", "")) for metric, raw in zip(metrics, row[2:-1])
                 if metric is not None and raw.strip() not in ("", "-", "NA")}
        if any(not math.isfinite(v) for v in stats.values()):
            raise ValueError("nonfinite projection")
        rows.append(FantasyProsProjectionRow(external_id=name, player_id=pid, position=position, stats=stats))
    return snapshots_from_fantasypros_rows(tuple(rows), period_start=period_start, period_end=period_end,
                                           issued_at=available_at, retrieved_at=retrieved_at,
                                           source_version=version), tuple(unmapped)


def usable_preseason_release(published: datetime, decision: datetime, first_kickoff: datetime) -> bool:
    """A preseason-only board may answer a preseason question, never an in-season ROS question."""
    if any(t.utcoffset() is None for t in (published, decision, first_kickoff)):
        raise ValueError("timezone-aware historical boundaries required")
    return published < decision < first_kickoff


def conditional_lineup_change(before, after, forecasts, *, team_id, cutoff, first_kickoff,
                              acquired, disposed):
    """Full-season lineup sensitivity for a witnessed pure player transfer.

    Callers supply the reconstructed memberships and explicitly condition on
    active eligibility when historical reserve placements are unknown. Do not
    convert this sum of player-season means into weekly production or odds.
    """
    from fsffl.forecast.models import ForecastHorizon, ForecastMetric
    from fsffl.team_utility.lineup import optimize_team_lineup

    if before.league != after.league or before.as_of != cutoff or after.as_of != cutoff:
        raise ValueError("comparison needs the same league, rules and evaluation cutoff")
    eligible = tuple(o for o in forecasts if o.horizon == ForecastHorizon.SEASON
                     and o.metric == ForecastMetric.FANTASY_POINTS and o.period_start == first_kickoff
                     and usable_preseason_release(o.as_of, cutoff, first_kickoff))
    covered = {o.player_id for o in eligible}
    acquired, disposed = set(acquired), set(disposed)
    rosters = []
    for state in (before, after):
        row = next((team for team in state.team_states if team.team_id == team_id), None)
        if row is None:
            raise ValueError("team outside comparison")
        rosters.append({r.player_id for r in row.roster})
    if rosters[1] - rosters[0] != acquired or rosters[0] - rosters[1] != disposed:
        return None, "roster movement exceeds verified package"
    if not eligible or (acquired | disposed) - covered:
        return None, "missing pre-kickoff projection for package"
    lineups = tuple(optimize_team_lineup(state, eligible, team_id=team_id, as_of=cutoff,
                                        horizon=ForecastHorizon.SEASON, allow_unfilled_slots=True)
                    for state in (before, after))
    if any(lineup.unfilled_slots for lineup in lineups):
        return None, "lineup slot lacks a covered player"
    return lineups, None
