"""Small read-only projections of the connected account's retained evidence."""

from pydantic import BaseModel, FiniteFloat, ValidationError

from fsffl.state.models import Position
from fsffl.team_utility.simulation import TeamCompetitiveOutcome
from fsffl.persistence.contracts import canonical_fingerprint

from .almanac_features import weighted_starter_age
from .current_position_depth import CurrentPositionSlotStrength
from .weekly_report import _complete_slates, completed_score_histories


# The public IDs and their compatible comparisons are part of Studio contract v1.
# Ratios and ages describe a franchise; aggregating them across franchises is invalid.
METRICS = {
    "rosterAge": dict(label="Roster age", unit="years", basis="Roster at State cutoff", pair="pointsAge",
                      definition="Mean age across all rostered players, including reserves. Requires every age."),
    "starterAge": dict(label="Starter age", unit="years", basis="Projected starting lineup", pair="rosterAge",
                       definition="Mean age across the projected starters. Requires every starter age."),
    "pointsAge": dict(label="Age of projected points", unit="years", basis="Projected starting lineup", pair="rosterAge",
                      definition="Starter age weighted by full-season projected points. Requires complete eligible ages, nonnegative projections and positive total."),
    "wins": dict(label="Head-to-head wins", unit="wins", basis="Completed regular-season slates", pair="allPlay",
                 definition="One win for a head-to-head victory and half for a tie. Only complete weeks count."),
    "allPlay": dict(label="All-play wins", unit="wins", basis="Completed regular-season slates", pair="wins",
                    definition="Weekly wins against every other score, with half credit for ties, divided by possible opponents and summed over covered weeks."),
    "share": dict(label="Largest starter share", unit="%", basis="Projected starting lineup", pair=None,
                  definition="Largest starter projection divided by all projected starter points. Requires complete nonnegative points and positive total."),
}


# Snapshot and completed-week measures can share a franchise, but not an axis window.
for key, label, unit, window, explanation in (
    ("starterPoints", "Starting lineup projection", "pts", "snapshot", "Sum of complete nonnegative full-season starter projections."),
    ("topThree", "Top-three starter share", "%", "snapshot", "Share of starting points from the three highest projections. Requires at least three starters."),
    ("ageGap", "Production age minus roster age", "years", "snapshot", "Production-weighted starter age minus the complete roster mean at this cutoff."),
    ("firsts", "Confirmed first-round rights", "rights", "snapshot", "First-round rights held in the recorded draft inventory. Requires complete confirmed first-round ownership."),
    ("pointsFor", "Points scored", "pts", "weekly", "Total fantasy points on covered regular-season scorecards."),
    ("perGame", "Scoring average", "pts/game", "weekly", "Points per game across the complete weekly slates included."),
    ("ceiling", "Best weekly score", "pts", "weekly", "Highest observed score through the selected week."),
    ("floor", "Lowest weekly score", "pts", "weekly", "Lowest observed score through the selected week."),
    ("scheduleGap", "Head-to-head minus all-play wins", "wins", "weekly", "Head-to-head win credit less all-play win credit on exactly the same slates."),
):
    METRICS[key] = dict(label=label, unit=unit, window=window, basis="Completed regular-season slates" if
                        window == "weekly" else "Roster and draft inventory at State cutoff", definition=explanation)
for key, label, unit, definition in (
    ("expectedWins", "Expected wins", "wins", "Mean season wins in the published Simulation."),
    ("playoffOdds", "Playoff probability", "%", "Share of simulated seasons reaching the playoffs."),
    ("titleOdds", "Title probability", "%", "Share of simulated seasons winning the championship."),
    ("firstPlaceOdds", "Regular-season first-place probability", "%", "Share of simulated seasons finishing first before the playoffs."),
    ("remainingWins", "Expected remaining wins", "wins", "Published mean wins in remaining regular-season games."),
    ("winsSpread", "Season wins variability", "wins (SD)", "Standard deviation of simulated final regular-season wins."),
    ("byeOdds", "Bye probability", "%", "Share of simulated seasons earning a postseason bye."),
):
    METRICS[key] = dict(label=label, unit=unit, window="snapshot", basis="Published season Simulation", definition=definition)
for key, measure in METRICS.items():
    measure.setdefault("window", "weekly" if key in ("wins", "allPlay") else "snapshot")


class _PlayerEvidence(BaseModel):
    player_id: str
    full_name: str
    position: Position
    age_years: FiniteFloat | None = None
    projected_starter: bool
    season_fantasy_points_projection: FiniteFloat | None = None


class _TeamEvidence(BaseModel):
    outlook: TeamCompetitiveOutcome | None = None
    players: list[_PlayerEvidence]
    roster_average_age: FiniteFloat | None = None
    starter_average_age: FiniteFloat | None = None
    known_age_count: int
    known_starter_age_count: int


