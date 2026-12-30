"""Entirely artificial roster and season for the championship layout proof."""
from collections import Counter
from datetime import timedelta
from math import sin
from types import SimpleNamespace

from fsffl.forecast.models import ForecastDistribution, ForecastHorizon, ForecastMetric, ForecastObservation
from fsffl.product.simulation_runtime import simulation_forecast_dependency_fingerprint
from fsffl.state.models import LineupRequirement, NflTeamBye, Position, RosterEntry, RosterSlot
from fsffl.team_utility.scoring import build_bye_aware_weekly_team_scoring_panel


def championship_fixture(state, superflex=True):
    ids = [t.team_id for t in state.teams]
    # Rotate the schedule. Top two records earn the two byes.
    strengths = [125, 120, 104, 103, 127, 102, 101, 137, 123, 105, 100, 133]
    def score(team, week):
        i = ids.index(team)
        return round(strengths[i] + 15*sin(1.27*week+i) + 6*sin(week*.46+i), 2)

    games, ring = [], ids.copy()
    for w in range(1, 15):
        for a, b in zip(ring[:6], reversed(ring[6:])):
            games.append(state.matchups[0].model_copy(update=dict(
                team_a_id=a, team_b_id=b, week=w, team_a_points=score(a,w), team_b_points=score(b,w))))
        ring = [ring[0], ring[-1], *ring[1:-1]]
    slots = "QB RB RB WR WR WR TE FLEX".split() + (["SUPERFLEX"] if superflex else [])
    positions = "QB RB RB WR WR WR TE RB QB".split()
    rules = state.league.rules.model_copy(update=dict(roster_size=len(slots), lineup=tuple(
        LineupRequirement(slot=RosterSlot(k), count=n) for k,n in Counter(slots).items())))
    players, states, teams, rows = [], [], [], []
    for i, team in enumerate(state.team_states):
        roster = []
        values = [24,15,12,18,16,14,10,9,17] if i == 7 else [21,20,16,15,13,9,12,11,20]
        surnames = ("Vale Stone Birch Gale Reed Ash Lake West Holt" if i == 7 else
                    "Dale Moss Lane Rivers Wood Hill Day Park Wynn").split()
        for j, slot in enumerate(slots):
            pid = f"sample-{i}-{j}"
            position = Position(positions[j])
            players.append(state.players[0].model_copy(update=dict(player_id=pid, position=position,
                full_name=f"{chr(65+i)}. {surnames[j]}", provider_refs=())))
            states.append(state.player_states[0].model_copy(update=dict(player_id=pid)))
            roster.append(RosterEntry(player_id=pid, slot=RosterSlot(slot)))
            rows.append(ForecastObservation(player_id=pid, position=position, horizon=ForecastHorizon.REST_OF_SEASON,
                metric=ForecastMetric.FANTASY_POINTS, period_start=state.as_of, period_end=state.as_of+timedelta(days=14),
                distribution=ForecastDistribution(mean=2*values[j],stddev=5), as_of=state.as_of,
                model_version="fixture", source="fixture", provenance=state.provenance[0]))
        teams.append(team.model_copy(update=dict(roster=tuple(roster))))
    state = state.model_copy(update=dict(league=state.league.model_copy(update=dict(rules=rules)),
        matchups=tuple(games), players=tuple(players), team_states=tuple(teams), player_states=tuple(states),
        nfl_team_byes=(NflTeamBye(season=2025, nfl_team="KC", week=6, provenance=state.provenance[0]),)))
    rows = tuple(rows)
    evidence = SimpleNamespace(simulation_source_state_id=state.state_id, simulation_evaluation_as_of=state.as_of,
        simulation_forward_forecasts=rows, simulation_basis="current_rest_of_season", model_version="fixture")
    scoring = build_bye_aware_weekly_team_scoring_panel(state, rows, team_ids=tuple(ids), weeks=(17,),
        as_of=state.as_of, horizon=ForecastHorizon.REST_OF_SEASON)
    prep = SimpleNamespace(source_state_id=state.state_id, forward_weekly_scoring=scoring, lineups=(),
        forecast_fingerprint=simulation_forecast_dependency_fingerprint(rows, forecast_model_version="fixture"))
    return state, evidence, prep
