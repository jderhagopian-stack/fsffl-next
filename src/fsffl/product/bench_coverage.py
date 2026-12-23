"""Baseline odds only. A sensitivity check never supplies points to Simulation."""
from __future__ import annotations

from fsffl.forecast.models import ForecastHorizon
from fsffl.forecast.omission import EFFECTIVE, OmissionPace
from fsffl.state.models import PlayerStatus, Position, RosterSlot
from fsffl.team_utility import build_bye_aware_weekly_team_scoring_panel
from fsffl.team_utility.lineup import could_displace_starter


def checked_bench_teams(state, missing, checks: tuple[OmissionPace, ...], rows, cutoff) -> frozenset[str]:
    """Reject any change of roster, source coordinates or weekly lineup relevance."""
    from .simulation_runtime import scoring_weeks

    from .simulation_forecasts import postseason_bench_exemptions

    exempt = postseason_bench_exemptions(state, missing)
    gaps = set(missing) - exempt.keys()
    paces = {p.player_id: p for p in checks}
    if (not checks or len(paces) != len(checks) or paces.keys() != gaps
            or cutoff < max(state.as_of, EFFECTIVE)):
        return frozenset()
    owners = {}
    for team in state.team_states:
        for entry in team.roster:
            if entry.player_id in gaps:
                if entry.slot != RosterSlot.BENCH or entry.player_id in owners:
                    return frozenset()
                owners[entry.player_id] = team.team_id
    if owners.keys() != gaps:
        return frozenset()
    teams = frozenset(owners.values())
    players = {p.player_id: p for p in state.players}
    statuses = {p.player_id: p for p in state.player_states}
    byes = {b.nfl_team for b in state.nfl_team_byes if b.season == state.league.season}
    state_id = state.state_id
    for pid, pace in paces.items():
        player, status = players.get(pid), statuses.get(pid)
        if (pace.state_id != state_id or pace.as_of != cutoff
                or pace.completed_week != state.completed_through_week
                or pace.observed_weeks > pace.completed_week or len(set(pace.providers)) < 2
                or pace.position not in {Position.WR, Position.RB, Position.TE}
                or not player or player.position != pace.position or player.nfl_team not in byes
                or not status or status.status != PlayerStatus.ACTIVE or status.nfl_injured_reserve
                or status.nfl_team != player.nfl_team
                or max(status.as_of, status.provenance.effective_at, status.provenance.retrieved_at) > cutoff):
            return frozenset()
    # An explicit zero without an NFL club cannot displace a positive starter.
    # All other active roster members need known bye coordinates.
    zero = {r.player_id for r in rows if r.distribution.mean == 0}
    for team in state.team_states:
        if team.team_id in teams and any(
            e.slot not in (RosterSlot.IR, RosterSlot.TAXI) and e.player_id not in zero and
            (e.player_id not in players or players[e.player_id].nfl_team not in byes)
            for e in team.roster
        ):
            return frozenset()

    def inspect(week, lineup):
        # The weekly optimizer already excludes IR, taxi, byes and recorded absences.
        if lineup.unfilled_slots:
            raise ValueError("Incomplete weekly lineup")
        for pid in lineup.missing_forecast_player_ids:
            if pid not in paces or owners[pid] != lineup.team_id:
                raise ValueError("Unverified omission")
            p = paces[pid]
            stress = 2 * max(p.season_pace, p.recent_pace)
            if could_displace_starter(lineup, p.position, stress):
                raise ValueError("A missing projection could change a starter")

    try:
        regular, playoffs, _ = scoring_weeks(state)
        weeks = tuple(sorted(set(regular) | set(playoffs)))
        if not weeks:
            return frozenset()
        build_bye_aware_weekly_team_scoring_panel(
            state, rows, team_ids=tuple(sorted(teams)), weeks=weeks, as_of=cutoff,
            horizon=ForecastHorizon.REST_OF_SEASON, inspect_lineup=inspect,
        )
    except ValueError:
        return frozenset()
    return teams | frozenset(exempt.values())
