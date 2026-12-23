"""Select existing Forecast authority; never acquire or invent participation."""
from __future__ import annotations


def simulation_forecasts(evidence):
    forward = getattr(evidence, "simulation_forward_forecasts", None)
    return forward if forward is not None else evidence.league_scored_forecasts


def postseason_bench_exemptions(state, missing) -> dict[str, str]:
    """The official path cannot draw a player whose team has no games left.

    A bench designation alone says nothing about weekly lineup eligibility.
    Require completed regular-season facts and a verified championship path.
    Count every participant in an unresolved game, including first-round byes.
    """
    from fsffl.state.models import RosterSlot
    from fsffl.state.postseason import verified_path
    from fsffl.team_utility import resolved_playoff_rules_from_league_state

    if not missing or not getattr(state, "winners_bracket", ()):
        return {}
    week = state.completed_through_week or 0
    end = state.league.rules.fantasy_regular_season_end_week
    if (not end or not end <= week < 18 or not state.matchups
            or any(m.week > week or m.team_a_points is None or m.team_b_points is None
                   for m in state.matchups)):
        return {}
    rules = resolved_playoff_rules_from_league_state(state)
    path = verified_path(state, rules)
    if not path or rules.round_weeks[0] != end + 1:
        return {}
    contenders = {tid for game in path if game.winner is None
                  for tid in (game.left, game.right) if tid is not None}
    owners = {}
    gaps = set(missing)
    for team in state.team_states:
        for entry in team.roster:
            if entry.player_id not in gaps:
                continue
            if entry.player_id in owners or entry.slot != RosterSlot.BENCH:
                return {}
            owners[entry.player_id] = team.team_id
    return {pid: tid for pid, tid in owners.items() if tid not in contenders}


def postseason_bench_gap_teams(state, missing) -> frozenset[str]:
    exemptions = postseason_bench_exemptions(state, missing)
    return frozenset(exemptions.values()) if exemptions.keys() == set(missing) else frozenset()


def saved_postseason_ready(state, evidence) -> bool:
    """Recheck an older exact publication at refresh, never on a page read."""
    missing = getattr(evidence, "simulation_missing_player_ids", ())
    if not missing or evidence.uncertainty_ready:
        return False
    from .runtime import full_season_uncertainty_ready

    if (not evidence.runtime_result
            or evidence.simulation_basis != "current_rest_of_season"
            or evidence.simulation_source_state_id != state.state_id
            or not evidence.simulation_forward_forecasts
            or not evidence.simulation_evaluation_as_of
            or evidence.simulation_evaluation_as_of < state.as_of
            or not full_season_uncertainty_ready(evidence.runtime_result)):
        return False
    covered = {row.player_id for row in evidence.simulation_forward_forecasts}
    return (set(missing) == missing_active_ids(state, covered)
            and bool(postseason_bench_gap_teams(state, missing)))


def missing_active_ids(state, covered) -> set[str]:
    from fsffl.state.models import RosterSlot
    return {r.player_id for t in state.team_states for r in t.roster
            if r.slot not in (RosterSlot.IR, RosterSlot.TAXI)} - covered


def require_forward_simulation_evidence(state, evidence, baseline=None, *, changed_state=False, league_odds=False):
    from fsffl.team_utility import resolved_playoff_rules_from_league_state
    from fsffl.state.postseason import verified_path
    rules = resolved_playoff_rules_from_league_state(state) if getattr(state, "league", None) else None
    if (getattr(evidence, "simulation_basis", None) == "completed_postseason_requires_factual_bracket"
            or (rules and rules.round_weeks and (state.completed_through_week or 0) >= rules.round_weeks[0]
                and not verified_path(state, rules))):
        raise ValueError("Current postseason Simulation requires factual completed-bracket evidence")
    missing = getattr(evidence, "simulation_missing_player_ids", ())
    if missing and not (league_odds and baseline is None and evidence.uncertainty_ready
                        and evidence.simulation_basis == "current_rest_of_season"
                        and evidence.simulation_source_state_id == state.state_id
                        and (postseason_bench_gap_teams(state, missing)
                             or getattr(evidence, "simulation_bench_checks", ()))):
        raise ValueError("Current ROS coverage is incomplete; no confirmed competitive outcomes are available")
    if getattr(evidence, "simulation_forward_forecasts", None) is not None and (
        getattr(evidence, "simulation_evaluation_as_of", None) is None
        or not getattr(evidence, "simulation_source_state_id", None)
        or not getattr(evidence, "simulation_basis", None)
    ):
        raise ValueError("Simulation forward evidence lacks exact source coordinates")
    if (state.completed_through_week or 0) > 0 and getattr(evidence, "simulation_forward_forecasts", None) is None:
        raise ValueError(
            "Current-season Simulation requires participation-adjusted rest-of-season "
            "evidence. Refresh Intelligence; preseason projections cannot confirm remaining outcomes."
        )
    if (state.completed_through_week or 0) > 0:
        if getattr(evidence, "simulation_basis", None) == "preseason_remaining_prior":
            raise ValueError("Current ROS sources are unavailable; a preseason prior cannot confirm remaining outcomes")
        if not changed_state and getattr(evidence, "simulation_source_state_id", None) != state.state_id:
            raise ValueError("Simulation ROS evidence does not match the baseline State; Refresh Intelligence")
        if baseline is not None:
            from .simulation_runtime import simulation_forecast_dependency_fingerprint
            preparation = baseline.scenario_preparation
            fingerprint = simulation_forecast_dependency_fingerprint(
                simulation_forecasts(evidence), forecast_model_version=evidence.model_version)
            if preparation is None or preparation.forecast_fingerprint != fingerprint:
                raise ValueError("Baseline Simulation does not use the same ROS evidence; Refresh Intelligence")


def current_forecast_coordinates(state, evidence):
    """Shared current roster context; preserved full-season evidence stays separate."""
    from fsffl.forecast.models import ForecastHorizon
    if getattr(evidence, "simulation_missing_player_ids", ()):
        raise ValueError("Current ROS coverage is incomplete; current roster consequences are unavailable")
    forward = getattr(evidence, "simulation_forward_forecasts", None)
    if state.completed_through_week and (
        forward is None or evidence.simulation_source_state_id != state.state_id
        or evidence.simulation_evaluation_as_of is None
    ):
        raise ValueError("Current roster decisions require the published rest-of-season cohort for this State")
    if forward is not None:
        return forward, ForecastHorizon.REST_OF_SEASON, evidence.simulation_evaluation_as_of
    return (evidence.raw_forecasts + evidence.league_scored_forecasts,
            ForecastHorizon.SEASON, state.as_of)


def current_forecast_identity(state, evidence):
    from fsffl.forecast.models import ForecastHorizon
    horizon = (ForecastHorizon.REST_OF_SEASON if getattr(evidence, "simulation_forward_forecasts", None) is not None else ForecastHorizon.SEASON)
    cutoff = getattr(evidence, "simulation_evaluation_as_of", None) or state.as_of
    return {'missing_player_ids': list(getattr(evidence, 'simulation_missing_player_ids', ())),'basis': getattr(evidence, 'simulation_basis', None) or evidence.evidence_basis,
            'horizon': horizon.value, 'evaluation_as_of': cutoff.isoformat(),
            'source_state_id': getattr(evidence, 'simulation_source_state_id', None)}


def forward_evidence_needs_preparation(state, evidence):
    """Full-season reuse does not establish an exact-State forward cohort."""
    return bool((state.completed_through_week or 0) > 0 and (
        evidence.simulation_forward_forecasts is None
        or evidence.simulation_source_state_id != state.state_id))
