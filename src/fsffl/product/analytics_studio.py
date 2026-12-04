"""Small read-only projections of the connected account's retained evidence."""

from .almanac_features import age_of_production
from .weekly_report import _complete_slates, completed_score_histories


def _lineup(view):
    starters = [p for p in view.players if p.projected_starter]
    profile = age_of_production(view) or {}
    return {
        "rosterAge": view.roster_average_age if view.known_age_count == len(view.players) else None,
        "starterAge": view.starter_average_age if view.known_starter_age_count == len(starters) else None,
        "pointsAge": profile.get("pointsAge"),
        "starters": [dict(id=p.player_id, name=p.full_name, position=p.position.value,
                          points=p.season_fantasy_points_projection) for p in starters],

    }


def studio_dataset(runtime, state_id):
    state = runtime.league_state
    names = {team.team_id: team.display_name for team in state.teams}
    boundary = state.league.rules.fantasy_regular_season_end_week
    cutoff = min(state.completed_through_week or 0, boundary or 0)
    slates = _complete_slates(state, set(names), cutoff)
    histories = completed_score_histories(slates, names)
    views = {}
    if runtime.simulation_analytics and runtime.publication_generation_id:
        views = {v.team_id: v for v in runtime.simulation_analytics.team_views
                 if v.context.league_state_id == state_id and v.team_id in names}
    owners = {o.pick_id: o.owner_team_id for o in state.pick_ownership}
    teams = []
    for team_id, name in names.items():
        history = histories[team_id]
        teams.append(dict(id=team_id, name=name, lineup=_lineup(views[team_id]) if team_id in views else None,
                          weeks=[dict(week=g["week"], result=g["result"], points=g["points"],
                                      credit=g["credit"]) for g in history]))
    uncertain = state.unconfirmed_pick_ids()
    return dict(version=1, league=state.league.name, leagueId=state.league.league_id,
                season=state.league.season, asOf=state.as_of.isoformat(), stateId=state_id,
                generation=runtime.publication_generation_id, cutoff=cutoff, weeks=sorted(slates),
                missingWeeks=sorted(set(range(1, cutoff + 1)) - slates.keys()), teams=teams,
                picks=[dict(id=p.pick_id, year=p.season, round=p.round, origin=p.original_team_id,
                            owner=owners.get(p.pick_id), confirmed=p.pick_id not in uncertain) for p in state.draft_picks])