def published_lineups(surface, state_id, generation, league_id):
    """Project only the fields the exhibit uses from the already admitted surface."""
    if (not generation or not isinstance(surface, dict) or surface.get("league_state_id") != state_id
            or surface.get("publication_generation_id") != generation):
        return {}, []
    views = {}
    for row in surface.get("team_views") or []:
        context = row.get("context") if isinstance(row, dict) else None
        if not isinstance(context, dict) or context.get("league_state_id") != state_id or context.get("league_id") != league_id:
            continue
        try:
            views[row["team_id"]] = _TeamEvidence.model_validate({**row, "outlook": None})
        except (ValidationError, KeyError):
            continue
        utility = row.get("utility")
        raw = utility.get("competitive_outcome") if isinstance(utility, dict) else None
        if isinstance(raw, dict) and raw.get("team_id") == row["team_id"]:
            try:
                views[row["team_id"]].outlook = TeamCompetitiveOutcome.model_validate(raw)
            except ValidationError:
                pass
    depth = surface.get("current_position_depth") or {}
    slots = []
    if isinstance(depth, dict) and depth.get("league_state_id") == state_id and depth.get("league_id") == league_id:
        for strength in depth.get("strengths") or []:
            try:
                slot = CurrentPositionSlotStrength.model_validate(strength)
            except ValidationError:
                continue
            slots.append(slot.model_dump(mode="json", include={"team_id", "slot", "league_rank", "strength_index",
                                                              "status", "reason", "team_count"}))
    return views, slots


def _lineup(view):
    starters = [p for p in view.players if p.projected_starter]
    return {
        "rosterAge": view.roster_average_age if view.known_age_count == len(view.players) else None,
        "starterAge": view.starter_average_age if view.known_starter_age_count == len(starters) else None,
        "pointsAge": weighted_starter_age((p.age_years, p.season_fantasy_points_projection) for p in starters),
        "positions": {pos.value: sum(p.position == pos for p in view.players) for pos in {p.position for p in view.players}},
        "starters": [dict(id=p.player_id, name=p.full_name, position=p.position.value,
                          points=p.season_fantasy_points_projection, age=p.age_years) for p in starters],
    }


def _outlook(view, team_id):
    outcome = view.outlook if isinstance(view, _TeamEvidence) else getattr(getattr(view, "utility", None), "competitive_outcome", None)
    if outcome is None or outcome.team_id != team_id:
        return {}
    measures = {"expectedWins": outcome.expected_wins, "winsSpread": outcome.wins_stddev,
                "firstPlaceOdds": 100 * outcome.first_place_probability}
    if outcome.expected_remaining_wins is not None:
        measures["remainingWins"] = outcome.expected_remaining_wins
    for key, probability, reason in (
        ("playoffOdds", outcome.playoff_probability, outcome.playoff_unavailability_reason),
        ("titleOdds", outcome.championship_probability, outcome.championship_unavailability_reason),
        ("byeOdds", outcome.bye_probability, outcome.bye_unavailability_reason),
    ):
        if probability is not None and not reason:
            measures[key] = 100 * probability
    return measures


def studio_dataset(runtime, state_id, *, surface=None, published_reader=False, assessment=None):
    state = runtime.league_state
    names = {team.team_id: team.display_name for team in state.teams}
    boundary = state.league.rules.fantasy_regular_season_end_week
    cutoff = min(state.completed_through_week or 0, boundary or 0)
    slates = _complete_slates(state, set(names), cutoff)
    histories = completed_score_histories(slates, names)
    views, slots = published_lineups(surface, state_id, runtime.publication_generation_id, state.league.league_id)
    if not published_reader and runtime.simulation_analytics and runtime.publication_generation_id:
        views = {v.team_id: v for v in runtime.simulation_analytics.team_views
                 if v.context.league_state_id == state_id and v.context.league_id == state.league.league_id and v.team_id in names}
    owners = {o.pick_id: o.owner_team_id for o in state.pick_ownership}
    teams = []
    for team_id, name in names.items():
        history = histories[team_id]
        teams.append(dict(id=team_id, name=name, outlook=_outlook(views.get(team_id), team_id), lineup=_lineup(views[team_id]) if team_id in views else None,
                          weeks=[dict(week=g["week"], result=g["result"], points=g["points"],
                                      credit=g["credit"]) for g in history]))
    metrics = METRICS.copy()
    if assessment and assessment.get("status") == "ready":
        subjects = {team["id"]:team for team in teams}
        for side in assessment["teams"]:
            subject = subjects.get(side["team_id"])
            if subject is None:
                continue
            for window in side["fixed_roster"]:
                offset = window["season"] - state.league.season
                if offset not in (1, 2) or window["status"] != "complete":
                    continue
                key = "nextLineup" if offset == 1 else "thirdLineup"
                subject.setdefault("annualLineups", {})[key] = window["expected_points"]
                metrics[key] = dict(label=f"{window['season']} fixed-roster starter points", unit="pts", window="snapshot",
                    basis=f"{assessment['assessment_version']} · {assessment['future_model']} · {window['season']}",
                    definition="Annual Forecast points from the best legal lineup on this roster. Requires coverage for all active players. Picks and future moves are excluded.")
    uncertain = state.unconfirmed_pick_ids()
    comparison_basis = canonical_fingerprint("weekly-franchise-observations-v1", state.league.league_id,
                                             state.league.season, state.league.rules.model_dump(mode="json"), sorted(names))
    return dict(version=2, metrics=metrics, comparisonBasis=comparison_basis, league=state.league.name, leagueId=state.league.league_id,
                season=state.league.season, asOf=state.as_of.isoformat(), stateId=state_id,
                generation=runtime.publication_generation_id, cutoff=cutoff, slots=slots, weeks=sorted(slates),
                missingWeeks=sorted(set(range(1, cutoff + 1)) - slates.keys()), teams=teams,
                picks=[dict(id=p.pick_id, year=p.season, round=p.round, origin=p.original_team_id,
                            owner=owners.get(p.pick_id), confirmed=p.pick_id not in uncertain) for p in state.draft_picks])
